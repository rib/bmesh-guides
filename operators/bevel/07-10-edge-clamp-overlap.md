# 7.10 `clamp_overlap` in edge mode

With `clamp_overlap` set and `affect == EDGES`, the operator computes one **limit**
offset from the unmodified mesh before it places any boundvert. If the requested
`offset` is larger than the limit, every beveled edge's offsets are scaled down
so that the bevel is built at the limit (§7.10.2).

The limit is the smallest value found by visiting every spoke of every vertex in
the bevel set (§7.10.1). Each visit looks at one face and asks at what offset
two placements inside that face would meet, or a strip corner would slide off
the end of an unbeveled edge. This is a different test from vertex mode's
two-ended edge collision (§4.4.2). Under `PERCENT` and `ABSOLUTE` the visits run
a coarser test instead (§7.10.3).

## 7.10.1 The visits

The **bevel set** is every endpoint of a beveled edge. At each vertex `v` in it,
visit each face-bearing spoke `s` (§7.2.1), beveled or not; wire edges are not
visited. "Before" and "after" are the senses of
[§7.6.2's disk walk](07-06-02-offset-line-meet.md#disk-walk-sense). A visit
reads this neighbourhood:

| Name | What it is |
|---|---|
| `w` | the far end of `s` |
| `f` | the face whose corner at `v` leaves along `s` |
| `near_neighbour` | the spoke after `s` in `v`'s disk walk: the edge `f`'s corner at `v` arrives along |
| `far_neighbour` | if `w` is in the bevel set, the spoke before `s` in `w`'s disk walk; otherwise `f`'s other edge at `w`. On consistently wound faces both are `f`'s other edge at `w` |
| `t(e)` | the offset of edge `e`: §7.9.1's value times `e`'s bevel weight (§8.7.3); `0` for an unbeveled edge, and `0` for `far_neighbour` when `w` is outside the bevel set |
| `angle_at_v` | the corner angle between `s` and `near_neighbour` at `v` |
| `angle_at_w` | the corner angle between `s` and `far_neighbour` at `w` |

The two angles are unsigned 3D angles between the edge directions, in
`[0°, 180°]`. Under `OFFSET`, `WIDTH` and `DEPTH` an edge's offset is the same on
both its sides and at both its ends, so it does not matter which side `t` reads.
A beveled edge whose weight is `0` has `t = 0` and counts as unbeveled in this
section, except in §7.10.3.

A visit sets no limit when `near_neighbour` or `far_neighbour` is `s` itself (an
endpoint with one face-bearing spoke), or when `offset` is `0`. If `w` is outside
the bevel set and `s` has no face `f`, the visit sets no limit either. If `w` is
in the bevel set and `s` has no face `f` (an unbeveled boundary spoke whose open
side follows it), `near_neighbour` is the spoke across the open fan's faceless
gap step (§7.6.1.1) and only the corner reach below applies. Beveled edges are
manifold (§2.1), so a visit of a beveled spoke always has its `f`.

[![The perpendicular feet of x_near and x_far lie a quarter of the way from opposite ends of 1–2 at d = 0.375. They coincide at the midpoint at d = 0.75.](../../assets/illustrations/corner-reaches-light.webp)](../../assets/illustrations/corner-reaches-light.webp)

*Both views show the same visit on the cuboid’s unmodified 2 × 1.5
face `f` on the −z side (§7.10.5). From +Z, follow 0 → 1 → 2 → 3 → 0
clockwise. Spoke `s` runs up from `v = 1` to `w = 2` with `f` on its
right. The near neighbour is 0–1 and the far neighbour is 2–3.
Bevel all four edges with unit weight under `OFFSET`. The dashes
show the three lines offset inward by `d`. Follow each cross left
to its perpendicular foot on `s` (a ring). The spans on the left
measure `meet_near` up from 1 and `meet_far` down from 2. Both
corners are right angles, so each reach equals `d`. Above,
1.5 − 2 × 0.375 = 0.75 remains between the feet. Below, the two
crosses coincide and the reaches cover the whole spoke
(0.75 + 0.75 = 1.5).*

<details markdown>
<summary>Text diagram</summary>

```text
   one visit: spoke s from v up to w; the face f lies to the right of s

         w +-----------------------------  far_neighbour
           |        :
           |        x_far      x_far: where s's offset line meets
           |        :                 far_neighbour's offset line
         s |        :   f             (far_neighbour itself if its t is 0)
           |        :
           |        x_near     x_near: likewise for near_neighbour
           |        :
         v +-----------------------------  near_neighbour
                    ^
                    s's offset line, t(s) inside f

   meet_near: distance along s from v to the foot of x_near
   meet_far:  distance along s from w to the foot of x_far
```

</details>

A visit's limit is the smallest of up to three candidates: the corner reach and
one slide per side.

**Corner reach.** Inside `f`, `s`'s offset line meets `near_neighbour`'s offset
line at `x_near`, and the foot of `x_near` on `s` lies `meet_near` from `v`;
`meet_far` is the same measured from `w`. When `meet_near + meet_far` reaches
`|s|`, the two meets coincide: a beveled `s`'s strip has shrunk to a point in
`f`, or, on an unbeveled `s`, the strip corners its two beveled neighbours slide
along it have met. Every distance here is proportional to `offset`, which turns
that condition into a limit.

**Slides.** When `s` is beveled and a neighbour is not, the strip corner of `s`
in `f` slides along that neighbour, and reaches the neighbour's far end when
`t(s)` equals that end's distance from `s`'s line. If the neighbour runs straight
on from `s`, the measurement continues along `f`'s boundary until the boundary
turns, so a straight continuation of `s` sets no limit of its own.

```rust
fn visit_limit(visit: &Visit, offset_type: OffsetType, offset: f32) -> Option<f32> {
    if offset == 0.0 || visit.near_neighbour == visit.spoke || visit.far_neighbour == visit.spoke {
        return None;
    }
    if matches!(offset_type, OffsetType::Percent | OffsetType::Absolute) {
        return shared_neighbour_limit(visit, offset_type, offset); // §7.10.3
    }
    [
        corner_reach_limit(visit, offset),
        slide_limit(visit, Side::Near, offset),
        slide_limit(visit, Side::Far, offset),
    ]
    .into_iter()
    .flatten()
    .reduce(f32::min)
}

// How far along the spoke, from the corner, the spoke's offset line meets the
// neighbour's (or the neighbour itself when its offset is 0). A corner whose
// sine is exactly 0 contributes 0.
fn meet_along_spoke(spoke_offset: f32, neighbour_offset: f32, corner_angle: f32) -> f32 {
    let sine = corner_angle.sin();
    if sine == 0.0 {
        return 0.0;
    }
    (neighbour_offset + spoke_offset * corner_angle.cos()) / sine
}

fn corner_reach_limit(visit: &Visit, offset: f32) -> Option<f32> {
    let spoke_offset = visit.offset_of(visit.spoke);
    let meet_near = meet_along_spoke(spoke_offset, visit.offset_of(visit.near_neighbour), visit.angle_at_v);
    let meet_far = meet_along_spoke(spoke_offset, visit.offset_of(visit.far_neighbour), visit.angle_at_w);
    let reach = meet_near + meet_far; // at the requested offset
    if reach <= 1e-6 {
        return None; // the meets move apart, or barely move
    }
    let limit = offset * visit.spoke.length() / reach;
    (limit > 1e-6).then_some(limit)
}

fn slide_limit(visit: &Visit, side: Side, offset: f32) -> Option<f32> {
    let spoke_offset = visit.offset_of(visit.spoke);
    let neighbour = match side {
        Side::Near => visit.near_neighbour,
        Side::Far => visit.far_neighbour,
    };
    if spoke_offset <= f32::EPSILON || visit.offset_of(neighbour) != 0.0 {
        return None;
    }
    let height = height_past_straight_run(visit, side)?;
    Some(height * offset / spoke_offset)
}
```

`f32::EPSILON` is `1.19e-7`. The `!= 0.0` test is exact: it asks whether the
neighbour carries any offset at all.

`height_past_straight_run` walks `f`'s boundary away from `s`, starting on the
neighbour. Each step turns onto one more edge; the walk adds that edge's length
times the sine of the total turn so far, and stops once the total turn is at
least `1e-4` radians. On a planar `f` the result is the distance from `s`'s line
to the far end of the last edge walked.

```rust
fn height_past_straight_run(visit: &Visit, side: Side) -> Option<f32> {
    let face = visit.face?; // a spoke with no face after it has no slide limit
    // Each item: an edge of f, and the turn from the previous edge onto it.
    // The first edge is the neighbour, entered from s at the visit's corner;
    // later edges continue in f's loop order (backward on the near side,
    // forward on the far side), entered at f's interior angle there.
    let walk = match side {
        Side::Near => face.walk_back_from(visit.near_neighbour, PI - visit.angle_at_v)?,
        Side::Far => face.walk_on_after(visit.spoke, PI - visit.angle_at_w)?,
    };
    let mut total_turn = 0.0;
    let mut height = 0.0;
    for (edge, turn) in walk {
        total_turn += turn;
        height += edge.length() * total_turn.sin();
        if total_turn >= 1e-4 {
            break;
        }
    }
    Some(height)
}
```

In its own loop order `f` runs from `near_neighbour` through `v` and `w` onto
`f`'s next edge, so the near side walks backward and the far side forward, both
away from `s`. On the far side the first edge walked is `f`'s edge after `s`,
which is `far_neighbour` on consistently wound faces. This section assumes
consistently wound faces; how the visits read the inconsistently wound flanks
of §7.8 is not pinned.

### What each part bounds

Each beveled edge is visited from both its ends, so each of its two faces is
seen once as `f`. Read against the configurations an edge bevel meets:

| Configuration in `f` | Part that bounds it | Limit under `OFFSET` |
|---|---|---|
| `s` beveled, a neighbour unbeveled (an isolated edge or a terminal) | slide on that side | distance of the neighbour's far end from `s`'s line (of the turning corner, if the neighbour continues `s`) |
| `s` beveled, both neighbours unbeveled and converging (a narrowing flank) | corner reach | where `s`'s offset line meets both neighbours at one point |
| `s` an unbeveled leg at a terminal, `near_neighbour` the beveled edge | corner reach with `t(s) = 0` | distance of `w` from the beveled edge's line |
| `s` beveled at a junction, `near_neighbour` beveled too | corner reach | from `meet_near` and `meet_far` with both offsets |
| `s` beveled or not, both neighbours beveled | corner reach | with `s` unbeveled, `\|s\| / (1/sin angle_at_v + 1/sin angle_at_w)` |

At a terminal of a beveled edge `E`, the two legs are not covered alike:

- The leg **after** `E` in the terminal's disk walk is bounded only by `E`'s
  near-side slide from that terminal, unless the leg's far end is itself in the
  bevel set.
- The leg **before** `E` is bounded twice. Its own visit has `E` as
  `near_neighbour`, and its corner reach gives `|leg| · sin(angle_at_v)`. `E`'s
  far-side slide, from `E`'s other end, bounds it again.

The two bounds on the leg before `E` agree unless the boundary walk continues
past a straight run, and only the slide walks. So a leg before `E` that runs
nearly straight on from `E` sets a limit close to zero, while the same leg after
`E` is walked past (§7.10.5).

## 7.10.2 Applying the limit

```rust
fn clamp_offsets(bevel: &mut EdgeBevel) {
    let offset = bevel.offset();
    let smallest = bevel
        .bevel_set()
        .flat_map(|v| v.face_bearing_spokes().map(move |spoke| Visit::new(v, spoke)))
        .filter_map(|visit| visit_limit(&visit, bevel.offset_type(), offset))
        .fold(offset, f32::min);
    if smallest < offset {
        bevel.scale_every_edge_end_offset(smallest / offset); // both sides, every edge end
        bevel.set_offset(smallest);
    }
}
```

`visit_limit` takes §7.10.3's branch under `PERCENT` and `ABSOLUTE`.

- **One factor.** The clamp fires only when the smallest visit limit is strictly
  below `offset`. Every edge-end offset is scaled by the same factor, so the
  whole bevel shrinks uniformly.
- **The bevel at the limit.** Every §7.9.1 offset and every weight product is
  linear in `offset`, so the scaled offsets are the ones a bevel at
  `offset = limit` computes, and every later reader of `offset` sees the limit:
  the chords of §7.9.3, the `loop_slide` slides of §8.8.3 under `PERCENT` and
  `ABSOLUTE`, and the outer miter's fallback step (§8.9.2). `spread` is a
  separate parameter and is not scaled. A clamped bevel therefore equals the
  unclamped bevel at `offset = limit`, up to float rounding.
- **Before the width reconciliation.** The visits read the spec offsets, and the
  clamp runs before any boundvert is placed. §7.6.4 then reconciles from the
  clamped specs. Its results are not checked against the limit, so a reconciled
  offset can exceed it: §7.6.4.3's apex offset `O · (1 + r) / (1 + r²)` is above
  the clamped spec `O` whenever the flank-sine ratio `r` lies in `(0, 1)`.
- **No segment, fill, slide or miter term.** The visits read neither `segments`
  nor `vmesh_method`, `loop_slide`, the miters or the profile. The limit is the
  same at every segment count and with either fill. On the sheared cuboid
  below, corner `0`'s junction limits at `1.019804` at one segment, at two
  segments with `ADJ` or `CUTOFF`, and with an outer `ARC` miter.
- **The unclamped regime.** When `offset` is at or below the limit, the clamp
  changes nothing: the mesh equals the bevel with `clamp_overlap` off.
- **The guards stay armed.** §4.1's slide clamp and §7.5.2's span clamp run as
  usual. At the limit a collision is reached exactly: a strip vert whose meet ran
  off its leg now lands on the leg's far end, inside the span clamp's band. Where
  every collision in a bevel is a strip vert running off a leg that the span
  clamp would catch, the clamp changes nothing observable. On `Fixture::cube()`
  the isolated edge `{0, 1}` limits at `2`, the distance of each leg's far end
  from the edge, and unclamped the span clamp lands the strip verts on those same
  far ends, so the two meshes are equal at every `offset` up to `3`.

## 7.10.3 `PERCENT` and `ABSOLUTE`

Under these two modes a visit computes neither the corner reach nor the slides.
It sets a limit only when both of `s`'s neighbours are beveled: `near_neighbour`
is beveled, `w` is in the bevel set, and `far_neighbour` is beveled.

| Mode | Limit |
|---|---|
| `PERCENT` | `50` (percent) |
| `ABSOLUTE` | `\|s\| / 2` |

These are the offsets at which two strip corners sliding along `s` from its two
ends, as these modes place them (§7.5.3, §7.9.3), would meet. The test reads no
offsets and no weights, and the limit is compared with the raw `offset`. `s`
itself need not be beveled, and the visit needs no face `f`. "Beveled" here is
the edge's selection, so a beveled edge with weight `0` still counts.

Nothing else is tested. A strip running off a leg, or a junction whose beveled
edges have no beveled neighbours on a common face, never clamps under these
modes. Corner `0`'s three-edge junction on the sheared cuboid has no face in
which both neighbours of an edge are beveled, and it does not clamp under
`PERCENT` at any value up to `99` or under `ABSOLUTE` up to `2`.

## 7.10.4 How the limit composes with `offset_type` and weights

- **`OFFSET`, `WIDTH`, `DEPTH`.** The visits read the mode's per-edge offsets
  (§7.10.1), so the limit moves with the mode. Edge `{6, 7}` of the sheared
  cuboid below (`θ_E = 78.690°`, §7.9.1) limits at `1.019804` under `OFFSET`,
  `1.293090` under `WIDTH` (its offset is `offset / 1.26795`) and `0.788658`
  under `DEPTH` (`offset / 0.77334`).
- **Weights.** The visits read the weighted offsets (§7.10.1) and the factor
  scales them (§7.10.2): weight inner, clamp outer. Edge `{6, 7}` at weight
  `0.5` limits at `2.039610`, twice its unweighted limit.
- **`PERCENT` and `ABSOLUTE` with weights.** §7.10.3's test does not see the
  weights. The opposite pair below limits at `50` under `PERCENT` and at `1.0`
  under `ABSOLUTE` at weight `0.5` as at weight `1`. A weighted `PERCENT` bevel
  at `offset = 60` is clamped by `50 / 60` even when its weighted slides would
  never meet.

## 7.10.5 Worked limits

On `Fixture::sheared_cuboid([1.0, 0.75, 0.5], [0.3, 0.2])` (corner `0 = (1,
−0.75, −0.5)`, the `+z` corners shifted by `(0.3, 0.2)`), under `OFFSET` unless
stated:

| Beveled edges | Visit that sets the limit | Limit |
|---|---|---|
| `{6, 7}` | `s = {6, 7}` at `6`, `f = [3, 2, 6, 7]`, slide along `near_neighbour = {2, 6}` | `1.019804`, the distance of `2` from `{6, 7}`'s line |
| `{0, 1}`, `{0, 3}`, `{0, 4}` | `s = {0, 1}` at its terminal `1`, `f = [0, 4, 5, 1]`, slide along `near_neighbour = {1, 5}` | `1.019804` |
| `{0, 1}`, `{1, 2}`, `{2, 3}`, `{3, 0}` (the `−z` face's loop) | `s = {1, 2}` at `1`, `f = [0, 1, 2, 3]`, corner reach with both neighbours beveled at right angles | `0.75 = \|s\| / 2` |
| `{0, 4}`, `{1, 5}` | `s = {4, 5}` (unbeveled) at `4`, `f = [0, 4, 5, 1]`, corner reach with `angle_at_v = 73.6°`, `angle_at_w = 106.4°` | `0.959355`; `1.0` under `ABSOLUTE`, `50` under `PERCENT` |

The face loop and the opposite pair are the two configurations with a shared
face: in the first the visited edge is beveled between beveled neighbours, in
the second it is not. The loop gives the same `0.75` under `ABSOLUTE` and `50`
under `PERCENT`. On the open cup `Fixture::sheared_cuboid_cup` with `{1, 5}`
beveled the limit is `1.473212`, the distance of `2` from `{1, 5}`'s line, set at
the interior end `1`. On `Fixture::irregular_apex_junction` with `{0, 1}` and
`{0, 3}` beveled it is `2.003673`, the distance of `2` from `{0, 1}`'s line, with
or without `loop_slide`. With the bevel weights `0.8`, `0.6`, `0.5`, `0.7` on
`{0, 1}`, `{0, 3}`, `{0, 4}` and `{6, 7}` together, the limit is
`1.274756 = 1.019804 / 0.8`, still set by `{0, 1}`'s terminal.

**A nearly straight leg.** Take two quads sharing the beveled edge `E = {0, 1}`,
with one leg at `1` turned only a fraction of a degree off running straight on
from `E` (`Fixture::shallow_terminal_quad_pair` and its mirror
`Fixture::shallow_terminal_quad_pair_right_leg`). Where the leg sits in `1`'s
disk walk decides the limit (§7.10.1):

- **Before `E`** (`L1` of the base fixture, in the quad `[0, 1, 2, 3]`). The
  leg's own corner reach gives `|L1| · sin(turn)`, with no walk. At a turn of
  `0.003°` the limit is about `5e-5`, so the clamped bevel has almost no width.
- **After `E`** (`R1` of the mirror, in the quad `[1, 0, 5, 4]`). Only `E`'s
  near-side slide from `1` bounds it. At a turn of `0.003°` (`5.2e-5` radians,
  under `1e-4`) the walk passes `R1` and stops at vertex `5`, which bounds the
  offset at about `1.0`. The limit is then `0.9`, set by the ordinary leg `L1`
  before `E`: the distance of `L1`'s far end from `E`'s line, given by `L1`'s
  corner reach and by `E`'s far-side slide from `0`. At `0.02°` (`3.5e-4`
  radians) the walk stops on `R1` and the limit is `3.46e-4`.

## 7.10.6 A/B pins

The arms named `bevel_edge_clamp_overlap_*` in `op_bevel.rs` pin this section.
Each arm whose offset exceeds the limit also checks, on the BMesh side, that its
mesh differs from the same call with `clamp_overlap` off. Where the limit has a
closed form, the arm checks that the clamped bevel equals the unclamped one at
the limit.

- The isolated edge `{6, 7}` and corner `0`'s junction at `1.2`, each at
  `segments = 1` and `2`; the junction with the `CUTOFF` fill at
  `segments = 2`; the `−z` face loop at `0.9`, at `segments = 1` and `2`; the
  driver selection at `0.2`, where the clamp changes nothing.
- `WIDTH` on `{6, 7}` at `1.4`, and at `1.15`, where `OFFSET` clamps and `WIDTH`
  does not. `DEPTH` on `{6, 7}` at `0.9`, where `OFFSET` does not clamp.
- `ABSOLUTE` on the opposite pair at `1.2`, and at `0.98`, where `OFFSET` clamps
  and `ABSOLUTE` does not. `PERCENT` at `60` on the opposite pair of a larger
  sheared cuboid (half-extents `[80, 60, 40]`, shear `[24, 18]`), where `OFFSET`
  at `60` does not clamp. `PERCENT` at `90` on corner `0`'s junction, which does
  not clamp.
- Distinct weights on the driver selection at `1.1`, which do not clamp where
  the unweighted call does; `PERCENT` at `60` with weight `0.5` on the opposite
  pair, which clamps to `50`.
- The cup's boundary terminal at `1.6`; `loop_slide` on the irregular apex
  junction at `2.2`.
- The nearly straight leg at `0.5`: before `E` at `0.003°`
  (`bevel_edge_clamp_overlap_straight_leg_before_edge_shallow_terminal_quad_pair`),
  after `E` at `0.003°`
  (`bevel_edge_clamp_overlap_straight_leg_after_edge_walked_shallow_terminal_quad_pair_right_leg`)
  and after `E` at `0.02°`
  (`bevel_edge_clamp_overlap_turned_leg_after_edge_shallow_terminal_quad_pair_right_leg`).
