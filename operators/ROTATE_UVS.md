# Rotate UVs

This document describes the **rotate-uvs** operation: BMesh's "rotate the
per-corner UVs around each selected face" tool. For each input face, rotate-uvs
takes the face's active UV layer — one 2-component value per loop (per face
corner) — and **cycles** those values around the loop cycle by **one corner**.
Nothing else moves: no vertex changes position, no element is created or killed,
no edge is relinked, no winding is flipped, and no *other* customdata layer is
touched. The face's loops keep their vertices, their edges, their `next`/`prev`,
and every non-UV attribute; only the active-UV value carried by each loop is
overwritten with the value that sat at the **neighbouring** corner.

It is a "permute a face's loop customdata" operator — the cyclic-shift sibling of
[`reverse_uvs`](REVERSE_UVS.md) (which *reflects* the same per-loop UV sequence
rather than rotating it) and the UV counterpart of `rotate_colors` (same
algorithm on a colour layer). Unlike [`reverse_faces`](REVERSE_FACES.md), which
rotates/reverses a face's *loop cycle* (topology + winding, carrying each loop's
UV along untouched), rotate-uvs leaves the loop cycle **exactly where it is** and
instead rewrites the UV *values* by one cyclic step. The two are easy to confuse
because both walk the loop cycle, so §2 draws the contrast explicitly.

The single distinguishing feature versus reverse-uvs is the **direction flag**
(`use_ccw`): a rotation has two senses (shift forward or shift backward), and the
flag picks which. §2 and §5.1 state the exact corner-to-corner mapping for each
direction with a worked quad example — this is the operator's one true risk spot.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | a face element buffer | (required) | The faces whose active-UV loop values to rotate. Any face set: a single face, a connected region, a disjoint scatter, or the whole mesh. Each face is rotated independently (§5) — there is no cross-face coordination. |
| `use_ccw` | bool | `false` | Direction of the one-corner cyclic shift. `false` shifts each value **forward** along the loop cycle (a value moves from corner `i` to corner `i+1`); `true` shifts each value **backward** (from corner `i` to corner `i−1`). The two settings are exact inverses of each other (§5.2). |

The operator emits **no output slot**: the input faces are edited in place and
there is no new geometry to report.

There is **no** layer-index parameter on rotate-uvs (its colour-rotating sibling
exposes one, since colour layers are commonly multiple). Rotate-uvs always acts
on the **active** UV layer (§4).

The operator carries no normal-recompute or multires framework tag: it changes
neither geometry nor winding, so nothing derived needs refreshing.

---

## 2. What "rotate" means — values, not loops

A face stores its UVs as one value **per loop** — per face corner. Walk the loop
cycle in face order and you read the UV sequence `uv[0], uv[1], …, uv[n−1]` for
an `n`-gon (loop `i` is the `i`-th corner you reach following `next` from the
face's first loop). Rotate-uvs replaces that sequence with a **one-step cyclic
permutation** of itself. Which way depends on `use_ccw`.

### 2.1 Forward shift (`use_ccw = false`)

Each corner receives the value that sat at its **predecessor** corner, with the
first corner wrapping to take the last corner's value:

```
   loop index:    0      1      2      3
   before:       uv0    uv1    uv2    uv3
   after:        uv3    uv0    uv1    uv2
```

Stated precisely: **the value at corner `i` becomes the value that was at corner
`i − 1` (mod `n`).** Equivalently, reading it the other way: the old value at
corner `i` moves *forward* to corner `i + 1` (mod `n`). The whole UV sequence
slides one corner along the loop direction, with the tail wrapping to the head.

### 2.2 Backward shift (`use_ccw = true`)

Each corner receives the value that sat at its **successor** corner, with the
last corner wrapping to take the first corner's value:

```
   loop index:    0      1      2      3
   before:       uv0    uv1    uv2    uv3
   after:        uv1    uv2    uv3    uv0
```

Stated precisely: **the value at corner `i` becomes the value that was at corner
`i + 1` (mod `n`).** Equivalently: the old value at corner `i` moves *backward*
to corner `i − 1` (mod `n`). The whole sequence slides one corner against the
loop direction, with the head wrapping to the tail.

### 2.3 The corner vertices are unchanged

In both directions the corner *vertices* are untouched. Each loop still sits at
the same vertex, bounded by the same edges, in the same place in the same loop
cycle. Only the active-UV *payload* riding on each loop is overwritten. So after
rotate-uvs the face's **(corner-vertex, UV)** pairing has changed by one step:
the UV that used to label corner `i` now labels corner `i ± 1`. That re-pairing
is the entire observable effect.

### 2.4 Contrast with reverse-uvs and reverse-faces

| | rotate-uvs (this op) | [`reverse_uvs`](REVERSE_UVS.md) | [`reverse_faces`](REVERSE_FACES.md) |
|---|---|---|---|
| What is permuted | the **UV values** (one layer) | the **UV values** (one layer) | the **loop cycle** (topology) |
| Permutation | one-corner **cyclic shift** | full **reflection** | reverse traversal + relink |
| Has a direction flag | **yes** (`use_ccw`) | no (a reflection has no direction) | no |
| Loops' vertices / edges / `next`-`prev` | unchanged | unchanged | reassigned / swapped |
| Winding / normal | unchanged | unchanged | **flipped** |
| (corner-vertex, UV) pairing | shifted by one corner | mirror-image | unchanged |

Rotate and reverse share the "permute the active UV layer's per-loop values, per
face, in isolation" frame and differ only in *which* permutation. Both are no-ops
on topology; reverse-faces is the structural operator that changes the loop cycle
itself (and is a no-op on UV *values*). See [`REVERSE_UVS.md`](REVERSE_UVS.md)
§2.1 for the rotate-vs-reflect distinction stated from the reverse side.

---

## 3. Per-face surgery

For each input face, rotate-uvs performs a single in-place one-step cyclic
permutation of the active UV layer's per-loop values. There is no topological
surgery at all.

The natural implementation reads the `n` corner values into a scratch buffer in
loop order, then writes each back shifted by one corner in the chosen direction:

```rust
fn rotate_face_uvs(mesh: &mut Mesh, face: Face, uv_layer: LoopLayer, use_ccw: bool) {
    let loops: Vec<Loop> = face_loops(mesh, face).collect(); // loop-cycle order
    let n = loops.len();
    let saved: Vec<Uv> = loops.iter().map(|&l| mesh.uv(l, uv_layer)).collect();
    for (i, &l) in loops.iter().enumerate() {
        let source = if use_ccw {
            (i + 1) % n          // corner i takes its successor's UV  (§2.2)
        } else {
            (i + n - 1) % n      // corner i takes its predecessor's UV (§2.1)
        };
        mesh.set_uv(l, uv_layer, saved[source]);
    }
}
```

The scratch copy matters: a one-corner shift overwrites a value that an adjacent
corner still needs, so writing in place without saving the originals would
clobber. An allocation-free equivalent walks the loop cycle once carrying a
single held-over value (the "previous" UV for a forward shift, the "next" UV for
a backward shift) and finally wraps that carried value into the first/last
corner; it is exactly as correct. Either way the result is the single
cyclic-shift mapping of §2.

No other layer is read or written. Vertex positions, edges, the loop cycle,
face/vertex/edge customdata, and any **non-active** UV layers are all bystanders
(§4).

---

## 4. Layer selection — active UV layer only

A mesh may carry several UV layers on the loop domain. Rotate-uvs acts on the
**active** UV layer only — the single layer the operator resolves by asking the
loop customdata for "the active 2-component-float UV layer". The other UV layers,
if any, are **not** rotated; they keep their values exactly.

This is the same deliberate, observable rule as [`reverse_uvs`](REVERSE_UVS.md)
§4:

- With **one** UV layer (the common case, and every A/B fixture here), that
  layer is the active one and is the one rotated.
- With **several** UV layers, only whichever is marked active is rotated; a
  second UV layer riding alongside is left intact. An implementation that
  rotated *all* UV layers, or the *wrong* one, would diverge from BMesh.

If the mesh has **no** UV layer at all, rotate-uvs is a **no-op**: there is no
active UV layer to resolve, so the operator visits its input faces and finds
nothing to permute (§7). It does not error and does not create a layer.

> **Implementation note.** "Active UV layer" here means the loop-domain UV layer
> currently flagged active in the mesh's customdata, the same one a UV-editing
> tool would target by default. Rotate-uvs never changes which layer is active;
> it only rewrites that layer's values.

### 4.1 Which layer is active among several

When a mesh carries more than one UV layer on the loop domain, rotate-uvs needs
a single, well-defined answer to "which one is active". The customdata system
that backs loop layers tracks, **per layer-type**, an *active index* — an offset
into the run of layers of that type that names the currently-targeted one. The
operator resolves the active UV layer by asking the loop customdata for the
active layer of the UV (2-component-float) type and reading its byte offset;
every per-corner read and write then uses that offset.

The rule that decides this active index by default is the one observable fact an
implementation must match:

- **The active layer of a type defaults to the *first-created* layer of that
  type.** The active index is stored relative to the first layer of the type and
  starts at zero, so the first UV layer added to a mesh is active. Adding a
  *second* UV layer does **not** steal the active flag: a freshly added layer
  inherits the active index of the layer of the same type that precedes it, and
  since that predecessor's active index is still zero (pointing at the first
  layer), the active layer stays the **first** one created. So registering
  `uv0` then `uv1` leaves `uv0` active; `uv1` is a bystander.

- **An explicit "make layer N active" call can override this**, moving the
  active index to any layer of the type. Rotate-uvs itself never issues such a
  call — it only *reads* the active layer — but if a mesh was built with the
  active flag deliberately moved to a later UV layer, rotate-uvs follows it and
  rotates that layer instead. The default-first rule above is simply what holds
  when nothing has reassigned the flag.

This is the same active-index rule the whole customdata family shares, so it
governs [`reverse_uvs`](REVERSE_UVS.md) and the colour-permuting operators
identically (the colour operators additionally expose an explicit layer-index
*parameter* that selects among colour layers without consulting the active flag
— see [`ROTATE_COLORS.md`](ROTATE_COLORS.md), or §8). A loop-mesh
implementation that resolves "the first registered UV layer" therefore agrees
with this rule on any mesh whose active flag is left at its default, which is the
common case and the one the A/B fixtures exercise (§6.2).

---

## 5. Algorithm, end to end

```rust
fn rotate_uvs(mesh: &mut Mesh, params: RotateUvsParams) {
    // Resolve the active UV layer once. Absent ⇒ whole op is a no-op.
    let uv_layer = match mesh.active_uv_layer() {
        Some(layer) => layer,
        None => return,
    };

    for face in params.faces {
        rotate_face_uvs(mesh, face, uv_layer, params.use_ccw); // §3
    }
}
```

The operator introduces **no Euler operator** and performs **no topological
change**. Because each face is handled in isolation:

- **Order-independence.** Rotating the UVs of a set of faces in any order yields
  the same result. There is no cross-face state — a face's UV rotation reads and
  writes only that face's own loops.
- **Per-face periodicity.** Applying the same-direction rotation `n` times to an
  `n`-gon restores its original UVs (a one-step cyclic shift has order `n`). In
  particular, on a triangle three identical rotations are the identity; on a quad
  four are.

### 5.1 Worked example — quad, both directions

Take a quad with corner→UV pairs `(v0→A) (v1→B) (v2→C) (v3→D)`.

**Forward (`use_ccw = false`).** Corner `i` takes corner `i−1`'s UV; the last
value `D` wraps to the first corner:

```
   before:   v0→A   v1→B   v2→C   v3→D
   after:    v0→D   v1→A   v2→B   v3→C
```

So `A` slid from corner 0 to corner 1, `B` from 1 to 2, `C` from 2 to 3, and `D`
wrapped from corner 3 to corner 0.

**Backward (`use_ccw = true`).** Corner `i` takes corner `i+1`'s UV; the first
value `A` wraps to the last corner:

```
   before:   v0→A   v1→B   v2→C   v3→D
   after:    v0→B   v1→C   v2→D   v3→A
```

So `B` slid from corner 1 to corner 0, `C` from 2 to 1, `D` from 3 to 2, and `A`
wrapped from corner 0 to corner 3.

**Triangle (`n = 3`).** Corner→UV pairs `(v0→A) (v1→B) (v2→C)`. Forward gives
`v0→C, v1→A, v2→B`; backward gives `v0→B, v1→C, v2→A`. Unlike reverse-uvs (which
holds the centre corner fixed on odd `n`, [`REVERSE_UVS.md`](REVERSE_UVS.md)
§5.1), **rotate-uvs holds no corner fixed for any `n > 1`** — every corner's
value moves. This is the clearest single observation that distinguishes a rotate
from a reverse: on a triangle, reverse leaves the middle corner alone while
rotate moves all three.

### 5.2 The two directions are exact inverses

Forward and backward are mutual inverses: rotating a face forward and then
backward (or backward then forward) restores the original UVs exactly. Forward
shifts each value to corner `i+1`; backward shifts each value to corner `i−1`;
composed, every value returns to where it started. So `rotate(ccw=false)` followed
by `rotate(ccw=true)` is the identity, and vice versa. (This is the rotate
counterpart of reverse-uvs being its own inverse, [`REVERSE_UVS.md`](REVERSE_UVS.md)
§5 — but here the inverse is the *opposite-direction* rotation, not a repeat of
the same call.)

---

## 6. Equivalence and testing

Two rotate-uvs implementations are compatible if, for every input face set and
each `use_ccw` value, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) with the active UV layer captured**
and matching per corner. The observable contract:

- **Topology / counts** — *unchanged*. Same verts, edges, loops, faces; same
  winding; same normals. A topology-only canonical form sees rotate-uvs as a
  **no-op** — it pins nothing about the operator (§6.1).
- **Active UV layer** — each rotated face's per-corner UVs are the original
  values shifted one corner in the chosen direction (§2). This is the **only**
  observable change, and it is pinned **only if the canonical form captures
  per-loop UV values** (§6.1).
- **All other customdata** — every non-active-UV layer (other UV layers, colours,
  vertex/edge/face layers) is unchanged in value (§4).

### 6.1 Canonical-form coverage note — UV capture is mandatory

Rotate-uvs is a **no-op under a topology-only canonical form**: it changes no
incidence, no winding, and no normal. A scaffold that compares only topology pins
**nothing** — an implementation that correctly rotates and one that does nothing
produce topologically identical meshes. To pin rotate-uvs meaningfully the
canonical form **must capture the active UV layer's per-loop values**, via the
layer-aware snapshot (`from_*_with_layers` with a `Loop`-domain `Float2` spec for
the UV layer). The harness already canonicalises per-loop CD layers in canonical
face-cycle order — rotate-uvs is therefore harness-observable, *if* the UV layer
is included in the captured specs.

**The fixture's UVs must be asymmetric under rotation.** The canonical loop-CD
form re-orders each face's per-corner values by the same rotation/reflection it
applies to that face's *vertex* sequence (so two isomorphic meshes line up
corner-for-corner). For a fixed face topology this `(start, reversed)` choice is
**fixed** — it depends on the vertices, not the UVs — so the original and rotated
UV sequences both pass through the *same* permutation. They diverge in the
canonical form **iff** the rotation genuinely re-pairs corners with values, i.e.
iff the per-corner UVs are not invariant under a one-corner cyclic shift. A
fixture whose corner UVs are all **distinct** guarantees the rotation is
observable, and — crucially — guarantees the **forward** and **backward**
rotations land *different* UV sets, so the `use_ccw` flag is itself pinned. A
fixture with all-equal corner UVs (a "rotationally symmetric" labelling) would
make even a correct rotate indistinguishable from a no-op, and would make both
directions look identical — a false pass. Every scaffold below seeds **distinct**
per-corner UVs.

> **Distinguishing rotate from reverse, and forward from backward.** With
> distinct corner UVs, a *reverse*-uvs regression lands a reflected sequence,
> which differs from either rotation; and a *wrong-direction* regression lands the
> opposite shift. So a distinct-UV fixture compared with the UV-capturing
> canonical form simultaneously pins (a) rotate ≠ no-op, (b) rotate ≠ reverse, and
> (c) forward ≠ backward. The direction-contrast scaffold (§6.2) makes (c)
> explicit by asserting the two directions produce *different* canonical forms on
> the same input.

### 6.2 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`, decorating each with
`with_loop_uv` (distinct corner UVs, §6.1):

- **Single quad, forward shift (headline).** A lone `quad` with four distinct UVs
  `A,B,C,D`. Rotate-uvs with `use_ccw = false` must produce per-corner labelling
  `D,A,B,C` (§5.1); the layer-aware canonical form pins exactly that. Observable
  on one face.

- **Single quad, backward shift (direction sibling).** The same lone `quad`,
  `use_ccw = true`, must produce `B,C,D,A` (§5.1). Pins the backward mapping and
  the `use_ccw = true` branch.

- **Direction contrast — forward ≠ backward.** On the same decorated quad, the
  forward and backward results have *different* UV-capturing canonical forms. This
  is the contrast pin: without it, a regression that ignores `use_ccw` (always
  shifting one way) still passes both single-direction pins on a quad only if it
  happened to pick that way — the explicit "they differ" assertion forecloses a
  flag-ignoring implementation. (The forward and backward canonical forms on a
  quad genuinely differ because `D,A,B,C ≠ B,C,D,A` for distinct values.)

- **Multi-face manifold — every face independently rotated.** A `cube` with each
  face's four corners carrying distinct UVs. Rotating all six faces (one
  direction) rotates each face's UVs independently (§5); the per-face per-corner
  capture pins all six. Exercises the element-buffer routing visiting every named
  face.

- **Mixed arity — tri and quad together.** `mixed_tri_quad_set` (two triangles +
  one quad) decorated per corner. Rotating the whole set rotates the 3-corner
  faces and the 4-corner face by the same one-step rule (§5.1), pinning that
  per-face routing handles differing arities and that **no corner is held fixed**
  on the odd-`n` faces (the rotate-vs-reverse tell, §5.1).

- **Inverse pair is identity (forward then backward).** Rotating a face forward
  then backward restores the original labelling (§5.2). A UV-capturing comparison
  against the untouched mesh confirms it; pins that the two directions are exact
  inverses.

- **No UV layer present — no-op.** On a fixture with **no** UV layer, rotate-uvs
  is a no-op (§4): there is no active layer to rotate, so the result is the input.
  With no UV layer the canonical form has nothing to capture, so this is a
  topology-only no-op check — it documents the absent-layer branch and asserts no
  layer is spuriously created.

- **Non-active UV layer untouched (multi-UV).** With **two** UV layers, only the
  active one rotates and the other is left intact (§4 / §4.1). The
  `quad_two_uv_layers` fixture registers `uv0` then `uv1`; both back-ends resolve
  the **first-created** layer (`uv0`) as active by default (§4.1), so no explicit
  active-layer marker is needed — `uv0` rotates and `uv1` is the bystander on
  both sides. The layer-aware canonical compare captures **both** loop layers
  (one `LayerSpec` per declared layer), so the cross-backend equality pins both
  halves at once: `uv0` rotated identically *and* `uv1` unchanged. A regression
  that rotated the wrong layer, or both layers, diverges a captured per-corner
  value. This is the shared "active-layer selection" axis of the whole customdata
  family; the [`REVERSE_UVS.md`](REVERSE_UVS.md) §6.2 and colour-sibling rows
  reuse the same fixture.

---

## 7. Edge cases

- **Single face.** Rotated in isolation; observable directly via the UV capture
  (§6.1) — no neighbour required.
- **Triangle / odd n-gon.** Every corner moves (no fixed corner for `n > 1`),
  unlike reverse-uvs (§5.1). The same one-step rule covers every length.
- **Even n-gon.** Same one-step rule; every value moves.
- **Two-corner / degenerate faces.** A 2-gon (if present) swaps its two corner
  UVs in either direction (a one-step shift on length 2 is a swap, and forward =
  backward there). A 1-gon (degenerate) has a single corner whose only neighbour
  is itself, so the rotate is a no-op on it. The general rule handles both without
  a special case.
- **No UV layer.** Whole-operator no-op: no active UV layer resolves, so nothing
  is permuted (§4). Not an error, and no layer is created.
- **Non-active UV layers.** Left untouched — only the active layer is rotated
  (§4).
- **Wire edge / loose vert in input.** The input slot is a **face** buffer, so
  non-face elements cannot be named; there is nothing to rotate on an element with
  no loops. A mixed selection routed here simply ignores non-faces.
- **Empty input.** No faces named — a no-op.
- **Direction round-trip.** Forward then backward (or vice versa) restores the
  original UVs exactly (§5.2); the same-direction rotation has order `n` on an
  `n`-gon (§5).

---

## 8. Relationship to neighbouring operators

- **reverse-uvs** ([`REVERSE_UVS.md`](REVERSE_UVS.md)) is the *reflection*
  counterpart on the same active UV layer: instead of cycling the sequence by one
  corner it reverses it end-to-end. Reverse has no direction flag (a reflection
  reads the same both ways) and holds the centre corner fixed on odd `n`; rotate
  has the `use_ccw` flag and holds no corner fixed. Both are no-ops on topology and
  share the per-face in-isolation frame (§2.4).

- **reverse-faces** ([`REVERSE_FACES.md`](REVERSE_FACES.md)) is the structural
  operator to contrast against (§2.4): it reverses a face's *loop cycle* (topology
  and winding), carrying each loop's UV along **unchanged in value**; rotate-uvs
  rewrites the UV *values* while leaving the loop cycle in place.

- **rotate-colors** is the exact same algorithm on a loop **colour** layer rather
  than the UV layer (and, in BMesh, with a layer-index parameter selecting *which*
  colour layer, since colour layers are commonly multiple). Once the colour-layer
  fixture/capture infrastructure exists, rotate-colors reuses this document's
  one-step cyclic-shift rule verbatim on the colour domain.
