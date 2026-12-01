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
weight maps to an element's effective offset, the boundary/clamp conventions, and
the **segment-count-independence** finding that decides where [W] can land.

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
mode). A mesh may carry neither, one, or both layers; whether a layer is *present*
is a property of the mesh, distinct from whether weight-reading is *enabled* (the
gate below).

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
   `1.0`. A missing layer under enabled weighting means *every* beveled element
   gets a **zero** effective offset, i.e. the bevel does nothing. (This is the
   degenerate "weighting on but nothing to read" case; it is rarely hit in
   practice because a caller that enables weighting has created the layer, but the
   default must be pinned because it is the opposite of the `use_weights == false`
   default.)

The asymmetry is deliberate: with weighting *off*, the absence of a per-element
override means "use the full offset" (weight `1.0`); with weighting *on*, the
absence of a per-element value means "this element has no weight, so no bevel"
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
belongs to.

In **both** modes the rule is the same shape — `effective = resolved · weight` —
linear, order-independent, and applied uniformly at the one site each mode
resolves its offset.

## 8.7.4 Value range, defaults, and clamp conventions

- **Range.** The stored weight is a plain `float`. The meaningful range is
  `[0, 1]` — `1.0` = full offset, `0.0` = no bevel at that element, fractional
  values in between scaling proportionally. The operator does **not** itself clamp
  the stored value into `[0, 1]`; it multiplies whatever the layer holds. A value
  outside `[0, 1]` simply over- or under-scales (a weight of `2.0` doubles that
  element's offset), subject to the same §4.1 / §4.4 overshoot and collision
  guards a large raw offset would hit. Callers that want a normalised weight clamp
  it on the way *into* the layer, not in the operator.
- **Default when reading (`use_weights == true`).** A present layer's stored value
  is used as-is; an **absent** layer defaults the weight to **`0.0`** (§8.7.2).
- **Default when not reading (`use_weights == false`).** Weight is **`1.0`**
  uniformly (§8.7.2) — the plain unweighted behaviour.
- **Zero weight is a clean no-op, not a degeneracy.** An element whose effective
  offset is `0` contributes no slide: its ring vert stays at the original vertex,
  its strip has zero width. This is well-defined (it is the `offset → 0` limit of
  §4 / §7.3), not an error, and needs no special guard — it falls out of the
  `effective = resolved · 0 = 0` multiply. The §4.1 overshoot guard and §4.4
  collision clamp still apply to the *scaled* offset, so a weighted-down element
  can never overshoot something an unweighted one would have.
- **Interaction with `clamp_overlap` (§4.4).** The weight scales the per-element
  offset *before* the §4.4 collision clamp computes its reduction factor. So
  `clamp_overlap`'s `edge_collision_offset` (§4.4.2) sees the *weighted* slide
  rates — a corner weighted down to half offset collides later (or not at all),
  and the global clamp factor is computed against the weighted slides. The weight
  is the inner scale, the clamp the outer; both are pre-surgery offset
  adjustments and compose by ordinary multiplication.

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
- For **edge bevel** the weighted `offset_l` / `offset_r` feeds the
  §7.6.2 meet-point — the **single-segment multi-edge junction** placement that is
  already ✅ — and, at `segments ≥ 2`, the identical meet-point that §8.2.1 reuses
  unchanged. The profile sampling (§8.6) and fill (§8.3 / §8.5) consume the ring
  the weighted meet-point produced; they never see the weight directly.

So **[W] takes full effect at `segments = 1`**, on the placement paths already
landed (the §4 ring slide and the §7.6.2 junction meet-point), **with no
dependence on the unfinished multi-segment fill stages** ([V-ADJ], [M], [L]). The
weight is a pure offset prescale; everything it touches at `segments = 1` is the
same machinery `segments ≥ 2` reuses. This means the [W] row's dependency is
**only** on the landed [P] / single-segment offset path, *not* on the whole
vmesh-patch prerequisite: an implementation can read the weight layers and apply
the prescale the moment the single-segment offset is resolved, and a multi-element
weighted bevel at `segments = 1` is fully observable (it produces a non-uniform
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
consequence the invocation path makes load-bearing: a **missing** weight layer, or
a beveled element left **unset** (so its stored value defaults to `0.0`), resolves
to a **zero weight → zero effective offset → no bevel for that element**. The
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
