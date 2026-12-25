# Create Icosphere

This document describes the **create-icosphere** operation: BMesh's primitive
constructor that builds a **geodesic sphere** by recursively subdividing a
regular **icosahedron**. Unlike the longitude/latitude sphere of
[`CREATE_UVSPHERE.md`](CREATE_UVSPHERE.md) — which stacks constant-latitude rings
and pinches to a pole at each end — the icosphere has **no poles and no seam
ring**: it is an all-triangle mesh in which every vertex is the apex of either
five or six triangles, giving a far more uniform vertex distribution over the
sphere. It is the *geodesic* member of the round-primitive family whose
latitude/longitude member is [`CREATE_UVSPHERE.md`](CREATE_UVSPHERE.md), whose
single-ring member is [`CREATE_CIRCLE.md`](CREATE_CIRCLE.md), and whose two-ring
member is [`CREATE_CONE.md`](CREATE_CONE.md).

Create-icosphere is **purely constructive**. It reads no existing geometry, has
no preconditions on the mesh it is invoked on, performs no walk on prior
elements, and never fails on valid input. As with the other primitive
constructors it **appends** the new geometry to whatever the mesh already holds
(it does not clear the mesh first), and never merges into existing vertices — the
same no-de-duplication discipline as [`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) intro
and [`CREATE_VERT.md`](CREATE_VERT.md) §4.

Its construction has two stages: lay down a fixed **base icosahedron** (12
vertices, 20 triangles), then — when more than one subdivision level is requested
— hand the base mesh's edges to the **edge-subdivision** operator
([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md)) in its *spherical* mode, which splits
every edge into equal segments, fills each base triangle with a triangular grid
of smaller triangles, and projects all the newly minted vertices out onto the
sphere of the requested radius. The per-vertex `matrix` transform is applied last
(§2.4), and an optional fixed UV net is painted (§4). This document focuses on the
base layout (§2), the subdivision scheme and how it shares split-edge vertices
(§3), the count deltas (§6), and the UV caveat that the unwrap is **build-order
keyed, not position keyed** (§4).

---

## 1. Parameters

| Parameter | Type | Meaning |
|---|---|---|
| `subdivisions` | int | The **recursion depth**. `1` (and any value `≤ 1`) leaves the **bare icosahedron** — no edge subdivision is performed at all. Each increment past `1` halves the edge length: at level `n` every base edge is split into `2^(n−1)` equal segments (the *frequency* `k = 2^(n−1)`), so each base triangle is replaced by `k²` triangles. There is **no explicit clamp and no error** on out-of-range input: a `subdivisions` of `0`, a negative value, and `1` all reach the same `subdivisions ≤ 1` branch and produce the bare icosahedron (§7). The editor layer caps the property at `1..10`, but the kernel slot does not — a large value simply subdivides further (and, at extreme values, exhausts memory). |
| `radius` | float | The **sphere radius** — every base vertex lands at distance `radius` from the local origin, and every subdivision vertex is projected out to the same distance `radius` (the spherical-subdivision smoothing target, §3). A `radius` of `0` collapses the whole sphere to the origin (§7), the same way create-uvsphere's `radius = 0` collapses its lattice. (Blender's *editor* historically labels this property "Radius"/"Size"; the kernel slot is `radius` and places vertices at distance `radius`.) |
| `matrix` | 4×4 matrix | An affine transform applied to **every** generated vertex in a single final pass, *after* the base mesh is built and subdivided (§2.4). The identity matrix leaves the sphere centred on the origin. Any affine map (including non-uniform scale, shear, and mirror) is honoured exactly; the final extent is the product of `radius` and `matrix`. The transform runs *after* subdivision precisely because the spherical projection (§3) must operate on the un-transformed sphere — applying `matrix` first would project onto the wrong surface. |
| `calc_uvs` | bool | When set **and** the mesh carries an active per-loop 2-component float (UV) customdata layer, paint a default UV net onto the base faces (§4). When unset, or when no such layer exists, no UVs are written (the flag never creates a layer). **Note the UV layout is a fixed per-loop table assigned in face-build order, not a geometric function of position** (§4) — a critical difference from create-uvsphere's position-keyed equirectangular unwrap. |

The operator emits one output slot:

| Output slot | Type | Meaning |
|---|---|---|
| `verts.out` | a vertex element buffer | **Every** vertex the operator created — the 12 base vertices plus all subdivision vertices (§6). The created edges and faces are not surfaced; a caller iterates the verts' incidence for them. As with the other constructors the **slot order is not a clean semantic contract** — pin the survivor *set* (count, positions), not the slot order (§8.2). |

Like the other primitive constructors, create-icosphere carries the framework's
"calculate normals" and "flush selection" run flags; neither is part of the
topological contract (the same boundary distinction drawn for create-circle,
[`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) §1).

---

## 2. The base icosahedron

### 2.1 Vertex layout

A regular icosahedron has 12 vertices arranged as two **antiprism pentagons**
capped by two **apex** vertices on the axis:

```
                    ●  top apex            (0, 0, +radius)
              ╱  ╱  │  ╲  ╲
            ●───●───●───●───●     upper pentagon  (z = +radius / √5, 5 verts)
             ╲ ╱ ╲ ╱ ╲ ╱ ╲ ╱ ╲
              ●───●───●───●───●   lower pentagon  (z = −radius / √5, 5 verts)
                ╲  ╲  │  ╱  ╱
                      ●  bottom apex          (0, 0, −radius)
```

The lower pentagon is drawn offset by half a cell: every upper-pentagon vertex
sits above the gap between two lower-pentagon vertices, so the band between the
two rings is a pure up/down zig-zag of triangles (the diagonal `╲ ╱` edges) with
**no** vertical inter-ring edges — the antiprism stagger, not a prism.

All 12 vertices lie on the sphere of radius `radius`. The two apex vertices sit on
the axis at `(0, 0, ±radius)`. The ten ring vertices sit on two horizontal
pentagons:

- the **upper** pentagon at height `z = +radius / √5` (≈ `+0.4472 · radius`),
- the **lower** pentagon at height `z = −radius / √5` (≈ `−0.4472 · radius`),

each a regular pentagon of circumradius `radius · 2/√5` (≈ `0.8944 · radius`), and
the two pentagons are **rotated 36° (π/5) relative to each other** so that each
lower-pentagon vertex sits below the gap between two upper-pentagon vertices —
the antiprism stagger that lets the equatorial band be triangulated. The exact
angular phase of the pentagons (which vertex sits on which meridian) is a fixed
convention baked into the base table; an implementation must reproduce the same
phase to land vertex-for-vertex on BMesh, but any consistent regular-icosahedron
placement is geometrically equivalent up to a rotation that `matrix` could absorb.

> **The base table is at a fixed reference scale, then rescaled to `radius`.**
> BMesh stores the 12 base positions at a fixed reference magnitude and multiplies
> each by `radius / R_ref` (with `R_ref` the table's magnitude) so the result lands
> at distance `radius`. The net effect is simply "the unit icosahedron, scaled by
> `radius`"; an implementation may store unit-magnitude base coordinates and
> multiply by `radius` directly. Reproduce the same per-component values (up to the
> position-comparison tolerance) to land on BMesh's exact base vertices.

### 2.2 Face layout

The 20 triangular faces partition into three bands:

- **5 top-cap triangles** — the top apex fanned to consecutive upper-pentagon
  vertices.
- **10 equatorial triangles** — the staggered band between the two pentagons, an
  up/down zig-zag of triangles (each upper-pentagon edge caps down to a
  lower-pentagon vertex and vice-versa).
- **5 bottom-cap triangles** — the bottom apex fanned to consecutive
  lower-pentagon vertices.

Every face is wound so its normal points **outward** (away from the origin). The
specific vertex ordering within each triangle, and the order in which the 20
triangles are created, are a fixed convention from the base table; the
**winding-as-outward-facing** is the observable invariant (§8), while the exact
build order matters only for the UV net (§4) and the unpinned `verts.out` order
(§8.2). Every vertex is incident to exactly **five** faces in the base
icosahedron (the two apexes and all ten ring vertices alike), which is what makes
it *regular*.

### 2.3 Edges

The base icosahedron has 30 edges (`V − E + F = 12 − 30 + 20 = 2`, the closed-shell
Euler characteristic). Each is created implicitly by the face-create primitive
([`BMESH_API.md`](../BMESH_API.md) §3) as the 20 triangles are built, with shared
edges reused rather than duplicated, so the result is a single watertight shell,
not 20 loose triangles. The operator **marks all 30 of these base edges** for the
subdivision stage (§3) — that mark is how the subdivision step knows to cut every
edge of the base shell and no other geometry the mesh may already hold.

### 2.4 Transform

After the base mesh is built and (when requested) subdivided, the 4×4 `matrix` is
applied to **every** generated vertex as a point (implied homogeneous `w = 1`,
translation column active). With the identity matrix the sphere is centred on the
origin. The transform is the **last** step — crucially *after* the spherical
subdivision (§3), because that subdivision projects new vertices onto the
canonical (un-transformed) sphere of radius `radius`; transforming first would
project onto the wrong surface. This ordering is the same "transform last"
discipline create-uvsphere uses (CREATE_UVSPHERE.md §2.3), and the observable
result is identical: every vertex at its transformed local position.

---

## 3. Subdivision to a geodesic sphere

When `subdivisions > 1`, the base shell is refined by handing its 30 marked edges
(§2.3) to the **edge-subdivision** operator
([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md)) configured for a **triangular grid
fill** with **spherical projection**:

- **Cuts per edge.** Each base edge receives `cuts = 2^(subdivisions−1) − 1`
  interior cut points, splitting it into `k = 2^(subdivisions−1)` equal segments.
  So `subdivisions = 2` → `1` cut (each edge halved), `subdivisions = 3` → `3`
  cuts (each edge quartered), and in general the **frequency** `k` doubles per
  level. This is the "recursive subdivision" framing: level `n` is level `n−1`'s
  mesh with every edge halved again, and halving an edge `n−1` times from the base
  is the same as cutting it into `2^(n−1)` segments in one pass — which is what the
  single subdivide call does.

- **Triangular grid fill.** With all three edges of a base triangle cut into `k`
  segments, the triangle's interior is filled with a regular triangular grid of
  `k²` small triangles (`k` rows; row `i` from the apex has `2i − 1` triangles).
  The grid's boundary vertices are **exactly the cut points on the shared base
  edges**, so two base triangles meeting along a base edge **share** that edge's
  cut vertices — the subdivision mints each split-edge vertex **once** and both
  incident triangles' grids reference it. This shared-edge deduplication is what
  keeps the refined sphere a single watertight manifold rather than `20·k²` loose
  triangles, and it is handled entirely by the subdivision operator's own
  edge/grid bookkeeping (no separate vertex-merge pass is needed — contrast
  create-uvsphere's sweep-and-merge, CREATE_UVSPHERE.md §3).

- **Spherical projection.** Every newly created vertex (edge cut points and
  interior grid points alike) is **pushed out onto the sphere of radius `radius`**
  — its direction from the origin is kept and its distance is set to `radius`. The
  original 12 base vertices already lie at radius `radius` and are projected onto
  it again, so after projection **all** vertices of the refined mesh lie exactly
  on that sphere (verified empirically: at `subdivisions = 3`, every vertex's
  distance from the origin equals `radius` to within float tolerance). The
  projection is what turns the
  flat triangular grids into the curved geodesic dome; without it the result would
  be a faceted "subdivided icosahedron" with flat faces rather than a sphere.

```
   one base triangle, k = 2 (subdivisions = 2)        after spherical projection
            A                                                   A
           ╱ ╲                 split-edge midpoints              · ╲
          ●───●   ← these three midpoints are                   ╱   ●  (bulged
         ╱ ╲ ╱ ╲    SHARED with the three neighbouring         ●     ╲   outward
        B───●───C   base triangles' grids                     B───●───C  onto sphere)
        k² = 4 small triangles per base triangle
```

The result is a **geodesic icosphere**: an all-triangle closed shell where every
vertex is six-valent except the 12 original vertices, which stay five-valent —
the hallmark of a geodesic sphere.
There are no poles, no seam ring, and no quad bands — every face is a triangle at
every subdivision level.

---

## 4. UV population (`calc_uvs`) — a fixed net, NOT a position formula

> **This is the create-cube / create-uvsphere lesson restated, and it lands on the
> *opposite* side from create-uvsphere.** Create-uvsphere's unwrap is a
> **position-keyed geometric formula** (longitude/latitude from the local
> position, CREATE_UVSPHERE.md §4), so a position-keyed reimplementation reproduces
> it. Create-icosphere's base UVs are **not** a function of position: they come
> from a **fixed per-loop lookup table** assigned to the 60 base-face loops in
> **face-build order** (loop index 0…59 → table entry 0…59), then interpolated
> across the subdivision. The layout is a flat *net* of the icosahedron — the 20
> triangles unfolded into a strip — in which a single 3D vertex appears at
> **several different UV coordinates** depending on which face's loop is being
> painted. (Concretely: the same apex vertex is assigned one `u` in its first cap
> triangle and a different `u` in its next, because the net duplicates seam
> vertices.) There is therefore **no `u = f(position)` formula** to reproduce.

The consequences for parity:

- **Topology, positions, winding, and counts are fully reproducible** from §2/§3
  and are the load-bearing contract (§8). These do not depend on the UV net at
  all.

- **The UV net is build-order/loop-index keyed.** Reproducing BMesh's exact UVs
  requires replicating (a) the exact 60-entry base-loop table, (b) the exact
  order in which the 20 base faces and their loops are created, and (c) the
  subdivision operator's interpolation of those loop UVs across each grid. A
  reimplementation that builds the same *topology* by a different face/loop order
  will **not** reproduce the UVs even though the mesh is isomorphic.

- **Therefore the UV axis is a documented don't-care for parity**, exactly the
  stance create-cube takes for its build-order-keyed UVs. A parity comparison
  should require only that `calc_uvs` does not crash and (optionally) that it
  writes *some* non-default values when a layer is present; it should **not**
  assert UV equality against BMesh unless the reimplementation deliberately
  mirrors BMesh's base table and build order. The headline geometric contract is
  pinned without touching UVs (§8.1).

When no active UV layer is present, `calc_uvs` is silently a no-op (the flag never
creates a layer), the same as the other constructors.

---

## 5. Algorithm, end to end

```rust
fn create_icosphere(mesh: &mut Mesh, p: CreateIcosphereParams) -> Vec<Vertex> {
    let r = p.radius;

    // Stage 1: the fixed base icosahedron (§2). UNIT_ICOVERT holds the 12
    // unit-magnitude base positions; UNIT_ICOFACE holds the 20 triangles as
    // vertex-index triples, wound outward.
    let base: Vec<Vertex> = UNIT_ICOVERT
        .iter()
        .map(|dir| mesh.vertex_create(vec3(r * dir.x, r * dir.y, r * dir.z)))
        .collect();

    let mut base_edges = EdgeSet::new();
    for &[a, b, c] in &UNIT_ICOFACE {
        let f = mesh.face_create_verts(&[base[a], base[b], base[c]], true);
        if p.calc_uvs { paint_base_face_uvs_from_table(mesh, f); }  // §4 — build-order table
        base_edges.extend(mesh.edges_of_face(f));                   // mark for stage 2
    }

    // Stage 2: spherical edge subdivision (§3), only past level 1.
    if p.subdivisions > 1 {
        let cuts = (1 << (p.subdivisions - 1)) - 1;  // 2^(n-1) - 1
        mesh.subdivide_edges(&base_edges, SubdivideParams {
            cuts,
            use_grid_fill: true,   // triangular grid per base face
            use_sphere: true,      // project new verts onto the radius-r sphere
            sphere_radius: r,
            ..Default::default()
        });
        // subdivide shares each split-edge vertex between the two incident grids,
        // so no merge pass is needed; the result is a watertight manifold (§3).
    }

    // Stage 3: transform every generated vertex, LAST (§2.4) — after projection.
    for vert in mesh.newly_created_verts() {
        mesh.set_position(vert, p.matrix.transform_point(mesh.position(vert)));
    }

    surviving_marked_verts(mesh)   // verts.out — set pinned, order a don't-care (§8.2)
}
```

The two Euler-level surgeries beyond bare creation are the **face-create**
primitive (for the 20 base triangles) and the **edge-subdivision** operator (the
geodesic refinement). Everything else is element-create and a final position
rewrite.

---

## 6. Element-count delta

Let `k = 2^(subdivisions − 1)` be the subdivision **frequency** (`k = 1` for
`subdivisions ≤ 1`, `2` for level `2`, `4` for level `3`, `8` for level `4`, …).
The icosphere is a closed all-triangle manifold:

| Element | Count | Breakdown |
|---|---|---|
| ΔV | `10·k² + 2` | 12 base verts + the subdivision verts; equivalently `2 + ΔE − ΔF` by Euler |
| ΔE | `30·k²` | each of the 30 base edges → `k` segments (`30k`), plus the interior grid edges |
| ΔF | `20·k²` | each of the 20 base triangles → `k²` small triangles |
| ΔLoops | `60·k²` (= 3·ΔF = 2·ΔE) | every face is a triangle |
| χ = V − E + F | `2` | closed sphere-topology shell |

Every face is a **triangle** at every level. The deltas are **additive** over the
prior mesh: create-icosphere never removes or modifies a pre-existing element.

Verified against the oracle:

| `subdivisions` | `k` | ΔV | ΔE | ΔF |
|---|---|---|---|---|
| `0`, negative, `1` | `1` | `12` | `30` | `20` |
| `2` | `2` | `42` | `120` | `80` |
| `3` | `4` | `162` | `480` | `320` |
| `4` | `8` | `642` | `1920` | `1280` |

(The `subdivisions ≤ 1` rows all collapse to the bare icosahedron — §7.)

---

## 7. Edge cases

- **`subdivisions ≤ 1` — the bare icosahedron, no subdivision.** Levels `1`, `0`,
  and any negative value all reach the same `subdivisions ≤ 1` branch: the
  subdivision step is **skipped entirely** and the result is the 12-vertex,
  20-face base icosahedron (`k = 1`). This is **not a clamp** in the create-grid /
  create-uvsphere sense (there is no `max(1)` applied to the slot) — it is simply a
  guard that the subdivide call only runs past level `1`. Verified: `subdivisions =
  0` and `subdivisions = -3` both produce exactly the `subdivisions = 1` mesh
  (12/30/20). A parity implementation must treat `≤ 1` as "no subdivision",
  **not** as an error and **not** as a no-op that builds nothing.

- **Large `subdivisions`.** Each level **quadruples** the face count
  (`ΔF = 20·4^(n−1)`), so the mesh grows extremely fast: level 10 is already
  `20·4⁹ ≈ 5.2M` faces. The kernel does not cap the slot (the editor caps the
  property at 10); a parity implementation should match the unbounded kernel
  behaviour (subject to memory).

- **`radius = 0` — collapse.** Every base vertex lands at the origin, and the
  spherical projection's direction-from-origin is undefined (`0/0`), so the
  subdivision target is degenerate. The topology is still built; the geometry is a
  point cloud at the origin. Pathological; a parity implementation must not crash,
  but the exact resulting positions (and any UVs) are a **don't-care**, the same
  stance as create-uvsphere's `radius = 0` (CREATE_UVSPHERE.md §7) and
  create-circle's `radius = 0` (CREATE_CIRCLE.md §7).

- **Negative `radius`.** Places every base vertex at `−radius` along its local
  direction — a point reflection (central inversion) of the sphere through the
  origin, which flips geometric facing without changing corner order. Topology and
  winding-as-corner-order are unchanged, the same way a mirror `matrix` flips
  facing only (§2.4). (The subdivision projection target is `radius`, so the
  refined verts follow the sign consistently.)

- **`calc_uvs` set but no UV layer present.** The UV pass is skipped entirely (the
  flag never creates a layer). Same topology as `calc_uvs = false`.

- **`calc_uvs` set with a layer — build-order-keyed net.** UVs are painted from a
  fixed per-loop table in face-build order and interpolated across the
  subdivision; the layout is **not** a position formula and is a documented
  don't-care for parity (§4).

- **Non-empty mesh.** Create-icosphere appends to existing geometry and never
  clears it; the sphere is a disjoint island unless geometrically coincident with
  existing verts (which it still does not merge into — the subdivision's
  shared-edge dedup is confined to the operator's own base edges, §3).

- **No failure mode.** Any finite `radius`, `matrix`, and `subdivisions` produce a
  valid (possibly degenerate) result; there is no input that makes the operator
  fail or build nothing (`subdivisions ≤ 1` still builds the full base
  icosahedron).

---

## 8. Equivalence and testing

Two create-icosphere implementations are compatible if, for matching parameters,
the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)**. The observable contract:

- **Topology / counts** — the `ΔV / ΔE / ΔF / ΔLoops` of §6 for the relevant
  `k = 2^(subdivisions−1)`, and the connectivity: an all-triangle closed shell
  with the 12 base vertices at five-fold incidence and the subdivision vertices at
  six-fold incidence. A topology-only canonical form captures all of this
  directly. The bare icosahedron (`subdivisions ≤ 1`, 20 faces) versus a
  subdivided sphere (`subdivisions ≥ 2`, `20·k²` faces) is a clean topological
  divergence, pinned without attribute machinery.

- **Positions** — every vertex on the sphere of radius `radius` (the 12 base
  vertices at their fixed-phase positions, every subdivision vertex projected to
  distance `radius`), each then transformed by `matrix`, within the comparison's
  position quantisation. The `radius`/`matrix` interaction and the geodesic
  projection are pinned by the position comparison.

- **Winding** — every triangle wound outward (§2.2). An orientation-sensitive
  comparison pins this; a mirror or central-inversion (`radius < 0`) flips
  geometric facing without changing corner order — the corner sequence is the
  invariant.

- **UVs (when `calc_uvs` and a layer exists)** — a **build-order-keyed don't-care**
  (§4), *not* a position formula. Do **not** assert UV equality unless the
  reimplementation deliberately mirrors BMesh's base table and build order; the
  geometric contract is pinned without UVs.

- **`verts.out` order** — *not* a clean contract; see §8.2.

### 8.1 Strong A/B cases

- **Bare icosahedron (`subdivisions = 1`, headline base).** `12` verts, `30`
  edges, `20` triangle faces, χ = 2 — the minimal pin of "12-vertex regular
  icosahedron, all triangles". Paired with a subdivided build this pins the
  presence/absence of subdivision as a topological switch.

- **Subdivided sphere (`subdivisions = 2`).** `42` verts, `120` edges, `80`
  triangle faces. The first geodesic refinement: each base triangle becomes 4, the
  split-edge vertices shared between neighbours. Pins the §3 subdivision scheme and
  the §6 `k = 2` counts. A deeper level (`subdivisions = 3`, `162`/`480`/`320`)
  pins the frequency-doubling.

- **`subdivisions ≤ 1` is the bare icosahedron, not a clamp and not a no-op.**
  Build with `subdivisions = 0` and assert it equals a `subdivisions = 1` build
  (and likewise for a negative value), and that both build the full
  12/30/20 icosahedron (non-empty). This pins the "≤ 1 → no subdivision" guard and
  rules out both a build-nothing regression and an off-by-one that would subdivide
  at level 1.

- **`radius` scaling.** Two builds at distinct non-zero radii (e.g. `1` and `2`) —
  every vertex's distance from the origin scales; the position comparison
  separates them. Pins the `radius` parametrisation and the spherical-projection
  radius.

- **Transform applied.** A non-identity `matrix` (translate + rotate, or
  non-uniform scale) — every vertex at its transformed position. Pins the §2.4
  final-pass transform (and, implicitly, that the projection ran on the
  un-transformed sphere).

- **Append onto a populated mesh (additive contract).** Build an icosphere on a
  mesh carrying an unrelated island; the result is the prior island **plus** the
  sphere, additive counts, no merge into existing verts — mirrors the create-cone /
  create-uvsphere additive precedents, and exercises that the subdivision's
  shared-edge dedup (§3) stays confined to the icosphere's own base edges.

### 8.2 The `verts.out` slot order is a don't-care artifact

The surviving `verts.out` set is exactly the `10·k² + 2` icosphere vertices, and
its **count and position multiset are the real, isomorphism-adjacent contract**.
The **slot order, however, is not**: the base 12 are created first, but the
subdivision vertices are minted in the subdivision operator's internal
edge/grid traversal order, which is an implementation detail. An implementation
that mints the same vertex set in a different order is **topologically correct**
and differs from the reference *only* on this unpinned axis — the same
allocator/traversal-artifact caveat as create-uvsphere's `verts.out`
(CREATE_UVSPHERE.md §8.2) and create-cone's collapsed-ring `verts.out`
(CREATE_CONE.md §8.2). Pin the survivor **set** (count, position multiset) if/when
needed, never the slot order.

---

## 9. Relationship to neighbouring operators

- **[`CREATE_UVSPHERE.md`](CREATE_UVSPHERE.md)** is the other sphere primitive: a
  longitude/latitude stack of rings with two poles and a seam, versus the
  icosphere's pole-free, seam-free geodesic triangulation. The icosphere's vertex
  distribution is far more uniform (every vertex five- or six-valent) and its faces
  are all triangles; the uvsphere mixes pole-fan triangles with equatorial quad
  bands. The two share the "transform last" discipline and the `verts.out`
  don't-care; they differ sharply on the UV axis (uvsphere position-keyed,
  icosphere build-order-keyed — §4).

- **[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md)** is the engine of the geodesic
  refinement (§3): create-icosphere is, after stage 1, *just* a spherical
  grid-fill subdivision of the base shell's 30 edges. The frequency `k`,
  triangular grid fill, shared split-edge vertices, and spherical projection are
  all that operator's behaviour, invoked with `use_grid_fill` and `use_sphere`.

- **[`CREATE_CIRCLE.md`](CREATE_CIRCLE.md)** / **[`CREATE_CONE.md`](CREATE_CONE.md)**
  are the lower-dimensional round primitives in the family; create-icosphere shares
  their purely-constructive, append-only, never-fail discipline and the
  transform-last / `verts.out`-don't-care conventions.

- **The face-create primitive**
  ([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion") builds the 20 base
  triangles; the spherical edge-subdivision operator performs the only other
  Euler-level surgery.
