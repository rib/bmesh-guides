# Wireframe

This document describes the **wireframe** operation, which builds a lattice of
solid struts along the edges of a region of faces. Each original edge gets a
four-sided **tube** of quads, and the tubes join at the original vertices into
solid hubs. No strut covers the middle of a face. With `use_replace` set, the
original vertices that no partly wired face needs are deleted with their edges and
faces (§7). When the whole mesh is wired, the result is a wire-frame model where
every wire has real volume.

Structurally, wireframe is a **per-face inset frame plus a strut bridge**. For
every input face it insets a shrunken copy of the face's loop *inward* (toward
the face centroid, in the face plane), then bridges the gap between the
original edge and the inset edge with a pair of quads — one displaced to each
side of the surface along the vertex normals. Where two faces share an edge,
their two struts run side by side and, together with the shared hub geometry,
close the tube around that edge. Wireframe is therefore close kin to
[`INSET.md`](INSET.md) (it reuses the same in-plane *face tangent* inset
direction and the same `use_even_offset` shell-angle correction) and to
[`SOLIDIFY.md`](SOLIDIFY.md) (it offsets duplicated geometry to *both* sides of
the surface along vertex normals to give the wire its thickness).

The struts are always new geometry beside the original mesh. With `use_replace`
clear, every original vertex, edge and face stays, so each input face still fills
the window inside its struts.

---

## 1. Parameters

Wireframe exposes a moderately rich surface. The table lists every input slot
of the operator together with its role; the algorithm sections (§4–§7) explain
how each one enters the geometry.

| Parameter | Type | Meaning |
|---|---|---|
| `faces` | face element buffer | The selection — the faces to convert into wire. Only tagged faces are processed; their verts and edges are derived from the tag pass (§3). The order of the faces and a face given twice make no difference. |
| `thickness` | float | The wire's cross-sectional size. Drives both the in-plane inset distance (half the thickness, §5.1) and the two-sided shell offset along the vertex normal (§5.2). Sometimes called the *offset* internally; see §5 for the exact split. |
| `offset` | float | A bias in `[-1, 1]` that slides the wire's cross-section off-centre relative to the original surface (§5.3). At `0` the tube straddles the surface symmetrically; at `±1` it sits entirely to one side. |
| `use_replace` | bool | When set, delete the wired original vertices after the wire is built, except those that a partly wired face needs. Every edge and face on a deleted vertex goes too (§7). When clear, no original element is removed, the input faces included. |
| `use_boundary` | bool | When set, cap the region's open boundary edges with their own pair of struts so the wire is closed along the rim (§6). When clear, boundary edges get only the ordinary two struts and the rim is left open on its outer side. |
| `use_even_offset` | bool | Scale each corner's inset distance by a shell-angle factor so the wire keeps an even apparent thickness through sharp corners rather than pinching (§4.3). On a planar face with a current normal it equals inset's factor ([`INSET.md`](INSET.md) §5.2), except at spikes, where the two round differently and only inset's has a guard. |
| `use_relative_offset` | bool | Scale each vertex's inset and offset by the local edge-length scale (a degree-normalized mean — the summed lengths of edges whose far endpoint is a region vertex, divided by the vertex's full incident-edge degree — see §5.4 for the precise rule), so the wire thickness tracks the size of the surrounding geometry rather than being absolute (§5.4). |
| `use_crease` | bool | Write an edge-crease weight onto the new "hub" edges — the radial edges joining the inset frame to the offset shell verts — so a later subdivision-surface pass keeps the wire's corners sharp (§8). |
| `crease_weight` | float | The crease value written when `use_crease` is set (§8). |
| `material_offset` | int | Intended to bias the material index of the generated strut faces. **Note:** at this kernel-operator layer the slot is read but **not applied** — the operator core is invoked with a zero material offset and an unbounded clamp, so generated faces inherit the source face's material unchanged (§9). The richer modifier path that drives the same core *does* apply it; this is flagged here so an implementor does not chase a material shift that the BMOP does not produce. |

The single output slot, `faces.out`, holds the **generated strut faces** — every
quad created to line the edges (and, with `use_boundary`, the rim caps), except
hidden ones (§10.1). They are in storage order (§4.5). It does
not contain the original input faces, whether or not they stay in the mesh (§7),
nor any vertices.

---

## 2. The structural picture

Take a single quad and run wireframe with a modest thickness and `use_replace` set.
The face is replaced by a square tube frame: the original four edges each become a
flat strut, the struts join at the four corners, and the middle is a hollow window.

[![Wireframe replaces the filled quad 0–1–2–3 with eight quads around an open window i0–i1–i2–i3. Each hub h0 through h3 has two shell vertices.](../assets/illustrations/wireframe-window-light.webp)](../assets/illustrations/wireframe-window-light.webp)

*With `use_replace` set and `use_boundary` clear, two quads share
each heavy inset edge. Follow the solid edges from each inset
corner to both dots of its hub. The + and − vertices lie on
opposite sides of the face along the vertex normal. Both project
to the ring. The + dot stays inside it. Only the drawing shifts
the − dot inward. Dashes lead back to the ring and add no edge.
Solid edges that cross without a dot stay separate.*

<details markdown>
<summary>Text diagram</summary>

```
   before                 after (looking straight down at the face)

   0───────────1          h0══════════h1    the original verts 0..3 and
   │           │          ║ i0─────i1 ║     their face are gone (without
   │   face    │   -->    ║ │       │ ║     use_replace both stay); h0..h3
   │           │          ║ │ window│ ║     are new shell hub verts sitting at
   3───────────2          ║ i3─────i2 ║     the old corner locations, and i0..i3
                          h3══════════h2    are the new inset-frame corners.
```

</details>

Here `h0..h3` are the shell hub verts (the `+`/`−` pair at each original corner
collapses to a single point in this straight-down view, §4.1) and `i0..i3` are
the inset-frame corners pushed inward into the face (§4.2). Each original edge
is now a strut (`║`, `═`) two quads thick, and the four struts frame an open
window. None of `h0..h3` or `i0..i3` is an original vertex — the originals (`0..3`)
are gone under `use_replace`. With it clear they stay, and the original face with
them, filling the window.

Seen edge-on, each strut is not flat but a **tube**: the inset frame edge sits
in (or near) the original surface, and two more edges are pushed to either side
along the vertex normals by the thickness, so the strut has a `+` side and a `−`
side. A cross-section through one wire looks like:

```
   cross-section through a single edge's strut (edge runs into the page)

   shell_pos ●          ← shell vertex pushed +thickness/2 along vertex normal
            /│
           / │
   frame  ●  │           ← inset-frame vertex, in the surface, offset inward
           \ │            by thickness/2 in the face plane
            \│
   shell_neg ●          ← shell vertex pushed −thickness/2 along vertex normal
```

The two quads of one strut span `(original edge → inset edge)` on the `+` side
and on the `−` side respectively (§4.4). At an interior edge each loop of a tagged
face contributes its own pair of quads. With two such loops, the four quads and the
hub verts wrap the edge into a closed tube.

The three families of new vertices (per §4) are:

- **Inset-frame verts** — one *per loop* (per face-corner), placed in the face
  plane, offset inward from the corner along the face tangent by half the
  thickness. Because they are per-loop, a vertex at *k* corners of tagged faces
  gets *k* distinct inset-frame verts. A face that visits the vertex twice counts
  twice. (These are the `i0..i3` corners of the diagram above.)
- **Shell verts** — *two per original tagged vertex* (a `+` and a `−`), one
  pushed to each side of the surface along that vertex's normal by the offset
  geometry (§5). These are shared by every strut meeting at the vertex, forming
  the solid hub (the `h0..h3` corners above, each a collapsed `+`/`−` pair when
  viewed straight down).
- **Boundary verts** (only with `use_boundary`) — one per boundary vertex, an
  extra inset-frame-style vertex used to cap the open rim (§6).

---

## 3. Tagging — which geometry is processed

Wireframe runs over a *tagged* subset, exactly the faces named in `faces`. The
preparatory pass establishes three things every later phase reads:

1. **Index every vertex and face.** Wireframe leans heavily on a dense
   per-element index to map between an original vertex and its two shell verts,
   and between a loop and its inset-frame vert. Assign each original vertex and
   each original face a contiguous index up front, and snapshot the original
   vertex count (`totvert_orig`) so the later passes can tell original verts
   from freshly created ones.

2. **Tag the faces to process and their verts.** For each tagged face, tag every
   one of its vertices: a tagged vertex is one that will get a shell pair (§4).
   The faces themselves stay tagged so the bridge pass (§4.4) knows which faces
   to wire. The `faces` input is used only for this, so neither its order nor a face
   given twice changes the result. Every later pass finds the tagged faces by walking
   the mesh in storage order.

3. **Classify each tagged face's edges as boundary or interior.** An edge is a
   **wire boundary** with respect to the tagged region if, walking its radial
   fan, *no other loop of a tagged face* is on it. Set a per-edge boundary tag
   accordingly.
   This classification drives §6 (rim capping) and the strut-pairing in §4.4.

   ```
   is_wire_boundary(loop) =
       no loop in loop.edge.radial_fan() other than this one is on a tagged face
   ```

   The test is on loops, not faces. A tagged face that runs out along an edge and back
   has two loops on it, so the edge is interior and gets no rim cap. In a face
   `[a, b, c, a, tip]` that is the edge between `a` and `tip`.

After this pass: tagged faces are marked, every vertex of a tagged face is
marked, and each tagged edge carries a boundary/interior bit. The vertex and
face indices are clean (the dense index is valid).

---

## 4. Building the new vertices

The construction proceeds in two vertex passes (shell verts, then inset-frame
verts with the §6.1 boundary verts among them) before any face is built. Keeping the order means every quad in §4.4 can
look up its four corners by index without re-deriving geometry.

### 4.1 Shell verts — two per tagged vertex

For each original vertex that was tagged (§3), create **two** new vertices that
duplicate it (same attributes), then place them on opposite sides of the surface
along the vertex normal. Index them by their original vertex so a later pass can
recover them: call the pair for vertex `i` its `shell_neg[i]` and `shell_pos[i]`.

The placement is purely the offset geometry of §5 applied along the vertex
normal. Each shell vert is the original position displaced by one of the two
signed shell distances (the near distance for `shell_neg`, the far distance for
`shell_pos`), with the displacement first scaled by that vertex's relative
factor (`1.0` unless `use_relative_offset`, §5.4):

```rust
// per tagged original vertex v with index i:
let scale = relative_scale(i);              // 1.0 unless use_relative_offset (§5.4)
let (near_offset, far_offset, ..) = shell_distances(thickness, offset);  // §5.1
let shell_neg = new_vert_like(v);           // duplicate attributes
let shell_pos = new_vert_like(v);
place_shell_pair(&mut shell_neg, &mut shell_pos, v, near_offset, far_offset, scale);  // §5.2
```

where `place_shell_pair` is the §5.2 routine that lands the two verts at the
near and far distances along `v.normal`. These are the hub verts: shared by
every strut that meets at vertex `i`.

### 4.2 Inset-frame verts — one per loop

Now walk every loop (face-corner) of every tagged face and create one
inset-frame vertex per loop, stored indexed by loop. The inset-frame vertex sits
**in the face plane**, pushed inward from the corner along the face's *interior
tangent* at that corner.

The placement combines two independent displacements of the corner position: an
in-plane push along the face tangent (the inset proper), and an out-of-plane push
along the vertex normal that rides the frame with the shifted cross-section
centre. The in-plane push has
magnitude `thickness/2`, scaled by the vertex's relative factor (§5.4) and, when
`use_even_offset` is set, by the corner's shell-angle factor (§4.3); the
out-of-plane push uses the cross-section centre distance from §5.1 scaled only by
the relative factor.

```rust
// per loop l of a tagged face:
let tangent      = face_tangent_at(l);         // unit in-plane direction into
                                               // the face interior (§4.3)
let scale        = relative_scale(l.vert.index);   // §5.4
let inset_dist   = (thickness / 2.0) * scale * even_factor(l);   // even_factor=1 unless use_even_offset (§4.3)

let mut frame = new_vert_like(l.vert);         // duplicate attributes
frame.pos = l.vert.pos + tangent * inset_dist;
if offset != 0.0 {
    let (.., centre_offset) = shell_distances(thickness, offset);   // §5.1
    frame.pos += l.vert.normal * (centre_offset * scale);           // ride the off-centre cross-section (§5.3)
}
let inset_frame_vert = frame;                  // stored indexed by loop l
```

The test on `offset` is a shortcut, not a rule. `centre_offset` is zero when
`offset` is zero, so adding the normal term every time gives the same positions.

The in-plane term is what gives the wire its width: the window shrinks inward
from each edge by `thickness/2`. The normal term keeps the in-plane
frame aligned with the off-centre cross-section produced by a non-zero `offset`
rather than leaving it pinned in the surface. `l.vert.normal` is the stored
vertex normal, which the operator does not recompute
([`../BMESH.md`](../BMESH.md) §11.3); with a zero stored normal the normal term
vanishes and the frame vert stays in the face plane whatever `offset` is.

### 4.3 The inset direction and even-offset

The **face tangent** at a corner is the unit in-plane vector that bisects the
two edges meeting at that corner and points into the face interior. Let `d_in`
and `d_out` be the unit directions of travel into and out of the corner, in the
face's cycle:

```rust
fn face_tangent(d_in: Vec3, d_out: Vec3, face_normal: Vec3) -> Vec3 {
    let straight = (d_in - d_out).abs().max_element() <= 10.0 * f32::EPSILON;
    let mut across = if straight { face_normal } else { d_in.cross(d_out) };
    if !straight && across.dot(face_normal) < 0.0 {
        across = -across;               // reflex corner
    }
    across.cross(d_in + d_out).normalize_or_zero()
}
```

For `d_in = (1, 0, 0)` and `d_out = (0, 1, 0)` on a face with normal `+z`, the
tangent is along `(−1, 1, 0)`. The product `d_in × d_out` is negated when its dot
product with the face normal is negative, as at a reflex corner. A corner is
straight when each component of `d_in` is within ten single-precision epsilons
(about `1.19e-6`) of the same component of `d_out`, the limit included. The
face normal then replaces the product, with no check of the sign: `d_in + d_out`
has a length of about 2 there, and with a current normal the product already points
into the face. The tangent is perpendicular to the side and to the stored normal,
so a tilted stale normal takes it out of the face's plane. `normalize_or_zero` is the routine of
[`../BMESH.md`](../BMESH.md) §11.1.4, here and in the code below.

The face normal is the stored one, which the operator does not recompute
([`../BMESH.md`](../BMESH.md) §11.3). With a zero stored normal a convex corner is
unaffected, a reflex corner's tangent is not flipped and points out of the face,
and a straight corner gets a zero tangent.

When `use_even_offset` is set, multiply the per-corner inset distance by a
**shell-angle factor**. It is the reciprocal of the cosine of half the corner
deficit, where the deficit is `π − corner_angle`. A sharp corner has a small
angle and a large deficit, and needs a longer push along the bisector to keep
the wire's apparent width constant.

```rust
fn even_factor(prev: Vec3, corner: Vec3, next: Vec3) -> f32 {
    let half_deficit = (PI - corner_angle(prev, corner, next)) * 0.5;
    if half_deficit < 1.0e-8 { 1.0 } else { (1.0 / half_deficit.cos()).abs() }
}

fn corner_angle(prev: Vec3, corner: Vec3, next: Vec3) -> f32 {
    let a = (corner - prev).normalize_or_zero();
    let b = (corner - next).normalize_or_zero();
    if a.dot(b) >= 0.0 {
        2.0 * ((a - b).length() / 2.0).min(1.0).asin()
    } else {
        PI - 2.0 * ((a + b).length() / 2.0).min(1.0).asin()
    }
}
```

All of it is single precision, including `PI`. The `1e-8` test is on the angle
`half_deficit`, not on its cosine. Nothing guards a half deficit near 90°, and
the factor has no upper limit.

The arithmetic decides the result at both ends:

- **Straight corner.** Next to `PI`, single-precision angles are `2^-22` apart,
  so `half_deficit` is either zero or at least `2^-23` (about `1.2e-7`). The
  cosine of `2^-23` rounds to 1, so the factor is exactly `1` on both sides of
  the threshold.
- **Spike.** Measure the angle from the chord between the unit sides, as above.
  An arccosine of the dot product returns zero here: for a spike of `2^-12`
  radians, `a · b` rounds to 1. As the angle goes to zero, `half_deficit` goes to
  half of the single-precision `PI`, which is just past 90°. Its cosine is
  `−4.37e-8`, the smallest magnitude any corner gives. The absolute value makes
  the factor `+22877332`, its maximum.

| Spike angle (radians) | `cos(half_deficit)` | Factor |
|---|---|---|
| `1e-3` | `5.0e-4` | `2000.3` |
| `2^-12` | `1.22e-4` | `8194.9` |
| `2^-20` | `4.33e-7` | `2.309e6` |
| `2^-24` | `−4.37e-8` | `2.288e7` |

The factor scales the tangent, so a zero tangent leaves the frame vert on the
corner whatever the factor, apart from the §4.2 normal term. Three kinds of
corner have one:

- **A side with no length.** Its direction is zero, and so is `d_in × d_out`.
- **A fold whose rounded directions are exactly opposite.** Their sum is zero.
  This is always so when both neighbours share a position.
- **A very narrow spike.** Before normalising, the tangent's length is about the
  square of the spike angle. `normalize_or_zero` returns zero for a squared
  length of at most `1e-35`, which is an angle of about `1.8e-9` or less. Only
  directions that single precision resolves that finely can be so close to
  opposite, such as those near an axis.

Nothing else tests for a fold. Two sides along one line can have different
lengths, and their rounded directions can then differ from opposite in the last
bit. That is enough for a unit tangent, with the factor at or near its maximum. The
direction of such a tangent comes from rounding, and need not follow the spike.
For a corner at the origin of a collinear triangle:

| Neighbours | Tangent | Factor |
|---|---|---|
| `(7, 5, 6)` and `(14, 10, 12)` | zero | no effect |
| `(7, 5, 6)` and `(21, 15, 18)` | `(0, 1, 0)` | `22877332` |

### 4.4 The strut quads — bridging original edge to inset edge

With the shell verts (§4.1) and inset-frame verts (§4.2) in place, walk every
tagged face once more and, for each loop, emit the strut pair. Let the current
loop run from corner `a` to the next corner `b` along one face edge, and let:

- `inset_a`, `inset_b` = the inset-frame verts of loops `a` and `b` (§4.2);
- `neg_a`, `neg_b`, `pos_a`, `pos_b` = the shell verts of the *original* verts at
  `a` and `b` (§4.1).

Emit two quads, one to each side of the surface:

[![The loop a → b on the tagged face produces two strut quads that share one inset edge.](../assets/illustrations/wireframe-struts-light.webp)](../assets/illustrations/wireframe-struts-light.webp)

*The lower view shows only the two quads from a → b. The original face still exists. Follow the heavy edge from `inset_a` to `inset_b` on the − side and back on the + side.*

<details markdown>
<summary>Text diagram</summary>

```
   neg side                         pos side

   inset_a ───── inset_b            inset_b ───── inset_a
      │             │                  │             │
      │   quad −    │                  │   quad +    │
      │             │                  │             │
   neg_a ─────── neg_b              pos_b ─────── pos_a
```

</details>

That is, the `−` quad is `(inset_a, inset_b, neg_b, neg_a)` and the `+` quad is
`(inset_b, inset_a, pos_a, pos_b)` (the windings are chosen opposite so both
faces point outward from the wire). Each quad is tagged for the output buffer.

The original loop's corner attributes are copied onto the new quad's corners so
the strut inherits the face's per-corner data (UVs, colours): the two corners
that came from `a` take loop `a`'s data, the two from `b` take loop `b`'s. This
is the customdata rule of §10.

Every loop of a tagged face emits this pair, so an edge gets one strut pair per loop
of a tagged face on it. A face that uses the edge twice gives it two pairs. On an
interior edge with two such loops, the four quads and the shared hub verts at the
endpoints form a four-sided tube. A boundary edge gets only one pair, leaving the
outer side of the tube open unless `use_boundary` caps it (§6).

The bridge pass removes nothing. The original faces, edges and verts are all still
in the mesh when §7 begins.

### 4.5 Creation order

Creation order decides where new elements are stored. There are three passes. Each
one finishes before the next starts, and `use_replace` deletes only after the last.
Every new element therefore takes its slot before any original is freed.

1. **Shell verts.** Walk the original vertices in storage order. For each tagged one
   create `shell_neg`, then `shell_pos`.
2. **Inset-frame and boundary verts.** Walk the tagged faces in storage order, and
   the loops of each from its first. At a loop from corner `a` to corner `b`:
   1. Create the loop's inset-frame vert.
   2. With `use_boundary`, if the edge is a wire boundary, create the boundary vert of
      `a` and then that of `b`, each unless the vertex already has one.
3. **Quads.** Walk the same faces and loops again. At each loop create these quads:
   1. the `−` strut quad `(inset_a, inset_b, neg_b, neg_a)`;
   2. the `+` strut quad `(inset_b, inset_a, pos_a, pos_b)`;
   3. with `use_boundary`, on a wire boundary, the `−` cap
      `(boundary_b, boundary_a, neg_a, neg_b)`;
   4. and the `+` cap `(boundary_a, boundary_b, pos_b, pos_a)`.

Each quad's first corner is the first vert listed. Its edges are looked up or created
just before it, the closing edge (last vert to first) first and then the other three
in order ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5). A new
edge is stored in the direction in which that quad runs along it
([`../BMESH_API.md`](../BMESH_API.md) §3).

An edge is created only if none joins the two verts yet. The lookup is
`BM_edge_exists` ([`../BMESH_API.md`](../BMESH_API.md) §6), called with the start and
then the end of the side. The order cannot matter, because every vert of a quad is new
and so at most one edge ever joins two of them. The original edges are never looked up:

- An original edge without a tagged face changes neither the new elements nor their
  order, even if it lies on a wired edge. With `use_relative_offset` it still counts in
  the factor of §5.4, so it can move the new verts.
- Two wired edges between the same two vertices share their new edges. All their quads
  stand on one `−` shell edge and one `+` shell edge, and their caps on one boundary
  edge. Every quad is still created, including caps that coincide with another cap.

Example: a lone quad with `use_boundary`, in a mesh with no free slots. The face is
`[0, 1, 2, 3]` and its first loop is at vertex 0. The shells are vertices 4 to 11:
`neg_i` is `4 + 2i` and `pos_i` is `5 + 2i`. The second pass then creates:

| Loop | Inset-frame vert | Boundary verts |
|---|---|---|
| 0 | 12 | 13 for vertex 0, 14 for vertex 1 |
| 1 | 15 | 16 for vertex 2 |
| 2 | 17 | 18 for vertex 3 |
| 3 | 19 | |

At loop 0 the third pass creates these edges, stored first endpoint to second:

| Quad | Verts | New edges |
|---|---|---|
| `−` strut | `12, 15, 6, 4` | `4→12`, `12→15`, `15→6`, `6→4` |
| `+` strut | `15, 12, 5, 7` | `7→15`, `12→5`, `5→7` |
| `−` cap | `14, 13, 4, 6` | `6→14`, `14→13`, `13→4` |
| `+` cap | `13, 14, 7, 5` | `5→13`, `14→7` |

---

## 5. The offset geometry

Wireframe's positions come from one in-plane term (the inset, §4.2) and one
out-of-plane term (the shell offset along the vertex normal). This section
fixes the exact magnitudes. Let `t = thickness` and `b = offset` (the `[-1,1]`
bias).

### 5.1 The base split

The wire straddles the surface. Three signed distances along the vertex normal
fix its cross-section: a **near** distance and a **far** distance that bound the
two shell verts, and their midpoint, the **centre** distance. The span between
near and far is always the full thickness `t`; the bias `b` only decides *where*
that span sits relative to the surface (`b = 0` centres it, `b = ±1` slides it
fully to one side).

A convenient way to write it: the near distance starts at the surface and
retreats by the fraction `(1 − b)/2` of the thickness (so at `b = 0` it sits at
`−t/2`, at `b = +1` it sits at the surface), the far distance is one full
thickness beyond the near one, and the centre is their average. The in-plane
half-width is independent of `b`.

```rust
fn shell_distances(t: f32, b: f32) -> (f32, f32, f32) {
    let near_offset   = -(1.0 - b) * 0.5 * t;   // retreats from the surface as b → −1
    let far_offset    = near_offset + t;        // one full thickness beyond near
    let centre_offset = (near_offset + far_offset) * 0.5;
    (near_offset, far_offset, centre_offset)
}
// the in-plane half-width used by §4.2 is simply t / 2, independent of b.
```

At `b = 0` this gives `near_offset = −t/2`, `far_offset = +t/2`,
`centre_offset = 0`: the tube is centred on the surface, one shell vert half a
thickness above and one half below, and the inset frame sits in the surface.

### 5.2 Placing the shell verts

The two shell verts of a tagged vertex (§4.1) land along the vertex normal at
the near and far distances of §5.1, each first scaled by the relative factor
(§5.4). Geometrically there is only one placement: `shell_neg` at
`near_offset`, `shell_pos` at `far_offset`, measured from the original position
along the normal.

The vertex normal is the stored `v.no` as the caller left it; the operator does
not recompute it ([`../BMESH.md`](../BMESH.md) §11.3). A zero stored normal
places both shell verts on the original vertex.

There are two algebraically-equal ways to express it, and which one the
implementation uses is a presentation choice, not a geometry choice. The direct
form adds the (scaled) distance to the original position. The *centre-relative*
form first steps to the cross-section centre (`centre_offset` along the normal)
and then steps out to each shell vert by its signed distance from that centre.
Both produce the identical point; the centre-relative form is only worth writing
because the inset-frame vert (§5.3) is *also* anchored to that same shifted
centre when `offset ≠ 0`, so sharing the `centre_offset` step keeps the two
families consistent.

```rust
// direct form (always correct):
shell_neg.pos = v.pos + v.normal * (near_offset * scale);
shell_pos.pos = v.pos + v.normal * (far_offset  * scale);

// centre-relative form (algebraically identical; matches the inset-frame anchor):
let centre = v.pos + v.normal * (centre_offset * scale);
shell_neg.pos = centre + v.normal * ((near_offset - centre_offset) * scale);
shell_pos.pos = centre + v.normal * ((far_offset  - centre_offset) * scale);
```

Either way `shell_neg` ends at `near_offset` and `shell_pos` at `far_offset` —
the centre-relative split matters only because §5.3's inset-frame vert is slid by
the same `centre_offset`.

### 5.3 The off-centre bias

The `offset` bias `b` slides the whole cross-section off the surface. It enters
in two places:

- The near/far shell distances `near_offset` / `far_offset` are already
  asymmetric in `b` (§5.1), so the shell verts straddle a shifted centre.
- The **inset-frame vert** is additionally pushed along the vertex normal by
  `centre_offset` (§4.2), so the in-plane frame rides with the shifted
  cross-section rather than staying pinned in the surface. Under `use_boundary`,
  each boundary vert (§6.1) takes the same push.

At `b = +1`: `near_offset = 0`, `far_offset = t`, so the wire sits entirely on
the `+` side of the surface (the near shell vert coincides with the surface). At
`b = -1` it sits entirely on the `−` side. At `b = 0` it is centred.

### 5.4 Relative offset

When `use_relative_offset` is set, every per-vertex magnitude (both the inset and
the shell offset) is scaled by a **per-vertex relative factor** so the wire
thickness tracks the local geometry scale: a vertex surrounded by long edges gets
a thicker wire than one in a finely subdivided region. When `use_relative_offset`
is clear, the factor is `1.0` everywhere (absolute thickness). The factor is
applied uniformly to the in-plane half-width and to all three shell distances
(`near_offset`, `far_offset`, `centre_offset`) for that vertex, so the whole
local cross-section scales together.

The exact factor is the part that needs care, because the naming in this corner
of the algorithm is misleading. The quantity is descended from a "median edge
length" helper, but **it is not a statistical median** — it is a
*degree-normalized arithmetic mean*, and the set it averages is defined by a
**vertex** predicate, not an edge one. Getting either of those wrong silently
diverges from BMesh, so this section pins both precisely.

#### The region-vertex predicate

The tagging pass (§3) marks a vertex as **in-region** exactly when it is a corner
of at least one tagged face. Call that predicate `in_region(v)`. Note this is a
property of the *vertex*, derived from face membership — it is **not** "the edge
belongs to a tagged face". The two usually coincide but can differ on a
non-convex selection (see the border-vertex discussion below). The whole tagged
vertex set is established before any factor is computed and stays fixed for the
entire relative-offset pass, so the factor at one vertex never depends on the
order vertices are visited.

#### The factor

For an in-region vertex `v`, walk **every** edge incident to `v` (the full disk,
including any wire edges and any edges that leave the region). Sum the lengths of
just those edges whose *far* endpoint is in-region, then divide by the **total
number of incident edges** — the full degree of `v`, *not* the count of edges
that contributed to the sum:

```rust
fn relative_scale(v: Vertex) -> f32 {
    let mut sum = 0.0;
    let mut degree = 0;
    for e in v.incident_edges() {        // the full disk of v
        degree += 1;                     // every incident edge counts here
        let w = e.other_vertex(v);
        if in_region(w) {                // only the far-endpoint test gates the sum
            sum += e.length();
        }
    }
    if degree == 0 { 0.0 } else { sum / degree as f32 }   // degree, not the qualifying count
}
```

Two properties of this formula carry the parity contract and are each easy to get
subtly wrong:

- **Mean, not median.** There is no sorting and no middle-element selection. A
  vertex with three or more contributing edges of differing lengths takes their
  *average*, which a statistical median would not reproduce. (For exactly two
  contributing edges the mean and the two-element median coincide, which is why a
  lone quad — every corner degree 2 — cannot tell the two apart; see the note at
  the end of this section.)
- **The divisor is the full degree.** Edges that *don't* contribute to the sum
  (their far endpoint is outside the region) still inflate the denominator. So a
  border vertex, which has both in-region and out-of-region edges, divides a
  smaller numerator by a larger denominator and gets a correspondingly *smaller*
  factor than it would if only the contributing edges were counted.

#### The all-in-region fan

For a vertex whose every incident edge stays inside the region — every far
endpoint in-region — the numerator runs over the whole disk and the denominator
*is* the whole disk, so the factor is simply the **mean length of all incident
edges**. This is the common case (any vertex strictly interior to the selection,
and every vertex of a fully-selected mesh). The lone-quad corner is the
two-edge instance of it.

#### The mixed tagged/untagged border-vertex fan

A **border vertex** sits on the rim of a *partial* selection: it is in-region
(some tagged face uses it) but at least one of its incident edges leaves the
region. Wireframing a sub-block of a larger mesh with `use_relative_offset = true`
produces exactly these vertices, so the case is kernel-reachable and visible to
the parity gate. The formula above already covers it — there is no separate
border-vertex rule — but its two properties combine in a way worth spelling out:

- Only edges whose **far endpoint is in-region** enter the sum. An edge running
  to a vertex that belongs to *no* tagged face is dropped from the numerator.
- The dropped edge is **still counted in the degree**. The factor is the
  in-region edge-length sum spread over the full incident-edge count.

```
   border vertex b (● in-region, ○ out-of-region), on the rim of a partial selection:

         a ●             a, c : in-region neighbours  (edges b–a, b–c
           │                    contribute to the sum)
   c ●─────● b ───○ d     d   : out-of-region neighbour (edge b–d is
                                dropped from the sum but still counts
                                toward b's degree)

   factor(b) = ( len(b–a) + len(b–c) ) / 3     ← degree 3, not 2
```

Concretely, a border vertex with in-region edges of length `2` and `1.5` and one
out-of-region edge gets `(2 + 1.5) / 3 ≈ 1.167`, **not** `(2 + 1.5) / 2 = 1.75`.
The out-of-region edge never adds its length, but it does enlarge the divisor, so
the border wire is pulled thinner than an interior vertex with the same in-region
edges would be.

The far-endpoint test is what makes this a *vertex* rule rather than an *edge*
one, and on most selections the distinction is invisible because an edge between
two in-region vertices is itself a region edge. It becomes visible only on a
non-convex selection where two in-region vertices are joined by an edge that no
tagged face uses (e.g. a staircase or L-shaped block): that edge's length *is*
summed (both endpoints are in-region) even though the edge is not part of the
wired region. An implementor keying the sum on edge-in-region membership rather
than far-endpoint membership would drop such an edge and diverge.

#### A pitfall worth restating

Because a lone quad makes every corner degree 2 with both neighbours in-region,
the mean-vs-median distinction and the degree-vs-qualifying-count distinction
**both** collapse there: `(a + b)/2` is simultaneously the mean, the median, and
"sum over qualifying / full degree". A test built only on a lone quad therefore
cannot distinguish the correct rule from a true-median-over-region-edges
implementation. Pinning the rule at implementable depth needs a fixture with at
least one degree-≥3 interior vertex (to expose mean-vs-median) *and* at least one
border vertex (to expose the full-degree divisor) — see §13.

---

## 6. Boundary handling (`use_boundary`)

A boundary edge (§3) has only one loop of a tagged face, so the ordinary bridge
(§4.4) gives it a single strut pair and leaves the outer side of the tube open.
With `use_boundary` set, wireframe caps the rim by building an extra inset-frame
vertex per boundary vertex and an extra strut pair per boundary edge.

### 6.1 The boundary inset-frame vert

For each vertex of a boundary edge, create one extra inset-frame-style vertex
(call it `boundary_frame[i]`, indexed by its original vertex). It is placed like
the per-loop inset vert (§4.2), with a **boundary tangent** in place of the face
tangent. Find that tangent in these steps:

1. **Take two boundary edges.** Walk the vertex's disk cycle from its anchor
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.1, §6.5) and take the
   first two edges with the §3 boundary bit, `a` and `b`. They need not belong to
   one face. Each has exactly one tagged face.
2. **Average the normals.** The reference normal is the normalised sum of the two
   faces' stored normals. If one face holds both edges, its normal counts twice.
3. **Sum the directions of travel** along the rim, from the far end of `a`,
   through the vertex, to the far end of `b`. Each direction is a unit vector.
   The sum is not normalised.
4. **Cross** that sum with the reference normal, and normalise the product.
5. **Choose the sign.** Add the two edge tangents ([`INSET.md`](INSET.md) §4.3),
   which point into the faces. Negate the result of step 4 if its dot product
   with that sum is greater than zero.

In the code, a `BoundaryEdge` has two fields: `face` is the edge's one tagged face,
and `other_end` is the position of its far vertex. `edge_tangent` is the tangent of
[`INSET.md`](INSET.md) §4.3 for that edge in that face.

```rust
fn boundary_tangent(corner: Vec3, edges: &[BoundaryEdge]) -> Vec3 {
    let (reference, travel, into_faces) = match edges {
        [a, b, ..] => (
            (a.face.normal + b.face.normal).normalize_or_zero(),
            (corner - a.other_end).normalize_or_zero()
                + (b.other_end - corner).normalize_or_zero(),
            edge_tangent(a) + edge_tangent(b),
        ),
        [a] => (a.face.normal, corner - a.other_end, edge_tangent(a)),
        [] => unreachable!(),
    };
    let outward = travel.cross(reference).normalize_or_zero();
    if outward.dot(into_faces) > 0.0 { -outward } else { outward }
}
```

There is no straight case and no threshold. With the two edges in line, the two
directions of travel are equal and their sum has a length of about 2, so step 4
is at its most accurate there. The sum of the directions from the corner to the
two far ends cancels at such a vertex and leaves only rounding. It gives no
direction.

Example: the face `(0, 0)`, `(5, 4)`, `(10, 8)`, `(−3, 14)` at `z = 0` has normal
`+z`. At `(5, 4)` the boundary tangent is `(4, −5, 0) / √41`, out of the face, and
the face tangent (§4.3) is its opposite. At a `thickness` of 0.5 the boundary
frame vert is at `(5.156, 3.805)` and the inset-frame vert at `(4.844, 4.195)`.

At a straight corner of one face the two tangents are opposite, up to rounding,
whatever normal is stored. With a current normal the sign in step 5 puts the
boundary frame vert outside the face at a reflex corner too, because it comes from
the edge tangents and not from the corner's bisector.

The stored normals are read as they are ([`../BMESH.md`](../BMESH.md) §11.3), so a
stale one has these effects:

- **Tilted by less than 90° from the true normal.** The boundary tangent turns,
  because it is perpendicular to the reference normal. The face tangent of a bent
  corner does not. It lies in the plane of the corner's two sides, and the stored
  normal only chooses its sign (§4.3).
- **More than 90° from the true normal.** Both tangents also change sides: the
  boundary frame vert goes into the face and the inset-frame vert out of it.

The boundary tangent is zero in these cases, and the boundary frame vert then sits
on the vertex, apart from the §4.2 normal term:

- The reference normal is zero: the stored normals are zero, or the two faces'
  stored normals cancel exactly. Opposite normals that differ in a last bit do not
  cancel. Their sum is normalised to a unit reference normal in a direction left by
  rounding, and the boundary tangent and the even factor then follow that direction.
- The rounded directions of travel are exactly opposite. This happens only where
  the rim folds back on itself, and the rounding is that of the folds in §4.3.
- The sum of the directions is exactly parallel to the reference normal. A stale
  normal can do this. So can current ones, at the end of an edge shared by two
  tagged faces that both run along it the same way, if their boundary edges there
  leave it at the same angle; where rounding keeps the two from being exactly
  parallel, the tangent is a unit vector in a direction left by that rounding. Its
  even factor is then near the maximum (see "Sides that fold only in projection"
  below).

The vert is then placed as in §4.2, with the vertex's relative factor (§5.4) as
`scale` and the `centre_offset` of §5.1:

```rust
let even = if use_even_offset { rim_even_factor(corner, edges, reference) } else { 1.0 };
let mut position = corner + boundary_tangent * (thickness / 2.0 * scale * even);
if offset != 0.0 {
    position += vertex_normal * (centre_offset * scale);   // not scaled by `even`
}
```

The test on `offset` is the shortcut of §4.2.

A vertex with only one boundary edge uses that edge alone, as the `[a]` arm shows.
Such a vertex needs an edge with three or more loops of tagged faces. An example is the
centre of a closed ring of tagged faces with one more tagged face standing on a
spoke: that face's other edge at the centre is the only boundary edge there.
Its even factor is 1, because there is no second edge to measure an angle to.

Each boundary vertex gets exactly one boundary vert, created the first time a
boundary edge touches it (a per-vertex guard prevents duplicates). Which edge
touches it first does not affect the position, only where the vert is stored (§4.5).

On a manifold rim a boundary vertex has two boundary edges for each fan of faces
that meets there, and one fan is the ordinary case. A vertex where fans touch,
or the spine vertex of a radial-`k` fan (§11.4), can have more than two. Step 1
takes the first two in the disk cycle and ignores the others. Every cap quad at
that vertex uses the one boundary vert.

#### The even factor at the rim

With `use_even_offset` set, the boundary vert takes a factor from the angle between
its two boundary edges, not from the angle of a face corner. Use the edges `a` and
`b` of step 1 and the reference normal of step 2:

1. **Take the two sides** from the vertex to the far ends of `a` and `b`, at their
   full length.
2. **Project** each side onto the plane perpendicular to the reference normal, by
   subtracting its component along that normal.
3. **Measure** the angle between the two projections as §4.3 does, by the chord
   between their unit vectors. The projections are normalised here, after step 2.
4. **Convert** the angle to the factor with the `even_factor` of §4.3, which has the
   same `1e-8` test and the same absolute value.

```rust
fn rim_even_factor(corner: Vec3, edges: &[BoundaryEdge], reference: Vec3) -> f32 {
    let [a, b, ..] = edges else { return 1.0 };       // one boundary edge
    let project = |side: Vec3| side - reference * side.dot(reference);
    let side_a = project(a.other_end - corner);
    let side_b = project(b.other_end - corner);
    even_factor(side_a, Vec3::ZERO, side_b)           // §4.3
}
```

All of it is single precision. The angle is unsigned and lies between 0 and `PI`,
both included. It does not say on which side of the rim the faces lie: a reflex
corner of 270° has an angle of 90° and the factor of a square corner, `√2`. Swapping
`a` and `b` does not change it.

On a fold, the projected angle differs from the angle between the edges in space.
Take the triangles `(0, 0, 0)`, `(0, 6, 0)`, `(−2, 3, 6)` and `(0, 0, 0)`,
`(3, 2, 9)`, `(0, 6, 0)`. The boundary edges at the origin are 37.3° apart in space.
The reference normal is `+z`, and their projections `(−2, 3, 0)` and `(3, 2, 0)` are
90° apart. The factor is `1.414`, where the angle in space would give `3.129`.

The special cases follow from the arithmetic:

- **One boundary edge.** The factor is 1.
- **Straight rim.** The projections are opposite, the angle is `PI`, and the factor
  is exactly 1. As in §4.3, it is still exactly 1 at the smallest bends.
- **Folded rim.** As the two projections close on each other, the angle goes to 0
  and the factor to its maximum of about `2.288e7` (§4.3). There is no guard and no
  limit. At the point of a flat needle of `2^-12` radians the factor is `8194.9`,
  the same as for the face corner.
- **Sides that fold only in projection.** A stale reference normal can lie in the
  plane of the two sides, and both projections then lie on one line. If they point
  the same way, the factor is the maximum although the rim is open in space: sides
  `(3, 0, 1)` and `(5, 0, −2)` with a reference normal of `+z` have a unit boundary
  tangent along the y axis, and at a `thickness` of 0.5 the vert lands about
  `5.7e6` away. If they point opposite ways, the factor is 1.

  Current normals reach the same-way case where two tagged faces run the same way
  along a shared edge and their boundary edges leave its end at the same angle, the
  last case of the zero-tangent list above. The unit sides then differ only along
  the reference normal, so their projections agree up to rounding. Usually rounding
  also leaves a unit tangent, with a factor near the maximum. The boundary vert
  lands far away, and both its direction and its distance depend on rounding. Where
  the tangent rounds to zero, the vert stays on the vertex.
- **A side with no direction.** The projection of a side parallel to the reference
  normal is zero, and so is that of a boundary edge with no length. It stays zero
  when normalised, and its chord to the other unit vector has length 1. That is an
  angle of 60° and a factor of 2. The boundary tangent need not be zero here. If
  both projections are zero, the angle is 0 and the factor is the maximum, but the
  boundary tangent is normally zero there and the factor has no effect. A
  projection counts as zero only when its squared length is at most
  `1e-35`; a larger rounding residue is normalised to a unit vector in the
  direction of that residue.
- **Zero reference normal.** Nothing is subtracted, so the angle is the one in
  space. The boundary tangent is zero, so the factor has no effect. Opposite normals
  give a zero reference only when they cancel exactly (the first case of the
  zero-tangent list above).

### 6.2 The boundary strut pair

For each boundary edge, emit a second pair of quads — the rim cap — bridging the
boundary inset-frame verts to the shell verts, mirroring §4.4 but on the outer
side. Let `boundary_a`, `boundary_b` be the boundary inset-frame verts (§6.1) and
`neg_a`, `neg_b`, `pos_a`, `pos_b` the shell verts (§4.1) at the edge's two ends:

- `(boundary_b, boundary_a, neg_a, neg_b)` on the `−` side;
- `(boundary_a, boundary_b, pos_b, pos_a)` on the `+` side.

These windings are the *opposite* of the §4.4 inner struts, so the cap faces
point outward from the wire on the rim's outer side. In cross-section through one
boundary edge, the inner strut pair (§4.4) and this rim cap together close the
tube into a full four-quad ring:

```
   cross-section through a boundary edge's tube (edge runs into the page)

         pos ●━━━━━━━━━━━● boundary_pos    ← rim cap, + side (§6.2)
            /│            ╲                   wound opposite the inner + strut
           / │             ╲
   frame  ●  │ inner strut  ● boundary       ← boundary inset-frame vert (§6.1),
           \ │  pair (§4.4)  ╱                  outer-side cap hinge
            \│             ╱
         neg ●━━━━━━━━━━━● boundary_neg    ← rim cap, − side (§6.2)

   inner side  ←———————→  outer (rim) side
```

The `frame` vert and the `pos`/`neg` shell verts come from the ordinary bridge
(§4.4); `use_boundary` adds the single `boundary` inset-frame vert on the outer
side and the two cap quads (`━`) that join it to the same `pos`/`neg` shell hub.
Together with the ordinary strut pair on the inner side, these close the boundary
edge's tube into a full four-quad ring, so the wire is watertight along the rim.
Without `use_boundary`, the outer (`━`) side is absent and the rim tube stays
open on its outer face.

---

## 7. Removing the original geometry (`use_replace`)

With `use_replace` clear, wireframe removes nothing. Every original vertex, edge and
face stays, the tagged faces included. A lone quad gives 16 vertices and 9 faces: 8
struts and the quad itself.

With `use_replace` set, wireframe deletes original vertices once the struts are
built. A vertex is **wired** if a tagged face uses it (§3). A face is **partly wired**
if at least one of its vertices is wired and at least one is not.

1. **Mark the vertices to keep.** For each original face that is partly wired, keep
   all its vertices. A tagged face is never partly wired, so it keeps nothing.
2. **Delete every wired vertex not marked**, in storage order. Deleting a vertex also
   deletes every edge and every face that uses it, tagged or not. The edges go in disk
   order from the vertex's first edge, each after its faces, which go in radial order
   from the entry. The vertex goes last.

```rust
let mut keep = vec![false; original_vertex_count];
for face in original_faces {
    let wired = face.vertices().filter(|v| is_wired[v]).count();
    if wired > 0 && wired < face.vertex_count() {
        for v in face.vertices() { keep[v] = true; }
    }
}
for v in original_vertices {
    if is_wired[v] && !keep[v] { delete_vertex_with_its_edges_and_faces(v); }
}
```

Which vertices were wired is fixed before step 1. Keeping a vertex does not make
another face partly wired, so the order of the faces does not matter.

The order of step 2 decides which slots later operators fill first, since a new element
takes the slot freed last ([`../BMESH.md`](../BMESH.md) §3, *Storage order*). It does not affect the wire, which is stored already.

These results follow:

- **An untagged face whose vertices are all wired** keeps none of them. It is removed
  with the first of its vertices to go, although it was not in the selection. It
  stays only if other, partly wired faces keep every one of its vertices.
- **A partly wired face** always stays, because no vertex of it is deleted.
- **A tagged face** stays if every one of its vertices is kept. Its struts are then
  built round a face that is still there.
- **An edge** stays if both its vertices do, even when no face is left on it.
- **An edge with no face** keeps no vertex. It is deleted if either of its vertices is.
  An unwired vertex at its other end stays, and is loose if no other edge is left on
  it.
- **An unwired vertex** is never deleted.

Examples on a 3×3 grid of faces, with its 16 vertices numbered row by row from 0 and
its 9 faces from 0 (the middle face is 4, with vertices 5, 6, 10 and 9):

| Tagged faces | Original vertices left | Original faces left |
|---|---|---|
| all | none | none |
| all but the middle one | none | none: the untagged middle face goes too |
| all but the middle one and corner face 0 | 0, 1, 4, 5 | face 0. The middle face loses vertices 6, 9 and 10. |
| 0 and 1 | all but 0 and 1 | the seven untagged faces |
| the middle one | all | all nine, the tagged face included |

---

## 8. Crease on hub edges (`use_crease`)

When `use_crease` is set, wireframe writes an edge-crease weight onto the
**hub edges** — the radial edges that join an inset-frame vert to its
corresponding shell vert (the `inset → pos` and `inset → neg` edges, and, with
`use_boundary`, the `boundary → pos` / `boundary → neg` edges). These are the
edges that run *across* the wire from the surface frame out to each shell side;
creasing them keeps the wire's longitudinal corners sharp under a subsequent
subdivision-surface pass.

The crease layer is a named float edge layer; if it does not yet exist on the
mesh it is created. Each qualifying edge is located by its two endpoints (the
inset/boundary vert and the shell vert) and assigned `crease_weight`. No other
edges are creased — the struts' long edges and the window edges are left
uncreased.

The layer is named `crease_edge`. The flag changes no position and no topology, so a
test of it has to compare that layer's values. [`BMESH.md`](../BMESH.md) §10.2
says which custom data layers take part in a mesh comparison.

---

## 9. Material offset (`material_offset`) — read but not applied here

The BMOP reads the `material_offset` slot but, in this kernel-operator form,
invokes the wireframe core with a **zero** material offset and an unbounded
material clamp. The core *can* bias each generated strut face's material index
(adding the offset and clamping into the valid material range), but the kernel
operator does not pass a non-zero value, so generated faces inherit the source
face's material slot unchanged.

An implementor matching the **BMOP** should therefore treat `material_offset` as
a no-op at this layer. The richer modifier path that drives the same core passes
the offset through and *does* shift materials; that is out of scope for the
kernel operator and tracked as its own matrix row. This is flagged so a faithful
BMOP reproduction is not marked divergent for *failing* to shift materials.

---

## 10. Customdata / attribute interpolation

New elements take their attributes as follows:

- The two corners of a strut or rim cap quad that came from the source loop at corner `a` take loop
  `a`'s customdata (UVs, vertex colours, any per-loop layer); the two from corner
  `b` take loop `b`'s. No interpolation is performed — each new corner takes a
  *copy* of an existing source corner's data (§4.4), so a UV island is carried
  onto the strut as flat copies of the two endpoint corners' UVs rather than a
  resampled gradient.
- The shell verts and inset-frame verts duplicate their source vertex's
  per-vertex customdata (they are created as copies of the original vertex).
- The boundary verts (§6) likewise copy their source vertex's per-vertex data.
- Every strut and rim cap quad copies the per-face data and the material index of its
  source face (§10.1).
- A new edge copies nothing. Each of its layers holds the default value, unless
  `use_crease` writes the crease.

The only *written* (non-copied) attribute is the edge crease of §8, applied to
the hub edges when `use_crease` is set.

### 10.1 Header flags

| Element | Smooth (face), seam and sharp (edge) | Hidden | Selected |
|---|---|---|---|
| strut and rim cap quads (§4.4, §6.2) | smooth if the source face is | hidden if the source face is | never |
| shell, inset-frame and boundary verts (§4.1, §4.2, §6.1) | | hidden if the source vertex is | never |
| every new edge | not a seam, not sharp | no | never |
| original elements that §7 leaves | kept | kept | kept |

The source face of a strut is the tagged face whose corner it was built for. On an
edge between two tagged faces, each face's pair follows its own face. A rim cap
follows the one tagged face on its edge.

No new edge has an example, so a strut's long edges do not take the seam, sharp or
hidden flag of the original edge they run along. `use_crease` writes the crease layer
and changes no flag.

`faces.out` leaves out hidden faces. The struts and the rim caps of a hidden source
face are built but not reported. This is what a run with the operator's default flags
does. The faces are listed in storage order, which is the creation order of §4.5 unless
the mesh had free face slots before the call.

The operator carries the framework's selection flush ([`../BMESH.md`](../BMESH.md) §6).
It never selects a created element: no new edge can become selected because both its
vertices are new and unselected, and no new face can because its edges are not.

---

## 11. Element-count deltas and edge cases

Let the tagged region have `F` faces, and let face `f` have degree `d_f` (number
of edges/corners), so the total corner count is `L = Σ d_f`. Let `V_t` be the
number of distinct tagged vertices and `E_b` the number of boundary edges.

- **Inset-frame verts:** `L` (one per corner).
- **Shell verts:** `2 · V_t` (a `+`/`−` pair per tagged vertex).
- **Boundary verts:** `V_b` (one per distinct boundary vertex) when
  `use_boundary`, else `0`.
- **Strut faces (interior bridge):** `2 · L` (a `+`/`−` pair per corner).
- **Boundary cap faces:** `2 · E_b` when `use_boundary`, else `0`.
- **Original verts removed:** with `use_replace`, the tagged verts that §7 does not
  keep; else `0`.
- **Original edges and faces removed:** with `use_replace`, all that use a removed
  vert, untagged faces included; else `0`.

Edge-case taxonomy:

### 11.1 Isolated single face

A lone tagged quad (no neighbours) has four boundary edges. Without
`use_boundary` it becomes an open four-strut frame (8 strut faces); with
`use_boundary` each rim edge is capped, closing every tube (8 + 8 = 16 faces).
The original face and its four verts come on top of these counts, unless
`use_replace` removes them.

### 11.2 Region interior to a larger mesh

Wireframing the centre face of a 3×3 grid wires only that face. Each of its four
edges is shared with a surrounding face, but that face is untagged, so all four are
wire boundaries (§3). The eight surrounding faces are partly wired, so under
`use_replace` they keep all their vertices, the centre face's four included. The
centre face then stays as well (§7).

### 11.3 Shared interior edge

Two tagged faces sharing an edge make that edge a wire *interior* edge: each face
contributes a strut pair, and the four quads wrap the shared edge into a closed
tube with no rim cap needed (the edge is never a wire boundary). This is the
case that distinguishes wireframe's interior tubes from its boundary caps.

### 11.4 Non-manifold region edges and >2-boundary-edge cap vertices

This is the case where the tagged region is *not* a manifold patch: an edge is
used by **three or more** loops of tagged faces (a radial fan deeper than two), or a
vertex is touched by more than two boundary edges. The behaviour here is
fully determined. There is no special case and no rejection, because every phase of
§4–§6 is written per-corner and per-edge, so the radial fan depth simply scales the
per-edge work. Neither the topology nor the positions depend on the order of `faces`.
The cap position at a vertex with more than two boundary edges depends on the vertex's
disk order (§6.1 step 1). This section
pins exactly *how* the existing rules compose on such an input, so an implementor
gets the same topology BMesh does without inventing a non-manifold sub-algorithm.

#### The interior/boundary classification generalises directly

The §3 classification is a single predicate per edge: an edge is a **wire
boundary** iff *no other loop of a tagged face* is on it. That predicate has no notion of
"two": it asks only whether there is a second such loop. A face that uses the edge twice
counts twice. So:

- An edge with **one** loop of a tagged face is a wire boundary (the ordinary §4.4 single
  strut pair, capped by §6 under `use_boundary`).
- An edge with **two** such loops is interior (the §11.3 manifold tube: two
  strut pairs wrapping it into a four-quad ring).
- An edge with **three or more** such loops is *also* interior: the second one
  settles it, however many more there are.
  **Each** of its `k` loops still contributes its own strut
  pair (§4.4), so a radial-`k` interior edge is wrapped by `k` strut pairs =
  `2k` quads, not the `4` of the manifold case.

There is no rim cap on an interior edge of any depth (caps are only built for
wire-boundary edges, §6), so a radial-`k` edge needs no `use_boundary`
consideration at all — it is simply lined by `2k` strut quads that meet at the
shared shell hub verts (§4.1) of its two endpoints.

#### The shell hub is shared across the whole fan

The shell verts (§4.1) are keyed by *original vertex*, one `+`/`−` pair per
tagged vertex — **not** per face and **not** per edge. So every strut pair
incident to a shared vertex, no matter how many faces meet there, anchors its
hub end on the *same* two shell verts. A radial-`k` edge's `2k` strut quads
therefore all meet at the two shared shell pairs at its endpoints, welding into
a single hub exactly as the manifold (`k = 2`) tube does — the fan depth only
multiplies the number of quads fanning out from that shared hub. The inset-frame
verts (§4.2), by contrast, are per-loop, so each of the `k` loops still gets its
own inset-frame vert at that corner; the `k` strut pairs splay out from the
shared hub to `k` distinct inset edges.

#### Exact element counts (radial-`k` spine, all faces tagged)

The §11 formulas already account for this with no modification, because they are
written in terms of corners `L`, tagged verts `V_t`, and boundary edges `E_b` —
quantities that absorb the fan depth automatically. Worked example: a fan of `k`
quads sharing one spine edge, all tagged, `use_replace` clear.

Let the spine edge be `{s0, s1}`. Each quad contributes 4 corners, so
`L = 4k`. Every vertex is tagged, and there are `2k + 2` distinct verts (the two
spine verts plus two non-spine verts per wing), so `V_t = 2k + 2`. The spine edge
is the only interior edge (radial-`k`); every other edge has a single loop,
giving `E_b = 3k` boundary edges (each wing has 3 non-spine edges).

| Quantity | Formula (§11) | Radial-`k` spine value |
|---|---|---|
| Inset-frame verts | `L` | `4k` |
| Shell verts | `2·V_t` | `4k + 4` |
| New verts (no boundary) | `L + 2·V_t` | `8k + 4` |
| Total verts (+ originals, no replace) | `+ V_t` | `10k + 6` |
| Strut faces (interior bridge) | `2·L` | `8k` |
| Retained source faces (no replace) | `F` | `k` |
| Total faces (no boundary) | `2·L + F` | `9k` |
| Boundary verts (`use_boundary`) | `V_b` | `2k + 2` |
| Boundary cap faces (`use_boundary`) | `2·E_b` | `6k` |

For `k = 3` (the canonical radial-3 T-junction): without `use_boundary`,
`10·3 + 6 = 36` verts and `9·3 = 27` faces; with `use_boundary`, `36 + (2·3+2) =
44` verts and `27 + 6·3 = 45` faces. The spine edge alone is wrapped by `2k = 6`
strut quads meeting at its two shared shell hubs.

#### The >2-boundary-edge cap vertex

A spine vertex of a radial-`k` fan touches `k` boundary edges (one per wing's
non-spine side at that end) plus the interior spine edge. With `use_boundary`,
§6.1 builds **one** boundary inset-frame vert per such vertex (the per-vertex
guard ensures exactly one regardless of how many boundary edges touch it), and
§6.2 emits a cap strut pair for **each** of the `k` boundary edges. All `k` caps
at that vertex hinge on that single boundary vert.

The §6.1 boundary tangent is derived assuming *at most two* boundary edges meet
at the vertex (the well-defined rim-corner case). With more than two, there is no
canonical "tangent along the rim" — the rim forks. BMesh resolves this
deterministically: §6.1 takes the first two boundary edges in the vertex's
disk cycle, with the one tagged face of each, and every cap quad at that vertex
uses the resulting vert. The result is therefore stable and reproducible — the same input
always yields the same cap geometry, and the topology is unconditionally the
counts above — but the cap's *placement* is a single representative tangent, not
a per-fork average. An implementor reproducing BMesh must match the topology
exactly and should take the cap position from the §6.1 two-edge tangent rather
than attempting a multi-edge bisector; the position is compared within the §13
tolerance, and the well-defined axis is the topology, which is exact.

Empirically (probing the radial-3 T-junction through both `use_boundary` values),
the post-wireframe mesh is **isomorphism-stable across repeated runs** and the
counts match the table above exactly, confirming the behaviour is pinned, not
ill-defined. The single soft spot is the geometric *quality* of the multi-fork
cap, never its topology or determinism.

### 11.5 Degenerate inputs

A zero-thickness wire (`thickness = 0`) still builds the full topology. Every new
vert sits on its original vertex whatever `offset` is, because `offset` only
divides the thickness between the two sides (§5.1).

A face whose vertices lie on one line or in one point is wired like any other, with all
its elements. An exact fold or a corner with a zero-length side has no tangent (§4.3),
but a fold whose directions round apart has one. A straight corner depends on the
current normal ([`../BMESH.md`](../BMESH.md) §11.1.4):

- If the sum that gives the normal cancels exactly, the normal is zero and the corner
  has no tangent.
- If rounding leaves a residue above the limit, the normal is a unit vector and the
  corner gets a tangent from it.

At a corner with no tangent the frame vert stays on the corner, apart from the §4.2
normal term.

---

## 12. Complexity

Wireframe is linear in the size of the whole mesh. The shell pass walks all original
vertices once, and the inset-frame and bridge passes each walk all original faces once,
skipping the untagged ones. This gives the storage order of §4.5. An implementation can
sort the tagged vertices and faces into storage order instead. The work on the tagged
elements is:

- Tagging (§3): O(L), plus a radial walk per edge for boundary classification,
  O(Σ edge radial degree).
- Shell verts (§4.1): O(V_t).
- Inset-frame verts (§4.2): O(L).
- Bridge (§4.4) and boundary cap (§6): O(L), with a constant number of quads per loop.
- Replace (§7): one pass over the corners of every original face, tagged or not, plus
  one over the original verts. It is linear in the whole mesh, not in the region.

Scratch storage is three per-original-vertex arrays (the two shell-vert slots and
the relative-scale factor) sized to `totvert_orig`, a per-loop inset-vert array
sized to `L`, and (with `use_boundary`) a per-vertex boundary-vert array. No
per-corner heap allocation in the bridge pass once the arrays are sized.

---

## 13. Equivalence and testing

Two wireframe implementations are compatible if, for every parameter set and
every input region, the post-wireframe meshes are **isomorphic per
[`MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo floating-point tolerance on
positions. The inset tangent (§4.3), the shell offset (§5), and the relative-offset
factor (§5.4) all accumulate in finite precision, so positions are compared within a
small epsilon.

Isomorphism does not cover storage. An implementation that also matches BMesh there
creates its elements in the order of §4.5, deletes them in the order of §7 and reports
`faces.out` in storage order (§10.1).

The topology must match exactly: one strut pair per corner, one rim cap per
boundary edge under `use_boundary`, the shared-edge tube closure (§11.3), and the
original elements that §7 leaves: all of them with `use_replace` clear.

Strong A/B cases to cover (with the `bmesh-compat-tests/src/fixtures.rs` fixtures
they build on):

- **Single isolated quad** (`Fixture::quad`) — the foundational frame; with and
  without `use_boundary` to contrast the open vs capped rim (8 vs 16 strut
  faces). The default-parameter scaffold.
- **Centre face of a 3×3 grid** (`Fixture::grid_3x3_faces`) — §11.2 interior
  region; the surround and all the original verts stay under `use_replace` (§7).
- **Two faces sharing an edge** (`Fixture::two_quads_shared_edge`) — §11.3 shared
  interior edge: the tube closes without a rim cap on the shared edge.
- **Radial-3 T-junction fan** (`Fixture::tjunction_three_quads`) — §11.4
  non-manifold region: three quads share one spine edge, all tagged. The spine is
  a radial-3 interior edge (wrapped by `2k = 6` strut quads at the shared hubs),
  and each spine vertex is a >2-boundary-edge cap vertex under `use_boundary`.
  Pins the radial-`k` counts (`k = 3`: 36 verts / 27 faces without boundary, 44 /
  45 with) and the deterministic multi-fork cap. Run with `use_boundary` clear and
  set to exercise both the interior-fan tube and the >2-boundary-edge cap.
- **`use_boundary` blocks vs zero contrast** — the same fixture with
  `use_boundary` set (rim capped) and clear (rim open), so the parameter's effect
  is pinned by a contrast pair rather than only the "fires" side.
- **`use_even_offset` on a sharp corner** (a folded or acute fixture) — pins the
  §4.3 shell-angle correction against a plain inset.
- **`use_even_offset` on a spike** (`Fixture::spike_tri`) — the §4.3 table.
  Compare positions relative to their magnitude: the frame vert lands thousands
  of units away, where single precision is coarser than an absolute epsilon.
- **`use_boundary` with `use_even_offset`**: §6.1's rim factor. Use a reflex corner,
  which an angle over 180° would send to a factor of 1, and a rim shared by two
  folded faces, where the projected angle differs from the angle in space.
- **`offset` bias** (`±1` vs `0`) — pins the §5.3 off-centre slide. With
  `use_boundary` set, the boundary verts slide too.
- **`use_relative_offset` all-tagged fan** (`Fixture::irregular_quad`) — the
  lone-quad case where every corner is degree 2 and both neighbours are
  in-region, so the §5.4 factor is the mean of the two incident edges. Pins the
  fan-interior factor but, being degree 2 everywhere, *cannot* distinguish the
  degree-normalized mean from a statistical median.
- **`use_relative_offset` mixed border-vertex fan** (`Fixture::grid_3x3_graded_faces`,
  partial selection) — wire a 2×2 sub-block of the graded grid so the rim
  carries **border vertices** (in-region, but with edges leaving the region) and
  the block centre is a degree-4 interior vertex with unequal edge lengths.
  Together these expose both subtleties of §5.4 that the lone quad hides: the
  full-degree divisor on the border vertex and the mean-not-median on the
  degree-4 interior vertex. Contrast with `use_relative_offset` cleared (factor
  `1.0`) on the same selection.
- **`use_replace` set and clear** (§7). Include a 3×3 grid with only the
  middle face untagged: a rule that keeps every untagged face passes on any selection
  without such a face.
- **`use_crease`** (§8). Compare the `crease_edge` layer's values.
- **Several faces, given out of storage order** (§4.5), with `use_boundary` and
  `use_replace` each set and clear, on a fresh mesh and on one with free slots. Compare
  every element by its place in storage, and `faces.out` in order.
- **A face that uses one edge twice**, with `use_boundary`: no cap on that edge (§3).
- **Two wired edges between the same two vertices** (§4.5).

For each, the assertion is `CanonicalMesh::from_loopmesh(&lm) ==
CanonicalMesh::from_bmesh(&bm)` after wireframe runs on the identically built
input pair.

---

## 14. Out of scope

### 14.1 Deliberately excluded (modifier/editor-layer behaviours)

The two axes below live in Blender's wireframe **modifier** layer, *above* the
kernel BMOP that this guide and the parity gate target. Neither *effect* is
observable to the canonical A/B comparison (`bms_wireframe` runs the BMOP, not
the modifier), but for two different reasons, spelled out per item below: the
applied `material_offset` effect rides on a slot that **is** present in the BMOP
surface but is read and then neutralized to a zero offset, so the slot is
reachable yet the applied add-and-clamp is not; the vertex-group falloff has **no
slot at all** in the BMOP surface, so neither its input nor its effect is
reachable. Either way the modifier-layer behaviour is unobservable through
`bms_wireframe`. They are therefore
**triaged-excluded** — by-design omissions, not unimplemented parity gaps — and
carry 🚫 rows in the matrix file
[`bmesh-parity/operators/wireframe.md`](https://github.com/kurn-app/bmesh-parity/blob/main/operators/wireframe.md).
This follows the established exclusion convention for modifier/sculpt-layer data
documented in [`BMESH.md`](../BMESH.md) §10.2, and the local precedent of the §9
`material_offset` BMOP-layer 🚫 row.

- **Applied `material_offset` (modifier path).** The wireframe core *can* bias a
  generated strut face's material index (add the offset, then clamp the result
  into the mesh's valid material-slot range), but the kernel BMOP never exercises
  that path: it reads the slot and then invokes the core with a **zero** material
  offset and an unbounded clamp (§9), so generated faces always inherit the
  source face's material unchanged. The *applied* add-and-clamp behaviour happens
  only in the separate modifier driver, which the BMOP — and hence the canonical
  gate — never reaches. Because the offset can never take effect through
  `bms_wireframe`, no A/B fixture can make it visible, so the applied behaviour is
  invisible to the parity gate and deliberately excluded. (This is the *applied*
  counterpart of the already-excluded §9 row, which records the BMOP's
  read-but-not-applied zero-offset behaviour.)

- **Vertex-group / per-vertex thickness falloff.** Blender's modifier accepts a
  deform-group index plus an inversion flag and scales each vertex's offset by
  that group's per-vertex weight, tapering the wire thickness across the mesh.
  This input is **not present in the BMOP slot surface at all**: the verified
  wireframe slots are `faces`, `thickness`, `offset`, `use_replace`,
  `use_boundary`, `use_even_offset`, `use_relative_offset`, `use_crease`,
  `crease_weight`, and `material_offset` (§1)
  — there is no deform-group slot. The weight lookup is a modifier/editor concern
  that never enters the kernel operator, so it cannot be driven or observed
  through the canonical A/B gate and is deliberately excluded on the same grounds.

The precedent for both is the §9 BMOP-layer `material_offset` 🚫 row together
with the [`BMESH.md`](../BMESH.md) §10.2 modifier/sculpt-data exclusion
convention (the same convention behind the Multires `CD_MDISPS` 🚫 rows on
[`inset_region`](https://github.com/kurn-app/bmesh-parity/blob/main/operators/inset_region.md),
[`solidify`](https://github.com/kurn-app/bmesh-parity/blob/main/operators/solidify.md), and
[`reverse_faces`](https://github.com/kurn-app/bmesh-parity/blob/main/operators/reverse_faces.md)): behaviour that
is genuinely Blender-modifier/editor-specific, not part of mesh-kernel semantics,
and invisible to the canonical comparison is excluded rather than tracked as an
open gap.
