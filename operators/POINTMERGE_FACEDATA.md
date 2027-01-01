# Pointmerge Facedata

This document describes the **pointmerge-facedata** operation: BMesh's
"average the face-corner customdata around **one** snap vertex and stamp that
averaged corner onto a set of verts" tool. It is the customdata-only cousin of
[`pointmerge`](POINTMERGE.md) — the name shares the "one chosen target, the rest
fold onto it" framing — but it performs **no weld and no topology change
whatsoever**. It is the *more complex* of the two standalone facedata averagers,
the sibling of [`average-vert-facedata`](AVERAGE_VERT_FACEDATA.md); the two are
easy to conflate and behave **very differently**. The headline of this document
is exactly *how* they differ.

Given a single **snap vertex** plus a set of input **verts**, pointmerge-facedata
does two things in sequence:

1. **Average the snap vertex's own corners** — for each per-loop customdata layer
   that carries an interpolation rule (the *has-math* loop layers — UVs, colours
   — of [`COLLAPSE.md`](COLLAPSE.md) §6.1), compute the **arithmetic mean** of the
   snap vertex's incident corner values and park that mean on the snap vertex's
   *first* incident corner (§3).
2. **Stamp that averaged corner onto every input vert's corners** — copy the
   averaged corner's **entire customdata block** (every per-loop layer, not only
   the has-math ones) onto **every** loop incident to **any** input vert (§4).

Nothing topological changes — no vertex moves, no element is created or killed,
no edge is relinked, no winding flips. The mesh is **topologically identical**
to the input; only some per-loop customdata payloads are overwritten.

---

## 0. The headline: how this differs from `average-vert-facedata`

These two operators are the project's most confusable pair. Both are pure
customdata, both take a `verts`-style input, both leave topology untouched, and
both live in the same source family — but the value they compute and where they
write it are different on **every** axis. The single table below is the load-bearing
distinction; the rest of the document elaborates each row.

| | [`average-vert-facedata`](AVERAGE_VERT_FACEDATA.md) | pointmerge-facedata (this op) |
|---|---|---|
| Input slots | `verts` only | `verts` **and** `vert_snap` (a single vert) — §1 |
| What the average is computed over | **every** corner incident to **any** selected vert (the whole `verts` pool) | **only** the corners of the single `vert_snap` (§3) |
| The averaging rule | component-wise **bbox midpoint**, `(min + max) / 2` | true **arithmetic mean**, `Σ (value / count)` (§2), with each term cut to a byte on byte colours (§3) |
| Where the result is written | back onto the **same** corners it was gathered from (every selected vert's corners) | onto the corners of the **`verts`** set — a *different* set from `vert_snap` (§4) |
| Which layers are *averaged* | every has-math loop layer | every has-math loop layer (the `vert_snap` average — §3) |
| Which layers are *written to targets* | only the has-math loop layers | **every** per-loop layer — the whole CD block is block-copied (§4.1) |
| Pooling scope | one global pool over the whole input set | one pool over `vert_snap` alone, then broadcast (§3 / §4) |

So where average-vert-facedata *pools all selected verts' corners into one bounding
box and snaps them in place to that box's midpoint*, pointmerge-facedata *averages
only the snap vertex's corners (a real mean), then broadcasts that one averaged
corner — its full customdata block — onto a separately-named target set*. The
mean-vs-midpoint distinction (§2), the single-pivot pool (§3), the
different-target-set broadcast (§4), and the whole-block copy (§4.1) are four
independent behavioural pins; a correct implementation must match all four.

The name is a hint to the intended use: in a vertex **merge** (the editor-side
"merge by distance / at center / at cursor" tools) several verts are about to be
welded onto one survivor, and pointmerge-facedata is run *first* to give the
survivor's corners a single averaged value so the post-weld corner is coherent.
The snap vertex is the survivor; the `verts` set is the merge cluster (which
includes the survivor). The weld itself is a **separate** operator
([`pointmerge`](POINTMERGE.md) / [`weld_verts`](WELD_VERTS.md)) — pointmerge-facedata
only prepares the customdata. This document covers the customdata step in
isolation, as the BMOP exposes it.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | a vert element buffer | (required) | The **target** verts. Every loop incident to any of these verts has its full customdata block overwritten with the averaged corner (§4). Any vert set: a single vert, the snap vertex's neighbourhood, a merge cluster, or a disjoint scatter. |
| `vert_snap` | a **single** vert | (required) | The **pivot** vertex whose own incident corners are averaged (§3). Exactly one vert — the slot is a single-element buffer, not a set. Its first incident corner becomes the averaged value that is broadcast. |

The operator emits **no output slot**: the per-loop values are edited in place
and there is no new geometry to report. It carries **no** layer-index parameter,
**no** "active layer" concept, **no** direction flag, and **no** weighting
parameter — like its siblings it processes every has-math per-loop layer when
computing the average (§3) and copies every per-loop layer when broadcasting (§4.1).

The operator carries no normal-recompute or multires framework tag: it changes
neither geometry nor winding, so nothing derived needs refreshing. (This is unlike
[`pointmerge`](POINTMERGE.md), which *does* carry those tags because it welds.)

### 1.1 Two slots, two roles — the asymmetry that defines the operator

The two input slots play **different** roles, and conflating them is the chief
implementation error:

- **`vert_snap` is the source of the average.** Only its corners feed the mean.
  Its corner count sets the divisor (§2 / §3). The `verts` set plays no part in
  *computing* the averaged value.
- **`verts` is the destination of the broadcast.** Its corners are overwritten,
  but they never contribute to the average.

In the common case the two overlap — the snap vertex is *also* a member of `verts`
(a merge cluster naming all its verts, with the survivor as the snap). But they are
distinct slots and need not coincide: a caller may name a `verts` set that does
**not** include `vert_snap`, in which case the snap vertex's *own* corners (other
than the first) are left in a transient state and only the named `verts` corners
receive the averaged block (§3.2 / §5). The clean parity model is "compute the
average from `vert_snap`; write it to `verts`", and the overlap of the two sets is
just the common calling convention, not part of the contract.

---

## 2. What "average" means here — arithmetic mean, **not** bbox midpoint

This is the sharpest contrast with [`average-vert-facedata`](AVERAGE_VERT_FACEDATA.md).
Pointmerge-facedata computes a **true arithmetic mean**: the sum of the snap
vertex's corner values divided by the count of those corners, per component
independently. It is **not** the `(min + max) / 2` bbox midpoint that
average-vert-facedata, [`collapse_uvs`](COLLAPSE_UVS.md), and the `collapse` blend
([`COLLAPSE.md`](COLLAPSE.md) §6.3) all use.

The divisor is the number of face corners at the snap vertex. That is the number of
incident faces when each visits the vertex once. A face that visits it twice has two
corners there, both of which are summed and counted. Call the count `tot`. Each corner's value is scaled by `1 / tot`
and the scaled values are summed:

```
   snap vertex's three incident corners, UV (u,v):
        (0.0, 0.0)   (0.4, 1.0)   (0.1, 0.4)

   tot = 3,  fac = 1/3

   mean_u = (0.0 + 0.4 + 0.1) / 3 = 0.5 / 3 ≈ 0.1667
   mean_v = (0.0 + 1.0 + 0.4) / 3 = 1.4 / 3 ≈ 0.4667

   averaged corner: (0.1667, 0.4667)
```

The **bbox midpoint** of the same three corners — what average-vert-facedata would
compute — is `(0.20, 0.50)` (`u ∈ [0.0 .. 0.4] → 0.20`, `v ∈ [0.0 .. 1.0] → 0.50`).
The two differ: pointmerge-facedata lands the **mean** `(0.1667, 0.4667)`, its
sibling the **midpoint** `(0.20, 0.50)`. This is the single clearest pin between
the two operators and between a correct pointmerge-facedata and a "borrowed the
midpoint snap" regression.

Unlike the midpoint (which depends only on the extreme values per component), the
mean depends on **every** corner's value and on **how many** corners there are — a
fixture that adds a duplicate-valued corner at the snap vertex moves the mean
(toward that value) but not the midpoint. The mean is therefore the discriminating
quantity in a fixture engineered so the two diverge (§7).

On a byte-colour layer the scaled values are cut to whole bytes before they are
added, so the result can be well below the exact mean (§3).

### 2.1 Empty snap vertex — the divisor guard

If the snap vertex has **no** incident faces (`tot == 0`) — a loose vertex, or a
vertex on only wire edges — there are no corners to average and no first corner to
broadcast. The operator **returns immediately**, a complete no-op: nothing is
averaged, nothing is broadcast, no layer is created, no error is raised (§6). This
is the divisor guard; it fires *before* any layer is touched, so the operator is a
no-op for a loose snap vertex **regardless** of what the `verts` set names.

---

## 3. Phase one — average the snap vertex's corners onto its first corner

For each has-math per-loop layer ([`COLLAPSE.md`](COLLAPSE.md) §6.1 — UVs and
colours participate; scalar Float, Float3, legacy non-math UV maps, ints/bools are
skipped), pointmerge-facedata reduces the snap vertex's incident corners to their
arithmetic mean and parks that mean on the snap vertex's **first** incident corner.
Designate that first corner `l_first` — the first loop the snap vertex's loop-fan
walk yields (the loops-of-vert traversal of
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)).

The reduction is the scale-then-sum form of the mean (§2):

1. Scale **every** snap-vertex corner's value (including `l_first`'s own) by
   `1 / tot`.
2. Add each scaled corner *other than* `l_first` into `l_first`.

For UVs and float colours `l_first` then holds `(Σ value) / tot`, the
per-component mean of the snap vertex's corners. Each has-math layer is reduced
from its own values alone (§3.1).

The factor is one single-precision number: `1.0 / tot`, rounded to an `f32`. Every
corner is multiplied by it, in every layer type.

A byte colour becomes a byte again when it is scaled, before anything is added.
For each channel:

1. Convert the byte to `f32`, multiply by the factor in `f32`, and drop the
   fraction. The result is stored in the corner.
2. Add the stored bytes. The sum never exceeds 255, so it does not wrap.

Four corners, with a factor of 0.25:

| Corner values | Scaled bytes | Sum | Exact mean |
|---|---|---|---|
| 5, 7, 9, 11 | 1, 1, 2, 2 | 6 | 8 |
| 10, 20, 30, 41 | 2, 5, 7, 10 | 24 | 25.25 |
| 255, 255, 255, 255 | 63, 63, 63, 63 | 252 | 255 |
| 0, 255, 128, 1 | 0, 63, 32, 0 | 95 | 96 |

Equal corners do not keep their value either, unless it is a multiple of `tot`.
Even a multiple can be lost, because the rounded factor can be below the exact
one. With 41 corners that all hold 41, each product is `0.99999994` and is
cut to 0, so the sum is 0. With 82 in all of them each is cut to 1 and the sum
is 41. But 123 gives exactly 3 after rounding, and the sum is 123.

```rust
fn average_snap_corners(mesh: &mut Mesh, vert_snap: Vert) -> Option<Loop> {
    let tot = mesh.vert_face_count(vert_snap);   // corners at the snap vertex
    if tot == 0 {
        return None;                              // §2.1 divisor guard
    }
    let fac = 1.0 / tot as f32;
    let mut l_first: Option<Loop> = None;

    for l in mesh.loops_of_vert(vert_snap) {      // the snap vertex's loop fan
        let first = *l_first.get_or_insert(l);
        for layer in mesh.loop_layers().filter(|l| layer_is_has_math(l.cd_type)) {
            // Scale THIS corner down by 1/tot, in place. A byte colour is
            // stored as trunc(f32(byte) * fac) here, before the sum.
            mesh.scale_loop_value(l, layer, fac);
            // Accumulate it into l_first (l_first's own scaled value stays as-is).
            if l != first {
                mesh.add_loop_value(first, layer, mesh.loop_value(l, layer));
            }
        }
    }
    l_first
}
```

### 3.1 Per-layer independence of the average

The mean is computed **per has-math layer**: `l_first`'s averaged UV depends only
on the snap vertex's corner UVs, its averaged colour only on the corner colours.
Two implementations agree on the UV layer iff they average the same snap-vertex
corner UVs with the same divisor, independent of any colour layer. This is the same
per-layer independence [`average-vert-facedata`](AVERAGE_VERT_FACEDATA.md) §5.1
states for its pooling.

### 3.2 The transient state of the *other* snap-vertex corners

Step 1 scales **every** snap-vertex corner down by `1 / tot` in place, including the
corners that are **not** `l_first`. Those corners are left holding `value / tot` —
a scaled-down fraction, not a meaningful value — at the end of phase one. On a byte
colour that is the scaled byte of §3: of four corners, one with
`(9, 30, 255, 128)` is left with `(2, 7, 63, 32)`. They are
**only** corrected if phase two later overwrites them, which happens **iff the snap
vertex is a member of the `verts` set** (§4 / §5). In the common calling convention
(`vert_snap ∈ verts`) the broadcast in phase two stamps the averaged block over
these corners, erasing the transient fraction. If a caller deliberately omits the
snap vertex from `verts`, those corners keep the `value / tot` fraction — an
observable, and a behaviour a parity implementation must reproduce rather than
"clean up" (§5). The clean way to think about it: phase one is destructive on the
snap vertex's corners *as a side effect of accumulating the mean into `l_first`*,
and phase two's broadcast is the only thing that restores them — and only if they
are named as targets.

---

## 4. Phase two — broadcast the averaged corner onto the target verts

With the averaged corner `l_first` in hand, pointmerge-facedata stamps it onto the
target set. For **every** vert in the `verts` slot, for **every** loop incident to
that vert, copy `l_first`'s **entire customdata block** onto that loop — **except**
`l_first` itself, which is skipped (it already holds the averaged value and is its
own source).

```rust
fn broadcast_averaged_corner(mesh: &mut Mesh, verts: &[Vert], l_first: Loop) {
    for &vert in verts {
        for l in mesh.loops_of_vert(vert) {        // every corner at a target vert
            if l == l_first {
                continue;                          // the source is never its own target
            }
            mesh.copy_loop_cd_block(l_first, l);   // WHOLE block, all layers (§4.1)
        }
    }
}
```

Every corner at every target vert ends up carrying the **same** customdata as
`l_first`: the same averaged UV, the same averaged colour, *and* the same value on
every other per-loop layer (§4.1). The result is that the entire target neighbourhood
shares one identical corner block — which is exactly what makes the post-weld
survivor corner coherent in the merge use case.

### 4.1 The broadcast copies the **whole** block — every per-loop layer

This is a second sharp contrast with [`average-vert-facedata`](AVERAGE_VERT_FACEDATA.md),
which only ever writes the has-math layers it averaged. Pointmerge-facedata's phase
two does a **full customdata-block copy**: it overwrites **every** per-loop layer on
the target corner, not just the has-math ones. So:

- **Has-math layers** (UVs, colours) on the target corners receive `l_first`'s
  *averaged* value (the mean from §3).
- **Non-has-math per-loop layers** (scalar Float loop layers, Float3, legacy
  non-math UV maps, per-loop ints/bytes, etc.) on the target corners receive
  `l_first`'s **raw** value — whatever that first snap corner happened to carry.
  These layers are **not** averaged (phase one skipped them), but they **are**
  overwritten by the block copy, taking on `l_first`'s value verbatim.

So a per-loop integer layer that distinguished the target corners *before* the
operator is **flattened** to `l_first`'s integer afterward — even though the
operator never "averaged" it. A parity implementation that copied only the has-math
layers would leave the non-has-math layers untouched and diverge on any fixture
that decorates a non-has-math per-loop layer with a value differing from `l_first`'s.
This whole-block copy is the operator's subtlest behaviour and the one most easily
missed.

### 4.2 The source corner `l_first` is excluded from the broadcast loop

The broadcast skips `l_first` itself. This matters when `vert_snap ∈ verts`: as the
broadcast walks the snap vertex's corners (because the snap vertex is a target),
`l_first` is among them, but it is the **source** and is left as-is (it already
holds the mean). The *other* snap-vertex corners — which phase one left as scaled
fractions (§3.2) — are overwritten with `l_first`'s block, restoring them to the
averaged value. So in the overlap case the snap vertex's whole fan ends up coherent:
`l_first` holds the mean (untouched in phase two) and its siblings are stamped with
the same mean (via the block copy).

---

## 5. The two callers' conventions, and why the overlap matters

Whether the snap vertex's non-first corners end up averaged or left as transient
fractions (§3.2) depends entirely on whether `vert_snap` is in `verts`. The two
regimes:

- **`vert_snap ∈ verts` (the common convention).** Phase two visits the snap
  vertex's corners (it is a target) and stamps `l_first`'s averaged block over every
  one except `l_first` itself. The snap vertex's whole fan is coherent afterward,
  carrying the mean on every corner. This is what the merge tools do: name the whole
  cluster as `verts`, with the survivor as `vert_snap`.

- **`vert_snap ∉ verts` (deliberate / unusual).** Phase two never visits the snap
  vertex's corners. `l_first` holds the mean; the snap vertex's *other* corners keep
  the `value / tot` fraction from phase one (§3.2); the `verts` corners receive the
  mean block. This is a strictly observable divergence from the overlap case and a
  parity implementation must reproduce it faithfully — the operator does not
  "tidy up" the snap vertex when it is not a named target.

A parity model that always re-averaged the snap vertex's whole fan (rather than only
when it is a target) would diverge on the second regime. The clean contract is the
literal two-phase one: *average into `l_first`; broadcast `l_first` to `verts`'
corners minus `l_first`* — with the snap vertex's other corners restored **only**
incidentally, when it is a target.

---

## 6. Algorithm, end to end

```rust
fn pointmerge_facedata(mesh: &mut Mesh, params: PointmergeFacedataParams) {
    // -- 6.1 divisor guard (§2.1): a loop-less snap vertex is a whole-op no-op.
    let tot = mesh.vert_face_count(params.vert_snap);
    if tot == 0 {
        return;
    }
    let fac = 1.0 / tot as f32;

    // -- 6.2 phase one (§3): average the snap vertex's corners onto its first
    //    corner, per has-math layer. Side effect: the snap vertex's OTHER corners
    //    are left holding value/tot (§3.2), corrected only if phase two visits them.
    let mut l_first: Option<Loop> = None;
    for l in mesh.loops_of_vert(params.vert_snap) {
        let first = *l_first.get_or_insert(l);
        for layer in mesh.loop_layers().filter(|l| layer_is_has_math(l.cd_type)) {
            mesh.scale_loop_value(l, layer, fac);
            if l != first {
                mesh.add_loop_value(first, layer, mesh.loop_value(l, layer));
            }
        }
    }
    let l_first = l_first.expect("tot > 0 guarantees at least one corner");

    // -- 6.3 phase two (§4): broadcast l_first's WHOLE block onto every target
    //    vert's corners, except l_first itself.
    for &vert in &params.verts {
        for l in mesh.loops_of_vert(vert) {
            if l != l_first {
                mesh.copy_loop_cd_block(l_first, l);   // every per-loop layer (§4.1)
            }
        }
    }
}
```

The operator introduces **no Euler operator** and performs **no topological
change**. Load-bearing properties:

- **Topology-invariant.** Vertex positions, edges, loop cycles, winding, normals,
  and all **non-loop** customdata (per-vert, per-edge, per-face) are unchanged. A
  topology-only canonical form sees the operator as a **no-op** — it pins nothing
  about it (§8.1).
- **Single-pivot average.** The averaged value derives **only** from `vert_snap`'s
  corners (§3), never from the `verts` set.
- **Whole-block broadcast.** Every per-loop layer on every target corner is
  overwritten with `l_first`'s block (§4.1), not just the has-math ones.
- **Mean, not midpoint.** The averaged value is the arithmetic mean (§2), not the
  bbox midpoint of the sibling operator.
- **Order sensitivity via `l_first`.** Which corner is `l_first` is fixed by the
  snap vertex's loop-fan iteration order. The averaged *value* (the mean) is
  order-independent — summation is commutative — but `l_first`'s **non-has-math**
  raw value (broadcast verbatim in §4.1) is whichever corner the iteration yielded
  first. So if the snap vertex's corners carry **different** values on a non-has-math
  per-loop layer, the broadcast value of that layer is order-dependent (it is the
  first corner's value). A parity implementation must walk the snap vertex's loop
  fan in the same order BMesh yields it to match the broadcast non-has-math value.
  That first corner is **not** arbitrary: it is fixed entirely by the mesh's
  construction history (disk + radial insertion order), and
  [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5 documents the
  exact, fully-reproducible rule that determines it — so aligning the loop-fan
  first corner is a construction-order alignment, not a tolerance question.
- **A second run (in the overlap case).** With `vert_snap ∈ verts`, every corner of
  the snap vertex has the same value after the first run. The second run scales and
  adds those copies. For UVs and float colours the result is the same value, to
  within float rounding. For byte colours it is `tot` times the scaled byte (§3),
  which is lower unless the value is a multiple of `tot`, and can be lower even
  then (§3): with four corners, a first
  result of `(6, 24, 252, 95)` becomes `(4, 24, 252, 92)`. Layers that are only
  copied do not change again.

---

## 7. Edge cases

- **Loop-less snap vertex (`tot == 0`).** Whole-operator no-op via the §2.1 divisor
  guard, regardless of what `verts` names. No average, no broadcast, no layer
  created, no error.
- **Single-corner snap vertex (`tot == 1`).** `fac = 1`, the lone corner is its own
  mean (scaled by 1, no other corner to add), so `l_first` keeps its original value,
  odd bytes included.
  The broadcast then stamps that value onto the target corners. The "average" is a
  pass-through; the broadcast is the only observable effect.
- **`vert_snap ∈ verts` (common).** The snap vertex's whole fan ends up on the mean
  (§5); the target verts' corners too. The coherent-neighbourhood case.
- **`vert_snap ∉ verts`.** The snap vertex's non-first corners keep the `value / tot`
  fraction (§3.2 / §5); only the `verts` corners get the mean. The divergent case a
  naïve "always re-average the snap fan" implementation gets wrong.
- **Empty `verts` set.** Phase one still runs (the snap vertex's corners are
  averaged into `l_first`, and its other corners are left as scaled fractions), but
  phase two broadcasts to nobody. So an empty target set with a non-loose snap vertex
  is **not** a full no-op: it leaves `l_first` on the mean and the snap vertex's other
  corners on `value / tot`. (This is a corner of the contract worth pinning — the
  divisor guard is the only full early-out.)
- **Mean differs from midpoint (vs the sibling).** A snap vertex whose corner spread
  has a mean distinct from its bbox midpoint (a clustered spread with one outlier)
  lands a different averaged value than [`average-vert-facedata`](AVERAGE_VERT_FACEDATA.md)
  would — the cleanest pin of the §2 formula.
- **Non-has-math per-loop layer present.** Flattened to `l_first`'s raw value on the
  target corners by the whole-block copy (§4.1), even though it was never averaged.
  The pin for the block-copy behaviour.
- **No has-math loop layer at all.** Phase one's per-layer loop has nothing to
  average, so `l_first` keeps its corners' original has-math values (there are none),
  but phase two **still broadcasts** the whole block — so any **non-has-math** per-loop
  layer is still flattened to `l_first`'s value. Unlike average-vert-facedata, the
  absence of a has-math layer is **not** a whole-op no-op: the block copy still fires
  on the non-has-math layers. (If there are *no* per-loop layers at all, the block
  copy has nothing to copy and the operator is a no-op.)
- **Double application (overlap case).** UVs and float colours keep the first
  result, to within rounding. A byte channel goes down again unless `tot`
  times its scaled byte gives the same value (§6).

### 7.1 Topology-invariance and the no-op-under-topology framing

Because the operator runs **no** Euler operator and moves **no** geometry, the
*entire* observable effect lives in the per-loop customdata. The two halves of the
equivalence contract:

- Compared **without** the loop layers, the post-op mesh is isomorphic to the input —
  the operator is invisible.
- Compared **with** the participating loop layers captured, the snap vertex's first
  corner carries the mean and the target corners carry `l_first`'s whole block — the
  operator is observable.

A scaffold that omits the loop-layer capture pins the *former* and misses the
*latter*, i.e. pins nothing about the operator. Capturing the loop layers is the
hard prerequisite (§8.1) — the same rule [`AVERAGE_VERT_FACEDATA.md`](AVERAGE_VERT_FACEDATA.md)
§8.1, [`COLLAPSE_UVS.md`](COLLAPSE_UVS.md) §6.2, and [`ROTATE_UVS.md`](ROTATE_UVS.md)
§6.1 follow.

---

## 8. Equivalence and testing

Two pointmerge-facedata implementations are compatible if, for every
`(verts, vert_snap)` and input mesh, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) with the participating loop layers
captured** and matching per corner. The observable contract:

- **Topology / counts** — *unchanged*. Same verts, edges, loops, faces; same winding;
  same normals. A topology-only canonical form sees the operator as a **no-op**
  (§7.1).
- **Has-math loop layers** — the snap vertex's first corner carries the arithmetic
  mean of the snap vertex's corners (§2 / §3); the target verts' corners carry that
  same averaged value (§4). Pinned **only if the canonical form captures per-loop
  values** for that layer (§8.1).
- **Non-has-math per-loop layers** — the target corners carry `l_first`'s raw value
  (§4.1). Pinned only if the canonical form captures that layer's per-loop values.
- **Non-loop customdata** (per-vert, per-edge, per-face) and corners at verts named
  in **neither** slot — unchanged in value.

### 8.1 Canonical-form coverage note — loop-layer capture is mandatory

Pointmerge-facedata is a **no-op under a topology-only canonical form**: it changes
no incidence, no winding, no normal. A scaffold that compares only topology pins
**nothing** — an implementation that correctly averages-and-broadcasts and one that
does nothing produce topologically identical meshes. To pin the operator
meaningfully the canonical form **must capture the participating loop layers'
per-loop values**, via the layer-aware snapshot (a `Loop`-domain `Float2` spec for
each UV layer, `Color` for each colour layer, and — to pin the §4.1 whole-block copy
— a spec for any non-has-math per-loop layer the fixture decorates). The harness
already canonicalises per-loop CD layers in canonical face-cycle order, so the
operator is harness-observable *if* the participating layers are in the captured
specs. The same coverage rule the average-vert-facedata, collapse-uvs, and
rotate-uvs rows follow applies here.

**Fixtures must seed a genuine value spread.** If the snap vertex's corners already
share one UV, their mean is that UV and the broadcast is a no-op on a fixture
whose targets already carry it — a correct average and a do-nothing implementation
become indistinguishable (a false pass). Every value-pinning scaffold seeds **a
spread of distinct corner values** at the snap vertex (so the mean genuinely differs
from each corner's original value) **and** distinct values at the target corners (so
the broadcast genuinely overwrites them).

### 8.2 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`, decorating each with `with_loop_uv`
(and, where relevant, `with_loop_color` / `with_loop_i32`):

- **Snap-fan averaged, broadcast to the cluster (headline).** A `disk_fan(n)` whose
  central hub vertex 0 is the **snap** vertex with `n` distinct hub corner UVs, and
  whose `verts` set is the whole cluster (hub plus the rim verts). The hub corners'
  arithmetic mean lands on every cluster corner. The UV-capturing canonical form pins
  exactly that mean — distinguishable from a no-op (corners keep their spread) and
  from the bbox midpoint (§2).

- **Mean, not midpoint (the sibling-discriminating pin).** Seed the snap vertex's
  corners with a value set whose **arithmetic mean** differs from its **bbox
  midpoint** (e.g. a clustered spread with one outlier — the mean is pulled toward
  the cluster, the midpoint sits at `(min+max)/2`). Pointmerge-facedata lands the
  mean; a regression that borrowed average-vert-facedata's midpoint snap lands a
  different value and diverges. This is the single cleanest pin against confusing the
  two operators.

- **Snap vertex distinct from the target set (the §1.1 asymmetry).** A fixture where
  `vert_snap` is one vert and `verts` is a *different* vert (or set) sharing a face,
  with **distinct** corner spreads. The averaged value comes only from `vert_snap`'s
  corners but is written to `verts`' corners — a regression that averaged the `verts`
  pool (the average-vert-facedata mistake) lands a different value. Pins that the two
  slots play different roles.

- **Snap vertex *not* in the target set leaves its fan transient (§3.2 / §5).** Run
  with `vert_snap ∉ verts`. The snap vertex's non-first corners keep the `value/tot`
  fraction; only the target corners get the mean. A regression that re-averaged the
  whole snap fan regardless diverges on the snap vertex's corners. The discriminating
  case for §5. (Requires the canonical capture to read the snap vertex's corners.)

- **Whole-block copy flattens a non-has-math layer (§4.1).** Decorate the fixture
  with a per-loop **integer** layer (`with_loop_i32`) carrying distinct values at the
  target corners, plus a UV layer. After the operator the target corners' integer
  values are all `l_first`'s integer — flattened, though never "averaged". A
  regression that copied only the has-math layers leaves the integer layer untouched
  and diverges. Pins the full-block copy. (Requires the canonical form to capture the
  integer loop layer.)

- **Colour layer averaged and broadcast (real pin).** A fixture decorated with a
  per-loop `Color` (RGBA) layer alongside UVs: the snap vertex's colour corners are
  averaged and the mean colour is broadcast over the target corners (§3 / §4). Pins
  that the participation predicate admits colour, not only UV.

- **Loop-less snap vertex — whole-op no-op (§2.1).** Select a loose vertex (or a vert
  on only wire edges) as `vert_snap`: the divisor guard fires and the whole operator
  is a no-op regardless of `verts`. A topology-only no-op check.

- **Single-corner snap vertex (§7).** A snap vertex with exactly one incident face:
  the average is a pass-through (`fac = 1`), and the broadcast stamps that one value
  onto the target corners. Isolates the broadcast from the averaging.

- **Two runs in the overlap case (§6).** With `vert_snap ∈ verts`, a second run
  leaves a UV layer as it is. It lowers a byte-colour channel whose first result is
  not a multiple of the corner count, and can lower a multiple too (§3). Compare
  after each run.

---

## 9. Relationship to neighbouring operators

- **[`average-vert-facedata`](AVERAGE_VERT_FACEDATA.md)** is the sibling and the
  operator most easily confused with this one. The §0 table is the full contrast:
  average-vert-facedata pools **all** selected verts' corners into one bounding box
  and snaps them **in place** to that box's **midpoint**, touching only has-math
  layers; pointmerge-facedata averages **only the snap vertex's** corners to their
  **arithmetic mean** and **broadcasts** that one corner's **whole block** onto a
  **separately-named** target set. Mean vs midpoint, single-pivot vs whole-pool,
  broadcast-to-others vs snap-in-place, whole-block-copy vs has-math-only — four
  independent axes of difference.

- **[`pointmerge`](POINTMERGE.md)** is the topology cousin whose name it shares.
  Pointmerge **welds** a vert cluster onto one survivor at a point; pointmerge-facedata
  performs the **customdata** preparation for that kind of merge and does **no** weld.
  In the editor merge tools the two run together — pointmerge-facedata first (to make
  the survivor's corner customdata coherent), then the weld — but they are separate
  BMOPs with separate contracts. Pointmerge-facedata has no `merge_co`, moves no vert,
  and touches no topology.

- **[`collapse_uvs`](COLLAPSE_UVS.md)** and the **`collapse`** UV blend
  ([`COLLAPSE.md`](COLLAPSE.md) §6) are the *edge-driven, midpoint-snap* members of
  the facedata family. Pointmerge-facedata shares neither their snap (it uses a mean,
  not a midpoint) nor their gather (it averages one vert's corners and broadcasts,
  rather than flooding islands across marked edges). It is the outlier of the family
  on the averaging rule.
