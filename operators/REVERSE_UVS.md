# Reverse UVs

This document describes the **reverse-uvs** operation: BMesh's "reverse the
per-corner UVs around each selected face" tool. For each input face, reverse-uvs
takes the face's active UV layer — one 2-component value per loop (per face
corner) — and **reverses the order** in which those values sit around the loop
cycle. Nothing else moves: no vertex changes position, no element is created or
killed, no edge is relinked, no winding is flipped, and no *other* customdata
layer is touched. The face's loops keep their vertices, their edges, their
`next`/`prev`, and every non-UV attribute; only the active-UV value carried by
each loop is overwritten with the value that sat at the **mirror-image** corner.

It is the smallest of the "permute a face's loop customdata" operators — the UV
sibling of [`reverse_colors`](https://github.com/kurn-app/bmesh-parity/blob/main/BMESH_PARITY.md) (same algorithm
on a colour layer) and the reflection-counterpart of `rotate_uvs` (which cycles
the values by one corner rather than reversing them). Unlike
[`reverse_faces`](REVERSE_FACES.md), which reverses a face's *loop cycle*
(topology + winding, carrying each loop's own UV along with it untouched),
reverse-uvs leaves the loop cycle **exactly where it is** and instead rewrites
the UV *values* into reversed order. The two operators are easy to confuse
because both contain the word "reverse" and both walk the loop cycle, so §2
draws the contrast explicitly.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | a face element buffer | (required) | The faces whose active-UV loop values to reverse. Any face set: a single face, a connected region, a disjoint scatter, or the whole mesh. Each face is reversed independently (§5) — there is no cross-face coordination. |

The operator emits **no output slot**: the input faces are edited in place and
there is no new geometry to report.

There is **no** `use_ccw` / direction flag and **no** layer-index parameter on
reverse-uvs (its colour-reversing sibling has none either; only the *rotate*
operators expose a direction flag, and only the colour operators expose a layer
index). Reverse-uvs always acts on the **active** UV layer (§4), and a reversal
has no "direction" to choose — reversing a sequence is its own thing, the same
result whichever way you read it.

The operator carries no normal-recompute or multires framework tag: it changes
neither geometry nor winding, so nothing derived needs refreshing.

---

## 2. What "reverse" means — values, not loops

A face stores its UVs as one value **per loop** — per face corner. Walk the loop
cycle in face order and you read the UV sequence
`uv[0], uv[1], …, uv[n-1]` for an `n`-gon (loop `i` is the `i`-th corner you
reach following `next` from the face's first loop). Reverse-uvs replaces that
sequence with its **full reversal**:

```
   loop index:    0      1      2      3
   before:       uv0    uv1    uv2    uv3
   after:        uv3    uv2    uv1    uv0
```

Equivalently: **the value at loop `i` becomes the value that was at loop
`n − 1 − i`.** This is a plain array reverse. There is no pivot held fixed — in
particular **loop 0 does *not* keep its own value** (it receives the *last*
loop's value). For a quad the four corner values are simply read back-to-front;
loop 0 ⇄ loop 3 and loop 1 ⇄ loop 2 swap.

The corner *vertices* are unchanged. Each loop still sits at the same vertex,
bounded by the same edges, in the same place in the same loop cycle. Only the
active-UV *payload* riding on each loop is overwritten. So after reverse-uvs the
face's **(corner-vertex, UV)** pairing has changed: the UV that used to label
corner 0 now labels corner `n − 1`, and so on. That re-pairing is the entire
observable effect.

### 2.1 Contrast with reverse-faces

This is the crucial distinction. Both operators "walk the loop cycle of a face",
but they move *different things*:

| | [`reverse_faces`](REVERSE_FACES.md) | reverse-uvs (this op) |
|---|---|---|
| What is reversed | the **loop cycle** (topology) | the **UV values** (one layer) |
| Loops' vertices | unchanged | unchanged |
| Loops' edges | **reassigned** (§3.1 there) | unchanged |
| `next`/`prev` | **swapped** | unchanged |
| Winding / normal | **flipped** | unchanged |
| A loop's own UV | rides along, **unchanged in value** | **overwritten** with the mirror corner's UV |
| (corner-vertex, UV) pairing | **unchanged** (each loop keeps its own UV at its own vertex) | **reversed** (the UV that labelled corner `i` now labels corner `n−1−i`) |

Put the two side by side on a quad with corner→UV pairs
`(v0→A), (v1→B), (v2→C), (v3→D)`:

[![Reverse Faces goes from v0 to v3 and keeps UV A at v0. Reverse UVs goes from v0 to v1 and puts UV D at v0.](../assets/illustrations/reverse-uvs-winding-light.webp)](../assets/illustrations/reverse-uvs-winding-light.webp)

*Both operations start from the same quad. The input walk v0 → v1 → v2 → v3 → v0
has values A, B, C, D on the active UV layer in that order. Reverse Faces follows
v0 → v3 → v2 → v1 → v0 and keeps A at v0. Reverse UVs follows
v0 → v1 → v2 → v3 → v0 and puts D at v0.*

<details markdown>
<summary>Text diagram</summary>

```
   reverse_faces:  the cycle is walked the other way, but each loop keeps its
                   own UV, so the (vertex, UV) pairs are still
                       (v0→A) (v1→B) (v2→C) (v3→D)
                   — only the *order you encounter them* reverses. UVs are a
                   no-op in value.

   reverse_uvs:    the cycle is untouched, but the UV payloads reverse, so the
                   (vertex, UV) pairs become
                       (v0→D) (v1→C) (v2→B) (v3→A)
                   — same corners, mirror-image UV labelling.
```

</details>

So reverse-uvs is the operator that **actually changes which UV a given corner
carries**; reverse-faces never does (it only changes the traversal order).
This is exactly the "per-loop UVs do not flip" subtlety
[`REVERSE_FACES.md`](REVERSE_FACES.md) §3.1 calls out — reverse-uvs is the
operator that *does* flip them.

---

## 3. Per-face surgery

For each input face, reverse-uvs performs a single in-place permutation of the
active UV layer's per-loop values. There is no topological surgery at all.

The natural implementation reads the `n` corner values into a scratch buffer in
loop order, then writes them back reversed:

```rust
fn reverse_face_uvs(mesh: &mut Mesh, face: Face, uv_layer: LoopLayer) {
    let loops: Vec<Loop> = face_loops(mesh, face).collect(); // loop-cycle order
    let n = loops.len();
    let saved: Vec<Uv> = loops.iter().map(|&l| mesh.uv(l, uv_layer)).collect();
    for (i, &l) in loops.iter().enumerate() {
        // The value at corner i becomes the value that sat at the mirror corner.
        mesh.set_uv(l, uv_layer, saved[n - 1 - i]);
    }
}
```

The scratch copy matters: writing in place without it would clobber values still
needed for later corners. A two-pointer in-place swap (`i` from the front,
`n−1−i` from the back, swapping until they meet) is the allocation-free
equivalent and is exactly as correct — for even `n` every value moves, for odd
`n` the middle corner swaps with itself and so is left untouched (§5.1).

No other layer is read or written. Vertex positions, edges, the loop cycle,
face/vertex/edge customdata, and any **non-active** UV layers are all bystanders
(§4).

---

## 4. Layer selection — active UV layer only

A mesh may carry several UV layers on the loop domain. Reverse-uvs acts on the
**active** UV layer only — the single layer the operator resolves by asking the
loop customdata for "the active 2-component-float UV layer". The other UV layers,
if any, are **not** reversed; they keep their values exactly.

This is a deliberate, observable rule, not an accident of iteration order:

- With **one** UV layer (the common case, and every A/B fixture here), that
  layer is the active one and is the one reversed.
- With **several** UV layers, only whichever is marked active is reversed; a
  second UV layer riding alongside is left intact. An implementation that
  reversed *all* UV layers, or the *wrong* one, would diverge from BMesh.

If the mesh has **no** UV layer at all, reverse-uvs is a **no-op**: there is no
active UV layer to resolve, so the operator visits its input faces and finds
nothing to permute (§7). It does not error and does not create a layer.

> **Implementation note.** "Active UV layer" here means the loop-domain UV layer
> currently flagged active in the mesh's customdata, the same one a UV-editing
> tool would target by default. Reverse-uvs never changes which layer is active;
> it only rewrites that layer's values.

### 4.1 Which layer is active among several

When a mesh carries more than one UV layer on the loop domain, reverse-uvs needs
a single, well-defined answer to "which one do I reflect". The customdata system
backing loop layers tracks, **per layer-type**, an *active index* — an offset
into the run of layers of that type that names the currently-targeted one.
Reverse-uvs resolves the active UV layer by asking the loop customdata for the
active layer of the UV (2-component-float) type and reading its byte offset;
every per-corner read and write of the reflection (§3) then uses that offset.

The rule that fixes this active index by default is the one observable fact an
implementation must match:

- **The active layer of a type defaults to the *first-created* layer of that
  type.** The active index is stored relative to the first layer of the type and
  starts at zero, so the first UV layer added to a mesh is the active one.
  Adding a *second* UV layer does **not** steal the active flag: a freshly added
  layer inherits the active index of the same-type layer that precedes it, and
  because that predecessor's active index is still zero (it points at the first
  layer), the active layer stays the **first** one created. Registering `uv0`
  then `uv1` therefore leaves `uv0` active and makes `uv1` a bystander that
  reverse-uvs never touches.

- **An explicit "make layer N active" call can override this**, moving the
  active index to any layer of the type. Reverse-uvs itself never issues such a
  call — it only *reads* the active layer — but if a mesh was built with the
  active flag deliberately moved to a later UV layer, reverse-uvs follows it and
  reflects that layer instead. The default-first rule above is simply what holds
  when nothing has reassigned the flag.

This is the same active-index rule the whole customdata family shares, so it
governs [`rotate_uvs`](ROTATE_UVS.md) (§4.1 there) and the colour-permuting
operators identically. **The loopmesh bridge:** a loop-mesh implementation that
resolves "the first registered vec2 loop layer" coincides with BMesh's
first-created / default-active UV layer on any mesh whose active flag is left at
its default — the common case, and the one the multi-UV A/B fixture exercises
(§6.2). No explicit active-layer marker is needed on either side for the two to
agree on which layer reverse-uvs reflects.

---

## 5. Algorithm, end to end

```rust
fn reverse_uvs(mesh: &mut Mesh, params: ReverseUvsParams) {
    // Resolve the active UV layer once. Absent ⇒ whole op is a no-op.
    let uv_layer = match mesh.active_uv_layer() {
        Some(layer) => layer,
        None => return,
    };

    for face in params.faces {
        reverse_face_uvs(mesh, face, uv_layer); // §3
    }
}
```

The operator introduces **no Euler operator** and performs **no topological
change**. Because each face is handled in isolation:

- **Order-independence.** Reversing the UVs of a set of faces in any order
  yields the same result. There is no cross-face state — a face's UV reversal
  reads and writes only that face's own loops.
- **Idempotence under double application.** Reversing the same face set twice
  restores the original UVs exactly: reversing a sequence twice is the identity
  (§7). So reverse-uvs is its own inverse.

### 5.1 Worked example — quad, triangle, and odd n-gon

**Quad (`n = 4`, even).** Corner→UV pairs `(v0→A) (v1→B) (v2→C) (v3→D)`. Every
corner moves; loop 0 ⇄ loop 3 and loop 1 ⇄ loop 2:

```
   before:   v0→A   v1→B   v2→C   v3→D
   after:    v0→D   v1→C   v2→B   v3→A
```

**Triangle (`n = 3`, odd).** Corner→UV pairs `(v0→A) (v1→B) (v2→C)`. The middle
corner `v1` keeps `B` (it swaps with itself); the two ends exchange:

```
   before:   v0→A   v1→B   v2→C
   after:    v0→C   v1→B   v2→A
```

**Pentagon (`n = 5`, odd).** Corner→UV pairs `(v0→A) (v1→B) (v2→C) (v3→D)
(v4→E)`. The centre corner `v2` keeps `C`; the two pairs `{v0,v4}` and `{v1,v3}`
exchange:

```
   before:   v0→A   v1→B   v2→C   v3→D   v4→E
   after:    v0→E   v1→D   v2→C   v3→B   v4→A
```

The general rule across every arity is the same single statement from §2: corner
`i` ends up with the UV that sat at corner `n − 1 − i`. For odd `n` the centre
corner (`i = (n−1)/2`) is its own mirror and so is left unchanged; for even `n`
no corner is fixed.

---

## 6. Equivalence and testing

Two reverse-uvs implementations are compatible if, for every input face set, the
post-operator meshes are **isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)
with the active UV layer captured** and matching per corner. The observable
contract:

- **Topology / counts** — *unchanged*. Same verts, edges, loops, faces; same
  winding; same normals. A topology-only canonical form sees reverse-uvs as a
  **no-op** — it pins nothing about the operator (§6.1).
- **Active UV layer** — each reversed face's per-corner UVs are the original
  values in reversed corner order (§2). This is the **only** observable change,
  and it is pinned **only if the canonical form captures per-loop UV values**
  (§6.1).
- **All other customdata** — every non-active-UV layer (other UV layers,
  colours, vertex/edge/face layers) is unchanged in value (§4).

### 6.1 Canonical-form coverage note — UV capture is mandatory

Reverse-uvs is a **no-op under a topology-only canonical form**: it changes no
incidence, no winding, and no normal. A scaffold that compares only topology
pins **nothing** — an implementation that correctly reverses and one that does
nothing produce topologically identical meshes. To pin reverse-uvs meaningfully
the canonical form **must capture the active UV layer's per-loop values**, via
the layer-aware snapshot (`from_*_with_layers` with a `Loop`-domain `Float2`
spec for the UV layer). The harness already canonicalises per-loop CD layers in
canonical face-cycle order — reverse-uvs is therefore harness-observable, *if*
the UV layer is included in the captured specs.

**The fixture's UVs must be asymmetric under reversal.** The canonical loop-CD
form re-orders each face's per-corner values by the same rotation/reflection it
applies to that face's *vertex* sequence (so two isomorphic meshes line up
corner-for-corner). For a fixed face topology this `(start, reversed)` choice is
**fixed** — it depends on the vertices, not the UVs — so the original and
reversed UV sequences both pass through the *same* permutation. They diverge in
the canonical form **iff** the reversal genuinely re-pairs corners with values,
i.e. iff the per-corner UVs are not palindromic under the reversal. A fixture
whose corner UVs are all **distinct** (and not accidentally palindrome-symmetric)
guarantees the reversal is observable. A fixture with all-equal UVs, or UVs that
happen to read the same forwards and backwards, would make even a correct
reverse-uvs indistinguishable from a no-op — a false pass. Every scaffold below
seeds **distinct, asymmetric** per-corner UVs.

> **Single-face observability — a contrast with reverse-faces.** Unlike
> reverse-faces, whose flip is *invisible* on an isolated face (the up-to-sign
> normal reduction can't see it, [`REVERSE_FACES.md`](REVERSE_FACES.md) §6.1),
> reverse-uvs **is** observable on a single isolated face: the per-corner UV
> values are captured directly (not up to sign), so the reversed labelling
> differs from the original whenever the UVs are asymmetric. No un-reversed
> neighbour is needed to make the change visible. This is why the headline
> scaffold can be a lone decorated quad.

### 6.2 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`, decorating each with
`with_loop_uv` (distinct asymmetric corner UVs, §6.1):

- **Single quad, distinct corner UVs (headline).** A lone `quad` with four
  distinct UVs `A,B,C,D`. Reverse-uvs must produce per-corner labelling
  `D,C,B,A`; the layer-aware canonical form pins exactly that. The headline
  scaffold — observable on one face (§6.1), unlike reverse-faces.

- **No-op contrast — topology unchanged.** The same reversed quad's *topology*
  (compared without the UV layer) is isomorphic to the untouched input:
  reverse-uvs changes no incidence. Pins that the headline signal comes from the
  UV layer, not from any structural change.

- **Multi-face manifold — every face independently reversed.** A `cube` with
  each face's four corners carrying distinct UVs. Reversing all six faces
  reverses each face's UVs independently (§5); the per-face per-corner capture
  pins all six. Exercises the element-buffer routing visiting every named face.

- **Mixed arity — tri and quad together.** `mixed_tri_quad_set` (two triangles
  + one quad) decorated per corner. Reversing the whole set reverses the 3-corner
  faces and the 4-corner face by the same rule (§5.1), pinning that the odd-`n`
  centre-fixed and even-`n` no-fixed-corner behaviours both match.

- **Odd n-gon — centre corner fixed.** A `pentagon` with five distinct corner
  UVs. The middle corner keeps its value while the two flanking pairs exchange
  (§5.1); the UV capture pins the centre-fixed reversal. A regression that did a
  *rotate* (cycle-by-one) rather than a reverse lands a different labelling here.

- **Double-reverse is identity (documented + scaffoldable).** Reversing a face's
  UVs twice restores the original labelling (§5). A UV-capturing comparison
  against the untouched mesh confirms it; pins the self-inverse property.

- **No UV layer present — no-op (documented).** On a fixture with **no** UV
  layer, reverse-uvs is a no-op (§4): there is no active layer to reverse, so the
  result is byte-for-byte the input. With no UV layer the canonical form has
  nothing to capture, so this is a topology-only no-op check — it documents the
  absent-layer branch rather than pinning a value permutation.

- **Non-active UV layer untouched (real A/B pin).** With **two** UV layers,
  only the active one reverses (§4 / §4.1); a second UV layer riding alongside is
  left intact. Pinned via the shared `quad_two_uv_layers` fixture, which
  registers two distinct `Float2` loop layers `uv0` then `uv1`. No active-layer
  marker is needed: both back-ends default the active UV layer to the
  **first-created** one (§4.1), and BMesh's first-created layer (`uv0`) coincides
  with loopmesh's first-registered vec2 loop layer (`uv0`), so the two sides
  agree that `uv0` is active and `uv1` is the bystander without any explicit
  selection step. The
  layer-aware canonical compare captures **both** loop layers, so the
  cross-backend equality simultaneously pins that (a) `uv0` reversed identically
  on both sides and (b) `uv1` is unchanged on both sides — a regression that
  reversed the wrong layer, or both, diverges the captured values.

---

## 7. Edge cases

- **Single face.** Reversed in isolation; observable directly via the UV capture
  (§6.1) — no neighbour required.
- **Triangle / odd n-gon.** The centre corner is its own mirror and keeps its
  value; the flanking corners exchange in pairs (§5.1). No arity special-casing
  in the algorithm — the same `i ↔ n−1−i` rule covers every length.
- **Even n-gon.** No corner is fixed; every value moves (§5.1).
- **Two-corner / degenerate faces.** A 2-gon (if present) swaps its two corner
  UVs; a 1-gon (degenerate) has a single corner that is its own mirror, so the
  reverse is a no-op on it. The general rule handles both without a special case.
- **No UV layer.** Whole-operator no-op: no active UV layer resolves, so nothing
  is permuted (§4). Not an error, and no layer is created.
- **Non-active UV layers.** Left untouched — only the active layer is reversed
  (§4).
- **Wire edge / loose vert in input.** The input slot is a **face** buffer, so
  non-face elements cannot be named; there is nothing to reverse on an element
  with no loops. A mixed selection routed here simply ignores non-faces.
- **Empty input.** No faces named — a no-op.
- **Double application.** Reversing twice restores the original UVs exactly
  (§5) — reverse-uvs is its own inverse.

---

## 8. Relationship to neighbouring operators

- **reverse-faces** ([`REVERSE_FACES.md`](REVERSE_FACES.md)) is the structural
  twin to contrast against (§2.1): it reverses a face's *loop cycle* (topology
  and winding), carrying each loop's UV along **unchanged in value**;
  reverse-uvs reverses the *UV values* while leaving the loop cycle in place.
  reverse-faces is a no-op on UV *values*; reverse-uvs is a no-op on topology.
  Together they cover the two senses of "reversing a face".

- **reverse-colors** is the exact same algorithm on a loop **colour** layer
  rather than the UV layer (and, in BMesh, with a layer-index parameter selecting
  *which* colour layer, since colour layers are commonly multiple). Once the
  colour-layer fixture/capture infrastructure exists, reverse-colors reuses this
  document's permutation rule verbatim on the colour domain.

- **rotate-uvs** ([`ROTATE_UVS.md`](ROTATE_UVS.md)) is the *rotation* counterpart:
  instead of reversing the UV sequence it **cycles** it by one corner (forward,
  loop `i` takes loop `i−1`'s UV), with a `use_ccw` flag choosing the cycle
  direction. Rotate is a single-step
  permutation; reverse is the full reflection. The two share the "permute the
  active UV layer's per-loop values, per face, in isolation" frame but differ in
  the permutation applied — and rotate, unlike reverse, has a direction to
  choose (§1).
