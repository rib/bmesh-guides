# 7.8 Inconsistently-wound flanks — the one-sided strip

Everything in §7.1–§7.7 assumes the beveled edge's two flank faces are **wound
consistently** across it: walking each face's loop cycle, the two traverse the
shared edge in **opposite** directions (the contiguity condition of
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §6.2). When they are
not — when both loop cycles run the shared edge the *same* way — the strip
construction does **not** produce the symmetric two-sided strip of §7.1. It
produces a **one-sided** strip: at each endpoint, one of the two strip verts is
placed exactly **on the original endpoint**, at zero effective offset, and only
the other one slides.

This is not a special case anywhere in the algorithm. There is no
"inconsistent-winding" branch. The one-sided result falls out of two rules that
are already stated — the sign convention of the leg meet (§7.5.1) and the
zero-offset span clamp (§7.5.2) — interacting. This subsection states the trigger
in computable terms, the topology that results, and how it composes with
`segments` and with the attribute rules. An implementation aiming at parity must
reproduce it; it is reachable from any mesh a user can build.

## 7.8.1 The trigger: a flank whose winding disagrees with its endpoint's orientation

Two quantities decide it, both local to a single endpoint.

**(a) The endpoint's rotational orientation.** Every beveled endpoint stores its
incident edges in a rotational order around the vertex (the disk walk of
§7.6.1). Each stored entry carries, besides the edge, the **two flanking-face
slots** for that edge — the face on the sector *preceding* it in the order and
the face on the sector *following* it (§6.6.1's `prev_face` / `next_face`). The
stored order has a handedness that the disk walk does not fix; the operator
normalises it before any placement runs.

*What is counted.* One ballot per **sector**, i.e. per adjacent pair of entries
in the stored cyclic order (entry `i` with entry `i+1`, wrapping the last back to
the first). The face consulted for a sector is the one already recorded in that
sector's flanking-face slot — the *following*-side slot of the earlier entry.

*What the ballot measures, in loop-cycle terms.* This is the part an implementor
cannot guess. Within that sector face, find the **loop whose edge is the earlier
entry's edge** and the **loop whose edge is the later entry's edge**. There is at
most one of each: a face traverses a given edge once. Now ask a purely
loop-cycle question — is the later edge's loop the **immediate predecessor** of
the earlier edge's loop in that face's loop cycle? Equivalently: does stepping
`next` once from the later edge's loop arrive at the earlier edge's loop? If yes
the ballot is `+1`; if no (they are adjacent the other way round) it is `−1`. The
"same sense" being measured is therefore not against any geometric normal — it is
the face's own loop-cycle direction compared against the stored order's direction
of travel from entry `i` to entry `i+1`.

*What abstains.* A sector with no recorded face casts nothing. So does a sector
whose recorded face somehow presents no loop for one of the two edges. Abstention
is a zero contribution, not a `−1`.

*What the sign means, and what a flip does.* Sum every ballot. A **strictly
negative** total means the stored order runs against the majority of the incident
faces' own loop cycles, and only then is the stored order **reversed**. Zero — a
tie — changes nothing, and neither does a positive total. After a reversal the
entries appear in the opposite cyclic sequence, and each entry's two
flanking-face slots must **swap with it**: the invariant to preserve is that the
sector lying between positions `i` and `i+1` after the reversal is still the
sector that lay between those same two edges before it. Every entry's
preceding-slot and following-slot exchange roles, including the entry that stays
in place when the count is odd. An implementation that reverses the sequence but
leaves the slots as they were will read every sector's face off by one and get
the §7.8.2 sign test wrong on *consistently*-wound meshes too.

*Valence 1.* An endpoint with a single incident edge has no adjacent pair and so
no sector at all. There is nothing to vote on and no normalisation step; the
stored order is trivially what it is. The vote is skipped outright below valence
2.

On a consistently-wound mesh every sector face votes the same way, so the total
is `±(number of face-sectors)` and the normalisation is decisive. On an
inconsistently-wound one the ballots disagree.

**(b) Which flank disagrees.** After normalisation, a flank face either agrees
with the endpoint's orientation or it does not. The per-face predicate is the
**same ballot as (a), read for one sector instead of summed**: take the sector
the flank fills — for a terminal, the sector between the beveled edge `E` and
one of its two legs — and ask (a)'s loop-cycle question of that one sector. A
`+1` ballot is *agrees*; a `−1` is *disagrees*. Nothing new is measured; (b) is
just (a)'s per-sector term after the sum has already decided whether to reverse
the stored order.

When the beveled edge's two flanks are inconsistently wound with each other,
**exactly one of them disagrees at each endpoint** — they cannot both agree,
since they disagree with each other. That flank is the one that collapses.

*Why a combinatorial ballot settles a geometric sign test.* The two are the same
question asked twice, and the bridge is worth stating mechanically, because it is
the one step §7.8.2 assumes rather than derives. The sign test of §7.8.2 builds
its local normal as a **cross product of two edge directions taken in a fixed
order** — the earlier entry's direction crossed with the later entry's, "earlier"
and "later" meaning position in the (now normalised) stored rotational order, and
**both directions taken pointing outward from the endpoint**.

> **Operand order versus §7.5.1's pseudocode — a deliberate double negation.**
> §7.5.1 computes `cross(second_dir, first_dir)`: *later* crossed with *earlier*,
> apparently the opposite order. The two agree, because §7.5.1 binds `first_dir`
> pointing **into** the endpoint while `second_dir` points **out** of it. Writing
> `u_earlier` and `u_later` for the outward rays along the earlier and later
> edges, `first_dir = −u_earlier` and `second_dir = u_later`, so
> `cross(second_dir, first_dir) = cross(u_later, −u_earlier)
> = cross(u_earlier, u_later)` — earlier-outward
> crossed with later-outward, exactly as stated here. The operand swap and the
> direction reversal cancel. Do **not** "fix" either expression to match the
> other without also flipping the corresponding direction convention.

Which of the sector's two bounding edges is *first* in that product is therefore
decided by the stored order alone. Swapping the two operands negates the cross
product, so a sector whose face traverses its two bounding edges in the sequence
*opposite* to the stored order yields a local normal pointing to the other side
of that face's supporting plane. That is exactly what the ballot detects: a `−1`
sector is one where the face's own loop cycle runs the two edges against the
stored order's direction of travel, hence one whose edge-cross normal lands on
the far side of the sector face's normal — and hence one where §7.8.2's
`dot(local_normal, sector_face_normal) < 0` test fires and flips. The
combinatorial vote and the geometric dot product are two readings of a single
handedness, which is why the operator can settle the sign by loop-cycle
inspection before any coordinate is touched.

> **The equivalence holds only at a convex sector.** The argument above rests on
> §7.6.2's fact that a face's interior sweeps *positively* about the walk-oriented
> normal from its outgoing to its incoming edge — which is true only while that
> sweep is **under 180°**. At a **reflex** sector (wedge angle over `180°`, as
> viewed from the outward side) the sweep exceeds a half-turn, so `cross(u_earlier, u_later)`
> lands on the far side of the sector face's normal even though the loop cycle's
> winding is unchanged. Ballot and dot product then **part company**: the ballot
> reads `+1` (agrees) while `dot(local_normal, sector_face_normal) < 0` fires and
> flips.
>
> This is not a defect in the sign test — the flip is *wanted* at a reflex corner,
> because there the perpendicular must be pushed to the opposite side to stay on
> the inward side of the corner, and the reference operator flips there
> deliberately. What it means is that the geometric sign test is **not** a pure
> winding test: it is a handedness test that fires on *either* a mis-wound flank
> *or* a reflex wedge, and on a reflex-and-mis-wound sector the two causes cancel
> and it does not fire at all. So the combinatorial shortcut of this subsection —
> "predict which flank collapses by counting ballots" — is valid only when the
> sectors involved are convex. The reflex junctions of §8.9.1 / §8.9.2 are
> first-class in this document, so check the wedge before relying on the ballot.
> None of §7.8's fixtures combine a reflex sector with inconsistent winding, so
> the combined case is **unpinned** here.

Two regimes follow from the vote:

- **Decisive vote (≥ 3 face-sectors at the endpoint).** The
  inconsistently-wound face is outvoted by its neighbours, so the orientation
  settles on the majority and the **minority (mis-wound) face is the
  disagreeing flank, deterministically**. On a closed shell with one reversed
  face, every endpoint of every edge of that face collapses on the *reversed
  face's* side.
- **Tied vote (exactly 2 face-sectors at the endpoint — the beveled edge's own
  two flanks and nothing else).** The two votes cancel, no normalisation
  happens, and the stored order keeps whatever handedness the disk walk
  happened to have. *Which* flank disagrees is then decided by the endpoint's
  stored disk order, not by geometry — and the two endpoints of the same edge
  decide **independently**, so they can disagree. See §7.8.3 for the twisted
  topology that results — and for the strip's **winding**, which the same side
  labels fix without reference to either flank, this being the one configuration
  where no flank is available to wind against — and §7.8.6 for what it costs in
  pinnability.

## 7.8.2 Why the disagreeing flank collapses

Recall the terminal leg meet (§7.5.1): each strip vert is the meet of the
beveled edge's offset line against the adjacent unbeveled leg's line, and the
*sideways* direction that pushes `E`'s offset line off the edge is built from a
local normal whose **sign** is fixed against an orientation reference. That
reference is **per sector**: it is the normal of the face filling the sector the
meet is being computed in, and only when there is no such face does it fall back
to the endpoint's **vertex normal**.

> **Relation to §7.5.1's sign paragraph.** §7.5.1 now states this reference in
> the same terms — sector face normal, direct vertex-normal fallback — so there
> is nothing to override here. The point worth repeating is *why* the choice is
> invisible on ordinary meshes: whenever the incident faces agree, every one of
> them lies in the outward hemisphere, so the sector normal and any surrogate
> for it pick the same branch. Under inconsistent winding they no longer agree,
> and only the **sector face's own normal** gives the reference the operator
> actually uses. Do not substitute an average of the incident face normals: that
> averaging recipe belongs to the near-parallel branch (§7.5.1's box), and on a
> mis-wound flank it cancels towards the wrong hemisphere or towards zero.

For the disagreeing flank, that sector face's normal points to the *opposite*
side of the surface from the one the endpoint's orientation implies. The sign
test therefore flips the local normal, the perpendicular flips with it, and
`E`'s offset line is pushed off the edge **into the other flank's half-plane**
instead of into its own.

> **This describes regime 3 (§7.5.1).** Under regime 2 — a shallow direction
> angle with a sector face — **no sign test runs at all**: the sector face's
> normal *is* the plane normal, and on a mis-wound flank that normal already
> points to the wrong side. The push therefore lands in the same wrong half-plane
> by construction rather than by a failed test. Wherever this subsection says "the
> sign test flips", read "regime 3 flips via the sign test; regime 2 arrives
> flipped".
>
> **What does *not* carry over verbatim is where the meet lands.** Regime 2 is the
> only branch that makes the terminal's two lines genuinely skew (§7.5.1), and the
> `fR` sector is precisely the one whose leg `q` is the disk **successor**, so `E`
> is the first line there and the meet lands on **`E`'s offset line**, not on
> `q`'s line extended. The collapse still happens, and for the same reason, but the
> reason has to be read off the **projection** rather than off containment — see
> the re-derivation immediately below, which is written to cover both regimes.

The meet with the leg is still computed, and it lands **behind the endpoint** —
on the far side of `a` from the leg — because the leg runs away from the edge on
the near side while the flipped offset line has been pushed to the other side
entirely. Stated in the terms §7.5.2 actually clamps in: the meet's **along-leg
projection `s_leg` comes out negative**. The leg carries offset 0, so the §7.5.2
clamp is armed on exactly that input, `s_leg < 0` fails the span test, and the meet is
snapped to the **nearer end of the leg** — which is the endpoint `a` itself.

**This argument is regime-independent, and deliberately so.** It does not depend on
the meet lying on the leg's line, which is true only where the leg is `E`'s disk
**predecessor**:

- In the `fL` sector the leg `p` *is* the predecessor, so it is the first line and
  the meet does land on `p`'s own line — the familiar reading, and the one Panel A
  draws.
- In the `fR` sector the leg `q` is the **successor**, so `E` is the first line and
  the meet lands on `E`'s offset line, laterally `offset` away from `q`'s line. It
  is *not* "on `q`'s line extended backwards". Under regime 3 the two lines are
  coplanar and the distinction is invisible (the meet is the crossing either way);
  under regime 2 it is real.

In **both** cases the clamped quantity is the same projection `s_leg = dot(meet − a,
q_vec) / |q_vec|²`, which is negative whenever the flipped push has thrown the meet
behind `a`, and which §7.5.2 shows is the same number whichever of the two
closest-approach points you measure it from. So the collapse follows for regime 2
and regime 3 alike, and the panels below can be read as planar schematics of both.

The two panels below draw **one sector at a time**, because the sign reference is
per sector and the two sectors of a mis-wound edge behave differently. The
endpoint is `a`; the beveled edge `E` runs from `a` down the page to `b`; the
unbeveled leg `p` leaves `a` to the left, the unbeveled leg `q` leaves `a` up and
to the right. `fL` is the sector between `p` and `E`; `fR` is the sector between
`E` and `q`.

```
Legend
  ───  ╱   an unbeveled leg, drawn along its own infinite line
  │        the beveled edge E, from a down to b
  ┊        E's offset line for the sector under discussion — E's line
           translated sideways by `offset`, in the direction the sector's
           sign test chose
  ●        a strip vert: the meet, whose along-leg projection lands INSIDE
           the leg's own span (0 ≤ s_leg ≤ 1)
  ✗        the meet, whose along-leg projection lands OUTSIDE it (here
           s_leg < 0)
  aL       the name of Panel A's meet point — the strip vert the fL sector
           mints at endpoint `a`; it labels the `●` on the line above, which
           sits one column to the right of the label's own first character
  ✔        marks the in-span verdict: the span clamp of §7.5.2 tested this
           meet's along-leg projection against the zero-offset leg's span
           and did NOT fire
  ▶        (Panel B only) the span clamp firing: the arrow runs from the
           out-of-span meet to the vertex it is snapped to
```

```
Panel A — the fL sector (agreeing flank; identical in the consistent case)

   p ────●───────a
        aL       │
         ┊       │ E
         ┊       │
         ┊       b

  E's offset line (┊) is pushed LEFT, into fL's own half-plane.
  p is the disk PREDECESSOR here, so p is the first line and the meet aL
  lands on p's own line — at 0 < s_leg < 1, in span. ✔
  No clamp fires.  This is the ordinary §7.5.1 terminal meet.

  (Same regime-2 caveat as Panel B, mirrored.  This 2-D panel draws aL at
  the CROSSING of p's line with E's offset line (┊), which is exact only
  where the two are coplanar — regime 3, or any planar terminal.  Under
  regime 2 the lines are skew: aL is still exactly on p's line — that is
  what the first-line rule guarantees, and it is the part this panel is
  making — but it sits laterally off ┊ by an `offset`-scale amount, so do
  not read the drawn ┊-intersection as its position.)
```

```
Panel B — the fR sector when fR is MIS-WOUND

                           q
                         ╱
                       ╱
                     ╱
                   ╱
         ┊       a
         ┊     ╱ │
         ┊   ╱   │ E
         ┊ ╱     │
         ✗       b

  fR's own face normal points to the opposite side of the surface, so the
  sign test flips and E's offset line (┊) is pushed LEFT again — into fL's
  half-plane — instead of right into fR's.

  q's line still runs through a; the diagonal below a is that same line
  EXTENDED BACKWARDS past the endpoint.  The meet ✗ sits down there, BEHIND
  a — its along-leg projection onto q is NEGATIVE.  (This 2-D panel draws ✗
  at the crossing of the two lines, which is exact under regime 3 and under
  any coplanar terminal.  Under regime 2 the lines are skew and ✗ is instead
  the closest-approach point on E'S OFFSET LINE — q is the disk successor
  here, so E is the first line — laterally `offset` off the diagonal.  The
  projection onto q, and therefore the verdict below, is identical either
  way; §7.5.2 property (2).)  q carries offset 0, so the clamp is armed:

         ✗ ────▶ a

  snap to the nearer end of q's span, which is a itself.  The fR strip
  vert is minted at a's coordinates — bodily on a, lateral component
  discarded (§7.5.2 property (3)), which is why the collapse is exact and
  not merely "near a".
```

In the consistently-wound case Panel B is the mirror of Panel A: the offset line
is pushed **right**, meets `q`'s line between `a` and `q`, and lands in span with
no clamp — the symmetric two-sided rung of §7.1. The collapse is entirely the
consequence of Panel B's flipped push.

So the disagreeing flank's strip vert is a real, freshly created strip vert that
happens to sit at the original endpoint's coordinates. **The original endpoint
is still killed** — §7.1 item 5 is unchanged; the endpoint's position is
*reproduced*, not the element retained. No canonical form built from topology
and position can distinguish the two readings, but an implementation that
"keeps" the endpoint element instead of minting a coincident strip vert will
diverge on element identity and on the attribute rules of §5.2.3 / §7.7.

The clamp snaps to the *nearer* end of the leg, so when the offset exceeds the
leg's length the snap can instead land on the leg's **far** vertex. That is the
same overshoot behaviour §7.5.2 already describes and it is not special to this
subsection.

## 7.8.3 The resulting topology

Per endpoint, the strip's rung shrinks from "two slid verts straddling the edge"
to "one slid vert and the endpoint's own position". The rung is therefore only
**half-width** and lies entirely on the agreeing flank's side.

**One vert element per rung end, shared by everything that touches it.** This is
the single most load-bearing implementation fact in this subsection, and it is
not special to inconsistent winding — it is §7.1's general rule, restated here
because the collapse makes it easy to get wrong. Each endpoint mints exactly
**one new vert element per boundary position** in its ring, and *every* face that
needs that position — the strip, and each rebuilt flank — is stitched onto the
**same element**. In particular the collapsed rung end, sitting at the original
endpoint's coordinates, is **one** vert: the strip uses it, and the rebuilt flank
whose corner lands there uses **that very element**, not a second coincident vert
of its own. Minting two is the classic wrong turn, and it is silent — the
positions look right, the face count looks right, and only the vertex and edge
counts (and the watertightness) betray it. On the two-quad fixture below, two
verts per collapsed end would give 12 V instead of 8.

What the whole strip looks like depends on whether the two endpoints collapsed
the *same* flank or *opposite* flanks — the §7.8.1(b) regimes:

**Same flank at both ends (the decisive-vote case).** The strip is a clean quad
of width `offset` lying wholly inside the agreeing flank. The disagreeing flank
is rebuilt with its corners at their original positions — i.e. it comes out
**unchanged**. The visible result is a bevel that ate one face and left the
other alone. It is a valid, edge-connected mesh: the strip's long edge on the
collapsed side runs between the two collapsed rung-end verts, and by the sharing
rule above those are the *same two elements* the rebuilt flank uses for that
side of itself — so the strip and the untouched flank genuinely share **one edge
element**, and nothing cracks. The **count delta is identical to the consistent
case** — same `V`, `E`, `F` — and only the positions differ. Beveling one edge
of the reversed face of
[`Fixture::cube_one_face_inverted`](../../../bmesh-compat-tests/src/fixtures.rs) at
`offset = 0.2` gives `10 V / 15 E / 7 F`, exactly as the plain `cube()` does,
but with both strip verts on the reversed face's side sitting at the unmoved
corner positions.

**Opposite flanks at the two ends (reachable only in the tied-vote case).** The
strip is *twisted*: its two rungs lie on opposite sides of the original edge
line. What that costs topologically cannot be read off the picture alone — it
follows from the rule below, which is what actually fixes the strip quad's two
long sides.

Naming: the original endpoints `a` at `(1, 0)` and `b` at `(1, 1)` are **killed**
(§7.8.2), so no output vert is `a` or `b`. The four rung-end verts are called
`sA` / `cA` at the `a` end and `sB` / `cB` at the `b` end — `s` for the *slid*
vert, `c` for the *collapsed* one, which is freshly minted **at** the killed
endpoint's coordinates. These are the same verts §7.8.2's panels name by sector:
`sA` is Panel A's in-span meet `aL` (the `fL` sector's strip vert at `a`), and
`cA` is Panel B's clamped meet at `a`; the renaming is only a switch from
naming a vert by the sector that minted it to naming it by the fate the span
clamp gave it, which is the axis §7.8.3's caveat box turns on.

### The side-label pairing rule — what fixes a rail's two ends

A strip quad has four sides of two kinds. Two of them are **rungs**: each spans
the beveled edge *across* at one endpoint, joining that endpoint's two ring
verts. The other two are **rails**: each runs the *length* of the beveled edge,
joining a rung end at `a` to a rung end at `b`. §7.1 fixes the rungs — an
endpoint's two ring verts for the beveled edge are, by construction, the two ends
of its rung — and it does state the rail *pairing* too (though not the
direction: see §7.1 item 2's caveat), as the quad
`aL—bL—bR—aR` (§7.1, items 2 and 4). What it does **not** do is state it in a
form that survives mis-winding: the `L` / `R` names presuppose a consistently-wound
flank pair, so the moment the two flanks disagree they stop naming a side at all
and the rule they encode becomes unreadable. Restated label-free, which of the
two ends at `a` a given end at `b` pairs with is a genuine two-way choice: two
rung ends at each endpoint admit two different rail pairings, giving two
different quads on the same four verts. Nothing geometric picks between them. The
rule is combinatorial, and it is **the same rule in every winding regime** — the twist below is not a different
rule, it is this rule fed differently-labelled input.

**The quantity: a rung end's side label.** At each endpoint `v`, the beveled edge
`E` occupies one entry of that endpoint's *normalised* rotational order
(§7.8.1(a)), and that entry carries the two flanking-face slots of §6.6.1 —
`prev_face(E)` and `next_face(E)`, the faces filling the sectors immediately
before and after `E` in the order. The endpoint's two ring verts for `E` take one
slot each: write

- `P(v)` — the ring vert on the `prev_face(E)` side at `v`, and
- `N(v)` — the ring vert on the `next_face(E)` side at `v`.

Every rung end therefore carries exactly one of two labels. Three properties of
the label matter:

1. It is **combinatorial and pre-geometric**. The label is fixed by the stored
   rotational order the moment the ring is laid out, before any offset line is
   solved. It is not recovered afterwards from where the vert landed.
2. The **collapse does not relabel**. A rung end that collapses onto the killed
   endpoint's coordinates (§7.8.2) keeps whichever label its slot gave it. `cA`
   is not "the collapsed one" as far as pairing is concerned; it is whichever of
   `P(a)` / `N(a)` it already was.
3. It is **normalisation-sensitive**. §7.8.1(a)'s reversal swaps every entry's
   two flanking-face slots, so reversing the order at an endpoint exchanges that
   endpoint's `P` and `N` wholesale. This is the whole coupling between §7.8.1
   and this rule, and it is why the slot swap in §7.8.1(a) is load-bearing rather
   than cosmetic.

**The predicate: a rail joins *opposite* labels.** The two rails are

```
    rail 1 :  P(a) —— N(b)
    rail 2 :  N(a) —— P(b)
```

and never `P(a)—P(b)` / `N(a)—N(b)`. Equivalently, as a face:

```rust
// The single strip quad (`segments == 1`).  `E = {a, b}` is unordered (§7.1);
// `a` here means the endpoint stored first in `E`'s own endpoint slots — a binding
// the donor sentence below needs, and nothing else does.  What fixes the quad's
// winding is the four-element ORDER below, NOT which vert the cycle starts on and
// NOT which endpoint is called `a`: relabelling `a` <-> `b` rotates this tuple by
// two positions, which is the same face walked the same way (the endpoint-symmetry
// lemma, "The rule is symmetric in the two endpoints" under "The strip's absolute
// winding" below).  The donor is likewise independent of the emission order: it is
// `prev_face(E)` read at the stored first endpoint (§6.6.1, donor table,
// "Edge-strip quad" row) — the flank on the P side of that endpoint — whichever
// vert the cycle happens to start on.
fn strip_quad(E: Edge, a: Vertex, b: Vertex) -> [RingVert; 4] {
    [ring_on_prev_side(E, a),      // P(a)
     ring_on_next_side(E, b),      // N(b)   <- rail 1 closes here
     ring_on_prev_side(E, b),      // P(b)   <- rung at b
     ring_on_next_side(E, a)]      // N(a)   <- rail 2 arrives; the rung at a
}                                  //            closes back to P(a)
```

Read around that cycle: sides 1→2 and 3→4 are the **rails** (each crossing from a
`P` to an `N`), sides 2→3 and 4→1 are the **rungs** (each staying at one
endpoint). For `segments ≥ 2` it is the two **rungs** that open out into the two
profile arcs — the profile is laid *across* the beveled edge, not along it
(§7.8.4, §8.2.2) — each arc carrying `segments + 1` verts, while the two
rails persist as the outermost two of the `segments + 1` longitudinal edges
running the length of the edge (indices `0` and `segments`), with `segments − 1`
new interior longitudinal edges between them (§6.7.5.1).
The same cross-labelling indexes the two arcs against each other: profile step
`k` counted **forward** from `P(a)` pairs with step `segments − k` counted
forward from `P(b)` — equivalently, step `k` forward from `N(b)`. At `k = 0` that
is `P(a)`–`N(b)`, rail 1, as it must be; at `k = segments` it is `N(a)`–`P(b)`,
rail 2.

**Why opposite labels, and not alike.** Because the labels are assigned by two
rotations that face each other. Each endpoint's order is a rotation *about that
endpoint*, and the sense in which `prev` precedes `next` is fixed relative to the
outward ray along `E` — which points from `a` toward `b` at `a`, and from `b`
toward `a` at `b`. The two rays are antiparallel, so a single global rotational
sense about the edge line presents with **opposite handedness** at the two ends.
The winding-based reading of §6.6.1 says the same thing without any geometry: on
a consistently-wound pair, the flank whose winding *leaves* `a` along `E` is by
definition the flank whose winding *arrives* at `b` along `E`, so it is
`next_face(E)` at `a` and `prev_face(E)` at `b`. One physical flank, opposite
labels at the two ends. Cross-label pairing is therefore exactly "follow one
flank from end to end", and like-label pairing would be the rail that cuts
diagonally across the strip.

**Why the tied vote breaks it.** The winding reading above is unavailable when
the flanks are inconsistently wound: both loop cycles traverse `E` the same way,
so at `a` *both* flanks "leave" and neither "arrives". The labels then fall back
to their primary, purely-rotational definition — `prev_face(E)` is whatever fills
the sector before `E` in the stored order — which is still perfectly well-defined
(the two sectors at `E` are distinct) but is now fixed by the stored order's
handedness alone. In the **decisive-vote** regime §7.8.1's normalisation still
pins that handedness at both ends, and it pins it to the *majority* of incident
faces at each end — which, on a shell with one reversed face, is the same global
sense at both ends, so the labels come out mirrored as usual and the rails behave
exactly as on a consistent mesh. In the **tied-vote** regime nothing is
normalised at either end, and the two ends decide independently. They can
therefore land on the **same** handedness rather than mirrored ones — and then
`P(a)` and `P(b)` sit on the *same* flank instead of opposite ones.

**Un-mirrored labels and opposite-flank collapse are the same bit.** These two
regimes are not merely observed together on this fixture; they are locked to each
other. Reversing an endpoint's stored order flips exactly one handedness bit at
that endpoint, and that single bit drives *both* consequences: it negates the
sign of every sector's ballot there (§7.8.1(b)), hence which of the two flanks
that endpoint collapses onto, **and** it swaps that endpoint's `P` / `N`
assignment wholesale (§7.8.1(a)'s slot swap, property 3 above). Flip one
endpoint's bit and you flip which flank it collapses onto *and* exchange its two
labels, together. So the labels are mirrored exactly when the two ends collapse
the **same** flank, and un-mirrored exactly when they collapse **opposite**
flanks. There is no configuration exhibiting one symptom without the other, which
is why the crack below can be predicted from either.

**The crack, derived.** A rebuilt flank face reaches the strip at exactly the two
rung ends on **its own side** — one per endpoint, by definition of the label. The
whole question is whether that pair of strip-touching verts carries two *opposite*
labels or two *alike* ones, because the strip's rails are the cross-labelled
pairs and nothing else. And that is settled by the mirroring: **a flank's pair is
cross-labelled — hence is a rail, hence watertight — exactly when the two
endpoints' labels are mirrored, and like-labelled — hence is no rail, hence the
crack — exactly when they are not.** In detail:

- *Labels mirrored* (consistent winding, or the decisive-vote case). One physical
  flank is `next_face(E)` at `a` and `prev_face(E)` at `b` (the winding reading
  above), so the two verts it touches are `N(a)` and `P(b)` — an **opposite**-labelled
  pair, which is exactly rail 2. The other flank supplies `P(a)` and `N(b)`, rail
  1. Each rebuilt flank's pair *is* one of the strip's rails, so the two share
  **one edge element**, and the surface is watertight. This is the §7.1 result,
  now derived rather than assumed.
- *Labels un-mirrored* (tied vote, opposite flanks collapsing). A flank now
  occupies the **same** slot at both ends — it is `prev_face(E)` at `a` and
  `prev_face(E)` at `b`, or `next` at both — so its pair is `P(a)`+`P(b)` (resp.
  `N(a)`+`N(b)`): **like**-labelled, precisely the pairing the rail rule
  excludes. Neither rail is any flank's pair, so **the strip shares no edge with
  either rebuilt flank**; all three faces meet only at verts. That is the crack,
  and it is a consequence of the pairing rule, not an extra rule of its own.

Two distinct implementation routes both land on that excluded like-label
pairing, and they are worth naming separately because they coincide on this
fixture but are different mistakes:

- **By position.** Building the strip quad from the four ring verts in whatever
  cyclic order yields a quad that does not self-intersect. In the twisted case
  that order joins each collapsed vert to the slid vert **on the same flank**.
- **By flank-face identity.** Keying each rail to one of `E`'s two adjacent
  faces — "rail 1 is `fL`'s rail, rail 2 is `fR`'s" — so a rail joins the strip
  vert that flank touches at `a` to the strip vert it touches at `b`. This is
  exactly the like-label pair whenever the flank occupies the *same* slot at
  both ends, which is the defining condition of the tied-vote twist.

Both are correct on any consistently-wound mesh, where a flank's slot is
mirrored between the two ends and the non-self-intersecting cyclic order is the
cross-labelled one; both fail only here. The fix for either is the same: carry
the `P`/`N` label on the rung end and pair on it, rather than re-deriving the
pairing from geometry or from face identity.

Note that collapse status is *not* the trap: "join the two collapsed
verts, join the two slid verts" happens to reproduce the cross-label rule
exactly here, because each rail's two ends share a collapse status (rail 1 is the
two collapsed verts, rail 2 the two slid ones). The symptom of either wrong
route is a strip quad with the
right four verts at the right four positions but two fewer edges in the mesh,
because each wrong rail lands on a rebuilt flank's own strip-side pair and so
re-uses that existing edge instead of minting a fresh one.

```
Twisted strip on the two-quad plane (offset 0.2, beveled edge from a at
(1, 0) to b at (1, 1)).  Only the four rung-end verts are drawn; the outer
corners of the two rebuilt quads are off-diagram left and right.

         x = 0.8         x = 1.0         x = 1.2

                        cB = N(b)        sB = P(b)
  y = 1.0                   •───────────────•     rung at b: fR agreed, so sB slid RIGHT
                            │           ╱
                            │       ╱             strip quad = P(a) · N(b) · P(b) · N(a)
                            │   ╱                             =  cA  ·  cB  ·  sB  ·  sA
                            ╳
                        ╱   │                     the sB–sA side CROSSES the cA–cB
                    ╱       │                     side here, at (1.0, 0.5) — the twist
                ╱           │
  y = 0.0   •───────────────•                     rung at a: fL agreed, so sA slid LEFT
        sA = N(a)        cA = P(a)

  RAILS (cross-labelled, run the length of the edge):
      rail 1  P(a)–N(b)  =  cA–cB   (the x = 1.0 vertical)
      rail 2  N(a)–P(b)  =  sA–sB   (the long diagonal)
  RUNGS (stay at one endpoint):
      at b    N(b)–P(b)  =  cB–sB   (top)
      at a    N(a)–P(a)  =  sA–cA   (bottom)

  The quad is self-intersecting — that self-crossing IS the twist, and it
  is why the strip appears to lie across both flanks at once.  Both ends
  labelled fL as N and fR as P: the SAME handedness, not mirrored ones,
  which is the tied vote leaving both orders un-normalised.

  fL (rebuilt) reaches its own side at both ends: N(a) and N(b) = sA and cB.
  fR (rebuilt) reaches P(a) and P(b) = cA and sB.
  Each flank's pair is LIKE-labelled; both rails are CROSS-labelled; the two
  sets are disjoint, so neither flank shares an EDGE with the strip.  The
  three faces are edge-disjoint and meet only at verts: that is the crack.
  (Mirror one end's labels — the consistent case — and fL's pair becomes
  N(a)+P(b), which IS rail 2, and the crack closes.)
```

Concretely, beveling the shared edge of
[`Fixture::two_quads_shared_edge_noncontiguous`](../../../bmesh-compat-tests/src/fixtures.rs)
(6 V / 7 E / 2 F) at `offset = 0.2` gives **8 V / 12 E / 3 F**, against the
consistent fixture's 8 V / **10** E / 3 F. The two extra edges are exactly the
crack: none of the three output faces shares an edge with another, so the twelve
face-edges are all distinct. The four rung-end positions are `sA = (0.8, 0)`,
`cA = (1, 0)`, `cB = (1, 1)`, `sB = (1.2, 1)` — one slid vert and one
endpoint-position vert per end, on opposite flanks. Note the 8 V still holds
*because* of the sharing rule: `cA` and `cB` are each a single element used by
both the strip and a rebuilt flank.

The **10 E** an implementation gets from the like-label pairing is the exact
signature of getting the rail rule wrong: same 8 V, same positions, same 3 F,
same face count — only the strip quad's cyclic order differs, and the two
"missing" edges are the two rails that the like-label pairing re-used from the
flanks instead of minting fresh. The two cycles to compare are

```
    cross-label (correct) :  cA · cB · sB · sA     rails cA–cB, sB–sA
    like-label  (wrong)   :  cA · sB · cB · sA     rails cA–sB, sA–cB
```

— the same four verts and, crucially, the **same two rungs** in both (`cA–sA` at
`a`, `cB–sB` at `b`), because §7.1 fixes the rungs and only the rails are in
question. Any candidate cycle that changes a rung has gone wrong in some other
way and is not this bug. `sA · cA · sB · cB` is the wrong cycle written from a
different starting vert; it is the same face.

> **The 12 E is not an invariant — it is a pin against a fixed construction.**
> This fixture lands in the tied-vote regime, and §7.8.6's first bullet says the
> tied-vote flank choice follows the endpoint's stored disk order, hence the
> order the mesh was built in. A mesh isomorphic to this one but constructed
> differently can collapse the **same** flank at both ends instead, which is the
> uncracked regime above: the strip then shares an edge with each rebuilt flank
> and the result is **8 V / 10 E / 3 F**, the same counts as the consistently-
> wound fixture. Both outcomes are correct behaviour. Treat 12 E as a property of
> `two_quads_shared_edge_noncontiguous` *as constructed*, never as "what
> inconsistent winding does to the edge count", and prefer the decisive-vote
> fixtures when pinning the rule itself.

Both regimes are, in the ordinary sense, *wrong-looking* output. They are also
what the operator does, and they are stable and reproducible; parity means
reproducing them, not repairing them. An implementation that "fixes" the input
by re-winding a flank first will diverge on every such mesh.

### The strip's absolute winding — which way each quad's cycle is walked

The pairing rule above fixes which rung ends share a **side**. It does not fix
the **direction** the resulting cycle is walked, and a quad walked the other way
round is a different face (§5.1) — same incidences, opposite normal, opposite
loop cycle. On any mesh outside this subsection the direction can be recovered
*after* the fact and never has to be stated: each rail is some rebuilt flank's
own strip-side pair, so winding the strip **against** that flank across the rail
they share is §5.1's radial-2 condition and settles the whole strip in one
decision. The tied-vote twist removes exactly that handle. Neither rail is any
flank's pair (the crack, above), the strip shares no edge with anything, and
there is nothing left to wind against.

So the strip's winding needs a rule that never consults a neighbour. There is
one; it is combinatorial, it reads only the side labels, and it is the **same
rule at every `segments`** — the twist does not change it, it merely removes
every other way of arriving at it.

**The rule.** Index each endpoint's profile arc **forward from that endpoint's
`P` end**. Write `A_0 … A_segments` for endpoint `a`'s arc, so `A_0 = P(a)` and
`A_segments = N(a)`, and `B_0 … B_segments` for `b`'s, so `B_0 = P(b)` and
`B_segments = N(b)`. (These are §8.3.0's profile chains, and pinning index `0` to
the `P` end **restates** the chain convention already in force rather than
re-indexing on top of it. §8.2.2 pins chain sample `0` to the boundvert `B_k` that
comes first in ring order; the ring order follows the endpoint's normalised
rotational order (§7.8.1(a)); and of `E`'s two boundverts the one lying in the
sector *preceding* `E` in that order is exactly `P(v)`. An implementor gets a free
consistency check out of the identification: if the chains are indexed from ring
order and the labels are read off the same normalised order, `A_0 == P(a)` should
already hold with nothing extra done, and if it does not, one of the two is being
read against the opposite rotational sense — fix that rather than compensating
here.) The cross-label pairing of the previous
subsection is then just `A_j ↔ B_(segments−j)`, and the strip's `segments` quads
are emitted as:

```rust
// The strip along `E`, quad by quad.  What this fixes is each quad's DIRECTED
// cycle; the order the quads themselves come out in is not part of the rule
// (the endpoint-symmetry argument below preserves the SET of directed quads
// while reversing their sequence).
// Nothing but the two arcs and their P-end indexing is consulted: no face
// normal, no adjacent face, no vertex position, and not which endpoint `E`
// happens to store first.
fn strip_quads(a_arc: &[RingVert], b_arc: &[RingVert], segments: usize) -> Vec<[RingVert; 4]> {
    (1..=segments)
        .map(|k| {
            [a_arc[k - 1],            // leave a's arc, crossing the edge...
             b_arc[segments - k + 1], // ...onto a_arc[k-1]'s cross-label partner at b
             b_arc[segments - k],     // one step DOWN b's arc (index decreasing)
             a_arc[k]]                // back across; the cycle closes with one step
        })                            //   DOWN a's arc, from a_arc[k] to a_arc[k-1]
        .collect()
}
```

At `segments == 1` this is `[P(a), N(b), P(b), N(a)]` — character for character
the cycle the label-anchored `strip_quad` pseudocode above spells out. **That
pseudocode is the direction authority for the single-segment case, and §7.1 is
not.** §7.1 introduces `fL` and `fR` only as "the two members of `E`'s radial
cycle"; it never anchors either name to `prev_face(E)` or `next_face(E)`. So
`aL` may be `P(a)` *or* `N(a)`, and **on mirrored labels** — a consistently-wound
flank pair, or the decisive-vote case — §7.1's literal sequence `aL—bL—bR—aR`
expands to this cycle under one reading of the names and to its **reverse** under
the other. That scoping is not decoration: on mirrored labels a physical flank
occupies opposite slots at the two ends, so either binding of `fL` / `fR` yields
a cross-labelled pairing and only the *direction* is up for grabs.

**Under un-mirrored labels §7.1's sequence fails harder than that**, and it fails
into a trap already named above. Substitute the diagram's own labels (`fL = N`
and `fR = P` at *both* ends): `aL = N(a) = sA`, `bL = N(b) = cB`, `bR = P(b) = sB`,
`aR = P(a) = cA`, so `aL—bL—bR—aR` reads `sA · cB · sB · cA`, whose two long sides
are `N(a)–N(b)` and `P(a)–P(b)`. That is the **like-label** quad — the "by
flank-face identity" route of the trap list above, and the recorded 10 E failure
signature — not the reverse of `[P(a), N(b), P(b), N(a)]` (that reverse is
`cA · sA · sB · cB`) and not even the same undirected quad. Binding the names the
other way round (`fL = P`, `fR = N` at both ends) gives `cA · sB · cB · sA`: the
same like-label quad walked backwards. So in this regime both readings of §7.1
land on the wrong **pairing**, and its sequence is not direction-ambiguous but
simply wrong. `strip_quad` is the authority here for the pairing **and** for the
direction.

Read `L` / `R` as naming *sides*; they do not fix a direction, and a reader who
checks the collapse against §7.1 rather than against `strip_quad` gets a coin flip
on whether the rule is backwards — and, on this configuration, the wrong quad
besides. The single-segment quad is the **degenerate of this rule**, not a
separate convention, and an implementation that keeps two code paths must make
sure both spell the same cycle.

**The direction, derived with no `L` / `R` naming at all.** On a consistently
wound pair the direction is *forced*, in two steps, by §5.1's radial-2 condition
— and the derivation never names a left or a right face, so nothing in it can be
read the other way round:

1. One physical flank's winding **leaves** `a` along `E` and therefore
   **arrives** at `b` along it. By the winding reading of §6.6.1's slots (the
   "why opposite labels, and not alike" paragraph above), that flank is
   `next_face(E)` at `a` and `prev_face(E)` at `b`; its two strip-touching verts
   are `N(a)` and `P(b)`, and its rebuilt corner run crosses the **rail** between
   them in the same direction it used to cross `E` — i.e. `N(a) → P(b)`. (A
   *rail*, the longitudinal edge of §6.7.5.1, and not a rung: `N(a)` and `P(b)`
   sit at *different* endpoints, so the side joining them runs the length of `E`.)
2. The strip shares that edge and, by §5.1, must walk it the **other** way:
   `P(b) → N(a)`. The other flank leaves `b` and arrives at `a`, so it is
   `next_face(E)` at `b` and `prev_face(E)` at `a`, runs `N(b) → P(a)`, and
   hands the strip `P(a) → N(b)`.

Those two are the two rails of reading (2) below, verbatim. That is what turns the `P`/`N`
convention from an asserted one into a checkable one: on any mesh where a flank
*is* available, the rule is a consequence of the radial-2 condition rather than
an extra stipulation — and the twisted case simply keeps the same cycle when no
flank is left to derive it from.

**Two equivalent readings**, either sufficient to implement it:

1. *By arc index.* Walking a quad's loop cycle, the profile index **decreases**
   along **both** endpoints' arcs — `A_k → A_(k−1)` at `a`, and
   `B_(segments−k+1) → B_(segments−k)` at `b`. Equivalently: every strip quad's
   two same-endpoint sides run **`N`-ward to `P`-ward**.
2. *By rail direction.* Each of the two outer rails is traversed from its `P`
   end to its `N` end: rail 1 as `P(a) → N(b)` (it is a side of quad `1`) and
   rail 2 as `P(b) → N(a)` (a side of quad `segments`). The `segments − 1`
   interior longitudinal edges are each shared by two consecutive quads and so
   are traversed both ways, as they must be for the strip to be a surface.

**The rule is symmetric in the two endpoints, so no tie-break is needed.** `E`
is unordered (§7.1), and a rule phrased over "`a`" and "`b`" has to be checked
for that. Relabelling `a ↔ b` sends quad `k` to quad `segments − k + 1` **with
its directed cycle unchanged** — the relabelled tuple is the original one rotated
by two positions, which is the same face walked the same way. An implementation
may therefore index whichever endpoint's arc it likes first and get the identical
strip, directed edges included. This matters here more than usual: in the twisted
case there is no downstream check that would catch an endpoint-order dependence,
because no rail is shared with anything that could disagree.

> **The trap: seeding each quad from both arcs read *forward*.** The natural
> multi-segment loop walks the two chains in step and emits
> `[A_(k−1), A_k, B_(segments−k), B_(segments−k+1)]`. That is the same four
> verts, the same two rails, the same cross-label pairing — and the **reverse
> cycle**, at every `k`. An implementation seeded that way and then repaired by
> "reverse the strip if an outer rail would otherwise not end radial-2 against
> the rebuilt flank that already owns it" is correct on every mesh where such a
> rail exists, which is every mesh **except** this one. Here the crack means
> neither outer rail is anybody's, the repair has no input, the seed's handedness
> survives untouched, and the entire strip comes out backwards — every quad of
> it, consistently, so nothing downstream complains.
>
> That is also why an implementation can be **green at `segments = 1` and red
> above it** on the very same fixture, which looks paradoxical until the seeds
> are compared. The single-segment path is normally seeded from the rule's own
> cycle (the label-anchored `strip_quad` form above is how the single quad has
> always been spelled out here), so when its
> anchor is missing the fallback leaves it already correct; the multi-segment
> path, seeded from the reverse, falls back to wrong. The split is in the seed,
> not in the segment count — `segments` is only what selects the path. Seed both
> paths from the rule above and the anchor question never arises in either.

**Worked, on the twisted fixture.** Bevel `{1, 2}` of
[`Fixture::two_quads_shared_edge_noncontiguous`](../../../bmesh-compat-tests/src/fixtures.rs)
at `offset = 0.25`, `segments = 2`; everything stays in `z = 0`. (The offset is
`0.25` here and `0.2` in the count-delta paragraphs above and in §7.8.4 for one
reason only: `0.25` is the offset the two winding pins cited below actually run
at, so these coordinates can be read straight off one of their failure messages
without rescaling. Nothing in the rule depends on the value.) The labels are
the diagram's: at `a = (1, 0, 0)`, `P(a)` is the **collapsed** vert `(1, 0, 0)`
and `N(a)` the slid `(0.75, 0, 0)`; at `b = (1, 1, 0)`, `P(b)` is the **slid**
vert `(1.25, 1, 0)` and `N(b)` the collapsed `(1, 1, 0)`. So

```
    A_0 = (1,    0, 0)      A_1 = (0.875, 0, 0)      A_2 = (0.75, 0, 0)
    B_0 = (1.25, 1, 0)      B_1 = (1.125, 1, 0)      B_2 = (1,    1, 0)
```

and the rule emits

```
    quad 1 = A_0 · B_2 · B_1 · A_1 = (1,     0, 0) · (1,     1, 0) · (1.125, 1, 0) · (0.875, 0, 0)
    quad 2 = A_1 · B_1 · B_0 · A_2 = (0.875, 0, 0) · (1.125, 1, 0) · (1.25,  1, 0) · (0.75,  0, 0)
```

Two properties of that output are worth pulling out because they are directly
machine-checkable against the oracle, and the reversed strip fails the second
while passing the first:

- **Each quad's four corners are mirror-symmetric about the plane `x = 1`** —
  `{1, 0.875}` at `a` against `{1, 1.125}` at `b` in quad 1. That is the
  cross-label pairing showing up positionally on this fixture, and it is
  orientation-blind.
- **Both same-endpoint sides of every quad run in `+x`** — `A_1 → A_0` is
  `0.875 → 1` and `B_2 → B_1` is `1 → 1.125`. That is reading (1) with this
  fixture's labels substituted, and it is the only one of the two that can see a
  reversal.

Both are measured against the reference at `segments ∈ 2..=5` × `profile ∈ {0,
0.25, 0.5, 0.75}` by `bevel_edge_noncontiguous_twisted_strip_quads_wind_n_to_p_at_both_ends_oracle`.
The `segments = 1` leg of "the same rule at every `segments`" is evidenced
separately, and by a *cross-backend* arm rather than an oracle one:
`bevel_edge_noncontiguous_twisted_strip_winding_sensitive_single_segment_two_quads_shared_edge_noncontiguous`
runs the same fixture, the same lone edge, the same `offset = 0.25` and the same
four profiles at `segments = 1`, canonicalising **winding-sensitively** so a
reversed quad cannot compare equal — and it is green. So the rule's two legs are
measured by two different instruments: the single-segment quad by agreement
between backends, the multi-rung strip by direct assertion against the reference.
The latter pin is deliberately **oracle-only**: it states a direction of the output, and
two implementations reversed together would agree with each other and be wrong
together, so no cross-backend equality can establish it. Note also what *cannot*
detect a reversal here. A **self-consistency** check — counting directed edges
traversed the same way by two faces that share them, the usual cheap proxy for
"is this surface coherently oriented" — reads **clean** on a reversed strip,
precisely because the crack leaves the strip sharing no edge with anything it
could disagree with; reversing all of it at once keeps it internally consistent.
And an isomorphism test
([`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md)) that treats a face and its
reverse as the same face is, of course, blind by construction. A winding
divergence on this configuration is visible **only** to an orientation-sensitive
comparison against the reference.

## 7.8.4 Interaction with `segments`

None, beyond the obvious. The strip's profile is laid across the rung's span, and
the rung's span is now the **half-width** from the surviving slid vert to the
endpoint-position vert. `segments` subdivides *that* span, giving `segments`
strip quads exactly as usual — the profile is simply half as wide and sits
entirely on one flank. There is **no even/odd exception**: the collapse
reproduces identically at every `segments`, including the even counts where no
odd-`segments` centre-quad question arises.

On the two-quad plane at `offset = 0.2` — the offset §7.8.3's count-delta
figures use, as against the `0.25` of its worked winding example, which is set
by the offset the winding pins run at — the profile samples run `0.8, 0.9, 1.0`
at `segments = 2` on one end and `1.0, 1.1, 1.2` on the other; at
`segments = 3` they run `0.8, 0.8667, 0.9333, 1.0` and `1.0, 1.0667, 1.1333,
1.2`. When the two ends collapsed opposite flanks, the strip quads pair
sample `k` at one end with sample `segments − k` at the other, which is the
per-quad expression of the twist in §7.8.3.

That pairing is only half of what fixes a strip quad. Its **winding** is fixed by
§7.8.3's absolute-winding sub-box, and that rule is `segments`-independent in
exactly the same sense as the collapse itself: the single-segment quad is its
`segments = 1` case, not a separate convention. The one thing `segments` does
change is which of an implementation's code paths emits the quad, which is why a
divergence here can present as "correct at one segment, reversed above it" — see
the trap box in §7.8.3.

## 7.8.5 Attributes, donors, and the interpolation seam

Three separate points, none of which needs a new rule.

**The edge is unconditionally an interpolation seam — if the mesh carries any
loop layer at all.** The condition that fires is §6.6.1.4's condition **(2)**, the
layers-agree test. It is emphatically *not* condition (1): that one is the purely
topological fan-walk test, and it does not fire here, because an
inconsistently-wound *manifold* edge still resolves a face into both of its
flanking-face slots — winding plays no part in filling them.

Condition (2) asks whether the **blendable**
loop layers agree across the edge (§6.6.1.4.0(a) fixes that set — it is a closed
list of four layer *types*, not "the float-valued ones"; §6.6.1.4.0(b) fixes the
tolerant compare). Answering it requires pairing each flank's
corner at one endpoint with the other flank's corner at the *same* endpoint, and
that pairing is exactly what an inconsistently-wound radial pair makes
impossible: both flanks' loops at the edge start at the *same* vertex, so there
is no correspondence to compare. The predicate cannot be evaluated and reports
**not contiguous**, i.e. **seam**, regardless of what the layers actually hold —
including when they hold identical values. Two consequences worth pinning:

- The gate is *any* loop layer, not any *blendable* loop layer. The
  layers-agree check short-circuits to "contiguous" when the mesh has **no loop
  layers whatsoever**; that short-circuit is taken before the pairing is
  attempted, so a mesh with no loop layers has no seam here even under
  inconsistent winding. Add a single loop layer of any kind — even one with no
  interpolation math — and the pairing is attempted, fails, and the edge becomes
  a seam.
- Because the predicate fires, the odd-`segments` **straddle-quad donor
  tie-break** of §6.6.2 runs on this edge just as it would on any seamed edge.
  It is not bypassed and it is not divergent.

**But the donor's *observable* flank assignment follows the collapsed strip.**
The tie-break chooses between the two flank faces by the §6.6.1.4 ordering, and
the chosen face then interpolates the straddling quad. What changes under
collapse is not the choice but the **geometry it is applied to**: the strip no
longer straddles the original edge line, so classifying strip quads as "near
flank" / "far flank" by their position relative to that line — the natural way
to *measure* the donor from the output — no longer means what it means in the
consistent case. Any A/B assertion phrased in terms of measured flank position
must be re-derived against the one-sided strip, not against §6.6.2's symmetric
picture. If an implementation matches §7.8.1–§7.8.3 and still matches the
§6.6.1.4 tie-break, the donor observation follows.

**This confounding applies only to the seamed case, and the distinction matters
when triaging a divergence.** Split by whether the mesh carries a loop layer:

- **At least one loop layer (the edge *is* a seam).** The tie-break genuinely
  runs, and the flank it picked is read back off a strip that no longer straddles
  the original edge line. A donor mismatch here is not independent evidence of a
  donor divergence — it is confounded with the placement, and it must be
  re-measured after §7.8.1–§7.8.3 placement matches.
- **Zero loop layers (the edge is *not* a seam at all).** Condition (2)
  short-circuits before the pairing is attempted, so the tie-break must never
  run and the straddle quad stays on the positional near flank. An
  implementation whose seam predicate fires here is diverging on the
  **predicate**, wholly independently of placement: the confounding argument
  above does not reach this case, because there is no tie-break result to be
  confounded with. Treat it as its own defect and fix it without waiting on
  placement.

**Per-edge and per-vertex customdata are unchanged.** §7.7's block copies are
stated in terms of which new edge descends from which original, and the collapse
changes no descent relation — only where verts land. Likewise the §5.2.3
per-vertex blend still runs from the endpoint towards the far end of the leg the
strip vert sits on; for the collapsed vert the blend parameter is simply 0, so
it takes the endpoint's block unblended.

## 7.8.6 Scope and what is *not* pinned

- **The tied-vote flank choice is order-dependent, not geometric.** At an
  endpoint with exactly two face-sectors, which flank collapses follows the
  endpoint's stored rotational edge order, which in turn follows the order the
  mesh's disk cycles were built in. Two meshes that are isomorphic but were
  *constructed* in a different order can therefore collapse opposite flanks.
  This is the same class of artefact as §7.2.1's wire-spoke host choice: pin it
  only against a fixed construction sequence, and prefer the decisive-vote
  (≥ 3 face-sector) fixtures when the intent is to pin the *rule*.
- **The strip's winding is *not* a second freedom on top of that.** What the
  construction order decides is the **labels**; once they are decided, §7.8.3's
  absolute-winding rule determines every strip quad's directed cycle, at every
  `segments`, with nothing else consulted. So a mesh whose disk order came out
  the other way **at both ends** collapses the other flank at each *and* winds
  its strip the other way — one bit per endpoint, flipped together, two
  symptoms. Be precise about which flip is being described: flipping **one**
  endpoint's bit does not reverse the strip, it changes the **regime** — the
  labels go from un-mirrored to mirrored, the two ends stop collapsing opposite
  flanks, the twist and its crack disappear, and the strip is back to sharing a
  rail with each rebuilt flank (12 E → 10 E on the fixture above). Only the
  **both-ends** flip stays inside the twisted regime and reverses the directed
  cycle there. That is the per-endpoint reading of §7.8.3's "un-mirrored labels
  and opposite-flank collapse are the same bit" paragraph, which locks the two
  symptoms *at an endpoint*; the strip-wide consequence needs both endpoints
  quantified. An implementation is
  therefore fully pinned here relative to whatever labels it derives; a winding
  divergence on a fixture where both sides agree on the collapsed flanks and on
  every position is a defect in the emission cycle, never a licensed artefact.
- **A tie at a higher-valence endpoint is unexplored.** An endpoint with four
  face-sectors of which exactly two are mis-wound also ties. Nothing here
  predicts it beyond "the stored order survives"; it has no oracle measurement
  behind it.
- **Junctions are out of scope.** Everything above is the *terminal* (§7.5)
  endpoint — one beveled edge at the endpoint. When two or more beveled edges
  meet at an inconsistently-wound endpoint, the sector meets of §7.6.2 are
  involved instead of the leg meet, and while the same sign convention drives
  them, the resulting boundvert ring is not measured here. What this bullet
  scopes out is the **collapse** and the ring it produces — *not* the `P` / `N`
  side labels, which are defined at every beveled endpoint of any valence
  (§7.8.1(a), §6.6.1) and which §8.3.0's general multi-segment strip reads at
  both of its ends, junction or terminal.
- **Non-manifold flanks are a different exclusion.** An edge with other than two
  faces is not beveled at all (§2.1); this subsection is only about a manifold
  radial pair that happens to disagree on direction.
