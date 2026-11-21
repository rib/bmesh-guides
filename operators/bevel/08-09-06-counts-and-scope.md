# 8.9.6 Element-count deltas

Miters change counts purely through the **extra boundverts** they add to the
ring; the fill then tiles the enlarged ring by the same §8.5 rules. Per affected
sector, relative to the sharp `s`-boundvert ring:

| Miter on the sector | Extra boundverts | Ring effect |
|---|---|---|
| Sharp (`SHARP`) | `+0` | one meet-point boundvert (the §7.6.2 baseline) |
| Outer `ARC` (reflex) | `+1` | `B_1 → B_3`, arc fill between them |
| Outer `PATCH` (reflex) | `+2` | `B_1 → B_2 → B_3`, flat patch strip |
| Inner non-sharp (non-reflex) | `+1` per non-reflex sector | `B_1 → B_3`, spread arc fill |

Because at most one sector is reflex, the outer miter contributes at most `+1`
(ARC) or `+2` (PATCH) boundverts to the whole junction, while the inner miter can
contribute `+1` for each of the several non-reflex sectors. **None of these rows
has a `segments` floor**: the boundvert additions above happen identically at
every `segments`, including `1` (§8.9.3.2(a)). The resulting
vertex / edge / face totals then follow from feeding the enlarged ring through
the fill that `segments` selects, exactly as the no-miter case does.

**At `segments ≥ 2` the totals are not a closed form** — the enlarged ring
re-tiles the whole grid, so the A/B canonical compare (§9) reads them from the
oracle. On the cube corner (`offset = 0.25`, `spread = 0.3`, three non-reflex
sectors, all mitered) the sharp → inner-`ARC` deltas measured against the oracle
are:

| `segments` | sharp `V / E / F` | inner `ARC` `V / E / F` | delta |
|---|---|---|---|
| 1 | 13 / 21 / 10 | 16 / 24 / 10 | `+3 / +3 / +0` |
| 2 | 20 / 33 / 15 | 26 / 42 / 18 | `+6 / +9 / +3` |
| 3 | 28 / 48 / 22 | 40 / 66 / 28 | `+12 / +18 / +6` |

**At `segments = 1` the totals *are* a closed form**, because the fill is a single
patch face (§7.6.3) rather than a grid. For a junction of ring size `n`, §8.9.3.2(e)
gives the junction's own contribution as `n` vertices, `n` ring edges and `1` cap
face when `n ≥ 3` (and `1` ring edge, `0` cap faces at the `n = 2` degenerate of
§7.6.3). So switching a miter on at one segment costs exactly

```text
   n ≥ 3 already:      (+Δn V,  +Δn E,  +0 F)
   n = 2 → n' ≥ 3:     (+Δn V,  +(n' − 1) E,  +1 F)
```

with `Δn` read straight off the table above (`+1` per non-sharp inner non-reflex
sector, `+1` outer `ARC`, `+2` outer `PATCH`; they add). The `+0 F` on the first
line is the load-bearing one — a `segments = 1` miter never changes the face
count on a junction that already had a cap, so a face-count-only check is blind
to it (§8.9.3.2(h)). The worked cube-corner, reflex-junction and two-edge-junction
readings are in §8.9.3.2(g).

## 8.9.7 Interaction with [P], [V-*], [L], and [W]

- **[P] placement (§8.2).** The miter never changes the **meet-point solve**;
  it adds boundverts *at* the meet-point and then slides the end ones (outer:
  neighbour planes; inner: `spread`). The base meet-point is still the §7.6.2
  pairwise offset-line crossing.
- **[V-*] fill (§8.5 / §8.3).** The miter reshapes the fill **only at the
  affected sector**, by handing the grid extra ring entries and a miter profile
  at the run's own `profile` exponent (§8.9.5's
  [exponent-scope blockquote](08-09-05-00-miter-profile.md#arc-exponent-scope) — circular only at the
  default `profile = 0.5`, and on the cell's two *sides* at the square
  sentinel). The rest of the patch is untouched.
- **[L] `loop_slide` (§8.8).** A slide moves a *boundvert* during placement; a
  miter reshapes boundverts *after* placement. Where both apply to the same
  sector, the slide runs first and the miter adjusts its output — but neither
  requires the other (§8.8.6).
- **[W] weights (§8.7).** Orthogonal: weights prescale the offset that feeds the
  meet-point; the miter acts on the resulting boundverts.

## 8.9.8 Dependency and scope

[M] depends on **[P]** (the boundvert ring) and on a **fill** existing to span
the enlarged ring — [V-ADJ] (§8.5) for the rounded grid. At `segments = 1` the
*fill-existence* half of that dependency narrows to the §7.6.3 **patch face**, so
both miters are fully implementable there with no grid at all (§8.9.3.2) —
`segments = 1` is the cheapest place to land the miter's topology and its
`spread` placement, ahead of any grid work.

**The `vmesh_method = ADJ` requirement does *not* narrow with it.** `CUTOFF` is
excluded at **every** segment count, because it is a parameter-level gate that
forces both miter modes to `SHARP` before anything is built (§8.3.0.3, and
§8.9.5's [two-halves breakdown](08-09-05-00-miter-profile.md#miters-need-adj)). A `segments = 1` miter
implementation still tests `vmesh_method == ADJ`; what it no longer needs is the
`ADJ` *grid*. Keep the two apart when reading the dependency: the narrowing is
about the fill, not the parameter.

It is the DAG stage after the fills in
[`../../bmesh-parity/prerequisites/bevel_vmesh.md`](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/bevel_vmesh.md).
What this section pins to implementable depth: the reflex/non-reflex
classification (§8.9.1), the outer miter boundvert additions and neighbour-plane
repositioning (§8.9.2), the inner miter arc-start construction and `spread`
placement (§8.9.3 / §8.9.4) including its degenerate boundary value
[`spread = 0`](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) (§8.9.5.4), the `segments = 1` patch-face
case for both miters
(§8.9.3.2), the miter profile (at the run's own `profile` exponent) and its
consumption by
the adjacency grid (§8.9.5), and the per-sector count deltas (§8.9.6). Both miters
enter the **same dispatch**, because either one **enlarges** the boundvert ring:
the **inner** miter turns each non-reflex, **non-straight** sector into a
two-boundvert arc (a three-edge cube corner, all of whose sectors qualify, becomes
a six-boundvert ring), and the **outer** miter adds `+1`/`+2` boundverts at the
reflex sector.

**"Enlarges the ring" is not "raises it above three", and an earlier form of this
sentence ran the two together.** On an `s ≥ 3` junction — which the outer miter
requires outright (§8.9.2), and which the worked inner-miter cube corner also is —
the enlarged ring does leave three behind, and the junction falls off the
closed-form tri-corner snap (§8.5.2) onto §8.5.5.5's ordinary dispatch. But the
inner miter has **no `s` gate** (§8.9.3.2(a)), so a **two**-beveled-edge junction
with exactly one qualifying sector goes `n = 2 → 3` — enlarged, and *not* above
three. That ring re-enters the tri-corner family through step 4's shortcut, which
asks only for ring valence 3 and a *not-refused* verdict. §8.5.5.5(f.5)'s
[even-`n` weld reachability box](08-05-05-05e-parity-and-profile-variants.md#even-n-weld-reachability) works exactly this case
and carries a measured witness (a cube with its `y = −1` face split along a
diagonal, two spokes beveled: the `segments = 1` patch face grows to a
**triangular** `13 V / 22 E / 11 F`, i.e. §8.9.3.2(f)'s `n' = 3` row). So what the
two miters have in common is the ring enlargement, **not** a single destination.

**What the dispatch then selects is not one grid** — and it is not chosen by the
`profile` band either. The enlarged ring is fed to the *whole*
[(f.1) dispatch](08-05-05-05e-parity-and-profile-variants.md#adj-dispatch), whose four steps are tried in order, and the
ring's own shape decides which claims it. **Two** of the four are reachable from
a mitered junction — step 1 and both halves of step 4; steps **2** and **3** are
not, and Table 1 keeps a row for each rather than omitting them, because "the table
is exhaustive over the *steps*" and "every step is reachable" are different claims
and only the first is true. (Step 2's unreachability is the *measured* one, and it
was the last to be established: see [why a mitered ring is never a pipe
ring](#miter-never-pipe) under the table.) The common case is the **general non-symmetric /
general-valence adjacency grid of §8.5.5.5** (step 4's residual: centre-fullness
seed + subdivision-relaxation stencil; §8.9.5 works the inner-miter apex through
it), but that is the residual, not the rule. So both miters are implementable against
documented fills; the remaining gap is the loopmesh implementation of those fills —
the general grid, the tri-corner family, and the profile-grid
variants (§8.5.5.5(f); the square grid's arc- and patch-sector centreline seeds are
now pinned in §8.5.5.5(f.5)'s
[arc/patch seed-input resolution](08-05-05-05e-parity-and-profile-variants.md#arc-patch-seed-inputs)) — not a missing
algorithm.

**No exponent is a gap, and the scope claim above is meant to be read literally at
every one of them.** "The miter profile at the run's own exponent, and its
consumption by the adjacency grid" covers the whole `profile` slider, not just the
circle and the square sentinel. Naming the branch takes **two** tables, because the
band and the dispatch answer different questions and an earlier single table
answered only half of each. The band decides the **chain** (and, on the residual
grid, which `fullness` branch feeds it); the [(f.1) dispatch](08-05-05-05e-parity-and-profile-variants.md#adj-dispatch)
decides **which step claims the ring**, and it runs in order regardless of band.

<a name="miter-dispatch-tables"></a>

*Table 1 — the dispatch, in order — with, for each step, whether a mitered ring can
reach it. The table is exhaustive over the **steps**; it does not claim every step
is reachable, and steps 2 and 3 say outright in their own rows that they are not
(step 2's unreachability is worked and measured in the
[blockquote](#miter-never-pipe) under the table).*

| (f.1) step | its gate, in full | whether — and how — a mitered ring reaches it |
|---|---|---|
| **1** — (f.5)'s planar parallel-offset lattice | **four** conditions: square exponent **and** beveled-edge count ≥ 3 **and** even `segments` **and** not a custom profile | the square sentinel on any beveled-edge count ≥ 3, analytic profile. The count is of **beveled edges**, so the enlarged ring neither lifts nor supplies it. A `CUSTOM` run is refused on the fourth condition even though §8.6.3.1's miter carve-out still gives its miter sectors an analytic square chain — see §8.9.5's [reduction](08-09-05-00-miter-profile.md#miter-apex-exponent-general), closing blockquote |
| **2** — the pipe branch: step 4's grid, post-snapped to the pipe profile (f.6) | the §8.3.4.1 pipe predicate, **all three** of its conditions and not two: (1) 3 or 4 beveled edges **and** a 3- or 4-member ring, bounded *independently*; (2) three *consecutive* ring members each owning a beveled spoke, with the outer two's spokes collinear through `v` — an **angle** test against `EPS_ANG = 2°`; (3) **every face in `v`'s fan** with its normal perpendicular to the pipe axis — and this one is a **dot-product magnitude tested against `1e-4`** (≈`0.0057°` off perpendicular), *not* an angle and emphatically not condition 2's window. §8.3.4.1 measures what reusing `2°` here costs: it admits hundreds of times more configurations than the reference, firing the pipe override on corners that merely turn gently. An implementor who builds the pipe test from this cell alone must build condition 3 in that form | **not reachable — and it takes conditions 1, 2 *and* 3 to say so.** Condition 1 admits the **count**: it bounds ring size and beveled-edge count independently, so a **4-member miter-split ring on a 3-beveled-edge junction** satisfies it, and that ring shape really does exist. Conditions **2 and 3 together** then exclude the ring, and each supplies a different half: condition 2 the **collinear pair** (which cuts the disk walk into two sides), condition 3 the **planarity** that makes each side span *exactly* `180°` — a collinear pair at a folded junction would not, because off the axis plane a side's chain of arcs from one pipe spoke round to its antipode only satisfies `≥ 180°`. With both in force there is **no reflex sector** (so the outer miter cannot fire) and an **even** number of inner-miter-qualifying sectors (so a firing inner miter overshoots the window: `3 → 5`, and `4 → 6` or `4 → 8`). Since the predicate is a conjunction and every real pipe junction satisfies condition 3 too, a mitered ring is *never* a pipe ring. The full argument, with the measurement and the two enumeration-scope residuals (a non-manifold spoke, and an open fan with a mid-side boundary gap), is [below](#miter-never-pipe) — read it before reinstating the old cell, which read *"reachable, and §8.3.4.1's condition 1 names this case by name"* and reasoned from condition 1 alone |
| **3** — the tri-corner family, itself exponent-dispatched | **edge bevel only** — (f.1) marks steps 1 and 3 `affect == EDGES`-only, and the §8.5.1 test hard-*refuses* a vertex-mode bevel before examining any geometry — **and** ring valence 3 **and** the §8.5.1 tri-corner test *fires*, the strict verdict, wanting three beveled edges *and* a three-edge disk | **not** from a firing miter: on a three-beveled-edge junction any firing miter leaves ring valence ≥ 4, and the `s = 2` ring that *is* valence 3 fails the strict verdict (two beveled edges) |
| **4's tri-corner shortcut** — back into the tri-corner family (square-in excluded) | ring valence 3 **and** the tri-corner test *not refused* **and** the exponent not square-in | **reachable, and this is the row easiest to miss.** The inner miter has no `s` gate (§8.9.3.2(a)), so a **two**-beveled-edge junction with exactly one qualifying sector presents `n' = 3` (§8.9.3.2(f)'s `n' = 3` row) — declined by 1, 2 and 3, accepted here. §8.5.5.5(f.5)'s [even-`n` weld reachability box](08-05-05-05e-parity-and-profile-variants.md#even-n-weld-reachability) works it with a measured witness |
| **4's general grid** — (f.3)'s fullness-seeded relaxation | the residual: whatever the gates above leave | the common case — but **not** the single shape an earlier form of this row named. **Three** families land here. (i) **Ring valence ≥ 4 that fails the pipe predicate, on an analytic non-custom profile** — the default, and the branch §8.9.5's [general-exponent reduction](08-09-05-00-miter-profile.md#miter-apex-exponent-general) works. On the miter path *every* valence-≥4 ring fails that predicate ([why](#miter-never-pipe)), so the pipe qualifier never excludes anything here; it is kept because it is the **gate's own wording** in (f.1), and dropping it would misreport the dispatch to a reader arriving from §8.5.5.5, who needs to see the test the step actually applies. (ii) **Any valence-3 ring the tri-corner predicate *refuses*** — refusal, not "doesn't apply" (which still reaches the shortcut). A `CUSTOM` run is an unconditional refusal ((f.1): a custom profile always lands on the general fullness grid, or on the pipe post-pass over it), and §8.6.3.1's miter carve-out means custom runs still *build* their miters, so mitered valence-3 rings do arrive here. (iii) **Square-in valence-3 rings**, which step 4's shortcut excludes on the exponent — vertex-mode square-in is (f.4b) by exactly this route |

<a name="miter-never-pipe"></a>

> **Why step 2 is unreachable: a mitered ring is never a pipe ring.** This is the
> one row of Table 1 whose verdict cannot be read off a count, and an earlier
> revision of the table got it backwards by trying. Condition 1 of the pipe
> predicate really does admit the count — that much of the old cell was right —
> but the predicate is a **conjunction**, and it is conditions **2 and 3
> together** that a fired miter cannot live with. The reason is geometric, not
> arithmetic, and the two conditions supply different halves of it. (An earlier
> form of this blockquote credited the whole of it to condition 2; that is the
> attribution corrected below. The verdict is untouched, because every genuine
> pipe junction satisfies condition 3 as well.)
>
> - **Condition 2 supplies the collinear pair.** Two beveled spokes collinear
>   *through* `v` fix the pipe axis and cut the junction's disk walk into two
>   **sides**, each running from one pipe spoke round to the other, with every
>   sector lying wholly inside one side or the other.
> - **Condition 3 supplies the planarity that makes each side span exactly
>   `180°`.** This does *not* follow from the collinear pair alone. A sector's
>   swept angle is the span measured **around the vertex**, accumulating absorbed
>   unbeveled legs (§8.9.1), and without condition 3 nothing holds a side's
>   intervening spokes in the plane through the axis. On the unit sphere about `v`
>   the two pipe spokes are **antipodal**, so a side's chain of arcs running from
>   one to the other only satisfies `≥ 180°` — the great-circle distance between
>   antipodes is the shortest path, and every other path is longer — with equality
>   exactly when the chain lies along a single great circle, i.e. when those
>   spokes are coplanar with the axis. A folded or saddle junction could therefore
>   carry a collinear beveled pair **and** a `> 180°` sector, and the collinear
>   pair on its own rules nothing out. Condition 3 is what removes that freedom.
>   Every fan face's normal is perpendicular to the axis, so the axis line lies
>   *in* each fan face's plane — and each such face's two spokes at `v` lie in
>   that same plane. Walk one side: consecutive faces share a spoke, and two
>   planes that both contain the axis and that shared spoke are the **same** plane
>   whenever the shared spoke is not itself parallel to the axis. So the planes
>   coincide spoke by spoke and the whole side lies in one plane through the axis,
>   whose sphere arc from pipe spoke to pipe spoke is exactly `180°`. Every sector
>   inside a side is at most that.
>
> **The two sides need not be coplanar with *each other*, and the derivation never
> asks them to be.** Each side is a page of a book hinged on the axis line; the
> junction may be genuinely folded across it, and the propagation above stops at
> each pipe spoke precisely because a pipe spoke *is* parallel to the axis and so
> licenses no join between the two sides. (A third spoke that happens to be
> parallel to the axis lands on the axis itself and stops the propagation the same
> way — and it costs nothing, because it coincides in direction with one of the
> two pipe spokes and so sits *on* one of the two antipodes: of the two sub-chains
> it cuts that side into, one spans `0°` and the other the whole `180°`, which
> still sums to the side's `180°`. That is also the near-miss for the
> supplementary-pair argument below — the pair reads `(0°, 180°)`, and §7.6.2's
> `2°` band contains **both** ends of `[0°, 180°]`, so the band still takes the
> two together and the firing count stays even.) What is fixed, per side, is only
> the `180°` arc.
>
> **How this squares with §8.9.1's warning against flat-span reasoning — the two
> sections are not in tension.** §8.9.1 is emphatic that a flattened working-plane
> normal must never stand in for a genuine incident-face normal in the signed
> reflex test, and that the flat swept angle **over**-classifies: its `216°`
> three-of-five fan is plainly reflex by span and reported inert. Three points
> keep the argument above clear of that:
>
> - the planarity it uses is **derived from condition 3's own measurement of this
>   junction's geometry**, not manufactured by flattening a folded fan. It is a
>   fact the pipe predicate has already established before the miter question is
>   asked;
> - the argument **does not need the margin at all**, in either direction, once
>   condition 3 is in hand — and this is the point to lean on, because §8.9.1 no
>   longer offers any bracket on the margin to borrow. §8.9.1's test compares
>   `cross(d_k, d_(k+1))` against a **reference incident-face normal**: the
>   forward face just past `g_k`, falling back to the back face just before
>   `g_(k+1)`. Both of those faces lie *inside* the sector being classified,
>   hence inside one side, hence — by the propagation above — in that side's own
>   plane through the axis; and both edge directions lie in that plane too. So
>   `n_ref` is that plane's normal, `cross(d_k, d_(k+1))` is parallel to it, and
>   the signed test degenerates **exactly** into the in-plane orientation test on
>   the side plane. A sector of at most `180°` in that plane reads non-reflex
>   outright. No claim about where a firing margin sits, or which way it moves,
>   is used. §8.9.1 names a **third** fallback after those two — the junction
>   vertex normal `n_v` — and it is not left unvisited here: it is reached only
>   when the sector has *neither* flanking face, i.e. spans a boundary gap in the
>   fan. The case that matters is a **bare side**, whose two flanking spokes are
>   the antipodal pipe spokes themselves. Those two spokes are the very pair
>   condition 2 accepted, and it accepted them under the *same* `2°` window the
>   straight branch applies, on the *same* through-`v` orientation, symmetric at
>   both ends of `[0°, 180°]` (the inner-miter bullet below turns on that
>   symmetry). So condition-2 acceptance **entails** the straight reading rather
>   than approximating it: §8.9.1's **straight** branch claims the sector before
>   any reflex classification is asked for — the same disqualification the
>   inner-miter bullet below applies to a bare side. (A boundary gap sitting
>   *between* other spokes is a different matter: an empty slot interrupts the
>   face-to-face propagation this bullet's planarity rests on, so it falls under
>   the enumeration-scope residual recorded at the end of this blockquote rather
>   than under the degeneration step.) This is also precisely the step the
>   non-manifold residual below qualifies, since that residual is about which
>   faces the reference normal can be drawn from;
> - it is **measured** independently anyway. The 60-station inertness reading
>   below is a direct observation of the outer miter's output, not a deduction
>   from spans.
>
> Two consequences, each independently measured against the reference:
>
> - **The outer miter is inert at every pipe junction.** No sector of a disk whose
>   two sides each span exactly `180°` can *exceed* `180°`, so no sector is reflex
>   (§8.9.1) — and a reflex sector past the firing margin is exactly what the
>   outer miter needs (§8.9.2). So the `+1` (`ARC`) / `+2` (`PATCH`) route to an
>   enlarged ring simply does not fire here: at a pipe junction `ARC` and `PATCH`
>   produce meshes canonically identical to `SHARP`, measured over four pipe rings
>   × `segments ∈ {1, 2, 3}` × `profile ∈ {0, 0.25, 0.5, 0.7, 1.0}` (60 stations)
>   by `bevel_pipe_ring_outer_miter_is_inert_flat_fan_and_straight_tube`. The
>   **reference measurement is the load-bearing one**; loopmesh reproduces it at
>   `segments ∈ {2, 3}`, and its agreement at `segments = 1` is *vacuous* — it
>   declines the outer miter there outright, a separately tracked implementation
>   gap.
> - **The inner miter fires on an *even* number of sectors — `0` or `2` on an
>   `s = 3` pipe ring, `0`, `2` or `4` on an `s = 4` one — and never on an odd
>   number.** Take the sides one at a time. A side with **no** intervening beveled
>   spoke is a single sector of exactly `180°`: *exactly straight*, so §7.6.2's
>   `θ_dir < EPS_ANG` branch disqualifies it outright (§8.9.3.2(a)'s
>   non-reflex-**and**-not-straight predicate). A side with **one** intervening
>   beveled spoke is cut into two **supplementary** sectors — `α` and `180° − α`,
>   since together they fill that side's `180°` — and §7.6.2's `2°` band is
>   symmetric at *both* ends of `[0°, 180°]`, so it calls such a pair straight
>   together or non-straight together. Never one of each. On an **`s = 3`** pipe
>   the third spoke sits on one side and the other side is bare: one supplementary
>   pair, so `0` or `2` firings and a ring of `3` or `5`. On an **`s = 4`** pipe
>   the two remaining beveled spokes fall **one on each side**, and that is
>   *forced*, not observed: condition 2 requires the collinear pair to be the
>   outer two of three **consecutive ring members**, so on a 4-member ring exactly
>   one member sits between them on one side, and the fourth member necessarily
>   falls on the other. (Read that as a statement about **ring** position, never
>   disk position — on the measured `triangulated_fan(12)` cross the two collinear
>   spokes are *six* disk slots apart and two ring members apart. Conflating the
>   two indexings is exactly what §8.3.4.1's condition-2 note and this
>   blockquote's closing ring-**member** paragraph exist to police.) So the
>   `s = 4` pipe has *two* supplementary pairs, each all-or-nothing and each firing independently
>   of the other, so `0`, `2` or `4` firings and a ring of `4`, `6` or `8`. (The
>   measured fixtures realise the `2` and `4` stations — an `s = 4` pipe ring with
>   *one* pair firing, ring `6`, is what the independence argument permits, not a
>   station anyone has read. It changes no verdict: `6` is outside condition 1's
>   window for the same reason `8` is. An earlier form of this bullet gave the
>   `s = 4` outcome as `8` alone and so read as an exhaustive enumeration when it
>   was not.) Pinned by
>   `bevel_pipe_ring_inner_miter_splits_two_sectors_never_one_flat_fan_and_straight_tube`
>   and, across 35 stations of the free parameter, by
>   `bevel_pipe_ring_inner_miter_never_splits_exactly_one_sector_third_spoke_sweep_flat_fan`
>   (the third spoke swept over a 72-spoke fan). That sweep walks `5°` to `175°`
>   in `5°` steps and so never enters §7.6.2's `2°` band at either end: it
>   witnesses the "`2`, never `1`" arm at every station, while the "`0`" arm is
>   the band's own arithmetic rather than a measured station. Here too the
>   reference measurement is the load-bearing one — loopmesh is pinned against it
>   at `segments = 1` only, because at `segments ≥ 2` it declines the inner miter
>   on every all-convex junction (a diagnosed implementation gap carried by the
>   `#[ignore]`d sibling
>   `bevel_pipe_ring_inner_miter_declines_at_multi_segment_flat_fan_and_straight_tube`),
>   and the reference's own split counts are the same at `segments ∈ {2, 3}` as at
>   `1`.
>
> **Both doors are therefore shut, and they are different doors — but the second
> door has two leaves, and an earlier form of this paragraph named only one.**
> Split on condition 3. A ring at a junction satisfying conditions 2 **and** 3 —
> a genuine pipe geometry — that is *also* mitered has **5** members (an `s = 3`
> pipe, its one supplementary pair firing), or **6** or **8** (an `s = 4` pipe,
> one or both of its two pairs firing). Read that enumeration as what it is: it
> covers `s ∈ {3, 4}` only, because those are the only beveled-edge counts
> condition **1** admits in the first place — an `s ≥ 5` junction is turned away
> on the count before any of this is asked, whatever its ring does. Within that
> scope every listed outcome is outside condition 1's
> `{3, 4}` window, so it fails condition **1** on the count. A **4**-member
> miter-split ring — the shape condition 1 admits — is therefore never one of
> those, and so it fails condition **2** (no collinear pair at all) *or*
> condition **3** (a collinear pair at a junction folded enough that a side
> accumulates past `180°`, where nothing above excludes the outer miter and a
> 3-member ring can reach 4). Either way it fails the predicate, which is all the
> conjunction needs. The same split governs the "**5** members" clause: `5` is
> what a *pipe-geometry* `s = 3` ring reaches, and a folded `s = 3` ring carrying
> a collinear pair is not constrained to it. This holds at every exponent and at
> both `segments` parities, because neither miter's *admission* reads either of
> them (§8.9.3.2(a), §8.9.2).
>
> **Where the *parity* of the firing count is load-bearing, and where it is not.**
> Only the `s = 3` branch needs it. There a single firing would leave a 4-member
> ring, landing exactly inside condition 1's window, and it is the supplementary
> pair's all-or-nothing behaviour that rules that out. On the `s = 4` branch no
> parity argument is required at all: the ring already has 4 members, so *any*
> firing whatsoever takes it to 5 or more, and `6` and `8` are outside the window
> for the same reason `5` is.
>
> **Two residuals, and both are scope on condition 3's own enumeration.** Condition 3 does not
> test every face incident to `v`: it walks the disk slots and reads **one forward
> face per slot** (§8.3.4.1 condition 3). On a **closed manifold** fan the two
> descriptions coincide, and the propagation above is a statement about the
> junction's real geometry. Two shapes fall outside that. At a **non-manifold**
> spoke — radial ≥ 3 — the faces
> the walk never reaches are never constrained, so what the argument establishes
> there is the planarity of the faces *the reference's own enumeration visits*,
> not of the full fan. That is the right scope for reproducing the reference, and
> §8.9.1's sector classification reads the same one-face-per-slot disk walk for
> its reference normals — but §8.9.1's fallback to the *back* incident face can
> reach a face condition 3 never tested, so the derivation is not airtight at a
> non-manifold pipe junction, and every fixture measured below is manifold. Treat
> that corner as carried by the reference's enumeration rather than by full-fan
> geometry, and do **not** "repair" condition 3 into a full face iteration to
> close it — §8.3.4.1 records why that is a divergence, not a fix.
>
> The second shape is an **open** fan with a boundary gap sitting *between* two
> spokes of one side (not at a pipe spoke). Condition 3 skips such a slot, so the
> gap costs the junction nothing at the predicate — but it also breaks the
> face-to-face chain the planarity propagation walks, leaving the sub-chains
> either side of the gap each planar through the axis without being forced into
> the *same* plane. The `180°` bound for that side is then not established by the
> argument above. No measured fixture presents that shape — the pipe rings below
> are closed fans (a fully triangulated 12-spoke fan, and the interior ring vertex
> of a quad tube) — so it is recorded here as scope, not as a divergence;
> the bare-side gap between the two antipodal pipe spokes is a different and
> harmless case, handled by the straight branch in sub-argument (b) above.
>
> **Two controls keep the negative from being vacuous.** The 4-member miter-split
> ring is not a fiction: a `0°/90°/150°` reflex fan takes an outer `ARC` for
> exactly `+1` boundvert at `segments = 1`. That control is a **reference-only**
> reading — at `segments = 1` loopmesh builds no outer miter to read — and its
> cross-backend half is taken at `segments = 2` instead. And the pipe branch is
> genuinely live at the junctions used above — condition 3's `1e-4` dot-magnitude
> window is sharp enough that a `2·10⁻⁶` world-unit tilt of the fan flips it, and
> the two sides of that flip differ by ≈13 000 position quanta. The miter fill
> misses step 2 because the miter and the pipe cannot coexist, not because the
> fixtures were too weak to reach it.
>
> **What this buys an implementation.** A fill written for a mitered ring need
> never consult step 2 — that omission is correct *by unreachability*, and the
> unreachability rests on conditions 1 ∧ 2 ∧ 3 above, not on any detail of how
> the pipe search is coded. §8.3.4.1 condition 2's ring-**member** walk is worth
> implementing as written for a separate and narrower reason, and it is worth
> stating what that reason is and is not. It is *not* a bogus angle reading, and
> it is *not* a spurious firing: the search is a **cyclic** sweep over candidate
> starts, so on a ring where a spokeless **miter-minted arc start** sits between
> the two members owning a collinear pair, the reference declines that triple on
> its middle member and then reaches the *same* pair from a later start (the
> collinearity test is symmetric in the triple's two outer members). What a
> predicate that indexes a beveled-spoke array by ring position gets wrong is
> therefore the **anchor**: it halts at the earlier triple and returns a boundvert
> two members away from the reference's. Whether that displaced anchor is
> observable in the resulting fill is not established here. It is in any case no
> route back into step 2: by the enumeration above, a 4-member mitered ring
> carrying a genuine collinear pair fails condition **3**, which the member walk
> and the array walk evaluate identically.

*Table 2 — the band, on a ring that reaches step 4's general grid*, ordered **up
the slider from its concave floor**: §8.6.2's map continues below `0.25` into the
concave notch and bottoms out at `profile = 0`, so a band table that starts at the
straight chamfer silently drops the lower half of the slider. (On a ring that
step 1 or step 4's shortcut claims — step 2 claims no mitered ring at all,
[why](#miter-never-pipe) — the band still fixes the chain; the interior
kernel is that step's, not this column's.)

| band | arc / inner chain | the residual general grid's seed |
|---|---|---|
| `profile = 0` (`r = 0`, square-in — §8.6.2's snap puts *exactly* `0` here) | not a curve: two straight legs running *in* to the sector's inner point and back out, per §8.6.4's square-in sampler with its `√2` odd-`segments` correction | (f.3) branch **F3** evaluated at `profile = 0`, hence **negative** — `≈ −0.6266 − 3·10⁻⁶·n` (even), `≈ −0.6060 + 1.52·10⁻⁴·n` (odd), `n` here being the **segment count** in (f.3)'s sense and not the ring size — which seeds the coarse centre on the *far* side of the boundvert centroid from `v`, i.e. pushed **into** the corner (§8.5.5.5(f.4b) step 2). Do not clamp it to `[0, 1]`. **Dispatch-relevant twice over**: this is the one exponent step 4's tri-corner shortcut *excludes*, and the one (f.4) splits by affect mode. Live on the miter path and A/B-pinned by `bevel_edge_outer_miter_arc_square_in_profile_reflex_junction` (with a documented one-quantum bucket-edge straddle at `segments = 3`). The **inner** cap's apex fan at `r = 0` is separately tracked as a winding divergence on the implementation side, not a gap in this row |
| `0 < profile < 0.25` (`0 < r < 1`, curved concave) | §8.6.4's solved even-chord chain at that `r`, mapped by §8.9.5's `P(u, v)` exactly as the convex curved row below — the exponent drops below `1` but the sampler does not change | (f.3) branch **F3**'s parity fit, same two fits as the convex band, returning a **negative** `fullness` throughout (F3's zero crossing sits at `profile ≈ 0.256`, just *above* the straight anchor, so the whole of this band is inward-seeded) |
| `profile = 0.25` (`r = 1`, line) | the plain chord `B_1 → B_3` (§8.9.5) | (f.3) branch **F2**'s `fullness = 0` — the planar cap |
| genuinely curved (`0.25 < profile < 0.95`, `profile ≠ 0.5`) | §8.6.4's solved even-chord chain at that `r`, mapped by §8.9.5's `P(u, v)` (§8.9.5.1's substitution rule) | (f.3) branch **F3**'s parity fit (even/odd `segments` are separate fits) |
| `profile = 0.5` (`r = 2`, circle) | the quarter circle | (f.3) branch **F2**'s circular table |
| `profile ≥ 0.95` (square sentinel) | the two cell sides through the corner ([square-sentinel law](08-09-05-00-miter-profile.md#arc-square-sentinel)) | *this band usually never gets here:* at even `segments`, beveled-edge count ≥ 3 and an analytic profile, table 1's **step 1** takes the cap to (f.5)'s planar lattice first, seeded per its [arc/patch seed-input resolution](08-05-05-05e-parity-and-profile-variants.md#arc-patch-seed-inputs). At **odd** `segments` (or under a custom profile) step 1 declines and the ring does land here |

Three consequences an implementation should read off the pair. First, **the band is
not what routes the ring.** On an **analytic, non-custom** ring of **valence ≥ 4
that fails the pipe predicate** — family (i) of Table 1's last row — the
square-sentinel row is the sole diversion off (f.3)'s general grid, and that
diversion is step 1's, taken on the **beveled-edge** count, which a miter does not
change. (Families (ii) and (iii) of that row — a *refused* valence-3 ring, and
square-in — reach the same grid through a different door, and for them the
square-sentinel row is not in play at all.) Off that ring shape the band is *almost*
never in charge — and "almost" is the word, because two earlier "at *every*
exponent" claims here were each wrong at an endpoint:

- a **pipe** junction takes step 2 at every exponent **except the square
  sentinel**. A pipe carries 3 or 4 beveled edges, so at `profile ≥ 0.95` with even
  `segments` and an analytic profile it satisfies step **1** as well — and that is
  precisely the collision [(f.1)'s preamble](08-05-05-05e-parity-and-profile-variants.md#adj-dispatch) names when it says the
  order is load-bearing and the square grid wins. At odd `segments`, or under a
  custom profile, step 1 declines and step 2 has it back. **That whole bullet is
  about *un-mitered* rings, and an earlier form of it said "a mitered pipe
  junction", which names nothing:** no mitered ring passes the pipe predicate at
  all ([why](#miter-never-pipe)), so within this section's mitered-ring framing the
  step-1-versus-step-2 collision is a fact about the dispatch order, not a
  destination a miter can reach;
- an inner miter's `s = 2` / `n' = 3` ring takes step 4's tri-corner shortcut at
  every exponent **except square-in** — the shortcut's own `r != EXP_SQUARE_IN`
  condition sends `profile = 0` to the general grid instead — and at **no**
  exponent under a **custom** profile, where the tri-corner predicate's
  unconditional refusal does the same. Where the shortcut *does* claim it: at a
  curved exponent it lands on (f.2)'s smooth unit-octant grid, and at the square
  sentinel with even `segments` on (f.5)'s three flat unit squares (via **step 4**,
  not step 1, whose beveled-edge gate this ring fails).

Second, nothing in any row is miter-specific: the ring is handed to the ordinary
dispatch and the only miter contribution is the extra boundverts and the arc chain,
both of which are exponent-general already. Third, the *only* exponent-dependent
inputs to step 4's general branch are the raw coarse mids (via `m = √profile`) and
the `fullness` scalar — worked across the band in §8.9.5's
[general-exponent reduction](08-09-05-00-miter-profile.md#miter-apex-exponent-general), where all three analytic
rows are reproduced from one constant set against the oracle (pinned by
`inner_miter_arc_apex_follows_the_collapsed_general_grid_blend` and
`inner_miter_arc_bulge_tracks_the_user_profile_exponent` in
`bevel_miter_analytic_exponent.rs`). So "the curved analytic miter cap is
undistilled" is not a live statement about this section; the branch it would have
to name is **step 4's general grid → (f.3) F3, for a valence-≥4 non-pipe ring**,
and that branch is pinned.
