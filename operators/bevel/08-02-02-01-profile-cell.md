# 8.2.2.1 The profile cell and its 3-D frame

The "unit cell" the profile sample lives in is a unit square in `(u, v)` coordinates,
and the chain's 3-D placement is a single affine map of that square into space.
This subsection pins that map to implementable depth: its three control points,
its four corners, the two in-plane axes, and the projection that flattens it onto
the profile plane. Everything the interior-sample placement and the cutoff height
(§8.3.3) need is fixed here.

**The three control points.** A sector's profile chain is governed by three 3-D
points — two of them already placed by [P], one derived:

- **`start`** — the chain's `0`-end ring boundvert `P_0 = B_k` (§7.6.2). Fixes
  cell corner `(0, 1)`.
- **`end`** — the chain's `segments`-end ring boundvert `P_segments = B_(k+1)`.
  Fixes cell corner `(1, 0)`.

  > The `start = B_k` / `end = B_(k+1)` assignment here pins the chain's two
  > **endpoints** to the two ring corners, and that is all a *symmetric*
  > cross-section (every analytic superellipse) needs — its samples are invariant
  > under reflection across the cell diagonal `u = v`. An **asymmetric custom
  > profile** additionally needs to know which physical boundvert its shape-start
  > leans toward; that handedness bit is not fixed here, and it is **not** a local
  > property of this corner's two boundverts (in particular **not** their world
  > `z`). §8.6.3.1(6) settles it, and it splits on *what is being beveled*: a
  > profile carried across a beveled **edge** gets its sense from the network-wide
  > consistent-orientation walk — the beveled edges decompose into
  > consistent-orientation *runs*, each run's absolute handedness is settled by a
  > single deterministic `z` tie-break at its seed sector, and every sector's
  > orientation *relative* to that is derivable as the parity of its walk-distance
  > (so two edges continuing through a junction share a run and are consistently
  > oriented, while branches diverging at the junction are separate runs with
  > independent seed bits — §8.6.3.1(6) A.1–A.4, with the seed *end* and the
  > exact-tie ladder in A.2.1); a **vertex-bevel**
  > cap sector, which crosses no beveled edge, takes one uniform handedness shared
  > by the whole cap (a single winding-dependent bit, whose value follows the
  > implementation's own ring-feed order — §8.6.3.1(6)). Either way the chain may be
  > fed in mirrored (`u = v`-reflected, index-reversed) order without moving these
  > endpoints.

- **`mid`** (the *bulge control point*) — the cell's `(1, 1)` corner, the point
  the arc bulges out toward. This is the missing piece: two ring endpoints alone
  do **not** fix a quarter-circle center, and `mid` is what supplies the third
  constraint. It is computed, not free:
  - **For a beveled-edge sector** (the cutoff case — the chain runs across a
    beveled edge `E`): `mid` is **the point on `E`'s line closest to the
    `start–end` line** — the foot, on `E`, of the mutual-nearest-point
    (closest-approach) pair between `E`'s infinite line and the infinite line
    through `start` and `end`. Geometrically this is where the two strips' inner
    offset lines would meet if extended, lifted onto the edge; it is the apex of
    the `start–mid–end` triangle whose two legs the arc rounds. (Computed as the
    `E`-side result of a line/line nearest-point solve, not a midpoint
    projection — the two are equal only when `start–end` is perpendicular to `E`.)

    > **The solve has a failure arm, and it lands `mid` somewhere that is neither a
    > chord nor a curve.** Say what your nearest-point routine does when it cannot
    > answer, because the caller here does *not* fall back on a chord: it places
    > `mid` at an **endpoint of the beveled edge `E`** — a fourth outcome alongside
    > "usable `mid`", "rescued `mid`" and "collapsed to a chord", and one that puts
    > the bulge control point a whole `offset`-scale distance from anywhere the
    > other three can reach. Two things keep it dormant, and both matter before you
    > widen anything:
    > - **Its trigger is an exact degeneracy, not a tolerance.** The quantity that
    >   has to vanish is the **squared** magnitude of the cross product of the two
    >   lines' raw direction vectors, and it has to reach zero *as a float*. On arms
    >   of ordinary size that needs the two lines parallel to within roughly `1e-20`
    >   degrees — the squared form has to underflow — so in practice the arm fires
    >   only on exactly parallel lines, or on a zero-length input direction. It is
    >   **not** a coarse near-parallel bail and must not be implemented as one:
    >   widen it to anything an angle can reach and you add a fourth branch to a
    >   ladder ([*"The other degeneracy"*](#zero-cell-axis) below) whose whole point
    >   is that exactly three outcomes are available.
    > - **A tolerance you may find nearby is a *branch selector*, not a failure
    >   gate.** A line/line nearest-point solve typically tests whether the two lines
    >   are coplanar — a scalar-triple-product test, at a tolerance of order `1e-6`
    >   on unnormalised inputs — and takes a cheaper in-plane path when they are.
    >   **Both arms return a point**; neither declines. Reading that constant as the
    >   failure threshold is the mistake, and it matters because the coplanar arm is
    >   exactly where near-parallel *conditioning* lives: its divisor is that same
    >   squared cross-product magnitude, so as the two lines close on parallel the
    >   answer keeps being produced and keeps losing significance. That is the
    >   mechanism the ULP ladder below describes; the failure arm is not.
    >
    > Measured consequence: across the whole sliver family §8.3.0.3 sweeps — where
    > the chord runs as little as `0.83°` off `E`'s direction — the failure arm is
    > never reached, and every station's emitted chain is accounted for by the three
    > rungs below.

  - **Degenerate `mid` — the two-tier rescue.** When `start`, `mid`, `end` come
    out **near**-collinear — the `start–mid–end` corner within `EPS_ANG = 2°` of
    straight (or of folded-back), by the same angular ladder §7.6.2 uses; e.g.
    `start–end` already running along `E` — the closest-approach `mid` supplies
    no usable bulge. This does **not** mean the chain collapses: collapse is the
    *last* resort, and two rescues are tried first. See **"The degenerate-`mid`
    rescue"** below in this same subsection — get this wrong and a whole class of
    sectors (every planar corner, i.e. every zero-area `start`–`mid`–`end`
    triangle — plus every *near*-planar one inside the band below, which together
    are the common case and not an exotic one) emits straight chords where BMesh
    emits a curved profile.

    > **The band is `2°`, and it is an *angle*, not an area.** The trigger is
    > `angle(mid − start, mid − end)` within `2°` of `0°` or of `180°`, measured
    > on the two **normalised** directions. It is emphatically *not* a
    > "cross-product length below `ε`" test on the raw legs. The two differ in
    > both directions and both errors are observable:
    > - A raw-area floor is far **too tight** for a merely *near*-straight cell.
    >   A cell `1.31°` from straight with legs of length `≈ 0.18` has
    >   `|a_axis × b_axis| ≈ 7.7e-4` — three orders of magnitude above a `1e-6`
    >   floor — so an area-gated implementation never rescues where BMesh does.
    >   §8.9.4.1 is the worked instance: a large `spread`-to-`offset` **ratio**
    >   drives an inner-miter junction's flanking cells into this band, and the
    >   two readings then place a quarter to a third of the junction's verts
    >   differently (`9` of `33` at `segments = 3`, `5` of `21` at
    >   `segments = 2`).
    > - A raw-area floor is also **scale-dependent**, so for a *small* cell it is
    >   too loose: legs of length `1e-3` hit a `1e-6` floor at any angle at all.
    > Normalise first, then test the angle.
    >
    > **Scope — this rule is about the *rescue's* three degeneracy tests, not about
    > every `ε` in the operator.** It governs the entry test above, tier 2's
    > parallel bail and tier 3's residual re-check. **`EPS_ANG` appears once more in
    > the cell machinery, and that fourth site is deliberately one-sided:** the cell
    > frame builder's clause (2) rejects a `180°`-band pair — the anti-parallel end
    > *only*, with no `0°` arm — because the `0°` end is the rescue's business and
    > has already been handled upstream. It is the same constant and the same
    > normalised angular measure, but it belongs to the **builder**, not to the
    > rescue, and it does not answer the rescue's question; see ["The other
    > degeneracy"](#zero-cell-axis) below. Three further nearby sites are **not**
    > `2°` angle bands at all and must not be "corrected" into them, because they
    > ask "can this frame be built at all" rather than "is this cell too straight to
    > bulge in":
    > - the terminal snap's well-formedness precondition (§8.2.2.1, "The snap's
    >   three preconditions", test 2 — each of `n_cand`, `n_s`, `n_e` must have
    >   length above `ε` *before* normalising, which is what rules out a collinear
    >   `v_term`/`start`/`end`) and the weld override's plane-degeneracy guard
    >   (§8.3.0.3), both cross-product-**magnitude** gates at a coarser and
    >   separately-named tolerance;
    > - the cell frame builder's own **exact-zero** clause — a zero cell axis, which
    >   is a case the normalised angular predicate here structurally cannot see and
    >   which therefore never reaches the rescue at all. See ["The other
    >   degeneracy"](#zero-cell-axis) below; that clause is an exact equality on
    >   purpose and is the one place in the cell machinery where a tolerance would
    >   be actively wrong. (It is the builder's *other* clause; clause (2), noted
    >   above, **is** an `EPS_ANG` band.)

**The cell's origin and axes.** With the three control points in hand, build the
in-plane frame directly from them. Let

```text
   a_axis = mid − start        (in-plane axis 1, from the (0,1) corner toward (1,1))
   b_axis = mid − end          (in-plane axis 2, from the (1,0) corner toward (1,1))
   origin = start + end − mid   (the (0,0) corner: the bulge reflected through the
                                 start–end midpoint)
```

The four corners of the cell are then exactly:

```text
   (0,0) -> origin = start + end − mid     (corner opposite the bulge)
   (1,0) -> end     = P_segments           (a ring boundvert)
   (0,1) -> start   = P_0                   (a ring boundvert)
   (1,1) -> mid                            (the bulge control point)
```

so the quarter-arc's **center** — the corner the arc curves around — is the
`(0, 0)` origin `start + end − mid`, and the arc's two ends `(0,1)`/`(1,0)` are
the two ring boundverts, exactly as the chain requires.

> Building this frame is a **separate, later step** from the degenerate-`mid`
> rescue below, and it carries a **well-formedness test of its own** that the
> rescue cannot substitute for. Read *"The other degeneracy: `mid` coincident
> with a chain endpoint"* below before implementing the frame — the one case
> that test exists for is reachable on ordinary geometry, and skipping it puts
> a whole class of junctions in the wrong place.

**The cell → 3-D map.** A cell point `(u, v)` maps to 3-D by

```text
   cell_to_3d(u, v) = origin + u · a_axis + v · b_axis
                    = (start + end − mid) + u · (mid − start) + v · (mid − end)
```

Check the corners: `(0,0)→origin`, `(1,0)→end`, `(0,1)→start`, `(1,1)→mid`. The
two axes are **not** assumed orthogonal or equal-length — they are literally the
two triangle legs `mid−start` and `mid−end`, so a non-isosceles or non-right
corner maps to a correspondingly skewed cell. That skew is intended: it is what
lets the same unit-square arc sampling serve corners of arbitrary opening angle.

**The mid-plane and the final projection.** The cell as mapped above is planar —
it lies in the plane spanned by `a_axis` and `b_axis`, i.e. the plane through the
three control points, whose normal is

```text
   mid_plane_normal = normalize( normalize(mid − start) × normalize(mid − end) )
```

This is "the chain's mid-plane": the plane containing `start`, `mid`, `end`. For
the in-plane (planar-corner) case this is already the final position. When the
sampled chain should additionally be **projected along the beveled edge's
direction onto a fixed profile plane** — so that all of `E`'s cross-sections line
up cleanly along the edge — the sample is finished by casting a ray from
`cell_to_3d(u, v)` along the profile's **projection direction** until it meets the
profile plane (the `mid_plane_normal` through a chosen plane point, typically
`start`). Concretely:

```text
   raw       = cell_to_3d(u, v)
   sample_3d = intersect_line_plane(raw, raw + projection_dir, plane_point, mid_plane_normal)
```

Name that casting direction `projection_dir`, the profile's **projection direction**. It
is a quantity of the profile in its own right, *initialised* to `edge_dir` (the unit
direction of `E`) but **not synonymous with it** — the degenerate-`mid` rescue below
re-points it, and downstream tests that mean "the direction we project along" must
read `projection_dir`, not `edge_dir`. Together with `plane_point`/`mid_plane_normal` it is
the whole of the profile's projection setup. When `projection_dir` is **zero** the profile
is not projected at all and the sample is just `raw`. For the default-profile cube-corner
junction the projection is along the edge and the plane is the start-anchored
mid-plane; the net effect is that the single `segments = 2` interior sample lands
at the arc's 45° point in the cell — `(u, v) = (sin 45°, cos 45°) ≈ (0.707,
0.707)` — mapped through `cell_to_3d` and projected, **not** at the straight
chord midpoint.

<a id="profile-exponent-field"></a>

**A further member the record carries: the profile's own exponent — and why the
"linear flag" is not a separate bit.** Alongside the three control points and the
projection setup (`plane_point`, `mid_plane_normal`, `projection_dir`), every
profile record carries **its own copy of the cross-section exponent** `r`
(§8.6.1). It is per-boundvert *storage*, not a view onto the operation-wide
`profile` scalar of §8.6.2, and the two can differ. It is stated here, once,
because several sections downstream read it and a guide that omits it forces
each of them to invent a mechanism.

**Who writes it.**

| the record belongs to | its exponent is set to |
|---|---|
| a **beveled-edge** sector's cross-section | the operation-wide exponent (§8.6.2) |
| a **vertex-bevel** cap sector's chain | the operation-wide exponent — and the two-boundvert vertex-bevel special case re-stamps the same value *outside* the pass, after it has run |
| an **arc start** — an inner or outer `ARC` miter profile (§8.9.5) | the **circle** exponent, *whatever* the user's `profile` is |
| any profile the degenerate-`mid` rescue takes to **tier-3 collapse** (below) | the **straight** exponent |
| the synthetic ring the tri-corner cube-corner grid fabricates (§8.5.5.1–§8.5.5.4) | the operation-wide exponent, copied in by that builder |
| **a freshly created boundvert, before any of the above has run** | the **straight** exponent — the creation default |

Read that as *the sites that set the field deliberately*, not as a structural
enumeration of independent constructions. It is neither flat nor closed by any
"the exponent is written where the control points are" criterion:

- **Rows 1–4 are four mutually exclusive branches of one construction** — the
  per-boundvert profile-parameter pass that also derives `mid` (the tier ladder
  below). They are listed apart because the exponent each chooses differs, not
  because a record can visit more than one of them.
- **Rows 5 and 6 sit outside that pass** (as does row 2's noted special case),
  and row 6 is what keeps the list open:
  the pass is **conditional**. A record already carrying the weld/plane override
  of §8.3.0.3 is *skipped* by it, and a skipped record keeps whatever it last
  held. So the closing statement the guide can support is the weak one: **a
  record that reaches none of rows 1–5 keeps its creation default, the straight
  exponent.** That is exactly the value readers 1 and 3 test for, so the default
  is not arbitrary and must be implemented deliberately.

  In the reference the skip happens to be benign: both constructions that raise
  the weld/plane override run the pass by hand immediately beforehand, so what
  the guard elides is a *recomputation*, not the only computation, and no reader
  is ever reached by a record still holding the creation default. But that is a
  property of the call order, not of the guard. Reorder those two steps — or add
  a third override site that does not pre-run the pass — and rows 1–5 stop
  covering every record, with the straight exponent as the silent fallback.

Two of the deliberate rows are load-bearing beyond their own construction:

- **Row 4 is the whole of the "linear flag".** There is no separate boolean.
  Where this guide says a profile "is flagged linear" — at a dozen-odd sites;
  e.g. §8.3.0.3's merge rule, §8.5.5.5[(f.6)](08-05-05-05f6-pipe.md#pipe-replant-curve)'s replant, the
  [zero-cell-axis discussion](#zero-cell-axis) below — it means precisely that *this field*
  holds the straight exponent, put there by tier 3. Modelling it as an extra bit
  is harmless in isolation and wrong the moment a reader asks which exponent a
  collapsed profile evaluates at.
- **Row 3 is real but nearly inert, and must not be over-read.** An arc start
  genuinely records the circle exponent at every `profile`; that does **not**
  make a miter arc a circle, because the [S] spacing table it is sampled by is
  built from the operation-wide exponent. §8.9.5's
  [exponent-scope blockquote](08-09-05-00-miter-profile.md#arc-exponent-scope) works out why the two facts
  coexist. Note also what this row does **not** carry: the arc-start branch that
  stamps the circle exponent *also* clears the record's whole projection setup
  ([§8.9.5.4(a)](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord)). This table tracks the exponent field
  only, so do not cite a row of it for a claim about `projection_dir`; the
  [signature box](#zero-projection-dir-signature) below is where that lives.

**Who reads it, and why *that* list does close.** The reader side has the
criterion the writer side lacks, and it is what makes the enumeration exhaustive
rather than a bare count: **a reader has to hold a profile record.** The fill does not — it
consumes the *emitted chain samples* parked in the `(i, 0, k)` slots (§8.5.2),
and by the time it runs the records have already done their work. So the readers
are exactly the three sites that reach into a record to ask a question about the
curve *family*:

1. **The chain sampler's cell bypass** (this subsection). Before building the
   map, the sampler asks whether *this record's* exponent is the straight one;
   if it is — and the run's `profile_type` is the analytic superellipse rather
   than `CUSTOM` (§8.6.3.1) — it skips the cell entirely and emits
   `lerp(start, end, k / segments)`. This is the linear flag's only consumer in
   the sampler, and it is why a collapsed profile needs no other bookkeeping.
2. **The pipe replant's surface snap** (§8.5.5.5[(f.6)](08-05-05-05f6-pipe.md#pipe-replant-curve)).
   It reads the exponent off the **pipe boundvert's** record — the boundvert
   that owns the collinear beveled-edge pair — and off no other.
3. **The weld's straight-vs-curved preference** (§8.3.0.3's merge rule). When
   exactly one of the two welded profiles holds the straight exponent, the
   merged sample is the *other* profile's sample outright rather than the two's
   midpoint. This one reads **two** records at once, which is the only reason it
   is a distinct site rather than a special case of (1).

Everything else in the operator that needs an exponent reads the
**operation-wide** `r` and never a record's copy: every dispatch key of
§8.5.5.5[(f.1)](08-05-05-05e-parity-and-profile-variants.md#adj-dispatch), the [S] spacing tables of §8.6.4 (built once per
run, shared by every chain), and §8.6.2's own snap bands.

<a id="degenerate-mid"></a>

**The degenerate-`mid` rescue — two tiers, then collapse.** Everything above rests
on the `start`–`mid`–`end` triangle having **usable** area. The cell's two axes are
that triangle's legs (`a_axis = mid − start`, `b_axis = mid − end`) and its normal is
their cross product. So if `mid` lands on — *or merely near* — the line through
`start` and `end`, the two axes are (near-)parallel: the cell has no dependable
basis, `mid_plane_normal` is zero or numerically meaningless, and there is nothing
to sample a bulge in. That is the **near-collinear** case, and the closest-approach
`mid` of §8.2.2 produces it routinely — it is a planar corner's normal state, not a
pathology.

> **Where the boundary is.** "Near-collinear" is the `EPS_ANG = 2°` angular band
> named in the `mid` bullet of "The three control points" above: the rescue fires iff
> `angle(a_axis, b_axis)` is within `2°` of `0°` or of `180°`, on **normalised** legs.
> `2°` is wide — a cell only `2.1°` from straight keeps its own `mid`, a cell `1.9°`
> from straight is rescued — so the band is a *behavioural* boundary between two
> visibly different constructions, not a round-off guard. Do not substitute an area
> threshold for it, and do not tighten it: §8.9.4.1 exhibits a configuration whose
> flanking cells sit at `1.31°` and whose two readings differ by `0.089` world units
> at the control point.

Recovering a frame therefore means one thing: find a **replacement bulge point off
the `start`–`end` line**. Which point is not arbitrary. The cross-section is the
blend the strip has to land in, so it has to stay in the plane the corner's own
un-beveled **legs** (§7.6.1) already define — that is where the surface on either
side of the bevel lives, and a bulge out of it would lift the strip off the model.
Now note where the boundverts sit in exactly this configuration: a boundvert
against an unbeveled leg is a **zero-offset** meet, so it lands *on* that leg
(§7.5.1). `start` and `end` are therefore points on the two legs, both legs run out
of `v`, and so the plane through `start`, `v`, `end` **is** the plane the legs span.
And `v` is off the `start`–`end` chord not because the boundverts "moved away from
it" — sliding puts them *on* the legs — but because **the two legs are not
collinear**: `start` and `end` sit on two distinct rays out of `v`, so `v` is the
apex of a genuine triangle over the chord. (Collinear legs are exactly the condition
under which even this rescue degenerates — the tier-3 collapse below.) `v` is
therefore the point the frame is missing: in the plane the cross-section must lie in,
and off the chord. That is tier 1, and it is why a planar corner still bevels as a
*curve* rather than a facet.

**The derivation's precondition, and what happens outside it.** The argument above
reads `start` and `end` as **leg points**, which is exact only when **both** edges
flanking `E` in `v`'s disk are **unbeveled**. Three cases, and the spec is
unconditional even where the derivation is not:

- **Both flanking edges unbeveled.** The argument holds exactly: `v` is the leg-plane
  apex, tier 1 is the right bulge point, and tier 2's gate (below) does not fire.
- **Exactly one flanking edge beveled** (the *mixed* sector — and note this is the
  common case, e.g. the `s == 2` cube junction of §8.3.0.3, where `B_0` is the in-face
  meet of the two beveled edges' offset lines and lies on *no* leg). Tier 2's gate
  needs **both** flanking edges beveled, so it does not fire either — **tier 1 still
  applies, unconditionally**, and `v` is used as the bulge point anyway. The
  leg-plane derivation does not justify it here (one endpoint is an offset-line meet,
  not a leg point), but it remains a well-defined off-chord point in the corner's own
  frame, and at a weld it is moot: the weld-plane override re-planes the profile onto
  plane(`v`, `B_0`, `B_1`) regardless (§8.3.0.3).
- **Both flanking edges beveled** (and `s ≥ 3`). Now *neither* endpoint is a leg
  point, no leg plane is in play at all, and `v` has no claim to being the bulge
  point. This is tier 2's scope: the bulge follows the two neighbours' own offset
  lines instead, to wherever those two would meet.

A straight chord is the *last* resort, reached only when a rescue is attempted and
itself comes out degenerate. The order matters, and each tier has a different scope:

```rust
// Every angular predicate below is the SAME test at the SAME tolerance: two
// directions are near-collinear (equivalently three points are near-collinear)
// iff the angle between the normalised directions is within EPS_ANG = 2° of 0°
// or of 180°. See the box above: within the cell's three degeneracy tests this
// is an angle band, never a cross-product-length floor.
//
// Note both ends are accepted, 0° AND 180°. That is what makes every direction
// fed to it SIGN-IMMATERIAL: an implementation may carry an edge direction as
// the into-`v` or the out-of-`v` ray, and the predicate answers the same either
// way. (The closest-approach foot on a LINE is likewise independent of the
// direction's sign, so tier 2's meet does not depend on it either.)
fn directions_near_collinear(dir_a, dir_b) -> bool {
    let separation = angle_between(normalize(dir_a), normalize(dir_b));  // [0°, 180°]
    separation < EPS_ANG || separation > 180° - EPS_ANG                  // EPS_ANG = 2°
}
fn control_points_near_collinear(start, apex, end) -> bool {
    directions_near_collinear(apex - start, apex - end)
}

// Reached only when control_points_near_collinear(start, mid, end). `E` is the
// beveled edge the chain runs across; `v` is the original vertex.
// `prev_edge_in_disk` and `next_edge_in_disk` are E's disk-PREDECESSOR and
// disk-SUCCESSOR edge-halves at `v`, in the disk-walk sense §7.6.2 fixes ("The
// sense of the disk walk"). They belong to E, not to the sector, they are the
// FULL disk's neighbours (absorbed unbeveled legs included, which is exactly
// how the gate below comes to be shut), and they are NOT "legs": a leg is by
// definition unbeveled (§7.6.1), and tier 2 fires only when these two ARE
// beveled. A radial-0 wire spoke is never one of them and never counts toward
// `v.beveled_edge_count`: it is absent from that full disk (§7.6.1.1), so the
// neighbours are the nearest FACE-BEARING spokes on either side of `E`,
// wherever the wire sits in angle or in the stored disk cycle.
fn rescue_degenerate_mid(E, v, start, end) -> Mid {
    // Tier 1 — UNCONDITIONAL. Any beveled-edge sector, any number of beveled
    // edges `s` at the vertex, any `segments`. The bulge control point is taken
    // from the ORIGINAL VERTEX itself.
    let mut mid = v.position;

    // Tier 2 — only when BOTH disk-neighbour edge-halves of `E` are themselves
    // beveled AND the vertex has `s >= 3` beveled edges. Then the bulge is
    // instead the meet of the two neighbours' offset lines: the line from
    // `start` along the disk-predecessor's direction, and the line from `end`
    // along the disk-successor's direction. Each line is anchored at the
    // boundvert its own edge helped place — `start` is the ring boundvert
    // between the predecessor and `E`, `end` the one between `E` and the
    // successor — so the pairing is forced, not a convention.
    if E.prev_edge_in_disk.is_beveled
        && E.next_edge_in_disk.is_beveled
        && v.beveled_edge_count >= 3
    {
        let predecessor_dir = direction_of(E.prev_edge_in_disk);
        let successor_dir   = direction_of(E.next_edge_in_disk);
        if directions_near_collinear(predecessor_dir, successor_dir) {
            return Mid::Collapsed;              // tier 3
        }
        // ORDER MATTERS. The two lines are generally SKEW, and the meet taken is
        // the closest-approach point on the FIRST of them — the one anchored at
        // the profile's own `start`. Not the second line's foot, and NOT the
        // midpoint of the pair. See "Tier 2's meet is start-anchored" below.
        //
        // The solve has no reachable failure arm here, and the load-bearing form
        // of that claim is a ONE-SIDED bound, not an equality: whatever parallel
        // bail your own closest-approach routine carries, it must be NO WIDER
        // than the 2° guard above. A line/line solve's natural bail is a
        // denominator floor — orders of magnitude tighter than 2° — so the 2°
        // guard DOMINATES it and the failure arm can never fire; drop it. Widen
        // your solve's own bail past 2° and the guard stops dominating, and you
        // reintroduce a path this pseudocode does not define. Skew is not a
        // failure — it is the ordinary case at a non-planar junction, and it is
        // precisely why the first/second designation is observable.
        mid = closest_approach_on_first_line(line(start, predecessor_dir),
                                             line(end,   successor_dir));
    }

    // Tier 3 — LAST RESORT. Even the re-derived triangle can be degenerate
    // (`start`, `mid`, `end` still near-collinear — e.g. `v` itself within the
    // band of the start–end line). Only then does the profile become a straight
    // chord.
    if control_points_near_collinear(start, mid, end) { return Mid::Collapsed; }

    Mid::At(mid)
}
```

Four consequences an implementor must carry:

- **Tier 1 is the general case, not an `s == 2` special case.** Every near-collinear
  beveled-edge sector gets a vertex-derived `mid` first, whatever `s` is. The
  cross-section it produces bulges through the original vertex and stays in the
  leg plane — a curve, in the plane the strip has to blend into, rather than a
  flat chord cutting the corner off.
- **Tier 2 is the narrow one.** It needs *both* disk-neighbour edge-halves of `E`
  beveled **and** `s >= 3`. It is the case the tier-1 argument does not cover: with
  both neighbours beveled there is no leg plane to stay in, so the bulge tracks the
  neighbours' offset lines rather than the raw vertex.
- **Collapse (`Mid::Collapsed`) means a straight chord**: `mid` becomes the plain
  midpoint of `start–end`, the profile is flagged **linear**, the interior is the
  even straight subdivision of `start–end`, and the cell map above is not used.
  It is reached only from a *failed* tier-2 meet — and "failed" here means exactly
  one thing, the two neighbour directions coming out near-collinear; **skew lines are
  not a failure**, they are the ordinary case and the reason the first-line rule below
  is observable — or from a re-derived triangle that is *still* near-collinear. Never
  directly from the initial near-collinearity.
- **Do not re-run *this* ladder on the cell frame — but the frame does need a
  guard of its own, and it is a different one.** Once `rescue_degenerate_mid` has
  returned `Mid::At(mid)`, tier 3's re-check has certified `start`, `mid`, `end` as
  **more than `2°` from collinear**, so re-asking *the rescue's question* at the
  frame is redundant, and re-asking it in a differently-shaped form (a `0°` test
  only, or an area floor) is worse than redundant — two predicates on one question
  disagree the moment either tolerance drifts. What is **not** redundant is the
  frame's own well-formedness test, because the rescue is only *entered* when its
  angular predicate fires, and that predicate has a structural blind spot: a cell
  axis of length **zero**. Such a cell never reaches `rescue_degenerate_mid` at all,
  so nothing has certified it, and the frame must catch it. See *"The other
  degeneracy"* immediately below.

<a id="zero-cell-axis"></a>

**The other degeneracy: `mid` coincident with a chain endpoint — a zero cell axis.**
The rescue above is entered from an angular test on the two cell axes, and that test
is evaluated on the **normalised** axes (the global zero-returning `normalise` of
§7.6.2). A zero axis normalises to zero, and a zero direction is not "collinear
with" anything: fed to `directions_near_collinear` it comes out **`60°`** from `0°`
and `120°` from `180°`, so the predicate answers **false** and the rescue is skipped.
`mid` coinciding with `start` (or with `end`) is exactly that case. It is not
exotic — it is the *normal* state of one recognisable configuration:

> **Scope: exactly *one* zero axis.** The `60°` reading, and with it the "rescue
> skipped" verdict, is derived below for a cell with one zero axis and one good
> one. With **both** axes zero the same `angle_between` returns `0°` — §8.6.3.1
> pins that case separately — which is *inside* the band, so this subsection's
> argument does **not** carry over and the rescue would fire if it were reached.
> The document's one both-axes-zero cell is the `spread = 0` inner miter, and
> [§8.9.5.4(b)](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) is where the (structural, not numeric)
> reason it is never reached is given. Do not generalise "a zero axis skips the
> rescue" from here to there.

> **`60°`, and where that number comes from — do not leave it to your `angle_between`.**
> This subsection's whole conclusion turns on the zero axis reading as *neither* `0°`
> *nor* `180°`, and that is a fact about the **arithmetic** `angle_between` uses, not
> about geometry: with one input the zero vector there is no angle to measure and every
> spelling invents a different answer. The one in force here is the `angle_between` of
> §8.6.3.1 — normalise each input first, then read the angle off a **chord** between the
> two unit vectors, branching on the sign of their dot product, with the `dot = 0`
> boundary taken down the **acute** arm. A zero input normalises to zero, so `dot` is
> exactly `0`, the acute arm runs, the difference chord is the surviving unit vector's own
> length `1`, and the answer is `2·asin(1/2) = 60°` — a **constant**, independent of the
> other axis. The blockquote at §8.6.3.1 (*"`angle_between` is normalise-*then*-compare"*)
> states that convention in full, including which arm the boundary takes and why; this
> subsection is a second, independent site where the same degenerate input decides a
> branch, and the two must be read as **the same measure**, not merely as two functions
> that happen to share a name.
>
> The reason to spell the number out rather than say "well clear of both ends" is that the
> spellings do not merely differ in magnitude — one of them lands **inside** the band and
> inverts this subsection:
>
> - `atan2(|a × b|, a · b)` on the raw axes — the robust spelling an implementor reaches
>   for first — returns **`0°`** with either input zero, which is *inside* the `2°` band.
>   `directions_near_collinear` then answers **true**, the rescue is entered, tier 1 sets
>   `mid = v`, and on any junction whose apex `start`–`v`–`end` is clear of the band tier 3
>   passes it through as a tier-1 curve. Both welded profiles then carry the *same* curve
>   about `v`, and the merge emits one arc struck about the junction vertex — row 3 of
>   §8.3.0.3's discrimination table, the reading that whole subsection exists to rule out.
> - **normalise first, then `acos(dot)`** returns `acos(0) = 90°`: outside the band, so it
>   reaches the same verdict here for a different reason. It is not the reference's measure
>   (§8.6.3.1 pins that separately) but it does not change this branch.
>
> So: implement `angle_between` **once**, to §8.6.3.1's convention, and use it here. An
> implementation that carries two angle helpers — a chord one for the custom-profile
> ranking and an `atan2` one for the cell — reproduces §8.6.3.1's worked numbers and still
> puts every zero-axis weld in the wrong place.

> **When it arises.** `mid` is the foot on `E` of the closest approach between `E`'s
> line and the chord line through `start` and `end` (§8.2.2 above). It lands **on** a
> chain endpoint precisely when that endpoint already lies on `E`'s own line. The
> reachable way for that to happen at a junction is a beveled edge that **continues
> straight through the vertex into an unbeveled leg**. The sector on the leg's side
> then has a collinear flank/leg pair; its edge-span normal is exactly zero (§7.6.2
> case 3); its offset line is therefore `E`'s own line, un-offset; and the boundvert
> that sector places lands **on `E`'s line**. The chain across `E` runs to that
> boundvert, so the chord line meets `E`'s line *at the chord's own endpoint*, and
> `mid` is that endpoint. A two-beveled-edge "folded tee" — one beveled spoke, one
> collinear unbeveled leg opposite it, one beveled branch leaving at an angle — is
> the smallest instance, and the configuration is ordinary modelling geometry, not a
> constructed pathology.

Three consequences, each of which has been guessed wrongly at least once:

1. **The rescue does not fire, and the cell is *not* a collapse.** No tier runs. The
   profile keeps its cross-section exponent (it is **not** flagged linear), keeps
   `plane_point = start`, and keeps `projection_dir = edge_dir` — the rescue's
   `projection_dir := mid_plane_normal` switch and tier 3's zeroing both belong to
   code paths that were never entered. The only frame field that *does* degenerate is
   `mid_plane_normal`, which is the cross product of the two axes and is therefore
   **zero**. Every downstream test that keys on "`projection_dir` is zero" — the
   terminal snap's precondition 1, the weld's all-or-nothing gate (§8.3.0.3) —
   therefore reads this profile as one with a projection to cast, and proceeds. That
   is the answer, not an oversight: §8.3.0.3 spells out what it means for the weld.
   (This is the *converse* trap to the one
   [the signature box](#zero-projection-dir-signature) names: there, a zero
   `projection_dir` that is not a collapse; here, a genuine degeneracy that is not a
   zero `projection_dir`. Neither direction of the implication holds.)

2. **The frame cannot be built, and the builder's own test is what catches it.** The
   test is deliberately *not* a second copy of the rescue's ladder — it is shorter,
   asymmetric, and asks "can this parallelogram be built at all". Stated as a
   predicate list rather than as code, because the *order* of the two clauses is
   behaviourally load-bearing and their *shapes* differ on purpose:

   The builder is a **separate, later** step from `rescue_degenerate_mid`. Given
   `start`, `mid`, `end` it forms the two cell axes `a_axis = mid − start` and
   `b_axis = mid − end`, and declines to produce a frame in exactly two cases,
   tested in this order:

   - **Clause (1) — either axis is exactly zero, component-wise.** Not a length
     floor and not an angle band. This clause exists for the one case the rescue's
     normalised angular predicate structurally cannot see, and it has to run
     *first*, before any normalisation: a length floor here would instead start
     swallowing thin-but-valid cells, and an angular test cannot see a zero axis at
     all (that is the whole subject of this subsection).
   - **Clause (2) — the two normalised axes are within `EPS_ANG` of
     *anti*-parallel**, the `180°` end of the band and only that end. The `0°` arm
     is absent on purpose: a `0°` pair means `mid` sits on the chord line *outside*
     the segment, which the rescue upstream has already caught and either
     re-derived or collapsed. What can still arrive here at `≈ 180°` is a tier-3
     chord under a **custom** cross-section (see below).

   Otherwise the frame is `a_axis`, `b_axis` and `origin = start + end − mid`, per
   "The cell's origin and axes" above. Neither clause is a restatement of the
   rescue's `2°` band: clause (1) is an exact equality on a quantity the band
   cannot express, and clause (2) is one-sided where the band is two-sided.

   Clause (2) is also the reason the builder is reached at all by a **collapsed**
   profile: an analytic superellipse that collapsed to a chord bypasses the frame on
   the strength of its linear flag, but a **custom** cross-section (§8.6.3.1) does
   not — it always asks the builder, and clause (2) is what turns it away, because a
   tier-3 collapse leaves `mid` at the chord midpoint and the two axes exactly
   anti-parallel. So the two routes agree without a special case.

3. **What the chain emits: the straight chord.** When the builder returns nothing,
   the chain's interior is the **even straight subdivision**
   `lerp(start, end, k / segments)` — the same points a tier-3 collapse emits, but
   reached by a different route and carrying **none** of tier 3's other consequences
   (no linear flag, no zeroed `projection_dir`, no zeroed anchor). This is the clause
   the §8.2.2.1 cell map would otherwise contradict: run through the cell the sample
   would sit on the same chord at the **cross-section's own spacing** rather than at
   `k / segments` — a different point, and not what the reference produces. (Which
   of the two cross-section spacings, and what selects it, is the ULP ladder's rung 2
   below.)

   The projection step (§8.2.2.1, "The mid-plane and the final projection") still
   runs on those chord points and is always a **no-op**, for a reason worth stating
   as an invariant rather than as luck: *every* plane this profile can ever be
   assigned contains both chain endpoints — the default `start–mid–end` plane, the
   rescued `start–v–end` plane, and the weld plane through `v`, `B_0`, `B_1`
   (§8.3.0.3) — so the whole chord lies in it and a point already in the plane
   projects to itself. (The terminal snap's `v_term–start–end` plane completes that
   list on paper but is **unreachable** for a zero-axis profile: the snap's
   precondition 2 needs `n_s = normalise(d_s × projection_dir)` non-degenerate, and
   here `v_term − start` is parallel to `edge_dir` by construction, so `n_s`
   vanishes and the snap declines.) Before any override the question does not even
   arise: `mid_plane_normal` is zero, so the ray/plane solve has no plane to meet
   and hands back the raw point unchanged.

   > **The invariant is geometric; the arithmetic that implements it is a `0/0`, and
   > it is a `0/0` at exactly this fixture.** Say what your `intersect_line_plane`
   > returns when the ray is **parallel to the plane**, and say it before you rely on
   > the no-op. *After* the weld override this profile carries a well-formed plane
   > normal and still projects along `projection_dir = edge_dir` — and `edge_dir`
   > **lies in the weld plane**, because both `v` and the on-line boundvert are on
   > `E`'s line and both are in plane(`v`, `B_0`, `B_1`). The solve spelled at "The
   > mid-plane and the final projection" then has a zero **denominator**
   > (`dot(projection_dir, plane_normal) = 0`) *and*, because the raw point is
   > already in the plane, a zero **numerator**. Written literally that is `NaN`, on
   > every interior vert of the configuration this subsection exists for. The
   > requirement is a **landing point, not a control-flow shape**: *when the ray
   > direction is parallel to the plane, the sample must end up at the raw input
   > point, unmoved*. How you spell that is free — an `intersect_line_plane` that
   > returns the input point itself, or one that reports "no intersection" and
   > leaves the caller to keep the raw point, reach the same place and neither is a
   > divergence. What is **not** free is dividing anyway (that is the `NaN`), or
   > special-casing only the *zero-`projection_dir`* arm (which this subsection pins
   > separately, above). The two degenerate arms are different — no direction to
   > cast along, versus a direction that never leaves the plane — and the sample
   > must land on the raw point in both.

   One further knock-on: the CUTOFF **height** (§8.3.3) is read off the cell's `(0,0)`
   and `(1,1)` corners, so a profile with no cell has no height. It keeps its default.
   This is inert at the site where the case actually arises — a two-boundvert weld
   takes no fill under either method (§8.3.0.3) — but an implementation that computes
   the height unconditionally will divide by a frame that does not exist.

<a id="ulp-ladder"></a>

> **The exact-zero clause (1) is a genuine ULP-scale discontinuity, and it is the
> reference's, not the implementor's.** When the coincidence is *exact* the builder
> declines and the chord is subdivided evenly, at `k / segments`. When it is off by
> even a single ulp the builder **succeeds**, with one near-zero column; the map then
> collapses onto the *same chord* but parameterised by the cross-section's own
> spacing rather than evenly — a different set of points on the same segment. And
> there is a **third** outcome that is not a straight chord at all. Three rungs, and
> it is worth being precise about what selects them, because the obvious guess is
> wrong.
>
> **What does *not* select them: the size of the miss against a length floor.** Call
> the miss `‖mid − B_on‖`, where `B_on` is the endpoint `mid` is supposed to coincide
> with. It is tempting to ladder on that length against §7.6.2's global `normalise`
> floor, and the ladder collapses if you do: that floor is `DIRECTION_FLOOR_SQ =
> 1e-35` (§4.1), a length of `3.2e-18`, and §4.1 is explicit that reaching it means
> *the two endpoints are the same `f32` point*. At the fixtures in play — coordinates
> of order `0.25` — the smallest **non-zero** `f32` difference is already about
> `3e-8`, ten orders of magnitude above it. So "`0 < miss < floor`" is an **empty
> band**: any miss that is not exactly zero normalises to a genuine unit vector, and
> the `60°` reading of the zero axis never arises on a near miss at all.
>
> **What does select them.** Two independent facts, one exact and one angular:
>
> - `mid` is constrained to `E`'s line, and `B_on` lies on `E`'s line (that is what
>   creates this configuration in the first place — see *"When it arises"* above).
>   So the short axis, when it is non-zero, points **along `E`'s direction**, not
>   along the chord. Its normalisation is `± edge_dir`, exactly.
> - The other axis is the chord, `mid − start ≈ end − start` (or its mirror). So the
>   rescue's entry predicate, evaluated on this cell, is asking a purely geometric
>   question: **is the chord within `EPS_ANG = 2°` of `E`'s direction?**
>
> The ladder therefore reads:
>
> ```text
>   (1) miss == 0 exactly
>       → the short axis IS the zero vector → normalise gives zero → 60° → no rescue
>       → builder clause (1) declines → EVEN chord, k / segments
>
>   (2) miss != 0  AND  chord more than EPS_ANG off E's direction
>       → short axis normalises to ±edge_dir; the entry angle is the chord-vs-E
>         angle, which is OUTSIDE the band → no rescue
>       → clause (1) does not fire (the axis is not exactly zero) → the frame is
>         BUILT, with one near-zero column → near-degenerate cell → the SAME chord,
>         at the cross-section's own spacing (mirror below)
>
>   (3) miss != 0  AND  chord itself within EPS_ANG of E's direction
>       → the entry angle is inside the band → the RESCUE FIRES → tier 1 puts the
>         bulge at `v` → an ordinary tier-1 CURVE (or, if the apex `start`–`v`–`end`
>         is itself inside the band, tier 3's collapse to the even chord)
> ```
>
> **Rung 2's chord has two mirrors, and which one you get is not a detail.** The cell
> map is `origin + u · a_axis + v · b_axis` with `origin = start + end − mid`, so
> whichever column vanishes decides which endpoint the surviving parameterisation
> runs *from*:
>
> ```text
>   mid coincides with `end`   → b_axis ≈ 0, origin ≈ start
>                              → sample_k = start + x_k · (end − start)
>
>   mid coincides with `start` → a_axis ≈ 0, origin ≈ end
>                              → sample_k = end   + y_k · (start − end)
> ```
>
> with `(x_k, y_k)` the cross-section's own cell coordinates (`(sin θ_k, cos θ_k)`
> for the circular default). These are **different points at every interior index and
> every `segments ≥ 2`** — mirror images of each other through the chord's midpoint,
> since `x_k + y_k ≠ 1` off the endpoints. At `segments = 2` they sit at chord
> fractions `0.7071` and `0.2929`, either side of rung 1's `0.5`; at `segments = 3`
> the two interior fractions are `(0.5, 0.8660)` against `(0.1340, 0.5)`. Which
> mirror applies follows from the anchor assignment (`start = B_k`, `end = B_(k+1)`
> in the ring order §7.6.1 fixes) and is therefore not free: get it backwards and
> every rung-2 sample lands on the wrong side of the chord. §8.3.0.3's discrimination
> table row 4 is the worked instance — it is the `mid = end` mirror,
> `B_0 + x_k · (B_1 − B_0)`.
>
> **Rung 3 is the one that does not look like a perturbation of the others.** The
> profile leaves the zero-axis case entirely and behaves like any other near-collinear
> cell. At a weld that means **both** profiles carry the same tier-1 curve about `v`
> and the merge emits one arc — the same point §8.3.0.3's discrimination table lists
> as row 3 among the *wrong* readings. It is a wrong reading of a weld whose chord is
> clear of the band, and simultaneously the reference's own answer where the chord is
> inside it. The two are told apart **by the chord's angle to `E`**, which is a
> property of the fixture, not by anything invisible.
>
> **Measured (the sliver family, `Fixture::sliver_tee_junction`).** Sweeping the
> sliver angle `δ` on that family moves the chord-vs-`E` angle continuously — it is
> `≈ atan(δ/3 rad)` in the small-`δ` limit, and the exact closed form
> `atan(1 / (1/sin δ + cot(δ/2)))` crosses `2°` at **`δ = 6.0024°`**. The reference's
> behaviour flips there, sharply:
>
> | `δ` | chord-vs-`E` | rung available besides (1) | emitted welded chain |
> |---|---|---|---|
> | `2.50°` … `3.75°` | `0.83°` … `1.25°` | 3 (rescue), then tier-3 collapse (apex inside the band) | the **even chord** — and rung 1 emits it too, so the rung is invisible |
> | `4.00°` … `6.00°` | `1.33°` … `1.9992°` | 3 (rescue), tier 1 survives (apex outside) | the **tier-1 arc about `v`**, matched exactly — or, at a rung-1 station, that arc merged with the even chord |
> | `6.01°` … `12.00°` | `2.0025°` … `3.99°` | 2 (near-degenerate cell) | midpoint of the arc and the **`x_k` chord** — or, at a rung-1 station, of the arc and the even chord |
>
> Measured at `offset ∈ {0.0025, 0.005}` and `segments ∈ {2, 3}`, stepping `δ` by
> `0.01°` across the crossing: the last arc station is `δ = 6.000°`
> (chord-vs-`E` `1.9992°`) and the first rung-2 station is `δ = 6.010°`
> (chord-vs-`E` `2.0025°`), identically at every `offset` and every `segments`. The
> rung-2 ↔ rung-3 boundary is therefore **geometrically determined** and lands
> exactly on `EPS_ANG`, and the mirror the ladder does *not* predict here
> (`end + y_k · (start − end)`) is never observed at any station.
>
> **Rung 1 is the lottery, and only rung 1.** Whether the solve reproduces `B_on`
> bit-for-bit is not a geometric property, and it flips with perturbations that have
> no bearing on any angle in the construction: uniformly scaling one folded-tee
> fixture by `1.0000, 1.0001, …, 1.0023` flips it back and forth, roughly evenly
> split, and so does a `0.05°` sweep of the branch spoke's angle. It shows up in the
> sliver sweep the same way — rung-1 stations interleave throughout both regimes
> (`δ = 4.75°`, `5.25°`, `5.93°`, `5.95°`, `5.98°` inside; `6.05°`, `8.25°`, `8.50°`,
> `10.00°` outside) — but it never crosses the rung-2/rung-3 line, only substitutes
> for whichever of the two the chord angle has made available. Both branches are
> *stable within a run* and consistent across every `segments` of that run.
>
> **This is a conditioning story, not a tolerance one.** Nothing here is decided by
> comparing a length against a floor. The chord-vs-`E` angle decides which *branch*
> the geometry is in; within a branch, whether the solve lands exactly is decided by
> how well-conditioned the near-parallel meet is (see the `mid` bullet's second
> blockquote above: the divisor is the squared cross-product magnitude of the two
> lines' directions, and it shrinks as they close on parallel). Do not re-import a
> floor comparison to explain it.
>
> **The guidance is therefore to implement all three clauses literally and change
> nothing.** Written literally the three rungs are the *same code*: an implementation
> whose own nearest-point solve lands exactly takes clause (1), one whose solve lands
> a hair away with a clear chord builds the near-degenerate frame, and one whose
> chord is inside the band enters the rescue — the code is capable of all three
> answers, and two of the three it will reach for the *same* geometric reason the
> reference does. What it cannot do is *choose* the reference's answer on rung 1's
> coin-flip, and "improving" clause (1) into a tolerance forecloses a rung
> permanently. Treat a divergence confined to the rung-1 flip, whose sample is on the
> chord in both readings, the way §8.5.5.5(f.6.2) treats the deep-concave conditioning
> band: a documented and bounded non-bit-matchable case, not a defect to be chased. A
> divergence on the **rung-2 / rung-3** boundary is *not* in that class — it is a real
> bug, because that boundary is `EPS_ANG` on a measurable angle. The canonical
> axis-aligned fixtures below all land on clause (1).

*Worked check (three two-beveled-edge junctions, `offset = 0.25`, `profile = 0.5`,
EDGE + ADJ).* Each fixture is a "folded tee": junction `v = (0, 0, 0)`, a beveled
spoke running to `(−1, 0, 0)`, an **unbeveled** collinear leg running to `(1, 0, 0)`,
a beveled branch running to `B`, and a pentagon folded down over `y ≤ 0` so the
leg-side sector spans two non-coplanar faces (that fold is what makes the sector
§7.6.2 case 3 and puts its boundvert on the beveled spoke's line). The ring is two
boundverts; the weld of §8.3.0.3 applies; `w_t` is the welded chain's `t`-th interior
vert.

| branch `B` | `B_0` | `B_1` | `segments` | `w_t` |
|---|---|---|---|---|
| `(0, 1, 0)` | `(−0.25, 0.25, 0)` | `(0.25, 0, 0)` | 2 | `(0, 0.09911, 0)` |
| `(0, 1, 0)` | " | " | 3 | `(−0.08742, 0.14583, 0)`, `(0.08742, 0.05841, 0)` |
| `(1, 1, 0)` | `(−0.10355, 0.25, 0)` | `(0.35355, 0, 0)` | 2 | `(0.09911, 0.09911, 0)` |
| `(1, 1, 0)` | " | " | 3 | `(0.02220, 0.14583, 0)`, `(0.18204, 0.05841, 0)` |
| `(1, 4, 0)` | `(−0.19519, 0.25, 0)` | `(0.25769, 0, 0)` | 2 | `(0.02478, 0.09911, 0)` |
| `(1, 4, 0)` | " | " | 3 | `(−0.05365, 0.14583, 0)`, `(0.10471, 0.05841, 0)` |

[![The two paths from B_0 to B_1 pass through chord_1 and arc_1. The welded chain passes through w_1 halfway between those samples.](../../assets/illustrations/bevel-folded-tee-light.webp)](../../assets/illustrations/bevel-folded-tee-light.webp)

*The first row uses two segments. Before the weld, the spoke supplies
`chord_1` on the straight path and the branch supplies `arc_1` below it.
After the weld, both strips share one chain through the midpoint
`w_1` at `(0, 0.09911, 0)`.*

<details markdown>
<summary>Text diagram</summary>

Every one of those nine welded interior verts is reproduced, to the last digit shown,
by

```text
   w_t = ½ · ( arc_t + chord_t )
   arc_t   = v + (1 − x_t)·(B_0 − v) + (1 − y_t)·(B_1 − v)     // the branch's
                                                               // TIER-1 cell
   chord_t = lerp(B_0, B_1, t / segments)                      // the spoke's
                                                               // ZERO-AXIS cell
```

with `(x_t, y_t) = (sin θ_t, cos θ_t)`, `θ_t = t · 90° / segments` — the circular
default's spacing (§8.3.6).

</details>

Read the two halves: the **branch**'s cell is the
ordinary tier-1 rescue (its `mid` lands on the chord line strictly *between* the
endpoints, so the two axes come out exactly anti-parallel, the rescue fires, and `v`
becomes the bulge point); the **spoke**'s cell is the zero-axis case of this
subsection (its `mid` lands *on* `B_1`, so the rescue does not fire and the frame
builder declines); and §8.3.0.3's weld merges the two by plain midpoint.

The `segments = 3` rows are the sharp ones. Their two samples fit **no single
quarter-arc** about any apex whatever: solving `w = M + a·(B_0 − M) + b·(B_1 − M)` for
a common `M` from the folded tee's pair gives `M = (0.01117, 0.05692, 0)` from `w_1`
and `M = (−0.01117, 0.06807, 0)` from `w_2`. A one-arc spelling cannot produce that,
and a rule fitted only to `segments = 2` — where a symmetric cross-section makes the
two halves collinear with each other — would not notice. The `(1, 1, 0)` and
`(1, 4, 0)` branches carry the same check onto junctions whose two boundverts are at
different distances from `v` and whose chord is not perpendicular to either spoke.

<a id="tier2-start-anchored"></a>

**Tier 2's meet is start-anchored — and that makes the whole cell chiral.** The two
lines tier 2 builds are lines in space, not coplanar rays: in general they do not
cross, and a closest-approach solve returns *two* feet, one on each. The rule here is
**take the point on the first line**, and the first line is the one anchored at the
profile's own `start`, directed along `E`'s **disk-predecessor**. When the two lines
happen to cross, both feet coincide and the designation is moot; when they are skew —
the general case at a non-planar junction — the choice moves `mid` by the full skew
separation, which is not a small number (§8.9.4.1 measures `0.089` world units at a
junction whose bevel `offset` is `0.015`).

> **Which "first-line rule" this is, and which it is not.** §7.5.1's terminal leg meet
> takes the first line unconditionally, and *that* is the site this one matches; it is
> also the one the per-site roll-up in §7.5.1 records as oracle-pinned. **§7.6.2's
> junction meet is not the same shape** and should not be cited as precedent here: its
> *primary* branch computes a provisional **midpoint** and then face-drops it, and only
> the no-face-drop branch takes the first line. Tier 2 has **no face-drop analogue** —
> there is no candidate face to project onto and no in-wedge test — so it always takes
> the first foot, and the midpoint the §7.6.2 branch would produce is exactly the answer
> that fails to reproduce the reference (see the box below). Read the per-site roll-up
> in §7.5.1 ("Where the closest-points *midpoint* is genuinely the rule") rather than
> generalising from any single neighbour.

**Pin the ring's rotational sense before implementing this.** "The first line" is only
well-defined once "predecessor" is, and the guide already fixes that globally: the disk
walk runs in the sense §7.6.2's *"The sense of the disk walk"* note defines, and the
boundvert ring `B_0, B_1, …` is enumerated in that same sense (§7.6.1 — `B_k` sits on
`g_k`'s forward side; the underlying disk cycle itself is
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §4.2's). Two derived facts
follow, and both are needed verbatim:

- **`start` is the ring boundvert on `E`'s disk-*predecessor* side** — the sector meet
  between `E.prev_edge_in_disk` and `E` — and `end` is the one on its disk-successor
  side. In the §8.2.2.1 indexing where the chain across `g_(k+1)` runs `start = B_k` →
  `end = B_(k+1)`, that is just `B_k` being on `g_k`'s forward side.
- **`prev_edge_in_disk` is taken in the *same* sense as the ring enumeration.** They are
  one walk, not two independent conventions. Get them consistent-but-reversed and every
  `mid` comes out as its mirror partner's — a defect that is invisible on any
  mirror-symmetric fixture's *ring* and shows up only in the emitted vertices.

The consequence is worth stating on its own, because it looks like a bug and is not:

> **A mirror-symmetric junction does not produce a mirror-symmetric profile frame
> once tier 2 fires on skew lines.** The boundvert ring is enumerated in one
> rotational sense around the junction (the one pinned just above), and every profile
> runs from *its own* boundvert (`start`) to the next one (`end`). A reflection reverses
> that rotational sense, so it **swaps** which of a sector's two boundverts is `start`.
> The two reflected profiles therefore build the *same* pair of skew lines but anchor on
> **different members** of it, and pick the two different feet. Reflect one and you
> get the other's *second* foot, not its `mid`.
>
> This is directly observable: on a mirror-symmetric fixture with a mirror-symmetric
> beveled-edge set, the boundvert ring comes out exactly mirror-symmetric while the
> emitted vertex set does **not** (§8.9.4.1 is the worked case: `9` of `33` verts at
> `segments = 3`, `5` of `21` at `segments = 2`).
> The temptation on seeing that is to "restore" symmetry by symmetrising the meet —
> taking the midpoint of the two feet, or the second line's foot. Both are
> mirror-symmetric by construction and **neither reproduces the reference**. The
> asymmetry is the rule, not a defect in it.

When a rescue *succeeds*, the frame is rebuilt from the new `mid` — `a_axis`,
`b_axis`, `origin` and `mid_plane_normal` all recomputed by the formulas above —
and one more thing changes: the **projection direction is switched from the edge
direction to the plane normal itself** (`projection_dir := mid_plane_normal`), so the
samples drop orthogonally into the rescued plane instead of being cast along `E`.
The plane's **anchor stays `start`**. (The tempting alternative — anchoring the
rescued plane at `v` — is *not* what happens; only the normal and the projection
direction change.) This is the split that makes `projection_dir` worth naming separately:
after a rescue `projection_dir ≠ edge_dir`, and every later test phrased against "the
projection direction" — the terminal snap below, the weld override's gate
(§8.3.0.3) — means `projection_dir`.

A **collapse** (tier 3) goes further: the chord profile has *no* projection setup at
all. `plane_point`, `mid_plane_normal` and `projection_dir` are all **zeroed**.

<a id="zero-projection-dir-signature"></a>

> **"`projection_dir` is zero" is the signature of a profile with *no projection to
> cast* — not of a collapsed one.** The two downstream overrides (the terminal snap
> below, and §8.3.0.3's weld gate) key on the zero, and keying on the zero is
> **right**; what is wrong is reading the zero *back* as "this profile collapsed".
> The implication runs one way only. Tier 3 is the collapse producer, but it is not
> the only producer, and the guide names three:
>
> - **Tier-3 collapse** (this subsection). The zero travels bundled with the linear
>   flag, a chord-midpoint `mid`, and the even straight subdivision.
> - **An inner- or outer-`ARC` miter's arc-start record** (§8.9.5, and
>   [§8.9.5.4(a)](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) for the derivation). Its whole projection
>   setup is cleared at construction, and it is **not** flagged linear — it carries
>   the circle exponent (row 3 of the [record exponent field](#profile-exponent-field)
>   table).
> - **A vertex-mode cap sector's chain** (§8.11.2(b)). Likewise not linear, and its
>   cell map is used in full; only the projection *step* is absent.
>
> So write the gates as "if there is no projection direction to cast along", never
> as "if collapsed". Both spellings agree on tier 3; only the first one routes an
> arc start or a vertex-mode cap correctly — and for those two the immediate return
> is the *right* answer, since there is genuinely no ray to re-plane. §8.11.2(b)
> works the vertex-mode case through and states the same warning from its own side.
> The *inverse* mis-reading is also live and is a separate trap: a profile can be
> undeniably degenerate and still carry a **non**-zero `projection_dir` — the
> zero-cell-axis case of ["The other degeneracy"](#zero-cell-axis) above keeps
> `projection_dir = edge_dir` throughout.

**The terminal-far-end plane override (`mid_plane_normal` snap).** The default
`mid_plane_normal` above — the normal of the `start–mid–end` triangle — is the
right plane at a *junction* beveled edge, but it is **wrong at a terminal far
end** (the un-beveled endpoint of an edge whose other end is the junction, §7.5 /
§8.3.0.1). There the beveled edge `E` tilts up out of the terminal vertex's rim,
so its `mid` (the on-edge foot, which sits partway up `E`) lifts the `start–mid–
end` plane out of the rim — and the projected samples float off the surface with
it. A terminal whose disk has **three or more edges** (one beveled edge plus two
or more legs) therefore **replaces** `mid_plane_normal` with the normal of the
triangle formed by the **terminal vertex `v_term` itself and the two chain
endpoints**:

```text
   mid_plane_normal := normalize( normalize(v_term − start) × normalize(v_term − end) )
```

(anchored, as before, at `plane_point = start`). Because `v_term` and both chain
endpoints lie in — or very near — the plane of the terminal's un-beveled legs, this
snaps the whole far-end cross-section flat into that rim plane, which is the surface
the strip has to blend into; the default mid-plane instead floats it off. This is the
terminal analogue of the junction's edge-span sector normal (§7.6.2 case 1): both
replace a face-derived plane that a non-planar corner tilts with a plane pinned to
the corner's own frame.

**The snap's three preconditions** — and note that *none* of them is "is the normal
parallel to `edge_dir`":

1. **A profile with no projection to cast is skipped outright.** If the profile's
   `projection_dir` is zero — the tier-3 chord above being the commonest but *not*
   the only way to arrive in that state
   ([the signature box](#zero-projection-dir-signature)) — the snap **returns
   immediately, changing nothing** — not even the stickiness mark of (3). There is
   no projection to re-plane. This is the same precondition the weld override's
   all-or-nothing gate rests on (§8.3.0.3), and for the same reason.
2. **The candidate plane must be well-formed *and must not contain the profile's
   own projection direction*.** The second half is the part that is easy to state
   wrongly. The referent is **`projection_dir`, not `edge_dir`** — for a *rescued* profile
   those differ (`projection_dir` is then the rescued plane's normal), and it is `projection_dir`
   the samples are cast along. The reason the test exists is geometric: if `projection_dir`
   lay *in* the candidate plane, the projection rays would run parallel to the very
   plane they are supposed to meet, and the projection would be ill-defined. It is
   checked against **both** triangle legs independently:

   ```text
      d_s     = normalize(v_term − start)          d_e  = normalize(v_term − end)
      n_cand  = normalize(d_s × d_e)               // the candidate plane's normal
      n_s     = normalize(d_s × projection_dir)
      n_e     = normalize(d_e × projection_dir)

      apply the snap  iff  n_cand, n_s and n_e are all non-degenerate  (each cross
                           product has length > ε before normalising — this is what
                           rules out collinear v_term/start/end)
                      and  |dot(n_cand, n_s)| < 1 − ε
                      and  |dot(n_cand, n_e)| < 1 − ε
   ```

   `|dot(n_cand, n_s)| ≈ 1` says the candidate plane and the plane spanned by
   `(d_s, projection_dir)` coincide — i.e. `projection_dir` lies in the candidate plane. Either
   test failing keeps the default mid-plane.
3. **The snap is sticky, and stickiness is *not* conditional on (2) passing.**
   Any profile the snap was *attempted* on — i.e. any profile that got past (1) —
   is marked as carrying **custom parameters**, whether or not its normal was
   actually replaced. That mark is what makes the snap survive the recompute
   described next; an implementation that snaps the plane but omits the mark will
   see the recompute silently restore the default mid-plane and undo the snap — the
   samples float back off the rim, with nothing in the topology to show for it.

**The recompute, and why any override needs a mark — derive → override → mark, per
site.** Frame derivation (`start`/`end`/`mid` + rescue, the cell axes, `plane_point`,
`mid_plane_normal`, `projection_dir`) is a **pure function of the boundvert** and can
be run at any time, as often as you like. That is what makes the following three-beat
discipline work, and getting the beats in the wrong order is a silent-misplacement
bug:

1. **Derive, at the override site.** An override *reads* frame fields — the terminal
   snap reads `projection_dir` and both chain endpoints; the weld override (§8.3.0.3)
   reads both profiles' `projection_dir_k` for its all-or-nothing gate, plus both
   anchors. So the site must **derive the affected profile's frame from scratch first,
   right there**, immediately before overriding. The terminal snap derives the
   terminal's single beveled boundvert's frame (it fires only at disk valence ≥ 3);
   the weld override derives **both** welded profiles' frames back-to-back, at the
   moment the weld pair is identified during the vmesh build.
2. **Override.** Replace the normal (only the normal — §8.3.0.3), having just
   computed the frame the gates are tested against.
3. **Mark.** Set the boundvert's **custom-parameters** flag, unconditionally, once
   past the site's zero-`projection_dir` guard.

Then, after *all* boundary building is finished, a **single blanket pass over every
boundvert of the vertex** finalises the profiles. The pass is a catch-all: for each
boundvert it derives the frame from scratch **unless the boundvert is marked**, then
samples the chain through whatever frame is now in place.

```rust
for boundvert in vertex.boundverts_in_ring_order() {
    if !boundvert.profile.has_custom_params {
        derive_profile_frame(&mut boundvert.profile);   // §8.2.2.1, rescue included
    }
    sample_profile_chain(&mut boundvert.profile);       // §8.3.6 spacing
}
```

Two consequences an implementor must carry:

- **An override that skips beat 1 does nothing at all.** With no frame derived yet,
  `projection_dir` is still zero, the zero-`projection_dir` guard fires, and both
  overrides return immediately — the terminal snap changing nothing, the weld
  override not even setting its mark. The blanket pass then derives the *default*
  frame and the samples land in the wrong plane, with nothing in the topology to show
  for it.
- **An override that skips beat 3 is a no-op with extra steps.** The mark is the only
  thing standing between an override and its own erasure by the blanket pass; the
  symptom is, again, purely positional.

A corollary worth naming, because it is what makes §8.3.0.3's gate well-posed: the
**degenerate-`mid` rescue runs for the two welded profiles at the weld site**, as part
of beat 1. So by the time the weld override tests `projection_dir_k`, that field is
already in its final tri-state — the edge direction (no rescue), the rescued plane's
normal (rescue succeeded), or **zero** (tier-3 collapse) — which is exactly the
distinction the weld's all-or-nothing gate keys on.

*Worked check (the single-face reflex fixture's terminal far ends, `offset = 0.2`,
`segments = 2`).* At the un-beveled end `v_term = (1, 1, 0)` of a beveled apex edge,
the two chain endpoints (`start`, `end`) slide onto the terminal's two rim legs and
land at `(0.88761, 0.71902, 0)` and `(0.80388, 1.07845, 0)` — both at `z = 0`. The
on-edge `mid` sits up the tilted edge at `(0.91483, 0.91483, 0.08517)`, so the
**default** `start–mid–end` mid-plane projects the single interior sample to
`(0.87436, 0.90540, 0.03528)` — lifted `~0.035` off the rim. Snapping
`mid_plane_normal` to the `v_term–start–end` triangle (here `(0, 0, ±1)`, the rim
plane) instead lands that sample flat at `(0.90964, 0.94068, 0)`, and the
symmetric far end over the apex's third edge lands at `(0, 1.35435, 0)` — matching
the oracle's flat-on-rim placement exactly.

With this frame the whole chain is placeable: endpoints from [P], each interior
sample `k` from its cell coordinate `(u_k, v_k)` (the [S] even-chord spacing,
§8.6.4; §8.3.6 for the circular default, where it coincides with even angle)
run through `cell_to_3d` and the projection. The cutoff fill (§8.3) consumes the
resulting 3-D chain verts directly, and the cutoff height (§8.3.3) is read off
the same cell corners.

**When this cell is bypassed entirely — the tri-corner cap.** Everything above
governs a boundvert whose sector cross-section is built *from its own beveled
edge*. But at a **3-boundvert junction that passes the §8.5.1 tri-corner gate**,
the cap is not assembled from per-boundvert profile cells at all: the cube-corner
construction (§8.5.1) places **every** cap vert by the fixed unit-cube map on
`(B_0, B_1, B_2, v)` and the superellipsoid snap (§8.5.5.3), overriding whatever
these cells would have produced. This matters for the *reflex-flank* case
specifically. When a junction's boundvert ring carries a reflex sector that
absorbs a folded leg **yet still clears the §8.5.1 dihedral band** (the §7.6.6
valence-4 fixture), the two cross-sections flanking that sector are **not** framed
by this subsection's cells — so an implementation that reaches for a special
"folded-flank shared cross-section plane" here is solving the wrong problem. Their
two rim samples do come out sharing `(y, z)` and differing only in world-`x`, but
that is the **signature of the cube-corner map** (they are the images of the unit
arcs `‖(0,1,1)‖` and `‖(1,0,1)‖` under one affine map), not of any shared profile
plane. The fix for that class lives in the **routing** (§7.6.6 / §8.5.1: send the
junction to the cube-corner cap), not in a new frame rule here. The per-edge cell
of this subsection remains correct for every boundvert whose cap is filled by the
strip / cutoff / general-grid path.

## 8.2.2.1.1 The [V-ADJ] boundary resample — the emitted chain is not the raw profile

The placement above — interior sample `k` at the cell coordinate `(u_k, v_k)`
mapped through `cell_to_3d` — is the **raw** profile chain. It is the position the
**[V-ADJ] adjacency fill** (§8.5.5) wants at its *coarse* control resolution, and
it is **not**, in general, the position the fill **emits**. For the round-over
vmesh the boundary is not frozen at the raw samples of the target resolution: the
adjacency fill reaches its final `segments` by starting from a 2-segment control
cage, **doubling** it one cubic-subdivision step at a time until it is at least
`segments` wide, and, if that overshoots, **resampling back down** to `segments`.
Each subdivision step re-pins the boundary ring to the *exact* profile samples at
the finer (doubled) resolution; the down-resample then reads each target sample
back off that finer polyline **by chord fraction**, not by cell angle.

**Read that last clause at its stated scope.** "Off the finer polyline" is the
`j*_rim = 0` specialisation — the ordinary case, and the one every worked example
in this subsection sits in — of §8.5.5.5(d)'s two-axis read. When the *previous*
chain's source table **saturates**, the chain's first `⌊segments/2⌋` interior rim
samples come off an interior row of the relaxed net instead and are not on the
source polyline at all. Step 3's [scope note](#step3-is-a-specialisation) states
the split and the condition; nothing else in this subsection changes under it.

**The gate is two-part.** Both parts must hold for an emitted sample to differ
from its raw value, and the *first* part is about `segments` alone — cell geometry
has nothing to say about it:

- **(i) Does a down-resample run at all?** The part **both** fills share is the
  *ceiling*:
  ```text
  N = next power of two ≥ segments          // both fills
  ```
  The fills differ in one place only — whether there is additionally a **floor** of
  `4` — and the difference bites at exactly one segment count:
  - **General cap:** its coarse net is always `segments = 2` and it **always doubles
    at least once** before testing (§8.5.5.5(d)'s blockquote — which scopes itself
    to the general fill and to nothing else). So the general fill, and *only* the
    general fill, carries the floor: `N = next pow2 ≥ max(4, segments)`, i.e.
    `N = 4` even when `segments = 2`, and the seg-2 general cap therefore *does*
    resample (4 → 2). The floor is a **general-fill fact**, not a shared one.
  - **Tri-corner cap:** it does **not** inherit that "always doubles once" rule; it
    reaches its target by **§8.5.5.1 / §8.5.5.2** — `r = ⌈log₂(target / 2)⌉`
    doubling rounds, i.e. "refine to the nearest power of two **at or above** the
    target, then resample down". That is the bare ceiling with **no** floor. At
    `segments = 2` it rounds to `r = 0`: the seg-2 control grid **is** the final
    grid (§8.5.2, §8.5.5.5(d)'s blockquote), so **neither the doubling nor the
    down-resample stage runs at all** — only step 4's snap, which runs
    unconditionally. For every `segments ≥ 3` the ceiling already delivers `N ≥ 4`
    unaided, so the floor would be inert there anyway: at `segments = 3` the
    tri-corner cap does materialise `N = 4` and does resample, and the oracle
    resamples the cube corner at `segments = 3` from exactly that `N = 4` polyline.

  **Why writing `max(4, ·)` on both fills is nevertheless harmless — and why you
  must not "unify" the two by deleting the general fill's forced first doubling.**
  The `4` floor is only ever load-bearing at `segments = 2`, and at `segments = 2`
  the tri-corner cap is *unobservably* indifferent to it in its **canonical
  symmetric form**: the equal-offset, right-angled octant sub-case of the §8.5.1
  trigger (three boundverts, symmetric sectors) **forces a symmetric cell**, and
  gate part (ii)'s `segments = 2` corollary says a symmetric cell's single interior
  sample has chord fraction `0.5` on both polylines — so the 4 → 2 resample the
  floor would invent is the **identity**, and the snap that follows lands on the
  same curve point either way. Both readings emit the same vertex. (An **oblique**
  or **reflex-sector** corner admitted by §8.5.1's looser dihedral band does *not*
  force a symmetric cell, but it is capped by the cube-corner map + superellipsoid
  snap of §8.5.1/§8.5.5.3 — its rim samples ride the same unit-octant arcs, not
  this resample argument, so the floor stays inert there for the same net reason:
  the emitted rim is the snapped superellipsoid point regardless.) The *converse* edit is a real bug: an implementor who instead deletes
  the general fill's "always doubles once" rule so that one formula (`N = next
  pow2 ≥ segments`, no floor) fits both fills will **break the general fill's
  `segments = 2` apex** — that forced round is precisely what relaxes the
  fullness-seeded centre off its seed (§8.5.5.5(d), the inner-miter apex of
  §8.9.5). Keep the two round-count rules distinct; only their *emitted rim*
  coincides.

  With that settled, a down-resample runs exactly when `N ≠ segments` — i.e. when
  `segments` is **not a power of two** (`3, 5, 6, 7, 9, …`), and, **on the general
  fill only**, when `segments == 2` (source `4`; the tri-corner cap at
  `segments = 2` resamples nothing, to the same effect). It does **not** run for
  `segments ∈ {4, 8, 16, …}` on either fill: there the doubling lands on the target
  exactly and the emitted chain **is** the raw chain. (Step 4's grid-level snap
  still *runs* on the tri-corner cap there — it is merely the identity on the rim,
  because a raw power-of-two sample is already on the curve. It is not skipped; see
  step 1.)
- **(ii) Given it runs, does it move anything?** Three conditions must hold
  together for the resample to be the identity at a target index `k`, and the
  **third is on a different chain from the other two** — an implementor coding the
  gate from the first two alone gets a rule that is right on every well-conditioned
  ring and wrong in the one regime this guide devotes a subsection to. The raw
  sample `T_k` must (1) *lie on the source polyline* and (2) *carry the same chord
  fraction* on the source polyline as it does on the target polyline — and (3) the
  **previous** chain's source table must not saturate, i.e. `j*_rim = 0`
  ([`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate)). When (3) fails, the emitted sample
  differs from the raw one for the first `⌊segments/2⌋` interior indices *even
  though* (1) and (2) hold, because the row being read is not the source polyline
  at all. Everything in the rest of this part is about (1) and (2). Because `N` is
  a power of two, a non-power-of-two
  `segments` never divides `N`, so at `segments = 3, 5, 6, 7, …` the raw interior
  samples are generically **not even vertices of the source polyline** — they sit
  on the profile curve *between* source vertices, off its chords. **Those chains
  move regardless of cell symmetry.** The only structural exemption is a
  mirror-symmetric cell's on-bisector central sample at **even** `segments` (chord
  fraction `0.5` on both polylines, and a source vertex whenever `segments | N`),
  which is pinned by symmetry alone.

Two corollaries an implementor must not get backwards:

- **At `segments == 2`, and only there, cell symmetry alone decides.** The target
  polyline is `[start, S(45°), end]`, whose single interior sample **is** the
  source vertex `Q_2`, so the resample is the identity iff the naive sample's chord
  fraction is `0.5` — iff the cell's two legs `|mid − start|` and `|mid − end|` are
  equal (a **symmetric** cell). A **skewed** cell (unequal legs) is displaced.
- **At non-power-of-two `segments` the resample moves the interior samples of
  *every* chain — symmetric cells included.** "Symmetric ⇒ exact" is a
  `segments = 2` fact, not a general one. The `segments = 3` congruent
  three-edge fan of §8.9.5.1 has a perfectly **symmetric** arc cell
  (`|mid − B_1| = |mid − B_3| = 0.92676`) and its emitted interior samples still
  land ≈1900 quanta off the raw ones.

The historically load-bearing **skewed**-cell case is the **outer-miter
arc-flanking cross-section** (§8.9.2 / §8.9.2.2): the cross-section of a reflex
sector's flanking beveled edge runs from a plain shoulder meet (`start`) to the
sector's **inward-repositioned arc-start boundvert** `B_1` (`end`). The reposition
(§8.9.2) slides `B_1` along the beveled edge *toward* the junction, so the
`end`-side leg `|mid − end|` is shorter than the offset-length `start`-side leg
`|mid − start|`. That inequality is what makes the chord fraction of the 45°
sample differ from `0.5`, so even at `segments = 2` the resample shifts the sample
off the naive 45° point — by a fraction of a degree of arc, but well past the
isomorphism quantum (§8.5.5.7). Placing the sample at the raw 45° cell point
(correct for a *symmetric* strip at `segments = 2`, and **only** there) is the
mistake this subsection corrects.

**The rule (general `segments`).** Given the cell of §8.2.2.1 — `start`, `end`,
the on-edge `mid` (the closest-approach foot on `E` of §8.2.2.1), the
`mid_plane_normal`, and the projection direction `projection_dir` (§8.2.2.1 — `edge_dir`
by default, but *not* after a degenerate-`mid` rescue) — let `cell(u, v)` denote the
fully-projected 3-D cell map (`cell_to_3d` followed by the `projection_dir` projection
onto the mid-plane). Write

```text
S(θ) = cell(sin θ, cos θ)          S(0°) = start ,  S(90°) = end
```

for the projected point at cross-section arc angle `θ`, measured **from the
`start` end** (the circular default's even-chord parametrisation, which for the
circle alone coincides with even angle and even arc, §8.6.4; a
non-circular profile substitutes its own even-chord parametrisation and everything
below is unchanged). **Read `θ` as a *label for the sample index*, not as a
geometric angle, at any `r ≠ 2`**: at every other exponent the substituted
parametrisation moves the point off `(sin θ, cos θ)` entirely, so `θ` survives
only as the index it was computed from — never re-derive a sample by feeding an
angle back through `cell(sin θ, cos θ)` unless the profile is the circular
default. Then:

1. **Materialise the profile at the source resolution `N`.** With
   `N = next power of two ≥ max(4, segments)`, build the `N + 1` projected
   polyline points
   ```text
   Q_m = S( 90°·m / N )      m = 0 … N       (Q_0 = start ,  Q_N = end)
   ```
   These are the exact even-**chord** samples of the *`N`-segment* profile, each
   mapped and projected through the same cell.

   > **`Q_m` is a chain at resolution `N`, and — except at four exponents — it is
   > *not* a refinement of the chains at the resolutions the cascade visits.**
   > Even-chord spacing is refinement-consistent only at the line, circle, square
   > and square-in exponents (§8.5.5.5(c)'s
   > [refinement-consistency table](08-05-05-00-general-grid.md#refinement-consistent-exponents)). For **any
   > curved analytic `r`** — and for a custom curve, which is never
   > refinement-consistent — striding `Q_m` and re-solving the sampler at an
   > intermediate resolution give **different points**. That is why this step
   > materialises the chain **once** at `N`, and why every consumer that asks for
   > a resolution *other than* `segments` strides it rather than re-solving; do
   > not "optimise" an intermediate round into a fresh sampler call at its own
   > resolution.
   >
   > **"Strides it" is not universal — read §8.6.3.1(4).4's branch order before
   > coding this.** A read at resolution `m` takes the `m == segments` arm
   > *first*, returning the `segments`-resolution chain **raw**, and only
   > otherwise strides `Q_m`. Two consumers documented in this guide take that
   > first arm: **step 2 immediately below**, which builds `T_k` at resolution
   > `segments` as a genuinely fresh chain (row 4 of §8.6.3.1(4).4's per-consumer
   > table), and every non-[V-ADJ] sector, which reads the `segments` chain raw
   > (row 6). The one count at which the branch order **changes an answer** is
   > `segments = 2`, and only for `profile_type = CUSTOM`: the floor in `N` makes
   > that curve's two chains differ, so the coarse control net's read at `m = 2`
   > must return the raw `segments` chain, not `Q_{N/2}`. **On the analytic
   > superellipse there is nothing to decide at that count** — §8.6.4 step 1's
   > construction puts index `N/2` of an even-resolution chain exactly on the
   > `u = v` diagonal, so the raw two-chain's lone interior sample and `Q_{N/2}`
   > are the same point and both arms return it, at every one of the four snapped
   > exponents as well. §8.5.5.5(a)'s blockquote scopes the coarse mid the same
   > way, and §8.6.3.1(4).4's own statement of the hazard is likewise about
   > custom bevels. **Code the branch order regardless** — it costs nothing on
   > the analytic path and is the whole answer on the custom one.
   > §8.6.3.1(4).4 states the schedule, the strides and that branch order.
   >
   > **Custom profile:** substitute the
   > custom curve's **`doubled`** chain — §8.6.3.1(4).4's `doubled_resolution` *is*
   > this `N`, and that item is where the two chains and their strides are defined. The
   > substitution is exactly the "non-circular profile substitutes its own
   > parametrisation" clause above, with the additional wrinkle that the
   > substituted `Q_m` are not even-chord *either* — a tabulated curve is sampled
   > in the widget's own parameter, not by chord equalisation at all.

   If `N == segments`, **skip to step
   4** — no chord resample runs (part (i) of the gate), and the chain entering
   step 4 is this raw chain. (**Do not return here.** Step 4 is a *grid-level*
   step that this rule merely invokes, not a fourth step of the chord resample: on
   the tri-corner cap it snaps the **whole grid**, interior and apex included, and
   the interior/apex snap is what §8.5.5.6 invariants (2) and (4) rest on. At
   `segments ∈ {4, 8, 16, …}` the snap happens to be the **identity on the rim** —
   an even-angle sample of the raw power-of-two polyline is already on the curve —
   which is what the §8.5.5.5 summary table's third row means by "snap: identity".
   It means *identity*, not *skipped*.)
2. **Build the raw target chain and take its chord fractions.** The raw samples are
   ```text
   T_k = S( 90°·k / segments )      k = 0 … segments
   ```
   and their normalised chord fractions along their **own** polyline are
   ```text
   f_0 = 0 ,  f_k = f_{k-1} + |T_k − T_{k-1}| ,   then divide all f by f_segments .
   ```
   (At `segments = 2` this is the single number
   `f_1 = |T_1 − start| / (|T_1 − start| + |end − T_1|)`, which is `0.5` for a
   symmetric cell and pushed toward the shorter leg by skew.)
3. **Read each target sample back off the source polyline at its chord fraction.**
   Accumulate the source polyline's own normalised chord lengths
   ```text
   g_0 = 0 ,  g_m = g_{m-1} + |Q_m − Q_{m-1}| ,   then divide all g by g_N ,
   ```
   and for each `k`, take the source position `locate(f_k, g) ∈ [0, N]` —
   §8.5.5.5(d)'s [`locate`](08-05-05-05d-non-power-of-two.md#source-position-locate), the **least** position at
   which `g` reaches `f_k`, which is a stronger statement than "find the span
   containing `f_k`" and differs from it on every table with ties — then, writing
   `(m, r)` for the `(span index, remainder)` pair it returns (whose exact
   value is `m + r`; keep it a pair, per §8.5.5.5(d)'s [metric
   note](08-05-05-05d-non-power-of-two.md#epsilon-metric)), interpolate linearly along that span:
   ```text
   emitted_k = Q_m + r · (Q_{m+1} − Q_m) ,     with  Q_{N+1}  never read,
                                               because the pair form always has
                                               m <= N-1 -- the far end arrives
                                               as (N-1, 1), never as (N, 0).
   ```
   That single fact is the whole guarantee, and it is a guarantee about the
   *index*: `Q_{m+1}` is only ever `Q_N` or lower. Do not shore it up with "and
   anyway `r = 0` at the far end" — an implementation that did reach `m = N` would
   still *evaluate* `Q_{m+1} − Q_m`, and a zero `r` makes the term vanish, not the
   read. If you deliberately carry the `(N, 0)` spelling here (§8.5.5.5(d)'s
   [representation remark](08-05-05-05d-non-power-of-two.md#locate-representation) permits it in general) then this
   line needs an actual guard; under [`locate`](08-05-05-05d-non-power-of-two.md#source-position-locate) as
   specified it cannot arise and no guard is warranted.

   The two ends are fixed (`f_0 = 0`, `f_segments = 1`), so only the
   `segments − 1` interior samples can move.

   <a id="step3-is-a-specialisation"></a>

   > **This 1-D rule is a *specialisation*, not a primitive — and the case it
   > specialises from is reachable.** The [V-ADJ] cap does not run a separate
   > 1-D pass over the rim. It runs §8.5.5.5(d)'s **two-axis** read over the
   > whole sub-patch, rim row included, and the rim is its `j = 0` row. The
   > formula above is what that read reduces to when the row's `j` source
   > coordinate is zero, which happens exactly when the **previous** chain's
   > source table `g_{i−1}` does not saturate — see ["The rim's own `j`
   > coordinate"](08-05-05-05d-non-power-of-two.md#rim-j-coordinate), which states
   > `j*_rim = N − locate(1, g_{i−1})` and the collapse condition
   > `g^{(i−1)}_{N−1} < 1`.
   >
   > **So do not read "read each target sample back off the source polyline" as
   > a promise that the emitted sample lies *on* that polyline.** When
   > `j*_rim > 0` the chain's **first `⌊segments/2⌋` interior rim samples** are
   > lerped along an interior row of the relaxed net instead, and land off the
   > source polyline entirely — off the profile curve, off its chord polyline,
   > and out of reach of any 1-D read of this chain's own two tables. (Only
   > that first half; the rest of the rim is stored as the next sub-patch's
   > `k = 0` column and reproduces this formula algebraically whatever the
   > tables do — see [`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate) for the split.)
   >
   > **Which degeneracy makes `g` saturate is a distinction worth getting right
   > at first reading**, because the obvious candidate is the wrong one. The
   > [degenerate-chord table](#degenerate-chord-table) blockquote below — the
   > **fully** degenerate `[0, …, 0, 1]` fallback — does *not* saturate in the
   > sense that matters: `locate(1, [0, …, 0, 1]) = N`, so a chain on that
   > branch leaves its successor's rim at `j*_rim = 0`, on the polyline. What
   > saturates `g` is **partial** degeneracy — a table that reaches `1` before
   > its last index and plateaus, which is what a collapsed chain actually
   > produces once the meet point's mantissa stops cooperating
   > ([§8.9.5.4(c)](08-09-05-03-outer-miter-cap.md#dyadic-is-not-sufficient)).
   > [§8.9.5.4](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) is where the reachable instance is worked
   > end to end.
   >
   > The practical consequence is a **scheduling** one, and it is the thing
   > this step's shape most invites getting wrong: the formula above needs only
   > this chain's own two tables, so it looks safe to finalise each chain's
   > emitted rim — the vertices the beveled edge's cross-section shares — before
   > the cap's net exists. It is not. The rim's `j` coordinate belongs to the
   > neighbouring chain, so the rim cannot be minted until the source net and
   > **both** flanking chains' tables are in hand. The two locally-sound
   > inferences that lead there, and the reason a well-conditioned suite cannot
   > catch either, are set out in [the standing
   > caution](08-05-05-05d-non-power-of-two.md#rim-not-on-polyline-caution).

   <a id="degenerate-chord-table"></a>

   > **The zero-length chain — the guard is on the *total*, and its fallback is
   > `[0, 0, …, 0, 1]`.** Both normalisations above divide by the chain's total
   > chord length, and a chain can genuinely have **zero** total: every one of its
   > samples is the same point. (The construction that motivates stating it here is
   > the **inner miter at `spread = 0`** — [§8.9.5.4](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) — but
   > the rule is a property of the resample, not of the miter, and other ways to
   > collapse a chain exist: a vanishing effective `offset` closes the same distance
   > between a chain's two ends. So state the rule here, and do not read the miter
   > as its only reachable trigger.) The guard requires the **accumulated chord
   > length to be strictly positive**, tested exactly — not a length floor, not an
   > epsilon — and when it fails the table is **not** left undivided, **not** filled
   > uniformly, and the resample is **not** skipped. Instead only the *last* entry
   > is set:
   >
   > **"The chain's two ends coincide" is *not* the same predicate as "the total is
   > zero", and the gap between them is where the miter case actually lives.** A
   > collapsed chain's interior samples are produced by interpolating between its
   > two ends, and the two-term interpolation the reference performs returns the
   > end bit-exactly only at **dyadic** parameters — and, even then, only when the
   > coincident endpoint's own mantissa cooperates
   > ([§8.9.5.4(c)](08-09-05-03-outer-miter-cap.md#dyadic-is-not-sufficient)). So a collapsed chain built at a
   > **non**-power-of-two count has ULP-scale but strictly positive chords and
   > takes the ordinary normalisation, never this fallback; and a collapsed chain
   > built at a power-of-two count takes this fallback only *usually* — when the
   > mantissa condition fails at some interior sample it produces neither this
   > table nor a clean monotone one, but a **saturating** table that reaches `1`
   > early and plateaus. Since the source polyline `Q_m` is materialised at `N`
   > (always a power of two) and the target chain `T_k` at `segments`, the two
   > tables of steps 2–3 can and do land on **different branches of this guard at
   > the same junction**. [§8.9.5.4(c)](08-09-05-03-outer-miter-cap.md#degenerate-arc-target-table) works that
   > through and measures it. What survives as a rule of thumb is only the
   > asymmetry of the two resolutions — `f` never reaches this branch where the
   > resample runs, `g` sometimes does; do not read the fallback as "the rule for
   > `g`", which was an earlier form of this blockquote and is retired.
   >
   > ```text
   > f_0 … f_{n−1} = 0 ,   f_n = 1          // n = the chain's own segment count
   > ```
   >
   > Read that table for what it is: it says the chain has **no** extent until the
   > very last step, and then jumps. Every query fraction it produces for an
   > interior index is `0`, so every interior sample of a degenerate chain reads
   > the source polyline at its **`start` end**. Three consequences an implementor
   > must carry:
   >
   > - **It is not the uniform table.** `[0, 1/n, 2/n, …, 1]` — the natural
   >   "nothing to weight by, so weight evenly" reading — is a *different* rule and
   >   a divergence wherever the resample reaches an interior sample.
   > - **It is not "return the chain unchanged".** Bailing out of the resample and
   >   emitting the raw target chain is likewise a different rule. It happens to
   >   agree on the chain's *own* samples (they are all one point either way) and
   >   to **disagree** on everything the table is read against elsewhere — which is
   >   the next point.
   > - **The table is asymmetric under reversal, and it *is* read in both
   >   directions.** §8.5.5.5(d) reads each sector's table forward on the `k`
   >   (profile) axis and the **neighbouring** sector's table *reversed* on the `j`
   >   (radial) axis. Reversed, `[0, …, 0, 1]` becomes `[1, 0, …, 0]` — a
   >   completely different weighting, so a chain that lands on this fallback
   >   treats the two sides of a boundvert differently. Mirror symmetry of the
   >   emitted cap needs `f_k = 1 − f_{n−k}`, and this table does not satisfy it
   >   at any interior index. On an otherwise mirror-symmetric junction that is
   >   enough to make the emitted mesh visibly asymmetric.
   >
   >   **But do not carry that sentence over to the `spread = 0` miter as though
   >   the fallback were what either axis consumes there.** By the note above, the
   >   miter's *target* table is not this table at any count where the resample
   >   runs, and its *source* table need not be either. The reversal-asymmetry
   >   stated in this bullet is a property of **this table** — of any chain that
   >   genuinely reaches this branch — and not of degenerate chains in general.
   >   The `spread = 0` miter's own asymmetry is larger, differently shaped, and
   >   generated by a **saturating** source table rather than by this one;
   >   [§8.9.5.4(c)](08-09-05-03-outer-miter-cap.md#degenerate-arc-target-table) is where that is worked and
   >   measured. In particular this table is the *benign* degeneracy on the source
   >   axis: `locate(1, [0, …, 0, 1]) = N`, so a chain that lands here leaves its
   >   successor's rim on the profile polyline ([`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate)).
   >
   > Note the two guards' different characters. The frame builder's **clause (1)**
   > (§8.2.2.1) is an exact component-wise zero test on the *cell axes*; this one
   > is an exact zero test on an *accumulated length*. Neither is §7.6.2's `2°`
   > `EPS_ANG` ladder, which is angular and fires on well-conditioned inputs; do
   > not fold any of the three into the others.
4. **Snap back onto the profile curve — but only on the closed-form tri-corner
   cap.** This step is **not a fourth step of the chord resample**: it is the
   fill's own *grid-level* snap (§8.5.5.3), which the boundary rule merely
   **invokes** on the rim it just emitted. The same snap independently covers the
   grid **interior and apex** — that is what §8.5.5.6 invariants (2) and (4) rest
   on — so it must be hooked at the grid, and it runs whether or not a chord
   resample ran. Step 3's output lies on a *chord* of the source polyline (at
   `j*_rim = 0` — its [scope note](#step3-is-a-specialisation); on a chord of the
   relaxed net's row `j*_rim` when the previous chain's source table saturates,
   which changes nothing below), hence
   strictly **inside** the profile curve; whether it stays there depends on which
   [V-ADJ] fill owns the cap:
   - **Tri-corner closed-form cap** (the §8.5.1 trigger: `s = 3`, equal offsets, a
     3-boundvert corner that **clears the §8.5.1 dihedral band** — no fold past
     `3·π/4`, exactly `edgecount − 3` near-flat edges, the signed dihedrals' sum
     `Σ` giving `| |Σ| − 3·π/2 | ≤ tol` (the *magnitude* of the signed sum —
     §8.5.1's [total-angle box](08-05-00-adj-fill.md#tri-corner-total-angle); `tol = π/4`, `π/16` only
     at the outward square — [tolerance box](08-05-00-adj-fill.md#tri-corner-tolerance)) — **not** merely a
     right-angled corner, since an
     oblique or reflex ring that clears that band takes this path too (§7.6.6);
     `affect == EDGES`, default superellipse). The fill
     finishes with the **superellipsoid snap** of §8.5.5.3, and that snap covers
     the *emitted boundary chain* as well as the interior. So the chord point is
     projected radially back out onto the corner superellipsoid:
     ```text
     emitted_k := snap( emitted_k )        // §8.5.5.3, c and R of the corner frame
     ```
     Equivalently, in the cell frame of step 1: renormalise the sample's cell
     coordinates onto the profile curve, `(u, v) := (u, v) / (u² + v²)^(1/2)` for
     the circular default. The net effect is that the emitted sample stays on the
     profile curve but at a **shifted arc angle** — the chord-fraction
     reparametrisation is *angular*, not radial.
   - **General cap** (§8.5.5.5 — any other valence, unequal offsets, a 3-boundvert
     corner whose oblique frame or reflex ring **fails** the §8.5.1 dihedral band
     (a fold past `3·π/4`, the wrong near-flat count, or a signed-dihedral sum
     whose **magnitude** is outside the `3·π/2 ± tol` window — `tol = π/4`, `π/16`
     only at the outward square;
     [total-angle](08-05-00-adj-fill.md#tri-corner-total-angle) and [tolerance](08-05-00-adj-fill.md#tri-corner-tolerance)
     boxes), and every outer-miter cap).
     Obliqueness or a
     reflex sector is **not** by itself a general-cap condition — a band-passing
     oblique/reflex corner takes the tri-corner path above (§7.6.6). On the general
     cap there is **no** superellipsoid, hence **no snap**: the emitted sample is
     step 3's chord point verbatim, sitting inside the profile curve.

   This is the *only* place the two fills differ on the boundary. Both resample;
   only the tri-corner one re-projects.

   > **A third consumer re-projects part of the rim afterwards: the pipe post-pass.**
   > At a **pipe** junction (§8.5.5.5(f.6)) the general cap's bare chord point is not
   > the last word. That fill's cross-section replant runs — **after** this rule has
   > emitted the rim, never before — over the net's canonical `j ≥ 1` slots, and
   > because `(i, j, 0) ≡ (i − 1, 0, n − j)` those slots include the **second half of
   > every ring chain** — so rim samples `⌊n/2⌋+1 … n−1` get pushed back out onto the
   > station cross-section while samples `1 … ⌊n/2⌋` keep the chord point verbatim.
   > That is a (f.6) rule, not a step-4 rule: it is stated and worked through in
   > **§8.5.5.5[(f.6.1)](08-05-05-05f6-pipe.md#pipe-replant-window)**, including why it is invisible at three
   > of the eight counts `segments = 2 … 9`. State that exemption in **two clauses**,
   > exactly as (f.6.1) does, because they are different mechanisms (both stated for the
   > **general**-cap pipe, which is the case (f.6.1) works):
   >
   > - at `segments ∈ {4, 8, 16, …}` part (i) of *this* rule's gate declines, the rim
   >   is raw, and a pipe junction's raw rim already lies on its own station's
   >   cross-section, so the replant is the identity on it;
   > - at `segments = 2` part (i) does **not** decline — the cap in question is a
   >   **general** one, and the general fill is exactly the fill that carries step 1's
   >   `max(4, ·)` source-resolution floor (part (i) above: a general-fill fact, not a
   >   shared one), so `N = 4 ≠ segments` and the resample runs `4 → 2` —
   >   and what spares the rim instead is that the replant's index window
   >   `⌊n/2⌋+1 … n−1` is **empty** at that count.
   >
   > Do **not** fold either into step 4 — step 4's condition is the §8.5.1
   > tri-corner trigger and covers the whole rim; the pipe replant's condition is the
   > pipe test and covers half of it.

Every quantity here is already in hand at re-stitch time; the rule adds only the
extra cell evaluations at the source resolution, a one-dimensional chord
resample, and (on the tri-corner path) a radial projection. Steps 1–3 are **safe
to run unconditionally** — where the gate above says they should not move a
sample, the arithmetic returns that sample unchanged — so an implementation
should always run them and never predicate them on chain *kind*, nor on cell skew
alone. Step 4 is the one genuinely conditional part, and its condition is exactly
the §8.5.1 tri-corner trigger — **not** "is this an outer-miter cap", and **not**
"is this chain an arc".

**Oracle read-out (2026-07-11) — the three candidate rules, discriminated.** Both
halves of the scoping rule are pinned against `bms_bevel` by
`bevel_adj_boundary_resample.rs`
(`adj_cap_rim_tri_corner_resamples_then_snaps_onto_superellipsoid`,
`adj_cap_rim_general_ring_emits_the_bare_resample_unsnapped`, and the
power-of-two contrast `adj_cap_rim_power_of_two_segments_emits_the_raw_profile_chain`).
The numbers, so no later cycle re-derives them.

**Read the table with three definitions in hand.**

- **Every figure below is the *first* interior sample, `k = 1`** — the sample one
  step in from `start`. The other interior samples of the same chain sit on
  *different spans* of the `N`-point source polyline and carry **different**
  residuals, so do not calibrate a regression check against these numbers at any
  other `k`. Two concrete counter-examples: at `segments = 5` the cube corner's
  `k = 2` sample is ≈`3.08e-5` from its raw even-angle point — **twice** the
  `1.52e-5` in the `k = 1` row; and the pyramid apex's `k = 2` cell radius is
  ≈`0.99692`, not the `0.99537` quoted for `k = 1`. (The scaffolds themselves
  assert over **all** interior samples; only this table is indexed.)
- **"Cell radius"** means the radius `√(u² + v²)` of the sample's coordinates in
  the §8.2.2.1 cross-section cell — the cell whose origin is the on-edge `mid` and
  whose axes run to `start` and `end`. For the circular default the profile curve
  is the **unit** superellipse of §8.6 in exactly that frame, so *cell radius `= 1`
  ⟺ on the profile curve*, and cell radius `< 1` ⟺ strictly inside it.
- **"resample+snap" in the last column is a *rival rule*, evaluated even where the
  oracle does not take it.** On the tri-corner rows the snap surface is the real
  §8.5.5.3 corner sphere. On the **general** rows there *is* no superellipsoid
  (§8.5.5.3) — so the column is scored by the only closed form available there, the
  cell-frame renormalisation of step 4 (`(u, v) := (u, v)/√(u² + v²)`, i.e. push the
  chord point back out to cell radius `1`). It is scored purely to show the oracle
  does **not** do it.

| cap | `segments` | emitted interior sample (`k = 1`) is… | `d` to raw even-angle | `d` to bare resample | `d` to resample+snap |
|---|---|---|---|---|---|
| cube corner (tri-corner, `offset = 0.25`) | 3 | **resample + snap**, at arc angle `29.95660°` (not `30°`), on the sphere to `1.5e-8` | `1.894e-4` (≈19 quanta) | `4.265e-3` | **`2.18e-8`** |
| cube corner | 5 | same | `1.52e-5` | `1.156e-3` | **`4.3e-8`** |
| cube corner | 6 | same (the on-bisector `45°` sample is the symmetry-exempt fixed point) | `2.34e-5` | `1.070e-3` | **`2.0e-8`** |
| valence-4 pyramid apex (general, `offset = 0.3`) | 3 | **bare resample**, at cell radius `0.98299` — *inside* the profile curve | `4.877e-3` | **`1.56e-7`** | `4.878e-3` |
| valence-4 pyramid apex | 5 | same, cell radius `0.99537` | `1.343e-3` | **`2.2e-7`** | `1.348e-3` |
| either cap | 4 | **raw** (source `N = 4 = segments`; no chord resample runs, gate part (i); step 4's snap runs but is the identity on the rim) | `≈0` | `≈0` | `≈0` |

(The pyramid row's `4.878e-3 > 4.877e-3` is **not** a transcription slip: the
cell-frame renormalisation is radial in the *cell*'s frame, whose axes at that apex
are **non-orthogonal**, so cell-radial motion is not world-radial motion and the
snap can push the sample marginally *further* from the raw even-angle point than the
bare chord point already was.)

The tri-corner rows are what reconcile this subsection with §8.5.5.6 invariant (2):
the resample *does* fire on the cube corner, and the sample still lands on the
superellipsoid, because step 4 puts it back. The general rows are what tell an
implementor that a raw rim there is not a Tier-2 rounding but a ≈490-quantum
error.

**Worked trace — `octagonal_bipyramid`, outer `ARC`, four beveled edges
`A–R1 … A–R4`, `offset = 0.2`, `segments = 2` (oracle-verified to f32
precision; displayed coordinates are truncated toward zero at five decimals,
not rounded).** The reflex sector's leading flanking beveled edge is `A–R4` (apex
`A = (0, 0, 1)`, rim `R4 = (−0.70711, 0.70711, 0)`). Its cross-section runs from
the shoulder meet of `A–R3`/`A–R4`,
```text
start = (-0.19194,  0.46338,  0.45712)
```
to the inward-repositioned arc start
```text
end = B_1 = (-0.36871,  0.24371,  0.42679) .
```
The on-edge foot is `mid = (-0.35577, 0.35577, 0.49687)`, giving legs
`|mid − start| = 0.200` (the offset) and `|mid − end| = 0.133` — a genuinely
**unequal-offset** cell. The naive 45° sample is
```text
P_1 = S(45°) = (-0.31157,  0.35446,  0.46470)     (the wrong, symmetric-cell value)
```
Its chord fraction along `[start, P_1, end]` is `f = 0.5542` (not `0.5` — the
skew). The 4-segment polyline is
```text
Q_0 = (-0.19194,  0.46338,  0.45712) = start
Q_1 = S(22.5°)
Q_2 = S(45°)  = P_1
Q_3 = S(67.5°)
Q_4 = (-0.36871,  0.24371,  0.42679) = end
```
whose normalised chord fractions are `g = (0, 0.276, 0.552, 0.800, 1)`. Since
`f = 0.5542` falls just past `g_2 = 0.552`, it lands in the span `[Q_2, Q_3]` at
sub-fraction `0.0079`, and the resample yields
```text
sample = (-0.31188,  0.35399,  0.46459)
```
which matches BMesh's flanking cross-section vertex to f32 precision (the naive
`P_1` misses it by ~0.0005 world-units, ~50 quanta — the exact residual that had
held row **B2** below parity). The **mirror-image** trailing flank (`A–R1`,
`end = B_3` — an equally skewed cell, the reflection of this one) resolves by the
identical rule to `(0.47085, 0.02978, 0.46459)`.

> **Scope.** This resample is a property of the [V-ADJ] round-over fill's
> **boundary emission** — it applies to the ring-edge chains **of a cap**, and to
> nothing else. The test is *which fill owns the sector*, not which chain it is:
> anything other than the [V-ADJ] fill is **out of scope** and emits its raw
> §8.2.2.1 samples verbatim. That covers the same five families row 6 of
> §8.6.3.1(4).4's per-consumer table lists — that row is the canonical statement of
> the list, and this one tracks it:
>
> - the **poly-filled terminal** (§8.3.0.2), including the
>   valence-≥4 un-fanned custom ring, and the **two-sector weld** (§8.3.0.3) —
>   neither builds a finer source polyline to read back against;
> - the **cutoff** fill (§8.3), which consumes the coarse chain verts directly;
> - the **single-segment** strip (§7.6), which has no interior sample to move;
> - the **terminal far-end cross-section chain** (§8.3.0.1; §8.2.2.1's `mid_plane_normal`
>   snap) — the cross-section at the *un-beveled* end of a beveled edge. It belongs
>   to no cap and has no boundvert ring, so there is no [V-ADJ] fill to own its
>   emission and no source grid to resample it against. (Honest state: **not
>   oracle-discriminated by any current fixture** — the worked terminal trace is
>   `segments = 2` on a *symmetric* cell, where the gate's `segments = 2` corollary
>   makes resample and raw agree anyway. Emitting it raw is what the "cap-owned
>   chains only" scoping implies and what the fixtures are consistent with; a
>   skewed-cell terminal at `segments = 2`, or any terminal at `segments = 3`, would
>   discriminate it and is the natural follow-up.)
>
> The first bullet **is** oracle-discriminated, via the custom path: two curves that
> share a `target` chain but carry different `doubled` chains (§8.6.3.1(4).4) give a
> byte-identical poly-filled terminal mesh and a *different* [V-ADJ] cap rim
> (`bevel_custom_profile_non_adjacency_sector_emits_the_raw_target_chain_oracle`).
> The last bullet's honest state above is unchanged by that.
>
> Its `segments` dependence is entirely part (i) of the gate above: at
> `segments ∈ {4, 8, 16, …}` no down-resample runs at all and the boundary is the
> exact raw profile chain; at `segments = 2` and at every non-power-of-two count the
> profile is materialised at the next power of two `≥ max(4, segments)` and read back
> by chord fraction. The `segments = 2` and `segments = 3` cases are both
> oracle-pinned (here and in §8.9.5.1).
>
> **The snap (step 4) is gated on the *fill*, never on the chain.** The one
> conditional in the whole rule is "does this cap take the §8.5.1 closed-form
> tri-corner path?". If yes, the emitted rim is snapped back onto the corner
> superellipsoid and every rim vert satisfies §8.5.5.6 invariant (2). If no —
> valence `≠ 3`, unequal offsets, a 3-boundvert corner whose oblique frame or
> reflex ring **fails** the §8.5.1 band (an oblique or reflex ring that *clears*
> the band is still snapped, §7.6.6), or *any* outer-miter cap (§8.9.5.3 builds
> those as general valence-`(s+1)` grids) — the
> rim is emitted as the bare chord point and sits inside the profile curve. A gate
> keyed on "is this an outer-miter cap" instead is **over-broad in one direction
> and under-broad in the other**: it skips the resample on the tri-corner cap
> (≈19 quanta of rim error at `segments = 3`, invisible to the §8.5.5.6
> invariants-only comparison) *and* on the general cap (≈490 quanta, likewise
> invisible to §8.5.5.7's).
>
> **It is never gated on chain *kind* — and *skew* alone is the gate only at
> `segments = 2`.** The rule above is written around a strip cross-section cell
> because that is where it was first observed, but the fill applies it to **every
> ring-edge chain of the cap**, including the reflex outer-miter **arc** chain
> (§8.9.5.1) and a patch chord. At `segments = 2` a skewed cell is displaced and a
> symmetric one is untouched; at `3, 5, 6, 7, …` **every** interior sample of
> **every** chain is displaced, symmetric cells included (§8.9.5.1's `segments = 3`
> congruent-fan trace is exactly that). An implementation that special-cases
> "internal / non-strip chains are emitted raw" will reproduce every symmetric
> `segments = 2` driver and then miss the asymmetric-reflex-fan arc bulge by
> ~803 quanta (§8.9.5.1's absorbed-leg trace); one that gates on skew alone will
> additionally miss every non-power-of-two chain.
>
> **The resample governs the *emitted* rim only.** The coarse `(i, 0, 1)` control
> point that the adjacency fill's extraordinary-centre stencil consumes is the
> **raw** (un-resampled) sample — see §8.5.5.5(a), the "the centre stencil consumes
> the raw coarse profile mids" paragraph of §8.5.5.5, and §8.9.5.3. Both roles read
> the same cell; they must not be collapsed into one value in either direction.

## 8.2.3 The even/odd central-vertex parity (a [P]-adjacent note)

§4.2 flagged that multi-segment **vertex** bevel introduces a central cap vertex
at the corner when `segments` is even, and straddles the corner without one when
odd. The same parity governs the junction patch's *interior* (it controls
whether the adjacency grid has a centre vertex), but it is an interior-fill
concern, not a ring concern: the **boundvert ring is parity-independent**, always
`s` verts. Cutoff (§8.3) sidesteps the parity question entirely by replacing the
graded interior with flat cut faces and a bottom ring or, when it collapses, a
single apex (§8.3.2 / §8.3.4), so [P] + [V-CUT] never needs the central-vertex
parity logic; it surfaces only with the [V-ADJ] adjacency grid.
