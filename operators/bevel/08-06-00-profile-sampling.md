# 8.6 [S] Profile sampling — the general cross-section and sampler

This section distils the full **[S] profile-sampling stage**: the cross-section
*shape* a multi-segment bevel rounds toward, and the rule that places the
`segments + 1` chain points along it. §8.3.6 already pinned the **circular
default** (`profile = 0.5`) as a one-line closed form; this section is the
general case that reduces to that default exactly. Everything here produces, for
each sample index `k`, a **cell coordinate** `(u_k, v_k)` in the unit `(u, v)`
profile cell of §8.2.2.1 — it never places 3-D points directly. The cell-to-3-D
map, the mid-plane, and the edge-direction projection of §8.2.2.1 consume those
`(u_k, v_k)` pairs unchanged, so this stage is purely the *2-D cross-section* and
its *parameter spacing*.

The output contract is exactly that of §8.2.2.1's chain: a list
`(u_0, v_0) … (u_segments, v_segments)` with the two ends pinned to the cell's
ring corners,

```text
   (u_0, v_0)        = (0, 1)        // the start ring boundvert, cell corner (0,1)
   (u_segments, v_segments) = (1, 0) // the end ring boundvert, cell corner (1,0)
```

and the `segments − 1` interior samples spread along the cross-section curve in
between. The whole of [S] is "fill in those interior `(u_k, v_k)`".

## 8.6.1 The cross-section curve: the superellipse family

For the analytic profile type (`profile_type == SUPERELLIPSE`), the cross-section
is one quadrant of a **superellipse** in the cell's `(u, v)` coordinates,
`u^r + v^r = 1`, `u, v ∈ [0, 1]`,
with a single shape exponent `r > 0`. The curve runs from `(0, 1)` (the start
corner) to `(1, 0)` (the end corner), bulging toward the `(1, 1)` corner — the
`mid` bulge control point of §8.2.2.1 — by an amount the exponent sets:

- `r = 2` — a quarter **circle**. The familiar rounded fillet; the §8.3.6
  default.
- `r = 1` — the straight **chord** `u + v = 1` from `(0,1)` to `(1,0)`. A flat
  chamfer: no bulge at all.
- `r → ∞` — pushes the curve out to the **square** corner: it hugs the two cell
  edges and turns sharply at `(1, 1)`. A near-square (hard) profile.
- `r → 0` — pulls the curve in to the opposite **square-in** corner: it collapses
  toward the `(0, 0)` origin, a concave inward notch.
- intermediate `r` between `1` and `2` (resp. `2` and large) gives the smooth
  interpolation between flat and round (resp. round and square).

[![Both chains run from (0,1) to (1,0). The concave middle sample lies below the line joining the endpoints and the circular sample lies above it.](../../assets/illustrations/bevel-profile-samples-light.webp)](../../assets/illustrations/bevel-profile-samples-light.webp)

*At two segments, the straight edges join three samples of each analytic
curve. Before shows the concave profile (`profile = 0.1`), with the middle
sample toward `(0,0)` from the chord `u + v = 1`. After shows the circular
profile (`profile = 0.5`), with the middle sample toward `(1,1)`.
The middle coordinates are rounded to five decimal places.*

<details markdown>
<summary>Text diagram</summary>

```text
   u^r + v^r = 1,        u, v ∈ [0, 1]
```

Two segments, with the middle coordinates rounded to five decimal places.

```text
Before  profile = 0.1
(0,1) → (0.31623,0.31623) → (1,0)

After   profile = 0.5
(0,1) → (0.70711,0.70711) → (1,0)
```

</details>

The point on the quadrant at a given `u` is obtained by solving the constraint
for `v`:

```text
   superellipse_v(u, r) = (1 − u^r)^(1/r)
```

That one expression is the whole curve, at **every** `r`. There is no second
branch: `superellipse_v` is single-valued on `[0, 1]` and `u ↔ v` symmetric
(`superellipse_v(superellipse_v(u, r), r) = u`), and the concave band `r < 1` is
no exception.

<a id="not-a-branch"></a>

> **A near-miss to recognise and reject: `1 − (1 − (1 − u)^r)^(1/r)`.** An
> implementor meeting the concave band will sooner or later write that expression
> down, and it is easy to mistake for a "numerically better branch of
> `superellipse_v` for `r < 1`". It is not a branch of anything. Unfold it:
>
> ```text
>    1 − (1 − (1 − u)^r)^(1/r)   ==   1 − superellipse_v(1 − u, r)
> ```
>
> — the same function, evaluated at the **complemented argument** and then
> **complemented again on the way out**. Complementing both coordinates of a point
> is the map
>
> ```text
>    C(u, v) = (1 − u, 1 − v)     // 180° POINT reflection about the cell centre (½, ½)
>    S(u, v) = (v, u)             // reflection in the diagonal u = v
>    A(u, v) = (1 − v, 1 − u)     // reflection in the ANTI-diagonal u + v = 1
>    A = S ∘ C = C ∘ S            // the three are related, and NOT interchangeable
> ```
>
> so the substitution's graph transformation is `C`, the **point** reflection —
> *not* `A`. Getting from one to the other takes a second, separate fact, and it
> is worth spending the line on it because the whole `r < 1` solver rests on the
> distinction. Two steps:
>
> - **Step one, the identity.** `(u, v)` satisfies `v = 1 − superellipse_v(1 − u,
>   r)` **iff** `1 − v = superellipse_v(1 − u, r)`, i.e. **iff** its point image
>   `C(u, v) = (1 − u, 1 − v)` lies on the superellipse.
> - **Step two, the symmetry.** The superellipse is `u ↔ v` symmetric, so it is
>   invariant under `S` **as a set**: `C(u, v)` lies on it iff `S(C(u, v)) =
>   A(u, v)` does. Hence the expression's graph is `C`(superellipse) =
>   `A`(superellipse) — the two maps carry the curve to the *same* set of points.
>
> The expression therefore traces a *different curve* — the anti-diagonal mirror
> image of the superellipse, which for `r < 1` bulges *outside* the chord where
> the superellipse dips *inside* it.
>
> **`C` and `A` agree on the curve as a set and disagree on index order — use
> `A`.** `A` fixes both ring corners (`(0,1) ↦ (0,1)`, `(1,0) ↦ (1,0)`), so it
> carries a chain running start-corner-to-end-corner to a chain running the same
> way; `C` swaps the two corners and so reverses the chain end-for-end. §8.6.4
> step 5 un-maps with `A` for exactly that reason, and an implementor who reads
> "complement both coordinates" as the operative map will emit samples on the
> right curve **running from the wrong corner** — a silent failure on any chain
> whose two ends are not interchangeable (every skewed cell, every miter, every
> non-symmetric [V-ADJ] sector).
>
> Concretely, at `r = 0.602060` (`profile = 0.1`) and `u = 0.09565`:
>
> ```text
>    superellipse_v(0.09565, r)          = 0.62923      // on u^r + v^r = 1
>    1 − superellipse_v(1 − 0.09565, r)  = 0.99098      // NOT on it
> ```
>
> It is also not a numerical improvement. The right-hand side *calls*
> `superellipse_v`, so it inherits exactly the same evaluation — the genuine
> hazard for small `r` is that `u^r` sits close to `1` across most of the domain,
> so `1 − u^r` cancels, and the outer `1/r` power then multiplies the surviving
> relative error by `1/r`. Complementing the argument only relocates *which end*
> of the domain is worst; it does not remove the cancellation, and for genuinely
> small `r` the whole domain is affected either way. Widen the intermediate
> precision if the loss matters — do not reach for an algebraic "branch".
>
> The expression is nonetheless load-bearing, for a **geometric** reason that has
> nothing to do with stability: it is the *working curve* the `r < 1` even-chord
> solver of §8.6.4 runs on, chosen because the anti-diagonal image has a bounded
> gradient where the concave original does not. §8.6.4 names it `working_v` and
> requires every sample it produces to be pushed back through the same reflection
> before emission. Treating it as an alternative spelling of `superellipse_v` —
> and therefore skipping that un-map — emits a convex bulge where the profile is
> a concave notch. See [§8.6.4's working-curve blockquote](08-06-04-spacing-and-parity.md#concave-working-curve)
> and [the worked concave chain](08-06-04-spacing-and-parity.md#concave-worked-chain).
>
> **The map to use is `A`, across `u + v = 1` — not `S` across `u = v`, and not
> `C` about the centre.** All three are involutions that leave the superellipse's
> point *set* somewhere recognisable, which is what makes the confusion easy and
> the consequence silent, but they differ where it counts:
>
> ```text
>    S (u = v)          : leaves a working sample OFF the superellipse entirely
>    C (centre point)   : right curve, chain REVERSED end-for-end
>    A (u + v = 1)      : right curve, chain order PRESERVED   <-- the un-map
> ```

## 8.6.2 Mapping the `profile` scalar to the exponent `r`

The user-facing `profile` parameter is a scalar in `0..1`, not the raw exponent.
The mapping is logarithmic, chosen so that the perceptually useful shapes land at
round fractions:

```text
   r(profile) = −log(2) / log( sqrt(profile) )
              = 2 · log(2) / log( 1 / profile )
```

Reading off the anchors (the second form makes them obvious):

| `profile` | `r` | shape |
|---|---|---|
| `0.25` | `1` | straight chord (flat chamfer) |
| `0.5` | `2` | quarter circle (the §8.3.6 default) |
| `→ 1` | `→ ∞` | square / sharp |
| `→ 0` | `→ 0` | square-in / concave notch |

The function is monotonic in `profile` across `(0, 1)`, so the slider sweeps
flat → round → square as `profile` rises from `0.25` through `0.5` toward `1`,
and into the concave notch below `0.25`.

<a id="exponent-snap"></a>

**Discrete snapping near the special exponents.** Because the closed-form spacing
shortcuts (§8.6.4) only apply at the *exact* special exponents, the computed `r`
is snapped to the nearest special value when it lands within a small tolerance,
and clamped to a finite "square" sentinel at the top so the family stays
bounded. This subsection is the **only** home of the snap rule; everything
downstream (the [V-ADJ] dispatch of §8.5.5.5(f.1), the `fullness` law of (f.3),
the samplers here) reads its output.

```text
   r_raw = 2·ln(2) / ln(1 / profile)              // the map above

   profile >= 0.95        ->  r := EXP_SQUARE       (a large finite sentinel, 1e4)
   |r_raw - 2| < 1e-4     ->  r := 2.0              (EXP_CIRCLE, exact)
   |r_raw - 1| < 1e-4     ->  r := 1.0              (EXP_LINE,   exact)
   r_raw    < 1e-4        ->  r := 0.0              (EXP_SQUARE_IN)
   otherwise              ->  r := r_raw            (a genuinely curved exponent)
```

(`EXP_*` are this guide's names for the four distinguished exponents; the
sentinel `1e4` stands in for a true `∞`, which is impractical.)

The four cases in words, and why their tolerances are *not* symmetric:

- **`profile ≥ 0.95` is a wide gate**, and it is tested on `profile`, not on `r`:
  `profile = 0.95` is already `r_raw ≈ 27` under the map above, square enough at
  sampling resolution, and everything above it is flattened onto the same
  sentinel. So `profile = 0.96`, `0.99` and `1.0` are **the same corner**. An
  implementation that gates on `profile == 1.0` misses most of the band.
- **`r_raw < 1e-4` is a razor**, not a band: `r_raw` approaches zero only as
  `profile → 0`, and it decays far too slowly for any representable positive
  `profile` to trip the test. Square-in is in practice reached at `profile = 0`
  **exactly**.
- The **circle** and **line** gates are `1e-4` windows *on `r`*, which pull back
  to windows on `profile` of a few parts in `10⁵` around `0.5` and `0.25`. Their
  purpose is to make `r == 2.0` and `r == 1.0` reachable as **exact float
  equalities** despite the logarithm, so the closed-form samplers and the
  branches keyed on them can compare with `==`.

Outside those tolerance bands the general even-chord solver (§8.6.4) runs on
the exact `r`.
