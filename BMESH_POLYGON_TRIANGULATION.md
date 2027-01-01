# BMesh polygon triangulation

This document distils the polygon-triangulation algorithms BMesh uses to turn
its n-sided faces into triangles, in enough detail that another
implementation can reproduce BMesh's output triangle-for-triangle on the same
input. The aim is parity: same triangles, same winding, same handling of
concave quads, same fallbacks on degenerate input.

## 1. Introduction

BMesh's high-level mesh elements are arbitrary-`n`-gons (see
[`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §3). Many downstream
consumers — GPU upload, rendering, the export side of modifiers — want
triangles. BMesh has two distinct *contexts* in which it triangulates an
n-gon, and both share a single algorithmic core:

- **Render-time tessellation** (the non-destructive path, conceptually
  anchored at `BM_mesh_calc_tessellation`). The mesh is not modified.
  For each face the operator emits one or more "looptris" — triples of
  loop references that point back into the existing face's loop cycle —
  into a side table sized at `total_loops - 2 * total_faces` entries. The
  consumer reads this table to draw the mesh. Re-running tessellation just
  refills the table. It comes in several forms (§1.1).

- **The triangulate operator** (the destructive path, conceptually anchored
  at `BM_face_triangulate` / the high-level `triangulate` BMesh operator).
  The face is *replaced* by `n - 2` fresh triangle faces, sharing the
  original verts but with new edges between them. Per-face and per-loop
  attributes are propagated from the source face to each tri; loop-level
  customdata is copied corner-for-corner from the source loops named by
  the triangulation. Multi-resolution displacements get a special-cased
  interpolation through the source face's center.

Both contexts split three ways by face vertex count:

| `n` | What happens |
|---|---|
| 3   | The face is already a triangle. Emit its three loops in order. |
| 4   | One of two diagonals, picked by a small policy (the quad is the only place a *policy* enters). |
| ≥5  | Project to 2D, run an ear-clipping triangulator, optionally refine by edge-swap beautification. |

The two contexts share the 3D → 2D projection, the ear-clipping kernel and the
beautify kernel. They differ in how a quad's diagonal is chosen: the operator has
five policies (§6), and tessellation has the rules of §5. Both run the beautify
pass (§8) on an n-gon only when asked to.

This guide is *not* a parity reference for every consumer of the
triangulated output. It says nothing about GPU buffer layout, draw-batching,
multi-res or normal interpolation. It documents the **triangulation
algorithm**: given a face's loops in cycle order and a face normal, what
triples of vertex indices come out?

> Out of scope: hole handling for non-simple polygons (BMesh's faces don't
> have holes — multi-boundary regions are stitched at a higher level before
> reaching the triangulator), 2D-to-2D triangulation of arbitrary point
> clouds (the algorithm assumes a single boundary in cycle order), and the
> downstream surgery that the operator performs to install the new faces in
> the mesh. The latter is plain face-creation work and isn't
> triangulation-specific.

### 1.1 The forms of tessellation

| Form | Works on | Quad | Face of five or more corners |
|---|---|---|---|
| default | every face | flip check on the positions (§5.1) | ear clip (§7) |
| refreshing | every face | as default | as default |
| beauty | every face | the better-scored diagonal (§5.4) | ear clip, then beautify (§8) |
| single-face | one face | ear clip (§5.5) | ear clip |
| single-face, fixed quad | one face | always 0–2 (§5.5) | ear clip |

The refreshing form first recomputes and stores the normal of every face, triangles and
quads included ([`BMESH.md`](BMESH.md) §11.1). Vertex normals stay as they were. Then it does what the default form does. The
other forms leave the stored normals as they are. An implementation that triangulates one
face at a time gets the same result when the caller updates the face's normal first.

Each form writes triples of corners. A form that works on every face writes the triples of
one face after another, in the order in which the mesh iterates its faces. Within a face, the
order of the triples and the first corner of each are part of the result:

| Face | Triples |
|---|---|
| triangle | `(0, 1, 2)` from the face's first loop (§4) |
| quad, unless ear-clipped | §5.2 |
| ear-clipped quad | the kernel's output (§7.6); §5.5 gives it for a simple quad |
| larger face | the kernel's output (§7.6), as the beautify pass rewrites it in the beauty form (§8.4) |

---

## 2. Three-case dispatch

Every face entering either context is dispatched by vertex count.

```
                 corners in the face
                          │
          ┌───────────────┼───────────────┐
          │               │               │
         n=3             n=4             n≥5
          │               │               │
      fast path       quad path       ear-clip
         §4            §5 / §6           §7
```

The dispatch is the outer skeleton. Both render-time and operator
implementations contain it almost identically — they differ only in what
each leaf produces (a loop triple written into a side table vs. a new face
created in the mesh) and in which policy applies to the quad leaf.

A face with fewer than 3 vertices is not a valid face in the radial-edge
structure (see [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §3.4)
and the dispatch is not expected to handle it. Callers ensure `n >= 3`
before invoking either path.

Every path that projects (§3) reads the face's **stored** normal and does not check it
against the positions. The one exception is the operator's BEAUTY policy for quads, which
computes its own:

| Path | Normal it reads |
|---|---|
| triangle | none |
| quad: default, refreshing, fixed | none |
| quad: beauty form (§5.4) | stored |
| quad: single-face ear clip (§5.5) | stored |
| quad: operator (§6) | none; BEAUTY computes a fresh one (§8.6) |
| n-gon: every form, and the operator | stored |

A stale or zero stored normal therefore changes which triangles come out. An implementation
that computes a fresh normal here differs from BMesh on such a face. Take this convex
pentagon, counter-clockwise seen from above:

```text
corner    0        1        2        3          4
         (0, 0)   (4, 0)   (4, 1)   (2, 1.5)   (0, 1)
```

| Stored normal | Default form gives |
|---|---|
| up, as the face turns | `(4, 0, 1)`, `(1, 2, 3)`, `(1, 3, 4)` |
| down, or zero | `(4, 0, 1)`, `(2, 3, 4)`, `(1, 2, 4)` |

§7.5 explains the second row. To triangulate by the current positions, refresh the normal
first, as the refreshing form does (§1.1).

---

## 3. 3D → 2D projection

The ear-clipping algorithm (§7), the beautify pass (§8) and the scored quad
splits (§5.4, §8.6) operate on 2D positions. The flip checks of §5.1 and §6.3
work in 3D. BMesh produces the 2D positions by **projecting the polygon
onto the plane perpendicular to its normal**.

Given a unit face normal `n`, build a 3 × 3 frame `M` such that

- `M`'s third row is parallel to `n` (or, in the variant described below,
  *anti*-parallel),
- `M`'s first two rows form an orthonormal basis spanning the plane
  perpendicular to that direction,
- the frame is non-degenerate (not a left-handed frame).

Apply `M` to each 3D vertex position and **take only the first two
components**. The projection-to-2D is `(x, y, z) → (x', y')` where
`(x', y', z')` is `M @ (x, y, z)`.

The first two rows are the two axes that `face_frame(n)` returns
([`BMESH.md`](BMESH.md) §10.1.1). That section gives the steps that match BMesh's bits,
the branch near the `z` axis and the frame of a zero normal.

### 3.1 The negated variant

BMesh's triangulation paths use a **negated** form of the projection. The
third row of `M` is `-n` rather than `+n`, and the first two rows are
`face_frame(-n)`, so that `M` has positive determinant (a right-handed
frame). The net effect is a mirror reflection of the projection that the
non-negated form would produce.

The frame decides which way the 2D polygon turns. A face's cycle runs
counter-clockwise seen from the tip of its normal, so the negated frame
projects it to a clockwise polygon. BMesh passes the matching winding hint,
`+1`, to the ear-clipping kernel (§7.1), which then walks the polygon forward,
in cycle order. The triangles come out in the face's own winding.

A parity implementation must feed the kernel a clockwise polygon with hint
`+1`. The non-negated frame with its own matching hint, `-1`, gives a valid
triangulation, but every triangle faces against the normal and the diagonals
can differ, because the kernel walks the cycle backwards (§7.1).

Every form of tessellation (§1.1) uses the negated frame and hint `+1` for faces
of five or more corners, and so does the single-face form for a quad. In
triangulation, the non-negated frame appears only where a quad's two diagonals are
scored with the cost rule of §8.2: the beauty form builds it from the stored normal, and the
operator's BEAUTY policy from the fresh normal of §8.6. That rule compares the
signs of areas with each other and otherwise uses magnitudes, so mirroring the
quad does not change its result.

The same frame is used for every vertex of the face. Compute it once per face.

---

## 4. The triangle fast path

For `n == 3`, the face is already a triangle. Emit one tri:

```
loops_out[0] = face.first_loop
loops_out[1] = face.first_loop.next
loops_out[2] = face.first_loop.next.next
```

That is the entire algorithm. No projection, no helper structures.

The refreshing form of tessellation (§1.1) also recomputes and stores the normal of
a triangle. The operator path does not
hit this branch — its caller filters faces with `face.len > 3` before
invoking it (a triangle has nothing to triangulate).

---

## 5. The quad path — render-time variant

For `n == 4`, tessellation emits two triangles. §5.1 to §5.3 describe the default and
refreshing forms, which pick the diagonal with a single fast check. §5.4 describes the
beauty form and §5.5 the single-face form.

The default split is the **0–2 diagonal**: triangles `(0, 1, 2)` and
`(0, 2, 3)`, where the indices index into the four loops in cycle order.

```
        3 ─────── 2                  3 ─────── 2
        │         │                  │       ╱ │
        │         │      default     │     ╱   │
        │         │     ──────►      │   ╱     │
        │         │     (0-2)        │ ╱       │
        0 ─────── 1                  0 ─────── 1

                                  triangles:
                                  (0, 1, 2)
                                  (0, 2, 3)
```

The split uses the **1–3 diagonal** instead when 0–2 would give one of the two
triangles the opposite facing to the other. In a flat quad this happens when
corner 1 or corner 3 is concave, because the 0–2 diagonal then runs outside the
polygon. Take corners 0 to 3 at `(0, 0)`, `(2, 1)`, `(4, 0)` and `(2, 4)`:

```
          3                           3
         ╱ ╲                         ╱│╲
        ╱   ╲                       ╱ │ ╲
       ╱     ╲       split 1–3     ╱  │  ╲
      ╱   1   ╲      ─────────►   ╱   1   ╲
     ╱  ╱   ╲  ╲                 ╱  ╱   ╲  ╲
    0 ╱       ╲ 2               0 ╱       ╲ 2

                                  triangles:
                                  (0, 1, 3)
                                  (1, 2, 3)
```

Corner 1 is concave, and the segment from 0 to 2 passes below it, outside the
quad.

### 5.1 The fast flip check

The check looks at the 0–2 diagonal only. It does not test 1–3 or compare the two.
With `p0` to `p3` the positions of corners 0 to 3:

```text
to_1 = p1 - p0
to_2 = p2 - p0
to_3 = p3 - p0
normal_012 = to_1 × to_2      (normal of triangle 0-1-2, length twice its area)
normal_032 = to_3 × to_2      (normal of triangle 0-3-2, the reverse of 0-2-3)
flipped = (normal_012 · normal_032) > 0
```

`normal_032` is taken with the winding opposite to that of the triangle 0-2-3. When the two
triangles face the same way, the two vectors therefore point apart and the product
is negative. A positive product means that the triangles face opposite ways, and the split
moves to 1–3.

| Quad | `normal_012` (z) | `normal_032` (z) | Product | Split |
|---|---|---|---|---|
| unit square `(0,0) (1,0) (1,1) (0,1)` | 1 | -1 | -1 | 0–2 |
| the concave quad above | -4 | -16 | 64 | 1–3 |

The check does not read the stored face normal, so refreshing normals never changes
the split.

### 5.2 Output convention

A quad gives two triples, in this order and each from this first corner:

| Split | First triple | Second triple |
|---|---|---|
| 0–2 | `(0, 1, 2)` | `(0, 2, 3)` |
| 1–3 | `(0, 1, 3)` | `(1, 2, 3)` |

Both triples keep the winding of the quad. The order of the two, and the first corner
of each, are part of the result.

### 5.3 Ties

The check tests `> 0`, so a product of exactly zero keeps the 0–2 split. The product is zero
in two cases:

- One of the triangles 0-1-2 and 0-2-3 has no area, because its three corners lie on a line
  or two of them coincide.
- The quad is folded along 0–2 so that the two triangles are at a right angle.

A flat quad whose two triangles both have area is not a tie. The product is then four times
the product of the two areas, negative if the triangles face the same way and positive if
not.

### 5.4 The beauty form

The beauty form projects the four corners with `face_frame` of the stored normal, not
negated (§3.1). It then scores the two diagonals with the cost rule of §8.2, including the
guards of §8.3 without the lock. The extra tests of §6.3 and §8.6 do not apply here. Corners 0 to 3 are `v1` to `v4`, so 1–3 is the existing
diagonal and 0–2 the candidate:

```text
cost < 0   →  split 0–2
otherwise  →  split 1–3
```

The triples are those of §5.2. With the guards, the cases are:

| Diagonals usable in the projection | Split |
|---|---|
| both, 0–2 scores higher | 0–2 |
| both, 1–3 scores higher | 1–3 |
| both, equal scores | 1–3 |
| only 0–2 | 0–2 |
| only 1–3 | 1–3 |
| neither | 1–3 |

A diagonal is usable when its two triangles turn the same way and neither has a near-zero
area (§8.3). In a flat concave quad only the diagonal from the concave corner is usable.

Examples, with `z = 0` and the stored normal up to date:

| Quad | Default form | Beauty form |
|---|---|---|
| unit square `(0,0) (1,0) (1,1) (0,1)`: equal scores | 0–2 | 1–3 |
| `(-3,0) (0,-1) (3,0) (0,1)`: short across 1–3 | 0–2 | 1–3 |
| `(0,-1) (3,0) (0,1) (-3,0)`: short across 0–2 | 0–2 | 0–2 |
| `(0,0) (1,0) (2,0) (1,1)`: corner 1 on the line from 0 to 2 | 0–2 | 1–3 |
| `(0,0) (2,0) (0,1) (1,1)`: crosses itself, neither usable | 1–3 | 1–3 |

On the fourth quad the default form keeps 0–2, although one of its triangles has no area
(§5.3).

The stored normal decides which plane the quad is scored in. A zero normal gives the frame
that drops `z` ([`BMESH.md`](BMESH.md) §10.1.1). The quad `(0,-1,0) (0.5,0,3) (0,1,0)
(-0.5,0,-3)` is short across 0–2 and splits there with its own normal. With `z` dropped it
is short across 1–3, so a stored normal of zero or along `z` splits it on 1–3. If the stored
normal shows the quad edge-on, neither diagonal is usable and it splits on 1–3.

The operator's BEAUTY policy (§6.3) also splits on 1–3 when the scores are equal, but on
0–2 when both diagonals flip. It reads no stored normal (§8.6).

### 5.5 The single-face form

The single-face form has an option that fixes the split of a quad.

**With the option**, a quad always splits on 0–2, as in §5.2. Nothing is checked, so a quad
that is concave at corner 1 or 3 gets triangles that overlap.

**Without it**, a quad goes through the ear-clipping path of a larger face: the negated
projection along the stored normal (§3.1), then the kernel (§7). A flat quad that does not
cross itself, has no straight corner and has its own normal stored gives:

| Quad | Triples |
|---|---|
| convex, or concave at 1 or 3 | `(3, 0, 1)`, `(1, 2, 3)` |
| concave at 0 or 2 | `(0, 1, 2)`, `(0, 2, 3)` |

A convex quad is cut along 1–3, where the default form cuts it along 0–2. For a cut along
1–3 the first triple starts at corner 3, not at corner 0 as in §5.2.

With a stored normal that is zero or points the wrong way, the kernel can take a concave
corner for a convex one (§7.5). The quad `(0,0) (1,0.5) (2,0) (1,1)`, counter-clockwise and
concave at 1, then gives `(0, 1, 2)` and `(0, 2, 3)`, which overlap.

The option changes nothing for a triangle or a face of five or more corners.

---

## 6. The quad path — operator variant

The destructive (operator) path supports the same quad case as
render-time but with a five-way policy enum picked by the user. Four
of the five policies are geometric heuristics; the fifth (BEAUTY) tests
both diagonals for a flip, where §5.1 tests only 0–2, then compares their
cost (§6.3).

### 6.1 The five policies

Let the quad's loops in cycle order be `(l0, l1, l2, l3)` with verts
`(v0, v1, v2, v3)`. The two possible diagonals are 0–2 (split through
verts `v0, v2`) and 1–3 (split through verts `v1, v3`).

| Policy | Choice |
|---|---|
| **FIXED**     | Always split on diagonal 0–2. |
| **ALTERNATE** | Always split on diagonal 1–3. |
| **SHORTEDGE** | Split on the *shorter* diagonal (compare squared lengths). |
| **LONGEDGE**  | Split on the *longer* diagonal. |
| **BEAUTY**    | Flip-aware: pick whichever diagonal does not produce a flipped triangle; if both are valid, pick the one the rotate-beautify cost function prefers; if both flip, split on 0–2 (§6.3). |

FIXED and ALTERNATE are "user knows best" choices for code that wants
deterministic patterning across a mesh (e.g. modelling roof tiles).
SHORTEDGE and LONGEDGE are simple geometric heuristics — SHORTEDGE
tends to produce triangles closer to equilateral on roughly-planar
quads; LONGEDGE is the opposite. BEAUTY is the only policy that
inspects the quad's *shape* in 3D and is the only one that's safe by
default for unknown input.

### 6.2 SHORTEDGE and LONGEDGE

Diagonal selection is a single comparison of squared distances:

```
d_02_sq = |v2 - v0|²        (length² of diagonal 0-2)
d_13_sq = |v3 - v1|²        (length² of diagonal 1-3)

if SHORTEDGE: split on 0-2 iff d_13_sq >  d_02_sq   (else 1-3)
if LONGEDGE:  split on 0-2 iff d_13_sq <  d_02_sq   (else 1-3)
```

The comparisons are strict — equality drops through to the `else` branch
in both methods, so **ties go to the 1–3 diagonal**. Phrased equivalently
in `use_13` form (handy for an implementation):

```
if SHORTEDGE: use_13 iff d_13_sq <= d_02_sq
if LONGEDGE:  use_13 iff d_13_sq >= d_02_sq
```

The tie behaviour is deliberate: for a perfect rectangle (where the two
diagonals are equal), BMesh consistently splits along 1–3 regardless of
which length-comparing method was requested. A parity implementation must
match the same sense — flipping it changes the topology on every
equal-diagonal quad.

### 6.3 BEAUTY

The BEAUTY policy is the only one that examines whether either
diagonal would produce a flipped triangle. The check is broader than
the fast render-time check — it scores **both** diagonals at once:

```
flip_flag = is_quad_flip(v0, v1, v2, v3)
            // bit 0 set if 0-2 diagonal flips
            // bit 1 set if 1-3 diagonal flips
```

The decision tree:

- If bit 1 is set (1–3 flips), split on 0–2. Done. This includes a quad where
  both diagonals flip.
- Else if bit 0 is set (0–2 flips), split on 1–3. Done.
- Else neither flips — both diagonals produce valid (non-flipped)
  triangulations. Pick the one with lower **rotate-beautify cost**
  (see §8 — the cost computed by the same edge-swap scoring rule that
  the n-gon beautify pass uses for its diagonal swaps, but inlined here
  in 3D).

The cost-comparison sense matches §8.2: the inline rule is fed the
quad in `(v1, v2, v3, v4) = (v1, v2, v3, v0)` order with the "current"
diagonal `v2-v4` taken as the 0–2 split. A strictly positive return
value keeps 0–2; zero or negative goes to 1–3. The strict-`> 0` test
makes the tie-break deterministic: a quad whose two diagonals score
identically (e.g. a perfect rectangle) always splits on 1–3.

The flip-flag test for each diagonal is two cross-products and a dot
product per diagonal — geometrically, it checks whether the two
halves' normals point the same way as each other. Different from the
render-time fast check: this one computes the cross products of *every
adjacent pair of edges*, and checks both diagonals symmetrically.

### 6.4 Output convention

The operator produces actual BMesh faces, not output-slot triples. The
loop-pair `(l_v1, l_v2)` ends up holding the diagonal endpoints; the
two new triangles are `(l_v1, l_v1.next, l_v2)` and `(l_v1, l_v2, l_v2.next)`,
made in that order, each with `l_v1` as its first corner. For the 1–3 diagonal of the
cycle `0 1 2 3` they are `1 2 3` and `1 3 0`. The exact rotation of the
quad's starting loop matters: after diagonal selection the operator
sets up four loops `(l_v1, l_v1.next, l_v2, l_v2.next)` in a fixed
arrangement, and the per-diagonal choice between 0–2 and 1–3 amounts
to choosing whether `l_v1` is the original first loop or its successor.

---

## 7. The n-gon ear-clipping path

For `n >= 5`, and for a quad in the single-face form (§5.5), BMesh runs an **ear-clipping** triangulator
on the 2D projection from §3. Ear-clipping is Meisters' classic
algorithm with several practical refinements; this section describes the
specific shape BMesh uses.

### 7.1 Inputs and outputs

The kernel takes:

- a buffer of 2D coordinates, one per polygon vertex, in cycle order;
- a winding hint: `+1` for a clockwise polygon, `-1` for a counter-clockwise
  one, `0` to have the kernel compute it;
- a destination buffer for `n - 2` index triples.

The triples it writes are **indices into the input coordinate array**.
The caller, having stored a parallel `BMLoop *` array indexed the same
way as the coords, can then look up each tri's three loops directly.

Clockwise and counter-clockwise here, and through §7, are as seen in a 2D frame
with `x` to the right and `y` up.

The hint selects the order in which the kernel walks the coordinates:

| Hint | Input polygon | Coordinate at list position `i` | Walk |
|---|---|---|---|
| `+1` | clockwise | `i` | cycle order |
| `-1` | counter-clockwise | `n - 1 - i` | reverse cycle order |

With the right hint the walk always runs clockwise, which is the direction the
corner test of §7.2 expects. The kernel does not check the hint. A wrong one
makes the walk counter-clockwise, and every convex corner then tests reflex and
every reflex corner convex. A convex polygon still gets a valid
triangulation from the fallback of §7.5; a concave one can get overlapping
triangles that leave its outline.

For hint `0` the kernel sums over every consecutive pair `(a, b)` of the
polygon, including the closing pair from the last vertex to the first:

```
sum = Σ (a.x - b.x) * (a.y + b.y)

hint = +1   if sum <= 0
hint = -1   if sum >  0
```

The sum is twice the signed area: positive for a counter-clockwise polygon,
negative for a clockwise one. A zero sum counts as clockwise, so a polygon with
no area is walked in cycle order.

BMesh never passes `0`. Its render-time and operator paths all pass `+1`
with the negated projection (§3.1). Hint `0` serves callers elsewhere in
Blender whose 2D polygons can turn either way.

The two walks can choose different ears. They start at opposite ends of the
coordinate buffer and advance in opposite directions, and §7.4 makes the choice
of ear depend on both. On a convex quad, hint `+1` clips vertex 0 first and
leaves the diagonal 1–3. The same quad mirrored and passed with hint `-1` clips
vertex 3 first and leaves the diagonal 0–2. The two walks are sure to give the
same set of triangles only when the polygon has a single valid triangulation,
as a triangle does.

**Worked example.** Take the L-shaped polygon with vertices 0 to 5 at `(0,0)`,
`(2,0)`, `(2,1)`, `(1,1)`, `(1,2)`, `(0,2)`:

[![The input runs counter-clockwise from 0 around the L. With hint −1 the walk starts at 5 and runs clockwise. It turns left only at 3, between 4 and 2.](assets/illustrations/polygon-l-walk-light.webp)](assets/illustrations/polygon-l-walk-light.webp)

*With hint `-1`, the kernel reads the coordinates in reverse order and leaves the polygon unchanged.*

<details markdown>
<summary>Text diagram</summary>

```
  5 ─── 4
  │     │
  │     3 ─── 2
  │           │
  0 ───────── 1
```

</details>

| Pair | `(a.x - b.x) * (a.y + b.y)` |
|---|---|
| 0 → 1 | `-2 * 0 = 0` |
| 1 → 2 | `0 * 1 = 0` |
| 2 → 3 | `1 * 2 = 2` |
| 3 → 4 | `0 * 3 = 0` |
| 4 → 5 | `1 * 4 = 4` |
| 5 → 0 | `0 * 2 = 0` |

The sum is 6, twice the area of 3, so the polygon is counter-clockwise. The
hint is `-1` and the walk visits 5, 4, 3, 2, 1, 0. In that order vertex 3 has
previous vertex 4 and next vertex 2. The corner `(1,2)`, `(1,1)`, `(2,1)` turns
counter-clockwise, so vertex 3 is reflex. The other five corners turn clockwise
and are convex.

### 7.2 The ear-clip loop

Conceptually the algorithm maintains a **circular doubly-linked list**
of polygon vertices, initially containing all `n`, and in each step:

1. Find an **ear**: a vertex `v[i]`, with `i` its position in the walk of
   §7.1, whose corner turns clockwise in walk order *and* whose triangle
   `(v[i-1], v[i], v[i+1])` contains no other polygon vertex.
2. Emit the coordinate indices of `v[i-1]`, `v[i]` and `v[i+1]`, in that
   order.
3. Remove `v[i]` from the linked list. Its neighbours are now
   adjacent to each other.

Repeat until 3 vertices remain. Emit a final triple for those 3 and
stop. Total triples emitted: `n - 2`.

The convexity test classifies each vertex as `CONVEX`, `TANGENTIAL`
(degenerate / collinear), or `CONCAVE` (reflex). It uses the **signed
2D area** of the corner triangle, taken as positive when the triangle is
clockwise:

```
sign(area2d_signed(v[i-1], v[i], v[i+1]))
   > 0  → CONVEX
   = 0  → TANGENTIAL
   < 0  → CONCAVE
```

This is the opposite sign to the usual counter-clockwise-positive area, and to
the sum of §7.1. In coordinates, for a corner `(a, b, c)`:

```
area2d_signed(a, b, c) = ((b.x - c.x) * (a.y - c.y) - (a.x - c.x) * (b.y - c.y)) / 2
```

Only the sign matters, so the halving can be dropped. At vertex 3 of the §7.1
example the corner `(1,2)`, `(1,1)`, `(2,1)` gives `-1/2`: `CONCAVE`. All of it is
`f32`. The inclusion test of §7.3 asks for the same sign but computes it in another
form. The two round differently, so neither can replace the other.

A reflex vertex is not an ear, because its corner triangle lies outside the
polygon at that corner; only the last-resort pick of §7.5 clips one. A
tangential vertex is a borderline case, since its triangle has zero area, and
is treated specially below.

### 7.3 The point-in-triangle test

A vertex of the accepted class (§7.4) is still not an ear if another polygon vertex
blocks it. The vertices that can block are those classed `TANGENTIAL` or `CONCAVE`.
While at least one is left, each candidate is tested as follows. Once none is left, the
search accepts the vertex it starts from without any test, so a convex polygon is never
tested.

**The inclusion test.** Let `(a, b, c)` be the candidate and the vertices after and
before it in the walk. A point `v` blocks the candidate if it is not one of the three and
is on the inner side of all three sides `a → b`, `b → c` and `c → a`, or on their lines:

```rust
fn is_on_inner_side(from: Vec2, to: Vec2, v: Vec2) -> bool {
    let side = to - from;
    let offset = side.x * from.y - from.x * side.y;
    side.y * v.x - side.x * v.y + offset >= 0.0
}
```

All of it is `f32`, without fused multiply-add. When the triangle has area, only points
inside it or on its outline pass, up to rounding. When it has none and lies along an axis,
all three values are exactly 0 for every point on its line, and points beyond the
triangle's ends pass too. On a slanted line the values are 0 or close to it, and rounding
decides which points pass.

BMesh does not test every point, however. It looks them up in a 2D search tree (a kd-tree)
and misses some of those outside the triangle. Which ones depends on the rules below, so a
face that projects to a line needs all of them. A plain loop over the non-convex vertices
gives the same triangles only when every candidate has area.

**Building the tree.** The tree is built once, before the first clip, from the
non-convex vertices in walk order. If there are none it is not built. To build a subtree
from a list of points on an axis, starting with `x`:

1. Reorder the list with `select_middle` below, by the coordinate on the axis.
2. The point at position `len / 2` (rounded down) is the node.
3. The points before it form the low subtree and those after it the high subtree, both
   on the other axis. An empty list gives no subtree.

```rust
/// Puts the point that belongs at `len / 2` there. `key` is the coordinate on the axis.
fn select_middle(points: &mut [Point], key: impl Fn(Point) -> f32) {
    let middle = points.len() / 2;
    let (mut first, mut last) = (0, points.len() - 1);
    while first < last {
        let pivot = key(points[last]);
        let (mut left, mut right) = (first, last - 1);
        loop {
            while key(points[left]) < pivot { left += 1; }
            while right > first && key(points[right]) > pivot { right -= 1; }
            if left >= right { break; }
            points.swap(left, right);
            left += 1;
            right -= 1;
        }
        points.swap(left, last); // the pivot is now in its place
        if left == middle { return; }
        if left > middle { last = left - 1; } else { first = left + 1; }
    }
}
```

The selection is part of the rule because it places points with equal coordinates. On a
face that projects to a line along `x`, every `y` is equal. A sort instead of this
selection gives other triangles on many such faces.

**Searching the tree.** Start at the root, with the bounding box of the candidate's
triangle. At each node:

1. If the node's point has not been removed, apply the inclusion test to it. The box is
   not checked here. If the point blocks, the search ends with it.
2. Let `s` be the point's coordinate on the node's axis. The low subtree is searched if
   `s >= min` and the high one if `s <= max`, where `min` and `max` are the box's limits
   on that axis.
3. The high subtree goes first if the triangle's centre is above `s` on that axis, and
   otherwise the low one. The centre is `(a + b + c) * (1.0 / 3.0)` in `f32`.

**Removing a point.** A point leaves the tree when its vertex is clipped, by whichever
rule of §7.4 or §7.5, and when its vertex is reclassified as `CONVEX` after a clip. The
tree is not rebuilt:

1. Mark the node as removed.
2. If the node is the root or has two subtrees, stop. It stays, and still directs the
   search by its coordinate.
3. Otherwise attach its one subtree, if any, to its parent in its place.
4. If the parent is itself marked as removed, repeat from step 2 for the parent.

**The remembered point.** Each vertex remembers the last point that a search found to
block it. When the vertex is a candidate again, that point is tested first if it is
still in the tree, and the vertex is rejected if it blocks. If it does not, the tree is
searched and a new hit replaces it. A remembered point can block a vertex that the
search alone would accept, because a node is reached by other ways after removals or for
another triangle. The order in step 3 of the search matters only for this: it decides
which point is found first.

**Worked example.** An upright hexagon with a zero stored normal is projected by dropping
`z`:

| Vertex | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| Position | `(2,0,0)` | `(3,0,1)` | `(2,0,2)` | `(1,0,2)` | `(0,0,1)` | `(1,0,0)` |
| Projection | `(2,0)` | `(3,0)` | `(2,0)` | `(1,0)` | `(0,0)` | `(1,0)` |

Every corner is tangential, so all six points go into the tree. Its shape is:

```
             0  (x = 2)
           /   \
     low  5     2  high     (axis y, all 0)
         / \   /
        3   4 1
```

Every candidate is blocked at first, and the fallback of §7.5 clips vertex 0. Node 0 has
two subtrees and stays. The next search visits 3, 2, 1, 5 and 4. The first four are
blocked by a point within their own range. For vertex 4 the triangle runs from `x = 0` to
`x = 1`. The root's `x = 2` is above that, so the high subtree is skipped, and with it
the points 1 and 2, which would pass the inclusion test. The low subtree holds only the
triangle's own corners. Vertex 4 is therefore an ear, and the result is `{0, 1, 5}`,
`{3, 4, 5}`, `{1, 2, 5}` and `{2, 3, 5}`. If all points were tested, vertex 4 would be
blocked too and the fallback would clip vertex 3.

### 7.4 Ear-tip selection order

A naive ear-clipping algorithm restarts the ear search at the first remaining
list position after every clip. On a convex polygon every vertex is an ear, so
each clip takes that first vertex and every triangle shares the last list
position, `v[n-1]`: coordinate `n - 1` under hint `+1`, coordinate `0` under
hint `-1`. The result is a **fan triangulation**. It is valid, but on a polygon
with many corners most of its triangles are thin.

BMesh deliberately avoids this with two refinements:

- **Advance the search start.** The first search starts at list position 0 and
  sweeps forward (next-ward). After each clip, the next search starts at the
  clipped ear's next-but-one neighbour in the sweep direction: `v[i+2]` when
  sweeping forward, `v[i-2]` when sweeping in reverse, counted in the list as it
  was before the clip. Skipping the adjacent vertex spreads the ears around the
  polygon instead of chaining them off a single vertex.

- **Reverse at a non-convex start.** After a clip, the kernel recomputes the
  class of each of the ear's two neighbours that is not already `CONVEX`; a
  `CONVEX` neighbour keeps its class. It then looks at the start vertex chosen
  above. If that vertex is `CONVEX`, the search starts there and the direction
  stays the same. If it is `TANGENTIAL` or `CONCAVE`, the start moves one step
  further in the current direction and the direction then reverses for the next
  search.

In the L of §7.1, whose walk is 5, 4, 3, 2, 1, 0, the first clip takes vertex 5.
The next-but-one vertex is 3, which is reflex, so the start moves on to vertex 2
and the sweep reverses. Vertex 2 is the second ear.

These refinements only affect *which* ear gets clipped when multiple
ears are simultaneously valid. The set of legal triangulations is
unchanged; the specific output triangle list is not. Parity requires
matching these refinements — without them the same input produces a
different valid triangulation.

The ear search itself is a **two-pass** linear scan:

- Pass 1: accept only *strictly convex* ear candidates (the common
  case).
- Pass 2: if no strictly convex ear was found, accept tangential
  (zero-area) candidates as well — necessary for nearly-degenerate
  polygons where every remaining "ear" lies on the same line.

### 7.5 Degenerate fallbacks

Both passes can end without an ear: every remaining vertex is reflex or blocked. This
happens on polygons that cross themselves, on faces that project to a line, and on faces
whose projection turns the wrong way. The fallback then scans once more:

1. Start at the vertex where the failed search started, and go forward in walk order. The
   scan goes forward even when the sweep of §7.4 is reversed.
2. Clip the first vertex that is not `CONCAVE`, although its inclusion test failed or its
   class was not accepted.
3. If every vertex is `CONCAVE`, clip the start vertex.

The clipped triangle can overlap another part of the polygon. The kernel still ends with
`n - 2` triples, and every input vertex is in the output.

This fallback is BMesh's stated policy for self-intersecting input:
the resulting triangles will overlap, no attempt is made to detect or
fix the intersection. Self-intersections must be resolved upstream
(e.g. by the Boolean operator) before triangulation; the polygon
triangulator's contract is *every input vertex used, exactly `n - 2`
triples emitted*, not *no overlap*.

**A zero stored normal reaches this fallback on ordinary faces.** The n-gon
path projects along the stored normal without recomputing it (§2). Negating a
zero vector gives a zero vector, so the §3.1 negated frame of a zero normal is
the zero-normal frame of [`BMESH.md`](BMESH.md) §10.1.1: it drops `z` and does
not mirror. What happens next depends on how the face winds seen from `+z`:

- A planar face whose true normal has a negative `z` component projects
  clockwise, as the `+1` hint expects, and the ear-clip yields the triangles
  its true normal gives. §8 beautify scores area against perimeter, so its
  swaps match the true-normal result only for a face lying in `xy`.
- A face whose true normal has a positive `z` component projects
  counter-clockwise, against the hint. Every convex corner then classifies
  `CONCAVE` and every reflex corner `CONVEX`. On a convex face neither scan of
  §7.4 accepts an ear, so every clip comes from the last-resort pick above.
  That pick is the vertex the search started from, because the scan walks the
  whole remaining cycle back to it. The kernel still emits `n - 2` triples in
  the face's winding, and on a convex face the triangles are valid, but the
  diagonals generally differ from the true-normal result; §8 beautify then
  starts from that different set. On a concave face the misclassified reflex
  corners can be clipped as ears, so triangles can overlap.
- A face whose plane contains the `z` axis projects to a segment. Every corner
  is tangential and the pass-2 and fallback picks clip it.

A quad reaches this path only in the single-face form (§5.5). The beauty form also reads the
stored normal of a quad, to score its diagonals (§5.4). The other quad splits read no stored
normal (§2).

### 7.6 Output winding

Each clipped ear is written as `(prev_index, ear_index, next_index)`, its
neighbours taken in walk order at the moment of clipping. The last three
vertices are written in walk order too, starting from the first list position
not yet clipped. The kernel never reorders a triple to suit the input, so on a
simple polygon with the right hint every triangle with area is clockwise in
2D, whichever way the input turned:

| Input polygon | Hint | Walk | Triangles in 2D | Against the input cycle |
|---|---|---|---|---|
| clockwise | `+1`, or `0` | cycle order | clockwise | same winding |
| counter-clockwise | `-1`, or `0` | reversed | clockwise | opposite winding |

The L of §7.1 takes the second row. Its walk is 5, 4, 3, 2, 1, 0, and the kernel
writes `(0, 5, 4)`, `(3, 2, 1)`, `(0, 4, 3)` and `(3, 1, 0)`. All four are
clockwise. Their areas are 1, 1/2, 1/2 and 1, which sum to the L's area of 3,
and none covers the notch.

A 3-vertex polygon skips the ear search and the corner test, but not the choice
of walk. It gives `(0, 1, 2)` for hint `+1` and `(2, 1, 0)` for hint `-1`. For
hint `0` it gives `(2, 1, 0)` when counter-clockwise, and `(0, 1, 2)` when
clockwise or without area. BMesh's own 3-corner faces take the fast path of §4
and never reach the kernel.

A BMesh face with a correct stored normal is always in the first row (§7.5
covers a zero normal). The negated projection makes the polygon clockwise, and
clockwise in that frame is counter-clockwise about the face normal, so the
triangles face the way the face does. A caller that passes a counter-clockwise
polygon, by hint or by detection, must reverse each triple to get the input's
winding back.

A parity implementation must reproduce this ordering convention.
Re-ordering the triple per emit (e.g. `(ear, prev, next)`) preserves
the triangle's set membership but inverts its winding — observable
through the operator's downstream normal recompute and through any
A/B test that checks per-vertex order within a triple.

### 7.7 Complexity

A convex polygon takes `O(n)`, because no vertex is tested for inclusion. Any other polygon
builds the search tree of §7.3, that is, one with at least one `TANGENTIAL` or `CONCAVE`
vertex. The tree shortens each inclusion test from `O(n)` to about `O(log n)` on ordinary
faces. It is not only an optimisation: when a candidate has no area, the tree decides which
points are tested and so affects the result.

---

## 8. Beautify refinement

The output of §7 is a *valid* triangulation but is not necessarily
optimal in any aesthetic sense. The ear-clipping order can produce
long, thin slivers even on well-behaved polygons. Beautify is an
optional post-pass that **swaps internal diagonals** to improve a
shape metric, applied iteratively until no swap improves the score. On a
face that is almost a line it may never end (§8.4).

The pass takes the triangle list from §7 and the same 2D projection
coordinates, and modifies the triangle list in place.

### 8.1 The swap operation

A beautify swap considers a pair of triangles that share an internal
edge and replaces it with the other diagonal of their quadrilateral
union:

```
        v2                          v2
       ╱│╲                         ╱  ╲
      ╱ │ ╲                       ╱    ╲
     ╱  │  ╲         swap        ╱      ╲
   v3   │   v1    ──────────►  v3────────v1
     ╲  │  ╱       diagonal      ╲      ╱
      ╲ │ ╱                       ╲    ╱
       ╲│╱                         ╲  ╱
        v4                          v4

    triangles before:           triangles after:
    (v2, v3, v4)                (v1, v2, v3)
    (v2, v4, v1)                (v1, v3, v4)
```

The four-vertex region is the union of two triangles sharing edge
`v2—v4`. Swapping replaces both triangles with two new triangles that
share edge `v1—v3` (the other diagonal of the quadrilateral). Only
internal (shared-by-two-triangles) edges are candidates — boundary
edges of the polygon are never swapped.

### 8.2 The scoring rule

The cost function compares the existing diagonal `v2—v4` with the
candidate diagonal `v1—v3` and returns a number that is **negative if
the swap improves the triangulation**.

For each diagonal, sum two per-triangle quantities — area over
perimeter — and compare:

```
fac_13 = |area(v1,v2,v3)| / (|v1-v2| + |v2-v3| + |v1-v3|)
       + |area(v1,v3,v4)| / (|v3-v4| + |v4-v1| + |v1-v3|)

fac_24 = |area(v2,v3,v4)| / (|v2-v3| + |v3-v4| + |v2-v4|)
       + |area(v2,v4,v1)| / (|v4-v1| + |v1-v2| + |v2-v4|)

cost = fac_24 - fac_13
```

(Where `area` is signed 2D triangle area times 2 — the kernel doesn't
need to halve it, since only ratios matter.) Negative cost ⇒ swapping
to the 1–3 diagonal improves the score; positive ⇒ the existing 2–4
diagonal is better.

Each internal edge is scored from one of its two half-edges (§8.4), which names the
vertices:

| Vertex | Position |
|---|---|
| `v2` | start of the scored half-edge |
| `v1` | third corner of the scored half-edge's triangle |
| `v4` | start of the partner half-edge |
| `v3` | third corner of the partner's triangle |

The rounding decides which costs are equal, so it is part of the rule. All of the
arithmetic is single precision, without fused multiply-add. Take the vertices in the
order written above, and add from left to right. The doubled area has the form given in
[`operators/BEAUTIFY_FILL.md`](operators/BEAUTIFY_FILL.md) §4.2, "Arithmetic". A
perimeter adds the two sides of the quad first and the diagonal last, as there.
Scoring the same edge from its other half-edge can round to another cost.

This is the **area-over-perimeter** metric: a triangle scores higher
when it's closer to equilateral (a square has a higher area/perimeter
ratio than an elongated rectangle of equal area). Maximising the sum
of `area / perimeter` over both triangles in a swap pair favours fat
triangles over slivers. It is **not** a Delaunay / circumcircle
criterion — BMesh deliberately chose a simpler metric that's cheaper
to compute per swap and produces visually similar results on
typical mesh inputs.

### 8.3 Degeneracy guards

These tests run before the scoring, in this order, and the first that applies returns.
The candidate pair is `(v1, v2, v3)` and `(v1, v3, v4)`, on the diagonal `v1—v3`. The
current pair is `(v2, v3, v4)` and `(v2, v4, v1)`, on the diagonal `v2—v4`.

1. The candidate pair's areas have opposite signs: return `+FLT_MAX` ("never swap").
2. Either candidate area is near zero: return `+FLT_MAX`.
3. The current pair's areas have opposite signs: return `-FLT_MAX` ("always swap"), or
   `+FLT_MAX` if `lock_degenerate` is set.
4. Either current area is near zero: return `-FLT_MAX`, with or without the lock.

The areas are the doubled, signed areas of §8.2 in `f32`. In the sign tests an area of
exactly 0 counts as positive, so it agrees with a positive area and not with a negative
one. An area is near zero when its magnitude is `1e-12` or less.

Only the `beautify_fill` operator sets `lock_degenerate`
([`operators/BEAUTIFY_FILL.md`](operators/BEAUTIFY_FILL.md) §4.2). It projects each pair
of triangles into a plane of its own, so repeated swaps out of a flipped state could turn
faces over. Triangulation never sets it: not in the n-gon pass, not for the quads of
the beauty form (§5.4), and not for the operator's BEAUTY quads (§8.6).

### 8.4 The iterative pass

The pass is a **priority-queue-driven greedy rotate**:

1. Build a half-edge structure over the triangle list. Each triangle
   contributes three half-edges, numbered `3 * triangle + corner`, each
   starting at its corner. Pair them across shared edges; only
   *internal* edges get a paired half-edge (boundary edges of the
   original polygon do not).
2. Score every internal edge by the cost function in §8.2. Insert
   into a min-heap keyed by cost. Negative-cost edges (which would
   improve the triangulation) go in the heap; positive-cost ones are
   skipped.
3. Repeat: pop the cheapest (most negative) edge from the heap, swap it, and
   re-score the four outer sides of the two new triangles, leaving out the
   polygon's own boundary edges.
4. Stop when the heap is empty. Read the triangle list back out of
   the half-edge structure.

**Equal costs.** Edges with the same cost are common. On a regular polygon many
scores are equal in the arithmetic of §8.2, and others differ only in the last digit.
On a concave face whose projection turns the wrong way (§7.5), or on one whose
projection crosses itself, triangles can overlap. An edge between two that do costs
`-FLT_MAX` unless its swap is refused (§8.3). The order in which equal costs are swapped
decides the result, and it follows from the heap:

- The heap is the array min-heap of
  [`operators/DISSOLVE_LIMIT.md`](operators/DISSOLVE_LIMIT.md) §5.5.3, with its rules
  for equal costs. The cheapest entry is taken with that section's `pop`.
- An entry holds the half-edge that its edge was last scored from. The swap starts from
  that half-edge.
- The first scoring goes through the half-edges in number order and inserts an edge at
  the second of its two half-edges.
- After a swap, re-score the two outer sides of the popped half-edge's new triangle, and
  then the two of its partner's. In each triangle, start with the side that follows the
  swapped edge. Each side is scored from its half-edge in that triangle.
- A re-scored edge stays in the heap or enters it only if its cost is below
  `-1e-6 * max(area, 1)`, where `area` is the sum of the magnitudes of the four doubled
  areas of §8.3, divided by 8. An edge already in the heap is updated in place, and its
  entry takes the half-edge just scored, even if the cost is the same and the entry does
  not move. A new edge is inserted. Any other edge is removed if it is in the heap. The
  first scoring uses no such threshold: it inserts every cost below zero.

**The order of the triangles.** The swap reuses the six half-edges of its two
triangles. With `e` the swapped half-edge, `r` its partner, and `next` and `prev` taken
before the swap, the new triangles are the cycles `e, prev(e), next(r)` and
`r, prev(r), next(e)`. `e` now starts where `prev(r)` starts and `r` where `prev(e)`
starts; the other four keep their start. To read the list back, go through the
half-edges in number order. Each one whose triangle has not been read gives the next
triangle, with that half-edge's start as its first corner.

**The pass may not end.** In exact arithmetic it would. A swap out of a flipped pair lowers
the sum of the areas' magnitudes, one out of a flat triangle lowers the number of flat
triangles, and any other swap raises the total score. In `f32` this fails when the areas are
themselves rounding noise, that is, when the projected face is almost a line and its
coordinates are large compared with its width. The same triangle then gets another area,
and even another sign, when its corners are taken in another order. The swaps can lead back
to an earlier set of diagonals and repeat from there. The threshold on re-scored edges only
stops swaps whose gain is below it.

For example, this pentagon with a zero stored normal projects to `(x, y)`:

| Corner | Position |
|---|---|
| 0 | `(238.02394, -449.07098, 958.9005)` |
| 1 | `(-263.75116, 497.6097, 581.6763)` |
| 2 | `(-476.9795, 899.8997, -498.39932)` |
| 3 | `(48.96811, -92.38639, -737.0118)` |
| 4 | `(182.6142, -344.5315, -68.231445)` |

The doubled areas are at most about 0.06, with coordinates up to 900. Five swaps with costs
between `-2.4e-6` and `-1.2e-5` lead back to the first diagonals, without end. In other cases
some or all of the repeated swaps cost `-FLT_MAX`. A face can also be this thin about its own normal, so a
stored normal that fits does not rule it out.

BMesh does not return from such a face, so there is no result to match. An implementation
should stop after a number of swaps that no finishing run reaches, and keep the triangles it
has then. On random faces of 5 to 256 corners the longest finishing run took 992 swaps, on a
face of 256 corners. A limit of `10 * n * n` for `n` corners is far above that.

### 8.5 When beautify runs

- Of the forms of tessellation (§1.1), only the beauty form uses it. An n-gon gets §7
  followed by §8. A quad gets one comparison with the same cost function, in the plane of the
  stored normal (§5.4).
- The triangulate operator threads beautify through its `ngon_method`
  parameter. `EAR_CLIP` runs §7 only; `BEAUTY` runs §7 followed by §8.
- The operator's quad BEAUTY policy (§6.3) runs an *inlined 3D* version of
  the same cost function on the single candidate swap — there's no
  iterative heap, no half-edge structure, just one direct comparison
  between the two possible diagonals.

The quad checks and the n-gon beautify pass implement the
same scoring rule. A parity implementation can share one cost
function between them.

### 8.6 Projection normal for the inlined 3D cost

The inlined 3D cost in §8.5 needs a 2D projection (since the cost
rule in §8.2 is defined on 2D coordinates). Rather than reusing the
face's cached normal, the inlined path computes a fresh normal from
the **two corner triangles adjacent to the current diagonal under
evaluation** — summing their cross products and normalising. The four quad
vertices are projected with `face_frame` of that normal
([`BMESH.md`](BMESH.md) §10.1.1), not negated as in §3.1.

Using a freshly-computed normal makes the cost evaluation
**independent of the face-normal cache state**: the same quad scores
the same regardless of whether normals have been refreshed
beforehand. The two-triangle sum is also a reasonable approximation
of the quad's average normal even when the quad is non-planar — the
projection picks a stable in-plane frame for the cost comparison.

The path returns `+FLT_MAX` ("never swap") before it scores anything in these cases:

- The sum of the two cross products is zero, so there is no normal to project along.
- The signed 2D areas of the two current-diagonal corner triangles, each divided by the
  length of the un-normalised sum, have opposite signs. The quad is already flipped in
  2D.
- Both of those signs are 0.

A quotient from `-1e-5` to `1e-5` counts as 0. Because of the division, the test does not
depend on the quad's scale. If only one sign is 0, the path goes on to the guards of §8.3, without the lock.
[`operators/BEAUTIFY_FILL.md`](operators/BEAUTIFY_FILL.md) §4.2 gives the arithmetic.

---

## 9. Edge cases and degeneracies

### 9.1 Near-zero face normal

The 2D projection (§3) requires a non-zero face normal. If the cached
normal is near-zero (a face that's geometrically degenerate — three
or more collinear points and zero area), the projection is still
well-defined but the resulting 2D polygon will be near-collinear in
some direction. Ear-clipping degrades gracefully: pass 1 finds no
strictly-convex ears, pass 2 accepts tangential ones, and if even
that fails the fallback in §7.5 returns a valid (but
geometrically-overlapping) triangulation.

The render-time path includes an assertion in debug builds that the
face normal is valid (non-zero, unit-length) before dispatching. The
operator path the same. Production builds proceed regardless. A
parity implementation should accept zero-normal input and not panic
— the user is allowed to triangulate broken meshes.

### 9.2 Collinear vertex runs

A polygon with three or more consecutive collinear vertices has
tangential corners at the middle vertices of each collinear run.
Tangential ears are accepted in ear-clipping pass 2, so the run
will be triangulated successfully — but the emitted triangles will
have zero area. Downstream consumers (e.g. GPU draw) typically
discard zero-area triangles; the algorithm itself does not.

### 9.3 Self-intersecting polygons

Ear-clipping assumes a simple polygon (no edge-edge intersections in
the boundary). On self-intersecting input the algorithm still
terminates and emits `n - 2` triples covering every vertex, but
triangles will overlap and the union of triangles will not equal the
polygon interior. BMesh **does not detect or fix** self-intersection
in the polygon triangulator; the caller is responsible for ensuring
input polygons are simple. Self-intersections are typically the
result of bugs upstream (e.g. an invalid extrude direction) and
should fail visibly.

### 9.4 Operator-side duplicate-tri detection

A new triangle can have the same three vertices as a triangle that is already in the
mesh. The older one may have been there before the call, or may come from a face cut
earlier in the same call. The per-face cut builds the new triangle all the same and
reports it as a **duplicate**. The kernel (§7, §8) plays no part in this. It returns
index triples and does not see the rest of the mesh.

**Surgery primitive.** The operator builds each new triangle through a
face-construction primitive analogous to BMesh's
`BM_face_create_verts(..., create_edges=true)`. Given the three
triangle verts in order, the primitive consults the mesh for each
consecutive pair: if an edge already exists between those two verts
it is **reused** as that side of the new triangle; only sides with no
pre-existing edge cause a fresh edge to be allocated. Conceptually
this is one `edge_exists`-or-`edge_create` lookup per triangle side
(see [`BMESH_API.md`](BMESH_API.md) for the underlying query
primitives).

This edge-reuse contract is the precondition the duplicate-tri check
depends on. If a parity implementation instead constructs the new
triangles by repeatedly splitting the source face along Euler-level
"make diagonal edge" operations without an edge-existence lookup, the
operator will allocate a parallel duplicate of any diagonal edge that
already exists in the mesh. That divergence is visible *before* the
detection step can run — the edge count is wrong, and the radial of
the new diagonal contains only the new triangle (no sibling loop to
discover). The detection algorithm and the surgery primitive are
coupled; one cannot reach parity on the detection without the same
surgery contract.

**Two related trigger scenarios.** Both rely on the edge-reuse
contract above, but only one produces a duplicate-tri report:

- *Wire edge as diagonal.* A wire edge (no adjacent face — see
  [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §3.4) already
  exists between two non-adjacent verts of an n-gon being
  triangulated. When a new triangle uses that vert pair, the
  surgery reuses the wire edge — promoting it from a 0-loop wire to
  a 2-loop manifold internal edge of the new triangulation. **No
  duplicate triangle results.** The check below
  finds no other triangle on the edge. The
  mesh simply has one fewer wire edge afterwards.
- *Pre-existing coincident triangle.* A triangle face already
  exists with the same three-vertex set as a would-be new triangle.
  After the surgery, both the pre-existing face and the new face
  sit on the same edge's radial. The check finds the
  older triangle and reports the new one as a duplicate.

The two cases look superficially similar — both are "the diagonal
already existed in the mesh" — but only the second produces a
duplicate face.

> The source-face *handle* that survives the operator (the contract in
> §9.5) is the same handle whose identity is swapped into the last new
> triangle's slot, which is also why the duplicate-list bookkeeping in
> "Which handle is listed" below tracks that swap. §9.5 documents
> the survival contract in full.

**The detection check.** Each new triangle is tested as soon as it is built, against the
triangles that exist then. It is a duplicate if the edge from its
first corner to its second carries another triangle whose third vertex is the same. Winding does not matter, and
neither does the older triangle's first corner.

One edge is enough. Edge reuse puts the new triangle on the edges that the older one
uses, so if two triangles have the same vertices they share all three edges. The exception
is a mesh with two edges between one pair of vertices. If the new triangle's first side
goes on one of them and the older triangle is on the other, the new triangle is not
reported, even though they share the other two edges.

**What happens to the duplicates.** The per-face cut leaves them in the mesh and returns
the list. §9.6 says which of the calls on many faces delete them.

**Which handle is listed.** Each entry is the handle that names the
duplicate triangle after the call: the source face's handle when the
duplicate is the last triangle in construction order (§9.5), and the
new face's own handle otherwise. The older triangle is not listed for it.

### 9.5 Source-face-handle survival and positional loop-customdata mapping

Three further behaviours of the destructive operator are observable by a
caller but **invisible to a topology-only canonical comparison** (see
[`MESH_COMPARISON.md`](MESH_COMPARISON.md)): the survival of the source
face's *handle*, the flags and data each output element takes, and the
precise source corner each new triangle corner inherits its loop-level
customdata from. All are parity contracts a caller can depend on even
though an isomorphism check over the resulting mesh cannot distinguish a
conforming from a non-conforming implementation. They build directly on
the §9.4 edge-reuse surgery; read that first.

#### Source-face-handle survival

BMesh's per-face triangulate entry point is a **handle-preserving**
operation. A caller that holds the source face's handle (its key) and
keeps using it *after* the call must still find it valid, and it must
refer to **one of the `n − 2` output triangles** — not a dead handle,
not a handle aliased onto an unrelated face. The contract:

- The source face handle remains live across the whole call.
- After the call it names the last triangle in construction order: the
  second triple of §6.4 for a quad, and the last triple of the final
  list (after beautify, when it runs) for an n-gon.
- The triangle it names takes the same flags and data as the others ("Flags
  and data on the output" below).

The mechanism that satisfies this is **reuse of the source face as the
final output triangle** rather than killing it and minting `n − 2`
all-new faces. Concretely, an implementation has two routes:

- *Rewrite-in-place.* Build the first `n − 3` triangles as new faces,
  then for the last triple rewrite the source face's own loop cycle in
  place so it becomes that triangle — discarding its old (longer) loop
  cycle and installing the three corners of the final triple. The
  handle never changes; only the loops it owns do. This route must also
  clear the source face's selection flag, which the other route drops.
- *Build-all-then-swap.* Build all `n − 2` triangles as fresh faces,
  then move the last fresh triangle's data into the source face's slot
  (swap the source face's identity onto that triangle's topology) and
  free the now-redundant throwaway face. The handle that survives is the
  source's; the freed handle is the throwaway's.

After either route the source handle is live and names one output triangle carrying
the source's per-face attributes. The two differ in the slots they take and free. BMesh's
slots are those of the second route (§9.6, "Slots").

The **canonical/topological result is identical** whether the source
face is reused or killed-and-rebuilt: the same `n − 2` triangles, same
winding, same incidence, same per-face and per-loop attribute values.
An isomorphism-based mesh comparison (the project's parity gate) cannot
see the difference, because handle identity across a call is not part of
what canonical form captures. This is why the contract is **gate-blind**
— it must be pinned by a test that retains the source key across the
call and asserts the key is still valid and still refers to a face with
the source's attributes, rather than by an A/B canonical-equality
assertion. An implementation that kills the source face and builds every
triangle fresh produces a canonically-identical mesh but **breaks every
caller that retained the source key**: the key dangles or aliases.
Reproducing BMesh's behaviour means the source key must survive.

The duplicate list follows from this contract (§9.4, "Which handle is
listed").

#### Flags and data on the output

The per-face call builds every triangle with the source face as its example
([`BMESH.md`](BMESH.md) §13). All `n − 2` triangles come out alike, the one the
surviving handle names included, and the quad and n-gon paths follow the same
rule:

| Element | Header flags | Layers and other data |
|---|---|---|
| each triangle | the source face's smooth, hidden and tag flags; never selected | the source face's face layers, material index and stored normal, not recomputed |
| each corner | the source corner's flags except UV selection | the source corner's layers (next subsection); the multires layer is resampled ([`BMESH.md`](BMESH.md) §10.2) |
| a diagonal the call creates | smooth set, all others clear, even when the face is hidden | layer defaults |
| a diagonal that reuses an existing edge (§9.4), and every boundary edge | unchanged | unchanged |

Operator flags ([`BMESH.md`](BMESH.md) §7) are not copied. The surviving handle
keeps its own, and the new faces start with none.

A selected face therefore becomes `n − 2` unselected triangles. This differs
from a face split, where the source handle stays selected
([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8.3). The per-face call
updates none of the mesh's selection records: the selected-face count still
includes the source face, the selection history still lists its handle, and if
it was the active face it still is.

The call has a tagging option. With it set, the call also sets one of the
general-purpose tags ([`BMESH.md`](BMESH.md) §6), called the general tag below,
on the `n − 3` triangles other than the surviving one, and on every edge that
had no face when its first triangle was attached. Those edges are the created
diagonals and any reused wire edge. The surviving triangle has the tag only if
the source face did.

The calls that cut many faces at once treat tags, stored normals and selection in ways of
their own (§9.6).

#### Positional loop-customdata source mapping

§9.4 and §1 establish that each new triangle corner inherits its
loop-level customdata (UVs, vertex colours, and the rest of the
per-corner attribute block — see [`BMESH.md`](BMESH.md) §9–10) from a
corner of the source face. This subsection makes the *correspondence*
precise, because it is both a correctness contract and a complexity
contract.

Capture the source face's corners **once**, in face-cycle order, into a
positional array indexed by the same `0..n` labels the triangulation
kernel (§7) uses for the polygon's vertices — `source_loops[k]` is the
source corner at the polygon's vertex index `k`. The triangulation
kernel emits each triangle as a triple of those same vertex indices.
Then, for a new triangle corner sitting at source-vertex index `k`, the
loop customdata is copied from `source_loops[k]` — a direct **O(1)
positional lookup**, giving **O(n) total** loop-CD copies across all
`n − 2` triangles (each triangle has three corners; `3·(n−2)` copies,
each O(1)).

The correctness contract: the corner inherits from the source corner at
the *same vertex*, identified positionally — not from "some source
corner with a matching vertex found by scanning the captured list."
Because every polygon vertex appears at exactly one index `k`, the
positional index *is* the same-vertex identity, so the two phrasings
agree on *which* source corner is chosen. The distinction is purely in
cost: a per-corner search of the captured loop list to find the corner
on the matching vertex is **O(n) per corner, O(n²) total**, and is the
natural-but-wrong way to write this. The positional array makes the
lookup constant-time. Parity requires the same *source corner* per new
corner (so the inherited attribute values match); the positional
mapping is the means, and the linear total cost is the contract a
performance-parity implementation must hit.

Note the new corners introduced *by* the triangulation (the corners on
the freshly-created diagonal edges) are not new *vertices* — every
triangle corner sits on one of the original `n` polygon vertices, so
every corner has a well-defined source index `k`. There are no corners
without a positional source; the diagonal edges add edges and loops, not
vertices.

### 9.6 Cutting many faces at once

Two calls apply the per-face cut of §9.4 and §9.5 to many faces:

- The **plain form** takes the faces, the two methods and a size limit, and returns
  nothing. It can also be told to take every face in the mesh.
- The **operator form** is the `triangulate` operator. It takes the faces and the two methods,
  and returns four outputs.

Both cut the same faces into the same triangles. They differ in what follows:

| | Plain form | Operator form |
|---|---|---|
| Size limit | the caller's, 4 or more | 4 |
| Duplicate triangles (§9.4) | deleted after the last cut | kept, and listed |
| Stored normals | each triangle keeps the source face's; vertex normals stay as they were | every face and vertex normal is refreshed on return ([`BMESH.md`](BMESH.md) §11.3) |
| Selection | the triangles are unselected; no flush | the triangles are unselected, then the selection is flushed ([`BMESH.md`](BMESH.md) §6) |
| General tag | see "The general tag" below | cleared on all faces and edges, then set on the results |

The operator form refreshes normals and flushes the selection only when it is the outermost
operator. Run inside another operator it does neither, and each triangle keeps the source face's
stored normal.

#### Which faces are cut, and in what order

A face is cut if the call names it and it has at least as many corners as the limit. The
limit cannot be below 4, since a triangle cannot be cut. BMesh's plain form must not be
given less, and an implementation can treat a lower value as 4.

Faces are cut in storage order ([`BMESH.md`](BMESH.md) §3). The order in which the caller names
them has no effect, and naming a face twice is the same as naming it once. New triangles are never
cut again, wherever they are stored.

Hidden faces are cut like visible ones, and their triangles are hidden. A new diagonal is
visible, even inside a hidden face.

An n-gon is projected along the normal it stores when the call starts (§3). Neither form refreshes
normals first.

#### Slots

An implementation that keeps the steps below gives every element the same place in storage as
BMesh. A new element takes the slot of its kind that was freed last, or the next
unused one if none is free.

1. The `n − 2` triangles of a face are built in the order of the final triples (§6.4, §7, §8.4),
   all of them as new faces. Each takes a face slot, three corner slots from its first corner on,
   and an edge slot for each side that has no edge yet. The side from the third
   corner back to the first is taken first, then the side from the first corner, then the side from
   the second ([`BMESH_API.md`](BMESH_API.md) §3). If a beautified octagon's first triples are
   `(7, 0, 6)`, `(0, 1, 2)` and `(6, 2, 4)`, the first makes the edge 0–6, the second 2–0, and the
   third 4–6, 6–2 and 2–4, in that order. A new edge stores the corner that its side starts from as
   its first vertex.
2. When all are built, the source face takes over the corners of the last triangle, and keeps
   its own slot. Its old corners are freed, from its first corner round the cycle. The slot that
   the last triangle had as a new face is then freed.
3. The next face to be cut takes those freed slots first.

So a cut face stays in its place and holds the last triangle. The others fill free slots
or go to the end.

#### Deleting the duplicates

The plain form deletes every duplicate that §9.4 reports. The older triangle stays, with its
own data, flags, winding and first corner. If two of the named faces give the same triangle, the
duplicate is the one from the face stored later. If more than two triangles coincide, every one
that was reported goes, and only the one that was there first stays.

Nothing is deleted until the last face is cut. A face cut after a duplicate was found
therefore cannot take the duplicate's slot. The duplicates then go in reverse order: the one
found last is deleted first. Each deletion frees the three corners from the first one on, and then the
face. All edges and vertices stay. Where no two edges join the same two vertices, none is left
without a face, because the older triangle uses the same three edges.

If the duplicate is the last triangle of its source face, the deleted face has the source's
handle (§9.5), and the caller's handle is dead after the call. The deletion also takes that
face out of the selection history, and clears the active face if it was that one.

#### The general tag

The **plain form** knows the faces to cut by their general tag, which the caller sets
beforehand, and clears no tag itself. On return:

- Every triangle of a cut face has the tag. A named triangle still has it.
- Each edge that §9.5's tagging option tags has it: the edges along the cuts that had no
  face before.
- Every other element has the tag it had.

An implementation that takes a list of faces gives the same result by setting the tag on the named
faces first and clearing none.

When the plain form is told to take every face, it sets no tag and clears none. All triangles of
a cut face, the last one included, have the tag if the face had it. The diagonals it creates are
untagged. Every other element keeps the tag it had, a reused wire edge included.
Naming every face is not the same call: it tags the triangles and the new edges.

The **operator form** first clears the tag on every face and edge, hidden ones included. On
return it is set on the elements of `faces.out` and `edges.out`, and on those left out of the
two lists only because they are hidden. Vertex tags are not touched.

#### The four outputs

| Output | Holds |
|---|---|
| `faces.out` | the visible faces among these: every triangle of a cut face, and every named face that was already a triangle |
| `edges.out` | the visible edges along the cuts that had no face before the call |
| `face_map.out` | for each triangle of a cut face, that triangle as the key and its source face as the value |
| `face_map_double.out` | for each duplicate, that duplicate as the key and its source face as the value |

**The lists.** `faces.out` and `edges.out` are in storage order, and each element appears once. That is the
order after the call, so a triangle built late can come early if it took a free slot.

- Duplicates are in `faces.out`. The older triangle is not, unless the call named it or made it.
- An existing wire edge that a cut reuses is in `edges.out`, though the call did not create it. If it
  is hidden it is left out.
- A diagonal that reuses an edge of another face is not in `edges.out`.
- A diagonal shared by two cut faces is listed once.
- A hidden face that is cut adds nothing to `faces.out`, but its new diagonals are
  visible and are in `edges.out`.

**The maps.** The value is the source face's handle, which after the call names the last of its
triangles (§9.5). So the source maps to itself in `face_map.out`. It is a key of
`face_map_double.out` only if that last triangle is a duplicate, and then maps to itself there too.
The value is never the older triangle that the duplicate coincides with. Hidden faces are
included in both maps. A named face that was already a triangle has no entry. BMesh's maps have no
defined order.

#### Worked example

Faces A, B and C are stored in that order: the quad `0 1 2 3`, the quad `0 1 2 9` and a
triangle `10 11 12` apart from both. No slot is free, and the call names B, then A, with FIXED quads.

| Step | Face slots afterwards |
|---|---|
| A is cut | A = `0 2 3`, B, C, D = `0 1 2` |
| B is cut | A, B = `0 2 9`, C, D, E = `0 1 2` |

Cutting A creates the edge 0–2, and B reuses it. E has the vertices of D, so E is the duplicate.

- The plain form deletes E and leaves A, B, C and D. The triangle `0 1 2` that is left has A's
  data.
- The operator form leaves all five. `faces.out` is A, B, D, E and `edges.out` is the edge 0–2.
  `face_map.out` holds A → A, B → B, D → A and E → B, and `face_map_double.out` holds E → B.

---

## 10. Sharing between render and operator paths

The two contexts have non-overlapping wrappers but share the
algorithmic core. The boundary:

| Step | Render-time | Operator | Shared? |
|---|---|---|---|
| Triangle fast path                  | inline      | inline      | algorithm same; output target differs |
| Quad-flip detection (fast)          | default and refreshing forms (§5.1) | no | render-time only — fast yes/no |
| Quad five-policy enum               | no          | yes         | operator only |
| Quad diagonals scored by cost       | beauty form, in the plane of the stored normal (§5.4) | `BEAUTY`, in the plane of a fresh normal (§8.6) | shared cost rule (§8.2); the operator adds its own guards (§6.3, §8.6) |
| Quad ear clip                       | single-face form (§5.5) | no | render-time only; uses the shared kernel |
| 3D → 2D projection                  | yes         | yes         | shared |
| Ear-clip kernel                     | yes         | yes         | shared |
| Beautify pass                       | beauty form | when `ngon_method = BEAUTY` | shared kernel |
| Output target (loop triples vs new faces) | loop triples into side table | new BMFaces in mesh | wrapper-specific |
| Multi-res / loop-customdata copy    | n/a         | yes         | operator only |
| Duplicate-tri detection             | n/a         | yes         | operator only |

A parity implementation can therefore hoist the three "shared" rows
— projection, ear-clip, beautify — into a single kernel module
parameterised by the wrappers. The kernel takes a 3D normal and a
slice of 3D vertex positions, and returns a slice of `n - 2` index
triples. Both contexts call into it identically; their differences
are in what they do with the returned indices.

The kernel's API surface, in pseudocode, is:

```rust
/// Triangulate the polygon given by `positions` in cycle order,
/// assuming the polygon's face normal is `normal`.
///
/// Writes `positions.len() - 2` triples into `out_tris`. Each triple
/// is `(i_prev, i_ear, i_next)` indices into `positions`, with
/// winding consistent with the face normal.
///
/// If `beautify`, runs the diagonal-swap refinement (§8) after
/// ear-clipping.
fn triangulate_polygon(
    positions: &[Vec3],
    normal: Vec3,
    beautify: bool,
    out_tris: &mut [[u32; 3]],
);
```

The wrappers — render-time tessellation and the destructive
operator — are each thin shells around this kernel.

The quad-flip detection in §5/§6 lives *outside* the kernel; it's
its own small specialised routine that the wrappers call directly
for `n == 4`. The kernel gets a quad only in the single-face form
(§5.5). It cannot replace the dedicated quad path: it cuts a convex
quad along 1–3, and the default form cuts it along 0–2.

The triangle fast path (§4) is similarly outside the kernel.

A reasonable structure is therefore a polygon-triangulation module
exposing:

- `quad_tessellate_render(form, ...)` — §5
- `quad_triangulate_operator(method, ...)` — §6
- `ngon_triangulate(beautify, ...)` — §7 + §8
- `tri_passthrough(...)` — §4 (trivial; may be inlined at call sites)

— and two wrappers (render-time and operator) that dispatch by
face length and adapt the output.
