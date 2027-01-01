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
  and two borrowable general-purpose tags (§6).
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

**Storage order.** A mesh-wide walk over one element kind visits its pool's
chunks in the order they were added and, inside a chunk, the slots in address
order, skipping free slots. That is the "storage order" operators observe when
they iterate every vertex, edge or face. A new element takes the most recently
freed slot that is still free: the free list is last-in, first-out. When no freed
slot is left, it takes the first slot never used, in the order of the walk: a chunk is used up
before the next one is started. When every slot of every chunk has been used, the pool appends a
chunk and hands out its slots in address order.
So on a mesh with no deletions, new elements come after every existing one in
creation order, while a mesh with earlier deletions refills the vacated slots
newest-freed first. One case breaks the last-in rule: a pool that is emptied while it
has more than one chunk is reset.

**Chunk capacity.** Every chunk of a pool holds the same number of elements. The
number depends on the kind and on whether the mesh has tool flags (§7). On a 64-bit build it is:

| Kind | With tool flags | Without |
|---|---|---|
| Vertex | 584 | 682 |
| Edge | 1638 | 1820 |
| Loop | 3640 | 3640 |
| Face | 584 | 682 |

The numbers with tool flags were measured on BMesh. Those without come from
reading its code and have not been measured.

**Starting chunks.** A mesh can be made with a count for each kind: the number of elements to make
room for. BMesh passes the counts when it copies a mesh or builds one from mesh data. It also
remakes the vertex, edge and face pools with the current counts when tool flags are switched on or
off. The counts reserve chunks and are not a limit. The number of chunks comes from a nominal chunk
size. It is smaller than the capacity, and is the same with and without tool flags:

| Kind | Nominal size |
|---|---|
| Vertex | 512 |
| Edge | 1024 |
| Loop | 2048 |
| Face | 512 |

For a count of `n`, the pool starts with:

| Count | Chunks | Example for edges |
|---|---|---|
| `n = 0` | none | 0 gives none |
| `1 ≤ n ≤ nominal` | 1 | 1024 gives 1 chunk |
| `n > nominal` | `⌊n / nominal⌋ + 1` | 1025 and 2047 give 2 chunks, 2048 gives 3 |

Divide by the nominal size, not by the capacity. Room for 2048 edges is 3 chunks with 4914 slots,
although 2 chunks would hold them. Each kind uses its own count. A mesh made empty, with no counts
given, starts with one chunk of each kind, as if the counts were the nominal sizes.

A pool that starts with no chunk adds one for its first element. From then on it behaves like a
pool that started with one.

**Pool reset.** Each time an element is freed, its pool is reset if both of these hold:

- No element of that kind is left.
- The pool has more than one chunk.

A reset drops every chunk but the first and forgets the order in which slots were freed. The
next elements take the slots of the first chunk from the first to the last. When the
first chunk is full, the pool appends another and hands out its slots in order, as the pool of a
mesh made empty does. If only the first condition holds, nothing changes and the
slot freed last is still the first to be reused.

A chunk is appended only when a new element finds no free slot, and freeing elements drops chunks
only through a reset. A pool therefore has more than one chunk in two cases:

- It started with more than one and has not been reset since. It is reset when it is emptied, even
  if it never held more than a few elements.
- Since it was made or last reset, it has held more elements at one time than one chunk holds. It
  is reset when it is emptied, however few elements it held just before.

Any other pool is not reset. After a reset, a pool must grow past one chunk before it can be reset
again.

Clearing the whole mesh is different. It replaces every pool with a new one of one chunk, whatever
the old pool held and whatever counts the mesh was made with, so slots are handed out from the
first up.

The four pools are independent. In a mesh made empty, freeing 585 quads one by one resets the face
pool, but not the loop pool, which held 2340 loops in one chunk. Vertices and edges that stay keep
their slots.
An operation that creates its new elements before it frees the old ones never empties the pool,
so the order of its creations and frees matters.

With slots numbered from 0, chunk after chunk, a pool behaves like this:

```rust
struct Pool {
    capacity: usize,    // slots in one chunk
    room: usize,        // slots in all chunks
    never_used: usize,  // the lowest slot not used since the pool was made or last reset; starts at 0
    freed: Vec<usize>,  // the slot freed last is at the end
    live: usize,
}

// `count` is the number of elements to make room for, or `nominal` in a mesh made empty.
fn new_pool(capacity: usize, nominal: usize, count: usize) -> Pool {
    let chunks = match count {
        0 => 0,
        n if n <= nominal => 1,
        n => n / nominal + 1,
    };
    Pool { capacity, room: chunks * capacity, never_used: 0, freed: vec![], live: 0 }
}

fn take_slot(pool: &mut Pool) -> usize {
    pool.live += 1;
    if let Some(slot) = pool.freed.pop() {
        return slot;
    }
    if pool.never_used == pool.room {
        pool.room += pool.capacity;
    }
    pool.never_used += 1;
    pool.never_used - 1
}

fn free_slot(pool: &mut Pool, slot: usize) {
    pool.live -= 1;
    pool.freed.push(slot);
    if pool.live == 0 && pool.room > pool.capacity {
        pool.freed.clear();
        pool.never_used = 0;
        pool.room = pool.capacity;
    }
}
```

Example: a mesh with tool flags was made empty and given only vertices, which are then freed
from slot 0 up. If 584 were made, the pool has one chunk, and new vertices take slots 583, 582,
581 and so on. If 585 were made, the last free resets the pool, and new vertices take slots 0, 1,
2 and so on. In a mesh made with room for 513 vertices, 10 vertices are enough: once they are
freed, new vertices take slots 0, 1, 2 and so on.

**Elements made during a walk.** A walk reads the pool as it goes. It comes to an element
made after it started only if the element's slot is still ahead:

- A slot behind the current one, free until then, is not visited.
- A free slot ahead is visited in its place, before elements that were there already and are
  stored after it. It does not matter which of two new elements was made first.
- A new chunk is visited too, with one exception. When the walk takes the last slot of a
  chunk, it moves on to the next chunk, or ends if there is none, before the caller handles
  the element in that slot. If handling that element adds the first further chunk, the walk
  has already ended. A chunk that the pool started with is there from the beginning, so the walk
  moves on into it even if all its slots are still free.

These rules are for a walk that looks for the next element after handling the current one. A
walk that may delete the current element looks first. It misses an element made between the
current one and the next, and every element made while it handles the last. If the next element
is in the last slot of the last chunk, it also misses a chunk added while it handles the
current one.

The exception depends on where chunks end. In a mesh with tool flags, a chunk of the edge pool
holds 1638 edges, so the last slots of its chunks are 1637, 3275 and so on, counting from 0. The
number of chunks decides at which of them a walk can end. With 1638 edges in a mesh made empty, or
made with room for at most 1024 edges, that is slot 1637. With room for 1025 edges the last slot is
3275, and the same edges in the same slots can give another result.
[`operators/WELD_VERTS.md`](operators/WELD_VERTS.md) §5.1.1 shows a walk that depends on all
three rules.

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
- **seam** — on edges, marks a UV-unwrap seam. Kernel code ignores it; only
  operators that delimit on seams or carry them onto new edges read it;
- **smooth** — shading hint (on faces/edges); see the note below — this one is
  arguably redundant in a modern design;
- **two general-purpose tags** — a small *fixed* set of exactly two generic
  marker bits that algorithms may borrow for the duration of a pass (for
  example to mark visited or boundary elements without allocating a side set).
  Two is enough for an algorithm to track a couple of independent properties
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
edges and vertices are "in" for many tools, etc.), plus two records for an editor:
the **selection history**, an ordered list of recent selections whose last entry is
the active element, and the **active face**, stored on its own. Operators keep both
up to date and never read them to decide a result ([`BMESH_API.md`](BMESH_API.md) §9).

**The selection flush.** Many operators end by recomputing selection from the mesh's
select mode. Only an outermost run does it. An operator run inside another one does
not.

- **Vertex mode.** An edge is selected if it is not hidden and both its vertices are
  selected, and deselected otherwise. Faces then follow as in edge mode.
- **Edge mode.** A face is selected if it is not hidden and all its edges are
  selected, and deselected otherwise.
- **Face mode.** Nothing changes.

Several modes can be on at once. Only one of the rules then applies: vertex mode's if
it is on, otherwise edge mode's if that is on.

The flush covers the whole mesh, so it can select or deselect an element the operator
never touched. In vertex mode it deselects every hidden edge and face, and in edge
mode every hidden face.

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
- Multiple layers can be live at once. A nested operator marks on its own layer
  and does not write to the caller's.
- A mark goes when its element goes. A nested operator that rebuilds a face also
  clears the caller's marks on that face, although the face keeps its handle. A
  caller that collects its output from marks after a weld therefore misses the
  rebuilt faces
  ([`operators/WELD_VERTS.md`](operators/WELD_VERTS.md) §5.3.1).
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

- **Split edge, make vert** — the new vertex, edge and loops copy an existing
  element. A split at a factor then interpolates the new vertex from the edge's
  two endpoints, and each new loop from the two loops it was spliced between in
  the face cycle. A layer whose type does not interpolate keeps the copy, and
  [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §10.1 says which element
  it copies. At the ends of the factor's range the vertex is copied, not blended:
  at `t <= 0` it takes every layer of the endpoint `t` is measured from, and at
  `t >= 1` every layer of the other endpoint, layers with no interpolation
  included (§10.4.2). Its position, stored normal and flags are not part of that
  copy. The loops have no such copy: they are blended at every factor.
- **Split face, make edge** — the new face copies the source face's data; each
  new loop copies the corresponding corner of the original face; the fresh
  interior edge takes default values.
- **Collapse / merge** — the edge collapse and the merge operators (weld, remove
  doubles, point merge, collapse) keep the surviving vertex's data unchanged and
  blend no vertex data. The bridge-loops merge and the decimate tool's own edge
  collapse do blend the survivor (§10.4.5).
- **Separate / duplicate** — duplicates copy their source verbatim.
- **Poke (fan-triangulate a face)** — the new centre vertex and the spawned
  triangles' centre loops are resampled from the face's corners at the centre
  point by the polygon-interior resample of §10.1, whatever the centre mode
  (the weights are uniform only on some faces; see
  [`operators/POKE.md`](operators/POKE.md) §6.1); every
  spawned triangle copies the source face's data; each triangle's two perimeter
  loops copy the corresponding original corner loops.

A useful refinement is a per-layer **interpolation policy**, keyed on the layer's
**type**, so that interpolation stays correct without the operator needing to know
each layer's semantics. The policy set is enumerated normatively in §10.1.4 and is
smaller and less intuitive than it looks: weighted sum for the float family;
float-accumulate-then-round for the 32-bit integer family; disjunction for
booleans; and *no interpolation at all* for the rest (strings, narrow/vector
integer types, opaque ids), which the blend simply leaves untouched. There is
**no** nearest-source policy — see §10.1.4's retraction before reaching for one.
The variable-length deform-weight layer has a rule of its own, given in §10.4.3.

Two implementations that follow the same per-creation-site interpolation rules
produce **equivalent** attribute results after the same edits — equal up to the
element correspondence and float tolerance used to compare meshes (see
[`MESH_COMPARISON.md`](MESH_COMPARISON.md)), not necessarily bit-for-bit.

### 10.1 Resampling attributes at a point inside a face polygon

Several operators need a *spatial* resample rather than a fixed-arity blend:
given a source face with attributes stored at its corners, compute the
attribute value at an arbitrary query point that lies in (or near) the face's
polygon. This is the primitive behind:

- **inset's `use_interpolate` rebake** ([`operators/INSET.md`](operators/INSET.md)
  §7), where each *moved* corner of a tagged face is resampled from the face's
  *original* corner attributes;
- **poke's centre-vertex and apex-loop interpolation**
  ([`operators/POKE.md`](operators/POKE.md) §6.1), where the new centre point is
  resampled from the face's corners;
- **bevel's corners** ([`operators/bevel/05-02-customdata.md`](operators/bevel/05-02-customdata.md)
  §5.2.1), each resampled from an original face;
- **offset_edgeloops' rails**
  ([`operators/OFFSET_EDGELOOPS.md`](operators/OFFSET_EDGELOOPS.md) §7), where each
  vertex put into a face split is resampled from the face before the split;
- any other "blend a face's per-corner data at an interior position" site.

All of these reduce to one shared routine: turn the query point into a vector
of **per-corner weights** over the source polygon, then blend each attribute
layer by those weights using its per-layer policy (above). The weight vector is
independent of the attribute being blended, so it is computed once per query
point and reused across all layers and across both the per-loop and per-vertex
domains. The remainder of this section pins the weight algorithm exactly,
because the choice is load-bearing for lane-for-lane parity: a quad or n-gon
interior point gives *non-uniform* weights, and triangle-fan barycentric,
bilinear, and mean-value schemes all disagree on those weights.

#### 10.1.1 The plane projection

The polygon and the query point are first flattened to 2D. The face is turned, not
sheared: its normal becomes the third axis of an orthonormal frame, and the 2D
coordinates of a point are its dot products with the other two axes.

```rust
// The two in-plane axes for `normal`, which is used as given: it is not
// normalised here.
fn face_frame(normal: Vec3) -> [Vec3; 2] {
    let Vec3 { x, y, z } = normal;
    let level_squared = x * x + y * y;
    if level_squared > f32::EPSILON {
        let scale = 1.0 / level_squared.sqrt();
        let (c, s) = (x * scale, y * scale);
        [vec3(s, -c, 0.0), vec3(z * c, z * s, -(x * c + y * s))]
    } else {
        // `normal` is within about 3.5e-4 radians of the z axis, or is zero.
        let first = if z < 0.0 { -1.0 } else { 1.0 };
        [vec3(first, 0.0, 0.0), vec3(0.0, 1.0, 0.0)]
    }
}

fn project(frame: [Vec3; 2], p: Vec3) -> Vec2 {
    vec2(frame[0].dot(p), frame[1].dot(p))
}
```

Every source corner and the query point go through the same frame. These steps give
BMesh's bits under the conditions of §11.1: `f32`, no fused operations, and `dot`
summed in the order `x`, `y`, `z`.

**The frame affects the weights.** In exact arithmetic, mean-value weights do not
change when the polygon and the query point are turned, mirrored, moved or scaled
evenly together. They can change when the polygon is sheared or foreshortened, unless
it is a triangle that keeps some area. Dropping a coordinate axis instead of using
`face_frame` foreshortens every tilted face and gives other weights.

Turning the frame in its plane changes only rounding, and that can change a tie in an
integer layer. Negating a unit normal negates the first axis and keeps the second.
Every raw weight then changes sign. Dividing by the total cancels that, so the
normalised weights are the same numbers. When the raw total is exactly 0 (§10.1.2) the
weights are not divided and reach the blend with the other sign, so keep the signs of
the normal, and of the tangent `t` below, as given.

**A zero normal.** `face_frame` of the zero vector is **the zero-normal frame**: it
drops `z` and keeps `x` and `y` unmirrored, as for a normal of `+z`. A stored normal
is zero on a face with no area (§11.1.4) and on a face built without a refresh
(§11.3). The hooks treat it differently:

- The whole-face form, which both insets use, and the vertex hook
  (`BM_vert_interp_from_face` in [`BMESH_API.md`](BMESH_API.md)) use the zero-normal
  frame. A face in the `xy` plane gets the weights of its true normal. A tilted face
  is foreshortened. A face at right angles to `xy` becomes a segment, and one whose
  corners all lie on a line along `z` becomes a point, where every weight is 0
  (§10.1.2).
- The loop hook (`BM_loop_interp_from_face`), which poke, bevel and offset_edgeloops
  use, tests whether all three components are exactly zero. If so, it uses
  `face_frame(normalize_or_zero(ortho(t)))`, with `t` a unit tangent of the face.
  `normalize_or_zero` is the routine of §11.1.4. The vertex layers that this hook
  blends along with the corner use the same weights.

The tangent `t` is `normalize_or_zero` of a vector chosen by the number of corners.
The corners `v0, v1, ..` are numbered from the face's first loop:

- **Triangle.** Give each corner `v` a spread. With `a` the corner before it and `b`
  the corner after it, let `m = 0.5 * (a + b) - v`. Project `a` and `b` onto `m`,
  each as `m * (a.dot(m) / m.dot(m))`, or the zero vector if `m` is zero. The spread
  is the squared length of the difference of the two projections. Take the corner
  with the smallest spread. The vector is the corner after it minus the corner before
  it. In a three-way tie corner 1 is taken. In a two-way tie the corner that comes
  next in cyclic loop order after the other is taken: 1 over 0, 2 over 1, and 0 over 2.
- **Quad.** The longer of `(v3 - v2) + (v0 - v1)` and `(v0 - v3) + (v1 - v2)`, by
  squared length. The first is taken on a tie.
- **Five or more corners.** The start of the longest edge minus its end, by squared
  length. The last such edge in loop order is taken on a tie.

`ortho(t)` picks a vector at right angles to `t` from its largest component:

| Condition, in this order | `ortho(t)` |
|---|---|
| `\|t.x\|` is greater than both `\|t.y\|` and `\|t.z\|` | `(-t.y - t.z, t.x, t.x)` |
| `\|t.y\|` is greater than `\|t.z\|` | `(t.y, -t.x - t.z, t.y)` |
| otherwise | `(t.z, t.z, -t.x - t.y)` |

The axis is at right angles to `t` and so to the line of a face with no area, which
keeps its length in the frame. On a face that has an area, the axis is generally not
the face's normal. For `t = (1, 0, 0)` on a face in `xy` it is `(0, 1, 1)/√2`, which
foreshortens the face in `y`.

`t` is zero in three cases: every corner is at one point, two corners of a triangle are
at one point, or a quad runs `A, B, A, B`. `ortho(t)` is then zero too, and the loop hook
uses the zero-normal frame.

**What each operator uses.** All five read the stored normal of the source face and
none recomputes it first, so a stale normal gives the frame of the face as it was.

| Operator | Form | Zero normal | When the normal is read | Resample point |
|---|---|---|---|---|
| `poke` ([`operators/POKE.md`](operators/POKE.md) §6.1) | loop hook, on the first apex corner | tangent | When the first triangle is built | The centre, before the lift |
| `inset_individual` with `use_interpolate` ([`operators/INSET.md`](operators/INSET.md) §10.2) | whole face | zero-normal frame | Before the corners move | Each corner after the `thickness` and `depth` moves |
| `inset_region` with `use_interpolate` ([`operators/INSET.md`](operators/INSET.md) §4.5, §7) | whole face, once per captured face | zero-normal frame | At the capture, before any vertex moves | Each corner after the `thickness` move and before the `depth` move |
| `bevel` ([`operators/bevel/05-02-customdata.md`](operators/bevel/05-02-customdata.md) §5.2.1) | loop hook, on each corner of each new or rebuilt face | tangent | At each corner, from the original face | The corner's final position, moved onto an edge of the source face where §5.2.1 gives one |
| `offset_edgeloops` ([`operators/OFFSET_EDGELOOPS.md`](operators/OFFSET_EDGELOOPS.md) §7) | loop hook, on both corners at each vertex the n-point face split inserts | tangent | At each corner, from a copy of the face made before the split ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8.3.2) | The inserted vertex |

Bevel leaves the stored normals alone until every corner is resampled. With
`harden_normals` it refreshes them after that.

Splitting a face along an edge net resamples too, for corner layers only. It reads the
stored normal and uses the zero-normal frame for a zero one. No operator in these guides
splits a face that way.

Bevel also flattens points for two tests of its own. Both use `face_frame` of the
candidate face's stored normal, so a zero normal gives them the zero-normal frame:

- which of the corner's boundary points lie inside the face
  ([`operators/bevel/05-02-customdata.md`](operators/bevel/05-02-customdata.md)
  §5.2.1.1.1);
- the area of the polygon those boundary points make once they are moved onto the
  face's edges
  ([`operators/bevel/06-06-material.md`](operators/bevel/06-06-material.md) §6.6.1.4).

#### 10.1.2 Mean value coordinates — the weight formula

The per-corner weights are **mean value coordinates** (the Floater / Mark Meyer
et al. construction), evaluated at the query point over the projected polygon.
Mean value coordinates are the scheme that generalises barycentric coordinates
from a triangle to an *arbitrary* (convex or concave) planar polygon while
staying smooth across the interior and reducing to the ordinary linear blend on
the boundary. They are *not* the same as a triangle-fan barycentric blend or a
bilinear (quad) blend, and substituting either of those will mismatch BMesh on
any non-triangular face.

Let the projected corners be `p[0..n-1]` in loop-cycle order and let `q` be the
projected query point. For each corner `i`, let `d[i] = p[i] - q` be the
vector from the query point to that corner and `r[i] = |d[i]|` its length. The
construction uses, for each *edge* of the polygon (the corner pair `i → i+1`), a
**half-tangent** quantity that is the tangent of half the angle subtended at `q`
by that edge:

```rust
// Half-tangent of the angle between two spokes d_a, d_b emanating from q.
// Equals tan(theta/2) where theta is the angle between them. Built from
// |d_a||d_b| - d_a·d_b over the (signed) 2D cross product to avoid an
// explicit atan and to keep the sign of the swept angle.
fn half_tan(d_a: DVec2, d_b: DVec2) -> f64 {
    let area = cross_2d(d_a, d_b);            // signed parallelogram area
    if area == 0.0 { return 0.0; }           // exactly collinear spokes
    let dot = d_a.dot(d_b);
    let len = d_a.length() * d_b.length();
    let result = (len - dot) / area;
    if result.is_finite() { result } else { 0.0 }
}
```

The unnormalised weight at corner `i` is the **sum of the half-tangents of the
two edges meeting at `i`** (the edge `i-1 → i` and the edge `i → i+1`), divided
by `r[i]`:

```rust
fn mean_value_weights(p: &[Vec2], q: Vec2) -> Vec<f32> {
    let n = p.len();
    // 1. spoke vectors, widened to f64 before the subtraction
    let d: Vec<DVec2> = p.iter().map(|corner| corner.as_dvec2() - q.as_dvec2()).collect();

    // 2. half-tangent for each edge i -> (i+1), indexed by its start corner.
    //    ht_edge[i] is tan(half-angle) subtended by edge (i, i+1) at q.
    let mut ht_edge = vec![0.0f64; n];
    for i in 0..n {
        let j = (i + 1) % n;
        ht_edge[i] = half_tan(d[i], d[j]);
    }

    // 3. weight at corner i = (ht of incoming edge + ht of outgoing edge) / r[i]
    let mut w = vec![0.0f32; n];
    let mut total = 0.0f32;
    for step in 0..n {
        let i = (n - 1 + step) % n;    // corner n-1 first, then 0 to n-2
        let prev = (i + n - 1) % n;    // edge (i-1, i) ends at i
        let r_i = d[i].length();
        // §10.1.3 catches a query point on a corner before this runs, unless
        // every corner is at q.
        let wi = if r_i == 0.0 { 0.0 } else { ((ht_edge[prev] + ht_edge[i]) / r_i) as f32 };
        w[i] = wi;
        total += wi;
    }

    // 4. normalise, unless the total is exactly 0
    if total != 0.0 {
        for wi in &mut w { *wi /= total; }
    }
    w
}
```

The two halves are: a per-edge `tan(half-angle)` term, and a `1/r[i]`
radial-falloff term. The corner weight folds in the half-tangents of *both*
incident edges because each interior edge contributes to the two corners it
joins. After accumulation the weights are normalised to sum to one, so blending
corner values that are all equal returns that value up to rounding (§10.1.4), and
blending positions returns the query point itself when the point is inside a
convex polygon.

A total of exactly 0 is not divided by, and the raw weights go to the blend as they
are. A polygon with no area in the projection, its corners all on one line or at one
point, gives such a total in three ways:

- The query point is on the polygon's line, beyond its ends. Every pair of spokes
  is exactly collinear, so every weight is 0.
- Every corner is at the query point. Every spoke has length 0, so every weight
  is 0. The on-corner test of §10.1.3 does not catch this, because its tolerance is
  0 too.
- The query point is off the line. The weights are not 0, but in exact arithmetic
  they cancel. The single-precision total is then either 0, which leaves them raw,
  or a rounding residue. Dividing by a residue gives very large weights of both
  signs.

Inset region and bevel reach these cases when an area-less face shares a moved
vertex with an ordinary face. Take a triangle with corners at `y = 0`, `0.5` and `1`
on a vertical line. Its neighbour moves the corner at `y = 1` to `y = 1.25`, and
`inset_region` with `use_interpolate` writes 0 in every float, integer and
byte-colour layer of that corner (§10.1.4). On a face whose corners are all at one
point, `inset_individual` with `use_interpolate` writes 0 at every corner, and poke
writes 0 at the centre.

Numerical notes that matter for parity:

- **Precision changes twice.** The projected coordinates are `f32`, and each is
  widened to `f64` before the subtraction that forms a spoke. The spokes, their
  lengths, the half-tangents and the division by `r[i]` are `f64`. Each weight is
  then rounded to `f32`, and the total and the normalising division are `f32`.
  Subtracting in `f32` instead rounds the spokes, which can turn a total of
  exactly 0 into a residue or the reverse.
- **The total is order-dependent.** Where the weights cancel, the order of the
  additions decides whether it is exactly 0.
- **The `area == 0` and non-finite guards return a zero half-tangent**, so an
  edge whose two spokes are exactly collinear with `q` contributes nothing
  through that edge — the genuine on-boundary case is caught separately
  (§10.1.3), and this guard only protects the smooth-interior path from a
  divide-by-zero.
- **The signed cross product is used, not its absolute value.** This is what
  lets the formula stay correct for concave polygons and for query points
  outside the polygon: the swept angle can be negative, and the sign has to be
  carried through so the contributions cancel correctly.

#### 10.1.3 Boundary, on-corner, and identity behaviour

The smooth interior formula degenerates when the query point sits *on* the
polygon's boundary. One walk around the polygon looks for that before the formula is
used, testing each corner and then the edge that leaves it:

```rust
fn boundary_weights(p: &[Vec2], q: Vec2) -> Option<Vec<f32>> {
    let n = p.len();
    // The largest coordinate difference between the query point and any corner.
    let reach = p.iter().map(|c| (c.x - q.x).abs().max((c.y - q.y).abs())).fold(0.0, f32::max);
    let tolerance: f32 = 16.0 * f32::EPSILON * reach;
    let tolerance_squared: f32 = tolerance * tolerance;

    for step in 0..n {
        let i = (n - 1 + step) % n;    // corner n-1 first, then 0 to n-2
        let j = (i + 1) % n;
        let mut w = vec![0.0f32; n];

        let spoke_length: f64 = (p[i].as_dvec2() - q.as_dvec2()).length();
        if spoke_length < tolerance as f64 {
            w[i] = 1.0;
            return Some(w);
        }

        let (t, distance_squared) = nearest_on_edge(q, p[i], p[j]);
        if distance_squared < tolerance_squared {
            w[i] = 1.0 - t;
            w[j] = t;
            return Some(w);
        }
    }
    None    // use the formula of §10.1.2
}

// Where the point of the edge nearest to q lies, from 0 at `start` to 1 at `end`,
// and the squared distance to it. Every operation is f32.
fn nearest_on_edge(q: Vec2, start: Vec2, end: Vec2) -> (f32, f32) {
    let along = end - start;
    let length_squared = along.dot(along);
    let t = if length_squared == 0.0 { 0.0 } else { along.dot(q - start) / length_squared };

    let (t, nearest) = if t <= 0.0 {
        (0.0, start)                 // the corner itself, not recomputed
    } else if t >= 1.0 {
        (1.0, end)                   // likewise
    } else {
        (t, start + along * t)       // a rounded product, then a rounded sum
    };
    let offset = q - nearest;
    (t, offset.dot(offset))
}
```

The spoke length is `f64`, as in §10.1.2. The tolerance, its square, the distance to
the segment and `t` are `f32`. No edge is skipped, however short. An edge of length 0
is measured as its corner `i`, with `t = 0`.

**Far from the origin, how the nearest point is formed decides the test.** `start +
along * t` is rounded to the same coarse `f32` spacing as `q`, so it often lands exactly
on a `q` that was itself rounded onto the edge. Measuring from `start` instead, as
`(q - start) - along * t`, keeps the rounding of `q` as a distance, which can exceed
the tolerance. Take a unit-sized face with the edge `(1000, 1000)` to
`(1001, 1000 + 2^-14)` and `q = (1000.25, 1000)`. The nearest point rounds to `q`, the
distance is 0, and the weights are 0.75 and 0.25. Measured from `start` the distance is
about `1.5e-5`, eight times the tolerance.

BMesh does not correct for a point on an edge that misses the tolerance by rounding.
The walk goes on, and if no later test passes, the formula of §10.1.2 gives the
weights. Corners off the edge then get small weights, positive or negative by the side
of the edge that `q` rounded to. They grow as the face shrinks against the `f32`
spacing. With `q = (1000.25, 1000 + 2^-14)` on the face above, they are about `2e-5`
and `3e-5`.

On an edge, the result is ordinary linear interpolation between its two ends. This
keeps attributes continuous across an edge shared by two faces that are resampled
separately.

**A query point at a corner is usually caught by an edge.** For every corner except
`n-1`, the edge that ends there is tested before the corner itself. A query point
exactly at the corner gives `t = 1`, so the corner still has weight 1 and every other
corner 0. One that is within the tolerance but not exact can leave a tiny weight on
the edge's other end.

**The first test that passes decides**, even when a later one would also pass. A
query point at corner `i` therefore gets another result than weight 1 at `i` when
something earlier in the walk lies there too: an edge that does not end at `i`, or a
second corner at the same point. This needs a polygon whose outline touches itself
within the tolerance. One with no area always does, since its edges overlap. In a
triangle with corners at `y = 0, 1, 2` on a vertical line, corner 1 lies on edge
`2 → 0`, which is tested before edge `0 → 1`. Resampling corner 1 where it stands gives
the mean of corners 2 and 0, not its own value.

A corner that an operator resamples without having moved it is a query point of this
kind. In inset's `use_interpolate` rebake
([`operators/INSET.md`](operators/INSET.md) §7) it projects onto its own recorded
corner, and unless something earlier in the walk lies there, no other corner
contributes. The blend still runs on that weight vector and is not a copy: §10.1.4
lists what it changes at weight 1.

#### 10.1.4 Composing with the per-layer policy

The weight vector from §10.1.2/§10.1.3 is a fixed-arity blend descriptor: `n`
source corners and `n` weights. It is handed to the *same* per-layer interpolation
machinery described above — each layer blends its `n` source values by these weights
according to its own policy.

**The blend takes the weights as given.** Only the quaternion layer looks at their
sum. The other layers do not divide by it or test it, so a caller whose weights do
not sum to one gets the plain result of its layer's rule:

| Layer | What the blend writes | Equal sources `V`, weights summing to 0.5 | Equal sources `V`, two opposite weights | Every weight 0 |
|---|---|---|---|---|
| Float, float vector, float colour | the weighted sum | `V / 2` | 0 | 0 |
| 32-bit integer | the weighted sum, rounded | `V / 2`, rounded | 0 | 0 |
| Byte colour | the weighted sum, rounded, then clamped to 0–255 | `V / 2`, rounded | 0 | 0 |
| Boolean | true if a true source has a positive weight | `V` | `V` | false |

The boolean row assumes that one weight is positive in the middle two columns. Each
product and each addition is rounded to single precision, so `V / 2` is approximate
when the weights are large. The 0 for two opposite weights is exact, because the two
products cancel. With more than two sources, weights that sum to 0 can leave a small
remainder in a float layer.

Sources that differ do not give 0 at a sum of 0: values 0.25 and 0.75 at weights
`-2^25` and `2^25` give `2^24`. In these layers, the destination keeps its old value
only if there are no sources at all.

Weights can miss a sum of one by more than rounding error in the last bits in three
cases:

- The corner blend of an edge split at a `t` millions of edge lengths out, which
  subdivide and bisect pass on from their caller
  ([`operators/SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) §3.2). `1 - t` is
  rounded to single precision, so `1 - t` and `t` sum to 0.5 at `t = -(2^23 - 0.5)`
  and to 0 at `t = 2^25`.
- The polygon resample when the total of its raw weights is exactly 0 (§10.1.2).
- The polygon resample when that total is a rounding residue. The residue is not
  close to the exact sum of the raw weights, so dividing by it need not give weights
  that sum to one. Raw weights `1`, `2^-25` and `-(1 - 2^-24)`, added in that order,
  total `2^-24` in single precision. Their exact sum is 1.5 times that, and so is the
  sum of the normalised weights.

The line that matters is **not** "float layers blend, everything else copies", and
it is **not** "numeric layers blend, everything else copies" either. It is: *what
interpolation, if any, does this layer's type define?* The policy is a **property
of the layer type**, not of whether its values happen to look numeric — and it does
not vary smoothly with the type's width or its arithmetic. Six cases:

- **Linear-policy float layers** (UVs, float vertex colours, masks, generic float
  layers, the float-vector types) take the weighted sum of the source corner
  values, in single precision.
- **The byte colour layer** sums each channel in single precision on the 0–255
  scale, rounds it as `floor(sum + 0.5)` in single precision, and then clamps it to
  0–255. A sum of `-3.0` gives 0 and `300.0` gives 255.
- **The 32-bit integer property layer** *does* define an interpolation, and it
  **blends**. It is *not* a copy/nearest layer. Each source is converted to single
  precision, multiplied by its single-precision weight and added to a
  single-precision sum. The sum is then rounded **half away from zero**
  (`0.5 → 1`, `−0.5 → −1`) — *not* round-half-to-even, and *not* truncation. So
  sources `100` and `104` at weights `(0.875, 0.125)` give
  `round(100.5) = 101`, while `100` and `101` at the same weights give
  `round(100.125) = 100`. "Copy the dominant source corner" would give `100` in
  both cases and is wrong. The precision decides ties. Sources `3` and `0` at the
  single-precision weights nearest `5/6` and `1/6` sum to `2.5` and give `3`; a
  double-precision sum with the same weights gives `2`. Above `2^24` the
  conversion rounds too: `16777217` enters the sum as `16777216`. Nothing clamps the
  sum, and BMesh defines no result for one outside the type's range.

  The products and the running sum round as well, so sources that all hold the
  same integer can give a neighbouring one well below `2^24`. Cut an edge whose
  ends both hold `5242959` at factor `0.2`, the first of four even cuts: the sum
  is `5242959.5` and the cut holds `5242960`. With four sources at general weights
  this can happen from about two million up.

  The order of the sources decides some ties. A blend over a face's corners sums
  them in loop-cycle order from the source face's first loop (`loop_start`), and
  face poke starts at the first loop of the face being poked. Corners `1, 7, 4, 2`
  at the weights nearest `0.1, 0.2, 0.3, 0.4` sum to `3.5` in that order and give
  `4`; starting one corner later, the sum falls just short of `3.5` and gives `3`.
  With two sources, as in an edge split, the order makes no difference.

  **This does not generalise across the integer family.** The narrower and
  vector-valued integer types — the **8-bit** integer property layer and the
  **integer 2-D vector** types — define **no** interpolation at all and belong to
  the last case below. "Integers blend and round" is true of exactly one integer
  type; guessing the policy from the value's arithmetic instead of looking it up
  per type is how implementations diverge here.
- **The boolean property layer** defines an interpolation too, and it is neither a
  weighted sum nor a no-op: it is a **disjunction**. The result is `true` if *any*
  source whose weight is **strictly positive** is `true`; only an all-`false`
  (weight-carrying) source set yields `false`. A source at weight exactly `0` — or
  at a *negative* weight, which mean-value coordinates can produce on a non-convex
  polygon (§10.1.2) — contributes nothing. So sources `true` and `false` at weights
  `(0.875, 0.125)` give `true`, and so do sources `false` and `true` at those same
  weights, where a "blend the bit as a number and round" reading would give
  `round(0.125) = 0 → false`. Booleans are *dilated* by interpolation, not averaged:
  a boolean flag touched by any contributing source spreads.
- **The quaternion layer** blends rotations, not components. Each unit source
  becomes a rotation vector, its axis times its angle in `[0, 2π]`. The blend sums
  these vectors by weight, divides by the total weight and turns the result back
  into a unit quaternion. If the total weight is not positive, the result is the
  identity. A source is not flipped to the shorter rotation first, so `q` and `-q`
  can give different blends. This case is from reading the reference; no run has
  confirmed it.
- **Layers whose type defines *no* interpolation** (string layers, opaque
  per-element ids, the 8-bit integer and integer-vector property layers above, the
  4×4 matrix property layer, the multires displacement layer of §10.2, the
  shape-key origin-index layer). The
  blend **does not touch them**: it neither synthesises a value nor copies one from
  a source corner. Whatever the destination element's block already held survives.
  Under a plain default-initialised mint that means the layer defaults (§13); under
  a **create-from-example** mint (§13) it means the *example's* value survives. It
  is emphatically not "the dominant source corner": the blend never reads the
  sources for such a layer at all.

The deform-weight layer fits none of the six cases. Its rows are variable-length
lists of group weights, and its blend takes the union of the sources' groups
with an upper clamp and no normalisation (§10.4.3).

**A blend at weight 1 is not a copy.** With weight 1 on one source and 0 on the
others (§10.1.3), each layer still applies its policy:

- If every source is finite, the linear float layers come back unchanged, except
  that `-0.0` becomes `0.0`. Byte colours and booleans always do.
- A 32-bit integer comes back unchanged up to `2^24` in magnitude. This limit is
  for a single source at weight 1; equal sources that share the weight can be off
  by one far below it, as shown above. Beyond `2^24` the integer becomes the
  nearest single-precision value: `16777217` gives `16777216`, and `16777219`
  gives `16777220`. From `2147483584` up that value is `2^31`, outside the type's
  range, and the reference has no defined result.
- A quaternion comes back as a unit quaternion for the source's rotation, up to
  rounding. Its sign can flip, and a rotation under about `0.001` radians becomes
  the identity. This too is from reading only.
- A deform-weight row is rewritten (§10.4.3).
- A layer without interpolation keeps what the destination held, which need not
  be the source's value.

Copying an element duplicates every layer as stored, these included. Where a
guide says that an operator copies a corner, a blend at weight 1 is therefore no
substitute.

**The vertex-pair blend copies at its ends.** This blend (§10.4.2) takes two
vertices and a factor `t`. It applies the per-layer policy only for `0 < t < 1`.
At `t <= 0` it copies every attribute layer of the first vertex, and at `t >= 1`
every attribute layer of the second, layers with no interpolation included.
Position, stored normal and flags are not attribute layers, so the copy leaves
them alone. The corner blend of an edge split has no such copy. At factor 0 or 1
it is a blend at weight 1, with the limits listed above.

> **Retraction.** Earlier revisions of this guide (and, until this revision, the
> porting note in [`BMESH_API.md`](BMESH_API.md) §11, the closing convention
> paragraph of [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §10, and a
> derivation in [`operators/INSET.md`](operators/INSET.md)) said that integer / id
> layers use a **nearest / copy** policy under interpolation. That is **wrong** for
> the 32-bit integer property layer, which genuinely blends and rounds as above, and
> it is wrong in the *opposite* direction for the 8-bit and vector integer types,
> which are not merely "nearest" but are not written *at all*. There is no
> nearest-source policy anywhere in this taxonomy. A source value appears unchanged
> at the destination for one of four reasons: a blend at weight 1, within the
> limits above; a blend over sources that all agree, up to the rounding above; the
> vertex-pair blend's copy at `t <= 0` or `t >= 1`; or the copy made when the
> element was created, which a layer without interpolation keeps
> ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §10.1 gives it for the
> edge split). The per-layer policy itself never picks a winner.

Because the weight vector is computed once per query point, the per-loop layers
and the per-vertex layers of the same query corner are blended by the *identical*
weight vector — the loop-domain attributes of the face's corners and the
vertex-domain attributes of the face's corner vertices both resolve at the same
2D point. This is why inset's snapshot records both a per-loop block and a
per-vertex block per corner (§4.5): one weight solve drives both blends.

To reproduce BMesh's resampled UVs lane for lane, match:

- the frame of the plane projection, with its choice for a zero normal (§10.1.1);
- the mean-value formula, with its signed cross product, the precision of each step
  and the order in which the total is summed (§10.1.2);
- the boundary tests, with their tolerance and their order (§10.1.3).

A face whose corners were moved by an inset then carries BMesh's blended attributes at
the new corners. A corner that did not move normally gets weight 1 on itself; §10.1.3
gives the exceptions.

### 10.2 The multires displacement layer (`CD_MDISPS`) — an out-of-scope special case

One loop-domain layer behaves unlike every layer described above, and a
topological-kernel implementation deliberately does **not** model it: the
*multiresolution displacement* layer, conventionally named `CD_MDISPS`.

#### What it is

`CD_MDISPS` is the storage for a **multiresolution subdivision-displacement
grid**. It is not a per-corner scalar or vector value like a UV or a colour; it
is, on each face-corner (loop), an entire square grid of 3D displacement vectors.
The grid encodes how a smooth subdivided surface departs from the coarse base
face — the fine sculpted detail of a multiresolution-modifier or sculpt-mode
workflow. A single loop carries `(2^level + 1)²` displacement samples (the grid
is sized by a subdivision *level*), and the grids of the loops around a face tile
together to cover the face's subdivided interior. This is editor- and
sculpt-workflow data: it exists to drive a multiresolution modifier's
reconstruction of a high-detail surface from a low-detail editable cage. It is
not part of the radial-edge topology, nor is it one of the attribute kinds that
ordinary operators blend through the §10/§10.1 machinery.

#### The per-face resample hook

Because a multires grid is parameterised on the *shape and corner layout* of the
face it rides on, any operator that changes a face's corner count or winding
invalidates that face's grids. So topology-changing operators that touch
multires-bearing faces invoke a dedicated **per-face multires resample hook**
(`BM_face_interp_multires`, anchored in [`BMESH_API.md`](BMESH_API.md) §11) that
re-bakes a destination face's grids by
spatially sampling the source face's grids — the multires analogue of the §10.1
interior resample, but operating on whole displacement grids rather than scalar
corner attributes. A reversed-winding operation additionally *re-orients* each
grid so the stored detail still lines up with the surface after the flip (the
`flip_multires` control in [`operators/REVERSE_FACES.md`](operators/REVERSE_FACES.md)
§3.3 governs exactly this). The edge split at a factor
([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §9) runs the hook on every
face on the edge, so every operator that cuts edges that way composes it. Others
include poke
([`operators/POKE.md`](operators/POKE.md) §6.4), inset region, extrude face
region, triangulate, and the reverse/recalc-normals family.

The hook is **uniformly guarded on the layer's presence**: every call site first
asks whether the mesh's loop-domain layer set even contains a `CD_MDISPS` layer,
and returns immediately when it does not. A mesh with no multires layer — the
overwhelmingly common case, and the *only* case the parity harness can construct
— never executes any resample work. The hook is, in effect, dead code on a mesh
that was never put through a multiresolution sculpt workflow.

#### Why it sits outside the topological-kernel parity scope

Two properties together place `CD_MDISPS` resampling outside the kernel-parity
goal and make it invisible to the A/B comparison:

1. **It is editor/sculpt-modifier-specific data, not core mesh-kernel
   semantics.** A multires grid is reconstruction state for a higher-level
   subdivision feature, riding along on loops. The topological kernel — the
   elements, the three cycles, the Euler operators, and the ordinary attribute
   blends — is fully defined and fully testable without ever allocating one.
   The project's scope rule places exactly this kind of "genuinely
   editor-specific and not part of mesh-kernel semantics" feature in the
   explicitly-excluded bucket.

2. **It is invisible to the canonical A/B comparison.** Mesh equivalence is
   judged by isomorphism over topology plus the *modelled* attribute kinds:
   the isomorphism basis is [`MESH_COMPARISON.md`](MESH_COMPARISON.md), and the
   captured attribute kinds — positions, normals up to sign (the
   normal-up-to-sign canonicalisation is described in §11), and the
   float/int/colour/2-3-vector custom-data layers — are the canonical-form
   axes enumerated on the §9 side. The displacement-grid
   layer is **not** one of the captured kinds — there is no displacement-grid axis in the canonical form,
   and no fixture builder can even create such a layer. The resample hook,
   moreover, only ever rewrites `CD_MDISPS` grid contents; it never changes
   topology and never writes any of the canonically-compared attribute kinds.
   Two meshes that differ *only* in their multires grids are canonically equal,
   and a mesh with no multires layer is unaffected by the hook regardless of
   whether the hook is implemented.

The consequence for an implementor: skipping the `CD_MDISPS` resample is a
**by-design exclusion, not a parity gap**. An operator that omits the hook
produces a result that is canonically identical to BMesh's on every mesh the
parity gate can build, and identical *in topology and all modelled attributes*
even on a multires-bearing mesh. This mirrors the standing precedent in the
parity dashboard: recalculate-face-normals is treated as at-parity while
carrying exactly this caveat — its reverse sweep runs with the multires flip
set, but with no displacement-grid model there is nothing to flip and nothing
the comparison can observe. The same reasoning generalises to every operator that
composes the resample hook.

A future loopmesh that grows a multiresolution feature would re-open this as a
genuine work item; until then it is correctly tracked as triaged-excluded.

### 10.3 Shape-key coordinate layers — an out-of-scope special case

A second family of vertex-domain layers sits outside the topological-kernel
scope for the same reasons as the multires grids of §10.2: the **shape-key
coordinate layers**.

#### What they are

A *shape key* (a "morph target" in the wider modelling vocabulary) is a stored
alternate set of vertex positions for the whole mesh — a named snapshot of where
the verts would sit if that key were fully active. A mesh can carry several shape
keys at once, and the editor blends between them by a per-key weight to animate
deformation (a smile, a clenched fist, a flexed muscle) without changing the
underlying topology. Each shape key contributes **one coordinate per vertex**;
with several keys present, every vertex carries a small fixed-length array of
alternate coordinates riding alongside its base position.

Inside the radial-edge mesh these alternate coordinates are stored as
**vertex-domain coordinate layers** — one layer per key, each holding a 3D
position per vertex, addressed through the ordinary custom-data offset mechanism
(§9) rather than through any dedicated topology pointer. They are not part of the
radial-edge topology, and they are not one of the scalar/vector corner-attribute
kinds that operators blend through the §10/§10.1 interpolation machinery; they
are a *parallel position layer set*, semantically "the base position, in some
other pose."

#### The companion origin-index layer, and why creation resets it

Alongside the coordinate layers there is a single, separate, integer vertex-domain
layer — the **shape-key origin index**. It answers, per vertex, "which vertex of
the *base* mesh does this vertex correspond to?", and it is what lets the editor
push edited positions back into the stored key arrays, which are indexed by base
mesh order and know nothing of the editing structure's element identities. A
vertex that came from the base mesh carries that base index; a vertex that did
*not* carries a reserved "no original" sentinel.

Two consequences, both of which reach beyond shape keys:

- **This layer is the one exception to create-from-example** (§13). A vertex minted
  with an example is otherwise a verbatim block copy of the example, but the
  origin-index layer is **reset to the sentinel**, not copied — a newly-created
  vertex has, by definition, no counterpart in the base mesh, and inheriting the
  example's base index would silently alias the two. Operators that mint from an
  example (bevel, [`operators/BEVEL.md`](operators/BEVEL.md) §5.2.1) inherit this
  reset for free from the creation primitive; they must not undo it.
- **It is a layer whose type defines no interpolation** (§10.1.4, last case), so
  the resample blend leaves it alone entirely. It is never averaged across donor
  corners — an averaged base index would be meaningless.

An implementation that carries no shape keys still has to *have* the reset rule if
it wants to be a faithful kernel, because it is a property of the creation
primitive rather than of the shape-key system; but with no such layer present, the
reset is a no-op.

#### The `use_shapekey` operator flag

The pose-affecting operators in the transform family — the matrix transform and
its restrictions (translate, rotate, scale), and the reflection-based mirror and
symmetrize — expose a boolean `use_shapekey` slot. The base behaviour of each of
these operators is to rewrite **only** the base position of every input vertex
(apply the matrix / offset / reflection to that vertex's stored coordinate). When
`use_shapekey` is set,
the operator additionally walks each input vertex's array of shape-key
coordinates and applies the *same* transform to each one, so that the alternate
poses move rigidly with the base pose instead of being left behind in the old
frame.

This is the operator's *entire* extra behaviour under the flag. Crucially:

- It changes **no topology** — no element is created, destroyed, merged, or
  re-wound by the flag.
- It does **not** touch the base position layer any differently — the base
  coordinate is written identically whether the flag is set or clear.
- It writes **only** the shape-key coordinate layers, and only when the mesh
  actually carries them. On a mesh with no shape keys — the overwhelmingly common
  case, and the *only* case the parity harness can construct — the flag's extra
  work iterates over an empty layer set and does nothing. It is, in effect, dead
  code on a mesh that was never given shape keys.

#### Why it sits outside the topological-kernel parity scope

The same two properties that excluded the multires grids in §10.2 apply here, and
make the flag invisible to the A/B comparison:

1. **It is editor/animation-specific data, not core mesh-kernel semantics.**
   Shape keys are deformation morph targets for a higher-level animation feature,
   riding along on the vertex domain. The topological kernel — the elements, the
   three cycles, the Euler operators, and the ordinary attribute blends — is
   fully defined and fully testable without ever allocating a shape-key layer.
   The project's scope rule places exactly this kind of "genuinely
   editor-specific and not part of mesh-kernel semantics" feature in the
   explicitly-excluded bucket, alongside the multires grids of §10.2.

2. **It is invisible to the canonical A/B comparison.** Mesh equivalence is
   judged by isomorphism over topology plus the *modelled* attribute kinds: the
   isomorphism basis is [`MESH_COMPARISON.md`](MESH_COMPARISON.md), and the
   captured attribute kinds — positions (the base position only), normals up to
   sign (§11), and the float/int/colour/2-3-vector custom-data layers — are the
   canonical-form axes enumerated on the §9 side. The shape-key coordinate
   layers are **not** one of the captured kinds: there is no alternate-pose axis
   in the canonical form, and no fixture builder can even create a shape-key
   layer. Two meshes that differ *only* in their shape-key coordinates are
   canonically equal, and a mesh with no shape keys is unaffected by the flag
   regardless of whether the flag's extra pass is implemented.

The consequence for an implementor: honouring or skipping `use_shapekey` is a
**by-design exclusion, not a parity gap**. With the flag clear, the operators
write only the base positions; with it set on a mesh that has no shape keys, the
extra pass is a no-op. Either way the result is canonically identical to BMesh's
on every mesh the parity gate can build — the base-mesh topology and every
modelled attribute match with the flag set or clear, so no scaffold can or need
gate the behaviour today. This mirrors the multires precedent in §10.2 and the
recalculate-face-normals caveat the parity dashboard already carries: a feature
whose only output is editor-specific data the comparison cannot observe is
correctly tracked as triaged-excluded.

A future loopmesh that grows a shape-key (morph-target) model would re-open this
as a genuine work item — the transform-family operators would then forward the
same matrix/offset/reflection to the alternate-pose layers, exactly as the flag
describes — but until that model exists there is nothing for the flag to move and
nothing the comparison can observe.

### 10.4 The deform-weight (vertex group) layer

The deform-weight layer, conventionally `CD_MDEFORMVERT`, records which named
vertex groups each vertex belongs to and its weight in each. Operators copy and
blend it through the same per-layer behaviours as every other layer (§10), so it
is inside the kernel parity scope, unlike the layers of §10.2 and §10.3. Its blend
rule matches none of the policies in §10.1.4. Ordinary edits show the difference:
a blended weight above 1 is clamped, a membership stored at weight 0 disappears,
and a negative resample weight leaves a negative group weight.

#### 10.4.1 Representation

A vertex's value in the layer is a row: a variable-length list of entries, each a
group index and a weight.

```rust
// Illustrative: one vertex's deform-weight value.
struct DeformEntry {
    group: u32,   // index into the mesh's ordered list of group names
    weight: f32,
}

struct DeformRow {
    entries: Vec<DeformEntry>,  // stored order is kept but carries no meaning
}
```

The vertex's attribute block (§9) holds a fixed-size slot with the entry count, a
pointer to a separately allocated entry array, and a runtime tag word that no
kernel rule reads. The block owns the array, so the type defines a deep copy and a
free behaviour (§10).

The row format states four expectations: no group appears twice in a row, entries
are unordered, weights lie in `[0, 1]`, and readers ignore an index past the end
of the group list. The kernel enforces none of them. A row can hold repeated
groups, weights outside `[0, 1]` and any index, and a copy keeps all of it. Only
the blend of §10.4.3 reshapes a row.

- **Layer count.** The type is a singleton: a domain's layer set holds at most
  one deform layer, and adding another returns the existing one. The layer has
  no name.
- **Domain.** Vertices. Another domain's layer set could hold the type, but
  nothing creates or reads it there.

Group identity is not kernel data. The index in each entry refers to an ordered
list of group names, stored with an active-group index and per-group lock flags
on the mesh datablock outside the editing structure. The editing structure never
sees the names, never checks an index against the list, and never renumbers an
index. Resolving names happens at the object and editor level: assigning a
vertex to a group by name, pairing a left group with its right partner for a
mirror, and reconciling two meshes' group lists when they are joined.

#### 10.4.2 Default, copy and free

- **Default.** An empty row. A vertex minted without an example gets one, and
  adding the layer to a mesh gives one to every existing vertex.
- **Copy.** An exact duplicate of the source row: the same entries in the same
  order, repeated groups and zero weights included. Every copy site uses it:
  create-from-example (§13), duplicate, split and separation, and the copied
  elements at the creation sites of §10.
- **Free.** Releases the entry array.

The vertex-pair blend takes two vertices, a factor `t` and a destination vertex,
which may be one of the two. It acts on all the destination's attribute layers,
not only on this one:

| Factor | What the destination gets |
|---|---|
| `t <= 0` | a copy of every layer of the first vertex, or no write if it is the first vertex |
| `0 < t < 1` | each layer's blend at weights `1 - t` and `t`; a layer whose type has no interpolation keeps the destination's value |
| `t >= 1` | a copy of every layer of the second vertex, or no write if it is the second vertex |

The copies include the layers with no interpolation, such as strings. They do not
include position, stored normal or flags, which are not attribute layers. An edge
split at a factor of exactly 0 or 1 therefore gives the new vertex a verbatim
copy of an endpoint's row. Any factor strictly between goes through §10.4.3 and
rewrites the row. The corner blend of an edge split has no such copy at its ends
(§10.1.4).

The kernel, the operators and the decimate tool call this blend in four places:

| Caller | First vertex | Second vertex | Destination | What can be observed |
|---|---|---|---|---|
| Edge split, and every operator that cuts an edge with it | the endpoint `t` is measured from | the other endpoint | the new vertex | Always |
| Vertex collapse, plain or face-joining | the collapsed vertex | the far end of the killed edge | the collapsed vertex | Only where the collapsed vertex stays in the mesh (§10.4.5) |
| Bridge-loops merge, at `merge_factor` | loop A's vertex | loop B's vertex | loop B's vertex | On each loop B vertex that stays; at `merge_factor >= 1` nothing is written |
| The decimate tool's edge collapse | the survivor | the removed vertex | the survivor | Whenever the blend runs; at `t <= 0` nothing is written |

- **The vertex collapse** is the one the dissolve operators and the single-vert
  helper use ([`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.6). It
  takes a factor, but every caller in the kernel, the operators and the tools passes
  1, so the collapsed vertex takes every layer of the far end. The write comes before
  the valence test and before the collapse joins any face. On the face-joining route
  the vertex can have more than two edges. The general edge collapse is a different
  operation and writes no vertex data.
- **The bridge-loops merge** welds loop A onto loop B after the blend. In chain mode
  the next pair reads that loop B as its loop A, blended row included, and then
  removes it. Only the last loop stays
  ([`operators/BRIDGE_LOOPS.md`](operators/BRIDGE_LOOPS.md) §8.1). §8.2 there covers
  loops that share a vertex.
- **The decimate collapse** projects the position it chose for the survivor onto the
  line of the edge. `t` is that point's fraction of the way from the survivor to the
  removed vertex, not clamped. If the two ends differ by at most `f32::EPSILON` on
  every axis, `t` is 0.5. The blend runs only if the mesh has a vertex layer whose
  type interpolates. Without one, a string layer on the survivor is unchanged even at
  `t >= 1`.

Callers elsewhere are outside the scope of this guide. Sculpting's dynamic topology
blends a new vertex at 0.5. The scripting interface has a method that writes a vertex
from two others, and it exposes the vertex collapse with a factor of the caller's
choice. It clamps both factors to 0–1.

Duplicate and split can write into a second mesh. That copy pairs each layer of
the destination mesh with the source layer of the same type and name, which for
this unnamed singleton means the destination's deform layer, if it has one.

- Group indices are copied verbatim, with no remapping. They mean whatever the
  destination's group list says they mean, and keeping the two lists consistent
  is the caller's job.
- A destination mesh without a deform layer receives no rows. The copy does not
  add the layer.

#### 10.4.3 Interpolation

The blend of source rows with per-source blend weights is an unnormalised
weighted sum over the union of the sources' groups, with three adjustments. An
entry whose product with its source's blend weight is exactly zero is skipped. A
summed weight above 1 is clamped to 1. A blend with no surviving entry empties
the destination.

```rust
// Original pseudocode for the deform layer's interpolation behaviour.
fn blend_deform_rows(sources: &[&DeformRow], blend: &[f32]) -> DeformRow {
    // One running sum per group, kept in order of the group's first contribution.
    let mut sums: Vec<DeformEntry> = Vec::new();
    for (row, &source_weight) in sources.iter().zip(blend) {
        for entry in &row.entries {
            let product = entry.weight * source_weight; // f32
            if product == 0.0 {
                continue; // true for -0.0 and for an underflow to zero
            }
            match sums.iter_mut().find(|sum| sum.group == entry.group) {
                Some(sum) => sum.weight += product,
                None => sums.push(DeformEntry { group: entry.group, weight: product }),
            }
        }
    }
    for sum in &mut sums {
        if 1.0 < sum.weight {
            sum.weight = 1.0; // upper bound only; NaN fails the test and stays NaN
        }
    }
    sums.reverse(); // stored order: most recently added group first
    DeformRow { entries: sums }
}
```

The result replaces the destination's row. Every source is read before the
destination is written, so the destination may be one of the sources.

A worked example blends `A = [(0, 1.0), (2, 0.5), (4, 0.0)]` and
`B = [(1, 0.8), (2, 0.25)]` at blend weights `(0.75, 0.25)`:

| Group | Contributions | Stored weight |
|---|---|---|
| 0 | `1.0 × 0.75` | `0.75` |
| 2 | `0.5 × 0.75 + 0.25 × 0.25` | `0.4375` |
| 4 | `0.0 × 0.75`, skipped | absent |
| 1 | `0.8 × 0.25` | `0.2` |

The stored row is `[(1, 0.2), (2, 0.4375), (0, 0.75)]`. Its weights total
`1.3875`.

Each edge case below follows from the rule:

- **Union.** A group joins the result when any source holds it with a non-zero
  product. A source without the group adds nothing to that group's sum.
- **No normalisation.** Nothing divides by the blend total or by the result's
  own total. Rows `[(0, 0.6)]` and `[(1, 0.6)]` blended at `(0.5, 0.5)` give
  `[(1, 0.3), (0, 0.3)]`.
- **Zero blend weight.** Every product from a source at blend weight 0 is zero,
  so that source's groups join only if another source supplies them. They do
  not appear at weight 0.
- **Zero entry.** An entry stored at weight 0.0 has a zero product at any blend
  weight, so the blend always drops it, even from a single source at blend
  weight 1.
- **Negative blend weights.** The mean-value resample of §10.1.2 produces them
  on concave polygons and at points outside the polygon. They are used as given:
  their products join the sums, and a negative sum stays negative. Nothing
  clamps at zero.
- **Clamping.** Only the upper bound, and only on each group's final sum. A
  single product `1.5 × 0.2 = 0.3` stays `0.3`, while two products of `0.9`
  give `1.0`.
- **Cancellation.** Non-zero products that sum to exactly zero leave the group
  in the row at weight 0.0.
- **Blend weights totalling zero.** No special case, since nothing divides by
  the total. Rows `[(5, 0.5)]` and `[(5, 0.5)]` at `(1, -1)` give `[(5, 0.0)]`.
- **Repeated group in one source.** Its products are summed into one entry, so
  a blended row never repeats a group.
- **Non-finite values.** Not checked. A NaN sum stays NaN, and an infinite sum
  clamps to 1.
- **No blend weights supplied.** The caller gets uniform weights `1 / n`.
- **Nothing contributes.** Empty sources, all-zero blend weights, or sources
  holding only zero entries empty the destination row. The layer types with no
  interpolation in §10.1.4 leave the destination untouched instead.

Two orders are fixed by the rule:

- **Summation order.** Each group's products are added in source order, and
  within a source in stored entry order, in `f32`. Adding in this order
  reproduces BMesh's sums bit for bit. Another order changes them by rounding
  only.
- **Stored order.** The result lists groups in the reverse of the order in
  which each first contributed. No kernel rule reads stored order (§10.4.6), so
  it is not part of the contract.

Every site that blends vertex data runs this rule: an edge split strictly between
its endpoints and every subdivide cut built on one, the vertices inserted by the
n-point split ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8.3.2), the
poke centre, the vertex resample of inset's `use_interpolate`, bevel's vertex
resample, grid fill's interior vertices, and the bridge-loops merge and the decimate
tool's collapse at a factor strictly between 0 and 1. The exact on-corner and on-edge
cases of §10.1.3 do not bypass it; they only choose the weight vector. A vertex
resampled at its own unmoved position, with weight 1 at itself and 0 elsewhere, comes
back with its zero entries dropped, repeated groups merged, weights above 1 clamped
and its entries reversed. Its neighbours' groups stay out, because their blend
weights are zero.

#### 10.4.4 Membership versus zero weight

The kernel treats "in group `g` at weight 0" and "not in group `g`" as different
rows:

- A copy keeps a zero entry and the blend drops it. An operator that resamples a
  vertex turns a zero membership into no membership; one that copies the vertex
  keeps it.
- The blend creates zero memberships by cancellation (§10.4.3) and negative
  memberships from negative blend weights.
- Membership follows exact zeros in the blend weights. A blend weight of exactly
  0 keeps a source's groups out, while a tiny non-zero one brings them in at a
  tiny weight. On a mirror-symmetric concave quad, the mean-value weights at the
  poke centre are exactly 0 at the mirror pair of corners off the symmetry axis,
  and those corners' groups are absent from the centre's row. Two implementations
  whose resample weights differ near zero by rounding alone can disagree on
  membership, not just on a weight value.

A reader that only asks for a group's weight cannot tell the two rows apart: the
weight lookup of §10.4.6 returns 0.0 for a non-member.

No kernel path adds or removes entries except through the four behaviours: the
empty default, the copy, the blend and the free. Assigning weights, removing a
vertex from a group, normalising, cleaning out small weights, limiting the
number of groups per vertex, mirroring and smoothing weights are all editor or
object operations.

#### 10.4.5 Operator behaviour beyond copy and interpolation

No Euler operator and no high-level operator treats the layer specially. Each
reaches it only through the copy, blend and free behaviours, at the creation
sites §10 lists.

- **Mirror and symmetrize** copy rows verbatim onto the reflected vertices. They
  do not swap a group index for its left/right partner. That pairing needs group
  names, so it belongs to the mirror modifier and to an editor command, both
  outside the kernel.
- **The merge family** keeps the surviving vertex's row unchanged. Weld, remove
  doubles, point merge, collapse and edge collapse blend no vertex data, and the
  removed vertex's row is freed with it. Collapse moves the survivor to the
  centroid of the merged vertices but leaves its row alone, so the other
  vertices' groups are lost. Two merges are exceptions and write the survivor with
  the vertex-pair blend of §10.4.2: the bridge-loops merge option, at the merge
  factor, and the decimate tool's edge collapse, at a factor taken from the
  survivor's new position.
- **Dissolve** writes the row of each vertex it collapses: the vertex takes every
  layer of the far end of the killed edge (§10.4.2). Where the vertex is then
  deleted, the write leaves nothing observable. It shows where the vertex stays: the
  collapse refuses it, the face join fails, or the joined face still has it as a
  corner ([`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.6). A direct
  call of the collapse with `delete` clear also leaves it. Every other vertex that
  remains keeps its row.
- **Weight readers.** Two tools can read a group's weight: bevel, to scale a
  vertex-only bevel's offset per vertex, and wireframe, to scale thickness. Each
  reads only when its caller passes a group index, and bevel also needs its
  caller to pass the rows. The operator entry points pass no group, so no
  operator reads weights; weighting by group is a modifier feature outside
  kernel scope. The decimate tool weights its collapses from a per-vertex array
  that its modifier extracts from a group, not from the layer. It reaches the layer
  only through the vertex-pair blend.

Everything else that reads or edits group weights, from weight painting and
normalising to the armature and other deform modifiers, is editor, object or
modifier behaviour, out of kernel scope in the same way as §10.2 and §10.3. The
layer itself stays in scope: its copy and blend rules decide the rows every
operator above produces.

#### 10.4.6 Lookup, editing and group removal

The editing structure has no per-row lookup or editing operations. It supplies
only the four layer behaviours. The operations below belong to the object-level
deform library outside it, and they fix what stored order and repeated groups
mean to the rest of the system.

- **Find.** Scan the row in stored order and return the first entry with the
  group, or nothing.
- **Weight lookup.** The found entry's weight, or 0.0 for a non-member or a
  negative group index.
- **Ensure.** Find; when absent, append an entry with weight 0.0 at the end and
  return it.
- **Unchecked add.** Append an entry without looking for the group first. This
  can create a repeated group.
- **Remove one entry.** Move the last entry into the removed slot and shorten
  the row, which reorders it. Removing the only entry frees the array.
- **Clear.** Empty the row.
- **Remove a group from the mesh.** Remove that group's entry from every vertex,
  then decrement every index above the removed one so the indices match the
  shortened name list. The active-group index moves down with them, and the
  layer itself is removed when no groups remain.

Stored order matters only to these operations: find returns the first of two
entries for the same group, and a few editor queries report the first matching
group in row order. No kernel rule reads stored order. An implementation may
store a row in any order, or keyed by group, without changing a kernel result,
provided it reproduces the blend's summation order (§10.4.3) wherever it needs
bit-identical sums.

---

## 11. Derived and cached data: normals and tessellation

Some data is *computed from* the mesh rather than stored as a primary attribute,
and is expensive enough to be worth caching with the same dirty-bit discipline
as index tables (§5):

- **Normals.** Face normals follow from face geometry; vertex normals are
  **angle-weighted** blends of the surrounding unit face normals — each
  incident face contributes its unit normal scaled by the interior corner
  angle the vertex subtends in that face, then the sum is renormalised
  (the Thürmer–Wüthrich scheme; *not* area-weighted). §11.2.1 and §11.2.2 give
  the exact formula.
  **Loop (split) normals** capture
  per-corner normals where shading is discontinuous (sharp edges, custom
  normals), and need a small per-corner "normal space" to encode a custom
  direction relative to the geometric normal. All are derived and dirty-tracked.
- **Tessellation.** An n-gon face must be broken into triangles for display and
  for many geometric queries. The triangulation (a list of corner triples) is
  derived data, cached, and invalidated when topology or positions change.

The principle is the same as §5: compute on demand, cache, invalidate via a
dirty bit. A compatible implementation should treat normals and tessellation as derived
caches with explicit ensure/invalidate, not as primary state that every edit
must maintain. One nuance matters for parity, though: for the *stored
per-element* face and vertex normals, the editing structure itself keeps **no
dirty bit** — the recompute entry points are unconditional sweeps, and the
ensure/invalidate discipline lives in the *caller* (the host application's
edit loop). §11.2.4 spells out that contract and the partial-update fast path
callers use instead of a kernel-side dirty flag. (Loop-normal spaces and
tessellation *do* carry kernel-side dirty state; vert/face normals do not.)

### 11.1 Computing a face's geometric normal (and the zero-area fallback)

A face's geometric normal is derived from its corner positions. The exact
recipe matters for parity because two implementations that compute the normal
differently will disagree on its **direction** and **sign**, and parity tests
compare normals (winding is observable only through them — see
[`operators/SYMMETRIZE.md`](operators/SYMMETRIZE.md) §4.1). Equally important,
and easy to get wrong, is the **degenerate (zero-area) case**: a face whose
corners are collinear or coincident has no well-defined normal, and the result
stored there must match BMesh exactly rather than being left as `NaN` or an
arbitrary axis.

The normal is computed by **arity-specialised cases**, all of which end by
running the *same* normalisation routine (§11.1.4), which is where the
degenerate fallback lives.

The steps of §11.1 and §11.2 reproduce BMesh's stored normals to the last bit
under these conditions: every value is `f32`, every operation rounds on its own
(a multiply and an add are never fused), sums run left to right in the order
written, and `dot` adds its products in the order `x`, `y`, `z`. `a.cross(b)` is
`(a.y*b.z − a.z*b.y, a.z*b.x − a.x*b.z, a.x*b.y − a.y*b.x)`, each product rounded
before the subtraction. An algebraically equal form, such as the negation of
`b.cross(a)`, can give a zero component the other sign. The first
corner is that of the face's first loop. Starting from another corner gives the
same normal up to rounding, but not always the same bits.

#### 11.1.1 Triangle

For a 3-corner face with corners `a`, `b`, `c` (in loop-cycle order), the
unnormalised normal is the cross product of two edge vectors sharing the middle
corner:

```rust
// Unnormalised triangle normal: (a - b) × (b - c).
let raw = (a - b).cross(b - c);
let normal = normalize_or_zero(raw);   // §11.1.4
```

Its length is twice the triangle's area. In exact arithmetic `raw` is the zero
vector when the three corners are collinear; §11.1.4 gives the test that decides
in `f32`.

#### 11.1.2 Quad — the cross of the two *diagonals*

For a 4-corner face, BMesh does **not** average two triangle normals or take an
edge cross product. It takes the cross product of the quad's two **diagonals**:

```rust
// Quad corners c0, c1, c2, c3 in loop-cycle order.
// Unnormalised normal: (c0 - c2) × (c1 - c3) — diagonal 0→2 against diagonal 1→3.
let raw = (c0 - c2).cross(c1 - c3);
let normal = normalize_or_zero(raw);   // §11.1.4
```

This is a deliberate, parity-relevant choice. The diagonal cross gives a single
normal for the *whole* quad that is symmetric in the four corners and matches
the n-gon (Newell) result for planar quads, rather than privileging one
triangulation. It is also why a **zero-area quad whose diagonals happen to be
parallel** (for example a sliver quad with two coincident-corner pairs, where
both diagonals point along the same line) has a zero `raw` in exact arithmetic,
even though some of its edges are non-zero.

#### 11.1.3 General n-gon — Newell's method

For a face with five or more corners, the unnormalised normal is accumulated with **Newell's method**: walk
the loop cycle and, for each consecutive corner pair `(prev, curr)`, add the
"Newell cross" contribution. The **closing pair comes first**: the sum starts
with (last corner, first corner), then takes (first, second), (second, third)
and so on, ending with (second to last, last). All N edges of the polygon
contribute.

The order of the pairs affects only rounding. Adding the closing pair at the end
instead changed the bits of 41,552 normals in a run of 52,964 random faces with
five or more corners. Where a face's area cancels to almost nothing, the normal
can then point another way entirely.

```rust
// Newell accumulation over the loop cycle. `acc` starts at zero.
// For each corner pair (p, c), beginning with (last, first):
acc.x += (p.y - c.y) * (p.z + c.z);
acc.y += (p.z - c.z) * (p.x + c.x);
acc.z += (p.x - c.x) * (p.y + c.y);
// ...then:
let normal = normalize_or_zero(acc);   // §11.1.4
```

The accumulator's length is twice the polygon's projected area; Newell's method
gives a stable normal for non-planar polygons (it is the area-weighted average
of the per-edge contributions). A planar convex polygon reduces to the same
direction the triangle and quad cases give. In exact arithmetic the sum does not
depend on the starting corner, and it is the zero vector when the polygon encloses
zero signed area in every coordinate plane, for example when all corners are
collinear. In `f32` neither holds in general.

A face's **area** (`BM_face_calc_area` in [`BMESH_API.md`](BMESH_API.md)) is half
the length of a separate Newell sum, computed the same way for every number of
corners, triangles and quads included. That sum adds the closing pair last:
(first, second), (second, third) and so on, ending with (last, first). The length
is `sqrt(dot(acc, acc))`, with no small-magnitude guard. Reusing the normal's sum
gives the same area up to rounding, but changed the bits for 7,777 of 20,000 random
faces of 3 to 8 corners.

#### 11.1.4 The normalisation step and the exact zero-area fallback

Every arity case above ends by **normalising the raw/accumulated vector in
place**, and this single routine is where the degenerate result is decided. The
routine guards the small-magnitude case, and scales by the reciprocal of the
length:

```rust
// `v` is the unnormalised normal vector; its squared length (derived
// below via `v.dot(v)`) is what gets tested against the threshold.
// The routine also hands back the length `len`, or 0.0 from the fallback.
// Callers that test it say so; this sketch returns only the vector.
fn normalize_or_zero(v: Vec3) -> Vec3 {
    let len_sq = v.dot(v);              // squared length
    if len_sq > 1.0e-35 {              // threshold is on the SQUARED length
        let inv_len = 1.0 / len_sq.sqrt();  // rounded once here
        v * inv_len                     // unit vector; each product rounds again
    } else {
        Vec3::ZERO                      // <-- the degenerate fallback
    }
}
```

Every normalisation in §11.1 and §11.2 is this routine: the face normal of each
arity, the edge vectors of a corner, the vertex normal's sum and its position
fallback.

The exact rule an implementor must reproduce:

- **Reciprocal.** Compute `1 / len` once, then multiply each component by it.
  Dividing each component by `len` rounds once instead of twice and gives other
  last bits: 47,511 of 92,161 random face normals changed, by at most `1.0e-7`.

- **Signed zero.** Scaling keeps the sign of a zero component, so a stored normal
  can hold `-0.0`. The fallback below writes `+0.0`.

- **Threshold.** The degeneracy test is `dot(v, v) <= 1.0e-35` — a comparison on
  the **squared** length, with the literal threshold `1.0e-35` (single
  precision). This is deliberately far below ordinary float epsilon: it fires
  only for a vector that is genuinely (near-)zero or contains a `NaN` component
  (a `NaN` fails the `> 1.0e-35` test and so takes the fallback branch too). It
  is *not* a "this face is nearly flat" tolerance. For a face the length is twice
  the area, so the limit is a doubled area of about `3.16e-18`: a right triangle
  with sides of `1.7e-9` gets the zero vector and one with sides of `1.8e-9` a unit
  normal.

- **Overflow.** A vector longer than about `1.84e19` has a squared length that
  overflows `f32` to infinity. That passes the test, the reciprocal of the
  infinite length is zero, and every finite component becomes zero. The vector is
  `(0, 0, 0)`, as in the fallback below, but the returned length is infinity. A
  caller that tests the length treats the two cases differently
  ([`operators/BRIDGE_LOOPS.md`](operators/BRIDGE_LOOPS.md) §5.2).

- **Fallback value — direction and magnitude.** When the test fails, the normal
  is set to the **all-zero vector `(0, 0, 0)`**. There is **no fixed-axis
  fallback** (it is *not* `+Z`, not `−Z`, not the un-normalised accumulator).
  The stored magnitude is **zero**, not unit. The function's returned length is
  likewise `0.0`.

Only a computed squared length of at most `1.0e-35` gives the zero normal. A face
whose corners are collinear does not always get it: rounding can leave a small
residual, which normalises to a unit vector in an arbitrary direction. Of 10,000
random faces with every corner exactly on a line through the origin, no triangle
got a non-zero normal, but 3,537 quads and 8,347 pentagons did. Do not test for
collinear corners separately; reproduce the arithmetic and apply the guard.

An implementation without the guard divides a zero vector by its zero length and
stores `NaN`.

A subtle but important consequence for parity comparisons: because the fallback
is the zero vector, it compares equal to its own negation, so the
"normal up to sign" canonicalisation used by [`MESH_COMPARISON.md`](MESH_COMPARISON.md)
treats two degenerate faces as matching regardless of any phantom sign — but
only if both backends produced the zero vector. A `NaN` does *not* compare equal
to `(0, 0, 0)`, so the parity gate correctly reddens when one side fails to
apply the fallback. This is exactly the divergence the welded-strip winding
scaffold in [`operators/SYMMETRIZE.md`](operators/SYMMETRIZE.md) §4.1 surfaces:
the on-plane seam slivers it produces are zero-area quads, identical on both
backends, whose normals must both be `(0, 0, 0)`.

### 11.2 The whole-mesh normals update: sweep structure, cost model, and partial updates

§11.1 pinned *what* a face normal is. This section pins how the **whole-mesh
refresh** is organised — the entry point that freshens every stored face
normal and every stored vertex normal in one call (anchored as
`BM_mesh_normals_update` in [`BMESH_API.md`](BMESH_API.md) §6). Both halves of
its contract are parity-relevant: the *values* it stores (§11.2.1) and the
*performance class* it achieves (§11.2.2). A per-corner `acos` from a math library
stores other vertex normals than BMesh does, by more than rounding, and costs more.
A scatter-with-zero-init accumulation also falls outside BMesh's cost envelope on
the vertex pass.

#### 11.2.1 Two passes: per-face compute, then per-vertex gather

The update is two independent full sweeps, in order:

1. **Face pass.** For every face, recompute the stored face normal from its
   corner positions using the arity-specialised recipe of §11.1 (including
   the zero-area `(0, 0, 0)` fallback of §11.1.4).

2. **Vertex pass.** For every vertex, rebuild the stored vertex normal as the
   **angle-weighted** sum of the incident faces' *stored* normals — the
   Thürmer–Wüthrich scheme already cited in the §11 intro. The pass reads the face normals pass 1 just wrote; it never
   recomputes a face normal itself.

The vertex pass is a per-vertex **gather**, not a per-face/per-loop scatter.
Each vertex walks its own disk cycle of edges; each edge with a radial cycle
contributes the corners (loops) that sit *at this vertex*; each such corner
adds `corner_angle * face_normal` to a local accumulator; the accumulator is
normalised once at the end and stored. Nothing outside the current vertex is
ever written:

```rust
// Vertex pass, one vertex. Face normals are already current (pass 1).
fn vert_normal_recompute(v: Vert) {
    let mut acc = Vec3::ZERO;
    for edge in disk_cycle(v) {
        // Unit vector of `edge`, computed ONCE per disk edge and shared by
        // every corner this edge contributes at `v` (see §11.2.2). Taken in
        // the edge's own canonical endpoint order, not the loop's direction.
        let edge_dir = normalize_or_zero(edge.end_a.pos - edge.end_b.pos);
        for corner in radial_cycle(edge) {
            if corner.vert != v { continue; }
            // The face edge *entering* this corner (the loop-cycle
            // predecessor's edge), also in canonical endpoint order.
            let prev = corner.prev_in_face.edge;
            let prev_dir = normalize_or_zero(prev.end_a.pos - prev.end_b.pos);

            // Interior corner angle. Because both vectors are in canonical
            // edge order rather than loop order, the dot product's sign must
            // be fixed when exactly ONE of the two edges is traversed
            // against its canonical direction by the face's loop cycle:
            let mut dot = prev_dir.dot(edge_dir);
            if corner_runs_against_edge(corner.prev_in_face)
                != corner_runs_against_edge(corner) {
                dot = -dot;
            }
            let weight = acos_approx(-dot);          // ∈ [0, π], see §11.2.2
            acc += weight * corner.face.normal;       // stored normal, pass 1
        }
    }
    v.normal = match try_normalize(acc) {
        Some(unit) => unit,
        // Fallback: wire/isolated vertex, or contributions cancelled, or
        // every incident face was degenerate with normal (0,0,0).
        None => normalize_or_zero(v.pos),   // position as direction-from-origin
    };
}
```

The exact rules an implementor must reproduce:

- **Weight = interior corner angle, per corner.** Every corner contributes
  separately. A vertex with corners in many faces around a non-manifold radial
  fan gets one contribution per corner, and two corners of the *same* face at
  the same vertex (legal in BMesh) contribute twice. There is **no
  deduplication by face**, and the weight is **never face area** — area
  weighting is a different (and divergent) scheme.
- **The angle.** With `in_dir` the unit vector *entering* the corner along the
  loop cycle and `out_dir` the unit vector *leaving* it, the weight is
  `acos(-dot(in_dir, out_dir))` — equivalently the angle between the two face
  edges as seen *from* the corner, in `[0, π]`. The canonical-edge-order +
  sign-fix formulation above computes the same value while letting the
  outgoing edge's vector be shared (§11.2.2).
- **Order of the sum.** Take the disk edges from the vertex's anchor edge and each
  edge's radial loops from the edge's entry loop. Each contribution is
  `weight * normal`, rounded per component, then added. The direction in which an
  edge vector is taken does not change the bits, because negation is exact.
- **Degenerate corner.** A zero-length edge normalises to the zero vector
  (same guard as §11.1.4), making the dot product `0` and the weight the `f32`
  nearest `π/2`. Other passes measure a corner by a chord and give it another
  weight ([`operators/INSET.md`](operators/INSET.md) §8.2.3,
  [`operators/SOLIDIFY.md`](operators/SOLIDIFY.md) §5.2). No corner ever produces
  `NaN`. A face whose stored normal is `(0, 0, 0)` contributes nothing, whatever its
  corner weighs.
- **The fallback is the position, not an axis.** When the accumulated vector
  normalises to zero, the stored vertex normal is the vertex's own
  **position normalised** — the coordinate treated as a direction from the
  origin (and `(0, 0, 0)` if the vertex sits at the origin). It is *not*
  `+Z`, not the zero vector unconditionally, and not the unnormalised
  accumulator. This fires for wire and isolated vertices too: the whole-mesh
  sweep visits *every* vertex, including ones with no faces.

#### 11.2.2 Why the per-corner cost is low (the cost model)

Measured per-corner cost of the vertex pass is on the order of ~10 ns — far
below what a naive transliteration achieves. Three deliberate choices produce
that class; all three are load-bearing for performance parity:

- **Approximate arccos, not the math library's.** The corner angle comes from
  one `sqrt` and a cubic polynomial, which avoids the ~5–10× cost of a libm
  `acos` per corner:

  ```rust
  // All f32. Each constant is the f32 nearest the decimal shown.
  fn acos_approx(x: f32) -> f32 {
      let magnitude = x.abs();
      if !(magnitude < 1.0) {                 // |x| >= 1, or NaN
          return if x < 0.0 { PI } else { 0.0 };
      }
      let gap = 1.0 - magnitude;              // rounds
      let t = 1.0 - gap;                      // exact; not always `magnitude`

      let mut poly = -0.021_640_95;           // t³ coefficient
      poly = 0.077_980_478 + t * poly;        // t²
      poly = -0.213_300_989 + t * poly;       // t
      poly = 1.570_796_326_7 + t * poly;      // constant

      let angle = gap.sqrt() * poly;          // the angle for +|x|
      if x < 0.0 { PI - angle } else { angle }
  }
  ```

  Three steps decide the bits:

  - **Rounding the magnitude.** The polynomial takes `t = 1 - (1 - |x|)`, which is
    `|x|` rounded to a multiple of `2^-24`. That changes nothing for `|x| ≥ 0.5`
    and removes the low bits below it. Using `|x|` directly changes the result for
    9,542,720 of the 2,130,706,434 `f32` inputs in `[-1, 1]`.
  - **Out of range.** Rounding can push the dot product of two unit vectors past
    `±1`. The result is then exactly `0` or the `f32` nearest `π`, as at `±1`.
    A `NaN` gives `0`.
  - **Negative half.** It is `π` minus the result for `|x|`, tested by `x < 0`, so
    `-0.0` takes the positive branch. Both zeros give the `f32` nearest `π/2`.

  The largest error against a double-precision arc cosine, over every `f32` in
  `[-1, 1]`, is `4.517e-5` radians (0.00259°), near `x = -0.9656`. The positive half
  reaches `4.516e-5` near `x = 0.0800`. A closer approximation does not give BMesh's
  normals: the weights differ by more than rounding, and an operator that
  displaces vertices along the normals can magnify the difference.

  These steps match BMesh's own function on every `f32` in `[-1, 1]`. With §11.1
  and §11.2.1 they also gave the bits of all 92,161 face normals and 169,081
  vertex normals of 20,000 random meshes, non-manifold and degenerate ones
  included.

- **One edge-vector per disk edge, no global cache.** Within one vertex's
  gather, the *outgoing* edge's unit vector is computed once per disk edge
  and reused across all radial corners that edge contributes (the loop-cycle
  *predecessor* edge's vector is computed per corner). That amortises to
  roughly **two normalisations (two `sqrt`s) per corner**. Notably, BMesh
  deliberately does **not** cache unit edge-vectors globally or per-face,
  even though each edge's vector ends up recomputed ~4× on grid meshes: the
  store/lookup traffic of a cache was measured *slower* than recomputing,
  and a per-vertex local cache needs spill handling for high-valence
  vertices. An implementation should resist the "obvious" precompute-all-
  edge-vectors optimisation — it is a deoptimisation here.

- **Gather, not scatter.** Because each vertex computes its own normal from
  scratch, there is no zero-the-whole-array pre-pass, no read-modify-write of
  other elements' accumulators, no atomics, and no per-thread partial
  buffers to merge. The accumulator lives in registers until the single
  final normalise-and-store. This is also what makes the pass trivially
  parallel (§11.2.3).

The resulting per-corner budget is approximately: two vector subtractions,
two normalisations, one dot product, one approximate arccos, one
multiply-accumulate. Per-corner costs above that ballpark usually mean one of:
a libm `acos`, a hash/keyed lookup per element access instead of direct
indexing, per-corner face-area computation (the area-weighted trap), or a
scatter-style accumulation.

#### 11.2.3 Threading

Both sweeps parallelise over the element storage pools with a
parallel-for-each, but only past a size gate: threading turns on when the
relevant element count reaches **10 000** (the face pass gates on the *edge*
count, the vertex pass on the *vertex* count; the same constant gates other
mesh-wide sweeps). Below the gate each pass is a plain serial loop.

Two properties make this safe and parity-trivial:

- Each output element (a face's normal, a vertex's normal) is computed
  entirely from *read-only* inputs (positions, and in the vertex pass the
  already-finished face normals) and written exactly once by exactly one
  task. There is no reduction across tasks, so there is **no
  floating-point-ordering nondeterminism**: serial and parallel runs are
  bit-identical.
- The two passes are separated by a full barrier (pass 2 starts only after
  pass 1 finishes), so the vertex pass always sees finished face normals.

A compatible implementation should therefore treat the serial loop as the
*semantic* and threading as an optional wrapper. In an embedded/serial build
(such as this project's oracle build, which compiles without a task
scheduler) the same algorithm runs serially and scales linearly in corner
count, which matches observation; equivalence testing never needs to model
threads.

#### 11.2.4 No skip-if-clean: the caller-side ensure contract and the partial-update fast path

The whole-mesh update is **unconditional**. It consults no dirty bit, takes
no "already clean" early-out, and repeat calls cost the same as first calls
(observable, and confirmed by the entry point's structure: it is exactly the
two sweeps of §11.2.1, nothing else). The editing structure keeps **no
normals-dirty flag for vert/face normals at all** — its kernel-side dirty
state covers index tables (§5) and loop-normal spaces, not the stored
per-element normals. So the §11-intro "ensure/invalidate" discipline is
implemented by *callers*, and a compatible implementation must mirror that
contract: the kernel recomputes everything every call; avoiding work is the
caller's job. One such caller is built into the operator framework: the refresh
an outermost flagged operator gets on return (§11.3). The two caller patterns
worth knowing outside it:

- **Edit-loop pattern.** After a topology- or geometry-changing edit, the
  host application calls the full update once (typically bundled with
  retessellation) before the data is read again. Idempotent re-calls are
  wasted work but harmless and semantics-free.

- **Interactive-transform pattern — the real fast path.** During a drag, the
  geometry changes every frame but the *affected region* is fixed, so the
  host builds an **affected set** once and re-runs a **partial update**
  against it every frame (anchored as `BM_mesh_normals_update_with_partial`
  / `BM_mesh_partial_create_from_verts` in [`BMESH_API.md`](BMESH_API.md)
  §6). The construction rule, from a caller-supplied vertex mask:

  1. *Faces:* every face with at least one masked vertex (found by walking
     each masked vertex's disk and radial cycles).
  2. *Vertices:* every vertex of every face collected in step 1 — a
     **superset of the mask**, because a recomputed face normal perturbs the
     vertex normals of *all* that face's corners, masked or not.

  The partial entry then runs the *same* per-face and per-vertex routines of
  §11.2.1, restricted to those two lists (chunked parallel-for over the
  lists, so partial updates thread even when the lists are small fractions
  of a huge mesh). Because the per-element routines are identical, a partial
  update over the affected set produces bit-identical normals to a full
  sweep — the affected-set rule above is exactly the dependency closure of
  the masked vertices.

  Two refinements exist for rigid motions, where faces whose vertices *all*
  move identically keep their normals: a **single-group** variant collects
  only faces with both masked and unmasked vertices (the boundary band of a
  translated region), and a **multi-group** variant generalises to several
  rigid groups moving differently (e.g. axis-mirrored transforms), collecting
  faces that straddle group boundaries. Both shrink the face list — and with
  it the vertex list — to the band where normals can actually change.

  The affected set is built once per drag (not per frame) and reused; its
  construction walks the mesh once, so building it for a single update is a
  net loss. It holds element references, so it is invalidated by any
  topology change.

- **External-buffer variant.** A third entry computes vertex normals into a
  caller-supplied array from caller-supplied coordinates and face normals
  (anchored as `BM_verts_calc_normal_vcos` in [`BMESH_API.md`](BMESH_API.md)
  §6) using the same accumulation rule, leaving the stored normals
  untouched — used to evaluate alternate coordinate sets (shape keys, §10.3)
  without dirtying the mesh.

#### 11.2.5 Single-element refreshers and their divergent fallbacks

Besides the mesh-wide sweeps, three local refreshers exist for operators that
fix up normals around a small edit (anchors in [`BMESH_API.md`](BMESH_API.md)
§6):

- **Single face** (`BM_face_normal_update`): recompute one face's stored
  normal per §11.1.
- **Single vertex** (`BM_vert_normal_update`): recompute one vertex's stored
  normal from the *current* stored face normals, with the same per-corner
  angle weighting as §11.2.1 — here the corner's two edge vectors are taken
  directly in loop order (entering / leaving the corner), no canonical-order
  sign fix needed. The `_all` variant (`BM_vert_normal_update_all`)
  additionally refreshes each incident face's normal first — note it does so
  *per corner encountered*, so a face shows up once per corner it
  contributes; correct but redundant, and **not** the whole-mesh sweep's
  cost model.
- **Single edge** (`BM_edge_normals_update`): refresh the radial cycle's face
  normals, then both endpoint vertex normals.

One genuine behavioural divergence to mirror carefully: the **fallback for an
empty/cancelled accumulation differs by entry point**. The whole-mesh and
partial vertex passes fall back to the *normalised position* (§11.2.1); the
single-vertex refreshers instead leave the **zero vector** (they zero the
accumulator and simply never normalise when no corner contributed). A wire
vertex therefore ends up with `normalize(position)` after a whole-mesh update
but `(0, 0, 0)` after a single-vertex refresh. Parity tests must compare
like-for-like entry points.

### 11.3 The operator framework's normals refresh on return

Each operator definition (§8) carries a set of type flags, and one of them asks
for a normals refresh. When an operator with that flag is run through the
operator framework as the outermost operator on the mesh, the framework
runs the whole-mesh normals update of §11.2 once, after the operator's body
returns and before the caller reads the result: every face's stored normal is
recomputed from its corners (§11.1), then every vertex's from the refreshed
face normals (§11.2.1). Hidden elements are included, and so are faces the
operator never touched. The same step marks every loop-normal space dirty
(§11).

Three cases get no refresh:

- **A nested operator.** An operator run from inside another operator's body
  (the inner run pushes a second tool-flag layer, §7) never refreshes on its
  own return, whatever its flag. The outermost operator's flag alone decides,
  at the end of the outermost run. So inside an operator's body, faces built by
  a nested call keep whatever stored normal the construction gave them.
- **A direct primitive call.** The Euler operators
  ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8) and the composed
  helpers built on them (the face join and edge rotate of §9 there, the face
  split) are not operators and never trigger the refresh. Each one's own rule
  for the stored normal is what the caller sees.
- **An operator without the flag**, listed below.

The refresh makes the stored normals at an operator's output the computed ones,
whatever the body left in them. A stored normal set inside the body, for
example the one the face join copies from its first face, is observable only
in an operator without the flag, in a nested run, or in the body's own reads
before it returns (join-triangles' §6.3 re-scoring is one,
[`operators/JOIN_TRIANGLES.md`](operators/JOIN_TRIANGLES.md)).

Which operators covered by these guides carry the flag:

| Refresh on return | Operators |
|---|---|
| yes | `beautify_fill`, `bevel`, `bisect_edges`, `bisect_plane`, `bridge_loops`, `collapse`, `connect_vert_pair`, `connect_verts`, `connect_verts_concave`, `connect_verts_nonplanar`, `contextual_create`, `convex_hull`, `create_circle`, `create_cone`, `create_cube`, `create_grid`, `create_icosphere`, `create_uvsphere`, `delete`, `dissolve_degenerate`, `dissolve_edges`, `dissolve_faces`, `dissolve_limit`, `dissolve_verts`, `duplicate`, `edgeloop_fill`, `edgenet_fill`, `extrude_discrete_faces`, `extrude_edge_only`, `extrude_face_region`, `face_attribute_fill`, `flip_quad_tessellation`, `grid_fill`, `holes_fill`, `inset_individual`, `inset_region`, `join_triangles`, `mirror`, `offset_edgeloops`, `pointmerge`, `poke`, `recalc_face_normals`, `remove_doubles`, `reverse_faces`, `rotate`, `rotate_edges`, `scale`, `smooth_laplacian_vert`, `smooth_vert`, `solidify`, `spin`, `split`, `split_edges`, `subdivide_edges`, `subdivide_edgering`, `symmetrize`, `transform`, `translate`, `triangle_fill`, `triangulate`, `unsubdivide`, `weld_verts`, `wireframe` |
| no | `average_vert_facedata`, `collapse_uvs`, `create_vert`, `edgenet_prepare`, `extrude_vert_indiv`, `find_doubles`, `planar_faces`, `pointmerge_facedata`, `region_extend`, `reverse_colors`, `reverse_uvs`, `rotate_colors`, `rotate_uvs` |

The refresh covers the mesh the operator runs on. `duplicate` into another mesh leaves that
mesh's stored normals alone ([`operators/DUPLICATE.md`](operators/DUPLICATE.md) §8.5.4).

`planar_faces` moves vertices but has no flag. It uses each face's stored
normal from before the call as the normal of the plane it flattens toward, on
every iteration, and writes no stored normal. Every face or vertex it moves
therefore returns with a stale stored normal.

The framework does not refresh normals before the body runs. A body that reads
a stored normal reads what the caller left, and a face or vertex created
without an example and never refreshed stores the zero vector. These operators
read the stored normals of their input in the body:

| Operator | Stored normals read | Where |
|---|---|---|
| `bevel` | face and vertex | [`operators/bevel/07-05-terminal-endpoint.md`](operators/bevel/07-05-terminal-endpoint.md), [`07-06-02-offset-line-meet.md`](operators/bevel/07-06-02-offset-line-meet.md), [`07-09-edge-offset-type.md`](operators/bevel/07-09-edge-offset-type.md), [`08-03-01-cutoff-fill.md`](operators/bevel/08-03-01-cutoff-fill.md), [`08-08-loop-slide.md`](operators/bevel/08-08-loop-slide.md), [`08-09-00-miters.md`](operators/bevel/08-09-00-miters.md) |
| `bisect_plane`, `symmetrize` | face, for a face with more than two seam corners | [`operators/BISECT_PLANE.md`](operators/BISECT_PLANE.md) §7 |
| `connect_vert_pair` | vertex; face in the fallback | [`operators/CONNECT_VERT_PAIR.md`](operators/CONNECT_VERT_PAIR.md) §3.3 |
| `connect_verts` (`check_degenerate`), `connect_verts_nonplanar` | face (for `connect_verts_nonplanar`, the input faces only) | [`operators/CONNECT_VERTS.md`](operators/CONNECT_VERTS.md) §5.2, [`operators/CONNECT_VERTS_NONPLANAR.md`](operators/CONNECT_VERTS_NONPLANAR.md) §3.3 |
| `connect_verts_concave` | face | [`operators/CONNECT_VERTS_CONCAVE.md`](operators/CONNECT_VERTS_CONCAVE.md) §3.1 |
| `dissolve_edges` (`use_verts`) | vertex | [`operators/DISSOLVE_EDGES.md`](operators/DISSOLVE_EDGES.md) §5.2.2 |
| `dissolve_limit` | face | [`operators/DISSOLVE_LIMIT.md`](operators/DISSOLVE_LIMIT.md) §5.1, §6.1, §6.3 |
| `extrude_face_region` (`use_dissolve_ortho_edges`) | face | [`operators/EXTRUDE.md`](operators/EXTRUDE.md) §7.1 |
| `inset_individual`, `inset_region` | face; vertex for region-interior verts | [`operators/INSET.md`](operators/INSET.md) §4.3, §5.7, §8, §10 |
| `join_triangles` | face | [`operators/JOIN_TRIANGLES.md`](operators/JOIN_TRIANGLES.md) §4.3, §6.3 |
| `planar_faces` | face | above |
| `poke` | face | [`operators/POKE.md`](operators/POKE.md) §4.1, §6.1 |
| `recalc_face_normals` | face, for every face of a component that has an input face | [`operators/RECALC_FACE_NORMALS.md`](operators/RECALC_FACE_NORMALS.md) §3, §5.1 |
| `solidify` | face | [`operators/SOLIDIFY.md`](operators/SOLIDIFY.md) §4, §5 |
| `subdivide_edges` (`smooth`, `fractal`) | vertex | [`operators/SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) §9.1.1 |
| `subdivide_edgering` (`SURFACE`) | face | [`operators/SUBDIVIDE_EDGERING.md`](operators/SUBDIVIDE_EDGERING.md) §6.2.3 |
| `triangle_fill` | vertex, in the degenerate fallback | [`operators/TRIANGLE_FILL.md`](operators/TRIANGLE_FILL.md) §3 |
| `triangulate` | face, for faces of five or more corners | [`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md) §2, §3.1, §7.5 |
| `wireframe` | face and vertex | [`operators/WIREFRAME.md`](operators/WIREFRAME.md) §4.2, §4.3, §5.2, §6.1 |

Any operator that interpolates a corner at an interior point of a source face
also reads that face's stored normal, through the projection of §10.1.1.
`offset_edgeloops` does so through its n-point face split, but its new corners
coincide with existing ones, so the projection changes the result only if the
flattened outline touches itself there
([`operators/OFFSET_EDGELOOPS.md`](operators/OFFSET_EDGELOOPS.md) §7).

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

  **Default values.** The default belongs to the layer's type. It is the same for a
  vertex, an edge, a corner and a face, and the layer's name and role do not change it:

  | Layer type | Default |
  |---|---|
  | Byte colour | white with full alpha: 255 in all four channels |
  | Float colour | white with full alpha: 1.0 in all four channels |
  | Quaternion, 4×4 matrix | the identity |
  | Float, float vector (UVs included), 8-bit and 32-bit integer, integer vector | 0 |
  | Boolean | false |
  | String | empty |

  Every element created without an example gets these values. A layer added to a mesh
  gives them to the elements that are already there. An implementation that fills new
  attribute blocks with zero bytes therefore gets colours, quaternions and matrices
  wrong.

  > **Test status.** BMesh was run for byte and float colour on all four kinds of
  > element, both for a layer added to existing elements and for elements made later.
  > The rows for quaternions, matrices and integer vectors are from reading.
  > `colour_layer_default.rs` in `bmesh-compat-tests` has the two colour types on
  > elements made in fresh and in used slots, on a layer added later, on copies into
  > another mesh, and after eight operators.
  > `grid_fill_new_edges_and_faces_start_white_in_a_colour_layer` has them after
  > grid fill.

  **Create-from-example.** Default-initialisation of the block is the *no-example*
  case. Every creation primitive also accepts an optional **example element of the
  same domain**, and when one is given the new element's attribute block is a
  **copy of the example's** rather than the layer defaults — the same facility a
  face-construction primitive uses for its template face
  ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §10), available on
  vertices and edges too. This is not a convenience wrapper over "create, then
  copy": it is the initialisation, and an operator that needs it (bevel mints every
  new vertex from the beveled corner — [`operators/BEVEL.md`](operators/BEVEL.md)
  §5.2.1) cannot get the same result by patching afterwards without duplicating the
  layer walk.

  **What the example copy carries, exactly.** More than the attribute block, and
  the surplus is load-bearing:

  - **Every per-domain customdata layer**, verbatim (§9). The one exception is the
    **shape-key origin-index** layer, which is *reset* to "no original" rather than
    copied, because the new element has no counterpart in the base mesh (§10.3).
  - **All header flags except the selection bit(s)** (§6). The destination keeps
    its *own* selection state — which, on a freshly-created element, means it comes
    out **unselected** however selected the example was — and takes **every other**
    header flag from the example: hidden, smooth, seam, and the general-purpose
    **tag**. This is the opposite of the intuitive "flags are not attributes, so
    they are not copied" reading, and it is the single easiest thing to get wrong
    here.
  - **The cached normal** (§11) on vertices and faces, and on a face additionally
    the **material slot**. Neither is a customdata layer, and both ride along.

  > **The tag bit rides along — and that has teeth.** Many operators use the tag
  > flag as a work-marker on the elements they are processing, then finish with a
  > sweep that acts on ("kill every tagged vertex", "rebuild every tagged face") or
  > harvests its outputs from ("return every tagged face") exactly the tagged set.
  > An operator that *mints new elements from a tagged example* mints them
  > **already tagged**, whether it meant to or not.
  >
  > The duty this creates is **not** a blanket "always clear the tag on anything you
  > create from an example" — plenty of operators deliberately want the carried tag,
  > and some deliberately *set* it. The duty is per-domain and per-sweep:
  >
  > > **An operator whose end-of-run sweep or output harvest keys on the tag must
  > > ensure that, for every element it mints from an example, the tag state that
  > > element ends up in is the state that sweep expects.**
  >
  > Bevel is the worked case, and it is worked *differently in each domain*, which
  > is exactly why the blanket rule would be wrong:
  >
  > - **Vertices** — its end-of-run sweep is "kill every tagged vertex", and it
  >   mints every new vertex with the beveled corner `v` (tagged) as the example. So
  >   it **clears** the tag on each new vertex at the point of creation, and only
  >   then can the sweep safely free `v` and its peers
  >   ([`operators/BEVEL.md`](operators/BEVEL.md) §5.2.1). Symmetrically, it must
  >   *clear* the tag on any selected vertex it declines to bevel, or the same sweep
  >   deletes it (`BEVEL.md` §2.1).
  > - **Faces** — it **sets** the tag on every bevel face it mints, because that is
  >   how those faces reach the face output; and it **clears** it on every original
  >   face it rebuilds, because those are deliberately withheld (`BEVEL.md` §6.3).
  > - **Edges** — it does neither: a new edge minted from an original example simply
  >   carries the example's tag across, and that is the intended behaviour.
  >
  > A reader who applies "always clear" uniformly changes bevel's face and edge
  > outputs. Read the sweep first, then decide what each domain's mints owe it.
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
  smooth, and two general-purpose tags), as opposed to a transient tool flag.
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
