# Scale

This document describes the **scale** operation: BMesh's "stretch or shrink a
set of input vertices by a per-axis factor" tool. Scale is a member of the
[mesh-wide transform family](TRANSFORM.md#9-relationship-to-neighbouring-operators)
— it is [`transform`](TRANSFORM.md) restricted to a **diagonal scale matrix**.
Everything scale does, transform already does; scale exists only to give callers
a factor-vector-shaped front door to the same machinery, exactly as
[`translate`](TRANSLATE.md) gives them an offset-vector-shaped one and
[`rotate`](ROTATE.md) a rotation-matrix-shaped one.

Because scale *is* transform with a restricted matrix, this document is
deliberately short. It pins down the one thing scale adds — turning a per-axis
factor vector into transform's matrix (a **diagonal linear block**) — and how a
caller recentres the scale about a point through the `space` frame rather than a
dedicated centre parameter (§3). It otherwise defers to
[`TRANSFORM.md`](TRANSFORM.md) for the matrix convention (§3 there), the `space`
parameter (§4 there), what is and isn't touched (§5 there), and the equivalence
contract (§8 there). Read TRANSFORM.md first; this is a one-section addendum, and
it is a close sibling of [`ROTATE.md`](ROTATE.md) — read that too for the "thin
restriction of transform with a non-trivial linear block" framing, against which
scale's two distinguishing wrinkles (negative and zero factors, §4) stand out.

In the operator taxonomy scale is, like transform, translate, and rotate, a
**non-destructive, position-only** operator: every input vertex survives at a new
position; every edge, face, loop, and per-element attribute is exactly as it was;
no `geom.out` slot is emitted (TRANSFORM.md §1). It adds **no Euler operator**.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `vec` | 3-vector | `(1, 1, 1)` | The **per-axis scale factor** applied to each input vertex's position. `vec.x` scales the `x` coordinate, `vec.y` the `y`, `vec.z` the `z`. Scale builds the diagonal matrix `diag(vec.x, vec.y, vec.z)` from this vector (§2). A *uniform* scale is the special case `vec = (s, s, s)`; the operator itself always takes the full 3-vector, so non-uniform scaling (different factor per axis) is the general form, not a separate mode. The default `(1, 1, 1)` is the identity scale (a no-op). |
| `space` | 4×4 transform | all-zeros (= "no space", treated as identity) | The frame the scale is applied *in*, identical in meaning to transform's `space` (TRANSFORM.md §4). The effective transform is the conjugation `space⁻¹ · matrix · space` where `matrix` is the diagonal scale matrix. **This is also how a caller recentres the scale about a point** — scale has *no* dedicated centre parameter; a non-origin scale centre is expressed entirely through a translation `space` (§3). Because scale's matrix has a non-trivial linear block, `space` is genuinely observable (unlike translate's, §3). |
| `verts` | vertex set | (required) | The vertices to scale. Only these verts move; verts not in the set are untouched, even if they share an edge or face with a scaled vert. No closure — naming a subset of a face's corners scales exactly those corners and shears the face (TRANSFORM.md §7). |
| `use_shapekey` | bool | `false` | When set, the same scale is also applied to each input vert's stored shape-key coordinates, not only its base position. A shape-key-model convenience that does **not** affect base-mesh topology or base positions; a loopmesh consumer without a shape-key model treats it as a no-op (TRANSFORM.md §5.2). |

The operator emits **no output slot** — scale mutates the named verts' positions
in place; there is nothing to read back beyond the mesh itself.

> **No `cent` parameter.** This is the one place a reader coming from
> [`rotate`](ROTATE.md) must adjust their expectation. Rotate carries an explicit
> `cent` 3-vector and *itself* performs a pivot recentre (`T(cent)·R·T(-cent)`,
> ROTATE.md §2) before delegating to transform. **Scale does not.** Scale's only
> inputs are `vec`, `space`, `verts`, `use_shapekey` — there is no centre vector
> and no pivot-recentre step inside scale. The diagonal matrix it builds is a
> *linear* map, so it scales about the **world origin** by default, and the
> caller relocates that centre through `space` (§3). A parity implementation must
> not invent a `cent` parameter for scale to mirror rotate's; scale's centre lives
> in `space`.

---

## 2. The reduction to transform — the diagonal matrix

Scale's entire algorithm is "build the diagonal scale matrix from `vec`, then run
transform". The reduction is exact: scale composes no extra behaviour around
transform, so the two agree position-for-position whenever transform is fed
scale's diagonal matrix.

The one piece scale owns is assembling the matrix. It takes the identity 3×3 and
overwrites the three diagonal entries with the per-axis factors — `m[0][0] =
vec.x`, `m[1][1] = vec.y`, `m[2][2] = vec.z`, every off-diagonal and the whole
translation column left at zero. The result is the **linear** map `p ↦
(vec.x·p.x, vec.y·p.y, vec.z·p.z)`, i.e. component-wise multiplication by `vec`,
with no translation. Promoted to the 4×4 transform takes, it is the diagonal
scale in the linear block and an **identity (zero-offset) translation column** —
so a bare scale (no `space`) fixes the world origin.

```rust
// Conceptual. Scale builds diag(vec.x, vec.y, vec.z) in the linear block —
// identity translation column, so the bare scale fixes the origin — and
// forwards the matrix to transform with the same `space`, `verts`, and
// `use_shapekey`. There is no `cent`: a non-origin centre comes from `space`
// (§3).
fn scale(mesh: &mut Mesh, params: ScaleParams) {
    let mut matrix = Mat4::IDENTITY;
    matrix.set_linear_diagonal(params.vec); // m[i][i] = vec[i]; off-diagonal = 0

    transform(mesh, TransformParams {
        matrix,
        space: params.space,            // forwarded unchanged (§3) — the centre lives here
        verts: params.verts,
        use_shapekey: params.use_shapekey,
    });
}
```

Two consequences fall straight out of this reduction:

- **The linear block is diagonal; the translation column is zero.** Scale's
  matrix scales each named vert about the origin and moves nothing on its own. A
  vertex at `p` lands at `(vec.x·p.x, vec.y·p.y, vec.z·p.z)` — in world space,
  about the origin, when `space` is the sentinel (see §3 for the centre caveat).

- **Everything transform invalidates, scale invalidates.** Scale carries the same
  normals-recalculation behaviour as transform (TRANSFORM.md §5.1): the affected
  faces' and verts' cached normals are recomputed from the new positions. Unlike
  a pure translation (rigid) or a rotation (rigid + orientation-preserving), a
  *non-uniform* or *negative* scale genuinely changes the geometry's shape, so the
  recomputed normals can change both direction *and* relative angle. A negative-
  determinant scale (§4) flips the geometric normals; the combinatorial **winding
  is never touched** (TRANSFORM.md §3.1) — scale, like transform, has no opinion
  about winding.

What scale touches and doesn't touch is therefore exactly transform's contract
(TRANSFORM.md §5): positions and cached normals yes; topology, customdata, UVs,
material indices, and per-element flags no. A parity implementation must leave
every customdata layer byte-for-byte unchanged.

---

## 3. The `space` parameter — observable, and the only way to recentre

Scale forwards `space` to transform unchanged, so `space`'s *meaning* is exactly
transform's: a non-zero `space` conjugates the effective transform into that
frame, `effective = space⁻¹ · matrix · space`, with the all-zeros sentinel
default meaning "world space, apply `matrix` directly" (TRANSFORM.md §4).

Scale's matrix has a **non-trivial linear block** (the diagonal `vec`), so — like
rotate's and unlike translate's — `space` does **not** generally commute with it
and is genuinely observable:

- If `space` is the all-zeros sentinel (the default), the effective transform is
  the diagonal matrix directly — every vert scales about the **world origin**.
- If `space` is a non-trivial frame, the conjugation `space⁻¹ · matrix · space`
  re-expresses the whole scale in that frame, generally producing a different
  result than the no-space case.

The case worth spelling out, because scale is the operator that most often needs
it, is **recentring the scale about a point**. Scale has no `cent` parameter
(§1), so a caller who wants to scale about a point `c` rather than the origin
passes a *translation* `space`. The exact sign follows TRANSFORM.md §4's
conjugation-centre trap: with `matrix = diag(s, s, s)` (scale ×`s` about the
origin) and `space` = "translate by `c`" (`space · p = p + c`), the effective map
works out to `p ↦ s·(p + c) − c = s·p + (s − 1)·c`, whose fixed point is
`p = −c`. So a `+c` translation `space` scales about the point **`−c`**, *not*
`+c`. To scale about `+c`, the caller passes `space` = "translate by `−c`".

The diagram below works that *inverse* prescription — it uses `space` = "translate
by `−c`" to scale about `+c` — so its sign convention is the mirror of the prose
example just above (which used `space` = "translate by `c`" to fix `−c`).

```text
   scale about a point c, expressed through `space`
   (matrix = diag(s,s,s), space = translate by -c):

       effective(p) = space⁻¹ · matrix · space · p
                    = ( s·(p - c) ) + c       # right-to-left: -c, scale, +c
                    = s·p + (1 - s)·c

   fixed point: s·p + (1 - s)·c = p  ⇒  p = c.   ✓  (a vert at c stays put)
```

This is the mirror image of translate's `space` note (TRANSLATE.md §3): *there*,
a translation `matrix` cannot reveal `space`, so the **frame** must carry a
non-trivial linear block to be observable; *here*, the `matrix` already carries a
non-trivial linear block, so even a simple translation `space` is observable —
and indeed that is exactly the frame that recentres the scale.

The inverse of `space` follows [`TRANSFORM.md`](TRANSFORM.md) §4.1: it is all zeros
unless the size of the single-precision determinant is greater than exactly 0. A
non-zero `space` such as `diag(1, 1, 0)` sends every named vertex to the origin, and a
uniform scale of `1e-4` is inverted like any other frame. A `matrix` made singular by
a zero scale factor is a different case: it collapses the geometry onto a plane, line
or point in place, not onto the origin (§4).

---

## 4. Edge cases

Scale's edge cases are inherited from transform (TRANSFORM.md §7), specialised to
the diagonal scale matrix. The three that distinguish scale from its rigid
siblings translate and rotate are **non-uniform**, **negative**, and **zero**
factors — all arising from scale's *own* matrix, none of which translate or
rotate can produce:

- **Empty `verts`.** Nothing moves; the operator is a no-op. A valid input that
  does nothing.

- **Identity scale `vec = (1, 1, 1)`.** The diagonal matrix is the identity; every
  vert maps to itself; positions are unchanged. The cached normals are
  (re)computed but land on the same values. Observably a no-op on the position
  layer — scale's analogue of transform's identity-matrix case (TRANSFORM.md §7).
  A valid input the operator accepts.

- **Uniform scale `vec = (s, s, s)`.** The common case: every axis scaled by the
  same factor. Geometrically a similarity (shape preserved, size changed). Not a
  separate mode — just the diagonal with equal entries. Determinant `s³`, positive
  for `s > 0`.

- **Non-uniform scale `vec = (a, b, c)` with `a, b, c` not all equal.** The general
  case scale exists for, and the one translate and rotate cannot express. Different
  factors per axis stretch the mesh anisotropically — a square becomes a rectangle,
  a sphere an ellipsoid. The geometry genuinely changes shape, so the recomputed
  normals are not merely rotated copies of the old ones (contrast rotate, ROTATE.md
  §2): angles between faces change. Topology is still untouched.

- **Negative scale (at least one factor < 0 — a reflection).** A factor like
  `vec = (-1, 1, 1)` reflects positions across the `x = 0` plane; a `vec` with one
  or three negative entries has **negative determinant** and is geometrically a
  reflection. As with any negative-determinant transform, scale **does not rewind
  any face** (TRANSFORM.md §3.1): it moves verts only, the loop cycles are left
  exactly as they were, and the *combinatorial* winding is invariant. The cached
  geometric normals, recomputed from the moved positions, point the *opposite* way
  for the reflected faces — but that is a property of the new positions, not a
  topology edit. (Two negative factors, e.g. `vec = (-1, -1, 1)`, have positive
  determinant and are a 180° rotation about the third axis, not a reflection — no
  geometric normal flip.) This is the sharp contrast with rotate, which has **no**
  negative-determinant case (a rotation is always determinant `+1`); scale
  inherits transform's determinant-sign subtleties precisely because its factors
  can be negative. A caller wanting a reflected *and* consistently-wound result
  must follow the scale with a separate face-reverse pass; scale will not do it
  (exactly transform's contract, TRANSFORM.md §3.1).

- **Zero / singular scale (at least one factor = 0 — a collapse).** A factor of
  `0` on an axis makes the diagonal matrix **singular** (determinant 0) and
  collapses the named verts onto the complementary subspace: `vec = (1, 1, 0)`
  flattens them into the `z = 0` plane, `vec = (1, 0, 0)` onto the `x` axis line,
  `vec = (0, 0, 0)` onto the origin point. Scale applies the matrix **as given** —
  it does **not** guard against the collapse (exactly transform's singular-`matrix`
  behaviour, TRANSFORM.md §7). The result is the degenerate (zero-area /
  coincident-vertex) mesh the factor describes, with **topology still intact**: the
  same V/E/F counts and loop cycles, only with verts now coincident or collinear in
  space. This is *not* a NaN-producing case — multiplying by zero is finite. It is
  also distinct from a singular **`space`** (§3 / TRANSFORM.md §4.1), which
  collapses every named vert onto the **origin** through the zeroed-inverse
  conjugation; a zero-factor *`matrix`* collapses onto the plane/line/point the
  zero axes describe, in place. (Coincident verts produced this way are handled by
  the canonical comparison's coincident-vertex tie-break,
  [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md).)

- **Verts only, no closure.** Scale takes a *vertex* set. Naming a subset of a
  face's corners scales only those corners and shears the face; a parity
  implementation must not silently pull in the rest of the face's verts
  (TRANSFORM.md §7). Identical to transform's, translate's, and rotate's
  no-closure rule.

- **`space` frame (incl. recentring).** Genuinely re-expresses the scale in the
  frame (§3); a translation `space` recentres the scale (about `−c` for a `+c`
  frame). A non-zero singular `space` collapses every named vert to the origin via
  the zeroed-inverse conjugation (TRANSFORM.md §4.1) — inherited `space` behaviour,
  distinct from scale's own zero-factor collapse.

- **`use_shapekey` without a shape-key model.** A no-op deferral; the base-mesh
  result is identical with the flag set or clear (TRANSFORM.md §5.2).

---

## 5. Equivalence and testing

Scale's equivalence contract is exactly transform's (TRANSFORM.md §8),
specialised to the diagonal scale matrix. Two scale implementations are
compatible if, for every `(vec, space, verts, use_shapekey)` and input mesh, the
post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — which, since scale changes no
topology, reduces to a **position comparison on a fixed combinatorial mesh**:

- **Topology** — identical to the input: same vert/edge/face/loop count, same
  incidence, same loop cycles, *even under a negative or zero factor* (the cheap
  first pin is element-count invariance).
- **Positions** — each named vert at `(vec.x·p.x, vec.y·p.y, vec.z·p.z)` (in the
  no-space case); each un-named vert at its input position. Position equality is
  within the canonical quantisation epsilon (the multiply is arithmetic).
- **Customdata** — **byte-identical** to the input on every layer (TRANSFORM.md
  §5.2). Pinned only if the canonical form captures the layer kinds
  (`from_*_with_layers`, per TRANSFORM.md §8.1).
- **Normals** — recomputed from the new positions; for a non-uniform or negative
  scale the directions genuinely change (and a negative-determinant factor flips
  them geometrically), but the combinatorial winding is always untouched. Note the
  canonical form reduces normals up to sign (TRANSFORM.md §8.1), so the
  determinant-sign flip is **not** distinguishable through the canonical normal
  comparison; the winding-invariance contract is pinned by the *topology*
  comparison (the loop cycles are unchanged), as for transform (TRANSFORM.md §8.1).

Strong A/B cases (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Uniform scale on a manifold fixture.** A factor `(s, s, s)` applied to every
  vert of a closed manifold (e.g. the `cube` fixture). Pins that the scale is
  applied to every named vert and that topology is invariant — the headline case.
  A regression that dropped a factor or transposed the matrix lands different
  positions.

- **Non-uniform scale.** A factor `(a, b, c)` with distinct entries. Pins that the
  three axes are scaled *independently* (the diagonal, not a single uniform
  factor); a regression that applied one factor to all axes lands different
  positions. The case that distinguishes scale from a uniform-only implementation.

- **Negative factor (reflection).** A factor with one negative entry (e.g.
  `(-1, 1, 1)`). Pins that positions reflect and topology is unchanged — **no face
  is rewound** (TRANSFORM.md §3.1). The winding invariance is pinned by the
  topology comparison, not by normals (the canonical normal reduces up to sign).

- **Zero factor (collapse).** A factor with one zero entry (e.g. `(1, 1, 0)`),
  flattening the mesh into a plane. Pins that scale applies the singular matrix as
  given — topology counts invariant, verts now coplanar — and that this is finite
  (no NaN), distinct from a singular `space` collapse onto the origin.

- **Recentred scale via `space`.** A translation `space` recentring the scale about
  a point (§3). Pins that `space` is consulted (contrast against the no-space run,
  which scales about the origin) *and* the sign of the recentre (a `+c` frame
  scales about `−c`, TRANSFORM.md §4). Without the contrast a regression that
  ignored `space` would still pass the headline case.

- **Identity scale / empty input.** No-ops (§4); confirm scale round-trips the
  identity factor and an empty selection without disturbing the mesh.

Because scale reduces exactly to transform with a diagonal matrix, the faithful
oracle for an A/B test is transform fed scale's diagonal matrix — which is
precisely what BMesh's scale operator does internally (it builds the diagonal from
`vec` and delegates to transform). A scaffold can therefore exercise the transform
FFI with a `diag(vec)` matrix as the BMesh-side oracle and stand in for the future
`LoopMesh::scale` the same way. **Note** the oracle matrix is the *bare* diagonal
(identity translation column) — scale, unlike rotate, performs **no** pivot
recentre of its own; any recentre is encoded in `space`, passed through unchanged.

---

## 6. Relationship to neighbouring operators

- **transform** ([`TRANSFORM.md`](TRANSFORM.md)) is scale's general form. Scale
  *is* transform with the matrix restricted to a diagonal scale; in BMesh scale
  literally builds the diagonal matrix from `vec` and delegates to transform.
  Land transform first; scale is the factor-vector-shaped wrapper.

- **rotate** ([`ROTATE.md`](ROTATE.md)) is scale's closest sibling — both restrict
  transform's *linear* block (rotate to a rotation, scale to a diagonal) and both
  have a `space`-observable matrix. They diverge on two axes. First, **the
  centre**: rotate carries an explicit `cent` and performs its *own* pivot
  recentre `T(cent)·R·T(-cent)` (ROTATE.md §2); scale has **no** centre parameter
  and recentres only through `space` (§1, §3). Second, **the determinant**: a
  rotation is always `+1` (never a reflection, never singular), so rotate has no
  negative-determinant or collapse case; scale's factors can be negative
  (reflection, §4) or zero (singular collapse, §4), so scale inherits transform's
  determinant-sign and singular-matrix subtleties that rotate does not.

- **translate** ([`TRANSLATE.md`](TRANSLATE.md)) is the third sibling: transform
  with a pure-translation matrix (identity linear block). Translate's `space` is
  almost always a no-op (its matrix commutes with the frame); scale's `space` is
  observable (its matrix has a non-trivial linear block) — the same contrast scale
  shares with rotate.

- **mirror** ([`MIRROR.md`](MIRROR.md)) and **symmetrize**
  ([`SYMMETRIZE.md`](SYMMETRIZE.md)) are constructive (duplicate-reflect-weld) and
  manage winding; a negative-factor scale *also* reflects positions but, like
  transform, has **no opinion about winding** — it builds no geometry and rewinds
  no face. Scale sits in the family as the one position-only operator whose own
  matrix can be a reflection (negative factor) or a collapse (zero factor),
  distinguishing it from the rigid translate and rotate.
