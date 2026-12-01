# Beautify Fill

This document describes the **beautify-fill** operation: given an existing
patch of triangles, **rotate its interior diagonals** to a better-shaped (more
Delaunay-like) triangulation, and keep rotating until no rotation improves the
patch any further. It creates **no** vertices, edges, or faces and deletes
none either — the vertex set, the patch boundary, and the triangle *count* are
all invariant. The only thing that changes is *which* interior diagonal is
present at each shared edge.

It is the standalone form of the same "beautify pass" that
[`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §6 runs (under `use_beauty`) and that the
triangulate operator's Beauty methods run on a freshly-cut n-gon. Where those
callers beautify a triangulation they *just produced*, beautify-fill beautifies
an *arbitrary* triangle set the caller hands it on the live mesh, flipping only
the edges the caller declares rotatable.

```
   input: a strip of two triangles with a "wrong" diagonal
                                       after beautify (diagonal rotated):

        b                                      b
       /|\                                    / \
      / | \                                  /   \
     /  |  \                                /     \
    a   |   c          ===>               a ------- c
     \  |  /                                \     /
      \ | /                                  \   /
       \|/                                    \ /
        d                                      d

   shared edge b-d gives long, thin triangles            shared edge a-c gives
   (a,b,d) and (b,c,d); the dihedral / area metric        fatter, better-shaped
   prefers the other diagonal                             triangles (a,b,c)(a,c,d)
```

(The corners `a, b, c, d` in this figure correspond to `v1, v2, v3, v4` in §2's
vertex naming — `a↔v1`, `b↔v2`, `c↔v3`, `d↔v4` — so the "wrong" shared edge
`b-d` here is the current diagonal `v2-v4` there.)

The single most important fact about this operator, and the one a faithful
port must reproduce exactly, is in **§4**: the rotation is a *greedy local
hill-climb under a specific beauty cost metric*, driven by a **min-cost
worklist** with a **per-edge visited-state guard** that prevents the rotations
from cycling forever. The output is therefore *deterministic for a given input
and metric*, but it is **not** guaranteed to be the global Delaunay optimum
(§8): it is a local minimum the greedy descent settles into.

The rotation surgery itself — the Euler-operator-level relinking that removes a
shared diagonal and re-creates the opposite one — is **not** redescribed here;
it is the edge-rotate primitive documented in [`ROTATE_EDGES.md`](ROTATE_EDGES.md)
§2 (`BM_edge_rotate`, [`../BMESH_API.md`](../BMESH_API.md) §5). This document
covers only what beautify-fill adds *on top of* that primitive: which edges are
eligible (§3), the beauty cost metric that decides whether to rotate (§4), and
the convergence loop that orders and terminates the rotations (§5).

---

## 1. Parameters

At the operator (BMOP) level beautify-fill takes two element buffers and two
knobs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | face set | (required) | The triangle patch to beautify. Only faces that are triangles participate; any non-triangle in the set is **ignored** (it is silently dropped from consideration — §3). A face being in this set is what makes its shared edges *eligible* to rotate. |
| `edges` | edge set | (required) | The edges that are **allowed** to rotate. An edge rotates only if it is in this set *and* passes the §3 eligibility gates. Any edge **omitted** from this set is a **constraint edge** — it is never rotated, regardless of how beneficial a rotation would be. This is the operator's protection mechanism (§6). |
| `use_restrict_tag` | bool | `false` | When set, an edge rotates only when its two **opposite corner vertices** (the apexes of the two flanking triangles, §2) differ in their tag state — one tagged, one not. This confines rotation to the seam between a tagged and an untagged region (§6.2). |
| `method` | int enum | `AREA` (0) | Which beauty metric decides a rotation: `AREA` (0) — an area-over-perimeter ratio test on the projected quad (§4.2); `ANGLE` (1) — a dihedral-angle test between the two triangles' normals (§4.1). The slot has **no initialiser**, so an unset `method` zero-inits to `AREA` (0); `ANGLE` is the explicit opt-in. (The in-tree triangulate caller invokes beautify-fill without setting `method`, so it runs the AREA metric — consistent with the AREA-only per-polygon path of §1.1.) The two metrics agree on most configurations but can disagree on the borderline ones. |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `geom.out` | mixed element set (edges ∪ faces) | Every edge that was **actually rotated**, plus the two faces flanking each such edge (the faces whose corner-set changed). An edge that was eligible but never beneficial to rotate is **not** reported; a patch that was already optimal yields an **empty** `geom.out` (§8). |

There is no vertex slot and no new geometry of any kind: beautify-fill is a
pure re-triangulation in place.

### 1.1 Relationship to the per-polygon beauty pass

loopmesh already carries a beauty pass for the *triangle-fill / triangulate*
callers: the 2D, single-simple-polygon `beautify_polygon` /
`beautify_polygon_protected` over a coordinate array and a triangle-index array.
The standalone `beautify_fill` operator is a **superset** of that machinery, and
the two share exactly one thing — the **AREA cost metric** — while differing in
several load-bearing ways:

| | Per-polygon beauty pass (triangle-fill `use_beauty`) | Standalone `beautify_fill` operator |
|---|---|---|
| Domain | One simple polygon, given as a 2D coordinate array + triangle indices | An arbitrary triangle patch on the **live mesh**, given as face + edge sets |
| Rotation | Index swap in a private half-edge array (no mesh touched until commit) | `BM_edge_rotate` directly on the live radial cycles (§3) |
| Metric | AREA only, computed once in a fixed 2D frame | AREA **or** ANGLE (§4); the 3D quad is re-projected per edge for AREA |
| Cycle guard | **No per-edge visited-state set** — working in one fixed 2D frame lets it skip the per-edge state set (the real saving). It is *not* strictly monotone, so it still suppresses near-tie ping-pong, but with a small area-scaled negative-cost epsilon rather than a state set | **Required** — per-edge re-projection (AREA) and the dihedral metric (ANGLE) are not globally monotone, so a per-edge **visited-state set** is needed to stop ping-ponging (§5.2) |
| Holes | None — boundary is the single index cycle | The patch may be any face set; "boundary" is *whatever is not in the `edges` rotatable set* (§6) |

The practical consequence for a loopmesh port: the AREA cost kernel is already
written (`beautify_quad_cost` / `beautify_quad_cost_2d` / `_ex`), and can be
reused verbatim. What beautify-fill adds is (a) the **ANGLE** metric (§4.1),
(b) the live-mesh edge-rotation driver in place of the half-edge array, and
(c) the **visited-state cycle guard** (§5.2), which on the live mesh replaces
the cheaper fixed-frame cost-epsilon the 2D pass relies on to avoid
ping-ponging.

---

## 2. The structural picture

Beautify-fill operates on **manifold interior edges** of the patch. The unit it
reasons about is a **diagonal-of-a-quad**: a shared edge `e` whose two flanking
triangles together form a quadrilateral, with `e` as one of the quad's two
diagonals.

Name the quad's four corners so the geometry is unambiguous in the rest of this
document:

```
   The flanking quad of a rotatable edge e (its current diagonal is v2-v4):

              v1                       v1, v3 : the two "opposite corner"
             /  \                               (apex) vertices — one per
            /    \                               flanking triangle, neither on e
          v2------v4    <- e          v2, v4 : the two endpoints of e itself
            \    /
             \  /                     current triangles : (v1,v2,v4) and (v2,v3,v4)
              v3                       candidate diagonal: v1-v3
                                       candidate triangles: (v1,v2,v3) and (v1,v3,v4)
```

Rotating `e` replaces the diagonal `v2-v4` with `v1-v3`: the two triangles
`(v1,v2,v4)` and `(v2,v3,v4)` become `(v1,v2,v3)` and `(v1,v3,v4)`. The four
boundary edges of the quad (`v1-v2`, `v2-v3`, `v3-v4`, `v4-v1`) are untouched;
only the interior diagonal moves. No vertex is created or destroyed; the quad's
outline is invariant.

The radial-cycle consequence (relinking) is exactly the edge-rotate primitive's
([`ROTATE_EDGES.md`](ROTATE_EDGES.md) §2): the rotated edge ends up between the
two *re-cornered* triangles, the four boundary edges each swap one of their two
radial faces for the rotated counterpart, and the two opposite-corner vertices
gain the new diagonal in their disk cycles. Beautify-fill never invents this
surgery — it only *decides* which eligible edges to put through it, and in what
order.

Beautify-fill always rotates with `ccw` false. The face on the rotated edge's
radial-entry loop is therefore the join's first face `J`
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge
rotate"). Both new triangles take `J`'s face customdata, material index and
stored normal. The element flags (smooth, hidden, select) go back per input:
the new triangle on the new diagonal's radial-entry loop gets `J`'s, and the
triangle keeping the joined face's handle gets the other face's. With `ccw`
true the other face would be `J`, so the new triangles' first loops, per-face
data and flags would differ.

The operator carries the framework's normals-refresh flag
([`../BMESH.md`](../BMESH.md) §11.3). Run as the outermost operator, it returns
with every stored normal in the mesh recomputed. Run nested, as inside
triangle-fill's `use_beauty` pass, it gets no refresh, and the rotated
triangles keep `J`'s normal until an outer operator carrying the flag returns.

---

## 3. Edge eligibility

An edge is a rotation candidate only if **all** of the following hold. The
gates are checked up-front (to seed the worklist) and re-checked implicitly each
time the rotate primitive is asked to fire.

1. **In the `edges` input set.** Constraint edges (everything not in `edges`)
   are excluded outright (§6).
2. **Manifold.** The edge has exactly two faces on its radial cycle
   (`BM_edge_is_manifold`, [`../BMESH_API.md`](../BMESH_API.md) §6). A boundary
   edge (one face) or a non-manifold edge (three-plus faces) has no well-defined
   flanking quad and is skipped.
3. **Both flanking faces are input triangles.** Each of the two faces on the
   radial cycle must be (a) a triangle and (b) a member of the `faces` input
   set. An edge between a patch triangle and an outside face — or between a
   patch triangle and a patch *quad* — is not rotated. This is what keeps
   beautify-fill confined to the triangle patch the caller named.
4. **Rotation is geometrically legal** — the edge-rotate validity guard
   (`BM_edge_rotate_check`, [`../BMESH_API.md`](../BMESH_API.md) §5;
   [`ROTATE_EDGES.md`](ROTATE_EDGES.md) §3). The decisive sub-check for
   beautify-fill is the **no-double guard**: if the candidate diagonal `v1-v3`
   already exists as an edge in the mesh, rotating would create a duplicate edge,
   so the rotation is refused (the primitive is invoked with its
   "check-exists" flag).
5. **Not degenerate-flipping** — beautify-fill always sets a **degenerate-lock**
   flag, but it is the **cost metric** (§4), not the rotate primitive, that
   consumes it. A rotation that would flip a face's orientation (turn the quad
   inside-out) or collapse it to a sliver is kept *out of the worklist* because
   the metric returns its "never rotate" sentinel for that candidate — the flip
   is never enqueued, so the rotate primitive is never asked to perform it. The
   predicate is therefore **not** the 3D per-corner orientation test of
   [`ROTATE_EDGES.md`](ROTATE_EDGES.md) §3.3; it is the metric's own degeneracy
   test — the AREA kernel's 2D signed-area winding-flip / tiny-area check (§4.2),
   and the ANGLE metric's candidate zero-normal check (§4.1). This is what stops
   the iterative descent from rotating through a sliver into a folded state.
6. **(Under `use_restrict_tag` only) the two opposite corners differ in tag.**
   See §6.2.

A face that fails (3) because it is **not a triangle** is simply never marked,
so none of its edges become candidates; beautify-fill does not error on a mixed
patch, it just beautifies the triangle-only sub-patch (§8).

---

## 4. The beauty cost metric

For an eligible edge, the metric answers one question: *does rotating to the
other diagonal make the local pair of triangles better-shaped?* It returns a
**cost** — a signed number that is **negative when the rotation is an
improvement** and non-negative (or a large sentinel) when it is not. The
descent (§5) only ever rotates edges whose cost is negative, most-negative
first.

Both metrics take the quad's four corners in the §2 layout — `v1, v2, v3, v4`,
with the current diagonal `v2-v4` and the candidate diagonal `v1-v3`. The two
metrics do **not** share a single arithmetic ordering. The contract they share
is only the *sign convention*: **a negative cost means the rotation improves the
patch** (and the descent of §5 only ever rotates negative-cost edges). They
reach that sign from opposite orderings, because they optimise opposite
quantities — the ANGLE metric *minimises* a dihedral angle, so its cost is
`angle_after − angle_before` (§4.1), while the AREA metric *maximises* an
area-over-perimeter ratio, so its cost is `fac_before − fac_after` (§4.2). Do
not assume a unified "after − before" formula — that ordering is correct only
for ANGLE; the per-metric ordering is given in §4.1 and §4.2. The corner
geometry is read off the rotated edge's two radial loops, so the quad
orientation is intrinsic to the mesh, not supplied by the caller.

### 4.1 The ANGLE metric (opt-in)

The ANGLE metric measures the **dihedral angle** between the two flanking
triangles — the angle between their face normals — and prefers the diagonal
that makes the pair *flatter* (smaller dihedral angle), which on a planar patch
is the more Delaunay-like, fatter-triangle choice.

```
   cost_angle(v1, v2, v3, v4):
       # current state: diagonal v2-v4, triangles (v2,v3,v4) and (v2,v4,v1)
       n_a := unit_normal(v2, v3, v4)
       n_b := unit_normal(v2, v4, v1)
       angle_before := angle_between(n_a, n_b)      # dihedral across v2-v4

       # candidate state: diagonal v1-v3, triangles (v1,v2,v3) and (v1,v3,v4)
       n_c := normal(v1, v2, v3)
       n_d := normal(v1, v3, v4)
       if n_c is zero-length or n_d is zero-length:
           return SENTINEL_NEVER     # candidate is degenerate, never rotate
       angle_after := angle_between(unit(n_c), unit(n_d))   # dihedral across v1-v3

       return angle_after − angle_before
```

A negative return means the candidate diagonal gives a *smaller* dihedral angle
(flatter, fatter triangles) — an improvement — so the descent will consider
rotating. If either candidate triangle is degenerate (zero-area, hence a
zero-length normal), the metric returns the "never rotate" sentinel so the
descent leaves the edge alone. Note the metric only guards the *candidate*
state for degeneracy here; the *current* state's degeneracy is handled by the
§3 eligibility guard before the metric is ever called.

### 4.2 The AREA metric (default)

The AREA metric is the same kernel the per-polygon beauty pass uses (§1.1;
loopmesh `beautify_quad_cost` / `beautify_quad_cost_2d_ex`). It works in 2D, so
it first **projects** the quad onto a plane, then scores each diagonal by an
**area-over-perimeter ratio** summed across that diagonal's two corner
triangles.

**Projection.** Derive a plane normal from the two *current-diagonal* corner
triangles' cross products (their unnormalised sum), and project all four corners
onto that plane. Deriving the normal from the current triangles (rather than a
cached face normal) makes the score independent of normal-cache state, and the
sum's length doubles as a scale factor for the degeneracy tolerance. If that sum
is zero-length (the quad is fully degenerate), bail with the "never rotate"
sentinel.

**Scoring.** For each diagonal, take its two corner triangles' doubled signed
areas and their perimeters, and form, per triangle, `|area| / perimeter`; sum
the two. Call the current-diagonal sum `fac_before` and the candidate-diagonal
sum `fac_after`. The cost is `fac_before − fac_after` — negative when the
candidate's triangles have the better area-to-perimeter shape (fatter, more
equilateral).

**Degeneracy guards** (applied in the 2D frame, in this order):
- If the **candidate** diagonal's two corner triangles disagree on signed
  winding (the quad is non-convex along `v1-v3`), or either is below a tiny
  zero-area epsilon, return the "never rotate" sentinel — the candidate is
  invalid.
- If the **current** diagonal's two corner triangles disagree on signed winding
  (the quad is *already* non-convex along `v2-v4`): under the degenerate-lock
  that beautify-fill always sets (§3 gate 5), return the "never rotate"
  sentinel; otherwise this would return the "always rotate" sentinel
  (`−∞`-style) to escape the bad state. Because beautify-fill locks
  degenerates, it takes the bail branch.
- If the current triangles are valid-winding but below the zero-area epsilon,
  return "always rotate" — a sliver is worth escaping even under the lock,
  since its area is genuinely (near) zero rather than flipped.

```
   cost_area(v1, v2, v3, v4):
       n := project_normal_from_current(v2, v3, v4, v1)   # unnormalised sum
       if |n| == 0: return SENTINEL_NEVER
       (p1, p2, p3, p4) := project_onto_plane(n, v1, v2, v3, v4)

       # 1. CANDIDATE diagonal p1-p3 must be a valid convex split — checked
       #    FIRST, so a degenerate / flipped candidate vetoes with NEVER before
       #    any current-state "always rotate" branch can fire.
       if winding(p1,p2,p3) and winding(p1,p3,p4) disagree, or either tiny:
           return SENTINEL_NEVER

       # 2. CURRENT diagonal p2-p4. A flipped (disagreeing-winding) current
       #    state is locked to NEVER (beautify-fill always locks degenerates,
       #    §3 gate 5); a valid-winding-but-tiny current sliver is worth
       #    escaping, so it returns ALWAYS.
       if winding(p2,p3,p4) and winding(p2,p4,p1) disagree:   # current flipped
           return SENTINEL_NEVER                               # (locked)
       if winding(p2,p3,p4) or winding(p2,p4,p1) tiny:         # current sliver
           return SENTINEL_ALWAYS

       fac_before := area_over_perimeter(p2,p3,p4) + area_over_perimeter(p2,p4,p1)
       fac_after  := area_over_perimeter(p1,p2,p3) + area_over_perimeter(p1,p3,p4)
       return fac_before − fac_after
```

The two metrics typically agree, but on borderline (near-co-circular) quads the
choice of `method` can flip which diagonal wins, so a parity-faithful port must
honour the `method` parameter rather than picking one metric. The areas in the
AREA metric are doubled signed areas throughout — since only *ratios* are
compared, the factor of two is harmless and the kernel never bothers halving.

---

## 5. The convergence loop

The descent is a **greedy, min-cost-first worklist** with **per-edge
cycle-prevention**. It is structurally the heap-sweep of
[`ROTATE_EDGES.md`](ROTATE_EDGES.md) §4.2 (a min-heap of edges keyed by cost,
re-scoring the local neighbourhood after each rotation), specialised with the
beauty metric of §4 and the visited-state guard of §5.2.

### 5.1 The worklist

```
   beautify_fill(patch_faces, rotatable_edges, method, restrict_tag):
       mark every triangle in patch_faces                       # §3 gate 3

       worklist := empty min-heap keyed by cost                 # most-negative first
       state[e] := empty set, for each eligible edge e          # §5.2 visited states

       # seed
       for e in rotatable_edges that pass §3 gates 1-6:
           c := cost(e, method)                                 # §4
           if c < 0:                                            # only improvements
               worklist.insert(e, c)

       # descend
       while worklist not empty:
           e := worklist.pop_min()                              # greediest improvement
           left := current_state(e)                             # state we are about to leave (§5.2)
           e' := rotate(e)                                      # §2 surgery; may be refused
           if e' is None:                                       # guard refused (§3 gate 4/5)
               continue
           state[e'].insert(left)                               # record the just-left state (§5.2)
           mark e' and its two faces as output (geom.out)       # §1
           for n in the four boundary edges of e''s flanking quad:
               rescore(n)                                       # §5.3
```

The heap is keyed so the **most beneficial** (most-negative-cost) rotation
fires first; this is the greedy choice that makes the result deterministic for a
given input + metric. Only edges with a *negative* cost are ever in the heap, so
the loop terminates the moment no rotation improves anything (the "already
optimal" fast exit — an already-optimal patch never enters the loop body at
all, and `geom.out` comes back empty).

### 5.2 Cycle prevention — the visited-state set

A diagonal can be rotated, then a neighbouring rotation can change the local
geometry so the *original* diagonal again looks beneficial, and the descent
could ping-pong between the two states forever. The per-polygon 2D pass avoids
this more cheaply — a single fixed 2D frame plus a small area-scaled
negative-cost epsilon suppresses near-tie ping-pong without any per-edge state
set — but the live-mesh operator needs the explicit guard: per-edge
re-projection (AREA) and the dihedral metric (ANGLE) are not globally monotone,
so the cost-epsilon trick alone does not bound the descent.

The guard is a **per-edge set of previously-occupied states**. A state is the
edge's *combinatorial signature*: the unordered pair of its two endpoint
vertices together with the unordered pair of its two opposite-corner (apex)
vertices — `({v2,v4}, {v1,v3})` in the §2 layout. After a successful rotation,
the signature the edge *just left* — its state immediately **before** that
rotation — is added to its set. Before re-admitting an edge to
the worklist (§5.3), the descent computes what the edge's signature *would
become if rotated* (which is the same pair with the endpoint-pair and apex-pair
roles swapped) and **refuses** to enqueue it if that target signature is already
in the set — the descent occupied that state before, left it, and must not
return to it.

```rust
// signature of edge e in its CURRENT state
struct EdgeState { endpoints: SortedPair, apexes: SortedPair }

fn current_state(e) -> EdgeState {
    EdgeState { endpoints: sorted(v2, v4), apexes: sorted(v1, v3) }
}
// the state e would land in IF rotated: endpoints and apexes trade roles
fn rotated_state(e) -> EdgeState {
    EdgeState { endpoints: sorted(v1, v3), apexes: sorted(v2, v4) }
}

// record step (on a successful rotation, §5.1): remember the state the edge is
// leaving — its signature *before* this rotation. That just-left state is
// exactly the state the edge would rotate back into next.
let left = current_state(e);   // captured before the rotation fires
rotate(e);
state[e].insert(left);

// re-admission guard (used in rescore, §5.3): refuse to rotate when doing so
// would land the edge back in a state it has already occupied and left.
if state[e].contains(rotated_state(e)) {
    // rotating now would re-enter a state we previously left — do not return
    skip;
}
```

Recording the just-left (pre-rotation) state on every rotation is
sufficient to break cycles: a rotation that would re-enter any state the edge
has already occupied and left is refused, so the descent is monotone *over the
finite set of per-edge states* and must terminate. In particular this forbids
the immediate ping-pong — the instant an edge rotates out of a state, that
state is in its set, and the edge's would-rotate-back target *is* that state,
so the back-rotation is refused on the very next visit. The vertex identities used in the
signature are the elements' stable indices, so a port needs an up-to-date
element-index table over the patch's vertices before the descent (the BMESH
[`../BMESH.md`](../BMESH.md) index/dirty-bit model).

### 5.3 Local re-scoring after a rotation

A rotation changes the shapes of the two flanking triangles, which changes the
beauty cost of their *other four edges* — the four boundary edges of the
flanking quad (`v1-v2`, `v2-v3`, `v3-v4`, `v4-v1` in §2). After each successful
rotation, the descent **re-scores exactly those four edges** (no others can have
changed) and updates their heap entries:

- If a re-scored edge is not in the rotatable set, skip it (it was never a
  candidate).
- If rotating it would re-enter a visited state (§5.2), remove it from the heap
  and do not re-add it.
- Otherwise recompute its cost; if now negative, (re)insert/update it in the
  heap at the new cost; if non-negative, remove it from the heap.

This bounded re-score (four edges per rotation) is what keeps the descent cheap
— it never rescans the whole patch — and matches the heap-sweep discipline of
[`ROTATE_EDGES.md`](ROTATE_EDGES.md) §4.2. The rotated edge itself is also a
candidate for future rotation, but only subject to its own visited-state guard,
which is what stops it bouncing straight back.

---

## 6. Constraint edges — protecting edges from rotation

Beautify-fill never consults a separate "locked" flag. Protection is purely by
**membership**: an edge is rotatable iff it is in the `edges` input set *and*
passes §3. There are three protection mechanisms, in decreasing order of how a
caller typically uses them.

### 6.1 Omission from the `edges` set (the primary mechanism)

The caller decides exactly which edges may rotate by what it puts in the `edges`
buffer. Any edge left out is a **constraint edge** and is never touched. This is
how the triangulate / triangle-fill callers protect the *original boundary* of a
fill while beautifying only the interior diagonals: they pass the patch's new
faces in `faces` and pass the **complement of the boundary** in `edges` (every
edge *except* the marked constraint edges). The boundary edges, being absent
from `edges`, are immovable; only the freshly-created interior diagonals are
eligible.

### 6.2 The `use_restrict_tag` seam restriction

When `use_restrict_tag` is set, an otherwise-eligible edge rotates only if its
two **opposite corner** vertices (`v1` and `v3`, the apexes) differ in their tag
state — exactly one of them tagged. This restricts rotation to edges that
straddle the seam between a tagged region and an untagged one, leaving rotations
*within* either region alone. (A caller that bridges two regions and only wants
the join seam re-triangulated uses this.) The check is part of the metric's
front-gate: when both apexes share a tag state, the metric returns the "never
rotate" sentinel so the edge never enters the worklist.

### 6.3 The structural gates as implicit constraints

Even for an edge in the `edges` set, the §3 gates 2–5 act as constraints: a
non-manifold edge, an edge bordering a non-triangle or non-patch face, an edge
whose rotation would duplicate an existing edge, and an edge whose rotation
would flip a face are all left in place. A loopmesh port must treat all three
mechanisms as the *combined* definition of "rotatable" — there is no separate
constraint list to consult.

---

## 7. The structural picture of the output

Because beautify-fill is a pure re-triangulation:

- **The vertex set is invariant** — no vertex is created, moved, or deleted.
- **The patch boundary is invariant** — boundary edges (and any constraint
  edge) are never rotated, so the outline of the patch is unchanged.
- **The triangle count is invariant** — every rotation turns two triangles into
  two triangles. The number of faces in the patch never changes.
- **Only interior diagonals move** — the set of *which* shared edges exist
  changes; the count of interior edges is unchanged (each rotation removes one
  diagonal and adds one).

`geom.out` reports the *touched* subset: every edge that was actually rotated
and the two faces flanking each. An edge rotated twice (descent revisited it)
appears once; the faces flanking it appear once each.

---

## 8. Edge cases

- **Already-optimal patch.** If no eligible edge has a negative cost, the
  worklist is empty from the start, no rotation fires, and `geom.out` is empty.
  This is the common case for a patch that arrived already Delaunay-like.
- **Empty / single-triangle input.** A patch with no manifold interior edge
  (a lone triangle, or disjoint triangles sharing no edge) has no candidate
  edges; the operator does nothing.
- **Non-triangle faces in `faces`.** A quad or n-gon in the input is ignored
  (§3 gate 3). Its edges never become candidates, and an interior edge between a
  triangle and a non-triangle is not rotated. Beautify-fill does **not**
  triangulate the n-gon first; it only beautifies the already-triangular part.
- **Constraint / locked edges.** An edge omitted from `edges` (or, under
  `use_restrict_tag`, one whose apexes share a tag) is never rotated even when a
  rotation would strictly improve the patch (§6). The descent simply leaves it
  out of the worklist.
- **Degenerate triangles.** A zero-area (sliver) current triangle is escaped
  when possible (the AREA metric's "always rotate" sliver branch, §4.2), but a
  rotation that would *produce* a degenerate or orientation-flipped face is kept
  out of the worklist: under the always-on degenerate lock (§3 gate 5) the cost
  metric returns its "never rotate" sentinel for a degenerate candidate (§4.1 /
  §4.2), so beautify-fill never enqueues — and so never performs — a rotation
  *into* a fold.
- **Would-create-a-double-edge.** If the candidate diagonal already exists in
  the mesh, the rotate primitive's no-double guard refuses the rotation (§3 gate
  4); the edge is silently left as-is. This can happen when the two opposite
  corners are already joined by an unrelated edge.
- **`method` disagreement on borderline quads.** On a near-co-circular quad the
  AREA and ANGLE metrics can pick opposite diagonals; the output depends on
  `method`. Neither is "wrong" — both are valid local optima.
- **Greedy, not global.** The descent is a hill-climb: it reaches *a* local
  minimum of the chosen metric, not necessarily the global Delaunay optimum. On
  configurations with several competing rotations the *order* in which the heap
  drains (most-negative first, with the visited-state guard) determines which
  local optimum is reached — so the result is deterministic for a fixed input +
  metric, but a from-scratch constrained-Delaunay solver can legitimately land
  on a different triangulation (this is the same caveat
  [`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §1.1 / §6 records for the
  `use_beauty` post-pass).

---

## 9. Equivalence and testing

Beautify-fill's comparability against BMesh has the same shape as the
triangle-fill beauty pass ([`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §9), because
they share the metric and the non-uniqueness:

- The **vertex set is exactly comparable** — no vertex is created or moved.
- The **patch boundary is exactly comparable** — boundary / constraint edges
  survive verbatim.
- The **triangle count and face-corner histogram are exactly comparable** —
  every rotation is triangle-count-preserving, so the patch stays all-triangles
  with the same face count.
- The **interior diagonal set is comparable *only* when the beauty optimum is
  unambiguous.** On an **irregular (non-co-circular)** patch the Delaunay-like
  optimum is unique, both greedy descents converge to the *same* triangulation,
  and the result is **isomorphism-comparable**. On a **regular / co-circular**
  patch (a patch already locally optimal, or one with a tie between diagonals)
  the descent's choice can differ between implementations, and only the
  invariants (vertex set, boundary, count, χ) are comparable — not isomorphism.

This drives the test strategy, cleanest first:

1. **Already-optimal patch — empty `geom.out` (the cleanest strict A/B).**
   Hand beautify-fill a patch that is already Delaunay-like (e.g. two
   near-equilateral triangles sharing their *short* diagonal). No rotation
   fires; both sides return the input unchanged and an empty touched-set. This
   is strict, needs no special comparison infrastructure, and pins the
   convergence loop's "no beneficial rotation ⇒ no-op" termination.

2. **Sub-optimal irregular patch — isomorphism after one rotation.** A
   two-triangle strip whose shared diagonal is the *wrong* (long, thin) one on
   an irregular quad where the better diagonal is unambiguous (§4): one rotation
   flips it, and the beautified result is isomorphism-comparable (both sides
   reach the identical triangulation). This is the discriminating non-vacuity
   pin — a regression that *fails* to rotate would leave the long diagonal and
   diverge.

3. **Larger irregular fan / strip — isomorphism at convergence.** A patch of
   several triangles with an unambiguous Delaunay optimum (an irregular convex
   ring fan-triangulated from one corner, so several interior diagonals are
   sub-optimal): the descent converges to the unique optimum on both sides;
   isomorphism-comparable. Pins the worklist ordering and local re-scoring.

4. **Constraint-edge protection — contrast pair.** The same sub-optimal patch
   run twice: once with the beneficial edge **in** `edges` (it rotates) and once
   with it **omitted** (it is a constraint edge and must *not* rotate, even
   though the rotation would improve the patch). The two outputs must differ;
   the protected run must equal the input. This pins §6.1.

5. **`method` axis.** The same near-co-circular patch under `method = ANGLE`
   and `method = AREA`; pins that the operator honours the metric selector
   (the two may agree, in which case use a patch engineered so they diverge to
   pin the distinction).

### Oracle availability

Running BMesh's `beautify_fill` BMOP as an A/B oracle uses two FFI shims: a
plain `bms_beautify_fill` (face set + rotatable-edge set + `use_restrict_tag` +
`method`), and a capturing `bms_beautify_fill_out` variant that additionally
copies the `geom.out` touched set (rotated edges + their flanking faces) into a
caller buffer. The capturing variant doubles as a size probe — called with a
zero-capacity buffer it returns the total `geom.out` element count without
writing, which is what the already-optimal no-op test uses to assert an empty
touched set. Both forward `method` directly (`0` = AREA, `1` = ANGLE, §1/§4).

Strategy 1 (the already-optimal empty-`geom.out` no-op) and strategy 2 (the
single-rotation isomorphism on an irregular strip) are the landed runnable
self-test scaffolds: each runs the BMesh path twice — once as the oracle, once
inside a marked `STUB` block standing in for the future `LoopMesh::beautify_fill`
— and asserts the two canonical forms match. They are strict and need no new
comparison infrastructure. Each scaffold passes `method` explicitly so it pins a
known metric rather than relying on the default. When the loopmesh side lands,
the stub block is swapped for the `LoopMesh::beautify_fill` call shown in its
`Replacement (when ready):` comment.
