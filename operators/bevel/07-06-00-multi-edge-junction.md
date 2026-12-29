# 7.6 The single-segment multi-edge junction

A **junction** is a vertex `v` where **two or more beveled edges meet**. Each
arriving beveled edge sheds a strip (§7.1), and at `v` those strips must be
stitched into one coherent patch instead of each closing off independently as a
terminal corner (§7.5). This subsection documents the junction for the
**single-segment** regime only: `segments == 1`, `offset_type == OFFSET`,
default profile, no miters. That regime keeps the junction patch a **single flat
n-gon** and is fully implementable from this section. The other `offset_type`
modes are §7.9. The pieces that only appear once `segments ≥ 2` (the vertex-mesh
patch fill and the profile geometry) and the miter reshaping (`miter_outer` /
`miter_inner` / `spread`) are §8's; §7.6.7 lists where each one is documented.

The junction is the analogue, for *edges*, of the vertex-bevel cap (§5): just as
a beveled vertex grows a ring of boundary verts capped by one face, a junction
grows a ring of **boundverts** capped by one patch face. The differences are
that the boundverts come in pairs contributed by the arriving strips (not one per
edge), and that each boundvert's position is the *meet* of the offset lines of its
**two flanking beveled edges** — a local pairwise 2-line solve (§7.6.2), not a
fit over all the incident faces — rather than a plain slide.

## 7.6.1 Boundverts and their interleaving in disk order

Walk the disk of `v`. The walk alternates incident edges and the faces between
them; classify each incident edge as **beveled** (in the bevel selection,
manifold, §2.1) or **unbeveled**.

"Walk the disk" here means the **winding walk of §3.2 / §7.6.2**, not a traversal
of the stored disk cycle of
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §4.2. That cycle is
insertion-ordered and carries no orientation; it gives you the incident-edge
**set**. The *order* below is **constructed** by stepping edge → face-that-leaves-
along-it → that face's other `v`-edge. The walk's direction is load-bearing —
§7.6.2's signed quantities and §8.3.0.3's donor rule are both stated in it — so
read the *"sense of the disk walk"* note at the head of §7.6.2 before relying on
any ordering below.

> **One thing the stored cycle *does* decide.** It contributes nothing to the
> *cyclic* order — that is constructed, as above. But it is what fixes where that
> cyclic order **starts**: the ring's index 0 is seeded from the stored cycle, not
> from geometry. That is [§7.6.1.2](#ring-origin), and **two** separate rules read
> it:
>
> - the **pipe predicate** of §8.3.4.1 condition 2 / §8.5.5.5(f.1) step 2 → (f.6),
>   which returns "the *first*" of three consecutive boundverts in ring order and
>   thereby names the pipe axis; and
> - the **ring-spanning attribute donors** of §6.6 — the three table rows marked
>   **(anchor)** (the vertex cap, the endpoint / junction patch / terminal fill,
>   and the odd-`segments` centre n-gon), each of which takes its whole face block
>   from the representative face of *the ring's first boundvert*. §6.6.1.2 is the
>   statement that this makes those donors non-invariant; §7.6.1.2 is the
>   statement of *what* the first boundvert actually is.
>
> The two consumers differ in consequence, not in mechanism: a wrong origin costs
> the pipe predicate a rotated corner cap (§7.6.1.2) and costs the donor rows a
> different — but equally legitimate — incident face.

The junction produces one **boundvert** per *gap between consecutive beveled
edges in disk order* — i.e. one boundvert sits in each angular sector bounded on
one side by a beveled edge and on the other by the next beveled edge going around
the disk. Concretely, walking the disk and visiting the beveled edges in order
`g_0, g_1, …, g_(s-1)` (where `s` is the number of beveled edges meeting at
`v`), there is exactly one boundvert `B_k` in the sector that runs from `g_k`
forward (in disk order) to `g_(k+1)` (indices mod `s`). So a junction of `s`
beveled edges has **`s` boundverts**, arranged in a cycle `B_0, B_1, …,
B_(s-1)` matching the cyclic order of the sectors around the disk.

> **The sector cycle closes even when the fan does not — an open fan gives `s`
> boundverts, not `s − 1`.** When one or more of `v`'s faced spokes is radial-1 the
> disk order is an **open fan** with a faceless **gap** step (§7.6.1.1's second
> bullet). The sector containing that gap is bounded by beveled spokes on both
> sides exactly like every other sector, and it carries a boundvert exactly like
> every other sector: the "one boundvert per pair of consecutive beveled spokes"
> rule consults *which beveled spokes bound the sector*, never *whether the sector
> has faces inside it*. The `indices mod s` wrap above is therefore a real step,
> not an assumption of closure — on a **single** open fan it is precisely the step
> that crosses the gap, since §7.6.1.2's origin puts `g_0` at the first beveled
> spoke after the gap and `g_(s-1)` at the last one before it. (With several gaps
> — a multi-run disk — the gap-containing sectors need not be the wrap one, but
> each behaves the same way and the count is still `s`.) What the gap *does* change is the fill laid over that
> sector, which is a separate question — and beware that §8.3.0.2.2, the section
> §7.6.1.1 defers the open-fan fill to, is written for the `s == 1` **terminal**
> and says nothing about the junction count. Worked at `s = 3` in
> [§7.6.1.2](#ring-origin)'s half-disc example, whose third sector runs
> `6 → 7 |gap| 1 → 2`.

[![Around v, the counterclockwise walk runs g0, g1, u, g2, g0. The strips of g0, g1 and g2 share sides B2–B0, B0–B1 and B1–B2 of one triangle. The unbeveled edge u ends at B1.](../../assets/illustrations/bevel-junction-patch-light.webp)](../../assets/illustrations/bevel-junction-patch-light.webp)

*Both views look at the junction from outside and crop the strips
short of their far ends. The heavy lines mark the three selected spokes
above and the patch boundary below. With equal offsets and `loop_slide`
off, the offset lines of `g1` and `g2` meet below the old line of `u`
in this fan. From its fixed left end, `u` slopes down to that one
corner, `B1`.*

<details markdown>
<summary>Text diagram</summary>

```
   disk around v, s = 3 beveled edges (g0, g1, g2),
   one unbeveled edge u between g1 and g2.
   Viewed from OUTSIDE the surface; (⊙) = walk-oriented normal, out of page,
   so the walk g0 -> g1 -> g2 runs COUNTER-CLOCKWISE on the page
   (same viewpoint and same sense as §6.6.1.1's fan diagram).

             g1
               \          . B0      B0 sits in sector (g0 -> g1)
                \       /           B1 sits in sector (g1 -> g2), CONTAINS u
                 \    /             B2 sits in sector (g2 -> g0)
   u -------------*-------------- g0
        . B1     /  (⊙)  \          each gi has a boundvert on EACH of its
                /          . B2     two disk-sides: on its FORWARD side (the
              g2                    sector the walk enters next) sits B(i);
                                    on its BACKWARD side sits B(i-1). So gi
                                    connects B(i-1) to B(i).
```

</details>

Each beveled edge `g_k` therefore has a boundvert on each of its two disk-sides:
on its **forward** side — the sector the walk enters *after* `g_k` — sits `B_k`;
on its **backward** side sits `B_(k-1)`.

> **A note on "right" and "left".** This document (§7.6.2's meet-point, §7.6.4's
> per-edge-end offsets, §8.9's miter reposition) calls the forward side of `g_k`
> its **right** side and the backward side its **left**. Read those two words as
> **pure synonyms for forward / backward in the disk-walk sense** — they are
> walk-relative labels, and nothing in this document depends on their handedness.
> They are *not* a claim about which hand the sector falls on under any particular
> viewpoint: under the viewpoint the diagrams use (observer outside the surface,
> walk-oriented normal out of the page, walk running counter-clockwise), the
> forward sector of `g_k` is in fact on your anatomical **left** as you stand at
> `v` and face outward along `g_k`. The labels survive that mismatch because every
> rule stated with them — "`g_k`'s right offset meets `g_(k+1)`'s left offset" —
> is really the statement "the two flanking edges' offset lines are each pushed
> **into the sector between them**", which is handedness-free. Section §7.6.2's
> *"sense of the disk walk"* note gives the one construction that actually does
> depend on getting this right, and states it in forward/backward terms.

These two boundverts are exactly the **two strip verts** the edge
`g_k` sheds *at this endpoint* (§7.1 item 1) — the strip vert into the face on
`g_k`'s forward side is `B_k`, the one into the face on its backward side is
`B_(k-1)`. So
"the strip of `g_k` arrives at `v`" and "boundverts `B_(k-1)` and `B_k` are the
near corners of that strip" are the same statement. Where a single isolated edge
closed both its endpoint strip verts into a terminal fill (§7.5), at a junction
each strip vert is *shared* with the neighbouring strip's near corner through the
boundvert it lands on.

**Unbeveled edges in a sector** do not get their own boundvert. They sit
*inside* one sector (between two consecutive beveled edges) and are absorbed:
the single boundvert of that sector is the meet point that the unbeveled edge(s)
slide toward, and the unbeveled edge's face(s) join the patch at that boundvert.
(This is the disk-order "join to the appropriate juncture point" rule: an
unbeveled leg contributes no new ring vert, only a face that terminates on the
sector's boundvert.) If `loop_slide` is set and a sector contains exactly one
"silhouette" unbeveled edge, the boundvert is instead slid *onto* that edge —
that placement variant is **distilled in §8.8** (the firing condition, the
meet-on-the-leg placement, and the irregular-junction regime where it differs
from the §7.6.2 meet); the foundational junction (`loop_slide` off) places every
boundvert by the meet solve of §7.6.2.

## 7.6.1.1 Which spokes count at a junction — the face-bearing disk, applied

The `n` this subsection is about — **`n` as §8.3.0.2 uses it**, where it is that
section's boundvert count `n − 1`, its sector count and its ring size, all three
of them terminal (`s == 1`) quantities — is the **face-bearing disk valence of
§7.2.1**, the number of incident spokes with radial count ≥ 1, and nothing else.
Note what is *not* in that list: §7.6.1 does not use `n` at all. Its ring length
is the beveled-spoke count **`s`**, and the blockquote below exists to keep those
two symbols from being read as one. §7.2.1 is the definition of `n`; this
subsection is only its junction-shaped reading, so that a reader who arrived at
§7.6 does not have to reconstruct it:

> **Two counts, two regimes — do not read `n` as the ring length.** This
> subsection's `n` is the *disk* valence; it is **not** in general the length of
> the boundvert ring, and which of the two governs a ring depends entirely on how
> many spokes are beveled:
>
> - **`s ≥ 2`, the junction (§7.6.1, §7.6.1.2).** The ring has exactly **`s`**
>   boundverts, one per beveled spoke, and every unbeveled faced spoke is
>   *absorbed* into the one sector containing it. `n` does not enter the ring
>   length at all. A partially-beveled valence-12 junction with four beveled
>   spokes has a **4**-ring, not a 12-ring.
> - **`s == 1`, the terminal (§7.5, §8.3.0.2).** There is no sector cycle to
>   count: the single beveled spoke sheds two flanking boundverts and *each*
>   non-adjacent unbeveled leg gets its own, giving **`n − 1`** boundverts. This
>   is the only regime in which an unbeveled faced spoke carries a boundvert, and
>   it is the regime the `n − 1` formula above is stated for.
>
> The bullets below are about *membership* in the disk and its cyclic order —
> which spokes exist for the walk to visit — and are common to both regimes. Only
> the second bullet's parenthetical about a leg's *own* boundvert is
> regime-specific, and it is flagged as such.

- Every **beveled** spoke bounds two sectors and contributes two boundverts' worth
  of constraint (§7.6.2); every **unbeveled but faced** spoke is either a
  sector-bounding leg with its own boundvert (a leg of §8.3.0.2 — the **terminal**
  reading, `s == 1` only) or is absorbed inside a sector (§7.6.1 — the **junction**
  reading, `s ≥ 2`, and the only one available there) — but either way it is *in*
  the disk and *in* the cyclic order.
- A **radial-1 boundary** spoke is a faced spoke and behaves exactly as above; what
  its presence changes is that the disk order becomes an **open fan** with one
  faceless **gap** step, which is a fill question, not a membership question
  (§8.3.0.2.2) — and, at a junction, not a **count** question either: the sector
  spanning the gap carries a boundvert like any other, so `s ≥ 2` gives `s` of
  them on an open fan just as on a closed one (§7.6.1's note on the gap-spanning
  sector). Note the scope of the deferral: §8.3.0.2.2 is the `s == 1` **terminal**
  section, so it settles the open-fan *fill* only for the terminal.
- A **radial-0 wire** spoke is *absent* from the junction's disk. It bounds no
  sector, is absorbed into none, takes no boundvert, and does not raise `n`. There
  is no such thing as "a leg the fill does not span": no boundvert, no leg. Its
  entire interaction with the bevel is the post-pass of **§8.3.0.4**, which runs
  after every ring is final and re-attaches it — do not skip that section, because
  the junction vertex it hangs off is consumed and an edge cannot outlive an
  endpoint.

<a id="ring-origin"></a>

## 7.6.1.2 Where the ring starts — index 0, the traversal origin, and the partially-beveled junction

§7.6.1 fixes the boundvert ring **up to rotation**. It says which sectors exist,
which boundvert sits in each, and in what cyclic order they run — but it does not
say *which* sector is `B_0`. For almost everything the operator does, that
omission is harmless: the meet solve (§7.6.2), the width reconciliation (§7.6.4),
the per-sector profile chains (§8.2.2) and every fill in §8.3 / §8.5 are stated
per sector or per consecutive pair, and are invariant under rotating the labels.

It stops being harmless the moment a rule says **"the *first*"** in ring order,
and **two** rules in this document do:

1. **The pipe predicate** — §8.3.4.1 condition 2, reached from §8.5.5.5(f.1)
   step 2 as **(f.6)**. It returns *the first* of three consecutive boundverts and
   thereby names the pipe **axis**, so it is both count- and position-bearing. On
   a ring that carries two collinear pairs — the flat 4-way cross — the two
   candidate axes sit one ring step apart, so an origin off by an **odd** number
   of steps selects the wrong one and the whole corner cap comes out rotated a
   quarter turn, with every other quantity (census, clamp magnitudes, the
   preserved along-axis coordinate) intact.
2. **The ring-spanning attribute donors** — the three §6.6 table rows marked
   **(anchor)**: the vertex cap (§5), the endpoint / junction patch / terminal
   fill (§7.5, §7.6.3, §8.3.0.1, §8.3.0.2) and the odd-`segments` centre n-gon
   (§8.5). Each takes its entire per-face attribute block from the representative
   face (§6.6.1) of **the ring's first boundvert**, so the origin selects the
   donor. A wrong origin here does not misplace a vertex: it hands the new face a
   different — but equally legitimate — incident face's material slot and layer
   values. [§6.6.1.2](06-06-material.md#anchor-divergence) is the statement that this makes those
   donors non-invariant under mesh isomorphism; **this** subsection is the
   statement of what the first boundvert actually *is*, and §6.6.1.2 defers here
   for it.

Index 0 is therefore not a labelling nicety; it is part of the specification.

**Three facts from §7.6.1 the origin rule is stated on top of.**

1. The ring has exactly **one member per beveled spoke** (absent miters, §8.9).
   Unbeveled spokes contribute **no** boundvert and no placeholder: each is
   absorbed into the one sector that contains it, and shares that sector's
   boundvert as both of its own flanking boundverts. So at a partially-beveled
   junction the ring length is the beveled-spoke count `s`, never the disk
   valence, and an unbeveled spoke cannot shift a ring index *by sitting in the
   ring*. It can still move the **origin**, because the scan that finds the
   origin steps over unbeveled spokes — that is the one channel through which a
   partially-beveled junction differs from a fully-beveled one here.

   <a id="ring-two-regimes"></a>

   > **This is the `s ≥ 2` half of §7.6.1.1's two-regime split — read it there if
   > the two sections look like they disagree.** §7.6.1.1 says the ring size is
   > the face-bearing disk valence `n` and that an unbeveled faced spoke may be
   > "a sector-bounding leg with its own boundvert"; that sentence is the
   > **terminal** (`s == 1`) reading, where the ring is `n − 1` long and every
   > non-adjacent leg does carry a boundvert (§8.3.0.2). At a **junction**
   > (`s ≥ 2`) — the whole subject of this subsection — no unbeveled spoke ever
   > carries one, and the ring length is `s`. The two counts coincide only on a
   > fully-beveled junction, where `s == n`.

2. The traversal direction is the disk-walk sense of §7.6.2 — the constructed
   winding walk, not a traversal of a stored edge cycle.
3. Boundvert `B_k`'s **own** beveled spoke is the one that *closes* its sector,
   `g_(k+1)`, not the one that opens it. That is the `+1` in the pipe test's
   `+1 / +3` boundvert↔spoke offsets: `B_k` is named by the spoke pair
   `(g_(k+1), g_(k+3))`, and the axis the test returns is the direction of
   `g_(k+1)`.

**The origin is read off the junction's *stored* edge order, not off geometry.**
This is the part an implementor cannot guess and cannot derive from the corner's
shape. Three steps:

```text
   RING ORIGIN at junction v:

   1. SEED.  Scan v's incident edges in the order the mesh STORES them: START AT
             v's DISK ANCHOR and run FORWARD around the disk, wrapping once.
             (The anchor is the first-attached-wins entry point of
             ../RADIAL_EDGE_STRUCTURE.md §6.5, "The disk's anchor edge" — NOT the
             disk walk of §7.6.2, and not any geometric order.)
                - if any faced spoke is radial-1 (an open-fan end), the seed is
                  the LAST such spoke in that scan;
                - otherwise the seed is the FIRST BEVELED spoke in that scan.
             The radial-1 clause OUTRANKS the beveled clause: a later radial-1
             spoke displaces an already-chosen beveled seed, but a later beveled
             spoke never displaces anything.

   2. ARRAY. Build the disk-ordered array of the junction's spokes by walking
             the fan from the seed. MEMBERSHIP depends on the affect mode: under
             EDGE bevel the array holds the FACED spokes only (§7.6.1.1); under
             VERTEX bevel it holds EVERY incident spoke, wire spokes included
             (§7.2.1's vertex-mode box, and the Scope bullets below).
             The first step goes to whichever of the seed's fan-neighbours comes
             first in the STORED order of step 1 (a closed-fan seed has two; an
             open-fan end seed has exactly ONE, and the choice is vacuous);
             every later step is forced. Once the whole array is placed, record
             each slot's FORWARD FACE (defined just below); a slot may have none.
             Then decide orientation by an AGGREGATE, not a local test:
                - slot i casts ONE vote, read off ITS OWN forward face f_i, on
                  the pair (slot i, slot i+1) -- the wrap pair (last, 0)
                  included:
                     +1  f_i's corner at v LEAVES along slot i's spoke and
                         ARRIVES along slot i+1's, i.e. the step i -> i+1 agrees
                         with the §7.6.2 walk sense;
                     -1  f_i carries the two spokes any OTHER way;
                      0  ABSTAIN -- and ONLY when slot i has NO forward face;
                - SUM the scores. REVERSE the array iff the sum is STRICTLY
                  NEGATIVE. A sum of zero does NOT reverse.
             Reversing exchanges every spoke's forward/backward flanking faces
             along with its slot -- see the note below.
                - unreversed  =>  the seed sits in slot 0;
                - reversed    =>  the seed sits in the LAST slot.

   3. ORIGIN. Scan that array for the first beveled spoke, starting at its LAST
             slot, then wrapping to slot 0, slot 1, ...  That spoke is g_0.
             B_0 is the boundvert of the sector that OPENS at g_0, so B_0's own
             spoke is g_1 — the next beveled spoke forward.
```

<a id="forward-face"></a>

**What a slot's *forward face* is, and why the vote has only one abstain arm.**
The voter is **not** "some face containing both spokes". It is slot `i`'s own
**forward face** — the single face recorded for the step from slot `i` to slot
`i + 1` once the array is complete, and the same forward face §8.3.4.1
condition 3 enumerates. Its definition is:

> **Forward face of slot `i`.** A face that carries slot `i`'s spoke and slot
> `i + 1`'s spoke as **consecutive** sides of its winding — they meet at the
> corner it has at `v`. If slot `i`'s spoke is non-manifold (radial ≥ 3) and more
> than one incident face qualifies, prefer one whose corner at `v` **leaves**
> along slot `i`'s spoke — that is, whose winding runs *out of* `v` along it; if
> several do, the **last** one reached in that spoke's radial cycle wins, and if
> none does, the **first** candidate reached wins. A slot has **no** forward face
> when nothing qualifies — an open fan's gap step, a join between two disjoint
> runs (see below), or, under vertex bevel, a wire slot.

Two things fall out and are worth stating as rules rather than leaving implied:

- **Consecutiveness is a property of the recorded face, not a case to test for.**
  A recorded forward face has the two spokes consecutive *by construction*, so
  "the two spokes are in `f_i` but not adjacent in its winding" is not a
  reachable state and is **not** an abstain arm. Should a backend feed the vote a
  face it did not record this way, the reference's scoring treats "both spokes
  present, not in the `i → i + 1` order" as **−1**, not as 0 — an abstain there is
  a divergence. The only 0 is *no forward face at all*.
- **The `+1` arm and the §7.6.2 walk sense are the same statement.** §7.6.2 pins
  the walk as "the next face is the one whose corner at `v` leaves along `e`, and
  the next spoke is the one that face's corner arrives along". A `+1` vote is
  precisely that configuration holding for `f_i` on the pair `(i, i + 1)`. So the
  vote is literally asking *"did step 2's walk happen to run in the §7.6.2 sense
  at this slot?"*, and the reversal is that answer being applied to the whole
  array at once. The tie-break in the definition above is the same idea one level
  down: where a non-manifold spoke offers several candidate faces, it prefers the
  one the walk sense would have entered, so the recorded face is the walk's own
  choice rather than an arbitrary member of the radial cycle.

**Step 2's orientation test is an aggregate, and that is not a detail.** Each
consecutive pair casts one vote and the *sum* decides; a single pair's verdict
decides nothing. On a consistently wound convex fan every non-zero vote agrees, so
any local test happens to give the same answer and the distinction is invisible —
which is exactly why it gets implemented as a local test and then breaks. The two
places local and aggregate part company are both documented elsewhere in this
section's neighbourhood:

- **§7.6.6's reflex sectors.** A sector wider than 180° does not flip any
  individual vote (each vote reads a *face's* winding, not the sector's angle),
  but a reflex fan is where an implementation is most tempted to substitute an
  angular test for the winding vote — and an angular test *does* flip there.
- **§7.8's inconsistently wound flanks.** Here the votes genuinely disagree with
  each other: some faces at `v` are wound one way, some the other. The aggregate
  takes the majority; a local test takes whichever pair it happened to look at,
  which on such a fan is a coin toss keyed on the stored order.

**The zero case is decided, not undefined.** A sum of exactly zero — an even split
on an inconsistently wound fan, or a fan with no faces contributing a vote at all
— leaves the array **unreversed**, i.e. the seed stays in slot 0 and step 3's
last-slot scan starts at the far end of the fan from the seed. The tie is broken
toward "do nothing", not toward the disk-walk sense; there is no geometric
fallback, and adding one is a divergence.

**Reversal carries the flanking-face roles with it.** Reversing the array does not
just renumber slots: it exchanges, for every spoke, which incident face is its
**forward** flank and which its **backward** flank. Those roles are what §7.6.2's
*"sense of the disk walk"* note spends three bullets on, and the cost of getting
them wrong is spelt out there — the meet-point comes out at the exact point
reflection of the right answer, an error at `2 × offset` scale, and the sector
normal is *invariant* under the swap so no normal-facing check detects it. So an
implementation that reverses a slot array without also swapping each entry's two
flank references has produced an array that is correctly ordered and uniformly
wrong. Do the two together, as one operation.

**When the faced spokes are not one fan.** Step 2's "every later step is forced"
holds for a closed fan and for a single open fan, where each placed spoke has
exactly one unplaced face-sharing successor. Two things break it, and each has its
own resolution:

- **The successor branches** — a non-manifold spoke at `v` (radial ≥ 3) offers
  more than one unplaced face-sharing successor. The array then takes the branch
  that places the **most** spokes; among branches that place equally many, it
  prefers one whose far end is itself face-connected back to **slot 0**, i.e. one
  that closes the fan. This is a search, not a walk, and it is the reason the
  fan-ordering step is not simply linear-time on a pathological disk.
- **The faced spokes fall into two or more disjoint face-connected runs** — a
  bowtie-style pinch at `v`, or an interior spoke whose faces do not bridge to the
  rest. The array is then the **concatenation of the runs**: walk the current run
  from its seed until it is exhausted, then choose the next run's seed *over the
  spokes not yet placed* and append its walk, repeating until every faced spoke
  is placed.

  **A later run's seed rule is not step 1's** — this is a real asymmetry and worth
  pinning: it is the **first** remaining radial-1 spoke in stored order if any
  remains, else the **first** remaining spoke in stored order. Two differences
  from step 1: the radial-1 preference takes the *first* rather than the *last*
  such spoke, and there is no beveled preference at all (the beveled clause
  belongs to the initial seed only).

The step-2 orientation aggregate is computed over the **whole** array, wrap pair
included — the joins between runs are precisely the pairs that contribute a zero
vote — and a reversal reverses the whole array, not each run separately.
Everything downstream (step 3's last-slot scan, the ring indexing) reads that
single array and needs no further special case. The one thing worth flagging is
that the *order of the runs themselves* is a stored-order artefact even more
thoroughly than the within-run order is, so a multi-run junction's origin is
correspondingly less reproducible across backends.

Step 3's **"start at the last slot"** is the whole hazard. It is the difference
between this rule and the obvious alternative ("scan from slot 0"), and the two
disagree **exactly when the array's last slot is beveled** — at which point the
origin moves by one whole ring step, an odd number. A ring rotation by an *even*
number of steps is survivable on a 4-ring (a 2-step rotation maps each collinear
pair onto itself); a one-step rotation swaps the two pairs, which is precisely
the failure this section exists to prevent.

**The rule without slot indices.** Steps 2 and 3 above are written in terms of an
array because that is the shape an implementation reaches for, but nothing about
the rule needs one, and reading it index-free is the surest way not to bake in an
off-by-one. Write `pred(x)` for the spoke immediately **before** `x` in the fan's
cyclic order, where *that order is the **final, post-orientation** one* — the
direction step 2 selected (unreversed: the walk's own direction; reversed: its
opposite), with an open fan's two ends joined across its faceless gap to close the
cycle. Anchor `pred` there and **not** on "the §7.6.2 walk sense": the two agree
whenever the walk sense is defined, but the zero-sum case — an even split on an
inconsistently wound fan, or a fan with no face voting at all — is precisely where
it is *not* defined, and that is the case an index-free restatement has to
survive. (This is the same substitution the multi-run parenthetical below makes
when it reads "the fan's cyclic order" as the concatenated array's cyclic order.)
Then the whole of steps 2 and 3 is:

```text
   scan_start := seed        , if the fan walk came out reversed
                 pred(seed)  , otherwise

   g_0        := the first BEVELED spoke at or after scan_start,
                 walking FORWARD in the fan's cyclic order
   B_0        := the boundvert of the sector that OPENS at g_0
```

This is the specification; the array is its illustration. It holds whether the
seed is beveled or not, whether the fan is open or closed, and — reading the
"fan's cyclic order" as the concatenated array's cyclic order — whether the disk
carries one face-connected run or several. Two consequences fall straight out and
are worth stating separately:

- **On a closed fan, where step 1's seed is always beveled**, the scan terminates
  at its start or one step later:

  ```text
     closed fan, beveled seed:
         walk came out reversed    ->  g_0 = the seed
         walk came out unreversed  ->  g_0 = pred(seed), if that spoke is beveled;
                                       else the seed.
                                       pred(seed) here = the seed's neighbour
                                       BACKWARD in the FINAL array order, i.e. the
                                       LAST spoke the walk placed -- the seed's
                                       other fan-neighbour, not the one step 2's
                                       first step went to.
  ```

- **On an open fan, whose seed is a radial-1 boundary spoke and therefore
  *never* beveled** (§2.1 admits only manifold edges into the selection), the scan
  does not terminate anywhere near the seed, and this is the case where the whole
  array has to be held in mind. It is worked below, together with the negative
  result that falls out of it.

**Worked example — the flat 12-spoke fan.** Take the closed fan §8.3.4.1's
witness table uses: hub `v`, twelve spokes numbered `1 … 12` counter-clockwise at
30° intervals, one triangle per adjacent spoke pair. **The build is part of the
example** — the stored order is not a property of the shape, so an example that
does not state how the shape was built states nothing reproducible. Assume the
canonical closed-fan build: triangle `k` (for `k = 0 … 11`) is created with the
vertex listing

```text
   [ hub, spoke_(k+1), spoke_((k+1) mod 12 + 1) ]
```

and the twelve triangles are created in `k` order. That is exactly the
`disk_fan(n)` fixture of
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §6.5 **Worked example
A**, whose hub anchor that section derives from first principles.

The hub's *stored* order then comes out **`2, 1, 3, 4, 5, …, 12`**, and both halves
of that are derived, not asserted:

- **Why the anchor is spoke 2, not spoke 1.** A face create mints its perimeter
  edges **closing-edge-first** — the edge from the listing's *last* vertex back to
  its *first*, ahead of the edges in listed order — so triangle `0 = [hub, 1, 2]`
  mints the hub's spoke **2** before its spoke **1**. §6.5's *"Why a face-create's
  edge-mint order, not the face's vertex order, fixes the anchor"* is the general
  statement; Worked example A is this fixture. The hub's disk anchor is therefore
  spoke 2 (first-attached wins, §6.5).
- **Why the rest run `1, 3, 4, …, 12`.** Walking forward from the anchor visits
  the incident edges in **attachment** order (§6.5). Triangle 0 attaches spoke 2
  then spoke 1; every later triangle `k ≥ 1` attaches exactly one new hub spoke —
  its closing edge, spoke `k + 2` — and re-uses the previous one. Triangle 11
  `= [hub, 12, 1]` attaches nothing new.

Neither half is recoverable from the corner's geometry, which is the point.
Running the three steps:

- **Any ring containing spoke 2.** The seed is spoke 2. Its backward neighbour
  (spoke 1) precedes its forward neighbour (spoke 3) in the stored order, so the
  walk runs clockwise and the array is reversed; the seed lands in the last slot
  and step 3 finds it immediately. `g_0 = 2`.
- **A ring containing spoke 1 but not spoke 2.** The seed is spoke 1. Its forward
  neighbour (spoke 2) precedes its backward neighbour (spoke 12) in the stored
  order, so the walk runs counter-clockwise, the array is *unreversed*, and its
  last slot holds spoke 12. `g_0 = 12` when spoke 12 is beveled, else `g_0 = 1`.
- **Any other ring.** The seed is the ring's lowest-numbered beveled spoke
  `m ≥ 3`; spoke `m − 1` precedes spoke `m + 1` in the stored order, so the walk
  is clockwise, the array is reversed, and `g_0 = m`.

Applied to the fifteen two-collinear-pair rings of that fan — each a pair of
diameters `{a, b, a+6, b+6}` with `1 ≤ a < b ≤ 6` — the axis the pipe test
returns is the direction of `g_1`:

```text
   beveled spokes        g_0    axis = g_1    why g_0 is what it is
   1 /  2 /  7 /  8       2         7          spoke 2 present -> seed 2, reversed
   1 /  3 /  7 /  9       1         3          seed 1, unreversed; last slot 12 unbeveled
   1 /  4 /  7 / 10       1         4          seed 1, unreversed; last slot 12 unbeveled
   1 /  5 /  7 / 11       1         5          seed 1, unreversed; last slot 12 unbeveled
   1 /  6 /  7 / 12      12         1          seed 1, unreversed; last slot 12 BEVELED
   2 /  b /  8 / b+6      2         b          spoke 2 present -> seed 2, reversed   [b = 3..6]
   3 /  b /  9 / b+6      3         b          seed 3 (2 and 1 absent), reversed     [b = 4..6]
   4 /  b / 10 / b+6      4         b          seed 4 (2, 1, 3 absent), reversed     [b = 5, 6]
   5 /  6 / 11 / 12       5         6          seed 5 (2, 1, 3, 4 absent), reversed
```

**Nine printed rows, fifteen rings.** The rings are the diameter pairs
`{a, b, a+6, b+6}` with `1 ≤ a < b ≤ 6`, so there are `5 + 4 + 3 + 2 + 1 = 15` of
them. The five `a = 1` rows are spelt out individually because they are the ones
that differ from each other; the `a = 2`, `a = 3` and `a = 4` rows are
**schematic**, each standing for the `4`, `3` and `2` rings its bracketed `b`
range enumerates, because every choice of `b` behaves identically — the seed
depends only on which of the ring's spokes comes first in the stored order, and
for `a ≥ 2` that is always spoke `a` itself. The last row, `5 / 6 / 11 / 12`, is
the single `a = 5` ring and is fully concrete: it carries no `b`.

The axis is a **line**, so spoke `k` and spoke `k + 6` name the same one: row 1's
`g_1 = 7` and row 5's `g_1 = 1` are both the `0°/180°` axis.

**Second worked example — the open fan, whose seed is *always* unbeveled.** Every
ring above has a beveled seed, so step 3 terminates at or one step past the seed
and the rest of the array never gets read. The case the section title advertises —
the partially-beveled junction where the *seed itself* is not in the bevel
selection — is the one where a reader has to hold the whole array in mind, and on
an open fan it is not an option but a certainty. Step 1's first clause makes a
**radial-1** spoke the seed whenever one exists, and a radial-1 spoke can never be
beveled: the selection admits only manifold edges (§2.1), so a boundary edge is
filtered out before the junction is ever built. **An open fan's seed is therefore
unbeveled, always** — the beveled clause of step 1 is dead code on an open fan.

Take the half-disc: hub `v`, spokes `1 … 7` at 30° intervals spanning 180°, six
triangles `[hub, spoke_k, spoke_(k+1)]` for `k = 1 … 6`, created in `k` order.
Spokes 1 and 7 are radial-1 (the fan's two boundary ends); spokes 2 … 6 are
interior and beveled edges must come from those. Bevel spokes **2, 4, 6** — a
three-beveled-spoke junction, `s = 3`.

- **Stored order.** By the same closing-edge-first reasoning as above, triangle 1
  attaches spoke 2 then spoke 1, and each later triangle attaches one new spoke:
  `2, 1, 3, 4, 5, 6, 7`.
- **Step 1 — seed.** Two faced spokes are radial-1: spokes 1 and 7. The first
  clause fires and takes the **last** of them in stored order, so the seed is
  **spoke 7** — unbeveled, as it must be. (The beveled clause never runs: it is
  the *else* arm.)
- **Step 2 — array.** Spoke 7 is a fan end, so it has exactly **one**
  fan-neighbour, spoke 6; the "whichever comes first in stored order" clause is
  vacuous. The forced walk is `7, 6, 5, 4, 3, 2, 1`. Its six face-bearing
  consecutive pairs each vote `−1` (the walk runs against the faces' winding) and
  the wrap pair `(1, 7)` spans the fan's faceless gap and abstains, so the
  aggregate is `−6 < 0` and the array **reverses** to `1, 2, 3, 4, 5, 6, 7` — with
  every spoke's forward/backward flank references swapped along with it. The seed,
  spoke 7, now sits in the **last** slot.
- **Step 3 — origin.** The scan starts at the last slot: spoke 7, unbeveled. It
  wraps to slot 0: spoke 1, also unbeveled. Slot 1: spoke 2, **beveled**. So
  `g_0 = 2`, and `B_0` is the boundvert of the sector that opens at spoke 2 and
  closes at spoke 4 (absorbing spoke 3); `B_0`'s own spoke is `g_1 = 4`.

The corollary this yields, the counterpart to the closed-fan one above — and it is
a **negative** result worth having explicitly, because it tells you which fixtures
cannot test the hazard:

```text
   single open fan:
       both fan ends are radial-1, so BOTH slot 0 and the LAST slot hold
       unbeveled spokes, whichever way the array came out.

       => step 3's last-slot start always falls through to slot 0 and then
          scans forward, i.e. it reaches the SAME g_0 a naive "scan from
          slot 0" would.

       => the last-slot hazard CANNOT be observed on a single open fan.
          g_0 = the first beveled spoke from slot 0 forward, full stop.
```

So the last-slot start is a **closed-fan** phenomenon (and, in principle, a
multi-run one — a concatenated array's last slot is the end of its *last* run,
which need not be a boundary spoke). What the open fan still contributes, and why
it is worked here, is the other half of the section's subject: the seed is
unbeveled, so step 3 genuinely traverses the array — three slots and a wrap in the
example above — rather than resolving at the seed. An implementation that shortcuts
step 3 to "the seed, or its backward neighbour" (correct for a closed fan, per the
first corollary) returns spoke 7 or spoke 6 here, and both are wrong.

**Two wrong readings, two opposite fingerprints — do not fuse them.** The fifteen
closed-fan rings above separate the two most tempting shortcuts *numerically*,
and in opposite directions. Both are worth tabulating before the diagnosis
checklist below uses them.

- **"Scan from slot 0" fails on TWELVE of the fifteen.** Per the last-slot rule
  stated above (*"the two disagree exactly when the array's last slot is
  beveled"*) — and on this fan a beveled last slot is the common case, not the
  exception. Every ring whose array came out **reversed** parks its (beveled, by
  construction) seed in the last slot: that is row 1 plus every `a ≥ 2` ring,
  `1 + 4 + 3 + 2 + 1 = 11` of them. Add `1/6/7/12`, whose *unreversed* array ends
  on beveled spoke 12, and the count is **twelve**. Only `1/3/7/9`, `1/4/7/10`
  and `1/5/7/11` agree — the three whose unreversed array ends on unbeveled spoke
  12. Concretely on `1/2/7/8`: seed 2, walk clockwise `2, 1, 12, …, 3`, reversed,
  so the array is `3, 4, …, 12, 1, 2`. A slot-0 scan therefore first meets spoke
  **7** and returns that, while step 3 starts at the last slot and returns spoke
  **2**. Neither answer is spoke 1.
- **"The lowest-numbered beveled spoke" fails on TWO of the fifteen.** This is
  the *other* naive reading — a geometric/labelling summary rather than an array
  scan — and it is the one that reproduces **thirteen** rings and then breaks on
  exactly `1/2/7/8` (it says spoke 1; the origin is spoke **2**) and `1/6/7/12`
  (it says spoke 1; the origin is spoke **12**).

The two are not variants of one mistake and they do not fail on the same rings:
`1/2/7/8` and `1/6/7/12` defeat *both*, but the twelve-vs-two split is what tells
them apart. Neither disagreement is ever geometric; it is the stored order, the
last-slot scan, or the `+1` association.

**What this means for a backend that keeps its own edge order.** The origin is
not recoverable from the corner's shape, so matching it is a matter of matching
the bookkeeping. In descending order of likelihood, the three things that go
wrong:

- **The scan start.** A ring built by *"scan my own disk-ordered spoke list from
  index 0 for the first beveled spoke"* is the single most likely mismatch: it
  agrees with step 3 whenever the array's last slot is unbeveled and is off by
  one ring step whenever it is beveled. Its fingerprint is a **majority wrong** —
  twelve of the 12-fan's fifteen rings — with no geometric predictor separating
  the three survivors. This is *not* the "minority wrong" fingerprint; see the
  next bullet, which is its numerical opposite.
- **The lowest-numbered / first-selected beveled spoke.** A ring built by *"start
  at whichever beveled spoke has the smallest index / was selected first"* is the
  other common shortcut, and it is the one that gets a **majority right** —
  thirteen of fifteen, failing only on `1/2/7/8` and `1/6/7/12`. A backend that
  agrees with the reference nearly everywhere and breaks on a small, geometrically
  unremarkable handful is this one, not the slot-0 one.
- **The array's origin and orientation.** Even with the last-slot scan, the array
  itself has to start where step 1's seed puts it and run in the step-2 sense, or
  "the last slot" names a different spoke. A seed or orientation error that is
  *uniform* across the fixture rotates every ring, so its fingerprint is **all
  fifteen wrong**.
- **The `+1` association.** `B_k`'s own spoke is its sector's *closing* spoke
  (fact 3 above). Reading it as the opening spoke rotates every axis answer by
  one step in the other direction — also **all fifteen wrong**, which on a
  two-pair ring makes it indistinguishable from a uniform origin error. Those two
  share a fingerprint and have to be ruled out by inspection, not by counting.

Tabulated, so the four can be told apart from a failure list alone:

```text
   FINGERPRINT on the 12-fan's fifteen two-collinear-pair rings

     reading                          matches   exceptions
     ------------------------------   -------   --------------------------------
     steps 1-3 (the reference)        15 / 15   --
     lowest-numbered beveled spoke    13 / 15   1/2/7/8 and 1/6/7/12
     scan from slot 0                  3 / 15   ONLY 1/3/7/9, 1/4/7/10, 1/5/7/11
                                                agree -- the other twelve do not
     uniform seed/orientation error    0 / 15   every ring rotated   } shared
     "+1" read as the OPENING spoke    0 / 15   every ring rotated   } fingerprint
```

There is no tolerance and no tie-break to fall back on: two collinear pairs on
one ring are *both* exactly anti-parallel, so nothing geometric separates them
and the ring order is the entire arbitration.

**Scope — the two rings this does *not* describe.** The three-step rule above is
the `affect == EDGES`, two-or-more-beveled-edges junction of §7.6. The other two
ring constructions start differently:

- **Vertex bevel (`affect == VERTICES`, §3–§5).** Three differences from the
  three-step rule, and the third is the one that is routinely mis-stated as "step
  2 is unchanged". All three bear on one quantity: slot 0 of the resulting array
  **is** §6.6.1.1's head edge `e[0]`.

  - **Step 3 disappears.** Every incident spoke gets its own boundvert —
    beveled/unbeveled is not a distinction there — so there is nothing to scan
    *for*, and the ring simply starts at the array's **slot 0**. No last-slot
    scan, and therefore none of the last-slot hazard above.
  - **Step 1 loses its beveled clause.** The seed is the last radial-1 spoke in
    stored order if the fan is open, and **otherwise the disk anchor itself**
    (`../RADIAL_EDGE_STRUCTURE.md` §6.5) — the first-attached edge, which is where
    the stored-order scan begins and so is trivially its first element.
  - **Step 2's *membership* widens: wire spokes are full array members.** This is
    the real divergence, and it is the one place §7.6 and §7.2.1 will look like
    they contradict each other if this is skipped. Under edge bevel a radial-0
    wire is *absent* from the array entirely (§7.6.1.1's third bullet). Under
    vertex bevel it is **in** it: §7.2.1's vertex-mode box is the definition —
    a wire shares a face with nobody, so it can never sit inside a face-connected
    chain, and it is appended **where the chain runs out** (at the closing seam on
    a closed fan, in the gap on an open one). The walk, the vote and the reversal
    then run over that wider array unchanged in *form*: a wire slot has no forward
    face and so abstains (score 0) — and so does the slot immediately *before* it,
    whose step lands on the wire — while reversal reverses the whole array, wires
    included.

  Two consequences, and both of them land on slot 0 — i.e. on `e[0]`, i.e. on
  the vertex cap's donor:

  - **Reversal can put a wire in slot 0.** A closed fan whose array came out
    `[faced …, wire]` reverses to `[wire, faced …]`. Slot 0 is then a wire spoke,
    whose boundvert has **no flanking face at all**, so `prev_face` — the donor
    §6.6.1.1 reads off `e[0]` — is undefined rather than merely
    construction-dependent. That is the *starved boundvert* of §6.6.1's wire
    degeneracy (the vertex-mode paragraph there, and §7.2.1's box flags the same
    spoke from the other side); follow §6.6.1's route out of it — for the
    ring-spanning fills the seam override of §6.6.1.4 pre-empts it, because a wire
    leg is an unconditional condition-(1) seam.
  - **The seed itself can be a wire.** Step 1's vertex-mode fallback is the disk
    **anchor**, and nothing stops the anchor from being a wire: on a corner whose
    first-attached edge was a wire, the seed is that wire, the array opens on it,
    and an *unreversed* walk leaves it in slot 0 — the same starved-donor
    situation, reached without any reversal. A backend that filters wires out of
    its spoke list before choosing a seed will silently pick a different `e[0]`
    here.

  With that said, the anchor-to-origin path is short: on a closed fan `e[0]` is
  the seed itself when the array came out **unreversed**, and the seed's
  **forward neighbour in the final (post-reversal) array order** when it
  reversed — equivalently, the *other* of the seed's two fan-neighbours from the
  one step 2's first step went to, since reversal parks the seed in the last slot
  and the array's cyclic successor of the last slot is slot 0. Read "forward"
  there as *forward in the oriented array*, never as *forward in stored disk
  order*; the two coincide only when the walk came out unreversed.
- **A single beveled edge at the junction (`s == 1`, the terminal of §7.5).** The
  terminal *does* have a ring, and it *does* have a pinned origin — §8.3.0.2
  defines both (its members are `[chain rung 0 … chain rung segments, leg vert 1 …
  leg vert (n−3)]`, and its traversal origin is `start`), and the §6.6 donor table
  names "the ring's first boundvert" for the terminal fill exactly as it does for
  the junction patch. So this is not an exception to the machinery; steps 1 and 2
  run unchanged, and step 3 resolves **trivially** — with only one beveled spoke,
  the scan finds it wherever the array puts it, so no last-slot hazard exists.

  What *is* different is one step of the association, and it is worth stating
  precisely because it is the asymmetry this subsection exists to record:

  ```text
     junction (s >= 2):  B_0 is the boundvert whose sector OPENS at g_0
                         (so B_0's own beveled spoke is g_1)

     terminal (s == 1):  B_0 = `start` is the boundvert whose sector CLOSES at
                         the single beveled spoke E
                         (so B_0's own beveled spoke is E itself, and B_0 is the
                          meet of E's PRECEDING leg with E)
  ```

  Both are consistent with fact 3 above — in each case `B_0`'s own spoke is its
  sector's *closing* spoke — but they are anchored one step apart relative to the
  found beveled spoke: the junction's origin spoke *opens* `B_0`'s sector, the
  terminal's *closes* it. Read [the terminal leg-numbering
  convention](08-03-00-02-terminal-fill.md#terminal-leg-numbering) next: it counts `leg_1 … leg_(n−3)` forward
  from `end` in the ring's traversal sense, and getting that enumeration backwards
  emits a self-intersecting fill with the right vertex count.
