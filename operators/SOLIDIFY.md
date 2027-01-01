# Solidify face region

This document describes the **solidify face region** operation: the tool that
takes a selected sheet of faces and turns it into a thick, two-sided shell. The
selected region stays in place as one surface of the shell, a fresh duplicate of
it becomes the other surface, a ring of side walls closes the gap around the
region's open boundary, and the duplicate is then pushed away from the original
by a user-supplied thickness so the two surfaces no longer coincide. For a
positive thickness the duplicate moves to the side *opposite* the way the input
faces originally faced (see §5.4 for the sign convention and why the phase-1
flip fixes the reference direction).

Solidify is, structurally, **region extrude wearing a trench-coat** — it is
built entirely on top of [`EXTRUDE.md`](EXTRUDE.md)'s region extrude
(specifically its `use_keep_orig = true` path, §11.2 there) plus a normal
estimate and a per-vertex offset. It introduces *no new topology surgery of its
own*: every vert, edge, and face it creates is created by the region-extrude
sub-operator it invokes. What solidify adds on top is purely **positional** —
a high-quality smoothed normal per region vertex and a thickness offset along
that normal — together with one preparatory **winding flip** of the input
faces.

Contrast with extrude proper: a plain region extrude lifts a duplicate off the
surface and *leaves the duplicate at the same position* for the caller to
translate; solidify does the lift *and* performs the displacement itself, along
a smoothed per-vertex normal rather than a single caller-chosen direction. The
displacement is what makes a solidified sphere-cap into a bowl with a wall of
constant thickness rather than a flat translation of the cap.

---

## 1. Parameters

Solidify exposes a deliberately small surface:

| Parameter | Type | Meaning |
|---|---|---|
| `geom` | mixed element set | The selection — the face region to solidify, passed unchanged to the reverse-faces and region-extrude sub-operators. Region extrude duplicates each named face with the faces' own edges and verts whether or not they are named ([`EXTRUDE.md`](EXTRUDE.md) §3.1). Solidify runs it with `use_keep_orig = true`, which skips the delete decision, so naming the edges and verts of the named faces changes only the order of the copies (§3.1). Any other edge or vert in `geom` is copied too (§7.6). |
| `thickness` | float | The signed shell thickness. The duplicate surface is displaced this far along the smoothed per-vertex normal. Because the duplicate's normals point *opposite* the input faces' original facing direction (the phase-1 flip, see §6), a **positive** thickness pushes the duplicate to the side the input faces' backs were on; a negative thickness pushes it the way the input faces originally faced. See §5.4. |

The output is a single mixed element buffer, `geom.out`: the copied verts, then the
copied edges, then the copied faces, each kind in the storage order of the copies. The
copies of loose edges and isolated verts (§7.6) are in their place among the others. This
is region extrude's own output ([`EXTRUDE.md`](EXTRUDE.md) §12), so it has no wall, no
vertical edge, no wire to an isolated vert and no original. A caller finds those by walking
the topology.

There is intentionally **no** even-offset mode toggle, rim on/off or rim-only
toggle, or per-vertex thickness-weight slot at this layer — those are
richer-modifier features that this kernel operator does not carry. See §8 for
why those axes sit on the solidify *modifier*, not on this two-slot BMOP, and
are therefore deliberately excluded.

---

## 2. The structural picture

Take a region, such as an isolated quad, and run solidify with a positive
thickness. Seen edge-on, the quad becomes a closed slab:

```
   before                       after

          ↑                            ↑
   a ─────────── b              a ─────────── b     kept shell, in place,
                                │             │     facing as before (↑)
                                │             │
                                │             │     walls, joining each rim
                                │             │     edge to its copy
                                │             │
                                a'─────────── b'    duplicate shell, `thickness`
                                       ↓            below, facing away (↓)
```

`a` and `b` each stand for one side of the quad, seen end-on. The lines `a`–`a'` and
`b`–`b'` are the walls on those two sides. The other two walls lie in front of and
behind the slab and fill the outline.

Above, the original region's faces point upward; a positive thickness pushes
the duplicate *downward*, to the side the original faces' backs were on. The
result has these parts:

- **Kept shell** — the original input faces. These stay at their original
  positions. (Their winding is flipped once by the phase-1 reverse and then
  flipped back by extrude's kept-original handling, so they end up at their
  *original* orientation — see §6.1.)
- **Duplicate shell** — a fresh duplicate of the region, displaced along the smoothed
  per-vertex normals by `thickness` (§5). `geom.out` holds this shell and the copies of
  any loose elements (§7.6). For a positive thickness the shell lands on the side
  opposite the original facing direction (§5.4).
- **Side walls** — one quad per region-boundary edge, stitched between the
  original boundary and the duplicate boundary, exactly as region extrude
  builds them ([`EXTRUDE.md`](EXTRUDE.md) §4). These ring the open rim of the
  region, closing the volume around its edge.
- **Vertical edges** — the walls' left/right sides, one per boundary vert,
  shared between adjacent walls ([`EXTRUDE.md`](EXTRUDE.md) §4.5).

Because solidify runs region extrude with `use_keep_orig = true`, the original
region is **never deleted** — it is the kept shell. This is the canonical
use of `use_keep_orig` (see [`EXTRUDE.md`](EXTRUDE.md) §6, §11.2): the original
and the duplicate both persist, joined around their shared boundary by the
walls.

For a *closed* input region (a shell with no open boundary — e.g. all six faces
of a cube), there are no boundary edges and hence **no walls**: solidify
produces a kept cube and a duplicate cube, the duplicate offset by thickness
along the smoothed normals (inward for a positive thickness on an
outward-facing cube), with nothing between them along the (non-existent) rim.
See §7.3.

---

## 3. The phases

Solidify runs four phases in order. The first three are *exactly* a
parameter-fixed region extrude plus a flip; the fourth is the only genuinely
new code.

1. **Flip the input faces.** Reverse the winding of every input face so its
   normal points the opposite way. This is the *reverse-faces* sub-operator
   applied to the `geom` faces (§6.1, §6.2).
2. **Region-extrude with `use_keep_orig = true`.** Run the region-extrude
   sub-operator on `geom`, keeping the originals. This duplicates the region,
   builds the side walls around the boundary, and leaves both copies in place
   ([`EXTRUDE.md`](EXTRUDE.md) §§3–6). `use_keep_orig` skips the delete
   pass (step 4, [`EXTRUDE.md`](EXTRUDE.md) §6), so the kept-original flip
   (step 5, [`EXTRUDE.md`](EXTRUDE.md) §6.1) still runs, before the walls are
   built. The duplicate (duplicate-shell) geometry comes back in the
   sub-operator's `geom.out`.
3. **Mark the duplicate region and estimate normals.** Flag the duplicate
   faces (the extrude output) as the *solidify region*, then compute a
   high-quality smoothed vertex normal for every vertex of that region
   (§4).
4. **Apply thickness.** Push every marked duplicate vertex along its smoothed
   normal by a per-vertex magnitude derived from `thickness` and the local
   shell geometry (§5).

The phase order is load-bearing in two ways. First, the input faces must be
flipped *before* the extrude, because extrude's kept-original flip
([`EXTRUDE.md`](EXTRUDE.md) §6.1) and the wall winding both read the input
faces' orientation. Second, the normal
estimate and the thickness push operate on the *duplicate* region (the extrude
output), not on the original input — the original stays put as the kept shell;
only the duplicate moves.

### 3.1 The order of the copies

Region extrude gets `geom` as the caller gave it, after the flip, and copies it by
[`DUPLICATE.md`](DUPLICATE.md) §3: the named verts, then the named edges, then the named
faces, each kind in storage order whatever order the caller used. Each element first makes
the copies it still lacks. The three common calls differ only in what is already copied when
the faces come up:

- **Faces alone.** The verts and edges are copied face by face. The flip keeps a face's
  first corner and reverses its direction, so a face `a b c d` is copied as `a d c b`. Its
  new verts are made as `a' d' c' b'` and its new edges as `a'd'`, `d'c'`, `c'b'`, `b'a'`.
  What an earlier face made is skipped. These names give the order only. Each copied edge
  stores its ends as its source does: if the source is stored `(a, b)`, the copy is
  `(a', b')`, whichever way the face runs.
- **Faces with their edges and verts.** All verts are copied in storage order, then all
  edges in storage order, then the faces.
- **Loose edges or isolated verts as well.** They are copied in their place among the named
  verts and edges, so before anything that only a face brings in. An end of a loose edge
  that has no copy yet is copied just before the edge, the edge's first vert before its
  second.

In all three, the copied faces are made in the storage order of the named faces. The copy
of `a b c d` is `a' d' c' b'`, from its first corner `a'`. The original ends as `a b c d`
again, because extrude flips it back.

Each copy takes the next free slot of its kind, so in a mesh with free slots the storage
order can differ from the order of making ([`../BMESH.md`](../BMESH.md) §3). Every copy is made
before the first wall. Among the walls, the verticals and the wires to isolated verts, which
one is in which slot is not fixed ([`EXTRUDE.md`](EXTRUDE.md) §14).

---

## 4. The smoothed region normal

Phase 3 computes, for every vertex of the duplicated region, a single smoothed
unit normal that the thickness push (§5) will displace it along. The goal is a
normal that produces *even wall thickness*: a vertex sitting in a concave or
convex fold should move in a direction that keeps the offset surface parallel
to the original, not merely along the average of its incident face normals.

The estimate is built **only from the marked region** — faces, edges, and
verts outside the solidified region contribute nothing, even if they are
topologically adjacent. The construction:

### 4.1 Tag the region and find non-manifold edges

Walk the marked faces; for each, mark its edges and verts as region-members,
and count, *per edge*, how many marked faces use it. After the pass:

- An edge used by exactly **2** marked faces is a **manifold interior** edge of
  the region — it has two well-defined incident region faces.
- An edge used by exactly **1** marked face is a **region-boundary** edge —
  the open rim. It has only one region face.
- An edge used by **3 or more** marked faces is **non-manifold with respect to the
  region**, as at a region T-junction.

A marked edge has at least one marked face, so a count of zero does not occur.

A vert of a marked face is **region-non-manifold** if it is on an edge of the last kind, or
if it is non-manifold in the whole mesh as the extrude left it. Count every face there,
walls included. The vert is non-manifold if any of these holds:

- it is on an edge that has no face;
- it is on an edge that has more than two faces;
- it is on more than two edges that have exactly one face;
- its faces form more than one fan. A fan is the set of faces reached from one another by
  crossing shared edges at the vert.

A region-non-manifold vert gets a fallback normal (§4.4) instead of the smoothed estimate.

After this extrude the first and third conditions never decide alone. Every edge at the
copy of a region vert has a face, and more than two edges with one face need more than two
walls on the vertical.

The fan test decides where two closed shells share one vert: each edge there has two faces,
but each shell is a fan of its own. It also decides where a closed shell shares a vert with
the rim of an open patch, and where a loose edge is named at a vert that is not on the
region's rim (§7.6). The face count decides where the vertical has more than two walls. Two
open patches that share only a vert put four walls on it, and a patch with a loose edge at a
rim vert puts three.

### 4.2 Accumulate per-edge angle-weighted normals

For every manifold or boundary region edge, contribute an *edge normal* into
both of its endpoints' accumulators:

- **Manifold interior edge** (two region faces `f1`, `f2`): let `theta` be the
  angle between the two faces' unit normals. The edge normal is the sum of the
  two face normals, **renormalised to length `theta`** — i.e. the bisector
  direction scaled by the dihedral angle, so that sharper folds (larger
  `theta`) weigh more heavily into the endpoints than near-flat joins. The scaling
  is one factor, `sum * (theta / len)` with `len` the length of the sum, and the
  sum becomes the zero vector when its squared length is at most `1.0e-35`
  ([`BMESH.md`](../BMESH.md) §11.1.4). If `theta` is zero (the two faces are exactly
  coplanar and co-oriented, or both have a zero normal), the edge contributes
  **nothing** to either
  endpoint's accumulator, **and both endpoints are flagged as
  coplanar-edge endpoints**. This per-vertex flag is load-bearing: it is the
  single discriminator that later gates fallback-2 (§4.3, §4.4). Every vertex
  starts *un-flagged*; the flag is *set* on the two endpoints of every
  exactly-coplanar interior edge, and no later step of the call clears it. (This is
  the exact inverse of a "did this vertex receive a contribution?" tally —
  do not conflate the two; see the note in §4.4.)

  `theta` is read from the chord between the two stored normals, the measure of
  [`INSET.md`](INSET.md) §8.2.3 with `a = f1.normal` and `b = f2.normal`. It is
  not the approximate arccos of [`BMESH.md`](../BMESH.md) §11.2.2. The chord is
  zero for identical normals and non-zero for normals a few units in the last
  place apart, where a rounded dot product can get either case wrong. A face with
  no area has a zero normal, so `theta` is `π/3` (60°) against any other face, and
  `0` between two such faces.

- **Boundary edge** (one region face `f1`): there is no second face to bisect
  against, so the edge normal is simply `f1`'s normal scaled by a fixed weight
  of `π/2` (90°). This treats an open rim edge as if it met a neighbour at a
  right angle — a deliberate, fixed heuristic, not a measured angle.

Each endpoint vertex accumulates the sum of its incident region edges' edge
normals.

**The flag is visible after the call.** BMesh stores it in the verts' general-purpose tag,
with the opposite sense: a *clear* tag means a coplanar-edge endpoint. It tags every vert of
the mesh first, in the region or not, then clears both ends of each region edge that has
exactly two marked faces with `theta` equal to zero. It does not restore the caller's tags.
The edge test does not look at §4.1's vert flag, so a region-non-manifold vert can be cleared
too. After the call:

- every original vert is tagged, and so is every vert outside the region;
- a copy is clear if it is on a copied edge with exactly two copied faces whose stored
  normals are equal, and tagged otherwise. So the copy of an isolated vert is tagged, and so
  is the copy of a loose edge's end that is clear of the region;
- with no face in `geom`, even with `geom` empty, every vert is tagged.

For a flat 2×2 block of quads, the copies of the centre vert and of the four side midpoints
are clear and those of the four corners are tagged. A cube, or two quads folded along their
shared edge, leaves every vert tagged.

Solidify does not write the tags of edges and faces. They are as region extrude leaves them:
a copy takes its source's tag, a wall takes that of its source face, or is clear if it has
none, and verticals and wires are clear ([`EXTRUDE.md`](EXTRUDE.md) §3.4, §4.3, §4.4).

### 4.3 Normalise

After all edges have contributed, each region vertex's accumulator holds a
direction (sum of angle-weighted edge normals). Normalising it to unit length
gives the smoothed region normal. Two corrections apply:

- A region vertex whose accumulator **normalises to zero** is resolved by the
  coplanar-edge flag from §4.2 — and this gate is easy to get backwards:

  - If the vertex **was** flagged a coplanar-edge endpoint (its accumulator
    reached zero *because* one or more incident interior edges were exactly
    coplanar and contributed nothing), fall back to the normal of any one
    marked face around the vertex (§4.4 fallback 2). This is the ordinary
    totally-flat interior patch — all its region faces share one normal, so any
    of them serves.
  - If the vertex was **not** flagged (its accumulator reached zero some *other*
    way — only reachable when non-vanishing contributions exactly cancel, e.g.
    an anti-parallel/degenerate configuration), it keeps the **zero normal** and
    receives **no offset**: §5.3's `thickness · 0` leaves it coincident with the
    kept shell. The operator does **not** substitute a face normal here.

  The gate is thus "zero accumulator **and** coplanar-flagged ⇒ fallback-2;
  zero accumulator **and** not coplanar-flagged ⇒ no offset". Applying
  fallback-2 to *every* zero-accumulator vertex is **wider** than the contract
  (it would offset the second case, which must stay put). The two gatings
  coincide on all non-degenerate inputs — see the gate-coincidence note in §4.4
  for why — so the over-wide form is observationally correct on every buildable
  region, but the narrow gate is the faithful statement.
- A region-non-manifold vertex (§4.1) ignores the accumulated estimate
  entirely and takes the ordinary angle-weighted geometric vertex normal over
  its *post-extrude* incident faces — duplicate region faces **and** walls
  (§4.4 fallback 1). The load-bearing subtlety is that this normal reads each
  face's **stored** normal (not a freshly recomputed one), and the walls carry
  a *kept-neighbour-inherited* stored normal that is the negation of the
  paired duplicate face's normal — so on a symmetric fan the two cancel and
  the vertex gets no offset (§4.4, §7.4).

### 4.4 Fallbacks

Two distinct fallbacks exist and must not be confused:

1. **Region-non-manifold vertex** → the *standard* per-vertex normal computed
   over the vertex's incident faces (the angle-weighted vertex normal from
   [`BMESH.md`](../BMESH.md) §11 — angle-weighted, *not* area-weighted). The
   smoothed estimate is not reliable across a non-manifold fan, so the operator
   backs off to the plain normal. This is the single-vertex refresh of
   [`BMESH.md`](../BMESH.md) §11.2.5: it weighs each corner by the approximate
   arccos of §11.2.2 there, not by the chord measure of §4.2 and §5.2, and leaves
   the zero vector when the sum cancels.

   Three details of this fallback are load-bearing and easy to get wrong.
   The first two were the cause of a falsified earlier description; read them
   together with the worked numbers in §7.4.

   - **The incidence set is the *post-extrude* mesh, not the input region.**
     This fallback runs *after* phase 2 has duplicated the region and built the
     walls. The vertex it runs on is a **duplicate** vertex, and the plain
     normal accumulates over *every* face incident to that duplicate vertex in
     the mesh as it stands then — the duplicate region faces **and the
     side-wall faces** stitched around the rim at that vertex. It is **not**
     restricted to the marked region (unlike the smoothed estimate of §4.2,
     which *is* region-only), and it is **not** the normal of the original
     input vertex. An implementation that computes this fallback over only the
     marked region faces, or over the original input vertex's faces, will
     diverge — the walls are part of the accumulation and they are precisely
     what makes a symmetric fan cancel (see the next two points).

   - **The accumulation reads each face's *stored* normal, and the walls'
     stored normal is the negation of the wing they pair with.** Each
     per-corner contribution is `stored_face_normal · corner_angle`, summed
     over the duplicate vertex's incident faces, then normalised. The
     *corner angle* is measured from vertex positions, but the *direction*
     of each contribution is the face's **stored** normal, **not** a freshly
     recomputed geometric one. The wall has no geometric normal of its own
     (it is a zero-area quad at this pre-offset moment); its stored normal
     is the one it copied from the kept wing across its base edge, after
     extrude's flip ([`EXTRUDE.md`](EXTRUDE.md) §4.7). The corner-angle
     measurement on such a degenerate wall is itself special — see §7.4
     for the exact degenerate-edge rule (a zero-length corner edge
     contributes a fixed `π/2`). With `n_i` the normal of wing `i` as the
     caller built it, before solidify's flip:

     - Solidify's flip (step 1) turns each input wing to `−n_i`. Region
       extrude then copies `−n_i` onto each duplicate wing. Before building
       any wall, extrude flips the kept wings back to `+n_i`
       ([`EXTRUDE.md`](EXTRUDE.md) §3, §6.1).
     - A wall on a rim edge whose only face is the kept wing copies that wing's
       stored normal as it is built, so it carries `+n_i`
       ([`EXTRUDE.md`](EXTRUDE.md) §4.7). Wall and kept wing agree; the
       duplicate wing carries the opposite normal. If the edge has other faces,
       [`EXTRUDE.md`](EXTRUDE.md) §4.3 says which one is the source. A wall with
       no source face has a zero normal (§7.6).

     So for every such rim edge at the non-manifold vertex there is a (duplicate
     wing, wall) pair whose stored normals are exactly opposite. This is the
     real cancelling structure — *not* "two coplanar wings cancel each other"
     (they do not: two coplanar region faces meeting at a shared spine carry
     the *same* stored normal and reinforce), and *not* any geometric normal of
     the walls (which are degenerate zero-area quads at this point and have no
     meaningful geometric normal of their own — only the inherited stored one).

   - **The normalised sum can be zero, and then the vertex does not move.**
     At the spine verts of the two T-junction fixtures of §7.4, every (duplicate wing,
     paired wall) pair carries exactly opposite stored normals (`−n_i` and `+n_i`) under
     equal weights of `π/2`. Each wall has a zero-length vertical there, which always
     gives `π/2`. Each wing meets the spine at a right angle, which is a property of the
     fixtures. Measure the wing's angle; do not assume it. So the exact sum is zero on
     these fixtures. The fallback normal is then (mathematically) zero, and the
     thickness pass (§5.3) displaces the vertex along a zero direction: it stays put,
     **coincident with the kept shell, receiving no offset at all**. This is not a
     special-cased guard; it is the ordinary consequence of multiplying `thickness` by a
     zero normal.

     The subtle part — and the thing the earlier description got wrong — is
     that **an asymmetric fan does *not* offset because of unequal weights.**
     The weights are equal (`π/2`) on a symmetric *and* an asymmetric fan
     alike, and the (wing, wall) pairs cancel exactly in both. What differs
     is purely **floating-point round-off** of the accumulation: a symmetric
     fan's contributions are axis-aligned unit vectors whose `f32` sum is
     *bit-exactly* zero (so the normalise hits its zero-guard and the vertex
     does not move), whereas an asymmetric fan's contributions have
     non-dyadic components whose `f32` sum leaves a tiny non-zero residual
     (a few ULPs) that is still **above** the normalise routine's
     lower-magnitude cutoff — so it normalises to a unit vector pointing in
     a round-off-determined direction, and the vertex offsets along it. The
     residual is *not* a geometric signal; it is the order-dependent
     rounding of a sum that is zero in exact arithmetic. See §7.4 for the
     worked numbers on both fixtures.
2. **Coplanar-flagged region vertex whose estimate cancelled to zero** → the
   normal of an arbitrary single marked face incident to the vertex. This is
   **narrowly gated**: it fires only for a vertex that (a) is flagged a
   coplanar-edge endpoint in §4.2 *and* (b) whose accumulator normalised to
   zero. It handles the exceptional totally-flat interior patch where the
   angle-weighted sum vanishes; there every incident region face shares one
   normal, so any of them is as good as any other. A zero-accumulator vertex
   that was *not* coplanar-flagged does **not** reach this fallback (§4.3): it
   keeps a zero normal and does not move.

The two fallbacks are gated differently — fallback 1 on region-non-manifoldness
(§4.1), fallback 2 on the conjunction *(zero-length estimate **and**
coplanar-edge flag)* — and a faithful implementation must apply each only in its
own case. Note the flag, not the mere absence of contributions, is the gate:
a vertex may be coplanar-flagged yet still have a non-zero accumulator (some
incident edges coplanar, others folded), in which case neither fallback fires
and the accumulated estimate stands.

**The `!had_contribution` trap.** A tempting but *wrong* implementation gates
fallback-2 on "did this vertex receive no edge contribution at all?" That
tally (call it `had_contribution`) is **not** the coplanar-edge flag. `!had_contribution`
is the strict *subset* of coplanar-flagged verts whose incident region edges
were *all* coplanar; it misses a vertex that has both a coplanar interior edge
(which flags it and gates fallback-2) and a boundary or folded edge (which
contributes). Track the flag from §4.2 directly — a boolean set on the two
endpoints of each exactly-coplanar interior edge — not a contribution tally.

### Gate-coincidence: why the narrow gate and "always fallback-2" agree

The narrow fallback-2 gate (§4.3) and the over-wide "any zero-accumulator marked
vertex ⇒ fallback-2" produce **identical** offsets on every non-degenerate
input, because the only way a *manifold, marked* vertex's accumulator reaches
exactly zero is the coplanar case that flags it:

- If a vertex has **any** boundary edge or **any** folded (non-coplanar)
  interior edge, that edge contributes a non-zero vector. For the total to
  vanish, non-zero contributions must *exactly* cancel — which, on a real
  (non-self-coincident) surface, cannot happen at a manifold vertex: two faces
  meeting at a vertex with exactly opposite normals must share an edge and be
  coplanar-overlapping (degenerate), or the vertex is non-manifold (and then
  takes fallback 1, not 2). So a non-degenerate manifold vertex with a
  contributing edge has a **non-zero** accumulator and never reaches either
  branch.
- The remaining way to reach a zero accumulator is a vertex whose incident
  region edges are **all** exactly-coplanar interior edges — a fully-flat
  interior patch. Every such edge flags the vertex, so it is coplanar-flagged;
  both gatings therefore choose fallback-2, and because all its region faces are
  mutually coplanar they share one normal, so the *arbitrary-face* choice inside
  fallback-2 is immaterial too.

Hence the two gatings differ **only** on a geometrically degenerate,
self-coincident anti-parallel configuration (e.g. two identical faces of
opposite winding sharing all their edges — a zero-volume "pillow"): there every
edge is anti-parallel (dihedral `π`, so it contributes zero yet is *not*
coplanar-co-oriented and does *not* flag its endpoints), each vertex reaches a
zero accumulator while un-flagged, and the narrow gate correctly leaves it
un-offset (coincident with the kept shell) whereas the over-wide form would
offset it. That degenerate shape is not a legitimate solidify input — it is
called out only to state the precise boundary of the equivalence. On every
buildable region (flat patch, curved fold, closed shell, non-manifold fan) the
two gatings are indistinguishable.

---

## 5. Applying thickness

Phase 4 displaces each marked duplicate vertex along its §4 smoothed normal.
The displacement magnitude is **not** a flat `thickness` — it is `thickness`
scaled by a per-vertex **shell factor** that compensates for the angle between
the vertex's smoothed normal and its incident faces' normals, so that the
offset surface stays a constant *perpendicular* distance from the original
rather than a constant *along-normal* distance.

### 5.1 The per-corner shell term

For a single face corner at vertex `v`, let `n_v` be the vertex's smoothed unit
normal (§4) and `n_f` the face's unit normal. The shell term is the distance
one must travel along `n_v` to move the corner a perpendicular distance of 1
away from the face's plane:

```
shell_term(n_v, n_f) = 1 / |dot(n_v, n_f)|        (guarded — see below)
```

When `n_v` and `n_f` are parallel (a flat corner), `dot = 1` and the term is
`1` — move exactly `thickness`. As the corner bends and `n_v` tilts away from
`n_f`, `dot` shrinks and the term grows past `1`, pushing the vertex *further*
along its normal so the offset face still lands a perpendicular `thickness`
out. When `|dot(n_v, n_f)| < 1e-8` (the smoothed normal is nearly
*tangent* to the face plane) the term is `1` instead. The inset depth pass has the
same guard ([`INSET.md`](INSET.md) §8.2.3), and the broader shell-factor
construction is [`INSET.md`](INSET.md) §8.2. The comparison is strict, so the term is
largest at `|dot(n_v, n_f)| = 1e-8`, where it is `1e8`. From there it falls to `1` as the
two normals become parallel. This is a bound on the term only. The offset has no clamp of
its own, so a steeply bent corner can move by many times `thickness`.

### 5.2 Solid-angle weighting across the vertex's faces

A region vertex generally touches several marked faces, each with its own
shell term. The per-vertex magnitude is the **corner-angle-weighted mean** of
the per-face shell terms over all the marked faces around the vertex:

```rust
fn vertex_offset_distance(v: VertRef, thickness: f32) -> f32 {
    let mut weighted_sum = 0.0;     // Σ corner_angle · shell_term
    let mut angle_sum = 0.0;        // Σ corner_angle
    for face in v.marked_faces() {
        let corner_angle = face.interior_angle_at(v);   // the wedge angle the
                                                         // face subtends at v
        let term = shell_term(v.smoothed_normal(), face.normal());
        weighted_sum += corner_angle * term;
        angle_sum    += corner_angle;
    }
    if angle_sum == 0.0 {
        0.0                         // vertex not in the region — don't move it
    } else {
        thickness * (weighted_sum / angle_sum)
    }
}
```

The corner angle is the interior wedge angle the face subtends at the vertex
(the angle between the two face edges meeting at `v`). It is `π` minus the angle
between the direction entering `v` and the direction leaving it, `v − p` and
`n − v` for the previous corner `p` and the next corner `n`. Both are normalised
([`BMESH.md`](../BMESH.md) §11.1.4), and the angle between them is the chord
measure of [`INSET.md`](INSET.md) §8.2.3. A side with no length becomes the zero
vector, which fixes the weight:

| Sides with no length | Entering–leaving angle | Corner weighs |
|---|---|---|
| one | `π/3` | `2π/3` (120°), whatever the other side's direction |
| both | `0` | `π` (180°) |

Inset weighs the same two corners 60° and 0, because it applies the measure to
the two sides as seen from `v` and does not subtract from `π`. An arccos would
give 90° for both.

`Fixture::fan_with_zero_length_corner_sides` tells these apart. With all three
faces as the region and `thickness = 0.5`, the hub moves by `0.97516` with one
such side, where a weight of 90° gives `0.92861`. With two such sides in face 0,
one of them is on the spoke shared with face 1, so the hub's corner in face 1 has
one as well. The hub's corners in faces 0, 1 and 2 then weigh 180°, 120° and 39.23°,
where an arccos gives 90°, 90° and 39.23°, and the hub moves by `1.10582` instead of
`1.05133`.

Weighting the shell terms by the corner angle means a
face that wraps a large share of the vertex's surround dominates the shell
estimate, while a sliver face touching the vertex at a thin corner barely
moves it. A vertex with `angle_sum == 0` — i.e. one that ended up with no
marked-face corners — is left exactly where it is (this is the "unselected
vertex" guard; the displacement loop runs over *all* mesh verts but only the
region verts have a non-zero angle sum).

### 5.3 The displacement

Finally, for each region vertex:

```
v.position += v.smoothed_normal * vertex_offset_distance(v, thickness)
```

Compute the offset distance of every vertex before moving any. Otherwise the corner
angles of §5.2 at one vertex are measured against neighbours that have moved already, and
the result depends on the storage order. A flat region or a cube does not show this; a
leaning pyramid does.

Only the duplicate verts carry a non-zero offset distance — they are the marked
region after phase 3 — so the kept shell and the wall verts that came from the
originals stay put. The walls therefore become genuine quads spanning the
(stationary) kept rim and the (displaced) duplicate rim, giving the shell its
visible thickness.

### 5.4 Sign convention

`thickness` is signed, and the sign is **load-bearing** — it is the
discriminating A/B axis that catches an implementation which drops the phase-1
flip.

The smoothed normal `n_v` of a *duplicate* vertex is built (§4) from the
*duplicate* faces' normals. Those duplicate faces inherit the winding the input
faces had at the moment of duplication — which is the **phase-1-flipped**
winding, i.e. the *opposite* of the input faces' original orientation. (Extrude
then flips the *kept originals* back, but not the duplicates; see §6.) So
`n_v` points opposite the way the input faces originally faced.

The displacement is `v.position += n_v * (thickness · shell_factor)` with the
shell factor always positive (§5.1–5.2). Therefore a **positive** thickness
moves the duplicate along `n_v` — to the side the input faces' *backs* were on,
i.e. *opposite* the original facing direction. A **negative** thickness moves
it the way the input faces originally faced.

Concretely: solidify a single quad lying flat with its normal pointing up
(`+Z`). A positive thickness drives the duplicate *downward* (`−Z`), to the
side away from the original outward normal; the original quad stays at `z = 0`
facing up. (In the common modelling case where the input is the *outer* skin of
a surface facing outward, this is why a positive solidify thickness grows the
wall *inward*, toward the interior — the kept original remains the visible
outer face.)

The phase-1 flip is what fixes this reference direction. Without it, the
duplicate would inherit the input faces' *original* winding, and a positive
thickness would push it the other way — so an implementation that omits the
phase-1 flip produces the correct topology but the duplicate on the *wrong
side*, which the sign-convention A/B case is designed to catch. An
implementation matching this operator must reproduce the phase-1 flip, not
merely offset along an arbitrary normal.

---

## 6. The preparatory flip

### 6.1 Why flip at all

The kept shell (the originals) and the duplicate shell face *opposite* winding
directions in a finished solid, so that both bound the volume consistently —
each looks *away* from the cavity between them, the way a closed surface's
faces all point outward. Region extrude's kept-original handling already flips
the originals once (its §6.1 post-keep flip). Solidify flips them a *second*
time, **before** the extrude, so the net orientation works out: the kept
originals get flipped twice (phase-1 reverse, then extrude's kept-original
flip) and so end at their *original* winding, while the duplicates — made from
the once-flipped originals and never re-flipped — end at the opposite winding.
The two shells therefore bound the slab consistently, with the walls knitting
them along the rim.

Concretely the flip happens in phase 1 via the *reverse-faces* sub-operator on
the `geom` faces; then phase 2's extrude (with `use_keep_orig = true`) applies
its own kept-original flip on top. The composition of the two flips, plus the
wall winding extrude chooses for kept originals, yields the closed-shell
orientation.

### 6.2 Multires carries through the flip

The reverse-faces flip is run with its multires-flip option enabled, so any
multiresolution displacement grid (`CD_MDISPS`) on the input faces is flipped
in lockstep with the winding. This is **invisible to the canonical A/B parity
gate** (the canonical form captures no displacement-grid axis, and no fixture
can build such a layer; see [`BMESH.md`](../BMESH.md) §10.2 and the matrix row in
`bmesh-parity/operators/solidify.md`).
It is noted here only so an implementor knows the flip is *winding + multires*,
not winding alone — matching the same by-design exclusion that `inset_region`,
`extrude_face_region`, `poke`, and `reverse_faces` carry.

---

## 7. Edge cases

### 7.1 Isolated single face

An isolated quad (no neighbour on any edge) solidifies into a closed box-ish
shell: the kept quad is one face, the duplicate is the opposite face, and four
walls close the four open boundary edges. Because the input is surround-free,
region extrude keeps the original regardless of `use_keep_orig` (see
[`EXTRUDE.md`](EXTRUDE.md) §3.2.1, §8.1) — but solidify passes
`use_keep_orig = true` anyway, so the kept-original outcome is the intended one
either way. The smoothed normal at each of the four verts is the duplicate
quad's own face normal (a flat region), so each duplicate vert offsets straight
along that normal by `thickness` — to the side opposite the input quad's
original facing (§5.4). Result: 6 faces (1 kept + 1 duplicate + 4 walls),
8 verts.

### 7.2 Region interior to a larger mesh

Solidifying the centre face of a 3×3 grid keeps the original centre face,
duplicates it, walls its four boundary edges against the duplicate, and offsets
the duplicate by thickness. The grid's eight surrounding faces are untouched
and stay attached to the original boundary edges (which the walls also span).
Unlike plain region extrude on an interior selection, the original centre face
is **not** deleted — `use_keep_orig` keeps it as the kept shell.

### 7.3 Closed input shell (no boundary)

Solidifying all faces of a closed shell (e.g. a whole cube) produces a kept
shell and a coincident-then-offset duplicate shell with **no walls** — every
edge is a manifold interior edge of the region, so there are no boundary edges
to wall. The smoothed normals point radially; because the duplicate's normals
point opposite the cube faces' original outward facing (§5.4), a positive
thickness offsets the duplicate *inward*, producing a smaller cube nested
inside the kept cube. This is the "thicken a closed surface" use; the result is
a cube within a cube (and a negative thickness would inflate the duplicate
outward instead).

### 7.4 Non-manifold region edges

If the marked region has an edge shared by three or more marked faces (a region
T-junction), that edge and its verts are flagged region-non-manifold (§4.1).
Those verts take the plain angle-weighted geometric vertex normal (§4.4
fallback 1) rather than the smoothed estimate. The surgery (duplication +
walls) is whatever region extrude does for the non-manifold input
([`EXTRUDE.md`](EXTRUDE.md) §3.3); solidify only changes the *normal* such a
vert moves along, not the topology.

The subtlety — and the thing it is easy to get wrong — is **how far such a vert
actually moves**, which is *not* a clean `thickness` offset in general:

- The fallback normal is accumulated over the duplicate vert's **post-extrude**
  incident faces: the duplicate region faces fanning off the (now also radial-3)
  duplicate spine, **plus** the side-wall faces stitched around the boundary
  edges at that vert (§4.4 fallback 1). The duplicate spine edge itself is
  *not* a region boundary — it has ≥3 marked faces, so no wall is built along
  it — but the spine vert's *other* (boundary) edges each carry a wall, and
  those walls' faces are in the accumulation. Each wall carries the **stored**
  normal it inherited from the kept-original wing across its rim edge, which is
  the *negation* of the matching duplicate wing's stored normal (§4.4
  fallback 1, second bullet).
- That angle-weighted sum can **cancel to the zero vector**, and for a
  *symmetric* T-junction it does — each (duplicate wing, paired wall) carries
  equal-and-opposite stored normals with equal corner-angle weights, so they
  annihilate pairwise. When the sum cancels, the vert offsets along a zero
  normal — i.e. **it does not move at all**: the duplicate spine vert stays
  coincident with the kept spine vert, with no thickness applied. This is the
  ordinary `thickness · 0 = 0` consequence of §5.3, not a special case.

Worked example — the symmetric three-quad T-junction. Take the spine running
along `y` from `0 = (0,0,0)` to `1 = (0,1,0)`, with three quad wings off the
shared spine edge `{0,1}`:

[![Coplanar pair before the flip. Wing 0 follows the spine 1→0 and wing 1 follows it 0→1. Whole input shows wing 2 also following 0→1.](../assets/illustrations/solidify-wings-light.webp)](../assets/illustrations/solidify-wings-light.webp)

*Both views show the input. Each inset dot starts a wing’s use of the
heavy spine. Follow the arrow and the thin chevrons back to the dot.
Wing 0 (2–3) and wing 1 (4–5) lie on opposite sides of the spine
and traverse it in opposite directions, so both wind counterclockwise
as seen from +z. Wing 2 (6–7) stands perpendicular to them.
Its arrow sits farther inside its face to separate the two 0→1 uses.
Undotted crossings add no vertices.*

<details markdown>
<summary>Text diagram</summary>

```
wing 0 (+x, in z=0):  verts 0,2,3,1   (2=(1,0,0),  3=(1,1,0))
wing 1 (−x, in z=0):  verts 0,1,5,4   (4=(−1,0,0), 5=(−1,1,0))
wing 2 (+z, in x=0):  verts 0,1,7,6   (6=(0,0,1),  7=(0,1,1))
```

</details>

Geometric face normals of the input wings (before any flip):
`n0 = +z`, `n1 = +z` (wings 0 and 1 are **coplanar and reinforcing** — note
they do *not* cancel each other), `n2 = +x`.

Now follow the spine vertex `0` through the operator and look at the duplicate
spine vert `0'` after extrude. Three rim edges meet `0`: `{0,2}`, `{0,4}`,
`{0,6}` — each a region-boundary edge, so each gets a wall. (The spine edge
`{0,1}` is radial-3, *not* a boundary, so it carries no wall.) The disk of `0'`
therefore holds **three duplicate wings** and **three walls**:

| Contributor | Stored normal | Why |
|---|---|---|
| duplicate wing 0 | `−z` | inherits the **phase-1-flipped** winding (`−n0`) |
| duplicate wing 1 | `−z` | `−n1` |
| duplicate wing 2 | `−x` | `−n2` |
| wall on `{0,2}` | `+z` | inherits the **kept** wing 0 (flipped twice ⇒ `+n0`) |
| wall on `{0,4}` | `+z` | kept wing 1 ⇒ `+n1` |
| wall on `{0,6}` | `+x` | kept wing 2 ⇒ `+n2` |

Every corner at the spine is a right angle — the duplicate wings because the
spine is perpendicular to their duplicate rim edges, the walls because their vertical edge
`0`–`0'` has no length (the degenerate-edge rule below) — so all six contributions take
the same corner-angle weight `w = π/2`. The accumulated normal is

```
w·(−z) + w·(−z) + w·(−x)        ← three duplicate wings
+ w·(+z) + w·(+z) + w·(+x)      ← three walls
= w·(0, 0, 0) = 0
```

The wings and their paired walls annihilate term by term. Here the
contributions are axis-aligned unit vectors, so the cancellation is **exact
even in single precision** — the `f32` sum is bit-exactly zero. The normalise
therefore hits its zero-guard and returns the **zero vector**, so `0'` (and
likewise `1'`) offsets by `thickness · 0 = 0`: **both duplicate spine verts
land exactly on the kept spine**, at `(0,0,0)` and `(0,1,0)`. Every *other*
duplicate vert (the wing corners away from the spine) offsets normally — e.g.
wing-0's corners move to `z = −thickness`. So a symmetric region T-junction
solidifies with a fully-offset duplicate shell *except* at its non-manifold
spine, which pins to the original. (Contrast the asymmetric fan below, where
the *same* exact-zero sum carries a non-zero `f32` residual and the spine
*does* offset — the difference is purely round-off, not weighting.)

Note carefully what does the cancelling: it is **wing-against-its-own-wall**,
not wing-against-wing. The two coplanar wings (0 and 1) carry the *same* stored
normal and **reinforce**; an accumulation that omits the walls (or that
recomputes the walls' degenerate geometric normal as zero) sums the three wings
alone to `w·(−2z − x)` — a *non-zero* `(−0.447, 0, −0.894)` — and offsets the
spine wrongly. The walls' inherited stored normals are mandatory.

#### The degenerate-wall corner-angle rule

This rule belongs to the fallback normal of §4.4 only. The shell weights of §5.2
use another measure, in which a corner with one zero-length side weighs 120°.

The corner angle a face subtends at the duplicate spine vertex is measured
from vertex positions: for the face's loop at that vertex, take the two
incident face edges — the edge *into* the vertex (from the previous corner)
and the edge *out of* it (to the next corner) — and normalise each. The interior
wedge angle is `acos(−dot(in, out))`, where `acos` is the approximation of
[`BMESH.md`](../BMESH.md) §11.2.2. One case matters here, when one of those two
edges is **zero-length**:

- The relevant normalisation routine maps a zero-length (sub-threshold)
  vector to the **zero vector** rather than failing. With one corner edge
  normalised to zero, `dot(in, out) = 0`, so the corner angle is
  `acos(0) = π/2` — a fixed right angle, independent of the other edge's
  direction.

At the duplicate spine vertex `0'` the rule applies to the walls only. The duplicate
wings have right angles there for another reason:

- A wall's two corner edges at `0'` are its vertical edge and its duplicate rim edge. On the
  wall built from `{0,2}` these are `0`–`0'` and `0'`–`2'`. The duplicate has not moved yet,
  so `0` and `0'` are coincident and the vertical has no length. The rule gives `π/2`,
  whatever the direction of `0'`–`2'`, which does have a length. The wall's base edge
  `0`–`2` is not at this corner. It belongs to the kept wing, and the wall takes its stored
  normal from there.
- A duplicate wing's two corner edges at `0'` are the duplicate spine edge and the
  duplicate rim edge, for wing 0 `0'`–`1'` and `0'`–`2'`. Both have a length. In the two
  T-junction fixtures they are perpendicular, so the corner measures `π/2`. That comes from
  the fixtures, not from the operator.

So at the spine the weights are uniformly `π/2`, the (duplicate wing, wall)
stored-normal pairs are exactly opposite, and the *exact* weighted sum is
zero — on the symmetric fixture **and** on the asymmetric one. The corner
angles are **equal**, not unequal; the earlier "unequal wing-vs-wall corner
angles leave a residual" reading is **false** and was falsified directly
against the BMesh oracle (it reports `π/2` for all twelve spine-corner
contributions on the asymmetric fan).

#### Why an asymmetric fan still offsets — it is float round-off

If the exact sum is zero on both fixtures, why does only the asymmetric one
offset? Because the accumulation is done in single precision and the
*residual* of the cancelling sum differs:

- The **symmetric** fixture's six spine contributions are axis-aligned unit
  vectors (`±x`, `±z`) scaled by `π/2`. Their `f32` sum is **bit-exactly
  zero**, so the normalise step hits its lower-magnitude guard and returns a
  zero normal ⇒ `thickness · 0` ⇒ the spine pins to the kept shell.
- The **asymmetric** fixture's contributions carry non-dyadic components
  (e.g. `0.5547…`, `0.8321…`), so their `f32` products and partial sums do
  **not** cancel bit-exactly; an order-dependent residual on the order of a
  few ULPs (`~1e-7`) survives. That residual is far **above** the normalise
  routine's lower cutoff (`~1e-35`), so it normalises to a full-length unit
  vector — and the spine vertex offsets along that round-off direction.

This is a genuine, reproducible behaviour of the reference operator, not a
bug to be cleaned up: matching it requires reproducing the **same exact
accumulation** — the same per-face stored normals, the same `π/2` weights,
summed so the cancellation is exact where it is exact — and then letting the
single-precision normalise do what it does. An implementation that produces a
*different* round-off residual (a different summation order, or double
precision) will normalise to a *different* unit direction and diverge from
BMesh even though both are "correct" to within machine epsilon of zero. The
direction is not geometrically meaningful, but the parity gate compares
positions, so the residual direction must match.

##### Worked numbers on `tjunction_three_quads_asymmetric`

Take the asymmetric fixture (spine `0 = (0,0,0)` → `1 = (0,1,0)`; wing 0 to
`2,3 = (1, ·, 0)`; wing 1 to `4,5 = (−0.6, ·, 0.4)`; wing 2 to
`6,7 = (0.3, ·, 0.9)`). The input wing face normals are

```
n0 = (0, 0, 1)                       wing 0
n1 = (0.5547, 0, 0.8321)             wing 1
n2 = (0.9487, 0, −0.3162)            wing 2
```

At the duplicate of spine vertex `0`, the six incident faces and their
**stored** normals at accumulation time are the three duplicate wings
(copies of the flipped input ⇒ `−n_i`) and the three walls (copied from the
kept wing after extrude's flip, [`EXTRUDE.md`](EXTRUDE.md) §4.7 ⇒ `+n_i`):

| Face | Stored normal | Corner angle |
|---|---|---|
| dup wing 0 | `−n0 = (0,0,−1)` | `π/2` (spine ⟂ rim edge) |
| dup wing 1 | `−n1 = (−0.5547,0,−0.8321)` | `π/2` |
| dup wing 2 | `−n2 = (−0.9487,0,0.3162)` | `π/2` |
| wall on `{0,2}` | `+n0 = (0,0,1)` | `π/2` (vertical `0`–`0'` has no length) |
| wall on `{0,4}` | `+n1 = (0.5547,0,0.8321)` | `π/2` (vertical `0`–`0'` has no length) |
| wall on `{0,6}` | `+n2 = (0.9487,0,−0.3162)` | `π/2` (vertical `0`–`0'` has no length) |

The exact sum is `(π/2)·[(−n0+n0) + (−n1+n1) + (−n2+n2)] = 0`. In `f32`,
accumulated in the disk-walk order (duplicate wing 0, the wall on `{0,2}`,
duplicate wings 1 and 2, then the walls on `{0,6}` and `{0,4}`), the residual is
`(1.19e-7, 0, 0)`, which the single-precision normalise blows up to the **unit
normal `(1, 0, 0)`**. With `thickness = 0.5` and the §5 shell-factor mean (the
weighted `1/|dot(n_v, n_f)|` over the three duplicate wings) the duplicate of vertex
`0` lands at `(0.6428, 0, 0)`. The duplicate of vertex `1` has the same six stored
normals in another order: wings 2, 1 and 0, then the walls that pair with wings 1, 2
and 0. Its residual is `(1.19e-7, 0, −1.19e-7)`, which normalises to
`(0.7071, 0, −0.7071)`, and it lands at `(0.8994, 1, −0.8994)`.
Both reproduce the recorded BMesh oracle (`[0.643, 0, 0]` and
`[0.899, 1, −0.899]`); negating the thickness mirrors both to
`(−0.6428, 0, 0)` and `(−0.8994, 1, 0.8994)`, also matching the oracle. These
targets were read back from the live `solidify` BMOP on this exact fixture,
and the `(1,0,0)` / `(0.7071,0,−0.7071)` spine normals were confirmed against
BMesh's own per-face corner-angle dump.

These specific landing positions are therefore **single-precision-round-off
artefacts of the reference**: an implementation reproduces them only by
matching BMesh's exact accumulation (stored normals, `π/2` weights, `f32`,
disk-walk order). The robust, portable statement of the contract is the one
above — *the spine fallback normal is the exactly-cancelling `π/2`-weighted
sum of (wing, wall) opposite stored normals, and any offset is whatever the
single-precision normalise yields from its residual* — with the caveat that
the residual's direction is implementation-fragile and only the
bit-for-bit-matching reproduction lands on BMesh's positions.

This is **not** a blanket "non-manifold verts never move" rule, nor an
"unequal-weights leave a residual" rule. The accumulation is the same on
both fixtures; only the `f32` cancellation residual differs. An
implementation must reproduce the *accumulation* — over the post-extrude
incident faces, **using each face's stored normal** (duplicate wings carry
`−n_i`; walls carry `+n_i`, copied from the kept wing after extrude's flip,
[`EXTRUDE.md`](EXTRUDE.md) §4.7), angle-weighted by the
position-measured corner angle (with the zero-length-vertical `π/2` rule), summed
in single precision — and let the offset fall out of the normalise, including
the bit-exact-zero degenerate case. Hard-coding either "no offset" or "always
offset along the freshly-recomputed input-vertex normal" will diverge: the
latter is the falsified mechanism that sums the wings alone and misses the
walls.

### 7.5 Degenerate / flat estimates

A marked vertex whose angle-weighted edge-normal accumulator cancels to zero
splits on the §4.2 coplanar-edge flag (§4.3, §4.4 fallback 2): a
**coplanar-flagged** such vertex — the exactly-flat interior patch where the
bisector sum vanishes because its incident interior edges are all coplanar —
falls back to an arbitrary incident marked face's normal; a vertex that reached
zero *without* being coplanar-flagged keeps the zero normal and is left in place
(no offset). A vertex with zero total corner angle is also left in place
(§5.2). These guards keep the offset finite and well-defined on degenerate
inputs. Per the gate-coincidence note in §4.4, the flagged/un-flagged
distinction is observable only on a self-coincident anti-parallel configuration;
on every buildable region the flat patch is always coplanar-flagged, so the
fallback fires exactly where a naive "any zero estimate ⇒ fallback" would.

### 7.6 Loose edges and isolated verts in `geom`

`geom` can name edges and verts that are on no named face. Region extrude copies them as it
always does: a loose edge gets a copy, a wall and two verticals
([`EXTRUDE.md`](EXTRUDE.md) §8.3), and an isolated vert gets a copy and a wire to it
([`EXTRUDE.md`](EXTRUDE.md) §3.5). Only corners of copied faces are displaced (§5.3). A copy
that is on no copied face stays exactly on its original, so the wall on a loose edge clear of
the region has no area and the wire of an isolated vert has no length.

Where a named loose edge ends at a vert of the region, both share one copy. The copy moves
with the region, and the wall on the loose edge moves with it at that end. The copy is always
region-non-manifold (§4.1), so it moves along the normal of §4.4 fallback 1. The wall on a
loose edge has no source face, so its stored normal is zero while that normal is summed
([`EXTRUDE.md`](EXTRUDE.md) §4.7) and it contributes nothing. The wall on a named edge that
borders unnamed faces has a source face, and its stored normal counts. Two cases follow for a
loose edge:

- **On the rim of a flat region whose rim edges there border no unnamed face.** Let `n` be
  the region's normal before the call and `θ` the sum of the region's corner angles at the
  vert. The duplicate faces contribute `−n·θ` and the two rim walls `+n·π/2` each, so the
  sum is `(π − θ)·n`. Below 180° it points along `+n`. On a lone unit quad facing `+z` with
  a loose edge at one corner and `thickness = 0.5`, that corner's copy moves to `z = +0.5`
  and the other three to `z = −0.5`. On a straight rim `θ` is `π` and the exact sum is zero.
  The copy's direction is then single-precision residue, as in §7.4, and is not worth
  comparing.
- **At a vert that is not on the rim, in an open or a closed region.** There are no rim
  walls at the vert. The normal is the corner-angle-weighted sum over the duplicate faces,
  in place of the edge-weighted estimate of §4.2.

### 7.7 No face in `geom`

With no named face, phase 1 flips nothing, no copy is marked and no vert moves. Loose
edges and isolated verts are still extruded, and `geom.out` holds their copies. An empty
`geom` leaves the elements as they were. Both calls tag every vert of the mesh (§4.2).

---

## 8. Features outside the BMOP surface (deliberately excluded)

The solidify **BMOP** — the mesh-kernel operator this document specifies — has
exactly the two input slots `geom` and `thickness` and the one output slot
`geom.out` (§1). It applies the four phases of §3 *unconditionally*: it always
flips, always extrudes the whole region, always builds the full wall ring
around the open boundary, and always offsets every corner of a copied face by the
single scalar `thickness` scaled by the §5 per-vertex shell factor. There is
no slot — and no internal branch — for any of the parameter axes below.

Those axes *do* exist in Blender, but they live one layer up, on the
**solidify modifier**, not on this kernel operator. The modifier wraps a much
larger surface (an even-thickness toggle, a thickness-clamp slider, rim
on/off and rim-only toggles, and a vertex-group falloff with per-shell and
per-rim weight groups) and either drives this BMOP with a pre-massaged input
or runs an entirely separate non-BMOP code path of its own. None of that
surface is reachable through the BMOP's two input slots, so none of it is
observable to the canonical A/B parity gate (which compares the mesh produced
by running the BMOP, and can only vary `geom` and `thickness`). They are
therefore **by-design exclusions for this operator** — Blender-editor /
modifier-level behaviour that is not mesh-kernel semantics. They follow the
same exclusion precedent as the editor-specific *parameter* exclusion
`use_select_history` (carried by `extrude_face_region` and `duplicate`), which
selects editor selection-history bookkeeping rather than mesh topology. They
are a *distinct* exclusion class from the multires (`CD_MDISPS`) flip-through
of §6.2, which is sculpt-data behaviour invisible to the canonical gate (the
separate precedent shared with the `extrude_face_region` / `inset_region` /
`poke` / `triangulate` / `reverse_faces` multires rows). Each is recorded as a
🚫 row in the matrix file
`bmesh-parity/operators/solidify.md`.

- **Even-thickness *mode-selection* / thickness-clamp slider.** The kernel
  already produces a high-quality perpendicular-even offset *unconditionally*:
  the §4 smoothed per-vertex normal and the §5 corner-angle-weighted
  shell-factor run on every call, with no toggle, and together hold the slab
  to a near-constant perpendicular thickness across bent corners (that is
  precisely what the shell-factor `1/|dot(n_v,n_f)|` term compensates for).
  So the even-thickness *behaviour* is present, always on. What the modifier
  adds — and what this BMOP excludes — is the *mode-selection surface*: the
  modifier exposes a toggle that switches between its own simpler flat-offset
  path and an even one, and a separate clamp slider that caps the offset
  magnitude so a thin or sharply folded region cannot self-intersect. Neither
  the mode toggle nor the clamp slider is reachable through the two-slot BMOP,
  which has no branch to select and no magnitude cap to set. The *only*
  clamping the kernel performs is the near-tangent divide-guard inside the
  §5.1 shell term (`|dot| < EPS ⇒ 1`), which is already specified and
  implemented — it is not the modifier's clamp slider, and it carries no
  tunable value.
- **Rim-only / no-rim wall control.** The modifier can suppress the boundary
  walls entirely (no-rim), or build *only* the rim and skip the duplicate
  shell (rim-only). This BMOP always builds the full wall ring around every
  open boundary edge, because the wall construction is inherited wholesale from
  the region-extrude sub-operator (§3 phase 2) with no toggle exposed. There is
  no rim slot on the two-slot surface.
- **Per-vertex thickness weight / vertex-group falloff.** The modifier scales
  the offset per-vertex by a vertex-group weight (with optional separate shell
  and rim groups), giving a spatially varying thickness. The BMOP's `thickness`
  is a single scalar applied uniformly across the whole region; there is no
  per-vertex weight slot and no vertex-group concept at the kernel layer.

An implementor pursuing parity with the *modifier* would build these atop the
kernel operator (pre-scaling `thickness` per region, post-processing the wall
ring, etc.), but that is modifier-level composition, not a gap in this BMOP.
The foundational, curved-region, closed-shell, and signed-thickness paths
above are the complete kernel surface.

---

## 9. Complexity

Solidify is linear in the input region size plus the cost of the region-extrude
sub-operator it delegates to ([`EXTRUDE.md`](EXTRUDE.md) §13):

- Phase 1 (flip): one pass over the input faces' loops — O(Σ face degree).
- Phase 2 (extrude): the region-extrude cost — O(region faces + boundary
  edges), dominated by the duplicate sub-operator's hash maps.
- Phase 3 (normals): two passes over the marked region's faces and edges plus
  one over its verts — O(region faces + region edges + region verts). BMesh finds the
  region by visiting the whole mesh, and the tags of §4.2 need a write to every vert, so
  the call is O(mesh verts) at least.
- Phase 4 (thickness): one pass over the region verts' incident marked faces —
  O(Σ region-vertex degree).

No allocations beyond the region-extrude maps, a per-vertex normal/accumulator
scratch buffer sized to the vertex count, and the output buffer. There is no
per-edge or per-corner heap allocation in the normal or thickness passes once
the scratch buffer is sized.

---

## 10. Equivalence and testing

Two solidify implementations are compatible if, for every `(thickness)` and
every input region, the post-solidify meshes are **isomorphic per
[`MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo floating-point tolerance on
vertex positions. The smoothed-normal estimate (§4) and the angle-weighted shell mean
(§5) both accumulate in a fixed but finite-precision order, so positions are compared
within a small epsilon, not bit-exactly.

The storage order of the copies (§3.1), the first corner of each copied face and the order
of `geom.out` (§1) are part of the contract. Which wall is in which slot, and the places of
the verticals and of the wires to isolated verts, are not ([`EXTRUDE.md`](EXTRUDE.md) §14).

The general-purpose tags after the call are part of the contract too, for every vert of
the mesh and not only the region (§4.2).

The topology must match exactly: original kept shell, duplicated shell, one
wall per boundary edge, walls sharing vertical edges around each boundary vert.
The *positional* axis — that the duplicate moved by the correct per-vertex
offset, in the correct direction (§5.4) — is the discriminating part of
solidify over a plain `use_keep_orig` extrude, so a strong A/B case runs a
thickness large enough to separate the two shells well past tolerance and
asserts the duplicate verts land at the expected offset positions, not merely
that the topology matches.

Strong A/B cases to cover (and the fixtures from
`bmesh-compat-tests/src/fixtures.rs` they should be built on):

- **Single isolated quad** (`Fixture::quad`) — the canonical lone-face
  solidify. Flat region, so every duplicate vert offsets straight along the
  duplicate's normal by `thickness`. Kept + duplicate + 4 walls = 6 faces,
  8 verts. This is the foundational scaffold.
- **Centre face of a 3×3 grid** (`Fixture::grid_3x3_faces`) — region interior
  to a larger mesh; original kept, surround untouched.
- **Curved cap** (a non-flat region, e.g. a pyramid face or a domed grid block)
  — exercises the §4 smoothed normal and the §5 shell-factor scaling, where the
  duplicate offset is *not* a flat translation. This is the case that
  discriminates solidify from a plain extrude-and-translate.
- **Closed shell** (`Fixture::cube`, all faces) — no walls; a kept shell and a
  duplicate shell, the duplicate offset by thickness (inward for a positive
  thickness on an outward-facing cube, §7.3).
- **Non-manifold region** (a marked T-junction) — §4.4 fallback-1 normal at
  the spine verts. Note the two distinct sub-cases (§7.4): a *symmetric*
  T-junction's `π/2`-weighted (wing, wall) sum cancels **bit-exactly** in
  `f32`, so its duplicate spine verts receive **no offset** (they pin to the
  kept spine); an *asymmetric* non-manifold fan has the *same* exactly-zero
  sum but a non-zero single-precision **round-off residual**, which normalises
  to a unit vector, so its spine verts *do* offset (along a round-off-determined
  direction). A complete pin needs both — the symmetric case alone could be
  passed by an incorrect "non-manifold ⇒ never offset" shortcut, which the
  asymmetric case rules out. **Caveat for implementors:** the asymmetric
  landing positions are single-precision artefacts of the reference, so an A/B
  pin against BMesh's exact positions requires matching its `f32` accumulation
  order; see §7.4.
- **Two closed shells that share a vert**, with unequal corner angles — the fan test of
  §4.1. Fallback 1 and the smoothed estimate give the shared copy different normals.
- **A loose edge and an isolated vert named as well** — clear of the region, at a corner of a
  lone quad, and at a corner of a closed shell (§7.6).
- **No face named** — `geom` empty, and with only loose elements (§7.7).
- **Negative thickness** (any of the above with `thickness < 0`) — pins the
  §5.4 sign convention against a regression that drops the phase-1 flip.

For each, the assertion is `CanonicalMesh::from_loopmesh(&lm) ==
CanonicalMesh::from_bmesh(&bm)` after solidify runs on the identically built
input pair.
