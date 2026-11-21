# 8.5.5 The general adjacency grid — larger `segments` and non-symmetric corners

§8.5.1–§8.5.4 pinned the **forced** `segments = 2` tri-corner: one closed-form
apex, three pinwheel quads, no interior freedom. This subsection lifts that to
**larger `segments` at the same symmetric 3-way cube corner** (valence 3, equal
offsets, default circular profile): the rounded octant becomes a *subdivided*
grid, built by **cubic (Catmull-Clark-style) subdivision of the `segments = 2`
control net followed by a snap onto the superellipsoid**, with the even/odd
centre parity of §8.2.3 deciding whether the grid closes on a welded apex vertex
or a central n-gon.

Unlike the `segments = 2` case, the interior here is **not** combinatorially
forced: the subdivided / resampled interior positions, and (for non-power-of-two
targets) the interpolation kernel, are a legitimate implementation choice, so two
correct fills can be non-isomorphic. This case therefore reaches parity on
**Tier-2 invariants** (`bevel_vmesh.md`), not strict isomorphism — see §8.5.5.6.

**Scope.** §8.5.5.1–§8.5.5.4 distil the **symmetric equal-offset 3-way cube
corner** at larger `segments`, default circular profile (`profile = 0.5`, the §8.6
sphere), where the corner admits the closed-form sphere snap (§8.5.5.3). §8.5.5.5
then lifts the same machine to the **general non-symmetric / general-valence
corner** — irregular boundvert rings, valence `s` other than 3, and corners with
no orthonormal frame — by replacing the closed-form sphere with a *centre-fullness
blend* and a *finite subdivision-relaxation stencil*. §8.5.5.5(f) then covers the
**profile-grid variants** that a non-circular exponent selects: the general-`r`
**unit-octant** cube-corner grid (which is what a *curved* `profile` actually
runs — the circular sphere-snap is a special case of it, not the other way round),
the **square** and **square-in** grids, the **pipe**, and the full `fullness` law
with its coefficients. §8.5.5.8 works the curved cube corner numerically end to
end. The last named facet of the [V-ADJ] fill — the square grid's arc- and
patch-sector centreline seeds — is now pinned in §8.5.5.5(f.5)'s
[arc/patch seed-input resolution](08-05-05-05e-parity-and-profile-variants.md#arc-patch-seed-inputs); the whole [V-ADJ] fill is
covered.

## 8.5.5.1 The control net and refinement by subdivision

The starting point is the `segments = 2` tri-corner grid of §8.5.2 / §8.5.3,
treated as a coarse **control net**: a small quad mesh of the three boundverts
(the axis points of the unit octant, §8.5.1), the three 45° arc samples (one
interior chain vert per sector), and the single body-diagonal apex — three quads
meeting at a valence-3 centre (the §8.5.3 pinwheel).

The control net already *is* a `segments = 2` grid, and each subdivision round
doubles the segment count (`2 → 4 → 8 → …`). So to reach a target
`segments = 2^m` requires `m − 1` rounds — in general `⌈log₂(target / 2)⌉` rounds
(target `2 → 0` rounds, `4 → 1`, `8 → 2`). **This is the closed-form tri-corner
count and it differs from the general fill's at exactly one target in the range
that matters.** The general fill of §8.5.5.5(c) doubles *before* testing, so it
runs `⌈log₂(max(4, target) / 2)⌉` rounds — the same number at every
`target ≥ 3`, but **one** round at `target = 2` where this count is zero. (The
two also disagree at `target = 1`, where the bare form gives `−1` and the
`max(4, ·)` form gives `1`; that is vacuous, since `segments = 1` builds no grid
at all — §8.6.3.1(4).4's `doubled_resolution` table reads `—` there for the same
reason. Scope the "sole target" claim to `target ≥ 2`.) §8.5.5.5(d)'s "always
subdivides at least once" blockquote is the same statement, and the extra round
is what the §8.9.5 apex pull-in measures. Each round
refines the quad mesh by the standard Catmull-Clark stencil:

- **Face point.** For each quad, a new point at the average of its four corners.
- **Edge point (interior).** For each interior edge, the average of its two
  endpoints and the two adjacent face points — `(a + b + f_left + f_right) / 4`.
- **Vertex update (interior).** Each existing interior vertex of valence `n` moves
  to `(f_avg + 2·e_avg + (n−3)·v) / n`, where `f_avg` is the mean of the adjacent
  face points and `e_avg` the mean of the adjacent edge midpoints. (The valence-3
  centre uses `n = 3`, where the `(n−3)·v` term vanishes: `centre' =
  (f_avg + 2·e_avg) / 3`.)

Two boundaries are treated specially, because the patch boundary is shared with
structure outside the corner grid and must not be smoothed away from it:

- **The three profile-chain arcs** (the `(i, 0, k)` boundary, §8.5.2) are *not*
  refined by the generic boundary stencil. Instead, **after each doubling round**
  the boundary of the refined grid is **re-set directly from the [S] profile
  sampler** (§8.6) at the round's own *doubled* resolution `N = 2^(r+1)`:
  `N + 1` even-chord samples along each sector's cross-section. So the
  boundary the grid *carries while it is being subdivided* is exactly on the
  profile arc, at the resolution `N` of the round that just ran.

  **This is a statement about the grid's working resolution `N`, not about the
  chain the fill finally emits.** When `N` overshoots the target `segments`, the
  emitted rim is read back **by chord fraction** (§8.2.2.1.1 step 3) — off this
  `N`-resolution polyline whenever the neighbouring sector's source table does not
  saturate, which is the ordinary case and the only one in which "off the polyline"
  is literally true ([`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate) is the general rule,
  and the read is really a row of the relaxed net that *coincides* with this
  polyline at `j*_rim = 0`). Either way it lands on a *chord* — strictly inside the
  curve — and only the closed-form tri-corner cap projects it back out (§8.2.2.1.1
  step 4). See §8.2.2.1.1 for what the emitted rim actually is; the pinning
  described here is what supplies that rule's *source* polyline `Q_m`.
- **The three boundverts** (the ring corners) are fixed points: the §7.6.2
  meet-points, segment-count-independent (§8.2.1). Subdivision never moves them.

The interior face / edge / vertex rules smooth the inside of the octant; the
boundary re-sampling pins its rim. After `r` rounds the grid has `2 · 2^r =
2^(r+1)` segments per chain — so `r = ⌈log₂(target / 2)⌉` rounds reach
`segments = target` for any power-of-two target.

## 8.5.5.2 Reaching a non-power-of-two segment count

Pure doubling only reaches `segments ∈ {2, 4, 8, …}`. For any other target (e.g.
`segments = 3`), refine to the nearest power-of-two resolution **at or above** the
target — call it `N` — then **resample** the dense grid to exactly `segments + 1`
samples along each of the grid's two parametric directions. The resample reads the
fine grid at fractional `(j, k)` grid coordinates and interpolates — linearly or
cubically (Catmull-Rom) along each direction.

The interpolation kernel is the **implementation freedom** that makes the interior
non-unique: linear and cubic resampling place the interior grid verts at slightly
different points, both valid roundings of the same corner. This is precisely why
the larger-`segments` interior is Tier-2 (§8.5.5.6) rather than strictly
isomorphic.

> **Carve-out: the `j = 0` boundary row carries no kernel *freedom*.** The
> paragraph above is about the grid's **interior**. The `k` parametric direction *is*
> the profile-chain boundary chain, and the boundary row of the grid is
> **deterministic**: substituting a smoother or a higher-order kernel there — anything
> other than the exact read §8.5.5.5(d) specifies, followed on this tri-corner path by
> the §8.5.5.3 snap (§8.2.2.1.1 step 4) — is a **hard A/B failure**, not Tier-2 noise
> (§8.5.5.7's "two different things are called 'the resample'"). Apply the free kernel
> to `j ≥ 1` only.
>
> **What this carve-out does *not* say, and used to.** It is not a claim that the rim
> bypasses the two-axis read. An earlier form read "the boundary row is emitted by the
> chord-fraction read-back of §8.2.2.1.1 (steps 1–3, off the same `N`-resolution source
> polyline)" and called a bilinear read-back of the `j = 0` row a hard failure. That is
> backwards, and it is backwards on the tri-corner path exactly as it is on the general
> one: the rim **is** read off the dense net by the [two-axis
> kernel](08-05-05-05d-non-power-of-two.md#two-axis-kernel) at `j = 0`, and it coincides with §8.2.2.1.1's 1-D
> read-back only when [`j*_rim`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate) comes out zero. What is forbidden
> is a *free choice* of kernel on that row, not the kernel itself. The tri-corner path
> does not differ from the general one here; what it adds is the step-4 snap, and the
> snap is applied to whatever the read emitted.

## 8.5.5.3 The superellipsoid snap

Subdivision and resampling both *shrink* the surface inward (a smoothing pass
pulls verts toward the centroid; a chord-fraction read-back lands on a chord, not
on the curve), so the rounded shape is restored by a final **snap**: every grid
vert — **interior *and* emitted boundary** — is projected back onto the corner's
superellipsoid.

Two scope facts about this step, both load-bearing and both oracle-pinned
(§8.2.2.1.1's read-out table):

- **It runs last.** The snap is applied *after* the boundary down-resample of
  §8.2.2.1.1 step 3, and it is what step 4 of that rule invokes. Order matters:
  resample-then-snap and snap-then-resample give different rim positions, and the
  oracle emits the former.
- **It exists only on the tri-corner path — but on *all* of it, not just its
  symmetric sub-case.** The **closed-form** centre `c` and radius `R` below are
  available only to the **symmetric equal-offset sub-case** (three mutually
  perpendicular equal-offset edges), where the corner superellipsoid is a metric
  sphere of radius `offset`. An **oblique or reflex** tri-corner corner that clears
  the §8.5.1 band still snaps — but onto the *affine image* of the unit-octant
  superellipsoid under the four-point map (§8.5.1), not onto a world-frame sphere;
  the closed-form `c`/`R` are simply the special case where that affine image is a
  metric sphere. So an oblique/reflex band-passing corner **does** have a
  superellipsoid to snap onto — do **not** read "no closed-form `c`/`R`" as
  "oblique/reflex ⇒ no superellipsoid ⇒ general grid." What genuinely has no snap
  surface is the **general fill** (§8.5.5.5 — valence `s ≠ 3`, or a 3-boundvert
  corner that *fails* the band): it performs **no** snap at all — see §8.5.5.5
  ("The emitted boundary"). So "is there a superellipsoid to snap onto?" and "did
  we take the tri-corner path (band-passing)?" are the same question, and that
  question is the gate.

For the default circular profile (`r = 2`, §8.6.2) the superellipsoid is the
**sphere** of the §8.5.2 corner frame — centre `c` and radius `R`. For the
symmetric equal-offset cube corner these are closed-form:

```text
   c = v + offset · (d_a + d_b + d_c)      // d_* = unit inward edge directions
   R = offset
```

For the orthonormal cube corner the three `d_*` are mutually perpendicular, so `c`
is the corner vertex pushed in by `offset` along each axis and `R` is exactly
`offset` — every boundvert, chain sample, and interior grid vert sits at distance
`offset` from `c`. The snap is the radial projection

```text
   snap(p) = c + R · normalize(p − c)
```

For a general profile exponent `r` the same step projects onto the superellipsoid
`|x|^r + |y|^r + |z|^r = R^r` in the corner frame (the radial projection in the
superellipsoid metric) — but the projection **branches on `r`**, and the branches are
not each other's special cases: the circular one above is an *unclamped* normalise,
the general one clamps first, and the square exponents don't use a norm at all. The
full rule, and the unit-octant construction it belongs to, is §8.5.5.5(f.2); this
section stays with the circular case, which is what the rest of §8.5 builds on.

The apex of §8.5.2 is this snap applied to the body-diagonal point:
`apex = c + R · normalize(v − c)` (the §8.5.2 formula), which bulges outward
toward the original corner vertex `v`.

## 8.5.5.4 The even/odd centre parity at the cube corner

§8.2.3 fixed that the corner *interior* carries a central cap vertex when
`segments` is even and straddles the corner with a central n-gon when odd. At the
3-way cube corner this resolves to:

- **Even `segments` (e.g. 2, 4) — welded apex.** The three sectors' innermost
  samples converge to **one shared vertex**, the snapped body-diagonal apex
  `c + R·normalize(v − c)`. No central face: the innermost quad of each sector
  meets the apex directly, exactly as the `segments = 2` pinwheel did (§8.5.3),
  just one ring further in.
- **Odd `segments` (e.g. 3) — central n-gon.** No vertex lands on the body
  diagonal. Instead the innermost ring is a cycle of `s = 3` verts (one per sector
  seam, surrounding the centre), closed by **one central triangle** (the `s`-gon
  for `s = 3`). All other corner-grid faces remain quads.

Mechanically this is the §8.5.5.2 resampling consequence: an even target keeps a
sample exactly on the centre (the doubling path preserves the valence-3
control-net centre, which snaps to the apex); an odd target's resample lands its
innermost samples *around* the centre, leaving the central `s`-gon hole that one
face closes. The boundvert ring stays `s = 3` verts regardless of parity (§8.2.3)
— only the interior centre differs.

```text
   even segments (welded apex)        odd segments (central n-gon)

        B_0 ___ ___ B_1                    B_0 ___ ___ B_1
          \  |   |  /                        \  |   |  /
           \ |   | /                          \ | _ | /          the central
            \|   |/                            \|/ \|/           triangle (s = 3)
             apex   <- one vertex          ngon  ‾‾‾   <- one face, no vertex
            /|   |\                            /|\ /|\           on the diagonal
           / |   | \                          / | ‾ | \
          /  |   |  \                        /  |   |  \
        B_2 ‾‾‾ ‾‾‾ ...                     B_2 ‾‾‾ ‾‾‾ ...
```

## 8.5.5.5 The general grid — non-symmetric and general-valence corners

The cube-corner path of §8.5.5.1–§8.5.5.4 leaned on two pieces that no longer
hold at a general junction: the **unit-octant control net** (§8.5.1) and the
**closed-form sphere snap** (§8.5.5.3, whose world-frame `c`/`R` exist only for an
orthonormal equal-offset corner). Neither of these is an *obliqueness* or
*reflexness* gate: the control net's four-point map (§8.5.1) accepts **any** three
boundverts and their junction vertex `(B_0, B_1, B_2, v)` — oblique and reflex
rings included — onto the octant grid, and a band-passing oblique/reflex corner
snaps onto the *affine image* of the unit-octant superellipsoid (§8.5.5.3). What
routes a corner **here** is therefore not obliqueness or a reflex sector per se but
one of: valence `s ≠ 3` (no three-boundvert octant exists at all), unequal
boundvert spacing / unequal offsets, or a 3-boundvert corner that **fails the
§8.5.1 dihedral band** — a fold past `3·π/4`, the wrong near-flat count, or a
signed-dihedral sum whose **magnitude** is outside the `3·π/2 ± tol` window
(`tol = π/4`, tightening to `π/16` only at the outward square —
[total-angle](08-05-00-adj-fill.md#tri-corner-total-angle) and [tolerance](08-05-00-adj-fill.md#tri-corner-tolerance)
boxes). A reflex valence-3 ring whose fold
*clears* that band is capped by the closed-form tri-corner snap, **not** here
(§7.6.6; §8.5.5.5(f.1) keeps such a band-passing corner on the tri-corner family).
This subsection distils the fill that
covers all of them: a **finite subdivision-relaxation stencil** seeded by a
**centre-fullness blend**, with the profile-chain boundary pinned exactly as
before. It is the *same* coarse-net → subdivide → resample skeleton as
§8.5.5.1/§8.5.5.2, with the closed-form apex/sphere of §8.5.5.3 replaced by the two
general mechanisms below. Like the larger-`segments` cube corner, its interior is
**non-unique ⇒ Tier-2** (§8.5.5.7).

**(a) The general `s`-sided control net.** Build the coarse net at the same
`segments = 2` resolution, but with `s` sectors instead of three. The `s`
boundverts (the §7.6.2 meet-points, §8.2.1) are the coarse-grid corners
`(i, 0, 0)`; each sector's single mid-chain sample (the `segments = 2` interior
profile point, §8.6 — for `profile_type = CUSTOM` this is a profile read at
resolution `m = 2` and therefore takes §8.6.3.1(4).4's stride-rule **branch**:
`target[1]` when `segments == 2`, `doubled[doubled_resolution / 2]` at every
`segments ≥ 3`) is the coarse mid-edge `(i, 0, 1)`; and one shared central
control vertex `(0, 1, 1)` sits over the corner. This is the §8.5.2 layout
generalised from three sectors to `s`: an `s`-quad pinwheel meeting at the centre,
and the `(i, j, k)` sector indexing (with the seam equivalences between
consecutive sectors) carries over unchanged. Nothing here assumes symmetry — the
ring may be irregular and the quads non-congruent.

**(b) The centre-fullness blend (replacing the sphere snap).** With no sphere to
snap onto, the central control vertex is placed by blending between the
**centroid of the `s` boundverts** and the **original corner vertex `v`**:

```text
   centroid = (1/s) · Σ_i boundvert_i
   centre   = centroid + fullness · (v − centroid)
```

`fullness` is a single scalar that controls how far the cap bulges out toward the
original corner: `fullness → 1` reaches `v` (a full, sharp cap), `fullness → 0`
flattens the cap across the boundvert centroid (the limit a flat chamfer /
straight-line profile takes, `fullness = 0`). It is **not** solved per-vertex — it
is a *fit constant* depending only on the profile exponent `r` (§8.6.2), the raw
`profile` scalar, and the segment count (separately for even and odd `segments`),
chosen offline so the resulting cap best approximates the ideal rounded surface.
It is **not** confined to `[0, 1]`: on a bulging profile (`profile > 0.5`) the fit
runs past `1`, seeding the centre *beyond* `v` (§8.5.5.5(f), law **F3**).

For the **circular default** the values are tabulated, and the table does **not**
rise monotonically — it *oscillates* with `segments` parity, even counts sitting
lower than the odd counts that bracket them: `segments = 2 → 0.559`, `3 → 0.642`,
`4 → 0.551`, `5 → 0.646`, `6 → 0.624`. The even/odd split is intrinsic (even and
odd caps close on a welded apex vs a central polygon, §8.5.5.5(e), so their
best-fit fullness differs), which is why a single monotone curve does not fit. The
`segments = 2` entry `0.559` is the one the inner-miter apex of §8.9.5 consumes,
and it is an **exact tabulated constant**, not an interpolated or per-corner
value — every `segments = 2` circular ADJ cap (cube corner or general ring) seeds
its centre with `fullness = 0.559`.

> **The circular table is finite, and it does *not* asymptote.** It runs to
> `segments = 11` and stops (the full eleven entries are in §8.5.5.5(f), law
> **F2**). At `segments ≥ 12` **even the circular profile** falls through to the
> general linear-regression law **F3** — which lands near `0.5987` (even) /
> `0.5777` (odd), *below* every table entry from `segments = 5` up. An
> implementation that extrapolates the table's trend past its end (e.g. "large odd
> counts settle toward ≈`0.647`") diverges from the oracle at `segments ≥ 12` by
> ≈`0.07` of fullness — a real cap-position error, not Tier-2 noise. Evaluate
> **F2** on `1..=11` and **F3** everywhere else; do not interpolate, do not
> extrapolate.

For **every other exponent** — including a curved `r ∉ {1, 2}`, the square and
square-in exponents, and the circular exponent past `segments = 11` — `fullness`
is a linear function of the raw `profile` scalar with a small segment-count term
and a separate even/odd fit. The exact coefficients are §8.5.5.5(f), law **F3**;
they are not reproduced here so there is one place to correct them.

A **custom profile** instead measures the average sampled profile height and seeds
the centre from `v` reflected through the centroid, then moves it back toward `v`:
`centre = (2·centroid − v) + 2·fullness·(v − centroid)`, because a tabulated curve
has no analytic sphere to fit (law **F1**). The fullness centre is the *only* extra
degree of freedom the general fill introduces over the cube corner; everything else
is the boundary plus the stencil.

**(c) The subdivision-relaxation stencil.** From the coarse net, reach the target
by repeated **cubic (Catmull–Clark-style, Sabin-modified) subdivision**, doubling
`segments` each round until `segments ≥ target`; a non-power-of-two target is
finished by one resample pass (d). Each round is a single local averaging pass —
this is a *finite, deterministic* relaxation, not an iterate-to-tolerance smooth.
Two rules in this subsection are the ones implementations get wrong, and both are
called out in blockquotes below: the boundary is read as an **index stride** of one
densely-sampled chain, not resampled afresh
([refinement-consistency table](#refinement-consistent-exponents)), and the
sharpening tap that prepares the stencil's boundary input reaches only the
**first half** of each ring chain ([half-chain mask](#half-chain-mask)). The rules
are:

- **Boundary (the profile chains): pinned *at the round's own resolution*.** Each
  round takes the grid at an **input resolution** `N_in` and leaves it at the
  **output resolution** `N_out = 2·N_in`; the cascade starts at `N_in = 2` (the
  coarse net of (b)). Two different resolutions therefore matter inside one round,
  and they are **not** interchangeable — this bullet writes them as `N_in` and
  `N_out` throughout, and every downstream rule names which one it means. After
  the round the chain boundary `(i, 0, k)` is re-set from the profile chain
  (§8.6) at `N_out` — so the boundary the grid carries *while subdividing* is
  exactly on the profile curve at resolution `N_out`, the fixed (Dirichlet)
  condition the next round's interior relaxes against.

  <a id="refinement-consistent-exponents"></a>

  > **"Re-set from the profile chain at `N_out`" means an index STRIDE of the
  > single `doubled`-resolution chain — never a fresh call to the [S] sampler at
  > `N_out`.** The chain is materialised **once**, at
  > `doubled_resolution = next power of two ≥ max(4, segments)`, and every
  > intermediate round reads it at stride `doubled_resolution / N_out`. The
  > schedule and the exact strides are **§8.6.3.1(4).4**.
  >
  > **This distinction is *not* custom-profile-only — the older reading of this
  > bullet was wrong for the analytic superellipse too.** Even-chord spacing is
  > refinement-consistent at exactly **four** exponents and no others. (The rows
  > are keyed on the **exponent** `r`, not the user-facing `profile` scalar;
  > §8.6.2 is the map between them, and §8.6.2's `#exponent-snap` is what makes
  > `r == 1` and `r == 2` reachable as exact equalities at all.)
  >
  > | exponent | stride vs. a fresh resample at the same resolution |
  > |---|---|
  > | line (`r = 1`) | **coincide** — spacing is linear in `u`; every other sample of the `2m`-chain is the `m`-chain |
  > | circle (`r = 2`) | **coincide** — even chord **is** even angle, and halving the angle step is exact |
  > | square / square-in (`r = ∞` / `0`) | **coincide at even `m`** — spacing is linear along each straight leg, with the split fixed at the diagonal. At **odd** `m` the corner-straddling chord enters through §8.6.4 step 3's [closing term](08-06-04-spacing-and-parity.md#closing-chord-term) (whose closed-form consequence is §8.5.5.5(f.4a)'s `b = 2/(2·⌊n/2⌋+√2)`), so the odd `m`-chain is *not* every other sample of the `2m`-chain. Harmless here — the cascade only ever asks for powers of two — but do not quote this row for an odd resolution |
  > | *any other `r`* | **differ** — equal chords at `2m` do not pair up into equal chords at `m` on a genuinely curved arc |
  >
  > So for a curved exponent, "resample the profile at the round's resolution"
  > and "stride the `doubled` chain" are two different chains, and only the
  > second is the operator's. The divergence is confined to the **intermediate**
  > rounds (the final round always reads the `doubled` chain at stride `1`, and
  > the emitted rim is re-pinned from it afterwards), so it is invisible whenever
  > the cascade runs a single round — i.e. at `segments ≤ 4` — and appears from
  > `segments = 5` up. Measured on the `offset = 0.25` cube-corner vertex cap at
  > `segments = 8`, resampling afresh instead of striding displaces the worst
  > interior vertex by `47` position quanta at `profile = 0.7`, `19` at
  > `profile = 0.9`, `2` at `profile = 0.3` — and **`0` at `profile = 0.5`**,
  > because the circle is one of the four refinement-consistent exponents. A
  > circular-only implementation therefore cannot discover this rule at all;
  > that is exactly why it went unnoticed.

  **This pins the grid's working rim at `doubled_resolution` (the last round's
  `N_out`); it does not describe the chain the fill emits.** When
  `doubled_resolution` overshoots the target `segments` (i.e. always, except at
  `segments ∈ {4, 8, 16, …}`), the *emitted* rim is read back **by chord
  fraction** — off that polyline whenever the neighbouring sector's source table
  does not saturate, and off an interior row of the relaxed net when it does
  ([`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate)) — landing on a chord, strictly
  inside the curve — and on *this* (general) fill nothing projects it back out.
  The emission rule is §8.2.2.1.1 (step 4 and "The emitted boundary" below); what
  the pinning here supplies is that rule's **source polyline** `Q_m`. Do not read
  this bullet as "the emitted rim is the raw profile sample at `segments`".

  <a id="half-chain-mask"></a>

  > **The sharpening tap below covers only the FIRST HALF of each ring chain.**
  > This is the single most consequential asymmetry in the whole general fill, and
  > it is invisible to any reasoning about the *curve*: it comes from the grid's
  > **storage**, not from the profile. The tap runs on the round's **input**
  > chain, so every resolution named in this blockquote is an `N_in` — never the
  > `N_out` the round re-pins the boundary at afterwards. Ring edge `i`'s input
  > chain occupies the grid slots `(i, 0, k)` for `k = 0 … N_in`. Only
  > `k ≤ N_in/2` is stored in sector `i`'s own `j = 0` row; the samples
  > `k > N_in/2` are **the same storage as the lower half of sector `i+1`'s
  > `k = 0` column** — `(i, 0, k) ≡ (i+1, N_in − k, 0)`, and since `k > N_in/2`
  > the aliased row index `N_in − k` is always `< N_in/2`, so only that column's
  > lower half is involved — which the round's boundary-mask pass never writes.
  > So:
  >
  > ```text
  >    chain index k        1 … N_in/2        masked      (sector i's own row storage)
  >    chain index k    N_in/2+1 … N_in−1     NOT masked  (sector i+1's column storage)
  >    chain index k        0  and  N_in      never       (the boundverts)
  > ```
  >
  > **Consequences an implementor must plan for:**
  >
  > - The cap is **rotationally** symmetric (order `s`) but **not mirror**
  >   symmetric, *even on a perfectly symmetric corner*. A fill that masks the
  >   whole chain produces a mirror-symmetric cap and is wrong — prettier, but not
  >   the operator's answer. This is the fastest way to test an implementation:
  >   see the worked symmetry pin below.
  > - **The half-vs-whole *distinction* is a no-op at `N_in = 2`** — the *tap* is
  >   not, and it does move `k = 1` there (§8.9.5's worked apex arithmetic depends
  >   on exactly that). What goes inert is only the masking choice, because the
  >   coarse chain's only interior sample sits exactly at `k = N_in/2 = 1` and so
  >   falls inside the masked half either way. So the first round is symmetric,
  >   and the asymmetry first bites in the **second** round (`N_in = 4`, where
  >   `k = 3` escapes). Since the cascade runs `⌈log₂(max(4, segments) / 2)⌉`
  >   rounds, that means: **invisible at `segments ≤ 4`, live from `segments = 5`
  >   up**, growing as more rounds add more escaping indices. (This is the same
  >   distinction the polyline-exponent bullet below insists on; do not collapse
  >   "the mask is inert" into "the tap is inert" in either place.)
  > - **At the polyline exponents it is the half-vs-whole *distinction* that goes
  >   inert — which is not the same as the tap going inert, and the difference
  >   matters.** Take the three cases apart:
  >   - **line** (`r = 1`, `profile ≈ 0.25` within the §8.6.2 snap window): the
  >     whole chain is collinear, every second difference vanishes, and the tap
  >     itself is identically zero. Masking half or all of it is the same no-op.
  >   - **square and square-in** (`r = ∞` / `0`; §8.6.2's `#exponent-snap` puts
  >     **every** `profile ≥ 0.95` on the square sentinel, and square-in at
  >     `profile = 0` exactly): the chain is collinear along each straight leg but
  >     bends at the **corner sample**, whose second difference is emphatically
  >     *not* zero. The tap **does** move that sample. What is inert is only the
  >     half-vs-whole choice, because the corner sample sits at `k = N_in/2` and
  >     every cascade resolution `N_in` is even — so the corner is inside the
  >     masked half at every round, and masking the whole chain would move nothing
  >     extra.
  >
  >   The practical warning is the second case: an implementation that reads "no-op
  >   at the polyline exponents" as licence to **skip the tap** at
  >   `profile ≥ 0.95` or `profile = 0` moves the corner sample and is wrong,
  >   even though its *symmetry* is right. Combined with the previous bullet, an
  >   implementation that masks the whole chain (but still applies the tap) can be
  >   exactly right on `profile = 0`, on `profile ≈ 0.25`, and on the whole
  >   `profile ≥ 0.95` band at every `segments`, and on every `profile` at
  >   `segments ≤ 4`, while being wrong everywhere else.
  >
  > **Worked symmetry pin.** Unit cube, vertex bevel of the `(1, −1, −1)` corner,
  > `offset = 0.25`, `affect = VERTICES`, `vmesh_method = ADJ`, default
  > `profile = 0.5`. Let `R` be the 3-fold rotation that cycles the corner's three
  > axes and `M` the reflection that swaps two of them (both exact symmetries of
  > the *input*):
  >
  > ```text
  >    segments = 4    cap is R-invariant to 0 quanta   AND   M-invariant to 0 quanta
  >    segments = 8    cap is R-invariant to 0 quanta   BUT   M-invariant only to 220 quanta
  > ```
  >
  > with witness vertex `(0.97929, −0.98941, −0.87331)`, whose mirror image
  > `(0.97929, −0.87331, −0.98941)` is **absent** from the cap (nearest cap vertex
  > `220` quanta away). Masking the whole chain instead makes both rows read `0`,
  > and moves that vertex by exactly those `220` quanta. Those two rows and that
  > witness are pinned by
  > `adj_cap_general_grid_boundary_mask_covers_only_the_first_half_chain`, whose
  > three arms are exactly `segments = 4 @ profile = 0.5`, `segments = 8 @
  > profile = 0.5`, and `segments = 8 @ profile = 0.25`.
  >
  > The same measurement swept across the profile band at `segments = 8` —
  > **measured, not pinned**, except for the `0.5` and `0.25` columns which are
  > the pin's second and third arms:
  >
  > ```text
  >    profile   0.0   0.25   0.3   0.4   0.5   0.6   0.7   0.9   1.0
  >    quanta      0      0    51   149   220   246   208    60     0
  > ```
  >
  > The three zero columns are the polyline exponents of the bullet above
  > (`0.0` square-in, `0.25` line, `1.0` square — the last via §8.6.2's
  > `#exponent-snap`, which puts every `profile ≥ 0.95` on the square sentinel);
  > the interior columns show the asymmetry peaking near `profile ≈ 0.6` and
  > falling away toward both polyline ends. Use the sweep for triage; use the
  > pin's three arms as the falsifiable statement.
  >
  > The rule is about **which samples** the tap is applied to. Everything the next
  > paragraph says about the tap's *weights*, its *sign*, its
  > [update order](#tap-update-order), and what it does and does not change is a
  > separate axis and is unaffected — though the mask is what makes the update
  > order matter, since it turns the tapped indices into one contiguous run.

  **The tap itself.** For the *input* to the interior stencil the chain
  copy is passed through the three-tap mask
  `cur += −(1/6)·(prev − 2·cur + next)`.

  <a id="tap-update-order"></a>

  > **The tap is applied SIMULTANEOUSLY, not in place.** Every tap reads `prev`,
  > `cur` and `next` from the round's **unmodified input chain** and writes its
  > result to a *separate* output buffer; no tap ever sees a neighbour that an
  > earlier tap in the same pass has already moved. In numerical-method terms it
  > is a Jacobi sweep, not a Gauss–Seidel one — coding it as an ascending in-place
  > update (`chain[k] += −(1/6)·(chain[k−1] − 2·chain[k] + chain[k+1])` over a
  > single array) is a divergence, because `chain[k−1]` has already absorbed its
  > own tap by the time index `k` reads it.
  >
  > This is load-bearing precisely because of the half-chain mask above. When the masked range
  > is the contiguous run `k = 1 … N_in/2`, an in-place ascending pass would chain
  > each tapped sample into the next, compounding the sharpening along the run;
  > the simultaneous rule keeps each tap a *local* function of three raw chain
  > samples. The distinction is invisible at `N_in = 2` (the mask's only tapped
  > index is `k = 1`, whose two neighbours are the untapped boundverts), which is
  > exactly the resolution §8.9.5's worked apex exercises — so **the worked apex
  > cannot disambiguate this and must not be read as doing so**. The rule bites
  > from `N_in = 4` up, i.e. `segments ≥ 5`.
  >
  > **Provenance: measured, not pinned.** No test in the suite discriminates the
  > two update orders, and none can be read as doing so. In particular the
  > half-chain mask pin
  > (`adj_cap_general_grid_boundary_mask_covers_only_the_first_half_chain`)
  > asserts an output **symmetry**, and an ascending in-place pass would break
  > that symmetry too — so a failure there cannot be attributed to this rule. The
  > rule's evidence is the same independent reimplementation that established the
  > mask and the stride: a model carrying all three reproduces the oracle cap to
  > `≤ 1` quantum across `profile ∈ {0.1 … 0.9}` × `segments ∈ {4, 8, 16}`.
  > Treat it as a hard spec line with a **measurement**, not a pin, behind it,
  > and see §8.9.5's boundary-sharpening bullet for the tap written out in full
  > (at a resolution where this rule and the mask are both inert).

  Expanded, the three weights are
  `(−1/6, +4/3, −1/6)` — the discrete Laplacian **subtracted** (coefficient
  `−1/6`), a mild curvature *sharpening*, **not** the `(1/6, 2/3, 1/6)` B-spline
  smoothing average. The weights sum to `1`, but the centre coefficient is
  `4/3 > 1` with **negative** neighbour weights, so the tap pulls the sample a
  sixth of the way *away* from the mean of its two chain neighbours (accentuating
  the chain's curvature rather than flattening it). The sign is load-bearing: the
  `+(1/6)` smoothing variant shifts the worked inner-miter apex of §8.9.5 off the
  oracle (it lands `0.85378` instead of `0.85982`). The mask changes only the
  **stencil input** — the boundary row the interior relaxes against — and never
  the boundary row the grid stores; it therefore has no bearing on what the rim is
  emitted as. A custom profile is not tapped at all. The
  boundverts `(i, 0, 0)` never move — they are the
  segment-count-independent §7.6.2 meet-points.
- **Interior face point:** the centroid of a coarse quad's four corners.
- **Interior edge point:** the average of the edge's two endpoints and its two
  adjacent new face points.
- **Ordinary interior vertex (valence 4):** `new = E − γ·F + γ·v_old`, where `E`
  is the mean of the four surrounding new edge points, `F` the mean of the four
  surrounding new face points, and `γ = 1/4`. (This is an algebraically equivalent
  restatement of the standard Catmull–Clark vertex point for valence 4 — it equals
  the textbook `(F + 2R + v) / 4`, just written via edge *points* rather than edge
  *midpoints* `R`.)
- **The extraordinary centre (valence `s`):** the central vertex is the lone
  non-valence-4 interior point, and it is the generalisation that lets *any*
  valence close smoothly. Its update uses a valence-dependent weight
  `γ_s` — the **Sabin smoothing weight** for valence `s` (with `β = −γ_s`):

  ```text
   centre' = mean_i(innermost_edge_point_i)
             + (β / (2s)) · Σ_i (the two face points flanking edge_i)
             + γ_s · centre_old
  ```

  Read the index `i` carefully: it ranges over the **`s` edges incident to the
  centre** (a valence-`s` vertex borders exactly `s` edges and exactly `s`
  faces — not `2s`). For each incident edge the sum adds the **two face points of
  the faces flanking that edge**. Because every incident face flanks two of the
  centre's edges, each of the `s` distinct face points is counted **twice** by the
  `Σ_i`; that double-count is deliberate, and the `2s` in the denominator is
  exactly what cancels it — `(β / (2s)) · Σ_i = β · F_centre`, where `F_centre` is
  the *mean* of the `s` surrounding face points. So the term is just the valence-
  generalised face-point average `β·F_centre`, written in a per-edge form.

  With `β = −γ_s`, the update is therefore `centre' = E_centre − γ_s·F_centre +
  γ_s·centre_old`, where `E_centre` is the mean of the `s` innermost edge points.
  At `s = 4` this is exactly the ordinary valence-4 mask above (`E − γ·F + γ·v`
  with `γ = γ_4 = 1/4`), i.e. the standard valence-4 Catmull–Clark vertex update;
  the stencil only departs from it for `s ≠ 4`.

  `γ_s` is chosen so the subdivision *limit* surface is tangent-plane
  continuous at the `s`-valent point — the Sabin / Levin coefficient for filling an
  `s`-sided hole. It is the real root `x` of `x³ + (4k² − 3)·x − 2k = 0` with
  `k = cos(π/s)`, from which `γ_s = (k·x + 2k² − 1) / (x²·(k·x + 1))`. Evaluated
  to the precision an implementation needs (these are the constants the fill
  actually uses, not rounded placeholders):

  ```text
   s = 3 → γ_3 = 0.065247584
   s = 4 → γ_4 = 0.25          (exact)
   s = 5 → γ_5 = 0.401983447
   s = 6 → γ_6 = 0.523423277
  ```

  The `s = 6` value is load-bearing for the inner-miter apex of §8.9.5; using the
  rounded `0.523` instead of `0.523423277` moves that apex by ≈`4·10⁻⁵`
  (`0.85978` vs `0.85982`), above the `10⁻⁵` position-bucket granularity and so
  enough to break the A/B comparison. Where the cube corner used a closed-form
  apex, the general centre uses this stencil.

  **Convergence.** The process is bounded: `⌈log₂(max(4, target) / 2)⌉` doubling
  rounds
  (plus at most one resample), each a single linear pass — there is no fixed-point
  iteration and no tolerance. **The `max(4, ·)` is not cosmetic**: the general
  fill doubles the coarse net *before* testing against the target, so the count is
  `1` at `target = 2` where the bare `⌈log₂(target / 2)⌉` of §8.5.5.1 gives `0`.
  That is the sole target **`≥ 2`** at which the two differ (they also disagree
  vacuously at `target = 1`, which builds no grid — §8.5.5.1), it is the one (d)'s "always
  subdivides at least once" blockquote singles out, and the half-chain mask bullet
  above uses this same `max(4, ·)` form. Do not read §8.5.5.1's count as licence to
  skip the round at `segments = 2`.
  "Convergence" is to the subdivision limit surface as
  rounds → ∞, but the fill stops the moment it reaches the target resolution. The
  pinned boundary makes each round well-posed (the interior is the once-relaxed
  image of a fixed rim plus a fixed centre fullness).
