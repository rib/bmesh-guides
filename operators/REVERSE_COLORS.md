# Reverse Colors

This document describes the **reverse-colors** operation: BMesh's "reverse the
per-corner colours around each selected face" tool. It is the **colour-layer
counterpart of [reverse-uvs](REVERSE_UVS.md)** — the *same per-face permutation*,
applied to a loop **colour** layer instead of a loop UV layer. For each input
face, reverse-colors takes one selected colour loop layer — one colour value per
loop (per face corner) — and **reverses the order** in which those values sit
around the loop cycle. Nothing else moves: no vertex changes position, no element
is created or killed, no edge is relinked, no winding is flipped, and no *other*
customdata layer is touched. The face's loops keep their vertices, their edges,
their `next`/`prev`, and every non-selected attribute; only the selected colour
value carried by each loop is overwritten with the value that sat at the
**mirror-image** corner.

Reverse-colors is one of the "permute a face's loop customdata" operators — the
colour sibling of [`reverse_uvs`](REVERSE_UVS.md) (same algorithm on the UV
layer) and the reflection-counterpart of `rotate_colors` (which cycles the
colour values by one corner rather than reversing them). Because the permutation
rule is *identical* to reverse-uvs, this document is deliberately a thin mirror
of [`REVERSE_UVS.md`](REVERSE_UVS.md): §2's value-not-loop framing, the
corner-map `i ← n − 1 − i`, the odd-`n` centre-fixed / even-`n` no-fixed-corner
behaviour, and the double-reverse identity all carry over verbatim onto the
colour domain. The **two places reverse-colors genuinely differs** from
reverse-uvs are its *layer selection* (a `color_index` parameter rather than the
single "active UV layer", §4) and its *absent-layer behaviour* (it **cancels**
rather than silently no-ops, §4.1 / §7) — those sections are the load-bearing
deltas; the rest is the reverse-uvs document with "UV" read as "colour".

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | a face element buffer | (required) | The faces whose selected-colour loop values to reverse. Any face set: a single face, a connected region, a disjoint scatter, or the whole mesh. Each face is reversed independently (§5) — there is no cross-face coordination. |
| `color_index` | integer | `0` | Selects **which** colour loop layer to reverse: the `color_index`-th layer among the mesh's colour-type loop layers (§4). With a single colour layer the only valid value is `0`. |

The operator emits **no output slot**: the input faces are edited in place and
there is no new geometry to report.

Unlike reverse-uvs — which has **no** layer parameter because there is exactly
one "active" UV layer to act on — reverse-colors carries a **`color_index`**
because a mesh commonly holds *several* colour layers, and the operator must be
told which one to reverse (§4). There is still **no** `use_ccw` / direction flag:
a reversal has no "direction" to choose — reversing a sequence is its own thing,
the same result whichever way you read it. (Only the *rotate* operators expose a
direction flag.)

The operator carries no normal-recompute or multires framework tag: it changes
neither geometry nor winding, so nothing derived needs refreshing.

---

## 2. What "reverse" means — values, not loops

This section is identical in shape to [`REVERSE_UVS.md`](REVERSE_UVS.md) §2 with
"colour" substituted for "UV".

A face stores its colours as one value **per loop** — per face corner. Walk the
loop cycle in face order and you read the colour sequence
`c[0], c[1], …, c[n-1]` for an `n`-gon (loop `i` is the `i`-th corner you reach
following `next` from the face's first loop). Reverse-colors replaces that
sequence with its **full reversal**:

```
   loop index:    0      1      2      3
   before:        c0     c1     c2     c3
   after:         c3     c2     c1     c0
```

Equivalently: **the value at loop `i` becomes the value that was at loop
`n − 1 − i`.** This is a plain array reverse. There is no pivot held fixed — in
particular **loop 0 does *not* keep its own value** (it receives the *last*
loop's value). For a quad the four corner values are simply read back-to-front;
loop 0 ⇄ loop 3 and loop 1 ⇄ loop 2 swap.

The corner *vertices* are unchanged. Each loop still sits at the same vertex,
bounded by the same edges, in the same place in the same loop cycle. Only the
selected colour *payload* riding on each loop is overwritten. So after
reverse-colors the face's **(corner-vertex, colour)** pairing has changed: the
colour that used to label corner 0 now labels corner `n − 1`, and so on. That
re-pairing is the entire observable effect.

### 2.1 Contrast with reverse-faces

Exactly as for reverse-uvs ([`REVERSE_UVS.md`](REVERSE_UVS.md) §2.1): both
[`reverse_faces`](REVERSE_FACES.md) and reverse-colors "walk the loop cycle of a
face", but they move *different things*. Reverse-faces reverses the **loop cycle**
(topology + winding), carrying each loop's colour along **unchanged in value**;
reverse-colors leaves the loop cycle exactly where it is and reverses the
**colour values**. Put the two side by side on a quad with corner→colour pairs
`(v0→A) (v1→B) (v2→C) (v3→D)`:

[![Reverse Faces goes from v0 to v3 and keeps A at v0. Reverse Colors goes from v0 to v1 and puts D at v0.](../assets/illustrations/reverse-colors-winding-light.webp)](../assets/illustrations/reverse-colors-winding-light.webp)

*Both operations start from the same quad. The input walk v0 → v1 → v2 → v3 → v0
has corner colours A, B, C, D in that order. Reverse Faces follows
v0 → v3 → v2 → v1 → v0 and keeps A at v0. Reverse Colors follows
v0 → v1 → v2 → v3 → v0 and puts D at v0.*

<details markdown>
<summary>Text diagram</summary>

```
   reverse_faces:  the cycle is walked the other way, but each loop keeps its
                   own colour, so the (vertex, colour) pairs are still
                       (v0→A) (v1→B) (v2→C) (v3→D)
                   — only the *order you encounter them* reverses.

   reverse_colors: the cycle is untouched, but the colour payloads reverse, so
                   the (vertex, colour) pairs become
                       (v0→D) (v1→C) (v2→B) (v3→A)
                   — same corners, mirror-image colour labelling.
```

</details>

Reverse-colors is the operator that **actually changes which colour a given
corner carries**; reverse-faces never does.

---

## 3. Per-face surgery

For each input face, reverse-colors performs a single in-place permutation of
the selected colour layer's per-loop values. There is no topological surgery at
all. The algorithm is the [`REVERSE_UVS.md`](REVERSE_UVS.md) §3 permutation with
"colour" read for "UV":

```rust
fn reverse_face_colors(mesh: &mut Mesh, face: Face, color_layer: LoopLayer) {
    let loops: Vec<Loop> = face_loops(mesh, face).collect(); // loop-cycle order
    let n = loops.len();
    let saved: Vec<Color> = loops.iter().map(|&l| mesh.color(l, color_layer)).collect();
    for (i, &l) in loops.iter().enumerate() {
        // The value at corner i becomes the value that sat at the mirror corner.
        mesh.set_color(l, color_layer, saved[n - 1 - i]);
    }
}
```

The scratch copy matters: writing in place without it would clobber values still
needed for later corners. A two-pointer in-place swap (`i` from the front,
`n−1−i` from the back, swapping until they meet) is the allocation-free
equivalent and is exactly as correct — for even `n` every value moves, for odd
`n` the middle corner swaps with itself and so is left untouched (§5.1).

The copy moves **whole colour values** of whatever width the selected colour
layer has (§4): a 4-component float colour or a packed byte colour. The
permutation is identical regardless of width — it is the *layout* of the value
that differs, not the corner mapping. No other layer is read or written. Vertex
positions, edges, the loop cycle, face/vertex/edge customdata, and any
**non-selected** colour or UV layers are all bystanders (§4).

---

## 4. Layer selection — by colour index

This is the **first** of the two places reverse-colors diverges from reverse-uvs.

A mesh's loop domain may carry several colour layers. Two storage flavours both
count as "colour layers" for selection purposes:

- a **float colour** layer (four `f32` components — RGBA), and
- a **byte colour** layer (four `u8` components).

Reverse-colors enumerates the loop-domain colour layers **in their stored
order**, skipping non-colour layers (UVs, generic float/int layers), and acts on
the **`color_index`-th** one (§1). With the default `color_index = 0` it reverses
the **first** colour layer. This is unlike reverse-uvs, which has no index
parameter and always acts on the single *active* UV layer
([`REVERSE_UVS.md`](REVERSE_UVS.md) §4): colour layers are commonly multiple, so
the operator is told *which* by index rather than by an active flag.

Selection is by **position among colour layers**, not by overall layer position:

- With **one** colour layer (the common case, and every A/B fixture here), it is
  colour index `0` and is the one reversed.
- With **several** colour layers, `color_index` picks exactly one; the other
  colour layers, and all UV/other layers, are **not** reversed. An implementation
  that reversed *all* colour layers, or resolved the wrong index, would diverge.

> **Implementation note.** "Colour layer `k`" means the `k`-th loop-domain layer
> whose type is one of the colour types, counted in stored order. Reverse-colors
> never changes which layers exist or their order; it only rewrites the selected
> layer's values.

### 4.1 Absent layer — cancel, not silent no-op

This is the **second** divergence from reverse-uvs, and the subtle one.

If the requested colour layer does not resolve — there is **no** colour layer at
all, or `color_index` is out of range for the colour layers present — BMesh's
reverse-colors **raises a cancelling error** and makes no change. The mesh is
left exactly as it was. Contrast reverse-uvs, which when no active UV layer
exists simply *visits its faces and finds nothing to permute* — a silent no-op
([`REVERSE_UVS.md`](REVERSE_UVS.md) §4). Both leave the mesh unchanged, so the
two are **observably identical at the mesh level** (no topology change, no layer
created), but the *mechanism* differs: reverse-uvs no-ops by finding an empty
layer set, reverse-colors no-ops by cancelling on an invalid index.

For parity testing the observable contract is what matters: **with no colour
layer (or an out-of-range index) the mesh is unchanged and no colour layer is
created** (§7). A harness driving the operator through a wrapper that swallows
the cancel sees a clean no-op; one that surfaces the cancel as an error sees the
error — but in neither case is the mesh mutated.

### 4.2 The colour-layer selection principle, self-contained

This subsection states the selection rule on its own terms, so an implementor can
reproduce it without cross-referencing the UV sibling. Reverse-colors picks
**exactly one** loop layer to reverse, and the choice is fully determined by two
things: the mesh's colour-type loop layers in **stored (registration) order**,
and the `color_index` parameter.

1. **Enumerate the colour-type loop layers in stored order.** Walk the loop
   domain's layers in the order they were created. Keep only those whose type is
   a colour type (float colour or byte colour, §4); skip UV layers, generic
   float/int layers, and every non-loop domain. Call the survivors
   `colour[0], colour[1], …` — `colour[0]` is the **first-created** colour layer.

2. **Select `colour[color_index]`.** With the default `color_index = 0` the
   operator reverses `colour[0]`, the first-created colour layer. With
   `color_index = 1` it reverses `colour[1]`, the second-created colour layer,
   and so on. The index counts **among colour layers only**, not among all loop
   layers — interleaved UV or float layers do not shift the count. Selection is
   purely positional by `color_index` over the colour layers in stored order;
   there is no active-layer flag indirection (unlike reverse-uvs, which resolves
   the mesh's *active* UV layer).

3. **Every non-selected layer is left intact.** The other colour layers, all UV
   layers, and all generic loop / vertex / edge / face layers keep every value.
   Reversing `colour[color_index]` touches that layer and nothing else. An
   implementation that reversed *all* colour layers, or resolved the wrong
   index, diverges on the bystander layers.

4. **Unresolved index cancels (§4.1).** If there is no colour layer, or
   `color_index` is past the last colour layer, the selection fails and the whole
   operator cancels with no change (§4.1).

The **first-created-is-index-0** rule is the load-bearing fact for parity:
register `col0` then `col1`, and `color_index = 0` is `col0`, `color_index = 1`
is `col1`, on every conforming back-end. A back-end that models a single "active
colour layer" reproduces BMesh exactly for `color_index = 0`; to match
`color_index = 1` it must resolve the second-registered colour layer. Both
selections are pinned cross-backend in §6.2.

---

## 5. Algorithm, end to end

```rust
fn reverse_colors(mesh: &mut Mesh, params: ReverseColorsParams) {
    // Resolve the colour layer by index. Unresolved ⇒ cancel, mesh untouched.
    let color_layer = match mesh.color_layer_by_index(params.color_index) {
        Some(layer) => layer,
        None => return cancel(),  // §4.1 — no change
    };

    for face in params.faces {
        reverse_face_colors(mesh, face, color_layer); // §3
    }
}
```

The operator introduces **no Euler operator** and performs **no topological
change**. Because each face is handled in isolation, the two structural
properties carry over from reverse-uvs verbatim:

- **Order-independence.** Reversing the colours of a set of faces in any order
  yields the same result. There is no cross-face state.
- **Idempotence under double application.** Reversing the same face set twice
  restores the original colours exactly: reversing a sequence twice is the
  identity (§7). So reverse-colors is its own inverse.

### 5.1 Worked example — quad, triangle, and odd n-gon

These are the [`REVERSE_UVS.md`](REVERSE_UVS.md) §5.1 worked examples with colours
in place of UVs; the mapping is identical.

**Quad (`n = 4`, even).** Corner→colour pairs `(v0→A) (v1→B) (v2→C) (v3→D)`.
Every corner moves; loop 0 ⇄ loop 3 and loop 1 ⇄ loop 2:

```
   before:   v0→A   v1→B   v2→C   v3→D
   after:    v0→D   v1→C   v2→B   v3→A
```

**Triangle (`n = 3`, odd).** Corner→colour pairs `(v0→A) (v1→B) (v2→C)`. The
middle corner `v1` keeps `B` (it swaps with itself); the two ends exchange:

```
   before:   v0→A   v1→B   v2→C
   after:    v0→C   v1→B   v2→A
```

**Pentagon (`n = 5`, odd).** Corner→colour pairs `(v0→A) (v1→B) (v2→C) (v3→D)
(v4→E)`. The centre corner `v2` keeps `C`; the two pairs `{v0,v4}` and `{v1,v3}`
exchange:

```
   before:   v0→A   v1→B   v2→C   v3→D   v4→E
   after:    v0→E   v1→D   v2→C   v3→B   v4→A
```

The general rule across every arity is the same single statement from §2: corner
`i` ends up with the colour that sat at corner `n − 1 − i`. For odd `n` the
centre corner (`i = (n−1)/2`) is its own mirror and so is left unchanged; for
even `n` no corner is fixed.

---

## 6. Equivalence and testing

Two reverse-colors implementations are compatible if, for every input face set,
the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) with the selected colour layer
captured** and matching per corner. The observable contract mirrors
[`REVERSE_UVS.md`](REVERSE_UVS.md) §6:

- **Topology / counts** — *unchanged*. Same verts, edges, loops, faces; same
  winding; same normals. A topology-only canonical form sees reverse-colors as a
  **no-op** — it pins nothing about the operator (§6.1).
- **Selected colour layer** — each reversed face's per-corner colours are the
  original values in reversed corner order (§2). This is the **only** observable
  change, and it is pinned **only if the canonical form captures per-loop colour
  values** (§6.1).
- **All other customdata** — every non-selected layer (other colour layers, UV
  layers, vertex/edge/face layers) is unchanged in value (§4).

### 6.1 Canonical-form coverage note — colour capture is mandatory

Reverse-colors is a **no-op under a topology-only canonical form**: it changes no
incidence, no winding, and no normal. A scaffold that compares only topology pins
**nothing** — an implementation that correctly reverses and one that does nothing
produce topologically identical meshes. To pin reverse-colors meaningfully the
canonical form **must capture the selected colour layer's per-loop values**, via
the layer-aware snapshot (`from_*_with_layers` with a `Loop`-domain `Color` spec
for the colour layer). The harness already canonicalises per-loop CD layers in
canonical face-cycle order — reverse-colors is therefore harness-observable, *if*
the colour layer is included in the captured specs. The four-component float
colour (`CD_PROP_COLOR`) is the captured representation here; the harness reads
its four floats per corner and quantises them like positions, so a divergent
colour at otherwise-identical topology is caught.

**The fixture's colours must be asymmetric under reversal.** Exactly as for
reverse-uvs ([`REVERSE_UVS.md`](REVERSE_UVS.md) §6.1): the canonical loop-CD form
re-orders each face's per-corner values by the same rotation/reflection it
applies to that face's *vertex* sequence, so the original and reversed colour
sequences both pass through the *same* permutation. They diverge in the canonical
form **iff** the reversal genuinely re-pairs corners with values, i.e. iff the
per-corner colours are not palindromic under the reversal. A fixture whose corner
colours are all **distinct** (and not accidentally palindrome-symmetric)
guarantees the reversal is observable. A fixture with all-equal colours, or
colours that read the same forwards and backwards, would make even a correct
reverse-colors indistinguishable from a no-op — a false pass. Every scaffold
below seeds **distinct, asymmetric** per-corner colours.

> **Single-face observability.** Like reverse-uvs (and unlike reverse-faces, whose
> flip is invisible on an isolated face), reverse-colors **is** observable on a
> single isolated face: the per-corner colour values are captured directly, so
> the reversed labelling differs from the original whenever the colours are
> asymmetric. No un-reversed neighbour is needed. This is why the headline
> scaffold can be a lone decorated quad.

### 6.2 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`, decorating each with
`with_loop_color` (a `CD_PROP_COLOR` loop layer of distinct, asymmetric corner
colours, §6.1). The single-layer cases resolve at `color_index = 0` (§4); the
selection cases at the end use the two-layer `quad_two_color_layers` fixture to
pin `color_index` (§4.2):

- **Single quad, distinct corner colours (headline).** A lone `quad` with four
  distinct colours `A,B,C,D`. Reverse-colors must produce per-corner labelling
  `D,C,B,A`; the colour-capturing canonical form pins exactly that. Observable on
  one face (§6.1).

- **No-op contrast — topology unchanged.** The reversed quad's *topology*
  (compared without the colour layer) is isomorphic to the untouched input:
  reverse-colors changes no incidence. Pins that the headline signal comes from
  the colour layer, not from any structural change.

- **Multi-face manifold — every face independently reversed.** A `cube` with each
  face's four corners carrying distinct colours. Reversing all six faces reverses
  each independently (§5); the per-face per-corner capture pins all six.

- **Mixed arity — tri and quad together.** `mixed_tri_quad_set` (two triangles +
  one quad) decorated per corner. Reversing the whole set pins the odd-`n`
  centre-fixed and even-`n` no-fixed-corner behaviours together (§5.1).

- **Odd n-gon — centre corner fixed.** A `pentagon` with five distinct corner
  colours. The middle corner keeps its value while the flanking pairs exchange
  (§5.1); the colour capture pins the centre-fixed reversal. A regression that did
  a *rotate* (cycle-by-one) rather than a reverse lands a different labelling.

- **Double-reverse is identity.** Reversing a face's colours twice restores the
  original labelling (§5). A colour-capturing comparison against the untouched
  mesh confirms the self-inverse property.

- **No colour layer present — no-op (cancel).** On a fixture with **no** colour
  layer, reverse-colors cancels and the mesh is unchanged (§4.1); no colour layer
  is created. With no colour layer the canonical form has nothing to capture, so
  this is a topology-only no-op check — it documents the absent-layer **cancel**
  branch (the reverse-colors-specific delta from reverse-uvs's silent no-op).

The next two cases pin the colour-layer **selection** principle (§4.2) across
both back-ends. They share the `quad_two_color_layers` fixture: a lone quad
carrying two `CD_PROP_COLOR` loop layers, `col0` (registered first) then `col1`,
each with four pairwise-distinct corner colours that are asymmetric under a
corner reversal (§6.1), and with disjoint value ranges between the layers so a
wrong-layer regression lands an unmatchable value. Both cases capture **both**
colour layers in the canonical form, so each one simultaneously pins that the
selected layer reversed identically on both sides *and* that the non-selected
layer is untouched on both.

- **`color_index = 0` — first colour layer reversed, second is the bystander.**
  With two colour layers present, the default index selects `col0`: it reverses,
  and `col1` is left intact (§4 / §4.1 / §4.2). The first-created colour layer is
  index `0`, so this is the case a back-end modelling a single "active colour
  layer" must already get right. The oracle runs reverse-colors at
  `color_index = 0`; the candidate runs the default-index path. Discrimination
  anchors confirm `col0` genuinely moved (not a no-op) and `col1` did not.

- **`color_index = 1` — second colour layer reversed, first is the bystander.**
  The explicit index selects `col1`: it reverses, and `col0` is left intact — the
  mirror of the default-index case (§4.2). This is the case that distinguishes a
  true multi-colour-layer selection from a single-active-layer model: a back-end
  that ignored `color_index` and always reversed `col0` would diverge on both
  layers. The oracle runs reverse-colors at `color_index = 1`; the candidate runs
  the indexed path with index `1`. Anchors confirm `col1` moved and `col0` did
  not.

Together these two pins establish the **first-created-is-index-0** selection
contract (§4.2) and that exactly the selected colour layer — no more, no fewer —
is reversed.

---

## 7. Edge cases

- **Single face.** Reversed in isolation; observable directly via the colour
  capture (§6.1) — no neighbour required.
- **Triangle / odd n-gon.** The centre corner is its own mirror and keeps its
  value; the flanking corners exchange in pairs (§5.1). No arity special-casing —
  the same `i ↔ n−1−i` rule covers every length.
- **Even n-gon.** No corner is fixed; every value moves (§5.1).
- **Two-corner / degenerate faces.** A 2-gon swaps its two corner colours; a
  1-gon (degenerate) has a single corner that is its own mirror, so the reverse
  is a no-op on it. The general rule handles both.
- **No colour layer / out-of-range `color_index`.** Whole-operator no-op via
  **cancel** (§4.1): the layer does not resolve, the operator raises a cancelling
  error, and the mesh is left untouched. No colour layer is created. (This is the
  reverse-colors-specific contrast with reverse-uvs's *silent* no-op.)
- **Non-selected colour / UV layers.** Left untouched — only the
  `color_index`-selected colour layer is reversed (§4).
- **Wire edge / loose vert in input.** The input slot is a **face** buffer, so
  non-face elements cannot be named; there is nothing to reverse on an element
  with no loops. A mixed selection routed here simply ignores non-faces.
- **Empty input.** No faces named — a no-op. (Note: an empty *face* set still
  resolves the colour layer first; with a colour layer present and no faces, the
  loop does nothing. With *no* colour layer it cancels regardless, §4.1.)
- **Double application.** Reversing twice restores the original colours exactly
  (§5) — reverse-colors is its own inverse.

---

## 8. Relationship to neighbouring operators

- **reverse-uvs** ([`REVERSE_UVS.md`](REVERSE_UVS.md)) is the **exact same
  permutation on the UV layer**. Reverse-colors reuses that document's
  value-not-loop framing (§2), corner map `i ← n−1−i` (§2 / §5.1), centre-fixed
  odd-`n` rule (§5.1), and double-reverse identity (§5) verbatim. The only
  behavioural deltas are layer selection (a `color_index` parameter vs the single
  active UV layer, §4) and absent-layer handling (cancel vs silent no-op, §4.1).

- **reverse-faces** ([`REVERSE_FACES.md`](REVERSE_FACES.md)) is the structural
  twin to contrast against (§2.1): it reverses a face's *loop cycle* (topology and
  winding), carrying each loop's colour along **unchanged in value**;
  reverse-colors reverses the *colour values* while leaving the loop cycle in
  place. reverse-faces is a no-op on colour *values*; reverse-colors is a no-op on
  topology.

- **rotate-colors** is the *rotation* counterpart: instead of reversing the colour
  sequence it **cycles** it by one corner (with a `use_ccw` flag choosing the
  direction), and shares the same `color_index` selection. Rotate is a single-step
  permutation; reverse is the full reflection. It is to reverse-colors what
  [`rotate_uvs`](ROTATE_UVS.md) is to reverse-uvs.
