# 8.6.4 The spacing rule: even chord length along the cross-section

Given the cross-section curve and a segment count, [S] must place `segments + 1`
points on it. The placement rule is **even chord spacing**: the `segments`
straight chords joining consecutive samples are made equal length. This
is what makes the rounded fillet look uniform; naively spacing by `u` would crowd
samples where the curve runs steep.

> **Even chord, *not* even arc — and the difference is load-bearing, not a
> rounding.** On a genuinely curved arc the two rules place different points, and
> every consequence this guide draws from the spacing rule depends on which one
> it is. Two in particular:
>
> - **Refinement consistency.** Every other sample of an equal-**arc** `2m`-chain
>   is trivially an equal-arc `m`-chain, on *any* curve. Equal **chords** have no
>   such property: they are refinement-consistent at exactly four exponents (line,
>   circle, square, square-in) and nowhere else. That is the entire content of
>   §8.5.5.5(c)'s [refinement-consistency table](08-05-05-00-general-grid.md#refinement-consistent-exponents)
>   and of the stride-vs-resample rule of §8.6.3.1(4).4. A reader who carries
>   "even arc" out of this section will conclude striding and resampling always
>   agree, and skip the stride rule.
> - **The square-in odd-`segments` chain.** Equal arc at `segments = 3` would put
>   three pieces of `2/3` on the two unit legs; equal chord shortens the leg steps
>   to `2 − √2` so the diagonal straddling chord matches them. See the
>   square/square-in bullet immediately below and §8.5.5.5(f.4a)'s `b`.
>
> "Equal chord approximates equal arc, and the approximation improves with
> `segments`" is true, and is *not* the rule. Do not implement the limit.

**The closed-form shortcuts (no iteration needed).** For the special exponents,
even-chord spacing has a known closed form and the iteration below is skipped:

- **Circle (`r = 2`).** Even chord is even *angle* (the circle is one of the four
  exponents where even chord and even arc coincide). Sample `k` at
  `θ_k = k · (π/2) / segments` gives `(u_k, v_k) = (sin θ_k, cos θ_k)`. This is
  exactly the §8.3.6 default; the general sampler must reduce to it at
  `profile = 0.5`.
- **Line (`r = 1`).** The chord *is* the curve, so even spacing is even linear
  interpolation: `(u_k, v_k) = (k/segments, 1 − k/segments)`.
- **Square (`r = ∞` sentinel) and square-in (`r = 0` sentinel).** The curve is
  two straight legs meeting at a corner; even spacing distributes points linearly
  along each leg, splitting the budget at the diagonal. (At odd `segments` one
  chord straddles the corner, and it enters the average as the
  [closing term](#closing-chord-term) of step 3 below — half the straddling
  chord — so that at convergence the straddling chord itself matches the leg
  chords in length. That is the *only* statement of the `√2` bookkeeping in this
  guide; everything here follows from it.) In closed form the leg step is
  §8.5.5.5(f.4a)'s

  ```text
     b = 2 / n                        (n even)
       = 2 / (2·⌊n/2⌋ + √2)           (n odd)
  ```

  — so at `n = 3` the step is `b = 2 − √2 = 0.585786`, **not** the equal-arc
  `2/3`. Quote `b`; do not re-derive by splitting the two legs evenly.

> **These four are also exactly the *refinement-consistent* exponents**, i.e. the
> only ones for which every other sample of the `2m`-chain is the `m`-chain. That
> is a separate and load-bearing fact: the [V-ADJ] fill's intermediate subdivision
> rounds read a **stride** of one densely-sampled chain rather than re-solving at
> each resolution, and the two only agree here. See §8.5.5.5(c)'s
> [refinement-consistency table](08-05-05-00-general-grid.md#refinement-consistent-exponents); do not
> generalise the coincidence to a curved `r`.

<a id="concave-working-curve"></a>

> **Before reading the solver: for `r < 1` it does not run on the curve you want.**
> A concave exponent leaves the start corner `(0, 1)` **vertically** and reaches the
> end corner `(1, 0)` **horizontally**, so the chord-advance bracket the solver
> relies on (§8.6.4 step 3, "the gradient stays between `−1` and `1`") is simply
> false there. The standard fix is to solve on the concave quadrant's reflection
> through the **anti-diagonal** `u + v = 1` — a curve on which the gradient *is*
> bounded — and map the finished chain back. That reflection is
>
> ```text
>    A(u, v) = (1 − v, 1 − u)             // reflection in the line u + v = 1
>    A ∘ A = identity                     // it is its own inverse
>    ‖A(p) − A(q)‖ = ‖p − q‖              // it is an ISOMETRY
> ```
>
> Two consequences, and the second is the one implementations get wrong:
>
> - Because `A` is an isometry, equal chords on the working curve are equal chords
>   on the real one. Solving on the reflection is *exactly* equivalent — it is a
>   **change of variables**, not an approximation. (It buys a *geometric*
>   property — a bounded gradient — and nothing else; in particular it is **not**
>   a numerically better way to evaluate the same curve. §8.6.1's
>   [near-miss blockquote](08-06-00-profile-sampling.md#not-a-branch) takes that misreading apart.)
> - Because `A` is a **change of coordinates**, every sample the solver produces is
>   expressed in *working* coordinates and **must be pushed back through `A`**
>   before it is emitted. This is the whole content of step 5 below, and skipping
>   it is not a small error: it emits a *convex* chain bulging toward `(1, 1)`
>   where the profile is a *concave notch*, i.e. the wrong shape, not a
>   mis-spaced version of the right one. The
>   [worked concave chain](#concave-worked-chain) below makes the failure legible,
>   and [the fingerprint that follows from it](#concave-unmap-fingerprint) says
>   exactly which `segments` counts can and cannot see it (answer: all of them
>   except `segments = 1`).
>
> **The un-map is across the anti-diagonal `u + v = 1` — not across `u = v`, and
> not "complement both coordinates".** Reflecting a working-coordinate sample
> across `u = v` (i.e. swapping its two components) leaves it off the
> superellipse entirely. Complementing both coordinates, `(u, v) ↦ (1 − u, 1 − v)`,
> *does* land on the superellipse — it is the centre point reflection, which
> carries the working curve to the same set `A` does — but it **reverses the
> chain end-for-end**, emitting the right samples from the wrong corner. Only `A`
> is both on-curve and order-preserving; §8.6.1's
> [near-miss blockquote](08-06-00-profile-sampling.md#not-a-branch) takes the three maps apart.

**The general iterative solver.** For any other `r`, there is no closed form for
equal-**chord** parametrisation, so the samples are placed by iteration. The
shape is a fixed-point chord-equalisation, exploiting the curve's symmetry about
`u = v` so only **half** the chain is solved and the rest mirrored. Every step
below is stated in **working coordinates**: for `r > 1` those are the real
coordinates; for `r < 1` they are the anti-diagonal reflection of the blockquote
above, and step 5 converts back.

```text
   working_v(u, r):                             // "the curve the solver walks"
       r > 1  :   superellipse_v(u, r)          // the superellipse itself
       r < 1  :   1 − superellipse_v(1 − u, r)  // A applied to it: a DIFFERENT curve
       r == 1 :   unreachable                   // the line shortcut above already
                                                // returned; A is the identity on a
                                                // straight chord anyway, so either
                                                // arm would be harmless here
```

`working_v` and `superellipse_v` (§8.6.1) are **two functions, not two spellings
of one** — for `r < 1` they trace different curves, and only `superellipse_v` is
the profile. §8.6.1's [near-miss blockquote](08-06-00-profile-sampling.md#not-a-branch) is the standing
warning; the rule of thumb for reading the steps below is that **every** curve
evaluation inside the solver is `working_v`, and `superellipse_v` reappears only
after step 5 has un-mapped.

1. **Reduce by symmetry.** The working quadrant is symmetric across `u = v`. Let
   `m` be the point where the **working** curve crosses that diagonal:

   ```text
      r > 1:   m = (1/2)^(1/r)               // and this is also the real curve's
                                             // diagonal crossing
      r < 1:   m = 1 − (1/2)^(1/r)           // the WORKING curve's crossing;
                                             // A sends it to the real one, which
                                             // is (1/2)^(1/r) — the same formula,
                                             // because A fixes the u = v diagonal
                                             // setwise
   ```

   In both cases the *emitted* diagonal sample lands at `(1/2)^(1/r)` — which for
   the `profile → r` map of §8.6.2 is exactly `√profile`, a useful self-check
   (`profile = 0.25 → 0.5`, `0.5 → 0.70711`, `0.1 → 0.31623`). That identity is
   scoped to this solver, which only ever runs on an **unsnapped** exponent;
   §8.6.5's second reading rule is the standing warning against carrying
   `√profile` into the snapped bands, where the sentinel's diagonal sample is
   `(1, 1)` or `(0, 0)` instead. Solve only the
   half from the start corner to the diagonal — indices `0 … last_solved`, where

   ```text
      last_solved = ⌈segments / 2⌉ − 1       // equivalently ⌊(segments+1)/2⌋ − 1
   ```

   — then reflect to fill the second half:
   `(u_{segments−i}, v_{segments−i}) = (v_i, u_i)`. For even `segments` the
   diagonal point `(m, m)` is itself the central sample; for odd `segments` the
   central *chord* straddles the diagonal and no sample sits exactly on it.

   **Get `last_solved` right at even `segments`.** The bound stops **one short
   of** the diagonal sample, because at even `segments` index `segments/2` *is*
   `(m, m)`, which is supplied in closed form and never solved for.
   `⌈segments/2⌉ − 1` does that at both parities; the tempting
   `⌈(segments+1)/2⌉ − 1` agrees at odd `segments` and is **one too many** at
   every even one — it hands the solver the diagonal sample as an unknown and
   then asks step 3 for a closing term measured from `(m, m)` to `(m, m)`, a
   zero-length chord that drags `target_chord` down and mis-spaces the whole
   chain. Read off:

   ```text
      segments   last_solved   solved indices     supplied in closed form
         2            0         {0}               index 1 = (m, m)
         3            1         {0, 1}            — (no diagonal sample)
         4            1         {0, 1}            index 2 = (m, m)
         5            2         {0, 1, 2}         — (no diagonal sample)
         6            2         {0, 1, 2}         index 3 = (m, m)
   ```

   (Index `0` is the pinned start corner, so the iteration below actually moves
   indices `1 … last_solved`; at `segments = 2` there is nothing to move and the
   chain is closed-form.)

2. **Initial guess.** Seed the half-chain with **linear spacing in `u`** over
   `[0, m]`: `u_i = i · (2m / segments)` for `i = 0 … last_solved`, and
   `v_i = working_v(u_i, r)` — the **working** curve, not `superellipse_v`. This
   is a deliberately cheap start; the iteration corrects the crowding.

3. **Equalisation step.** Repeat until converged:
   - Measure the chord lengths `d_i = ‖(u_{i+1}, v_{i+1}) − (u_i, v_i)‖` for
     `i = 0 … last_solved − 1`, then add the **closing term** that ties the last
     solved sample to the diagonal.

     <a id="closing-chord-term"></a>

     **The closing term, stated once — take the formula, not a prose
     paraphrase.** Write `(u_L, v_L)` for the last solved sample
     (`L = last_solved`, and `v_L > u_L` because the solved half stops before the
     diagonal). Then

     [![Four segments give a closing chord from L to (m, m). Three give a span from L to the midpoint between L and its mirror.](../../assets/illustrations/bevel-closing-chord-light.webp)](../../assets/illustrations/bevel-closing-chord-light.webp)

     *The heavy line measures the closing term for four segments above
     and three below. Both views show the same part of the working curve
     at `r = 8`, with `u` to the right and `v` up. The first measurement
     uses the initial guess with linear spacing in `u` and `L = 1`.
     Crosses mark samples.
     The ring marks the perpendicular foot on `u = v`, halfway from L
     to its mirror and off the curve.*

     <details markdown>
     <summary>Text diagram</summary>

     ```text
        closing = ‖(m, m) − (u_L, v_L)‖         // segments EVEN
        closing = (v_L − u_L) / √2              // segments ODD
     ```

     </details>

     and the odd arm is exactly **half of the straddling chord**: the chord that
     crosses the diagonal runs from `(u_L, v_L)` to its mirror `(v_L, u_L)`, so
     its full length is `√2·(v_L − u_L)` and half of that is `(v_L − u_L)/√2`.
     Equivalently — and this is the reading to carry, because it needs no
     bookkeeping about which half is which — **the odd closing term is the
     perpendicular distance from the last solved sample to the `u = v`
     diagonal**, `|v_L − u_L| / √2`. The even arm needs no such halving: `(m, m)`
     is a real sample, so the whole chord to it is counted.

     > **The `√2` factor divides; it does not multiply a half-chord.** "A
     > `√2/2`-weighted half-chord" is ambiguous and the wrong reading costs real
     > position: `√2/2` **is** the halving, so applying it *to* a half-chord
     > halves twice over and yields `(v_L − u_L)/2` — a `√2/2` under-count of
     > the closing term that mis-spaces the entire chain. At `profile = 0.1,
     > segments = 3` the correct rule emits interior sample
     > `(0.15711, 0.51655)`; the double-halved reading emits `(0.12505, 0.57146)`
     > — `0.055` cell units apart **in the per-component max-norm** (the norm the
     > `10⁻⁵` position bucket of §9 is itself defined in), ≈ `0.014` world at
     > `offset = 0.25`, ≈ **1400 position quanta**. *(Declare the norm when
     > quoting this: the Euclidean separation of the same two points is `0.0636`
     > cell ≈ 1590 quanta. Both are far above the bucket; the max-norm figure is
     > the one the A/B comparison actually applies.)* Every other statement of
     > this rule in the guide
     > (§8.6.4's square/square-in shortcut, §8.6.4's odd-ceiling derivation,
     > §8.6.5, §8.5.5.5(c)'s refinement table, §8.5.5.5(f.4a)'s `b`) is a
     > **citation of this formula**, not an independent rule.

   - Form the **target chord length** `target_chord` = (sum of the `d_i` plus the
     closing term) / (number of chords on the half, counting the odd closing term
     as a **half** chord — i.e. divide by `last_solved + 1` for even `segments`
     and by `last_solved + 1/2` for odd). At convergence this makes the odd
     straddling chord itself equal `target_chord`, which is precisely the
     condition the square-in closed form `b` of §8.5.5.5(f.4a) solves in one
     line.
   - **Re-walk the curve** from the start corner, placing each next sample at the
     point exactly `target_chord` of chord-distance from the previous one along
     the curve. Each such "advance by a fixed chord from a known point" is itself
     a small 1-D root-find: find `u_{i+1} > u_i` with
     `‖(u_{i+1}, working_v(u_{i+1}, r)) − (u_i, v_i)‖ = target_chord`. Because the
     **working** curve's gradient stays between `−1` and `1` on the solved half
     (this is exactly what the `r < 1` change of coordinates buys, and it is false
     for `superellipse_v` there), `u_{i+1}`
     lies in a tight bracket `[u_i + (√2/2)·target_chord, u_i + target_chord]`,
     and a **bracketed false-position (regula-falsi / Illinois) search** converges
     in a handful of steps to a tight tolerance.

4. **Stopping rule — the cap is 10 sweeps, and the early exit never fires
   (at `segments ≥ 3`).** The equalisation is bounded by a hard cap of **10**
   sweeps. There is *also* a convergence test in front of it — track the
   sweep's minimum and maximum chord length and stop as soon as both sit
   within `~1e-7` of `target_chord` — but as the operator applies it the
   **lower-side comparison has its sense reversed**: it asks the *minimum*
   chord to exceed the average by the tolerance, which cannot happen, so the
   test never passes and all 10 sweeps always run. (At `segments = 2`,
   `last_solved = 0`: there are no chords to measure and nothing to move, so
   the question is vacuous — see step 1's table.)

   **Mind the asymmetry in what the test compares.** The min/max spread is taken
   over the **interior** chords `d_0 … d_{last_solved−1}` only, while
   `target_chord` is the average that **includes** the closing term. Folding the
   closing term into the spread as well is *not* a harmless tidy-up: on the odd
   arm it re-introduces the very quantity the average is balancing against, and
   the test degenerates to never-passing for a second, different reason. The
   non-trivial content of the test is exactly that asymmetry.

   **Do not reproduce the reversal; do quote the cap — and do not substitute a
   fixed count below it.** A *correctly*-signed early exit is observationally
   identical to always-10: swept over `profile ∈ [5e-4, 0.9495]` ×
   `segments ∈ {2, 3, 4, 5, 6, 7, 8, 12, 16, 32}`, converge-and-stop (tolerance
   `1e-7`) and a flat 10 sweeps differ by at most `1.5e-6` cell units — at
   `offset = 0.25` that is `~4e-7` world, about `0.04` of the `10⁻⁵` position
   quantum of §9, so no canonical form can see it. An implementation may
   therefore early-exit on a genuinely converged spread, run a fixed 10, or do
   both.

   **What it must not do is cap at any fixed count below 10.** No small fixed
   budget is safe, and the counterexamples are at *odd* `segments`, where
   `last_solved` is smaller and the sweep converges markedly slower. At
   `profile = 0.949` (`r ≈ 26.483`, legal — just under §8.6.2's `≥ 0.95` square
   snap) and `segments = 5`, stopping at **3** sweeps is `5.19e-4` cell units
   from converged — ≈ **13 position quanta**, a hard A/B failure — and `segments = 7`
   is comparable; stopping at **2** is ≈ 55 quanta. Convergence, not a sweep
   count, is the stopping condition; 10 is the ceiling on it, not a substitute
   for it.

5. **Fill the mirrored half, then (for `r < 1`) return to real coordinates.**
   Fill the second half by the `u = v` reflection of step 1 — this is *within*
   working coordinates and applies at every `r`. Then, **and only when the solve
   ran on the `r < 1` working curve**, push the whole chain back through the
   anti-diagonal reflection of the blockquote above:

   ```text
      for every k:   (u_k, v_k) := (1 − v_k, 1 − u_k)
   ```

   Note the order: the `u = v` half-fill happens **first**, on working
   coordinates; the `A` un-map is applied **last**, to all `segments + 1`
   samples at once. `A` fixes both corners (`(0,1) ↦ (0,1)`, `(1,0) ↦ (1,0)`) and
   preserves index order, so nothing needs re-sorting.

The output is the full `(u_0, v_0) … (u_segments, v_segments)` chain, ends pinned
to the ring corners, interior evenly chord-spaced. It feeds §8.2.2.1's
`cell_to_3d` + projection with no further work.

<a id="working-curve-scope"></a>

> **Scope of the working curve: it is local to this solver, and nothing outside it
> ever sees working coordinates.** The question this blockquote answers is the one an
> implementor asks *after* getting the chain right — "when some other part of the
> operator wants a point on the concave cross-section, does it work on `working_v` and
> un-map, or on `superellipse_v` directly?" — and the answer is unconditional:
>
> ```text
>    working_v  exists from step 1 through the un-map at the END of step 5,
>               and nowhere else in the operator.
>    Every consumer, without exception, sees real (u, v) on  u^r + v^r = 1.
> ```
>
> **Both ends of that range are easy to get wrong by one, and each mistake has a
> victim.** At the front, **step 1 is already inside**: its diagonal crossing
> `m = 1 − (1/2)^(1/r)` for `r < 1` is the *working* curve's crossing, annotated as
> such there, and a reader who starts the scope at step 2 will take that `m` for a real
> coordinate — it is not, and step 1 says so in the same breath by giving the emitted
> value `(1/2)^(1/r)`. At the back, **the un-map is the last thing step 5 does, not
> something that happens before it**: step 5's first half, the `u = v` mirror fill, is
> explicitly performed *within* working coordinates, and only then is `A` applied to all
> `segments + 1` samples at once. Ending the scope at step 4 therefore claims working
> coordinates are already gone at the exact moment step 5 is still filling samples in
> within them.
>
> The reason is that `A` buys exactly one thing — a bounded gradient for the *chord
> advance* of step 3 — and only a routine that walks the curve by chord length needs
> it. Concretely, for the two kinds of consumer this guide has:
>
> - **Chain consumers** (the five families listed under "[S] produces the *raw* chain"
>   below, plus §8.2.2.1.1's boundary resample) read the **emitted** chain, i.e. the
>   post-step-5 one. They cannot see working coordinates even in principle; step 5 has
>   already run.
> - **Point-query consumers** — §8.5.5.5[(f.2)](08-05-05-05e-parity-and-profile-variants.md#superellipsoid-snap)'s surface snap
>   and the §8.5.5.5[(f.6)](08-05-05-05f6-pipe.md#pipe-replant-curve) pipe replant that calls it — **never
>   call this solver at all**. They ask "given this point, which point of the
>   cross-section does it resolve to?", and every branch of (f.2) answers that from the
>   curve's own *description* rather than from a parametrisation of it: branch R by
>   normalising in the `r`-norm, branch C by normalising in the 2-norm, and branch S —
>   the square sentinel, whose **only** caller is the (f.6) replant — by an axis snap in
>   the clamped unit square, which is **not a norm at all**. What matters here is the
>   property they share: no chord walk, hence no gradient to bound, hence nothing for
>   `A` to buy. Applying `A` in any of them would simply place the result on the wrong
>   curve — the anti-diagonal mirror, which for `r < 1` bulges *outside* the chord
>   `u + v = 1` where the profile is a notch *inside* it.
>
> So: `working_v` never appears outside step 1 – step 5's un-map, and `superellipse_v`
> is the only curve any other section of this guide means when it says "the profile
> curve".
> §8.6.1's [near-miss blockquote](08-06-00-profile-sampling.md#not-a-branch) makes the same point from the
> algebraic side; this one is the *scope* statement, which is what a downstream reader
> needs.
>
> **Corollary, because the threshold is shared and the mechanisms are not.** `r < 1`
> is also the predicate for §8.3.0.1's **leg-vert `√2` slide** at a terminal — on the
> *superellipse* branch. (§8.3.0.1's rule has a second arm this solver has no
> counterpart for: a **custom** `profile_type` takes the `√2` unconditionally and
> has no `r` at all, so the two predicates coincide on one branch and not on the
> other.) Via that slide, the threshold is also the predicate for the only
> **profile-keyed** route to §4.1's slide clamp — §4.3's `WIDTH` / `DEPTH`
> re-measurement is a second, profile-blind route that this threshold says nothing
> about. All of that is a *coincidence
> of threshold*, not a consequence of the working curve: the `√2` slide moves a
> boundvert on an unbeveled **leg**, an edge no profile chain ever touches, and it
> would still fire if this solver did not exist. When a concave-profile bevel is seen
> to displace only leg verts — exactly one per terminal at disk valence 4, two at
> valence 5, `n − 3` in general — with the chain itself
> unchanged, the cause is §8.3.0.1 + §4.1 and **not** anything in §8.6.4. Look for a
> working-curve fault only in the chain's *interior samples*, per the worked chain
> below.

<a id="concave-worked-chain"></a>

**Worked concave chain — the falsifiable number.**

[![Reflection moves samples 1, 2 and 3 down and left to form the notch. Samples 0 and 4 stay fixed.](../../assets/illustrations/bevel-concave-chain-light.webp)](../../assets/illustrations/bevel-concave-chain-light.webp)

*At `profile = 0.1` and four segments, Before shows the working
chain (work, second table). Step 5 reflects it across `u + v = 1`
to give the emitted chain in After (out, first table). The corners
stay fixed. Of the three interior samples, index 2 moves farthest.
The larger dots mark its two positions.*

<details markdown>
<summary>Text diagram</summary>

At `profile = 0.1`
(`r = 2·ln 2 / ln 10 = 0.602060…`, comfortably inside the concave band) and
`segments = 4`, the emitted chain is

```text
   k      (u_k, v_k)                 check:  u^r + v^r
   0      (0.00000, 1.00000)                 1        (corner, pinned)
   1      (0.09565, 0.62923)                 1.00000
   2      (0.31623, 0.31623)                 1.00000   = (√0.1, √0.1), step 1
   3      (0.62923, 0.09565)                 1.00000
   4      (1.00000, 0.00000)                 1        (corner, pinned)
```

and the chain an implementation that omits step 5's un-map emits instead is

```text
   k      (u_k, v_k)                         u^r + v^r    relation to the row above
   1      (0.37077, 0.90435)                 1.4915       = A(0.09565, 0.62923)
   2      (0.68377, 0.68377)                 1.5909       = A(0.31623, 0.31623)
   3      (0.90435, 0.37077)                 1.4915       = A(0.62923, 0.09565)
```

— the *exact* anti-diagonal images of the correct samples, and off the
superellipse by half its own scale. **Three** interior samples move, not two: the
table above is the whole interior of the chain.

</details>

<a id="concave-unmap-fingerprint"></a>

**Which samples survive the mistake — and the fingerprint that follows.** Work it
out from `A` rather than from intuition, because the intuitive answer ("the
diagonal sample is symmetric, so it must be fixed") is wrong and expensive.
Subtract:

```text
   A(u, v) − (u, v)  =  ( (1 − v) − u ,  (1 − u) − v )  =  (1 − u − v) · (1, 1)
```

Three facts drop straight out:

- **`A`'s fixed points are exactly the line `u + v = 1`** — the chord joining the
  two ring corners. Nothing else is fixed, and in particular the `u = v` diagonal
  is *not* pointwise fixed; `A` maps it to itself as a set (step 1's note) while
  moving every point of it except `(1/2, 1/2)`.
- **The displacement is always along `(1, 1)`**, with per-component magnitude
  `|1 − u − v|` and length `√2·|1 − u − v|`. So a sample moves in proportion to
  **how deep below the chord it sits**.
- **A concave profile has no interior sample on that chord.** For `r < 1` the
  quadrant dips strictly inside `u + v = 1`, touching it only at the two corners.

Therefore the only chain samples a missing un-map leaves alone are `k = 0` and
`k = segments` — and those are pinned corners that no solver was going to move
anyway. **Every interior sample moves, at every `segments`.**

The diagonal sample is not the blind spot; it is the **worst** sample. It is the
deepest point of the notch, so it has the largest `|1 − u − v|` in the chain. At
even `segments` it lands at `(√profile, √profile)` (step 1), giving the closed
form

```text
   deepest sample:   1 − u − v = 1 − 2·√profile
                     per-component displacement = 1 − 2·√profile      (cell units)
                     length of displacement     = √2·(1 − 2·√profile) (cell units)
```

which at `profile = 0.1` is `0.36754` per component / `0.51979` in length —
against `0.27512` / `0.38908` for `k = 1`. The sample the old reading called
untouched moves **a third further** than the ones it called moved.

> **The fingerprint, corrected.** A missing step 5 is invisible **only at
> `segments = 1`**, where the chain is the two pinned corners and has no interior
> at all, and is wrong at **every `segments ≥ 2`**. So: a concave profile that is
> exact at `segments = 1` and wrong from `segments = 2` up has a missing un-map,
> not a mis-tuned solver. (An earlier revision of this guide claimed the mistake
> was also invisible at `segments = 2`; it is the reverse — `segments = 2` is the
> *sharpest* single test, because its lone interior sample is the diagonal one
> and therefore the worst-displaced sample the chain can carry. The closed forms
> make it a one-line check: correct is `(√profile, √profile)`, a missing un-map
> emits `(1 − √profile, 1 − √profile)`.)

**Magnitude.** The error vanishes continuously as `r → 1` from below (i.e. as
`profile → 0.25`) and grows **monotonically toward a finite ceiling** as
`r → 0` — it does not diverge. The absolute ceiling is one cell unit per
component, `√2` cell units in length: that is the **cell diagonal**, and a
reflection cannot move a point of the unit cell further than that. At even
`segments` the ceiling is attained in the limit — `1 − 2·√profile → 1` as
`profile → 0`, because the diagonal sample slides all the way into the
square-in corner. At odd `segments` no sample reaches that corner, so the
saturation level is lower and parity-dependent. **Read the odd ceiling off the
square-in closed forms already stated — do not re-derive it by splitting the
arc evenly.** At `segments = 3` the limiting curve is the two unit legs of the
square-in sentinel, and its chain is *not* three equal-arc thirds: the chord
that straddles the notch corner runs diagonally, so equal *chords* demand a
shorter leg step. That follows from step 3's
[closing term](#closing-chord-term) and nothing else, and §8.5.5.5(f.4a) states
the resulting step in closed form: `b = 2 / (2·⌊n/2⌋ + √2)`, which at `n = 3` is
`2 − √2 = √2/(1 + √2) = 0.585786`. So the two central samples sit
`1 − b = √2 − 1 ≈ 0.414214` from the notch corner along their legs, giving

```text
   odd segments = 3 limit:   1 − u − v  →  2 − √2  ≈  0.585786
                             ceiling    =  0.25 · (2 − √2)  =  0.146447
```

— which the table below shows directly: `0.05 → 0.116165` and
`0.02 → 0.137541` are `79%` and `94%` of the way to `0.146447`, and continuing
the same driver past the printed columns reaches it (`profile = 1e-3 →
0.146401`, `1e-6 → 0.146447`).

(The equal-*arc* answer — three arc pieces of `2/3`, samples `1/3` along each
leg, `1 − u − v → 2/3` and a ceiling of `0.166667` — is a tempting shortcut and
is **wrong**: it puts leg chords of `2/3` against a straddling chord of
`√2·(2/3) = 0.9428`. An earlier revision of this guide printed those numbers.
They are the clearest available illustration that the spacing rule is even
**chord**, not even arc; see §8.6.4's title and the (4).4 discussion.)

Driver for the table below, stated in full so it is reproducible: an **isolated
cube-edge bevel** (`Fixture::cube`, one edge, `affect = EDGES`,
`vmesh_method = ADJ`, `offset = 0.25`, `segments = 3`). The quantity is the
**worst emitted terminal cross-section vertex**, measured as the **per-component
(max-norm)** world displacement `0.25 · |1 − u − v|`; one cell unit is `0.25`
world at this offset. Multiply by `√2` for the Euclidean distance, and see the
closed form above for the even-`segments` worst case (which is larger, because
even counts put a sample on the deepest point).

```text
   profile    0.2499    0.24      0.22      0.20      0.15      0.10      0.05      0.02
   world     0.000046  0.004637  0.014199  0.024169  0.051125  0.081585  0.116165  0.137541
```

**These eight columns are *measured*, not pinned** — as are the two extra
`profile = 1e-3 / 1e-6` readings quoted above them. No test asserts any of them,
and `segments = 3` — the table's own configuration — is not a configuration any
pin runs. What *is* pinned is the un-map itself, at `segments ∈ {4, 2, 1}`
(`profile = 0.1`), by
`profile_sampler_concave_exponent_chain_lies_on_the_true_superellipse`: the
`segments = 4` arm asserts the whole worked chain above, the `segments = 2` arm
asserts the closed-form diagonal sample and its worst-case displacement, and the
`segments = 1` arm is the contrast case at which the mistake is unobservable.
Treat the table as a magnitude guide for triage and the closed forms as the
falsifiable content.

**Every consumer of the raw chain inherits this**, not just the [V-ADJ] cap: the
`segments ≥ 2` edge-bevel strip cross-sections read the chain verbatim (see "[S]
produces the *raw* chain" below), so a missing un-map is a **plain edge-bevel**
divergence as much as a cap one — which is why the pin below is *not* named for
the cap. Pinned by
`profile_sampler_concave_exponent_chain_lies_on_the_true_superellipse`.

**[S] produces the *raw* chain — it is not always the emitted one.** This sampler
is the profile's ground truth, and **five** families of chain consume its output
verbatim — the §8.3.0.2 poly-filled terminal, the §8.3.0.3 two-sector weld, the
§8.3 cutoff fill, the §7.6 single-segment strip and the §8.2.2.1 terminal far-end
cross-section (row 6 of §8.6.3.1(4).4's per-consumer table is the canonical list;
§8.2.2.1.1's **Scope** blockquote is the same list stated as a scope). The
**[V-ADJ] round-over
fill does not**: it re-reads each ring-edge chain's samples off the *same* profile
materialised at a finer (power-of-two) resolution, by chord fraction — the boundary
resample of **§8.2.2.1.1**. So an implementor working from §8.6 alone will place
the strip cross-sections correctly and still emit the [V-ADJ] cap's rim in the
wrong bucket at `segments = 2` (skewed cells) and at every non-power-of-two
`segments` (all cells). Read §8.2.2.1.1 before emitting a [V-ADJ] boundary vertex;
the raw chain here is what feeds the fill's *coarse control net*, not what it
writes out.

**Reduction to the §8.3.6 default.** At `profile = 0.5` the exponent snaps to
`r = 2`, the circle shortcut fires, and the chain is `(sin θ_k, cos θ_k)` at
`θ_k = k·(π/2)/segments` — *exactly* §8.3.6. So the general sampler is a strict
superset: the circular default is one branch of the shortcut table, and the
iterative solver never runs for it.

## 8.6.5 Even/odd `segments` interaction

The chord-equalisation above already absorbs the even/odd `segments` split *for
the chain itself* — even `segments` puts a sample exactly on the `u = v`
diagonal, at `((1/2)^(1/r), (1/2)^(1/r))`; odd `segments` straddles the diagonal
and emits no diagonal sample, the straddling chord entering the solve through
§8.6.4 step 3's [closing term](#closing-chord-term) (the one normative statement
of that `√2` bookkeeping — do not restate it as a weighting). That parity is
local to the cross-section spacing and is fully handled in §8.6.4.

Two reading rules for the diagonal sample, both easy to get wrong:

- **Quote the *emitted* coordinates, not §8.6.4 step 1's `m`.** `m` is the
  *working*-curve crossing, and for `r < 1` it is `1 − (1/2)^(1/r)`, a different
  number; the emitted sample is `(1/2)^(1/r)` at every `r`. The two agree
  exactly when `r ≥ 1` — including `r = 1`, where `1 − (1/2)^1 = (1/2)^1`.
- **`(1/2)^(1/r) = √profile` only on §8.6.2's *unsnapped* branch.** The identity
  is a restatement of the `profile → r` map, so it holds only where that map is
  in force. §8.6.2's [`#exponent-snap`](08-06-00-profile-sampling.md#exponent-snap) diverts whole bands to
  sentinels, and on those bands the diagonal sample is the sentinel's, not
  `√profile`: every `profile ≥ 0.95` snaps to the **square**, whose even-
  `segments` diagonal sample is the cell corner `(1, 1)` — against
  `(√0.95, √0.95) = (0.97468, 0.97468)` at the band's low end, a gap of
  `0.0253` cell units ≈ **630 position quanta** at `offset = 0.25`. Likewise
  `profile = 0` snaps to square-in (diagonal sample `(0, 0)`) and the
  `profile ≈ 0.25` window snaps to the line. So: `√profile` is a **self-check
  for the iterative solver** (§8.6.4 step 1 states it inside that scope, which
  is why its version needs no caveat), never a closed form to emit unchecked.

The *separate* even/odd question — whether the corner **patch interior** carries
a central cap vertex (even) or a central n-gon / straddle (odd) — is **not** a
profile-sampling concern. It is the ring/cap parity already covered in §8.2.3 and
the [V-ADJ] centre rules (§8.5.5.4 / §8.5.5.5(e)); the profile chain is parity-independent in
*count* (always `segments + 1` points per sector) regardless of how the interior
fill resolves its centre. Do not re-derive that here — §8.2.3 owns it. The only
parity [S] itself sees is the diagonal-sample split of §8.6.4, which is a
spacing detail, not a topology one.
