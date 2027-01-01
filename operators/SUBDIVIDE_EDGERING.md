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
| `cuts` | int | `1` | Number of new parallel rings to insert between the strip's two rim rings. `cuts = 1` (the core) inserts a single midpoint ring; `cuts = N` inserts `N` evenly-spaced rings (§6.1). `cuts = 0` changes no element, but `faces.out` is filled as for any other value (§6.4). |
| `interp_mode` | enum | `LINEAR` | How the new ring verts are positioned across the strip: `LINEAR` (straight chord), `PATH` (follow the strip's edge path), `SURFACE` (a smoothed surface estimate). The core uses `LINEAR`. Separate parity row (§6.2). |
| `smooth` | float | `0.0` | Bulge factor applied to the inserted rings — pushes the new rings off the flat chord toward a rounded profile. At `0.0` (the core) the rings stay on the straight chord. Separate parity row (§6.2). |
| `profile_shape` | enum | `SMOOTH` | The falloff curve shaping the per-level profile amplitude across the cut span (§6.3.2). Active whenever `profile_shape_factor ≠ 0` — independent of `smooth` (§6.3). |
| `profile_shape_factor` | float | `0.0` | The profile's amplitude — how much the intermediate rings are pushed out (positive) or pinched in (negative) relative to the band's rims (§6.3). No effect at `0.0`. Separate parity row (§6.3). |

The operator emits one output buffer:

- `faces.out` — every strip face, sliced or not, and every face sliced from one, in
  storage order. It is empty if no pair was subdivided (§6.4).

For the **core** this guide develops, the relevant parameters are `edges`
and `cuts` (held at `1`), with `interp_mode = LINEAR`, `smooth = 0`, and
the profile parameters at their no-op defaults.

**BMOP input — the `edges` slot is the resolved rung set, not a seed.**
At the operator (BMOP) level the `edges` slot must already contain the
**full set of rung edges** that make up the ring(s) to cut. The operator
does *not* auto-trace a ring outward from a single seed edge: handing it one
interior rung leaves the mesh untouched, because only a face with at least two
named sides is part of a strip (§2.2). The ring **trace** of
§2.1 — growing the rung set from a seed by the radial-walk-across-quads — is
the job of the *interactive* tool (BMesh's ring-mode loop walker) that
*populates* the slot before invoking the BMOP; it is not part of the BMOP
itself. So a parity implementation of the BMOP takes the resolved rung set as
its input. (A higher-level "subdivide the ring through this one edge" entry
point would compose the §2.1 walk in front of this operator.) The §2.1
trace is documented here both because the walker is the same one
[`bridge_loops`](BRIDGE_LOOPS.md) leans on and because an implementation that
*also* wants the one-seed convenience entry point needs it.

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

A new vert `m` is inserted at `0.5·(a.co + b.co)` (the chord midpoint —
`smooth` and the profile parameters displace it off the chord per §6.3,
but at their defaults it stays on the straight segment). The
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
   m0 ─── m1 ─── m2 ─── m3        ← the new cut ring (verts only so far;
   │      │      │      │            the connecting edges come in phase two)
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
is measured from the rung's second stored endpoint, which decides what a layer
that does not interpolate holds (§6.1.1).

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
`faces.out`. One of each two is the source quad's own face (§4.2). Each fill quad inherits its source strip quad's per-face
customdata verbatim (the one-source-per-fragment copy, like
[`DUPLICATE.md`](DUPLICATE.md) §4 and
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §7.2); the new connecting edge
`m_i–m_{i+1}` and its loops take copied/default attributes the way any
face-split's new edge does.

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
centre path or a tangent-matched per-ring cubic, and `smooth` / the profile
parameters (§6.3) bulge it off the chord. At this core's `cuts = 1`, SURFACE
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
band into `N + 1` rows of quads. The §2 ring trace is unchanged (the
rung set is the same); §3's per-rung split becomes the multi-cut split;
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
`e_i` and `e_{i+1}`. After the multi-cut, `Q` is a `(2N + 4)`-gon: it
keeps its 4 original corners and picks up `N` midpoints on *each* of its
two bounding rungs — both `e_i` and `e_{i+1}` are multi-cut, so the gon
order tracks both rungs' cuts: `4 + 2N` corners. Its loop cycle reads
down one rung (its `N` midpoints), across the far rail edge, back up the
other rung (its `N` midpoints), and across the near rail edge —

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
(§4.2) toward the other. This turns the `(2N + 4)`-gon into `N + 1` quads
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
single-cut fill: one ring, `2k` quads.) Each fill quad inherits its
source strip quad's per-face customdata verbatim — the same
one-source-per-fragment copy §4 uses — and each new connecting edge and
its loops take copied/default attributes the way any split-face-make-edge
new edge does.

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
quantum, but not always bit for bit when `N > 1`. The `smooth` / profile
bulge (§6.3) and the non-linear interp modes (§6.2) are what introduce the
displacement that needs tolerances — and the `N`-row band is where that bulge
does its most visible work, bowing the intermediate rings outward into a
rounded cross-section.

### 6.2 `interp_mode` — LINEAR vs PATH vs SURFACE

`interp_mode` chooses **how the inserted ring verts are positioned across
the strip**. It is a *positions-only* parameter: it never changes the
topology of §3–§4 (which rungs are split, how each strip quad is sliced
into rows). All three modes act on the *same* inserted verts the §6.1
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
  the other two modes deviate from. PATH equals it only at `cuts = 1`, and only
  when both rim normals lie along the line between the rail centres (§6.2.4).
  SURFACE equals it at `cuts = 1` with `smooth = 0`, and at any `smooth` if the
  tangent at each end points along the rung to the other end. At `cuts ≥ 2` and `smooth = 0` both re-space the interior
  verts by smoothstep.
- **`PATH`** routes the inserted rings along the strip's **bent centre
  path**, rotating each ring's cross-section to follow the path's turning
  so the rings stay square to a folded strip rather than chording across
  the fold. PATH diverges from LINEAR when either rim normal is not along the line
  between the rail centres, *even at `smooth = 0`*: the divergence comes from the
  rim-ring orientations, not from a bulge amount (§6.2.2). A flat strip can have
  such a normal too (§6.2.4).
- **`SURFACE`** pulls each inserted ring onto a **smooth cubic that meets
  the two rim rings tangentially**, giving a rounded cross-section. At
  `smooth = 0` the cubic collapses onto the chord *line* (no off-chord
  bulge), but it is only *exactly* LINEAR for `cuts = 1`: the cubic's
  smoothstep parameterization re-spaces interior samples, so for `cuts ≥ 2`
  the verts stay on the chord line but bunch toward the centre — *near*, not
  exactly, LINEAR. The off-chord bulge proper scales with `smooth` and is a
  no-op at the default (§6.2.3).

This distinction — **PATH bows the ring *off* the chord at `smooth = 0`,
SURFACE does not** — is the single most load-bearing fact for an
implementation and for testing: a PATH/LINEAR divergence is observable on a
folded strip with no smoothing at all, whereas SURFACE's only `smooth = 0`
deviation is an *in-line* re-spacing of interior verts along the chord
(smoothstep parameterization, present for `cuts ≥ 2` but vanishing at the
`cuts = 1` midpoint), and its *off-chord* bow needs `smooth > 0` (§6.2.3).

Both non-linear modes share the same two pieces of per-strip setup
(§6.2.1) before they place anything. Throughout, "rim ring" means a rail
(§2); the inserted level-`j` "cut ring" runs between the rails.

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

        rail A                         normal_A (reconciled: points toward B)
       (rim ring) ●··center_A          ↘
                   \                      ↘
                    \   centre path        ●··· inserted rings ride here
                     \    (curves)        ↗       (PATH / SURFACE)
                      \                 ↗
        rail B    ●··center_B   normal_B (reconciled: points toward A)
       (rim ring)
```

The centre-path endpoints (`center_A`, `center_B`) and reconciled normals
(`normal_A`, `normal_B`) are the only per-strip quantities PATH and SURFACE
need beyond the inserted verts themselves.

#### 6.2.1.1 The Bézier handle length `H`

Both non-linear modes build cubic Béziers whose end tangents are scaled by a
single shared **handle length** `H`. The same routine computes it for PATH
(from the two rim **centres** and their reconciled **normals**) and for
SURFACE (from the two rim **verts** of a cut ring and their **surface
tangents**, §6.2.3). Write the routine with generic arguments — two anchor
points `p0`, `p1` and two **unit** end directions `d0`, `d1` (each already
pointing the way its handle will lean):

```
   fn handle_len(p0, d0, p1, d1) -> f32 {
       let dot = d0 · d1;

       // Base factor: 4/3 ≈ 1.333333, the classic cubic-Bézier handle
       // length that best approximates a quarter-circle blend when the two
       // handles are parallel. When the directions point *into* each other
       // (dot < 0) the factor is eased down toward 3/4 so a tight fold does
       // not overshoot:
       let mut fac = 4.0 / 3.0;
       if dot < 0.0 {
           let t = 1.0 + dot;            // t = 1 at dot = 0, t = 0 at dot = -1
           fac = fac * t + 0.75 * (1.0 - t);   // lerp 4/3 → 3/4 as dot: 0 → -1
       }

       // Length: the chord p0→p1, but measured only *in the plane spanned by
       // the two directions* — the component of the chord along the axis
       // perpendicular to both (the fold's hinge axis) is discarded. So a
       // strip that is long in the hinge direction but shallow in the bend
       // plane gets a small handle, matching the shallow bow it should make.
       let axis = d0 × d1;
       let len = if |axis|² > epsilon {
           // perpendicular distance from p1 to the line through p0 along axis
           dist_point_to_line(p1, line(p0, axis))
       } else {
           // d0 ∥ d1 (no bend plane): fall back to the full chord length
           |p1 - p0|
       };

       (len * 0.5) * fac
   }
```

Three load-bearing details, each verified against the oracle below:

1. **The magic constants are `4/3` and `3/4`, blended by `t = 1 + dot`.**
   `fac` is `4/3` for any `dot ≥ 0` (handles not opposed) and slides linearly
   down to `3/4` as `dot → −1` (handles fully opposed). Reproduce the blend
   exactly; an implementation that always uses `4/3`, or that clamps
   differently, mis-scales every fold whose end tangents oppose.
2. **The length is the *bend-plane projection* of the chord, not the raw
   chord.** Removing the component along `d0 × d1` is what makes `H` track the
   *bow* rather than the *span*. When the two directions are parallel
   (`d0 × d1 ≈ 0`) there is no bend plane and the projection is undefined, so
   the routine falls back to the full chord length `|p1 − p0|`.
3. **`H` is then multiplied by `0.5` and by `fac`, and — at the call site —
   by `smooth`.** The handle offset a mode finally applies is
   `smooth · H · d`. So `H` is purely a length; `smooth` is what turns the
   bow on. At `smooth = 0` the handle offset is zero regardless of `H`, which
   is why `H` never affects the `smooth = 0` geometry of either mode (PATH's
   straight-chord spline, SURFACE's chord-line samples).

**Worked value (barrel fixture).** On the standard SURFACE fixture — a
hexagonal barrel (`k = 6`) whose ring radii are `[1.0, 1.5, 1.7, 1.5, 1.0]`
at `z = 0..4`, subdividing the interior band between ring 1 (`z = 1`,
radius 1.5) and ring 2 (`z = 2`, radius 1.7) — take the rung at angle 0:
`v_A = (1.5, 0, 1.0)`, `v_B = (1.7, 0, 2.0)`. Its surface tangents (§6.2.3)
are `tan_A ≈ (0.3511, 0, 0.9363)` and `tan_B ≈ (0.1483, 0, −0.9889)`, so
`dot ≈ −0.8739` (handles oppose) and `t = 1 + dot ≈ 0.1261`, giving
`fac ≈ (4/3)(0.1261) + (3/4)(0.8739) ≈ 0.8236`. The bend-plane-projected
chord length here equals the full chord `|v_B − v_A| = √(0.2² + 1²) ≈ 1.0198`
(the chord already lies in the tangents' plane). So `H ≈ 1.0198 · 0.5 ·
0.8236 ≈ 0.4199`, and at `smooth = 0.6` the handle offset magnitude is
`smooth · H ≈ 0.2520` along each tangent.

#### 6.2.2 PATH placement

PATH builds a single **centre spline** for the whole strip, attaches a
**minimum-twist orientation frame** to each level of the spline, materialises
each frame as a small **reference triangle** planted at that level's centre,
and then transports each inserted vert into its level's triangle by a
**triangle-to-triangle affine map**. The cross-section is carried along the
path and rotated to follow the path's turning.

The single most important correction to make over a naïve reading: the
transport in step 3 is **not** a hand-rolled "rigid reframe of the bare rung
endpoint" — it is the specific triangle-correspondence map of step 3 below,
fed by a frame whose **roll** is fixed by a particular axis/up convention in
step 2. Both the roll convention and the triangle map are load-bearing: get
either wrong and the inserted ring verts land off the oracle even though the
topology, the spline, and the rim verts all still match. (An implementation
that framed the path with an arbitrary shortest-arc rotation onto `dir[0]`
and then rigidly re-planted each endpoint will diverge precisely here — see
the "two pitfalls" note at the end of this section.)

Throughout, write `resolu = N + 2` for the number of levels including the two
ends, so levels run `i = 0 .. resolu − 1`, with `i = 0` the A end, `i = resolu − 1`
the B end, and `i = 1 .. N` the inserted (interior) levels.

**Step 1 — the centre spline.** Form a cubic Bézier from the four control
points

```
   center_A,
   handle_A = center_A + smooth · H · normal_A,
   handle_B = center_B + smooth · H · normal_B,
   center_B,
```

where `H = handle_len(center_A, normal_A, center_B, normal_B)` is the shared
handle length of §6.2.1.1 — the bend-plane-projected centre-to-centre
distance, halved and scaled by the opposed-handle factor `fac`. It scales the
bow, not its direction. Sample this Bézier at the `resolu` evenly spaced
parameters
`0, 1/(resolu − 1), …, 1` to get a path-point per *level* (including the two
ends): `path[0] = center_A`, `path[resolu − 1] = center_B`, and `path[i]` the
sampled centre for interior level `i`.

Note `smooth` only scales the handle offsets. At `smooth = 0` the handles
collapse onto the centres, so the Bézier degenerates to the **straight
segment** `center_A → center_B`. The samples are not evenly spaced on it: with
both handles on the ends, parameter `t` lands at the smoothstep fraction
`B(t) = t²(3 − 2t)`, as in SURFACE (§6.2.3). Only `t = 1/2`, the one sample of
`cuts = 1`, is at its even position. The
path being straight does **not** make PATH equal to LINEAR, because the
divergence comes from the frames in step 2 and the transport in step 3.

**Step 2 — minimum-twist frames.** Assign each level a unit **direction**:

```
   dir[0]          = normal_A      (reconciled end tangent at A)
   dir[resolu − 1] = −normal_B     (reconciled end tangent at B, pointing onward)
   dir[i]          = bisector(path[i−1], path[i], path[i+1])   for interior i
```

The interior directions are the path's local tangents (the unit angle
bisector of the two incident path segments at each sampled point; for a
straight path every interior `dir[i]` equals the path direction
`center_B − center_A` normalised). Now propagate an orientation frame along
the path with **minimum twist**:

- **Seed.** `frame[0]` is the orientation that sends a fixed reference frame
  onto `dir[0]` under a **specific axis/up convention**: the frame's local
  **+Z axis is aligned to `dir[0]`**, and the local **+Y axis is the chosen
  "up" reference**. This is the same convention a curve-tangent-to-orientation
  routine uses (align one principal axis to the tangent, pick a second
  principal axis as up, and let the resulting roll fall out
  deterministically). It is **not** a free shortest-arc rotation: the up
  choice pins the roll about `dir[0]`, and that roll is carried through every
  subsequent level, so it directly affects where the cross-section lands. An
  implementation must reproduce this exact axis = +Z, up = +Y seeding (or an
  equivalent that yields the identical roll), not an arbitrary
  `from_rotation_arc(reference, dir[0])`.
- **Propagate.** For each subsequent level `i`, let `θ` be the angle between
  `dir[i−1]` and `dir[i]`. If `θ = 0`, copy `frame[i−1]`. For any other `θ`, however
  small, rotate `frame[i−1]` about `cross(dir[i−1], dir[i])` through `θ`,
  **pre-multiplied** onto the previous frame (`frame[i] = Δ · frame[i−1]`), and
  renormalise. A skipped turn misplaces a vert by about `θ` times its distance from
  the centre.

  Compute `θ` as `2·asin(|dir[i] − dir[i−1]| / 2)` if the dot product is not negative,
  and as `π − 2·asin(|dir[i] + dir[i−1]| / 2)` if it is. The arc cosine of a 32-bit dot
  product is too coarse near zero.

  This is the standard
  rotation-minimising-frame sweep: each step applies the smallest rotation
  that carries the previous direction onto the current one, accumulating no
  spurious roll beyond what the seed established.

The key consequence: **on a bent strip the end frames differ from the
interior frames even when the path is straight.** `dir[0]` and `dir[resolu − 1]`
are the *rim-ring normals*, which on a folded/twisted strip point in
genuinely different directions, whereas the interior `dir[i]` track the
(possibly straight) path tangent. So the frame rotates as it sweeps from rim
A's orientation to rim B's. This is exactly why PATH ≠ LINEAR at `smooth = 0`
on a fold. When `normal_A` and `−normal_B` both equal the path tangent, every
minimum-twist frame is identical and no rotation happens; PATH then equals LINEAR
at `cuts = 1` (§6.2.4).

**Step 3 — reference triangles and triangle transport.** This is where the
prior "rigid reframe" description was wrong. The transport is defined by a
**reference triangle per level**, and the map is a **triangle-to-triangle
affine transform**, not a rigid-body motion.

*Build one reference triangle per level.* For each level `i`, take three
local points — the origin and the tips of two unit legs along the frame's
local X and Y axes — rotate them by `frame[i]`, and translate them to
`path[i]`:

```
   p0_local = (0, 0, 0)
   p1_local = (s, 0, 0)        ← leg along local +X, length s
   p2_local = (0, s, 0)        ← leg along local +Y, length s

   tri[i][k] = frame[i] · pk_local + path[i]      for k = 0,1,2
```

Here `s` is the per-level **shape size**: `s = 1` at the default, scaled by the
§6.3 `profile_shape_factor` falloff amplitude for level `i` when that parameter
is set (so the default `profile_shape_factor = 0.0` leaves `s = 1` unchanged);
the exact scaling mapping is the undistilled §6.3 row and is out of scope here.
At `smooth = 0` with the profile parameters at their defaults,
`s = 1` for every level, so every reference triangle is a **unit right
isosceles triangle** (legs of length 1 along the frame's X and Y), oriented
by `frame[i]` and anchored at `path[i]`. The triangle is purely a carrier for
the frame's position and orientation — it encodes `path[i]` (its first
vertex) plus two orthonormal in-plane axes (its two legs) plus, implicitly,
the frame's third axis (its normal, which equals `dir[i]` up to sign by the
construction in step 2).

*Transport each rung endpoint through the triangle correspondence.* Inserted
ring level `i` runs from a vert `v_A` on rail A to a vert `v_B` on rail B
(the rung's two original endpoints, left in place). For each interior level
`i`, map **`v_A.co` from the A-end triangle into level `i`'s triangle**, and
**`v_B.co` from the B-end triangle into level `i`'s triangle**, then lerp:

```
   co_a = tri_transform(v_A.co, src = tri[0],          dst = tri[i])
   co_b = tri_transform(v_B.co, src = tri[resolu − 1], dst = tri[i])
   inserted_co = lerp(co_a, co_b, i / (resolu − 1))
```

Note the **asymmetry of source triangles**: `v_A` is expressed relative to
the *A end's* frame (level 0) and replanted at level `i`; `v_B` is expressed
relative to the *B end's* frame (level `resolu − 1`) and replanted at level `i`.
Each rim vert is read in its own rim's orientation, carried into the current
level's orientation, and the two carried estimates are blended at the level
parameter — a two-sided blend so neither rim dominates the interior (the same
kink-cancelling idea SUBDIVIDE_EDGES §9.1 uses, here applied to the whole
cross-section rather than a single off-chord offset).

*The triangle transport `tri_transform(p, src, dst)`* maps a point `p` from
the plane/orientation of triangle `src` into that of triangle `dst`. It is
**affine, not rigid**, and is defined entirely by the source/target triangle
correspondence:

1. Compute the in-plane **barycentric coordinates** of `p` with respect to
   `src` — i.e. project `p` into `src`'s plane and express that projection as
   a weighted combination `w0·src0 + w1·src1 + w2·src2` of `src`'s three
   vertices.
2. Apply those same weights to `dst`'s three vertices to get the in-plane
   image: `w0·dst0 + w1·dst1 + w2·dst2`.
3. Add back the **out-of-plane offset**. Let `z` be the signed distance of
   `p` from `src`'s plane (its height above `src` along `src`'s normal). The
   image is offset along `dst`'s normal by `z` scaled by the ratio of the
   triangles' linear sizes — concretely by `(z / sqrt(area_src)) · sqrt(area_dst)`,
   where `area_src` and `area_dst` are the two triangles' areas. So the
   out-of-plane component is scaled by `sqrt(area_dst / area_src)`, not copied
   verbatim.

When `src` and `dst` are **congruent** (same leg lengths — which is exactly
the case at `s = 1` for all levels, since every reference triangle is the
same unit right isosceles triangle merely rotated and translated), the area
ratio is 1 and the in-plane part is an isometry, so `tri_transform` reduces to
the **rigid** motion that carries `src`'s frame onto `dst`'s frame. This is
the regime the `smooth = 0`, default-profile PATH path runs in: the transport
*is* rigid there, but only because the triangles are congruent — the rigidity
is a consequence of `s = 1`, not the definition. (With `profile_shape_factor`
set, the per-level `s` differs between levels, the triangles stop being
congruent, and the `sqrt(area)` scaling genuinely widens or pinches the carried
cross-section; that is the §6.3 shaping, a smooth>0/profile concern outside
this section's scope.)

**Why this reproduces the oracle at `smooth = 0`, and why a "rigid reframe of
the bare endpoint" does not.** At `smooth = 0` the path is the straight chord
of centres and the triangles are congruent, so each `tri_transform` is a rigid
motion `M_i` that maps the A-end (resp. B-end) frame onto level `i`'s frame.
The inserted vert is `lerp(M_i^A(v_A), M_i^B(v_B), t_i)`, where the lerp weight
`t_i ≡ i/(resolu − 1) = t_j` is the §6.1.4 level fraction (since
`resolu − 1 = N + 1` and level `i` is the same index as `j`, this is the
document's standard `t_j = j/(N + 1)`). The non-trivial part
— the reason PATH ≠ LINEAR — is that `M_i^A` and `M_i^B` carry a **rotation**:
the frame at level `i` differs in orientation from the frame at the A end (and
from the frame at the B end), because the rim normals `dir[0]`, `dir[resolu − 1]`
differ from the interior tangents `dir[i]`. So `v_A` is swung out of the A-end
plane into the level-`i` plane, `v_B` is swung out of the B-end plane into the
level-`i` plane, and the blend lands **off** the straight chord that LINEAR
would use. On the standard twisted-strip case — `Fixture::folded_strip(4, 0.6)`,
subdividing the lower sub-strip with a single cut, `interp_mode = PATH`,
`smooth = 0` — the oracle's first inserted (divergent) vert lands at
**`[-0.143, -0.224, -0.222]`**. That is the value `bms_subdivide_edgering`
actually produces, measured by the A/B harness on the real fixture; it is the
ground-truth target an implementation must hit. The two pitfalls that send an
implementation to a *different, wrong* off-chord point — one that no longer
matches that oracle — are:

1. **Wrong seed roll.** Framing `dir[0]` with a free shortest-arc rotation
   (`from_rotation_arc(reference, dir[0])`) instead of the axis = +Z / up = +Y
   convention of step 2 gives `frame[0]` a different roll about `dir[0]`. That
   roll propagates through every level via the minimum-twist sweep, so every
   level's triangle is rolled by the same wrong amount and every inserted vert
   is rotated off the correct position. This is a *systematic* offset, not a
   rounding slip — every inserted vert misses the oracle in the same rotated
   way, rather than a single vert drifting by a rounding-scale amount. (A
   **PCA / best-fit-plane** rim normal in place of the §6.2.1 Newell normal is
   a sibling of this pitfall: on the non-planar twisted rail the PCA axis and
   the Newell normal differ in both direction and roll, so it likewise feeds
   `dir[0]` / `dir[resolu − 1]` the wrong orientation and rolls every level off
   the oracle. Use the area-weighted Newell construction of §6.2.1, not a
   covariance-eigenvector fit.)
2. **Transporting the wrong thing the wrong way.** Carrying the bare rung
   endpoint by a rigid `reframe(point, origin_frame, target_frame)` that the
   implementer constructs ad hoc (rather than via the triangle correspondence)
   risks a different handedness, a different leg/axis pairing (local X vs local
   Y as the "first leg"), or a different origin, any of which changes the
   carried position even when the rotation magnitude is right. Defining the
   carry *only* through the reference triangles — exactly the unit right
   isosceles triangle with the first leg along local +X, the second along
   local +Y, origin at `path[i]` — removes that ambiguity: it pins the
   handedness and the axis pairing to the triangle's vertex order.

So: a correct implementation that (a) seeds the frame with the +Z-aligned,
+Y-up convention, (b) sweeps it with the pre-multiplied minimum-twist rotation,
(c) builds the unit reference triangle per level with legs along local +X then
+Y, and (d) transports each rim vert via the barycentric-plus-scaled-normal
triangle map from its **own** rim's triangle into the level triangle, then
blends at `t_i`, reproduces the oracle's `smooth = 0` PATH geometry — including
the `[-0.143, -0.224, -0.222]` divergent vert of the
`Fixture::folded_strip(4, 0.6)` case above. The handle length `H` (§6.2.1.1)
does **not** enter the `smooth = 0` PATH path at all: it is multiplied by
`smooth` before it ever reaches a handle, so at `smooth = 0` the spline is the
straight chord regardless of `H`. `H` is purely a `smooth > 0` concern.

`profile_shape_factor` (§6.3), if set, sets the per-level shape size `s` that
scales each reference triangle's legs (a per-level `shape_size`), widening or
pinching the rings and engaging the `sqrt(area)` term of `tri_transform`; at
its default `s = 1` and the cross-section is carried at unit scale by a rigid
(congruent-triangle) map.

#### 6.2.3 SURFACE placement

SURFACE places each **inserted cut ring independently** on its own cubic
Bézier — there is no shared centre spline and no frame sweep. For each cut
ring (level family) running from rim vert `v_A` to rim vert `v_B`:

(The "no shared centre spline" statement is about *placement*. When the
profile cache is active the SURFACE path does build and sample a per-strip
centre spline, but only as the *reference point* the profile blends against
— §6.3.3 — not as the placement path itself.)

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

**This primitive reads the face's *stored* normal.** It is *not* recomputed
on the fly here. So the surrounding faces' normals must already be current
when the operator runs — in a half-normalised mesh (faces created but normals
never updated) every `face.normal` is zero, `edge_vector × 0 = 0`, and *every
surface tangent comes out zero*. A zero tangent collapses the handle to its
anchor (Step 2), so the cubic degenerates to the straight chord and the
off-chord bow vanishes entirely — SURFACE then differs from LINEAR only by
the smoothstep re-spacing (the `smooth = 0` behaviour below), at *every*
`smooth`. **This is a real, observable trap:** a parity implementation must
ensure face normals are up to date before reading them, exactly as the BMesh
side relies on the editor keeping them current. (A test harness that builds a
mesh without a normals pass will see the degenerate, bow-free oracle and must
trigger a normals update first to exercise the genuine `smooth > 0` bow.)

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

**A blend that cancels.** In the first row the two unit vectors are opposite if the outer
strip face is on the same side of the rail as the inner face and in the same plane, and the
rail is straight at the vert. This is usual beside a branch vertex on flat strips. The sum is
then zero or rounding error, and rounding error has no meaningful direction. A test there
needs strips or rails that bend at the vert. On a flat shared rail the two faces are on
opposite sides, and the vectors add.

*When the tangents are read.* Every pair's tangents are computed and stored before the first
cut, so no pair reads faces that an earlier one has sliced.

The result, `tan_A` at `v_A` and `tan_B` at `v_B`, is the analogue of the endpoint vertex
normals that the SUBDIVIDE_EDGES §9.1 arc reads, but computed from face tangents at the rim.

**Step 2 — the per-ring cubic.** Build a cubic Bézier from

```
   v_A,
   handle_A = v_A + smooth · H · tan_A,
   handle_B = v_B + smooth · H · tan_B,
   v_B,
```

with `H = handle_len(v_A, tan_A, v_B, tan_B)` the shared handle length of
§6.2.1.1 (here fed the cut ring's two rim verts and their surface tangents
rather than PATH's centres and normals). Sample it at the `N + 2` even
parameters via the same uniform forward-difference evaluator PATH uses; the
interior `N` samples are the inserted verts' positions for this ring.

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

against the straight-chord LINEAR points `(1.56667, 0, 1.33333)` and
`(1.63333, 0, 1.66667)`. The point-to-point gap from each bowed vert to its
LINEAR counterpart is ≈ 0.041 (`t = 1/3`) and ≈ 0.053 (`t = 2/3`) — note the
two differ, because that distance conflates the genuine off-chord bow with
the in-line smoothstep re-spacing (the bowed and LINEAR samples sit at
*different* parameters along the chord). The bow proper — the perpendicular
distance from each bowed vert to the chord *line* `v_A → v_B` — is ≈ 0.037
and ≈ 0.047 (peaking near ≈ 0.049 mid-ring); that is the figure to cross-check
a SURFACE implementation's off-chord displacement against. **These are the
oracle's coordinates** (measured with the surrounding-face normals made
current first; without that normals pass the oracle degenerates to the
on-chord smoothstep points `(1.55185, 0, 1.25926)` and `(1.64815, 0,
1.74074)`, per the Step 1 trap — each ≈ 0.069 away from the bowed result,
which measures the gap between the normals-current and stale-normals oracles,
*not* a bow off LINEAR). An implementation reproducing the §6.2.1.1
`H` and this tangent recipe — *and* keeping face normals current — hits the
bowed coordinates exactly.

**Step 3 — assign.** Each interior level-`j` vert of this cut ring takes
the `j`-th interior Bézier sample directly. With `profile_shape_factor`
set, the sample is then blended toward the straight-path point by the
per-level falloff (the §6.3 amplitude); at its default the Bézier sample
stands.

**SURFACE at `smooth = 0`: on the chord line, but with smoothstep
spacing.** The handles are scaled by `smooth`. At `smooth = 0`,
`handle_A = v_A` and `handle_B = v_B`, so the control polygon is
`(v_A, v_A, v_B, v_B)` and the cubic collapses *geometrically* onto the
straight segment `v_A → v_B` — every sample lies on the chord *line*. But
the equivalence to LINEAR is only **partial**, and the reason is the cubic's
**parameterization**, not its image. There is no `smooth == 0`
short-circuit: the forward-difference Bézier is always evaluated, so the
sample at parameter `t` is the cubic blend `B(t) = t²·(3 − 2t)` (the
smoothstep curve) of the two endpoints, *not* the uniform lerp `t` that
LINEAR uses. Smoothstep is non-uniform in the interior: `B(1/3) ≈ 0.259`
and `B(2/3) ≈ 0.741`, against LINEAR's `1/3 ≈ 0.333` and `2/3 ≈ 0.667`. So
the interior samples are bunched toward the centre of the chord rather than
evenly spaced. Two cases follow:

- **`cuts = 1` (the lone `t = 1/2` sample): SURFACE == LINEAR exactly.**
  Smoothstep has a fixed point at the midpoint — `B(1/2) = 1/2` — so the
  single mid-ring sample lands on the chord midpoint, coinciding with
  LINEAR's `t = 1/2` lerp point. (This `B(1/2) = 1/2` fixed point is the
  same fact the §6.2.4 single-ring caveat leans on.)
- **`cuts ≥ 2` at `smooth = 0`: SURFACE is *near* LINEAR, not exact.** The
  ring still lies on the chord *line*, but its interior verts sit at the
  smoothstep positions `B(t_j)`, bunched toward the centre, where LINEAR
  places them at the even `t_j`. The two agree only at any sample that
  happens to be the `t = 1/2` fixed point.

For `smooth > 0` SURFACE additionally displaces the rings *off* the chord
line, by a bow whose magnitude scales linearly in `smooth`, bowing each ring
out toward the estimated surface. Unlike PATH, there is no orientation sweep
that could move a vert off the chord *line* at `smooth = 0` — the only
`smooth = 0` deviation from LINEAR is the in-line smoothstep re-spacing
above.

#### 6.2.4 Summary and degeneracies

| Mode | Inserted vert lands on | Diverges from LINEAR when |
|---|---|---|
| `LINEAR` | straight chord of its rung at `t_j` | — (baseline) |
| `PATH` | rim verts transported into each level's minimum-twist frame via the per-level reference-triangle map (§6.2.2 step 3), then blended | either reconciled rim normal is not along the line between the rail centres, *including* at `smooth = 0`; *and* for `cuts ≥ 2` the levels are not evenly spaced (smoothstep at `smooth = 0`) |
| `SURFACE` | per-ring cubic meeting both rims tangentially | `smooth > 0` (off-chord bulge scales with `smooth`); *and* for `cuts ≥ 2` the interior verts are not evenly spaced (smoothstep `B(t)=t²(3−2t)` at `smooth = 0`) — `cuts = 1` is the only case exact to LINEAR at `smooth = 0` (smoothstep fixes `t = 1/2`) |

Degeneracy fallbacks (both modes):

- **Flat / non-bending strip.** Each mode reproduces LINEAR only under its own
  conditions, matching the table above:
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

    At `cuts ≥ 2` PATH differs from LINEAR on every strip at `smooth = 0`, because
    the levels sit at the smoothstep fractions (§6.2.2 step 1).
  - **SURFACE** stays on the chord line at every `smooth` if the tangents at both ends of
    each rung lie along it, as on a lone flat strip with rungs at right angles to straight
    rails. With slanted rungs the cubic leaves the chord even on a flat strip. So where each
    tangent points along the rung to the other end:
    - **`cuts = 1`** is LINEAR at every `smooth`. The two handles have the same length,
      so the sample at `t = 1/2` is the chord midpoint.
    - **`cuts ≥ 2`** has its samples on the chord line, at the fraction
      `B(t) + (9/8)·smooth·t·(1 − t)·(1 − 2t)` with `B(t) = t²(3 − 2t)`. At `smooth = 0`
      that is smoothstep, bunched toward the centre. At `smooth = 8/9` it is `t`, as in
      LINEAR.

  A lone flat strip with rungs at right angles to straight rails therefore tests neither
  mode's placement off the chord (§7).
- **Degenerate rim ring.** A rim whose Newell sum has a length below `1e-10` takes
  the second sum of §6.2.1, which is at right angles to the ring's segments rather
  than along the centre line. If that sum is short too, the normal is
  `(n_x, n_y, 1)` or `(0, 0, 1)`. A collinear rim does not always get there, since
  the rounding of its Newell sum can exceed the limit.
- **Stale surrounding-face normals (SURFACE only).** The surface tangents of
  §6.2.3 step 1 read the *stored* normals of the surrounding faces. If those
  normals are uncomputed (a mesh built without a normals pass), every tangent
  is zero, the per-ring handles collapse, and SURFACE degenerates to the
  on-chord smoothstep points at **every** `smooth` — the off-chord bow
  disappears. This is not a property of the geometry but of the mesh's
  bookkeeping state; an implementation (and any A/B harness) must refresh
  face normals before the SURFACE pass to see the genuine `smooth > 0` bow.
- **Single inserted ring (`cuts = 1`).** There is one interior level
  (`t = 1/2`); PATH and SURFACE place that one mid-ring by the rules above.
  All the machinery still applies — the only special case is that the
  inserted-ring loop over levels has length one. **A testing caveat:** for
  SURFACE the lone sample sits at the chord *midpoint*, and two effects both
  land it back on the LINEAR midpoint:
  - **Smoothstep fixes `t = 1/2`.** The cubic's parameterization is
    smoothstep `B(t) = t²(3 − 2t)`, and `B(1/2) = 1/2` (§6.2.3). So even when
    the cubic is a straight chord (`smooth = 0`), the lone mid-ring sample
    lands on the chord midpoint regardless of tangents — the same fixed point
    that makes `cuts = 1` SURFACE exactly LINEAR at `smooth = 0`.
  - **Handle-symmetry bow cancellation.** With `smooth > 0`, a cubic whose
    two rim handles are near-symmetric about the chord can bow out and back
    to a point that lands *on* the chord at `t = 1/2`, so even a genuinely
    bowing cubic can be indistinguishable from LINEAR at the midpoint.

  Either way, a `cuts = 1` SURFACE cut can read as identical to LINEAR even
  when the cubic genuinely differs off-centre. To exercise an unambiguous
  SURFACE divergence, sample off-centre with `cuts ≥ 2` (interior levels at
  `t = 1/3, 2/3, …`): these escape *both* effects — they avoid the
  smoothstep fixed point (so `smooth = 0` already re-spaces them along the
  chord) and they sit where a bowed cubic is off the chord. PATH has no such
  cancellation: its divergence is the frame rotation, which moves the
  `t = 1/2` vert too.

These two non-linear modes change only positions, so the element-count
deltas are exactly the §4.1 / §6.1.3 LINEAR deltas; only the inserted
verts' coordinates differ, and the canonical comparison must therefore be
position-sensitive (the bucket-by-quantized-position canonical form of
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) is, within the position
quantum). The Bézier sampling and frame sweep involve trig and so need the
position tolerance rather than bit-exactness (§7).

### 6.3 `profile_shape` / `profile_shape_factor` — the profile amplitude

This row covers the **profile shaping** controlled by `profile_shape`
(the falloff *curve*) and `profile_shape_factor` (its *amplitude*). It is
**separate from, and composes on top of**, the `smooth` bulge already
documented in §6.2:

- The **off-chord bulge that scales with `smooth`** is the §6.2 story.
  SURFACE's tangent-matched cubic (§6.2.3) and PATH's frame-carried
  cross-section (§6.2.2) are *where* the inserted rings land for a given
  `smooth`. That displacement is fully distilled in §6.2 and is **not**
  re-derived here.
- The **profile** of this section is a *second*, independent modulation:
  a per-level scalar `shape_size` that is **1.0 at the default** and is
  driven *off* 1.0 only when `profile_shape_factor ≠ 0`. It re-scales the
  inserted rings — pushing the band's *middle* rings further out (or
  pulling them in) than its *edge* rings — to round or sharpen the
  cross-section's silhouette across the cut span. `profile_shape` picks
  the falloff curve that shapes how that re-scaling tapers from the band's
  centre to its rims; `profile_shape_factor` is its amplitude.

The two are orthogonal: `smooth` sets *how far off the chord* a ring is
placed; the profile sets *how that off-chord amount is modulated across
the levels of the band*. With `smooth = 0` the rings sit on the chord line
(§6.2.3) and the profile still re-scales their positions toward/away from
the chord per the rules below — so `profile_shape_factor` has a visible
effect even at `smooth = 0` (it is **not** gated on `smooth`). Conversely
`smooth > 0` with `profile_shape_factor = 0` is the plain §6.2 bulge with
no profile modulation. The single gate for *this* row is
`profile_shape_factor ≠ 0`.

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

Two load-bearing details:

1. **The tent makes the profile symmetric about the band centre.** `u` runs
   `0 → 1` across the levels, but stage 2 folds it to a *tent* that is `0`
   at both ends and `1` at the centre level. So the two end levels (the
   rims, `i = 0` and `i = resolu − 1`) always get `tent = 0` → `shaped = 0`
   → `shape_size = 1.0` (no scaling — and those rim verts are not moved
   anyway), while the centre of the band gets the full `shaped` height. A
   band of `cuts = 2` (so `resolu = 4`, levels `0,1,2,3`) gives the two
   interior levels `i = 1, 2` the *same* tent height `2/3` — the profile is
   mirror-symmetric, never lopsided toward one rim. (For odd `cuts` the
   centre level lands exactly on `tent = 1`; for even `cuts` the two
   centre-most interior levels straddle it symmetrically.)
2. **The amplitude is `1.0 + shaped · factor`, an additive offset from
   unity.** At `profile_shape_factor = 0` this is exactly `1.0` for every
   level (the no-op default). A **positive** factor pushes the interior
   levels' `shape_size` *above* 1.0 (rings bow further from the chord — a
   rounder, more barrelled silhouette); a **negative** factor pulls them
   *below* 1.0 (rings pinch toward the chord — a waisted silhouette). The
   factor is unbounded in principle; the rim levels are pinned at `1.0`
   regardless because their `shaped` is `0`.

#### 6.3.2 The falloff curve family

`profile_shape` selects which curve maps the tent height `tent ∈ [0, 1]`
to the shaped height `shaped ∈ [0, 1]` (roughly — some curves can exceed
the unit range slightly). This is the **same falloff-curve family** that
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
   falloff_curve shapes (v on x-axis 0→1, f(v) on y-axis 0→1):

   1 ┤            ROOT ╱▔▔▔   SPHERE ╱▔▔
     │        ╱▔▔▔        ╱▔▔
     │     SMOOTH╱     ╱  LINEAR (diagonal)
     │      ╱        ╱   ╱
     │    ╱       ╱    ╱    SHARP ╲
     │  ╱     ╱      ╱        ╲▁▁╱
   0 ┤▁╱▁▁╱▁▁▁▁▁▁▁▁╱▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁
     0                              1
```

`LINEAR` here is the **identity falloff** (the tent passes straight
through) — distinct from `interp_mode = LINEAR`, which is about chord
*placement*. The default `SMOOTH` is plain smoothstep `3v² − 2v³`. Note
this falloff smoothstep is `3v² − 2v³`, the **same algebraic curve** as the
SURFACE Bézier blend `B(t) = t²(3 − 2t)` of §6.2.3 — they are equal, but
they act on different inputs (the falloff on the symmetric *tent height*,
the Bézier on the *level parameter*) and serve different roles, so do not
conflate them.

A degenerate-input note: `SPHERE`'s `√(2v − v²)` and `ROOT`'s `√v` are real
for all `v ∈ [0, 1]` (`2v − v² = v(2 − v) ≥ 0` on that range), so no clamp
is needed for in-range tent heights.

#### 6.3.3 How the shape-size is applied (per interp_mode)

The `shape_size[i]` cache modulates the inserted verts differently in each
of the three placement modes. In **all** three, the rim levels
(`i = 0`, `i = resolu − 1`) are untouched (their `shape_size` is `1.0` and
those verts are the original rim verts, never moved); only the interior
levels `i = 1 .. cuts` are re-scaled.

- **`LINEAR` and `SURFACE` — blend along the line from the strip's centre
  axis toward the placed vert.** For these two modes the shape-size is
  applied as a **lerp of the already-placed vert position toward (or past) a
  per-level reference point on the strip's centre axis**, using `shape_size`
  as the lerp parameter. The reference is *not* the vert's own rung chord
  point — that is exactly `placed_co` under LINEAR, so referencing it would
  make the lerp a no-op. The reference is a point on the **strip's
  lengthwise centre axis**, which is generally a *different* point in space:
  the displacement runs from that central axis outward to the placed vert,
  so re-scaling it pushes the interior rings radially away from (or pulls
  them toward) the centre of the band — the silhouette-rounding the profile
  is for.

  With several pairs, the centres and the reference points below are those of the vert's
  own pair (§6.2.1).

  Let `placed_co` be the vert's position from the mode's own placement (the
  §6.2.3 cubic sample for SURFACE, or the straight rung-chord point for
  LINEAR), and let `ref_co[i]` be the level-`i` reference point on the
  centre axis. **Both modes share the same reference construction:** the two
  rim rings (rails — §2) are each reduced to a single **centre point**,
  `center_A` and `center_B`, by the §6.2.1 edge-length-weighted mean. These
  are the endpoints of the strip's lengthwise centre path (the same
  `center_A`/`center_B` PATH and SURFACE build their splines between).
  `ref_co[i]` is the level-`i` point along the path between them:

  - For **LINEAR**, `ref_co[i]` is the **straight** centre-axis point —
    the lerp of the two rim centres at the level fraction,
    `(1 − t_i)·center_A + t_i·center_B` with `t_i = i / (resolu − 1)`. (This
    is the rim-*centre* line, distinct from the level's rung-chord point
    `(1 − t_i)·v_A + t_i·v_B` unless the rung happens to pass through the
    axis.)
  - For **SURFACE**, `ref_co[i]` is the level-`i` point on the **centre
    spline** — the cubic Bézier through `center_A`/`center_B` with handles
    `center_A + smooth·H·normal_A`, `center_B + smooth·H·normal_B` (the same
    per-strip spline the §6.2.2 PATH setup samples). It is built and sampled
    whenever the profile cache is active, even under SURFACE, because the
    profile needs a smooth centre reference to blend against. At
    `smooth = 0` the handles collapse and this spline runs along the
    straight centre-axis line LINEAR uses, but its samples sit at the smoothstep
    fractions `B(t_i)`, not at `t_i` (§6.2.2 step 1).

  The final position is

  ```
     final_co = lerp(ref_co[i], placed_co, shape_size[i])
              = ref_co[i] + shape_size[i] · (placed_co − ref_co[i])
  ```

  So `shape_size = 1.0` leaves `placed_co` exactly (the no-op default);
  `shape_size > 1.0` **extrapolates past** `placed_co`, away from the
  centre axis (pushing the ring further out — a rounder silhouette);
  `shape_size < 1.0` pulls it back toward the axis (a waisted silhouette;
  note `shape_size` can go below 0 or above 2 for large `|factor|`, and the
  lerp follows linearly — there is no clamp). The displacement direction is
  `placed_co − ref_co[i]`, i.e. *the radial vector from the strip's centre
  axis out to the placed vert*, scaled by `shape_size`.

  This is why the profile is visible **even at `smooth = 0`** under *both*
  LINEAR and SURFACE: `placed_co` (the rung chord/smoothstep point, off the
  axis) and `ref_co[i]` (on the axis) are distinct points, so a
  `shape_size ≠ 1` slides the vert along the radial vector between them. The
  earlier no-op concern — "LINEAR's reference equals its placed point, so
  the lerp does nothing" — only arises if `ref_co[i]` is mistakenly taken as
  the rung's own chord point; taking it from the **rim-centre line** removes
  it. Under SURFACE at `smooth = 0`, `placed_co` and `ref_co[i]` both sit at the
  smoothstep fraction `B(t_i)`, one along the rung's chord and the other along the
  centre axis. Their spacing therefore adds nothing to the displacement, and a rung
  that lies on the axis is not moved by the profile, as under LINEAR.

- **`PATH` — scale the per-level reference triangle.** PATH does not lerp.
  Instead `shape_size[i]` is the **leg length `s`** of level `i`'s
  reference triangle (§6.2.2 step 3): the unit right-isosceles triangle's
  two legs are scaled to length `s = shape_size[i]` before the triangle is
  rotated and planted. With `s ≠ 1` the per-level triangles are **no longer
  congruent** to the rim triangles, so the triangle-transport's
  `√(area_dst / area_src)` term (§6.2.2 step 3) genuinely widens (`s > 1`)
  or pinches (`s < 1`) the carried cross-section. This is the affine,
  non-rigid regime the §6.2.2 transport was built to handle: at the default
  `s = 1` every triangle is congruent and the transport is rigid; the
  profile factor is exactly what makes the triangles differ in size and
  engages the area-ratio scaling. The rim triangles (levels `0` and
  `resolu − 1`) keep `s = 1` since their `shape_size` is `1.0`.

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

The rim levels stay `shape_size = 1.0` for every curve. These are the
per-level multipliers a parity implementation must reproduce before the
§6.3.3 application step; the curve choice changes the interior amplitude
but never the symmetric, rim-pinned shape of the cache.

**Worked positions — flat closed band under LINEAR.** To see these
multipliers produce a *visible* displacement under LINEAR (and confirm the
§6.3.3 reference is the centre axis, not the rung chord), take a flat closed
band whose two rim rings are the unit `k`-gons at `z = 0` and `z = h` (the
`quad_band_closed`-style cylinder of §4). The two rim centres are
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

At `factor = 0` the same rung's verts stay at `placed` — radius `1.0`. So the
profile pushes both interior rings from radius `1.0` out to radius `1.3704`,
a plainly visible (and `factor`-dependent) change with no off-chord
`smooth`/normal/tangent machinery in play. A negative `factor` (e.g.
`shape_size = 0.6296`) pulls them *in* to radius `0.6296`. This is the
displacement the flat-band non-vacuity guard observes; the `z` coordinate is
untouched because the rung chord and the centre axis are parallel here, so
the entire effect is the radial re-scale.

#### 6.3.5 Equivalence and testing notes

The profile is **positions-only**, exactly like `interp_mode` (§6.2.4) and
`smooth` — it never changes which rungs are split or how strip quads are
sliced. So the element-count deltas are the §4.1 / §6.1.3 LINEAR deltas;
only the inserted verts' coordinates differ, and the canonical comparison
must be **position-sensitive** (the bucket-by-quantized-position form of
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md), within the position
quantum). The shape-size involves the falloff curves' `√`/polynomial math
and so needs the position tolerance rather than bit-exactness.

A `profile_shape_factor`-driven test must guard against vacuity the same
way the §6.2 interp tests do: run the same `(fixture, interp_mode, smooth,
cuts)` with `profile_shape_factor = 0` (the contrast) and assert the
non-zero-factor result **differs**, so a fixture/parameter choice that
silently leaves `shape_size = 1` everywhere cannot pass meaninglessly. And
the `profile_shape` *curve* axis is best pinned by holding `factor` fixed
and varying only `profile_shape`, asserting two different curves
(e.g. `SHARP` vs `SPHERE`) produce *different* placements — since they
yield different `f(2/3)` (§6.3.4) and hence different interior `shape_size`.
The simplest non-vacuous fixture is a flat-ish band under LINEAR with
`cuts = 2`: the profile re-scales the two interior rings **radially from the
strip's centre axis** by the §6.3.4 multipliers (the §6.3.3 worked-positions
example shows radius `1.0 → 1.3704` for `SMOOTH`/`factor = 0.5`), which is
observable without any of the §6.2 normal/tangent machinery. (Note the
reference point under LINEAR is the rim-*centre* line, **not** the rung's own
chord — taking the rung chord would make the lerp a no-op; §6.3.3.) (Under SURFACE the stored-normals trap of §6.2.3
still applies if the surface bow is also being exercised; under pure-LINEAR
profile shaping it does not, since LINEAR reads no face normals.)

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
result is bit-stable up to the canonical position quantum. The
non-linear interp modes and the `smooth` profile introduce
trig/tangent math and need tolerances.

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

- **`interp_mode = PATH` / `SURFACE` on a non-planar strip.** Both modes
  are positions-only and must be pinned *position-sensitively* against the
  BMesh oracle. Crucially, the two modes diverge from LINEAR under
  *different* geometric conditions, so they need *different* fixtures — a
  single "folded strip" does not suffice for both, and the foundational
  flat `coplanar_strip` is the wrong input for either *off-chord* divergence
  (its rails are straight and at right angles to the line between their centres, so
  no mode leaves the chord). Note one subtlety for
  SURFACE: at `cuts ≥ 2` it re-spaces its interior verts along the chord by
  smoothstep even at `smooth = 0` (§6.2.3), so SURFACE is *near* LINEAR, not
  exactly LINEAR, on a flat `cuts ≥ 2` strip — the *off-chord* divergence
  below is the separate, `smooth > 0` effect:
  - **PATH** diverges when a reconciled rim normal is not along the line between
    the rail centres (§6.2.4), *even at `smooth = 0`*. A **twisted** strip (each
    rung rotated about the length axis, so the rims spiral into non-parallel
    planes) gives such normals. For a fixture that does not depend on rounding or on
    the short-sum rules, give each rail a Newell sum well above `1e-10`, so not a
    straight rail; §6.2.1's short sums need fixtures of their own.
  - **SURFACE** diverges *off the chord* only for `smooth > 0` (§6.2.3),
    and only when a rim vert's tangent is not along its rung. (Its `smooth = 0` `cuts ≥ 2` smoothstep
    re-spacing stays *on* the chord line and is the separate, in-line
    deviation noted above.)
    A lone strip of rectangles has tangents along the rungs, and is vacuous. Slanted
    rungs, twisted quads, a cap or a neighbouring band can turn a tangent off its rung;
    subdividing an **interior band of a
    curved (bulging) tube** gives the rims neighbouring bands whose tangents
    lean radially off the chord, bowing the per-ring cubic. Sample the bow
    **off-centre** (`cuts ≥ 2`): a lone `cuts = 1` mid-ring's `t = 1/2`
    sample can cancel back onto the chord (§6.2.4 single-ring caveat).
    **Critically — refresh the surrounding faces' normals before running the
    SURFACE oracle.** The tangent estimate of §6.2.3 step 1 reads stored face
    normals; a fixture built without a normals pass leaves them zero, the bow
    collapses, and the oracle degenerates to the on-chord smoothstep points
    (§6.2.3 step 1 trap / §6.2.4 stale-normals degeneracy). A harness that
    skips the refresh will pin a *bow-free* oracle whose only deviation from
    LINEAR is the smoothstep re-spacing — and the non-vacuity guard below
    still passes (smoothstep alone makes SURFACE ≠ LINEAR), so the trap is
    silent. To pin the genuine `smooth > 0` bow, update face normals first;
    the worked barrel coordinates in §6.2.3 step 2 are the *normals-current*
    oracle.
  - Each case should carry a **non-vacuity guard**: run LINEAR on the same
    fixture and assert the non-linear result differs, so a too-flat fixture
    cannot silently make the assertion meaningless. (Note the guard does
    **not** distinguish a real off-chord bow from the on-chord smoothstep
    re-spacing — both make SURFACE ≠ LINEAR. For SURFACE at `smooth > 0`,
    pair it with the normals refresh above, or additionally assert the bow's
    *off-chord* magnitude directly, to be sure the bow — not just the
    re-spacing — is being exercised.)

- **`cuts ≥ 2` open strip and closed band.** The §6.1 multi-ring band:
  `cuts = N` inserts `N` parallel rings, splitting the strip into `N + 1`
  quad rows (`(N + 1)·k` quads). Pins the §6.1.1 multi-cut of each rung
  into `N + 1` segments, the §6.1.2 level-aligned ladder fill (level `j`
  on one rung pairs with level `j` on the next), and the §6.1.3
  element-count deltas (open: `N` times the §4.1 open deltas; closed: `N`
  times the §4.1 closed deltas, with the wrap-around cut closing each of
  the `N` rings). An open `1 × 3` strip at `N = 2` lands 16 V / 24 E /
  9 F; a closed `k = 4` band at `N = 3` lands 20 V / 36 E / 16 F.
