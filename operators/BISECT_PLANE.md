# Bisect plane

This document describes the **bisect-plane** operation: BMesh's "slice the mesh
with an infinite plane, optionally throw away one side, and report the cut
seam" tool. Bisect-plane classifies every input vert as lying on the negative
side, the positive side, or *on* the plane (within a distance tolerance), cuts
every edge that crosses the plane (inserting a new vert at the crossing point),
splits every face the cut passes through along the freshly inserted seam, and —
if asked — clears the geometry on one or both sides. It then reports two things
the caller consumes: the surviving geometry, and the **cut seam** — the chain
of verts and edges that now lie exactly on the plane.

Bisect-plane is the cutting half of [`SYMMETRIZE.md`](SYMMETRIZE.md): symmetrize
runs bisect-plane to keep one half and discover the seam, then duplicates,
reflects, and welds the survivor onto its mirror image at that seam
([`SYMMETRIZE.md`](SYMMETRIZE.md) §3). Where symmetrize summarised the cut in a
single paragraph, *this* chapter is the full account of what the cut does, so a
loopmesh `symmetrize` (and any future plane-cut tool) can compose against a real
operator rather than a sketch.

Unlike a pure Euler operator, bisect-plane is a **composition over the kernel
edge/face splits**: it introduces no new topological surgery primitive of its
own. Its contribution is the *geometry* — the per-vert side test, the
edge-crossing intersection, the choice of which faces to split and along which
new verts, the optional half-clear, the optional snap-to-plane, and the seam
bookkeeping. The split primitive it leans on is the same edge-make-vert /
face-split pair that [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) and
[`CONNECT_VERTS.md`](CONNECT_VERTS.md) use; the seam-relink details live there
and are not restated.

In the operator taxonomy bisect-plane is a **cut-and-optionally-clear**
operator: like dissolve it can remove geometry, but it *adds* the cut verts and
seam edges first, then removes a side. With both clear flags off it is purely
additive (the plane is inscribed onto the surface as a new edge loop, nothing
removed); with one clear flag on it is the half-keeping cut symmetrize needs;
with both on it deletes everything the plane touches on either side, leaving
only what lay exactly on the plane.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `geom` | mixed element set (verts ∪ edges ∪ faces) | (required) | The geometry to cut. In normal use this is the *whole* mesh. The operator tags the verts, edges, and faces reachable from this set and only cuts **tagged** edges / splits **tagged** faces — geometry outside `geom` is left untouched even if the plane passes through it. A caller that wants the whole mesh cut must name the whole mesh (in practice all faces, all edges, and all verts; see §8). |
| `plane_co` | point (`[f32; 3]`) | (required) | A point the plane passes through. Together with `plane_no` this fixes the plane: a point `p` is on the positive side when `dot(p − plane_co, plane_no) > 0`. The plane is **not** restricted to the origin or to a coordinate axis (this is the chief generalisation over symmetrize's fixed origin-coordinate plane). |
| `plane_no` | direction (`[f32; 3]`) | (required) | The plane normal. Need not be unit length — every geometric step is scale-invariant in the normal's magnitude: the side test is by the **sign** of the signed distance (§3), the crossing point divides it out (§4), and the snap (§3.1) divides by `dot(plane_no, plane_no)` so it lands a vert exactly on the plane for *any* magnitude. The **only** consequence of a non-unit normal is that `dist` (§3) is compared against the distance computed with the normal as given, so a caller that wants `dist` to read in world units should pass a unit normal; the operator never normalises on the caller's behalf. The positive side is the half the normal points into; `clear_outer` (§4) clears that side, `clear_inner` clears the other. |
| `dist` | float | (required) | The **on-plane tolerance**: a vert whose signed plane-distance has magnitude `≤ dist` is classified as lying *on* the plane rather than to either side (§3). It governs (a) which pre-existing verts are treated as seam verts, (b) whether an edge is considered to cross (an edge with one on-plane endpoint does not get a new cut vert — the endpoint already *is* the crossing), and, with `use_snap_center`, (c) which near-plane verts are snapped exactly onto the plane. `dist = 0` treats only verts *exactly* on the plane as on-plane. |
| `use_snap_center` | bool | `false` | When set, every vert classified on-plane (within `dist`) is moved so it sits **exactly** on the plane (its signed distance set to 0 by projecting it onto the plane along the normal). This straightens a near-plane vert onto the cut and is what lets a later weld be exact (it is the flag symmetrize asserts, [`SYMMETRIZE.md`](SYMMETRIZE.md) §3). Off ⇒ near-plane verts keep their original positions and are merely *classified* on-plane. Has no effect on topology, only on the on-plane verts' positions. |
| `clear_inner` | bool | `false` | When set, the geometry strictly on the **negative** side of the plane (signed distance `< −dist`) is removed after the cut. |
| `clear_outer` | bool | `false` | When set, the geometry strictly on the **positive** side of the plane (signed distance `> +dist`) is removed after the cut. Symmetrize sets exactly one of `clear_inner` / `clear_outer` to keep one half ([`SYMMETRIZE.md`](SYMMETRIZE.md) §3). |

The operator emits two output slots:

- `geom.out` — the geometry that *survived and/or was created by* the cut: the
  verts/edges/faces left after the optional clear, including the new cut verts
  and the new seam and split edges. With no clear flag this is the whole input
  plus the inscribed cut; with a clear flag it is the kept side plus the seam.
- `geom_cut.out` (the **cut seam**) — the verts and edges that lie *on* the
  plane after the cut: the new verts created where edges crossed, the
  pre-existing verts classified on-plane (snapped, if `use_snap_center`), and
  the edges running between consecutive on-plane verts. This is the boundary a
  consumer like symmetrize welds against ([`SYMMETRIZE.md`](SYMMETRIZE.md) §5).
  It is a **subset** of `geom.out` (every seam element survives any clear,
  since on-plane elements are removed by neither clear flag).

There is no separate "fill the cross-section" parameter at this operator's
level: bisect-plane reports the seam but does not cap it. (Editor-level
bisect tools layer a fill on top by feeding `geom_cut.out` to a fill operator;
that composition is out of scope here.)

---

## 2. The structural picture

Take a strip of quads crossing a vertical plane, cut with `clear_outer` set so
the positive (right) side is discarded. The middle column straddles the plane;
the cut inserts a seam vert into each straddling edge and splits each straddling
face:

```
   before (geom: a 4-quad strip; plane through x = 0, normal +x; clear_outer):

        x=-2      x=-1      x=0       x=1       x=2
         |         |         |         |         |
         5 ------- 6 ------- 7 ------- 8 ------- 9      y = 1
         |         |         |         |         |
         0 ------- 1 ------- 2 ------- 3 ------- 4      y = 0
                             ^
                       plane x = 0 (here verts 2, 7 lie ON it)

   after bisect (positive side cleared; verts 2,7 are the seam, no new verts
   needed because the middle column was already on the plane):

        x=-2      x=-1      x=0
         |         |         |
         5 ------- 6 ------- 7          seam = {2, 7} and the edge {2, 7}.
         |         |         |          geom.out = the kept x ≤ 0 half plus
         0 ------- 1 ------- 2          the seam; geom_cut.out = {2,7,(2,7)}.
                             ^
                       seam column
```

When the plane falls *between* columns instead of on one, the cut creates fresh
verts:

```
   before (plane through x = 0.5; the middle quad straddles it):

        x=0       x=1
         |         |
         3 ------- 2          the edges {0,1} and {3,2} each cross x = 0.5;
         |         |          the face {0,1,2,3} straddles the plane.
         0 ------- 1
                 ^
           plane x = 0.5

   after bisect (clear_outer; two new cut verts s0, s1 at x = 0.5):

        x=0      x=0.5
         |         |
         3 ------- s1         edge {0,1} split at s0; edge {3,2} split at s1;
         |         |          face {0,1,2,3} split along the new edge {s0, s1};
         0 ------- s0         the x > 0.5 sub-face cleared. seam = {s0, s1}.
                 ^
           seam {s0, s1}
```

The number of seam verts a straddling face contributes is the number of its
edges that cross the plane — for a convex face cut by a plane that is exactly
two, so a straddling quad or triangle is split into one kept sub-face plus the
seam edge. A face the plane grazes at a single vert (one corner on-plane, the
rest to one side) is **not** split — it already touches the seam at that one
vert and stays whole.

---

## 3. Per-vertex side classification and the `dist` tolerance

The cut begins by classifying every tagged vert by its **signed plane
distance**:

```rust
// Conceptual. The sign of `signed_dist` places the vert; `dist` defines a
// band of width 2*dist about the plane within which a vert is "on" it.
enum Side { Negative, OnPlane, Positive }

fn classify(p: Vec3, plane_co: Vec3, plane_no: Vec3, dist: f32) -> Side {
    let signed_dist = (p - plane_co).dot(plane_no);
    if signed_dist > dist {
        Side::Positive
    } else if signed_dist < -dist {
        Side::Negative
    } else {
        Side::OnPlane // |signed_dist| <= dist
    }
}
```

The rules baked into this classification:

- **The on-plane band is non-strict (`≤ dist` either way).** A vert at exactly
  `±dist` is on-plane, not on the side. With `dist = 0` the band collapses to
  the plane itself, so only verts at signed distance *exactly* 0 are on-plane.
- **`dist` is in the units the normal implies.** Because the side test uses the
  raw `dot(p − plane_co, plane_no)`, a non-unit `plane_no` scales the distance.
  A caller wanting `dist` to read in world-space length units passes a unit
  normal; the operator does not normalise on the caller's behalf.
- **On-plane classification, not snapping, decides the seam.** A pre-existing
  vert classified on-plane joins the seam regardless of `use_snap_center`. The
  snap (when set) only moves it onto the plane *exactly*; an unsnapped on-plane
  vert is still a seam vert, just left at its near-plane position.

### 3.1 Snapping near-plane verts (`use_snap_center`)

With `use_snap_center` set, each on-plane vert is projected onto the plane along
the normal so its signed distance becomes 0. The projection is **scale-invariant
in `plane_no`**: it lands the vert exactly on the plane regardless of the
normal's magnitude (it does not assume — and does not require — a unit normal),
consistent with the side test (§3) and the crossing point (§4), which are also
scale-invariant. This matches the rest of the chapter: `plane_no` "need not be
unit length" (§1), and the §6 call site feeds it the raw normal:

```rust
// Conceptual. Only verts classified OnPlane are moved; sides are untouched.
// Scale-invariant in `plane_no`: the snap must land the vert exactly on the
// plane whether or not the normal is unit length, matching the side test and
// crossing-point math (which are themselves scale-invariant, §3 / §4).
fn snap_onto_plane(p: Vec3, plane_co: Vec3, plane_no: Vec3) -> Vec3 {
    let signed_dist = (p - plane_co).dot(plane_no);
    // `signed_dist` is already scaled by |plane_no| (it is the raw dot, §3), so
    // dividing by dot(plane_no, plane_no) = |plane_no|² removes exactly the
    // normal component. With a unit normal this reduces to `p - plane_no *
    // signed_dist`, but the divisor keeps it correct for *any* magnitude — a
    // bare `p - plane_no * signed_dist` would over-correct by |plane_no|² and
    // miss the plane for a non-unit normal.
    p - plane_no * (signed_dist / plane_no.dot(plane_no))
}
```

This is the step that makes a later weld exact: after the snap, a near-plane
survivor and its reflected clone are *coincident* on the plane, so the weld
collapses them with no position change ([`SYMMETRIZE.md`](SYMMETRIZE.md) §3, §5).
Without the snap the survivor stays at its near-plane position and a reflected
clone would land a small distance away — fine for a bare cut, wrong for a weld.
The snap is purely positional; it never changes which verts are on-plane (that
was already decided by §3's classification) and never changes topology.

---

## 4. Cutting straddling edges and faces

An edge **straddles** the plane when its two endpoints are classified on
*opposite* sides (one Negative, one Positive). Every straddling tagged edge is
cut: a new vert is inserted at the point where the edge crosses the plane, found
by linear interpolation along the edge:

```rust
// Conceptual. The crossing parameter `t` is where the signed distance is 0
// along the segment a -> b; both endpoints are on opposite sides, so `t`
// lies strictly in (0, 1) and the denominator is non-zero.
fn crossing_point(a: Vec3, b: Vec3, plane_co: Vec3, plane_no: Vec3) -> Vec3 {
    let da = (a - plane_co).dot(plane_no);
    let db = (b - plane_co).dot(plane_no);
    let t = da / (da - db); // signed dist 0 at a + t*(b - a)
    a + (b - a) * t
}
```

The new vert is inserted into the edge by an edge-split (edge-make-vert), so the
edge becomes two edges meeting at the cut vert; the cut vert is classified
on-plane and joins the seam. Per-vert and per-edge attributes are interpolated
at the crossing parameter `t` exactly as a midpoint edge-split interpolates
([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §7 covers the linear-interpolation
contract; bisect uses `t` rather than `0.5`).

An edge with **one on-plane endpoint** is *not* cut: it already meets the seam
at that endpoint. An edge with **both** endpoints on-plane lies *in* the plane
and is itself a seam edge. An edge with both endpoints on the *same* side does
not cross and is left whole.

A **face** is split when the plane passes through its interior — that is, when
its corner verts are classified onto *both* sides (it has at least one Negative
and one Positive corner). After the straddling edges around it have been cut,
the face has exactly two seam verts on its boundary (the two crossing points,
or a crossing point and a pre-existing on-plane corner). The face is split along
a new seam edge joining those two seam verts, via the same face-split primitive
[`CONNECT_VERTS.md`](CONNECT_VERTS.md) §3 documents: the face becomes two
sub-faces, one wholly on each side, sharing the new seam edge. Each sub-face
inherits the parent face's per-face attributes; the loops along the seam edge
get interpolated per-loop attributes.

A face with corners only on one side and the plane (no corner on the far side)
is *not* split — the plane touches it only along an existing edge or at a single
vert, which is already part of the seam. The post-cut invariant: **every tagged
face lies wholly on one side of the plane (with at most its boundary touching
the seam); no face crosses the plane.**

### 4.1 The half-clear (`clear_inner` / `clear_outer`)

After the cut, every tagged face lies wholly on one side. The clear flags remove
the faces (and the verts/edges that become loose as a result) on the selected
side:

- `clear_outer` removes everything strictly on the **positive** side (signed
  distance `> dist`) — the half the normal points into.
- `clear_inner` removes everything strictly on the **negative** side (signed
  distance `< −dist`).
- Both set removes both sides, leaving only the on-plane seam.
- Neither set keeps the whole cut mesh (the plane is inscribed as a new edge
  loop; nothing is removed).

The clear is a geometry removal in the spirit of [`DELETE.md`](DELETE.md): the
faces on the cleared side are killed, then the edges and verts that no surviving
face references are swept. **On-plane (seam) elements are never cleared** — they
sit at signed distance 0, which is neither `> dist` nor `< −dist` for any
`dist ≥ 0` — so the seam always survives both clears. This is why
`geom_cut.out` is a subset of `geom.out` (§1): the seam is in the survivor set
no matter which side is cleared.

A vert that was on the cleared side and is *not* on the seam is removed entirely.
A vert on the seam survives. A pre-existing edge wholly on the cleared side is
removed; a seam edge (both endpoints on-plane) survives; a split edge with one
endpoint on the seam and one on the cleared side is removed along with its
cleared endpoint.

---

## 5. The cut seam (`geom_cut.out`)

The seam is the set of verts and edges lying on the plane after the cut. It is
assembled from two sources:

- **New cut verts** — the verts inserted into straddling edges (§4), each at
  signed distance 0 by construction.
- **Pre-existing on-plane verts** — verts the §3 classification placed on-plane
  (snapped onto the plane exactly, if `use_snap_center`).

and the **seam edges** are the edges both of whose endpoints are seam verts:
the new seam edges created by splitting straddling faces (§4), plus any
pre-existing edge that lay in the plane (both endpoints on-plane).

```rust
// Conceptual. The seam is just the on-plane elements; it is read off the
// post-cut classification, not recomputed by a separate distance test.
fn collect_seam(verts: &[VertRef], edges: &[EdgeRef]) -> (Vec<VertRef>, Vec<EdgeRef>) {
    let seam_verts: Vec<VertRef> =
        verts.iter().copied().filter(|&v| is_on_plane(v)).collect();
    let seam_edges: Vec<EdgeRef> = edges
        .iter()
        .copied()
        .filter(|&e| is_on_plane(endpoint_a(e)) && is_on_plane(endpoint_b(e)))
        .collect();
    (seam_verts, seam_edges)
}
```

For a single straddling convex face the seam contribution is one edge between
its two crossing verts; chained across a strip of straddling faces the per-face
seam edges join end-to-end into a continuous cut path along the plane. A
consumer welds against the seam **verts** (symmetrize welds each seam vert's
reflected clone onto it, [`SYMMETRIZE.md`](SYMMETRIZE.md) §5); the seam **edges**
let a fill operator cap the cross-section if desired.

The seam is reported as the operator's discovered on-plane set rather than left
for the caller to re-derive: a caller must **not** re-run a distance test
against `dist` to rediscover the seam, because the snap may have moved verts and
the new cut verts have no pre-cut identity. Capture `geom_cut.out` directly.

---

## 6. Algorithm, end to end

```rust
fn bisect_plane(mesh: &mut Mesh, params: BisectParams) -> BisectResult {
    let n = params.plane_no; // used as-is — every step below is scale-invariant
                             // in `n` (side test §3, crossing §4, snap §3.1), so
                             // a non-unit normal is fine. The only thing a unit
                             // normal buys is `dist` reading in world units (§3).

    // 1. Classify every tagged vert by signed plane distance (§3).
    for v in tagged_verts(mesh, &params.geom) {
        v.side = classify(position_of(v), params.plane_co, n, params.dist);
    }

    // 2. Optionally snap on-plane verts exactly onto the plane (§3.1).
    if params.use_snap_center {
        for v in tagged_verts(mesh, &params.geom).filter(|v| v.side == OnPlane) {
            set_position(v, snap_onto_plane(position_of(v), params.plane_co, n));
        }
    }

    // 3. Cut every straddling tagged edge: insert a crossing vert (§4). The
    //    new vert is classified OnPlane and joins the seam.
    for e in tagged_edges(mesh, &params.geom).filter(|e| straddles(e)) {
        let cut = crossing_point(pos_a(e), pos_b(e), params.plane_co, n);
        let v_new = edge_split(mesh, e, cut); // edge-make-vert at the crossing
        v_new.side = OnPlane;
    }

    // 4. Split every straddling tagged face along the new seam edge (§4),
    //    so no face crosses the plane afterward.
    for f in tagged_faces(mesh, &params.geom).filter(|f| straddles(f)) {
        let (s0, s1) = the_two_seam_verts_on(f);
        face_split(mesh, f, s0, s1); // connect-verts across the face interior
    }

    // 5. Clear the selected side(s) (§4.1); on-plane (seam) elements survive.
    if params.clear_outer { clear_side(mesh, Positive); }
    if params.clear_inner { clear_side(mesh, Negative); }

    // 6. Collect outputs: the survivors as geom.out, the on-plane set as
    //    geom_cut.out (§5).
    let geom_out = surviving_geometry(mesh);
    let (seam_verts, seam_edges) = collect_seam(&geom_out.verts, &geom_out.edges);
    BisectResult { geom_out, seam_verts, seam_edges }
}
```

The primitive inventory is borrowed:

- **Edge-split (edge-make-vert)** — inserting the crossing vert (§4); the same
  primitive [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3 uses, at parameter
  `t` instead of `0.5`.
- **Face-split (connect-verts)** — splitting straddling faces along the seam
  edge (§4); [`CONNECT_VERTS.md`](CONNECT_VERTS.md) §3.
- **A delete-faces-style clear** — the half-removal (§4.1);
  [`DELETE.md`](DELETE.md).

Bisect-plane introduces **no Euler operator of its own**. Its contribution is
the plane geometry: the side classification, the crossing-point interpolation,
the choice of which faces to split, the snap, the half-clear, and the seam
report. A loopmesh implementation composes the existing edge-split, face-split,
and a delete pass, driven by the per-vert side test.

---

## 7. Edge cases

- **Mesh entirely on one side.** No edge straddles, no face is split, no seam
  vert is created (unless some vert happens to be on-plane). `clear_outer` on a
  wholly-negative mesh clears nothing; `clear_inner` on it clears everything.
  The seam is empty when no vert lies on the plane.
- **Plane grazing a vert only.** A face with one corner on-plane and the rest on
  one side is not split (its only seam contact is that single corner). The
  on-plane corner is a seam vert; no new vert is created.
- **Edge lying in the plane.** Both endpoints on-plane: the edge is a seam edge,
  not cut, and survives any clear. Its incident faces lie to one side (or it is
  a wire edge in the plane).
- **Face lying entirely in the plane.** All corners on-plane: the whole face is
  a seam element, not split, and survives both clears. A flat patch in the plane
  is left intact.
- **`dist` larger than the geometry's extent.** Every vert is on-plane; nothing
  straddles, nothing is cut, and with `use_snap_center` the whole mesh flattens
  onto the plane. Both clears keep everything (all on-plane). The upper-bound
  degenerate case.
- **`dist = 0` with a straddling mesh.** Only verts *exactly* on the plane are
  pre-classified on-plane, but straddling edges are still cut at their exact
  crossing points, so the seam is still well-formed and the cut still separates
  the sides — bisect-plane does not need pre-existing on-plane verts to produce
  a seam (contrast a proximity weld, which needs verts near the plane).
- **Non-convex face crossing the plane more than twice.** A concave face whose
  boundary crosses the plane in more than one pair of edges yields more than two
  crossing verts; it is split into more than two pieces along multiple seam
  edges (one seam edge per crossing pair). The post-cut invariant still holds:
  no resulting sub-face crosses the plane.
- **Empty input / no tagged geometry.** A no-op; empty `geom.out` and
  `geom_cut.out`.
- **Loose / wire / mixed input.** A wire edge straddling the plane is cut at the
  crossing (becoming two wire edges meeting at a seam vert); a loose vert is
  classified and, on the cleared side, removed; on the seam or kept side it
  survives. No special handling beyond the per-element side test.

---

## 8. Equivalence and testing

Two bisect-plane implementations are compatible if, for every `(geom, plane_co,
plane_no, dist, use_snap_center, clear_inner, clear_outer)` and input mesh, the
post-operator meshes are **isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)**
— the cleared side(s) gone, the kept side(s) intact, the straddling edges cut at
their crossings, the straddling faces split along the seam, the on-plane verts
snapped (if requested), and the same seam reported. The observable contract:

- **Topology** — the kept side(s) intact; one new cut vert per straddling
  tagged edge; one new seam edge per straddling tagged face (per crossing pair);
  every face wholly on one side post-cut. The cleared side's geometry absent.
- **Positions** — cut verts at the exact plane-crossing point along their edge
  (within the canonical quantisation epsilon, since the crossing is computed
  arithmetic); on-plane verts at signed distance 0 when `use_snap_center`, at
  their original position otherwise.
- **Seam** — `geom_cut.out` is exactly the on-plane verts and edges, a subset of
  `geom.out`. A consumer welds against the seam verts (symmetrize, §5).
- **Attributes** — cut verts and seam-edge loops carry per-element attributes
  interpolated at the crossing parameter `t` (§4); split sub-faces inherit the
  parent face's per-face attributes. **Only pinned if the canonical form
  captures the relevant attribute kind** (per the project's canonical-coverage
  rule); a topology-only comparison pins only incidence and positions.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Straddling strip, `clear_outer` (keep the negative side).** A strip of
  quads crossing the plane so the cut must split straddling faces and construct
  a seam; `clear_outer` discards the positive half. Pins the core cut + clear +
  seam composition. The `straddling_strip_x` fixture (a strip crossing `x = 0`)
  serves this with `plane_co = (0,0,0)`, `plane_no = (1,0,0)`. Scaffold:
  `bisect_plane_clear_outer_keeps_negative_half`.

- **Clear-side contrast (`clear_inner` keeps the positive side).** The same
  fixture cut with `clear_inner` instead, keeping the positive half — the
  mirror-image survivor of the `clear_outer` run. Because the strip is not
  symmetric about the plane, the two runs differ, so the pair pins that the
  clear flags select the discarded side rather than being ignored. Scaffold:
  `bisect_plane_clear_inner_keeps_positive_half` (which `assert_ne!`s the two).

- **No-clear inscribes the cut (both flags off).** The same fixture cut with
  neither clear flag: the plane is inscribed as a seam, nothing removed, so the
  survivor is the whole strip plus the seam — strictly more geometry than either
  half-clear run. Pins the additive (no-clear) path and contrasts the clears.
  Scaffold: `bisect_plane_no_clear_inscribes_seam`.

- **`use_snap_center` fires vs zero (contrast).** A strip whose innermost kept
  column sits just off the plane at a small offset, cut with `clear_inner` (keep
  positive) so the near-plane column is on the kept side. With `use_snap_center`
  and `dist` larger than the offset, that column snaps exactly onto the plane
  (becomes a seam vert at signed distance 0); with `use_snap_center` off (or
  `dist = 0`) it stays at its offset position. The vertex positions differ — the
  contrast that makes the snap observable. Scaffolds:
  `bisect_plane_snap_center_snaps_near_plane_vert` paired with
  `bisect_plane_snap_center_zero_keeps_near_plane_vert`.
  (`straddling_strip_x_near_plane(offset)` serves these.)

- **`dist` on-plane tolerance.** Same near-plane fixture, `use_snap_center` off:
  `dist` larger than the offset classifies the near-plane column on-plane (so it
  is a seam vert, not cut from / cleared with its side) while `dist = 0` leaves
  it on its side. Pins the §3 band width. Scaffold:
  `bisect_plane_dist_classifies_near_plane_vert_on_seam`.

- **Seam reported distinctly (`geom_cut.out`).** Cut the straddling strip and
  read back the **seam slot** rather than re-deriving it: assert the reported
  cut seam is non-empty and is a subset of the survivor `geom.out` set — the
  §5 / §1 claim that every on-plane element survives any clear, so the seam
  count never exceeds the survivor count. Pins that the operator surfaces the
  seam as a first-class output (which symmetrize welds against, §5 /
  [`SYMMETRIZE.md`](SYMMETRIZE.md) §5) instead of leaving the caller to
  rediscover it with a post-cut distance test (§5 forbids that — the snap may
  have moved verts and the new cut verts have no pre-cut identity). Scaffold:
  `bisect_plane_reports_seam_distinctly`.

- **Winding of split faces.** Cut a multi-face strip and compare the
  **normal-capturing** canonical form: each split sub-face must retain its parent
  face's winding (the face-split preserves orientation, [`CONNECT_VERTS.md`](CONNECT_VERTS.md)
  §3), so the kept half is uniformly oriented. Pins that the cut does not flip
  any sub-face's normal. **Only pinned on a normal-capturing canonical form**
  (the §8.1 note). Scaffold: `bisect_plane_split_faces_keep_parent_winding`.

### 8.1 Canonical-form coverage note

The topology, position, and seam cases are pinned by the standard topology-only
(and position-capturing) canonical form. The **winding** axis (via normals)
needs `CanonicalMesh::from_*_with_normals` on a multi-face result — the normal
axis is reduced **up to sign** in the canonical form, so the orientation is only
distinguishable across multiple faces that must agree (a single split sub-face
canonicalises identically whether or not it flipped). The **attribute**
interpolation axis (cut-vert / seam-loop interpolation) needs the canonical form
to capture the relevant CD layer; a scaffold that decorates a fixture for that
axis but compares only bare topology pins nothing about it — confirm the capture
before relying on it.

---

## 9. Relationship to neighbouring operators

- **symmetrize** ([`SYMMETRIZE.md`](SYMMETRIZE.md)) is bisect-plane's chief
  consumer: it runs bisect-plane with a single clear flag and `use_snap_center`
  set to keep one half and discover the seam (§3 there), then duplicates,
  reflects, and welds the survivor onto its mirror at the seam. Symmetrize fixes
  the plane to an origin coordinate plane; bisect-plane is the general
  arbitrary-plane primitive underneath.

- **subdivide-edges** ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md)) shares the
  edge-split (edge-make-vert) primitive bisect uses to insert crossing verts —
  bisect cuts at the plane-crossing parameter `t` rather than subdivide's evenly
  spaced midpoints, but the per-edge surgery and attribute interpolation are the
  same.

- **connect-verts** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)) is the face-split
  primitive bisect uses to split each straddling face along its two seam verts.
  Bisect's contribution is deciding *which* two verts (the crossing points) and
  *which* faces (the straddling ones); the split surgery itself is connect-verts'.

- **delete** ([`DELETE.md`](DELETE.md)) is bisect's half-clear: removing the
  faces on the cleared side and sweeping the geometry that becomes loose.
  Bisect's contribution is the per-side classification that decides the
  delete set; the removal is delete's.
