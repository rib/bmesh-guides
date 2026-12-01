# 7.6.2 The pairwise offset-line meet-point

Each boundvert `B_k` sits in the sector between beveled edges `g_k` and
`g_(k+1)`. Its position is fixed by **just those two edges** — it is where the
**offset line of `g_k`'s right side** meets the **offset line of `g_(k+1)`'s
left side**, computed as the 3-D intersection of two lines. It is *not* a
fit over every face incident to `v`. Only the two flanking beveled edges (and,
for the drop step below, the one or two faces that actually lie *inside* this
one sector) enter the placement of `B_k`; the rest of the junction's faces are
irrelevant to this boundvert. This locality is the whole point of the
construction: each boundvert is placed by a small, well-conditioned 2-line
solve, so an irregular non-planar junction stays bounded — there is no global
system whose conditioning could blow up.

An *offset line* is the line that runs parallel to its edge at the perpendicular
`offset` distance, lying in the plane that hosts that side of the edge's strip.
It is the locus of all points at that perpendicular offset, of which the
isolated-edge case (§7.3) picks the single point where its strip vert slides.
The boundvert is where the two adjacent strips' inner lines cross, so the two
strips meet flush there instead of each ending in its own corner.

<a id="disk-walk-sense"></a>

## The sense of the disk walk — fix it before reading any sign below

Everything below is stated **relative to a direction of travel around `v`'s
disk**, and two of its quantities are *signed*: the case-1 / case-2 sign-fix on
the edge-span cross product, and the face-drop's in-wedge sweeps. So the walk's
sense has to be pinned before either can be read, and it is this:

> **The disk walk is taken in the sense in which each forward face is entered
> through its winding-outgoing edge at `v`.** That is: standing on incident edge
> `e` at `v`, the next face in the walk is the one whose corner at `v` *leaves*
> along `e` (the loop at `v` in that face points from `v` towards `e`'s other
> vertex); the next incident edge is that same face's *other* edge at `v` — the
> one its corner arrives along.

This is a property of the faces' winding, not of anything the mesh happens to
store: on a consistently-wound surface each face is entered exactly once and the
walk closes, so "forward" is well-defined for the whole disk. It also makes the
sector normal's sign meaningful — a face's interior at `v` sweeps *positively*
about the walk-oriented normal, from the corner's outgoing edge round to its
incoming one — and that in turn is what fixes the sign of both perpendiculars and
the orientation of every in-wedge test.

The trap this closes is the one an implementation falls into when the disk /
corner ring it builds is chained in whatever direction the mesh's build order
produced. Half the time that ring runs *against* the winding — and the quantity
that then goes wrong is worth naming precisely, because it is **not** the sector
normal.

- **The sector normal is *invariant* under walk reversal, and that is the
  problem.** In case 1 the normal is the cross product of the two flanking edges'
  directions, sign-fixed against the shared face's normal. Reversing the walk
  swaps the order of the pair, which negates the cross product — and the sign-fix
  then negates it straight back. So a reversed ring produces the *same* sector
  normal, and **no normal-facing check anywhere will catch it**. (Cases 2 and 3
  source the normal from faces, which are likewise indifferent to the walk's
  direction.) An implementation that "validates" its ring by confirming the sector
  normals point outward has validated nothing.
- **What actually depends on the walk is the two flanking edges' *roles* — which
  of the pair is the sector's *first* flank and which its *second* — and
  hence which lateral direction counts as "into the sector".** The perpendicular
  that offsets each line is the cross product of the **edge direction with the
  (invariant) sector normal, in that order** — `direction × sector_normal`, one
  uniform order for both flanks — where the first flank's direction is taken
  *into* `v` and the second's *out* of `v`
  ([the direction convention](#direction-convention)). Its *sign* therefore comes
  entirely from the role, not from the normal. (An implementation that stores both
  directions as outward rays reaches the same two vectors by splitting the cross
  order per role instead; the two spellings are bit-identical — see
  [the solve's arithmetic](#two-line-solve-arithmetic).) Swap the roles
  (which is exactly what a reversed ring does — it enumerates the same angular
  sectors, but with each sector's two flanks exchanged) and **both** perpendiculars
  negate. Both offset lines are then reflected through `v`, and the meet comes out
  at the exact **point reflection through `v`** of the right answer: an offset that
  leans *out* of the sector instead of into it, at full magnitude, so the error is
  `2 × offset`-scale and geometrically plausible-looking rather than obviously
  degenerate.
- **The in-wedge sweeps invert too**, for the same reason: a sweep measured in the
  reversed sense reads as its **reflex complement** (`360° − θ`), so the walk's
  *first* candidate face always tests in-wedge and the face-drop silently
  degenerates into a no-op.

Neither symptom shows on a *planar* sector — there the two flanking edges lie in
the face and both perpendicular conventions coincide up to the sign the sector's
own geometry fixes, and a planar sector never runs the drop — so a suite of planar
and convex fixtures will pass while the rule is inverted. If a ring's direction is
not canonicalised at construction, **re-derive the two flanks' forward/backward
roles from the walk sense above** before building either perpendicular; do not
trust a sign check on the normal to tell you.

The same sense is what "disk order" means everywhere else in this document —
including the boundvert indexing of §7.6.1 (`g_0, g_1, …` are visited in this
sense, so `B_k` sits on `g_k`'s **forward** side — the side §7.6.1's note licenses
this document to call `g_k`'s "right") and the disk-predecessor donor of the
cross weld (§8.3.0.3).

## Building the two offset lines

For each of the two flanking edges, build an offset line from a **base point** and
a **direction**:

- The **direction** is the edge's own direction at `v` (the strip runs parallel
  to the edge), taken **raw** — full length, not normalised — and bound by role:
  *into* `v` for the first flanking edge, *out of* `v` for the second
  ([the direction convention](#direction-convention)).
- The **base point** is `v` pushed sideways by the relevant offset, perpendicular
  to the edge and **into the sector's face**. The sideways direction is
  `normalise(direction × sector_normal)` — the cross product of the edge
  direction with a *sector normal*, in that order (so it lies in the face plane
  and is perpendicular to the edge); the offset distance is `g_k`'s right offset
  for the first line and `g_(k+1)`'s left offset for the second.

**Carry the line as two points, not as that pair.** The base point is the first;
the second is the base point **plus the raw direction**, and the solve re-derives
each direction as the difference of its line's two points. That round trip is not
the identity in `f32`, and carrying point-plus-direction instead is separately
observable at the quantum scale — see
[The arithmetic of the two-line solve](#two-line-solve-arithmetic), which states
the carriage, the classification and the crossing formula together.

The **sector normal** used to build each perpendicular depends on how the two
beveled edges are separated. Classify each in-between unbeveled edge first: it is
**in-plane** when the faces flanking it are coplanar (their normals parallel or
anti-parallel within tolerance), and **out-of-plane** when they are not (an
out-of-plane edge is a *silhouette* edge — it bends the surface, §8.8.1). Count
the in-between edges of each kind; the counts split the sector into **three
cases**:

1. **No edges between (`g_k` and `g_(k+1)` share one face).** Both counts are
   zero. This is the common junction sector. The sector normal is the **cross
   product of the two flanking beveled-edge directions at `v`** — the normal of
   the plane those two edges span — **not** the shared face's own supporting-plane
   normal. The shared face enters only to **fix the sign**: flip the edge-span
   cross product if it points against the face's normal (fall back to the junction
   vertex normal `n_v` when there is no incident face). Build both perpendiculars
   from that edge-span normal, offset both lines, and intersect them. The exact
   spelling — which flank vectors, normalised or not, and what the sign reference
   does and does not contribute — is
   [The edge-span normal, spelled out](#edge-span-normal-arithmetic) below, and it
   is load-bearing at the bit level even on a sector where this rule and the face
   normal agree geometrically.

   The distinction is invisible for a **planar** sector — there the two flanking
   edges lie in the face, so their cross product *is* the face normal (up to
   sign), and the two rules coincide. It becomes load-bearing for a **non-planar**
   single-face sector, where the shared face's own normal (its Newell / area
   normal, which is pulled around by vertices the two flanking edges do not touch)
   tilts away from the edge-span plane. The reflex apex of §8.9.1 is exactly this
   case: the wide reflex face wraps a far vertex that drags its Newell normal off
   the plane the two apex edges span, so using the face normal here **collapses
   the meet-point toward the face's rim** instead of leaving it at the true
   two-line crossing. Concretely, at the single-face reflex junction of §8.9.2
   (apex `(0,0,1)`, flanking apex edges toward `(1,1,0)` and `(-1,1,0)`, the wide
   reflex face also touching `(0,-1.5,0)`, `offset = 0.2`), the correct edge-span
   normal places the reflex meet-point at `(0, -0.24495, 1.24495)`, whereas
   substituting the reflex face's Newell normal drops it to `(0, -0.21381,
   0.94655)` — a `~0.3`-unit error along the edge that then propagates through the
   §8.9.2 arc-end reposition into every downstream miter vertex. Use the edge-span
   cross product.

   **One exception, at a shallow direction angle.** The rule above holds while the
   two flanking beveled edges have a **direction angle** of at least
   `SMALL_ANG = 10°` — that is, while they turn at least `10°` away from running
   straight through `v`. (The dispatch quantity is the direction angle of §7.5.1's
   "Three regimes", with the first direction taken *into* `v` and the second *out*
   of it; it is the **supplement** of the wedge/opening angle `θ` used in the
   `t / sin(θ/2)` identity below. Do not test the wedge angle here — that inverts
   the branch.) Below `10°` (but
   still outside the `2°` near-collinear branch of "Parallel and anti-parallel
   special cases"), and *only* when the sector actually has a face, the edge-span
   cross product is numerically fragile — the two directions are nearly the same,
   so their cross product is short and its direction swings under small
   perturbations, sometimes ending up close to square to the surface. In that
   window the shared face's normal is used **directly** as the sector normal for
   both offset lines, with no sign test: the exact thing the paragraph above tells
   you not to do at a wide direction angle is the right thing to do at a shallow
   one.
   §7.5.1's "Three regimes" states the same dispatch for the terminal leg meet and
   is the fuller treatment; the ordering there — near-degenerate, then shallow,
   then ordinary — applies verbatim here. **Unlike** there, though, this exception
   is **not pinned by any oracle measurement in this document**: §7.5.1's
   *terminal* form is fixture-pinned on both sides of the band (the `8°` regime-2
   station, and the `10.5°` near-miss that makes `SMALL_ANG` an exclusive bound),
   but the **junction's** shallow branch has not been measured separately. Its
   boundary here is stated from the rule, not read off a fixture.

2. **In-between edges, but all of them in-plane (the out-of-plane count is
   zero).** Because every in-between face is coplanar with its neighbours, the
   whole sector still lies in one plane, so it is handled **exactly like case 1**:
   the single sector normal is again the **edge-span cross product** of the two
   flanking beveled edges, sign-fixed by the first flanking face's normal (not the
   face normal used directly — see
   [The edge-span normal, spelled out](#edge-span-normal-arithmetic)). Build both
   offset lines from it and intersect them.
   The only difference from case 1 is that this sector *does* contain unbeveled
   legs (they are absorbed onto the sector's boundvert per §7.6.1); the placement
   math is identical.

3. **At least one out-of-plane edge between (a non-planar sector).** The two
   flanking faces are not coplanar, so there is no single sector plane. Each
   offset line gets its **own** local normal, taken from the corner at *its* end
   of the sector: the first line's normal is the cross product of `g_k`'s
   direction with the next in-between edge's direction (oriented by the face just
   past `g_k`); the second line's normal is the cross product of `g_(k+1)`'s
   direction with the previous in-between edge's direction (oriented by the face
   just before `g_(k+1)`). The two offset lines are now built in two *different*
   planes, so in general they are **skew** — they need not cross. The skew case is
   resolved by the fallback ladder below.

In all three cases the placement reduces to **intersecting two lines in 3-D**.

<a id="edge-span-normal-arithmetic"></a>

## The edge-span normal, spelled out (cases 1 and 2)

Cases 1 and 2 both answer *"which normal?"* with the **edge span**, and that answer
is under-determined until four further things are said. Each of them is separately
observable, at a rate of the same order as the four axes
[the solve's arithmetic](#two-line-solve-arithmetic) names —
[the measurement](#edge-span-normal-measurement) below puts them all on a common
footing. Two properties set this one apart from those four, and both are why it
survived a careful mirroring of them:

- It is **upstream** of all four, and that is the argument. It decides where the two
  offset lines' *base points* sit, not how the lines are carried or solved — so an
  implementation can mirror the carriage and the solve exactly and still land the
  boundvert in the wrong place, with nothing in the four-axis table to warn it.
- What makes it easy to miss is **plane tilt, not direction angle**. At an ordinary
  direction angle all five axes fire at comparable rates —
  [the measurement](#edge-span-normal-measurement) puts the spread inside a factor
  of two and a half — so no sweep over *angles* singles this one out. What does
  single it out is the sector plane's **orientation**: on an axis-aligned plane the
  face-normal substitution all but vanishes (`0.1%`) while the direction and
  normalisation axes keep firing (`1.3%` and `0.5%`). A fixture family built in one
  coordinate plane is therefore blind to this axis and fully sighted on the others —
  which is the trap [when the substitution is
  invisible](#edge-span-normal-invisible) below spells out.

**(a) There is exactly one flank pair in the whole construction, and it is the raw
one.** The same two vectors serve every step: the direction-angle dispatch that
chooses between this branch and the shallow-angle exception, the span cross product
below, the two perpendicular cross products, and the offset lines' second points.
They are the flanking edges at their **full length** — first flank taken *into* `v`,
second taken *out* of `v` ([the direction convention](#direction-convention)) — and
they are **never unitised**, not even for the span, whose value is a *direction* and
whose length is discarded a line later. Normalising them "because only the direction
matters" is a distinct computation; §7.6.2 already says so for the offset lines
themselves ([the direction axis](#two-line-solve-mirroring)), and the same holds one
step earlier here.

A caution about *this* sub-spelling specifically, because it is the one an
implementor reaches for first and it is the least likely to be the culprit. It asks
the same raw-versus-unit question the direction axis asks, so a boundvert that is one
ulp out invites the guess "the span's flanks must be unit". On [the worked fixture
family](#edge-span-normal-worked-station) below, that guess accounts for **8** of the
`80` stations — against **50** for the trap below and **37** for (c) — and at [the
worked station](#edge-span-normal-worked-station) itself the unit-flank spelling
agrees with the stated form **bit for bit**, so it cannot be what moved anything
there. Rule out the trap and (c) before this one. (On a [random tilted
sweep](#edge-span-normal-measurement) all three fire at much the same rate, so the
ordering is a property of a given fixture family, not of the spellings.)

**(b) The order of the span cross product is immaterial — with one exception, below.**
`first × second` and
`second × first` are **exact** negations of each other in binary floating point: each
component is a difference of two products, swapping the order swaps which product is
subtracted from which, the two products themselves are bit-identical (multiplication
is commutative), and negating a difference of two finite values is exact. The sign-fix
in (d) then undoes the flip identically. So the two orders produce **the same bits**,
and an implementation may pick either. (The one residue is the sign of a zero component
when the two products tie exactly; it survives the normalisation and the following
cross product without changing any non-zero result.) This is worth stating because it
is the one degree of freedom here that genuinely *is* free, and mistaking it for a
load-bearing choice sends an implementor hunting in the wrong place.

**The exception, and it is not theoretical.** That antisymmetry argument holds only
while the sign-fix dot product is **non-zero**. The sign-fix is a `< 0` test, so at an
*exactly zero* dot product the test fails for **both** orders — neither is flipped —
and the two spellings hand the offset lines **opposite** sector normals. That is not a
last-bit difference: both perpendiculars negate with it, so both base points reflect
through `v`, and the meet lands at the point reflection of the right answer — the same
`2 × offset` failure the [disk-walk subsection](#disk-walk-sense) exists to prevent,
arrived at from a different direction. The zero is reachable, because this document's
own convention makes it so: a **zero-area** sector face contributes the **zero vector**
as its normal ([the shared normalisation](#shared-normalise) returns zero below its
floor), and a zero reference dots to exactly zero against anything. When a sector can
present a degenerate face, the cross order stops being free and has to be fixed by
convention; this document's pin spells it `dir_second × dir_first`, with the first
flank taken *into* `v` and the second *out* of it.

**(c) The span is normalised before it becomes the sector normal — and that is not
cosmetic.** The cross product is scaled to unit length, by the shared
reciprocal-scaling `normalise` ([the arithmetic box](#normalise-arithmetic)), and
*then* handed to the two perpendicular cross products. Feeding the raw cross product
straight in instead looks harmless — the perpendicular is normalised anyway, so the
span's magnitude cannot survive — but it is not: `cross(direction, k · span)` and
`k · cross(direction, span)` differ in their last bits, so the perpendicular's
direction differs, and the boundvert moves. Measured alone
([the sweep](#edge-span-normal-measurement) below) this costs a canonical quantum on
**1.8%** of randomly-oriented planar sectors at an ordinary direction angle.

**(d) The sign reference contributes a sign and nothing else.** The face's normal
enters only through the *sign* of its dot product with the span; whichever way that
test goes, the answer is the unit span or its exact negation. So the reference
normal's own last bits **never reach the boundvert**, and an implementation is free
to choose its *summation* however it likes — Newell over the whole polygon, a
three-point normal, an area-weighted sum — **provided it points the right way**, and
provided the dot product is not exactly zero (point (b)'s exception).

What is **not** on that list is the **sense** the face is walked in. Reversing the
walk negates the reference, which flips the branch the `< 0` test takes, which
negates the sector normal, which point-reflects the boundvert through `v` — the
`2 × offset` failure again, not a rounding one. On a **consistently-wound** mesh the
question does not arise: every candidate walk agrees on the outward sense, and the
freedom above is real. On a **mis-wound flank** (§7.8) they do not agree, and *which*
sense the junction's sign reference is read in is a question this document does not
yet answer — do not assume either answer from this point. (`n_v` is the substitute
when the sector has no face at all, on the same sign-only footing.)

**The trap this section exists to close: a planar sector does not license the face's
own normal.** Case 1's paragraph above rejects the face normal on *geometric*
grounds — a non-planar sector face's normal tilts off the edge-span plane and drags
the meet with it. On a **planar** sector that argument evaporates: the two flanking
edges lie in the face, so the unit span and the unit face normal are the same
direction, and substituting one for the other looks like a free simplification. It is
not. They are the same direction and **different `f32` vectors**, typically one ulp
apart in one component, and the offset-line solve turns that into a moved boundvert:

```text
   unit edge span            face's own unit normal
   ───────────────           ──────────────────────
   built from the two        built from every vertex of the face,
   flanking edges only       through a different summation
        │                            │
        └──────── same direction ────┘
                 different last bits
                          │
              different in-face perpendicular
                          │
                 boundvert moves by ~1 ulp
```

There is **no coplanarity test between the span and the face normal** anywhere in this
branch. (The three-case dispatch above *is* defined by a coplanarity test — the
flanking faces' normals parallel within tolerance — and that one is legitimate and
load-bearing. It asks a different question of different vectors: whether the sector
has one plane, not which of two co-directional vectors to hand the perpendiculars.)
Gating on "the span is parallel to the face normal, so take the face normal" reverses
the rule on precisely the sectors where it is hardest to notice — every flat one. The
*only* face-normal substitution in cases 1 and 2 is the **shallow direction-angle
exception** stated in case 1 (`θ_dir < SMALL_ANG = 10°`, and only when the sector has a
face): a test on the two flanks' **angle**, not on their span's alignment with
anything. The two predicates are unrelated, and one is not a stand-in for the other.

<a id="edge-span-normal-invisible"></a>

One structural note about *when* the substitution is invisible: if the sector plane is
**axis-aligned**, both spellings reduce to a signed unit axis and agree to the bit
almost always. A fixture family built in `z = 0` therefore cannot see this axis at all
— which is exactly why the shallow-sector station family used by
[the solve's arithmetic](#two-line-solve-arithmetic) (planar in `z = 0`, normal `+z`)
leaves it unpinned. **Any pin for this rule needs a tilted sector plane.** This is the
axis's real signature: it is not that a shallow direction angle fails to surface it
(nothing about the *angle* distinguishes it — see
[the measurement](#edge-span-normal-measurement)), it is that an axis-aligned *plane*
suppresses it while leaving the other four axes firing.

<a id="edge-span-normal-measurement"></a>

**Measured — and the band is load-bearing.** A sweep of this axis has to be taken at
a direction angle of **at least `SMALL_ANG = 10°`**. Below it, case 1's shallow-angle
exception above **substitutes the face's normal by rule** whenever the sector has a
face, so a sweep inside `[2°, 10°)` is not contrasting against the reference at all —
it is pricing the reference's own behaviour as a wrong spelling. (This is easy to get
wrong precisely because `[2°, 10°)` is the interesting band for *the solve's*
conditioning, and it is the band [the four-axis table](#two-line-solve-mirroring)
uses.)

Taken instead at **ordinary** direction angles, clear of both ill-conditioned ends —
`θ_dir ∈ [20°, 160°)`, four hundred thousand planar case-1 sectors on **randomly
oriented** planes, flanking lengths in `[0.5, 4]`, the two offsets drawn independently
in `[0.05, 1.5]`, canonical `1e-5` grid quantised in `f32`, each change made
**alone**:

```text
   spelling substituted for the unit edge span      moves   worst
   ──────────────────────────────────────────────────────────────
   the sector face's own unit normal                 1.7%   1 quantum
   the span left un-normalised                       1.8%   1 quantum
   unit flanks in the span cross product             1.4%   1 quantum
   ──────────────────────────────────────────────────────────────
   the face-normal substitution, on an
   AXIS-ALIGNED sector plane                         0.1%
```

Two of [the four-axis table](#two-line-solve-mirroring)'s axes re-measured on *this*
sweep, as a common footing: the **direction** axis moves `2.9%` and the
**normalisation** axis `1.2%`. So at an ordinary direction angle all five spellings
sit inside a factor of two and a half of one another, and this axis is neither the
loudest nor the quietest — **the angle does not distinguish it**. What distinguishes
it is the last row: hold the sweep at the same ordinary angles and make the sector
plane **axis-aligned**, and the face-normal substitution collapses to `0.1%` while the
direction and normalisation axes only fall to `1.3%` and `0.5%`. That, and its being
upstream of all four, is the whole case for stating it separately.

**Both ends of the angle range re-heat everything, and neither end belongs to this
axis.** Just above the exception's boundary — `θ_dir ∈ [10°, 15°)`, where the two
flanks nearly run straight through `v` — the three rows above read `6.1% / 5.4% /
4.9%` and reach two quanta, with the direction axis at `8.6%`. At the opposite,
near-anti-parallel end — `θ_dir ∈ [170°, 178°)`, a *spike* sector whose flanks nearly
double back on each other — they read `33% / 28% / 32%` and reach **tens** of quanta,
with the direction axis at `57%`. Both ends are conditioning, not spelling: quote the
ordinary band unless the geometry under discussion actually sits near one of them.

<a id="edge-span-normal-worked-station"></a>

**Worked station (oracle-pinned).** On
[`Fixture::single_face_reflex_junction()`](../../../bmesh-compat-tests/src/fixtures.rs)
the apex `v = (0, 0, 1)` carries three beveled spokes and two convex, planar,
**tilted** sectors. Take the `+x` one: its first flank runs to `(0, 1.4, 0)` and its
second to `(1, 1, 0)`, its face is the triangle they close with `v`, and its direction
angle is `143.6°` — nowhere near the `10°` exception, nowhere near the `2°` band, an
entirely ordinary sector. Bevel all three spokes at `offset = 0.2`, `segments = 1`,
no miters. The boundvert BMesh places is

```text
   (0.19480430, 0.46936694, 0.60907954)      // x = 0x3E477AC7
```

and the stated spelling reproduces all three components exactly. Substituting the
face's own unit normal raises `x` by one ulp, to `0x3E477AC8`; leaving the span
un-normalised lands on that same wrong value. **Unitising the flanks before the span
cross product does not move it at all here** — it reproduces the reference bit for
bit, which is the concrete form of the caution in (a). On the mirror `−x` sector the
face-normal substitution moves **`y`** by one ulp instead (`0x3EF050DB` →
`0x3EF050DC`) — the component it lands in follows the sector's orientation, not the
rule.

Two things that station teaches. First, **at this station the divergence is
sub-quantum where it is born**: both spellings quantise to the same `19480`, so a
canonical comparison at `segments = 1` sees nothing *here*. That is the common case
but it is not the rule — [the sweep above](#edge-span-normal-measurement) moves the
boundvert's own canonical bucket on `1.7%` of ordinary stations — so a canonical
`segments = 1` comparison is a **weak** detector of this axis rather than a blind one.
On the roughly `98%` of stations where it is blind, as it is here, the divergence
becomes canonical only downstream, where the multi-segment `[V-ADJ]` grid and the
inner miter (§8.9.3) amplify it — which is why the rule has to be pinned at the bit
level at its source rather than waited for at the far end. Second, one ulp at the boundvert is **enough**: on this
fixture at `segments = 3` with an inner `ARC` miter it reaches a profile vertex whose
`x ≈ 0.0799349` sits `0.005` of a quantum below a rounding tie, and the shifted
spelling pushes it across.

The pin is
[`bevel_edge_junction_planar_case1_sector_normal_is_the_normalised_edge_span_oracle`](../../../bmesh-compat-tests/tests/op_bevel.rs),
which evaluates this block's construction in `f32` from the fixture's own coordinates
at both sectors over forty offsets and requires the result to be the boundvert BMesh
placed **bit-for-bit** — not on the canonical grid, which as noted cannot see it — with
all three contrast spellings' answers **absent** wherever they differ, and a floor on
how many stations discriminate each so none can go quietly vacuous.

## Intersecting the two offset lines

Compute the closest-approach of the two offset lines. There are three outcomes,
each with a defined result. (*What* each outcome yields is below; *how* it is
computed — which is separately observable at the quantum scale on a shallow
sector — is [The arithmetic of the two-line solve](#two-line-solve-arithmetic)
immediately after.)

- **Crossing (the lines meet).** The intersection point is the meet point — and
  it is computed as a parameter along the **first** line, so it lies exactly on
  that line rather than midway between two near-coincident answers
  ([arithmetic](#two-line-solve-arithmetic)). With
  equal offset `t` on both sides and **opening (wedge) angle** `θ` between the two
  edges *as rays out of `v`* — the supplement of the direction angle used to
  dispatch the branches, see the convention note under "Parallel and anti-parallel
  special cases" below — this is
  the classic corner-offset identity: the meet lies along the angle bisector at

  ```text
     |B_k − v| = t / sin(θ/2)
  ```

  out from `v`. When the two offsets differ — which they can, because the
  width-reconciliation pass of §7.6.4 may pull the two sides to different
  offsets — the meet is still the unique crossing of the two lines, just no
  longer on the bisector.

- **Parallel or collinear (the exact-zero branch).** The two offset lines have
  **exactly** parallel directions, so there is no isolated crossing to compute.
  The named case is the coincident one — the two lines lying on top of each other
  (e.g. the two edges are nearly parallel and offset onto the same line) — but the
  branch is selected by an exact `== 0` test on the two directions' *cross
  product*, which says nothing about the base points, so it fires just as readily
  for two **parallel but distinct** offset lines that never meet at all. Both
  geometries get the same answer, and the answer is defined for both: pick the
  **base
  point of the first offset line**, which is `v` pushed *sideways* by the first
  offset (`v + first_perp · first_off`), where `first_perp` is the first edge's
  own in-sector perpendicular. So the answer is a **perpendicular-offset point,
  one first-side offset out from `v` square to the first edge** — it is **not** a
  point slid along the *common edge* line. Read "pick a point on the line" with
  care. The first offset line runs **parallel** to the two (near-collinear)
  edges, displaced sideways by the offset; what is picked off it is its **base
  point**, the foot of that sideways displacement at `v`. Picking any *other*
  point of the same line would slide along the edge direction, which is bullet
  2's answer, not this one. (This is a rare degenerate recovery reached only when
  the two special cases below have not already fired under a slightly different
  epsilon — they are tested on an angle with a `2°` tolerance, this one on the
  line-line solve's own exactly-parallel test
  ([arithmetic](#two-line-solve-arithmetic)). When the geometry is two beveled edges
  running straight *through* `v`, the **parallel** branch below fires first and
  produces this same perpendicular-offset point, so the two paths agree — see the
  trap note under the convention below for why that geometry is the *parallel*,
  not the anti-parallel, case. Like the two special cases, this recovery returns
  immediately: the zero-offset overshoot guard and the face-drop are both
  downstream of an actual crossing and neither runs here.)

- **Skew (the lines do not meet, only come closest).** This is the normal
  outcome of the non-planar sector above: the two offset lines live in two
  non-coplanar sector corners and pass each other without crossing. The line-line
  routine returns the **two closest points**, one on each line, and *which* of
  them is consumed depends on whether the face-drop step below runs:

  - **Face-drop runs** (the sector has **out-of-plane in-between edges** *and* both
    flanking offsets are `> 0` — the case this subsection's non-planar sectors are
    about): take the **midpoint** of the two closest points as a *provisional*
    meet, then project it onto an in-sector face per "The face-drop step" below.
    The midpoint is scaffolding, and it survives as the boundvert only in the
    face-drop's own fall-through case — when no candidate face's projection lands
    in-wedge, in which case the provisional midpoint stands.
  - **Face-drop does not run** (no out-of-plane in-between edges, or either
    flanking offset is `0` — the latter being always the case at a terminal,
    §7.5.1): take the closest-approach
    point on the **first** line, the one built from the edge taken *into* `v`.
    No midpoint, no projection.

  Getting this split wrong is invisible on every sector where the two lines happen
  to be coplanar (they then have a single crossing and all readings agree), and
  shows up only on a genuinely skew pair.

<a id="two-line-solve-arithmetic"></a>

## The arithmetic of the two-line solve — the association is observable

The three outcomes above say *what* is computed. This block says *how*, because on
a shallow sector the two-line solve is ill-conditioned enough that algebraically
identical spellings land the boundvert on different sides of the canonical grid's
rounding boundary. That is not a hypothetical: at a direction angle just outside
the `EPS_ANG = 2°` band the meet can sit within a *tenth* of a quantum of a tie,
and the choice of association decides the rounding. The rest of §7.6.2 is a rule;
this is arithmetic, and it has to be mirrored as arithmetic.

**How each line is carried.** Not as a point plus a direction — as **two points**,
as "Building the two offset lines" above now states.
The first point is the offset line's base point (`v` pushed sideways per that same
subsection); the second is that base point **plus the flanking
edge's raw, full-length direction vector**. The solve then re-derives each line's
direction as the difference of its two points. Three consequences:

- The directions are the **raw** edge vectors, not unit ones. §7.6.2 already says
  this for the ladder's direction *sum* (where it changes the answer outright);
  here it changes only the rounding, but it changes it.
- The **first** line's direction is the flanking edge taken *into* `v`, the
  **second**'s is taken *out* of `v` — the same convention that dispatches the
  ladder ([the direction convention](#direction-convention)). Both perpendiculars
  are then a single uniform `normalise(direction × sector_normal)`, exactly as
  "Building the two offset lines" above states it, with no role-dependent cross
  order anywhere.

  **New here, and not derivable from anything above:** the *role-split* spelling —
  `sector_normal × direction` for the forward flank and `direction × sector_normal`
  for the backward one, both taken on the **outward** rays — is the **same
  computation, bit for bit**, because negating a vector and crossing are both
  exact sign operations, so the two sign flips cancel identically rather than
  approximately. So for the **base points** an implementation that stores
  its directions outward may keep them that way and flip the cross order instead
  (what it may **not** do is flip the direction without flipping the cross order —
  that reflects the base point through `v`, a `2 × offset` error, not a rounding
  one). The **second points**, though, are a different matter: they must be
  stepped along the *into-`v`* direction for the first line and the *out-of-`v`*
  direction for the second, because that step is a rounded addition and stepping
  the other way rounds differently. Reversing either side costs one quantum at
  about one shallow station in a thousand — the same order as skipping the round
  trip entirely, and for the same reason.
- The round trip is **not** the identity: the second point is a rounded sum, and
  subtracting the base point back off it does not in general reproduce the raw
  direction bit-for-bit. Skipping the round trip — carrying point-plus-direction
  and never forming the second point — is a one-quantum divergence at about one
  station in a thousand across shallow sectors. It is the smallest effect this
  block names, and the least intuitive.

**The quantities the whole solve is phrased in.** Three, and no others. This
document's names for them, used consistently for the rest of the block:

| name | what it is |
|---|---|
| `dir_first`, `dir_second` | each line's direction, **re-derived** as the difference of its own two carried points (not the raw vector that built the second point) |
| `between_bases` | the vector from the **first** line's base point to the second's |
| `direction_cross` | `dir_first × dir_second`, left **un-normalised** and never rescaled |
| `coplanarity` | the scalar triple product `dot(between_bases, direction_cross)` |

`direction_cross` is a single cross product, computed once and reused by the
classification, the crossing formula and the skew projection alike; `coplanarity`
is a signed volume, not a distance — its units are (length × length × length).

**The classification is a decision rule on those two quantities.** Not a
three-way case analysis of the geometry, but two tests evaluated in a fixed
order, because the second is only meaningful once the first has failed:

1. **Exactly parallel** — `dot(direction_cross, direction_cross) == 0.0`, an
   **exact** comparison against zero with no epsilon of any kind. This is the
   "Parallel or collinear" outcome above, and it is a *precondition* of everything
   below: `direction_cross` is the axis the skew projection uses and the
   denominator of the crossing quotient, so nothing else can be evaluated until it
   is known non-zero.
2. Otherwise, **crossing** when `|coplanarity| <= EPS_COPLANAR`, and **skew**
   when it is not. The constant is

   ```text
      EPS_COPLANAR  =  1.0e-6      // ABSOLUTE, on the raw triple product
   ```

   — the only tolerance in the entire solve, and the only one the rest of §7.6.2
   does not already own.

Both tests deserve a sentence:

- The parallel bail's **exactness** is the point. Substituting a small epsilon
  (`1e-7`, say) widens the degenerate branch and diverts nearly-but-not-quite-
  parallel offset lines away from the crossing solve that should have handled
  them — which is a far larger error than the rounding this block is about,
  because the parallel recovery answers with the first line's *base point* rather
  than with any crossing. §7.6.2's own `2°` ladder is what keeps genuinely
  degenerate pairs from reaching here; the solve's own guard is only the
  exact-zero one.
- `EPS_COPLANAR` is **absolute**, and applied to the **un-normalised** triple
  product, so what it admits varies with the geometry. Writing `θ_dir` for the
  angle between the two directions (the same quantity the ladder dispatches on,
  [the convention](#direction-convention)) and *gap* for the perpendicular
  distance between the two lines,

  ```text
     |coplanarity|  =  |dir_first| · |dir_second| · sin(θ_dir) · gap
  ```

  so the *gap* a fixed `EPS_COPLANAR` waves through as "crossing" scales as
  `1 / (|dir_first| · |dir_second| · sin θ_dir)`. Both length factors matter, but
  on the sectors this block is about the `sin θ_dir` factor dominates: a sector
  just outside the `2°` band has `sin θ_dir ≈ 0.04`, so it admits a gap some
  **twenty-five times** larger than a right-angled sector with the same flanking
  lengths would. That is deliberate — near-parallel lines that miss by a little
  *should* be treated as meeting — but it means the test is on the raw quantity,
  not on a distance and not on an angle. Do not "improve" it into a normalised gap
  test: a normalised test on a pair of unit-length lines is a different predicate,
  and it flips the branch on sectors whose flanking edges are long or whose
  direction angle is shallow.

**The crossing answer is a parameter along the FIRST line.** One scalar, then one
scaled step from the first line's base point:

```text
                 dot( between_bases × dir_second,  direction_cross )
   along   =    ────────────────────────────────────────────────────
                    dot( direction_cross, direction_cross )

   meet    =    base_first  +  dir_first · along
```

Note what does *not* appear: `base_second` enters only through `between_bases`,
`dir_second` only through the two cross products, and the second line's own
parameter is never formed at all. Three things follow that an implementation
routinely gets wrong:

- **The meet lies exactly on the first line.** Not on the second, and not
  between them. It is the same slot the skew outcome fills with "the
  closest-approach point on the first line" — the crossing case is not a
  different answer, it is the same answer computed where the two lines happen to
  meet.
- **It is not a midpoint.** Solving for a closest-approach point on *each* line
  and averaging the two is algebraically the same thing for coplanar lines, and it
  is a different computation: the two "closest" points differ in their last bits,
  and the average of them is not the point on the first line.
- **It is not a `2 × 2` solve either.** Forming the Gram matrix
  (`dot(dir_first, dir_first)`, `dot(dir_first, dir_second)`,
  `dot(dir_second, dir_second)`) and its right-hand side, solving for both line
  parameters and taking the first, is a third spelling and a third answer. The
  cross-product form above puts the cancellation somewhere else, and on a
  near-parallel pair that placement is what decides the last bit. (Both spellings'
  measured cost is in the table below.)

**The skew answer, for completeness.** Nothing new is solved. The pair is made
coplanar and the crossing formula above is then applied **unchanged**:

- The second line stands off the first, along `direction_cross`, by the
  **common-perpendicular gap vector**

  ```text
     gap  =  direction_cross · ( coplanarity / dot(direction_cross, direction_cross) )
  ```

  — an ordinary vector projection of `between_bases` onto `direction_cross`, whose
  numerator is `coplanarity`, the very scalar the classification just tested. (In
  practice it is formed from the *reversed* difference, `base_first − base_second`,
  which is that scalar's **exact** negation — so it costs a sign, not a
  recomputation.) No distance is recomputed and no square root is taken: the gap is
  only ever used as a vector. This is the **only** quantity from the classification
  that survives into the skew arm — see below.
- Translating the *whole* second line by `−gap` lands it in the first line's plane.
  The crossing rule above, applied to (first line, translated second line), then
  yields a point on the **first** line — the closest-approach point the "Skew"
  bullet above calls for.

  **What does and does not carry across the translation.** A translation preserves
  a line's direction *algebraically*, and it is tempting to conclude that
  `direction_cross` and the quotient's denominator are untouched and may be reused
  from the classification. They may not, and the reason is this block's own
  **carriage rule**: the translated second line is carried as its **two translated
  points**, and the crossing formula re-derives its direction as *their* difference.
  Both points are rounded sums, so that difference does not in general reproduce the
  pre-translation direction bit-for-bit — which means `dir_second`, `direction_cross`
  and `dot(direction_cross, direction_cross)` are all **recomputed after the
  translation**, and are **not** the values the classification tested. So is
  `between_bases`, which now runs to the translated base point. The only quantity
  that survives the translation exactly is `dir_first` — its two points did not move,
  so re-deriving it reproduces the same bits — and `coplanarity` itself, which the
  gap formula consumes *before* the translation and which is available exactly (the
  reversed difference `base_first − base_second` is the exact negation of
  `between_bases`, so the scalar formed from it is the exact negation of the one just
  tested; no distance is recomputed and no square root is taken).

  Caching and reusing the classification's cross product is therefore a real
  divergence, not a bookkeeping detail. Over two hundred thousand random skew pairs
  (directions isotropic with lengths in `[0.5, 4]`, base offsets in `[0.05, 1.5]`,
  gaps in `[−0.5, 0.5]`) the cached reading and the recomputed one land in different
  canonical `1e-5` buckets on about **1%** of pairs; on a family whose two directions
  are deliberately kept within `[2°, 20°)` of each other the rate rises to **6.3%**.
  And unlike every other effect this block names, it is **not capped at one
  quantum**: an ill-conditioned pair amplifies the re-derived denominator's last bits
  into hundreds of quanta. This is the one place in the solve where "the algebra says
  it is the same, so reuse it" is measurably wrong.
- The closest-approach point on the **second** line is that same point displaced
  by `+gap`. So the two answers are separated by exactly the gap vector, and the
  provisional midpoint the face-drop consumes (see the "Skew" bullet above) is the
  first-line point plus **half** the gap.

<a id="two-line-solve-mirroring"></a>

**What has to be mirrored, and what each omission costs.** There are **five axes**
on which a spelling can diverge, and this document names them once here and uses
those names everywhere else:

- the **direction axis** — raw flanking directions, not unit ones;
- the **carriage axis** — each line carried as two points, not as
  point-plus-direction;
- the **normalisation axis** — a single reciprocal scaled into three components
  in the shared `normalise`, not three divisions ([the arithmetic
  box](#normalise-arithmetic));
- the **solve axis** — the cross-product form above, not a Gram `2 × 2` system.
  This axis has **two** distinct ways to go wrong (the Gram system read at the
  first line's parameter, or averaged over both lines' closest points), so the
  table has five rows.
- the **sector-normal axis** — the *unit edge span* the two perpendiculars are
  built about, not the sector face's own normal and not the raw (un-normalised)
  cross product. This axis is **upstream** of the four above — it decides the offset
  lines' *base points* rather than how they are carried or solved, so mirroring all
  four of the others exactly still leaves the boundvert misplaced if this one is
  wrong. What hides it is not the direction angle (at an ordinary angle all five fire
  at comparable rates) but the sector plane's **orientation**: an axis-aligned plane
  suppresses this one and leaves the other four firing. That is why it is stated and
  measured separately, in
  [The edge-span normal, spelled out](#edge-span-normal-arithmetic) — the station
  family the table below uses is planar in `z = 0`, which makes this axis invisible
  by construction. Do not read its absence from the table as an absence of effect;
  read [its own measurement](#edge-span-normal-measurement) and [its worked
  station](#edge-span-normal-worked-station) instead.

The first four were measured **alone** — every other choice held at the value stated
above — on a sweep of planar case-1 sectors (one flank swept across `[2°, 10°)` of
direction angle against a fixed second flank, random flanking lengths in
`[0.5, 4]` and offsets in `[0.05, 1.5]`, four thousand stations):

```text
   axis             single change from the form above         moves   worst
   ─────────────────────────────────────────────────────────────────────────
   direction        unit directions instead of raw             4.7%   1 quantum
   solve            Gram 2x2 solve, point on the first line    4.2%   1 quantum
   solve            Gram 2x2 solve, midpoint of the two        3.9%   1 quantum
   normalisation    per-component division in `normalise`      2.5%   1 quantum
   carriage         point+direction instead of two points      0.1%   1 quantum
   ─────────────────────────────────────────────────────────────────────────
   all four wrong   (solve axis taken at its MIDPOINT variant) 5.7%   1 quantum
```

The combined row takes the solve axis at its **midpoint** variant, which is the
one the fixture-level pin below also contrasts against. Substituting the
point-on-first variant there is a *different* combination and is not what the
`5.7%` counts; it was not measured.

(Stations counted on the canonical `1e-5` grid, which quantises in `f32` — see
[`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md), "Tolerance is a grid, not a
metric". Quantising the same values in `f64` instead moves a handful of stations
across the boundary, which is its own reason to be careful when reproducing these
figures.)

Mirroring **all** of them is **bit-identical** to the reference — zero divergent
stations over six thousand random planar sectors spanning `[2°, 90°)` of direction
angle. Mirroring some but not all is **not monotone**: the errors partially cancel,
so a half-migration can measure *worse* on a given fixture than doing nothing.
Treat the list as one change. (That figure, and the whole table, hold the
**sector-normal axis** at its stated form, since the family is planar in `z = 0`
where the axis's spellings coincide. On a *tilted* sector plane a
mirror-all-but-the-sector-normal implementation is **not** bit-identical — with one
carve-out: at `θ_dir < SMALL_ANG = 10°` with a face present, case 1's shallow-angle
exception *does* prescribe the face's own normal, so on that slice of the band the
substitution is the rule and the two agree by construction. The divergence is a
statement about **`θ_dir ≥ 10°`**. The non-monotonicity above is exactly why that
combination can look like a regression: the last four axes migrating correctly
*removes* the cancellation that was hiding a wrong sector normal.)

Two boundaries on how much this matters. **Above**: every divergence in the table
is exactly **one quantum** (`1e-5`) once the sector is outside the `2°` band, at
every offset and every flanking length probed; there is no configuration in which a
wrong association produces a *visibly* wrong boundvert. It is a strict-comparison
concern, not a geometric one. **Below**: inside the band the same sweep reaches
**three** quanta — but nothing inside the band reaches this solve, because the
ladder claims it first, so that figure describes the solve's conditioning, not the
operator's behaviour.

**Accuracy is not the argument, and must not be used as one.** It is tempting to
justify the reference's association by evaluating the meet in double precision and
observing that the reference rounds "correctly". It does not, systematically:
across 594 stations on [the worked fixture family
below](#two-line-solve-worked-station) where the reference and the
**all-four-wrong** spelling disagree, the reference matches the exact-arithmetic
rounding on **286** and the other on **308**. Neither is the more
accurate computation; they are simply *different* computations, and only one of
them is the reference's. Reverse-engineering the association from "which side of
the tie looks right" will therefore point the wrong way about half the time —
derive it from the arithmetic, as stated above, and pin it against the oracle.

(Those three figures count the **all-four-wrong** contrast. The pin below quotes a
near-identical split — `591 / 282 / 309` — over the same fixture family against the
**Gram-midpoint** contrast alone, i.e. the solve axis moved by itself. Two
different contrasts, two different station sets, the same conclusion; when
reproducing either, name which contrast is being counted.)

<a id="two-line-solve-worked-station"></a>

**Worked station (oracle-pinned).** On
[`Fixture::reflex_corner_face_fan(0.08)`](../../../bmesh-compat-tests/src/fixtures.rs)
the reflex sector's direction angle is `atan(0.08/2) = 2.29061°` — just outside the
band, so the planar case-1 solve is what runs — and its flanking edges are `C` at
length `√4.0064` (bearing `−2.29061°`, taken *into* `v`) and `A` at length `2`
(bearing `180°`, taken *out* of `v`). The sector is planar with normal `+z`, so
both offset lines lie in `z = 0` and their exact crossing is

```text
   x  =  offset · ( drop/flank_len − 2(1 − 2/flank_len)/drop ),     y = offset

   with   drop      =  0.08                     // the fixture's flank_drop
          flank_len =  √(4 + drop²)  =  √4.0064 // the C spoke's length
```

(That reduces exactly to `offset · tan(θ_dir/2)`, as the crossing identity
requires; carrying it in the un-reduced form is the point, since that is the form
whose cancellation the `f32` solve actually suffers.)

At `offset = 0.75` that is `x = 0.014994005`, i.e. **`1499.4005` quanta**. State
all of those digits: the rounding boundary is at **`1499.5`**, so the margin that
decides this station is **`0.0995` of a quantum** — a tenth, not the six-tenths
that separate it from `1500`. That margin is the entire reason the station is
worth writing down. The `(flank_len − 2)/drop` cancellation runs about
`1250 : 1`, which turns an `f32` last place at magnitude `4` into roughly a
**fifth** of a quantum in the meet — the same order as the margin itself, so the
spellings this block measures genuinely land on either side of the tie. (A margin
of six-tenths of a quantum would be four times the whole perturbation and could
not be crossed by any of them; the figure has to be the small one for the station
to say anything.) The stated arithmetic lands on `1499` and so does the reference;
the midpoint spelling lands on `1500`.

Two further stations on the same fixture part the **direction** axis rather than
the solve axis — `flank_drop = 0.077` at `offset = 0.35` (`673` against `674`),
and `0.317` at `0.60` (`4725` against `4726`) — where normalising the flanking
directions before building the offset lines moves the meet by the same single
quantum, with the solve untouched.

The pin is
[`bevel_edge_junction_planar_case1_solve_arithmetic_mirrors_the_oracle_last_bit_oracle`](../../../bmesh-compat-tests/tests/op_bevel.rs),
which evaluates this block's arithmetic in `f32` from the fixture's own coordinates
at eighteen stations and requires the result to be the boundvert BMesh placed, with
**all five** contrast spellings' answers **absent** wherever they differ. It carries
a floor on how many stations discriminate **each of the four axes named above** —
including the two rarest, the **normalisation** and **carriage** axes, whose
contrasts fire on well under one station in a thousand of this fixture family and
so needed stations picked for them specifically — so no axis can go quietly
vacuous. Its
cross-backend companion, `bevel_edge_junction_planar_case1_just_outside_the_band_loses_a_quantum_reflex_corner_face_fan`,
is `#[ignore]`d for exactly the divergence this block explains.

## The face-drop step (non-planar sectors only)

A provisional midpoint between two skew offset lines floats in space, not on the
surface. When the sector has **out-of-plane in-between edges** *and* both flanking
offsets are `> 0` — the same gate, phrased identically, as the "Face-drop runs"
bullet above — the meet is **dropped onto a face that actually lies inside the
sector**:

- Walk the sector's edges **in disk order starting from the first flanking
  beveled edge `g_k` itself** and advancing edge by edge up to (but not
  including) the second flanking edge `g_(k+1)`. For each edge in that walk take
  the **face just forward of it in the disk** — the face on the side toward the
  next edge — and project the provisional meet onto **a plane through the junction
  vertex `v` whose normal is that face's normal**. The drop point is the closest
  point on *that* plane to the meet (subtract from the meet its signed distance to
  the plane, along the face normal).

  The plane is anchored at **`v`, not at the face itself.** Use the junction
  vertex as the plane's base point and the face's normal as the plane's normal —
  do **not** use the face's own supporting plane (the plane through the face's
  vertices / centroid). For a *non-planar* sector face the two differ: the face's
  true plane need not pass through `v`, and dropping onto it instead of onto the
  `v`-anchored plane displaces the boundvert by the gap between the two planes —
  on an irregular junction that is an error of order the offset itself (it can
  reach ~0.1 mesh unit at `offset ≈ 0.3`), out of all proportion to the small
  in-plane correction the drop is meant to apply. The `v`-anchored plane shares
  the face's *orientation* but is pinned to the corner the bevel is being built
  around, which is what keeps the drop a small on-surface nudge rather than a
  translation onto a distant parallel plane.

- Accept the **first** projection (in that disk-order walk) that lands **between
  the two edges bounding that face** at `v` — i.e. inside the angular wedge that
  face occupies at the junction. It is **first-in-walk, not nearest**: the walk
  order is the tie-breaker, so as soon as one face's drop is in-wedge it wins and
  the remaining faces are not even tested; there is no "pick the closest of all
  in-wedge faces" step. The **in-wedge test** is an angular-bounds comparison
  oriented by the face normal: the two bounding edges are **the walk edge
  currently being tested and the next edge after it in disk order** (the two edges
  that share that forward face at `v`) — not two arbitrary edges of the face. Let
  `d1` and `d2` be their directions (from `v`), and `dp` the direction from `v` to
  the projected point. Measure
  the swept angle from `d1` to `d2` and the swept angle from `d1` to `dp`, both as
  *signed* sweeps in the face's winding sense — take each unsigned angle in
  `[0, π]` and replace it by `2π −` that angle when the cross product of its two
  directions points *against* the face normal (`cross(d1, d2)·n < 0`, and likewise
  for `cross(d1, dp)·n`), so reflex wedges are measured correctly. The point is
  in-wedge when the `d1→dp` sweep overshoots the `d1→d2` sweep **by strictly less
  than the angular tolerance `EPS_ANG = 2°` (≈ 0.0349 rad)** — i.e. accept when

  ```text
     wedge_sweep(d1→d2) − drop_sweep(d1→dp) > −EPS_ANG      // EPS_ANG = 2°
  ```

  That `2°` is **not** a numerical round-off guard; it is a genuine geometric
  slack, and its exact magnitude is load-bearing. At `2°` it is wide enough to
  **admit a first face whose drop overshoots its own wedge by a degree or so**,
  which is precisely what a *marginal* case-3 sector produces: when the two
  flanking offset lines both hug the sector's lone in-between silhouette edge, the
  provisional midpoint sits right on the shared wedge boundary, and the first
  face's drop sweeps only ~1–1.5° past its wedge (see the two-petal worked example
  below, where `F1` overshoots `≈ 1.3°` and BMesh **accepts** it). Implementing
  this test with a *tight* epsilon (e.g. `1e-4 rad`) is a real parity bug: it
  wrongly **rejects** that marginally-overshooting first face and advances the
  walk to the next forward face, landing the boundvert on the wrong drop. The same
  `2°` must simultaneously **reject** an *egregiously* out-of-wedge first face
  (the three-petal example below, where `F1` overshoots `≈ 47°`). One tolerance
  covers both petal counts — do not special-case by petal count. That projected
  point becomes `B_k`.
- When an in-between edge has been flagged as the **in-plane reference** for a
  `loop_slide` placement (§8.8), skip any candidate face that is **coplanar with
  that reference edge's forward face** — i.e. whose normal is parallel or
  anti-parallel to the in-plane reference's forward-face normal (their angle near
  `0` or near `π`, within the same small angular tolerance used elsewhere). This
  is a coplanarity test on the *normals*, not an edge-identity test: it drops any
  face lying in the slide's plane, so the meet is not dropped onto the very plane
  the slide is sliding along.

If no face projection lands in-wedge, the provisional midpoint stands. This drop
keeps the patch on the existing surface instead of floating off it, and it is the
junction analogue of the §4.1 / §7.3.1 overshoot guard — but note it operates on
the **two-line midpoint**, never on a global least-squares solution.

## Worked example: the 2° tolerance decides *both* a two-petal and a three-petal sector

The `2°` in-wedge tolerance is what lets a **single** acceptance rule reproduce
BMesh across petal counts. The number of candidate faces the walk can test is
exactly `1 + (#in-between edges)`: the walk starts at `g_k`'s own forward face and
adds one face per in-between edge. So a **two-petal** case-3 sector (one
out-of-plane in-between edge) offers **two** candidate faces, and a **three-petal**
sector (two out-of-plane in-between edges) offers **three**. The two petal counts
put the *first* face's drop at opposite ends of the overshoot scale, and the same
`2°` slack must get both right:

- In a **two-petal** sector both flanking offset lines hug the sector's lone
  in-between silhouette edge, so the provisional midpoint sits right on the
  *shared boundary* between the first two candidate wedges. The first face's drop
  therefore sweeps only **a degree or so past** its own wedge — a marginal
  overshoot the `2°` slack **absorbs**, so `F1` is **accepted**. This is the case
  a too-tight epsilon breaks: with a `1e-4 rad` threshold the ~1.3° overshoot
  reads as out-of-wedge, `F1` is wrongly rejected, and the walk lands the
  boundvert on `F2`'s drop instead.

- In a **three-petal** sector the two in-between edges push the midpoint deep into
  the sector interior (near the middle petal), so the first face's drop sweeps
  **tens of degrees past** its wedge — an egregious overshoot the `2°` slack
  cannot absorb, so `F1` is **rejected** and the walk advances to `F2`. Here the
  accept-first-without-testing error grows to roughly the offset itself: getting
  the rejection wrong shifts the boundvert by ~the offset along the surface
  normal, and — because the wrong and right drops land near the same in-plane
  `(x, y)` — the error shows up almost entirely as a spurious lift in the
  out-of-plane coordinate.

Both examples below run on the same fixture: an irregular four-spoke apex fan at
the origin `v`, its four spokes running to `(2, 0, 0.5)`, `(0.5, 2, 0)`,
`(-2, 0.3, 0.6)`, `(-0.5, -2, 0)` (two of them lifted, so every petal is
non-planar and every spoke is a silhouette edge), closed by four quad petals at
`offset = 0.3`, `segments = 1`. Label the four forward petal faces `A`, `B`, `C`,
`D` (the face just CCW-forward of spokes 1, 2, 3, 4 respectively); their
`v`-anchored plane normals are

```text
   A ≈ (-0.140, +0.140, 0.980)     C ≈ (+0.154, -0.154, 0.976)
   B ≈ (+0.140, +0.140, 0.980)     D ≈ (-0.110, -0.110, 0.988)
```

### Two-petal: the marginal accept the `2°` slack must let through

Bevel two **opposite** spokes, `{0,1}` and `{0,3}`. The sector running from spoke
3 to spoke 1 (CCW) wraps the single un-beveled silhouette spoke 4 — a two-petal
case-3 sector with candidate faces `C` (spoke 3's forward face) then `D` (spoke
4's forward face). Its two case-3 offset lines come out skew; their
closest-points midpoint is

```text
   P_mid ≈ (-0.0706, -0.2961, +0.0001)
```

The face-drop walk tests `C` first:

| Face | dropped point | `d1→d2` wedge | `d1→dp` sweep | overshoot | verdict |
|---|---|---|---|---|---|
| `C` | `(-0.07593, -0.29070, -0.03391)` | 84.7° | 86.0° | **+1.30°** | **accepted** — overshoot ≤ 2° slack |
| `D` | `(-0.06613, -0.29164, -0.03975)` | 103.6° | 7.7° | −95.9° | (not reached) |

`C`'s drop `(-0.07593, -0.29070, -0.03391)` is the boundvert `B_k`. Note that `C`
does **not** land strictly inside its wedge — its drop sweeps `86.0°`, `1.30°`
past the `84.7°` wedge — yet BMesh accepts it because the overshoot is within the
`2°` tolerance. An implementation with a tight epsilon rejects `C`, advances to
`D`, and lands the boundvert at `D`'s drop `(-0.06613, -0.29164, -0.03975)`
instead — a small `≈ 0.011`-unit error that is **in-plane-dominated**: the
displacement `C − D ≈ (−0.0098, +0.0009, +0.0058)` moves ≈ 0.0098 within the
`(x, y)` plane against only ≈ 0.0058 in `z`, and decomposed along the forward
face normal `C ≈ (0.154, −0.154, 0.976)` it is ≈ 0.0107 in-plane versus only
≈ 0.004 out-of-plane. This marginal accept is invisible on a
planar sector and only appears once the sector is non-planar, which is why it went
unnoticed until an irregular junction exercised it. The complementary sector
(spoke 1 → spoke 3, wrapping spoke 2) is the mirror of this one: its `F1` overshoots
`≈ 1.17°` and is likewise accepted, landing `(0.07496, 0.29166, -0.03096)`.

### Three-petal: the egregious reject the same `2°` slack must still make

Now bevel two **adjacent** spokes, `{0,1}` and `{0,2}` — the pair flanking the
first petal (face `A`). That pair's own petal is a single-face case-1 sector; the
**complementary** sector runs from spoke 2 to spoke 1 (CCW) and wraps the other
three petals, with **two** out-of-plane in-between edges (the un-beveled
silhouette spokes 3 and 4), so it is a three-petal case-3 sector. Build its two
offset lines by the case-3 rule (each line's normal is the cross of its flanking
beveled edge with the adjacent in-between edge, sign-fixed by the petal between
them). They come out skew; their closest-points midpoint is

```text
   P_mid ≈ (-0.3501, -0.2948, +0.0108)
```

The face-drop walk visits `B` (spoke 2's forward face), then `C` (spoke 3's),
then `D` (spoke 4's). Only the first two are reached before an acceptance:

| Face | dropped point | `d1→d2` wedge | `d1→dp` sweep | overshoot | verdict |
|---|---|---|---|---|---|
| `B` | `(-0.3390, -0.2836, +0.0889)` | 95.3° | 142.5° | **+47.2°** | **rejected** — overshoot ≫ 2° slack |
| `C` | `(-0.3504, -0.2945, +0.0088)` | 84.7° | 50.2° | −34.5° | **accepted** — in-wedge |

The accepted drop `(-0.3504, -0.2945, +0.0088)` is the boundvert `B_k`. `B`'s drop
is a perfectly good *projection* — it sits on `B`'s `v`-anchored plane — but its
direction from `v` sweeps `142.5°`, `47.2°` past the `95.3°` wedge `B` occupies,
far beyond the `2°` slack, so it lies on the far side of the fan and is discarded.
The correct boundvert lifts only `+0.0088` off the base plane; taking `B`'s
projection instead would lift it `+0.0889` — an error of `≈ 0.08` in the
out-of-plane coordinate at `offset = 0.3`, with the in-plane `(x, y)` barely moved
(`B` and `C`'s drops agree there to `~0.01`).

Reading the two tables together fixes the tolerance. The two-petal `F1`
(`+1.30°` over) and the three-petal `F1` (`+47.2°` over) sit on opposite sides of
the `2°` threshold, so **any** tolerance in the open interval `(1.30°, 47.2°)`
reproduces BMesh on this fixture; BMesh's actual value is `2°`. A threshold at or
below `~1.3°` (such as `1e-4 rad`) wrongly rejects the two-petal marginal accept
and regresses it; a threshold above `~47°` would wrongly accept the three-petal
egregious overshoot. The in-wedge test is therefore neither a strict
inside/outside test nor a free-floating "nearest face" pick — it is a
**bounded-overshoot** first-in-walk accept with a fixed `2°` angular budget.

An implementation that accepts the first face's projection **without** the
in-wedge test — or that computes the wedge bounds from the wrong pair of edges, or
that uses too tight a tolerance — lands the boundvert on the wrong drop. The
in-wedge test is therefore not a corner-case guard: on the three-petal sector it
must *reject* a boundvert whose correct forward face is not the first in the walk
(a `≈ 0.08` error if it fires wrong), and on the two-petal sector it must *not*
reject a first face that only marginally overshoots (a `≈ 0.011` error if it fires
wrong). The `2°` budget is exactly what threads both.

## Parallel and anti-parallel special cases

<a id="collinear-ladder"></a>

Before the line-line solve, two near-degenerate edge angles are handled directly,
because two collinear edges give offset lines that never cross. **Neither branch
builds an offset line at all**, and neither runs any of the machinery downstream
of the solve — no zero-offset overshoot guard, no face-drop, no skew resolution.
Each produces its point directly and returns.

<a id="direction-convention"></a>

**The convention, stated once.** It governs the whole of §7.6.2, not just this
ladder: everywhere this document says "the first flanking edge's direction" or
"the second's", it means the two vectors bound here. Both ladder branches are
selected on the **direction
angle** `θ_dir` (§7.5.1, "Three regimes"), the unsigned angle between two vectors
bound as follows:

```text
   dir_first   =  v − (far endpoint of the FIRST flanking edge)     // INTO v
   dir_second  =  (far endpoint of the SECOND flanking edge) − v    // OUT OF v
   θ_dir       =  angle_between(dir_first, dir_second)   ∈ [0°, 180°]
```

Under that convention a direction angle
near `0` means the two edges run nearly **straight through** `v` (they point
opposite ways out of it — `v` is an interior point of a nearly straight line), and
a direction angle near `180°` means they **double back** (they point almost the
*same* way out of `v`, enclosing a near-zero-area sliver). This is *not* the
wedge/opening angle `θ` of the `t / sin(θ/2)` crossing identity above, which is
its supplement: `θ_wedge = 180° − θ_dir`. The vendor-neutral names below —
"parallel" / "anti-parallel" — refer to the two **directions** as bound by that
convention, not to the two edges as rays out of `v`.

**The whole ladder.** Both tests use the same `EPS_ANG = 2°` and both are
strict:

```text
   θ_dir < EPS_ANG              → bullet 1: the STRAIGHT-THROUGH corner.
                                  Perpendicular push, magnitude
                                  max(first_off, second_off) / cos(θ_dir / 2).

   |θ_dir − 180°| < EPS_ANG     → bullet 2: the DOUBLED-BACK corner.
                                  Slide along the SECOND edge by
                                  max(first_off, second_off), through §4.1's
                                  shared slide primitive.

   otherwise                    → the ordinary two-line solve above (build both
                                  offset lines, intersect, then the zero-offset
                                  guard and — where it applies — the face-drop).
```

The two bands are **disjoint** — they are `2°`-wide neighbourhoods of `0°` and
`180°` on a range of `180°` — so no `θ_dir` satisfies both and the order the two
tests are written in cannot matter. (That would stop being true only for an
`EPS_ANG` above `90°`, which is not a value this operator has.) Nothing below
depends on evaluating one before the other; what *does* matter, and matters a
great deal, is which of the two fires — the two answers lie on perpendicular
axes.

**`θ_dir` is symmetric in the pair; the *answer* is not.** Swapping which edge is
first and which is second leaves `θ_dir` unchanged (`angle(−r₁, r₂)` and
`angle(−r₂, r₁)` are both `180° − angle(r₁, r₂)`, where `r₁`, `r₂` are the two
rays out of `v`). So **both** sectors flanked by the same near-collinear pair
take the **same** branch — a doubled-back pair of beveled spokes produces two
doubled-back sectors, not one of each. What the ordering *does* decide is where
bullet 2's point lands, because the slide runs along the **second** edge: the two
sectors of a doubled-back pair therefore slide along **different** edges and land
in different places. That asymmetry is the single most easily-mis-implemented
fact in this subsection, and it is measured under bullet 2 below.

**What varies within one vertex is the pair, not the ordering.** A vertex can
easily host one straight-through sector and one doubled-back sector — but only
because the two sectors are flanked by *different edge pairs*. The canonical
example is a terminal (§7.5.1) whose beveled edge `E` and both legs are nearly
collinear. Its two sectors are `(leg_prev, E)` and `(E, leg_next)`, and **one of
them is doubled-back and the other straight-through** — the one whose two edges
leave `v` on the *same* side is the doubled-back one (`θ_dir ≈ 180°`, it slides),
the one whose edges leave on *opposite* sides is straight-through (`θ_dir ≈ 0`,
it pushes perpendicular). One terminal, both branches, and the ladder reproduces
both without a special case.

**Which of the two is which follows from the geometry, not from the prev/next
labels.** Whether the leg on the `prev` side happens to be the one pointing the
same way as `E` is a fact about where the legs run *and* about the disk order,
and the disk order is the mesh's winding. Reverse the winding — moving no vertex
— and `leg_prev` and `leg_next` trade places, so `(leg_prev, E)` flips from
doubled-back to straight-through. Any statement of the form "the `(leg_prev, E)`
pair slides" is therefore a statement about one particular fixture, and it is
quoted as such under the zero-area pin below. What is winding-*invariant* here is
only the pairing: one sector doubles back, the other runs straight through.

> **The trap this convention exists to avoid — oracle-pinned.** Two **collinear
> beveled edges that form a straight line through `v`** — their rays out of `v`
> pointing in *opposite* directions, which one is tempted to call "anti-parallel
> edges" — are the **`θ_dir ≈ 0` PARALLEL** branch (bullet 1), **not** the
> `θ_dir ≈ 180°` anti-parallel branch (bullet 2). Taking the first direction
> *into* `v` and the second *out* of `v` folds the two opposite rays onto the
> *same* vector, so `θ_dir → 0`. This is exactly the config at the middle vertex
> of a straight run of edges when the two opposite spokes are both beveled (e.g.
> the interior vertex of a flat grid where the two collinear spokes are beveled,
> leaving two flat half-plane sectors, each holding one perpendicular in-plane
> leg). BMesh places such a boundvert by the **perpendicular push** of bullet 1:
> it lands one offset out **square to the beveled edges**, which on the flat grid
> means exactly along the sector's in-plane leg. It does **not**
> slide along the common edge line. Misclassifying this as anti-parallel and
> applying bullet 2's slide is a parity bug — it puts the boundvert on the wrong
> axis entirely, along the beveled edges instead of perpendicular to them. The
> "Parallel or collinear (the exact-zero branch)" bullet above resolves to the same
> perpendicular-offset point, so all three descriptions agree *for this
> geometry*; the only wrong answer is the anti-parallel slide.

- **Directions nearly parallel — `θ_dir ≈ 0` — the straight-through corner.**
  The two edges are nearly collinear *through* `v` (their rays out of `v` point
  in *opposite* directions — this is the config of two beveled spokes on a
  straight run of edges, **not** the double-back of bullet 2, per the trap note
  above), so the two offset lines get pushed sideways the same way, land on top
  of each other, and have no isolated crossing. The meet is therefore placed
  straight out from `v`, perpendicular to both edges. Sum the two directions to
  get the common direction, cross that with a sector normal to get the
  perpendicular, and push out along it:

  ```text
     common         =  dir_first + dir_second
     perpendicular  =  normalise(common × sector_normal)
     d              =  max(first_off, second_off) / cos(θ_dir / 2)
     meet           =  v + perpendicular · d
  ```

  Four things those four lines do not say on their own:

  - **`dir_first` and `dir_second` are bound as in ["The convention, stated
    once"](#direction-convention) above** — the first taken *into* `v`, the
    second *out* of it. Near
    `θ_dir = 0` they are therefore nearly **equal**, so their sum is well
    conditioned and roughly twice either of them. That is why this branch adds
    rather than subtracts; on the two rays out of `v` the same quantity would be
    a difference.
  - **The sum is over the raw, full-length direction vectors, not unit ones.**
    Measured below.
  - **`sector_normal` is used exactly as the three sources hand it over** — not
    re-normalised, not sign-fixed, not rescued when it is zero. Each of those
    three omissions is load-bearing, and all three are covered below.
  - **The cross is taken in the order `common × sector_normal`, not the reverse.**
    That is what makes the push point *into* the sector rather than out of it;
    reversing the arguments lands the boundvert at the point reflection through
    `v`, i.e. exactly `2d` away from where it belongs.

  **The sum is over raw direction vectors, and it is measurable.** Normalising
  `dir_first` and `dir_second` before adding them is the natural-looking
  simplification and it is wrong. When the two edges differ in length the raw sum
  leans toward the longer one, and that lean survives into the perpendicular and
  therefore into the boundvert. **Oracle pin:** on
  [`Fixture::near_collinear_terminal_strip()`](../../../bmesh-compat-tests/src/fixtures.rs)
  — flanking-edge lengths `2` and `3.00042`, bearings `≈ 0.955°` apart — at
  `offset = 0.5`, the raw sum puts the boundvert `0.00500` off the axis while the
  unit-vector sum puts it `0.00417`: an `83`-quanta divergence on the canonical
  `1e-5` grid, from a `θ_dir` of under one degree. The arm is
  `bevel_edge_near_degenerate_ladder_push_sums_raw_directions_and_slides_the_second_edge_oracle`,
  which also carries the `offset = 6` row where the same choice moves the `x`
  component from `0.06` to `0.05` — a thousand quanta. Two independent conditions
  each hide the lean, and a fixture must avoid **both** to be discriminating:
  equal flanking-edge lengths (the two sums then differ only by scale), and
  `θ_dir` exactly `0` (parallel vectors sum to the same *direction* however they
  are scaled). A symmetric grid fixture has both, which is why the exactly-collinear
  pin below says nothing about this half of the rule.

  As `θ_dir → 0`, `cos(θ_dir/2) → 1`, so `d → offset`: a straight perpendicular
  push of one `offset` out from `v`, which is exactly right for a point sitting
  mid-line. Note this is the **same** identity as the crossing case's
  `t / sin(θ_wedge/2)` written in the supplementary angle
  (`sin(θ_wedge/2) = cos(θ_dir/2)`), so the branch agrees with the general case in
  the limit and does not introduce a discontinuity. It exists for **numerical**
  reasons — the line-line solve is what degenerates as the two offset lines
  coincide, not the geometry. The `offset` used is the **larger** of the two
  sides' offsets, so symmetric situations elsewhere on the mesh resolve
  consistently regardless of which edge played which role.

  **Where `sector_normal` comes from, in order.** Exactly one of three sources,
  and each fallback is tried only when the previous one is unavailable:

  1. **The sector's own face**, when the sector *has* one in the sense
     "Building the two offset lines" above uses when it splits the junction into
     three cases — that is, in **case 1** (no in-between edges at all) and
     **case 2** (in-between edges, all in-plane, so the sector still lies in one
     plane). In both, one face is taken to fill
     the sector: **the face just forward of the first flanking edge**. In case 1
     and at a terminal the two flanking edges are disk-**adjacent**, so that is
     also "the face just before the second" and the two descriptions name the
     same face; in case 2 they are not adjacent and only the first-forward
     reading is right. Its normal is taken
     **directly**, not sign-fixed against anything; there is no edge-span cross
     product on this branch (the two edge directions are near-collinear, so there
     is nothing to span).

     Read "when the sector has one" as *when a single face is nominated for the
     sector*, not as *when some face lies forward of the first flanking edge* —
     the latter is true at every faced junction, including the multi-face ones,
     and would make source 2 unreachable. The one way source 1 comes up empty at
     a **faced** sector is case 3.
  2. Otherwise — **case 3**, a non-planar sector with at least one out-of-plane
     in-between edge, where no single face fills the sector — the **mean of the
     forward-face normals** over the edges walked from the first flanking edge up
     to (but not including) the second, the same walk the face-drop uses. Edges
     whose forward face is absent contribute nothing; the sum is divided by the
     number of faces that *did* contribute.

     Two things about that mean are worth being exact about. **It is a mean of
     unit normals** — every face normal in this model is unit-length (a zero-area
     face's is the zero vector; see the [zero-area pin](#zero-area-sector-collapse)
     below), so no contribution
     is area- or angle-weighted, and an area-weighted mean would point somewhere
     else. And **the divisor is inert**: the result is immediately crossed with
     `common` and the product normalised, so only the sum's *direction* survives.
     Dividing by the count or not gives the same boundvert; normalising the
     *contributions* differently does not.

     This is the *only* place in the operator that averages incident face
     normals. §7.5.1's box states the same precedence from the terminal's side
     and explains why this source is unreachable there — a terminal's flanking
     edges are disk-adjacent, so the walk is one edge long and its forward face
     is the very face source 1 asked for.
  3. Otherwise (no face anywhere in the span — a wire or fully open sector),
     `v`'s **vertex normal**.

  Every normal in this ladder is a stored one; bevel recomputes none of them
  before reading ([`../../BMESH.md`](../../BMESH.md) §11.3).

  **The perpendicular has no rescue, and that is observable.** There is no
  degenerate-case branch here — no test on `sector_normal`, no test on the cross
  product, no substitute normal. What absorbs the degenerate input is the
  **normalisation itself**, and it is the *zero-returning* normalisation §4.1
  already specifies for the slide direction, on the same floor:

  <a id="shared-normalise"></a>

  ```text
     normalise(u)  =  u * (1 / sqrt(dot(u, u)))    when  dot(u, u) >  DIRECTION_FLOOR_SQ
                   =  (0, 0, 0)                    otherwise      // NOT NaN, not a panic
  ```

  with `DIRECTION_FLOOR_SQ = 1.0e-35` — the same constant, on the same squared
  length, as [§4.1's slide primitive](04-ring-vert-placement.md#slide-primitive). Every `normalise` and
  every `.normalize()` in this document is that operation; an unguarded
  `u / u.length()` is **not**, and substituting one here emits a non-finite
  coordinate at exactly the input this paragraph is about. (§4.1 makes the
  identical point for the slide direction: the floor is what makes a degenerate
  input land somewhere defined instead of producing NaN.)

  <a id="normalise-arithmetic"></a>

  **The arithmetic, not just the floor.** The line above is written the way it is
  on purpose, and the spelling is load-bearing at the quantum scale. Four
  statements, all of them observable:

  1. **The guarded quantity is the squared length**, `dot(u, u)`, accumulated as
     `x·x + y·y + z·z` — never `|u|`. The guard runs **before** any square root,
     which is why the constant is stated on the square: the squared length is
     needed anyway to obtain the length, so guarding on it is free, and no
     square root is ever taken of a value the operation is about to reject.
  2. **The test is a strict `>`.** A squared length *exactly equal* to the floor
     takes the **zero** branch. Note this is the opposite side from §4.1's slide
     clamp, whose equally strict `>` leaves the boundary case *unclamped* — both
     are `>`, but here equality gets the degenerate answer and there it gets the
     ordinary one. The two boundaries are independent; do not carry one
     convention onto the other.
  3. **Above the floor, the unit vector is a *scaling*, not three divisions.**
     The square root of that same squared length is taken once, **one** scalar
     reciprocal `1 / length` is formed, and that single scalar is multiplied into
     each of the three components. Writing `u.x / length`, `u.y / length`,
     `u.z / length` instead is a different computation: it performs one correctly
     rounded division per component, where the reciprocal form performs one
     rounding to form `1 / length` and then one more per component. Same value to
     within an ulp per component; not the same bits.
  4. **The operation also reports the length** — the post-`sqrt` value above the
     floor, and exactly `0` on the floored branch. That report is what lets a
     caller avoid computing the length a second time, and it is what the
     **reference's** route through the slide of [§4.1](04-ring-vert-placement.md#slide-primitive) rides on:
     normalise first, read back a length of `0`, clamp the slide distance against
     that `0`, and scale the zero direction by the resulting negative distance to
     land on `v`. Note that this is the *alternative* route §4.1 describes in
     prose, **not** the early-return shape §4.1 prints — that variant tests the
     squared length itself, returns before any normalisation, and computes its own
     length, so it never consumes this report at all. Both land on `v`; only one
     of them calls this operation.

  One ulp per component sounds inconsequential, and for most *placements* in this
  document it is — but §7.6.2's offset lines are consumed by a solve that can
  amplify it. Swapping the reciprocal form for per-component division, changing
  nothing else, moves the boundvert by a whole canonical quantum on **2.5%** of
  shallow planar sectors ([the measurement is in the table
  here](#two-line-solve-mirroring)) — the **normalisation axis** of that table.
  Use the reciprocal form.
  ([The arithmetic of the two-line solve](#two-line-solve-arithmetic), earlier in
  §7.6.2, is the companion statement for the solve that consumes these unit
  vectors, and it is where the normalisation's contribution is separated from the
  solve's.)

  Follow that through. When `common × sector_normal` is the zero vector, the
  normalisation returns the zero vector, so `perpendicular * d` is the zero
  vector whatever `d` is, and `meet = v + 0` — **the meet lands exactly on `v`**.
  That is *derived*, not stipulated, and it is not a pathological path: it is the
  reference's answer whenever the sector's face is **zero-area**, because a
  degenerate face's normal is the zero vector and source 1 hands it over as-is
  (source 1 is a direct take — it does not inspect what it took). Do **not**
  substitute a synthetic normal (an axis, the vertex normal, a neighbouring
  face's) when source 1 yields zero: an implementation that does will push the
  full `offset` off-axis where the reference does not move the point at all, and
  the divergence is exactly `offset` in world units. This is what places the two
  collapsed strip verts of the zero-area oracle pin below.

  A zero cross product has one other possible cause — `common` itself vanishing —
  and this bullet can never see it. `dir_first + dir_second` cancels only when
  `dir_first = −dir_second`, i.e. when the two flanking edges run to the *same*
  far endpoint; and that is `θ_dir = 180°` exactly, which bullet 2 claims first.
  So on this branch a zero cross product always means a zero *normal*. Worth
  knowing only so that "the cross product came out zero" is not mis-filed as
  something the direction sum could have caused.

  **Oracle pin (exactly collinear, planar sector).** Bevel the two collinear
  spokes meeting at an interior vertex `v` of a flat grid — the spokes run along
  `x`, so each half-plane sector's in-plane leg runs along `y` — at
  `offset = 0.25`. This is `θ_dir = 0` exactly, so `d = offset / cos(0) = 0.25`,
  and the two sectors place their boundverts one offset out *along the `y` leg*,
  perpendicular to the beveled `x` spokes: at `v = (2, 1, 0)` on a unit grid they
  read `(2, 1.25, 0)` and `(2, 0.75, 0)`. Sliding along the
  common edge line (bullet 2's rule) would instead give the wrong `(1.75, 1, 0)`
  and `(2.25, 1, 0)`; the perpendicular push is what BMesh does here, at every
  segment count.

  <a id="zero-area-sector-collapse"></a>

  **Oracle pin (zero-area sector — the push collapses onto `v`).** Take the
  degenerate strip
  [`Fixture::shared_edge_with_two_collinear_ears()`](../../../bmesh-compat-tests/src/fixtures.rs)
  — four collinear vertices `(0,0,0)`, `(2,0,0)`, `(−1,0,0)`, `(3,0,0)` closed by
  two **zero-area** triangles sharing `{0,1}` — and bevel `{0,1}` at
  `offset = 0.1`. Each endpoint of `{0,1}` is a terminal whose two sides split
  across the ladder exactly as "What varies within one vertex" describes: the
  doubled-back side slides (bullet 2) and the straight-through side pushes
  (this bullet). On **this fixture as built**, the doubled-back pair happens to be
  `(leg_prev, E)` at both terminals — an instance of the split, not a rule; on the
  reverse winding the same two branches attach to the other labels. Because both
  faces are zero-area, both pushes collapse, and the four new points read

  ```text
     at v = (0,0,0):   slide  → (0.1, 0, 0)      push → (0, 0, 0)   ← ON v
     at v = (2,0,0):   slide  → (1.9, 0, 0)      push → (2, 0, 0)   ← ON v
  ```

  The two collapsed verts sit *exactly* on the original coordinates, so the
  canonical form is easy to misread as "the original vertices survived" — they
  did not; they were killed and replaced by strip verts that happen to land on
  the same coordinates. An implementation that rescues the zero normal reads
  `(0, 0.1, 0)` and `(2, −0.1, 0)` instead, one whole `offset` away on the
  perpendicular axis, with `V`/`E`/`F` identical.

  The arm is `bevel_edge_doubled_back_antiparallel_meet_collinear_ears`, and it
  is currently **`#[ignore]`d** — `loopmesh` is on the rescuing side of exactly
  this rule, so its cross-backend pass fails today. Two consequences worth
  carrying: the four coordinates above are *not* checked by a routine
  `cargo test` run (they are asserted in the arm's oracle-side first pass, which
  passes, but only under `--ignored`); and the day-to-day guard on this branch is
  the real-area pin quoted under the raw-vs-unit note above, which runs
  unconditionally.

<a id="doubled-back-slide"></a>

- **Directions nearly anti-parallel — `θ_dir ≈ 180°` — the doubled-back corner.**
  The two edges leave `v` in almost the same direction and lie back on one
  another, so the chamfer runs into a near-zero-area sliver and there is no wedge
  to bisect. Place the meet by a plain slide out from `v` — no perpendicular
  offset is taken and no offset line is built:

  ```rust
  // `second` is the SECOND flanking edge of the ordered pair — the one whose
  // direction was taken OUT of `v` to form θ_dir. Not the first, not the
  // beveled one, not the shorter one: the second.
  let d = max(first_off, second_off);
  let meet = slide_along_edge(v, second.other_end(), d);   // §4.1's primitive
  ```

  **Which of the two edges the slide runs along is load-bearing, and it is the
  second.** Both the *direction* of the slide and the length §4.1's clamp
  measures against are taken from the **second** flanking edge — the disk
  successor of the pair, the one whose direction was taken *out of* `v`. When the
  two edges are only near-collinear rather than exactly collinear the two choices
  give visibly different directions; when they are exactly collinear but of
  different **lengths**, they still give different answers as soon as the slide is
  long enough for §4.1's clamp to fire, because the clamp lands the vertex
  `5e-5` short of *that edge's* far endpoint. Sliding along the first edge is
  therefore not a harmless relabelling — see the winding-reversal witness below.

  Because the slide goes through [§4.1's shared primitive](04-ring-vert-placement.md#slide-primitive), this
  branch inherits the whole of §4.1: the strict `d > |far − v|` trigger, the
  absolute `5e-5` landing, the reflection regime on a sub-`5e-5` edge, and the
  land-on-`v` regime at the direction floor. It does **not** take §7.5.2's span
  clamp, and it does not take the zero-offset overshoot guard below — the meet
  never reaches them.

  **This is *only* the double-back config** — both edges leaving `v` on the
  *same* side (`θ_dir ≈ 180°`), enclosing a near-zero-area sliver. It is **not**
  the case of two collinear beveled edges running straight *through* `v`
  (opposite rays, `θ_dir ≈ 0`), even though one might loosely call those
  "anti-parallel edges": that config takes bullet 1's perpendicular push, per the
  trap note above. The slide is correct here precisely *because* a doubled-back
  pair has no leg sticking out perpendicular to slide off of — the whole sector
  is the degenerate sliver, so the only defined direction left is along the
  shared line. When there *is* a perpendicular leg (the straight-through case),
  the slide is the wrong answer.

  **Oracle pin (the second edge, by winding reversal).** The rule is not
  derivable from a single mesh, because on any one mesh "the second edge" and
  some other description of the same edge coincide. It is pinned by holding the
  *geometry* fixed and reversing the mesh's **winding**, which reverses the disk
  walk and so exchanges first and second within every sector while moving no
  vertex. The fixture is
  [`Fixture::sliver_sector_fan(reversed_winding)`](../../../bmesh-compat-tests/src/fixtures.rs):
  a flat closed fan about `v = (0,0,0)` whose spokes run to `A = (−2, 0, 0)`
  (length `2`), `B = (−3, 0.05, 0)` (length `3.00042`, only `≈ 0.955°` from `A`),
  `C = (1, 0, 0)` and the unbeveled leg `D = (0, −1, 0)`. Bevel `{v,A}`, `{v,B}`
  and `{v,C}`; the sector flanked by `A` and `B` is the doubled-back one
  (`θ_dir ≈ 179.045°`), and it is the *only* doubled-back sector in the fan, so
  its boundvert is unambiguous:

  ```text
    winding   ordered pair         slides along        offset 0.5              offset 2.5
    -----------------------------------------------------------------------------------------------
    as built  (first B, second A)  A, length 2         (−0.5,     0,       0)  (−1.99995, 0,       0)
    reversed  (first A, second B)  B, length 3.00042   (−0.49993, 0.00833, 0)  (−2.49965, 0.04166, 0)
  ```

  Read three rules off that table. **(a)** The slide follows the *second* edge:
  reversing the winding moves the boundvert from `A`'s line to `B`'s line even
  though not one coordinate of the fixture changed. **(b)** §4.1's clamp is
  measured against the second edge's length: at `offset = 2.5` the as-built
  winding overshoots `A`'s length `2` and lands at `2 − 5e-5` (`−1.99995`), while
  the reversed winding is still comfortably inside `B`'s `3.00042` and slides the
  full `2.5` unclamped. **(c)** `d` is the *larger* of the two sides' offsets —
  here they are equal, so the table does not discriminate that half; it is stated
  from the rule.

  Every rival description of the slide edge is excluded by one of the two rows:
  "the first edge" and "the beveled edge" and "the shorter edge" and "the longer
  edge" each answer the *same* edge in both windings, and the measurement does
  not. The arm is
  `bevel_edge_doubled_back_slide_follows_the_second_flanking_edge_oracle`, and it
  runs unconditionally.

## The zero-offset overshoot guard

When one of the two sides carries a **zero offset**, the offset line for that
side passes through `v` itself. At a terminal the zero side is the unbeveled leg.
At a junction both sides are beveled edges, and a side is zero when its edge's
bevel weight is zero: the edge stays beveled with both offsets `0`
([§8.7.7.5](08-07-bevel-weights.md#8775-zero-weights)). The crossing with the
other line can land *off the end* of the zero-offset edge, past one of its
endpoints. Guard this: when a zero-offset
side's meet projects off that edge's span, **snap the meet bodily to the nearer
endpoint** of that edge. This keeps a zero-width side anchored to its own edge
rather than shooting out along an extension of it.

**The trigger is a banded projection, not containment.** This guard and §7.5.2's
span clamp are the *same* test — [§7.5.2's `#span-clamp-band`](07-05-terminal-endpoint.md#span-clamp-band)
states it in full, and that statement is normative here too. In particular:

- The quantity tested is the **along-edge projection** of the meet, expressed as
  a fraction of the zero-offset edge's own length. §7.5.2 writes that fraction
  `s_leg` and this subsection uses the same name — deliberately, since the two
  are the same quantity, and since a bare `s` is taken elsewhere in this document
  (the count of beveled edges at a vertex, §7.6.1 / §8.2; the flank-sine ratio,
  §8.8.4). The zero-offset side here need not be a leg — at a junction it is
  whichever flanking edge carries offset `0` — but the projection is computed
  the same way against that edge, so the name carries over unchanged.

  The test is *not* set containment: at a skew or non-planar sector the meet need
  not lie on the edge at all, and a containment test would be either vacuously
  true or vacuously false. Projection is well defined either way, and — because
  the segment joining two closest-approach points is perpendicular to both line
  directions — it reads the same whichever of the pair the meet is.
- The admissible interval is **`(−1e-4, 1 + 1e-4)`**, not `[0, 1]`. Both
  comparisons are **non-strict**, so a meet sitting exactly on a band edge *does*
  snap; and the slack is a fraction of that edge's own length, so a short edge
  gets a proportionally short band. A meet at `s_leg = 1.00005` is **kept**, and
  lands slightly past the edge's far vertex.
- The snap discards the lateral component: the result is the endpoint vertex's
  own position, not the endpoint pushed sideways onto the other side's offset
  line.

Stating this trigger as pure containment (`s_leg ∉ [0, 1]`) is a knife-edge
reading that §7.5.2's band exists to refute; the two subsections describe one
mechanism and must not disagree about its threshold.

**Both sides are tested, and the second reads what the first left.** §7.5.2's
snippet is normative for **one** zero-offset side — it takes a single edge and
returns on the first branch that fires. The junction can have *two*, and the rule
there is to run that snippet twice, in first-then-second order, threading the
result:

```text
   meet ← crossing of the two offset lines

   if first_off  == 0 :  meet ← span_snap(meet, first)    // §7.5.2's snippet
   if second_off == 0 :  meet ← span_snap(meet, second)   // same snippet, re-run

   meet
```

Three things that sequencing decides, none of which follow from the
single-side statement:

- **The second test projects the already-snapped point.** If the first test
  fired, the meet the second test measures is the *first* edge's endpoint, not
  the original crossing. So the second test can fire on a point the first placed,
  and move it again.
- **The order is first-then-second**, not "whichever is further out" and not
  "both against the original crossing". When both fire, the second wins — the
  final position is an endpoint of the **second** edge.
- **A side is eligible on its own offset alone.** `first_off == 0` arms the first
  test whatever `second_off` is. When neither offset is zero — the ordinary
  junction — the guard is inert and the crossing stands.

At a terminal exactly one of the two sides is the zero-offset leg, so only one
test is ever armed there. **The one-sided form is oracle-pinned** at terminals
(§7.5.2's sweep, and the `s_leg < 0` snap of §7.8.2) and at a junction:
§8.7.7.5's cuboid snaps a meet that runs past the far end of a zero-weight edge,
in the arm `bevel_edge_weight_zero_keeps_edge_and_snaps_junction_meet_cuboid`.
**The two-sided sequencing is stated from the rule and no fixture here pins it.**
Two zero-weight sides give two lines through `v`, which cross at `v`; that point
projects to `s_leg = 0` on both edges, inside both bands, so neither test fires.
Weights alone therefore never reach the sequencing. Treat the three bullets as
normative but unmeasured: on every fixture here the difference between "thread
the result" and "test both against the original crossing" is invisible.

**It sits downstream of the crossing, so the collinear ladder bypasses it.**
The guard runs only on a meet produced by an actual line-line crossing. The two
near-degenerate branches of ["Parallel and anti-parallel special
cases"](#collinear-ladder) and the coincident-lines recovery all return before
reaching it. The doubled-back slide has its own protection —
[§4.1's slide clamp](04-ring-vert-placement.md#slide-clamp), measured along the second edge — and lands
`5e-5` **short** of the far endpoint where this guard would land **exactly on**
it; the straight-through push has none, and needs none, because it moves square
to both edges rather than along either.

## Why this is bounded where a global fit is not

Every boundvert here comes from a **2-line solve over its own two flanking
edges** plus, at most, a projection onto one in-sector face. Adding more
incident faces to the junction does not add rows to any system — it only adds
*more sectors*, each solved independently by the same small local computation. A
naive alternative that placed each boundvert by least-squares against *every*
offset-plane constraint incident to `v` would be over-constrained at an
irregular non-planar junction (more than three non-coplanar constraints for a
3-D point) and **ill-conditioned**: at a sufficiently irregular junction such a
global fit can drive a boundvert far out of position (a large spurious
out-of-plane excursion), whereas the pairwise meet keeps every boundvert near
the surface. This blow-up is the conceptual motivation for the local
construction, not an observed result of any §9 fixture — the global-fit
formulation was never adopted, so there is nothing to measure it against; the
argument stands on the constraint-counting alone. The placement is local *by
construction*, and that locality is what makes irregular junctions behave.
