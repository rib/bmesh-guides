# Poke

This document describes the **poke** operation in detail: the
"fan-triangulate a face by inserting a fresh centre vertex" tool. Poke is the
simplest of the high-level destructive face operators — it takes a single face,
adds one vertex, builds one triangle per perimeter edge of the face, and
deletes the original face. There is no boundary classification, no per-vertex
offset solver, no edge separation. Every parameter of the operator influences
only *where* the centre vertex ends up; the topological surgery itself is
fixed.

Poke is, in BMesh's operator taxonomy, the canonical example of a *destructive
local face decomposition*: one face in, many faces out, the input face's
identity is destroyed, all of its boundary stays put. Contrast with the
two other destructive face decompositions:

- **Triangulate** (see [`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md))
  also turns one n-gon face into many, but does so by repeatedly drawing
  diagonals between *existing* perimeter vertices (Split Face, Make Edge,
  §8.3 of [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)). No
  new vertex is added.
- **Inset individual** (see [`INSET.md`](INSET.md) §10) turns one face into
  one inner face plus a ring of wall quads, adding `n` new perimeter
  vertices but no centre vertex.

Poke is *the* operator to reach for when you want guaranteed triangle output
without quad-flip ambiguity, when you want a centre handle on a face for
sculpting or extrusion, or when you want to give an n-gon a hub-and-spoke
parameterisation for further deformation. The output is always a triangle
fan, regardless of input face size — a triangle becomes three triangles, a
quad becomes four, an n-gon becomes n.

For the customdata machinery this operator shares with face-level
interpolation more generally, see [`../BMESH_API.md`](../BMESH_API.md) §11 and
`BM_loop_interp_from_face` therein.

---

## 1. Parameters

Poke takes a face set and three knobs that together choose the centre point:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | face set | (required) | The input faces. Each is processed independently in iteration order; there is no notion of a "region" or shared boundary across the input set. |
| `center_mode` | enum | `MEAN_WEIGHTED` | Selects the formula that computes the centre vertex's *base* position from the input face. One of `MEAN_WEIGHTED`, `MEAN`, or `BOUNDS` — see §3. |
| `offset` | float | `0.0` | Distance the centre vertex is lifted along the face's normal *after* the base position is computed. Positive values lift in the direction of the face's outward normal; negative lift in the opposite direction. |
| `use_relative_offset` | bool | `false` | If set, multiply `offset` by the per-face average distance from the centre to its corner vertices. The lift then scales naturally with the face's overall size. See §4.2. |

The operator emits two output buffers:

| Output | Type | Contents |
|---|---|---|
| `verts.out` | vert set | The newly-created centre vertex of every poked face — one per input face. |
| `faces.out` | face set | The newly-created triangle faces — `n` per input face of `n` corners. Iteration order tracks the face's loop cycle order; see §5.2. |

The input face itself does not appear in either output buffer because it has
been killed. Its perimeter vertices and edges *do* survive — they are the
base of every new triangle — but they are likewise not in any output buffer
because they are not new.

There are no booleans for "interpolate customdata" — interpolation always
happens, on every poked face, using the fixed scheme of §6. There is no
"depth" parameter beyond `offset`; there is no "use even offset" or
"use boundary"; the operator is intentionally a small one.

---

## 2. The structural picture

For a single input face `f` with corner vertices `v0..v_{n-1}` in loop-cycle
order, poke produces:

```
   before:                          after:

   v0 ----------- v1                v0 ----------- v1
   |              |                 | \          / |
   |              |                 |  \   t0  /   |
   |              |                 |   \     /    |
   |              |                 |    \   /     |
   |      f       |                 | t3  v_c  t1  |
   |              |                 |    /   \     |
   |              |                 |   /     \    |
   |              |                 |  /   t2  \   |
   |              |                 | /         \  |
   v3 ----------- v2                v3 ----------- v2

   one n-gon face                    n triangles fanning out from v_c
                                     (n = 4 here, for a quad input)
```

`v_c` is the freshly-created centre vertex, sitting in the interior of the
original face (exact position controlled by `center_mode` and `offset`).
Each spawned triangle `t_i` has the corner pattern `(v_i, v_{i+1}, v_c)`
— so for the quad above, `t0 = (v0, v1, v_c)`, `t1 = (v1, v2, v_c)`,
`t2 = (v2, v3, v_c)`, `t3 = (v3, v0, v_c)`. Each is bounded by:

- the original perimeter edge `v_i – v_{i+1}` (which survives and is shared
  with the spawned triangle on the *other* side of that perimeter edge —
  whatever neighbouring face was already there);
- two newly-created **spoke edges** `v_i – v_c` and `v_{i+1} – v_c` (one
  shared with the previous triangle in the fan, one with the next).

In total, for an `n`-corner input face, the surgery yields:

- **+1 vertex** (`v_c`),
- **+n edges** (the spokes; the perimeter edges are unchanged),
- **+n faces** (the triangles), and
- **−1 face** (the input `f` is killed).

The radial cycle of each perimeter edge increases by zero — the input face's
loop on that edge is destroyed at the same moment a new triangle's loop
takes its place, so the radial count is invariant.

The radial cycle of each new spoke edge has length 2 in the manifold case
(the triangle on each side of the spoke), since both incident triangles are
spawned from the same input face and have opposite winding across the spoke
(see §5.2 for the winding rule).

The disk cycle of `v_c` has `n` new edges in it after the operation. The
disk cycles of `v_0..v_{n-1}` each acquire exactly one new spoke edge.

---

## 3. The `center_mode` formulae

Three centre formulae are exposed; they differ only in how they weight the
face's corner positions to compute a representative point in or near the
face's plane.

In all three, only the corner positions are read; per-corner loop data is
not consulted (loop data is interpolated separately, §6).

### 3.1 `MEAN` — uniform-weight centroid

The arithmetic mean of the corner positions:

```rust
fn center_mean(face: &Face) -> Vec3 {
    let mut acc = Vec3::ZERO;
    for v in face.corner_verts() {
        acc += v.position;
    }
    acc / face.corner_count() as f32
}
```

For a triangle this is the standard barycentre. For a quad it is the
intersection of the two diagonals' midpoints. For irregular n-gons it
biases toward the *side with more corners* — three close-together corners
on one side of an otherwise convex hexagon will pull the centre toward
that side.

### 3.2 `MEAN_WEIGHTED` — edge-length-weighted centroid (the default)

Each corner is weighted by the sum of the lengths of its two incident face
edges. This is equivalent to a discrete approximation of the line integral
along the face's boundary, evaluated at the corners:

```rust
fn center_mean_weighted(face: &Face) -> Vec3 {
    let mut acc = Vec3::ZERO;
    let mut total_weight = 0.0_f32;
    let mut prev_edge_len = length(face.corner_loop(0).prev.edge);
    for (i, v) in face.corner_verts().enumerate() {
        let curr_edge_len = length(face.corner_loop(i).edge);
        let w = curr_edge_len + prev_edge_len;
        acc += v.position * w;
        total_weight += w;
        prev_edge_len = curr_edge_len;
    }
    if total_weight > 0.0 { acc / total_weight } else { Vec3::ZERO }
}
```

A regular polygon has uniform edge lengths and `MEAN_WEIGHTED` collapses to
`MEAN`. For irregular polygons the weighting *suppresses* the bias of the
uniform mean toward sides with more, shorter edges: corners with longer
incident edges count for more, which centres the result on the polygon's
visual middle rather than its corner-count middle.

This is the operator's default and is what an interactive user is most
likely to want — it gives a "geometrically correct" centre that doesn't
shift under uniform subdivision of one of the face's edges.

### 3.3 `BOUNDS` — axis-aligned bounding-box centre

The midpoint of the face's world-axis-aligned bounding box:

```rust
fn center_bounds(face: &Face) -> Vec3 {
    let mut min = Vec3::splat(f32::INFINITY);
    let mut max = Vec3::splat(f32::NEG_INFINITY);
    for v in face.corner_verts() {
        min = min.min(v.position);
        max = max.max(v.position);
    }
    (min + max) * 0.5
}
```

This is the only one of the three whose result may lie *outside* the
face's polygon in the face's plane — for a concave n-gon whose bounding
box centre falls in a "notch", the centre vertex is placed in that notch
and the resulting fan triangles will be degenerate or self-intersecting.
The other two formulae are convex combinations of corner positions and
therefore always lie within the convex hull of the face's corners — still
not guaranteed to lie inside a concave polygon, but at least always inside
the convex hull.

`BOUNDS` is useful when the input is known to be axis-aligned (e.g. a
grid-shaped quad whose centre under `MEAN` would coincidentally land on
the same place but whose `BOUNDS` evaluation is cheaper than averaging),
or when the caller specifically wants the bounding-box semantic. For
general-purpose use, the two mean formulae are usually a better choice.

### 3.4 Centre lies in the face's plane only for planar inputs

All three formulae compute a point that lies in the affine span of the
face's corner positions. For a planar face that span *is* the face's
plane, so the centre lies exactly in the plane. For a non-planar
("skewed") n-gon, the centre is the right combination of corners but does
*not* lie on any well-defined "face plane" — there isn't one. The
operator computes the centre regardless; the subsequent `offset` lift
(§4) uses the face's *stored* normal (the unit vector chosen by the
face-normal computation as the best fit for the face's plane), which for
non-planar faces is itself an approximation.

---

## 4. The `offset` lift along the face normal

After the base centre position is computed (§3), it can optionally be
lifted along the input face's outward normal by a signed distance. This
turns poke from "flat triangulation" into "spike triangulation" — useful
for prototyping spikes, push-out displacement, or creating a hub for a
subsequent extrude.

### 4.1 Direction — the face normal

The lift direction is the input face's outward normal, taken from the
face's stored `normal` field (the unit vector kept on each face — see
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.1 for the
face element layout, and [`../BMESH_API.md`](../BMESH_API.md) §6 for the
normal-computation entry points). The convention is "positive `offset` lifts
in the same direction the face's normal points", which for a
counter-clockwise-wound face viewed from outside is "out of the surface".

The operator does not recompute the normal as part of its work — it reads
whatever the face's normal currently is. If a previous operation left the
mesh with stale normals, poke will lift in a stale direction. Callers that
care should `BM_face_normal_update` (or the equivalent) on the input faces
before the poke call; the BMesh operator framework typically arranges this
through the `BMO_OPTYPE_FLAG_NORMALS_CALC` flag on the operator definition,
which schedules a normal recompute as part of the operator's commit pass.

The newly-created centre vertex's own normal is set to the input face's
normal as well — it's the only sensible per-vertex normal at a freshly-made
spike apex, since `v_c` has no incident geometry other than the spawned
triangles, which all share the input face's normal direction (or at least
start with it; for non-zero `offset` the triangle normals will diverge from
the input face's normal once `v_c` is displaced).

### 4.2 Distance — `offset` and `use_relative_offset`

The displacement applied to the centre vertex is:

```
displacement = face.normal * offset * scale
```

where `scale` is determined by `use_relative_offset`:

- **`use_relative_offset = false`** (the default) — `scale = 1.0`. The
  `offset` value is taken literally as a world-space distance along the
  normal.

- **`use_relative_offset = true`** — `scale` is the **arithmetic mean of
  the distances from the centre to each of the input face's corners**:

  ```rust
  let mut total = 0.0_f32;
  for v in face.corner_verts() {
      total += distance(base_center, v.position);
  }
  let scale = total / face.corner_count() as f32;
  ```

  This makes `offset` a *multiplier of the face's typical radial size*
  rather than an absolute world distance. For example, `offset = 1.0` with
  `use_relative_offset` on lifts the centre by roughly the face's
  characteristic radius, so it produces a similarly-shaped spike on faces
  of very different sizes. Without relative offset, the same `offset` would
  produce a tall spike on a small face and a flat bump on a large one.

  The "characteristic radius" is computed at the *base* centre (the result
  of §3), before the lift is applied, so the scale is stable regardless of
  the final lifted position.

The relative-offset scale uses corner-to-base-centre distances, *not* edge
lengths — so it tracks face *size* (how far the corners spread from the
centre) rather than face *perimeter* (how long its boundary is). For a
regular polygon the two are proportional, so the distinction is invisible;
for irregular polygons the corner-distance measure is more directly tied to
"how far does the spike need to lift to look proportionate".

### 4.3 `offset == 0` — the flat fan

When `offset = 0`, no lift is applied; the centre vertex sits at the base
position computed by `center_mode`. The result is a flat triangulation that
sits in (or very near, for non-planar n-gons) the face's plane. This is the
intended use case for callers that want triangulation only, with no spike
shape.

`use_relative_offset` is irrelevant in this case — it scales zero.

---

## 5. Topology surgery

The surgery is best understood as one input face being replaced by `n`
spawned triangles, with one fresh centre vertex and `n` fresh spoke edges
glueing the triangles together at the apex.

### 5.1 Per-face procedure

For each input face `f` (taken in `faces`-set iteration order — independent
faces are processed sequentially, but the order is arbitrary and not
observable in the output):

1. Compute `base_center` from `f` using the chosen `center_mode` (§3).
2. Compute the relative-offset scale if needed (§4.2).
3. Create the centre vertex `v_c` at `base_center` (without yet applying
   the lift — the lift is applied at step 8 so the customdata interpolation
   in step 6 sees the un-lifted position).
4. Interpolate per-vertex customdata onto `v_c` from `f`'s corners — the
   uniform-weight average (§6.1).
5. Walk the loop cycle of `f`. At each step, the current loop's vertex
   `v_i` and the next loop's vertex `v_{i+1}` together with `v_c` form
   the next triangle. For each such step:
   - If the spoke edges `v_c–v_i` and `v_c–v_{i+1}` don't yet exist
     (i.e. this is the first or second triangle, respectively), create
     them. In a strict "spawn all spokes first" implementation the
     `n` spoke edges are pre-created up-front before the triangle loop
     starts; in a "lazy" implementation they're created on demand. Both
     produce identical output; the up-front approach is slightly
     cheaper because each spoke is needed by exactly two triangles and
     creating them lazily costs a disk-cycle search to dedupe.
   - Create the triangle face with corner verts `(v_i, v_{i+1}, v_c)` and
     bounding edges `(perimeter_edge_i, spoke_{i+1}, spoke_i)`. The
     winding follows from the corner order; see §5.2.
   - Copy face-level customdata from `f` to the new triangle (§6.2).
   - Interpolate loop-level customdata onto the new triangle's three
     loops from `f`'s loops (§6.3).
   - For the first triangle only, *also* compute and stash the centre
     loop's customdata to be reused by every subsequent triangle's centre
     loop — this is an optimisation that avoids re-running the same
     n-gon interpolation `n` times. See §6.3.
6. After the loop, set `v_c.normal = f.normal` (§4.1).
7. Apply the lift: `v_c.position += f.normal * offset * scale`.
8. Kill `f`. This destroys `f`'s own loops as a side effect (loop slots are
   recycled), but the perimeter edges and vertices that `f` used to share
   with its neighbours stay alive — each one still has at least one loop on
   it (from the spawned triangle, or from the neighbouring face that
   already lived across the perimeter edge).

The ordering of step 7 vs step 8 doesn't matter for correctness; step 6 must
happen after step 5's interpolation (which reads `f`'s loops) but before
step 8 (which destroys them).

Steps 5–8 are equivalent to a single Split-Face-Make-Edge invocation
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3) for
*each* spoke, with an Element-Create on `v_c` first. The operator chooses
not to phrase itself that way because the "create the triangles directly
with the perimeter edges and spokes prebuilt" approach is simpler than
the `n−1` chained SFME calls a strict Euler-operator decomposition would
require, and the output is identical.

### 5.2 Triangle winding and the spoke-edge radial

Each spawned triangle is created with corner vertices in the order
`(v_i, v_{i+1}, v_c)`. This order matters because the loop cycle is
traversed in the same order: the spawned triangle has loops at
`v_i → v_{i+1} → v_c → v_i`. Reading the spawned triangle's winding off
its loop cycle gives:

- the perimeter edge (`v_i – v_{i+1}`) traversed *in the same direction as
  the input face traversed it* — the loop at `v_i` on the spawned triangle
  uses the same edge-direction as `f`'s loop at `v_i` did. This is what
  preserves the perimeter edge's radial-cycle invariant: the spawned
  triangle's loop occupies exactly the slot in the perimeter edge's radial
  cycle that `f`'s loop on that edge previously held, so the cycle's length
  is unchanged after the swap.
- the two spokes (`v_{i+1} – v_c` and `v_c – v_i`) traversed in
  *opposite* directions in the two adjacent triangles of the fan — the
  spoke that is `v_{i+1} → v_c` in triangle `i` is `v_c → v_{i+1}` in
  triangle `i+1` (where it sits at the start of the next perimeter edge's
  loop cycle). This is the manifold winding contract from
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §3.3: two
  faces sharing an edge in a closed surface traverse the edge in opposite
  directions, so the surface's outward normal is consistent across the
  shared edge.

The resulting fan therefore has consistent winding: every spawned
triangle's outward normal points the same way as the input face's
*original* outward normal (modulo any tilt introduced by lifting `v_c`).
This is observable behaviour — a downstream operator that asks "what is
this triangle's normal?" will get a sensible answer, not a randomly-flipped
one. A/B testing should pin it.

### 5.3 No vertex separate, no edge separate

Unlike inset and extrude, poke does *not* run any vertex-separate or
edge-separate operations
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7). The
input face's perimeter vertices stay shared with their neighbouring faces;
the perimeter edges stay shared with their radial neighbours. The only
new topology is the centre vertex, the spoke edges, and the triangle
faces — all isolated to the inside of the original face's footprint.

This is what makes poke a "local" operator: it cannot disturb the mesh
outside the footprint of any input face. Two non-adjacent input faces
are guaranteed to produce non-interacting output; even two adjacent input
faces (sharing a perimeter edge) produce non-interacting output, because
the shared perimeter edge's radial cycle is unchanged by either poke
(the shared edge has the same radial-2 cycle before and after, just with
different loops occupying the cycle slots).

### 5.4 No bisector / no offset solver

The position of the centre vertex is a closed-form function of the input
face's corner positions (§3) and the `offset` parameter (§4). No iterative
solver, no per-vertex bisector, no rail-following — none of the geometry
machinery of inset (§5 of [`INSET.md`](INSET.md)) is needed. This makes
poke much cheaper than inset on the same input.

---

## 6. Customdata interpolation

Three classes of new element are created — the centre vertex `v_c`, the
spawned triangle faces, and their loops — and each needs customdata
populated. The operator follows the conventions of
[`../BMESH.md`](../BMESH.md) §10 ("Custom data interpolation on topology
change"), and in particular the polygon-interior resample of §10.1, with
specific rules per class.

### 6.1 Centre vertex — interpolated from the face's corners

`v_c`'s per-vertex customdata is resampled from the input face's corners at
`v_c`'s position, using the **polygon-interior customdata resample** specified
in [`../BMESH.md`](../BMESH.md) §10.1. Equivalently, it is the result of
`BM_vert_interp_from_face` applied to `v_c` from `f`: project each corner and
`v_c` into the face's axis-dominant 2D plane (§10.1.1), compute one **mean value
coordinate** weight vector at the projected position of `v_c` (§10.1.2), and
blend every per-vertex layer by those weights. The weights are *not* a
triangle-fan barycentric or bilinear blend; for an n-gon (n ≥ 4) they are
the mean-value weights the shared subsection pins.

For a centre at the geometric `MEAN` position (§3.1) on a *regular* polygon,
the mean-value weights at the projection of `v_c` collapse to the uniform
`1/n` weights, so the result matches the uniform average exactly.

For a centre at `MEAN_WEIGHTED` or `BOUNDS`, or for an irregular polygon, the
geometric centre is *not* the uniform centroid, so the mean-value weights at
the projection of `v_c` are not uniform — they are whatever §10.1.2's formula
yields at that 2D point. This is the correct
behaviour for spatially-varying attributes (UVs, colours, masks): the
interpolated value at `v_c` should reflect `v_c`'s actual position within
the face's parameter space.

The current loopmesh implementation (as of writing) uses the uniform
`1/n`-weight average unconditionally and is therefore exactly correct for
`MEAN` and slightly off (by a barycentric vs uniform discrepancy) for the
other two centre modes. This is a documented gap; an A/B test that
exercises a `MEAN_WEIGHTED` poke on a face with non-trivial per-vertex
customdata will catch it.

### 6.2 Spawned faces — copy from the input face

Each spawned triangle's face-level customdata is a verbatim copy of the
input face's face-level customdata. Per-face attributes (material index,
smooth flag, custom face floats) are copied wholesale; the triangles
inherit the input face's identity at the face-attribute level.

This is the standard "split-face copy" rule from
[`../BMESH.md`](../BMESH.md) §11: when an operator splits one face into
many, every resulting face copies the source's face-level attributes
verbatim.

### 6.3 Spawned loops — copy at the perimeter, interpolate at the centre

Each spawned triangle has three loops:

- the **`v_i` loop** (at the start of the perimeter edge in this
  triangle's cycle) copies its loop-level customdata verbatim from `f`'s
  loop at `v_i`;
- the **`v_{i+1}` loop** (at the end of the perimeter edge) copies
  verbatim from `f`'s loop at `v_{i+1}`;
- the **`v_c` loop** (the spike apex's corner in this triangle) is
  interpolated from *every* corner loop of `f` using the same mean-value
  resample as for `v_c`'s vertex data (§6.1, i.e.
  [`../BMESH.md`](../BMESH.md) §10.1).

This means perimeter-side loop attributes (UVs, vertex colours, etc.)
flow continuously from `f` into every triangle — there is no seam at the
perimeter — and the apex loops all carry the same value, which is the
interpolated-at-centre value.

The operator interpolates the apex-loop customdata **only once**, for
the first spawned triangle, and copies that interpolated block verbatim
to every subsequent triangle's apex loop. This is an O(n) optimisation
over the naive O(n²) "interpolate per triangle" approach: the apex is
the same 3D point and the same barycentric-weight set for every triangle,
so the interpolated result is the same. The "first triangle interpolates,
the rest copy" pattern is what produces the **`l_center_example`** stash
referred to in BMesh's `poke` source.

```rust
// Conceptual pattern, one input face:
let v_c = create_vertex(base_center);
interpolate_vertex_data_from_face_corners(v_c, f);  // §6.1

let mut center_loop_template: Option<LoopData> = None;

for i in 0..n {
    let tri = create_triangle((corners[i], corners[(i + 1) % n], v_c));
    copy_face_data(tri, f);                            // §6.2

    // Perimeter loops copy from the input face's loops at the same verts:
    copy_loop_data(tri.loop_at(corners[i]),       f.loop_at(corners[i]));
    copy_loop_data(tri.loop_at(corners[(i+1)%n]), f.loop_at(corners[(i+1)%n]));

    // Apex loop: interpolate once, copy thereafter.
    let apex_loop = tri.loop_at(v_c);
    if let Some(template) = &center_loop_template {
        copy_loop_data(apex_loop, template);
    } else {
        interpolate_loop_data_from_face_corners(apex_loop, f); // §6.1 analogue
        center_loop_template = Some(apex_loop.data_snapshot());
    }
}
```

### 6.4 Multires displacement layers

If the mesh carries a CD_MDISPS (multiresolution displacement) loop layer,
each spawned triangle additionally needs that layer remapped — the
multires grid is a per-loop data structure parameterised on the loop's
position within its face, so a triangle whose corners are at three
particular places within `f`'s polygon needs the multires grid resampled
at those new positions.

The operator handles this through the same `BM_face_interp_multires` hook
(anchored in [`../BMESH_API.md`](../BMESH_API.md) §11; see also
[`../BMESH.md`](../BMESH.md) §10.2) that mid-level inset, extrude, and other
face-splitting ops use. The hook is a
no-op when the CD_MDISPS layer doesn't exist; when it does, it runs once
per spawned triangle and is the most expensive customdata step the
operator performs.

The current loopmesh implementation has no multires layer support and
therefore skips this step entirely. Parity for multires is gated on
loopmesh growing a CD_MDISPS-equivalent layer kind.

---

## 7. Output buffers

The operator emits two output buffers, built from BMOP tool-flag bits
enabled on every newly-created vertex and face as they're created:

- **`verts.out`** — the centre vertices `v_c`, one per input face. Order
  is the input-`faces`-set iteration order. The new spoke edges are *not*
  in this buffer (no `edges.out` exists); a caller that needs them must
  walk the disk cycle of each centre vertex.
- **`faces.out`** — the spawned triangles, in the order they were created
  (which is the input face's loop-cycle order, per input face,
  concatenated across input faces). For an input face of `n` corners, its
  contribution to this buffer is exactly `n` triangles in the order
  matching the loop cycle.

Spoke edges are reachable but not enumerated. Killed input faces are not
in the output (the operator does not maintain a "killed-things" buffer).

The two buffers are independent: `verts.out` has one entry per input
face, `faces.out` has `sum(corner_count(f) for f in input)` entries.

---

## 8. Edge cases

The following cases have well-defined behaviour but are worth calling
out because they're easy to get wrong:

- **Triangle input.** The minimum face size, `n = 3`. Poke turns one
  triangle into three triangles meeting at a centre vertex. No
  degenerate handling is needed — the formulae of §3 all reduce sensibly
  at `n = 3` (the `MEAN` and `MEAN_WEIGHTED` centroids of a triangle
  coincide with the barycentre; the `BOUNDS` centre is in general
  distinct from them but still well-defined).

- **Quad input.** `n = 4`. Poke produces four triangles. This is the
  most common interactive use of the operator — it is the "triangulate
  a quad with a centre vertex" tool that is sometimes preferred over
  the diagonal-cut triangulation because it gives both diagonals the
  same status (neither is "the cut", both quad diagonals are implied by
  the four triangles' edges).

- **N-gon input (n ≥ 5).** Poke turns one n-gon into `n` triangles. No
  triangulation policy choice is needed (unlike triangulate, which must
  pick a triangulation pattern). The centre formulae of §3 are the only
  variable.

- **Concave input face.** The centre may lie outside the face's
  polygon (in its plane). The spawned triangles will then be
  self-intersecting or have inverted winding relative to the input
  face's outward normal. The operator does not detect this case; it
  produces whatever triangles result from the formula. Callers that
  need concave-safe behaviour should pre-process the input (e.g. via
  triangulate, or by choosing `MEAN_WEIGHTED` which is more likely to
  produce an interior centre than `BOUNDS`).

- **Non-planar (skewed) input face.** The "face plane" is not
  well-defined, but the centre formulae still produce a meaningful
  point in the affine span of the corners. The face's stored normal
  is the operator's best-fit normal for the face, and the `offset`
  lift uses it as-is. The result is a fan of triangles meeting at a
  centre that is *not* coplanar with any three of the input corners
  in general — the fan thus has bent triangles, which is the
  geometrically correct outcome.

- **Degenerate (zero-area) input face.** All corners collinear.
  `MEAN_WEIGHTED` and `MEAN` still produce a well-defined centre on
  the degenerate line; `BOUNDS` produces the line's midpoint.
  Triangles spawned from a zero-area face are themselves degenerate
  (zero area). The operator does not detect this; the output is
  zero-area triangles. A `BM_face_normal_update` call on a zero-area
  face produces a zero vector for the normal, so `offset != 0` with
  a zero-area input lifts the centre by zero distance regardless of
  `offset`'s magnitude.

- **`offset = 0` on a planar face.** The centre vertex is placed
  exactly in the face's plane. The spawned triangles are coplanar
  with the input face. The result is a flat triangulation.

- **`offset < 0`.** Lifts in the direction opposite the face's normal.
  Useful for inset-like "carve a centre into the face" effects. The
  algorithm is symmetric — sign is just a multiplier.

- **`use_relative_offset` on a zero-area face.** The scale factor
  collapses to zero (all corners are at distance ≤ ε from the centre),
  so the lift is zero regardless of `offset`. This is the same outcome
  as `offset = 0` and is the well-defined behaviour.

- **Empty `faces` input.** The operator does nothing. Both output
  buffers are empty.

- **Single input face whose perimeter touches itself.** A face whose
  loop cycle visits the same vertex twice (e.g. a "figure-eight" face,
  legal in BMesh's non-manifold model). The spawned triangles
  include two triangles sharing the same `v_i = v_j` corner; the
  spoke `v_c – v_i` would then be needed by *two* non-adjacent
  triangles in the fan. The "pre-create n spokes" approach handles
  this correctly because the spoke is created once and used twice;
  the "lazy create" approach must dedupe via a disk-cycle search.
  Either way, the spoke's radial cycle ends up with four loops on it
  (two pairs of opposite-winding triangles), one of the rare cases
  where poke produces a non-manifold radial. This case is exotic and
  not worth special-casing in interactive code.

- **Stale face normal at call time.** §4.1 — the lift direction is
  whatever the face's current stored normal says. Callers that have
  not recently updated the face normal will get a lift in a stale
  direction. The BMesh operator framework's normals-recalc flag
  arranges this automatically; standalone callers must do it
  themselves.

---

## 9. Implementation pseudocode

A whole-of-operator outline:

```rust
fn poke(mesh: &mut Mesh, params: PokeParams) -> (Vec<VertRef>, Vec<FaceRef>) {
    let mut out_verts = Vec::new();
    let mut out_faces = Vec::new();

    for f in params.faces.iter() {
        let n = corner_count(f);
        let corners: Vec<VertRef> = corner_verts(f).collect();
        let orig_loops: Vec<LoopRef> = face_loops(f).collect();

        // §3 — base centre position.
        let base_center = match params.center_mode {
            CenterMode::MeanWeighted => center_mean_weighted(f),
            CenterMode::Mean         => center_mean(f),
            CenterMode::Bounds       => center_bounds(f),
        };

        // §6.1 — create centre vertex with interpolated per-vertex data.
        let v_c = create_vertex(mesh, base_center);
        interpolate_vertex_data_from_face_corners(mesh, v_c, f);

        // §5.1 — pre-create n spoke edges.
        let mut spokes: Vec<EdgeRef> = (0..n)
            .map(|i| create_edge(mesh, v_c, corners[i]))
            .collect();

        // §5.1 — spawn n triangles.
        let mut center_loop_template: Option<LoopData> = None;
        for i in 0..n {
            let j = (i + 1) % n;
            let tri = create_face(mesh,
                &[corners[i], corners[j], v_c],
                &[face_perimeter_edge_at(f, i), spokes[j], spokes[i]]);

            copy_face_data(mesh, tri, f);                  // §6.2

            let l_per_a = loop_at_vert(tri, corners[i]);
            let l_per_b = loop_at_vert(tri, corners[j]);
            let l_apex  = loop_at_vert(tri, v_c);

            copy_loop_data(mesh, l_per_a, orig_loops[i]);  // §6.3
            copy_loop_data(mesh, l_per_b, orig_loops[j]);

            if let Some(t) = &center_loop_template {
                copy_loop_data(mesh, l_apex, t);
            } else {
                interpolate_loop_data_from_face_corners(mesh, l_apex, f);
                center_loop_template = Some(snapshot_loop_data(mesh, l_apex));
            }

            if has_multires(mesh) {
                interp_multires_for_face(mesh, tri, f, /* face centres */);
            }

            out_faces.push(tri);
        }

        // §4 — finalise centre vertex's normal and position.
        set_vertex_normal(mesh, v_c, face_normal(f));
        let scale = if params.use_relative_offset {
            mean_corner_distance(corners.iter().map(|v| vert_position(*v)), base_center)
        } else {
            1.0
        };
        translate_vertex(mesh, v_c, face_normal(f) * params.offset * scale);

        // §5.1 step 8 — destroy original face.
        kill_face(mesh, f);

        out_verts.push(v_c);
    }

    (out_verts, out_faces)
}
```

The Euler-operator inventory the algorithm conceptually uses (per
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8):

- Element creation (`BM_vert_create`, `BM_edge_create`,
  `BM_face_create_quad_tri` / `BM_face_create_verts`) — for the centre
  vertex, the n spokes, and the n triangles.
- Face kill (`BM_face_kill`) — for the input face, after all triangles
  have been spawned and customdata copied.

No SEMV / JEKV / SFME / JFKE / loop-reverse / edge-separate /
vertex-separate calls are needed. The operator is built entirely out of
element creation plus one face kill per input face.

---

## 10. Complexity

Poke is linear in the input size:

- Per input face of `n` corners: O(n) work to compute the centre, O(n)
  to create the centre vertex with interpolated data (the
  barycentric-from-face-corners interpolation is O(n)), O(n) to
  pre-create spokes, O(n) to spawn triangles, O(n) to copy perimeter
  loop data (`2n` copies, two per triangle), O(n) for face data copies,
  O(1) per triangle for the apex loop copy (after the first), O(n) for
  multires if present, O(1) for the centre lift, O(1) for the face kill.
  Total per input face: O(n).
- Across all input faces: O(sum of corner counts), i.e. linear in the
  total number of input loops.

No allocations beyond the output buffers and a constant per-face stack
for the corner/edge arrays. The interpolation steps' weight arrays are
O(n) per face and ideally come from a stack-allocated small-buffer (the
"small vec" idiom).

The operator's hot loops are the customdata copy at each spawned
triangle (mostly memcpy-sized copies of the loop data block) and the
multires resampling, if active. Both are local memory-bandwidth-bound;
poke does not allocate, search, or branch significantly per loop.

---

## 11. Equivalence and testing

Two poke implementations are considered compatible if, for every
operator-parameter tuple and every input mesh, the post-poke meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- vertex positions to within a small floating-point tolerance (the
  centre formulae use different-but-equivalent arithmetic across
  implementations; `MEAN_WEIGHTED` in particular has a sum-of-products
  whose order may differ);
- customdata values to within a small floating-point tolerance (the
  barycentric interpolation at the apex loop is sensitive to the axis
  projection choice — see `BM_loop_interp_from_face` in
  [`../BMESH_API.md`](../BMESH_API.md));
- the order of newly-created triangles in `faces.out` (which follows
  the input face's loop-cycle order — but the *starting* loop of that
  cycle is not part of the contract; an A/B test should canonicalise on
  the face's lowest-indexed corner vertex, or accept rotations of the
  triangle order around the fan);
- the order of newly-created centre verts in `verts.out` (which
  follows input-`faces`-set iteration order — the order is the
  iteration order over the `faces` slot's buffer, which is itself
  insertion order; A/B tests should pass `faces` in the same order to
  both implementations).

Strong A/B cases to cover (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`):

- **Single triangle face, all three centre modes, `offset = 0`.**
  Pins the per-mode centre formulae on the minimum-size input.
- **Single quad face, all three centre modes, `offset = 0`.** Pins
  centre formulae on a regular polygon (the two means should give the
  same result; bounds should differ in general).
- **Single irregular quad face (one corner displaced), all three centre
  modes, `offset = 0`.** Pins the difference between `MEAN` and
  `MEAN_WEIGHTED` — the former biases toward the displaced corner more
  than the latter does.
- **Single pentagon n-gon, default mode, `offset = 0`.** Pins the
  n-gon case.
- **Single hexagonal n-gon, default mode.** Pins the larger n-gon
  case.
- **Quad face, `offset = 0.5`, `use_relative_offset = false`.** Pins
  the absolute-offset lift.
- **Quad face, `offset = 1.0`, `use_relative_offset = true`.** Pins
  the relative-offset scale on a known-radius input.
- **Quad face, `offset = -1.0`, `use_relative_offset = true`.** Pins
  the negative-lift direction.
- **Quad face with a UV layer.** Pins the apex-loop interpolation
  (every spawned apex loop must carry the same interpolated UV; the
  perimeter loops must match the input face's per-corner UVs exactly).
- **Quad face with per-vertex colour layer.** Pins the centre-vertex
  per-vertex-data interpolation.
- **Two non-adjacent quads, both selected.** Pins the multi-face
  case; each poke must be independent.
- **Two adjacent quads, both selected.** Pins the shared-perimeter
  case; the shared edge must end up with the same radial-2
  configuration after, with one triangle from each poke's fan
  occupying the slot.
- **Concave n-gon face.** Pins the concave behaviour (the operator
  should produce the same self-intersecting fan as BMesh, even though
  the output is geometrically poor — equivalence is about matching
  BMesh's output, not about geometric quality).
- **Non-planar n-gon (skewed quad).** Pins the
  best-fit-normal handling and the apex-loop interpolation under a
  non-flat axis-dominant projection.
- **Multi-face input where the per-face output ordering matters.**
  Pins the `faces.out` ordering contract (§7).
