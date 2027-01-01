# Bisect plane

This document describes the **bisect-plane** operation: BMesh's "slice the mesh
with an infinite plane, optionally throw away one side, and report the cut
seam" tool. Bisect-plane classifies the ends of every input edge as lying on the negative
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
with both on it removes every named vertex farther than `dist` from the plane,
with the edges and faces at it. The seam stays, and so does what lies within
`dist` of the plane (§4.1).

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `geom` | mixed element set (verts ∪ edges ∪ faces) | (required) | The geometry to cut. In normal use this is the *whole* mesh. Each kind has to be named itself: naming a face does not name its edges and vertices. Only named edges are cut, only named faces are split, and only named vertices can be cleared (§4.1). Both ends of every named edge are classified (§3), whether or not they are named themselves; no other vertex is. A caller that wants the whole mesh cut names every face, edge and vertex (§8). The order of the vertices in `geom` decides which slots the clear leaves free (§4.2). |
| `plane_co` | point (`[f32; 3]`) | (required) | A point the plane passes through. Together with `plane_no` this fixes the plane: a point `p` is on the positive side when `dot(p − plane_co, plane_no) > 0`. The plane is **not** restricted to the origin or to a coordinate axis (this is the chief generalisation over symmetrize's fixed origin-coordinate plane). |
| `plane_no` | direction (`[f32; 3]`) | (required) | The plane normal. A normal of exactly zero is refused (§7). It need not be unit length, and the operator never normalises it. The length does not change which side of the plane a point is on or where an edge crosses it (§4), as long as the signed distances neither overflow nor become subnormal. It matters in three places. `dist` is compared with the distance computed with the normal as given (§3), so a caller that wants `dist` in world units should pass a unit normal. The snap divides by the squared length, which fails for very short and very long normals (§3.1). The length also decides whether there is a usable sort direction, on a face with more than two seam corners (§7). The positive side is the half the normal points into; `clear_outer` (§4) clears that side, `clear_inner` clears the other. |
| `dist` | float | (required) | The **on-plane tolerance**: a vert whose signed plane-distance lies strictly inside the open band `(−dist, +dist)` is classified as lying *on* the plane rather than to either side (§3). The boundary is **asymmetric** — the negative test is inclusive and wins ties (§3), so a vert exactly at `−dist`, and (when `dist = 0`) a vert exactly *on* the plane, classifies to the negative side, **not** on-plane. `dist` governs (a) which pre-existing verts are treated as seam verts, (b) whether an edge is considered to cross (an edge with one on-plane endpoint does not get a new cut vert — the endpoint already *is* the crossing), and, with `use_snap_center`, (c) which near-plane verts are snapped exactly onto the plane. **`dist = 0` leaves the on-plane band empty**: nothing is classified on-plane, so a plane through a pre-existing on-plane column *duplicates* that column rather than keeping it single (§2.1 / §8.2). A caller who wants a pre-existing on-plane column treated as a single seam column passes a small positive `dist`. |
| `use_snap_center` | bool | `false` | When set, every vert classified on-plane (within `dist`) is projected onto the plane along the normal. Its signed distance becomes 0, up to rounding, for the normal lengths that §3.1 gives. This straightens a near-plane vert onto the cut and is what lets a later weld be exact (it is the flag symmetrize asserts, [`SYMMETRIZE.md`](SYMMETRIZE.md) §3). Off ⇒ near-plane verts keep their original positions and are merely *classified* on-plane. It changes only positions, except with a very short normal: a clear can then remove a vertex that the snap moved (§3.1). |
| `clear_inner` | bool | `false` | After the cut, removes the named vertices whose signed distance is less than `−dist`, with the edges and faces at them. The test is not the classification of §3: a vertex exactly on the plane stays, and so does every vertex that the cut made (§4.1). |
| `clear_outer` | bool | `false` | The same for a signed distance greater than `dist` (§4.1). |

The operator emits two output slots:

- `geom.out` — the geometry that *survived and/or was created by* the cut: the
  verts/edges/faces left after the optional clear, including the new cut verts
  and the new seam and split edges. With no clear flag this is the whole input
  plus the inscribed cut; with a clear flag it is the kept side plus the seam.
  An input element that `geom` does not name is not listed.
- `geom_cut.out` (the **cut seam**) — the verts and edges that lie *on* the
  plane after the cut: the new verts created where edges crossed, the
  pre-existing verts classified on-plane (snapped, if `use_snap_center`), and
  the edges running between consecutive on-plane verts. This is the boundary a
  consumer like symmetrize welds against ([`SYMMETRIZE.md`](SYMMETRIZE.md) §5).
  Every seam element survives both clears, unless a snap with a very short normal moves it far
  off the plane (§3.1). The seam is a subset of `geom.out` with one
  exception: an on-plane end of a named edge that is not named itself is only in
  `geom_cut.out`. §5 gives the exact contents.

Both lists hold the vertices first, then the edges, then, in `geom.out`, the faces. Each kind
is in storage order after the clear ([`../BMESH.md`](../BMESH.md) §3).

There is no separate "fill the cross-section" parameter at this operator's
level: bisect-plane reports the seam but does not cap it. (Editor-level
bisect tools layer a fill on top by feeding `geom_cut.out` to a fill operator;
that composition is out of scope here.)

---

## 2. The structural picture

The general case — and the one the cut is built around — is a plane that falls
*between* the existing vertex columns, so straddling edges have to be cut and
fresh seam verts created:

```
   before (plane through x = 0.5; the middle quad straddles it):

        x=0       x=1
         |         |
         3 ------- 2          the edges {0,1} and {3,2} each cross x = 0.5;
         |         |          the face {0,1,2,3} straddles the plane.
         0 ------- 1
              ^
        plane x = 0.5

   after bisect (clear_outer; two new cut verts s0, s1 at x = 0.5; same scale):

        x=0  x=0.5
         |    |
         3 -- s1              edge {0,1} split at s0; edge {3,2} split at s1;
         |    |               face {0,1,2,3} split along the new edge {s0, s1};
         0 -- s0              the x > 0.5 sub-face cleared.
              ^
        seam: s0, s1 and the edge {s0, s1}
```

The number of seam verts a straddling face contributes is the number of its
edges that cross the plane — for a convex face cut by a plane that is exactly
two, so a straddling quad or triangle is split into one kept sub-face plus the
seam edge. A face the plane grazes at a single vert (one corner classified
on-plane, the rest to one side) is **not** split — it already touches the seam
at that one vert and stays whole.

### 2.1 The plane through a pre-existing vertex column

The subtle case is a plane that passes *exactly through* a column of
pre-existing verts (or, equivalently, lies along a pre-existing edge). What
happens here is governed entirely by the `dist` tolerance and its **asymmetric
boundary** (§3): a vert lands on-plane only when its signed distance is strictly
*inside* the open band `(−dist, +dist)`, and a vert at signed distance exactly
0 is on-plane **only when `dist > 0`**. At `dist = 0` the band is empty, so an
exactly-on-plane vert is **not** classified on-plane at all — the boundary
tie-break assigns it to the *negative* side (§3). The two regimes produce
genuinely different topology, so they are worth drawing out.

Take a 4-quad strip whose middle column sits exactly on the plane, cut with
`clear_outer` so the positive (right) side is discarded:

```
   before (geom: a 4-quad strip; plane through x = 0, normal +x; clear_outer):

        x=-2      x=-1      x=0       x=1       x=2
         |         |         |         |         |
         5 ------- 6 ------- 7 ------- 8 ------- 9      y = 1
         |         |         |         |         |
         0 ------- 1 ------- 2 ------- 3 ------- 4      y = 0
                             ^
                  plane x = 0 (verts 2, 7 lie exactly on it)
```

**Regime A — `0 < dist < 1` (the column is classified on-plane).** `plane_no` is the
unit vector `+x` here, and the next columns are at a distance of 1. Verts 2 and 7
fall inside the open band, so they are seam verts; the edges from them to the
positive column (`{2,3}`, `{7,8}`) do **not** straddle (one endpoint is
on-plane), so nothing is cut and no face is split. After `clear_outer` the kept
half is just the `x ≤ 0` columns sharing the single on-plane column. (At `dist = 1`
verts 3 and 8 are still positive, but `clear_outer` keeps them too, since it
removes only what is farther than `dist`, §4.1.)

```
   after bisect, 0 < dist < 1 (positive side cleared; the on-plane column stays
   single — no new verts):

        x=-2      x=-1      x=0
         |         |         |
         5 ------- 6 ------- 7         seam = {2, 7} and the edge {2, 7}.
         |         |         |         kept half = 6 V / 7 E / 2 F;
         0 ------- 1 ------- 2         geom_cut.out = {2, 7, (2,7)}.
                             ^
                       seam column
```

**Regime B — `dist = 0` (the on-plane column is duplicated).** Now the band is
empty: verts 2 and 7 classify to the **negative** side (the boundary tie-break,
§3). The edges from them to the positive column (`{2,3}`, `{7,8}`) therefore
*straddle* (negative ↔ positive), and the cut splits each at its crossing
point. But the crossing parameter is `t = d₂ / (d₂ − d₃) = 0 / (0 − d₃) = 0`
(§4), so the new vert is inserted at parameter 0 — **coincident with the
already-on-plane endpoint**. The result is a *duplicate* of the on-plane column:
the negative side keeps the original verts 2, 7 and the positive side gets the
fresh coincident copies, and a degenerate **zero-width seam face** is inscribed
between the two coincident columns:

```
   after bisect, dist = 0 (positive side cleared; the on-plane column is
   DUPLICATED — fresh verts 2', 7' coincide with 2, 7 at x = 0):

        x=-2      x=-1      x=0
         |         |         |
         5 ------- 6 ------- 7  7'     the negative half keeps verts 2, 7;
         |         |         |  |      the cut inserts coincident copies 2', 7'
         0 ------- 1 ------- 2  2'     and a zero-width quad {2, 2', 7', 7}.
                                ^
                  seam = {2', 7'} and the edge {2', 7'}
```

`2` and `2'` are at the same position, as are `7` and `7'`; the diagram draws them
apart. The quad, 2 and 7 are not in `geom_cut.out`.

The degenerate face `{2, 2', 7', 7}` has zero area (all four corners at
`x = 0`) but is a real face in the topology. All four of its corners survive
**both** clears, so the degenerate face survives both clears (the reason is the
clear rule, spelled out below and in §4.1): the two original on-plane verts `2`,
`7` sit at signed distance *exactly* 0, and the clear's strict side test
(`> 0` for `clear_outer`, `< 0` for `clear_inner`) excludes them; the two
duplicate verts `2'`, `7'` were created *during* the cut and are not in the
original input set the clear iterates, so they are never deletion candidates.
Consequently:

- **`clear_outer`** keeps the negative half plus the seam: **8 V / 10 E / 3 F**
  (the two `x ≤ 0` quads, plus the degenerate seam quad whose four corners all
  survive). The kept verts sit at `x ∈ {−2, −2, −1, −1, 0, 0, 0, 0}` — the two
  negative columns and *all four* on-plane verts.
- **`clear_inner`** keeps the positive half plus the seam: **also 8 V / 10 E /
  3 F**, the mirror result (`x ∈ {0, 0, 0, 0, 1, 1, 2, 2}`). The degenerate seam
  quad survives here too, for the same reason.
- **no clear** keeps the whole strip: **12 V / 16 E / 5 F** (four original quads
  split into two pairs across the duplicated column, plus the degenerate seam
  quad).

The reported seam (`geom_cut.out`) is 2', 7' and the edge between them in every
case. 2 and 7 are on the negative side for the cut (§3), so they are only in `geom.out`.

The two regimes (`dist = 0` vs `dist > 0`) differ because the **cut**
classification (§3) differs, not because the clear special-cases the degenerate
face. At `dist = 0` an exactly-on-plane vert classifies `Negative` *for cut
purposes*, so the spanning edges straddle and the cut duplicates the column and
inscribes the degenerate seam face; at `dist > 0` that vert classifies on-plane,
no edge straddles, and the column stays single. But the **clear** keys off
neither classification — it is a fresh strict distance test over the original
input verts (§4.1), which is precisely why the degenerate face's corners (all at
signed distance 0, plus the not-yet-existing-at-input duplicates) survive both
clears regardless of how §3 classified them for cutting. A consumer that wants
the single-column behaviour passes a small positive `dist` (this is what
`symmetrize` does — it snaps near-plane verts and welds, §9); a consumer that
passes `dist = 0` over a mesh with an on-plane column gets the duplicated-column
result and the surviving degenerate seam face.

---

## 3. Per-vertex side classification and the `dist` tolerance

The cut begins by classifying both ends of every named edge by their **signed plane
distance**. It does not matter whether `geom` names the vertex itself. A vertex that is no
end of a named edge has no side: it is never snapped and never in the seam.

```rust
// Conceptual. The sign of `signed_dist` places the vert. The boundary is
// ASYMMETRIC: the negative test is checked first and is inclusive, so a vert
// exactly at the negative boundary (and, when dist == 0, a vert exactly ON the
// plane) lands on the negative side, NOT on-plane. The on-plane region is the
// OPEN band (-dist, +dist); at dist == 0 that band is empty.
enum Side { Negative, OnPlane, Positive }

fn classify(p: Vec3, plane_co: Vec3, plane_no: Vec3, dist: f32) -> Side {
    let signed_dist = (p - plane_co).dot(plane_no);
    if signed_dist <= -dist {
        Side::Negative          // boundary inclusive, and wins ties at dist == 0
    } else if signed_dist >= dist {
        Side::Positive          // upper boundary inclusive; reached by strictly-positive distances even at dist == 0
    } else {
        Side::OnPlane           // strictly inside (-dist, +dist)
    }
}
```

The rules baked into this classification:

- **The boundary is asymmetric and the negative test wins ties.** The negative
  check (`signed_dist <= -dist`) is evaluated first and is inclusive; the
  positive check (`signed_dist >= dist`) is inclusive too. The on-plane region
  is the **open** interval `(−dist, +dist)`. So a vert exactly at `−dist` is
  negative, a vert exactly at `+dist` is positive, and only verts strictly
  between the two boundaries are on-plane. This is not the symmetric `|d| ≤ dist`
  band one might expect — the tie at each boundary is broken toward the
  respective side, and the negative side takes the centre tie.
- **At `dist = 0` there are no on-plane verts.** The open band collapses to the
  empty set, and the negative tie-break captures the centre: a vert at signed
  distance *exactly* 0 classifies **negative**, not on-plane. This is the
  load-bearing consequence behind §2.1's duplicate-column regime — with
  `dist = 0` a pre-existing on-plane column is treated as negative geometry, the
  edges from it to the positive side straddle, and the cut duplicates the column
  (inserting coincident verts at crossing parameter `t = 0`, §4) and inscribes a
  degenerate seam face. To keep a pre-existing on-plane column *single*, pass a
  small positive `dist` so the column falls inside the open band.
- **`dist` is in the units the normal implies.** Because the side test uses the
  raw `dot(p − plane_co, plane_no)`, a non-unit `plane_no` scales the distance.
  A caller wanting `dist` to read in world-space length units passes a unit
  normal; the operator does not normalise on the caller's behalf.
- **On-plane classification, not snapping, decides the seam.** A pre-existing
  vert classified on-plane joins the seam regardless of `use_snap_center`. The
  snap (when set) only moves it onto the plane *exactly*; an unsnapped on-plane
  vert is still a seam vert, just left at its near-plane position. (A
  *duplicated* column under `dist = 0` reaches the seam by a different route:
  its coincident crossing verts are on-plane by construction, §4 / §5.)

### 3.1 Snapping near-plane verts (`use_snap_center`)

With `use_snap_center` set, each vert classified on-plane is projected onto the plane along
the normal. Its signed distance becomes 0, up to rounding, for the normal lengths given
below. The step is divided by the squared length of
`plane_no`, which need not be 1:

```rust
// Conceptual. Only verts classified OnPlane are moved; sides are untouched.
fn snap_onto_plane(p: Vec3, plane_co: Vec3, plane_no: Vec3) -> Vec3 {
    let signed_dist = (p - plane_co).dot(plane_no);
    // `signed_dist` is already scaled by |plane_no| (it is the raw dot, §3), so
    // dividing by dot(plane_no, plane_no) = |plane_no|² removes exactly the
    // normal component. Without the divisor the step would be |plane_no|² times
    // too long.
    p - plane_no * (signed_dist / plane_no.dot(plane_no))
}
```

The squared length is an `f32`, and its range limits the lengths that work:

- **Longer than about 1.84e19.** The squared length overflows to infinity, and the step is
  zero. The vertices keep their positions. They are still on-plane, and in the seam.
- **Shorter than about 1e-19.** The squared length is a subnormal number, with fewer digits the
  shorter the normal is. The vertex stops short of the plane or goes past it. With a length of
  1e-22, one 0.05 from the plane ends 0.001 from it, on the other side.
- **Shorter than about 2.6e-23 along an axis.** The squared length rounds to 0, and the step is
  infinite. The components are squared and rounded one by one, so this happens up to about
  4.6e-23 with an oblique normal, depending on its direction. Each coordinate along which the
  normal has a component becomes infinite, and each other one NaN. With the normal along +x, a
  vertex on the positive side goes to (−∞, NaN, NaN). If no component of the normal is 0, it goes
  to infinity on the other side of the plane, without a NaN. A vertex exactly on the plane gets
  NaN in every coordinate. The stored normal of a face with such a corner is zero.

  The side given in §3 does not change, so the same edges are cut, and a face with two seam
  corners is split as usual. With more than two, the split sorts them by position (§7). That
  has not been run with positions that are not finite.

  The clears test the new position. A NaN coordinate makes the distance NaN, which passes
  neither test, so the vertex stays. A vertex at infinity without a NaN is on the far side, and
  that side's clear removes it: one that started on the positive side goes with `clear_inner`,
  although it is a seam vertex.

This is the step that makes a later weld exact: after the snap, a near-plane
survivor and its reflected clone are *coincident* on the plane, so the weld
collapses them with no position change ([`SYMMETRIZE.md`](SYMMETRIZE.md) §3, §5).
Without the snap the survivor stays at its near-plane position and a reflected
clone would land a small distance away — fine for a bare cut, wrong for a weld.
The snap does not change which vertices are on-plane (§3), nor which edges are
cut. The clears test the position it leaves, so with a very short normal it can
change what they remove.

---

## 4. Cutting straddling edges and faces

An edge **straddles** the plane when its two endpoints are classified on
*opposite* sides (one Negative, one Positive). Every straddling named edge is
cut: a new vert is inserted at the point where the edge crosses the plane, found
by linear interpolation along the edge:

```rust
// Conceptual. The crossing parameter `t` is where the signed distance is 0
// along the segment a -> b; both endpoints are on opposite sides, so the
// denominator is non-zero and `t` lies in [0, 1]. It is 0 or 1 when an endpoint
// is exactly on the plane, or so close to it that the quotient rounds there.
fn crossing_point(a: Vec3, b: Vec3, plane_co: Vec3, plane_no: Vec3) -> Vec3 {
    let da = (a - plane_co).dot(plane_no);
    let db = (b - plane_co).dot(plane_no);
    let t = da / (da - db); // signed dist 0 at a + t*(b - a)
    a + (b - a) * t
}
```

The new vert is inserted into the edge by an edge-split (edge-make-vert), so the
edge becomes two edges meeting at the cut vert; the cut vert is classified
on-plane and joins the seam. The split is measured from the edge's first stored
endpoint, which is `a` above, whichever side of the plane it is on. Per-vert and
per-loop attributes are interpolated at the crossing parameter `t` exactly as a
midpoint edge-split interpolates ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §7
covers the linear-interpolation contract; bisect uses `t` rather than `0.5`), and
the new edge copies the split edge's. A layer whose type does not interpolate is
copied. The cut vert takes `a`'s value, unless `t` is 1 or rounds to 1, where it
takes `b`'s ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1).

An edge with **one on-plane endpoint** is *not* cut: it already meets the seam
at that endpoint. An edge with **both** endpoints on-plane lies *in* the plane
and, if it is named, is itself a seam edge. An edge with both endpoints on the *same* side does
not cross and is left whole. **Both of those "on-plane" cases require an
endpoint to be classified on-plane, which only happens when `dist > 0` (§3).**

**The `t = 0` coincident-cut and column duplication (`dist = 0`).** When one
endpoint sits *exactly* on the plane but is classified to a side rather than
on-plane — which is what happens at `dist = 0` to a pre-existing on-plane vert
(§3, the boundary tie-break) — the edge from it to a vert on the opposite side
*does* straddle, and is cut. The crossing parameter is `t = dₐ / (dₐ − d_b)`;
with `dₐ = 0` at the on-plane endpoint this is `t = 0`, so the inserted vert
lands **coincident** with that endpoint. That is when the on-plane endpoint is
the first stored one. When it is the second, `t` is 1 and the vert lands there too.
Either way the vert takes the on-plane endpoint's layers, and its hidden flag
comes from the first stored endpoint. The edge-split therefore manufactures a
fresh vert at the same position as the existing one, splitting the column into
two coincident copies and physically separating the two sides along it. This is
the mechanism behind §2.1's duplicated-column / degenerate-seam-face result —
the cut is not aware the new vert is coincident; it simply splits every
straddling edge, and a straddling edge with a `t = 0` (or `t = 1`) crossing
produces a coincident duplicate.

A named **face** is split when the plane passes through its interior — that is, when
its corner verts are classified onto *both* sides (it has at least one Negative
and one Positive corner). When all the face's edges are named and it is convex, it
then has two seam verts on its boundary: two crossing points, a crossing point and
an on-plane corner, or two on-plane corners. It has more where two neighbouring
corners are both on-plane, or where a concave face crosses the plane again or also touches
it at an on-plane corner (§7), and it can have fewer when some of its edges are not
named (§4.2). The face is split along
a new seam edge joining those two seam verts, via the same face-split primitive
[`CONNECT_VERTS.md`](CONNECT_VERTS.md) §3 documents: the face becomes two
sub-faces, one wholly on each side, sharing the new seam edge. Each sub-face
inherits the parent face's per-face attributes; the loops along the seam edge
get interpolated per-loop attributes.

A face with corners only on one side and the plane (no corner on the far side)
is *not* split — the plane touches it only along an existing edge or at a single
vert. The post-cut invariant: a named face whose edges are all named lies
wholly on one side of the plane, with at most its boundary touching the seam. §7
gives the exceptions, which all have more than two seam corners.

**The degenerate seam face under `dist = 0`.** When a pre-existing on-plane
column is duplicated (§2.1 / §3 regime B), the straddling face whose seam-side
boundary lay on the column is split along the seam edge joining the two
coincident crossing verts. Because those crossing verts coincide with the
original on-plane column, the seam-side sub-face is a **zero-width quad** — its
two columns of corners share the same positions — yet it is a genuine,
non-degenerate-in-topology face (four distinct verts, four edges). The post-cut
invariant still holds (every face lies on one side, and this one lies *on* the
plane). This degenerate face survives **both** clears — but *not* because its
corners are classified on-plane (the two original corners classify `Negative`
for cut purposes at `dist = 0`, §3). It survives because of how the **clear**
keys its deletion (§4.1): the clear is a fresh, strict, `dist`-offset
signed-distance test run over the **original input verts only**, and (a) the two
original corners sit at signed distance *exactly* 0, which the strict test
(`> 0` / `< 0`) excludes from both clears, while (b) the two duplicate corners
were manufactured during the cut and are not in the input set the clear
iterates, so they are never deletion candidates. This face is a real consequence
of the `dist = 0` cut, not a defect the operator removes; a caller who does not
want it passes a small positive `dist`.

### 4.1 The half-clear (`clear_inner` / `clear_outer`)

The clear flags remove geometry on the selected side after the cut. **The clear has its own deletion rule,
distinct from the §3 cut classification.** The cut classification (§3) decides
which edges straddle and get cut; the clear decides which *original input verts*
to kill, and it does so by a **fresh, strict, `dist`-offset signed-distance
test over the input vert set** — not by re-reading the §3 `Side` of each vert.
Conflating the two is the trap: the §3 boundary is asymmetric and assigns an
exactly-on-plane vert to `Negative`, but the clear's test is symmetric-strict
and keeps it.

The clear rule, precisely:

- **`clear_outer`** kills an **original input vert** `v` when `signed_dist(v) −
  dist > 0`, so when it is beyond the plane moved by `dist` toward the positive
  side. A vert at a distance of `dist` or less survives.
- **`clear_inner`** kills an **original input vert** `v` when `signed_dist(v) +
  dist < 0`, so when it is beyond the plane moved by `dist` toward the negative
  side.
- Both set kills both, leaving only what lies on (or within `dist` of) the plane.
- Neither set keeps the whole cut mesh (the plane is inscribed as a new edge
  loop; nothing is removed).

```rust
// Conceptual. `input_verts` is the vertices that `geom` names, in its order. The
// corners of named faces, the ends of named edges and the verts created during the
// cut are not in it. Both tests are STRICT (`>` / `<`) and `dist`-shifted; this is
// a fresh distance test, not the §3 classification.
fn clear_verts(input_verts: &[VertRef], plane_co: Vec3, plane_no: Vec3,
               dist: f32, clear_inner: bool, clear_outer: bool) {
    for &v in input_verts.iter().rev() {             // last named first (§4.2)
        let s = (position_of(v) - plane_co).dot(plane_no); // signed distance, §3 math
        let kill = (clear_outer && s - dist > 0.0)   // strictly positive side
                || (clear_inner && s + dist < 0.0);  // strictly negative side
        if kill { kill_vert(v); }                    // and every edge and face at it
    }
}
```

Two consequences are load-bearing, and both differ from a naive
"delete-every-`Negative`-vert" rule:

1. **An original vert exactly on the plane survives both clears.** At `dist = 0`
   the tests reduce to `signed_dist > 0` (outer) and `signed_dist < 0` (inner),
   both *strict*. A vert with `signed_dist == 0` satisfies neither, so it is kept
   by `clear_inner` *and* `clear_outer` — even though §3 classified it `Negative`
   for the cut. This is exactly why, in the §2.1 / §8.2 `dist = 0` regime, the
   original on-plane column verts survive both clears and `clear_inner` gives the
   **same 8 V / 10 E / 3 F** count as `clear_outer`, not the 6 V / 7 E / 2 F a
   "delete every Negative vert" reading would predict.
2. **Verts created during the cut are never deletion candidates.** The clear
   iterates the *input* vert set only. The crossing verts and the duplicate-column
   copies (§4 / §2.1) did not exist at input, so neither clear can remove them —
   they survive unconditionally. This is the second reason the degenerate seam
   face survives both clears: both its duplicate corners are post-cut verts.

Killing a vertex kills every edge at it and every face on those edges, whether or not `geom`
names them. So an edge goes when either of its ends is killed, and a face when any of its
corners is. A vertex that loses all its edges this way stays, as a loose vertex, unless it is
killed itself.

The seam survives both clears. The cut vertices were not in the input (consequence 2), and a
vertex classified on-plane is within `dist` of the plane, so it fails both tests. §3.1 has the
one exception, a snap with a very short normal.

### 4.2 Order and storage slots

The order of the cuts, splits and kills decides where the new elements are stored
([`../BMESH.md`](../BMESH.md) §3, *Storage order*).

**Cuts.** Go through the named edges in storage order, whatever order `geom` has them in.
List them before the first cut, so that the edges the cuts make are not visited. At each
edge, first collect faces to split, then cut:

- If the edge straddles, add the faces on it, in radial order from its entry. Then cut it.
- Otherwise, take each end that is on the plane, the first stored endpoint first. If this is
  the first time the vertex is met, add the faces at it, in the order of the loops-of-vert
  walk ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5).

Add only named faces, and each face only the first time.

A cut edge keeps its slot and its second stored endpoint, and the cut vertex becomes its
first. The new edge runs from the old first endpoint to the cut vertex, stored in that order.

**Splits.** When all the edges are cut, take the collected faces from the last added to the
first. A *seam corner* is a cut vertex or an on-plane end of a named edge. A corner that is no
end of a named edge counts for neither side and is not a seam corner. Then:

- Skip a face that does not have corners on both sides, or that has fewer than two seam
  corners.
- With two seam corners, split from the first of them to the second, counting from the
  face's first corner. If they are next to each other the split is refused, and the face
  stays whole. §7 has the case where both are at one vertex.
- With more than two, §7 gives the pairs and the order of the splits.

Fewer than two seam corners on a face with both sides, or only two that are neighbours, means
that `geom` leaves out an edge that crosses the plane, or every edge at a corner on the plane.
Two examples, both quads that stay whole:

- Corners negative, on-plane, on-plane and positive, with every edge named but the one from
  the positive corner to the negative one. The two seam corners are neighbours.
- Corners negative, on-plane, positive and on-plane, with no edge named at the first
  on-plane corner. Only the other one is a seam corner.

In every split the face keeps its handle, its slot and the corners from the start of the
split to its end, both included. The new face gets the rest, with both ends too. If an edge
already joins the two corners, the split uses it instead of making a second one
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.1). The outputs treat that
edge as made by the cut.

**Clear.** Take the vertices that `geom` names, from the last to the first, and kill each one
that passes the §4.1 test. Finish one vertex before going on to the next:

1. Kill the edges of its disk, from the anchor on. Before each edge, kill the faces still on
   it, in radial order from the entry.
2. Free the vertex.

This is a run of separate vertex kills. The clear does not delete all the faces first, then
the edges and then the vertices, as the marked sweep of [`DELETE.md`](DELETE.md) §3.1 does.

Because the slot freed last is used first, the next new vertices take the slots of the
cleared vertices in the order in which `geom` names them. Symmetrize shows this order, since
its clones take the freed slots ([`SYMMETRIZE.md`](SYMMETRIZE.md) §1).

For example, take a strip of five quads with its columns at x = 3, 2, 1, −1.5, −2.5 and −3.5.
Vertices 0 to 5 are the row y = 0 and 6 to 11 the row y = 1. Face `i` is
`[i, i + 1, i + 7, i + 6]`, and no slot is free. The faces were added in slot order, and each
one made its missing edges in this order: first the closing edge, from its last corner to its
first, then the others from the first corner on. `geom` names the whole mesh, the vertices in
storage order. Cut at x = 0 with `clear_outer`, normal +x and `dist = 0`. The cut makes
vertices 12 and 13, and face 2 splits: `[12, 3, 9, 13]` keeps slot 2, and the positive half
`[2, 12, 13, 8]` takes slot 5. The clear then goes like this:

| Vertex killed | Faces freed with it |
|---|---|
| 8 | 5, 1 |
| 7 | 0 |
| 6, 2, 1, 0 | none |

The anchor of vertex 8 is the edge `{2, 8}`, which face 1 made. Face 2 was added to that edge
later, so the radial entry was its corner, which is now on face 5. Face 5 therefore goes
before face 1.

The next six vertices take slots 0, 1, 2, 6, 7 and 8, and the next three faces slots 0, 1
and 5. Killing the vertices in the order named instead would give slots 8, 7, 6, 2, 1 and 0.

---

## 5. The cut seam (`geom_cut.out`)

The seam is the set of verts and edges lying on the plane after the cut. It is
assembled from two sources:

- **New cut verts** — the verts inserted into straddling edges (§4), each at
  signed distance 0 by construction.
- **Pre-existing on-plane verts** — the on-plane ends of named edges (§3), named
  themselves or not (snapped onto the plane exactly, if `use_snap_center`).

The **seam edges** are the edges that the face splits made or reused (§4.2), and
the named edges with both ends on-plane. An existing edge between two on-plane verts
that `geom` does not name is not in the seam, unless a split reused it.

```rust
// Conceptual. Reads the marks that the cut left, over the whole mesh after the
// clear. It must not start from `geom.out`, which can lack an on-plane vertex (§1).
fn collect_seam(mesh: &Mesh) -> (Vec<VertRef>, Vec<EdgeRef>) {
    let seam_verts = verts_in_storage_order(mesh)
        .filter(|v| v.side == Some(OnPlane))
        .collect();
    let seam_edges = edges_in_storage_order(mesh)
        .filter(|e| e.in_seam) // set in §6 steps 3 and 4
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

The seam is reported the same way in both `dist` regimes (§3). With `dist > 0`
and a pre-existing on-plane column, the seam verts are those classified on-plane
plus any genuine crossing verts. With `dist = 0` and a duplicated column (§2.1),
the original column is negative-side geometry and is *not* in the seam; the seam
is the freshly inserted coincident crossing verts (each set on-plane at
construction) plus the seam edge between them. Either way the operator reports
the seam off the cut's own marks, so a consumer reads
`geom_cut.out` directly rather than recomputing it.

The seam is reported as the operator's discovered on-plane set rather than left
for the caller to re-derive: a caller must **not** re-run a distance test
against `dist` to rediscover the seam, because the snap may have moved verts and
the new cut verts have no pre-cut identity. Capture `geom_cut.out` directly.

---

## 6. Algorithm, end to end

```rust
fn bisect_plane(mesh: &mut Mesh, params: BisectParams) -> BisectResult {
    if params.plane_no == Vec3::ZERO {
        return BisectResult::default(); // refused with an error, mesh unchanged (§7)
    }
    let n = params.plane_no; // used as given; §1 says where its length matters

    // 1. Classify both ends of every named edge, named or not (§3). All other
    //    vertices have no side.
    let named_edges = in_storage_order(params.geom.edges()); // listed before any cut
    for v in ends_of(&named_edges) {
        v.side = Some(classify(position_of(v), params.plane_co, n, params.dist));
    }

    // 2. Optionally snap on-plane verts exactly onto the plane (§3.1).
    if params.use_snap_center {
        for v in ends_of(&named_edges).filter(|v| v.side == Some(OnPlane)) {
            set_position(v, snap_onto_plane(position_of(v), params.plane_co, n));
        }
    }

    // 3. Collect the faces to split, and cut the edges that straddle (§4, §4.2).
    //    `add` takes a face only if `geom` names it, and only the first time.
    //    At dist == 0 a vert exactly on the plane counts as Negative, so its edges
    //    to Positive verts are cut at t == 0, next to it in the cycle and at the
    //    same position. That is what duplicates an on-plane column (§2.1).
    let mut to_split: Vec<FaceRef> = Vec::new();
    for e in named_edges {
        let [a, b] = ends(e); // in stored order
        if opposite_sides(a, b) {
            for l in radial_loops_from_entry(e) {
                add(&mut to_split, l.face);
            }
            let cut = crossing_point(position_of(a), position_of(b), params.plane_co, n);
            let (v_new, e_new) = edge_split(mesh, e, a, cut); // e_new = {a, v_new}
            v_new.side = Some(OnPlane);
            v_new.made = true;
            e_new.made = true;
        } else {
            for v in [a, b].filter(|v| v.side == Some(OnPlane) && first_time_met(v)) {
                for l in loops_of_vert(v) {
                    add(&mut to_split, l.face);
                }
            }
            e.in_seam = both_on_plane(a, b);
        }
    }

    // 4. Split the collected faces, the last one first (§4.2).
    while let Some(f) = to_split.pop() {
        let seam = corners_from_first(f).filter(|c| c.vert.side == Some(OnPlane));
        if !has_corners_on_both_sides(f) || seam.len() < 2 {
            continue; // only touched, or `geom` leaves out an edge it needs (§4.2)
        }
        // Two seam corners are one pair. For more, §7 gives the pairs in order.
        let mut parts = vec![f];
        for (s0, s1) in seam_pairs(f, &seam) {
            // The face itself first, then the new parts in order. More than one has both
            // only if the face visits a vertex more than once (§7).
            let Some(part) = parts.iter().find(|p| has_corners_at(p, s0.vert, s1.vert)) else {
                continue;
            };
            // Between the part's first corners at the two vertices. Refused, with the part
            // left whole, when those are neighbours.
            let [c0, c1] = [s0, s1].map(|s| first_corner_at(part, s.vert));
            let Some((e_seam, f_new)) = face_split(mesh, part, c0, c1) else {
                continue;
            };
            e_seam.in_seam = true; // also when the split reused an existing edge
            e_seam.made = true;
            f_new.made = true;
            parts.push(f_new);
        }
    }

    // 5. Clear the selected side(s) with the separate test of §4.1. Only named
    //    vertices, the last named first (§4.2).
    clear_verts(params.geom.verts(), params.plane_co, n, params.dist,
                params.clear_inner, params.clear_outer);

    // 6. Collect outputs: what is left of the named elements and of those the cut
    //    made, and the seam (§5). Vertices, edges, faces, each in storage order.
    let geom_out = live_elements_in_storage_order(mesh)
        .filter(|x| params.geom.contains(x) || x.made);
    let (seam_verts, seam_edges) = collect_seam(mesh);
    BisectResult { geom_out, seam_verts, seam_edges }
}
```

The primitive inventory is borrowed:

- **Edge-split (edge-make-vert)** — inserting the crossing vert (§4); the same
  primitive [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3 uses, at parameter
  `t` instead of `0.5`.
- **Face-split (connect-verts)** — splitting straddling faces along the seam
  edge (§4); [`CONNECT_VERTS.md`](CONNECT_VERTS.md) §3.
- **Vertex kill** — the half-removal, one vertex at a time (§4.1, §4.2).

Bisect-plane introduces **no Euler operator of its own**. Its contribution is
the plane geometry: the side classification, the crossing-point interpolation,
the choice of which faces to split, the snap, the half-clear, and the seam
report. A loopmesh implementation composes the existing edge-split, face-split,
and vertex kills, driven by the per-vert side test.

---

## 7. Edge cases

- **Mesh entirely on one side.** When every vertex is farther than `dist` from the plane,
  nothing is cut or split and `geom_cut.out` is empty. `clear_outer` empties a mesh on the
  positive side and `clear_inner` one on the negative side, and `geom.out` is then empty too.
  The other clear changes nothing.
- **Plane grazing a vertex.** One corner is exactly on the plane, and the rest of the mesh is
  on one side, farther than `dist` from it.
  - **`dist > 0`:** nothing is cut or split. The corner is the whole seam, if `geom` names one of
    its edges. The clear of the other vertices' side leaves it as a loose vertex.
  - **`dist = 0`, the rest negative:** the corner counts as negative too (§3). Nothing is cut and
    the seam is empty. `clear_inner` leaves the corner.
  - **`dist = 0`, the rest positive:** the corner is negative and its neighbours are positive,
    so each edge at it is cut at the corner's position, with `t` 0 or 1 by which end is stored
    first (§4). Each face there is split between its two cut vertices, which leaves a triangle
    of no area at the corner. A single quad becomes 6 V / 7 E / 2 F. The seam is the cut
    vertices and the new edges, without the corner. `clear_outer` keeps the corner, the cut
    vertices and the triangles.
- **Edge lying in the plane.** Whether such an edge is "in the plane" at all
  depends on `dist` (§3), and the two regimes differ sharply:
  - **`dist > 0`:** both endpoints fall inside the open on-plane band, so the
    edge is a genuine seam edge — *not* cut, and it survives any clear. Its
    incident faces lie to one side (or it is a wire edge in the plane). This is
    the intuitive "the edge already lies on the cut, leave it alone" case.
  - **`dist = 0`:** neither endpoint is classified on-plane (both are negative
    by the §3 tie-break), so the edge is **not** treated as in-plane. The
    spanning edges from this column to the positive side straddle and are cut at
    `t = 0`, *duplicating* the column and inscribing a degenerate zero-width seam
    face (§2.1 / §4). The result is 8 V / 10 E / 3 F for a `clear_outer` cut of a
    strip whose middle column lay on the plane, versus the 6 V / 7 E / 2 F the
    `dist > 0` case produces. A caller wanting the column left single must pass
    `dist > 0`.
- **Face lying entirely in the plane.** The face is never split and survives both clears: its
  corners are at a distance of 0, and the tests of §4.1 are strict.
  - **`dist > 0`:** its vertices and edges are in the seam, and no edge at the face is cut.
  - **`dist = 0`:** its corners count as negative, so none of its vertices or edges are in the
    seam. An edge from the face to the positive side is cut at the face, with `t` 0 or 1 (§4), as
    in the column of §2.1. An edge to the negative side is not.

  For example, take a closed box with one face in the plane and the rest on the positive side.
  At `dist = 0` the four edges that leave the face are cut, and the four faces beside it are
  split. The box becomes 12 V / 20 E / 10 F, with a ring of four zero-width quads around the
  face. The seam is the four cut vertices and the four edges between them. `clear_outer` leaves
  the face and the ring, 8 V / 12 E / 5 F. The box stays whole if it is on the negative side, or
  at a `dist` above 0 and below its depth. The clear of its side then leaves only the face.
- **`dist` larger than the geometry's extent.** When every vertex is nearer than `dist`, every end
  of a named edge is on-plane. Nothing is cut or split, and no clear removes anything. With the
  whole mesh named, every edge and every vertex with an edge is in the seam, and
  `use_snap_center` puts those vertices on the plane. A loose vertex is never classified (§3), so
  it is not in the seam and keeps its position.
- **`dist = 0` with a straddling mesh.** At `dist = 0` the on-plane band is
  empty (§3): *no* vert is pre-classified on-plane, and a vert that happens to
  lie exactly on the plane is classified to the **negative** side by the
  boundary tie-break. Straddling edges are still cut at their exact crossing
  points, so for a mesh that crosses the plane *between* its existing columns the
  seam is well-formed and the cut separates the sides — bisect-plane does not
  need pre-existing on-plane verts to produce a seam (contrast a proximity weld,
  which needs verts near the plane). The wrinkle is a mesh whose columns lie
  *on* the plane: there, `dist = 0` duplicates the on-plane column and inscribes
  a degenerate seam face (§2.1), because the on-plane verts are treated as
  negative-side and the spanning edges cut at `t = 0`.
- **Non-convex face crossing the plane more than twice.** Such a face has more than two cut
  vertices. The operator sorts them along the cut and joins them two by two, so a face with
  four of them gets two seam edges and becomes three faces. The sort key is
  `position · direction`, in ascending order. `direction` is the cross product
  `face normal × plane normal`, normalized, and the face normal is the **stored** one, which
  the operator does not recompute. The sort is stable: cut vertices with equal keys keep the
  face's loop order, starting from its first corner, however many there are
  ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) has a note on sort ties). If the face has
  no corner on the plane, the first is joined to the second, the third to the fourth, and so
  on. The next item gives the general rule.

  For example, take a U on its side, with corners (−2, 0), (1, 0), (1, 1), (−1, 1), (−1, 2),
  (1, 2), (1, 3) and (−2, 3), cut at x = 0. The cut vertices are at y = 0, 1, 2 and 3. The
  seam edges run from 0 to 1 and from 2 to 3, and no edge spans the notch between y = 1 and
  y = 2. With the face's own normal, neither the first corner nor the winding changes these
  pairs. The lower prong is split off first and keeps the face's slot. Reverse the winding, and
  the stored normal with it, and the upper prong is first and keeps the slot. Reverse only the
  stored normal, and the base keeps it (§4.2).

  There is no direction to sort along when the squared length of the cross product, before it
  is normalized, is at most `1e-35`. This happens with a zero stored normal, or with one
  parallel to the plane normal. The product uses `plane_no` as given, so its length counts in
  this test. The edges are still cut, but the face stays whole. A face with only two seam
  corners never reads its normal.

  A cross product longer than about `1.84e19` passes the test, because its squared length
  overflows to infinity, but `direction` comes out as the zero vector
  ([`../BMESH.md`](../BMESH.md), *Overflow*). All the keys are then equal, so the corners stay in
  loop order and the face is split.

  Some pieces can still cross the plane or cover a notch:

  - *Equal keys.* Take the face (−2, 0), (1, 0), (1, 1), (−1, 1), (1, 1), (1, 2), (−2, 2), a
    rectangle with a slit of no width at y = 1. Cut it at x = 0, with a normal that sorts by
    ascending y. Both sides of the slit have their cut vertex at y = 1. With (−2, 0) as the
    first corner, the lower one comes first and is joined to the one at y = 0, which gives
    three faces. With the upper (−1, 1) → (1, 1) side first, as when (−1, 1) is the first
    corner, that one is joined to y = 0. The other two are then on different pieces and are not
    joined, which leaves two faces.
  - *A stored normal that does not fit the face.* If the cut vertices are on one line, as on a
    flat face, it can only keep the order, reverse it or make all the keys equal. The keys are
    equal when `direction` is perpendicular to that line. If they are not on one line, it can
    also give another order.
- **More than two seam corners, some of them on-plane before the cut.** This needs `dist > 0`
  (§3). It also happens on a convex face, for example where a short edge crosses the plane with
  both ends within `dist` of it: with corners negative, on-plane, on-plane and positive, and
  the last edge cut, there are three. Sort the seam corners as in the previous item. Some of
  them cross the plane and the others only touch it. The steps below read the face after its
  edges are cut and before its first split:

  1. A seam corner *touches* if its two neighbours on the face have the same side. An
     on-plane neighbour, a cut vertex and a corner with no side all count as the same side
     here. Otherwise it *crosses*.
  2. Take each longest run of two or more neighbouring seam corners. If the corners before and
     after the run have the same side, every corner of the run touches.
  3. Start *outside*. Go through the sorted corners, each with the one after it. If the two
     are neighbours on the face, go on to the next two. Otherwise, if the first of the two
     crosses, change between outside and inside. Then, if you are inside, split from the first
     of the two to the second.

  Make each split on the part of the face that has both corners. No two parts qualify at once,
  unless the face visits a vertex more than once (next item). If no part has both, skip the
  split and go on with the next two corners, still inside. That happens on a ring that crosses
  itself, with equal keys as in the slit above, and when a normal that does not fit the face
  changes the order.

  In the convex example, call the corners N, A, B and P and the cut vertex C, on the edge from
  P to N. A, B and C all cross. Sorted as A, B, C, the pair A–B is passed over and the split is
  from B to C. Sorted as C, B, A, it is from C to B, and B–A is passed over.

  A run that only touches can be outside or inside. Both examples are cut at x = 0:

  - *Outside.* The face (−2, 0), (1, 0), (1, 1), (−1, 1), (−1, 2), (0, 2), (0, 3), (−2, 3) has
    cut vertices at y = 0 and 1, and a run at y = 2 and 3 between negative corners. Only 0 and
    1 are joined, which gives two faces.
  - *Inside.* The face (−1, 0), (1, 0), (1, 1), (0, 1), (0, 2), (1, 2), (1, 3), (−1, 3) has cut
    vertices at y = 0 and 3, and a run at y = 1 and 2 between positive corners. 0 is joined to
    1 and 2 to 3, which gives three faces.
- **Face that visits a seam vertex more than once.** Each visit is a seam corner of its own. It
  counts towards the number of seam corners and has its own place in the sorted order, next to
  the other visits unless another corner with the same key comes between. But the steps of the
  previous item keep their marks per vertex, not per corner:

  - *Step 1.* The vertex's last corner, counting from the face's first corner, decides for all
    its visits whether it touches or crosses.
  - *Step 2.* Take the runs in loop order, starting from the first corner that is no seam
    corner. Go along each run and leave out corners until you reach one whose vertex crosses, by
    the marks set so far. Keep that corner and all the corners after it, even those whose
    vertices touch. If two or more are kept, compare the corner before the first kept one with
    the corner after the run. A corner that was left out counts as having no side, and two
    corners with no side count as the same side. If the sides are the same, every kept vertex
    now touches, at all its visits and in later runs too.
  - *Step 3.* Each visit that crosses changes between outside and inside. A vertex's place on
    the face, for the test for neighbours, is that of its last corner.

  A split runs between the first corners at its two vertices, counting from the first corner of
  the part ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3 says which corner
  is first after a split). Several parts can have both vertices. Take the first one, with the
  face itself before the new faces and those in the order they were made. If the two corners
  are neighbours on that part, skip the split and try no other part.

  For example, take V (0, 0), P (1, 1), N (−1, 1), M (−2, 0) and L (−1, −1), cut at x = 0 with
  `dist = 0.05`, and the face V, P, N, V, M, L with its own normal. P–N gets a cut vertex C, and
  the sorted corners are V, V, C. The face crosses at the first V, but the last one is between N
  and M, both negative. So V touches, and the face stays whole.

  When the first of two visits next to each other in the sorted order leaves you inside, BMesh
  splits the face from the vertex to itself. The same happens when a face with corners on both
  sides has only two seam corners and both are at one vertex. BMesh does not refuse this split.
  On the two faces tried the operator then never returned, with or without a clear: the example
  above with its first corner at the second V, and V, (1, −1), P, V, N, M. There is no result to
  match.
- **Zero plane normal.** `plane_no` counts as zero only if all three components are exactly 0
  (−0 included); there is no tolerance. The operator then reports an error and stops before
  step 1 of §6, whatever the other parameters. Nothing is cut, snapped or cleared, and both
  output lists are empty. The stored normals are still refreshed on return, as after any call
  ([`../BMESH.md`](../BMESH.md) lists the operators that do this). Symmetrize never gets here:
  its plane normal is always a unit axis ([`SYMMETRIZE.md`](SYMMETRIZE.md) §2).
- **Empty input.** With an empty `geom` nothing is cut, snapped or cleared, even if the mesh
  crosses the plane, and both lists are empty. The stored normals are refreshed all the same. An
  empty mesh stays empty.
- **Loose vertices and wire edges.** A wire edge follows the rules for an edge of a face:
  - One that crosses the plane becomes two wire edges that meet at a seam vertex.
  - One in the plane is in the seam with both its ends at `dist > 0`. At `dist = 0` it is left
    alone and is not in the seam.
  - One with an end on the plane is never cut at `dist > 0`, and that end is in the seam. At
    `dist = 0` it is left alone if its other end is negative. If the other end is positive, it is
    cut at the end on the plane, with `t` 0 or 1 (§4), which makes a wire edge of no length. The
    new vertex is in the seam and the original end is not. Both survive the clears.

  A loose vertex is not classified (§3). It is not snapped and is not in the seam, even exactly
  on the plane and whatever `dist` is. A clear removes it if it is named and passes the §4.1
  test, so one on the plane survives both.
- **`geom` names only part of the mesh.** §1 says what each kind of element does. With only
  faces named, nothing is cut, split or cleared. With only vertices named, nothing is cut, and
  the clears still work. A face that crosses the plane stays whole when it is not named, or
  when `geom` leaves out the edges that would give it two seam corners (§4.2).

---

## 8. Equivalence and testing

Two bisect-plane implementations are compatible if, for every `(geom, plane_co,
plane_no, dist, use_snap_center, clear_inner, clear_outer)` and input mesh, the
post-operator meshes are **isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)**
— the cleared side(s) gone, the kept side(s) intact, the straddling edges cut at
their crossings, the straddling faces split along the seam, the on-plane verts
snapped (if requested), and the same seam reported. The observable contract:

- **Topology** — the kept side(s) intact; one new cut vert per straddling
  named edge; the named faces split as §4.2 and §7 say, with one seam edge per split.
  The named vertices on the cleared side are gone, with every edge and face at them.
  **The `dist` regime is part of the contract** (§2.1 / §3): for a mesh with a
  pre-existing on-plane column, a small `dist > 0` keeps the column single while
  `dist = 0` duplicates the column and inscribes a degenerate zero-width seam
  face. The full count table on `straddling_strip_x` cut at `x = 0` (verified
  against the oracle):

  | mode | `dist = 0` (duplicated) | `0 < dist < 1` (single) |
  |---|---|---|
  | `clear_outer` | 8 V / 10 E / 3 F | 6 V / 7 E / 2 F |
  | `clear_inner` | 8 V / 10 E / 3 F | 6 V / 7 E / 2 F |
  | no clear | 12 V / 16 E / 5 F | 10 V / 13 E / 4 F |

  Note `clear_inner` and `clear_outer` give the *same* element counts here
  (the strip is mirror-symmetric across the plane, so the kept halves are
  congruent), but they keep **different** survivors — the actual verts differ
  by sign of `x` (§4.1's contrast scaffolds pin that with `assert_ne!`). A
  parity implementation must reproduce *both* `dist` regimes, with the
  duplication at `dist = 0` arising from the asymmetric §3 cut boundary and the
  degenerate seam face surviving both clears via the §4.1 input-vert strict-
  distance clear rule (not the §3 classification). A topology comparison pins the
  element counts on the nose.
- **Positions** — cut verts at the exact plane-crossing point along their edge
  (within the canonical quantisation epsilon, since the crossing is computed
  arithmetic); on-plane verts at signed distance 0 when `use_snap_center`, up to
  rounding, at their original position otherwise. §3.1 gives the normals for which
  the snap misses the plane.
- **Outputs** — `geom.out` and `geom_cut.out` list the same elements in the same order (§1,
  §5). A consumer welds against the seam verts (symmetrize, §5).
- **Storage** — every element is in the slot that §4.2 gives it, and the free slots are
  used again in the order that §4.2 gives. The isomorphic comparison does not see this. To
  test it, compare the elements in storage order, then make a few after the cut and compare
  where they go.
- **Attributes** — cut verts and seam-edge loops carry per-element attributes
  interpolated at the crossing parameter `t` (§4); split sub-faces inherit the
  parent face's per-face attributes. **Only pinned if the canonical form
  captures the relevant attribute kind** (per the project's canonical-coverage
  rule); a topology-only comparison pins only incidence and positions.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Straddling strip through an on-plane column, `clear_outer`, `dist = 0`
  (the column-duplication regime).** The `straddling_strip_x` fixture (a 4-quad
  strip crossing `x = 0` whose middle column lies *exactly* on the plane) cut
  with `plane_co = (0,0,0)`, `plane_no = (1,0,0)`, `dist = 0`, and `clear_outer`.
  Because the scaffold passes `dist = 0`, the on-plane column classifies negative
  (§3), the spanning edges straddle and cut at `t = 0`, and the column is
  **duplicated** with a degenerate zero-width seam face: the result is **8 V /
  10 E / 3 F** (two kept quads + the degenerate seam quad), not the 6 V / 7 E /
  2 F a `dist > 0` cut would give (§2.1). Pins the core cut + clear + seam
  composition *in the duplicate-column regime*. Scaffold:
  `bisect_plane_clear_outer_keeps_negative_half`. (A `dist > 0` companion that
  pins the single-column 6 V / 7 E / 2 F regime is the natural follow-up; see
  §8.2.)

- **Clear-side contrast (`clear_inner` keeps the positive side, `dist = 0`).**
  The same fixture and `dist = 0`, cut with `clear_inner` instead, keeping the
  positive half — likewise 8 V / 10 E / 3 F via the duplicated column. Because
  the strip is not symmetric about the plane, the two runs differ, so the pair
  pins that the clear flags select the discarded side rather than being ignored.
  Scaffold: `bisect_plane_clear_inner_keeps_positive_half` (which `assert_ne!`s
  the two).

- **No-clear inscribes the cut (both flags off, `dist = 0`).** The same fixture
  and `dist = 0` cut with neither clear flag: the plane is inscribed as a seam,
  nothing removed, so the survivor is the whole strip plus the seam — and because
  `dist = 0` duplicates the on-plane column, the result is **12 V / 16 E / 5 F**
  (the four original quads split into two pairs across the duplicated column,
  plus the degenerate seam quad), strictly more geometry than either half-clear
  run. Pins the additive (no-clear) path and contrasts the clears. Scaffold:
  `bisect_plane_no_clear_inscribes_seam`.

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
  §5 / §1 claim that every seam element survives any clear, with the exception in
  §3.1, so here the seam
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

- **On-plane column kept single (`dist > 0`, the contrast to the duplication
  regime).** The same `straddling_strip_x` fixture and `x = 0` plane, but cut
  with a small positive `dist` so the middle column falls inside the open
  on-plane band (§3) and stays *single*. With `clear_outer` the result is **6 V /
  7 E / 2 F** (the kept half sharing one on-plane column, no degenerate face) —
  strictly fewer elements than the `dist = 0` run's 8 V / 10 E / 3 F. This is the
  contrast that makes the duplication-regime pin meaningful: it asserts the
  `dist = 0` count is a real consequence of the boundary tie-break and not an
  implementation accident, and that a positive `dist` genuinely suppresses the
  duplication. Scaffold: `bisect_plane_dist_positive_keeps_on_plane_column_single`
  (which `assert_ne!`s the single-column run against the duplicated-column run on
  the same fixture and plane). See §8.2.

- **The edge cases of §7.** The arms are in `op_bisect_plane_edge_cases.rs`, and each runs
  every combination of the clears:
  - At `dist = 0` and at a `dist` above 0: a mesh on one side, a grazed vertex, a face in the
    plane, an empty `geom`, loose and wire input, and an oblique normal at three lengths, with
    the snap.
  - At a `dist` past the extent, with and without the snap.
  - At `dist` equal to the distance of two columns, which both clears keep (§2.1).
  - The snap with normals of length 1e20, 1e-22 and 1e-23, along an axis and oblique, and with one
    of 1e-23 along an axis through vertices exactly on the plane (§3.1).

  Every vertex is at an exactly representable distance or well away from the edges of the band,
  so that rounding decides nothing.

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

### 8.2 The two `dist` regimes for an on-plane column

The on-plane-column behaviour (§2.1 / §3) is the chief edge case a parity
implementation has to get right, and it is best pinned as a **contrast pair** on
the one fixture (`straddling_strip_x`, plane `x = 0`):

- **`dist = 0` duplicates the column.** The exactly-on-plane verts classify
  negative *for the cut* (§3 tie-break), the spanning edges straddle and cut at
  `t = 0`, and a duplicated column plus a degenerate zero-width seam face appear.
  Counts: `clear_outer` → 8 V / 10 E / 3 F; `clear_inner` → **also** 8 V / 10 E /
  3 F; no clear → 12 V / 16 E / 5 F. The two half-clears match in count because
  the degenerate seam face **survives both clears** — its original corners sit at
  signed distance exactly 0 (excluded by the §4.1 strict clear test) and its
  duplicate corners are post-cut verts (never deletion candidates, §4.1). The
  half-clears keep *different* survivors though (the `x`-sign of the kept columns
  differs), which the clear-side contrast scaffold pins with `assert_ne!`. This
  is the regime the core / clear-side / seam scaffolds exercise (they pass
  `dist = 0`).

- **`0 < dist < 1` keeps the column single.** The bound is the distance to the next columns,
  with a unit normal (§2.1). The on-plane verts fall inside the open
  band, the spanning edges do not straddle, nothing is cut and no face is split;
  the kept halves share the single existing column. Counts: `clear_outer` →
  6 V / 7 E / 2 F; `clear_inner` → 6 V / 7 E / 2 F; no clear → 10 V / 13 E / 4 F
  (the input unchanged plus the seam tagging). This is the regime a consumer
  reaches by passing a small positive `dist` (and the regime `symmetrize`
  operates in, §9).

The two regimes are genuinely different topology, so the contrast scaffold
(`bisect_plane_dist_positive_keeps_on_plane_column_single`) cuts the same fixture
with a small positive `dist` and `assert_ne!`s its canonical form against the
`dist = 0` run — pinning that a parity implementation reproduces the boundary
tie-break rather than always (or never) duplicating the column.

---

## 9. Relationship to neighbouring operators

- **symmetrize** ([`SYMMETRIZE.md`](SYMMETRIZE.md)) is bisect-plane's chief
  consumer: it runs bisect-plane with a single clear flag and `use_snap_center`
  set to keep one half and discover the seam (§3 there), then duplicates,
  reflects, and welds the survivor onto its mirror at the seam. Symmetrize fixes
  the plane to an origin coordinate plane; bisect-plane is the general
  arbitrary-plane primitive underneath. Symmetrize typically runs in the
  positive-`dist` regime (§8.2) — a near-plane vert is snapped onto the plane and
  its reflected clone welds onto it — so a pre-existing on-plane column stays
  single rather than being duplicated (§2.1).

- **subdivide-edges** ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md)) shares the
  edge-split (edge-make-vert) primitive bisect uses to insert crossing verts —
  bisect cuts at the plane-crossing parameter `t` rather than subdivide's evenly
  spaced midpoints, but the per-edge surgery and attribute interpolation are the
  same.

- **connect-verts** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)) is the face-split
  primitive bisect uses to split each straddling face along its two seam verts.
  Bisect's contribution is deciding *which* two verts (the crossing points) and
  *which* faces (the straddling ones); the split surgery itself is connect-verts'.

- **delete** ([`DELETE.md`](DELETE.md)) leaves the same topology in its verts context as
  bisect's half-clear on the same vertices. The clear has its own test for which vertices go
  (§4.1) and its own order (§4.2).
