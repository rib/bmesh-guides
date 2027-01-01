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
| `segments` | int | The **number of vertices in each ring** — equivalently the number of sides of the cone's cross-section. A `segments` of `0` makes the operator a **no-op** (it returns having built nothing, §7); there is **no** clamp-to-minimum at the kernel level. Values of `1` or `2` are accepted but produce degenerate output, and a negative value has no BMesh result (§7). Both rings always carry the *same* `segments`. |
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
| `verts.out` | a vertex element buffer | **Every** surviving vertex the operator created and marked — the two centre vertices (when `cap_ends` is set and they survive), plus the ring vertices that survive the apex collapse. The created edges and faces are not surfaced; a caller iterates the verts' incidence for them. They are listed in storage order. If no vertex slot was free before the call, that is the order in which they were made: the two centres, then the bottom and the top vertex of each segment in turn, less those that are gone (§3.1, §8.2). |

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

Take `sin θ_a` and `cos θ_a` from the table in [`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) §2.1, and
compute the positions with the operations listed there. Only step 4 differs: both products are
positive, `r1 · sin θ_a` and `r1 · cos θ_a` for the bottom ring and the same with `r2` for the top
one. `h` is `0.5 · depth`. The sine and cosine are computed once and used for both rings.

For `n = 8`, seen from `+z` with `+y` up and `+x` to the right:

```
   bottom ring (z = -h)              top ring (z = +h)

            b_0                               t_0
     b_7     ●     b_1                 t_7     ●     t_1
         ●       ●                         ●       ●

   b_6 ●           ● b_2             t_6 ●           ● t_2

         ●       ●                         ●       ●
     b_5     ●     b_3                 t_5     ●     t_3
            b_4                               t_4

   radius r1                         radius r2
```

Here `b_7` and `t_7` are the vertices `n − 1`.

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

So `radius1 = 0` yields a cone with its point at the bottom (apex at `z = -h`) and
`radius2 = 0` a cone with its point at the top. A frustum keeps `2n` ring vertices and
quad side faces. For `n ≥ 2`, with both radii zero the two rings collapse, no face is left, and the
result is one edge between two vertices (§7).

The ring is collapsed with the edge-collapse operation
([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5), in the order given in
§3.2. A port can build the collapsed end directly only if it leaves the same slots used
and free, in the same order, with the same first corners and first edges. Building both
rings and collapsing one is the direct way to get this.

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
fan's `n` triangles merge into one `n`-gon spanning that ring, and the
centre is then deleted with its spokes and triangles (§3.3). The dissolve targets **only** the cap faces
(the side-wall quads are never part of a cap fan), so the wall is untouched —
the result is the side wall plus one `n`-gon per capped end. §3.3 gives the order.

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

### 3.1 The order of creation

The order in which elements are made decides their slots
([`BMESH.md`](../BMESH.md) §3, *Storage order*). An edge `(x, y)` stores `x` as its first
end and `y` as its second. Number the segments `1` to `n`. Segment `a` spans the rungs
`a − 1` and `a`, and segment `n` spans the rungs `n − 1` and `0`. Its faces are `B_a`
(bottom cap), `U_a` (top cap) and `W_a` (wall).

1. If capped, make `centre_bottom`, then `centre_top`.
2. Make `b_0`, then `t_0`.
3. For `a = 1, …, n − 1`: make `b_a`, then `t_a`, then the faces of segment `a`.
4. Make the faces of segment `n`.

The faces of a segment are made in the order `B_a`, `U_a`, `W_a`, or only `W_a` when
uncapped. With `p` for the rung `a − 1` and `q` for the rung `a`:

```
B_a = (centre_bottom, b_p, b_q)
U_a = (centre_top, t_q, t_p)
W_a = (b_p, t_p, t_q, b_q)
```

Each face keeps its first corner as written here until a collapse removes that corner. A
face reuses an edge that already joins two of its corners and makes the missing ones. It
takes its sides in this order: last corner to first, first to second, second to third, and
so on. The corner listed first in each pair becomes the first end of a new edge. This
gives the edges:

| Segment | Uncapped | Capped |
|---|---|---|
| `1` | `(b_1, b_0)`, `(b_0, t_0)`, `(t_0, t_1)`, `(t_1, b_1)` | `(b_1, centre_bottom)`, `(centre_bottom, b_0)`, `(b_0, b_1)`, `(t_0, centre_top)`, `(centre_top, t_1)`, `(t_1, t_0)`, `(b_0, t_0)`, `(t_1, b_1)` |
| `2 ≤ a ≤ n − 1` | `(b_a, b_{a−1})`, `(t_{a−1}, t_a)`, `(t_a, b_a)` | `(b_a, centre_bottom)`, `(b_{a−1}, b_a)`, `(centre_top, t_a)`, `(t_a, t_{a−1})`, `(t_a, b_a)` |
| `n`, for `n ≥ 3` | `(b_0, b_{n−1})`, `(t_{n−1}, t_0)` | `(b_{n−1}, b_0)`, `(t_0, t_{n−1})` |

A cap reaches each ring edge before the wall does, so the two ends of a ring edge are
stored the other way round than in an uncapped cone. The rungs are the same in both.

Each new edge goes to the back of the disk cycle of its two ends, so the first edge of a
vertex is the first one in this order that touches it. When that edge is freed, the next
one in the disk cycle becomes the first
([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5). Below, `e_a` is the bottom ring
edge of segment `a`, `f_a` its top ring edge, and `rung_a` the edge between `b_a` and
`t_a`.

Every element takes the most recently freed slot of its kind that is still free, or a new
slot at the end. Free slots from before the call change which slots are taken. They do not
change the order of creation, or anything in §3.2 and §3.3 except where the lowest slot is
named. They also change how the UV strip is laid out (§4).

### 3.2 Collapsing a ring

The UVs are painted first (§4). Then, for `radius1 = 0`:

1. If capped, delete `centre_bottom`. Take its spokes in disk order: `(b_1, centre_bottom)`,
   `(centre_bottom, b_0)`, `(b_2, centre_bottom)`, and so on up to `b_{n−1}`. For each,
   free the cap triangles still on it, the one made later first, and then the spoke. Free
   the centre last. The faces go in the order `B_2, B_1, B_n, B_3, …, B_{n−1}`.
2. For `a = 1, …, n − 1`, collapse the edge under the last corner of `W_a`, and delete the
   vertex of that corner. That is the edge `e_a`, except in the last step for `n ≥ 3`, where it
   is `e_n`, because `e_{n−1}` has been spliced into it. `b_a` is merged into `b_0`.

Then, for `radius2 = 0`:

1. If capped, delete `centre_top` in the same way. Its spokes come in the order
   `(t_0, centre_top)`, `(centre_top, t_1)`, `(centre_top, t_2)`, and so on, so the faces go
   in the order `U_n, U_1, U_2, …, U_{n−1}`.
2. For `a = 1, …, n − 1`, collapse the edge under the second corner of `W_a`, and delete
   the vertex of that corner. That is the edge `f_a`, and `t_{a−1}` is merged into `t_a`.

`W_n` is not in either loop. It loses its corner in the last step, because by then it is on
the same edge as `W_{n−1}`.

Each collapse is the one of
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5 with `delete`,
`check_double` and `kill_degenerate_faces` set. It makes no element. The apex is a vertex
that the sweep made: `b_0` at the bottom, and `t_{n−1}` at the top.

With one radius zero, a collapse frees no face. Each edge that moves keeps its slot, and
the apex takes the place of the vertex that is gone as the same end of it. The slots are
freed in this order:

| | Bottom ring | Top ring |
|---|---|---|
| vertices | `b_1, …, b_{n−1}` | `t_0, …, t_{n−2}` |
| edges, `n ≥ 3` | `e_1, …, e_n` | `f_1, …, f_{n−2}, f_n, f_{n−1}` |
| edges, `n = 2` | `e_1` | `f_1` |
| disk cycle of the apex | `rung_0`, then `rung_1, …, rung_{n−1}` | `rung_{n−1}`, then `rung_{n−2}, …, rung_0` |

The step `a = n − 2` frees two edges. At the bottom, merging `b_{n−2}` moves `e_{n−1}`
onto the two ends of `e_n`, so `e_{n−1}` is spliced into `e_n`. At the top, merging
`t_{n−3}` moves `f_n` onto the two ends of `f_{n−1}` and it is spliced into that.

Each `W_a` is then a triangle. From its first corner it is `(apex, t_p, t_q)` with the
bottom collapsed, also for `W_n`, and `(b_p, apex, b_q)` with the top collapsed.

With both radii zero the bottom is collapsed first, as above. Collapsing the top then
leaves each triangle with two corners, and it is freed in the same step. For `n ≥ 3`:

| Step | Edges freed, in order | Faces freed, in order |
|---|---|---|
| `1 ≤ a ≤ n − 3` | `f_a`, `rung_{a−1}` | `W_a` |
| `a = n − 2` | `f_{n−2}`, `rung_{n−3}`, `f_n` | `W_{n−2}` |
| `a = n − 1` | `f_{n−1}`, `rung_{n−2}` | `W_{n−1}`, `W_n` |

At `n = 2` the one step frees `f_1`, `rung_0`, `W_1` and `W_2`. Each step frees `t_{a−1}`
last. `rung_{n−1}` is left, with its ends `(t_{n−1}, b_0)`.

### 3.3 Dissolving the fans

With `cap_ends` set, `cap_tris` clear and `n ≥ 3`, each fan that is left becomes one face.
If both are left, the fan with the triangle in the lowest face slot goes first. With no
free slot before the call, that is the bottom one. For each fan:

1. Make the n-gon while the fan is still there, so it takes none of the fan's slots. It
   starts at the second corner of the fan's triangle in the lowest slot. If that is `B_a`,
   the n-gon is `(b_p, b_q, …)` in rising order. If it is `U_a`, the n-gon is
   `(t_q, t_p, …)` in falling order.
2. Delete the centre, with its spokes and triangles, in the order that §3.2 gives for it.

The second n-gon is made after the first fan is gone, and takes the face slot freed last.
So does the one n-gon of a cone with an apex, because deleting the other centre freed
slots. On a mesh with no free slots before the call:

| | n-gon | Slot |
|---|---|---|
| two rings | bottom, `(b_0, b_1, …, b_{n−1})` | after `W_n` |
| two rings | top, `(t_1, t_0, t_{n−1}, …, t_2)` | that of `B_{n−1}`, or of `B_3` at `n = 3` |
| `radius1 = 0` | top, `(t_1, t_0, t_{n−1}, …, t_2)` | that of `B_{n−1}`, or of `B_3` at `n = 3` |
| `radius2 = 0` | bottom, `(b_0, b_1, …, b_{n−1})` | that of `U_{n−1}` |

The cap is therefore stored among the wall faces. At `n = 4` with two rings the faces are
stored as `W_1, W_2, top, W_3, W_4, bottom`.

---

## 4. UV population (`calc_uvs`)

When `calc_uvs` is set **and** the mesh has an active per-loop 2-component float
(UV) layer, the operator paints a default unwrap across **all** of the new
faces (side wall and caps); if no such layer exists, `calc_uvs` is silently a
no-op (the flag never creates a layer). Unlike create-circle — whose UVs apply
only to a cap — create-cone paints the side wall too, so an *uncapped* tube
still receives UVs.

With two non-zero radii the wall is a strip. With a radius of zero it is a disc, described
below. The unit UV square is partitioned by whether the ends are capped:

- **Uncapped (`cap_ends = false`).** The side wall fills the **whole** square.
  Each side quad maps to a vertical column `1/n` wide and full height: walking
  the wall faces in storage order, the one at place `k` (from `0`) occupies the column
  `[1 - (k+1)/n, 1 - k/n] × [0, 1]`, its two bottom corners at the lower edge
  and its two top corners at the upper edge. The corner it starts from, on rung `a − 1`,
  is on the right. If no face slot was free before the call, `W_a` is at place `a − 1`,
  and the wall unwraps to a seamless strip of `n` columns in segment order. Otherwise the
  columns follow the slots, and neighbouring faces can get columns that do not touch.

- **Capped (`cap_ends = true`).** The square is split in half by height. The
  **side wall** occupies the **top half** (`y ∈ [0.5, 1]`), unwrapped as the
  same `n`-column strip but half-height. The **bottom half** (`y ∈ [0, 0.5]`)
  holds the two caps as radial discs side by side: the **top cap** centred at
  `(0.25, 0.25)` and the **bottom cap** centred at `(0.75, 0.25)`, each
  inscribed in a disc of UV radius `0.24`.

Each cap loop is unwrapped **radially**: the loop's vertex world position is
mapped back through `inverse(matrix)` into the local `z`-axis frame, and its
local `x`/`y` (scaled by `uv_radius / radius` and offset to that cap's centre)
become the UV. Which centre and which radius a cap gets is decided by its normal, as
described below. The radial scale uses
`uv_radius / radius` for the radius so chosen, **falling back** to the opposite
ring's radius (and finally to a scale of `uv_radius`) when a radius is `0`. So with one
radius zero, every face is scaled by `uv_radius` over the other radius, whichever centre
it gets.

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

At one or two segments a cap has no area. At one segment two corners of its triangle are the same
vertex, so its normal is the zero vector under any matrix, and the cap gets the bottom centre.

At two segments the ring vertices are at exactly `(0, r)` and `(0, −r)` (§2.1), on one line with
the centre. Under the identity, a translation or a scale along the axes the normal is the zero
vector, and both caps get the bottom centre. Under a rotation the three transformed corners are
rounded, which can move them off the line by a last bit. The normal is then not zero, and after it
is normalized its direction is that of the rounding error. The test against `up` is the same as
for any other cap, and each triangle is tested by itself. The two triangles of one cap can
therefore get different centres, each with its own scale. With `radius1 = 2` and `radius2 = 1`,
32 of the 96 cap triangles under 24 rotations get the top centre. The rotations are those of
`disc_matrices` in the compat tests, with `depth = 2`.

Use the same steps at two segments as at any other count. Compute the positions, the centres
included, by [`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) §2.1, the normal of a cap triangle by
[`BMESH.md`](../BMESH.md) §11.1.1 and that of a wall face by §11.1.2, from the face's first corner.
`up` is the third column of `matrix` without its translation, normalized by §11.1.4. Take the dot
product in the order `x`, `y`, `z`. With ring positions from the sine and cosine of `θ_a` itself,
the flat cap gets a false normal even under the identity.

At one segment the wall still has four
corners (§7), so it is unwrapped as a strip: `(b_0, t_0, t_0, b_0)` gets `(1, 0.5)`,
`(1, 1)`, `(0, 1)` and `(0, 0.5)`. A port that drops the repeated corners keeps the
first UV at each vertex, `(1, 0.5)` and `(1, 1)`. Uncapped it gets `(1, 0)`, `(1, 1)`, `(0, 1)` and
`(0, 0)`, so a port keeps `(1, 0)` and `(1, 1)`. With a radius of 0 the uncapped wall is a
disc around `(0.5, 0.5)`: the vertex of a ring with radius 0 gets the centre, and the other
one `(0.5, 1)`. With both radii 0 both vertices get `(0.5, 0.5)`.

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
`up`, so no matrix changes its UVs.

**The wall with one radius zero.** The strip needs two non-zero radii. With one radius of
`0`, each wall face is unwrapped as a disc, by the same rule as a cap triangle: its own
normal decides its centre, and its scale is `uv_radius` over the radius that is not zero.
The UVs are painted before the ring is collapsed (§3.2), so the normal is that of the quad
with two coincident corners. The normal of a wall face `(p_0, p_1, p_2, p_3)` is
`(p_2 − p_0) × (p_3 − p_1)`, normalized by the same rule. For `n ≥ 3` and a matrix with a determinant greater than 0:

| | Wall faces look | Centre of the wall | Centre of the cap |
|---|---|---|---|
| `radius1 = 0`, capped | against `up` | bottom, `(0.75, 0.25)` | top, `(0.25, 0.25)` |
| `radius2 = 0`, capped | along `up` | top, `(0.25, 0.25)` | bottom, `(0.75, 0.25)` |
| either, uncapped | | `(0.5, 0.5)`, with `uv_radius = 0.5` | |

The wall of a cone and its cap are two discs of the same size, side by side. A matrix that
mirrors swaps the two centres. Under a matrix without an inverse, or one so small that the
normals become zero, the wall gets the bottom centre as the caps do. Without an inverse
every corner is at that centre. The sign of `depth` changes nothing, because the part of
the normal along the axis comes from the ring alone.

Collapsing the ring and dissolving the fan change no UV. Each corner that stays keeps its
own, and the corner of a wall triangle on the apex is at the centre of its disc. An n-gon
copies its UVs from the corners of the fan at the same ring edges and vertices.

At `n = 2` the wall lies in one plane with the axis. Its normal is at right angles to
`up`, and the dot product is exactly 0 under the identity, a scale or a translation. The
wall then gets the bottom centre with either radius zero. Under a rotation the dot product is
a rounding error, and its sign decides as for the caps, for each of the two wall faces by itself.
16 of the 48 wall faces get the top centre under the same 24 rotations, with either radius zero.

With both radii zero no face is left at `n ≥ 2`, so there are no UVs.

---

## 5. Algorithm, end to end

Everything that exists once per end is held as a pair, bottom first. A rung is the pair of
ring vertices of one segment.

```rust
fn create_cone(mesh: &mut Mesh, p: CreateConeParams) -> Vec<Vertex> {
    let n = p.segments;
    if n <= 0 {
        return Vec::new(); // BMesh has no result below 0 (§7)
    }
    let n = n as usize;
    let radii = [p.radius1, p.radius2];
    let heights = [-0.5 * p.depth, 0.5 * p.depth];
    let place = |x, y, z| p.matrix.transform_point(vec3(x, y, z));

    let centres = p
        .cap_ends
        .then(|| heights.map(|z| mesh.vertex_create(place(0.0, 0.0, z)))); // §2.2

    if n == 1 {
        return one_segment(mesh, &p, centres);
    }

    // Step k makes rung k and then segment k, which needs rungs k-1 and k. Step 0 has no
    // segment yet, and step n has no new rung: it goes back to rung 0 (§3.1).
    let mut rungs: Vec<[Vertex; 2]> = Vec::new();
    let mut wall: Vec<Face> = Vec::new();
    for k in 0..=n {
        if k < n {
            rungs.push(make_rung(mesh, &p, k));
        }
        if k > 0 {
            wall.push(make_segment(mesh, centres, rungs[k - 1], rungs[k % n]));
        }
    }

    if p.calc_uvs {
        paint_cone_uvs(mesh, &p); // §4, while every ring is whole
    }

    for end in [0, 1] {
        if radii[end] == 0.0 {
            collapse_ring(mesh, end, centres, &wall);
        }
    }
    if p.cap_ends && !p.cap_tris {
        mesh.dissolve_faces(/* the cap triangles that are left */); // §3.3
    }
    made_vertices_left(mesh) // in storage order (§8.2)
}

fn make_rung(mesh: &mut Mesh, p: &CreateConeParams, k: usize) -> [Vertex; 2] {
    // x takes the sine, so the ring runs clockwise seen from +z. Exact at quarter turns (§2.1).
    let (sin, cos) = sin_cos_of_turn(k, p.segments);
    [(p.radius1, -0.5 * p.depth), (p.radius2, 0.5 * p.depth)].map(|(radius, z)| {
        mesh.vertex_create(p.matrix.transform_point(vec3(radius * sin, radius * cos, z)))
    })
}

/// The cap triangles of one segment, and its wall face, which is returned.
fn make_segment(
    mesh: &mut Mesh,
    centres: Option<[Vertex; 2]>,
    [b_p, t_p]: [Vertex; 2],
    [b_q, t_q]: [Vertex; 2],
) -> Face {
    if let Some([centre_bottom, centre_top]) = centres {
        mesh.face_from_verts(&[centre_bottom, b_p, b_q]);
        mesh.face_from_verts(&[centre_top, t_q, t_p]);
    }
    mesh.face_from_verts(&[b_p, t_p, t_q, b_q])
}

/// Merges the ring at `end` into one vertex (§3.2).
fn collapse_ring(mesh: &mut Mesh, end: usize, centres: Option<[Vertex; 2]>, wall: &[Face]) {
    if let Some(centres) = centres {
        mesh.vertex_kill(centres[end]);
    }
    // Merging n vertices takes n-1 collapses, so the face of segment n is left out.
    for &face in &wall[..wall.len() - 1] {
        let corner = if end == 0 { mesh.last_corner(face) } else { mesh.second_corner(face) };
        mesh.edge_collapse(corner.edge, corner.vertex); // deletes corner.vertex
    }
}

/// 2-gons in place of BMesh's faces with repeated corners (§7).
fn one_segment(
    mesh: &mut Mesh,
    p: &CreateConeParams,
    centres: Option<[Vertex; 2]>,
) -> Vec<Vertex> {
    let rung = make_rung(mesh, p, 0);
    for (centre, ring_vertex) in centres.into_iter().flatten().zip(rung) {
        mesh.face_from_verts(&[centre, ring_vertex]);
    }
    mesh.edge_create(rung[0], rung[1]); // before the wall, for the order of its ends
    let wall = mesh.face_from_verts(&rung);
    if p.calc_uvs {
        paint_cone_uvs(mesh, p);
    }
    let radii = [p.radius1, p.radius2];
    let ends_to_clear = centres.into_iter().flatten().zip(radii);
    let doomed: Vec<Vertex> = ends_to_clear
        .filter(|&(_, radius)| radius == 0.0)
        .map(|(centre, _)| centre)
        .collect();
    if !doomed.is_empty() {
        mesh.face_kill(wall); // BMesh's wall has a corner on the spoke and goes with it
    }
    for centre in doomed {
        mesh.vertex_kill(centre);
    }
    made_vertices_left(mesh)
}
```

The operator introduces no Euler operator beyond element-create / face-create
for the wall and fans; the collapse uses the edge-collapse Euler operation
(§2.3) and the n-gon path uses dissolve-faces (§3.3).

---

## 6. Element-count delta

Let `n = segments`, with `n ≥ 3`; §7 gives the counts for fewer. Counts depend on the cap flags **and** on how many rings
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

- **`segments = 2`.** The bare primitive does not clamp to a minimum of `3`; the editor
  layer does. The steps of §3 run unchanged. Each face looks up its edges, so the closing
  faces find all of theirs. There is one edge per ring, and the two wall faces share all
  their edges. The counts `(V, E, F)` are:

  | Radii | Uncapped | Either cap |
  |---|---|---|
  | two rings | `(4, 4, 2)` | `(6, 8, 6)` |
  | one zero | `(3, 3, 2)` | `(4, 5, 4)` |
  | both zero | `(2, 1, 0)` | `(2, 1, 0)` |

  The edges are those of segment `1` in §3.1, and the faces those of segments `1` and `2`.
  For example, two rings uncapped give the walls `(b_0, t_0, t_1, b_1)` and
  `(b_1, t_1, t_0, b_0)`, and `radius1 = 0` turns them into `(b_0, t_0, t_1)` and
  `(b_0, t_1, t_0)`. The n-gon cap gives the same mesh as the fan cap, with its centre: the
  two triangles of a cap share all three edges, so they have no outline to build a face
  from, and the dissolve leaves them ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.3). The
  result is a valid mesh.

- **`segments = 1`.** Each ring is one vertex, so the side quad `(b_0, t_0, t_0, b_0)`
  repeats its corners. No ring is collapsed, as there is no second vertex to merge, and no
  fan is dissolved. A zero radius only deletes that end's centre.

  Uncapped, BMesh closes the bottom ring with an edge from `b_0` to itself, for any radii.
  That edge breaks the distinct-endpoints rule
  ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §5.1). A debug build reports
  an assert, and a release build leaves `b_0`'s disk cycle corrupt, so the raw count
  `(V, E, F) = (2, 2, 1)` is not a result to reproduce. A port should drop the repeated
  corners and build the wall as the 2-gon `(b_0, t_0)` on the edge `(b_0, t_0)`, giving
  `(2, 1, 1)`. Make the edge `(b_0, t_0)` before the wall, capped or not. Left to §3.1's
  rule, the 2-gon would store its ends the other way round.

  Capped, no edge joins a vertex to itself. Asked for an edge from a vertex to itself, the
  edge lookup returns that vertex's first edge, and for `b_0` and `t_0` this is the spoke.
  With two non-zero radii the edges are `(b_0, centre_bottom)`, `(t_0, centre_top)` and
  `(b_0, t_0)`, in that order, and the faces are:

  | Face | Corner | Edge of the corner | Joins it to the next corner |
  |---|---|---|---|
  | bottom cap | `centre_bottom` | bottom spoke | yes |
  | | `b_0` | bottom spoke | no, the next is `b_0` |
  | | `b_0` | bottom spoke | yes |
  | top cap | `centre_top` | top spoke | yes |
  | | `t_0` | top spoke | no, the next is `t_0` |
  | | `t_0` | top spoke | yes |
  | wall | `b_0` | rung | yes |
  | | `t_0` | top spoke | no, the next is `t_0` |
  | | `t_0` | rung | yes |
  | | `b_0` | bottom spoke | no, the next is `b_0` |

  The disk cycles are whole. The radial cycle of each spoke holds four corners: three of its
  cap and one of the wall, which has no side there. Four corners break the corner-edge rule
  of [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §5.1, so this is not a
  result to reproduce either. A port should keep the vertices and the edges, in this order,
  and build each face with only its first corner at each vertex: the 2-gons
  `(centre_bottom, b_0)`, `(centre_top, t_0)` and `(b_0, t_0)`, in this order, each on the
  edge between its two vertices. The counts are `(4, 3, 3)`.

  Deleting the centre of a zero-radius end takes its spoke, and with it every face that has
  a corner there. In BMesh that includes the wall, which is freed first, before the cap. So
  with one radius zero the wall is gone, and the rung is an edge without a face:

  | Radii | Vertices | Edges | Faces |
  |---|---|---|---|
  | `radius1 = 0` | `centre_top`, `b_0`, `t_0` | `(t_0, centre_top)`, `(b_0, t_0)` | `(centre_top, t_0, t_0)` |
  | `radius2 = 0` | `centre_bottom`, `b_0`, `t_0` | `(b_0, centre_bottom)`, `(b_0, t_0)` | `(centre_bottom, b_0, b_0)` |
  | both zero | `b_0`, `t_0` | `(b_0, t_0)` | none |

  The one face left with one radius zero still breaks the rule at its second corner. A port
  builds it as a 2-gon and keeps the rest. With both radii zero the mesh is valid and is to
  be matched. In a port the wall has no corner on the spoke, so it must free the wall itself
  just before it deletes the first centre that goes.

- **Negative `segments`.** BMesh has no result: the process aborts, capped or not.
  Create-circle returns here ([`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) §7). A port must not
  crash. Making nothing and returning no vertex is enough.

- **`radius1 = 0` xor `radius2 = 0` — a true cone (apex collapse).** Exactly one
  ring collapses to a single apex vertex; the side wall on that end becomes
  triangles and that end carries no cap (§2.3, §3.2). Use the cone count rows of
  §6, not the frustum rows. The apex lands at the transformed local axis point
  (`(0, 0, ∓h)` through `matrix`).

- **`radius1 = 0` and `radius2 = 0`.** For `n ≥ 2`, in all three cap modes, two vertices
  and one edge are left: `b_0` at `(0, 0, -h)`, `t_{n−1}` at `(0, 0, +h)`, and
  `rung_{n−1} = (t_{n−1}, b_0)`. There is no face, and both centres are gone. §3.2 gives the
  slots that are left free. The mesh is valid and the same on every run, so a port must
  match it.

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
  is **not** a no-op when uncapped — the side wall is still unwrapped
  (§4).

- **`calc_uvs` set but no UV layer present.** The UV pass is skipped entirely
  (the flag never creates a layer). Same topology as `calc_uvs = false`.

- **Non-empty mesh.** Create-cone appends to existing geometry and never clears
  it; the cone is a disjoint island unless geometrically coincident with
  existing verts (which it still does not merge into).

- **No failure mode for `segments ≥ 2`.** Any finite radii, depth, and matrix
  produce a valid result. `segments = 0` builds nothing.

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
  comparison. The quantisation hides the rule of §2.1, so compare the positions
  of both rings by their bits as well.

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

- **Order.** An isomorphism comparison does not see the order of the vertices, edges and
  faces in storage, the first corner of each face, the first edge of each vertex, the order
  of `verts.out`, or the slots that the call leaves free. Later walks over the mesh follow
  all of these, so a port must match them too (§3.1 to §3.3, §8.2). Compare them place by
  place, on a mesh with free slots as well as on one without.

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

### 8.2 Storage order with an apex

`verts.out` and the stored elements are the ones that the sweep made, less the ones that
were freed, in the order of their slots. If no slot was free
before the call, this is the order of creation in §3.1, except that an n-gon cap takes a
slot among the wall faces (§3.3).

**Vertices.** With the bottom ring collapsed, the apex is `b_0`, the first ring vertex
made:

```
place:  0      1     2    …  n
vert:   APEX   t_0   t_1  …  t_{n-1}
               └──── ascending ────┘
```

With the top ring collapsed, the apex is `t_{n−1}`, the last vertex made:

```
place:  0     1    …  n-1        n
vert:   b_0   b_1  …  b_{n-1}    APEX
        └──── ascending ────┘
```

A fan cap keeps the centre of the open end, which was made before the rings. It is at
place 0 and the others move up by one. An n-gon cap leaves no centre, so it gives the same
vertices as no cap. For `n = 6`:

| | Uncapped or n-gon cap | Fan cap |
|---|---|---|
| `radius1 = 0` | `APEX, t_0, t_1, t_2, t_3, t_4, t_5` | `centre_top, APEX, t_0, t_1, t_2, t_3, t_4, t_5` |
| `radius2 = 0` | `b_0, b_1, b_2, b_3, b_4, b_5, APEX` | `centre_bottom, b_0, b_1, b_2, b_3, b_4, b_5, APEX` |

**Edges and faces.** An uncapped cone with `n = 4`, with `A` for the apex:

| Place | `radius1 = 0`: edges | faces | `radius2 = 0`: edges | faces |
|---|---|---|---|---|
| 0 | `(A, t_0)` | `(A, t_0, t_1)` | `(b_1, b_0)` | `(b_0, A, b_1)` |
| 1 | `(t_0, t_1)` | `(A, t_1, t_2)` | `(b_0, A)` | `(b_1, A, b_2)` |
| 2 | `(t_1, A)` | `(A, t_2, t_3)` | `(A, b_1)` | `(b_2, A, b_3)` |
| 3 | `(t_1, t_2)` | `(A, t_3, t_0)` | `(b_2, b_1)` | `(b_3, A, b_0)` |
| 4 | `(t_2, A)` | | `(A, b_2)` | |
| 5 | `(t_2, t_3)` | | `(b_3, b_2)` | |
| 6 | `(t_3, A)` | | `(A, b_3)` | |
| 7 | `(t_3, t_0)` | | `(b_0, b_3)` | |

The first edge of the apex is at place 0 with the bottom collapsed, and at place 6 with the
top collapsed (§3.2).

**With free slots.** A second cone made on the same mesh takes the slots that the first
one left free, the last one freed first. Two uncapped cones with `n = 6` and `radius1 = 0`:
the first leaves the vertex slots 2, 4, 6, 8 and 10 free, freed in that order, with 12 the
first never used. The second puts `b_0` in slot 10, `t_0` in 8, `b_1` in 6, `t_1` in 4,
`b_2` in 2, and the rest from 12 up. Its `verts.out` is therefore
`t_1, t_0, APEX, t_2, t_3, t_4, t_5`. Call the operator once for each comparison: a first
call made only to learn the number of vertices changes the order of the second.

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
