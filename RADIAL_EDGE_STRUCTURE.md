# The Radial Edge Structure and its Euler Operators

A reference for the radial-edge family of boundary representations and the
low-level *Euler operators* that mutate them. It describes the data structure
and the operator set in enough detail to reason about, verify, or reimplement
them independently of any particular codebase.

The structure described here descends from Kevin Weiler's **Radial Edge Data
Structure** (Weiler 1988), simplified along the lines popularised by Blender's
*BMesh*.

---

## 1. Introduction and scope

A *boundary representation* describes a solid or surface by its bounding
topology — its vertices, edges, and faces — together with the adjacency
relationships among them. The value of a boundary representation lies almost
entirely in those adjacencies: "which faces meet at this edge?", "which edges
radiate from this vertex?", "what is the next edge around this face?". A good
topological data structure answers such queries in constant or near-constant
time and lets algorithms walk the surface without searching.

This document covers two things:

1. **The data structure** — the elements (vertex, edge, loop, face) and the
   three circular linked lists (the *disk*, *radial*, and *loop* cycles) that
   connect them, and how this design derives from and simplifies
   Weiler's Radial Edge Structure.
2. **The Euler operators** — the small set of primitive, invertible topology
   operations (split-edge, split-face, their joins, and the collapse and
   separation primitives) from which all higher-level modeling operations are
   composed.

The emphasis throughout is clarity: each operator is given with its
preconditions, the exact surgery it performs on the cycles, the invariant it
preserves, and its inverse.

---

## 2. The non-manifold problem

A surface is **2-manifold** if every point has a neighbourhood that looks like
a flat disk (or a half-disk on a boundary). In mesh terms this means:

- every edge is used by **at most two** faces, and
- the faces around every vertex form a **single fan or closed umbrella**.

Classic data structures such as the **winged-edge** and **half-edge** encode
exactly this assumption: the half-edge structure stores, per directed edge, a
single "opposite" half-edge, which presumes an edge has at most two sides.
That assumption fails for many shapes that arise naturally during modeling and
especially as the result of Boolean operations:

- an edge shared by **three or more** faces (e.g. an interior wall meeting an
  outer shell);
- a **wire edge** used by **zero** faces;
- an **isolated vertex** with no edges;
- two surfaces touching at a **single vertex** or along a **single edge**
  (mixed-dimensional, "pinched" adjacency).

These are collectively called **non-manifold** configurations. Representing
them requires a structure in which an edge can carry an *arbitrary* number of
incident faces, and in which the faces around an edge can be enumerated.
Weiler's Radial Edge Structure was designed precisely to represent every
non-manifold configuration that Boolean operations can produce.

The crucial distinction is how many faces meet at a single edge. Viewed end-on
— so the edge is the point `(e)` and each incident face is a spoke — the three
cases are:

```text
       F1
         \
          (e)
```

*A **boundary** (open) edge — used by a single face.*

```text
       F1
         \
          (e)
         /
       F2
```

*A **manifold** (interior) edge — used by exactly two faces; the only case
classic winged-edge and half-edge structures can represent.*

```text
       F1
         \
   F3 ---(e)
         /
       F2
```

*A **non-manifold** edge — used by three or more faces. A half-edge structure
keeps a single "opposite" per directed edge, so it cannot represent this; the
radial cycle (§4.2) can.*

---

## 3. Weiler's Radial Edge Structure

Weiler's structure represents a complete non-manifold solid model through a
hierarchy of topological entities and a companion set of *use* entities.

### 3.1 The entity hierarchy

From largest to smallest:

- **Model** — the entire modeled object.
- **Region** — a connected volume of space; one region is the unbounded
  "outside". Regions are bounded by shells.
- **Shell** — a maximal connected set of faces, edges, and vertices that
  bounds a region. A solid has at least one shell (its outer boundary); cavities
  add more.
- **Face** — a bounded region of a surface, bordered by one or more loops.
- **Loop** — a closed circuit of edges bounding a face. A face has one outer
  loop and, if it has holes, additional inner loops.
- **Edge** — a curve segment between two vertices.
- **Vertex** — a point.

### 3.2 The "use" abstraction

The defining idea of Weiler's structure is that a single topological entity may
participate in many adjacency relationships, and each *participation* is made
explicit as a separate **use** record:

- A **face-use** represents one *side* of a face. Every face has exactly two
  face-uses, one for each orientation of its surface normal. This is what lets
  a face properly bound two different regions.
- A **loop-use** represents the use of a loop by a particular face-use.
- An **edge-use** represents the use of an edge by a particular loop-use,
  with a direction.
- A **vertex-use** represents the use of a vertex by a particular edge-use or
  loop.

The uses, rather than the raw entities, carry the directional and ordering
information. This indirection is what cleanly resolves non-manifold cases:
where an edge is shared by *N* faces, the edge owns *2N* edge-uses (two per
incident face side), and they can be organised without forcing the underlying
edge to "choose" two neighbours.

### 3.3 The radial ordering

The structure's namesake property concerns the edge-uses around a single edge.
They are arranged in **radial order** — sorted by the angular position of their
faces about the edge's axis — and grouped into adjacent pairs, each pair
belonging to one face side. Walking this radial ordering enumerates the faces
around the edge *in geometric sweep order*, which is what Boolean and
shell-classification algorithms need to decide what is "inside" between two
adjacent faces.

### 3.4 What regions and shells are *for*

Regions and shells are the part of Weiler's structure that make it a model of
*solids* — volumes of space — rather than only of surfaces. They answer a
question a pure surface representation never asks: **which side of this face is
material, and which is empty?**

- A **shell** is one connected boundary component: a maximal set of faces,
  edges, and vertices reachable from one another through the adjacency cycles.
  The outer skin of a cube is one shell; an air bubble modelled inside it is a
  second, fully enclosed shell; a stray wire edge or isolated vertex is a
  degenerate shell of its own. A shell is a *piece of boundary*.
- A **region** is one connected volume of space *bounded by* shells. A solid
  carved out of space defines at least two regions: the material interior and the
  unbounded exterior (the "outside"). Add an internal cavity and you add a third
  region — the void inside the bubble. Every region except the outside is
  enclosed by one or more shells.

The two interlock through the **face-use**. Each of a face's two face-uses faces
one region, so a face-use is the structure's record of *"this side of this face
bounds that volume."* Reading a face's two face-uses tells you the material on
either side: solid on one, void or exterior on the other.

This is exactly the information a **Boolean operation** on solids needs. To
compute A ∪ B, A ∩ B, or A − B, the modeller must, at every newly intersected
edge, decide which angular wedges of space around that edge end up inside the
result. The **radial ordering** (§3.3) supplies the sweep order of the faces
around the edge, and the region each face-use points to supplies the material
classification of the wedge between two consecutive faces. Region, shell,
face-use, and radial order together are precisely the machinery of non-manifold
solid Boolean modeling — the problem Weiler's structure was built to solve.

---

## 4. The three-cycle simplification

Most of the time interactive modeling systems do not need the full generality of
Weiler's hierarchy. The simplifications adopted by BMesh — the model this
document develops from here on — keeps the non-manifold capability but discards
machinery that interactive editing rarely uses:

- **Regions and shells are dropped.** Connectivity is recovered by traversal
  when needed rather than stored; volume classification is given up entirely
  (§4.4 explains why this loses nothing here).
- **Face-uses are dropped.** A face is single-sided; orientation is implied by
  the winding order of its boundary.
- **Loop-use and edge-use are merged into a single element**, the **loop**.
- **The radial ordering is relaxed.** The faces around an edge are kept in an
  *unordered* circular list rather than sorted by angle. This trades the
  geometric sweep order (and the algorithms that need it) for a much simpler
  structure; the set of incident faces is still fully enumerable.

What remains is four element types and three cycles.

### 4.1 The four elements

Each element is defined as much by the *references it stores* as by its
geometry — those references are what thread the elements into the three cycles
(§4.2). The exact field layouts (Rust pseudocode) are shown alongside each
cycle in §4.2; this is the conceptual version.

- **Vertex** — a single point of the mesh. Beyond its coordinates, the one piece
  of connectivity a vertex holds is a reference to one particular incident edge:
  the **disk anchor**. That edge is the entry point into the vertex's **disk
  cycle** (the ring of all edges meeting at the vertex); every other incident
  edge is reached by walking forward from it. *Which* edge the anchor is is **not
  a free choice** — it is the first edge ever attached to this vertex's disk, and if
  that edge is removed the anchor re-seats **forward, onto its disk successor**
  (§6.5), which keeps it on the earliest-attached *surviving* incident edge,
  unless an operation has set the anchor directly
  ([`BMESH_API.md`](BMESH_API.md) §7). An
  isolated vertex (no edges) holds no such reference.
- **Edge** — a connection between exactly two vertices.  An edge stores: its two
  endpoint vertices; *two* pairs of disk links (one pair per endpoint) and a
  reference to one particular **loop** that uses the edge — the **radial entry**,
  the entry point into the edge's **radial cycle** (the ring of faces sharing the
  edge). Again this is **not a free choice**: the entry is fixed by the append and
  removal rules of §6.2 and §6.5, and its identity is observable through any
  operator that reads a radial walk or a vertex loop fan. A *wire* edge — one used
  by no face — simply has no radial loop.
- **Face** — an n-gon bounded by a single closed **loop cycle**. A face stores
  *no* vertices or edges of its own; it keeps only a reference to one of its
  boundary loops — the **loop head**, the corner every face traversal starts from
  — plus its number of sides (the loop-cycle length). Its vertices and edges are
  read off that loop cycle, in winding order. The head is seated at face creation
  on the corner of the **first listed vertex**, and it moves only by the rules in
  §4.2; it is *rotationally* free in the sense that any of the `n` corners would
  describe the same polygon, but it is **not** free in practice, because operators
  read it back (§4.2, §8's carve-out). (This simplified model represents holes with
  separate faces / bridging edges rather than inner boundary loops.)
- **Loop** — one *corner* of a face: the use of a single edge by a single face
  at one of that edge's vertices. The loop is the central, connecting element.
  It references its **vertex**, its **edge**, and its **face**, and it carries
  *two* sets of cycle links at once: loop-cycle links that walk its face's
  boundary, and radial-cycle links that walk the faces around its edge — so the
  loop is a node in two of the three cycles simultaneously. A loop is
  directional, in the manner of a half-edge: its vertex is the one *at the start
  of its edge as the face is traversed*, so the loop both names a corner and
  gives it a direction along the edge.

### 4.2 The three cycles

A **cycle** is a circular doubly linked list whose *base* is the entity it
answers adjacency queries for, and whose *nodes* are the entities adjacent to
the base. Every cycle is built from the same link primitive — one `next`/`prev`
pair per node:

```rust
/// One node's place within a cycle (a circular doubly linked list).
struct Links {
    next: Ref,
    prev: Ref,
}
```

- **Disk cycle** — base: a **vertex**; nodes: the **edges** incident to that
  vertex. Answers "which edges share this vertex?". Because each edge has *two*
  endpoints, an edge participates in *two* disk cycles at once, so it stores
  **two** sets of disk links — one per endpoint vertex.
- **Radial cycle** — base: an **edge**; nodes: the **loops** that use that edge
  (one loop per incident face). Answers "which faces share this edge?". A
  boundary edge has a radial cycle of length 1; a manifold interior edge,
  length 2; a non-manifold edge, length ≥ 3; a wire edge, length 0.
- **Loop cycle** — base: a **face**; nodes: the **loops** bounding that face,
  in winding order. Answers "what is the boundary of this face?". Its length
  equals the number of sides of the face.

Each element is introduced below together with the cycle it anchors, on the
smallest mesh that exhibits it. The structs are pseudocode — real
implementations vary the storage (handles vs. pointers, packed arrays vs.
nodes); the field relationships are what matter.

[![Four dark edges meet at A. The disk starts at e0 and visits e3, e4 and e9 before returning to e0.](assets/illustrations/cycles-context-disk-light.webp)](assets/illustrations/cycles-context-disk-light.webp)

*The disk at `A` starts at the shared edge `e0`. Orange arrows show the `next` links.*

<details markdown>
<summary>Text diagram</summary>

```text
Disk at A
  e0 joins A to B on all three quads.
  The other edges at A are e3 on F1, e4 on F2 and e9 on F3.
  A.disk_start = e0
  next  e0 -> e3 -> e4 -> e9 -> e0
  prev  e0 -> e9 -> e4 -> e3 -> e0
```

</details>

[![The radial at e0 starts at F3(loop3). F3 and F1 use e0 from A to B, and F2 uses it from B to A.](assets/illustrations/cycles-context-radial-light.webp)](assets/illustrations/cycles-context-radial-light.webp)

*The radial cycle links the three uses of `e0` on the same mesh. The black arrow points to the entry at `F3(loop3)`.*

<details markdown>
<summary>Text diagram</summary>

```text
Radial at e0
  F3(loop3)  A -> B
  F1(loop1)  A -> B
  F2(loop2)  B -> A
  e0.radial_start = F3(loop3)
  next  F3(loop3) -> F1(loop1) -> F2(loop2) -> F3(loop3)
  prev  F3(loop3) -> F2(loop2) -> F1(loop1) -> F3(loop3)
```

The dotted lines project each use of `e0` to its mark on the radial
ring.

</details>

[![The boundary of F1 starts at F1(loop1) and follows the four sides back to A.](assets/illustrations/cycles-context-face-light.webp)](assets/illustrations/cycles-context-face-light.webp)

*The boundary of `F1` starts at `F1(loop1)` on `e0`. The next loop starts at `B`.*

<details markdown>
<summary>Text diagram</summary>

```text
Boundary of F1
  A --F1(loop1)--> B
  ^                |
  F1(loop4)        F1(loop2)
  |                v
  o <--F1(loop3)-- o

  F1.loop_start = F1(loop1)
  next  F1(loop1) -> F1(loop2) -> F1(loop3) -> F1(loop4) -> F1(loop1)
  prev  F1(loop1) -> F1(loop4) -> F1(loop3) -> F1(loop2) -> F1(loop1)
```

At `F1(loop1)`, the next radial link leads to `F2(loop2)` on the
same edge. The next boundary link leads to `F1(loop2)` at `B`.

</details>

#### Vertices and Disk Cycles — the edges around a vertex

[![Four wire edges meet at V. The disk chart shows both directions from e0.](assets/illustrations/vertex-disk-light.webp)](assets/illustrations/vertex-disk-light.webp)

*The disk at `V` starts at `e0`. Its `next` link leads to `e1` on the opposite side of `V`.*

<details markdown>
<summary>Text diagram</summary>

```text
          C
          | e2
  A--e0---V---e1--B
          | e3
          D

  V.disk_start = e0
  next  e0 -> e1 -> e2 -> e3 -> e0
  prev  e0 -> e3 -> e2 -> e1 -> e0
```

The four wire edges attach in order from `e0` to `e3`. Each has an empty
radial cycle.

In this second example, `B` is above `V` and `C` is on the right. Each
edge takes its name from its endpoints.

```text
 spatial view: edges meeting at V         disk cycle of V

                                 V.disk_start --.
                                                |
           B                               .-> eVA -> eVB -> eVC -> eVD -.
           |                               '-----------------------------'
      A----V----C
           |                               one circular, doubly linked ring;
           D                               V stores a single entry edge, and
                                           each edge keeps next/prev links for
   edges eVA, eVB, eVC, eVD                *each* of its two endpoints.
   all share vertex V
```

*Disk cycle of vertex `V`: a circular doubly linked ring through its incident
edges.*

</details>

```rust
struct Vertex {
    position: Vec3,
    /// Entry point into the disk cycle: the *disk anchor* — the first edge ever
    /// attached to this vertex's disk; if that edge is removed, the anchor moves
    /// forward onto its disk successor (§6.5), so it is the earliest-attached
    /// *surviving* incident edge, unless an operation has set the anchor directly
    /// (BMESH_API.md §7). Not a free choice. None if the vertex is isolated.
    disk_start: Option<EdgeRef>,
}
```

A disk cycle is keyed on a **vertex** and links together every edge that touches
it. The vertex stores a single *entry* pointer to one of its incident edges; the
rest of the ring is reconstructed by following links stored on the edges
themselves.

Because an edge joins two vertices, it belongs to two different disk cycles at
the same time — one for each endpoint. An edge therefore stores *two* pairs of
`next`/`prev` disk links, and when you walk vertex `V`'s disk the structure
selects the pair that belongs to `V` (by checking which of the edge's two
endpoints `V` is). This per-endpoint indirection is the one subtlety of the disk
cycle.

The order of edges around the vertex is a stable ring but is *not* required to
be geometrically sorted — this is one of the simplifications over Weiler's
angularly-ordered model. What it guarantees is O(degree) enumeration, counting,
insertion, and removal of the edges at a vertex, which is all most algorithms
need. It answers *"which edges — and through them, which faces — meet at this
vertex?"* and underpins vertex dissolve, valence queries, and gathering the
faces around a vertex (by combining the disk with each edge's radial cycle).

"Not geometrically sorted" is not the same as "arbitrary". The order is
*construction-determined*: it is fixed entirely by the sequence in which edges
were inserted into the disk, with no dependence on geometry. The exact insertion
rule — and the matching rule for the radial cycle — is what makes a loop-fan walk
(the loops-of-vert traversal) reproduce a single, predictable **first loop** for
a vertex; see §6.5, which an order-sensitive operator must align with to match
this model bit-for-bit.

#### Edges and Radial Cycles — the loops around an edge

[![Three quads share e0. Dotted lines project their directed uses onto the ring. The radial walk starts at F3(loop3).](assets/illustrations/edge-radial-light.webp)](assets/illustrations/edge-radial-light.webp)

*Each flat face shows `e0` with `A` on the left and `B` on the right. Only `F2` uses the edge from `B` to `A`.*

<details markdown>
<summary>Text diagram</summary>

```text
  Directed uses of e0 in the inset
  F3(loop3)  o----->o
  F1(loop1)  o----->o
  F2(loop2)  o<-----o

  e0.radial_start = F3(loop3)
  next  F3(loop3) -> F1(loop1) -> F2(loop2) -> F3(loop3)
  prev  F3(loop3) -> F2(loop2) -> F1(loop1) -> F3(loop3)
```

Each inset arrow follows one quad’s winding along `e0`. The dotted lines
project those three uses to the ring, where the arcs follow `next`.

The next example shows a different edge, `e`, viewed end-on. It has
its own radial entry.

```text
 spatial view: edge e end-on (the dot),   radial cycle of e
 each incident face drawn as a spoke,
 with its associated loop li

   F1(loop1)                               e.radial_start --.
       \                                                    |
       (e)--- F2(loop2)                       .-> loop1 -> loop2 -> loop3 -.
       /                                      '----------------------------'
   F3(loop3)
```

*Radial cycle of edge `e`: one loop per incident face; the ring's length tells
you whether the edge is wire, boundary, manifold, or non-manifold.*

</details>

```rust
struct Edge {
    /// The two endpoint vertices, as an ordered pair: `verts[0]` is the edge's
    /// first endpoint and `verts[1]` its second. Edge creation sets the order
    /// (`BMESH_API.md` §3). It has no geometric meaning, but operators read it.
    /// Always two distinct vertices: a self-loop cannot be stored (see below).
    verts: [VertexRef; 2],
    /// Per-endpoint disk links: disk_links[i] threads verts[i]'s disk cycle —
    /// these are the per-edge links the disk cycle above walks.
    disk_links: [Links; 2],
    /// Entry point into the radial cycle: the *radial entry*. The append rule
    /// (new loop splices in after the entry, entry moves onto it) and the
    /// removal rule (entry re-seats forward onto the successor when the entry
    /// itself is removed) decide which face holds it; loop reverse (§8.6) hands
    /// it to another loop of the same face. See §6.2 and §6.5. Not a free
    /// choice. None for a wire edge (no faces).
    radial_start: Option<LoopRef>,
}
```

An edge's endpoints are always two different vertices. A self-loop, an edge
from `v` back to `v`, has no valid representation. The disk walk picks the link
pair for vertex `v` by testing whether `v` is the edge's second endpoint: if so
it uses `disk_links[1]`, otherwise `disk_links[0]`. A self-loop has to sit in
`v`'s disk once per endpoint, but the test gives the same answer both times, so
both insertions write `disk_links[1]` and `disk_links[0]` is never threaded. The
second insertion overwrites the first and breaks the ring, and removing the edge
later leaves the ring undefined. Edge creation therefore requires distinct
endpoints ([`BMESH_API.md`](BMESH_API.md) §3), and operators that merge vertices
delete or refuse an edge that would collapse onto one vertex (§11).

A radial cycle is keyed on an **edge** and links together the loops that use it
— exactly one loop for each face attached to the edge. The edge stores an entry
pointer to one such loop — its **radial entry**, a specific loop, not an
arbitrary one (§6.2, §6.5) — and the loops are then chained to one another
through radial `next`/`prev` links.

Because there is one loop per incident face, the *length* of the radial cycle
classifies the edge directly:

- **0** — a wire edge, with no faces at all;
- **1** — a boundary (open) edge, used by a single face;
- **2** — a manifold interior edge, shared by exactly two faces;
- **≥ 3** — a non-manifold edge, shared by three or more faces.

This is the most important departure from a classic half-edge structure. A
half-edge pairs each edge with exactly two opposing half-edges and so *cannot*
represent more than two faces on one edge. A radial cycle is an arbitrary-length
ring, so it represents non-manifold fans directly. As with the disk cycle the
loops are linked in a stable ring rather than sorted by angle around the edge.
It answers *"which faces share this edge?"* and is central to edge collapse,
edge dissolve, manifold/boundary classification, and extrude (which must wall
off exactly the boundary edges of a selection).

As with the disk, the radial ring's order is *construction-determined* rather
than geometric, but it follows a **different** insertion rule from the disk — and
the two rules' interaction is what fixes the first loop of a vertex fan (§6.5).

#### Faces and Loop Cycles — the loops around a face

[![Four loops trace the boundary of F0. Each blue dot marks the start of a directed edge use. The chart shows both walks from L0.](assets/illustrations/face-loop-light.webp)](assets/illustrations/face-loop-light.webp)

*The boundary of `F0` starts at `L0`, which uses `e0` from `v0` to `v1`. Follow the orange arrows to the next loop.*

<details markdown>
<summary>Text diagram</summary>

```text
       v3 <--L2/e2-- v2
       |             ^
     L3/e3    F0   L1/e1
       v             |
       v0 --L0/e0--> v1

  F0.loop_start = L0
  next  L0 -> L1 -> L2 -> L3 -> L0
  prev  L0 -> L3 -> L2 -> L1 -> L0
```

The next diagram places `v0` at the top left. It labels `F0`
as `face` and `L0` through `L3` as `loop0` through `loop3`.

```text

spatial view: a quad face

     ┌─────────────e0────────▲───────┐
     ▼                       │       ▼
 ┌─► v0──────────loop0───────┴─────►v1 ◄─┐
 │   ▲             ▲                 │   │
 │   │             │                 │   │
 │◄──┤             │                 │   │
 │   │             │                 │   │
 e3 loop3         face            loop1 e1
 │   │                               │   │
 │   │                               ├──►│
 │   │                               │   │
 │   │                               ▼   │
 └─► v3◄─────┬────loop2─────────────v2 ◄─┘
     ▲       │                       ▲
     └───────▼─────e2────────────────┘

face.loop_start ----.
                    |
             .-> loop0 -> loop1 -> loop2 -> loop3 -.
             |                                     |
              -------------------------------------
```

*Loop cycle of `face`: a circular doubly linked ring of its corner loops, in
winding order; each loop names one vertex, one edge, and the face.*

</details>

```rust
struct Face {
    /// Entry point into the loop cycle: the *loop head* — the corner every face
    /// traversal starts from. Seated at creation on the corner of the face's
    /// first listed vertex; re-seated forward onto the next corner if that loop
    /// is destroyed; moved deliberately by a small, named set of operators (see
    /// "The face's loop head", below). Not a free choice.
    loop_start: LoopRef,
    /// Number of sides == loop-cycle length.
    len: u32,
}
```

A loop cycle is keyed on a **face** and links together the loops that bound it,
in winding order. The face stores an entry pointer to one of its loops together
with the cycle length (its number of sides); the loops are chained through loop
`next`/`prev` links.

**The face's loop head.** Of the three cycle entries this is the one with the
weakest claim on the *shape* of the mesh — rotate it and the face still bounds the
same polygon with the same winding, so a topology-only comparison cannot see it
(which is why [`MESH_COMPARISON.md`](MESH_COMPARISON.md) carves all three entries
*out* of its "free to differ" list rather than leaving them to the isomorphism
check). That is exactly the
argument that made "any one boundary loop" tempting, and it is wrong for the same
reason it was wrong for the disk anchor and the radial entry: **operators read the
head back, and what they compute from it lands in the mesh.** Two that do:

- **Fan triangulation** starts its fan at the face's head corner, so the head fixes
  the diagonal a quad is cut on. The tie between the head and the fan's first corner
  is made explicit in
  [`operators/FLIP_QUAD_TESSELLATION.md`](operators/FLIP_QUAD_TESSELLATION.md) §3
  (and §5, the algorithm): with corners enumerated from the head, the fan-from-first
  rule draws the diagonal *head-corner → opposite corner*. (The triangulation
  methods themselves are catalogued in
  [`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md); it is the FIXED
  quad method that this bullet is about.)
- **Flip-quad-tessellation** ([`operators/FLIP_QUAD_TESSELLATION.md`](operators/FLIP_QUAD_TESSELLATION.md))
  is an operator whose *entire* effect is advancing a quad's head by one corner. It
  changes no geometry, no incidence and no winding — and it is meaningful only
  because the previous bullet then draws a different diagonal. An implementation
  for which the head were genuinely "any one loop" could not implement this
  operator at all.

So the head is seated and moved by rule, like the other two:

- **At creation**, the head is the corner of the face's **first listed vertex** —
  the loop minted first as the face is built (§3's perimeter contract fixes the
  *edge*-mint order; the *loop* order is simply the listed vertex order).
- **On removal of the head loop itself** — a corner is destroyed only by a *join*
  (JEKV §8.2 drops the corner at the killed vertex; JFKE §8.4 and the edge collapse
  §8.5 drop corners as they merge faces) — the head re-seats **forward, onto the
  next corner** of the same face. No *split* destroys a corner; split-face's effect
  on the head is a deliberate re-seat, its own bullet below.
  This is the same "one step forward onto the successor" rule the disk anchor and
  the radial entry follow on removal (§6.5); all three cycle entries share it.
- **Split face** (§8.3) re-seats deliberately: whichever of the two output faces
  inherits the original head keeps it, and the *other* face's head is chosen to sit
  at the corresponding position relative to the new edge, so the two output faces'
  corner enumerations line up with the original's rather than starting at an
  arbitrary corner.
- **Flip-quad-tessellation** advances it by exactly one corner, as above.

Nothing else moves it. In particular a plain append of a loop to a face, or a
removal of a *non*-head corner, leaves it alone.

Each loop is one *corner* of the face. It records the vertex at the start of its
edge (in the face's traversal direction), that edge, and the face. Because of
this, the face stores **no** vertices or edges of its own — they are read off
the loop cycle in order, so one walk of the cycle yields both the face's
vertices and its edges in winding order.

The winding direction is consistent across the whole mesh (for instance,
counter-clockwise as seen from the face's front). This orients the face normal
and lets two faces sharing an edge traverse that edge in opposite directions —
the property that makes the radial pairing on a manifold edge meaningful. It
answers *"what is the boundary of this face?"*, and per-corner attributes such
as UVs and vertex colours live on the loops precisely because a loop is unique
to a single (face, corner) pair.

### 4.3 The loop as the shared node

The loop is what ties the three cycles together. It is the node that both the
radial and loop cycles are built from, and it carries the references that
connect a vertex, an edge, and a face:

```rust
struct Loop {
    /// Vertex at the start of this loop's edge, in winding order.
    vert: VertexRef,
    /// The edge this loop runs along.
    edge: EdgeRef,
    /// The face this loop belongs to.
    face: FaceRef,
    /// Links around the face boundary (the loop cycle).
    loop_links: Links,
    /// Links around the edge's incident faces (the radial cycle).
    radial_links: Links,
}
```

The disk cycle is the only one keyed on edges rather than loops; its links live
on the edge (two per edge, one per endpoint).

### 4.4 Why dropping regions and shells costs nothing here

Regions and shells (§3.4) were the most substantial things to discard, so it is
worth being precise about why an interactive surface modeller loses nothing by
doing so.

**The scope narrows from solids to surfaces.** Weiler's regions exist to classify
*volume* — to say which side of a surface is material. A polygon modeller
represents *surfaces*, not solids: a mesh is a sheet of faces, and whether a
closed mesh "contains material" is not a property the editor tracks or needs.
Once volume classification is off the table, regions have nothing left to
describe and face-uses have no region to point at — which is why the
simplification can collapse a face's two face-uses into a single-sided face
oriented by winding (§4 intro).

**Regions depend on the radial ordering, which is also dropped.** A region only
means something if you can name the wedge of space *between two consecutive
faces* around an edge — and that requires the faces to be in angular sweep order
(§3.3). The simplification deliberately relaxes the radial cycle to an
*unordered* ring (§4 intro). Having given up the sweep order, you could not
reconstruct regions even if you wanted to. Dropping radial ordering and dropping
regions are therefore one decision seen twice: you keep the ability to
*enumerate* the faces on an edge and give up the ability to *classify the space
between* them.

**Shells are a derived quantity, so they need not be stored.** A shell is just a
connected component of the adjacency graph. Any time an algorithm needs one — to
delete a connected piece, or to test whether two faces are reachable — it
recovers it on demand by flooding across the disk, radial, and loop cycles.
Storing shells explicitly would only add a cache that every edit has to keep
consistent, which is exactly the bookkeeping interactive editing avoids.
Operators that genuinely need connectivity compute it transiently and discard it.

---

## 5. Structural invariant and terminology

The element shapes were introduced alongside their cycles in §4 — `Vertex` with
the disk cycle, `Edge` with the radial cycle, `Face` with the loop cycle, and
the connective `Loop` (plus the shared `Links` primitive). This section gives
the invariants that tie them together, and maps the terminology back to
Weiler's.

### 5.1 The core invariant

For every loop reachable from a face's loop cycle:

> `loop.edge` connects `loop.vert` and `loop.loop_links.next.vert`.

That is, a loop spans from its own vertex to the vertex of the next loop in the
face, and its edge is exactly the edge between those two vertices. This single
invariant ties the loop cycle, the vertex references, and the edges together;
most structural bugs manifest as a violation of it.

Every edge also joins two distinct vertices:

> `edge.verts[0] != edge.verts[1]`.

With the loop invariant, this means consecutive corners of a face always sit on
different vertices. §4.2 explains why the disk cycle cannot hold an edge that
breaks the rule.

### 5.2 Terminology map

| Weiler entity        | Three-cycle term      | Role                                  |
|----------------------|-----------------------|---------------------------------------|
| Vertex               | Vertex                | A point                               |
| Edge                 | Edge                  | Curve between two vertices            |
| Loop (face boundary) | Loop cycle            | Closed circuit bounding a face        |
| Loop-use + Edge-use  | Loop                  | One directed corner of a face         |
| Face                 | Face                  | An n-gon (single-sided here)          |
| Edge-uses around edge| Radial cycle          | Faces incident to an edge (unordered) |
| Edges around vertex  | Disk cycle            | Edges incident to a vertex            |
| Shell                | (recovered by walk)   | Connected boundary component — not stored |
| Region               | (not represented)     | Volume / material classification — out of scope |

---

## 6. Cycle traversal

All three cycles are circular: following `next` repeatedly returns to the
starting node. Traversal therefore stops when the start node is reached again.

### 6.1 Disk cycle — edges around a vertex

Because the disk links live on the edge and are keyed per endpoint, traversal
must select the correct link set at each step by asking which endpoint of the
current edge is the hub vertex.

```rust
fn disk_edges(mesh: &Mesh, v: VertexRef) -> impl Iterator<Item = EdgeRef> {
    let start = mesh[v].disk_start;
    let mut current = start;
    std::iter::from_fn(move || {
        let e = current?;
        // Advance using the disk links belonging to `v` on edge `e`.
        let slot = mesh[e].verts.iter().position(|&x| x == v).unwrap();
        let next = mesh[e].disk_links[slot].next;
        current = if Some(next) == start { None } else { Some(next) };
        Some(e)
    })
}
```

### 6.2 Radial cycle — faces around an edge

The radial walk starts at the edge's **radial entry** — the loop the edge's
single stored radial pointer names. *Which* loop that is, and how it moves as
loops are appended and removed, is the subject of §6.5; it is **not** a free
choice, and it is not interchangeable with "whichever loop was attached first".
The rule in one line, stated here because this is the traversal every operator
reaches for:

> **The radial entry.** An edge stores exactly one pointer into its radial
> cycle. On an append, the new loop is spliced in **immediately after** the
> current entry and the entry is re-seated **onto the new loop** (§6.5). On a
> removal, the entry is re-seated **forward**, onto the removed loop's radial
> successor, and only when the removed loop *was* the entry (§6.5). A radial
> traversal starts **at the entry** and runs forward. For a cycle built purely
> by appends, that means it visits the **last-attached** loop first.

Every order-sensitive consumer — the vertex loop fan (§6.5), the edge split's
rebuild (§8.1), the edge splice (§8.7) — is defined against *this* traversal.
An implementation whose stored pointer is a head pinned to the first-attached
loop instead (see §6.5's "Implementation asymmetry" box) must still start its
walk at the **entry**, which in that layout is a *derived* quantity, `head.prev`:
reading the stored head directly yields a walk rotated by one, and every consumer
that takes the walk's first element, or re-appends its elements in walk order,
inherits the rotation. And that derivation is only valid if the layout **also**
re-seats `head := head.next` when the *entry* is removed (§6.5, Consequence 2);
without that, the derived entry slides backwards the first time an entry loop
leaves the cycle. Storing the entry outright — as this model does — avoids the
whole hazard.

```rust
fn radial_loops(mesh: &Mesh, e: EdgeRef) -> impl Iterator<Item = LoopRef> {
    let start = mesh[e].radial_start;   // the ENTRY (§6.5) — not "the first loop attached"
    let mut current = start;
    std::iter::from_fn(move || {
        let l = current?;
        let next = mesh[l].radial_links.next;
        current = if Some(next) == start { None } else { Some(next) };
        Some(l)
    })
}

/// The faces incident to an edge are just the faces of its radial loops.
fn edge_faces(mesh: &Mesh, e: EdgeRef) -> impl Iterator<Item = FaceRef> + '_ {
    radial_loops(mesh, e).map(move |l| mesh[l].face)
}

/// Manifold-ness of an edge is the length of its radial cycle.
fn edge_radial_count(mesh: &Mesh, e: EdgeRef) -> usize {
    radial_loops(mesh, e).count() // 0=wire, 1=boundary, 2=manifold, >=3 non-manifold
}
```

### 6.3 Loop cycle — boundary of a face

```rust
fn face_loops(mesh: &Mesh, f: FaceRef) -> impl Iterator<Item = LoopRef> {
    let start = mesh[f].loop_start;
    let mut current = Some(start);
    std::iter::from_fn(move || {
        let l = current?;
        let next = mesh[l].loop_links.next;
        current = if next == start { None } else { Some(next) };
        Some(l)
    })
}

/// The face's vertices, in winding order, read off its loops.
fn face_verts(mesh: &Mesh, f: FaceRef) -> impl Iterator<Item = VertexRef> + '_ {
    face_loops(mesh, f).map(move |l| mesh[l].vert)
}
```

To walk a face in the opposite winding, follow `loop_links.prev` instead.

### 6.4 A useful derived query

Finding the loop of a given face that lies on a given edge is needed by
several operators (notably the face-join):

```rust
fn face_loop_on_edge(mesh: &Mesh, f: FaceRef, e: EdgeRef) -> Option<LoopRef> {
    face_loops(mesh, f).find(|&l| mesh[l].edge == e)
}
```

### 6.5 Loops around a vertex, and the deterministic *first* loop of a fan

The three cycles above each answer adjacency for a *single* base element. A
fourth, derived traversal — the **loops-of-vert** walk, or *vertex loop fan* —
enumerates every face *corner* incident to one vertex. It is not a stored cycle;
it is *composed* from the disk and radial cycles. A face has one corner at a vertex
`v` (a loop whose `vert` is `v`) for each time its boundary visits `v`, and the fan
yields every such corner once. Most faces visit `v` once. A face that visits it twice
appears twice in the fan, at two different places.

Most callers only care that the walk visits each incident corner once. But a
family of customdata operators cares about *which corner comes first* — they
park an accumulated value on, or broadcast a raw value from, the **first** loop
the fan yields (see [`POINTMERGE_FACEDATA.md`](operators/POINTMERGE_FACEDATA.md)
§6, whose phase-one accumulator and phase-two non-has-math broadcast both key off
that first corner). For those operators the first loop is **observable**, so an
implementation that wants to match this model must reproduce the same first loop.
A second family cares about the **whole** order, not merely its head: a scan that
keeps a running "best so far" under a *strict* comparison resolves every tie in
favour of whichever candidate the fan yielded **earlier**, at any position — see
[`operators/SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) §7.0.1's
fewest-corners carrier search, which scans the fan to its end. This section pins
both: how the first loop is determined, and how the fan proceeds after it. Both
are **fully reproducible from construction order** — there is no residual
nondeterminism.

#### Composing the fan

The walk threads the disk and radial cycles together, but the two cycles are not
threaded in the naive way, and the difference is observable. Before the steps,
one definition the rest of this section leans on:

> **Corner edge.** Each time a face `f` visits `v` it has *two* of its edges there, but
> exactly **one** loop whose `vert` is `v` — its **corner at `v`**. That loop
> sits on exactly one of the two edges: the one `f` traverses *away* from `v` in
> winding order. Call that the corner's **corner edge at `v`**. The other edge at `v` —
> the one `f` arrives on — carries `f`'s loop too, but that loop's `vert` is the
> *far* endpoint, not `v`.

The fan is keyed on **corner edges**, not on incident edges:

1. **Seed edge.** Start at `v`'s disk-entry edge (`v.disk_start`, the *disk
   anchor*). Walk the disk forward until the first edge that carries a loop (a
   non-wire edge); call it `e0`.
2. **First loop.** Take `e0`'s **radial entry** loop (the loop `e0.radial_start`
   names — see below) and **corner-adjust it to `v`**: if its `vert` is already
   `v` it is the fan's **first loop**; otherwise step one corner forward along
   its face (`loop_links.next`), which lands on `v`. Yield it. Its face is the
   fan's first face; its edge is that face's **corner edge**, which is *not
   necessarily* `e0`. Call it `e_cur`.
3. **Finish the current corner edge's group.** Walk `e_cur`'s radial cycle
   forward from the loop just yielded, yielding every loop whose `vert` is `v`
   and **skipping** loops whose `vert` is the far endpoint (those belong to faces
   whose corner at `v` lives on some *other* edge, and they will be yielded
   there). Stop on wrap-around.
4. **Advance.** Step forward through `v`'s disk from `e_cur` to the next edge
   that carries at least one loop with `vert == v` — i.e. the next edge that is
   some incident face's **corner edge**. That edge's group starts at the first
   `v`-vert loop found walking forward from **its** radial entry (there is no
   corner-adjust hop here; that hop happens only for the seed in step 2). Repeat
   from step 3.
5. **Stop** once every incident face-corner has been yielded.

So the fan is "**for each corner edge in disk order, for each corner
at `v` on that edge, in that edge's radial order**". Three consequences,
each of which an implementation can get wrong independently:

- **Each corner at `v` is yielded exactly once**, not once per
  (face, incident-edge) pair. The grouping key is the corner's own edge, and a
  corner has exactly one of those, so no de-duplication is needed and none is
  performed. Removing repeated faces would drop a corner of a face that visits `v`
  twice. A walk phrased as "for each incident edge, for each face on that
  edge" reaches every corner **twice** (once at each of its two edges at `v`) and is
  therefore *not* this walk — de-duplicating it by first occurrence does not
  repair it either, because it yields faces in a **different order** (it can
  surface a face at its *arrival* edge, which the real walk never does).
- **The disk order of the groups begins at the first face's corner edge**, not at
  `e0`. When the seed's corner-adjust hop moves the first loop onto the face's
  other edge, the whole group sequence is rotated to start there; `e0`'s own
  group is then reached last, on the wrap.
- On a **consistently wound manifold** vertex the groups are singletons — each
  edge at `v` is the corner edge of exactly one of its two faces — so the fan
  degenerates to "one face per edge, in disk order from the first face's corner
  edge". Groups of size ≠ 1 only arise with non-manifold radial cycles or
  inconsistent winding, where an edge may be the corner edge of several faces, or
  of none.

The two ordering questions that fix the *first* corner are therefore: **which
edge does the disk walk reach first** (`e0`), and **which loop does that edge's
radial entry point at**. Both are answered below. (An order-sensitive
consumer of the *whole* fan, not just its first corner, needs the group rule
above as well — see
[`operators/SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) §7.0.1, whose
carrier search scans the fan to its end and takes the first minimum.)

#### The disk's anchor edge — first-attached wins, and the walk runs forward from it

The disk-entry pointer `v.disk_start` (the *disk anchor*) is set the **first**
time any edge is attached to `v`, and edge *insertion* into a non-empty disk
splices the new edge in just *before* the anchor without moving the anchor. The
consequences, which together make the disk order reproducible:

- `v.disk_start` stays pinned to the **first edge ever attached** to `v` (until
  that edge is removed — see below), regardless of how many later edges join.
- Walking `next` from the anchor visits the incident edges in **insertion
  order**: first-attached, second-attached, third-attached, and so on, wrapping
  back to the anchor.

The disk walk in step 1 therefore reaches edges by **forward `next` steps from
the anchor**, and stops at the first non-wire one. If `v`'s first-attached edge
already carries a face (the common case — verts usually gain their first edge
*as part of* the first face built on them), `e0` is simply the anchor itself.

The single fact to internalise is that the anchor is **local to `v`**: it is the
first edge attached *to that vertex's disk*, which is **not** in general the first
edge attached to the other endpoint's disk, and **not** a global property of the
edge or the face. Two vertices of the *same* edge can have entirely different
anchors and therefore different fan first loops — see the worked `book` example
below, where the two endpoints of one shared edge resolve to different first
faces. This is why the rule cannot be stated as "such-and-such face index"; it is
a per-vertex procedure keyed on that vertex's own first-attached edge.

#### The radial's pick on `e0` — the **entry**, corner-adjusted to `v`

Once the walk reaches `e0`, it must pick **one** loop from `e0`'s radial cycle —
the loop that will be the fan's first. **The pick is `e0`'s radial *entry*** —
the loop `e0.radial_start` names, maintained by the append and removal rules
below. State it that way and it stays true for the whole life of the mesh; every
paraphrase in terms of attachment order is a special case that can expire.

The entry is maintained by two local rules, and neither consults attachment order:

- **On append**, the new loop is spliced in immediately *after* the current entry
  and the entry is re-seated **onto the new loop** ("Where a new radial loop
  splices in", below).
- **On removal**, the entry stays put unless the *entry itself* is removed, in
  which case it re-seats **forward** onto that loop's radial successor ("Where the
  entry goes when a loop is removed", below).

For a cycle that has only ever been **appended** to — never had a loop removed —
the entry *coincides* with the last-attached loop, and that coincidence is where
the radial's contrast with the disk lives (the disk anchors on the **first**
edge attached, the radial entry lands on the **last** loop appended):

- For a boundary edge (one face) the entry is trivially that one face's loop.
- For an append-only manifold edge (two faces) it is the **second** face attached.
- For an append-only non-manifold edge (≥ 3 faces) it is the **last** face
  attached — the one whose corner the fan will surface first.

**But treat that only as a *reading* of a pristine cycle, never as the rule.**
The moment any loop is removed from a radial cycle — a face killed, an edge
separated (§8.7), a radial rebuilt by an edge split (§8.1) — the cycle's forward
order stops being attachment order, and "last-attached" stops naming the entry at
all. Since §9's compositions and §8.1's SEMV routinely mutate topology *before*
something reads a fan, the post-removal cycle is the **common** case, not an
exotic one. The entry is the rule; last-attached is a coincidence of pristine
cycles.

#### Where a new radial loop splices in — after the entry, which then moves onto it

The entry pointer tells you where a radial walk *starts*; the **splice position**
tells you what it visits next, and the two are set by the same append step. This
second half of the convention is easy to leave unstated and impossible to work
without: any operator that rebuilds a radial cycle by walking the old one forward
(§8.1's edge split is the archetype) has its output order decided by it.

The rule: a newly appended loop is spliced in **immediately after the current
entry**, and the entry is *then* re-seated onto that new loop. Track a cycle
built by appending L₁, L₂, L₃, L₄ in that order and the two facts fall out
together:

```text
   append L1     cycle: L1                     entry -> L1
   append L2     cycle: L1 -> L2               entry -> L2   (L2 placed after L1)
   append L3     cycle: L1 -> L2 -> L3         entry -> L3   (L3 placed after L2)
   append L4     cycle: L1 -> L2 -> L3 -> L4   entry -> L4   (L4 placed after L3)
```

Read off this **append-only** trace (no loop has been removed yet):

- The cycle's **forward (`next`) order is attachment order** — each append lands
  the new loop at the back, because "after the current entry" *is* the back.
- The **entry is the back** of that order — which, on an append-only cycle, is the
  last-attached loop.

Composing them gives the fact operators consume on a pristine cycle: **a forward
walk from the entry visits the back of the cycle first, then wraps to the front
and runs forward from there** — i.e. Lₙ, L₁, L₂, …, Lₙ₋₁. The loop such a walk
reaches **last** is therefore Lₙ₋₁, which for a manifold edge (n = 2) is the
**first-attached** face, and for a boundary edge (n = 1) is that one face. §8.1
relies on exactly this to say where an edge split leaves the two halves' radial
entries.

Both bullets are conditioned on "append-only". Once a loop is **removed** the
forward order is no longer attachment order (see the removal subsection below,
and its removal→append→removal trace), and only the two *local* rules — append
after the entry and re-seat onto it; remove and re-seat forward — remain true.
That is why the pick is stated as **"the entry"**, not as "the last-attached
loop": the former is invariant, the latter is a reading that expires.

The contrast with the disk survives the caveat, and it is the single most
error-prone detail when aligning an implementation: the disk keeps its **anchor**
pinned to the *first* edge attached, while the radial **entry** moves forward onto
each newly appended loop. It is easy to assume both cycles share a convention.
They do not, and the difference is *observable*: it decides the fan's first loop
on any `e0` adopted by more than one face.

> **Implementation asymmetry — how the entry is *stored*.** Some implementations
> splice each newly-attached radial loop in as the **predecessor** of a *fixed
> head* pinned to the first-attached loop, and never re-seat that head — so their
> stored `radial_start` is the cycle's **head**, not its entry. Such a layout must
> **not** feed its stored head to a consumer that wants the entry: it must derive
> `entry := head.prev`, and that derivation is valid **only if the layout also
> re-seats `head := head.next` whenever the *entry* is removed** (Consequence 2,
> below). Without that companion re-seat the derived entry slides **backwards** on
> the first entry-removal, where this model moves it **forwards** — and every fan
> read afterwards is wrong. Two safe options, in order of preference: **store the
> entry outright** (what this model does, and what makes the rest of this section
> hold unconditionally), or keep the head-anchored layout *and* implement the
> companion re-seat. What you may **not** do is phrase the pick as "the
> last-attached loop": on any cycle that has had a loop removed, that names a
> different loop than the entry does.

Given `e0`'s entry loop, the fan's first loop is it, stepped to the
corner at `v`:

- the entry loop itself, if its `vert` is `v`; otherwise
- that loop's `loop_links.next` — the *next* loop around its face, which by the
  core loop↔edge invariant (§5.1) sits at `e0`'s other endpoint, i.e. at `v`.

In words: take the **entry** loop of `e0` and, if it is anchored at the wrong
endpoint, step one corner forward along its face so it lands on `v`. (Because a
face uses each of its edges with exactly one loop, exactly one of those two
choices is the `v`-corner.)

```rust
/// Advance one step along `v`'s disk cycle from edge `e`, using the disk
/// links keyed to the `v` endpoint of `e` (the same per-endpoint link
/// selection §6.1's `disk_edges` performs inline).
fn disk_next(mesh: &Mesh, e: EdgeRef, v: VertexRef) -> EdgeRef {
    let slot = mesh[e].verts.iter().position(|&x| x == v).unwrap();
    mesh[e].disk_links[slot].next
}

/// Edge `e`'s radial **entry** — the loop every radial walk starts at, and the
/// loop the fan's radial pick takes. This is the invariant name for it; it is
/// *not* "the last-attached loop" (that reading holds only while `e`'s radial
/// cycle has never had a loop removed).
///
/// This model stores the entry directly, so the accessor is a field read. A
/// head-anchored layout (stored pointer pinned to the first-attached loop, new
/// loops spliced in as its predecessor) must return `head.prev` here instead —
/// and must ALSO re-seat `head := head.next` on removal of the entry, or this
/// derivation goes stale (Consequence 2, below). Prefer storing the entry.
fn radial_entry(mesh: &Mesh, e: EdgeRef) -> Option<LoopRef> {
    mesh[e].radial_start
}

/// The first loop a loops-of-vert fan yields for `v` — deterministic given
/// the mesh's history (disk anchor + the current radial entries).
fn fan_first_loop(mesh: &Mesh, v: VertexRef) -> Option<LoopRef> {
    let start = mesh[v].disk_start?;            // disk anchor: first-attached edge at v
    let mut e = start;
    loop {
        if let Some(l) = radial_entry(mesh, e) {          // e's radial ENTRY
            // Land on the corner at `v`: that loop, or one step forward along
            // its face if it sits at the far endpoint.
            return Some(if mesh[l].vert == v { l } else { mesh[l].loop_links.next });
        }
        // Skip wire edges; advance forward in disk insertion order.
        e = disk_next(mesh, e, v);
        if e == start { return None; }           // no incident face: empty fan
    }
}

/// The full fan, in order: every face corner at `v`, exactly once.
/// The first loop is `fan_first_loop`; the rest follow the corner-edge grouping
/// of "Composing the fan" above.
fn fan_loops(mesh: &Mesh, v: VertexRef) -> Vec<LoopRef> {
    let total = corner_count_at(mesh, v);        // # of incident face-corners at v
    let Some(first) = fan_first_loop(mesh, v) else { return vec![] };

    let mut out = Vec::with_capacity(total);
    let mut group_first = first;                 // first loop of the current group
    let mut cur = first;

    while out.len() < total {
        out.push(cur);

        // Next v-corner within the current corner edge's radial cycle.
        cur = radial_next_at_vert(mesh, cur, v); // skips loops whose vert != v
        if cur == group_first {
            // Group exhausted: step to the next corner edge in disk order.
            let e_next = disk_next_corner_edge(mesh, mesh[group_first].edge, v);
            group_first = radial_first_at_vert(mesh, e_next, v); // from e_next's
            cur = group_first;                                   // radial entry
        }
    }
    out
}
```

Three helpers carry the rule, and each is the place a port drifts:

- `radial_next_at_vert(l, v)` — walk `l`'s edge's radial cycle forward from `l`,
  return the first loop whose `vert` is `v`, wrapping back to `l` if there is no
  other. It **skips**, it does not stop at, loops sitting at the far endpoint.
- `disk_next_corner_edge(e, v)` — walk `v`'s disk forward from `e`, return the
  first edge that carries **at least one** loop with `vert == v`. Edges that are
  wire, or that only ever carry far-endpoint loops (possible under inconsistent
  winding), are skipped.
- `radial_first_at_vert(e, v)` — walk `e`'s radial cycle forward **from `e`'s
  radial entry** and return the first loop whose `vert` is `v`. Note this is a
  *search*, not the corner-adjust hop of `fan_first_loop`: only the seed group
  hops onto the face's other edge; every later group starts from its own edge's
  entry.

Termination is by **count**, not by returning to the start loop. `total` is the number
of loops whose `vert` is `v`. It is not the number of incident faces: with a face that
visits `v` twice, a face count stops the walk before its last corner. The count
matters: the disk walk in
`disk_next_corner_edge` will happily wrap past `e0`, and it must, because when
the seed hop rotated the group order `e0`'s own group is still waiting at the
end.

#### Where the entry goes when a loop is removed — forward, onto the successor

The append rule above has an exact counterpart, and it is the half implementations
most often leave unwritten: when a loop **leaves** a radial cycle (its face is
killed, or it is peeled onto another edge by an edge separate — §8.7 — or by any
operator that disconnects a face corner from its edge), where does the entry end
up? A single loop is removed; the survivors keep their relative cyclic order,
since a removal only re-links the departing loop's two neighbours to each other.
The only open question is the **entry pointer**, and the rule is:

> **Radial removal.** Removing a loop that is **not** the entry leaves the entry
> exactly where it was. Removing the loop that **is** the entry re-seats the
> entry **forward**, onto that loop's radial `next` — the loop the traversal
> would have visited immediately after it. (Removing the only loop leaves the
> edge wire, with no entry.)

Two things follow, and both are load-bearing.

**Consequence 1 — reading the cycle is just a deletion.** Describe a radial cycle
the way every consumer sees it, as the forward traversal from the entry
`[d₀, d₁, …, dₘ₋₁]` with `d₀` the entry. Then removing any `dₖ` yields the
traversal
`[d₀, …, dₖ₋₁, dₖ₊₁, …, dₘ₋₁]` — the *same list with `dₖ` deleted*, re-read from
`d₀` when `k > 0` and from `d₁` when `k = 0`. Both branches of the rule collapse
into one sentence: **the observable order after a removal is the observable order
before it, minus the removed loop.** Nothing rotates. That is the property to
test against, and it is what makes the rule checkable without ever naming the
stored pointer.

**Consequence 2 — a head-anchored derivation of the entry breaks the moment the
*entry* is removed** (and only then — a non-entry removal is harmless).
For a cycle built purely by appends, entry = last-attached =
the back of the forward-from-first-attached order, so an implementation can (and
some do) store the *first*-attached loop and derive the entry as its predecessor.
That derivation **survives** the removal of a non-entry loop, and it **survives**
the removal of the first-attached loop itself (re-seat the stored head onto its
successor and the derived predecessor is unchanged). It does **not** survive the
removal of the **entry**: afterwards the entry must be the *first-attached* loop,
which is the **front** of the forward order, not its back — a state the
"entry = head.prev" derivation cannot express while `head` still names the
first-attached loop. Such an implementation must therefore re-seat its stored
head **as well** when the removed loop was the entry (setting `head := head.next`,
so that `head.prev` lands back on the old head), or — better — store the entry
directly, as this model does, and stop deriving it at all. The cheap trap is to
re-seat only when the *stored head* is removed: that leaves the derived entry
sliding **backwards** onto the second-to-last-attached loop, where the model
moves it **forwards** onto the first-attached one.

**Why n ≤ 2 hides the error.** At n = 1 the cycle is emptied. At n = 2 the cycle
`L₁ → L₂` (entry `L₂`) has, after removing either loop, a single survivor, which
is trivially the entry under every candidate rule. A wrong re-seat is therefore
**completely invisible below n = 3** — exactly the coincidence that lets a
first-attached radial read pass an entire manifold test suite. Any test that
means to pin this rule has to reach a radial cycle of length **≥ 3**.

Worked traces. Write `L₁ … Lₙ` for the loops in attachment order, so the
pristine traversal from the entry is `Lₙ, L₁, …, Lₙ₋₁`.

```text
n = 3   cycle  L1 -> L2 -> L3 (-> L1)      entry = L3      traversal  L3 L1 L2

  remove L1  (the first-attached loop; not the entry)
             cycle  L2 -> L3 (-> L2)       entry = L3      traversal  L3 L2
  remove L2  (a middle loop; not the entry)
             cycle  L1 -> L3 (-> L1)       entry = L3      traversal  L3 L1
  remove L3  (the ENTRY)
             cycle  L1 -> L2 (-> L1)       entry = L1      traversal  L1 L2
             *** entry moves FORWARD to L3.next = L1.
             *** A backwards re-seat (onto L3.prev = L2) would read  L2 L1.
             *** A "derive entry as head.prev" model that leaves head on L1
             *** also reads  L2 L1.  This is the discriminating case.

n = 4   cycle  L1 -> L2 -> L3 -> L4        entry = L4      traversal  L4 L1 L2 L3

  remove L1                                entry = L4      traversal  L4 L2 L3
  remove L2                                entry = L4      traversal  L4 L1 L3
  remove L4  (the ENTRY)                   entry = L1      traversal  L1 L2 L3
             *** backwards re-seat would read  L3 L1 L2.
```

In every case the surviving traversal is the pristine traversal with the removed
loop struck out — `L4 L1 L2 L3` minus `L2` is `L4 L1 L3`; minus `L4` is
`L1 L2 L3`. That is Consequence 1, and it is the whole rule.

**Removal then append — why "first-attached" is not the rule either.** Because
removing the entry lands it on the first-attached loop, "re-seat forward onto the
successor" and "re-seat onto the first-attached survivor" agree on any cycle that
has only ever been appended to. They part company as soon as a *second* mutation
follows, because after a removal the forward order is no longer attachment order.
Continue the `n = 4` trace: remove the entry `L4` (entry now `L1`, traversal
`L1 L2 L3`), then append a fresh `L5`. The append rule puts `L5` immediately after
the entry `L1` and re-seats onto it, so the cycle becomes `L1 → L5 → L2 → L3` with
entry `L5` — traversal `L5 L2 L3 L1`. Note the forward order and the attachment
order have now diverged, permanently. Now remove `L5` (the entry again): the entry
goes forward, onto `L5.next = L2`, giving traversal `L2 L3 L1`. A rule phrased as
"the entry falls back to the first-attached survivor" would say `L1` (traversal
`L1 L2 L3`); a "last-attached survivor" rule would say `L3` (traversal
`L3 L1 L2`). All three are distinguishable, and the model does **none** of the
latter two: the pointer moves **one step forward along the cycle**, and that is a
purely local operation that never consults attachment order at all.

```rust
/// Remove `l` from its edge's radial cycle. The survivors keep their cyclic
/// order; only the entry pointer can move, and it moves forward exactly once,
/// exactly when `l` was the entry.
fn radial_remove(mesh: &mut Mesh, e: EdgeRef, l: LoopRef) {
    let next = mesh[l].radial_links.next;
    if next == l {
        mesh[e].radial_start = None;            // last loop: the edge becomes wire
    } else {
        if mesh[e].radial_start == Some(l) {
            mesh[e].radial_start = Some(next);  // forward, onto the successor
        }
        // Splice `l` out of `e`'s radial cycle (§8's preamble): its radial prev
        // and next are linked to each other.
        splice_out_of_radial(mesh, l);
    }
    // `l` is now off `e`'s radial cycle, but `l.edge` is left alone: §4.3 types
    // it `EdgeRef`, not `Option<EdgeRef>`, so there is no "no edge" value to
    // write. §11's invariant 4 constrains only loops still ON a radial cycle, so
    // the stale field is harmless for the instant it persists — the caller either
    // kills `l` outright, or immediately re-points it at another edge and appends
    // it there (§8.7's edge splice does exactly this).
}
```

#### There is no third rule — an entry changes face only by an append or a removal

The append rule and the removal rule are the only ways an entry moves to a
different face. No operator picks a face to hold an entry. There is no "seat the
merged face on its perimeter" step, no "re-anchor the radial" pass, no fix-up
sweep. Every entry an operator leaves behind sits on the face the two local rules
put it on while loops were appended and removed.

Loop reverse (§8.6) writes the entry pointer without appending or removing. It
replaces the face's loop in each radial slot with another loop of the same face,
and the entry pointer follows the slot. No face changes position, and the entry
stays on the same face.

That makes predicting *any* surgery's effect on *any* edge's entry a single
question:

> **The entry-motion discriminant.** Does the surgery **append a fresh loop** to
> this edge's radial cycle?
>
> - **Yes** — the fresh loop splices in immediately after the edge's current
>   entry and the entry moves onto it (append rule). If the surgery afterwards
>   kills the faces it consumed, their loops merely *leave* (removal rule); none
>   of them is the entry any more, so nothing rotates.
> - **No** — the surgery only re-splices loops that already exist on this
>   edge, perhaps re-stamping which face owns them, or, for loop reverse (§8.6),
>   replaces a face's loop with another loop of the same face in the same slot.
>   Then the entry stays on the same face, and no face changes position in the
>   cycle. Only loop reverse changes which loop holds the entry.

Two families of surgery fall out, and every operator in this guide is in one of
them:

- **Loop-minting surgeries** *construct a face through the general face
  constructor*, which mints one fresh loop for **every edge on the new face's
  perimeter** and appends it to that edge's radial cycle. Consequence: the new
  face's loop becomes the entry of every perimeter edge. The composed
  face-join of §9 is the archetype — it builds the union as a *new* face and
  then kills its inputs.
- **Loop-preserving surgeries** re-link loops that are already on the cycle.
  Join-face-kill-edge (§8.4) is the archetype: the surviving face keeps its
  handle, the dying face's loops are re-stamped to it *in place*, and not one
  of them leaves or re-enters a radial cycle. Consequence: **no perimeter entry
  moves.** Only the killed edge's own radial cycle disappears, along with the
  edge. Loop reverse (§8.6) also belongs here: each loop it brings onto an edge
  comes from the same face and takes the departing loop's slot.

##### The trap: "creating a face" is *not* the discriminant

It is very tempting to compress the above into "creating a face seats its loop as
the entry of every edge on its perimeter". That is **false**, and the
counterexample is one of the Euler operators themselves.

Split-face-make-edge (§8.3) **creates a face** — the second half is a brand-new
face handle. Yet it moves **no** perimeter entry, because it hands the two halves
the **existing** loops (re-stamping their owner) and appends a fresh loop only to
the single new edge it makes. No perimeter edge sees a fresh loop, so no
perimeter edge's entry moves; a perimeter loop's *owning face* may change out
from under the entry pointer while the pointer itself sits perfectly still.

The discriminant is the **fresh loop on that edge's radial cycle**, never the
fresh face handle. State it any other way and split-face is a counterexample
waiting to fire.

##### The discriminating trace

Take a spine edge `e` carrying four faces, attached in the order `X`, `A`, `Y`,
`Z` — note `A` is **neither first nor last**, which is what makes the trace
discriminate. Pristine (append-only), the cycle and its traversal are:

```text
   cycle   X -> A -> Y -> Z   (-> X)        entry = Z
   traversal from the entry:  Z, X, A, Y
```

Now merge `A` with some other face `B` across a *different* shared edge, so `e`
stays on the union's perimeter. Three candidate rules, three different answers:

```text
 (a) LOOP-MINTING join  — construct the union U, then kill A and B.
       create U: append after the entry Z     X -> A -> Y -> Z -> U   entry = U
       kill A:   remove A (not the entry)     X -> Y -> Z -> U        entry = U
     traversal:  U, X, Y, Z

 (b) LOOP-PRESERVING join (§8.4) — A's handle survives and grows; B's loops
     are re-stamped in place. Nothing on `e` is appended or removed.
       cycle unchanged                        X -> A -> Y -> Z        entry = Z
     traversal:  Z, X, A, Y        (A now denotes the enlarged face)

 (c) The rule that does NOT exist: "the join seats the union on its perimeter"
     — i.e. leave the union's loop in the dead source's SLOT and force the
     entry onto it.
       cycle                                  X -> U -> Y -> Z        entry = U
     traversal:  U, Y, Z, X
```

All three are distinguishable, and the reference produces **(a)** for the
composed face-join and **(b)** for the Euler join — never (c). The difference
between (a) and (c) is *position*, not the entry pointer: both seat the union,
but only the loop-minting one puts it where an **append** puts it, immediately
after the pre-merge entry. An implementation that reaches the right answer by
forcing the entry pointer rather than by appending will agree with (a) on many
fixtures and diverge on this one.

##### Why this stayed hidden

Three separate coincidences each collapse (a), (b) and (c) onto the same
observable, and a fixture has to dodge **all three** to be a real test:

1. **Radial ≤ 2.** On a manifold perimeter edge the post-merge cycle has two
   loops, and every rotation of a two-cycle read from its entry gives the same
   sequence. Nothing below radial 3 can see any of this. (The same blind spot
   the removal rule has — see "Why n ≤ 2 hides the error" above.)
2. **A first-attached source.** If the merged-away face's loop happens to be the
   **first**-attached loop on the edge, then its slot's successor and the
   append position's successor are the same loop, and (a) and (c) coincide
   exactly. A discriminating fixture must attach the source face **in the
   middle** of the edge's radial cycle.
3. **A pristine cycle.** Fixtures built by a single pass of face creation have
   forward order = attachment order, which makes several wrong rules readable as
   right (see "Removal then append", above).

##### Reading it off, per surgery

| Surgery | Appends a fresh loop to a perimeter edge? | Effect on perimeter entries |
|---|---|---|
| Face construction (any new face, general constructor) | yes, on **every** perimeter edge | each one's entry moves onto the new face's loop |
| Composed face-join (§9) — builds the union, kills the inputs | yes (the union is a constructed face) | union's loop becomes every perimeter edge's entry, spliced after the old entry |
| Join-face-kill-edge (§8.4) — reuses a handle | no | **unchanged**, in pointer *and* position |
| Split-face-make-edge (§8.3) — mints a handle, steals loops | no (only the new edge gets fresh loops) | **unchanged**; a loop's owning face may change beneath the entry |
| Face kill | no (it removes loops) | moves forward only on edges whose entry was one of the killed loops |
| Loop reverse (§8.6) | no (the face's loop on each edge is swapped in place for another loop of the same face) | unchanged in face and position; the arriving loop takes the departing loop's slot, and the entry if the departing loop held it |

The one operational rule for an implementer: **outside the append and removal
primitives, the only entry write the model has is loop reverse's hand-over to the
arriving loop in the same slot. Any other line that moves an entry to a different
face encodes a rule the model does not have.** Get the loop churn right and the
entries follow for free — including the case of an n-way join, where "construct
the union **once**" mints exactly **one** fresh loop per perimeter edge and
therefore produces exactly **one** seat, never a chain of intermediate seats that
the reference never occupied.

#### Where the disk anchor goes when an edge is removed — forward, onto the successor

The disk has the same pair of rules as the radial, and the removal half is just as
easy to leave unwritten. The append half is stated above ("The disk's anchor edge"):
a new edge splices in **just before** the anchor and the anchor does **not** move.
The removal half:

> **Disk removal.** Removing an edge that is **not** `v`'s anchor leaves the
> anchor exactly where it was. Removing the edge that **is** the anchor re-seats
> the anchor **forward**, onto that edge's disk successor at `v` — the edge the
> disk walk would have visited immediately after it. Removing `v`'s only
> incident edge leaves `v` isolated, with no anchor.

Note the shape it shares with §6.5's radial removal, and with the face's loop head
(§4.2): **all three cycle entries re-seat one step forward onto the successor, and
only when the entry element itself departs.** One rule, three cycles. What differs
between the disk and the radial is the *append* half — the disk leaves its anchor
alone (new edge to the back), the radial drags its entry onto the new loop — and
that asymmetry is the whole reason "first-attached" is right for one and wrong for
the other (§6.2's box).

**Consequence — a disk read is a deletion, and under these two rules the anchor is
the earliest surviving attachment.** Removal only re-links the departing edge's two
disk neighbours to each other, so the survivors keep their relative cyclic order.
Writing `v`'s disk as its forward walk from the anchor, removing any edge yields
that same walk **minus the removed edge** — nothing rotates, exactly as for the
radial (Consequence 1 above). And because the disk's *append* never moves the
anchor, one further property holds that has **no** radial counterpart:

> **Disk invariant.** Under the append and removal rules, `v`'s anchor is the
> **earliest-attached surviving edge** of `v`'s disk, and the forward walk from it is
> attachment order restricted to the survivors, on a mutated mesh as on a pristine
> one. The few operations that set an anchor directly
> ([`BMESH_API.md`](BMESH_API.md) §7, `EdgesOfVert`) can start the walk at a later edge.

Induct on it: an append adds the latest-attached edge at the back and leaves the
anchor alone; removing a non-anchor edge leaves the earliest survivor unchanged;
removing the anchor moves it forward onto the next-earliest survivor. Under these two
rules alone the "first-attached" phrasing is exact, and the single property that
earns it is that **the disk's append does not drag the anchor**. A port should still
store the anchor, because a few operations set it directly
([`BMESH_API.md`](BMESH_API.md) §7). Nothing else about the append distinguishes the
two cycles: cyclically, *both* appends perform the same splice — the new element
lands at the back of the walk from the stored pointer. What differs is only which
node the stored pointer then names: the radial moves its entry onto the new loop,
so the entry becomes the newest attachment; the disk leaves its anchor alone, so
the anchor stays the oldest. Read the two appends as geometric mirrors of each
other and you would derive the *opposite* rule — splice before the anchor **and**
move the anchor onto the new edge, making the anchor the last-attached — which is
wrong. (Careful: "attached to `v`'s disk" counts *re*-attachments
too — an edge whose endpoint is swapped onto `v` (§8.5, §8.7) joins `v`'s disk at
that moment, and is ordered by *that* event, not by when the edge was first
created.)

**Why degree ≤ 2 hides a wrong re-seat.** Degree 1: the vertex is left isolated
under every candidate rule. Degree 2: after removing the anchor there is a single
surviving edge, which is trivially the anchor under every candidate rule. So — as
with the radial — a backwards re-seat is **invisible below degree 3**, and a test
that means to pin this rule needs a vertex of degree **≥ 3**.

Worked traces. Write `e₁ … eₙ` for `v`'s incident edges in attachment order, so
the pristine walk from the anchor is `e₁, e₂, …, eₙ` (attachment order — *not*
rotated, unlike the radial's).

```text
deg 3   disk  e1 -> e2 -> e3 (-> e1)      anchor = e1      walk  e1 e2 e3

  remove e2  (a middle edge; not the anchor)
              disk  e1 -> e3              anchor = e1      walk  e1 e3
  remove e3  (the last-attached edge; not the anchor)
              disk  e1 -> e2              anchor = e1      walk  e1 e2
  remove e1  (the ANCHOR)
              disk  e2 -> e3              anchor = e2      walk  e2 e3
              *** anchor moves FORWARD to e1.disk_next = e2.
              *** A backwards re-seat (onto e1.disk_prev = e3) would read  e3 e2.
              *** This is the discriminating case, and it needs deg >= 3.

deg 4   disk  e1 -> e2 -> e3 -> e4        anchor = e1      walk  e1 e2 e3 e4

  remove e1  (the ANCHOR)                 anchor = e2      walk  e2 e3 e4
  then remove e2 (the ANCHOR again)       anchor = e3      walk  e3 e4
              *** each removal advances the anchor to the next-earliest survivor,
              *** which is the disk invariant above, unrolled.
```

```rust
/// Remove `e` from `v`'s disk cycle. The survivors keep their cyclic order; only
/// the anchor can move, and it moves forward exactly once, exactly when `e` was
/// the anchor.
fn disk_remove(mesh: &mut Mesh, v: VertexRef, e: EdgeRef) {
    let next = disk_next(mesh, e, v);           // e's successor in *v's* link slot
    if next == e {
        mesh[v].disk_start = None;              // last edge: `v` becomes isolated
    } else {
        if mesh[v].disk_start == Some(e) {
            mesh[v].disk_start = Some(next);    // forward, onto the successor
        }
        splice_out_of_disk(mesh, v, e);         // relink e's disk neighbours at `v`
    }
}
```

This rule is **live on every mesh**, not an exotic corner: an edge leaves some
vertex's disk on every edge kill, every JEKV (§8.2), every edge collapse (§8.5),
and every vertex separate (§8.7) — and the fan (§6.5) reads the anchor back
afterwards. An implementation that re-seats the anchor backwards, or that lazily
re-derives it as "some surviving incident edge", diverges from degree 3 up.

#### Is it reproducible? Yes — fully, from the mutation history

There is **no residual nondeterminism** in the first-loop choice. Nothing about
it depends on geometry, floating-point values, element indices, or allocation
addresses. On a **freshly built** mesh — one that has only ever been appended to,
which is the state the fixtures below are in — it is a pure function of three
construction facts:

1. **The order edges were attached to `v`** (fixes `v.disk_start` — `v`'s anchor
   — and the forward disk-walk order → which edge is `e0`).
2. **The order faces were attached to `e0`** (fixes `e0`'s **entry**, the loop the
   radial pick surfaces; on an append-only cycle that is the last face attached).
3. **The winding of that face** (fixes whether the entry loop sits at `v` or one
   corner away — the `loop_links.next` step).

An implementation that records the *same* attachment order — edges attached to
each vertex in the same sequence, faces attached to each edge in the same
sequence, with the same winding — and that seats the same anchor and the same
radial entry will yield the **identical** first loop for every vertex.

Once the mesh is **mutated** — any loop removed from a radial cycle, any edge
removed from a disk — fact (2) stops being readable as "the last face attached",
because the removal re-seat has moved the entry (and the append rule has since
been re-applied on top of a cycle whose forward order is no longer attachment
order). What remains fully deterministic, for the whole life of the mesh, is the
*state*: the current disk anchor and the current radial entry, evolved by the
local rules (append after the entry, re-seat onto it; remove and re-seat forward).
Two implementations that apply the same local rules to the same operation sequence
hold the same anchors and entries, and therefore agree on every fan — whether or
not either one can still describe those entries in terms of attachment order.
That state, not the construction narrative, is what an order-sensitive operator
must align to.

##### Why a face-create's edge-mint order, not the face's vertex order, fixes the anchor

The one thing easy to get wrong about fact (1) is *which* edge a freshly built
face attaches to a vertex first. A face create both mints any missing perimeter
edges and appends its corners — but a perimeter is a **cycle**, so the order in
which a face-create mints its `n` perimeter edges is a property of the create
routine, **not** simply the face's vertex listing. The pattern this model uses
(and the one a parity implementation must match) mints the **closing edge first**
— the edge from the face's *last* listed vertex back to its *first* — and only
then the edges in listed order. Concretely, for a triangle listed `[a, b, c]`
the mint order is `(c,a)`, then `(a,b)`, then `(b,c)`: the **closing** edge
`(c,a)` is minted before the leading edge `(a,b)`.

That ordering is load-bearing for the anchor, because the anchor of a vertex is
the **first edge minted that touches it**:

- For vertex `a` (listed first), the touching edges are `(c,a)` and `(a,b)`, and
  `(c,a)` is minted first → `a`'s anchor is the **closing** edge `(c,a)`, not the
  leading edge `(a,b)`.
- For vertex `b`, the touching edges are `(a,b)` and `(b,c)`, minted in that
  order → `b`'s anchor is `(a,b)`.

So even for the *very first* face built, a hub-style vertex listed first does not
anchor on its "leading" perimeter edge; it anchors on the closing edge. An
implementation that mints perimeter edges in plain listed order (leading edge
first) will choose a **different** anchor and, on a shared spoke, surface a
different first corner. This is the most common construction-order divergence, so
a parity implementation must reproduce the *closing-edge-first* mint order (or
otherwise arrange that each vertex's first-attached edge matches this model's).

##### Worked example A — the closed `disk_fan(n)`: build-face 1, for *every* n

Both worked examples below are **freshly built** fixtures — nothing has been
removed from any cycle — so throughout them "the entry" and "the last-attached
loop" name the same loop, and the traces use the latter because the construction
order is what is being tracked. On a mutated mesh only "the entry" survives.

The closed fan is the case an earlier version of this section got wrong, so it is
worked end to end. `disk_fan(n)` lists face `i = [0, 1+i, 1+(i+1)%n]` for
`i = 0..n`, built in that order; vertex `0` is the shared hub. Track the hub's
anchor and the radial pick:

- **Face 0** `= [0, 1, 2]`. By the closing-edge-first mint order its edges are
  minted `(2,0)`, then `(0,1)`, then `(1,2)`. The first edge touching the hub `0`
  is the **closing** edge `(2,0)`, i.e. the spoke `0–2`. So the hub's
  **anchor is `0–2`** — *not* `0–1`. (This is exactly the closing-edge-first point
  above, and it is where the falsified "anchor = `0–1`" reasoning went wrong.)
- **Forward disk walk** from the anchor `0–2` reaches `0–2` immediately; it
  carries faces, so `e0 = 0–2`. No wire-skipping, no further disk steps.
- **Radial pick on `0–2`.** Spoke `0–2` is adopted by exactly two faces: face 0
  (which minted it as its closing edge `(2,0)`) adopts it **first**, and face 1
  `= [0, 2, 3]` (whose closing-edge-first mint order is `(3,0)`, `(0,2)`, `(2,3)`,
  so it *re-uses* the existing `0–2` as its leading edge `(0,2)`) adopts it
  **last**. The pick is `0–2`'s **entry** — here (the fixture being pristine) the
  last-attached loop, so **face 1's** loop, corner-adjusted to the hub.

So the fan's first loop for the hub is **build-face 1's** hub corner. In the test
encoding where a hub corner reads as `100 + face`, that is the value **101** — not
face 0's `100`, and emphatically not the wrap face's `100+(n−1)`.

**This is n-independent.** Nothing in the trace used `n` except to confirm the
wrap face exists. For any `n ≥ 3`: face 0 always mints `0–2` as the hub's anchor;
face 1 always re-adopts `0–2` last; the wrap face `[0, n, 1]` never touches `0–2`
at all (its hub edges are `0–n` and `0–1`). So `disk_fan(4)`, `disk_fan(6)`, and
`disk_fan(8)` **all** resolve to build-face 1 (brand 101) at the hub. Any rule of
the form `100 + (n−1)` (the wrap face) or `100 + 0` (the earliest-built face) is
wrong; the closed fan picks **neither** the wrap face nor face 0, but the face
that **re-adopts the hub's anchor spoke last** — which the canonical builder makes
build-face 1.

The corollary is therefore *not* a face-index formula. Re-ordering the build
moves the winner: build `disk_fan(6)`'s faces in the scrambled order
`[3, 0, 5, 1, 4, 2]` and the hub's anchor becomes the closing spoke of whichever
face is built first (slot 3 `= [0, 4, 5]`, anchor spoke `0–5`), the last re-adopter
of that spoke is the face built fifth (slot 4 `= [0, 5, 6]`), and the winner is
that face's hub corner — *not* build-slot 1's. The rule is the anchor-plus-last-
re-adopter **procedure**, evaluated against the actual attachment order; the
"build-face 1" answer is just what that procedure yields for the canonical,
in-order builder.

##### Worked example B — the non-manifold `book(n)`: the two spine verts differ

The `book(n)` fixture is the discriminator that proves the rule is **per-vertex-
local**, not a global face property. It lists face `i = [0, 1, 2+i]` for
`i = 0..n`; every face shares the spine edge `0–1`, whose radial cycle has
valence `n`. Vertices `0` and `1` are *both* on that one shared spine edge and
share **every** face — yet they resolve to different first faces. Trace each:

- **Vertex 0.** Face 0 `= [0, 1, 2]` mints (closing-edge-first) `(2,0)`, `(0,1)`,
  `(1,2)`. The first edge touching `0` is the closing edge `(2,0)` = spoke `0–2`,
  so `0`'s anchor is `0–2`. Forward walk reaches `0–2`; it is adopted by **only**
  face 0 (no other face lists vertex `2`), so the last-attached loop on `0–2` is
  face 0's. The hub corner is **build-face 0** (brand 100). Measured: `0 → 0`.
- **Vertex 1.** In face 0 the edges touching `1` are `(0,1)` (minted second) and
  `(1,2)` (minted third), so `1`'s anchor is the **spine** edge `0–1` (the
  first-minted of the two). Forward walk reaches `0–1`; it is the shared spine,
  adopted by **all `n`** faces, and the **last** to adopt it is face `n−1` (the
  last built). The corner is **build-face `n−1`** (brand `100 + (n−1)`). For
  `book(5)`, vertex `1 → 4` (brand 104). Measured: `1 → 4`.

The two spine verts of one shared edge land on **different** faces (0 vs `n−1`)
**because their anchors differ**: vertex `0` anchors on a private spoke (radial
length 1 → its sole face), vertex `1` anchors on the shared spine (radial length
`n` → the last-attached face). This is the decisive evidence that the first loop
is computed from *each vertex's own* anchor and forward disk walk, intersected
with the **radial entry** of the edge that walk reaches (here, the fixture being
freshly built, the last-attached loop) — never from a face index, a constant slot,
or a property of the shared edge as a whole. It is also
the prev-vs-next disambiguator: had the radial pick been seated on the
**first**-attached loop, vertex `1` would land on face 0 (brand 100), contradicting
the measured `104`. The measured `104` confirms the pick is the **entry** — which,
on this pristine cycle, is the last-attached face.

The usual event that *changes* a fixed first loop after construction is removing an
entry element. Both cycles re-seat, and both re-seat **forward onto the
successor**, per the two removal subsections above:

- Removing `v.disk_start` re-seats `v`'s **disk anchor** onto that edge's disk
  successor at `v` ("Where the disk anchor goes when an edge is removed"). By the
  disk invariant there, the anchor remains the *earliest-attached surviving* edge,
  unless an operation has set the anchor directly ([`BMESH_API.md`](BMESH_API.md) §7).
- Removing an edge's entry loop re-seats that edge's **radial entry** onto the
  removed loop's radial successor ("Where the entry goes when a loop is removed").
  Here there is **no** surviving attachment-order phrasing: after any such removal
  the radial cycle's forward order is **no longer** attachment order, so
  "last-attached" stops being a usable synonym for "the entry".

An operator that mutates topology before reading the fan must account for both
re-seats rather than assuming the original construction-order anchor still holds.
Only the local rules (disk: append behind the anchor, leave it; radial: append
after the entry, re-seat onto the new loop; both: remove and re-seat forward)
remain true for the whole life of the mesh.

#### What an implementer must do to align

To reproduce this model's first loop without copying its internals, the recipe is
a four-step procedure plus the two cycle-entry facts it depends on (the disk's
anchor and the radial's entry; "head" is reserved for the *face*'s loop head, §4.2).
The procedure (evaluate per vertex `v`):

1. **Anchor.** Take `v`'s disk anchor — the **first edge attached to `v`'s
   disk**. (Not the first edge of the mesh, not a face vertex; the first edge that
   joined *this* vertex's disk cycle.)
2. **Forward disk walk.** Step forward through `v`'s disk cycle from the anchor
   (`disk_next`) until the first edge that carries at least one loop; call it
   `e0`. If `v` has no incident face, the fan is empty.
3. **Radial pick — the entry.** On `e0`, take `e0`'s **radial entry**: the loop
   maintained by the append rule (new loop splices in after the entry, entry moves
   onto it) and the removal rule (entry re-seats *forward* onto the successor, and
   only when the entry itself is removed). *This is the prev-vs-next
   discriminator*, and it must be phrased as the entry, not as an attachment:
   - If your radial cycle **stores the entry** (this model's layout, and the
     recommended one), read the stored pointer and you are done.
   - If your radial cycle instead stores a **back-pointer** `p` seeded on the
     first loop to adopt the edge, splicing each new loop in as `p`'s predecessor
     (the disk's convention imported into the radial), then the entry is `p.prev`
     — but *only* if you also advance `p := p.next` whenever the **entry** loop is
     removed (Consequence 2, above). Be clear about what that companion re-seat
     costs the description: once it has fired, `p` is no longer "the first-attached
     loop" — it is just "the entry's successor", which is all the `p.prev` reading
     ever actually needed. "First-attached" is therefore a *seeding* rule here,
     true until the first entry removal, and **not** a standing invariant (unlike
     the disk anchor's, above). Without the companion re-seat, `p.prev` silently
     names the wrong loop on any cycle whose entry has ever been removed, and §9's
     compositions and §8.1's SEMV make that the common case. If you cannot add the
     companion re-seat, store the entry outright.
   - On an **append-only** cycle the entry happens to coincide with the last face
     to adopt `e0`. That is a *reading* of the pristine state, useful for
     hand-tracing freshly built fixtures (the worked examples above), and **not**
     the rule. Do not implement it. Picking the **first**-attached loop here is
     the way to land the wrong corner on any `e0` shared by two or more faces (it
     is exactly the error that turns `book(n)`'s vertex `1` answer from the correct
     build-face `n−1` into the wrong build-face 0).
4. **Corner-adjust to `v`.** If that loop's `vert` is already `v`, it is the
   first loop; otherwise step one corner forward along its face (`loop_links.next`)
   so it lands on `v`.
5. **For the rest of the fan** (only if you consume more than the first corner —
   a carrier search does; a broadcast does not): continue by **corner edge**, per
   "Composing the fan" above and `fan_loops`. In particular, the walk's current
   edge after step 4 is the **first loop's own edge** — which is the first face's
   corner edge, and *not* `e0` when step 4's hop fired — and each corner at `v` is
   yielded **once**, never once per incident edge.

The two cycle-entry facts the procedure reads back, which an implementation
must therefore *maintain* the same way — at construction time and through every
later mutation:

- **Disk anchor = first-attached, walk forward.** Seat each vertex's disk anchor
  on the **first** edge attached to it (not the last), and ensure forward
  `disk_next` visits edges in attachment order. Critically, the *edge-mint order
  of a face create* decides which edge a vertex sees first: this model mints a
  face's perimeter **closing-edge-first** (the edge from the last listed vertex to
  the first, then the rest in listed order), so a vertex listed first anchors on
  its closing perimeter edge, not its leading one (see "Why a face-create's
  edge-mint order…" above). A port that mints perimeter edges in plain listed
  order will choose a different anchor and must either adopt the closing-edge-first
  mint order or otherwise force each vertex's first-attached edge to match. And
  when an edge *leaves* a disk, re-seat the anchor **forward** onto its successor —
  and only when the departing edge was the anchor ("Where the disk anchor goes when
  an edge is removed", above). Do that and "first-attached" upgrades from a
  pristine-mesh reading into a **standing invariant**: the anchor is the
  earliest-attached surviving edge, unless an operation has set the anchor directly
  ([`BMESH_API.md`](BMESH_API.md) §7). Re-seat it backwards, or re-derive it lazily,
  and you diverge from degree 3 up.
- **Radial pick = the entry, maintained by the append and removal rules.** The
  loop the procedure picks in step 3 is `e0`'s entry — appended-after-and-onto,
  removed-and-re-seated-forward. Whatever your storage layout, reproduce *those
  two rules*; then the pick is whatever they leave behind, on a pristine cycle and
  on a mutated one alike. A layout that instead re-derives "the last face
  attached" from its cycle is correct only until the first removal.

Equivalently, if an implementation's own vertex-corner iterator yields a
*different* first corner, it can match this model either by aligning its
construction (edge-mint order and face-attach order) and its append/removal
re-seat rules with this model's, or by reproducing the anchor / forward-walk /
radial-entry-pick procedure directly in its iterator. Either way the target is the
same single, deterministic corner — the determinism is total, so an exact match is
achievable, not merely approachable. The measured anchors for the canonical
(freshly built) builders are the check: `disk_fan(n)`'s hub → build-face 1 for
**all** `n`;
`book(n)`'s spine vertex `0` → build-face 0 and spine vertex `1` → build-face
`n−1`.

---

## 7. The Euler–Poincaré foundation

The Euler operators take their name from the **Euler–Poincaré formula**, a
topological invariant relating the counts of boundary elements. In Mäntylä's
formulation:

```text
V - E + F - R = 2 * (S - G)
```

where `V`, `E`, `F` are the numbers of vertices, edges, and faces; `R` is the
number of *rings* (inner loops / holes in faces); `S` is the number of shells
(connected boundary components); and `G` is the genus (number of through-holes
/ handles).

The crucial fact for modeling is that **every well-formed solid satisfies this
equation**, so any topology-changing operation must keep both sides balanced.
This is why the primitive operators come in **inverse pairs**: an operator that
adds an edge and a face (changing `E` and `F` together) has a partner that
removes them, and each pair leaves the invariant intact.

The operators in this document use descriptive split/join names; they
correspond to the classical Euler operators as follows:

| This document             | Classical Euler operator       | Effect on counts                |
|---------------------------|--------------------------------|---------------------------------|
| Split Edge, Make Vert     | MEV (Make Edge Vertex)         | +1 V, +1 E                      |
| Join Edge, Kill Vert      | KEV (Kill Edge Vertex)         | −1 V, −1 E                      |
| Split Face, Make Edge     | MEF (Make Edge Face)           | +1 E, +1 F                      |
| Join Face, Kill Edge      | KEF (Kill Edge Face)           | −1 E, −1 F                      |
| Join Vert, Kill Edge      | (edge collapse; KEV-like)      | −1 V, −1 E (+ degenerate fixup) |

The split/join primitives below are the minimal toolkit; everything in
[Section 9](#9-composing-higher-level-operations) is built from them.

---

## 8. The Euler operators

Each operator is given with: its purpose, a Rust signature, preconditions, the
postcondition / invariant it maintains, the cycle surgery it performs, and its
inverse. The operators that create geometry also carry an explicit **returns /
identity** clause — which input handles survive, which are freed, and what the
returned handles refer to. "Cycle surgery" means the specific relinking of disk,
radial, and loop links; getting this exactly right is the whole task.

The returns / identity clause is the part callers compose against, so it is
stated precisely. As a default, the *position* a new element takes within a cycle
is **not** part of the contract: it is unobservable up to mesh equivalence (see
[`MESH_COMPARISON.md`](MESH_COMPARISON.md)), so a caller should reach a freshly
created element through the operator's return value, never by assuming where it
landed in a `next`/`prev` walk. What *is* observable, and therefore contractual,
is incidence, winding/orientation, and attribute values.

> **The carve-out — cycle *heads*, and radial cycle *order*.** That default
> covers a caller reaching for an element: use the return value, not a position.
> It is **not** a licence to treat two of the structure's ordering facts as free
> internal detail, because both are read back by later operators and both change
> the resulting mesh:
>
> - **Cycle entry pointers.** A vertex's disk anchor and an edge's radial entry
>   (§6.2, §6.5) are what the loops-of-vert fan order is *defined* from. An
>   operator that re-seats them changes the order a later fan walk yields — and a
>   caller that resolves a choice by "first face in the fan" then produces a
>   **different mesh**, not merely a differently-ordered one. The **third** entry —
>   a face's loop head (§4.2) — is contractual for the same reason: fan
>   triangulation cuts a quad on the diagonal its head selects, and
>   [`operators/FLIP_QUAD_TESSELLATION.md`](operators/FLIP_QUAD_TESSELLATION.md) is
>   an entire operator whose only effect is to move it. All three are seated and
>   re-seated by the rules in §4.2 / §6.5, and all three re-seat *forward onto the
>   successor* when the entry element departs. The one other write is loop
>   reverse (§8.6), which hands an edge's radial entry to another loop of the
>   same face, in the same slot.
> - **Radial cycle order itself.** The *relative* order of loops within a radial
>   cycle is likewise contractual, because operators consume it as a sequence. The
>   demonstration is §8.7's edge splice: it visits `e_src`'s loops in `e_src`'s
>   traversal order and re-appends each, so a wrong visit order does not merely
>   rotate the result — the worked example there ends with `e_dst` reading
>   `F0 F2 F3 F1` where a first-attached snapshot leaves `F1 F2 F3 F0`, a
>   **different cyclic order**, which the next splice, split, or fan read will in
>   turn resolve differently. §8.1's radial rebuild reads the same order.
>
> Both are observable *through the caller*, and therefore contractual. §8.1 pins
> the split's re-seat, the one most often read back;
> [`operators/SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) §7.0.1 is a caller
> that reads it. Do not discard §8.1's fan-order clause, or §8.7's visit-order
> clause, as internal detail on the strength of the paragraph above.

Throughout, "splice X out of cycle C" means: set `X.prev.next = X.next` and
`X.next.prev = X.prev`. "Splice X into cycle C after P" means: set
`X.prev = P; X.next = P.next; P.next.prev = X; P.next = X`.

### 8.1 Split Edge, Make Vert (SEMV)

**Purpose.** Insert a new vertex partway along an existing edge, splitting that
edge into two. Every face using the edge gains one extra corner at the new
vertex.

```rust
/// Splits `edge` by creating a new vertex `v_new`. After the call, `edge`
/// runs from its far endpoint to `v_new`, and a freshly created `e_new` runs
/// from `v_new` to `tail` (the chosen near endpoint). Returns (v_new, e_new).
fn split_edge_make_vert(mesh: &mut Mesh, edge: EdgeRef, tail: VertexRef)
    -> (VertexRef, EdgeRef);
```

**Preconditions.** `tail` is one of `edge`'s two endpoints.

**Postcondition / invariant.** `+1 V, +1 E`. Every face that used `edge` now
has one more loop; the loop cycle, radial cycles, and the core loop↔edge
invariant all remain valid.

**Surgery.**

The order of the first three steps is **not** free: it is what seats `v_new`'s
disk anchor, and the anchor is contractual (see the fan-order clause below, and
the carve-out in §8's preamble). The retained half must reach `v_new`'s empty
disk **before** the fresh half exists in it.

1. Let `v_far` be `edge`'s other endpoint. Create `v_new`, whose disk is empty.
2. **Move `edge` onto `v_new` first.** Detach `edge` from `tail`'s disk and
   attach it to `v_new`'s — still-empty — disk; rewrite `edge.verts` so `edge`
   now connects `v_far` and `v_new`. Because the disk was empty, `edge` becomes
   `v_new`'s **disk anchor** (§6.5), and stays so for the rest of the operator.
3. **Only then create `e_new`**, connecting `tail` and `v_new`, and insert it
   into the disk cycles of `tail` and `v_new`. In `v_new`'s disk it joins an
   already-anchored cycle, so it does *not* become the anchor. (If your
   primitives create an edge pre-linked into both endpoints' disks, unlink
   `e_new` from both, do step 2, and re-insert it here — creating it early and
   leaving it linked would hand `v_new`'s anchor to the wrong half.)
4. Walk `edge`'s (pre-split) radial cycle **forward from its radial entry**,
   detaching each loop as you go. Because this step *rebuilds* `edge`'s radial
   cycle while notionally traversing it — half of the loops it detaches are
   re-attached to **the very edge it is draining** — a literal in-place forward
   walk can revisit loops it has just re-attached: **capture the pre-split loops in
   forward-from-entry order first** (equivalently: clear `edge`'s radial entry
   before rebuilding, so the walk cannot re-enter the cycle it is emptying), then
   process that snapshot in order. (§8.7's edge splice runs the *same* traversal
   with **no** snapshot — "take the entry, remove it, repeat" — and is correct to,
   because every loop it removes is re-appended to a **different** edge's cycle, so
   the drained cycle only ever shrinks. The distinction is where the removed loop
   lands, not the traversal; do not "simplify" this step to match §8.7's.) For each
   loop `l` so reached: create a new loop
   `l_new` at `v_new` and splice it into the face's loop cycle immediately
   after `l`. Then assign edges: the loop covering the `v_far` side keeps
   `edge`; the loop covering the `tail` side takes `e_new`. Attach each loop to
   the correct edge's radial cycle. Increment each affected face's `len`.
   The *direction and start* of this walk are load-bearing, not incidental — the
   two halves' radial entries are left wherever it finishes (see below).

**Returns / identity.** Returns `(v_new, e_new)`. The input `edge` handle
**survives** — it is the *same* edge, now spanning `v_far`–`v_new`; `e_new` is
the freshly created edge spanning `v_new`–`tail`. The endpoint handles `tail`
and `v_far` are unchanged. Every face that used `edge` keeps the same face
handle and gains exactly one corner at `v_new`; any loop a caller held on `edge`
remains a valid loop (now carrying `edge` or `e_new` according to the side
rule). Each of those faces keeps its first loop: `v_new`'s loop goes in after an
existing one and is never first. Radial count is preserved on both `edge` and
`e_new`.

**Cycle entries the split leaves behind (the fan-order contract).** §6.5 pins the
loops-of-vert fan order — disk-major from the vertex's *disk anchor*, radial-minor
from each edge's *radial entry* — and warns that an operator which mutates topology
before reading a fan must account for how the mutation **re-seats** those entries.
SEMV is exactly such a mutation, and it is the one whose re-seat is most often read
back (any operator that fans out from a freshly inserted vertex — §9's refinement
compositions do this constantly). The rule is:

- **`v_new`'s disk anchor is the retained `edge`**, not `e_new`. Step 2 attaches
  `edge` to `v_new`'s (empty) disk *before* step 3 creates `e_new`, so `edge`
  becomes the anchor and `e_new` merely joins the disk behind it. So the fan of
  `v_new` starts its disk walk on the half that spans `v_new`–`v_far` — the half
  *away* from `tail`.
- **Each half's radial entry is re-seated on the loop of the face the radial
  rebuild processed last.** Step 4 walks the pre-split radial cycle forward from
  its entry and appends each face's two rebuilt loops to the two halves; each
  append re-seats that half's entry onto the just-appended loop (§6.5), so what
  survives is the face processed **last** in the walk. Stated invariantly: the walk
  is §6.2's traversal of the pre-split cycle, so the face it ends on is the one
  **immediately preceding the pre-split entry** in that cycle's forward order —
  i.e. the pre-split `entry.prev`. (*Reading* that on a pristine, append-only edge:
  the traversal runs last-attached, first-attached, second, …, so it ends on the
  face attached **second-to-last**; for a boundary edge that is its one face, and
  for a **manifold edge (radial length 2) it is the face attached *first*** of the
  two. On a mutated edge the attachment reading does not apply, but `entry.prev`
  always does.)

Composing the two: **the first face a fresh `v_new`'s fan yields is the face that
heads the retained half's radial cycle** — the face at the pre-split `entry.prev`,
which for a pristine manifold edge is the face attached to the split edge
**first**. An implementation that maintains §6.5's entry conventions gets this for
free; one that does not must reproduce the re-seat explicitly, because the choice
is observable wherever a caller resolves a tie by "first in the fan" (see
[`operators/SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) §7.0.1, whose
connect-carrier search does exactly that).

**Inverse.** Join Edge, Kill Vert (§8.2), applied to `v_new`.

[![Before and after splitting A–B at M. The highlighted edge becomes M–B. The arrows on F_top and F_bot pass through M in opposite directions.](assets/illustrations/radial-edge-split-light.webp)](assets/illustrations/radial-edge-split-light.webp)

*Split Edge, Make Vert (SEMV) inserts a new vertex `M` on A–B. With A as
the tail, `e_new` joins A to M and the original `edge` now joins M to B.
The two inset dots at M mark one new corner per incident face.
On `F_top`, A→B becomes A→M→B. On `F_bot`, B→A becomes B→M→A.*

<details markdown>
<summary>Text diagram</summary>

```text
 before: edge A–B, two faces        after: split (tail = A)

        F_top                              F_top
   A =========== B                   A ===== M ===== B
        F_bot                              F_bot

   one edge, two faces                new vertex M; edge A–M (e_new)
                                      plus M–B (the original edge).
                                      each incident face gains a
                                      corner at M.
```

</details>

### 8.2 Join Edge, Kill Vert (JEKV)

**Purpose.** The inverse of SEMV. Remove a vertex of degree exactly two,
merging its two edges into one.

```rust
/// Removes degree-2 vertex `v_kill`, which lies on `e_kill`. `e_kill` is
/// removed and the vertex's other edge is extended to span the gap. Returns
/// the surviving edge, or None if a precondition fails.
fn join_edge_kill_vert(mesh: &mut Mesh, e_kill: EdgeRef, v_kill: VertexRef)
    -> Option<EdgeRef>;
```

**Preconditions.** `v_kill` is an endpoint of `e_kill`; `v_kill`'s disk cycle
contains **exactly two** edges; and those two edges do not join the same vertex
pair. If they did, the surviving edge would end on `v_target` at both ends
(§11, invariant 6), so JEKV returns None and changes nothing. An edge that already
joins `v_target` and `v_old` does not block the merge; the `check_double`
option of [`BMESH_API.md`](BMESH_API.md) §4 decides whether it is spliced into
the survivor.

**Postcondition / invariant.** `−1 V, −1 E`. A face loses one corner for each side it
has on the removed edge. That is one on most faces, and the result is then the topology
before the corresponding SEMV. No corner is left at `v_kill`.

**Surgery.**

1. Identify the other edge `e_old` at `v_kill` and the outer endpoints
   `v_target` (across `e_kill`) and `v_old` (across `e_old`).
2. Re-point `e_old`'s `v_kill` endpoint to `v_target` and move it into
   `v_target`'s disk cycle.
3. For each loop on `e_kill`'s radial cycle: splice the loop out of its face cycle,
   moving the face's first loop on to the next one if it was this one, decrement the
   face `len`, and free the loop. A face with no loop left goes with the edge.
4. Move every loop still at `v_kill` to `v_target`. All of them are on `e_old`.
5. Free `e_kill` and `v_kill`.

**Faces that repeat a side.** BMesh has no step 4. In step 3 it moves only the loop after
each removed one, if that loop is at `v_kill`. This is enough when every visit to `v_kill`
goes from one of its edges to the other. Two shapes need the full rule:

- *A corner between two sides on `e_old`.* A face can run out to `v_kill` and back along
  the kept edge, as `[1, 2, 4, 5, 2]` does at 1 when `{0, 1}` is killed. No loop beside
  that corner is removed, so BMesh leaves it at the dead vertex and the mesh is broken.
  With step 4 the face becomes `[0, 2, 4, 5, 2]`.
- *A face with every side on `e_kill`*, such as `[0, 1, 0, 1]`. It loses all its corners.
  BMesh leaves the face without a loop. If the caller asked for faces under three corners
  to be deleted, BMesh deletes this one more than once and crashes.

**Duplicate faces.** The join can leave two faces on the same edges. An option the
caller sets then deletes the extra ones among the faces that were on `e_kill`.
[`operators/OFFSET_EDGELOOPS.md`](operators/OFFSET_EDGELOOPS.md) §5.3 gives the test and
the order.

**Inverse.** Split Edge, Make Vert (§8.1).

### 8.3 Split Face, Make Edge (SFME)

**Purpose.** Divide one face into two by drawing a new edge between two of its
vertices. This is the operator that adds a face.

```rust
/// Splits `face` along a new edge connecting the vertices of loops `l_a` and
/// `l_b` (both must belong to `face`). Returns `Some((new_face, new_edge))`,
/// or `None` if the preconditions below are not met — in which case the mesh
/// is left untouched.
fn split_face_make_edge(mesh: &mut Mesh, face: FaceRef, l_a: LoopRef, l_b: LoopRef)
    -> Option<(FaceRef, EdgeRef)>;
```

**Preconditions.** `l_a` and `l_b` are distinct loops of `face`, sitting at
distinct vertices, and **not adjacent on `face`'s loop cycle**: neither is the
other's next loop. Adjacent corners have no diagonal
to draw between them: splitting there would "cut off" a zero-area sliver with
two coincident sides rather than partition the face. **The operator refuses**
(returns `None`, mesh untouched) rather than attempting it, and callers must
handle that — the vertex-collapse-with-faces primitive reaches this refusal on
real input, and its return value is the refusal's only signal (see
[`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.6, "the
face-joining route", and §6.7's boundary-fan rule, where it decides the
helper's entire return contract).

The adjacency test compares the two loops, not their vertices. The two differ on a
face that visits a vertex more than once. The face `(a, b, m, a, c)` has a perimeter
edge from `m` to its second `a`. A split from `m` to the second `a` is refused. A split
from `m` to the first `a` goes ahead, and its new edge is parallel to that perimeter
edge. A caller that has only vertices must therefore choose a loop for each before it
splits. How it chooses belongs to that operator's guide;
[`operators/SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) §7.0.2 is one case.

On the face `(a, b, a, c)` the corners on either side of `b` both sit at `a`. They are
not adjacent, so the adjacency test lets them through. An implementation must test the
two vertices as well, and refuse. BMesh does not test them, and what it leaves is not a
valid mesh: with an edge reused, one side of each part runs from `a` to `a` on an edge
that goes elsewhere, and with a new edge, that edge joins `a` to itself. There is no
valid mesh to match right after the split. The steps that follow it in an operator can
crash, never finish, or remove the broken part and end with a valid mesh. Each operator's
guide says which.

**Postcondition / invariant.** `+1 E, +1 F`. The original loop cycle is
partitioned into two cycles by the new edge; the new edge's radial cycle has
length 2 (one loop per resulting face), with the two loops in opposite
winding — the manifold case.

**Surgery.**

1. Let `v_a = l_a.vert`, `v_b = l_b.vert`. Create `new_edge` connecting them;
   insert into both vertices' disk cycles.
2. Create a new face `f2` and two new loops: `l1` at `v_b` (joining the
   surviving `face`) and `l2` at `v_a` (joining `f2`).
3. Splice the loop cycle: the boundary from `l_a` up to `l_b` stays with
   `face` and is closed by `l1`; the boundary from `l_b` back to `l_a` goes to
   `f2` and is closed by `l2`.
4. Attach `l1` and `l2` to `new_edge`'s radial cycle.
5. Re-stamp the `face` pointer on every loop now belonging to `f2`, and set the
   two faces' `len` to their new loop counts.

**Returns / identity.** Returns `Some((new_face, new_edge))` on success, `None`
on the refusal above (and nothing is mutated in that case). The input `face` handle
**survives** as one half — the side carrying the boundary from `l_a` to `l_b`;
`new_face` (= `f2`) is the other half. `new_edge` connects `v_a`–`v_b` and has a
radial cycle of length 2: loop `l1` belongs to the surviving `face`, loop `l2`
belongs to `new_face`. BMesh additionally returns a loop out-parameter (`r_l`),
which is `new_edge`'s loop on the **new** face (`l2`). A caller wanting the loop
on the surviving side (`l1`) takes the loop just before `l_a` on `face`.
`l2.radial_next` is `l1` only if `new_edge` had no faces before the split; on an
adopted edge that had some (§8.3.1), it is a loop of one of those faces. Both
halves keep the original face's **winding orientation** (the two new loops
traverse `new_edge` in opposite directions), so face normals stay consistent —
which is observable and therefore part of the contract.

**Data on the results.** `new_face` is created with `face` as its example
([`BMESH.md`](BMESH.md) §13). The caller may pass an example edge for
`new_edge`; without one it gets the defaults.

| Element | Header flags | Layers and other data |
|---|---|---|
| `face` | unchanged, selection included | unchanged |
| `new_face` | `face`'s smooth, hidden and tag flags; never selected | `face`'s face layers, material index and stored normal |
| `new_edge`, no example | smooth set, all others clear | layer defaults |
| `new_edge`, with an example | all of the example's except selection | the example's edge layers |
| `l1`, `l2` | all clear | corner layers copied from `l_b` and `l_a` respectively, the original corners at the same vertices |

Splitting a selected face therefore leaves `face` selected and `new_face`
unselected. The split changes no selection count, does not touch the selection
history, and leaves the active face where it was. Splitting a hidden face gives
two hidden faces on either side of an edge that is not hidden, unless the
example edge was. Operator flags ([`BMESH.md`](BMESH.md) §7) are not copied to
any new element.

Neither half's normal is recomputed, so after splitting a face that does not
lie in one plane both halves store the pre-split normal, which is neither
half's geometric normal. An operator that splits faces and carries the
framework's normals-refresh flag replaces these on return
([`BMESH.md`](BMESH.md) §11.3).

**Wrappers.** BMesh's operators split faces through two wrappers around this
operator ([`BMESH_API.md`](BMESH_API.md) §5). Both follow the table.

- The *mid-level split* passes the example edge and the reuse flag (§8.3.1)
  through. It adds only the resample of the multires displacement layer onto
  both halves ([`BMESH.md`](BMESH.md) §10.2).
- The *n-point split* takes an example edge but has no reuse flag. It puts a
  path through given points in place of `new_edge`, and accepts adjacent corners
  when it has a point (§8.3.2).

**First loops.** Whichever half holds `face`'s pre-split first loop keeps it as
its first loop. The other half's first loop depends on where that loop sat:

| Pre-split first loop | It stays first in | The other half's first loop |
|---|---|---|
| the loop at `v_a` | `face` | `new_face`'s loop before `l2`, the corner preceding `v_a` |
| the loop before `l_b` (the corner preceding `v_b`) | `face` | the original loop at `v_b`, which now follows `l2` in `new_face` |
| any other loop of `face`'s half | `face` | `l2` |
| the loop at `v_b` | `new_face` | `face`'s loop before `l1`, the corner preceding `v_b` |
| the loop before `l_a` (the corner preceding `v_a`) | `new_face` | the loop at `v_a`, which now follows `l1` in `face` |
| any other loop of `new_face`'s half | `new_face` | `l1` |

Use the first row that fits. Two rows can fit only when the n-point split is given
adjacent corners (§8.3.2), because one half then has a single original loop.

**Inverse.** Join Face, Kill Edge (§8.4).

[![Quad F before and after a split along v0–v2. The upper-right triangle F follows the diagonal from v2 to v0 and the lower-left triangle f2 from v0 to v2.](assets/illustrations/radial-face-split-light.webp)](assets/illustrations/radial-face-split-light.webp)

*Split Face, Make Edge (SFME) divides one face in two along a new diagonal.
Before the split, the boundary of `F` runs v0→v1→v2→v3→v0. Afterward,
`F` is the upper-right triangle, v0→v1→v2→v0. The new face `f2` follows
v3→v0→v2→v3. The two new loops on the diagonal form a radial pair,
v2→v0 on `F` and v0→v2 on `f2`.*

<details markdown>
<summary>Text diagram</summary>

```text
 before: one quad face F            after: split along new edge v0–v2

   v0 --------- v1                    v0 --------- v1
   |             |                    | \__   F    |
   |      F      |                    |     \ __   |
   |             |                    | f2       \ |
   v3 --------- v2                    v3 --------- v2

                                      new edge v0–v2 bounds F and f2;
                                      its radial cycle has length 2 — one
                                      loop per side, opposite winding (the
                                      manifold case).
```

</details>

**Radial entries — this operator moves none of them either.** SFME creates a new
**face**, but it is *not* a loop-minting surgery in the sense of §6.5: the two
halves are handed the face's **existing** perimeter loops (re-stamped to whichever
half now owns them), and the only fresh loops minted are the two on the **new
edge**. So every perimeter edge of the original face keeps its radial entry on the
same loop, at the same position — even the edges that end up belonging to the
freshly-created half. What changes beneath a perimeter entry is at most the
*owning face* of the loop it points at, never the pointer.

This is the counterexample that kills the plausible-sounding shorthand "creating a
face seats it on its perimeter": SFME creates a face and seats it nowhere. §6.5's
discriminant is the fresh **loop**, not the fresh **face**.

#### 8.3.1 The edge-reuse variant

Step 1 above creates a *fresh* edge between `v_a` and `v_b`. That is the
default and the only behaviour most callers want, because on a face that visits
`v_a` and `v_b` once each, the precondition implies
there is no perimeter edge between them. There is, however, a rarer
configuration the same precondition permits: `v_a` and `v_b` may already be
joined by an edge. It can lie off `face`'s loop cycle — for
instance a wire edge (radial length 0) left behind by an earlier operation, or
a diagonal belonging to some other face entirely. On a face that repeats one of the
two vertices it can also be a perimeter edge of `face` (§8.3). A naive split would then
allocate a *second* edge with the same two endpoints, leaving a duplicate.

To handle this, the SFME primitive accepts an optional **reuse flag** (BMesh
threads it as the `no_double` argument, alongside an `example` edge to copy
attributes from):

```rust
fn split_face_make_edge(
    mesh: &mut Mesh,
    face: FaceRef,
    l_a: LoopRef,
    l_b: LoopRef,
    reuse_existing_edge: bool,   // when true, adopt an edge that already joins v_a–v_b
) -> Option<(FaceRef, EdgeRef)>;
```

When `reuse_existing_edge` is set, step 1 first looks up whether an edge
between `v_a` and `v_b` already exists. If one does, that edge is **adopted**
as the splitting edge (the two new loops are spliced onto its radial cycle)
instead of a fresh edge being created; if none exists, the behaviour is
identical to the default. The reuse path is what keeps the operation from
manufacturing parallel duplicate edges. An adopted edge keeps its own flags and
layers, and the example edge is ignored. The faces and corners take their data
as in §8.3.

Reuse has a second-order consequence the caller must be ready for. Adopting a
pre-existing edge can produce a **duplicate face** — a sub-face with the same edges,
in the same cyclic order, as a face already present in the mesh. The triangulate operator
can also leave duplicates when it reuses an edge, but it tests for them differently, by the
triangle's third vertex
([`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md) §9.4). SFME
itself does **not** detect or remove such duplicates — that is left to the
caller, which inspects the resulting sub-faces after the split and kills any
that duplicate an existing face.

The default (non-reuse) path can leave two faces over the same vertices, which is not a
duplicate by that test. Split the quad
`[0, 1, 2, 3]` from 0 to 2 beside an existing triangle `[0, 1, 2]`: the half
`[0, 1, 2]` has the same corner set as that triangle. The split also adds a
second edge `{0, 2}` parallel to the triangle's, so the two faces do not share
that side.

This variant is still a single SFME call — no second Euler operator is
involved. The reuse flag changes only *which* edge the split is built around
(a fresh one versus an adopted one); the loop-cycle surgery, the `+1 F` delta,
and the winding contract are exactly as in §8.3. The edge delta is `+1 E` on
the fresh path and `0 E` on the reuse path, since an existing edge is adopted
rather than created.

#### 8.3.2 The n-point split

The n-point split divides `face` between loops `l_a` and `l_b` by a path of new edges
through the given points. The points run from `v_a` to `v_b`.

```rust
fn split_face_n(mesh: &mut Mesh, face: FaceRef, l_a: LoopRef, l_b: LoopRef,
                points: &[Vec3], example: Option<EdgeRef>)
    -> Option<(FaceRef, LoopRef)>;   // the new face, and its loop at v_a
```

**Preconditions.** `l_a` and `l_b` are on `face` at two different vertices (§8.3). They
may be adjacent if `points` is not empty. With no points and adjacent loops the split is
refused and the mesh is unchanged. Two loops at one vertex are refused as in §8.3, whatever
the number of points. Test both refusals before step 1.

**Postcondition.** For `n` points, `+n V`, `+(n + 1) E`, `+1 F`. Each path edge has two
loops, one in each face, in opposite directions.

**Surgery.** Do the steps in this order. It decides which storage slot each new element
takes ([`BMESH.md`](BMESH.md) §3, *Storage order*).

1. Copy `face`, with its vertices and edges, to a separate temporary face `source`. Number
   `face`'s corners `0..m` from its first loop. Make the `m` vertices in that order, each
   with the position and layers of the vertex at its corner. Next make the `m` edges, edge
   `i` between copies `i` and `(i + 1) % m`. Then make the face, and then its `m` loops, in
   corner order and with their layers. `source` has `face`'s stored normal.
2. Run steps 1 to 5 of §8.3 without the adjacency test. They make the edge from `v_a` to
   `v_b`, then `new_face`, then `l1`, then `l2`. Each takes its data from §8.3's table.
3. Let `piece` be the new edge. For each point, in order from `v_a`:
   1. Split `piece` by SEMV (§8.1) with `v_b` as the tail. This makes a vertex `v`, an edge
      `rest` from `v` to `v_b`, and one loop at `v` in each of the two faces.
   2. Put `v` exactly at the point.
   3. Blend `v`'s layers and those of its two loops from `source`, as described below.
   4. Let `piece` be `rest`.
4. Delete `source`. Its slots are freed in this order: the loops from the first; the face;
   edges `0, m - 1, 1, 2, .., m - 2`; vertices `0, 1, .., m - 1`.

The path has one more edge than there are points. The piece at `v_a` stores `v_a` first.
Every later piece stores its end nearer `v_b` first, because SEMV creates it from the tail.
For two points the stored pairs are `(v_a, p1)`, `(p2, p1)`, `(v_b, p2)`.

The edge made in step 2 is the piece at `v_a`, and the returned loop is `l2`, which runs along it. The input `face` keeps the
boundary from `l_a` forward to `l_b`, as in §8.3.

**The blend.** Compute one weight per corner of `source` at the point, with the loop hook
of [`BMESH.md`](BMESH.md) §10.1.1:

- The polygon is the whole face as it was before the split, from its first loop. The
  points inserted earlier are not in it.
- The frame comes from the normal stored on `face`, which is not recomputed. If that
  normal is tilted off the face's own, the weights are those of the foreshortened outline.
  If it is zero, the frame comes from a tangent of the face.

Use the same weights for `v`, with the vertices of `source`, and for both loops, with its
corners. A point on a corner of the face gives that corner weight 1
([`BMESH.md`](BMESH.md) §10.1.3 has the exceptions).

**Data on the results.** The blend writes only layers whose type interpolates. Everything
else keeps the copy that SEMV made:

| Element | Layers that interpolate | Other layers | Flags | Stored normal |
|---|---|---|---|---|
| inserted vertex | blended | `v_b`'s | `v_b`'s, except selection | `v_b`'s |
| its loop in `face` | blended | `l_b`'s | clear | |
| its loop in `new_face` | blended | `l_a`'s | clear | |
| every edge of the path, no example | defaults | defaults | smooth only | |
| every edge of the path, with an example | the example's | the example's | the example's, except selection | |

The shape-key origin index is reset on an inserted vertex ([`BMESH.md`](BMESH.md) §10.3).
`v_a`'s flags and normal reach no new element. Neither do the values at `v_b` in a layer
that interpolates, unless the weights include that corner.

**Adjacent corners.** One half has only the perimeter edge between the two corners and the
path, so it has `n + 2` corners for `n` points. The other has all `m` original corners and
the `n` points.

| Order in `face` | `face` becomes | `new_face` is |
|---|---|---|
| `l_b` follows `l_a` | the `n + 2`-corner half | the `m + n`-corner half |
| `l_a` follows `l_b` | the `m + n`-corner half | the `n + 2`-corner half |

After step 2 the small half has two corners. The first point gives it a third.

**Slots without the temporary copy.** An implementation that reads the old corners some
other way must still leave the slots as step 4 does. They show in the places of the
inserted elements and of every element made later. For example, split a quad between
opposite corners through two points, on a mesh with no free slots, `V` vertices, `E`
edges, `F` faces and `L` loops:

```text
 vertices   V .. V+3 the copy            V+4, V+5 inserted, in the order of the points
 edges      E .. E+3 the copy            E+4 the piece at v_a, E+5, E+6 the pieces after it
 faces      F the copy                   F+1 new_face
 loops      L .. L+3 the copy            L+4 l1, L+5 l2, L+6 .. L+9 inserted, two per point
 freed      vertices V, V+1, V+2, V+3    edges E, E+3, E+1, E+2
            face F                       loops L, L+1, L+2, L+3
 next made  vertices V+3, V+2, V+1, V    edges E+2, E+1, E+3, E
            face F                       loops L+3, L+2, L+1, L
```

The next face made takes `F`. A later split of another quad puts its copy in these slots and its inserted vertices after
`V+5`.

### 8.4 Join Face, Kill Edge (JFKE)

**Purpose.** The inverse of SFME. Merge two faces that share an edge into one,
removing the shared edge.

```rust
/// Merges faces `f1` and `f2`, which share `edge`, into `f1`. Removes `edge`.
/// Returns the surviving face, or None if a precondition fails.
fn join_face_kill_edge(mesh: &mut Mesh, f1: FaceRef, f2: FaceRef, edge: EdgeRef)
    -> Option<FaceRef>;
```

**Preconditions.** The join returns `None` and changes nothing unless all of
these hold:

- `f1 != f2`, and `edge` has exactly two loops, one from each face.
- The two loops start at different vertices, so the faces wind the same way.
- The faces share no other edge.
- The faces share no vertex other than the two ends of `edge`.

The composed join of §9 accepts more. It joins faces that share further edges
whenever the boundary of their union is one simple cycle, and its pairwise form
reverses the second of two faces wound against each other. Example:
`[0, 1, 2]` and `[1, 0, 3, 2]` share the edges `{0, 1}` and `{1, 2}`. JFKE
refuses them on either edge. The composed join returns the triangle on 0, 3 and 2
and deletes vertex 1.

**Postcondition / invariant.** `−1 E, −1 F`. The two loop cycles are spliced
into one around the removed edge; the result is the topology before the
corresponding SFME.

**Surgery.**

1. Find the two loops `l_f1`, `l_f2` of `f1`, `f2` that lie on `edge`.
2. Splice the two loop cycles together by reconnecting the `loop_links` of the
   four loops neighbouring `l_f1` and `l_f2`, so the boundaries fuse where the
   shared edge was.
3. Detach `l_f1` and `l_f2` from `edge`'s radial cycle.
4. Re-stamp every loop of the merged cycle to point at `f1`; set `f1.len`.
5. Free `l_f1`, `l_f2`, remove `edge` from both endpoints' disk cycles, free
   `edge`, and free `f2`.

**Returns / identity.** Returns the surviving face, which is **`f1`** (its
handle is preserved); `f2` is **freed**, as are `edge` and the two radial loops
`l_f1`/`l_f2` that lay on it. A caller holding `f2`, `edge`, `l_f1`, or `l_f2`
must discard those handles after the call; `f1`, the two endpoint vertices, and
every other loop and edge remain valid. The merged face's boundary is `f1`'s
loop cycle (minus `l_f1`) joined to `f2`'s (minus `l_f2`) where the shared edge
was, with every surviving loop now stamped to `f1`; `f1.len` becomes the summed
side count minus the two removed corners. `f1` keeps its own stored normal and
per-face data. JFKE computes no normal, so after joining two faces that do not
lie in one plane, `f1`'s stored normal is no longer the merged face's geometric
normal.

**Radial entries — this operator moves none of them.** JFKE is a
*loop-preserving* surgery in the sense of §6.5 ("There is no third rule"): it
appends no fresh loop to any surviving edge. `f2`'s loops are re-stamped to `f1`
**in place** — they never leave, and never re-enter, the radial cycles they are
already on. So **every perimeter edge of the merged face keeps its radial entry
exactly where it was**, on exactly the loop it was on, at exactly the position it
occupied. The only radial cycle that changes is `edge`'s own, and that is
destroyed along with `edge`.

This is worth stating loudly because the *composed* face-join of §9 — which
reaches the same topology — behaves the **opposite** way: it **constructs** the
union as a new face, so it mints a fresh loop on every perimeter edge and seats
each of those edges' entries onto it. Two routes to the same merged face, two
different radial-entry outcomes, and the difference is observable at radial ≥ 3.
The choice of primitive is therefore **not** a free implementation detail: a
caller that wants the reference's entries must pick the same primitive the
reference picked. See §6.5's discriminant and §9's "Face join" note.

**Inverse.** Split Face, Make Edge (§8.3).

### 8.5 Join Vert, Kill Edge (JVKE) — edge collapse

**Purpose.** Collapse an edge by merging one endpoint onto the other. Unlike
JEKV, this works for a vertex of any degree. Faces that used the edge each lose
a corner and may drop below three sides; an option removes those faces.

```rust
/// Collapses `e_kill` by merging `v_kill` onto the edge's other endpoint,
/// `v_target`. Returns `v_target`.
fn join_vert_kill_edge(mesh: &mut Mesh, e_kill: EdgeRef, v_kill: VertexRef,
                       delete: bool, check_double: bool,
                       kill_degenerate_faces: bool) -> VertexRef;
```

`delete` frees `v_kill` at the end; with it clear, `v_kill` stays in the mesh
with no edges, for the caller to free. `check_double` merges each edge moved
onto `v_target` into an edge that already joins `v_target` to the same far
vertex. `kill_degenerate_faces` removes the faces that drop below three sides.
The edge-collapse wrapper always sets `check_double`
([`BMESH_API.md`](BMESH_API.md) §5).

**Preconditions.** `v_kill` is an endpoint of `e_kill`, and no edge other than
`e_kill` joins `v_kill` and `v_target`. The second condition rules out a
parallel edge, which includes the other side of a 2-gon built on `e_kill`.
BMesh does not check it in release builds. Step 3 below would give such an edge
`v_target` at both ends, which the distinct-endpoints invariant forbids (§5.1,
§11 invariant 6). Debug builds assert. In release builds the outcome depends
on flags and disk order. With `check_double` clear, `v_target`'s disk cycle is
left corrupted. With it set, the lookup asks for an edge from `v_target` to
itself and returns `v_target`'s disk anchor. If that anchor is the parallel
edge and the edge carries loops, splicing it into itself never terminates;
otherwise the disk cycle is left corrupted. There is no BMesh result to match,
so a port should reject this input before changing the mesh.

No face may have every one of its loops on `e_kill` either. The case that
occurs in practice is a 2-gon with both sides on `e_kill`. Collapsing a
triangle side with `check_double` set leaves one when `kill_degenerate_faces`
is clear (see the figure below), so a later collapse of that remaining edge
meets it. Step 1 removes every loop of such a face, which leaves its `len` at 0
and its head on a freed loop. BMesh does not check for this in any build. With
`kill_degenerate_faces` clear, the face stays in the mesh with no loops and a
dangling head. With it set, step 1 records the face once for each loop it
removes below three sides, so a 2-gon is recorded twice and step 4 kills it
twice. The first kill walks the dangling head and frees that loop again; the
second dereferences the loop's edge reference, which the first kill set to
null, and crashes. A port should reject this input before changing the mesh:
look for a face on `e_kill`'s radial cycle whose loops all lie on `e_kill`.

When `e_kill` is `v_target`'s only edge, BMesh skips step 3 entirely. `v_kill`
keeps its other edges, `v_target` is left isolated, and with `delete` set
`v_kill` is freed while those edges still reference it. Do not reproduce this.

**Postcondition / invariant.** `−1 V, −1 E` for the collapsed edge, a further
`−1 E` for each edge merged in step 3.3, and `−1 F` for each face removed in
step 4. Every face that used `e_kill` loses one corner. Every edge and loop
that referenced `v_kill` now references `v_target`.

**Surgery.**

1. Let `v_target` be the other endpoint of `e_kill`. For each loop on
   `e_kill`'s radial cycle, in radial order:
   - if the next loop of its face sits at `v_kill`, set that loop's vertex to
     `v_target`;
   - splice the loop out of its face cycle, moving the face head forward if the
     loop was the head (§4.2);
   - decrement the face's `len`, and with `kill_degenerate_faces` set, record
     the face if `len` is now below 3;
   - free the loop.
2. Remove `e_kill` from both endpoints' disk cycles and free it.
3. If `v_target` and `v_kill` both still have an edge, move `v_kill`'s edges
   to `v_target` one at a time. Each round takes `v_kill`'s current disk anchor
   `e`, with far endpoint `x`:
   1. With `check_double` set, look up an edge `e_target` that already joins
      `v_target` and `x`, using `BM_edge_exists(v_target, x)`. When several
      edges join them, the walk order in [`BMESH_API.md`](BMESH_API.md) §6
      decides which one is `e_target`, and the argument order matters. The
      lookup runs before `e` moves, so it cannot return `e`.
   2. Re-point `e`'s `v_kill` endpoint to `v_target`: remove `e` from
      `v_kill`'s disk cycle, append it to `v_target`'s (§6.5), and set every
      loop on `e` that sat at `v_kill` to `v_target`.
   3. If step 3.1 found `e_target`, splice `e` into it (§8.7, edge splice):
      `e`'s loops move onto `e_target`'s radial cycle, and `e` is freed.
      `e_target` keeps its own attributes and disk positions.

   Removing the anchor re-seats it forward (§6.5), so the rounds visit
   `v_kill`'s edges in disk order from its anchor after step 2.

   Each lookup reads the disks as step 2 and the earlier rounds left them.
   Step 2 removed `e_kill` from `v_target`'s disk, which moves `v_target`'s
   anchor forward if `e_kill` was the anchor. An edge moved in an earlier
   round sits at the back of `v_target`'s disk and keeps its place in its far
   vertex's disk. An edge spliced in an earlier round is gone from both disks,
   which moves the far vertex's anchor forward if that edge was the anchor.

   When `v_kill` has two or more edges to the same far vertex `x` and
   `check_double` is set:

   - If `v_target` has no edge to `x`, the first of them in `v_kill`'s disk
     order finds no twin and moves. Every later one finds that moved edge and
     is spliced into it, so the first one survives, with its own attributes
     and the loops of the others.
   - If `v_target` already has an edge to `x`, every one of them is spliced
     into an existing `v_target`–`x` edge, chosen afresh by each round's
     lookup.

   With `check_double` clear, all of them move and stay as parallel edges.
4. With `kill_degenerate_faces` set, kill every face recorded in step 1, the
   last one recorded first: the face and its loops go, its edges stay. This runs
   after every move, so the loops of a degenerate face already sit on the merged
   edges.
5. With `delete` set, free `v_kill`.

**Returns / identity.** Always returns `v_target`; there is no failure return.
`e_kill`, the loops on it, every edge merged in step 3.3 and every face killed
in step 4 are freed. `v_target` keeps its position and attributes: JVKE blends
nothing. It makes no element, and everything that stays keeps its slot. Slots are freed in
the order of the steps: `e_kill`, the merged edges in the order of their rounds, the
degenerate faces, and `v_kill` if `delete` is set. The list leaves out the slots of loops.
[`operators/CREATE_CONE.md`](operators/CREATE_CONE.md) §3.2
follows a whole ring through it.

**Inverse.** No single inverse; collapse is generally lossy. (Its conceptual
opposite is a vertex split followed by edge creation.)

**Operator contract.** These rules change the resulting mesh, so an
A/B-equivalent implementation must match them:

- The degenerate test is `len < 3` on a face that lost a corner in step 1.
  Nothing else is tested. A face that keeps three or more corners stays even if
  two of them now sit on `v_target`. That doubled corner arises when `v_kill`
  and `v_target` were both corners of a face that did not use `e_kill`, and
  JVKE leaves it in place.
- Edge collapse never removes a face that has become a copy of another face, and
  never looks for one. Both stay, with the same edges, whichever way either is wound.
  Duplicate-face cleanup belongs to the vertex-collapse forms built on JEKV
  ([`BMESH_API.md`](BMESH_API.md) §5). They compare edges and delete the face they
  shortened ([`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.6).
- With `kill_degenerate_faces` clear, faces with two sides or fewer remain for
  the caller to remove.

[![Two triangles share M–B before B merges onto M. The highlighted wire B–R becomes M–R. M–T and M–U stay in place and both faces disappear.](assets/illustrations/radial-collapse-light.webp)](assets/illustrations/radial-collapse-light.webp)

*Join Vert, Kill Edge (JVKE) collapses M–B by merging B onto M. With
`check_double` set, B–T and B–U splice into the existing M–T and M–U
respectively. No M–R exists, so the highlighted wire B–R moves intact
to M–R. The triangles (M,B,T) and (M,B,U) each become a 2-gon with both
loops on one edge. Here `kill_degenerate_faces` is set, so the operator
removes both faces and their loops, leaving three wires. It frees B
because `delete` is set.*

<details markdown>
<summary>Text diagram</summary>

```text
 before: collapse edge M–B            after: B merged onto M
         (merge B onto M)

         T                                   T
        / \                                 /
       /   \                               /
      M ===== B ---- R                    M ------------ R
       \   /                               \
        \ /                                 \
         U                                   U
```

</details>

### 8.6 Loop reverse

**Purpose.** Flip a face's winding direction (and therefore its implied
normal). Needed to make adjacent faces consistently oriented before a join, and
by mirroring/normal-recalculation tools.

```rust
/// Reverses the winding of `face`'s loop cycle in place.
fn loop_reverse(mesh: &mut Mesh, face: FaceRef);
```

**Preconditions.** None beyond a well-formed face.

**Postcondition / invariant.** Counts unchanged. The loop cycle is traversed
in the opposite direction. Each loop keeps its `vert`, and its `edge` becomes
the edge its predecessor held in the original order, so the core loop↔edge
invariant (§5.1) holds under the reversed winding. The face's first loop does
not change. No loop of any other face moves. The face's loops come in a new
order, so the loop index table is marked dirty ([`BMESH.md`](BMESH.md) §5).

On each edge of the face, the radial cycle changes in exactly one way: the
face's loop there is replaced by a different loop of the same face, which sits
at the edge's other endpoint. Everything a radial walk observes stays put:

- **Position.** The arriving loop takes the departing loop's radial `prev` and
  `next`. A forward walk from the entry visits the same faces in the same
  order as before the flip.
- **Entry.** If the departing loop was the edge's entry, the arriving loop
  becomes the entry. The entry therefore stays on the same face. If the entry
  was another face's loop, it is untouched.
- **Boundary edges.** If the face was alone on the edge, the arriving loop is
  alone on it too, and is the entry.

**Surgery.** Name the face's loops `l_0 … l_{n-1}` in their original order, with
`l_i` on edge `e_i` from `v_i` to `v_{i+1}`, and indices taken mod `n`. Loop
`l_i` moves onto `e_{i-1}` and takes the slot `l_{i-1}` held there. Because `l_i`'s own slot on `e_i` is
taken by `l_{i+1}` in the same pass, record every loop's edge and radial
neighbours before rewriting any of them.

```rust
fn loop_reverse(mesh: &mut Mesh, face: FaceRef) {
    let loops: Vec<LoopRef> = face_loops(mesh, face).collect();   // original order
    let count = loops.len();
    // (edge, radial prev, radial next) of every loop, read before any rewrite.
    let before: Vec<(EdgeRef, LoopRef, LoopRef)> = loops
        .iter()
        .map(|&l| (mesh[l].edge, mesh[l].radial_links.prev, mesh[l].radial_links.next))
        .collect();

    for i in 0..count {
        let arriving = loops[i];
        let departing = loops[(i + count - 1) % count];
        let (edge, radial_prev, radial_next) = before[(i + count - 1) % count];

        if radial_next == departing {
            // The face was alone on `edge`.
            mesh[arriving].radial_links = Links { prev: arriving, next: arriving };
        } else {
            mesh[arriving].radial_links = Links { prev: radial_prev, next: radial_next };
            mesh[radial_prev].radial_links.next = arriving;
            mesh[radial_next].radial_links.prev = arriving;
        }
        if mesh[edge].radial_start == Some(departing) {
            mesh[edge].radial_start = Some(arriving);   // the entry follows the slot
        }
        mesh[arriving].edge = edge;
    }

    for &l in &loops {
        let links = mesh[l].loop_links;
        mesh[l].loop_links = Links { prev: links.next, next: links.prev };
    }
}
```

In a face that uses each of its edges with one loop, the writes to radial
neighbours never land on the face's own loops, because every radial neighbour
read from `before` belongs to another face.

*A face that uses an edge twice* needs one more step. A neighbour in `before` can
then be a loop of the same face, and that loop leaves the edge too. Use the loop
that arrives in its place, which is the one after it in the original order. The two
loops that arrive are then each other's neighbours, as the two that left were.
BMesh gets this right if the face's two uses of the edge are apart.

If one use follows directly on the other, the face runs out along the edge and straight
back. BMesh then keeps the links right only if the face's first corner is the one where
the way back ends. With any other first corner it leaves the edge with broken radial
links, and a later walk of them can miss a loop or never end. If another face uses the
edge just before the way out, the links of that edge can break too. A port should use the
rule above and not reproduce this.

*The entry on such an edge.* Where the face's first corner is the one where the way back ends and
BMesh's links stay valid, a port follows BMesh's entry, which can differ from the rule above.
Where BMesh breaks the links, there is nothing to match, and a port uses the rule above for the
links and the entry. BMesh walks the loops from the face's first
corner, and wherever a loop is its edge's entry at that moment, the next loop in the original
order becomes the entry. If the way out held the entry, the way back gets it, and then passes
it on as the walk reaches it. The entry ends on the loop at the corner where the way back ends,
one loop further than by the rule above. If the way back held the entry, the two rules agree.
Example: `[2, 3, 0, 2, 4]` is reversed to `[2, 4, 2, 0, 3]`. With the entry of `{2, 4}` on the
loop from 2 to 4, BMesh leaves it on the first corner, and the rule above on the corner at 4.
A port leaves it on the first corner too.

A layout that stores a fixed radial head rather than the entry (the
implementation note under "Where a new radial loop splices in", §6.5) must
substitute the stored head the same way: if the departing loop was the head,
the arriving loop becomes the head.

Detaching every loop and re-appending it to its new edge gives a different
result, and must not be used. The removal rule and the append rule of §6.5
would move the face's loop to just after the entry and make it the entry, on
every edge the face shares.

Worked example, `two_quads_shared_edge` (face 0 = `[0,1,2,3]` built first,
face 1 = `[1,4,5,2]` built second), flipping face 0. On the shared edge
`{1,2}`:

[![Two quads before and after reversing face 0. A points up from v1. Its replacement A' and the unchanged entry B both point down from v2.](assets/illustrations/radial-loop-reverse-light.webp)](assets/illustrations/radial-loop-reverse-light.webp)

*Before the reversal, A runs v1→v2 on face 0 and B runs v2→v1 on face 1.
Reversing face 0 puts its existing corner `A'` at v2 in A's radial slot.
A stays at v1 and leaves the shared edge. Now `A'` and B both run v2→v1.
The black arrow marks B as the entry in both views. The radial walk changes
from `B→A→B` to `B→A'→B`.*

<details markdown>
<summary>Text diagram</summary>

```text
   before   cycle  A -> B (-> A)    entry = B
            A = face 0's loop at v1 (runs 1 -> 2)
            B = face 1's loop at v2 (runs 2 -> 1)

   after    cycle  A' -> B (-> A')  entry = B
            A' = face 0's loop at v2 (runs 2 -> 1), in A's slot
            B unchanged

   detach-and-append (wrong)        entry = A'
```

</details>

Both faces' loops on `{1,2}` now start at `v2`. The entry is still face 1.

On three or more loops the wrong version also changes the cyclic order. Flip
face A on an edge whose cycle is `X -> A -> Y` with entry `Y`:

```text
   in place            X -> A' -> Y (-> X)    entry = Y    walk from entry: Y X A'
   detach-and-append   X -> Y -> A' (-> X)    entry = A'   walk from entry: A' X Y
```

The second cycle runs the three faces in the reverse cyclic order.

**Inverse.** Itself (reversing twice restores the original, entries and radial
positions included).

### 8.7 Non-manifold disentangling primitives

These primitives are what *require* the radial cycle's ability to hold more
than two loops. They convert non-manifold adjacency into separate manifold
pieces (or the reverse). They are essential to a complete operator set even
though they are used less often than the split/join pair.

A recurring subtlety: several of these create *coincident* elements (two edges
between the same vertices, two vertices at the same position). That is
deliberate — do **not** deduplicate. It also means a comparison that keys
elements purely on geometry cannot tell the results apart; equivalence must be
judged up to isomorphism (matching by incidence — see
[`MESH_COMPARISON.md`](MESH_COMPARISON.md)).

Do not read that as licence to make the *identity* choices below — which loop is
moved, which fan keeps the original vertex — freely. They are invisible to the
isomorphism **check**, and they are nevertheless part of the **contract**, for
precisely the reason §8's carve-out gives: the next operator to run reads the
cycle entries these choices leave behind. Which fan stays on `v` decides which
edges remain in `v`'s disk, hence where `v`'s anchor re-seats (§6.5), hence which
corner a later fan read surfaces first — and a customdata operator that resolves a
winner by "first face in the fan" then writes a **different mesh**. Each primitive
below therefore pins its identity choices explicitly. Isomorphism is the right test
for the *result*; it is the wrong yardstick for deciding what an operator is
allowed to do.

#### Edge separate

**Purpose.** Detach one loop from an edge's radial cycle onto a freshly created
duplicate edge with the same two endpoints, peeling one face off a shared edge.

```rust
/// Moves `l_sep` off `edge` onto a new duplicate edge with the same endpoints.
/// Returns the new edge.
fn edge_separate(mesh: &mut Mesh, edge: EdgeRef, l_sep: LoopRef) -> EdgeRef;
```

**Preconditions.** `l_sep` is on `edge`'s radial cycle and `edge`'s radial count
is ≥ 2 (there is another loop to leave behind).

**Postcondition / invariant.** `+1 E`. `edge` keeps every loop except `l_sep`;
the new edge `e_new` has a radial cycle of length 1 holding `l_sep`. `edge` and
`e_new` are now two coincident edges between the same vertices. The shape of
`l_sep`'s face is unchanged — only the edge under that one loop has a new
identity. `e_new`'s first and second endpoints are `edge`'s first and second
endpoints, in that order.

**Surgery.**

1. Create `e_new` with `edge`'s first endpoint as its first and `edge`'s
   second endpoint as its second (intentionally coincident — no
   deduplication); splice `e_new` into both endpoints' disk cycles.
2. Splice `l_sep` out of `edge`'s radial cycle by §6.5's **removal** rule (its
   radial shrinks by one; `edge`'s entry moves forward onto `l_sep`'s successor
   if and only if `l_sep` *was* `edge`'s entry, and stays put otherwise).
3. Set `l_sep.edge = e_new`, and make `e_new`'s radial cycle the single loop
   `l_sep` (its radial `next`/`prev` reference itself); `e_new`'s entry is
   `l_sep`.
4. Copy `edge`'s attributes and its flags except selection onto `e_new`.

**Inverse.** Edge splice.

#### Edge splice

**Purpose.** Fuse two coincident edges into one: move every loop from `e_src`
onto `e_dst` (which shares the same endpoints), then remove `e_src`.

```rust
/// Moves all loops from `e_src` onto `e_dst` and removes `e_src`.
fn edge_splice(mesh: &mut Mesh, e_dst: EdgeRef, e_src: EdgeRef) -> bool;
```

**Preconditions.** `e_src` and `e_dst` connect the **same two vertices**
(otherwise the operation is refused).

**Postcondition / invariant.** `−1 E`. `e_dst`'s radial cycle gains all of
`e_src`'s loops; every loop that referenced `e_src` now references `e_dst`;
`e_src` is unlinked from its endpoints' disks and freed.

**Surgery.** The splice is a **rebuild**, not a concatenation: it moves the loops
one at a time, each through the ordinary radial remove (§6.5) and radial append
(§6.5). So its output order — `e_dst`'s post-splice cycle *and* its post-splice
entry — is decided entirely by **which order it visits `e_src`'s loops in**. That
order is *not* free, and it is not "attachment order on `e_src`":

1. Repeatedly take **`e_src`'s current entry loop** — never its first-attached
   loop — remove it from `e_src`'s radial cycle, set `l.edge = e_dst`, and append
   it to `e_dst`'s radial cycle. Stop when `e_src` is wire.
2. Remove `e_src` from both endpoints' disk cycles.
3. Free `e_src`.

Step 1's "take the entry, remove it, repeat" **is** §6.2's forward traversal, and
it is worth seeing why: removing the entry re-seats the entry forward onto its
successor (§6.5), so the *next* iteration's entry is the very loop the traversal
would have visited next. The two descriptions coincide exactly.

No snapshot is needed here — and that is *not* in tension with §8.1's radial
rebuild, which insists on one for what looks like the same traversal. The
difference is where each removed loop **lands**: the splice re-appends every loop
to a **different** edge (`e_dst`), so `e_src`'s cycle only ever shrinks and the
in-place walk can never meet a loop it has already processed. §8.1's rebuild
re-appends half its loops to the **same** edge it is draining, so an in-place walk
there *can* re-enter the cycle and revisit them. Same traversal, different
destination — take the snapshot only when the destination is the source.

> **Visit order.** The splice consumes `e_src`'s loops in `e_src`'s **§6.2
> traversal order** — starting at `e_src`'s entry and running forward. For a
> pristine `e_src` (loops attached `S₁ … Sₖ`, entry `Sₖ`) that is
> `Sₖ, S₁, S₂, …, Sₖ₋₁` — **not** `S₁ … Sₖ`. A snapshot taken by walking from the
> *first-attached* loop instead is rotated by one, and since every visited loop
> is then re-appended, the rotation lands in the result. It is observable from
> **k = 2 upward**.
>
> **Append order.** Each visited loop is appended by §6.5's ordinary append rule
> — spliced in immediately after `e_dst`'s current entry, which then moves onto
> it. So `e_dst`'s **post-splice entry is the loop visited last**, i.e. `Sₖ₋₁`
> for a pristine `e_src` of length `k ≥ 2` (and `S₁` when `k = 1`).

Writing a cycle as its forward traversal from the entry, the whole operation is
one fold. Let `e_dst` read `[d₀, d₁, …, dₘ₋₁]` (`d₀` its entry) and `e_src` read
`[s₀, s₁, …, sₖ₋₁]` (`s₀` its entry). One append of `x` onto `[d₀, …, dₘ₋₁]`
gives `[x, d₁, …, dₘ₋₁, d₀]` — `x` lands after the old entry `d₀` and becomes the
new entry, so the traversal now starts at `x`, runs through what followed `d₀`,
and reaches `d₀` last. Fold that over `s₀ … sₖ₋₁` in order and you have the
post-splice reading of `e_dst`.

Worked, with `e_dst` reading `[F3, F2]` and `e_src` reading `[F1, F0]`:

```text
   e_dst: F3 F2                 (entry F3)
   append F1  ->  F1 F2 F3      (F1 after F3; entry F1; F3 now read last)
   append F0  ->  F0 F2 F3 F1   (F0 after F1; entry F0)

   post-splice e_dst reads  F0 F2 F3 F1 ,  entry F0  =  the last loop visited.
```

Note what a *first-attached-first* snapshot of `e_src` would have done here: it
would visit `F0, F1` instead of `F1, F0`, ending with `e_dst` reading
`F1 F2 F3 F0` and entry `F1` — same face set, same incidences, a different cycle
and a different entry. Nothing in a topology-only comparison (§[`MESH_COMPARISON.md`](MESH_COMPARISON.md))
can see the difference; the next operator to read the fan or rebuild the cycle
can.

**Inverse.** Edge separate (separating any one of the spliced loops back out).
The round trip restores the *incidences*, not necessarily the cycle order or the
entry — separate-then-splice is an identity up to isomorphism, not on the nose.

#### Vertex separate

**Purpose.** Split a vertex whose incident faces form more than one connected
fan into one vertex per fan, so each result is locally manifold — pulling apart
a pinch point where otherwise-disjoint surface pieces meet at a single vertex.

```rust
/// Splits `v` into one vertex per connected face-fan in its disk. Returns the
/// resulting vertices: the input vertex, then the new ones, last created first.
fn vertex_separate(mesh: &mut Mesh, v: VertexRef) -> Vec<VertexRef>;
```

**Preconditions.** None. A vertex that already forms a single fan is returned
unchanged as a one-element list.

**Postcondition / invariant.** `+k V`, where the disk holds `k + 1` fans. Each
resulting vertex carries exactly one fan; the position and attributes of `v`
are copied to every new vertex. So are all its flags except selection, which is
copied only if the caller asks for it. So is `v`'s stored normal, as it stands: it is
not recomputed for the fan the vertex keeps, and `v`'s own is not touched. A moved
edge keeps its endpoint order: the new vertex sits in the first or second slot exactly where `v` sat. **Which** fan is left on `v`, and where each
resulting vertex's **disk anchor** ends up, are fixed by the surgery below — they
are not free (§8's carve-out): a later fan read (§6.5) resolves differently for
each choice.

**Surgery.** The disk is drained one fan at a time, and each round is seeded at
`v`'s **current** disk anchor — so the anchor's own re-seat rule (§6.5, "Where the
disk anchor goes when an edge is removed") drives which fan comes up next.

1. **Collect the fan at the current anchor.** Each face incident to `v` meets it
   along exactly two edges; the loop of that face at `v` names one of them
   (`loop.edge`) and the loop before it in the face cycle names the other. Call
   those two edges *corner-adjacent* **through that face**, and take the connected
   component of that relation starting from `v`'s **current anchor** edge, using a
   **LIFO frontier**.

   Three events happen to each edge, at three different moments, and **all three are
   observable in the finished mesh** — so keep them apart:

   - **Claimed at push.** An edge is marked the instant it is *pushed* onto the
     frontier, **not** when it is popped off. An edge that is reached again later
     therefore finds itself already claimed and is **not** pushed a second time: no
     edge ever occupies two frontier slots, and each edge sits at the position its
     *first* claimant gave it. This is **not** the textbook mark-at-pop stack DFS
     (see "Marking at push, not at pop" below).
   - **Recorded at pop.** An edge is *recorded* when it is **popped** off the
     frontier and processed — never when it is pushed. (The seed is claimed and
     processed straight away, so it is recorded first.) The recorded sequence is the
     fan's **discovery order**, and it is what step 3 consumes. An implementation
     that records at *push* instead — conflating the two events above — produces a
     different discovery order, hence a different disk on the new vertex.
   - **Partners are pushed in radial-reading order.** When an edge is processed, its
     corner-adjacent partners are enumerated by walking **that edge's radial cycle
     forward from its entry** (§6.2) and mapping each loop through the corner rule
     above to its face's *other* edge at `v`. The unclaimed ones are claimed and
     pushed **in that order**, so the partner contributed by the **last** face in the
     radial reading lands nearest the top of the frontier and is popped **first**.
     This order is not free either: permuting it permutes the discovery order (the
     worked trace below turns on precisely which of the spine's three partners comes
     last).

   Marked at **push**, recorded at **pop**, re-attached (step 3) in **reverse** of the
   recorded order. The three events are easy to conflate, so in pseudocode:

   ```rust
   let mut claimed: Set<EdgeRef> = Set::new();     // event 1: set at push
   let mut frontier: Vec<EdgeRef> = Vec::new();    // LIFO; holds claimed-but-unprocessed
   let mut recorded: Vec<EdgeRef> = Vec::new();    // event 2: the discovery order

   claimed.insert(anchor);
   frontier.push(anchor);
   while let Some(e) = frontier.pop() {
       recorded.push(e);                           // recorded at POP, never at push
       for partner in corner_partners_in_radial_order(mesh, e, v) {   // event 3
           if claimed.insert(partner) {            // claim at PUSH: first claimant wins
               frontier.push(partner);
           }
       }
   }
   // step 3 consumes `recorded` from its end — never `frontier`, which is empty here.
   ```

   `corner_partners_in_radial_order` walks `e`'s radial forward from its entry (§6.2)
   and yields, for each loop of `e` at `v`, that loop's face's *other* edge at `v`.

   A manifold umbrella is one fan; a pinch is two or more. A wire edge at `v` (used
   by no face) is its own singleton fan — it has no faces, hence no partners.
2. **If that component is all of `v`'s remaining disk, stop** — those edges stay on
   `v`. So **`v` keeps the fan discovered *last***, not the first: every fan the
   drain reaches before the disk runs out is moved *off* `v`. In particular, for a
   two-fan pinch `v` keeps the fan that does **not** contain its original anchor.
   (A vertex that already forms a single fan hits this on round one, and nothing
   moves.)
3. **Otherwise move the fan off.** Create `v_new` at `v`'s position with `v`'s
   attributes. Move the fan's edges in the **reverse of their discovery order** —
   that is, drain the ***recorded*** sequence from its end, **not** the frontier
   (which is empty by now, and whose push order is *not* the discovery order): for
   each, remove its `v` endpoint from `v`'s disk, put `v_new` in the endpoint
   slot `v` held (a moved edge whose first endpoint was `v` has `v_new` as its
   first endpoint, and likewise for the second), and
   append it to `v_new`'s disk (§6.5's two disk rules apply verbatim — `v`'s anchor
   re-seats forward if the departing edge was the anchor; `v_new`'s anchor is set by
   the **first** edge to reach its empty disk and is not moved by the rest). For
   each loop of the fan sitting at `v`, set `loop.vert = v_new`. Then go back to
   step 1 with `v`'s re-seated anchor.

**Where the anchors land.** Two consequences of step 3 worth stating outright,
because they are what a later fan read sees:

- **`v_new`'s anchor is the *last* edge its fan's collection walk discovered** —
  the first one the reverse drain re-attaches — and `v_new`'s forward disk walk
  runs in reverse-discovery order.
- **`v`'s anchor obeys the disk invariant** (§6.5): it is the earliest-attached
  *surviving* edge of `v`'s disk, i.e. the earliest-attached edge of the fan that
  stayed.

**Why the frontier discipline is not a free choice — and why fan size ≤ 2 hides
it.** The LIFO frontier in step 1 fixes the *discovery order*, step 3 re-attaches
in the reverse of it, and the first edge re-attached becomes the new vertex's
anchor — so the frontier discipline lands in the mesh, exactly as the anchor and
entry re-seats do. But it is only *observable* when the frontier ever holds two
edges at once, and that happens only when some reached edge has two **unclaimed**
corner-adjacent partners. The seed is the anchor, so:

- **A fan of 1 or 2 faces cannot show it.** Its edge path is 2 or 3 edges long and
  **each reached edge** has at most one unclaimed partner when it is processed, so
  the walk is a straight line and **LIFO and FIFO agree**. A two-triangle bowtie is
  entirely made of such fans; it pins *which* fan stays and the reverse-drain, and
  nothing about the frontier.
- **A fan of 3+ faces whose seed is interior to its edge path does.** The seed then
  has two partners; LIFO drains the second-pushed branch to exhaustion first, FIFO
  interleaves, and the two orders reverse-drain into **different** anchors and
  different disk walks on the new vertex.

So a test that means to pin the frontier needs a fan of size **≥ 3** — the same
"the rule is invisible on a small case" trap that §6.5's degree ≤ 2 discussion
describes for the anchor re-seat, here applied to the collection walk.

**Marking at push, not at pop.** "LIFO frontier" still leaves one bit unsaid, and
it is a bit the mesh can see. A stack walk has two places it can mark an edge
visited:

- **At pop** (the textbook stack DFS): an edge is pushed by *every* neighbour that
  reaches it, so it can sit on the stack in several places at once; the *last*
  push wins, and duplicates are discarded on pop.
- **At push** (**what this operator does**): an edge is claimed the instant it is
  first pushed, so a later neighbour that reaches it finds it already claimed and
  **does not push it again**. Its position on the stack is fixed by its *first*
  claimant, and each edge occupies exactly one slot.

The choice only diverges when some edge has **three or more corner-adjacent
partners**, which can only happen on an edge carrying **≥ 3 faces at `v`** (three
faces are *necessary but not sufficient*: two faces spanning the same pair of edges
at `v` contribute the same partner twice, leaving corner-adjacency degree 2). So the
rule bites exactly on the non-manifold input this operator exists to handle, and
every *manifold* fan — whose corner-adjacency graph is a path or a cycle, max degree
**≤ 2** — is blind to it.

**But not for the reason one first reaches for.** It is tempting to say the two agree
at max degree ≤ 2 because "no edge is ever pushed twice" there, or that only a
degree-≥ 3 edge can re-reach an edge still sitting *un-popped* on the frontier. Both
claims are **false**, and the commonest manifold fan of all refutes them: a **closed
umbrella**, whose corner-adjacency graph is a *cycle* `e1–e2–e3–e4–e1`. Seed `e1`; it
claims and pushes `e4` then `e2`. Pop `e2`, push `e3`. Pop `e3` — its partners are
`e2` (popped) and **`e4`, which is on the frontier and has not been popped**. A
mark-at-pop walk therefore *does* push `e4` a second time, at max degree 2.

The **conclusion still holds** — the disciplines agree on every fan of max degree
≤ 2 — but the reason is about *order*, not about duplicates. Divergence needs the
duplicate to be **promoted past** something. At max degree ≤ 2 the frontier holds at
most one other edge when a re-reach happens, so the duplicate is pushed back into
the slot the original would have been popped from anyway (above, `e4` pops last
either way) and the discovery order is unchanged. Generally: **the two disciplines
diverge only when the re-reached edge is enumerated *after* the reaching node's other
unclaimed partners**, so that its duplicate is not buried under a later push and is
popped *earlier* than its first claim would have had it — see the far-leg control at
the end of this section, where a degree-3 spine still fails to discriminate for
exactly this reason. Mark-at-push leaves every edge where its *first* claimant put
it; mark-at-pop lets a later claimant promote it. When they part, the discovery order
differs, hence (step 3) the re-attachment order, hence the disk anchor and disk walk
on the new vertex — a different mesh under §8's carve-out, invisible to an
isomorphism check.

*Worked trace.* Take a **three-page book** at hub `v`, its pages created in this
order: `f_p = [v,a,p]`, then `f_q = [v,a,q]`, then `f_r = [v,a,r]`. All three share
the spine `{v,a}`, so `{v,a}` carries three faces at `v` and has corner-adjacency
degree 3. Add **one chord face** `f_c = [v,q,p]`, which introduces the single extra
adjacency `{v,p}`–`{v,q}`. Finally — and this ordering is load-bearing, see below —
attach a **disjoint fan** (a triangle touching `v` and nothing else of the book)
**last**. Corner adjacency at `v` (the disjoint fan is a separate component of this
graph and is omitted):

```text
        {v,p} ---- f_p ---- {v,a} ---- f_r ---- {v,r}
            \                 /
             f_c            f_q
               \            /
                \          /
                   {v,q}
```

*Legend.* A **node** is one of `v`'s edges; a **link** is a **face**, joining the two
edges that face meets `v` along. `{v,a}` (the spine) has corner-adjacency degree
**3** — `f_p`, `f_q`, `f_r`; `f_c` is the chord, the one extra link. What the walk
turns on is not the adjacency *set* but the *partner order* at each node, which step
1 fixes as the node's **radial reading** (§6.2) mapped through the corner rule. A
pristine radial reads its **last-attached face first**, then the rest in attachment
order (§6.5), and faces were created `f_p, f_q, f_r, f_c` — so:

| node | radial reading | partners pushed, in order |
|---|---|---|
| `{v,p}` | `f_c`, `f_p` | `{v,q}`, `{v,a}` |
| `{v,a}` | `f_r`, `f_p`, `f_q` | `{v,r}`, `{v,p}`, **`{v,q}` last** |
| `{v,q}` | `f_c`, `f_q` | `{v,p}`, `{v,a}` |
| `{v,r}` | `f_r` | `{v,a}` |

`v`'s disk anchor is `{v,p}`: `f_p` is the first face built and it mints its closing
perimeter edge first (§6.5), so `{v,p}` is `v`'s earliest attachment. That is where
the walk seeds:

```text
   seed {v,p}  -> claimed + recorded at once
                  partners in radial-reading order: {v,q} (via f_c), then {v,a} (via f_p)
                  both unclaimed -> both CLAIMED and pushed, in that order

   frontier (top first): {v,a} {v,q}         recorded: p
   pop {v,a}   -> partners, in radial-reading order:
                    {v,r} (via f_r) - unclaimed -> claim + push
                    {v,p} (via f_p) - claimed
                    {v,q} (via f_q) - CLAIMED AT PUSH by the seed - NOT re-pushed

   frontier (top first): {v,r} {v,q}         recorded: p a
   pop {v,r}   -> partner {v,a} (claimed)

   frontier (top first): {v,q}               recorded: p a r
   pop {v,q}   -> partners {v,p}, {v,a} (both claimed)

   frontier empty                            recorded: p a r q
```

Discovery order (the *recorded* sequence — pops, not pushes) is
`{v,p} {v,a} {v,r} {v,q}`. Step 3 re-attaches in **reverse** of it, so the new
vertex's disk reads `q, r, a, p` — anchored on `{v,q}`, the last edge *recorded*.

*Why the disjoint fan must be attached last.* It plays no part in the **walk** — it
is a separate component of the corner-adjacency graph — but it is decisive for
whether the walk's order is ever *written into the mesh*. Steps 2 and 3 only move the
fan that the drain **reaches**, and round one seeds at `v`'s **current anchor**. Build
the disjoint fan *before* `f_p` and the anchor lands **in it**: round one drains the
disjoint fan onto the new vertex, the book fan is then all of `v`'s remaining disk, so
round two stops at step 2 and the book fan **stays on `v`** — its discovery order is
never consumed by step 3, and `v`'s surviving disk order is fixed by §6.5's re-seat
rule, not by the frontier. The whole push-vs-pop distinction becomes **unobservable**.
Attaching the disjoint fan **after `f_p`** (in practice: last) keeps `v`'s anchor on
`{v,p}`, so the *book* fan is the fan that moves and its discovery order becomes the
new vertex's disk. This is the same "the rule is invisible on the wrong fixture" trap
as fan size ≤ 2 above, one level up: the fan carrying `v`'s anchor is the one whose
walk order the mesh records.

The load-bearing step is the one flagged `CLAIMED AT PUSH`. A mark-at-pop walk does
**not** consider `{v,q}` visited there — it is on the frontier but has not been popped
— so it pushes `{v,q}` a second time; and because the spine's partner order puts
`{v,q}` **after** `{v,r}`, that duplicate lands **on top of** `{v,r}` and is popped
*third*. Discovery `{v,p} {v,a} {v,q} {v,r}`, new disk `r, q, a, p`, anchor `{v,r}`.
Same faces, same incidences, a different disk.

*Why the chord's leg decides whether the shape discriminates at all.* Move the chord
to the other leg — `f_c = [v,r,p]`, so the extra adjacency is `{v,p}`–`{v,r}` — and
the two disciplines **agree** again. The seed now pushes `{v,r}` then `{v,a}`; the
spine enumerates `{v,r}` (claimed), `{v,p}` (claimed), `{v,q}` (push). A mark-at-pop
walk does re-push `{v,r}` at the spine, but the spine's *next* partner `{v,q}` is
pushed immediately on top of it — burying the duplicate — so `{v,q}` still pops
first and `{v,r}` second, exactly as under mark-at-push. Both read discovery
`{v,p} {v,a} {v,q} {v,r}` → disk `r, q, a, p`. That shape is a useful **control**
(it exercises the same walk and the same degree-3 spine) but cannot pin the rule.

This is the order criterion from "Marking at push, not at pop" above — the two
disciplines diverge only when the re-reached edge is enumerated **after** the reaching
node's other unclaimed partners, so that its duplicate is not buried by a later push —
now cashed out on a concrete hub. Here it means the chord must land on the leg whose
face comes **last** in the spine's radial reading — `f_q`, i.e. the page built
*second*, since a pristine radial reads its last-attached face first and then the
rest in attachment order. It is not a free choice of fixture: it is a consequence of
the partner order fixed in step 1.

**Inverse.** Vertex splice merges the vertices back together.

#### Unglue region, make vert

**Purpose.** Peel a single face corner away from its vertex onto its own new
vertex.

```rust
/// Peels the corner `l_sep` onto a new vertex; returns that vertex.
fn unglue_region_make_vert(mesh: &mut Mesh, l_sep: LoopRef) -> VertexRef;
```

**Preconditions.** `l_sep` is the corner (loop) to peel. Call the vertex it sits at
`v`.

**Postcondition / invariant.** `+1 V`, and `+1 E` for each of the corner's two edges
that was shared. The corner `l_sep` and its two edges are on the new vertex, and everything else that was at `v` is still on `v`, however many
fans that is. The result is always the new vertex, so afterwards
`l_sep.vert` equals it. A corner that already had `v` to itself moves too, and
leaves `v` with no edges.

**Surgery.**

1. If `l_sep`'s own edge is shared (radial ≥ 2), edge-separate `l_sep` off it. Then
   do the same for the edge entering the corner and the loop before `l_sep`. The
   corner's two edges now carry only its face.
2. Create the new vertex with `v`'s position, attributes, stored normal and flags
   except selection.
3. Set `v`'s disk anchor to `l_sep`'s edge. Move `l_sep`'s edge to the new vertex,
   then the edge entering the corner, each by the disk rules of §6.5, and set
   `l_sep.vert` to the new vertex.
4. Return the new vertex.

The new vertex is anchored on `l_sep`'s edge, with the entering edge after it. `v`
is anchored on the first edge after `l_sep`'s edge, in the disk step 1 left, that is
not the corner's other edge. For example, take a hub whose disk reads `{0,2} {0,1} {0,3}
{0,4}` and unglue the corner of `[0,1,2]`. Edge `{0,1}` is not shared, and the copy
of `{0,2}` joins the end of the disk. The new vertex has `{0,1}` and the copy, and
the hub reads `{0,3} {0,4} {0,2}`. Step 3 set the anchor directly, so this hub is an
exception to §6.5's disk invariant: `{0,2}` is its earliest-attached edge, and the
anchor is `{0,3}`.

Vertex separate is not a substitute. It splits every fan at `v`, and it leaves the
last one it finds on `v`, which can be the corner's.

**Inverse.** Re-splice the duplicated edges and merge the vertices.

```text
 before: a pinch vertex V           after: split into V1 and V2

   A --- B                            A --- B
    \   /                              \   /
     \ /                                V1        V split into one vertex
      V                                           per fan; the two fans are
     / \      two fans meet             V2        now separate, each locally
    /   \     only at V                /   \      manifold.
   C --- D                            C --- D
```

*Vertex separate: a non-manifold pinch vertex shared by two fans is pulled
apart into one vertex per fan.*

---

## 9. Composing higher-level operations

Every higher-level modeling operation is expressed as a sequence of the Euler
operators above. A few representative examples in pseudocode follow; they
assume the Euler operators from [Section 8](#8-the-euler-operators).

**Edge split at a parameter.** Split an edge and place the new vertex by
interpolation, optionally blending attributes.

```rust
fn edge_split_at(mesh: &mut Mesh, e: EdgeRef, near: VertexRef, t: f32) -> VertexRef {
    let far = other_endpoint(mesh, e, near);
    let (v_new, _e_new) = split_edge_make_vert(mesh, e, near);
    mesh[v_new].position = lerp(mesh[near].position, mesh[far].position, t);
    // (attribute interpolation hooks fire here — see Section 10; a layer that does
    // not interpolate keeps a copy, Section 10.1)
    v_new
}
```

**Subdivide an edge into N segments.** Repeated edge split.

```rust
fn edge_split_n(mesh: &mut Mesh, e: EdgeRef, near: VertexRef, cuts: u32) -> Vec<VertexRef> {
    let mut out = Vec::new();
    let (mut cur_edge, mut cur_near) = (e, near);
    for i in 0..cuts {
        let t = 1.0 / (cuts as f32 - i as f32 + 1.0);
        let v = edge_split_at(mesh, cur_edge, cur_near, t);
        out.push(v);
        cur_near = v; // march toward the far endpoint
    }
    out
}
```

**Face join — the composed, *loop-minting* merge.** Before edge rotate, state the
merge it is built on, because it is **not** the Euler operator of §8.4 and the
difference is observable.

The composed face join takes **`n ≥ 2` faces forming an edge-connected region**
and lays a single face over their union. It does **not** chain JFKE calls. It
**constructs** the union as a *new* face over the region's boundary edges, and
then — in its default, deleting mode — removes the inputs by **cascade**, not
by killing them directly. (The primitive also has a *non-deleting* mode, which
inverts exactly that property: it kills the input faces by name and leaves the
interior edges and buried verts behind as wire edges and **wire verts** — a
buried vert keeps its whole disk, so it is not left *loose* (§6.2). That mode is
the **majority** convention among the dissolve operators that call this
primitive at all: `dissolve_edges`, `dissolve_verts` and `dissolve_limit` all
take it, each sweeping the wire leftovers in its own garbage-collect pass, and
only `dissolve_faces` takes the deleting mode; see
[`operators/DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md) §4.1.6.)

```rust
/// Merge an edge-connected region of faces into one. The union is a NEW face.
/// The inputs are removed as COLLATERAL of killing the region's interior edges
/// and buried verts — see the postcondition below. Returns the union.
fn faces_join(mesh: &mut Mesh, region: &[FaceRef]) -> Option<FaceRef> {
    // 1. The union's boundary: every edge used by exactly one loop of the region
    //    (edges interior to the region — used by two — are dropped).
    let boundary = region_boundary_edges(mesh, region);

    // 2. CONSTRUCT the union. This is a face *construction*: it mints one fresh
    //    loop per boundary edge and APPENDS it to that edge's radial cycle, so
    //    each boundary edge's radial entry lands on the union's loop (§6.5).
    //    Per-face attributes, the stored normal included, are copied from
    //    `region[0]`, the caller's first face, not from any radial entry.
    let union = create_face(mesh, &boundary, /* attrs from */ region[0])?;

    // 3. CASCADE. Two collected sets, and they PARTITION the dying edges:
    //
    //    - `interior_edges_to_kill`: the region's interior edges that are
    //      genuinely manifold (no face outside the region uses them) AND have
    //      no buried endpoint. An interior edge used from OUTSIDE is left
    //      completely alone; an interior edge with a BURIED endpoint is
    //      deliberately EXCLUDED here — it dies inside that vert's disk in the
    //      next line, and collecting it as well would be a double kill.
    //    - `region_enclosed_verts`: the verts buried entirely inside the
    //      region. Killing one takes its whole disk with it, and every edge of
    //      that disk is (necessarily) one of the genuinely-manifold interior
    //      edges the previous set excluded.
    //
    //    Each kill drags the faces above it down with it: THAT is what removes
    //    the input faces. Nothing here kills a face by name.
    for e in interior_edges_to_kill(mesh, region) { kill_edge(mesh, e); }
    for v in region_enclosed_verts(mesh, region)  { kill_vert(mesh, v); }

    Some(union)
}
```

**Postcondition — read this before implementing.** An input face is removed
**iff it was incident to one of those killed edges or verts.** A region face
whose only interior edge is one of the left-alone kind, and which has no buried
vert, is **not removed**: it stays in the mesh with the union face lying over
the top of it. This is not a corner case to be tidied away — it is the
primitive's contract, and it is observable. The full rule (including why a
buried vert is killed *instead of* its edges, never as well as — the exclusion
the two collected sets above encode) is derived in
[`operators/DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md) §4.1.3, and the
survivor behaviour is worked in §4.1.4 there.

A caller that wants the tidy "n in, 1 out" mesh must delete such survivors
*itself*, after the join — which is exactly what the dissolve-faces operator's
cleanup pass does ([`operators/DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md)
§5). Do not push that cleanup down into the join.

Three properties follow **mechanically** from §6.5's entry-motion discriminant,
and all three are load-bearing:

- **The union is minted, so every boundary edge's entry moves onto it**, spliced
  immediately after that edge's pre-merge entry. This is not a deliberate re-seat
  — it is just what appending a fresh loop does. It is the reason the dissolve
  family's donor chains work (see
  [`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.3).
- **The union is minted *once*, even for `n > 2`.** So each boundary edge is
  seated exactly once. An implementation that instead chains `n − 1` pairwise
  merges and re-seats at every step will pass through **intermediate seats the
  reference never occupies** — and on any boundary edge kept alive at radial ≥ 3,
  removing one of those intermediate loops *from the entry* pushes the entry
  **forward** (§6.5's removal rule) and lands somewhere the reference never was.
  Mint once.
- **Edges interior to the region are never seated at all** — the union has no
  loop on them. An interior edge used from outside the region survives the join;
  it loses the region's loops only as and when the region faces carrying them are
  themselves removed by the cascade, and §6.5's removal rule says the remaining
  loops keep their order. (If a region face on such an edge is *not* removed —
  the postcondition above — then its loop stays on that edge too.)

The **pairwise** case (`n = 2`) is this same operator with a two-face region; it
is *not* JFKE. Callers wanting the reference's radial entries must not substitute
one for the other: JFKE (§8.4) reuses a handle and moves **no** entry, while this
constructs a union and moves **every** boundary entry.

**The union's first loop and winding.** Walk `region[0]`'s loops from its first
loop and stop at the first loop whose edge is a boundary edge of the region
(used by exactly one loop of the region). The union's first loop sits at that
loop's vertex, and the union winds the same way, so its second corner is the
other end of that edge. For a two-triangle region this means: the union starts
at the vertex of `region[0]`'s first loop, or at the next loop's vertex when
the first loop lies on the shared edge. Operators that read a merged face's
corners from its first loop depend on this (for example
[`operators/JOIN_TRIANGLES.md`](operators/JOIN_TRIANGLES.md) §6.2).

The pairwise form called with an edge's two loops takes the face of the first
loop passed as `region[0]`. If the two faces wind against each other across the
edge, it first reverses the second face (§8.6), so the union always winds as
`region[0]` does.

**Storage slots.** The union is allocated before any input is freed, so it never
takes an input's slot, and the slots the inputs leave are free when the join
returns ([`BMESH.md`](BMESH.md) §3, *Storage order*). The last slot freed is the
next one taken. The inputs are freed in this order:

- *Deleting.* The edges in `interior_edges_to_kill` are killed first, then the
  vertices in `region_enclosed_verts`. One walk collects both: the faces in
  `region` order, each from its first loop, and at each loop the edge that loop
  lies on. At an edge with a buried end, `verts[0]` is tested before `verts[1]`.
  Each edge and vertex is collected once, where the walk first meets it. Killing
  a vertex kills the edges of its disk from the anchor on. Killing an edge frees
  the faces still on it, in radial order from the entry.
- *Non-deleting.* The inputs are freed in `region` order.

For two faces with one shared edge and no third face on it, the deleting form
therefore frees the face of that edge's radial-entry loop first and the other
face second, whichever of them is `region[0]`. Reversing the second face does
not change this, because a reversal leaves the entry on the same face (§8.6).
For two faces that share several edges, the first edge killed decides, and it
need not be the edge the caller joined across.

When the join drops the union and returns a coincident face instead
([`operators/DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md) §4.2), it frees
the union's slot before any input's. An input that survives a deleting join
keeps its slot. A failed join allocates and frees no face.

**The union's header flags.** The union takes every header flag of `region[0]`
except its two selection bits, the face's own and the separate UV one. Smooth,
hidden and the tags are copied, and the union is created with both selection
bits clear even when every input face was selected
([`BMESH.md`](BMESH.md) §13). The other input faces' flags are not read. The
n-input and pairwise forms do the same. In the double case below, the face
returned keeps its own flags, selection included. Every operator in the table
below carries the framework's selection flush, which can change the union's
selection after an outermost run in vertex or edge select mode (*Callers* under
"Edge rotate" below).

**The active face.** If the mesh had an active face before the join and has none
once the inputs are deleted, the face the join returns becomes active
([`BMESH_API.md`](BMESH_API.md) §9). An active input that survives a deleting join
stays active. A caller that then deletes the returned face, as `dissolve_faces`
does with a double, leaves the mesh without an active face.

**The union's stored normal.** The union copies `region[0]`'s stored normal
along with the rest of its per-face data. The join does not compute a normal
from the union's corners, in either delete mode, so the union's stored normal
is `region[0]`'s even when the union does not lie in one plane. Example: a flat
triangle with normal `(0, 0, −1)` joined to a triangle folded 30° away from it
across their shared edge. With the flat triangle as `region[0]` the quad stores
`(0, 0, −1)`; with the folded one it stores the folded triangle's normal. The
quad's geometric normal lies 15° from each. Reversing the second face in the
pairwise form does not matter here, because the second face's normal is never
read. When the caller asks for a coincident pre-existing face to be reused in
place of the union (the double case,
[`operators/DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md) §4.2), the face
returned keeps its own normal (compare §8.4).

That is the rule for a direct call and for every use inside an operator's body.
At an operator's output it is usually overwritten: every operator below carries
the framework's normals-refresh flag, so when it runs as the outermost operator
the whole mesh's stored normals are recomputed on return
([`BMESH.md`](BMESH.md) §11.3). The copied normal then survives only inside the
body, in a nested run, or for a direct call of the join itself.

Which of these operators reuse a coincident face, and which leave it beside the union, is
in [`operators/DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md) §4.2.

| Operator | Join form | `region[0]` | Stored normal inside the body | At the output of an outermost run |
|---|---|---|---|---|
| `join_triangles` | pairwise, deleting | the triangle holding the merged edge's radial-entry loop | copied; §6.3's re-scoring reads it ([`operators/JOIN_TRIANGLES.md`](operators/JOIN_TRIANGLES.md) §5.4) | refreshed |
| `dissolve_faces` | n-input, deleting, once per region | the region's first face | copied | refreshed |
| `dissolve_edges` | pairwise, non-deleting, once per input edge | the face of the edge's radial-entry loop | copied | refreshed |
| `dissolve_verts` | pairwise, non-deleting, once per spoke of each input vertex | the face of the spoke's radial-entry loop | copied | refreshed |
| `dissolve_limit` | pairwise, non-deleting, once per merged edge | the face of the edge's radial-entry loop | recomputed from the merged face's corners straight after each merge, because later merge costs read it | refreshed |
| `triangle_fill` with `use_dissolve` | pairwise, non-deleting | the face of the edge's radial-entry loop | copied; the fill's triangles store a zero normal until the refresh ([`operators/TRIANGLE_FILL.md`](operators/TRIANGLE_FILL.md) §1) | refreshed |
| `connect_verts_concave` | n-input with the edge's two faces, deleting | the face of the edge's radial-entry loop | copied | refreshed |
| `unsubdivide` | pairwise, deleting, inside its single-vertex dissolve | the face of the joined edge's radial-entry loop | copied | refreshed |
| `rotate_edges`, `beautify_fill` | edge rotate (below): pairwise, deleting, then a face split | see "Edge rotate" below | copied to both new faces, one of them negated for opposite-wound inputs | refreshed |

A join that recomputes the normal itself differs from BMesh inside operator
bodies on non-flat faces (join-triangles' re-scoring is the observable case)
and for direct calls.

**Edge rotate.** Replace the edge shared by two faces with another diagonal of
their union. The order is: create the new edge, join the two faces with the
composed face join (above), then split the union along the new edge with the
edge-reuse form of SFME (§8.3.1).

```rust
fn edge_rotate(mesh: &mut Mesh, e: EdgeRef, ccw: bool, checks: RotateChecks) -> Option<EdgeRef> {
    // Always required, whatever `checks` holds ("Refusals" below).
    if !has_rotatable_shape(mesh, e) { return None; }

    let entry_side = radial_entry(mesh, e);
    let other_side = radial_partner(mesh, entry_side);
    // `J` is the join's first face (region[0]); `K` is the other face.
    let (j_side, k_side) = if ccw { (other_side, entry_side) } else { (entry_side, other_side) };
    let (face_j, face_k) = (mesh[j_side].face, mesh[k_side].face);

    // `e`'s endpoints in the direction its radial-entry loop runs.
    let (entry_start, entry_end) = (mesh[entry_side].vert, mesh[mesh[entry_side].next].vert);
    let apex_j = corner_beside(mesh, face_j, entry_start, /* not */ entry_end); // `a`
    let apex_k = corner_beside(mesh, face_k, entry_end, /* not */ entry_start); // `b`
    if refused_by(mesh, checks, e, apex_j, apex_k) { return None; }

    // The new edge comes first, while `e` is alive to be copied.
    let existing = if checks.splice { find_edge(mesh, apex_j, apex_k) } else { None };
    let new_edge = match existing {
        Some(edge) => edge, // reused as it is, nothing copied
        None => create_edge_from_example(mesh, apex_j, apex_k, /* example */ e),
    };

    let flags_j = mesh[face_j].flags; // every flag, selection included
    let flags_k = mesh[face_k].flags;
    let opposite_wound = mesh[entry_side].vert == mesh[other_side].vert;

    // The MINTING join (§9's "Face join"), not the Euler JFKE of §8.4: the merged
    // face is a fresh construction, so the union's perimeter edges have their
    // radial entries re-seated onto it. Substituting JFKE here reaches the same
    // topology with DIFFERENT radial entries, observable at radial >= 3.
    // The pairwise form reverses `K` first when the two wind against each other.
    // It kills `e`. On failure `new_edge` stays behind ("Failed join" below).
    let union = faces_join_pair(mesh, j_side, k_side)?;

    // SFME from `a` to `b`, reusing the edge that already joins them: `union`
    // keeps the run a -> b, `new_face` takes b -> a. Both copy `union`'s stored
    // normal and per-face data (J's). Each `?` leaves `union` whole in the mesh
    // ("Refused split" below).
    let at_a = loop_at_vert(mesh, union, apex_j)?;
    let at_b = loop_at_vert(mesh, union, apex_k)?;
    let new_face = split_face_reusing_edge(mesh, union, at_a, at_b)?;

    // False only when a diagonal already existed ("An existing diagonal" below).
    if radial_count(mesh, new_edge) == 2 {
        // J's flags go to the face on the new edge's radial-entry loop
        // (`new_face`), K's to the face keeping the union's handle.
        mesh[new_face].flags = flags_j;
        mesh[union].flags = flags_k;

        if opposite_wound {
            reverse_face(mesh, union); // §8.6, stored normal negated: wound as K was
            if ccw {
                move_radial_entry_to_next(mesh, new_edge);
            }
        }
    }
    Some(new_edge)
}
```

*Direction.* A direction flag (`ccw`) picks the new diagonal's endpoints and
the join's first face. Call the face on `e`'s radial-entry loop `F_entry` and
the other face `F_other`.

- `ccw` false: the join's first face `J` is `F_entry`, and `K` is `F_other`.
- `ccw` true: `J` is `F_other`, and `K` is `F_entry`.

Take `e`'s endpoints as `entry_start` and `entry_end`, in the direction `e`'s
radial-entry loop runs. The new diagonal goes from `a`, the corner of `J`
adjacent to `entry_start` other than `entry_end`, to `b`, the corner of `K`
adjacent to `entry_end` other than `entry_start`. So `a` and `b` always sit
beside different endpoints of `e`, however the two faces wind. On two
triangles `a` and `b` are the two apexes for either value of `ccw`, so both
values build the same two triangles. They still differ in which face is `J`,
which decides the outputs' first loops, stored normal and per-face data. On
larger faces the two values also connect different corner pairs.

*First visits.* `corner_beside` finds the corner of a face beside vertex `v`, on
the side away from vertex `w`, in this order:

1. Walk the face from its first loop and stop at the first loop at `v`.
2. If the corner before that loop is `w`, return the corner after it.
3. Otherwise, if the corner after it is `w`, return the corner before it.
4. Otherwise there is no result.

The function compares vertices, so the edge to `w` need not be `e`. On a face that
visits `v` once, step 4 is never reached. On a face that visits `v` twice, the
first visit may be elsewhere than beside `e`:

- If it is beside `w` through an edge parallel to `e`, the corner found is the one
  there. Example: `[0, 1, 2, 3]` and `[1, 0, 4, 1, 0, 5]`, where `e` is the second
  face's side from its second 1 to its second 0, and a parallel edge is its first
  side. With `ccw` false the rotation would connect 5 and 3. Beside `e` the corner
  is 4, not 5.
- If it is not beside `w`, step 4 is reached and the rotation is undefined, unless
  the shape test has refused at the other end first (*Refusals* below): BMesh
  reads through the missing corner and crashes. An implementation may use the
  corner beside `e` instead. Example: `[0, 1, 2, 3]` and `[0, 5, 1, 0, 4, 3]` on
  `{0, 1}` crash for both values of `ccw`, with or without exists. The second face
  meets 0 first between 3 and 5.

The split needs no such rule. The union visits no vertex twice, so it has one
corner at `a` or none, and the same at `b`.

*The new edge's data.* The new edge is created from `e` as its example
([`BMESH.md`](BMESH.md) §13). It takes:

- every edge customdata layer, copied verbatim (crease, bevel weight, any named
  layer);
- every header flag except selection: seam, smooth (so a sharp edge stays
  sharp), hidden, and the general-purpose tags.

It is always created unselected, even when `e` was selected. Operator flags
([`BMESH.md`](BMESH.md) §7) are not copied. The split adds nothing. It finds the
new edge already joining `a` and `b`, uses it, and writes none of its data, so
the split's own default for a new edge never appears. The union's perimeter
edges keep their own data.

An implementation that lets the split create the edge gets the same edge data by
copying from a saved copy of `e` afterwards. One difference remains. The new edge
is allocated while `e` still exists, so it never takes `e`'s storage slot, and a
later pass over the edges in storage order meets it elsewhere.

*Corner order.* The join builds the union over `J` and `K` with `J` as
`region[0]`, so the union winds as `J` and starts where "The union's first loop
and winding" above says. The split is then called with the union's loop at `a`
first and its loop at `b` second (`l_a` and `l_b` in §8.3). The union's handle
keeps the run from `a` forward to `b`; the new face takes the run from `b`
forward to `a`, and its loop on the new diagonal is that edge's radial entry.
Their first loops follow §8.3's table.

*The faces' data.* Both faces copy the union's stored normal, material index and
face customdata, which are `J`'s. `K`'s are lost. The element flags are then put
back per input, whole: the new face gets all of `J`'s and the face keeping the
union's handle gets all of `K`'s, with smooth, hidden, select and the tags among
them. If `J` was the mesh's active face the new face becomes active, and if `K`
was, the face keeping the union's handle does.

*The corners' data.* Corner layers are copied, never blended. Every corner off
`e` keeps its values. At each endpoint of `e` the two faces had one corner each,
and one survives. Let `J`'s loop on `e` run from `p` to `q`. The union takes
`K`'s corner at `p` and `J`'s corner at `q`. The split then gives both output
faces the same values at `a` (`J`'s corner there) and at `b` (`K`'s). When the
two faces wind consistently this drops, from each face, the corner its loop on
`e` starts at, so `ccw` does not affect the choice. When the two faces share a
second edge and the join succeeds (*Failed join* below), each corner of the
union instead comes from the input face that owns the union edge leaving that
corner.

Worked example: triangles `t0 = [0, 1, 2]` and `t1 = [0, 2, 3]` share
`e = {0, 2}`, and `t1` was created second, so `F_entry = t1`.

| `ccw` | `J` | union | split | kept half (union's handle), flags | new half, flags | stored normal, material and face layers of both |
|---|---|---|---|---|---|---|
| false | `t1` | `[2, 3, 0, 1]` | `3` to `1` | `[3, 0, 1]`, `t0`'s | `[2, 3, 1]`, `t1`'s | `t1`'s |
| true | `t0` | `[0, 1, 2, 3]` | `1` to `3` | `[1, 2, 3]`, `t1`'s | `[0, 1, 3]`, `t0`'s | `t0`'s |

Each half is listed from its first loop. In both rows, corners at 0 and 1 carry
`t0`'s values and corners at 2 and 3 carry `t1`'s. `t0`'s corner at 2 and `t1`'s
corner at 0 are gone. If `{0, 2}` was a selected sharp seam with crease 0.5,
`{1, 3}` is an unselected sharp seam with crease 0.5.

*Storage slots.* The face that keeps the union's handle takes the most recently
freed face slot, or a new slot at the end when none is free. The join then frees
`F_entry` and after it `F_other` ("Storage slots" under the face join), and the
split puts the new face into `F_other`'s slot. `F_entry`'s slot is left as the
most recently freed one, so the next rotation's union takes it. This holds for
both values of `ccw` and for opposite-wound inputs. When the two faces share a
second edge, the new face takes the slot of whichever face the join frees last,
and the slot of the face freed first is left as the most recently freed one.

Example: `t0` and `t1` above sit in slots 1 and 2, slot 0 holds another face and
no slot is free. Rotate `{0, 2}` and then `{1, 3}`, both with `ccw` false:

| After | slot 1 | slot 2 | slot 3 |
|---|---|---|---|
| start | `t0`, `[0, 1, 2]` | `t1`, `[0, 2, 3]`, holds the entry | not yet used |
| first rotation | new, `[2, 3, 1]`, holds the entry | free | kept, `[3, 0, 1]` |
| second rotation | free | kept, `[2, 3, 0]` | new, `[1, 2, 0]`, holds the entry |

If slot 0 had been freed before the first call, everything in the slot 3 column
would sit in slot 0 instead. With `ccw` true the first rotation fills the same
slots, with the corners of the table above. Take the opposite-wound pair below,
`t1 = [0, 3, 2]`, in the same slots. With `ccw` true the kept face, in slot 3,
holds the new diagonal's entry, so a second rotation frees slot 3 first and puts
its new face into slot 1.

The new edge is allocated before `e` is killed, so `e`'s slot is free when the
rotation returns. In a run of rotations on a mesh with no free edge slot, the
first new edge goes to the end of the edges and each later one takes the slot of
the edge rotated before it. Five cases differ. A join that also deletes a second
shared edge leaves the slot of the edge it killed last as the most recently freed.
A failed join frees no edge, and its wire edge keeps the slot it took. A rotation
that reuses an edge under the splice check (below) allocates none. A rotation
whose join kills nothing (*Marks left by a join* below) frees no edge slot and no
face slot, so its new edge and both new faces keep the slots they took. After a
refused split (below) the free edge slots are those of a completed rotation, or of
the first case if the join deleted other edges. The merged face keeps the union's
slot, and both old faces' slots stay free, the one freed last to be taken next.

*Opposite-wound inputs.* The two faces wind against each other when both their
loops on `e` start at the same vertex. The rotation goes ahead:

1. The join reverses `K` in place (§8.6), so the union winds as `J`. `K`'s stored
   normal is not negated, and nothing reads it.

   If `K` runs out along an edge and straight back, §8.6 applies. BMesh reverses
   it correctly only if `K`'s first corner is the one where the way back ends.
   Example: `[1, 0, 3]` and `[1, 0, 2, 1, 4]` on `{0, 1}`, the second holding the
   entry, `ccw` true, rotate to `[0, 3, 2]` and `[3, 2, 1]`. From any other first
   corner BMesh breaks the edge's radial links. Then either the join never
   returns, as for `[4, 1, 0, 2, 1]`, or it fails and leaves `K` reversed beside
   the new wire edge, as for `[1, 0, 2, 4, 2, 5]`. `rotate_edges` can reach this
   too. An implementation should reverse the face correctly, and the steps here
   then apply.
2. The split runs as above.
3. The half that kept the union's handle is reversed and its stored normal, a
   copy of `J`'s, is negated. It ends wound as `K` was, with `K`'s flags. The
   new half keeps `J`'s winding, normal and flags.
4. With `ccw` true the new diagonal's radial entry moves to its other loop, on
   the kept half.

The two results therefore wind against each other across the new diagonal, as
the inputs did across `e`. A reversal moves no corner data: each corner keeps
its values and its vertex, and only the corner order changes. The corner rule
above also holds unchanged, but both loops on `e` now start at `p`, so which
face supplies which endpoint depends on `ccw`.

Example: `t0 = [0, 1, 2]` and `t1 = [0, 3, 2]` on `e = {0, 2}`, `t1` created
second. Both loops on `e` run from 2 to 0. `n0` and `n1` are the stored normals
of `t0` and `t1`.

| `ccw` | `J` | kept half, flags, normal | new half, flags, normal | corner at 0 from | corner at 2 from | entry of `{1, 3}` |
|---|---|---|---|---|---|---|
| false | `t1` | `[3, 1, 2]`, `t0`'s, `−n1` | `[0, 3, 1]`, `t1`'s, `n1` | `t1` | `t0` | new half |
| true | `t0` | `[1, 3, 2]`, `t1`'s, `−n0` | `[0, 1, 3]`, `t0`'s, `n0` | `t0` | `t1` | kept half |

On faces with more than three corners, `a` and `b` follow from the entry loop's
direction, not from stepping the same way around each face. Take quads
`[0, 1, 2, 3]` and `[1, 2, 5, 4]` on `{1, 2}`, the second holding the entry.
`ccw` false lands `{3, 4}` and `ccw` true lands `{0, 5}`. Stepping backward
around both faces would give 0 and 4, both beside vertex 1.

*Refusals.* A refusal returns `None` with the mesh unchanged. One test always
runs. `e` must have exactly two loops, and at each endpoint of `e` the two faces
must continue to different corners. The corners come from *First visits* above.
The test compares the two at `e`'s first stored end, refuses if they are one
vertex, and only then looks for the two at its second. Example: `[0, 1, 2, 3]` and
`[1, 5, 6, 1, 0, 3]` both continue from 0 to 3, and the second face's first visit
to 1 is not beside 0. With `e` stored as `0, 1` the rotation is refused. Stored as
`1, 0` it crashes.

Two triangles on the same three vertices fail the test, and so do two faces that
both continue from an end of `e` along the same edge. An edge with both its loops
on one face fails it too, whichever way the loops run, if step 4 of *First visits*
is not reached, because the two faces compared are the same one. No wire edge is
made and the face is not reversed.

The caller chooses any of four checks, run in this order after the shape test:

| Check | Effect |
|---|---|
| beauty | refuse unless the squared length of `e` is greater than that of the new diagonal, both in single precision ([`operators/ROTATE_EDGES.md`](operators/ROTATE_EDGES.md) §4.2). Equal lengths are refused |
| exists | refuse if any edge joins `a` and `b`, a wire edge included |
| degenerate | refuse if a corner at `a` or `b` would flip or close to a sliver ([`operators/ROTATE_EDGES.md`](operators/ROTATE_EDGES.md) §3.3) |
| splice | refuses nothing; reuses an edge that joins `a` and `b` |

Each check can be set or clear by itself, which gives 16 sets. With exists and
splice both set, exists wins. A refusal leaves no record of which check made it, so
the order matters only where the degenerate check has no result (below): beauty or
exists may refuse the input first.

No check reads the winding. If both faces visit each vertex once, an
opposite-wound pair is refused in exactly the cases a consistently wound pair with
the same corners would be. On a face that visits a vertex twice, the winding can
decide which corner the degenerate check reads (below).

If `a` and `b` are one vertex, exists refuses, and so does beauty if `e` has
length zero too. Otherwise the input is outside the rotation's precondition,
because an edge's endpoints are distinct ([`BMESH_API.md`](BMESH_API.md) §3). With
neither exists nor splice, BMesh makes an edge from the vertex to itself, and
later walks of that vertex's disk cycle may not end. With splice it makes no edge.
An implementation should refuse and leave the mesh unchanged.

*The degenerate check's corners.* The check needs one more corner on each face:
the neighbour of `a` in `J` away from `entry_start`, and the neighbour of `b` in
`K` away from `entry_end`. Both come from *First visits*, so on a face that visits
`a` or `b` twice the check may read a neighbour of the wrong visit. For `a` in
`J`:

- If the first visit is beside another visit to `entry_start`, the check uses the
  neighbour there. Example: `[1, 0, 3]` and `F = [0, 1, 4, 0, 2, 5, 6, 2]` on
  `{0, 1}`, `F` holding the entry, `ccw` false. Here `a` is 2 and `entry_start` is
  0. The corner at 2 beside `e` is the last one, whose other neighbour is 6. The
  first visit to 2 follows the second visit to 0, so the check reads 5. With 5
  placed so that the corner flips and 6 so that it does not, the rotation is
  refused. With the two positions traded it passes the check.
- If the first visit is beside no visit to `entry_start`, the check has no result
  and BMesh crashes. An implementation may read the neighbour at the visit beside
  `e`. Example: the same rotation with `F = [0, 1, 4, 2, 5, 6, 2]`. Without the
  degenerate check, that rotation has a defined result: its join fails.

The same holds for `b` in `K`, with `entry_end` for `entry_start`. Example:
`[1, 0, 3]` and `[0, 2, 6, 5, 2, 0, 4, 1]`, which is `F` listed backwards, with
`ccw` true. Here `b` is 2, and the check reads 6.

*An existing diagonal.* When an edge `x` already joins `a` and `b`:

- **exists set:** the rotation is refused.
- **splice set, exists clear:** `x` becomes the new diagonal and is returned. It
  keeps its own customdata, flags and stored ends. No edge is made, and `e`'s data
  is lost with `e`.
- **neither set:** a second edge is created from `e`, parallel to `x`. The split
  then looks up the edge joining `a` and `b` and finds `x`, which comes before
  the newer edge in both disk cycles. The two faces attach to `x`, which keeps
  its own data. The new edge is returned with `e`'s data and no faces.

If several edges join `a` and `b`, the one used is the first that the lookup meets
([`BMESH_API.md`](BMESH_API.md) §6), called with `a` and then `b`.

Every operator below sets exists, so only a direct call reaches the last two
cases.

The split appends its two loops to `x` as it would to a new edge: the kept half's
first and the new half's second, each after the radial entry, which moves onto it
(§6.5). If `x` had the faces `x1` and `x2` with the entry on `x2`, its radial
cycle from the entry becomes new half, `x1`, `x2`, kept half.

The last block of the pseudocode runs only if the returned edge ends with exactly
two loops. With an existing diagonal that holds for a splice onto a wire edge. It
fails for a splice onto an edge that already had faces, and when neither check is
set and the faces go to `x`. Then both output faces keep the union's flags, which
are `J`'s without selection, and an opposite-wound pair ends with both faces wound
as `J`, both storing `J`'s normal. If `J` or `K` was the mesh's active face, the
kept half becomes active. The radial entry stays on the new half for either value
of `ccw`.

Example: the opposite-wound triangles `[0, 1, 2]` and `[0, 3, 2]` above with a wire
edge `{1, 3}`, rotated on `{0, 2}` with `ccw` false. With splice they become
`[3, 1, 2]` and `[0, 3, 1]`, as in the table there. With neither check they become
`[3, 2, 1]` and `[0, 3, 1]`, both on the old edge.

A join that succeeds deletes `x` if `x` has two loops, both on `J` and `K`. This
takes a face that visits a vertex twice. What follows depends on the union:

- *The union lacks a corner at `a` or `b`.* The split is refused (*Refused split*
  below) and the call returns `None`, with or without splice. With splice there is
  no new edge to hold the missing corner's vertex, so the vertex is deleted too if
  all its edges were on the two faces. Example: `[1, 0, 2, 3, 5, 4]` and
  `[0, 1, 2, 3, 1, 4, 5]` on `{0, 1}`, the second holding the entry, `ccw` false.
  Here `x` is `{4, 5}`, and the union `[1, 2, 0, 5, 3]` has no corner at 4. With
  neither check set vertex 4 stays, on the new wire edge `{5, 4}`. With splice it
  is deleted.
- *`a` and `b` are neighbours on the union*, through an edge parallel to `x`. The
  split is refused, and the call returns `None`, with or without splice (*Refused
  split* below).
- *Otherwise, neither check set.* The split uses the first edge that still joins
  `a` and `b`. That is the new one if `x` was the only other, and the rotation
  then ends as it does without an `x`. Example: `[1, 0, 4, 1, 2, 3]` and
  `[4, 3, 2, 0, 1]` on `{0, 1}`, the second holding the entry, `ccw` false. They
  share `{1, 4}` and `{2, 3}` too, and `{2, 3}` is `x`. The call returns the new
  `{2, 3}` with both faces, `[4, 3, 2, 0]` and `[3, 1, 2]`.
- *Otherwise, splice set.* The rotation has no defined result. The join deletes
  the edge that was to be returned, the split makes another one, and BMesh returns
  a reference to the deleted edge. An implementation should refuse and leave the
  mesh unchanged.

A join that fails deletes nothing, so `x` stays. Example: `[1, 0, 5, 2, 3]` and
`[3, 2, 0, 1, 4]` on `{0, 1}`, the second holding the entry, `ccw` false. Both use
`x = {2, 3}`.

*Failed join.* The join fails when the union's boundary is not one simple cycle.
That is always so when the two faces share a vertex away from `e` that is on no
second shared edge. Two faces that share one second edge, which does not touch
`e`, and nothing else fail too if they wind the same way relative to each other
across both edges, because the boundary is then two cycles. If they wind
consistently across one and against each other across the other, the boundary is
one cycle and the join succeeds. It then also deletes the second edge, unless a
third face uses it. Example: `[0, 1, 2, 3]` and `[1, 0, 4, 6, 2, 3, 7, 5]` on
`{0, 1}` lose `{2, 3}` as well.

If the second edge has a third face, or belongs to a run of shared edges, the
deletion rule under "Face join" applies unchanged. A vertex inside the run is
buried if it has no edge outside the run and no third face, and it then goes
with its edges. Otherwise it stays. The join deletes every edge of the run that
no third face uses, either directly or with a buried vertex at its other end.
Example: `[0, 1, 2, 3, 4]` and `[1, 0, 5, 7, 2, 3, 4, 6]` on `{0, 1}`, the
second holding the entry, `ccw` true, lose `{2, 3}`, `{3, 4}` and vertex 3. With
a third face `[3, 2, 8]` they lose only `{3, 4}`.

A failed join is found after the new edge exists. The rotation returns `None` and
leaves `e` and both faces in place, but the new edge stays as a wire edge from `a`
to `b` carrying `e`'s data. It stays beside an existing diagonal too, if neither
exists nor splice is set. With splice set and an existing diagonal no edge was
made, and the diagonal keeps its data. If the pair was opposite-wound, `K` also
stays reversed with its stored normal unchanged.

Two triangles never reach a failed join. Example: quads `[0, 1, 2, 3]` and
`[1, 0, 2, 4]` on `{0, 1}`, the second holding the entry, `ccw` false. They share
vertex 2, so the call returns `None` and adds the wire edge `{3, 4}`. With `ccw`
true, vertex 2 is both `a` and `b` (*Refusals* above).

*Refused split.* The split can refuse after the join has succeeded, for two reasons:

- `a` and `b` are neighbours on the union. The edge between them is then a side of
  the union, so exists refuses the rotation before it starts. Only a direct call
  without exists gets here. Example: `[0, 1, 2, 3]` and `[1, 0, 5, 2, 3, 4]` on
  `{0, 1}`, for either value of `ccw`.
- The union has no corner at `a` or at `b`. This happens when the two faces use
  every edge that they have at that vertex twice, once each or both times on one
  face. It needs a face that visits a vertex twice, and no check looks for it.

The call returns `None` and nothing is undone. `e` is gone, with every other edge
and vertex that the join deleted. One face stands in place of the two. It is the
union as the join left it: wound as `J`, with `J`'s stored normal, layers, and
flags less selection. It is the mesh's active face if `J` or `K` was. `K`'s flags
are not put back anywhere, and the last block of the pseudocode does not run.
Unless splice reused an edge, the new edge stays as a wire edge with `e`'s data.

Example of a missing corner: `[0, 1, 2, 3, 4]` and `[1, 0, 5, 3, 4, 0, 6]` on
`{0, 1}`, the second holding the entry. They share `{3, 4}` and `{4, 0}` too.

- `ccw` true connects 2 and 5, and the rotation succeeds. It deletes `{0, 1}`,
  `{3, 4}`, `{4, 0}` and vertex 4, and leaves `[2, 3, 5]` and `[1, 2, 5, 0, 6]`.
- `ccw` false would connect `a = 6` and `b = 4`. The join deletes the same three
  edges, and its union `[0, 5, 3, 2, 1, 6]` has no corner at 4. The call leaves
  that face and the wire edge `{6, 4}`. Vertex 4 stays, because a vertex with an
  edge outside the two faces is not buried.

The faces need not share a second edge. `[1, 0, 3]` and `[0, 1, 4, 1, 2]` on
`{0, 1}`, the second holding the entry, `ccw` true, would connect 3 and 4. The
second face runs out to 4 and back. The join deletes `{1, 4}` with `e`, and its
union `[0, 3, 1, 2]` has no corner at 4. The call leaves that face and the wire
edge `{3, 4}`.

Of the operators below only `rotate_edges` can reach a missing corner, at any
selection size ([`operators/ROTATE_EDGES.md`](operators/ROTATE_EDGES.md) §3.1). The
others rotate only edges between triangles, which visit each vertex once.

*A face that visits an end of `e` twice.* If every first visit is beside `e`, the
rules above apply unchanged. The rotation can succeed, as with `[0, 1, 2, 3]` and
`[1, 0, 4, 3, 0, 5]` on `{0, 1}`, which also lose `{3, 0}`. Its join can fail, as
with `[0, 1, 2]` and `[1, 0, 3, 4, 0, 5]`, whose union would pass through vertex 0
twice. Or its split can be refused, as above.

*Marks left by a join.* While the composed join looks for the edges and vertices
to kill, it marks each one it finds. At an edge with a buried end it marks the
buried vertex and not the edge. An interior edge that a third face uses gets no
mark. Marks outlast the join in two cases:

- *A failed join* leaves everything it found marked. A join of three or more
  faces also fails when it meets an edge that three of them use. It stops there,
  so only what it had found by then is marked.
- *A non-deleting join* leaves its interior edges and buried vertices in the mesh
  as wire, still marked.

A later deleting join finds the same elements but passes over a marked one, so it
does not kill it. Every deleting join does so, not only the first, until an
operator run clears the marks. The join still builds its union, and the rest
follows from the cascade:

- If it kills no other shared edge or vertex, both inputs stay in the mesh with
  the union beside them. A rotation then adds a new edge and two new faces,
  returns the new edge, and removes nothing.
- If it kills another shared edge, the inputs go with that edge. The marked edge
  is left as a wire edge.
- A marked vertex that is buried again stays, and so do its edges.

The marks are internal, and no query shows them. Every operator run clears them
on all elements when it starts and when it ends. That includes a run nested in
another operator, and operators without the normals-refresh or selection-flush
flag, such as `create_vert` and `reverse_uvs`. A mark can therefore show only
across direct calls, or between two joins of one run.

`rotate_edges` can show one within a run. Example: faces `[2, 3, 5]`,
`[0, 2, 1, 4]` and `[1, 0, 2, 3]`, created in that order, with `{2, 3}` and
`{0, 2}` selected and `use_ccw` true. The positions are those of the test
`rotate_edges_edge_marked_by_failed_join_outlives_its_rotation`.

1. `{2, 3}` is the longer edge and pops first. Its target is `{1, 5}`, and the
   degenerate guard refuses it.
2. `{0, 2}` pops. Its two faces also share vertex 1, so the join fails. It leaves
   the wire edge `{3, 4}`, marks `{0, 2}`, and leaves `[1, 0, 2, 3]` reversed.
3. Nothing has rotated, so the all-edges pass seeds both edges again. The
   reversal has changed the target of `{2, 3}` to `{0, 5}`, and it rotates. That
   takes vertex 1 off one of the faces on `{0, 2}`.
4. `{0, 2}` rotates to `{1, 5}`, but its join does not kill it. `{0, 2}` and its
   two old faces stay.

The mesh ends with five faces, and `edges.out` lists `{1, 5}` and `{0, 5}`.

No other operator is known to show a mark. Runs of `beautify_fill` on 20,000 random
triangle rings confirm its row. For `unsubdivide` a visible mark is not ruled out. The
other rows follow from the operators' definitions and have not been tested by a run.

| Operator | Why no mark shows |
|---|---|
| `beautify_fill` | it rotates only pairs of triangles, and a pair that passes the shape test has a simple quad as its union, so no join fails |
| `dissolve_edges`, `dissolve_verts`, `dissolve_limit`, `triangle_fill` with `use_dissolve` | they use only the non-deleting form, and only a deleting join passes over a mark with a visible result |
| `dissolve_faces` | it joins each region once |
| `join_triangles` | a join fails only on two triangles over the same three vertices |
| `connect_verts_concave` | the pieces it joins meet only along the diagonal between them |
| `unsubdivide` | not ruled out. A join at a vertex fails if two of its edges run to one neighbour ([`operators/UNSUBDIVIDE.md`](operators/UNSUBDIVIDE.md) §5.1), and the last join at a boundary vertex can fail ([`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.7). Either can leave marks for the rest of the run. In 12,000 random meshes built around the last join, 698 ended with it refused and none showed a mark. The first case has not been searched |

*Callers.* None of them writes edge, face or corner data on the result.

| Caller | `ccw` | Checks |
|---|---|---|
| `rotate_edges` | its `use_ccw` | exists; degenerate too when the input has more than one edge |
| `beautify_fill` | false | exists |
| `triangle_fill` with `use_beauty`, `bridge_loops` on loops of unequal length | through `beautify_fill` | exists |

An edge that `beautify_fill` rotates several times passes its data along each
time. All four operators carry the framework's selection flush. In vertex select
mode the outermost run ends by recomputing edge and face selection from the
vertices. In edge mode it recomputes face selection from the edges. Either can
change the bits the rotation left.

**Dissolve a vertex.** Remove a vertex and heal the hole, by case on its disk.
The cases are those of the single-vertex helper. The set-input operator treats
wire edges differently
([`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §3).

- *No edge, or one edge* — delete the vertex, with the edge and any face on it.
- *Wire edges only, two* — merge them, as for degree 2 below.
- *Wire edges only, three or more* — decline and change nothing.
- *Degree 2* — merge its two edges into one with JEKV (§8.2); incident faces
  each lose a corner.
- *Manifold interior* (every incident edge has radial 2, all faces in one fan) —
  with four or more spokes, three steps of the composed face join (above), each
  in its deleting mode:
  1. Reserve two spokes, `base` (the disk anchor) and `keep`, and join faces
     pairwise across every other spoke until two faces remain at the vertex.
  2. Collapse the vertex along `base`: one n-input join of every face still at
     the vertex, which kills the vertex as a buried vertex, then a re-split of
     the union between the far ends of `base` and of its disk successor.
  3. Join the two faces of that re-split pairwise across the new edge.

  No JEKV runs. The result is one face spanning the former fan with the
  vertex's corner gone.
  [`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.7 defines the
  reserved spokes and gives the schedule. The three steps assume that no face visits
  the vertex twice. §6.7 there also covers a face that does.

  With three spokes every spoke shares a face with the anchor, so there is no
  `keep` spoke. The fan takes one pairwise deleting join across the anchor
  spoke, then the plain collapse: JEKV (§8.2) on the vertex, now at degree 2.
  There is no re-split and no final join; see
  [`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.7,
  "Low-valence special cases — the no-keep branch".
- *Manifold boundary* (the vertex lies on an open edge; its faces form one fan
  bounded by two boundary edges) — the same schedule, but its outcome depends on
  which reserved spokes are boundary edges, and on most boundary fans the vertex
  is not removed. [`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md)
  §6.7, "Boundary fans", gives the rule.
- *Non-manifold* (some incident edge has radial ≥ 3, or the faces form more than
  one fan) — there is no single well-defined heal, so the dissolve is declined
  (returns failure) rather than guessing. (One common variant accepts only the
  clean manifold-disk case; a more permissive one additionally accepts the
  manifold-boundary case.)

The merged face's loop cycle is the concatenation of the surrounding faces'
boundaries with the dissolved corner removed. It is a new face: each join copies
its per-face data and stored normal from its first face, and
[`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.7, "Helper
donor rule", names the input face whose data reaches the result. A direct
call of the vertex dissolve gets no normals refresh ([`BMESH.md`](BMESH.md)
§11.3), so the merged face keeps that copied normal. An equivalent
implementation must make the same per-case
accept/decline decision and produce a merged face with the same boundary
(equivalence judged per [`MESH_COMPARISON.md`](MESH_COMPARISON.md)).

**Join faces.** See the **composed face join** above — it *is* this operation,
and its shape is not negotiable: identify the region's outer boundary (every
edge used by exactly one face *of the set*), **construct** one fresh face over
that boundary, and then cascade-kill the collected interior edges and buried
verts. A sequence of pairwise JFKE calls is **not** an equivalent
implementation: JFKE consumes both faces on every edge it is applied to, which
is wrong for an interior edge that a face outside the region also uses, and it
re-seats each surviving perimeter edge's radial entry once per step instead of
once in total (§6.5). The merged face inherits `region[0]`'s data.

**Region extrude.** Duplicate the boundary vertices and edges of a selected
face region, re-anchor the selected faces to the duplicates, and build a "wall"
quad (via face/edge creation) across each boundary edge — leaving interior
edges of the selection as wire edges. Built entirely from element creation plus
the loop/radial relinking the Euler operators expose.

The point of these examples is that the Euler operators form a **complete
basis**: no higher-level tool needs to manipulate the cycles directly; it only
sequences Euler-operator calls (plus position/attribute assignment).

---

## 10. Attribute interpolation hooks

Applications attach data to each element domain — positions and normals on
vertices, creases on edges, material indices on faces, and *per-corner* data
(UVs, vertex colours) on loops. When an Euler operator **creates** an element,
that element's attributes must be derived from the elements it came from. The
operators therefore expose interpolation points:

- **SEMV** — nothing is blended. The new vertex copies `tail`'s layers, stored
  normal and flags except selection. The new edge copies the split edge's layers
  and flags except selection. Each new loop copies the layers of the loop it is
  inserted after, and its flags are clear. The mid-level edge split
  ([`BMESH_API.md`](BMESH_API.md) §5) blends the vertex and loops afterwards, and
  gives the new edge the split edge's selection flag as well. Its vertex blend
  writes layers only, so the new vertex keeps the flags and stored normal of the
  end `t` is measured from. That holds at `t >= 1` too, where all its layers come
  from the other end. §10.1 gives the result in a layer that does not interpolate.
- **SFME** — nothing is blended. §8.3's table lists what the new face, edge and
  loops copy, and §8.3.1 covers an adopted edge. The n-point split blends each vertex it
  inserts, and that vertex's loops, from the face before the split (§8.3.2).
- **JVKE / edge collapse** — the surviving vertex keeps its own attributes;
  JVKE blends nothing (§8.5). A caller that wants the survivor blended from the
  two endpoints writes those values itself.
- **Vertex/edge separate** — each duplicate copies its source element's
  attributes verbatim.

A useful convention is a per-attribute *interpolation policy*, keyed on the
attribute's **type** rather than on the operator or on how numeric its values
look. The policy set is small and is **not** a spectrum from "blend" to "copy":
weighted-sum for the continuous float family; float-accumulate-then-round for the
32-bit integer family; disjunction for booleans; and *no interpolation at all* for
the rest, which the blend leaves untouched (so they keep whatever the creation
step put there — the defaults, or the example's value under a create-from-example
mint). [`BMESH.md`](BMESH.md) §10.1.4 enumerates them, and is the normative
statement.

> **Retraction.** This paragraph previously recommended a **nearest-source**
> policy for indices / ids. There is no such policy: an id-like layer either
> blends numerically (the 32-bit integer family) or is not written at all. See the
> retraction in [`BMESH.md`](BMESH.md) §10.1.4.

### 10.1 Edge split: layers that do not interpolate

SEMV (§8.1) copies every layer, whatever its type. An edge split at a factor `t`
(§9) then blends the layers whose type defines an interpolation, and the rest
keep the copy. Only the new vertex at `t >= 1` differs:

| New element | SEMV alone | Split, `t < 1` | Split, `t >= 1` |
|---|---|---|---|
| Vertex | `tail` | `near` | `far` |
| Corner, in each face on the edge | the corner before it | the corner before it | the corner before it |
| Edge | the split edge | the split edge | the split edge |

`near` is the endpoint `t` is measured from, and `far` is the other one.

- **Vertex.** The copy comes from the end the caller names, however close the cut
  lies to the other end. A cut at `t = 0.75` from `A` copies `A`. The same point
  cut at `t = 0.25` from `B` copies `B`. At `t >= 1` the vertex blend copies all
  of `far`'s layers instead of blending
  ([`BMESH.md`](BMESH.md) §10.4.2), so these layers take `far`'s value too.
- **Corner.** The corner before the new one, in its own face's loop order, sits on
  the endpoint where that face's run along the edge starts. A face that runs from
  `near` to `far` copies its corner at `near`, and a face that runs from `far` to
  `near` copies its corner at `far`. The choice depends on neither `t` nor the
  named end, and the rule is the same for any number of faces. Only the vertex
  blend switches to a copy at `t >= 1`. The corner blend does not, so the new
  corner still holds the value of the corner before it.
- **Edge.** The copy covers every layer, including those that interpolate. The
  split edge and every existing corner keep their values.

For example, edge `A–B` has face `F` running from `A` to `B` and face `G` running
from `B` to `A`. A string layer holds the name of each vertex and corner:

```text
 split                       new vertex   F's new corner   G's new corner
 t = 0.25 from A             "A"          "F at A"         "G at B"
 t = 0.25 from B             "B"          "F at A"         "G at B"
 t = 1    from A             "B"          "F at A"         "G at B"
```

Repeated cuts that each start from the vertex just placed carry one value along
the edge. Every new vertex holds the value of the first `near`, and every new
corner of a face holds the value of the corner its run starts from.

The attribute types that never interpolate are the string, the 8-bit integer, the
two-component 16-bit and 32-bit integers, and the 4×4 matrix. Every other
attribute type does ([`BMESH.md`](BMESH.md) §10.1.4), byte colours included, and
so do deform weights ([`BMESH.md`](BMESH.md) §10.4.3). The shape-key origin index
does not interpolate, but creating a vertex resets it
([`BMESH.md`](BMESH.md) §10.3). The new vertex therefore holds the reset value
after SEMV and for `0 < t < 1`. At `t <= 0` and `t >= 1` the copy of the endpoint
overwrites it with that endpoint's index.

The multires displacement layer does not interpolate either, but the table covers
it only for SEMV alone. The split at a factor resamples it afterwards on every
corner of every face on the edge, existing corners included
([`BMESH.md`](BMESH.md) §10.2).

---

## 11. Validation and invariants

A well-formed structure satisfies the following:

1. **Loop ↔ edge invariant.** For every loop `l`, `l.edge` connects `l.vert`
   and `l.loop_links.next.vert`.
2. **Loop cycles are closed and consistent.** Following `loop_links.next` from a
   face's `loop_start` returns to it after exactly `face.len` steps, and
   `next`/`prev` are mutual inverses.
3. **Every loop of a face points back to that face.** `l.face == f` for every
   `l` in `f`'s loop cycle.
4. **Radial cycles are closed.** Following `radial_links.next` from
   `edge.radial_start` returns to it; every loop on the cycle has
   `l.edge == edge`.
5. **Disk cycles are closed and consistent for both endpoints.** For each edge,
   following the per-endpoint disk links returns to the entry edge, and both
   endpoints' `disk_start` (if set) actually lie on a real incident edge.
6. **Edge endpoints are distinct.** No edge has `verts[0] == verts[1]` (§5.1).
7. **No dangling references.** Every `Ref` resolves to a live element; freed
   elements are unreferenced.
8. **Degeneracy policy.** Whether faces with `len < 3` and wire/loose edges are
   permitted is an explicit choice; whichever is chosen, the validator should
   enforce it.

Invariant 6 is not a policy choice. BMesh's whole-mesh validator reports an edge
with equal endpoints as an error, and validating a face-list mesh before
conversion removes such edges, so a converted mesh never contains one. Edge
creation asserts the rule in debug builds only ([`BMESH_API.md`](BMESH_API.md)
§3). Operators that move edge endpoints handle the would-be self-loop before
any cycle surgery, and a port should do the same:

- Weld deletes an edge whose two endpoints map to the same vertex
  ([`operators/WELD_VERTS.md`](operators/WELD_VERTS.md) §5.1).
- Vertex splice does nothing when asked to merge a vertex with itself, and
  requires that no edge already joins the two vertices
  ([`BMESH_API.md`](BMESH_API.md) §5).
- JEKV returns None when both edges at the killed vertex join the same vertex
  pair (§8.2).
- Edge collapse requires that no edge other than the collapsed one joins its
  two endpoints, and leaves that check to the caller (§8.5).

---

## 12. Glossary and references

### Glossary

- **Boundary representation (B-rep)** — a model defined by its bounding
  vertices, edges, and faces and their adjacencies.
- **Manifold / non-manifold** — whether every point has a disk-like
  neighbourhood; non-manifold permits edges with ≠2 faces and pinch points.
- **Disk cycle** — circular list of edges around a vertex.
- **Radial cycle** — circular list of loops (hence faces) around an edge.
- **Loop cycle** — circular list of loops bounding a face.
- **Loop** — one directed corner of a face: the use of one edge by one face at
  one vertex; the shared node of the loop and radial cycles.
- **Use entity** (Weiler) — an explicit record of one entity's participation in
  one adjacency; face-use, loop-use, edge-use, vertex-use.
- **Euler operator** — a primitive, invariant-preserving topology operation;
  they come in inverse pairs.
- **Euler–Poincaré formula** — `V − E + F − R = 2(S − G)`, the invariant every
  well-formed solid satisfies.

### References

- Weiler, K. (1986). *Topological Structures for Geometric Modeling.* Ph.D.
  thesis, Rensselaer Polytechnic Institute.

  (17. Topological Data Structures, Inc. 17.2. A Description of the Radial Edge
  Data Structure and 19. Non-Manifold Operators)

  Unfortunately this thesis, where radial-edge meshes and
  their Euler operators were first described, is no longer easily accessible
  online, but can be found archived by the wayback machine at:
  <http://web.archive.org/web/20240901210222id_/https://www.scorec.rpi.edu/REPORTS/1986-1.pdf>

- Blender Foundation. *BMesh Design.* Blender Developer Documentation — the
  disk/radial/loop cycle model and the `bmesh_kernel_*` operators.
