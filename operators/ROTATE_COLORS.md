# Rotate Colors

This document describes the **rotate-colors** operation: BMesh's "rotate the
per-corner colours around each selected face" tool. It is the **colour-layer
counterpart of [rotate-uvs](ROTATE_UVS.md)** — the *same per-face cyclic
permutation*, applied to a loop **colour** layer instead of a loop UV layer. For
each input face, rotate-colors takes one selected colour loop layer — one colour
value per loop (per face corner) — and **cycles** those values around the loop
cycle by **one corner**. Nothing else moves: no vertex changes position, no
element is created or killed, no edge is relinked, no winding is flipped, and no
*other* customdata layer is touched. The face's loops keep their vertices, their
edges, their `next`/`prev`, and every non-selected attribute; only the selected
colour value carried by each loop is overwritten with the value that sat at the
**neighbouring** corner.

Rotate-colors is one of the "permute a face's loop customdata" operators — the
colour sibling of [`rotate_uvs`](ROTATE_UVS.md) (same algorithm on the UV layer)
and the cyclic-shift counterpart of [`reverse_colors`](REVERSE_COLORS.md) (which
*reflects* the colour sequence rather than rotating it). Because the permutation
rule is *identical* to rotate-uvs, this document is deliberately a thin mirror of
[`ROTATE_UVS.md`](ROTATE_UVS.md): §2's value-not-loop framing, the corner map
`i ← (i ∓ 1) mod n`, the `use_ccw` direction semantics, the no-fixed-corner
behaviour for any `n > 1`, and the double-direction inverse identity all carry
over verbatim onto the colour domain. The **two places rotate-colors genuinely
differs** from rotate-uvs are its *layer selection* (a `color_index` parameter
rather than the single "active UV layer", §4) and its *absent-layer behaviour*
(it **cancels** rather than silently no-ops, §4.1 / §7) — exactly the two
deltas that distinguish [`reverse_colors`](REVERSE_COLORS.md) from
[`reverse_uvs`](REVERSE_UVS.md). Those sections are the load-bearing deltas; the
rest is the rotate-uvs document with "UV" read as "colour".

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | a face element buffer | (required) | The faces whose selected-colour loop values to rotate. Any face set: a single face, a connected region, a disjoint scatter, or the whole mesh. Each face is rotated independently (§5) — there is no cross-face coordination. |
| `use_ccw` | bool | `false` | Direction of the one-corner cyclic shift. `false` shifts each value **forward** along the loop cycle (a value moves from corner `i` to corner `i+1`); `true` shifts each value **backward** (from corner `i` to corner `i−1`). The two settings are exact inverses of each other (§5.2). |
| `color_index` | integer | `0` | Selects **which** colour loop layer to rotate: the `color_index`-th layer among the mesh's colour-type loop layers (§4). With a single colour layer the only valid value is `0`. |

The operator emits **no output slot**: the input faces are edited in place and
there is no new geometry to report.

Rotate-colors carries **both** a `use_ccw` direction flag (a rotation has two
senses, like rotate-uvs) **and** a `color_index` layer selector (a mesh commonly
holds several colour layers, like reverse-colors). Rotate-uvs has the former but
not the latter (it always acts on the single active UV layer); reverse-colors
has the latter but not the former (a reflection has no direction). Rotate-colors
is the family member that has both.

The operator carries no normal-recompute or multires framework tag: it changes
neither geometry nor winding, so nothing derived needs refreshing.

---

## 2. What "rotate" means — values, not loops

This section is identical in shape to [`ROTATE_UVS.md`](ROTATE_UVS.md) §2 with
"colour" substituted for "UV".

A face stores its colours as one value **per loop** — per face corner. Walk the
loop cycle in face order and you read the colour sequence
`c[0], c[1], …, c[n−1]` for an `n`-gon (loop `i` is the `i`-th corner you reach
following `next` from the face's first loop). Rotate-colors replaces that
sequence with a **one-step cyclic permutation** of itself. Which way depends on
`use_ccw`.

### 2.1 Forward shift (`use_ccw = false`)

Each corner receives the value that sat at its **predecessor** corner, with the
first corner wrapping to take the last corner's value:

```
   loop index:    0      1      2      3
   before:        c0     c1     c2     c3
   after:         c3     c0     c1     c2
```

Stated precisely: **the value at corner `i` becomes the value that was at corner
`i − 1` (mod `n`).** Equivalently, reading it the other way: the old value at
corner `i` moves *forward* to corner `i + 1` (mod `n`). The whole colour sequence
slides one corner along the loop direction, with the tail wrapping to the head.

### 2.2 Backward shift (`use_ccw = true`)

Each corner receives the value that sat at its **successor** corner, with the
last corner wrapping to take the first corner's value:

```
   loop index:    0      1      2      3
   before:        c0     c1     c2     c3
   after:         c1     c2     c3     c0
```

Stated precisely: **the value at corner `i` becomes the value that was at corner
`i + 1` (mod `n`).** Equivalently: the old value at corner `i` moves *backward*
to corner `i − 1` (mod `n`). The whole sequence slides one corner against the
loop direction, with the head wrapping to the tail.

### 2.3 The corner vertices are unchanged

In both directions the corner *vertices* are untouched. Each loop still sits at
the same vertex, bounded by the same edges, in the same place in the same loop
cycle. Only the selected colour *payload* riding on each loop is overwritten. So
after rotate-colors the face's **(corner-vertex, colour)** pairing has changed by
one step: the colour that used to label corner `i` now labels corner `i ± 1`.
That re-pairing is the entire observable effect.

### 2.4 Contrast with reverse-colors and reverse-faces

| | rotate-colors (this op) | [`reverse_colors`](REVERSE_COLORS.md) | [`reverse_faces`](REVERSE_FACES.md) |
|---|---|---|---|
| What is permuted | the **colour values** (one layer) | the **colour values** (one layer) | the **loop cycle** (topology) |
| Permutation | one-corner **cyclic shift** | full **reflection** | reverse traversal + relink |
| Has a direction flag | **yes** (`use_ccw`) | no (a reflection has no direction) | no |
| Layer selection | `color_index` | `color_index` | n/a (carries all layers) |
| Loops' vertices / edges / `next`-`prev` | unchanged | unchanged | reassigned / swapped |
| Winding / normal | unchanged | unchanged | **flipped** |
| (corner-vertex, colour) pairing | shifted by one corner | mirror-image | unchanged |

Rotate and reverse share the "permute the selected colour layer's per-loop
values, per face, in isolation" frame and differ only in *which* permutation.
Both are no-ops on topology; reverse-faces is the structural operator that
changes the loop cycle itself (and is a no-op on colour *values*). See
[`REVERSE_COLORS.md`](REVERSE_COLORS.md) §2.1 for the rotate-vs-reflect
distinction stated from the reverse side, and [`ROTATE_UVS.md`](ROTATE_UVS.md)
§2.4 for the same table on the UV domain.

---

## 3. Per-face surgery

For each input face, rotate-colors performs a single in-place one-step cyclic
permutation of the selected colour layer's per-loop values. There is no
topological surgery at all. The algorithm is the [`ROTATE_UVS.md`](ROTATE_UVS.md)
§3 permutation with "colour" read for "UV":

```rust
fn rotate_face_colors(mesh: &mut Mesh, face: Face, color_layer: LoopLayer, use_ccw: bool) {
    let loops: Vec<Loop> = face_loops(mesh, face).collect(); // loop-cycle order
    let n = loops.len();
    let saved: Vec<Color> = loops.iter().map(|&l| mesh.color(l, color_layer)).collect();
    for (i, &l) in loops.iter().enumerate() {
        let source = if use_ccw {
            (i + 1) % n          // corner i takes its successor's colour  (§2.2)
        } else {
            (i + n - 1) % n      // corner i takes its predecessor's colour (§2.1)
        };
        mesh.set_color(l, color_layer, saved[source]);
    }
}
```

The scratch copy matters: a one-corner shift overwrites a value that an adjacent
corner still needs, so writing in place without saving the originals would
clobber. An allocation-free equivalent walks the loop cycle once carrying a
single held-over value (the "previous" colour for a forward shift, the "next"
colour for a backward shift) and finally wraps that carried value into the
first/last corner; it is exactly as correct. Either way the result is the single
cyclic-shift mapping of §2.

The copy moves **whole colour values** of whatever width the selected colour
layer has (§4): a 4-component float colour or a packed byte colour. The
permutation is identical regardless of width — it is the *layout* of the value
that differs, not the corner mapping. No other layer is read or written. Vertex
positions, edges, the loop cycle, face/vertex/edge customdata, and any
**non-selected** colour or UV layers are all bystanders (§4).

---

## 4. Layer selection — by colour index

This is the **first** of the two places rotate-colors diverges from rotate-uvs,
and it is exactly [`REVERSE_COLORS.md`](REVERSE_COLORS.md) §4 carried onto the
rotation.

A mesh's loop domain may carry several colour layers. Two storage flavours both
count as "colour layers" for selection purposes:

- a **float colour** layer (four `f32` components — RGBA), and
- a **byte colour** layer (four `u8` components).

Rotate-colors enumerates the loop-domain colour layers **in their stored order**,
skipping non-colour layers (UVs, generic float/int layers), and acts on the
**`color_index`-th** one (§1). With the default `color_index = 0` it rotates the
**first** colour layer. This is unlike rotate-uvs, which has no index parameter
and always acts on the single *active* UV layer ([`ROTATE_UVS.md`](ROTATE_UVS.md)
§4): colour layers are commonly multiple, so the operator is told *which* by index
rather than by an active flag.

Selection is by **position among colour layers**, not by overall layer position:

- With **one** colour layer (the common case, and most A/B fixtures here), it is
  colour index `0` and is the one rotated.
- With **several** colour layers, `color_index` picks exactly one; the other
  colour layers, and all UV/other layers, are **not** rotated. An implementation
  that rotated *all* colour layers, or resolved the wrong index, would diverge.
  This multi-layer selection is pinned cross-backend over the
  `quad_two_color_layers` fixture (§4.2 / §6.2).

> **Implementation note.** "Colour layer `k`" means the `k`-th loop-domain layer
> whose type is one of the colour types, counted in stored order. Rotate-colors
> never changes which layers exist or their order; it only rewrites the selected
> layer's values. An implementation that models a single "active colour layer"
> reproduces BMesh exactly **only for `color_index = 0` on a single colour
> layer**. To match a non-default `color_index` it must resolve the
> `color_index`-th colour layer in stored order (§4.2). The general
> multi-colour-layer index axis is pinned cross-backend in §6.2.

### 4.1 Absent layer — cancel, not silent no-op

This is the **second** divergence from rotate-uvs, and the subtle one. It is the
same delta [`reverse_colors`](REVERSE_COLORS.md) §4.1 carries over reverse-uvs.

If the requested colour layer does not resolve — there is **no** colour layer at
all, or `color_index` is out of range for the colour layers present — BMesh's
rotate-colors **raises a cancelling error** and makes no change. The mesh is left
exactly as it was. Contrast rotate-uvs, which when no active UV layer exists
simply *visits its faces and finds nothing to permute* — a silent no-op
([`ROTATE_UVS.md`](ROTATE_UVS.md) §4). Both leave the mesh unchanged, so the two
are **observably identical at the mesh level** (no topology change, no layer
created), but the *mechanism* differs: rotate-uvs no-ops by finding an empty
layer set, rotate-colors no-ops by cancelling on an invalid index.

For parity testing the observable contract is what matters: **with no colour
layer (or an out-of-range index) the mesh is unchanged and no colour layer is
created** (§7). A harness driving the operator through a wrapper that swallows the
cancel sees a clean no-op; one that surfaces the cancel as an error sees the
error — but in neither case is the mesh mutated.

### 4.2 The colour-layer selection principle, self-contained

This subsection states the selection rule on its own terms, so an implementor can
reproduce it without cross-referencing the reverse-colors or rotate-uvs siblings.
Rotate-colors picks **exactly one** loop layer to rotate, and the choice is fully
determined by two things: the mesh's colour-type loop layers in **stored
(registration) order**, and the `color_index` parameter. It is identical to
[`REVERSE_COLORS.md`](REVERSE_COLORS.md) §4.2 — only the permutation applied to
the selected layer differs (a one-corner shift here, a reflection there).

1. **Enumerate the colour-type loop layers in stored order.** Walk the loop
   domain's layers in the order they were created. Keep only those whose type is
   a colour type (float colour or byte colour, §4); skip UV layers, generic
   float/int layers, and every non-loop domain. Call the survivors
   `colour[0], colour[1], …` — `colour[0]` is the **first-created** colour layer.

2. **Select `colour[color_index]`.** With the default `color_index = 0` the
   operator rotates `colour[0]`, the first-created colour layer. With
   `color_index = 1` it rotates `colour[1]`, the second-created colour layer, and
   so on. The index counts **among colour layers only**, not among all loop
   layers — interleaved UV or float layers do not shift the count. Selection is
   purely positional by `color_index` over the colour layers in stored order;
   there is no active-layer flag indirection (unlike rotate-uvs, which resolves
   the mesh's *active* UV layer, §4).

3. **Every non-selected layer is left intact.** The other colour layers, all UV
   layers, and all generic loop / vertex / edge / face layers keep every value.
   Rotating `colour[color_index]` touches that layer and nothing else. An
   implementation that rotated *all* colour layers, or resolved the wrong index,
   diverges on the bystander layers.

4. **Unresolved index cancels (§4.1).** If there is no colour layer, or
   `color_index` is past the last colour layer, the selection fails and the whole
   operator cancels with no change (§4.1).

The **first-created-is-index-0** rule is the load-bearing fact for parity:
register `col0` then `col1`, and `color_index = 0` is `col0`, `color_index = 1`
is `col1`, on every conforming back-end. A back-end that models a single "active
colour layer" reproduces BMesh exactly for `color_index = 0`; to match
`color_index = 1` it must resolve the second-registered colour layer. Both
selections are pinned cross-backend in §6.2 by
`rotate_colors_color_index_0_first_layer_bystander` and
`rotate_colors_color_index_1_second_layer_selected`.

---

## 5. Algorithm, end to end

```rust
fn rotate_colors(mesh: &mut Mesh, params: RotateColorsParams) {
    // Resolve the colour layer by index. Unresolved ⇒ cancel, mesh untouched.
    let color_layer = match mesh.color_layer_by_index(params.color_index) {
        Some(layer) => layer,
        None => return cancel(),  // §4.1 — no change
    };

    for face in params.faces {
        rotate_face_colors(mesh, face, color_layer, params.use_ccw); // §3
    }
}
```

The operator introduces **no Euler operator** and performs **no topological
change**. Because each face is handled in isolation:

- **Order-independence.** Rotating the colours of a set of faces in any order
  yields the same result. There is no cross-face state — a face's colour rotation
  reads and writes only that face's own loops.
- **Per-face periodicity.** Applying the same-direction rotation `n` times to an
  `n`-gon restores its original colours (a one-step cyclic shift has order `n`).
  In particular, on a triangle three identical rotations are the identity; on a
  quad four are.

### 5.1 Worked example — quad, both directions

Take a quad with corner→colour pairs `(v0→A) (v1→B) (v2→C) (v3→D)`.

**Forward (`use_ccw = false`).** Corner `i` takes corner `i−1`'s colour; the last
value `D` wraps to the first corner:

```
   before:   v0→A   v1→B   v2→C   v3→D
   after:    v0→D   v1→A   v2→B   v3→C
```

So `A` slid from corner 0 to corner 1, `B` from 1 to 2, `C` from 2 to 3, and `D`
wrapped from corner 3 to corner 0.

**Backward (`use_ccw = true`).** Corner `i` takes corner `i+1`'s colour; the first
value `A` wraps to the last corner:

```
   before:   v0→A   v1→B   v2→C   v3→D
   after:    v0→B   v1→C   v2→D   v3→A
```

So `B` slid from corner 1 to corner 0, `C` from 2 to 1, `D` from 3 to 2, and `A`
wrapped from corner 0 to corner 3.

**Triangle (`n = 3`).** Corner→colour pairs `(v0→A) (v1→B) (v2→C)`. Forward gives
`v0→C, v1→A, v2→B`; backward gives `v0→B, v1→C, v2→A`. Unlike reverse-colors
(which holds the centre corner fixed on odd `n`,
[`REVERSE_COLORS.md`](REVERSE_COLORS.md) §5.1), **rotate-colors holds no corner
fixed for any `n > 1`** — every corner's value moves. This is the clearest single
observation that distinguishes a rotate from a reverse: on a triangle, reverse
leaves the middle corner alone while rotate moves all three.

### 5.2 The two directions are exact inverses

Forward and backward are mutual inverses: rotating a face forward and then
backward (or backward then forward) restores the original colours exactly.
Forward shifts each value to corner `i+1`; backward shifts each value to corner
`i−1`; composed, every value returns to where it started. So `rotate(ccw=false)`
followed by `rotate(ccw=true)` is the identity, and vice versa. (This is the
rotate counterpart of reverse-colors being its own inverse,
[`REVERSE_COLORS.md`](REVERSE_COLORS.md) §5 — but here the inverse is the
*opposite-direction* rotation, not a repeat of the same call. It mirrors
[`ROTATE_UVS.md`](ROTATE_UVS.md) §5.2 on the colour domain.)

---

## 6. Equivalence and testing

Two rotate-colors implementations are compatible if, for every input face set and
each `use_ccw` value, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) with the selected colour layer
captured** and matching per corner. The observable contract mirrors
[`ROTATE_UVS.md`](ROTATE_UVS.md) §6:

- **Topology / counts** — *unchanged*. Same verts, edges, loops, faces; same
  winding; same normals. A topology-only canonical form sees rotate-colors as a
  **no-op** — it pins nothing about the operator (§6.1).
- **Selected colour layer** — each rotated face's per-corner colours are the
  original values shifted one corner in the chosen direction (§2). This is the
  **only** observable change, and it is pinned **only if the canonical form
  captures per-loop colour values** (§6.1).
- **All other customdata** — every non-selected layer (other colour layers, UV
  layers, vertex/edge/face layers) is unchanged in value (§4).

### 6.1 Canonical-form coverage note — colour capture is mandatory

Rotate-colors is a **no-op under a topology-only canonical form**: it changes no
incidence, no winding, and no normal. A scaffold that compares only topology pins
**nothing** — an implementation that correctly rotates and one that does nothing
produce topologically identical meshes. To pin rotate-colors meaningfully the
canonical form **must capture the selected colour layer's per-loop values**, via
the layer-aware snapshot (`from_*_with_layers` with a `Loop`-domain `Color` spec
for the colour layer). The harness already canonicalises per-loop CD layers in
canonical face-cycle order — rotate-colors is therefore harness-observable, *if*
the colour layer is included in the captured specs. The four-component float
colour (`CD_PROP_COLOR`) is the captured representation here; the harness reads
its four floats per corner and quantises them like positions, so a divergent
colour at otherwise-identical topology is caught. This is the same colour-capture
infrastructure [`REVERSE_COLORS.md`](REVERSE_COLORS.md) §6.1 relies on — no new
compare plumbing is needed.

**The fixture's colours must be asymmetric under rotation.** Exactly as for
rotate-uvs ([`ROTATE_UVS.md`](ROTATE_UVS.md) §6.1): the canonical loop-CD form
re-orders each face's per-corner values by the same rotation/reflection it applies
to that face's *vertex* sequence (so two isomorphic meshes line up
corner-for-corner). For a fixed face topology this `(start, reversed)` choice is
**fixed** — it depends on the vertices, not the colours — so the original and
rotated colour sequences both pass through the *same* permutation. They diverge in
the canonical form **iff** the rotation genuinely re-pairs corners with values,
i.e. iff the per-corner colours are not invariant under a one-corner cyclic shift.
A fixture whose corner colours are all **distinct** guarantees the rotation is
observable, and — crucially — guarantees the **forward** and **backward**
rotations land *different* colour sets, so the `use_ccw` flag is itself pinned. A
fixture with all-equal corner colours (a "rotationally symmetric" labelling) would
make even a correct rotate indistinguishable from a no-op, and would make both
directions look identical — a false pass. Every scaffold below seeds **distinct**
per-corner colours.

> **Distinguishing rotate from reverse, and forward from backward.** With distinct
> corner colours, a *reverse*-colors regression lands a reflected sequence, which
> differs from either rotation; and a *wrong-direction* regression lands the
> opposite shift. So a distinct-colour fixture compared with the colour-capturing
> canonical form simultaneously pins (a) rotate ≠ no-op, (b) rotate ≠ reverse, and
> (c) forward ≠ backward. The direction-contrast scaffold (§6.2) makes (c)
> explicit by asserting the two directions produce *different* canonical forms on
> the same input.

> **Single-face observability.** Like rotate-uvs (and unlike reverse-faces, whose
> flip is invisible on an isolated face), rotate-colors **is** observable on a
> single isolated face: the per-corner colour values are captured directly, so the
> shifted labelling differs from the original whenever the colours are asymmetric.
> No un-rotated neighbour is needed. This is why the headline scaffold can be a
> lone decorated quad.

### 6.2 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`, decorating each with
`with_loop_color` (a single `CD_PROP_COLOR` loop layer of distinct corner
colours, §6.1; `color_index = 0` resolves it, §4):

- **Single quad, forward shift (headline).** A lone `quad` with four distinct
  colours `A,B,C,D`. Rotate-colors with `use_ccw = false` must produce per-corner
  labelling `D,A,B,C` (§5.1); the layer-aware canonical form pins exactly that.
  Observable on one face (§6.1).

- **Single quad, backward shift (direction sibling).** The same lone `quad`,
  `use_ccw = true`, must produce `B,C,D,A` (§5.1). Pins the backward mapping and
  the `use_ccw = true` branch.

- **Direction contrast — forward ≠ backward.** On the same decorated quad, the
  forward and backward results have *different* colour-capturing canonical forms.
  This is the contrast pin: without it, a regression that ignores `use_ccw`
  (always shifting one way) still passes both single-direction pins on a quad only
  if it happened to pick that way — the explicit "they differ" assertion
  forecloses a flag-ignoring implementation. (The forward and backward canonical
  forms on a quad genuinely differ because `D,A,B,C ≠ B,C,D,A` for distinct
  values.)

- **Multi-face manifold — every face independently rotated.** A `cube` with each
  face's four corners carrying distinct colours. Rotating all six faces (one
  direction) rotates each face's colours independently (§5); the per-face
  per-corner capture pins all six. Exercises the element-buffer routing visiting
  every named face.

- **Mixed arity — tri and quad together.** `mixed_tri_quad_set` (two triangles +
  one quad) decorated per corner. Rotating the whole set rotates the 3-corner
  faces and the 4-corner face by the same one-step rule (§5.1), pinning that
  per-face routing handles differing arities and that **no corner is held fixed**
  on the odd-`n` faces (the rotate-vs-reverse tell, §5.1).

- **Inverse pair is identity (forward then backward).** Rotating a face forward
  then backward restores the original labelling (§5.2). A colour-capturing
  comparison against the untouched mesh confirms it; pins that the two directions
  are exact inverses.

- **No colour layer present — no-op (cancel).** On a fixture with **no** colour
  layer, rotate-colors cancels and the mesh is unchanged (§4.1); no colour layer
  is created. With no colour layer the canonical form has nothing to capture, so
  this is a topology-only no-op check — it documents the absent-layer **cancel**
  branch (the rotate-colors-specific delta from rotate-uvs's silent no-op).

The next two cases pin the colour-layer **selection** principle (§4.2) across
both back-ends. They share the `quad_two_color_layers` fixture: a lone quad
carrying two distinct `CD_PROP_COLOR` loop layers, `col0` registered first and
`col1` second, with disjoint, rotation-asymmetric value ranges so a wrong-layer
or wrong-index regression diverges in the layer-aware capture.

- **`color_index = 0` rotates the first layer, second is the bystander.** With
  two colour layers present, the default `color_index = 0` rotates `col0` (the
  first-created colour layer) and `col1` is left intact (§4 / §4.1 / §4.2). The
  layer-aware canonical form captures **both** layers, so the cross-backend
  equality simultaneously pins that `col0` rotated identically on both sides and
  `col1` is untouched on both. Pinned by
  `rotate_colors_color_index_0_first_layer_bystander`.

- **`color_index = 1` rotates the second layer, first is the bystander.** The
  mirror of the default-index case (§4.2): explicit `color_index = 1` rotates
  `col1` (the second-created colour layer) and leaves `col0` intact. This is the
  case that distinguishes a back-end honouring the index from one that always
  rotates the first colour layer. Pinned by
  `rotate_colors_color_index_1_second_layer_selected`, which drives the oracle via
  `bms_rotate_colors(.., use_ccw, 1)` and the candidate via
  `LoopMesh::rotate_colors_indexed(&faces, use_ccw, 1)`.

Together these two cases pin the full **first-created-is-index-0** selection
contract (§4.2) and that exactly the selected colour layer — no more, no fewer —
is rotated. Same selection axis as [`REVERSE_COLORS.md`](REVERSE_COLORS.md) §6.2
and the multi-UV row of [`ROTATE_UVS.md`](ROTATE_UVS.md) §6.2.

---

## 7. Edge cases

- **Single face.** Rotated in isolation; observable directly via the colour
  capture (§6.1) — no neighbour required.
- **Triangle / odd n-gon.** Every corner moves (no fixed corner for `n > 1`),
  unlike reverse-colors (§5.1). The same one-step rule covers every length.
- **Even n-gon.** Same one-step rule; every value moves.
- **Two-corner / degenerate faces.** A 2-gon (if present) swaps its two corner
  colours in either direction (a one-step shift on length 2 is a swap, and
  forward = backward there). A 1-gon (degenerate) has a single corner whose only
  neighbour is itself, so the rotate is a no-op on it. The general rule handles
  both without a special case.
- **No colour layer / out-of-range `color_index`.** Whole-operator no-op via
  **cancel** (§4.1): the layer does not resolve, the operator raises a cancelling
  error, and the mesh is left untouched. No colour layer is created. (This is the
  rotate-colors-specific contrast with rotate-uvs's *silent* no-op.)
- **Non-selected colour / UV layers.** Left untouched — only the
  `color_index`-selected colour layer is rotated (§4).
- **Wire edge / loose vert in input.** The input slot is a **face** buffer, so
  non-face elements cannot be named; there is nothing to rotate on an element with
  no loops. A mixed selection routed here simply ignores non-faces.
- **Empty input.** No faces named — a no-op. (Note: an empty *face* set still
  resolves the colour layer first; with a colour layer present and no faces, the
  loop does nothing. With *no* colour layer it cancels regardless, §4.1.)
- **Direction round-trip.** Forward then backward (or vice versa) restores the
  original colours exactly (§5.2); the same-direction rotation has order `n` on an
  `n`-gon (§5).

---

## 8. Relationship to neighbouring operators

- **rotate-uvs** ([`ROTATE_UVS.md`](ROTATE_UVS.md)) is the **exact same cyclic
  permutation on the UV layer**. Rotate-colors reuses that document's
  value-not-loop framing (§2), corner map `i ← (i ∓ 1) mod n` (§2 / §5.1),
  `use_ccw` direction semantics, no-fixed-corner rule (§5.1), and double-direction
  inverse identity (§5.2) verbatim. The only behavioural deltas are layer
  selection (a `color_index` parameter vs the single active UV layer, §4) and
  absent-layer handling (cancel vs silent no-op, §4.1).

- **reverse-colors** ([`REVERSE_COLORS.md`](REVERSE_COLORS.md)) is the
  *reflection* counterpart on the same selected colour layer: instead of cycling
  the sequence by one corner it reverses it end-to-end. Reverse has no direction
  flag (a reflection reads the same both ways) and holds the centre corner fixed
  on odd `n`; rotate has the `use_ccw` flag and holds no corner fixed. Both share
  the `color_index` selection (§4) and the absent-layer **cancel** (§4.1), and
  both are no-ops on topology. Rotate-colors is to reverse-colors what
  [`rotate_uvs`](ROTATE_UVS.md) is to [`reverse_uvs`](REVERSE_UVS.md).

- **reverse-faces** ([`REVERSE_FACES.md`](REVERSE_FACES.md)) is the structural
  operator to contrast against (§2.4): it reverses a face's *loop cycle* (topology
  and winding), carrying each loop's colour along **unchanged in value**;
  rotate-colors rewrites the colour *values* while leaving the loop cycle in place.
