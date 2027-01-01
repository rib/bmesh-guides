# Subdivide Edge-Ring

This document describes the **subdivide-edge-ring** operator: BMesh's
loop-cut-style refinement that takes one or more selected **edge rings**,
inserts `cuts` new parallel rings between them, and stitches the new rings
across the quad strip they cross. It is the operator behind the editor's
*Edge → Subdivide Edge-Ring* and the multi-cut variant of the interactive
*Loop Cut and Slide* tool.

It is closely related to two operators already documented:

- **`subdivide_edges`** ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md))
  also inserts `cuts` midpoints per edge. The difference is *scope and
  fill*: `subdivide_edges` cuts an arbitrary edge **set** and re-splits
  each touched face by a pattern keyed on how many of its edges were cut,
  whereas `subdivide_edge_ring` cuts only the parallel edges of an **edge
  ring**, and fills the quad strip those edges cross with a regular grid of
  new rings rather than per-face corner patterns. The two operators share
  the same per-edge split primitive (the split-edge-make-vert Euler
  operator) but differ entirely in the fill.
- **`bridge_loops`** ([`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md)) stitches a
  band of faces between two **boundary** loops. Subdivide-edge-ring's fill
  is the same idea applied *inside* an existing quad strip: it lays a band
  of faces between two interior cut rings, walking the two rings in
  lockstep and emitting one face per step. The alignment work bridge-loops
  does (direction reconciliation, length matching, winding) is mostly
  unnecessary here because both rings are born from the *same* strip of
  quads and so are already aligned vertex-for-vertex.

This guide develops the **foundational core**: `cuts = 1`, no smoothing
(`smooth = 0`), no profile shape, default (`LINEAR`) interpolation. The
smoothing / profile / interpolation parameters and `cuts ≥ 2` are in §6 and
tracked as separate parity rows.

For the per-edge cut this operator leans on, see
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8 (the
split-edge-make-vert Euler operator, `bmesh_kernel_split_edge_make_vert`,
exposed for refinement as `BM_edge_split` / `BM_edge_split_n`). For the
disk/radial walk that traces a ring across a quad strip, see the radial
*cycle traversal* of [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§6.2 (and the disk traversal §6.1) — the iteration routines, not just the
§4 / §4.2 cycle definitions they walk. For the band-fill machinery, see
[`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §6.

---

## 1. Parameters and output slots

The operator's BMOP parameter surface:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge list | (required) | The **rungs** to cut. All of them must be named: the operator does not trace a ring from one of them. Neither the order of the list nor a repeated edge has any effect (§2.2). |
| `cuts` | int | `1` | Number of new parallel rings to insert between the strip's two rim rings. `cuts = 1` (the core) inserts a single midpoint ring; `cuts = N` inserts `N` rings (§6.1), evenly spaced under `LINEAR`. `cuts = 0` changes no element, but `faces.out` is filled as for any other value (§6.4). |
| `interp_mode` | enum | `LINEAR` | How the new ring verts are positioned across the strip: `LINEAR` (straight chord), `PATH` (follow the spline between the two rail centres), `SURFACE` (a cubic for each rung, along the surface tangents at its ends). The core uses `LINEAR`. Separate parity row (§6.2). |
| `smooth` | float | `0.0` | Scales the handles of the curves that `PATH` and `SURFACE` place the new verts on (§6.2.1.1). No effect under `LINEAR`. At `0.0` the handles have no length. `SURFACE` then stays on the chord, and `PATH` can still leave it. Separate parity row (§6.2). |
| `profile_shape` | enum | `SMOOTH` | The falloff curve shaping the per-level profile amplitude across the cut span (§6.3.2). Active whenever `profile_shape_factor ≠ 0` — independent of `smooth` (§6.3). |
| `profile_shape_factor` | float | `0.0` | The profile's amplitude — how much the intermediate rings are pushed out (positive) or pinched in (negative) relative to the band's rims (§6.3). No effect at `0.0`. Separate parity row (§6.3). |

The operator emits one output buffer:

- `faces.out` — every strip face, sliced or not, and every face sliced from one, in
  storage order. It is empty if no pair was subdivided (§6.4).

For the **core** this guide develops, the relevant parameters are `edges`
and `cuts` (held at `1`), with `interp_mode = LINEAR`, `smooth = 0`, and
the profile parameters at their no-op defaults.

**The `edges` slot holds every rung to cut.** The operator does not trace a ring from one of
them. One interior rung on its own leaves the mesh untouched, because only a face with at least
two named sides is part of a strip (§2.2). Growing the list from a single edge is the work of
the interactive tool, which walks the ring (§2.1) and then calls the operator with the rungs it
found. An implementation that wants a call with one seed edge runs that walk first.

---

## 2. What an edge ring is

An **edge ring** is a sequence of edges that are mutually **parallel
across a strip of quads**. Picture a strip of quads laid end to end like a
ladder: the "rungs" of the ladder are one edge ring, and the two "rails"
running along the sides are the strip's two boundary edge *loops*. A
single ring edge, together with the quads it borders, determines the whole
ring — you trace it by hopping from one rung to the next across each quad.

```
   one quad strip, all four ring edges (rungs) marked ║;
   the two end rungs are tagged (end) to flag them as the strip's ends:

   a0 ─── a1 ─── a2 ─── a3        (rail / loop A)
   ║      ║      ║      ║
   ║ Q0   ║ Q1   ║ Q2   ║         Q0,Q1,Q2 are the strip quads
   ║      ║      ║      ║
   b0 ─── b1 ─── b2 ─── b3        (rail / loop B)
  (end)               (end)

   the edge ring is { a0-b0, a1-b1, a2-b2, a3-b3 }  ← the four rungs
   (the two end rungs a0-b0 and a3-b3 are the strip's ends)
```

Every rung is drawn `║` so the glyph count matches the four-rung list; the
`(end)` tags mark the two boundary rungs without demoting them to a
different glyph.

Contrast an **edge loop**, which runs *along* the strip (the two rails
`a0–a1–a2–a3` and `b0–b1–b2–b3`). An edge ring is the *perpendicular*
family: the rungs that the strip's quads are stacked between. Cutting an
edge ring is what inserts a new loop running *along* the strip — the
classic "loop cut".

The ring is the natural unit for this operator because every rung crosses
the strip at the same place, so a midpoint inserted on each rung lines up
into a clean new ring running parallel to the two rails.

### 2.1 How the ring is traced

This walk belongs to the tool that fills the `edges` slot (§1). The operator
does not run it, and finds its strips by the rules of §2.2.

From one seed ring edge `e`, the tool walks the ring by alternating
two hops, both expressible in the radial-edge cycle *traversals* of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2 (radial
cycle traversal) and §6.1 (disk traversal) — the iteration routines over
the cycles defined in §4 / §4.2:

1. **Radial hop — into the next quad.** From the current rung `e`, step
   into a quad face `Q` incident to `e` (via `e`'s radial cycle traversal,
   §6.2; the cycle itself is defined in §4.2).
   For the ring to continue, `Q` must be a **quad** (4-gon).
2. **Across hop — to the opposite rung.** Within the quad `Q`, the rung
   *opposite* `e` is the next ring edge `e'` — the edge two corners along
   the quad's loop cycle from `e`. (In a quad, each edge has exactly one
   opposite edge.)

Repeat: from `e'` take the radial hop into the *other* quad on `e'` (not
`Q`), then the across hop to its opposite rung, and so on. The walk
proceeds in both directions from the seed until it **terminates**:

- **Boundary termination.** The radial hop has no next quad — the current
  rung is on the mesh boundary (radial cycle of length one, traversed per
  §6.2 over the cycle of §4.2), so the strip ends there. This is the
  open-strip case: the ring is a finite
  chain of rungs.
- **Non-quad termination.** The radial hop lands on a face that is *not* a
  quad (a triangle, an n-gon, or a non-manifold radial fan). The "opposite
  edge" is only well-defined in a quad, so the ring stops at that face's
  rung. A pole (a vertex where the quad strip fans out) shows up here as a
  non-quad neighbour and ends the ring.
- **Cycle closure.** The walk returns to the seed rung — the strip closes
  on itself into a loop of quads (e.g. the band around a cylinder). The
  ring is then a closed cycle of rungs with no ends.

The trace yields, per ring, an ordered list of **rungs** (the parallel
edges) and, implicitly, the **two rails** (the boundary loops on either
side of the strip) and the **strip quads** between consecutive rungs.

This radial-walk-across-quads is exactly the "edge ring" traversal that
BMesh's ring-mode loop walker performs; it is the ring analogue of the
loop walker bridge-loops uses to flood edge *loops*
([`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §3).

### 2.2 Strip faces, rims and pairs

The operator works out what to cut from the named edges, before it changes the
mesh.

**Strip faces.** A face is a strip face if it has three or four corners and at
least two of its sides are named. The named sides need not be opposite. A triangle
with two named sides is a strip face, and is sliced like a quad (§4.2). A triangle
with one named side is not: it gains the cut vertices of that side as corners and
stays whole. A face with five or more corners is never a strip face.

**Rims.** Every side of a strip face that is not named is a rim edge. The rim edges
are chained into lists by the discovery rule of
[`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §3.2, which visits them in storage order and
can discard a list at a branch vertex. Each list that is kept is a **rim**. On one
strip of quads the rims are its two rails. §6.2.1 restates the start and direction of
a list, which set the order of the cuts here.

**Pairs.** The strip between two rims is subdivided as one pair, rim A and rim B:

| Rims | Pairs |
|---|---|
| none or one | none. The operator is cancelled and the mesh does not change. |
| two | one. The rim found first is A. |
| three or more | For each rim, in the order they are found: go through the edges at the first vertex of its list, in disk order. Each named edge whose other end is on a rim gives the pair of the two rims, unless that pair is already in the list. An end on several rims counts for the one found first. |

With three or more rims, a named edge can join a rim to itself, as every rung of a band with a
half twist does. That rim is never cut against itself, so an implementation need not list such
a pair. The strip faces there stay whole. They are still in `faces.out` if another pair is cut
(§6.4).

A lone quad with all four edges named has no rim edge, so it is not cut. Nor is a
closed fan of triangles whose spokes are all named, which has one rim.

A pair is subdivided only if every vertex of A has a named edge to a vertex of B, and
every vertex of B has one to a vertex of A. A vertex on both lists is still
visited in A's list. As the far end of an edge it counts as B's only. All pairs are
tested before the first cut. A pair that fails is skipped. If no pair is left, nothing
changes and `faces.out` is empty.

A strip that turns a corner is such a case: a quad whose two named sides meet has an outer
corner with no named edge, so that corner's rim fails the test and no edge is cut, in the
straight parts either.

**What is cut in other shapes.** These follow from the rules above:

| Named edges | Rims | Cut |
|---|---|---|
| The rungs of three single quads on one shared rung | None. Both rails branch at the shared rung, and every list is discarded there or has one vertex. | nothing |
| The rungs of three longer strips on one shared rung | The pieces of the rails that the discovery keeps. They follow the storage order of the rim edges (below). | the rungs between two pieces that match |
| The rungs of a strip, where only one rail has a branch vertex | The other rail is whole. The piece left of the branched one lacks some of its partners. | nothing |
| The rungs of a band with a half twist | one | nothing, unless another strip is in the call, which is then cut alone |
| The rungs of an annulus slit along one rung that ends at the inner rail | The inner rail is closed. The outer one is open and has a vertex on each side of the slit. | every rung, both of those at the shared inner vertex included |
| The rungs of an open strip and one rail edge | The other rail is whole, and this one lacks a vertex or is in two parts. | nothing |
| The rungs of a closed band and one rail edge | That rail is an open list of all its vertices. The other is closed. | every rung |
| The rungs of an open strip and both rail edges of its last quad | Two, which end at the last rung but one. | every rung except the last |
| The same with a quad in the middle | four | every rung. The strip on each side of the quad is a pair of its own. |
| The rungs of two strips that cross at a quad | Four, each bent round a corner of that quad. | nothing |
| The top and bottom edges of a cube | The four upright edges, in four pairs. | all eight named edges |

A quad with every side named is a strip face with no rim edge. It gains the cut vertices of
its sides as corners and stays one face, like the top of the cube.

Three strips of two quads each on the rung `0`–`1` show the second row. The vertices of the
first strip's first rail are `0`, `2`, `4`, those of the second strip's `0`, `6`, `8` and
those of the third's `0`, `10`, `12`. Each vertex of the second rail has the next number.

```text
   faces created strip by strip, from the shared rung outward
      kept lists    [8, 6]  [7, 9]  [12, 10]  [11, 13]
      cut           6-7, 8-9, 10-11, 12-13

   rim edges 4-2, 5-3, 8-6, 9-7 stored before all others
      kept lists    [12, 10, 0, 6, 8]  [13, 11, 1, 7, 9]
      cut           12-13, 10-11, 0-1, 6-7, 8-9
```

In the first order, the walks from the first strip's edges find two ways on at `0` and at
`1`, and are discarded. Those from the next two strips start beside a vertex that is listed
by then, and keep only what lies beyond it. In the second order, the first strip's walks
have crossed `0-2` and `1-3` before they are discarded, so the next ones have a single way on
and run through the branch.

A strip face that lies partly on a piece is sliced too, if it is on an edge that is cut.
In the first order that is the quad `(0, 6, 7, 1)`, whose rung `0-1` is not cut. It is
sliced from its rim edge until fewer than five corners are left (§4.2).

**The order with several pairs.** The pairs are subdivided one after another, in the
order they were listed. Strips that share a rim make two pairs that share it, and the
second is cut on the mesh that the first has changed.

**Which rim is A, with three or more.** BMesh takes as A the rim whose record has the
lower memory address. Rim A's list sets the order of the cuts (§3.1), so the slots of
the new elements can change from run to run. The possible results are those of all the
orders that the addresses can have. Two strips that share no rim give up to two results each.
Three rims `X`, `Y`, `Z` in two pairs `XY` and `YZ` give up to four, one for each choice
of A in the two pairs, and fewer if two choices cut in the same order. An
implementation can take the rim found first as A. That is BMesh's result when the
records lie in ascending order of address.

With two rims no choice depends on an address, so one strip always gives one result.

### 2.3 Where B's list starts and which way it runs

Before a pair is cut, B's list can be rotated or reversed. A's list does not change. This
has no effect on the cuts of this pair, which follow A's list alone. It matters for the
placements of §6.2 and §6.3, and for a later pair in which the same rim is A: B's list
stays as it was left here.

**One or both lists open.** If the first vertices of the two lists are joined by a named
edge, B stays as it is. Otherwise B is reversed.

**Both closed.** Let `a0` be A's first vertex. B is rotated to start at `b0`, the far end of
the first named edge at `a0`, in disk order, whose far end is on B. B then either keeps its
direction or is reversed with `b0` still first.

The direction depends on the edges near `a0` and `b0`, named or not. A's **run** is the
longest unbroken series of vertices right after `a0` in A's list that each have an edge to
`b0` or to the vertex after `b0` in B's list. B's run is defined the same way, with A and B
exchanged. B is reversed only if both of these hold:

- both runs have at least one vertex;
- the last vertex of neither run has an edge to the first or last vertex of the other run.

So B keeps its direction whenever a run is empty, even if the two lists run opposite ways.
On a closed strip, B's direction comes out as follows:

| The lists start | Faces on the two sides of the edge `a0`–`b0` | B |
|---|---|---|
| the same way | any | kept |
| opposed | on the side where A's list leaves `a0`, a triangle with its rim edge on A; on the side where B's list leaves `b0`, a triangle with its rim edge on B | reversed, so it now runs with A |
| opposed | any others, such as a quad on either side | kept, so it still runs against A |

The table assumes that no edge outside the strip joins the rims near `a0` and `b0`, and that
the rims are long enough for the two runs not to meet on the far side.

On a closed band of quads B is therefore never reversed, and its own seed edge decides its
direction (§6.2.1). For example, take three closed rails `0–3`, `4–7` and `8–11`, whose rungs
join `i` to `i + 4`. Suppose A's list is `[0, 3, 2, 1]` and the middle rail's is `[5, 6, 7, 4]`. The
middle rail is rotated to `[4, 5, 6, 7]` and keeps its direction. If it is rim A of the next
pair, that pair's rungs are cut in the order `7–11`, `6–10`, `5–9`, `4–8` (§3.1).

An edge between the vertices right after `a0` and `b0` does not by itself keep B's
direction. It counts only if one of them is also the last of its run.

---

## 3. Phase one — cut every rung

Phase one splits **each rung** between the two rims of a pair into
`cuts + 1` equal segments, exactly as `subdivide_edges` does
([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3). For the core (`cuts = 1`)
each rung `e = {a, b}` is split once at its midpoint:

```
   before:   a ───────────── b          (rung e)

   after:    a ───── m ───── b          (rung halves; midpoint m)
```

A new vert `m` is inserted at `0.5·(a.co + b.co)` (the chord
midpoint; `interp_mode`, `smooth` and the profile can then move it, §6.2 and §6.3). The
split-edge-make-vert Euler operator preserves every radial cycle, so both
quads bordering the rung gain `m` as a flat (180°) rim corner.

Crucially, the midpoints across the whole ring **line up**: rung `e_i`'s
midpoint `m_i` sits at the same fractional position across the strip as
`e_{i+1}`'s midpoint `m_{i+1}`. The sequence `m_0, m_1, m_2, …` is the new
**cut ring** — the loop running *along* the strip that the operator is
about to stitch into existence.

```
   after cutting all four rungs of the strip from §2:

   a0 ─── a1 ─── a2 ─── a3
   │      │      │      │
   m0     m1     m2     m3        ← one new vert on each rung;
   │      │      │      │            no edge joins them before phase two
   b0 ─── b1 ─── b2 ─── b3
```

Because the midpoint insertion is per-edge and shared (a rung interior to
the strip is one edge, seen by both its quads), the cut ring is born
crack-free for the same reason `subdivide_edges` is
([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §2): each `m_i` is a single
shared vert, not duplicated per quad.

The midpoint's attributes (per-vert customdata, and the per-loop
customdata of every loop that gains it as a corner) are the linear blend
of the rung's two endpoints at `t = 0.5`, the same two-source-linear rule
`subdivide_edges` uses ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §7.2). The cut
is measured from the rung's second stored endpoint. In a layer that does not
interpolate, the new vertex holds that endpoint's value (§6.1.1). A new corner holds
the value of the corner at which its own face's run along the rung starts, whichever
end is stored second
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1). The faces on the
two sides of a rung can therefore take it from opposite ends.

Every segment of a cut edge, named or not (§3.1), holds that edge's own layers and
flags, the seam and sharp marks included
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10).

### 3.1 Which edges are cut, and in what order

For one pair, go along rim A's list from its first vertex to its last. At each vertex go
through its disk from the disk anchor. Every edge whose other end is on rim B is added
to the cut list, unless it is there already.

- An edge need not be named. An unnamed edge that joins the two rims is cut as well,
  whether it is a wire edge or a side of a face outside the strip. That face
  gains the cut vertices as corners.
- A named edge that does not join the two rims of any pair is not cut. This is so for a
  rung with no other named side on either of its faces.
- A vertex on both lists is still visited in A's list. As the far end of an edge it
  counts as B's only.

Each time an edge is added, the strip faces on it are added to the **slice list**, in
radial order from the edge's radial entry
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5), unless they are there
already. For a later pair, a piece cut from a strip face by an earlier pair is a strip
face too.

**Both lists are then worked through backwards.** All edges of the pair are cut first,
from the last in the cut list to the first. Then the faces are sliced, from the last in
the slice list to the first. So on an open strip the cuts run from the end of A's list
to its start.

```text
   three quads, faces made as (0,1,5,4), (1,2,6,5), (2,3,7,6), cuts = 2

   rim A's list        [3, 2, 1, 0]       (earliest rim edge 0-1, stored from 0 to 1)
   cut list            3-7, 2-6, 1-5, 0-4
   slice list          face 2, face 1, face 0

   edges cut           4-0      1-5      2-6      3-7      (stored ends, first to second)
   new vertices        8, 9     10, 11   12, 13   14, 15   (8 next to 0, 10 next to 5)
   faces sliced        face 0, face 1, face 2
```

The cuts of one edge are made from its second stored end, one after another (§6.1.1).
Each makes one vertex and one edge. The cut edge keeps its slot and its first stored end,
and its second end becomes the last new vertex. The first new edge is stored from the
old second end to the first new vertex, and each later one from the vertex before to the
new one. In the example, edge `4-0` becomes `4-9`, and the new edges are `0-8` and `8-9`.
Every other result of the cut follows
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1.

New elements take slots as that order makes them, free slots first
([`../BMESH.md`](../BMESH.md) §3, *Storage order*).

---

## 4. Phase two — fill the strip with the new ring

Phase one left each strip quad with two flat midpoints on its rim — one on
each of its two rungs. Phase two connects those midpoints into the new
ring and re-splits each strip quad into two.

Consider one strip quad `Q` between consecutive rungs `e_i = {a_i, b_i}`
and `e_{i+1} = {a_{i+1}, b_{i+1}}`, now carrying midpoints `m_i` and
`m_{i+1}`. After phase one its loop cycle reads (hexagon):

```
   a_i ── a_{i+1}
   │         │
   m_i ····· m_{i+1}      ← connect these two with one face-split
   │         │
   b_i ── b_{i+1}
```

The fill is a **single face-split** (split-face-make-edge, see
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8): connect
`m_i → m_{i+1}` straight across the quad. This is the same straight cut the
opposite-edge case of `subdivide_edges` makes
([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §5.2 *opposite*), and it splits
`Q` into two quads:

- the "A-side" quad `{a_i, a_{i+1}, m_{i+1}, m_i}`, and
- the "B-side" quad `{m_i, m_{i+1}, b_{i+1}, b_i}`.

Applying this to every strip quad stitches the midpoints
`m_0, m_1, m_2, …` into a continuous new ring (the connecting edges
`m_i–m_{i+1}` are the new ring's edges), splitting each strip quad into an
A-side and a B-side quad. The strip of `k` quads becomes a strip of `2k`
quads, with the new ring running down the middle:

```
   after fill (the §2 three-quad strip, cuts = 1):

   a0 ─── a1 ─── a2 ─── a3
   │      │      │      │         ← A-side quads
   m0 ─── m1 ─── m2 ─── m3        ← the new ring, now with edges
   │      │      │      │         ← B-side quads
   b0 ─── b1 ─── b2 ─── b3
```

The A-side and B-side quads are what the operator returns in
`faces.out`. One of each two is the source quad's own face (§4.2).

**What the pieces hold.** These rules cover every strip face, triangles included, and
every number of cuts. They follow from the face split without an example edge
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3).

- **Faces.** Every face cut from a strip face holds that face's layers, material index and
  smooth flag. When a pair is cut, a strip face that has a rim edge and at least two cut sides
  becomes `cuts + 1` faces. With one cut side there can be fewer, and with no rim edge the face
  stays whole (§4.2).
- **Edges across the strip face.** An edge that a split makes holds the default of every edge
  layer ([`../BMESH.md`](../BMESH.md) §13), such as 0 in an integer layer and an empty string in
  a string layer. It is neither a seam nor sharp, even beside a rung that is.
- **The corners at its ends.** Before the split, the strip face has one corner at each end of the
  new edge. At a cut vertex that corner got its layers in phase one, from the face's own two
  corners on the rung (§3). The split makes a second corner there as a copy of it, so the two
  pieces that meet at that vertex hold equal values at it. The strip face on the other side of
  the rung has its own values there.

For example, a strip quad with material 2 lies between two cut rungs marked as seams. Its corners
hold 1.0 on rail A and 5.0 on rail B in a float layer. After one cut both pieces have material 2,
each rung is two seam edges, the edge across is not a seam, and all four corners at its ends
hold 3.0.

### 4.1 Element-count deltas (core, `cuts = 1`)

For an **open** strip of `k` quads (so `k + 1` rungs, `2(k + 1)` rail
verts), cutting the ring once:

- **Verts:** `+(k + 1)` — one midpoint per rung.
- **Edges:** `+(k + 1)` rung halves `+ k` connecting cuts `= +(2k + 1)`.
- **Faces:** `+k` — each strip quad becomes two.

So a 1×3 strip (`k = 3`: 8 V / 10 E / 3 F) becomes 12 V / 17 E / 6 F.

For a **closed** strip of `k` quads (a band of `k` quads closing on
itself, `k` rungs, `2k` rail verts), the ring is a closed cycle:

- **Verts:** `+k` — one midpoint per rung.
- **Edges:** `+k` rung halves `+ k` connecting cuts `= +2k`.
- **Faces:** `+k`.

The difference from the open case is the wrap-around connecting edge that
closes the new ring, and that the closed strip has one fewer rung than an
open strip of the same quad count.

A strip triangle adds as many edges and faces as a strip quad. In an open strip of `k`
strip faces, quads and triangles together, `k + 1` rungs are cut, and the counts above hold.

### 4.2 Slicing one face

This rule covers every strip face, triangles included, and every number of cuts.

Scan the sides of the face from its first corner. The first rim edge found is where the
slicing starts. On a strip quad this is the rail edge that starts at the face's first corner or at
the corner after it, so the first corner decides which rail the slicing starts from.
Rim A plays no part. If the face has no rim edge, it is not sliced. If a rim edge was cut,
only the piece in its old slot is still a rim edge.

Let `l` be the corner at which that side starts. Each split cuts off a four-corner row:
the side at `l`, with the corner before it and the corner after it. The new edge runs
from the corner before `l` to the corner two after `l`. The row keeps the slot of the
face that was split, and the rest is the new face. The next split starts from the new
edge's side of the new face. Slicing ends after `cuts` splits, or earlier when the face
to split has fewer than five corners.

Each split is a split-face-make-edge
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3) whose `l_a` is the
corner before `l` and whose `l_b` is the corner two after `l`. It makes one edge and one
face. The edge is always a new one, even if an edge already joins the two vertices, and is
stored from the vertex of `l_a` to that of `l_b`.

On a strip quad or triangle with two cut sides, the source face keeps its slot as the row
next to the side where the slicing started. Each split gives a new face, which keeps the next row and hands the
rest on. The last new face is the row at the far side. On a strip triangle the rows are
quads, and the last one is the triangle at the apex.

```text
   slicing (v, w, x, y) from its side v-w, N = 3

   v ───── w       row 1: the source face
   p1 ──── q1      split 1: edge p1-q1, new face
   p2 ──── q2      split 2: edge p2-q2, new face
   p3 ──── q3      split 3: edge p3-q3, new face
   y ───── x       row 4: the face made by split 3

   row 2 is the face made by split 1, and row 3 the one made by split 2
```

**First corners.** They follow from the first-loop table of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3. With the names above,
`p0` for `v`, `q0` for `w`, and `N` cuts, each row listed from its first corner is:

| First corner of the source face | Row `i`, `1 ≤ i < N` | Row `N` | Last row |
|---|---|---|---|
| `v` | `(p[i-1], q[i-1], q[i], p[i])` | the same form | `(p[N], q[N], x, y)` |
| `y`, the corner before `v` | `(q[i], p[i], p[i-1], q[i-1])` | `(p[N], p[N-1], q[N-1], q[N])` | `(y, p[N], q[N], x)` |

A triangle `(v, w, z)` with its apex at `z` has one rim edge, so its first corner can be any of the three:

| First corner | Row `i`, `1 ≤ i < N` | Row `N` | Last row |
|---|---|---|---|
| `v` | `(p[i-1], q[i-1], q[i], p[i])` | the same form | `(p[N], q[N], z)` |
| `w` | `(q[i-1], q[i], p[i], p[i-1])` | the same form | `(q[N], z, p[N])` |
| `z` | `(q[i], p[i], p[i-1], q[i-1])` | `(p[N], p[N-1], q[N-1], q[N])` | `(z, p[N], q[N])` |

---

## 5. The new ring's geometry (interp_mode = LINEAR)

For the core, each cut vert `m_i` lands at the **chord midpoint** of its
rung `e_i` — the straight `0.5·(a_i.co + b_i.co)`. So the new ring is the
locus of rung midpoints, a polyline (or closed loop) sitting exactly
halfway across the strip. This is the `interp_mode = LINEAR` placement;
`PATH` and `SURFACE` (§6.2) instead route the ring along the strip's bent
centre path or along a cubic for each rung, and the profile (§6.3) scales it about the
centre path. At this core's `cuts = 1`, SURFACE
and `smooth` reduce to the chord midpoint when their controlling parameter is
at its no-op default — SURFACE because its cubic's smoothstep
parameterization fixes the lone `t = 1/2` sample on the chord midpoint
(`B(1/2) = 1/2`, §6.2.3). (At `cuts ≥ 2`, SURFACE at `smooth = 0` stays on
the chord *line* but re-spaces its interior verts by smoothstep — *near*
LINEAR, not exact; §6.2.3.) **PATH is the exception**: it deviates from
LINEAR even at `smooth = 0`, unless both rim normals lie along the line between the
rail centres (§6.2.4).

Because the placement is a single lerp at `t = 0.5`, the core result is
bit-stable up to the canonical position quantum (per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)); the smoothing /
profile / non-linear interpolation modes introduce the displacement that
needs tolerances.

---

## 6. Parameters beyond the core and `faces.out`

The parameters below are tracked as separate parity rows. The core algorithm
(§2–§5) is the skeleton they modify.

### 6.1 `cuts ≥ 2` — multiple inserted rings

`cuts = N` generalises the core in one axis only: instead of a single
midpoint ring running down the middle of the strip, the operator inserts
**`N` parallel cut rings** evenly spaced across the strip, splitting the
band into `N + 1` rows of quads. The rungs are the same; §3's per-rung split becomes the multi-cut split;
and §4's single straight-cross fill becomes an `N`-fold ladder of
straight crosses. The topology is fully determined by `N` and the rung
set — nothing about `cuts ≥ 2` touches the placement-tolerant machinery
of §6.2 / §6.3.

#### 6.1.1 Phase one — multi-cut each rung

Each rung `e_i = {a_i, b_i}` is split into `N + 1` equal segments by
inserting `N` evenly-spaced verts, at the positions
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3.3 gives. The vert with
index `j` (`j = 1 .. N`) lies at parameter `t_j = j / (N + 1)` from
`a_i`:

```
   rung e_i, N = 2:   a_i ---- m_i^1 ---- m_i^2 ---- b_i    (3 segments)
                            t=1/3       t=2/3

   rung e_i, N = 3:   a_i --- m_i^1 - m_i^2 - m_i^3 --- b_i (4 segments)
                           t=1/4   t=2/4  t=3/4
```

The operator makes the cuts with the multi-cut split of
[`../BMESH_API.md`](../BMESH_API.md) §5, which starts from the other end than
subdivide-edges does. The first cut is measured from the rung's second stored
endpoint, at `1 / (N + 1)`, and each later cut from the vert just placed. The end
is the stored one, whichever rail it lies on, and it shows in two places:

- **A layer that does not interpolate** holds the second stored endpoint's value
  on all `N` cut verts
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1).
- **A layer that rounds** rounds at every cut, starting from that end. A rung
  stored from 28 to 47 and cut twice holds 35 and 41 in a 32-bit integer layer.
  Subdivide-edges gives 34 and 41
  ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3.3).

Like §3, every radial cycle is preserved: both quads bordering an interior
rung gain the same `N` midpoints as flat (180°) rim corners, so the band stays crack-free
(each `m_i^j` is one shared vert, not duplicated per quad — the §2 / §3
shared-midpoint argument applies unchanged).

The `N` midpoints on rung `e_i` are indexed `j = 1 .. N` from endpoint
`a_i` toward `b_i`, whichever end the cuts started from. The fill in §6.1.2
connects each rung's `j`-th midpoint to the *next* rung's `j`-th
midpoint, so the `j` index must line up across adjacent rungs. This is
the same per-edge segment-order bookkeeping
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3.3 calls out: record (or
recover by sorting on `t_j`) each rung's midpoint run in `a_i → b_i`
order. Provided every rung is read from its A-rail endpoint toward its
B-rail endpoint, the index `j` is a consistent "fractional position
across the strip", and `m_i^j` for fixed `j` is the `i`-th vertex of the
`j`-th cut ring.

The result of phase one is `N` aligned families of cut verts:

```
   after multi-cutting all rungs of the §2 strip, N = 2:

   a0 ──── a1 ──── a2 ──── a3       (rail A)
   │       │       │       │
   m0^1 ·· m1^1 ·· m2^1 ·· m3^1     ← cut ring 1  (t = 1/3 along each rung)
   │       │       │       │
   m0^2 ·· m1^2 ·· m2^2 ·· m3^2     ← cut ring 2  (t = 2/3 along each rung)
   │       │       │       │
   b0 ──── b1 ──── b2 ──── b3       (rail B)
```

The dotted horizontals are not yet edges — phase two stitches them in.

#### 6.1.2 Phase two — fill the band with `N` parallel rings

Phase two processes each strip quad `Q` between consecutive rungs
`e_i` and `e_{i+1}`. After the multi-cut, `Q` has `4 + 2N` corners: its 4
original ones and `N` midpoints on each of its two rungs. At `N = 2` that is one
face of eight corners, which two cuts divide into three quads. Its loop cycle
reads down one rung (its `N` midpoints), across the far rail edge, back up the
other rung (its `N` midpoints), and across the near rail edge:

```
   a_i ──────── a_{i+1}
   │               │
   m_i^1 ······· m_{i+1}^1     ← cross-cut at level 1
   │               │
   m_i^2 ······· m_{i+1}^2     ← cross-cut at level 2
   │               │
   b_i ──────── b_{i+1}
```

The fill is `N` straight cross-cuts, one per level, each connecting
`m_i^j → m_{i+1}^j` — the **same** straight cut §4 makes for `cuts = 1`,
composed `N` times. Because the two rungs of `Q` carry the same number
of midpoints in the same order, level `j` on the left rung pairs
one-for-one with level `j` on the right rung; the cut at level `j` is
the split-face-make-edge Euler operator
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8)
applied to the two corners `m_i^j` and `m_{i+1}^j`.

Each cut peels one quad row off `Q`, from the rail where the slicing starts
(§4.2) toward the other. This turns the face of `4 + 2N` corners into `N + 1` quads
stacked across the strip. Here it starts at rail A:

```
   after the N = 2 fill of one strip quad:

   a_i ──── a_{i+1}      ┐
   │          │         │  row 1  (A-side quad)
   m_i^1 ── m_{i+1}^1    ┘
   │          │         ┐
   │          │         │  row 2  (middle quad)
   m_i^2 ── m_{i+1}^2    ┘
   │          │         ┐
   b_i ──── b_{i+1}      │  row 3  (`N + 1`, B-side quad)
                        ┘
```

Applying this to every strip quad stitches the `N`
midpoint families into `N` continuous cut rings (the connecting edges
`m_i^j–m_{i+1}^j` are the `j`-th ring's edges) and splits each strip
quad into `N + 1` quads. A strip of `k` quads becomes a band of
`(N + 1)·k` quads — `N + 1` quad rows running along the strip,
separated by the `N` new rings. (At `N = 1` this collapses to the §4
single-cut fill: one ring, `2k` quads.)

The layers follow §3 and §4, *What the pieces hold*. Every row holds the layers, the material
index and the smooth flag of its strip face, and every segment of a rung holds the rung's edge
layers and flags. The edges across the strip face hold the layer defaults. The two rows of a
strip face that meet at `m_i^j` have equal corner values there.

The order of the `N` splits, the face that keeps the source quad's slot and
the first corner of each row are in §4.2. The order of the quads is in §3.1.

#### 6.1.3 Element-count deltas (`cuts = N`)

Generalising §4.1. For an **open** strip of `k` quads (`k + 1` rungs):

- **Verts:** `+N·(k + 1)` — `N` midpoints per rung.
- **Edges:** `+N·(k + 1)` rung sub-edges *added* (each rung becomes
  `N + 1` segments, i.e. `+N` edges) `+ N·k` connecting cuts (one per
  level per strip quad) `= +N·(2k + 1)`.
- **Faces:** `+N·k` — each strip quad becomes `N + 1` quads.

So an open `1 × k` strip's `cuts = N` deltas are exactly `N` times the
`cuts = 1` deltas of §4.1. For the §2 1×3 strip (`k = 3`: 8 V / 10 E /
3 F): `N = 2` gives `+8 V / +14 E / +6 F` → 16 V / 24 E / 9 F; `N = 3`
gives `+12 V / +21 E / +9 F` → 20 V / 31 E / 12 F.

For a **closed** strip of `k` quads (`k` rungs, the ring a closed
cycle):

- **Verts:** `+N·k`.
- **Edges:** `+N·k` rung sub-edges `+ N·k` connecting cuts `= +2N·k`
  (the wrap-around connecting cut closes each of the `N` rings, exactly
  as the single wrap closes the one ring in §4.1).
- **Faces:** `+N·k`.

Again `N` times the §4.1 closed deltas. For a closed `k = 4` band
(8 V / 12 E / 4 F): `N = 2` gives `+8 V / +16 E / +8 F` →
16 V / 28 E / 12 F; `N = 3` gives `+12 V / +24 E / +12 F` →
20 V / 36 E / 16 F.

#### 6.1.4 Placement (`interp_mode = LINEAR`)

Generalising §5. For LINEAR placement each cut vert `m_i^j` lies at the
straight chord point `(1 - t_j)·a_i.co + t_j·b_i.co` with
`t_j = j / (N + 1)`, up to float rounding: the `N` evenly-spaced interior
points of rung `e_i`'s chord. The positions are placed one after another, by
the cuts of §6.1.1. With `s` and `f` the rung's second and first stored
endpoints:

```text
   p_0 = s.co
   p_k = p_{k-1} + (f.co - p_{k-1})·g_k      g_k = 1 / (N + 2 - k),  k = 1 .. N
```

`p_k` is the `k`-th vert counted from `s`. So the `j`-th cut ring is the
locus of the `t_j`-points across all rungs: a polyline (or closed loop) sitting `t_j` of the way
across the strip, parallel to the two rails. Vertex and corner layers are
blended cut by cut from the rung's second stored endpoint, as §6.1.1 gives.
A float layer gets the blend of the rung's endpoints at `t_j`, up to float
rounding. A layer that rounds can differ from it. A single lerp at `t_j`
gives the same LINEAR `cuts = N` positions up to the canonical position
quantum, but not always bit for bit when `N > 1`. The profile (§6.3)
and the other modes (§6.2) move the verts from there, and their positions need a
tolerance. `smooth` has no effect under LINEAR.

**The layers do not follow a vert that is moved.** They are written at the cut, and only the
position is written after that. In every mode, and with any profile, vertex `m_i^j` and the
corners at it hold what plain LINEAR gives. In a float layer this is the blend at `t_j`. Take a
rung whose ends hold 1.0 at rail A and 5.0 at rail B. Under SURFACE at `smooth = 0` and
`cuts = 2`, its first new vert from rail A is at `7/27` of its length (§6.2.3). That vert holds
`1 + 4/3 ≈ 2.333`, the value at `1/3`. The value at `7/27` would be about 2.037.

### 6.2 `interp_mode` — LINEAR vs PATH vs SURFACE

`interp_mode` chooses **how the inserted ring verts are positioned across
the strip**. It is a *positions-only* parameter: it never changes the
topology of §3–§4 (which rungs are split, how each strip quad is sliced
into rows), nor any layer value (§6.1.4). All three modes act on the *same* inserted verts the §6.1
ladder fill produces; they differ only in where each inserted vert lands
in space.

The frame of reference for all three is the strip's **two rim rings** (the
two rails — the boundary edge-loops running *along* the strip on either
side; §2). Call them rail A and rail B. The cut verts inserted at level
`j` form a ring running between the two rails, and the placement question
is: given level parameter `t_j = j / (N + 1)` (the §6.1.4 fraction across
the strip, `j = 1 .. N`), where does each level-`j` vert go?

- **`LINEAR`** (the core, §5 / §6.1.4) places each level-`j` vert on the
  **straight chord of its own rung**, at `(1 − t_j)·a_i + t_j·b_i`. The
  inserted rings are flat slices across the strip. This is the baseline
  the other two modes deviate from. §6.2.4 lists the strips on which each of them
  equals it. At `cuts ≥ 2` and `smooth = 0` both space the interior verts by
  smoothstep.
- **`PATH`** routes the inserted rings along the strip's **bent centre
  path**, rotating each ring's cross-section to follow the path's turning
  so the rings stay square to a folded strip rather than chording across
  the fold. PATH diverges from LINEAR when either rim normal is not along the line
  between the rail centres, *even at `smooth = 0`*: the divergence comes from the
  rim-ring orientations, not from a bulge amount (§6.2.2). A flat strip can have
  such a normal too (§6.2.4).
- **`SURFACE`** places each rung's new verts on a **cubic of that rung's own**, which leaves
  both rim verts along the surface tangent there. At `smooth = 0` the cubic lies on the
  chord. Its samples are then spaced by smoothstep, so for `cuts ≥ 2` each is nearer its own
  rim than under LINEAR: those at thirds sit at `7/27` and `20/27`. The distance from the chord
  grows with `smooth` (§6.2.3).

So PATH can leave the chord at `smooth = 0`, and SURFACE cannot. SURFACE's only change
there is the spacing along the chord, which vanishes at `cuts = 1`.

Both modes reduce each rim to a centre and a normal (§6.2.1) and use the same handle length
(§6.2.1.1). They use the centres and normals differently:

| | PATH | SURFACE |
|---|---|---|
| Curve for the positions | one spline between the two rim centres, which carries the whole cross-section (§6.2.2) | one cubic for each rung, between its two rim verts (§6.2.3) |
| Centres and normals | define that spline | define the reference points of the profile, and nothing else (§6.3.3) |
| Surface tangents | not read | define the cubics |

Throughout, "rim ring" means a rail (§2); the inserted level-`j` "cut ring" runs between
the rails.

#### 6.2.1 Shared setup — rim-ring centres, normals, and reconciliation

Before any vert is moved, the operator reduces each of the two rim rings to
a **centre point** and a **normal**, which has unit length except in the
short-sum cases below:

- **Centre.** An average of the ring's vert positions, each weighted by the
  lengths of its two ring edges:

  ```
     center = ( Σ_v  (len(prev_edge_at_v) + len(next_edge_at_v)) · v.co )
              / Σ_v  (len(prev_edge_at_v) + len(next_edge_at_v))
  ```

  An open rim is treated as closed: the segment from its last vert to its first
  counts in the weights of both. A ring of equal-length edges gets the plain mean.
  Longer spans pull the centre toward them, so an unevenly spaced ring is not biased
  toward its densely sampled side. Call the centres `center_A` and `center_B`. They
  are the ends of the strip's centre path, which runs from rail to rail.

  [`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §3.3 gives the order of the two sums, the
  multiplication by the reciprocal of the total weight, and the zero-weight case.
  Here the centres are computed for each pair of rims, on the lists below, after §2.3
  has rotated or reversed B's. The order matters because the reconciliation below
  tests a sign against `center_A − center_B`: a normal that is perpendicular to it
  up to rounding can flip.
- **Normal.** The Newell sum of the ring's list
  ([`../BMESH.md`](../BMESH.md) §11.1.3), normalised as in §11.1.4 there. An
  open ring is summed as a closed one, so its (last, first) pair counts although
  no mesh edge joins those verts. A least-variance plane fit is a different
  vector on a non-planar ring. Call the results `normal_A` and `normal_B`.

**Which verts count.** The centre and the normal of a rim use the verts of its kept list
(§2.2), all of them and no others. The shape around the list makes no difference:

- A piece that is left of a branched rail has the centre and normal of that piece. The verts
  of the discarded lists do not count.
- Where a closed rail has one edge named, its list is open but holds every vert. The closing
  segment from the last vert to the first is then that named edge, so the centre and the
  normal are those of the closed rail, up to rounding and the sign that the list's direction
  gives the normal.
- The outer rail of a slit annulus (§2.2) is open. Its closing segment crosses the slit.
- A rail that two strips share is a rim of both pairs. Each pair has a centre path of its
  own, with the shared rail's centre at one end. Two pairs that share no rim have the centres and
  normals that each would have without the other, with the same rim as A.

Rim verts never move, so a pair's centres do not depend on the pairs cut before it, except
in the rounding that the order of a list decides.

**The lists.** Every sum in this section follows its ring's list. The normal sums
start with the pair (last, first), then take (first, second) and so on. The list's
direction gives the normal its sign, and its first vert decides the rounding.

1. The rim edges are the sides of strip faces that are not named (§2.2). They are chained
   into lists by the discovery rule of [`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §3.2,
   with the earliest stored rim edge as the first seed. With exactly two rims,
   rail A is the ring that holds this edge. If a seed edge stores its ends as
   `s0`, `s1`, a closed ring's list starts at `s0`, runs away from `s1` and ends at
   `s1`. An open ring's list runs from the end on `s1`'s side, through `s1` and then
   `s0`, to the end on `s0`'s side.
2. Rail B's list is then rotated or reversed by §2.3. A's does not change.
   - On an open strip of quads, the vert at each position of B's list is then the far
     end of the rung at the same position of A's. B's own seed edge has no effect.
   - On a closed band of quads, B's list starts at the far end of a rung at A's first
     vert but keeps its own direction. B's seed edge decides that direction, so B's
     list can run against A's.

With more than two rims, §2.2 gives the pairs, their order and which rim is A. That
last choice can change between runs in BMesh. A list that was rotated or
reversed as B for one pair stays so for the next (§2.3).

```
   open strip, faces created (0,1,4,3) then (1,2,5,4); rungs 0-3, 1-4, 2-5

   earliest rim edge (0,1): s0 = 0, s1 = 1
   list A  [2, 1, 0]        terms (0,2), (2,1), (1,0)
   list B  [5, 4, 3]        terms (3,5), (5,4), (4,3)
```

**A short sum.** If the length that the normalisation returns is below `1e-10`,
the normal is discarded and a second sum replaces it. Let `axis` be
`center_A − center_B`, normalised as in §11.1.4. Over the same pairs in the same
order:

```rust
let d = p_curr - p_prev;
acc += d.cross(axis.cross(d));
```

This is the open-path sum of [`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §5.2, and it
is normalised the same way. If its returned length is below `1e-10` too, `z` is
then set to `1` and `x` and `y` keep their values:

| Newell length | Second sum's length | Normal |
|---|---|---|
| at least `1e-10` | not computed | the unit Newell normal |
| below `1e-10` | at least `1e-10` | the second sum's unit vector |
| below `1e-10` | below `1e-10`, squared length above `1e-35` | `(n_x, n_y, 1)`, not unit length |
| below `1e-10` | squared length at most `1e-35` | `(0, 0, 1)` |

- The limit applies to a length, which for the Newell sum is twice the area: a
  ring `(0, 0, 0)`, `(0, 0, 1)`, `(0, w, 2)` has a sum of length `w`.
- A ring of two verts always has a zero Newell sum and takes the second sum.
- The last two rows apply when every edge of the ring runs along `axis` or nearly
  so, when the ring is very small (edges of about `1e-5`), and when the centres
  coincide, so that `axis` is zero. With an exactly zero second sum the normal is
  `(0, 0, 1)` whatever the axis is, not the axis itself. Later steps use
  the vector of the third row as it is, without normalising it.
- A straight rim away from the origin usually does not take the fallback. Its
  Newell sum is rounding error, which is longer than `1e-10` at ordinary
  coordinates. Rail A `(1.9, 10, 9.3)`, `(2.9, 10, 10.3)`, `(3.9, 10, 11.3)` with
  rail B `(5.9, 10, 9.3)`, `(6.9, 9, 10.3)`, `(5.9, 8, 11.3)` is such a case: adding
  A's closing pair last moves an inserted vert by more than 1.
- A length of infinity, from a squared length that overflows, is not short. The
  normal stays `(0, 0, 0)`.

The two rim normals are then **reconciled** so that each points along the centre
path toward the other rim. Let `between = center_A − center_B`, not normalised.
Negate `normal_A` if `normal_A · between > 0`, and negate `normal_B` if
`normal_B · between < 0`. The normals are spline handle directions below, so a
wrong sign bends the path the wrong way.

A product of exactly zero negates nothing, and the sign then comes from the
direction of the ring's list. This happens to a rail that bends within the plane
of a flat strip. Take rail A `(0, 0, 0)`, `(1, 1, 0)`, `(2, 0, 0)` and a straight rail B
`(0, 4, 0)`, `(1, 4, 0)`, `(2, 4, 0)`, with the faces created as in the diagram
above. List A is `[2, 1, 0]`, so `normal_A` is `(0, 0, 1)` and stays so. B is
straight and takes the second sum. With `cuts = 1` and `smooth = 0`, PATH puts
the middle rung's vert at `z = -0.354`. Walking the rail the other way gives
`+0.354`.

The same happens to both rails of a flat closed band. Each normal is then `(0, 0, 1)` or
`(0, 0, -1)` by the direction of its own list, and on a band of quads the two lists can run
opposite ways. Storing one edge of rail B from its other end then changes the shape of the
centre path. On a flat band of five quads with rails of radius about 2 and 2.5 and centres
about 0.8 apart, cut once with `smooth = 0`, it moved a vert by 2.5.

```
   strip seen edge-on, bending along its length:

   PATH                                     SURFACE

   ●  center_A                              ●  v_A
    \                                        \
     ↘  normal_A (toward B)                   ↘  tan_A
      ○   the section, carried to              ○   a vert of this rung alone
      │   a point of the centre spline         │
      ○                                        ○
     ↗  normal_B (toward A)                   ↗  tan_B
    /                                        /
   ●  center_B                              ●  v_B

   one spline for the strip                 one cubic for each rung
```

#### 6.2.1.1 The Bézier handle length `H`

Both non-linear modes build cubic Béziers whose end tangents are scaled by a
single shared **handle length** `H`. The same routine computes it for PATH
(from the two rim **centres** and their reconciled **normals**) and for
SURFACE (from the two rim **verts** of a cut ring and their **surface
tangents**, §6.2.3). Write the routine with generic arguments — two anchor
points `p0`, `p1` and two end directions `d0`, `d1`, each pointing the way its
handle leans. They have unit length but for the cases in points 4 and 5 below:

```
   fn handle_len(p0, d0, p1, d1) -> f32 {
       let dot = d0.dot(d1);
       let factor = if dot < 0.0 { 1.333333 + 0.583333 * dot } else { 1.333333 };

       let chord = p1 - p0;
       let hinge = d0.cross(d1);
       let length = if hinge.length_squared() > f32::EPSILON {
           (chord - hinge * (chord.dot(hinge) / hinge.length_squared())).length()
       } else {
           chord.length()
       };
       length * 0.5 * factor
   }
```

1. **Factor.** It is `1.333333` while the dot product is not negative, and falls linearly to
   `0.75` as the two directions become opposite.
2. **Length.** The part of the chord along the cross product of the two directions is
   dropped. That product is the hinge about which the strip bends, so a strip that is long
   along the hinge and shallow across it gets a short handle.
3. **Limit.** The part is dropped only if the squared length of the cross product is above
   `f32::EPSILON`, which is `2^-23` or about `1.19e-7`. For unit vectors that is an angle of
   more than about `3.45e-4` radians from parallel or from opposite. Nearer than that, the
   whole chord counts. BMesh measures from the line through `p0` and `p0 + hinge`, with both
   points in 32 bits. If the anchor is so far from the origin that adding the hinge does not
   change it, the whole chord counts there too. Nearer than that, the rounding of the sum tilts
   the line. In the example below, `α = 1e-3` gives a hinge of length `1e-3`. It is lost once the
   strip is moved by `2^16` along `x`.
4. **Zero direction.** If either direction is zero, the dot product and the cross product are
   zero. The factor is then `1.333333` and the whole chord counts.
5. **Direction that is not of unit length.** The normal `(n_x, n_y, 1)` of §6.2.1 goes in as
   it is. Its length, up to `√2`, then counts in both products. The dot product can fall below
   `-1`, where the factor is below `0.75`.

The caller multiplies the result by `smooth`, and puts the handle at
`smooth · H · direction` from its anchor. At `smooth = 0` the handles are on the anchors,
whatever `H` is.

The limit shows where the chord runs along the hinge. Under SURFACE, take a flat strip with
the rungs `(0, 0, 0)`–`(2, 1, 0)`, `(1, 0, 0)`–`(3, 1, 0)` and `(2, 0, 0)`–`(4, 1, 0)`, and
quads beyond its second rail that go on in the same plane but for an angle `α`. The chord has
the length `√5`. Its part across the hinge, which is the `x` axis, has the length 1. So at
`α = 1e-4` the handle is `√5` times as long as at `α = 1e-3`.

**Worked value (barrel fixture).** On the standard SURFACE fixture — a
hexagonal barrel (`k = 6`) whose ring radii are `[1.0, 1.5, 1.7, 1.5, 1.0]`
at `z = 0..4`, subdividing the interior band between ring 1 (`z = 1`,
radius 1.5) and ring 2 (`z = 2`, radius 1.7) — take the rung at angle 0:
`v_A = (1.5, 0, 1.0)`, `v_B = (1.7, 0, 2.0)`. Its surface tangents (§6.2.3)
are `tan_A ≈ (0.3511, 0, 0.9363)` and `tan_B ≈ (0.1483, 0, −0.9889)`, so
`dot ≈ −0.8739` (handles oppose), giving a factor of
`1.3333 − 0.5833 · 0.8739 ≈ 0.8236`. The chord has no part along
the hinge, so its length counts in full: `|v_B − v_A| = √(0.2² + 1²) ≈ 1.0198`
(the chord already lies in the tangents' plane). So `H ≈ 1.0198 · 0.5 ·
0.8236 ≈ 0.4199`, and at `smooth = 0.6` the handle offset magnitude is
`smooth · H ≈ 0.2520` along each tangent.

#### 6.2.2 PATH placement

PATH carries the strip's cross-section along one spline between the two rim centres. Each
level has a point on the spline and a **frame**, an orientation that turns as little as possible
from one level to the next. A rim vert keeps its place relative to the frame of its own rim. That
place, read in the frame of an inserted level, is where the vert would lie in that level's ring.
The new vert is the blend of the places so found for the two ends of its rung.

Write `resolu = N + 2` for the number of levels with the two ends. Level `i = 0` is rim A, level
`i = resolu − 1` is rim B, and `i = 1 .. N` are the inserted levels.

**Step 1 — the centre spline.** Form a cubic Bézier from the four control points

```
   center_A,
   handle_A = center_A + smooth · H · normal_A,
   handle_B = center_B + smooth · H · normal_B,
   center_B,
```

where `H = handle_len(center_A, normal_A, center_B, normal_B)` (§6.2.1.1). Sample it at the
`resolu` evenly spaced parameters `0, 1/(resolu − 1), …, 1`. This gives `path[i]` for each
level, with `path[0] = center_A` and `path[resolu − 1] = center_B`. If the four control points
are equal, every sample must be that same point to the last bit (*One centre*, below).

At `smooth = 0` the spline is the straight segment from `center_A` to `center_B`, and `path[i]`
lies at the smoothstep fraction `B(t) = t²(3 − 2t)` of it. For `cuts ≥ 2` the levels are
therefore not evenly spaced, as under SURFACE (§6.2.3).

**Step 2 — directions and frames.** Each level has a direction:

```
   dir[0]          = normal_A
   dir[resolu − 1] = −normal_B
   dir[i]          = normalize( normalize(path[i] − path[i−1]) + normalize(path[i+1] − path[i]) )
```

`normalize` gives the zero vector if the squared length is `1e-35` or less. No larger limit
applies, and no other direction takes the place of a zero one. The normal `(n_x, n_y, 1)` of
§6.2.1 is not normalised here.

- **Start.** Choose `frame[0]` so that its local `+Z` axis is along `dir[0]`. Any roll about
  that axis gives the same mesh, up to rounding, because step 3 uses only the rotation between
  two frames. No reference direction is needed, and a direction along a coordinate axis is no
  special case.
- **Turn.** `frame[i]` is `frame[i−1]` turned about `cross(dir[i−1], dir[i])` by the angle `θ`
  below. The rotation is applied in world space, after `frame[i−1]`. However small `θ` is, make
  the turn: skipping it misplaces a vert by about `θ` times its distance from the centre.
- **No turn.** If the cross product is zero by the limit of `normalize`, `frame[i]` is a copy
  of `frame[i−1]`.

| `a · b` | `θ` |
|---|---|
| not negative | `2·asin(min(1, \|b − a\| / 2))` |
| negative | `π − 2·asin(min(1, \|b + a\| / 2))` |

Here `a` and `b` are the two directions. The arc cosine of a 32-bit dot product is too coarse
near zero. For unit vectors `θ` is the angle between them. If one of them is a normal
`(n_x, n_y, 1)` it is not, and the result of this formula is what counts.

**Step 3 — carry the rim verts.** Let `s` be the level's shape size, which is 1 without a
profile (§6.3.1). For the rung from `v_A` to `v_B`:

```
   co_a = path[i] + s · R_A(v_A − center_A)       R_A = frame[i] · inverse(frame[0])
   co_b = path[i] + s · R_B(v_B − center_B)       R_B = frame[i] · inverse(frame[resolu − 1])
   new  = lerp(co_a, co_b, i / (resolu − 1))
```

Each end is read in the frame of its own rim. The blend uses the even fraction
`i / (resolu − 1)`, although the levels are not evenly spaced on the path.

If `s` is negative, the parts along the frame's local `X` and `Y` are multiplied by `s`, and the
part along its local `Z` by `|s|`. This is the only case in which the axis of `frame[0]` matters.

The result differs from LINEAR wherever a frame turns. On a folded strip `dir[0]` and
`dir[resolu − 1]` are the rim normals, which are not along the path, so the frames turn at
`smooth = 0` too. On `Fixture::folded_strip(4, 0.6)`, with the lower strip cut once at
`smooth = 0`, the first rung's vert is at `[-0.143, -0.224, -0.222]`.

**A normal that is not of unit length.** Take rail A `(0, 0, 0)`, `(1, 0, 0)`, `(2, w, 0)` with
`w = 2^-40`, and rail B `(5, -1, 0)`, `(5, 0, 0)`, `(5, 1, 0)`, with the faces created as in
§6.2.1's diagram. Both sums of rail A are short, and its normal is `(n_x, n_y, 1)` with the length
`√2`. At `cuts = 1` and `smooth = 0` the path runs along `x`, at a right angle to that normal. The
formula above gives `θ = 2·asin(√3 / 2)`, which is 120° rather than 90°. The new verts are at
`(3.25, -0.8062, -0.3062)`, `(3, 0, 0)` and `(2.75, 0.8062, 0.3062)`. The same normal also gives
the signs of §6.2.1, the handle's offset and both products of §6.2.1.1 at its own length.

**A path that doubles back.** At a large `smooth` the handles pass each other, and two
neighbouring segments of the path can be opposite. Their bisector is then zero, and neither the
turn to that level nor the turn from it is made. On a straight tube the order of the levels
changes at these values:

| `cuts` | The levels change order above | Directions above it, along the tube |
|---|---|---|
| 1 | never | `+`, `+`, `+` |
| 2 | `smooth = 26/9 ≈ 2.889` | `+`, `0`, `0`, `+` |
| 3 | `smooth = 88/27 ≈ 3.259` | `+`, `0`, `−`, `0`, `+` |

With more cuts the value falls toward `8/3`, where the spline itself begins to double back. In
exact arithmetic no frame turns on such a tube, and the verts stay on their rungs. A 32-bit
result does the same if the tube runs along a coordinate axis. With `cuts = 2` and `smooth = 4` the
tube of height 1 has its new rings at `z = 0.5926` and `0.4074`.

The two segments need not cancel to the last bit. The remainder is normalised, however short it
is. On a path along a coordinate axis the direction is then a unit vector along the path or
against it. On any other path rounding decides the direction, the frames turn to it, and the verts
can move by as much as the tube is wide. Two correct implementations can differ there, so a test
needs a path along a coordinate axis.

**Two opposite directions in succession.** The angle is `π`, but the cross product is zero, so
the frame is copied. It is not given a half turn. For `smooth ≥ 0` exact arithmetic gives no such
pair: neighbouring levels share a segment of the path, and neither direction can point against it.
Two kinds of input do give one:

- The remainder above can be a vector against the path next to one along it. A tube with its
  rails at `z = 0.08476257` and `z = 1.6855049`, `cuts = 2` and `smooth = 4` has the directions
  `+`, `−`, `−`, `+`.
- At a negative `smooth` the path can leave a rim backwards. The tube from `z = 0` to `z = 1`
  with `cuts = 7` and `smooth = -9` has the direction `+` at rim A and `−` at level 1.

If the two are opposite only up to rounding, the cross product is not zero, and rounding
decides the axis of a turn of nearly `π`.

**One centre.** If the two centres are equal and `between` is zero, as on a flat band between
two squares about one point, `H` is zero and all control points are equal. Every interior
direction is zero. No frame turns at any level, the last included, so on a flat band the
new verts are those of LINEAR at every `cuts` and `smooth`, with the same profile. The samples of
step 1 must be equal for this.

The centres must be equal as computed. If they differ only by rounding, the difference is
normalised like any other. Rounding then decides the direction of the path, and the verts can
move by about as far as the rails are from their centre.

**Rounding.** A direction comes from the difference of two path points. Its error is about the
rounding of the centres' coordinates divided by the gap between levels, and a vert moves by that
error times its distance from the centre. A long strip with close rails, far from the origin, can
therefore differ by more than the usual tolerance between two correct implementations. On
`Fixture::folded_strip(12, 1.3)` at `cuts = 2` the gap is 0.03. With its centres at `x = 0` BMesh
is within `2e-6` of the exact result, and with the strip moved so that they are at `x = 26` it is
`3e-4` off.

**Very large coordinates.** Step 3 as written gives finite positions at any size whose squares do
not overflow. BMesh reaches the same map through a reference triangle at each level, with legs of
length `s` along the frame's local `X` and `Y`, and in 32 bits that breaks down in two cases:

| Condition | BMesh's result |
|---|---|
| A rim centre is about `2^24 ≈ 1.68e7` or more from the origin along a leg of its triangle. Adding the leg to the centre then has no effect, and the triangle has no area. | The height over the triangle is divided by zero. The positions are NaN. |
| The section itself reaches about `2^24` from its centre. | The positions are finite and wrong. A tube about the `z` axis with verts at `(±2^24, ±2^24)` gets its new verts at `x = y = 1/3`. |

The first limit depends on how the sum rounds. Between `2^24` and `2^25`, 1 is lost when added to
every other 32-bit number, and from `2^25` on always. A leg that is oblique to the axes adds less
than 1 to each coordinate, and can be lost from about `2^23`. Distance along the normal alone gives
no NaN.

Below these limits the positions are finite, with an error of about `w · c · 2^-24`. Here `w` is how
far the section reaches from its centre, and `c` the largest coordinate of the path, the one along
the normal included. A tube with `w = 1` is placed as well as its own coordinates allow at any
distance along its axis. With `w = c = 2^13` the error is about 4, and with `w = c = 2^21` about
`2.6e5`. Oblique sections can have an error a few times larger.

#### 6.2.3 SURFACE placement

SURFACE places the new verts of each rung on a cubic Bézier of its own, from the rim vert `v_A`
to the rim vert `v_B`. No frames are used. The centre spline of §6.2.2 serves only as the line
of the profile's reference points (§6.3.3).

**Step 1 — per-rim surface tangents.** Estimate a unit **surface tangent**
at `v_A` and at `v_B` — the direction the surrounding surface leaves each
rim vert, pointing across the strip toward the other rail. It is
built from one vector for each face on each **rim edge** at the vert (§2.2). A named edge is never a
rim edge, even where it runs along a rail.

*The per-face primitive.* For one rim edge and one face incident to it,
compute the **in-face edge tangent**: the unit vector that lies in that
face's plane, is perpendicular to the rim edge, and points *into* the face
interior. Concretely it is `normalize(face_normal × edge_vector)`, with the
edge vector running from the edge's first vertex to its second in the face's
loop-winding order. The code below reverses both the edge vector and the
product, which gives the same vector:

```
   fn face_edge_tangent(rim_edge, face) -> Vec3 {
       let e = winding_ordered(rim_edge, face);   // v_first → v_second along the loop
       normalize( (e.v_first - e.v_second) × face.normal )
   }
```

**The face's stored normal is read**, not recomputed. A face with a stored normal of zero gives
a zero vector. So the mesh's face normals must be current before the call, or the tangents
come out zero and the strip gets the placement of `smooth = 0` (*A zero tangent*, below). The
operator does not refresh them.

*Which edges and faces count.* The tangents are computed for one pair of rims at a time. For
a rim vert `v` of the pair, take every rim edge at `v` (§2.2), and every face on each of
those edges. The edge can be one whose own list was discarded.

- **A named rail edge does not count.** It is not a rim edge, so the faces on it add
  nothing at either of its ends, whether they are strip faces or not. On a closed band with one rail
  edge named, each end of that edge has a single rim edge left.
- A face on two rim edges at `v` is added once for each.

Each face is **inner** or **outer** for the pair. It is inner if both of these hold:

- one of its sides joins two neighbours in the list of either rim. The last and first verts
  of a closed rim are neighbours, those of an open one are not;
- all its corners are on the two rims of the pair.

Every other face is outer. The test does not ask whether the face is a strip face:

| Face | For the pair |
|---|---|
| A strip face between the two rims | inner |
| A cap, whose corners are all on one of the rims | inner |
| A face beyond a rim with a corner on neither rim | outer |
| A face of the next strip, on a rail that the two strips share | outer, and a strip face |
| A strip face between the end of a piece and the branch vertex (§2.2), where the branch vertex is on neither list | outer, and a strip face |

*Summing.* Add the in-face edge tangents of the inner faces to `t_inner`, and those of the
outer faces to `t_outer`. The first row that applies gives the tangent at `v`:

| Faces found at `v` | `tan` |
|---|---|
| inner ones, and outer ones of which at least one is a strip face | `normalize( normalize(−t_outer) + normalize(t_inner) )` |
| at least one outer face | `normalize(−t_outer)` |
| inner ones only | `normalize(t_inner)` |

`t_outer` holds all outer faces in the first row too, not the strip faces alone. The
negation turns the outer sum from "out of the strip" to "across the strip toward the other
rail". In the second row the inner faces have no effect.

The table asks which faces are there, not whether their vectors are zero. `normalize` of a zero
vector is zero. So if the faces beyond a rail have stored normals of zero, the second row gives
a zero tangent, although the inner faces alone would have given one.

**A zero tangent.** There is no substitute direction. The handle at that vert stays on the
vert, and the other handle has the length that §6.2.1.1 gives for a zero direction:
`smooth · 1.333333 · |v_B − v_A| / 2`. If both tangents are zero, the samples are those of
`smooth = 0`. These inputs give one:

| Input | Where the tangent is zero |
|---|---|
| The faces that count have stored normals of zero, or no area | at their rim verts |
| An outer strip face on the same side of a straight rail as the inner face, and in the same plane | on the shared rail |
| A cap in the plane of the strip faces beside it | at the verts where the two in-face sums have the same length |

For the last row, take a flat band between the squares `(±1, ±1, 0)` and `(±3, ±3, 0)`, with a
cap in the smaller one. At `(1, 1, 0)` the strip faces give `(1, 0, 0)` and `(0, 1, 0)`, and the
cap gives `(−1, 0, 0)` and `(0, −1, 0)`. With `smooth = 0.7` and `cuts = 2` the
new verts on that rung are at `(1.3111, 1.3111, 0)` and `(2.0667, 2.0667, 0)`.

**A cap.** A band of four quads joins the square rails `(±1, ±1, 0)` and `(±1, ±1, 1)`, and
a quad closes the lower one. At `(1, 1, 0)` the strip faces give `(0, 0, 1)` twice and the
cap gives `(−1, 0, 0)` and `(0, −1, 0)`. All are inner, so the tangent is
`(−1, −1, 2) / √6`. At `(1, 1, 1)` it is `(0, 0, −1)`. With `cuts = 1` and `smooth = 1` the
vert on that rung goes to `(0.9344, 0.9344, 0.4705)`.

If a rim edge also had a face with a corner off both rims, both ends of that edge would take
the second row, and the cap would have no effect there. At the rim's other verts the cap
still counts.

**A shared rail.** Two bands join the square rails `(±1, ±1, 0)`, `(±2, ±2, 1)` and
`(±1, ±1, 2)`. At `(2, 2, 1)`, for the lower pair:

```text
   inner, the lower band's faces     t_inner = (-1, -1, -2) / √2
   outer, the upper band's faces     t_outer = (-1, -1,  2) / √2
   tan = normalize( (1, 1, -2)/√6 + (-1, -1, -2)/√6 ) = (0, 0, -1)
```

For the upper pair the two bands change places, and the tangent at the same vert is
`(0, 0, 1)`. A tangent is therefore stored for a vert and a pair, not for a vert alone. With
`cuts = 1` and `smooth = 1` the vert on the rung from `(1, 1, 0)` goes to
`(1.6136, 1.6136, 0.4489)`. The tangent at `(1, 1, 0)` is `(1, 1, 2)/√6`, from the lower
band's faces alone.

**A sum that cancels only nearly.** Where the vectors cancel in exact arithmetic, as in the
last two rows of the table under *A zero tangent*, rounding can leave a remainder. It is normalised like any other sum, so the
tangent is then a unit vector in a direction that rounding decides. The sum cancels exactly on
rails along the axes. On other flat strips beside a branch vertex, and on flat caps, it often
does not. A test on such input needs strips or rails that bend at the vert.

*When the tangents are read.* Every pair's tangents are computed and stored before the first
cut, so no pair reads faces that an earlier one has sliced.

The result, `tan_A` at `v_A` and `tan_B` at `v_B`, is the analogue of the endpoint vertex
normals that the SUBDIVIDE_EDGES §9.1 arc reads, but computed from face tangents at the rim.

**Step 2 — the cubic of a rung.** Build a cubic Bézier from

```
   v_A,
   handle_A = v_A + smooth · H · tan_A,
   handle_B = v_B + smooth · H · tan_B,
   v_B,
```

with `H = handle_len(v_A, tan_A, v_B, tan_B)` the shared handle length of
§6.2.1.1 (here fed the rung's two rim verts and their surface tangents
rather than PATH's centres and normals). Sample it at the `N + 2` evenly spaced
parameters, as in §6.2.2 step 1. The interior `N` samples are the positions of the
verts on this rung.

**Worked value (barrel fixture, `smooth = 0.6`, `cuts = 2`).** On the
§6.2.1.1 barrel — `k = 6`, radii `[1.0, 1.5, 1.7, 1.5, 1.0]`, subdividing the
interior band between ring 1 and ring 2 — the rung at angle 0 has
`v_A = (1.5, 0, 1.0)`, `v_B = (1.7, 0, 2.0)`. Its rims each carry one
surrounding band (band 0 below rim A, band 2 above rim B). Summing the
in-face edge tangents of the outer faces on each rim vert's two rim edges, and negating, gives
`tan_A ≈ (0.3511, 0, 0.9363)` and `tan_B ≈ (0.1483, 0, −0.9889)`. With
`H ≈ 0.4199` (§6.2.1.1) and `smooth = 0.6`, the handles are
`handle_A ≈ (1.5885, 0, 1.2359)` and `handle_B ≈ (1.7374, 0, 1.7508)`, and
the cubic sampled at the two interior parameters `t = 1/3, 2/3` lands the two
inserted ring verts at:

[![At each third of the barrel rung, the perpendicular bow is shorter than the gap from the SURFACE vertex to its LINEAR point.](../assets/illustrations/subdivide-edgering-bow-light.webp)](../assets/illustrations/subdivide-edgering-bow-light.webp)

*Both details show the angle-zero rung at the same scale, with radius
increasing to the right and z upwards. With two cuts, `smooth = 0.6`
and current face normals, each dot marks a new SURFACE vertex.
The heavy line measures the bow to the perpendicular foot on the
chord (ring). The dashes reach the LINEAR point at the same `t`
(cross). The ring lies below the cross at `t = 1/3` and above it
at `t = 2/3`.*

<details markdown>
<summary>Text diagram</summary>

```
   t = 1/3:   (1.59948, 0, 1.30874)
   t = 2/3:   (1.68442, 0, 1.68242)
```

</details>

LINEAR puts these verts at `(1.56667, 0, 1.33333)` and `(1.63333, 0, 1.66667)`, about 0.041
and 0.053 away. That distance has a part along the chord, from the spacing. The perpendicular
distance from the chord is about 0.037 and 0.047. With face normals of zero the verts are on the
chord, at `(1.55185, 0, 1.25926)` and `(1.64815, 0, 1.74074)`.

**Step 3 — assign.** Each interior level-`j` vert of this rung takes the `j`-th interior
sample. If `profile_shape_factor` is not zero, the sample is then moved along the line from the
level's reference point on the centre spline (§6.3.3).

**Spacing along the chord.** At `smooth = 0` both handles are on the rim verts, and the sample
at parameter `t` is the blend of the two ends at the smoothstep fraction
`B(t) = t²·(3 − 2t)`. The cubic is evaluated at `smooth = 0` too, so its samples are not those of
LINEAR:

| `cuts` | LINEAR's fractions | `B(t)` |
|---|---|---|
| 1 | `1/2` | `1/2` |
| 2 | `1/3`, `2/3` | `7/27 ≈ 0.259`, `20/27 ≈ 0.741` |
| 3 | `1/4`, `1/2`, `3/4` | `5/32 ≈ 0.156`, `1/2`, `27/32 ≈ 0.844` |

Each sample but the middle one moves toward its own rim, so the rows of faces next to the rims
are narrower than the rows between them. At `smooth > 0` the spacing changes as
well. §6.2.4 gives it for tangents along the rung, where the samples stay on the chord.

#### 6.2.4 Summary and degeneracies

| Mode | Inserted vert lands on | Diverges from LINEAR when |
|---|---|---|
| `LINEAR` | straight chord of its rung at `t_j` | — (baseline) |
| `PATH` | both ends of the rung, carried into the level's frame (§6.2.2 step 3) and blended | either rim normal is not along the line between the rail centres, at any `smooth`; or `cuts ≥ 2`, where the levels are not evenly spaced (smoothstep at `smooth = 0`) |
| `SURFACE` | a cubic for each rung, along the surface tangents at its two ends | `smooth > 0` and a tangent is not along the rung; or `cuts ≥ 2`, where the verts are not evenly spaced (smoothstep at `smooth = 0`) |

Special cases:

- **Strips on which a mode equals LINEAR.** The conditions differ:
  - **PATH** coincides with LINEAR at `cuts = 1` when both reconciled normals lie
    along the line between the rail centres, whatever `smooth` is: every
    minimum-twist frame is then identical. Two parallel planar rings facing each
    other, as on a tube, meet this. Being flat is not enough, nor are straight
    rails. On a flat strip:
    - a rail that bends within the strip's plane has a normal perpendicular to that
      plane, and PATH lifts verts out of it (§6.2.1);
    - a straight rail that takes the second sum has a normal at right angles to the
      rail, which is along the centre line only if the rail crosses that line at a
      right angle;
    - a straight rail whose Newell sum is rounding error of `1e-10` or more has a
      normal that the rounding decides.

    At `cuts ≥ 2` and `smooth = 0` the levels sit at the smoothstep fractions (§6.2.2 step 1),
    so PATH differs from LINEAR unless the two centres coincide. If they do, and the strip is
    flat, PATH equals LINEAR at every `cuts` and `smooth` (§6.2.2, *One centre*).
  - **SURFACE** stays on the chord line at every `smooth` if the tangents at both ends of
    each rung lie along it, as on a lone flat strip with rungs at right angles to straight
    rails. With slanted rungs the cubic leaves the chord even on a flat strip. So where each
    tangent points along the rung to the other end:
    - **`cuts = 1`** is LINEAR at every `smooth`. The two handles have the same length,
      so the sample at `t = 1/2` is the chord midpoint.
    - **`cuts ≥ 2`** has its samples on the chord line, at the fraction
      `B(t) + (9/8)·smooth·t·(1 − t)·(1 − 2t)` with `B(t) = t²(3 − 2t)`. At `smooth = 0`
      that is smoothstep, with the samples nearer their own rims than LINEAR's. A larger `smooth`
      moves them toward the middle. At `smooth = 8/9` the fraction is `t`, as in LINEAR, and
      above that the samples are nearer the middle than LINEAR's. The levels of PATH on a
      straight tube follow the same formula.

  A lone flat strip with rungs at right angles to straight rails therefore tests neither
  mode's placement off the chord (§7).
- **Degenerate rim ring.** A rim whose Newell sum has a length below `1e-10` takes
  the second sum of §6.2.1, which is at right angles to the ring's segments rather
  than along the centre line. If that sum is short too, the normal is
  `(n_x, n_y, 1)` or `(0, 0, 1)`. PATH uses the first of these at its own length, in
  the handles and in the turn (§6.2.2). A collinear rim does not always get there, since
  the rounding of its Newell sum can exceed the limit.
- **Zero tangent (SURFACE).** The handle stays on its vert (§6.2.3). Stored face normals
  that were never computed have this effect on every rung.
- **Zero or opposite directions (PATH).** The frame is not turned (§6.2.2 step 2).
- **One inserted ring (`cuts = 1`).** Under SURFACE the sample at `t = 1/2` can be the chord
  midpoint even at `smooth > 0`. This is so when the two handle offsets add to zero.
  If they are off the chord, the samples at `cuts ≥ 2` still leave it. PATH's middle vert moves with the turn
  of the frame.

These two non-linear modes change only positions, so the element-count
deltas are exactly the §4.1 / §6.1.3 LINEAR deltas; only the inserted
verts' coordinates differ, and the canonical comparison must therefore be
position-sensitive (the bucket-by-quantized-position canonical form of
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) is, within the position
quantum). Positions need a tolerance (§7).

### 6.3 `profile_shape` / `profile_shape_factor` — the profile amplitude

The profile scales each inserted ring about the strip's centre path. `profile_shape_factor` is
the amount, and `profile_shape` selects the curve by which it grows from the rims to the middle
of the band. Each level has one scalar, its `shape_size`. It is 1 at the rims, and differs from 1
on the inserted levels if the factor is not zero.

`smooth` and the profile are independent. `smooth` shapes the curves of §6.2 on which the verts
are placed, and the profile then scales the result. With `smooth = 0` the profile still moves the
verts. With a factor of zero this section does nothing, and the placement is that of §6.2.
Like the modes, the profile writes positions only. The layers keep the values of §6.1.4.

#### 6.3.1 The per-level shape-size cache

Before any vert is placed, the operator precomputes one scalar per level,
`shape_size[i]` for `i = 0 .. resolu − 1` (recall `resolu = cuts + 2`,
§6.2.2). When `profile_shape_factor = 0` the whole cache is skipped and
every level behaves as `shape_size = 1.0`. Otherwise each level's scalar is
the composition of three conceptual stages: a **symmetric tent** of the
level's fraction across the band, the chosen **falloff curve** applied to
that tent height, and an **amplitude blend** that drives the result off
unity by the factor.

- **Tent.** The level fraction `u = i / (resolu − 1)` runs `0 → 1` across
  the band. Fold it about its midpoint into a symmetric tent that is `0`
  at both rims and `1` at the band centre:

  `tent = 1 − 2·|0.5 − u|`

  On `u ∈ [0, 1]` this is already non-negative (it never dips below zero),
  so no clamp is needed — this is the same tent the sibling
  `subdivide_edges` magnitude uses
  ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §9.1.3).
- **Falloff curve.** Shape the tent height through the selected
  `profile_shape` curve (§6.3.2): `shaped = falloff_curve(profile_shape, tent)`.
- **Amplitude.** Blend the shaped height off unity by the factor:
  `shape_size = 1 + shaped · profile_shape_factor`.

As an illustrative one-level evaluation:

```
   fn shape_size_at(level_i, resolu, profile_shape, profile_shape_factor) -> f32 {
       let u = level_i as f32 / (resolu - 1) as f32;   // level fraction, 0..1
       let tent = 1.0 - 2.0 * (0.5 - u).abs();          // symmetric, 0 at rims, 1 at centre
       let shaped = falloff_curve(profile_shape, tent); // §6.3.2 curve
       1.0 + shaped * profile_shape_factor              // amplitude off unity
   }
```

Levels at the same distance from the two rims have the same `shape_size`. With `cuts = 2` both
inserted levels have the tent height `2/3`. The middle level of an odd number of cuts has the
height 1.

A positive factor gives inserted levels a `shape_size` above 1, and a negative one a
`shape_size` below 1. The factor has no limits. Below `-1` the size can be negative, which puts
the ring on the other side of the centre path (§6.3.3).

#### 6.3.2 The falloff curve family

`profile_shape` selects which curve maps the tent height `tent ∈ [0, 1]`
to the shaped height. Each of the six maps `[0, 1]` into `[0, 1]`, rises all the
way, and takes 0 to 0 and 1 to 1. Only the multiplication by the factor (§6.3.1) can
give more than 1. This is the same falloff-curve family that
shapes the off-chord magnitude in `subdivide_edges`
([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §9.1.3); the curves are
identical functions, only the quantity they shape differs (there, the arc
magnitude; here, the per-level shape-size). Each is a pure scalar function
`falloff_curve(shape, v) -> v'` of one input `v ∈ [0, 1]`:

| `profile_shape` | Curve `v' = f(v)` | Character |
|---|---|---|
| `SMOOTH` (default) | `3v² − 2v³` | Smoothstep — gentle S, flat at both ends |
| `SPHERE` | `√(2v − v²)` | Bulges hard early — the upper quarter-circle |
| `ROOT` | `√v` | Rises fast then flattens |
| `SHARP` | `v²` | Stays low then rises — a sharp peak |
| `LINEAR` | `v` | Identity — the tent passes through unchanged |
| `INVERSE_SQUARE` | `v·(2 − v)` | Eased rise, like a downward parabola arc |

```
   shaped height against tent height v

   P SPHERE   R ROOT   I INVERSE_SQUARE   M SMOOTH   L LINEAR   S SHARP
   * all six. Where traces meet, one letter is drawn.

   1 ┤                                       PPPPPPPPPRR*
     │                                PPPPPPPIIIIRRRRRLS
     │                          PPPPPP IIII  RRRR LLLSS
     │                      PPPP    III  RRRR   LL  S
     │                   PPP     III RRRRMM  LLL   S
     │                PPP     IIIRRRR  MM  LL    SS
     │              PP      IRRRR    MM LLL     S
     │           PPP      RRR       M LL      SS
     │          P      RRR        MMLL      SS
     │        PP    RRRI        MML        S
     │       P    RRII        LML        SS
     │     PP   RR I        LMM        SS
     │    P   RR II      LLMM        SS
     │   P  RR II      LL M        SS
     │  P RR  I     LLL MM       SS
     │   R  II    LL  MM      SSS
     │ PR  I   LLL  MM     SSS
     │ R  I  LL   MM    SSS
     │  IILLL  MMM  SSSS
     │ ILL MMMMSSSSS
   0 ┤*MMMMSSS
     └───────────────────────────────────────────────────
      0                       1/2                       1
```

The order from the top changes along the axis:

| `v` | `SPHERE` | `ROOT` | `INVERSE_SQUARE` | `SMOOTH` | `LINEAR` | `SHARP` |
|---|---|---|---|---|---|---|
| `0.25` | `0.661` | `0.5` | `0.4375` | `0.1563` | `0.25` | `0.0625` |
| `0.5` | `0.866` | `0.707` | `0.75` | `0.5` | `0.5` | `0.25` |
| `0.75` | `0.968` | `0.866` | `0.9375` | `0.8438` | `0.75` | `0.5625` |

At `cuts = 1` the only inserted level has `v = 1`, so all six curves give the same mesh.

`LINEAR` here is the **identity falloff** (the tent passes straight
through) — distinct from `interp_mode = LINEAR`, which is about chord
placement. The default `SMOOTH` is the same polynomial as the smoothstep fraction
`B(t)` of §6.2.3. Here its argument is the tent height, and there the level
parameter.

#### 6.3.3 How the shape-size is applied (per interp_mode)

The rim levels are not touched. On the inserted levels, `i = 1 .. cuts`, the three modes use
`shape_size[i]` as follows. With several pairs, the centres are those of the vert's own pair
(§6.2.1).

- **`LINEAR` and `SURFACE`** scale the vert's offset from a reference point on the strip's centre
  path. Let `placed_co` be the vert's position from the mode's own placement:

  ```
     final_co = ref_co[i] + shape_size[i] · (placed_co − ref_co[i])
  ```

  - For **LINEAR**, `ref_co[i]` is `(1 − t_i)·center_A + t_i·center_B` with
    `t_i = i / (resolu − 1)`.
  - For **SURFACE**, `ref_co[i]` is `path[i]`, the sample of PATH's centre spline (§6.2.2 step 1)
    with the same `smooth`. The rim normals and the handle length of that spline are needed only
    for this, and only if the factor is not zero. At `smooth = 0` the reference point and the
    vert are both at the smoothstep fraction `B(t_i)`, one on the centre line and one on the rung.

  A size above 1 moves the vert away from the centre path, and a size below 1 toward it. There
  is no clamp: a negative size puts the vert on the other side. The
  reference is not on the vert's own rung, so LINEAR's verts move too. A rung that lies on the
  centre line is not moved.

- **`PATH`** uses `shape_size[i]` as the `s` of §6.2.2 step 3. The carried section is scaled
  about `path[i]`, the height over its plane included.

#### 6.3.4 Worked shape-size values (`cuts = 2`)

For `cuts = 2` (`resolu = 4`, levels `0..3`) the tent heights are
`[0, 2/3, 2/3, 0]` (the two interior levels share `2/3` by symmetry,
§6.3.1). Applying each falloff curve to `v = 2/3 ≈ 0.6667` gives the
interior shaped height, then `shape_size = 1 + shaped · profile_shape_factor`:

| `profile_shape` | `f(2/3)` | `shape_size` at `factor = 0.5` | at `factor = −0.5` |
|---|---|---|---|
| `SMOOTH` | `3·(4/9) − 2·(8/27) ≈ 0.7407` | `1.3704` | `0.6296` |
| `SPHERE` | `√(4/3 − 4/9) ≈ 0.9428` | `1.4714` | `0.5286` |
| `ROOT` | `√(2/3) ≈ 0.8165` | `1.4082` | `0.5918` |
| `SHARP` | `(2/3)² ≈ 0.4444` | `1.2222` | `0.7778` |
| `LINEAR` | `2/3 ≈ 0.6667` | `1.3333` | `0.6667` |
| `INVERSE_SQUARE` | `(2/3)·(4/3) ≈ 0.8889` | `1.4444` | `0.5556` |

**Worked positions: a cylinder under LINEAR.** Take a closed
band whose two rim rings are the unit `k`-gons at `z = 0` and `z = h`. The two rim centres are
`center_A = (0, 0, 0)` and `center_B = (0, 0, h)`, so the strip's centre
axis is the `z`-axis segment between them. For `cuts = 2` the LINEAR
reference points are `ref_co[1] = (0, 0, h/3)` and `ref_co[2] = (0, 0, 2h/3)`
(the `t_i = 1/3, 2/3` lerps of the two centres).

Take the rung at angle 0, `v_A = (1, 0, 0)`, `v_B = (1, 0, h)`. Its phase-one
even-spacing (placed) interior verts are `placed[1] = (1, 0, h/3)` and
`placed[2] = (1, 0, 2h/3)`. The displacement vector at each level is
`placed − ref_co = (1, 0, 0)` — purely radial (the `z` components cancel),
pointing straight out from the centre axis. Applying
`final = ref_co + shape_size · (placed − ref_co)` with the `SMOOTH`
`shape_size = 1.3704` (`factor = 0.5`, table above):

[![Both interior radii increase by the same amount while the heights stay at h/3 and 2h/3.](../assets/illustrations/subdivide-edgering-radius-light.webp)](../assets/illustrations/subdivide-edgering-radius-light.webp)

*This section through the centre axis and the rung at angle zero
uses `h = 2`. Follow the dashes from each ring on the axis through
the LINEAR placement at radius 1 (cross) to the new vertex at
radius ≈ 1.3704 (dot). The SMOOTH profile with factor 0.5 moves
both vertices outwards at fixed heights. The solid rung joins
the four dots. Both rim endpoints stay at radius 1.*

<details markdown>
<summary>Text diagram</summary>

```
   level 1:  (0,0,h/3)  + 1.3704·(1,0,0) = (1.3704, 0, h/3)
   level 2:  (0,0,2h/3) + 1.3704·(1,0,0) = (1.3704, 0, 2h/3)
```

</details>

At `factor = 0` the same verts stay at radius 1. With `factor = -0.5` they are at radius
`0.6296`. The `z` coordinate does not change, because the rung is parallel to the centre
axis.

#### 6.3.5 Testing the profile

The profile changes positions only. Compare each result with the same call at
`profile_shape_factor = 0`, and check that a vert moved. A rung that passes through the
reference points is not moved by any factor. To tell the curves apart use `cuts ≥ 2`, since
at `cuts = 1` they agree (§6.3.2). Two cuts are enough: the six values of `f(2/3)` in §6.3.4
differ.

### 6.4 `faces.out` output slot

`faces.out` lists, in the mesh's storage order
([`../BMESH.md`](../BMESH.md) §3, *Storage order*), all strip faces (§2.2) and all faces
that slicing made from them. A strip of `k` faces gives `(cuts + 1)·k`. The order in which the faces were made
does not matter. On a mesh with free slots a new face can come before the faces that
were there.

A strip face that was not sliced is listed too, for instance one with no rim edge, or one
between two rims whose pair was skipped. If no pair was subdivided, the list is empty.

**`cuts = 0`.** No element is made, moved or reordered, in any mode. A pair that passes the
test of §2.2 still counts as subdivided, so the list then holds every strip face of the
call. On an open strip of three quads it is the three quads. If no pair passes, or no edge is
named, the list is empty.

---

## 7. Equivalence and testing

Two subdivide-edge-ring implementations are compatible if they give the same mesh in the
same storage for every input. The slot of every vertex, edge and face, the stored ends of
every edge, the disk and radial cycles, each face's first corner and the order of
`faces.out` all follow from the input by §2.2, §2.3, §3.1, §4.2 and §6.4. A test compares them
by slot. Isomorphism ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)) is the weaker test
of the topology alone.

With three or more rims, BMesh's choice of rim A follows memory addresses (§2.2), so its
result is not fixed. A test there lists the results BMesh can have and requires one of
them, by slot. It can get them from BMesh by choosing the addresses of the rim records:
free blocks of a record's size in a chosen order just before the call.

Positions are compared with a tolerance. Core cut verts are a
single lerp at `t = 0.5`; for `interp_mode = LINEAR`, `smooth = 0` the
result is bit-stable up to the canonical position quantum. The other modes and the
profile need a tolerance. Under PATH it has to grow with the size of the strip and its distance
from the origin, and shrink with the gap between levels (§6.2.2, *Rounding*).

Strong A/B cases to cover (building on the fixtures in
`bmesh-compat-tests/src/fixtures.rs`):

- **Open quad strip, single ring, `cuts = 1`.** A `1 × k` strip of quads,
  every rung named. Pins the two rims of §2.2, §3 per-rung midpoint, and §4 straight-cross fill: `k` strip quads
  → `2k` quads, the new ring running down the middle. This is the
  foundational scaffold.

- **Closed quad band, single ring.** A band of quads closing on itself,
  every rung named. Pins two closed rims and the
  wrap-around connecting edge of §4.1.

- **Strip ending at a non-quad.** A quad strip capped by a triangle or
  n-gon, with only the shared side named. Pins that the cap is not sliced (§2.2).

- **Strip with a triangle that has two named sides.** At the end of the strip, and
  between two quads with its apex on either rail. Pins §4.2 for triangles, and the cut
  order of two rungs at one vertex of rim A (§3.1).

- **An unnamed edge between the rails, and a named edge outside every pair.** The first
  is cut and the second is not (§3.1).

- **Storage order.** Faces starting at each corner, rail edges stored in another order
  and from the other end, rungs stored in both directions, and a mesh with free slots.
  Pins §3.1, §4.2 and §6.4 by slot.

- **Layers.** Give every face and edge its own value in a numeric and a string layer, and
  every face its own material index. Make some faces smooth and others not, one rung a seam and
  another sharp. Use `cuts` 1 and 3, a strip triangle, and a mesh with free slots, where a new
  edge must hold the defaults and not what the slot held before (§4).

- **Blended layers.** Put a float layer on the vertices and one on the corners, with different
  values at the two ends of each rung. Use `cuts = 2` under PATH, under SURFACE, and under LINEAR
  with a profile (§6.1.4). Check in at least one case that a vert moved along its rung. Without
  such a move, a blend by final place gives the same value.

- **Two separate strips, and two strips that share a rail.** Pins the pairs of §2.2. With
  two strips, BMesh can give up to four results.

- **Rims that are not the two rails of one strip.** The rows of the second table of §2.2.
  Run those that are cut in every mode, and compare positions and `faces.out` as well as slots. Under SURFACE
  at `smooth > 0`, cover a rail that two strips share, a piece beside a branch vertex, and a
  cap. Each has a row of its own in the face table of §6.2.3. The first two then take the
  blend, and the cap adds to the inner sum. A named rail edge has an effect only where the
  faces on it have another tangent than those on the next rim edge: faces beyond the rail, or
  a band that flares. Bend the strips, so that no blend cancels.

- **`cuts = 0`.** On a strip whose pair is joined and on one whose pair is not. The mesh is
  the same and `faces.out` differs (§6.4).

- **`interp_mode = PATH` and `SURFACE` on a strip that bends.** Compare positions, and check
  that a vert moved from its place under LINEAR. The two modes need different strips, and a lone
  strip of rectangles moves no vert off its rung in either (§6.2.4).
  - **PATH** needs a rim normal that is not along the line between the rail centres, as on a
    strip whose rungs turn about its length. Unless the test is about the second sum or the
    rounding of the first, avoid straight rails (§6.2.1). Run `smooth` 0 and above.
  - **SURFACE** needs `smooth > 0`, current face normals and a tangent that is not along its
    rung: slanted rungs, twisted quads, a cap, or a neighbouring band on a tube whose radius
    changes. Use `cuts ≥ 2`. The spacing alone already differs from LINEAR there, so check the
    move against the same call at `smooth = 0`.

- **Input on which a direction is degenerate.** Each of these has a rule of its own, and
  positions that no other rule gives:
  - a rim normal `(n_x, n_y, 1)` on either rim and on both (§6.2.2, example);
  - a tangent of zero at one end and at both (§6.2.3);
  - directions just under and just over the limit of §6.2.1.1, with a chord that has a part along
    their cross product;
  - a straight tube at `smooth = 4` with two and three cuts, and a flat band about one centre
    (§6.2.2).

- **`cuts ≥ 2` open strip and closed band.** The §6.1 multi-ring band:
  `cuts = N` inserts `N` parallel rings, splitting the strip into `N + 1`
  quad rows (`(N + 1)·k` quads). Pins the §6.1.1 multi-cut of each rung
  into `N + 1` segments, the §6.1.2 level-aligned ladder fill (level `j`
  on one rung pairs with level `j` on the next), and the §6.1.3
  element-count deltas (open: `N` times the §4.1 open deltas; closed: `N`
  times the §4.1 closed deltas, with the wrap-around cut closing each of
  the `N` rings). An open `1 × 3` strip at `N = 2` lands 16 V / 24 E /
  9 F; a closed `k = 4` band at `N = 3` lands 20 V / 36 E / 16 F.
