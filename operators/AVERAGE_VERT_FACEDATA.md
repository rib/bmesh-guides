# Average Vert Facedata

This document describes the **average-vert-facedata** operation: BMesh's
standalone "flatten the face-corner customdata around a set of vertices to one
value" tool. Given a set of input **vertices**, average-vert-facedata gathers
**every loop incident to any of those vertices** — every face corner sitting at
a selected vert — and, for **each** per-loop customdata layer that carries an
interpolation rule (the *has-math* loop layers — UVs, colours — of
[`COLLAPSE.md`](COLLAPSE.md) §6.1), overwrites all of those corners with a
**single value per layer**: the **component-wise midpoint of the gathered
corners' value range** (the axis-aligned bounding-box centre of all the gathered
corner values, taken together). Nothing topological changes — no vertex moves,
no element is created or killed, no edge is relinked, no winding flips — and no
*non-loop* customdata is touched. Only the per-loop values on the has-math loop
layers are rewritten, and only on the corners that sit at a selected vert.

It is a **pure customdata** operator, and it reuses the **exact same per-scalar
min/max-midpoint snap primitive** that [`COLLAPSE.md`](COLLAPSE.md) §6.3
specifies and that [`COLLAPSE_UVS.md`](COLLAPSE_UVS.md) §2 reuses. The single
canonical home for that snap is [`COLLAPSE.md`](COLLAPSE.md) §6.3; this document
does **not** restate the snap arithmetic in full. What average-vert-facedata
brings of its own is a **different gathering rule** and a **different pooling
scope**:

| | [`collapse_uvs`](COLLAPSE_UVS.md) | average-vert-facedata (this op) |
|---|---|---|
| Input slot | `edges` | `verts` |
| Which corners are gathered | island flood across **marked edges**, with values compared at each vertex ([`COLLAPSE.md`](COLLAPSE.md) §6.2) | **all loops of each selected vert** — the vert's disk/radial fan, no gate (§3) |
| How many groups per layer | **one per island** of [`COLLAPSE.md`](COLLAPSE.md) §6.2 | **one** group — all gathered corners pooled together (§4) |
| Snap applied | component-wise bbox midpoint, **per island** | component-wise bbox midpoint, over the **whole pool** (§4) |
| Preserves a UV seam | **only where the flood keeps the sides apart** ([`COLLAPSE_UVS.md`](COLLAPSE_UVS.md) §1.1) | **no** — a seam at a selected vert is flattened to one value (§4.2) |
| Layers acted on | every has-math loop layer | every has-math loop layer |
| Topology after | unchanged | unchanged |

So where collapse-uvs *tightens each already-coherent island down to a point but
keeps distinct islands distinct*, average-vert-facedata *pools every corner at a
selected vert into one bounding box and lands them all on its single midpoint* —
there is **no** value-equality gate, so it never preserves a seam. The two
operators share the snap formula and the all-has-math-layers iteration; they
differ in *what gets pooled into one snap*.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | a vert element buffer | (required) | The vertices whose incident face corners to flatten. Each named vert contributes **all** of its incident loops to the pool (§3). Any vert set: a single vert, a connected patch, a disjoint scatter, or every vert in the mesh. |

The operator emits **no output slot**: the per-loop values are edited in place
and there is no new geometry to report.

There is **no** layer-index parameter and **no** "active layer" concept:
average-vert-facedata processes **every** has-math per-loop layer (§5), not a
single selected one. This is the same all-layers iteration as
[`collapse_uvs`](COLLAPSE_UVS.md) §4 and the headline contrast with the
`faces`-driven single-active-layer permuting siblings
([`REVERSE_UVS.md`](REVERSE_UVS.md), [`ROTATE_UVS.md`](ROTATE_UVS.md)). There is
**no** direction flag and **no** weighting parameter.

The operator carries no normal-recompute or multires framework tag: it changes
neither geometry nor winding, so nothing derived needs refreshing.

### 1.1 What the input verts mean

The `verts` slot is the set of **pivots** whose surrounding corners are pooled.
A loop `l` is gathered iff its corner vertex `l.vert` is a selected input vert
(§3). The operator does **not** consult edges, faces, or any connectivity beyond
"which corners sit at a selected vert". Two unrelated selected verts on opposite
sides of the mesh contribute their corners to the **same** pool (§4) — the
pooling is over the union of all selected verts' incident loops, not per-vert.
This global-pool behaviour is the operator's chief subtlety and the row a naïve
per-vertex implementation gets wrong (§4.1).

---

## 2. What "average" means here — bbox midpoint, not arithmetic mean

The operator's name says *average*, but the value it computes is the
**component-wise midpoint of the gathered values' bounding box** — `(min + max)
/ 2` per scalar component independently — **not** the arithmetic mean of the
gathered values. This is the identical snap [`COLLAPSE.md`](COLLAPSE.md) §6.3
specifies and [`COLLAPSE_UVS.md`](COLLAPSE_UVS.md) §2 reuses: the midpoint
depends only on the smallest and largest value seen per component, and is
**independent of how many corners carry intermediate values**.

```
   pool of three gathered corners, UV (u,v):
        (0.0, 0.0)   (0.4, 1.0)   (0.1, 0.4)

   component-wise range:
        u in [0.0 .. 0.4]   ->  mid_u = 0.20
        v in [0.0 .. 1.0]   ->  mid_v = 0.50

   after average-vert-facedata every gathered corner carries:
        (0.20, 0.50)
```

The arithmetic mean of those same three corners would be
`(0.1667, 0.4667)` — a *different* value. Like its siblings, the operator lands
the **midpoint** `(0.20, 0.50)`. The distinction is observable and is the single
clearest pin between a correct implementation and a "real mean" regression — see
[`COLLAPSE.md`](COLLAPSE.md) §6.4 for the same worked contrast.

On a byte-colour layer each extreme is halved and cut to a whole byte before
the two are added, so a channel with the extremes 5 and 7 lands on 2 + 3 = 5.
A float-colour component that is negative in the whole pool lands on half its
minimum, and one that is 0 in the whole pool lands on about `5.9e-39`.
[`COLLAPSE.md`](COLLAPSE.md) §6.3 has these rules.

The corner **vertices**, **edges**, and **loop cycles** are all unchanged. Each
loop still sits at the same vertex, bounded by the same edges, in the same place
in the same loop cycle. Only the has-math loop layers' *payloads* on gathered
corners are overwritten. After the operator the mesh is **topologically
identical** to the input — only some per-loop values changed.

---

## 3. Gathering the corners — the per-vert loop fan, no gate

For each selected input vert, average-vert-facedata walks the vert's incident
loops — **every face corner sitting at that vert**. This is the vert's loop fan,
reachable by the radial/disk walk over the vert's incident edges and their
radial loop cycles (the loops-of-vert traversal of
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md); the same fan
[`COLLAPSE_UVS.md`](COLLAPSE_UVS.md) §3 / [`COLLAPSE.md`](COLLAPSE.md) §6.2 walk
around a pivot vertex, but **without** the value-equality gate). A manifold
interior vert of `k` surrounding faces contributes `k` corners; a boundary vert
of `k` faces contributes `k` corners; a wire/isolated vert contributes **none**
(§7).

Unlike the collapse-uvs flood, **there is no gate**:

- **No edge mask.** The operator does not look at edges at all. Every loop at the
  vert is gathered regardless of which edges bound it.
- **No value-equality test.** A corner is gathered solely because it sits at a
  selected vert; its pre-existing value is irrelevant to *whether* it is
  gathered (it only feeds the min/max). So two corners at the same vert carrying
  **different** UVs — a UV seam meeting at that vert — are **both** gathered into
  the **same** pool and end up on the **same** snapped value (§4.2).

This gateless gather is what makes the operator "flatten" rather than "tighten":
collapse-uvs keeps a seam's two sides as two islands when they differ at both
ends of the marked edge; average-vert-facedata merges them.

---

## 4. Pooling scope — one bounding box over all selected verts' corners

This is the operator's defining behaviour and its chief subtlety. The min/max
accumulator is built **once per layer**, over the **union** of all gathered
corners across **all** selected verts — not once per vertex. Concretely, for a
given has-math layer:

1. Initialise an empty component-wise min/max accumulator.
2. For **every** selected vert, for **every** incident loop (§3), expand the
   accumulator by that corner's value.
3. Compute the single component-wise midpoint of the finished accumulator.
4. Write that **one** midpoint back to **every** gathered corner — across all
   selected verts.

So the snapped value is **global to the input vert set**, per layer. If the
input names verts `A` and `B` on opposite ends of the mesh, the corners at `A`
and the corners at `B` all land on the *same* midpoint — the centre of the
bounding box of `A`'s and `B`'s corner values combined.

```
   input verts {A, B}; layer = UV.

   A's corners:  (0.0, 0.0)  (0.2, 0.1)
   B's corners:  (0.8, 0.9)  (0.6, 0.7)

   pooled range:  u in [0.0 .. 0.8] -> mid_u = 0.40
                  v in [0.0 .. 0.9] -> mid_v = 0.45

   after: ALL FOUR corners (A's two and B's two) carry (0.40, 0.45).
```

### 4.1 Why the global pool, not a per-vertex pool

A natural-looking but **wrong** implementation computes a fresh midpoint *per
selected vert* — gather vert `A`'s corners, snap them to `A`'s own midpoint;
then gather vert `B`'s corners, snap them to `B`'s own midpoint. That diverges
from the operator the moment the input names more than one vert: the operator
pools `A` and `B` together and lands **one** shared midpoint on all of them,
whereas the per-vertex version lands `A`'s corners on `A`'s midpoint and `B`'s on
`B`'s. The accumulator is **not reset between verts** within a layer — it spans
the whole input set. This is the single row a per-vertex implementation gets
wrong, and the one the multi-vert A/B case below pins (§8.2).

(On a **single** input vert, the global pool and the per-vert pool coincide, so
a single-vert fixture cannot distinguish them — the multi-vert fixture is the
discriminating one.)

### 4.2 A seam at a selected vert is flattened, not preserved

Because there is no value-equality gate (§3) and all the vert's corners share one
pool (§4), a UV (or colour) **seam** that meets at a selected vert — two corners
at that vert carrying different values — is **flattened**: both corners are
pooled and both land on the same midpoint. This is the opposite of
[`collapse_uvs`](COLLAPSE_UVS.md), whose value-equality gate keeps the two sides
of a seam as two islands when they differ at both ends of the marked edge, and
snaps each separately. The contrast is the cleanest
behavioural distinction between the two operators: feed both the same
fixture with such a seam and average-vert-facedata welds the seam value while
collapse-uvs preserves it.

---

## 5. Layer selection — every has-math loop layer, not just the active one

Like [`collapse_uvs`](COLLAPSE_UVS.md) §4, average-vert-facedata processes
**every per-loop layer that satisfies the has-math predicate** — the same
predicate of [`COLLAPSE.md`](COLLAPSE.md) §6.1:

- **Float2** UV layers — participate (the common case). *All* UV layers, not just
  the active one: a mesh with two UV layers has *both* flattened, each with its
  own independent pool.
- **Color** (float RGBA) and **byte colour** (8-bit RGBA) layers — participate.
  The snap is the same component-wise midpoint over the four channels, with
  byte arithmetic for byte colour (§2).
- **Float (scalar)**, **Float3**, legacy non-math UV maps, ints/bools/strings —
  **skipped** entirely (they interpolate, or not, but carry no equals/min-max —
  see §6.1 there). Left byte-for-byte untouched.

The operator iterates its loop-domain layers in registration order and runs the
gather-and-snap (§3, §4) on each participating one. There is **no "active layer"
concept** here — every qualifying layer is flattened, independently. Each layer's
pool is built only from that layer's values; the UV result never depends on the
colour values and vice versa (§5.1).

### 5.1 Per-layer independence

The gather visits the **same** corners for every layer (a corner sits at a
selected vert regardless of layer), but the **min/max accumulator and the
resulting midpoint are computed per layer**. A corner's snapped UV is the UV
pool's midpoint; its snapped colour is the colour pool's midpoint; the two are
unrelated. Two implementations agree on the UV layer iff they pool the same
corners' UVs and snap the same way, independent of any colour layer.

### 5.2 Early-out when nothing participates

If **no** per-loop layer is has-math — a mesh with no UV and no colour loop
layer, or one whose only loop layers are scalar/Float3 — the operator is a
**no-op**. It does not error and creates no layer. This is the same has-math
fast path [`collapse_uvs`](COLLAPSE_UVS.md) §4.1 and the `collapse` blend
([`COLLAPSE.md`](COLLAPSE.md) §6.1) take.

---

## 6. Algorithm, end to end

The operator iterates the participating loop layers (§5) and, for each, runs
three steps: **6.1** build one pool over all selected verts' corners, **6.2**
reduce it to the single bbox midpoint, **6.3** write that midpoint back to every
gathered corner.

```rust
fn average_vert_facedata(mesh: &mut Mesh, params: AverageVertFacedataParams) {
    // For every participating per-loop layer, build ONE pool over ALL
    // selected verts' corners and snap them all to its midpoint (§4, §5).
    for layer in mesh.loop_layers().filter(|l| layer_is_has_math(l.cd_type)) {
        // -- 6.1 gather: one min/max over the union of all selected verts'
        //    incident loops — NOT reset per vert (§4.1).
        let mut range = ComponentRange::empty(layer.cd_type);
        for &vert in &params.verts {
            for l in mesh.loops_of_vert(vert) {      // the vert's loop fan, no gate (§3)
                range.expand(mesh.loop_value(l, layer));
            }
        }
        if range.is_empty() {
            continue; // no corners gathered for this layer (e.g. all wire verts)
        }

        // -- 6.2 snap: the single component-wise bbox midpoint.
        let midpoint = range.midpoint(); // half(min) + half(max), COLLAPSE.md §6.3

        // -- 6.3 write-back: that one value to every gathered corner (§4).
        for &vert in &params.verts {
            for l in mesh.loops_of_vert(vert) {
                mesh.set_loop_value(l, layer, midpoint);
            }
        }
    }
}
```

### 6.1 Gather — one pool over all selected verts' corners

For each participating layer, initialise an empty component-wise min/max
accumulator and expand it by **every** loop incident to **any** selected vert —
the gateless per-vert loop fan of §3, pooled across the whole input set without
resetting between verts (§4 / §4.1). If no corner is gathered for the layer (the
input named only loop-less verts — §7), the accumulator stays empty and the
layer is skipped with nothing written.

Gather the verts in the order of `verts`, and the corners of each in the order of
its loop fan ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5).
The order matters only when a UV is NaN: the values gathered after the last NaN
are the only ones that count ([`COLLAPSE.md`](COLLAPSE.md) §6.3). With a NaN at
each corner of one vert and 3 at each corner of another, the result is 3 if the
NaN vert comes first in `verts`, and NaN if it comes last.

### 6.2 Snap — the single component-wise bbox midpoint

Reduce the finished accumulator to one value per layer: the component-wise
midpoint of its range, in the layer's own arithmetic (§2). This is the **identical** snap
[`COLLAPSE.md`](COLLAPSE.md) §6.3 specifies (§2) — it depends only on the
smallest and largest value seen per component and is independent of how many
corners carried intermediate values.

### 6.3 Write-back — every gathered corner lands on the midpoint

Write that one midpoint back to **every** gathered corner across all selected
verts (§4). After this step every corner the gather visited carries the layer's
shared midpoint; the corners at unselected verts are never touched (§3 / §8.2).

The operator introduces **no Euler operator** and performs **no topological
change**. Some load-bearing properties:

- **Topology-invariant.** Vertex positions, edges, loop cycles, winding,
  normals, and all non-loop customdata are unchanged. A topology-only canonical
  form sees the operator as a **no-op** — it pins nothing about it (§7.1).
- **Per-layer independence.** Each participating layer is pooled and snapped on
  its own (§5.1).
- **One snap per input set, per layer.** The pool spans all selected verts'
  corners; the result lands every gathered corner on one shared midpoint per
  layer (§4). This is *not* one snap per vertex (§4.1).
- **Order-independence of the result.** The midpoint depends only on the
  per-component min and max over the pool, so the value every corner lands on is
  independent of the order verts and loops were visited, unless a UV in the pool
  is NaN (§6.1).
- **A second run changes some layers again.** All the corners of the pool then
  share one value, which is snapped once more. A UV keeps it, and so does a
  positive float-colour component. A byte channel that is odd goes
  down by one: a first result of `(5, 11, 225, 127)` becomes
  `(4, 10, 224, 126)`, and a third run changes nothing more. A negative
  float-colour component is halved on every run, and a 0 stays within about
  `1.2e-38` of 0.

---

## 7. Edge cases

- **Single selected vert.** Its incident loops are pooled and snapped to their
  joint bbox midpoint; the minimal observable case. (A single vert cannot
  distinguish the global pool from a per-vert pool — §4.1.)
- **Multiple selected verts.** **All** their corners pool into **one** bounding
  box per layer and land on **one** shared midpoint (§4) — *not* one midpoint per
  vert (§4.1). The discriminating case.
- **Seam meeting at a selected vert.** Both seam corners are gathered into the
  one pool and flattened to the same value (§4.2) — the seam is **not** preserved
  (the opposite of collapse-uvs).
- **Isolated / wire vert.** A vert with no incident loops (a loose vertex, or a
  vert on only wire edges) contributes **no** corners to the pool and is a no-op
  for that vert. If *every* selected vert is loop-less the layer's pool is empty
  and nothing is written (§6.1).
- **Single-corner pool.** If the gather yields exactly one corner, its value is
  its own min and max. A UV keeps its value. A byte colour still goes through
  both halves, so each odd channel goes down by one: `(5, 10, 201, 255)`
  becomes `(4, 10, 200, 254)`. A negative float-colour component is halved.
- **No has-math loop layer.** Whole-operator no-op via the early-out (§5.2) — no
  error, no layer created.
- **Non-participating loop layers (scalar Float, Float3, legacy UV).** Left
  untouched — only has-math layers are snapped (§5).
- **Empty input.** No verts named — no corners gathered — a no-op.
- **Double application.** UVs keep the value of the first run. Odd bytes and
  negative float-colour components change again (§6).

### 7.1 Topology-invariance and the no-op-under-topology framing

Because the operator runs **no** Euler operator and moves **no** geometry, the
*entire* observable effect lives in the participating loop layers. The two halves
of the equivalence contract:

- Compared **without** the loop layers, the post-op mesh is isomorphic to the
  input — the operator is invisible.
- Compared **with** the participating loop layers captured, every gathered
  corner carries the pool's bounding-box midpoint — the operator is observable.

A scaffold that omits the loop-layer capture pins the *former* and misses the
*latter*, i.e. pins nothing about the operator. Capturing the loop layers is the
hard prerequisite (§8.1) — the same rule [`COLLAPSE_UVS.md`](COLLAPSE_UVS.md)
§6.2 and [`ROTATE_UVS.md`](ROTATE_UVS.md) §6.1 follow.

---

## 8. Equivalence and testing

Two average-vert-facedata implementations are compatible if, for every input vert
set, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) with the participating loop
layers captured** and matching per corner. The observable contract:

- **Topology / counts** — *unchanged*. Same verts, edges, loops, faces; same
  winding; same normals. A topology-only canonical form sees the operator as a
  **no-op** (§7.1).
- **Each participating loop layer** — every gathered corner carries the pool's
  component-wise bounding-box midpoint (§2 / §4). Pinned **only if the canonical
  form captures per-loop values** for that layer (§8.1).
- **Non-gathered corners** (corners at *unselected* verts) and **all non-loop
  customdata** — unchanged in value (§3 / §5).

### 8.1 Canonical-form coverage note — loop-layer capture is mandatory

Average-vert-facedata is a **no-op under a topology-only canonical form**: it
changes no incidence, no winding, no normal. A scaffold that compares only
topology pins **nothing** — an implementation that correctly snaps and one that
does nothing produce topologically identical meshes. To pin the operator
meaningfully the canonical form **must capture the participating loop layers'
per-loop values**, via the layer-aware snapshot (`from_*_with_layers` with a
`Loop`-domain `Float2` spec for each UV layer, `Color` for each colour layer).
The harness already canonicalises per-loop CD layers in canonical face-cycle
order, so the operator is harness-observable *if* the participating layers are in
the captured specs. The same coverage rule the collapse-uvs and rotate-uvs rows
follow applies here.

**Fixtures must seed a genuine value spread in the pool.** If the gathered
corners already share one value, their bounding box is a point and the snap of a
UV is a no-op — a correct flatten and a do-nothing implementation are indistinguishable
on that pool (a false pass). Every value-pinning scaffold seeds **a spread of
distinct corner values** so the midpoint genuinely differs from each corner's
original value.

### 8.2 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`, decorating each with
`with_loop_uv` (and, where relevant, `with_loop_color`):

- **Fan hub, all corners flattened to the bbox midpoint (headline).** A
  `disk_fan(n)` whose central hub vertex 0 is shared by `n` triangles; each
  hub corner carries a **distinct** UV. Selecting only the hub vert gathers all
  `n` hub corners into one pool and snaps them to the component-wise bbox
  midpoint (§2 / §4). The UV-capturing canonical form pins exactly that midpoint
  — distinguishable from a no-op (corners keep their spread) and from an
  arithmetic mean (§2).

- **Midpoint, not mean (real pin).** Seed the hub corners with a value set whose
  bbox midpoint differs from their arithmetic mean (e.g. a clustered spread with
  one outlier), so a "real mean" regression lands a different value at every
  corner and diverges. Pins the snap formula, not just "some averaging happened".

- **Multi-vert global pool, not per-vert (real pin).** Select **two** verts on
  the same fixture whose own corner spreads are disjoint (one near the origin,
  one offset). The operator pools both into **one** bounding box and lands all
  their corners on one shared midpoint (§4). A per-vertex implementation lands
  each vert's corners on its own midpoint and diverges. The discriminating case
  for §4.1; the headline pins only the single-vert behaviour.

- **Seam flattened, not preserved (contrast vs collapse-uvs).** A fixture with a
  UV seam meeting at the selected vert (two corners at that vert carrying
  different UVs). Average-vert-facedata gathers both and flattens them to one
  midpoint (§4.2); a regression that imported collapse-uvs's value-equality gate
  would keep the two as separate values and diverge. Pins the gateless gather.

- **All UV layers flattened, not just the active one (real pin).** With **two**
  UV layers (`quad_two_uv_layers`-style decoration), both are pooled and snapped,
  each independently (§5). A regression that flattened only the first (or only
  the "active") layer diverges the second layer's captured values.

- **Colour layer flattened too (real pin).** A fixture decorated with a per-loop
  `Color` (RGBA) layer alongside its UVs: the colour pool is snapped by the same
  component-wise midpoint over four channels (§5). Pins that the participation
  predicate admits colour, not only UV.

- **Unselected corners untouched (real pin).** A multi-face fixture where the
  selected vert is shared by only *some* faces: corners at the selected vert are
  flattened; corners at the **other** verts of those same faces keep their
  values exactly (§3). Pins that the gather is by corner-vertex membership, not
  whole-face.

- **No has-math loop layer — no-op (documented).** On a fixture with no UV and no
  colour loop layer, the operator is a no-op (§5.2): the early-out fires, nothing
  is snapped, no layer is created. A topology-only no-op check.

- **Isolated / wire vert — no-op (documented).** Selecting a loose vertex (or a
  vert on only wire edges) gathers no corners and is a no-op (§7).

- **Two runs.** On a UV layer, a second run with the same verts changes nothing.
  On a byte-colour layer whose first result has an odd channel, it lowers that
  channel by one (§6). Compare after each run.

---

## 9. Relationship to neighbouring operators

- **[`collapse_uvs`](COLLAPSE_UVS.md)** is the closest sibling: it shares the
  **identical** per-scalar min/max-midpoint snap ([`COLLAPSE.md`](COLLAPSE.md)
  §6.3) and the **all-has-math-layers** iteration (§5), but gathers corners by an
  **edge-driven, value-equality-gated island flood** rather than a vert's
  gateless loop fan, and snaps **per island** rather than over **one global
  pool**. Collapse-uvs *preserves* a seam whose sides differ at both ends of the
  marked edge; average-vert-facedata *flattens* every seam
  (§4.2). The table in the introduction draws the full contrast.

- **[`pointmerge_facedata`](POINTMERGE_FACEDATA.md)** averages the corners of one
  snap vertex to their arithmetic mean, not their midpoint, and copies that
  corner's whole data block onto the corners of a separate vert set. Like this
  operator it changes no topology. Its §0 has the full contrast.

- **[`reverse_uvs`](REVERSE_UVS.md) / [`rotate_uvs`](ROTATE_UVS.md)** are the
  *permuting* loop-CD operators to contrast against (§1): they take a **`faces`**
  slot, act on a **single active** UV layer, and **permute** the per-corner
  values without changing any value. Average-vert-facedata takes a **`verts`**
  slot, acts on **every** has-math loop layer, and **overwrites** corners with a
  *new* value (the pool midpoint) — it is lossy where the permuting operators are
  bijective.
