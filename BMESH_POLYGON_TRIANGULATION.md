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

This is the only documented choice in BMesh that affects the *orientation*
of the 2D polygon. The ear-clipping kernel (§7) accepts a "winding sign"
hint that tells it whether the input polygon is wound clockwise or
counter-clockwise in its 2D embedding. With the negated projection,
BMesh's CCW-in-3D faces project to **clockwise** polygons in the 2D plane
— and BMesh passes the corresponding `coords_sign = 1` hint to the
kernel, which then walks the polygon in reverse so its internal
right-handed ear detection still works.

A parity-seeking implementation must reproduce this choice: use the same "negate
the normal" projection plus the matching winding hint. Picking the non-negated
projection plus a different hint produces an identical *set* of triangles but in
opposite winding, and is observable through downstream normal calculations on
the emitted triangles.

The beauty entry point for render-time tessellation (the `_beauty`
variant) uses the **non-negated** projection. This is internal to how
the beautify scoring rule (§8) computes signed areas, and produces no
visible difference in the final triangle set — both variants feed the
same kernel, only the intermediate 2D coordinates differ.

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
of the five policies are geometric heuristics; the fifth (BEAUTY) is
the same flip-aware logic as §5 plus a refinement.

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
| **BEAUTY**    | Flip-aware: pick whichever diagonal does not produce a flipped triangle; if both are valid, pick the one the rotate-beautify cost function prefers. |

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

- If bit 0 is set (0–2 flips), split on 1–3. Done.
- Else if bit 1 is set (1–3 flips), split on 0–2. Done.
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
- a winding-sign hint (`+1` for CW, `-1` for CCW, `0` for "compute it");
- a destination buffer for `n - 2` index triples.

The triples it writes are **indices into the input coordinate array**.
The caller, having stored a parallel `BMLoop *` array indexed the same
way as the coords, can then look up each tri's three loops directly.

The winding-sign hint exists because BMesh's negated projection (§3.1)
flips the polygon's winding deterministically — and BMesh always passes
`+1` from both contexts, telling the kernel to walk the polygon in
*reverse* of its cycle order. A parity implementation that produces a
non-flipped projection must instead pass `-1` (or compute), and the
output indices will be in CCW polygon order. The triangles emitted
are the same set; the difference is purely in which numeric index
labels which vertex.

When the caller passes `0` ("compute it") the kernel detects winding
itself from the shoelace-style signed-area sum of the 2D polygon
boundary: walk consecutive vertex pairs `(a, b)`, accumulate
`(b.x - a.x) * (b.y + a.y)`, and treat a non-positive sum as CW
(hint `+1`) and a positive sum as CCW (hint `-1`). The boundary value
`sum == 0` (a perfectly degenerate polygon with zero signed area)
falls into the CW bucket so the algorithm still has a direction to
walk in. Ear-clipping's degenerate fallbacks (§7.5) handle the
geometry from there.

Internally the kernel realises the chosen winding by walking its
doubly-linked list of polygon nodes with `coord_idx = i` when the
hint is CW and `coord_idx = n - 1 - i` when the hint is CCW; the
linked-list neighbour pointers are CW from the algorithm's
perspective regardless. This indirection is how the kernel processes
a CCW polygon by walking the cycle in reverse without rebuilding the
coordinate buffer.

### 7.2 The ear-clip loop

Conceptually the algorithm maintains a **circular doubly-linked list**
of polygon vertices, initially containing all `n`, and in each step:

1. Find an **ear**: a vertex `v[i]` whose adjacent edges form a
   *convex* corner (turning the right way for the polygon's winding)
   *and* whose triangle `(v[i-1], v[i], v[i+1])` contains no other
   polygon vertex in its interior.
2. Emit the index triple `(i-1, i, i+1)` to the output.
3. Remove `v[i]` from the linked list. Its neighbours are now
   adjacent to each other.

Repeat until 3 vertices remain. Emit a final triple for those 3 and
stop. Total triples emitted: `n - 2`.

The convexity test classifies each vertex as `CONVEX`, `TANGENTIAL`
(degenerate / collinear), or `CONCAVE` (reflex). It uses the **signed
2D area** of the corner triangle:

```
sign(area2d_signed(v[i-1], v[i], v[i+1]))
   > 0  → CONVEX
   = 0  → TANGENTIAL
   < 0  → CONCAVE
```

A reflex vertex can never be an ear (its corner triangle lies outside
the polygon and contains the whole interior). A tangential vertex is
a borderline case — its triangle has zero area — and is treated
specially below.

### 7.3 The point-in-triangle test

Even a convex vertex is not an ear if any *other* polygon vertex falls
inside its corner triangle. BMesh's reflex/tangential test is, for a
candidate vertex `e` with triangle `(v_prev, v_curr, v_next)`:

For each other polygon vertex `v` whose classification is **not
CONVEX** (reflex or tangential): check whether `v` lies inside the
triangle by testing the three signed areas
`sign(area2d(v_prev, v_curr, v))`, `sign(area2d(v_curr, v_next, v))`,
`sign(area2d(v_next, v_prev, v))`. If all three are non-CONCAVE (i.e.
`>= 0`), `v` is in the triangle (closed test, including the edges)
and the ear is rejected.

The "ignore convex vertices when testing for inclusion" optimisation
is significant: in a convex polygon every vertex is convex, so no
inclusion test is ever needed and the algorithm degenerates to a fan.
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

A naive ear-clipping algorithm restarts the ear search at the first
polygon vertex on every iteration, which produces a **fan
triangulation** for any convex polygon — all triangles share `v[0]` as
a common vertex. Fans are correct but produce very thin slivers if
`v[0]` happens to be a sharp corner.

BMesh deliberately avoids this with two refinements:

- **Advance the search start.** After clipping ear `i`, the next ear
  search begins at `v[i+1]` (or `v[i-1]` in sweep mode — see below),
  not at `v[0]`. This makes ears get clipped roughly evenly around the
  polygon rather than chained off a single vertex.

- **Alternating sweep.** The search direction alternates between
  forward (next-ward) and reverse (prev-ward) on successive iterations,
  conditional on the next-in-direction vertex being a viable candidate.
  This further evens out the triangulation, particularly on polygons
  with one or two awkward concave corners.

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

Each emitted triple is `(prev_index, ear_index, next_index)` — in the
order the linked list neighbours appear at the moment of clipping.
For BMesh's CW-in-2D embedding (the negated projection plus winding
hint `+1`) this produces triangles whose 2D signed area is positive,
which when un-projected back to 3D matches the face's normal
direction.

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
> "What is not parity-relevant" below tracks that swap. §9.5 documents
> the survival contract in full; this section's contract is only about
> *which vertex-triples* are reported.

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

**What is not parity-relevant.** The specific *handle* recorded as
the duplicate — whether the freshly-created `f_new` is appended or
the source face `f` is substituted in its place — is an operator
bookkeeping detail. BMesh swaps the source face's identity into the
last new triangle's slot for unrelated reasons (so the source face's
attributes survive as one of the new tris), and the duplicate-list
recording follows that swap. The *set of duplicate vertex-triples*
reported must match for parity; which specific face handle within
that triple's identity is named the "duplicate" is
implementation-defined.

### 9.5 Source-face-handle survival and positional loop-customdata mapping

Two further behaviours of the destructive operator are observable by a
caller but **invisible to a topology-only canonical comparison** (see
[`MESH_COMPARISON.md`](MESH_COMPARISON.md)): the survival of the source
face's *handle*, and the precise source corner each new triangle corner
inherits its loop-level customdata from. Both are parity contracts a
caller can depend on even though an isomorphism check over the resulting
mesh cannot distinguish a conforming from a non-conforming
implementation. They build directly on the §9.4 edge-reuse surgery;
read that first.

#### Source-face-handle survival

BMesh's per-face triangulate entry point is a **handle-preserving**
operation. A caller that holds the source face's handle (its key) and
keeps using it *after* the call must still find it valid, and it must
refer to **one of the `n − 2` output triangles** — not a dead handle,
not a handle aliased onto an unrelated face. The contract:

- The source face handle remains live across the whole call.
- After the call it identifies exactly one of the output triangles
  (which one is unspecified; only that it is one of them).
- All of the source face's per-face attributes (material index,
  per-face flags, face-domain customdata) are present on whichever
  output triangle the handle now names — the source face's identity,
  not merely a fresh face that happens to share its data.

The mechanism that satisfies this is **reuse of the source face as the
final output triangle** rather than killing it and minting `n − 2`
all-new faces. Concretely, an implementation has two equivalent routes:

- *Rewrite-in-place.* Build the first `n − 3` triangles as new faces,
  then for the last triple rewrite the source face's own loop cycle in
  place so it becomes that triangle — discarding its old (longer) loop
  cycle and installing the three corners of the final triple. The
  handle never changes; only the loops it owns do.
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

This contract refines §9.4's "What is not parity-relevant" note. That
note correctly says *which face handle is named in the duplicate list*
is implementation-defined; it does **not** license killing the source
handle. The duplicate-naming freedom is about the out-list bookkeeping;
the survival of the source handle as a live output triangle is a fixed
contract.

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
