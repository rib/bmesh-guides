# Planar Faces

This document describes the **planar-faces** operation: BMesh's tool for
**iteratively flattening selected faces toward their own best-fit plane**.
Planar-faces nudges the vertices of each selected non-triangle face onto the
plane that best represents that face, blends the nudge by a `factor` weight, and
repeats the whole process `iterations` times so that a *patch* of connected
faces converges toward a shared flat configuration. It changes **no topology**
and **no attribute other than position**, and it leaves the stored normals as
they were (§1.1) — like [`SMOOTH_VERT.md`](SMOOTH_VERT.md) and
[`TRANSFORM.md`](TRANSFORM.md), it is a **position-only** operator that adds no
Euler operator of its own.

The operation is a relaxation, but unlike smooth-vert's Laplacian neighbour
average, the target each vertex is pulled toward is its **orthogonal projection
onto the face plane**, accumulated over every selected face that vertex belongs
to. Everything subtle about it lives in five places:

1. **What "the face plane" is** — the plane through the face's
   length-weighted median center with the face's *stored* normal as its
   orientation. It is **not** a least-squares fit; it is a point-and-normal
   plane, and the point is frozen at the input geometry (§3, §4).
2. **The per-vertex target as a mean of projections** — each selected face
   contributes one projected point per incident vertex, and a vertex shared by
   several selected faces is pulled toward the **running mean** of those
   projections (§4).
3. **The factor blend and the iteration loop** — each iteration lerps every
   vertex whose target is off its position toward that target by `factor`, then
   re-marks every face around every vertex it projected, with an early-out when
   no target is off its position (§5).
4. **The triangle skip** — triangles are already planar, so they are excluded
   from the selection's working set entirely (§3.1, §7).
5. **The frozen plane** — each face's plane is fixed for the whole call
   (§4.3).

In the operator taxonomy planar-faces is a **non-destructive, position-only,
multi-pass** relaxation: every input element survives, every edge/face/loop and
per-element attribute is exactly as it was, and the only mutation is the
position layer. Its `geom.out` slot is part
of the operator's declared interface but is **never populated** by the
algorithm (§1.1).

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | face set | (required) | The faces to flatten. Only the vertices of these faces move. Triangles in the set are **skipped** — they contribute no plane and are removed from the working set up front (§3.1). A face's vertices that are also shared with a face *outside* the set are still moved if the face they belong to *inside* the set names them; the set carries no closure beyond "the verts of the named non-triangle faces". |
| `iterations` | int | (caller-set) | How many flatten passes to run. Each pass re-projects, blends by `factor`, and marks for re-flattening the faces touched by a moved vertex (§5). A single face flattens essentially fully in one pass; multiple iterations exist so that a **connected patch** of faces, which fight each other's planes at shared verts, can converge. The loop **breaks early** the first time a pass moves nothing (§5.3). `iterations <= 0` runs zero passes — a no-op on positions. |
| `factor` | float | (caller-set) | The blend weight between a vertex's **current** position and its mean projected target, applied once per iteration. `0` leaves vertices where they are (a no-op); `1` snaps each vertex fully onto its mean projection in a single pass; intermediate values lerp, so a patch eases toward flat over several iterations. The lerp is applied literally; values outside `[0, 1]` are not clamped (§5.1, §7). |

### 1.1 The `geom.out` slot

The operator **declares** an output slot, `geom.out` (a mixed vert/edge/face
element buffer), but the algorithm **never writes to it** — it is left empty.
Planar-faces produces no new geometry: it only moves existing vertices, so there
is nothing to surface. The slot exists for interface uniformity with the other
geometry operators; a parity implementation should expose the slot for shape
compatibility but always return it **empty**. A caller that walks `geom.out`
expecting the affected geometry will find nothing there and must instead read
the mutated mesh directly (the same "read the mesh, not the slot" caution that
applies to position-only operators generally). This is the one place the
declared interface and the actual behaviour diverge, and it is parity-relevant:
an implementation that *filled* `geom.out` with, say, the moved verts would
diverge from BMesh, which leaves it empty.

The operator carries the framework's select-flush and select-validate flags but
not the normals-refresh flag ([`../BMESH.md`](../BMESH.md) §11.3), and its body
writes no stored normal. Every face and vertex it moves therefore returns with
the stored normal it had before the call, which no longer matches its corners.
A caller that needs current normals refreshes them after the call.

---

## 2. The structural picture

Planar-faces moves verts and nothing else. Take a single pentagon whose middle
vertex is lifted out of the plane of the other four, forming a shallow tent:

```
   before (vertex `a` rides above the best-fit plane of the face):

           a            a lifted by `ridge` above the plane
          / \           through the length-weighted center with
        e     b         the face's stored normal
        |     |
        d-----c

   after one pass (factor = 1):

         a'             every vertex projected orthogonally onto the
        / \             face plane; `a` drops onto the plane, the
       e'  b'           others (already near it) barely move.
       |    |           Same 5 verts, same 5 edges, same face;
       d'---c'          only coordinates changed.
```

The element counts are **invariant**: every vert/edge/face/loop and every
incidence is exactly as it was. The only observable change is the position
layer. This makes planar-faces'
equivalence contract (§8) a **position comparison on a fixed combinatorial
mesh**, exactly like [`SMOOTH_VERT.md`](SMOOTH_VERT.md) §2 and
[`TRANSFORM.md`](TRANSFORM.md) §8 — not the isomorphism-up-to-relabelling
comparison the constructive operators need.

`ΔV = ΔE = ΔF = 0`. Planar-faces adds **no Euler operator** of any kind.

---

## 3. The working set

### 3.1 The triangle skip

Before any flattening, the operator walks the input `faces` and builds its
working set. A face of exactly **three** sides is **skipped**: a triangle is
already planar (three points always lie on a plane), so flattening it is a
no-op and there is no meaningful plane to project onto. Triangles contribute
nothing — neither their plane nor their vertices enter the working set, and they
are never marked for re-flattening (§5.2).

Every face with **four or more** sides enters the working set: its plane center
is computed (§3.2), each of its vertices is registered as a movable vertex, and
the face itself is marked "to flatten". A parity implementation must apply the
triangle skip on the **face's side count**, not on whether the face *happens*
to be planar — a coplanar quad is still in the working set (and will simply not
move, because every vertex already lies on its own plane).

### 3.2 The frozen plane center

For each non-triangle face in the working set, the operator computes a **plane
center** once, up front, and stores it indexed by the face's position in the
input buffer. This center is the face's **length-weighted median**: each vertex
is weighted by the sum of the lengths of its two incident face edges, and the
center is the weighted mean of the vertex positions (the
`BM_face_calc_center_median_weighted` query,
[`BMESH_API.md`](../BMESH_API.md)). Concretely:

```rust
// Conceptual. Each loop vertex is weighted by (len(prev_edge) + len(this_edge)).
fn face_plane_center(f: Face) -> Vec3 {
    let mut acc = Vec3::ZERO;
    let mut total_weight = 0.0;
    for l in loops_of_face(f) {                 // BM_FACE walk
        let w = edge_length(l.prev.edge) + edge_length(l.edge);
        acc += position_of(l.vert) * w;
        total_weight += w;
    }
    if total_weight != 0.0 { acc * (1.0 / total_weight) } else { acc }
}
```

This center is computed **from the input geometry and never recomputed**, so
the plane *point* stays at its initial value as vertices move. The plane's
normal is fixed as well (§4.3).

---

## 4. The flatten step

Each iteration flattens every face still marked "to flatten". For one such face
the step is: build the face's plane, then for every vertex of the face compute
its orthogonal projection onto that plane and fold it into the vertex's running
mean target.

### 4.1 The face plane

The plane is a point-and-normal plane: the point is the frozen center (§3.2),
the normal is the face's stored normal `f.no` (§4.3). Written as the usual
4-component plane `(n, d)` with `d = -dot(n, center)` so that a point `p` is on
the plane when `dot(n, p) + d = 0`:

```rust
fn face_plane(center: Vec3, normal: Vec3) -> Plane {
    // normal is the face's stored normal (§4.3); center is frozen (§3.2)
    Plane { normal, d: -normal.dot(center) }
}
```

This is emphatically **not a least-squares best-fit plane**. The "best-fit"
framing in the operator's description refers to the fact that the
length-weighted median center plus the stored face normal *is* BMesh's working
notion of the face's representative plane — but it is computed directly from the
center and the normal, never solved for. A parity implementation must use the
stored normal (§4.3), not a least-squares-fitted plane normal.

### 4.2 The orthogonal projection and the running mean

For each vertex `v` of the face, project `v`'s **current** position orthogonally
onto the plane — slide it along the plane normal until it lies on the plane:

```rust
fn project_onto_plane(p: Vec3, plane: Plane) -> Vec3 {
    // signed distance of p from the plane, then step back along the normal
    let side = plane.normal.dot(p) + plane.d;
    p - plane.normal * side
}
```

Each face contributes one such projected point per incident vertex. A vertex
shared by several selected faces receives one projection from **each** of those
faces, and its target is the **arithmetic mean** of all of them — accumulated as
a running mean keyed on the vertex:

```rust
// Per iteration, before applying anything, accumulate projections per vertex.
struct VertTarget { co: Vec3, count: u32 }

fn accumulate(targets: &mut Map<Vert, VertTarget>, face: Face, plane: Plane) {
    for l in loops_of_face(face) {
        let projected = project_onto_plane(position_of(l.vert), plane);
        let entry = targets.entry(l.vert).or_insert(VertTarget { co: Vec3::ZERO, count: 0 });
        entry.count += 1;
        // incremental mean: blend the new projection in by 1/count
        entry.co = lerp(entry.co, projected, 1.0 / entry.count as f32);
    }
}
```

So a vertex on the interior of a flattened patch, shared by (say) four selected
faces, is pulled toward the **average of its four projections** — one onto each
face's plane. This averaging is what lets a connected patch converge: each
shared vertex compromises between the planes of all the faces that meet there,
and iterating drives the patch toward a configuration where all those planes
agree. For a vertex belonging to only one selected face, the mean is just that
single projection.

The running-mean update (`lerp(acc, projected, 1/count)`) is the standard
incremental-average form; a parity implementation may sum-then-divide instead,
as long as the result is the plain arithmetic mean over the **incident
selected-face count** for that vertex. The count is per face-incidence, so a
vertex appearing twice in the same face's loop cycle (a pathological
self-touching ngon) would be counted twice — mirror the loop walk rather than
deduplicating to be exact, though this only matters on degenerate input.

### 4.3 The center and the normal are both fixed for the whole call

Across iterations:

- The plane **point** (center) is the value computed from the input positions
  (§3.2). It does **not** move with the vertices.
- The plane **normal** is the face's stored normal, read each iteration. The
  operator writes no stored normal, and the framework refreshes none between
  iterations or on return ([`../BMESH.md`](../BMESH.md) §11.3). Every iteration
  reads the value the caller left.

So each face's plane is fixed for the whole call, and every non-triangle input
face is flattened on every pass (§5.2); iterations differ only in the positions
being projected. An implementation that recomputes the center or the normal
between iterations moves the plane and diverges from BMesh on any multi-pass
run.

The plane is the face's own geometric plane only if the caller's stored normal
was current at the call. When the caller refreshed normals before the call
([`../BMESH.md`](../BMESH.md) §11.1), the stored normal is the input face's
geometric normal. §7 gives what a stale or zero stored normal does.

---

## 5. The iteration loop and the factor blend

### 5.1 Applying one iteration

One iteration has three phases:

1. **Flatten phase.** Walk the operator's **input `faces` buffer**; for each
   face that is *both* in that buffer *and* still marked "to flatten", build its
   plane (§4.1), accumulate each vertex's projection into the per-vertex running
   mean (§4.2), then **clear that face's mark**. (The face re-enters the
   marked set in the apply phase, §5.2.) The walk is over the input
   buffer, not the marked set directly, which is why a mark on a face *outside*
   the input buffer is never acted on (§5.2).
2. **Apply phase.** Walk the accumulated per-vertex targets. For each vertex
   whose target differs from its current position by more than a small epsilon,
   lerp the vertex toward the target by `factor` and set `changed`. Then, for
   **every** vertex in the map, whether or not its target passed the test,
   re-mark its faces:

   ```rust
   for (v, target) in targets {
       if (target.co - position_of(v)).length_squared() > EPS_SQ {
           set_position(v, lerp(position_of(v), target.co, factor)); // §5.1 blend
           changed = true;
       }
       remark_faces_of(v);                                           // §5.2
   }
   ```

   A vertex whose target is within epsilon of where it already is is left
   untouched but still re-marks its faces. `changed` records that a target was
   off its position, not that a vertex moved: with `factor = 0` it is set
   while nothing moves. The epsilon is `1e-5`, compared as a squared distance
   (`1e-10`); a parity implementation should use the same value so the
   early-out (§5.3) fires at the same point.

3. **Re-mark phase** (folded into the apply phase above, §5.2).

The blend reads the vertex's **current** position (not a frozen snapshot from
before the iteration), but because every projection in the flatten phase was
computed *before* any vertex in this iteration was moved, the iteration is still
internally order-independent: all targets are accumulated first, then all
applied. The next iteration sees the moved positions.

### 5.2 Re-marking faces of the projected vertices

For every vertex in the iteration's target map, moved or not, every
**non-triangle** face incident to that vertex is re-marked "to flatten" for the
next iteration (walk the vertex's incident faces, the `FacesOfVert` iterator,
[`BMESH_API.md`](../BMESH_API.md), and mark each face whose side count is not
3). Triangles are never marked, in keeping with the skip (§3.1).

Every face flattened in an iteration has all its vertices in the target map, so
it re-marks itself. The marked input faces therefore never shrink: every
non-triangle input face is flattened on every pass until the early-out (§5.3).
An implementation that re-marks only around vertices that moved diverges on a
patch: a face whose vertices all stayed within epsilon drops out of the next
pass, and a shared vertex then averages fewer projections than BMesh's.

The walk marks **every** non-triangle face incident to the vertex, including
faces that were *not* in the original input set. A parity implementation must
mirror this exactly: walk each projected vertex's incident faces and mark each
non-triangle one, with no working-set membership test in the marking step.

The marks on non-input faces are harmless, but the reason is **not** that they
are visited-and-skipped: the flatten phase (§5.1) does not iterate the marked
set directly. It iterates the operator's **input `faces` buffer** and acts on a
face only when that face is *both* in the input buffer *and* currently marked.
A face that was marked by the incident-faces walk but is not in the input buffer
is therefore **never visited** — the input-buffer filter makes the extra mark
inert. This is why marking every incident face (rather than only working-set
members) is safe, and it is the behaviour to copy: an implementation that
"optimized" the re-mark into a working-set membership test would diverge on
shared-vertex fixtures where a projected vertex touches both an input face and a
non-input face, because BMesh marks both and the implementation would mark only
one — a difference that is invisible on the flatten output but is a real drift
in the bookkeeping, and a hazard if the filter is ever loosened.

### 5.3 The early-out

After the apply phase, if the `changed` flag stayed false (every target was
within epsilon of its current position), the loop **breaks immediately**,
before exhausting `iterations`. This is both an optimisation and
a determinism point: a single isolated face flattens in one pass, so a request
for 20 iterations on a lone pentagon does one real pass and then breaks. A
parity implementation must implement the early-out so that the converged result
(and the number of effective passes) matches; otherwise extra empty passes,
while harmless to the final position, can still differ in subtle float
accumulation if the implementation's epsilon or apply logic differs.

The running per-vertex accumulation is **reset between iterations**: each
iteration starts with an empty target map and rebuilds it from the input faces
marked at the end of the previous iteration.

---

## 6. Worked behaviour on a connected patch

The single-face case is simple: one pass with `factor = 1` drops every vertex
onto the face plane and the early-out fires next pass. The multi-face case is
where `iterations` earns its keep.

**A caveat first.** Planar-faces flattens each face toward **its own** plane,
never toward a shared global plane. So, with stored normals current at the call
(§4.3), a vertex moves only when at least one of its incident selected faces is
*itself* non-planar — i.e. that face's projection of the vertex differs from the
vertex's current position. Two **flat** quads sharing an edge and folded along
it into a "roof", with current stored normals, therefore do **not** move at
all: each quad is individually planar, so every corner already
lies on its own face's plane, every projection is the identity, and the
shared-edge verts receive two projections that are both just their current
position. The fold of the patch is irrelevant — the operator never sees the
crease, only each face's own planarity. (This is the same reason a coplanar quad
is a no-op, §7; it just extends to a folded *patch* of coplanar faces.) An
implementation must reproduce this no-op, not "relax the crease."

The case where `iterations` actually earns its keep is a patch whose individual
faces are non-planar and which share verts. Consider a curved grid where each
quad's four corners do **not** share a plane and the interior verts are each
shared by several selected faces. An interior vertex shared by four selected
faces receives **four** projections per iteration — one onto each incident
face's plane — and is pulled toward their average (§4.2). With `factor < 1`, one
pass eases each non-planar face toward flat; the next pass re-projects every
vertex onto the same fixed planes (§4.3, §5.2); and over `iterations` passes the
patch relaxes. The early-out
fires once a pass finds every target within epsilon of its vertex.

The convergence target is **not** a single global plane in general — it is the
fixed point of "every shared vertex sits at the mean of its incident faces'
projections, about each face's frozen center, with each face's stored normal." For
a symmetric patch this fixed point may be a flat configuration; for an asymmetric
or larger patch the operator simply iterates toward whatever fixed point that
coupled system has, which is why the result depends on `factor`, `iterations`,
and the fixed planes (§4.3) all together.

---

## 7. Edge cases

- **Triangle in the input set.** Skipped entirely (§3.1) — contributes no plane,
  its verts are not registered, it is never marked. A valid input that does
  nothing for that face. A face that is part triangle, part quad patch flattens
  only its non-triangle members; the triangles' verts move only insofar as they
  are *also* verts of a non-triangle face in the set.

- **Already-planar (coplanar) quad / ngon, stored normal current.** In the
  working set, but every vertex's projection equals its current position, so
  the first apply phase moves nothing, `changed` stays false, and the early-out
  fires after one pass (§5.3). Effectively a no-op, reached through the normal
  path rather than a special case.

- **Stale or zero stored normal.** The plane is built from whatever the caller
  left (§4.3). A stale normal gives a plane through the face's center that is
  not the face's own, so even a planar face moves: its vertices are pulled onto
  that tilted plane. A zero normal makes every projection the identity, so the
  face's vertices stay put (the degenerate-face bullet below).

- **`factor = 0`.** Every blend reproduces the current position, so nothing
  moves. On non-planar input `changed` is still set (§5.1), so the loop runs all
  `iterations` passes without moving anything. A position no-op (the select
  bookkeeping still runs). A valid input.

- **`factor = 1`.** Each vertex snaps fully onto its mean projection each pass.
  A single isolated face flattens completely in one pass; a connected patch
  takes several passes because the per-vertex averaging (§4.2) means no single
  pass lands every shared vertex on every incident face's plane at once.

- **`iterations <= 0`.** Zero passes — a no-op on positions.

- **`factor` outside `[0, 1]`.** Not clamped (§5.1): `factor > 1` overshoots
  past the projection, `factor < 0` moves away from it. Applied literally.

- **Degenerate / zero-area face.** A face whose vertices are collinear or
  coincident has a degenerate normal, and when the caller refreshed normals
  before the call that is its stored normal. The plane center's weighting (§3.2)
  guards against a zero total weight (an all-coincident face yields the
  accumulated point rather than a divide-by-zero), but the *projection* (§4.2)
  uses the stored normal — and the framework's normal-fallback convention is
  exact and load-bearing here. A zero-area face's refreshed normal is **not** a
  fixed-axis fallback and **not** a `NaN`-producing raw normalisation; it is the
  **all-zero vector `(0, 0, 0)`**, set by the `normalize_or_zero` guard that
  tests the squared length against `1.0e-35` and stores `(0, 0, 0)` when it
  fails ([`../BMESH.md`](../BMESH.md) §11.1.4 — the convention lives there; this
  guide cross-references it rather than restating it).

  The consequence for *this* operator is that the projection collapses to the
  **identity**. The orthogonal projection (§4.2) is
  `p - (dot(n, p) + d) * n` with `n = (0, 0, 0)` and `d = -dot(n, center) = 0`,
  so the signed-distance term is `0` and `p - 0 * n = p`: every vertex of a
  degenerate face projects onto **itself**. Its running-mean target is therefore
  its own current position, the apply phase (§5.1) finds no vertex past the move
  epsilon, and the degenerate face contributes nothing — its verts **stay put**
  (unless they are also verts of a *non-degenerate* selected face that moves
  them). A degenerate face is thus a no-op in the same family as a coplanar quad
  (above), reached through the normal path: it is in the working set, but every
  projection is the identity. A parity implementation that produced a `(0,0,0)`
  stored normal via `normalize_or_zero` gets this for free; one that produced a
  `NaN` normal would drive the projection to `NaN` and diverge on every
  degenerate face. Degenerate faces are a parity *hazard*, not a meaningful
  flatten — the contract is "match BMesh" (which, with the `(0,0,0)` fallback,
  means "leave the degenerate face's verts where they are").

- **Isolated / loose vertex.** Not reachable as a vertex of a selected face
  (a loose vert belongs to no face), so it is never registered and never moves.

- **Empty `faces`.** Nothing is registered; zero passes have any effect; a
  no-op. A valid input.

- **All-triangle input.** Every face skipped (§3.1); the working set is empty; a
  no-op.

---

## 8. Equivalence and testing

Two planar-faces implementations are compatible if, for every
`(faces, iterations, factor)` and input mesh, the post-operator meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — and
because planar-faces changes no topology, the isomorphism reduces to a
**position comparison on a fixed combinatorial mesh**, exactly like
[`SMOOTH_VERT.md`](SMOOTH_VERT.md) §8 and [`TRANSFORM.md`](TRANSFORM.md) §8. The
observable contract:

- **Topology** — identical to the input: same vert/edge/face/loop count, same
  incidence, same loop cycles. A regression that created, dropped, or reordered
  any element is wrong. (Element-count invariance is the cheap first pin.)
- **Positions** — each moved vertex at its iteratively-flattened position;
  each untouched vertex (triangle-only verts, verts of unselected faces) at its
  input position. Position equality is within the canonical quantisation epsilon
  (the projection + lerp accumulation is float arithmetic, and a multi-iteration
  patch accumulates rounding, so the comparison must tolerate the canonical
  epsilon — see §8.1).
- **Customdata** — **byte-identical** to the input on every layer. A pure
  position edit touches no customdata layer (the same contract
  [`TRANSFORM.md`](TRANSFORM.md) §5.2 spells out).
- **`geom.out`** — **empty** (§1.1). An implementation that populated it
  diverges from BMesh.
- **Normals** — not recomputed: every stored normal is returned as the caller
  left it (§1.1). Only pinned if the canonical form captures stored normals,
  and the canonical normal reduces up-to-sign
  ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)), so most scaffolds rely on
  the topology+position pin rather than normals.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Headline single-face flatten.** Flatten one non-planar ngon (e.g. the
  `nonplanar_pentagon(ridge)` fixture, whose apex rides above the plane of the
  other vertices) with `factor = 1` and `iterations` large enough to converge.
  Pins the projection-onto-plane core (§4): the lifted apex drops onto the face
  plane. The headline case.

- **`factor = 0` is a no-op.** The same fixture with `factor = 0`; confirms the
  operator round-trips a zero blend without disturbing positions (§7) — the
  lower bound of the behaviour.

- **`iterations = 0` is a no-op.** The same fixture with `iterations = 0`;
  confirms zero passes leave the mesh untouched (§7).

- **Triangle skip.** A fixture mixing a triangle and a non-planar ngon (e.g.
  `pentagon_and_triangle`) with both selected; the triangle's vertices that are
  *not* shared with the ngon must be unchanged, while the ngon flattens (§3.1,
  §7). Pins the side-count skip.

- **Connected-patch convergence.** A patch of **non-planar** faces sharing verts
  (e.g. `twisted_quad_pair_shared_edge(twist)`, two quads sharing an edge where
  each quad is an individually non-planar saddle, so the shared-edge verts belong
  to two non-planar faces) with the patch selected, a mid `factor`, and enough
  iterations to relax; pins the shared-vertex averaging (§4.2) and the iteration
  loop / early-out (§5). The shared verts move toward the mean of their incident
  faces' projections. **Contrast** with a folded patch of *individually planar*
  faces (e.g. `folded_two_quads(angle)`): each flat quad already lies on its own
  plane, so the folded patch is a **no-op** (§6) — motion requires a face to be
  non-planar, not the patch to be folded.

- **Coplanar quad no-op.** An already-flat quad selected; every projection
  equals the input, the early-out fires after one pass, nothing moves (§7).
  Pins that the skip is on side count, not planarity (a coplanar quad is *in*
  the set but simply doesn't move).

- **Degenerate / zero-area face no-op.** A zero-area, non-triangle face (e.g.
  the `degenerate_quad_sliver` fixture — a 4-sided sliver with parallel
  diagonals, so it is *not* triangle-skipped on side count) selected and
  flattened with `factor = 1`, with normals refreshed before the call. Its
  stored normal is then `(0, 0, 0)` ([`../BMESH.md`](../BMESH.md) §11.1.4), so
  every projection is the identity and
  the face's verts stay put (§7). Pins that the operator reaches the degenerate
  face through the normal path — in the working set, but a no-op — rather than
  producing `NaN` positions from a raw-normalised degenerate normal.

- **Customdata untouched.** A fixture decorated with vert / face / loop CD
  layers, flattened by a non-trivial `factor`, with the layers captured via the
  layer-aware canonical form. Pins the position-only contract: the CD values
  survive the flatten unchanged. Only pinned if the canonical form captures the
  relevant layer kinds (§8.1).

### 8.1 Canonical-form coverage note

The position and topology cases are pinned by the standard topology-only
canonical form (which compares quantised positions as the vertex bucket key, so
a wrong flattened position lands a vert in a different bucket and the comparison
fails). Because the flatten accumulates float error over multiple iterations,
the canonical quantisation epsilon must be loose enough to tolerate the
accumulation while still catching a genuinely wrong trajectory; the headline
fixtures should be sized so the converged positions are well-separated from a
wrong result. The **customdata** axis needs the layer-capturing canonical form
(`from_*_with_layers`) — a topology-only comparison cannot see a CD value that
diverged at otherwise-identical topology (the same coverage caveat
[`TRANSFORM.md`](TRANSFORM.md) §8.1 describes). The **normals** axis is reduced
up-to-sign by the canonical form, so a scaffold should rely on the
topology+position pin for the flatten rather than on the normal capture.

---

## 9. Relationship to neighbouring operators

- **smooth-vert** ([`SMOOTH_VERT.md`](SMOOTH_VERT.md)) is the other
  connectivity-aware position-only relaxation. The contrast is instructive:
  smooth-vert pulls each vertex toward the **average of its edge-neighbours'
  positions** (a Laplacian step), while planar-faces pulls each vertex toward
  the **average of its orthogonal projections onto its incident faces' planes**.
  Smooth-vert flattens *bumps between verts*; planar-faces flattens *faces*.
  Both share the position-only / no-Euler-operator shape and the
  position-comparison equivalence contract (§8), which is why this guide
  mirrors that one's structure. They differ in two ways. Smooth-vert is one
  pass per call (its iteration is the caller's loop), whereas planar-faces
  owns its iteration loop internally via the `iterations` parameter (§5).
  Smooth-vert refreshes normals on return and planar-faces does not
  ([`../BMESH.md`](../BMESH.md) §11.3).

- **transform / translate / scale / rotate** ([`TRANSFORM.md`](TRANSFORM.md) and
  siblings) apply a fixed per-vert affine map that ignores connectivity;
  planar-faces' per-vert target depends on the vert's incident faces and their
  frozen centers, coupling neighbouring verts through the shared-face averaging
  (§4.2) the way smooth-vert couples them through the neighbour average. All
  share the position-only equivalence contract.

- **connect-verts-nonplanar / make-planar tools** — planar-faces is the
  *flattening* counterpart to the operators that *detect or split* non-planar
  faces ([`CONNECT_VERTS_NONPLANAR.md`](CONNECT_VERTS_NONPLANAR.md)). Where
  connect-verts-nonplanar adds an Euler operator (a diagonal that triangulates a
  non-planar ngon into planar pieces), planar-faces changes **no** topology and
  instead moves the existing vertices until the ngon *is* planar. They are two
  answers to "this face isn't flat": split it, or flatten it.

- **recalc-face-normals** ([`RECALC_FACE_NORMALS.md`](RECALC_FACE_NORMALS.md))
  is one way a caller sets the stored normals planar-faces reads (§4.3) and
  leaves stale (§1.1).
