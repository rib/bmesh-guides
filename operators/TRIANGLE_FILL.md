# Triangle Fill

This document describes the **triangle-fill** operation: the "I have a set of
edges that enclose one or more empty regions — span those regions with
triangles" tool. The input is a *set of edges* (not a face, not a single
ordered loop); the operator discovers the closed regions those edges bound,
projects everything onto a best-fit plane, fills each region with a sweep-based
triangulation, and creates the resulting triangles as faces in the mesh. Two
optional post-passes refine the raw fill: **beautify** rotates the fill's
interior diagonals toward better-shaped (more Delaunay-like) triangles, and
**dissolve** removes the fill's interior edges to merge the triangles back into
larger n-gon faces.

It is the workhorse behind the editor's "fill" command on a selected edge loop.
Where `edgeloop_fill` caps a
*single* closed loop with one n-gon, triangle-fill is the general case: many
edges, possibly enclosing several regions and holes, filled with triangles.

```
   input: a closed loop of 6 edges            after fill (use_beauty=false):
   (no face inside)                           strip of 4 triangles

        2 ___________ 3                        2 _______ 3 _______ 4
        /             \                        | \       | \       |
       /               \                       |  \      |  \      |
      1                 4          ===>        |   \     |   \     |
       \               /                       |    \    |    \    |
        \             /                        |     \   |     \   |
         0 _________ 5                          1 _____\ 0 _____\ 5

   six boundary edges, no interior            interior edges 2-0, 3-0, 3-5
                                              give triangles (1,2,0)(2,3,0)
                                              (0,3,5)(3,4,5)
```

The single most important fact about this operator, and the one that governs
its entire test strategy, is in **§1.1**: triangle-fill's fill engine is a
**scanline sweep fill**, *not* a constrained-Delaunay triangulation. It does
**not** consume the [Constrained Delaunay triangulation
prerequisite](../../bmesh-parity/prerequisites/constrained_delaunay.md). A
loopmesh implementation that fills with a CDT will produce a *valid but
different* triangulation, which has direct consequences for how the operator
can be A/B-compared (§9).

The face-creation primitive is the triangle form of `BM_face_create_quad_tri`
(the convenience tri/quad constructor, [`../BMESH_API.md`](../BMESH_API.md) §3),
called with a no-double discipline so a triangle whose three edges already exist
reuses them rather than duplicating. The beautify post-pass is the
`beautify_fill` operator (a sibling fill operator, tracked in the
[Fill operators](../../bmesh-parity/BMESH_PARITY.md) overview);
the dissolve post-pass is built from the Join-Face-Kill-Edge (JFKE) Euler
operator ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.4) via
`BM_faces_join_pair` ([`../BMESH_API.md`](../BMESH_API.md) §5).

---

## 1. Parameters

At the operator (BMOP) level triangle-fill takes one element buffer and three
knobs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The boundary edges to fill. These are treated as an undirected edge *net* — the operator finds the closed regions they bound, it does **not** require them to be given in loop order. Both endpoints of every edge contribute their positions to the fill. |
| `normal` | 3-vector | `(0,0,0)` | The plane normal to project onto. When zero (the default), the operator *derives* a fill normal from the input geometry (§3). When supplied non-zero, it is used directly and the winding-from-boundary heuristic (§4) is skipped. |
| `use_beauty` | bool | `false` | When set, run a beautify pass after the raw fill: rotate the fill's interior edges toward a better-shaped (Delaunay-like) triangulation (§6). |
| `use_dissolve` | bool | `false` | When set, run a dissolve pass after the fill (and after beautify, if both are set): remove every *newly-created interior* edge, joining its two triangles into one face, so the fill comes out as larger n-gons instead of a triangle soup (§7). |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `geom.out` | mixed element set (edges ∪ faces) | Every **new** edge and **new** face the operator created. The input boundary edges are *not* in this slot (they pre-existed); only the interior fill edges and the fill faces are. After a dissolve pass, the joined n-gon faces and the surviving fill edges are reported. |

There is no input-vertex slot: every vertex the fill touches is already an
endpoint of an input edge. The operator **never creates a vertex** — it only
adds interior edges and faces over the existing endpoint set (§2). It also never
deletes an input edge; dissolve only removes edges the fill itself created.

The operator runs under the normals-recalc flag, so new-face normals are brought
up to date as part of its commit pass.

### 1.1 The fill mechanism is a sweep fill, not a CDT

This is the load-bearing design fact. Triangle-fill projects the input edge net
onto a 2D plane and runs a **scanline sweep triangulation** over the projected
edges — the same general-purpose polygon-with-holes fill engine the editor uses
elsewhere. That engine:

- handles **multiple disjoint regions** and **holes** in a single call (a region
  enclosing another region's loop is filled as an annulus, the inner loop left
  empty);
- tolerates **loose edges** (edges in the input that don't bound any region)
  without crashing;
- produces a triangulation that is *some* valid triangulation of each region —
  it is **not** Delaunay-optimal and makes **no** circumcircle guarantee.

The Delaunay-ness only enters *optionally*, and only as a **post-pass**: when
`use_beauty` is set, the beautify operator rotates the fill's interior diagonals
to *approach* a Delaunay triangulation by a local edge-rotation rule (§6). Even
then the result is a *beautified sweep fill*, not a from-scratch CDT, and it can
differ from a true CDT on co-circular configurations.

**Consequence for the CDT prerequisite.** The
[CDT prerequisite](../../bmesh-parity/prerequisites/constrained_delaunay.md)
listed triangle-fill as its "clearest case" with an explicit hedge. The hedge
resolves to: **triangle-fill does not consume the `CdtProvider`.** A loopmesh
triangle-fill that is faithful to BMesh's *output* is built on a sweep fill +
optional beautify, not on `spade`. A CDT-backed fill is a legitimate alternative
*implementation* that produces a valid-but-different triangulation, so it cannot
be isomorphism-pinned to BMesh (§9) — but it is not what BMesh *does*. The CDT
remains the right tool for the operators whose contract is explicitly "Delaunay
triangulation of a constrained region"; triangle-fill's contract is "any valid
triangulation of the bounded regions, optionally beautified," which the sweep
engine satisfies directly.

---

## 2. The structural picture

The operator is purely **additive over a fixed vertex set**:

- **No vertex is created.** Every triangle corner is an existing endpoint of an
  input edge. There is therefore *no positional drift* in the vertex set: the
  output verts are exactly the input edge endpoints.
- **Interior edges are created with a no-double discipline.** Each fill triangle
  has up to three edges; the boundary edges already exist (they are input
  edges), and the interior diagonals are created fresh — unless a diagonal
  happens to coincide with an already-existing edge, in which case it is reused.
  Only the freshly-created interior edges land in `geom.out`.
- **Faces are created per fill triangle**, in a winding consistent with the
  derived or supplied normal (§3, §4). Each new triangle is flagged so the
  beautify and dissolve passes know which faces are "the fill" versus
  pre-existing geometry.

The radial-cycle consequence: each new interior edge starts with a radial cycle
of the two fill triangles flanking it; each input boundary edge gains its one
fill triangle on its radial cycle (so a boundary edge that previously had one
face — the region was a hole in an existing surface — becomes manifold, and a
boundary edge that had zero faces — a free wire loop — gains its first face).

---

## 3. Deriving the fill normal

The fill is a 2D operation, so the operator needs a plane to project onto. The
`normal` parameter, when non-zero, supplies it directly. When it is zero (the
common case), the operator derives one from the input geometry.

The derivation does **not** assume the input loop is planar or convex; it builds
a robust average normal from the local turn at each vertex:

1. For each vertex touched by exactly two input edges, form the two edge
   directions out of that vertex and take their cross product. This is a local
   "corner normal" — its magnitude grows with how square the corner is and
   shrinks toward zero for a straight (collinear) corner.
2. To make the choice of cross-product *sign* deterministic regardless of input
   edge order, the corner normal is sign-normalised by a fixed rule based on the
   two edge lengths (a tie-broken, order-independent convention) so that the
   same corner always yields the same-signed normal.
3. Sort the corner normals by magnitude (squarest corners first) and accumulate
   them into a running fill normal, flipping any corner normal that opposes the
   running sum before adding it. Seeding from the squarest corner and aligning
   the rest makes the accumulation robust to a few near-degenerate corners.
4. If **no** vertex has exactly two input edges (a fully degenerate net), fall
   back to the average of the input vertices' own stored normals.
5. As a final guard, if the derived normal still normalises to zero (genuinely
   degenerate / collinear input), fall back to the +Z axis so the projection is
   at least well-defined.

The derived normal only sets the *projection plane and a default orientation*;
the actual winding of the output faces is then optionally corrected to agree
with any existing boundary faces (§4).

---

## 4. Winding: agreeing with existing boundary faces

A free wire loop has no inherent "front" — either winding is equally valid. But
when the fill abuts existing faces (the loop is the rim of a hole in an existing
surface), the fill triangles should wind the *same way* as those neighbours so
the patched surface has coherent normals.

The operator detects this case while reading the input: if **any** input edge is
a **boundary edge** (an edge with exactly one face already — `BM_edge_is_boundary`,
[`../BMESH_API.md`](../BMESH_API.md) §6), the fill is "rim-of-a-hole" and a
winding vote is taken. This vote runs **only** when the normal was *derived*
(a supplied non-zero `normal` is taken as authoritative and skips the vote).

The vote works per fill triangle: for each of the triangle's edges that is a
*boundary input edge*, compare the direction the existing face traverses that
edge against the direction this fill triangle would traverse it. Agreement votes
one way, disagreement the other. After all triangles vote, if the net tally
favours the opposite orientation, **every** fill triangle is flipped (its second
and third corners swapped) so the whole fill agrees with the existing surface.
The flip is all-or-nothing across the fill — the sweep already produces a
*consistently* wound set of triangles, so only the global orientation is in
question, never an individual triangle.

```
   Two faces that share one manifold edge have coherent normals exactly when
   they traverse that shared edge in OPPOSITE directions.

   In both panels the existing neighbour traverses the shared edge 1->0
   (its winding runs ... 1 then 0 ... along this edge).

   AGREE (keep)                                 DISAGREE (flip all fill tris)
   fill traverses 0->1, opposite the            fill traverses 1->0, same as
   neighbour -> coherent normals                neighbour -> incoherent normals

       existing face                                existing face
      ┌────[1->0]────┐                             ┌────[1->0]────┐
      0──────────────1                             0──────────────1
      └────[0->1]────┘                             └────[1->0]────┘
         fill (kept)                                  fill (flipped)
```

A fill triangle whose edge along the shared boundary runs *opposite* to the
neighbour's traversal is coherent and is kept; one that runs the *same*
direction as the neighbour is incoherent, and the whole fill is flipped to
restore coherence.

---

## 5. Building the fill faces (the surgery)

Once the sweep engine returns its list of triangles (each a triple of input
vertices) and the winding is settled, the operator materialises them:

For each fill triangle `(a, b, c)`:

1. **Create the face** with the triangle form of `BM_face_create_quad_tri`
   ([`../BMESH_API.md`](../BMESH_API.md) §3), passing the three verts and the
   no-double flag. The no-double discipline means: any of the three edges that
   already exists (the boundary edges always do; an interior diagonal might if
   the net pre-wired it) is reused, and only genuinely-missing edges are
   created. The face is built in the settled winding (§4).
2. **Flag the new face** as "fill" so the beautify and dissolve passes can find
   exactly the faces this operator created.
3. **Flag each of the face's edges that is *not* an input boundary edge** as a
   "new" interior edge. These are the edges that (a) go into `geom.out`, and (b)
   are the candidates the dissolve pass will remove (§7). Boundary input edges
   are never flagged new — they pre-existed and must survive.

Because the fill never creates a vertex and reuses every coincident edge, two
fill triangles sharing a diagonal share the *same* edge object, so that diagonal
ends up with both triangles on its radial cycle — exactly the manifold-interior
configuration the dissolve pass needs.

---

## 6. The `use_beauty` pass

When `use_beauty` is set, after the raw fill is built the operator runs the
**beautify_fill** operator over the fill faces and edges (the sibling fill
operator tracked in the [Fill operators](../../bmesh-parity/BMESH_PARITY.md)
overview). Beautify walks the fill's interior edges and, for each manifold interior edge
shared by two fill triangles, considers **rotating** it: the edge `{a,c}` shared
by triangles `(a,b,c)` and `(a,c,d)` can be replaced by the *other* diagonal
`{b,d}` of the quad `a,b,c,d`. The rotation is taken when it improves a local
triangle-quality measure (an angle / circumcircle criterion that drives the
fill toward a Delaunay-like triangulation), and the pass repeats until no
rotation improves the fill.

The effect is purely a re-triangulation of the *interior*: the boundary edges
and the vertex set are untouched; only which interior diagonals are present
changes. The operator merges beautify's output faces and edges back into its own
"fill" flag set so the dissolve pass (if also requested) sees the beautified
edges.

The detailed edge-rotation rule and quality measure are the beautify operator's
own contract; this operator simply invokes it over the fill region. The key
point for triangle-fill is that beautify *approaches* but does not *guarantee* a
true CDT (§1.1): it is a local hill-climb from the sweep fill, so on degenerate
(co-circular) configurations it can settle on a different triangulation than a
from-scratch constrained-Delaunay solver would.

---

## 7. The `use_dissolve` pass

When `use_dissolve` is set, the operator removes the fill's interior edges to
merge the triangles into larger faces — turning a triangulated fill into an
n-gon (or a small set of n-gons) fill. This runs **after** beautify, so it
dissolves the beautified triangulation when both flags are set.

The pass walks every edge flagged "new" interior (§5) and, for each:

- If the edge is **manifold** (`BM_edge_is_manifold`,
  [`../BMESH_API.md`](../BMESH_API.md) §6 — exactly two faces on its radial
  cycle), join its two faces into one with `BM_faces_join_pair` (the JFKE
  primitive, [`../BMESH_API.md`](../BMESH_API.md) §5;
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.4), then kill
  the now-edgeless edge. The joined face is re-flagged "new" so a chain of
  interior edges collapses progressively into one face.
- If the edge ended up with **no** faces (a loose interior edge — possible in a
  degenerate net), kill it.
- If the edge has **one or three-plus** faces (a non-manifold artifact of
  degenerate input), leave it alone — joining is undefined there.

The net result with `use_dissolve` set is that a simple convex loop fills to a
**single n-gon face** (every interior diagonal dissolved away), while a loop with
genuine concavities or holes dissolves as far as the manifold-join rule allows.
This is the path the editor's "fill then make n-gon" behaviour rides on.

```
   raw fill (4 triangles)                  after use_dissolve (1 n-gon)

     5 _______ 4 _______ 3                  5 _______ 4 _______ 3
     |       / |       / |                  |                   |
     |  A   /  |  C   /  |                  |                   |
     |     / B |     / D |       ===>       |                   |
     |    /    |    /    |                  |                   |
     0 _/______1 _/______2                  0 _______ 1 _______ 2

   strip fill, four triangles:             the three interior edges
     A=(5,4,0)  B=(0,4,1)                   4-0, 4-1, 3-1 are JFKE-joined
     C=(4,3,1)  D=(1,3,2)                   away; the six boundary edges
   interior edges: 4-0, 4-1, 3-1           0-1-2-3-4-5 survive
```

Note dissolve only ever removes edges *the fill created*; the input boundary
edges are never flagged "new", so they always survive. A dissolve pass therefore
cannot dig past the fill region into the surrounding mesh.

---

## 8. Edge cases

- **Empty / single-edge input.** Fewer than three edges cannot bound a region;
  the sweep finds no triangles and the operator creates nothing. `geom.out` is
  empty.
- **Open (non-closed) edge net.** The sweep fills only the *closed* regions; a
  dangling chain of edges that doesn't close bounds no region and is ignored.
  No error — the operator fills what it can.
- **Multiple disjoint loops.** Each closed loop is filled independently in the
  one call; the output is the union of all fills. This is why the input is an
  edge *set*, not a single ordered loop.
- **A loop enclosing a hole (annulus).** When one input loop sits inside
  another, the sweep fills the *annular* region between them and leaves the
  inner loop empty — the inner loop is treated as a hole, not filled. This is
  the multi-loop / holes capability of the sweep engine (§1.1).
- **Non-planar input loop.** The fill is computed in the projection plane (§3),
  so a strongly non-planar loop is filled "as seen from" the derived normal. The
  triangulation is valid in projection; the 3D triangles inherit the input
  vertex positions, so they are non-planar in 3D but topologically correct. A
  badly non-planar loop can self-overlap in projection and produce a poor (but
  still valid-topology) fill — supplying an explicit `normal` is the escape
  hatch.
- **Collinear / degenerate input.** Collinearity by itself does *not* make the
  fill a no-op. A **closed** loop whose vertices are collinear still bounds a
  region topologically: the normal cannot be derived, so the +Z fallback (§3)
  takes over and projects the loop onto a line, but the sweep still emits the
  usual n−2 triangles for an n-vertex loop. Those triangles are *zero-area
  slivers* — degenerate in 3D, yet a topologically valid fan (correct vertex
  set, edge count, boundary preservation, and face-corner histogram). A
  5-vertex closed collinear loop, for instance, fills as 3 sliver triangles, not
  nothing. The "creates nothing" outcome belongs to input that bounds **no
  closed region at all** — fewer than three edges (see *Empty / single-edge
  input*) or an open chain that never closes (see *Open (non-closed) edge net*) —
  and is a consequence of there being no region to sweep, not of the geometry
  being collinear.
- **Loop is the rim of an existing hole.** The winding vote (§4) fires (some
  input edge is a boundary edge) and the fill is oriented to match the existing
  surface, patching the hole with coherent normals.
- **Interior diagonal already exists in the mesh.** The no-double face creation
  (§5) reuses it rather than duplicating; that pre-existing edge is *not* flagged
  "new", so a subsequent dissolve pass will not remove it.
- **`use_beauty` + `use_dissolve` together.** Beautify runs first (re-triangulate
  toward Delaunay), then dissolve collapses the beautified interior — so the
  n-gon boundary is the same as dissolve-without-beauty (dissolve removes *all*
  interior edges regardless of which diagonals beautify chose), but any interior
  edges that *survive* dissolve (non-manifold cases) reflect the beautified
  layout.

---

## 9. Equivalence and testing

Triangle-fill is **not naively isomorphism-comparable** against BMesh, and the
reason is the same structural fact as for the
[convex hull](CONVEX_HULL.md) (§9): the *vertex set* is exactly comparable but
the *interior triangulation* is not unique.

- The **vertex set is exactly comparable.** The fill creates no vertices, so the
  output verts are precisely the input edge endpoints — no positional drift, an
  exact free check.
- The **boundary is exactly comparable.** The input edges survive verbatim; the
  fill never removes or moves them.
- The **interior triangulation is not comparable** in the default
  (`use_beauty = false`) case. The sweep fill produces *a* valid triangulation,
  but a loopmesh implementation using a different sweep order — or a CDT (§1.1) —
  legitimately produces a *different* triangulation of the same region. Same
  boundary, same vertices, different interior diagonals; both valid,
  non-isomorphic.

This drives the comparison strategy, in increasing order of what each needs:

1. **`use_dissolve = true` whole-mesh isomorphism (the cleanest strict A/B).**
   When the fill is fully dissolved to a single n-gon (a convex / simple loop),
   the interior triangulation is *gone* — the result is one n-gon over the
   boundary, which **is** isomorphism-comparable regardless of how either side
   triangulated internally. This is the natural first strict scaffold: fill a
   convex loop with `use_dissolve = true` on both sides and compare canonical
   forms. It sidesteps the non-uniqueness entirely. (For loops that dissolve to
   more than one n-gon, the dissolved n-gon *set* is still far more stable than
   the raw triangulation, though not always unique.)
2. **Triangle-count + boundary invariants (always available, default case).**
   For the raw (`use_beauty = false`) fill, assert invariants rather than
   isomorphism: the output is exactly `region_vertex_count − 2` triangles per
   simply-connected region (the sweep, like any fan-free triangulation of a
   simple polygon, emits `n − 2` triangles), every output face is a triangle,
   the boundary edges all survive, the vertex set is unchanged, and the filled
   region's total area equals the polygon area (no gaps/overlaps). This needs the
   invariant/property mesh-comparison layer (`bmesh-parity/FOLLOWUPS.md`), which
   is not yet built.
3. **Injected-triangulation isomorphism (strict, default case).** If both sides
   are fed the *same* triangulation — i.e. loopmesh's fill and BMesh's fill use
   the identical interior diagonals — the raw output is isomorphism-comparable.
   This is the analogue of the convex-hull "inject the same hull" strategy and is
   the only way to strictly A/B the raw surgery; it needs a standalone-callable
   fill shim (see "Oracle availability" below).

### Oracle availability

Running BMesh's `triangle_fill` BMOP as an A/B oracle needs a `bms_triangle_fill`
FFI shim in `bmesh-sys`. **No such shim exists today.** The only triangulation
shim present (`bms_face_triangulate`) wraps the *triangulate-an-existing-face*
path, which is a different operation — it cuts an existing n-gon into triangles;
it does not fill a closed edge loop. The BMOP itself *is* compiled into the
vendored cut (it is a registered operator, unlike the convex-hull dead-end where
the BMOP was compiled out), so a shim is genuinely landable — it just hasn't been
written.

Until that shim lands, a runnable A/B scaffold is **deferred**: strategy 1 (the
clean `use_dissolve` whole-mesh isomorphism) is the first scaffold to write the
moment a `bms_triangle_fill` shim exists, because it is strict, needs no new
comparison infrastructure, and exercises the whole operator end to end.

Strong cases to cover once the shim lands (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed):

- **Convex loop, `use_dissolve = true`.** The clean strict-isomorphism case
  (strategy 1): fills to one n-gon, comparable regardless of triangulation.
- **Convex loop, default params.** The raw triangle fill; pinned by invariants
  (strategy 2) or injected triangulation (strategy 3) — `n − 2` triangles,
  boundary preserved.
- **Convex loop, `use_beauty = true`.** Pins the beautify post-pass; still
  triangulated, still invariant-comparable.
- **Concave loop.** Pins the sweep's handling of reflex corners (no ear across a
  concavity).
- **Annulus (loop enclosing a hole).** Pins the multi-region / hole handling —
  the inner loop must stay empty.
- **Rim-of-a-hole loop (boundary edges present).** Pins the winding vote (§4) —
  the fill must agree with the existing surface's normals.
- **Multiple disjoint loops in one call.** Pins the edge-set (not single-loop)
  contract.
