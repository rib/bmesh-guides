# Create Circle

This document describes the **create-circle** operation: BMesh's primitive
constructor that lays down a regular `segments`-gon — a ring of evenly spaced
vertices on a circle in the local `z = 0` plane, optionally filled with a cap
face, optionally transformed by a 4×4 matrix, and optionally given a default
radial UV unwrap. It is the round, flat member of the same constructive family
as the rectangular [`CREATE_GRID.md`](CREATE_GRID.md) and the solid
[`CREATE_CUBE.md`](CREATE_CUBE.md): where create-grid lays a rectangular
lattice and create-cube a closed box, create-circle lays a single regular
polygon (a disc when capped, a wire loop when not).

Create-circle is **purely constructive**. It reads no existing geometry, has
no preconditions on the mesh it is invoked on, performs no walk and no surgery
on prior elements, and never fails on valid input. Its entire body is "place
`segments` vertices around a circle, close them into a ring of edges, and
(optionally) fill the ring with a face — either an n-gon or a triangle fan".

The operator produces a fresh polygon **added to** whatever the mesh already
holds — it does not clear the mesh first. Calling it on a non-empty mesh leaves
the prior geometry untouched and appends the circle as a disjoint island, never
merging into existing verts (the same no-de-duplication discipline as
[`CREATE_VERT.md`](CREATE_VERT.md) §4, [`CREATE_GRID.md`](CREATE_GRID.md) intro,
and [`CREATE_CUBE.md`](CREATE_CUBE.md) intro).

---

## 1. Parameters

| Parameter | Type | Meaning |
|---|---|---|
| `segments` | int | The **number of vertices** on the ring — equivalently the number of sides of the polygon. A `segments` of `0` makes the operator a **no-op** (it returns having built nothing, §7); there is **no** clamp-to-minimum at the kernel level (unlike create-grid, which clamps segment counts up to 1, [`CREATE_GRID.md`](CREATE_GRID.md) §7). Values of `1` or `2` are accepted but produce degenerate output (§7); the editor-facing add-operator clamps `segments` to a sensible minimum of `3`, but the bare primitive does not. |
| `radius` | float | The **radius** of the circle before transform — the distance from the local origin to each ring vertex. The untransformed ring lies on the circle of radius `radius` in the `z = 0` plane, centred on the local origin (§2). This is a *radius*, not a diameter: the editor-facing add-operator historically presents the size as a **diameter** (or a radius, depending on the UI preference), but at the kernel/BMOP level the parameter is the radius, and `diameter = 2 · radius`. A `radius` of `0` collapses every ring vertex onto the centre (§7). |
| `cap_ends` | bool | When set, the ring is **filled** with a cap face (a disc); when unset, only the ring of vertices and edges is built (an open wire loop, no face — §3). |
| `cap_tris` | bool | Only meaningful when `cap_ends` is set. When set, the cap is a **triangle fan** from a central vertex to each ring edge (`segments` triangles); when unset, the cap is a single **n-gon** spanning the whole ring (§3). Ignored entirely when `cap_ends` is unset. |
| `matrix` | 4×4 matrix | An affine transform applied to **every** vertex position (the centre, when present, and every ring vertex) after it is placed at its local circle position (§2.2). The identity matrix leaves the circle flat in the xy-plane centred on the origin; a rotation/translation/scale matrix orients and places it arbitrarily. This is the only mechanism the operator offers for positioning. |
| `calc_uvs` | bool | When set **and** the mesh carries a per-loop UV (2-component float) customdata layer **and** the ring is capped (`cap_ends`), populate that layer with a default radial unwrap (§4). When unset, when no such layer exists, or when the ring is uncapped, no UVs are written. |

The operator emits one output slot:

| Output slot | Type | Meaning |
|---|---|---|
| `verts.out` | a vertex element buffer | **Every** vertex the operator created — the `segments` ring vertices, plus the central vertex when `cap_ends` **and** `cap_tris` are both set and the cap survives as a fan (§3). The created edges and faces are *not* surfaced in an output slot; a caller that wants them iterates the verts' incidence or the mesh's new geometry. |

Like the other primitive constructors, create-circle carries the framework's
"calculate normals" and "flush selection" run flags: after the bare topology is
built the new faces' normals are computed, and the editor-facing wrapper flushes
the new geometry into the mesh selection. Neither is part of the topological
contract — a parity oracle calling the bare primitive sees the ring (and cap,
when requested) with computed normals and the verts reported in `verts.out`;
whether they end up *selected* is the wrapper's post-pass, the same boundary
distinction drawn for create-vert ([`CREATE_VERT.md`](CREATE_VERT.md) §2.3),
create-grid ([`CREATE_GRID.md`](CREATE_GRID.md) §1), and create-cube
([`CREATE_CUBE.md`](CREATE_CUBE.md) §1).

---

## 2. Vertex layout

### 2.1 The ring

Let `n = segments`. The `n` ring vertices are placed at evenly spaced angles
around the circle of radius `r = radius` in the `z = 0` plane. Vertex `a`
(for `0 ≤ a < n`) sits at angle `θ_a = 2π · a / n`, at the local position:

```
local.x = -r · sin(θ_a)
local.y =  r · cos(θ_a)
local.z = 0
```

So vertex `0` sits at `(0, +r, 0)` (the top of the circle, on the `+y` axis),
and as `a` increases the ring is traced **counter-clockwise** as seen from the
`+z` side (vertex `1`, for a four-segment circle, lands on the `-x` axis). The
sign convention on `x` — the negation in `local.x` — is exactly what makes the
traversal counter-clockwise from `+z`, so that when the ring is capped the cap
face's right-hand-rule normal points toward `+z` (§3). An implementation is
free to choose any equivalent parametrisation that places `n` evenly spaced
points on the radius-`r` circle wound counter-clockwise from `+z`; the precise
assignment of `sin`/`cos` to `x`/`y` is not itself observable beyond the
resulting positions and winding.

The angle is taken from the **exact fraction** `a / n` of a full turn, so the
cardinal points (e.g. `a = 0`, and `a = n/4`, `n/2`, `3n/4` when those are
integers) land on the axes exactly rather than carrying floating-point drift —
a numerical nicety that the position comparison's quantisation absorbs anyway
(§8).

```
            a=0  (0, +r)
              ●
       ●            ●
   a=1                a=n-1
     ●                ●          (example: n = 8; centre ● present only
       ●            ●             when cap_ends && cap_tris, §3)
              ●
           (0, -r)
```

### 2.2 The optional centre vertex

When `cap_ends` is set, a single **centre vertex** is created at the local
origin `(0, 0, 0)` (transformed by `matrix` like every other vertex). It is the
apex the triangle fan radiates from (§3). When the cap is instead built as an
n-gon (`cap_ends` set but `cap_tris` unset), this centre vertex is created
during construction but does **not** survive into the final mesh — the n-gon
build dissolves it away (§3), so an n-gon circle has only the `n` ring vertices.
When `cap_ends` is unset, no centre vertex is created at all.

### 2.3 Transform

After a vertex's local position is computed (whether ring vertex or centre), the
4×4 `matrix` parameter is applied to it (treating the position as a point, i.e.
with an implied homogeneous `w = 1`, so the matrix's translation column takes
effect). The transformed position is what the vertex is created with; the local
position is never stored. With the identity matrix the circle stays flat in the
xy-plane centred on the origin. The transform is applied **per vertex at
creation time** — there is no separate "place the whole circle" step — so any
affine map (including non-uniform scale, shear, and mirror) is honoured exactly.

Note the interaction with `radius`: `radius` scales the local ring and the
`matrix` scales/orients it again, so the final extent is the product of the two.
Setting `radius = 1` and encoding the desired size in the matrix, or setting the
matrix to identity and using `radius` for a uniform circle, are both valid and
equivalent ways to reach a given circle.

---

## 3. Edge and face construction

Construction proceeds in one pass around the ring, and the cap (if any) is
either built directly as a fan or post-processed into an n-gon.

**The ring.** As each ring vertex `a` is created, an edge is added joining it to
the previous ring vertex `a − 1` (for `a ≥ 1`). After the last ring vertex, a
final **closing edge** joins the last vertex back to the first, completing the
`n`-edge cycle. With `cap_ends` unset the operator stops here: the result is a
bare wire loop of `n` vertices and `n` edges, no face (a closed polygon outline,
each edge a boundary/wire edge with no incident face).

**The fan cap.** When `cap_ends` is set, as each new ring edge `(a−1, a)` is
formed the operator also creates a **triangle** spanning the centre vertex and
that edge — `(centre, vertex a−1, vertex a)`. After the closing edge is added, a
final triangle closes the fan: `(centre, last vertex, first vertex)`. The result
is a triangle fan of `n` triangles sharing the centre apex, every ring edge
carried as the base of exactly one triangle, every spoke edge (centre to ring)
shared by two adjacent triangles. The fan is wound consistently — because the
ring is traced counter-clockwise from `+z` (§2.1), every triangle `(centre,
a−1, a)` winds counter-clockwise too, giving the whole disc a `+z` normal.

**The n-gon cap.** When `cap_ends` is set but `cap_tris` is **unset**, the
operator first builds the triangle fan exactly as above, then **dissolves** the
fan into a single face: the shared spoke edges between adjacent fan triangles
are removed, merging the `n` triangles into one `n`-gon spanning the ring (the
dissolve-faces operation, [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md), whose
region-merge semantics are summarised here). The interior
centre vertex, now surrounded by no surviving edges, is removed by the dissolve
as well (§2.2). The final n-gon has only the `n` ring vertices, the `n` ring
edges, and one `n`-gon face wound counter-clockwise (`+z` normal) — no centre
vertex, no spoke edges. Building the cap as a fan first and dissolving it,
rather than minting the n-gon directly, is the operator's chosen route; an
implementation may build the n-gon directly from the ring as long as the result
is the same single counter-clockwise face (the equivalence check is order-free,
§8).

Faces are built with the standard face-create primitive
([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion"); the ring edges
minted during the sweep are reused by the cap rather than duplicated, so a
capped circle is a single connected component (the cap shares its boundary with
the ring), not a ring plus a disjoint face.

---

## 4. UV population (`calc_uvs`)

When `calc_uvs` is set, the ring is capped (`cap_ends`), **and** the mesh has a
per-loop 2-component float customdata layer (the active UV layer), the operator
paints a default **radial** unwrap across the cap. If there is no such layer, or
the ring is uncapped, `calc_uvs` is silently a no-op — the flag alone does not
create a layer, and an uncapped circle has no loops to carry UVs.

The unwrap maps the circle onto the UV unit square so that the circle's centre
lands at UV `(0.5, 0.5)` and its rim traces the inscribed circle of radius `0.5`.
Concretely, for each cap loop the operator takes the loop's vertex position,
maps it **back** through the inverse of `matrix` into the untransformed local
`z = 0` plane, and assigns:

```
uv.u = 0.5 + (0.5 / radius) · local.x
uv.v = 0.5 + (0.5 / radius) · local.y
```

So a ring vertex at local `(±radius, 0)` lands at UV `u ∈ {0, 1}`, one at
`(0, ±radius)` at UV `v ∈ {0, 1}`, and the centre (for a fan cap) at
`(0.5, 0.5)`. The unwrap is therefore the orthographic top-down projection of
the circle, normalised to the unit square — independent of how `matrix` orients
the circle in space, because the inverse transform undoes the orientation first.
The UVs are written **per loop** (per face-corner). For an n-gon cap every loop
of the single face is painted; for a fan cap every loop of every triangle is
painted, so the shared spoke and centre corners carry consistent values from
each incident triangle.

**The unwrap is purely position-keyed and therefore order-free.** Each loop's UV
is a *pure function of that loop's own vertex position* — the same vertex run
through the same inverse transform and the same formula yields the same UV no
matter which face the loop belongs to, which corner of that face it is, or in
what order the faces and loops were emitted. There is **no** per-face counter, no
within-face loop-start dependence, and no face→tile assignment of the kind a
grid unwrap carries — unlike, say, the lattice unwrap of
[`CREATE_GRID.md`](CREATE_GRID.md) §4 (where each face's UV tile is keyed on its
`face_index` in the row-major build order, so the UV a corner gets depends on
*which* cell its face is), the circle unwrap reads
nothing but `inv_matrix · vertex_position`. Two consequences for an implementor:
(1) any two loops that share a vertex necessarily receive **identical** UVs, so
the centre apex of a fan (all `n` of its corners) lands at exactly `(0.5, 0.5)`
and each ring vertex's corners agree across the triangles that meet there,
automatically — no explicit "make the shared corners consistent" step is needed;
(2) the painting may be done at any point after the cap geometry exists and
against any cap representation. The reference operator paints the **fan** faces
and only afterwards dissolves them into the n-gon (§3) for the `cap_tris = false`
path, but because every surviving boundary loop keeps the UV its ring vertex
dictates, the dissolved n-gon ends up identically painted as if its loops had
been painted directly. An implementation that builds the n-gon directly and
paints each of its loops by vertex position reaches the same result; the
fan-then-dissolve ordering is an implementation detail the position-keyed formula
makes invisible.

Note the doubly-degenerate corner: when `radius = 0` (§7) **and** the ring is
capped **and** `calc_uvs` is set, the `0.5 / radius` scale factor above divides
by zero. The collapsed-ring positions are all `(0, 0)` in local space, so the
component being scaled is zero too — the unwrap is an indeterminate `0 · ∞`.
The result depends on the *evaluation order*. The reference operator computes
the scale `0.5 / radius` as a standalone quantity **first** — which under IEEE
float is `+∞` (a division by zero, not a trap) — and only then forms
`0.5 + scale · local.x` with `local.x = 0`. That evaluates to
`0.5 + (∞ · 0) = 0.5 + NaN = NaN`, so the reference operator's actual output at
`radius = 0` is **`NaN`** on both UV components, not `0.5`. An implementation
that instead folds the division into the multiply (e.g. computing
`0.5 + 0.5 · local.x / radius`, i.e. `0.5 + 0.5 · 0 / 0`) would land on the same
`NaN`, while one that special-cases the collapse could legitimately emit `0.5`.
This is the one input that makes the UV formula ill-defined; the topology is
still built in full (§7), only the cap UVs are meaningless. A parity
implementation need not pin the `NaN` value (matching it is not required for a
topology-or-position comparison, and a UV-aware comparison should treat the
collapsed case as don't-care), but it must not crash on it.

---

## 5. Algorithm, end to end

```rust
fn create_circle(mesh: &mut Mesh, params: CreateCircleParams) -> Vec<Vertex> {
    let n = params.segments;
    if n == 0 {
        return Vec::new(); // no-op: nothing is built (§1, §7)
    }
    let r = params.radius;

    // Optional centre apex at the transformed local origin (§2.2).
    let centre = if params.cap_ends {
        Some(mesh.vertex_create(params.matrix.transform_point(vec3(0.0, 0.0, 0.0)), None))
    } else {
        None
    };

    // Ring vertices, evenly spaced and wound CCW from +z (§2.1), each
    // transformed at creation (§2.3). Ring edges + optional fan triangles
    // are wired as the sweep proceeds (§3).
    let mut ring = Vec::with_capacity(n);
    for a in 0..n {
        let theta = std::f32::consts::TAU * (a as f32) / (n as f32);
        let local = vec3(-r * theta.sin(), r * theta.cos(), 0.0);
        let v = mesh.vertex_create(params.matrix.transform_point(local), None);
        if let Some(&prev) = ring.last() {
            mesh.edge_create(prev, v);
            if let Some(c) = centre {
                mesh.face_create_verts(&[c, prev, v], /*reuse_edges=*/ true);
            }
        }
        ring.push(v);
    }

    // Close the ring, and close the fan (§3).
    mesh.edge_create(*ring.last().unwrap(), ring[0]);
    if let Some(c) = centre {
        mesh.face_create_verts(&[c, *ring.last().unwrap(), ring[0]], true);
    }

    // Optional radial UV unwrap on the cap, if a UV layer exists (§4).
    if params.cap_ends && params.calc_uvs {
        if let Some(uv) = mesh.loop_uv_layer() {
            paint_circle_uvs(mesh, uv, &params.matrix, r);
        }
    }

    // n-gon cap = build the fan, then dissolve it into one face (§3). This
    // removes the spoke edges and the now-isolated centre vertex.
    if params.cap_ends && !params.cap_tris {
        mesh.dissolve_faces(/* the freshly-created fan faces */);
    }

    // Face normals are computed for the new faces; selection flush is the
    // wrapper's post-pass, not part of the bare primitive (§1).
    //
    // `verts.out` reports the centre first (when it survives — fan cap) then
    // the ring in creation order (§1, §8): prepend the surviving centre so the
    // returned buffer is self-consistent with §1/§8 (centre leads the ring).
    match centre {
        Some(c) if params.cap_tris => std::iter::once(c).chain(ring).collect(),
        _ => ring, // n-gon cap dissolved its centre; uncapped never had one
    }
}
```

The operator introduces no Euler operator beyond the element-create and
face-create primitives it composes for the ring and fan; the n-gon path then
runs **dissolve-faces** to merge the fan into one face. There is no split or
join. The fan faces are built fresh from already-existing vertices via the
face-create primitive, so the only cycle bookkeeping during the sweep is the
standard "wire a new face into its loops' radial and disk cycles"
([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion"); the n-gon path
additionally performs the region-merge surgery of dissolve-faces.

---

## 6. Element-count delta

Create-circle's count delta depends on `segments` (`n`) and the two cap flags:

**Uncapped (`cap_ends = false`)** — a bare wire loop:

```
ΔV = n
ΔE = n
ΔF = 0
ΔLoops = 0
```

**Capped n-gon (`cap_ends = true`, `cap_tris = false`)** — a single `n`-gon:

```
ΔV = n
ΔE = n
ΔF = 1
ΔLoops = n
```

**Capped triangle fan (`cap_ends = true`, `cap_tris = true`)** — `n` triangles
around a centre apex:

```
ΔV = n + 1            // n ring + 1 centre
ΔE = 2·n              // n ring edges + n spoke edges
ΔF = n                // n fan triangles
ΔLoops = 3·n          // every face is a triangle
```

The two capped forms each satisfy the disc-topology Euler relation
`V − E + F = 1` (a simply-connected filled disc): the n-gon gives
`n − n + 1 = 1`, the fan gives `(n+1) − 2n + n = 1`. The uncapped loop gives
`V − E + F = n − n + 0 = 0` (a 1-cycle with no face). The deltas are *additive*
over the prior mesh: create-circle never removes or modifies an existing
element, so the post-op totals are the pre-op totals plus the above.

---

## 7. Edge cases

- **`segments = 0` — a no-op.** Unlike create-grid, which clamps segment counts
  up to a minimum of `1` ([`CREATE_GRID.md`](CREATE_GRID.md) §7), create-circle
  with `segments = 0` builds **nothing** and returns immediately — no vertices,
  no edges, no centre. A parity implementation must reproduce the no-op, not
  clamp up to a triangle.

- **`segments = 1` or `2` — degenerate.** The bare primitive does **not** clamp
  to a minimum of `3`. With `segments = 1` there is a single vertex and the
  closing edge degenerates (a self-edge from the vertex to itself); with
  `segments = 2` there are two vertices and the forward plus closing edges form
  a doubled edge between them, and any cap is a degenerate zero-area sliver.
  These are accepted but ill-formed; the editor-facing add-operator clamps
  `segments` to `≥ 3` before invoking the primitive, so well-formed callers
  never hit them. A parity implementation should match the bare primitive's
  permissive behaviour (build the degenerate output) rather than erroring, and
  leave the `≥ 3` clamp to the editor layer.

- **`radius = 0` — a fully collapsed ring.** With a zero radius every ring
  vertex lands on the local origin, coincident with the centre (when capped).
  The topology is still built in full (correct vertex *count*, correct edge and
  face counts, correct connectivity) — the vertices are merely all coincident
  and the faces all zero-area. The operator does **not** de-duplicate the
  coincident verts (the create-vert no-merge contract,
  [`CREATE_VERT.md`](CREATE_VERT.md) §4), so the result is a degenerate but
  topologically complete circle, not a single point. This mirrors create-grid's
  `size = 0` collapse ([`CREATE_GRID.md`](CREATE_GRID.md) §7) — and contrasts
  with create-cube's `size = 0`, which is *overridden* to the unit cube rather
  than collapsing ([`CREATE_CUBE.md`](CREATE_CUBE.md) §7). Create-circle has no
  such override: a zero radius genuinely collapses.

- **Uncapped — no face, no UVs.** With `cap_ends` unset the result is a bare
  ring of vertices and edges with no face. `cap_tris` is ignored entirely, and
  `calc_uvs` is a no-op (there are no loops to paint). The ring edges are
  boundary/wire edges (no incident face).

- **`cap_tris` ignored when uncapped.** `cap_tris` only chooses between fan and
  n-gon *given* a cap; with `cap_ends` unset it has no effect.

- **`calc_uvs` set but no UV layer present (or uncapped).** The UV pass is
  skipped entirely — the flag does not cause a layer to be created, and an
  uncapped circle has no cap loops. The result is the same topology as
  `calc_uvs = false`. UVs appear only when the flag is set, the ring is capped,
  *and* a per-loop 2-float layer already exists (§4).

- **Non-empty mesh.** Create-circle appends to whatever geometry exists and
  never clears it; the prior geometry is untouched and the circle is a disjoint
  island unless it happens to be geometrically coincident with existing verts
  (which it still does not merge into).

- **Mirror / non-uniform transform.** A `matrix` with negative determinant
  mirrors the circle — the *visible* facing of the cap flips — but the
  corner-visit winding order (§3) is fixed by construction and is what an
  orientation-sensitive comparison checks. Non-uniform scale and shear are
  honoured per-vertex; the circle becomes an ellipse but the topology and
  winding are unchanged.

- **No failure mode (for `segments ≥ 1`).** As with the other constructors,
  there is no precondition a caller can violate. Any finite `radius` (including
  `0`, which collapses) and any finite matrix produce a valid circle;
  `segments = 0` is the one input that produces nothing at all.

---

## 8. Equivalence and testing

Two create-circle implementations are compatible if, for matching parameters,
the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)**. The observable contract:

- **Topology / counts** — the `ΔV / ΔE / ΔF / ΔLoops` of §6 for the relevant
  cap configuration, and the connectivity: an `n`-cycle of edges; for a fan cap,
  `n` triangles sharing a degree-`n` centre vertex; for an n-gon cap, a single
  `n`-gon whose boundary is the ring (no interior vertex); for an uncapped ring,
  no face at all. A topology-only canonical form captures all of this directly —
  the headline effect of create-circle (a regular polygon, filled or not, fan or
  n-gon) is fully visible to it. The fan-vs-n-gon distinction is a genuine
  topological divergence (a fan has `n+1` verts / `2n` edges / `n` faces; an
  n-gon has `n` verts / `n` edges / `1` face), so the canonical form pins
  `cap_tris` directly.

- **Positions** — each ring vertex at its transformed circle position (§2),
  within the comparison's position quantisation. Because the canonical form
  buckets vertices by position, the `radius`/`matrix` interaction (and the
  `radius = 0` collapse) is pinned by the position comparison.

- **Winding** — the cap (when present) wound counter-clockwise in local space
  (`+z` normal, §3). An orientation-sensitive comparison pins this; a mirror
  transform that flips facing without changing corner order is the case that
  distinguishes "winding order of the corner sequence" (invariant) from
  "geometric facing" (transform-dependent).

- **UVs (when `calc_uvs` and capped)** — the radial unwrap of §4. This axis is
  **only** captured if the canonical form captures the per-loop UV layer. A
  topology-only form does **not** see UVs, so a UV-decorated scaffold must use a
  layer-aware canonical form (`from_*_with_layers`) — or an explicit per-loop
  read-back — for the UV assignment to participate in the equality (the same
  canonical-coverage caveat as create-grid's `calc_uvs` axis,
  [`CREATE_GRID.md`](CREATE_GRID.md) §8, create-cube's cube-cross net,
  [`CREATE_CUBE.md`](CREATE_CUBE.md) §8, and the create-vert customdata axis,
  [`CREATE_VERT.md`](CREATE_VERT.md) §5.1).

- **`verts.out` order** — the ring-creation order of §2.1 (vertex `a` at angle
  `2π a / n`), with the centre vertex's slot position determined by its
  creation order (it is created first, before the ring, when present). This is
  *not* captured by an isomorphism comparison (which is order-free); pinning the
  slot order needs an explicit index-by-index check of the reported vertex
  buffer against the expected angular sequence, which in turn needs a
  slot-surfacing FFI extension (the same `verts.out` caveat as create-grid,
  [`CREATE_GRID.md`](CREATE_GRID.md) §8, and create-cube,
  [`CREATE_CUBE.md`](CREATE_CUBE.md) §8).

### 8.1 Strong A/B cases

- **Uncapped ring (headline).** Build an `n`-segment uncapped circle on an empty
  mesh and compare topology: `n` verts, `n` edges, zero faces — a bare closed
  loop. The minimal pin of "a regular polygon outline of the right vertex count".

- **n-gon cap.** Build a capped, non-tri circle and compare topology: `n` verts,
  `n` edges, one `n`-gon face, no interior vertex. Pins the `cap_ends = true,
  cap_tris = false` path (a regression that left the fan undissolved would
  diverge on vert/edge/face counts).

- **Triangle-fan cap (`cap_tris` contrast).** Build a capped, tri circle and
  compare topology: `n + 1` verts, `2n` edges, `n` triangles. Paired with the
  n-gon case, this pins `cap_tris` as a genuine topological switch — the two cap
  forms differ in every count, so the canonical form separates them without any
  attribute-layer machinery.

- **`radius` scaling.** Build circles at two distinct radii (e.g. `1` and `3`)
  and compare positions: ring at `±radius`. Pins the §1 radius convention.

- **`radius = 0` collapse.** Build a circle with `radius = 0` and compare
  topology: the full vertex/edge/face counts survive with every ring vertex
  coincident at the transformed origin (no de-duplication). Pins the §7 collapse
  (a regression that merged the coincident verts would diverge on count). Mirrors
  the create-grid `size = 0` precedent ([`CREATE_GRID.md`](CREATE_GRID.md) §8.1).

- **Transform applied.** Build a circle with a non-identity `matrix` (translate +
  rotate, or non-uniform scale) and compare positions: every vertex at its
  transformed circle position. Pins the §2.3 per-vertex transform.

- **Append onto a populated mesh (additive contract).** Build a circle on a mesh
  that already carries an unrelated island (e.g. an existing quad off to the
  side), and compare topology: the result is the prior island **plus** the fresh
  circle, the prior geometry untouched and the circle a disjoint island. Post-op
  counts are the pre-op counts plus the §6 deltas — no merge into the prior verts
  even where positions are near. Mirrors the create-grid and create-cube additive
  precedents ([`CREATE_GRID.md`](CREATE_GRID.md) §8.1,
  [`CREATE_CUBE.md`](CREATE_CUBE.md) §8.1).

- **`calc_uvs` radial net (documented, layer-aware).** With a per-loop UV layer
  registered on the mesh, build a capped circle with `calc_uvs = true` and
  compare a layer-aware canonical form: the radial unwrap lands on both sides.
  Pinned only when the canonical form captures the UV layer (§8); listed as the
  natural UV-axis follow-up.

---

## 9. Relationship to neighbouring operators

- **[`CREATE_GRID.md`](CREATE_GRID.md)** and
  **[`CREATE_CUBE.md`](CREATE_CUBE.md)** are the rectangular and box members of
  the same constructive family. All three lay out a parameterised set of
  vertices, transform each by a matrix at creation, build faces with consistent
  winding, and offer an optional default UV unwrap. Create-circle differs in
  three ways worth keeping straight: it is a *radial* layout (one ring, not a
  lattice); its fill is *optional* and comes in two topological flavours (n-gon
  vs fan, via `cap_tris`); and its `segments = 0` case is a *no-op*, not a clamp
  (create-grid) and not an override (create-cube).

- **[`CREATE_VERT.md`](CREATE_VERT.md)** is the single-element member of the
  family; create-circle shares its no-example, no-de-duplication element-create
  discipline and the output-slot / selection-flush boundary convention.

- **The other round constructors** (cone, uv-sphere) elaborate on create-circle:
  the cone is, in effect, two circles (rings of possibly different radii) joined
  by a side wall, and reuses the same ring layout, the same counter-clockwise
  winding choice, and the same optional cap. Create-circle is the simplest round
  constructor and the clearest example of the "evenly-spaced ring + optional
  fan-or-n-gon cap" pattern the curved constructors build on.

- **The face-create primitive**
  ([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion") builds the fan
  triangles (or the n-gon), and the **dissolve-faces** region-merge turns the fan
  into an n-gon for the `cap_tris = false` path (§3) — the one place
  create-circle performs Euler surgery beyond bare creation, distinguishing it
  from create-grid and create-cube, which only *create* faces.
</content>
</invoke>
