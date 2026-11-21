# 8.9.2 The outer miter (reflex sector)

The outer miter only engages when **both** hold: the junction has `s ≥ 3`
beveled edges, and §8.9.1's **signed 3-D test returns a reflex verdict** for one of
its sectors. Those are two conditions, not three: the "firing margin" is **not** a
separate conjunct to test on top of the verdict — it is what the verdict's own
behaviour *looks like* from outside when the signed test is evaluated faithfully in
the true vertex-normal frame (§8.9.1 and §8.9.1's closing note are explicit that the
margin is a property of the signed test, not a constant to encode). That is why the
reported `216°` five-fan does not fire while a `210°` twelve-fan does: the test
returns non-reflex on the one and reflex on the other, and no span threshold
reproduces that. With fewer than three
beveled edges `miter_outer` is forced to `SHARP` regardless of the parameter —
a two-edge junction's single sector is treated as a plain meet. The reflex
sector's **leading beveled edge** — the `g_k` of the meet pair below — anchors the
repositioning below.

Let `B_1` be the sector's existing meet-point boundvert (§7.6.2), placed where
`g_k` and `g_(k+1)` cross. The two non-sharp modes rebuild the sector differently:

- **`PATCH` (a flat fill).** Add **two** new boundverts, giving the sector the
  triple `B_1 → B_2 → B_3`. `B_1` is tagged a **patch start**. `B_2` is the
  *middle* of the patch; any unbeveled legs the sector absorbed (§7.6.1) attach
  to `B_2` rather than to `B_1`. The patch is a short **flat quad strip** laid
  across the corner where the sharp V-join would have come to a point.
  `B_2` is **not** repositioned: it stays at the stored §7.6.2 meet-point while
  the reposition (below) slides only the two *ends* `B_1` and `B_3` back along
  their beveled edges. So the flat strip is a shallow **tent** — its two ends
  pulled back level with the neighbouring boundverts, its apex `B_2` still at the
  original reflex corner — rather than a chord flush between the two repositioned
  ends. This is the sole placement difference from `ARC`, which retains the
  meet-point only as its profile's *control* corner (§8.9.5) and adds no ring
  vertex there.
- **`ARC` (a rounded fill).** Add **one** new boundvert, giving the pair
  `B_1 → B_3`. `B_1` is tagged an **arc start**, and the *original* meet-point
  position is stored as the arc's **midpoint** — the stored arc midpoint of the
  boundvert's profile. That stored value is the circumscribing-square corner —
  the profile cell's `(1, 1)`, a control point. Whether the fill *reaches* it
  depends on the run's `profile` exponent: at the default `profile = 0.5` the
  fill is the quarter circle inscribed in the cell, bulging out toward the corner
  without arriving; at the square sentinel it runs along the cell's sides through
  the corner; at `profile = 0.25` it is the flat chord (§8.9.5, and its
  [exponent-scope blockquote](08-09-05-00-miter-profile.md#arc-exponent-scope)).

In both modes the new last boundvert `B_3` takes over `g_(k+1)`'s left side
(`g_(k+1)` now meets `B_3` instead of `B_1`), and `B_1` keeps `g_k`'s right
side. The added boundverts are first created **coincident** with `B_1` at the
meet-point and then moved by the repositioning rule.

This edge bookkeeping is exactly what makes the two arc ends **donate different
faces** for per-face customdata: `B_3` genuinely *owns* the beveled edge
`g_(k+1)`, while `B_1`'s own-beveled-edge slot is cleared and it retains `g_k`
only as a plain leg. The donor consequence — `B_3`'s cap sub-patch inherits the
reflex face, `B_1`'s inherits its non-reflex `g_k` neighbour, and the reflex
block therefore reaches exactly *one* arc end — is worked through in §8.9.5.3
(and summarised in §6.6.1's miter-split bullet).

**Repositioning (the outer-miter reposition step).** The two end boundverts `B_1`
and `B_3` are slid **back along their own beveled edges** until each lands in the
plane its neighbouring boundvert occupies, so the miter fill meets the adjacent
strips flush:

- `B_1` moves to the intersection of *(the line through the stored midpoint
  along `g_k`'s direction)* with *(the plane through the boundvert that
  precedes `B_1` in the ring, whose normal is `g_k`'s direction)*. In words:
  slide `B_1` along the reflex edge until it is level (perpendicular-to-the-edge)
  with the boundvert before the miter.
- `B_3` moves the same way using the **other** flanking beveled edge of the
  reflex sector (the edge that now meets `B_3`) and the plane through the
  boundvert that follows `B_3` in the ring.

If a line/plane intersection degenerates (parallel), fall back to a fixed slide
of `offset / (segments / 2)` along the edge. Read that divisor as a **real**
quotient, never an integer one: at `segments = 1` it is `0.5` and the fallback
slide is `2·offset`, not a division by zero. (An implementation that computes
`segments / 2` in integer arithmetic here divides by zero at `segments = 1`,
which is reachable — see the next paragraph.) **`spread` is not used by the outer
miter** — its placement is fully determined by the two neighbour planes.

**The outer miter has no `segments` floor either.** Its only gate is the
`s ≥ 3` beveled-edge count above (plus the §8.9.1 firing margin); `segments = 1`
does *not* suppress it. At one segment the enlarged ring is closed by the
**patch face** of §7.6.3 rather than by a grid, and the reposition above runs unchanged —
on the single-face reflex fixture the `ARC` arc-ends land at the same
`(∓0.51500, 0.27005, 0.72995)` at `segments = 1` as at `segments = 2`, and the
`PATCH` triple at the same `(∓0.51500, 0.27005, 0.72995)` / `(0, −0.24495,
1.24495)`. The full `segments = 1` dispatch — shared with the inner miter — is
§8.9.3.2; the element deltas are in §8.9.6.

**The reposition inherits the §7.6.2 meet-point — get that meet-point right
first.** The reposition above is a *relative* move: it slides `B_1`/`B_3` along
their edges starting from the stored meet-point `B_1`'s original §7.6.2
position (the reflex sector's boundvert). So the final arc-end positions are only
as correct as that inherited meet-point. This is the subtle failure mode worth
calling out explicitly, because a reflex sector is a **non-planar single-face
sector** and so is exactly where the §7.6.2 case-1 sector-normal choice bites: if
the meet-point was built with the reflex *face's* Newell normal instead of the
**edge-span cross product** (§7.6.2 case 1), it starts `~0.3` unit off along the
edge, and the reposition — though itself exact — faithfully carries that error
into `B_1`, `B_3`, the arc bulge, and every fill vertex the arc feeds. On the
single-face reflex fixture the correct chain is: §7.6.2 (edge-span normal) places
the reflex meet-point at `(0, -0.24495, 1.24495)`; the reposition then slides the
`ARC` arc-start back along its apex edge until level with the preceding
narrow-sector boundvert `(0.19480, 0.46937, 0.60908)`, landing the arc end at
`(0.51500, 0.27005, 0.72995)` — the live oracle value. Building the meet-point
with the face normal instead starts it at `(0, -0.21381, 0.94655)` and the same
reposition lands the arc end short. The reposition formula in this subsection is
**not** the thing to change to fix that divergence — the fix is upstream in §7.6.2.
(The flat-on-rim `z = 0` boundverts a reader may notice near the *un-beveled ends*
of the apex edges — e.g. `(0.90964, 0.94068, 0)` and `(0, 1.35435, 0)` — are a
*separate* mechanism again: they are **terminal far-end** cross-section samples,
flattened by the §8.2.2.1 terminal plane override, not outputs of this reflex
reposition at all.)

**Worked single-face `PATCH` on the same fixture.** `PATCH` reuses the *identical*
end reposition — its `B_1` and `B_3` land at the same `(∓0.51500, 0.27005,
0.72995)` the `ARC` arc-ends do, because the reposition slides the two flanking
edges' ends the same way regardless of miter mode. What differs is the middle:
`B_2` is left at the retained meet-point `(0, -0.24495, 1.24495)` (the §7.6.2
reflex crossing, unmoved), so the ring gains a third boundvert there. The two
flat chord profiles are then sampled at their straight segment-midpoints
`½(B_1 + B_2) = (∓0.25750, 0.01255, 0.98745)` — no bulge. The contrast to `ARC`
is exact and local: `ARC` keeps `(0, -0.24495, 1.24495)` only as its profile's
*control* corner and emits a single **pulled-in** bulge sample at `(0, 0.05673,
0.94327)` (a fraction `√2 − 1` off the chord toward that corner — that fraction is
this fixture's **default `profile = 0.5`** value of §8.9.5's general `2m − 1`,
`m = √profile`, and it runs from `0` at the straight exponent to `1` at the square
sentinel, where the sample *is* the corner), adding
no ring vertex at the corner; `PATCH` promotes the corner itself to the ring
boundvert `B_2` and emits two **un-pulled** flat samples flanking it.
*(Both quoted sample values are exact **as emitted** here only because this
fixture's chains are `segments = 2` **symmetric** cells — the arc's legs
`|midpoint − B_1| = |midpoint − B_3| = 0.892` — so the §8.2.2.1.1 boundary resample
is the identity on them. In general the raw profile point is the fill's **coarse
control point** and the emitted rim vertex is its §8.2.2.1.1 chord-fraction
resample; on a skewed cell, or at any non-power-of-two `segments`, the two differ.
See §8.9.5.1. And where the neighbouring sector's source table saturates, the
emitted rim is not a resample of *this* chain at all —
[`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate).)* Feeding
either enlarged ring through the §8.5.5.5 general grid (§8.9.5) yields the `+1`
(ARC) / `+2` (PATCH) boundvert deltas of §8.9.6 and the distinct `V/E/F` totals
the §9 A/B compare reads from the oracle.

**Single-face vs multi-face reflex sectors.** The `B_1 → B_3` construction above
is complete for a **single-face** reflex sector: one whose `> 180°` gap wraps a
*single* incident face with **no** absorbed unbeveled legs (§7.6.1) between its
two flanking beveled edges. That is the case where the reflex sector's two
flanks are consecutive beveled edges in the disk (nothing between them), so the
arc's two ends `B_1` and `B_3` are the *only* new boundverts the reflex face
needs, and the reflex face's boundary re-stitches to that pair exactly like a
non-miter junction sector (§7.6.3). A closed solid whose reflex apex has *exactly*
`s` beveled edges and no others (so the wide gap is one face) is single-face; this
is the minimal outer-miter shape.

A **multi-face** reflex sector is one whose `> 180°` gap **absorbs one or more
unbeveled legs** (§7.6.1) — the flanking beveled edges are *not* disk-adjacent,
and the run of unbeveled legs between them belongs to two or more faces that the
sector wraps. The `PATCH` bullet above already routes those absorbed legs to its
middle boundvert `B_2`. The `ARC` mode has no `B_2`, so the absorbed legs cannot
all attach to one point; instead they are **distributed along the arc's
profile samples**. At `segments ≥ 2`
the arc between `B_1` and `B_3` is realised as a chain of `segments + 1`
profile-sample vertices indexed `0 … segments`: index `0` sits at the `B_1` end,
index `segments` at the `B_3` end, and index `segments / 2` is the arc's bulge
midpoint (§8.9.5) — for **odd** `segments` the two central interior samples are
equidistant from the bulge, and the floor index `segments / 2` selects the
**leading** of the two (biased toward the `B_1` end), not the bulge itself, which
falls between them. ("The bulge" throughout §8.9.2 means the arc's **diagonal**
sample, `(m, m)` in cell coordinates with `m = √profile`; it is the 45° circle
point only at the default `profile = 0.5`, and at the square sentinel it is the
cell corner — §8.9.5's [exponent-scope blockquote](08-09-05-00-miter-profile.md#arc-exponent-scope). The
index arithmetic here is the same at every exponent.) Walk the absorbed legs in disk order across the reflex gap and
assign each a **profile-sample index**:

- the **first half** of the legs (the ones nearer the `B_1` flank) attach at
  sample index `0`;
- the **second half** (nearer the `B_3` flank) attach at sample index
  `segments`;
- if the leg count is **odd**, the single middle leg attaches at the bulge
  sample index `segments / 2` (**floor** division — so at `segments = 1` the
  middle index is `0` and the odd middle leg lands on the `B_1` end alongside the
  first-half legs, since a one-segment arc has no interior sample to land on;
  §8.9.3.2).

Each absorbed leg's far endpoint then re-stitches to the arc profile-sample
vertex at its assigned index rather than to a boundvert. This is the
**corner-opening** the reflex face needs: the multi-face reflex face that used to
close at the single meet-point now closes along a *run* of the arc's sample
vertices (from one leg's assigned sample, through the intervening samples,
to the next), so its rebuilt boundary threads through the arc instead of pinching
to a point. Note the two arc-end anchors — index `0` and index `segments` — are
**not** interior samples: they coincide with the `B_1` / `B_3` ends of the arc.
The interior samples (`0 < index < segments`) are **always** materialised as part
of the arc profile (§8.9.5) — they exist whether or not a leg is assigned to one.
What a leg *landing* on an interior sample changes is only where a face boundary
falls: a leg pinned to `s_i` splits the run there (two faces each stop at `s_i`),
whereas an interior sample no leg lands on is *threaded* by the single face that
straddles it. The precise per-face boundary sequence this produces is pinned for
`ARC` in §8.9.2.2 (even `segments`) and §8.9.2.3 (odd `segments`).

## 8.9.2.1 Multi-face reflex PATCH closure

The multi-face paragraph above fixes *where* each absorbed leg lands: for `PATCH`,
**every** absorbed leg attaches to the single middle boundvert `B_2` (§8.9.2). The
remaining piece is the **face-boundary rebuild** it implies — what vertex sequence
bounds each reflex face once its shared apex corner is opened. For `PATCH` this is
a bounded rule, pinned here to implementable depth. (For `ARC` — which tiles a
sampled run instead of fanning to a hub — the analogous rule is pinned in §8.9.2.2
for even `segments` and §8.9.2.3 for odd `segments`.)

**`PATCH` closes the reflex hole by a fan to a single hub — it does *not* tile a
run.** This is the load-bearing correction: an earlier reading of this section had
the reflex faces distributed across the `B_1 → B_2 → B_3` ring run by a monotonic
per-leg index assignment, with two faces growing to quads at the index steps. A
fresh oracle read-back (face→vertex incidence, not just positions) **refutes**
that. What BMesh actually does:

- `B_2` — the retained meet-point promoted to a real ring vertex (§8.9.2) — is the
  reflex sector's **SHARP V-join crossing** (§7.6.2), lifted to where the two
  flanking beveled edges' offset planes meet, a point that sits *above* the
  vanished apex. `B_2` becomes a **fan hub**.
- **Every** reflex face that used to close at the apex now closes at `B_2`: its
  apex corner is simply **relabeled to `B_2`**. The absorbed rim vertices between
  the two flanks are unbeveled and untouched, so each interior reflex face keeps
  its two rim vertices and gains `B_2` as its third corner — it stays a
  **triangle** `[B_2, R_k, R_{k+1}]`. The interior faces do **not** grow to quads,
  and they do **not** attach to `B_1` / `B_3`.

This interior fan is **identical to what the default `SHARP` outer join does at the
same junction**: `SHARP` relabels the apex to the very same lifted crossing and
fans the whole reflex rim to it. `PATCH` reuses that mechanism wholesale; its only
departure from `SHARP` is at the two flank faces, below. (Distributing the rim
faces across a *sampled* run is the **`ARC`** behavior — `ARC`'s middle sample is
an interior arc vertex, not a ring hub — which is exactly why `ARC` is still open
and `PATCH` is not.)

**The two flank faces open into pentagons.** `PATCH`'s sole departure from `SHARP`
is at the reflex sector's two flanking faces — the faces bounded by a flanking
*beveled* edge (`A–R_lead`, `A–R_trail`). Where `SHARP` leaves these as triangles
fanning to `B_2`, `PATCH` opens the sharp corner into the small flat patch. Each
flanking beveled edge already carries a **reflex-side boundvert** at the boundvert
plane — `B_1` for the leading edge, `B_3` for the trailing. The patch leg from that
boundvert up to the hub `B_2` is subdivided by the general grid (§8.9.5): at
`segments = 2` it gains one interior **shoulder** sample at the leg's midpoint. The
flank face's apex corner is replaced by the *whole* patch leg — hub, shoulder(s),
flank reflex boundvert — and its beveled rim vertex is replaced by that edge's
reflex-side **terminal boundvert** (ordinary beveled-edge termination, §8.3.0.2,
not a miter-specific step).

**Face rebuild summary.** For a reflex sector whose flanks are the beveled edges
`A–R_lead … A–R_trail`, wrapping absorbed rim vertices `R_a … R_b`:

- **interior faces** (both bounding legs unbeveled): each `[apex, R_k, R_{k+1}]` →
  triangle `[B_2, R_k, R_{k+1}]`.
- **the two flank faces** (one bounding leg the flanking beveled edge): →
  a face threading `B_2 → shoulder(s) → B_flank → T_flank → R_rim`. At
  `segments = s` the leg carries `s − 1` shoulder samples, so the flank face has
  `s + 3` vertices — a **pentagon** at `s = 2`.

The rim side of the interior faces is never subdivided (both rim vertices are kept
unbeveled and joined by a single unbeveled edge), so the interior faces stay
triangles at every `segments`; only the flank legs subdivide. There is **no**
per-leg index assignment and **no** quad-growth: the hub `B_2` absorbs the whole
interior fan.

**Worked trace — `octagonal_bipyramid`, `segments = 2`, `offset = 0.2`
(oracle-verified, fresh `bms_bevel` face→vertex read-back).** Bevel the three apex
legs `A–R1`, `A–R2`, `A–R3` of the eight-fan apex `A`. The rim octagon `R1 … R8`
sits at radius 1 in `z = 0` (`R_k` at `45·(k−1)°`); the beveled legs span
`R1 (0°) … R3 (90°)`, leaving the `270°` reflex gap `R3 → R4 → … → R8 → R1`. Five
absorbed legs `A–R4 … A–R8` and **six** reflex faces `[A,R3,R4]`, `[A,R4,R5]`,
`[A,R5,R6]`, `[A,R6,R7]`, `[A,R7,R8]`, `[A,R8,R1]` wrap the gap. `PATCH` builds:

```
B_1      = (-0.19194,  0.46338, 0.45712)   reflex boundvert of leading edge A–R3
B_2      = (-0.19194, -0.19194, 1.11243)   retained lifted meet-point — the fan hub
B_3      = ( 0.46338, -0.19194, 0.45712)   reflex boundvert of trailing edge A–R1
SH_lead  = (-0.19194,  0.13572, 0.78478)   grid midpoint of leg B_1 → B_2
SH_trail = ( 0.13572, -0.19194, 0.78478)   grid midpoint of leg B_3 → B_2
```

`B_2` sits on the reflex-side bisector column `x = y = −0.19194` (offset *into* the
reflex sector, away from the `+x,+y` bevel span) and is lifted to `z = 1.11243`,
**above** the apex `A = (0,0,1)` — not at `(0, 0, 0.72856)`, which is the pulled-in
`ARC` arc-mid sample, a different mechanism (§8.9.5). `B_1`, `SH_lead`, `B_2` are
evenly spaced along the leading edge's reflex offset line (`z`: `0.457 → 0.785 →
1.112`, equal `0.328` steps — the `segments = 2` subdivision of the patch leg);
`B_3`, `SH_trail`, `B_2` likewise along the trailing. The six reflex faces rebuild
as (`T3`, `T1` the reflex-side terminal boundverts of `A–R3`, `A–R1`):

```
old face      bounding legs              rebuilt boundary                    shape
[A,R3,R4]   flank A–R3, absorbed A–R4  → [B_2, SH_lead, B_1, T3, R4]       pentagon
[A,R4,R5]   absorbed A–R4, A–R5        → [B_2, R4, R5]                     triangle
[A,R5,R6]   absorbed A–R5, A–R6        → [B_2, R5, R6]                     triangle
[A,R6,R7]   absorbed A–R6, A–R7        → [B_2, R6, R7]                     triangle
[A,R7,R8]   absorbed A–R7, A–R8        → [B_2, R7, R8]                     triangle
[A,R8,R1]   absorbed A–R8, flank A–R1  → [B_3, SH_trail, B_2, R8, T1]     pentagon
```

with `R4 = (-0.70711, 0.70711, 0)`, `R5 = (-1, 0, 0)`, `R6 = (-0.70711, -0.70711,
0)`, `R7 = (0, -1, 0)`, `R8 = (0.70711, -0.70711, 0)`, `T3 = (-0.19194, 0.92050,
0)`, `T1 = (0.92050, -0.19194, 0)`. **All six faces carry the hub `B_2`.** The four
interior faces are bare triangles fanning to `B_2`; the two flank faces are
pentagons that thread the subdivided patch leg. `B_2` is therefore a **degree-7
hub**: it joins the five rim vertices `R4 … R8` plus the two shoulder samples
`SH_lead`, `SH_trail`. No interior face is a quad, and no rim face attaches to
`B_1` or `B_3`.

*(Contrast with the falsified rule this section replaces: it rebuilt `[A,R4,R5]`
as `[B_1, R4, R5]` and grew `[A,R5,R6]` / `[A,R6,R7]` to quads across a
`B_1 → B_2 → B_3` index step. The oracle does neither — `[A,R4,R5]` closes at the
hub as `[B_2, R4, R5]`, and every interior face is a triangle. The face-size
histogram still matches — `16` tri / `13` quad / `4` pent — because the four
interior triangles and the two flank pentagons balance against the cap-side quads;
the divergence the falsified rule produced was purely in the reflex-hole closure
*topology* (the hub's degree), not the counts.)*

**Implementability.** The multi-face `PATCH` closure needs **no new fill
mechanism**: the interior rim fan *is* the `SHARP` reflex fan (relabel the apex to
the retained lifted meet-point and fan the rim to it), and the two flank pentagons
are that same fan with the sharp corner opened by the already-materialised patch
leg (`B_flank`, its grid shoulder samples, `B_2`) plus ordinary beveled-edge
terminal boundverts (§8.3.0.2). An implementer builds this by: (1) reusing the
`SHARP` reflex-hole closure to fan every reflex face to `B_2`; then (2) at the two
flank faces only, splicing the leading/trailing patch leg between `B_2` and the
flank rim, growing those two triangles to `(s + 3)`-gons. If the `SHARP` multi-face
reflex fan is not yet correct on the loopmesh side, that fan is the prerequisite to
fix first — `PATCH` is a thin delta on top of it, not an independent construction.

## 8.9.2.2 Multi-face reflex ARC closure (even `segments`)

The multi-face paragraph of §8.9.2 fixes *where* each absorbed leg lands (its
profile-sample index); §8.9.2.1 pinned the `PATCH` face-boundary rebuild that
those indices imply. This subsection pins the `ARC` face-boundary rebuild — what
vertex sequence bounds each reflex face once its shared apex corner is opened
along the arc — to implementable depth for **even `segments`** (worked at
`segments = 2` and cross-checked at `segments = 4`). It is the `ARC` analogue of
§8.9.2.1, and it differs from `PATCH` in one structural way: `ARC` has **no** `B_2`
ring hub, so the reflex faces are **not** fanned to a single point — they **tile a
run of the arc's sample vertices**.

**Load-bearing correction: the interior arc sample is *always* materialised — even
when no leg lands on it.** An earlier reading of §8.9.2 inferred that for an
**even** number of absorbed legs the closure is "arc-end-only" — every leg maps to
index `0` or index `segments`, so *no interior arc vertex is added*. A fresh oracle
read-back (face→vertex incidence, not positions) **refutes** that, in the same way
§8.9.2.1's read-back refuted the run-tiling reading of `PATCH`. What BMesh actually
does: the arc between `B_1` and `B_3` is realised as its full profile — a chain of
`segments + 1` sample vertices `s_0 … s_segments`, **all** materialised as part of
the miter's [V-ADJ] grid (§8.9.5), *independent of how many legs the sector
absorbed*. The two ends coincide with the repositioned boundverts, `s_0 = B_1` and
`s_segments = B_3`; every interior `s_i` (`0 < i < segments`) is a real arc-profile
vertex whether or not any leg is assigned to it. The reflex faces then close along
**contiguous runs** of this sample chain — and a face whose two bounding legs
straddle an interior sample **threads through it** rather than skipping it. So the
even-leg case is *not* arc-end-only: it simply has one wide face that walks the
whole `s_0 → … → s_segments` run instead of two faces that each stop at the
interior sample.

**The rebuild rule.** Label the arc samples `s_0 … s_segments` with `s_0 = B_1`
(arc start on the leading beveled edge `A–R_lead`) and `s_segments = B_3` (arc end
on the trailing beveled edge `A–R_trail`). Give every absorbed leg its
profile-sample index by the §8.9.2 assignment (first half of the legs → `0`, second
half → `segments`, and — for an **odd** leg count — the single middle leg →
`segments / 2`). Then each reflex face `[apex, R_k, R_{k+1}]`, bounded by the two
legs `A–R_k` and `A–R_{k+1}` with assigned indices `i ≤ j`, rebuilds as the polygon
that keeps its two rim vertices and threads the **whole inclusive sample run**
`s_i, s_{i+1}, …, s_j` between them. The per-leg indices are non-decreasing in disk
order, so within a face `R_k` (the earlier leg in disk order) carries the lower
index `i` and `R_{k+1}` (the later leg) carries the higher index `j` — that pairing
is what fixes the winding below:

```text
[apex, R_k, R_{k+1}]  →  [ s_j, s_{j-1}, …, s_i, R_k, R_{k+1} ]
```

with face size `(j − i + 1) + 2 = (j − i + 3)`-gon. When both bounding legs share
one index (`i = j`) the run is the single sample `s_i` and the face is a triangle
`[s_i, R_k, R_{k+1}]`; when the indices differ the face grows by one vertex per
interior sample crossed. The rim edge `R_k–R_{k+1}` is never subdivided (both rim
verts are unbeveled and joined by one unbeveled edge), exactly as for `PATCH`.

**The two flank faces** — bounded by a flanking *beveled* edge rather than an
absorbed leg — substitute that edge's reflex-side **terminal boundvert** (`T_lead`
/ `T_trail`, the ordinary beveled-edge termination of §8.3.0.2, not a miter-specific
vertex) for the rim vertex on the beveled side, and use the edge's own arc end
(`s_0 = B_1` for the leading flank, `s_segments = B_3` for the trailing flank) as
its single sample. Because the first absorbed leg is assigned index `0` and the last
index `segments`, each flank face shares its sample with the adjacent interior face
and stays a triangle: `[B_1, T_lead, R_first]` and `[B_3, R_last, T_trail]`.

**Face rebuild summary** (reflex sector flanked by beveled edges `A–R_lead …
A–R_trail`, wrapping absorbed rim verts `R_a … R_b`):

- **leading flank** `[apex, R_lead, R_a]` → triangle `[B_1, T_lead, R_a]`.
- **interior faces** `[apex, R_k, R_{k+1}]` → `(j − i + 3)`-gon threading the
  sample run `s_i … s_j` given the two legs' indices `i, j`.
- **trailing flank** `[apex, R_b, R_trail]` → triangle `[B_3, R_b, T_trail]`.

Unlike `PATCH`, the interior faces do **not** all collapse to a hub triangle: the
sector's total interior-face vertex budget grows with `segments` because the wide
straddle face threads every interior sample. There is **no** `B_2` and **no** fan.

**Worked trace — `octagonal_bipyramid`, `segments = 2`, `offset = 0.2`
(oracle-verified, fresh `bms_bevel` face→vertex read-back).** Bevel the three apex
legs `A–R1`, `A–R2`, `A–R3` of the eight-fan apex. The rim octagon `R1 … R8` sits at
radius 1 in `z = 0` (`R_k` at `45·(k−1)°`); the beveled legs span `R1 (0°) …
R3 (90°)`, leaving the `270°` reflex gap `R3 → R4 → … → R8 → R1`. Five absorbed
legs `A–R4 … A–R8` (an **odd** count) and six reflex faces `[A,R3,R4] … [A,R8,R1]`
wrap the gap. Result **V/E/F = 27 / 57 / 32**, face histogram **16 tri / 14 quad /
2 pent** (Euler `27 − 57 + 32 = 2`; the SHARP baseline on the same input is
`25 / 54 / 31`, `18 tri / 11 quad / 2 pent`). `ARC` builds the three arc samples

```
s_0 = B_1  = (-0.19194,  0.46338, 0.45712)   arc start, leading edge A–R3
s_1 = mid  = ( 0.00000,  0.00000, 0.72856)   interior bulge sample (pulled in, §8.9.5)
s_2 = B_3  = ( 0.46338, -0.19194, 0.45712)   arc end, trailing edge A–R1
```

with `s_1` the single interior sample. (`s_1` is quoted as *emitted*, and at this
trace's default `profile = 0.5` — this
three-edge fan's arc cell is **symmetric** (`|midpoint − B_1| = |midpoint − B_3| =
0.92676`), so at `segments = 2` the §8.2.2.1.1 boundary resample is the identity and
the emitted bulge coincides with the raw **diagonal** arc sample, which at this
profile is the 45° point. Change the profile — or skew that cell, or move off
`segments ∈ {2, 4, 8, …}` — and they part company; see §8.9.5.1.) Five legs, odd, so the middle leg `A–R6`
pins `s_1`; the assignment is `A–R4→0, A–R5→0, A–R6→1, A–R7→2, A–R8→2`. The six
reflex faces rebuild as (`T3`, `T1` the reflex-side terminal boundverts of `A–R3`,
`A–R1`):

```
old face      legs → indices          rebuilt boundary               shape
[A,R3,R4]   flank / A–R4→0          → [B_1, T3, R4]                 triangle
[A,R4,R5]   A–R4→0,  A–R5→0         → [B_1, R4, R5]                 triangle
[A,R5,R6]   A–R5→0,  A–R6→1         → [s_1, B_1, R5, R6]            quad  (run 0→1)
[A,R6,R7]   A–R6→1,  A–R7→2         → [B_3, s_1, R6, R7]            quad  (run 1→2)
[A,R7,R8]   A–R7→2,  A–R8→2         → [B_3, R7, R8]                 triangle
[A,R8,R1]   A–R8→2 / flank          → [B_3, R8, T1]                 triangle
```

with `R4 = (-0.70711, 0.70711, 0)`, `R5 = (-1, 0, 0)`, `R6 = (-0.70711, -0.70711,
0)`, `R7 = (0, -1, 0)`, `R8 = (0.70711, -0.70711, 0)`, `T3 = (-0.19194, 0.92050,
0)`, `T1 = (0.92050, -0.19194, 0)`. The two quads straddle the interior sample
`s_1` — one on each side of the odd middle leg — so on the reflex-hole side `s_1`
is a **degree-3** interior arc vertex (it joins `B_1`, `B_3`, `R6`): in the quad
`[s_1, B_1, R5, R6]` `s_1`'s two neighbours are `B_1` and `R6` — `R5` sits across
the quad from it and is not adjacent to it — and in `[B_3, s_1, R6, R7]` its two
neighbours are `B_3` and `R6`, so the shared middle-leg rim vertex `R6` (rim of the odd middle leg `A–R6`
that pins `s_1`) is the third neighbour. No reflex face is a pentagon here;
the two pentagons in the histogram are cap-side faces of the beveled edges, not
reflex-hole faces.

*(Contrast with `PATCH` on the identical input, §8.9.2.1: `PATCH` promotes the
retained lifted meet-point to a ring **hub** `B_2` and fans all six reflex faces to
it — four bare triangles `[B_2, R_k, R_{k+1}]` and two flank pentagons — giving a
degree-7 hub. `ARC` has no such hub: its middle sample `s_1` is an *interior arc
vertex* the two step-faces thread, and every interior face is a triangle or a quad,
never fanned to one point. This is the exact behavioural split §8.9.2.1 flagged —
"distributing the rim faces across a sampled run is the `ARC` behavior".)*

**Cross-check — even leg count (`octagonal_bipyramid`, four beveled edges,
`segments = 2`).** Beveling `A–R1 … A–R4` (spanning `135°`) leaves the `225°`
reflex gap with **four** absorbed legs `A–R5 … A–R8` (an **even** count) and five
reflex faces. This is the case the falsified "arc-end-only" reading claimed adds no
interior vertex. The oracle (V/E/F `32 / 67 / 37`, `18 tri / 15 quad / 4 pent`)
**does** materialise the interior sample `s_1` and threads one face through it:
with the even assignment `A–R5→0, A–R6→0, A–R7→2, A–R8→2` (no leg on `s_1`), the
face `[A,R6,R7]` straddles the full `0→2` run and rebuilds as the **pentagon**
`[B_3, s_1, B_1, R6, R7]`, while `[A,R5,R6]` and `[A,R7,R8]` stay triangles at the
two ends. So the even-leg case is one pentagon plus four triangles — *not*
arc-end-only, and `s_1` is real.

**Cross-check — even `segments` beyond 2 (`octagonal_bipyramid`, three beveled
edges, `segments = 4`).** The arc now carries five samples `s_0 … s_4`; the odd
five-leg assignment is `A–R4→0, A–R5→0, A–R6→2, A–R7→4, A–R8→4`. The two step-faces
each thread the two-index run through their **un-pinned** intermediate samples and
become **pentagons**: `[A,R5,R6]` rebuilds as `[s_2, s_1, B_1, R5, R6]` (run `0→2`,
threading `s_1`) and `[A,R6,R7]` as `[B_3, s_3, s_2, R6, R7]` (run `2→4`, threading
`s_3`). The flank and both-ends faces stay triangles. This confirms the run-tiling
rule generalises across even `segments`: a face spanning an index run of length
`d = j − i` grows to a `(d + 3)`-gon, threading every interior sample the run
crosses.

**Implementability.** The even-`segments` multi-face `ARC` closure needs no new
fill primitive beyond the arc profile the single-face `ARC` path already builds
(§8.9.5): (1) build the arc's `segments + 1` sample vertices `s_0 … s_segments`
with `s_0 = B_1`, `s_segments = B_3` (§8.9.2 reposition, §8.9.5 bulge sampling —
and note that the *emitted* interior samples are the §8.2.2.1.1 chord-fraction
resample of those raw arc points, §8.9.5.1, which is the identity here only because
this driver's arc cell is symmetric and `segments` is 2 or a power of two);
(2) assign each absorbed leg its index by the §8.9.2 first-half / middle / second-
half rule; then (3) walk the reflex faces in disk order and rebuild each
`[apex, R_k, R_{k+1}]` as `[s_j … s_i, R_k, R_{k+1}]` over the inclusive sample run
between the two legs' indices, substituting the terminal boundvert on a flank face's
beveled side. The interior samples are always emitted; a face that crosses them
threads them. This is the run-walk over the general multi-segment adjacency-grid
boundary (§8.5.5) applied to the miter arc — the mechanism §8.9.2.1 correctly noted
`PATCH` does *not* use.

**Positioning the flanking beveled edges' cross-section interior samples
(`segments = 2`).** The two flanking beveled edges (`A–R_lead`, `A–R_trail`) each
carry an ordinary cross-section profile chain (§8.2.2.1) running from a plain
shoulder meet to the repositioned arc-start boundvert (`B_1` on the leading side,
`B_3` on the trailing). Because the reposition slides `B_1`/`B_3` inward along the
beveled edge, that cross-section cell is **skewed** — its two legs have unequal
length — and at `segments = 2` its single interior sample is **not** the naive 45°
cell point. It is the [V-ADJ] boundary resample of **§8.2.2.1.1**: build the
cross-section at the doubled (4-segment) resolution and read the sample back off
that finer polyline at the 2-segment *chord* fraction of the 45° point. **At
`segments = 2`** the naive 45° placement is exact for every *symmetric*
(equal-offset) cross-section — the interior sector edges `A–R2 …`, and every
non-miter strip — but off by ~0.0005 world-units (≈50 quanta) on the skewed
arc-flanking pair, which is precisely the residual that had held row **B2** below
full parity. Apply §8.2.2.1.1's resample unconditionally; at `segments = 2` it is
the identity on the symmetric cells. (That "symmetric ⇒ exact" exemption is a
`segments = 2` fact only — at non-power-of-two `segments` the symmetric chains move
too, §8.9.5.2. Running the resample unconditionally is correct at every count; a
skew *test* is not.)

> **Odd `segments`.** The rule above is pinned and oracle-verified for **even**
> `segments` (2 and 4). Odd `segments` (`3, 5, …`) is the same run-tiling rebuild
> with **one** structural difference — the odd-middle-leg index `segments / 2` is
> an integer **floor**, so for odd `segments` it lands one sample *toward the
> leading end* of the geometric centre and splits the arc run **asymmetrically**.
> That case is now pinned, oracle-verified, in §8.9.2.3 below.

## 8.9.2.3 Multi-face reflex ARC closure (odd `segments`)

This subsection pins the `ARC` face-boundary rebuild for **odd** `segments`
(`3, 5, …`), the analogue of §8.9.2.2. The whole run-tiling machinery of §8.9.2.2
carries over **unchanged**: build the arc's `segments + 1` samples `s_0 … s_segments`
(all interior samples always materialised, §8.9.5), assign each absorbed leg its
profile-sample index, then rebuild each reflex face `[apex, R_k, R_{k+1}]` as the
polygon that keeps its two rim vertices and threads the **inclusive** sample run
`s_i … s_j` between its two legs' indices `i ≤ j`. Only **one** thing is genuinely
new, and it is combinatorial, not geometric.

**What changes at odd `segments`: the arc has an *even* sample count and no
exact-midpoint sample.** At even `segments` the arc's `segments + 1` samples are
odd in number and the bulge sits *on* the middle sample `s_{segments/2}` (`s_1` at
`segments = 2`). At odd `segments` the arc has an **even** number of samples
`segments + 1`, so there is **no** sample at the bulge — the arc's diagonal
sample, the 45° point only at the default round profile (the blockquote below
scopes this, as it does every coordinate in this subsection) — and the bulge falls
*between* the two central samples `s_{(segments-1)/2}` and `s_{(segments+1)/2}`,
which sit symmetrically on either side of it. This does **not** change the fill:
the samples are still evenly spaced along the arc by §8.9.5, and the two central
samples are mirror images of each other across the reflex sector's bisector. It
only means the odd-middle *leg* cannot land on a bulge sample, because there
isn't one.

> **The combinatorics of this subsection — above and below — are
> exponent-independent; the *positions* are not.**
> Everything this subsection pins — the floor index, the run split, which face
> threads which sample, and the "no sample at the bulge" parity statement above —
> depends only on the sample **count**, so it holds at every
> `profile`. The quoted coordinates, and every use of the word "bulge" or "45°",
> are at the default `profile = 0.5`. At a
> non-round exponent the same `s_k` sit elsewhere on the same chain, and at the
> square sentinel they sit on the cell's *sides*: §8.9.5.1's
> [square-sentinel law](08-09-05-00-miter-profile.md#arc-square-sentinel) works this very driver at
> `segments = 3` and `5`.

**The load-bearing convention: the odd-middle leg attaches at the integer floor
index `segments / 2`.** For an **odd absorbed-leg count**, the single middle leg
is assigned sample index `segments / 2` computed as **integer floor division**
(the §8.9.2 assignment, read literally). At even `segments` this is the exact
middle (`2 / 2 = 1`, `4 / 2 = 2`). At **odd** `segments` the floor lands **one
sample short of the geometric centre, toward the `B_1` (leading) end**:
`3 / 2 = 1` (not the geometric centre `1.5`), `5 / 2 = 2` (not `2.5`). So the
middle leg pins a sample biased toward the leading flank. This is a *convention*
that read-back pins — it is **observed** that BMesh floors rather than rounds, and
the bias is toward the leading (`s_0 = B_1`) end, not the trailing end. The
consequence is an **asymmetric run split**: the two faces flanking the middle leg
get runs of unequal length even though the arc geometry is symmetric. The face on
the leading side of the middle leg spans the **shorter** run `[0 → segments/2]`
(length `segments/2`); the face on the trailing side spans the **longer** run
`[segments/2 → segments]` (length `⌈segments/2⌉`).

**Which run each adjacent face owns vs shares.** The middle-leg sample
`s_{segments/2}` is the **shared** endpoint of those two runs — it is the last
sample of the leading-side face's run and the first sample of the trailing-side
face's run, so both flanking faces include it, joined at the middle leg's rim
vertex `R_mid`. Every *other* interior sample the two runs cross is threaded by
exactly **one** face (the one whose run crosses it) and is not shared. So the
odd-middle leg's insertion splits the arc run into two spans that **share only the
one sample they meet at**; all remaining interior samples belong to whichever
span brackets them.

**Face rebuild summary** (reflex sector flanked by beveled edges `A–R_lead …
A–R_trail`, wrapping absorbed rim verts `R_a … R_b`; identical in form to §8.9.2.2,
only the middle index differs):

- **leading flank** `[apex, R_lead, R_a]` → triangle `[B_1, T_lead, R_a]`.
- **interior faces** `[apex, R_k, R_{k+1}]` → `(j − i + 3)`-gon threading the
  sample run `s_i … s_j` given the two legs' indices `i, j`, with the odd-middle
  leg's index taken as the floor `segments / 2`.
- **trailing flank** `[apex, R_b, R_trail]` → triangle `[B_3, R_b, T_trail]`.

**Worked trace — `octagonal_bipyramid`, `segments = 3`, `offset = 0.2`
(oracle-verified, fresh `bms_bevel` face→vertex read-back).** Bevel the three apex
legs `A–R1`, `A–R2`, `A–R3`. The rim octagon `R1 … R8` sits at radius 1 in `z = 0`;
the beveled legs span `R1 (0°) … R3 (90°)`, leaving the `270°` reflex gap
`R3 → R4 → … → R8 → R1` with five absorbed legs `A–R4 … A–R8` (**odd** count) and
six reflex faces. Result **V/E/F = 37 / 78 / 43**. The arc carries **four** samples

```
s_0 = B_1 = (-0.19194,  0.46338, 0.45712)   arc start, leading edge A–R3
s_1       = (-0.09167,  0.13719, 0.68304)   interior sample (leading of centre)
s_2       = ( 0.13719, -0.09167, 0.68304)   interior sample (trailing of centre)
s_3 = B_3 = ( 0.46338, -0.19194, 0.45712)   arc end, trailing edge A–R1
```

with `B_1` and `B_3` **identical to the `segments = 2` values** (the outer-miter
end reposition is segments-independent), and `s_1`, `s_2` mirror images across the
sector bisector (the `x ↔ y` swap that exchanges the two flanking edges). The 45°
bulge falls **between** `s_1` and `s_2`; no sample sits on it. Five legs, odd, so
the middle leg `A–R6` pins `s_{3/2} = s_1` (floor, **not** `s_2`); the assignment
is `A–R4→0, A–R5→0, A–R6→1, A–R7→3, A–R8→3`. The six reflex faces rebuild as
(`T3`, `T1` the reflex-side terminal boundverts of `A–R3`, `A–R1`, at
`(-0.19194, 0.92050, 0)` / `(0.92050, -0.19194, 0)`):

```
old face      legs → indices          rebuilt boundary               shape
[A,R3,R4]   flank / A–R4→0          → [B_1, T3, R4]                 triangle
[A,R4,R5]   A–R4→0,  A–R5→0         → [B_1, R4, R5]                 triangle    (run 0→0)
[A,R5,R6]   A–R5→0,  A–R6→1         → [s_1, B_1, R5, R6]            quad        (run 0→1)
[A,R6,R7]   A–R6→1,  A–R7→3         → [B_3, s_2, s_1, R6, R7]       pentagon    (run 1→3)
[A,R7,R8]   A–R7→3,  A–R8→3         → [B_3, R7, R8]                 triangle    (run 3→3)
[A,R8,R1]   A–R8→3 / flank          → [B_3, R8, T1]                 triangle
```

with `R4 = (-0.70711, 0.70711, 0)`, `R5 = (-1, 0, 0)`, `R6 = (-0.70711, -0.70711,
0)`, `R7 = (0, -1, 0)`, `R8 = (0.70711, -0.70711, 0)`. The **asymmetry is the whole
point**: the leading-side step face `[A,R5,R6]` is a **quad** (run `0→1`, length 1)
and the trailing-side step face `[A,R6,R7]` is a **pentagon** (run `1→3`, length 2),
even though the arc `s_0 … s_3` is geometrically symmetric — because the floor
index `segments/2 = 1` pins the middle leg one sample toward `B_1`. The shared
sample is `s_1`: it is the last sample of the quad's run and the first of the
pentagon's run, and the two step faces meet at it and at the middle leg's rim
vertex `R6`. The un-pinned interior sample `s_2` is threaded by the pentagon
alone. On the reflex-hole side `s_1` is therefore a **degree-3** interior arc
vertex (joining `B_1` via the leading quad, and `s_2` and `R6` via the trailing
pentagon), while `s_2` is **degree-2** on the hole side (threaded by the single
pentagon, joining `B_3` and `s_1`).

**Cross-check — `octagonal_bipyramid`, `segments = 5`, three beveled edges
(oracle-verified).** The arc now carries **six** samples `s_0 … s_5`; the odd
five-leg middle index is `segments/2 = 2` (floor of `2.5`), so `A–R6→2` and the
assignment is `A–R4→0, A–R5→0, A–R6→2, A–R7→5, A–R8→5`. The two step faces span
the two unequal runs and grow accordingly: `[A,R5,R6]` rebuilds as
`[s_2, s_1, B_1, R5, R6]` (run `0→2`, a **pentagon**, threading `s_1`) and
`[A,R6,R7]` as `[B_3, s_4, s_3, s_2, R6, R7]` (run `2→5`, a **hexagon**, threading
`s_3`, `s_4`). Again the shared sample is the middle-leg sample `s_2`, the
leading-side face is shorter (run length 2) and the trailing-side face longer (run
length 3) — the same floor bias, generalised. This confirms the odd-`segments`
rule is the even-`segments` rule of §8.9.2.2 with the middle index read as an
integer floor: a face spanning an index run of length `d = j − i` grows to a
`(d + 3)`-gon threading every interior sample the run crosses.

**Cross-check — odd `segments` with an *even* leg count (`octagonal_bipyramid`,
four beveled edges, `segments = 3`).** Beveling `A–R1 … A–R4` leaves the `225°`
reflex gap with **four** absorbed legs `A–R5 … A–R8` (an even count, no middle
leg). The assignment is `A–R5→0, A–R6→0, A–R7→3, A–R8→3`, and the single wide face
`[A,R6,R7]` straddles the **full** `0 → 3` run, threading **both** interior
samples `s_1, s_2` and rebuilding as a **hexagon** `[B_3, s_2, s_1, B_1, R6, R7]`
(the `segments = 3` widening of the `segments = 2` pentagon `[B_3, s_1, B_1, R6,
R7]` of §8.9.2.2), the two end faces staying triangles. So the even-leg case at
odd `segments` needs no middle-index convention at all — it is the §8.9.2.2 even-leg
rule with the extra interior sample threaded.

**Implementability.** The odd-`segments` closure reuses the even-`segments`
procedure of §8.9.2.2 verbatim, with a **single** change: when the absorbed-leg
count is odd, the middle leg's sample index is `segments / 2` under integer floor
division (so it is one sample short of the arc's geometric centre, toward `B_1`).
Everything else — the arc build, the first-half/second-half assignment, the
inclusive-run face walk, the flank-face terminal-boundvert substitution — is
identical. No new fill primitive, no exact-midpoint sample, and no per-side
special case beyond the floor.

This subsection pins the reflex-hole **face-boundary combinatorics** (which face
threads which arc-sample run). The **positional / fill substrate** those samples
live in — how the `segments + 1` arc samples `s_0 … s_segments` are *placed*
(§8.9.5.1), how the two flanking beveled edges' skewed cross-sections supply their
`segments − 1` interior samples (§8.9.5.2), and how the enlarged `(s + 1)`-boundvert
ring is capped by the general valence-`(s + 1)` grid whose **odd** parity closes on
a central `(s + 1)`-gon (§8.9.5.3) — is pinned separately in §8.9.5. Together those
give the odd-`segments` outer miter to implementable depth: the reflex-hole tiling
here plus the arc-build and odd-parity cap fill there.
