# BMesh: A Scalable Radial-Edge Mesh Structure

This document describes how Blender's *BMesh* builds on the radial-edge
structure to create a scalable, efficient, and flexible mesh-editing structure.

It assumes the data structure and operators from
[`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) — the four elements
(vertex, edge, loop, face), the three cycles (disk, radial, loop), and the
Euler operators — and does **not** repeat them. Instead it covers the layer
built on top: how elements are stored so the structure scales to very large
meshes, how transient and persistent state is attached to elements, how an
operator system passes data around, and how arbitrary attribute data rides
along through topology edits.

---

## 1. From topology to a working mesh structure

The radial-edge structure tells us *what* a mesh is and *how* to mutate its
topology correctly. A usable editing structure needs more:

- **Storage that scales.** Millions of elements must allocate, free, and
  iterate quickly, with stable references that survive edits.
- **Fast random access.** Algorithms need to index elements, build side
  tables, and look elements up by integer id in constant time.
- **Marking.** Both *persistent* per-element state (selection, hidden, …) and
  *transient* per-element scratch state (an operator's working set) are needed,
  and they must not collide.
- **A way to pass data to and from operations.** Operators must accept and
  return sets of elements and associated data through a uniform interface so
  they compose.
- **Attributes that survive editing.** UVs, colours, weights, creases and
  arbitrary user data must be carried on elements and *interpolated* sensibly
  whenever topology changes create new elements.
- **Derived data, cached.** Normals, tessellation, and index tables are
  expensive to recompute and must be cached and invalidated precisely.

The rest of this document treats each of these as a design problem and
describes the approach a BMesh-compatible implementation takes.

---

## 2. The common element interface

Whatever its domain, every element exposes the same small set of properties, so
that generic code — iterators, selection, flagging, the indexing machinery —
can treat a vertex, edge, loop, or face uniformly. There are four properties:

- **Identity** — which kind of element this is.
- **An index** — a dense integer position for addressing the element from side
  arrays and lookup tables (§5), meaningful only while indices are "clean".
- **Flags** — persistent per-element state such as selection, hidden, smooth,
  and three borrowable general-purpose tags (§6).
- **Attributes** — a handle to the element's custom data (§9).

Given any element, generic code can read its kind, index, flags, and attributes.

```rust
/// The uniform contract every element satisfies, regardless of domain.
trait Element {
    fn kind(&self) -> ElementKind;       // which kind of element
    fn index(&self) -> u32;              // dense index, valid when clean (§5)
    fn flags(&self) -> &ElementFlags;    // persistent flag state (§6)
    fn attributes(&self) -> AttrHandle;  // custom-data handle (§9)
}
```

---

## 3. Data-oriented storage and memory pooling

Topology editing creates and destroys elements constantly: a single subdivision
can multiply element counts; a dissolve can erase thousands. The storage layer
must make per-element allocation and freeing cheap, keep references stable
across those operations, and lay elements out for fast linear iteration.

The approach is **pooled allocation per element type**. Each element kind
(vertex, edge, loop, face) is allocated from its own pool that hands out
fixed-size slots in large contiguous chunks:

- **O(1) allocate and free.** A free list reuses vacated slots; growth appends
  a new chunk rather than reallocating existing storage.
- **Stable references.** Because chunks are never moved, a reference to an
  element stays valid for the element's whole lifetime, even as the mesh grows
  or shrinks around it. This is essential — the three cycles are woven from
  inter-element references that must not be invalidated by unrelated edits.
- **Cache-friendly iteration.** Walking a pool visits elements in
  near-contiguous memory, which dominates the cost of whole-mesh passes on
  large meshes.

A deliberate, important corollary: **adjacency is stored only as the three
cycles, never as per-element neighbour arrays.** The implementation does not
cache "the faces of this vertex" as a list; it walks the disk and radial cycles
to find them on demand. This trades a little traversal cost for two large wins —
substantially lower memory per element, and *no neighbour caches to invalidate*
when topology changes. At scale, the memory and invalidation savings outweigh
the traversal cost, and the cycles are designed to make those traversals cheap.

References between elements may be realised as raw pointers or as
pool-relative handles/indices; both preserve stability. Handles cost an
indirection but make serialization and bounds-checking easier. Either is
compatible as long as references survive unrelated create/free activity.

---

## 4. The editing structure versus the storage mesh

A radial-edge structure is optimised for *changing* topology, not for compact
storage or rendering. Its strengths — pointer/handle-linked cycles, shared
per-element state and an attribute block per element, separate pools per type —
are exactly what make it heavy: a vertex that is two floats of position in a
render buffer might be many times larger here once its shared state, disk entry,
and attribute block are counted, and its neighbours are scattered across pools
rather than packed.

The standard design response is to keep **two representations** and convert
between them:

- An **editing structure** (the live radial-edge mesh): cheap, local topology
  surgery; rich attributes; transient flags; the home of interactive editing
  and modeling operators.
- A **storage / render mesh**: flat arrays of structs (positions, corner
  indices, per-domain attribute arrays) that are compact, cache-optimal, and
  trivial to upload to the GPU, but expensive to edit because any structural
  change reshuffles arrays.

The workflow is: convert the flat mesh *into* the editing structure when
interactive editing or a topology-changing operator runs, mutate freely, then
convert *back* to flat arrays for storage and display. "Scaling to huge meshes"
is partly *this* decision: you pay the editing structure's per-element cost only
for the mesh (or sub-mesh) currently being edited, and keep everything else in
the compact form.

A compatible implementation should define this duality explicitly: a clear
conversion contract in both directions, with a documented mapping of which
attributes live on which domain (notably that per-corner data maps to *loops*
in the editing structure and to per-corner arrays in the flat mesh).

---

## 5. Index tables, lookup tables, and the dirty-bit model

Many algorithms need an integer index per element (to key a side array) or a
direct index-to-element lookup (to iterate in a stable order, or to address
elements from a parallel buffer). Maintaining such indices eagerly would mean
touching every element on every edit, which does not scale. The design instead
**caches indices and reverse-lookup tables and tracks their staleness with
dirty bits**:

- **Index assignment.** On request, the implementation walks each element pool
  and writes a dense `0..n` index onto every element. After this pass the
  indices are *valid*; any subsequent create/free marks them *dirty*.
- **Lookup tables.** On request, the implementation builds an `index -> element`
  array per domain, giving O(1) access by index. These are likewise
  dirty-tracked.
- **Dirty bits.** The mesh keeps a small set of flags — "vertex indices dirty",
  "edge table dirty", and so on — set by any mutation that could invalidate the
  cached data, and cleared by the corresponding rebuild. A query that needs
  valid indices first *ensures* them: rebuild if dirty, otherwise reuse.

This "ensure on demand, invalidate on mutate" pattern is BMesh's defining
performance discipline, and it is not limited to indices — it is the same
mechanism used for normals and tessellation (§11). The general rule:

> Derived data is computed lazily, cached, and invalidated by a dirty bit —
> never eagerly maintained on every edit.

```rust
// Illustrative: ensure dense vertex indices before an index-keyed pass.
fn vertices_ensure_index(mesh: &mut Mesh) {
    if mesh.dirty.contains(Dirty::VERT_INDEX) {
        for (i, v) in mesh.vertices.iter().enumerate() {
            mesh[v].set_index(i as u32);
        }
        mesh.dirty.remove(Dirty::VERT_INDEX);
    }
}
```

A compatible implementation must expose both the *ensure* operations and the guarantee
that ordinary edits mark the relevant data dirty, so callers can rely on indices
and tables being correct after an `ensure` and never silently stale.

---

## 6. Persistent element flags and the selection model

Every element carries a small set of **persistent flag bits** that express
durable per-element state. Persistent flags:

- **selected** — the element is in the user's (or an algorithm's) selection;
- **hidden** — excluded from display and most editing;
- **smooth** — shading hint (on faces/edges); see the note below — this one is
  arguably redundant in a modern design;
- **three general-purpose tags** — a small *fixed* set of exactly three generic
  marker bits that algorithms may borrow for the duration of a pass (for
  example to mark visited or boundary elements without allocating a side set).
  Three is enough for an algorithm to track a couple of independent properties
  at once; they carry no inherent meaning and each caller must clear them before
  relying on them;
- an internal tag reserved for the implementation's own bookkeeping.

These flags persist across operations until something clears them, which makes
them the wrong tool for an operator's private scratch state (see §7) but the
right tool for state the user or higher layers care about.

> **Note — the `smooth` flag is arguably redundant.** Smooth/flat shading and
> edge sharpness are increasingly modelled not as header flags but as ordinary
> per-domain boolean *attributes* (§9) — e.g. a `sharp_edge` flag on the edge
> domain and a `sharp_face` flag on the face domain — from which normals are
> derived. A per-face smooth bit is itself largely redundant with per-edge
> sharpness, since the boundary between smooth and flat regions can be expressed
> entirely by which edges are sharp. A new implementation can reasonably omit
> the `smooth` header flag and represent shading sharpness as attributes
> instead, keeping the persistent header flags limited to selection, hidden, and
> the general-purpose tags.

On top of selection flags sits a **selection model**: a consistent notion of
what is selected across the three element domains (selecting a face implies its
edges and vertices are "in" for many tools, etc.), plus a **selection history**
— an ordered record of recent selections used to identify the "active" element
(the last-selected vertex/edge/face) that many interactive tools key off.

---

## 7. Operator flags (tool flags)

Operators need to mark working sets of elements — "these are the input faces",
"this edge has been visited", "this vertex is on the boundary of the region" —
without disturbing the user's selection or each other. Reusing the persistent
flags for this would corrupt selection and break nesting. The design answer is a
**separate, layered transient flag store**, the *tool flags* (or operator
flags):

- Each element has, in addition to its persistent flags, a small bank of
  transient flag bits organised into **layers**.
- An operator that needs scratch marking **pushes** a fresh layer on entry,
  uses its bits freely, and **pops** it on exit, leaving no trace.
- Multiple layers can be live at once, so an operator that calls another
  operator does not clobber the caller's marks — this is what makes operators
  *compose* safely.
- The transient store is only allocated when operator support is requested for
  a mesh, so meshes used purely for queries pay nothing for it.

The distinction is worth stating sharply because it is easy to get wrong:

| | Persistent flags (§6) | Tool flags (§7) |
|---|---|---|
| Lifetime | Persistent until cleared | Scoped to one operator run |
| Purpose | User/state-visible (selection, hide) | Private algorithm scratch |
| Layering | Single set | Many independent layers |
| Allocated | Always | Only when operators are enabled |

A compatible implementation needs *both* systems and must keep them independent: an
operator must be able to do its marking without reading or writing the user's
selection.

---

## 8. The operator system and slots

To compose, operators must pass elements and data through a *uniform* interface
rather than calling into each other's internals. The mechanism is a system of
typed **slots**.

An operator declares a set of named input and output slots, each with a
**type** — and, for several of the types, a **subtype** that refines what the
slot holds. The full set of slot types is small and fixed.

**Fixed-size values:**

- **bool** — a single flag.
- **int** — an integer; a subtype may mark it as an *enum* (the value selects
  one option from a fixed set) or a *bitflag* (an OR-ed combination of named
  bits), so the value is interpreted meaningfully rather than as a raw number.
- **float** — a scalar.
- **vector** — three floats (a point or direction).
- **matrix** — a 4×4 transform.
- **pointer** — an opaque handle to something *outside* the mesh; a subtype
  records what it refers to (the mesh itself, a scene, an object, a generic
  mesh datablock, or an arbitrary caller-defined struct).

**Dynamically sized collections:**

- **element buffer** — an ordered list of element references; a subtype
  constrains which element kinds it may carry (vertices, edges, faces, or a
  combination) or marks it as holding exactly one element.
- **mapping** — a hash map keyed by element reference; a subtype fixes the
  value stored per key: *nothing* (the map is used purely as a **set** for
  membership tests), an *element* (e.g. old → new), a *float* (e.g. a
  per-element weight), an *int*, a *bool*, or an *internal* opaque blob that the
  operator interprets itself.

The two collection slots are what carry non-trivial topology between operators,
so their data model is worth spelling out:

- An **element buffer** is a contiguous, length-tracked array of element handles
  in a defined order. Order is significant — an operator may depend on it (a
  ring of edges supplied in sequence, say), and an output buffer preserves the
  order in which elements were emitted. Being a flat array, it is cheap to
  allocate, iterate, and pass on; the element-kind subtype lets an operator
  assert "these are all faces" so mixed-kind inputs are rejected up front.
- A **mapping** is keyed on an element's *identity* (its handle), not its index,
  so it stays valid as elements are created and destroyed around it. Its
  defining use is the **old → new element map**: an operator that duplicates,
  splits, or subdivides geometry returns a map from each source element to what
  it became — exactly the wiring a composing operator needs to connect one
  step's results to the next step's inputs. With other value subtypes the same
  structure carries per-element scalars or flags, and with the empty subtype it
  serves as a fast element set.

The caller fills the input slots, runs the operator, and reads the output
slots. The operator communicates *only* through slots — it never reaches into
the caller's state or another operator's. A typical run, in design terms:

1. The caller places the working geometry into an input element-buffer slot.
2. The operator marks that geometry using a freshly pushed tool-flag layer
   (§7), does its topology work via the Euler operators (prior doc), and tags
   the elements it produces.
3. The operator gathers the tagged results into its output slots.
4. The caller reads the outputs — typically element buffers and maps — and
   proceeds, perhaps feeding them into the next operator.

```rust
// Illustrative shape of slot-based invocation (not a real API).
let mut op = Operator::new("split_faces");
op.input_buffer("faces", &selected_faces);
op.input_float("threshold", 0.01);
op.exec(&mut mesh);
let new_faces: Vec<FaceRef> = op.output_buffer("faces.out");
let old_to_new: Map<FaceRef, FaceRef> = op.output_map("face_map.out");
```

Slot-based I/O is precisely what lets higher-level operators be assembled from
lower-level ones: a complex operator runs simpler operators, wiring one's
output slots into the next's input slots. The operators themselves are the
subject of the separate operations document; what matters here is that a
compatible implementation provides this **uniform, decoupled, typed slot interface** as
the substrate, including element-buffer and element-map slot types, since those
are what carry topology between operators.

---

## 9. Custom data layers

Real meshes carry far more than positions: UV coordinates, vertex colours,
deform weights, edge creases, face material indices, and arbitrary user
attributes. The design provides **custom-data layers**, attached per element
domain:

- Each domain (vertex, edge, loop, face) owns a *layer set* — an ordered list
  of named, typed layers (float, 2-/3-/4-vectors, colour, integer, string, and
  so on).
- Layers can be added and removed at runtime; the layer set describes, for its
  domain, the size and offset of each layer within a single per-element
  **attribute block**.
- Each element references one attribute block laid out according to its
  domain's current layer set; reading attribute *foo* means reading at *foo*'s
  offset within that block.

The single most important domain-placement decision is that **per-corner data
lives on loops, not vertices**. A UV seam or a hard colour boundary needs
different values at the same vertex depending on which face you approach it
from; only the loop (one face-corner) can hold that. Vertex-domain data is
shared by every face around the vertex; loop-domain data is per-face-corner.
A compatible implementation must offer all four domains and put per-corner attributes
on loops, or it cannot represent seams faithfully.

```rust
// Illustrative: a domain's layer set and a per-element block.
struct LayerSet {
    layers: Vec<Layer>,  // each: name, type, byte offset, size
    block_size: usize,   // total bytes per element in this domain
}
// each element references a block of `block_size` bytes, laid out per `layers`.
```

---

## 10. Custom data interpolation on topology change

Whenever a topology operation **creates** an element, that element's custom data
must be derived from the elements it came from — otherwise UVs tear, colours
reset, and weights vanish on every edit. This deepens the "interpolation hooks"
sketched in the prior doc into a concrete contract.

Each layer *type* supplies a small set of behaviours:

- **default-initialise** a fresh value;
- **copy** one element's value to another (1:1 duplication);
- **free** any owned storage (e.g. strings);
- **interpolate** a weighted blend of several source values into a destination.

The implementation calls these at element-creation sites in the Euler operators:

- **Split edge, make vert** — the new vertex's data is interpolated from the
  edge's two endpoints by the split parameter; the new edge copies the split
  edge's data; each new loop is interpolated from the two loops it was spliced
  between in the face cycle.
- **Split face, make edge** — the new face copies the source face's data; each
  new loop copies the corresponding corner of the original face; the fresh
  interior edge takes default values.
- **Collapse / merge** — the surviving vertex is typically a blend of the
  merged endpoints.
- **Separate / duplicate** — duplicates copy their source verbatim.
- **Poke (fan-triangulate a face)** — the new centre vertex is the uniform
  average of the face's corner vertices; every spawned triangle copies the
  source face's data; each triangle's two perimeter loops copy the
  corresponding original corner loops, while its centre loop is the uniform
  average of all the original corner loops.

A useful refinement is a per-layer **interpolation policy** — linear blend,
nearest-source, copy-first, or none — chosen to match each attribute's meaning
(linear for continuous floats; nearest or copy-first for indices, ids, and
strings that cannot be averaged). This keeps interpolation correct without the
operator needing to know each layer's semantics.

Two implementations that follow the same per-creation-site interpolation rules
produce **equivalent** attribute results after the same edits — equal up to the
element correspondence and float tolerance used to compare meshes (see
[`MESH_COMPARISON.md`](MESH_COMPARISON.md)), not necessarily bit-for-bit.

---

## 11. Derived and cached data: normals and tessellation

Some data is *computed from* the mesh rather than stored as a primary attribute,
and is expensive enough to be worth caching with the same dirty-bit discipline
as index tables (§5):

- **Normals.** Face normals follow from face geometry; vertex normals are
  weighted blends of surrounding face normals; **loop (split) normals** capture
  per-corner normals where shading is discontinuous (sharp edges, custom
  normals), and need a small per-corner "normal space" to encode a custom
  direction relative to the geometric normal. All are derived and dirty-tracked.
- **Tessellation.** An n-gon face must be broken into triangles for display and
  for many geometric queries. The triangulation (a list of corner triples) is
  derived data, cached, and invalidated when topology or positions change.

The principle is the same as §5: compute on demand, cache, invalidate via a
dirty bit. A compatible implementation should treat normals and tessellation as derived
caches with explicit ensure/invalidate, not as primary state that every edit
must maintain.

---

## 12. Iteration and traversal

The three cycles are the only stored adjacency (§3), so a uniform, efficient
**iteration API** over them is part of the structure's design, not an
afterthought:

- **Local iterators** walk one cycle: the edges around a vertex (disk), the
  loops/faces around an edge (radial), the loops/vertices around a face (loop
  cycle), and convenience walks like "faces around a vertex" composed from them.
- **Mesh-wide iterators** walk an entire element pool.
- The iteration contract must allow safe mutation patterns. One robust
  approach is *snapshot then mutate*: collect the elements of a cycle into a
  small buffer, then perform edits that would otherwise invalidate a live
  cursor. Lending-style iterators (which hold no borrow of the mesh between
  steps) are a clean way to express cycle walks that tolerate interleaved
  mutation.

Above the per-cycle iterators sit **walkers**: stateful traversals of *connected
regions* — flood-filling an island of faces, following an edge loop or ring,
sweeping a vertex fan. Walkers maintain their own frontier/visited state and are
the basis for "select linked", region-grow, and similar tools.

---

## 13. Element lifecycle and validity

Creation and destruction must keep the structure consistent at all times.

- **Creation** allocates from the appropriate pool (§3), initialises the
  element's shared state — identity, flags, index (§2), allocates and
  default-initialises the attribute block (§9), and splices the element into the
  cycles it belongs to.
- **Destruction ("kill") cascades.** Killing an element removes it from every
  cycle it participates in and recursively kills dependents: killing an edge
  kills the loops on its radial cycle and unlinks it from both endpoints' disk
  cycles; killing a vertex kills its incident edges (which in turn kill their
  loops); killing a face kills its loops. The cascade order matters — dependents
  are unlinked before the element they depend on is freed — so no cycle is ever
  left referencing a freed slot.
- **Validity.** An implementation should be able to assert the structural
  invariants from the prior doc (closed and consistent disk/radial/loop cycles,
  the loop↔edge endpoint invariant, face length equal to loop-cycle length) plus
  the structure-level ones: every live reference resolves to a live element,
  index/table caches are either valid or marked dirty, and every element has a
  correctly-sized attribute block for its domain's current layer set.

A subtle design choice lurks in loop creation: a loop holds *both* a reference
to its edge and membership in that edge's radial cycle, and these two pieces of
state can be coupled loosely or tightly. One approach sets a loop's edge
reference when the loop is created but manages radial-cycle membership through
separate attach/detach operations — which permits transient states where a loop
names an edge it is not (yet) linked into, or carries no edge at all. A stricter
approach enforces the invariant that a non-null edge reference *always* implies
radial-cycle membership, so the two never drift except momentarily inside a
single operation mid-relink. Both are workable; the stricter invariant is easier
to validate but demands more care while rewiring cycles.

---

## 14. A compatibility checklist

On top of the elements, cycles, and Euler operators of
[`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md), an implementation that
aims to express the same ideas as BMesh and support the same kinds of operations
should provide:

1. **A uniform element interface** (§2) — type, index, flags, and attribute
   attachment reachable on any element, however stored — for generic handling
   of all four element types.
2. **Pooled, reference-stable, per-type storage** (§3) with adjacency stored
   *only* as the three cycles.
3. **An editing/storage duality** (§4) with a defined conversion contract to and
   from a compact flat mesh.
4. **Lazy index assignment and lookup tables with a dirty-bit model** (§5),
   generalised to all derived data.
5. **Persistent element flags and a selection model** with active-element
   semantics (§6).
6. **A separate, layered transient tool-flag system** that operators push and
   pop (§7), independent of selection.
7. **A typed slot interface for operators** (§8), including element-buffer and
   element-map slots, so operators compose.
8. **Per-domain custom-data layers** (§9) with per-corner data on loops.
9. **Per-layer-type interpolation behaviours invoked at every element-creation
   site** (§10), ideally with per-layer interpolation policies.
10. **Derived data (normals, tessellation) as dirty-tracked caches** (§11).
11. **A uniform cycle-iteration API plus region walkers** (§12).
12. **Cascading kill semantics and validity invariants** (§13).

---

## 15. Glossary and references

### Glossary

- **Element interface** — the uniform set of properties every element exposes
  (kind, index, flags, attributes), independent of how they are stored.
- **Pool** — per-element-type chunked allocator giving O(1) create/free and
  stable references.
- **Editing structure vs. storage mesh** — the cycle-linked structure used for
  editing versus the flat array form used for compact storage and rendering.
- **Dirty bit** — a flag marking cached/derived data (indices, tables, normals,
  tessellation) as stale and due for rebuild on next use.
- **Persistent flag** — a durable per-element state bit (selected, hidden,
  smooth, and three general-purpose tags), as opposed to a transient tool flag.
- **Tool flag (operator flag)** — a transient, layered per-element scratch bit
  used by operators and discarded afterwards.
- **Slot** — a typed input or output parameter of an operator (element buffer,
  element map, scalar, …) through which operators communicate.
- **Custom-data layer** — a named, typed attribute layer on one element domain,
  stored in each element's attribute block.
- **Interpolation policy** — the per-layer rule (linear, nearest, copy-first,
  none) governing how an attribute is blended when new elements are created.
- **Walker** — a stateful traversal of a connected region (island, loop, ring,
  fan), built on top of the per-cycle iterators.

### References

- [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) — the elements, three
  cycles, and Euler operators this document builds on.
- Weiler, K. (1988). *The Radial Edge Structure: A Topological Representation
  for Non-Manifold Geometric Modeling.* In *Geometric Modeling for CAD
  Applications*, North-Holland, pp. 3–36.
- Blender Foundation. *BMesh Design.* Blender Developer Documentation — the
  reference implementation of the design described here.
