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
  consumer reads this table to draw the mesh; the face is otherwise
  untouched. Re-running tessellation just refills the table.

- **The triangulate operator** (the destructive path, conceptually anchored
  at `BM_face_triangulate` / the high-level `triangulate` BMesh operator).
  The face is *replaced* by `n - 2` fresh triangle faces, sharing the
  original verts but with new edges between them. Per-face and per-loop
  attributes are propagated from the source face to each tri; loop-level
  customdata is copied corner-for-corner from the source loops named by
  the triangulation. Multi-resolution displacements get a special-cased
  interpolation through the source face's center.

Both contexts make the **same algorithmic choice for what the triangles
look like**. The choice splits three ways by face vertex count:

| `n` | What happens |
|---|---|
| 3   | The face is already a triangle. Emit its three loops in order. |
| 4   | One of two diagonals, picked by a small policy (the quad is the only place a *policy* enters). |
| ≥5  | Project to 2D, run an ear-clipping triangulator, optionally refine by edge-swap beautification. |

The destructive (operator) path adds two things the render-time path does
not have: a small policy enum for the quad case (five choices, e.g. shortest
diagonal vs. flip-aware beautify), and a *beautify* flag for the n-gon case
that runs the same diagonal-swap refinement the render-time `_beauty` entry
point uses. The 3D → 2D projection setup, the ear-clipping kernel, and the
beautify kernel are shared verbatim between the two contexts.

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

---

## 2. Three-case dispatch

Every face entering either context is dispatched by vertex count.

```
                          face->len
                            │
        ┌──────────────┬────┴─────┬──────────────┐
        │              │          │              │
       n=3            n=4        n=5             n>=5
        │              │          │              │
   fast path     quad path   ear-clip       ear-clip
   §4            §5 / §6     §7             §7
```

The dispatch is the outer skeleton. Both render-time and operator
implementations contain it almost identically — they differ only in what
each leaf produces (a loop triple written into a side table vs. a new face
created in the mesh) and in which policy applies to the quad leaf.

A face with fewer than 3 vertices is not a valid face in the radial-edge
structure (see [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §3.4)
and the dispatch is not expected to handle it. Callers ensure `n >= 3`
before invoking either path.

For the n-gon path the caller also ensures that face's cached normal is up to
date — the projection in §3 needs it. Render-time tessellation has an explicit
"recompute normals first" mode that updates the face normal from the geometry
just before dispatching; otherwise the path assumes the cache is current. The
operator path assumes the cache is current and asserts on it.

---

## 3. 3D → 2D projection

The ear-clipping algorithm (§7) and the quad-flip detection in §5/§6 both
operate on 2D positions. BMesh produces them by **projecting the polygon
onto a plane that's approximately parallel to its normal**, using the
"axis-dominant" trick.

Given a unit face normal `n`, build a 3 × 3 frame `M` such that

- `M`'s third row is parallel to `n` (or, in the variant described below,
  *anti*-parallel),
- `M`'s first two rows form an orthonormal basis spanning the plane
  perpendicular to that direction,
- the frame is non-degenerate (not a left-handed frame).

Apply `M` to each 3D vertex position and **take only the first two
components**. The projection-to-2D is `(x, y, z) → (x', y')` where
`(x', y', z')` is `M @ (x, y, z)`.

The "axis-dominant" qualifier means the basis chosen is not arbitrary —
it's picked from a small fixed family, by inspecting which Cartesian axis
of `n` has the largest absolute value (the "dominant" axis) and dropping
that axis. Concretely: if `n` points mostly in the `+Z` direction,
projection drops `z`; if mostly in `+X`, projection drops `x`; etc. This
keeps the projected 2D coordinates close to one of the canonical
coordinate-plane projections of the face, which is faster than building a
free-form rotation and stable under small normal perturbations.

### 3.1 The negated variant

BMesh's triangulation paths use a **negated** form of the projection. The
third row of `M` is `-n` rather than `+n`. The first two rows are then
chosen so that the resulting `M` has positive determinant (a right-handed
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

Both render-time entry points, default and `_beauty`, use the negated frame
and hint `+1` for faces of five or more corners. In triangulation, the
non-negated frame appears only where a quad's two diagonals are scored with the
cost rule of §8.2: `_beauty` builds it from the stored normal, and the
operator's BEAUTY policy from the fresh normal of §8.6. That rule compares the
signs of areas with each other and otherwise uses magnitudes, so mirroring the
quad does not change its result.

> Implementation aside: BMesh expresses the basis construction via an
> `ortho_basis_v3v3_v3` helper that picks two orthonormal vectors
> perpendicular to a given axis using a stable axis-dominant scheme,
> and a `transpose_m3` of the result so that `M @ v` yields the 2D
> coordinates from rows 0 and 1. A parity implementation may use any
> equivalent construction; what matters for parity is which axis gets
> dropped (the dominant axis of `n` or, for the negated variant, of
> `-n` — which is the same axis) and the winding-sign sense of the
> resulting projection.

The same `axis_mat` is reused for every vertex of the face: each `v_i`
becomes the 2D point `axis_mat[0:2] @ v_i`. Compute it once per face.

---

## 4. The triangle fast path

For `n == 3`, the face is already a triangle. Emit one tri:

```
loops_out[0] = face.first_loop
loops_out[1] = face.first_loop.next
loops_out[2] = face.first_loop.next.next
```

That is the entire algorithm. No projection, no helper structures.

Render-time tessellation optionally recomputes the face normal here from
the three vertex positions before emitting, so the cached `face.no` reflects
the geometry the tessellation was built from. The operator path does not
hit this branch — its caller filters faces with `face.len > 3` before
invoking it (a triangle has nothing to triangulate).

---

## 5. The quad path — render-time variant

For `n == 4`, render-time tessellation emits two triangles, picking
between the two possible diagonals using a single fast check.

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

The default is overridden only when the 0–2 diagonal would produce a
**flipped** triangle — i.e. one of the two halves would have a normal
opposite to the face's overall winding, which happens on concave quads
where the diagonal exits the polygon. In that case the split is rotated
to the 1–3 diagonal:

```
        3 ─────── 2                  3 ─────── 2
        │         │                  │ ╲       │
        │         │   flip-aware     │   ╲     │
        │         │  ────────────►   │     ╲   │
        │         │       (1-3)      │       ╲ │
        0 ─────── 1                  0 ─────── 1

                                  triangles:
                                  (0, 1, 3)    (in tri-a output slot)
                                  (1, 2, 3)    (in tri-b output slot)
```

### 5.1 The fast flip check

The flip check examines only the 0–2 diagonal — it does not score both
diagonals and pick a winner. The test is "would diagonal 0–2 produce a
flipped triangle?", asked as a pure 3D predicate without using the face
normal:

```text
d12 = v2 - v1
d13 = v3 - v1
d14 = v4 - v1
cross_a = d12 × d13           (normal of tri 0-1-2 multiplied by 2)
cross_b = d14 × d13           (normal of tri 0-3-2 multiplied by 2, with
                               an intentional ordering flip — see below)
flipped = (cross_a · cross_b) > 0
```

The dot of the two cross products is positive when the two triangles
would have **same-side normals** — and with the deliberate ordering flip
in `cross_b` (`v3` and `v4` swapped relative to the "natural" winding),
"same side" means "would-be-flipped". Negative means the two halves of
the 0–2 split sit on opposite sides of the diagonal, which is the
non-flipped (convex-on-that-diagonal) case.

The check deliberately ignores the cached face normal. BMesh comments
flag this: using the normal would make the result depend on whether
normals have been recomputed, leaving tessellation "unstable" — the
same mesh would tessellate differently before and after a normal
refresh. The independent 3D check is constant regardless of the cache.

### 5.2 Output convention

The two triangles always go into a fixed-shape pair of output slots,
"tri-a" and "tri-b". When the default 0–2 diagonal is used:

```
  tri-a = (loop0, loop1, loop2)
  tri-b = (loop0, loop2, loop3)
```

When the diagonal is rotated to 1–3, the slots are *patched in place*
rather than rewritten from scratch:

```
  tri-a[2] takes the loop that was in tri-b[2]   (loop3)
  tri-b[0] takes the loop that was in tri-a[1]   (loop1)

  → tri-a = (loop0, loop1, loop3)
    tri-b = (loop1, loop2, loop3)
```

This patching matters for parity: the *unordered* set of triangles is
the same as a "fresh write" of `(loop0, loop1, loop3)` and
`(loop1, loop2, loop3)`, but the per-slot ordering is *not*. The order
of vertices within each triangle is observable — it determines the
triangle's winding and the order in which loop-level attributes get
attached to triangle corners in the operator path. Parity requires the
same in-triangle order.

### 5.3 Ties

The fast check tests `> 0`, not `>= 0`. The boundary case (dot product
exactly zero, i.e. the two halves of the 0–2 split coplanar with the
diagonal) takes the default 0–2 path. This is a deliberate choice —
genuine ties in floating-point are vanishingly rare, but on perfectly
planar convex quads the value is small-negative rather than zero, so
the boundary policy is rarely visible. A parity implementation must
use the same comparison sense.

---

## 6. The quad path — operator variant

The destructive (operator) path supports the same quad case as
render-time but with a five-way policy enum picked by the user. Four
of the five policies are geometric heuristics; the fifth (BEAUTY) tests
both diagonals for a flip, where §5 tests only 0–2, then compares their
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
two new triangles are built from `(l_v1, l_v1.next, l_v2)` and
`(l_v2, l_v2.next, l_v1)` (cyclically). The exact rotation of the
quad's starting loop matters: after diagonal selection the operator
sets up four loops `(l_v1, l_v1.next, l_v2, l_v2.next)` in a fixed
arrangement, and the per-diagonal choice between 0–2 and 1–3 amounts
to choosing whether `l_v1` is the original first loop or its successor.

---

## 7. The n-gon ear-clipping path

For `n >= 5` (and the n-gon entry of the operator, which also handles
`n == 4` for some code paths), BMesh runs an **ear-clipping** triangulator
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

```
  5 ─── 4
  │     │
  │     3 ─── 2
  │           │
  0 ───────── 1
```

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
example the corner `(1,2)`, `(1,1)`, `(2,1)` gives `-1/2`: `CONCAVE`. The
inclusion test of §7.3 uses the same function.

A reflex vertex is not an ear, because its corner triangle lies outside the
polygon at that corner; only the last-resort pick of §7.5 clips one. A
tangential vertex is a borderline case, since its triangle has zero area, and
is treated specially below.

### 7.3 The point-in-triangle test

Even a convex vertex is not an ear if any *other* polygon vertex falls
inside its corner triangle. BMesh's reflex/tangential test is, for a
candidate vertex `e` with triangle `(v_prev, v_curr, v_next)`:

For each other polygon vertex `v` whose classification is **not
CONVEX** (reflex or tangential): check whether `v` lies inside the
triangle by testing the three signed areas
`sign(area2d_signed(v_prev, v_curr, v))`,
`sign(area2d_signed(v_curr, v_next, v))`,
`sign(area2d_signed(v_next, v_prev, v))`. If all three are non-CONCAVE (i.e.
`>= 0`), `v` is in the triangle (closed test, including the edges)
and the ear is rejected.

In a convex polygon every vertex is convex, so no inclusion test is needed and
each search accepts the vertex it starts from.
In a polygon with a small number of reflex vertices, the inclusion
test is `O(reflex_count)` per ear candidate rather than `O(n)`.

For polygons with at least one reflex vertex, BMesh additionally
builds a 2D kd-tree over the reflex / tangential vertices, indexed by
their 2D coordinates, and uses it to accelerate the inclusion test
from `O(reflex)` per ear to `O(log reflex)` amortised. The kd-tree is
rebuilt lazily once per polygon, and reflex vertices are removed from
it as they're clipped away. The tree's correctness is not affected by
removal — only its balance is, and BMesh accepts the gradual
unbalancing rather than rebuilding.

This is purely a performance optimisation. A parity implementation may
omit the kd-tree (linear inclusion test) without changing the output
triangles — as long as the inclusion test reaches the same yes/no
answer for each candidate ear, the emitted triples are identical.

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

If both passes complete without finding any acceptable ear, the
polygon is severely degenerate (every remaining vertex is reflex —
this can happen when ear-clipping on a self-intersecting polygon has
backed itself into a corner). The fallback:

- Scan once more for any non-CONCAVE (convex or tangential) vertex
  and return that, even though its inclusion test failed. This emits
  a triangle that overlaps with another part of the polygon — but
  ensures the algorithm terminates with the expected `n - 2` triples
  and that every input vertex index appears in the output.
- If even that fails (all remaining vertices reflex), return the last
  vertex visited. The triangulation is geometrically wrong but
  topologically complete.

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

Quads never reach this path; their split (§5, §6) reads no normal.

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

With the kd-tree optimisation enabled, the kernel runs in
`O(n log n)` for polygons with `O(n)` reflex vertices, and `O(n)` for
convex polygons (the convex fast-path skips inclusion testing
entirely). Without the kd-tree the worst case is `O(n²)` — still
acceptable for the typical 4–8-vertex faces in a modelling session,
and BMesh enables the kd-tree only when at least one reflex vertex
is present.

---

## 8. Beautify refinement

The output of §7 is a *valid* triangulation but is not necessarily
optimal in any aesthetic sense. The ear-clipping order can produce
long, thin slivers even on well-behaved polygons. Beautify is an
optional post-pass that **swaps internal diagonals** to improve a
shape metric, applied iteratively until no swap improves the score.

The pass takes the triangle list from §7 and the same 2D projection
coordinates, and modifies the triangle list in place.

### 8.1 The swap operation

A beautify swap considers a pair of triangles that share an internal
edge and replaces it with the other diagonal of their quadrilateral
union:

```
        v3                          v3
       /│\                          /─\
      / │ \                        /   \
     /  │  \                      /     \
    /   │   \      swap          /───────\
   v4   │   v2    ──────►       v4───────v2
    \   │   /     diagonal       \       /
     \  │  /                      \     /
      \ │ /                        \   /
       \│/                          \─/
        v1                          v1

    triangles before:           triangles after:
    (v1, v2, v3)                (v1, v2, v4)
    (v1, v3, v4)                (v2, v3, v4)
```

The four-vertex region is the union of two triangles sharing edge
`v1—v3`. Swapping replaces both triangles with two new triangles that
share edge `v2—v4` (the other diagonal of the quadrilateral). Only
internal (shared-by-two-triangles) edges are candidates — boundary
edges of the polygon are never swapped.

### 8.2 The scoring rule

The cost function compares the existing diagonal `v1—v3` with the
candidate diagonal `v2—v4` and returns a number that is **negative if
the swap improves the triangulation**.

For each diagonal, sum two per-triangle quantities — area over
perimeter — and compare:

```
fac_13 = |area(v1,v2,v3)| / (|v1-v2| + |v2-v3| + |v1-v3|)
       + |area(v1,v3,v4)| / (|v1-v3| + |v3-v4| + |v4-v1|)

fac_24 = |area(v2,v3,v4)| / (|v2-v3| + |v3-v4| + |v2-v4|)
       + |area(v2,v4,v1)| / (|v2-v4| + |v4-v1| + |v1-v2|)

cost = fac_24 - fac_13
```

(Where `area` is signed 2D triangle area times 2 — the kernel doesn't
need to halve it, since only ratios matter.) Negative cost ⇒ swapping
to the 1–3 diagonal improves the score; positive ⇒ the existing 2–4
diagonal is better.

This is the **area-over-perimeter** metric: a triangle scores higher
when it's closer to equilateral (a square has a higher area/perimeter
ratio than an elongated rectangle of equal area). Maximising the sum
of `area / perimeter` over both triangles in a swap pair favours fat
triangles over slivers. It is **not** a Delaunay / circumcircle
criterion — BMesh deliberately chose a simpler metric that's cheaper
to compute per swap and produces visually similar results on
typical mesh inputs.

### 8.3 Degeneracy guards

The cost function refuses swaps that would create a degenerate
configuration:

- If either of the existing triangles would have *opposite-sign*
  signed areas (i.e. the existing edge `v1—v3` is inside one triangle
  but outside the other), the swap is impossible — return `+FLT_MAX`
  ("never swap").
- If either of the existing triangles is near-zero in absolute area
  (below a small epsilon), return `+FLT_MAX` (the existing
  configuration is geometrically broken; refuse to score).
- If either of the *candidate-post-swap* triangles would have
  opposite-sign signed areas with `lock_degenerate=true`, return
  `+FLT_MAX`. With `lock_degenerate=false`, return `-FLT_MAX` instead
  — "always swap, because the candidate is no worse than what we
  have."
- If either candidate-post-swap triangle is near-zero in absolute
  area, return `-FLT_MAX` (always swap; the current configuration is
  itself degenerate).

The `lock_degenerate` flag is used by callers that triangulate
multiple polygons whose projections differ — i.e. 3D rotate-beauty
operations like edge-flip on a manifold mesh — where swapping out of
a degenerate state risks flipping faces. For BMesh's polygon-fill
beautify, polygons are always in a single 2D space and the kernel
runs with `lock_degenerate=false`.

### 8.4 The iterative pass

The pass is a **priority-queue-driven greedy rotate**:

1. Build a half-edge structure over the triangle list. Each triangle
   contributes three half-edges. Pair them across shared edges; only
   *internal* edges get a paired half-edge (boundary edges of the
   original polygon do not).
2. Score every internal edge by the cost function in §8.2. Insert
   into a min-heap keyed by cost. Negative-cost edges (which would
   improve the triangulation) go in the heap; positive-cost ones are
   skipped.
3. Repeat: pop the cheapest (most-negative-cost) edge from the heap.
   If it's still a valid swap candidate (it might have been
   invalidated by an earlier swap), perform the swap and re-score
   the four edges that bound the two newly-formed triangles, pushing
   any newly-favourable ones back onto the heap.
4. Stop when the heap is empty. Read the triangle list back out of
   the half-edge structure.

The pass is guaranteed to terminate because every swap strictly
decreases the sum of per-triangle perimeters (modulo a small epsilon
threshold the cost function applies to avoid endless near-zero
swaps), and the sum is bounded below.

### 8.5 When beautify runs

- Render-time tessellation has **two separate entry points**: the
  default one (no beautify) and `_beauty` (with beautify, used for
  preview and final-render passes that can afford the extra cost).
  The default entry point is the hot path; `_beauty` is opt-in.
- The triangulate operator threads beautify through its `ngon_method`
  parameter. `EAR_CLIP` runs §7 only; `BEAUTY` runs §7 followed by §8.
- The quad-path BEAUTY policy (§6.3) runs an *inlined 3D* version of
  the same cost function on the single candidate swap — there's no
  iterative heap, no half-edge structure, just one direct comparison
  between the two possible diagonals.

The quad-path inline check and the n-gon beautify pass implement the
same scoring rule. A parity implementation can share one cost
function between them.

### 8.6 Projection normal for the inlined 3D cost

The inlined 3D cost in §8.5 needs a 2D projection (since the cost
rule in §8.2 is defined on 2D coordinates). Rather than reusing the
face's cached normal, the inlined path computes a fresh normal from
the **two corner triangles adjacent to the current diagonal under
evaluation** — summing their cross products and normalising. The
non-negated axis-dominant basis (§3 without the §3.1 flip) is then
built around that normal and applied to the four quad vertices.

Using a freshly-computed normal makes the cost evaluation
**independent of the face-normal cache state**: the same quad scores
the same regardless of whether normals have been refreshed
beforehand. The two-triangle sum is also a reasonable approximation
of the quad's average normal even when the quad is non-planar — the
projection picks a stable in-plane frame for the cost comparison.

Before the area-over-perimeter rule fires, the path also runs an
epsilon-tolerant signum check on the signed 2D areas of the two
current-diagonal corner triangles. The signum tolerance is
normalised by the length of the un-normalised normal sum, so the
test is invariant to the quad's overall scale. If the two areas
have opposite tolerant signs the configuration is already flipped
in 2D, and the cost returns `+FLT_MAX` ("never swap"). This matches
the same degeneracy guard family as §8.3 but is specialised for the
single-swap 3D entry point.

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

When the destructive operator splits an n-gon, it can sometimes emit a
triangle whose three-vertex set coincides with that of a face that was
already in the mesh before the operator ran. The operator detects this
*post-hoc* — after each new triangle is created — and records the
offending faces into a caller-provided out-list. The detection is
**operator-side**, not algorithm-side: the triangulation kernel (§7,
§8) produces only index triples and is unaffected. What follows is the
operator contract a parity implementation must reproduce.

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
  duplicate triangle results.** The radial walk described below
  finds no sibling triangle face and the check does not fire. The
  mesh simply has one fewer wire edge afterwards.
- *Pre-existing coincident triangle.* A triangle face already
  exists with the same three-vertex set as a would-be new triangle.
  After the surgery, both the pre-existing face and the new face
  sit on the same edge's radial. The radial walk finds the
  sibling, the check fires, and the new triangle is appended to
  the duplicate-faces out-list.

The two cases look superficially similar — both are "the diagonal
already existed in the mesh" — but only the second produces a
duplicate face.

> The source-face *handle* that survives the operator (the contract in
> §9.5) is the same handle whose identity is swapped into the last new
> triangle's slot, which is also why the duplicate-list bookkeeping in
> "Which handle is listed" below tracks that swap. §9.5 documents
> the survival contract in full.

**The detection check.** For each newly-created triangle face the
operator walks the radial cycle of the new tri's **first loop's
edge**. If the radial contains *any other* loop whose face is a
triangle (`face.len == 3`) **and** whose previous-loop vert matches
the new triangle's previous-loop vert (i.e. the sibling closes a
triangle on the same third vertex), the new triangle's three-vertex
set must equal that sibling's, and it is recorded as a duplicate.
The walk stops on the first match.

The check is intentionally narrow: it only inspects the radial of
the new triangle's *first* loop's edge, not all three. It will not
catch every conceivable coincident-tri pathology — for instance, a
duplicate that happens to share only the second or third edge of the
new triangle with a pre-existing tri (which would require the first
edge to be freshly allocated, contradicting the common case). What
it does catch is the common case where the surgery has just reused
an edge that a pre-existing triangle was already sitting on.

**Where the output goes.** The detection appends the duplicate faces
to a caller-provided list (BMesh exposes it as the
`face_map_double.out` operator slot, and the per-face C entry point
threads an equivalent list through an `r_faces_double` parameter).
The triangulation operator itself does nothing with the duplicates;
the caller decides whether to delete them. BMesh's mesh-wide
triangulate wrapper deletes them by default; the per-face entry point
hands the list back unchanged so callers can implement their own
policy.

**Which handle is listed.** Each entry is the handle that names the
duplicate triangle after the call: the source face's handle when the
duplicate is the last triangle in construction order (§9.5), and the
new face's own handle otherwise. The face that was already in the mesh
is never listed.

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
all-new faces. Concretely, an implementation has two equivalent routes:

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

Both routes leave the same observable result: the source handle is live
and names one output triangle carrying the source's per-face
attributes. The choice between them is internal.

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

The `triangulate` operator applies the per-face call to its input faces, and
differs in three ways:

- **Tags.** It first clears the general tag on every face and edge of the mesh
  and sets it on the input faces, then runs each per-face call with the tagging
  option. On return the tagged faces are the output triangles plus any input
  face that was already a triangle, and the tagged edges are those the option
  tags. The caller's earlier values of the general tag on faces and edges are
  lost. The other tags are not cleared.
- **Stored normals.** As the outermost operator it refreshes them on return
  ([`BMESH.md`](BMESH.md) §11.3).
- **Selection.** As the outermost operator it ends with the framework's
  selection flush ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §9,
  "Edge rotate", *Callers*), which also recounts the selection. In vertex select
  mode a visible face whose vertices are all selected therefore ends as selected
  triangles with selected diagonals. In edge mode an unselected diagonal leaves
  its triangles unselected, and in face mode the triangles stay unselected.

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

---

## 10. Sharing between render and operator paths

The two contexts have non-overlapping wrappers but share the
algorithmic core. The boundary:

| Step | Render-time | Operator | Shared? |
|---|---|---|---|
| Triangle fast path                  | inline      | inline      | algorithm same; output target differs |
| Quad-flip detection (fast)          | yes         | no          | render-time only — fast yes/no |
| Quad five-policy enum               | no          | yes         | operator only |
| Quad BEAUTY cost inline             | no          | yes         | operator only; uses shared cost rule (§8.2) |
| 3D → 2D projection                  | yes         | yes         | shared |
| Ear-clip kernel                     | yes         | yes         | shared |
| Beautify pass                       | `_beauty` entry point only | when `ngon_method = BEAUTY` | shared kernel |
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
for `n == 4`. The kernel handles only `n >= 5` (or, equivalently,
handles `n >= 4` correctly via ear-clipping but is slower than the
dedicated quad path — wrappers may dispatch by length to avoid the
overhead).

The triangle fast path (§4) is similarly outside the kernel.

A reasonable structure is therefore a polygon-triangulation module
exposing:

- `quad_tessellate_render(...)` — §5
- `quad_triangulate_operator(method, ...)` — §6
- `ngon_triangulate(beautify, ...)` — §7 + §8
- `tri_passthrough(...)` — §4 (trivial; may be inlined at call sites)

— and two wrappers (render-time and operator) that dispatch by
face length and adapt the output.
