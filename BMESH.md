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
- **Poke (fan-triangulate a face)** — the new centre vertex and the spawned
  triangles' centre loops are resampled from the face's corners at the centre
  point by the polygon-interior resample of §10.1 (which collapses to a uniform
  average only when the centre is the centroid of a regular polygon); every
  spawned triangle copies the source face's data; each triangle's two perimeter
  loops copy the corresponding original corner loops.

A useful refinement is a per-layer **interpolation policy** — linear blend,
nearest-source, copy-first, or none — chosen to match each attribute's meaning
(linear for continuous floats; nearest or copy-first for indices, ids, and
strings that cannot be averaged). This keeps interpolation correct without the
operator needing to know each layer's semantics.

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

The polygon and the query point are first flattened to 2D. The projection is
the **axis-dominant** projection of the source face's stored normal: pick the
axis (x, y, or z) along which the normal's component is largest in magnitude,
and drop that axis, keeping the other two as the 2D coordinates (with a fixed
handedness so the projection is orientation-stable). Equivalently, the face's
normal selects a 3×3 axis matrix that maps a 3D position to its 2D projected
coordinate; the same matrix is applied to every source corner and to the query
point. See [`operators/INSET.md`](operators/INSET.md) §4.5 for where inset
captures this matrix in its snapshot.

The projection need not be metrically faithful — it only has to be a consistent
affine flattening shared by the corners and the query point — because the weight
formula below is invariant to the in-plane affine frame up to the boundary-case
tolerances. Two implementations that choose the same dominant axis produce
identical 2D coordinates and therefore identical weights; an implementation that
chooses a *different* dominant axis (only possible when two normal components are
near-equal in magnitude) can produce weights that differ within float tolerance,
which is why parity is stated up to tolerance rather than bit-for-bit.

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
fn half_tan(d_a: Vec2, d_b: Vec2) -> f64 {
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
    // 1. spoke vectors and their lengths
    let d: Vec<Vec2> = p.iter().map(|&pi| pi - q).collect();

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
    for i in 0..n {
        let prev = (i + n - 1) % n;          // edge (i-1, i) ends at i
        let r_i = d[i].length() as f32;
        // on-corner (q == p[i]) is handled by the §10.1.3 short-circuit
        // before this runs; the r_i == 0 branch here is only a
        // divide-by-zero guard, not the on-corner identity itself.
        let wi = if r_i == 0.0 { 0.0 } else { ((ht_edge[prev] + ht_edge[i]) / r_i as f64) as f32 };
        w[i] = wi;
        total += wi;
    }

    // 4. normalise to a partition of unity
    if total != 0.0 {
        for wi in &mut w { *wi /= total; }
    }
    w
}
```

The two halves are: a per-edge `tan(half-angle)` term, and a `1/r[i]`
radial-falloff term. The corner weight folds in the half-tangents of *both*
incident edges because each interior edge contributes to the two corners it
joins. After accumulation the weights are normalised to sum to one, giving a
true partition of unity — so blending corner values that are all equal returns
that value unchanged, and blending positions returns the query point itself when
the point is inside a convex polygon.

Numerical notes that matter for parity:

- **The half-tangent accumulation should be done in `f64`.** A query point that
  lands outside the polygon's bounds (which happens for `BOUNDS`-mode poke
  centres and for some post-displacement inset corners) makes nearly-collinear
  spokes whose `f32` cross products lose all precision; doubles keep the result
  meaningful. The final normalised weights are stored back as `f32`.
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
polygon's boundary, and an exact result is substituted in two cases, tested per
corner as the corners are walked (with an epsilon scaled by the largest
coordinate magnitude seen, so the tolerance tracks the data's scale):

- **On a corner.** If `q` coincides with corner `i` (its spoke length `r[i]`
  falls below the epsilon), the weight vector is all zeros except `w[i] = 1`.
  The resampled value is exactly corner `i`'s value. This is the **identity
  guarantee that an unmoved corner rebakes to its own value**: in inset's
  `use_interpolate` rebake, a face corner that the offset solver did not move is
  still at its snapshot position, so the query point equals its own original
  projected corner and this branch returns that corner's stored attributes
  byte-for-byte (no float drift). Faces all of whose corners are unmoved
  therefore rebake to an exact copy of their snapshot — the "identity rebake"
  noted in [`operators/INSET.md`](operators/INSET.md) §7.
- **On an edge.** If `q` lies on the segment between corners `i` and `i+1`
  (its squared distance to that segment falls below the epsilon squared) without
  coinciding with either endpoint, the weight vector is all zeros except for a
  **linear blend between the two segment endpoints**: `w[i] = 1 - t`,
  `w[i+1] = t`, where `t` is the clamped projection parameter of `q` along the
  segment (`t = 0` at corner `i`, `t = 1` at corner `i+1`). This makes the
  resample reduce to ordinary edge-linear interpolation on the boundary, which
  is what keeps attributes continuous across a shared edge between two faces
  resampled independently.

The boundary tests are applied as the walk proceeds and short-circuit the rest
of the accumulation the moment one fires; only one boundary case can apply to a
given query point. When neither fires, the smooth interior formula of §10.1.2 is
used and normalised.

#### 10.1.4 Composing with the per-layer policy

The weight vector from §10.1.2/§10.1.3 is a fixed-arity blend descriptor: `n`
source corners and `n` weights summing to one. It is handed to the *same*
per-layer interpolation machinery described above — each layer blends its `n`
source values by these weights according to its own policy:

- **Linear-policy layers** (UVs, vertex colours, masks, generic float layers)
  take the weighted sum of the source corner values. This is the case the
  mean-value weights are designed for and the one parity tests exercise.
- **Non-blendable layers** (integer ids, material-index-like layers, string
  layers) ignore the fractional weights and fall back to their copy/nearest
  policy — typically copying the dominant source corner. An operator that
  resamples such a layer at an interior point must not produce a fractional
  value for it.

Because the weight vector is computed once per query point, the per-loop layers
and the per-vertex layers of the same query corner are blended by the *identical*
weight vector — the loop-domain attributes of the face's corners and the
vertex-domain attributes of the face's corner vertices both resolve at the same
2D point. This is why inset's snapshot records both a per-loop block and a
per-vertex block per corner (§4.5): one weight solve drives both blends.

The upshot for an implementor: to reproduce BMesh's resampled UVs lane-for-lane,
match (a) the axis-dominant projection choice, (b) the mean-value weight formula
including the `f64` half-tangent accumulation and the signed cross product, and
(c) the two boundary short-circuits. Get those three right and a face whose
corners moved by an inset will carry exactly BMesh's blended attributes at the
new corners, and a face whose corners did not move will rebake to an exact copy.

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
§3.3 governs exactly this). Operators that compose these hooks include poke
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
carrying exactly this caveat — its reverse-sweep would run the multires flip at
default, but with no displacement-grid model there is nothing to flip and nothing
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

---

## 11. Derived and cached data: normals and tessellation

Some data is *computed from* the mesh rather than stored as a primary attribute,
and is expensive enough to be worth caching with the same dirty-bit discipline
as index tables (§5):

- **Normals.** Face normals follow from face geometry; vertex normals are
  **angle-weighted** blends of the surrounding unit face normals — each
  incident face contributes its unit normal scaled by the interior corner
  angle the vertex subtends in that face, then the sum is renormalised
  (the Thürmer–Wüthrich scheme; *not* area-weighted). See
  [`operators/SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) §9.1.5 for
  the exact formula, since the smooth-subdivide bulge depends on it.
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
must maintain.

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
degenerate fallback lives:

#### 11.1.1 Triangle

For a 3-corner face with corners `a`, `b`, `c` (in loop-cycle order), the
unnormalised normal is the cross product of two edge vectors sharing the middle
corner:

```rust
// Unnormalised triangle normal: (a - b) × (b - c).
let raw = (a - b).cross(b - c);
let normal = normalize_or_zero(raw);   // §11.1.4
```

Its length is twice the triangle's area, so `raw` is the zero vector exactly
when the three corners are collinear (zero area).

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
both diagonals point along the same line) produces a zero `raw` and falls
through to the degenerate path — even though some of its edges are non-zero.

#### 11.1.3 General n-gon — Newell's method

For a face with five or more corners (and as the general fallback for any
arity), the unnormalised normal is accumulated with **Newell's method**: walk
the loop cycle and, for each consecutive corner pair `(prev, curr)`, add the
"Newell cross" contribution. The pair sequence **wraps around** the cycle, so
the closing pair — the last corner paired with the first — is included and all
N edges of the polygon contribute to the accumulator.

```rust
// Newell accumulation over the loop cycle. `acc` starts at zero.
// For each consecutive corner pair (p, c) around the face:
acc.x += (p.y - c.y) * (p.z + c.z);
acc.y += (p.z - c.z) * (p.x + c.x);
acc.z += (p.x - c.x) * (p.y + c.y);
// ...then:
let normal = normalize_or_zero(acc);   // §11.1.4
```

The accumulator's length is twice the polygon's projected area; Newell's method
gives a stable normal for non-planar polygons (it is the area-weighted average
of the per-edge contributions) and is robust to the choice of starting corner.
A planar convex polygon reduces to the same direction the triangle and quad
cases give. The accumulator is the zero vector exactly when the polygon encloses
zero signed area in every coordinate plane — i.e. all corners collinear or
coincident.

#### 11.1.4 The normalisation step and the exact zero-area fallback

Every arity case above ends by **normalising the raw/accumulated vector in
place**, and this single routine is where the degenerate result is decided. The
routine is *not* a naive divide-by-length; it guards the small-magnitude case
explicitly:

```rust
// Normalise `v` in place, returning the pre-normalisation length.
// `v` is the unnormalised normal vector; its squared length (derived
// below via `v.dot(v)`) is what gets tested against the threshold.
fn normalize_or_zero(v: Vec3) -> Vec3 {
    let len_sq = v.dot(v);              // squared length
    if len_sq > 1.0e-35 {              // threshold is on the SQUARED length
        let len = len_sq.sqrt();
        v / len                         // unit vector
    } else {
        Vec3::ZERO                      // <-- the degenerate fallback
    }
}
```

The exact rule an implementor must reproduce:

- **Threshold.** The degeneracy test is `dot(v, v) <= 1.0e-35` — a comparison on
  the **squared** length, with the literal threshold `1.0e-35` (single
  precision). This is deliberately far below ordinary float epsilon: it fires
  only for a vector that is genuinely (near-)zero or contains a `NaN` component
  (a `NaN` fails the `> 1.0e-35` test and so takes the fallback branch too). It
  is *not* a "this face is nearly flat" tolerance — a face with any measurable
  area passes it and is normalised normally.

- **Fallback value — direction and magnitude.** When the test fails, the normal
  is set to the **all-zero vector `(0, 0, 0)`**. There is **no fixed-axis
  fallback** (it is *not* `+Z`, not `−Z`, not the un-normalised accumulator).
  The stored magnitude is **zero**, not unit. The function's returned length is
  likewise `0.0`.

This is the load-bearing detail. A zero-area face — a collinear triangle, a
sliver quad with parallel diagonals, a degenerate n-gon — ends up with the
face normal `(0, 0, 0)`. An implementation that instead computes
`raw.normalize()` directly will produce `NaN` for these faces (dividing the zero
vector by its zero length), which diverges from BMesh on every degenerate face.
The fix is to mirror the guard above: test the squared length against
`1.0e-35` and store `(0, 0, 0)` when it fails.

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
