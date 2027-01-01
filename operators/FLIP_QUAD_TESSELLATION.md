# Flip Quad Tessellation

This document describes the **flip-quad-tessellation** operation: BMesh's tool
for flipping the diagonal a quad uses when it is split into two triangles for
rendering (or by a fan-style triangulator). For each input face the operator does
exactly one thing — **advance the face's "first loop" by one corner around the
loop cycle** — and nothing else. No vertex moves, no element is created or
killed, no edge is relinked, no loop changes its vertex / edge / `next` / `prev`
or any customdata it carries. The loop cycle is left structurally identical; only
*which loop the face calls its starting loop* changes.

That one change is invisible to most of the mesh, because almost everything about
a face is independent of where its loop cycle "starts". The single thing the
start *does* govern is the **implied triangulation diagonal**: a quad fanned from
its first corner draws its diagonal between corners 0 and 2 of the current start,
and advancing the start by one corner moves that diagonal to the other pair of
corners. That diagonal is what a renderer or a fan-style triangulator
([`BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md), the
`FIXED` quad method) will use, so the
operator is the editor's "flip the triangle split of this quad" action expressed
purely as a loop-start rotation.

The operator is a no-op on any face that is not a quad (§4), and it carries a
normals-recalc framework tag but recomputes nothing observable, because rotating
the start changes neither geometry nor winding (§5.2).

> **Read the observability section before scaffolding an A/B test (§6).** This
> operator is **gate-blind under the project's current canonical mesh form**:
> rotating a face's start loop is *exactly* the degree of freedom the canonical
> form normalises away. A plain isomorphism comparison — even one that captures
> per-loop UVs — sees flip-quad-tessellation as a complete no-op. Pinning it
> requires a tessellation-aware observation keyed by **absolute vertex identity**,
> not loop-position-relative-to-start. This is the operator's one true subtlety
> and §6 treats it at length.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | a face element buffer | (required) | The faces whose start loop to advance. Any face set: a single face, a connected region, a disjoint scatter, or the whole mesh. Each face is handled independently (§5) — there is no cross-face coordination. Non-quad faces in the set are visited and skipped (§4). |

The operator emits **no output slot**: the input faces are edited in place (their
start-loop pointer) and there is no new geometry to report.

There is **no** direction flag: the advance is always by **one corner forward**
along the loop cycle. (On a quad, a single forward step is enough to reach the
*other* diagonal, and a second step returns to the original — §5.1 — so a
"backward" option would be redundant for the quad case the operator targets.)

The operator carries a normals-recalc framework tag, but produces **no normal
change**: a start-loop rotation leaves every face's geometry and winding intact
(§5.2), so any recomputed normal is identical to the one before.

---

## 2. The face's start loop, and why it is the only thing that moves

A face owns a **loop cycle** — a small ring of loops, one per corner, threaded by
`next`/`prev` (see [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§4). The face holds a reference to **one** of those loops and treats it as the
*start* of the cycle: every "walk this face's corners" traversal begins there and
follows `next` until it returns. Two facts about the start matter here:

- **The ring is a cycle, so the start is an arbitrary choice.** Any of the `n`
  loops could be the start and the face would describe the same polygon — the
  same corners at the same vertices bounded by the same edges in the same cyclic
  order. The start only fixes *where the enumeration begins*, i.e. a rotation of
  the index you assign to each corner.

- **Most operators and queries are invariant to that choice.** Incidence,
  winding, area, normal, and the per-corner pairing of (vertex, edge, customdata)
  are all properties of the cycle as a whole, independent of which loop is first.

Flip-quad-tessellation advances the start by **one corner**: the loop that was
the first becomes the second, its `next` becomes the new first, and so on around.
Concretely, on a quad with corners `c0 c1 c2 c3` (start `c0`):

```
   before (start = c0):   c0 → c1 → c2 → c3 ┐
                          ↑________________│   start at c0

   after  (start = c1):   c1 → c2 → c3 → c0 ┐
                          ↑________________│   start at c1
```

The arrows — the `next`/`prev` links — are *identical* in both pictures. The only
difference is the label "start", which moved from `c0` to `c1`. No loop's vertex,
edge, `next`, `prev`, or customdata changed; the four corners still sit at `v0,
v1, v2, v3` carrying whatever they carried before.

### 2.1 The loop index table goes dirty

Where a mesh keeps a flat **loop index table** (a cached `loop → integer`
assignment used for O(1) lookup, in the spirit of the index/table model in
[`../BMESH.md`](../BMESH.md)), advancing a face's start invalidates the part of
that table tied to enumeration order: the integer the table would assign while
walking from the start now lands on different loops. The operator therefore marks
the loop index table **dirty**, so the next consumer that needs indices rebuilds
them. This is bookkeeping, not an observable mesh change — it does not alter any
loop's data, only signals that a cached derived array is stale.

---

## 3. Why the start governs the tessellation diagonal

A quad is rendered (and fan-triangulated) by splitting it into two triangles. The
simplest rule **fans the quad from its first corner**. The `FIXED` quad method of
[`BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §6.1 always
uses it, and the default form of render-time tessellation (§1.1 there) uses it for a
convex quad. With corners `c0 c1 c2 c3` in start order, emit
triangles `(c0, c1, c2)` and `(c0, c2, c3)`. Both triangles share the edge
`c0–c2`, so:

```
        v3 ____________ v2          The fan-from-c0 split draws the
          |          ⟋ |           diagonal c0–c2  (vertices v0–v2).
          |       ⟋    |
          |    ⟋       |           Triangles: (c0,c1,c2) and (c0,c2,c3).
          | ⟋          |
        v0 ‾‾‾‾‾‾‾‾‾‾‾‾ v1
```

The diagonal is **`first-corner → opposite-corner`** — corner 0 to corner 2 of
the *current* start. Now advance the start by one (§2) so the corners enumerate
`c1 c2 c3 c0`. The same fan-from-first rule emits `(c1, c2, c3)` and
`(c1, c3, c0)`, whose shared edge is `c1–c3`:

```
        v3 ____________ v2          After one advance, the diagonal is
          | ⟍          |           c1–c3  (vertices v1–v3) — the *other*
          |    ⟍       |           pair of opposite corners.
          |       ⟍    |
          |          ⟍ |           Triangles: (c1,c2,c3) and (c1,c3,c0).
        v0 ‾‾‾‾‾‾‾‾‾‾‾‾ v1
```

So a one-corner advance of the start **flips the diagonal** from `v0–v2` to
`v1–v3`. A quad has exactly two diagonals; one forward step swaps between them.
That is the operator's entire purpose: it is "flip which way this quad splits",
encoded as the smallest possible change to the loop cycle (a start rotation)
rather than as any actual re-triangulation.

The operator itself **does not triangulate** — it produces no triangles and no
diagonal edge. It only repositions the start so that *whoever triangulates later*
picks the flipped diagonal. The split is implied, not materialised.

---

## 4. Non-quad faces are skipped

The diagonal-flip story is meaningful only for a 4-corner face: a triangle has no
diagonal to flip, and an `n`-gon with `n > 4` has many possible fan diagonals
whose choice a single start-advance does not cleanly "flip". The operator
therefore acts **only on faces with exactly four corners**. A face of any other
arity in the input set is visited and **left untouched** — its start loop is not
advanced.

This is a per-face guard, not an error: a mixed-arity input set is legal, and the
operator simply advances the start of each quad in it while skipping the rest. An
input set with no quads at all is a whole-operator no-op.

---

## 5. Algorithm, end to end

```rust
fn flip_quad_tessellation(mesh: &mut Mesh, params: FlipQuadTessParams) {
    for face in params.faces {
        if mesh.corner_count(face) != 4 {
            continue; // §4: only quads have a diagonal to flip
        }
        // Advance the start by one corner: the new start is the loop
        // that currently follows the old start in the loop cycle.
        let old_start = mesh.face_first_loop(face);
        let new_start = mesh.loop_next(old_start);
        mesh.set_face_first_loop(face, new_start);
    }
    mesh.mark_loop_index_table_dirty(); // §2.1
}
```

The operator introduces **no Euler operator** and performs **no topological
change**. Each face is handled in isolation, so:

- **Order-independence.** Advancing the starts of a set of faces in any order
  yields the same result — a face's start advance reads and writes only that
  face's own start pointer.

### 5.1 Period of the start vs period of the diagonal

Advancing the start of a quad has **period 4**: four advances walk the start all
the way around the loop cycle and back to the original loop, restoring the
original start exactly. But the *diagonal* the start implies (§3) has **period
2**: one advance flips `v0–v2 → v1–v3`, a second advance flips it back
(`v2–v0 = v0–v2`). So:

| Applications | Start loop | Implied diagonal |
|---|---|---|
| 0 | `c0` | `v0–v2` |
| 1 | `c1` | `v1–v3` |
| 2 | `c2` | `v2–v0` = `v0–v2` |
| 3 | `c3` | `v3–v1` = `v1–v3` |
| 4 | `c0` | `v0–v2` |

Two applications are an **identity for the tessellation** (the renderer/fan
triangulator produces the same split) even though the start loop itself has only
returned halfway around. This is the key observable invariant: **the operator is
self-inverse with respect to the implied diagonal** (§6).

### 5.2 No winding, geometry, or normal change

Advancing the start does not reverse the loop cycle (it preserves `next`/`prev`
direction) and does not move any vertex, so winding and geometry are untouched.
The normals-recalc framework tag (§1) therefore recomputes the *same* normal it
would have computed before. This contrasts sharply with
[`REVERSE_FACES.md`](REVERSE_FACES.md), which reverses the loop cycle and **does**
flip winding: flip-quad-tessellation rotates the start without reversing, so it is
orientation-preserving.

---

## 6. Observability and testing — read this before scaffolding

This is the operator's defining subtlety. Flip-quad-tessellation changes **only**
which loop a face calls first, and that is *precisely* the degree of freedom the
project's canonical mesh form is built to normalise away. The result is that the
operator is **gate-blind under the standard A/B isomorphism comparison** — even a
correct implementation and a no-op produce identical canonical forms.

### 6.1 Why the canonical form cannot see it

The canonical mesh form (see [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md))
compares two meshes up to isomorphism. To do that it **re-canonicalises each
face's vertex cycle to a rotation/reflection-invariant key** — it deliberately
discards where the cycle "started" and picks a canonical starting corner derived
from the vertices themselves. Two consequences:

- **Topology is invariant to the start.** The face `[v0,v1,v2,v3]` and the
  start-advanced face `[v1,v2,v3,v0]` canonicalise to the *same* vertex cycle, so
  the incidence comparison sees no change.

- **Per-loop customdata is invariant too.** The canonical form rotates each
  face's captured per-loop values into the *same* canonical corner order, using
  the rotation it derived from the vertex sequence. Because the operator moves the
  start without re-pairing any (vertex ↔ customdata) corner, a start advance and
  the canonical re-rotation cancel exactly: the captured UV/colour sequence lands
  in the identical canonical slot it would have without the operator.

So unlike [`ROTATE_UVS.md`](ROTATE_UVS.md) — which *re-pairs* corners with UV
values and is therefore visible once UVs are captured — flip-quad-tessellation
re-pairs **nothing**. Capturing UVs does not help: there is no value permutation
to observe. **A topology-or-customdata isomorphism comparison pins nothing about
this operator.**

### 6.2 Why a loop-position-relative tessellation capture also fails

The existing render-time tessellation A/B path (the triple-set comparison used
for render triangulation,
[`BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)) keys each
emitted triangle by the
**loop's position within its face's loop cycle**, counted from the face's current
first loop. That key is itself *start-relative*: when the operator advances the
start, every corner's position renumbers in lockstep, so the fan split that was
`{(0,1,2),(0,2,3)}` before is still reported as `{(0,1,2),(0,2,3)}` after — the
diagonal "0–2" is reported identically because position 0 moved with the start.
A position-relative tessellation capture is therefore **also blind** to the flip.

### 6.3 What *would* observe it — absolute-vertex tessellation

The operator's effect becomes visible the moment the tessellation is captured by
**absolute vertex identity / position** instead of start-relative position. The
implied diagonal is a pair of *vertices* (`{v0,v2}` vs `{v1,v3}`), and that pair
genuinely changes under the operator. Two concrete observation strategies, both
buildable on the existing FFI for the *capture* side:

1. **Absolute-vertex tessellation diagonal.** Run the mesh's per-face
   tessellation, read each emitted triangle's corners back as the **positions of
   their vertices** (not their loop-positions), and reduce each quad to the set of
   non-boundary edges its two triangles share — the diagonal, as an unordered pair
   of vertex positions. A start advance flips that pair from `{v0,v2}` to
   `{v1,v3}`. This observes the operator's *stated* effect directly, without
   altering topology. Use the default form of tessellation
   ([`BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §1.1).
   The beauty form scores the diagonals, so its choice follows the start only when
   the scores are equal. **The fixture must be a _convex_ quad** (four distinct,
   non-collinear vertex positions enclosing a convex polygon). Convexity is
   load-bearing here, not incidental: per
   [`BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §5 the
   render tessellator does **not** blindly fan from corner 0 — when the
   start-relative `0–2` diagonal would carve a *flipped* (inverted) triangle it
   overrides the split to the `1–3` diagonal instead. On a **concave** quad that
   override fires: the usable diagonal is geometry-forced (it must spring from the
   reflex corner) and therefore does **not** track the start loop, so advancing
   the start would leave the observed diagonal unchanged and the assertion would
   read a false no-op. Only on a convex quad are *both* diagonals admissible, so
   the tessellator honours the start-relative choice and the advance is observable
   as a genuine `{v0,v2} → {v1,v3}` flip.

   **Asymmetry with strategy 2.** Strategy 2 below (`FIXED` triangulate) is
   *immune* to this: `FIXED` always materialises the start-relative `0–2`
   diagonal with **no** flip override, so it pins the start advance on *any*
   non-degenerate quad, convex or concave. The convex requirement is therefore
   specific to the render-tessellation capture of strategy 1.

2. **Bake the diagonal into topology, then use the ordinary canonical form.**
   Apply flip-quad-tessellation and then triangulate with the start-respecting
   `FIXED` quad method
   ([`BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)).
   `FIXED` fans from the
   first corner (§3), so the materialised diagonal edge is `v0–v2` without the
   flip and `v1–v3` with it — now a **real edge** of the mesh. The standard
   isomorphism canonical form then sees two genuinely different two-triangle
   meshes (different diagonal edge, different triangle faces). This needs no new
   capture infrastructure, at the cost of pinning flip-quad-tessellation only in
   composition with `FIXED` triangulation.

Both strategies need a fixture whose two diagonals connect distinct vertex pairs
so the flip lands on a different `{·,·}` — a plain **convex** `quad` (e.g. the
axis-aligned rectangle fixture) suffices: its diagonals `{v0,v2}` and `{v1,v3}`
join different endpoints, so a regression that picked the wrong diagonal reads as
a different vertex-position pair. Keep the fixture convex for the strategy-1
render capture (the override caveat above); reach for a concave shape only with
strategy 2, where it is harmless.

### 6.4 The operator is not display-only

It is tempting to call this a purely cosmetic, editor-only operator and exclude it
from parity. That would be wrong: the tessellation diagonal is **real, observable
geometry** — it is what gets rendered, and it is exactly the diagonal the `FIXED`
triangulation bakes into topology (§6.3, strategy 2). loopmesh must track each
face's start-loop to reach parity with any start-respecting consumer (render
tessellation, `FIXED`/fan triangulation). The operator is therefore a genuine
parity feature whose effect the *current* canonical gate simply cannot see — a
**gate-blind** feature, not an excluded one. The correct disposition is to
document it (this guide), record the gate-blindness as a tracked follow-up, and
land a real A/B scaffold once the observation path of §6.3 — and the operator's
own FFI — exist.

### 6.5 Equivalence contract

Two flip-quad-tessellation implementations are compatible if, for every input
face set, the post-operator meshes agree on:

- **Topology / counts / winding / normals** — *unchanged*. Same verts, edges,
  loops, faces; same winding; same normals (§5.2). (A topology-only canonical form
  confirms only this no-change half; it pins nothing about the flip itself, §6.1.)
- **Implied tessellation diagonal of every quad** — flipped to the opposite
  vertex pair for each quad in the input set, unchanged for non-quads (§4). This
  is the **only** distinguishing effect, observable solely through an
  absolute-vertex tessellation observation (§6.3).
- **Diagonal self-inverse** — applying the operator twice to the same quad
  restores the original diagonal (§5.1).

### 6.6 Strong A/B cases (for when the observation path lands)

Building on `bmesh-compat-tests/src/fixtures.rs`, observed via an absolute-vertex
tessellation capture (§6.3):

- **Single quad, one flip (headline).** A lone `quad`. After the operator the
  absolute-vertex diagonal is the opposite pair from the un-flipped quad's. Pins
  the diagonal flip on one face.
- **Diagonal contrast — flipped ≠ un-flipped.** The same quad, with and without
  the operator, must produce **different** absolute-vertex diagonals. This is the
  contrast pin: without it, a no-op implementation passes the headline assertion
  whenever the un-flipped diagonal happens to match the expected pair. The
  explicit "they differ" assertion forecloses an implementation that ignores the
  operator entirely.
- **Double flip is identity.** Applying the operator twice restores the original
  diagonal (§5.1) — the absolute-vertex diagonal after two flips equals the
  un-flipped one.
- **Non-quad skipped.** A `tri` (and, for `n > 4`, a `pentagon`) in the input set
  is unaffected — its tessellation is identical with and without the operator
  (§4). Pins the arity guard.
- **Mixed arity.** A set mixing a quad with a triangle: only the quad's diagonal
  flips; the triangle's tessellation is unchanged. Pins per-face routing across
  arities.
- **Multi-quad manifold.** A `cube` (six quads): flipping all six independently
  flips each quad's diagonal. Pins the element-buffer routing visiting every named
  quad.

Until both the absolute-vertex observation path **and** the operator's own FFI
exist, these cases cannot be landed as runnable scaffolds — see §7.

---

## 7. Implementation / scaffolding status

- **Guide:** complete (this document).
- **Canonical-form coverage:** the current `CanonicalMesh` is **gate-blind** to
  the operator (§6.1) and the existing render-tessellation capture is start-
  relative and so also blind (§6.2). A runnable A/B scaffold needs the
  absolute-vertex tessellation observation of §6.3 — an addition to the test
  harness, not to the canonical form proper.
- **FFI:** there is **no** BMesh-side shim that runs this operator. A self-test
  scaffold runs the operator on both sides, so it is blocked until a
  `flip_quad_tessellation` BMOP shim is exposed (the operator takes a single
  `faces` element buffer and returns nothing — the BMOP slot form mirrors the
  other no-output editing BMOPs). The *capture* side, by contrast, is already
  expressible with the existing tessellation + loop-vertex + vertex-coordinate
  bindings (§6.3, strategy 1).

The gate-blindness and the FFI gap are tracked as a follow-up in
`../../bmesh-parity/FOLLOWUPS.md` and in the
operator's matrix file.

---

## 8. Relationship to neighbouring operators

- **triangulate**
  ([`BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)) is the
  consumer that gives
  this operator meaning: its `FIXED` quad method fans from the first corner, so it
  is exactly the triangulator whose diagonal flip-quad-tessellation controls (§3,
  §6.3). Where this operator *implies* a diagonal by moving the start,
  triangulate *materialises* it as real edges and faces.

- **reverse-faces** ([`REVERSE_FACES.md`](REVERSE_FACES.md)) also walks and
  rewrites a face's loop cycle, but **reverses** it (flipping winding and
  reassigning edges), whereas flip-quad-tessellation merely **rotates the start**
  by one without reversing — orientation-preserving, edge-preserving, a far
  smaller change (§5.2).

- **rotate-uvs** ([`ROTATE_UVS.md`](ROTATE_UVS.md)) is the instructive contrast on
  observability (§6.1): it cyclically shifts the *UV values* relative to the
  corners, re-pairing (vertex ↔ UV), and so is visible once UVs are captured.
  Flip-quad-tessellation cyclically shifts the *start* relative to the corners but
  re-pairs nothing, so UV capture cannot see it — the two look superficially alike
  (both "rotate something around the loop cycle by one") yet sit on opposite sides
  of the canonical-form's blind spot.
