# Transform

This document describes the **transform** operation: BMesh's "apply a 4×4
matrix to the positions of a set of input vertices" tool. Transform is the
simplest of the [mesh-wide transform family](#9-relationship-to-neighbouring-operators)
— it takes a vertex set and a matrix, and writes each vertex's position to the
matrix-image of its current position. It changes **no topology** and **no
attribute other than position** (and the cached normals that position feeds).

Transform is *not* a composition of Euler operators, and it adds none of its
own. It is a pure per-vertex coordinate edit plus a normals-invalidation
flag. Everything subtle about it is in three places:

1. **The matrix convention** — how the 4×4 is laid out and how it is applied to
   a position (an affine map on the homogeneous point, so translation is
   included), covered in §3.
2. **The `space` parameter** — a *second* matrix that conjugates the first, so
   the transform happens "in" an arbitrary frame rather than in world space,
   covered in §4.
3. **What it does and doesn't touch** — positions and cached normals yes,
   topology and customdata no, covered in §5.

In the operator taxonomy transform is a **non-destructive, position-only**
operator: every input vertex survives at a new position; every edge, face,
loop, and per-element attribute is exactly as it was. The only "output" is the
mutated mesh — there is no `geom.out` slot (§1).

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `matrix` | 4×4 transform | identity | The transform applied to each input vertex's position (§3). Applied as an affine map on the homogeneous point `(x, y, z, 1)`, so the translation column moves verts as well as the linear 3×3 block rotating/scaling/shearing them. |
| `space` | 4×4 transform | all-zeros (= "no space", treated as identity) | The frame the transform is applied *in* (§4). When non-zero, the effective transform is the conjugation `space⁻¹ · matrix · space`. The default is the **all-zeros** matrix, which is a sentinel meaning "skip the space step" — *not* a literal zero transform (a literal zero matrix would collapse every vert to the origin). With the sentinel default the effective transform is just `matrix`. See §4. |
| `verts` | vertex set | (required) | The vertices whose positions are transformed. Only these verts move; verts not in the set are untouched, even if they share an edge or face with a transformed vert. The set carries no closure — naming a face's verts moves exactly those verts, and naming none moves nothing (§7). |
| `use_shapekey` | bool | `false` | When set, the same matrix is also applied to each input vert's stored shape-key coordinates, not only its base position. A shape-key-model convenience that does **not** affect base-mesh topology or base positions; a loopmesh consumer without a shape-key model treats it as a no-op (§5.2). |

The operator emits **no output slot**. Transform mutates the named verts'
positions in place; there is nothing to read back beyond the mesh itself. (This
is unlike [`MIRROR.md`](MIRROR.md) / [`SYMMETRIZE.md`](SYMMETRIZE.md), which
surface their newly-created geometry in a `geom.out` slot — transform creates
no geometry.)

---

## 2. The structural picture

Transform moves verts and nothing else. Take a unit quad and apply a transform
that scales by 2 in `x`, translates by `+1` in `y`, and leaves `z` alone:

[![The unit quad doubles in width and rises one unit. Edge 0–1 moves from y = 0 to y = 1.](../assets/illustrations/transform-quad-light.webp)](../assets/illustrations/transform-quad-light.webp)

*The numbers inside the quad identify vertices. Read x along the bottom
and y on the left. Vertex 0 moves to (0, 1), the old position of vertex 3.
Vertex 3 moves to (0, 2).*

<details markdown>
<summary>Text diagram</summary>

```
   before (unit quad in the z = 0 plane):

        3 ------- 2          verts at (0,0),(1,0),(1,1),(0,1)
        |         |
        0 ------- 1

   after transform (x ×2, y +1):

        3 --------------- 2  verts at (0,1),(2,1),(2,2),(0,2)
        |                 |
        0 --------------- 1
                             same 4 verts, same 4 edges, same 1 face;
                             only the coordinates changed.
```

</details>

The element counts are **invariant**: 4 V / 4 E / 1 F before and after. The
edge `{0, 1}` is still the edge `{0, 1}`; the face is still the same loop cycle
`0→1→2→3`. The vertex *identities* are preserved — transform never creates,
deletes, splits, or merges anything. The face's geometric normal is recomputed
from the new positions (§5.1), but for this orientation-preserving transform it
is unchanged (still `+z`).

The only observable change is the position layer (and, downstream, anything
derived from positions — the cached normals). This is what makes transform's
equivalence contract (§8) a *position* comparison on a fixed topology, rather
than the isomorphism-up-to-relabelling comparison the constructive operators
need.

---

## 3. The matrix convention

The matrix is a **4×4 affine transform applied to the homogeneous point**. For
a vertex at position `p = (x, y, z)`, the new position is the affine image:

```rust
// Conceptual. `matrix` is a 4x4 affine transform; the position is treated
// as the homogeneous point (x, y, z, 1), mapped, and the w-divide is the
// identity for an affine (bottom row 0,0,0,1) matrix.
fn transform_position(matrix: Mat4, p: Vec3) -> Vec3 {
    // Equivalent to: linear_3x3 * p + translation_column.
    matrix.transform_point(p)
}
```

Two facts about the convention are load-bearing:

- **Translation is included.** The transform is applied to the homogeneous
  point `(x, y, z, 1)`, so the matrix's translation column (the part that acts
  on the `1`) shifts the vertex. This is the difference between transform and
  the linear-only `scale`/`rotate` siblings: transform's `matrix` is a full
  affine 4×4 and *can* move the mesh, not only rotate/scale it about the
  origin. A parity implementation must apply the full affine map, not just the
  upper-left 3×3 linear block.

- **The storage layout is column-major.** Blender stores a 4×4 as four
  contiguous columns: the flat 16-float buffer is read as `m[i / 4][i % 4]`,
  i.e. floats `0..3` are column 0, floats `4..7` are column 1, and so on, with
  the **translation occupying flat indices 12, 13, 14** (the first three
  entries of the last column). The bottom row of an affine matrix is
  `(0, 0, 0, 1)` (flat indices 3, 7, 11, 15). A parity implementation that
  reads the buffer row-major would transpose the matrix — applying the inverse
  rotation and dropping the translation into the wrong slots — so the layout
  must match. ([`MIRROR.md`](MIRROR.md) §1 passes a `matrix` slot through the
  same operator framework, so the same flat column-major buffer applies there;
  MIRROR.md describes that slot's *role* as a reflection frame rather than
  re-stating the layout.)

The transform is applied **independently to each vertex** — there is no
ordering dependency, no accumulation, and no interaction between verts. The
result is identical whatever order the verts are visited in, which is part of
why transform is order-insensitive and trivially parallelisable.

### 3.1 Determinant sign — winding is *not* changed

A transform whose linear block has **negative determinant** (e.g. a single-axis
mirror, `scale.x = -1`) is geometrically a reflection: it turns the mesh
inside-out *in space*. But transform **does not rewind any face**. It only
moves verts; the loop cycles are left exactly as they were. So after a
negative-determinant transform:

- The **topology** (every loop cycle's order) is unchanged.
- The **geometric face normals**, recomputed from the moved positions (§5.1),
  point the *opposite* way for every face — because the face's corner ring now
  traverses the opposite rotational sense in space, even though its
  *combinatorial* order `0→1→2→3` is untouched.

This is the sharp contrast with [`MIRROR.md`](MIRROR.md) and
[`SYMMETRIZE.md`](SYMMETRIZE.md): those operators *also* reflect positions, but
they care about the winding flip (mirror lets the geometric flip stand;
symmetrize explicitly re-reverses the loop cycle to cancel it). Transform does
**neither** — it has no opinion about winding at all. A caller who wants a
mirrored *and* consistently-wound result must follow a negative-determinant
transform with a separate face-reverse pass; transform will not do it for them.

A parity implementation must therefore *not* reorder any loop cycle based on
the matrix determinant. The combinatorial topology is invariant under
transform regardless of the matrix.

---

## 4. The `space` parameter

`space` lets the caller apply `matrix` **in a frame other than world space**.
When a non-zero `space` is supplied, the effective transform is the
**conjugation**:

```rust
// Conceptual. With a non-zero `space` frame S and the requested transform M,
// the effective world-space transform is S⁻¹ · M · S. The default `space`
// is the all-zeros sentinel, which skips this step (effective = M).
fn effective_transform(matrix: Mat4, space: Mat4) -> Mat4 {
    if space.is_zero() {
        matrix // sentinel: "no space" — apply matrix in world space directly
    } else {
        // For an invertible `space` this is the conjugation below. For a
        // non-zero *singular* `space` the inverse is the zeroed 4x4 by
        // convention (§4.1), so the product becomes the zero matrix and every
        // named vert collapses to the origin — never NaN.
        space.inverse() * matrix * space
    }
}
```

The rules baked into this:

- **`space` is a sentinel-defaulted change-of-basis, not a pre/post-multiply.**
  The effective transform is `space⁻¹ · matrix · space` — a *similarity
  transform* (conjugation). Reading right-to-left on a column vector: map the
  vert into the `space` frame (`space`), apply `matrix` there, then map back
  out of the frame (`space⁻¹`). The net effect is "do `matrix`, but expressed
  in the `space` frame". **Mind the sign of the fixed point.** Take `matrix` =
  "scale ×2 about the origin" (a pure linear `p ↦ 2·p`) and `space` = "translate
  by `c`" (so `space · p = p + c` and `space⁻¹ · p = p − c`). Applying the
  conjugation right-to-left to a vert `p`:

  ```text
  space⁻¹ · matrix · space · p
    = space⁻¹ · matrix · (p + c)      # space:    translate +c
    = space⁻¹ · (2·(p + c))           # matrix:   scale ×2
    = 2·(p + c) − c                   # space⁻¹:  translate −c
    = 2·p + c
  ```

  The effective map is `p ↦ 2·p + c`. Its fixed point is where `2·p + c = p`,
  i.e. `p = −c`. So this composition is **scale ×2 about the point `−c`**, *not*
  about `+c`: because `space` is applied *first* (innermost), translating the
  frame by `+c` moves the scale centre to `−c` in world space. To scale about
  `+c` you would pass `space` = "translate by `−c`". This sign trap is the whole
  reason a `space`-decorated test must pin the *centre*, not merely that `space`
  changes something (§8).

- **The default is the all-zeros matrix, meaning "no space".** This is the most
  error-prone part. The default `space` slot is **not** the identity — it is the
  literal all-zeros 4×4, which is treated as a *sentinel* meaning "skip the
  conjugation entirely". A parity implementation must special-case the zero
  matrix: do **not** invert it (it is singular) and do **not** multiply by it
  (that would collapse the mesh to the origin). Detect the all-zeros sentinel
  and fall back to applying `matrix` directly. Equivalently, the identity
  `space` and the zero (sentinel) `space` produce the *same* result — both
  reduce the effective transform to `matrix` — but only the zero one is safe to
  pass uninverted, so the sentinel check, not a `space == identity` check, is
  what the implementation keys on.

- **A non-identity, non-zero `space` genuinely changes the result.** Conjugation
  is not a no-op unless `space` commutes with `matrix`. A translation `space`
  with a pure-translation `matrix` *does* commute (both are translations), so a
  caller cannot observe `space` through a translation-only `matrix`. To
  exercise `space` observably the `matrix` must have a non-trivial linear block
  (a scale or rotation), so that "scale about `c`" differs from "scale about the
  origin". (This matters for testing: a `space`-decorated scaffold whose
  `matrix` is a pure translation pins nothing about `space`.)

For a loopmesh consumer that always transforms in world space, `space` is the
zero sentinel and the effective transform is just `matrix`; the `space` machinery
is only consulted when the caller supplies a non-zero frame.

### 4.1 A non-zero `space` that is singular — the zeroed-inverse convention

There is a third class of `space` matrix beyond "all-zeros sentinel" and
"invertible frame": a `space` that is **non-zero but singular** (determinant 0),
for example `diag(1, 1, 0)` — a frame that flattens the `z` axis. This case is
**not** the all-zeros sentinel (it has non-zero entries), so the sentinel check
of §4 does **not** fire and the implementation falls into the conjugation branch
`space⁻¹ · matrix · space`. The conjugation then has to invert a matrix that has
no inverse. What should happen?

**The convention is: a singular `space` produces a *zeroed* inverse, the
effective transform therefore collapses to the zero matrix, and every named
vert is mapped to the origin `(0, 0, 0)`.** This matches the behaviour of
Blender's general 4×4 matrix-inverse routine, which does **not** propagate a
NaN/inf result for a non-invertible input: it detects the zero (or
near-zero) determinant and returns the all-zeros 4×4 as the "inverse". Feeding
that zeroed inverse through the conjugation gives

```text
effective = (zeroed inverse) · matrix · space
          = 0 · matrix · space
          = 0          # the all-zeros 4×4
```

and applying the zero matrix to any homogeneous point sends it to the origin.
So for `space = diag(1, 1, 0)` the operator leaves *every* named vert at
`(0, 0, 0)`, regardless of the vert's input position or of `matrix`.

```rust
// Conceptual. Singular `space` is NOT the all-zeros sentinel, so it takes the
// conjugation branch — but the inverse of a singular matrix is, by convention,
// the zero matrix (matching Blender's invert routine), not a NaN-laden result.
fn effective_transform(matrix: Mat4, space: Mat4) -> Mat4 {
    if space.is_zero() {
        matrix                        // §4 sentinel: skip the conjugation
    } else {
        let inv = invert_or_zero(space); // singular -> all-zeros 4x4
        inv * matrix * space          // singular space -> 0 * matrix * space = 0
    }
}

// The load-bearing helper: never let a singular inverse propagate NaN/inf.
fn invert_or_zero(m: Mat4) -> Mat4 {
    if m.determinant().abs() <= SINGULAR_EPSILON {
        Mat4::ZERO            // singular: zeroed inverse, per the convention above
    } else {
        m.inverse()
    }
}
```

This is the sharp distinction the implementor must keep straight — there are
**two** non-invertible `space` inputs and they behave **differently**:

| `space` input | Is it the sentinel? | Conjugation taken? | Effective transform | Result on verts |
|---|---|---|---|---|
| all-zeros `0` | **yes** (sentinel) | **no** — skipped | `matrix` | verts mapped by `matrix` |
| non-zero singular (e.g. `diag(1,1,0)`) | no | **yes**, with a *zeroed* inverse | `0` (zero matrix) | **all verts collapse to the origin** |
| non-zero invertible | no | **yes** | `space⁻¹ · matrix · space` | conjugated map (§4) |

The trap, and the explicit implementor requirement: a naive conjugation that
calls a general matrix-inverse routine which returns NaN/inf for a singular
input (many linear-algebra libraries do — for example a `Mat4::inverse()` that
divides by a zero determinant without a guard) will write **NaN positions** to
every named vert and diverge from the reference behaviour. A parity
implementation **must detect a singular `space`** (zero, or near-zero,
determinant) **and substitute a zeroed inverse** — i.e. clamp the
non-invertible inverse to the all-zeros matrix rather than propagating
NaN/inf. The observable contract is finite: every named vert lands at the
origin, never at a NaN coordinate. (Note this is a *different* guard from the
all-zeros sentinel check: the sentinel check prevents the zero matrix from ever
reaching the inverse at all; the zeroed-inverse guard handles a non-zero matrix
that nonetheless cannot be inverted. An implementation needs both.)

---

## 5. What transform touches — and what it doesn't

Transform's contract on the mesh is deliberately narrow.

### 5.1 Positions and cached normals

- **Positions** of the named verts are overwritten with their transformed
  values (§3). Verts not in the set keep their positions.
- **Cached face and vertex normals are invalidated and recomputed.** Transform
  carries a normals-recalculation flag (the operator-framework
  `NORMALS_CALC` behaviour), so after the operator the affected faces' and
  verts' cached normals reflect the new geometry. A parity implementation
  recomputes normals on the affected geometry at the end (or marks them dirty so
  the next normals-update pass recomputes them, per the dirty-bit model
  [`BMESH.md`](../BMESH.md) describes). The normal *direction* changes exactly
  when the geometry's orientation in space changes — unchanged for an
  orientation-preserving (positive-determinant) transform, flipped for a
  negative-determinant one (§3.1) — but the combinatorial winding is never
  touched.

### 5.2 What is *not* touched

- **Topology.** No vert/edge/face/loop is created, deleted, split, or merged.
  Every element identity and every incidence is preserved (§2). Transform adds
  **no Euler operator** of any kind.
- **Customdata.** A pure position edit touches **no customdata layer** — not
  vert/edge/face/loop CD, not UVs, not vertex colours, not material indices, not
  per-element flags. The positions live in their own layer; transform writes
  only that layer (and the cached-normal layer it invalidates). This is worth
  stating explicitly because several *other* operators that move geometry
  (mirror, inset, extrude) *do* touch customdata as part of building new
  geometry — transform builds none, so it has nothing to interpolate or copy.
  A parity implementation must leave every CD layer byte-for-byte unchanged.
- **Shape keys (`use_shapekey` only).** With `use_shapekey` clear, shape-key
  coordinates are untouched. With it set, the same matrix is applied to each
  input vert's shape-key coordinates as well as its base position — but this
  *still* does not change base-mesh topology or the base position layer's
  result; it is an *additional* edit to a *separate* coordinate layer. A
  loopmesh consumer with no shape-key model has no such layer, so `use_shapekey`
  is a no-op deferral there (mirroring how [`MIRROR.md`](MIRROR.md) §1 and
  [`SYMMETRIZE.md`](SYMMETRIZE.md) §1 treat the same flag): the base-mesh result
  is identical with the flag set or clear, and the flag can be ignored until a
  shape-key model exists. It must **not** be repurposed to mean anything about
  base positions.

---

## 6. Algorithm, end to end

```rust
fn transform(mesh: &mut Mesh, params: TransformParams) {
    // 1. Compose the effective world-space transform from `matrix` and the
    //    `space` frame (§4). The all-zeros `space` sentinel means "world
    //    space" — apply `matrix` directly without inverting the zero matrix.
    //    A non-zero but *singular* `space` is NOT the sentinel: it takes the
    //    conjugation branch with a zeroed inverse (§4.1), so the effective
    //    transform becomes the zero matrix and every named vert collapses to
    //    the origin — `invert_or_zero` must clamp the singular inverse to zero
    //    rather than propagating NaN/inf.
    let effective = if params.space.is_zero() {
        params.matrix
    } else {
        invert_or_zero(params.space) * params.matrix * params.space
    };

    // 2. Apply the effective affine map to each named vert's position (§3).
    //    Independent per vert — no ordering dependency, no closure.
    for v in &params.verts {
        let p = position_of(v);
        set_position(v, effective.transform_point(p)); // homogeneous, translation included

        // 3. With use_shapekey, apply the same map to the vert's shape-key
        //    coordinates too (§5.2). No-op without a shape-key model.
        if params.use_shapekey {
            for sk in shape_key_coords_of_mut(v) {
                *sk = effective.transform_point(*sk);
            }
        }
    }

    // 4. Invalidate / recompute cached normals on the affected geometry
    //    (§5.1). No topology and no customdata is touched.
    mark_normals_dirty(mesh, &params.verts);
}
```

There is no Euler-operator inventory to borrow — transform is a per-vertex
coordinate write and a normals-dirty mark, nothing more. The only non-trivial
arithmetic is the `space` conjugation (§4) and the affine point-map (§3); the
only state change beyond positions is the normals invalidation (§5.1).

---

## 7. Edge cases

- **Empty `verts`.** Nothing moves; the operator is a no-op. (Normals need not
  even be recomputed, since no geometry changed.) A valid input that does
  nothing.

- **Identity `matrix`.** Every vert maps to itself; positions are unchanged. The
  cached normals are (re)computed but land on the same values. Observably a
  no-op on the position layer. A valid input the operator accepts.

- **Verts only, no faces or edges named.** Transform takes a *vertex* set, never
  a face or edge set — there is no closure step. Naming a subset of a face's
  corners moves *only those corners*, distorting the face (a parity
  implementation must not silently pull in the rest of the face's verts). This
  is the one "surprising" case: transform is per-vert, so a partial selection
  produces a partially-moved, sheared face, which is exactly the intended
  behaviour for a position-only op.

- **Negative-determinant `matrix` (a reflection).** Positions reflect; **no face
  is rewound** (§3.1). The geometric normals flip but the combinatorial
  topology is untouched. Contrast mirror/symmetrize, which *do* manage winding.

- **Singular / degenerate `matrix` (zero determinant).** The matrix is applied
  as given — a rank-deficient `matrix` collapses the named verts onto a plane,
  line, or point (e.g. a `scale.z = 0` matrix flattens the mesh into the
  `z = const` plane). Transform does **not** guard against this: it produces the
  degenerate (possibly zero-area / coincident-vertex) result the matrix
  describes. The operator is total over matrices; the caller is responsible for
  not passing a collapsing matrix unless that is what they want. (Coincident
  verts produced this way are handled correctly by the canonical comparison's
  coincident-vertex tie-break, [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md).)

- **All-zeros `space`.** The sentinel "no space" — `matrix` is applied directly
  (§4). Must **not** be inverted or multiplied as a literal zero matrix.

- **Non-zero singular `space` (zero determinant, e.g. `diag(1,1,0)`).** This is
  *not* the all-zeros sentinel, so the conjugation branch is taken (§4.1). By
  convention the inverse of a singular `space` is the **zeroed** 4×4, so the
  effective transform collapses to the zero matrix and **every named vert is
  mapped to the origin `(0, 0, 0)`**. A parity implementation must detect the
  singular `space` and substitute a zeroed inverse — it must **not** propagate a
  NaN/inf inverse, which would write NaN positions and diverge. This is a
  distinct guard from the all-zeros sentinel check; both are required (§4.1).
  Contrast a singular *`matrix`* (next-to-last bullet, applied as given to
  produce a planar/linear/point collapse of the named verts) with a singular
  *`space`* (collapses every named vert to the origin via the zeroed-inverse
  conjugation) — the two singular inputs have different effects and different
  failure modes.

- **`space` that does not commute with `matrix`.** The conjugation genuinely
  changes the result (e.g. scale-about-a-point vs scale-about-the-origin, §4). A
  `space` that *does* commute (a translation `space` with a translation
  `matrix`) leaves the result unchanged from the no-space case — observable only
  through a `matrix` with a non-trivial linear block.

- **`use_shapekey` without a shape-key model.** A no-op deferral; the base-mesh
  result is identical with the flag set or clear (§5.2).

---

## 8. Equivalence and testing

Two transform implementations are compatible if, for every `(matrix, space,
verts, use_shapekey)` and input mesh, the post-operator meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — but because
transform changes no topology, the isomorphism reduces to a **position
comparison on a fixed combinatorial mesh**. The observable contract:

- **Topology** — identical to the input: same vert/edge/face/loop count, same
  incidence, same loop cycles. A regression that created, dropped, or reordered
  any element is wrong. (Element *count* invariance is the cheap first pin.)
- **Positions** — each named vert at the effective-transform image of its input
  position (`space⁻¹ · matrix · space · p`, or `matrix · p` for the zero-`space`
  sentinel, §3, §4); each un-named vert at its input position. Position equality
  is within the canonical quantisation epsilon (the matrix multiply is
  arithmetic).
- **Customdata** — **byte-identical** to the input on every layer (§5.2). A
  scaffold that decorates the fixture with a CD layer and captures it via the
  layer-aware canonical form pins this: the values must survive the transform
  unchanged.
- **Normals** — recomputed from the new positions (§5.1); unchanged for a
  positive-determinant transform, flipped (geometrically) for a
  negative-determinant one (§3.1), with the combinatorial winding always
  untouched. Only pinned if the canonical form captures normals.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Non-trivial affine on a manifold fixture.** A combined translation + scale +
  rotation matrix applied to every vert of a closed manifold (e.g. the `cube`
  fixture). Pins the full affine application (§3): a regression that dropped the
  translation, transposed the matrix (row-major misread), or applied only the
  linear block fails the position comparison. The headline case.

- **Pure translation.** A translation-only matrix. Pins that the translation
  column is honoured (the simplest way a row-major misread or linear-only
  application would be caught).

- **Pure scale.** A diagonal scale matrix. Pins the linear block independently of
  translation.

- **Identity.** A no-op on positions (§7); confirms the operator round-trips the
  identity matrix without disturbing the mesh.

- **Empty input.** No verts named; a no-op (§7). Confirms the operator accepts
  and ignores an empty selection.

- **Customdata untouched.** A fixture decorated with vert / face / loop CD
  layers, transformed by a non-trivial matrix, with the layers captured via the
  layer-aware canonical form (`from_*_with_layers`). Pins §5.2: the CD values
  must be unchanged after the position edit. **This axis is only pinned if the
  canonical form captures the relevant layer kinds** — `canonical.rs` does
  capture vert/edge/face/loop CD, so the scaffold passes the fixture's layer
  specs to both sides' canonical builders.

- **`space` conjugation (documented; the discriminating case).** `matrix` =
  scale about the origin, `space` = "translate by `c`", so the effective map is
  `p ↦ 2·p + c` and the scale centre lands at the fixed point `−c`, *not* `+c`
  (§4 — the frame is applied innermost, so a `+c` frame puts the centre at
  `−c`). Compared against the same `matrix` with the zero (no-space) sentinel
  (which scales about the origin), the two must differ — the `space` frame is
  observable only through a `matrix` with a non-trivial linear block (§4). A
  faithful pin asserts the *centre* (e.g. a known vert lands at its `2·p + c`
  image, or the fixed point sits at `−c`), not merely that `space` perturbs the
  result, so the sign of the conjugation is actually constrained. Pins that
  `space` conjugates rather than being ignored or pre/post-multiplied.

### 8.1 Canonical-form coverage note

The position and topology cases are pinned by the standard topology-only
canonical form (which compares quantised positions as the vertex bucket key, so
a wrong position lands a vert in a different bucket and the comparison fails).
The **customdata** axis needs the layer-capturing canonical form
(`from_*_with_layers`) — a topology-only comparison cannot see a CD value that
diverged at otherwise-identical topology. The **normals** axis (for the
negative-determinant geometric flip) needs `from_*_with_normals`, but note that
the canonical form reduces normals *up to sign*
([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)), so the geometric flip of a
negative-determinant transform is **not** distinguishable from the un-flipped
case by the canonical normal comparison alone — both `+n` and `−n` reduce to the
same value. The winding-invariance contract (§3.1) is therefore pinned by the
*topology* comparison (the loop cycles are unchanged), not by normals; a scaffold
should rely on the topology+position pin for the determinant-sign case rather
than expecting the up-to-sign normal capture to reveal the flip.

---

## 9. Relationship to neighbouring operators

- **translate / rotate / scale** are transform's specialised siblings. Each is
  the same per-vertex coordinate edit with a *restricted* matrix: `translate`
  takes a vector (a pure-translation matrix), `scale` takes a per-axis factor
  vector whose only centring mechanism is `space` (no separate centre argument),
  `rotate` takes an axis + angle + centre. All reduce to
  transform's "apply an affine map to the named verts' positions" core — indeed
  in BMesh they delegate to the transform machinery. Transform is the general
  form and the natural one to land first; the others are thin wrappers that
  build the matrix.

- **mirror** ([`MIRROR.md`](MIRROR.md)) and **symmetrize**
  ([`SYMMETRIZE.md`](SYMMETRIZE.md)) *also* reflect vertex positions (a
  negative-determinant transform is part of each), but they are constructive —
  they duplicate geometry and weld a seam — and they *manage winding* (mirror
  lets the reflection flip stand; symmetrize re-reverses to cancel it).
  Transform does neither: it moves the named verts and has no opinion about
  winding (§3.1) and builds no geometry. Transform is the position-only
  primitive at the bottom of that family; mirror/symmetrize are the
  duplicate-reflect-weld compositions on top.

- **bisect-plane** ([`BISECT_PLANE.md`](BISECT_PLANE.md)) and the dissolve /
  connect operators change topology; transform is the one operator in this
  neighbourhood that changes *only* coordinates, which is why its equivalence
  contract (§8) is a position comparison on a fixed mesh rather than an
  isomorphism search.
