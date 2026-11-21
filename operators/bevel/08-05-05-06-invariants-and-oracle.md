# 8.5.5.6 Tier-2 invariants and the A/B comparison (cube corner)

Because the interior is non-unique (§8.5.5.2), the larger-`segments` cube corner
is pinned by **invariants**, not strict isomorphism (the mode-2 split of
`bevel_vmesh.md`). The properties a correct fill must satisfy, all
implementation-independent:

1. **Boundvert ring (strict, [P]).** The three ring corners are the §7.6.2
   meet-points `v + offset·(d_a + d_b)` over the three edge-direction pairs —
   present exactly, segment-count-independent.
2. **Superellipsoid membership.** Every corner-grid vert (boundverts, chain
   samples, interior) lies on the corner superellipsoid — distance `R` from `c`
   for the default sphere, within tolerance. A misplaced grid vert is caught here.
   The corner-grid verts separate cleanly from the per-edge strip verts: the grid
   verts all sit at `R = offset` from `c`, while the nearest strip cross-section is
   several `offset` away, so a simple "within a few `offset` of `c`" test isolates
   the patch unambiguously.

   **This invariant does *not* mean the rim carries the raw even-angle samples.**
   It is easy to read "every chain sample is on the sphere" as "the resample of
   §8.2.2.1.1 must not run on the cube corner" — that inference is **wrong**, and
   it was a live contradiction in this guide until the oracle settled it. The
   resample *does* run here; it lands the sample on a chord, *inside* the sphere;
   and §8.5.5.3's snap — which covers the emitted boundary, not just the interior
   — projects it radially back **out** onto the sphere. What survives the round
   trip is a sample that satisfies this invariant while sitting at a **shifted arc
   angle**: at `segments = 3`, `29.95660°` rather than `30°`, some `1.894e-4`
   world-units (≈19 quanta) from the raw sample. This invariant is blind to that
   shift by construction — both points are at radius `R` — which is precisely why
   §8.2.2.1.1's read-out table and the oracle-side pin
   `adj_cap_rim_tri_corner_resamples_then_snaps_onto_superellipsoid` exist. Do not
   treat "my rim is on the sphere" as evidence the rim is right.
3. **Grid vert / face counts.** The corner-grid vert count, face count, and
   per-face corner-count histogram follow the `segments` / valence construction
   (and agree across backends for the deterministic doubling path; the resampling
   path keeps the counts even where it perturbs interior positions).
4. **Centre parity (§8.5.5.4).** Even `segments` → a welded apex vertex at
   `c + R·normalize(v − c)` and no central face; odd `segments` → no apex vertex
   and exactly one central `s`-gon face. This is the load-bearing odd/even
   contrast.

These are scaffolded by
`bevel_edge_multisegment_adj_cube_corner_segments_3_central_ngon` (odd) and
`bevel_edge_multisegment_adj_cube_corner_segments_4_welded_apex` (even), with the
parity contrast
`bevel_edge_multisegment_adj_cube_corner_odd_even_central_parity_differs`. The
strict-isomorphism `segments = 2` pin (§8.5.4) stays the forced base case below
them.

## 8.5.5.7 Tier-2 invariants for the general ring

The general non-symmetric / general-valence fill (§8.5.5.5) is **even more**
non-unique than the cube corner: the fullness centre is a fit constant, the
subdivision interior is a smoothing, and the **interior grid resample kernel**
(§8.5.5.5(d) — the bilinear read-back of the *dense interior grid* at a
non-power-of-two target) is a free choice. So it too is pinned by **invariants, not
isomorphism** — but the cube-corner property list of §8.5.5.6 must be relaxed where
it assumed symmetry.

> **Two different things are called "the resample" — keep them apart.** The
> §8.5.5.5(d) **interior grid** resample (dense grid → target grid, bilinear within
> each source quad) is a genuine **free choice**: a different interpolation kernel
> moves interior samples inside the Tier-2 band defined below, and that is what makes
> this subsection's invariants-not-isomorphism framing necessary. The §8.2.2.1.1
> **boundary** resample (each ring-edge chain's profile → its emitted rim samples, by
> chord fraction along a row of the source net — the source polyline itself whenever
> `j*_rim = 0`, [`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate)) is the opposite: it is
> **deterministic and strictly pinnable**, a fixed chord-length reparametrisation of a
> fixed row with no free choice in it, and a wrong boundary is a **hard A/B failure**,
> not Tier-2 noise. Note that the two resamples share a *kernel* and differ in
> *licence*: the boundary row is read by the same bilinear kernel as the interior, and
> what it lacks is permission to substitute a different one. Nothing in this
> subsection licenses deviation on the emitted boundary. On
> *this* fill it is also the **last** word on the rim: there is no superellipsoid,
> so §8.2.2.1.1 step 4's snap does not run and the emitted rim is the bare chord
> point (§8.5.5.5, "The emitted boundary"). Emitting the raw even-angle chain here
> instead is ≈490 quanta off at `segments = 3` — **≈61×** the Tier-2 band below,
> and invisible to every invariant in this subsection.
>
> **The Tier-2 band, defined once.** The canonical form buckets positions at `10⁻⁵`
> world-units (§9, [`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md)); one such bucket
> is a **quantum**. The **Tier-2 interior band** is `≤ 8` quanta (`≈ 8·10⁻⁵` world
> units): the observed spread between admissible interior kernels on a symmetric /
> near-congruent ring at the offsets these fixtures use. An interior vertex within
> that band of the oracle is accepted (`assert_approx_isomorphic`); anything beyond it
> is a real divergence to be diagnosed, not tolerated. This is the band §8.5.5.5(d)
> and §8.9.5.1 cite; it applies to the **interior** only, and only to a symmetric /
> near-congruent ring (see below).
>
> **The band is not a licence to reparametrise.** The Tier-2 freedom is the
> interpolation *kernel* — how the dense grid is read **between** its samples. Where
> each target sample is read **from** is not free: it is §8.5.5.5(d)'s chord-fraction
> pair, and getting it wrong is an ordinary divergence that merely happens to be small
> at high `segments`. The known instance is the even-`segments` mid coordinate
> ([§8.5.5.5(d)](08-05-05-05d-non-power-of-two.md#even-mid-index)), which exceeds this band on a skewed ring at low
> counts and falls back inside it as `segments` grows — so a diagnosis that reads only
> the worst gap at one large count will mis-file it as kernel noise. Its sawtooth in
> `segments` is what separates the two.
>
> **Whether it exceeds the band depends on `offset`, on `profile` *and* on the miter
> row you read, so quote all three with the claim.** The displacement is linear in
> `offset` and varies by ≈`2×` across the profile range (both §8.5.5.5(d)), so the same
> ring sits either side of `8` quanta on those two parameters alone.
>
> - On the `offset = 0.2`, `profile = 0.5` arm this note was first written for, the
>   reflex ring's **`miter_inner = SHARP`** row reads `14 / 8 / 4 / 2` at
>   `segments = 6 / 10 / 12 / 14` and so exceeds the band at `segments = 6` **only**.
>   The *same* ring at the *same* offset with **`miter_inner = ARC`** (`spread = 0.1`)
>   reads `31 / 15 / 8 / 4` — exceeding at `6` and `10`, and merely *tying* the band
>   at `12`. Cite the miter row, not just the ring.
> - On the `offset = 0.8`, `profile = 0.7` flat fan of §8.5.5.5(d)'s measurement (2)
>   it exceeds the band at every even count from `6` to `22` **bar the powers of two
>   `8` and `16`**, and re-enters it at `24`, where it reads exactly `8` — the band's
>   inclusive edge. Both powers of two are exactly `0` by §8.5.5.5(d)'s zero set
>   (source table = target table). `16` appears in that subsection's published table
>   reading `1`, which is the quantum floor rather than a non-zero; **`8` does not
>   appear in it at all** — it is simply absent from the sampled counts, so nothing
>   in the table catches a claim that forgets it. It is easy to write "bar the
>   power-of-two `16`" here and be wrong for that reason alone.
>
> **The two readings are mutually consistent once both parameters are applied**, which
> is worth doing because it is good corroboration for the linearity and profile
> figures: `14` quanta × `4` (offset `0.2 → 0.8`, linear) × `2.07` (profile
> `0.5 → 0.7`, from §8.5.5.5(d)'s own profile sweep) ≈ `116`, against a measured `114`.
> That agreement is why the two rows can be quoted side by side at all; what neither
> generalises to is "any skewed ring".

> **The (d) resample is symmetry-preserving — it introduces no asymmetry *of its
> own*. That is not the same as "a symmetric ring's cap is symmetric", and on a pipe
> ring it is not.**
>
> Scope this heading carefully; its body ends by establishing the opposite of the
> naive reading. What is claimed is only that **(d) is not the culprit**: feed it a
> mirror-symmetric control net and it returns a mirror-symmetric interior. The cap
> around it can still be legitimately non-mirror-symmetric, and on the fills covered
> here it is, from **two** other rules — §8.5.5.5(c)'s
> [half-chain mask](08-05-05-00-general-grid.md#half-chain-mask) (first half of each chain, stencil input only)
> and §8.5.5.5[(f.6.1)](08-05-05-05f6-pipe.md#pipe-replant-window)'s pipe replant window (second half of
> each chain, written through to storage). "The ring is symmetric, therefore the cap
> must be" is exactly the inference this blockquote exists to break.
>
> **The two attributions do not have equal standing — do not quote them as if they
> did.** (f.6.1)'s rim half is a *derived* rule: the slot range follows from the net's
> own index canonicality and the count law is asserted per-sample by the oracle pins.
> (c)'s interior half is an **attribution by fingerprint plus independent reproduction,
> not a mechanism trace** — no pin walks a stencil value from the mask to a named output
> vert. The full statement of what is and is not established, including which axes
> discriminate and which merely corroborate, is
> §8.5.5.5's [strength note](08-05-05-05f6-pipe.md#pipe-interior-residual-strength); read it before restating
> "(c) accounts for the interior" as settled fact.
>
> > **Retraction (2026-07-27).** An earlier revision of this blockquote offered
> > "two faithful forms" of the (d) read-back — a raw-profile chord-fraction axis
> > *and* "the source-boundary chord-length axis over the `−1/6`-sharpened
> > subdivided boundary the oracle actually stores". **The sharpened boundary is
> > not a source of the read-back at all.** The sharpening tap of §8.5.5.5(c)
> > touches only the *stencil input* — see that bullet's scope limit, "[the mask]
> > never [changes] the boundary row the grid stores; it therefore has no bearing
> > on what the rim is emitted as" — and each round ends by re-pinning the whole
> > output boundary row from the profile chain at `N_out`, so no sharpened value
> > ever survives into storage. **The stored boundary row — row `0` of the source
> > net, which is what the `k` axis reads along — is therefore the *raw* profile
> > chain**: exactly §8.2.2.1.1 step 3's `Q_m` with its chord-length accumulation
> > `g_m`. (That is a statement about the *contents* of the source net, not about
> > how many axes read it. §8.5.5.5(d) is a genuinely **two**-axis read, and its
> > `j` axis reads interior rows of that same net — see [the two-axis
> > kernel](08-05-05-05d-non-power-of-two.md#two-axis-kernel). What the retraction denies is a *second, sharpened*
> > polyline, not the second axis.) This matters because it is the question an
> > implementor must answer while wiring the tap — *does it write back to the
> > stored rim?* — and the answer is **no**; a wrong emitted rim is the **hard A/B
> > failure** this subsection's opening blockquote sizes at ≈490 quanta at
> > `segments = 3`, not Tier-2 noise.
>
> Feed the §8.5.5.5(d) read-back — over the source net just named, whose
> boundary row is the raw profile chain — a mirror-symmetric
> per-sector control net — mirror-paired boundverts, mirror-paired chain profiles, a
> mirror-invariant fullness centre — and the interior it emits is mirror-symmetric to
> within a **couple of quanta** (the residue is the oracle's own interior-fraction
> interpolation snap, the same jitter its small centre-placement epsilon offset rides). The resample's
> `j`-axis-reads-the-previous-ring directionality does **not** break the symmetry,
> because on a symmetric ring the previous and next rings carry the same chord-fraction
> distribution.
>
> **Consequence for diagnosis.** If two backends' caps on a *collinear / pipe* ring
> (§8.5.5.5(f.6)) disagree by *tens or hundreds* of quanta with a clean
> mirror-symmetry-break signature — one backend's cap perfectly uniform along the tube,
> the other's cross-section drifting station-to-station — the divergence is **not** in
> the (d) chord-fraction parametrisation, and it is **not** anything upstream in the
> collinear sector's profile construction either — nor is it §8.5.5.5(c)'s
> [half-chain mask](08-05-05-00-general-grid.md#half-chain-mask), the nearest-looking competing rule (that one
> masks the **first** half of each chain, is confined to the *stencil input* and never
> reaches storage, and *strengthens* with resolution — the masked share **shrinks** from
> `1/1` at `N_in = 2` through `2/3` and `4/7` toward ½, so the share of the interior
> escaping the mask grows from `0` to `1/3` to `3/7` — instead
> of vanishing at 8; its **mask** is also
> inert at the `N_in = 2` coarse resolution `segments = 3` uses, where this divergence
> is at its largest). It is the **pipe replant's slot range**:
> §8.5.5.5[(f.6.1)](08-05-05-05f6-pipe.md#pipe-replant-window). The replant's `j ≥ 1` canonical block
> reaches, through the net's `(i, j, 0) ≡ (i − 1, 0, n − j)` aliasing, into the
> **second half of every ring chain** — so on each chain the samples above `⌊n/2⌋` are
> pushed back out onto the station cross-section and the samples at or below it keep
> their chord point. Sample `k` and sample `n − k` are mirror partners — on the **same**
> chain under a transverse mirror, on the **other** pipe-edge chain under an axial one,
> which swaps the two chains and hence their stations — and exactly one
> of the pair moves, so the oracle's pipe cap is *legitimately* non-mirror-symmetric on
> a symmetric tube while a whole-rim (or no-rim) replant produces the prettier uniform
> cap and diverges.
>
> Two fingerprints identify it, and both are checkable without reading any internal
> structure.
>
> - **It vanishes at 2 and at every power-of-two `segments` ≥ 4 — for two different
>   reasons, and the distinction matters if you code a gate off it.** At
>   `segments ∈ {4, 8, 16, …}` §8.2.2.1.1's gate part (i) declines, the rim is raw, and
>   a pipe junction's raw rim is already on its own station's cross-section, so the
>   replant is the identity on it. At `segments = 2` part (i) does **not** decline — this
>   cap is a **general** one, and the general fill is the fill that carries §8.2.2.1.1
>   step 1's `max(4, ·)` source-resolution floor (part (i) calls it a general-fill fact,
>   not a shared one), so
>   `N = 4 ≠ segments` and the chain resamples `4 → 2` — and what spares the rim is
>   instead that the
>   replant's index window is **empty** at that count. (Both clauses are stated for the
>   **general**-cap pipe, the case (f.6.1) works; a pipe junction that clears the §8.5.1
>   tri-corner band builds its cap on a different base grid — (f.2)'s octant grid — which
>   is what both clauses' premises are read off, so it is out of scope there. The reason is
>   *not* "step 4 re-projects its rim": at the counts clause (B) names, step 4's snap is the
>   identity on the rim. See (f.6.1)'s scope note.)
>   Writing this fingerprint as the
>   single clause "power of two ⇒ raw rim" is wrong at `segments = 2` and will mis-gate
>   an implementation there.
> - **At every other count the number of misplaced rim verts is exactly
>   `⌈segments/2⌉ − 1` per affected chain** — `2·(⌈segments/2⌉ − 1)` on a straight tube,
>   whose only affected chains are the two pipe-edge ones. The magnitude is the source
>   polyline's **chord sagitta** at resolution `N = next pow2 ≥ max(4, segments)`, so it
>   falls as `O(1/N²)`. In the max-component norm (f.6.1)'s ladder uses throughout, the
>   measured worst gaps are `231` quanta at `N = 4` (`segments = 3`), `67` at `N = 8`
>   (`segments ∈ {5, 6, 7}` — it is the `67 / 13` pair at `segments = 7`, *not* the `59`
>   an earlier revision quoted here) and `16` at `N = 16` (`segments = 9`); the ratios
>   `231/67 = 3.4` and `67/16 = 4.2` bracket the ≈4 the sagitta law predicts. The
>   magnitude is keyed to `N`, not to `segments`, **and only among counts the two
>   clauses above leave visible** — `segments = 4` also runs at `N = 4` and diverges by
>   zero.
>
> §8.5.5.5[(f.6.1)](08-05-05-05f6-pipe.md#pipe-replant-window) works the full `segments = 2 … 9` ladder and
> names the oracle pins the figures come from.
>
> **Retracted (2026-07-27): the "collinear-sector profile-plane handedness" account.**
> An earlier revision of this blockquote attributed the same symptom to the oracle
> re-planing each pipe sector with a fixed rotational handedness, so that its two axial
> sectors' curved profiles were not exact mirrors, and concluded the gap was an
> internal-structure artifact with no nameable rule. That conclusion was reached by
> elimination at `segments = 3` alone and is **wrong**.
>
> **Be precise about which quantity refutes it, because it is not a cross-backend one —
> and it is not the unfiltered mirror-break count either.**
> The refuting sweep is an **oracle-only** measurement: it re-runs the same junction
> across `segments = 2 … 9` and counts, in the oracle's own output, the cap vertices
> whose image under the tube's mirror is **absent** — the *mirror-break count* —
> **restricted to the replant's own footprint**, i.e. to breaks whose gap has no
> component along the pipe axis (the pins realise that as a zero axial gap component on
> the valence-3 arm and as membership of a pipe station `z = 2 ± offset` on the
> valence-4 one). *That* count is `0` at 2, 4 and 8 and `4·(⌈segments/2⌉ − 1)` everywhere
> else. **Do not quote the law without the restriction.** The *unfiltered* count is not
> zero at 8: the same cap carries a second, unrelated asymmetry in its **interior**,
> `86` quanta at `segments = 8`, which moves verts *off* their stations and belongs to
> §8.5.5.5(c) — see §8.5.5.5's [interior-residual blockquote](08-05-05-05f6-pipe.md#pipe-interior-residual).
> The A/B sweep
> is *not* what moved here: the cross-backend arms run at `segments = 2` and `8` — both
> pass, the latter because clause (B) makes the window inert there — and at `3`, which is
> `#[ignore]`d on this very divergence. The refutation is
> nonetheless sound as an oracle argument, and needs no second backend — but the
> filtering step has to be given explicitly, because a reader who assumes the filter
> hides the refuting evidence will not trust it:
>
> - **A fixed profile-plane handedness is *not* filtered out — but read that off the
>   *valence-4* arm, and say which reading of the account you are refuting.** The two
>   arms do not behave alike here, and the two readings of the account come apart in
>   opposite directions, so a single unqualified sentence cannot carry the step.
>   - **The account as originally stated** puts the handedness in the **sector profile
>     construction**. Take it to the **valence-4** junction: both of its pipe-edge chains
>     lie *entirely* in the two constant stations `z = 2 ± offset` — the two boundverts
>     flanking each chain, and the on-edge mid with them, all sit at the same `z` — so
>     *any* displacement of a sample within its own cell is an **in-station** displacement,
>     and that arm's footprint filter is precisely station membership. Such breaks
>     therefore land **inside** the filter at every count, exactly where that sweep is
>     looking; it would break the mirror everywhere, and the arm's measured filtered zeros
>     at 2, 4 and 8 rule it out.
>   - **Do *not* run the same step through the valence-3 arm.** Its pipe-edge chains do not
>     lie in a station: the chain crossing the up-axis edge runs from the 180°-sector
>     boundvert at `z = 2` to the boundvert between the up-axis and circumferential sectors
>     at `z = 2.2`. That is exactly why that arm filters on a **zero axial gap component**
>     rather than on station membership (see the measured half's filter note). A handedness
>     in the sector profile construction displaces samples inside a *tilted* cell plane,
>     generically with a `z` component — so on that arm the filter would discard the very
>     breaks the refutation needs. The valence-3 zeros are not evidence against this
>     hypothesis; the valence-4 zeros are.
>   - **Under the narrower reading** — the handedness sitting in the **replant's own** cell,
>     whose control points are projected along the axis and so *are* genuinely in-station —
>     the `segments = 2` zero refutes nothing on either arm — but for a **different reason
>     on each arm**, and the two are not interchangeable. At that count the replant's
>     domain is the welded centre alone (clause (A): the rim window is empty). On the
>     **valence-3** arm the centre lies in that arm's own mirror plane, the axial `z = 2`,
>     and a reflection fixes its own plane pointwise, so displacing the centre within that
>     plane cannot break the mirror. Do **not** carry that sentence across: the
>     **valence-4** arm's mirror is the transverse `y ↦ −y`, and a displacement that is
>     in-station — one that stays in `z = 2` — can perfectly well move the centre in `y`
>     and break *that* mirror. What makes the valence-4 zero uninformative is its
>     **footprint filter** instead: the centre sits at `z = 2`, which is neither of that
>     arm's two stations `z = 2 ± offset`, so the filter discards it before any mirror test
>     runs. Under this reading the refutation rests on the valence-4 zeros at **4 and 8** —
>     where the window is non-empty and a wrongly-handed replant would move the rim off the
>     mirror. That is still decisive.
> - **A whole-rim or no-rim replant** breaks the mirror at **none** of the counts, so the
>   measured filtered non-zeros at 3, 5, 6, 7 and 9 rule that out.
>
> Only (f.6.1)'s slot range produces both. There **is** a
> nameable rule; it is stated there, in quantities any implementation already owns
> (`segments`, the sub-patch index, `j`, `k`). The sweep is no longer prose: it is
> `bevel_pipe_replant_window_breaks_axial_mirror_valence3_straight_tube` and
> `bevel_pipe_replant_window_breaks_transverse_mirror_valence4_straight_tube`
> (`bmesh-compat-tests/tests/op_bevel.rs`), which run every count `2 … 9` on both
> valences and assert both the count law and the per-pair magnitudes.
>
> One derivation step to keep straight when reading those pins: what they assert is the
> **`4·(⌈segments/2⌉ − 1)`** mirror-break count **within the replant's footprint** — the
> restriction stated above, which travels with the law and is no more optional in this
> sentence than in any other — not the `2·(⌈segments/2⌉ − 1)` *moved
> sample* count this blockquote's second fingerprint quotes. The latter follows from the
> former by (f.6.1)'s pairing argument — each moved sample strands both itself and its
> unmoved mirror partner, so breaks are exactly twice moved samples — and is not
> measured directly, because a position-only observer cannot tell which member of a
> stranded pair was the one that moved.

**The centre apex is *not* a free choice — it is a deterministic subdivided Sabin
extraordinary centre.** The free-kernel framing above applies to the
*emitted interior triangulation's* fine sample positions (the Tier-2 band just
defined), **not** to the welded centre apex — and **not** to the emitted boundary
chains (§8.2.2.1.1), which are pinned exactly. The apex is fully
determined and strictly pinnable: seed the coarse (`segments = 2`) centre by the
fullness blend (§8.5.5.5(b)), run the fill's doubling rounds (§8.5.5.5(c)/(d)) over
the coarse control net, and — for an even target — copy the extraordinary centre of
the **dense** net down verbatim (§8.5.5.5(d),
[the even-`segments` mid index](08-05-05-05d-non-power-of-two.md#even-mid-index)).

**The *once*-subdivided form of that sentence is scoped to
`segments ∈ {2, 4}`, and only there.** The round count is
`⌈log₂(max(4, target)/2)⌉`, which is `1` at targets `2`, `3` and `4` and `≥ 2` from
`segments = 5` up (§8.9.5's validity-condition blockquote states the same split from
the other side). The odd `3` is in the round count but not in this sentence's scope:
at an odd target there is no welded apex to place at all (§8.5.5.5(e)), so `{2, 4}` is
the scope of the *once-subdivided apex*, while `{2, 3, 4}` is the scope of the
one-round formula. So "the once-subdivided coarse centre" is the apex at `2` and `4`;
at higher counts the apex is the same kernel's output after two or more rounds, and
it is keyed to the **source** resolution `N = next power of two ≥ max(4, segments)`,
not to `segments` — which is why it is *constant across a whole `N` band* and steps
at each band boundary (measured: `2211` and `312` quanta between the `8 / 16 / 32`
bands on a three-dimensional skewed ring, §8.5.5.5(d)). Reading this paragraph as
"one round, always" would predict one apex position for every even count, and the
band table refutes that directly.

For the `segments ∈ {2, 4}` case every input to the single round is nameable and
reproducible: the raw coarse profile mids (§8.5.5.5(a), and the "the centre stencil
consumes the raw coarse profile mids" paragraph that follows (d) — *not* the emitted
resample),
the tabulated fullness constant, the Sabin weight `γ_s`, and the true coarse-net
ring adjacency. There is no offline fit and no tolerance in the centre — it is the
Sabin extraordinary-point rule evaluated exactly once, so it matches the oracle apex
to the position-bucket granularity (the §8.9.5 valence-6 inner-miter apex is
reproduced to six digits this way; §8.9.5.3 expands the same rule into an affine
blend of the raw coarse inputs for the valence-4 outer-miter cap).

**On an *asymmetric* ring the centre residual is *not* Tier-2 interior noise.** The
≤8-quantum "free interior" licence is real, but it is a statement about a
**symmetric / near-congruent** ring — one whose sectors are congruent enough that
each shared radial spoke of the coarse net may be modelled as the previous sector's
*sharpened boundary mid* (an identity that holds only *between congruent sectors*).
A closed form built on that symmetry short-cut mis-reconstructs the coarse net the
moment the ring stops being congruent — e.g. the multiface reflex driver's mix of
**non-contiguous** beveled edges, a convex-side **absorbed leg**, and a wide reflex
arc. There the symmetry-only apex diverges by ≈690 buckets on the dominant axis, ≈**86×** the
≤8-quantum Tier-2 interior band — proof that the miss is a *coarse-net reconstruction*
error, not free interior noise. **Exact parity on an asymmetric ring requires
faithfully reproducing the coarse-net cubic subdivision's spoke / edge / face
reconstruction over the true (non-congruent) ring adjacency** — the per-sector face
points, innermost edge points, and extraordinary-centre stencil of §8.5.5.5(c), each
built from the *actual* neighbouring sectors — not a symmetry-only closed form. The
Tier-2 licence stays intact for the symmetric / near-congruent case where ≤8-quantum
interior noise really is free; it simply does **not** extend to the centre of an
asymmetric ring — and it never extended to the emitted **boundary** at all
(§8.2.2.1.1).

Beyond the centre, the two properties that *do* generalise verbatim, and are the
load-bearing topology pins:

1. **Grid vert / face counts and histogram.** The corner-grid vert count, face
   count, and per-face corner-count histogram follow the `segments` / valence-`s`
   construction. The interior triangulation is non-unique, but the *counts* are not
   (they are determined by the subdivision/resample resolution and `s`), so they
   agree across backends even where interior positions differ.
2. **Even/odd centre parity (§8.5.5.5(e)).** Even `segments` → one welded centre
   vertex shared by all `s` sectors and **no** central face; odd `segments` → no
   welded centre vertex and exactly **one** central `s`-gon face. This is the
   parity contrast, and it is observable for any `s` whose central `s`-gon is *not*
   a quad — i.e. `s = 3` (central triangle) or `s ≥ 5` (pentagon and up). At
   `s = 4` the central `s`-gon is itself a quad, so the parity is **not** visible in
   the face-side histogram; pin valence-4 parity by the centre-vertex count instead
   (one shared centre vertex for even, an `s`-cycle of distinct centre verts for
   odd).

The properties of §8.5.5.6 that **do not** carry over, because they were
cube-corner-specific:

- **Superellipsoid membership is dropped.** There is no single sphere/ellipsoid of
  radius `offset`; the general cap descends from the fullness centre and the
  subdivision limit, so a "distance `R` from `c`" test is meaningless. (A correct
  general fill *will not* lie on the cube-corner sphere — this is in fact a positive
  signal that the general fullness path, not the §8.5.1 closed-form snap, produced
  the cap.)
- **The strict closed-form boundvert ring is the [P] meet-point ring** (§7.6.2),
  still exact and segment-count-independent, but for an irregular ring it must be
  built from the per-sector offset-line intersections rather than the symmetric
  `v + offset·(d_a + d_b)` shortcut the cube corner uses. Pinning it strictly is the
  natural follow-up; the counts-and-parity pins above already catch a fill that
  misplaces the interior or mishandles parity.

The corner-grid is isolated from the per-edge strips the same way as §8.5.5.6 — by
distance from an interior anchor near the corner (the strips run ~`edge-length`
along each beveled edge, while the whole cap sits within a few `offset` of the
corner), so the count/parity capture needs no sphere.

These are scaffolded by
`bevel_edge_multisegment_adj_nonsymmetric_corner_segments_3_central_ngon` (odd,
`s = 3` → central triangle) and
`bevel_edge_multisegment_adj_nonsymmetric_corner_segments_4_welded_apex` (even,
`s = 3` → welded centre vertex), with the parity contrast
`bevel_edge_multisegment_adj_nonsymmetric_corner_odd_even_central_parity_differs`,
all over an oblique non-orthonormal 3-way junction that takes the general
fullness-relaxation path rather than the §8.5.1 cube-corner snap.

## 8.5.5.8 Worked oracle — the curved-profile cube corner

A fully-worked numeric driver for §8.5.5.5(f.2), of the same kind as the
inner-miter apex of §8.9.5: every number below is the oracle's own output, so an
implementation can check itself stage by stage without an A/B run.

**The driver.** The unit cube's `+x −y −z` corner, its three incident edges beveled:

```text
   v          = ( 1, -1, -1)                       the junction vertex
   neighbours = (-1, -1, -1), ( 1,  1, -1), ( 1, -1,  1)
   d_a, d_b, d_c = (-1, 0, 0), (0, 1, 0), (0, 0, 1)      unit inward edge directions

   offset   = 0.25          segments = 3          profile = 0.7
   affect   = EDGES         vmesh    = ADJ        miters = SHARP
```

`profile = 0.7` sits strictly between the circle and square gates of the exponent
snap (§8.6.2; why the gates are exact equalities is (f.1a)), so the exponent is
genuinely curved and no closed form applies:

```text
   r = -2·ln(2) / ln(0.7) = 3.886716…
```

**The frame.** The corner is orthonormal and equal-offset, so the tri-corner test
fires and the octant grid of (f.2) runs. Its corner frame:

```text
   c = v + offset·(d_a + d_b + d_c) = (0.75, -0.75, -0.75)          (the §8.5.5.3 centre)

   octant coordinates of a world point p, for THIS driver:
       u_x = (c_z - p_z) / offset
       u_y = (p_x - c_x) / offset
       u_z = (c_y - p_y) / offset
```

(the axis relabelling is just which boundvert the ring happens to start at; any
relabelling that sends the three boundverts to `e_0, e_1, e_2` and `v` to `(1,1,1)`
gives the same grid up to a permutation).

**Stage 1 — the coarse net (octant).** By (f.2):

```text
   corners (i,0,0):   (1,0,0)   (0,1,0)   (0,0,1)
   mids    (i,0,1):   m·(e_i + e_{i+1}),   m = 2^(-1/r) = 2^(-0.257287…) = 0.836660
                      -> (0.836660, 0.836660, 0), and its two cyclic images
   centre  (0,1,1):   √⅓·(1,1,1) · PRESCALE
                      PRESCALE = 1.4   (segments = 3 > 2, and r = 3.8867 > 1.5)
                      -> (0.808290, 0.808290, 0.808290)
```

**Stage 2/3 — one doubling round to `segments = 4`, then the (d) resample back to
`3`.** Both run in octant coordinates; neither has a closed form worth quoting.

**Stage 4 — the surface snap.** This driver sits at `r = 3.886716`, a genuinely
curved exponent, so the snap of (f.2) takes **BRANCH R** — *clamp each octant
coordinate to be non-negative, then normalise in the `r`-norm*:

```text
   a = (max(u_x, 0), max(u_y, 0), max(u_z, 0))
   snapped = a / ‖a‖_r ,      ‖a‖_r = (a_x^r + a_y^r + a_z^r)^(1/r)
```

Do **not** simplify this to a bare `u / ‖u‖_r`. The clamp is a *necessity* of the
general exponent, not a tidy-up: subdivision can push an interior vert a hair negative
across a sector seam, and a negative base raised to a fractional power is `NaN`. It
happens to be inert for *this* driver's twelve verts — every one of them lands in the
open octant — which is exactly why a `loopmesh` implementation that codes Stage 4 from
this worked example alone will reproduce the table below and still blow up on the first
fixture whose smoothing overshoots. The three-branch rule (C / S / R, and the reasons
none of them is a special case of another) is [(f.2)'s snap](08-05-05-05e-parity-and-profile-variants.md#superellipsoid-snap);
code from there, and use this stage as the numeric check on Branch R.

The snap's signature is checkable on *every* emitted vert without reproducing stages
2–3: **all twelve corner-grid verts satisfy `u_x^r + u_y^r + u_z^r = 1` to float
precision.** That is the single strongest self-check available on this path — a grid
that skips or mis-orders the snap fails it on the interior verts even when its rim
looks right.

**The oracle output.** Twelve corner-grid verts, seven faces (one central triangle
+ six quads — the odd-`segments` parity of §8.5.5.4):

```text
   BOUNDVERTS (3)              octant                       world
     B_0                (1.000000, 0.000000, 0.000000)   (0.750000, -0.750000, -1.000000)
     B_1                (0.000000, 1.000000, 0.000000)   (1.000000, -0.750000, -0.750000)
     B_2                (0.000000, 0.000000, 1.000000)   (0.750000, -1.000000, -0.750000)

   CHAIN INTERIORS (6)  — the six permutations of (0, 0.583876, 0.966646)
                        (0.583876, 0.966646, 0.000000)   (0.991662, -0.750000, -0.895969)
                        (0.966646, 0.583876, 0.000000)   (0.895969, -0.750000, -0.991662)
                        (0.000000, 0.966646, 0.583876)   (0.991662, -0.895969, -0.750000)
                        (0.000000, 0.583876, 0.966646)   (0.895969, -0.991662, -0.750000)
                        (0.583876, 0.000000, 0.966646)   (0.750000, -0.991662, -0.895969)
                        (0.966646, 0.000000, 0.583876)   (0.750000, -0.895969, -0.991662)

   CENTRAL TRIANGLE (3) — the three cyclic images of (0.923438, 0.595228, 0.595228)
                        (0.923438, 0.595228, 0.595228)   (0.898807, -0.898807, -0.980859)
                        (0.595228, 0.923438, 0.595228)   (0.980859, -0.898807, -0.898807)
                        (0.595228, 0.595228, 0.923438)   (0.898807, -0.980859, -0.898807)

   FACES: 1 triangle (the three central verts) + 6 quads
```

Three readings of that table an implementor should take:

- **The rim is *not* the raw even-chord sample.** The chain interiors sit at
  `(0.583876, 0.966646)` in their sector plane. The *raw* `segments = 3` even-chord
  superellipse samples for `r = 3.886716` are **not** these — the emitted rim is the
  chord-fraction read-back off the `segments = 4` polyline (§8.2.2.1.1 steps 1–3;
  this is a well-conditioned corner, so `j*_rim = 0` and the read-back is the whole
  rule — [`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate) for when it is not),
  *then* pushed back out by the snap (step 4). The check that it lands on the curve
  (`0.583876^r + 0.966646^r = 1`) is satisfied by both candidates and therefore
  proves nothing (§8.5.5.6, invariant 2's warning); the *arc position* is what
  differs, and it is what this table pins.
- **The `1.4` pre-scale is invisible here and visible one ring in.** The central
  triangle's verts are the only place stages 1–3 are observable at all: the
  boundverts are seed-independent and the chain is boundary-pinned. Reproduce the
  triangle and the pre-scale is right; get `(0.9234…, 0.5952…, 0.5952…)` wrong and
  the pre-scale (or the Sabin weight `γ_3 = 0.065247584`, §8.5.5.5(c)) is the first
  suspect.
- **Parity.** `segments = 3` is odd, so there is **no** apex vertex. The even
  contrast is `segments = 4`, whose welded apex is the closed form of (f.2):
  `3^(-1/r)·(1,1,1) = (0.753778, 0.753778, 0.753778)` in octant coordinates —
  world `(0.938444, -0.938444, -0.938444)`. Both are the oracle's output.

**Two companion drivers**, same fixture and offset, for bracketing the exponent
bands of the `PRESCALE` rule:

```text
   profile = 0.7, segments = 2   (r = 3.886716, PRESCALE = 1.0 — the `segments <= 2` guard)
       apex (octant) = 3^(-1/r)·(1,1,1) = (0.753778, 0.753778, 0.753778)
       chain mid     = (0.836660, 0.836660, 0) and cyclic images   [snap is the identity here]
       7 verts, 3 quads

   profile = 0.3, segments = 3   (r = 1.151433 — the middle band, PRESCALE = 1.0)
       boundverts        = e_0, e_1, e_2
       chain interiors   = the six permutations of (0, 0.375476, 0.711987)
       central triangle  = the cyclic images of (0.517127, 0.316617, 0.316617)
       12 verts, 1 triangle + 6 quads
```

The `profile = 0.7, segments = 2` driver is the one to build **first**: no
subdivision round runs on the cube-corner path at `segments = 2`, so the coarse net
of stage 1 *is* the output, and the whole grid is the snap of three unit axis
points, three closed-form mids, and one body-diagonal centre — hand-checkable end
to end. Only once that reproduces should the `segments = 3` driver's stages 2–3 be
attempted.

**Pinned, strictly and cross-backend.** This oracle is no longer a
documentation-only prediction: the whole curved-exponent cube-corner cap is held
to BMesh element-for-element by twelve passing arms in
`bmesh-compat-tests/tests/op_bevel.rs`, three exponent bands × three segment
counts plus the two even/odd contrasts —

```text
   bevel_edge_multisegment_adj_cube_corner_curved_profile_segments_{2,3,4}
       profile = 0.7   (r = 3.886716 — the bulging band; the driver worked above)
   bevel_edge_multisegment_adj_cube_corner_flattened_profile_segments_{2,3,4}
       profile = 0.3   (r = 1.151433 — the near-linear band, PRESCALE = 1.0)
   bevel_edge_multisegment_adj_cube_corner_flat_chamfer_profile_segments_{2,3,4}
       profile = 0.25  (r = 1 exactly — the flat chamfer, still routed through the
                        octant grid by (f.1) step 3's `otherwise` arm)
```

— plus the two oracle-side property pins in
`bmesh-compat-tests/tests/bevel_adj_boundary_resample.rs`
(`adj_cap_curved_profile_cube_corner_lies_on_superellipsoid`, the
`u_x^r + u_y^r + u_z^r = 1` membership self-check named above, and
`adj_cap_curved_profile_cube_corner_worked_oracle_segments_3`, which pins the
`segments = 3` coordinate table itself).

Two claims this suite **promotes from distilled-but-unverified to A/B-verified
against BMesh at the cube corner**, and which an implementor may therefore now
take as fact rather than as this guide's reading of the construction:

- **The `PRESCALE` of (f.2) step 1 is real and its bands are right.** `1.4` above
  `r = 1.5`, `0.6` below `r = 0.75`, `1.0` in between, and `1.0` unconditionally at
  `segments ≤ 2`. The `profile = 0.7` arms exercise the bulging band, the
  `profile = 0.3` and `profile = 0.25` arms the near-linear band, and each family's
  `segments = 2` arm the guard; the interior ring of the `segments = 3` and
  `segments = 4` arms is where a wrong scale shows up (it never shows up in the
  apex — see [(f.2)'s pre-scale](08-05-05-05e-parity-and-profile-variants.md#prescale)).
- **The flat chamfer (`r == 1`) tri-corner is *not* a special-cased plane.** It
  routes through the same unit-octant grid as any other smooth exponent, snapping
  onto the degenerate "superellipsoid" `u_x + u_y + u_z = 1` — which is the plane
  through the three boundverts, arrived at by the general construction rather than
  by a closed form. (Contrast the general *ring*'s `fullness` law, whose F2 branch
  does special-case `r == 1`; the tri-corner path never consults it — (f.3).) The
  `flat_chamfer` arms are what fix this: an implementation that shortcuts `r == 1`
  at a tri-corner to a closed-form planar fill lands the apex on the boundvert
  centroid and is still free to place the *interior* verts wrong, because the
  octant path places them by running the same subdivide-and-resample rounds every
  smooth exponent runs and only then projecting radially onto the plane.
