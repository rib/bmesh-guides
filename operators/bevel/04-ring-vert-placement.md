# 4. Placing the ring verts (single segment, `OFFSET`)

For `offset_type == OFFSET` and a single segment, each ring vertex `r_i` is
placed on its edge `e_i`, slid back from the beveled vertex `v` toward `e_i`'s
**far** endpoint `A_i` by the offset distance:

```rust
// For each edge e_i incident to v, with far endpoint A_i:
//   direction from v toward the neighbour, unit length
//   ring vert sits `offset` along that direction from v.
fn ring_vert_position(v: Vec3, far: Vec3, offset: f32) -> Vec3 {
    let dir = (far - v).normalize();
    v + dir * offset
}
```

So `OFFSET` measures the offset as a **distance slid along each adjacent edge**.
Two adjacent edges that meet at `v` at a wide angle therefore produce a wide
chamfer face; two that meet at a narrow angle produce a narrow one. This is
exactly the dimension the other `offset_type` modes re-measure: `WIDTH` solves
for the slide distance that makes the **chamfer width** equal `offset`, `DEPTH`
the one that makes the perpendicular depth equal `offset`, `PERCENT` makes the
slide a fraction of `|A_i − v|`, and `ABSOLUTE` makes it a fixed slide
independent of angle. All four are derived from this same §4 slide in §4.3; the
plain slide above is the `OFFSET` case.

<a id="slide-clamp"></a>

## 4.1 The *slide distance* is clamped to the edge length — and *where* the clamped vertex lands

A ring vertex slid `offset` along `e_i` must not overshoot the far endpoint
`A_i`; if the slide distance exceeds `|A_i − v|` the ring vertex would land
beyond the neighbour, inverting the edge. (Landing *exactly* on `A_i` is the
boundary case, and — see property 2 below — it is deliberately left alone.) The
foundational case
assumes `offset` is small enough to fit on every incident edge (the caller's
responsibility, or the job of the `clamp_overlap` parameter, §4.4). But the
guard is **not** merely advisory, and it is **not** left to the caller: it is a
mandatory, fully-specified part of the slide itself, it fires routinely on
ordinary inputs by **two independent routes** (§8.3.0.1's `√2` leg slide, whose
knee is at only `1/√2` of the leg length; and §4.3's `WIDTH` / `DEPTH`
re-measurement, which can demand a slide longer than the edge from a small
offset on any profile), and it lands the clamped vertex at a **specific** point
that strict A/B comparison sees. Both the trigger and the landing point are
pinned below.

<a id="slide-primitive"></a>

**The guard lives in the slide primitive, not in any of its callers.** Every
placement in this operator that is phrased as "put a vertex a distance `d` from
`v` along edge `e`" — not just §4's vertex-mode ring verts — goes through one
shared primitive, and that primitive carries the guard. Write it once
and route every slide through it:

```rust
/// Absolute, in world units. NOT relative to the edge length, the offset, or
/// the mesh's overall scale.
const SLIDE_CLAMP_GAP: f32 = 5.0e-5;

/// The floor of the shared direction normalisation, stated on the *squared*
/// length. At or below it the normalisation yields a zero direction and
/// reports length `0` rather than dividing — which is what makes the
/// degenerate branch below land on `v` instead of producing a non-finite
/// coordinate. A squared length of `1e-35` is a length of about `3.2e-18`, so
/// in practice this branch means "the two endpoints are the same f32 point".
/// The *arithmetic* of that normalisation — a single reciprocal scaled into
/// all three components, guarded by a strict `>` on the squared length — is
/// stated once, in §7.6.2 under "The arithmetic, not just the floor".
const DIRECTION_FLOOR_SQ: f32 = 1.0e-35;

/// Place a vertex a distance `d` from `v`, along the edge that runs from `v`
/// to its far endpoint `far`.
fn slide_along_edge(v: Vec3, far: Vec3, mut d: f32) -> Vec3 {
    let toward_far = far - v;
    if dot(toward_far, toward_far) <= DIRECTION_FLOOR_SQ {
        return v;                         // no direction to slide along
    }
    let edge_len = toward_far.length();
    if d > edge_len {
        d = edge_len - SLIDE_CLAMP_GAP;   // land just SHORT of `far`
    }
    // One reciprocal, scaled into all three components — NOT
    // `toward_far / edge_len` per component. Same spelling as the shared
    // normalisation, for the same reason.
    let direction = toward_far * (1.0 / edge_len);
    v + direction * d
}
```

**Two shapes, one landing point.** The form printed above is the *early-return*
variant: it tests the squared length itself, returns `v` outright, and then
computes its own `edge_len`, so it never calls the shared normalisation at all.
The reference takes the other route — it hands the raw `far - v` to the
**shared, zero-returning normalisation** ([the floor](07-06-02-offset-line-meet.md#shared-normalise), whose
arithmetic is stated in §7.6.2 under [The arithmetic, not just the
floor](07-06-02-offset-line-meet.md#normalise-arithmetic)), which on a degenerate input yields a zero
direction *and reports a length of `0`*; the caller then clamps `d` to
`0 − SLIDE_CLAMP_GAP` and multiplies that negative distance by the zero
direction, which yields `v`. That length report is the whole reason the
reference needs no early return. An implementation that writes the division
literally, as printed above, must take the early return or it emits a
non-finite coordinate at exactly that input. Either shape is fine; landing
anywhere but `v` is not — and either way the *above-floor* arithmetic is the
same single-reciprocal scaling, which is separately observable (§7.6.2,
[the arithmetic](07-06-02-offset-line-meet.md#normalise-arithmetic)).

Four properties of that guard are load-bearing, and each is separately
observable:

1. **What is clamped is the *slide distance*, not the offset.** The clamp is
   applied at the moment of placement, to the one distance the one call was
   handed. Nothing upstream is rewritten: the operator's `offset`, the reconciled
   per-edge offsets (§7.6.4), the profile chain's width, the strip's other
   corners, and every *sibling* boundvert on the same corner all keep their
   un-clamped values. The clamp is therefore **local to a single vertex**. Its
   observable signature is exactly that: identical `V`/`E`/`F` counts, identical
   everything else, and one displaced vertex (or one mirror-symmetric family of
   them, where the fixture has several terminals doing the same thing). Do **not**
   implement it as a pre-pass that shrinks the offset — that is `clamp_overlap`
   (§4.4), a different mechanism with a different, global, footprint.

2. **The trigger is a strict `>` against the edge length.** `d > |A − v|` clamps;
   `d == |A − v|` exactly does **not**, and lands the vertex precisely on `A`. So
   the placement is *discontinuous* at `d = |A − v|`: approaching from below the
   vertex converges on `A`, and one representable step above, it jumps back by
   `SLIDE_CLAMP_GAP`. The jump is `5e-5` wide — far above float noise, and five
   whole buckets of the `1e-5` position grid the **exact** canonical comparison
   quantises to ([`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md), "Tolerance is a
   grid, not a metric"), so an exact comparison sees it. (The **tolerant**
   comparison, by contrast, matches within `1 quantum + 1e-4·|coordinate|` per
   axis, which is five quanta at coordinates of order `0.3` and eleven at
   coordinates of order `1` — so it absorbs a gap this size outright at the scales
   the worked fixtures use. Do not rely on the tolerant path to catch a wrong
   epsilon: it will catch the *gross* overshoot of omitting the clamp entirely,
   which is what the pinned arms measure, but not a near-miss on the constant.)
   Reproduce the strictness anyway; a `>=` test moves the boundary case by that
   same amount.

3. **The gap is absolute, not proportional.** The clamped vertex lands
   `SLIDE_CLAMP_GAP` short of `A` *in world units*, whatever `d`, `|A − v|`, the
   offset, or the model scale happen to be. Two consequences: (a) the landing
   point is **independent of how badly the slide overshot** — a slide that wanted
   `1.4·|A − v|` and one that wanted `100·|A − v|` land on the *same* point, so a
   parameter sweep past the knee produces a *constant* clamped position while the
   un-clamped answer keeps running away, which is the fingerprint of this guard in
   a measurement; and (b) on a mesh authored at a very small scale the gap is
   proportionally large, and on a very large one it is proportionally negligible.
   Do not "improve" it into a relative epsilon — the position is A/B-observable.

4. **A sub-tolerance edge inverts the guard — but a *directionless* one does
   not.** The behaviour below `SLIDE_CLAMP_GAP` has two regimes, and they land in
   different places:

   - **`DIRECTION_FLOOR < |A − v| < SLIDE_CLAMP_GAP`** (an edge shorter than
     `5e-5` but with a resolvable direction): the clamped distance goes
     **negative** and the vertex is placed on the *opposite* side of `v`, off the
     edge entirely, at `SLIDE_CLAMP_GAP − |A − v|` behind it. Reflected, not
     clamped.
   - **`|A − v|` at or below the direction floor** — squared length `≤ 1e-35`,
     i.e. length `≲ 3.2e-18`, which for f32 coordinates means the two endpoints
     are the *same point*: the direction collapses to zero, the negative distance
     multiplies a zero vector, and the vertex lands **exactly on `v`**. Not NaN,
     and not reflected behind `v`.

   So the reflection statement describes the *open* interval strictly between the
   two floors; at exactly zero the answer is "placed at `v`". The reference
   special-cases neither, and neither should an implementation aiming for parity
   — both fall out of the primitive as written above. Note that this is a
   degenerate *leg* or *incident edge* (this primitive is fed legs and
   vertex-mode incident edges); a zero-length **beveled** edge is a different
   construction with its own rule (§7.5.4).

**Which placements route through the primitive.** Anything phrased as a plain
slide along an edge, on either profile branch and at any `segments`:

- every ring vert of a **vertex-mode** bevel (§4, the subject of this section);
- the **leg verts** at a terminal — one per unbeveled leg **not adjacent** to the
  beveled edge, so `n − 3` of them at a valence-`n` terminal (§7.5's `n ≥ 4`
  bullet, §8.3.0.1). The two legs that *are* adjacent to the beveled edge carry
  no leg vert; their boundverts are the strip verts, placed by the leg meet. This
  is where the **profile-keyed** route reaches the guard, because §8.3.0.1 hands
  the leg verts — and only them — a slide distance lengthened by `√2`;
- the third boundvert that closes a **valence-2** terminal (§7.5.5). Only that
  point is a slide; the valence-2 terminal's two strip verts are pushed square
  to the beveled edge into their faces and do **not** route through the
  primitive;
- the two `E`-flanking boundverts at a terminal under **`PERCENT` / `ABSOLUTE`**,
  which replace the angle solve by a plain slide (§7.5.3);
- the **doubled-back** (`θ_dir ≈ 180°`) degenerate branch of the offset-line meet
  ([§7.6.2](07-06-02-offset-line-meet.md#doubled-back-slide)), which resolves a zero-area sliver sector by
  sliding along the **second** flanking edge of the ordered pair — so `far` is
  that edge's other endpoint and the clamp is measured against *its* length, not
  the first edge's. This branch is reached from the junction *and* from the
  terminal (§7.5.1 regime 1 hands its ordered pair straight to it), and it is the
  one place where getting the edge wrong changes the clamp's target as well as
  the slide's direction;
- the all-collinear fallback of the `loop_slide` silhouette solve (§8.8) — when
  *neither* flanking offset line meets the silhouette edge, the result is a plain
  slide along that edge. (`loop_slide`'s **`PERCENT` / `ABSOLUTE`** shortcut is
  the one placement in the operator that puts a point on an edge *without* going
  through the primitive: it interpolates or steps along the edge directly and is
  therefore **unguarded**. Faithful parity means reproducing that omission, not
  tidying it up.)

**Which placements do *not*.** The leg meet (§7.5.1) and the junction meet
(§7.6.2) are line-intersection solves, not slides; they can also run past a far
endpoint, but they are guarded by the **span clamp** of §7.5.2 (with the one
exception noted just above: a **regime-1** pair never builds an offset line, so
it is not a meet at all — its doubled-back half is a slide and takes *this*
clamp, and its straight-through half takes neither), which snaps the
result **exactly onto** the endpoint with no gap at all — and whose trigger is
not the mirror of this one either: it carries a
[relative slack band](07-05-terminal-endpoint.md#span-clamp-band) of `1e-4` of the leg's length at each
end, where this guard's `>` is exact. Two guards, two
different landing points, `5e-5` apart. §4.4.1
[tabulates all three](#three-overshoot-guards) "past the far endpoint" mechanisms
side by side; get the routing right or a terminal will be off by exactly the gap.

**The guard itself knows nothing about `profile`.** It is armed identically on
every profile branch and for every `profile_type`. What *is* profile-dependent is
the slide **distance handed to it** — §8.3.0.1's `√2` lengthening on the concave
(`profile < 0.25`) and custom branches — and that is the only **profile-keyed**
route by which the guard is reached at offsets that fit comfortably on the edge.
Read §8.3.0.1 for the resulting knee (`offset = |leg| / √2`) and the worked
numbers. It is a *reachability* asymmetry, not a rule asymmetry: do not gate the
clamp on the profile.

**And profile is not the only route in.** The `offset_type` re-measurement of
§4.3 is entirely profile-blind and reaches the same clamp from a *small*
`offset`: `WIDTH` divides by `|2·sin(φ_i)|`, so a sharp corner demands a slide
far longer than its own edges; `DEPTH` divides by `|cos(φ_i)|`, so a
near-straight corner does the same. Either can hand the primitive a `d_i` that
overshoots at an offset the user would call modest, on the round profile, at
`segments = 1`, with no concave or custom curve anywhere in sight. The practical
consequence for an implementation: **the clamp cannot be a concave-branch special
case.** It belongs in the primitive, where every route — profile-keyed or
`offset_type`-keyed — passes through it. §4.3's closing paragraph states the same
thing from the mode side.

The relationship between this per-edge guard and `clamp_overlap`'s global
collision clamp is pinned down in §4.4.1: this guard is the single-ended,
per-edge *subset* of what `clamp_overlap` guarantees.

## 4.2 The cap-vertex (segment count and parity)

With `segments == 1` the ring verts **are** the entire new vertex set for the
corner: the chamfer is flat and there is no interior cap vertex. (When
`segments` is even, multi-segment vertex bevel introduces a central cap vertex
at the corner; when odd, the central segment straddles the corner without one.
That parity handling is part of the multi-segment §8 stub and does not arise at
`segments == 1`.)

## 4.3 Measuring the slide from a non-`OFFSET` target (`offset_type`)

§4 places each ring vertex by sliding **a distance `d_i`** along its edge `e_i`
toward the far endpoint. For `offset_type == OFFSET` that distance is just the
raw `offset` (`d_i = offset`). The other four `offset_type` modes change
**nothing** about the surgery — same ring, same cap, same re-stitch — they only
change *how `d_i` is computed* from the `offset` value and the local corner
geometry. Each mode interprets `offset` as a different physical quantity and
solves for the slide distance that realises it. This subsection gives the exact
per-edge slide for each mode, for the single-segment vertex-bevel regime
(`affect == VERTICES`, `segments == 1`). Edge mode measures each beveled edge's
offset from its own dihedral angle and the spokes beside it instead, and under
`PERCENT` / `ABSOLUTE` it also changes how boundverts are placed: see §7.9.

Two quantities of the local corner geometry are needed. For a beveled vertex
`v` with incident edges `e_0 … e_(n-1)` and far endpoints `A_0 … A_(n-1)`:

- **The inward edge directions** `u_i = normalize(v − A_i)` — each a unit vector
  pointing from the neighbour back toward `v` along its edge.
- **The corner axis** `axis = Σ_i u_i` — the (un-normalised) sum of all the
  inward edge directions. It points roughly "out of the corner" along the
  average of the incident edges, and it is the reference direction the angle of
  each edge is measured against. (Its magnitude is irrelevant; only its
  direction is used, via an angle.) This is deliberately **not** the vertex
  normal — for a vertex bevel the averaged-edge axis is the geometrically
  meaningful corner direction, and a stored vertex normal can point somewhere
  the edges do not.

Let `φ_i` be the angle between the corner axis and edge `e_i`'s inward
direction:

```rust
// per incident edge e_i of the beveled vertex v
let u_i   = (v - far_i).normalize();        // inward along the edge
let axis  = incident_edges.map(|e| (v - far(e)).normalize()).sum(); // corner axis
let phi_i = angle_between(axis, u_i);        // 0..π, the edge's half-corner angle
```

`φ_i` is the per-edge analogue of the corner's *half-angle*, but only loosely:
it is the angle each edge makes with the **averaged-edge axis**, not with any
single neighbouring edge. On a *planar* symmetric corner — a 2-edge corner, or
a corner whose edges are all coplanar — every `φ_i` is equal and is exactly half
the pairwise opening angle between two adjacent edges, because the axis lies in
that plane and bisects the opening. That identity does **not** survive going to
3D. On a non-planar symmetric corner the axis-relative `φ_i` is genuinely
**larger** than half the pairwise opening, because the axis tilts out of every
edge pair's plane. The canonical case is the cube corner: all three edges make
`arccos(1/√3) ≈ 54.74°` with the axis `Σ uᵢ`, yet each pairwise edge opening is
`90°`, whose half is `45° ≠ 54.74°` (see §9's `offset_type` re-measurement pin,
which exploits exactly this discrepancy). So treat `φ_i` as the axis-relative
edge angle the slide formulas below are actually built on — exact as a true
half-opening only on the planar symmetric case, and merely a well-behaved
approximation of it otherwise. The two angle-based modes (`WIDTH`, `DEPTH`) use
`φ_i`; the two length-based modes (`PERCENT`, `ABSOLUTE`) do not.

**`WIDTH` — chamfer-width target.** `offset` is the straight-line **width** of
the chamfer measured across the corner. The chord between two ring verts that
each sit a distance `d` from `v` subtends `2·d·sin(half-angle)`, so to make that
chord equal `offset` the slide must be

```text
d_i = offset / |2 · sin(φ_i)|
```

A wide-open corner (`φ_i → π/2`, edges nearly straight through `v`) needs only
`d_i ≈ offset/2`; a sharp corner (`φ_i → 0`) needs a large slide to span the
same width, so `d_i` grows without bound as the corner closes. When the
denominator underflows (a degenerate near-straight or near-zero corner) the
slide is undefined; clamp to a tiny fraction of `offset` (a hundredth is the
established fallback) rather than dividing by ~0.

**`DEPTH` — perpendicular-depth target.** `offset` is the perpendicular distance
from the original corner `v` to the flat chamfer surface. The foot of the
perpendicular from `v` to the chord lies a distance `d·cos(half-angle)` away, so
to make that depth equal `offset`,

```text
d_i = offset / |cos(φ_i)|
```

Here it is the *near-straight* corner (`φ_i → π/2`) that blows up — sliding back
along an almost-straight edge barely changes the perpendicular depth — while a
sharp corner needs only `d_i ≈ offset`. The same near-zero-denominator clamp
applies.

**`PERCENT` — fraction of incident edge length.** `offset` is a percentage and
the slide is that fraction of **each incident edge's own length**, measured
per-edge:

```text
d_i = |A_i − v| · offset / 100
```

There is no angle term: a `25`-percent `PERCENT` bevel slides every ring vert a
quarter of the way along its edge regardless of corner shape, so unequal-length
incident edges get unequal slides. This is the one mode whose slide is naturally
**per-edge-length** rather than derived from a single corner target.

**`ABSOLUTE` — fixed slide distance.** `offset` is taken directly as the slide
distance along each incident edge, independent of both corner angle and edge
length:

```text
d_i = offset
```

For the bare foundational corner this is numerically identical to `OFFSET`
(`d_i = offset` either way). Per-element **bevel-weight** scaling (the
per-vertex/per-edge weight layers, an §8 stub) does *not* distinguish the
modes: as §8.7.3 establishes, the slide is linear in `offset` in every mode, so
prescaling the target and scaling the resolved slide are interchangeable —
whether you fold the weight in before or after solving makes no numerical
difference. The only genuine mode-dependence is the `offset_type`
re-measurement factor itself, not the order in which the weight is applied. At
the foundational level (no weights) treat `ABSOLUTE` as "slide exactly
`offset`, ignoring angle"; it is the mode that guarantees a uniform slide
distance on every edge even at an irregular junction.

**Per-edge vs per-corner.** `WIDTH` and `DEPTH` derive a per-**edge** slide
`d_i` from a per-edge angle `φ_i`, but all those angles share the single corner
axis, so on a symmetric corner they collapse to one common slide. `PERCENT` is
intrinsically per-edge (it reads each edge's length). `ABSOLUTE` and `OFFSET`
are the same on every edge by construction. In every mode the result is still
"one slide distance per incident edge fed into §4", so the ring/cap/re-stitch
surgery downstream is mode-agnostic.

**Clamping interaction (§4.1).** Whatever `d_i` a mode produces is still subject
to the [§4.1 edge-length guard](#slide-clamp): a ring vert must not overshoot its
far endpoint. The non-clamping condition is `d_i ≤ |A_i − v|` — the trigger is a
**strict** `>` (§4.1 property 2), so a `d_i` that resolves to exactly the edge
length is left alone and lands the vert precisely on `A_i`.
The angle modes make overshoot *easier* to hit — a sharp
corner under `WIDTH`, or a near-straight corner under `DEPTH`, can demand a
`d_i` far larger than the edge it rides on — so the foundational contract is the
same as for `OFFSET`: the placement above is the spec when `d_i` fits, and when
it does not, the §4.1 slide primitive lands the vert `5e-5` short of the far
endpoint (a fixed, absolute gap, independent of how far `d_i` overshot). The
mode's re-measurement therefore feeds the *same* primitive with the *same* guard;
there is no per-mode clamp. `PERCENT` with `offset ≤ 100` can never overshoot by
construction; `PERCENT` with `offset > 100` and any `ABSOLUTE`/angle slide can,
and is clamped exactly as `OFFSET` is. (`clamp_overlap`, §4.4, generalises this
to a *global* reduction of the offset itself — a different mechanism; §4.4.1
separates the two.)

This is the **second, profile-blind route** into the guard, and it is the reason
the guard cannot live on a profile branch. §8.3.0.1's `√2` lengthening reaches
the clamp from a *modest* offset only on the concave and custom profiles; the
`WIDTH` / `DEPTH` re-measurement here reaches it from a modest offset on **any**
profile, including the default round one, purely because the corner is sharp
(`WIDTH`) or nearly straight (`DEPTH`). An implementation that arms the clamp
only where §8.3.0.1 hands over a lengthened distance is correct on the concave
sweep and silently wrong on a sharp-corner `WIDTH` bevel.

## 4.4 `clamp_overlap` — limiting the offset so bevels never collide

`clamp_overlap` is a **global pre-pass on the slide distances**, run once before
any surgery, that reduces the *effective* offset just far enough that no ring
vert ever slides past a collision point on its edge. It changes nothing about
the ring/cap/re-stitch topology (§5–§6) and nothing about how each mode
*measures* its slide (§4.3) — it only scales the resolved offset down. When
`clamp_overlap == false` the offset is taken at face value and a too-large offset
is left to the per-edge degeneracy guard (§4.1) to keep from inverting an edge;
when `clamp_overlap == true` the offset is first reduced so that even the
degenerate case never arises, the whole bevel shrinking uniformly to fit.

This section gives the vertex-mode collision test. Edge mode applies the same
single factor, but finds its limit by a different test, per face rather than per
edge (§7.10).

### 4.4.1 Relationship to the §4.1 overshoot guard

§4.1 and `clamp_overlap` address overlapping failure modes but are **not** the
same mechanism:

- **§4.1 is a per-edge, single-ended floor on degeneracy.** It is the local
  guard that keeps *one* ring vert from sliding past *its own* edge's far
  endpoint (it fires on `d_i > |A_i − v|`, strictly — see
  [§4.1](#slide-clamp) property 2 for why the boundary case
  `d_i == |A_i − v|` is *not* clamped). It fires per edge, clamps only that edge's slide,
  and exists even when `clamp_overlap == false` — it is the minimum any
  implementation must do to avoid producing an inverted edge. It says nothing
  about a *second* bevel approaching from the far end of the same edge, nor about
  two ring verts of the same face crossing each other.
- **`clamp_overlap` is a global, two-ended, collision-aware reduction.** It
  computes, for every beveled edge, the offset value at which a collision would
  *first* occur — accounting for a second beveled vertex sliding in from the
  **other** end of that edge — takes the **minimum across all beveled verts and
  edges**, and if that minimum is smaller than the requested offset, scales
  **every** beveled vertex's slide down by the same factor. The result is one
  uniformly-smaller bevel, not a patchwork of per-edge clamps.

So §4.1's guard is a **subset** of what `clamp_overlap` guarantees on a single
isolated vertex (both prevent that vertex's own ring vert from overshooting its
edge), but `clamp_overlap` is strictly stronger in two ways the §4.1 guard does
not cover: it is **two-ended** (a bevel at the far endpoint of the edge eats into
the same edge length, halving the room each end gets), and it is **global and
uniform** (one shared reduction factor, so the whole beveled region stays
proportional rather than each corner clamping independently and warping the
shape). With `clamp_overlap == false`, §4.1 still runs as the last-resort
degeneracy floor; with `clamp_overlap == true`, the offset has already been
reduced enough that §4.1 typically has nothing left to clamp.

<a id="three-overshoot-guards"></a>

**Three guards say "not past the far endpoint", and they are all different.**
This is the single most confusable area of the operator, because the three fire
on overlapping inputs and produce landing points that differ by a small but
strictly A/B-visible amount. Route each placement to the right one:

| | §4.1 slide clamp | §7.5.2 span clamp | `clamp_overlap` (§4.4) |
|---|---|---|---|
| **What it guards** | a **plain slide** of a distance `d` along one edge | an **offset-line meet** (§7.5.1 / §7.6.2) whose result projects off the zero-offset leg's span | every slide distance in the whole operation |
| **Trigger** | `d > \|A − v\|`, strictly | the along-leg projection `s_leg` leaves `[0, 1]` **by at least a relative slack band** of `1e-4` at each end — non-strict, so a meet exactly on a band edge *does* snap; the exact test is in [§7.5.2](07-05-terminal-endpoint.md#span-clamp-band), and it is *not* a knife-edge at `0` and `1` | the requested offset exceeds the smallest collision offset anywhere |
| **What it changes** | that one call's slide distance | that one meet's result point | the offset, globally, before any surgery |
| **Where the vertex lands** | `\|A − v\| − 5e-5` from `v` — a fixed absolute gap **short of** `A` | **exactly on** `A` (or exactly on the corner vertex, at the `s_leg < 0` end) — no gap | wherever the reduced offset puts it; nothing is snapped |
| **Footprint** | one vertex | one vertex | the entire beveled region, uniformly scaled |
| **Gated by a parameter?** | no, always armed | no, but only armed where a *meet* placed the vertex — so at a terminal under `OFFSET` / `WIDTH` / `DEPTH`, and **not** under `PERCENT` / `ABSOLUTE`, which replace the flanking meets by plain slides (§7.5.3) and hence route them to the **slide** clamp instead | yes, on `clamp_overlap` |

The `5e-5`-versus-`0` distinction in the "where it lands" row is the one that
bites: a terminal that places its **leg** verts by the slide clamp and its
**flanking** verts by the span clamp puts the two families on *different* rules,
and an implementation that snaps both bodily onto the far endpoint is right about
the flanking verts and wrong by `5e-5` about the leg verts — five buckets of the
`1e-5` position grid the exact canonical comparison quantises to
([`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md), "Tolerance is a grid, not a
metric") on an otherwise-perfect mesh, which an exact comparison rejects.

And the `offset_type` row of the last line is the trap under the trap: under
`PERCENT` / `ABSOLUTE` those same flanking verts are **not** span-clamped at
all — they are plain slides, so they land `5e-5` short like the leg verts, not
exactly on the endpoint. The column that decides which guard applies is *how the
vertex was placed*, never *which family it belongs to*.

`offset_type` is not the only way a flanking vert leaves the span clamp's reach.
[§7.6.2's near-degenerate ladder](07-06-02-offset-line-meet.md#collinear-ladder) — reached from the junction
and from §7.5.1's regime 1 alike — also places its point *without* solving an
offset-line meet, so it is likewise outside the span clamp on every
`offset_type`. Its doubled-back half is a plain slide and lands in the **§4.1**
column (`5e-5` short of the **second** flanking edge's far endpoint); its
straight-through half is a perpendicular push and appears in **no** column, since
it has no edge to overshoot. So "a boundvert placed at a terminal is span-clamped"
is false in two independent ways, and both of them land on the §4.1 side of the
`5e-5`.

### 4.4.2 The vertex-bevel collision offset

For single-segment vertex bevel the only collision that can occur is on a
**beveled edge** — an edge incident to a beveled vertex — where a ring vert
slides inward from each beveled endpoint. (Adjacent ring verts of the same
incident face cannot cross independently of this: in the single-segment vertex
case they ride two *different* edges of the corner, and each is bounded by its
own edge's collision offset, so pinning the per-edge collision is sufficient.)

Consider a beveled edge `A` between endpoints `a` and `b` of length
`L = |b − a|`. As the requested offset `t` grows from 0, the ring vert that edge
`A` contributes at the `a` end slides inward at a per-offset **rate** `k_a` — the
slide distance per unit offset, which is exactly the `offset_type` factor of
§4.3 (`k_a = 1` for `OFFSET`/`ABSOLUTE`; `k_a = 1/|2·sin φ|` for `WIDTH`;
`k_a = 1/|cos φ|` for `DEPTH`; `k_a = L/100` for `PERCENT`). If `b` is **also** a
beveled vertex, its ring vert on `A` slides inward from the `b` end at rate
`k_b`; if `b` is not beveled, `k_b = 0`. The two ring verts collide when the sum
of their slides equals the edge length:

```rust
// per beveled edge A = (a, b), length L:
//   k_a = the offset_type slide rate at the a end (§4.3)
//   k_b = the slide rate at the b end if b is beveled, else 0
// the two ring verts have slid k_a*t and k_b*t toward each other;
// they meet when k_a*t + k_b*t == L.
fn edge_collision_offset(length: f32, k_a: f32, k_b: f32) -> f32 {
    let k_sum = k_a + k_b;
    if k_sum <= 0.0 {
        f32::INFINITY // no slide on this edge -> no collision, never limits
    } else {
        length / k_sum
    }
}
```

`edge_collision_offset` is the largest offset this single edge can tolerate. The
global clamp is then:

```rust
// gather the collision offset of every beveled edge of every beveled vertex,
// take the smallest, and only reduce if it is below the requested offset.
fn clamp_factor(requested_offset: f32, edges: &[(f32, f32, f32)]) -> f32 {
    let min_collision = edges
        .iter()
        .map(|&(length, k_a, k_b)| edge_collision_offset(length, k_a, k_b))
        .fold(f32::INFINITY, f32::min);
    if min_collision < requested_offset {
        min_collision / requested_offset // < 1: shrink everything by this
    } else {
        1.0 // requested offset already fits everywhere
    }
}
```

When `clamp_factor < 1`, **every** beveled vertex's resolved slide `d_i` is
multiplied by it (a single uniform scale), and the effective offset becomes
`requested_offset · clamp_factor = min_collision`. Because every `d_i` is itself
`k_i · requested_offset`, scaling all of them by `min_collision /
requested_offset` is identical to recomputing the whole bevel at the smaller
offset `min_collision` — which is why the clamp can be applied as a flat
post-multiply on the already-resolved slides rather than re-running §4.3.

The decisive contrast with `clamp_overlap == false`: with the flag off, the slide
on edge `A` is `k_a · requested_offset` regardless of what happens at the far
end, so two bevels sliding in from both ends of a short shared edge **cross past
each other** (each individually still satisfies §4.1's single-ended floor as long
as it doesn't pass its *own* far endpoint, which it need not, since the far
endpoint is being consumed by the other bevel). With the flag on, the shared
edge's `edge_collision_offset = L / (k_a + k_b)` caps the offset so the two ring
verts meet exactly, never overlapping.

### 4.4.3 Worked example: two adjacent cube corners on a shared edge

Take the unit-ish cube fixture (each vertex at `±1`, so every edge has length
`L = 2`) and bevel the **two endpoints of one edge** — say verts `0` and `1`,
which share edge `{0,1}` — in a single call, `offset_type == OFFSET` (so every
slide rate `k = 1`), `offset = 1.5`.

- **The shared edge `{0,1}`** has both endpoints beveled, so `k_a = k_b = 1` and
  `edge_collision_offset = L / (k_a + k_b) = 2 / 2 = 1.0`.
- **Every other incident edge** of verts `0` and `1` (e.g. `{0,3}`, `{0,4}`,
  `{1,2}`, `{1,5}`) has only its near endpoint beveled, so `k_b = 0` and
  `edge_collision_offset = L / 1 = 2.0`.
- The global minimum is `min(1.0, 2.0, …) = 1.0`.

With `offset = 1.5 > 1.0`, the clamp engages: `clamp_factor = 1.0 / 1.5 ≈
0.667`, so the **effective** offset is `1.5 · 0.667 = 1.0` on *every* beveled
edge — not just the shared one. The two ring verts on edge `{0,1}` therefore each
slide exactly `1.0` from their respective ends and meet precisely at the edge's
midpoint `(0, −1, −1)`; the ring verts on the unshared edges also slide `1.0`
(down from the `1.5` they would have taken unclamped), keeping the whole
two-corner bevel proportional.

With `clamp_overlap == false` and the same `offset = 1.5`, each ring vert on
`{0,1}` slides `1.5` from its end. From `a = (1,−1,−1)` toward `b = (−1,−1,−1)`
that lands the `a`-side ring vert at `(1 − 1.5, −1, −1) = (−0.5, −1, −1)`; the
`b`-side ring vert lands at `(−1 + 1.5, −1, −1) = (0.5, −1, −1)`. The two have
**crossed past each other** (the `a`-side vert is now *beyond* the midpoint on
`b`'s side and vice-versa), producing a self-overlapping, inverted cap region on
that edge. Neither vert has passed its *own* far endpoint, so §4.1's single-ended
guard does not catch this — it is exactly the two-ended collision `clamp_overlap`
exists to prevent.

So at `offset = 1.5` on the shared-edge pair, `clamp_overlap == true` and
`clamp_overlap == false` produce **observably different** geometry: a clean
meet-at-the-midpoint bevel versus a crossed-over self-overlap. That difference is
the contrast pinned by the A/B scaffold (§9). Note that at a *single* beveled
vertex the same machinery reduces to "don't overshoot your own edge": with only
one end beveled, `k_b = 0` and `edge_collision_offset = L`, so `clamp_overlap`
only changes the result once `offset > L`, essentially where §4.1's guard would
have fired anyway — which is why the meaningful clamp contrast needs *two* bevels
sharing an edge. ("Essentially", not "exactly": the two do not agree on the
resulting *position*. `clamp_overlap` scales the offset down to `L`, landing the
ring vert on the far endpoint; §4.1 leaves the offset alone and lands it `5e-5`
short. So the pair is distinguishable even at a single vertex — just not by
topology, and not above a tolerant comparator's band. See §4.4.1's
[three-guard table](#three-overshoot-guards).)
