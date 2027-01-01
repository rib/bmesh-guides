# Edgeloop Fill

This document describes the **edgeloop-fill** operation: the "I have a closed
loop of edges and I want one face spanning it" tool. The input is a *buffer of
edges* that forms one (or several) **simple closed loop(s)**; the operator
orders each loop's vertices into a cycle and caps it with a **single n-gon
face**. It creates no vertices and no edges — every face it makes is built on
edges that already exist — and it performs no triangulation.

It is the kernel behind the editor's "make face/edge" command (the *F* key)
when the selection is already a closed ring of edges with no face inside. Where
[triangle-fill](TRIANGLE_FILL.md) takes an arbitrary edge *net*, discovers the
regions it bounds, and tiles each with a sweep **triangulation**, edgeloop-fill
is the strict special case: the input must already be clean closed loops, and
each loop becomes exactly **one** face. There is no fill engine, no projection
plane, no Delaunay question — just "order the cycle, build the n-gon."

[![An empty wire hexagon above and one undivided face below. Six clockwise arrows follow the same six edges.](../assets/illustrations/edgeloop-fill-hexagon-light.webp)](../assets/illustrations/edgeloop-fill-hexagon-light.webp)

*View from `+z`. Create the wires in the order `(0,1)`, `(1,2)`, `(2,3)`,
`(3,4)`, `(4,5)`, `(5,0)` and pass them in the same buffer order. The first
pair starts the walk at 0. Edge (0,1) attached to 0 before (5,0), so the
walk leaves for 1. No side votes. The 0–0 tie keeps the clockwise direction
and puts the face head at 5, the last vertex before the return to 0 (§5).
Each inset dot starts an arrow along its corner’s outgoing edge.
Follow 5 → 0 → 1 → 2 → 3 → 4 → 5.*

<details markdown>
<summary>Text diagram</summary>

```
   input: a closed loop of 6 edges            after edgeloop_fill:
   (no face inside)                           one hexagonal n-gon

        2 ___________ 3                        2 ___________ 3
        /             \                        /############# \
       /               \                      /###############\
      1                 4          ===>       1#################4
       \               /                      \###############/
        \             /                        \#############/
         0 _________ 5                          0 _________ 5

   six boundary edges, no interior            one face, six corners,
                                              the six edges reused as-is
```

</details>

The single most important fact about this operator — the one that resolves a
standing open question in
`../../bmesh-parity/FOLLOWUPS.md` under
"Fill family ↔ CDT" — is that **edgeloop-fill is not a triangulation operator
and therefore does not consume the
Constrained Delaunay triangulation prerequisite.**
A single n-gon over a closed loop needs no interior diagonals, no sweep, and no
circumcircle test; the operator just hands the ordered vertex cycle to the
n-gon face constructor. See §1.1.

The face-creation step builds a single n-gon over each loop's ordered vertex
cycle. It never creates an edge: each side of the n-gon is an existing edge
between two consecutive loop vertices, the input loop edge itself unless a
parallel twin is found first (§5.2). The operator fixes the new face's winding
itself: a walk orders the loop's vertices, and a vote over the faces already on
those sides decides whether the n-gon runs in walk order or against it (§5).

---

## 1. Parameters

At the operator (BMOP) level edgeloop-fill takes one element buffer and two
knobs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge buffer | (required) | The loop edges to cap. The operator collects the loops' vertices from these edges and orders each loop by walking it (§3, §5). To succeed, the edges must form one or more *simple closed loops* — every vertex touched must carry **exactly two** of the input edges (§4). Membership alone decides which loops are capped. The buffer's order feeds the walk: each loop is walked from its earliest buffer edge (§5.1). |
| `mat_nr` | int | `0` | The material index stamped onto every face the operator creates. |
| `use_smooth` | bool | `false` | When set, each created face is flagged smooth-shaded; otherwise it is flat. A per-face attribute only — it does not change topology. |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `faces.out` | face buffer | Every **new** face the operator created — one n-gon per closed loop, in storage order (§5). A loop whose face already existed (§6) contributes nothing to this slot. |

There is **no `normal` parameter** (unlike triangle-fill): edgeloop-fill has no
projection plane to choose, because it never triangulates. Winding is settled by
the walk and the vote of §5, which read the mesh's connectivity and the buffer's
order and never a position. The operator carries the normals-recalc flag, so
when it runs as the outermost operator each new face's stored normal is
recomputed from that winding as the operator returns
([`../BMESH.md`](../BMESH.md) §11.3).

The operator carries the `NORMALS_CALC` and `SELECT_FLUSH` type flags.

### 1.1 Edgeloop-fill is not a triangulation — no CDT dependency

This is the load-bearing classification fact. Edgeloop-fill produces, per closed
loop, **one face with as many corners as the loop has vertices**. It introduces
no interior edge and no interior vertex, so there is no triangulation to
compute, no choice of diagonals (contrast
[`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §1.2.4), and no circumcircle or
Delaunay question of any kind.

**Consequence for the CDT prerequisite.** The
FOLLOWUPS "Fill family ↔ CDT" breakdown listed
edgeloop-fill among the "likely CDT consumers." That guess resolves to **no:
edgeloop-fill does not consume the `CdtProvider`.** It is the *cheapest* member
of the fill family — strictly an ordering pass plus one n-gon construction. A
loopmesh implementation needs only a cycle walk and the n-gon face builder; it
must not reach for a triangulation library. (The CDT remains relevant only to
fill operators whose contract is genuinely "Delaunay triangulation of a
constrained region," which this is not.) Because the output is a single n-gon —
not a non-unique triangle soup — edgeloop-fill is also **directly
isomorphism-comparable** against BMesh, with no need for the invariant/property
comparison layer triangle-fill's raw fill requires (§8).

---

## 2. The structural picture

The operator is purely **additive over a fixed vertex and edge set**:

- **No vertex is created.** Every corner of every output face is an existing
  endpoint of an input edge.
- **No edge is created.** The n-gon reuses existing edges only: each side of the
  new face is an existing edge between two consecutive loop vertices, the input
  loop edge itself unless a parallel twin is found first (§5.2). The operator
  never adds a diagonal, because there is no triangulation. (If a required edge
  were somehow absent the face construction would fail for that loop; for
  well-formed loop input this never happens.)
- **One face is created per closed loop**, spanning that loop's full vertex
  cycle, wound as §5 gives, stamped with `mat_nr` and optionally the smooth
  flag.

The radial-cycle consequence: each side of the cap gains exactly **one** face on
its radial cycle. The side is the loop edge unless §5.2's lookup finds a parallel
twin first, in which case the loop edge gains none. An edge that previously
bordered no face (a free wire loop) now borders one — it becomes a boundary edge
of the new face. An edge that previously bordered exactly one face (the loop was
the rim of a hole in an existing surface) now borders two — it becomes manifold,
stitching the new face onto the surrounding surface.

---

## 3. Collecting the loop vertices and the count check

The operator first turns the edge buffer into the vertex array it will order. It
takes the buffer's edges in order, marks each one, and appends each endpoint the
first time it is seen, the edge's first endpoint before its second. Each loop
vertex is collected exactly once. The array keeps this order, and §5.1 takes its
start vertices from it.

A simple closed loop has **as many vertices as edges** (an `n`-edge cycle visits
`n` vertices). The operator leans on this directly: it sizes its vertex array to
the edge count and treats any departure from "`#vertices == #edges`" as a
rejection.

```rust
let edge_count = input_edges.len();
let mut verts: Vec<VertKey> = Vec::with_capacity(edge_count);
for e in input_edges {               // buffer order
    mark_edge(e);
    for v in e.verts {               // first endpoint, then second
        if !is_marked(v) {
            if verts.len() == edge_count {
                return Fail; // more distinct verts than edges — not closed loops
            }
            mark_vert(v);
            verts.push(v);
        }
    }
}
if verts.len() != edge_count {
    return Fail;            // fewer verts than buffer entries
}
```

`edge_count` is the number of buffer entries, so an edge listed twice counts
twice. Marking it a second time changes nothing, and it adds no vertex.

This count test alone rejects the most common malformed inputs:

- An **open chain** of `n` edges has `n + 1` vertices, so collecting the
  `(n+1)`-th vertex trips the "more verts than edges" guard → rejected.
- A closed loop with **one side listed twice**, or with a second edge parallel to
  a side also in the buffer, has `n` vertices for `n + 1` entries and trips the
  "fewer verts" guard → rejected. Other loops in the buffer are rejected with it.

Some malformed buffers pass the count check. A lone edge listed twice has two
entries and two vertices, so `[e, e]` beside a triangle has five of each. An open
chain with one edge listed twice also has equal counts. The valence check rejects
both (§4). Two parallel edges between one pair of vertices, each listed
once, pass both checks (§7).

A clean union of several disjoint closed loops still satisfies
`#vertices == #edges` overall (each loop contributes equal counts), so multiple
loops pass this gate together (§5).

---

## 4. The valence check: every loop vertex has exactly two loop edges

The count check (§3) is necessary but not sufficient — a "figure-eight" or a
branched net can have `#vertices == #edges` yet not be a union of simple loops.
The operator therefore adds a per-vertex **valence test**: counting only the
*input* (marked) edges, **every collected vertex must touch exactly two of
them**. The count runs over the vertex's disk cycle, so an edge counts once
however many times the buffer lists it.

```rust
for v in &verts {
    if marked_edge_count_around(v) != 2 {
        return Fail; // branch point, dangling end, or non-manifold junction
    }
}
```

A vertex with valence ≠ 2 in the marked set means the input is not a clean union
of simple closed loops:

- **Valence 1** — a dangling endpoint: an open chain that slipped past the count
  check via some other compensating defect, or an end of a lone edge listed
  twice.
- **Valence 3+** — a branch point or a non-manifold T-junction where three or
  more loop edges meet; the "which way does the cycle continue?" choice is
  ambiguous.

**No buffer that lists an edge twice fills anything.** To pass the count check it
must have as many vertices as entries, and so fewer distinct edges than vertices.
Each edge adds one to the valence of its two ends, so the valences average less
than 2 and some vertex fails this check.

If any vertex fails, the operator fills **nothing** and produces an empty
`faces.out`. This all-or-nothing rejection is the key behavioural contrast with
triangle-fill, which *tolerates* messy input by discovering whatever regions it
can (TRIANGLE_FILL.md §1.2.2 leaf-trim). Edgeloop-fill does not clean up its
input; it demands clean closed loops and declines otherwise.

---

## 5. Ordering each loop into a vertex cycle and building the face

Each loop is capped in three steps. A walk orders the loop's vertices (§5.1).
The operator then looks for a face already on that cycle and skips the loop if
it finds one (§6). Otherwise a vote decides whether the cap runs in walk order
or against it, and one n-gon is built (§5.2). The new face is stamped with
`mat_nr`, flagged smooth if `use_smooth` is set, and marked for `faces.out`.

The caps are built in the order of the walks, and each takes the next face slot
([`../BMESH.md`](../BMESH.md) §3). `faces.out` is filled once, after the last
loop, by a scan of the mesh's faces in storage order. The two orders agree on a
mesh with no freed face slot left to reuse. Where faces were deleted earlier, the
caps take the slot freed last first. Delete the faces in slots 2, 4 and 1, in that order, and
three caps go to slots 1, 4 and 2; `faces.out` lists the first, the third, then
the second.

The cap is a function of the mesh and the buffer. Besides its connectivity, the
mesh supplies three stored orders: each edge's endpoint order, each vertex's
disk cycle and each edge's radial entry. The buffer supplies its membership and,
for each loop, which of the loop's edges it lists first.

### 5.1 The walk

The walk takes its start vertices from the vertex array of §3, which holds the
loop vertices in the order the buffer first reaches them, an edge's first
endpoint before its second. An edge's first endpoint is `verts[0]` of its stored
pair ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2). Edge
creation sets the pair's order ([`../BMESH_API.md`](../BMESH_API.md) §3).

1. **Start.** Start at the first vertex of the array that no walk has visited
   yet. That vertex is the first endpoint of the earliest buffer edge on a loop
   not yet walked. Loops are therefore walked in the order of their earliest
   buffer edges, and each walk starts at the first endpoint of its own loop's
   earliest buffer edge.
2. **Leave.** Scan the start vertex's disk cycle forward from its disk anchor
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.1) and leave
   by the first loop edge the scan reaches. That edge need not be the buffer
   edge that chose the start.
3. **Continue.** At each later vertex, leave by the loop edge the walk did not
   arrive on. Stop when the walk is back at the start.

Write the vertices in visiting order as `w[0], w[1], …, w[n−1]`, with `w[0]` the
start.

```rust
while let Some(start) = verts.iter().copied().find(|&v| !visited(v)) {
    let mut w: Vec<VertKey> = Vec::new();
    let mut v = start;
    let mut arrived_on: Option<EdgeKey> = None;
    loop {
        // Disk order from the anchor. At `start` both loop edges qualify and
        // the one reached first scanning forward from the anchor is taken;
        // elsewhere only one qualifies.
        let leave = disk_edges(v)
            .find(|&e| is_loop_edge(e) && Some(e) != arrived_on)
            .unwrap();
        w.push(v);
        mark_visited(v);
        v = leave.other_vert(v);
        arrived_on = Some(leave);
        if v == start { break; }
    }
    cap_loop(&w);   // the §6 check, then the §5.2 vote and build
}
```

Three inputs fix a loop's walk:

- **The loop's earliest buffer edge.** It picks the start vertex.
- **That edge's endpoint order.** The start is its first endpoint, so the same
  edge stored the other way round starts the walk at its other end.
- **The start vertex's disk order.** Of its two loop edges, the walk leaves by
  the one reached first scanning forward from the anchor. In a disk cycle that
  has only gained edges, that is the one attached to the vertex earlier
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5).

Nothing else about the buffer's order affects a cap's vertices. Permuting the
buffer changes a loop's walk only by changing which of the loop's edges comes
first. It can also change the order in which the loops are capped.

### 5.2 The winding vote

Side `i` of the cap joins `w[i−1]` and `w[i]`, indices taken modulo `n`, so
side 0 is the closing side `w[n−1]`–`w[0]`. Each side is the existing edge
between its two vertices, found by a lookup from `w[i−1]` to `w[i]`. Each side is
looked up once. The vote reads the edge found and the cap is built on it, whether
the cap is kept or reversed. No edge is created.

The vote runs over the sides of one loop:

1. A side with no face casts no vote.
2. A side with one or more faces casts exactly one vote, read from its
   radial-entry loop
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2). If the
   radial-entry loop's vertex is `w[i−1]`, its face runs the side in walk
   direction: one vote `with`. Otherwise its vertex is `w[i]` and the vote is
   `against`.
3. Nothing else in the side's radial cycle is read. A side with one face is
   voted by that face. A side with two or more is voted by the face holding the
   radial entry alone, whichever way the others run.
4. The tally belongs to the loop. When one call caps several loops, each loop
   counts its own sides and no others. Loops share no vertex, so capping one
   changes no radial entry another reads.

The tally fixes the cap's vertices, listed here from its loop head
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2):

| Tally | Cap, from its loop head | Walk order |
|---|---|---|
| `with > against` | `w[0], w[n−1], w[n−2], …, w[1]` | reversed |
| `with < against` | `w[n−1], w[0], w[1], …, w[n−2]` | kept |
| `with = against` | `w[n−1], w[0], w[1], …, w[n−2]` | kept: the tie rule |

```rust
let n = w.len();
let (mut with, mut against) = (0, 0);
let mut sides: Vec<EdgeKey> = Vec::new();   // sides[i] joins w[i-1] and w[i]
for i in 0..n {
    let (from, to) = (w[(i + n - 1) % n], w[i]);
    let side = edge_between(from, to);
    sides.push(side);
    if let Some(entry) = radial_entry(side) {
        if entry.vert == from { with += 1 } else { against += 1 }
    }
}
// cap_edges[k] is the edge from cap[k] to the next corner. Here n >= 3; for a
// loop of two edges see §7.
let (cap, cap_edges): (Vec<VertKey>, Vec<EdgeKey>) = if with > against {
    // w[0], w[n-1], .., w[1] on sides 0, n-1, .., 1
    (0..n).map(|k| (n - k) % n).map(|i| (w[i], sides[i])).unzip()
} else {
    // w[n-1], w[0], .., w[n-2] on sides 0, 1, .., n-1
    (0..n).map(|i| (w[(i + n - 1) % n], sides[i])).unzip()
};
create_face(&cap, &cap_edges);
```

Two consistently wound neighbours run their shared edge in opposite directions,
so a `with` vote marks a side where a cap in walk order would clash with the
face at the radial entry. The cap takes the direction that clashes with fewer of
those faces, and keeps walk order on a tie.
[`CONTEXTUAL_CREATE.md`](CONTEXTUAL_CREATE.md) §10.3 applies the same vote to
its sorted ring.

Three cases follow:

- **Free loop.** No side has a face, so the tally is 0 to 0 and the tie rule
  applies. The cap runs in walk direction, `w[0] → w[1]`, with its loop head at
  `w[n−1]`. Its winding follows from §5.1 alone.
- **Rim of a consistently wound surface.** Every side has one face and the votes
  agree. A walk that runs the rim in the faces' direction scores `n` to 0 and is
  reversed. A walk in the other direction scores 0 to `n` and is kept. Both give
  the same cycle, each rim edge run opposite to its existing face, and they can
  differ only in the loop head.
- **Side with two or more faces.** The side's vote depends on which face holds
  the radial entry. On an edge whose radial cycle has only gained loops, that is
  the face attached last
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2).

**Parallel edges.** The side lookup returns the loop edge whenever the mesh has
one edge per vertex pair. Where a second edge joins `w[i−1]` and `w[i]`, the
lookup steps through both vertices' disk cycles together from their anchors,
testing `w[i−1]`'s edge before `w[i]`'s at each step, and takes the first edge
that joins the pair. If that is the edge outside the buffer, the vote reads its
radial entry and the cap is built on it.

The lookup from `a` to `b` and the one from `b` to `a` can find different edges:
they do exactly when both disks reach their first joining edge at the same step
and the two edges differ, since each lookup tests its own first vertex's edge
first. Creating and deleting edges cannot cause that, because parallel edges join both disks in one order.
Two things can: moving an edge's end to another vertex, as a vertex splice does,
and setting a disk anchor to another edge, as splitting a face along an edge net
does ([`../BMESH_API.md`](../BMESH_API.md) §6). The
direction of the walk then decides which edge is used. The direction of the cap
does not: a reversed cap runs the side from `w[i]` to `w[i−1]`, on the edge found
from `w[i−1]` to `w[i]`.

For example, create edge B as `(1,6)`, a face on vertices 6, 1 and 2, then edge A
as `(0,1)` and wire edges `(1,3)`, `(3,4)`, `(4,0)`. Splice vertex 6 into 0. A and
B now both join 0 and 1. A is the anchor of 0 and B the anchor of 1, so the lookup
from 0 finds A and the one from 1 finds B. The buffer holds A and the three wire
edges. Another face on `{3,4}` gives the far side a vote.

| First buffer edge | `w` | B's face runs B | Far face runs | `with` | `against` | Cap | On |
|---|---|---|---|---|---|---|---|
| A | 0, 1, 3, 4 | `1 → 0` | `3 → 4` | 1 | 0 | 0, 4, 3, 1 | A |
| A | 0, 1, 3, 4 | `1 → 0` | `4 → 3` | 0 | 1 | 4, 0, 1, 3 | A |
| `(1,3)` | 1, 0, 4, 3 | `1 → 0` | `4 → 3` | 2 | 0 | 1, 3, 4, 0 | B |
| `(1,3)` | 1, 0, 4, 3 | `0 → 1` | `3 → 4` | 0 | 2 | 3, 1, 0, 4 | B |
| `(1,3)` | 1, 0, 4, 3 | `0 → 1` | `4 → 3` | 1 | 1 | 3, 1, 0, 4 | B |

Row 5 is decided by B, which is not in the buffer. A has no face, so a vote read
from A would score 1 to 0 and reverse the cap.

### 5.3 Worked examples

In these examples `(a,b)` names an edge with `a` as its first endpoint, and
`{a,b}` names the edge between `a` and `b` whichever way it is stored. Faces are
built from their vertices in the order listed, which creates their missing edges
in the order [`../BMESH_API.md`](../BMESH_API.md) §3 gives. Wire edges are
created after the faces.

**Free quad.** `Fixture::convex_edge_loop(4, 1.0)` has vertices 0 to 3
counter-clockwise seen from `+z` and no faces. Its wire edges are created in the
order `(0,1) (1,2) (2,3) (3,0)`. Vertex 0's disk order is therefore `(0,1)`,
`(3,0)`, and each vertex `k > 0` has `(k−1,k)` before its other edge. No side
votes, so every cap below keeps walk order.

| Input | Start | Leaves by | `w` | Cap | Seen from `+z` |
|---|---|---|---|---|---|
| Buffer `(0,1) (1,2) (2,3) (3,0)` | 0 | `(0,1)` | 0, 1, 2, 3 | 3, 0, 1, 2 | counter-clockwise |
| Buffer `(1,2) (2,3) (3,0) (0,1)` | 1 | `(0,1)` | 1, 0, 3, 2 | 2, 1, 0, 3 | clockwise |
| First buffer, edge `(0,1)` created as `(1,0)` | 1 | `(1,0)` | 1, 0, 3, 2 | 2, 1, 0, 3 | clockwise |
| First buffer, edge `(3,0)` created before the other three | 0 | `(3,0)` | 0, 3, 2, 1 | 1, 0, 3, 2 | clockwise |
| Buffer `(0,1) (3,0) (2,3) (1,2)` | 0 | `(0,1)` | 0, 1, 2, 3 | 3, 0, 1, 2 | counter-clockwise |

Rows 2 to 4 each change one input of §5.1 and reverse the cap. Row 5 permutes
the buffer behind its first edge and changes nothing.

**Rim of a hole.** `Fixture::grid_3x3_center_hole()` is a 3×3 grid of quads
without its centre quad. Its 16 vertices are numbered `4y + x`, for `x` and `y`
from 0 to 3. The quads are built row by row, each listed counter-clockwise from
its lower-left vertex. The rim runs over vertices 5, 6, 10, 9, and the ring
quads run its edges `6 → 5`, `5 → 9`, `9 → 10` and `10 → 6`. Rim edge `{5,6}`
was created by the quad `1, 2, 6, 5` and is stored `(6,5)`; `{5,9}` was created
by the quad `4, 5, 9, 8` and is stored `(5,9)`. The disk scans of vertex 6 and
of vertex 5 both reach `{5,6}` before the vertex's other rim edge.

| Buffer | Start | `w` | `with` | `against` | Cap |
|---|---|---|---|---|---|
| `{5,6} {6,10} {10,9} {9,5}` | 6 | 6, 5, 9, 10 | 4 | 0 | 6, 10, 9, 5 |
| `{9,5} {10,9} {6,10} {5,6}` | 5 | 5, 6, 10, 9 | 0 | 4 | 9, 5, 6, 10 |

The first walk runs with the ring quads and is reversed. The second runs against
them and is kept. Both caps run `5 → 6 → 10 → 9`, counter-clockwise like the
ring.

**Tied vote.** A quad `0, 1, 2, 3` is built first, then a triangle `1, 4, 6`.
Wire edges `(2,5)` and `(5,4)` close the edge loop over 1, 2, 5, 4. With `{1,2}`
first in the buffer the walk starts at 1, the first endpoint the quad gave that
edge. It leaves by `{1,2}`, which vertex 1's disk scan reaches before `{1,4}`,
so `w = 1, 2, 5, 4`. Side 1 runs `1 → 2`. Its radial-entry loop is the quad's,
at vertex 1, the side's `w[i−1]`: `with`. Side 0, the closing side, runs
`4 → 1`. Its radial-entry loop is the triangle's, also at vertex 1, here the
side's `w[i]`: `against`. One vote each is a tie, so the cap keeps walk order:
`4, 1, 2, 5`.

**Side with two faces.** Triangle `0, 1, 2` is built first, then triangle
`1, 0, 3` on the same edge `{0,1}`. The second triangle's loop on that edge is
the edge's radial-entry loop and runs it `1 → 0`. Wire edges `(4,1)` and
`(0,4)`, created in that order, close the edge loop over 0, 1, 4. With `(4,1)`
first in the buffer, `w = 4, 1, 0`. Side 2, `1 → 0`, is the only side with a
face. Its radial-entry loop is at vertex 1, the side's `w[i−1]`, so the tally is
`with` 1, `against` 0 and the cap is reversed: `4, 0, 1`. A count that passed
over the shared edge (0 to 0), read the first triangle's loop on it instead
(0 to 1) or counted both faces (1 to 1) would keep walk order and build
`0, 4, 1`.

---

## 6. The `already-faced` skip

After a loop's walk and before its vote, the operator looks for a face whose
vertex cycle is the walk's, read in either direction. If one exists, the loop is
left untouched: no vote is taken, no duplicate face is made, and nothing is
added to `faces.out` for it. The answer does not depend on where the walk
started or which way it ran. A face on the same vertices in another cyclic order
does not count.

This makes edgeloop-fill **idempotent**: running it twice on the same loop caps
it the first time and is a no-op the second. In a mixed selection where some
loops are already capped and others are not, the operator fills the open ones
and skips the capped ones in a single call.

---

## 7. Edge cases

- **Single edge.** Two vertices for one entry trip the §3 count guard. Listed
  twice, the edge passes that guard and fails the valence check (§4). Nothing is
  created.
- **Loop of two parallel edges.** Two edges between the same vertices `a` and
  `b`, each listed once, pass both checks: two vertices, two edges, and two marked
  edges at each vertex. The loop is walked as `w = a, b` or `b, a`, and the §6 skip
  applies to it. If it has no face yet, the result depends on the lookups of §5.2
  from `a` to `b` and from `b` to `a`.
  - *Both find the same edge.* This is the usual case. The lookups can differ
    only after an edge's end was moved or a disk anchor was reset (§5.2), so test
    them rather than how the two edges were made. BMesh crashes, whether the loop
    is alone in the buffer or beside others, so there is no result to match. A port refuses
    the whole call: it creates nothing, for the other loops either, and returns an
    empty `faces.out`. It can test every such loop before it builds a cap, since
    capping one loop changes no lookup or face of another.
  - *They find different edges.* BMesh builds a face of two corners and returns it
    in `faces.out`. Each corner lies on the edge that the lookup from its own
    vertex finds: `a`'s on the edge found from `a` to `b`, `b`'s on the edge found
    from `b` to `a`. The vote of §5.2 is taken as for a longer loop, but it only
    places the loop head, at `w[0]` if `with > against` and at `w[1]` otherwise. In
    the terms of §5.2's code, the corners and their edges are
    `(w[0], sides[1]), (w[1], sides[0])` if `with > against`, and
    `(w[1], sides[0]), (w[0], sides[1])` otherwise. §5.2's reversed branch would
    swap the two edges.
    The stored normal is zero. Other loops in the buffer are capped as usual.
- **Open (non-closed) chain.** `n` edges, `n + 1` verts → the §3 count check
  rejects it. The operator fills nothing; it does **not** try to close the chain.
- **Branching / non-manifold input.** A vertex where three or more loop edges
  meet has valence ≠ 2 and trips the §4 valence check → nothing is created.
  Edgeloop-fill never resolves branches (that is `edgenet_prepare`/`edgenet_fill`
  territory).
- **Multiple disjoint closed loops.** Each loop gets its own walk and its own
  vote in one call (§5); the output is one n-gon per loop. The buffer may
  interleave the loops' edges in any order.
- **Already-faced loop.** The §6 skip leaves it untouched — no duplicate face,
  empty `faces.out` contribution. The operator is idempotent.
- **Free wire loop.** No side votes, so the cap keeps the walk order of §5.1
  (§5.2).
- **Rim of an existing hole.** Every rim edge has a face, so every side votes
  (§5.2). On a consistently wound surface the votes agree and the n-gon is wound
  consistently with the surface. Where the rim's faces disagree, the tally of
  §5.2 decides.
- **Loop edge with two or more faces.** It casts one vote, from its radial-entry
  loop (§5.2). The n-gon becomes one more face on that edge.
- **Non-planar closed loop.** Edgeloop-fill has no projection plane and does not
  require planarity: it caps any closed cycle with one n-gon regardless of how
  non-planar the vertices are. The resulting face is non-planar in 3D but
  topologically valid; `NORMALS_CALC` computes a representative normal. (This is
  another contrast with triangle-fill, which *projects* onto a derived plane.)
- **Collinear closed loop.** A closed loop whose vertices are collinear is still
  capped with a single (zero-area, degenerate) n-gon — there is no triangulation
  to collapse and no normal to derive, so the operator does not treat
  collinearity specially; the lone n-gon is built from the cycle as usual.

---

## 8. Equivalence and testing

Unlike triangle-fill, edgeloop-fill is **directly isomorphism-comparable**: each
loop yields exactly one n-gon over a fixed vertex/edge set, so there is no
non-unique interior triangulation to defeat the comparison (§1.1). The contract
is ordinary equivalence by isomorphism
([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)) together with each cap's
winding and loop head, which that document's carve-out obliges to match.

- The **vertex and edge sets are exactly comparable.** The operator creates
  neither, so the output verts/edges are precisely the input loop's — no drift.
- The **face set is exactly comparable** by incidence: one n-gon per loop, its
  corners exactly the loop's vertices.
- **Winding is exactly comparable for every loop.** §5 gives each cap's
  direction, for a free loop as for a rim. A test compares every face as a
  vertex cycle taken up to rotation, never up to reflection.
- **Both sides need the same inputs to §5.** An A/B test builds both meshes by
  the same construction sequence, with the same faces and edges in the same
  order and the same vertex order within each, and passes the loop edges in the
  same order, because §5.1 and §5.2 read stored orders that construction sets.
- **Parallel edges and storage order need a comparison by place in storage.** One
  that names an edge by its two vertices cannot tell twins apart, and one that
  takes `faces.out` as a set does not see its order (§5).
- **The loop head needs its own check.** A comparison that takes a face up to
  rotation cannot tell which corner §5.2 makes the cap's first. A test that pins
  the loop head reads the cap's vertex list.

Cases to cover (on fixtures from `bmesh-compat-tests/src/fixtures.rs`, or on
one-off shapes built in the test file):

- **Convex free loop → single n-gon**: cap a convex ring of `n` wire edges;
  assert one `n`-corner face over the `n` existing verts and edges, wound as
  §5.1 gives. Pin several `n` to guard arity off-by-ones.
- **Concave free loop → single concave n-gon**: the same on a ring with a reflex
  corner. The n-gon is built from the cycle with no convexity assumption.
- **Free loop, presented differently**: one free loop capped once as a baseline
  and once more for each of the three inputs of §5.1 changed alone. Each change
  can turn the walk round; on §5.3's quad each one reverses the cap.
- **Multiple disjoint loops in one call**: two separated rings; assert two
  n-gons, one per loop. With a rim whose walk is reversed listed first and a
  free loop second, the free loop's cap shows that each loop has its own tally:
  a tally shared across the call would reverse it too.
- **Rim of a hole, walk reversed and walk kept**: the same rim capped from two
  buffers that start its walk in opposite directions, one scoring `with > against`
  and one `with < against` (§5.3).
- **Tied vote**: a loop with as many `with` votes as `against` votes, each from
  a side with one face. The cap keeps walk order (§5.3).
- **Side with two faces**: a loop through an edge two faces share, where the
  radial-entry loop's single vote decides the cap (§5.3).
- **`mat_nr` / `use_smooth`**: assert the created face carries the requested
  material index and smooth flag.
- **Already-faced loop (idempotence)**: cap a loop that already has its face and
  assert a no-op (`faces.out` empty, mesh unchanged) — §6.
- **Open / branched / under-edged input (rejection)**: an open chain, a
  branch-point net, or a single edge; assert nothing is created (§3, §4).
- **An edge listed twice**: a lone edge beside a triangle, which only the valence
  check rejects, and one side of a loop, which the count check rejects.
- **Loop of two parallel edges**: with lookups that agree and with lookups that
  differ, alone and beside a triangle (§7).
- **Parallel twin outside the buffer**: the rows of §5.2's table.
- **Storage order**: three caps in one call, with no freed face slot and with slots
  freed so that the caps take them out of storage order (§5).

### Test status

The A/B arms live in `bmesh-compat-tests/tests/op_edgeloop_fill.rs`. Each drives
BMesh's `edgeloop_fill` through the `bms_edgeloop_fill` or
`bms_edgeloop_fill_out` FFI shim as the oracle and `LoopMesh::edgeloop_fill` as
the candidate, each on its own build of the same fixture.

Ten arms pin the rules of §5 on the examples of §5.3. Each makes three checks:
BMesh's cap, listed from its loop head, is the vertex list §5.2 gives; the two
meshes are equal with winding compared; and loopmesh's cap, listed from its loop
head, equals BMesh's.

- **The walk (§5.1).** The five rows of §5.3's free-quad table, in order:
  `edgeloop_fill_free_quad_baseline_walk`,
  `edgeloop_fill_free_quad_first_buffer_edge_turns_walk`,
  `edgeloop_fill_free_quad_endpoint_order_turns_walk`,
  `edgeloop_fill_free_quad_disk_order_turns_walk` and
  `edgeloop_fill_free_quad_later_buffer_order_leaves_walk`.
- **The vote's outcomes (§5.2).** The two rows of §5.3's rim table:
  `edgeloop_fill_rim_of_hole_walk_with_faces_reverses_walk_order`, scored 4 to 0
  and reversed, and
  `edgeloop_fill_rim_of_hole_walk_against_faces_keeps_walk_order`, scored 0 to 4
  and kept.
- **The tie rule (§5.2).** `edgeloop_fill_tied_vote_keeps_walk_order`, on
  §5.3's tied vote.
- **One vote per side, from its radial-entry loop (§5.2, rules 2 and 3).**
  `edgeloop_fill_side_with_two_faces_votes_from_radial_entry`, on §5.3's side
  with two faces.
- **One tally per loop (§5.2, rule 4).**
  `edgeloop_fill_two_loops_tally_votes_per_loop` caps §5.3's rim and a free
  quad beside it in one call, the rim's edges first in the buffer. The rim
  scores 4 to 0 and is reversed. The free quad scores 0 to 0 by its own tally
  and is kept.

The next arms compare the two meshes by place in storage: each edge's ends, each
face's corners and edges from its first corner, normals, the faces on each edge
from its radial entry, and `faces.out` in order.

- **An edge listed twice (§3, §4).**
  `edgeloop_fill_edge_listed_twice_{beside_a_triangle,alone}_creates_nothing`,
  `edgeloop_fill_triangle_with_a_side_listed_twice_creates_nothing` and
  `edgeloop_fill_quad_with_a_side_listed_twice_beside_a_triangle_creates_nothing`.
- **Loop of two parallel edges (§7).**
  `edgeloop_fill_digon_crashes_bmesh_when_both_lookups_find_one_edge` runs BMesh
  alone, in child processes. The arms
  `edgeloop_fill_digon_on_two_lookups_{caps_with_two_corners,beside_a_triangle_caps_both,vote_moves_the_first_corner}`
  have lookups that differ. Each fills a second time and expects nothing new.
- **Parallel twin (§5.2).** The five rows of its table, in order:
  `edgeloop_fill_twin_{reversed,kept}_cap_walked_from_0_to_1`,
  `edgeloop_fill_twin_{reversed,kept}_cap_walked_from_1_to_0` and
  `edgeloop_fill_twin_outside_the_buffer_decides_the_vote`.
- **Storage order (§5).**
  `edgeloop_fill_three_caps_by_place_{with_no_free_slot,in_freed_slots}`, the
  second on §5's example.

The other arms:

- The whole-mesh arms compare the two canonical forms with winding. They cover
  the convex free loop at `n = 4, 5, 6`, a concave free loop, two disjoint loops
  in one call, the already-faced quad and pentagon, and the open-chain,
  branch-point and single-edge rejections.
- `edgeloop_fill_rim_of_hole_caps_with_coherent_winding` caps the rim of
  `Fixture::grid_3x3_center_hole` from the first buffer of §5.3's rim table on
  both sides. It compares winding and signed face normals and checks BMesh's
  cap from its loop head.
- `edgeloop_fill_rim_of_hole_winding_independent_of_edge_order` passes BMesh
  that first buffer and the candidate the second, and compares winding and
  signed face normals. The two rows' caps differ only in the loop head, which
  this arm does not compare.
- The `faces.out` arms compare the faces the slot names by the positions of
  their corners. That checks which faces the slot holds, not their direction.
- The `mat_nr` and `use_smooth` arms read the stamp back from the cap on each
  side.

For the pass/fail state of each arm, consult the operator's matrix file.
