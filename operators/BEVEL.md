# Bevel

This document describes the **bevel** operation: the "round off this edge or
this corner into a smooth, multi-faceted transition" tool. Where a sharp edge
or a pointed vertex meets the rest of the surface at an abrupt crease, bevel
replaces the crease with a strip (for an edge) or a cap (for a vertex) of new
geometry that bridges the two — at its simplest a single new chamfer, at its
richest a many-segment fillet following a custom profile curve.

Bevel is the largest and most geometry-heavy operator in the kernel. The
topological surgery (which verts, edges, and faces appear and how they are
stitched) is only half of it; the other half is a numeric **placement** problem
— solving for where each new vertex sits so that adjacent bevels meet cleanly,
profiles are evenly spaced, offsets are measured consistently, and the result
does not self-overlap. Blender solves the placement half with a dedicated
geometry solver (including a linear-algebra step for the multi-segment
intersection patches). This guide deliberately **does not** attempt to
distil that full solver. It pins down:

- the operator's purpose and its **complete parameter / slot surface** (§1), so
  the parity matrix records the full gap; and
- the **foundational single-segment vertex bevel** in enough algorithmic
  detail to implement it from this guide alone (§3–§6).

Everything beyond that foundation — edge bevel, multiple segments, the profile
curve, miters, overlap clamping, normal/seam/material propagation — is described
here only as a **forward stub** (§7): a sentence per parameter naming what it
does and where its algorithm will eventually be documented, so an implementor
knows the shape of the remaining work without mistaking a stub for a spec.

The single primitive at the bottom of the simplest case is ordinary
face-construction plus vertex-creation, the same kernel primitives the
constructive operators stand on
([`CREATE_VERT.md`](CREATE_VERT.md), [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8);
bevel adds no new Euler operator, it composes existing ones with a heavy
placement computation.

```
   a single beveled vertex of valence 3 (three incident edges), one segment

        before                              after

            * v                              A
           /|\                               |
          / | \                          e0  |          (r_0, r_1, r_2 = the new
         /  |  \                              r_0           ring verts, one per
        /   |   \                            /  \           incident edge, offset
       e0  e1   e2          -->             /    \          from v along that
      /     |     \              (r_2,r_0) / cap  \ (r_0,r_1)   edge)
     A      B      C                      /  face  \
     (the three neighbours)              r_2 ------ r_1   the three ring/chamfer
                                          |  (r_2,r_1) |    edges (r_0,r_1),
                                      e2  |            | e1  (r_1,r_2), (r_2,r_0)
                                          |            |     are the triangular
                                          C            B     cap's three sides;
                                                            each original edge
                                                            e_i now terminates
                                                            at its ring vert r_i
```

---

## 1. Purpose, slots, and parameters

Bevel takes a set of selected **edges** (edge bevel) or selected **vertices**
(vertex bevel) and replaces each selected element with new geometry: an edge
becomes a strip of one or more faces running along it; a vertex becomes a cap of
new faces closing off the corner. The amount of material the bevel consumes is
set by `offset` (interpreted per `offset_type`); the cross-sectional shape of
the transition is set by `segments` and the profile (`profile` /
`profile_type` / `custom_profile`).

### 1.1 Input / output slots

| Slot | Direction | Kind | Meaning |
|---|---|---|---|
| `geom` | in | element buffer (verts, edges, faces) | The selection to bevel. In **edge** mode the beveled elements are the manifold edges in this buffer; in **vertex** mode they are the verts. A face in the buffer contributes its boundary. **Every beveled edge must be manifold** (exactly two incident faces) — a hard precondition (§2). |
| `faces.out` | out | element buffer (faces) | The new faces the bevel created (the strip / cap faces and any fill). A set; the canonical comparison ignores enumeration order (§8). |
| `edges.out` | out | element buffer (edges) | The new edges the bevel created. |
| `verts.out` | out | element buffer (verts) | The new verts the bevel created. |

The three output buffers exist so the editor wrapper can flush the new geometry
into the selection. They carry no information not recoverable from the resulting
mesh, and the parity comparison ignores them (§8).

### 1.2 Parameters

| Parameter | Type | Meaning | Status |
|---|---|---|---|
| `offset` | float | How much material the bevel consumes, measured per `offset_type`. The operator is a no-op when `offset <= 0`. | foundational (§4) |
| `offset_type` | enum | How `offset` is interpreted: `OFFSET` (distance slid back along each adjacent edge), `WIDTH` (the straight-line width of the chamfer face), `DEPTH` (perpendicular distance from the original crease to the new surface), `PERCENT` (a fraction of each adjacent edge's length), `ABSOLUTE` (a fixed distance along the adjacent edge regardless of angle). `OFFSET` is the foundational slide (§4); all five — including how each non-`OFFSET` mode re-measures that slide for single-segment vertex bevel — are documented in §4.3. | foundational (§4 / §4.3) |
| `segments` | int | Number of faces across the bevel's cross-section. `1` is the foundational single-chamfer case (§3–§6). `≥ 2` produces a rounded multi-face fillet and pulls in the profile-spacing and intersection-patch solver (§7). | `segments == 1` foundational; `≥ 2` ⏸ |
| `profile` | float | Cross-section shape for `SUPERELLIPSE` profiles, `0..1`: `0.5` is a circular arc, `< 0.5` flattens toward a chamfer, `> 0.5` bulges. Only observable when `segments ≥ 2` (a single segment is a straight chamfer regardless of `profile`). | ⏸ (§7) |
| `profile_type` | enum | `SUPERELLIPSE` (the analytic family controlled by `profile`) or `CUSTOM` (a user-supplied curve in `custom_profile`). | ⏸ (§7) |
| `custom_profile` | pointer | The user-defined profile curve, consulted when `profile_type == CUSTOM`. | ⏸ (§7) |
| `affect` | enum | `VERTICES` bevels the selected verts; `EDGES` bevels the selected edges. Selects which of the two top-level algorithms runs. | `VERTICES` foundational (§3–§6); `EDGES` ⏸ (§7) |
| `clamp_overlap` | bool | When set, the effective offset is reduced wherever a larger offset would make two bevels (or the two ends of one bevel) collide, so the result never self-overlaps. | ⏸ (§7) |
| `material` | int | Material index assigned to the new bevel faces; `-1` means "inherit from an adjacent original face". | ⏸ (§7) |
| `loop_slide` | bool | When set, the bevel prefers to slide new verts **along existing edges** rather than enforcing strictly even offsets, which keeps the bevel attached to the original edge directions at irregular junctions. | ⏸ (§7) |
| `mark_seam` | bool | Propagate the **seam** edge flag across the new bevel geometry so a seam that ran into the beveled edge continues across the bevel. | ⏸ (§7) |
| `mark_sharp` | bool | The same propagation for the **sharp** (not-smooth) edge flag. | ⏸ (§7) |
| `harden_normals` | bool | Adjust the custom split-normals of the loops around the bevel so the flat bevel faces read as a hard transition while the adjacent original faces keep their shading. A shading-only effect (no topology change). | ⏸ (§7) |
| `face_strength_mode` | enum | Tag the new / affected / all faces with a "face strength" customdata value (`NONE` / `NEW` / `AFFECTED` / `ALL`), used downstream by the weighted-normal modifier. | ⏸ (§7) |
| `miter_outer` | enum | At a junction where beveled edges meet at a **reflex** (convex outer) angle, how to shape the corner: `SHARP` (the default V-join), `PATCH` (a small flat fill), or `ARC` (a rounded fill). | ⏸ (§7) |
| `miter_inner` | enum | The same choice at a **non-reflex** (inner) corner. | ⏸ (§7) |
| `spread` | float | How far an `ARC` / `PATCH` miter is spread away from the junction. | ⏸ (§7) |
| `vmesh_method` | enum | How the **vertex-mesh patch** at a multi-edge junction is filled when `segments ≥ 2`: `ADJ` (the adjacency-grid fill, the default) or `CUTOFF` (a flat cut across the junction). Only relevant for multi-segment edge bevel. | ⏸ (§7) |

The two per-element customdata weight layers (a per-vertex and a per-edge bevel
weight) scale `offset` locally per element when present; they are an input the
BMOP reads from the mesh rather than a slot. They are an §7 stub.

---

## 2. Preconditions and the structural picture

### 2.1 Preconditions

- **Manifold beveled edges.** Every edge that will be beveled must be manifold
  — exactly two faces on its radial cycle (radial count == 2, the manifold
  classification in
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2). The BMOP
  filters its `geom` edges to the manifold ones before running; a non-manifold
  edge in the selection is simply dropped. In vertex mode this surfaces as a
  requirement that the corner be locally manifold.
- **`offset > 0`.** A non-positive offset is a no-op: the operator returns with
  the mesh unchanged and the output buffers empty.
- **Enough incidence.** A vertex bevel needs the vertex to have at least two
  incident edges; an isolated or single-edge vertex has no corner to round and
  is skipped.

### 2.2 The two top-level algorithms

`affect` selects between two algorithms that share the same placement
machinery but differ in what they replace:

- **Vertex bevel** (`affect == VERTICES`) replaces each selected **vertex**
  with a ring of new verts — one per incident edge — and a cap that closes the
  ring. This is the foundational case this guide documents (§3–§6).
- **Edge bevel** (`affect == EDGES`) replaces each selected **edge** with a
  strip of faces running along it, and stitches the strips of edges that share a
  vertex together at that vertex with a junction patch. Edge bevel is a §7 stub.

Vertex bevel is the natural foundation because it isolates the "build a ring of
offset verts around one original vert and cap it" step without the
edge-to-edge strip stitching and the multi-edge junction patches that edge
bevel layers on top.

### 2.3 Count delta for the foundational case

For a single beveled vertex `v`, single segment, the count delta splits by
whether `v` is interior (a closed fan) or on a boundary (an open fan). Across
both cases the `n` original incident **edges survive** — each is re-pointed so
its `v` end now lands on that edge's ring vertex (§6) rather than on `v` — and
the `n` (interior) or `n−1` (boundary) original incident **faces survive**, each
re-stitched to gain one chamfer edge where its `v` corner was. So the only new
elements are the ring verts, the ring/chamfer edges, and (interior only) the cap
face; the only removed element is `v` itself.

**Interior vertex of valence `n`** (n incident edges, n incident faces forming a
closed fan):

- **Verts: +(n−1).** `+n` new ring verts (one per incident edge), `−1` for the
  removed original `v`.
- **Edges: +n.** The `n` ring/chamfer edges, one between each consecutive pair of
  ring verts `(r_i, r_(i+1))` closing the ring (§6.1). The `n` original incident
  edges are re-pointed, not added or removed.
- **Faces: +1.** The single cap n-gon (a triangle for `n = 3`, a quad for
  `n = 4`, …). The `n` original incident faces are re-stitched, not added or
  removed.

**Boundary vertex with `n` incident edges** (an open fan: the first and last
incident edges are boundary edges, with `n−1` incident faces between them):

- **Verts: +(n−1).** Same as the interior case: `+n` ring verts, `−1` for `v`.
- **Edges: +(n−1).** The ring is an **open** chain, so it has one fewer chamfer
  edge than the closed case — the edge that would close `r_(n-1)` back to `r_0`
  across the open side is absent (§6.2). Again the original incident edges are
  re-pointed, not counted here.
- **Faces: +0.** No cap face is created for an open fan (§6.2); the corner is cut
  back to the boundary rather than capped.

In both cases the operation is purely **local** to each beveled vertex's
neighbourhood: geometry outside the one-ring of `v` is untouched, so the deltas
above compose additively when several non-adjacent verts are beveled in one call.

---

## 3. The foundational case: single-segment vertex bevel

The rest of this guide documents `affect == VERTICES`, `segments == 1`,
`offset_type == OFFSET`, `profile_type == SUPERELLIPSE` with the default
profile, no miters, no clamp, no flag propagation — i.e. the bare "chamfer this
corner with one flat cap" behaviour. Everything else is §7.

### 3.1 What the operation produces

Beveling a vertex `v` of valence `n` removes `v` and replaces it with:

1. **A ring of `n` new verts**, one per edge incident to `v`. The ring vertex
   `r_i` for incident edge `e_i` sits on `e_i`, slid back from `v` toward the
   far endpoint by the offset distance (§4).
2. **Ring edges** connecting consecutive ring verts in the cyclic order the
   incident edges have around `v` (the disk order — the disk cycle defined in
   [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2 and traversed
   in §6.1).
3. **A cap face** whose boundary is the ring, closing off the corner where `v`
   used to be. For an interior (closed-fan) vertex the cap is a single n-gon
   (triangle for n = 3, quad for n = 4, …). For a boundary vertex the ring is
   open and there is no closed cap (§6.2).
4. **Re-stitched incident faces.** Each face that had `v` as a corner now has
   that corner **replaced by two ring verts** — the two ring verts of the two
   edges of that face that met at `v` — so the corner is "cut off" by the
   chamfer. The face gains one edge (the chamfer edge between those two ring
   verts) where it used to have the single point `v`.

### 3.2 The local frame: edges, faces, and their interleaving

Around an interior vertex `v` of valence `n`, the incident edges and faces
alternate in disk order:

```
   e0  f0  e1  f1  e2  f2  ...  e(n-1)  f(n-1)  back to e0

   edge e_i is flanked by face f_(i-1) and face f_i
   face f_i is flanked by edge e_i and edge e_(i+1)
```

Each **edge** `e_i` gets exactly one ring vertex `r_i` (§4). Each **face** `f_i`
is bounded by two consecutive edges `e_i` and `e_(i+1)`, so its corner at `v`
gets cut off by the chamfer edge `(r_i, r_(i+1))`. The **cap** face is bounded
by all `n` ring verts in order.

This interleaving is the whole skeleton of the foundational case: place one ring
vert per edge (§4), then walk the disk once to (a) build the ring edges and cap
(§5) and (b) re-stitch each incident face (§6).

---

## 4. Placing the ring verts (single segment, `OFFSET`)

For `offset_type == OFFSET` and a single segment, each ring vertex `r_i` is
placed on its edge `e_i`, slid back from the beveled vertex `v` toward `e_i`'s
**far** endpoint `A_i` by the offset distance:

```rust
// For each edge e_i incident to v, with far endpoint A_i:
//   direction from v toward the neighbour, unit length
//   ring vert sits `offset` along that direction from v.
fn ring_vert_position(v: Vec3, far: Vec3, offset: f32) -> Vec3 {
    let dir = (far - v).normalize();
    v + dir * offset
}
```

So `OFFSET` measures the offset as a **distance slid along each adjacent edge**.
Two adjacent edges that meet at `v` at a wide angle therefore produce a wide
chamfer face; two that meet at a narrow angle produce a narrow one. This is
exactly the dimension the other `offset_type` modes re-measure: `WIDTH` solves
for the slide distance that makes the **chamfer width** equal `offset`, `DEPTH`
the one that makes the perpendicular depth equal `offset`, `PERCENT` makes the
slide a fraction of `|A_i − v|`, and `ABSOLUTE` makes it a fixed slide
independent of angle. All four are derived from this same §4 slide in §4.3; the
plain slide above is the `OFFSET` case.

### 4.1 The offset must be clamped to the edge length

A ring vertex slid `offset` along `e_i` must not overshoot the far endpoint
`A_i`; if `offset >= |A_i − v|` the ring vertex would land beyond the neighbour,
inverting the edge. The foundational case assumes `offset` is small enough to
fit on every incident edge (the caller's responsibility, or the job of the
`clamp_overlap` parameter, §7). An implementation should still guard against
the degenerate overshoot, but the placement contract above is the spec when the
offset fits.

### 4.2 The cap-vertex (segment count and parity)

With `segments == 1` the ring verts **are** the entire new vertex set for the
corner: the chamfer is flat and there is no interior cap vertex. (When
`segments` is even, multi-segment vertex bevel introduces a central cap vertex
at the corner; when odd, the central segment straddles the corner without one.
That parity handling is part of the multi-segment §7 stub and does not arise at
`segments == 1`.)

### 4.3 Measuring the slide from a non-`OFFSET` target (`offset_type`)

§4 places each ring vertex by sliding **a distance `d_i`** along its edge `e_i`
toward the far endpoint. For `offset_type == OFFSET` that distance is just the
raw `offset` (`d_i = offset`). The other four `offset_type` modes change
**nothing** about the surgery — same ring, same cap, same re-stitch — they only
change *how `d_i` is computed* from the `offset` value and the local corner
geometry. Each mode interprets `offset` as a different physical quantity and
solves for the slide distance that realises it. This subsection gives the exact
per-edge slide for each mode, for the single-segment vertex-bevel regime
(`affect == VERTICES`, `segments == 1`).

Two quantities of the local corner geometry are needed. For a beveled vertex
`v` with incident edges `e_0 … e_(n-1)` and far endpoints `A_0 … A_(n-1)`:

- **The inward edge directions** `u_i = normalize(v − A_i)` — each a unit vector
  pointing from the neighbour back toward `v` along its edge.
- **The corner axis** `axis = Σ_i u_i` — the (un-normalised) sum of all the
  inward edge directions. It points roughly "out of the corner" along the
  average of the incident edges, and it is the reference direction the angle of
  each edge is measured against. (Its magnitude is irrelevant; only its
  direction is used, via an angle.) This is deliberately **not** the vertex
  normal — for a vertex bevel the averaged-edge axis is the geometrically
  meaningful corner direction, and a stored vertex normal can point somewhere
  the edges do not.

Let `φ_i` be the angle between the corner axis and edge `e_i`'s inward
direction:

```rust
// per incident edge e_i of the beveled vertex v
let u_i   = (v - far_i).normalize();        // inward along the edge
let axis  = incident_edges.map(|e| (v - far(e)).normalize()).sum(); // corner axis
let phi_i = angle_between(axis, u_i);        // 0..π, the edge's half-corner angle
```

`φ_i` is the per-edge analogue of the corner's *half-angle*, but only loosely:
it is the angle each edge makes with the **averaged-edge axis**, not with any
single neighbouring edge. On a *planar* symmetric corner — a 2-edge corner, or
a corner whose edges are all coplanar — every `φ_i` is equal and is exactly half
the pairwise opening angle between two adjacent edges, because the axis lies in
that plane and bisects the opening. That identity does **not** survive going to
3D. On a non-planar symmetric corner the axis-relative `φ_i` is genuinely
**larger** than half the pairwise opening, because the axis tilts out of every
edge pair's plane. The canonical case is the cube corner: all three edges make
`arccos(1/√3) ≈ 54.74°` with the axis `Σ uᵢ`, yet each pairwise edge opening is
`90°`, whose half is `45° ≠ 54.74°` (see §8's `offset_type` re-measurement pin,
which exploits exactly this discrepancy). So treat `φ_i` as the axis-relative
edge angle the slide formulas below are actually built on — exact as a true
half-opening only on the planar symmetric case, and merely a well-behaved
approximation of it otherwise. The two angle-based modes (`WIDTH`, `DEPTH`) use
`φ_i`; the two length-based modes (`PERCENT`, `ABSOLUTE`) do not.

**`WIDTH` — chamfer-width target.** `offset` is the straight-line **width** of
the chamfer measured across the corner. The chord between two ring verts that
each sit a distance `d` from `v` subtends `2·d·sin(half-angle)`, so to make that
chord equal `offset` the slide must be

```text
d_i = offset / |2 · sin(φ_i)|
```

A wide-open corner (`φ_i → π/2`, edges nearly straight through `v`) needs only
`d_i ≈ offset/2`; a sharp corner (`φ_i → 0`) needs a large slide to span the
same width, so `d_i` grows without bound as the corner closes. When the
denominator underflows (a degenerate near-straight or near-zero corner) the
slide is undefined; clamp to a tiny fraction of `offset` (a hundredth is the
established fallback) rather than dividing by ~0.

**`DEPTH` — perpendicular-depth target.** `offset` is the perpendicular distance
from the original corner `v` to the flat chamfer surface. The foot of the
perpendicular from `v` to the chord lies a distance `d·cos(half-angle)` away, so
to make that depth equal `offset`,

```text
d_i = offset / |cos(φ_i)|
```

Here it is the *near-straight* corner (`φ_i → π/2`) that blows up — sliding back
along an almost-straight edge barely changes the perpendicular depth — while a
sharp corner needs only `d_i ≈ offset`. The same near-zero-denominator clamp
applies.

**`PERCENT` — fraction of incident edge length.** `offset` is a percentage and
the slide is that fraction of **each incident edge's own length**, measured
per-edge:

```text
d_i = |A_i − v| · offset / 100
```

There is no angle term: a `25`-percent `PERCENT` bevel slides every ring vert a
quarter of the way along its edge regardless of corner shape, so unequal-length
incident edges get unequal slides. This is the one mode whose slide is naturally
**per-edge-length** rather than derived from a single corner target.

**`ABSOLUTE` — fixed slide distance.** `offset` is taken directly as the slide
distance along each incident edge, independent of both corner angle and edge
length:

```text
d_i = offset
```

For the bare foundational corner this is numerically identical to `OFFSET`
(`d_i = offset` either way). The two differ in how per-element **bevel-weight**
scaling composes (the per-vertex/per-edge weight layers, an §7 stub): `OFFSET`
and the angle modes scale the *target* before solving for the slide, whereas
`ABSOLUTE` and `PERCENT` apply the weight to the already-resolved per-edge
slide. At the foundational level (no weights) treat `ABSOLUTE` as "slide exactly
`offset`, ignoring angle"; it is the mode that guarantees a uniform slide
distance on every edge even at an irregular junction.

**Per-edge vs per-corner.** `WIDTH` and `DEPTH` derive a per-**edge** slide
`d_i` from a per-edge angle `φ_i`, but all those angles share the single corner
axis, so on a symmetric corner they collapse to one common slide. `PERCENT` is
intrinsically per-edge (it reads each edge's length). `ABSOLUTE` and `OFFSET`
are the same on every edge by construction. In every mode the result is still
"one slide distance per incident edge fed into §4", so the ring/cap/re-stitch
surgery downstream is mode-agnostic.

**Clamping interaction (§4.1).** Whatever `d_i` a mode produces is still subject
to the §4.1 edge-length guard: a ring vert must not overshoot its far endpoint
(`d_i < |A_i − v|`). The angle modes make overshoot *easier* to hit — a sharp
corner under `WIDTH`, or a near-straight corner under `DEPTH`, can demand a
`d_i` far larger than the edge it rides on — so the foundational contract is the
same as for `OFFSET`: the placement above is the spec when `d_i` fits, and an
implementation should guard the degenerate overshoot (the job `clamp_overlap`
generalises, §7). `PERCENT` with `offset ≤ 100` can never overshoot by
construction; `PERCENT` with `offset > 100` and any `ABSOLUTE`/angle slide can,
and is clamped like `OFFSET`.

---

## 5. Building the ring and the cap

Walk the incident edges of `v` once in disk order, placing each ring vert
(§4), then connect consecutive ring verts and close the ring with a cap face.

```rust
fn bevel_vertex_one_segment(mesh: &mut Mesh, v: VertRef, offset: f32) {
    // 1. Disk-ordered incident edges and the faces between them.
    let edges = disk_edges_in_order(mesh, v);          // e_0 .. e_(n-1)
    let n = edges.len();

    // 2. One ring vert per edge, slid `offset` toward the far endpoint (§4).
    let mut ring = Vec::with_capacity(n);
    for &e in &edges {
        let far = other_endpoint(mesh, e, v);
        let pos = ring_vert_position(pos_of(mesh, v), pos_of(mesh, far), offset);
        ring.push(new_vertex(mesh, pos)); // CREATE_VERT.md §3 — no example copy
    }

    // 3. Re-stitch every incident face: replace its `v` corner with the two
    //    ring verts of that face's two bounding edges. This *creates* each
    //    chamfer edge (r_i, r_(i+1)) as it cuts the corner (§6.1).
    for f_i in incident_faces_in_order(mesh, v) {
        restitch_face_corner(mesh, f_i, v, &edges, &ring); // §6.1
    }

    // 4. Close the corner with a cap face over the ring (interior v only, §6.2).
    //    The cap REUSES the chamfer edges built in step 3 — it does not mint
    //    fresh ones. For each consecutive ring pair, adopt the existing edge if
    //    present, else create it (only the open-fan gap edge is ever absent).
    if is_interior_fan(mesh, v) {
        let mut cap_edges = Vec::with_capacity(ring.len());
        for i in 0..ring.len() {
            let a = ring[i];
            let b = ring[(i + 1) % ring.len()];
            // edge_exists -> the chamfer edge step 3 already built; otherwise
            // mint it. Never allocate a second edge between a and b (§6.1).
            let e = edge_exists(mesh, a, b).unwrap_or_else(|| edge_create(mesh, a, b));
            cap_edges.push(e);
        }
        make_cap_face_over_edges(mesh, &ring, &cap_edges); // wound per §5.1
    }

    // 5. Remove the now-orphaned original vertex. After the re-stitch v has no
    //    incident loops or edges, so this is the free-of-loose-vertex primitive
    //    (see note below), NOT JEKV/JVKE.
    free_loose_vertex(mesh, v);
}
```

### 5.1 Ring order and cap winding

The ring verts are emitted in the **disk order** of the incident edges around
`v` (the disk cycle of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2, traversed in
§6.1). The cap face's boundary loop is that same ring, wound so the cap's
geometric normal agrees with the original corner's outward direction — i.e. the
cap faces the way the removed vertex's surrounding faces faced. Concretely, the
cap is wound the **opposite** way the incident faces traverse the ring verts, so
that the cap and the incident faces share each ring edge with consistent
(opposite-direction) loop traversal — the manifold condition that each shared
ring edge ends with a radial count of exactly 2
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2). Getting this
winding wrong flips the cap normal and breaks the manifold; it is the single
most error-prone step of the foundational case.

The other way to break the manifold here is to **mint the ring edges twice**.
Each chamfer edge `(r_i, r_(i+1))` is created once — during the re-stitch of the
incident face `f_i` (§6.1), which is what gives `f_i` its new chamfer side — and
the cap then **shares** that very edge rather than building its own. A literal
"construct the cap from a fresh ring of edges" step would allocate a second,
coincident edge between each consecutive ring-vert pair, splitting what should be
one radial cycle of length 2 (face `f_i` plus cap) into two boundary edges of
radial count 1 each — a non-manifold seam exactly where §6.1 promised a manifold
join. The surgery therefore builds the cap over the **existing** chamfer edges:
for each consecutive ring pair, look the edge up (`edge_exists`) and adopt it,
falling back to creating one only when it is genuinely absent. Because the
re-stitch in step 3 builds every interior chamfer edge before the cap is closed,
the lookup succeeds for every cap edge of an interior fan; the create-fallback
covers only the open-fan boundary case (§6.2), where the closing edge of the ring
has no incident face to have built it.

### 5.1.1 Removing the original vertex — a loose-vertex free

Once every incident face has been re-stitched onto ring verts (§6.1) and the cap
(if any) is built, the original vertex `v` is **loose**: no loop references it and
no edge remains incident to it (each original incident edge was re-pointed to its
ring vert in §6). Removing it is therefore *not* an Euler join — it is neither
JEKV (which requires `v` to have degree exactly two) nor JVKE / edge collapse
(which removes a vertex *together with* one of its still-incident edges). What is
needed is a bare **free-of-loose-vertex** primitive: drop a vertex that already
has an empty disk cycle, with no edge or face surgery to perform.

The radial-edge guide's Euler-operator set
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8) does **not**
currently document such a primitive explicitly — its operators all either require
incident structure (JEKV, JVKE) or create it (SEMV, SFME). The "Dissolve a
vertex" composition there (§9) does assume an isolated vertex can simply be
deleted ("*Isolated / wire-only — delete the vertex*"), and the validation
section (§11) treats whether loose verts are permitted as an explicit degeneracy
policy, so the *capability* is implied; but the standalone free-of-loose-vertex
kernel call is an undocumented primitive that bevel (and vertex dissolve) both
rely on. An implementor should treat "free a vertex whose disk is empty" as the
primitive invoked at this step.

### 5.2 Customdata on the new geometry

The new ring verts take **default-initialised** per-vertex customdata in the
plain foundational case (no interpolation from `v` is specified for the bare
chamfer; the placement is geometric only). The cap face and re-stitched faces
inherit per-loop customdata from the original corner's loops at `v` by the
standard corner-inheritance convention used when a corner is split (the
loop-customdata interpolation hooks the splitting Euler operators expose,
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10). Faithful
per-loop / per-vertex customdata interpolation across a real bevel (UVs flowing
smoothly across the chamfer, the `mark_seam` / `mark_sharp` propagation) is part
of the §7 stub surface; the foundational topology case pins the **shape and
incidence**, with customdata identity as the natural follow-up axis once the
canonical comparison captures it (§8).

---

## 6. Re-stitching the incident faces

This is where the corner is actually cut off. Each face `f` that had `v` as a
corner is rewritten so that the single corner vertex `v` is replaced by the
**two ring verts** of `f`'s two edges that met at `v`.

### 6.1 The interior (closed-fan) case

For an interior vertex, every incident face `f_i` is bounded by two consecutive
incident edges `e_i` and `e_(i+1)` (§3.2). In `f_i`'s boundary loop the corner
sequence `… , prev, v, next, …` runs through `v` between the two neighbours on
those two edges. The re-stitch replaces the single `v` with the pair
`r_i, r_(i+1)` (the ring verts of `e_i` and `e_(i+1)`), in the order that keeps
`f_i`'s winding:

```
   face f_i before:   ... prev --- v --- next ...
                                  /   \
                            (on e_i) (on e_(i+1))

   face f_i after:    ... prev --- r_i --- r_(i+1) --- next ...
                                     \________________/
                                      the chamfer edge (r_i, r_(i+1)),
                                      shared with the cap face
```

So each interior incident face gains exactly **one corner** (one extra vertex in
its boundary) and **one edge** (the chamfer edge `(r_i, r_(i+1))`), and that
chamfer edge is the edge it shares with the cap face. After the walk, every
chamfer edge is on exactly two faces — its incident face and the cap — so the
result is manifold (§5.1).

### 6.2 The boundary (open-fan) case

When `v` lies on a mesh boundary, its incident edges form an **open** fan: the
first and last incident edges are boundary edges, and there is no face between
them. The ring is then an open chain (`r_0 … r_(n-1)` with no edge closing
`r_(n-1)` back to `r_0`), and **no cap face is created** — the corner is cut
back to a straight (or, for multi-segment, curved) boundary edge rather than
capped. The two boundary incident edges each get a ring vert as usual, but the
two ends of the chamfer terminate on the boundary instead of meeting in a cap.
Each interior incident face is re-stitched exactly as in §6.1.

The boundary case is the reason the §5 pseudocode gates the cap construction on
`is_interior_fan(v)`: the ring-building and per-face re-stitch are identical, but
the closing cap (and the chamfer-edge that closes the ring across the open side)
exists only for an interior corner.

### 6.3 Identity and the killed vertex

After all incident faces are re-stitched onto ring verts and the cap (if any) is
built, the original vertex `v` has no remaining loops or incident edges and is
removed by the free-of-loose-vertex primitive (§5.1.1 — not an Euler join; the
radial-edge guide does not yet document this primitive explicitly). The new ring
verts, ring/chamfer edges, and cap face are
the operator's new geometry, surfaced in `verts.out` / `edges.out` /
`faces.out`. None of the original geometry outside `v`'s one-ring is touched, so
the operation is local and composes when several non-adjacent verts are beveled
in one call (overlapping one-rings are the domain of `clamp_overlap`, §7).

---

## 7. Documented-as-future (stubs)

The following are real parts of bevel **not** specified by this guide. Each is a
matrix row at ⏸ until its algorithm is documented. They are listed here so an
implementor reading the foundational case knows the boundary of what is pinned.

- **Edge bevel (`affect == EDGES`).** Replace each selected manifold edge with a
  strip of faces along it, and stitch the strips of edges sharing a vertex into a
  junction patch at that vertex. The single largest remaining piece; the
  vertex-junction patch is where the multi-edge geometry solver lives.
- **Multiple segments (`segments ≥ 2`).** Replace the flat single chamfer with a
  rounded run of faces following the profile, including the even/odd central-cap
  parity (§4.2) and, for edge bevel at a junction, the vertex-mesh patch fill
  (`vmesh_method`).
- **Offset interpretation (`offset_type` ≠ `OFFSET`).** `WIDTH`, `DEPTH`,
  `PERCENT`, `ABSOLUTE` — each re-measures the slide distance per §4 from a
  different target quantity. **Documented for the single-segment vertex-bevel
  regime in §4.3**; the edge-bevel and multi-segment interactions (where the
  per-side `offset_l`/`offset_r` split and the profile spacing also consume the
  re-measured slide) remain part of the edge / multi-segment stubs above.
- **Profile (`profile`, `profile_type`, `custom_profile`).** The cross-section
  shape of a multi-segment bevel: the superellipse family controlled by
  `profile`, or a user-supplied `custom_profile` curve.
- **Miters (`miter_outer`, `miter_inner`, `spread`).** The corner treatment
  where beveled edges meet at reflex / non-reflex angles: `SHARP` / `PATCH` /
  `ARC`, spread by `spread`.
- **`clamp_overlap`.** Reduce the effective offset so adjacent bevels (or the two
  ends of one bevel) never collide.
- **`loop_slide`.** Prefer sliding new verts along existing edge directions over
  enforcing even offsets at irregular junctions.
- **`material`.** Material index for new bevel faces (`-1` = inherit from an
  adjacent original face).
- **`mark_seam` / `mark_sharp`.** Propagate the seam / sharp edge flags across
  the new bevel geometry.
- **`harden_normals` / `face_strength_mode`.** Shading-only: adjust split-normals
  and tag a per-face strength value for the weighted-normal modifier.
- **Per-element bevel weights.** The per-vertex and per-edge weight customdata
  layers that scale `offset` locally.

---

## 8. Equivalence and testing

Two bevel implementations are compatible for the foundational case if, for every
input mesh and `offset`, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **`verts.out` / `edges.out` / `faces.out` enumeration order** — sets; the
  canonical comparison ignores them and compares the resulting mesh.
- **New-vertex positions within tolerance.** The ring verts are placed by the
  §4 slide; two implementations agree if each ring vert lands in the same
  quantised position bucket ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)),
  so a wrong slide distance or direction is observable as a position divergence.
- **Sub-element customdata identity.** Per-loop / per-vertex customdata on the
  new geometry follows the §5.2 inheritance. The topology-only canonical form
  pins shape and incidence; the customdata-value axis is the natural follow-up
  once the canonical comparison captures it (cf. the canonical-form note in
  [`JOIN_TRIANGLES.md`](JOIN_TRIANGLES.md) §8 and
  [`CREATE_VERT.md`](CREATE_VERT.md) §5.1).

Strong A/B cases for the foundational case (building on
`bmesh-compat-tests/src/fixtures.rs`):

- **Interior valence-3 vertex → triangular cap.** A vertex shared by three faces
  (e.g. a cube corner), beveled with a small offset: the corner is replaced by
  three ring verts, a triangular cap, and three re-stitched faces. The minimal
  meaningful interior pin.
- **Interior valence-4 vertex → quad cap.** The same with four incident faces
  (e.g. an interior vertex of a grid raised into a pyramid so the fan is not
  flat), checking the cap n-gon scales with valence.
- **Boundary vertex → open chamfer, no cap.** A vertex on the mesh boundary
  (e.g. a corner of a flat grid), checking the open-fan §6.2 path: ring verts on
  the boundary edges, re-stitched interior faces, **no** cap face.
- **`offset` magnitude.** The same fixture beveled at two offsets, checking the
  ring verts slide proportionally (a position pin, not a topology pin — the
  topology is identical, the positions scale).
- **`offset_type` re-measurement (§4.3).** The same corner beveled at the same
  `offset` value under each of the five `offset_type` modes. The topology is
  identical across all five (same ring, same cap), so this is purely a
  **position** pin: each mode places the ring verts at a different slide distance
  per §4.3, and at a non-right-angled corner those distances genuinely differ
  (`WIDTH`/`DEPTH` scale by the corner half-angle `φ_i`, `PERCENT`/`ABSOLUTE` by
  edge length / unit slide), so a mode that silently fell back to `OFFSET` lands
  the ring verts in a different position bucket. The cube corner (a symmetric
  valence-3 fan) is a good driver: there each edge's axis-relative `φ_i` is
  `arccos(1/√3) ≈ 54.74°` — the angle between an edge and the 3-way corner axis
  `Σ uᵢ` of §4.3, **not** the `45°` half of the pairwise `90°` edge opening — so
  `WIDTH` slides by `offset / (2·sin φ_i) ≈ 0.612·offset` and `DEPTH` by
  `offset / cos φ_i ≈ 1.73·offset`, each a recognisable factor away from
  `OFFSET`'s `offset`. `PERCENT` differs by the percent-of-edge-length
  conversion (`d_i = |Aᵢ − v|·offset/100`): at the unit-edge cube corner the
  edge length is `1.0` and contributes no scaling, so the divergence from
  `OFFSET` is dominated by the `/100` factor (`OFFSET` `d = 0.3` vs `PERCENT`
  `d = 0.003` for `offset = 0.3`). The four non-`OFFSET` modes thus each produce
  a distinct, checkable ring-vert position. (As §4.3 hedges, `φ_i` is only an
  approximation of the true edge half-opening, exact only on a symmetric planar
  2-edge corner, so these factors are illustrative; the harness pins the numeric
  divergence against the oracle, not against any hand-computed factor.)

Because the new positions are geometry-dependent, the A/B harness runs the BMesh
bevel as the oracle and pins the resulting mesh, rather than asserting
hand-computed coordinates; the count deltas (§2.3) serve as a sanity backstop.

> **Foundational A/B tests landed (✅).** The foundational single-segment
> vertex bevel (`offset_type == OFFSET`) is implemented in `LoopMesh::bevel` and
> A/B-pinned against `bms_bevel`: the interior closed-fan corner (§6.1, cube
> corner → triangular cap), the boundary open-fan corner (§6.2, flat grid corner
> → open chamfer, no cap), and two non-adjacent interior corners in one call are
> real, un-stubbed A/B tests comparing canonical topology + position.
>
> **`offset_type` ≠ `OFFSET` self-test scaffolds landed (🔬).** The four
> non-`OFFSET` measurement modes of §4.3 have runnable self-test scaffolds that
> drive `bms_bevel` on both the oracle and the (stand-in) candidate side at the
> same cube corner, comparing canonical forms. Each mode's candidate side is
> marked with a `STUB` block to be swapped for a `LoopMesh::bevel` call carrying
> the chosen `offset_type` when the loopmesh side lands. A companion
> *contrast* assertion pins that `WIDTH`, `DEPTH`, and `PERCENT` produce a
> ring-vert geometry that genuinely **differs** from `OFFSET` at the same
> `offset` (so a future regression that ignores `offset_type` is caught), while
> `ABSOLUTE` is pinned to **coincide** with `OFFSET` at the foundational
> (no-weights) level per §4.3.

---

## 9. The FFI shape a future scaffold needs

A self-test scaffold for the foundational case would drive the bevel BMOP
through its full slot list (§1). The BMOP has no convenience C wrapper in the
vendored cut, so the shim would build the operator from its slot form: an
element buffer for `geom`, the float / int / bool scalar slots for every
parameter, and the three output element buffers. The conceptual signature a
future binding would expose (parameter set drawn from §1.2, defaults chosen so
the foundational case is reachable by passing only `geom`, `offset`, and
`affect = VERTICES`, `segments = 1`, `offset_type = OFFSET`):

```text
bms_bevel(
    bm,
    geom_elems, geom_len,   // the verts/edges to bevel (%eb-style buffer)
    offset,                 // float
    offset_type,            // int enum (0 = OFFSET for the foundational case)
    segments,               // int (1 = foundational)
    profile,                // float
    profile_type,           // int enum
    affect,                 // int enum (0 = VERTICES for the foundational case)
    clamp_overlap,          // bool
    material,               // int (-1 = inherit)
    loop_slide,             // bool
    mark_seam, mark_sharp,  // bool
    harden_normals,         // bool
    face_strength_mode,     // int enum
    miter_outer, miter_inner, // int enum
    spread,                 // float
    vmesh_method            // int enum
)
```

with the new geometry harvested from the operator's `verts.out` / `edges.out` /
`faces.out` slots (or, equivalently, by the tag the operator leaves on new
elements). Until that binding lands, the foundational row stays 📝.

---

## 10. Relationship to neighbouring operators

- **`inset_region` / `inset_individual`**
  ([`INSET.md`](INSET.md)) is the closest cousin: both cut a region's corner
  back and stitch a ribbon of new faces into the gap. Inset slides a face's
  boundary inward *in the face's own plane*; vertex bevel slides a corner back
  *along its incident edges* and caps it. Both are local one-ring rewrites that
  add a ring of verts and a strip/cap of faces.
- **`poke`** ([`POKE.md`](POKE.md)) also adds a hub of new geometry at a face,
  but pokes a face's centre upward into a fan; bevel cuts a vertex's corner back
  into a cap. They are duals in a loose sense (face-centre fan vs. vertex-corner
  cap) but share no surgery.
- **The constructive primitives** ([`CREATE_VERT.md`](CREATE_VERT.md),
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8) are what the
  foundational case stands on: bevel adds no new Euler operator, it places new
  verts and builds new faces with the same kernel primitives the constructive
  operators use, driven by the §4 placement.

**Inverse.** Bevel has **no exact topological inverse**. The operation discards
the original vertex `v` entirely — its position is not stored on any surviving
element — so there is no operation that, given only the beveled result, recovers
where `v` sat. Collapsing the cap and ring back to a single vertex (e.g. by
collapsing each ring edge) restores the *topology* of the corner but not its
geometry: the recovered vertex lands at some average of the ring, not at the
removed `v`. Bevel is in this sense a one-way, lossy operator, unlike the Euler
split/join pairs it is built from (§8).
