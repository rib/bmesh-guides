# 6.7 The `mark_seam` / `mark_sharp` parameters — propagating the seam / sharp edge flags

§6.5 specifies how *per-edge customdata* flows onto the new edges; this
subsection specifies how the two **per-edge boolean flags** — the **seam** flag
(the UV-seam marker) and the **sharp** flag (the not-smooth / hard-crease
marker) — flow onto the new bevel edges for the single-segment bevel, and what
the `mark_seam` / `mark_sharp` parameters actually control. Like `material`
(§6.6) these are leaf parameters: they change **no topology and no placement**
(an A/B comparison of the same bevel run with the flag on vs off produces
*identical* meshes up to the per-edge flag values — the topology and every
vertex position match exactly). They only decide which of the new edges end up
carrying the seam / sharp bit.

The seam and sharp flags behave **identically** under this rule, on two
different bits: seam is the `BM_ELEM_SEAM` header bit; "sharp" is the *cleared*
state of the `BM_ELEM_SMOOTH` header bit (an edge is sharp precisely when it is
**not** smooth, so "mark sharp on edge `e`" means "clear `e`'s smooth bit").
Everywhere below, read "set the flag" as "set seam" for `mark_seam` and "clear
smooth" for `mark_sharp`; the propagation logic is the same shape for both.

## 6.7.1 Two independent mechanisms, only one of which the parameter gates

There are **two** distinct ways a new bevel edge can acquire the seam / sharp
flag, and it is essential to keep them apart because the parameter only governs
the second:

1. **Unconditional inheritance via the per-edge attribute copy (always on).**
   When an incident face is re-stitched (§6.1) — its `v` corner cut into the
   chamfer pair — the rebuild copies each rebuilt boundary edge's *whole
   per-edge attribute block* from the original edge it descends from (§6.5's
   `BM_elem_attrs_copy`-style copy). That copy **includes the seam and smooth
   header bits** — the create-from-example / attribute-copy facility carries **all**
   header flags except the selection bit ([`../BMESH.md`](../../BMESH.md) §13), which
   is the same carry §5.2.1 step 1 has to defend against on the *vertex* domain
   (there the tag rides along and must be cleared). So a surviving (re-pointed)
   original incident edge
   keeps its own seam / sharp exactly as it keeps its per-edge customdata
   (§6.5 item 1), and each freshly-minted chamfer / fill edge inherits the seam
   / sharp of the **rebuilt face's winding-outgoing original edge at `v`** — the
   *same* owning-edge rule as §6.5.1, because it is literally the same copy.
   This inheritance happens **regardless of the `mark_seam` / `mark_sharp`
   parameters**: it is a property of the re-stitch's attribute copy, not of the
   flag-propagation feature.

   > **The copy is of the *whole block*, and the seam / smooth bits are just two
   > of its passengers.** Everything this section says about "the flag" is a
   > statement about *one bit of* an attribute copy that also carries crease,
   > bevel weight, and every custom edge layer. An implementation that reads
   > §6.7 as a specification of seam / sharp propagation and implements *only*
   > the two booleans passes every flag test and silently drops every real
   > per-edge layer the mesh carries. For **vertex** bevel the underlying block
   > copy is §6.5; for **edge** bevel it is **§7.7** (which names the donor for
   > each class of new edge), plus the cross weld's own donation in §8.3.0.3.

   This mechanism carries a **corner-segment contiguity** correction, made
   precise in §6.7.1.1: a freshly-minted corner segment carries the inherited
   flag only when *both* of the original edges flanking it are flagged, so the
   seam never leaves a one-segment spur or gap around a re-stitched corner. The
   sharp bit follows the identical rule on its own bit. §6.7.1.1 defines exactly
   which segment "the corner segment" is, what "predecessor" means in the
   §6.5.1 walk order, and that the suppression is evaluated **after** the
   §6.5.1 owning-edge assignment.

2. **Parameter-gated contiguity bridging across beveled-edge strips
   (`mark_seam` / `mark_sharp`).** This is the *only* effect the two parameters
   switch on. It exists to keep a seam (or sharp) **continuous along a chain of
   beveled edges** when some of those edges carry the flag and some do not. It
   operates **only on the strips of beveled edges** — edges actually selected
   for an `affect == EDGES` bevel — and so it does nothing in the vertex-bevel
   regime (§6.7.2) and nothing for a single isolated beveled edge (§6.7.3); it
   activates only at a **multi-edge junction**, where two or more beveled edges
   meet at a shared vertex (§6.7.4).

The practical upshot: turning `mark_seam` on does **not** make a vertex bevel's
cap edges seamed, and does **not** add seam to an isolated edge bevel's strip.
What it does is fill in the *gaps* between seamed beveled edges around a
junction so the seam runs through the junction's bridging geometry instead of
stopping at each beveled edge's boundvert. Mechanism (1) is the reason a seam on
a surviving / re-stitched edge survives a bevel at all; mechanism (2) is the
reason a seam *spanning several beveled edges* stays connected across the
junction between them.

**"Independent" means independently *triggered*, not order-free.** The two
mechanisms write the same bits, and where their edge sets overlap the **order
decides the outcome**: mechanism (2)'s junction walk runs **first**, and
mechanism (1)'s per-rebuilt-face copy runs **after** it, **assigning** (not
OR-ing into) the flag on every boundary edge of each rebuilt original face —
each such boundary edge taking the flag of that rebuilt face's **winding-outgoing**
original edge at `v` (§6.5.1), *except* the face's **corner run**, which takes the
§6.7.1.1(a′) contiguity AND of the face's two beveled-vertex-incident originals.
Both are assignments, so both can clear as well as set. So on
any edge both can touch, **mechanism (1) has the last word** — a rebuilt face
whose contiguity AND (§6.7.1.1) is FALSE *clears* its entire corner run, wiping
any mark mechanism (2) left there. At a miter-free junction the two edge sets are
disjoint and the ordering is invisible; it becomes load-bearing exactly when
mechanism (2)'s ring walk desynchronises onto a **miter fill chain**, which *is* a
corner run — see §6.7.5.4 case (5). Implement them in this order, and make
mechanism (1) assign rather than accumulate.

### 6.7.1.1 The corner-segment contiguity rule, made precise

The §6.5.1 inheritance copy alone — "each freshly-minted corner edge takes the flag
of its rebuilt face's *winding-outgoing* original edge at `v`" — would stamp a
flagged-on-one-side corner with a one-segment spur of seam (or sharp) that dead-
ends mid-corner. The contiguity correction removes that spur. It is mechanism
(1)'s only departure from the plain §6.5.1 copy, and it is **unconditional** —
not gated by `mark_seam` / `mark_sharp`.

Three things make the rule concrete.

**(a) Which segment is "the corner segment".** A *corner segment* is a
freshly-minted edge that satisfies **both** of these:

- it is an edge **of a rebuilt original face** — one of the boundary edges the
  re-stitch (§6.1) lays down while replacing a surviving face's corner at the
  beveled vertex; **and**
- its **two** endpoints are each ring verts owned by **two different** original
  incident edges of the beveled corner.

The first clause is not a technicality and is the easiest thing to lose. Mechanism
(1) *is* the face-rebuild's attribute copy, so it only ever runs while a face that
existed before the bevel is being re-laid. **Every edge whose two faces are *both*
new is not a corner segment** however its endpoints happen to trace back: it is
never touched by the AND of (b) and is governed by mechanism (2) alone. That
face-provenance test is the whole criterion — the examples below are only there to
show it biting, and none of them may be promoted to a rule of its own:

- a **junction patch side** (§6.7.4) lies between the patch fill and a strip, both
  new ⇒ not a corner segment;
- a **cross-section chain at a junction end** (§6.7.5.1) lies between the strip's
  end quads and the junction fill, both new ⇒ not a corner segment;
- an **interior vmesh ring edge** (§8.5) lies between two fill faces ⇒ not a corner
  segment;
- a **cap's own closing edge** (§6.2) likewise.

The **terminal far end is the instructive counter-example**, and shows why the
test must be run on faces and not on edge *class*. A beveled edge's cross-section
chain at a *terminal* endpoint is the same structural class of edge — a run of
outermost-ring cross-section edges — yet at a valence-3 terminal there is no
junction fill at all: on one side of the chain lies the strip's end (new), on the
**other** lies the original face that absorbs the terminal (§6.7.5.4). That face
is *rebuilt*, not new, so the far-end chain **is** its corner run and **is**
subject to the AND. Same edge class, opposite answer, decided entirely by
"is one of my two faces a rebuilt original?".

Without the face-provenance clause the literal endpoint test would sweep in a
junction's patch sides `(B_(k−1), B_k)` (whose two boundverts *do* sit in two
different sectors) and would flag every patch side of an all-flagged junction —
contradicting §6.7.4, which says such a junction flags **no** patch edge at all.

In the single-segment vertex cap the corner segments are exactly the chamfer edges
`(r_i, r_(i+1))` (§6.1): each is a boundary edge of a rebuilt incident face, and
each runs between the ring vert of incident edge `e_i` and the ring vert of the
*next* incident edge `e_(i+1)` in the disk fan, so its two endpoints have two
distinct owning edges (§6.5.1). A *non*-corner segment of a rebuilt face is one
whose two endpoints trace back to the **same** original edge (a surviving
re-pointed edge `e_i`, or — in edge bevel — the two strip edges that descend from
a single beveled edge's two re-stitched faces); those are not subject to the
correction and keep whatever §6.5.1 / §6.5 item 1 assigned them.

**(a′) The corner is a *run* of segments, not always a single segment.** State
(a) in its general form, because the single-chamfer picture is only the vertex-
bevel special case. Re-stitching a face `f` that touched the beveled vertex `v`
replaces `v`'s corner in `f` by the **run of outermost-ring verts of `v`'s
boundary that lie inside `f`** — the ring verts spanning from `f`'s incoming
`v`-incident original edge round to `f`'s outgoing one, in `f`'s winding order.
Every new edge joining two **consecutive verts of that run** is a corner segment,
and the AND of (b) applies to all of them alike, with the "two flanking owners"
being **`f`'s two original edges incident to `v`** (its incoming and outgoing
ones). The run's *terminal* edges — from the run's first / last ring vert out to
`f`'s neighbouring original vertices — are **not** corner segments: each descends
from a single original edge (they are the re-pointed / longitudinal edges of
mechanism (1)) and inherits **unconditionally**.

**This is the universal gate — run it, and nothing else.** For **every** face that
existed before the bevel and is being rebuilt, take its corner run at `v`, of
whatever length, and flag every edge of it iff **both** of that face's two
`v`-incident original edges are flagged. A run of length `0` (no edges — the face's
corner collapsed to a single ring vert) simply has nothing to flag; the gate still
"runs", it just does no work. Do **not** gate the pass on anything narrower —
not on `mark_seam` / `mark_sharp` (mechanism (1) ignores them), not on the miter
kind, and **not** on "did this sector's boundvert get split". A boundvert split is
the usual *reason* a junction sector's run is non-empty (§6.7.5.4), but it is not
the gate: a **terminal**'s absorbing face has a non-empty corner run — the far-end
cross-section chain — with no miter and no split anywhere in sight (§6.7.5.4,
terminal bullet). An implementation that keys the pass on "split" silently drops
the terminal.

The "edge of a rebuilt original face" clause of (a) carries over unchanged and is
what keeps the run bounded: the corner run is a run of edges **inside `f`'s new
boundary**, so an edge whose two faces are *both* new is outside every corner run
by construction. Concretely, a miter's fill chain *is* a corner run (it is a reflex
face's rebuilt boundary across the split sector, §6.7.5.4) while a junction patch
side *is not* (it belongs to the fill and the strip, both new).
An implementation that tests only the endpoint-ownership half of (a) will over-flag
every patch side of an all-flagged junction; test the face-provenance half first.

How long the run is depends entirely on how many ring verts of `v`'s boundary fall
inside `f`, and that differs by regime:

- **Vertex bevel.** Each incident edge contributes its own ring vert, so `f`'s run
  is exactly the two ring verts of `f`'s two `v`-incident edges — **one** corner
  segment, the chamfer edge of §6.1. That is the case (b) and the worked example
  below describe.
- **Edge bevel at a fully-beveled junction, no miter.** A sector's boundvert is the
  *meet point of the two flanking beveled edges inside the shared face* (§7.6.1):
  **one** boundvert per sector, lying inside that sector's face. So `f`'s run is a
  **single** ring vert and contributes **zero** corner segments — there is nothing
  for the AND to bite on. That is exactly why mechanism (1) at a miter-free junction
  reduces to "the two outer longitudinal edges and nothing else" (§6.7.5.2).
  Unbeveled legs absorbed into a sector change nothing: they are re-pointed onto the
  sector's *same* boundvert (§7.6.1) and add no ring vert of their own — so they
  split the sector into several rebuilt faces, each of which still has a run of a
  single ring vert and so still contributes zero corner segments.
- **Edge bevel with a miter.** A miter **splits** a sector's single boundvert into
  two (`ARC`) or three (`PATCH`), and the outermost ring runs a profile chain of
  `segments` edges between each consecutive pair (§8.9.2 / §8.9.6). Now the sector's
  ring carries a genuine chain of ring verts and **every edge of the miter fill
  chain is a corner segment** of whichever rebuilt face owns it — so it inherits the
  seam / sharp bit under exactly the AND of (b), unconditionally, with no reference
  to `mark_seam` / `mark_sharp`. This is the rule §6.7.5.4 case (3) turns on. It is
  easy to miss precisely because at a miter-free junction the corner-segment class is
  *empty*. **Which** rebuilt face owns which part of the chain is decided by the
  miter mode's own face partition (§8.9.2.1 for `PATCH`, §8.9.2.2 / §8.9.2.3 for
  `ARC`) — absorbed legs still add no ring vert, but they *do* determine where the
  face boundaries fall along the chain, which is what makes §6.7.5.4 case (4) come
  out the opposite way from case (3).
- **Terminal.** The absorbing face's corner run is the beveled edge's **far-end
  cross-section chain** — `segments` edges — and its two `v`-incident originals are
  the terminal's two unbeveled legs (§6.7.5.4). No miter, no split, a non-empty run:
  the case that makes "split" the wrong gate.

  **This is a property of the boundvert split, not of *which* miter did the
  splitting.** A non-sharp **inner** miter splits its (non-reflex) sector's
  boundvert too — an arc start plus a far-flank partner, §8.9.3 — so an inner-mitered
  sector's face acquires a corner run on exactly the same footing as an outer-mitered
  one, and its fill chain is subject to the same AND. §6.7.5.4 stages cases (2)–(5)
  on the **outer** miter because that is where its worked configurations sit, but the
  outer-ness is **incidental**, not load-bearing: case (6) reads the same AND back
  off the oracle at an **inner**-mitered sector directly — its fill chain is flagged
  with the parameter *off*, on exactly the both-flanks-flagged condition — so the rule
  must be written against the split, never against the miter kind (§6.7.5.4 case (6)).

**(b) What "predecessor" means.** Index the ring in the disk fan order
`r_0, r_1, …, r_(n-1)` that §3.2 / §5.1 / §6.5.1 already use — the disk walk's own
sense (§7.6.2), in which the face `f_i` between `e_i` and `e_(i+1)` has `e_i` as its
**winding-outgoing** edge at `v` and `e_(i+1)` as its **winding-incoming** one. The
corner segment `(r_i, r_(i+1))` therefore has two flanking owners: its
**outgoing owner** `e_i` (the donor — §6.5.1's copy stamps the segment with `e_i`'s
flag) and its **incoming owner** `e_(i+1)`. (These names are read off the *face's
winding*, so they are stable no matter which order you enumerate the ring in; the
old "leading / trailing" phrasing is deliberately retired, because it named the
opposite positions in the disk fan order and in the rebuilt face's boundary walk —
see §6.5.1's warning. For the contiguity rule the distinction is moot anyway, since
the net assignment is symmetric in the two owners.)
The **predecessor** of the segment, for the contiguity test, is the segment
sharing the segment's ring vert `r_(i+1)` on the incoming side — i.e. the
inheritance the *next* incident edge `e_(i+1)` would carry. The contiguity rule keeps the
inherited flag only when that predecessor agrees, which reduces to the
operational test: *is the corner segment's incoming owner `e_(i+1)` flagged?* So a
corner segment carries the flag **iff both flanking
owning edges — the outgoing owner `e_i` and the incoming owner `e_(i+1)` —
carry it.** A single seamed incident edge therefore flags **no** chamfer edge
(every chamfer has exactly one seamed owner); two seamed incident edges flag the
**one** chamfer that runs directly between their two ring verts; all incident
edges seamed flags every chamfer.

In the general (a′) form the same test reads: **every edge of a rebuilt face `f`'s
corner run carries the flag iff `f`'s two `v`-incident original edges *both* carry
it** — the run is stamped from one of them and then suppressed unless the other
agrees. A run of length `> 1` (a miter fill chain) is therefore flagged **all or
nothing**: the AND is evaluated once per face, not once per segment.

**(c) Before or after the §6.5.1 owning-edge assignment.** The suppression is
evaluated **after** §6.5.1 has assigned each corner segment its outgoing-owner
flag. The order is: first §6.5.1 stamps the corner segment with `e_i`'s flag
(the winding-outgoing copy); then the contiguity pass clears that flag unless the
incoming owner `e_(i+1)` also carries it. Equivalently the net assignment is the
*logical AND* of the two flanking owners' flags — but the two-pass framing (copy
then suppress) is the one the §6.5.1 walk already supports, since it only needs
to additionally read the incoming owner it has already
recorded.

**Worked example — the decorated cube corner.** Bevel vertex `v0` of the cube
(corner at `[1,-1,-1]`), single segment, `offset = 0.25`. Its three incident
edges are `e01` (toward `[-1,-1,-1]`), `e03` (toward `[1,1,-1]`), `e04` (toward
`[1,-1,1]`), with ring verts `r01 = [0.75,-1,-1]`, `r03 = [1,-0.75,-1]`,
`r04 = [1,-1,-0.75]`, and three chamfer edges `(r01,r03)`, `(r03,r04)`,
`(r04,r01)`.

- **Seam `e01` only.** Every chamfer has exactly one seamed owner (`e01` is the
  owner of `r01`, but each chamfer's *other* owner is unseamed), so **no chamfer
  edge is seamed**. Only the surviving re-pointed `e01` (`r01 → [-1,-1,-1]`)
  keeps the seam. (The plain §6.5.1 copy *would* have spurred a seam onto the two
  chamfers touching `r01`; the contiguity pass suppresses both.)
- **Seam `e01` and `e03`.** The chamfer `(r01,r03)` runs between the two ring
  verts whose owning edges are both seamed, so **it alone** is seamed; the other
  two chamfers (`(r03,r04)`, `(r04,r01)`) each have one unseamed owner and stay
  unseamed. Plus the two surviving edges (re-pointed `e01`, `e03`).
- **All three seamed.** Every chamfer's two owners are seamed, so **all three
  chamfer edges** are seamed (plus all three surviving edges) — the cap's ring is
  a continuous seam loop.

The sharp bit runs the identical AND of the two flanking owners' sharp states on
its own bit (an edge is sharp when *not* smooth, §6.7); seam `e01`+`e03` makes
`(r01,r03)` sharp under `mark_sharp`-irrelevant mechanism (1) exactly as it makes
it seamed. This rule is what makes the §6.7.2 vertex-bevel and §6.7.3 isolated-
edge inheritance fully determined: the inert-parameter result is *not* the raw
§6.5.1 copy, it is the §6.5.1 copy with this corner-segment AND applied.

## 6.7.2 Vertex bevel (`affect == VERTICES`): the parameter is inert

A vertex bevel selects no *edges* for beveling — its beveled element is the
vertex, and none of the vertex's incident edges are "beveled edges" in the sense
mechanism (2) needs. The junction-bridging count (the number of selected/beveled
edges meeting at the corner) is therefore zero, and mechanism (2)'s precondition
("two or more beveled edges meet here") is never met. So for a single-segment
**vertex** bevel, `mark_seam` / `mark_sharp` have **no observable effect**: the
result is bit-for-bit the same whether they are on or off.

The seam / sharp flags still *appear* on the result — but entirely through
mechanism (1). Concretely, for a beveled corner `v`:

- Every **surviving re-pointed** incident edge of `v` keeps its own seam /
  sharp (it is the same edge re-pointed, §6.5 item 1).
- Every freshly-minted **chamfer edge** `(r_i, r_(i+1))` inherits the seam /
  sharp of the original incident edge `e_i` that is the **winding-outgoing** edge
  at `v` of the rebuilt face that minted it
  (§6.5.1 / §6.7.1 item 1), subject to the corner-segment contiguity
  suppression of §6.7.1.1 (a chamfer edge carries the flag only when *both* of
  its flanking owning edges carry it).
- The **cap** edges are the chamfer edges (the cap adopts them, §5.1), so they
  carry whatever the chamfer-edge inheritance assigned; the cap mints no new
  flagged edge of its own (the only edge a cap could mint is the open-fan
  closing edge, §6.2, which inherits nothing and stays unflagged).

So a **single** seam running into a beveled corner stays on its surviving
re-pointed edge and reaches **no** chamfer edge — the §6.7.1.1 contiguity AND
suppresses the chamfer spur it would otherwise leave (a chamfer needs *both* its
flanking incident edges seamed). It is only when **two adjacent incident edges**
are both seamed that the single chamfer edge running directly between their two
ring verts picks up the seam (mechanism (1) via §6.7.1.1), so a seam can cross
the cap from one incident edge to the next **only** where two incident edges are
already seamed — and this is *not* the parameter-gated bridging of mechanism (2),
which is inert for vertex bevel; it is the unconditional contiguity copy.

## 6.7.3 Isolated single-edge edge bevel: the parameter is inert too

For one **isolated** beveled edge (§7 — neither endpoint shared with a second
beveled edge), each endpoint has exactly **one** beveled edge meeting it. The
junction-bridging count at each endpoint is one, which still fails mechanism
(2)'s "two or more" precondition. So `mark_seam` / `mark_sharp` are again inert
for the isolated single edge.

As in §6.7.2, the seam / sharp flags that *do* appear come from mechanism (1):
the strip's two long edges and the endpoint-absorbed segments inherit the seam /
sharp of the original edges they descend from via the §6.5-style attribute copy
and its corner-segment contiguity correction, with the surviving non-`E` faces'
own edges keeping their own flags. A seam on the beveled edge `E` itself
therefore re-appears on the strip edges that descend from `E`'s re-stitched
faces, but no flag is *bridged* anywhere new — there is no second beveled edge
to bridge to.

## 6.7.4 Multi-edge junction edge bevel: where `mark_seam` / `mark_sharp` fire

The single-segment regime in which the parameters do something is the **edge
bevel at a multi-edge junction** (§7.6): a vertex `v` where **two or more**
beveled edges meet. The bevel replaces the corner with a **ring of boundverts**
closed by the junction patch (§7.6.1 / §7.6.3). The exact geometry the bridging
rule rides on must be stated precisely, because the rule routes flags along
*specific* patch edges and getting the route wrong over-flags the whole ring.

**The boundvert ring and its two edge classes.** A junction of `s` beveled edges
in disk order `g_0, g_1, …, g_(s-1)` produces a cyclic ring of boundverts. There
is **one boundvert `B_k` per angular sector** — the sector lying *between* two
consecutive beveled edges `g_k` and `g_(k+1)` (§7.6.1). So each beveled edge
`g_k` has a boundvert on **each** of its two disk-sides: `B_(k-1)` on the side it
shares with `g_(k-1)`, and `B_k` on the side it shares with `g_(k+1)`. The
patch's boundary edges then split into two kinds:

- **Strip-arrival edges** (the *long* edges). Each beveled edge `g_k` arrives at
  `v` as a strip whose two long edges descend from `g_k`'s two re-stitched faces
  and terminate at `g_k`'s two flanking boundverts `B_(k-1)` and `B_k`. These are
  the surviving / re-pointed edges of mechanism (1) (§6.7.1), and they inherit
  `g_k`'s own seam / sharp **unconditionally** — they carry `g_k`'s flag whenever
  `g_k` is flagged, with or without `mark_seam`.
- **Inter-boundvert patch edges** (the *short* corner edges). The patch face is
  the n-gon `B_0, B_1, …, B_(s-1)`; its sides are the **direct** boundvert-to-
  boundvert edges `(B_(k-1), B_k)`. The side `(B_(k-1), B_k)` is the one that
  *spans across beveled edge `g_k`* — it joins `g_k`'s two flanking boundverts
  directly. These are the edges `mark_seam` / `mark_sharp` decide.

`mark_seam` (resp. `mark_sharp`) flags the **single direct patch edge spanning a
beveled edge** precisely when that beveled edge sits in a *gap* between two seamed
beveled edges. It does **not** route the seam the long way around the ring, and
it does **not** flag the patch edges spanning the seamed edges' *own* sides (those
sides are where two seamed strips already meet, so the seam is continuous through
the shared boundvert with no extra patch edge needed). The precise rule:

1. **Walk the beveled edges in disk order** `g_0, g_1, …, g_(s-1)` around `v`
   (the same sector order that produced the boundverts, §7.6.1).
2. **Identify the gaps.** A *gap* is a maximal run of consecutive **unseamed**
   beveled edges `g_i, g_(i+1), …, g_j` that is **flanked on both sides by a
   seamed disk edge** — i.e. the walk leaves the run and immediately meets a seamed
   edge at each end. (A run of unseamed edges that is *not* closed off by a seamed
   edge on both sides — for instance every edge unseamed, or a junction with only
   one seamed edge — is not a gap and bridges nothing.)

   **The delimiter is any seamed disk edge; the *count* is over beveled edges
   only.** Stated in full generality, because a junction may carry **unbeveled
   legs** (§7.6.1) as well as beveled edges and the two tests treat them
   differently:

   - **Delimiting.** *Every* edge of `v`'s disk is asked "are you seamed?". A
     seamed edge ends the run it reaches and anchors the next span — **whether or
     not it is beveled**. A seamed unbeveled leg is therefore a genuine delimiter.
   - **Counting.** Only **beveled** edges add to the gap's length `m`. An
     **unseamed** unbeveled leg is simply skipped: it neither ends the run nor
     lengthens it.

   Every fixture this guide pins leaves the legs unseamed, so on those the two
   tests coincide with the naive reading ("a gap is flanked by seamed *beveled*
   edges") and legs are invisible. They are invisible only while unseamed —
   flagging a leg restructures the junction's gaps. The general form above is
   restated, and its consequences worked out, in §6.7.5.3 step 1.
3. **Bridge each gap by its direct patch edges.** For a gap `g_i … g_j`, set the
   flag on the patch edge spanning **each** beveled edge in the gap: the edges
   `(B_(i-1), B_i)`, `(B_i, B_(i+1))`, …, `(B_(j-1), B_j)` — that is, the
   contiguous chain of `j − i + 1` direct patch sides running from `g_(i-1)`'s
   **forward-side** boundvert `B_(i-1)` to `g_(j+1)`'s **backward-side** boundvert
   `B_j` (forward / backward in the §7.6.1 disk-walk sense). This is
   the **short arc** of the ring directly across the gap, *not* a traversal of
   the whole ring. (For a multi-segment bevel each such patch side is a run of
   profile segments and the flag rides the whole run — out of scope here, §8.)

The effect: if seamed beveled edges `A` and `C` flank a single unseamed beveled
edge `B` in disk order, the **one** patch edge spanning `B` — the direct edge
between `A`'s near boundvert and `C`'s near boundvert (the two boundverts that
flank `B`) — becomes seamed, so the seam runs `A`'s strip → (that single bridge)
→ `C`'s strip unbroken. The two *other* patch edges of a 3-edge junction (the
sides spanning `A` and `C` themselves, where their seamed strips already meet at a
shared boundvert) stay **unflagged**. Routing the seam the long way around — over
`A`'s and `C`'s own patch sides as well — would flag the *entire* boundvert ring
and is wrong: BMesh flags only the single direct gap-spanning segment.

A junction where **all** beveled edges are seamed has no gap (every run of
unseamed edges is empty) so `mark_seam` flags **no** patch edge — the seam is
already carried around the ring by the strip-arrival edges of mechanism (1), each
seamed edge's two long edges, with no patch edge involved. A junction with
**no** seamed beveled edges likewise has nothing to bridge. The parameter only
flags patch edges when seamed and unseamed beveled edges are **interleaved**, and
even then only the patch edges spanning the *unseamed* gap edges.

**Worked example — the decorated cube corner (3-edge junction).** Bevel the three
edges of cube vertex `v0` (`[1,-1,-1]`): `g_0 = e04` (toward `[1,-1,1]`),
`g_1 = e03` (toward `[1,1,-1]`), `g_2 = e01` (toward `[-1,-1,-1]`) in disk order,
`offset = 0.25`, `affect = EDGES`. The junction's patch is the triangle of three
boundverts (`s = 3`, §7.6.3), one per sector:

```
   boundvert ring (the patch triangle), one B per sector:

        B_2 ────────── B_0        sectors (B_k between g_k and g_(k+1)):
          \           /             B_0 in g_0|g_1 sector  = [1, -0.75, -0.75]
           \         /              B_1 in g_1|g_2 sector  = [0.75, -0.75, -1]
            \       /               B_2 in g_2|g_0 sector  = [0.75, -1, -0.75]
             \     /
              B_1               patch sides (each spans the beveled edge between
                               its two boundverts' sectors):
                                 (B_0, B_1) spans g_1 = e03   <- the gap edge
                                 (B_1, B_2) spans g_2 = e01
                                 (B_2, B_0) spans g_0 = e04
```

Seam `e01` and `e04`, with `e03` the unseamed beveled edge between them.

- **`mark_seam` ON.** `e03 = g_1` is the single unseamed beveled edge, flanked by
  the seamed `g_0 = e04` and `g_2 = e01` — a length-1 gap. The bridging rule flags
  the **one** patch edge spanning `g_1`: the direct edge between `g_1`'s two
  flanking boundverts `B_0` (`[1,-0.75,-0.75]`) and `B_1` (`[0.75,-0.75,-1]`).
  *Only that single patch edge `(B_0, B_1)` is flagged.* The other two patch sides
  — `(B_1, B_2)` spanning `e01` and `(B_2, B_0)` spanning `e04` — stay
  **unflagged** (those are the seamed edges' own sides, where their strips already
  meet). Plus mechanism (1) flags the four long strip-arrival edges descending
  from the seamed `e01` and `e04`. Total seamed: the four long edges **+ the one
  direct bridge** `(B_0, B_1)`.
- **`mark_seam` OFF.** No patch edge is flagged. The four long strip-arrival edges
  of `e01` and `e04` still carry the seam (mechanism (1) is unconditional), but the
  seam visibly **stops** at the boundverts `B_0` and `B_1` — there is no patch edge
  joining them, so the seam does not cross the `e03` gap.

So `mark_seam` ON vs OFF differs by **exactly one edge** — the single direct
patch segment `(B_0, B_1)` across the `e03` gap. This is the contrast the §9 A/B
pin captures, and it is emphatically **not** the full boundvert ring: an
implementation that flags all three patch sides (the whole ring `(B_0,B_1)`,
`(B_1,B_2)`, `(B_2,B_0)`) over-bridges and disagrees with BMesh on two edges.

**Generalisation — the ≥ 4-edge junction.** At a junction of four beveled edges
the same rule pins both the "consecutive" and "shortest arc" subtleties. The
bullets below are the representative 4-edge instances of the general invariant
stated in the closing paragraph:

- **Two opposite seamed edges** (e.g. a grid-interior vertex whose four beveled
  edges run in two opposite pairs, with the two seamed edges opposite each other in
  disk order). Opposite seamed edges split the ring into **two**
  separate length-1 gaps (one on each side), and **both** gaps are bridged — each
  by the single direct patch edge spanning its gap edge. The seam becomes a closed
  loop around the ring: seamed-edge → bridge → seamed-edge → bridge → back. So
  "opposite seamed edges bridge *both* arcs," not one and not neither.
- **Two adjacent seamed edges** (the two seamed edges consecutive in disk order)
  meet directly at the boundvert in the sector *between* them — that sector's
  boundvert is the shared meet point, so the gap on that short side is **length
  zero** and bridges nothing. The *other* side (the long arc through the two
  unseamed edges) is a length-2 gap flanked by the two seamed edges, and is
  bridged by its **two** consecutive direct patch sides. So the seam runs the long
  way *only because the short way has no gap to bridge* — the rule still bridges
  the unique gap, the gap just happens to be the longer arc here.
- **Three seamed edges** (one unseamed) is a single length-1 gap flanked by two of
  the three seamed edges; its single spanning patch edge is bridged, the other
  patch sides stay unflagged.

In every case the invariant is the same: **bridge the direct patch edge spanning
each beveled edge that lies in a gap (a maximal unseamed run flanked by seamed
edges on both sides); bridge nothing else.** "Shortest arc" and "consecutive" are
both consequences of this single criterion — a gap is by construction the run of
*unseamed* edges between two seamed ones, and its spanning patch edges are the
direct ring sides across exactly those unseamed edges.

`mark_sharp` runs the identical rule on the smooth bit (bridging the sharp across
gaps of non-sharp beveled edges). The two are independent: a junction can bridge a
seam without bridging a sharp and vice-versa.

This single-segment junction bridging is the base case. The **multi-segment
extension** — where each bridged span is a *run* of profile segments rather than
one flat segment — is distilled in §6.7.5; the **terminal** crossing case is
distilled there too (§6.7.5.4), and the **miter** crossing cases are distilled
to implementable depth for both the single-face reflex miter (§6.7.5.4 cases
(1)–(3)) and the multi-face reflex miter (case (4)), with the mechanism-(2) ring
walk's exact form (and its termination clause) in case (5) and the inner miter in
case (6). The load-bearing result there:
a miter's **fill chain is a corner run**, so it inherits the flag under mechanism
(1)'s unconditional §6.7.1.1 AND rather than under `mark_seam` / `mark_sharp`.
