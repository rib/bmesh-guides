# 8.8 [L] `loop_slide` — sliding a boundvert onto a silhouette edge

`loop_slide` is a boolean that changes **where one boundvert lands** at certain
junctions. Like [W] (§8.7) it touches **no topology and no surgery**: the
boundvert count, the patch face, the strip quads, and the re-stitch are all
identical with `loop_slide` on or off. Its **direct** effect is to **move a boundvert's position**,
in a specific, narrow situation; at an *irregular* firing junction it also has an
**indirect** reach, because the per-boundvert ratio it records (§8.8.4) feeds the
§7.6.4 width pass and ripples reconciled offsets out to the far ends of the
flanking edges — terminal strip verts where those edges close (§8.8.5). It is therefore — like [W] — a
pure **placement perturbation that takes full effect at `segments = 1`**, on the
already-landed §7.6.2 junction meet-point; it does **not** depend on the
multi-segment vmesh fill ([V-ADJ] / [M]). This section pins exactly which sector
it fires in, what the alternative placement is, and the regime where it is
observable.

It is **distinct** from the per-side `offset_l` / `offset_r` offsets (which
`offset_type` sets, §7.9.1, and the width reconciliation of §7.6.4 adjusts).
`loop_slide` does not change a beveled edge's offsets; it changes a
*boundvert's* meet-point rule. The
two can interact (the slide records a per-boundvert ratio that the width pass
reads, §8.8.4) but they are separate switches.

## 8.8.1 The setup — what a junction sector looks like

Recall §7.6.1: at a junction vertex `v` with `s ≥ 2` beveled edges, walking the
disk gives one **sector** between each consecutive pair of beveled edges `g_k`
and `g_(k+1)`, and one boundvert `B_k` per sector. A sector may contain
**unbeveled edges** of `v` sitting between its two bounding beveled edges; those
unbeveled legs get no boundvert of their own (§7.6.1) — the sector's single
boundvert is where they all terminate.

The default placement of `B_k` (§7.6.2) is the **meet-point** of `g_k`'s and
`g_(k+1)`'s offset lines: the two flanking strips bent flush around the corner.
The unbeveled legs in the sector are absorbed but do **not** influence where
`B_k` sits — they slide *to* the meet-point, wherever the two beveled offset
lines decide it should be.

`loop_slide` changes this for one kind of sector: it makes the boundvert prefer
to land **on an unbeveled leg's line** rather than at the two-strip meet-point,
so the bevel stays attached to that existing edge's direction.

## 8.8.2 The firing condition — which boundverts land on a leg

This is the section to widen if a `loop_slide` implementation **under-fires** —
i.e. it slides fewer boundverts than BMesh and leaves the rest at the §7.6.2
meet-point. There are **two** distinct situations in which a boundvert lands *on*
an adjacent unbeveled leg, and a correct implementation must fire **both**:

- **(A) Junction sectors** — a sector flanked by **two** beveled edges, with a
  qualifying unbeveled leg between them. This is the `loop_slide`-**gated** case
  and the one §8.8.1 set up. It fires **once per qualifying sector**, so a
  junction with several qualifying sectors slides **several** boundverts, not one
  (§8.8.2.1).
- **(B) Terminal-edge strip verts** — a vertex where only **one** beveled edge
  arrives (valence ≥ 3). Each of the two strip verts flanking that beveled edge
  lands on its single immediately-adjacent leg **unconditionally** — independent of
  the `loop_slide` flag (§8.8.2.2).

The under-fire bug has two failure modes that map onto these two cases: rejecting a
qualifying *junction* sector that should slide (A), and never sliding the
*terminal* strip verts at all because they are routed through the case-(A) gate and
fall through to the meet-point (B). Both are addressed below.

**Leg classification (used by case A).** Classify each unbeveled leg in a sector as
**in-plane** or **silhouette**:

- **In-plane.** The leg has **both** flanking faces and they are (near-)coplanar —
  the surface does **not** bend across the leg. Numerically: the dot of the two
  face normals is within a **tight** tolerance of `+1` or `−1` (essentially exact
  coplanarity — on the order of `1e-4` on the dot, *not* a loose
  several-degree band; a leg whose faces visibly bend is silhouette, not
  in-plane). An in-plane leg is geometrically inert; the surface runs flat through
  it.
- **Silhouette (not-in-plane).** The leg's two flanking faces are **not** coplanar
  (the surface bends across the leg), **or** the leg is missing a flanking face —
  i.e. it is a **radial-1 boundary** leg. Either way it is part of the model's
  silhouette — the kind of edge `loop_slide` wants to follow. Note the boundary-leg
  case: an unbeveled leg with exactly **one** incident face counts as silhouette, not
  in-plane.

  A **wire** (radial-0) spoke is **not** a leg at all in edge mode and therefore is
  not a silhouette candidate — it never reaches this classification, because §7.2.1
  filtered it out of the disk before any leg was named. `loop_slide` must never slide
  a boundvert onto a wire: the sliding is defined by the leg's faces, and a wire has
  none. Read "missing a flanking face" here as **exactly one** face, never zero.

### 8.8.2.1 Case A — junction-sector firing (`loop_slide`-gated)

For a sector `k` flanked by beveled edges `g_k` and `g_(k+1)`, `loop_slide` fires
**only when both** of these hold:

1. **Exactly one** leg of the relevant kind sits in the sector. Specifically: if
   the sector has **any** silhouette legs, there must be **exactly one** silhouette
   leg (and the slide follows it, ignoring any in-plane legs alongside it); if the
   sector has **no** silhouette legs at all but some in-plane legs, there must be
   **exactly one** in-plane leg (and the slide follows it). A sector with two or
   more silhouette legs, or with zero silhouette and two-or-more in-plane legs,
   does **not** slide — there is no single edge to attach to, so it falls back to
   the §7.6.2 meet-point. (A sector with no unbeveled legs at all is the clean
   two-beveled-edges case of §7.6.2 and never slides.)
2. **The slide "looks good"** — placing the boundvert on the chosen leg must not
   produce a reflex (folded-back) corner on *either* flanking side. Formally, the
   slide is accepted only if **both** sub-meets succeed: the meet of `g_k` against
   the leg, *and* the meet of the leg against `g_(k+1)`. Each sub-meet measures the
   opening angle between the two **un-projected unit edge directions from `v`** (in
   `[0, π]`) and rejects it when it is **degenerate at *either* end** — within a
   small band (~`0.1` rad) of `0` *or* of `π` — or **reflex**. If either side
   fails, the slide is rejected and the sector keeps the §7.6.2 meet-point.

   **The forward/reflex test is taken in the genuine junction *vertex-normal*
   frame, never a face-plane frame.** Reflex means the swept angle from the first
   edge to the second, viewed from the **junction vertex normal** (the average of
   the faces incident to `v`, vertex-normal fallback if degenerate — the same
   normal §8.8.3 uses; note this is a *junction-wide* frame and is deliberately
   **not** §7.5.1's per-sector offset-sign reference, which takes the sector
   face's own normal and averages nothing — only §7.5.1's no-face
   vertex-normal fallback is shared), exceeds `π`: i.e. `cross(dir_first, dir_second) · n_v
   < 0`. **Do not** substitute a single sector face's plane normal (or a normal
   obtained by first flattening the two edges into a working plane) for `n_v`. On
   an *irregular, non-planar* junction a sector's flanking faces tilt away from the
   true corner normal, so a face-plane reflex test flips sign on exactly the
   off-plane sectors and **wrongly rejects** them — this is the textbook
   "rejects-too-much" under-fire: a junction with two qualifying single-silhouette
   sectors slides only the one whose face happens to align with the frame, leaving
   the other at the meet-point. Both sectors must slide. Use `n_v`, the genuine 3D
   vertex normal, for the sign; use it for the sign **only** (the placement
   distance is the un-projected `offset / sin α` of §8.8.3, not anything read off a
   tilted frame). The face and vertex normals behind `n_v` are stored values,
   not recomputed on entry ([`../../BMESH.md`](../../BMESH.md) §11.3).

If both conditions hold, the chosen unbeveled leg — call it `e_mid` — becomes the
**slide target** and `B_k` is placed by the rule of §8.8.3 below. Otherwise `B_k`
is placed exactly as §7.6.2 specifies.

### 8.8.2.2 Case B — terminal-edge strip verts (unconditional, *not* `loop_slide`-gated)

At a **terminal** vertex — exactly **one** beveled edge `E` arrives, valence
`n ≥ 3` — there is no second beveled edge and therefore **no two-strip meet-point**
for `loop_slide` to toggle away from. The two strip verts flanking `E` are anchored
to the two legs immediately adjacent to `E` (the leg before `E` and the leg after
`E` in disk order) by the §7.5.1 leg meet, and that **placement recipe is identical
whether `loop_slide` is on or off** — the same §7.5.1 construction runs in both
states (the resulting *position* may still shift indirectly; see the caveat below).
Each strip vert is the offset-line meet
of `E` (carrying the bevel offset) against its adjacent leg taken at **offset 0**.
Because the leg has zero offset its offset line passes through `v` and *is* the
leg's own line, so the leg-relative landing depends on whether the terminal is
planar and on **which of the two lines is the `first` one** (§7.5.1, "Skew
resolution"):

- **Planar terminal** — leg line and `E`'s offset line are coplanar and cross, so
  the meet lands **exactly on the leg's line** for both strip verts (the symmetric
  cube terminal of §7.4). The first/second distinction is invisible here.
- **Non-planar terminal** — the two lines are **skew** (§7.5.1), and the meet is
  the closest-approach point **on the first line**, then held in range by the
  along-leg span clamp (§7.5.2). Because `first` is the disk *predecessor*, the two
  strip verts land on different lines: the one before `E` rides **its leg's line**,
  the one after `E` rides **`E`'s offset line** (exactly `offset` off `E`). It is
  **not** the midpoint of the closest pair — that was a retracted rule, refuted on
  `Fixture::shallow_terminal_quad_pair_both_legs`; see §7.5.1.

The load-bearing property is **not** an "always on the leg line" guarantee — one of
the two verts at a correct non-planar terminal is off the leg line — but that the placement
*recipe* is `loop_slide`-**independent**: the same §7.5.1 construction runs with the
flag on or off, with no silhouette/in-plane selection and no "exactly one leg"
count. Each strip vert pairs with its **single immediately-adjacent** leg,
irrespective of how many other legs the terminal has or whether those legs bend the
surface.

Throughout this subsection, "`loop_slide`-independent" names the **recipe**, not
necessarily the resulting *position*. The §7.5.1 leg meet consumes the beveled
edge's **reconciled offset** (§7.6.4), so there is exactly **one** indirect channel
by which `loop_slide` can still move a terminal strip vert: when the slide fires at
an **irregular** junction at `E`'s *other* end, the flank-sine ratio ≠ 1 perturbs
`E`'s reconciled offset (§8.8.4) and the change ripples down `E` to the terminal,
shifting the strip vert by a small amount. The *recipe* never changes with the
flag; the *offset it is fed* can. At a symmetric firing junction (ratio `1`, width
pass a no-op) even that channel is silent and the positions are genuinely identical
on vs off (§8.8.5).

This is the load-bearing distinction for fixing an under-fire:

- **Case A is optional and gated** (`loop_slide` on, single qualifying leg, good
  guard) because there *is* an alternative placement — the §7.6.2 two-beveled-edge
  meet-point — that `loop_slide` chooses between.
- **Case B is unconditional** because at a single-beveled-edge terminal the §7.5.1
  leg meet is the *only* sensible placement; there is no two-beveled meet to choose
  it against. An implementation that routes terminal strip verts through the
  case-(A) gate — "is `loop_slide` on **and** is this sector flanked by two beveled
  edges **and** does it hold exactly one silhouette leg?" — answers *no* (a
  terminal has one beveled edge, not two) and wrongly drops the strip verts back
  onto the §7.3 perpendicular-in-face slide that §7.5.1 replaced. (A one-beveled-edge
  terminal has no §7.6.2 two-beveled meet-point to fall to, so the wrong fallback is
  not a junction meet-point but the §7.3 default the leg meet was introduced to
  correct.) The terminal strip verts must instead **always** be placed by the
  §7.5.1 leg meet, in both `loop_slide` states.

So the firing predicate an implementation needs is the **union**: fire case A on
every qualifying junction sector (per §8.8.2.1, in the vertex-normal frame), and
fire case B on every valence-≥3 terminal's two beveled-edge-flanking strip verts
(per §7.5.1), unconditionally. The valence-2 terminal is the lone exception that
does *not* meet a leg — it pushes each strip vert square to `E` into its own face
and slides a third boundvert along the other spoke (§7.5.5) — and is likewise
`loop_slide`-independent.

The far legs of a valence-≥4 terminal (legs **not** immediately adjacent to `E`)
also land on their own legs, by a fixed slide of the bevel amount along each (the
§7.5 "on-edge vert" slide); they too are `loop_slide`-independent. Only the apex of
a true multi-beveled-edge junction (case A) is ever toggled by the flag.

## 8.8.3 The slide placement — meet on the leg's line, then average

When `loop_slide` fires for sector `k` with slide leg `e_mid` between beveled
edges `g_k` and `g_(k+1)`, the boundvert is placed **on the line of `e_mid`**
(the line through `v` along `e_mid`'s direction) instead of at the two-strip
meet-point. The construction treats `e_mid` as a **zero-offset beveled edge** and
solves two ordinary corner meets against it:

1. **Meet `g_k` against `e_mid`.** Take the offset of `g_k`'s side (the
   perpendicular `offset` of the `g_k` strip) and `e_mid` at zero offset, meeting
   at `v`. With the opening angle `α₁` between `g_k` and `e_mid` (measured from the
   normal side), the meet sits a distance `offset / sin(α₁)` **along `e_mid`'s
   direction** from `v`. Call this point `m₁` — it lies on `e_mid`'s line.
2. **Meet `e_mid` against `g_(k+1)`.** Symmetrically, with opening angle `α₂`
   between `e_mid` and `g_(k+1)`, the meet sits `offset / sin(α₂)` along `e_mid`'s
   direction from `v`. Call it `m₂` — also on `e_mid`'s line.
3. **Average.** The boundvert is the **midpoint** of `m₁` and `m₂`:

```text
   B_k = (m₁ + m₂) / 2
```

Both `m₁` and `m₂` lie on `e_mid`'s line, so their midpoint does too — `B_k` ends
up **on the silhouette edge's direction**, which is the whole point: the new vert
slides along the existing edge rather than floating off it at the symmetric meet.
The two sub-meets differ only because the two flanking beveled edges may make
different angles with `e_mid` (an **irregular** junction); their average is the
single compromise point on the leg.

**The on-the-line property is by construction, not by luck — build each sub-meet
as a point parametrised along the leg, never as a 3D line intersection.** This is
the load-bearing detail of the whole slide, and the one most easily lost. Each
sub-meet is

```text
   m₁ = v + (offset / sin α₁) · d_leg
   m₂ = v + (offset / sin α₂) · d_leg
```

where `d_leg` is the **un-projected unit direction of `e_mid` from `v`** —
literally `normalize(P(far_endpoint_of_e_mid) − P(v))`, the leg's own 3D
direction, with **no projection into any face plane or junction-normal plane
anywhere in the formula**. Because both `m₁` and `m₂` are `v` plus a scalar times
*this same un-projected `d_leg`*, they lie on `e_mid`'s 3D line **exactly**, to
floating-point round-off — and so does their midpoint `B_k`. There is no separate
"project the result back onto the leg" step because there is nothing to project:
the point is generated on the line in the first place.

Two ways an implementation drifts the slid boundvert **off** the leg's line (the
divergence to guard against — any non-zero perpendicular distance from `e_mid`'s
line is a bug, not a tolerance artefact):

- **Computing the sub-meet as a 3D line–line intersection** (intersect `g_k`'s
  perpendicular offset line with `e_mid`'s line, take the crossing point). In 3D
  those two lines are generally **skew** at an irregular junction, so there is no
  true crossing; a "nearest point between the lines" or a planar-intersection
  fallback then lands `m₁` slightly *off* `e_mid`. Use the parametric `v + t·d_leg`
  form above instead — it cannot leave the line.
- **Reading `sin α` or `d_leg` off a tilted working frame.** The angle `α₁`/`α₂`
  is the genuine 3D angle between the two **un-projected** incident-edge unit
  directions (`d_leg` and the beveled edge's own direction from `v`), and `d_leg`
  in the slide formula must be that same un-projected vector. If the construction
  first flattens both edges into the junction's average-normal plane (a habit
  carried over from the perpendicular-in-face slide of §7.3 / §7.5.1) and then
  slides along the **projected** leg direction, the result is offset out of
  `e_mid`'s plane by the tilt between the leg and that working plane — a small but
  real off-line displacement that grows with how non-planar the junction is. The
  leg slide shares **none** of §7.3's face-plane machinery: §7.3 deliberately
  slides *within* a face plane, whereas the leg slide deliberately slides *along
  the edge itself*, so a projection that is correct for §7.3 is exactly the wrong
  move here. The normal side is consulted **only** to classify the angle as
  forward vs. reflex in the §8.8.2 "good" guard; it never enters the position of
  `m₁`, `m₂`, or `B_k`.

Irregular junction: `g_k` makes a *shallow* angle `α₁` above `e_mid` while
`g_(k+1)` makes a *steep* angle `α₂` below it (`α₁ ≠ α₂`). The two legs are
visibly unequal — `g_k` lies nearly flat against `e_mid`, `g_(k+1)` drops away
steeply — so the bisector of the sector tilts *downward* off `e_mid`. That tilt
pushes the §7.6.2 meet `M` off the leg, while the slid `B_k` stays on it:

```
   sector between g_k and g_(k+1), silhouette leg e_mid between them.
   g_k is shallow (small α₁, nearly flat); g_(k+1) is steep (large α₂):

         g_k  (shallow, small α₁)
           \___                         loop_slide ON: B_k slides onto e_mid:
   v *--------\------·-------- e_mid       m₁ = offset/sin(α₁) along e_mid
        \             B_k(slid), on e_mid m₂ = offset/sin(α₂) along e_mid
         \                                B_k = (m₁+m₂)/2, ON the e_mid line
          \   · M  ← §7.6.2 meet,
           \         off e_mid's line   loop_slide OFF: B_k at the two-strip
            \                            meet-point M, which the unequal legs
             \  g_(k+1) (steep, α₂)      tilt below e_mid (off its line)

   (the bisector tilts down because α₁ ≠ α₂, so M floats off e_mid while B_k
    stays on it — M ≠ B_k exactly when the junction is irregular)
```

Two edge cases of the construction:

- **One sub-meet fails the angle test** (one side reflex/degenerate but the slide
  was still accepted because the *other* side and the §8.8.2 "good" check
  passed): use the surviving sub-meet's point directly as `B_k` rather than
  averaging a missing one.
- **Both sub-meets degenerate** (all three lines collinear): fall back to a plain
  fixed slide along `e_mid` by `g_k`'s offset. (This is a rare safety net; the
  §8.8.2 "good" guard normally rejects the slide before this is reached.)

For the **`PERCENT`** and **`ABSOLUTE`** `offset_type` modes (§4.3) the slide
along `e_mid` is even simpler — it ignores the angle solve entirely and slides a
fixed distance along `e_mid` (a fraction of `e_mid`'s length for `PERCENT`, the
raw `offset` for `ABSOLUTE`), since those modes already define the slide as a
length along an edge. With bevel weights on, the `PERCENT` fraction is scaled by
the mean of the two flanking beveled edges' weights and the `ABSOLUTE` slide
ignores them (§8.7.7.4). Under these two modes the width reconciliation of §7.6.4
does not run, so the slid boundvert keeps this first placement and the
two-pass account of §8.8.3.1 does not apply (§7.9.3).

### 8.8.3.1 The slide runs *twice*, and the final apex sits on the reconciled offset

The `offset` in the `m₁`/`m₂` formulas above is **not** the user offset on the
final apex — it is whatever offset each flanking edge carries **at the moment the
slide is evaluated**, and the slide is evaluated in **both** placement passes of
§7.6.4.5:

- **Construct pass.** Each flanking edge carries the *spec* offset `O`, so
  `m₁ = v + (O / sin α₁) · d_leg` and `m₂ = v + (O / sin α₂) · d_leg`. Because the
  junction is irregular, `α₁ ≠ α₂`, so the two sub-meets sit at **different
  distances** along the leg and the apex lands at their average,
  `(O/sin α₁ + O/sin α₂)/2`.
- **Rebuild pass.** The flanking edges now carry their **reconciled** offsets
  (§7.6.4.3): the `g_k` side carries `o₁` and the `g_(k+1)` side carries
  `o₂ = r · o₁`, where `r = sin α₂ / sin α₁` is the very flank-sine ratio this
  slide recorded (§8.8.4). Substitute:

  ```text
     m₁ = v + (o₁ / sin α₁) · d_leg
     m₂ = v + (o₂ / sin α₂) · d_leg = v + (r·o₁ / sin α₂) · d_leg
        = v + (o₁ / sin α₁) · d_leg          (since r = sin α₂ / sin α₁)
  ```

  The reconciliation makes the two sub-meets **coincide**: `m₁ = m₂`, so the
  average is exact and the apex lands at

  ```text
     B_k = v + (o₁ / sin α₁) · d_leg
  ```

This is the load-bearing point for matching the oracle's apex: the slid apex must
be **re-placed in the rebuild pass off the reconciled offset `o₁`**, not left at
its construct-pass average `(O/sin α₁ + O/sin α₂)/2`. The two differ because the
construct pass averages two *unequal* spec sub-meets, while the rebuild pass
evaluates a single *reconciled* point. For a typical irregular junction the gap is
a few parts in ten thousand of the slide distance — small, but well above an
isomorphism comparison's position bucket, so it shows up as a persistent residual
if the apex is placed only once.

It is **entirely an along-leg (slide-distance) difference, not a lateral one.**
Both the construct-pass average and the rebuild-pass reconciled point are built as
`v + scalar · d_leg` (§8.8.3's on-the-line construction holds in *both* passes), so
both lie on `e_mid`'s line; the only thing that changes between them is the scalar
distance along the leg. There is **no lateral degree of freedom** at an irregular
junction — the guide's on-the-line placement (`B_k = (m₁+m₂)/2`, both terms along
`d_leg`) is correct, and an apparent off-leg drift of order `1e-4` is *not* a
missing lateral rule. Concretely, decomposing such a residual against `e_mid`'s
line splits it into:

- an **along-leg** component (the dominant part) — the construct-vs-rebuild
  distance gap above, which closes once the apex is re-placed off the reconciled
  offset; and
- a **perpendicular** component of order `1e-5` (a few position buckets) — pure
  single-precision round-off of an answer that is exactly on the line, the same
  numerical artefact class as the asymmetric-fan f32 case in
  [`SOLIDIFY.md`](../SOLIDIFY.md) §7.4. This component has no geometric meaning and
  no rule to reproduce; it is round-off, not placement.

So the apex residual **co-resolves with §7.6.4**: pin the reconciled offset
(§7.6.4.2's `0.2` weight, §7.6.4.3's closed form) *and* re-place the apex from it
in the rebuild pass (§7.6.4.5), and the along-leg gap collapses to the `1e-5`
round-off floor. No separate lateral construction is needed or correct.

## 8.8.4 The recorded flank-sine ratio (interaction with the width pass)

The slide also records a scalar on the boundvert, the **flank-sine ratio** — the
ratio between the two distances the two flanking meets travelled along `e_mid`.
Because each flanking meet sits `offset / sin(α)` along `e_mid` (§8.8.3), and the
shared `offset` cancels, that ratio is

```text
   flank_sine_ratio = sin(α₂) / sin(α₁)
```

a pure measure of how lopsided the two flanking angles are. The `α₁` and `α₂`
here are the **same un-projected 3D angles** that place `m₁` and `m₂` in §8.8.3 —
the genuine angles between each beveled edge's own direction from `v` and the
leg's un-projected direction `d_leg`. So a slide that mis-reads those angles off a
tilted working frame corrupts **both** the slid boundvert's position (§8.8.3) and
this ratio, and the corrupted ratio then perturbs the adjacent boundverts when the
§7.6.4 width pass redistributes the flanking offsets: the off-leg slide point and
the small drift of its neighbours are **one** root cause, not two, and fixing the
§8.8.3 construction fixes both.

There is one boundary that needs an **explicit guard**. The formula
`sin(α₂) / sin(α₁)` is only well-behaved while both flanking angles stay away from
zero. If the `g_k` flanking edge becomes **collinear with `e_mid`** (its opening
angle `α₁` collapses to zero), then `sin(α₁) → 0` and the ratio **diverges** —
the expression as written blows up toward `+∞` (and to NaN at exactly zero),
not toward any finite value. So this is *not* a natural limit of the formula;
left unguarded it produces a blow-up and a wildly mis-placed boundvert.

The implementation must therefore **test the denominator (and numerator)
explicitly**: when `sin(α₁)` or `sin(α₂)` falls below a small tolerance, do **not**
evaluate the ratio — **set `flank_sine_ratio = 1` directly** as a deliberate
override of the divergent expression. The design reason this override is the
right value (rather than, say, a clamp to some large finite number) is that a
flanking edge collinear with `e_mid` imposes **no finite travel constraint** on
that side: with one side unconstrained there is nothing to be lopsided *against*,
so treating the two sides as making **equal demands** on the leg is the sensible
behaviour, and a balanced ratio of `1` introduces no bias. But it is an explicit
guard against a divergent denominator, not a value the formula would yield on its
own. Concretely: compute `sin(α₂) / sin(α₁)` only in the regular regime where both
sines exceed the tolerance, and short-circuit the near-zero cases to `1`.

The flank-sine ratio is consumed by the **width-reconciliation least-squares** of
§7.6.4: a slid boundvert constrains its two flanking edges' offsets to be in this
ratio rather than equal, so the width pass keeps the strips consistent with the
boundvert actually sitting on `e_mid`. At a *symmetric* junction `α₁ = α₂` so the
ratio is `1` and the constraint reduces to "equal offsets" — the same thing the
non-slid junction would have used. The ratio only bites at an irregular junction,
which is exactly the regime where the slide itself bites (§8.8.5). An implementor
landing `loop_slide` at `segments = 1` must thread the flank-sine ratio into the
width pass; otherwise the two flanking strips will not meet the slid boundvert
flush.

Crucially, this redistribution is **not local to the apex boundvert**. Because the
width pass solves the per-edge offsets over the whole chain/cycle of beveled edges
(§7.6.4), the offsets it shifts in the flank-sine ratio propagate **along each
flanking edge to that edge's far end**. When a flanking edge's far end is a
terminal close (§7.5.1), the terminal strip verts there are placed from the *same*
reconciled offset, so they **move too** — by the ripple the redistribution carries,
not by any change to their placement recipe. At a firing irregular junction the
slide's footprint therefore reaches past the apex sector to the terminal strip
verts at the far ends of its two flanking edges (this is the basis for §8.8.5's
treatment of termini). At a symmetric junction the ratio is `1`, the pass is a
genuine no-op, and nothing ripples — the far ends keep their spec-offset placement.

## 8.8.5 The observability regime — irregular junctions only

`loop_slide` is **invisible** at a symmetric junction and only changes the result
at an **irregular** one. This follows directly from §8.8.3: the slide point is the
average of `offset/sin(α₁)` and `offset/sin(α₂)` along `e_mid`, while the default
meet (§7.6.2) sits on the angle bisector of `g_k` and `g_(k+1)`.

- **Symmetric junction** — the two flanking beveled edges make **equal** angles
  with the silhouette leg (`α₁ = α₂`), and the leg lies on the bisector. Then the
  slid point and the bisector meet-point **coincide** (both land on `e_mid`, at
  the same distance), so `loop_slide` on and off produce the identical mesh. A
  regular fan, an axis-aligned cube corner with equal offsets, or any junction
  whose silhouette leg already bisects its two beveled neighbours shows **no**
  difference.
- **Irregular junction** — the two flanking beveled edges make **unequal** angles
  with the leg (`α₁ ≠ α₂`), so the silhouette leg is **off** the bisector. Now the
  bisector meet-point floats off `e_mid`'s line, while the slid point stays on it:
  the two placements **differ**, and `loop_slide` visibly pulls the boundvert back
  onto the existing edge. The asymmetry can come from unequal incident-face angles,
  an off-centre silhouette leg, or a non-symmetric valence-≥3 corner.

So to **observe** `loop_slide` as a behaviour (not a no-op) the test fixture must
present an **irregular junction with a single silhouette leg in one sector** — a
corner where one unbeveled edge bends the surface and the two beveled edges
flanking that sector arrive at unequal angles. Beveling those two flanking edges
(leaving the silhouette leg unbeveled between them) then lands one boundvert at
two different positions depending on the flag, which the §9 position-sensitive
canonical form distinguishes while the topology stays identical (same V/E/F, same
incidence — only one vertex moves). A symmetric corner, or a sector with zero or
multiple silhouette legs, would leave `loop_slide` a no-op and make the pin
vacuous; the contrast assertion (`loop_slide` on ≠ off on the irregular fixture)
guards against that vacuity.

The **terminal** strip verts (case B, §8.8.2.2) take the same §7.5.1 leg-meet
*placement recipe* in *both* `loop_slide` states — that recipe is flag-independent,
exactly as §8.8.2.2 says. But their resulting *positions* are **not**
unconditionally identical on vs off. The leg meet consumes the beveled edge's
**reconciled offset** (§7.6.4), and at a firing **irregular** junction the
flank-sine ratio ≠ 1 redistributes that offset (§8.8.4). The redistribution
ripples along the beveled edge to its **far end** — the terminal strip vert — which
therefore shifts between `loop_slide` on and off, by a small ripple rather than a
recipe change. So the cases split:

- At a **symmetric / regular** firing junction the flank-sine ratio is `1`, the
  §7.6.4 width pass is a genuine no-op, the beveled edges keep their spec offsets,
  and the terminal strip verts **are** position-identical on vs off. (This is the
  only case an earlier "termini are static" reading covered; it remains correct,
  but it is the special case, not the general rule.)
- At an **irregular** firing junction the ratio ≠ 1 pulls the two flanking edges'
  offsets apart, and the terminal strip verts at those edges' far ends **move**
  between on and off. On `Fixture::irregular_apex_junction` the oracle shifts all
  four terminal strip verts (the two strips at each of the two terminal endpoints)
  by ~3.5e-3; they are emphatically **not** static. A candidate that leaves them
  put has *missed the ripple*, not preserved a correct invariant.

The observable on ≠ off difference therefore has **two** contributions, both
flowing from the slide: the **direct** placement change at the apex boundverts
(case A, §8.8.3) and the **indirect** offset-ripple at the terminal strip verts
(case-B recipe, §7.6.4 offsets driven by the §8.8.4 ratio). When reading a
cross-backend dump, the failure modes have **distinct** signatures:

- **Case-A under-fire (§8.8.2.1)** shows up at a **junction apex sector**: its
  boundvert position **differs from BMesh's on-state** because the candidate left it
  at the §7.6.2 meet-point — i.e. matching the off-state — on a sector that should
  have slid. With `loop_slide` on BMesh slides *every* qualifying junction sector,
  so a candidate that slides only one of two qualifying single-silhouette sectors,
  leaving the other at the meet-point, is the textbook under-fire.
- **Case-B missing-ripple (§8.8.2.2 / §7.6.4)** shows up at a **terminal strip
  vert**: the candidate keeps it **position-identical on vs off** at an irregular
  firing junction where the oracle moves it by the ~3.5e-3 width-pass ripple. The
  signature is on **==** off at a terminal where BMesh shows on ≠ off — the
  candidate placed the terminal from the **spec** offset instead of the
  flank-sine-reconciled offset (§8.8.4), i.e. it never threaded the ratio into the
  §7.6.4 pass. The cure is the width-pass ripple, not a per-flag terminal recipe.
- **Case-B routing bug (§8.8.2.2)** is the *opposite* mistake: the candidate makes
  the terminal *placement recipe* depend on the flag — e.g. by routing the vert
  through the case-A gate, which reverts it to the §7.3 perpendicular slide in the
  off-state. This produces a **gross** on ≠ off displacement (a swapped
  construction), not the few-thousandths offset-ripple. Distinguish the two case-B
  modes by **magnitude and recipe**: a small on ≠ off shift that tracks the
  reconciled offset, same §7.5.1 recipe both sides, is *correct*; on == off where
  the oracle ripples is the missing-ripple bug; a gross relocation that swaps the
  construction is the routing bug.

**Leg-relative position *is* diagnostic — but asymmetrically.** An earlier reading
of this section called it uninformative, on the premise that a non-planar terminal
is off the leg line in both flag states. §7.5.1's corrected first-line rule
retracts that: the strip vert **before** `E` in disk order lands *exactly* on its
leg's line (the oracle pin asserts it to `< 1e-4`), in both states, because that
leg is the first line. So:

- **Before-`E` strip vert off its leg's line, by more than clamp-scale noise** —
  a genuine defect, in *either* flag state. It rules out the small width-pass
  ripple as an explanation, since the ripple moves the vert *along* the leg (it
  changes the offset fed to the meet, not the line the meet lands on). Suspect the
  skew resolution (midpoint instead of first-line) or a §7.5.2 clamp that snapped
  laterally instead of onto the leg endpoint.
- **After-`E` strip vert** — off its leg's line is *expected*, not a signal; it
  rides `E`'s offset line. What is diagnostic there is its distance from **`E`'s
  own line**, which must equal the reconciled offset exactly while unclamped, and
  must equal the leg endpoint's own distance once §7.5.2 fires.

What remains uninformative is comparing the two verts to *each other* for symmetry:
a correct non-planar terminal is asymmetric by construction (§7.5.1).

## 8.8.6 Dependency summary

`loop_slide` depends **only** on the landed [P] / single-segment junction
meet-point (§7.6.2) plus the width pass (§7.6.4) it feeds the flank-sine ratio
into. It does **not** depend on the multi-segment vmesh fill ([V-ADJ], §8.5.5),
nor on profile sampling ([S], §8.6): the slide moves a *boundvert* (a
patch-boundary point), and the boundvert ring is §8.2.1-established to be
segment-count-independent. The interaction with **miters** ([M], the DAG entry in
§8.1; distilled in §8.9) is real but layered: a
miter reshapes specific boundverts *after* placement, so where both apply the
slide runs first and the miter adjusts its output — but neither requires the
other to land, and `loop_slide` is fully realisable at `segments = 1` with no
miters. This makes [L] a sibling of [W] (§8.7.5): an offset/placement perturbation
that the earlier blanket "blocked on the vmesh machine" annotation **over-scoped**.
The only genuine prerequisite is the junction meet-point that is already landed.
