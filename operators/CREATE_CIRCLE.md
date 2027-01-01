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
| `segments` | int | The **number of vertices** on the ring — equivalently the number of sides of the polygon. A `segments` of `0` makes the operator a **no-op** (it returns having built nothing, §7); there is **no** clamp-to-minimum at the kernel level (unlike create-grid, which clamps segment counts up to 1, [`CREATE_GRID.md`](CREATE_GRID.md) §7). Values of `1` or `2` are accepted but produce degenerate output, and a negative value makes at most a lone centre vertex (§7); the editor-facing add-operator clamps `segments` to a sensible minimum of `3`, but the bare primitive does not. |
| `radius` | float | The **radius** of the circle before transform — the distance from the local origin to each ring vertex. The untransformed ring lies on the circle of radius `radius` in the `z = 0` plane, centred on the local origin (§2). This is a *radius*, not a diameter: the editor-facing add-operator historically presents the size as a **diameter** (or a radius, depending on the UI preference), but at the kernel/BMOP level the parameter is the radius, and `diameter = 2 · radius`. A `radius` of `0` collapses every ring vertex onto the centre (§7). |
| `cap_ends` | bool | When set, the ring is **filled** with a cap face (a disc); when unset, only the ring of vertices and edges is built (an open wire loop, no face — §3). |
| `cap_tris` | bool | Only meaningful when `cap_ends` is set. When set, the cap is a **triangle fan** from a central vertex to each ring edge (`segments` triangles); when unset, the cap is a single **n-gon** spanning the whole ring for `segments ≥ 3` (§3.3), and stays a fan at `1` and `2` (§7). Ignored entirely when `cap_ends` is unset. |
| `matrix` | 4×4 matrix | An affine transform applied to **every** vertex position (the centre, when present, and every ring vertex) after it is placed at its local circle position (§2.3). The identity matrix leaves the circle flat in the xy-plane centred on the origin; a rotation/translation/scale matrix orients and places it arbitrarily. This is the only mechanism the operator offers for positioning. |
| `calc_uvs` | bool | When set **and** the mesh carries a per-loop UV (2-component float) customdata layer **and** the ring is capped (`cap_ends`), populate that layer with a default radial unwrap (§4). When unset, when no such layer exists, or when the ring is uncapped, no UVs are written. |

The operator emits one output slot:

| Output slot | Type | Meaning |
|---|---|---|
| `verts.out` | a vertex element buffer | Every vertex the operator created that is still in the mesh, in storage order (§3.5): the `segments` ring vertices, plus the centre where the cap stays a fan (§2.2). Empty for a zero or negative `segments` (§7). The created edges and faces are *not* surfaced in an output slot; a caller that wants them iterates the verts' incidence or the mesh's new geometry. |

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
face's right-hand-rule normal points toward `+z` (§3).

**Sine and cosine.** Do not pass `θ_a` to the sine and cosine functions. Measure the angle from
the nearest axis instead, which gives an angle `x` of at most 45 degrees, and get both values from
`sin x` and `cos x`:

| Vertices | `x`, as `2π` times the fraction | `sin θ_a` | `cos θ_a` |
|---|---|---|---|
| `8a < n` | `a / n` | `sin x` | `cos x` |
| `n ≤ 8a < 3n` | `(n − 4a) / 4n` | `cos x` | `sin x` |
| `3n ≤ 8a < 5n` | `(n − 2a) / 2n` | `sin x` | `−cos x` |
| `5n ≤ 8a < 7n` | `(4a − 3n) / 4n` | `−cos x` | `sin x` |
| `7n ≤ 8a` | `(a − n) / n` | `sin x` | `cos x` |

`x` can be negative. At a quarter turn it is 0, so the vertex is exactly on its axis, and points
that mirror each other across an axis have equal coordinates up to sign.

**Operations.** The position is reproducible to the last bit. Every value is `f32`, every
operation rounds on its own, and a multiply and an add are never fused:

1. Compute the numerator and the denominator of the fraction as integers, and divide them as `f32`.
2. Multiply the quotient by `2π`, rounded to `f32`. This gives `x`.
3. Take the `f32` sine and cosine of `x`, and pick and negate them by the table. Call the C
   library's `sinf` and `cosf`, as BMesh does. Another implementation can round some values
   differently.
4. Multiply by the radius: `local.x = −r · sin θ_a` and `local.y = r · cos θ_a`.
5. Apply `matrix` (§2.3). With its columns `m0` to `m3`, each component is
   `((m0 · local.x + m1 · local.y) + m2 · local.z) + m3`. Keep the terms that are 0, because
   adding them turns a `−0` into `0`.

Divide before multiplying by `2π`. At radius 1, the circles with 1 to 64, 100, 128, 360 and 1000
segments have 3668 points. `2π · p / q`, with the product first, gives other bits at 1080 of them,
and computing `x` in `f64` at 1510. The sine and cosine of `θ_a` itself differ at 3028, by up to
`6.1e-7`. At two segments a last bit can change a cone's UVs, because the sign of a rounded normal
picks the centre of each flat face ([`CREATE_CONE.md`](CREATE_CONE.md) §4).

For `n = 8`, seen from `+z` with `+x` to the right, the indices run down the left
side and back up the right:

```
                 0   (0, +r)
            1         7
  (-r, 0)  2     c     6  (+r, 0)
            3         5
                 4   (0, -r)
```

Vertices `1` and `7` are on the upper diagonals, and `2` and `6` are on the
horizontal axis. `c` is the centre vertex, which only some results have (§2.2).

### 2.2 The optional centre vertex

When `cap_ends` is set and `segments` is not zero, a centre vertex is created at
the local origin, mapped through `matrix` like every other vertex. It is the first
element made. Both capped modes build the triangle fan around it (§3.2). Whether it
stays depends on the mode and on `n`:

| Mode | `n ≥ 3` | `n = 1` or `2` |
|---|---|---|
| uncapped | never made | never made |
| n-gon cap | deleted when the fan is dissolved (§3.3) | stays, because the fan is not dissolved (§7) |
| fan cap | stays | stays |

For a negative `segments`, a capped call leaves only the centre (§7).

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

The order in which elements are made decides their slots
([`BMESH.md`](../BMESH.md) §3, *Storage order*), and later walks over the mesh
follow the slots. A port must make them in the order given here. Below, `c` is the
centre, `v_a` is ring vertex `a`, and an edge `(x, y)` stores `x` as its first end
and `y` as its second.

### 3.1 The ring

For `a = 0, 1, …, n − 1`:

1. Make `v_a`.
2. If `a ≥ 1`, make the ring edge `(v_a, v_{a−1})`, with the new vertex first.
3. If `a ≥ 1` and the ring is capped, make the triangle `T_a` (§3.2).

Then close the ring with the edge `(v_0, v_{n−1})`. Here the older vertex comes
first. Both kinds of ring edge are made without looking for an edge that already
joins the two vertices, which matters at `n = 2` (§7). If the ring is capped, the
closing triangle `T_n` comes last.

Uncapped, this is the whole result: `n` vertices and `n` wire edges. The first
edge of `v_0` and of `v_1` is `(v_1, v_0)`. For `a ≥ 2` the first edge of `v_a` is
`(v_a, v_{a−1})`. A cap changes none of these, because each vertex gets its ring
edge before any spoke.

### 3.2 The fan

`T_a` has the corners `(c, v_{a−1}, v_a)` for `1 ≤ a ≤ n − 1`, and `T_n` has the
corners `(c, v_{n−1}, v_0)`. The first corner is always on the centre. The ring
runs counter-clockwise seen from `+z` (§2.1), so the triangles do too, and their
normals point to `+z`.

A triangle reuses an edge that already joins two of its corners and makes the ones
that are missing. It takes its sides in this order: last corner to first, first to
second, second to third. So for a triangle `(c, p, q)`:

1. the spoke `(q, c)`, with the ring vertex first;
2. the spoke `(c, p)`, with the centre first;
3. the ring edge between `p` and `q`, which is already there.

Only `T_1` makes two spokes. Each later `T_a` makes `(v_a, c)`, and `T_n` makes
none. The edges are therefore made in this order:

```
(v_1, v_0)  (v_1, c)  (c, v_0)        with T_1
(v_2, v_1)  (v_2, c)                  with T_2
(v_3, v_2)  (v_3, c)                  with T_3
   ...
(v_0, v_{n−1})                        the closing edge, then T_n
```

The first edge of `c` is `(v_1, c)`, and its disk cycle continues with `(c, v_0)`,
`(v_2, c)`, `(v_3, c)` and so on. With `cap_tris` set, this is the whole result.

### 3.3 The n-gon

With `cap_tris` clear, the operator paints the UVs (§4) and then runs
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) on the `n` triangles, listed in storage
order. For `n ≥ 3` they become one face:

- **Its slot.** The n-gon is made while the whole fan is still there, so it takes
  none of the slots that the fan uses. On a mesh with no free slots it is stored
  after the last triangle, and the `n` slots before it are left free.
- **Its first corner.** The union starts at the ring edge of the first triangle
  listed, which is the one in the lowest face slot. If that is `T_a`, the n-gon is
  `(v_{a−1}, v_a, v_{a+1}, …)`, with the indices taken modulo `n`. The winding is
  the fan's. If no face slot was free before the call, `T_1` is the lowest and the
  n-gon starts at `v_0`. Otherwise any triangle can be the lowest (§3.4).
- **Its edges.** The ring edges stay, in their slots and with their ends as they
  were.

Then the centre is deleted, and the spokes and triangles go with it. The slots are
freed in this order:

1. Take the spokes in the disk order of `c`: `(v_1, c)`, `(c, v_0)`, `(v_2, c)`,
   `(v_3, c)`, …, `(v_{n−1}, c)`.
2. For each spoke, free the triangles that are still on it, the one made later
   first. Then free the spoke.
3. Free `c`.

Two triangles are on `(v_1, c)`, so `T_2` goes first and then `T_1`. `(c, v_0)`
takes `T_n` with it. Each later spoke `(v_a, c)` takes `T_{a+1}`, unless that is
`T_n`, which has gone. The faces are freed in the order

```
T_2, T_1, T_n, T_3, T_4, …, T_{n−1}
```

For `n = 3` this is `T_2, T_1, T_3`. New elements take these slots in reverse, the
last freed first. The call leaves `n` face slots, `n` edge slots and one vertex
slot free, besides any that were free before and that it did not use.

For `n = 4` on an empty mesh the slots are:

| Slot | Vertices | Edges | Faces |
|---|---|---|---|
| 0 | `c`, freed | `(v_1, v_0)` | `T_1`, freed second |
| 1 | `v_0` | `(v_1, c)`, freed first | `T_2`, freed first |
| 2 | `v_1` | `(c, v_0)`, freed second | `T_3`, freed fourth |
| 3 | `v_2` | `(v_2, v_1)` | `T_4`, freed third |
| 4 | `v_3` | `(v_2, c)`, freed third | the n-gon |
| 5 | | `(v_3, v_2)` | |
| 6 | | `(v_3, c)`, freed fourth | |
| 7 | | `(v_0, v_3)` | |

The next new vertex takes slot 0, the next four edges take 6, 4, 2 and 1, and the
next four faces take 2, 3, 0 and 1.

A port can make the n-gon without building the fan only if it leaves the same
slots used and free, in the same order, and starts the n-gon at the same corner.
Building the fan and dissolving it is the direct way to get this.

### 3.4 Slots that were free before the call

Every element made in §3.1 to §3.3 takes the most recently freed slot of its kind
that is still free, or a new slot at the end when there is none. The order in which
elements are made does not change, so the order of the slots can be any.

Take a mesh whose faces 1 and 2 were deleted in that order, and where slot 4 is the
first one never used. With `n = 3` and the n-gon cap, `T_1` takes slot 2, `T_2`
slot 1, `T_3` slot 4 and the n-gon slot 5. `T_2` is in the lowest slot, so the n-gon
is `(v_1, v_2, v_0)`. The dissolve then frees the slots 1, 2 and 4, and the next
face takes slot 4.

### 3.5 The order of `verts.out`

`verts.out` lists the vertices in storage order. If no vertex slot was free before
the call, this is the order in which they were made: `c` first where it stays, then
`v_0, v_1, …`. If some were free, the vertices come in the order of the slots they
took. The centre is then not always first, and the ring can be out of its angular
order.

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
(2) the painting may be done at any point after the cap exists. The operator
paints the fan before it dissolves it (§3.3). Each corner of the n-gon then copies
its data from the fan's corner on the same ring edge and vertex, so the n-gon has
the UVs that painting it directly would give.

The same formula applies at one and two segments, where every cap is a fan. §7
lists the UVs.

**A matrix without an inverse.** `matrix` is inverted by the rule in
[`TRANSFORM.md`](TRANSFORM.md) §4.1, which gives all zeros when there is no inverse.
`diag(1, 1, 0)`, `diag(0, 1, 1)` and the all-zeros matrix have none. Every position
then maps back to `(0, 0)`. With a non-zero `radius`, every corner of the cap gets
`(0.5, 0.5)`. Under a uniform scale of `1e-4` or `1e-5` the UVs are those of the identity.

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

    // The centre comes first (§2.2).
    let centre = if params.cap_ends {
        Some(mesh.vertex_create(params.matrix.transform_point(vec3(0.0, 0.0, 0.0)), None))
    } else {
        None
    };
    if n < 0 {
        return Vec::new(); // the centre stays, and is not returned (§7)
    }

    // Ring vertices, evenly spaced and wound CCW from +z (§2.1), each
    // transformed at creation (§2.3). Ring edges + optional fan triangles
    // are wired as the sweep proceeds (§3).
    let mut ring = Vec::with_capacity(n as usize);
    let mut fan = Vec::new();
    for a in 0..n {
        let (sin, cos) = sin_cos_of_turn(a, n); // the table of §2.1
        let local = vec3(-r * sin, r * cos, 0.0);
        let v = mesh.vertex_create(params.matrix.transform_point(local), None);
        if let Some(&prev) = ring.last() {
            // The new vertex is the first end, and no edge is looked up (§3.1).
            mesh.edge_create(v, prev);
            if let Some(c) = centre {
                fan.push(mesh.face_create_verts(&[c, prev, v], /*reuse_edges=*/ true));
            }
        }
        ring.push(v);
    }

    // Close the ring, here with the older vertex first, and then the fan (§3.1).
    // At n = 1 a port leaves out the self-edge and the corner on it (§7).
    let (first, last) = (ring[0], ring[ring.len() - 1]);
    if n > 1 {
        mesh.edge_create(first, last);
    }
    if let Some(c) = centre {
        let closing = if n > 1 { vec![c, last, first] } else { vec![c, first] };
        fan.push(mesh.face_create_verts(&closing, /*reuse_edges=*/ true));
    }

    // Optional radial UV unwrap on the cap, if a UV layer exists (§4). The fan is
    // painted before the dissolve, and the n-gon's corners copy its UVs.
    if params.cap_ends && params.calc_uvs {
        if let Some(uv) = mesh.loop_uv_layer() {
            paint_circle_uvs(mesh, &fan, uv, &params.matrix, r);
        }
    }

    // The n-gon cap dissolves the fan, with its faces in storage order (§3.3). At
    // n = 1 and 2 the dissolve finds nothing to merge, and the centre stays (§7).
    let mut created: Vec<Vertex> = centre.into_iter().chain(ring).collect();
    if params.cap_ends && !params.cap_tris {
        mesh.sort_by_storage(&mut fan);
        mesh.dissolve_faces(&fan);
        created.retain(|&v| mesh.is_live(v));
    }

    // Face normals are computed for the new faces; selection flush is the
    // wrapper's post-pass, not part of the bare primitive (§1).
    mesh.sort_by_storage(&mut created); // `verts.out` (§3.5)
    created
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

The counts depend on `segments` (`n`) and the two cap flags. The formulas and the
Euler checks below hold for `n ≥ 3`. For smaller values, zero and negative ones
included, see §7.

**Uncapped (`cap_ends = false`)**, a bare wire loop:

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

- **`segments = 2`.** The steps of §3.1 and §3.2 run unchanged. The closing edge
  does not reuse the first ring edge, so two parallel edges join `v_0` and `v_1`.
  On a mesh with no free slots:

  | | Uncapped | Either cap |
  |---|---|---|
  | `(V, E, F)` | `(2, 2, 0)` | `(3, 4, 2)` |
  | vertices | `v_0`, `v_1` | `c`, `v_0`, `v_1` |
  | edges | `(v_1, v_0)`, `(v_0, v_1)` | `(v_1, v_0)`, `(v_1, c)`, `(c, v_0)`, `(v_0, v_1)` |
  | faces | none | `(c, v_0, v_1)`, `(c, v_1, v_0)` |
  | `verts.out` | `v_0`, `v_1` | `c`, `v_0`, `v_1` |

  Each triangle looks up the edge between `v_0` and `v_1` and finds the first one,
  `(v_1, v_0)`. Both triangles are on it, and the closing edge stays a wire. The
  first edge of `v_0` and of `v_1` is `(v_1, v_0)`, and the first edge of `c` is
  `(v_1, c)`. With `calc_uvs` and a UV layer, every corner on `c` gets
  `(0.5, 0.5)`, on `v_0` `(0.5, 1)` and on `v_1` `(0.5, 0)`.

  The n-gon cap gives the same mesh as the fan cap. Each side of the two triangles
  has both of them on it, so their union has no boundary edge to build a face from.
  The join is declined ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.3) and both
  triangles stay, with the centre. Nothing is freed.

- **`segments = 1`.** The closing edge joins `v_0` to itself. On a mesh with no free
  slots BMesh gives:

  | | Uncapped | Either cap |
  |---|---|---|
  | `(V, E, F)` | `(1, 1, 0)` | `(2, 2, 1)` |
  | vertices | `v_0` | `c`, `v_0` |
  | edges | `(v_0, v_0)` | `(v_0, v_0)`, `(v_0, c)` |
  | faces | none | `(c, v_0, v_0)` |
  | `verts.out` | `v_0` | `c`, `v_0` |

  The corners of the face are on the edges `(v_0, c)`, `(v_0, v_0)` and `(v_0, c)`,
  and their UVs are `(0.5, 0.5)`, `(0.5, 1)` and `(0.5, 1)`. The first edge of `v_0`
  is the self-edge, and the first edge of `c` is the spoke. The n-gon cap is not
  dissolved here either: a region of one face is skipped
  ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §3.1).

  Do not reproduce the self-edge or the repeated corner on it. The self-edge breaks
  the rule that an edge has two distinct ends
  ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §5.1). A port leaves
  both out, as create-cone does ([`CREATE_CONE.md`](CREATE_CONE.md) §7), and keeps
  the rest:

  | | Uncapped | Either cap |
  |---|---|---|
  | `(V, E, F)` | `(1, 0, 0)` | `(2, 1, 1)` |
  | edges | none | `(v_0, c)` |
  | faces | none | `(c, v_0)`, both corners on the spoke |
  | `verts.out` | `v_0` | `c`, `v_0` |

  The corners' UVs are `(0.5, 0.5)` and `(0.5, 1)`. The spoke is then the first edge
  of both vertices, and uncapped `v_0` has no edge. BMesh's self-edge takes an edge
  slot before the spoke does. A port takes none for it, so the spoke gets that slot.

- **Negative `segments`.** Only zero returns before anything is made. With a cap, the
  centre is made, the ring loop does not run, and the operator returns. The mesh has
  one new loose vertex, at the transformed origin, and `verts.out` is empty.
  Uncapped, nothing is made.

- **Callers.** The editor-facing add-operator raises `segments` to at least `3`. The
  bare primitive does not, and a port must not panic or return an error for a
  smaller value.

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

- **No failure mode.** There is no precondition a caller can violate. Any finite
  `radius` and any finite matrix produce a circle for `segments ≥ 1`.

---

## 8. Equivalence and testing

Two create-circle implementations are compatible if, for matching parameters,
the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** and store their elements in the
same order. The observable contract:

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
  `radius = 0` collapse) is pinned by the position comparison. The quantisation
  hides the rule of §2.1, so compare ring positions by their bits as well.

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

- **Storage order**: the places of the vertices, edges and faces, the two ends of each
  edge in order, each face's first corner, each vertex's first edge, and the slots
  left free with the order in which they are reused (§3). An isomorphism comparison
  sees none of this. Compare the meshes by place in storage, then make loose
  elements of each kind until every free slot is used, and compare their places.

- **`verts.out` order**: storage order (§3.5). Compare the buffers index by index, on
  a mesh with free vertex slots as well as on one with none, where storage order and
  creation order are the same.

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

- **`calc_uvs` radial net.** With a per-loop UV layer on the mesh, build a capped
  circle with `calc_uvs = true` and compare the UV of every corner.

- **Slots.** For each cap mode at 3, 4 and 8 segments, compare storage order as
  described in §8. Repeat on a mesh with free slots of each kind, deleted so that
  `T_1` does not take the lowest one. Otherwise an n-gon that always starts at `v_0`
  passes.

- **Low and negative `segments`.** Build each cap mode at 2, 1 and −1 segments and
  compare with the tables of §7.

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
  by a side wall, with the same even spacing and the same optional cap. Its rings
  run clockwise seen from `+z`, where create-circle's runs counter-clockwise
  ([`CREATE_CONE.md`](CREATE_CONE.md) §2.1). Create-circle is the simplest round
  constructor and the clearest example of the "evenly-spaced ring + optional
  fan-or-n-gon cap" pattern the curved constructors build on.

- **The face-create primitive**
  ([`BMESH_API.md`](../BMESH_API.md) §3 "Creation and deletion") builds the fan
  triangles, and the **dissolve-faces** region-merge turns the fan
  into an n-gon for the `cap_tris = false` path (§3) — the one place
  create-circle performs Euler surgery beyond bare creation, distinguishing it
  from create-grid and create-cube, which only *create* faces.
