# 8.9.5.3 The outer-miter cap as the general valence-`(s+1)` grid

> **Notation — `s` means two different things in this guide; here it is the *sector*
> count.** In this subsection `s` is the number of **sectors** of the *un-mitered*
> junction (= its beveled-edge count), and the outer-`ARC` cap's **ring valence** is
> `s + 1`. §8.5.5.5(e) uses `s` for the **ring valence itself**. So "the valence-`s`
> grid of §8.5.5.5" is instantiated here at valence `s + 1`, and every degree /
> face-count statement below is in terms of the **ring valence `s + 1`**, never `s`.
> The three-beveled-edge driver worked at the end has `s = 3` sectors and a
> **valence-4** ring.
>
> **Scope — this subsection assumes `miter_inner = SHARP`.** The `s + 1` arithmetic
> counts the outer miter's `+1` and *nothing else*. With the inner miter also
> firing, each non-reflex, non-straight sector contributes a further `+1`
> (§8.9.3.2(a), no `s` gate), so the ring valence is `s + 1 + m` where `m` is the
> number of such sectors — and **every** degree, face-count and centre-polygon
> claim below inherits that substitution, including the "identify the apex by its
> degree = `s + 1`" rule at the end of this subsection. Nothing in the construction
> changes; only the number does. Read `s + 1` throughout as shorthand for "the
> ring valence the miters actually produced" (§7.6.3's
> [ring-size box](07-06-03-patch-face-and-width.md#patch-face-ring-gate)), and if both miters are on, substitute it
> everywhere before using any number here as a positive identification.

The pieces combine into one fill, not a family of special cases. The outer `ARC`
miter presents the junction with an **`(s + 1)`-boundvert ring**: the `s − 1`
unmitred sharp meet-points of the non-reflex sectors, plus the reflex sector's two
repositioned arc ends `B_1`, `B_3`. Around that ring **exactly one** ring edge
(`B_1 → B_3`) is the reflex **arc**, and its chain is the §8.9.5.1 arc samples;
every other ring edge crosses a beveled edge and its chain is that edge's
cross-section (§8.9.5.2). The two chain kinds are **interchangeable** `chain_of`
inputs — each is `segments + 1` samples whose ends are the two ring boundverts — so
this heterogeneous ring feeds §8.5.5.5's ordinary [(f.1) dispatch](08-05-05-05e-parity-and-profile-variants.md#adj-dispatch)
**with no miter-specific step** — which, outside the square sentinel's even-`segments`
band, means the **general valence-`(s + 1)` adjacency grid** ((f.1) step 4; at
`r == EXP_SQUARE` with even `segments` the same ring takes step 1's (f.5) planar
grid instead, §8.9.5.1's [square-sentinel law](08-09-05-00-miter-profile.md#arc-square-sentinel)). On that
general branch the centre-fullness seed (§8.5.5.5(b)) and
the subdivision-relaxation interior (§8.5.5.5(c)) run over the `(s + 1)`-gon ring
exactly as for any general junction, and the parity of `segments` decides the centre
by **§8.5.5.5(e)**, not by any outer-miter rule:

- **Even `segments`** → the `s + 1` sub-patches weld at one shared
  extraordinary-centre apex (the §8.9.5 worked pull-in), **no central face**.
- **Odd `segments`** → no sample lands on the centre; the innermost ring is `s + 1`
  seam verts closed by **one central `(s + 1)`-gon** (a triangle for a valence-3
  ring, a **quad** for valence-4, a pentagon for valence-5, …), each seam vert
  bilinearly blended from its sub-patch's boundvert, the two flanking chains' inner
  ends, and a fullness-tilted central control vert `G_i` (§8.5.5.5(e); the tilt
  magnitude is a Tier-2 free choice).

**The cap centre is fed each ring chain's *raw coarse control-net mid*, not the
emitted resampled chain samples.** When the even-`segments` weld computes its shared
apex (§8.5.5.5(b)/(c)), the mid-chain samples it consumes are the coarse `(i, 0, 1)`
control points of each ring edge — the sector's single **raw** profile point at the
coarse `segments = 2` resolution (§8.5.5.5(a), and the "the centre stencil consumes
the *raw coarse* profile mids" paragraph of §8.5.5.5). Each ring edge supplies its *own*
profile's raw mid: the reflex **arc** ring edge (`B_1 → B_3`) contributes the raw
**diagonal** arc profile point — `(m, m)` with `m = √profile`, hence the 45° point
only at the default round profile (§8.9.5) — (§8.9.5.1 at its coarse `k = 1`), and each **flank** ring edge
contributes the cross-section profile point (§8.9.5.2 / §8.6 at coarse `k = 1`).
These are the *pre-resample* mids. The §8.2.2.1.1 chord-fraction resample touches
only the **emitted** boundary chains and runs strictly *after* the centre is fixed
(the "the centre stencil consumes the *raw coarse* profile mids" paragraph of
§8.5.5.5); its resampled mids must **never** feed the centre stencil.
Substituting the emitted resampled mids for the raw coarse mids displaces the apex
(≈102 quanta on the absorbed-leg driver) — a coarse-net input error, not a Tier-2
free choice (§8.5.5.7).

> **The mirror-image error is the one that bites hardest here.** The resample is
> emitted-boundary-only, but it is emitted-boundary-**universal**: it applies to the
> reflex arc chain exactly as it does to the flank cross-sections (§8.9.5.2). So the
> arc's raw diagonal sample (the 45° bulge at the default round profile; §8.9.5's
> [exponent-scope blockquote](08-09-05-00-miter-profile.md#arc-exponent-scope)) is *both* the coarse
> `(i, 0, 1)` control point that feeds this
> centre stencil *and* the value that must **not** be emitted as the rim vertex —
> the emitted bulge is its chord-fraction resample. On an absorbed-leg (asymmetric)
> fan the two differ by ≈803 quanta (§8.9.5.1), so an implementation that reuses the
> emitted arc sample as the coarse mid, *or* emits the coarse mid as the rim vertex,
> fails — in opposite places. Feed the centre raw; emit the rim resampled; do both
> for every ring chain.

*Worked centre stencil — the input, not a free kernel, sets the apex.* For the
valence-4 outer-miter cap (`s = 3` sectors + one reflex arc split →
`(s + 1) = 4` boundverts, Sabin weight `γ_4 = 0.25`, fullness `0.559`), expanding
the once-subdivided extraordinary-centre stencil of §8.5.5.5(c) into its coarse
inputs collapses to a fixed affine blend (the sharpening mask's boundvert terms and
the fullness seed fold into the `mean_b` and `v` coefficients):

```text
   apex = 0.5·mean_mid + 0.186·mean_b + 0.314·v
```

where `mean_mid` is the mean of the four ring chains' **raw coarse mids**, `mean_b`
the mean of the four boundverts, and `v` the original corner (the three coefficients
sum to 1). The `mean_mid` coefficient is exactly `0.5`, so half of any mid-selection
error passes straight to the apex.

> **`0.186` and `0.314` are `γ_4 = 0.25` *and* `fullness = 0.559` — the second of
> those is the **circle's** value at `segments = 2`, so this three-number form is
> exponent-*and*-`segments`-specific.** The `mean_mid` coefficient `0.5` is not: it
> is `(2/3)(1 − γ_4)` and depends on the valence alone. The other two carry
> `fullness`, and `fullness` is whatever §8.5.5.5(f.3) returns for the run's
> `profile` **and** `segments` — both arguments matter, and quoting a value without
> both is the trap:
>
> - `0` at `profile = 0.25` is genuinely `segments`-independent (branch **F2**'s
>   line row is a constant), so that one number may be quoted bare.
> - `1.088814` at `profile = 0.7` is branch **F3**'s **even** fit, and it is the
>   value at this section's `segments = 2` only. Hold `profile = 0.7` and move to
>   `segments = 3` and F3's *odd* fit returns `1.048906` instead. **Do not read
>   that as the `segments = 3` cap worked below.** That cap runs at the default
>   `profile = 0.5` — the **circle** — so its `fullness` never reaches F3 at all:
>   it comes from branch **F2**'s circular table, whose `n = 3` row is `0.642`
>   (§8.5.5.5(f.3)). Both arguments move the answer, and they move it through
>   different branches.
>
> And the three-coefficient line above is an **even-`segments` welded-apex** object
> in the first place: it computes the position of a single centre vertex, which
> §8.5.5.5(e) only produces at even `segments`. At `segments = 3` there is no welded
> apex at all — the cap closes with a central quad — so the line does not merely
> take a different `fullness` there, it has nothing to compute. Use the
> fullness-general form of §8.9.5's
> [general-exponent reduction](08-09-05-00-miter-profile.md#miter-apex-exponent-general), which keeps `centre_0`
> as an explicit input instead of folding it into `mean_b` and `v` (and which states
> the same `segments ∈ {2, 4}` validity condition); at `γ_4 = 0.25` and
> `fullness = 0.559` it collapses back to exactly the line above. Hard-coding the
> two numbers pins the cap to the round profile *and* to `segments = 2`, which is
> the same mistake — one layer in — as pinning the arc chain to the circle.

On the multiface-reflex **absorbed-leg** driver
(apex edges `{0,1}`, `{0,3}`, `{0,4}`; ring `s + 1 = 4`) the full stencil, fed the
four raw coarse mids, reproduces the oracle apex

```text
   apex = (-0.03309,  0.12983,  0.73551)
```

to f32 precision — so this apex is **strictly pinnable**, not a Tier-2 free centre.
Feeding it the §8.2.2.1.1-resampled *emitted* mids instead lands
`(−0.03228, 0.12925, 0.73572)`, ≈102 quanta out: small, but an order of magnitude
past the ≤8-quantum §8.5.5.7 Tier-2 interior band, and pure input-selection
infidelity. The fix is
**input selection** — supply the raw coarse control-net mids — not a different
interior kernel. (Pinned by
`adj_cap_apex_is_the_extraordinary_centre_of_the_raw_coarse_mids` in
`bevel_adj_boundary_resample.rs`, which also asserts the emitted-mid variant misses,
so the distinction stays falsifiable.)

**The cap, drawn.** At `segments = 2` (even) the valence-4 outer-`ARC` cap of the
three-beveled-edge driver is exactly nine vertices and four quads — and the whole of
this cycle's confusion is one vertex away from another in it:

[![The eight rim edges stay in place. The lower view adds four quads around APEX. The top sample m_arc joins B_1, B_3 and APEX.](../../assets/illustrations/bevel-outer-cap-light.webp)](../../assets/illustrations/bevel-outer-cap-light.webp)

*Both schematics show the symmetric octagonal bipyramid example with
two segments, outer `ARC` and inner `SHARP`. Before shows the rim alone.
After shows the full cap. Within the cap, three edges meet at `m_arc`.
The four heavy edges meet at the central dot `APEX` (◆ in the text diagram).*

<details markdown>
<summary>Text diagram</summary>

```text
  outer-miter cap: s = 3 sectors  →  ring valence s + 1 = 4      (segments = 2, even)

        B_1 ○──────────────● m_arc ───────○ B_3    ring edge  B_1→B_3 : the reflex ARC chain
            │              ·              │        (m_arc EMITTED = §8.2.2.1.1 resample of the
            │     quad     ·     quad     │         RAW DIAGONAL sample — the 45° bulge only
   m_A3     ●· · · · · · · ◆ · · · · · · ·●   m_A1  at profile = 0.5, §8.9.5; the centre stencil
            │            APEX             │         eats the RAW one, never the emitted one)
            │     quad     ·     quad     │        ○  boundvert  (4: B_1, B_3, M_12, M_23)
            │              ·              │        ●  rim mid    (4: DEGREE 3 — boundary)
       M_23 ○──────────────● m_A2 ────────○ M_12   ◆  APEX       (1: DEGREE 4 = s + 1 — interior)

   ring edges:  B_1→B_3  reflex ARC        (mid m_arc)
                B_3→M_12  A–R1 cross-section (mid m_A1)     ── the three flank chains,
                M_12→M_23 A–R2 cross-section (mid m_A2)        each an ordinary §8.2.2.1
                M_23→B_1  A–R3 cross-section (mid m_A3)        strip profile

   4 quads, each  [boundvert, mid, APEX, mid] — they fan to the APEX, so
   deg(APEX) = 4 = the ring valence (s + 1);  deg(each rim mid) = 3.
```

</details>

At odd `segments` the `◆` is replaced by the central `(s + 1)`-gon of §8.5.5.5(e)
(a **quad** at this valence), and each ring edge carries `segments − 1` rim mids
instead of one — but the raw/emitted split and the degrees are unchanged.

> **Do not confuse the apex with the arc rim vertex.** The topology above is shared by
> every valence-4 outer-miter cap, so read the note against the **absorbed-leg** driver
> of §8.9.5.1 (same ring valence, same nine-vertex cap, only the ring's flank chains are
> `A–R1`, `A–R3`, `A–R4` there instead of `A–R1`, `A–R2`, `A–R3`). On *that* driver the
> cap's four ring-edge rim mids and its single apex all sit within a tenth of a unit of
> one another, and the *rim* vertex on the reflex arc — oracle `(−0.06892, 0.00524,
> 0.70273)`, raw-arc value `(−0.07582, 0.00888, 0.70083)` — is a **degree-3 boundary**
> vertex, while the apex `(−0.03309, 0.12983, 0.73551)` is the **degree-4 interior**
> one (four cap quads fan to it). The ≈803-quantum residual that the absorbed-leg driver
> is notorious for lives on the *rim* vertex (the missing arc resample, §8.9.5.1), not on
> the apex. (The three-beveled-edge driver drawn above has a **symmetric** arc cell, so
> at `segments = 2` its `m_arc` is emitted raw and carries no residual at all — its apex
> is the `(0.14539, 0.14539, 0.66793)` of the worked cap below. The two drivers' numbers
> are not interchangeable; only their topology is.) **Identify the apex by its degree,
> which is the ring valence (= 4 here), *not* the sector count** — the sector count
> `s` (= 3) is the degree of a *rim mid*, so "degree `s`" points at exactly the vertex
> this note exists to distinguish the apex from. Never identify it by proximity.
> **Take "ring valence" literally, not as `s + 1`:** `s + 1` is the ring valence only
> under `miter_inner = SHARP` (this subsection's scope box); with the inner miter also
> firing it is `s + 1 + m` for `m` split non-reflex sectors, and *that* is the number
> the apex's degree matches. Counting the ring is always safe; arithmetic on `s` is
> only safe inside the scope.

**Oracle-verified worked cap** (`octagonal_bipyramid`, three beveled apex edges,
`offset = 0.2`, `miter_outer = ARC`, fresh `bms_bevel` face→vertex read-back). The
three-edge fan gives `s = 3` sectors, so the outer-`ARC` ring is **4 boundverts** —
`[B_3, meet(R1,R2), meet(R2,R3), B_1]`, valence 4 — and the four ring-edge chains are
the reflex arc `B_1 → B_3` plus the three strip cross-sections across `A–R1`,
`A–R2`, `A–R3`:

- At **`segments = 2`** (even) the cap welds a **single apex** `(0.14539, 0.14539,
  0.66793)` with **4 quads** fanning to it — the plain even valence-4 weld (the
  case an implementation may already special-case).
- At **`segments = 3`** (odd) the cap closes with **one central quad**
  `G_0 … G_3 = (0.14623, 0.28517, 0.59351)`, `(0.02381, 0.19835, 0.66273)`,
  `(0.19835, 0.02381, 0.66273)`, `(0.28517, 0.14623, 0.59351)`, and **9 cap faces**
  total: 4 sub-patch quads + 4 seam-bridge quads + the 1 central quad — exactly the
  §8.5.5.5(e) odd-parity grid at valence 4. The reflex ring edge's interior arc
  samples `s_1 = (−0.09167, 0.13719, 0.68304)`, `s_2 = (0.13719, −0.09167,
  0.68304)` (§8.9.5.1) feed two of the four sub-patches; the flanking strip chains
  (§8.9.5.2) feed the rest.

So the seg = 2 outer-miter cap is **not** a distinct algorithm from the seg = 3
one: both are the §8.5.5.5 general grid over the `(s + 1)`-boundvert ring, and the
only things that change with `segments` are (i) the arc chain length (§8.9.5.1),
(ii) the flanking cross-section chain length (§8.9.5.2), and (iii) the even/odd
centre parity (§8.5.5.5(e)) the grid **already** dispatches on. An implementation
that hardcodes the reflex cap to even / `segments = 2` (welded apex only) closes the
odd-`segments` gap by lifting exactly those three to the general forms above — the
odd cap routes through the *same* grid emitter as the even one, with the parity flag
flipped and the central `(s + 1)`-gon closed; no new fill primitive is introduced.

**Cap donors — which sector's block each cap grid face inherits.** Because the cap
is the §8.5.5.5 grid over the `(s + 1)`-boundvert ring, every cap grid face takes
its **face-block donor** by the §6.6.2 [V-ADJ] grid rule: the rep face of the
sub-patch's **anchoring boundvert** (§6.6.1). The load-bearing subtlety is the
ring's **two arc-end boundverts** `B_1` and `B_3`, which the outer-miter split
(§8.9.2) leaves in **different** edge states — so, contrary to first appearance,
they do **not** resolve to the same face. The pivot is that the reflex face `F` is
the wide face the two flanking beveled edges bound, so it sits on **opposite fan
sides** of them: `F = next_face(g_k) = prev_face(g_(k+1))`, with `g_k` the reflex
sector's *leading* flank edge and `g_(k+1)` its *trailing* one.

- The arc *end* `B_3` **retains** the trailing flank edge `g_(k+1)` as its own
  beveled edge (§8.9.2's "`B_3` takes over `g_(k+1)`"). Its rep resolves through
  §6.6.1's **own-beveled-edge arm** to `prev_face(g_(k+1))` = the **reflex face
  `F`** — the wide face the arc replaced. So `B_3`'s cap sub-patch inherits the
  reflex block, materially **contiguous** with the reflex sector's own profile
  strip.
- The arc *start* `B_1` has its **own beveled edge cleared** but **keeps the
  leading flank edge `g_k`** as a plain leg. Its rep resolves through §6.6.1's
  **`first_edge` arm** to `prev_face(g_k)` = the **non-reflex sector across `g_k`**
  — *not* `F` (the reflex face is `next_face(g_k)`, the opposite fan side). Since
  `g_k` is a beveled/manifold edge both its faces exist, so `prev_face(g_k)` never
  falls through. So `B_1`'s cap sub-patch inherits that non-reflex neighbour's
  block — the **same** block the meet-point sub-patch across `g_k` gets — even
  though `B_1` anchors the reflex arc's other end. This is the one arc end whose
  cap fill is *not* the reflex sector's block.

Neither arc end reaches §6.6.1's edge-less borrow-from-neighbours arm (the
`prev.last_edge` branch) — that arm serves a boundvert with no edge pointer at all,
which the split never creates. Consequently, of the `s + 1` cap sub-patches:

- the `s − 1` **non-reflex meet-point** sub-patches donate their own sector's block
  (own-beveled-edge arm), exactly as at a clean junction;
- the **arc-*end*** sub-patch (`B_3`) donates the **reflex face `F`** — the one
  cap sub-patch materially continuous with the reflex sector's fill; and
- the **arc-*start*** sub-patch (`B_1`) donates the **non-reflex neighbour across
  `g_k`**, coinciding with that neighbour's own meet-point sub-patch — the one
  place a reflex-arc-anchored cap face carries a non-reflex block.

So the reflex block reaches **exactly one** cap sub-patch, not two. (Grounded
against `bms_bevel`: on `single_face_reflex_junction` with its three apex sectors
painted distinct material slots — reflex, neighbour-across-`g_k`,
neighbour-across-`g_(k+1)` — the `segments = 2` outer-`ARC` cap's four sub-patch
quads carry the two non-reflex neighbours on the meet-point sub-patches, the
**reflex** slot on one arc end, and the **neighbour-across-`g_k`** slot on the
other. The reflex slot lands on a single cap quad.) An implementation that hands
**both** arc-end sub-patches the reflex slot — or that hands `B_1`'s sub-patch the
reflex slot rather than its `g_k` neighbour — is off by exactly that **one
sector-boundary grid face**.

The parity of `segments` changes only *how* a rep is applied at the centre column,
never which face the rep is:

- **Even `segments`** — no sub-patch has a centre column, so the §6.6.1.4 tie-break
  never enters; each arc end's single grid column inherits its own rep **directly**
  (`B_3` → reflex `F`; `B_1` → the `g_k` neighbour).
- **Odd `segments`** — the tie-break enters at the centre column only, and only for
  a sub-patch **without an own beveled edge** — which is the arc *start* `B_1` (its
  `own_beveled_edge` cleared). `B_1`'s centre column routes its `g_k`-neighbour rep through the
  tie-break against the next boundvert's rep: a *choice* between the two candidates
  that **need not** return `B_1`'s own. The arc *end* `B_3` **owns** `g_(k+1)` (a
  non-seam beveled edge), so its centre column takes its reflex rep **directly**,
  exactly like the non-reflex meet-points — the tie-break does not touch it unless
  `g_(k+1)` is itself a seam. Either way the neighbour-vs-own split between the two
  arc ends is already present on the non-centre columns, with no tie-break in the
  path.

<a id="degenerate-arc-chord"></a>

## 8.9.5.4 `spread = 0` — the degenerate arc chord, end to end

`spread` is the *only* thing that separates an inner arc's two ends (§8.9.4): the
split mints `B_1` and `B_3` **both at the retained meet point `M`**, and the
reposition slides each of them `spread` along its own flanking beveled edge from
`M`. At `spread = 0` neither slides. So

```text
   B_1 = B_3 = stored midpoint = M          (all three anchors, one point)
```

and the arc's cell (§8.2.2.1) has **both** axes exactly zero. This is not a
"near-degenerate sliver" — the chord has length exactly `0` in `f32`, and every
guard below is an **exact** test that it hits squarely. This subsection states
what happens then, because two entirely separate stages consume the chord and only
the second one is interesting.

Scope, before anything else: this is an **inner**-miter phenomenon. The outer
miter (§8.9.2) ignores `spread` — its two arc ends are placed by the
neighbour-plane reposition and are separated at every parameter setting — so an
outer `ARC` at `spread = 0` is an ordinary, well-conditioned arc and nothing here
applies to it.

**(a) The chord is never used as a *direction*.** The tempting first guess is that
`normalise(B_3 − B_1)` appears somewhere — as a profile-plane axis, as a
projection direction, as the frame's handedness. It does not. An arc-start
boundvert's profile record carries a **zeroed** projection setup: `plane_point`,
`mid_plane_normal` and `projection_dir` are all cleared when the record is built.
That clearing and the circle-exponent stamp are two halves of the *same* arc-start
construction; §8.2.2.1's [record exponent field](08-02-02-01-profile-cell.md#profile-exponent-field) table
carries only the exponent half (its row 3), and this is the subsection that states
the projection half. A record with no `projection_dir` casts no ray and re-planes
nothing, so the only geometry the arc ever reads off its two ends is their
**difference**, as a cell axis. The arc is sampled purely in the
`(B_1, midpoint, B_3)` cell frame, and a cell frame is built from *differences*,
never from a normalised chord. So there is no unnormalisable direction anywhere in
the arc's own construction, and no fallback direction is needed or supplied.

> **This fact costs §8.2.2.1 a uniqueness claim, and the correction is already
> made there.** A zeroed projection setup used to be describable as the signature
> of a tier-3 *collapse*; an arc start carries it at **every** `spread`, including
> the well-conditioned ones, and is not collapsed. §8.2.2.1's
> [signature box](08-02-02-01-profile-cell.md#zero-projection-dir-signature) restates the characterisation as
> "a profile with no projection to cast" and lists the producers. No **behaviour**
> changes: the two gates that key on the zero (the terminal snap's precondition 1,
> §8.3.0.3's weld gate) test the zero directly, and returning immediately is the
> right answer for an arc start too — there is genuinely no ray to re-plane. What
> changes is the reading: an implementation that spells those gates
> `if profile.is_collapsed()` and derives the predicate from the linear flag will
> mis-route every arc start, at every `spread`, and this subsection's degenerate
> case is not where it will first show up.

**(b) First consumption: the cell-frame builder, which declines — and the rule is
already written.** With `a_axis = M − B_1 = 0` and `b_axis = M − B_3 = 0`, the
frame builder's **clause (1)** (§8.2.2.1 — "either axis is exactly zero,
component-wise", tested first, before any normalisation) refuses to produce a
frame. Its documented emission then applies verbatim: the chain's interior is the
even straight subdivision `lerp(start, end, k / segments)`. With
`start = end = M` that is

```text
   the whole arc chain  =  [M, M, M, …, M]        segments + 1 coincident samples
```

— determinate, mirror-symmetric, and with no free choice in it. Every miter row
of the ring collapses onto the meet point it was split from. **Nothing has gone
wrong yet**, and an implementation that stops here has the right answer for the
ring itself. (Read `[M, M, …, M]` as *geometrically* coincident: whether each
interior sample is `M` **bit-exactly** is a separate question, answered in
[(c)](#dyadic-is-not-sufficient), and the answer is "usually, not always". At
this stage the distinction is invisible; it becomes the whole story one stage
later.)

Note which arm of clause (1) fires: the *zero-axis* arm, not clause (2)'s
anti-parallel `EPS_ANG` arm, and not §7.6.2's `2°` ladder. The `spread = 0` arc
is the cleanest instance of the zero-axis arm in the whole operator, and it is the
reason clause (1) cannot be "improved" into a length floor or an angle band: the
inputs here are exactly equal, not nearly so.

**And the guard that runs *earliest* of all — the degenerate-`mid` rescue's own
entry test — is skipped for a structural reason, not a numeric one.** It shares
`EPS_ANG = 2°` with the ladder just ruled out, but it is a **different site**: the
three guards above are about what catches the finished *cell axes*, this one is
about whether the control points reach the frame builder at all. The step has to be
argued rather than waved through, because the numbers point the other way. §8.2.2.1's
["The other degeneracy"](08-02-02-01-profile-cell.md#zero-cell-axis) derives its `60°` reading, and hence its
"the rescue does not fire" verdict, for **one** zero axis; the `spread = 0` arc is
the first cell in this document with **both** axes zero, and §8.6.3.1's pinned
`angle_between` scores that case at `0°` — the difference chord of two zero
vectors is itself zero — which is *inside* the `2°` band. So a reader who reaches
for the numbers concludes the rescue **does** fire: tier 1 would set `mid = v`,
tier 3's re-check would then collapse the profile anyway (with `start = end` the
re-derived legs `v − start` and `v − end` are the *same* vector, so the re-check
reads `0°` — inside the band, wherever `v` sits), and the record would come out
carrying the **straight** exponent and the linear flag.

It does not fire, and the reason is where the record is built. The arc-start record
of (a) is minted in a branch **mutually exclusive** with the rescue ladder: rows 1–4
of §8.2.2.1's [record exponent field](08-02-02-01-profile-cell.md#profile-exponent-field) table are, as that
table's own note says, *four mutually exclusive branches of one construction* — the
per-boundvert profile-parameter pass that also derives `mid`. The arc start takes
the row-3 branch; the rescue's tiers live on the others. A record that took row 3
never enters the ladder at all, at any `spread`. The cell-frame builder of (b) is
therefore genuinely the **first** consumer of the degenerate chord, which is what
lets the rest of this subsection start there.

The emitted points are the same either way — a tier-3 collapse and a declined frame
both emit `lerp(start, end, k / segments)` on coincident ends (§8.2.2.1's
[consequence 3](08-02-02-01-profile-cell.md#zero-cell-axis)) — so nothing in the chain's own samples will
catch a wrong branch here. The **record state** differs, and it is read: the
straight exponent *is* the linear flag, and §8.2.2.1's reader list has three sites
that ask for it (the sampler's cell bypass, the pipe replant's surface snap, and
§8.3.0.3's straight-vs-curved weld preference). Get the branch right on the
structure; do not rely on the coincidence of the points.

<a id="degenerate-arc-target-table"></a>

**(c) Second consumption: the chord-fraction resample — and the surprise is that
the zero-length guard fires on only *one* of the two tables.** The [V-ADJ] fill
does not emit the raw chain. It reaches its target `segments` by doubling a coarse
control net and, when that overshoots, **resampling back down against cumulative
chord fractions on both parametric axes** (§8.2.2.1.1 steps 1–3; §8.5.5.5(d) for
the two-axis form). Two tables feed that read-back per ring edge:

```text
   g  —  the SOURCE table:  cumulative chord fractions of the STORED ring-0 chain,
                            materialised at  N = next pow2 ≥ max(4, segments)
   f  —  the TARGET table:  cumulative chord fractions of the profile sampled at
                            the run's own  segments
```

> **Correction, in two layers — and the second layer is the load-bearing one.**
>
> **Layer 1 (retired 2026-08-17, first pass).** An earlier form of (c) reasoned
> that a chain whose two ends coincide has total chord length `0` at *every*
> resolution, so **both** tables take §8.2.2.1.1's [zero-length-chain
> fallback](08-02-02-01-profile-cell.md#degenerate-chord-table) `[0, …, 0, 1]`, and built the whole
> mirror-asymmetry story on reading that one table forward on `k` and reversed
> on `j`. That premise is false: a collapsed chain materialised at a
> non-power-of-two count has ULP-scale but strictly positive chords, so `f` does
> **not** take the fallback at exactly the counts where the resample runs. An
> implementation that applies the fallback on both axes produces a *different*
> mesh from the reference's, and the difference is the ≈`729` quanta of (d), not
> a rounding tail.
>
> **Layer 2 (this pass).** The replacement premise — *"`g` is built at a dyadic
> `N`, so the source chain is bit-constant and `g` is always the fallback"* — is
> **also false**, and its failure is what the whole `spread = 0` divergence
> actually rides on. Dyadic sample parameters make bit-exactness *possible*, not
> automatic: it additionally needs the meet point's own mantissa to cooperate
> (below). When it does not, `g` is neither the fallback nor a clean monotone
> table but a **saturating** one — it reaches `1` at some index `p < N` and
> plateaus there — and a saturating `g` moves the **next** chain's emitted rim
> off the profile polyline through
> [`j*_rim = N − locate(1, g)`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate). That, not the `f`-table
> quantisation of layer 1, is the mechanism with the largest observable
> consequence, and (e) restates the scope around it.

**Why `g` is exactly degenerate and `f` is not.** Both tables are built by walking
the chain's samples, accumulating chord lengths, and dividing through by the total
*only if the total is strictly positive* (§8.2.2.1.1's guard). So everything turns
on whether the collapsed chain's interior samples come out **bit-identical** to the
meet point `M`. They do not always, and the criterion is arithmetic, not
geometric.

Per (b), the cell frame declines, so the sampler emits the interior samples by
plain interpolation between the two ends. The interpolation the reference performs
is the **two-term** form — evaluate `s = 1 − t` first, then take `s·start + t·end`
componentwise — **not** the one-term form `start + t·(end − start)`. On coincident
ends the one-term form returns `start` bit-exactly for every `t`; the two-term form
does not:

```text
   with  start == end == M  (bitwise),  t = k / n  in f32:

      one-term   M + t·(M − M)          = M          exactly, all k
      two-term   (1 − t)·M + t·M        = M          only when t is DYADIC
                                        = M ± 1 ULP  otherwise
```

`t = k / n` is dyadic for every `k` **iff `n` is a power of two**. So:

- the **target** chain is materialised at `segments`. A down-resample runs at
  all only when `segments` is **not** a power of two (§8.2.2.1.1 gate part (i)) —
  which is precisely when some `k / segments` is non-dyadic. So **whenever the
  table is used, `f` is built from a chain with ULP-scale but *strictly positive*
  chord lengths, the guard does not fire, and `f` is the ordinary normalisation of
  that noise.**
- the **source** chain is materialised at `N`, a power of two *by construction*
  (§8.2.2.1.1 step 1), so every `t` there **is** dyadic — and that is where the
  story used to stop. It is not enough.

<a id="dyadic-is-not-sufficient"></a>

> **A dyadic `t` is necessary for the two-term form to return `M`, and it is not
> sufficient. The meet point's mantissa decides the rest.** Write the two-term
> form out on coincident ends:
>
> ```text
>    (1 − t)·M + t·M          with  t  dyadic,  everything in f32
> ```
>
> `1 − t` is exact for dyadic `t`, so both coefficients are short-mantissa
> constants. But each **product** is an independent rounding: `t·M` is exact only
> when `M`'s significand has enough trailing room to absorb the multiplication,
> and likewise for `(1 − t)·M`. When *both* products are exact the sum returns `M`
> bit-exactly — that is a **sufficient** condition, not a characterisation: two
> inexact products whose errors cancel, or whose sum rounds back, also land on `M`,
> which is why the drift pattern in the measured table below is sparse and
> irregular rather than "every non-halving `t`". At `t = 1/2` the two products are
> exact for every finite `M` (halving only decrements the exponent). At
> `t = 3/8`, `5/8`, `3/4`, … exactness holds only for particular `M`, and the
> cancelling cases are not predictable from `t` alone either.
>
> So a collapsed chain at a dyadic resolution is **generally** constant and
> **not always** constant, and which of its interior samples drift is a function
> of the meet point's coordinates alone.
>
> **Measured**, at `offset = 0.25`, `segments = 5`, hence `N = 8`, meet point
> `M = (0.24999999, 0.25, 0)` on the fan of (d):
>
> ```text
>    k              =   0    1    2    3    4    5    6    7    8
>    source sample      M    M    M    M′   M    M′   M    M    M     M′ = M ± 1 ulp
>    chord to k−1            0    0    d    d    d    d    0    0
>    normalised g_k     0    0    0    ¼    ½    ¾    1    1    1
> ```
>
> `g` is neither the `[0, …, 0, 1]` fallback nor a well-formed monotone table.
> It **saturates**: `g_6 = g_7 = g_8 = 1`, so
> `locate(1, g) = 6 < 8 = N` and the next chain's rim is read at
> [`j*_rim = 8 − 6 = 2`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate) — two rows inside the relaxed net.
>
> And note which chain: on this same run the *sibling* arc of the same
> mirror-symmetric junction **is** exactly degenerate, so its `g` is the genuine
> fallback and its successor's rim reads at `j*_rim = 0`. **The two arcs of one
> symmetric junction land on different branches of the guard on the source side
> too**, which is a second, independent generator of the asymmetry of (d) — and
> one that no reasoning from `segments` alone can predict, because the two arcs
> have the same `segments` and differ only in where they sit in space.

The resulting `f` is a table of `0`s, halves, and `1`s determined by *which*
samples happened to round off `M` and in which direction. Measured on the fan of
(d) (`offset = 0.2`, so the `+x` arc's meet point is `M ≈ (0.2, 0.2, 0)`):

| `segments` | interior samples all exactly `M`? | target table `f` |
|---|---|---|
| `2` | yes (`t = 1/2`) | `[0, 0, 1]` — fallback |
| `3` | **no** | `[0, 0.5, 1, 1]` |
| `4` | yes | `[0, 0, 0, 0, 1]` — fallback |
| `5` | **no** | `[0, 0.25, 0.25, 0.5, 0.75, 1]` |
| `6` | **no** | `[0, 0, 0.2929, 0.5858, 0.5858, 0.7929, 1]` |
| `7` | **no** | `[0, 0, 0.25, 0.75, 1, 1, 1, 1]` |
| `8` | yes | `[0, …, 0, 1]` — fallback |

**These tables depend on the meet point's coordinates, not only on `segments`.**
At a meet point whose components are exactly representable with a short mantissa
— `M = (0.5, 0.5, 0)`, `M = (0.25, −0.125, 0)` — the two-term form was measured
to return `M` bit-exactly at every count tried, the guard fires, and `f` is the
fallback throughout. Two junctions with the same topology, the same `segments`
and the same miter therefore take **different branches of the same guard** purely
on where they sit in space. Read the short-mantissa cases as *measurements on
those meet points*, not as a theorem: the governing rule is the
[mantissa-cooperation](#dyadic-is-not-sufficient) one above, which is a joint
condition on `M` **and** on each individual `t`, and there is no clean class of
`M` for which it holds at every `t`. That is the honest characterisation of the
reference's behaviour here, and (g) says what to do about it.

**How the asymmetry arises, given those two tables.** There are **three**
generators, and they are worth separating because they have very different
magnitudes and very different fingerprints. The first two live in the cap
interior and are the subject of the bullets below; the third is the rim
displacement, is the largest, and gets its own paragraph after them.

Read §8.5.5.5(d)'s two-axis form with `g` **fully** degenerate and `f` not:

- Against a fully degenerate `g = [0, …, 0, 1]`, the source axis **collapses into
  its final span**. The interpolant `ĝ` is flat at `0` all the way to `N − 1` and
  climbs to `1` only across the last span, so by the [definition of
  `locate`](08-05-05-05d-non-power-of-two.md#source-position-locate) every query `q ∈ (0, 1]` lands at position
  `N − 1 + q`, and only `q = 0` lands at position `0`. The `N − 1` interior source
  indices are unreachable; the whole target chain is read out of one span.
  (**Not** "everything below `1` lands at position `0`" — that was an earlier form
  of this bullet, and it confuses the *source* table's role with the *target*
  table's, where a fallback `f` does put every interior query at `0`.)
- On the `j` axis the same table gives ring positions `N − (N − 1 + q) = 1 − q`,
  all inside the **first** ring span — the reflection of the same collapse. So a
  fully degenerate source table pins its consumer to one span on each axis, and the
  seam rules ([backward](08-05-00-adj-fill.md#seam-backward), forward) then rewrite the chain-axis
  reads into a **neighbouring sector's** stored slots.
- The `k` axis reads `f` **forward**, the neighbouring sector's `j` axis reads it
  **reversed** (§8.5.5.5(d)). Mirror symmetry of the emitted cap requires
  `f_k = 1 − f_{segments − k}`. **No table in the column above satisfies that** —
  not the rounding tables, and not the fallback either. At `segments = 3`,
  `f = [0, 0.5, 1, 1]` gives `f_1 = 0.5` against `1 − f_2 = 0`.

Two further consequences worth stating separately, because they are the ones an
implementor will trip on:

- **The two mirror-image arcs of a mirror-symmetric junction can get *different*
  tables.** On the fan of (d) the `+x` arc's meet point is `≈(0.2, 0.2, 0)` and
  the `−x` arc's is `≈(−0.2, 0.2, 0)`. At `segments = 3` both round to
  `[0, 0.5, 1, 1]`, so the asymmetry there is entirely the non-reversal-symmetry
  above. At `segments = 6` they round to `[0, 0, 0.2929, 0.5858, 0.5858, 0.7929,
  1]` and `[0, 0, 0.5, 1, 1, 1, 1]` — **different tables** — which is a *second*,
  independent asymmetry source that no fallback-based implementation can produce
  at all.
- **The displacement is onto a different line of the mesh, not merely a different
  index.** An earlier form of this subsection claimed the asymmetry "lives
  entirely in the indexing" and that "nothing is being pulled onto two different
  lines of the mesh". Both claims are wrong. Worked at `segments = 3` on the fan
  of (d) (ring size `5`: two collapsed arcs, three beveled-edge chains), the
  centre-polygon slot `(i, 1, 1)` of the arc-A sector lands on the **`E(0°)`
  beveled-edge chain** at source parameter `≈2.67`, while its mirror partner —
  the centre-polygon slot of the block whose *`j`* axis is the arc-B chain —
  lands on the **`E(90°)`** chain. Those are two different ring edges of the
  junction, and their images under `x ↦ −x` are not each other.

<a id="saturating-g-rim"></a>

**The third generator, and the one with the largest and quietest consequence: a
*saturating* `g` displaces the NEXT chain's rim.** The two bullets above are
about a `g` that is fully degenerate, which erases the source axis but leaves the
rim on the profile polyline (`locate(1, [0, …, 0, 1]) = N`, so `j*_rim = 0`). The
[measured](#dyadic-is-not-sufficient) case is the other one: `g` saturates at
`p < N`, and then

[![Chain 1 reads positions 1.6 and 3.2 on row 0 for the profile and on row 2 for the reference.](../../assets/illustrations/bevel-successor-row-light.webp)](../../assets/illustrations/bevel-successor-row-light.webp)

*The grid shows source positions 1 through 4 for chain 1 in the
five-segment example below. At offset 0.25 and zero spread,
chain 0’s table first reaches 1 at `p = 6`. Follow each dashed
line from the profile read on row 0 (ring) to the reference read
on row 8 − 6 = 2 (cross). The marks give the same two grid
positions on both rows, 1.6 and 3.2.*

<details markdown>
<summary>Text diagram</summary>

```text
   j*_rim  =  N − p  >  0
```

</details>

so **chain `i`'s first `⌊segments/2⌋` emitted rim samples are lerped along source
row `N − p` of the relaxed net instead of along the profile polyline**, where `i`
is the chain *after* the degenerate one. See ["The rim's own `j`
coordinate"](08-05-05-05d-non-power-of-two.md#rim-j-coordinate) for the rule and for why only the first half
moves. Four properties make this the generator to key a diagnosis on:

- **It displaces the *emitted boundary*, not the interior.** Those rim vertices
  are shared with the beveled edge's cross-section, so the moved vertices sit on
  the visible seam between the cap and the edge strip.
- **The chain that is degenerate is never the chain that moves.** The zero-length
  arc's own rim is one repeated point either way; its *successor* around the ring
  is what gets displaced, through `g_{i−1}`.
- **Nothing else changes.** Same census, same ring split, same face count, same
  interior. A fill that emits its rim from the profile chain alone diverges here
  and nowhere else, and the residual is *exactly* the moved rim samples —
  worked in (e).
- **It is invisible at every count where `g` does not saturate**, which includes
  every well-conditioned fixture and, at a cooperative meet point, every count at
  all. Absence of the symptom is not evidence about the rule.

> **Worked, with zero residual — the whole divergence accounted for by two
> vertices.** Same station as the measurement above: the fan of (d) at
> `offset = 0.25`, `segments = 5`, `N = 8`, `miter_inner = ARC`, `spread = 0`,
> chain `0` the collapsed arc whose `g` is the saturating
> `[0, 0, 0, ¼, ½, ¾, 1, 1, 1]`, chain `1` its successor.
>
> Compare the cap-vertex multiset the reference emits against the one a
> profile-emitting fill produces. They differ in **exactly two elements each**,
> and the four are identified:
>
> ```text
>    profile-emitting fill     chain 1's 1-D chord read-back at source
>                              positions 1.6 and 3.2   (its own f, its own g)
>
>    reference                 sample( chain 1, j* = 2, 1.6 )
>                              sample( chain 1, j* = 2, 3.2 )
>
>                              j* = 2 = N − locate(1, g_0) = 8 − 6
> ```
>
> The two `k` positions are checkable in one line: chain `1` is well-conditioned, so
> its tables are the uniform ones (`f_k = k/5`, `g_m = m/8`) and
> `locate(k/5, g) = 8k/5`, giving `1.6` and `3.2` at `k = 1, 2`. Both sides read the
> same two `k` positions; only the row differs.
>
> The reference's two are values the profile-emitting fill has **already
> computed** elsewhere in its own interior, to the quantum — they are net rows,
> not new geometry. Two moved vertices is `⌊segments/2⌋ = 2`, the first-half rim
> count of ["The rim's own `j` coordinate"](08-05-05-05d-non-power-of-two.md#rim-j-coordinate), on the one chain
> whose predecessor saturated. Nothing else in the cap differs, the census is
> identical, and the residual after accounting for these two is zero — which is
> what makes this a mechanism rather than a correlation.
>
> **Provenance: measured in a diagnostic run, not pinned.**

<a id="mirror-asymmetric-cap"></a>

**(d) Consequence: a mirror-symmetric junction gets a mirror-*asymmetric* mesh, and
that is the reference's own answer.** Take the flat 12-spoke fan
(`Fixture::triangulated_fan(12)`) with the `0° / 90° / 180°` spokes beveled: the
whole configuration is invariant under `x ↦ −x`, so a rule that reads no
direction and breaks no tie must produce an `x ↦ −x`-invariant mesh. Measured
against the reference at `offset = 0.2`, `profile = 0.5`, `miter_inner = ARC`,
`miter_outer = SHARP`, as the worst mirror-partner gap in `1e-5` position quanta:

| `segments` | resample runs? | `SHARP`, `spread = 0` | `ARC`, `spread = 0.1` | `ARC`, `spread = 0` |
|---|---|---|---|---|
| `2` | rim only | `0.04` | `0.04` | `0.04` |
| `3` | **yes** | `0.04` | `0.04` | **`729.5`** |
| `4` | no (power of two) | `0.04` | `0.04` | `0.04` |
| `6` | **yes** | `206.9` | `311.1` | **`3072.4`** |
| `8` | no (power of two) | `265.8` | `366.9` | `248.6` |

`0.04` quanta is the `f32` read-back floor. The two controls hold the fixture and
the miter fixed and vary only the one thing this subsection is about, and at
`segments = 3` the reference's own output goes from mirror-exact to `729`
quanta asymmetric on `spread` alone. (The `segments ≥ 5` rows carry an
independent baseline asymmetry of a few hundred quanta that the `SHARP` column
shows and that has nothing to do with miters; what is read at `segments = 6` is
the **excess** — an order of magnitude above both controls.)

> **The `729.5` is a live measurement of the reference, and the two vertices that
> carry it are named.** This is worth stating because (c)'s first account was in
> tension with the number and the number won. The metric is the worst
> nearest-mirror-partner gap over the whole vertex set, so a slot whose mirror
> image happens to coincide with *some other* vertex contributes nothing; at
> `segments = 3` exactly **two** of the junction's twenty cap slots are
> unpartnered, and both are **centre-polygon** slots `(i, ⌊n/2⌋, ⌊n/2⌋)`:
>
> ```text
>    slot            emitted position          nearest mirror partner    gap
>    arc-A block     (−0.09448, +0.07776)      (+0.10178, +0.07206)      729.5 q
>    arc-B block     (+0.06932, +0.12672)      (−0.07216, +0.13151)      479.1 q
> ```
>
> Every other slot — including both blocks' rim rows, both `(i, h, 0)` rows and
> the un-mitered sector's whole block — is mirror-exact to the `f32` floor. So the
> divergence is **narrow and structural**: it is confined to the slots where a
> degenerate chain's `k` axis and a degenerate chain's reversed `j` axis meet, and
> it is the `f`-table quantisation of (c) that puts them there.
>
> **Why the rim rows come out mirror-exact *here*, given that the two halves of a
> rim need not be reflections at all** ([the structural answer](08-05-05-05d-non-power-of-two.md#rim-j-coordinate),
> restated fifteen lines below): the halves need not agree, and on this station they
> do, because neither source table saturates at `offset = 0.2`, `segments = 3` —
> so `j*_rim = 0` on every sector, both halves reduce to the same 1-D read-back, and
> the mirror symmetry of the ring carries through them. This station's asymmetry is
> the *interior* generator only. The station where the rim rows stop being
> mirror-exact is the saturating one of [(e)](#saturation-predicate), and that is a
> different measurement.
>
> **What a fallback-on-both-axes implementation reads here is ≈`9` quanta, not
> `729.5`.** That is the number to compare against when auditing a backend on this
> fixture: matching `729.5` requires the `f`-table of (c); applying the fallback
> to both tables collapses the two carrier slots onto positions whose mirror
> images *do* exist elsewhere in the set, leaving only a ULP-scale residue that
> the metric reports as single-digit quanta. A backend reading single-digit quanta
> at `segments = 3` has **not** matched the reference — it has implemented the
> retired premise.
>
> **Why a mirror-symmetric junction can produce a mirror-asymmetric cap at all —
> the structural answer, which is not about miters.** A sub-patch is not a
> sector: block `i` reads chain `i`'s table on `k` and chain `i − 1`'s table,
> reversed, on `j` (§8.5.5.5(d)). So the fill's unit of work **straddles** a
> boundvert, and a reflection of the junction that swaps two chains does *not*
> map "the block that owns chain `A`'s first rim half" onto "the block that owns
> chain `B`'s first rim half" — those are different blocks with different
> partners. Concretely, one chain's rim is emitted in [two halves by two
> different sub-patches](08-05-05-05d-non-power-of-two.md#rim-j-coordinate), carrying two different `j`
> coordinates drawn from two different chains' tables; there is no arithmetic
> reason for the halves to be reflections of each other. On a well-conditioned
> ring the two tables involved are near-identical and the asymmetry stays at the
> `f32` floor, which is why this is invisible everywhere else. Degeneracy does
> not *create* the asymmetry; it makes the two tables violently different and so
> makes it visible.

**(e) The scope is "does the down-resample reach an interior sample", not "is
`segments` odd".** This is worth stating flatly because the odd/even reading is
the natural one from a `{1, 2, 3, 4, 5}` sweep and it is **wrong**. Walk
§8.2.2.1.1's gate part (i):

```text
   segments = 1        no grid at all (§8.9.3.2(b)) — the ring is capped by the
                       flat patch face, and the arc contributes one ring edge
                       between two coincident ends. Nothing samples the chord.

   segments = 2        on the general fill the resample runs (source N = 4 —
                       gate part (i)'s floor), but the only samples it computes
                       are on the rim, and a degenerate rim is one repeated point
                       whatever the table says; on the tri-corner cap it does not
                       run at all. Inert either way.

   segments ∈ {4, 8, 16, …}
                       gate part (i) DECLINES — the doubling lands on the target
                       exactly, no table is ever built. Inert.

   segments ∈ {3, 5, 6, 7, 9, …}   (not a power of two, ≥ 3)
                       the resample runs AND reaches interior rows. LIVE.
```

`segments = 6` is the discriminator between the two readings — even, and live —
and the table in (d) shows it firing hardest of all the counts measured. Any
implementation note, matrix row or ignore-reason that scopes this to "odd
`segments`" is mis-stating it; the predicate is `segments ≥ 3 ∧ segments` not a
power of two.

**The predicate is now *doubly* determined, and the two determinations are the
same condition — which is why the scope survived (c)'s correction unchanged.**
"Not a power of two" is both (i) the condition under which a down-resample runs at
all, and (ii), per (c), the condition under which the collapsed target chain's
sample parameters `k / segments` include a non-dyadic one and the zero-length
guard therefore *fails* to fire on `f`. The two coincide exactly, so the LIVE set
`{3, 5, 6, 7, 9, …}` is right on either reading. Do not simplify that to "the
resample runs, therefore the fallback is consumed on both axes" — that is the
retired premise, and (c) is where it is retired.

<a id="saturation-predicate"></a>

**But LIVE is not the same predicate as DIVERGES, and conflating the two is how
this row acquired a false scope.** "The resample runs" says only that the two
tables are *consulted*. Whether a fill that emits its rim from the profile chain
alone then diverges from the reference is a **third**, independent condition, and
it is stated on the source table rather than on `segments`:

```text
   a chain's block diverges  ⟺  the PREVIOUS chain's source table saturates
                             ⟺  locate(1, g_{i−1}) < N
                             ⟺  g^{(i−1)}_{N−1} == 1
```

Nothing else correlates. Not `segments`, not `N`, not parity, not the
`f`-table's shape — those all move the *magnitude* around and none of them
decides the *presence* of the divergence. This is [the third
generator](#saturating-g-rim) of (c) restated as a test an implementor can
evaluate: build the source table, ask whether its final chord survived
normalisation, and you know whether the neighbouring rim is on the profile
polyline or two rows inside the net.

> **Evidence, and what it retires: an `offset` sweep on one fixture family.**
> The scope this row carried until now — *"diverges at non-power-of-two
> `segments ≥ 9`, with `N = next pow2 ≥ max(4, segments) ≥ 16` as the bisection
> handle"* — was read off a fixture family that holds `offset = 0.2` and sweeps
> `segments`. Sweeping `offset` instead, on the same family, breaks it in both
> directions:
>
> ```text
>    offset   segments 5    segments 7    segments 9 … 17
>    0.2      agree         agree         diverge          ← the old scope
>    0.25     1191 q        1287 q        —   (not swept)
>    0.375    —             —             AGREE
>    0.5      —             —             AGREE
> ```
>
> `segments = 5` and `7` are counts the *live sibling arm* runs green at
> `offset = 0.2`; at `offset = 0.25` they diverge by ~1200 quanta. `segments =
> 9 … 17` are the counts the old scope called the failing band; at
> `offset = 0.375` and `0.5` they agree. So **both** halves of the old
> statement — the `≥ 9` floor and the `N ≥ 16` handle — are artefacts of one
> held `offset`. What varies with `offset` is the meet point `M`, and what
> varies with `M` is whether the source chain's dyadic samples come out
> bit-constant — i.e. exactly the saturation predicate above.
>
> **Provenance: measured in a diagnostic sweep, not pinned.** No test in the
> suite discriminates these rows. Treat the predicate as the spec and the sweep
> as the reason the previous scope was withdrawn.

**What is *not* fixed by `segments` is the magnitude — or, as it turns out, the
presence.** Per (c) both tables depend on the meet point's coordinates, so two
junctions at the same `segments` with the same topology can sit on different
sides of the guard, and the same junction at two `offset`s can too. A sweep over
`segments` on one fixture at one `offset` therefore establishes **neither** the
diverging set nor the per-count values. Any scope written as a set of `segments`
is a statement about a fixture; the statement about the operator is the
saturation predicate.

**(f) It is a removable singularity, and its guard is exact — but its
*conditioning* is not.** The guard on the **accumulated chord length** fires only
at an exactly zero
chord, and a chord is exactly zero only when `M + spread·d` rounds back to `M` in
`f32` **and** the chain's sample parameters are dyadic **and** `M`'s mantissa
cooperates with each of them ([(c)](#dyadic-is-not-sufficient)). The last two
conjuncts are why the guard's exactness is not, in practice, a statement that the
*source* table `g` is always the fallback: when the third fails, `g` is a
saturating table instead and the guard never fires on it at all.
At `offset = 0.2` on the fan above the first conjunct holds
for every `spread ≲ 1e-8`. Just
outside it the guard does not fire, but the fraction table is being built from
differences of a few ULPs, so it is numerically meaningless for another decade or
so; the reference's mirror gap at `segments = 3` runs `730 → 730 → 750 → 67 → 1`
canonical quanta across `spread = 0, 1e-9, 1e-7, 1e-6, 1e-4` (the `1e-9` column is
*bit-identical* to `spread = 0` — that spread rounds away entirely). So the divergence
**decays out of zero** rather than switching at a threshold, and a backend that
matches the reference at `spread = 1e-4` tells you nothing about `spread = 0`.
Do not chase this with a wider epsilon: widening the guard changes the answer for
a band of *well-defined* spreads, which is a much larger divergence than the one
it fixes.

> **Provenance: measured, not pinned.** The decay figures in this part — the
> `730 → 730 → 750 → 67 → 1` ladder and the `spread ≲ 1e-8` rounding threshold at
> `offset = 0.2` — come from a sweep of the reference, and no test in the suite
> discriminates them. The two pins named at the end of this subsection bracket the
> *endpoints* (`spread = 0` and a well-conditioned `spread`) and say nothing about
> the interval between. That matters because the paragraph's advice — *do not widen
> the guard* — is the part an implementor acts on, and its support is a
> measurement: the widening it warns against would be invisible on both pins and
> visible only somewhere in this un-pinned decade. Treat the exactness of the guard
> as spec, and the decay numbers as the evidence for why an inexact one is worse.

**(g) What an implementor must do.** Five things. The first two are ordinary; the
last three are each peculiar in a different way — item 3 constrains the operator's
**scheduling**, item 4 constrains a **tie-break** nobody would guess, and item 5
constrains an **expression** rather than a value:

1. Let the cell-frame builder's clause (1) handle (b) — it already does, and its
   emission (an even interpolation between coincident ends) is the arc.
2. In the chord-fraction resample, implement the zero-total fallback as
   §8.2.2.1.1's [`[0, …, 0, 1]`](08-02-02-01-profile-cell.md#degenerate-chord-table) — **not** as a uniform
   table and **not** as "return the raw chain unchanged". That is still right,
   and it is still where a *fully* degenerate source table `g` lands. It is just
   the least interesting of the branches a collapsed chain can take: a
   **partly** degenerate one never reaches this guard at all.
3. **Emit the rim from the resampled net, not from the profile chain — and
   schedule it accordingly.** The rim samples `(i, 0, k)` are the `j = 0` row of
   the two-axis read (§8.5.5.5(d), ["The rim's own `j`
   coordinate"](08-05-05-05d-non-power-of-two.md#rim-j-coordinate)), whose `j` source coordinate
   `j*_rim = N − locate(1, g_{i−1})` belongs to the **previous** chain. A fill
   that finalises each chain's emitted chain from that chain's own two tables —
   the shape §8.2.2.1.1 step 3 invites — is correct on every non-saturating
   junction and wrong on exactly [the saturating ones](#saturation-predicate).
   Because those rim vertices are shared with the beveled edge's cross-section,
   this is a **scheduling** constraint as much as an arithmetic one: the ring's
   emitted chains cannot be finalised before the cap's source net and both
   flanking chains' index tables exist.
4. **Implement [`locate`](08-05-05-05d-non-power-of-two.md#source-position-locate) as the *least* position at
   which the source table reaches the query.** A span search written as "the last
   span whose lower endpoint is `≤ q`", or one that resolves a plateau to its
   midpoint or to its far end, will disagree with the reference precisely on a
   saturating table — which is the only place any of this is observable. The
   consequences to check your implementation against are the four listed at
   `#source-position-locate`; the sharpest is
   `locate(1, g) = min { m : g_m = 1 }`. Note also what *is* free: the
   `(span index, fraction)` [representation](08-05-05-05d-non-power-of-two.md#locate-representation) at an integer
   position is not observable, so the reference's two rewrites need not be
   reproduced. Getting the tie-break right is the obligation; getting the spelling
   right is not.
5. **Match the arithmetic of the collapsed-chain sampler and of the chord
   accumulation, not merely their algebra.** Per (c) the target table `f` is
   decided by ULP-level rounding, so this is the rare place in the operator where
   the *expression* is part of the contract. Concretely, in `f32`:

   ```rust
   // Interior samples of a chain whose cell declined (§8.2.2.1 clause (1)).
   // The TWO-TERM form is load-bearing: the one-term
   //   start + t * (end - start)
   // returns `start` bit-exactly on coincident ends and silently rebuilds the
   // retired premise of (c).
   fn collapsed_chain_sample(start: [f32; 3], end: [f32; 3], k: u32, n: u32) -> [f32; 3] {
       if k == 0 { return start; }
       if k == n { return end; }
       let t: f32 = (k as f32) / (n as f32);
       let s: f32 = 1.0 - t;
       [ s * start[0] + t * end[0],
         s * start[1] + t * end[1],
         s * start[2] + t * end[2] ]
   }

   // Cumulative chord fractions, with the exact zero-total guard.
   fn chord_fractions(anchor: [f32; 3], samples: &[[f32; 3]]) -> Vec<f32> {
       let n = samples.len();
       let mut frac = vec![0.0f32; n + 1];
       let mut total = 0.0f32;
       let mut prev = anchor;
       for (k, &p) in samples.iter().enumerate() {
           total += distance_f32(prev, p);   // f32 sqrt of the f32 squared difference
           frac[k + 1] = total;
           prev = p;
       }
       if total > 0.0 {
           for f in frac[1..].iter_mut() { *f /= total; }   // f32 division
       } else {
           frac[n] = 1.0;                                    // the fallback
       }
       frac
   }
   ```

   Accumulate in `f32`, not `f64`; take the square root per chord rather than
   summing squared lengths; test `total > 0.0` exactly. Any of those three
   changed and the collapsed chain's table changes with it.

The reference's answer here is **deterministic** — it does not depend on ring
seeding or traversal order (§8.5.5.5(d)'s block `i` depends only on sectors `i`
and `i − 1`), and it will reproduce bit-for-bit on any IEEE-754 single-precision
implementation of the expressions above. But it is **not** determined by the
*algorithm* alone, and an earlier form of this paragraph over-claimed exactly
there: "two implementations that both apply the table agree exactly" is false,
because at a non-power-of-two `segments` there is no single table to apply — what
`f` contains is a function of the meet point's mantissa. Parity at
`spread = 0`, `vmesh_method = ADJ`, `segments` not a power of two is a
**floating-point-expression-level** obligation, and it is the only one this
operator has.

> **If a project decides not to take that obligation**, the honest form of the
> decision is: pin `spread = 0` at power-of-two `segments` only (where no
> down-resample runs at all, so the answer *is* algorithmic), and record the
> non-power-of-two counts as a known numeric divergence with this subsection as
> the reference. Do **not** record it as "the fallback table read in reverse" —
> that description is retired, and a backend built to it will read single-digit
> quanta where the reference reads hundreds ((d)'s box). Do **not** record it as
> a set of `segments` either: per [(e)](#saturation-predicate) the diverging set
> moves with `offset`, so a `segments`-shaped scope will be wrong on the next
> fixture.

**Pinned.** The reference-side property — mirror-exact at `segments ∈ {2, 4}`,
mirror-asymmetric by an order of magnitude at `segments ∈ {3, 6}` — is pinned
oracle-only by
`adj_cap_zero_spread_inner_miter_breaks_mirror_symmetry_exactly_when_the_resample_runs`
in `bmesh-compat-tests/tests/bevel_adj_boundary_resample.rs`. The cross-backend
arm is
`bevel_edge_inner_miter_arc_zero_spread_agrees_over_the_offset_by_segments_saturation_grid_cube_corner_flat_fan_and_reflex_ring`
in `bmesh-compat-tests/tests/bevel_pipe_gate_reachability.rs` — runnable, **not**
`#[ignore]`d, and **agreeing**. It walks an `offset × segments` grid
(`offset ∈ {0.125, 0.2, 0.25, 0.3, 0.375, 0.5}` ×
`segments ∈ {3, 5, 6, 7, 9 … 15, 17, 18, 20, 23, 24, 31, 33}`) across four
junction classes and reads `0`–`1` canonical quanta at every station, census
identical everywhere — the same floor the `miter_inner = SHARP` control reads,
i.e. ordinary two-backend `f32` read-back noise. The stations that once read
`2050`–`2780` quanta (cube corner) and `436`–`570` (flat fan) now read `0`–`1`.

**The `offset` axis is what makes that grid non-blind, and it is not optional.**
Per [(e)](#saturation-predicate) saturation is a knife-edge mantissa condition,
so a grid that holds `offset` fixed can report an *absence* of divergence that is
really an absence of saturating junctions. The arm's six offsets are backed by a
finer diagnostic sweep beside it — `offset` `0.05 → 0.35` in `0.005` steps ×
`segments ∈ {3, 5, 6, 7, 9, 11, 13}` × three classes — whose worst station is
also `1` quantum. An implementor re-deriving this coverage should keep the
`offset` axis for the same reason.

**Three accounts this arm used to carry are retired, and the third is the one
worth remembering.** They are recorded here because each is a plausible reading of
the symptom that a re-derivation could arrive at again:

1. **Scope.** The arm's earlier name and ignore reason scoped the divergence to
   *non-power-of-two `segments ≥ 9`*, with `N ≥ 16` offered as a bisection
   handle. Both are artefacts of the fixture family's held `offset = 0.2`; the
   `offset` sweep in [(e)](#saturation-predicate) breaks them in both directions,
   missing real divergence at `segments = 5` and `7` and reporting divergence at
   `9 … 17` that a wider `offset` does not see. The operator-level predicate is
   `locate(1, g_{i−1}) < N`, and no set of `segments` expresses it. (A still
   earlier string said "odd segments"; that was retired first and is a different
   error from this one.)
2. **Mechanism.** It attributed the divergence to an unnormalisable arc chord
   resolved by traversal order. Part (a) retires the first half — the chord is
   never read as a direction, so there is nothing to normalise — and the closing
   paragraph of (g) retires the second: block `i` depends only on sectors `i` and
   `i − 1`, so no enumeration order enters. The actual mechanism is (c)'s
   [third generator](#saturating-g-rim): a **saturating** source table `g` gives
   the *next* chain's rim a non-zero `j` source coordinate, and a fill that emits
   its rim from the profile chain alone puts `⌊segments/2⌋` rim vertices per
   affected chain in the wrong place. The residual was exact — see (e) — not a
   rounding tail, which is why the fix moved it to zero rather than shrinking it.
3. **Ownership.** It flagged the divergence as a **`loopmesh-bug`**, on the
   grounds that the two arcs' meet points are bit-identical between the backends
   and that (c)'s published target tables reproduce term for term from them. Both
   of those observations are correct and the conclusion drawn from them is not:
   the inputs and the `f` tables were never the site. The site is the rim's `j`
   coordinate, and the classification is **`guide-gap`**. A fill that emits the
   rim from the profile chain implemented §8.2.2.1.1 step 3 exactly as written;
   the step was written as a standalone 1-D rule when it is a specialisation
   ([step 3's own caveat](08-02-02-01-profile-cell.md#step3-is-a-specialisation)). Emitting the rim from the
   resampled net per (g) item 3 is what closed the gap.
