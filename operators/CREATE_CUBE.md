# Create Cube

This document describes the **create-cube** operation: BMesh's primitive
constructor that builds a closed, axis-aligned box — eight corner vertices
and six quad faces, one per axis-aligned side, wound consistently outward —
optionally transformed by a 4×4 matrix and optionally given a default
cross-net UV unwrap. It is the solid sibling of the flat
[`CREATE_GRID.md`](CREATE_GRID.md): where create-grid lays down a single
open quad sheet in the `z = 0` plane, create-cube builds a complete
genus-zero shell that encloses a volume.

Create-cube is **purely constructive**. It reads no existing geometry, has
no preconditions on the mesh it is invoked on, performs no walk and no
surgery on prior elements, and never fails on valid input. Its entire body
is "place eight corner vertices at the corners of a box, connect them into
six quads with outward winding, and (optionally) paint a cube-cross UV
layout across the six faces". Unlike create-grid there is **no segment
parameter** — the cube is always exactly 8 verts / 6 quads, with no
subdivision option; a subdivided box is the job of a later subdivide pass,
not this primitive.

The operator produces a fresh shell **added to** whatever the mesh already
holds — it does not clear the mesh first. Calling it on a non-empty mesh
leaves the prior geometry untouched and appends the cube as a disjoint
island, never merging into existing verts (the same no-de-duplication
discipline as [`CREATE_VERT.md`](CREATE_VERT.md) §4 and
[`CREATE_GRID.md`](CREATE_GRID.md) intro).

---

## 1. Parameters

| Parameter | Type | Meaning |
|---|---|---|
| `size` | float | The **full edge length** of the cube before transform. The half-extent actually used to place corners is `off = size / 2`, so the untransformed cube spans `[-size/2, +size/2]` in each of x, y, z, centred on the local origin (§2). Note this is the opposite convention to create-grid, whose `size` is a *half*-extent: create-cube's `size` is a *full* side length. **Special case:** a `size` of exactly `0` (so `off` would be `0`) is replaced by `off = 0.5` — see §7. There is no separate location/rotation parameter; positioning is the matrix's job. |
| `matrix` | 4×4 matrix | An affine transform applied to **every** corner position after it is placed at its local box corner (§2.2). The identity matrix leaves the cube axis-aligned and origin-centred; a rotation/translation/scale matrix orients and places it arbitrarily. This is the only mechanism the operator offers for positioning. |
| `calc_uvs` | bool | When set **and** the mesh carries a per-loop UV (2-component float) customdata layer, populate that layer with a default cube-cross unwrap (§4). When unset, or when no such layer exists, no UVs are written. |

The operator emits one output slot:

| Output slot | Type | Meaning |
|---|---|---|
| `verts.out` | a vertex element buffer | **Every** vertex the operator created — exactly the 8 corners, in the **corner-creation order** of §2.1. The created faces are *not* surfaced in an output slot; a caller that wants them iterates the verts' incidence or the mesh's new faces. |

Like the other primitive constructors, create-cube carries the framework's
"calculate normals" and "flush selection" run flags: after the bare
topology is built the new faces' normals are computed, and the editor-facing
wrapper flushes the new geometry into the mesh selection. Neither is part of
the topological contract — a parity oracle calling the bare primitive sees
the six faces with computed (outward) normals and the eight verts reported
in `verts.out`; whether they end up *selected* is the wrapper's post-pass,
the same boundary distinction drawn for create-vert
([`CREATE_VERT.md`](CREATE_VERT.md) §2.3) and create-grid
([`CREATE_GRID.md`](CREATE_GRID.md) §1).

---

## 2. Vertex layout

### 2.1 The eight corners and their creation order

Let `off = size / 2` (the half-extent; see §7 for the `size = 0` override).
The eight corners are the eight sign combinations of `(±off, ±off, ±off)`.
They are created in a fixed nested order — x sign outermost, then y, then z
innermost, each running from the negative sign to the positive sign. The
creation index `i` of a corner is therefore a 3-bit number whose bits are
the three sign choices, most-significant bit being the x sign:

```
i = (x_bit << 2) | (y_bit << 1) | z_bit

bit = 0  ->  coordinate is  -off
bit = 1  ->  coordinate is  +off
```

| `i` | x | y | z | local position |
|---|---|---|---|---|
| 0 | − | − | − | `(-off, -off, -off)` |
| 1 | − | − | + | `(-off, -off, +off)` |
| 2 | − | + | − | `(-off, +off, -off)` |
| 3 | − | + | + | `(-off, +off, +off)` |
| 4 | + | − | − | `(+off, -off, -off)` |
| 5 | + | − | + | `(+off, -off, +off)` |
| 6 | + | + | − | `(+off, +off, -off)` |
| 7 | + | + | + | `(+off, +off, +off)` |

This index assignment is the operator's observable identity contract for the
output slot: `verts.out[i]` is the corner whose sign pattern is the binary
expansion of `i`. A compatible implementation must create and report the
corners in this same order for the slot contents to match index-for-index.
(The *topology* is invariant to the labelling — see §8 — but the slot order
is not, so an implementation that emits corners in a different order builds
the same cube but a different `verts.out` listing.)

[![Before shows eight loose corners numbered 0 to 7. After joins them into six quads with twelve edges, three at each dot.](../assets/illustrations/create-cube-corners-light.webp)](../assets/illustrations/create-cube-corners-light.webp)

*Corner 5 is closest to the viewer in both panels. From 0, step
to 4 along +x, to 2 along +y or to 1 along +z. The lighter edges
meet at the far corner 2. Edge 2–3 passes behind 1–5 and 2–6
passes behind 4–5. Neither crossing adds a vertex.*

<details markdown>
<summary>Text diagram</summary>

```
        3 ────────── 7          z
       /|           /|          |  y
      1 ────────── 5 |          | /
      | |          | |          |/
      | 2 ─────────|─6          +──── x
      |/           |/
      0 ────────── 4
```

</details>

(The diagram shows the index labelling of the eight corners; edges are the
12 cube edges. `0` is the `(−,−,−)` corner, `7` the `(+,+,+)` corner.)

### 2.2 Transform

After a corner's local position is computed, the 4×4 `matrix` parameter is
applied to it (treating the position as a point, i.e. with an implied
homogeneous `w = 1`, so the matrix's translation column takes effect). The
transformed position is what the vertex is created with; the local position
is never stored. With the identity matrix the cube stays axis-aligned and
origin-centred. The transform is applied **per corner at creation time** —
there is no separate "place the whole cube" step — so any affine map
(including non-uniform scale, shear, and mirror) is honoured exactly.

Note the interaction with `size`: `size` scales the local box and the
`matrix` scales/orients it again, so the final extent is the product of the
two. Setting `size = 1` and encoding the desired dimensions in the matrix,
or setting the matrix to identity and using `size` for a uniform box, are
both valid and equivalent ways to reach a given box.

---

## 3. Face construction and winding

After all eight corners exist, the operator builds the six quad faces — one
per axis-aligned side of the box. Rather than carry a hand-listed table of
corner sequences, each face is derived from a single **generative winding
rule**, so that every face comes out wound outward by construction and there
is no fixed table an implementation must reproduce.

**The rule.** A side of the box is selected by fixing one axis and one sign:
the side lying at `+off` or `-off` along that axis. Its outward normal `n` is
that axis direction with that sign (the `x = +off` side has outward normal
`+X`, the `x = -off` side `-X`, and so on). Take the two *remaining* axes as
an in-plane basis pair `(u, v)`, ordered so that their cross product is the
outward normal:

```
u × v = n          (a right-handed frame whose third leg points out of the box)
```

Then list the side's four corners by walking the in-plane square
counter-clockwise, starting at the corner that is negative along both `u` and
`v`:

```
corner order = (-u, -v),  (+u, -v),  (+u, +v),  (-u, +v)
```

Because `(u, v, n)` is right-handed, the right-hand-rule normal of that
traversal is exactly `+n` — it points away from the cube's centre. Applying
the rule to all six sides yields six **outward**-wound quads with no per-face
special-casing.

Picking, for each side, the right-handed `(u, v)` pair (so `u × v` equals the
outward normal) and reading off which corner index (§2.1) carries each
`(±u, ±v)` sign combination gives concrete corner sequences:

| Face | Fixed side | Outward normal | `(u, v)` | Corner sequence |
|---|---|---|---|---|
| f0 | `x = -off` | `-X` | `(Z, Y)` | `0, 1, 3, 2` |
| f1 | `x = +off` | `+X` | `(Y, Z)` | `4, 6, 7, 5` |
| f2 | `y = -off` | `-Y` | `(X, Z)` | `0, 4, 5, 1` |
| f3 | `y = +off` | `+Y` | `(Z, X)` | `2, 3, 7, 6` |
| f4 | `z = -off` | `-Z` | `(Y, X)` | `0, 2, 6, 4` |
| f5 | `z = +off` | `+Z` | `(X, Y)` | `1, 5, 7, 3` |

This table is **not** a fixed input the operator must match literally — it is
just the output of the rule above for one consistent choice of basis
ordering and face ordering, tabulated so the corner sequences are concrete.
Any face order, and any starting corner or basis pair that still satisfies
`u × v = n`, produces an equally valid outward-wound shell; the equivalence
check (§8) is order-free and requires only that each face wind outward, so an
implementation may emit the six sides in whatever order is convenient as long
as each obeys the winding rule. For example f0's sequence `0 → 1 → 3 → 2`
walks the `x = -off` side counter-clockwise as seen from outside (from `-X`
looking toward `+X`), giving a `-X` normal; every other side follows
identically from its own `(u, v)`. The whole shell is therefore consistently
oriented with outward normals before the transform is taken into account.
(A `matrix` with negative determinant — a mirror — flips the *visible*
facing, but the corner-visit order of each face is fixed by the rule above
and is the parity-relevant invariant, exactly as for create-grid,
[`CREATE_GRID.md`](CREATE_GRID.md) §3.)

Each face is built with the **edge-reusing** face-create primitive
([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion",
`BM_face_create_verts`): the cube edges shared between two adjacent sides are
minted once by whichever face is built first and then *reused* by the
neighbour, never duplicated. Every one of the 12 cube edges ends up in the
radial cycle of exactly the two faces that meet along it, so the result is a
single **closed manifold** shell (every edge radial-count 2, no boundary),
not six disjoint quads. This edge-reuse is what makes the six faces into a
watertight box.

---

## 4. UV population (`calc_uvs`)

When `calc_uvs` is set *and* the mesh has a per-loop 2-component float
customdata layer (the active UV layer), the operator paints a default
**cube-cross** unwrap across the six faces. If there is no such layer,
`calc_uvs` is silently a no-op — the flag alone does not create a layer.

The unwrap places each face's four loop UVs on a `0.25 × 0.25` tile of UV
space, laid out as a cross (a Latin-cross net) that fits inside the unit
square. The six faces occupy six tiles; each tile carries the four corners of
one geometric side of the box.

### 4.1 The net is keyed on geometric identity, not build order

This is the load-bearing rule, and it is **not** keyed on the §3 build order
or the §2.1 corner-creation order — both of which stay exactly as they are.
The net assigns:

- a specific **tile** of UV space to a specific **geometric side** of the box
  (the −x / +x / −y / +y / −z / +z side, identified by the axis and sign of
  its outward normal — equivalently, by the sign bit all four of its corners
  share, §2.1); and
- within each tile, the **bottom-left** corner to a specific **sign-bit
  corner** (§2.1) of that side, with the remaining three tile corners walking
  the side's outward winding from there.

Keying the net this way is what lets two implementations agree on the painted
UVs regardless of the order in which they build the six faces or visit the
four corners of each. The cube's topology is order-free (§8), and the
`verts.out` slot is keyed on *vertex* order (§2.1) — neither exposes the order
a face's loops are stored in. The UV net is the **only** observable that is
sensitive to per-face loop order, so it must be pinned to geometric identity,
not to whatever sequence index a face happened to get during construction. An
implementation that instead keys the tiles on its own face build order, or
keys each tile's bottom-left on its own first-stored loop, paints a net that
is *isomorphic in tile shape* but lands the central-column tiles on the wrong
sides and rotates the within-tile corners — a divergence invisible to every
check except a per-loop UV comparison.

### 4.2 Side → tile

Each geometric side gets the tile whose **bottom-left corner** `(u0, v0)` is:

| Geometric side | Outward normal | Tile bottom-left `(u0, v0)` |
|---|---|---|
| `x = -off` | `-X` | `(0.375, 0.00)` |
| `y = +off` | `+Y` | `(0.375, 0.25)` |
| `x = +off` | `+X` | `(0.375, 0.50)` |
| `y = -off` | `-Y` | `(0.375, 0.75)` |
| `z = -off` | `-Z` | `(0.125, 0.50)` |
| `z = +off` | `+Z` | `(0.625, 0.50)` |

The four central tiles share the `u` band `[0.375, 0.625]` and stack from
`v = 0` to `v = 1` in the order −X, +Y, +X, −Y; the −Z and +Z sides flank the
`+X` tile on its left (`u ∈ [0.125, 0.375]`) and right
(`u ∈ [0.625, 0.875]`) at the `v ∈ [0.5, 0.75]` row. This is the familiar
cube-cross net:

```
        u:  0.125   0.375   0.625   0.875
   v
  1.00            ┌───────┐
                  │  −Y   │
  0.75    ┌───────┼───────┼───────┐
          │  −Z   │  +X   │  +Z   │
  0.50    └───────┼───────┼───────┘
                  │  +Y   │
  0.25            ├───────┤
                  │  −X   │
  0.00            └───────┘
```

Note the central column is **not** in axis order: the vertical stack runs
−X, +Y, +X, −Y bottom-to-top (the two x-sides bracket the two y-sides), and
the two z-sides are the flanks. A net that stacked the sides in a different
order would put the same six tiles on the wrong sides.

### 4.3 Within a tile — bottom-left corner and winding

Within each tile the four loop UVs are placed counter-clockwise from the
tile's bottom-left corner. With tile bottom-left `(u0, v0)` and tile side
`w = 0.25`, the four tile corners are:

```
bottom-left  (BL):   (u0,      v0)
bottom-right (BR):   (u0 + w,  v0)
top-right    (TR):   (u0 + w,  v0 + w)
top-left     (TL):   (u0,      v0 + w)
```

The mapping from these tile corners to the side's actual corners is fixed per
side. The table below names, for each side, which **sign-bit corner** (§2.1)
receives `BL`, then the remaining three in the order they take `BR`, `TR`,
`TL`:

| Geometric side | `BL` | `BR` | `TR` | `TL` |
|---|---|---|---|---|
| `x = -off` (−X) | 0 | 1 | 3 | 2 |
| `y = +off` (+Y) | 2 | 3 | 7 | 6 |
| `x = +off` (+X) | 6 | 7 | 5 | 4 |
| `y = -off` (−Y) | 4 | 5 | 1 | 0 |
| `z = -off` (−Z) | 2 | 6 | 4 | 0 |
| `z = +off` (+Z) | 7 | 3 | 1 | 5 |

The `BL → BR → TR → TL` sequence in each row is exactly the side's
**outward** winding (§3) — the same cyclic corner order, in the same
direction, that the face was built with. It differs from the corresponding
§3 corner sequence only by a **cyclic rotation** that chooses which corner is
the bottom-left:

- −X and +Y rows are identical to their §3 sequences (`BL` = §3's first
  corner);
- +X, −Y and −Z rows are §3's sequence rotated by one (`BL` = §3's second
  corner);
- +Z is §3's sequence rotated by two (`BL` = §3's third corner).

So an implementation does **not** re-wind any face: it keeps the outward
winding from §3 and only rotates each face's loop cycle so it *starts* at the
side's `BL` corner before assigning `BL, BR, TR, TL` around it.

### 4.4 Worked check

Two anchors, read straight off the tables:

- **Tile `(0.375, 0.25)` is the `+Y` side.** Its corners are the four with
  `y = +off`: sign-bit corners `2, 3, 6, 7`. The `+Y` row pins `BL = 2`,
  `BR = 3`, `TR = 7`, `TL = 6`, so corner 2 = `(-off, +off, -off)` lands at
  the tile's bottom-left `(0.375, 0.25)`, corner 3 at `(0.625, 0.25)`,
  corner 7 at `(0.625, 0.50)`, corner 6 at `(0.375, 0.50)`.

- **The `-Z` side is the left flank, with corner 0 at its top-left.** Its
  corners are the four with `z = -off`: `0, 2, 4, 6`. The `-Z` row pins
  `BL = 2`, `BR = 6`, `TR = 4`, `TL = 0`, so on the `(0.125, 0.50)` tile
  corner 2 is bottom-left, corner 6 bottom-right, corner 4 top-right, and
  corner 0 = `(-off, -off, -off)` is the **top-left** corner `(0.125, 0.75)`.
  If the four loops of this face are read in a canonical cycle that starts at
  the lowest-numbered corner (`0 → 2 → 6 → 4`), the UVs read off in that order
  are `TL, BL, BR, TR` — corner 0's top-left first.

Both tiles share an *edge* in UV space with their neighbours, but the per-loop
values are independent, so a tile boundary is not a continuous UV seam in
general — this is a net, not a continuous atlas.

### 4.5 Implementing the keying

For each freshly built face, an implementation recovers the geometric side
from the sign bit its four corners share (all four have the same x bit → an
x-side, etc.; the bit's value gives the sign), looks the side up in the §4.2
and §4.3 tables to get the tile origin and the `BL` sign-bit corner, rotates
the face's loop cycle to begin at that corner, and assigns `BL, BR, TR, TL`.
Because every step is keyed on the corner sign bits and the side's outward
normal — quantities that are invariant under any valid build order — the
painted net matches regardless of the sequence the faces and loops were
created in.

---

## 5. Algorithm, end to end

```rust
fn create_cube(mesh: &mut Mesh, params: CreateCubeParams) -> [Vertex; 8] {
    // Half-extent. `size == 0` is the ONLY value steered to the unit cube
    // (§7); every other size, positive or negative, is used directly. A
    // single conditional expression, not a place-then-overwrite step.
    let half = if params.size == 0.0 { 0.5 } else { params.size / 2.0 };

    // A corner's index IS its three sign bits: bit 2 -> x, bit 1 -> y,
    // bit 0 -> z, a set bit meaning +half (§2.1). Build all eight directly
    // from their index, transforming each as it is created (§2.2). `verts[i]`
    // is the corner reported as `verts.out[i]`.
    let signed = |bit_set: bool| if bit_set { half } else { -half };
    let place = |i: usize| {
        let local = vec3(signed(i & 0b100 != 0),   // x bit
                         signed(i & 0b010 != 0),    // y bit
                         signed(i & 0b001 != 0));   // z bit
        mesh.vertex_create(params.matrix.transform_point(local), None)
    };
    let verts: [Vertex; 8] = array_from_index(place);

    // One outward quad per axis-aligned side, built straight from the §3
    // winding rule instead of a stored face table. For each (axis, sign)
    // side: the outward normal fixes a right-handed in-plane pair (u, v) with
    // u × v = n; walking (-u,-v),(+u,-v),(+u,+v),(-u,+v) names four corner
    // indices whose shared cube edges are reused, never duplicated (§3).
    for side in Side::all_six() {                  // ±x, ±y, ±z
        let (u, v) = side.inplane_basis();         // right-handed: u × v = n
        let quad = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            .map(|(su, sv)| verts[side.corner_index(u, su, v, sv)]);
        mesh.face_create_verts(&quad, /*reuse_edges=*/ true);
    }

    // Optional cube-cross UV net, if a UV layer exists (§4).
    if params.calc_uvs {
        if let Some(uv) = mesh.loop_uv_layer() {
            paint_cube_cross_uvs(mesh, uv);
        }
    }

    // Face normals are computed for the new faces; selection flush is the
    // wrapper's post-pass, not part of the bare primitive (§1).
    verts
}
```

Here `Side::all_six()` enumerates the six `(axis, sign)` sides, `inplane_basis`
returns the right-handed `(u, v)` for that side (so `u × v` is the outward
normal), and `corner_index` composes the three sign bits — the side's fixed
sign on its own axis, and the requested `±u` / `±v` signs on the other two —
into the §2.1 corner index. The corner placement reads each index's bits
directly rather than nesting three sign loops, and the faces fall out of the
winding rule rather than a literal table, so neither step is tied to a fixed
enumeration order.

The operator introduces no Euler operator beyond the element-create and
face-create primitives it composes — there is no split, join, or dissolve.
Every face is built fresh from already-existing vertices via the
edge-reusing create primitive, so the only cycle bookkeeping is the standard
"wire a new face into its loops' radial and disk cycles" that face-create
performs ([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion",
`BM_face_create_verts`).

---

## 6. Element-count delta

Create-cube always adds exactly:

```
ΔV = 8
ΔE = 12
ΔF = 6
ΔLoops = 24      // every face is a quad: 6 * 4
```

regardless of `size`, `matrix`, or `calc_uvs` (the UV pass writes loop
attributes, it adds no elements). These satisfy the closed-shell Euler
relation `V − E + F = 2` (Euler characteristic of a sphere — the cube is a
genus-zero closed surface), in contrast to create-grid's open sheet which
gives `V − E + F = 1`. The deltas are *additive* over the prior mesh:
create-cube never removes or modifies an existing element, so the post-op
totals are the pre-op totals plus the above.

---

## 7. Edge cases

- **`size = 0` — a unit cube, NOT a collapsed point.** This is the headline
  divergence from create-grid. When `size` is exactly `0` the half-extent
  `off = size / 2` would be `0`, which is replaced by `off = 0.5`. The
  result is a default cube spanning `[-0.5, +0.5]` per axis — the same
  geometry a `size = 1` call produces. Create-cube therefore has **no
  degenerate / collapsed output**: a zero size silently means "give me the
  unit cube". (Create-grid, by contrast, builds a fully-collapsed coincident
  patch at `size = 0`, [`CREATE_GRID.md`](CREATE_GRID.md) §7 — the two
  primitives make opposite choices, so a parity implementation must not
  copy the grid's collapse behaviour here.)

- **Negative `size`.** A negative `size` gives a negative `off`, which flips
  the sign of every corner coordinate — equivalent to mirroring the cube
  through the origin in all three axes (a point reflection). The corner
  *labelling* (§2.1) still follows the sign-bit scheme, so corner `i = 0`
  now sits at `(+|off|, +|off|, +|off|)` rather than the negative octant.
  The topology and the per-face winding *order* are unchanged; only the
  geometric facing is inverted (an odd number of axis mirrors flips
  handedness). The only `off` value that triggers the override is exactly
  `0`; any non-zero `size`, positive or negative, is used as-is.

- **`calc_uvs` set but no UV layer present.** The UV pass is skipped
  entirely — the flag does not cause a layer to be created. The result is
  the same topology as `calc_uvs = false`. UVs appear only when both the
  flag is set *and* a per-loop 2-float layer already exists (§4).

- **Non-empty mesh.** Create-cube appends to whatever geometry exists and
  never clears it; the prior geometry is untouched and the cube is a
  disjoint island unless it happens to be geometrically coincident with
  existing verts (which it still does not merge into).

- **Mirror / non-uniform transform.** A `matrix` with negative determinant
  mirrors the shell — the *visible* facing of every side flips — but the
  corner-visit winding order (§3) is fixed by construction and is what an
  orientation-sensitive comparison checks. Non-uniform scale and shear are
  honoured per-corner; the box becomes a parallelepiped but the topology and
  winding are unchanged.

- **No failure mode.** As with create-vert and create-grid, there is no
  precondition a caller can violate. Any finite `size` (including `0`,
  which maps to the unit cube) and any finite matrix produce a valid cube.

---

## 8. Equivalence and testing

Two create-cube implementations are compatible if, for matching parameters,
the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)**. The observable contract:

- **Topology / counts** — the exact `ΔV = 8 / ΔE = 12 / ΔF = 6 / ΔLoops = 24`
  of §6, and the connectivity: a closed manifold shell, every edge shared by
  exactly two quads (radial-count 2, no boundary edge), every face a 4-gon.
  A topology-only canonical form captures all of this directly — the
  headline effect of create-cube (a watertight six-quad box) is fully
  visible to it. A regression that built six disjoint quads would diverge on
  edge count (24 vs 12) and on the presence of boundary edges.

- **Positions** — each corner at its transformed `(±off, ±off, ±off)`
  position (§2), within the comparison's position quantisation. Because the
  canonical form buckets vertices by position, the `size`/`matrix`
  interaction (and the `size = 0 → off = 0.5` override) is pinned by the
  position comparison.

- **Winding** — every face wound outward in local space (§3). An
  orientation-sensitive comparison pins this; a mirror transform that flips
  facing without changing corner order is the case that distinguishes
  "winding order of the corner sequence" (invariant) from "geometric facing"
  (transform-dependent).

- **UVs (when `calc_uvs`)** — the cube-cross net of §4. This axis is **only**
  captured if the canonical form captures the per-loop UV layer. A
  topology-only form does **not** see UVs, so a UV-decorated scaffold must
  use a layer-aware canonical form (`from_*_with_layers`) — or an explicit
  per-loop read-back — for the UV assignment to participate in the equality
  (the same canonical-coverage caveat as create-grid's `calc_uvs` axis,
  [`CREATE_GRID.md`](CREATE_GRID.md) §8, and the create-vert customdata
  axis, [`CREATE_VERT.md`](CREATE_VERT.md) §5.1).

- **`verts.out` order** — the corner-creation order of §2.1 (x outermost, z
  innermost; corner `i` = the binary sign pattern). This is *not* captured by
  an isomorphism comparison (which is order-free); pinning the slot order
  needs an explicit index-by-index check of the reported vertex buffer
  against the expected sign-pattern sequence.

### 8.1 Strong A/B cases

- **Default unit cube (headline).** Build a cube with `size = 2`
  (`off = 1`, corners at `±1`) on an empty mesh and compare topology: eight
  verts, twelve edges, six quads, closed manifold, outward winding. The
  minimal pin of "a watertight six-quad box of the right extent".

- **`size` full-edge-length scaling.** Build cubes at two distinct sizes
  (e.g. `size = 2` and `size = 5`) and compare positions: corners at
  `±size/2`. Pins the §1 full-edge-length convention (a regression treating
  `size` as a half-extent like create-grid would place corners at the wrong
  radius).

- **`size = 0` → unit cube (divergence pin).** Build a cube with `size = 0`
  and compare against an explicit `size = 1` build: identical results
  (corners at `±0.5`). Pins the §7 override — a regression that collapsed the
  cube to a point (copying create-grid's `size = 0` behaviour) would diverge
  on vertex positions and on the coincident-vertex refinement.

- **Transform applied.** Build a cube with a non-identity `matrix`
  (translate + rotate, or non-uniform scale) and compare positions: every
  corner at its transformed box position. Pins the §2.2 per-corner transform.

- **Append onto a populated mesh (additive contract).** Build a cube on a
  mesh that already carries an unrelated island (e.g. an existing quad off to
  the side), and compare topology: the result is the prior island **plus**
  the fresh cube, the prior geometry untouched and the cube a disjoint
  island. Post-op counts are the pre-op counts plus the §6 deltas — no merge
  into the prior verts even where positions are near. Mirrors the create-grid
  additive precedent ([`CREATE_GRID.md`](CREATE_GRID.md) §8.1).

- **`calc_uvs` cross-net (documented, layer-aware).** With a per-loop UV
  layer registered on the mesh, build a cube with `calc_uvs = true` and
  compare a layer-aware canonical form: the cube-cross net lands on both
  sides. Pinned only when the canonical form captures the UV layer (§8);
  listed as the natural UV-axis follow-up.

---

## 9. Relationship to neighbouring operators

- **[`CREATE_GRID.md`](CREATE_GRID.md)** is the flat-sheet member of the same
  constructive family and the closest sibling. Both lay out a fixed lattice
  of corners, transform each by a matrix at creation, build quads with
  consistent winding via the edge-reusing face-create primitive, and offer an
  optional default UV unwrap. (Create-cube's net is keyed on **geometric**
  side / corner identity, not on build order — §4.1.) Create-cube differs in
  three ways worth keeping straight: its `size` is a *full* edge length (not a
  half-extent); it has *no* segment parameter (always 8 verts / 6 quads); and
  its `size = 0` case yields the *unit cube* rather than a collapsed patch
  (§7). Its result is a *closed* shell (`V − E + F = 2`) where create-grid's
  is an *open* sheet (`V − E + F = 1`).

- **[`CREATE_VERT.md`](CREATE_VERT.md)** is the single-element member of the
  family; create-cube shares its no-example, no-de-duplication element-create
  discipline and the output-slot / selection-flush boundary convention.

- **The other primitive constructors** (circle, cone, sphere) follow the same
  shape — lay out a parameterised set of vertices, transform by a matrix,
  connect faces with consistent outward winding, optionally compute a default
  UV unwrap keyed on the build order. Create-cube is the simplest *closed
  solid* constructor and the clearest example of the "sign-bit corner layout +
  generative outward-winding rule + edge-reuse = watertight shell" pattern.

- **The face-create primitive**
  ([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion",
  `BM_face_create_verts`) is the shared kernel each of the six faces is built
  through; its find-or-mint-perimeter-edge behaviour is what fuses the sides
  into one watertight shell rather than a heap of separate quads (§3).
  Create-cube performs **no** face split, join, or other Euler surgery — it
  only *creates* faces, so the relevant API is the creation primitive, not the
  cycle-relinking Euler operators.
