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
  of connectivity a vertex holds is a reference to *any one* edge incident to it.
  That edge is the entry point into the vertex's **disk cycle** (the ring of all
  edges meeting at the vertex); every other incident edge is reached by walking
  from it. An isolated vertex (no edges) holds no such reference.
- **Edge** — a connection between exactly two vertices.  An edge stores: its two
  endpoint vertices; *two* pairs of disk links (one pair per endpoint)
  and a reference to *any one* **loop** that uses the edge, which is the entry
  point into the edge's **radial cycle** (the ring of faces sharing the edge).
  A *wire* edge — one used by no face — simply has no radial loop.
- **Face** — an n-gon bounded by a single closed **loop cycle**. A face stores
  *no* vertices or edges of its own; it keeps only a reference to any one of its
  boundary loops plus its number of sides (the loop-cycle length). Its vertices
  and edges are read off that loop cycle, in winding order. (This simplified
  model represents holes with separate faces / bridging edges rather than inner
  boundary loops.)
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

#### Vertices and Disk Cycles — the edges around a vertex

```rust
struct Vertex {
    position: Vec3,
    /// Entry point into the disk cycle: any one incident edge,
    /// or None if the vertex is isolated.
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

#### Edges and Radial Cycles — the loops around an edge

```rust
struct Edge {
    /// The two endpoint vertices, in no particular order.
    verts: [VertexRef; 2],
    /// Per-endpoint disk links: disk_links[i] threads verts[i]'s disk cycle —
    /// these are the per-edge links the disk cycle above walks.
    disk_links: [Links; 2],
    /// Entry point into the radial cycle: any one loop using this edge,
    /// or None for a wire edge (no faces).
    radial_start: Option<LoopRef>,
}
```

A radial cycle is keyed on an **edge** and links together the loops that use it
— exactly one loop for each face attached to the edge. The edge stores an entry
pointer to one such loop; the loops are then chained to one another through
radial `next`/`prev` links.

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

#### Faces and Loop Cycles — the loops around a face

```rust
struct Face {
    /// Entry point into the loop cycle: any one boundary loop.
    loop_start: LoopRef,
    /// Number of sides == loop-cycle length.
    len: u32,
}
```

A loop cycle is keyed on a **face** and links together the loops that bound it,
in winding order. The face stores an entry pointer to one of its loops together
with the cycle length (its number of sides); the loops are chained through loop
`next`/`prev` links.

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
the one invariant that ties them together, and maps the terminology back to
Weiler's.

### 5.1 The core invariant

For every loop reachable from a face's loop cycle:

> `loop.edge` connects `loop.vert` and `loop.loop_links.next.vert`.

That is, a loop spans from its own vertex to the vertex of the next loop in the
face, and its edge is exactly the edge between those two vertices. This single
invariant ties the loop cycle, the vertex references, and the edges together;
most structural bugs manifest as a violation of it.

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

```rust
fn radial_loops(mesh: &Mesh, e: EdgeRef) -> impl Iterator<Item = LoopRef> {
    let start = mesh[e].radial_start;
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
it is *composed* from the disk and radial cycles. Each face touching a vertex
`v` contributes exactly one corner at `v` (the loop of that face whose `vert` is
`v`), and the fan is the set of all such corners.

Most callers only care that the walk visits each incident corner once. But a
family of customdata operators cares about *which corner comes first* — they
park an accumulated value on, or broadcast a raw value from, the **first** loop
the fan yields (see [`POINTMERGE_FACEDATA.md`](operators/POINTMERGE_FACEDATA.md)
§6, whose phase-one accumulator and phase-two non-has-math broadcast both key off
that first corner). For those operators the first loop is **observable**, so an
implementation that wants to match this model must reproduce the same first loop.
This section pins exactly how that first loop is determined, and establishes that
it is **fully reproducible from construction order** — there is no residual
nondeterminism.

#### Composing the fan

The walk threads the disk and radial cycles together:

1. Start at `v`'s disk-entry edge (`v.disk_start`). Walk the disk until the first
   edge that carries a loop (a non-wire edge); call it `e0`.
2. On `e0`, find the loop whose `vert` is `v` — call it the fan's **first loop**.
   Yield it, then walk that edge's radial cycle, yielding the `v`-corner of each
   face on `e0`.
3. When the radial cycle of the current edge is exhausted, advance to the next
   disk edge of `v` that carries a face-corner at `v`, and repeat from its
   radial cycle.

So the fan is "for each incident edge in disk order, for each face on that edge
in radial order, the corner at `v`." The two ordering questions that fix the
*first* corner are therefore: **which edge does the disk walk reach first**, and
**which loop does that edge's radial walk start from**.

#### The disk's first edge — first-inserted wins

The disk-entry pointer `v.disk_start` is set the **first** time any edge is
attached to `v`, and edge *insertion* into a non-empty disk splices the new edge
in just *before* the entry pointer without moving the entry. The consequences,
which together make the disk order reproducible:

- `v.disk_start` stays pinned to the **first edge ever attached** to `v` (until
  that edge is removed — see below), regardless of how many later edges join.
- Walking `next` from `v.disk_start` visits the incident edges in **insertion
  order**: first-attached, second-attached, third-attached, and so on, wrapping
  back to the first.

The disk walk in step 1 therefore reaches edges in insertion order and stops at
the first non-wire one. If `v`'s first-attached edge already carries a face (the
common case — verts usually gain their first edge *as part of* the first face
built on them), `e0` is simply that first edge.

#### The radial's first loop — last-inserted wins (the asymmetry)

The radial cycle uses the *opposite* convention from the disk. Each time a loop
is appended to an edge's radial cycle, the edge's radial-entry pointer (`e.l`,
the radial equivalent of `disk_start`) is **moved to the just-appended loop**.
So:

- `e.radial_start` points at the **most recently attached** face's loop on `e`.
- For a boundary edge (one face) this is trivially that one face's loop.
- For a manifold edge (two faces) it is the **second** face attached to the edge.

This asymmetry — disk keeps the *first*, radial keeps the *last* — is the single
most error-prone detail when aligning an implementation, because it is easy to
assume both cycles share a convention. They do not.

#### Picking the first loop off `e0`

Given `e0` and its radial-entry loop `e0.radial_start`, the fan's first loop is:

- `e0.radial_start` itself, if its `vert` is `v`; otherwise
- `e0.radial_start.loop_links.next` — the *next* loop around `e0`'s face, which
  by the core loop↔edge invariant (§5.1) sits at `e0`'s other endpoint, i.e. at
  `v`.

In words: take the radial-entry loop of `e0` and, if it is anchored at the wrong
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

/// The first loop a loops-of-vert fan yields for `v` — deterministic given
/// the mesh's construction history (disk + radial insertion order).
fn fan_first_loop(mesh: &Mesh, v: VertexRef) -> Option<LoopRef> {
    let start = mesh[v].disk_start?;            // first-attached edge
    let mut e = start;
    loop {
        if let Some(l) = mesh[e].radial_start {  // last-attached face on e
            // Land on the corner at `v`: the radial-entry loop, or one step
            // forward along its face if that loop sits at the far endpoint.
            return Some(if mesh[l].vert == v { l } else { mesh[l].loop_links.next });
        }
        // Skip wire edges; advance in disk insertion order.
        e = disk_next(mesh, e, v);
        if e == start { return None; }           // no incident face: empty fan
    }
}
```

#### Is it reproducible? Yes — fully, from construction order

There is **no residual nondeterminism** in the first-loop choice. It is a pure
function of three construction facts, none of which depend on geometry,
floating-point values, element indices, or allocation addresses:

1. **The order edges were attached to `v`** (fixes `v.disk_start` and the disk
   walk order → which edge is `e0`).
2. **The order faces were attached to `e0`** (fixes `e0.radial_start` → which
   face's loop is the radial entry).
3. **The winding of that face** (fixes whether the radial-entry loop sits at `v`
   or one corner away — the `loop_links.next` step).

All three are settled the moment the mesh is built, by the insertion rules above
(disk: first-inserted is the entry; radial: last-inserted is the entry). An
implementation that records the *same* attachment order — edges attached to each
vertex in the same sequence, faces attached to each edge in the same sequence,
with the same winding — and that uses the same two entry-pointer conventions
will yield the **identical** first loop for every vertex. That is the rule an
order-sensitive operator must align to.

Two practical corollaries for matching a freshly built mesh, where faces are
created one at a time in a known order (the usual case — a face create both
mints any missing perimeter edges and appends its corners):

- **A vertex's `disk_start` is the first edge minted at it**, which is the first
  perimeter edge — in that face's vertex order — of the *first face* built that
  touches the vertex. For a hub vertex shared by many triangles created in
  order, that is the leading edge of the earliest-built triangle at the hub. Call
  this the hub's **disk-entry spoke** `e0`.

The first corner then depends entirely on **how many faces adopt `e0`** — and
this is exactly where an open and a closed fan diverge. The radial entry of `e0`
is its **last** adopter (the radial last-inserted rule, above), so:

- **(a) Open fan / one face per hub edge** (boundary-like spokes, radial length
  1). Each triangle contributes a *distinct* pair of hub edges, so no two
  triangles share a hub edge. Then `e0` is adopted by exactly one face — the
  earliest-built triangle at the hub — and its radial entry is that one face's
  loop. The fan's first corner is the hub corner of the **earliest-built** face,
  its construction-order-first corner.

- **(b) Closed fan / shared spokes** (manifold spokes, radial length 2 — **this
  is the `disk_fan(n)` fixture**). Here face `i = (0, 1+i, 1+(i+1)%n)` is built
  for `i = 0..n`, so every spoke `0–(1+i)` is shared by two adjacent triangles,
  and the **wrap** face `(0, n, 1)` is the *last* triangle built — it adopts the
  disk-entry spoke `0–1` **after** face 0 already did. By the radial last-inserted
  rule, `e0 = 0–1`'s radial entry is therefore the *wrap* face's loop, **not**
  face 0's. So `fan_first_loop` on a closed fan yields the hub corner of the
  **last face to adopt the disk-entry spoke** — the highest-index (wrap) triangle,
  not the earliest-built one.

  Worked through for `disk_fan(8)`: faces 0..7 are built in order; the hub
  vertex's `disk_start` is the spoke `0–1` minted by face 0, so `e0 = 0–1`. Face
  0 adopts `0–1` first, then the wrap face **7** = `(0, 8, 1)` adopts it last, so
  `e0.radial_start` is face 7's loop. The fan's first corner is therefore **face
  7's hub corner**. In the test encoding where a hub corner reads as `100 + face`,
  that is the value **107** — *not* face 0's `100`. An order-sensitive operator
  (such as `pointmerge_facedata`, whose phase-one accumulator and phase-two
  broadcast both key off this first corner) must reproduce **face 7's** hub corner
  for `disk_fan(8)`; reproducing face 0's would be the classic mistake of applying
  the open-fan corollary (a) to a closed fan. This last-adopter-of-the-disk-entry-
  spoke rule is the construction-order contract a loopmesh implementer must
  reproduce for the closed-fan parity row.

The trap to avoid: "a fan of triangles" does **not** by itself imply case (a).
Whether the first corner is the earliest-built face (a) or the last adopter of
the disk-entry spoke (b) is decided by whether the hub spokes are boundary-like
or shared — and `disk_fan(n)` is firmly case (b).

The one event that *changes* a fixed first loop after construction is removing
the entry element itself: removing `v.disk_start` from the disk re-seats the
entry on a surviving incident edge, and removing the radial-entry face from an
edge re-seats `e.l` on a survivor. Both follow deterministic rules too, but an
operator that mutates topology before reading the fan must account for the
re-seat rather than assuming the original construction-order entry still holds.

#### What an implementer must do to align

To reproduce this model's first loop without copying its internals, align the
three construction facts and the two entry-pointer conventions:

- Attach edges to each vertex in the same order, and seat the vertex's
  disk-entry on the **first** edge attached (not the last).
- Attach faces to each edge in the same order, and seat the edge's radial-entry
  on the **last** loop attached (not the first).
- Resolve a vertex's first corner as "the radial entry of the first non-wire
  disk edge, stepped to the corner at the vertex" exactly as above.

Equivalently, if an implementation's own vertex-corner iterator yields a
*different* first corner, it can match this model either by reordering its
construction to match the attachment sequence, or by reproducing the two
entry-pointer conventions and the disk-then-radial composition directly in its
iterator. Either way the target is the same single, construction-determined
corner — the determinism is total, so an exact match is achievable, not merely
approachable.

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
stated precisely. The *position* a new element takes within a cycle is **not**
part of the contract: it is unobservable up to mesh equivalence (see
[`MESH_COMPARISON.md`](MESH_COMPARISON.md)), so a caller should reach a freshly
created element through the operator's return value, never by assuming where it
landed in a `next`/`prev` walk. What *is* observable, and therefore contractual,
is incidence, winding/orientation, and attribute values.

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

1. Let `v_far` be `edge`'s other endpoint. Create `v_new`.
2. Create `e_new` connecting `tail` and `v_new`; insert it into the disk cycles
   of `tail` and `v_new`.
3. Detach `edge` from `tail`'s disk and re-attach it to `v_new`'s disk; rewrite
   `edge.verts` so `edge` now connects `v_far` and `v_new`.
4. For each loop `l` on `edge`'s (pre-split) radial cycle: create a new loop
   `l_new` at `v_new` and splice it into the face's loop cycle immediately
   after `l`. Then assign edges: the loop covering the `v_far` side keeps
   `edge`; the loop covering the `tail` side takes `e_new`. Attach each loop to
   the correct edge's radial cycle. Increment each affected face's `len`.

**Returns / identity.** Returns `(v_new, e_new)`. The input `edge` handle
**survives** — it is the *same* edge, now spanning `v_far`–`v_new`; `e_new` is
the freshly created edge spanning `v_new`–`tail`. The endpoint handles `tail`
and `v_far` are unchanged. Every face that used `edge` keeps the same face
handle and gains exactly one corner at `v_new`; any loop a caller held on `edge`
remains a valid loop (now carrying `edge` or `e_new` according to the side
rule). Radial count is preserved on both `edge` and `e_new`.

**Inverse.** Join Edge, Kill Vert (§8.2), applied to `v_new`.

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

*Split Edge, Make Vert (SEMV): a new vertex `M` splits an edge in two, and each
incident face gains a corner at `M`.*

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
contains **exactly two** edges; and merging would not create a duplicate edge
(the surviving edge must not already connect the two outer endpoints).

**Postcondition / invariant.** `−1 V, −1 E`. Faces using the removed edge lose
one corner each; the result is the topology before the corresponding SEMV.

**Surgery.**

1. Identify the other edge `e_old` at `v_kill` and the outer endpoints
   `v_target` (across `e_kill`) and `v_old` (across `e_old`).
2. Re-point `e_old`'s `v_kill` endpoint to `v_target` and move it into
   `v_target`'s disk cycle.
3. For each loop on `e_kill`'s radial cycle: redirect any neighbour loop that
   referenced `v_kill` to `v_target`, splice the loop out of its face cycle,
   decrement the face `len`, and free the loop.
4. Free `e_kill` and `v_kill`.

**Inverse.** Split Edge, Make Vert (§8.1).

### 8.3 Split Face, Make Edge (SFME)

**Purpose.** Divide one face into two by drawing a new edge between two of its
vertices. This is the operator that adds a face.

```rust
/// Splits `face` along a new edge connecting the vertices of loops `l_a` and
/// `l_b` (both must belong to `face`). Returns (new_face, new_edge).
fn split_face_make_edge(mesh: &mut Mesh, face: FaceRef, l_a: LoopRef, l_b: LoopRef)
    -> (FaceRef, EdgeRef);
```

**Preconditions.** `l_a` and `l_b` are distinct loops of `face`, sitting at
distinct vertices.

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

**Returns / identity.** Returns `(new_face, new_edge)`. The input `face` handle
**survives** as one half — the side carrying the boundary from `l_a` to `l_b`;
`new_face` (= `f2`) is the other half. `new_edge` connects `v_a`–`v_b` and has a
radial cycle of length 2: loop `l1` belongs to the surviving `face`, loop `l2`
belongs to `new_face`. BMesh additionally returns a loop out-parameter (`r_l`),
which is `new_edge`'s loop on the **new** face (`l2`); a caller wanting the loop
on the surviving side takes `l2.radial_next`. Both halves keep the original
face's **winding orientation** (the two new loops traverse `new_edge` in
opposite directions), so face normals stay consistent — which is observable and
therefore part of the contract.

**Inverse.** Join Face, Kill Edge (§8.4).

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

*Split Face, Make Edge (SFME): a new diagonal edge divides one face into two;
its two new loops form a radial pair.*

#### 8.3.1 The edge-reuse variant

Step 1 above creates a *fresh* edge between `v_a` and `v_b`. That is the
default and the only behaviour most callers want, because the precondition
"`l_a` and `l_b` are distinct loops of one face, not already adjacent" implies
there is no perimeter edge between them. There is, however, a rarer
configuration the same precondition permits: `v_a` and `v_b` may already be
joined by an *interior* edge that does not lie on `face`'s loop cycle — for
instance a wire edge (radial length 0) left behind by an earlier operation, or
a diagonal belonging to some other face entirely. A naive split would then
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
) -> (FaceRef, EdgeRef);
```

When `reuse_existing_edge` is set, step 1 first looks up whether an edge
between `v_a` and `v_b` already exists. If one does, that edge is **adopted**
as the splitting edge (the two new loops are spliced onto its radial cycle)
instead of a fresh edge being created; if none exists, the behaviour is
identical to the default. The reuse path is what keeps the operation from
manufacturing parallel duplicate edges.

Reuse has a second-order consequence the caller must be ready for. Adopting a
pre-existing edge can produce a **duplicate face** — a sub-face whose corner
set coincides with a face already present in the mesh (the same outcome the
triangulate operator can reach by its own edge-reuse route; see
[`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md) §9.4). SFME
itself does **not** detect or remove such duplicates — that is left to the
caller, which inspects the resulting sub-faces after the split and kills any
that duplicate an existing face. The default (non-reuse) path can never create
a duplicate face, so a caller that never sets the flag never needs the
cleanup.

This variant is still a single SFME call — no second Euler operator is
involved. The reuse flag changes only *which* edge the split is built around
(a fresh one versus an adopted one); the loop-cycle surgery, the `+1 F` delta,
and the winding contract are exactly as in §8.3. The edge delta is `+1 E` on
the fresh path and `0 E` on the reuse path, since an existing edge is adopted
rather than created.

### 8.4 Join Face, Kill Edge (JFKE)

**Purpose.** The inverse of SFME. Merge two faces that share an edge into one,
removing the shared edge.

```rust
/// Merges faces `f1` and `f2`, which share `edge`, into `f1`. Removes `edge`.
/// Returns the surviving face, or None if a precondition fails.
fn join_face_kill_edge(mesh: &mut Mesh, f1: FaceRef, f2: FaceRef, edge: EdgeRef)
    -> Option<FaceRef>;
```

**Preconditions.** `f1 != f2`; `edge`'s radial cycle has length exactly 2,
holding one loop from each face; the two loops have opposite winding (so the
faces lie on opposite sides of the edge); and the merge would not produce an
internal duplicate vertex.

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
side count minus the two removed corners.

**Inverse.** Split Face, Make Edge (§8.3).

### 8.5 Join Vert, Kill Edge (JVKE) — edge collapse

**Purpose.** Collapse an edge by merging one endpoint onto the other. Unlike
JEKV, this works for a vertex of any degree, and it may leave **degenerate**
faces (fewer than three sides) that the caller is expected to clean up.

```rust
/// Collapses `e_kill` by merging `v_kill` onto the edge's other endpoint.
/// Returns the surviving vertex.
fn join_vert_kill_edge(mesh: &mut Mesh, e_kill: EdgeRef, v_kill: VertexRef)
    -> Option<VertexRef>;
```

**Preconditions.** `v_kill` is an endpoint of `e_kill`.

**Postcondition / invariant.** `−1 V, −1 E` for the collapsed edge itself.
Every face that used `e_kill` loses one corner; faces may become degenerate.
All edges and loops that referenced `v_kill` now reference `v_target`.

**Surgery.**

1. Let `v_target` be the other endpoint. For each loop on `e_kill`'s radial
   cycle: redirect the neighbouring loop's vertex from `v_kill` to `v_target`,
   splice the loop out of its face cycle, decrement `len`, and free the loop.
2. Free `e_kill`.
3. For every remaining edge incident to `v_kill`, re-point its `v_kill`
   endpoint to `v_target`, updating both the disk cycles and the vertex
   references on any loops along that edge.
4. Free `v_kill`.

**Inverse.** No single inverse; collapse is generally lossy. (Its conceptual
opposite is a vertex split followed by edge creation.)

**Operator contract.** The kernel only removes `e_kill` and re-points
`v_kill`'s connectivity; it does **not** by itself tidy up faces left with
fewer than three sides. The mid-level wrappers add policy on top, and that
policy changes the resulting mesh, so an A/B-equivalent implementation must
match it:

- *Degenerate-face cleanup* — with the cleanup flag set, any face left with
  fewer than three distinct corners (two collinear sides, or a doubled corner)
  is removed after the collapse.
- *Duplicate-face cleanup* — a face that, after the merge, has become identical
  to an existing face (same loop set) is removed.
- *Surviving-vertex attributes* — by convention the survivor blends the two
  endpoints. The plain collapse keeps `v_target`'s values; the "collapse faces"
  form takes an explicit factor `fac` and interpolates the survivor's position
  and attributes between the endpoints by it.

```text
 before: collapse edge M–B          after: B merged onto M
         (merge B onto M)

         T                                 T
        / \                               /
       /   \                             /      faces (M,B,T) and (M,B,U)
      M ===== B                          M      each lose their M–B side and
       \   /                             \      become degenerate (2-sided);
        \ /                               \     the caller cleans them up.
         U                                 U
```

*Join Vert, Kill Edge (JVKE): collapsing edge `M`–`B` merges `B` onto `M`;
adjacent faces each lose a side.*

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
in the opposite direction; each loop's `vert` stays fixed but its `edge` is
reassigned to the edge that previously belonged to the *preceding* loop, so the
core loop↔edge invariant continues to hold under the reversed winding.

**Surgery.**

1. Snapshot the loops of the face and each loop's current edge.
2. Detach every loop from its edge's radial cycle.
3. Re-attach each loop to the edge that previously belonged to the loop before
   it in the original order.
4. Swap each loop's `loop_links.next` and `loop_links.prev`.

**Inverse.** Itself (reversing twice restores the original).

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
[`MESH_COMPARISON.md`](MESH_COMPARISON.md)), and the *identity* choices below —
which loop is moved, which fan keeps the original vertex — are free to differ
between implementations without changing the result up to isomorphism.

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
identity.

**Surgery.**

1. Create `e_new` with the same two endpoint vertices as `edge` (intentionally
   coincident — no deduplication); splice `e_new` into both endpoints' disk
   cycles.
2. Splice `l_sep` out of `edge`'s radial cycle (its radial shrinks by one).
3. Set `l_sep.edge = e_new`, and make `e_new`'s radial cycle the single loop
   `l_sep` (its radial `next`/`prev` reference itself).
4. Copy `edge`'s attributes onto `e_new`.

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

**Surgery.**

1. For each loop `l` on `e_src`'s radial cycle: set `l.edge = e_dst` and splice
   `l` into `e_dst`'s radial cycle.
2. Remove `e_src` from both endpoints' disk cycles.
3. Free `e_src`.

**Inverse.** Edge separate (separating any one of the spliced loops back out).

#### Vertex separate

**Purpose.** Split a vertex whose incident faces form more than one connected
fan into one vertex per fan, so each result is locally manifold — pulling apart
a pinch point where otherwise-disjoint surface pieces meet at a single vertex.

```rust
/// Splits `v` into one vertex per connected face-fan in its disk. Returns the
/// resulting vertices (the input vertex first, then one per extra fan).
fn vertex_separate(mesh: &mut Mesh, v: VertexRef) -> Vec<VertexRef>;
```

**Preconditions.** None. A vertex that already forms a single fan is returned
unchanged as a one-element list.

**Postcondition / invariant.** `+k V`, where the disk holds `k + 1` fans. Each
resulting vertex carries exactly one fan; the position and attributes of `v`
are copied to every new vertex.

**Surgery.**

1. **Partition the disk into fans.** Each face incident to `v` meets it along
   exactly two edges; the loop of that face at `v` names one of them
   (`loop.edge`) and the loop before it in the face cycle names the other.
   Treat that as an adjacency between the two edges, and take the connected
   components of this relation over `v`'s disk: each component is a *fan*. A
   manifold umbrella is one fan; a pinch is two or more. A wire edge at `v`
   (used by no face) forms its own singleton group.
2. Keep the first fan on `v` (the choice of which fan stays is arbitrary and
   does not affect the result up to isomorphism).
3. For every other fan, create `v_new` at `v`'s position with `v`'s attributes,
   then: for each edge in the fan, move its `v` endpoint to `v_new` (remove from
   `v`'s disk, splice into `v_new`'s disk); and for each loop of the fan sitting
   at `v`, set `loop.vert = v_new`.

**Inverse.** Vertex splice merges the vertices back together.

#### Unglue region, make vert

**Purpose.** Peel a single face corner away from the fan around its vertex onto
its own new vertex. Composed from edge separate plus vertex separate.

```rust
/// Peels the corner `l_sep` onto a new vertex; returns that vertex.
fn unglue_region_make_vert(mesh: &mut Mesh, l_sep: LoopRef) -> VertexRef;
```

**Preconditions.** `l_sep` is the corner (loop) to peel; it sits at
`l_sep.vert`.

**Postcondition / invariant.** The corner `l_sep` ends up on a fresh vertex,
disconnected at that vertex from the rest of the original fan.

**Surgery.**

1. For each of `l_sep`'s face's two edges at `l_sep.vert` (the loop's own edge
   and the edge entering the corner) that is shared (radial ≥ 2), edge-separate
   `l_sep`'s face's loop off it, so the corner is bounded by its own,
   single-face, edges.
2. Vertex-separate `l_sep.vert`. The corner is now a standalone one-face fan, so
   it lands on a new vertex.
3. Return that new vertex.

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
    // (attribute interpolation hooks fire here — see Section 10)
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

**Edge rotate.** Replace a manifold edge's diagonal by joining its two faces and
re-splitting along the other diagonal — JFKE then SFME.

```rust
fn edge_rotate(mesh: &mut Mesh, e: EdgeRef) -> Option<EdgeRef> {
    let [l_a, l_b] = two_radial_loops(mesh, e)?;          // requires radial count == 2
    let (f_a, f_b) = (mesh[l_a].face, mesh[l_b].face);
    let (a, b) = opposite_corners(mesh, e, f_a, f_b);     // the new diagonal's endpoints
    let merged = join_face_kill_edge(mesh, f_a, f_b, e)?;
    let (la, lb) = (loop_at_vert(mesh, merged, a), loop_at_vert(mesh, merged, b));
    let (_new_face, new_edge) = split_face_make_edge(mesh, merged, la, lb);
    Some(new_edge)
}
```

*Direction and guards.* Which opposite corners `(a, b)` are chosen is set by a
direction flag (`ccw`): one choice steps *forward* around each face from the
shared edge, the other steps backward. The two choices rotate the diagonal
opposite ways and connect **different** vertex pairs, so the flag is part of the
operator's identity — the wrong choice yields a different (though valid) mesh.
Before committing, guards reject the rotation (returning `None`, a no-op) when:
the edge is not 2-manifold; the new diagonal would duplicate an edge that
already joins the chosen corners (a double edge); or — for interactive use —
the rotation would be "degenerate" (a resulting face folds to zero area) or
fails a "beauty" heuristic.

**Dissolve a vertex.** Remove a vertex and heal the hole, by case on its disk:

- *Isolated / wire-only* — delete the vertex (and any wire edges, per policy).
- *Degree 2* — merge its two edges into one with JEKV (§8.2); incident faces
  each lose a corner.
- *Manifold interior* (every incident edge has radial 2, all faces in one fan) —
  join the surrounding faces pairwise with JFKE until a single face encloses the
  vertex, leaving it at degree 2, then remove it with JEKV. The result is one
  face spanning the former fan with the vertex's corner gone.
- *Manifold boundary* (the vertex lies on an open edge; its faces form one fan
  bounded by two boundary edges) — join the interior face pairs as above; the
  vertex ends at degree 2 on the boundary and is removed with JEKV, leaving the
  boundary edge spanning the gap.
- *Non-manifold* (some incident edge has radial ≥ 3, or the faces form more than
  one fan) — there is no single well-defined heal, so the dissolve is declined
  (returns failure) rather than guessing. (One common variant accepts only the
  clean manifold-disk case; a more permissive one additionally accepts the
  manifold-boundary case.)

The merged face's loop cycle is the concatenation of the surrounding faces'
boundaries with the dissolved corner removed, and it keeps the surviving face's
attributes. An equivalent implementation must make the same per-case
accept/decline decision and produce a merged face with the same boundary
(equivalence judged per [`MESH_COMPARISON.md`](MESH_COMPARISON.md)).

**Join faces.** Merge a connected set of faces that share edges into one. The
robust method is a single **boundary walk**: identify the set's outer
boundary (every edge used by exactly one face *of the set*), then walk that
boundary in order to assemble the merged face's loop cycle, removing each
interior shared edge with JFKE as you go. A naive sequence of pairwise JFKE
calls works only when the union is simply connected and each step shares exactly
one edge with the accumulating face; the boundary-walk form also handles unions
that are multiply connected or whose pairwise joins would transiently share more
than one edge. The merged face inherits the seed face's data; interior edges and
their loops are freed.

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

- **SEMV** — the new vertex interpolates from the two endpoints of the split
  edge (typically linearly by the split parameter); the new edge copies the
  split edge's attributes; each new loop interpolates from the two loops it was
  inserted between in the face cycle.
- **SFME** — the new face copies the source face's attributes; the new edge is
  a fresh interior edge (no source to inherit from); each new loop copies from
  the corresponding corner of the original face.
- **JVKE / edge collapse** — the surviving vertex is typically blended from the
  two merged endpoints.
- **Vertex/edge separate** — each duplicate copies its source element's
  attributes verbatim.

A useful convention is a per-attribute *interpolation policy* (e.g. linear
blend, nearest-source, copy-first, or no-interpolation), chosen to match the
attribute's meaning (linear for continuous floats, nearest for indices/ids).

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
6. **No dangling references.** Every `Ref` resolves to a live element; freed
   elements are unreferenced.
7. **Degeneracy policy.** Whether faces with `len < 3` and wire/loose edges are
   permitted is an explicit choice; whichever is chosen, the validator should
   enforce it.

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
