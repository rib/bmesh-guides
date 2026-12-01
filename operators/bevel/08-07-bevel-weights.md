# 8.7 [W] Per-element bevel weights — scaling the offset locally

So far every beveled element has shared the **one** global `offset` value. The
**per-element bevel weight** stage lets each beveled vertex or edge scale that
offset down by its own stored weight, so a single bevel call can round some
corners fully, others partially, and others not at all. Mechanically it is the
simplest of the [W]/[M]/[L]/[F] perturbation stages: it touches **no topology and
no surgery** at all — it only multiplies the *effective offset* each element
contributes, *before* any of the placement / meet-point / fill machinery runs.
Everything downstream (§4 ring placement, §7.6.2 meet-point, §8.2 boundvert ring,
§8.3/§8.5 fill) is fed the already-scaled offset and is otherwise unchanged.

This section pins the weight layers, their value range and defaults, exactly how a
weight maps to an element's effective offset, the boundary/clamp conventions, the
**segment-count-independence** finding that decides where [W] can land, and how
each edge-bevel path reads the weight (§8.7.7).

## 8.7.1 The two weight layers

Bevel reads **two named per-element float customdata layers** from the mesh — they
are *not* operator parameters / slots, but inputs the operator discovers on the
mesh itself:

| Layer | Domain | Read when | Meaning |
|---|---|---|---|
| `bevel_weight_vert` | per **vertex** | `affect == VERTICES` | scales the offset of the corner beveled at that vertex |
| `bevel_weight_edge` | per **edge** | `affect == EDGES` | scales the offset of the strip beveled along that edge |

Each layer holds **one `float` per element**. The two are independent: vertex
bevel reads only the vertex layer, edge bevel reads only the edge layer (the
relevant layer is the one matching the `affect` mode; the other is inert in that
mode). Writing any value into the vertex layer leaves an edge bevel unchanged. A
mesh may carry neither, one, or both layers; whether a layer is *present* is a
property of the mesh, distinct from whether weight-reading is *enabled* (the gate
below).

## 8.7.2 The `use_weights` gate, and the present-vs-absent split

Weight reading is gated by a single boolean the caller supplies, call it
**`use_weights`**. It is independent of the `affect` mode and of whether the
layers exist. The gate produces a three-way behaviour, and the **default differs
sharply between the two off-states** — this is the single most error-prone part of
[W]:

1. **`use_weights == false`** — weights are **ignored entirely**. Every element's
   weight is treated as **`1.0`** (full offset). This is the plain behaviour of
   every earlier section: `offset` applies uniformly. The weight layers, even if
   present on the mesh, are not consulted.

2. **`use_weights == true`, layer present** — each element's weight is the
   **stored float** read from the layer at that element. The effective offset is
   scaled by it (§8.7.3).

3. **`use_weights == true`, layer absent** — the weight defaults to **`0.0`**, not
   `1.0`. Every beveled element gets a **zero** effective offset, which is a
   zero-width bevel, not the unchanged mesh (§8.7.4).

The asymmetry is deliberate: with weighting *off*, the absence of a per-element
override means "use the full offset" (weight `1.0`); with weighting *on*, the
absence of a per-element value means "this element has no weight, so no offset"
(weight `0.0`). An implementor must not collapse these to a single "missing →
default" rule.

## 8.7.3 How a weight maps to the effective offset

The weight is a **per-element prescale on the offset**:

```
effective_offset = resolved_offset · weight
```

where `resolved_offset` is whatever distance the §4.3 `offset_type` rule produced
from the raw `offset` and the local corner geometry, and `weight` is the §8.7.2
gated scalar for that element. The prescale composes with the §4.3 re-measurement
**multiplicatively**, and — this is the load-bearing point — **its position in the
pipeline does not matter numerically**. The slide is *linear in the offset*: the
§4 ring-vert distance is `d = offset / (2 sin φ)` (and every §4.3 mode is likewise
a fixed geometric factor times `offset`), so

```
d(weight · resolved_offset) = weight · d(resolved_offset).
```

Multiplying the offset by `weight` before the slide solve and multiplying the
solved slide by `weight` after it give the **identical** result. We therefore
state the composition **one** way — as a prescale on the offset that feeds the §4
/ §4.3 solve unchanged — with the understanding that "scale the offset, then
solve" and "solve, then scale the slide" are interchangeable framings of the same
linear scaling. The weight is **never an input to the angle solve itself** (the
`φ` it divides by is fixed by the corner's geometry, not by the weight); it only
rescales the magnitude the solve is fed.

This single rule has two application **sites**, mirroring the two `affect` modes —
the only difference is *which* quantity carries the prescale and *which* layer
supplies the scalar:

**Vertex bevel — prescale the corner's offset.** For `affect == VERTICES`, each
beveled vertex `v` has a single per-corner offset (the value §4 slides each ring
vert by). The vertex weight prescales it:

```rust
// per beveled vertex v, affect == VERTICES
let w_v = vertex_weight(v);                  // §8.7.2: stored float, or 1.0 / 0.0 by gate
let effective_offset = resolved_offset * w_v; // resolved_offset = the §4 / §4.3 corner offset
```

Every ring vert of that corner is then placed by the §4 slide (or the §4.3
re-measured slide for `offset_type != OFFSET`) using `effective_offset` in place
of `resolved_offset`. Because the prescale rides the *corner* offset, it
multiplies **uniformly across all of that corner's incident edges** — a weighted
corner shrinks proportionally, keeping its shape, just smaller.

**Edge bevel — prescale each beveled edge's offset.** For `affect == EDGES`, each
beveled edge `E` carries its own per-side offsets `offset_l` / `offset_r` at each
endpoint, the values §7.9.1 gives for the chosen `offset_type` (the §7 strip
placement and §7.6.2 meet-point inputs). The edge weight prescales **both
sides**:

```rust
// per beveled edge E, affect == EDGES
let w_e = edge_weight(E);   // §8.7.2: stored float, or 1.0 / 0.0 by gate
edge.offset_l *= w_e;
edge.offset_r *= w_e;
```

Every §7.9.1 value is linear in `offset`, so scaling `offset` by `w_e` before
§7.9.1 and scaling its per-side results by `w_e` after it give the same numbers.
Either way the weight is a plain scalar on the per-edge distance, composing
multiplicatively with the `offset_type` factor and leaving the angle solve
untouched. Under `PERCENT` and `ABSOLUTE` a junction boundvert is placed on
chords built by sliding along the sector's face edges (§7.9.3), not from these
offsets; each chord's slides take the weight of the beveled edge the chord
belongs to. §8.7.7 goes through every edge path, including the few that read
the weight directly or ignore it.

In **both** modes the rule is the same shape — `effective = resolved · weight` —
linear and order-independent. Vertex mode applies it at the one site where it
resolves the corner offset. Edge mode applies it to each edge's offsets, and a few
edge paths read the weight again directly or not at all (§8.7.7).

## 8.7.4 Value range, defaults, and clamp conventions

- **Range.** The stored weight is a plain `float`. The meaningful range is
  `[0, 1]` — `1.0` = full offset, `0.0` = zero offset (the element is still
  beveled, see below), fractional values in between scaling proportionally. The
  operator does **not** itself clamp the stored value into `[0, 1]`; it
  multiplies whatever the layer holds. A value outside `[0, 1]` simply over- or
  under-scales (a weight of `2.0` doubles that element's offset), subject to the
  same §4.1 / §4.4 overshoot and collision guards a large raw offset would hit.
  Callers that want a normalised weight clamp it on the way *into* the layer,
  not in the operator.
- **Default when reading (`use_weights == true`).** A present layer's stored value
  is used as-is; an **absent** layer defaults the weight to **`0.0`** (§8.7.2).
- **Default when not reading (`use_weights == false`).** Weight is **`1.0`**
  uniformly (§8.7.2) — the plain unweighted behaviour.
- **Zero weight keeps the element in the bevel.** A weight never removes an
  element from the beveled set. Under `use_weights == true` a zero weight comes
  from a stored `0.0`, an element the layer leaves unset, or an absent layer. An
  element whose effective offset is `0` is rebuilt like any other: a vertex bevel
  builds its cap with its ring verts at the original vertex, and an edge bevel
  builds its strip with zero width. The operator does not merge the coincident
  vertices. A front end that wants zero to mean "leave this element alone" must
  drop the element from the selection before it calls the operator; Blender's
  modifier does this.

  At `segments = 1`, without `loop_slide` or miters, the topology is the same as
  at any other weight and the element's placements collapse onto the original
  geometry. Outside that scope:

  - Positions: under `ABSOLUTE` a firing `loop_slide` sector still slides its
    boundvert the raw `offset` (§8.7.7.4); the inner miter's arc ends still move
    by `spread`, and the outer miter's parallel-line fallback still steps by the
    raw `offset` (§8.7.7.6).
  - Topology at `segments ≥ 2`: §8.5.1's tri-corner clause and the cutoff's 3-way
    collapse (§8.3.4) read the zeroed offsets and the collapsed positions, so
    they can choose a different fill from the one the weight-`1.0` bevel takes
    (§8.7.7.6).

  In edge mode a zero-weight side reaches §7.6.2's zero-offset overshoot guard at
  a junction (§8.7.7.5). The §4.1 overshoot guard and §4.4 collision clamp apply
  to the *scaled* offset, so a weighted-down element can never overshoot something
  an unweighted one would have.
- **Interaction with `clamp_overlap`.** In edge mode the weight scales each
  beveled edge's offsets before the collision clamp computes its reduction
  factor, and the visits read the weighted offsets (§7.10.1): an edge weighted
  down to half offset collides later, or not at all. The weight is the inner
  scale and the clamp the outer; both adjust the offsets before any surgery and
  compose by multiplication. Under `PERCENT` and `ABSOLUTE` the edge-mode test
  does not see the weights (§7.10.3). In vertex mode the clamp reads §4.4.2's
  slide rates, and under `WIDTH` and `DEPTH` the vertex weight does not reach
  them, contrary to §8.7.3 (`parity#bevel-vertex-weight-width-depth`).

## 8.7.5 Segment-count independence — [W] does not need the vmesh machine

The weight scaling above is applied **entirely before** any segment-dependent
work: the per-corner offset (vertex) or per-edge spec (edge) is multiplied by the
weight at the moment it is first resolved, and *then* handed to the placement /
fill stages. The segment count is not an input to that multiply, and the multiply
does not read any boundvert ring, profile chain, or fill grid. Concretely:

- For **vertex bevel** the weighted `corner_offset` feeds the §4 ring-vert slide,
  which is the `segments = 1` foundation (already ✅) — and at `segments ≥ 2` the
  *same* weighted offset feeds the boundvert ring (§8.2), which §8.2.1 establishes
  is **segment-count-independent**. The weight changes the ring's size identically
  at one segment or many.
- For **edge bevel** the weighted `offset_l` / `offset_r` feed the §7.6.2
  meet-point and every other boundvert placement (§8.7.7), and at `segments ≥ 2`
  §8.2.1 reuses those boundverts unchanged. The profile sampling (§8.6) and the
  fills (§8.3 / §8.5) consume the ring the weighted placements produced. Past the
  ring one decision reads the weighted offsets: §8.5.1's tri-corner clause
  (§8.7.7.6).

So **[W] takes full effect at `segments = 1`**, on the §4 ring slide and the §7
edge placements, with no dependence on the multi-segment fill stages ([V-ADJ],
[M], [L]). The weight is a pure offset prescale; everything it touches at
`segments = 1` is the same machinery `segments ≥ 2` reuses. An implementation can
read the weight layers and apply the prescale the moment the single-segment offset
is resolved, and a multi-element weighted bevel at `segments = 1` is fully
observable (it produces a non-uniform
result — some corners larger than others — that the §9 position-sensitive
canonical form distinguishes from a uniform-offset bevel).

The observability caveat: a **single** weighted element with one weight just
scales its one offset, which is indistinguishable from passing a smaller global
`offset` — the weight is vacuous in isolation. To observe weight scaling as
*weight* rather than as a global offset change, weight **multiple** elements with
**distinct** weights in one call (a single-segment multi-edge junction, or several
beveled verts), so the result is **non-uniform** — corner `A` rounded more than
corner `B` — in a way no single global offset could reproduce. Concretely: with a
global `offset`, beveling corner `A` at weight `1.0` slides its ring verts by the
full `offset`, while corner `B` at weight `0.4` slides its ring verts by only
`0.4·offset` — the two corners end up at different ring radii in the **same** call,
a non-uniform ring no single global offset reproduces. That non-uniformity is what
a position-sensitive A/B pins, and it is the contrast (distinct weights vs.
all-equal weights) the §9 weight scaffold exercises.

## 8.7.6 The driving-path requirement (and the "set every element" caveat)

There is one wrinkle that lives at the *operator-invocation* boundary, not in the
algorithm: whether weight reading is reachable through a given invocation path
depends on how the `use_weights` gate (§8.7.2) is wired into that front-end. The
bevel **BMOP** slot-driven front-end **hard-wires `use_weights` to `false`** — it
forwards every other slot but passes the gate off, so the weight layers are never
consulted even when present on the mesh. Weight reading is reachable only through a
**weight-honouring** invocation path: the direct mesh-bevel entry (the modifier
path) reads the gate, and a parity harness needs a binding that **forces the gate
on** to observe weight scaling on the oracle side at all. This is a property of the
front-end wiring, not of the weight algorithm above, which is complete and
segment-count-independent regardless of how it is invoked.

When the gate is **on**, the §8.7.2 three-way rule has a sharp practical
consequence: a **missing** weight layer, or a beveled element left **unset** (so
its stored value defaults to `0.0`), resolves to a **zero weight → zero effective
offset → a zero-width bevel of that element** (§8.7.4). The
"absent ⇒ `0.0`" default of §8.7.2 case 3 is therefore not just the all-layers-
absent degeneracy; it applies **per element** within a present layer. Any element
in the `geom` set whose weight is not explicitly written gets no offset. So a
caller driving the weight-honouring path must set a weight on **every** element it
bevels — *including* the full-offset elements, which must be written explicitly as
`1.0` rather than left to default. (Under the gate-off path of §8.7.2 case 1 the
same elements would default to `1.0`; the defaults are opposite, and the gate-on
path is the one that demands the explicit write.)

With a weight-honouring binding in hand, [W] is A/B-pinnable: the oracle bevels a
multi-element set through the gate-on path, each element carrying an explicit
weight (distinct weights on at least two elements so the result is the non-uniform
ring of §8.7.5), and the position-sensitive §9 canonical form distinguishes it
from a uniform (all-`1.0`) bevel.

## 8.7.7 Edge bevel, path by path

Under `affect == EDGES` each beveled edge `E` has one weight `w_E` (§8.7.2). Its
left and right offsets at both ends are the §7.9.1 values times `w_E`, and almost
every edge path reads `E` only through those offsets. For those paths the rule is
short: run the unweighted rule with each edge's weighted offsets. Two paths read a
weight directly, and two read the raw `offset` and ignore every weight. The vertex
layer is never read (§8.7.1).

| Path | What it reads | Weighting |
|---|---|---|
| terminal leg meets, span clamp (§7.5.1, §7.5.2) | `E`'s left / right offsets | `w_E` |
| terminal plain slides under `PERCENT` / `ABSOLUTE` (§7.5.3) | `E`'s left / right offsets | `w_E` |
| terminal leg verts (§8.3.0.1) | `E`'s left offset (× `√2` under the profile rule) | `w_E` |
| two-spoke terminal (§7.5.5) | both pushes and the slide | `w_E` |
| junction meet (§7.6.2), general branch | `g`'s right offset, `h`'s left offset | each edge its own weight |
| near-collinear and doubled-back branches (§7.6.2) | the larger of the two | weighted values |
| face-drop step (§7.6.2) | its gate, "both offsets `> 0`" | weighted values |
| chords under `PERCENT` / `ABSOLUTE` (§7.9.3) | the stored weight, read directly | `line_g` by `w_g`, `line_h` by `w_h` |
| `loop_slide` sub-meets `m₁`, `m₂` (§8.8.3) | `g`'s right offset, `h`'s left offset | each edge its own weight |
| `loop_slide` width reconciliation (§7.6.4) | spec targets | weighted values |
| `loop_slide` slide under `PERCENT` (§8.8.3) | the stored weights, read directly | mean of `w_g` and `w_h` |
| `loop_slide` slide under `ABSOLUTE` (§8.8.3) | raw `offset` | none |
| tri-corner admission (§8.5.1) | left offsets | weighted values |
| cutoff fill (§8.3) | boundverts and their profiles | through the boundverts |
| outer miter fallback step (§8.9.2) | raw `offset / (segments / 2)` | none |
| inner miter `spread` (§8.9.4) | `spread` | none; `spread` is not an offset |

"Read directly" means the path looks the weight up again with the same §8.7.2
gate: stored value when the layer is present, `0.0` when it is absent.

### 8.7.7.1 Isolated edges and terminals

An isolated beveled edge is the unweighted bevel of that edge with both its
offsets scaled by `w_E`, at any `segments` and under any `offset_type`. A terminal
places every one of its boundverts from `E`'s offsets: the two leg meets and the
span clamp at three or more face-bearing spokes, the plain slides along `p` and
`q` under `PERCENT` and `ABSOLUTE`, the leg verts at four or more spokes, and the
two pushes and one slide of the two-spoke terminal. Every one of them scales with
`w_E`.

One weighted edge on its own is therefore the unweighted bevel at
`offset · w_E` (§8.7.5). On `Fixture::sheared_cuboid([1.0, 0.75, 0.5], [0.3,
0.2])`, edge `{6, 7}` alone at weight `0.6` and `offset = 0.2` equals the gate-off
bevel of `{6, 7}` at `0.12`.

### 8.7.7.2 Junctions with distinct weights

At a junction `B_k` sits where `g_k`'s offset line at its weighted right offset
crosses `g_(k+1)`'s at its weighted left offset. With distinct weights these are
two unequal offsets, which §7.6.2 already handles: the general branch builds each
line at its own distance and intersects them, and the near-collinear and
doubled-back branches take the larger of the two. The face-drop step runs only
when both weighted offsets are greater than zero, so a zero-weight side skips it.

The two offsets meeting at `B_k` come from two different edges. Outside a chain
that §7.6.4 reconciles, weighting `g_k` down moves only the two boundverts beside
it, `B_(k−1)` and `B_k`, and the boundverts at `g_k`'s far end.

### 8.7.7.3 Under each `offset_type`

- **`OFFSET`, `WIDTH`, `DEPTH`.** `E`'s §7.9.1 value times `w_E` is the `t_E` of
  §7.9.2, and §7.9.2's rules run unchanged. Under `WIDTH` and `DEPTH` the weight
  multiplies a value that already differs per dihedral, fallback included: the
  fallback edge carries `0.01 · offset · w_E`.
- **`PERCENT`.** `E`'s four per-side values are `len(p) · offset / 100 · w_E` and
  `len(q) · offset / 100 · w_E` at each end. A terminal slides its flank verts by
  them. At a junction each chord of §7.9.3 is built by two slides, and both take
  the weight of the beveled edge the chord belongs to: `line_g`'s slides along
  `a_g` and `b_g` are `w_g · len · offset / 100`, and `line_h`'s use `w_h`.
- **`ABSOLUTE`.** As `PERCENT`, with `offset · w` in place of the length fraction.

**Worked: a parallelogram face with distinct weights.** §7.9.3's closed form
becomes

```text
   PERCENT:   B_k = v + (offset / 100) · (w_h · vec(g) + w_g · vec(h))
   ABSOLUTE:  B_k = v + offset · (w_h · unit(g) + w_g · unit(h))
```

Each edge's vector is scaled by the **other** edge's weight. `line_g` runs
parallel to `g`, and its distance from `g` is measured along `h`, so `w_g` scales
the `h` component of `B_k`. On the sheared cuboid with corner `0`'s edges weighted
`{0, 1}` `1.0`, `{0, 3}` `0.6`, `{0, 4}` `0.3` and `PERCENT` `20`, the boundvert in
the rectangular face between `{0, 1}` and `{0, 3}` is
`(1, −0.75, −0.5) + 0.2 · (0.6 · (−2, 0, 0) + 1.0 · (0, 1.5, 0)) = (0.76, −0.45,
−0.5)`. Unweighted it is `(0.6, −0.45, −0.5)`.

### 8.7.7.4 `loop_slide`

Where `loop_slide` fires (§8.8.2) the boundvert slides along the in-between edge
`e_mid`, and the three modes treat the weights differently:

- **`OFFSET`, `WIDTH`, `DEPTH`.** `m₁` is built from `g`'s weighted right offset
  and `m₂` from `h`'s weighted left offset, and `B_k` is their midpoint (§8.8.3).
  The width reconciliation of §7.6.4 then runs with the weighted values as spec
  targets, and the apex is re-placed from the reconciled offsets (§8.8.3.1). A
  zero weight on `g` puts `m₁` at `v`.
- **`PERCENT`.** The slide is `w̄ · offset / 100` of `e_mid`'s length, where
  `w̄ = (w_g + w_h) / 2`. On `Fixture::irregular_apex_junction` with `{0, 1}` at
  `1.0`, `{0, 3}` at `0.4` and `PERCENT` `15`, the boundvert slid along `{0, 2}`
  lands `0.7 · 0.15` of the way along it, at `(0.0525, 0.21, 0)`.
- **`ABSOLUTE`.** The slide is the raw `offset` along `e_mid`, whatever the
  weights. On the same junction at `ABSOLUTE` `0.3` the slid boundvert sits at
  `0.3 · unit(0.5, 2, 0)` with or without weights, while the terminals at `1` and
  `3` still move with their edges' weights.

No reconciliation runs under `PERCENT` or `ABSOLUTE` (§7.9.3).

### 8.7.7.5 Zero weights

A zero weight leaves `E` in the beveled set with both offsets `0` at both ends;
§8.7.4 states the rule and its exceptions. Here is where the zero offsets put the
boundverts:

- **At a terminal** of a zero-weight edge every boundvert lands on the endpoint:
  each leg meet is the crossing of two lines through it, and every slide is `0`.
  The strip is a zero-width quad whose two ends each sit on one point.
- **At a junction** the zero-weight side's offset line is `E`'s own line, and the
  meet lies on it. When that meet projects off `E`'s span,
  [§7.6.2's zero-offset overshoot guard](07-06-02-offset-line-meet.md#the-zero-offset-overshoot-guard)
  snaps it to the nearer endpoint of `E`. The guard runs after the intersection
  in every `offset_type`: under `PERCENT` and `ABSOLUTE` a zero weight makes
  that chord's slides `0`, so the chord is `E`'s own line, and the guard tests
  it the same way.
- **Two zero-weight edges in a row** give two lines through `v`; they cross at
  `v` and the boundvert sits on `v`.

**Worked: the guard at a junction.** `Fixture::cuboid([1.0, 1.0, 0.25])`, corner
`0 = (1, −1, −0.25)`'s three edges beveled at `offset = 0.6`, with `{0, 1}` at
`1.0`, `{0, 3}` at `0.5` and the short `{0, 4}` (length `0.5`) at `0.0`:

```text
   face x = 1, sector {0,4} / {0,3}       face y = -1, sector {0,1} / {0,4}

     z                                      z
                                          0.35    * . . . . . . . .  {0,1}'s offset
                                                  :                  line, 0.6 up
   0.25  4 +------------+ 7               0.25  4 +------------+ 5
           |            |                         |            |
   0.05    * . . . . . .|  {0,3}'s offset         |            |
           |            |  line, 0.3 up           |            |
  -0.25  0 +------------+ 3              -0.25  0 +------------+ 1

   left column: {0,4}, along x = 1, y = -1 in both faces
   *: where the weighted offset line crosses {0,4}'s own line
      (0.05 stands; 0.35 lies past 4 and is snapped to 4)
```

In the face shared with `{0, 1}` the two lines cross at `(1, −1, 0.35)`, past
vertex `4`, and the guard snaps that boundvert to `4 = (1, −1, 0.25)`. In the face
shared with `{0, 3}` the crossing `(1, −1, 0.05)` lies on `{0, 4}` and stands. The
two boundverts of the zero-width terminal at `4` also sit on `4`, so three new
vertices share that position. The mesh has the vertex, edge and face counts of the
same bevel at weight `1.0` everywhere; it is a `segments = 1` bevel without
`loop_slide` or miters, where §8.7.4's exceptions do not apply.

### 8.7.7.6 `segments ≥ 2`

§8.2.1 reuses the boundverts above, and the profile (§8.6) and the fills read
only those boundverts. Three things past the ring meet the weights:

- **Tri-corner admission.** §8.5.1's equal-offset clause compares the weighted
  left offsets. A three-edge corner whose beveled edges carry different weights
  fails it and takes the general grid of §8.5.5.5, even where the unweighted
  corner takes the tri-corner fill. The same weight `w > 0` on all three keeps
  the clause's outcome, except where the scaled differences cross the absolute
  `1e-6` tolerance. At `w = 0` every offset is `0` and the clause passes, even on
  a `WIDTH` or `DEPTH` corner whose unweighted offsets differ.
- **Cutoff.** The corner verts drop from the boundverts by the profile heights
  (§8.3.3), and the 3-way collapse (§8.3.4) tests their positions, so both follow
  the weighted boundverts.
- **Miters.** Both miters start from the weighted boundverts. The outer miter's
  parallel-line fallback steps `offset / (segments / 2)` with the raw `offset`,
  and the inner miter's `spread` is its own distance; neither is weighted.

### 8.7.7.7 Linearity, and where it fails

Weight `w` on every beveled edge gives the same mesh as the unweighted bevel at
`offset · w`, wherever every placement reads the weighted offsets. It fails in
two places, both of which read the raw `offset`:

- `loop_slide` under `ABSOLUTE`, where a sector fires: the slid boundvert stays
  `offset` along `e_mid`.
- The outer miter's fallback step, where its line is parallel to the plane it is
  intersected with.

`clamp_overlap` keeps linearity under `OFFSET`, `WIDTH` and `DEPTH`: its limit is
measured in the weighted offsets and its factor scales them (§7.10.4). Under
`PERCENT` and `ABSOLUTE` it breaks it, since that test compares the raw `offset`
with a fixed limit (§7.10.3).

### 8.7.7.8 A/B pins

The arms named `bevel_edge_weight_*` in `op_bevel.rs` pin this section through the
gate-on binding (§8.7.6). Each arm with a weight other than `1.0` also checks, on
the BMesh side, that its mesh differs from the same call at weight `1.0` on every
beveled edge.

- Distinct weights at the sheared cuboid's corner-`0` junction and isolated edge
  `{6, 7}`: `OFFSET` at `segments = 1` and `2`, `WIDTH`, `PERCENT` (with the
  `(0.76, −0.45, −0.5)` boundvert), and the cutoff fill at `segments = 2`.
- Linearity: `{6, 7}` alone at `0.6`, and every edge at `0.6` at `segments = 2`,
  each equal to the gate-off bevel at `0.12`.
- Zero weights: the cuboid guard example above; an unset edge equal to a stored
  `0.0`; an absent layer equal to `0.0` on every edge, with the topology of the
  weighted bevel at `segments = 1`.
- A weight of `1.5`; distinct weights on the open cup
  `Fixture::sheared_cuboid_cup` (`{1, 5}` with a boundary terminal at `5`); an
  outer `ARC` miter on `Fixture::single_face_reflex_junction`.
- `loop_slide` on `Fixture::irregular_apex_junction`: the `PERCENT` mean weight,
  and the `ABSOLUTE` slide that ignores the weights and breaks linearity.
- Vertex weights written in edge mode, equal to the bevel without the vertex
  layer.
