# 8.6.3 `profile_type` and `custom_profile`

`profile_type` selects between the analytic family above and a user-supplied
curve:

- **`SUPERELLIPSE`** — the analytic case. The cross-section is the `u^r + v^r = 1`
  quadrant; the sampler (§8.6.4) places `segments + 1` even-chord points on
  it. This is the case the `profile` scalar and §8.6.2 govern.
- **`CUSTOM`** — the cross-section is a **user-authored curve in profile space**,
  carried by `custom_profile`. Conceptually the custom profile is a 1-D curve in
  the same `(u, v)` cell, presented to the sampler as an already-tabulated chain
  of `segments + 1` sample points `(x_i, y_i)` — running corner-to-corner
  whenever `segments` reaches the curve's control-segment count, and a
  *sub-chain* with unpinned ends when it does not (§8.6.3.1(4).3). The
  curve widget owns its own internal spacing (the user shapes it directly), so
  [S] does **not** run the even-chord solve for a custom profile — it
  **reads the curve's tabulated samples** at the requested resolution and uses
  them as the `(u_k, v_k)` chain.

  > **"The chain" is the sampler's input, not necessarily the ring's output.** Do
  > not read the paragraph above as "the ring always carries these `segments + 1`
  > points". Which fill owns the sector decides:
  >
  > - a **[V-ADJ]** cap applies §8.2.2.1.1's chord-fraction read-back against a
  >   finer polyline, exactly as it does for the analytic case, so its **emitted**
  >   rim is that read-back — which *reduces to* this chain at
  >   `segments ∈ {4, 8, 16, …}`, and also on any all-vector-handle net **on the
  >   `n ≥ E` branch**, but is not in general equal to it. (And "that read-back" is
  >   the `k` axis of a **two-axis** read whose `j` axis belongs to the neighbouring
  >   sector; the 1-D form is the `j*_rim = 0` specialisation, which holds on every
  >   well-conditioned ring and not universally — §8.6.3.1(4).4's
  >   [scope note](08-02-02-01-profile-cell.md#step3-is-a-specialisation).) (The `n ≥ E` qualifier
  >   is load-bearing: an all-vector net with `E ≥ 3` at `segments = 2` takes
  >   §8.6.3.1(4).3's *jump*, whose sub-chain's chord fractions differ grossly from
  >   those of the full control polyline the finer chain traces. The split net of
  >   §8.6.3.1(4).4 reaches that same mechanism and measures ≈`4.6e-2` in the widest
  >   widget component.)
  > - every **non-[V-ADJ]** fill (§8.3.0.2 poly-filled terminal, §8.3.0.3
  >   two-sector weld, §8.3 cutoff, §7.6 single-segment strip, §8.2.2.1 terminal
  >   far-end cross-section) emits this chain raw, at every `segments`.
  >
  > And the [V-ADJ] fill reads a *second* chain, at a different resolution, that
  > this bullet does not mention. All of it is §8.6.3.1(4).4, whose per-consumer
  > table is the authority on which reader gets which chain; an implementation that
  > lays this chain straight into every ring diverges on the [V-ADJ] caps, and one
  > that read-backs every ring diverges on all the others.

  **`profile_type` is not purely a sampling choice — it has two further effects,
  one on *positions* and one on *topology*.** Both live at the terminal fill
  (§8.3.0.1 / §8.3.0.2), and both are keyed on the **type**, never on the `profile`
  value:
  - **positional:** a non-adjacent leg vert slides `offset·√2` rather than the plain
    offset (the same lengthening superellipse `profile < 0.25` gets) — the pivot is
    pushed out to the profile box's far corner, because a custom curve, like a concave
    notch, can reach that corner and a pivot left at the plain offset would sit inside
    the swept cross-section (§8.3.0.1 derives the bound). The lengthened slide is
    still subject to §4.1's clamp, which it reaches from `offset = |leg| / √2` —
    so on these two branches, and only on them *by a profile-keyed route*, a leg
    vert routinely ends up pinned `5e-5` short of its leg's far endpoint. (The
    `offset_type` re-measurement of §4.3 reaches the same clamp on any profile
    and is not keyed on this branch at all; see §4.1's "profile is not the only
    route in".)
  - **topological:** at a three-boundvert terminal, a leg vert lying in the profile
    plane makes the fill emit its ring **whole** instead of fanning it, so the fill's
    *face count* depends on `profile_type`. This is the only place in the operator
    where it does.

  Two further details an implementer must respect:
  - **Resolution request — there are exactly *two* requests, not one per
    consumer.** The custom curve is resampled twice and both results are kept for
    the whole operation: once at `segments + 1` (the *target* chain) and once at
    `doubled_resolution + 1` — this guide's name for the power of two at least
    `segments` and at least `4`, the same count §8.2.2.1.1 step 1 calls `N` (the
    *doubled* chain).
    Every profile read at any *other* resolution — and the adjacency fill's
    doubling cascade makes several — is an **index stride of the doubled chain**,
    never a third resample. That distinction is inert for an analytic
    superellipse and decisive for a custom curve; the schedule, and which chain
    each consumer reads, is **§8.6.3.1(4).4**. **How** the curve produces a chain
    of an arbitrary requested length from its control points is the evaluation
    model of §8.6.3.1 items (1)–(3).
  - **Axis convention.** The curve widget stores its samples in its own
    `(x, y)`; mapping into the cell's `(u, v)` is a fixed coordinate swap (the
    widget's `y` becomes the cell `u`, its `x` becomes the cell `v`), so that the
    curve's start/end land on the cell's `(0,1)`/`(1,0)` ring corners the same
    way the analytic quadrant does. Pin the swap once and the rest of the
    pipeline (§8.2.2.1's `cell_to_3d`, the projection) is identical to the
    analytic path. §8.6.3.1 restates the swap precisely against the widget's
    own start/end corners.

  A custom profile has **no closed-form spacing shortcut and no superellipse
  exponent**; it bypasses §8.6.2 and §8.6.4 entirely and supplies its chain
  directly. The one new piece of machinery — turning a control-point definition
  into that chain — is distilled in §8.6.3.1.

<a id="custom-profile-evaluation-model"></a>

## 8.6.3.1 The custom-profile evaluation model: control points → sample chain

§8.6.3 treats the custom profile's sample chain as a given. This subsection is
the one canonical home for **how that chain is produced from the curve's
control-point definition** and **how it is oriented onto the ring's two
boundverts** — everything else downstream of the chain (the axis swap,
§8.2.2.1's `cell_to_3d`, the projection) is identical to the analytic path. A
custom profile therefore introduces two pieces of new machinery: the
control-point→chain evaluation (steps (1)–(4)), and — because an asymmetric
curve is not diagonal-symmetric the way a superellipse quadrant is — a
handedness/orientation decision (step (6)) that the analytic path never needs. A
reader must be able to reproduce the chain for a given control-point set (or
named preset) *and* pin its orientation onto the boundvert pair from this section
alone.

**(1) The control-point definition.** A custom profile is an **ordered list of
profile points** in the widget's `(x, y)` space (the unit square, with the
default start point at `(1, 0)` and end point at `(0, 1)`). Each profile point
carries:

- a **position** `(x, y)`;
- a **pair of per-side interpolation flags** — the **arriving-handle kind**
  (governing the segment that arrives at the point, i.e. its "left" side) and the
  **leaving-handle kind** (governing the segment that leaves it, its "right"
  side). Each flag is one of four handle kinds, reusing the Bézier
  handle vocabulary: **vector** (the handle points one-third of the way toward
  the neighbouring control point, producing a straight segment), **auto** (the
  handle is derived from the neighbours to give a smooth tangent — the math is
  in step (2)), **free** (an explicit, independently-placed handle position),
  and **aligned** (an explicit handle whose opposite is forced collinear through
  the point). The built-in presets use only **vector** and **auto**; free /
  aligned matter only for user-authored curves;
- for the free / aligned kinds, an explicit **handle location** on each side.

There are also curve-level option flags. Two affect *evaluation*: a
"sample straight edges" flag (whether purely-straight segments get interior
samples, off by default) and a "sample by even lengths" flag (whether the final
resample is by arc-length rather than by parameter, off by default). Bevel
leaves both **unset**, which fixes the spacing rule stated in step (4). A
"clip" flag keeps control points inside the unit square but does not change the
evaluated shape.

The definition also names a **preset** (step (3)) and carries two derived,
recomputable tables — a dense internal table and the exact-length **segment
table** the bevel sampler copies from. Neither derived table is part of the
definition; both are regenerated from the control points on demand.

**(2) Per-segment interpolation.** Consecutive control points `P_i` and
`P_{i+1}` are joined by a **cubic Bézier segment** whose four control values are
`P_i`, the *right* handle of `P_i`, the *left* handle of `P_{i+1}`, and
`P_{i+1}`. The handle positions are derived from the flags before sampling:

- **Vector handle.** Placed one-third of the way from its point toward the
  relevant neighbour: the right handle of `P_i` sits at
  `P_i + (P_{i+1} − P_i)/3`, the left handle of `P_{i+1}` at
  `P_{i+1} + (P_i − P_{i+1})/3`. A segment whose *both* bordering handles are
  vector handles is therefore a straight chord.
- **Auto handle.** Let `a = P − P_prev` and `b = P_next − P`, and write `|a|`,
  `|b|` for their lengths **each floored to `1` when the vector itself is zero**.
  The tangent direction is the sum of the two unit vectors,
  `t = a/|a| + b/|b|`, and a scale `L = |t| · 2.5614` sets the handle reach (the
  constant `2.5614` is a fixed auto-handle tuning factor with no simpler closed
  form — reproduce it verbatim for parity). When `L ≠ 0` the left handle is
  `P − t·(|a|/L)` and the right handle is `P + t·(|b|/L)`. For two ordinary
  neighbours that means a longer adjacent segment gets a proportionally longer
  handle. This is the standard smooth "auto" tangent; a run of auto points
  reproduces a Catmull-Rom-like curve.

  **The zero-length floor is not merely a division guard, and where it bites it
  inverts the length rule.** The floored length appears in *two* places: inside
  the unit vectors that set the tangent **direction**, and again in the reach
  factors `|a|/L`, `|b|/L` that set the handle **lengths**. A zero neighbour
  vector therefore contributes **nothing to `t`** — the zero vector divided by
  the floor is still the zero vector, so `t` collapses to the other side's unit
  vector alone — while contributing a **unit** length to its own reach. Take
  `b = 0`: then `t = a/|a|` is a unit vector, `L = 2.5614` exactly, and the right
  handle sticks out by `1/2.5614 ≈ 0.3904`. That is the *longest* reach any
  handle can take on a curve confined to the unit square, and it is handed to the
  side whose neighbour is the *shortest* possible. Read the "proportionally
  longer" sentence above as applying to non-degenerate neighbours only. This
  configuration is reachable from a stock preset, not only from hand-built nets
  (step (3), **supports**), and it is what lets a custom profile's sample chain
  leave the unit square — see step (3)'s supports bullet and step (5).
- **Endpoints.** The first and last control points have only one real
  neighbour. The missing neighbour is a **phantom reflection** of the real one
  through the point: for the first point `P_prev := 2·P₀ − P₁`, for the last
  `P_next := 2·P_{last} − P_{last−1}`. Auto handles at the ends are then computed
  by the same rule against the phantom.
- **Free / aligned handles** use their stored locations directly (aligned keeps
  the opposite-side handle mirrored through the point).

**(3) Presets → control points.** A preset is just a named starting
control-point set. Throughout this step, `points` is the preset's **control-point
count** and `E = points − 1` its control-segment count; the *requested sample
count* of step (4) is a different quantity and is called `n` there, never here.
The reproducible presets (a test can predict their samples):

- **Line** (the default when a custom profile is first enabled): two points,
  `(1, 0)` and `(0, 1)`, both auto. With the phantom-endpoint rule the auto
  handles fall on the line, so the evaluated segment is the straight diagonal
  chord — identical to the superellipse `r = 1` (line) case of §8.6.4. This is
  the trivially-predictable preset for a first A/B pin.
- **Supports** (a rounded quarter with flat "support loops" either side). Its
  control-point count `points` is **fixed when the preset is built**, from the
  segment count in force at that moment: `points = 5` if that count is below `4`,
  otherwise `count + 1`. It is *not* re-derived when the profile is later
  resampled at a different `segments`, so a supports profile built before a
  segment count was chosen stays at `points = 5` however many segments the
  consumer asks for. The layout, by index:
  - index `0` = `(1, 0)`, vector handles — the start corner;
  - indices `1 … points−3` = a quarter arc with **auto** handles,
    `θ_i = (i / (points−3))·(π/2)`, `x_i = 1 − ½(1 − cos θ_i)`,
    `y_i = ½ + ½ sin θ_i`;
  - index `points−2` = `(0.5, 1)`, vector handles, and index `points−1` =
    `(0, 1)`, vector handles — the end shoulder and the end corner.

  Two properties of that layout are load-bearing and easy to predict wrongly
  from the shape's name. First, **the path carries no `(1, 0.5)` control point at
  all** — the near-start "support" the name suggests is simply not there; index
  `1` is occupied by the arc's own first sample. For a large `points` that
  sample *approaches* `(1, 0.5)`, but with **auto** rather than vector handles,
  and for a small `points` it is nowhere near it. Second, the arc's last sample
  lands at `θ = π/2`, i.e. exactly `(0.5, 1)` — the same position as the
  vector-handled end shoulder. The path therefore always carries a **duplicated
  point and a zero-length control segment** between indices `points−3` and
  `points−2`.

  That zero-length segment is not an inert artefact; it is the **highest-ranked
  segment of the whole preset**, deterministically. Its arrival tangent (item 1
  of step (4)) is the zero vector, because the shoulder's vector arriving handle
  is placed one-third of the way toward a *coincident* neighbour and so sits on
  the shoulder itself. Its departure is perfectly well defined — the degeneracy is
  entirely in the arrival, because the arc point's *leaving* handle is an **auto**
  handle, not a vector one — and by the normalisation convention stated with the
  `turn` pseudocode in step (4) item 1, a segment with **exactly one** zero
  endpoint tangent scores a **fixed `π/3` = 60°, independent of geometry**. (That
  reading is specific to the *exactly one* case; a duplicated control point whose
  two facing handles are *both* vector handles has **both** tangents zero and
  scores `0°`, the opposite end of the ranking. Item 1 states both cases.) At
  `points = 5` the two segments flanking `P₁` measure `≈ 28.88°` each and the end
  shoulder `0°`, so the degenerate segment outranks every other segment of the
  preset outright. Two consequences follow, and both are observable in the
  sampled chain:
  - on the sub-budget branch (step (4) item 3) it is the **first** segment the
    top-`n` cut takes — at `segments = 1` a supports profile samples nothing but
    that zero-length segment, returning the pair `(0.5, 1) · (0.5, 1)`;
  - on the `n ≥ E` branch it is first in line for **leftover advances**, and any
    segment allotted two or more advances is evaluated at interior Bézier
    parameters. Its start handle reaches `≈ 0.39` in the direction the arc was
    travelling (step (2)'s degenerate reach), so those interior samples land
    **outside the unit square**. At `segments = 5` the even split plus the single
    leftover give it two advances and one interior sample, `(0.36474, 1.05603)`;
    at `segments = 8` the even split alone gives it two and the leftover takes it
    to three, for the interior pair `(0.33969, 1.06640)` and `(0.41985, 1.03320)`.
    This is a general property of the CUSTOM path, not a supports
    curiosity; steps (5) and §8.5.5.5(f.3) carry the consequence.

  At `points = 5` the whole control path reads
  `(1, 0) · (0.85355, 0.85355) · (0.5, 1) · (0.5, 1) · (0, 1)`. All of the above
  is pinned against the reference in `bmesh-compat-tests/tests/op_bevel.rs`
  (`bevel_custom_profile_supports_preset_sub_budget_chain_stops_short_of_the_corner`
  and
  `bevel_custom_profile_degenerate_control_segment_is_the_sharpest_of_the_preset`).
- **Steps** (a staircase, dynamic `points`, all vector handles): point `i` sits
  at `x_i = 1 − 2·⌊(i+1)/2⌋ / X`, `y_i = 2·⌊i/2⌋ / Y`, where `X = points`,
  `Y = points−2` for even `points` and `X = Y = points−1` for odd `points`.
  Because every handle is a vector handle, each segment is a straight tread or
  riser.

  **Every one of its segments scores `turn = 0` exactly, so this preset's whole
  sample chain is decided by the tie ranking** — the
  ["Equal `turn`"](#equal-turn-ranking) blockquote of step (4) item 1, not by any
  curvature. Every tread and riser is **axis-aligned**, so its chord has one
  exactly-zero component and both of the handle round-trips of that blockquote's
  rule (b) normalise to the same axis unit vector bit-for-bit — the residues that
  separate straight segments on a general net all cancel here, leaving a genuine
  total tie. The point count is chosen **when the preset is built**, as
  `points = segments + 1` from whatever segment count the widget had recorded at
  that moment; a widget that has never recorded one — a freshly reset widget, and
  the state a profile built purely to be handed to the operator is in — takes a
  fixed fallback of `points = 17`. Later changes to the segment count rebuild the
  *sample* table but not the control path, so `points = 17` (`E = 16`) is what a
  consumer ordinarily meets, at any requested `segments` whatever. With that
  `E = 16`, any `segments < 16` takes the
  sub-budget branch and samples the *last* `segments` treads and risers, and any
  larger count routes its `segments mod 16` remainder through the same order.
  This is the single most mainstream path through the tie ranking; get that rule
  wrong and this preset is wrong at essentially every segment count.
- **Cornice** and **crown** are two fixed decorative-moulding presets — a
  hand-authored table of `13` and `11` control points respectively, mixing
  vector corners with auto-smoothed curves. Their exact coordinates are literal
  design data; a test that needs them should read the constructed profile's
  control points back through the FFI rather than hard-coding a predicted chain.

**(4) Resampling to a requested length.** Given a requested sample count `n`
(the consumer's `segments`), the curve is resampled to a chain of **exactly
`n + 1` points**, by this budget-and-fill procedure. The chain runs
corner-to-corner — first control point to last — **only when `n ≥ E`**, where `E`
is the control-segment count (`E = points − 1` in step (3)'s naming); when
`n < E` the chain is a *sub-chain* whose ends are wherever the surviving segments
happen to start and finish. That branch is easy to miss and is set out in full in
item 3 below.

> **Naming, because two counts collide here.** In this step `n` is always the
> **requested sample count**, never a control-point count — step (3)'s
> control-point count is `points`, and the two are related only through
> `E = points − 1`. Read "`n < E`" as "*fewer samples were requested than the
> curve has control segments*". Because the chain holds `n + 1` samples indexed
> `0 … n`, **`n` is also the chain's last index**, and it is the only symbol this
> subsection uses for that — steps (5) and (6) say "index `n`" and mean the final
> sample. (Do not read it as §8.2.2.1.1 step 1's `N`, which is the *power-of-two*
> grid resolution — §8.6.3.1(4).4 calls that `doubled_resolution` — a different quantity
> that happens to be derived from the same `segments`.) The four numbered items below are cited from
> elsewhere in this document as **§8.6.3.1(4).1**, **(4).2**, **(4).3** and
> **(4).4**, in that order. Items 1–3 answer "given `n`, what is the chain";
> item 4 answers "which `n` is requested, and which chain does each consumer
> read" — and only item 4 mentions `doubled_resolution` or the `doubled` chain.

<ol markdown>
<li markdown="block" value="1">

**Distribute the budget across the control-point segments.** Let `E` be the
   number of segments (`points − 1`). Rank the segments by **turn magnitude**,
   defined for the segment joining `P_s` to `P_{s+1}` as the angle between two
   vectors that *both point the way the curve travels along that segment*, i.e.
   its tangent at each end taken in the start→end sense:

   - the **departure tangent at the start** — tail at `P_s`, head at the *right*
     handle of `P_s`;
   - the **arrival tangent at the end** — tail at the *left* handle of `P_{s+1}`,
     head at `P_{s+1}`. Note the head is the **control point**, not the handle:
     this vector is the one arriving *into* `P_{s+1}`, not the one leaving it
     back along its handle.

   ```rust
   let departure = right_handle(P[s]) - P[s];          // start → its right handle
   let arrival   = P[s + 1] - left_handle(P[s + 1]);   // end's left handle → end
   let turn      = angle_between(departure, arrival);  // in [0, π]; 0 = straight
   ```

   Segments are ranked **sharpest-first**, i.e. by descending `turn`, and equal
   `turn` values are broken by **descending segment index** — of two segments that
   score identically, the one *later* along the curve ranks first. The rank key is
   therefore the pair `(turn, s)` compared descending on **both** components:

   ```rust
   // The complete ranking. `turn` is compared as evaluated (see the float note
   // below); `s` is the control-segment index.
   ranked.sort_by(|a, b| b.turn.total_cmp(&a.turn).then(b.index.cmp(&a.index)));
   ```

   `total_cmp` is safe here only because `turn` is never `−0.0`: both arms of the
   measure return `2·asin(chord/2)` of a **non-negative** chord length (or `π` minus
   such a term), and `asin(+0) = +0`, so the smallest value the measure can produce is
   `+0.0`. If you route the measure through anything that can hand back a negative
   zero, use `partial_cmp` instead — `total_cmp` orders `−0.0` strictly *below* `+0.0`
   and would manufacture a strict order between two segments this subsection calls
   tied.

   That is a **total** order over the pair `(turn, index)`, so once `turn` is
   evaluated the *reconstruction above* has no ordering question left in it. Read that
   as a claim about the reconstruction this document recommends, not about the
   reference: the reference reaches the same answers by handing a comparison that is
   not an ordering to its C library's sort, and the descending-index half of the key
   comes from that library's merge — see ["Equal
   `turn`"](#equal-turn-ranking) below, which derives it and names a library on which
   it does not hold. The catch is
   that "once `turn` is evaluated" is doing real work: `turn` for a geometrically
   straight segment is a **rounding residue**, so *which* float the measure produces
   is itself part of the rule, and several equally natural spellings of the same
   arithmetic produce different residues and hence a different order. Those spellings
   are enumerated and pinned in ["Equal `turn`"](#equal-turn-ranking) below, along
   with the index tie-break that decides genuine ties; that blockquote, not this
   paragraph, is where the determinacy actually comes from. It is not a corner case,
   because a straight-heavy net can tie everywhere and one stock preset ties on every
   one of its sixteen control segments. (`turn` is the net direction change between
   the segment's two endpoint tangents — a bend magnitude, not a signed quantity; left
   and right turns of the same size rank equally.)

   > **`angle_between` is normalise-*then*-compare, and that convention decides
   > the degenerate case — which is not hypothetical.** The measure does **not**
   > evaluate `acos(dot / (|departure|·|arrival|))` on the raw inputs. It
   > **normalises each input first**, to `d̂` and `â`, and then reads the angle off
   > a *chord* between unit vectors, branching on the sign of `dot(d̂, â)`:
   >
   > ```text
   > dot(d̂, â) ≥ 0   (acute half, the boundary inclusive):
   >     turn = 2·asin(|d̂ − â| / 2)          — the difference chord
   > dot(d̂, â) < 0   (obtuse half):
   >     turn = π − 2·asin(|d̂ + â| / 2)      — the SUM chord
   > ```
   >
   > Note which input the obtuse arm negates: **exactly one**, giving the *sum*
   > chord. Negating *both* leaves `|d̂ − â|` unchanged and turns that arm into
   > `π − turn` — the clean rank inversion the sanity anchor below exists to catch,
   > this time baked into the formula rather than into the direction of `arrival`.
   > (For unit vectors at angle `θ`, `|d̂ − â| = 2 sin(θ/2)` and
   > `|d̂ + â| = 2 cos(θ/2)`; both arms then return `θ`.) A segment whose two
   > endpoint tangents point more than a right angle apart — a segment that curls
   > back on itself, which a two-sharp-corner control net produces easily — is
   > scored by the obtuse arm, and *only* by the obtuse arm, so getting it wrong
   > inverts the rank of exactly those segments and of nothing else. **No worked
   > example in this section catches that:** every net below is acute throughout,
   > and the supports conclusions survive even the `120°` misreading described
   > next, because `120 > 28.88` picks the same segment. The obtuse arm therefore
   > gets a fixture of its own, cited at the end of this blockquote.
   >
   > The **`≥ 0` on the branch condition is load-bearing, not a tie-breaking
   > detail**, because the degenerate case sits at `dot = 0` *exactly*. Normalising
   > the zero vector yields the **zero vector** — no error, no NaN, no rejection —
   > so a zero input gives `dot(d̂, â) = 0`, which takes the **acute** arm. With one
   > input zero the difference chord is the surviving unit vector's own length, `1`:
   >
   > ```text
   > turn = 2·asin(1/2) = π/3 = 60°     — a fixed constant,
   >                                      independent of the other input
   > ```
   >
   > Do not paraphrase the branch as "when the two point apart" and read that as
   > "not strictly the same way": the obtuse arm is strictly `dot < 0`. Take the
   > `dot = 0` degenerate case down the obtuse arm instead and it scores
   > `π − 60° = 120°` — which, as noted above, no worked example here would catch.
   >
   > **That `60°` is the *exactly one zero tangent* case**, and it is the one
   > step (3)'s **supports** preset always contains: the segment's arrival tangent
   > is zero (a vector arriving handle placed one-third of the way toward a
   > coincident neighbour lands on the point itself) while its departure, coming
   > off an auto handle, is not. Such a segment does **not** score `0` and it does
   > **not** score `π`; it scores exactly `60°`, which on a typical smooth net
   > *outranks the genuinely curved segments*. **Both tangents zero is a different
   > answer:** a duplicated control point carrying **vector** handles on *both*
   > facing sides makes the departure zero as well, the difference chord is
   > `|0 − 0| = 0`, and the segment scores **`0°`** — the ranking's minimum, tied
   > with every straight chord. Both configurations are reachable; do not
   > generalise the `60°` to "a zero-length control segment".
   >
   > Three readings a reader is likely to reach for get this wrong in load-bearing
   > ways, and the third is the one this blockquote's own phrasing most invites:
   >
   > - `atan2(cross, dot)` on the raw inputs returns `0` and ranks the degenerate
   >   segment as maximally straight, tying it with every straight chord;
   > - `acos(dot / (|d|·|a|))` on the raw inputs returns `NaN` and poisons the
   >   comparator;
   > - **normalise first and then `acos(dot(d̂, â))`** — the natural reading of
   >   "normalises each input first" — returns `acos(0) = 90°`. Neither `0`, nor
   >   `NaN`, nor `60°`. On the supports preset it happens to preserve every
   >   selection pinned below (`90 > 28.88`), so an implementation carrying it
   >   passes those pins and diverges only on a net with a genuine turn between
   >   `60°` and `90°`.
   >
   > **This convention is not local to the ranking.** `angle_between` is one measure
   > used operator-wide, and the same zero-input `60°` decides a branch in the profile
   > cell: §8.2.2.1's ["The other degeneracy"](08-02-02-01-profile-cell.md#zero-cell-axis) reads a **zero cell
   > axis** through `directions_near_collinear`, and it is the acute arm's `60°` — not
   > `0°`, not `NaN` — that keeps the degenerate-`mid` rescue from firing there. The
   > `atan2(cross, dot)` misreading listed above is the load-bearing one at that site
   > too, and with a worse consequence: `0°` falls *inside* the `2°` band, so the
   > rescue runs and the welded chain moves. Carry **one** `angle_between`.
   >
   > The `60°` case is on the path of a stock preset at a stock segment count, not
   > an exotic corner. Both halves of the convention, and the obtuse arm, are pinned
   > against the reference in `bmesh-compat-tests/tests/op_bevel.rs`:
   > `bevel_custom_profile_degenerate_control_segment_is_the_sharpest_of_the_preset`
   > (one zero tangent ⇒ `60°`),
   > `bevel_custom_profile_both_zero_tangents_score_zero_not_sixty_degrees_oracle`
   > (both zero ⇒ `0°`) and
   > `bevel_custom_profile_obtuse_turn_outranks_its_acute_neighbours_oracle` (a
   > `≈ 170°` segment outranks its two `≈ 85°` flanks, which the `π − turn`
   > misreading inverts).

   > **Sanity anchor — the direction of `arrival` is the whole failure mode
   > here, so check this before trusting an implementation.** A perfectly
   > straight segment (both bordering handles vector handles, or any collinear
   > arrangement) has `departure ∥ arrival` and therefore **`turn ≈ 0`**; a
   > sharper turn scores **larger**, approaching `π` for a segment that doubles
   > back on itself. If a straight chord scores `≈ π` instead of `≈ 0`, the
   > arrival vector has been taken with its head at the handle rather than at the
   > control point (`left_handle(P_{s+1}) − P_{s+1}`, the direction pointing back
   > *out of* the end point along its arriving handle). That mistake yields
   > exactly `π − turn` for every segment — a **clean rank inversion**, with no
   > numerical noise to hint at the error, that hands the leftover advances to
   > the *flattest* segments instead of the sharpest. Worked numbers below.

   Then, with straight-edge sampling **off** (bevel's case):
   - if `n ≥ E`: count the *curved* segments (a segment is curved when either
     bordering handle is not a vector handle; if none are curved, treat all as
     curved). Reserve **one** sample for each straight segment, split the
     remaining budget **evenly** among the curved segments, and hand the leftover
     remainder out **one at a time in descending `turn` order** — sharpest
     segment first. (Because `n ≥ E` and the straight segments consume one each,
     the even split always leaves each curved segment at least one sample, so
     the reservation can never starve a curved segment.)
   - if `n < E`: there is not enough budget for every segment, so the whole
     budget goes one-per-segment to the `n` segments with the largest `turn`
     — **ranked over every control segment, straight ones included**, and with
     no per-segment reservation of any kind. The curved/straight distinction
     that shapes the `n ≥ E` branch plays **no part** here: it is a plain
     top-`n` cut of the same descending-`turn` ranking. Each selected segment
     receives **exactly one** advance (so no segment on this branch is ever
     sampled at an interior Bézier parameter — see item 3), and every segment
     outside the cut receives **zero** and is skipped entirely.

     > **Restricting the cut to the curved segments is a real, silent bug.**
     > A straight segment scores `turn ≈ 0` — the ranking's floor, either exactly
     > zero or an ulp-scale residue (the ["Equal `turn`"](#equal-turn-ranking)
     > blockquote's rule (b)) — so while `n ≤ curved_count` the top-`n` cut lands
     > on curved segments anyway and the two readings agree; a straight segment can
     > only sneak into such a cut past a curved segment that is itself near-flat.
     > The moment
     > `curved_count < n < E` they
     > diverge: the reference hands the surplus advances to straight segments and
     > still produces `n` of them, whereas a curved-only cut produces only
     > `curved_count`, and the chain comes out **short** — fewer than `n + 1`
     > samples, hence a ring with the wrong vertex count. Nothing about that
     > failure is loud: the budget still "sums" to what the filtered ranking
     > offered, so a shortfall shows up only as a mesh that does not match. Rank
     > over all `E` segments.
     >
     > Worked, on a five-point net with **two straight and two curved** control
     > segments — the **mixed net**
     > `P₀(1,0) → P₁(0.80,0.05) → P₂(0.50,0.40) → P₃(0.15,0.85) → P₄(0,1)`. Its
     > handles, stated per point as `(arriving, leaving)` so the net can be rebuilt
     > exactly (there are **four** auto handles, spread over three points):
     >
     > ```text
     > P₀ (vector, vector)     P₁ (vector, auto)     P₂ (auto, auto)
     > P₃ (auto,   vector)     P₄ (vector, vector)
     > ```
     >
     > A segment is curved when *either* bordering handle is non-vector, so
     > segments `1` (`P₁→P₂`) and `2` (`P₂→P₃`) are curved and segments `0` and
     > `3` are straight chords. `E = 4`, `curved_count = 2`, and the measured
     > turns are
     >
     > ```text
     > segment    0          1         2        3
     > turn     1.7e-6°    19.04°    2.20°    0.00°     (segment 0 = 2.98e-8 rad)
     >            ↑                             ↑
     >            └─ both "straight"; the residue of the tie blockquote's
     >               rule (b) separates them strictly, and segment 0 wins
     > ```
     >
     > — note the two curved segments are **far apart** in the ranking, so
     > `n = 1` and `n = 2` are fully determinate. Sampled chains:
     >
     > ```text
     > n   reference chain                                                    length
     > 1   (0.80,0.05) (0.50,0.40)                                              2
     > 2   (0.80,0.05) (0.50,0.40) (0.15,0.85)                                  3
     > 3   (1.00,0.00) (0.80,0.05) (0.50,0.40) (0.15,0.85)                      4   ←
     > 4   (1.00,0.00) (0.80,0.05) (0.50,0.40) (0.15,0.85) (0.00,1.00)          5
     > ```
     >
     > At `n = 3` the cut has run out of curved segments and takes a **straight**
     > one, giving the required four samples. A curved-only cut would stop at the
     > two curved segments and return a three-sample chain — one short. *Which*
     > straight segment is taken is settled by the
     > ["Equal `turn`"](#equal-turn-ranking) blockquote: segments `0` and `3` are
     > both vector–vector chords, but they do **not** both score zero — segment `0`
     > carries a `2.98e-8` rad round-trip residue and segment `3` scores exactly
     > `0`, so the cut is `{0,1,2}` strictly, without the index tie-break ever being
     > reached. The alternative `{1,2,3}` (chain `(0.80,0.05) (0.50,0.40)
     > (0.15,0.85) (0.00,1.00)`) is what a `turn = 0` short-circuit produces, and it
     > **differs at both ends** — which is why this is worth a worked row rather
     > than a footnote. The pin currently asserts the length and the participation
     > of a straight segment, both of which hold under either reading:
     > `bmesh-compat-tests/tests/op_bevel.rs`
     > (`bevel_custom_profile_sub_budget_cut_reaches_into_straight_control_segments`).

   **When the ranking is observable.** The ranking only moves a sample when
   there is a remainder to place. On the `n ≥ E` branch with no straight
   segments, the even split gives every segment `⌊n/E⌋` advances and only the
   `n mod E` remainder is ranked — so a fixture whose `segments` is an exact
   multiple of `E` produces the *same* chain under the correct measure and under
   the inverted one, and pins nothing. Choose `n` with `n mod E ≠ 0` (or use the
   `n < E` branch) when pinning this rule. That blind spot is why a sign error
   here can survive a long time undetected.

   **Worked verification (reproducible).** Two four-point, all-auto control nets
   that are mirror images of each other through `y = x`, each re-ordered so it
   still runs corner-to-corner from `(1, 0)` to `(0, 1)`. Both have `E = 3`:

   [![At n = 4 the extra advance goes to P2–P3 on LATE_TURN and P0–P1 on EARLY_TURN.](../../assets/illustrations/bevel-custom-turns-light.webp)](../../assets/illustrations/bevel-custom-turns-light.webp)

   *At `n = 4` the heavy link joins the endpoints of the span that
   gets two advances. Each lighter span gets one. Before shows
   `LATE_TURN`, where span 2 wins. After shows its reflection
   `EARLY_TURN` in reverse order, where span 0 wins. Both winning
   spans turn 25.93° between their endpoint tangents. The control
   polygon bends 51.86° at P2 above and P1 below.*

   <details markdown>
   <summary>Text diagram</summary>

   ```text
   LATE_TURN    (1, 0) → (0.85, 0.10) → (0.20, 0.35) → (0, 1)
                control polyline turns 12.65° at P₁, 51.86° at P₂
   EARLY_TURN   (1, 0) → (0.35, 0.20) → (0.10, 0.85) → (0, 1)
                control polyline turns 51.86° at P₁, 12.65° at P₂
   ```

   </details>

   With step (2)'s auto handles, the measure above gives (degrees):

   ```text
                       segment 0   segment 1   segment 2   argmax
   LATE_TURN    turn      6.33       19.60       25.93        2     ← correct
   EARLY_TURN   turn     25.93       19.60        6.33        0     ← correct

   the inverted measure (π − turn), i.e. arrival taken the wrong way:
   LATE_TURN            173.67      160.40      154.07        0     ← wrong
   EARLY_TURN           154.07      160.40      173.67        2     ← wrong
   ```

   and the resulting per-segment allotments (which sum to `n`, per item 2
   below) are:

   ```text
   n = segments    LATE_TURN    EARLY_TURN   remainder placed
        3          [1, 1, 1]    [1, 1, 1]    none — ranking inert
        4          [1, 1, 2]    [2, 1, 1]    1 → the sharpest segment
        5          [1, 2, 2]    [2, 2, 1]    2 → sharpest, then next-sharpest
   ```

   The **mirror pair** is what makes this conclusive, and any implementation can
   be checked against it directly: a "lowest index wins" rule explains
   `EARLY_TURN` but not `LATE_TURN`, "highest index wins" explains `LATE_TURN`
   but not `EARLY_TURN`, and the inverted measure gets **both** backwards. These
   allotments are pinned against the reference in
   `bmesh-compat-tests/tests/op_bevel.rs`
   (`bevel_custom_profile_leftover_advance_goes_to_the_most_curved_control_segment`),
   which recovers each control segment's allotment from the reference's own
   sampled chain by counting chain steps between consecutive control points —
   the shared boundary sample of item 2 below makes that recovery exact, so the
   pin needs no knowledge of the handle rule or of the measure it is checking.

   <a id="equal-turn-ranking"></a>

   > **Equal `turn` — the tie-break, and the float subtlety that decides whether
   > two segments tie at all.** Earlier revisions of this document declared this
   > case undefined and told implementors to measure it. It is defined and stated
   > below — rule (b) *derived* from the reference's arithmetic, rule (a) derived from
   > the merge sort the reference's C library runs and measured on the nets where it
   > actually *decides* something (those nets are listed where it is stated, along with
   > the library it depends on)
   > — and the "undefined" reading was wrong in a way that matters:
   > it hid a *second* rule, and an implementation that guesses the tie-break
   > correctly but misses that second rule still diverges. The two are *logically*
   > independent — one settles which float the measure produces, the other settles
   > what to do when two of those floats are equal — so take them separately below.
   > They are not independent in practice: most nets need both, and on the worked
   > examples here they interleave within a single ranking.
   >
   > **(a) The tie-break: the later segment ranks first.** When two segments'
   > `turn` values compare equal, the one with the **larger index** — the one
   > further along the curve, toward the widget's `(0, 1)` end — receives its
   > advance first. Equivalently: rank on `(turn, index)`, descending on both.
   > Descending, not ascending: an implementation that writes the "obvious" stable
   > descending-`turn` sort gets *ascending* index among equal scorers and
   > diverges on the first tie it meets.
   >
   > **Where the property comes from: the merge sort of the reference's C library.**
   > The reference does not rank on a `(turn, index)` key. It pairs each segment's
   > score with its index, as payload the comparison never reads, and hands the array,
   > in index order, to its C library's `qsort`. The comparison it passes is not an
   > ordering. It answers "no preference" when the first score is *strictly* larger,
   > and "the first goes after the second" otherwise, for a smaller first score and
   > for an equal one. It never answers "the first goes first". A sort's contract says
   > nothing about the result under such a comparison, so the result is whatever the
   > library's algorithm makes of those answers.
   >
   > On the reference build the library is the GNU C library, and its `qsort` is the
   > merge sort [`TRIANGLE_FILL.md` §3.2](../TRIANGLE_FILL.md#32-accumulating-the-normal)
   > names. It splits the array into a left run and a right run, sorts each, and merges
   > them: at each step it takes the head of the left run when the comparison of the
   > two heads answers "no preference" or "the first goes first", and the head of the
   > right run otherwise. Under the reference's comparison the left head is therefore
   > taken only when its score is strictly larger, and the right head on a smaller or
   > an equal score. Rule (a) follows by induction over the merges. A run of one
   > segment is in `(turn, index)` descending order. Take two adjacent runs that
   > already are. The right run holds the later indices. The merge emits a larger score
   > before a smaller one, and among equal scores it emits the right run's segments
   > before the left run's, so the merged run is again in `(turn, index)` descending
   > order. So is the whole array.
   >
   > The GNU C library's releases 2.37 through 2.43 all sort this way. The merge needs
   > a temporary buffer the size of the array, and the library falls back to another
   > sort only when it cannot get one. The derivation therefore does not depend on the
   > size of the net or of the tied block.
   >
   > The reference built against that library produces rule (a) in every case measured
   > where (a) is the rule that actually *decides* — i.e. where a block survives rule
   > (b) still tied, so something has to break it. The cases, one by one rather than
   > as a range of sizes:
   >
   > ```text
   > net / preset                 E     the tie (a) breaks
   > split net, n = 3             4     segments 1 and 2 both score exactly 0
   > E = 5 net below              5     two tied pairs left by rule (b)'s residues
   > supports preset              4     its two arc segments are bit-identical
   > steps preset                16     all sixteen segments score exactly 0
   > axis-aligned staircases      8, 16, 24, 32, 40, 48, 64, 96, 128
   >                                    hand-built all-tie nets; the cut is
   >                                    *entirely* (a)'s
   > ```
   >
   > In every one of those the later index takes its advance first.
   >
   > Kept separate on purpose: the control nets worked in this subsection reproduce the
   > reference's allotments across `E = 2, 3, 4, 5` and `16`, but that is evidence for
   > the **ranking rule as a whole** — (a) and (b) together — and not for (a). On
   > several of those nets rule (b)'s residues separate every segment strictly and (a)
   > is never consulted at all: the `E = 3` all-vector net below is annotated exactly
   > that way, and on the `E = 2` net the leftover goes to segment `0`, the *earlier*
   > index, precisely because its two segments are separated rather than tied. Do not
   > read a size appearing in that sweep as a size at which (a) was exercised.
   >
   > **On a library whose sort is not that merge, the reference's own ranking
   > departs.** Apple's C library is one, measured on macOS 27.3. With the reference's
   > comparison its `qsort` returns the merge's order for every array of up to seven
   > elements: all `52 609` ways of ordering and tying the scores of one to seven
   > elements were run. At eight elements it returns a different order for every one
   > of the `545 835` ways. Above eight it differed on every input run: all-tied
   > scores at every size from 9 to 160, and 500 shuffles of distinct scores at each
   > size from 9 to 64. The reference built against it therefore follows rule (a) for
   > nets of up to seven control segments. From eight control segments its ranking is
   > another one, tied scores or not. With eight distinct scores it is never the
   > descending order, and with nine to 64 it was not in any shuffle run. The steps
   > preset shows it at a stock setting. Its sixteen tied segments leave the merge as
   > `15 14 … 1 0` and Apple's sort as `3 8 0 9 4 10 6 11 2 13 7 12 1 14 5 15`, so at
   > `segments = 1` the chain starts at `(0.75, 0.125)`, the start of segment `3`,
   > where rule (a) starts it at `(0, 0.875)`, the start of segment `15`.
   >
   > Two things follow. First, reproduce the rule **directly**, as the `(turn, index)`
   > descending-on-both key above. Do not hand the reference's comparison to your own
   > platform's sort, which need not be that merge. Second — and this
   > is the claim in §8.6.3.1(4).1 that nothing you write in your own code can pin
   > down — **the reference's ranking changes with the C library it is built
   > against.** Everything else
   > in this subsection — rule (b)'s residues, the allotment arithmetic, the chain
   > construction — is fixed by IEEE-754 given the arithmetic spelled out here, and
   > cannot drift *that* way; (a) alone can. That is not the same as saying the rest is
   > build-independent: (b)'s residues move under a compiler that contracts
   > multiply-adds (see the FMA item in (b) below), so a change of *toolchain* can
   > reach them. The difference is that every such sensitivity is one your own source
   > controls — spell the pipeline out and it is fixed — while (a)'s is not.
   > The A/B suite is the guard: the `_oracle`
   > arms cited below re-derive the reference's ranking from the reference itself on
   > every run, so a library change surfaces as a failing pin rather than as silent
   > divergence.
   >
   > **(b) A straight segment does not necessarily score exactly `0`.** This is
   > the rule the "undefined" reading concealed, and it is the one that actually
   > decides most straight-heavy nets. The measure of item 1 is evaluated in
   > **single precision**, and the two tangents it compares on a vector-handled
   > segment are *the same chord reconstructed twice by two different round-trips*:
   > writing `chord = P_{s+1} − P_s`, the departure tangent is
   > `(P_s + chord·fl(1/3)) − P_s` and the arrival tangent is
   > `P_{s+1} − (P_{s+1} − chord·fl(1/3))`, with every operation rounded to `f32` (the
   > handle placements are step (2)'s, and step (4) reads them back out of the
   > handle *positions*, never from the chord it built them from). Those two
   > round-trips need not land on the same float. When they differ, the two
   > normalised tangents differ by an ulp or two and the segment scores a **rounding
   > residue** — at the `2⁻²⁴ ≈ 5.96e-8` radian scale, though not generally an integer
   > multiple of it: the nets worked in this subsection produce `½·2⁻²⁴`, `1·2⁻²⁴`
   > (much the commonest of the five), `√2·2⁻²⁴`, `2.5·2⁻²⁴` and `3·2⁻²⁴`
   > — instead of exactly zero. The residue is not noise to be tolerated: it
   > is part of the rank key, and it *often* orders geometrically-identical straight
   > segments strictly against one another, deciding the allotment before the
   > tie-break of (a) is ever consulted. Where it does not — and it frequently does
   > not; the `E = 5` net below leaves two pairs tied and the **steps** preset ties on
   > all sixteen of its segments — (a) decides those blocks. The two rules interleave;
   > neither subsumes the other.
   >
   > **The whole float pipeline is part of the rule, not just the `1/3`.** Because the
   > answer is a cancellation residue, every spelling choice between the control points
   > and the final angle changes it. Two that a reader would not think of as choices at
   > all:
   >
   > - the endpoint tangent's length is `sqrt(dot(v, v))` evaluated in `f32`, and
   > - the unit vector is formed by taking a **single `f32` reciprocal** of that length
   >   and multiplying both components by it — `inv = 1/len; (v.x·inv, v.y·inv)` — not
   >   by dividing each component by the length.
   >
   > Both spellings are algebraically identical and numerically are not. Six
   > consequences follow, all of them divergences if ignored:
   >
   > - **Do not short-circuit a straight segment to `turn = 0`.** Reconstruct the
   >   handle positions and difference them back out, exactly as (b) describes.
   > - **Do not simplify `(P_s + chord·fl(1/3)) − P_s` to `chord·fl(1/3)`.** The
   >   algebraic simplification is exactly what cancels the residue.
   > - **Scale by the rounded constant `1/3`, do not divide by `3`.** In single
   >   precision `x · fl(1/3)` and `x / 3` differ by an ulp on some inputs, and the
   >   difference is not cosmetic: on the `E = 5` net worked below, dividing gives
   >   the residues `(5.96e-8, 5.96e-8, 1.23e-7, 1.69e-7, 2.98e-8)` and hence the
   >   ranking `[3, 2, 1, 0, 4]` — a *different* leading segment from the correct
   >   `[2, 1, 0, 4, 3]`, so the `n = 1` sub-chain lands on a different pair of
   >   control points.
   > - **Normalise by reciprocal-multiply, not by componentwise divide.** Swapping
   >   only this — every other step of (b) intact — changes the residues on every net
   >   here. The `E = 3` net's segments `1` and `2` both become `8.4294e-8` and *tie*,
   >   so its table below would have to be re-annotated; the `E = 5` net's segment `2`
   >   scores `1.07e-7` rather than `1.49e-7`; and **§(4).4's net** — the all-vector
   >   `E = 5` net `(1,0) (0.85,0.10) (0.60,0.18) (0.35,0.30) (0.12,0.60) (0,1)` of
   >   §8.6.3.1(4).4, a *different* net from the `E = 5` one worked below — re-ranks
   >   from `[3, 2, 1, 0, 4]` to `[3, 1, 2, 0, 4]`, which moves
   >   its `n = 2` sub-chain from `(0.60,0.18) · (0.35,0.30) · (0.12,0.60)` to
   >   `(0.85,0.10) · (0.35,0.30) · (0.12,0.60)`.
   > - **Do not evaluate the measure in `f64`.** Doubling the precision does **not**
   >   make the residues vanish — the same cancellation happens one scale down, at
   >   `2⁻⁵³` rather than `2⁻²⁴` — and because the two scales round differently, the
   >   residue *set* is different, and so is the order it induces once (a) resolves the
   >   blocks that set still leaves tied. On the `E = 5` net `f64` gives
   >   `(1.11e-16, 0, 0, 1.11e-16, 5.55e-17)` — note that this is not a strict ranking
   >   either: two blocks remain tied (`0`/`3` at `1.11e-16` and `1`/`2` at `0`), and
   >   (a) applied to each yields `[3, 0, 4, 2, 1]` against the correct
   >   `[2, 1, 0, 4, 3]`. On §(4).4's net, `f64` gives
   >   `(1.11e-16, 0, 3.14e-16, 0, 0)`. (The `E = 3` net happens to agree — `f64`
   >   gives `(0, 0, 1.11e-16)`, which still ranks `[2, 1, 0]`. Do not read that as
   >   reassurance: it is why an `f64` implementation can pass an `E = 3` fixture and
   >   fail on the next net.)
   > - **Do not let the compiler contract `P_s + chord·fl(1/3)` into a fused
   >   multiply-add.** It is a textbook FMA candidate, and the single rounding an FMA
   >   performs where the reference performs two is exactly the kind of difference this
   >   rule is made of. Contracted, the `E = 5` net scores
   >   `(5.96e-8, 5.96e-8, 2.46e-7, 1.69e-7, 0)` and ranks `[2, 3, 1, 0, 4]`, moving
   >   its `n = 2` sub-chain; §(4).4's net scores
   >   `(1.19e-7, 5.96e-8, 5.96e-8, 8.43e-8, 0)` and ranks `[0, 3, 2, 1, 4]`, moving
   >   even its `n = 1` sub-chain from segment `3` to segment `0`. Rust does not
   >   contract floating-point expressions by default, so a straightforward Rust
   >   implementation is safe here without doing anything; a port to a language whose
   >   compiler contracts by default is not.
   >
   > Every arithmetic step in (b) is load-bearing at this scale. The six above are the
   > ones observed to change an outcome on the nets worked here; treat the list as the
   > set of traps *found*, not as a proof that no seventh exists — the only safe
   > posture is to reproduce the pipeline step for step.
   >
   > **Worked: the `E = 3` all-vector net** `(1,0) → (0.8,0.12) → (0.35,0.4) → (0,1)`,
   > vector handles throughout — the net on which every segment "is straight" and
   > a naive reading predicts a total tie:
   >
   > ```text
   > segment         0              1              2
   > turn (rad)     0.0         8.4294e-8      1.7881e-7   ← one exact zero,
   >                            = √2·2⁻²⁴      = 3·2⁻²⁴      two residues
   > rank           3rd            2nd            1st   ← strict; (a) unused
   > ranked order    [2, 1, 0]
   > ```
   >
   > and the resulting allotments and chains, which is what an implementation can
   > check itself against directly:
   >
   > ```text
   > n   branch   allotment / selection   chain
   > 1   n < E    select {2}              (0.35,0.40) (0.00,1.00)
   > 2   n < E    select {2,1}            (0.80,0.12) (0.35,0.40) (0.00,1.00)
   > 3   n = E    [1, 1, 1]               the four control points; ranking inert
   > 4   n > E    [1, 1, 2]               … (0.35,0.40) (0.175,0.70) (0.00,1.00)
   > 5   n > E    [1, 2, 2]               … (0.575,0.26) (0.35,0.40) (0.175,0.70) …
   > 6   n > E    [2, 2, 2]               ranking inert again (n ≡ 0 mod E)
   > 7   n > E    [2, 2, 3]
   > 8   n > E    [2, 3, 3]
   > ```
   >
   > Note the shape of the evidence: `n = 3` and `n = 6` agree with *any* ranking,
   > because the remainder is empty. A fixture that only exercises exact multiples
   > of `E` pins nothing here — which is precisely how a wrong tie order survives a
   > long time (see "When the ranking is observable" above).
   >
   > **Worked: where (a) and (b) both fire.** Add two control points —
   > `(1,0) → (0.9,0.05) → (0.7,0.15) → (0.4,0.3) → (0.15,0.6) → (0,1)`, `E = 5`,
   > vector handles throughout:
   >
   > ```text
   > segment        0          1          2          3        4
   > turn (rad)  5.96e-8    5.96e-8    1.49e-7      0.0      0.0
   >             └───── tied ─────┘                 └── tied ──┘
   >                                      ↑
   >                             sharpest by residue
   > ranked order  [2, 1, 0, 4, 3]   ← 2 first on residue; then the 5.96e-8 pair
   >                                  by (a) (1 before 0); then the 0.0 pair by
   >                                  (a) (4 before 3)
   > ```
   >
   > The `n < E` sub-chains follow directly: `n = 1` selects `{2}` and gives
   > `(0.70,0.15) · (0.40,0.30)`; `n = 2` selects `{1,2}` and gives
   > `(0.90,0.05) · (0.70,0.15) · (0.40,0.30)`; `n = 4` selects `{0,1,2,4}` and
   > gives `(1.00,0.00) · (0.90,0.05) · (0.70,0.15) · (0.15,0.60) · (0.00,1.00)`
   > — with the item-3 **jump** over the unselected segment `3`. Neither the
   > all-tie reading (which would rank `[4,3,2,1,0]` and start the `n = 1` chain at
   > `(0.15,0.60)`) nor an ascending-index tie-break reproduces any of these. Pinned
   > against the reference in `bmesh-compat-tests/tests/op_bevel.rs`
   > (`bevel_custom_profile_five_control_segment_residue_ranking_oracle`, which asserts
   > all three sub-chains **and** the two `n > E` allotments the ranking decides).
   >
   > **A genuine, non-residue tie is reachable from a stock preset.** On the
   > **supports** preset at `points = 5` (step (3)) the two arc segments flanking
   > `P₁` score `28.882196°` **bit-for-bit identically** — they are the same angle
   > by construction, as step (3) explains, and the construction is symmetric
   > enough that the float evaluation agrees too: the two scores are the *same
   > `f32` bit pattern*, not two floats a residue apart, so this is the one worked
   > case in which (a) acts entirely on its own with (b) contributing nothing. Rule
   > (a) therefore decides, and it picks segment `1`: at `segments = 2` the top-2 cut
   > is `{2, 1}` (the zero-length segment's `60°` first, then the tie-break's winner)
   > and the chain is `(0.85355,0.85355) · (0.5,1) · (0.5,1)`, *not* the
   > `(1,0) · (0.5,1) · (0.5,1)` an ascending-index tie-break produces. Pinned in
   > `bmesh-compat-tests/tests/op_bevel.rs`
   > (`bevel_custom_profile_supports_preset_two_segment_cut_is_the_pure_tie_break_oracle`,
   > which asserts the chain *and* the absence of the ascending-index alternative).
   >
   > **The `n < E` branch is now fully derivable, and it is where this rule earns
   > its keep.** There the cut is a plain top-`n` over all `E` segments, and the
   > straight segments crowd the bottom of the ranking — not necessarily *all* of
   > them below *every* curved one, since a residue reaches `1.8e-7` rad on the nets
   > here and a curved segment can be flatter than that, but on any net with real
   > curvature the straight block is the tail. So as soon as `n` exceeds the
   > curved-segment count the cut falls *inside* that block — and which straight
   > segments are taken decides the sub-chain's actual positions **and both of its
   > ends** (item 3). Rules (a) and (b) settle it: order the straight block by
   > residue, then by descending index, and cut. That leaves nothing on this branch to
   > the implementor's discretion — subject only to the caveat (a) carries above, that
   > its descending-index half belongs to the C library the reference is built
   > against.
   >
   > **This is a mainstream path, not a corner.** The **steps** preset of step (3)
   > has vector handles everywhere *and* an **axis-aligned** chord on every segment
   > — one component exactly zero — so both round-trips of (b) normalise to the same
   > axis unit vector bit-for-bit and every one of its segments scores exactly `0`:
   > a genuine all-tie, decided entirely by (a). Its point count is fixed **when the
   > preset is built** (step (3)) from whatever segment count the widget had recorded
   > at that moment, as `points = segments + 1`; a widget that has never been given a
   > segment count — the state a freshly reset one is in — falls back to a fixed
   > `points = 17`, and *changing the segment count afterwards does not rebuild the
   > control path*. So `E = 16` is the ordinary case, and the segment count the
   > consumer later asks for is free to sit anywhere relative to it. At any
   > `segments < 16` the **whole** chain is the
   > top-`n` cut, which by (a) is the *last* `n` control segments, and the sampled
   > profile is the **tail** of the staircase — at `segments = 4`, the chain is
   > `(0.25,0.75) · (0.125,0.75) · (0.125,0.875) · (0,0.875) · (0,1)`, four treads
   > and risers out of sixteen, with the start corner `(1, 0)` absent. At
   > `segments ≥ 16` the even split covers every segment and only the
   > `segments mod 16` remainder is ranked — still through (a), still from the high
   > index down. An implementation with an ascending-index tie-break samples the
   > *other* end of the staircase and is visibly wrong at every ordinary segment
   > count. Pinned against the reference in
   > `bmesh-compat-tests/tests/op_bevel.rs`
   > (`bevel_custom_profile_steps_preset_all_tie_cut_is_the_tail_oracle`, which walks
   > `segments = 1 … 5` on the stock preset and then re-checks the tail rule on
   > hand-built all-tie staircases up to `E = 128`).
   >
   > **Status of the `E = 3` net's cross-backend arms.** Two arms in
   > `bmesh-compat-tests/tests/op_bevel.rs` drive the `E = 3` net above through both
   > back-ends —
   > `bevel_custom_profile_sample_chain_tie_order_matches_the_reference_three_control_segments`
   > at the sampler and `bevel_edge_custom_profile_weld_three_control_segment_net_cube_corner`
   > at the mesh. Both are **`#[ignore]`d on a measured divergence**, not passing pins:
   > the reference ranks `[2, 1, 0]` and the current `loopmesh` sampler ranks
   > `[1, 0, 2]`, so the two agree only at `segments = 3` and `6`, the counts where the
   > remainder is empty. Read them as the *record of the gap* this subsection exists to
   > close; the reference side of the rule is pinned un-ignored by the three
   > `…_oracle` arms cited above (supports, steps, and the `E = 5` net).

</li>
<li markdown="block" value="2">

**Sample each segment at even parameter.** A segment allotted `m` samples is
   evaluated at `m + 1` Bézier points at **evenly-spaced parameter**
   `t = 0, 1/m, …, 1` (a forward-difference evaluation). Consecutive segments
   **share** their boundary sample (the `t = 1` point of one equals the `t = 0`
   point of the next, both being the shared control point), so the segment
   budgets sum to `n` interior advances and the filled chain has exactly `n + 1`
   entries. When **every** segment is allotted at least one advance — which is
   exactly the `n ≥ E` branch, and only that branch — those shared boundaries
   chain all `E` segments together and the result runs from the first control
   point to the last. A segment allotted **zero** advances contributes nothing
   and is stepped over silently; item 3 is what that does to the chain.

   The spacing to state precisely: **within a segment the samples are even in
   Bézier parameter, not even in arc length.** (The curve widget *does* have an
   even-arc-length resample mode — it walks a dense internal table accumulating
   chord length and interpolates at equal arc-length stops — but that mode is
   gated on the "sample by even lengths" flag, which bevel leaves off. So the
   bevel oracle's chain is parameter-spaced, and this is what determines the
   sample positions.)

</li>
<li markdown="block" value="3">

**What the chain contains when segments are skipped (`n < E`) — there are no
   forced endpoints.** This is the branch where the chain stops being a
   corner-to-corner traversal of the curve, and the rule is *not* "sample the
   whole curve coarsely". It is worth stating mechanically, because the shape it
   produces is surprising and an implementation that "helpfully" pins the ends
   will diverge.

   Write the selected segments — the top-`n` of item 1 — in **ascending index**
   order as `s₀ < s₁ < … < s_{n−1}`. Each holds exactly one advance, so each
   contributes its own `t = 0` and `t = 1` samples, which for a single advance are
   just its two bounding control points. Those contributions are laid down
   consecutively with the *shared-boundary overlap of item 2 still applied* — the
   next segment's `t = 0` sample is written over the previous one's `t = 1`
   sample, whether or not the two segments are actually adjacent on the curve.
   The chain that falls out is therefore:

   ```text
   chain[j]  =  P[s_j]           for j = 0 … n−1
   chain[n]  =  P[s_{n−1} + 1]
   ```

   In words: **the start point of every selected segment, in curve order, then
   the end point of the last selected segment.** Three consequences:

   - **Every sample is a control point.** No interior Bézier evaluation happens
     anywhere on this branch, so the handle rule of step (2) affects the chain
     only through the ranking of item 1, never through a sampled position.
   - **Neither end is pinned.** `chain[0]` is the first control point only if
     segment `0` was selected; `chain[n]` is the last control point only if
     segment `E−1` was selected. Otherwise the chain simply begins and ends
     partway along the curve. Do **not** overwrite `chain[0]` / `chain[n]` with
     the outer control points — that is a divergence, and the sole cheap way to
     get this branch wrong.
   - **A skipped run becomes a jump, not a shortcut through it.** When the
     selected set is non-contiguous the chain steps straight from `P[s_j]` to
     `P[s_{j+1}]`, and the control points strictly between them never appear.

   [![Selected spans P0–P1 and P3–P4 yield the two chords P0–P3 and P3–P4.](../../assets/illustrations/bevel-custom-jump-light.webp)](../../assets/illustrations/bevel-custom-jump-light.webp)

   *Before shows the split net’s control polygon in widget coordinates.
   The heavy links join the endpoints of the two selected curved spans,
   0 and 3. The thin links mark the skipped spans, 1 and 2.
   After shows the sampled chain at `n = 2`. P3 overwrites P1 in slot 1.
   Neither skipped span writes P2.*

   <details markdown>
   <summary>Text diagram</summary>

   ```text
   E = 4, n = 2, selected = {0, 3}   (segments 1 and 2 outranked)
   selected spans drawn ──solid──, skipped spans drawn ┄┄dashed┄┄

       P0 ──seg0── P1 ┄┄seg1┄┄ P2 ┄┄seg2┄┄ P3 ──seg3── P4    control net
       ▲                                   ▲           ▲
       │                                   │           │
    chain[0]                            chain[1]    chain[2]
     = P[s₀]                             = P[s₁]    = P[s₁+1]
       └───────────── one jump ────────────┘
             P1 and P2 never appear — for different reasons:
               P1 : seg0 WAS selected and P1 is its t = 1 sample, but seg3's
                    t = 0 sample lands on the same chain slot and overwrites it
               P2 : never written at all — seg2 was not selected
   ```

   </details>

   The two vanished control points vanish for **different reasons**, and
   conflating them is how the rule gets mis-stated:

   - `P2` sits at the far end of an *unselected* segment. Nothing ever writes it.
   - `P1` is the `t = 1` sample of segment `0`, which **was** selected — segment
     `0` genuinely contributes it. It disappears because item 2's shared-boundary
     overlap makes the *next* contribution, segment `3`'s `t = 0` sample `P3`,
     land on the same chain slot and overwrite it. Adjacency on the curve is not
     consulted; the overlap is applied unconditionally.

   So a selected segment does **not** guarantee that both of its endpoints appear
   in the chain — only its start point does (and the last selected segment's end
   point, which nothing follows to overwrite).

   A control net that produces exactly this — the **split net**: `(1, 0) →
   (0.90, 0.40) → (0.60, 0.55) → (0.10, 0.60) → (0, 1)`, with vector handles
   everywhere except `P₁`'s arriving handle and `P₃`'s leaving handle. That makes
   the two *outer* segments the curved ones (`turn ≈ 24.70°` and `≈ 35.13°`) and
   the two middle segments straight (`turn = 0`), so the top-2 cut takes `{0, 3}`
   with no tie at the cut. The reference chains, confirming both the jump and the
   count:

   ```text
   n   selected     chain                                                 length
   1   {3}          (0.10,0.60) (0.00,1.00)                                 2
   2   {0,3}        (1.00,0.00) (0.10,0.60) (0.00,1.00)     ← the jump      3
   3   {0,2,3}      (1.00,0.00) (0.60,0.55) (0.10,0.60) (0.00,1.00)         4
   4   {0,1,2,3}    (1.00,0.00) (0.90,0.40) (0.60,0.55)                     5
                    (0.10,0.60) (0.00,1.00)          ← n = E: corner-to-corner
   ```

   The `n = 3` row is the one that exercises the tie-break: segments `1` and `2`
   are both vector–vector chords and here they score **exactly `0` both** — the
   round-trip residue of the ["Equal `turn`"](#equal-turn-ranking) blockquote's
   rule (b) vanishes on this net — so rule (a) decides and the *later* segment `2`
   is taken. `P₂` reappears in the chain and `P₁` does not, which is the opposite
   of what an ascending-index tie-break gives. Pinned against the reference in
   `bmesh-compat-tests/tests/op_bevel.rs`
   (`bevel_custom_profile_sub_budget_jump_vertex_cube_corner_split_net`). Note the
   split of that arm: `n = 1, 2, 4` are compared **cross-backend**, while the `n = 3`
   row — the tie-decided one — is asserted on the **reference side only**, because the
   current `loopmesh` sampler selects `{0,1,3}` there. Same gap as the `E = 3` net's
   two `#[ignore]`d arms; see the ["Equal `turn`"](#equal-turn-ranking) blockquote's
   closing status note. (The `n = 1, 2, 4` rows of the table above are additionally
   pinned reference-side, chain-only, in
   `bevel_custom_profile_sub_budget_skipped_segments_become_a_jump`.)

   **Worked verification (reproducible).** The same two mirror-image all-auto
   nets as item 1 (`E = 3`; turn order `0 < 1 < 2` for `LATE_TURN`, `2 < 1 < 0`
   for `EARLY_TURN`), now driven below their control-segment count. The reference
   chains are:

   ```text
   n   selected   LATE_TURN chain
   1   {2}        (0.20,0.35) (0.00,1.00)
   2   {1,2}      (0.85,0.10) (0.20,0.35) (0.00,1.00)
   3   {0,1,2}    (1.00,0.00) (0.85,0.10) (0.20,0.35) (0.00,1.00)   n = E: corner-to-corner

   n   selected   EARLY_TURN chain
   1   {0}        (1.00,0.00) (0.35,0.20)
   2   {0,1}      (1.00,0.00) (0.35,0.20) (0.10,0.85)
   3   {0,1,2}    (1.00,0.00) (0.35,0.20) (0.10,0.85) (0.00,1.00)   n = E: corner-to-corner
   ```

   The pair is again what makes this conclusive, and it separates the two halves
   of the endpoint question cleanly: `LATE_TURN` at `n = 2` starts at `(0.85,
   0.10)` — the widget corner `(1, 0)` is **absent**, so the start is not pinned;
   `EARLY_TURN` at `n = 2` ends at `(0.10, 0.85)` — the widget corner `(0, 1)` is
   **absent**, so the end is not pinned either. Both are pinned against the
   reference in `bmesh-compat-tests/tests/op_bevel.rs`
   (`bevel_custom_profile_sub_budget_chain_has_no_forced_endpoints`).

   **This branch is reachable from a stock preset, not only from hand-built
   nets.** The **supports** preset of step (3), built before a segment count is
   chosen, has `points = 5` control points and therefore `E = 4`; ask it for
   `segments = 3` and, since `3 < E = 4`, the sub-budget branch fires. Its four
   turns are, in full (step (3) derives them):

   ```text
   segment    0         1         2                     3
              P0→P1     P1→P2     P2→P3 (zero-length)   P3→P4
   turn       28.88°    28.88°    60.00°                0°
                └── tied ──┘        ↑                   ↑
                                    │                   └─ the only straight
                                    │                      (vector–vector) segment
                                    └─ degenerate: its arrival tangent is the
                                       zero vector and its departure tangent is
                                       not ⇒ a fixed 60° (item 1). Had *both*
                                       been zero — a duplicated point with vector
                                       handles on both facing sides — it would
                                       score 0°, not 60°.
   ```

   Three consequences of that ranking, all three determinate, but reached by
   different routes — the first two need no tie-break at all, the third is decided
   entirely by one:

   - **The `n = 3` cut is tie-free at its boundary.** The end shoulder is the
     preset's only straight segment and is *uniquely* the lowest-ranked, so the
     top-3 cut is `{0, 1, 2}` however the three above it are ordered among
     themselves. The chain is

     ```text
     (1.00,0.00) (0.85355,0.85355) (0.50000,1.00000) (0.50000,1.00000)
     ```

     — four samples, starting at the widget corner `(1, 0)` but **ending at
     `(0.5, 1)`**, with the widget corner `(0, 1)` absent, and with the last two
     samples coincident because the preset's path duplicates that point. An
     implementation that pins `chain[n]` to the last control point writes
     `(0, 1)` there and diverges on a stock preset at a stock segment count.
     Pinned in `bmesh-compat-tests/tests/op_bevel.rs`
     (`bevel_custom_profile_supports_preset_sub_budget_chain_stops_short_of_the_corner`).
   - **`n = 1` is also tie-free, and it is the sharper pin.** The zero-length
     segment scores `60°` — strictly above everything else — so the top-1 cut is
     `{2}` and the entire chain is the coincident pair
     `(0.50000,1.00000) (0.50000,1.00000)`. A profile whose degenerate segment
     were scored `0` instead (the `atan2` reading warned against in item 1) would
     take segment `0` and return `(1.00000,0.00000) (0.85355,0.85355)` — a
     completely different chain, at the cheapest possible segment count. Pinned
     as `bevel_custom_profile_degenerate_control_segment_is_the_sharpest_of_the_preset`.
   - **`n = 2` is the tie-break's cleanest worked case.** The two segments
     flanking `P₁` (segments `0` and `1`; `P₀ = (1, 0)` is the start corner, not
     an arc sample — the arc's `θ = 0` point `(1, 0.5)` is the one step (3) shows
     is absent) score **equally, exactly**: `P₁`'s auto tangent is the bisector of
     the two unit chord directions meeting at `P₁`, and `P₂`'s auto tangent
     collapses onto the incoming unit chord direction (its other neighbour is the
     zero-length segment, step (2)), so each of the two spans exactly *half* the
     control polyline's turn at `P₁`. They are the same angle by construction, not
     by coincidence — and, unlike the straight-chord case of the
     ["Equal `turn`"](#equal-turn-ranking) blockquote's rule (b), the construction
     is symmetric enough that the single-precision evaluation agrees too: both
     score `28.882196°` bit-for-bit — the *same* `f32` bit pattern, verified by
     re-deriving the two scores through the whole handle-placement and
     normalisation pipeline rule (b) pins, not merely two values that print the
     same. So this is a **genuine** tie, decided by rule
     (a): the *later* segment `1` wins, the top-2 cut is `{2, 1}` (the `60°`
     zero-length segment, then segment `1`), and the chain is

     ```text
     (0.85355,0.85355) (0.50000,1.00000) (0.50000,1.00000)
     ```

     An ascending-index tie-break would take segment `0` and start the chain at
     the widget corner `(1, 0)` instead — a different first sample on a stock
     preset at a stock segment count. Pinned against the reference as
     `bevel_custom_profile_supports_preset_two_segment_cut_is_the_pure_tie_break_oracle`,
     which asserts the chain above and the *absence* of the ascending-index
     alternative. (Earlier revisions of this document declared
     this case undefined on the strength of a *naive* replay of the measure whose
     rounding differed from the reference's; rule (b)'s arithmetic notes are what
     that replay was missing.)

   **Where the unpinned ends are and are not visible.** Step (6)'s ring fill
   overrides chain index `0` and index `n` with the sector's two boundvert
   positions, so a chain whose ends are not the outer control points still
   produces a ring anchored at the right two corners; the *interior* samples
   `chain[1 … n−1]` are the ones that reach geometry. The unpinned `chain[0]`
   does, however, feed the custom `fullness` law **F1** (§8.5.5.5(f.3)), whose
   sum runs over `i = 0 … n−1` — so F1's remark that index `0` is the cell corner
   `(0, 1)` holds on the `n ≥ E` branch only. On the `n < E` branch F1 reads
   whatever control point `s₀` starts at, and a chain that has been "corrected"
   to pin its ends will therefore land a different `fullness` even though its ring
   looks right. That is the mechanism by which this defect leaks out of the branch
   it lives in.

</li>
<li markdown="block" value="4">

**The two chains, and which consumer reads which — the schedule at arbitrary
   `segments`.** Items 1–3 answer "given a requested `n`, what is the chain". This
   item answers the question a caller actually faces: **which `n` gets requested,
   how many times, and which of the resulting chains does each downstream consumer
   read.** Getting items 1–3 exactly right and this item wrong reproduces the
   sample table perfectly and still emits a different cap; it is the single largest
   remaining trap in the custom path.

   Bevel runs items 1–3 at **two** counts — twice in general, once when the two
   counts happen to coincide — and keeps both results for the whole operation:

   ```text
   target              = chain at n = segments             segments + 1 samples
   doubled             = chain at n = doubled_resolution   doubled_resolution + 1
   doubled_resolution  = max( smallest power of two ≥ segments , 4 )   // segments ≥ 2
   ```

   `doubled_resolution` **is** §8.2.2.1.1 step 1's source resolution `N` — that
   formula already carries the floor of `4`, so do not apply the floor a second time.
   It is this document's one name for the quantity; the two chains it indexes are
   `target` and `doubled` throughout. Tabulated, so there is no arithmetic to get
   wrong (the `segments = 1` column reads `—` rather than the formula's `4` because
   no chain is built at that count at all — second boundary reading below):

   ```text
   segments                1      2      3    [4]      5      6      7    [8]   9-15   [16]  17-31   [32]
   doubled_resolution      —      4      4    [4]      8      8      8    [8]     16   [16]     32   [32]
                           ↑                  ───                         ───          ────          ────
                           │                   └── bracketed, and ONLY the bracketed columns:
                           │                       at an exact power of two ≥ 4 the two chains
                           │                       are one table and every rule below collapses
                           │                       to "read target". The un-bracketed ranges
                           │                       9-15 and 17-31 do NOT collapse — they carry
                           │                       two different chains, exactly like 5, 6, 7.
                           └── no table at all
   ```

   So `doubled_resolution == segments` **exactly when `segments` is a power of two
   *and* at least `4`**: `{4, 8, 16, 32, …}`, and at no other count. Two boundary
   readings to get right, because both are easy to assume away:

   - **`segments = 2` is *not* exempt.** The floor of `4` makes
     `doubled_resolution = 4`, so a two-segment custom bevel carries two genuinely
     different chains and every rule below is live. (This is the same floor that
     forces the general fill's "always doubles once" round, §8.5.5.5(d).) It is
     also the *only* count at which the stride rule's branch changes an answer —
     see the branch-order paragraph below.
   - **`segments = 1` has no chain at all.** The ring is the bare `start`–`end`
     chord and no table is built; `doubled_resolution` is meaningless there.

   When the two counts coincide, everything below collapses to "read `target`", and
   an implementation that only ever tested `segments ∈ {4, 8}` will have observed
   exactly that collapse and nothing else.

   > **The stride rule — every read at a resolution other than `segments` is an
   > index stride of `doubled`, never a fresh evaluation of the curve at that
   > resolution.** The [V-ADJ] fill reaches `segments` through a cascade of
   > resolutions `2 → 4 → 8 → … → doubled_resolution` (§8.5.5.5(c)) and asks the
   > profile for "the chain at resolution `m`" at each stop; so does the coarse
   > control net, which is a read at `m = 2` (attribution table below). The answer
   > is **not** items 1–3 re-run with `n = m`:
   >
   > ```text
   > chain_at(m)[k]  =  target[k]                                when m == segments
   > chain_at(m)[k]  =  doubled[k · (doubled_resolution / m)]     otherwise
   > ```
   >
   > Every `m` the operator asks for is a power of two `≤ doubled_resolution`, so
   > `doubled_resolution / m` is an integer and the stride is exact — no
   > interpolation happens here.
   >
   > **The branch order is load-bearing, and `segments = 2` is the only count at
   > which it is observable — on this item's custom table.** (On the analytic
   > superellipse it is never observable at all; §8.2.2.1.1 step 1's blockquote
   > states why.) The `m == segments` arm wins. At
   > `segments ∈ {4, 8, 16, …}` that priority is *vacuous* — the two chains are one
   > table there (bracketed columns above), so both arms return the same points and
   > the ordering cannot be tested. The one count where the two arms **denote
   > different points** is `segments = 2`: the coarse control net is read at
   > `m = 2`, so at `segments = 2` that read takes the first arm and returns
   > `target[1]`, while the second arm would return
   > `doubled[doubled_resolution / 2]`. An implementation that hard-codes the second
   > arm is therefore wrong on **every** two-segment custom bevel and right
   > everywhere else — which is exactly the shape of defect that survives a test
   > suite built on `segments ∈ {4, 8}`. Worked and oracle-pinned below.

   **Why this is survivable on four analytic exponents and fatal everywhere else,
   custom curves included.** The tempting simplification — "even-chord spacing is
   refinement-consistent, so for a superellipse striding and re-evaluating agree
   and §8.5.5.5(c) can be read either way" — is **true at exactly four
   exponents and false at every other one**. Even-chord spacing is
   refinement-consistent (every other sample of the `2m`-chain **is** the
   `m`-chain) only for the **line**, the **circle**, the **square** and the
   **square-in** exponents; §8.5.5.5(c)'s
   [refinement-consistency table](08-05-05-00-general-grid.md#refinement-consistent-exponents) is the
   derivation and states
   why each of the four coincides. On a genuinely curved `r` — anything not
   snapped to those four by §8.6.2's `#exponent-snap` — equal chords at `2m` do
   **not** pair up into equal chords at `m`, so the analytic path carries the same
   two-different-chains hazard this section describes for custom curves, and
   §8.5.5.5(c)'s wording must be read as the **stride**, never as a fresh
   resample. What is special about the custom resample of items 1–3 is only that
   it is refinement-*in*consistent at **every** control net, with a much larger
   error: item 1's budget is an integer partition over control
   segments recomputed from scratch for each `n`, so halving `n` can move samples
   onto entirely different control segments. Worked, on the four-point all-auto
   **LATE_TURN** net of item 1 (`E = 3`), at `segments = 8`
   (`doubled_resolution = 8`), where the cascade's middle round asks for `m = 4`:

   [![Samples 2 and 3 lie farther right and lower on the strided LATE_TURN chain. Samples 0, 1 and 4 coincide.](../../assets/illustrations/bevel-custom-stride-light.webp)](../../assets/illustrations/bevel-custom-stride-light.webp)

   *The numbers give the output index `k`. Before shows the chain
   the round reads at `m = 4`. A stride of 2 selects entries 0, 2,
   4, 6 and 8 from `doubled`. After shows a fresh evaluation at `n = 4`
   for comparison. The larger dots mark `k = 2`. Entry 4 of `doubled` gives
   `x = 0.39732`, about 0.197 widget units to the right of the
   fresh sample at `x = 0.20000`.*

   <details markdown>
   <summary>Text diagram</summary>

   ```text
   doubled, strided by doubled_resolution / m = 2  (what the round reads):
      (1,0)  (0.85,0.10)  (0.39732,0.22463)  (0.08497,0.54838)  (0,1)
   the chain the same curve returns when asked for n = 4 directly:
      (1,0)  (0.85,0.10)  (0.20000,0.35000)  (0.06134,0.65262)  (0,1)
                          ↑ 0.197 apart in widget x — not a rounding difference
   ```

   </details>

   Both rows are read back from the reference in
   `bmesh-compat-tests/tests/op_bevel.rs`
   (`bevel_custom_profile_doubled_chain_stride_is_not_a_fresh_resample_oracle`).

   **Per-consumer attribution.** Every custom-chain reader in the operator, and the
   chain it reads. The rows marked **[V-ADJ]** are readers *inside the [V-ADJ]
   round-over fill*, which is where the cascade, the chord read-back and the custom
   `fullness` all live — §8.2.2.1.1's own **Scope** blockquote is what confines them
   there. **Row 6** is where every other fill lands, and it is not a footnote. Read
   the whole table before implementing any one row:

   | consumer | chain it reads |
   |---|---|
   | **[V-ADJ]** the coarse control net's one interior rim sample per sector — §8.5.5.5(a)'s "raw coarse mids", the input to the centre stencil. This is a read at `m = 2` | `chain_at(2)[1]` under the stride rule above, i.e. **`target[1]` when `segments == 2`** (the `m == segments` arm) and **`doubled[doubled_resolution / 2]` at every `segments ≥ 3`**. A **branch**, not a coincidence: at `segments == 2` the two expressions denote *different* points |
   | **[V-ADJ]** the working rim of each doubling round at resolution `m` (§8.5.5.5(c)) | the stride rule above: `doubled[k·(doubled_resolution/m)]`, or `target[k]` on the doubling round where `m == segments`, **if there is one** — for `segments ∈ {3, 5, 6, 7, 9, …}` every doubling round is a power of two `≠ segments`, so no round takes that arm (the read at `m == segments` in those cases is row 4's, in the final down-resample) |
   | **[V-ADJ]** the **emitted** rim of a cap (§8.2.2.1.1) | the chord-fraction read-back taken at `target`'s own chord fractions — off the `doubled` source polyline whenever the **previous** sector's source table does not saturate (`j*_rim = 0`; see the scope note below the pseudocode, and [`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate)), and off an interior row of the relaxed net when it does. It *reduces to* `target` in two further cases — see the bullets below the pseudocode |
   | **[V-ADJ]** the target chord fractions that read-back uses (§8.2.2.1.1 step 2) | `target`, mapped and projected into 3-D |
   | **[V-ADJ]** the custom fullness law **F1** (§8.5.5.5(f.3)), which places the coarse centre | `target`, indices `0 … segments − 1` |
   | the ring of **any non-[V-ADJ]** sector: the §8.3.0.2 poly-filled terminal, the §8.3.0.3 two-sector weld, the §8.3 cutoff fill, the §7.6 single-segment strip, the §8.2.2.1 terminal far-end cross-section | `target[k]`, **raw**, at every `segments`. No cascade, no source polyline, no read-back, no stride — §8.2.2.1.1's **Scope** blockquote puts these chains out of the resample's scope. `doubled` may still be *materialised* (it is built per profile whenever `doubled_resolution != segments`, fill-kind-blind), but nothing in these fills ever reads it |
   | a **miter** arc-start / patch-start sector's cross-section (§8.9) | **neither** — see the miter carve-out below |

   > **Row 6 is a real divergence surface, not a formality.** A reader who treats
   > this item as *the* authoritative schedule and applies the read-back everywhere
   > will diverge on a valence-≥4 poly-filled terminal at every non-power-of-two
   > `segments`, and on a two-sector weld likewise — with the [V-ADJ] cap right next
   > to it in the same mesh coming out correct. The two-sided pin is
   > `bevel_custom_profile_non_adjacency_sector_emits_the_raw_target_chain_oracle`:
   > two curves that share a `target` chain but differ in `doubled` produce a
   > **byte-identical** terminal mesh, and a **different** [V-ADJ] cap rim.

   > **Miter carve-out — a custom profile does not reach the miter sectors, by
   > design.** When a custom profile is active *and* either miter mode is anything
   > other than sharp, the operator builds a **second, non-custom** spacing pair
   > (the analytic superellipse at `segments` and at `doubled_resolution`, from the
   > `profile`
   > scalar) and hands it to every boundvert tagged as an arc start or a patch
   > start. Those sectors therefore carry the **superellipse** cross-section even
   > under `profile_type = CUSTOM`, and the handedness bit of step (6) is not even
   > computed for them (they are the A.6 override). This is reference behaviour, not
   > an omission: do not "fix" it by threading the curve into the miter chain.
   >
   > **Read "from the `profile` scalar" literally — the miter chain is *not*
   > slider-independent.** The second spacing pair is the analytic superellipse at
   > the exponent §8.6.2 derives from the `profile` slider, so moving that slider
   > moves a mitered sector's chain even under `profile_type = CUSTOM`, exactly as
   > it does under `SUPERELLIPSE` (§8.9.5's
   > [exponent-scope blockquote](08-09-05-00-miter-profile.md#arc-exponent-scope)). What the miter ignores is the
   > **curve**, not the scalar. This axis is currently **unobservable through the A/B
   > harness**: the custom-profile oracle entry point pins the slider at the default
   > `0.5`, so every CUSTOM miter it can produce is the circle. An implementation
   > that hard-codes the circle for CUSTOM miters will therefore pass every test
   > that exists today and still be wrong.

   **What the emitted rim actually is, at arbitrary `segments`.** Combining the
   above with §8.2.2.1.1, the rim of a custom sector **whose cap is the [V-ADJ]
   round-over fill** (row 3 of the table; a non-[V-ADJ] sector is row 6 and emits
   `target[k]` raw) is:

   ```rust
   // Both polylines live in 3-D: the chain mapped through the cell (§8.6.3.1(5),
   // §8.2.2.1's cell_to_3d) and projected, with index 0 and index n replaced by the
   // sector's two boundverts (step (6)). Chord lengths are 3-D lengths — a widget-frame
   // computation only agrees when the cell map happens to be a similarity.
   let source = project(map_into_cell(doubled));   // doubled_resolution + 1 pts
   let want   = project(map_into_cell(target));    //  segments + 1 points
   let f = normalised_cumulative_chord_length(&want);    // fractions, f[0]=0, f[n]=1
   let g = normalised_cumulative_chord_length(&source);
   for k in 1..segments {
       // ONLY VALID WHEN j*_rim == 0 — see the scope note directly below.
       rim[k] = point_at_chord_fraction(&source, &g, f[k]);   // linear within one span
   }
   ```

   > **Scope: this 1-D form is the `j*_rim = 0` specialisation, and the `j` axis is
   > missing from it.** The loop above is §8.2.2.1.1 step 3 written out for the
   > custom case, and it inherits step 3's scope exactly — see
   > [`#step3-is-a-specialisation`](08-02-02-01-profile-cell.md#step3-is-a-specialisation). The rim is really the
   > `j = 0` row of §8.5.5.5(d)'s [two-axis read](08-05-05-05d-non-power-of-two.md#two-axis-kernel), whose ring
   > position `j*_rim = N − locate(1, g_{i−1})` is a property of the **previous**
   > sector's tables. The loop is correct whenever that comes out zero, which is every
   > well-conditioned sector and therefore every custom-profile fixture in the suite —
   > and wrong on the first `⌊segments/2⌋` samples of any sector whose predecessor's
   > source table saturates ([`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate)). Read it as an
   > expansion of *what the `k` axis does*, not as a licence to compute the rim from
   > one sector's own pair of chains. In particular the scheduling consequence carries
   > over unchanged: the rim cannot be finalised before the cap's source net and both
   > flanking sectors' tables exist.

   **The read-back is the rim, at every `segments ≥ 2`.** Implement it
   unconditionally *on the `k` axis*: what varies is only whether it happens to
   *reduce to* the identity — and what makes the whole rim reduce to this 1-D loop is
   a **third**, independent condition that is not an identity case at all. All three:

   - **Whenever `doubled_resolution == segments`** — `segments ∈ {4, 8, 16, …}` —
     because then `source == want`, every `f[k]` lands on its own vertex of the
     source polyline, and the read-back is the identity **as a map**.
   - **Whenever every `target` sample already sits at its own chord fraction along
     `doubled`**, whatever `segments` is. That is not exotic: it is *every*
     all-vector-handle net on the `n ≥ E` branch, because all such samples lie on
     the straight control polyline and chord length along a straight run is
     additive. See the blockquote below — this is precisely why the earlier
     custom-profile pins reported nothing.
   - **Whenever the previous sector's source table does not saturate**
     (`g^{(i−1)}_{N−1} < 1`, so `j*_rim = 0`). Unlike the two above, this is not a
     case in which the loop is an identity — it is the case in which the loop is the
     **right rule at all**. It holds on every well-conditioned ring, so it is easy to
     mistake for a theorem; it is not one.

   The first case is why §8.2.2.1.1 step 1 is allowed to short-circuit to step 4
   when its `N == segments`: skipping an identity is an optimisation, not a rule.
   Nothing else licenses skipping the read-back. And note the consequence for
   testing: a rim that *equals* `target` tells you nothing about whether the
   implementation ran the read-back at all; only a rim that *differs* does. The next
   bullet is where it differs, and by how much:

   - **At `segments ∉ {4, 8, 16, …}`, on a net that is not covered by the second
     case above, the emitted rim is *not* `target`.** It is
     `target` reparameterised onto the chords of a finer polyline. The offset is
     small but far above the isomorphism quantum (§8.5.5.7). Measured on the
     **LATE_TURN** net (all-auto, `E = 3`) at `offset = 0.25`, in widget
     coordinates, with the world offset being the widget displacement scaled by
     `offset` and the canonical position quantum being `1e-5`:

     ```text
     segments  k   target sample         emitted rim sample     world     quanta
        2      1   (0.20000, 0.35000)    (0.19932, 0.35144)     4.0e-4      40
        3      1   (0.85000, 0.10000)    (0.84940, 0.10024)     1.6e-4      16
        3      2   (0.20000, 0.35000)    (0.19868, 0.35284)     7.8e-4      78
        5      2   (0.50403, 0.19734)    (0.50288, 0.20120)     1.0e-3     101
        5      3   (0.20000, 0.35000)    (0.20008, 0.34996)     2.2e-5       2
        5      4   (0.06134, 0.65262)    (0.06624, 0.65180)     1.2e-3     124
     ```

     Read the `segments = 5, k = 3` row as a warning, not as a reassurance: **the
     resample does not move every sample by a comparable amount.** That sample
     happens to sit almost exactly at its own chord fraction on the doubled polyline
     and moves 2 quanta, while its two neighbours move 101 and 124. A tolerance
     calibrated on one index is therefore not transferable to another, and a
     regression check that samples only the middle of the rim can miss the rule
     entirely.

     The **split net** of item 3 at `segments = 2` is the loudest case available,
     and it is loud for a structural reason rather than a numeric one: its `target`
     is an `n < E` sub-chain that *jumps* two control points which `doubled`
     traverses, so the two chord-fraction distributions disagree grossly rather than
     subtly. Its single interior sample moves from `(0.10000, 0.60000)` to
     `(0.14628, 0.59536)` — `4.65e-2` as a widget-frame 2-D distance (`4.63e-2` if
     the widest single component is taken instead, which is the measure the pins
     assert), `1.2e-2` world, ≈1163 quanta.

     All of the above is pinned in `bmesh-compat-tests/tests/op_bevel.rs`
     (`bevel_custom_profile_cap_rim_resamples_the_doubled_chain_oracle`, with the
     power-of-two contrast
     `bevel_custom_profile_cap_rim_is_the_raw_chain_at_power_of_two_segments_oracle`).

   > **Why every prior custom-profile pin missed all of this.** The read-back is the
   > identity on a **piecewise-linear** chain whose `target` samples are also
   > vertices of `doubled` *at the same arc position* — which is exactly what an
   > all-vector-handle net on the `n ≥ E` branch produces, because all of its
   > samples lie on the control polyline and chord length along a straight run is
   > additive. The LINE preset, the `(1,0) → (0.5,0.25) → (0,1)` polyline and every
   > all-vector fixture therefore emit the raw chain at *every* `segments`, and
   > report nothing. Two ways out of that blind spot, both used by the pins above:
   > a net with **auto** handles (so `doubled` bulges off `target`'s chords), or a
   > `n < E` **sub-chain** whose jump (item 3) makes even an all-vector `target`
   > carry different chord fractions than the full control polyline `doubled`
   > traces.

   > **The cap is not a function of `target` alone — do not cache it as if it
   > were.** Two curves can produce the *same* `segments`-count chain and different
   > caps, and two curves can produce *different* `segments = 2` chains and the same
   > cap. Both are pinned against the reference, and together they fence the
   > attribution table above from either side:
   >
   > - Take the six control points
   >   `(1,0) (0.85,0.10) (0.60,0.18) (0.35,0.30) (0.12,0.60) (0,1)` (`E = 5`) with
   >   **all-vector** handles, and again with **all-auto** handles. (This is the net
   >   §8.6.3.1(4).1's list of arithmetic-spelling traps calls "§(4).4's net"; it is
   >   not the `E = 5` net worked in that subsection, which has different control
   >   points.) At
   >   `segments = 5 = E` every segment gets exactly one advance, so both `target`
   >   chains are the six control points — pointwise identical, handles irrelevant.
   >   Their `doubled` chains (`doubled_resolution = 8`) differ, and so do the emitted rims and
   >   the caps: the all-vector rim is the raw chain exactly (a piecewise-linear
   >   chain resamples to itself), while the all-auto rim is up to `1.2e-3` (widget)
   >   off the same raw chain.
   >
   >   **The all-vector arm's cap *interior* runs through the tie ranking — derive
   >   it, don't assume it.** That net's `doubled` request is `n = 8` against
   >   `E = 5`, so the even split gives one advance per control segment and a
   >   **3-advance remainder** goes out in descending `turn` order. Its five
   >   segments are all vector–vector chords, so the ranking is decided entirely by
   >   the ["Equal `turn`"](#equal-turn-ranking) blockquote: the round-trip residues
   >   are `(5.96e-8, 5.96e-8, 5.96e-8, 8.43e-8, 0)` rad, which ranks
   >   `[3, 2, 1, 0, 4]` — segment `3` on its larger residue, then the three-way
   >   `5.96e-8` block by descending index, then the exact zero last. The remainder
   >   therefore goes to segments `3`, `2` and `1`, the allotment is
   >   `[1, 2, 2, 2, 1]`, and the `doubled` chain is the six control points plus the
   >   midpoints of segments `1`, `2` and `3`:
   >   `(1,0) (0.85,0.10) (0.725,0.14) (0.60,0.18) (0.475,0.24) (0.35,0.30)
   >   (0.235,0.45) (0.12,0.60) (0,1)`. The conclusion above does not depend on
   >   that — the emitted rim is the read-back's identity on any all-vector net
   >   whatever partition is chosen (second reduction case above), and the pin
   >   asserts only that the two caps *differ* — but the interior is derivable, and
   >   a reader who wants to predict it now can.
   > - Take the five control points of the **split net** (item 3) with the curvature
   >   on the two *outer* control segments, and again with it on the two *inner*
   >   ones. At `segments = 4 = E` both `target` chains are the five control points;
   >   at `segments = 2` their sub-chains differ sharply (`chain[1]` is `(0.10,0.60)`
   >   for one and `(0.60,0.55)` for the other). Bevelled at `segments = 4`, the two
   >   caps are **identical, whole-mesh** — which is only possible if the coarse
   >   control net's mid is, *at that segment count*, `doubled[2] = (0.60,0.55)` for
   >   both, and not each curve's own `segments = 2` chain. Note the qualifier:
   >   `segments = 4 ≥ 3`, so this is the attribution table's second arm. Bevelling
   >   the same pair at `segments = 2` takes the **first** arm and the mid becomes
   >   each curve's own `target[1]` — pinned separately, next.
   >
   > Both are `bevel_custom_profile_cap_reads_the_doubled_chain_not_only_the_target_oracle`.

   > **The `segments = 2` branch, worked and pinned.** This is the one count at which
   > the coarse-net row of the attribution table changes answers, so it gets its own
   > numbers. On the **split net** (item 3, `E = 4`) at `segments = 2`,
   > `doubled_resolution = 4`:
   >
   > ```text
   > target  (n = 2)   (1.00,0.00)  (0.10,0.60)  (0.00,1.00)
   >                                     ↑ target[1]
   > doubled (n = 4)   (1.00,0.00)  (0.90,0.40)  (0.60,0.55)  (0.10,0.60)  (0.00,1.00)
   >                                                  ↑ doubled[doubled_resolution / 2]
   >
   > the two candidate mids are 0.50 apart in widget x
   > ```
   >
   > The coarse mid is `target[1] = (0.10, 0.60)`. Bevel `Fixture::cube`'s corner 0
   > (valence 3, `offset = 0.25`) with this curve at `segments = 2` and the cap apex
   > lands on `(0.89968, −0.89968, −0.89968)`. Feed each candidate mid to the chain
   > §8.5.5.5(a) → (b) → (c) already specifies — coarse net, the CUSTOM
   > centre-fullness blend, one doubling round's face points / innermost edge points /
   > extraordinary-centre stencil at `γ₃ = 0.065247584`, with (c)'s three-tap
   > **stencil-input** mask — the `(−1/6, +4/3, −1/6)` curvature *sharpening*, not a
   > smoothing average — **not applied at all**, as (c) requires for a custom profile,
   > and §8.5.5.5(d)'s
   > down-resample keeping the subdivided centre verbatim — and the first candidate
   > reproduces the reference while the second misses badly:
   >
   > ```text
   > coarse mid fed to the stencil        predicted apex        vs oracle
   > target[1]            (0.10,0.60)    0.899683              inside the 1e-5 readout
   > doubled[2]           (0.60,0.55)    0.917210              0.01753 = 1753 quanta
   > ```
   >
   > (Both predictions are diagonal — `(a, −a, −a)` — because the three sectors are
   > cyclic images of one another about the corner diagonal; the table gives `a`, and
   > the miss is `1753` quanta *in each coordinate*. The custom `fullness` is law
   > **F1** over `target`, `(1 + 0 + 0.10 + 0.60)/4 = 0.425`, and is the same under
   > either candidate, so the whole gap is attributable to the mid alone.)
   >
   > **A second, model-free arm of the same pin drops the stencil entirely**, by
   > moving the very control point the jump skips. Take the split net again and move
   > `P₂` from `(0.60, 0.55)` to `(0.30, 0.45)`, changing nothing else. Both halves of
   > what that does are *derivable*, and neither needs item 1's equal-`turn`
   > tie-break at all — the tie stays strictly inside the discarded block:
   >
   > - **the `target` chains stay pointwise identical.** Segments `1` and `2` are
   >   straight chords in both nets and sit at the ranking's floor — exactly `0` for
   >   both in the original net, `0` and one ulp-residue `5.96e-8` rad in the moved
   >   one, which is immaterial here because the cut never reaches them; segments
   >   `0` and `3`
   >   are curved and score `24.70° / 35.13°` before the move and `35.60° / 19.55°`
   >   after it. So the `segments = 2` top-2 cut is `{0, 3}` in both, **with the tie
   >   strictly inside the discarded block** rather than at the cut, and both
   >   sub-chains are `P₀ · P₃ · P₄`. (Note the move *reverses* which of the two
   >   survivors is sharper, and that is separately observable: the `n = 1` top-1 cut
   >   is segment `3` before the move and segment `0` after it, giving the disjoint
   >   chains `(0.10,0.60) · (0.00,1.00)` and `(1.00,0.00) · (0.90,0.40)`. The pin
   >   asserts both, so the ranking these two bullets rest on is checked against the
   >   reference and not merely asserted here.)
   > - **the `doubled` chains differ at exactly the strided index.** At
   >   `n = doubled_resolution = 4 = E` the two straight segments reserve one advance
   >   each and the even split hands the remaining two to the two curved segments, so
   >   the allotment is `[1, 1, 1, 1]` *whatever the ranking says* — the ranking is
   >   inert at this count. Both `doubled` chains are therefore their own five control
   >   points, and `doubled[doubled_resolution / 2] = doubled[2] = P₂` moves `0.30` in
   >   widget `x`.
   >
   > The reference emits the **same apex** `(0.89968, −0.89968, −0.89968)` for both and
   > **different** rim mids — `(0.14628, 0.59536)` against `(0.14036, 0.56976)`,
   > `2.6e-2` in the widest widget component. Under the
   > unconditional-`doubled[doubled_resolution/2]` reading the two coarse nets would be
   > `0.30` apart and those two apexes could not coincide. Both arms are
   > `bevel_custom_profile_coarse_net_mid_is_the_target_chain_at_two_segments_oracle`.
   >
   > (A handle-kind variant of the same four control points cannot do this job on a
   > four-point net, and the reason is worth knowing before reaching for one: an
   > endpoint's auto tangent is collinear with its one real chord by step (2)'s
   > phantom reflection, and an interior point's auto tangent *bisects* its two chord
   > directions, so every handle-kind substitution on such a net either leaves a turn
   > unchanged or drives it to `0` or to an **exact tie** with one of its neighbours.
   > Moving a control point the target chain does not contain avoids the tie zone
   > entirely.)

   The dense **internal table** the definition also carries (step (1)) is built by
   the *same* procedure at a fixed resolution — roughly `16` samples per
   control-point segment, capped at `512` total. Bevel never reads it: it exists to
   back the (unused-by-bevel) even-length mode and the widget display. Both of
   bevel's chains come from items 1–3 run directly at `segments` and at
   `doubled_resolution`; there is no separate algorithm for the denser one, and
   neither is derived from the internal table.

</li>
</ol>

**(5) Tie-back to the cell.** The chain produced by step (4) is in the widget's
`(x, y)`. Mapping into the cell's `(u, v)` is the fixed swap of §8.6.3:
`u_k = y_k`, `v_k = x_k`. With the default corners this sends the widget start
`(1, 0)` to the cell corner `(u, v) = (0, 1)` and the widget end `(0, 1)` to
`(1, 0)` — the same ring corners the analytic quadrant pins. (When the chain's
own ends are *not* the widget corners — the `n < E` sub-chain of item (4).3 —
the ring corners are still hit, because step (6)'s fill writes the boundvert
positions into chain index `0` and index `n` outright rather than mapping the
samples there.)

> **A custom chain is not confined to the unit cell — do not clamp it.** The swap
> is a relabelling, so whatever left the unit square in the widget frame leaves
> the unit cell in `(u, v)` too, and `cell_to_3d` will happily map a coordinate
> above `1` to a point *beyond* the cell's own corner. This is not a defect to be
> corrected at the mapping: it is the auto-handle reach across a zero-length
> control segment (step (2)), it is reachable from the stock **supports** preset
> (step (3), whose widget sample `(x, y) = (0.36474, 1.05603)` at `segments = 5`
> becomes the cell coordinate `(u, v) = (1.05603, 0.36474)`), and the analytic superellipse
> can never produce it, so nothing upstream of the cell mapping is prepared for
> it. Two places feel it: the 3-D sample simply lands slightly outside the
> profile box, and law **F1** (§8.5.5.5(f.3)) sums `x_i + y_i` over the chain, so
> an out-of-cell sample lifts a custom `fullness` above the value the cell
> diagonal would bound it to. An implementation that clamps the chain to `[0, 1]²`
> — a very natural-looking hardening — diverges in *both* places at once.

The swap fixes the
chain *endpoints*; for an **asymmetric** custom curve it does **not** by itself
fix which physical boundvert the interior leans toward — that handedness is the
subject of step (6), and it can re-route the chain into the cell mirrored. From there the
chain `(u_k, v_k)` feeds §8.2.2.1's `cell_to_3d` and the projection with no
further work: **the custom path and the analytic path are identical downstream
of the chain.** The chain values are also exactly the `(x_i, y_i)` the fullness
law reads in branch `F1` (§8.5.5.5(f.3)) — but note that F1 names its samples in
the **post-swap cell frame**, so its `(x_i, y_i)` are these `(u_k, v_k)` (start
`(0, 1)`, end `(1, 0)`), not the widget `(x_k, y_k)` of steps (1)–(4) (start
`(1, 0)`, end `(0, 1)`). The distinction is harmless to F1's value, whose sum
`x_i + y_i` is swap-invariant, but an implementer cross-referencing the two
frames must not read F1's `(x_i, y_i)` as widget coordinates. The terminal
effects of §8.3.0.1 / §8.3.0.2 key on the *type* being `CUSTOM`, never on the
chain values.
