# Create Cone

This document describes the **create-cone** operation: BMesh's primitive
constructor that lays down a **cone, cylinder, or truncated cone** — two
parallel rings of evenly spaced vertices (a *bottom* ring of radius `radius1`
and a *top* ring of radius `radius2`, separated along the local `z` axis by
`depth`), joined by a wall of side faces, with each ring optionally filled by a
cap. It is the round, *solid* member of the constructive family whose flat
member is [`CREATE_CIRCLE.md`](CREATE_CIRCLE.md): where create-circle lays a
single ring and (optionally) one cap, create-cone lays **two** rings, the side
wall between them, and (optionally) **two** caps. When the two radii are equal
the result is a cylinder; when one is zero it is a true cone collapsing to a
single apex; when both are non-zero and unequal it is a truncated cone (a
frustum).

Create-cone is **purely constructive**. It reads no existing geometry, has no
preconditions on the mesh it is invoked on, performs no walk on prior elements,
and never fails on valid input. Its body is "place two rings of `segments`
vertices, wire the side wall and the optional caps between them, then — for any
zero-radius ring — collapse that ring to an apex". As with the other primitive
constructors it **appends** the new geometry to whatever the mesh already holds
(it does not clear the mesh first), and never merges into existing vertices
(the same no-de-duplication discipline as
[`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) intro and
[`CREATE_VERT.md`](CREATE_VERT.md) §4).

Read [`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) first: create-cone reuses
create-circle's ring layout almost verbatim (with one sign-convention twist,
§2.1), its optional centre apex, its per-vertex `matrix` transform, and its
fan-vs-n-gon cap choice. This document focuses on what create-cone *adds*: the
second ring, the side wall, the `depth` separation, the two-radius
parametrisation, and the apex-collapse degenerate cases.

---

## 1. Parameters

| Parameter | Type | Meaning |
|---|---|---|
| `segments` | int | The **number of vertices in each ring** — equivalently the number of sides of the cone's cross-section. A `segments` of `0` makes the operator a **no-op** (it returns having built nothing, §7); there is **no** clamp-to-minimum at the kernel level. Values of `1` or `2` are accepted but produce degenerate output. Both rings always carry the *same* `segments`. |
| `radius1` | float | The **radius of the bottom ring**, placed at local `z = -depth/2`. A `radius1` of `0` collapses the bottom ring to a single apex vertex (§2.3, §7) — the side faces on that end become triangles. |
| `radius2` | float | The **radius of the top ring**, placed at local `z = +depth/2`. A `radius2` of `0` collapses the top ring to an apex symmetrically. When `radius1 == radius2` (both non-zero) the wall is a cylinder; when they differ it is a truncated cone. |
| `depth` | float | The **distance between the two rings** along the local `z` axis. The bottom ring sits at `z = -depth/2` and the top ring at `z = +depth/2`, so `depth` is the *full* separation (half above the origin, half below). A `depth` of `0` makes the two rings coplanar in the `z = 0` plane (a flat washer/annulus when both radii are non-zero and unequal). Negative `depth` swaps which ring is higher; the topology is unchanged. |
| `cap_ends` | bool | When set, **each** open ring is filled with a cap (so a non-degenerate cylinder becomes a closed solid); when unset, only the two rings and the side wall are built (an open tube — §3). |
| `cap_tris` | bool | Only meaningful when `cap_ends` is set. When set, each cap is a **triangle fan** from that ring's centre apex (`segments` triangles per cap); when unset, each cap is a single **n-gon** (§3). Ignored entirely when `cap_ends` is unset. **Note:** `cap_tris` affects only the *caps* — the side-wall faces are never triangulated by this flag (they are quads for a frustum/cylinder and triangles only where a ring collapsed to an apex, §3). |
| `matrix` | 4×4 matrix | An affine transform applied to **every** vertex position (both centres, when present, and every ring vertex) after it is placed at its local position (§2.4). The identity matrix leaves the cone upright and centred on the origin with its axis along `z`. |
| `calc_uvs` | bool | When set **and** the mesh carries a per-loop 2-component float (UV) customdata layer, populate that layer with a default unwrap (§4): the side wall as a horizontal strip, each cap as a radial disc. When unset, or when no such layer exists, no UVs are written. Unlike create-circle, the side wall carries UVs even when the ends are uncapped. |

The operator emits one output slot:

| Output slot | Type | Meaning |
|---|---|---|
| `verts.out` | a vertex element buffer | **Every** surviving vertex the operator created and marked — the two centre vertices (when `cap_ends` is set and they survive), plus the ring vertices that survive the apex collapse. The created edges and faces are not surfaced; a caller iterates the verts' incidence for them. **For a frustum/cylinder (no ring collapses)** the slot order follows the mesh's vertex-creation order: the two centres first (when present), then the ring vertices in segment order, each segment contributing its bottom vertex then its top vertex (§8). **For a true cone (one ring collapses)** the order is *not* this clean segment order and the apex is *not* at slot 0 — the collapse permutes the surviving slots, see §8.2 for the exact rule. |

Like the other primitive constructors, create-cone carries the framework's
"calculate normals" and "flush selection" run flags; neither is part of the
topological contract (the same boundary distinction drawn for create-circle,
[`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) §1).

---

## 2. Vertex layout

### 2.1 The two rings

Let `n = segments`, `r1 = radius1`, `r2 = radius2`, and `h = depth/2`. The two
rings each carry `n` vertices at evenly spaced angles. For ring index
`a` (for `0 ≤ a < n`) at angle `θ_a = 2π · a / n`, the **bottom** vertex `b_a`
and **top** vertex `t_a` sit at local positions:

```
b_a = ( r1 · sin(θ_a),  r1 · cos(θ_a),  -h )
t_a = ( r2 · sin(θ_a),  r2 · cos(θ_a),  +h )
```

The two rings share the same angular schedule, so `b_a` and `t_a` lie on the
same radial half-plane (the side wall's "rung" at angle `θ_a` joins them).
Vertex `0` of each ring sits on the `+y` axis (the bottom at `(0, r1, -h)`, the
top at `(0, r2, +h)` — both have positive `y` since `cos 0 = +1`, differing only
in radius and in the `∓h` height), and as `a` increases the rings are traced
**clockwise** as seen from the `+z` side.

> **Sign-convention twist vs create-circle.** Create-circle places its ring at
> `(-r·sin θ, r·cos θ, 0)` and so winds *counter-clockwise* from `+z`
> ([`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) §2.1). Create-cone uses
> `(+r·sin θ, r·cos θ, z)` — the `x` component is **not** negated — so its rings
> wind *clockwise* from `+z`. This is a genuine difference in the local layout;
> an implementation must match the cone's sign so that the side wall and caps
> end up wound to face **outward** (§3). Do not assume the circle's convention
> carries over.

The angle is taken from the **exact fraction** `a / n` of a full turn (the same
numerical nicety as create-circle §2.1) so the cardinal vertices land on the
axes exactly.

```
   bottom ring (z = -h)              top ring (z = +h)
        b_0 (0, r1)                      t_0 (0, r2)
      ●        ●  b_1                  ●        ●  t_1     (clockwise from +z
   b_{n-1}        ●         …       t_{n-1}       ●         as a increases)
      ●        ●                       ●        ●
         ●  (r1 spread)                   ●  (r2 spread)
```

### 2.2 The optional centre vertices

When `cap_ends` is set, **two** centre vertices are created — one per ring — at
the local ring centres `(0, 0, -h)` (bottom, `centre_bottom`) and `(0, 0, +h)` (top,
`centre_top`), each transformed by `matrix`. They are the apexes the triangle fans
radiate from (§3). When the caps are instead built as n-gons (`cap_ends` set,
`cap_tris` unset) these centre vertices are created during construction but do
**not** survive into the final mesh — the n-gon build dissolves them away (§3),
so an n-gon-capped cylinder has only its `2n` ring vertices. When `cap_ends` is
unset, no centre vertices are created at all.

### 2.3 Apex collapse for a zero-radius ring

A ring whose radius is `0` has all `n` of its vertices coincident on the local
axis. Rather than leaving a degenerate ring of coincident vertices, create-cone
**collapses** that ring to a single **apex vertex** after the wall and caps are
built (§3, §5):

- If that end was capped, its centre vertex is removed (a zero-radius ring's cap
  is redundant — the ring *is* a point).
- The `n` coincident ring vertices are merged into one. The side-wall faces on
  that end, having lost one of their two collapsed-ring corners each, become
  **triangles** meeting at the apex.

So `radius1 = 0` yields a cone with its **point at the bottom** (apex at
`z = -h`), `radius2 = 0` a cone with its point at the top, and both together a
doubly-degenerate spindle (§7). This collapse is the structural difference
between a cone and a frustum: the frustum keeps `2n` ring vertices and quad side
faces; the cone replaces one ring with a single apex and triangulates that end's
wall. The collapse is performed with the topology-preserving edge-collapse Euler
operation ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)); an
implementation may instead build the collapsed end directly (mint the apex once
and fan the triangles straight to it) as long as the resulting topology and
counts match (§6, §8).

### 2.4 Transform

After a vertex's local position is computed (ring vertex or centre), the 4×4
`matrix` is applied to it as a point (implied homogeneous `w = 1`, translation
column active) — the same per-vertex-at-creation discipline as create-circle
§2.3. With the identity matrix the cone stands upright, axis along `z`, centred
on the origin. Any affine map (including non-uniform scale, shear, and mirror)
is honoured exactly; `radius1`/`radius2`/`depth` scale the local shape and the
matrix scales/orients it again, so the final extent is the product of the two.

---

## 3. Edge and face construction

Construction sweeps once around the two rings, wiring the side wall and (when
requested) the two cap fans as it goes, then collapses any zero-radius ring.

**The rings and side wall.** As each segment `a` is created (its bottom vertex
`b_a` and top vertex `t_a`), and for every `a ≥ 1`, a **side face** is built
spanning the previous and current rungs:

[![Viewed from outside, both wall quads run counterclockwise. The left follows b_0 → t_0 → t_1 → b_1 → b_0. The right follows b_7 → t_7 → t_0 → b_0 → b_7.](../assets/illustrations/create-cone-wall-light.webp)](../assets/illustrations/create-cone-wall-light.webp)

*Before isolates the quad at segment 1 of an eight-segment cylinder.
After adds the closing quad to the drawing. The sweep builds six other
wall quads between them. Each inset dot starts an arrow. To face outward,
the left quad climbs rung 0 from `b_0` to `t_0` and the right quad
descends it from `t_0` to `b_0`.*

<details markdown>
<summary>Text diagram</summary>

```
side quad at segment a:  ( b_{a-1},  t_{a-1},  t_a,  b_a )
```

</details>

a quad walking up the rung at `a-1`, across the top ring from `a-1` to `a`, down
the rung at `a`, and back across the bottom ring. After the last segment a
**closing side face** `( b_{n-1}, t_{n-1}, ... )` — i.e. `( b_last, t_last,
t_0, b_0 )` — joins the last rung back to the first, completing the `n`-face
wall. Each side quad's four edges are: the two rungs (`b–t` at `a-1` and at
`a`), one top-ring edge (`t_{a-1}–t_a`), and one bottom-ring edge
(`b_a–b_{a-1}`); edges are reused across adjacent quads, so the wall is `n` quads
sharing `n` rungs, `n` top-ring edges, and `n` bottom-ring edges. With
`cap_ends` unset the operator stops here: an **open tube** of `2n` vertices,
`3n` edges, `n` quad faces (§6).

The side wall is wound so its faces point **radially outward** — a consequence
of the clockwise ring layout (§2.1) and the corner order above. (An
implementation that mirrors the layout sign must mirror the corner order too, or
the wall will face inward.)

**The fan caps.** When `cap_ends` is set, as each rung is added the operator
also builds, on each end, a **cap triangle** spanning that ring's centre and the
new ring edge:

[![Seen from above, the bottom triangle runs clockwise from centre_bottom → b_0 → b_1 → centre_bottom. The top triangle runs counterclockwise from centre_top → t_1 → t_0 → centre_top.](../assets/illustrations/create-cone-caps-light.webp)](../assets/illustrations/create-cone-caps-light.webp)

*Sector 0–1 of an eight-segment cylinder. Before shows each centre and
its rim edge. After adds the two triangles to the drawing. The operator
builds both fans and the wall together. Each inset dot starts an arrow.
The opposite rim walks give outward normals of −Z below and +Z above.*

<details markdown>
<summary>Text diagram</summary>

```
bottom cap triangle:  ( centre_bottom,  b_{a-1},  b_a )
top cap triangle:     ( centre_top,  t_a,  t_{a-1} )   ← note reversed order
```

</details>

The bottom and top cap triangles are wound in **opposite** corner orders
(bottom `centre → b_{a-1} → b_a`, top `centre → t_a → t_{a-1}`) precisely so that
both caps face **outward** — the bottom cap's normal points to `-z` (away from
the body, downward) and the top cap's to `+z` (upward). After the closing rung,
a final triangle closes each fan. Each cap is then `n` triangles sharing that
ring's centre apex — exactly create-circle's fan cap, once per end.

**The n-gon caps.** When `cap_ends` is set but `cap_tris` is **unset**, the cap
triangles are built as above and then **dissolved** into single n-gon faces (the
dissolve-faces region-merge, [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md)): each
fan's `n` triangles merge into one `n`-gon spanning that ring, and the now-
isolated centre vertex is removed. The dissolve targets **only** the cap faces
(the side-wall quads are never part of a cap fan), so the wall is untouched —
the result is the side wall plus one `n`-gon per capped end. A port
that builds the n-gon directly from the ring must meet the condition in
[`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) §3.3: the same slots used and free, in the
same order, and the same first corner. This guide does not give the cone's own slot
order.

**Apex collapse interaction (§2.3).** The zero-radius collapse runs **after**
the wall and caps are built but **before** the n-gon dissolve. For a capped
cone (`radius1 = 0`), the bottom centre `centre_bottom` is removed first — which takes
its bottom cap fan with it — and then the bottom ring is merged to the apex,
turning the bottom row of side quads into triangles. Whatever cap faces survive
the collapse (the *other* end's cap) are then dissolved into an n-gon if
`cap_tris` is unset. So a cone never has a cap on its collapsed (pointed) end —
only on its open end.

Faces are built with the standard face-create primitive
([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion"), reusing the ring
and rung edges minted during the sweep, so a capped cone is a single connected
solid, not separate shells.

---

## 4. UV population (`calc_uvs`)

When `calc_uvs` is set **and** the mesh has an active per-loop 2-component float
(UV) layer, the operator paints a default unwrap across **all** of the new
faces (side wall and caps); if no such layer exists, `calc_uvs` is silently a
no-op (the flag never creates a layer). Unlike create-circle — whose UVs apply
only to a cap — create-cone paints the side wall too, so an *uncapped* tube
still receives UVs.

The unit UV square is partitioned by whether the ends are capped:

- **Uncapped (`cap_ends = false`).** The side wall fills the **whole** square.
  Each side quad maps to a vertical column `1/n` wide and full height: walking
  the wall around the cylinder, segment `a`'s quad occupies the column
  `[1 - (a+1)/n, 1 - a/n] × [0, 1]`, its two bottom corners at the lower edge
  and its two top corners at the upper edge. The wall thus unwraps to a
  seamless horizontal strip of `n` columns spanning the square.

- **Capped (`cap_ends = true`).** The square is split in half by height. The
  **side wall** occupies the **top half** (`y ∈ [0.5, 1]`), unwrapped as the
  same `n`-column strip but half-height. The **bottom half** (`y ∈ [0, 0.5]`)
  holds the two caps as radial discs side by side: the **top cap** centred near
  `(0.25, 0.25)` and the **bottom cap** centred near `(0.75, 0.25)`, each
  inscribed in a disc of UV radius ≈ `0.24`.

Each cap loop is unwrapped **radially**: the loop's vertex world position is
mapped back through `inverse(matrix)` into the local `z`-axis frame, and its
local `x`/`y` (scaled by `uv_radius / radius` and offset to that cap's centre)
become the UV. Which centre and which radius a cap gets is decided by its normal, as
described below. The radial scale uses
`uv_radius / radius` for the radius so chosen, **falling back** to the opposite
ring's radius (and finally to `uv_radius` itself) when a radius is `0` — this is
what lets a true cone's surviving cap still unwrap sensibly even though the
collapsed end has no radius of its own.

**Which centre a cap gets.** Compute the normal of each cap triangle from its
transformed vertices, and the direction `up` by applying the 3×3 part of `matrix` to
`(0, 0, 1)`. Normalize both. A vector whose squared length is `1e-35` or less becomes
the zero vector. If the dot product of the two is greater than 0, the triangle gets the
top centre `(0.25, 0.25)` and is scaled by `radius2`. Otherwise it gets the bottom
centre `(0.75, 0.25)` and is scaled by `radius1`. The ring that the cap closes is not
looked at. With two non-zero radii and at least three segments the results are:

| `matrix` | cap of the `+h` ring | cap of the `-h` ring |
|---|---|---|
| determinant greater than 0 | top | bottom |
| determinant less than 0, such as `diag(1, 1, -1)` | bottom | top |
| `diag(1, 1, 0)`, `diag(0, 1, 1)`, all zeros | bottom | bottom |

The first two rows assume that neither vector is that short. A uniform scale of `1e-10`
has an inverse, but both caps get the bottom centre.

At one or two segments a cap has no area. Under the identity its normal is the zero
vector, so both caps get the bottom centre. At two segments a scale or a translation
keeps it zero. Under a rotation, rounding decides its sign, so that centre is not fixed.

At one segment the wall still has four
corners (§7), so it is unwrapped as a strip: `(b_0, t_0, t_0, b_0)` gets `(1, 0.5)`,
`(1, 1)`, `(0, 1)` and `(0, 0.5)`. A port that drops the repeated corners keeps the
first UV at each vertex, `(1, 0.5)` and `(1, 1)`.

A matrix that mirrors turns the winding of the transformed triangle against `up`, so
the two caps change places, and with unequal radii each is scaled by the other ring's
radius. With `radius1 = 2`, `radius2 = 1`, the `-h` cap has a UV radius of
`0.24 · 2 = 0.48` around the top centre, and some of its UVs are below 0.

Under `diag(1, 1, 0)` and the all-zeros matrix `up` is the zero vector. Under
`diag(0, 1, 1)` each cap is flattened to a line, and its normal is the zero vector. The
dot product is 0 in all three, which gives the bottom centre.

**A matrix without an inverse.** `matrix` is inverted by the rule in
[`TRANSFORM.md`](TRANSFORM.md) §4.1, which gives all zeros when there is no inverse.
Every position then maps back to `(0, 0)`, so under the three matrices of the last row
every corner of both caps gets `(0.75, 0.25)`. Under a uniform scale of `1e-4` or
`1e-5` the UVs are those of the identity.

With two non-zero radii the side wall is a strip, which uses neither the inverse nor
`up`, so no matrix changes its UVs. With one radius of 0 the wall is unwrapped
radially: each face gets its centre and radius by its own normal, as a cap triangle
does. Uncapped, both centres are `(0.5, 0.5)` and `uv_radius` is `0.5`.

Two implementation notes:

- **The side-wall UV branch only fires for a true quad with both radii
  non-zero.** UVs are painted *before* the apex collapse (§3), so the side
  faces are still quads at paint time; but a cone (one radius `0`) routes its
  side faces through the **radial** (cap-style) unwrap rather than the
  rectangular strip, because the strip branch requires both radii non-zero.
  This is a quirk of the reference operator, not a deep invariant; a parity
  implementation should reproduce it for a cone's side-wall UVs but the cleanest
  pins are on the cylinder/frustum strip and the cap discs.

- **`radius = 0` and the radial scale.** When a cap's radius is `0` the
  `uv_radius / radius` scale divides by zero; the fallback chain (other ring's
  radius, then `uv_radius`) is what avoids that for a true cone. A genuinely
  doubly-degenerate input (both radii `0`) leaves the unwrap ill-defined; as
  with create-circle §4, a parity comparison should treat such UVs as don't-care
  and only require that the operator not crash.

The unwrap is otherwise position-keyed and order-free within each face class
(side strip vs cap disc), so shared corners agree automatically — the same
property create-circle §4 relies on.

---

## 5. Algorithm, end to end

```rust
fn create_cone(mesh: &mut Mesh, p: CreateConeParams) -> Vec<Vertex> {
    let n = p.segments;
    if n == 0 {
        return Vec::new(); // no-op: nothing built (§1, §7)
    }
    let h = 0.5 * p.depth;

    // Optional centre apexes, one per ring (§2.2).
    let (centre_bottom, centre_top) = if p.cap_ends {
        let c1 = mesh.vertex_create(p.matrix.transform_point(vec3(0.0, 0.0, -h)));
        let c2 = mesh.vertex_create(p.matrix.transform_point(vec3(0.0, 0.0, h)));
        (Some(c1), Some(c2))
    } else {
        (None, None)
    };

    // Sweep both rings, wiring the side wall and optional cap fans (§3).
    // Track the side faces so the apex collapse can triangulate them (§2.3).
    let mut side_faces = Vec::with_capacity(n);
    let (mut prev_b, mut prev_t) = (None, None);
    let (mut first_b, mut first_t) = (None, None);
    for a in 0..n {
        let theta = TAU * (a as f32) / (n as f32);
        let (s, c) = (theta.sin(), theta.cos());
        // NOTE the +sin convention — clockwise from +z, unlike create-circle (§2.1).
        let b = mesh.vertex_create(p.matrix.transform_point(vec3(p.radius1 * s, p.radius1 * c, -h)));
        let t = mesh.vertex_create(p.matrix.transform_point(vec3(p.radius2 * s, p.radius2 * c,  h)));
        if let (Some(pb), Some(pt)) = (prev_b, prev_t) {
            if let (Some(c1), Some(c2)) = (centre_bottom, centre_top) {
                mesh.face_create_verts(&[c1, pb, b], true);  // bottom cap tri (FACE_NEW)
                mesh.face_create_verts(&[c2, t, pt], true);  // top cap tri    (FACE_NEW)
            }
            side_faces.push(mesh.face_create_verts(&[pb, pt, t, b], true)); // side quad
        } else {
            first_b = Some(b);
            first_t = Some(t);
        }
        prev_b = Some(b);
        prev_t = Some(t);
    }
    // Close the wall and the fans around the seam (§3).
    let (b, t) = (prev_b.unwrap(), prev_t.unwrap());
    let (fb, ft) = (first_b.unwrap(), first_t.unwrap());
    if let (Some(c1), Some(c2)) = (centre_bottom, centre_top) {
        mesh.face_create_verts(&[c1, b, fb], true);
        mesh.face_create_verts(&[c2, ft, t], true);
    }
    mesh.face_create_verts(&[b, t, ft, fb], true); // closing side quad (not tracked)

    if p.calc_uvs { paint_cone_uvs(mesh, &p); } // §4 — before the collapse

    // Apex collapse for any zero-radius ring (§2.3) — kill the redundant
    // centre, merge that ring to one apex, triangulating its side faces.
    if p.radius1 == 0.0 { collapse_ring(mesh, &side_faces, RingEnd::Bottom, centre_bottom); }
    if p.radius2 == 0.0 { collapse_ring(mesh, &side_faces, RingEnd::Top,    centre_top); }

    // n-gon caps = dissolve the surviving cap fans into single faces (§3).
    if p.cap_ends && !p.cap_tris {
        mesh.dissolve_faces(/* the surviving FACE_NEW cap faces */);
    }

    // verts.out: surviving marked verts in the mesh's internal vertex-storage
    // order — creation order for the non-collapsed build, but a recycling-
    // permuted order once a ring has been collapsed (§1, §8, §8.2).
    surviving_marked_verts(mesh)
}
```

The operator introduces no Euler operator beyond element-create / face-create
for the wall and fans; the collapse uses the edge-collapse Euler operation
(§2.3) and the n-gon path uses dissolve-faces (§3). There is no split or join.

---

## 6. Element-count delta

Let `n = segments`. Counts depend on the cap flags **and** on how many rings
collapse to an apex. Write the configurations as (radii both non-zero =
frustum/cylinder) vs (one radius zero = cone).

**Frustum / cylinder (both radii non-zero):**

| Config | ΔV | ΔE | ΔF | ΔLoops | χ = V−E+F |
|---|---|---|---|---|---|
| Uncapped (open tube) | `2n` | `3n` | `n` | `4n` | `0` |
| n-gon caps (`cap_tris = false`) | `2n` | `3n` | `n + 2` | `6n` | `2` |
| Triangle-fan caps (`cap_tris = true`) | `2n + 2` | `5n` | `3n` | `10n` | `2` |

**Cone (exactly one radius zero — one ring collapsed to an apex):**

| Config | ΔV | ΔE | ΔF | ΔLoops | χ = V−E+F |
|---|---|---|---|---|---|
| Uncapped (open cone) | `n + 1` | `2n` | `n` | `3n` | `1` |
| n-gon cap (`cap_tris = false`) | `n + 1` | `2n` | `n + 1` | `4n` | `2` |
| Triangle-fan cap (`cap_tris = true`) | `n + 2` | `3n` | `2n` | `6n` | `2` |

Reading the Euler characteristics: the uncapped tube is an annulus (`χ = 0`);
the uncapped cone is a disc (`χ = 1`, one boundary loop at the open ring); every
capped form is a closed sphere-topology solid (`χ = 2`). For a cone, the *cap*
appears only on the open (non-collapsed) end — the collapsed end is a point, so
a capped cone has one apex and one cap, never two. The deltas are **additive**
over the prior mesh: create-cone never removes or modifies a pre-existing
element.

(Note the side-wall faces are quads for a frustum/cylinder but triangles on a
cone's collapsed end — that is why the cone configs have fewer edges and loops
than the corresponding frustum configs. `cap_tris` does **not** change this; it
governs only the caps.)

---

## 7. Edge cases

- **`segments = 0` — a no-op.** Like create-circle (and unlike create-grid's
  clamp), `segments = 0` builds **nothing** and returns immediately — no
  vertices, no centres, no faces. A parity implementation must reproduce the
  no-op, not clamp up.

- **`segments = 1` or `2` — degenerate.** The bare primitive does not clamp to a
  minimum of `3`. The editor layer clamps; the kernel does not. At `n = 2` the
  ring edges double up and the side faces have zero area. The result is
  ill-formed but structurally valid.

  At `n = 1` each ring is one vertex, so the side quad `(b_0, t_0, t_0, b_0)`
  repeats its corners. Uncapped, BMesh closes the bottom ring with an edge from
  `b_0` to itself. That edge breaks the distinct-endpoints rule
  ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §5.1). A debug build
  stops on the assert, and a release build leaves `b_0`'s disk cycle corrupt, so
  the raw count `(V, E, F) = (2, 2, 1)` is not a result to reproduce. A port
  should drop the repeated corners and build the wall as the 2-gon `(b_0, t_0)`
  on the rung edge, giving `(2, 1, 1)`.

  Capped, the counts are `(4, 3, 3)`. The three edges are the two cap spokes and the
  rung, and no edge joins a vertex to itself. BMesh's faces still repeat their corners:
  the wall is `(b_0, t_0, t_0, b_0)` and each cap is its centre followed by the ring
  vertex twice. A port that drops the repeated corners gets three 2-gons on the same
  three edges.

- **`radius1 = 0` xor `radius2 = 0` — a true cone (apex collapse).** Exactly one
  ring collapses to a single apex vertex; the side wall on that end becomes
  triangles and that end carries no cap (§2.3, §3). Use the cone count rows of
  §6, not the frustum rows. The apex lands at the transformed local axis point
  (`(0, 0, ∓h)` through `matrix`). The collapse also permutes the `verts.out`
  slot order — the apex is **not** at slot 0 — see §8.2 for the exact rule.

- **`radius1 = 0` and `radius2 = 0` — doubly degenerate spindle.** Both rings
  collapse; both collapse passes run over the same side faces, leaving a
  fully-degenerate result (the side faces collapse toward the two coincident
  apex points). This is pathological; a parity implementation must not crash on
  it, but the exact resulting topology is a don't-care (treat it like the
  `radius = 0` UV `NaN` of create-circle §4 / §7 — build without erroring,
  don't pin the output).

- **`radius1 = radius2` (non-zero) — a cylinder.** The side wall is a straight
  tube of equal-radius rings; otherwise identical to the truncated-cone case.
  Use the frustum count rows.

- **`depth = 0` — coplanar rings.** The two rings sit in the same `z = 0` plane.
  With distinct non-zero radii this is a flat washer/annulus (two concentric
  rings joined by a zero-height, in-plane wall); with equal radii the wall
  degenerates to zero area. Built without erroring; the topology counts are
  unchanged from the non-degenerate cases.

- **Negative `depth` — rings swapped.** A negative `depth` puts the bottom ring
  above the top ring. The topology and winding are unchanged (it is a per-vertex
  position effect only), the same way a mirror `matrix` flips facing without
  changing corner order.

- **Uncapped — no caps, but the wall still gets UVs.** With `cap_ends` unset
  there are no cap faces; `cap_tris` is ignored. Unlike create-circle, `calc_uvs`
  is **not** a no-op when uncapped — the side wall is unwrapped to the full UV
  square (§4).

- **`calc_uvs` set but no UV layer present.** The UV pass is skipped entirely
  (the flag never creates a layer). Same topology as `calc_uvs = false`.

- **Non-empty mesh.** Create-cone appends to existing geometry and never clears
  it; the cone is a disjoint island unless geometrically coincident with
  existing verts (which it still does not merge into).

- **No failure mode (for `segments ≥ 1`).** Any finite radii, depth, and matrix
  produce a valid result; `segments = 0` is the one input that builds nothing.

---

## 8. Equivalence and testing

Two create-cone implementations are compatible if, for matching parameters, the
post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)**. The observable contract:

- **Topology / counts** — the `ΔV / ΔE / ΔF / ΔLoops` of §6 for the relevant
  cap/radius configuration, and the connectivity: an `n`-quad wall between two
  `n`-cycles (frustum/cylinder), or an `n`-triangle wall fanning to one apex
  (cone); plus zero, one, or two caps (each a single n-gon or an `n`-triangle
  fan). A topology-only canonical form captures all of this directly. The
  frustum-vs-cone distinction (collapsed ring), the cap-vs-no-cap distinction,
  and the fan-vs-n-gon distinction are all genuine topological divergences, so
  the canonical form pins each without attribute machinery.

- **Positions** — each ring vertex at its transformed `(+r·sin, +r·cos, ∓h)`
  position (the non-negated `+sin`/`+cos` form fixed in §2.1, bottom ring at
  `-h` and top at `+h`), each apex/centre at the transformed axis point, within the
  comparison's position quantisation. The `radius1`/`radius2`/`depth`/`matrix`
  interaction and the zero-radius collapse are pinned by the position
  comparison.

- **Winding** — the side wall radially outward, each cap facing outward along
  its `±z` (§3). An orientation-sensitive comparison pins this; the clockwise
  ring layout (§2.1) is what an implementation must match to land the outward
  facing. A mirror `matrix` flips geometric facing without changing corner
  order — the corner sequence is the invariant.

- **UVs (when `calc_uvs` and a layer exists)** — the strip + cap-disc unwrap of
  §4. This axis is **only** captured if the canonical form captures the per-loop
  UV layer; a topology-only form does not see UVs, so a UV-decorated scaffold
  must use a layer-aware canonical form (`from_*_with_layers`) — the same
  canonical-coverage caveat as create-circle §8 and create-grid §8.

- **`verts.out` order** — for a frustum/cylinder (no ring collapses) the centre
  vertices first (when capped and surviving), then the ring vertices in segment
  order (each segment's bottom then top), per §1. For a **true cone** (one ring
  collapses) the order is permuted by the collapse — the apex is *not* at slot 0
  and the surviving ring is *not* in clean segment order — see §8.2 for the exact
  rule. Either way this is *not* captured by an isomorphism comparison; pinning
  the slot order needs an explicit index-by-index check against the slot-
  surfacing FFI (the same `verts.out` caveat as create-circle §8 and
  create-cube §8).

### 8.1 Strong A/B cases

- **Uncapped cylinder (headline).** Equal non-zero radii, uncapped — an open
  tube: `2n` verts, `3n` edges, `n` quad faces, no caps. The minimal pin of "two
  rings plus a wall".

- **n-gon-capped cylinder.** Equal radii, `cap_ends = true, cap_tris = false`:
  `2n` verts, `3n` edges, `n + 2` faces (wall quads + two n-gon caps), no
  interior centre vertices. Pins the cap dissolve.

- **Triangle-fan-capped cylinder (`cap_tris` contrast).** Same rings,
  `cap_tris = true`: `2n + 2` verts, `5n` edges, `3n` faces. Paired with the
  n-gon case this pins `cap_tris` as a genuine topological switch (the two
  capped forms differ in every count).

- **Truncated cone (frustum).** Distinct non-zero radii, e.g. `radius1 = 2,
  radius2 = 1` — same counts as the cylinder but the two rings sit at different
  radii; the position comparison separates a frustum from a cylinder. Pins the
  two-radius parametrisation.

- **True cone (apex collapse).** `radius1 = 0, radius2 = 1`, uncapped — `n + 1`
  verts (one apex + top ring), `2n` edges, `n` triangle faces. Paired with the
  frustum case, this pins the §2.3 collapse: a regression that left the bottom
  ring uncollapsed would diverge on every count (`2n` vs `n + 1` verts). A
  capped variant (`cap_ends = true`) pins that the cap appears only on the open
  end (`n + 1` verts / `2n` edges / `n + 1` faces for the n-gon cap).

- **`depth` separation.** Two builds at distinct depths (e.g. `1` and `3`) — the
  ring `z` positions move; the position comparison pins the `±depth/2`
  placement.

- **Transform applied.** A non-identity `matrix` (translate + rotate, or
  non-uniform scale) — every vertex at its transformed position. Pins the §2.4
  per-vertex transform.

- **Append onto a populated mesh (additive contract).** Build a cone on a mesh
  carrying an unrelated island; the result is the prior island **plus** the
  cone, additive counts, no merge — mirrors the create-circle / create-cube
  additive precedents.

- **`calc_uvs` strip + caps (documented, layer-aware).** With a per-loop UV
  layer registered, build a capped cylinder with `calc_uvs = true` and compare a
  layer-aware canonical form: the wall strip and the two cap discs land on both
  sides. Pinned only when the canonical form captures the UV layer (§8); the
  natural UV-axis follow-up.

### 8.2 Collapsed-cone `verts.out` slot order

For a frustum or cylinder the `verts.out` order is the clean, intuitive one of
§1 and §8: optional centres first, then each segment's bottom-then-top in
segment order. **A true cone breaks that clean order.** It is worth being
precise about *why*, because the resulting slot order is neither apex-first nor
segment-ordered, and a naive "mint the apex, then fan the ring" implementation
will *not* reproduce it.

**Why it diverges.** The reference operator does not special-case a zero-radius
ring during construction. It always lays down the **full `2n`-vertex double
ring** (plus the two optional centres) in creation order — `b_0, t_0, b_1, t_1,
…` — wires the whole wall and caps, and only *then* collapses a zero-radius ring
by a run of edge-collapse Euler operations (§2.3), one per tracked side face,
each merging one redundant ring vertex into a single survivor. The output slot
is filled by scanning the mesh's surviving flagged vertices in its **internal
vertex-storage order**. For a non-collapsed build that storage order *is*
creation order, giving the clean §1 layout. But the collapse **frees** the
`n − 1` redundant ring vertices, and the kernel's seam cleanup then frees and
re-creates a handful of the *surviving* vertices as it resolves the degenerate
closing face; those re-created vertices are handed **recycled** (lower) storage
slots. The net effect is a deterministic but non-obvious permutation: a short
**reversed prefix** of the surviving ring, the apex dropped into the interior
(bottom collapse) or pushed to the very end (top collapse), and the rest of the
ring trailing in ascending segment order.

**The exact rule (uncapped or n-gon-capped, on a fresh mesh).** Let
`n = segments`. An n-gon cap collapses its own centre away, so an n-gon-capped
cone produces the *same* order as the uncapped cone (the collapsed end never
keeps a centre; the open end's n-gon centre is dissolved).

- **Bottom ring collapses (`radius1 = 0`).** The surviving ring is the top ring
  `t_0 … t_{n−1}` and the apex is the single surviving collapsed-bottom vertex.
  With `k = floor((n − 1) / 2)`:

  ```
  slot:   0        … k-1     k       k+1      … n
  vert:   t_{k-1}  … t_0     APEX    t_k      … t_{n-1}
          └─ first k tops, reversed ─┘ apex  └─ rest ascending ─┘
  ```

- **Top ring collapses (`radius2 = 0`).** The surviving ring is the bottom ring
  `b_0 … b_{n−1}` and the apex is the surviving collapsed-top vertex. With
  `k = floor(n / 2)`, the apex is pushed to the **last** slot:

  ```
  slot:   0        … k-1     k        … n-1      n
  vert:   b_{k-1}  … b_0     b_k      … b_{n-1}  APEX
          └─ first k bottoms, reversed ─┘        apex last
  ```

The two cases use a *different* `k` (`floor((n−1)/2)` vs `floor(n/2)`) and place
the apex differently (interior vs last) because each ring's bottom vertex is
created just before its paired top vertex, so a collapsed-bottom apex settles
among the earlier storage slots while a collapsed-top apex settles at the end.

Worked example, `n = 6`:

```
radius1 = 0:   [ t_1, t_0, APEX, t_2, t_3, t_4, t_5 ]   (k = 2, apex at slot 2)
radius2 = 0:   [ b_2, b_1, b_0, b_3, b_4, b_5, APEX ]   (k = 3, apex at slot 6)
```

**Fan-capped variant (`cap_ends = true, cap_tris = true`).** The collapsed end's
centre is killed, but the **open** end's fan centre survives and joins
`verts.out`, slotting in next to the apex:

- **Bottom collapse:** `k = floor(n / 2) − 1`; the surviving top centre lands
  **immediately after** the apex:
  `[ t_{k-1} … t_0, APEX, CENTRE_top, t_k … t_{n-1} ]`.
- **Top collapse:** `k = floor(n / 2)`; the surviving bottom centre lands
  **right after the reversed prefix**, the apex still last:
  `[ b_{k-1} … b_0, CENTRE_bottom, b_k … b_{n-1}, APEX ]`.

  Worked example, `n = 6` fan caps:
  `radius1 = 0 → [ t_1, t_0, APEX, CENTRE_top, t_2, t_3, t_4, t_5 ]`;
  `radius2 = 0 → [ b_2, b_1, b_0, CENTRE_bottom, b_3, b_4, b_5, APEX ]`.

> **This slot order is an artifact, not a clean semantic contract.** It is a
> deterministic *consequence* of BMesh's build-full-ring-then-collapse strategy
> plus the storage recycling its Euler collapse triggers on a freshly built
> mesh. The surviving **topology, positions, and winding are fully pinned by the
> isomorphism comparison** (§8) and are the real contract; the precise
> collapsed-ring slot permutation above is fragile (it depends on the
> vertex-pool's free-slot recycling, hence on the mesh being freshly built) and
> is not something a re-implementation should feel obliged to reproduce. An
> implementation that mints the apex directly and emits a clean apex-then-ring
> order is **topologically correct** and differs from the reference *only* on
> this unpinned slot axis. Match the permutation above only if byte-identical
> `verts.out` slot order is explicitly required; otherwise treat the collapsed
> cone's slot order as a don't-care, exactly as the position/winding comparison
> already does.

---

## 9. Relationship to neighbouring operators

- **[`CREATE_CIRCLE.md`](CREATE_CIRCLE.md)** is the single-ring member of the
  family and the direct ancestor of create-cone: a cone is, in effect, two
  circles (rings of possibly different radii) joined by a side wall, reusing the
  ring layout, the optional centre apex, the fan-vs-n-gon cap choice, and the
  per-vertex transform. The two differences to keep straight are create-cone's
  **sign-convention twist** (clockwise rings, §2.1) and its **apex collapse**
  (a zero-radius ring becomes a point, §2.3) — neither of which create-circle
  has.

- **[`CREATE_CUBE.md`](CREATE_CUBE.md)** and
  **[`CREATE_GRID.md`](CREATE_GRID.md)** are the box and lattice members of the
  same constructive family; all share the per-vertex-matrix transform, the
  edge-reusing face-create, the optional default UV unwrap, and the additive-
  append discipline.

- **The face-create primitive**
  ([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion") builds the wall
  and cap faces; the **edge-collapse** Euler operation performs the apex
  collapse (§2.3) and **dissolve-faces** turns a fan cap into an n-gon (§3) —
  the two places create-cone performs Euler surgery beyond bare creation.
