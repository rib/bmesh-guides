# Grid Fill

This document describes the **grid-fill** operation: the "I have two opposing
open edge loops and I want the rectangular region between them filled with a tidy
grid of quads" tool. The input is a *set of edges* that resolves to **exactly
two open (non-closed) edge loops** — the two opposing sides of the intended grid.
The operator finds the two **rail** sides that connect those loops' endpoints
(from wire/boundary edges already present in the mesh), arranges the four sides
into a rectangular lattice, **creates the interior grid vertices** by
interpolating the boundary, and tiles the lattice with **quad** faces.

It is the kernel behind the editor's "Grid Fill" command. Where
[edgeloop-fill](EDGELOOP_FILL.md) caps a single closed loop with **one** n-gon
and [triangle-fill](TRIANGLE_FILL.md) tiles an arbitrary edge net with
**triangles**, grid-fill is the structured middle ground: it produces a regular
`(cols−1) × (rows−1)` array of quads spanning a four-sided boundary, and it is
the only fill in the family that **creates new vertices** (the lattice interior).

[![An empty square frame with eight vertices becomes four quads that meet at the new centre vertex C.](../assets/illustrations/grid-fill-quads-light.webp)](../assets/illustrations/grid-fill-quads-light.webp)

*The heavy sides 0–1–2 and 3–4–5 are the input. Grid Fill finds
the rails 0–6–3 and 2–7–5 in the mesh. It reuses all eight perimeter
edges and joins C to 1, 7, 4 and 6. Each new edge separates two quads.*

<details markdown>
<summary>Text diagram</summary>

```
   input: two opposing open edge loops          after grid_fill:
   plus two connecting rail sides               a regular grid of quads
   (no face inside)

   3 ---- 4 ---- 5   top side                   3 ---- 4 ---- 5
   |             |                              |######|######|
   6             7   rails (left 6, right 7)    6######C######7
   |             |                              |######|######|
   0 ---- 1 ---- 2   bottom side                0 ---- 1 ---- 2

   8 perimeter verts, no interior, no face      one new interior vert C,
                                                four quads, perimeter reused
```

</details>

The single most important classification fact — the one that resolves the
standing question in
`../../bmesh-parity/FOLLOWUPS.md` under
"Fill family ↔ CDT" — is that **grid-fill is a structured grid fill, not a
triangulation, and therefore does not consume the
Constrained Delaunay triangulation prerequisite.**
A grid of quads spanning a four-sided region needs no Delaunay test, no sweep,
and no circumcircle question; the operator computes a lattice of vertex positions
by interpolation and builds quads over it. See §1.1.

---

## 1. Parameters

At the operator (BMOP) level grid-fill takes one element buffer and three knobs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The edges that delimit the fill. Treated as an undirected set: the operator runs edge-loop discovery over them and requires that **exactly two open edge loops** are left (§3.1). These are the two *opposing* sides of the grid. The other two sides (the **rails**) are searched for in the mesh (§3.2). |
| `mat_nr` | int | `0` | The material index of every face the operator creates, whatever its neighbours have (§7.3). |
| `use_smooth` | bool | `false` | When set, every new face is smooth-shaded. When clear, a new face has the shading of the bordering face that it takes its data from, or is flat if there is none (§7.3). |
| `use_interp_simple` | bool | `false` | Selects how the **interior** grid vertices are positioned (§5). When clear (default), positions come from a transform-based blend of the two side loops that follows their shape. When set, positions come from a simple bilinear weighting of the four boundary sides. Only affects interior-vertex *coordinates*, never topology. |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `faces.out` | face set | Every new face: one for each of the `(cols−1) × (rows−1)` cells of a `cols × rows` lattice, less one in the case of §3.4 where a cell has no face. They are in storage order (§7.1). |

There is **no `normal` parameter** (unlike triangle-fill): grid-fill never
projects onto a plane. Winding is settled from a vote over the four boundary
sides' radial data (§4.2), and the operator runs under the normals-recalc flag so
each new quad's normal vector is brought up to date as part of its commit pass.

The operator carries the `NORMALS_CALC` and `SELECT_FLUSH` type flags.

### 1.1 Grid-fill is a structured fill, not a triangulation — no CDT dependency

This is the load-bearing classification fact. Grid-fill produces a **regular
array of quads** whose interior vertices are computed by interpolation from the
boundary. It introduces no triangulation, no choice of diagonals
(contrast [`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §1.2.4), and
no circumcircle or Delaunay question of any kind.

**Consequence for the CDT prerequisite.** The
FOLLOWUPS "Fill family ↔ CDT" breakdown listed
grid-fill among the fill operators to classify. That resolves to **no: grid-fill
does not consume the `CdtProvider`.** A loopmesh implementation needs an edge-loop
walk, a rail-discovery path search, an interior-vertex interpolation, and a quad
constructor; it must not reach for a triangulation library. The CDT remains
relevant only to fill operators whose contract is genuinely "Delaunay
triangulation of a constrained region," which this is not.

Grid-fill is also nearly **directly isomorphism-comparable** against BMesh: the
output topology (the quad lattice) and its winding (§4.2) are fully determined by
the input. Only the interior-vertex *positions* need a tolerance, because two
faithful implementations of the interpolation can round differently (§9).

### 1.2 What this BMOP does *not* do: the single-loop "prepare" pass

A reader who knows the editor's Grid Fill tool expects to select **one closed
loop** and have it filled. That single-closed-loop case is handled by a
**higher-level prepare pass that lives outside this BMOP**: it inspects the one
closed loop, picks two "corner" cut points to halve it into two opposing open
side loops, and only then calls the grid-fill BMOP with those two sides. The
BMOP documented here starts *after* that split — its contract is strictly "two
opposing open loops + discoverable rails." A loopmesh grid-fill that wants to
accept a single closed loop must implement that corner-detection/halving prepare
step itself, as a layer on top of this operator; it is intentionally not part of
the kernel operator's behaviour and is tracked as a separate concern (§8, the
single-closed-loop note, and the matrix file).

---

## 2. The structural picture

The grid is a `cols × rows` lattice of vertices (`cols` columns, `rows` rows),
addressed `grid[x][y]` for `x in 0..cols`, `y in 0..rows`. Its four boundary
sides come from the input and the discovered rails:

```
            top side  (y = rows-1)
        +-------------------------+
        |  grid[0][rows-1] ...    |
   left |                         | right
   rail |        interior         | rail
 (x = 0)|   grid[x][y] created    | (x = cols-1)
        |                         |
        |  grid[0][0] ...         |
        +-------------------------+
            bottom side  (y = 0)
```

- **The two opposing sides** (here bottom = `y = 0` and top = `y = rows-1`) are
  the two input loops. Each has `cols` vertices.
- **The two rails** (left = `x = 0`, right = `x = cols-1`) are discovered from
  the mesh (§3.2). Each has `rows` vertices.
- **The four corners are shared** between a side and a rail.

The operator is additive over the perimeter and creates only the interior:

- **Perimeter vertices are reused.** Every boundary vertex (`x == 0`,
  `x == cols-1`, `y == 0`, or `y == rows-1`) is an existing vertex from a side or
  rail loop.
- **Interior vertices are created.** Every `grid[x][y]` with `0 < x < cols-1` and
  `0 < y < rows-1` is a **new** vertex, positioned by interpolation (§5). There
  are `(cols−2) × (rows−2)` of them.
- **One quad is created per lattice cell.** There are `(cols−1) × (rows−1)`
  cells; each becomes a quad face spanning its four corner vertices. All are wound
  the same way (§4.2), and §7 gives their data.

The radial-cycle consequence: each interior lattice edge ends up with the two
quads flanking it on its radial cycle (manifold interior); each perimeter edge
gains exactly one quad. A perimeter edge that previously bordered no face (a free
wire frame) becomes a boundary edge of the grid; a perimeter edge that bordered
one face (the loops were the open rim of an existing surface) becomes manifold.

---

## 3. Resolving the input into the four sides

Three things must be established before any vertex is placed: the **two side
loops**, the **two rail loops**, and a consistent **corner correspondence**
between them. Each step has a rejection it can trigger. A rejected call makes no
element and `faces.out` is empty. A call that §3.1 rejects changes nothing at all. One
that gets as far as the search of §3.2 can still show side edges that were hidden, and
it changes the order of the edges round some vertices (§3.4c).

### 3.1 The two opposing side loops, and the two-open-loops gate

The operator marks the input edges and splits them into loops, each an open chain or a
closed ring. The walk that does this is the one of
[`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §3.2, with the same seeds, vertex order and treatment
of a vertex where three or more input edges meet (a branch vertex). Its tags are the marks here.
Four of its rules decide what grid fill gets:

- **Seeds.** The marked edges are taken in the order in which they are stored. Each one that
  is still marked when its turn comes starts a loop.
- **Order and direction.** The loops that are kept are in the order of their seeds. Bridge
  loops reorders them later and grid fill does not: the first is side **A** and the second is
  side **B**. The vertex list of a loop has first what the walk from the seed's second stored
  end finds, in reverse, and then what the walk from its first stored end finds.
- **Branches.** A walk that comes to a vertex with two or more ways on is discarded. The edges
  that it crossed are used up. The ways on stay marked. So does the seed, also where an open
  loop is kept. It cannot start another loop, but a later walk counts it and can cross it. Two
  parallel input edges are two ways on for a walk that comes to them from a third edge. A walk
  that starts with one of them passes over the other. If no third input edge meets either, they
  give an open loop of two vertices.
- **Short lists.** A walk does not start at a vertex that an earlier walk has listed. A loop
  with fewer than two vertices is dropped.

Without a branch vertex, the loops are all the chains and rings of the input. Side A is then
the one with the input edge that is stored first. With one, neither side need have that edge.
Take three chains of two edges that meet at `c`:

```
   a2 --- a1 --- c --- b1 --- b2
                 |
                 d1 --- d2
```

| Edges in storage order | Loops kept |
|---|---|
| `(c,a1) (a1,a2) (c,b1) (b1,b2) (c,d1) (d1,d2)` | `[b2, b1]`, `[d2, d1]` |
| `(c,a1) (a1,a2) (c,b1) (b1,b2) (d1,d2) (c,d1)` | `[b2, b1]` |
| `(a1,a2) (c,a1) (c,b1) (b1,b2) (d1,d2) (c,d1)` | `[b2, b1]`, `[d2, d1, c, b1]` |

In each row the first seed is discarded at `c`. In the second row it is `c–a1`, which stays
marked. The walk from `d1` then finds two ways on at `c`, and is discarded too. In the third row
the first seed is `a1–a2`, and `c–a1` is used up. The only way on at `c` is the old seed `c–b1`.

What is left must be **exactly two open** loops. Discarded and dropped loops are not counted and
are no error, so an input with a branch is not rejected for the branch.

- **Not two loops → reject.** None, one, or three or more cannot define a pair of opposing
  sides. No input edge at all gives none. A single closed loop gives one; splitting it in two
  is the prepare pass of §1.2.
- **Either loop closed → reject.** A closed loop has no endpoints to attach rails to.

The two sides can share one vertex, which is then an end of both
([`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §3.4), as in the third row. Such a call gets past this
step but makes nothing (§3.2).

Hidden flags are not read here. A hidden edge or vertex in the input counts like a
visible one, and a call that is rejected here leaves it hidden.

The first and last vertex in side A's list are `a_first` and `a_last`, and those in side B's
are `b_first` and `b_last`. The side length
`cols` is A's vertex count (B is reconciled to the same count in §3.4).

> **Test status.** `op_grid_fill_branches.rs` compares BMesh with a model of this section in
> every scene, and then loopmesh with BMesh. The `grid_fill_branch_…` arms cover three and four
> chains at a vertex, with each edge stored first and both ways round, and parallel input edges.
> `grid_fill_ring_with_a_tail` covers a ring, and the `…_make_nothing` and `…_makes_nothing`
> arms cover rejected inputs and sides that share an end. `grid_fill_branch_search` draws
> random inputs with a branch.

### 3.2 Discovering the rails

The two rails are the sides that connect A to B. The operator finds them by searching the
mesh for a path of **wire-or-boundary** edges between A's and B's endpoints. An input edge that
is on neither side (§3.1) is an edge like any other here, and a rail can run along it.

**What a rail can use.** An edge is usable if it is not hidden and has no face or one
face. Whether its vertices or its face are hidden makes no difference.

**Hidden flags of the sides.** The operator hides every edge of both sides before the
first search, so that no rail runs along a side. After the last search it makes them
visible. It clears the flag, and does not restore it, so a side edge that was hidden is
visible after the call. This also holds if no rail is found or the rails overlap (§3.3). An
input edge that is on neither side keeps its flag, unless it is parallel to a side edge (below).

A side is a list of vertices here. For both passes, the edge between slot `i` and the
slot before it is the one that `lookup(side[i], side[i-1])` finds, for `i` from 1 up, side
A first and then side B. `lookup` is the query for the edge between two vertices of
[`../BMESH_API.md`](../BMESH_API.md) §6. The choice matters if another edge joins the same
two vertices:

- The parallel edge can be found and hidden in place of the side edge. The side edge is
  then usable, and a rail can run along it.
- The searches change the first edge of some vertices. If the crossed pairing was taken,
  side B is also reversed by the second pass (§3.3). So the second pass can find the other
  edge of the two. The edge that was hidden first then stays hidden.

**The search.** One search looks for a shortest path from a vertex of side A, the start, to
one of side B, the target. It works from both ends in turn, one level at a time:

```rust
fn find_rail(mesh, start, target) -> Option<Vec<Vertex>> {
    let mut usable = the edges that are not hidden and have at most one face;
    if start == target {
        for edge in edges_round(start) {
            if usable.contains(edge) { set_first_edge(edge.other(start), edge) }
        }
        return None;
    }
    let mut reached_from = { start: Start, target: Target };
    let mut levels = { Start: [start], Target: [target] };
    loop {
        for end in [Start, Target] {
            let mut next = [];
            for vertex in levels[end] {                   // in the order they were reached
                for edge in edges_round(vertex) {         // from its first edge
                    if !usable.remove(edge) { continue }  // each edge is looked at once
                    let other = edge.other(vertex);
                    match reached_from[other] {
                        None => {
                            reached_from[other] = end;
                            set_first_edge(other, edge);
                            next.push(other);
                        }
                        Some(e) if e == end => {}
                        Some(_) => return Some(path through edge),
                    }
                }
            }
            if next.is_empty() { return None }
            levels[end] = next;
        }
    }
}
```

`set_first_edge` makes the edge the first of the vertex's disk cycle
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5) and leaves the cycle's
order as it is. The start and the target keep their first edge. For every other vertex
reached, it is the edge by which the search came there. So it is also the way back: from
both ends of the edge where the two halves meet, follow first edges to the start and to the
target.

The search stops at the first edge that joins the two halves, in the middle of a level. The
vertices already added to `next` keep their new first edge. If a level adds no vertex, the
search fails at once, and the other end does not get another turn. The first edges that it
set stay set in both cases, and whether or not the call fills.

**From a vertex to itself.** If the two sides share an end (§3.1), one pairing (§3.3) joins that
vertex to itself. If that search runs, it finds no rail, even if a ring of usable edges passes
through the vertex. The search takes one step: each usable edge round the vertex becomes the
first edge of the vertex at its other end. If several lead to the same vertex, the last of them
stays its first edge. Then the search fails. In the other pairing both rails have the shared
vertex, so they overlap if both are found. Either way the call makes nothing.

**Equal routes.** The path is always a shortest one. Which of several it is depends on the
order of the edges at both corners and on the way:

- With two edges, the start's level reaches the middle vertices. Then the target's own
  order decides: the rail goes through the middle vertex that its edges come to first.
- With three, the start's order decides between the routes, since the start's second level
  finds the meeting edge. If one of its vertices has several ways on, that vertex's order
  decides among them.
- With four, the target's second level finds it, and the target's order decides first.

In general the end that finds the meeting edge decides first, the start if the number of
edges is odd and the target if it is even. A search from one end alone takes another route
in some of these cases.

The order is the one at the time of the search, with the first edges that earlier searches
of the same call have set. An example: side B's ends `b_first` and `b_last` are also joined
by a wire, the left rail has three edges, and two routes of two edges lead from `a_last` to
`b_last`. Round `b_last` the edges are the side edge, route 1, the wire, route 2. The first
search comes to `b_last` along the wire, which becomes its first edge. The second search
then meets route 2 before route 1. Without the wire it takes route 1.

A rail is not limited to the border of one face or of one hole. Any chain of usable edges
will do, and the shortest one is taken.

If no pairing of the ends (§3.3) has a path for both rails, the loops are not joinable
into a grid → reject ("loops are not connected by wire/boundary edges"). A pure pair of
parallel open loops with nothing between them (e.g. two free wire chains with no
rails) fails exactly here.

### 3.3 Endpoint correspondence and the flip

Side A and the left rail start at the same corner, `grid[0][0]`. Side B starts at
the other end of the left rail, `grid[0][rows-1]`, and the right rail starts at the
other end of side A, `grid[cols-1][0]`. So each end of A must be paired with the end
of B that a rail leads to. The operator tries the natural pairing first and falls
back to the swapped pairing:

1. **Try `a_first → b_first` and `a_last → b_last`.** If both rail paths exist,
   the rails are `rail_left` (from `a_first` to `b_first`) and `rail_right` (from
   `a_last` to `b_last`); loop B keeps its orientation.
2. **Otherwise try `a_first → b_last` and `a_last → b_first`.** If both exist, the
   rails connect the *crossed* endpoints, and loop **B is reversed** so its
   vertex order runs the same way as A around the lattice.

Each rail is a search of its own, in the order given here. If the first search of a
pairing fails, the second one is not run. So the possible runs are two searches (both of
step 1 succeed), or one or two in step 1 and then one or two in step 2. A first rail whose
partner fails is dropped.

Reversing B in the second case is what keeps the four corners coherent: without
it, the rails would cross and the grid would be built with a twist. After this
step the four corners are pinned:

```
   grid[0][0]        = a_first
   grid[cols-1][0]   = a_last
   grid[0][rows-1]   = b_first   (B's first after any flip)
   grid[cols-1][rows-1] = b_last
   rail_left  runs  grid[0][0]      -> grid[0][rows-1]
   rail_right runs  grid[cols-1][0] -> grid[cols-1][rows-1]
```

A further sanity gate: if the two discovered rails **overlap** (share a vertex, so they
don't bound a clean rectangle) → reject ("connecting edge loops overlap"). This happens
after the side edges are visible again. No other pairing is tried.

**Parallel edges.** From here on a rail is a list of vertices, like a side. If two edges
join neighbouring vertices of a member, the edge that the search used and the one that the
later steps find can differ. Each step looks it up afresh (§3.2), and the lookup does not
read hidden flags or count faces:

| Step | Lookup |
|---|---|
| Split (§3.4) | the slot being processed, then its neighbour |
| Vote (§4.2) and corners of the border (§7.2) | slot `i`, then slot `i + 1`, in lattice order |
| Edges of a new face (§3.4b) | the pair in the order given there |
| Collapse (§3.4b) | the survivor, then the far vertex, just before each edge moves |

A lookup along a rail can find an edge with two or more faces, which the search cannot use.

No edge is parallel to a piece of a split edge. So every piece between two slots of the
input belongs to the edge that the first split there found.

**A rail through a side.** A wire can lead a rail through an inner vertex of a side. Only
the rails are tested against each other, so the operator goes on and builds the lattice
with that vertex in two places. If the two places are in one cell, which takes an edge
parallel to the side's first or last one, the face visits the vertex twice. It then also
runs one of its edges twice, and a debug build of BMesh reports the face as invalid.

> **Scaffold status.** Two A/B tests exercise this step. The
> overlapping-rail rejection is pinned **determinately** by
> `grid_fill_overlapping_rails_create_nothing` over a frame
> (`Fixture::grid_overlapping_rails`) whose two opposing loops are joined only
> through a single shared hub vertex, forcing the two discovered rails to share
> it: both backends reject all-or-nothing and create nothing. The
> endpoint-pairing **flip** is exercised by
> `grid_fill_antiparallel_loops_fill_to_clean_grid_{3x3,4x3}` over a
> *counter-wound* frame (`Fixture::antiparallel_wire_ring`, top loop wound
> opposite to the bottom so the rails attach crossed): a faithful fill must
> reverse one loop to span the frame with a clean, non-self-intersecting grid,
> and both backends are pinned to the same clean grid, winding included (the
> positions distinguish clean from twisted). With the same rails, both branches build
> the same grid. The corners are pinned by side A's labelling (§3.4a), and B's reversal in
> step 2 only makes B agree with the rails. Which branch fires depends on B's discovery
> labelling. It can show in the first edges that the failed searches leave, in the choice
> between equal routes that follows from them, and in which of two parallel edges on side
> B stays hidden (§3.2).
>
> For a search from a vertex to itself, see `grid_fill_sides_that_share_an_end_…` in
> `op_grid_fill_branches.rs`. The other arms for §3.2 are in `op_grid_fill_rails.rs`:
> `grid_fill_hidden_…` for the flags, `grid_fill_equal_routes_…` and
> `grid_fill_shorter_route_over_edges_of_two_faces` for the routes, and
> `grid_fill_parallel_edge_on_a_…` and `grid_fill_parallel_edge_of_several_faces_on_a_rail`
> for the lookups.
> `grid_fill_rail_through_a_side` covers a rail through a side.
> `grid_fill_rail_search` compares random sheets with holes, wires and hidden elements.
> Each run compares BMesh with a model of this section first.

### 3.4 Span equalisation

The lattice must be rectangular: the two opposing sides must have equal vertex
counts, and so must the two rails. When they differ, the operator does **not**
reject — it equalises. The reconciliation is applied independently to the two
opposing sides and to the two rails, and runs in three phases.

**Phase 1 — expand the shorter member.** Of each unequal pair, the **shorter**
member is grown to the longer member's vertex count by inserting *temporary
scaffold vertices*: it subdivides the shorter loop's edges (each split adds one
vertex on the edge) until both members of the pair carry `max` vertices. Call the
larger count of the opposing-side pair `cols = max(bottom_cols, top_cols)` and the
larger count of the rail pair `rows = max(left_rows, right_rows)`. After Phase 1
the lattice is a full rectangular `cols × rows` (§4.1), and every interior vertex
is created and positioned by interpolation (§5) exactly as in the equal-sided
case.

**Phase 2 — collapse the scaffold back out.** The scaffold vertices are not wanted
in the final mesh. After the quads are built, each scaffold vertex is removed by
**collapsing** it into an adjacent perimeter vertex on the same side (an
edge-collapse that merges the two endpoints into one). The member gets back its
original vertex count and positions. §3.4b says which vertices and edges remain.

**The collapse direction is determinate, and keyed to the lattice — not to
geometry.** Which of the two endpoints survives a scaffold collapse is *not* a free
choice and must *not* be left to the iteration order in which the scaffold vertices
happen to be visited. Both endpoints of a scaffold's collapse edge are geometrically
valid merge targets — on a symmetric frame they yield equally valid (but
topologically *different*) quad/triangle partitions — so an implementation that
merges toward "whichever endpoint a hash-set walk reaches first" produces
**non-deterministic** output and will not match BMesh. The anchor is the member's
own start, its slot 0: `grid[0][0]` for side A and the left rail, `grid[0][rows-1]`
for side B, `grid[cols-1][0]` for the right rail (§3.3). Walk the member from there
in increasing index:

- *Which* segment a scaffold subdivides is fixed by the member's original vertex
  count — an even-distribution schedule that spreads the inserts across the
  segments, walked from the member's start. It does not depend on input ordering or
  vertex positions.
- The surviving endpoint of each scaffold's collapse is likewise a function of
  that schedule, walked from the member's start, never of enumeration order. For the
  **minimal single-scaffold expansions** this guide pins (a member grown by
  exactly one vertex, §3.4 worked checks), the scaffold collapses into its
  segment's **origin-ward (lower-index) endpoint** — the one reached first when
  walking from `grid[0][0]`. (When a member grows by more than one
  vertex, the survivor follows an alternating rule along the walk. A scaffold is always
  put on its survivor, never at the segment midpoint. §3.4a gives the whole rule.)

A loopmesh implementation must therefore decide each collapse survivor from the
fixed lattice index assigned by that schedule, *not* from the order in which it
enumerates scaffold edges. For the minimal cases this reduces to "the smaller
index along the member's axis wins." This is the single fact that makes the §3.4
fan reproducible across backends on a symmetric frame.

**Phase 3 — what the collapse leaves behind.** A collapse does not delete the cell
whose corner it removed; it *degenerates that quad into a triangle*. When a
scaffold vertex on the shorter side merges into its neighbour, the lattice cell
that had used the scaffold vertex as one corner loses that corner, and the
neighbour vertex it merged into is now shared by that cell **and** the adjacent
cell. In that face, the corner that goes is the one that starts the collapsed edge,
going round the face. The corner at the end of the edge stays, with the values that
§7.2 gave it. A cell at a corner of the lattice can lose two corners, when a side and
a rail both have a scaffold on that corner. It then has no face.

The result is a **fan**: a single vertex on the shorter side becomes the apex of one or more triangles, each spanning a single edge of the longer side as its
base. (The longer side is never subdivided, so adjacent lattice columns map to
genuine longer-side vertices one edge apart — a degenerated cell takes exactly one
longer-side edge as its triangle base, with the shared shorter-side vertex as the
apex.) So the final patch is **not a pure quad grid** — it is a mix of quads and
triangles.

For a pair with the larger count `n_max` and the smaller count `n_min` (and a
single-edge opposite axis, i.e. the minimal case), the patch over that pair lands:

```
faces over the pair      = n_max - 1
   of which quads         = n_min - 1
   of which triangles     = |n_max - n_min|       (= n_max - n_min)
new perimeter vertices    = 0   (every scaffold vertex collapses away)
```

The genuine **interior** lattice vertices (those at `0 < x < cols-1` and
`0 < y < rows-1`, §2) are unaffected by the collapse and survive at their
interpolated positions; only the *boundary* scaffold vertices are removed. So when
the *other* axis is longer than two (creating a real interior), those interior
vertices remain even though the mismatched axis's scaffold collapses.

> **Worked check (mismatched sides, 4-vs-3, single-edge rails).** A bottom side of
> 4 vertices opposing a top side of 3, with single-edge rails, fills to **two
> quads and one triangle** — the top side is the shorter member, so its middle
> vertex becomes a fan apex shared by all three cells. The single scaffold that
> expands the 3-vertex side to 4 subdivides the side's **second** segment (the
> even-distribution schedule for a 3→4 expansion lands the insertion there), and
> per the deterministic collapse rule it merges into that segment's origin-ward
> endpoint — which for the second segment is the side's **middle** vertex, not a
> corner. No vertex is created or left over (vertex count is unchanged):
> the lone scaffold vertex collapses back into the top-middle vertex. Write `bl`,
> `b1`, `b2`, `br` for the bottom side from left to right and `tl`, `tm`, `tr` for
> the top. In `Fixture::unequal_sided_wire_ring(4, 3)` the seed edge is stored
> `[0, 1]`, so `a_first = br = grid[0][0]` and lattice `x` runs right to left. The
> three faces, in the §7 base order, are `quad(b2, tm, tr, br)`,
> `triangle(b1, tm, b2)` and `quad(bl, tl, tm, b1)`. A faithful fill must
> reproduce this exact quad/triangle partition and winding, not reject and not
> emit a pure quad grid.

> **Worked check (mismatched rails, 2-vs-3, single-edge sides).** Equal single-edge
> opposing sides with a left rail of 2 vertices opposing a right rail of 3 fills to
> **one quad and one triangle** — the rail axis is equalised the same way. The
> shorter (left) rail has a single segment, `grid[0][0]–grid[0][1]`, so the lone
> scaffold subdivides *that* segment, and by the deterministic collapse rule it
> merges into the segment's origin-ward endpoint — the lattice **origin corner**
> `grid[0][0]`, **not** the far corner `grid[0][rows-1]`. This is the corner where
> side A and the left rail start (§3.3), and it is fixed by the lattice addressing,
> not by which corner is geometrically "lower": on a vertically symmetric frame both
> corners give a valid 1-quad-plus-1-triangle fan, and only the origin-ward choice
> matches BMesh.
>
> So the **bottom** lattice cell `(x=0, y=0)` is the one that degenerates. Its
> four corners are `grid[0][0]` (origin), `grid[1][0]` (bottom-right),
> `grid[1][1]` (right-rail middle), and the scaffold at `grid[0][1]`; once the
> scaffold collapses into `grid[0][0]` that cell becomes the **triangle**
> `( grid[1][0], grid[1][1], grid[0][0] )`, listed in the §7 base order. The upper
> cell `(x=0, y=1)` keeps all four distinct corners (its lower-left corner is now
> `grid[0][0]` after the collapse) and stays the **quad**
> `( grid[1][1], grid[1][2], grid[0][2], grid[0][0] )`. The two faces share the
> edge `grid[0][0]–grid[1][1]`, the origin corner joined to the right-rail
> midpoint. Had the collapse instead merged toward `grid[0][rows-1]` (the far
> corner), the triangle would land on the *top* cell — a valid fan, but a
> different topology that BMesh never produces and that the origin-ward rule rules out. The right
> rail's middle vertex (`grid[1][1]`) is a genuine perimeter vertex of the input
> (it bounds the rail), so it is retained; no new vertex is created, and the
> vertex count is unchanged.
> When the *side* axis is also longer than two (e.g. 3-vertex sides with a 2-vs-3
> rail mismatch), a genuine interior lattice vertex *is* created and survives the
> rail-scaffold collapse, landing at its §5-interpolated position.

> For the simplest inputs — two opposing sides of equal length and two equal
> rails — span equalisation is a no-op and can be ignored. It only fires for
> mismatched side or rail counts.

> **Test status.** Two A/B tests pin the equalisation behaviour:
> `grid_fill_unequal_sided_ring_fills_to_quad_tri_fan` over
> `Fixture::unequal_sided_wire_ring(4, 3)` (the mismatched-sides case → 2 quads + 1
> triangle, vertex count unchanged) and
> `grid_fill_unequal_railed_ring_fills_to_quad_tri_fan` over
> `Fixture::unequal_railed_wire_ring(2, 3)` (the mismatched-rails case → 1 quad + 1
> triangle). `LoopMesh::grid_fill` now implements the §3.4 span-equalisation path —
> it fills unequal sides/rails into the quad/triangle fan rather than rejecting
> them — so both tests are real cross-backend A/B arms (BMesh's `grid_fill` as the
> oracle, `LoopMesh::grid_fill` as the candidate); no `STUB` block remains in
> either. (For the current pass/fail state of each arm, consult the operator's
> matrix file rather than this guide.)

### 3.4a Non-minimal expansion: scaffold *position*, the alternating survivor, and the surviving interior vertex

§3.4's worked checks are all **minimal**: a single scaffold, a single-edge
opposite axis, and no interior vertex that survives the fill. Two facts only
become observable once the mismatch is **non-minimal** — a member grows by more
than one vertex, or the opposite axis is longer than a single edge so a genuine
interior vertex is created (§2). Both are pinned here at implementable depth, and
both are places where a naïve "subdivide each segment evenly, collapse toward the
origin corner" implementation quietly departs from BMesh.

**(a) Scaffold vertices are placed *coincident with an endpoint*, not at the
segment midpoint.** When the shorter member is expanded, each scaffold is inserted
by splitting one of the member's edges — but the split places the new vertex at
**parameter 0 along the edge**, i.e. *exactly on top of* one of that edge's two
existing endpoints, not at its middle. A scaffold therefore adds a **duplicate of
an existing perimeter vertex's coordinate** to the member's polyline; it does not
add a genuinely new intermediate point. The endpoint it coincides with is the same
endpoint it will later collapse back into (below), so the collapse is a *geometric
no-op* — it removes a coincident duplicate, moving no geometry.

This matters because the expanded member's polyline is what feeds the interior
interpolation (§5/§6). The boundary profile a faithful implementation must hand to
the interior solver is therefore the original member's vertices with **an endpoint
coordinate repeated** at each scaffold slot — *not* an evenly re-subdivided
polyline. An even-subdivision profile places the scaffold at, say, the midpoint of
its segment, which shifts every interior vertex interpolated from that side.

```
   member [P ---- Q] expanded to 3 slots (one scaffold S):

   BMesh (split at parameter 0):     even-subdivision (WRONG for parity):
      slot 0: P                         slot 0: P
      slot 1: S at P's position         slot 1: S at midpoint(P, Q)
      slot 2: Q                         slot 2: Q
```

**The split's element order — the scaffold is the split edge's *second* endpoint,
the survivor its *first*.** Each scaffold is introduced by splitting one segment
edge, and the split is *not* symmetric in its two endpoints. The operation names
one of the segment's two existing endpoints the **survivor** and the other the
**neighbour**, creates the scaffold vertex **coincident with the survivor** (the
parameter-0 placement above), and inserts it into the slot *between* them. In
element terms the freshly created scaffold vertex is the split edge's **second**
endpoint and the survivor is its **first**; the later §3.4 Phase-2 collapse removes
that second endpoint back into the first. Because the scaffold sits exactly on the
survivor, that collapse moves no geometry — its only effect is to duplicate the
survivor's coordinate into one member slot and then drop the duplicate. Which of a
segment's two endpoints is the survivor is chosen by the **swap flag** of (b);
naming the scaffold-vs-survivor order this way is what makes the collapse direction
reproducible without inspecting geometry.

**(b) The expand schedule: two passes, a running swap flag, and alternating collapse.**
The shorter member is grown from its `count` vertices to the pair's `target` count
by inserting `target − count` scaffolds. How many scaffolds each segment receives,
*which* segment each lands in, and *which* endpoint each collapses to are all pure
functions of `count` and `target` — never of iteration order, geometry, or the
input edge ordering. Three ingredients drive it: a running swap flag, a **doubling
pass**, and a **spread pass**. (These two passes are sub-steps *inside* §3.4's
Phase 1 — the expand — and must not be confused with §3.4's Phase 2, the collapse.)

**The swap flag.** A single boolean — call it `survive_processed` — initialised
**set** (`true`) before any scaffold is placed. Per scaffold it selects the
survivor of the split segment: **set** → the survivor is the **slot currently being
processed**; **clear** → the survivor is the **neighbour slot** whose shared segment
is split. For the ordinary *forward* split (a slot splitting the segment to its
follower) the processed slot is the segment's origin-ward (lower-index) endpoint, so
**set → origin-ward survivor, clear → destination-ward survivor**. The flag's
cadence has two parts:

- it **toggles once after every scaffold placed** (in both phases), and
- it **toggles one extra time at the end of each doubling pass** (doubling pass only).

It is a *single running flag*: it is never reset, so its state **carries unbroken
from the doubling pass into the spread pass**.

**Doubling pass — double until past half.** While the member has fewer than half the
target slots (`2·count < target`), run a *doubling pass*: walk the member's current
slots front to back and insert one scaffold per slot, taking `count → 2·count`. A
slot that has a follower splits the segment *ahead* of it (scaffold inserted just
after the slot); the **final** slot, which has no segment ahead, splits the segment
*behind* it instead (scaffold inserted just before it). Either way the survivor is
read off `survive_processed`, the flag toggles after the split, and one extra toggle
closes the pass. Repeat passes until `2·count ≥ target`. (For a genuinely short
target — e.g. `count = 4, target = 6`, where `2·4 = 8` is not `< 6` — the doubling
pass does **not run at all**, and the flag reaches the spread pass still in its
initial **set** state.)

**Spread pass — even-spread the remainder.** Once the member is at least half the
target, `extra = target − count` scaffolds remain, and they must be scattered across
the current `count` slots as evenly as possible. Frame this directly: partition the
index range `0..count` into `extra` equal-width buckets, and drop one scaffold into
each bucket, placed at the integer slot **just below the bucket's center**. Bucket
`k` (for `k` in `0..extra`) spans the fractional half-open range
`[k·count/extra, (k+1)·count/extra)`; its center is `c_k = (2k+1)·count / (2·extra)`.
The chosen slot is the **largest integer strictly less than `c_k`** — a consistent
low bias that also fixes the placement cleanly when `c_k` lands exactly on an integer
slot (it then steps to the slot below). As an integer expression:

```
fn spread_indices(count: usize, extra: usize) -> Vec<usize> {
    // One mark per equal-width bucket over 0..count, placed at the integer
    // slot just below the bucket center c_k = (2k+1)*count / (2*extra).
    // Equivalently: the largest integer strictly less than c_k.
    //   spread_indices(4, 2) == [0, 2]
    //   spread_indices(6, 1) == [2]
    (0..extra)
        // Numerator and denominator are both >= 0 (count >= 1, extra >= 1),
        // so this is ordinary truncating integer division — no negative
        // operands, hence no floored-vs-truncated-division subtlety.
        .map(|k| ((2 * k + 1) * count - 1) / (2 * extra))
        .collect()
}
```

Equal buckets guarantee the marks are as evenly spaced as an integer grid allows;
the "just below the center" tie rule is what makes the placement fully determinate
(and matches BMesh's own low-biased distribution). One scaffold is inserted at each
chosen slot — splitting the segment ahead of it (or behind it, for the final slot) —
while `survive_processed` keeps toggling per scaffold. The indices returned by
`spread_indices` refer to positions in the *pre-spread* slot sequence (as the walk
inserts scaffolds it skips over them so the cursor still lands on the
original-indexed slot).

Two consequences follow, and they are the whole reason this schedule matters for
parity:

- For a **single-segment** member (a 2-vertex side or rail), every scaffold lands in
  that one segment. Up to a target of 7 they are all on the member's first vertex,
  and the profile is `[m0, …, m0, m1]`. From 8 on, some are on `m1`. Both cases are
  worked below.
- For a **multi-segment** member grown by more than one vertex, the swap
  alternation *does* land some scaffolds on a segment's destination-ward
  (higher-index) endpoint, and the even-spread schedule selects *different* segments
  than a per-segment "one-at-a-time from the origin" rule would. This is where a
  naïve even-distribution implementation departs from BMesh.

**Worked schedule (2→5).** Member `m0 m1`, one segment, grown to 5.

- *Doubling pass.* `2·2 = 4 < 5`. The flag starts **set**.
    - Slot `m0` splits the segment ahead, `[m0, m1]`. Flag **set** → scaffold `a` on
      `m0`. Toggle → clear. `[m0, a, m1]`.
    - Slot `m1` is the last, so it splits the segment behind it, `[a, m1]`. That
      segment has its full length, since `a` is at `m0`. Flag **clear** → the
      survivor is the neighbouring slot, `a`, so scaffold `b` goes on `a`'s place,
      which is `m0`. Toggle → set. `[m0, a, b, m1]`.
    - The end of the pass toggles the flag → **clear**.
- *Spread pass.* `extra = 1`, `spread_indices(4, 1) = [1]`. Slot `a` splits the
  segment ahead, `[a, b]`. Flag **clear** → the survivor is `b`. Both ends of this
  segment are at `m0`, so the flag makes no difference to the position of `c`.
  `[m0, a, c, b, m1]`.
- *Survivors.* `c` is on `b`, `b` on `a`, and `a` on `m0`. The profile is
  **`[m0, m0, m0, m0, m1]`**.

**Worked schedule (2→8).** The doubling pass is the same and leaves `[m0, a, b, m1]`
with the flag **clear**. Then `extra = 4` and `spread_indices(4, 4) = [0, 1, 2, 3]`:

- Slot `m0` splits `[m0, a]`, flag **clear** → on `a`, at `m0`. Toggle → set.
- Slot `a` splits `[a, b]`, flag **set** → on `a`, at `m0`. Toggle → clear.
- Slot `b` splits `[b, m1]`, flag **clear** → on `m1`. Toggle → set.
- Slot `m1` is the last and splits the segment behind it, flag **set** → on `m1`.

The profile is **`[m0, m0, m0, m0, m0, m1, m1, m1]`**. The fan on a side like this has
four triangles at `m0` and two at `m1`.

**Worked schedule (4→6).** Member `m0 m1 m2 m3` (4 vertices, 3
segments) grown to 6.

- *Doubling?* `2·4 = 8` is **not** `< 6`, so the doubling pass does not run; the flag
  is untouched and stays **set**. Both scaffolds come from the spread pass.
- *Spread.* `extra = 6 − 4 = 2`, and `spread_indices(4, 2) = [0, 2]` (trace below).
  Two scaffolds, at slots 0 and 2:
    - Slot 0 (forward) splits segment `[m0, m1]`. Flag **set** → survivor is the
      origin-ward endpoint **m0**; scaffold placed on `m0`, inserted between `m0`
      and `m1`. Flag toggles → **clear**.
    - Slot 2 (forward) splits segment `[m2, m3]`. Flag **clear** → survivor is the
      destination-ward endpoint **m3**; scaffold placed on `m3`, inserted between
      `m2` and `m3`. Flag toggles → set.
- *Slot sequence* (scaffold slots shown by survivor):
  `[m0, (m0), m1, m2, (m3), m3]` → collapsed profile **`[m0, m0, m1, m2, m3, m3]`**.

The two extra scaffolds land on the **first and last** segments and collapse
**outward** — segment 0 toward its outer-left corner `m0`, segment 2 toward its
outer-right corner `m3` — precisely because the flag is *set* for the first pick and
*clear* for the second. A rule that gives each segment one scaffold in turn and always
collapses it towards the origin instead puts one scaffold in each of the **middle** segments 1
and 2, both collapsing to their lower endpoint, giving `[m0, m1, m1, m2, m2, m3]`.
Both are valid `min−1`-quad + `|Δ|`-triangle fans with the *same face-length
multiset*, but the triangles sit on **different cells** (BMesh: the two outer cells;
the origin-ward rule: two inner cells), so the meshes are genuinely non-isomorphic —
a different interior partition, not a relabeling.

```
spread_indices(4, 2):  extra = 2 buckets over slots 0..4, each width 4/2 = 2
  k = 0:  c_0 = (2·0+1)·4 / (2·2) = 4/4  = 1.0  → largest int < 1.0 = 0  → pick 0
  k = 1:  c_1 = (2·1+1)·4 / (2·2) = 12/4 = 3.0  → largest int < 3.0 = 2  → pick 2
  → [0, 2]      (integer form: ((2k+1)·4 − 1) / 4  = 3/4=0, 11/4=2)
```

**Worked schedule (3→7 — exercising both phases).** Member `m0 m1 m2` (3 vertices, 2
segments) grown to 7.

- *Doubling pass (one pass).* `2·3 = 6 < 7`. Flag starts **set**; walk slots
  `m0, m1, m2`:
    - `m0` (has follower): split `[m0, m1]`, flag **set** → survivor **m0**. Insert
      scaffold `a` (on `m0`) after `m0`. Toggle → clear. `[m0, a, m1, m2]`.
    - `m1` (has follower): split `[m1, m2]`, flag **clear** → survivor **m2**.
      Insert scaffold `b` (on `m2`) after `m1`. Toggle → set. `[m0, a, m1, b, m2]`.
    - `m2` (**final** slot, no follower): split the segment *behind* it, now
      `[b, m2]`; flag **set** → survivor is the processed slot, i.e. **m2**. Insert
      scaffold `c` (on `m2`) before `m2`. Toggle → clear. `[m0, a, m1, b, c, m2]`.
  - End-of-pass extra toggle → **set**. Count is now 6.
- *Doubling again?* `2·6 = 12` is not `< 7` → the doubling pass stops.
- *Spread pass.* `extra = 7 − 6 = 1`, `spread_indices(6, 1) = [2]`. One scaffold at slot
  2 = `m1`: split the segment ahead `[m1, b]`, flag **set** → survivor **m1**.
  Insert scaffold `d` (on `m1`) after `m1`. `[m0, a, m1, d, b, c, m2]`.
- *Survivors* `a→m0, b→m2, c→m2, d→m1` → collapsed profile
  **`[m0, m0, m1, m1, m2, m2, m2]`**.

Two things the reader can check here: the flag's cadence (set → clear → set across
the three doubling splits, then the *end-of-pass* toggle restores **set** so the
lone spread split collapses origin-ward onto `m1`), and the **final slot's backward
split** — an open member's last vertex has no segment ahead, so its doubling
scaffold subdivides the segment *behind* it, which is why `m2` accrues two scaffolds
while `m0` and `m1` accrue one each. (`spread_indices(6, 1)`: one bucket over slots
`0..6`, center `c_0 = 1·6/(2·1) = 3.0`; the largest integer strictly below `3.0` is
`2`, so `[2]`. Integer form: `(1·6 − 1)/2 = 5/2 = 2`.)

**(c) The surviving interior vertex.** When the opposite axis is longer than a
single edge, the fill creates a real interior vertex (§2). It is interpolated from
the expanded boundary profiles (§5/§6) **before** the scaffolds collapse, and it
**survives** the collapse at its computed position — only the boundary scaffold
vertices are removed. Because those profiles carry the repeated-endpoint
coordinate of (a), the interior vertex lands where the *coincident-endpoint*
profile puts it, not where an even-subdivision profile would.

> **Worked check (surviving interior, 3-vertex sides, 2-vs-3 rails).** Two
> 3-vertex opposing sides (`cols = 3`) with a **2-vertex left rail** opposing a
> **3-vertex right rail** fill a `3 × 3` lattice: the left rail is expanded to 3
> (one scaffold), and `grid[1][1]` is a genuine interior vertex that survives.
> Place the frame with `grid[0][0] = (0,0,0)`, bottom side
> `(0,0,0),(1,0,0),(2,0,0)`, top side `(0,2,0),(1,2,0),(2,2,0)`, right-rail middle
> `(2,1,0)`. The left rail's lone scaffold `grid[0][1]` is placed **coincident with
> the origin corner `(0,0,0)`** (parameter-0 split), and collapses back into it.
> In `use_interp_simple` mode the interior `grid[1][1]` (at `u = v = ½`, all four
> §6.1 weights `¼`) blends its four boundary neighbours
> `grid[1][0] = (1,0,0)`, `grid[0][1] = (0,0,0)`, `grid[1][2] = (1,2,0)`,
> `grid[2][1]` right-rail `(2,1,0)`:
> `¼·((1,0,0)+(0,0,0)+(1,2,0)+(2,1,0)) = (1.0, 0.75, 0)`. An even-subdivision
> implementation that placed the scaffold at the rail midpoint `(0,1,0)` instead
> would blend `¼·((1,0,0)+(0,1,0)+(1,2,0)+(2,1,0)) = (1.0, 1.0, 0)` — a `0.25`
> error in `y`. The default transform mode reads the same expanded rail and
> diverges in the same direction (a larger `y`-offset here: BMesh `(1, 0.5, 0)` vs
> the midpoint form's `(1, 1.0, 0)`, a `0.5` error in `y`).
> The final topology (3 quads + 1 triangle, one surviving interior vertex) is
> identical either way; only the interior vertex's *position* distinguishes them.

**The orientation is determined by loop discovery — it is *not* arbitrary.**
Which physical corner is `grid[0][0]` — and therefore which end of a
single-segment member is `m0` — is a **determinate function of how the two side
loops are discovered**, fixed by quantities any implementation owns. The rule:

> `grid[0][0] = a_first`, where `a_first` is the first vertex in the list of the first
> loop that discovery keeps (§3.1). If the input has no branch vertex, this is the end of
> the side with the **lowest-indexed marked input edge** that is reached by crossing that
> edge from its **first stored endpoint to its second** and walking on.

Three facts make this rule implementable from this guide alone, and together they
show why it once *looked* arbitrary but is not:

- **(i) The input edge set's order is inert.** The operator consumes the input
  edges as a *membership set*: it stamps a mark on each of them, then discards the
  incoming order and **rediscovers** the two loops by scanning the mesh in
  element-index order (§3.1). The array that delimits the fill is never walked, so
  reversing or permuting it changes the output **not at all**. This is why
  the orientation looked like a free artifact from the call site — the one input a
  caller might perturb has no effect on the result.
- **(ii) Loop A is the first loop that is kept.** Discovery takes its seeds from the marked
  edges in ascending mesh-edge-index order, and the loops it keeps stay in the order of their
  seeds. Without a branch vertex no loop is discarded, so loop A has the lowest-indexed marked
  edge, and the lowest-indexed edge that is not in it seeds loop B. With one, the loop that the
  lowest-indexed edge seeds can be discarded (§3.1). Loop A can then start from a later seed.
- **(iii) The walk direction is the seed edge's stored endpoint order.** Every edge
  stores its two endpoints as an ordered pair `[first, second]`, fixed when the
  edge is created, never a hash-, pointer-, or tag-array order. The list starts with the
  vertex that the walk from the seed's `second` endpoint reaches last. Without a branch vertex
  this is the end of the chain on that side of the seed, and swapping *only* the seed
  edge's stored endpoint order flips `a_first` to the other end and mirrors
  the entire grid. With one, the walk from `second` adds nothing if an earlier walk has listed
  that vertex. `a_first` is then the seed's `first` endpoint itself. In the first row of §3.1,
  `(c,b1)` gives `[b2, b1]`, and `(b1,c)` would give `[b1, b2]`. Swapping the endpoints can also
  change which loops are kept.

On a free frame the discovery labelling is the only input that orients the
lattice. It fixes four results together: the fan-apex corner (this section), the
§3.4 collapse survivor (keyed to `grid[0][0] = a_first`), the free-frame winding
(the §4.2 base order runs counter-clockwise in lattice coordinates, so moving
`grid[0][0]` to the other terminus of A reverses every face), and the §3.3
pairing branch. The first three follow from `a_first` alone.
The pairing branch also depends on how loop B was labelled. With the same rails
it changes neither the faces nor their order. §3.3 says where it can show.

On a **left–right symmetric** frame the two possible discovery labellings are mirror
images. An implementation that adopts the other labelling places the fan apex on
the mirror-opposite corner and builds every free-frame face reversed. Both are
valid grids, but a position-keyed, winding-sensitive comparison reports them as
different meshes. The rule above pins one of them, provided the two backends agree
on the discovery labelling, which is the harness dependency below.

**Harness dependency (for A/B comparison).** Landing the *same physical apex* on a
given A/B fixture takes more than each backend obeying the rule: it needs the two
backends to assign element indices and store edge-endpoint pairs *in the same order
the fixture feeds them*. Concretely, an implementation must assign its vertex/edge
keys in the fixture's creation order and store each edge's endpoints as `[a, b]` in
the order created — matching how the same fixture populates the oracle backend. When
those line up (a shared fixture builds both backends in one creation order, as the
A/B harness does today), the rule lands the apex on the same corner in both; and
because both backends run the same fixture through the A/B arm, any future drift in
key assignment or endpoint storage would surface there as a mismatch. An
implementation that puts the origin at the lowest vertex key instead lands the fan of
a 2-vs-4-sided wire ring at the bottom-**left** corner, where the rule and BMesh have
it at the bottom-**right**.

> **Test status.** In `op_grid_fill.rs`,
> `grid_fill_unequal_railed_interior_scaffold_position_matches_oracle` pins the
> surviving interior vertex of (c), and
> `grid_fill_unequal_sided_2v4_multi_scaffold_apex_matches_seed_oriented_oracle` pins
> the corner of a single-segment fan. In `op_grid_fill_corner_data.rs`,
> `grid_fill_grows_one_edge_onto_both_of_its_ends` checks the 2→8 case.

### 3.4b What remains after the collapse, and where it is stored

A split keeps the member's edge on the side of the new vertex away from the survivor.
The short edge that it adds runs from the survivor, its first stored end, to the
scaffold, its second. The collapse removes the scaffold and the short edge. The
scaffold's other edges pass to the survivor, each at the same stored end as before.
So, outside the two cases under "When the places are not fixed", every vertex and edge of
the input keeps its place in storage and its two ends in order, unless it has a parallel
edge.

If the survivor already has an edge to the same far vertex, the edge that passes to it is
merged into that one and is gone. If there are several, the lookup of §3.3 picks one, with
the edges round both vertices as they are at that moment
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5). This need not be the
lowest one, nor the first round the survivor. The one that was there keeps its place, flags
and layers, and gets the other's faces (§3.4c). An edge of the input takes part in two ways:

- An input edge joins a member's vertex to a vertex opposite. A new edge from the scaffold
  to that vertex goes, so the input's edge is used, as it would be without a split.
- A parallel edge lies beside the member edge that was split. The member edge goes, though
  it is the input's, and the parallel one remains with the faces of both.

Two new edges can also become one, in two cases:

- At a corner where a side and a rail both have a scaffold (below).
- At a vertex `s` that is on a side and, away from the corners, on a rail too (§3.3, "A rail through
  a side"), if a scaffold `t` is on it. `s` in its place on one member and `t` on the other can both
  be next to the same interior vertex `i`. Then `t`–`i` is merged into `s`–`i`, whichever was made
  first. With one scaffold on `s`, it is fixed that `s`–`i` remains.

If no slot is free before the call, the edges that the operator adds come after those of the
input. Otherwise they can take slots among those (§3.4d). They are made with the
faces, cell by cell in the order of §7.1. For a cell with the corners `c0 c1 c2 c3` in
the order of §7.1, scaffolds included, look at the pairs `c3 c0`, `c0 c1`, `c1 c2` and
`c2 c3` in that order. Make an edge for each pair that has none. Its first stored end
is the one named first here. A pair that collapses makes no edge.

Use the four corners, not those of the triangle that the cell becomes. Take a cell on
side A whose bottom edge collapses, with the grid in the flipped order. It goes
`grid[x][0]`, `grid[x][1]`, `grid[x+1][1]`, `grid[x+1][0]`, and the last pair, `c3 c0`,
is the one that collapses. If neither is there yet, the edge `grid[x][1]` to
`grid[x+1][1]` comes first and the edge from `grid[x+1][1]` down to the side second.
Building the triangle directly looks at its closing edge first and swaps the two.

If the corner that goes (§3.4) was the face's first corner, the next one round the face
becomes the first.

**When the places are not fixed.** BMesh collapses the short edges in an order that
comes from their memory addresses. That order decides what remains in two cases:

- A split whose survivor is the second stored end of a short edge. It needs a doubling
  pass, and then a later split between a scaffold and the vertex it is on. Two short
  edges then end at the same new vertex. Depending on which one collapses first, a
  scaffold can outlive the vertex of the input. An edge of the input at that vertex can then be
  merged into a new edge, or into an edge parallel to it, and be gone (§3.4c).
- A side and a rail that both have a scaffold on the same corner of the lattice. An
  interior edge from one scaffold and an interior edge from the other become one, and
  either can be the one that stays. The vertices are still fixed.

The first case depends only on the two counts:

| Member has | Not fixed when it grows to |
|---|---|
| 2 | 5 or more |
| 3 | 9, 10, and 12 or more |
| 4 | 11 or more |
| 5 | 13, and 15 or more |
| 6 | 15, and 17 or more |

The same frames gave different answers in different runs of the same test program. A
scaffold that remains is at the same position and has the vertex's layers and flags,
but it is not selected. The positions, the faces and their order, each face's first
corner and every corner's values are the same whichever remains. An implementation can
keep the input's vertices in all cases.

> **Test status.** The `grid_fill_stores_…_in_order` arms compare the places of all
> vertices, edges and faces, each edge's two ends and each face's first corner. They
> cover equal spans, sides of 5 and 3 and rails of 5 and 3, in both orders.
> `grid_fill_growths_whose_places_are_not_fixed` checks the table up to 20 against the
> test's model of §3.4a, without running BMesh. `grid_fill_corner_data_search` checks on
> BMesh that the input keeps its places in every frame that those two unfixed cases leave
> out.

### 3.4c The edges round each vertex and the faces round each edge

The result has a fixed order of the edges round each vertex, from a first edge on
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5). It decides where later
walks round the vertex start and which of two parallel edges a lookup finds. Two rules of
§6.5 there are used throughout. An edge that is added goes just before the first edge, so
it is the last of the walk. If the first edge is removed, the next one becomes the first.

The order changes in these steps:

1. **Searches.** Each search makes the edge by which it reached a vertex that vertex's
   first edge (§3.2). Vertices off the frame are reached too. This is all that happens in a
   call that finds no rail or whose rails overlap.
2. **Splits**, for a member that grows. Let a split take the member edge `m`, with the
   survivor `s` and the added vertex `t`. `m` leaves `s`, and the short edge `s`–`t` joins
   `s` as its last. Round `t` the order is the short edge, then `m`.
   A split alone leaves `m` first
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1). Grid fill then
   makes the short edge the first. At its other end, `m` keeps its place. The shorter side
   grows first and then the shorter rail, each in the order of §3.4a. Each lookup reads the
   order that the splits before it left. The vote, the corner data and the faces come after
   all splits.
3. **Faces.** Each new edge is added as the last one at both its ends, in the order in
   which the edges are made (§3.4b). An interior vertex starts with no edge, so its first
   edge is the first one made there.
4. **Collapse.** The short edge leaves `s` and `t`. The other edges of `t` then move to the
   end of `s`'s order one at a time, in `t`'s order: `m` first, and then the new edges made
   at `t`. At their other ends they keep their places. An edge that is merged into another
   (§3.4b) leaves both its ends, and the one it is merged into stays where it was.

So if one vertex was added on `s`, the order round `s` at the end is:

1. the edges that it had after the searches, without `m`, from its first edge, or from the
   one after `m` if `m` was first;
2. the new edges made at `s` itself, in the order made;
3. `m`;
4. the new edges made at `t`, in the order made.

An edge that is merged into another (§3.4b) is in none of these groups. The one that it is
merged into keeps its place in the first or second.

An implementation that makes no splits has to sort `s`'s edges into this order. It is not
the order in which the new edges are made, since those of `s` and of `t` are made in turn.
`s` is a vertex of a member, and it is in two lattice slots, its own and `t`'s. New edges
made for a corner of a cell in its own slot belong to the second group, and those for a
corner in `t`'s slot to the fourth.

> **Worked check.** Side A is `b0 b1 b2 b3`, side B is `t0 t1 t2`, and each rail is one
> edge. Side B grows by one vertex `t`, which is on `t1` and splits `t1`–`t2`. Let the edges
> round `t1` start as `t1`–`t0`, `t1`–`t2`. No search reaches `t1`. The split leaves
> `t1`–`t0` and the short edge. The first cell makes `b1`–`t1`, and the second makes
> `b2`–`t`. After the collapse the order is `t0`, `b1`, `t2`, `b2`, by the far ends.

**Where the order is not fixed.** BMesh collapses the short edges in an order that comes
from their memory addresses. This decides the order round:

- a vertex that more than one added vertex is on. Each added vertex brings its edges to the
  end when its turn comes. This includes a corner where a side and a rail both have one;
- both ends of an edge that remains of two or more where it is not fixed which one does: of two
  new edges (the corner with two scaffolds in §3.4b), or of edges at a vertex that an added one
  can outlive.

Round these vertices, only which edges there are is fixed. Any order will do. Round all
others the order is as above, also in the same mesh.

**The faces round each edge.** An edge also has a fixed order of its faces, from a first
face on, the one at its radial entry
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5). A face that is put on
an edge becomes the first, and the one that was first becomes the last. So `[a, b, c]`
becomes `[f, b, c, a]`. Four steps change the order:

1. **Split.** The faces of the member edge are put on both pieces one at a time, from the
   first on. `[a, b, c]` becomes `[c, a, b]` on each. Each further split of a piece does the
   same again.
2. **New faces.** Each is put on its edges as it is made, cell by cell (§7.1).
3. **Merge.** At the collapse, the faces of the edge that goes are put on the one that
   remains, one at a time from the first on.
4. **A cell left with two corners** (§3.4). Its face leaves its edges. If it was the first on
   one, the next one round that edge becomes the first.

For two common cases this gives:

- A member edge has the faces `[e0, e1]` and is split once. The split gives `[e1, e0]`, and the
  new face `f` gives `[f, e0, e1]`. Without a split it would be `[f, e1, e0]`.
- An input wire joins `s` to a vertex on the opposite member, and a new edge at `t` is merged
  into it. That edge has the faces of two cells, made in the order `f0`, `f1`, so it has
  `[f1, f0]`. The merge takes `f1` first, and the wire ends with `[f0, f1]`. If the wire
  already had a face `e`, it ends with `[f0, e, f1]`. An implementation that puts both faces
  on the wire as it makes them gets `[f1, f0]` and `[f1, e, f0]`.

**Where the order of the faces is not fixed.** Only an edge that a merge can reach is in
doubt. To find these edges, look at the mesh after the faces are made and before the first
collapse. Each added vertex is on a vertex of the input. Group the edges, without the short
ones, by the two vertices that their ends are on. An interior vertex counts as itself. Each
group ends as one edge, or as several parallel ones.

If a group has one edge, nothing is merged into it and its order is fixed. So a split member
edge without a parallel edge always has the order of the steps above, also in a mesh where it
is not fixed which vertex remains (§3.4b).

If it has more, find the edges that *stay*. A short edge collapses onto its first stored end.
An edge stays if, from each of its ends, short edges lead from first end to second end to the
matching end of every other edge in the group, or the two ends are the same vertex. No other
edge of the group can outlive it. The order is fixed in these cases:

- One edge stays and the group has one other. The other is merged into it. This is the input
  wire above, also if two vertices are added on `s`, and an edge parallel to a split member
  edge, also if a vertex is added on each end. It is also the two new edges at a vertex where a
  rail passes through a side and one vertex is added (§3.4b).
- Several edges stay, which are parallel edges of the input, and the group has at most one
  other edge. From both of their vertices, short edges must lead to every vertex added there,
  so that neither vertex can go. The other edge goes into the one that the lookup finds.
  The lookup takes the one in the lower place, counted from each end's first edge. At equal
  places, the survivor's wins. The choice is not fixed if the ends start with different
  parallel edges and the order of the collapses can change that result: by first removing
  edges before one of them, or, at equal places with a vertex added on each end, by deciding
  which end is the last survivor.
- The group is two new edges at a corner with two scaffolds, and the corner is
  `grid[0][rows-1]` or `grid[cols-1][0]`. The cell there loses its face, and it is made after one
  of its two neighbours and before the other. Either edge can remain, but it ends with the
  face that was made first, and then the other.

In every other group of more than one edge the order is not fixed. These are:

- the two new edges at the corner `grid[0][0]` or `grid[cols-1][rows-1]`. The cell there is
  made before both its neighbours or after both;
- an edge of the input and either a new edge or the split member edge, where the short edges
  between their ends do not all lead away from one of the two. This needs a vertex of the
  input that an added one can outlive (§3.4b). If the input's vertex collapses onto the added
  one, a wire is merged into the new edge, which remains in its place;
- parallel edges of the input that both end at such a vertex. They move one at a time, and the
  second is merged into the first. If the vertex remains, both edges do;
- three or more edges of which two or more do not stay;
- parallel edges among which the choice of the lookup is not fixed, as above.

For such a group, only which faces there are between the two vertices is fixed.

> **Worked check.** Side A is one edge `s`–`e` and grows to five, side B is `t0` to `t4`, and
> each rail is one edge. Side A's slots become `s p q r e`. The short edges, first end first,
> are `s`–`p`, `p`–`q` and `r`–`q`, and the member edge is `r`–`e`. The new edges are
> `p`–`t1`, `q`–`t2` and `r`–`t3`. A wire from `s` to `t1` or `t2` stays, since the short edges
> lead from `s` to `p` and `q`, so its order is fixed. They do not lead to `r`. If `r`–`q` is
> collapsed last, `r` remains in place of `s`, and a wire from `s` to `t3` is merged into the new
> edge. If it is collapsed first, the new edge is merged into the wire.

> **Test status.** `op_grid_fill_rails.rs` compares the edges round every vertex on both
> backends. The `grid_fill_edge_order_…` arms cover equal and unequal spans, a hole, a rail
> on the rim of a surface, calls that find no rail and rails that overlap.
> `grid_fill_changes_which_parallel_edge_a_lookup_finds` shows a later query that returns
> another edge. `grid_fill_rail_search` and `grid_fill_corner_data_search` compare the same
> on random meshes, and compare the vertices whose order is not fixed by their set of edges.
>
> Both files compare the faces round every edge, and check BMesh against a model of this
> section. The `DATA` and `ORDER` arms of `op_grid_fill_corner_data.rs`, its search and every
> arm of `op_grid_fill_rails.rs` that compares whole meshes fail if loopmesh's order differs.
> Only the groups above that are not fixed are left out. For them the faces between the two
> vertices are compared as a set, and each arm prints how many there are. The `grid_fill_face_order_…` arms cover wires and parallel wires
> across the frame, for sides and for rails, side edges of several faces, a corner with two
> scaffolds, and a wire at a vertex that an added one can outlive.
> `grid_fill_parallel_edges_to_choose_from_at_the_collapse`,
> `grid_fill_parallel_edge_that_the_collapse_finds_second` and
> `grid_fill_parallel_edges_where_another_merge_moves_the_choice` cover the lookup among
> parallel edges. `grid_fill_face_order_in_any_order_of_the_collapses` runs the model alone with
> 24 orders of the collapses for each mesh, and reaches every kind of group that is not fixed.
> Those groups come out differently, and no others do. Where the only parallel edge that is
> added has no face, just the fixed groups are checked.

### 3.4d The storage slots that are taken and freed

A new element takes the slot that was freed last, or the next slot never used if none is free
([`../BMESH.md`](../BMESH.md) §3). When a member grows, BMesh makes added vertices, short edges
and some other elements, and then frees them. This has two results:

- The elements that are made after the fill reuse those slots.
- If slots were free before the call, the added elements take them first. The elements that stay
  then get other slots than they would without the added ones.

An implementation that makes no splits has to take a slot for each of these elements, hold it with
a placeholder, and free it. A call that makes nothing takes no slot and frees none.

**Taking.** Vertices, edges and faces each have their own slots. Take them in this order:

1. **Splits.** Each split takes a vertex slot for the added vertex and an edge slot for the short
   edge. The member edge keeps its own slot. The splits are in the order of §3.4a, first those of
   the shorter side and then those of the shorter rail.
2. **Interior vertices**, row by row (§5).
3. **Cells**, in the order of §7.1. Each takes an edge slot for each edge that it makes, in the
   order of §3.4b, and then a face slot.

In step 3, treat every added vertex as a vertex of its own, as it is until the collapse. So a slot
is also taken in these cases:

- **A new edge beside one of the input.** The added vertex `t` is on `s`, a cell needs an edge from
  `t` to the vertex `o`, and `s` already has an edge to `o`. The cell takes a slot for `t`–`o`
  when its turn comes.
- **The second inner edge at a corner with two added vertices.** Let a side and a rail both have an
  added vertex on their common corner, and let `t` and `u` be the ones next to it. Let `i` be the
  inner vertex of the cell there. Both `t`–`i` and `u`–`i` take a slot, each in the first cell that needs it. At
  `grid[0][0]` the corner cell takes both. At `grid[cols-1][rows-1]` the two cells next to it have
  taken them already. At the other two corners, the cell made before the corner cell takes one and
  the corner cell takes the other.
- **The second inner edge where a rail passes through a side.** The added vertex `t` is on `s`, and
  `s` is on the other member too. Both can need an edge to the same inner vertex `i` (§3.4b). Each
  takes a slot in the first cell that needs it, and either can be first. The collapse frees the slot
  of `t`–`i`.
- **The face of a cell that is left with two corners** (§3.4). It takes a slot like any other.

All of this comes before the first slot is freed. So the slot of each element that is made is
fixed, and so is the number of slots ever used.

**Freeing.** Each collapse removes one short edge and the vertex `t` at its second end, which is the
added one unless that one can outlive the input's (§3.4b). It frees slots in this order:

1. the short edge;
2. the edges of `t` that are merged into another edge (§3.4b), in their order round `t` (§3.4c): the
   member edge if it has a parallel one, and then the new edges made at `t`, in the order made;
3. the face left with two corners, at the second collapse of the two that take a corner of it;
4. `t`.

The slot freed last is reused first. So with one added vertex, the next edges take the slots of
the merged edges from the last to the first, then the slot of the short edge. Slots
that were free before the call and were not taken come after all of these, in the order that they
had.

> **Worked check.** Take the frame of the worked check in §3.4c, with no free slot. It has vertices
> 0 to 6, edges 0 to 6 and no face. The split takes vertex 7 and edge 7. The cells make `b1`–`t1`
> as edge 8 and `b2`–`t` as edge 9. The collapse frees edge 7 and vertex 7. The next two vertices
> take 7 and 8, and the next two edges 7 and 10.
>
> Now add a wire `b2`–`t1` as edge 7. The short edge is 8, `b1`–`t1` is 9 and `b2`–`t` is 10. The
> collapse frees 8, and then 10, which is merged into the wire. The next edges take 10, 8 and 11.

> **Worked check.** Before the call, vertex slots 2 and 5 are free, and 5 was freed last. One
> vertex is added and there are two interior vertices. The added vertex takes 5, the first interior
> vertex 2, and the second a slot never used. The collapse frees 5. Without a split the interior
> vertices would take 5 and 2.

**What is fixed.** Only the order between collapses comes from memory addresses (§3.4b). With one
added vertex there is one collapse, and the order in which all free slots are reused is fixed. With
more, each kind of element is fixed as far as this table says:

| | Only the set of freed slots | Only their number | Not even the number |
|---|---|---|---|
| Vertices | no added vertex can outlive one of the input | one can (the table in §3.4b) | never |
| Edges | in every group of §3.4c with several edges, it is fixed which remain | in some group it is not | the same, and two edges of that group still join the same two vertices after the splits |

- **Faces.** At most one is freed, since only one side and one rail grow and they have one corner in
  common. So the order is always fixed.
- **Edges at a vertex that can go.** If an added vertex can outlive that of the input but no two
  edges become one there, each collapse frees just its short edge, and the set of edge slots is
  fixed.
- **Only the number.** In a group of §3.4c where no edge stays, any of several can be the one that
  remains. This includes the two inner edges at a corner with two added vertices: one of their two
  slots is freed. It also includes a split member edge and one edge parallel to it, at a vertex that
  an added one can outlive.
- **Not even the number.** Two parallel wires end at a vertex of the input that an added one can
  outlive. If it goes, the wires become one and a slot more is freed. If it stays, both remain.

The slots that were free before the call and are left keep their order in every case. Where the
order of the others is not fixed, an implementation can free them in any order.

> **Test status.** `op_grid_fill_slots.rs` makes vertices, edges and faces after each fill, enough
> to fill every free slot and one more, and compares their places by order, set or number as above.
> Each arm checks BMesh against a model of this section first. The `grid_fill_slots_…` arms cover
> equal spans, one and several added vertices, a side and a rail that grow on one corner and on two,
> a wire and a parallel edge that are both merged, parallel wires that can become one, a rail
> through a side vertex with one added, and slots that are free before the call. Scenes with several collapses are built five times, or twice if
> slots are free before the call. BMesh freed in
> different orders, left different sets and, with the parallel wires, different numbers of free
> edges. `grid_fill_corner_data_search` and `grid_fill_rail_search` compare the same on random
> meshes.

---

## 4. Grid addressing and winding

### 4.1 Placing the perimeter into the lattice

With the four sides and corner correspondence fixed (§3.3), the perimeter
vertices are written into the `cols × rows` lattice directly:

- Side A in order → `grid[x][0]` for `x in 0..cols`.
- Side B in order → `grid[x][rows-1]` for `x in 0..cols`.
- `rail_left` in order → `grid[0][y]` for `y in 0..rows`.
- `rail_right` in order → `grid[cols-1][y]` for `y in 0..rows`.

The four corners are written by more than one of these, which is consistent
because §3.3 pinned them to the same vertices. After this pass the entire
perimeter ring of the lattice is populated and only the interior remains empty.

### 4.2 Winding: the base order and the boundary vote

Every quad is built in one of two corner orders (§7). The **base order** runs
counter-clockwise in lattice coordinates, with `x` increasing to the right and `y`
increasing upward as drawn in §2:

```
   grid[x][y+1] <---- grid[x+1][y+1]        base order, one cell:
        |                  ^                  grid[x+1][y]
        v                  |                  grid[x+1][y+1]
   grid[x][y]   ----> grid[x+1][y]            grid[x][y+1]
                                              grid[x][y]
```

Around the lattice perimeter, base-order quads therefore run along side A in its
own order (`+x`), up `rail_right` in its own order (`+y`), along side B against its
order (`−x`), and down `rail_left` against its order (`−y`). The **flipped order**
is the same four corners reversed (§7).

The operator chooses between them by a vote over the perimeter edges that
already border a face:

1. Walk each of the four members in its stored order: side A and side B from
   `x = 0`, `rail_left` and `rail_right` from `y = 0`. The vote runs after §3.4
   Phase 1, so a member expanded with scaffolds is walked with its scaffolds in
   place, and each piece of a split edge votes on its own.
2. For each consecutive vertex pair, look up the edge between them. Skip it unless
   it is a **boundary edge**, one with exactly one face. Wire edges and edges with
   two or more faces cast no vote.
3. Compare the direction the edge's one existing face runs it with the direction
   the base-order quad of the adjacent cell will run it. If the two run opposite
   ways (the new quad would be coherent with the neighbour), add `+1`. If they run
   the same way, add `−1`.
4. Build every quad in the flipped order if and only if the tally is strictly
   negative. A tally of zero, and any positive tally, keeps the base order.

Step 3 restated against each member's stored order:

| Member | Base quad runs it | Neighbour runs it along the member's order | Neighbour runs it against the member's order |
|---|---|---|---|
| side A (`y = 0`) | along | `−1` | `+1` |
| side B (`y = rows−1`) | against | `+1` | `−1` |
| `rail_left` (`x = 0`) | against | `+1` | `−1` |
| `rail_right` (`x = cols−1`) | along | `−1` | `+1` |

**Free wire frame.** No perimeter edge has a face, so the tally is zero and every
quad is built in the base order. The resulting winding is a fixed function of the
§3.4a discovery labelling. Lattice `+x` runs from `a_first` to `a_last` and `+y`
runs from side A toward side B, so the choice of `a_first` alone decides which way
the quads face. On the flat `2×2` frame with corners `a_first`, `a_last`, `b_last`,
`b_first`, the one quad is `(a_last, b_last, b_first, a_first)`. An implementation
that builds a free frame in the flipped order produces every face reversed and does
not match BMesh.

**Rim of an existing surface.** When the members are the open rim of a coherently
wound surface, every voting edge agrees and the tally is non-zero. The chosen order
winds the new quads coherently with the surface. A mixed rim follows the majority
(step 4).

The vote is the same coherence idea the rest of the fill family uses
([`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §4, [`EDGELOOP_FILL.md`](EDGELOOP_FILL.md)
§5).

> **Test status.** Winding is compared exactly in every grid-fill A/B arm. The
> free-frame arms over `Fixture::rect_wire_ring`, the span-equalisation fixtures and
> `Fixture::antiparallel_wire_ring` pin the base order at a zero tally.
> `grid_fill_rim_of_surface_fills_with_coherent_winding` fills a clean `2×2`-cell
> hole in a one-cell-thick frame of coherently wound quads
> (`Fixture::grid_4x4_center_hole_2x2`). All eight perimeter edges border a frame
> face and each votes `+1`, so the tally is positive and the base order is kept.
> In `op_grid_fill_corner_data.rs`,
> `grid_fill_winding_vote_below_zero_flips_the_order` has ten votes of `−1`, and
> `grid_fill_winding_vote_of_zero_keeps_the_order` has three of each. A test of the
> flipped order has to make the lowest side edge before the face on it, and the other
> way from it. An edge that its face makes is stored the way the face runs it, so
> reversing the faces also turns the lattice, and the tally stays positive
> (`grid_fill_winding_vote_with_edges_made_by_their_faces`).

---

## 5. Creating the interior vertices (default interpolation)

The interior lattice vertices `grid[x][y]` (with `0 < x < cols-1`,
`0 < y < rows-1`) are created row by row: `y` is the outer loop and `x` the inner one.
On a 4 by 4 lattice the order is `grid[1][1]`, `grid[2][1]`, `grid[1][2]`,
`grid[2][2]`. The faces go column by column instead (§7.1). This is the only fill in
the family that adds vertices. Their *positions* are interpolated from the boundary so the grid drapes
smoothly between the two side loops.

The default (`use_interp_simple = false`) method follows the **shape** of the two
opposing side loops rather than just blending corner positions. It is a precise,
reproducible construction — spelled out below at implementable depth — built from
two pieces: a **row frame** (a triangle that captures a row's position and the
direction the surface advances through it) and a **frame-to-frame transform** (an
affine map carrying a point from one row frame into another). An interior vertex
is placed by carrying the bottom side's column profile and the top side's column
profile inward, each through these frames, into the current row, then blending the
two by the row's fractional height.

#### 5.1 The row frame

Every grid row spans from its **left-rail** vertex `L` to its **right-rail** vertex
`R`. Its frame is a triangle whose base is the segment `L → R` and whose apex sits
**along the averaged direction in which the two rails advance from one row to the
next** (the direction the lattice progresses — *not* perpendicular to the base), at
a distance from the base midpoint equal to the base length:

```
fn row_frame(L, R, progression: Vec3) -> [Vec3; 3] {
    let apex = midpoint(L, R) + progression * (R - L).length();
    [L, R, apex]                       // [base_start, base_end, apex]
}
```

The unit `progression` vector is what makes the interior *follow* the boundary
shape rather than lie flat. It is the averaged direction in which the two rails
step from this row toward the neighbouring row(s):

- **Bottom row** (only a forward neighbour, the row at `y = 1`):
  `progression = unit( unit(L₁ − L₀) + unit(R₁ − R₀) )`.
- **Top row** (only a backward neighbour, the row at `y = rows−2`): take the same
  averaged step toward that neighbour and **negate** it, so the apex points to the
  same side as the bottom row's:
  `progression = −unit( unit(L_{rows−2} − L_{rows−1}) + unit(R_{rows−2} − R_{rows−1}) )`.
- **Interior row `y`** (both neighbours present): average a forward and a backward
  estimate, then re-normalise —
  `f = unit( unit(L_{y+1} − L_y) + unit(R_{y+1} − R_y) )`,
  `b = unit( unit(L_y − L_{y−1}) + unit(R_y − R_{y−1}) )`,
  `progression = unit(f + b)`.

Three frames are built per fill: `frame_bottom` from row `0`, `frame_top` from row
`rows−1` (negated), and one `frame_row(y)` for each interior row.

#### 5.2 The frame-to-frame transform

The map `transform(p, src_frame → tar_frame)` carries a point `p` (expressed
relative to `src_frame`) into the corresponding position relative to `tar_frame`.
It splits `p` into an in-plane part (handled by triangle barycentric coordinates)
and an out-of-plane height (carried across and rescaled):

```
fn transform(p, src: [Vec3; 3], tar: [Vec3; 3]) -> Vec3 {
    let n_src = unit_normal(src);          // src triangle's unit normal
    let n_tar = unit_normal(tar);          // tar triangle's unit normal

    // Project p and the source triangle into an orthonormal frame whose
    // z axis is n_src: (x, y) lie in the source plane, z is signed height.
    let (e1, e2) = any_orthonormal_complement(n_src);
    let proj = |q| -> Vec3 { (q·e1, q·e2, q·n_src) };
    let p2   = proj(p);
    let s    = [proj(src[0]), proj(src[1]), proj(src[2])];

    // Affine (un-clamped) barycentric weights of p2 within the projected
    // source triangle, using only the in-plane (x, y) components. The three
    // weights sum to 1 but may fall outside [0, 1] — this is an affine map,
    // so a column vertex outside the triangle extrapolates linearly.
    let w = barycentric_2d(p2.xy, s[0].xy, s[1].xy, s[2].xy);

    // In-plane image: the same weights applied to the *target* triangle's
    // actual 3D corners.
    let in_plane = w[0]*tar[0] + w[1]*tar[1] + w[2]*tar[2];

    // Out-of-plane: carry p's signed height above the source plane across,
    // scaled by the linear size ratio of the two triangles.
    let height = p2.z - s[0].z;
    let scale  = sqrt(area_3d(tar)) / sqrt(area_2d(s.map(|q| q.xy)));
    in_plane + n_tar * (height * scale)
}
```

`area_3d` is the ordinary triangle area in space; `area_2d` is the area of the
projected source triangle in its own plane. Their square roots give a *linear*
scale factor, so the perpendicular height is stretched in proportion to how much
the triangle grew or shrank between source and target.

The result does **not** depend on which way `unit_normal` points, as long as the
*same* convention is used for `n_src` and `n_tar`: flipping both flips `height`'s
sign and `n_tar`'s direction together, leaving their product unchanged, and the
in-plane barycentric weights are invariant under the reflection it induces. So any
consistent triangle-normal rule over the fixed `[L, R, apex]` vertex order
reproduces BMesh.

#### 5.3 Placing an interior vertex

For each interior `grid[x][y]` (`0 < x < cols−1`, `0 < y < rows−1`):

```
let co_a = transform(grid[x][0],        frame_bottom, frame_row(y));  // bottom profile
let co_b = transform(grid[x][rows-1],   frame_top,    frame_row(y));  // top profile
grid[x][y] = lerp(co_a, co_b, y / (rows - 1));
```

That is: the bottom-side vertex in column `x` is mapped, through the bottom frame
into row `y`'s frame, to where that column's profile *would* sit in this row; the
top-side vertex in the same column is mapped the same way through the top frame;
and the two are blended by the row's fractional height. Curved boundaries produce
a curved interior, not a flat bilinear sheet.

> **Worked check (saddle 3×3).** On `rect_wire_ring(3, 3, 0.6)` the four edge
> midpoints are lifted to `z = 0.6` and the four corners sit at `z = 0`. The lone
> interior vertex `grid[1][1]` lands at approximately `(1.0, 1.0, 1.115)` — the
> apex pulls it well above the `z = 0.6` plane of the four side midpoints because
> the progression frames bow the surface outward. This is the value a faithful
> implementation must reproduce (BMesh: `z ≈ 1.115`), and it is distinct from the
> simple-mode result of §6 (`z = 0.6`), which is what makes the saddle frame a
> valid discriminator for the `use_interp_simple` axis (§9).

Interior **vertex attributes** (custom-data on the vertex domain — vertex
colours, shape-key-adjacent vertex layers, and the like), when present, are
interpolated by the **four-boundary reciprocal-distance weights of §6.1** — the
same weights the `use_interp_simple` position blend uses. Concretely, an interior
`grid[x][y]`'s attributes are the weighted blend

```
w = grid_weights(u, v);   // the §6.1 reciprocal-distance partition of unity
grid[x][y].attrs =   w.bottom * grid[x][0].attrs        // bottom boundary vert
                   + w.left   * grid[0][y].attrs        // left boundary vert
                   + w.top    * grid[x][rows-1].attrs   // top boundary vert
                   + w.right  * grid[cols-1][y].attrs;  // right boundary vert
```

with `u = x/(cols−1)`, `v = y/(rows−1)` exactly as in §6.1. The four sources are
the boundary vertices sharing this interior vertex's column (`grid[x][0]`,
`grid[x][rows-1]`) and row (`grid[0][y]`, `grid[cols-1][y]`).

**This weighting is independent of `use_interp_simple`.** The flag chooses how the
interior *position* is placed (§5 transform blend when clear, §6.1 reciprocal
blend when set), but the interior *vertex-CD* blend **always** uses the §6.1
reciprocal-distance weights — even in the default mode where the position came
from the §5 transform construction. Position and vertex-CD therefore share one
weighting only in simple mode; in default mode the position follows §5 while the
vertex-CD still follows §6.1. A faithful implementation must not reuse a
linear "side-weighting" of the form `(½(1−v), ½v, ½(1−u), ½u)` here: that
matches the reciprocal-distance form only at a *centered* interior vertex
(`u = v = ½`, where both collapse to `¼` each) and diverges for any off-center
interior vertex (see the §6.1 off-center worked check — e.g. at `u = ⅓, v = ½`
the reciprocal-distance bottom weight is `2/8.5 ≈ 0.235` while the linear form
gives `¼`).

A new vertex starts with no flags, and a vertex layer whose type does not blend keeps
its default. The new edges take nothing from their neighbours: they have no seam, are
not sharp or hidden, and every edge layer has its default ([`../BMESH.md`](../BMESH.md)
§13), which is white in a colour layer. §7 covers the corners and faces.

The operator selects no new element itself. An outermost run then does the selection
flush ([`../BMESH.md`](../BMESH.md) §6). In vertex select mode it can select new edges
and faces, and in edge select mode new faces. This follows from the flush rule and the
operator's `SELECT_FLUSH` flag. The grid-fill arms set no select mode, so none of them
shows it.

---

## 6. The `use_interp_simple` interpolation

When `use_interp_simple` is set, interior-vertex *positions* are computed by a
**convex bilinear weighting** of the four boundary sides instead of the
transform-based blend of §5. Each interior `grid[x][y]` is a weighted sum of the
four boundary vertices that share its column or row — `grid[x][0]` (bottom),
`grid[0][y]` (left), `grid[x][rows-1]` (top), and `grid[cols-1][y]` (right). The
weights are a **partition of unity**: all four are strictly positive and **sum to
one**, so the interior vertex is a true convex blend of the four boundary points
(it never lands outside their convex hull, and a flat boundary stays flat).

#### 6.1 The exact weights

Let the interior vertex's normalised lattice position be

```
u = x / (cols - 1)      // 0 < u < 1, fractional column
v = y / (rows - 1)      // 0 < v < 1, fractional row
```

Form four **unnormalised** weights, one per boundary side, each the reciprocal of
the lattice distance to that side, then divide through by their sum:

```
let w_bottom = 1.0 / v;          // grid[x][0]
let w_left   = 1.0 / u;          // grid[0][y]
let w_top    = 1.0 / (1.0 - v);  // grid[x][rows-1]
let w_right  = 1.0 / (1.0 - u);  // grid[cols-1][y]

let s = w_bottom + w_left + w_top + w_right;
// normalise so the four weights sum to exactly 1
let (w_bottom, w_left, w_top, w_right) = (w_bottom/s, w_left/s, w_top/s, w_right/s);

grid[x][y] =   w_bottom * grid[x][0]
             + w_left   * grid[0][y]
             + w_top    * grid[x][rows-1]
             + w_right  * grid[cols-1][y];
```

A side's weight grows as the vertex approaches it (small `v` ⇒ large
`w_bottom`), which is what makes the blend track the boundary smoothly. Because
each term is positive and the four are normalised, the result is the convex
combination promised above.

**These same four weights also drive the interior vertex-CD blend (§5.3), in
*both* interpolation modes.** They serve two roles: (1) the interior *position*
blend, but only when `use_interp_simple` is set — in the default mode the
position comes from the §5 transform construction instead; and (2) the interior
*vertex custom-data* blend (§5.3), **unconditionally** — vertex-CD is weighted by
this reciprocal-distance partition of unity regardless of `use_interp_simple`.
The single weight formula above is therefore the source of truth for both the
simple-mode interior position and *all* interior vertex-CD; only the default-mode
interior position departs from it (to §5). A new corner in a cell that draws from
both sides and rails uses them too (§7.2).

> **Geometric origin (optional reading).** These are the mean-value (generalised
> barycentric) coordinates of the point `(u, v)` inside the diamond quad with
> corners `(u, 0)`, `(0, v)`, `(u, 1)`, `(1, v)`. From `(u, v)` those four corners
> lie in the four axis directions (down, left, up, right), so the mean-value
> half-tangent terms all collapse to one and the coordinates reduce exactly to the
> reciprocal-distance form above — no separate quad-barycentric solve is needed to
> reproduce BMesh.

> **Worked check (saddle 3×3).** On `rect_wire_ring(3, 3, 0.6)` the lone interior
> vertex sits at `u = v = 0.5`, so all four unnormalised weights equal `2` and
> normalise to `0.25` each. The four contributing boundary midpoints all sit at
> `z = 0.6`, so `grid[1][1].z = 0.25·(0.6 + 0.6 + 0.6 + 0.6) = 0.6`, landing the
> vertex at `(1.0, 1.0, 0.6)`. BMesh produces exactly `z = 0.6` here. Contrast the
> §5 default mode, which lifts the same vertex to `z ≈ 1.115`; the gap is what
> the §9 `use_interp_simple` discriminator pins. A non-normalised reading of these
> weights (e.g. taking `(1−v, v, 1−u, u) = (0.5, 0.5, 0.5, 0.5)`, which sum to
> `2`, not `1`) would instead place it at `z = 1.2`, doubling the height — a
> classic partition-of-unity bug this worked value guards against.

> **Worked check (off-center, 4×3).** The symmetric saddle above exercises only the
> *centered* vertex `u = v = 0.5`, where all four weights collapse to `0.25` and any
> normalised symmetric blend reproduces the result — so it pins partition-of-unity
> but **not** the asymmetric off-diagonal (`u ≠ v`) behaviour of the reciprocal-
> distance form. To pin that, use a frame with an **off-center** interior vertex. On
> `rect_wire_ring(4, 3, 0.6)` the interior vertex `grid[1][1]` sits at `u = 1/3`,
> `v = 1/2`, so the unnormalised weights are
> `w = (1/v, 1/u, 1/(1−v), 1/(1−u)) = (2, 3, 2, 1.5)` (bottom, left, top, right),
> summing to `8.5` — normalised `(2, 3, 2, 1.5)/8.5`. Its four contributing boundary
> verts are `grid[1][0] = (1, 0, 0.6)`, `grid[0][1] = (0, 1, 0.6)`,
> `grid[1][2] = (1, 2, 0.6)`, and `grid[3][1] = (3, 1, 0.6)`. Applying the weights:
> `x = (2·1 + 3·0 + 2·1 + 1.5·3)/8.5 = 1.0`,
> `y = (2·0 + 3·1 + 2·2 + 1.5·1)/8.5 = 1.0`, and `z = 0.6` (all four contributors
> share `z = 0.6`), landing the vertex at `(1.0, 1.0, 0.6)`. The asymmetry is
> load-bearing in **`x`**: a naive *uniform* `0.25`-each weighting — exactly the
> symmetric bug the centered saddle cannot catch — would place it at
> `x = (1 + 0 + 1 + 3)/4 = 1.25`, shoving the vertex toward the far right rail
> instead of leaving it above its own column at `x = 1`. The mirror vertex
> `grid[2][1]` (`u = 2/3`) carries the mirrored weights `(2, 1.5, 2, 3)/8.5` and
> lands at `(2.0, 1.0, 0.6)`. These off-center positions pin the reciprocal-distance
> form distinctly from any symmetric blend.

On a **flat, regularly spaced** frame the two methods place interior vertices at
the same points, so `use_interp_simple` is observable only on a frame where the
boundary is non-planar or non-uniform: there the convex bilinear blend and the
shape-following transform diverge. This is the parameter's discriminating
condition — a parity test must use a warped/irregular frame to make the two modes
differ (§9).

`use_interp_simple` changes only interior-vertex coordinates. It never changes the
lattice topology, the perimeter, the quad count, or the winding.

---

## 7. Building the faces and their data

### 7.1 Order and corners

With the full `cols × rows` lattice populated, the operator builds one quad per
cell, visiting cells column by column (`x` outer, `y` inner) for `x in 0..cols-1`,
`y in 0..rows-1`. The §4.2 vote picks one corner order for the whole grid:

```
base order    (tally >= 0):  grid[x+1][y], grid[x+1][y+1], grid[x][y+1], grid[x][y]
flipped order (tally <  0):  grid[x][y],   grid[x][y+1],   grid[x+1][y+1], grid[x+1][y]
```

The flipped order is the base order reversed. Each face starts at the first corner
listed. Existing perimeter edges are reused. §3.4b gives the order in which the other
edges are made, and what the collapse does to these corners.

`faces.out` has the new faces: one per cell, less those that the collapse leaves with
two corners (§3.4). They are in the order in which they are stored. If no face slot was free
before the call, this is the order in which they were made. Otherwise the first cells take the
free slots, the one freed last first, and the order can differ (§3.4d).

A cell gets a new face even if a face with the same corners exists. The existing face is
unchanged and is not in `faces.out`. This also holds for a triangle that the collapse
leaves on the corners of an existing triangle. The existing face still counts as a
bordering face: it can vote (§4.2), and the new face can take its corner data (§7.2) and
face data (§7.3) from it. An edge that the search uses for a rail can have one face at most (§3.2). If the existing
face is on a rail edge, that edge can have no face outside the frame.

### 7.2 Corner data

This pass runs only if the mesh has at least one corner layer whose type blends
([`BMESH.md`](../BMESH.md) §10.1.4): a UV or other float vector, a float or byte colour,
a float, a 32-bit integer, a boolean or a quaternion. The layer's name and role do not
matter. Strings, 8-bit integers, integer vectors and 4×4 matrices do not count. Without
a layer that blends, §7.2 and the copy in §7.3 do nothing.

**What each piece of the border gives.** Do this after the members have grown (§3.4)
and before building any face. For each pair of neighbouring slots on a member, look at
the edge between them:

- If the edge has a face, take the loop at its radial entry
  ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2). That loop's face has
  one corner at each end of the edge. Keep both, by slot: `low` at the lower slot and
  `high` at the higher one. Which way the face is wound does not matter.
- If the edge has no face, the piece has nothing of its own.

A scaffold has the corner values of the vertex it is on. So for a piece of a split
edge, `low` and `high` are the two slots' own vertices in the one bordering face, and
on a piece that collapses they are equal.

Then compare each piece with the one opposite: side A with side B at the same `x`, the
left rail with the right rail at the same `y`. If only one of them has corners, the
other takes them **with the ends exchanged**: its `low` is the first one's `high`, and
its `high` is the first one's `low`. Now both have corners or neither has.

**Member edges with several faces.** A side is the input, so its edges can have any number
of faces. The edge that the search used for a rail has one at most (§3.2), but the lookup
can find a parallel edge with more (§3.3). The rule below is the same for sides and rails.
The radial entry decides which face gives the corners. Each split of an edge moves the
entry of both pieces back by one in the radial cycle
([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1). So a piece that came out
of `k` splits uses the face `k` steps back from the edge's entry:

```
face_of_piece = radial[(entry + n - k % n) % n]    // radial in forward order, n faces
```

With two faces on the edge, a piece that came out of an odd number of splits uses the
other face. The pieces of one edge can have different counts. When a side of 2 grows to
5, its four pieces came out of 1, 3, 3 and 2 splits, in slot order.

**Which corners a cell blends.** Take the corner of cell `(x, y)` at `grid[x+i][y+j]`,
where `i` and `j` are 0 or 1. An end `0` of a piece is `low` and `1` is `high`.

| Cell has corners from | Sources | Weights |
|---|---|---|
| its sides and its rails | `A[x][i]`, `left[y][j]`, `B[x][i]`, `right[y][j]` | §6.1's four, at lattice position `(x+i, y+j)` |
| its sides only | `A[x][i]`, `B[x][i]` | `1 − t` and `t`, with `t = (y+j)/(rows−1)` |
| its rails only | `left[y][j]`, `right[y][j]` | `1 − t` and `t`, with `t = (x+i)/(cols−1)` |
| neither | none | nothing is written |

Each cell decides for itself. On a border that only partly has faces, neighbouring cells
can fall in different rows of the table.

On the border of the lattice, a distance in §6.1 is zero. Give the whole weight to that
side. At a lattice corner two distances are zero, and the first in the order bottom,
left, top, right wins. So `grid[0][0]` and `grid[cols-1][0]` take side A's corner,
`grid[0][rows-1]` takes the left rail's, and `grid[cols-1][rows-1]` takes side B's.

The blend goes through the per-layer rules of BMESH.md §10.1.4, with the sources in the
order of the table. `use_interp_simple` does not change it. Neither does the §4.2 vote:
the flipped order changes the order of a face's corners, not the value at a lattice
position.

A corner that nothing is written to keeps the default of a new corner
([`BMESH.md`](../BMESH.md) §13). That is white with full alpha in a byte or float colour
layer, the identity in a quaternion layer, false in a boolean layer, and zero in the
other types that blend. Layers whose type does not blend keep their default on every new
corner.

The corners of the bordering faces are unchanged at the end, including those on a
member that grew.

> **Worked check (one side only).** A 4 by 3 frame has faces on side A alone. The
> rails are wire, so every cell draws from its sides. `B[x]` is `A[x]` exchanged. In
> cell `(0, 0)` the corner at `grid[0][0]` has `t = 0` and takes `A[0].low`. The corner
> at `grid[0][1]` has `t = ½` and takes half of `A[0].low` and half of `A[0].high`. In
> cell `(0, 1)`, the corner at `grid[0][2]` has `t = 1` and takes `A[0].high`, which
> comes from the vertex `grid[1][0]`.

> **Worked check (a triangle).** Side A has 4 vertices and side B has 3, grown to 4 as
> `[b0, b1, b1, b2]`. All four members have faces. In the base order the cell
> `(1, rows−2)` runs its top edge from `grid[2][rows-1]` to `grid[1][rows-1]`. Both are
> on `b1`, and the corner at `grid[2][rows-1]` goes. The triangle's corner at `b1` keeps
> the value worked out for `grid[1][rows-1]`. In the flipped order it keeps the value for
> `grid[2][rows-1]`. Here the two are equal, since both take side B's corner on a piece
> that collapses. They differ if no face is on side B and side A gives the corners.

### 7.3 Face data

A new face whose cell has corners from a side or a rail also copies the data of one
bordering face: every face layer, blending or not, and every flag except selection
(the flush of §5.3 can still select the face). A new face beside a hidden one is hidden.
The face is the one that gave the piece its corners in §7.2, and the first of these that
has one:

1. side A at `x`;
2. side B at `x`;
3. the left rail at `y`;
4. the right rail at `y`.

Any other new face starts with default layers and no flags. A colour layer is then white.

After the copy, every new face gets the material `mat_nr`, also when that is 0. Then
`use_smooth` sets the smooth flag. It never clears it, so with `use_smooth` off a new
face beside a smooth one is smooth.

The copy depends on a corner layer, not on a face layer. On a mesh whose corner layers
are all of types that do not blend, or that has none, new faces take no layers or flags
from their neighbours.

> **Test status.** `op_grid_fill_corner_data.rs` has the arms for §7.2 and §7.3. It also
> has a model of §3.4, §3.4b, §4.2 and §7 written from this guide, and every frame
> compares BMesh with that model first. `grid_fill_corner_data_search` does the same on
> 800 random frames. The positions of the new vertices are compared with BMesh, not with
> the model. Most arms use UV, byte-colour and float layers. The
> `grid_fill_corner_data_with_only_…` arms and half of the search's frames have a float
> colour, a 32-bit integer, a boolean or a float vector as the only corner layer. They
> check that it starts the pass, its blend and its default. An integer may be one off
> where its sum is within 0.001 of a half, since the order of the arithmetic decides it.
> A byte colour may be one step off in any channel, for the same reason. The quaternion,
> and the types that do not start the pass other than strings and 8-bit integers, are
> from reading.
>
> The `grid_fill_makes_a_second_…` arms cover the existing face of §7.1: a lone quad, one
> cell of several, and a triangle left by the collapse.
> `grid_fill_new_edges_and_faces_start_white_in_a_colour_layer` covers edge and face
> colour layers.

---

## 8. Edge cases

- **Single closed loop fed to the BMOP.** Discovered as one loop, so the
  two-open-loops gate rejects it (§3.1). The editor's single-loop convenience is
  the external prepare/halving pass of §1.2, not this operator.
- **Wrong loop count.** Zero, one, or three-plus loops left after discovery → reject; the
  operator needs exactly two opposing sides.
- **Input that branches.** Not rejected as such. A walk that comes to a branch is discarded with
  the edges it crossed, and the call goes on if two open loops are left (§3.1).
- **Sides that share an end.** Nothing is made, but hidden side edges become visible and the
  order of the edges round some vertices can change (§3.2).
- **Parallel input edges.** A walk that comes to them finds a branch, and one that starts with
  one of them leaves the other out (§3.1).
- **A loop that is left is closed.** Rejected — a closed side has no endpoints
  for rails (§3.1).
- **Two parallel loops with no connecting edges.** Rail discovery finds no
  wire/boundary path → reject ("not connected"). The two loops alone do not
  define a grid; the rails must exist in the mesh.
- **Hidden elements.** A hidden edge is never part of a rail. The search goes round it if
  it can, and otherwise the call is rejected. Hidden vertices and faces are not looked at,
  and a hidden side edge becomes visible (§3.2).
- **Several shortest routes for a rail.** The order of the edges at both corners decides
  (§3.2).
- **An edge parallel to one of a member.** See §3.2 and §3.3 for which one is used, and
  §3.4b for the one that remains on a member that grows.
- **A rail through an inner vertex of a side.** Not rejected (§3.3).
- **Overlapping rails.** The two discovered rails share geometry, so they don't
  bound a clean rectangle → reject (§3.3).
- **Mismatched side (or rail) lengths.** Not an error and not a pure quad grid:
  the shorter member is expanded with temporary scaffold vertices (§3.4) so the
  lattice is rectangular, the quads are built, and the scaffold vertices collapse
  back out after the fill — degenerating the cells that lose a corner into
  **triangles**. The result is a fan-like patch of quads plus exactly `|Δ|`
  triangles spanning the frame, with the perimeter returned to its original vertex
  count and positions (§3.4b). Only the triangle count `|Δ|` is general; the
  quad count depends on the opposite axis. In the **minimal** case (the opposite
  axis is a single edge, §3.4) the patch over the mismatched pair is `min−1` quads
  plus `|Δ|` triangles. When the opposite axis is longer than a single edge a
  genuine interior survives, so interior cells stay quads and the quad count is
  `(cols−1)(rows−1) − |Δ|`, which exceeds `min−1`. The two opposing sides (and the
  two rails) need not have equal vertex counts.
- **Minimal `2×2` grid.** Two single-edge sides plus two single-edge rails fill to
  exactly **one** quad, with no interior vertex created — the degenerate but valid
  base case.
- **Free wire frame.** No perimeter edge has a face, the §4.2 tally is zero, and
  every quad is built in the base order.
- **Rim of an existing surface.** Some side/rail edge already borders a face, so
  the §4.2 winding vote fires and the grid is wound coherently with the
  surrounding surface, patching the gap with consistent normals.
- **Both sides and both rails unequal.** Each pair adds its own triangles. If a side
  and a rail both have a scaffold on the same corner, the cell there has no face, so
  there is one face less and two triangles less than the two pairs add up to.
- **Border with faces on some edges only.** Each cell takes its corner and face data
  from what its own column and row have (§7.2). A cell with nothing in either has
  default values.
- **Non-planar boundary.** Grid-fill has no projection plane and does not require
  planarity: it drapes the interior between the side loops by interpolation
  (§5/§6) regardless of how non-planar the boundary is. The result is a
  topologically valid, geometrically curved grid; `NORMALS_CALC` computes
  representative normals.

---

## 9. Equivalence and testing

Grid-fill's output **topology** is fully determined by the input (the quad
lattice over the resolved four sides), so it is far more directly comparable than
triangle-fill's non-unique triangulation. Two axes need care:

- **Topology is exactly comparable.** The perimeter is the input loops plus rails;
  the interior is a fixed `(cols−2) × (rows−2)` lattice of new vertices and a
  fixed `(cols−1) × (rows−1)` array of quads. Vertex *count*, edge *count*, face
  *count*, and the incidence structure are all determinate. This is captured by
  ordinary canonical-form equivalence
  ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)), subject to the two caveats
  below.
- **Interior vertex positions are comparable within tolerance only.** Both
  interpolation modes are exactly specified — the default transform blend in
  §5.1–5.3, the convex bilinear blend in §6.1 — so a faithful implementation lands
  interior vertices at the *same* coordinates as BMesh; the only slack is
  float-rounding (BMesh computes in `f32` and may sum in a different order), so the
  comparison is *within float tolerance*, not bit-for-bit. A position-quantising
  canonical form handles this. The `use_interp_simple` axis is pinned by running on
  a warped frame where the two modes place interior vertices at provably different
  points (§5/§6 worked checks: the saddle 3×3 interior vert is `z ≈ 1.115` default
  vs `z = 0.6` simple), so a mode mix-up is caught. The saddle 3×3 alone is **not
  sufficient** for the simple mode, however: its lone interior vertex is *centered*
  (`u = v = 0.5`), where the §6.1 weights are all `0.25` and the §5 frames are
  symmetric, so it pins only mode-distinction and partition-of-unity — *any*
  normalised symmetric blend reproduces `z = 0.6` there, and a wrong-but-symmetric
  weighting slips through. The simple-mode test must therefore **also** run on a
  frame with an **off-center** interior vertex (≥ 4 verts along one axis, e.g.
  `rect_wire_ring(4, 3, …)`, whose interior vert `grid[1][1]` sits at
  `u = 1/3, v = 1/2` with asymmetric weights `(2, 3, 2, 1.5)/8.5` — §6 off-center
  worked check). There the correct reciprocal-distance form lands the vertex at
  `x = 1.0` (above its own column) while a uniform/symmetric weighting drifts it to
  `x = 1.25`, so the off-diagonal weighting bug the centered saddle would miss is
  caught.
- **Winding is exactly comparable.** On a free wire frame the tally is zero and
  every quad takes the base order, fixed by the §3.4a labelling. On the rim of a
  surface the vote winds the grid with the surface (§4.2). Compare winding in
  every arm, free frames included.

Strong cases to cover (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed):

- **Flat rectangular frame → quad grid** (the canonical case): fill a `cols × rows`
  wire ring; assert `(cols−1)(rows−1)` quads, `(cols−2)(rows−2)` new interior
  verts, the perimeter preserved, winding-sensitive isomorphism. Pin at a few
  shapes (`2×2` single quad, `3×3`, a non-square `4×3`) to guard addressing
  off-by-ones.
- **`mat_nr` / `use_smooth`**: assert that every new face has the requested material
  and, with `use_smooth` set, is smooth. Read both back per face, since the canonical
  form of topology and position does not have them. Include bordering faces that are
  smooth and have other materials, with `use_smooth` clear and with `mat_nr` 0 (§7.3).
- **Corner and face data**: give the bordering corners values with no pattern, so that a
  wrong source, weight or end shows. Cover faces on all four members, on each alone, on
  part of a side and on none, side edges with two faces, unequal spans, and both orders.
- **`faces.out`**: assert the slot lists exactly the new faces, triangles included, nothing else,
  in storage order. Free some face slots before the call, so that this is not the order in which
  they are made.
- **Storage slots**: make more elements after the fill and compare their places (§3.4d). Free some
  slots of each kind before the call, both fewer and more than the fill takes.
- **`use_interp_simple` on a warped frame**: pin interior-vertex positions for
  each mode (contrast pair) so the two interpolation paths are distinguished.
  Include an **off-center** frame (≥ 4 verts along one axis, e.g.
  `rect_wire_ring(4, 3, …)`) so the asymmetric reciprocal-distance weights are
  pinned, not just the centered partition-of-unity (§6 off-center worked check).
- **Rim-of-a-surface frame (winding-sensitive)**: fill between two open rims of an
  existing surface and assert the grid's winding agrees with the neighbours
  (§4.2).
- **Span equalisation (mismatched sides / rails)**: fill a frame whose two
  opposing sides (or two rails) differ in vertex count and assert the §3.4
  quad/triangle fan, the perimeter's vertex set unchanged (every scaffold vertex
  collapses away). Pin both axes: a 4-vs-3 side mismatch (`unequal_sided_wire_ring`)
  and a 2-vs-3 rail mismatch (`unequal_railed_wire_ring`). Both fixtures are
  **minimal** (single-edge opposite axis), so each lands the closed-form `min−1`
  quads + `|Δ|` triangles of §3.4; a non-minimal opposite axis would retain interior
  quads and exceed `min−1` (§8). Because the patch contains triangles, the
  comparison is the ordinary topology+position canonical form, winding included
  (§4.2). The **placement** of each triangle in the fan is itself
  a determinate invariant, not just the quad/triangle counts: the §3.4 collapse-corner
  rule fixes which cell degenerates (the origin-ward cell), so a vertically
  symmetric frame still has one correct answer. The rail mismatch is therefore
  pinned to the triangle landing on the **bottom (origin) cell** — `grid[0][0]`'s
  cell — not the top. A bottom-cell triangle and a top-cell triangle are different
  meshes under the canonical form. An implementation whose collapse target depends on enumeration
  order rather than the lattice origin fails here intermittently.
- **Input that branches**: three and four chains at a vertex, a ring with a tail, and parallel
  input edges, with each input edge stored first in turn and both ways round (§3.1). Include
  sides that share an end, with parallel wires there (§3.2).
- **Rejection cases**: two parallel loops with no rails (not connected), no input edge, one or
  three open loops, a closed loop alone or with an open one, overlapping rails — assert nothing is
  created (§3, §8). Compare the hidden flags and the edges round each vertex too, since
  the search changes both.
- **Rails**: hide a rail edge with and without a way round it, and hide everything but the
  rails. Give a rail two routes of two, three and four edges, with both orders of the edges
  at each corner.
- **The edges round each vertex**: read them from the first edge on, on equal and unequal
  spans, and off the frame too (§3.4c).

### Test status

The A/B arms for topology, positions and rejected inputs are in
`bmesh-compat-tests/tests/op_grid_fill.rs`. Those for corner data, face data, the
flipped order and the order in storage are in `op_grid_fill_corner_data.rs` (§3.4b,
§4.2, §7). Those for hidden elements, the choice of the rails, the edges round each vertex
and the faces round each edge are in `op_grid_fill_rails.rs` (§3.2, §3.4c). Those for the
choice of the two sides are in `op_grid_fill_branches.rs` (§3.1), and those for the slots that are
taken and freed in `op_grid_fill_slots.rs` (§3.4d). Each arm in the
first file drives
BMesh's `grid_fill` through the `bms_grid_fill` / `bms_grid_fill_out` FFI shims as
the oracle and `LoopMesh::grid_fill` as the candidate, and asserts the two
canonical forms match with winding compared, free frames included (§4.2). The core
fixture is
`Fixture::rect_wire_ring(cols, rows, warp)` (a rectangular wire ring whose two
horizontal sides are the input loops and whose vertical sides are the discovered
rails; `warp` saddles the boundary to exercise `use_interp_simple`).

The span-equalisation tests (§3.4) use the dedicated
`Fixture::unequal_sided_wire_ring(bottom_cols, top_cols)` (unequal opposing sides)
and `Fixture::unequal_railed_wire_ring(left_rows, right_rows)` (unequal rails).
`LoopMesh::grid_fill` now implements the §3.4 expand-collapse path — it fills
unequal sides/rails into the quad/triangle fan rather than rejecting them — so
these two are real cross-backend A/B arms (BMesh oracle vs `LoopMesh::grid_fill`),
not `STUB` self-tests. They pin the exact BMesh target topology (the quad/triangle
fan) the loopmesh side reproduces. (For the current pass/fail state of each arm,
consult the operator's matrix file rather than this guide.)
