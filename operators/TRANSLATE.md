# Translate

This document describes the **translate** operation: BMesh's "shift a set of
input vertices by a single offset vector" tool. Translate is the thinnest member
of the [mesh-wide transform family](TRANSFORM.md#9-relationship-to-neighbouring-operators)
— it is [`transform`](TRANSFORM.md) restricted to a **pure translation matrix**.
Everything translate does, transform already does; translate exists only to give
callers a vector-shaped front door to the same machinery.

Because translate *is* transform with a restricted matrix, this document is
deliberately short. It pins down the one thing translate adds — turning an offset
vector into transform's matrix — and otherwise defers to
[`TRANSFORM.md`](TRANSFORM.md) for the matrix convention (§3 there), the `space`
parameter (§4 there), what is and isn't touched (§5 there), and the equivalence
contract (§8 there). Read TRANSFORM.md first; this is a one-section addendum.

In the operator taxonomy translate is, like transform, a **non-destructive,
position-only** operator: every input vertex survives at a new position; every
edge, face, loop, and per-element attribute is exactly as it was; no `geom.out`
slot is emitted (TRANSFORM.md §1). It adds **no Euler operator**.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `offset` | 3-vector | `(0, 0, 0)` | The displacement added to each input vertex's position. Translate moves every named vert by exactly this vector. The vector lives in the transform's **translation column** (§2): translate builds the identity matrix and writes `offset` into the translation slot, then hands that matrix to transform. |
| `space` | 4×4 transform | all-zeros (= "no space", treated as identity) | The frame the translation is applied *in*, identical in meaning to transform's `space` (TRANSFORM.md §4). The effective transform is the conjugation `space⁻¹ · matrix · space` where `matrix` is the offset-built translation matrix. See §3 for why `space` is almost always a no-op for translate. |
| `verts` | vertex set | (required) | The vertices to move. Only these verts shift; verts not in the set are untouched, even if they share an edge or face with a moved vert. No closure — naming a subset of a face's corners moves exactly those corners and shears the face (TRANSFORM.md §7). |
| `use_shapekey` | bool | `false` | When set, the same offset is also applied to each input vert's stored shape-key coordinates, not only its base position. A shape-key-model convenience that does **not** affect base-mesh topology or base positions; a loopmesh consumer without a shape-key model treats it as a no-op (TRANSFORM.md §5.2). |

The operator emits **no output slot** — translate mutates the named verts'
positions in place; there is nothing to read back beyond the mesh itself.

---

## 2. The reduction to transform

Translate's entire algorithm is "build a pure-translation matrix from the offset
vector, then run transform". The reduction is exact: translate composes no extra
behaviour around transform, so the two agree position-for-position whenever
transform is fed translate's offset matrix.

```rust
// Conceptual. Translate builds the identity 4x4, writes `offset` into the
// translation column (TRANSFORM.md §3: column-major, translation at flat
// indices 12/13/14), and forwards the matrix to transform with the same
// `space`, `verts`, and `use_shapekey`.
fn translate(mesh: &mut Mesh, params: TranslateParams) {
    let mut matrix = Mat4::IDENTITY;
    matrix.set_translation(params.offset); // identity linear block, offset in the translation column

    transform(mesh, TransformParams {
        matrix,
        space: params.space,                 // forwarded unchanged (§3)
        verts: params.verts,
        use_shapekey: params.use_shapekey,
    });
}
```

Two consequences fall straight out of this reduction:

- **The linear block is the identity.** Translate's matrix has identity in its
  upper-left 3×3 block and the offset in its translation column. It moves every
  named vert by `offset` and rotates/scales/shears nothing. A vertex at `p`
  lands at `p + offset` (in world space — see §3 for the `space` caveat).

- **Everything transform invalidates, translate invalidates.** Translate carries
  the same normals-recalculation behaviour as transform (TRANSFORM.md §5.1): the
  affected faces' and verts' cached normals are recomputed from the new
  positions. But a *pure* translation is rigid — it preserves all relative
  geometry — so every recomputed normal lands on its **previous value**. The
  recompute happens; the result is unchanged. A parity implementation still
  marks the affected normals dirty (or recomputes them) to match transform's
  contract, even though for a translation the values do not move. (Contrast a
  rotation or negative-determinant matrix under transform, where the recompute
  genuinely changes the cached normals — TRANSFORM.md §3.1.)

What translate touches and doesn't touch is therefore exactly transform's
contract (TRANSFORM.md §5): positions and cached normals yes; topology,
customdata, UVs, material indices, and per-element flags no. A parity
implementation must leave every customdata layer byte-for-byte unchanged.

---

<a id="translate-space-parameter"></a>

## 3. The `space` parameter — usually a no-op for translate

Translate forwards `space` to transform unchanged, so `space`'s *meaning* is
exactly transform's: a non-zero `space` conjugates the effective transform into
that frame, `effective = space⁻¹ · matrix · space`, with the all-zeros sentinel
default meaning "world space, apply `matrix` directly" (TRANSFORM.md §4).

The subtlety specific to translate is that **a pure translation commutes with a
pure-translation `space`**, so for the common case `space` changes *nothing*
observable:

- If `space` is the all-zeros sentinel (the default), the effective transform is
  the offset matrix directly — every vert moves by `offset` in world space.
- If `space` is itself a pure translation, it commutes with translate's
  pure-translation matrix, and the conjugation `space⁻¹ · matrix · space` reduces
  back to `matrix`. The offset is applied unchanged.
- `space` becomes observable **only** when it has a non-trivial linear block (a
  rotation or scale). Then conjugating a translation by, say, a rotation frame
  yields a *rotated* offset: the vert still moves by a fixed vector, but that
  vector is `space⁻¹` applied to `offset` re-expressed through `space` — i.e. the
  offset direction is rotated into and back out of the `space` frame, netting a
  rotation of the offset by the frame's linear block. A scale `space` similarly
  rescales the offset.

So for a loopmesh consumer that always translates in world space — or whose
`space` is a pure rigid translation — `space` is the zero sentinel (or a no-op)
and translate is simply "add `offset` to each named vert". The `space` machinery
is only consulted when the caller supplies a frame with a non-trivial linear
block, and even then it only *re-aims the offset vector*; it never rotates or
scales the mesh, because translate's underlying matrix is still a pure
translation.

This is the mirror image of transform's `space` testing note (TRANSFORM.md §4):
*there*, a translation `matrix` cannot reveal `space`; *here*, a translation
`space` cannot reveal anything (it commutes with the offset). To exercise
translate's `space` observably the **frame** must carry the non-trivial linear
block.

---

## 4. Edge cases

All of translate's edge cases are inherited from transform (TRANSFORM.md §7),
specialised to the pure-translation matrix:

- **Empty `verts`.** Nothing moves; the operator is a no-op. A valid input that
  does nothing.

- **Zero `offset`.** Every vert maps to itself; positions are unchanged. The
  cached normals are (re)computed but land on the same values. Observably a no-op
  on the position layer — translate's analogue of transform's identity-matrix
  case (TRANSFORM.md §7). A valid input the operator accepts.

- **Verts only, no closure.** Translate takes a *vertex* set. Naming a subset of
  a face's corners moves only those corners and shears the face; a parity
  implementation must not silently pull in the rest of the face's verts
  (TRANSFORM.md §7). This is the one "surprising" case, and it is identical to
  transform's.

- **`space` with a non-trivial linear block.** Re-aims the offset vector through
  the frame (§3). A pure-translation or sentinel `space` leaves the offset
  unchanged.

- **`use_shapekey` without a shape-key model.** A no-op deferral; the base-mesh
  result is identical with the flag set or clear (TRANSFORM.md §5.2).

Translate has **no** analogue of transform's negative-determinant /
singular-matrix cases (TRANSFORM.md §3.1, §7): its matrix is always a pure
translation, whose linear block is the identity (determinant `+1`, never
singular, never a reflection). Translate never flips winding and never collapses
geometry through its own matrix. (A *singular `space`* could still collapse the
result via the conjugation — that is the `space` slot's behaviour, identical to
transform's, not translate's matrix.)

---

## 5. Equivalence and testing

Translate's equivalence contract is exactly transform's (TRANSFORM.md §8),
specialised to the offset matrix. Two translate implementations are compatible
if, for every `(offset, space, verts, use_shapekey)` and input mesh, the
post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — which, since translate
changes no topology, reduces to a **position comparison on a fixed combinatorial
mesh**:

- **Topology** — identical to the input: same vert/edge/face/loop count, same
  incidence, same loop cycles (the cheap first pin is element-count invariance).
- **Positions** — each named vert at `p + offset` (in the no-space case); each
  un-named vert at its input position. Position equality is within the canonical
  quantisation epsilon.
- **Customdata** — **byte-identical** to the input on every layer
  (TRANSFORM.md §5.2). Pinned only if the canonical form captures the layer kinds
  (`from_*_with_layers`, per TRANSFORM.md §8.1).
- **Normals** — recomputed from the new positions but, for a pure translation,
  unchanged (§2). The combinatorial winding is always untouched.

Strong A/B cases (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Pure offset on a manifold fixture.** A non-zero offset applied to every vert
  of a closed manifold (e.g. the `cube` fixture). Pins that the offset is added
  to every named vert and that topology is invariant — the headline case.

- **Zero offset.** A no-op on positions (§4); confirms translate round-trips the
  zero vector without disturbing the mesh.

- **Empty input.** No verts named; a no-op (§4). Confirms translate accepts and
  ignores an empty selection.

- **Customdata untouched.** A fixture decorated with vert / face / loop CD
  layers, translated by a non-zero offset, with the layers captured via the
  layer-aware canonical form. Pins that a position-only edit touches no CD
  (TRANSFORM.md §5.2 / §8.1).

Because translate reduces exactly to transform with a translation matrix, the
faithful oracle for an A/B test is transform fed translate's offset matrix —
which is precisely what BMesh's translate operator does internally. A scaffold
can therefore exercise the transform FFI with a pure-translation matrix as the
BMesh-side oracle and stand in for the future `LoopMesh::translate` the same way.

---

## 6. Relationship to neighbouring operators

- **transform** ([`TRANSFORM.md`](TRANSFORM.md)) is translate's general form.
  Translate *is* transform with the matrix restricted to a pure translation; in
  BMesh translate literally builds the offset matrix and delegates to transform.
  Land transform first; translate is the vector-shaped wrapper.

- **scale** and **rotate** are translate's sibling wrappers: each is transform
  with a *different* restricted matrix (scale takes a per-axis factor vector — its
  centre comes only from `space`, it has no centre argument of its own; rotate
  takes an axis + angle + centre). All three reduce to
  transform's "apply an affine map to the named verts' positions" core. Translate
  is the one whose restricted matrix has the identity linear block and a non-zero
  translation column; scale and rotate restrict the *linear* block and (via
  `space`/centre) translate-conjugate it.

- **mirror** ([`MIRROR.md`](MIRROR.md)) and **symmetrize**
  ([`SYMMETRIZE.md`](SYMMETRIZE.md)) are constructive (duplicate-reflect-weld)
  and manage winding; translate, like transform, is purely position-only and has
  no opinion about winding. Translate sits at the very bottom of the family: the
  simplest possible position edit, a single offset added to a vertex set.
