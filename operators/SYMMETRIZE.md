# Symmetrize

This document describes the **symmetrize** operation: BMesh's "make the mesh
symmetric across a plane by keeping one half and reflecting it onto the other"
tool. Symmetrize takes the whole input geometry, **cuts** it along a coordinate
plane through the origin, **keeps** the half that `direction` names and discards the
other, then **reflects** the kept half onto the discarded side and **welds** the
reflected copy to the survivor along the cut seam. The result is a mesh that is
exactly mirror-symmetric about the plane, built entirely from the half that was
kept.

Symmetrize is a near-twin of [`MIRROR.md`](MIRROR.md), and like mirror it is a
**thin composition** of operators that already have their own chapters. The two
differ in one structural step: mirror reflects the *whole* input selection and
welds the reflection back; symmetrize first removes the other half, as far as it is
more than `dist` from the plane (§3), so the output is what is left plus its
reflection. Mirror keeps every input element.

End to end, symmetrize is:

1. **Bisect** the input along the symmetry plane ([§3](#3-the-bisect-step)). `direction` names
   the half to keep, and the bisect removes the other one. It reports the geometry that is left
   and, separately, the seam: the vertices and edges that it made on the plane and, with
   `dist > 0`, the ones that were nearer to it than `dist`.
2. **Duplicate** the kept half ([`DUPLICATE.md`](DUPLICATE.md)). This gives a separate clone at
   the same position, and the `vert_map` from each source vertex to its clone.
3. **Reflect** the clone across the plane by negating the plane's axis coordinate, and then
   **reverse** each cloned face ([§4](#4-reflect-and-rewind)). The reversed clones are wound
   consistently with the kept half.
4. **Weld** ([`WELD_VERTS.md`](WELD_VERTS.md)) the clone of each seam vertex onto its original
   (§5). The other clones keep their reflected positions. The two halves then share the seam.

Almost everything about the clone and the weld is **inherited** from those
chapters and not restated here: the closure walk and verbatim customdata copy
are duplicate's ([`DUPLICATE.md`](DUPLICATE.md) §3–§4); the
substitute-rewrite-reap surgery, the collapsed-edge / degenerate-face rules,
and the customdata-on-survivor contract are weld-verts'
([`WELD_VERTS.md`](WELD_VERTS.md) §3–§6). What *this* document adds is the
symmetrize-specific frame: the **direction** enum and which side it keeps vs
discards (§2), the bisect-and-clear step that produces the kept half and the
seam (§3), the reflect-and-rewind transform (§4), and the seam-weld map built
from the **bisect's reported seam verts** rather than from a distance test
against the originals (§5) — the sharpest divergence from mirror's seam rule.

In the operator taxonomy symmetrize is a **bisect-then-mirror** operator: it is
"cut one half away, then mirror the other" where mirror is "reflect the whole
selection and weld". The reflect + seam-weld core is shared with mirror; the
half-removal and the directional choice are symmetrize's own.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `input` | mixed element set (verts ∪ edges ∪ faces) | (required) | The geometry to symmetrize. In normal use this is the *whole* mesh, since the operator's contract is "make this geometry symmetric". The set is the bisect's `geom`, so each kind has to be named itself: naming a face does not name its edges and vertices ([`BISECT_PLANE.md`](BISECT_PLANE.md) §1). An edge that is not named is not cut, and a vertex that is not named is not discarded. |
| `direction` | enum (six ±axis directions, §2) | (required) | Which **half is kept** and, equivalently, which axis the reflection negates. One of `−X, −Y, −Z, X, Y, Z` (§2). The plane is always the coordinate plane through the **origin** perpendicular to the chosen axis; `direction` selects both the axis and which side of it is the source the result is built from (the named half is kept; the opposite half is discarded and overwritten by the reflection). |
| `dist` | float | (required) | The on-plane tolerance handed to the bisect (§3): a vert whose axis coordinate is nearer to zero than `dist` is treated as lying **on** the plane — if a named edge ends at it, it is snapped exactly onto the plane and is a **seam vert**, whose clone is welded onto it. It plays the role mirror's `merge_dist` plays, but it is consumed by the **bisect's** on-plane test, not by a separate distance test at the weld (§5). With `dist = 0` no vertex of the input is in the seam, not even one exactly on the plane (§5.1). |
| `use_shapekey` | bool | `false` | Forwarded to the reflect (scale) step so shape-key positions are transformed alongside the base positions. A shape-key-model convenience with no effect on topology or on the base-mesh seam; a loopmesh consumer without a shape-key model can ignore it. |

The operator emits one output slot:

- `geom.out` — everything in the bisect's `geom.out`, and the clones that the seam weld
  (§5) left alone: every cloned vertex that was not welded, and every cloned edge and face
  with no welded vertex. The discarded half is gone. The list holds the vertices first, then
  the edges, then the faces, each kind in storage order after the weld
  ([`../BMESH.md`](../BMESH.md) §3).

The kept half and the clones are not two runs in that list. The clones take the slots that
the bisect freed, the most recently freed slot first
([`BISECT_PLANE.md`](BISECT_PLANE.md) §4.2), so they can come before, between or after the
kept elements. The order of `geom.out` therefore depends on the order in which the bisect
deletes the discarded half.

`geom.out` is not the whole mesh around a welded seam. A cloned face at the seam stays in the
mesh, but the weld rebuilds it, which takes it off the list
([`WELD_VERTS.md`](WELD_VERTS.md) §5.3.1). The same goes for the edges that replace clone
edges with one end on the seam. Their counterparts on the kept side are listed, because the
weld map has only clones as keys. To build the list, leave out each clone that is, or uses, a
key of the weld map, before the weld. Add the bisect's `geom.out`, and put each kind in
storage order. Checking afterwards which handles are still live keeps the rebuilt faces, which is
wrong.

There is no `matrix` parameter (unlike mirror): the symmetry plane is always a
coordinate plane through the origin, fixed by `direction`. There is no separate
`mirror_u` / `mirror_v` UV-flip: symmetrize copies the clone's loop customdata
verbatim (duplicate's contract) and does **not** offer a UV-mirror pass.

---

## 2. The direction enum — which half is kept

`direction` is a single enum with six values, naming a signed axis. **The
named half is the one that is kept and reflected**; the opposite half is
discarded:

| `direction` | value | axis | plane | half **kept & reflected** | half **discarded** |
|---|---|---|---|---|---|
| `−X` | 0 | X | `x = 0` | the `x < 0` (negative-X) side, reflected onto `x > 0` | the `x > 0` side |
| `−Y` | 1 | Y | `y = 0` | the `y < 0` side, reflected onto `y > 0` | the `y > 0` side |
| `−Z` | 2 | Z | `z = 0` | the `z < 0` side, reflected onto `z > 0` | the `z > 0` side |
| `X` | 3 | X | `x = 0` | the `x > 0` (positive-X) side, reflected onto `x < 0` | the `x < 0` side |
| `Y` | 4 | Y | `y = 0` | the `y > 0` side, reflected onto `y < 0` | the `y < 0` side |
| `Z` | 5 | Z | `z = 0` | the `z > 0` side, reflected onto `z < 0` | the `z < 0` side |

Two derived quantities drive the whole operator, both computable from
`direction` alone:

- **The axis** is `direction mod 3` (so `−X` and `X` share axis X, etc.).
- **The plane normal** points in the **positive** axis direction for the three
  *negative-named* directions (`−X, −Y, −Z`, values 0–2) and in the
  **negative** axis direction for the three *positive-named* directions
  (`X, Y, Z`, values 3–5). The bisect always clears the geometry more than `dist`
  beyond the plane on the **positive side of this normal** (§3). So for a *negative-named* direction
  the normal is `+axis` and the cleared (discarded) half is the **positive**
  side — leaving the **negative** half as the survivor; for a *positive-named*
  direction the normal is `−axis` and the cleared half is the **negative**
  side, leaving the **positive** half as the survivor.

The mnemonic that falls out of the table: **a positive-named direction (`X`,
`Y`, `Z`) keeps the positive half and reflects it into the negative half; a
negative-named direction (`−X`, `−Y`, `−Z`) keeps the negative half and
reflects it into the positive half.** In other words, `direction` names the
half that is *kept* — the source the symmetric result is built from — and the
reflection overwrites the opposite half with a mirror image of it.

The reflection itself always negates the **same axis** in world space: the
clone's axis coordinate is multiplied by `−1`. Combined with the kept side, this
lands the reflected copy exactly on the discarded side (a kept `+x` vert at
`x = a` reflects to `x = −a`).

---

## 3. The bisect step

Symmetrize begins by cutting the input along the symmetry plane and discarding
one half. This is BMesh's plane-bisect primitive
([`BMESH_API.md`](../BMESH_API.md) anchor: the `bisect_plane` operator), run
with the plane passing through the **origin**, the normal fixed by `direction`
(§2), the on-plane tolerance set to `dist`, and two behaviour flags asserted:

- **Clear the positive side of the normal.** The bisect removes each named vertex that is more
  than `dist` beyond the plane on that side, with its edges and faces
  ([`BISECT_PLANE.md`](BISECT_PLANE.md) §4.1). That side is the half that `direction` does not
  name: for `−X` the normal is `+X`, so the vertices with `x > dist` go and the `x < 0` half
  stays. A vertex at exactly `dist` on the cleared side is not removed.
- **Snap the near-plane vertices.** A vertex that a named edge ends at and that is nearer to the
  plane than `dist` is moved exactly onto it. Its clone is then at the same position, and the
  weld moves nothing.

The bisect cuts each named edge whose ends are on opposite sides of the plane, both at least `dist`
from it. With `dist = 0` an end on the plane counts with the kept side. It splits the faces between
the cuts, which makes new vertices and edges on the plane. A piece on the cleared side goes if one
of its corners is a named vertex more than `dist` from the plane. Two kinds of piece differ from a
clean cut at the plane:

- A piece on the cleared side whose corners off the plane are all at exactly `dist` stays, because
  the clear is strict.
- A face with more than two seam corners can keep a piece that crosses the plane
  ([`BISECT_PLANE.md`](BISECT_PLANE.md) §7). If that piece has a corner that is cleared, the whole
  piece goes, which leaves a gap in the kept half.

Symmetrize uses two things that the bisect reports:

- **The geometry that is left**: the kept half, with the new vertices, edges and faces. This is
  what §4 duplicates, and it is part of `geom.out`.
- **The seam**: the vertices and edges made on the plane. With `dist > 0` it also has each
  vertex nearer to the plane than `dist` that a named edge ends at, and the named edges between
  two of those. The seam vertices are the targets of the weld (§5). With `dist = 0` a vertex
  exactly on the plane counts as one on the negative side of the normal, which is the kept side.
  It stays but is not in the seam ([`BISECT_PLANE.md`](BISECT_PLANE.md) §3).

For example, take a strip of four quads with a column of vertices at each of x = −2, −1, 0, 1 and
2, and symmetrize it with `direction = −X` and `dist = 0.25`. The column at 0 is the only one
within `dist`:

```
   before: 10 V, five columns, each a vertical edge

         x=-2      x=-1      x=0       x=1       x=2
          |         |         |         |         |
          d ------- c ------- s0 ------ b ------- a
          |         |         |         |         |
          e ------- f ------- s1 ------ g ------- h
                              ^
                        plane x = 0
          <---- kept half --->|<-- discarded --->

   after the bisect: a, b, g and h are removed, and nothing is cut

         x=-2      x=-1      x=0
          |         |         |
          d ------- c ------- s0
          |         |         |
          e ------- f ------- s1
                              ^
                  seam: s0, s1 and the edge between them
```

Here s0 and s1 are vertices of the input. If the strip has no column at 0, the bisect makes s0
and s1 by cutting the edges c–b and f–g, and the edge between them by splitting the quad. The
result has the same form. With `dist = 0` and a column at 0 it does both: it keeps the column,
cuts the two edges to x = 1 at x = 0, and makes a second pair of vertices at the same positions.
Only the second pair is in the seam, and a quad of no area joins the two pairs
([`BISECT_PLANE.md`](BISECT_PLANE.md) §2.1).

`dist` is not used again after the bisect.

---

## 4. Reflect and rewind

The surviving half (§3) is duplicated ([`DUPLICATE.md`](DUPLICATE.md)) into a
coincident, disjoint clone with a source→clone `vert_map`, exactly as mirror
does. The clone is then transformed by **negating the axis coordinate** in world
space:

```rust
// Conceptual. The reflection negates exactly one axis; the plane is the
// coordinate plane through the origin, so no matrix frame is involved.
fn reflect_clone(clone_verts: &[VertRef], axis: Axis) {
    let mut scale = Vec3::ONE;
    scale[axis] = -1.0; // the reflection: flip the chosen axis about the origin
    for v in clone_verts {
        let mut p = position_of(v);
        p[axis] *= -1.0;
        set_position(v, p);
    }
}
```

The reflection moves the vertices and leaves the order of each face's corners as it is. A face's
normal follows from both, so after this step the normal of a clone is the opposite of its
source's normal reflected. Mirror stops here ([`MIRROR.md`](MIRROR.md) §3).

Symmetrize then reverses each cloned face ([`REVERSE_FACES.md`](REVERSE_FACES.md)). Its corners
run the other way round, and its normal becomes the reflection of its source's. Two faces that
meet at the seam then go along their shared edge in opposite directions, as neighbours do in a
consistently wound mesh. If the kept half is a part of a closed surface with its normals outward,
the normals of the reflected half are outward too. Higher-order per-corner data, such as
multi-resolution layers, is not changed by this reverse.

For example, take the quad `[c, f, s1, s0]` of §3 and write a clone with a prime. The reflection
leaves `[c', f', s1', s0']`. Reversed and welded, its corners are s0, s1, f' and c' in that order
around the face. The source goes from s1 to s0, and the clone from s0 to s1. Both have the normal
`+z` or both have `−z`.

A vertex exactly on the plane has its clone at the same position. Whether the clone is welded
depends on the seam (§5), not on the position.

An outermost run refreshes every normal of the mesh on its return
([`../BMESH.md`](../BMESH.md) §11.3), also when `input` is empty.

### 4.1 Comparing the winding

The winding of the clones is part of the result ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md),
on face winding). Compare each face's corners as an oriented cycle, and the normals with their
sign. If the reverse is left out or done twice, every clone has the opposite cycle and normal. A
comparison of the set of corners, or of normals up to sign, does not show that on a single face.

> **Note — faces of no area have a zero normal.** When the source has a column exactly on the plane
> and goes on to the discarded side, `dist = 0` leaves faces of no area at the seam (§3). Such a
> face has no well-defined geometric normal: per [`BMESH.md`](../BMESH.md) §11.1.4 the
> normal-computation routine stores the **all-zero vector `(0, 0, 0)`** for any face whose
> unnormalised normal falls below the squared-length threshold `1.0e-35`. It does **not** assign a
> fixed axis. An implementation that instead normalises the zero vector directly yields `NaN` and
> diverges from BMesh on exactly these faces, even though the topology matches.

---

## 5. The seam-weld map — which clones weld

After the clone is reflected and rewound, symmetrize welds each clone of a
**seam vert** back onto its original. The crucial difference from mirror: the
seam verts are **the verts in the seam that the bisect reports** (§3) —
*not* the result of re-testing every original's distance to the plane.

```rust
// Conceptual. Iterate the SEAM VERTS the bisect reported, and weld each
// one's clone onto it. No distance test here — the
// bisect's `dist`-driven on-plane classification already decided membership.
fn build_seam_weld_map(seam_verts: &[VertRef],
                       vert_map: &Map<VertRef, VertRef>) -> WeldMap {
    let mut weld = WeldMap::new();
    for v in seam_verts {
        // The reflected copy of the seam vert.
        let Some(clone) = vert_map.get(v) else { continue }; // not duplicated
        weld.insert(clone, v);   // weld CLONE onto ORIGINAL (survivor)
    }
    weld
}
```

The rules:

- **The seam is the one that the bisect reports.** Mirror measures the distance of each named
  original to the plane ([`MIRROR.md`](MIRROR.md) §4). Symmetrize measures nothing after the
  bisect. A distance test here gives another result for a vertex on the plane with `dist = 0`,
  and for a loose vertex on the plane with any `dist`: neither is in the seam (§7).

- **A seam vertex that was not duplicated has no clone and is skipped.** This happens
  when `input` does not name the vertex and no edge or face in the bisect's `geom.out`
  uses it, for example because its only named edge went with the clear
  ([`BISECT_PLANE.md`](BISECT_PLANE.md) §1).

- **The clone is welded onto the original.** The key of the map is the clone and the value is the
  original, which keeps its position and customdata (weld-verts §3, §5.4).

- **A clone of a vertex outside the seam has no entry.** It keeps its reflected position.

Weld-verts gets the map unchanged. No value of the map is also a key. A cloned edge with both ends
in the seam gets the ends of the original edge, so weld-verts removes the clone and keeps the
original ([`WELD_VERTS.md`](WELD_VERTS.md) §5.1). A cloned face with all its corners in the seam
gets the corners of its original, and weld-verts keeps only the original (§5.3 there).

Header flags come out as they do for mirror ([`MIRROR.md`](MIRROR.md) §4): the reflected
half has the kept half's flags except selection, and an original whose clone is welded onto
it keeps its own. An outermost run then does the selection flush
([`../BMESH.md`](../BMESH.md) §6).

### 5.1 `dist = 0` and a closed seam

With `dist = 0` the seam has only the vertices that the cuts make. A face with corners on both
sides of the plane is cut there, so the two halves are joined along the cuts. Mirror has no such
step: with `merge_dist = 0` it joins the halves only at vertices that are already on the plane
([`MIRROR.md`](MIRROR.md) §4.1).

With `dist = 0` the clone of an input vertex exactly on the plane is not welded (§3). What happens
around the vertex depends on its neighbours:

- **All on the kept side:** nothing is cut there, and the halves touch without being joined.
- **Some on the discarded side:** each edge to one of those is cut at the vertex's position. The cut
  vertex is in the seam, so the halves are joined there, and an edge of no length joins it to the
  original vertex. A face that is split there leaves a piece of no area if all its corners on the
  kept side are on the plane, as with a whole column. Otherwise the piece has an area: the triangle
  (0, 0), (−1, 1), (1, 1) under `−X` leaves (0, 0), its cut vertex at the same position, the cut
  vertex at (0, 1) and (−1, 1).

Use a small `dist` above 0 for a mesh with vertices on the plane.

---

## 6. Algorithm, end to end

```rust
fn symmetrize(mesh: &mut Mesh, params: SymmetrizeParams) -> Vec<ElemRef> {
    // Derive axis and plane normal from the direction enum (§2).
    let axis = params.direction.axis();                  // direction mod 3
    let mut plane_no = Vec3::ZERO;
    plane_no[axis] = if params.direction.is_negative_named() { 1.0 } else { -1.0 };

    // 1. Bisect along the origin plane, clear the positive side of the normal and
    //    snap the vertices nearer than `dist` onto the plane (§3). Reports the
    //    kept half and the seam.
    let bisect = bisect_plane(mesh, BisectParams {
        geom: &params.input,
        plane_co: Vec3::ZERO,
        plane_no,
        dist: params.dist,
        clear_outer: true,        // remove the positive-normal side
        use_snap_center: true,    // snap near-plane verts exactly onto the plane
    });

    // 2. Duplicate the surviving half (DUPLICATE.md §3): a coincident clone +
    //    source→clone vert_map.
    let dup = duplicate(mesh, &bisect.geom_out);

    // 3. Reflect the clone (negate the axis coordinate), then reverse the cloned
    //    faces, so that they are wound consistently with the kept half (§4).
    reflect_clone(&dup.geom_out_verts, axis);
    reverse_faces(&dup.geom_out_faces);

    // 4. Build the seam weld map from the bisect's reported SEAM VERTS — weld
    //    each seam vert's clone onto the seam vert itself (§5). No distance
    //    re-test: `dist` was already consumed by the bisect.
    let weld_map = build_seam_weld_map(&bisect.seam_verts, &dup.vert_map);

    // 5. Weld the seam (WELD_VERTS.md §3–§6): the clones of seam vertices go, the
    //    original seam edges replace their clones, and clone faces at the seam
    //    are rebuilt on the originals.
    //    geom.out is chosen first: the bisect's, and only the clones that
    //    the weld does not touch (§1).
    let clones_out = without_elements_on(&dup.geom_out, weld_map.keys());
    weld_verts(mesh, WeldVertsParams { targetmap: weld_map, use_centroid: false });

    // 6. The body computes no normal; an outermost run's return refreshes them
    //    all (§4).
    in_storage_order(bisect.geom_out + clones_out)
}
```

The Euler/primitive inventory is entirely borrowed:

- **Bisect-plane** — the half-cut + clear + on-plane snap + seam report (§3).
- **Duplicate** ([`DUPLICATE.md`](DUPLICATE.md)) — the clone + `vert_map`.
- **A per-vertex affine transform** — the reflection (no topology change).
- **A face-reverse pass** — reverses the corner order of the cloned faces.
- **Weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) — the seam merge.

Symmetrize introduces **no Euler operator of its own**. Its entire contribution
is the direction→axis/normal decoding, the bisect-and-clear that produces the
kept half and the seam, the reflect-and-rewind, and the weld map, which it builds from
the seam that the bisect reports. A loopmesh
implementation reduces to composing the existing `bisect_plane`, `duplicate`,
a face-reverse, and `weld_verts`, plus the reflect pass.

---

## 7. Edge cases

`input` names the whole mesh here, except where an item says otherwise. `dist = 0` and `dist > 0`
are given separately where they differ. `op_symmetrize.rs` and `op_symmetrize_edge_cases.rs` in
`bmesh-compat-tests` run these cases.

- **Mesh on the kept side, every vertex farther than `dist` from the plane.** Nothing is cut or
  cleared and the seam is empty. Nothing is welded. The result is the mesh and a separate
  reflected copy.

- **Mesh on the kept side, with vertices on the plane.** The other vertices are farther than
  `dist` from it.
  - **`dist = 0`:** the vertices on the plane count as on the kept side (§3). Nothing is cut, the
    seam is empty and nothing is welded. The result is two separate halves that touch, with each
    vertex on the plane there twice. For example, the strip with columns at x = 0, 1 and 2, under
    `direction = X`, goes from 6 V / 7 E / 2 F to 12 V / 14 E / 4 F. Mirror welds this column at
    `merge_dist = 0` and gives 10 V / 13 E / 4 F.
  - **`dist > 0`:** the vertices on the plane that a named edge ends at are in the seam, and their
    clones are welded onto them. The strip becomes 10 V / 13 E / 4 F.

- **Mesh on the discarded side, every vertex farther than `dist` from the plane.** The mesh is
  empty afterwards, and so is `geom.out`. This holds for loose vertices and wire edges too.

- **Face with corners farther than `dist` from the plane on both sides.** The bisect splits it,
  and the part on the discarded side goes. The vertices made by the cut are in the seam, so the
  kept part and its clone share the cut. §3 gives the exception for faces with more than two seam
  corners.

- **Vertex exactly on the plane.** With `dist > 0`, if a named edge ends at it, the halves share it.
  §5.1 has the result with `dist = 0`.

- **Edge in the plane.** With `dist > 0` it is in the seam, and the halves share it. The clone is
  removed (§5). With `dist = 0` the edge and its clone both stay, at the same position, on vertices
  of their own.

- **Face in the plane.** The bisect keeps it at any `dist`.
  - **`dist > 0`:** all its corners are in the seam. Its clone has the same corners as the face, so
    weld-verts drops the clone ([`WELD_VERTS.md`](WELD_VERTS.md) §5.3), and the face is there once.
    Alone, a quad stays as it is, 4 V / 4 E / 1 F. As one face of a closed box on the kept side,
    with the opposite face farther than `dist` from the plane, it becomes an inner wall between the
    two halves: 8 V / 12 E / 6 F becomes 12 V / 20 E / 11 F.
  - **`dist = 0`:** its corners are not in the seam, so the clone stays at the same position, wound
    the other way. Alone, the quad becomes 8 V / 8 E / 2 F. The box becomes two boxes that touch,
    16 V / 24 E / 12 F.

- **`dist` past the extent.** When every vertex is nearer to the plane than `dist`, nothing is
  cleared or cut, on either side. Each vertex that a named edge ends at is snapped onto the plane
  and is in the seam, so its clone is welded away. If that is every vertex, the result is the whole
  input flattened onto the plane, with the vertices, edges and faces it had. `geom.out` is then the
  whole mesh.

- **Empty `input`.** Nothing changes but the stored normals, which an outermost run refreshes for
  the whole mesh ([`../BMESH.md`](../BMESH.md) §11.3). `geom.out` is empty.

- **Wire edge.** Each end is on the plane or farther than `dist` from it. A wire across the plane is
  cut, and the half on the kept side and its clone share the cut vertex. One on the kept side gets a
  reflected copy, and one on the discarded side goes. With one or both ends on the plane:

  | Wire | `dist = 0` | `dist > 0` |
  |---|---|---|
  | both ends on the plane | the edge and its clone, at the same position | the edge, once |
  | from the plane to the kept side | the edge and its clone, which do not share the end on the plane | the edge and its clone, which share it |
  | from the plane to the discarded side | the end on the plane, joined by an edge of no length to the vertex that the cut makes, and a clone of that edge at the same cut vertex | the end on the plane, as a loose vertex, once |

  In the last case with `dist > 0`, the clear takes the edge after the bisect has put its end in the
  seam. So the clone of that end is welded, unlike that of a vertex that was loose in the input.

- **Loose vertex.** The bisect does not classify a vertex without a named edge, so it is never in
  the seam and never snapped ([`BISECT_PLANE.md`](BISECT_PLANE.md) §3). One on the kept side, or
  within `dist` of the plane, stays and gets a clone at the mirrored position. On the plane that is
  the same position, and the mesh then has two vertices there, whatever `dist` is. One farther than
  `dist` on the discarded side goes. `symmetrize_does_not_weld_a_loose_vertex` in `op_symmetrize.rs`
  runs the one near the plane.

---

## 8. Equivalence and testing

Two symmetrize implementations are compatible if, for every `(input, direction, dist)` and input
mesh, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — the discarded half gone as far as it is more
than `dist` from the plane, the kept half retained, the reflected clone added at the mirrored
positions, the seam verts that the bisect reports welded onto their survivors — and `geom.out`
lists the same elements in the same order (§1). The observable contract:

- **Topology** — the kept half with what the cuts made, and one clone of each of its vertices,
  edges and faces, except that seam vertices have no clone, and an edge or a face with all its
  corners in the seam is there once.
- **Positions** — each clone at the reflection of its source, and each seam vertex exactly on the
  plane. Positions are equal within the epsilon of the canonical form.
- **Symmetry** — for each vertex at axis coordinate `a` there is one at `−a`, and for each face its
  mirror image.
- **Winding and normals** — each clone is wound so that its normal is the reflection of its
  source's (§4).

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **The six directions.** `symmetrize_in_six_directions` runs a sheet of nine quads without a
  symmetry of its own, cut into unequal parts by each of the three planes, at `dist = 0` and at a
  `dist` that catches vertices near each plane. The six results are six different meshes at each
  `dist`. Each is its own mirror image, face by face, with the reflected normals.

- **Strip across the plane, `direction = −X`.** `straddling_strip_x` has columns at x = −2, −1, 0, 1
  and 2. With `dist = 0` the bisect keeps the column at 0 and cuts at it, so the result has two
  faces of no area, 14 V / 19 E / 6 F. Arm: `symmetrize_direction_neg_x_keeps_negative_half`.

- **Direction contrast.** `symmetrize_direction_x_keeps_positive_half` runs the same strip with
  `direction = X`. The strip is symmetric, so this gives the same result as `−X`. The contrast
  needs a separate strip that is not: its columns are at −2, −1, 0, 1 and 3. Keeping the positive
  half gives a strip from −3 to 3, and keeping the negative half one from −2 to 2.

- **`dist` contrast.** `straddling_strip_x_near_plane` has a column of the kept side at x = 0.08,
  under `direction = X`. With `dist = 0.2` that column is snapped onto the plane and its clone is
  welded. With `dist = 0` it stays where it is, and its clone is at x = −0.08. Arms:
  `symmetrize_dist_fires_snaps_near_plane_vert` and
  `symmetrize_dist_zero_keeps_near_plane_vert_distinct`.

- **Winding.** `symmetrize_winding_pinned_by_normals_on_welded_strip` and
  `symmetrize_winding_sensitive_absolute_on_welded_strip` compare oriented faces and signed normals.
  They fail if the reverse of §4 is left out.

- **Column on the plane.** `symmetrize_a_strip_with_a_column_on_the_plane` runs the strips of §3
  and §7 at `dist = 0` and 0.25. An implementation that welds by distance gives 10 V for the strip
  of §7 at `dist = 0`, and fails.

- **The other cases of §7.** `op_symmetrize_edge_cases.rs` has an arm for each of: a mesh on the
  discarded side, a face in the plane, a `dist` past the extent, an empty `input`, and loose and
  wire input.

### 8.1 Canonical-form coverage note

The canonical form compares each face as an oriented cycle of corners, so it shows a wrong winding
by itself. `CanonicalMesh::from_*_with_normals` adds the face normals, with their sign. Both use
`WindingMode::Sensitive` by default. Only `WindingMode::UpToReflection` ignores the direction of the
cycle and the sign of the normal, and it cannot show a missing reverse on a single face.

Symmetrize copies UVs unchanged, so it has no UV mirroring to cover.

---

## 9. Relationship to neighbouring operators

- **mirror** ([`MIRROR.md`](MIRROR.md)) is symmetrize's near-twin and the
  simpler building block. Both share the reflect + seam-weld core. The
  differences: mirror reflects the *whole* selection and is purely additive
  (every input survives), while symmetrize **bisects first** and removes
  the other half, as far as it is more than `dist` from the plane; mirror's seam is decided by a
  **distance test** against `merge_dist` (§4 there) while
  symmetrize's seam is the one that the bisect reports, which depends on `dist`
  (§5 here); mirror takes a `matrix` for arbitrary planes while symmetrize is
  fixed to the origin coordinate planes; mirror offers a **UV-mirror** flip
  while symmetrize copies UVs verbatim; and mirror leaves the corner order of its
  clones as it is, while symmetrize reverses them, so that the two halves are wound
  consistently (§4).

- **bisect-plane** is symmetrize's cutting half: the half-clear, the on-plane
  snap, and the seam report (§3) are all the bisect's. Symmetrize differs from a
  bare bisect by what it does *after* the cut — duplicate, reflect, weld.

- **duplicate** ([`DUPLICATE.md`](DUPLICATE.md)) is symmetrize's clone half: the
  closure walk, the verbatim customdata copy, and the `vert_map` the seam weld
  consumes are all duplicate's.

- **weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) is symmetrize's merge half:
  the merge of the seam vertices, the edge and duplicate-face rules, and the
  survivor-customdata contract are all weld-verts'. Symmetrize's contribution is
  only the *map* that it hands weld-verts, built from the seam that the bisect reports (§5).

- **spin** chains duplicate around an axis with a determinant-+1 rotation, which turns the normals
  with the faces, so it needs no reverse; symmetrize is the single-reflection sibling that
  additionally cuts one half away. Both lean on duplicate's clone + map.
