# Create UV-Sphere

This document describes the **create-uvsphere** operation: BMesh's primitive
constructor that lays down a **longitude/latitude sphere** — a stack of constant-
latitude rings, each carrying the same number of evenly spaced vertices, joined
into quad bands between adjacent rings and closed off by a **triangle fan at each
pole**. It is the round, *closed* member of the constructive family whose
single-ring member is [`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) and whose two-ring
member is [`CREATE_CONE.md`](CREATE_CONE.md): where create-cone lays exactly two
latitude rings joined by one wall, create-uvsphere lays a whole **stack** of
latitude rings — `v_segments − 1` of them between the two poles — joined by a
wall of quad bands, with the topmost and bottommost rings shrinking to a single
**pole apex** apiece (the sphere's two triangle-fan caps).

Create-uvsphere is **purely constructive**. It reads no existing geometry, has no
preconditions on the mesh it is invoked on, performs no walk on prior elements,
and never fails on valid input. As with the other primitive constructors it
**appends** the new geometry to whatever the mesh already holds (it does not clear
the mesh first), and never merges into existing vertices — the same
no-de-duplication discipline as [`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) intro and
[`CREATE_VERT.md`](CREATE_VERT.md) §4. (Its *internal* construction does use a
vertex-merge pass, but only over the vertices it created itself, §3.)

Read [`CREATE_CONE.md`](CREATE_CONE.md) first: create-uvsphere reuses the
latitude-ring idea almost verbatim — the same `(+sin, +cos)` clockwise-from-`+z`
longitude convention (§2.1), the same per-vertex `matrix` transform, the same
outward winding discipline, and the same pole-apex collapse that turns a band of
quads into a fan of triangles. This document focuses on what create-uvsphere
*adds*: the **stack** of many rings (not just two), the **two** pole fans (one at
each end, where create-cone collapses an end only when its radius is `0`), the
two-axis `u_segments × v_segments` parametrisation, the **clamp-to-minimum** of
the segment counts (a genuine divergence from create-cone's `segments = 0` no-op,
§1, §7), and the equirectangular `calc_uvs` unwrap (§4).

---

## 1. Parameters

| Parameter | Type | Meaning |
|---|---|---|
| `u_segments` | int | The **number of longitude segments** — the count of vertices in each constant-latitude ring, equivalently the number of meridian "columns" sweeping around the pole axis. **Clamped to a minimum of `1`**: a `u_segments` of `0` (or negative) is treated as `1`, *not* as a no-op (§7). This is a deliberate divergence from create-cone, whose `segments = 0` builds nothing. Values of `1` or `2` are accepted but produce degenerate output (§7). The well-formed minimum is `3`. |
| `v_segments` | int | The **number of latitude segments** — the count of bands stacked along a meridian from the north pole to the south pole. The meridian carries `v_segments + 1` vertices (north pole, `v_segments − 1` interior ring vertices, south pole), so there are `v_segments − 1` interior latitude rings. **Clamped to a minimum of `1`** exactly as `u_segments` is. The well-formed minimum is `2` (one interior ring at the equator — a bicone of two pole fans, §7). |
| `radius` | float | The **sphere radius** — every generated vertex lands at distance `radius` from the local origin (before `matrix`). A `radius` of `0` collapses the whole sphere to the origin without de-duplicating the lattice (§7), the same way create-circle's `radius = 0` collapses its ring. (Blender's *editor* historically labels this property "Diameter"/"Size", but the kernel slot is `radius` and places vertices at distance `radius`; document and pin the radius semantics.) |
| `matrix` | 4×4 matrix | An affine transform applied to **every** generated vertex after the sphere is built and merged (§2.3). The identity matrix leaves the sphere centred on the origin with its pole axis along `z`. Unlike create-cone — which transforms each vertex *at creation* — create-uvsphere applies `matrix` in one final pass over all of its vertices (§3, §5); the observable result is identical (every vertex at its transformed local position). |
| `calc_uvs` | bool | When set **and** the mesh carries an active per-loop 2-component float (UV) customdata layer, populate that layer with a default **equirectangular** unwrap (§4): longitude → `u`, latitude → `v`. When unset, or when no such layer exists, no UVs are written (the flag never creates a layer). |

The operator emits one output slot:

| Output slot | Type | Meaning |
|---|---|---|
| `verts.out` | a vertex element buffer | **Every** surviving vertex the operator created — the `u_segments · (v_segments − 1)` interior ring vertices plus the two pole vertices (§6). The created edges and faces are not surfaced; a caller iterates the verts' incidence for them. The **slot order is not a clean semantic contract**: the sphere is built by sweeping and then merging coincident vertices, and the merge recycles storage slots into a deterministic-but-fragile permutation — the same allocator-artifact caveat as create-cone's collapsed-ring `verts.out` (CREATE_CONE.md §8.2). Pin the survivor *set* (count, positions, exactly-two poles), not the slot order (§8.2). |

Like the other primitive constructors, create-uvsphere carries the framework's
"calculate normals" and "flush selection" run flags; neither is part of the
topological contract (the same boundary distinction drawn for create-circle,
[`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) §1).

---

## 2. Vertex layout

### 2.1 The latitude/longitude lattice

Let `u = u_segments` (after the §1 clamp) and `v = v_segments` (after the clamp).
The sphere's vertices form a lattice indexed by a **latitude index** `a`
(for `0 ≤ a ≤ v`, counted from the north pole) and a **longitude index** `j`
(for `0 ≤ j < u`, counted clockwise around the pole axis from `+z`).

The latitude angle is `φ_a = π · a / v` measured down from the `+z` axis, and the
longitude angle is `θ_j = 2π · j / u`. The lattice point is:

```
P(a, j) = ( radius · sin(φ_a) · sin(θ_j),
            radius · sin(φ_a) · cos(θ_j),
            radius · cos(φ_a) )
```

- At `a = 0` the latitude radius `sin(φ_0) = 0`, so **all** `j` collapse to the
  single **north pole** at `(0, 0, +radius)`.
- At `a = v` the latitude radius `sin(φ_v) = sin(π) = 0`, so all `j` collapse to
  the single **south pole** at `(0, 0, −radius)`.
- For each interior `a` (with `1 ≤ a ≤ v − 1`) the `u` points trace a
  constant-latitude ring of radius `radius · sin(φ_a)` at height
  `radius · cos(φ_a)`, evenly spaced and wound **clockwise** as seen from `+z`
  (longitude `0` on the `+y` axis, `j` increasing → clockwise).

> **Same longitude convention as create-cone.** The `(+sin θ, +cos θ)`
> assignment for the `x`/`y` components is exactly create-cone's clockwise-from-
> `+z` ring (CREATE_CONE.md §2.1), the *opposite* of create-circle's
> counter-clockwise `(−sin, +cos)` ring. An implementation must match the sign so
> the bands and pole fans end up wound to face **outward** (§3). The latitude
> term `cos(φ_a)` runs from `+radius` (north) through `0` (equator, when `v` is
> even) down to `−radius` (south), so the rings shrink toward each pole exactly as
> `sin(φ_a)` does.

Both angle schedules are taken from **exact fractions** (`a / v` of a half-turn
for latitude, `j / u` of a full turn for longitude) so the cardinal vertices land
on the axes exactly — the same numerical nicety as create-circle §2.1 and
create-cone §2.1.

```
              north pole  P(0,*) = (0,0,+r)
                   ●
              ╱   ╱│╲   ╲          interior rings a = 1 … v−1,
         ●──●──●──●──●──●          each u vertices wound clockwise
         │  │  │  │  │  │          from +z; rings shrink toward
         ●──●──●──●──●──●          each pole as sin(φ_a)
              ╲   ╲│╱   ╱
                   ●
              south pole  P(v,*) = (0,0,−r)
```

### 2.2 How BMesh actually places them (sweep order)

The closed form of §2.1 is the *result*; the reference operator reaches it by a
**sweep**, which is worth understanding because it explains the internal merge
(§3) and the `verts.out` slot order (§8.2):

1. **One meridian arc first.** Create the `v + 1` vertices of a single half-
   meridian in the `x = 0` plane: vertex `a` at `(0, radius · sin(φ_a),
   radius · cos(φ_a))`, for `a = 0 … v`. This is the `θ_0 = 0` column of the
   lattice — the north pole, the `+y`-side interior ring vertices, and the south
   pole. Adjacent arc vertices are joined by an edge, giving a `v`-edge meridian
   from pole to pole.

2. **Extrude-and-rotate around the axis, `u` times.** Repeatedly extrude the
   current meridian edge strip into a fresh parallel copy and rotate that copy by
   `−2π / u` about the `+z` axis (a **negative** angle — clockwise from `+z` — so
   the swept faces face outward). The first step extrudes the original arc; each
   later step extrudes the previous copy. After `u` steps the sweep has turned a
   full `−2π`, so the last copy lands back on the original arc.

3. **Merge coincident vertices (§3).** Both poles have been duplicated once per
   sweep step (every arc carries its own north/south pole vertex on the axis), and
   the last copy coincides with the original arc. A vertex-merge pass with a small
   distance threshold fuses all the north-pole duplicates into one, all the
   south-pole duplicates into one, and the closing seam back onto the first
   meridian — yielding the clean lattice of §2.1.

An implementation is free to skip the sweep entirely and **mint the lattice
directly** — create the two poles once and the `u · (v − 1)` interior vertices
from the closed form of §2.1, then wire the faces of §3 — as long as the
resulting topology, positions, and winding match (§6, §8). The direct build is
the natural choice; the sweep is only BMesh's route to the same mesh, and the one
place its `verts.out` slot order comes from (§8.2).

### 2.3 Transform

After the lattice is built and merged, the 4×4 `matrix` is applied to **every**
surviving vertex as a point (implied homogeneous `w = 1`, translation column
active). With the identity matrix the sphere is centred on the origin with its
pole axis along `z`. Any affine map (including non-uniform scale, shear, and
mirror) is honoured exactly; `radius` scales the local shape and `matrix` scales/
orients it again, so the final extent is the product of the two. Unlike create-
cone's transform-at-creation, create-uvsphere transforms in a single final pass
(§3, §5) — but the observable result is identical, so the position comparison
pins it the same way.

> **The transform runs *after* `calc_uvs`.** The UV unwrap (§4) is computed from
> the **local** (pre-`matrix`) sphere positions, then the matrix is applied. A
> mirror or rotation in `matrix` therefore moves the geometry but leaves the UV
> layout untouched — the unwrap is anchored to the canonical sphere, not the
> transformed one.

---

## 3. Edge and face construction

The sweep of §2.2 wires the faces as it goes; the equivalent direct build wires
them from the lattice. Either way the final face set is the same and is most
cleanly described from the lattice (§2.1). Index longitudes modulo `u`, so
`j + 1` wraps from `u − 1` back to `0` (the seam is closed automatically).

**Interior quad bands.** Between two adjacent interior rings `a` and `a + 1`
(with `1 ≤ a` and `a + 1 ≤ v − 1`), each longitude `j` contributes one **quad**:

[![Before follows P(2,0) → P(1,0) → P(1,1) → P(2,1) → P(2,0). After also follows P(3,0) → P(2,0) → P(2,1) → P(3,1) → P(3,0).](../assets/illustrations/create-uvsphere-bands-light.webp)](../assets/illustrations/create-uvsphere-bands-light.webp)

*Both views isolate part of the same completed sphere with `u = 6`
and `v = 4`. From outside with north up, the clockwise step from
longitude 0 to 1 goes left on the page. This is the step called
“right” in the index order below. Before shows the upper quad.
After adds its neighbour to the drawing. Along the equator the
upper arrow runs from P(2,1) to P(2,0) and the lower arrow runs
back. Each inset dot starts an arrow.*

<details markdown>
<summary>Text diagram</summary>

```
band quad:  ( P(a+1, j),  P(a, j),  P(a, j+1),  P(a+1, j+1) )
```

</details>

— lower-left, upper-left, upper-right, lower-right, where "upper" is toward the
north pole (smaller `a`) and "right" is the clockwise-next longitude (`j + 1`).
This is exactly create-cone's outward side-quad order (CREATE_CONE.md §3) with
"bottom/top ring" replaced by "lower/upper latitude ring". There are `v − 2`
such bands (between the `v − 1` interior rings), each of `u` quads, so
`u · (v − 2)` quads. Adjacent bands share their latitude-ring edges, and the
`j`/`j + 1` wrap shares the seam edge, so the quad wall is a watertight tube of
rings.

**Pole triangle fans.** The topmost and bottommost rings are joined to their
poles by triangle fans — the pole is the apex, the ring is the fan's rim:

[![Both panels follow P(2,0) → P(1,0) → P(1,1) → P(2,1) → P(2,0). After adds north_pole → P(1,1) → P(1,0) → north_pole and south_pole → P(2,0) → P(2,1) → south_pole.](../assets/illustrations/create-uvsphere-caps-light.webp)](../assets/illustrations/create-uvsphere-caps-light.webp)

*Keep `u = 6` and reduce `v` from 4 to 3. One band now separates
the pole fans. Both views show the same completed sector from
outside with north up and longitude 1 on the left. Before isolates
the quad. After includes the two triangles. From its inset dot,
the north triangle’s rim arrow points right and the south
triangle’s points left. The quad runs the other way on each rim.*

<details markdown>
<summary>Text diagram</summary>

```
north cap triangle (apex = north pole, rim = ring a = 1):
    ( north_pole,  P(1, j+1),  P(1, j) )

south cap triangle (apex = south pole, rim = ring a = v−1):
    ( south_pole,  P(v−1, j),  P(v−1, j+1) )
```

</details>

The two fans are wound in **opposite** rim orders (north `j+1 → j`, south
`j → j+1`) precisely so both face **outward**: the north cap's normal points
toward `+z`, the south cap's toward `−z`. Each rim order is also the one that
makes the fan's shared latitude-ring edges run *opposite* to the adjacent quad
band's traversal of the same edges, which is what keeps the manifold winding
consistent. Each fan is `u` triangles sharing its pole apex, so `2u` triangles in
all.

This is the structural difference from create-cone: where a cone collapses an end
to a pole **only when that end's radius is `0`** (its zero-radius apex collapse,
CREATE_CONE.md §2.3), the sphere collapses **both** ends unconditionally — the
top and bottom latitude rings *are* the poles (their `sin(φ)` is `0`), so the
band that would join them to the next ring is a triangle fan rather than a quad
band, on every sphere.

> **The internal merge is over own vertices only.** When built by the sweep
> (§2.2), the pole fans and the closing seam are realised by the vertex-merge
> pass fusing the duplicated pole vertices and the wrap-around copy. The merge
> distance is derived from the *shortest* edge the sphere produces (a small
> fraction of the tightest near-pole ring spacing), so it fuses only genuinely
> coincident generated vertices and never reaches existing geometry — preserving
> the no-de-duplication-against-the-prior-mesh discipline of the intro. A direct
> build needs no merge at all; it mints each pole once.

Faces are built with the standard face-create primitive
([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion"), reusing the ring
and meridian edges, so the sphere is a single connected, closed, watertight shell
(`χ = 2`, §6), not separate strips.

---

## 4. UV population (`calc_uvs`)

When `calc_uvs` is set **and** the mesh has an active per-loop 2-component float
(UV) layer, the operator paints a default **equirectangular** (latitude/longitude)
unwrap across all of the new faces; if no such layer exists, `calc_uvs` is
silently a no-op (the flag never creates a layer). The unwrap is computed from the
**local** sphere positions, *before* `matrix` is applied (§2.3).

For a loop sitting on lattice vertex with local position `(x, y, z)` and length
`len = √(x² + y² + z²)`:

```
θ = atan2(y, x)                  (longitude angle)
φ = acos(z / len)                (latitude angle from +z, clamped/safe at the poles)
u = 0.5 + θ / (2π)               (longitude → horizontal)
v = 1 − φ / π                    (latitude → vertical, north pole at v = 1)
```

So the north pole maps to the top edge (`v = 1`) and the south pole to the bottom
edge (`v = 0`); longitude wraps the horizontal axis once around the square.

Three corrections make the seam behave (the same kind of position-keyed seam
handling create-cone §4 needs for its strip):

- **Pole faces have no longitude of their own.** A pole vertex sits on the axis
  (`x ≈ y ≈ 0`), so its `atan2(y, x)` is meaningless. For a triangle (a pole-cap
  face) the pole loop instead takes the longitude of the face's **averaged**
  non-pole corners, so the apex lands at the same `u` column as its rim.

- **The wrap seam.** A loop whose longitude is essentially `+π` (the back of the
  sphere) is pinned to `−π` so it reads as the left edge rather than the right;
  and within each face, any corner more than half the square to the left of the
  face's right-most corner is shifted right by a full `1.0`. Together these keep a
  face that straddles the `θ = ±π` seam from smearing across the whole square.

- **A final left-justify.** After every face is unwrapped, the global minimum `u`
  is subtracted from all painted UVs, so the unwrap's left edge sits at `u = 0`.

As with create-cone §4 and create-circle §4, the unwrap is position-keyed, so
shared corners between adjacent faces agree automatically (modulo the seam
shifts). A genuinely degenerate input (`radius = 0`, where `len = 0` makes
`z / len` ill-defined) leaves the unwrap ill-defined; a parity comparison should
treat such UVs as don't-care and only require that the operator not crash (the
same stance as create-circle §4 / §7).

---

## 5. Algorithm, end to end

```rust
fn create_uvsphere(mesh: &mut Mesh, p: CreateUvSphereParams) -> Vec<Vertex> {
    let u = p.u_segments.max(1);   // clamp, NOT a no-op (§1, §7)
    let v = p.v_segments.max(1);
    let r = p.radius;

    // Direct build (the §2.2 sweep reaches the same mesh by a different route).
    let north = mesh.vertex_create(vec3(0.0, 0.0,  r));
    let south = mesh.vertex_create(vec3(0.0, 0.0, -r));

    // Interior rings a = 1 .. v-1, each u vertices (§2.1).
    let mut ring = vec![vec![Vertex::NULL; u]; (v.max(1)) as usize]; // index [a][j]
    for a in 1..v {
        let phi = PI * (a as f32) / (v as f32);
        let (s_phi, c_phi) = (phi.sin(), phi.cos());
        for j in 0..u {
            let theta = TAU * (j as f32) / (u as f32);
            ring[a][j] = mesh.vertex_create(vec3(
                r * s_phi * theta.sin(),   // +sin: clockwise from +z (§2.1)
                r * s_phi * theta.cos(),
                r * c_phi,
            ));
        }
    }

    // North pole fan (§3).
    for j in 0..u {
        mesh.face_create_verts(&[north, ring[1][(j + 1) % u], ring[1][j]], true);
    }
    // Interior quad bands (§3).
    for a in 1..(v - 1) {
        for j in 0..u {
            mesh.face_create_verts(
                &[ring[a + 1][j], ring[a][j], ring[a][(j + 1) % u], ring[a + 1][(j + 1) % u]],
                true,
            );
        }
    }
    // South pole fan (§3).
    for j in 0..u {
        mesh.face_create_verts(&[south, ring[v - 1][j], ring[v - 1][(j + 1) % u]], true);
    }

    if p.calc_uvs { paint_sphere_uvs(mesh, &p); }   // §4 — local positions, before matrix

    // Transform every generated vertex in one pass (§2.3).
    for vert in mesh.newly_created_verts() {
        mesh.set_position(vert, p.matrix.transform_point(mesh.position(vert)));
    }

    surviving_marked_verts(mesh)   // verts.out — set pinned, order a don't-care (§8.2)
}
```

The reference operator instead lays the single meridian arc, runs an **edge-only
extrude** plus a **rotate** `u` times (the §2.2 sweep), and finishes with a
**vertex-merge** (remove-doubles) pass to fuse the pole duplicates and close the
seam (§3). Both routes are valid; the direct build above introduces no Euler
operator beyond element-create and face-create, while the sweep additionally uses
extrude, rotate, and the merge — the three places BMesh performs surgery beyond
bare creation, and the source of its `verts.out` slot order (§8.2).

---

## 6. Element-count delta

Let `u = u_segments` and `v = v_segments` (both after the §1 clamp to ≥ 1). For
the **well-formed regime** (`u ≥ 3`, `v ≥ 2`) the sphere is a closed manifold:

| Element | Count | Breakdown |
|---|---|---|
| ΔV | `u·(v − 1) + 2` | `v − 1` interior rings of `u` vertices each, plus the 2 poles |
| ΔE | `u·(2v − 1)` | `u·(v − 1)` latitude-ring edges + `u·v` meridian edges |
| ΔF | `u·v` | `u·(v − 2)` quad bands + `2u` pole-fan triangles |
| ΔLoops | `u·(4v − 2)` (= `2u·(2v − 1)` = 2·ΔE) | `u·(v − 2)·4` band-quad loops + `2u·3` pole-fan loops |
| χ = V − E + F | `2` | closed sphere-topology shell |

Of the faces, exactly `2u` are **triangles** (the two pole fans) and
`u·(v − 2)` are **quads** (the interior bands). When `v = 2` there are no interior
bands at all — the sphere is two triangle fans meeting at a single equator ring (a
bicone), `ΔF = 2u` triangles, `ΔV = u + 2`, `ΔE = 3u`. The deltas are
**additive** over the prior mesh: create-uvsphere never removes or modifies a
pre-existing element.

(The count formulas above describe **only** the well-formed regime `u ≥ 3`,
`v ≥ 2`. The degenerate regimes `u = 1`, `u = 2`, and `v = 1` each collapse to a
*different* count triple than these formulas predict — the sweep lands
distinct longitudes on top of one another and the merge welds the coincident
elements — so §7 gives the actual `(V, E, F)` for each. Do not extrapolate the §6
formulas below `u = 3` or `v = 2`.)

---

## 7. Edge cases

- **`u_segments ≤ 0` / `v_segments ≤ 0` — clamp to `1`, NOT a no-op.** The kernel
  raises any segment count below `1` up to `1` before building: a zero count would
  otherwise yield an empty/invalid sweep, so the kernel raises it to `1`. This is a
  **genuine divergence from
  create-cone**, whose `segments = 0` builds nothing (CREATE_CONE.md §7), and from
  create-circle's identical no-op — create-uvsphere clamps the way create-grid
  clamps. A parity implementation must clamp, not skip and not error.

- **`u_segments = 1` — degenerate doubled meridian.** A single longitude means the
  sweep rotates a full `−2π` in one step, landing the swept copy back on the
  original meridian. The merge welds the seam but leaves a *doubled* arc: the
  interior latitude rings carry **two** vertices each (the original arc vertex and
  its swept image, coincident but not fused because the sweep produced a genuine
  second element per interior station), and the poles collapse to one vertex each.
  The empirically-pinned result is
  **`(V, E, F) = (2v, 3v − 1, v)`** — e.g. `u = 1, v = 6 → (12, 17, 6)`. This is
  the load-bearing count; note it is *not* "just the meridian arc" (`v + 1`
  vertices) but roughly twice that. The `v` faces are ill-formed (each a zero-width
  bigon/degenerate strip); their exact loop structure is a **don't-care** — only
  the `(V, E, F)` triple is pinned. Accepted but geometrically degenerate; the §6
  formulas do not apply. The editor layer clamps `u` to ≥ 3; the kernel does not.

- **`u_segments = 2` — degenerate flat lens.** Two longitudes at `θ = 0` and
  `θ = π` form a flat "lens" with zero enclosed volume: the two meridians lie in a
  common plane, so the band quad on the `θ = 0` side and its partner on the
  `θ = π` side are geometrically coincident and the merge **welds** them together.
  The §6 formulas would predict `F = u·v = 2v`, but the weld halves that: the
  empirically-pinned result is **`(V, E, F) = (2v, 3v − 1, v)`** — the *same*
  triple as `u = 1`, e.g. `u = 2, v = 6 → (12, 17, 6)`. The load-bearing fact is
  `F = v` (not `u·v`); the exact loop structure of the welded planar faces is a
  **don't-care**. Accepted, ill-formed.

- **`v_segments = 1` — full collapse to the polar axis.** With `v = 1` the meridian
  arc is just the two poles joined by one edge, with **no interior rings**. Sweeping
  that bare pole-to-pole edge produces `u` faces whose only vertices are the two
  poles — every swept copy of the arc shares both endpoints, so the merge welds the
  whole fan down onto a single polar-axis edge. The robust, empirically-pinned
  result for `u ≥ 5` is **`(V, E, F) = (2, 1, 0)`**: two pole vertices, one edge
  between them, and **zero** faces (the would-be bigon faces are all degenerate and
  are discarded, not retained). This is the load-bearing count. At low `u` the merge
  threshold does not fuse the fan completely, leaving a fragile partial survival
  (`u = 3 → (5, 7, 3)`, `u = 4 → (6, 9, 4)`); these low-`u` triples are a
  **don't-care** — a merge-threshold artifact not worth pinning. The §6 formulas do
  not apply at any `u`. Accepted, ill-formed; the well-formed minimum is `v = 2`.

- **`v_segments = 2` — the bicone (minimum well-formed sphere).** Exactly one
  interior ring (the equator); no quad bands, two triangle fans meeting at the
  equator. `ΔV = u + 2, ΔE = 3u, ΔF = 2u` (all triangles), `χ = 2`. The smallest
  genuinely closed sphere.

- **`radius = 0` — collapse without de-dup.** Every lattice vertex lands at the
  origin; the topology is built as usual (the merge threshold derives from edge
  lengths, which are all `0`, so the pass is a near no-op on already-coincident
  points) but every face is zero-area. Pathological; a parity implementation must
  not crash, but the exact resulting topology and the UVs (where `z / len` is
  `0 / 0`) are a **don't-care**, the same stance as create-circle's `radius = 0`
  §4 / §7 and create-cone's double-apex spindle §7.

- **Negative `radius`.** Places every vertex at `−radius` along its local
  direction — a point reflection of the sphere through the origin, which (being a
  central inversion) flips facing without changing corner order. Topology and
  winding-as-corner-order are unchanged, the same way a mirror `matrix` flips
  geometric facing only (§2.3).

- **`calc_uvs` set but no UV layer present.** The UV pass is skipped entirely (the
  flag never creates a layer). Same topology as `calc_uvs = false`.

- **Non-empty mesh.** Create-uvsphere appends to existing geometry and never
  clears it; the sphere is a disjoint island unless geometrically coincident with
  existing verts (which it still does not merge into — the internal merge is over
  its own generated vertices only, §3).

- **No failure mode.** Any finite `radius`, `matrix`, and segment counts produce a
  valid (possibly degenerate) result; there is no input that makes the operator
  fail or build nothing (the clamp guarantees at least the `u = v = 1` degenerate
  case, which still emits at minimum the two poles and the polar-axis edge joining
  them — the `v = 1` collapse of §7 — never an empty mesh). Its exact
  `(V, E, F)` in the fully-collapsed `u = v = 1` corner is a **don't-care**,
  sharing the fragile low-`u`, `v = 1` merge-threshold sensitivity noted in §7.

---

## 8. Equivalence and testing

Two create-uvsphere implementations are compatible if, for matching parameters,
the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)**. The observable contract:

- **Topology / counts** — the `ΔV / ΔE / ΔF / ΔLoops` of §6 for the relevant
  `(u, v)`, and the connectivity: `v − 2` quad bands of `u` quads each between the
  `v − 1` interior rings, plus a `u`-triangle fan at each pole. A topology-only
  canonical form captures all of this directly. The bicone (`v = 2`, all
  triangles) versus the general sphere (`v ≥ 3`, quad bands present) is a genuine
  topological divergence, pinned without attribute machinery.

- **Positions** — each lattice vertex at its transformed
  `P(a, j) = (r·sin φ_a·sin θ_j, r·sin φ_a·cos θ_j, r·cos φ_a)` (the `+sin/+cos`
  clockwise convention of §2.1), each pole at the transformed axis point, within
  the comparison's position quantisation. The `radius`/`matrix` interaction and
  the pole collapse are pinned by the position comparison.

- **Winding** — every band quad and pole triangle wound outward (§3). An
  orientation-sensitive comparison pins this; the clockwise longitude layout
  (§2.1) plus the §3 corner orders are what an implementation must match to land
  the outward facing. A mirror or central-inversion (`radius < 0`) flips geometric
  facing without changing corner order — the corner sequence is the invariant.

- **UVs (when `calc_uvs` and a layer exists)** — the equirectangular unwrap of §4.
  This axis is **only** captured if the canonical form captures the per-loop UV
  layer; a topology-only form does not see UVs, so a UV-decorated scaffold must use
  a layer-aware canonical form (`from_*_with_layers`) — the same canonical-coverage
  caveat as create-cone §8 and create-circle §8.

- **`verts.out` order** — *not* a clean contract; see §8.2.

### 8.1 Strong A/B cases

- **Default sphere (headline).** A well-formed `u × v` sphere (e.g. `u = 8`,
  `v = 6`): `u·(v − 1) + 2` verts, `u·(2v − 1)` edges, `u·v` faces, two pole fans
  and `v − 2` quad bands. The minimal pin of "ring stack plus two pole fans".

- **Bicone (`v = 2`).** One equator ring, all-triangle: `u + 2` verts, `3u`
  edges, `2u` triangle faces. Paired with the default sphere this pins the
  presence/absence of interior quad bands as a topological switch.

- **Segment-count clamp (the create-cone divergence).** Build with
  `u_segments = 0` and assert it equals a `u_segments = 1` build (and likewise for
  `v_segments`). This pins the clamp-to-`1`, the headline behavioural divergence
  from create-cone's `segments = 0` no-op. The contrast that makes it meaningful:
  the same call must **not** build nothing on a populated mesh (a clamp regression
  to a no-op would leave the mesh unchanged).

- **`radius` scaling.** Two builds at distinct non-zero radii (e.g. `1` and `2`) —
  the lattice scales; the position comparison separates them. Pins the `radius`
  parametrisation.

- **Transform applied.** A non-identity `matrix` (translate + rotate, or
  non-uniform scale) — every vertex at its transformed position. Pins the §2.3
  final-pass transform.

- **Append onto a populated mesh (additive contract).** Build a sphere on a mesh
  carrying an unrelated island; the result is the prior island **plus** the
  sphere, additive counts, no merge into existing verts — mirrors the create-cone
  / create-circle additive precedents, and exercises that the internal merge (§3)
  stays confined to the sphere's own vertices.

- **`calc_uvs` equirectangular unwrap (layer-aware).** With a per-loop UV layer
  registered, build a sphere with `calc_uvs = true` and compare a layer-aware
  canonical form: the longitude → `u`, latitude → `v` unwrap lands on both sides.
  Pinned only when the canonical form captures the UV layer (§8); the natural UV-
  axis follow-up. A flag-fires-vs-clear contrast confirms the flag is load-bearing.

### 8.2 The `verts.out` slot order is a don't-care artifact

The surviving `verts.out` set is exactly the `u·(v − 1) + 2` sphere vertices, and
its **count, position multiset, and "exactly two poles" structure are the real,
isomorphism-adjacent contract**. The **slot order, however, is not**. The
reference operator builds the sphere by sweeping a meridian and then running a
vertex-merge pass to fuse the pole duplicates and close the seam (§2.2, §3); that
merge **frees** the redundant duplicate vertices and recycles their storage slots,
permuting the surviving order into a deterministic-but-fragile arrangement that
depends on the vertex pool's free-slot recycling — exactly the allocator artifact
documented for create-cone's collapsed-ring `verts.out` (CREATE_CONE.md §8.2).

An implementation that mints the lattice directly (§2.2, §5) and emits a clean
pole-then-rings order is **topologically correct** and differs from the reference
*only* on this unpinned axis. Match the reference permutation only if byte-
identical `verts.out` slot order is explicitly required; otherwise treat the
sphere's slot order as a don't-care and pin the survivor **set** by
position/topology (count `u·(v − 1) + 2`, the position multiset, and the two pole
positions present exactly once each), exactly as create-cone's collapsed case
already does.

---

## 9. Relationship to neighbouring operators

- **[`CREATE_CONE.md`](CREATE_CONE.md)** is the two-ring member of the family and
  the direct ancestor of create-uvsphere: a sphere is, in effect, a *stack* of
  cone-style latitude rings (the same clockwise `(+sin, +cos)` longitude layout
  and outward winding) with **both** ends collapsed to a pole apex. The two
  differences to keep straight are the **count of rings** (a whole stack, not two)
  and that the pole collapse is **unconditional at both ends** (create-cone
  collapses an end only for a zero-radius ring, CREATE_CONE.md §2.3), plus create-uvsphere's
  **clamp-to-minimum** of its segment counts where create-cone treats
  `segments = 0` as a no-op (§1, §7).

- **[`CREATE_CIRCLE.md`](CREATE_CIRCLE.md)** is the single-ring member; each of
  the sphere's interior latitude rings is a create-circle ring (one of which, at
  the equator when `v` is even, is the great circle of radius `radius`).

- **[`CREATE_GRID.md`](CREATE_GRID.md)** shares the segment-count **clamp**
  behaviour create-uvsphere uses (where create-cone/create-circle no-op on a zero
  count); and the equirectangular UV unwrap (§4) is the spherical analogue of
  create-grid's flat unit-square unwrap.

- **The face-create primitive**
  ([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion") builds the band
  and fan faces; the reference operator additionally composes **edge-extrude**,
  **rotate**, and a **vertex-merge** (remove-doubles) pass to sweep and seal the
  sphere (§2.2, §3) — the Euler-level surgery a direct build can skip.
