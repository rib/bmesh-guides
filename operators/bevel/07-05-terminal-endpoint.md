# 7.5 Closing a terminal endpoint (general valence)

At a terminal endpoint of valence `n` (one beveled edge `E`, `n−1` unbeveled
edges), the corner closes by walking the **face-bearing disk** around the endpoint
— the incident spokes with radial count ≥ 1, in stored-disk-cycle order (§7.2.1;
the cycle itself is [`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md)
§4.2). `n` below is that filtered count, **not** the raw incident-edge count: a
**wire** spoke on this endpoint's disk is not a leg, does not raise `n`, and takes
no on-edge vert (§7.2.1) — it is dealt with separately, after the close, by the
post-pass of §8.3.0.4, which is what keeps the endpoint's consumption from
destroying it. A radial-1 **boundary** spoke, by contrast, is a full leg here and
counts. The two strip verts of `E` are the two ends of the chamfer at this corner.
The **topology** of the close depends only on valence. For `n = 2` see §7.5.5;
otherwise:

- For `n = 3` **on a closed fan** (the cube case) the single non-`E` face between
  the two unbeveled edges **absorbs** the corner: its endpoint vertex is replaced
  by the endpoint's two strip verts directly, growing it by one side (§7.4). No new
  face, no on-edge vert.

  **Carve-out — the boundary corner.** This bullet's "third face" exists only
  because the fan is **closed**. At a **boundary** corner, face-bearing valence 3
  means only **two** faces, and both of them flank `E`: there is **no third face**,
  the faceless gap sits directly behind `E`, and nothing absorbs anything. The
  close is still fill-free, but by the boundvert-count discriminant — **two
  boundverts ⇒ no fill** — and the ring's sole edge `start–end`, the strip's far
  rung, closes the corner and lands **radial-1**, i.e. becomes new mesh boundary.
  Full statement in §8.3.0.2.2 (points 1–3); the customdata consequence — no
  rebuilt face, hence no corner run and no per-edge inheritance — is §7.7.3's first
  consequence bullet.
- For `n ≥ 4` there are two or more non-`E` faces and unbeveled legs between the
  strip sides. The legs then split into **two** families, placed by **two
  different rules**, and conflating them is the commonest error here:

  - **The two legs immediately flanking `E`** in disk order carry the beveled
    edge's own two strip verts. Those are placed by the **leg meet** of §7.5.1
    (or, under `PERCENT` / `ABSOLUTE`, by a plain slide along the leg — §7.5.3),
    and they get **no** on-edge vert of their own and **never** take the `√2` of
    the next bullet. When the meet runs off the leg it is the **span clamp** of
    §7.5.2 that catches it, landing the vert *exactly on* the leg's far endpoint.
  - **Every leg strictly *between* those two** — the legs **not** adjacent to
    `E` — receives one **on-edge** vert, slid along that edge away from the
    endpoint (the §4 slide, reused — including
    [§4.1's clamp](04-ring-vert-placement.md#slide-clamp), which this placement reaches routinely). There
    are `n − 3` of them, so a valence-4 terminal has exactly one and a valence-5
    terminal two. §8.3.0.1 states the same split from the boundvert-ring side,
    and the resulting boundvert count is `2 + (legs not adjacent to E)`.

  A small fill face whose boundary runs `(strip vert) → (the on-edge verts in
  disk order) → (strip vert)` then closes the gap across the surviving unbeveled
  edges. This is the case where a *distinct* endpoint fill face first appears.

  **The on-edge verts' slide distance is not always the plain offset.** On the
  **concave** superellipse branch (`profile < 0.25`, strictly) and for every
  **custom** profile type it is `offset·√2`, per §8.3.0.1's `leg_slide_distance`
  rule — a bound that pushes the vert out to the far corner of the profile box.
  This applies **only** to the non-`E`-adjacent on-edge verts of the second
  bullet above; the two `E`-flanking strip verts are meet-placed and are not
  lengthened. That rule is keyed on the profile alone and is independent of
  `segments` and of the fill method, so it applies here at `segments = 1` exactly
  as it does at the multi-segment terminal §8.3.0.1 describes. The `√2` is what
  makes §4.1's clamp reachable at offsets well under the leg length: see
  §8.3.0.1's ["Interaction with §4.1's slide clamp"](08-03-00-00-cutoff-and-strips.md#leg-slide-clamp-knee).
  (It is not the only route to that clamp — §4.3's `WIDTH` / `DEPTH`
  re-measurement reaches it on any profile; see §4.1's "profile is not the only
  route in".)

  This holds at an **open fan** too, and with the same numbers: a boundary terminal
  of face-bearing valence ≥ 4 keeps two or more legs' worth of real faces, mints
  `n − 1` boundverts, and is filled by the same builder — the only difference being
  that the one ring edge spanning the gap comes out radial-1. There is no
  "don't fill an open fan" clause. See §8.3.0.2.2 for the worked open-fan terminal.

## 7.5.1 Where the two terminal strip verts actually go — the leg meet

The **positions** of the two terminal strip verts are the part §7.3's
`strip_vert_position` gets wrong at an irregular terminal. The correct placement
is **not** "slide perpendicular into each adjacent face's plane." It is the
**pairwise offset-line meet of the beveled edge `E` against the adjacent unbeveled
leg**, with the **leg carrying offset 0**. Like a junction boundvert (§7.6.2) the
terminal meet reduces to intersecting two offset lines in 3-D — but its
perpendicular recipe is its own (stated in full below) and is **not** any of the
§7.6.2 cases: those build their offset lines from a *face* normal (case 1/2: the
shared sector face; case 3: a per-corner face-oriented normal), whereas the
terminal meet builds both offset lines from a **local edge-cross normal** — the
cross product of the leg direction with `E`'s direction. The face normal is the
very quantity §7.3 used and got wrong at a non-planar terminal, so the terminal
meet deliberately does not use it. Do not read §7.6.2's case selection back into
the terminal; the terminal has zero in-between edges (it would be §7.6.2 *case 1*
by edge count), but it does **not** inherit case 1's shared-face-normal recipe.

Walk the disk so the beveled edge `E` sits between its two flanking unbeveled legs
`p` (the leg *before* `E` in disk order) and `q` (the leg *after* it). The corner
contributes **two** strip verts, and each is a leg-vs-`E` meet:

- **Strip vert on the `p` side** = meet of leg `p` (offset 0) against `E`
  (offset `t`), with `p` taken **first** in disk order. Because `p` is the first
  line and carries offset 0, this strip vert lands **on `p`'s own line** through
  the endpoint.
- **Strip vert on the `q` side** = meet of `E` (offset `t`) against leg `q`
  (offset 0), with `E` taken **first** in disk order. Because `E` is the first
  line here, this strip vert lands **on `E`'s offset line** — exactly `t` off
  `E`'s own line — and, at a non-planar terminal, *not* on `q`.

The two bullets are deliberately not mirror images: see "Which line is 'first'"
below. They coincide only when the two lines are coplanar.

Both meets use one self-contained construction, evaluated for **one beveled and
one zero-offset edge**:

```rust
// Place one terminal strip vert as the meet of edge `first` against edge
// `second`, taken in disk order (`first` precedes `second` around the endpoint).
// Exactly one of the two carries the bevel offset; the unbeveled leg carries 0.
//
// Build an offset line for each edge and intersect them. Because one offset is 0,
// that edge's offset line passes through the endpoint itself — it IS the leg's own
// line. Where the RESULT lands, however, depends on which side that leg was passed
// in on, because the meet is the closest-approach point on the FIRST line:
//
//   * leg passed as `first`  -> the meet is on the leg's own line;
//   * leg passed as `second` -> the meet is on the BEVELED edge's offset line,
//     laterally `offset` away from the leg — it touches the leg's line only when
//     the two lines happen to be coplanar (which is every case except regime 2).
//
// See "Skew resolution" and "Which line is `first`" below.
fn terminal_strip_vert(endpoint_vert: Vertex,       // the terminal vertex itself
                       endpoint: Vec3,             // == endpoint_vert.position()
                       sector_face: Option<Face>,  // the face filling the sector
                       first: Edge,  first_off: f32,
                       second: Edge, second_off: f32) -> Vec3 {
    // `first_dir` points INTO the endpoint along `first`;
    // `second_dir` points OUT of it along `second`.
    let first_dir  = endpoint - first.other_end();
    let second_dir = second.other_end() - endpoint;

    // The orientation reference is PER SECTOR: the sector face's own normal, with
    // the endpoint's vertex normal used ONLY when the sector has no face at all.
    // It is not a per-vertex quantity and not an average — see the "surface normal
    // at the terminal" paragraph below and §7.8.2.
    //
    // This binding serves BOTH the ordinary path (where it only sign-fixes the
    // edge-cross product) and the regime-1 hand-off below (where the degenerate
    // branch uses it AS the plane normal). Those are two different roles for one
    // value, and the two-way form is complete for BOTH of them only BECAUSE this
    // is a terminal: §7.6.2's ladder selects that plane normal from THREE sources,
    // and its middle source — the mean over the span from the first flanking edge
    // to the second — degenerates here, since a terminal's two flanking edges are
    // disk-adjacent and that span is the single edge whose forward face is
    // `sector_face` itself. At a JUNCTION with in-between edges the middle source
    // is live and this two-way form would be wrong. See the box below.
    let reference = match sector_face {
        Some(f) => f.normal(),
        None    => endpoint_vert.normal(),
    };

    // The DIRECTION angle (see "Three regimes" below): the angle between the two
    // directions as bound above — one taken in, one taken out — so a SMALL value
    // means the two edges run nearly straight through the endpoint, and a value
    // near 180° means they double back on each other. This is NOT the wedge
    // ("opening") angle of §7.6.2's `t / sin(θ/2)` identity, which is its
    // supplement.
    let direction_angle = angle_between(first_dir, second_dir);

    // Regime 1 (near-degenerate): within EPS_ANG = 2° of 0 or of 180°. Neither
    // offset line is well defined, so hand off to §7.6.2's near-collinear
    // (perpendicular push) / doubled-back (slide along `second`, i.e. THIS call's
    // second argument — at a terminal that is `E` on the (leg_prev, E) side and
    // the leg itself on the (E, leg_next) side, whichever of the two actually
    // takes the slide) placements. The ordered pair is passed through UNCHANGED,
    // so the two sides of one terminal can land in different branches; which side
    // lands in which is geometry plus winding, not the prev/next label.
    // This guard is what keeps the two branches below reachable only
    // on the bands they actually describe — without it, `< SMALL_ANG` would
    // swallow the whole near-collinear band into regime 2.
    if direction_angle < EPS_ANG || direction_angle > PI - EPS_ANG {
        return degenerate_terminal_placement(endpoint, first, first_off,
                                             second, second_off, reference);
    }

    // The perpendicular ("sideways") direction is built from a LOCAL normal — the
    // cross product of the two edge directions — oriented to the surface's outward
    // side, NOT from either adjacent face's own plane normal. At a non-planar
    // terminal these differ, and that difference is the whole bug §7.3 hit.
    //
    // EXCEPT on the shallow branch (regime 2): when a sector face exists AND the
    // direction angle is under SMALL_ANG (10°), the edge-cross product is
    // numerically near-degenerate and can come out almost square to the surface,
    // so the sector face's normal is used DIRECTLY as the plane normal instead of
    // merely fixing the sign. See "Three regimes" below.
    let local_normal = if sector_face.is_some() && direction_angle < SMALL_ANG {
        reference                              // regime 2: used directly, no sign test
    } else {
        let n = cross(second_dir, first_dir).normalize();   // regime 3
        if dot(n, reference) < 0.0 { -n } else { n }   // face the outward side
    };

    let first_perp  = cross(first_dir,  local_normal).normalize(); // square to `first`
    let second_perp = cross(second_dir, local_normal).normalize(); // square to `second`

    // Offset line 1: base at endpoint pushed sideways by `first_off`, along `first`.
    // Offset line 2: base at endpoint pushed sideways by `second_off`, along `second`.
    let first_base  = endpoint + first_perp  * first_off;  // 0 for an unbeveled leg
    let second_base = endpoint + second_perp * second_off; // ⇒ base sits on endpoint
    // Closest-approach of the two lines. This returns a PAIR of points, one on
    // each line; the meet is the point on the FIRST line. See "Skew resolution".
    let (meet, _on_second) =
        closest_approach(first_base,  first_base  + first_dir,
                         second_base, second_base + second_dir);

    // Clamp: when an offset is 0, do not let the meet slide off that edge's own
    // span (§7.5.2). The test is on the meet's PROJECTION onto the zero-offset
    // leg's direction — which is well defined whichever of the two lines the meet
    // landed on — and an out-of-span meet is snapped bodily onto the nearer
    // endpoint of that leg, lateral component and all.
    clamp_zero_offset_meet(meet, first, first_off, second, second_off)
}
```

**Skew resolution — take the point on the *first* line.** At the non-planar
terminal this section targets, the leg's line and `E`'s offset line are built in
two *different* planes (the leg lies in the surface; `E`'s offset line is pushed
off the perpendicular the regime dispatch selected), so in general they are
**skew** — they do not cross. The closest-approach solve therefore returns not a
crossing but a **pair** of points, one on each line, and the meet is

> the closest-approach point on the **first** line — the line built from the edge
> whose direction is taken **into** the endpoint (`first` in the pseudocode) —
> **not** the midpoint of the pair, and not a projection of any midpoint.

When the two lines happen to be coplanar and *do* cross (a planar terminal), the
two closest-approach points coincide, so this rule degrades gracefully to the
plain crossing. Unlike the junction, the terminal does *not* run a face-drop: it
holds the meet in range along the zero-offset leg via the §7.5.2 span clamp
instead — a clamp stated on a projection, precisely so that it stays well defined
for the strip vert that does **not** land on a leg.

> ⚠️ **This paragraph previously prescribed the midpoint of the closest pair.
> That was wrong**, and it was wrong in a way that hid for a long time: at a
> terminal, a skew pair is reachable **only through regime 2** (below). Regime 3's
> normal is `cross(second_dir, first_dir)`, which is perpendicular to both edge
> directions, so both offset directions lie in `span(first_dir, second_dir)`, both
> lines stay coplanar, and they genuinely cross — where midpoint and first-line
> point are the same answer. Only the shallow branch, which takes the plane normal
> from the sector *face*, tilts the two lines out of a common plane. The rule was
> generalised from §7.6.2's **junction** measurement, which is a different code
> path with a genuinely different resolution (see the box after the regimes).

**Which line is "first" is a disk-order fact, and the two terminal strip verts do
not agree on it.** The terminal solves its two boundverts with the *same*
"first = the disk predecessor" convention, applied at two consecutive positions:

```text
   disk order at the terminal vertex:   … → leg_prev → E → leg_next → …

   strip vert on the leg_prev side:  meet(first = leg_prev,  second = E)
                                     ⇒ lands on LEG_PREV'S OWN LINE
                                       (leg_prev carries offset 0, so its
                                        offset line is the leg itself)

   strip vert on the leg_next side:  meet(first = E,  second = leg_next)
                                     ⇒ lands on E'S OFFSET LINE
                                       (i.e. exactly `offset` away from E's own
                                        line, at whatever station the solve picks)
```

So a non-planar terminal is **asymmetric by construction**: one strip vert rides
the unbeveled leg, the other rides the beveled edge's offset line. Do not
"symmetrise" this — an implementation that puts both verts on their respective
legs, or both on `E`'s offset line, matches the reference on exactly one of the
two.

Both halves are pinned by measurement on
[`Fixture::shallow_terminal_quad_pair_both_legs(8.0)`](../../../bmesh-compat-tests/src/fixtures.rs)
at `offset = 0.1`, whose terminal vertex `(0, 1, 0)` has *both* legs shallow and
tilted out of plane in opposite senses, so both sectors reach regime 2:

```text
   leg_prev = {1,2}, from (0,1,0) to (-0.09742, 1.99027,  0.09742)
   leg_next = {1,4}, from (0,1,0) to ( 0.09742, 1.99027, -0.09742)
       (those are ABSOLUTE positions of each leg's far end. The DISPLACEMENT
        from the endpoint each implies is (∓0.09742, 0.99027, ±0.09742), of
        length 0.99981, so the unit directions are (∓0.09744, 0.99046,
        ±0.09744) — do not read the displacement's 0.99027 y-component, which
        is the un-normalised cos 8°, as a unit-vector component)
   E's own line = the y axis

   leg_prev-side strip vert  (-0.05118, 1.52023,  0.05118)
       exactly leg_prev's line, at 0.5253 of the way along the leg
       SEGMENT (i.e. the parameter that §7.5.2 clamps to [0, 1]).  ✔ on the leg

   leg_next-side strip vert  ( 0.09997, 1.52023, -0.00239)
       distance from the y axis = 0.10000 = the offset, exactly.  ✔ on E's
       offset line — and NOT on leg_next's line, which at that same station
       would be (0.05118, 1.52023, -0.05118).
```

The midpoint rule cannot produce either of these: on the `leg_prev` side it lands
at `(-0.07558, 1.52024, 0.02678)`, half the closest-approach gap off the leg.
Note that both verts share the station `y = 1.52023` — the *station* is symmetric,
so a test that only samples the along-leg parameter cannot see this at all. It is
the lateral component that discriminates.

**Surface normal at the terminal.** The orientation reference (`reference` in the
pseudocode, built by `orientation_reference(sector_face, endpoint)` in prose
terms) is what fixes the *sign* of `local_normal` on the ordinary path — the
edge-cross product is sign-ambiguous, and the reference picks the outward branch.
It is a **per-sector** quantity, not a per-vertex one: it is **the sector face's
own normal** — the normal of the single face filling the sector between the two
edges being met — and it falls back to the **endpoint's vertex normal** only when
that sector has no face at all. Nothing is averaged on this path. Do not code it
as "the vertex normal", and do not hoist it out of the per-sector loop: on a
mis-wound flank the two readings disagree, and that disagreement is the whole of
§7.8. Both are stored normals; bevel recomputes neither before reading it
([`../../BMESH.md`](../../BMESH.md) §11.3).

> **Do not confuse this with the near-degenerate fallback — and note that its
> averaging comes *second*, not first.** §7.6.2's ladder (the two edges within
> `EPS_ANG` of collinear, so there is no well-defined meet plane) selects its
> normal by a **three-source precedence**, stated in full at
> [§7.6.2's `#collinear-ladder`](07-06-02-offset-line-meet.md#collinear-ladder): **(1)** the sector's own
> face, taken directly, whenever the sector has one; **(2)** otherwise the mean of
> the forward-face normals over the span walked from the first flanking edge to
> the second; **(3)** otherwise `v`'s vertex normal. Source 2 is the only
> averaging anywhere in the operator, which is what makes it memorable — but it is
> the *fallback*, and a reader who codes it as the primary will take the wrong
> normal at every faced sector.
>
> **At a terminal the three sources collapse to two, and that is why `reference`
> above is a two-way choice.** A terminal's two flanking edges are disk-**adjacent**,
> so the span source 2 would walk is exactly one edge — the first — and *its*
> forward face is precisely the sector face source 1 already asked for. Either the
> sector has a face and source 1 answers, or it does not and source 2 walks one
> edge, finds no face, and falls straight through to source 3. So `reference` as
> bound in `terminal_strip_vert` — the sector face's normal, else the endpoint's
> vertex normal — *is* the three-source order collapsed onto the terminal, and
> handing it to the degenerate branch is correct rather than a simplification.
> Do **not** read the two-way form back into §7.6.2: at a **junction** sector that
> spans out-of-plane in-between edges (§7.6.2's case 3) the sector face is
> genuinely absent and source 2 does real work. The direct vertex-normal fallback
> is reachable at the terminal in the wire territory of §7.2.1 / §8.3.0.4, where a
> sector has no face at all.
>
> The **ordinary** terminal leg meet documented here is a third thing again: it
> uses the single sector face's normal only to *sign-fix* an edge-cross product,
> never as the plane normal, and it averages nothing. Implementations that reuse
> the averaging recipe on that ordinary path will still agree on every
> consistently-wound mesh — the two readings pick the same hemisphere there — and
> will diverge exactly on the meshes of §7.8.

**Three regimes, selected by the direction angle.** The sector face's normal
enters the construction in *two different roles*, and which role it plays is
decided by the **direction angle** — the angle between the two edge directions
*as the pseudocode binds them*: the first taken **into** the endpoint, the second
taken **out** of it. Under that convention a **small** direction angle means the
two edges run nearly **straight through** the endpoint (they are near-collinear
and point opposite ways out of it), and a direction angle near `180°` means they
**double back** on each other (they point nearly the same way out of it, enclosing
a near-zero-area sliver).

> **"Direction angle" is not the "opening angle".** §7.6.2 uses *opening angle*
> for the **wedge** the two edges enclose at the vertex — the `θ` of the
> `t / sin(θ/2)` bisector identity (§7.6.2, "Intersecting the two offset lines").
> The two are supplements: `θ_wedge = 180° − θ_direction`. Every threshold in
> this section and in §7.6.2's shallow-opening exception is stated on the
> **direction** angle. Reading them as wedge angles inverts the dispatch — it
> would fire the shallow branch on a razor-pinched corner instead of a
> near-straight one.

Test the direction angle first and dispatch, in this order:

1. **Near-degenerate (direction angle within `EPS_ANG = 2°` of `0` or of
   `180°`).** No
   meet plane is well defined, so neither offset line is built: the near-collinear
   (small-direction-angle) case pushes straight out perpendicular to both edges by
   `max(first_off, second_off) / cos(θ_direction/2)`, and the doubled-back
   (direction angle near `180°`) case slides along the **second** edge of the pair
   by `max(first_off, second_off)`. This is the
   branch [§7.6.2's "Parallel and anti-parallel special cases"](07-06-02-offset-line-meet.md#collinear-ladder)
   describes and the
   box above warns about; it is the only branch that ever averages incident face
   normals, and it does so only when the sector has no single face to consult.
   The hand-off carries the **ordered** pair through unchanged, so the terminal's
   two sides can — and on a near-collinear terminal routinely do — land in
   *different* regime-1 branches: the sector whose two edges leave the endpoint on
   the **same** side has `θ_dir ≈ 180°` and slides, the sector whose edges leave on
   **opposite** sides has `θ_dir ≈ 0` and pushes perpendicular. Which of
   `(leg_prev, E)` and `(E, leg_next)` is which is decided by where the legs run
   *and* by the disk order, i.e. by the winding — reverse it and the two labels
   trade branches without a vertex moving. Do not hard-code either assignment; see
   §7.6.2's ["What varies within one vertex"](07-06-02-offset-line-meet.md#collinear-ladder).
   Note also that regime 1 returns **before** §7.5.2's span
   clamp: a regime-1 placement is never span-clamped, and the doubled-back half is
   guarded instead by [§4.1's slide clamp](04-ring-vert-placement.md#slide-clamp) against the *second*
   edge's length.
2. **Shallow (direction angle at least `2°` but under `SMALL_ANG = 10°`, *and* the
   sector has a face — i.e. the two edges are still nearly straight through the
   endpoint, just outside the degenerate band).** The two edge directions are
   close enough that their
   cross product is numerically fragile — small perturbations swing it wildly,
   and it can end up nearly square to the surface, which produces a visibly
   wrong perpendicular. So the sector face's normal is used **directly** as the
   plane normal for *both* offset lines. It is not sign-fixing an edge-cross
   product here; it *is* the normal. No sign test runs, because there is nothing
   ambiguous left to orient. When the sector has **no** face this regime is
   unreachable and the angle falls through to regime 3.
3. **Ordinary (direction angle at least `10°` and at most `180° − 2°`, or any
   direction angle in the non-degenerate band with no
   sector face).** The full construction of the pseudocode above: local normal =
   cross product of the two edge directions, **sign-fixed** against the
   orientation reference. This is the regime §7.5.1's argument and all of §7.8
   are about.

Regime 2 is easy to miss because it is invisible on the fixtures that motivate
this section — a terminal's leg and beveled edge typically turn well past `10°`
away from straight-through. It matters for near-collinear legs (a chain of
nearly-straight edges, a
high-segment-count circular profile) and it matters for §7.8 in one specific way:
**a mis-wound flank whose direction angle is under `10°` still collapses**,
because
regime 2 hands the perpendicular the mis-wound face's own normal, which already
points to the wrong side — the flip that regime 3 reaches via a failed sign test,
regime 2 reaches by construction. The two regimes agree on the *outcome* under
inconsistent winding; they differ only in how the normal is obtained.

Regime 2 also carries the whole weight of the skew resolution above, because
**it is the only branch that can make the terminal's two lines skew at all** —
regime 3's normal is perpendicular to both edge directions, so its two lines are
always coplanar and always cross. Regime 2's normal comes from the sector *face*,
which is not in general perpendicular to either direction, and that is what tips
the lines out of a shared plane.

Both the regime-2 *station* and the skew resolution are pinned by oracle
measurement, on two arms of the same fixture family at `8°` / `offset = 0.1`:

- the **station** — the sector-face normal puts the strip vert at `y = 1.52023`,
  where the edge-cross normal would put it at `y = 1.71876` — is asserted on
  [`Fixture::shallow_terminal_quad_pair_both_legs`](../../../bmesh-compat-tests/src/fixtures.rs),
  in the *running* arm
  `bevel_edge_shallow_terminal_skew_meet_takes_the_first_line_oracle`. (The
  single-leg [`Fixture::shallow_terminal_quad_pair`](../../../bmesh-compat-tests/src/fixtures.rs)
  carries the same station assertion, but inside the `#[ignore]`d cross-backend
  arm, so it is not what keeps the number honest day to day.)
- the **skew resolution** — one vert on its leg, the other exactly `offset` off
  `E` — needs *both* sectors shallow and non-planar and so is only assertable on
  the `_both_legs` variant.

Regime 2's **upper boundary** is fixture-pinned too, from the ordinary side: the
`10.5°` near-miss arm
(`bevel_edge_ordinary_direction_angle_terminal_just_past_small_ang`) shows the
same fixture one and a half degrees outside the band taking regime 3's edge-cross
station `1.54503` rather than the sector-face normal's `1.39721`, which is what
makes `SMALL_ANG = 10°` an exclusive bound by measurement rather than by
assertion.

> **Where the closest-points *midpoint* is genuinely the rule — and where it is
> not.** There is **no single project-wide skew convention**. Each site designates
> one of the two lines and takes the closest-approach point on it (or takes the
> midpoint); this guide states which, **per site**, and an implementor should read
> the site rather than generalise from a neighbour. The roll-up:
>
> - **The terminal leg meet (this section)** — the point on the **first** line,
>   where "first" means the **disk predecessor** of the pair. *Oracle-pinned* (see
>   the regimes discussion above).
> - **§7.6.2's junction meet, when the face-drop step does not run** (the sector has
>   no out-of-plane in-between edges, *or* either flanking offset is `0`) — the
>   point on the **first** line. **Not oracle-pinned**: at a terminal that gate is
>   always taken and *is* pinned, but the junction's own no-face-drop path has not
>   been measured separately. Treat it as the guide's reading, not as a measurement.
> - **§8.5.5.5's pass-1 parallel-offset proposals** (the "centreline seeds" pass;
>   the foot on the bounding edge's line) — takes the point on the **edge**'s line,
>   where that line is the **full original mesh edge** (through the edge's far
>   endpoint and the junction) and the companion parallel line runs through the
>   proposing boundvert in the direction of the *other* bounding edge (again the raw
>   endpoint-to-endpoint mesh-edge vector, not a trimmed or boundvert-anchored
>   direction). ***Oracle-pinned*** at a strongly-oblique valence-4 sharp junction:
>   with the two flanking proposals resolved by the closer-to-`v` tiebreak
>   (§8.5.5.5(f.5)), every placed centreline seed reproduces the measured BMesh
>   position. The measurement lives on the `oblique_valence4_flat_apex` fixture, via
>   the passing cross-backend A/B arms
>   `bevel_edge_square_grid_near_flat_ring_seed_diverges_even_segments_2` and
>   `bevel_edge_square_grid_near_flat_ring_parallel_offset_diverges_even_segments_4`.
>   Every sector of that fixture classifies **non-reflex**, so
>   what is pinned *there* is the non-reflex reach of the rule (near-flat sectors
>   included); the proposal does not run at a *reflex-classified* or **straight**
>   boundvert at all (§8.5.5.5(f.5) case 4), and those two suppressions are pinned
>   separately — on **both** backends, by running arms that assert the pass-2 seed
>   values and the *absence* of this rule's foot — under case 4's own measurement
>   blocks. It remains a *per-site* rule (it
>   names the edge's line directly) and is **not** claimed as an instance of the
>   terminal §7.5.1 "first = disk predecessor" rule — but the foot it places is now
>   measured, not merely asserted.
> - **§8.5.5.5's pass-2 two-arc meet** (the sector flanked by two arc starts; the meet
>   of `E`'s line with the line through the sector's two boundverts) — takes the point
>   on the **edge**'s line, the same designation as the pass-1 entry above and for the
>   same per-site reason. When the two lines are **skew** this is the closest-approach
>   point *on `E`*, never the midpoint of the closest pair; the `mid(B_i, B_{i+1})`
>   fallback belongs to the **(anti)parallel** case alone. **Not discriminated by
>   measurement**: every fixture reaching this branch is planar, and there the meet
>   fires *and* coincides with the midpoint (both boundverts sit `offset` from `E`'s
>   line on opposite sides), so the arm that reads the value cannot tell the two
>   outcomes apart — see §8.5.5.5(f.5)'s two-arc account.
> - **§8.2.2.1's arc `mid`** (the foot on `E`) — takes the point on the **edge**'s
>   line, on its own authority. Stated as a *per-site* rule; **not oracle-pinned as
>   an instance of the terminal rule** (§7.5.1 defines "first" by disk order, which
>   this site has no notion of) and not separately measured here.
> - **§8.2.2.1's degenerate-`mid` rescue, tier 2** (the meet of the two
>   disk-neighbour beveled edges' offset lines) — the point on the **first** line,
>   where "first" is the one anchored at the profile's own `start`, i.e. at the
>   boundvert on `E`'s **disk-predecessor** side. Unlike §7.6.2's junction meet this
>   site has **no face-drop stage at all**, so the first-line point is final rather
>   than provisional, and the midpoint is never taken. ***Oracle-pinned***, and the
>   pin is unusually sharp: on a mirror-symmetric junction the first and second feet
>   sit `0.089` world units apart and only the first reproduces BMesh, so the
>   designation is directly falsifiable (§8.2.2.1
>   ["Tier 2's meet is start-anchored"](08-02-02-01-profile-cell.md#tier2-start-anchored), §8.9.4.1). The
>   measurement lives on the `single_face_reflex_junction` fixture (driven through its
>   two-material decoration), via the passing cross-backend A/B arms
>   `bevel_edge_inner_miter_arc_small_offset_reflex_junction_two_material` — which
>   asserts the reference's own emitted vertex set is mirror-**asymmetric** *before*
>   comparing backends, so a symmetric reading of the skew pair fails it — and, for
>   the band placement that gets the cell here at all,
>   `bevel_edge_inner_miter_arc_band_threshold_straddles_ratio_eleven_reflex_junction_two_material`,
>   which brackets the `≈11.46` crossing from both sides. Like the §8.5.5.5 entry
>   above, the foot this site places is **measured, not merely asserted**.
> - **§7.6.2's junction meet, when the face-drop step *does* run** — the
>   **midpoint**, but only as an explicitly *provisional* point that is then
>   projected onto an in-sector face. It survives as the boundvert in exactly one
>   circumstance: when **no** candidate face's projection lands in-wedge, the
>   provisional midpoint stands as-is (see "The face-drop step").
> - **§8.5.5.5's patch-interior lattice** — the **midpoint**, as the final answer,
>   with no face-drop after it. Argued there from the geometry (two swept offset
>   lines that are symmetric peers, neither an edge to stay anchored to), not from
>   a code path.
>
> If you find a claim that an *offset-line meet* places a **final boundvert or
> strip vert** at the closest-points midpoint anywhere else in this document, it is
> a fossil of the retracted rule. (Statements that a *provisional* or *intermediate*
> point is the midpoint — §7.6.2's pre-drop point, and the worked examples that
> compute it — are correct and are not what this sweep is about.)

**Why the per-sector form matters only under inconsistent winding.** On a
consistently-wound mesh every incident face normal lies in the same hemisphere,
so the sector normal, any other incident face's normal, and their average all
pick the same branch, and the choice is unobservable. They part company exactly
when the two flank faces are wound *inconsistently* across the beveled edge, and
that parting is the whole mechanism behind the one-sided strip of **§7.8**.
Implement the per-sector form.

The decisive difference from §7.3 is the **normal used to build the
perpendicular**. §7.3 used *each adjacent face's own plane normal*, so the slide
stayed in that face's plane. The leg meet uses the **cross product of the two
edge directions** (`leg × E`), oriented to the surface side. On a planar, square
terminal — the symmetric cube edge of §7.4 — that local normal *coincides* with
the adjacent face normal and the leg leaves at a right angle, so the meet and the
§7.3 slide land on the same point: that is why §7.3 was never caught by the cube
A/B. On a **non-planar** terminal the local edge-cross normal tilts away from the
face plane and the legs arrive obliquely, so the meet sits where the beveled
strip actually has to land to stay flush with the leg — measurably off the §7.3
slide point (~0.1 mesh unit at `offset ≈ 0.3` on the valence-3 irregular corner
of [`Fixture::irregular_apex_junction`](../../../bmesh-compat-tests/src/fixtures.rs)).

## 7.5.2 The zero-offset span clamp

Because the leg carries offset 0, its offset line *is* the leg's own line, and the
meet can run **past the leg's far endpoint** — e.g. when the beveled edge's offset
line is nearly parallel to the leg, or when the offset is large relative to the leg
length, or at a reflex corner. That is geometrically wrong: a terminal strip vert
must not be flung beyond the unbeveled edge it is meeting.

**The clamp is stated on a projection, not on containment.** "Does the meet lie
outside the leg's span" is only a well-posed question for the strip vert that lands
*on* the leg — and by §7.5.1 exactly one of the two does. The strip vert **after**
`E` in disk order lands on `E`'s offset line, laterally `offset` away from the leg,
and is never inside the leg's segment in the set-containment sense. The clamp
parameter is therefore the **along-leg projection**:

<a id="span-clamp-band"></a>

```rust
/// Relative slack on *each* end of the span, as a fraction of the leg's own
/// length. The test is NOT a knife-edge at 0 and 1.
const SPAN_SLACK: f32 = 1.0e-4;

// `leg` is whichever of the two inputs carries offset 0 (at a terminal, always
// the leg; at a junction this clamp is inert unless a flanking offset is 0).
// `meet` is the §7.5.1 result — on the leg's line or on `E`'s offset line,
// whichever the first-line rule produced.
let leg_vec = leg.other_end() - endpoint;          // NOT normalised: its length
let leg_len_sq = dot(leg_vec, leg_vec);            // is the span being clamped to
let s_leg = dot(meet - endpoint, leg_vec) / leg_len_sq;  // fraction of the leg

if s_leg <= -SPAN_SLACK      { return endpoint; }        // nearer end = the endpoint
if s_leg >= 1.0 + SPAN_SLACK { return leg.other_end(); } // nearer end = the leg's far vert
meet                                                     // in span: keep the §7.5.1 meet
```

**The `1e-4` slack band, and why it is stated as a fraction.** The trigger is
*not* `s_leg ∉ [0, 1]`. The test tolerates the meet running a little past either
end before it fires: the vertex must be off the span by more than `1e-4` **of the
leg's own length** — an absolute distance of `1e-4 · |leg|` — at the endpoint end
or at the far end. Both comparisons are **non-strict** (`≤` / `≥`), so a meet
sitting exactly on a band edge *does* clamp; and because the band is expressed
relative to the leg, a short leg gets a proportionally short band and a long one a
long band. Three consequences worth carrying:

- The admissible interval is `(−1e-4, 1 + 1e-4)`, not `[0, 1]`. A meet at
  `s_leg = 1.00005` is **kept**, and lands slightly *past* the leg's far vertex.
- The band is symmetric, so it does not matter which end of the leg you measure
  the projection from; reading `s_leg` from the leg's other vertex just mirrors
  the interval.
- In `s_leg` the band is exactly `1e-4` by construction, whatever the leg's
  length; in world units it is `1e-4 · |leg|`, so on a unit-length leg it is
  twice as coarse as §4.1's `5e-5` slide-clamp gap. On the `0.99981`-long-leg
  fixture below that works out to about `1e-4` of world distance, and it shifts
  the flip point by about `2e-5` in the offset — small, but the same order as the
  resolution the sweep rows are quoted at, which is why those rows are a shape
  and not a set of regression targets.

> **Notation.** The along-leg projection is written `s_leg` throughout, *not* `s`.
> Elsewhere in this document `s` is the count of beveled edges meeting at a vertex
> (§7.6.1, §8.2 — a terminal is `s == 1`) and, in §8.8.4, the flank-sine ratio.
> The three are unrelated quantities.

Three properties make this the right statement, and each matters to an
implementor:

1. **It is well defined for both strip verts**, because a projection needs no
   containment. This is the whole reason the clamp is phrased this way rather than
   as "is the meet inside the segment".
2. **It is independent of which of the two closest-approach points the meet is.**
   The segment joining the two closest points of a skew pair is perpendicular to
   *both* line directions, so it is perpendicular to `leg_vec` in particular, and
   the projection `s_leg` is therefore **identical** whether you measure the point
   on the first line or the point on the second. An implementation may compute
   `s_leg`
   from the meet it already has, or from the along-leg parameter the
   closest-approach solve returns for the leg's line, and it will get the same
   number to floating-point noise. There is no third answer to worry about.
3. **The snap discards the lateral component.** When `s_leg` leaves the band the result
   is the leg's endpoint **itself**, a point *on* the leg — not the leg's endpoint
   pushed sideways onto `E`'s offset line, and not the meet slid back along `E`'s
   offset line. So the clamp can move the after-`E` strip vert **off** `E`'s offset
   line entirely: the "lands exactly `offset` from `E`'s line" property of §7.5.1 is
   a property of the *unclamped* meet only.

**Oracle-measured, on `Fixture::shallow_terminal_quad_pair_both_legs(8.0)`** (both
sectors shallow, both non-planar, both regime 2, leg length `0.99981`). Sweeping
the offset moves both strip verts up their legs in lockstep, and the two sectors'
projections agree to five decimals at every offset — property (2), observed:

```text
   offset   s_leg (both sectors)   after-E vert's distance from E's own line
   0.05     0.26268            0.05000   = offset      (unclamped)
   0.10     0.52534            0.10000   = offset      (unclamped)
   0.15     0.78802            0.15000   = offset      (unclamped)
   0.18     0.94562            0.18000   = offset      (unclamped)
   0.1890   0.99290            0.18900   = offset      (unclamped)
   0.1903   0.99974            0.19030   = offset      (unclamped — just inside)
   0.1910   CLAMPED            0.13777   = the leg endpoint's own distance
   0.30     CLAMPED            0.13777   ← both verts sit on their leg's far end
```

**Read the intermediate rows as a sweep, not as regression targets.** Only the
`0.10` and `0.30` rows are pinned by a test; the rest were sampled ad hoc and are
quoted to measurement noise (the `s_leg` column is collinear only to about `1e-5`,
which is f32 slop in the closest-approach solve, not a real departure from
linearity). Reproduce the *shape* and the flip point, not the last digit of an
intermediate row.

The flip happens where `s_leg` crosses `1 + 1e-4`, i.e. at `offset ≈ 0.19037` on
this fixture (`1.0001 / 5.2534`; the band adds about `2e-5` to the naive
`1 / 5.2534 = 0.190353`), and `s_leg` is linear in the offset
(`s_leg ≈ 5.2534 · offset` here). The `0.1903` and `0.1910` rows straddle the
flip under either reading, which is why the sweep still reads correctly, but a
fixture engineered to sit between `0.190353` and `0.190372` would resolve the
band and nothing else. Past the
flip **both** strip verts sit exactly on their own leg's far vertex, coincident
with it — including the after-`E` one, whose distance from `E`'s line drops from
`0.19` to the leg endpoint's own `0.13777`. That is property (3) in a number: the
clamped after-`E` vert is emphatically *not* on `E`'s offset line any more. The
`s_leg > 1` branch is pinned by
`bevel_edge_shallow_terminal_span_clamp_snaps_both_verts_onto_their_legs`; the
`s_leg < 0` branch is the same rule read the other way and is exercised — as a
topological outcome rather than as a coordinate sweep — by the mis-wound collapse
of §7.8.2, which is exactly an `s_leg < 0` snap to the endpoint.

The clamp is **per sector**: each strip vert is tested against *its own* adjacent
leg, and one may clamp while the other does not (the single-leg
`Fixture::shallow_terminal_quad_pair` at `3°` clamps only its shallow sector). When
both inputs carry nonzero offset the clamp is inert — but at a terminal exactly one
input, the leg, is always zero-offset, so wherever an offset-line meet is
*actually solved* at a terminal this clamp is armed on the leg side. That is
narrower than "wherever a terminal boundvert is placed": §7.5.1's **regime 1**
returns from the near-degenerate ladder before either offset line is built, so a
near-collinear terminal side never consults this clamp at all — its doubled-back
half is guarded by [§4.1's slide clamp](04-ring-vert-placement.md#slide-clamp) against the second edge's
length, and its straight-through half is unguarded (a perpendicular push has no
edge to run off). This
is the terminal analogue of the §7.6.2 **zero-offset overshoot guard** — in fact
the same mechanism, with the band stated once here — and is what
keeps an oblique or short-leg terminal from blowing up.

**It is armed on the meet, not on the terminal.** The clamp is a post-check
*inside* the offset-line meet, so it only exists where a meet ran. Under
`PERCENT` / `ABSOLUTE` the two `E`-flanking boundverts are placed by a plain slide
along the leg instead (§7.5.3) — no meet, hence no span clamp, and their overshoot
is caught by [§4.1's slide clamp](04-ring-vert-placement.md#slide-clamp), which lands them `5e-5` **short**
of the leg's far endpoint rather than exactly on it. So "a terminal's flanking
verts snap exactly onto the endpoint" is an `OFFSET` / `WIDTH` / `DEPTH`
statement, not a terminal-wide one, and the two `offset_type` families differ by
exactly the `5e-5` gap. §4.4.1's
[three-guard table](04-ring-vert-placement.md#three-overshoot-guards) records the same split in its
"gated by a parameter?" row.

> **Vacuity warning for anyone writing a regime test.** Once the clamp fires, the
> regime-2 and regime-3 normals both land past the span and snap to the *same* leg
> endpoint, so a clamped fixture cannot discriminate which normal — or which skew
> rule — was used. Keep discrimination arms strictly inside the span (`s_leg < 1`); at
> `8°` that means `offset < 0.19`.

## 7.5.3 `loop_slide`, `PERCENT`, and `ABSOLUTE` at a terminal

The terminal leg meet is an **offset-line meet**, so the per-mode behaviours track
§7.6.2 / §8.8 rather than §7.3's "rescale the perpendicular slide":

- **`loop_slide`** does **not** change the terminal strip verts' *placement recipe*
  — the §7.5.1 leg meet places each of them against its adjacent leg (on the leg's
  line at a planar terminal; at a non-planar one, on the leg's line for the strip
  vert *before* `E` and on `E`'s offset line for the one *after* it, per §7.5.1's
  first-line rule) in **both** flag
  states. This is the unconditional **case B** of the firing condition (§8.8.2.2):
  a terminal has only one beveled edge, so there is no two-strip meet-point for the
  flag to toggle between. The *recipe* is flag-independent — but the *position* it
  produces is **not** unconditionally identical on vs off. The leg meet consumes the
  beveled edge's **reconciled offset** (§7.6.4), and when the slide fires at an
  **irregular** junction at that edge's *other* end, the flank-sine ratio ≠ 1
  redistributes the offset (§8.8.4) and the change ripples down the edge to the
  terminal strip verts here, shifting them by a small amount (see §8.8.5 for the
  full account, including the ~3.5e-3 oracle ripple on the irregular-apex fixture).
  Only when the firing junction is **symmetric** (ratio `1`, width pass a no-op), or
  the beveled edge runs to no firing junction at all, do the terminal strip verts
  stay genuinely identical between on and off. **Caution for a unified
  implementation:** do **not** decide a terminal strip vert's placement by
  asking the case-(A) junction question ("`loop_slide` on *and* flanked by two
  beveled edges *and* exactly one silhouette leg?"). That question answers *no* at a
  terminal (one beveled edge, not two) and would drop the strip vert back onto the
  §7.3 perpendicular slide §7.5.1 replaced (a terminal has no §7.6.2 two-beveled
  meet-point to fall to). Terminal strip verts always take the §7.5.1 leg meet,
  regardless of the flag — but always from the **reconciled** offset, so the
  width-pass ripple still reaches them — see §8.8.2.2 and §8.8.5.
- **`PERCENT` / `ABSOLUTE`** drop the angle solve entirely at the terminal: the
  strip vert is placed by sliding a fixed distance **along the leg** (a fraction of
  the leg's length for `PERCENT`, the raw offset for `ABSOLUTE`), because those
  modes already define the offset as a length along an edge and there is no
  well-defined perpendicular to measure. This mirrors the §8.8.3 `PERCENT` /
  `ABSOLUTE` simplification at a junction. The vert on the `p` side slides by
  `E`'s left offset and the one on the `q` side by its right offset; under
  `PERCENT` those are fractions of `p`'s and `q`'s own lengths (§7.9.1, §7.9.3).
  `WIDTH` and `DEPTH` keep the leg meet, at the per-edge offset of §7.9.2.

So the **interior valence-3** terminal close (the foundational pin) creates **no**
new face and **no** on-edge vert — the corner is absorbed by the surviving third
face growing one side (§7.4) — but its two strip verts are placed by the §7.5.1 leg
meet, **not** the §7.3 perpendicular slide. (A **boundary** valence-3 terminal also
creates no new face and no on-edge vert, and its strip verts are likewise placed by
the leg meet; what it lacks is the absorbing face — §7.5's carve-out.) A *distinct* endpoint fill face, with
its on-edge verts, first appears only at valence ≥ 4. The terminal ring and its
leg verts are §7.5 and §8.3.0.1; the fill that closes it, at any valence and any
`segments`, is §8.3.0.2 (§8.3.0.2.2 for a boundary terminal), and a ring of two
boundverts takes no fill (§8.3.0.3).

The placement-before-surgery discipline of §6.4.1 applies here too: gather every
beveled edge's strip-vert frame from the **pristine** mesh, place all strip and
on-edge verts, and only then cut faces. With a single isolated edge there is no
adjacent-bevel interaction to protect against, but the discipline is what lets
the foundational code extend cleanly to junctions later.

## 7.5.4 The zero-length beveled edge — bevel it, and pin its boundverts to the endpoint

A beveled edge can have **coincident endpoints** — its two ends occupy the exact
same coordinate, so the edge has zero length and no direction. This only arises
from an already-degenerate input mesh (two coincident vertices joined by a real
edge), but it is a legal edge, the selection can name it, and the close is
**deterministic**, so parity requires reproducing it rather than refusing it.

**The rule is: do not decline.** It is tempting to filter such an edge out of the
bevel set up front — "a zero-length edge has no offset line, so there is nothing to
place it against, skip it." That is the wrong call. A zero-length beveled edge is
beveled like any other: it sheds a strip, its boundverts are minted, its faces are
built, and the mesh grows. The only thing special about it is **where its
boundverts land**, and that falls out of the same leg-meet construction (§7.5.1)
run on a degenerate input — no special decline branch, and no special placement
branch either.

**Why the boundverts collapse to the endpoint.** The §7.5.1 **dispatch is
unchanged**: there is no up-front decline branch and no special placement branch,
and the zero-length edge flows through the **same terminal leg-meet path** as any
other edge. What must change is *inside* the **numeric primitives** that path calls.
§7.5.1 builds an offset line entirely from the edge's direction, and the primitives
that do so — the **direction-angle test**, the **unit perpendicular** (a normalised
cross product), and the **two-line meet solve** — are all written for a direction
that actually *has* a direction. Handed a **zero** one, they behave as follows.

The first two route through the document-wide, **zero-returning** normalisation
([the floor](07-06-02-offset-line-meet.md#shared-normalise); a zero-length input is far below
`DIRECTION_FLOOR_SQ`), so what they get back is the **zero vector and a reported
length of `0`** — defined, not NaN. The meet solve is different again: it consumes
the flanking directions **raw**, never normalised ([the
arithmetic](07-06-02-offset-line-meet.md#two-line-solve-arithmetic)), so a zero-length edge hands it a
genuinely zero direction, its two lines' cross product is exactly the zero vector,
and the solve's **exact `== 0`** parallel test claims the pair before any quotient
is formed. Nothing in that chain produces a non-finite value.

So the failure mode to guard against is **not** a NaN; it is a **degenerate,
zero-direction "line"** flowing on as if it were a line. What each of these
primitives must do is recognise that input and resolve it to the **endpoint base
point**: an offset line with no direction is a single point, and every reading of
it must return that point. (The one spelling that *does* produce NaN here is an
unguarded `u / u.length()` in place of the floored normalisation — which this
document rules out everywhere, §7.6.2's [normalisation
box](07-06-02-offset-line-meet.md#normalise-arithmetic).) With that resolution in place the collapse is exact:

- The load-bearing fact is that the beveled edge's offset line has **zero direction
  and a base at the endpoint**. A zero direction means it is not a line at all: it
  degenerates to a **single point at the endpoint**. This is the mechanism that
  collapses the boundverts — the meet against a degenerate (point) line returns that
  point.
- The **unit perpendicular** and the **direction-angle test** are precisely the
  primitives that go vacuous here: derived from the edge direction, they normalise a
  zero vector and get the **zero vector** back, with a reported length of `0`. That
  is a defined answer, not a NaN — but it is not a *usable* one: a zero perpendicular
  pushes the base point nowhere and a zero direction has no angle to measure. An
  implementer who wires the untouched §7.5.1 primitives to this edge therefore gets a
  zero-direction line propagated into the meet, not the endpoint; and one who spells
  the normalisation as an unguarded division gets **NaN**. Resolving the degenerate
  input to the endpoint is what makes both readings land there — and since the offset
  line is already pinned to the endpoint by the point above, there is no sideways
  offset to push and no angle to measure.

When one of the two inputs to the meet-point solve is that degenerate point, there
is no genuine two-line intersection to compute. The solve falls back to the
**endpoint base point** — the point the degenerate input collapsed to. Both of the
strip verts the zero-length edge contributes at this endpoint therefore land
**exactly on the shared endpoint coordinate**, regardless of the first/second
disk-order designation that §7.5.1 uses to decide which offset line a normal strip
vert rides:

- The strip vert taken as the meet with the zero-length edge **second** would ride
  the neighbouring leg's line (leg first) — but the leg's line passes *through* the
  endpoint, and the closest approach on it to the collapsed point is the endpoint
  itself.
- The strip vert taken as the meet with the zero-length edge **first** would ride
  the zero-length edge's own offset line — which *is* the collapsed endpoint point.

Both readings return the endpoint. This is a **different degeneracy** from the
zero-offset span clamp of §7.5.2: that clamp fires when a *well-formed* meet runs
past the far end of a **leg** and snaps it back onto the leg's span; here the
beveled edge itself has no direction, so the meet never forms in the first place
and the fallback is to the **endpoint**, not to a leg endpoint. Do not route the
zero-length case through the §7.5.2 clamp — the trigger, the input that is
degenerate, and the point snapped to are all different. (It is also distinct from
the §7.5.2-adjacent regime-1 near-degenerate *direction-angle* dispatch of §7.5.1,
which handles two well-formed legs that run nearly straight or double back; there
the edge has a direction, here it has none.)

**Every other disk edge is placed normally.** Only the boundverts contributed by
the zero-length edge collapse. The unbeveled legs at each endpoint have ordinary
directions, so they receive ordinary **on-edge verts** slid the offset distance
along the leg (§7.5, `n ≥ 4` bullet), and their fill face is built as usual. The
collapse is local to the degenerate edge's own boundverts; it does not perturb the
rest of the corner.

**What the strip looks like.** Because a zero-length edge's *two* endpoints are at
the same coordinate, and the two boundverts at *each* endpoint pin to that
endpoint, **all four corners of the strip coincide** at the single shared point:

```text
        a well-formed edge strip              the zero-length edge strip
        (two distinct endpoints)              (endpoints A and B coincide)

     s0 ────────────────── s1                       s0 = s1
      │                    │                         = s2 = s3         (one point)
      │      strip quad    │                     all four corners at the
      │                    │                     shared endpoint coordinate
     s3 ────────────────── s2                     — a zero-AREA strip
      A                    B                          A ≡ B
```

The strip quad has zero area, but **no topology is dropped**: the two boundverts
per endpoint, the strip's edges, and its face are all created exactly as for a
non-degenerate edge bevel. The degeneracy is purely positional. A canonical
comparison that buckets coincident vertices (§9) will bucket the four coincident
boundverts to a **single vertex**, so the reported *vertex* count does **not**
reflect four distinct corners; but the **edge and face** counts still reflect a
fully-built strip.

**Counts (oracle-pinned).** On the flat-fan fixture whose rim vertex is moved onto
the fan apex so one spoke has zero length, beveling that lone zero-length spoke at
`offset = 0.2` grows the mesh from **8 V / 14 E / 7 F** (canonical, with the
coincident pair bucketed to one vertex) to:

- **14 V / 22 E / 9 F** at `segments = 1`, and
- **16 V / 25 E / 10 F** at `segments = 2`.

The non-degenerate spokes at the beveled endpoints take ordinary on-edge verts at
the offset distance and ordinary fills; only the zero-length spoke's own boundverts
collapse. An implementation that declines the edge instead returns the pristine fan
(7 F) — the wrong answer.

**For the implementor, in one line:** drop any up-front "zero-length edge → skip"
guard and route the edge through the **same** §7.5.1 leg-meet orchestration as any
other edge (no decline branch, no special placement branch), but give the numeric
primitives it calls — the direction-angle test, the unit perpendicular, and the
two-line meet solve — a **zero-direction → endpoint degenerate guard**: each must
resolve a zero-direction input to the endpoint base point rather than letting a
defined-but-vacuous zero direction propagate on as if it were a line, so that the
zero-length edge's offset line collapses to the single endpoint point and its
boundverts mint exactly there.

## 7.5.5 The two-spoke terminal

A terminal whose face-bearing disk (§7.2.1) holds only `E` and one other spoke
`o` has no legs to meet. Both of `E`'s faces then contain `o` as well: they meet
`v` along the same two edges, like the corner of a pillow.
`Fixture::quad_pentagon_shared_two_edges` beveled on `{0, 1}` has one at
vertex `1`. Its ring has three boundverts, placed by two pushes and one slide:

```rust
// Two-spoke terminal of beveled edge E at v; o is the other face-bearing spoke.
// left / right are E's offsets at v (OFFSET: both `offset`; other modes §7.9.1).
let dir = (E.other_vert(v).position() - v.position()).normalize();
let left_face  = E.face_before_at(v);   // the face whose corner at v arrives along E
let right_face = E.face_after_at(v);    // the face whose corner at v leaves along E

// Each strip vert is pushed square to E, into its own face's plane.
let start = v.position() + cross(dir, left_face.normal()).normalize()  * left;
let end   = v.position() + cross(right_face.normal(), dir).normalize() * right;
// The third boundvert slides along o by the left offset (§4.1's primitive).
let extra = slide_along(v, o, left);
// Ring order: start, (profile chain of E), end, extra.
```

Before and after are the senses of the disk walk of §7.6.2. Neither strip vert
is a meet, so §7.5.2's span clamp is never armed here; only the third boundvert
can reach §4.1's slide clamp. The pushes and the slide are the same in both
`loop_slide` states. The ring has three boundverts, so it is closed by
§8.3.0.2's three-boundvert rule with `extra` in the leg vert's place. At
`segments ≥ 2`, `E`'s far-end chain keeps the default profile plane: the
terminal-far-end plane override of §8.3.0.1 fires only where the disk has three
or more spokes. §7.9 gives the left and right offsets under the other
`offset_type` modes.

