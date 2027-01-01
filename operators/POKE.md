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

Poke resamples the centre's attributes with the face-level interpolation
described in [`../BMESH.md`](../BMESH.md) §10.1. The matching API entry points
are listed in [`../BMESH_API.md`](../BMESH_API.md) §11.

---

## 1. Parameters

Poke takes a face set and three knobs that together choose the centre point:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | face set | (required) | The input faces. Each is poked and killed in turn, in the order the caller gives them; there is no notion of a "region" or shared boundary across the input set. |
| `center_mode` | enum | `MEAN_WEIGHTED` | Selects the formula that computes the centre vertex's *base* position from the input face. One of `MEAN_WEIGHTED`, `MEAN`, or `BOUNDS` — see §3. |
| `offset` | float | `0.0` | Distance the centre vertex is lifted along the face's normal *after* the base position is computed. Positive values lift in the direction of the face's outward normal; negative lift in the opposite direction. |
| `use_relative_offset` | bool | `false` | If set, multiply `offset` by the per-face average distance from the centre to its corner vertices. The lift then scales naturally with the face's overall size. See §4.2. |

The operator emits two output buffers:

| Output | Type | Contents |
|---|---|---|
| `verts.out` | vert set | The newly-created centre vertex of every poked face, one per input face, in storage order (§7). |
| `faces.out` | face set | The newly-created triangle faces, `n` per input face of `n` corners, in storage order (§7). |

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

[![Poke replaces square f with four triangles. Four spokes join v0, v1, v2 and v3 to the new centre vertex v_c.](../assets/illustrations/poke-fan-light.webp)](../assets/illustrations/poke-fan-light.webp)

*Follow the square clockwise from v0 at the upper left. The top,
right, bottom and left sides of f become the bases of t0, t1, t2
and t3 respectively. With `MEAN_WEIGHTED`, zero offset and relative
offset off, all four spokes meet at `v_c` in the centre of the square.*

<details markdown>
<summary>Text diagram</summary>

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

</details>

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

Three centre formulae are exposed. Each computes one point from the face's corner
positions. It is usually in or near the face's plane (§3.4).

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
midpoint of the segment that joins the midpoints of the two diagonals. For
irregular n-gons it biases toward the *side with more corners* — three
close-together corners on one side of an otherwise convex hexagon will pull
the centre toward that side.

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
    if total_weight != 0.0 { acc / total_weight } else { acc }
}
```

The weighted sum is divided by any total weight other than exactly 0, however small.
At a total of 0 every weight is 0, so the sum is still zero and the centre is the
origin of the mesh's coordinates, wherever the face is. It does not fall back to the
mean of the corners. A NaN total is divided by, and every coordinate of the centre is
then NaN.

The total is 0 when every edge length is 0 in `f32`. That happens when all corners
share one point, and also when they differ by so little that the squares in the length
round to 0. Corners at `(1, 2, 0)` and `(1, 2, 1e-23)` have a length of 0 between them,
so a face with only such corners gets its centre at `(0, 0, 0)`. At `(1, 2, 0)` and
`(1, 2, 5e-23)` the length is above 0, and the centre is near `(1, 2, 0)`. The two
sides meet at a difference of about `2.6e-23`.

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

The result may lie outside the convex hull of the face's corners, and on a face
tilted against the axes it may lie off the face's plane (§3.4). For a concave n-gon
whose bounding box centre falls in a "notch", the centre vertex is placed in that
notch and the resulting fan triangles will be degenerate or self-intersecting.
The other two formulae are convex combinations of corner positions, except
`MEAN_WEIGHTED` at a total weight of 0 (§3.2). Otherwise their centre lies within the
convex hull of the face's corners, which for a concave polygon can still be
outside the polygon.

`BOUNDS` is useful when the input is known to be axis-aligned (e.g. a
grid-shaped quad whose centre under `MEAN` would coincidentally land on
the same place but whose `BOUNDS` evaluation is cheaper than averaging),
or when the caller specifically wants the bounding-box semantic. For
general-purpose use, the two mean formulae are usually a better choice.

### 3.4 When the centre lies in the face's plane

This section leaves out `MEAN_WEIGHTED` at a total weight of 0, whose centre is the
origin (§3.2).

On a planar face, the `MEAN` and `MEAN_WEIGHTED` centres lie in the face's plane, up
to rounding, because each is a weighted average of the corners. The `BOUNDS` centre
takes each coordinate from the corners separately. It lies in the plane when the plane
is perpendicular to a coordinate axis, but need not when the face is tilted against
the axes. A triangle with corners `(1,0,0)`, `(0,1,0)` and `(0,0,1)` lies in the plane
`x + y + z = 1`. Its `BOUNDS` centre is `(0.5, 0.5, 0.5)`, where the sum is 1.5, and
both means give `(1/3, 1/3, 1/3)`.

The corners of a non-planar ("skewed") n-gon share no plane, so no centre can lie in
one. The operator computes the centre in the same way for every face. The `offset`
lift (§4) then uses the face's *stored* normal, which for a non-planar face is a best
fit.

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

The operator does not recompute the normal. It reads the face's stored
normal twice: for the lift direction here, and for the projection plane of the
attribute resample (§6.1 step 1). If a previous operation left the normal
stale, both use the stale value. Callers that care must recompute the input
faces' normals before the poke call ([`../BMESH_API.md`](../BMESH_API.md) §6).
Poke's operator definition does ask the operator framework for a whole-mesh
normals update ([`../BMESH.md`](../BMESH.md) §11.2), but that update runs
after the operator body finishes. It fixes the new triangles' normals; it does
not refresh the normal poke reads.

The newly-created centre vertex's own normal is set to the input face's
normal as well — it's the only sensible per-vertex normal at a freshly-made
spike apex, since `v_c` has no incident geometry other than the spawned
triangles, which all share the input face's normal direction (or at least
start with it; for non-zero `offset` the triangle normals will diverge from
the input face's normal once `v_c` is displaced). When poke runs through the
operator framework, the whole-mesh normals update that follows replaces this
value with a normal computed from the fan triangles.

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
position computed by `center_mode`. On a planar face the result is a flat
triangulation in the face's plane, provided that position is in the plane (§3.4).
This is the intended use case for callers that want triangulation only, with no spike
shape.

`use_relative_offset` is irrelevant in this case — it scales zero.

---

## 5. Topology surgery

The surgery is best understood as one input face being replaced by `n`
spawned triangles, with one fresh centre vertex and `n` fresh spoke edges
glueing the triangles together at the apex.

### 5.1 Per-face procedure

Take the input faces one at a time, in the order the caller gives them. Finish each
one, step 8 included, before starting the next. The order decides where the new
elements are stored (*Creation order* below). For each input face `f`:

1. Compute `base_center` from `f` using the chosen `center_mode` (§3).
2. Compute the relative-offset scale if needed (§4.2).
3. Create the centre vertex `v_c` at `base_center`. The lift waits until
   step 7, so the interpolation in steps 4 and 5 sees the un-lifted position.
4. Resample per-vertex customdata onto `v_c` from `f`'s corners, using the
   mean-value weights at `v_c`'s position (§6.1).
5. Walk the loop cycle of `f`. At each step, the current loop's vertex
   `v_i` and the next loop's vertex `v_{i+1}` together with `v_c` form
   the next triangle. For each such step:
   - Create the spoke edges `v_c–v_i` and `v_c–v_{i+1}` if they don't exist
     yet. Creating all the spokes before the first triangle gives the same
     result, as long as their order and stored ends are those below.
   - Create the triangle face with corner verts `(v_i, v_{i+1}, v_c)`, its
     first corner at `v_i`, and bounding edges
     `(perimeter_edge_i, spoke_{i+1}, spoke_i)`. The winding follows from the
     corner order; see §5.2. The perimeter edge is the one that
     `BM_edge_exists(v_i, v_{i+1})` returns ([`../BMESH_API.md`](../BMESH_API.md)
     §6). That is `f`'s own edge unless a coincident one is met first.
   - Copy face-level customdata from `f` to the new triangle (§6.2).
   - Copy the two perimeter loops' data from `f`'s loops. On the first
     triangle, blend the apex loop with the step 4 weights; on every later
     triangle, copy that first apex block (§6.3).
6. After the loop, set `v_c.normal = f.normal` (§4.1).
7. Apply the lift: `v_c.position += f.normal * offset * scale`.
8. Kill `f`. This destroys `f`'s own loops as a side effect (loop slots are
   recycled), but every perimeter edge and vertex stays alive. A perimeter
   edge keeps at least one loop, the spawned triangle's, unless the lookup in
   step 5 returned a coincident edge. `f`'s own edge then loses a loop, and
   becomes a wire edge if `f` was its only face.

Step 8 runs last, because steps 5, 6 and 7 all read `f`. Step 7 runs after
steps 4 and 5, which read `v_c`'s un-lifted position. Step 6 can run anywhere
before step 8.

**Creation order.** Number the corners from `f`'s first loop. For each input face, the
new elements are created in this order:

1. The centre vertex.
2. The spokes of corners `0` to `n − 1`. Spoke 0 is stored with the centre as its first
   endpoint and corner 0 as its second. Every later spoke is stored the other way
   round, from its corner to the centre. Spoke 0 differs because it is the closing edge
   of the first triangle ([`../BMESH_API.md`](../BMESH_API.md) §3).
3. The triangles of sides `0` to `n − 1`.

Triangles and spokes may be interleaved, since they are stored apart.

A chain of face splits
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3) can build the same
fan up to isomorphism. It does not give the storage order or the stored ends above.

### 5.2 Triangle winding and the spoke-edge radial

Each spawned triangle is created with corner vertices in the order
`(v_i, v_{i+1}, v_c)`. This order matters because the loop cycle is
traversed in the same order: the spawned triangle has loops at
`v_i → v_{i+1} → v_c → v_i`. Reading the spawned triangle's winding off
its loop cycle gives:

- the perimeter edge (`v_i – v_{i+1}`) traversed *in the same direction as
  the input face traversed it* — the loop at `v_i` on the spawned triangle
  uses the same edge-direction as `f`'s loop at `v_i` did. The new loop
  does not take the place of `f`'s loop in the edge's radial cycle. It goes in
  right after the radial entry and becomes the entry
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5), and
  `f`'s loop is removed in step 8. The length of the cycle ends up as it was,
  unless the triangle went on a coincident edge (§5.1).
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
faces (sharing a perimeter edge) produce non-interacting output: each poke
swaps one loop on the shared edge for another, so it has two loops before and
after. Their order in the radial cycle can change (§5.2). A coincident edge is
the exception, since a triangle can go on that one instead (§5.1).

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
`v_c`'s un-lifted position, using the polygon-interior resample of
[`../BMESH.md`](../BMESH.md) §10.1:

1. Project each corner of `f` and `v_c` into the plane perpendicular to
   `f`'s stored normal, in the frame of §10.1.1. The normal is read as stored. If it
   is zero, the frame is the one §10.1.1 builds from a tangent of `f`.
2. Compute one mean-value weight per corner at `v_c`'s projected position
   (§10.1.2). The weight vector is computed once per input face.
3. Blend every per-vertex layer with those weights, under each layer's own
   interpolation policy (§10.1.4).

The resample runs in every `center_mode`, `MEAN` included. The mode only
decides where `v_c` sits (§3). The attribute weights are always the mean-value
weights at that point, never the `1/n` weights that `MEAN` uses for the
position.

When the stored normal is the face's own, some faces do give `1/n` weights at the
`MEAN` centre, so there the mean-value weights equal the `1/n` weights `MEAN` uses for
the position:

- Any triangle with area. Mean-value weights on a triangle are its barycentric
  coordinates, which are `1/3` each at the corner average.
- A planar face whose symmetries carry any corner onto any other, such as a
  regular polygon or a rectangle. `MEAN_WEIGHTED` gives the same centre on
  such a face. `BOUNDS` does too when the face is centrally symmetric.
- Some faces without that symmetry. An isosceles trapezoid gets `1/4` at its
  corner average.

A zero or stale normal foreshortens the face. A triangle keeps `1/3` as long as its
projection has area. With a zero normal, a rectangle and an isosceles trapezoid keep
`1/4` under the same condition, because the tangent axis (§10.1.1) foreshortens them
along or across their parallel sides. A regular polygon of five or more corners generally gets
unequal weights. With a stale normal, so do rectangles and trapezoids.

The list is not exhaustive. Most other faces get unequal weights in every
mode, `MEAN` included: the right trapezoid `(0,0), (3,0), (1,1), (0,1)` gets
about `0.30, 0.20, 0.40, 0.10` at its corner average. Check the weights of any
fixture meant to tell mean-value weights from `1/n`.

On a concave face some weights can be negative (§10.1.2). Whether they are
depends on where `v_c` falls. A concave quad at its corner average gets either
no negative weights or two, and shapes with none are the more common.
Layers that blend linearly extrapolate past the corner values when a weight is
negative. In the deform-weight layer, a group whose summed contribution is
negative stays negative, since only the upper bound clamps
([`../BMESH.md`](../BMESH.md) §10.4.3).

### 6.2 Spawned faces — copy from the input face

Each spawned triangle copies the input face's face layers and material index.
It also copies the smooth and hidden flags, but not selection (§6.5). This is the
create-from-example copy of [`../BMESH.md`](../BMESH.md) §13, with the input face
as the example.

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

BMesh computes the §6.1 weight vector once per face and uses it for both the
centre vertex's data and the first apex loop's data. One call of the loop hook
blends both, so a zero stored normal gives both the tangent frame of
[`../BMESH.md`](../BMESH.md) §10.1.1, or the zero-normal frame if the tangent is zero
too.

The operator interpolates the apex-loop customdata only once, for the first
spawned triangle, and copies that block verbatim to every later triangle's
apex loop. Every apex loop sits at the same point with the same weights, so
interpolating each one would give the same block at O(n²) total cost instead
of O(n).

```rust
// Conceptual pattern, one input face:
let orig_loops: Vec<LoopRef> = f.loops().collect();   // corner i's loop at i
let v_c = create_vertex(base_center);
let weights = mean_value_weights(f, v_c.position);    // §6.1, solved once
blend_vertex_data(v_c, f.corner_verts(), &weights);   // §6.1

let mut center_loop_template: Option<LoopData> = None;

for i in 0..n {
    let tri = create_triangle((corners[i], corners[(i + 1) % n], v_c));
    copy_face_data(tri, f);                            // §6.2

    // Perimeter loops copy from the input face's loops at the same corners. Take
    // those by corner number: a vertex can be at two corners of `f`.
    copy_loop_data(tri.loop_at(corners[i]),       orig_loops[i]);
    copy_loop_data(tri.loop_at(corners[(i+1)%n]), orig_loops[(i+1)%n]);

    // Apex loop: interpolate once, copy thereafter.
    let apex_loop = tri.loop_at(v_c);
    if let Some(template) = &center_loop_template {
        copy_loop_data(apex_loop, template);
    } else {
        blend_loop_data(apex_loop, f.loops(), &weights);  // same weights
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

The operator does this with the same face-to-face multires resample that
inset, extrude and the other face-splitting operators use
([`../BMESH.md`](../BMESH.md) §10.2; entry point in
[`../BMESH_API.md`](../BMESH_API.md) §11). The step is skipped when the mesh
has no CD_MDISPS layer. When it has one, the resample runs once per spawned
triangle and is the most expensive customdata step the operator performs.

### 6.5 Header flags

| Element | Smooth (face), seam and sharp (edge) | Hidden | Selected |
|---|---|---|---|
| spawned triangle | smooth if the input face is | hidden if the input face is | never |
| spoke edge | not a seam, not sharp | no | never |
| centre vertex | | no | never |
| perimeter edges and vertices, and every other original element | kept | kept | kept |

The centre vertex and the spokes are created without an example, so they are plain
even when the input face and its whole perimeter are hidden. A selected input face
takes its selection with it when it is killed.

The operator carries the framework's selection flush ([`../BMESH.md`](../BMESH.md) §6).
It never selects a created element: no spoke can become selected because its
centre vertex is not, and no triangle can because its spokes are not.

---

## 7. Output buffers

The operator emits two output buffers, built from tool-flag bits
enabled on every newly-created vertex and face as they're created:

- **`verts.out`** — the centre vertices `v_c`, one per input face. The new spoke
  edges are *not* in this buffer (no `edges.out` exists); a caller that needs them
  must walk the disk cycle of each centre vertex.
- **`faces.out`** — the spawned triangles, `n` for an input face of `n` corners.
  Hidden triangles are included.

Both are in storage order, not in creation order. A new element takes the slot freed
last, and a slot past the end only when none is free. The two orders therefore differ
in these cases:

- `verts.out` follows the input order unless the mesh had free vertex slots before the
  call.
- `faces.out` is never in creation order when two or more faces are poked on a mesh with
  no free face slot. Each input face is killed before the next is poked, so the next
  face's first triangle takes its slot. On a mesh with free face slots it depends on
  which slots are free, even for one face.

Example: a fresh mesh of two quads in slots 0 and 1, poked in that order. Quad 0's
triangles take slots 2 to 5, and slot 0 becomes free. Quad 1's take slot 0 and slots
6 to 8. `faces.out` lists quad 1's first triangle, quad 0's four, and then quad 1's
other three.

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
  degenerate handling is needed; the formulae of §3 all work at
  `n = 3`. The `MEAN` centre is the barycentre. The `MEAN_WEIGHTED`
  centre is the centroid of the triangle's boundary, which matches the
  barycentre only on an equilateral triangle: a 3-4-5 triangle with
  corners `(0,0), (3,0), (0,4)` gives `(1, 1.5)` against `(1, 4/3)`.
  The `BOUNDS` centre generally differs from both.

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
  produce an interior centre than `BOUNDS`). The attribute resample at the
  centre can give some corners negative weights here, in every
  `center_mode` (§6.1).

- **Non-planar (skewed) input face.** The "face plane" is not
  well-defined, but the centre formulae still produce a meaningful
  point (§3.4). The face's stored normal
  is the operator's best-fit normal for the face, and the `offset`
  lift uses it as-is. The result is a fan of triangles meeting at a
  centre that is *not* coplanar with any three of the input corners
  in general — the fan thus has bent triangles, which is the
  geometrically correct outcome.

- **Degenerate (zero-area) input face.** All corners collinear.
  `MEAN_WEIGHTED` and `MEAN` still produce a well-defined centre on
  the degenerate line; `BOUNDS` produces the line's midpoint. If every edge
  length is 0, as when all corners share one point, the `MEAN_WEIGHTED` centre is
  the origin (§3.2), while `MEAN` and `BOUNDS` still give the shared point.
  Triangles spawned from a zero-area face are themselves degenerate
  (zero area). The operator does not detect this; the output is
  zero-area triangles. Recomputing the normal of a zero-area face
  gives a zero vector, and no `offset` then lifts the centre. A stale non-zero
  normal still does.
  A zero normal gives the attribute resample no projection direction, so it uses a
  direction perpendicular to the face's line, and the face stays a line in 2D. The
  exceptions are a triangle with two corners at one point and a quad whose corners run
  `A, B, A, B`. Their tangent is zero, so they are projected along `z`
  ([`../BMESH.md`](../BMESH.md) §10.1.1). If their line is along `z` they become a
  point, and the centre gets 0 as described below.

  Where the face stays a line, the centre lies on at least one edge, and the first corner or edge to pass the
  boundary tests decides its attributes ([`../BMESH.md`](../BMESH.md) §10.1.3). On a
  triangle whose second corner is halfway between the other two, that is the mean of
  those two, not `1/3` of each corner. If every corner is at one point, the centre gets
  0 in every float, integer and byte-colour layer (§10.1.2). That holds for a
  `MEAN_WEIGHTED` centre at the origin too, where the corners are all in one direction
  from it.

- **`offset = 0` on a planar face.** When the base centre lies in the face's plane
  (§3.4), the spawned triangles are coplanar with the input face and the result is a
  flat triangulation. A `BOUNDS` centre off the plane gives a fan that is not flat
  even without a lift. With every corner at one point, a `MEAN_WEIGHTED` centre at the
  origin (§3.2) gives triangles of zero area that reach from that point to the origin.

- **`offset < 0`.** Lifts in the direction opposite the face's normal.
  Useful for inset-like "carve a centre into the face" effects. The
  algorithm is symmetric — sign is just a multiplier.

- **`use_relative_offset` on a zero-area face.** The scale is still the mean
  distance from the base centre to the corners (§4.2). It is not 0 for corners spread
  along a line. The lift is 0 there because a recomputed normal is zero, and a stale
  non-zero normal does lift the centre. When all corners share one point, the scale
  is 0 in `MEAN` and `BOUNDS`, whose centre is that point. In `MEAN_WEIGHTED` it is
  the distance from the origin to the shared point. With the corners at `(1, 2, 2)`,
  a stale normal of `+z` and `offset = 0.5`, the centre ends at `(0, 0, 1.5)`. Without
  `use_relative_offset` it ends at `(0, 0, 0.5)`.

- **Empty `faces` input.** The operator does nothing. Both output
  buffers are empty.

- **Single input face whose perimeter touches itself.** A face whose
  loop cycle visits the same vertex twice (e.g. a "figure-eight" face,
  legal in BMesh's non-manifold model). The spawned triangles
  include two triangles sharing the same `v_i = v_j` corner; the
  spoke `v_c – v_i` would then be needed at *two* corners of the fan. It is
  created once, at the lower one: the later corner finds it by looking for an
  edge between the vertex and `v_c`. The spoke's radial cycle ends up with
  four loops on it (two pairs of opposite-winding triangles), one of the
  rare cases where poke produces a non-manifold radial. This case is exotic
  and not worth special-casing in interactive code.

- **Stale face normal at call time.** The lift and the attribute
  resample both read the stored normal; see §4.1.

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

        // §6.1 — create centre vertex; resample per-vertex data with the
        // mean-value weights at its un-lifted position, in every centre mode.
        let v_c = create_vertex(mesh, base_center);
        let weights = mean_value_weights(mesh, f, base_center); // solved once
        blend_vertex_data(mesh, v_c, &corners, &weights);

        // §5.1 — the n spokes. Only spoke 0 is stored from the centre out.
        // `edge_between` is `BM_edge_exists`, with its arguments in this order.
        let mut spokes: Vec<EdgeRef> = Vec::new();
        for i in 0..n {
            spokes.push(match edge_between(mesh, corners[i], v_c) {
                Some(existing) => existing, // a vertex at two corners
                None if i == 0 => create_edge(mesh, v_c, corners[i]),
                None => create_edge(mesh, corners[i], v_c),
            });
        }

        // §5.1 — spawn n triangles.
        let mut center_loop_template: Option<LoopData> = None;
        for i in 0..n {
            let j = (i + 1) % n;
            let base = edge_between(mesh, corners[i], corners[j]).unwrap();
            let tri = create_face(mesh,
                &[corners[i], corners[j], v_c],
                &[base, spokes[j], spokes[i]]);

            copy_face_data(mesh, tri, f);                  // §6.2

            let l_per_a = loop_at_vert(tri, corners[i]);
            let l_per_b = loop_at_vert(tri, corners[j]);
            let l_apex  = loop_at_vert(tri, v_c);

            copy_loop_data(mesh, l_per_a, orig_loops[i]);  // §6.3
            copy_loop_data(mesh, l_per_b, orig_loops[j]);

            if let Some(t) = &center_loop_template {
                copy_loop_data(mesh, l_apex, t);
            } else {
                blend_loop_data(mesh, l_apex, &orig_loops, &weights); // same weights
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

    // §7 — storage order, not creation order.
    sort_by_storage(mesh, &mut out_verts);
    sort_by_storage(mesh, &mut out_faces);
    (out_verts, out_faces)
}
```

The Euler-operator inventory the algorithm conceptually uses (per
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8):

- Element creation ([`../BMESH_API.md`](../BMESH_API.md) §3) for the
  centre vertex, the n spokes, and the n triangles.
- Face kill ([`../BMESH_API.md`](../BMESH_API.md) §3) for the input face,
  after all triangles have been spawned and customdata copied.

No SEMV / JEKV / SFME / JFKE / loop-reverse / edge-separate /
vertex-separate calls are needed. The operator is built entirely out of
element creation plus one face kill per input face.

---

## 10. Complexity

Poke is linear in the input size:

- Per input face of `n` corners: O(n) work to compute the centre, O(n)
  to create the centre vertex with interpolated data (the mean-value
  weights cost O(n)), O(n) to
  create the spokes, O(n) to spawn triangles, O(n) to copy perimeter
  loop data (`2n` copies, two per triangle), O(n) for face data copies,
  O(1) per triangle for the apex loop copy (after the first), O(n) for
  multires if present, O(1) for the centre lift, O(1) for the face kill.
  Total per input face: O(n), plus the perimeter lookups.
- Each perimeter lookup (§5.1) steps through the disks of the side's two
  vertices together, so it costs at most the smaller of their two valences.
- Across all input faces: O(sum of corner counts), i.e. linear in the
  total number of input loops, plus the perimeter lookups.

No allocations beyond the output buffers and a constant per-face stack
for the corner/edge arrays. The interpolation steps' weight arrays are
O(n) per face and ideally come from a stack-allocated small-buffer (the
"small vec" idiom).

The operator's hot loops are the customdata copy at each spawned
triangle (mostly memcpy-sized copies of the loop data block) and the
multires resampling, if active. Both are local memory-bandwidth-bound;
poke does not allocate or branch significantly per loop.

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
  mean-value weights at the centre depend on the projection plane taken
  from the stored face normal; see [`../BMESH.md`](../BMESH.md) §10.1).

Isomorphism does not cover storage. An implementation that also matches BMesh there
creates its elements in the order of §5.1 and fills both output buffers in the order
of §7. To compare the two, pass `faces` in the same order to both implementations.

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
- **Irregular convex quad with per-vertex data, `MEAN` mode.** Pins
  mean-value weights rather than `1/n` without negative weights. The
  right trapezoid of §6.1 works. A square, rectangle, isosceles
  trapezoid or any triangle cannot catch the difference (§6.1).
- **Concave quad with per-vertex data, `MEAN` mode, chosen to give
  negative weights.** Pins negative weights at the centre. Check the
  weights first, since most concave quads give none (§6.1). The
  `asymmetric_concave_quad` fixture, `(0,0), (3,0), (1.2,0.7), (0.6,2.6)`,
  gives two.
- **Two non-adjacent quads, both selected.** Pins the multi-face
  case; each poke must be independent.
- **Two adjacent quads, both selected.** Pins the shared-perimeter
  case; the shared edge must end up with two loops, one from each
  poke's fan.
- **Concave n-gon face.** Pins the concave behaviour (the operator
  should produce the same self-intersecting fan as BMesh, even though
  the output is geometrically poor — equivalence is about matching
  BMesh's output, not about geometric quality).
- **Non-planar n-gon (skewed quad).** Pins the
  best-fit-normal handling and the apex-loop interpolation under a
  projection when the corners do not lie in one plane perpendicular to the stored
  normal.
- **Several faces in an order that is not storage order**, on a fresh mesh
  and on one with free slots. Pins the storage order of the new elements
  (§5.1) and the order of both output buffers (§7).
- **A side with a coincident edge that the lookup meets first.** Pins the
  edge the triangle goes on (§5.1). With three faces on that edge it also
  pins the radial order (§5.2).
- **A triangle and a quad with every corner at one point away from the origin,
  `MEAN_WEIGHTED`.** Pins the centre at a total weight of 0 (§3.2). A point at the
  origin cannot catch a fallback to the mean. Keep a stale non-zero normal to test
  the lift.
- **A face that visits a vertex twice.** Pins the single spoke at that
  vertex (§8).
