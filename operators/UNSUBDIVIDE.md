# Unsubdivide

**Unsubdivide** coarsens a mesh by removing vertices. Each step two-colours the
tagged vertices that have one of four local shapes (§3, §4) and dissolves one of
the two colours, one vertex at a time (§5). The faces around each removed vertex
become one. `iterations` is the number of steps.

On a regular quad grid a step removes every other vertex and leaves triangles and quads. Cut a
2 × 2 grid once with the quad pattern of [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §5.4 and it has 9
original vertices, 12 edge midpoints and 4 cell centres. One step on the result removes either the
12 midpoints, or the 4 centres together with the 5 original vertices that are not corners (§2).
One step therefore does not undo the subdivide. Two steps do if the seed of each is an original
vertex, which depends on the storage order. The operator has no record of an earlier subdivide. It
reads only the edges and faces of the mesh it is given, so it runs on any mesh.

> **Each vertex is removed by the single-vertex helper, not by the dissolve-verts
> operator.** The helper is `BM_vert_dissolve`, which hands a fan to `BM_disk_dissolve`.
> Both paths remove a vertex and weld the fan around it, and both collapse
> under the contract of [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6, which
> kills a face pushed below 3 sides and a shortened face that duplicates
> another. They differ in schedule. The set-input operator runs each phase over
> all its verts before the next phase ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)
> §6). The helper finishes one vert, collapse included, so unsubdivide can test
> the next one against the mesh that results (§5.1).
>
> They also differ on a cross whose outline, after the cuts of §5.1, is already a
> face of the mesh. The set-input joins adopt that face and leave one, while the
> helper leaves both. On the other two fans that unsubdivide dissolves, both
> paths leave one face ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §8).
>
> An implementation that omits the duplicate-face kill leaves extra faces where
> the oracle reaches a single clean one. The `triangulated_fan(4)` → 3/3/1 and
> `mixed_ngon_patch` iterations-2 → 4/4/1 pins (§7.1, §7.2) expose this.
>
> The two paths also disagree on which source face's customdata the merged face
> inherits. The helper reserves two spokes, merges the fan
> into two halves, and joins those last, so its donor is the
> last-completed half ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7).
> The set-input operator joins across the spokes in disk order, and each join
> takes its donor from the spoke's radial entry (§6.3 there). Unsubdivide follows the
> helper. An implementation built on the set-input join differs in face attributes
> even where the faces match, and a later step that collapses the merged face
> carries the wrong donor on.

The helper is described in [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7 and its collapse in §6.6
there. The corner cut before it is the face split of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3, and the disk walk that counts a
vertex's edges is in §4 and §6 of that guide.

§2 to §5 give the algorithm, with a quad grid as the example. §6 covers a partial
selection, and §7 meshes that are not grids, including those with edges of three or more
faces, bowtie vertices and wire edges. Only the sculpt side of the editor's tool is left out
(§7b).

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | vertex set | (required) | The tagged vertices. Only these can be marked for removal or start the fill. An untagged vertex can still be deleted with a neighbour (§6). |
| `iterations` | int | `1` | The number of steps, at least `1`. Each step removes one colour class of each group of connected eligible vertices (§4). The operator stops early at a step that marks no vertex (§5.3). |

The operator emits **no output buffer**: it mutates the mesh in place and
relies on the operator framework's selection-flush to refresh the
selection after the dissolves. (It is flagged for normal recomputation
and selection validation, but produces no `geom.out`-style slot of its
own.) Downstream consumers read the resulting mesh directly.

---

## 2. The structural picture

Take a grid of `4 × 4` quads, which has `5 × 5` vertices. Two-colour them so that
every edge runs from one colour to the other:

```
   a fine 4x4-cell grid (5x5 verts), all verts tagged:

   a --- b --- a --- b --- a          a = one bipartition class
   |     |     |     |     |          b = the other bipartition class
   b --- a --- b --- a --- b
   |     |     |     |     |          Every edge runs a---b: the grid
   a --- b --- a --- b --- a          graph is bipartite, so a checker-
   |     |     |     |     |          board two-colouring is consistent.
   b --- a --- b --- a --- b
   |     |     |     |     |
   a --- b --- a --- b --- a
```

The corners have two edges and are not eligible (§3). The other 21 vertices are:

| Class | Vertices | Eligible | Boundary tees | Interior crosses |
|---|---|---|---|---|
| `a`, with the corners | 13 | 9 | 4 | 5 |
| `b` | 12 | 12 | 8 | 4 |

The fill of §4 colours the eligible vertices this way and removes the class that does not
contain its first seed, the first eligible vertex in storage order (§4.2). No two
vertices of one class share an edge.

If the vertices are stored row by row, the seed is the second vertex of the first row, a `b`,
and the 9 eligible `a` vertices go. If an eligible `a` is stored before every `b`, the 12 `b`
vertices go. The two results are different meshes, not mirror images:

```
   25 V / 40 E / 16 F   --( one step, seed in b )-->   16 V / 28 E / 13 F
                                                       (8 triangles + 5 quads)
   25 V / 40 E / 16 F   --( one step, seed in a )-->   13 V / 24 E / 12 F
                                                       (8 triangles + 4 quads)
```

The face counts follow from §5.2. Neither result is a 2 × 2 grid. If this grid came from
subdividing one, `b` holds its 12 edge midpoints, and `a` its 4 cell centres and the 9 original
vertices. A midpoint is next to a centre, so one step cannot remove both, and the step that
removes the centres also removes the 5 original vertices that are not corners. Whether more steps
reach the 2 × 2 grid depends on the storage order. Stored row by row, the mesh stops changing at
`14 V / 25 E / 12 F` after the second step (§5.3) and never gets there. With the 9 original
vertices stored before the others, row by row, the seed of each step is an original vertex: (0,2)
by (row, column) in the first step, and the corner (0,0), which is now a tee, in the second. The
second step restores the grid:

```
   step 1 :  13 V / 24 E / 12 F   removes the 12 midpoints
   step 2 :   9 V / 12 E /  4 F   removes the 4 centres: the 2 × 2 grid
   step 3 :   8 V / 12 E /  5 F   removes the middle vertex of that grid
```

A strip one quad wide is not restored this way. After the first step the two corners at each end
are neighbouring tees, so the second step removes one of them along with the cell centre beside
it. A strip of `1 × 3` quads, subdivided once and with its original vertices stored first, goes
from `21 V / 32 E / 12 F` to `11 V / 20 E / 10 F` and then to `7 V / 12 E / 6 F`, where the
strip before the subdivide had `8 V / 10 E / 3 F`. Its middle cell centre has no eligible
neighbour in the second step, and stays.

---

## 3. Which verts are *eligible* to dissolve

Before any colouring, the operator decides which tagged verts are even **candidates** for removal.
The test counts the vertex's edges. It looks at how many are **interior** (radial-2, shared by two
faces), **boundary** (radial-1, on one face), or **wire** (radial-0, on no face), and accepts only
the counts in this table:

| Shape | Incident edges | Where a grid has it | Eligible? |
|---|---|---|---|
| **Interior cross** | 4 edges, all interior (radial-2); 4 surrounding faces | Every vertex inside a quad grid | yes |
| **Interior tri-fan** | 3 edges, all interior (radial-2); 3 surrounding faces | Nowhere in a regular grid. It is a vertex where three faces meet | yes |
| **Boundary tee** | 3 edges: 2 boundary (radial-1) + 1 interior (radial-2); 2 surrounding faces | Every vertex on the rim that is not a corner | yes |
| **Wire pair** | 2 edges, both wire (radial-0); 0 faces | Nowhere. It is a vertex along a wire polyline | yes |

Any other shape is **rejected** and the vert is kept: a corner vert
(2 boundary edges), a vert with five or more incident edges, a vert with an edge of
three or more faces, a vert with both wire edges and faces, and so on. The
operator also rejects a face-bounded shape if a face **already exists** with
exactly the vert's neighbours as its corners, in the order of the vert's disk
cycle, either way round.

The test does not check that the faces at the vertex form one fan. A vertex can have the right counts
and still be refused by the dissolve (§7.3).

List the neighbours once for each edge, not once for each vertex. If two edges at the vert run to
the same neighbour, it is in the list twice, and only a face that visits it twice can match.
Example: a vert with edges to 2 and 3 and two edges to 0 is not rejected because of a triangle
`[0, 2, 3]`.

For three neighbours any order fits. For four, the disk order has to be the
ring's. Disk order is attachment order, so it can differ, and the test then
misses a quad on the neighbours. Example: four triangles around vertex 1 over the
quad `[0, 2, 3, 4]`. With the disk order 2, 0, 4, 3 vertex 1 is kept. With
0, 2, 4, 3 it is eligible, and removing it leaves two faces on the quad's edges
(§5.1). (The surrounding faces of an eligible vert need not
themselves be quads; the test is on the *vertex's* edge/face counts, so a
triangulated grid is handled too.)

In a regular quad grid every vertex passes except the four corners. A vertex on the rim is a
tee and one inside is a cross, whether or not an earlier subdivide put it there.

Two neighbours can both be eligible, so the operator does not remove every eligible vertex.
§4 chooses among them.

---

## 4. The every-other selection: a two-colour flood fill

The fill colours the **eligible subgraph**: its nodes are the eligible verts (§3),
and its edges are the mesh edges that join two of them. One colour is kept and the other is
removed. Where the subgraph is bipartite, no two removed verts share an edge (§4.3).

### 4.1 What "two-colour" means here

Think of each vert as being in one of three states during a step:

- **unvisited** — eligible (§3) but not yet reached by the fill.
- **kept** — coloured one colour; this vert is not dissolved.
- **removed** — coloured the other colour; this vert is dissolved.

Ineligible and untagged verts are never visited; treat them as a fixed
wall the fill colours up to but never past. They are never marked.

The two colours alternate across the edges the fill walks. On reaching an unvisited
vert, give it the opposite colour from the vert it was reached from.

### 4.2 The alternating front expansion

The fill is a breadth-first traversal of the eligible subgraph, one
connected component at a time. Take the first unvisited eligible vert in
storage order ([`../BMESH.md`](../BMESH.md) §3) as the **seed** and colour it
*kept*. The order of the `verts` input has no effect. Then
expand outward in alternating waves: every unvisited eligible neighbour of a *kept* vert
becomes *removed*; every unvisited eligible neighbour of a *removed* vert
becomes *kept*; repeat until the component is exhausted. Because the
front advances one ring per wave and each vert is coloured the first time
any wave reaches it (and never recoloured), the result is a breadth-first
two-colouring of the component.

In Rust-pseudocode terms, expressed as a frontier that flips colour each
wave:

```
fn two_colour_eligible(mesh) -> (kept: Set<Vert>, removed: Set<Vert>) {
    let mut colour: Map<Vert, Colour> = empty;   // eligible verts only
    for seed in mesh.eligible_verts() {
        if colour.contains(seed) { continue }     // already in a component

        colour.insert(seed, Kept);                // seed survives
        let mut frontier = vec![seed];
        let mut this_wave = Kept;

        while !frontier.is_empty() {
            let next_wave = this_wave.flip();      // Kept <-> Removed
            let mut next_frontier = vec![];
            for v in &frontier {
                for w in mesh.eligible_neighbours(v) {
                    if !colour.contains(w) {       // first wave to reach w wins
                        colour.insert(w, next_wave);
                        next_frontier.push(w);
                    }
                }
            }
            frontier = next_frontier;
            this_wave = next_wave;
        }
    }
    colour.partition_by_value()
}
```

The fill has to be breadth-first. On an odd cycle (§4.4) the colour of a vertex depends on the
length of the path that reaches it first, so a depth-first walk can mark other vertices.

On a quad grid the two colours are the two classes of §2. The seed's class is kept. The
classes have different sizes, so another seed can give a different mesh.

### 4.3 No two removed verts share an edge in a bipartite component

If the eligible component is bipartite, every edge in it joins a kept vert and a removed one.
Each vert at an even distance from the seed is kept, and each at an odd distance is removed.

Two removed verts can still share a face. In a quad, the two corners across a diagonal have the
same colour, so their fans overlap in that quad. Remove the verts one after the other, each
on the mesh that the one before it left (§5.1). Merging all the fans as they stood at the start
of the step gives another result.

A component of one vert has only a seed, so nothing is removed from it. The same holds for
an eligible vert whose neighbours are all untagged or not eligible.

### 4.4 Odd cycles: adjacent verts can both be marked

If the eligible subgraph has a cycle of odd length, the fill still gives each vert the
colour of the first wave to reach it, but some edge of the cycle then joins two verts of one
colour. If that colour is *removed*, two neighbours are both marked. The smallest case is a
triangle of three eligible verts.

The fill does not repair this. The dissolve pass takes the marked verts in storage order
and counts the edges of each one again, on the mesh as it then is, just before removing it
(§5.1). It skips a vert that no longer has one of the shapes of §3.

Removing a vert changes the fan of a marked neighbour, but the changed fan can still have one
of the shapes. Then the neighbour goes as well. Do not skip a vert because a neighbour was
removed: count its edges again.

The closed fan of four triangles shows both outcomes (§5.1.1). Its centre is stored first and is
the seed, so all four rim verts are marked. Removing `r0` leaves `r1` with an edge to `r3` in
place of its edge to `r0`. `r1` still has two boundary edges and one interior edge, and it
goes too. What is left is one triangle, in which `r2` and `r3` have two edges each. They fail
the count and stay.

In a closed fan of seven, the centre has too many edges to be eligible and the rim is an odd cycle
of seven. With the seed `r0`, the fill marks `r1`, `r6`, `r3` and `r4`. The last two are
neighbours, and all four go (§7.1).

The count can also fail in a bipartite component, where a tee was removed over an edge that
already had two or more faces (§7.3).

---

## 5. The dissolve pass — removing the *removed* class

Once the colouring is done, the operator dissolves every vert the fill
coloured *removed* (§4). Each removal goes through the **single-vertex
dissolve helper** `BM_vert_dissolve` (→ `BM_disk_dissolve` for a fan),
**not** the set-input dissolve-verts BMOP (see the warning in the intro,
and §5.1.1 below for why the difference matters), with an n-gon pre-pass
laid first. The marked verts are taken in storage order
([`../BMESH.md`](../BMESH.md) §3), not in the order the fill reached them, and each
one is finished before the next is examined.

### 5.1 The per-vert surgery

For one *removed* vert `v`, **re-confirm its shape (§3) against the live
topology and skip `v` if it no longer matches** (§4.4). The test runs on the mesh as it stands
after the removals before it in this pass. It recounts `v`'s incident edges by radial class
(boundary / manifold / wire) and accepts only the four §3 shapes. It does
**not** repeat §3's already-bounds-a-face test. A vert whose neighbours have
come to bound a face during the pass is still dissolved, and the examples of
§5.1.1 depend on that. When `v` matches, dissolve it:

- **Interior cross / interior tri-fan / boundary tee** (`v` bounds 4, 3,
  or 2 faces). For each corner at `v` on a face **larger than a
  triangle**, first lay a connecting cut across that corner
  — a face-split ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §8.3) joining the two neighbours of `v` on that face — so that the corner
  at `v` becomes a clean triangle that can be peeled off. "The corner cut"
  below gives its corners, edge and flags. This is the
  n-gon pre-pass; on a pure quad grid every surrounding face is a quad,
  so each gets one such cut (on an all-triangle fan it is a no-op — every
  face is already a triangle). Then **dissolve `v` through the single-vert
  helper**: the fan of faces around `v` is joined into one face *and the
  result is re-split / reaped so no degenerate face survives*. For an
  interior cross / tri-fan this consumes every spoke and `v` with them;
  for a **boundary tee** the join consumes the one interior spoke and a
  final edge-collapse removes `v`. After the pre-pass every face at `v` is a
  triangle, so the collapse of [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6
  acts as follows:

  - On a tee, the join makes a quad and the collapse shortens it to a
    triangle. If that triangle duplicates another face, it is killed.
  - On a tri-fan, one join makes a quad and leaves the third triangle. The
    collapse shortens the quad to a triangle and the third triangle to a
    2-gon, which is killed. The new triangle is killed too if it duplicates
    another face.
  - A cross is merged and re-split without that collapse, so neither kill runs.
    If a face already has the merged face's edges, both stay
    ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §8).

  §3's test does not prevent that last case, because it runs before the pass and can
  miss a quad. Example: in an octahedron with the ring 0, 3, 4, 5, tag vertex 0 and
  the two vertices 1 and 2 off the ring. Vertex 0 is the seed and the other two are
  removed. Removing 1 leaves a quad on the ring, and removing 2 leaves another.

  Two such faces count separately in every later shape test (§3). A ring edge with
  one more face outside has three faces and makes its ends ineligible, where a single
  quad would have left it interior. Hang two quads from ring vertex 4 of that octahedron,
  `[3, 4, 6, 7]` and `[4, 5, 8, 6]`, tag 4 and 6 as well and run two steps. The second
  step removes nothing. With one quad on the ring, 4 would be the second step's seed and
  6 would go.

- **Wire pair** (`v` has two wire edges, no faces). Collapse the two wire
  edges into one ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §8 edge-collapse), removing `v` and welding its two neighbours into a
  single longer wire edge. It is the edge that was not `v`'s disk anchor, and it
  keeps its own flags and customdata ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)
  §6.6).

**The corner cut.** Collect all the corners at `v` in fan order
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5) before the
first cut. Then, for each corner `l` whose face has more than three corners at that
moment:

1. Split the face from the loop before `l` to the loop after it, with the reuse flag
   set ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.1). The input face keeps the triangle at `v`, and the new face gets
   the rest. The two loops are the ones beside `l`, even where the face visits their
   vertices more than once: with `v = 5` on `[0, 1, 2, 3, 0, 5, 2, 6]`, the triangle is
   `[0, 5, 2]` between the second visits, and the rest is `[0, 1, 2, 3, 0, 2, 6]`.
2. Set the flags of the edge along the cut from the two edges of the face that meet
   at `l`. The edge is hidden, selected or a seam if either of the two is. It is sharp
   only if both are. Only this edge's own flags change: its two ends, its faces and
   the edges it was read from keep theirs.

If an edge already joins the two neighbours, the split adopts it. That edge keeps its
layers, but step 2 replaces its flags: a seam on it is lost if neither side is a seam.
A new edge has default layers.

A corner is cut even if one of its neighbours is itself marked *removed*.
`use_face_split` differs here: it skips such corners
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §4.1).

If both neighbours are the same vertex, as in `(a, v, a, c)`, BMesh leaves a broken mesh
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). Refuse the split,
set no flags, and go on to the next corner. The dissolve of `v` then runs as usual.

The cut edges are not joined across when `v` is dissolved. They become the outline of the merged
face, and the rest of each cut face stays on their other side. If every marked vertex is removed,
no two of them are neighbours, and no tee's outer neighbours share an edge, a step leaves the
untouched faces and two other kinds:

- **The merged face** of a removed vertex: a quad on the four neighbours of a cross, or a
  triangle on the three neighbours of a tri-fan or a tee. A triangle that duplicates a face is
  killed. (A tee whose outer neighbours already share an edge can end in a larger face: see
  *Boundary tees* below.)
- **The rest of a face with more than three corners.** Each removed vertex on it takes one corner
  off. With `n` corners of which `k` are removed, `n − k` are left. A cut needs more than three
  corners, so once a triangle is left, the next removed vertex on it takes the whole triangle
  into its merged face. With `n − k < 3` nothing is left.

§5.2 counts a grid with these rules, and §6 a hexagon.

The merged face of an interior fan takes its customdata from the last-completed half of the fan
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7; §11's *second* customdata
bullet), not by the set-input operator's rule (§11's first bullet).

**Boundary tees.** `DISSOLVE_VERTS.md` §6.7 characterises the
helper's boundary behaviour in general, indexed by **`R`** — how many of the
schedule's two reserved spokes (`base`, `keep`) are boundary spokes. What
makes a boundary **tee** safe is that it is a *two-face* fan, and a two-face
fan can only land in two of §6.7's configurations, both of which dissolve it
cleanly and both of which pick the **same donor: the entry face of the fan's
single interior spoke**:

- anchor on a boundary spoke → the keep search reserves the *other* boundary
  spoke (`R = 2`), the fan's one interior spoke is the only join the scan
  makes, and the collapse's plain route removes the vert. The surviving edge
  carries one face, so there is no final join, unless an edge already joined
  the tee's two outer neighbours (see below);
- anchor on the interior spoke → *no* keep spoke exists at all, so the
  helper takes its no-keep / low-valence branch: one join across the anchor,
  then the collapse.

Either way the donor is that single join's. The exception is a tee whose two
outer neighbours were already joined by an edge. The collapse splices the two
edges, and with a boundary anchor the helper then joins across the edge if two or
more sides are left on it ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7, `R = 2`).
The donor of that join is the face on the edge's radial
entry. The second step of §7.2 is an example with two sides. With three, the join adds
a face and keeps the others: `[1, 2, 0]`, `[0, 2, 3]`, `[1, 3, 4]` and `[3, 1, 5]` with 0 and
2 tagged lose vertex 2 and end as `[3, 4, 1, 0]`, `[1, 3, 4]`, `[3, 1, 5]` and `[1, 0, 3]`. If
the join is refused, the triangle can stay reversed. Unsubdivide does not read the helper's
answer.

With two sides, the last join deletes every edge that only its two faces use, and every vertex
left between two such edges with no other edge. So it can delete an outer neighbour of the tee
that is untagged or kept. This happens when the two faces also share the edge after the joined one
and the vertex between has no other edge. Example: `[a, m, v]`, `[v, m, b]`, `[m, a, b, x]` and
`[b, m, x, y]`, with `m` stored first and only `m` and `v` tagged. `v` is a tee anchored on its
boundary edge to `a`, and is removed. Its triangle `[a, m, b]` shares `{a, b}` and `{a, m}` with
`[m, a, b, x]`. The join leaves `[m, b, x]` and `[b, m, x, y]` and deletes `a`: `4 V / 5 E / 2 F`.
If an earlier removal has deleted a marked vertex, skip it.

The two anchor cases cover every tee: §3's table defines one as two boundary spokes and one
interior spoke, which is a two-face fan.

After the corner cuts each corner at `v` is on a triangle of its own, except a corner
`(a, v, a)`, which a port does not cut. Without such a corner, unsubdivide does not reach the
helper's rules for a face that visits `v` twice, for four or more edges that all share a face
with the anchor, or for a join that deletes a second spoke or `v`
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7). It never reaches the rule for a wire edge
beside a face, because §3 accepts no vertex with both.

*Two edges from `v` to the same neighbour.* A join at `v` can then be refused, because the union
would visit that neighbour twice. Example: `v` = 1 has one edge to 0, one to 2 and two to 3, in
the triangles `[1, 0, 3]`, `[1, 0, 3]`, `[1, 3, 2]` and `[1, 2, 3]`, each on its own edges
between 0 and 3 and between 2 and 3. The first two run the same way along `{0, 1}`, so the first
is reversed to `[1, 3, 0]`. The join is refused and `v` stays.

At a corner `(a, v, a)` BMesh's cut leaves a broken mesh. If the corner's two sides are one
edge, `v` is not a fan, and the helper returns false and changes nothing. If they are two edges
between the same vertices, `v` can still be a fan, and §6.7 applies in full.

What this does **not** license is generalising to a **larger** boundary fan.
§6.7's rule turns on `R`, and at a fan of three or more faces the usual build
orders reach `R = 1` or `R = 0`, where the helper merges the fan (wholly or
partly) and **leaves the vert standing** — returning `false` or even `true`
while doing so. So do not carry this attribute rule over to boundary verts of
higher valence, and do not assume a boundary vert dissolves just because the
call reported success. No new vertex is created, so there is no positional
interpolation: every vertex that is left keeps its exact coordinates.

### 5.1.1 Why the single-vert helper, and the degenerating-fan endgame

Unsubdivide tests a vert against the live mesh and then removes it completely,
its collapse included, before it tests the next one (§5.1). The set-input
dissolve-verts operator joins around all its verts first and collapses
afterwards ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6), so it has no finished
mesh to test between two verts.

Over a removal sequence a fan can shrink until a tee's outer neighbours are
already joined by an edge. The tee's merged quad then shortens to a triangle
that can have the same edges as a face already there, and the collapse's
duplicate-face kill removes it
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6). The set-input operator's
collapse has the same kill enabled, so it is needed on either path and does not
separate them.

The whole-mesh step on `triangulated_fan(4)` is the smallest example. The centre is the
seed and all four rim verts are marked (§4.4). Measured, in storage order:

```
   triangulated_fan(4): 5 V / 8 E / 4 F  (centre + r0..r3, four triangles)

   remove r0 :  -1 V / -2 E / -1 F  ->  4 V / 6 E / 3 F  (3-triangle fan,
                                                          NO doubled face)
   remove r1 :  -1 V / -3 E / -2 F  ->  3 V / 3 E / 1 F  (single triangle;
                                                          the collapsed
                                                          face duplicates it
                                                          and is killed)
   r2 (gate)  :  rejected — live shape is now a lone triangle corner
                 (2 boundary edges only), matching no §3 shape; kept
   r3 (gate)  :  rejected for the same reason; kept
```

The removal of `r0` joins its two triangles and shortens the result to `c, r1, r3`, where `c` is
the centre. That is a changed fan at `r1`, with a new edge to `r3`, but it is still a tee, so `r1`
passes the count and goes.

Removing `r1` joins its two triangles to the quad `r1, r2, c, r3`. The collapse of `r1` shortens
the quad to `r2, c, r3` and splices the older edge between `r2` and `r3` into the moved one. The
remaining triangle has the same three edges, so the shortened face is killed. No face goes below 3
sides, and the result is one triangle, `3 V / 3 E / 1 F`. An implementation that omits the
duplicate-face kill ends at 3 V / 3 E / 2 F, with two coincident triangles.

The same kill takes the `mixed_ngon_patch` second step to its single quad
(§7.2).

### 5.2 Counting a grid step

Take the `4 × 4` grid of §2 with every vertex tagged and the seed in `b`. The removed
vertices are 4 tees and 5 crosses:

- Each cross leaves a quad and each tee a triangle: 5 quads and 4 triangles.
- Each corner cell has one removed corner, and a triangle is left of it: 4 triangles.
- Each of the other 12 cells has two removed corners, across its diagonal. The first takes one
  corner off, the second takes the triangle that was left, and nothing remains of the cell.

That gives 8 triangles and 5 quads, `16 V / 28 E / 13 F`. With the seed in `a` the removed
vertices are 8 tees and 4 crosses, and every cell has two removed corners: 8 triangles and 4
quads, `13 V / 24 E / 12 F`. Both counts agree with BMesh.

### 5.3 The `iterations` loop and early termination

Each step applies §3 to §5 afresh to the mesh that the last one left. Test eligibility again, take
the seeds in storage order again, and dissolve. Two things are carried over from the step before:
which vertices are tagged, and the marks that a refused join leaves on edges and vertices
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Marks left by a join*). Clear
those marks only when the operator ends. A later join passes over a marked element. A vertex that
was kept or not eligible can go in a later step, and one that was a seed can be marked.

The operator stops before the last iteration if a step **marks** no vertex. The mesh is then
unchanged, so later steps would mark none either. The test is on marks, not on removals: a marked
vertex can survive (§4.4, §7.3), and the loop then goes on.

Measured on the `4 × 4` grid, stored row by row with every vertex tagged:

```
   iterations = 1 :  16 V / 28 E / 13 F   (8 tris + 5 quads)
   iterations = 2 :  14 V / 25 E / 12 F   (10 tris + 2 quads)
   iterations ≥ 3 :  14 V / 25 E / 12 F   (unchanged — converged)
```

From the third step on the mesh does not change.

---

## 6. Selection scope and partial regions

An untagged vertex is never a seed, is never marked, and is never walked through by the fill. That
is all tagging does. It does not protect a vertex. The last join at a tee can delete an untagged
vertex beside it (§5.1, *Boundary tees*), and the same goes for a vertex that the fill kept. §3
counts all the faces on a vertex's edges, tagged or not, so a tagged vertex beside an untagged one
has the same shape as anywhere else. It is eligible by that shape and goes if its class goes. The
cuts and the dissolve ignore tags too: a cut can run between two untagged vertices.

What an implementation has to do at the border of the selection:

- **Seed each part separately.** Two tagged parts joined only through untagged
  vertices are two components, each with its own seed (§4.2). The seeds can lie in different classes
  of the grid.
- **Treat a face that crosses the border as any other.** §5.1's counts apply: a merged face
  has the neighbours of the removed vertex as corners, tagged or not, and a face with `n` corners of
  which `k` are removed keeps `n − k`, or vanishes if that is below three.
- **Do nothing for the faces beyond it.** A face with no removed corner is unchanged,
  unless a tee's last join merges it (§5.1, *Boundary tees*).

On a quad grid, one step therefore leaves only triangles and quads, however ragged the border is. In
these examples the grid has `6 × 6` quads, vertices are named (row, column) and stored row by row.

| Tagged | First step at the border | Left after 1, 2 and 3 steps (V / E / F) |
|---|---|---|
| the staircase `⌊row/2⌋ + ⌊column/2⌋ ≤ 2` | (1,5), (3,3) and (5,1) go. Each is next to an untagged vertex | 38/72/35, 37/71/35, 37/71/35 |
| all but (2,3) | its four neighbours go. (2,3) stays between four quads | 28/52/25, 23/44/22, 23/44/22 |
| rows and columns 0 to 2; rows and columns 3 to 6, and (2,5) | (2,2) and (3,3) go, at opposite corners of one cell | 38/72/35, 37/71/35, 37/71/35 |

In the third, the two parts have the seeds (0,1) and (2,5). The cell between them has the untagged
corners (2,3) and (3,2). Removing (2,2) cuts it along those two, and removing (3,3) takes the
triangle that is left. The new edge between the two untagged vertices stays, with a merged quad on
each side.

A face with more than four corners on the border loses one corner for each of its vertices that is
removed. Join the cells at (2,2) and (2,3) to one hexagon with the
corners (2,2), (2,3), (2,4), (3,4), (3,3) and (3,2):

| Tagged columns | Hexagon corners removed in one step | What is left of the hexagon |
|---|---|---|
| 0 to 2 | (2,2) | the pentagon (2,3), (2,4), (3,4), (3,3), (3,2) |
| 0 to 3 | (2,2), (3,3) | the quad (2,3), (2,4), (3,4), (3,2) |
| all | (2,2), (2,4), (3,3) | the triangle (2,3), (3,4), (3,2) |

On a quad grid the first step cannot make a face of more than four corners, but a later step can.
On other meshes the first step can too. If a tee's outer neighbours are joined by an edge with one
face, and its disk anchor is a boundary edge, the last join of §5.1 merges the tee's triangle with
that face. If they share no other edge, the result has one corner more than that face had. In
3,000 random grids with holes, split cells and untagged vertices, run for up to three steps, this
left a pentagon twice.

---

## 7. Meshes that are not grids

Unsubdivide has no test for a grid. It runs the same eligibility test (§3),
two-colour fill (§4) and per-vert dissolve (§5) on any topology. The examples below give the
vertices that go and the measured counts. The tables of §3 and the counts of §5.1 explain them.

### 7.1 Triangulated fans and triangulated grids

A **closed fan** `triangulated_fan(s)` has a centre, stored first, and `s` rim verts `r0` to
`r(s−1)`, stored in order. Its `s` triangles each join the centre to two rim verts in a row. With the
whole mesh tagged, §3 gives:

| Vert | `s = 3` | `s = 4` | `s ≥ 5` |
|---|---|---|---|
| centre | eligible, a tri-fan | eligible, a cross | not eligible, more than four edges |
| rim | a tee, but the face opposite it has its three neighbours as corners, so not eligible | eligible, a tee | eligible, a tee |

One step then does the following:

- **`s = 3`.** The centre is a component of one vert. It is the seed and stays, so nothing changes.
- **`s = 4`.** The centre is the seed and all four rim verts are marked. The first two go and the
  other two fail the count (§4.4, §5.1.1).
- **`s ≥ 5`.** The rim is a ring of `s` verts with the seed `r0`. A rim vert at an odd
  distance from `r0` is marked. The ring has an odd cycle if `s` is odd. For `s = 5` the two verts
  farthest from the seed are both kept. For `s = 7` they are `r3` and `r4`, both marked. Every
  marked vert goes, including those two.

Measured, whole mesh, `iterations = 1`:

```
   s = 3 :  4 V /  6 E / 3 F  -->  4 V /  6 E / 3 F   removes nothing
   s = 4 :  5 V /  8 E / 4 F  -->  3 V /  3 E / 1 F   removes r0, r1
   s = 5 :  6 V / 10 E / 5 F  -->  4 V /  6 E / 3 F   removes r1, r4
   s = 6 :  7 V / 12 E / 6 F  -->  4 V /  6 E / 3 F   removes r1, r3, r5
   s = 7 :  8 V / 14 E / 7 F  -->  4 V /  6 E / 3 F   removes r1, r3, r4, r6
   s = 8 :  9 V / 16 E / 8 F  -->  5 V /  8 E / 4 F   removes r1, r3, r5, r7
```

Only triangles are left. There is no corner to cut, and each removed tee leaves a triangle.

With only the rim of the fan of four tagged, `r0` is the seed, `r1` and `r3` go, and one triangle is
left again. With only the centre tagged, nothing is removed from any of these fans,
because a lone eligible vert is a seed (§4.3).

A **uniformly triangulated grid** (every quad cell cut along one
diagonal, all in the same direction) does not change at any `iterations` count:

```
   triangulated_grid(2) :   9 V / 16 E /  8 F  -->  unchanged  (all iterations)
   triangulated_grid(4) :  25 V / 56 E / 32 F  -->  unchanged  (all iterations)
```

For a grid of at least two by two cells, the test of §3 gives:

| Vert | Edges | Eligible? |
|---|---|---|
| interior | 6 interior | no, more than four edges |
| on the rim, not a corner | 2 boundary, 2 interior | no, not a shape of §3 |
| a corner without a diagonal | 2 boundary | no |
| a corner with a diagonal | 2 boundary, 1 interior | yes, a boundary tee |

The two eligible corners have no eligible neighbour. Each is the seed of its own
component and is kept (§4.3), so nothing is removed.

In a grid of one cell the two corners on the diagonal are neighbours. The first is the
seed and the second is removed, which leaves one triangle:

```
   triangulated_grid(1) :   4 V /  5 E /  2 F  -->  3 V / 3 E / 1 F
```

### 7.2 Mixed n-gon regions

A **mixed n-gon region** has triangles, quads and larger faces around
shared interior verts. Its eligible subgraph can have odd cycles (§4.4). The rules of §3 to §5
apply as they are.

#### The canonical mixed_ngon_patch (exact construction)

The result depends on which faces meet at which vertex, not only on how many faces there are of each
length, so an implementation that wants to compare results has to build this mesh. It has
9 vertices, 13 edges and 5 faces, all in `z = 0`. Each vertex is drawn at its position. The edge
`v2-v8` runs straight up through `v5`, and is drawn bowed out to the right to keep it apart from
`v2-v5` and `v5-v8`:

```
     v6 -------- v7 -------- v8 ----.
      |            \          |     |
      |             \  triT   |     |
      |    pent      \        |     |
      |               \       |     |
      |                `---.  |     |
     v3 -------- v4 -------- v5    triR
      |          |           |     |
      |    qA    |    qB     |     |
      |          |           |     |
     v0 -------- v1 -------- v2 ----'

     boundary edges: v0-v1 v1-v2 v2-v8 v8-v7 v7-v6 v6-v3 v3-v0
     interior edges: v3-v4 v1-v4 v4-v5 v5-v2 v5-v8 v5-v7
```

The edges of each face, in the order of its cycle:

```
   qA   : v0-v1  v1-v4  v4-v3  v3-v0
   qB   : v1-v2  v2-v5  v5-v4  v4-v1
   triR : v2-v8  v8-v5  v5-v2
   triT : v5-v8  v8-v7  v7-v5
   pent : v3-v4  v4-v5  v5-v7  v7-v6  v6-v3
```

There is no `v4-v7` edge: the pentagon goes from `v4` to `v5` to `v7`.

| Vertex | Position | Role |
|---|---|---|
| `v0` | `(0, 0)` | corner |
| `v1` | `(1, 0)` | bottom-edge midpoint |
| `v2` | `(2, 0)` | corner |
| `v3` | `(0, 1)` | left-edge midpoint |
| `v4` | `(1, 1)` | **interior hub** (borders qA, qB, pent) |
| `v5` | `(2, 1)` | **interior** (borders qB, triR, triT, pent) |
| `v6` | `(0, 2)` | corner |
| `v7` | `(1, 2)` | top-edge midpoint |
| `v8` | `(2, 2)` | corner |

The faces, as vertex cycles:

| Face | Vertex cycle | Arity |
|---|---|---|
| `qA`   | `[0, 1, 4, 3]`     | quad |
| `qB`   | `[1, 2, 5, 4]`     | quad |
| `triR` | `[2, 8, 5]`        | triangle |
| `triT` | `[5, 8, 7]`        | triangle |
| `pent` | `[3, 4, 5, 7, 6]`  | pentagon |

Two faces that share an edge run it in opposite directions. `qA`, `qB`, `triT` and `pent` run
counter-clockwise seen from +Z. `v2`, `v8` and `v5` lie on one line, so `triR` has no area at these
positions, and neither a turning sense nor a normal of its own. Its cycle still agrees with its two
neighbours: it runs `v8` to `v5` where `triT` runs `v5` to `v8`, and `v5` to `v2` where `qB` runs `v2` to
`v5`. In a drawing with `v5` moved to the left, `triR` has area and runs counter-clockwise too. That
is a property of the drawing.

#### Measured coarsening

Whole mesh tagged:

```
   iterations = 1 :  9 V / 13 E / 5 F  -->  6 V / 10 E / 5 F   (5 triangles)
   iterations = 2 :  9 V / 13 E / 5 F  -->  4 V /  4 E / 1 F   (single quad)
   iterations ≥ 3 :  the same as 2
```

**The first step** removes `v2`, `v4` and `v7`. Every vertex but `v0` and `v6` is eligible. The seed is
`v1`, and the fill marks its neighbours `v2` and `v4`, keeps `v3`, `v5` and `v8`, and then marks `v7`.
The subgraph has an odd cycle through `v5`, `v7` and `v8`, where the two verts of one colour are `v5`
and `v8`, both kept. No two marked verts are neighbours, so each of them passes the count and goes.
The five triangles left are:

| Face | From | At the positions above |
|---|---|---|
| `[0, 1, 3]` | the rest of `qA` | counter-clockwise |
| `[1, 5, 3]` | the merged face at `v4` | counter-clockwise |
| `[3, 5, 6]` | the rest of `pent` | counter-clockwise |
| `[5, 8, 6]` | the merged face at `v7` | counter-clockwise |
| `[1, 8, 5]` | the merged face at `v2` | clockwise, normal −Z |

`v5` does not move, and it now lies outside the new boundary edge `v1-v8`. The last triangle
folds back over the others to reach that edge. Its cycle still agrees with its neighbours': it runs `v8`
to `v5` where `[5, 8, 6]` runs `v5` to `v8`. Do not turn it.

**The second step** leaves one quad. The fill keeps `v5` and marks its eligible neighbours `v6`
and `v8`, both boundary tees. They are neighbours of each other, and both go:

- Removing `v6` leaves the triangle `[3, 5, 8]` in place of its two faces:
  5 V / 8 E / 4 F.
- Removing `v8` shortens its merged face to `[1, 3, 5]` and splices the older edge between `v1`
  and `v3` into the moved one. The triangle `[1, 5, 3]` is already there with the same edges,
  wound the other way, so the shortened face is killed (§5.1.1). The moved edge now has two faces,
  `[0, 1, 3]` and `[1, 5, 3]`, and the helper's final join merges them into the quad
  `[0, 1, 5, 3]`: 4 V / 4 E / 1 F.

An implementation that omits the duplicate-face kill cannot reach it. The shortened face stays as
a third face on the edge between `v1` and `v3`, so the final join leaves more than one face.

With only `v4` and `v5` tagged, `v4` is the seed and `v5` goes. One step gives
`8 V / 11 E / 4 F`, one triangle and three quads.

### 7.3 Edges of three or more faces, bowties and wire edges

§3 to §5 need no special case for these, and the parts of the mesh around them are coarsened as
usual. This section gives what follows from the rules at each kind of border.

**A vertex on an edge of three or more faces** is not eligible (§3), so it is kept and the fill
does not pass through it. Three sheets that share a column of vertices are three
components, each with its own seed. The vertex stays in later steps as long as one of its edges has
three or more faces.

Example: three sheets of `4 × 4` quads share their column 0, with the vertices of each stored
row by row. In every sheet the seed is (0,1) and the 8 eligible vertices with an even sum of
row and column go. Each cell along the column has one of them as a corner and two on the
column, so the triangle left of it has the column edge as a side. Every column edge
keeps three faces, one triangle from each sheet. The merged quads of (1,1) and (3,1) touch the column at
one vertex each. The mesh goes from `65 V / 112 E / 48 F` to `41 V / 82 E / 42 F`. The second step
removes only (2,3) from each sheet, `38 V / 79 E / 42 F`, and the third nothing.

Removing a vertex *beside* such an edge can change the edge. Nothing suppresses this:

- **A cut between two column vertices that no edge joins** makes an ordinary new edge beside the
  column. Example: the quad `[v, c2, c1, c0]` at the removed tee `v`, where `c0`, `c1`, `c2` follow
  each other on the column. The cut from `c0` to `c2` leaves `[c0, c2, c1]` beside the two column
  edges, which keep their three faces.
- **A cut between the ends of a column edge** takes that edge over (§5.1, *The corner cut*). The
  edge gains the two faces beside the cut. Example: the quad `[v, c1, x, c0]`, where `c0` and `c1` have
  an edge of three faces. After `v` is gone that edge has five: the three, `[c0, c1, x]`, and the
  face merged at `v`.
- **A tee whose outer neighbours are the ends of a column edge** ends with its collapse splicing
  the two edges. The edge then has one face more, the tee's triangle, unless that duplicates a
  face and is killed. If the tee's disk anchor was a boundary edge, the helper's last join
  follows: it joins the face at the edge's radial entry with the next one, and adds the union
  without deleting either (§5.1, *Boundary tees*). If that join is refused, no face is added and
  the tee's triangle can stay reversed. If the anchor was the inner edge there is no last join.
  Example: `[2, 1, 0]` and `[0, 1, 3]` with 0 and 1 tagged, over the column faces `[2, 3, 4]`,
  `[3, 2, 5]` and `[2, 3, 6]`. Vertex 1 goes. Its anchor is the boundary edge to 2, and five faces
  are left: the three, `[0, 2, 3]` and the union `[0, 2, 5, 3]`. With the first face listed as
  `[0, 2, 1]` the anchor is the edge to 0, and the union is not made.

  The union runs along every other edge of the column face it copies, so each of those edges gains
  a face. A marked vertex on that face then has edges of three faces, fails the count of §5.1, and
  stays, even though it has no marked neighbour. Example: give each of the three column faces
  `[2, 3, w]` a tri-fan `w` that is marked and stored after the tee. Once the tee is gone, two of the
  three go, and the `w` on the copied face stays.

**A bowtie vertex** is one where two or more fans meet without a shared edge. In a mesh where no
face visits a vertex twice, it is not removed while it is a bowtie. An open fan has two boundary
edges at the vertex, and any second fan has at least two edges more. So a bowtie with an open fan
has four edges or more, some of them boundary edges, and §3 rejects it. The one bowtie that §3
accepts has two closed fans of two faces each: four edges, each with two faces. It can be marked.
Its corners are then cut as in §5.1. The helper finds that its faces are not one fan, refuses, and
changes nothing ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7, case 2). So an implementation
must:

1. count edges only, in §3 and in the recount of §5.1, and mark such a vertex;
2. cut its corners;
3. test that its faces form one fan only then, and keep the cuts if they do not.

Removing a neighbour can join the fans, and the vertex can then go in a later step. Example:
`[u, v, m]`, `[u, m, w]` and `[v, w, z]`, all tagged, stored `m`, `u`, `w`, `v`, `z`. `v` and `w` are
bowties, with four boundary edges each. The first step removes the tee `u`, which is anchored on
its inner edge, so no last join follows. Its triangle `[m, w, v]` lies on the edge between `v` and
`w`, which now has two faces, and `v` and `w` are tees. In the second step `w` is the seed and `v`
goes, which leaves `[m, w, z]`.

| Example | Result |
|---|---|
| Two sheets that share one vertex, a corner or a rim vertex of each | It stays at every step. Each sheet has its own seed and is coarsened around it |
| `[a, c, d]`, `[v, a, b]` and `[v, e, f]`, each twice, with `a` stored before `v` and both tagged | `a` is the seed and `v` is marked. There are only triangles, so nothing is cut and nothing changes |
| Two copies, sharing only `v`, of the closed solid `[v, a, x, b]`, `[v, b, y, a]`, `[a, y, x]`, `[b, x, y]`, with one `a` and `v` tagged | `v` is marked and stays. Each copy gains one edge from `a` to `b`, which both its cuts use: `9 V / 14 E / 8 F` to `9 V / 16 E / 12 F`, all triangles |

**A vertex with wire edges and faces** has none of the shapes of §3 and is not eligible while it has
both. A vertex at the loose end of a wire edge has one edge and is not eligible either.
The wire edge itself can go or gain faces:

- a corner cut between its two ends takes it over (§5.1);
- a tee whose outer neighbours are its two ends collapses onto it, and it is spliced into the tee's edge;
- a wire pair at its far end is removed, which joins it with the next wire edge. If an edge with
  faces already runs between the outer ends of the two, that edge is spliced in as well.

If a vertex has no wire edge left, it can be eligible in a later step. On a `6 × 6` grid with a
wire edge at the tee (0,3) and at the cross (2,3), all six of their neighbours in the grid go in
the first step. The cuts give the two vertices new edges. After that step (2,3) is between four
quads, with edges to (1,2), (1,4), (3,2) and (3,4). With the wire edges at (0,2) and (2,2)
instead, which would go without them, both stay.

A vertex with two wire edges and no face is a wire pair. It is eligible, and goes if the fill marks it
(§5.1). It stays if it is a seed, as it is with no eligible neighbour (§4.3).

---

## 7b. What this guide leaves out

The editor's wider decimation tool also resamples sculpt displacement onto a base mesh. That belongs
to the editor, not to the mesh operator, and is not covered here.

---

## 8. Equivalence and testing

Two unsubdivide implementations are compatible if, for every
`(verts, iterations)` input and every mesh, the post-unsubdivide meshes
are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Position exactness.** No vertex is created — every surviving vert
  keeps its exact input coordinate — so the surviving positions are
  bit-stable (up to the canonical position quantum), with no tolerance
  needed for the core.

- **Per-face customdata.** A welded face inherits one fan face's layers by the single-vert
  helper's donor rule, the last-completed half ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7), and
  not by the set-input operator's (§6.3 there). Unsubdivide never removes a vertex with more
  than four edges, and on fans that small several schedules give the same donor. Test the schedule
  on the helper itself, on a fan of valence 5 or more.

The rules fix three choices, so these must match:

- **The seed** is the first eligible vert in storage order (§4.2). With another seed the
  other class goes, and the classes can have different sizes. On the `4 × 4` grid they have 9 and 12
  vertices (§2).
- **The order** of the removals (§5) and of the corner cuts at one vert (§5.1). It decides
  which verts go on an odd cycle (§4.4) and where the new faces are stored.
- **The half that keeps the face** at each corner cut: the triangle at the removed vert
  (§5.1). The canonical comparison does not show it. A comparison in storage order does.

Cases to cover, all with the whole mesh tagged unless stated:

| Case | Section | Arm in `bmesh-compat-tests` |
|---|---|---|
| a `4 × 4` grid, one step, two steps and more | §5.2, §5.3 | `unsubdivide_grid4_whole_mesh_one_step`, `unsubdivide_grid4_two_step_convergence`, `unsubdivide_grid4_past_convergence_early_out` |
| the same grid with the seed in each class | §2 | `unsubdivide_removes_9_or_12_vertices_of_a_grid` |
| a subdivided grid and a subdivided strip, with the original vertices first | §2 | `unsubdivide_restores_a_subdivided_grid_in_two_steps`, `unsubdivide_does_not_restore_a_subdivided_strip` |
| a last join that deletes an untagged vertex | §5.1, §6 | `unsubdivide_deletes_an_untagged_vertex_in_a_last_join` |
| closed fans and the mixed patch, by vertex | §7.1, §7.2 | `unsubdivide_fans_and_mixed_patch_by_vertex` |
| ragged selections, and a hexagon on the border | §6 | `unsubdivide_ragged_selections_leave_triangles_and_quads`, `unsubdivide_takes_a_corner_off_a_hexagon_for_each_vertex_removed` |
| a column that three sheets share, and removals beside one | §7.3 | `unsubdivide_keeps_the_column_that_three_sheets_share`, `unsubdivide_cuts_beside_a_column`, `unsubdivide_takes_over_a_column_edge`, `unsubdivide_removes_a_tee_over_a_column_edge`, `unsubdivide_keeps_a_marked_vertex_when_a_join_adds_a_face_at_it` |
| bowties | §7.3 | `unsubdivide_keeps_the_vertex_two_sheets_share`, `unsubdivide_refuses_a_vertex_between_two_doubled_triangles`, `unsubdivide_leaves_the_cuts_at_a_vertex_it_cannot_remove`, `unsubdivide_removes_a_former_bowtie_in_a_later_step` |
| a wire edge beside faces | §7.3 | `unsubdivide_keeps_a_vertex_with_a_wire_edge` |
| random sheets, at one to three steps | §5.3 | `unsubdivide_random_sheets_match` |
