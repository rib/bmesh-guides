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

The single most important classification fact — the one that resolves the
standing question in
[`../../bmesh-parity/FOLLOWUPS.md`](../../bmesh-parity/FOLLOWUPS.md) under
"Fill family ↔ CDT" — is that **grid-fill is a structured grid fill, not a
triangulation, and therefore does not consume the
[Constrained Delaunay triangulation prerequisite](../../bmesh-parity/prerequisites/constrained_delaunay.md).**
A grid of quads spanning a four-sided region needs no Delaunay test, no sweep,
and no circumcircle question; the operator computes a lattice of vertex positions
by interpolation and builds quads over it. See §1.1.

---

## 1. Parameters

At the operator (BMOP) level grid-fill takes one element buffer and three knobs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The edges that delimit the fill. Treated as an undirected set: the operator runs edge-loop discovery over them and requires the result to be **exactly two open edge loops** (§3). These are the two *opposing* sides of the grid; the other two sides (the **rails**) are discovered automatically from the surrounding mesh, not taken from this set. |
| `mat_nr` | int | `0` | The material index stamped onto every quad the operator creates (§7). |
| `use_smooth` | bool | `false` | When set, each created quad is flagged smooth-shaded; otherwise flat. A per-face attribute only — it does not change topology (§7). |
| `use_interp_simple` | bool | `false` | Selects how the **interior** grid vertices are positioned (§5). When clear (default), positions come from a transform-based blend of the two side loops that follows their shape. When set, positions come from a simple bilinear weighting of the four boundary sides. Only affects interior-vertex *coordinates*, never topology. |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `faces.out` | face set | Every **new** quad the operator created — `(cols−1) × (rows−1)` of them for a `cols × rows` vertex lattice (§7). |

There is **no `normal` parameter** (unlike triangle-fill): grid-fill never
projects onto a plane. Winding is settled from a vote over the four boundary
sides' radial data (§4.2), and the operator runs under the normals-recalc flag so
each new quad's normal vector is brought up to date as part of its commit pass.

The operator carries the `NORMALS_CALC` and `SELECT_FLUSH` type flags.

### 1.1 Grid-fill is a structured fill, not a triangulation — no CDT dependency

This is the load-bearing classification fact. Grid-fill produces a **regular
array of quads** whose interior vertices are computed by interpolation from the
boundary. It introduces no triangulation, no "any valid triangulation"
non-uniqueness (contrast [`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §1.1 / §9), and
no circumcircle or Delaunay question of any kind.

**Consequence for the CDT prerequisite.** The
[FOLLOWUPS "Fill family ↔ CDT"](../../bmesh-parity/FOLLOWUPS.md) breakdown listed
grid-fill among the fill operators to classify. That resolves to **no: grid-fill
does not consume the `CdtProvider`.** A loopmesh implementation needs an edge-loop
walk, a rail-discovery path search, an interior-vertex interpolation, and a quad
constructor; it must not reach for a triangulation library. The CDT remains
relevant only to fill operators whose contract is genuinely "Delaunay
triangulation of a constrained region," which this is not.

Grid-fill is also nearly **directly isomorphism-comparable** against BMesh: the
output topology (the quad lattice) is fully determined by the input, and the only
implementation-sensitive parts are interior-vertex *positions* (an interpolation
that two faithful implementations must agree on within tolerance) and the global
winding of the lattice (§4.2 / §9).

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
  cells; each becomes a quad face spanning its four corner vertices, stamped with
  `mat_nr` and optionally the smooth flag, wound consistently (§4.2).

The radial-cycle consequence: each interior lattice edge ends up with the two
quads flanking it on its radial cycle (manifold interior); each perimeter edge
gains exactly one quad. A perimeter edge that previously bordered no face (a free
wire frame) becomes a boundary edge of the grid; a perimeter edge that bordered
one face (the loops were the open rim of an existing surface) becomes manifold.

---

## 3. Resolving the input into the four sides

Three things must be established before any vertex is placed: the **two side
loops**, the **two rail loops**, and a consistent **corner correspondence**
between them. Each step has a rejection it can trigger; grid-fill is
all-or-nothing — any failure fills nothing and produces an empty `faces.out`.

### 3.1 The two opposing side loops, and the two-open-loops gate

The operator marks the input edges, then runs edge-loop discovery over the marked
set — the same "follow each loop vertex's two loop edges around the cycle" walk
that [`EDGELOOP_FILL.md`](EDGELOOP_FILL.md) §5 uses, except grid-fill expects the
loops to be **open** (paths with two distinct endpoints) rather than closed.

The result must be **exactly two** loops:

- **Not two loops → reject.** Zero, one, or three-plus discovered loops cannot
  define a pair of opposing grid sides. (This is also where a single closed loop
  lands when fed directly to the BMOP: it discovers as *one* loop, so the BMOP
  rejects it — the single-loop split is the external prepare pass of §1.2.)
- **Either loop closed → reject.** Both side loops must be open. A closed loop has
  no endpoints to attach rails to, so the rectangular-grid assumption breaks; the
  operator rejects rather than guessing.

Label the two open side loops **A** and **B**. Loop A's endpoints are
`a_first` and `a_last`; loop B's are `b_first` and `b_last`. The side length
`cols` is A's vertex count (B is reconciled to the same count in §3.4).

### 3.2 Discovering the rails

The two rails are the sides that connect A to B. They are **not** in the input
edge set — the operator finds them by searching the mesh for a path of
**wire-or-boundary** edges between A's and B's endpoints.

So that the search cannot wander back along the side loops themselves, the
operator first temporarily hides A's and B's edges (a transient state restored
immediately after the search), then asks for two connecting paths. A rail edge is
eligible when it is a wire edge or a boundary edge (an edge with at most one
face) and is not hidden.

If **no** connecting path is found, the loops are not joinable into a grid →
reject ("loops are not connected by wire/boundary edges"). A pure pair of
parallel open loops with nothing between them (e.g. two free wire chains with no
rails) fails exactly here.

### 3.3 Endpoint correspondence and the flip

The grid needs corner `grid[0][0]` (A's start, B's start, both rail starts) to be
unambiguous, so A's two endpoints must be matched to B's two endpoints
*consistently* with the rails that were found. The operator tries the natural
pairing first and falls back to the swapped pairing:

1. **Try `a_first → b_first` and `a_last → b_last`.** If both rail paths exist,
   the rails are `rail_left` (from `a_first` to `b_first`) and `rail_right` (from
   `a_last` to `b_last`); loop B keeps its orientation.
2. **Otherwise try `a_first → b_last` and `a_last → b_first`.** If both exist, the
   rails connect the *crossed* endpoints, and loop **B is reversed** so its
   vertex order runs the same way as A around the lattice.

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

A further sanity gate: if the two discovered rails **overlap** (share a vertex or
edge, so they don't bound a clean rectangle) → reject ("connecting edge loops
overlap").

### 3.4 Span equalisation

The lattice must be rectangular: the two opposing sides must have equal vertex
counts, and so must the two rails. When they differ, the operator **expands the
shorter side** to match the longer one — it inserts vertices by subdividing the
shorter loop's edges (splitting an edge introduces a vertex on it) until both
opposing sides have the same count. The same reconciliation is applied
independently to the rail pair.

These inserted vertices are *temporary scaffolding*: they let the grid be built
rectangular, but they are not wanted in the final mesh. After the fill is
complete, each such inserted vertex is removed by **collapsing** the edge it was
inserted on (merging it back into a neighbour), so the perimeter returns to its
original vertex set plus only the genuine interior lattice vertices. The net
effect is that two sides of unequal length still fill cleanly, with the extra
quads along the shorter side degenerating away as their scaffold vertices
collapse.

> For the simplest inputs — two opposing sides of equal length and two equal
> rails — span equalisation is a no-op and can be ignored. It only fires for
> mismatched side counts.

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

### 4.2 Winding: agreeing with existing boundary faces

A free wire frame has no inherent "front," but when a side or rail already
borders an existing face (the loops are the open rim of an existing surface), the
new quads should wind the same way as those neighbours so the patched surface has
coherent normals. Grid-fill settles this with a **majority vote**, the same
coherence rule as the rest of the fill family
([`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §4,
[`EDGELOOP_FILL.md`](EDGELOOP_FILL.md) §5):

- Walk each of the four boundary sides edge by edge. For each edge that is a
  **boundary edge** (already borders exactly one face), compare the direction the
  existing face traverses that edge against the direction the grid would traverse
  it, weighted by which side it lies on (the two opposing sides and the two rails
  contribute with opposite sign, because around a rectangle opposite sides run in
  opposite senses).
- Sum the votes. If the tally comes out negative, **flip** the build orientation
  of every quad so the whole grid agrees with the surrounding surface.

For a **free wire frame** (no side edge borders any face) every vote is zero, so
the tally is zero and the build orientation is the operator's default — i.e. the
winding is *not geometrically determined* in that case; it follows the lattice
build order. As with edgeloop-fill's free loops (§8), this means a free-frame A/B
comparison must be **orientation-tolerant**, while a rim-of-an-existing-surface
fill has a determinate winding that can be pinned orientation-sensitively.

---

## 5. Creating the interior vertices (default interpolation)

The interior lattice vertices `grid[x][y]` (with `0 < x < cols-1`,
`0 < y < rows-1`) are created — this is the only fill in the family that adds
vertices. Their *positions* are interpolated from the boundary so the grid drapes
smoothly between the two side loops.

The default (`use_interp_simple = false`) method follows the **shape** of the two
opposing side loops rather than just blending corner positions. Conceptually:

1. Build a local reference frame at the bottom side and at the top side from the
   side's own run direction and the direction across to the next row — a small
   "corner frame" that captures how each side is oriented in space.
2. For each interior row `y`, build the same kind of frame for that row's span
   between the two rails.
3. Map each interior column position from the bottom side's frame and from the
   top side's frame into the current row's frame (a per-triangle affine
   transform), then blend the two mapped positions by the row's fractional height
   `y / (rows−1)`.

The result is that an interior vertex is placed as if the bottom-side profile and
the top-side profile were each carried inward along the rails and met in the
middle — curved boundaries produce a curved interior, not a flat bilinear sheet.
The exact transform is an implementation detail; the contract a faithful
implementation must reproduce is "the default interior follows the side-loop
shapes, agreeing with BMesh within positional tolerance."

Interior **vertex attributes** (custom-data on the vertex domain), when present,
are interpolated by the same bilinear boundary weights described in §6 — i.e.
each interior vertex's attributes are a weighted blend of the four boundary
vertices in its row and column. The face/loop attribute interpolation for the new
quads is covered in §7.

---

## 6. The `use_interp_simple` interpolation

When `use_interp_simple` is set, interior-vertex *positions* are computed by a
**simple bilinear weighting** of the four boundary sides instead of the
transform-based blend of §5. Each interior `grid[x][y]` is a weighted sum of the
four boundary vertices that share its column or row — `grid[x][0]` (bottom),
`grid[0][y]` (left), `grid[x][rows-1]` (top), and `grid[cols-1][y]` (right) — with
weights derived from the normalised `(x, y)` lattice position.

On a **flat, regularly spaced** frame the two methods place interior vertices at
the same points, so `use_interp_simple` is observable only on a frame where the
boundary is non-planar or non-uniform: there the simple bilinear sheet and the
shape-following transform diverge. This is the parameter's discriminating
condition — a parity test must use a warped/irregular frame to make the two modes
differ (§9).

`use_interp_simple` changes only interior-vertex coordinates. It never changes the
lattice topology, the perimeter, the quad count, or the winding.

---

## 7. Building the quads, attributes, and `faces.out`

With the full `cols × rows` lattice populated, the operator builds one quad per
cell. For each cell `(x, y)` with `x in 0..cols-1`, `y in 0..rows-1`, it creates a
quad over the four corner vertices `grid[x][y]`, `grid[x][y+1]`,
`grid[x+1][y+1]`, `grid[x+1][y]`, taken in the order fixed by the §4.2 winding
(the corner order is reversed when the vote flipped the grid). Existing perimeter
edges are reused; interior lattice edges are created as needed, shared between the
two quads that flank them.

Each created quad is then:

- **stamped with `mat_nr`** (the material slot index), and
- **flagged smooth** when `use_smooth` is set (otherwise left flat), and
- **recorded in `faces.out`** — the slot collects exactly the `(cols−1) × (rows−1)`
  new quads and nothing else.

When the bordering geometry carries interpolatable **loop attributes** (UVs,
colours, …), the operator copies/interpolates them onto each new quad's corners
from the boundary loops along the matching row and column, so the filled grid
inherits a smooth attribute field rather than zeros. Like the vertex-attribute
blend (§5), this is a boundary-weighted interpolation; it is an attribute-fidelity
refinement and does not affect topology.

---

## 8. Edge cases

- **Single closed loop fed to the BMOP.** Discovered as one loop, so the
  two-open-loops gate rejects it (§3.1). The editor's single-loop convenience is
  the external prepare/halving pass of §1.2, not this operator.
- **Wrong loop count.** Zero, one, or three-plus discovered loops → reject; the
  operator needs exactly two opposing sides.
- **A discovered side loop is closed.** Rejected — a closed side has no endpoints
  for rails (§3.1).
- **Two parallel loops with no connecting edges.** Rail discovery finds no
  wire/boundary path → reject ("not connected"). The two loops alone do not
  define a grid; the rails must exist in the mesh.
- **Overlapping rails.** The two discovered rails share geometry, so they don't
  bound a clean rectangle → reject (§3.3).
- **Mismatched side lengths.** Not an error: the shorter side is expanded with
  temporary vertices (§3.4) so the grid is rectangular, and the scaffold vertices
  collapse back out after the fill. The two opposing sides need not have equal
  vertex counts.
- **Minimal `2×2` grid.** Two single-edge sides plus two single-edge rails fill to
  exactly **one** quad, with no interior vertex created — the degenerate but valid
  base case.
- **Rim of an existing surface.** Some side/rail edge already borders a face, so
  the §4.2 winding vote fires and the grid is wound coherently with the
  surrounding surface, patching the gap with consistent normals.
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
- **Interior vertex positions are comparable within tolerance only.** The
  interpolation (§5 default, §6 simple) is a real-valued computation; a faithful
  implementation must land interior vertices at the same coordinates as BMesh
  *within float tolerance*, not bit-for-bit. A position-quantising canonical form
  handles this. The `use_interp_simple` axis is pinned by running on a warped
  frame where the two modes place interior vertices differently (§6), so a mode
  mix-up is caught.
- **Winding is comparable only for rim-of-a-surface frames.** On a free wire
  frame the grid's winding follows build order (§4.2), so a free-frame A/B must be
  **orientation-tolerant** (a face and its reverse compare equal). On a frame
  whose sides already border an existing surface, the §4.2 vote makes the winding
  determinate (coherent with the surface), and that case can — and should — be
  pinned **winding-sensitively**.

Strong cases to cover (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed):

- **Flat rectangular frame → quad grid** (the canonical case): fill a `cols × rows`
  wire ring; assert `(cols−1)(rows−1)` quads, `(cols−2)(rows−2)` new interior
  verts, the perimeter preserved, orientation-tolerant isomorphism. Pin at a few
  shapes (`2×2` single quad, `3×3`, a non-square `4×3`) to guard addressing
  off-by-ones.
- **`mat_nr` / `use_smooth`**: assert every created quad carries the requested
  material index and smooth flag (read back per face; the topology+position
  canonical form is blind to both — see the §7 attribute notes).
- **`faces.out`**: assert the slot lists exactly the new quads, nothing else.
- **`use_interp_simple` on a warped frame**: pin interior-vertex positions for
  each mode (contrast pair) so the two interpolation paths are distinguished.
- **Rim-of-a-surface frame (winding-sensitive)**: fill between two open rims of an
  existing surface and assert the grid's winding agrees with the neighbours
  (§4.2), pinned orientation-sensitively.
- **Rejection cases**: two parallel loops with no rails (not connected), a single
  loop / wrong loop count, a closed loop, overlapping rails — assert nothing is
  created (§3, §8).

### Self-test scaffold status

Runnable A/B self-test scaffolds live in
`bmesh-compat-tests/tests/op_grid_fill.rs`. Each drives BMesh's `grid_fill`
through the `bms_grid_fill` / `bms_grid_fill_out` FFI shims twice — once as the
oracle, once as a stand-in for the future `LoopMesh::grid_fill` path inside a
marked `STUB` block — and asserts the two canonical forms match
(orientation-tolerant for the free-frame winding caveat). When the loopmesh side
lands, only the stub block of each is replaced. The fixture is
`Fixture::rect_wire_ring(cols, rows, warp)` (a rectangular wire ring whose two
horizontal sides are the input loops and whose vertical sides are the discovered
rails; `warp` saddles the boundary to exercise `use_interp_simple`).
