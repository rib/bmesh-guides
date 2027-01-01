# Rotate

This document describes the **rotate** operation: BMesh's "spin a set of input
vertices about an axis through a centre point" tool. Rotate is a member of the
[mesh-wide transform family](TRANSFORM.md#9-relationship-to-neighbouring-operators)
— it is [`transform`](TRANSFORM.md) restricted to a **rotation matrix taken
about a caller-supplied centre**. Everything rotate does, transform already
does; rotate exists only to give callers a (rotation, centre)-shaped front door
to the same machinery, exactly as [`translate`](TRANSLATE.md) gives them an
offset-vector-shaped one.

Because rotate *is* transform with a restricted-and-recentred matrix, this
document is deliberately short. It pins down the one thing rotate adds — turning
a rotation matrix plus a centre point into transform's matrix (the **pivot
recentre**) — and otherwise defers to [`TRANSFORM.md`](TRANSFORM.md) for the
matrix convention (§3 there), the `space` parameter (§4 there), what is and
isn't touched (§5 there), and the equivalence contract (§8 there). Read
TRANSFORM.md first; this is a one-section addendum, and it is a close sibling of
[`TRANSLATE.md`](TRANSLATE.md) — read that too for the "thin restriction of
transform" framing.

In the operator taxonomy rotate is, like transform and translate, a
**non-destructive, position-only** operator: every input vertex survives at a
new position; every edge, face, loop, and per-element attribute is exactly as it
was; no `geom.out` slot is emitted (TRANSFORM.md §1). It adds **no Euler
operator**.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `matrix` | rotation matrix (linear block) | identity | The rotation applied to each input vertex's position, expressed as a matrix whose **linear (upper-left 3×3) block is the rotation** and whose translation column is identity (zero). Rotate does **not** take an axis + angle pair directly; it takes a *matrix* that already encodes the rotation, and a separate `cent` (§2). A caller that thinks in axis + angle builds the rotation matrix from them (e.g. an axis-angle or quaternion-to-matrix conversion) before handing it to rotate. The matrix lives in the same column-major 4×4 layout as transform's `matrix` (TRANSFORM.md §3). |
| `cent` | 3-vector | `(0, 0, 0)` | The **centre of rotation** — the point left fixed by the operator. Rotate recentres `matrix` about this point (§2) so that a vert at `cent` does not move and every other vert spins about the axis *through* `cent`. With the default `cent = origin` the rotation is about the axis through the world origin. |
| `space` | 4×4 transform | all-zeros (= "no space", treated as identity) | The frame the rotation is applied *in*, identical in meaning to transform's `space` (TRANSFORM.md §4). The effective transform is the conjugation `space⁻¹ · matrix_pivoted · space` where `matrix_pivoted` is the recentred rotation matrix (§2). Unlike translate, rotate's matrix has a **non-trivial linear block**, so `space` is genuinely observable here (§3). |
| `verts` | vertex set | (required) | The vertices to rotate. Only these verts move; verts not in the set are untouched, even if they share an edge or face with a rotated vert. No closure — naming a subset of a face's corners rotates exactly those corners and shears the face (TRANSFORM.md §7). |
| `use_shapekey` | bool | `false` | When set, the same rotation is also applied to each input vert's stored shape-key coordinates, not only its base position. A shape-key-model convenience that does **not** affect base-mesh topology or base positions; a loopmesh consumer without a shape-key model treats it as a no-op (TRANSFORM.md §5.2). |

The operator emits **no output slot** — rotate mutates the named verts'
positions in place; there is nothing to read back beyond the mesh itself.

---

## 2. The reduction to transform — the pivot recentre

Rotate's entire algorithm is "recentre the rotation matrix about `cent`, then
run transform". The reduction is exact: rotate composes no extra behaviour
around transform, so the two agree position-for-position whenever transform is
fed rotate's recentred matrix.

The one piece of arithmetic rotate owns is the **pivot recentre**. A bare
rotation matrix `R` (rotation in the linear block, zero translation column)
rotates about an axis through the **origin**. To rotate about an axis through an
arbitrary point `c` instead, rotate conjugates `R` by the translation that moves
`c` to the origin:

```text
matrix_pivoted = T(c) · R · T(-c)
```

where `T(v)` is the pure-translation matrix with offset `v`. Reading
right-to-left on a vert `p`: translate so `c` sits at the origin (`T(-c)`),
rotate about the origin (`R`), then translate back (`T(c)`). Multiplying out,
the effective affine map on a position is

```text
p ↦ R · (p - c) + c
  = R · p + (c - R · c)
```

so `matrix_pivoted` is the rotation `R` in the linear block with the
**translation column set to `c - R·c`**. The fixed point of this map is exactly
`p = c`: a vert sitting at the centre maps to `R·(c - c) + c = c` and does not
move. Every other vert spins about the axis through `c`.

```rust
// Conceptual. Rotate recentres the rotation matrix `R` about `cent` (the pivot
// recentre `T(cent) · R · T(-cent)`, TRANSFORM.md §3 column-major layout), then
// forwards the recentred matrix to transform with the same `space`, `verts`,
// and `use_shapekey`.
fn rotate(mesh: &mut Mesh, params: RotateParams) {
    // R is the rotation in the linear block, identity translation column.
    let r = params.matrix;
    let c = params.cent;

    // Pivot recentre: set the translation column to (c - R·c) so the rotation
    // fixes `c` instead of the origin.
    let mut matrix_pivoted = r;
    matrix_pivoted.set_translation(c - r.transform_vector3(c));

    transform(mesh, TransformParams {
        matrix: matrix_pivoted,
        space: params.space,            // forwarded unchanged (§3)
        verts: params.verts,
        use_shapekey: params.use_shapekey,
    });
}
```

Two consequences fall straight out of this reduction:

- **The linear block is a rotation.** Unlike translate (identity linear block),
  rotate's matrix has the rotation `R` in its upper-left 3×3 block and the pivot
  offset `c - R·c` in its translation column. A vertex at `p` lands at
  `R·(p - c) + c`. This is the substantive difference from translate: rotate
  *does* turn the mesh, so `space` (§3) and the determinant-preserving
  normals recompute (below) are genuinely exercised.

- **Everything transform invalidates, rotate invalidates.** Rotate carries the
  same normals-recalculation behaviour as transform (TRANSFORM.md §5.1): the
  affected faces' and verts' cached normals are recomputed from the new
  positions. A pure rotation is rigid and orientation-preserving (determinant
  `+1`, never a reflection), so it preserves all relative geometry and *rotates*
  the normals to match — each recomputed normal is `R` applied to its old value.
  The recompute genuinely changes the cached normal *directions* (they now point
  the rotated way), but the combinatorial **winding is never touched**
  (TRANSFORM.md §3.1): a rotation has positive determinant, so it does not flip
  any face's rotational sense.

What rotate touches and doesn't touch is therefore exactly transform's contract
(TRANSFORM.md §5): positions and cached normals yes; topology, customdata, UVs,
material indices, and per-element flags no. A parity implementation must leave
every customdata layer byte-for-byte unchanged.

---

## 3. The `space` parameter — observable for rotate

Rotate forwards `space` to transform unchanged, so `space`'s *meaning* is
exactly transform's: a non-zero `space` conjugates the effective transform into
that frame, `effective = space⁻¹ · matrix_pivoted · space`, with the all-zeros
sentinel default meaning "world space, apply `matrix_pivoted` directly"
(TRANSFORM.md §4).

The contrast with [translate](TRANSLATE.md#translate-space-parameter)
is sharp. Translate's matrix is a *pure translation*, which commutes with a
pure-translation `space`, so for translate `space` is almost always a no-op.
Rotate's recentred matrix has a **non-trivial linear block** (the rotation `R`),
so it does **not** generally commute with `space`, and `space` is genuinely
observable:

- If `space` is the all-zeros sentinel (the default), the effective transform is
  `matrix_pivoted` directly — every vert rotates about the axis through `cent`
  in world space.
- If `space` is a non-trivial frame (a rotation, scale, or non-commuting
  translation), the conjugation `space⁻¹ · matrix_pivoted · space` re-expresses
  the whole rotation-about-`cent` in that frame, generally producing a different
  result than the no-space case. This is exactly transform's `space` behaviour
  with a non-trivial-linear-block matrix (TRANSFORM.md §4): the discriminating
  test that distinguishes "conjugate" from "ignore" or "pre/post-multiply".

This is the mirror image of translate's `space` note: *there*, a translation
`matrix` cannot reveal `space`, so the **frame** must carry the non-trivial
linear block to be observable; *here*, the `matrix` already carries a
non-trivial linear block, so even a simple `space` frame is observable. A
`space`-decorated rotate scaffold therefore pins `space` straightforwardly — it
does not need the "the frame must be non-trivial" workaround translate needs.

The inverse of `space` follows [`TRANSFORM.md`](TRANSFORM.md) §4.1: it is all zeros
unless the size of the single-precision determinant is greater than exactly 0. A
non-zero `space` such as `diag(1, 1, 0)` sends every named vertex to the origin, and a
uniform scale of `1e-4` is inverted like any other frame. `cent` is a point in the
frame, so under that scale a pivot at world `p` is passed as `1e-4 · p`.

---

## 4. Edge cases

Rotate's edge cases are inherited from transform (TRANSFORM.md §7), specialised
to the recentred rotation matrix:

- **Empty `verts`.** Nothing moves; the operator is a no-op. A valid input that
  does nothing.

- **Identity / zero-angle rotation.** When `matrix` is the identity (a rotation
  by zero angle about any axis), `matrix_pivoted = T(c) · I · T(-c) = I` for any
  `cent` — the pivot recentre of the identity is the identity. Every vert maps
  to itself; positions are unchanged. The cached normals are (re)computed but
  land on the same values. Observably a no-op on the position layer — rotate's
  analogue of transform's identity-matrix case (TRANSFORM.md §7). A valid input
  the operator accepts. Note the centre is irrelevant for a zero-angle rotation:
  recentring the identity about *any* point still yields the identity.

- **Centre not at the origin.** The substantive non-default case (§2): the
  rotation fixes `cent` rather than the world origin. A vert sitting exactly at
  `cent` does not move; every other vert spins about the axis through `cent`.
  This is the pin that distinguishes a correct pivot recentre from a bare
  rotation about the origin — the two differ for every `cent ≠ origin` and any
  non-identity rotation.

- **Verts only, no closure.** Rotate takes a *vertex* set. Naming a subset of a
  face's corners rotates only those corners and shears the face; a parity
  implementation must not silently pull in the rest of the face's verts
  (TRANSFORM.md §7). Identical to transform's and translate's no-closure rule.

- **`space` frame.** Genuinely re-expresses the rotation in the frame (§3); a
  non-trivial `space` is observable because rotate's matrix has a non-trivial
  linear block. A non-zero singular `space` collapses every named vert to the
  origin via the zeroed-inverse conjugation (TRANSFORM.md §4.1) — inherited
  `space` behaviour, not rotate's matrix.

- **`use_shapekey` without a shape-key model.** A no-op deferral; the base-mesh
  result is identical with the flag set or clear (TRANSFORM.md §5.2).

Rotate has **no** analogue of transform's negative-determinant or
singular-*matrix* cases (TRANSFORM.md §3.1, §7) arising from *its own* matrix: a
rotation has determinant `+1`, is never singular, and never a reflection. Rotate
never flips winding and never collapses geometry through its own matrix. (A
*singular `space`* could still collapse the result via the conjugation — that is
the `space` slot's behaviour, identical to transform's, not rotate's matrix.)

---

## 5. Equivalence and testing

Rotate's equivalence contract is exactly transform's (TRANSFORM.md §8),
specialised to the recentred rotation matrix. Two rotate implementations are
compatible if, for every `(matrix, cent, space, verts, use_shapekey)` and input
mesh, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — which, since rotate changes
no topology, reduces to a **position comparison on a fixed combinatorial mesh**:

- **Topology** — identical to the input: same vert/edge/face/loop count, same
  incidence, same loop cycles (the cheap first pin is element-count invariance).
- **Positions** — each named vert at `R·(p - cent) + cent` (in the no-space
  case); each un-named vert at its input position. Position equality is within
  the canonical quantisation epsilon (the matrix multiply is arithmetic).
- **Customdata** — **byte-identical** to the input on every layer
  (TRANSFORM.md §5.2). Pinned only if the canonical form captures the layer kinds
  (`from_*_with_layers`, per TRANSFORM.md §8.1).
- **Normals** — recomputed from the new positions and *rotated* by `R`; the
  combinatorial winding is always untouched (a rotation has positive
  determinant). Note the canonical form reduces normals up to sign
  (TRANSFORM.md §8.1), so the rotated-normal axis is pinned indirectly through
  the position comparison, not through a normal-direction check.

Strong A/B cases (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Rotation about the origin on a manifold fixture.** A non-trivial rotation
  applied to every vert of a closed manifold (e.g. the `cube` fixture) with
  `cent = origin`. Pins that the rotation is applied to every named vert and
  that topology is invariant — the headline case. A regression that dropped the
  rotation, applied its transpose/inverse (row-major misread), or only the
  linear block without the pivot offset lands different positions.

- **Rotation about a centre not at the origin.** The same rotation about a
  `cent ≠ origin`. Pins the pivot recentre (§2): the result differs from the
  origin-centred rotation, and a vert at `cent` stays put. A regression that
  ignored `cent` (rotating about the origin) lands different positions and
  fails the comparison.

- **Identity / zero-angle rotation.** A no-op on positions (§4); confirms rotate
  round-trips the identity rotation (about any centre) without disturbing the
  mesh.

- **Empty input.** No verts named; a no-op (§4). Confirms rotate accepts and
  ignores an empty selection.

- **`space` frame.** A non-trivial `space` re-expresses the rotation in that
  frame (§3); observable because rotate's matrix has a non-trivial linear block.
  A faithful pin contrasts the `space` result against the no-space result to
  prove `space` is consulted rather than ignored.

Because rotate reduces exactly to transform with a recentred rotation matrix,
the faithful oracle for an A/B test is transform fed rotate's recentred matrix —
which is precisely what BMesh's rotate operator does internally (it recentres
the rotation about `cent` and delegates to transform). A scaffold can therefore
exercise the transform FFI with a `T(cent)·R·T(-cent)` matrix as the BMesh-side
oracle and stand in for the future `LoopMesh::rotate` the same way.

---

## 6. Relationship to neighbouring operators

- **transform** ([`TRANSFORM.md`](TRANSFORM.md)) is rotate's general form.
  Rotate *is* transform with the matrix restricted to a rotation and recentred
  about `cent`; in BMesh rotate literally builds the pivoted matrix and delegates
  to transform. Land transform first; rotate is the (rotation, centre)-shaped
  wrapper.

- **translate** ([`TRANSLATE.md`](TRANSLATE.md)) is rotate's sibling wrapper: the
  other thin restriction of transform. Translate restricts the matrix to a *pure
  translation* (identity linear block, offset in the translation column); rotate
  restricts the *linear* block to a rotation and uses the translation column to
  encode the pivot recentre (`c - R·c`). The two are mirror images on the
  `space` axis (§3): translate's `space` is almost always a no-op because its
  matrix commutes with the frame, whereas rotate's `space` is generally
  observable because its matrix has a non-trivial linear block.

- **scale** is the third sibling: transform with a *diagonal-scale* linear block.
  Unlike rotate, scale carries **no `cent` parameter** and performs **no pivot
  recentre** of its own — it builds the bare diagonal `diag(vec)` with a zero
  translation column, fixed at the world origin, and expresses any non-origin
  centre **only through a translation `space` frame** (the conjugation in
  transform's `space` axis). So the two do *not* share pivot-recentre machinery:
  rotate encodes its centre directly in the matrix's translation column, whereas
  scale has no centre argument at all and leans entirely on `space`. They also
  differ in that scale, unlike rotate, can have a negative or zero determinant —
  a reflection or collapse — so it inherits transform's determinant-sign and
  singular-matrix subtleties that rotate does not.

- **mirror** ([`MIRROR.md`](MIRROR.md)) and **symmetrize**
  ([`SYMMETRIZE.md`](SYMMETRIZE.md)) are constructive (duplicate-reflect-weld)
  and manage winding; rotate, like transform and translate, is purely
  position-only and has no opinion about winding. Rotate sits alongside translate
  near the bottom of the family: a single restricted-matrix coordinate edit, here
  a rigid rotation about a centre point.
