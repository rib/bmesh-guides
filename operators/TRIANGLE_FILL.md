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

[![The wire hexagon 0–1–2–3–4–5–0 gains four counterclockwise triangles with the same six vertices.](../assets/illustrations/triangle-fill-hexagon-light.webp)](../assets/illustrations/triangle-fill-hexagon-light.webp)

*With beautify and dissolve off, the fill adds the three heavy diagonals 2–4, 1–4 and 1–5. Follow the arrows on either side of each diagonal. The two triangles use it in opposite directions.*

<details markdown>
<summary>Text diagram</summary>

```
   input: a closed loop of 6 edges, no face inside (the fill faces the reader)

        2 ___________ 3          after fill, all options off:
        /             \           fill edges 2-4, 1-4, 1-5
       /               \          triangles (4,3,2) (4,2,1) (5,4,1) (5,1,0)
      1                 4
       \               /
        \             /
         0 _________ 5
```

</details>

The fill engine is a scanline sweep (§1.2.4), not a constrained-Delaunay
triangulation. It does not consume the [Constrained Delaunay triangulation
prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/constrained_delaunay.md). A
fill built on a CDT gives a valid triangulation with other diagonals, which does
not match BMesh.

The face-creation primitive is the triangle form of `BM_face_create_quad_tri`
(the convenience tri/quad constructor, [`../BMESH_API.md`](../BMESH_API.md) §3),
called with a no-double discipline so a triangle whose three edges already exist
reuses them rather than duplicating. The beautify post-pass is the
`beautify_fill` operator (a sibling fill operator, tracked in the
[Fill operators](https://github.com/kurn-app/bmesh-parity/blob/main/BMESH_PARITY.md) overview);
the dissolve post-pass is built from the pairwise form of the composed face
join, `BM_faces_join_pair` ([`../BMESH_API.md`](../BMESH_API.md) §5;
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face join").

---

## 1. Parameters

At the operator (BMOP) level triangle-fill takes one element buffer and three
knobs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The boundary edges to fill. These are treated as an undirected edge *net* — the operator finds the closed regions they bound, it does **not** require them to be given in loop order. Both endpoints of every edge contribute their positions to the fill. |
| `normal` | 3-vector | `(0,0,0)` | The plane normal to project onto. When zero (the default), the operator *derives* a fill normal from the input geometry (§3). When supplied non-zero, it is used directly and the winding-from-boundary heuristic (§4) is skipped. |
| `use_beauty` | bool | `false` | When set, run a beautify pass after the raw fill: rotate the fill's interior edges toward a better-shaped (Delaunay-like) triangulation (§6). |
| `use_dissolve` | bool | `false` | When set, run a dissolve pass after the fill (and after beautify, if both are set): join the fill's faces across its interior edges, so the fill comes out as larger n-gons (§7). |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `geom.out` | mixed element set (edges ∪ faces) | The fill edges and fill faces of §5: what the operator created, plus any existing triangle it used and any existing edge outside the input set that a fill face lies on. Input edges are never listed. After a dissolve pass, the joined n-gon faces and the surviving fill edges are reported. |

There is no input-vertex slot: every vertex the fill touches is already an
endpoint of an input edge. The operator **never creates a vertex** — it only
adds interior edges and faces over the existing endpoint set (§2). It also never
deletes an input edge; dissolve only removes fill edges (§5).

Each new triangle is created with a zero stored normal, and the optional
beautify and dissolve passes run on those. A dissolve merge copies its first
face's stored normal
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "The union's
stored normal"), so a merged face also stores zero inside the body. The operator
carries the framework's normals-refresh flag, so when it runs as the outermost
operator every stored normal in the mesh is recomputed on return
([`../BMESH.md`](../BMESH.md) §11.3). Run nested inside another operator, its
faces keep the zero normal until an outer operator carrying the flag returns.

### 1.1 The fill mechanism is a sweep fill, not a CDT

Triangle-fill projects the input edge net
onto a 2D plane and runs a **scanline sweep triangulation** over the projected
edges — the same general-purpose polygon-with-holes fill engine the editor uses
elsewhere. That engine:

- handles **multiple disjoint regions** and **holes** in a single call (a region
  enclosing another region's loop is filled as an annulus, the inner loop left
  empty) — the region-discovery and hole-handling mechanism is detailed in
  §1.2;
- tolerates **loose edges** (edges in the input that don't bound any region)
  without crashing (the leaf-trim of §1.2.2);
- picks its diagonals by the rules of §1.2.4, which aim at no optimum: the
  result is not Delaunay and carries no circumcircle guarantee.

The Delaunay-ness only enters *optionally*, and only as a **post-pass**: when
`use_beauty` is set, the beautify operator rotates the fill's interior diagonals
to *approach* a Delaunay triangulation by a local edge-rotation rule (§6). Even
then the result is a *beautified sweep fill*, not a from-scratch CDT, and it can
differ from a true CDT on co-circular configurations.

**Consequence for the CDT prerequisite.** The
[CDT prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/constrained_delaunay.md)
listed triangle-fill as its "clearest case" with an explicit hedge. The hedge
resolves to: **triangle-fill does not consume the `CdtProvider`.** A loopmesh
triangle-fill that is faithful to BMesh's *output* is built on a sweep fill +
optional beautify, not on `spade`. The CDT remains the right tool for the
operators whose contract is a Delaunay triangulation of a constrained region.

### 1.2 Region discovery and hole association

The fill runs in four steps on the 2D positions of §3.4:

1. Number the connected components of the edge net (§1.2.1).
2. Snap loose ends onto their own component, then trim dangling chains (§1.2.2).
3. Group components with overlapping bounding boxes into regions (§1.2.3).
4. Sweep each region into triangles (§1.2.4).

No step tests whether one loop lies inside another. A hole stays empty because
the triangles around it use up its edges (§1.2.4, "What stays empty").

The output depends on two orders. Visit order lists the vertices (§3.1), and
the edge list starts as the input edges in input order.

#### 1.2.1 Net → connected components

The input is an undirected edge net over a shared vertex set. The first step
labels each vertex and edge with a **component number** so that two elements
share a number exactly when they're reachable from each other through the net.

Number the components from 0, in the visit order (§3.1) of each one's first
vertex. An edge has the number of its two ends. Any connected-component method
gives the same numbers.

After this step every vertex and edge carries a component number, and the net
is partitioned into disjoint components. A simple closed loop
is one component; two disjoint loops are two components; the rim of an annulus
(outer loop + inner loop, not touching) is **two** components at this stage —
they have not yet been associated.

#### 1.2.2 Snapping loose ends and trimming chains

Both steps use a count per vertex: the number of input edges that end at it. If
any vertex has 252 or more input edges, the call fills nothing. That is a fixed
limit with no geometric meaning.

A count is an unsigned 8-bit number, here and in the sweep (§1.2.4). Raising 255
gives 0 and lowering 0 gives 255. The limit is tested once, on the input edges
alone, so snaps and the sweep's own edges can still take a count past 255. The tests
below read the wrapped number, except where "A count of 1 with 257 edges" says
otherwise.

**Snap.** Visit the vertices in visit order. When a vertex `v` has a count of 1
at that moment, first store its own edge with `v` as the second end. The edge
stays that way round even if `v` does not snap. Then walk the edge list from its
start, skipping `v`'s own edge and edges of other components. For each remaining
edge, with stored ends `a` and `b` in that order, make these tests in turn. The
first one that passes settles `v` and ends its walk.

1. `|v - a| <= 3e-5` on each axis. `v`'s own edge now ends at `a` instead of `v`,
   `a`'s count goes up by one and `v`'s becomes 0.
2. The same test and change for `b`.
3. `v` lies in the bounding box of `a` and `b`, borders included, and the squared
   distance from `a` to the infinite line through `b` and `v` is less than
   `(3e-5)²`. The edge becomes `v–b`, a new edge `a–v` of the same component goes
   to the end of the edge list, and `v`'s count becomes 3.

All three tests run in single precision. The limit in test 3 is the `f32` product
`3e-5 * 3e-5`, one unit in the last place below the `f32` nearest `9e-10`. For the
distance, let `line = v - b` and `side = a - b`. The nearest point on the line is
`b + line * ((line · side) / (line · line))`, and the squared distance is that of
`nearest - a`. It is measured from `a`, not from `v`. Measured from `v` to the
edge, the limit is `3e-5 · |vb| / |ab|`, so it shrinks to nothing as `v` nears
`b`. Components were numbered before the snap, so only a chain attached to a loop
can snap onto it. An example is a chord that stops on the far side of its own
loop. A chain that touches a loop it is not connected to is trimmed.

**Trim.** While some edge has an end with a count of 1, remove that edge and that
end, and lower the other end's count by one. The order of removal does not change
the result, unless a count reads 1 at a vertex with more edges left. A vertex with
256 edges reads 0 and is not trimmed. A loose end that a snap left with a count of 0
is not removed either. It has no edges, but it still counts in its component's
bounding box and in the region's vertex count, and `splice_vertex` (§1.2.4) can
choose it. The splice raises its count to 1, so the `drop_leaves` that follows drops
the new edge. The vertex keeps that count and its `held` mark, and is not chosen
again. If no edge is left after the trim, the fill is empty.

**A count of 1 with 257 edges.** Snaps can give a vertex 257 edges, or 513, and its
count then reads 1. If the snap visits the vertex at that moment, or the trim finds it
so, at once or after removing dangling chains, BMesh takes it for a loose end. The
snap can then move one of its edges to another vertex. The trim removes its edges one
after another, and the order and direction of the edge list decide which ones go. The
trim can also corrupt BMesh's vertex list, and the call may then never return. A port
should not reproduce this. To avoid it, keep the counts of the snap and the trim in a
wider integer, and reduce them modulo 256 once the trim is done. That changes no other
fill. In the sweep a wrapped 1 acts as any other 1.

#### 1.2.3 Grouping components into regions

Take the 2D bounding box of each component's remaining vertices, skipping
components with no edge left. Two boxes overlap when they share any point, so
boxes that only touch count. Components joined by a chain of such overlaps form
one region. Only component boxes are compared. A component that overlaps the box
around two others, but neither of their own boxes, stays out of their region.

A region takes the lowest component number in it, and regions are swept in
ascending order. Its vertices keep visit order and its edges keep edge-list
order, whichever component they came from.

A hole's box lies inside its outline's box, so the two always share a region.
Grouping only decides which vertices and edges one sweep sees. It does not
connect the loops or fill the space between them: two triangles side by side with
overlapping boxes come out as two triangles with an empty gap.

#### 1.2.4 The sweep

The sweep turns one region into an ordered list of triangles. Its edges are
working records. §5 later creates mesh edges only for the sides of triangles. All
arithmetic is single precision on the positions of §3.4, evaluated as written and
without fused multiply-add, with `x` to the right and `y` up.

**Vertex order.** Sort the region's vertices by descending `y`, then ascending
`x`, comparing exactly. Vertices at the same position keep visit order.

**Fans.** An edge's upper end is the one that comes first by position, and the
other is its lower end. When both ends have the same position, the first stored
end is the upper one. A fan holds the edges whose upper ends share one position.
Its edges run from left to right, in ascending order of this key:

```rust
fn fan_key(upper: Vec2, lower: Vec2) -> f32 {
    let rise = lower.y - upper.y; // zero or negative
    if rise == 0.0 { 1.0e10 * (lower.x - upper.x) } else { (upper.x - lower.x) / rise }
}
```

The factor `1.0e10` stands in for the infinite slope of a level edge, and the
length beside it puts the shorter of two level edges first.

To add an edge, walk the fan from the left and insert it before the first edge
with a greater key. If the walk first meets an edge with the same lower end, the
new edge is a duplicate and is not added. Add the region's edges in edge-list
order, leaving out any whose two ends have become the same vertex. Leaving an
edge out changes no count.

**State.** The sweep keeps:

- the count of each vertex, continuing from the trim and still modulo 256;
- a `held` mark on each vertex, clear at the start, which hides the vertex from
  the interior test;
- for each edge, whether it is an input edge (a snap's new edge included) or was
  added by the sweep;
- whether the region is plain. It is plain when no vertex had a count above 2
  after the trim. A region with a junction is not plain, but a vertex whose 256 or
  258 edges read 0 or 2 does not count as a junction.

Two actions take an edge out of its fan. To retire it, lower the counts of both
ends by one. To drop it, lower only the counts that are above 1, and leave the
`held` marks alone. `drop_leaves(fan, is_leaf)` goes through the fan once from left
to right and drops each edge that has an end whose count passes `is_leaf` at that
moment. Before a fan is swept, only a count of 1 passes. After each step 0 passes
too. An edge can have an end with a count of 0 only when that count has wrapped. If a
splice raises the apex to 256 edges, for example, the drop that follows empties the
fan.

**The sweep.** Visit the fans in vertex order:

```rust
for fan in fans_in_vertex_order {
    drop_leaves(fan, |count| count == 1);
    for edge in fan { held[edge.lower] = true; }
    while fan.len() >= 2 {
        if triangles.len() == 2 * region_vertex_count { return triangles; }
        let (left, right) = (fan[0], fan[1]);
        let (l, apex, r) = (left.lower, left.upper, right.lower);
        if l == apex || r == apex { break; } // only when 2D positions coincide
        if let Some(s) = splice_vertex(l, apex, r) {
            fan.insert(1, added_edge(apex, s)); // between left and right
            held[s] = true;
            count[apex] += 1;
            count[s] += 1;
        } else {
            triangles.push([l, apex, r]);
            retire(left);
            held[l] = false;
            if region_is_plain && right.is_input {
                retire(right);
                held[r] = false;
            }
            close(l, r);
        }
        drop_leaves(fan, |count| count <= 1);
    }
    if fan.len() == 1 {
        let last = fan[0];
        retire(last);
        held[last.lower] = false;
    }
}
```

`triangles` holds this region's triangles only. The stop at twice the vertex count
is a guard: some crossing nets, and many upright collinear loops (§8), would never
finish without it. It also cuts short some that would. Later regions are still swept.

`close(l, r)` adds the edge `l–r`, `l` stored first, to the fan it belongs to and
raises both counts by one. If it is a duplicate there, nothing is added and the
counts stay as they were. In a plain region a duplicate also retires the edge
already there between `l` and `r`, input or added, if there is one. When `l` and `r`
share a 2D position, the fan can hold both an edge stored `l–r` and one stored
`r–l`, because duplicates are judged by lower end alone. The leftmost of the two is
then retired. An edge stored `r–l` does not by itself make `l–r` a duplicate: `l–r`
is added and nothing is retired.

**One vertex at both ends.** Two edges of a fan can have the same lower end when
several vertices share the apex's position. `close` can then add an edge to the fan
being swept, and it does not mark the lower end `held`. A later splice can go to
that vertex, and a splice is not checked for duplicates. If the two edges become
`left` and `right`, `l` and `r` are one vertex. The fan does not end there. The
rules above apply unchanged: the candidate is spliced or emitted as `[l, apex, l]`,
and `close(l, l)` adds an edge from `l` to itself, which raises `l`'s count by two,
unless it is a duplicate. For example, the loop `0 1 2 3 4` with vertex 0 at
`(1, 0)`, 1 at `(1, 1)` and the other three at `(1, 2)` gives
`(1,2,3) (4,3,1) (1,3,1)`.

No valid face has the corners `[l, apex, l]`, but BMesh builds one in §5. Two of its
sides are the edge between `l` and the apex. The third is `l`'s anchor edge
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5, "The disk's
anchor edge"), whatever its other end. In the vote of §4 the first two sides cancel.
The third votes if the anchor edge is a boundary input edge: `+1` when the existing
face runs that edge away from `l`, `-1` when it runs it towards `l`. In §7 every use
of an edge by this face counts as a face. In the example, `1–3` therefore has four
and stays under `use_dissolve`; without the malformed face, `(1,2,3)` and `(4,3,1)`
join into a quad. An implementation that leaves the face out must still sweep as if
it had been emitted, or later triangles can differ.

**Interior test.** `splice_vertex` looks for vertices inside the triangle. A
vertex `s` is tested only if it comes after the apex in vertex order, is not
`held`, and has `s.y > min(l.y, r.y)`. It is inside when it passes all three
sides `l → apex`, `apex → r` and `r → l`:

```rust
fn passes(from: Vec2, to: Vec2, s: Vec2) -> bool {
    let side = (to.x - from.x) * (from.y - s.y) + (from.y - to.y) * (from.x - s.x);
    side > 0.0 || (side == 0.0 && s != from && s != to)
}
```

A vertex on the triangle's border is therefore inside. One at the exact position
of a corner is not.

**Splice vertex.** If several vertices are inside, take the one with the smallest
angle at `l`, between the directions to the apex and to `s`. Compare cosines and
replace the current choice only for a strictly greater one, so the earliest in
vertex order wins a tie. The cosine is the dot product of `l - apex` and `l - s`,
each multiplied by the reciprocal of its length. A vector with squared length
`1e-35` or less counts as zero.

**What stays empty.** A triangle needs two neighbouring edges of one fan. In a
plain region each input edge serves one triangle and is then gone, whether it was
that triangle's left, right or closing side. The triangles in the band around a
hole use the hole's edges from outside, so the pair that would frame the hole never
comes up. The interior test does not protect a hole: a three-sided hole has no
vertex inside it.

Loops side by side keep their gap because no splice joins them, and a gap between
unjoined loops has no fan of its own. A candidate at a notch of one loop can
contain a vertex of the other. The line from `l` to that vertex leaves the first
loop either at `l`, past the loop's other edge there, or across an edge further on.
In both cases that edge has an end inside the triangle at a smaller angle. A vertex
of the other loop therefore never has the smallest angle, and no splice goes to it.

In a region with a junction, an input edge is not retired when it is a triangle's
right or closing side, and it can serve one on its other side too. A hole there is
usually filled as well, and so can be a notch in the outline that opens downward in
the 2D frame.

**Worked example.** A triangle with a triangular hole, in 2D positions: outline
`A (0, 6)`, `B (6, -4)`, `C (-5, -5)`; hole `p (-1, 1)`, `q (1, -1)`,
`r (-2, -2)`. The input edges are `AB, BC, CA, pq, qr, rp`.

[![The sweep fills the space between the wires A–B–C–A and p–q–r–p with six triangles, leaving p–q–r empty.](../assets/illustrations/triangle-fill-hole-light.webp)](../assets/illustrations/triangle-fill-hole-light.webp)

*The six heavy edges join the two wires. Start at C and follow the edges to p, then r and back to C. This is the triangle that uses p–r from outside the hole in step 4.*

<details markdown>
<summary>Text diagram</summary>

```text
                     A                       vertex order: A p q r B C
                  ... ...
                ...      ...                 fans of the input edges:
              ..            ..                 A: C B
            ..                ...              p: r q
           .    p                ...           q: r
         ..    . ....               ...        r: none
       ..     .      ..q               ..      B: C
      .      r ......                    ...   C: none
    ..                                      ..
  ..                     .....................B
 C.......................
```

</details>

Every count starts at 2, so the region is plain. Fans are listed left to right by
lower end, and `+` marks an edge the sweep added.

| Step | Fan | `l`, apex, `r` | Result |
|---|---|---|---|
| 1 | A: `C B` | `C A B` | `p`, `q` and `r` are inside. `p` has the smallest angle at `C`: splice `A–p` |
| 2 | A: `C p+ B` | `C A p` | emit; retire `A–C`; add `p–C` |
| 3 | A: `p+ B` | `p A B` | emit; retire `A–p` and the input edge `A–B`; add `p–B` |
| 4 | p: `C+ r q B+` | `C p r` | emit; retire `p–C` and the input edge `p–r`; add `r–C` |
| 5 | p: `q B+` | `q p B` | emit; retire `p–q`; add `q–B`; drop `p–B`, because `p`'s count is 1 |
| 6 | q: `r B+` | `r q B` | emit; retire `q–r`; add `r–B`; drop `q–B` |
| 7 | r: `C+ B+` | `C r B` | emit; retire `r–C`; `C–B` exists, so retire it; drop `r–B` |

Step 4 uses the hole's edge `p–r` from outside. That leaves `p–q` without a
neighbour on the hole's side, so the triangle `r p q` is never a candidate. The
output, in order, is `CAp, pAB, Cpr, qpB, rqB, CrB`.

---

## 2. The structural picture

The operator is purely **additive over a fixed vertex set**:

- **No vertex is created.** Every triangle corner is an existing endpoint of an
  input edge. There is therefore *no positional drift* in the vertex set: the
  output verts are exactly the input edge endpoints.
- **Interior edges are created with a no-double discipline.** Each fill triangle
  has up to three edges; the boundary edges already exist (they are input
  edges), and an interior diagonal is created unless its two vertices already
  share an edge, which is then reused.
- **Faces are created per fill triangle**, in a winding consistent with the
  derived or supplied normal (§3, §4), and flagged as fill faces for the beautify
  and dissolve passes (§5).

In a plain region with no reused edges, where loops neither cross nor touch, each
fill edge ends with two fill triangles on its radial cycle and each input edge left
after the trim gains one. Slivers between vertices in line can break this. In a
region with a junction, an input edge can gain two (§1.2.4).

---

## 3. Deriving the fill normal

The fill is a 2D operation, so the operator needs a plane to project onto. A
non-zero `normal` parameter supplies it directly. When `normal` is zero, the
operator derives one from the input edges by summing per-corner cross products
(§3.1, §3.2). Whichever way it was obtained, the normal also fixes which side the
fill faces before any winding vote (§3.3). The input loop need not be planar or
convex.

### 3.1 Corner normals

**Visit order.** Vertices are visited in the order they first appear while walking
the input `edges` buffer from its start, each edge contributing its first stored
endpoint and then its second. A vertex seen again later keeps its first position.
Both the corner list below and the fallback sum in §3.2 use this order.

**Which vertices are corners.** A vertex is a corner when exactly two edges of
the input set meet at it. Edges at the vertex that are not in the input set are
ignored. A vertex with three or more input edges is not a corner. The count is
taken over the whole input set before the loose-edge trim of §1.2.2, so the inner
vertices of a dangling chain are corners and contribute to the normal even
though the sweep later drops their edges.

**The corner normal.** At corner `v`, call `near` the far end of the shorter of
its two input edges and `far` the far end of the longer one. The corner normal is

```text
corner_normal = (near - v) × (far - v)
```

which is the normal of the triangle `v → near → far`. Lengths are compared as
squared lengths in single precision. When the two squared lengths are exactly
equal, the edges are taken in the order a walk of `v`'s disk cycle from its
anchor reaches them
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5, "The disk's
anchor edge"), not in input-buffer order. With `first` and `second` the far ends
of the edge reached first and second,

```text
corner_normal = (first - v) × (second - v)      // only when the lengths tie
```

On a vertex whose edges were created in order and never removed, disk order is
the order the two edges were attached to `v`. The corner's **magnitude** is the
squared length of `corner_normal`, summed `x² + y² + z²` in that order.

Negating both difference vectors leaves a cross product unchanged, bit for bit,
so it does not matter whether the directions are taken into `v` or out of it.
Swapping the two operands negates it, and the sign reaches the output face
winding (§3.3).

### 3.2 Accumulating the normal

1. **Sort** the corners by magnitude, largest first. Corners of equal magnitude
   keep visit order. BMesh sorts with the C library's `qsort`, which does not
   promise stability, but the GNU C library's implementation used by the
   reference build is a merge sort and keeps equal keys in order. A parity
   implementation uses a stable sort. The first corner after sorting is the
   **seed**: the corner of largest magnitude, and among equal magnitudes the
   first visited.
2. **Accumulate.** Set the running sum to the seed's corner normal. Then walk the
   sorted corners from the first, the seed included, so the seed is counted
   twice. Negate any corner normal whose dot product with the running sum is
   negative, and add it to the sum. A dot product of exactly zero keeps the
   corner's sign. Zero-magnitude corners (straight corners) add nothing.
3. **No corners at all.** When no visited vertex is a corner, the sum is
   instead the sum of the stored normals of every visited vertex. This fallback
   applies only when the corner list is empty. If corners exist but every one
   has zero magnitude (a closed collinear loop), the stored vertex normals are
   not consulted and the sum stays zero.
4. **Normalise, with a zero guard.** If the squared length of the vector is
   greater than `1e-35`, multiply it by the reciprocal of its length. Otherwise,
   including when any component is NaN (the comparison then fails), the fill
   normal is +Z. The guard runs on the supplied path as well. A `normal` parameter counts as
   supplied unless all three components are exactly zero, so a tiny or NaN
   supplied normal becomes +Z and the vote of §4 stays skipped.

```rust
const MIN_NORMAL_LENGTH_SQUARED: f32 = 1.0e-35;

/// Returns the fill normal and whether the §4 vote may run.
fn fill_normal(mesh: &Mesh, input_edges: &[EdgeRef], supplied: Vec3) -> (Vec3, bool) {
    let derived = supplied == Vec3::ZERO; // exact test on all three components
    let raw = if derived { corner_normal_sum(mesh, input_edges) } else { supplied };
    let length_squared = raw.length_squared();
    // `>` is false for NaN, so a NaN vector also falls back to +Z
    let normal = if length_squared > MIN_NORMAL_LENGTH_SQUARED {
        raw * (1.0 / length_squared.sqrt())
    } else {
        Vec3::Z
    };
    (normal, derived)
}

fn corner_normal_sum(mesh: &Mesh, input_edges: &[EdgeRef]) -> Vec3 {
    let visit_order = vertices_in_first_appearance_order(mesh, input_edges);
    let mut corners: Vec<(f32, Vec3)> = Vec::new();
    for &v in &visit_order {
        // the two input edges at v, in disk-walk order from v's anchor
        let Some([edge_a, edge_b]) = exactly_two_input_edges(mesh, v, input_edges) else {
            continue;
        };
        let to_a = mesh.position(mesh.other_vert(edge_a, v)) - mesh.position(v);
        let to_b = mesh.position(mesh.other_vert(edge_b, v)) - mesh.position(v);
        // shorter direction first; on an exact tie, disk order
        let corner_normal = if to_a.length_squared() > to_b.length_squared() {
            to_b.cross(to_a)
        } else {
            to_a.cross(to_b)
        };
        corners.push((corner_normal.length_squared(), corner_normal));
    }

    if corners.is_empty() {
        return visit_order.iter().map(|&v| mesh.stored_normal(v)).sum();
    }

    corners.sort_by(|a, b| b.0.total_cmp(&a.0)); // stable, largest first
    let mut sum = corners[0].1; // the seed, counted again in the loop
    for &(_, corner_normal) in &corners {
        sum += if sum.dot(corner_normal) < 0.0 { -corner_normal } else { corner_normal };
    }
    sum
}
```

The normal is derived once per call, from every input edge, before regions are
found. Two disjoint loops filled in one call share one projection plane and one
default facing.

### 3.3 Which side the fill faces

Every triangle the sweep emits faces along the fill normal `n`: seen from the tip
of `n`, its corners run counter-clockwise. This holds whether `n` was supplied or
derived, for every region in the call, including a region that is a single
3-vertex loop (§4.1). A supplied normal is final. A derived normal is the
default, and the winding vote of §4 may flip the whole fill.

The facing comes from the sweep's 2D frame (§3.4). The projection uses a rotation
whose third axis is `-n`, so the 2D axes satisfy `x × y = -n`. At each apex the sweep
emits its candidate triangle (§1.2.4) as `(lower-left end, apex, lower-right
end)`, which is clockwise in that frame. Clockwise about `-n` is
counter-clockwise about `n`. An implementation that projects differently must
still produce triangles facing `+n`.

For a planar loop every corner normal is parallel to the plane normal, so the
alignment step only fixes signs and the derived normal points the same way as
the seed's corner normal. A free planar fill therefore faces the corner normal
(§3.1) of the seed (§3.2 step 1).

[![From vertex 0 the square winds counterclockwise through 1, 2, 3 and back to 0. The rectangle winds clockwise through 3, 2, 1 and back to 0.](../assets/illustrations/triangle-fill-winding-light.webp)](../assets/illustrations/triangle-fill-winding-light.webp)

*The inset arrows trace two separate fills after dissolve, viewed
from +Z. From the seed at 0, the square’s walk follows e0 to 1
because the lengths tie and e0 comes first in disk order. The
rectangle’s walk follows the shorter e3 to 3.*

<details markdown>
<summary>Text diagram</summary>

```text
   unit square, edges created and passed in the order
   e0 = 0-1, e1 = 1-2, e2 = 2-3, e3 = 3-0

     3 ─────── 2      all four corners tie on magnitude; the seed is vertex 0,
     │         │      the first endpoint of e0. Its edges tie on length, so
     │         │      disk order decides: e0 then e3, giving
     │         │      (1 - 0) × (3 - 0) = +Z.
     0 ─────── 1      Every fill triangle faces +Z, so the outline, and the
                      n-gon left by use_dissolve, wind 0 → 1 → 2 → 3.

   2 × 1 rectangle, same vertex and edge order

     3 ───────────────── 2    the corners still tie on magnitude, so the seed
     │                   │    is again vertex 0. Its edge e3 (length 1) is
     │                   │    shorter than e0 (length 2): near = 3, far = 1,
     0 ───────────────── 1    (3 - 0) × (1 - 0) = -Z.
                              Every fill triangle faces -Z, so the outline
                              winds 0 → 3 → 2 → 1.
```

</details>

The two shapes have the same vertex order and the same edge order, yet fill with
opposite windings, because the seed corner's edge lengths decide the sign.

### 3.4 The 2D frame

The sweep's 2D positions come from the fill normal `n` in single precision. To
normalise here means to multiply each component by the reciprocal of the length.
`n` is normalised once more after §3.2 step 4, and a sum of corner normals also
once before that step. The repeats can move the last bit, which decides between
vertices that would otherwise be level.

```rust
fn fill_frame(n: Vec3) -> (Vec3, Vec3) {
    let m = -n;
    let level = m.x * m.x + m.y * m.y; // squared length of m's xy part
    if level <= f32::EPSILON {
        return (if m.z < 0.0 { -Vec3::X } else { Vec3::X }, Vec3::Y);
    }
    let scale = 1.0 / level.sqrt();
    let x_axis = Vec3::new(m.y * scale, -m.x * scale, 0.0);
    (x_axis, m.cross(x_axis))
}
```

A vertex at `p` gets the 2D position `(x_axis · p, y_axis · p)`, each dot product
summed in `x, y, z` order. None of this uses fused multiply-add. For `n = +Z` the
2D `x` axis is `-X`, so the sweep runs from high `Y` to low, and from high `X` to
low among level vertices.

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

The vote runs after the sweep, over every triangle it produced in the call, and
before any face is built. For each triangle side, taken in the triangle's
winding as the directed pair `a → b`, look up an existing edge between `a` and
`b`, with `b` as `v1` ([`../BMESH_API.md`](../BMESH_API.md) §6). The side votes only
if that edge exists, is in the input set, and is a boundary edge. A boundary edge
outside the input set does not vote, even when a fill diagonal lands on it. The vote
is:

- `+1` when the edge's one existing face runs it `b → a`, opposite to the
  triangle. The two faces would have coherent normals.
- `-1` when the existing face runs it `a → b`, the same way as the triangle.

If the total is negative, every fill triangle is flipped by swapping its second
and third corners. A total of zero or more keeps the sweep's winding, which faces
the derived normal (§3.3).

There is one tally and one decision per call, not per region. Triangles of every
region add to the same total, and the flip, when taken, applies to every region.
A region with no boundary input edge contributes nothing to the total but still
follows the decision: a free loop filled in the same call as the rim of a hole is
flipped whenever the rim is.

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

### 4.1 A 3-vertex loop

A closed loop of three edges is filled like any other region: its normal comes
from §3, the sweep emits one triangle facing it (§3.3), and the vote of §4
applies. Its three corners have the same magnitude in exact arithmetic, the
square of twice the triangle's area, but the single-precision values can differ
in their last bits. The seed rule (§3.2 step 1) compares the computed values,
so the seed is not always the first visited corner.

---

## 5. Building the fill faces (the surgery)

The triangles become faces in the order the sweep emitted them, region by region
(§1.2.3, §1.2.4), after the vote of §4. A triangle is a triple `(a, b, c)`:
left lower end, apex, right lower end, or left, right, apex when the vote flipped
the fill. A triple that names one vertex twice takes the sides given in §1.2.4, "One
vertex at both ends", in step 1. For each triple:

1. **Find or create its sides** in the order `c–a`, `a–b`, `b–c`. A side whose
   two vertices already share an edge uses that edge. If there are several, it uses
   the one `BM_edge_exists` returns with the side's first vertex as `v1`
   ([`../BMESH_API.md`](../BMESH_API.md) §6). Otherwise a new edge is created with its
   ends stored in that direction ([`../BMESH_API.md`](../BMESH_API.md) §3).
2. **Find or create the face.** If a face on exactly these three vertices already
   exists, the operator uses it unchanged, with its own winding and data.
   Otherwise it creates one on the sides of step 1, whose first corner is `a`.
3. **Flag the face** as a fill face, whether it was created or found.
4. **Flag each edge the face lies on that is not an input edge** as a fill edge,
   whether it was created or found. Read the edges from the face. If two parallel
   edges join a pair of its corners, a found face can lie on one of them while step 1
   found the other. The edge step 1 found is then not flagged for this triangle.

`geom.out` lists the fill edges, then the fill faces, each in storage order. The
dissolve pass works on the fill edges (§7). An edge that was in the mesh but not
in the input set is therefore reported, and can be dissolved, once a fill face lies
on it. Input edges are never fill edges.

Two triangles created on the same edge share the edge object, so an interior
diagonal has both on its radial cycle. Two triangles that name a side in opposite
directions can get different edges only if parallel edges already join its ends
(step 1).

**Example: two edges on one diagonal.** The rhombus `0 (0, 1)`, `1 (-3, 0)`,
`2 (0, -1)`, `3 (3, 0)` is filled along `+Z`, which gives `3-0-1` and `2-3-1`. Two
edges join 1 and 3: `P`, which step 1 finds from either end, and `Q`. The input is the
four sides, and also `P` or `Q` where the table says so.

| Faces before the call | Also in the input | Fill edges | With `use_beauty` (§6) | With `use_dissolve` (§7) |
|---|---|---|---|---|
| both on `Q` | none, or `P` | `Q` | `Q` is rotated to `0-2` | the faces join across `Q`; `P` stays |
| both on `P` | none, or `Q` | `P` | `P` is rotated to `0-2` | the faces join across `P`; `Q` stays |
| both on `Q` | `Q` | none | no change | no change |
| both on `P` | `P` | none | no change | no change |
| `0-1-3` on `Q`, no other | none | `P` and `Q`, one face each | no change | no change |

The edge without a face is not a fill edge, so the dissolve pass does not kill it. In
the last row the second triangle is created on `P`.

---

## 6. The `use_beauty` pass

When `use_beauty` is set, the operator builds the whole raw fill (§5) and then runs
the [beautify-fill operator](BEAUTIFY_FILL.md) on it, with the AREA metric and no
tag restriction. It does not run the per-polygon 2D pass that triangulate uses
([`BEAUTIFY_FILL.md`](BEAUTIFY_FILL.md) §1.1).

**Input.** `faces` holds the fill faces and `edges` holds all the mesh's edges
except the input edges, both in storage order ([`../BMESH.md`](../BMESH.md) §3).
The order of the edges seeds the worklist, so it matters when costs tie. The order
of the faces has no effect. An edge can rotate only if it has exactly two faces
and both are fill faces. §5 step 4 flags every edge of a fill face that is not an
input edge, so passing the fill edges alone, in storage order, gives the same
result. This needs the edges read from the faces: a list of the sides step 1 found
can miss an edge that rotates.

The pass reads the mesh as §5 left it:

- The faces have their final winding, after any vote of §4. Each face that §5 created
  took the radial entry of its three edges when it was built
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2), so an edge's
  entry is on whichever of its created faces was built last. An edge whose two faces
  were both found keeps the entry it had. The entry loop runs the way its face winds.
  It decides which corner is `v2` in the cost
  ([`BEAUTIFY_FILL.md`](BEAUTIFY_FILL.md) §2) and which face the rotation takes first.
- Edges and faces that §5 found take part like created ones. A found face keeps
  its own winding. A rotation can remove a found edge or face, and what the new
  ones copy from it follows
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge rotate".

**Rotation.** The edge `{a,c}` shared by triangles `(a,b,c)` and `(a,c,d)` can be
replaced by the other diagonal `{b,d}` of the quad `a,b,c,d`. The rotation is taken
when it improves the AREA metric ([`BEAUTIFY_FILL.md`](BEAUTIFY_FILL.md) §4.2) and
no edge joins `b` and `d` yet. The order of the rotations and the end of the pass
follow [`BEAUTIFY_FILL.md`](BEAUTIFY_FILL.md) §5.

**Result.** The input edges and the vertex set are untouched. Every new diagonal
becomes a fill edge, and the two faces beside it become fill faces. The edges and
faces that rotations removed drop out, and the rest stay as §5 flagged them. A
dissolve pass works on the result, and `geom.out` lists what is left in the storage
order at the end of the call.

The detailed edge-rotation rule and quality measure are the beautify operator's
own contract; this operator simply invokes it over the fill region. The key
point for triangle-fill is that beautify *approaches* but does not *guarantee* a
true CDT (§1.1): it is a local hill-climb from the sweep fill, so on degenerate
(co-circular) configurations it can settle on a different triangulation than a
from-scratch constrained-Delaunay solver would.

---

## 7. The `use_dissolve` pass

`use_dissolve` joins faces across the fill edges (§5, and §6 after a beautify
pass). It runs after beautify when both flags are set.

Walk the mesh's edges once, in the storage order ([`../BMESH.md`](../BMESH.md) §3)
they have after any rotations. At each fill edge, count the faces it has at that
moment, faces outside the fill included:

- **Two.** Join them with the pairwise, non-deleting face join
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face join"),
  taking the face of the edge's radial-entry loop first. If the join succeeds,
  the union becomes a fill face and the edge is killed. If it is refused, the
  edge stays and is not tried again.
- **None.** Kill the edge.
- **One, or three or more.** Leave it.

**When a join is refused.** The union's rim is made of the edges that exactly one
of the two faces uses. The join is refused unless the rim is one closed loop that
passes no vertex twice. Two faces that share an edge and also touch somewhere
else, at a vertex or along another stretch, therefore stay apart, and that keeps a
hole open. There is no other condition. In particular, an edge that links a hole to
the outline is joined across like any other.

Faces that share one run of consecutive edges do join. The rest of the run loses
its faces. Its fill edges are killed if the walk has yet to reach them. Its input
edges stay as wire edges, and the vertices along it stay too.

If both faces run the edge in the same direction, the join first reverses the
second face. A refused join leaves it reversed. If the union has the same edges
as a face already in the mesh, both faces stay.

**Order.** The order decides which edges survive around a hole. On a mesh with no
free edge slots, the edges the call creates follow all older ones, in the order of
§5. Each beautify rotation puts its new edge in another slot than the edge it
replaces ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge
rotate", *Storage slots*).

**Example.** In the fill of §1.2.4 the fill edges in storage order are
`pC, Ap, Bp, rC, Bq, Br`:

| Edge | Faces | Result |
|---|---|---|
| `p–C` | `C p r`, `C A p` | `p r C A` |
| `A–p` | `p r C A`, `p A B` | `p r C A B` |
| `B–p` | `p r C A B`, `q p B` | `p r C A B q` |
| `r–C` | `p r C A B q`, `C r B` | refused: `B` would come twice |
| `B–q` | `p r C A B q`, `r q B` | refused: `r` would come twice |
| `B–r` | `C r B`, `r q B` | `C r q B` |

The hole ends between a 6-gon and a 4-gon, joined along `r–C` and `B–q`. The same
happens to a square around a square, both axis-aligned, with half-widths 4 and 1.
Five joins take in six of its eight triangles and make an 8-gon, the next two edges
are refused, and the last joins the two triangles left over into a 4-gon.

A simple loop with no other input edges inside it dissolves to one face. Here the
fill faces the reader:

```
   raw fill (4 triangles)                  after use_dissolve (1 n-gon)

     5 _______ 4 _______ 3                  5 _______ 4 _______ 3
     |                   |                  |                   |
     |  fill edges       |       ===>       |                   |
     |  2-4, 2-5, 0-2    |                  |                   |
     0 _______ 1 _______ 2                  0 _______ 1 _______ 2
```

---

## 8. Edge cases

- **Empty / single-edge input.** Fewer than three edges cannot bound a region;
  the sweep finds no triangles and the operator creates nothing. `geom.out` is
  empty.
- **Open (non-closed) edge net.** The sweep fills only the *closed* regions; a
  dangling chain of edges that doesn't close bounds no region and is ignored.
  No error — the operator fills what it can.
- **Multiple disjoint loops.** Each closed loop is a separate connected
  component (§1.2.1) and is filled independently in the one call; the output is
  the union of all fills. This is why the input is an edge *set*, not a single
  ordered loop. The loops are triangulated separately but share one derived
  normal (§3.2) and one winding decision (§4), so every loop faces the same side
  of that normal. Loops with overlapping 2D bounding boxes share one sweep
  (§1.2.3), and the space between them stays empty (§1.2.4).
- **A loop enclosing a hole (annulus).** The band between the loops is filled and
  the inner loop stays empty, because the band's triangles use up the hole's edges
  (§1.2.4, "What stays empty"). A loop inside the hole is filled again.
- **A junction in the input.** When three or more input edges meet at a vertex, as
  a chord makes them do, every hole of that region can be filled too (§1.2.4).
- **More than 255 edges at a vertex.** Its count wraps (§1.2.2), which changes the
  fill. Take 123 triangles that share only a hub, and five more whose last side stops
  within the snap distance of it. The hub has 251 input edges and 256 after the snap.
  It reads 0, the region counts as plain, and the fill is the 128 triangles. Below 256
  the hub is a junction, and gaps between the triangles are filled too. The sweep's own
  edges can wrap a count without any loose end.
- **Non-planar input loop.** The fill is computed in the projection plane (§3),
  so a strongly non-planar loop is filled "as seen from" the derived normal. The
  triangulation is valid in projection; the 3D triangles inherit the input
  vertex positions, so they are non-planar in 3D but topologically correct. A
  badly non-planar loop can self-overlap in projection and produce a poor (but
  still valid-topology) fill — supplying an explicit `normal` is the escape
  hatch.
- **Collinear or edge-on loop.** A closed loop with no projected area is still
  swept and gives zero-area triangles. A collinear loop whose corner normals are
  all exactly zero gets the normal +Z (§3.2). If rounding leaves some of them
  non-zero, the derived normal follows that noise. Each triangle is
  `(left, apex, right)` as always, so the fan order fixes its winding.
  - *Level in the 2D frame.* The sweep starts at the leftmost vertex. No vertex is
    above the lower of `l` and `r`, so the interior test never fires, and an
    `n`-vertex loop gives `n − 2` triangles. The nearer of the apex's two
    neighbours along the line is `l` and the farther one is `r`. Five vertices at
    2D `x = 0, -1, -3, -4, -2`, joined in that order as vertices 0 to 4, give
    `(2,3,4) (4,2,1) (1,4,0)`.
  - *Upright in the 2D frame.* Every fan key is zero, so a fan's order is the order
    its edges were added. Vertices between the ends lie on the triangle's border,
    which counts as inside, so splices happen and the number of triangles is often
    not `n − 2`.
  - *Any other line.* Rounding decides which vertices the interior test accepts.

  The fill is empty when no edge is left after the trim or a vertex has 252 or more
  input edges (§1.2.2). It can also be empty when vertices of a loop share a 2D
  position. Such vertices can also give a triangle with one vertex at both ends
  (§1.2.4).
- **Loop is the rim of an existing hole.** The winding vote (§4) fires (some
  input edge is a boundary edge) and the fill is oriented to match the existing
  surface, patching the hole with coherent normals.
- **Interior diagonal already exists in the mesh.** The fill reuses the edge. If
  a fill face lies on it and it is not an input edge, it is a fill edge like a new
  one, so it is listed in `geom.out` and a dissolve pass can remove it (§5, §7). A
  diagonal that must survive has to be in the input set. That does not protect a
  second edge between the same two vertices (§5).
- **`use_beauty` + `use_dissolve` together.** Beautify runs first. A fill that
  dissolves to one face has the same outline either way. Around a hole the result
  can differ, because beautify changes which edges there are and their storage
  order (§7).

---

## 9. Equivalence and testing

The fill is deterministic, and every choice in it follows a rule above. Compare
whole meshes: after a raw, beautified or dissolved fill, the result should be
isomorphic to BMesh's ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)).

Four things can still separate two correct implementations:

- **Rounding.** On a tilted plane, vertices that are level in exact arithmetic are
  ordered by the last bits of their 2D positions, and a vertex on a triangle's
  border falls on either side. The arithmetic as §3.4 and §1.2.4 give it reproduces
  both. With `use_beauty`, the last bits of the cost also choose between diagonals
  that tie, which is common when a ring's corners lie on one circle.
  [`BEAUTIFY_FILL.md`](BEAUTIFY_FILL.md) §2 and §4.2 give the corner order and the
  arithmetic.
- **Sort ties.** Two sorts depend on the C library when keys are exactly equal:
  the corner sort of §3.2, and the vertex order of §1.2.4 for vertices at one 2D
  position. This guide gives the stable order.
- **A triangle with one vertex at both ends.** BMesh builds a malformed face from it
  (§1.2.4). Whole meshes then differ if the other side leaves it out, so compare the
  sweep's triangles instead.
- **A count of 1 at a vertex with 257 edges.** BMesh takes such a vertex for a loose
  end, and a port that follows §1.2.2 does not. Leave these inputs out of a
  comparison, because BMesh may never return on them.

Four comparisons, by what each needs:

1. **Dissolved loop without a hole, whole mesh.** The result is one n-gon, so it
   does not depend on the diagonals.
2. **Counts and boundary.** For a fill whose diagonals are not reproduced:
   `n − 2` triangles for a simple loop of `n` vertices, all input edges kept, the
   vertex set unchanged, and the filled area equal to the loop's.
3. **Same diagonals on both sides.** Feeds one triangulation to both face
   builders. It tests §5 apart from the sweep.
4. **Raw fill, whole mesh.** Tests the sweep. It is the comparison that shows a
   wrong splice, fan order or closing edge.

`bms_triangle_fill` runs BMesh's operator, and `bms_triangle_fill_out` also returns
`geom.out`.

Inputs that separate the rules:

- convex loops of 5, 6 and 8 vertices, whose diagonals follow the vertex order;
- a concave loop, and one with a vertex on a candidate triangle's border;
- one hole, several holes, a three-sided hole, and a loop inside a hole;
- two loops side by side with overlapping boxes, whose gap must stay empty;
- a hole in a region with a chord, which is filled;
- a vertex whose count passes 255 through snaps, through closing edges and through
  splices, each beside an input that stops at 255 or below (§1.2.2);
- a loop on a tilted plane with vertices that are level or nearly so;
- a level, an upright and a slanted collinear loop;
- a rim of existing faces, for the vote of §4;
- a diagonal already in the mesh, inside and outside the input set;
- two parallel edges on a diagonal, with the faces already on either one, and with one
  face there and the other to be created (§5);
- two parallel edges that lookups in opposite directions tell apart: with no face on
  them (§5 step 1), and with one of them in the input and bearing the only face that
  votes (§4);
- each holed input again with `use_dissolve`, with and without `use_beauty`.
