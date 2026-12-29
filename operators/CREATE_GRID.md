# Create Grid

This document describes the **create-grid** operation: BMesh's primitive
constructor that lays down a flat, axis-aligned rectangular lattice of
quad faces — an `x_segments` × `y_segments` field of quads spanning a
square patch, optionally transformed by a 4×4 matrix and optionally given
a default planar UV unwrap. It is the rectangular sibling of the other
primitive constructors (cube, circle, cone, sphere) and a close relative
of the single-element [`CREATE_VERT.md`](CREATE_VERT.md): where create-vert
makes one loose vertex, create-grid batches a whole regular mesh of
vertices and wires quads between them.

Create-grid is **purely constructive**. It reads no existing geometry, has
no preconditions on the mesh it is invoked on, performs no walk and no
surgery on prior elements, and never fails on valid input. Its entire body
is "place a regular grid of vertices, connect every 2×2 neighbourhood into
a quad, and (optionally) paint a unit-square UV layout across the result".
Everything interesting about it is *layout*: which vertex goes where, in
what order they are reported, and which winding the quads take.

The operator produces a fresh patch of geometry **added to** whatever the
mesh already holds — it does not clear the mesh first. Calling it on a
non-empty mesh leaves the prior geometry untouched and appends the grid
as a disjoint island (subject only to coincidence: it never merges into
existing verts, exactly as create-vert never de-duplicates,
[`CREATE_VERT.md`](CREATE_VERT.md) §4).

---

## 1. Parameters

| Parameter | Type | Meaning |
|---|---|---|
| `x_segments` | int | Number of quad columns. **Clamped to a minimum of 1** (§7): a value `≤ 1` is treated as `1`. With `n` columns the grid has `n + 1` vertex columns. |
| `y_segments` | int | Number of quad rows, clamped to a minimum of 1 the same way. With `m` rows the grid has `m + 1` vertex rows. |
| `size` | float | The **half-extent** of the patch before transform. The untransformed grid spans the square `[-size, +size]` in both x and y, centred on the local origin, lying in the `z = 0` plane (§2). It is a half-width, not a full edge length: the full side length of the patch is `2 · size`. |
| `matrix` | 4×4 matrix | An affine transform applied to **every** vertex position after it is laid out in the local `z = 0` plane (§2.3). The identity matrix leaves the grid flat in the xy-plane centred on the origin; a rotation/translation/scale matrix orients and places the patch arbitrarily. This is the only mechanism the operator offers for positioning — there is no separate location/rotation parameter. |
| `calc_uvs` | bool | When set **and** the mesh carries a per-loop UV (2-component float) customdata layer, populate that layer with a default unit-square unwrap (§4). When unset, or when no such layer exists, no UVs are written. |

The operator emits one output slot:

| Output slot | Type | Meaning |
|---|---|---|
| `verts.out` | a vertex element buffer | **Every** vertex the operator created, in **row-major order** (§2.2) — exactly `(x_segments + 1) · (y_segments + 1)` elements. The created faces are *not* surfaced in an output slot; a caller that wants them iterates the verts' incidence or the mesh's new faces. |

Like the other primitive constructors, create-grid carries the framework's
"calculate normals" and "flush selection" run flags: after the bare
topology is built the new faces' normals are computed, and the editor-facing
wrapper flushes the new geometry into the mesh selection. Neither is part
of the topological contract — a parity oracle calling the bare primitive
sees the new faces with computed normals and the verts reported in
`verts.out`; whether they end up *selected* is the wrapper's post-pass, the
same boundary distinction drawn for create-vert
([`CREATE_VERT.md`](CREATE_VERT.md) §2.3).

---

## 2. Vertex layout

### 2.1 The local lattice

Let `nx = x_segments` and `ny = y_segments` (each already clamped to
`≥ 1`). The grid has `(nx + 1)` vertex columns and `(ny + 1)` vertex rows —
one more line of vertices than the count of cells, in each direction. The
vertex at grid coordinate `(ix, iy)` with `0 ≤ ix ≤ nx`, `0 ≤ iy ≤ ny` is
placed, before transform, at:

```
local.x = ((ix · 2 / nx) − 1) · size
local.y = ((iy · 2 / ny) − 1) · size
local.z = 0
```

So `ix = 0` maps to `x = −size`, `ix = nx` maps to `x = +size`, and the
intermediate columns are evenly spaced; likewise for `iy` in y. The patch is
centred on the local origin and flat in the `z = 0` plane. The spacing
between adjacent columns is `2 · size / nx` and between adjacent rows is
`2 · size / ny`; these differ when the patch is non-square in segment count,
giving rectangular (not necessarily square) cells.

[![Before shows twelve loose vertices in three rows of four. After joins them into six rectangular cells in a square.](../assets/illustrations/create-grid-lattice-light.webp)](../assets/illustrations/create-grid-lattice-light.webp)

*Viewed from +z with `size = 3`, the square has side 6. Each cell
is 2 wide and 3 high. Read the `verts.out` indices left to right
in rows 0–3, 4–7 and 8–11 from the bottom up. The first two cells
share edge 1–5. The local corner numbers in §3 restart at 0 for
each cell.*

<details markdown>
<summary>Text diagram</summary>

```
iy=ny  +----+----+----+      y = +size
       |    |    |    |
iy=1   +----+----+----+
       |    |    |    |
iy=0   +----+----+----+      y = −size
      ix=0      ...  ix=nx
      x=−size        x=+size      (example: nx = 3, ny = 2)
```

</details>

### 2.2 Row-major ordering and the output slot

Vertices are created — and reported in `verts.out` — in **row-major**
order: the full bottom row (`iy = 0`) left to right, then the next row up,
and so on. The linear index of grid coordinate `(ix, iy)` is:

```
index(ix, iy) = ix + iy · (nx + 1)
```

This ordering is the operator's observable identity contract for the output
slot: `verts.out[k]` is the vertex at `(k mod (nx+1), k div (nx+1))`. A
compatible implementation must lay out and report vertices in this same
row-major sequence for the slot contents to match index-for-index. (The
*topology* is invariant to this choice — see §8 — but the slot order is
not, so an implementation that reports verts in a different order produces
the same mesh but a different `verts.out` listing.)

### 2.3 Transform

After a vertex's local position is computed in the `z = 0` plane, the 4×4
`matrix` parameter is applied to it (treating the position as a point, i.e.
with an implied homogeneous `w = 1`, so the matrix's translation column
takes effect). The transformed position is what the vertex is created with;
the local position is never stored. With the identity matrix the grid stays
flat and origin-centred. The transform is applied **per vertex at creation
time** — there is no separate "place the whole patch" step — so any affine
map (including non-uniform scale and shear) is honoured exactly.

Note the interaction with `size`: `size` scales the local lattice and the
`matrix` scales/orients it again, so the final patch extent is the product
of the two. Setting `size = 1` and encoding the desired dimensions in the
matrix, or setting the matrix to identity and using `size` for a uniform
square, are both valid and equivalent ways to reach a given square patch.

---

## 3. Face construction and winding

After all vertices exist, the operator sweeps every 2×2 neighbourhood of
the lattice and builds one quad per cell. For each cell `(ix, iy)` with
`1 ≤ ix ≤ nx`, `1 ≤ iy ≤ ny` (so `nx · ny` cells total), the quad is built
from the four corner vertices in this order:

```
corner 0: (ix−1, iy−1)      bottom-left
corner 1: (ix,   iy−1)      bottom-right
corner 2: (ix,   iy)        top-right
corner 3: (ix−1, iy)        top-left
```

Visiting the corners 0 → 1 → 2 → 3 walks **counter-clockwise** as seen from
the `+z` side of the local plane (bottom-left → bottom-right → top-right →
top-left). By the right-hand rule this gives every cell a face normal
pointing toward `+z` in local space — i.e. the whole grid is consistently
wound, all faces facing the same way, before the transform is taken into
account. (The `matrix` then carries that normal direction along with the
geometry; a matrix with negative determinant — a mirror — flips the
visible facing, but the *winding order of the corner sequence* is fixed by
the construction above and is the parity-relevant invariant.)

Each quad is built with the **edge-reusing** face-create primitive
([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion",
`BM_face_create_verts`): the boundary
edges between two adjacent cells are minted once and then *shared*, never
duplicated. Interior edges therefore end up in the radial cycle of the two
faces that straddle them, and only the patch's outer rim edges are boundary
(radial count 1). This is what makes the result a single connected manifold
patch rather than `nx · ny` disjoint quads.

The cells are visited in row-major order too — all of row `iy = 1` across,
then `iy = 2`, and so on — which fixes the **face index order** that the UV
pass (§4) and any face-iterating consumer observe.

---

## 4. UV population (`calc_uvs`)

When `calc_uvs` is set *and* the mesh has a per-loop 2-component float
customdata layer (the UV layer), the operator paints a default planar
unwrap across the grid. If there is no such layer, `calc_uvs` is silently a
no-op — the flag alone does not create a layer.

The unwrap maps the whole patch onto the unit square `[0, 1] × [0, 1]` in
UV space, cell by cell, matching the spatial layout one-to-one. Let
`du = 1 / nx` and `dv = 1 / ny` be the per-cell UV step. For the face at
cell index with column `ix = face_index mod nx` and row
`iy = face_index div nx` (face indices following the row-major build order
of §3), the four loop corners receive (here `ix`/`iy` are the **0-based**
cell column/row, i.e. §3's `ix−1`/`iy−1` — §3 numbers cells from 1, this
section from 0):

```
corner 0 (bottom-left):   (ix · du,        iy · dv)
corner 1 (bottom-right):  ((ix + 1) · du,  iy · dv)
corner 2 (top-right):     ((ix + 1) · du,  (iy + 1) · dv)
corner 3 (top-left):      (ix · du,        (iy + 1) · dv)
```

So UV `(0, 0)` lands on the bottom-left corner of the patch, `(1, 1)` on
the top-right, and every cell occupies a `du × dv` tile of UV space with no
overlap and no gap — a seamless, axis-aligned, unit-square unwrap that
mirrors the spatial grid exactly. The UVs are written **per loop** (per
face-corner), so the shared spatial vertex between two cells carries the
*same* UV from each of its incident faces in this layout (the unwrap is
continuous), but they remain independent loop values — a later edit to one
face's corner UV would not propagate to its neighbour.

Because the unwrap is keyed on the per-cell `(ix, iy)` derived from the
face's position in the build order, a compatible implementation must apply
the UVs to faces in the same row-major cell order create-grid builds them
(§3) for the UV assignment to land on the right corners.

---

## 5. Algorithm, end to end

```rust
fn create_grid(mesh: &mut Mesh, params: CreateGridParams) -> Vec<Vertex> {
    let nx = max(1, params.x_segments);
    let ny = max(1, params.y_segments);

    // 1. Lay down the (nx+1) x (ny+1) lattice in row-major order,
    //    transforming each local position by `matrix` at creation (§2).
    let mut verts = Vec::with_capacity((nx + 1) * (ny + 1));
    for iy in 0..=ny {
        let local_y = ((iy as f32 * 2.0 / ny as f32) - 1.0) * params.size;
        for ix in 0..=nx {
            let local_x = ((ix as f32 * 2.0 / nx as f32) - 1.0) * params.size;
            let local = vec3(local_x, local_y, 0.0);
            let pos = params.matrix.transform_point(local);
            let v = mesh.vertex_create(pos, /*example=*/ None);
            verts.push(v); // row-major; becomes verts.out
        }
    }
    let idx = |ix, iy| ix + iy * (nx + 1);

    // 2. One CCW quad per cell, reusing shared edges (§3).
    for iy in 1..=ny {
        for ix in 1..=nx {
            let quad = [
                verts[idx(ix - 1, iy - 1)],
                verts[idx(ix,     iy - 1)],
                verts[idx(ix,     iy)],
                verts[idx(ix - 1, iy)],
            ];
            mesh.face_create_verts(&quad, /*reuse_edges=*/ true);
        }
    }

    // 3. Optional default unit-square UV unwrap, if a UV layer exists (§4).
    if params.calc_uvs {
        if let Some(uv) = mesh.loop_uv_layer() {
            paint_grid_uvs(mesh, uv, nx, ny);
        }
    }

    // Normals are computed for the new faces; selection flush is the
    // wrapper's post-pass, not part of the bare primitive (§1).
    verts
}
```

The operator introduces no Euler operator beyond the element-create and
face-create primitives it composes — there is no split, join, or dissolve.
Every face is built fresh from already-existing vertices via the
edge-reusing create primitive, so the only cycle bookkeeping is the standard
"wire a new face into its loops' radial and disk cycles" that face-create
performs ([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion",
`BM_face_create_verts`).

---

## 6. Element-count delta

For a clamped `nx × ny` grid, create-grid adds exactly:

```
ΔV = (nx + 1) · (ny + 1)
ΔF =  nx · ny
ΔE =  nx · (ny + 1)  +  ny · (nx + 1)     // horizontal + vertical edges
ΔLoops = 4 · nx · ny                       // every face is a quad
```

The edge total splits into `nx · (ny + 1)` axis-aligned edges running along
x (one per cell-width across each of the `ny + 1` vertex rows) and
`ny · (nx + 1)` running along y. These satisfy the disk-topology Euler
relation `V − E + F = 1` for the patch (a simply-connected sheet). The
deltas are *additive* over the prior mesh: create-grid never removes or
modifies an existing element, so the post-op totals are the pre-op totals
plus the above.

---

## 7. Edge cases

- **`1 × 1` grid — a single quad.** With `nx = ny = 1` the lattice is
  `2 × 2` vertices and the sweep builds exactly one CCW quad spanning
  `[-size, +size]²`. This is the minimal grid and the degenerate base case
  of the construction: `ΔV = 4, ΔE = 4, ΔF = 1`.

- **Zero or negative segment counts — clamped to 1.** `x_segments` or
  `y_segments` of `0` (or any value below `1`) is **silently clamped up to
  `1`** before anything is built (§1). There is no "empty grid" outcome and
  no failure — the smallest result is always the single-quad `1 × 1` case.
  A parity implementation must apply the same clamp, not error or produce a
  zero-face result.

- **`size = 0` — a fully collapsed patch.** With a zero half-extent every
  local position is the origin, so all `(nx+1)·(ny+1)` vertices land at the
  single point `matrix · (0,0,0)`. The topology is still built in full
  (correct vertex *count*, correct face count, correct connectivity) — the
  vertices are merely all coincident and the faces all zero-area. The
  operator does **not** de-duplicate the coincident verts (§ the create-vert
  no-merge contract, [`CREATE_VERT.md`](CREATE_VERT.md) §4), so the result
  is a degenerate but topologically complete grid, not a single point.

- **`calc_uvs` set but no UV layer present.** The UV pass is skipped
  entirely — the flag does not cause a layer to be created. The result is
  the same topology as `calc_uvs = false`. UVs appear only when both the
  flag is set *and* a per-loop 2-float layer already exists (§4).

- **Non-empty mesh.** Create-grid appends to whatever geometry exists and
  never clears it; the prior geometry is untouched and the grid is a
  disjoint island unless it happens to be geometrically coincident with
  existing verts (which it still does not merge into).

- **Mirror / non-uniform transform.** A `matrix` with negative determinant
  mirrors the patch — the *visible* facing flips, but the corner-visit
  winding order (§3) is fixed by construction and is what an
  orientation-sensitive comparison checks. Non-uniform scale and shear are
  honoured per-vertex; the cells become parallelograms but the topology and
  winding are unchanged.

- **No failure mode.** As with create-vert, there is no precondition a
  caller can violate. Any finite `size`, any finite matrix, and any integer
  segment counts (after clamping) produce a valid grid.

---

## 8. Equivalence and testing

Two create-grid implementations are compatible if, for matching parameters,
the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)**. The observable contract:

- **Topology / counts** — the exact `ΔV / ΔE / ΔF / ΔLoops` of §6, and the
  connectivity: each interior edge shared by two quads, each rim edge
  boundary, every face a 4-gon. A topology-only canonical form captures all
  of this directly — the headline effect of create-grid (a connected quad
  lattice of the right dimensions) is fully visible to it.

- **Positions** — each vertex at its transformed lattice position (§2),
  within the comparison's position quantisation. Because the canonical form
  buckets vertices by position, the lattice spacing and the `size`/`matrix`
  interaction are pinned by the position comparison.

- **Winding** — every quad CCW in local space (§3). An orientation-sensitive
  comparison pins this; a mirror transform that flips facing without
  changing corner order is the case that distinguishes "winding order of the
  corner sequence" (invariant) from "geometric facing" (transform-dependent).

- **UVs (when `calc_uvs`)** — the unit-square unwrap of §4. This axis is
  **only** captured if the canonical form captures the per-loop UV layer.
  A topology-only form does **not** see UVs, so a UV-decorated scaffold must
  use a layer-aware canonical form (`from_*_with_layers`) — or an explicit
  per-loop read-back — for the UV assignment to participate in the equality
  (the same canonical-coverage caveat as the create-vert customdata axis,
  [`CREATE_VERT.md`](CREATE_VERT.md) §5.1).

- **`verts.out` order** — row-major (§2.2). This is *not* captured by an
  isomorphism comparison (which is order-free); pinning the slot order needs
  an explicit index-by-index check of the reported vertex buffer against the
  expected row-major position sequence.

### 8.1 Strong A/B cases

- **Default `1 × 1` grid (headline minimal).** Build a `1 × 1` grid and
  compare topology: one quad, four verts at the `±size` corners. The minimal
  pin of "a single correctly-wound quad of the right extent".

- **Rectangular `nx × ny` grid.** Build e.g. a `3 × 2` grid and compare: a
  connected lattice with the §6 counts, interior edges shared, rim edges
  boundary, all quads. Pins the lattice layout and the shared-edge reuse
  (a regression that built disjoint quads would diverge on edge count).

- **Transform applied.** Build a grid with a non-identity `matrix`
  (translate + rotate) and compare positions: every vertex at its
  transformed lattice point. Pins the §2.3 per-vertex transform.

- **Segment clamp contrast.** Build a grid with `x_segments = 0` and compare
  against an explicit `x_segments = 1` build: identical results. Pins the
  §7 clamp (a regression that produced an empty or zero-face grid would
  diverge).

- **Append onto a populated mesh (additive contract).** Build a grid on a
  mesh that already carries an unrelated island (e.g. an existing quad off to
  the side), and compare topology: the result is the prior island **plus** the
  fresh grid, the prior geometry untouched and the grid a disjoint island
  (§ intro, §7 "Non-empty mesh"). The post-op counts are the pre-op counts
  plus the §6 deltas — no merge into the prior verts even where positions are
  near. This mirrors the create-vert additive precedent
  ([`CREATE_VERT.md`](CREATE_VERT.md) §5.2 "add to populated mesh"): a
  regression that cleared the mesh first, or that fused the grid rim into the
  prior island, diverges on element count and connectivity.

- **`calc_uvs` unwrap (documented, layer-aware).** With a per-loop UV layer
  registered on the mesh, build a grid with `calc_uvs = true` and compare a
  layer-aware canonical form: the unit-square unwrap lands on both sides.
  Pinned only when the canonical form captures the UV layer (§8); listed as
  the natural UV-axis follow-up.

---

## 9. Relationship to neighbouring operators

- **[`CREATE_VERT.md`](CREATE_VERT.md)** is the single-element member of the
  same constructive family. Create-grid is, in effect, a batched create-vert
  (the lattice) followed by a sweep of face-creates. Both share the
  no-example, no-de-duplication element-create discipline and the
  output-slot / selection-flush boundary convention; create-grid differs in
  that it also wires connectivity (faces and shared edges), where create-vert
  leaves its one vertex loose.

- **The other primitive constructors** (cube, circle, cone, sphere) follow
  the same shape — lay out a parameterised lattice of vertices, transform by
  a matrix, connect faces with consistent winding, optionally compute a
  default UV unwrap keyed on the build order. Create-grid is the simplest
  *surface* constructor (a flat rectangular sheet) and the clearest example
  of the row-major-layout / per-cell-quad / unit-square-UV pattern the
  curved constructors elaborate on.

- **The face-create primitive**
  ([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion",
  `BM_face_create_verts`) is the
  shared kernel each cell quad is built through; its find-or-mint-perimeter-edge
  behaviour is what fuses the cells into one manifold patch rather than a heap of
  separate quads (§3). Note create-grid performs **no** face split, join, or
  other Euler surgery — it only *creates* faces, so the relevant API is the
  creation primitive, not the cycle-relinking Euler operators.
