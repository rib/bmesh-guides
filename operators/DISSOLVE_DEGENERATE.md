# Dissolve Degenerate

This document describes the **dissolve-degenerate** operation in detail:
the "collapse zero-length edges and clip near-collinear loop ears within
a numeric tolerance" cleanup tool. It is the fifth and final member of
the dissolve family. The four predecessors —
[`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md),
[`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md),
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md), and
[`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md) — are all topology-driven: they
take a set of mesh elements selected by the caller and unconditionally
remove them (modulo per-element guards). Dissolve-degenerate is the
family's first **geometry-driven** member: the input edge set is a
*candidate filter*, and the actual work is gated by a length / collinearity
threshold (`dist`) measured against the verts' world coordinates.

The headline use of dissolve-degenerate is **upstream cleanup**: it is
invoked as a pre-pass before operators that require non-degenerate
geometry (`triangulate`, `bevel`, plane bisection, boolean ops) and as a
post-pass after operators that may have produced sliver edges /
near-collinear ear loops (mesh-import filters, lattice deforms, snapped
edits). At `dist = 0` it is a sanity-check pass that removes only
exactly-zero-length edges and exactly-collinear ears. At larger `dist`
it removes geometry the caller has decided is "too small to matter for
downstream operations".

Unlike its siblings, dissolve-degenerate **owns no surgery primitives
of its own**: it composes the higher-level `collapse` operator and the
two Euler operators **split-edge-make-vert (SEMV)** and
**split-face-make-edge (SFME)**
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1, §8.3)
to do its work. It is a *driver* that decides which collapses and splits to
schedule based on geometry, then delegates the actual mutation. The
algorithm has two passes (§5, §6) and a single re-cleanup step (§7);
both passes mark edges with the same transient flag, and the re-cleanup
collapses every flagged edge in one batched `collapse` invocation.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | Candidate edges for the §5 short-edge pass and the §6 ear-clip pass. Both passes are gated on per-edge membership in this set; an edge *not* in the set is invisible to both passes regardless of its geometry. |
| `dist` | float | (caller-supplied) | Geometric tolerance (world units). The short-edge pass §5 collapses any input edge whose squared length is below `dist * dist`. The ear-clip pass §6 splits any loop ear whose collinearity error is below `dist` and collapses the introduced joining edge. At `dist = 0` only exact-zero-length edges and exactly-collinear ears qualify. |

The operator emits no output buffers. Its visible effect is the absence
of the degenerate elements (the short edges collapse into single verts,
the near-collinear ears collapse into a single straight edge along the
ear's longer side).

The two parameters interact:

- An edge that is *not* in `edges` is never considered by either pass
  even if it is geometrically degenerate. This is deliberate: it lets
  callers scope the cleanup to a region rather than running it
  whole-mesh. The cost is that "pass every edge to clean the whole
  mesh" is an idiom the caller must know to invoke.
- `dist` is a single tolerance shared by both passes. There is no
  separate "edge tolerance" / "ear tolerance" knob — they are the same
  number.

Compared to [`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md), the closest
sibling: dissolve-limit gates on a *dihedral* angle tolerance and runs
a heap-driven priority sweep; dissolve-degenerate gates on a *length /
distance* tolerance and runs an iteration-order sweep with a single
re-cleanup batch. Dissolve-limit is "remove what's visually
indistinguishable"; dissolve-degenerate is "remove what's numerically
broken".

---

## 2. The structural picture

For a manifold mesh with a single sub-tolerance edge `e = (v0, v1)`
between two regular faces, the surgery is:

```
   before:                              after:

   +-------+-------+                    +---------------+
   |       |       |                    |               |
   |  f_a  e  f_b  |        -->         |  f_a + f_b    |
   |       |       |                    |   merged      |
   +--v0---+---v1--+                    +-------v_m-----+

   |e| < dist; e sits between two       e gone; v0 and v1 merged into
   manifold faces.                      a single vert v_m at the
                                        midpoint; the two faces now
                                        share v_m as a corner of each
                                        (or merge into one face if the
                                        collapse exposed a degenerate
                                        face on either side).
```

The short edge is removed by the `collapse` BMOP (§5.2; full algorithm
in [`COLLAPSE.md`](COLLAPSE.md)), which floods each connected run of
flagged edges into one component and merges that component to a single
survivor at its centroid — for a lone short edge this is exactly an
edge-collapse to the midpoint (cf.
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5).
The two endpoints `v0` and `v1` are merged into one vert `v_m`. Faces
on either side that **did not** have the collapsed edge as one of their
edges keep their topology; faces on either side that **did** lose a
corner — i.e. the merged vert now appears twice in their loop cycle —
are collapsed away by the `collapse` operator's own degeneracy cleanup.

For an `n`-edge contiguous chain of sub-tolerance edges all in the
input set, the §5 pass collapses each into the next, and the chain
reduces to a single vert. The order in which the chain is collapsed is
iteration order, but the *final* mesh is order-independent (modulo the
canonical-comparison axes of [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md))
because each pairwise collapse commutes with every other pairwise
collapse on the same straight chain.

For a near-collinear ear loop — a face corner where the corner's two
incident edges (the loop's previous edge around its face, and the loop's
own edge) are *both* in the input set and the corner "sticks out" by
less than `dist` — the §6 ear-clip surgery is more
nuanced: depending on whether the two edges have the same length, the
ear is collapsed by introducing a *joining edge* across the ear and
flagging that joining edge for the next §7 cleanup pass. See §6 for
the per-shape ear surgery.

For an `n`-edge mesh, the per-element delta over the whole operator:

- **−p verts** where `p` is the count of distinct endpoints that the
  short-edge pass merged together (each pairwise collapse merges 2
  verts into 1, but a chain of `k` short edges produces `k` collapses
  and merges `k+1` verts down to 1, contributing `k` to `p`).
- **−q edges** where `q` is the count of edges that ended up in the
  re-cleanup batch (the short edges from §5 plus the joining edges
  introduced by §6).
- **0 or more faces** depending on whether any face was entirely
  consumed by the collapses (a triangle whose all three edges are
  short, for example, collapses to a single vert and contributes −1
  face).

---

## 3. Algorithm overview

The operator runs three sequential phases over the input edge set:

1. **§5 Short-edge pass.** Iterate every edge of the mesh; for each
   input edge whose squared length is below `dist * dist`, mark with
   the **collapse-pending flag**. Also, for every input edge, clear the
   loop-test bit on every loop in the edge's radial cycle (to seed §6).
2. **§5.3 First collapse batch.** If any edges were flagged in §5,
   invoke the `collapse` BMOP on the flagged subset. Every flagged
   edge is collapsed; endpoints merge; degenerate adjacent faces are
   cleaned up by the collapse operator.
3. **§6 Ear-clip pass.** Iterate every edge of the mesh; for each
   *surviving* input edge with a non-empty radial cycle, walk the
   radial cycle and test each loop for the **ear condition** —
   the loop's previous edge around its face is also an input edge,
   neither incident edge is flagged for collapse, and the corner formed
   by the previous corner vertex, the corner vertex, and the next corner
   vertex sticks out by less than `dist`. Apply the per-shape ear surgery
   (§6.2) and flag the introduced joining edge for collapse.
4. **§7 Second collapse batch.** If any edges were flagged in §6,
   invoke the `collapse` BMOP again on the flagged subset.

The two-batch shape is significant: the §5 collapses run *before* the
§6 walk so that the ear-clip pass sees the post-collapse topology
rather than re-discovering ears that were already going to be collapsed
by the short-edge pass. The §7 batch finishes the job — the joining
edges §6 introduced are scheduled for collapse separately because the
ear-clip pass cannot collapse them mid-walk without invalidating the
radial cycle it is iterating.

The operator does **not** iterate to a fixed point. A single
edge-pass / ear-pass / cleanup-pass cycle is one invocation of the
operator. Callers that want full convergence (e.g. when the §6 ear-clip
exposes new short edges that should also be collapsed) must invoke the
operator repeatedly themselves; see §10 for the fixed-point pattern.

The collapse-pending flag is a **transient tool-flag**
(see [`../BMESH.md`](../BMESH.md) §7), allocated for the duration of
the operator and discarded at finish. It is not visible to callers and
does not survive the operator. The flag is set on edges only; verts
and faces have no role in the per-edge gating beyond their geometry
(used to compute lengths and collinearity errors).

---

## 4. The collinearity-error metric

The ear-clip pass §6 needs to decide whether a face corner is
"sufficiently collinear" to clip. The corner is described by a single
loop: the **corner vertex** is the loop's vertex, the **incoming edge**
is the loop's previous edge around its face (running from the previous
corner vertex into the corner vertex), and the **outgoing edge** is the
loop's own edge (running from the corner vertex out to the next corner
vertex). The geometric question is: how far does the corner vertex
deviate from the straight line through the previous corner vertex and
the next corner vertex?

The exact metric the operator uses is built by normalising both
direction vectors to unit length and reading their original lengths off
the normalisation. Let `prev_pos`, `corner_pos`, and `next_pos` be the
positions of the previous corner vertex, the corner vertex, and the next
corner vertex:

```
  d_prev = prev_pos - corner_pos       # vector pointing away from corner
  d_next = next_pos - corner_pos       # vector pointing away from corner

  len_prev = |d_prev|                  # length of the incoming edge
  len_next = |d_next|                  # length of the outgoing edge

  u_prev = d_prev / len_prev           # unit vectors
  u_next = d_next / len_next

  collinearity_error = |u_prev - u_next| * min(len_prev, len_next)
```

Geometrically, `|u_prev - u_next|` is the chord length between the two
unit-vector tips on the unit sphere; multiplied by the shorter edge
length, it approximates the perpendicular distance from the corner
vertex to the chord between the two neighbouring verts (the "sagitta" of the
corner triangle, in the small-angle limit).

The corner is **clipped** when:

```
  collinearity_error <= dist
```

The metric has the desirable property that it is **insensitive to
swapping the two edges** (it depends symmetrically on `len_prev` and
`len_next` via `min`) and **scales linearly with edge length** (a corner
where both edges are 10x longer needs to be 10x more collinear to
qualify). The unit-vector difference is what does the bulk of the work
for small deviations; the `min(len_prev, len_next)` factor is the
length-scale that turns the dimensionless angular deviation back into a
distance comparable to `dist`.

For the edge-length comparison in §5, the metric is simpler: squared
length against `dist * dist`. Squared lengths avoid the `sqrt` and keep
the comparison numerically clean for very short edges.

---

## 5. Phase 1 — short-edge collapse

For every edge `e` in the mesh (the iteration is whole-mesh, not
restricted to the input set):

### 5.1 Per-edge marking

- If `e` is in the input set (the per-edge input-flag check fires), and
  `length_sq(e) < dist * dist`, mark `e` with the **collapse-pending
  flag**.
- Independent of the length test: if `e` has a non-empty radial cycle,
  walk every loop `l` in `e`'s radial cycle and **clear the
  loop-tested flag** on `l`. The loop-tested flag will be set during
  the §6 walk to short-circuit re-walking the same loop multiple times
  (every loop is on two radial cycles, the edge's and its predecessor's,
  so the §6 walk would otherwise visit the same loop twice).

The §5 marking is one pass over every edge of the mesh. The cost is
O(|E|) work for the per-edge test and O(sum of radial cycle lengths)
work for the loop-flag clear, which on a manifold mesh is also O(|E|)
(every loop appears on exactly one edge's radial cycle).

### 5.2 The `collapse` BMOP

When the §5 pass flagged at least one edge, the operator invokes
BMesh's `collapse` BMOP on the flagged subset. The `collapse` operator
takes a set of edges and merges each edge's endpoints by killing one
endpoint and rerouting all incident topology onto the other. The
operator handles:

- **Chains of input edges.** When two flagged edges share an endpoint,
  the collapse of one of them removes the shared vert; the
  `collapse` operator handles this by re-resolving the endpoint of
  every collapse against the current topology (a vert that was killed
  by an earlier collapse is replaced by its merge target).
- **Degenerate faces produced by the collapse.** When a face had a
  flagged edge as one of its corners, the collapse removes one of its
  loops; if that brings the face's corner count below 3, the face is
  killed and its remaining loops are cleaned up.
- **UV / customdata preservation.** The `uvs=true` slot tells the
  `collapse` operator to also blend per-loop customdata at the
  collapse site. This blend is the `collapse_uvs` pass, fully specified
  in [`COLLAPSE.md`](COLLAPSE.md) §6 (the canonical home): a per-layer
  loop-data island flood (§6.2) followed by a per-component min/max
  midpoint snap (§6.3). Note this is a *different* rule from the vertex
  position centroid — the position merge uses the edge-endpoint-weighted
  centroid of [`COLLAPSE.md`](COLLAPSE.md) §4.1, whereas the customdata
  blend uses the bounding-box midpoint of the island's per-loop values,
  which is not a weighted mean. Byte-colour layers are blended too, and
  lose the fraction of each half ([`COLLAPSE.md`](COLLAPSE.md) §6.3). Two
  UVs or float colours within the limits of §6.2 there count as equal.

The dissolve-degenerate operator always passes `uvs=true` — the
customdata cleanup is part of the intended semantics, not a separate
opt-in. Callers wanting topology-only collapse without customdata
blending must use a different operator (e.g. a bare edge-collapse Euler
operator, JVKE — see
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5).

### 5.3 Why one batched call

Each individual collapse could be invoked as a single edge-collapse
Euler operator (JVKE) per edge. The batched `collapse` operator is used
instead for three reasons:

- **Single normals-update.** The `collapse` operator defers normals
  recalculation to a single pass after the whole operator completes,
  rather than the implicit refresh per pairwise collapse that the
  per-edge form would do.
- **Chain handling.** The BMOP handles chains by re-resolving collapse
  endpoints in iteration order; a hand-rolled per-edge loop would have
  to do the same re-resolution explicitly.
- **Tool-flag locality.** The collapse-pending flag is set on the
  edges; the BMOP reads the flag set directly, avoiding a per-call
  parameter list of edge pointers (which would also have to be kept
  alive and re-validated as collapses kill edges).

---

## 6. Phase 2 — ear clip

After the §5 collapses, every surviving input edge is re-walked for
the ear-clip pass. The walk is whole-mesh again; per surviving edge
`e` whose radial cycle is non-empty:

### 6.1 Per-loop ear test

For each loop `l` in `e`'s radial cycle:

- Skip if `l` is already loop-tested (the flag set by an earlier
  iteration on a sibling edge — see §5.1). Otherwise: mark it
  loop-tested.
- Skip if the loop's previous edge around its face is **not** in the
  input set. The ear-clip pass requires both incident edges of the
  corner to be candidates; an isolated input edge with non-input
  neighbours does not qualify even if the corner happens to be
  collinear. This restricts the ear-clip surgery to edge runs the caller
  has scoped together. An edge that the §5 collapse made in place of an
  input edge is not in the input set ([`WELD_VERTS.md`](WELD_VERTS.md)
  §5.3.1), so neither corner at its ends is tested. An input edge that
  the collapse left in place, or merged others into, still is.
- Skip if either the loop's own edge or the loop's previous edge is
  flagged for collapse from
  §5. Those edges are about to be (re-)collapsed in §7; running the
  ear-clip on a corner whose edges are already going to disappear is
  wasted work and would interfere with §7's batched collapse.
- Compute `collinearity_error` per §4. If it exceeds `dist`, skip
  (the corner is not flat enough to clip).

If the corner passes every guard, apply the per-shape surgery in §6.2.

### 6.2 Per-shape ear surgery

**Every face split in this section** runs between the two loops beside the corner under
test, from the previous one to the next. The input face keeps the triangle, and the
new face gets the rest. If an edge already joins the two vertices, the split
adopts it as the diagonal
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.1), and that
edge is flagged for collapse.

On a face that visits a vertex more than once, those loops need not be the
first visits. Take `[0, 1, 8, 2, 3, 9, 0, 5, 2, 6, 10, 4, 7]` with an equal ear
at 5. The split runs from the second visit to 0 to the second visit to 2, and
the triangle is `[0, 5, 2]`. In §6.2.2 and §6.2.3, find the two loops again
after the edge split, because one of them is now at the new vertex.

**An ear with one vertex on both sides**, as in `(a, b, a, c)` at `b`, has two sides
of the same length, because both join `a` and `b`. It is an equal ear (§6.2.1) with no
diagonal. BMesh does not test for this. The split takes the first edge in the disk cycle
of `a` as its diagonal, whatever that edge is, and the collapse merges that edge's ends.
On `[0, 5, 0, 2, 3]` beside `[5, 4, 6]` and `[6, 4, 7]`, with `{0, 5}` as input, the edge
taken is `{0, 3}`: the first face is gone, the other two stay, and the mesh is valid. On
other meshes with such an ear BMesh crashes. An implementation that refuses the split and
flags nothing keeps the ear, which differs from BMesh on that mesh.

Three sub-cases, distinguished by the relationship between `len_prev`
and `len_next`:

#### 6.2.1 Equal-length ear (`|len_prev - len_next| <= dist`)

The two incident edges are within `dist` of each other in length. The
corner is a "symmetric" near-flat: the two neighbour verts are roughly
equidistant from the corner. Two sub-sub-cases:

- **Triangle face (side count is 3).** The face is a triangle and
  the ear is one of its three corners; clipping it would have to merge
  the entire face into a degenerate edge. The operator flags the
  loop's next edge around the face — the edge *opposite* the corner,
  i.e. the third side of the triangle, not one of the corner's incident
  edges — for collapse. Collapsing the opposite side will pinch the
  triangle closed, killing the face during the §7 batch.

  Note this means a triangle face whose third edge was *not* in the
  input set is still collapsed via that edge, even though the §5 +
  §6 input-set check would otherwise spare it. The triangle case is
  the exception to the "input set scopes the work" principle of §3.

- **Non-triangle face.** Split the face along the diagonal joining the
  previous corner vertex to the next corner vertex via
  split-face-make-edge (SFME, see
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3),
  creating a triangle on one side of the new diagonal (containing the
  corner vertex as its sole corner) and an `(n−1)`-gon on the other
  side. Flag the new diagonal edge for collapse. The next §7 batch
  collapses the diagonal, which pinches the triangle closed and
  eliminates the ear corner.

#### 6.2.2 `len_prev < len_next` (incoming edge shorter)

The corner is "asymmetric": the incoming edge is shorter than the
outgoing edge by more than `dist`. The corner vertex is much closer to
the previous corner vertex than to the next corner vertex. The surgery:

- Split the outgoing edge at the fractional length
  `len_prev / len_next` measured from the corner vertex, via
  split-edge-make-vert (SEMV, see
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1).
  The split inserts a new vert on the outgoing edge at the same distance
  from the corner vertex as the previous corner vertex is — i.e. it
  equalises the corner's two incident edge lengths in the post-split
  topology. In a layer whose type does not interpolate it copies the corner
  vertex ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1).
- The new vert becomes **the corner's next corner vertex for the
  diagonal split that follows** (the split is engineered so the new vert
  lands at exactly the right position). Note this is an artefact of
  the position arithmetic: the new vert's position is
  `corner_pos + (len_prev/len_next) * (next_pos - corner_pos)`, which
  coincides with the original next corner vertex only when the corner is
  exactly collinear — in general it is close but not exact.
- Split the face along the diagonal joining the previous corner vertex
  to the next corner vertex (with the next corner vertex now being the
  newly-inserted vert). Flag the new diagonal edge for collapse.

The two-step (edge-split then face-split) ensures that the diagonal
the face-split inserts has both endpoints at the same distance from
the corner, so collapsing it in §7 merges three verts (the corner and
both diagonal endpoints) into a single point that lies on the chord
between the *original* corner-flanking verts. The result is a clean
straight edge replacing the ear.

#### 6.2.3 `len_next < len_prev` (outgoing edge shorter)

Symmetric to §6.2.2 but with the roles of the previous and next corner
vertices swapped. The shorter side is the outgoing edge:

- Split the incoming edge at fractional length `len_next / len_prev`
  measured from the corner vertex. The new vert copies the corner vertex's
  non-interpolating layers, as in §6.2.2.
- Split the face along the diagonal joining the previous corner vertex
  to the next corner vertex (with the previous corner vertex now being
  the newly-inserted vert).
- Flag the new diagonal edge for collapse.

### 6.3 Mid-walk state

The face-split (and edge-split) operations in §6.2 *modify the radial
cycle of `e`*: the new face introduced by the face-split has its own
loop on `e`, which lengthens `e`'s radial cycle by one. The operator
handles this by **resetting the walk's start position** to `l_iter`
(the current loop) after a successful ear surgery, so the
`l_iter != l_first` termination condition does not fire on a stale
start loop.

The loop-tested flag is set on `l_iter` *before* the geometry test, so
even if the surgery introduces new loops on `e`, the walk does not
re-test the loop that was just modified — it advances to the next
loop in the radial cycle and continues. The implementation has a
single observable side-effect on the radial cycle per iteration; the
walk's termination is robust to that.

The §6 walk's cost is O(sum of radial cycle lengths on surviving
input edges) plus O(per-corner-test) for each loop visited. On a
manifold mesh both terms are O(|E|) per operator invocation.

---

## 7. Phase 3 — second collapse batch

After §6 has run, every surviving input edge has been ear-clip-tested,
and any ear-clip surgery has flagged a joining edge (or, in the
triangle case, the third side of the triangle) for collapse. The §7
pass invokes the same `collapse` BMOP from §5.3 on the freshly-flagged
edge set.

The §7 batch is structurally identical to §5.3 — same BMOP, same
`uvs=true` slot. The only difference is the input set (the §6-flagged
edges, which are a different set than §5's). A corner that the first
batch blended and that the second reaches is blended again, so an odd
byte-colour channel can go down by one even where the corners agree
([`COLLAPSE.md`](COLLAPSE.md) §6.3). The two batches could in
principle have been merged into one §5-only pass if §6's surgeries
could be made to flag edges that §5 had already flagged — but that
would require §6 to run *before* §5, which would defeat the "give §6
a clean post-collapse topology to walk" property.

After §7 the operator returns. No further passes; no convergence loop.

---

## 8. Edge cases

Cases worth calling out because they're easy to get wrong:

- **Empty `edges` input.** The §5 input-flag check never fires (every
  edge sees a `false` for the input-set test); the §6 walk's "is the
  loop's previous edge in the input set" check also never fires. The
  operator
  is a complete no-op. The mesh is unchanged even if it contains
  degeneracies.

- **`dist = 0`.** The §5 length test becomes `length_sq < 0`, which is
  false for every real edge. The §6 collinearity test becomes
  `collinearity_error <= 0`, which is true only for exactly-zero
  collinearity error (the corner is exactly on the chord). In
  practice, a `dist = 0` invocation is a sanity-check pass that removes
  only exact-zero geometry — useful for catching numeric bugs but rarely
  desired as a cleanup tool.

- **`dist = 0` with floating-point near-zero edges.** Edges that are
  numerically below `dist^2 = 0` but above `0` in their actual squared
  length are spared. A short edge of length `1e-30` (squared length
  `1e-60`, well above zero in `f32`) is *not* collapsed at `dist = 0`
  even though it is clearly degenerate. Callers wanting "collapse
  everything that's not literally zero" should pass a small positive
  `dist` (e.g. `1e-6`) instead.

- **Very large `dist`.** The §5 pass collapses every input edge whose
  length is below `dist`, which on a normal mesh is *every interior
  detail edge*. The §6 pass clips every input corner whose collinearity
  error is below `dist`, which is every corner of the mesh whose ear
  sticks out by less than `dist`. At `dist = 1000` on a unit-cube mesh,
  the operator typically reduces the mesh to a single vert or to a few
  isolated verts. The operator does not guard against this — it is
  the caller's responsibility to pass a sensible `dist`.

- **A single sub-tolerance edge between two regular quads.** §5
  collapses the edge; the two quads each lose a corner and become
  triangles sharing a vert. The §6 pass does not fire (the §5 edge is
  gone, so its corner-flanking edges are no longer between two input
  edges). The final mesh has the two triangles. Net delta:
  `−1 V, −1 E, 0 F`.

- **A chain of two sub-tolerance edges in a row.** §5 collapses the
  first edge; the second edge's far endpoint inherits the topology.
  Then §5 (within the same batched `collapse` call) collapses the
  second edge; the chain reduces to a single vert. The `collapse`
  BMOP handles the re-resolution internally.

- **A triangle whose all three edges are sub-tolerance.** §5 flags
  all three; the batched `collapse` call collapses them in sequence,
  killing the face when its corner count drops below 3. The final mesh
  has one vert where the triangle used to be. Net delta: `−2 V, −3 E,
  −1 F`.

- **A near-collinear corner on a triangle where the third (opposite)
  edge is NOT in the input set.** §6 fires (because both corner-incident
  edges are in the input set), and §6.2.1 flags the third edge for
  collapse — even though it isn't an input edge. The §7 batch collapses
  it, killing the triangle. **The input set does not protect a non-input
  edge from being collapsed if it is the third side of a clipped
  triangle ear.** This is a deliberate carve-out (the alternative —
  refusing to clip the corner and leaving the triangle in place —
  would defeat the purpose of the ear-clip).

- **A near-collinear corner on an n-gon (`n ≥ 4`) where one corner
  edge is NOT in the input set.** §6 *does not* fire on this corner
  (the §6.1 check rejects it because the loop's previous edge is not an
  input edge). The corner survives even if it is geometrically
  clip-worthy.
  The triangle carve-out above does not apply.

- **A near-collinear corner that is *also* sub-tolerance on the
  shorter side.** §5 flags the shorter side for collapse; §6.1's
  "neither incident edge is flagged for collapse" guard skips the
  corner. The collapse of the shorter side in §5.3 *already* resolves
  the corner, so the §6 skip is correct (and not a missed opportunity).

- **A short edge on a wire (radial cycle empty).** §5 flags the edge
  (the length test is purely geometric, no topology check). The
  `collapse` BMOP collapses it; the two endpoint verts merge.
  Wire edges are handled identically to face-bounded edges by the
  collapse operator.

- **A short edge on a non-manifold T-junction (radial cycle length 3
  or more).** §5 flags the edge; the `collapse` BMOP collapses it.
  All three (or more) faces meeting at the edge lose a corner; the
  faces that were sharing the edge now share the merged vert. The
  collapse handles this correctly by rerouting every incident loop
  onto the merge target.

- **A face that becomes self-intersecting after a collapse.** The
  `collapse` operator does not run a planarity / self-intersection
  check; the collapse proceeds unconditionally, and the resulting face
  may be non-planar or self-intersecting. The operator does not guard
  against this — it is the caller's responsibility to pick a `dist`
  that avoids degenerate topology in the post-collapse state.

- **Mixed input edges spanning two disconnected components.** Each
  component is processed independently; the per-edge §5 and §6 work is
  local to each edge's incident topology. The two batches in §5.3 and
  §7 each see edges from both components but process them
  independently. Output is the same as calling the operator separately
  per component.

- **A face split by §6.2 whose new triangle has zero area.** The §6.2
  surgery introduces a face-split diagonal that, by construction, lies
  along the chord between the two corner-flanking verts. If the corner
  itself is exactly on the chord, the introduced triangle has zero
  area. The §7 collapse of the diagonal removes the triangle. The
  intermediate zero-area triangle is *visible to anything that runs
  between §6 and §7*, which is nothing in the operator itself —
  callers do not see the intermediate state.

- **A near-collinear corner whose collinearity error is *exactly*
  `dist`.** The §6.1 guard uses `collinearity_error <= dist`
  (inclusive). The corner is clipped. Callers wanting to spare the
  exact-tolerance corner must pass a slightly smaller `dist`.

- **The same loop appearing in multiple input edges' radial cycles.**
  The §6 walk visits each radial cycle separately, but the
  loop-tested flag (set in §5.1 and tested in §6.1) ensures each loop
  is corner-tested at most once across the whole operator. Without
  the flag, a corner whose two incident edges are both input edges
  would be tested twice (once from each edge's radial walk) and the
  second test would see a partially-modified topology.

---

## 9. Implementation pseudocode

A whole-of-operator outline. The phases follow §5–§7 exactly.

```rust
fn dissolve_degenerate(mesh: &mut Mesh, params: DissolveDegenerateParams) {
    let dist = params.dist;
    let dist_sq = dist * dist;

    // §5.1 — per-edge marking + per-loop flag clear
    let mut any_short_edges = false;
    for e in iter_all_edges(mesh).collect::<Vec<_>>() {
        if is_input_edge(mesh, e) && edge_length_sq(mesh, e) < dist_sq {
            set_collapse_pending(mesh, e);
            any_short_edges = true;
        }
        if !radial_is_empty(mesh, e) {
            for l in radial_walk(mesh, e) {
                clear_loop_tested(mesh, l);
            }
        }
    }

    // §5.3 — first collapse batch
    if any_short_edges {
        collapse_bmop_on_flagged(mesh, /* uvs = */ true);
    }

    // §6 — ear-clip walk + per-corner surgery
    let mut any_ears = false;
    for e in iter_all_edges(mesh).collect::<Vec<_>>() {
        if !is_input_edge(mesh, e) || radial_is_empty(mesh, e) {
            continue;
        }
        let mut l_first = first_radial(mesh, e);
        let mut l_iter = l_first;
        loop {
            if is_loop_tested(mesh, l_iter) {
                l_iter = radial_step(mesh, l_iter);
                if l_iter == l_first { break; }
                continue;
            }
            set_loop_tested(mesh, l_iter);

            let e_prev = loop_prev_edge(mesh, l_iter);
            let e_this = loop_edge(mesh, l_iter);
            if !is_input_edge(mesh, e_prev) { /* skip */ }
            else if is_collapse_pending(mesh, e_this)
                 || is_collapse_pending(mesh, e_prev) { /* skip */ }
            else {
                let (err, len_prev, len_next) = collinearity_error_at(mesh, l_iter);
                if err <= dist {
                    apply_ear_surgery(mesh, l_iter, dist, len_prev, len_next);
                    any_ears = true;
                    l_first = l_iter; // §6.3 mid-walk reset
                }
            }

            l_iter = radial_step(mesh, l_iter);
            if l_iter == l_first { break; }
        }
    }

    // §7 — second collapse batch
    if any_ears {
        collapse_bmop_on_flagged(mesh, /* uvs = */ true);
    }
}

// Every `face_split` below cuts between the two loops beside `l`, with an
// existing edge reused. The split (§8.3) refuses two adjacent loops, which
// happens only in a triangle, and two loops at one vertex, which happens only
// in the equal-length branch (§6.2). BMesh does not refuse the latter. The other two branches split an edge
// first, so the face has at least four corners and one loop is at a new vertex.
fn apply_ear_surgery(mesh: &mut Mesh, l: LoopRef, dist: f32,
                     len_prev: f32, len_next: f32) {
    if (len_prev - len_next).abs() <= dist {
        // §6.2.1 — equal-length ear
        if face_corner_count(mesh, face_of(l)) == 3 {
            set_collapse_pending(mesh, loop_next_edge(mesh, l));
        } else {
            if let Some((_, e_split)) = face_split(mesh, face_of(l),
                                                   loop_prev(mesh, l),
                                                   loop_next(mesh, l)) {
                set_collapse_pending(mesh, e_split);
            }
        }
    } else if len_prev < len_next {
        // §6.2.2 — incoming edge shorter
        edge_split(mesh, loop_edge(mesh, l), loop_vert(mesh, l),
                   len_prev / len_next);
        let (_, e_split) = face_split(mesh, face_of(l),
                                      loop_prev(mesh, l),
                                      loop_next(mesh, l))
            .expect("the edge_split above left at least four corners");
        set_collapse_pending(mesh, e_split);
    } else {
        // §6.2.3 — outgoing edge shorter
        edge_split(mesh, loop_prev_edge(mesh, l), loop_vert(mesh, l),
                   len_next / len_prev);
        let (_, e_split) = face_split(mesh, face_of(l),
                                      loop_prev(mesh, l),
                                      loop_next(mesh, l))
            .expect("the edge_split above left at least four corners");
        set_collapse_pending(mesh, e_split);
    }
}
```

The Euler-operator and higher-level-operator inventory the algorithm
uses (per
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8):

- **`collapse` operator** — the heart of both §5.3 and §7. Itself
  composed of the edge-collapse Euler operator (JVKE, §8.5) and
  degenerate-face cleanup. The batched form is used for the chain-aware
  collapse.
- **split-edge-make-vert (SEMV, §8.1)** — for the asymmetric ear cases
  §6.2.2 and §6.2.3 to equalise the corner's incident edge lengths
  before the face-split.
- **split-face-make-edge (SFME, §8.3)** — for the non-triangle
  equal-length case §6.2.1 and for the asymmetric cases §6.2.2/§6.2.3,
  to introduce the diagonal that the §7 batch will collapse.

No face-join (JFKE), no direct edge-collapse (the operator does not call
the edge-collapse Euler operator directly; it goes through the
`collapse` operator), and no fan-walk
(cf. [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §3.1) appear in
dissolve-degenerate. The operator is a thin driver layer over the
`collapse` operator and the two SEMV/SFME Euler operators.

---

## 10. Convergence and the fixed-point pattern

A single invocation of dissolve-degenerate runs one §5 / §6 / §7 cycle
and returns. The §6 ear-clip surgery may *expose new short edges* (e.g.
when an asymmetric ear surgery introduces a face-split diagonal whose
length happens to be sub-tolerance), and those new short edges are not
re-scanned by §5 — they only get collapsed if the §7 batch happens to
include the corresponding diagonal flag.

For workflows that need full convergence, the standard pattern is a
caller-driven fixed-point loop:

```rust
let mut iterations = 0;
loop {
    let edge_count_before = mesh.edge_count();
    mesh.dissolve_degenerate(every_edge(), dist);
    if mesh.edge_count() == edge_count_before { break; }
    iterations += 1;
    if iterations > MAX_ITERATIONS { break; } // safety cap
}
```

The MAX_ITERATIONS cap is critical: pathological inputs (e.g. a long
chain of short edges where each collapse exposes a slightly different
new short edge) could iterate without bound. In practice 4–8 iterations
suffice for any well-formed input, but the operator itself does not
guarantee convergence and callers must cap.

A common alternative is to interleave dissolve-degenerate with the
operator that produced the degeneracy in the first place (e.g. run
dissolve-degenerate after each subdivide pass), which keeps each
invocation's work bounded and avoids the fixed-point loop entirely.

---

## 11. Complexity

For an operator invocation over an input set of `m` edges on a mesh
with `|E|` edges total:

- §5.1 (per-edge marking + per-loop flag clear): O(|E| + sum of radial
  lengths) = O(|E|) on a manifold mesh.
- §5.3 (collapse BMOP on §5-flagged edges, in the worst case `m`):
  O(m + sum of face corners around the collapsed edges) per the
  `collapse` BMOP's own cost analysis.
- §6 (ear-clip walk): O(|E| + sum of radial lengths) for the walk
  itself; per-clip, the surgery is O(per-face perimeter) for the
  face-split and O(1) for the edge-split. Total: O(|E| + clips × n).
- §7 (collapse BMOP on §6-flagged edges, in the worst case one per
  clipped corner): same as §5.3.

Total: O(|E| + m + clips × n) per invocation. The fixed-point loop in
§10 adds a factor of the iteration count, which is bounded by the
caller's MAX_ITERATIONS rather than by the operator.

No persistent allocations. The collapse-pending flag and the
loop-tested flag are transient tool-flag layers; the `collapse` BMOP's
own working memory is O(m) and is freed at finish.

The dominant constant factor on practical inputs is the customdata
blend the `collapse` BMOP runs on each merged vert / loop, which is
proportional to the number of CD layers and is dwarfed by the
topology surgery cost on bare-bones meshes.

---

## 12. Equivalence and testing

Two dissolve-degenerate implementations are considered compatible if,
for every (`edges`, `dist`) and every input mesh, the post-cleanup
meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Collapse target choice.** Each per-edge collapse merges two verts
  into one; both implementations must pick the same survivor. The
  `collapse` BMOP reads the survivor off the top of its component-flood
  stack — the first endpoint of the *last* edge it visits — so the
  choice is flood-order-dependent, not index-based (see
  [`COLLAPSE.md`](COLLAPSE.md) §4.2). The canonical comparison tolerates
  either choice when positions are blended to the midpoint, since
  survivor *position* is order-independent and only survivor *identity*
  varies.
- **Iteration order of the §5 marking pass.** The pass is whole-mesh
  iteration over edges; two implementations that iterate the edge set
  in a different order may produce intermediate flag-states with
  different shapes, but the *final* mesh is order-independent (every
  short edge gets flagged eventually, and the batched `collapse` call
  is itself order-independent on the flagged set).
- **Iteration order of the §6 ear-clip walk.** The walk visits radial
  cycles in edge order, then loops within a radial cycle in cycle
  order. The walk's outcome depends on whether the per-corner surgery
  fires *first* on a loop or on the next loop reached by the radial step
  (each may flag a different diagonal). On well-behaved input the two
  outcomes converge
  in the §7 batch; on adversarial inputs (multiple overlapping ear
  candidates) the two outcomes may differ.
- **Floating-point precision in the collinearity-error metric.** The
  metric uses normalisation, which is sensitive to per-implementation
  rounding. A corner whose true collinearity error is exactly `dist`
  may be classified differently by the two implementations. Canonical
  comparisons should tolerate this either by clipping inputs away from
  the tolerance boundary or by treating boundary-case differences as
  equivalent.

Strong A/B cases to cover (built on the fixtures in
`bmesh-compat-tests/src/fixtures.rs` plus new fixtures the
dissolve-degenerate test file introduces):

- **No-op on a clean mesh, `dist = 0`.** Pass every edge of a clean
  fixture (e.g. `grid_3x3`) with `dist = 0`. No short edges, no
  collinear ears; the §5 and §6 marks fire on nothing; the §5 and §7
  batches are not invoked. Mesh unchanged. Pins the no-op fast path.
- **No-op on a clean mesh, small positive `dist`.** Same input but
  `dist = 0.01`. Still no edges below tolerance; mesh unchanged. Pins
  that a non-zero `dist` does not introduce false positives on a
  clean fixture.
- **Two-quad strip with one short shared edge.** A two-quad fixture
  where the shared edge has been engineered to length 0.001, with
  `dist = 0.01`. §5 collapses the shared edge; the two quads merge
  into one face (or become two triangles sharing a vert, depending on
  the collapse target). Pins the headline single-short-edge case.
- **Single triangle with all three edges short.** A triangle whose
  edges are all below `dist`. §5 collapses all three in sequence; the
  triangle becomes a single vert. Pins the full-face collapse path.
- **Single triangle with collinear verts, edges above `dist`.** A
  triangle whose three verts are exactly collinear but whose edge
  lengths exceed `dist`. §5 does not fire on any edge (all are above
  tolerance). §6 fires on the middle vert (the corner sticks out by
  zero, well below `dist`); §6.2.1's triangle case flags the
  opposite edge; §7 collapses it; the triangle becomes a single edge
  (and then collapses again because the §7 collapse pinches the face
  closed). Pins the collinear-triangle ear-clip path.
- **Chain of three short edges in a row, iterative cleanup.** A
  fixture where three consecutive collinear edges are all below `dist`
  and lie on the boundary of an open strip. §5 collapses all three
  in one batch; the chain reduces to a single vert. Pins the chain
  handling within the `collapse` BMOP.
- **Two parallel near-zero-length edges sharing a vert.** A wire
  fixture where two short edges meet at a common vert. §5 collapses
  both; the three verts (one shared, two far endpoints) merge into
  one. Pins the multi-edge-per-vert case.
- **Empty input set, mesh with degeneracies.** A fixture with a
  short edge; pass an empty `edges` set. §5 does not fire (the input
  check rejects every edge); the short edge survives. Pins the
  "input set is a filter" property — the operator never cleans
  geometry the caller did not opt into.

The first two test cases (no-op on clean) double as regression tests
against false-positive cleanups; the later cases pin the per-edge and
per-corner surgeries individually.

---

## 13. Sequencing in the dissolve family

The dissolve family is now complete. In rough order of caller
intent:

- **[dissolve-verts](DISSOLVE_VERTS.md)** — input is a vert set;
  join faces in pairs across each spoke of the input vert that has two
  faces at its turn ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.3), then
  remove the vert. Introduces the garbage-collect machinery.
- **[dissolve-edges](DISSOLVE_EDGES.md)** — input is an edge set;
  merge the face on each side of every input edge. Reuses the GC
  machinery; adds `use_verts` + `angle_threshold` post-pass.
- **[dissolve-faces](DISSOLVE_FACES.md)** — input is a face set;
  merge each topologically-connected island into one face. Uses the
  many-input face-join primitive in place of pairs, which is *not* a
  chain of JFKE calls but a boundary construction plus an edge/vertex-kill
  cascade ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.2, §9.1).
- **[dissolve-limit](DISSOLVE_LIMIT.md)** — input is a vert + edge
  candidate set; greedily merge co-planar / collinear elements within
  an angle tolerance. First geometry-aware sibling; introduces the
  heap-driven priority sweep, the `delimit` bitmask, and the π/2
  clamp.
- **dissolve-degenerate** (this document) — input is an edge
  candidate set; collapse short edges and clip near-collinear ear
  loops within a *distance* tolerance. The first sibling whose work
  is geometry-only (no caller-supplied topology decisions beyond the
  candidate filter), and the only sibling that composes the
  `collapse` BMOP rather than performing its own surgery.

The five together cover the full BMesh dissolve surface. Callers
typically chain them: `dissolve-degenerate` as a pre-pass to ensure
numeric cleanliness, then `dissolve-limit` for visual simplification,
then targeted `dissolve-verts` / `dissolve-edges` / `dissolve-faces`
for specific topology edits.
