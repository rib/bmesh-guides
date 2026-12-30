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
| `dist` | float | (required) | The **on-plane tolerance**: a vert whose signed plane-distance lies strictly inside the open band `(−dist, +dist)` is classified as lying *on* the plane rather than to either side (§3). The boundary is **asymmetric** — the negative test is inclusive and wins ties (§3), so a vert exactly at `−dist`, and (when `dist = 0`) a vert exactly *on* the plane, classifies to the negative side, **not** on-plane. `dist` governs (a) which pre-existing verts are treated as seam verts, (b) whether an edge is considered to cross (an edge with one on-plane endpoint does not get a new cut vert — the endpoint already *is* the crossing), and, with `use_snap_center`, (c) which near-plane verts are snapped exactly onto the plane. **`dist = 0` leaves the on-plane band empty**: nothing is classified on-plane, so a plane through a pre-existing on-plane column *duplicates* that column rather than keeping it single (§2.1 / §8.2). A caller who wants a pre-existing on-plane column treated as a single seam column passes a small positive `dist`. |
| `use_snap_center` | bool | `false` | When set, every vert classified on-plane (within `dist`) is moved so it sits **exactly** on the plane (its signed distance set to 0 by projecting it onto the plane along the normal). This straightens a near-plane vert onto the cut and is what lets a later weld be exact (it is the flag symmetrize asserts, [`SYMMETRIZE.md`](SYMMETRIZE.md) §3). Off ⇒ near-plane verts keep their original positions and are merely *classified* on-plane. Has no effect on topology, only on the on-plane verts' positions. |
| `clear_inner` | bool | `false` | When set, the geometry on the **negative** side of the plane is removed after the cut. The clear is **not** keyed to the §3 cut classification — it is a separate, `dist`-offset, **strict** signed-distance test run over the **original input verts only** (§4.1): an input vert is removed when its signed distance to the `+dist`-shifted plane is `< 0`. At `dist = 0` this is the strict test `signed_dist < 0`, so an original vert sitting *exactly* on the plane (`signed_dist == 0`) is **not** removed — it survives `clear_inner` even though §3 would classify it `Negative` for cut purposes. Verts created *during* the cut (crossing verts, duplicate-column copies) are never deletion candidates: they are not in the input set the clear iterates (§4.1). |
| `clear_outer` | bool | `false` | When set, the geometry on the **positive** side of the plane is removed after the cut. Symmetric to `clear_inner`: a strict signed-distance test over the original input verts only, removing an input vert whose signed distance to the `−dist`-shifted plane is `> 0` (§4.1). At `dist = 0` this is `signed_dist > 0`, so an original on-plane vert (`signed_dist == 0`) survives `clear_outer` too. Symmetrize sets exactly one of `clear_inner` / `clear_outer` to keep one half ([`SYMMETRIZE.md`](SYMMETRIZE.md) §3). |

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

**Regime A — `dist > 0` (the column is classified on-plane).** Verts 2 and 7
fall inside the open band, so they are seam verts; the edges from them to the
positive column (`{2,3}`, `{7,8}`) do **not** straddle (one endpoint is
on-plane), so nothing is cut and no face is split. After `clear_outer` the kept
half is just the `x ≤ 0` columns sharing the single on-plane column:

```
   after bisect, dist > 0 (positive side cleared; the on-plane column stays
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
         |         |         | ||      the cut inserts coincident copies 2', 7'
         0 ------- 1 ------- 2  2'     and a zero-width quad {2, 2', 7', 7}.
                             ^^^^
                  seam: two coincident columns + degenerate face
```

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

The reported seam (`geom_cut.out`) is the on-plane crossing verts plus their
connecting edge in every case.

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

The cut begins by classifying every tagged vert by its **signed plane
distance**:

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
and is itself a seam edge. An edge with both endpoints on the *same* side does
not cross and is left whole. **Both of those "on-plane" cases require an
endpoint to be classified on-plane, which only happens when `dist > 0` (§3).**

**The `t = 0` coincident-cut and column duplication (`dist = 0`).** When one
endpoint sits *exactly* on the plane but is classified to a side rather than
on-plane — which is what happens at `dist = 0` to a pre-existing on-plane vert
(§3, the boundary tie-break) — the edge from it to a vert on the opposite side
*does* straddle, and is cut. The crossing parameter is `t = dₐ / (dₐ − d_b)`;
with `dₐ = 0` at the on-plane endpoint this is `t = 0`, so the inserted vert
lands **coincident** with that endpoint. The edge-split therefore manufactures a
fresh vert at the same position as the existing one, splitting the column into
two coincident copies and physically separating the two sides along it. This is
the mechanism behind §2.1's duplicated-column / degenerate-seam-face result —
the cut is not aware the new vert is coincident; it simply splits every
straddling edge, and a straddling edge with a `t = 0` (or `t = 1`) crossing
produces a coincident duplicate.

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

After the cut, every tagged face lies wholly on one side. The clear flags then
remove geometry on the selected side. **The clear has its own deletion rule,
distinct from the §3 cut classification.** The cut classification (§3) decides
which edges straddle and get cut; the clear decides which *original input verts*
to kill, and it does so by a **fresh, strict, `dist`-offset signed-distance
test over the input vert set** — not by re-reading the §3 `Side` of each vert.
Conflating the two is the trap: the §3 boundary is asymmetric and assigns an
exactly-on-plane vert to `Negative`, but the clear's test is symmetric-strict
and keeps it.

The clear rule, precisely:

- **`clear_outer`** kills an **original input vert** `v` when its signed
  distance to the plane shifted *toward the negative side by `dist`* is strictly
  positive — i.e. `signed_dist(v) − dist > 0`, equivalently `signed_dist(v) >
  dist`. (The shift makes a vert that is merely *within* `dist` of the plane on
  the positive side survive, matching the on-plane tolerance.)
- **`clear_inner`** kills an **original input vert** `v` when `signed_dist(v) +
  dist < 0`, equivalently `signed_dist(v) < −dist`.
- Both set kills both, leaving only what lies on (or within `dist` of) the plane.
- Neither set keeps the whole cut mesh (the plane is inscribed as a new edge
  loop; nothing is removed).

```rust
// Conceptual. The clear iterates ONLY the verts that were in the input `geom`
// set — NOT the verts created during the cut. Both tests are STRICT (`>` / `<`)
// and `dist`-shifted; this is a fresh distance test, not the §3 classification.
fn clear_verts(input_verts: &[VertRef], plane_co: Vec3, plane_no: Vec3,
               dist: f32, clear_inner: bool, clear_outer: bool) {
    for &v in input_verts {
        let s = (position_of(v) - plane_co).dot(plane_no); // signed distance, §3 math
        let kill = (clear_outer && s - dist > 0.0)   // strictly positive side
                || (clear_inner && s + dist < 0.0);  // strictly negative side
        if kill { kill_vert(v); }                    // sweeps its now-loose edges/faces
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

The clear itself is a geometry removal in the spirit of
[`DELETE.md`](DELETE.md): killing a vert sweeps the edges and faces that lose all
their support. **The seam (the on-plane verts and edges) always survives both
clears** — the new cut verts are post-cut (consequence 2) and any pre-existing
on-plane verts sit at signed distance within `dist` (consequence 1) — so
`geom_cut.out` is always a subset of `geom.out` (§1) no matter which side is
cleared.

A pre-existing edge both of whose endpoints are killed is swept with them; a
seam edge (both endpoints surviving on the plane) survives; a split edge with
one surviving endpoint and one killed endpoint is swept along with the killed
endpoint.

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

The seam is reported the same way in both `dist` regimes (§3). With `dist > 0`
and a pre-existing on-plane column, the seam verts are those classified on-plane
plus any genuine crossing verts. With `dist = 0` and a duplicated column (§2.1),
the original column is negative-side geometry and is *not* in the seam; the seam
is the freshly inserted coincident crossing verts (each set on-plane at
construction) plus the seam edge between them. Either way the operator reports
the seam off the post-cut on-plane classification, so a consumer reads
`geom_cut.out` directly rather than recomputing it.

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
    //    new vert is classified OnPlane and joins the seam. An edge straddles
    //    when its endpoints are on opposite sides per the §3 classification —
    //    note that at dist == 0 a pre-existing on-plane vert counts as Negative,
    //    so an edge from it to a Positive vert straddles and is cut at t == 0,
    //    inserting a vert COINCIDENT with the on-plane endpoint (§2.1 / §4).
    //    That coincident split is what duplicates an on-plane column at dist 0;
    //    nothing here special-cases it.
    for e in tagged_edges(mesh, &params.geom).filter(|e| straddles(e)) {
        let cut = crossing_point(pos_a(e), pos_b(e), params.plane_co, n);
        let v_new = edge_split(mesh, e, cut); // edge-make-vert at the crossing
        v_new.side = OnPlane;
    }

    // 4. Split every straddling tagged face along the new seam edge (§4),
    //    so no face crosses the plane afterward.
    //    The split's ONLY refusal is topological — its two targets already
    //    adjacent corners (RADIAL_EDGE_STRUCTURE.md §8.3) — and that cannot
    //    happen here. Each seam vert was inserted by step 3 strictly INSIDE a
    //    distinct straddling edge of `f`, so on `f`'s loop cycle each is
    //    flanked on both sides by original corners of `f`; two of them are
    //    therefore always separated by at least one such corner. This holds
    //    even in the dist == 0 coincident case above: the inserted vert is
    //    coincident with an on-plane endpoint *in space*, but it is still a
    //    separate corner in the cycle, and the refusal test is topological,
    //    not geometric. So the split succeeds — it just yields a zero-length
    //    seam edge. The unwrap asserts the invariant; it is not a failure path.
    for f in tagged_faces(mesh, &params.geom).filter(|f| straddles(f)) {
        let (s0, s1) = the_two_seam_verts_on(f);
        // connect-verts across the face interior
        face_split(mesh, f, s0, s1).expect("seam verts are never adjacent corners");
    }

    // 5. Clear the selected side(s) (§4.1). NOTE: the clear does NOT re-read the
    //    §3 `Side` of each vert. It runs a fresh, strict, `dist`-shifted
    //    signed-distance test over the ORIGINAL INPUT verts only (the verts named
    //    in `geom`, captured before steps 3-4 created any new verts). Verts made
    //    during the cut, and original verts at signed distance within `dist`
    //    (including exactly on the plane at `dist = 0`), are never killed — which
    //    is why an on-plane column at `dist = 0` survives BOTH clears (§4.1).
    let input_verts = params.geom_input_verts; // snapshot taken before step 3
    clear_verts(input_verts, params.plane_co, n, params.dist,
                params.clear_inner, params.clear_outer);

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
- **Plane grazing a vert only (`dist > 0`).** A face with one corner classified
  on-plane and the rest on one side is not split (its only seam contact is that
  single corner). The on-plane corner is a seam vert; no new vert is created.
  *This requires `dist > 0`* — at `dist = 0` an exactly-on-plane corner
  classifies to a side (§3), so a face spanning it and the far side straddles and
  is split.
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
- **Face lying entirely in the plane.** With `dist > 0` all corners are
  *classified* on-plane: the whole face is a seam element, not split, and
  survives both clears — a flat patch in the plane is left intact. At `dist = 0`
  the corners classify to the negative side *for the cut* (so the face is not a
  seam element and contributes no seam edge), but it is **not** treated as
  negative-side geometry by the clear: all its corners sit at signed distance
  exactly 0, which the §4.1 strict clear test excludes, so the face still
  survives both clears. (No straddling edge exists either, since every corner is
  on the same — negative — side, so nothing is cut and the face is untouched.)
- **`dist` larger than the geometry's extent.** Every vert is on-plane; nothing
  straddles, nothing is cut, and with `use_snap_center` the whole mesh flattens
  onto the plane. Both clears keep everything (all on-plane). The upper-bound
  degenerate case.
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
- **Non-convex face crossing the plane more than twice.** A concave face whose
  boundary crosses the plane in more than one pair of edges yields more than two
  crossing verts; it is split into more than two pieces along multiple seam
  edges (one seam edge per crossing pair). The post-cut invariant still holds:
  no resulting sub-face crosses the plane. To pair the crossings the operator
  sorts them by ascending `position · direction`, where `direction` is the cross
  product `face normal × plane normal`, normalized, and the face normal is the
  **stored** one; it does not recompute it. Crossings with equal keys keep the face's
  loop order, starting from its first loop. If the face has no corner on the plane,
  the operator then joins the first crossing to the second, the third to the fourth,
  and so on. When that cross product is zero (a zero stored normal, or one parallel
  to the plane normal) the operator has no usable sort direction and leaves the face
  uncut, so the invariant fails for that face. Faces with exactly two crossings never
  read the normal.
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
  **The `dist` regime is part of the contract** (§2.1 / §3): for a mesh with a
  pre-existing on-plane column, `dist > 0` keeps the column single while
  `dist = 0` duplicates the column and inscribes a degenerate zero-width seam
  face. The full count table on `straddling_strip_x` cut at `x = 0` (verified
  against the oracle):

  | mode | `dist = 0` (duplicated) | `dist > 0` (single) |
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

- **`dist > 0` keeps the column single.** The on-plane verts fall inside the open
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

- **delete** ([`DELETE.md`](DELETE.md)) is bisect's half-clear: removing the
  faces on the cleared side and sweeping the geometry that becomes loose.
  Bisect's contribution is the per-side classification that decides the
  delete set; the removal is delete's.
