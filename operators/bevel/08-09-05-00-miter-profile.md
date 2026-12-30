# 8.9.5 The miter profile and how the fill spans it

Every arc-start and patch-start boundvert carries its own **miter profile**. What
makes it a *miter* profile is its **frame** — its three anchors are the two miter
boundverts and the retained meet-point, not a beveled edge's cross-section cell —
**not** its curve family, which is the ordinary [S] one of §8.6:

- An **arc start** carries the **same cross-section family as every beveled edge
  in the same run** — the `profile`-derived superellipse of §8.6.1, at the exponent
  §8.6.2 computes and snaps, sampled by the §8.6.4 even-chord rule. It is **not**
  pinned to a circle; see the [exponent-scope blockquote](#arc-exponent-scope)
  below, which corrects that earlier claim, and §8.9.5.1's
  [square-sentinel law](#arc-square-sentinel) for the case where the difference
  is largest. It is anchored by three points — its two ends `B_1` and `B_3` and
  the **stored midpoint** — but the stored midpoint is the profile cell's
  **corner** `(1, 1)` (§8.2.2.1), i.e. the outer corner of the circumscribing
  square (§8.9.3), and **whether the chain reaches that corner is a function of
  the exponent**: a round profile (`profile = 0.5`) is the quarter circle
  inscribed in the cell — from `B_1` to `B_3`, tangent to the two cell sides at
  its ends, bulging toward but never reaching the corner — while the square
  sentinel (`profile ≥ 0.95`, §8.6.2) runs the chain **along the two cell sides,
  through the corner itself**, and a straight exponent (`profile = 0.25`)
  collapses it to the plain chord `B_1 → B_3`. Its intermediate vertices are
  spaced by the ordinary [S] spacing table (§8.6.4); a **separate** miter spacing
  table exists only under `profile_type = CUSTOM`, and that one is the analytic
  superellipse of the `profile` scalar too — never the custom curve, and never a
  forced circle (§8.6.3.1's miter carve-out).
- A **patch start** spans `B_1 → B_2 → B_3` as a flat two-segment chord. All
  three are ordinary **ring boundverts** — `(i, 0, 0)` slots of §8.5.2 — so the
  patch adds one *more* ring slot than the arc (which contributes only its two
  ends). The two chord segments `B_1 → B_2` and `B_2 → B_3` carry **straight**
  profiles **at every `profile` value**, and for a stronger reason than "a
  different exponent": each chord segment's stored midpoint is its own chord
  midpoint, so its three anchors are **collinear**, the cell degenerates, no
  unit-square map exists (§8.2.2.1), and the samples are plain linear
  interpolation between the two endpoints whatever the exponent or the
  `profile_type` says. At `segments = 2` that is the single segment-midpoint of
  each chord — `½(B_1 + B_2)` and `½(B_2 + B_3)` — with **no** pull toward the
  retained corner. Contrast the arc, whose exponent *is* live: at the default
  round profile its one interior sample is pulled a fraction `√2 − 1` off the
  chord toward the stored corner (below), and at the square sentinel it lands
  *on* that corner.

**Sampling the arc (the unit-square map).** The interior arc vertices are placed
by mapping the profile curve's quadrant onto the `(B_1, midpoint, B_3)` frame —
the *same* map, and the *same* 2-D sample parameters, an ordinary cross-section
uses (§8.2.2.1, §8.6.4). Treat the profile as living in a unit square whose corner `(1,1)` is the stored
midpoint, whose adjacent corners `(1,0)` and `(0,1)` are the two ends `B_3` and
`B_1`, and whose opposite corner `(0,0)` is the *inner* corner `B_1 + B_3 −
midpoint`. A sample at unit coordinates `(u, v)` lands at

```text
P(u, v) = (midpoint − B_1)·u + (midpoint − B_3)·v + (B_1 + B_3 − midpoint)
```

so `(1,1)` recovers the stored midpoint and `(0,0)` the inner corner.

<a name="arc-exponent-scope"></a>

> **Scope correction — the arc is *not* exponent-pinned, and this blockquote
> replaces the "always circular" rule an earlier revision of this subsection
> stated.** The `(u, v)` parameters the map consumes come from the **[S] spacing
> table of §8.6.4, built once per operator run from the `profile`-derived exponent
> of §8.6.2** — the very table the beveled edges' own cross-sections read. There
> is no arc-specific sampler and no arc-specific *spacing table*. (There **is** an
> arc-specific exponent — the record's own copy, pinned to the circle — but
> nothing on this path reads it; see "What *is* pinned to the circle" below, and
> §8.2.2.1's [record exponent field](08-02-02-01-profile-cell.md#profile-exponent-field).) Concretely, on the same
> reflex fan (`Fixture::single_face_reflex_junction`, apex edges `{0,1}/{0,2}/{0,3}`,
> `offset = 0.2`, `spread = 0`, `miter_outer = ARC`), the emitted interior sample
> at `segments = 3` moves right across the family:
>
> | `profile` | exponent (§8.6.2) | emitted `(u, v)` of `s_1` | shape |
> |---|---|---|---|
> | `0.25` | `EXP_LINE` (`1`) | `(0.33333, 0.66667)` | the plain chord `B_1 → B_3` |
> | `0.5` | `EXP_CIRCLE` (`2`) | `(0.49429, 0.84931)` | round, resampled off the raw 60° point |
> | `0.7` | `3.88672` (curved) | `(0.58451, 0.93227)` | fuller, and neither of its neighbours |
> | `≥ 0.95` | `EXP_SQUARE` sentinel | `(0.71010, 1.00000)` | **on the cell's side** |
>
> Every row is a `bms_bevel` read-back, decoded in the `P(u, v)` frame above, and
> every row is asserted **positively** — as the point the guide's own machinery
> predicts, not merely as "not the circle" — by
> `outer_miter_arc_samples_track_the_user_profile_exponent`
> (`bevel_miter_arc_profile.rs`).
>
> **Where each row's prediction comes from, since only three of the four have a
> closed form.** Rows 1, 2 and 4 are §8.6.4's line, circle and square shortcuts
> pushed through §8.2.2.1.1's chord-fraction read-back (and row 4 through
> §8.9.5.1's [square-sentinel law](#arc-square-sentinel), which is that read-back
> in closed form). Row 3 has **no** closed form and none is claimed: at a general
> exponent §8.6.4 places the chain by iteration, so the prediction is §8.6.4's
> solver *run* — seeded, closed by the odd closing term, re-walked, capped at the
> documented 10 sweeps — and then resampled. That the oracle reproduces it is a
> stronger statement than the other three rows make, because it exercises the
> solver's documented details rather than a shortcut around them: at
> `r = 3.886716` the solved `segments = 3` raw chain is
> `(0, 1) → (0.56800, 0.97019) → (0.97019, 0.56800) → (1, 0)`, its `N = 4` source
> chain is `(0, 1) → (0.43232, 0.98997) → (0.83666, 0.83666) → … `, and the
> resample of the first onto the second lands `s_1` at `(0.584511, 0.932266)`
> against the oracle's `(0.584511, 0.932266)` — agreement to the last digit `f32`
> read-back carries. (Consistent with §8.6.4 step 4, the cap is *not* what is
> being tested here: at this exponent and these counts the sweep has converged
> long before it, a 10-sweep and a 200-sweep run differing by ~`1e-12` cell units.
> What the row does test is the solver's **shape** — seed, closing term,
> `last_solved` bound, re-walk — every one of which moves this number if it is
> wrong.)
>
> **What *is* pinned to the circle, and why it is invisible.** An arc-start
> boundvert **does** record its own exponent, and that copy *is* the circle value
> regardless of `profile`: it is row 3 of §8.2.2.1's
> [record exponent field](08-02-02-01-profile-cell.md#profile-exponent-field), which is where the field, its
> writers (five deliberate, plus the creation default) and its three readers are
> pinned. What the copy never does is
> select a **sampling table** — the [S] tables are built once per run from the
> operation-wide exponent and every chain reads them, the arc included. So the
> arc's copy is live but inert, and it is inert at each of the three readers for
> a *different* reason. Do not collapse them:
>
> - **The chain sampler's cell bypass** *does* run on the arc — it runs on every
>   profile — but it can only answer "straight" for a record holding the straight
>   exponent, and the arc's holds the circle's, so the arc always takes the cell
>   map. The one operation-wide exponent at which that differs from what the
>   beveled edges do is the straight one (`profile = 0.25`), where they bypass
>   the cell and the arc does not; and there the two agree *numerically* anyway,
>   because the straight table's parameters `(k/n, 1 − k/n)` pushed through the
>   affine `P` above are exactly the evenly-spaced chord `B_1 → B_3` the bypass
>   would emit. That is row 1 of the table, and it is measured, not assumed.
> - **The pipe replant** (§8.5.5.5[(f.6)](08-05-05-05f6-pipe.md#pipe-replant-curve)) reads the exponent
>   off the **pipe boundvert**, the one owning the collinear beveled-edge pair —
>   and an arc start owns no beveled edge, which is the very property that routed
>   it down the arc branch in the first place. That ownership fact is the whole
>   argument, and it is the one to implement against. **A second, independent
>   exclusion also holds, and this bullet used to deny it:** the replant only runs
>   on a ring that passed the pipe predicate, and no mitered ring ever does —
>   condition 2's collinear pair together with condition 3's planarity leaves no
>   reflex sector (no outer miter at all) and an even number of
>   inner-miter-qualifying sectors (a firing inner miter overshoots the count
>   window), while a mitered ring that *does* have four members fails condition
>   **2** (no collinear pair) **or** condition **3** (a collinear pair at a folded
>   junction, where the `180°`-per-side bound is not in force) — either way the
>   conjunction declines it.
>   The old sentence here ("a four-boundvert miter ring is exactly one of the pipe
>   branch's admissible counts, so this is not a count argument") reasoned from
>   §8.3.4.1 condition **1** alone and is false; §8.9.8's
>   [why a mitered ring is never a pipe ring](08-09-06-counts-and-scope.md#miter-never-pipe) measures it.
> - **The weld's straight-vs-curved preference** (§8.3.0.3's merge rule) reads
>   the two records at a weld site — and a weld site is defined by **ring size**:
>   §8.3.0.3's dispatch is on `n == 2`, *not* on the beveled-edge count `s`. An
>   arc start exists only where a miter has fired, and a firing miter always
>   leaves `n ≥ 3`: the inner miter turns a qualifying sector into two boundverts
>   (`n = 2 → 3` at its smallest, §8.9.3.2(f)'s `n' = 3` row), and the outer needs
>   `s ≥ 3` and so `n ≥ 3` before it starts. So `n == 2` and "an arc start is
>   present" are mutually exclusive, and the two records a weld reads can never
>   include one. **Unreachable by ring size.**
>
>   An earlier form of this bullet argued it by *count* instead — "a weld is an
>   `s == 2` site, while an outer miter needs `s ≥ 3`" — and that does not close.
>   Arc starts are minted by the **inner** miter too, and §8.9.3 / §8.9.3.2(a) put
>   no beveled-edge floor on it whatsoever; the guide's own worked case is
>   precisely an `s == 2` junction going `n = 2 → 3`. Such a junction is `s == 2`
>   and yet, having mitered, is no longer a weld — which is exactly why the
>   exclusion has to be stated on `n`. (The "do not prop that up with a count
>   argument" paragraph below warns against this same count-only shape of argument
>   at the tri-corner cap; the two mistakes are the same mistake.)
>
> The **tri-corner** closed-form cap (§8.5.5.1–§8.5.5.4) belongs in this
> paragraph only to be ruled out on the right grounds, because it is easy to
> mis-file as a fourth reader: it is a **writer**. It fabricates its own
> three-boundvert ring and stamps the operation-wide exponent into those
> boundverts (row 5 of §8.2.2.1's table), then samples them through reader 1 — it
> never consults an arc start's exponent copy at all. That reader/writer fact is
> the whole of the argument, and it is enough: whatever ring reaches the
> tri-corner cap, the cap re-stamps it, so no arc start's copy can become live
> through it.
>
> **Do not prop that up with a count argument.** An earlier form of this sentence
> added that the cap is "unreachable from a miter besides, since it fires only on
> a three-boundvert ring and any firing miter leaves at least four", and the
> second half of that is false as stated. The inner miter has **no
> beveled-edge-count gate** (§8.9.3.2(a)), so a **two**-beveled-edge junction with
> exactly one qualifying sector goes `n = 2 → 3` (§8.9.3.2(f)'s `n' = 3` row) —
> a three-boundvert ring produced *by* a firing miter, which re-enters the
> tri-corner family through §8.5.5.5[(f.1)](08-05-05-05e-parity-and-profile-variants.md#adj-dispatch) step 4's shortcut and,
> at the round profile, lands on exactly this closed form. The count claim is only
> true **on a junction of three or more beveled edges**, and even there it buys
> nothing the writer argument has not already bought. §8.9.8's
> [dispatch tables](08-09-06-counts-and-scope.md#miter-dispatch-tables) give which steps a mitered ring can
> and cannot reach, in order.
>
> So the field is real, and inert. Do not implement the arc as a circle.
>
> The consequence for the *centre* stencil is unchanged in shape but not in value:
> the coarse `(i, 0, 1)` control point it consumes is still the **raw** diagonal
> sample of the arc's own cell (§8.5.5.5(a), §8.9.5.3) — but that sample is
> `(m, m)` with `m = (1/2)^(1/r) = √profile` (§8.6.4 step 1), which is `1/√2` only
> at the default round profile and `1` at the square sentinel.

At the **round** profile (`profile = 0.5`, `r = 2`) — and only there — the
diagonal sample sits *halfway around the arc* at the 45° circle point
`(u, v) = (1/√2, 1/√2)`. At `segments = 2` that single interior sample is the
chain's lone **raw** profile point — the coarse `(i, 0, 1)` control point the fill
consumes — and `P(1/√2, 1/√2)` reduces to

```text
bulge_mid = (2 − √2)·½(B_1 + B_3) + (√2 − 1)·midpoint
```

— a point a fraction `√2 − 1 ≈ 0.4142` of the way from the chord midpoint
`½(B_1 + B_3)` toward the stored corner. It is therefore **pulled in** from the
stored corner, not coincident with it. (Geometrically, the corner sits a full
radius·√2 out along the bisector while the inscribed arc only reaches one radius;
the `√2 − 1` factor is that sagitta deficit.)

**The same reduction at a general exponent.** `√2 − 1` is not a miter constant; it
is `2m − 1` evaluated at the circle's diagonal crossing `m = 1/√2`. In general the
`segments = 2` raw interior sample is `P(m, m)` with `m = √profile` (§8.6.4 step 1),
i.e.

```text
bulge_mid(r) = (2 − 2m)·½(B_1 + B_3) + (2m − 1)·midpoint,    m = (1/2)^(1/r) = √profile
```

so the pull toward the stored corner is `2m − 1`: `0` at `profile = 0.25` (the
straight chord — the sample is the plain chord midpoint), `√2 − 1` at
`profile = 0.5`, and **`1` at the square sentinel**, where the sample *is* the
stored corner. (Read `m` off the *sampler*, not off `√profile`, inside the
snapped bands: §8.6.4's closed forms put the square sentinel's diagonal sample at
`(1, 1)` exactly and square-in's at `(0, 0)`, whereas `√profile` would only
approach them — §8.6.5's second reading rule is the standing warning.)

The square case is worth stating plainly, because it is counter-intuitive: the
raw sample *is* the stored corner — the un-mitered §7.6.2 meet-point itself — so
**under the square sentinel an outer `ARC` miter at even `segments` passes
exactly through the sharp meet-point it replaced** (verified at `segments = 2`
and `4` on both reflex fixtures below). It still
differs from `SHARP` (the extra boundverts, the enlarged ring and the reshaped
faces are all still there) — but the arc no longer rounds the corner off.

> **Raw ≠ emitted.** `bulge_mid` is the **raw** control point, *not* automatically
> the rim vertex the fill writes out. The [V-ADJ] fill emits every ring-edge chain —
> the arc included — through the §8.2.2.1.1 chord-fraction boundary resample. That
> resample is the identity on the arc *only* when the arc cell is symmetric
> (`|midpoint − B_1| = |midpoint − B_3|`) **and** `segments = 2` (or a power of two
> `≥ 4`, where no resample runs at all). Every worked *position* in this subsection
> is on a symmetric arc cell at `segments = 2` **and at the default round profile**
> (`profile = 0.5`) — say so when quoting one; the numbers do not carry to another
> exponent, and §8.9.5.1's [square-sentinel law](#arc-square-sentinel) is where the
> odd-`segments` non-round case is worked. Raw and emitted coincide here, so the
> distinction is invisible in these numbers — it is *not* invisible on an asymmetric
> (absorbed-leg) reflex fan, where they differ by ≈803 quanta (§8.9.5.1), nor at odd
> `segments` (§8.9.5.1's `segments = 3` trace). Feed the centre raw; emit the rim
> resampled (§8.9.5.3).

*Worked check (the non-reflex cube corner — **round profile only**, `profile = 0.5`).*
Bevel the three edges at a cube corner
(`offset = 0.25`, `segments = 2`, `miter_inner = ARC`, `spread = 0.3`). Take the
sector on the `y = −1` face flanked by the `−X` and `+Z` edges. Its §7.6.2
meet-point — the stored corner — is `(0.75, −1, −0.75)`. After `spread = 0.3` the
arc ends are `B_1 = (0.45, −1, −0.75)` and `B_3 = (0.75, −1, −0.45)`, so the chord
midpoint is `(0.60, −1, −0.60)`. The bulge vertex is then

```text
bulge_mid = (2 − √2)·(0.60, −1, −0.60) + (√2 − 1)·(0.75, −1, −0.75)
          = (0.66213, −1, −0.66213)
```

i.e. the arc midpoint sits at `(0.66213, −1, −0.66213)`, deeper toward the junction
than the stored corner `(0.75, −1, −0.75)`. These corrected bulge vertices then feed
the fill — but as profile-chain samples, not as a centre anchor; the worked apex
below derives the resulting central vertex.

**How the fill consumes the miter ring — and what positions the apex.** The arc
start does **not** hand its stored corner to the fill as a "centre-line anchor"; the
stored corner is only the arc profile's middle control point (§8.2.2.1), the value
that fixes where the bulge sample lands. What the fill actually receives is an
ordinary boundvert ring: each arc start and its spread partner are **two ring
boundverts** (the `(i, 0, 0)` slots of §8.5.2), and the arc's samples — the bulge
vertex among them — are that slot's **profile-chain boundary samples** `(i, 0, k)`,
exactly as any edge cross-section supplies its own chain. A patch start likewise
contributes its two flat chord *segments* (three ring slots `B_1`/`B_2`/`B_3`). So the miter introduces no second fill
algorithm: it only enlarges the boundvert ring the §8.5 fill already tiles.

This settles, unambiguously, **which points position the welded central apex** — the
two roles that the earlier text conflated are distinct:

- **The spread arc-end boundverts seed the apex.** The §8.5.5.5(b) centre-fullness
  blend averages the ring boundverts `(i, 0, 0)` — i.e. the spread arc ends
  `B_1`/`B_3` — into the centroid, then blends toward the original corner `v`. It is
  fed the **arc ends**, *not* the bulge midpoints and *not* the stored corners.
- **The bulge midpoints only refine the apex.** They enter solely as the
  profile-chain samples that the §8.5.5.5(c) subdivision round smooths and averages
  through the extraordinary-centre stencil. They never seed the centroid.
- **The stored corner feeds neither.** It is consumed entirely by the arc profile
  (it sets the bulge); it is never itself a fill input.

*Worked apex — the single self-consistent recipe (same cube corner).* The inner
miter turns the three sharp meet-points into **six** boundverts (two per non-reflex
sector), so the junction presents a six-boundvert ring and the fill runs the
§8.5.5.5 general grid at valence `s = 6` — **not** the three-boundvert tri-corner
snap (§8.5.2). Everything below uses exactly the constants pinned in §8.5.5.5, and
the whole apex is reproduced to six digits from them; there is no separate
inner-miter fit.

[![Six spread arc ends keep their positions as the ring gains one sample between each pair. From B_0 follow m_0, B_1, m_1, B_2, m_2, B_3, m_3, B_4, m_4, B_5 and m_5 back to B_0.](../../assets/illustrations/bevel-cube-mids-light.webp)](../../assets/illustrations/bevel-cube-mids-light.webp)

*Both views show the same round two-segment example. Before shows the six
positions that seed the apex. After adds the samples used to refine it.
The larger dots on the heavy lines mark the arc samples `m_0`, `m_2` and
`m_4`. The lighter lines follow the edge cross-sections. The indices
follow the ring order in this calculation, with `m_5` between `B_5` and `B_0`.*

<details markdown>
<summary>Text diagram</summary>

The six spread arc ends (the ring boundverts, in ring order) are

```text
   B_0 = (0.45, −1, −0.75)     B_3 = (1, −0.45, −0.75)
   B_1 = (0.75, −1, −0.45)     B_4 = (0.75, −0.45, −1)
   B_2 = (1, −0.75, −0.45)     B_5 = (0.45, −0.75, −1)
```

Consecutive boundverts are joined by a `segments = 2` profile whose single interior
sample `m_i` is the coarse-net mid-chain point `(i, 0, 1)` (§8.5.5.5(a)). Three of
those profiles are the inner-miter **arcs** (bulge midpoint by §8.9.3's
`(2−√2)·chord_mid + (√2−1)·corner`), three are ordinary beveled-edge **circular
cross-sections**:

```text
   m_0 = (0.66213, −1, −0.66213)        (arc,  y-face)
   m_1 = (0.92678, −0.92678, −0.45)     (edge, +z cross-section)
   m_2 = (1, −0.66213, −0.66213)        (arc,  x-face)
   m_3 = (0.92678, −0.45, −0.92678)     (edge, +y cross-section)
   m_4 = (0.66213, −0.66213, −1)        (arc,  z-face)
   m_5 = (0.45, −0.92678, −0.92678)     (edge, −x cross-section)
```

</details>

**Step 1 — seed the centre (fullness).** The boundvert centroid is
`(0.73333, −0.73333, −0.73333)`. With the `segments = 2` circular fullness
`0.559` (the exact tabulated constant of §8.5.5.5(b), **not** a range value and
**not** a per-corner solve) and the corner `v = (1, −1, −1)`:

```text
centre_0 = centroid + 0.559 · (v − centroid) = (0.88240, −0.88240, −0.88240)
```

**Step 2 — one even-`segments = 2` subdivision round (§8.5.5.5(c)–(d)).** The
general fill always doubles at least once: it subdivides the coarse `segments = 2`
control net to `4`, then resamples back to `2`. For an *even* target the resample
keeps the subdivided centre **verbatim** (§8.5.5.5(d)), so the apex is exactly the
once-subdivided extraordinary centre — no further averaging. (That is a rule about
the **welded centre vertex only**; it is *not* a rule about the mid coordinate `h`,
and §8.5.5.5(d)'s ["even-`segments` mid index"](08-05-05-05d-non-power-of-two.md#even-mid-index) blockquote measures
what generalising it costs.) That single round is
the whole apex computation, and it reduces to four small averages plus the
extraordinary-centre stencil:

- **Boundary sharpening.** Each mid-chain sample is passed through the
  `(−1/6, +4/3, −1/6)` three-tap of §8.5.5.5(c) (the curvature-*sharpening* mask —
  note the **negative** neighbour weight; this sign is load-bearing, see below):

  ```text
  m'_i = m_i − (1/6)·(B_i + B_{i+1} − 2·m_i)
  ```

  > **This is the tap written out, and it is the *degenerate* case of two rules
  > that do not appear in it.** At this section's `N_in = 2` the chain has a
  > single interior sample, `k = 1`, so both of §8.5.5.5(c)'s scope rules are
  > **inert here and must not be generalised away**:
  > [the half-chain mask](08-05-05-00-general-grid.md#half-chain-mask) (only `k = 1 … N_in/2` is tapped —
  > vacuous when `N_in/2 = 1` is the whole interior) and
  > [the simultaneous update order](08-05-05-00-general-grid.md#tap-update-order) (`k = 1`'s two neighbours
  > `B_i`, `B_{i+1}` are boundverts, which are never tapped, so in-place and
  > Jacobi coincide). Both bite from `N_in = 4`, i.e. `segments ≥ 5`. The formula
  > above is exact at every `N_in` **only** if you re-read it as
  > `m'_k = raw_k − (1/6)·(raw_{k−1} + raw_{k+1} − 2·raw_k)` over the masked
  > range, with `raw` the round's unmodified input chain — **all three reads on
  > the right are `raw`**, which is the whole content of the Jacobi rule; writing
  > the centre tap as the possibly-already-updated `m_k` is the in-place slip
  > [the simultaneous update order](08-05-05-00-general-grid.md#tap-update-order) forbids.

- **New face point per sector** (the coarse quad's four corners average; the two
  seam corners are the neighbouring sharpened mid-chain samples, and the fourth is
  the seed centre):

  ```text
  face_i = ¼·(B_i + m'_i + m'_{i−1} + centre_0)
  ```

- **New innermost edge point per sector:**

  ```text
  edge_i = ¼·(m'_i + centre_0 + face_i + face_{i+1})
  ```

- **Extraordinary-centre stencil** (§8.5.5.5(c), valence `s = 6`), with
  `E = mean_i edge_i`, `F = mean_i face_i`, and the exact Sabin weight
  `γ_6 = 0.523423277`:

  ```text
  apex = E − γ_6·F + γ_6·centre_0
  ```

Carrying the arithmetic through gives

```text
apex = (0.85982, −0.85982, −0.85982)
```

matching the live oracle vertex `(0.859816, −0.859816, −0.859816)` to six digits.
The seed `centre_0` magnitude `0.88240` is pulled *in* to `0.85982` entirely by
this stencil — no sphere fit is involved.

**Why this is now one recipe and not three loose knobs.** The same arithmetic,
with only the arc bulges swapped, reproduces the guide's *second* calibration
point too: pin the three arc mids at their stored corners `(0.75, −1, −0.75)` etc.
instead of the §8.9.3 bulges, leave everything else identical, and the apex lands
at `0.86912` — the wrong-bulge figure. So the corrected §8.9.3 bulge placement is
exactly what turns `0.86912` into `0.85982`, and **both** calibration points fall
out of the *single* constant set `(fullness = 0.559, γ_6 = 0.523423277,
mask = (−1/6, +4/3, −1/6), one even-2 round)`. Two sign / rounding traps make this
fragile — each was verified against the oracle:

- **The boundary mask sign.** Using the `(1/6, 2/3, 1/6)` *smoothing* mask instead
  of the `(−1/6, +4/3, −1/6)` *sharpening* mask lands the apex at `0.85378`.
- **The Sabin weight precision.** Using rounded `γ_6 = 0.523` lands it at
  `0.85978`, already outside the `10⁻⁵` position bucket.

(An earlier cycle quoted `0.85482` here from a circumsphere fit this corner never
performs. The inner-miter apex is the fullness-seeded, once-subdivided centre of
the six-boundvert ring — never a circumsphere or body-diagonal sphere point.)

<a name="miter-apex-exponent-general"></a>

**The same recipe at a non-round exponent — exactly two inputs move, and neither
is the kernel.** Every number above is at the default `profile = 0.5`, and it is
easy to read the constants in it as the *construction's* constants. They are not.
Nothing in the four averages, the `(−1/6, +4/3, −1/6)` mask, the Sabin weight or
the single even-`2` round depends on the exponent. Exactly two **inputs** do:

- the ring chains' **raw coarse mids**, through `m = (1/2)^(1/r) = √profile`
  (§8.9.5's `bulge_mid(r)` for the miter arcs, §8.6.4 step 1's diagonal sample for
  the beveled-edge cross-sections). On this cube corner each mid has **two**
  coordinates that move with `m` — `0.45 + 0.3·m` on an arc mid, `0.75 + 0.25·m` on
  a cross-section mid — and **one that does not**, pinned by the plane the mid is
  constrained to. Those are world coordinates, not a distance along the sector
  diagonal, and the pinned coordinate is exactly why `mean_mid` is *not* the
  average of the two expressions (see the six-mid listing below); and
- the **`fullness` seed**, through the law of §8.5.5.5(f.3). `0.559` is the value
  branch **F2**'s *circular* table returns at `segments = 2` — it is not a miter
  constant and not a cap constant. At a genuinely curved exponent branch **F3**'s
  parity fit supplies it instead, and it may exceed `1`.

Throughout this reduction, `n` is the **segment count** and `s` the **ring
valence**, per §8.5.5.5(e)'s convention; the Sabin weight is accordingly written
`γ_s`. **Both letters carry a second, opposite reading elsewhere in §8.9**, and
this is the one place the two pairs meet: §8.9.3.2's preamble declares `n` the
boundvert **ring size** and `s` the **beveled-edge count**, and that is the pair
§8.9.8's `n' = 3` mitered ring is written in (§8.9.5.3's notation box sets out
both readings). Neither of those two quantities appears as a bare letter **inside
this reduction**: where one is meant here it is spelled out longhand, as
"beveled-edge count" or as "ring size". Past the reduction's end §8.9's own pair
resumes — the "Which §8.5 case each miter rides" paragraph below writes
`n = 2 → 3` in the **ring-size** sense, as does §8.9.8.

Collapsing the round is worth doing once, because the collapsed form makes those
two live inputs the only things left in it. Expanding §8.5.5.5(c)'s once-subdivided
extraordinary-centre stencil over a ring of **any** valence `s` reduces to a fixed
affine blend of three means:

```text
   apex = (2/3)·(1 − γ_s)         · mean_mid
        − (1/24 + γ_s/12)         · mean_b
        + (3/8 + (3/4)·γ_s)       · centre_0

   centre_0 = mean_b + fullness·(v − mean_b)                 (§8.5.5.5(b))
```

where `mean_mid` is the mean of the ring chains' **raw** coarse mids (never the
emitted resampled ones — §8.9.5.3), `mean_b` the boundvert centroid and `γ_s` the
Sabin weight at the ring valence. The three coefficients sum to `1` at every `γ_s`,
so the blend is affine-invariant as it must be.

> **The validity condition is on the *target* `segments`, and it is narrow.** It is
> tempting to state it as "the sub-patches are at the coarse `segments = 2`
> resolution" — but that is vacuous: the general fill's coarse control net is
> *always* at resolution 2 (§8.5.5.5(a), and §8.5.5.5(c)'s `max(4, ·)` round count
> is derived from exactly that). The condition that does work is read off the run's own
> `segments`:
>
> - **`segments ∈ {2, 4}` — the collapse is exact.** Precisely one doubling round
>   runs (`⌈log₂(max(4, target)/2)⌉ = 1`), and at an **even** target the welded centre
>   is copied down from the dense net **verbatim** by §8.5.5.5(d)'s *centre* rule
>   ([the even-`segments` mid index](08-05-05-05d-non-power-of-two.md#even-mid-index)) — at `4` because source and
>   target resolutions coincide and no resample runs at all, at `2` because that rule
>   places the centre directly, as its own rule and **not** as a consequence of what
>   the resample does. Do not re-derive the `segments = 2` half from the resample: the
>   `4 → 2` resample genuinely runs, and at the mid index `h = 1` a table-reading
>   resample evaluates the centre's target coordinate at `(f_1, f_1)`, which on a
>   **skewed** cell is not the dense `(N/2, N/2) = (2, 2)`. What the resample would do
>   at `h = 1` is simply irrelevant to the apex, because the centre rule — not the
>   resample — is what puts it there. So the apex *is* the once-subdivided
>   extraordinary centre of the coarse inputs, which is what the three terms
>   expand.
> - **`segments ≥ 5` — two or more rounds, and the collapse stops holding.** From
>   the second round each chain **enters at resolution `N_in = 4`** — `N_in` counts
>   the chain's sub-segment span, not its interior samples, of which a resolution-4
>   chain has **three** (`k = 1, 2, 3`) — at which both
>   of §8.5.5.5(c)'s scope rules stop being vacuous: the
>   [half-chain mask](08-05-05-00-general-grid.md#half-chain-mask) and the
>   [simultaneous (Jacobi) update order](08-05-05-00-general-grid.md#tap-update-order). The apex is still the
>   same kernel's output, but no longer this three-term blend of the *coarse*
>   inputs.
> - **odd `segments` — there is no welded apex at all.** §8.5.5.5(e)'s odd parity
>   leaves no sample at the sector centre; the interior closes with a central
>   `s`-gon instead, so the quantity this blend computes does not exist. `segments =
>   3` is the case to keep in view, because §8.9.5.3 works it: one round runs, and
>   the odd resample still lands no centre vertex.

At the six-boundvert inner-mitered cube corner (`γ_6 = 0.523423277`) the three
coefficients are `0.317718 / −0.085285 / 0.767567`, and that single set reproduces
the oracle across the whole analytic band with only `mean_mid` and `fullness`
changed:

| `profile` | `r` | `fullness` branch | `fullness` | `mean_mid` | `centre_0` | apex (this recipe) | apex (oracle) |
|---|---|---|---|---|---|---|---|
| `0.25` | `1` (line) | F2 | `0` | `0.733333` | `0.733333` | `0.733333` | `0.733333` |
| `0.5` | `2` (circle) | F2 table | `0.559` | `0.771303` | `0.882400` | `0.859816` | `0.859816` |
| `0.7` | `3.886716` | F3 (even) | `1.088814` | `0.795054` | `1.023684` | `0.975807` | `0.975807` |

(Same driver as the worked apex above — cube corner, `offset = 0.25`,
`segments = 2`, `miter_inner = ARC`, `spread = 0.3`. The apex is on the corner's
body diagonal, so each cell is the single component `x`, with the apex at
`(x, −x, −x)`; oracle values are `bms_bevel` read-backs and agree to the last digit
an `f32` position carries. The three rows are pinned by
`inner_miter_arc_apex_follows_the_collapsed_general_grid_blend` in
`bevel_miter_analytic_exponent.rs`, which drives the blend from the *measured*
means and **asserts** a residual under `2·10⁻⁵` world units at every row; the
residual *observed* there is under `1.3·10⁻⁷`, but that is a measurement, not the
arm's guarantee.) The two
end rows are the ones that make the point: at `profile = 0.25` the fit is exactly
zero and the apex is the *plain boundvert centroid* — the flat cap, with no pull
toward `v` at all — while at `profile = 0.7` the fit exceeds `1`, `centre_0` sits
**past** `v`, and the apex is pushed further out than the circle's.

**How to reproduce the `mean_mid` column — the pinned coordinate is the whole
trick.** The six raw coarse mids of §8.9.5's worked apex, restated at a general
exponent (`m = √profile`), are three inner-miter arc mids and three beveled-edge
cross-section mids, and **each carries one coordinate that does not move with `m`
at all** — the coordinate of the plane it lives in:

```text
   m_0 = (  0.45 + 0.3m , −1            , −(0.45 + 0.3m ) )   arc,  y = −1 face
   m_1 = ( 0.75 + 0.25m , −(0.75+0.25m) , −0.45           )   edge, +z cross-section
   m_2 = (  1           , −(0.45+0.3m ) , −(0.45 + 0.3m ) )   arc,  x = +1 face
   m_3 = ( 0.75 + 0.25m , −0.45         , −(0.75 + 0.25m) )   edge, +y cross-section
   m_4 = (  0.45 + 0.3m , −(0.45+0.3m ) , −1              )   arc,  z = −1 face
   m_5 = (  0.45        , −(0.75+0.25m) , −(0.75 + 0.25m) )   edge, −x cross-section
```

The junction is 3-fold symmetric about the body diagonal, so `mean_mid` lies on it
and the table's single component is its `x`. In that column exactly **four** of the
six mids move: `m_2`'s `x` is pinned at `1` (its arc lies in the `x = +1` face) and
`m_5`'s at `0.45` (its cross-section lies in the **spread-shifted** cross-section
plane `x = 1 − offset − spread = 0.45` — *not* the plain `x`-offset plane, which
sits at `1 − offset = 0.75` and shows up here only as the **base of the moving
expression** `0.75 + 0.25·m`). Hence

```text
   mean_mid.x = [ 2·(0.45 + 0.3m) + 2·(0.75 + 0.25m) + 1 + 0.45 ] / 6
              = (3.85 + 1.1·m) / 6
```

— **not** the average of the two moving expressions, which would give the wrong
`(3.6 + 1.65·m)/6`. Substituting `m = 0.500000 / 0.707107 / 0.836660` for
`profile = 0.25 / 0.5 / 0.7` gives the column's `0.733333 / 0.771303 / 0.795054`.

An implementation that hard-codes the circle's `fullness = 0.559` while still
letting `mean_mid` track the exponent reproduces the middle row and misses the
other two by **11 442** and **10 844** position quanta (the usual `10⁻⁵`-world-unit
bucket, measured **per axis** — the apex is on the body diagonal, so the Euclidean
miss is `√3` times these). (Because `fullness` enters
the apex *only* through `centre_0`, the two misses are locked at the ratio
`0.559 / |0.559 − 1.088814| = 1.0551`, which is a cheap self-check on any
re-measurement.) An implementation pinned wholly at the circle — `mean_mid`
**and** `fullness` frozen, i.e. one hard-coded apex for the whole band — misses by
**12 649** and **11 599** instead; that second pair is by construction the oracle's
own row-to-row spread, which is what makes it the useful non-vacuity figure. Both
counterfactuals are measured, not asserted, in
`inner_miter_arc_apex_follows_the_collapsed_general_grid_blend`.

The arc bulges feeding that table are the inner miter's own measured evidence that
§8.9.5's [exponent-scope blockquote](#arc-exponent-scope) applies **verbatim to an
inner arc start**, not only to an outer one: on the same driver the `y = −1`
sector's arc mid `m_0` lands at world `x = 0.600000 / 0.662132 / 0.700998` (and, by
that sector's mirror symmetry, `z = −x`) for `profile = 0.25 / 0.5 / 0.7`, i.e.
exactly `0.45 + 0.3·√profile`. The chain is the plain chord at the straight
exponent, the `√2 − 1` bulge at the circle, and fuller than the circle at `0.7`.
There is no inner/outer distinction in the sampler, and there is none here. Pinned
by `inner_miter_arc_bulge_tracks_the_user_profile_exponent`, with the
exponent-freeness of the miter's *admission* (as against its placement) separately
pinned by `miter_arc_admission_is_exponent_free_but_placement_is_not` — both in
`bevel_miter_analytic_exponent.rs`.

> **This recipe is the general grid's, so it stops where the general grid stops.**
> [(f.1) step 1](08-05-05-05e-parity-and-profile-variants.md#adj-dispatch) has **four** conditions — square exponent, a
> **beveled-edge count ≥ 3**, `segments` even, **and not a custom profile** — and
> when all four hold it diverts the whole cap to (f.5)'s planar parallel-offset
> lattice before any of this runs. Two of the four are worth stating out loud here.
> The count it reads is of **beveled edges**, so a miter's enlarged ring does not
> lift it. And the custom-profile condition is not idle at a miter, because
> §8.6.3.1's miter carve-out hands every arc / patch
> start an **analytic** superellipse chain built from the `profile` scalar even
> under `profile_type = CUSTOM`. So a `CUSTOM` run at `profile ≥ 0.95` presents
> genuinely square-looking miter cross-sections and *still* fails step 1 on its
> fourth condition; its cap falls through to steps 2–4 (§8.9.8's dispatch table
> gives them in order).
> Measured on the same driver (analytic profile): the inner-mitered cube corner at
> `profile = 0.95` and `1.0`, `segments = 2`, welds its apex at exactly
> `v = (1, −1, −1)` — the original corner, un-rounded, which is (f.5)'s signature —
> whereas the blend above would have placed it at `1.110721` and `1.135801`. Pinned
> by `inner_miter_arc_square_sentinel_welds_the_apex_at_the_original_corner` in
> `bevel_miter_analytic_exponent.rs`, which also asserts the contrast — that no
> vertex of the square-sentinel run leaves the unit cube at all, so the general
> grid's outside-the-cube placement is refuted by measurement. Routing a
> square-sentinel mitered ring to the
> general grid "because the ring has more than three boundverts" is therefore a real
> divergence, not a conservative choice; the seed inputs (f.5) needs from an arc
> start — **inner** arc starts included — are pinned in
> §8.5.5.5(f.5)'s [arc/patch seed-input resolution](08-05-05-05e-parity-and-profile-variants.md#arc-patch-seed-inputs) (its
> path 2).

**Which §8.5 case each miter rides.** The decisive fact is that **either miter
enlarges the boundvert ring**, and the §8.5 dispatch routes on the *resulting*
ring — but never on it alone: the beveled-edge count, the pipe predicate, the
exponent, the `segments` parity and the profile type all enter. (The pipe predicate
is *consulted* on a mitered ring like any other, but it can only ever decline one —
§8.9.8's [why a mitered ring is never a pipe ring](08-09-06-counts-and-scope.md#miter-never-pipe).) §8.9.8's
[dispatch tables](08-09-06-counts-and-scope.md#miter-dispatch-tables) give (f.1)'s steps in order, and for each
whether a mitered ring can reach it; the two bullets below are only the
**analytic, non-square** default, and every departure from that default
is a different destination. Within that default the closed-form tri-corner snap
(§8.5.2 / §8.5.5.1–§8.5.5.4) fires only for a junction that presents **exactly
three** boundverts, so on a junction that already had three, any miter pushes it off
that path and onto the **general grid of §8.5.5.5** (the centre-fullness seed +
subdivision-relaxation stencil). At a three-edge cube corner:

- the **inner** miter makes each of the three non-reflex sectors a two-boundvert
  arc, presenting a **six-boundvert** ring → **in the analytic non-square band**,
  the §8.5.5.5 general grid at **ring valence 6** (the path worked above). It does
  **not** ride the forced tri-corner snap, precisely because the ring is no longer
  three boundverts. This corrects an earlier
  claim that the inner miter "feeds the forced tri-corner fill of §8.5.5.1–§8.5.5.4":
  it does not — the closed-form sphere snap is a three-boundvert-only path, and on
  *this* junction the inner miter leaves six. **The band qualifier is
  load-bearing, and this bullet used to omit it.** At `profile ≥ 0.95`, even
  `segments` and an analytic profile, this very corner satisfies (f.1) **step 1**
  on its *beveled-edge* count of three, and its cap goes to (f.5)'s planar
  parallel-offset lattice instead — welded at the un-rounded corner `v`, measured
  in the closing blockquote immediately above.
- the **outer** miter decorates the one **reflex** sector of an `s ≥ 3` junction
  with `+1` (ARC) or `+2` (PATCH) boundverts, landing on that same §8.5.5.5 general
  grid. It does **not** divert to (f.6)'s pipe post-snap, and a previous revision
  of this bullet said it could: the diversion needs the §8.3.4.1 pipe predicate to
  pass, and its conditions 2 and 3 together (the collinear pair, plus the
  planarity that makes each side of the disk span exactly `180°`) leave no reflex
  sector at all, so the very sector this bullet decorates cannot exist at a pipe junction
  ([the measurement](08-09-06-counts-and-scope.md#miter-never-pipe)). What the bullet's *earlier* form got
  right is the narrower point that the destination is not always the plain general
  grid — for the **outer** miter the square sentinel (step 1) is the one real
  diversion. Step 4's tri-corner shortcut is *not* a second one **here**: its
  reachable shape is the `s = 2` / `n' = 3` ring, which is inner-miter-only
  territory — §8.9.2's `s ≥ 3` floor forces `miter_outer` to `SHARP` below three
  beveled edges, so the outer miter never sees such a ring. (An earlier form of
  this sentence named it anyway. It is a real diversion on the miter path as a
  whole; it is not one for this bullet's subject.)

**Do not generalise the first bullet to "the inner miter always leaves more than
three".** It does not: the inner miter has **no `s` gate** (§8.9.3.2(a)), so a
**two**-beveled-edge junction with exactly one qualifying sector goes `n = 2 → 3`
(§8.9.3.2(f)'s `n' = 3` row) and re-enters the tri-corner family through
[(f.1) step 4's shortcut](08-05-05-05e-parity-and-profile-variants.md#adj-dispatch) — square exponent and even `segments`
landing on (f.5)'s three flat unit squares welded at `v`, a curved exponent on
(f.2)'s smooth unit-octant grid. Two exponent/profile cases fall *outside* the
shortcut and onto the general grid instead — **square-in**, which the shortcut
excludes by its own `r != EXP_SQUARE_IN` condition, and any **custom** profile,
which the tri-corner predicate refuses outright; §8.9.8's consequence 1 states
both. §8.5.5.5(f.5)'s
[even-`n` weld reachability box](08-05-05-05e-parity-and-profile-variants.md#even-n-weld-reachability) works that case with a
measured witness. So both miters are implementable against documented fills — but
there are **three** of those fills, not the two an earlier form of this sentence
named: (f.5)'s planar parallel-offset lattice at the square sentinel (step 1), the
tri-corner family reached through step 4's shortcut (that `s = 2` shape), and
§8.5.5.5's general grid as the residual. (A fourth stood here — (f.6)'s pipe
post-snap, via step 2 — until that step was [measured unreachable from a
mitered ring](08-09-06-counts-and-scope.md#miter-never-pipe). The fill is real; no mitered ring arrives at it.)
§8.9.8's [dispatch tables](08-09-06-counts-and-scope.md#miter-dispatch-tables) give all of them in order with
their gates. The only remaining gap is the loopmesh implementation of those fills,
not a missing algorithm.

<a name="miters-need-adj"></a>

**Miters require `vmesh_method = ADJ` — and that is a *parameter* gate, not a
fill-existence one.** Keep the two apart; they have different scopes and only one
of them relaxes at `segments = 1`.

- **The parameter gate (fires at every `segments`, `1` included).** Selecting
  `vmesh_method = CUTOFF` **forces both `miter_outer` and `miter_inner` to
  `SHARP` up front**, before any placement or fill decision is taken (§8.3.0.3
  states the same thing). This is a plain argument-normalisation step keyed on
  the `vmesh_method` value alone; **no `segments` qualifier enters it**. So an
  implementation must gate the miter construction on `vmesh_method = ADJ` at
  *every* segment count, and a `segments = 1` miter implementation is **not**
  exempt.
- **The fill-existence dependency (relaxes at `segments = 1`).** The `CUTOFF`
  fill (§8.3) is only *defined* for the sharp outer miter, and the enlarged ring
  otherwise needs the [V-ADJ] grid to span it. That half of the restriction is
  about the grid fills, and at `segments = 1` no grid is reached at all — the
  enlarged ring is closed by the single §7.6.3 patch face instead (§8.9.3.2). So
  the *fill* a one-segment miter depends on is just the §7.6.3 patch face.

The first bullet is the load-bearing one, and it is easy to talk yourself out of:
"at one segment neither grid runs, so the `CUTOFF` restriction has nothing to
bite on" is **false**. Measured on the cube corner (`offset = 0.25`,
`spread = 0.3`, `miter_inner = ARC`, `miter_outer = SHARP`, `segments = 1`):

| `vmesh_method` | `V / E / F` | what came out |
|---|---|---|
| `ADJ` | 16 / 24 / 10 | the mitered hexagonal patch (§8.9.3.2(g)) |
| `CUTOFF` | 13 / 21 / 10 | the **`SHARP`** output, miter suppressed |

and on the single-face reflex junction with `miter_outer = ARC` (`offset = 0.2`,
`spread = 0.3`, `segments = 1`): `ADJ` → 11 / 17 / 8, `CUTOFF` → 10 / 16 / 8, the
sharp shape again. In both cases `CUTOFF` at one segment produces the *sharp*
mesh, not the mitered one — exactly what the parameter gate predicts and what
the "vacuous" reading would deny.

§8.9.3.2 pins the one-segment case (both miters) in full, under `ADJ`.

## 8.9.5.1 Segments-general outer-miter arc sampling

The seg = 2 form above builds a **single** interior sample at the profile's
diagonal crossing (its *raw* value — see the raw-vs-emitted split at the end of
this subsection). At larger `segments` the outer `ARC` miter's reflex sector is a
chain of `segments + 1` samples `s_0 … s_segments` along the *same* profile, and
this is the direct generalisation of the one-bulge case — no new profile, only
more samples on it. The sampling is fully determined by the §8.9.5 unit-square map
plus the §8.6.4 spacing table:

- **Frame.** The arc lives in the (generally **non-orthonormal**) frame of the
  §8.9.5 map: `s_0 = B_1` at unit coords `(u, v) = (0, 1)`, `s_segments = B_3` at
  `(1, 0)`, the stored midpoint at `(1, 1)`, and the inner corner
  `B_1 + B_3 − midpoint` at `(0, 0)`. The profile is the **superellipse quadrant
  of the run's exponent `r`** (§8.6.1, §8.6.2), written in this frame as
  `u^r + v^r = 1` about the inner corner `(0, 0)`, running from `(0, 1)` to
  `(1, 0)`. At the **default round profile** (`r = 2`) that is the quarter circle
  of radius 1 whose 45° point is the seg = 2 bulge; at other exponents it is the
  corresponding fuller or flatter quadrant, and at the square sentinel it is the
  two cell sides through the corner `(1, 1)` (§8.9.5's
  [exponent-scope blockquote](#arc-exponent-scope)). (The two frame vectors
  `midpoint − B_1` and `midpoint − B_3` are equal-length on a congruent fan but
  *not* perpendicular — on the `octagonal_bipyramid` three-edge fan they meet at
  `60°`, on the `single_face_reflex_junction` fan at `70.529°` — so `P` maps that
  quadrant to a sheared image in world space. That is intended; the samples are
  `P` of the 2-D profile points, not of a world-space curve. The included angle is
  *not* inert: it enters the chord fractions below, so two symmetric cells with
  different included angles emit **different** samples from the same `segments`.)
- **Even-chord spacing — read it off §8.6.4, not off an angle.** The 2-D sample
  parameters are the §8.6.4 even-chord table at the run's exponent, indexed by
  `k`; the arc has no sampler of its own. At the round profile only, even chord
  length is even *angle* (the circle is one of the four exponents at which even
  chord and even arc coincide, so either reading gives the same samples **there**
  and only there — §8.5.5.5(c)'s
  [refinement-consistency table](08-05-05-00-general-grid.md#refinement-consistent-exponents)), and the table
  reduces to the closed form used throughout the rest of this subsection: sample
  `k` at `θ_k = 90°·(1 − k / segments)` measured from the
  `u`-axis, i.e. `(u_k, v_k) = (cos θ_k, sin θ_k)`, whose world position is the
  §8.9.5 map applied to that point:

  ```text
  s_k = P(cos θ_k, sin θ_k)
      = (midpoint − B_1)·cos θ_k + (midpoint − B_3)·sin θ_k + (B_1 + B_3 − midpoint)
  ```

  `k = 0` (θ = 90°) recovers `B_1`; `k = segments` (θ = 0°) recovers `B_3`; and the
  seg = 2 interior sample (`k = 1`, θ = 45°) reduces to the §8.9.5 bulge
  `(2 − √2)·½(B_1 + B_3) + (√2 − 1)·midpoint`. So this rule *is* §8.9.5's bulge,
  generalised **in `segments`** — but not in `r`. **Every `θ` in this subsection
  is round-profile shorthand.** At any other exponent replace `(cos θ_k, sin θ_k)`
  by the §8.6.4 table entry `(u_k, v_k)` for that `r` and everything else below —
  the frame, the mirror rule, the resample, the raw-vs-emitted split — carries
  unchanged. The [square-sentinel law](#arc-square-sentinel) at the end of this
  subsection does exactly that substitution and works it through.

  > **Angle-convention warning — `P(θ)` here runs *opposite* to `S(θ)` in
  > §8.2.2.1.1.** This subsection's shorthand `P(θ)` means `P(cos θ, sin θ)`, with
  > `θ` measured from the `u`-axis, so it **decreases** from `90°` at the chain's
  > start `s_0 = B_1` to `0°` at its end `s_segments = B_3`. §8.2.2.1.1's `S(θ)`
  > means `cell(sin θ, cos θ)`, which **increases** from `0°` at that chain's `start`
  > to `90°` at its `end`. The two are related by `P(θ) = S(90° − θ)`. Walking the
  > arc polyline from `B_1` therefore visits **descending** angles —
  > `[B_1, P(67.5°), P(45°), P(22.5°), B_3]` at four segments, **not** ascending.
  > Building the polyline in ascending order produces a zig-zag whose chord
  > fractions are meaningless; every chord number below is computed in the
  > descending (from-`B_1`) order.

- **Mirror symmetry.** Samples come in mirror pairs `s_k`, `s_{segments − k}`
  reflected across the reflex sector's bisector (the `u ↔ v` swap that exchanges the
  two flanking edges). For **even** `segments` the central sample
  `s_{segments/2}` sits *on* the bisector, at the profile's diagonal crossing
  `(m, m)` — the 45° bulge at the round profile, the stored corner `(1, 1)` at the
  square sentinel; for **odd** `segments` the two central samples straddle it and
  **no** sample lands on it — the parity §8.9.2.3 leans on. The mirror rule is
  exponent-independent: it follows from the §8.6.4 table's own `u ↔ v` symmetry,
  which holds at every `r`.
- **The emitted samples are the chord-fraction resample, not the raw arc points —
  and this bites at `segments = 2` too.** The arc chain is a ring-edge chain of
  the [V-ADJ] cap like any other, so it goes through the §8.2.2.1.1 boundary
  resample **unconditionally**: the fill materialises the profile at
  `N = next power of two ≥ max(4, segments)` and reads each target sample back
  **by chord fraction** — off *that* polyline at `j*_rim = 0`, which holds
  throughout this subsection's stations ([`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate)
  for the general rule). §8.2.2.1.1's two-part gate then decides
  what actually moves, and it splits the arc into three regimes — only the **first**
  of which emits raw samples:

  - `segments ∈ {4, 8, 16, …}` — `N = segments`, **no down-resample runs at all**,
    and the emitted samples **are** the raw `P(cos θ_k, sin θ_k)`. (This is the only
    unconditionally-raw regime, and it is why the `segments = 4` worked values below
    match the raw formula exactly.)
  - `segments = 2` — the general fill *always* doubles `2 → 4` and resamples back
    (§8.5.5.5(d)), so the bulge is emitted at the chord fraction. Here — and **only**
    here — **cell symmetry** is the whole of gate part (ii): the emitted bulge
    coincides with the raw 45° point **iff** `|midpoint − B_1| = |midpoint − B_3|`,
    which is exactly what a *congruent* reflex fan gives — hence every symmetric-fan
    worked value (§8.9.5, §8.9.2.2) showing no displacement. On an **asymmetric**
    reflex fan (an absorbed-leg fan, whose two arc ends sit at wildly different
    distances from the stored midpoint) the displacement is large: see the worked
    absorbed-leg trace below. (That symmetry criterion is itself a *round-profile*
    specialisation of the general one — §8.6.3.1's "whenever every target sample
    already sits at its own chord fraction along the doubled chain". At the **square
    sentinel** the general criterion is met by construction, skewed or not: target
    and source both lie on the same two-sided path `B_1 → midpoint → B_3`, so the
    `segments = 2` sample is emitted *at* the stored corner on **any** cell. Skew
    is not the rule; it is what the rule reduces to on a curve.)
  - **non-power-of-two (`3, 5, 6, 7, …`) — the samples move *whatever* the cell
    looks like.** `segments` never divides a power of two here, so the raw interior
    samples are not even vertices of the `N`-segment source polyline; the resample
    displaces them on a **symmetric** cell just as surely as on a skewed one. The
    `segments = 3` congruent three-edge fan below is exactly that case — a symmetric
    arc cell (`|midpoint − B_1| = |midpoint − B_3| = 0.92676`) whose emitted samples
    still sit ≈1900 quanta off the raw ones. **Do not gate this regime on skew.**
    (The one sample symmetry does pin is the *on-bisector central* one at even
    `segments` with `segments | N` — e.g. `k = 3` of `segments = 6` — which is fixed
    by mirror symmetry; every off-centre sample still moves.)

  The resample is **deterministic and strictly pinnable** in all three regimes —
  it is a fixed chord-length reparametrisation of a fixed polyline, with no free
  choice in it. (This is *not* the fill's **interior**-grid resample, which
  genuinely is Tier-2 — §8.5.5.7 separates the two. The earlier framing of the
  odd-`segments` arc samples as a "Tier-2 rounding a correct fill may do
  differently" was too weak: the boundary is pinned, and the seg = 3 samples below
  are reproduced exactly by the §8.2.2.1.1 rule.)

  Crucially, the resample governs only what is **emitted**. The coarse
  `(i, 0, 1)` control point the extraordinary-centre stencil consumes stays the
  **raw** 45° arc sample (§8.5.5.5(a), and the "the centre stencil consumes the
  *raw coarse* profile mids" paragraph of §8.5.5.5 — *not* (d), which is the
  interior-grid resample; and §8.9.5.3) — the arc chain feeds the centre raw and
  the rim resampled, exactly like the flank chains.

**Oracle-verified worked values — all at the default round profile
(`profile = 0.5`)** (`octagonal_bipyramid`, three beveled apex edges,
`offset = 0.2`, `midpoint = (−0.19194, −0.19194, 1.11243)`, `B_1 = (−0.19194,
0.46338, 0.45712)`, `B_3 = (0.46338, −0.19194, 0.45712)`), by fresh `bms_bevel`
vertex read-back. The positions below are **exponent-specific**: the same driver
at `profile ≥ 0.95` emits a different chain, worked in the
[square-sentinel law](#arc-square-sentinel) at the end of this subsection. Only the
frame (`B_1`, `B_3`, `midpoint`) and the *shape* of the rule are shared.

- **`segments = 4`** (power of two — exact): `s_1 = P(cos 67.5°, sin 67.5°) =
  (−0.14205, 0.21260, 0.65802)`, `s_2 = P(cos 45°, sin 45°) = (0, 0, 0.72856)`
  (the on-bisector bulge — **identical** to the seg = 2 bulge, confirming the 45°
  sample is segment-count-independent), `s_3 = (0.21260, −0.14205, 0.65802)` (the
  mirror of `s_1`). All three match the oracle to five digits.
- **`segments = 3`** (non-power-of-two — **the symmetric-cell counter-example**):
  this fan's arc cell is **symmetric** (`|midpoint − B_1| = |midpoint − B_3| =
  0.92676`), and the samples move anyway. The *raw* arc would place
  `s_1 = P(cos 60°, sin 60°) = (−0.10415, 0.13572, 0.69698)`; the resampled oracle
  lands `s_1 = (−0.09167, 0.13719, 0.68304)` (`s_2` its mirror `(0.13719, −0.09167,
  0.68304)`), a displacement of ≈ 0.019 world-units — **≈1900 quanta**, ~240× the
  §8.5.5.7 Tier-2 band. That displacement is the §8.2.2.1.1 chord-fraction resample
  read off the **4**-segment polyline (`N = next pow2 ≥ max(4, 3) = 4`, *not* six),
  it is **reproducible exactly** — not a free rounding — and it is the standing
  refutation of any "symmetric cells are exact" or "skew gates the resample" rule at
  non-power-of-two `segments`.

**Oracle-verified worked trace — the *asymmetric* (absorbed-leg) reflex fan at
`segments = 2`, where the arc resample is load-bearing** (still at the default
round profile, so "45°" below means the arc's diagonal sample at `r = 2`). Same fixture, but the
three beveled apex edges are `{0,1}`, `{0,3}`, `{0,4}` (leg `{0,2}` unbeveled and
absorbed into the convex sector; the 225° reflex sector absorbs legs 5–8), so the
arc's two ends sit at very different distances from the stored midpoint:

```text
B_1      = (-0.36871,  0.24371,  0.42679)      (arc end on the {0,4} flank)
B_3      = ( 0.16161, -0.08839,  0.69823)      (arc end on the {0,1} flank)
midpoint = (-0.03661, -0.08839,  0.89645)      (the sector's un-mitered meet-point)

cell legs:  |midpoint − B_1| = 0.664     |midpoint − B_3| = 0.280     (grossly skewed)
```

The raw 45° bulge — the value a "the arc is never resampled" reading emits — is

```text
   P(45°) = (-0.07582,  0.00888,  0.70083)          ← WRONG as an emitted vertex
```

[![Four chords run from B_1 through Q_1, Q_2 and Q_3 to B_3 as the angle decreases from 90° to 0°. The enlarged start of the third chord shows s_1 just to the right of Q_2.](../../assets/illustrations/arc-resample-light.webp)](../../assets/illustrations/arc-resample-light.webp)

*The five rings above mark the source points. The cross below marks the emitted
rim sample `s_1`, about 5.06% of the way from `Q_2` to `Q_3`. The ring at
`Q_2` in both views marks the raw 45° control point the cap centre uses.*

<details markdown>
<summary>Text diagram</summary>

Its chord fraction along `[B_1, P(45°), B_3]` is `f = 0.6443` (not `0.5` — the
skew). The 4-segment arc polyline, walked **from `B_1` in descending angle** (the
convention warning above — `P(90°) = B_1`, `P(0°) = B_3`), is

```text
   Q_0 = B_1        Q_1 = P(67.5°)    Q_2 = P(45°)    Q_3 = P(22.5°)    Q_4 = B_3
```

with normalised chord fractions `g = (0, 0.3416, 0.6334, 0.8485, 1)` — decreasing
chord lengths, as they must be when walking from the long-leg (`B_1`) end toward the
short-leg (`B_3`) one. `f = 0.6443` falls in the span `[Q_2, Q_3] = [P(45°),
P(22.5°)]` at sub-fraction `0.0506`, and the resample yields

```text
   s_1 = (-0.06892,  0.00524,  0.70273)             ← the oracle's emitted vertex
```

</details>

The raw bulge misses it by `0.00803` world-units — **≈ 803 position quanta**, ≈100×
the ≤8-quantum §8.5.5.7 Tier-2 band, so it is a hard A/B failure, not a rounding. The same
driver's `segments = 3` arc samples fall out of the identical rule
(`s_1 = (−0.17137, 0.07719, 0.63148)`, `s_2 = (0.02278, −0.04320, 0.72796)`,
against raw values `(−0.17610, 0.07766, 0.63506)` / `(0.01801, −0.04390, 0.73442)`).
Meanwhile the **raw** bulge `P(45°)` is still exactly what the cap centre consumes
as its coarse `(i, 0, 1)` control point (§8.9.5.3) — the two roles must not be
conflated. Both facts are pinned oracle-side by
`adj_cap_rim_mids_are_chord_fraction_resamples_including_the_arc_chain` and
`adj_cap_apex_is_the_extraordinary_centre_of_the_raw_coarse_mids`
(`bevel_adj_boundary_resample.rs`).

The two ends `B_1`, `B_3` are the seg-independent reposition values,
identical across `segments` (§8.9.2.3).

<a name="arc-square-sentinel"></a>

**The square sentinel at odd `segments` — the arc that is not an arc.** This is
the case where "the arc is a circle" fails hardest, so it is worked end-to-end.
Take `profile ≥ 0.95`, i.e. the `EXP_SQUARE` sentinel of §8.6.2 (remember that
`0.95`, `0.97`, `0.99` and `1.0` are **the same corner** — the gate is on
`profile`, not on `r`, so an implementation that keys on `profile == 1.0` misses
most of the band and will look correct on a spot-check at `1.0`).

*Step 1 — the raw chain.* §8.6.4's square closed form puts every sample on the two
**sides** of the cell, with the leg step `b` quoted there (`n = segments`,
`n2 = ⌊n/2⌋`):

```text
b = 2 / n                       (n even)     ==  1 / n2
  = 2 / (2·n2 + √2)             (n odd)      ==  1 / (n2 + √2/2)

raw_k = ( k · b , 1 )                        for k ≤ n2
      = ( 1 , (n − k) · b )                  for k > n2      // the u ↔ v mirror
```

At `n = 3`: `b = 0.585786`, giving
`(0, 1) → (0.585786, 1) → (1, 0.585786) → (1, 0)`. At `n = 5`: `b = 0.369398`.
The corner `(1, 1)` is a sample **iff `n` is even**; at odd `n` one chord
straddles it, and that straddling chord is the whole source of what follows.

*Step 2 — the source polyline.* `N = next power of two ≥ max(4, n)` is even, so the
source chain is the *whole* two-sided path `B_1 → midpoint → B_3` walked with
uniform steps, corner included. This is the fact that makes the square case
closed-form: **source and target both lie on that path**, so the chord-fraction
read-back of §8.2.2.1.1 degenerates to "walk the path by arc length", with no
dependence on `N` at all.

*Step 3 — the emitted chain.* Let `L_1 = |midpoint − B_1|` and
`L_3 = |midpoint − B_3|` be the cell's two legs in **world** space, and let `f_k`
be sample `k`'s normalised cumulative **3-D** chord length along the *raw target*
polyline (the one that cuts the corner). Then

```text
d_k = f_k · (L_1 + L_3)                       // arc length along B_1 → midpoint → B_3

emitted_k = (u, v) = ( d_k / L_1 , 1 )                       if d_k ≤ L_1
                   = ( 1 , (L_1 + L_3 − d_k) / L_3 )         otherwise
```

At **even** `n` the target polyline *is* the path (the corner is one of its
vertices), so `f_k = d_k/(L_1+L_3)` reproduces `raw_k` and the resample is the
identity — which is why even `segments` never showed this divergence. At **odd**
`n` the target's straddling chord cuts the corner, shortening the target polyline
relative to the path, so every `f_k` exceeds the raw sample's own path fraction
and the whole chain is pushed **outward, toward the corner**. On a symmetric cell
(`L_1 = L_3 = L`) this collapses to `u_k = 2·f_k`, and the two chord kinds are

```text
leg chord (3-D)        = b · L                          (n2 of them per side)
straddling chord (3-D) = (1 − n2·b) · ‖leg_1 − leg_3‖   with leg_1 = midpoint − B_1,
                       = (b·√2/2) · ‖leg_1 − leg_3‖          leg_3 = midpoint − B_3
```

so the included angle `∠(leg_1, leg_3)` — **not** just the leg lengths — decides the
answer. Two symmetric cells with different included angles emit different samples.
(`(1 − n2·b) = b·√2/2` is the odd-`n` identity behind §8.6.4's "one chord
straddles the corner": in the *2-D* cell the straddling chord is `√2` times its
per-axis extent, which is exactly what makes it equal to a leg chord **there**.
In world space the `√2` is replaced by `‖leg_1 − leg_3‖ / L`, and the equality breaks —
which is precisely why the resample moves anything.)

*Worked trace A — `octagonal_bipyramid`, apex edges `{0,1}/{0,2}/{0,3}`,
`offset = 0.2`, `spread = 0`, `miter_inner = SHARP`, `miter_outer = ARC`,
`profile ≥ 0.95`.* Same frame as the round trace above
(`B_1 = (−0.19194, 0.46338, 0.45712)`, `B_3 = (0.46338, −0.19194, 0.45712)`,
`midpoint = (−0.19194, −0.19194, 1.11243)`), cell legs `L_1 = L_3 = 0.92676`,
included angle **`60°`**, so `‖leg_1 − leg_3‖ = L`:

```text
n = 3:  b = 0.585786
        chords (3-D) = (0.585786, 0.414214, 0.585786)·L     total 1.585786·L
        f_1 = 0.369398        →  u_1 = 2·f_1 = 0.738797
        f_2 = 0.630602        →  v_2 = 0.738797   (mirror)

   s_1 = P(0.73880, 1)      = (-0.19194, -0.02077, 0.94126)     ← oracle
   s_2 = P(1, 0.73880)      = (-0.02077, -0.19194, 0.94126)     ← oracle

n = 5:  b = 0.369398
        f_1 = 0.212443, f_2 = 0.424886   →  u = 0.424886, 0.849772

   s_1 = P(0.42489, 1)      = (-0.19194,  0.18494, 0.73556)     ← oracle
   s_2 = P(0.84978, 1)      = (-0.19194, -0.09349, 1.01399)     ← oracle
   s_3, s_4  their u ↔ v mirrors
```

For contrast, the *raw* square samples are `u = 0.585786` (`n = 3`) and
`0.369398 / 0.738797` (`n = 5`), and the *circular* chain §8.9.5's old "always
circular" rule would emit is `(0.49776, 0.84699)` at `n = 3` — the value the round
trace above records as `s_1 = (−0.09167, 0.13719, 0.68304)`. All three are
different points, and pairwise far apart — in the per-component **max-norm** (the
norm the `10⁻⁵` position bucket of §9 is defined in) `raw square ↔ emitted square`
is ≈10 000 quanta, `raw square ↔ circular` ≈15 800, and `emitted square ↔
circular` ≈25 800; in the Euclidean norm the same three are ≈14 200, ≈19 600 and
≈31 900. Name the pair when quoting one of these — the three differ by more than a
factor of two, and the error an implementation actually makes depends on *which*
mistake it made (forcing the circle, or skipping the resample).

*Worked trace B — `single_face_reflex_junction`, apex edges `{0,1}/{0,2}/{0,3}`,
`offset = 0.2`, `spread = 0`, `miter_inner = SHARP`, `miter_outer = ARC`,
`profile ≥ 0.95`.* A **different re-stitch path** (a single reflex face absorbing
no unbeveled legs) and, decisively, a **different included angle**:

```text
B_1      = (-0.51500, 0.27005, 0.72995)
B_3      = ( 0.51500, 0.27005, 0.72995)
midpoint = ( 0.00000, -0.24495, 1.24495)      (the un-mitered §7.6.2 meet-point)

cell legs:  L_1 = L_3 = 0.89200      included angle 70.529°  (cos = 1/3)
            ‖leg_1 − leg_3‖ = 1.154700·L

n = 3:  chords = (0.585786, 0.478305, 0.585786)·L    total 1.649878·L
        f_1 = 0.355049   →  u_1 = 0.710098
   s_1 = P(0.71010, 1)  = (-0.14930, -0.09565, 1.09565)     ← oracle
   s_2 = P(1, 0.71010)  = ( 0.14930, -0.09565, 1.09565)     ← oracle

n = 5:  f_1 = 0.207620, f_2 = 0.415240  →  u = 0.415240, 0.830481
   s_1 = P(0.41524, 1)  = (-0.30115,  0.05620, 0.94380)     ← oracle
   s_2 = P(0.83048, 1)  = (-0.08730, -0.15765, 1.15765)     ← oracle
   s_3, s_4  their u ↔ v mirrors
```

Note `0.710098 ≠ 0.738797`: **the same `segments`, the same square exponent, the
same symmetric-cell property, and a different answer**, purely because the
included angle differs. A constant table of "square arc parameters per `segments`"
is therefore wrong; the chord fractions must be measured on the cell.

At **even** `segments` both fixtures emit the raw chain — at `n = 4` that is
`(0.5, 1) → (1, 1) → (1, 0.5)`, whose middle sample lands *on* `midpoint` — which
is why the even-`segments` arms of this row already agreed and the divergence is
odd-only.

> **Which grid fills the cap in this band — it is not the one the rest of §8.9
> assumes.** Everything above is about the **rim**: the boundvert ring and the
> chains spanning it. The cap's **interior** is a separate dispatch, and at the
> square sentinel it does *not* take the (a)–(e) fullness grid §8.9.5 and §8.9.8
> name. [(f.1) step 1](08-05-05-05e-parity-and-profile-variants.md#adj-dispatch) tests `r == EXP_SQUARE` **and**
> beveled-edge count `≥ 3` **and** `segments` **even** **and** not a custom
> profile — and every even-`segments` case worked in this subsection satisfies
> all four (both drivers are three-beveled-edge junctions, and an outer miter
> needs `s ≥ 3` in any case), so those caps are filled by §8.5.5.5**(f.5)**'s
> planar parallel-offset grid, seeded through its
> [arc/patch seed-input resolution](08-05-05-05e-parity-and-profile-variants.md#arc-patch-seed-inputs). The odd-`segments`
> cases fail step 1's parity clause and fall through to step 4's general grid,
> which is the one §8.9.5.3 describes. Two consequences:
>
> - **The rim conclusions are unaffected.** The ring and its chains are built
>   before any interior dispatch and (f.5) consumes them as given, so every
>   sample quoted above holds under either grid — which is why the law itself is
>   parity-general even though the fill under it is not.
> - **"The resample is the identity at even `segments`" is only half of why the
>   even arms never showed this divergence.** The other half is that the even
>   arms were building a *different interior* altogether. An implementor working
>   from this subsection alone, who builds a fullness-seeded interior for a
>   `profile ≥ 0.95`, `segments = 2` cap, gets the rim right and the interior
>   wrong — and the rim is all this subsection pins.

All of the above is pinned by
`outer_miter_arc_square_sentinel_walks_the_cell_corner_path` and
`outer_miter_arc_samples_track_the_user_profile_exponent`
(`bevel_miter_arc_profile.rs`).

## 8.9.5.2 Flanking cross-section chains at general `segments`

Every *non-reflex* ring edge of the outer-miter cap crosses a **beveled** edge and
carries that edge's ordinary cross-section chain (§8.2.2.1): `segments + 1` samples,
its two ends the ring boundverts. §8.9.2.2 pinned the single interior sample of the
reflex sector's two **flanking** beveled edges at `segments = 2`: because the
arc-end reposition (§8.9.2) slides `B_1` / `B_3` inward, the flanking cross-section
cell is **skewed** (its two legs have unequal length), so its interior sample is the
§8.2.2.1.1 chord-fraction resample of the doubled profile, *not* the naive 45° cell
point (the ~50-quanta B2 residual).

This generalises with no new mechanism: at general `segments` each flanking
cross-section carries `segments − 1` interior samples, and **each** is read off the
source polyline — the profile materialised at `N = next power of two ≥
max(4, segments)`, **not** at `2·segments` — at that sample's chord fraction of the
even-chord parametrisation. It is the §8.2.2.1.1 resample applied once per
interior index rather than once total. ("Off the source polyline" carries
§8.2.2.1.1 step 3's scope, as everywhere else: it is the `j*_rim = 0` reading
([scope note](08-02-02-01-profile-cell.md#step3-is-a-specialisation)), which is what every fixture in this
subsection is in — the flanking cells here are ordinary cross-sections whose
neighbours' source tables do not saturate, so the saturating branch is
unreachable here and is noted only so the phrase is not read as unconditional.)
(At `segments = 3` the source is the
**4**-segment profile, not a 6-segment one; at `segments = 5, 6, 7` it is the
8-segment profile; at `segments ∈ {4, 8, …}` there is no source-vs-target gap and no
resample at all.)

The non-flanking (interior-sector) beveled edges — e.g. the middle `A–R2` of a
three-edge fan — are **symmetric** equal-offset cells. That buys them exactness
**only where symmetry is the gate**: at `segments = 2` (and, vacuously, at the
power-of-two counts where nothing resamples). At `segments = 3, 5, 6, 7, …` their
interior samples are resampled and displaced just like everyone else's — symmetry
does not exempt a chain from part (i) of the gate (§8.2.2.1.1).

> **Apply the resample to *every* ring-edge chain of the cap — including the reflex
> `ARC` chain — and never gate it on chain *kind* or on skew alone.** The fill does
> not know or care what kind of chain a ring edge carries: it materialises each
> chain's own profile at the source resolution `N` and reads the target samples back
> by chord fraction (§8.2.2.1.1). Two failure modes, both real:
>
> - **Gating on chain kind.** Treating the arc (or a patch chord) as "internal,
>   therefore never resampled" is a bug: the arc cell of an **asymmetric**
>   (absorbed-leg) reflex fan is the most skewed cell in the whole cap (legs `0.664`
>   vs `0.280` on the §8.9.5.1 worked driver), and skipping its resample misplaces the
>   emitted bulge by ≈803 position quanta — far more than the ≈50-quanta flanking
>   cross-section residual this subsection was originally written about. It is
>   invisible on a *congruent* seg-2 reflex fan, whose arc cell is symmetric and
>   therefore resamples to the identity — which is exactly why the symmetric worked
>   examples never caught it.
> - **Gating on skew.** Skipping the resample for symmetric cells is correct **only
>   at `segments = 2`**. At any non-power-of-two `segments` a symmetric cell's interior
>   samples move too — §8.9.5.1's `segments = 3` congruent-fan arc (symmetric legs,
>   ≈1900 quanta of displacement) is the counter-example. A skew-gated implementation
>   reproduces every seg-2 driver and then fails the entire odd-`segments` family.

Applied unconditionally — at every `segments`, on every ring chain — the resample
returns each sample unchanged wherever the two-part gate says it should, and moves it
wherever the gate says it must. So it is always safe to run, and it needs neither a
chain-kind test nor a skew test: **just always run it.**
