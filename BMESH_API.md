# The BMesh API: low- and mid-level reference

This document lays out the shape and behaviour of Blender's BMesh API at the
low (kernel / Euler) and mid levels, expressed as Rust pseudocode. It builds on
two companion documents:

- [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) — the radial-edge data
  structure and the Euler operators that mutate it (the *what* of the topology
  surgery).
- [`BMESH.md`](BMESH.md) — the engineering layer BMesh adds (pooled storage,
  flags, the slot-based operator interface, custom data, index tables,
  iteration).

The scope here is the bmesh API call surface: the functions, macros, and
iteration constructs that high-level operators are built from, described
precisely enough to (a) build a compatibility layer that maps these calls onto
another radial-edge mesh implementation, and (b) help understand and port BMesh
operator algorithms onto such an implementation. Higher-level operators
themselves (the `BMO_*` operator framework and the individual modeling
operators) are the subject of separate documentation and are only pointed to
here.

---

## 1. Conventions and scope

**Pseudocode.** Every function and macro is given a Rust-flavoured signature and
a behaviour description. The signatures keep BMesh's real names (`BM_*`,
`bmesh_kernel_*`, `BM_ITER_*`, `BMW_*`) which may help with interpreting and
understanding BMesh's operator algorithms (written against the C API) but
there's currently not enough detail that would make it possible to fully
replicate the C API / ABI in case your goal was to build a fully-compatible
drop-in replacement for BMesh. Parameter names are chosen to be descriptive
(`position`, `template`, `near_endpoint`, `delete`, `cuts`) rather than to
mirror the short Blender source conventions, but short single-letter names (`v`,
`e`, `f`, `l`) are often used for the four element domains.

C out-parameters are rendered as additional tuple return values.  The leading
`BMesh *` argument becomes `mesh: &mut Mesh` (or `&Mesh` for read-only calls).

**Elements as opaque handles.** The four element pointers are modelled as opaque
handle types — they correspond one-to-one to the elements of
`RADIAL_EDGE_STRUCTURE.md`:

```rust
struct Mesh;   // BMesh — the whole mesh

type Vert;     // BMVert
type Edge;     // BMEdge
type Loop;     // BMLoop  (one face corner; the connective element)
type Face;     // BMFace

/// Many APIs accept "any element". The element kind is carried by a header
/// type tag (vert / edge / loop / face); a handle that may be any of them:
enum Elem { Vert(Vert), Edge(Edge), Loop(Loop), Face(Face) }
```

The internal field layout is not described here (see `BMESH.md` §3–4); only
the public accessor surface (§2) is.

**What is in scope:** element accessors; creation/deletion; kernel/Euler
functions; mid-level topology functions; representative queries; iteration
macros and the iterator API; key connectivity walkers; flags / marking /
selection; index and table management; representative custom-data access and
interpolation hooks.

**What is deferred** (with a list of the relevant entry points given at each
site so a port knows what it will eventually need): the `BMO_*` operator
framework and the catalogue of modeling operators; the Euler *surgery* details
(in `RADIAL_EDGE_STRUCTURE.md` §8); the exhaustive query and custom-data
catalogues (only a porting-relevant subset appears here).

---

## 2. Element handles and accessors

The accessors are cheap, near-constant-time reads. They are the vocabulary every
higher function and every ported algorithm is written in. Each maps directly to
a field or trivial walk of the radial-edge structure
(`RADIAL_EDGE_STRUCTURE.md` §4).

The names `any_edge` / `any_loop` / `first_loop` are historical and **misleading**:
each returns one *specific* stored element — the cycle's entry — and which one it
is is observable. See the note under §7's walks, and
[`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §6.2 and §6.5 for the seat /
re-seat rules. Never treat them as "pick any".

```rust
impl Vert {
    fn position(&self) -> Vec3;       // coordinates
    fn normal(&self) -> Vec3;         // cached normal (derived data; BMESH.md §11)
    /// The vertex's stored disk-cycle entry — its *disk anchor* (BMesh: `v.e`).
    /// NOT "any" edge: normally the earliest-attached surviving incident edge
    /// (§7, `EdgesOfVert`, gives the exceptions). None if isolated.
    /// (RADIAL_EDGE_STRUCTURE.md §6.5.)
    fn any_edge(&self) -> Option<Edge>;
}

impl Edge {
    fn verts(&self) -> [Vert; 2];        // the two endpoints
    /// The edge's stored radial-cycle entry (BMesh: `e.l`). NOT "any" loop, and
    /// NOT in general the first or the last loop attached: it is the pointer the
    /// append and removal rules of RADIAL_EDGE_STRUCTURE.md §6.5 leave behind.
    /// None if wire.
    fn any_loop(&self) -> Option<Loop>;
}

impl Loop {
    fn vert(&self) -> Vert;        // the vertex this corner sits at
    fn edge(&self) -> Edge;        // the edge this loop runs along
    fn face(&self) -> Face;        // the owning face
    fn next(&self) -> Loop;        // next loop around the face (loop cycle)
    fn prev(&self) -> Loop;        // previous loop around the face
    fn radial_next(&self) -> Loop; // next loop around the edge (radial cycle)
    fn radial_prev(&self) -> Loop; // previous loop around the edge
}

impl Face {
    fn len(&self) -> usize;        // number of sides == loop-cycle length
    /// The face's stored loop-cycle entry — its *loop head* (BMesh: `f.l_first`).
    /// NOT "any" corner: seated on the first listed vertex's corner at creation
    /// and moved only by rule (RADIAL_EDGE_STRUCTURE.md §4.2). Fan triangulation
    /// and `flip_quad_tessellation` read it back.
    fn first_loop(&self) -> Loop;
    fn normal(&self) -> Vec3;      // cached normal
}

/// Header accessors available on every element kind (see §8 for flags,
/// §9 for index):
impl Elem {
    fn kind(&self) -> ElemKind;    // vert / edge / loop / face
}
```

A compatibility layer implements these as thin wrappers over the backing
structure's own accessors. Everything below is expressed in terms of them.

---

## 3. Creation and deletion

Creation allocates an element and splices it into the cycles it participates in;
deletion ("kill") removes it and cascades to its dependents
(`RADIAL_EDGE_STRUCTURE.md` §8 lists the cycle surgery; `BMESH.md` §13 covers
the lifecycle).

```rust
/// Create a loose vertex at `position`. `template`, if given, donates header
/// flags and custom-data values to the new vertex.
fn BM_vert_create(mesh: &mut Mesh, position: Vec3, template: Option<Vert>,
                  flags: CreateFlags) -> Vert;

/// Create an edge between `v1` and `v2`. With `NO_DOUBLE` set, an existing
/// edge between the two vertices is returned instead of a duplicate. Requires
/// `v1 != v2` on both paths (see the distinct-endpoints note below).
fn BM_edge_create(mesh: &mut Mesh, v1: Vert, v2: Vert, template: Option<Edge>,
                  flags: CreateFlags) -> Edge;

/// Create a face from an ordered loop of vertices plus the edges connecting
/// consecutive pairs. `verts[i]`–`verts[i+1]` must be spanned by `edges[i]`.
fn BM_face_create(mesh: &mut Mesh, verts: &[Vert], edges: &[Edge],
                  template: Option<Face>, flags: CreateFlags) -> Face;

/// Create a face from vertices alone; missing edges are created (or reused with
/// `NO_DOUBLE`) as needed. Each consecutive pair, including the closing pair
/// `verts[n-1]`–`verts[0]`, must be two distinct vertices.
fn BM_face_create_verts(mesh: &mut Mesh, verts: &[Vert], template: Option<Face>,
                        flags: CreateFlags, create_edges: bool) -> Face;

/// Convenience constructors used heavily by operators.
fn BM_face_create_quad_tri(mesh: &mut Mesh, v1: Vert, v2: Vert, v3: Vert,
                           v4: Option<Vert>, template: Option<Face>,
                           flags: CreateFlags) -> Face;
/// Build an n-gon from edges, seeded by a starting vertex pair to fix winding.
fn BM_face_create_ngon(mesh: &mut Mesh, v1: Vert, v2: Vert, edges: &[Edge],
                       template: Option<Face>, flags: CreateFlags) -> Face;
```

```rust
/// Kill a vertex: also kills its incident edges (which kill their loops).
fn BM_vert_kill(mesh: &mut Mesh, v: Vert);
/// Kill an edge: also kills the loops on its radial cycle (and the faces
/// those loops belong to).
fn BM_edge_kill(mesh: &mut Mesh, e: Edge);
/// Kill a face: kills only its loops; leaves its edges and vertices.
fn BM_face_kill(mesh: &mut Mesh, f: Face);
/// Kill a face, additionally removing edges/vertices left loose by its removal.
fn BM_face_kill_loose(mesh: &mut Mesh, f: Face);
```

**Porting note.** The `template` argument is the mechanism for propagating
header flags and custom-data layers onto freshly created geometry; a
compatibility layer must apply the same copy so attribute data is not lost.
`CreateFlags` carries options such as "select the new element" and "do not
duplicate an existing edge".

**Porting note — an edge's endpoints are distinct.** `BM_edge_create`,
`BM_edge_exists` (§6) and `BM_face_create_verts` require that the two vertices
of every edge they create or look up differ. This includes the `NO_DOUBLE`
lookup inside `BM_edge_create` and every consecutive pair of the vertex ring
passed to `BM_face_create_verts`, the closing pair among them. The caller must
guarantee it. Debug builds assert it; release builds skip the check, and none
of these functions has a failure return for it. A release-build
`BM_edge_create(v, v)` links the new edge into `v`'s disk twice through one link
pair and corrupts the ring (`RADIAL_EDGE_STRUCTURE.md` §4.2). There is no BMesh
result to match for this input, so a port should reject equal endpoints before
creating anything. Edge collapse carries the same requirement for the edges it
moves (§4, JVKE porting note).

**Porting note — an edge's endpoint order is stored and read.** An edge holds
its endpoints as an ordered pair, `verts[0]` and `verts[1]` in
[`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §4.2: its first and
second endpoint. Creation sets the order:

- `BM_edge_create(v1, v2)` stores `v1` first and `v2` second.
- A `NO_DOUBLE` call that returns an existing edge leaves that edge's order as
  it was, whichever way round the call named the pair.
- `BM_face_create_verts` stores each perimeter edge it creates in ring
  direction: the closing edge as `(v(n−1), v0)` and each opening edge as
  `(v(i), v(i+1))`.

`BM_edge_verts_swap` exchanges an edge's two endpoints. The order has no
geometric meaning, but operators read it: a walk that starts at an edge's first
endpoint starts at the other end when the same edge is stored the other way
round ([`operators/EDGELOOP_FILL.md`](operators/EDGELOOP_FILL.md) §5.1). A port
has to store endpoints in the order above to reproduce those results.

**Porting note — perimeter-edge creation order in `BM_face_create_verts`.**
When `BM_face_create_verts` is asked to create the missing perimeter edges
(`create_edges = true`), the order in which it creates them is observable
and load-bearing: it fixes each newly-introduced vertex's disk **anchor** `v.e`
(the anchor being the *first* edge ever created at that vertex — see §7,
"creation order"; "head" is reserved for a *face*'s loop head), which in turn
fixes the start of every around-a-vertex
walk and thus the survivor a face-merge picks. The order, for a vertex ring
`[v0, v1, …, v(n−1)]`, is:

1. The **closing edge** `v(n−1)–v0` is created **first**.
2. Then the **opening edges** in ascending ring order:
   `v0–v1`, `v1–v2`, …, `v(n−2)–v(n−1)`.

Equivalently: walk the ring starting from the *last* vertex, creating the
edge that closes back to `v0`, then sweep forward `v0 → v1 → … → v(n−1)`.
Each edge is created with the "do not duplicate" flag, so an edge already
present (built by an earlier face that shares it) is reused, not recreated —
reuse appends a loop to that edge's radial cycle but does **not** change its
disk position or any vertex's `v.e`.

**Consequence for the anchor of a vertex the face introduces.** Suppose `vk`
had no incident edge before this face was built. Then the *earlier-created*
of its two perimeter edges on this face becomes its disk anchor `v.e`, and the
later-created one splices in behind the anchor without displacing it (§7).
Which one that is depends on **where `vk` sits in the ring**, and there are
**three** cases, not two:

| Position of `vk` | Its two perimeter edges on this face | Creation steps | Anchor `v.e` |
|---|---|---|---|
| **seam, `k = 0`** | closing `v(n−1)–v0`; opening `v0–v1` | 1; 2 | the **closing** edge `v(n−1)–v0` |
| **middle, `1 ≤ k ≤ n−2`** | incoming `v(k−1)–vk`; outgoing `vk–v(k+1)` | `k+1`; `k+2` | the **incoming** edge `v(k−1)–vk` |
| **last, `k = n−1`** | incoming `v(n−2)–v(n−1)`; **closing** `v(n−1)–v0` | `n`; **1** | the **closing** edge `v(n−1)–v0` |

The last row is the one that is easy to get wrong, and it is not academic: at
the ring's *last* vertex the "outgoing" perimeter edge **is** the closing edge,
created at step 1 — before the whole opening sweep — so the closing edge wins
there too. **Do not shorten the rule to "the incoming edge wins":** that is
true only of the middle row. The correct one-sentence form is:

> **The closing edge `v(n−1)–v0` is the anchor at *both* of its endpoints
> (`v0` and `v(n−1)`); every other vertex the face introduces takes its
> *incoming* perimeter edge as its anchor.**

A port that creates perimeter edges in a different order (e.g. a straight
`v0–v1, v1–v2, …, v(n−1)–v0` sweep with the closing edge *last*) assigns
different disk anchors and diverges on every walk-anchored survivor choice;
reproducing BMesh requires the closing-edge-first order above.

Note also that the rule is stated for a vertex the face *introduces*. Once an
edge is killed at `vk`, the anchor re-seats forward onto its disk successor
(§7), so the anchor of a vertex in a mesh an operator has already been mutating
must be **read**, not re-derived from build order.

---

## 4. Low-level kernel (Euler) functions

These are the topology primitives. Their *surgery* — the exact disk/radial/loop
relinking and the counts they change — is documented in
`RADIAL_EDGE_STRUCTURE.md` §8; this section gives the BMesh call shape,
argument order, return value, preconditions, and side effects that a port must
reproduce to land on an *isomorphic* result (see
[`MESH_COMPARISON.md`](MESH_COMPARISON.md)) — not an identically-ordered one.

```rust
/// SEMV — split `e` by inserting a new vertex. `near_endpoint` is the endpoint
/// the new vertex is created *next to*; `e` is shortened to span from its far
/// endpoint to the new vertex, and a new edge fills the gap to `near_endpoint`.
/// Returns the new vertex and the newly created edge.
fn bmesh_kernel_split_edge_make_vert(mesh: &mut Mesh, near_endpoint: Vert, e: Edge)
    -> (Vert /* new vertex */, Edge /* new edge */);

/// JEKV — inverse of SEMV. Remove degree-2 `v_kill` lying on `e_kill`, merging
/// its two edges. Returns the surviving edge, or None if the merge is rejected:
/// `v_kill` is not on `e_kill`, its degree is not 2, or both of its edges join
/// the same vertex pair (the survivor would have one vertex at both ends).
/// `delete` controls whether the killed element is freed or just unlinked.
/// With `check_double` set, an existing edge between the surviving endpoints
/// is spliced into the survivor; with it clear, the two stay as parallel edges.
/// Two more options, not shown, delete faces among those that were on `e_kill`:
/// one those left with fewer than three corners, the other duplicates
/// (operators/OFFSET_EDGELOOPS.md §5.3).
fn bmesh_kernel_join_edge_kill_vert(mesh: &mut Mesh, e_kill: Edge, v_kill: Vert,
                                    delete: bool, check_double: bool)
    -> Option<Edge>;

/// SFME — split `f` along a new edge from `l_a.vert` to `l_b.vert`. Returns
/// the new face and a loop of the new edge on the new face, or None when the
/// preconditions fail (notably: the two corners are already adjacent on `f`'s
/// loop cycle, so there is no diagonal to draw) — mesh untouched in that case.
/// `BM_face_split_n` runs this surgery on adjacent corners when it has points
/// to insert (§5). See RADIAL_EDGE_STRUCTURE.md §8.3.
fn bmesh_kernel_split_face_make_edge(mesh: &mut Mesh, f: Face, l_a: Loop,
                                     l_b: Loop, no_double: bool)
    -> Option<(Face /* new face */, Loop /* new-edge loop */)>;

/// JFKE — inverse of SFME. Merge `f1` and `f2`, which share `e`, into `f1`;
/// remove `e`. Returns the surviving face, or None on precondition failure
/// (e.g. the faces share more than one edge).
fn bmesh_kernel_join_face_kill_edge(mesh: &mut Mesh, f1: Face, f2: Face, e: Edge)
    -> Option<Face>;

/// JVKE — edge collapse. Merge `v_kill` (an endpoint of `e_kill`) onto the
/// other endpoint, `v_target`, for any vertex degree. Always returns
/// `v_target`; there is no failure return. `delete` frees `v_kill`; with it
/// clear, `v_kill` is left with no edges. With `check_double` set, each edge
/// moved from `v_kill` to `v_target` is spliced into an edge that already
/// joins `v_target` to the same far vertex, and the moved edge is freed; with
/// it clear, the two stay as parallel edges. `kill_degenerate_faces` kills,
/// after every edge has moved, each face that dropped below 3 sides. Faces
/// left with a doubled corner, and faces that duplicate another face, stay.
/// Precondition, unchecked in release builds: no edge other than `e_kill`
/// joins the two endpoints (see the porting notes below). Second
/// precondition, unchecked in any build: no face has every loop on `e_kill`,
/// such as a 2-gon with both sides on it; JVKE would leave that face with no
/// loops and a head on a freed loop.
/// See RADIAL_EDGE_STRUCTURE.md §8.5.
fn bmesh_kernel_join_vert_kill_edge(mesh: &mut Mesh, e_kill: Edge, v_kill: Vert,
                                    delete: bool, check_double: bool,
                                    kill_degenerate_faces: bool)
    -> Vert;

/// Peel the single face corner `corner` away from the fan around its vertex,
/// placing it on a freshly created vertex. Always creates and returns that
/// vertex, even if the corner had its old one to itself.
fn bmesh_kernel_unglue_region_make_vert(mesh: &mut Mesh, corner: Loop) -> Vert;

/// Peel several face corners at one vertex away together, onto one new vertex.
/// Returns that vertex. If the vertex has no edge outside `corners` and no other
/// face uses their edges, nothing changes and the original vertex is returned.
fn bmesh_kernel_unglue_region_make_vert_multi(mesh: &mut Mesh, corners: &[Loop])
    -> Vert;

/// Split a vertex into one vertex per connected face-fan in its disk. Returns
/// the resulting vertices: the input vertex, then the new ones, last created
/// first.
/// `copy_select` propagates selection to the new vertices.
fn bmesh_kernel_vert_separate(mesh: &mut Mesh, v: Vert, copy_select: bool)
    -> Vec<Vert>;

/// Detach `corner` from `e`'s radial cycle, moving it onto a new duplicate edge
/// with the same endpoints. Requires `e` to have radial count >= 2.
fn bmesh_kernel_edge_separate(mesh: &mut Mesh, e: Edge, corner: Loop,
                              copy_select: bool);

/// Reverse the winding of `f`'s loop cycle (and so its implied normal),
/// reassigning each loop's edge so the loop↔edge invariant still holds.
fn bmesh_kernel_loop_reverse(mesh: &mut Mesh, f: Face);
```

**Porting notes.**
- The kernels are the only functions permitted to leave the mesh in an
  intermediate state mid-call; on return they restore every cycle invariant
  (the `RADIAL_EDGE_STRUCTURE.md` §5.1 loop↔edge invariant in particular).
- The `delete` flag distinguishes "free the element now" from "unlink it but
  leave the handle valid for the caller to free later" — operators that batch
  deletions rely on the latter. A compatibility layer must offer both.
- JVKE moves every remaining edge at `v_kill` onto `v_target`. A second edge
  joining `v_kill` and `v_target`, such as the other side of a 2-gon on
  `e_kill`, would end on `v_target` at both ends, which the distinct-endpoints
  rule of §3 forbids. With `check_double` set, the lookup for that edge also
  asks `BM_edge_exists` for an edge from `v_target` to itself. Debug builds
  assert. In release builds the outcome depends on disk order: either
  `v_target`'s disk cycle is left corrupted, or the parallel edge is spliced
  into itself and the splice never terminates (`RADIAL_EDGE_STRUCTURE.md`
  §8.5). There is no BMesh result to match, so a port should reject this
  input before changing the mesh. `BM_edge_collapse` (§5) shares the
  precondition.
- Several kernels propagate custom data on creation sites (a new loop inherits
  from its neighbours; see §10). The split kernels are the ones that create
  loops, so the interpolation hooks fire there.

---

## 5. Mid-level topology functions

These compose the kernels into the operations operators reach for directly.
They are the layer most BMesh operator algorithms are written against, so a
faithful port of these is the bulk of a compatibility layer.

```rust
/// Split `e` at parameter `t` along its length, measured from `v` (which must
/// be an endpoint of `e`). Returns the new vertex and the new edge.
/// Composes SEMV plus a position set and custom-data interpolation.
fn BM_edge_split(mesh: &mut Mesh, e: Edge, v: Vert, t: f32)
    -> (Vert /* new vertex */, Edge /* new edge */);

/// Split `e` into `cuts + 1` segments with evenly spaced new vertices.
/// Returns the new vertices in order along the edge. Cuts from the second
/// stored endpoint, so the vertices are created in the reverse of the returned
/// order.
fn BM_edge_split_n(mesh: &mut Mesh, e: Edge, cuts: usize)
    -> Vec<Vert>;

/// Split `f` with a new edge between the vertices of loops `l_a` and `l_b`
/// (both of `f`). `template` donates attributes to the new edge; `no_double`
/// avoids creating an edge that already exists. Wraps SFME with attribute
/// handling, and **inherits SFME's failure channel**: returns the new face
/// and a loop of the new edge, or None when the split cannot be made —
/// notably when `l_a` and `l_b` are already **adjacent** corners of `f`, so
/// there is no diagonal to draw. On None the mesh is untouched. It does not
/// refuse two corners at one vertex, and then leaves a broken mesh
/// (RADIAL_EDGE_STRUCTURE.md §8.3).
/// Callers that hang a boolean on the split (e.g. the vert-dissolve
/// collapse's face-joining route, see operators/DISSOLVE_VERTS.md §6.6)
/// are reading exactly this refusal.
fn BM_face_split(mesh: &mut Mesh, f: Face, l_a: Loop, l_b: Loop,
                 template: Option<Edge>, no_double: bool)
    -> Option<(Face /* new face */, Loop /* new-edge loop */)>;

/// Like BM_face_split but the new edge is itself subdivided by inserting
/// vertices at the given coordinates. Adjacent corners are refused (None, mesh
/// untouched) only when `positions` is empty. With `n >= 1` points the split
/// goes ahead: one result is bounded by the perimeter edge joining the two
/// corners and the new path, and has `n + 2` corners. The other has all of
/// `f`'s corners plus the `n` points, with the path in place of that edge. If
/// `l_b` follows `l_a`, `f` becomes the `n + 2`-corner face; if `l_a` follows
/// `l_b`, the new face does. The steps, the data on the new elements and their
/// storage slots are in RADIAL_EDGE_STRUCTURE.md §8.3.2.
fn BM_face_split_n(mesh: &mut Mesh, f: Face, l_a: Loop, l_b: Loop,
                   positions: &[Vec3], template: Option<Edge>)
    -> Option<(Face /* new face */, Loop /* new-edge loop */)>;

/// Collapse `e_kill` by merging `v_kill` onto its other endpoint. A thin
/// wrapper over JVKE (§4) that writes no attributes, with `check_double`
/// hard-wired to true, so an edge moved onto the survivor is spliced into any
/// edge already joining the same two vertices, and that older edge stays.
/// `delete` and `kill_degenerate_faces` pass through unchanged. Always returns
/// the surviving vertex. Never removes duplicate faces; the vert-collapse forms
/// below do. Same two preconditions as JVKE: no edge other than `e_kill` joins
/// the two endpoints (unchecked in release builds), and no face has every loop
/// on `e_kill` (unchecked in any build).
fn BM_edge_collapse(mesh: &mut Mesh, e_kill: Edge, v_kill: Vert, delete: bool,
                    kill_degenerate_faces: bool) -> Vert;

/// Collapse a degree-2 `v_kill` along `e_kill` (routes through JEKV). The same
/// as `BM_vert_collapse_faces` with `t = 1` and `join_faces` off, including its
/// attribute writes. Returns the surviving edge, which is `v_kill`'s other edge.
/// An older edge between the same two vertices is spliced into it and deleted.
/// The `kill_*` flags clean up degenerate / duplicate faces produced by the
/// merge. No flag of the surviving edge changes; three dissolve operators
/// combine flags around the call (operators/DISSOLVE_VERTS.md §6.6).
fn BM_vert_collapse_edge(mesh: &mut Mesh, e_kill: Edge, v_kill: Vert,
                         delete: bool, kill_degenerate_faces: bool,
                         kill_duplicate_faces: bool) -> Option<Edge>;

/// The general form. It first blends `v_kill`'s own layers, and its corners in
/// the faces that run along `e_kill` towards it, by `t` towards the far
/// endpoint. At `t = 1` the vertex takes every layer of the far endpoint
/// (BMESH.md §10.4.2), and the corners only the layers that interpolate
/// (operators/DISSOLVE_VERTS.md §6.6). The far endpoint is not written. It then
/// collapses as above, or with `join_faces` joins the faces at `v_kill` and
/// splits the result (the same §6.6).
fn BM_vert_collapse_faces(mesh: &mut Mesh, e_kill: Edge, v_kill: Vert, t: f32,
                          delete: bool, join_faces: bool,
                          kill_degenerate_faces: bool,
                          kill_duplicate_faces: bool) -> Option<Edge>;

/// Rotate the interior edge `e`: remove it and re-create the diagonal between
/// the opposite corners of the two faces it joins. `counter_clockwise` chooses
/// the rotation direction. `checks` is any set of exists, splice, degenerate
/// and beauty; a shape test runs whatever it holds. The new edge copies `e`'s
/// customdata and non-select flags. Returns the edge that now joins the corners:
/// the new one, or with splice one that was there already. Returns None with the
/// mesh unchanged if the shape test or a check refuses. Also returns None if the
/// face join fails, which can leave a new wire edge and a reversed face, and if the
/// split after the join is refused, which leaves one merged face and no `e`. With
/// neither exists nor splice, an edge that already joins the corners takes the
/// faces, and the edge returned has none. Rules: `RADIAL_EDGE_STRUCTURE.md` §9.
fn BM_edge_rotate(mesh: &mut Mesh, e: Edge, counter_clockwise: bool,
                  checks: RotateFlags) -> Option<Edge>;

/// Merge a connected set of faces sharing edges into one. Returns the surviving
/// face; the double-report out-param is **optional**, and whether the caller
/// asks for it *changes what the call does*.
///
/// Arity, ahead of everything else: an **empty** array is rejected (`None`),
/// and a **one-face** array is an identity no-op — no union is minted, nothing
/// is killed in either `delete` mode, and the input face itself is handed back.
/// Only arrays of two or more reach the classify / construct / kill body.
///
/// Double report: if the constructed union has the same edges as another face,
/// in the same cyclic order in either direction, the primitive **forks** on
/// `double_out`. Passed `None`, it resolves the duplicate itself — the fresh
/// union is killed and the pre-existing face is adopted (and reused, which
/// also suppresses the per-corner attribute transfer onto it). Passed
/// `Some(&mut _)`, both faces stay alive and the duplicate is reported back.
/// Most callers ignore the report and leave both; `dissolve_faces` kills the union.
/// **With no duplicate present — the common case — the two forms coincide**:
/// both return the fresh union. See
/// [`operators/DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md) §4.2.
///
/// Survivor identity: the merged face is freshly created and seeded with the
/// per-face customdata of `faces[0]` (the first entry of the array). The
/// other input faces contribute no per-face customdata. A port must take
/// `faces[0]` as the customdata source so the winner is reproducible.
///
/// `delete` does **not** mean "delete the input faces" — it selects which
/// elements the call removes, and the two modes remove disjoint kinds of thing.
/// Both modes **classify the region identically**; *collected* below always
/// means that classification's output, and the mode decides only whether the
/// collected sets are **removed**.
/// With `delete = true` the call kills the
/// region's *collected interior edges and buried vertices*, and the input faces
/// die only as **collateral** of those kills — so an input face incident to
/// none of them **survives**, overlapped by the merge result. With
/// `delete = false` the call kills every input face **by name** — so there are
/// never survivors — and leaves what the classification collected standing:
/// wire edges, and **wire verts** (a buried vert keeps its whole disk, so it is
/// not left *loose*). A **keep-alive** interior edge is collected into nothing
/// and so is left alone by both modes, but the two modes leave *different
/// radial cycles* on it. In either mode the kills run **last**, after the
/// per-corner attribute transfer has read its sources off the input faces'
/// loops. The face array must hold **distinct** entries. A repeated face makes the
/// join fail in either mode if it has a boundary edge, or if it is the only face in
/// the array. Otherwise the by-name arm kills it twice.
///
/// **Neither mode is "the" mode.** `delete = true` is what a caller wanting a
/// tidy mesh in one call passes (`dissolve_faces`, and the join-triangles
/// merge). `delete = false` is what a caller that runs its **own** garbage
/// collection passes, because it must keep its bookkeeping coherent across the
/// surgery — that is `dissolve_edges`, `dissolve_verts` and `dissolve_limit`,
/// i.e. the *majority* of the dissolve family. A port that hard-codes the
/// deleting mode is porting a different algorithm for those three. The full
/// rule, both kill-sets, the survivor case, the mode's face-delta domain and
/// the caller list are in
/// [`operators/DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md) §4.1.2–§4.1.7.
///
/// The two parameters are **independent**: `delete` decides what is removed on
/// the way out, `double_out` whether a coincident face is reused or reported, and all
/// four combinations are reachable and distinct. Tabulated in
/// [`operators/DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md) §4.1.7 — which
/// also notes that a port wants `delete` as a *parameter* but the double fork as
/// *two entry points*, since the two calling forms differ in what they return.
fn BM_faces_join(mesh: &mut Mesh, faces: &[Face], delete: bool,
                 double_out: Option<&mut Option<Face>> /* see the fork above */)
    -> Option<Face>;
/// Pair form: merges the two faces flanking a shared edge, given the edge's
/// two radial loops. The merged face is new and copies the per-face data of
/// `l_a`'s face, stored normal included (`l_a` is passed as `faces[0]`
/// internally; [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §9, "The
/// union's stored normal"). Callers that want a specific donor pass
/// that face's loop as `l_a` — e.g. dissolve-verts passes the firing edge's
/// radial entry `e.l` (§2, §7 — the stored pointer, not "the last face
/// attached") (see
/// [`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.3). It
/// carries the same two axes as the many-input form — `delete`, and the
/// optional `double_out` fork — with the same meanings. If the two loops run
/// along the edge in the same direction, `l_b`'s face is reversed first
/// ([`operators/DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md) §4.5). All three of
/// dissolve-edges (§6.4), dissolve-verts (§6.3) and dissolve-limit (§5.2)
/// reach it as `delete = false` with no `double_out`; their own GC sweeps
/// remove the wire geometry the call leaves behind.
fn BM_faces_join_pair(mesh: &mut Mesh, l_a: Loop, l_b: Loop, delete: bool,
                      double_out: Option<&mut Option<Face>>)
    -> Option<Face>;

/// Dissolve `v`: remove it and repair the surrounding geometry. `BM_vert_dissolve`
/// is the outer dispatch — it handles the isolated, wire and edge-pair shapes
/// itself, and routes every *fan* shape (interior **or** boundary — a fan with
/// boundary spokes still satisfies the manifold-vert predicate, §6) through
/// `BM_disk_dissolve`, which is the fan-merge schedule proper.
///
/// **The returned bool is NOT "was the vertex removed", and it is NOT "was the
/// mesh left alone".** It reports only whether the last surgery the schedule
/// attempted succeeded, and on a **boundary** fan both halves of the intuitive
/// reading fail:
/// - It returns **`false` on perfectly manifold input** — a boundary triangle
///   fan whose reserved spokes fall the wrong way is merged (wholly or partly)
///   and *then* the schedule's collapse refuses, so the caller gets `false`
///   over an **already-destroyed** fan. `false` does not
///   mean that nothing happened.
/// - It returns **`true` without removing the vertex** — on a boundary fan of
///   quads the whole fan merges into one face, `v` survives on its perimeter as
///   a 2-valence corner, and the schedule's final step still succeeds. It also
///   returns `true` with nothing changed where four or more edges at `v` all
///   share a face with the disk anchor.
///
/// A genuinely non-manifold vert (bowtie, radial-≥3 spoke, ≥3 boundary spokes)
/// is rejected up front and returns `false` with the mesh unchanged, but that
/// is one of several `false` outcomes, not the meaning of `false`. **Callers who
/// need to know whether `v` is gone must re-check `v`**, not the boolean. The
/// full outcome table, indexed by which of the two reserved spokes are boundary
/// spokes, is
/// [`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.7's `R` rule.
/// (On an interior fan the vert is removed and the call succeeds, unless a face
/// join fails or the re-split refuses. When the re-split refuses, the vert is
/// already gone.) The helper accepts a fan with mixed winding.
///
/// These are **not** the same algorithm as the set-input `dissolve_verts`
/// operator, even on inputs where both apply. They treat wire
/// edges differently ([`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md)
/// §3). At a vertex with one wire edge and no face, the helper kills both, and
/// the operator changes nothing. At a vertex with a face and a wire edge, the
/// helper changes nothing (one case with two edges apart, §6.7 there), and the operator kills the wire edge and then goes
/// by the faces. On a boundary fan the helper often leaves the vertex (§6.7
/// there). On an
/// interior fan they reach the same topology if no join is refused and no union
/// doubles a face, but they schedule their
/// face-joins differently, so the merged face inherits a *different* source
/// face's per-face customdata: the helper joins the fan into two halves and
/// merges those last (donor = the last-completed half),
/// where the set-input operator joins across the spokes in disk order and takes
/// each join's donor from the spoke's radial entry. See
/// [`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §6.7 for the
/// helper's schedule and §6.3 for the operator's. Pick the oracle that matches
/// the entry point under test.
fn BM_vert_dissolve(mesh: &mut Mesh, v: Vert) -> bool;
fn BM_disk_dissolve(mesh: &mut Mesh, v: Vert) -> bool;

/// Fuse two coincident edges with the same endpoints into one (`e_src` onto
/// `e_dst`), moving all of `e_src`'s loops onto `e_dst`. Inverse of edge
/// separate.
fn BM_edge_splice(mesh: &mut Mesh, e_dst: Edge, e_src: Edge) -> bool;
/// Merge `v_src` onto `v_dst` (all of `v_src`'s edges move to `v_dst`).
/// Returns false and changes nothing when `v_src == v_dst`. No edge may join
/// the two vertices, because it would end with both endpoints on `v_dst`. If they
/// are two corners of one face, the merge still works, and the face then visits
/// `v_dst` twice. Debug builds assert that there is no such edge and no shared
/// face, so they stop on the second case. Release builds do not, and inset region
/// relies on it ([`operators/INSET.md`](operators/INSET.md) §5.4). A port should
/// not refuse a shared face there.
fn BM_vert_splice(mesh: &mut Mesh, v_dst: Vert, v_src: Vert) -> bool;

/// High-level vertex separate: pull `v` apart so the faces reachable through
/// the given subset of incident edges land on their own vertex. Wraps the
/// vertex- and edge-separate kernels. Returns the resulting vertices.
fn BM_vert_separate(mesh: &mut Mesh, v: Vert, edges: &[Edge], copy_select: bool)
    -> Vec<Vert>;

/// Peel the face corner(s) at `corner` onto their own vertex (composes
/// edge-separate + vertex-separate).
fn BM_face_loop_separate(mesh: &mut Mesh, corner: Loop) -> Vert;
```

The step-by-step algorithms for these — the collapse cleanup contract, the
`ccw`/guard rules for rotate, the per-case vertex dissolve, and the faces-join
boundary walk — are in [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md)
§8.5 and §9; the non-manifold separate/splice/unglue primitives are in §8.7.

**Porting notes.**
- The `kill_degenerate_faces` / `kill_duplicate_faces` / `delete` flags encode
  cleanup policy that operator algorithms depend on; reproduce their exact
  meaning, since callers frequently pass `delete = false` and free later.
- `BM_edge_split`'s `t` is measured from the passed endpoint `v`, not from a
  fixed end — getting this orientation wrong silently mirrors operators.
- Mid-level functions perform the custom-data interpolation their kernels imply
  (new loops blended from neighbours, new verts from endpoints); see §10.

The remaining mid-level helpers (rotation guards, beauty checks, swaps) used by
the above: `BM_edge_calc_rotate`, `BM_edge_rotate_check`,
`BM_edge_rotate_check_degenerate`, `BM_edge_rotate_check_beauty`,
`BM_edge_verts_swap`, `BM_vert_collapse_check_double_face`.

---

## 6. Queries and predicates

A representative subset — the adjacency walks, counts, and classifications a
port actually needs. BMesh's full query set is much larger; the remainder are
combinations and geometric variants of these.

**Adjacency walks** (constant-time pointer hops):

```rust
fn BM_edge_other_vert(e: Edge, v: Vert) -> Vert;       // the endpoint that isn't `v`
fn BM_loop_other_vert(l: Loop) -> Vert;                // the vertex at the loop's far end
fn BM_edge_other_loop(e: Edge, l: Loop) -> Loop;       // radial-adjacent loop on `e`, re-anchored to l.v
fn BM_face_other_edge_loop(f: Face, e: Edge, v: Vert) -> Loop; // step along a face
fn BM_vert_step_fan_loop(l: Loop, current_edge: &mut Edge) -> Option<Loop>; // walk a vert fan
fn BM_loop_other_edge_loop(l: Loop, v: Vert) -> Loop;  // the loop's neighbour at `v`

/// The two radial loops of a manifold (radial-length-2) edge. Returns false
/// — and leaves the out-loops untouched — for any edge that is *not* a clean
/// two-loop radial (boundary, wire, or shared by three or more faces). The
/// "clean two-loop pair exists" predicate fan-join algorithms gate on before
/// fusing the two faces across `e`.
fn BM_edge_loop_pair(e: Edge, r_la: &mut Loop, r_lb: &mut Loop) -> bool;
```

**Membership / existence:**

```rust
fn BM_vert_in_edge(e: Edge, v: Vert) -> bool;
fn BM_verts_in_edge(v1: Vert, v2: Vert, e: Edge) -> bool;
fn BM_edge_in_face(e: Edge, f: Face) -> bool;
fn BM_vert_in_face(v: Vert, f: Face) -> bool;
fn BM_edge_exists(v1: Vert, v2: Vert) -> Option<Edge>;     // the edge joining them, if any; requires v1 != v2
fn BM_face_exists(verts: &[Vert]) -> Option<Face>;         // a face on exactly these verts
```

When several parallel edges join `v1` and `v2`, `BM_edge_exists` returns the one it
meets first. It steps through both vertices' disk cycles together, each from its
anchor, and tests `v1`'s edge before `v2`'s at every step. It stops when either cycle
is back at its anchor. Edges join the end of a disk cycle, so this is the oldest of
them unless an end of one was later moved to another vertex, or an anchor was set to
another edge, as splitting a face along an edge net does. The two cycles can then
meet the edges in different orders, and swapping `v1` and `v2` can change the result.

**Counts:**

```rust
fn BM_vert_edge_count(v: Vert) -> usize;          // disk length (== BM_disk_count)
fn BM_vert_face_count(v: Vert) -> usize;
fn BM_edge_face_count(e: Edge) -> usize;          // radial length
fn BM_edge_face_count_at_most(e: Edge, n: usize) -> usize; // capped, for cheap tests
// face side count is just Face::len()
```

**Classification** (the manifold predicates the radial cycle exists to answer):

```rust
fn BM_edge_is_manifold(e: Edge) -> bool;   // radial length == 2
fn BM_edge_is_boundary(e: Edge) -> bool;   // radial length == 1
fn BM_edge_is_wire(e: Edge) -> bool;       // radial length == 0
fn BM_edge_is_contiguous(e: Edge) -> bool; // its two faces wind consistently
fn BM_vert_is_manifold(v: Vert) -> bool;
fn BM_vert_is_boundary(v: Vert) -> bool;
fn BM_vert_is_edge_pair(v: Vert) -> bool;  // exactly two incident edges (disk length 2)
```

`BM_vert_is_manifold` is the vertex-level companion to `BM_edge_is_manifold`,
and its definition is more permissive than "every incident edge is manifold".
A vert is non-manifold the moment any of three local conditions holds:

- it is **loose** (no incident edge at all), or
- any incident edge is **wire** (radial length 0) or shared by **three or more
  faces** (radial length ≥ 3), or
- it carries **three or more boundary edges** (radial length 1).

A *boundary* (single-face-user) edge is otherwise permitted: an open fan
corner with up to two boundary spokes — its two outermost edges — can still be
manifold. So the open edge of a flat patch, or the corner where two boundary
edges meet around a single connected fan of faces, both pass. This is the
property the boundary-fan dissolve relies on
([`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §3): a fan whose
two outermost spokes are boundary edges and whose interior spokes are
radial-2 is manifold, even though it touches the mesh's outline.

The second half of the predicate is a **connectivity** test that the
per-edge counts alone cannot express. Even when every incident edge is
radial-≤2 and there are at most two boundary edges, the incident faces must
form a *single* connected fan-region around `v` — reachable from one another
by stepping across shared interior edges. A bowtie (two faces meeting at `v`
but sharing only the vert, with no interior edge bridging them) satisfies all
the per-edge conditions yet fails the connectivity test, because its incident
loops split into two disjoint regions. `BM_vert_is_manifold` therefore returns
false for the bowtie even though none of its edges is individually
non-manifold. The implementation walks the fan from one incident loop and
compares the number of loops reachable in that single region against the total
loop count incident at `v`; the two match exactly when (and only when) the
fan is one connected piece.

**Sharing:**

```rust
fn BM_edge_share_vert(e1: Edge, e2: Edge) -> Option<Vert>;
fn BM_edge_share_face_check(e1: Edge, e2: Edge) -> bool;
fn BM_vert_pair_share_face(v_a: Vert, v_b: Vert) -> Option<Face>;
```

**Geometry** (read-only computations; no topology change):

```rust
fn BM_edge_calc_length(e: Edge) -> f32;
fn BM_face_calc_normal(f: Face) -> Vec3;
fn BM_face_calc_center_median(f: Face) -> Vec3;
fn BM_face_calc_center_median_weighted(f: Face) -> Vec3;
fn BM_face_calc_area(f: Face) -> f32;
fn BM_loop_calc_angle(l: Loop) -> f32;
```

`BM_face_calc_center_median` is the plain arithmetic mean of the face's vertex
positions. `BM_face_calc_center_median_weighted` is the **edge-length-weighted**
variant: each loop vertex contributes with weight equal to the sum of the
lengths of its two incident face edges (`len(prev_edge) + len(this_edge)`), and
the accumulated point is multiplied by the reciprocal of the total weight,
`1 / total` rounded once (a total of exactly 0, as on an all-coincident face, is left
out, and the result is the origin). The weighting biases the center toward the
longer-edged parts of the loop, which is the representative-point convention the planar-faces
relaxation uses ([`operators/PLANAR_FACES.md`](operators/PLANAR_FACES.md) §3.2).

Other geometry/angle entry points operators use: `BM_edge_calc_face_angle`
(and signed / matrix variants), `BM_edge_calc_face_tangent`,
`BM_face_calc_center_bounds`, `BM_vert_calc_normal`,
`BM_loop_calc_face_normal`.

Several geometry helpers read the **stored** normal rather than computing one,
so their answer is only as current as the caller's last refresh
([`BMESH.md`](BMESH.md) §11.3):

- `BM_edge_calc_face_angle` and its signed and matrix variants: the angle
  between the stored normals of an edge's two faces.
- `BM_edge_calc_face_tangent`: the unit in-face direction perpendicular to an
  edge, the cross product of the edge with the stored normal of the given
  loop's face.
- `BM_loop_calc_face_tangent`: the unit inward bisector at a corner. The stored
  face normal decides its sign at a reflex corner, and at a straight corner the
  tangent is the cross product of the corner direction with the stored normal.
- `BM_loop_is_convex`: whether a corner turns with its face, by the sign of the
  corner's cross product against the stored face normal.
- `BM_vert_calc_shell_factor`: the corner-angle-weighted mean, over a vertex's
  faces, of `1 / |cos|` of the angle between the vertex's stored normal and
  the face's stored normal. A near-zero cosine counts as `1`, so zero normals
  give a factor of `1`.
- `BM_loop_calc_face_normal`: a corner's own normal, falling back to the stored
  face normal at a degenerate corner.
- `BM_face_triangulate`: triangulates a face in place. Its n-gon path projects
  in the negated frame of the stored normal
  ([`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md) §3.1;
  zero-normal behaviour in §7.5). `BM_mesh_triangulate` cuts many faces at once. It projects
  each n-gon along the normal stored on entry, and deletes the duplicate triangles unless the caller
  asks for the face maps (§9.6 there).
- `BM_face_splits_check_legal`: drops candidate splits that fail the legality rule of
  [`CONNECT_VERTS.md`](operators/CONNECT_VERTS.md) §5.2, testing them in the frame of
  the stored normal. It keeps every split of an outline that counts as convex.
- The two face-sampling hooks `BM_loop_interp_from_face` and
  `BM_vert_interp_from_face` (§11): they project the source face in the frame
  of its stored normal ([`BMESH.md`](BMESH.md) §10.1.1).

The frame of a zero stored normal is the zero-normal frame, which drops `z`
([`BMESH.md`](BMESH.md) §10.1.1); the loop hook substitutes its own fallback
frame (same section). `BM_face_calc_normal` computes from corner positions
alone. `BM_vert_calc_normal` blends the incident faces' *stored* normals, so it
is only as current as they are.

**Stored-normal maintenance** (writes the cached per-element normals; the
algorithms, weighting, cost model, and fallbacks are pinned in
[`BMESH.md`](BMESH.md) §11.1–§11.2):

```rust
// Local refreshers (BMESH.md §11.2.5).
fn BM_face_normal_update(f: Face);        // recompute f's stored normal (§11.1)
fn BM_vert_normal_update(v: Vert);        // angle-weighted, from current stored
                                          // face normals; zero-vector fallback
fn BM_vert_normal_update_all(v: Vert);    // as above, refreshing each incident
                                          // face normal first (once per corner)
fn BM_edge_normals_update(e: Edge);       // e's radial faces + both endpoints

// Whole-mesh two-pass sweep (BMESH.md §11.2.1): unconditional — no dirty-bit
// early-out; vertex fallback is the normalised position.
fn BM_mesh_normals_update(m: &mut Mesh);

// Partial-update fast path (BMESH.md §11.2.4): the same per-element routines,
// restricted to a reusable affected set built from a vertex mask.
fn BM_mesh_partial_create_from_verts(m: &Mesh, verts_mask: &BitSpan) -> PartialUpdate;
// `..._group_single` / `..._group_multi` variants shrink the set to faces
// straddling moved/unmoved (or differently-moving) vertex groups.
fn BM_mesh_normals_update_with_partial(m: &mut Mesh, affected: &PartialUpdate);

// External-buffer variant: same accumulation, caller-supplied coordinates /
// face normals / output array; stored normals untouched.
fn BM_verts_calc_normal_vcos(m: &Mesh, fnos: &[Vec3], vcos: &[Vec3], out_vnos: &mut [Vec3]);
```

---

## 7. Iteration

Iteration is uniform: pick a *domain* (a value telling the iterator what to walk
and over which base element), then step until exhausted. The domain enum maps
directly onto the three cycles of `RADIAL_EDGE_STRUCTURE.md`.

```rust
struct Iter;  // BMIter — holds the walk state (POD; no borrow of the mesh)

enum Domain {              // the domain passed to BM_iter_new / the macros
    // mesh-wide
    VertsOfMesh,           // BM_VERTS_OF_MESH
    EdgesOfMesh,           // BM_EDGES_OF_MESH
    FacesOfMesh,           // BM_FACES_OF_MESH
    // around a vertex (disk cycle and what hangs off it)
    EdgesOfVert,           // BM_EDGES_OF_VERT   — the disk cycle
    FacesOfVert,           // BM_FACES_OF_VERT
    LoopsOfVert,           // BM_LOOPS_OF_VERT
    // around an edge (radial cycle)
    VertsOfEdge,           // BM_VERTS_OF_EDGE   — the two endpoints
    FacesOfEdge,           // BM_FACES_OF_EDGE   — the radial cycle (as faces)
    LoopsOfEdge,           // BM_LOOPS_OF_EDGE   — the radial cycle (as loops)
    // around a face (loop cycle)
    VertsOfFace,           // BM_VERTS_OF_FACE
    EdgesOfFace,           // BM_EDGES_OF_FACE
    LoopsOfFace,           // BM_LOOPS_OF_FACE   — the loop cycle
    // around a loop
    LoopsOfLoop,           // BM_LOOPS_OF_LOOP   — the radial loops of l.edge
}

/// Begin a walk. `base` is the element to walk *around* (a Vert/Edge/Face) for
/// the `*_OF_*` element domains; it is `None` for the mesh-wide domains.
/// Returns the first element, or `None` if the walk is empty.
fn BM_iter_new(iter: &mut Iter, mesh: &Mesh, domain: Domain, base: Option<Elem>)
    -> Option<Elem>;
/// Advance; returns the next element or None at the end.
fn BM_iter_step(iter: &mut Iter) -> Option<Elem>;
/// Collect a domain into an array in one call.
fn BM_iter_as_array(mesh: &Mesh, domain: Domain, base: Option<Elem>) -> Vec<Elem>;
fn BM_iter_at_index(mesh: &Mesh, domain: Domain, base: Option<Elem>,
                    index: usize) -> Option<Elem>;
```

In C these are wrapped in macros; the pseudocode equivalents:

```rust
// BM_ITER_MESH(elem, &iter, bm, domain)
for elem in iter_mesh(mesh, Domain::FacesOfMesh) { /* ... */ }

// BM_ITER_ELEM(elem, &iter, base, domain)
for elem in iter_elem(mesh, edge, Domain::LoopsOfEdge) { /* radial loops */ }

// BM_ITER_MESH_INDEX(elem, &iter, bm, domain, index)  — yields (index, elem)
// BM_ITER_ELEM_INDEX(elem, &iter, base, domain, index)
```

**Start element and direction of the around-a-vertex / around-an-edge
walks.** These walks are *not* order-agnostic — operators that pick a
"first" element (e.g. the customdata winner of a face merge) depend on the
exact start point and step direction, so a port must reproduce them:

- `EdgesOfVert` (`BM_EDGES_OF_VERT`) starts at the vertex's **disk anchor** — the
  same edge `Vert::any_edge` (§2) returns — and steps in the disk "next"
  direction. The anchor is seated when the vertex's first incident edge is
  attached and is not moved by later edge insertions (each new incident edge is
  spliced in *behind* it); when the anchor edge is **removed**, the anchor
  re-seats forward onto its disk successor. While only these rules act, on a
  mutated mesh too, the anchor is the **earliest-attached surviving** incident edge
  and the walk visits the incident edges in attachment order
  ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §6.5). Attachment order is
  not always creation order: when a vertex splice or an edge collapse moves an edge's
  end to another vertex, the edge joins the end of that vertex's cycle, however old
  it is. Some operations also set an anchor directly. Those known are splitting a face
  along an edge net, grid fill's search for its rails and its edge splits, and
  ungluing a single corner, which then moves that edge away. The other edges keep their
  order, but the walk can then start at a later edge. Grid fill's search does this to every
  vertex it reaches except its two ends, also when it finds nothing. Where one of its
  members grows, the edges round the vertices that remain change their order as well, by
  splits and edge collapses ([`operators/GRID_FILL.md`](operators/GRID_FILL.md) §3.4c). When
  several of a vertex's edges are created together while building one face, the order
  among *those* edges is the perimeter-edge creation order of `BM_face_create_verts` (§3, closing edge
  first, then the opening sweep) — which fixes which of two adjacent perimeter
  edges becomes the anchor.
- `FacesOfVert` / `LoopsOfVert` are derived from the same disk walk; their
  per-edge starting loop is the edge's **radial entry** (`e.l`).

  > **The radial pick is the *entry*, not an attachment.** Do **not** implement it
  > as "the last loop appended to the edge". That is a *reading* of a cycle that has
  > only ever been appended to — useful for hand-tracing a freshly built fixture,
  > and false the moment any loop leaves the cycle (a face killed, an edge
  > separated, a radial rebuilt by an edge split), which operators do constantly and
  > sometimes **mid-run**. The entry is what the two local rules leave behind: an
  > appended loop is spliced in *after* the current entry and the entry moves *onto*
  > it; a removed loop re-seats the entry *forward onto its successor*, and only
  > when the removed loop **was** the entry. Read the stored pointer; see
  > [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §6.2 (the traversal) and
  > §6.5 (both rules, with the discriminating radial-length-≥-3 traces). The word
  > "head" is *not* used for this pointer: §6.5 reserves it for the alternative
  > layout that pins a pointer to the *first*-attached loop and derives
  > `entry := head.prev` — the exact opposite loop.

- `LoopsOfEdge` / `FacesOfEdge` (`BM_LOOPS_OF_EDGE` / `BM_FACES_OF_EDGE`)
  start at the edge's radial entry `e.l` and step `radial_next`.
- `LoopsOfFace` (`BM_LOOPS_OF_FACE`) starts at the face's **loop head**
  (`Face::first_loop`, §2) and steps `next`. The head is the corner of the face's
  first listed vertex at creation, re-seats forward if that corner is destroyed,
  and is moved deliberately by `flip_quad_tessellation` — see
  [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §4.2. Fan triangulation
  reads it back as the fan's apex corner.

These start/direction facts make "the first element a walk yields" a pure
function of the mesh's *current* cycle entries — which are themselves a pure
function of the mutation history (element-creation order, plus every re-seat since).
Algorithms that pin a survivor to "the first face in the disk walk" (e.g.
dissolve-verts' merged-face customdata, see
[`operators/DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §3.1 / §6.3) rely on
this — and, since such an algorithm may read a fan *after* it has already killed
faces, it must resolve the pick against the entries as they stand at the moment of
the read, never against the fixture's build order.

**The snapshot-before-mutate rule.** A plain `BM_ITER_*` walk borrows the mesh;
killing or creating elements during it is undefined. To mutate while iterating,
collect first (`BM_iter_as_array`, or the `BM_ITER_MESH_MUTABLE` macro, which
caches the next element before yielding) and iterate the snapshot. Any ported
algorithm that deletes during a walk must be reproduced against a snapshot.

Counting / filtering helpers built on the same machinery:
`BM_iter_mesh_count`, `BM_iter_mesh_count_flag`, `BM_iter_elem_count_flag`,
`BM_iter_mesh_bitmap_from_filter`.

---

## 8. Connectivity walkers

Where iterators visit the *immediate* neighbourhood of one element, **walkers**
(`BMW_*`) perform breadth-/depth-first traversals across the mesh — following
loops, rings, shells, and islands. Operators that act on extended regions
(loop select, region grow, island fill, edge-ring operations) are built on
them, so the key walker types are described here; understanding them is a
prerequisite for the operator documentation.

```rust
struct Walker;  // BMWalker — holds traversal state and a visited set

enum WalkerType {
    VertShell,        // BMW_VERT_SHELL  — all verts connected through edges
    FaceShell,        // BMW_FACE_SHELL  — faces connected through edges
    LoopShell,        // BMW_LOOP_SHELL
    EdgeLoop,         // BMW_EDGELOOP    — an edge loop (continues straight on)
    FaceLoop,         // BMW_FACELOOP    — a face loop (a strip of quads)
    EdgeRing,         // BMW_EDGERING    — the ring perpendicular to an edge loop
    Island,           // BMW_ISLAND      — faces reachable without crossing a delimiter
    IslandBound,      // BMW_ISLANDBOUND
    ConnectedVertex,  // BMW_CONNECTED_VERTEX
}

/// Walk delimiters stop traversal at marked boundaries (seams, sharp edges,
/// material changes, n-gons). Operators use these to scope a walk.
struct WalkerFlags;   // BMW_FLAG_* (e.g. test-hidden)
struct WalkerDelimit; // BMW_DELIMIT_* (seam / sharp / material / ngon ...)

/// Initialise a walker. The `mask_*` operator-flag selectors (tool flags,
/// BMESH.md §7) restrict the walk to flagged elements; `layer` selects the
/// tool-flag layer to test.
fn BMW_init(w: &mut Walker, mesh: &Mesh, ty: WalkerType,
            mask_vert: i32, mask_edge: i32, mask_face: i32,
            flags: WalkerFlags, layer: i32);
fn BMW_begin(w: &mut Walker, start: Elem) -> Option<Elem>;
fn BMW_step(w: &mut Walker) -> Option<Elem>;
fn BMW_reset(w: &mut Walker);
fn BMW_end(w: &mut Walker);

// BMW_ITER(elem, &walker, start) expands to begin/step in a loop.
```

**Key walkers a porter will meet first:**

- **Shell walkers** (`VertShell` / `FaceShell` / `LoopShell`) — flood the
  connected component reachable from a start element. The basis for
  "select linked", region operations, and component counting.
- **Edge loop / edge ring** (`EdgeLoop` / `EdgeRing`) — follow an edge loop
  along a quad strip, or the ring crossing it; the basis for loop select, loop
  cut, and ring-based bevels. Their delimiters decide where a loop terminates
  (n-gons, poles, marked edges).
- **Face loop** (`FaceLoop`) — the strip of faces a face loop passes through.
- **Island** (`Island` / `IslandBound`) — faces reachable without crossing a
  delimiter edge; the basis for UV-island-style grouping and seam-bounded
  region operations.

A compatibility layer can implement walkers entirely on top of the iteration
and query surface (§6–7) plus a per-walk visited set; they introduce no new
structural requirements.

---

## 9. Flags, marking, and selection

Every element carries persistent header flags and a transient tool-flag layer
(see `BMESH.md` §6–7 for the model). The access surface a port needs:

```rust
enum HFlag { Select, Hidden, Seam, Smooth, Tag, InternalTag } // BM_ELEM_*

fn BM_elem_flag_test(elem: Elem, flag: HFlag) -> bool;
fn BM_elem_flag_enable(elem: Elem, flag: HFlag);
fn BM_elem_flag_disable(elem: Elem, flag: HFlag);
fn BM_elem_flag_toggle(elem: Elem, flag: HFlag);
fn BM_elem_flag_set(elem: Elem, flag: HFlag, value: bool);
fn BM_elem_flag_merge(a: Elem, b: Elem);   // OR flags across two elements
```

The individual header-flag identifiers are named here so that other guides may
use them as conceptual anchors:

| Anchor | Domain(s) | Meaning |
|---|---|---|
| `BM_ELEM_SELECT` | vert, edge, face | Selected. Domain-consistent (below). One of the selection bits a create-from-example copy does not carry (below). |
| `BM_ELEM_HIDDEN` | vert, edge, face | Hidden from the editor. |
| `BM_ELEM_SEAM` | edge | The edge is a UV-unwrap **seam**. Purely a marker: nothing in the kernel reads it except operators that explicitly delimit or propagate on it. |
| `BM_ELEM_SMOOTH` | edge, face | **Positive-presence for smooth.** An edge is "**sharp**" precisely when this flag is *cleared*; there is no separate sharp bit. On a face it selects smooth vs. flat shading. |
| `BM_ELEM_SELECT_UV` | face, loop | UV-editor selection. On a loop it marks the corner's UV vertex as selected; on a face, the face as selected in the UV editor. |
| `BM_ELEM_SELECT_UV_EDGE` | loop | UV-editor selection of the UV edge that starts at this corner. It shares its bit with `BM_ELEM_SEAM`, which loops do not use. |
| `BM_ELEM_TAG` | vert, edge, face | A general-purpose **work marker**. No operator clears it on return as a matter of course, but any operator may overwrite it, so do not rely on it across a call unless that operator's guide says so. This is why an operator that keys a terminal sweep or an output harvest on it must control the tag state of everything it mints ([`BMESH.md`](BMESH.md) §13). |
| `BM_ELEM_INTERNAL_TAG` | all | Reserved for kernel-internal bookkeeping; an operator should not rely on its value across a call. |

An element created without an example starts with no header flag set, except
that a new edge has `BM_ELEM_SMOOTH` set. A new edge is therefore smooth (not
sharp) and not a seam, and a new face is flat.

The **selection bits** of each domain are the flags a create-from-example
copy ([`BMESH.md`](BMESH.md) §13) leaves on the destination instead of taking
from the source:

| Domain | Selection bits |
|---|---|
| vert, edge | `BM_ELEM_SELECT` |
| face | `BM_ELEM_SELECT`, `BM_ELEM_SELECT_UV` |
| loop | `BM_ELEM_SELECT`, `BM_ELEM_SELECT_UV`, `BM_ELEM_SELECT_UV_EDGE` |

Every other header flag, hidden and the tags included, comes from the source.
A freshly created destination has its selection bits clear, so the copy comes
out unselected.

Selection is more than the `Select` bit. The implications across domains are kept
consistent, and the mesh has two records beside the flags:

- The **active face** is one face of the mesh, or none.
- The **selection history** is an ordered list of elements. Its last entry is the active
  element.

```rust
/// Set selection on an element, flushing the implication across domains
/// (selecting a face selects its edges and vertices, etc.).
fn BM_elem_select_set(mesh: &mut Mesh, elem: Elem, select: bool);
fn BM_vert_select_set(mesh: &mut Mesh, v: Vert, select: bool);
fn BM_edge_select_set(mesh: &mut Mesh, e: Edge, select: bool);
fn BM_face_select_set(mesh: &mut Mesh, f: Face, select: bool);
// `*_noflush` variants set the bit without propagating across domains.

/// Recompute the consistent selection state across domains.
fn BM_mesh_select_flush(mesh: &mut Mesh);
fn BM_mesh_select_mode_flush(mesh: &mut Mesh);

/// The last entry of the selection history, if it is a vertex.
fn BM_mesh_active_vert_get(mesh: &Mesh) -> Option<Vert>;
/// The active face. With `selected`, only if it is selected. With `fallback`, a mesh
/// that has no such face gives the latest face in the history that is not hidden (and
/// is selected, under `selected`), and failing that the first selected face in storage
/// order.
fn BM_mesh_active_face_get(mesh: &Mesh, fallback: bool, selected: bool) -> Option<Face>;
fn BM_mesh_active_face_set(mesh: &mut Mesh, f: Option<Face>);
// Selection-history management: BM_select_history_store / _remove / _clear /
// _active_get / _validate.
```

Bulk flag operations operators use: `BM_mesh_elem_hflag_enable_all`,
`BM_mesh_elem_hflag_disable_all`, `BM_mesh_elem_hflag_count_enabled`.

**What changes the active face.** Deleting a face clears the active face if it was that
one. Deleting any element takes it out of the selection history, and the selection flush of
many operators drops entries that are no longer selected. Some calls also move the active face
to another face:

| Call | The face that becomes active | Operators that can reach it |
|---|---|---|
| Split | the clone of an active face named in `geom` ([`operators/SPLIT.md`](operators/SPLIT.md) §3.2) | `split` |
| Region extrude | the duplicate of an active input face, whether or not the originals are deleted ([`operators/EXTRUDE.md`](operators/EXTRUDE.md) §12) | `extrude_face_region`, `solidify`, `spin` unless it duplicates |
| Duplicate with `use_select_history` set | the clone of a copied active face ([`operators/DUPLICATE.md`](operators/DUPLICATE.md) §1) | `duplicate`, `extrude_face_region` |
| `BM_faces_join` | the joined face, if an input was active and is deleted ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §9) | `dissolve_faces`, `dissolve_edges`, `dissolve_verts`, `dissolve_limit`, `join_triangles`, `connect_verts_concave`, `unsubdivide`, `contextual_create`, `triangle_fill` |
| `BM_edge_rotate` | the new face that stands for the active one ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §9, "Edge rotate") | `rotate_edges`, `beautify_fill`, `triangle_fill`, `bridge_loops` |
| Weld | the face already on the new corners, if the active face is dropped as its double ([`operators/WELD_VERTS.md`](operators/WELD_VERTS.md) §5.3) | `weld_verts`, `remove_doubles`, `pointmerge`, `collapse`, `dissolve_degenerate`, `mirror`, `symmetrize`, `bridge_loops` |

`triangle_fill` joins and rotates only the faces of its own fill, and `bridge_loops` rotates
only those of its own bridge. They move the active face that way only if the fill or the bridge
took over a face that was already there. Discrete extrude does not move the active face. It
deletes its input faces, so an active one is cleared.

Some calls rewrite the selection history:

- **Weld** first follows each entry that was merged away to the element it ends up merged
  into. That element keeps one entry, at the place of the first entry that leads to it, but
  only if it was in the history itself before the weld. Otherwise the entry is dropped.
- **Duplicate, region extrude and edge-only extrude**, with `use_select_history` set, replace
  each entry that was copied with its copy and drop every other entry.
- **Discrete and per-vertex extrude**, with `use_select_history` set, replace each entry that
  was copied with its copy and leave every other entry. If discrete extrude copies an edge or
  vertex once for each of several input faces, the entry names the last copy.
- **Mesh intersection** (`BM_mesh_intersect`), a tool and not an operator, empties the history.

**Porting note.** Reproduce the *flush* semantics (cross-domain selection implication). The
active face and the selection history are for an editor. Operators, Euler operators and
queries read them only to keep the two records themselves up to date. Neither decides which
elements are made, kept or deleted, their order, their flags, layer values or normals, or what
an output slot lists. An implementation that stores neither matches in all of these. One that
stores them has to follow the rules above. The branch of contextual create that would build
edges from the history is disabled
([`operators/CONTEXTUAL_CREATE.md`](operators/CONTEXTUAL_CREATE.md) §9). The helper that picks
the corners for interactive editing of custom normals does choose by the history. It belongs to
the editor, and no operator calls it.

---

## 10. Index and table management

Random access by index, and the dirty-bit discipline that keeps it cheap (the
model is `BMESH.md` §5). The entry points a port needs:

```rust
fn BM_elem_index_get(elem: Elem) -> i32;       // read the cached dense index
fn BM_elem_index_set(elem: Elem, index: i32);  // set it (marks the domain dirty)

/// Assign dense indices to every element of the given domains (no-op if clean).
fn BM_mesh_elem_index_ensure(mesh: &mut Mesh, domains: DomainMask);
/// Build the index → element lookup tables for the given domains.
fn BM_mesh_elem_table_ensure(mesh: &mut Mesh, domains: DomainMask);

fn BM_vert_at_index(mesh: &Mesh, index: usize) -> Vert;  // requires a current table
fn BM_edge_at_index(mesh: &Mesh, index: usize) -> Edge;
fn BM_face_at_index(mesh: &Mesh, index: usize) -> Face;
// `*_at_index_find` variants walk instead of requiring a built table.
```

`DomainMask` is an OR of vert/edge/face selectors, so a caller ensures only the
domains it needs. **Porting note:** any mutation invalidates indices/tables for
the affected domain; an algorithm that interleaves `*_ensure` with creation/
deletion must re-ensure, exactly as it does against BMesh.

---

## 11. Custom data and interpolation

Per-element attribute layers (UVs, colours, weights, …) and the hooks that blend
them when topology changes. The data model and interpolation semantics are in
`BMESH.md` §9–10; the porting-relevant access and interpolation surface:

```rust
/// Add / remove a named attribute layer on a domain (vert/edge/loop/face).
fn BM_data_layer_add_named(mesh: &mut Mesh, domain: ElemKind,
                           layer_type: CDType, name: &str);
fn BM_data_layer_free(mesh: &mut Mesh, domain: ElemKind, layer_type: CDType);

/// Typed read/write of one layer's value on one element (by layer offset).
fn elem_get_float3(elem: Elem, offset: usize) -> Vec3;
fn elem_set_float3(elem: Elem, offset: usize, value: Vec3);
// ... and the float / float2 / float4 / int variants.

/// Copy all attribute values (and chosen header flags) from one element to
/// another of the same kind. This is a *verbatim block copy* of the source
/// element's customdata into the destination — no interpolation, no blending.
/// For a face it carries the per-face layers, `mat_nr`, the stored normal, and
/// the non-select header flags; for a loop it carries the per-corner (per-loop)
/// layers and the non-select header flags; for a vertex, the per-vertex layers,
/// the stored normal, and the non-select header flags; for an edge, the per-edge
/// layers and the non-select header flags. **"Non-select header flags" includes
/// the general-purpose tag bit** — the destination keeps only its own selection
/// state and inherits every other flag, so an operator that both tags its working
/// set and creates elements from tagged examples must clear the tag on each
/// created element (`BMESH.md` §13). It does **not** touch a face's
/// loops: copying face attributes with this hook leaves the destination face's
/// per-corner loop data untouched (still default, if the face was just created).
fn BM_elem_attrs_copy(src_mesh: &Mesh, dst_mesh: &mut Mesh, src: Elem, dst: Elem);

/// Seed each loop of `f` with per-corner customdata copied — *verbatim*, not
/// interpolated — from the face on the other side of each of `f`'s edges.
/// For every edge of `f`, the radially-adjacent loop on the neighbouring face
/// (if any) is the source; its corner attributes are block-copied onto the two
/// loops of `f` that sit at that edge's endpoints, **matched by vertex** (the
/// destination corner at vertex `v` receives the source corner at the same
/// vertex `v`). Because the pairing is by shared edge and shared vertex, the
/// neighbour's corner *count* and winding are irrelevant — there is no global
/// corner-index alignment and no broadcast from a single "first" corner; each
/// of `f`'s corners is filled independently from whatever face is across the
/// edge that touches it. A corner whose surrounding edges have no other face
/// keeps its default loop data.
///
/// **Write-once per corner — first shared edge in loop-iteration order wins.**
/// Each corner of `f` sits on two of `f`'s edges, and both may carry a (distinct)
/// neighbour. The walk visits `f`'s loops in loop order; a destination corner is
/// written **at most once** — by the *first* shared edge reached that touches it
/// — and a corner already filled is **not** overwritten by a later edge's
/// neighbour. So when two differently-attributed neighbours meet at one corner,
/// the earlier-visited edge supplies that corner and the later edge's would-be
/// write to it is dropped (the later edge still fills its other, as-yet-unwritten
/// endpoint). The precedence is exactly the loop-iteration order of `f`'s edges;
/// it is not a blend of the two and not last-writer-wins.
///
/// The optional `filter_fn` can veto individual
/// source corners. This is how an operator that builds a new face abutting
/// existing geometry makes the new face's corners blend continuously into the
/// neighbour's, *after* `BM_elem_attrs_copy` (or the `template` argument of
/// `BM_face_create_verts`) has handled the per-face layers.
fn BM_face_copy_shared(mesh: &mut Mesh, f: Face, filter_fn: Option<LoopFilter>);
```

The interpolation hooks — the functions the kernels and mid-level ops call when
they create geometry, so new elements inherit blended attributes:

```rust
/// Blend a new loop's attributes from the loops of `src_face` at the
/// position of `dst`. `interp_vertex_layers` also pulls vertex-domain
/// attributes onto the loop's vertex; `interp_multires` blends multires
/// grid data when present.
fn BM_loop_interp_from_face(mesh: &mut Mesh, dst: Loop, src_face: Face,
                            interp_vertex_layers: bool, interp_multires: bool);
/// Blend a new vertex's attributes from a face's vertices.
fn BM_vert_interp_from_face(mesh: &mut Mesh, dst: Vert, src_face: Face);
/// Write `dst`'s attribute layers from two vertices, or from two edges. `t` runs
/// from `src_a` at 0 to `src_b` at 1. Strictly between, each layer blends under its
/// own policy. At `t <= 0` every layer is copied from `src_a`, and at `t >= 1` from
/// `src_b`, layers with no interpolation included; nothing is written if that
/// source is `dst`. Position, normal and flags are not written. BMESH.md §10.4.2
/// lists the callers of the vertex form.
fn BM_data_interp_from_verts(mesh: &mut Mesh, src_a: Vert, src_b: Vert,
                             dst: Vert, t: f32);
fn BM_data_interp_from_edges(mesh: &mut Mesh, src_a: Edge, src_b: Edge,
                             dst: Edge, t: f32);
fn BM_data_interp_face_vert_cd(mesh: &mut Mesh, /* loop blend on a face */ ...);

/// Re-bake the per-face multiresolution displacement grids of `dst_face` by
/// spatially sampling the grids of `src_face`. This is the whole-grid analogue
/// of the scalar interpolation hooks above: it operates on the `CD_MDISPS`
/// loop layer rather than ordinary corner attributes, and is what
/// topology-changing operators call when they build a face that must carry
/// over multires detail from a face whose corner count or winding it changed.
/// Presence-gated: a no-op unless the mesh's loop domain actually carries a
/// `CD_MDISPS` layer. See [`BMESH.md`](BMESH.md) §10.2.
fn BM_face_interp_multires(mesh: &mut Mesh, dst_face: Face, src_face: Face);
```

**Porting note.** To stay equivalent to BMesh (see
[`MESH_COMPARISON.md`](MESH_COMPARISON.md)), the compatibility layer must fire
the equivalent interpolation at the *same* creation sites: a new
vertex from `BM_edge_split` interpolates from the edge's endpoints, or copies one
of them whole at `t <= 0` or `t >= 1`; a new loop from `BM_face_split` copies the
original corner at its vertex; a loop at a vertex that `BM_face_split_n` inserts is
blended from the whole face as it was before the split (RADIAL_EDGE_STRUCTURE.md
§8.3.2). And it must apply the **per-layer-type** policy at each of those sites: the
policy is a property of the layer's *type*, not of whether its values look numeric,
and it is enumerated in [`BMESH.md`](BMESH.md) §10.1.4. (An earlier revision of this note
said that integer "id" layers must use nearest/copy rather than a numeric blend.
That was **wrong** and is retracted: the 32-bit integer property layer genuinely
blends — a float-accumulated weighted sum, rounded half away from zero — while the
8-bit and vector integer layers are not interpolated at all. There is no
nearest-source policy in BMesh's taxonomy. Note also that `mat_nr` is *not* a
customdata layer at all: it is a header field carried by the create-from-example
copy, not by any blend.)

Not every "inherit from a neighbour" site is an *interpolation*, though, and
conflating the two is a parity trap. When an operator creates a whole new face
adjacent to an existing one and wants the new face to look like its neighbour,
the BMesh pattern is two **verbatim copies**, not a barycentric blend:
`BM_elem_attrs_copy` (or the `template`/`f_example` argument of
`BM_face_create_verts`) handles the **per-face** layers, and
`BM_face_copy_shared` handles the **per-loop** layers by copying each new
corner's data from the radially-adjacent face's corner *at the same vertex*
across each shared edge. Neither step interpolates, and the per-loop step is
**vertex-matched per shared edge**, not a global corner-by-corner index map and
not a broadcast from the template face's first corner — so it is correct even
when the neighbour is an n-gon of a different corner count and winding than the
new face. Reserve `BM_loop_interp_from_face` / `BM_vert_interp_from_face` for
the genuinely-interpolated sites (a new corner whose position lies *inside* a
source face and must be barycentrically sampled), which is **not** what the new
face's shared corners use.

---

## 12. Building a compatibility layer

The mapping below is the spine of a shim that lets BMesh-shaped algorithms run
against another radial-edge implementation. Each BMesh API group rests on a
construct already defined in the companion documents.

The bar for "compatible" is **isomorphic**, not identical, output: a shim must
reproduce BMesh's *topological and attribute* result, but is free to differ in
element storage order, element indices, and exact float values within tolerance.
[`MESH_COMPARISON.md`](MESH_COMPARISON.md) defines this equivalence precisely
and is the assumed basis for the behavioural notes below.

**With one carve-out, which a shim author must read before relying on that
freedom.** "Free to differ in internal ordering" does **not** extend to the three
cycle entry pointers — a vertex's disk anchor, an edge's radial entry, a face's
loop head — nor to the *order* of a radial cycle, nor to a **face's winding** (the
direction its loop cycle is walked, as opposed to the set of corners it visits).
Those five facts are read back by later operators, and what those operators
compute from them lands in the mesh as topology, so a shim that seats them
differently diverges on the very axis the comparison *does* measure — just one
operator later. Winding is the easiest of the five to lose: a face and its
reverse have identical incidences, so an isomorphism check cannot separate them,
yet the next operator that needs an orientation reads the difference. The cycle
entries are seated and re-seated by the rules in
[`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §4.2 and §6.5; see
[`MESH_COMPARISON.md`](MESH_COMPARISON.md) ("The carve-out: cycle entries, radial
order, and face winding are *not* free") and `RADIAL_EDGE_STRUCTURE.md` §8's
carve-out for the argument.

| BMesh API group | Rests on |
|---|---|
| Element accessors (§2) | The element references of `RADIAL_EDGE_STRUCTURE.md` §4 |
| Create / kill (§3) | Element creation + the kill cascade, `RADIAL_EDGE_STRUCTURE.md` §8 / `BMESH.md` §13 |
| Kernel functions (§4) | The Euler operators, `RADIAL_EDGE_STRUCTURE.md` §8 |
| Mid-level functions (§5) | Compositions of the kernels (this doc) |
| Queries (§6) | Disk / radial / loop cycle walks, `RADIAL_EDGE_STRUCTURE.md` §4–6 |
| Iteration (§7) | The three cycles + mesh-wide element lists, `BMESH.md` §12 |
| Walkers (§8) | Iteration + queries + a visited set (this doc) |
| Flags / selection (§9) | Persistent flags + selection model, `BMESH.md` §6 |
| Index / tables (§10) | Index assignment + lookup tables + dirty bits, `BMESH.md` §5 |
| Custom data (§11) | Attribute layers + interpolation, `BMESH.md` §9–10 |

**Behavioural details a shim must reproduce** (the places a naive mapping
silently diverges):

- **Argument orientation.** Several functions take a reference element that
  fixes direction or which side is removed — `BM_edge_split`'s `t` from a
  named endpoint, `bmesh_kernel_split_edge_make_vert`'s `near_endpoint`,
  `*_collapse`'s `v_kill`. Preserve which element is named.
- **Returned vs. mutated in place.** Some functions return a new element and
  leave inputs valid; others mutate an input and return it. The return-value
  contracts above are part of the API.
- **Degenerate output contracts.** Collapses and dissolves may intentionally
  leave sub-triangle faces unless a `kill_degenerate_faces` flag is set; callers
  rely on the chosen behaviour.
- **Deferred deletion.** The `delete` flag distinguishes "free now" from
  "unlink and let the caller free later"; batch algorithms depend on the latter.
- **Custom-data side effects.** Creation sites interpolate attributes (§11);
  omitting this passes topology tests but corrupts UVs/colours/weights.
- **Tool-flag layers.** Operators tag working sets with pushed tool-flag layers
  (`BMESH.md` §7) and walkers test them via their `mask_*` arguments; the shim
  needs the same push/pop scratch-flag facility.
- **Index/table invalidation.** Mutations mark the affected domain dirty;
  algorithms that random-access between edits must re-ensure indices/tables.

**Above this layer.** The high-level operator framework (the `BMO_*` slot-based
operator interface — `BMESH.md` §8) and the catalogue of individual modeling
operators build entirely on the functions in this document. They are covered by
separate documentation; an algorithm ported against this reference will have the
substrate it expects.

That includes each operator's **slot enums** — the named integer values a
caller passes into an operator's input slots (subdivide's `quad_corner_type`
selector `INNERVERT / PATH / FAN / STRAIGHT_CUT`, its `smooth_falloff` curve
family, and so on). These are part of an operator's public parameter surface,
not of the element API, so they are anchored in the operator's own guide under
`operators/` — e.g.
[`operators/SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) §5 for
`quad_corner_type` (including its integer ordering, which a port must match
because the slot is an `int`) and §9.1.3 for `smooth_falloff`. Do not look for
them here.

---

## 13. Glossary and cross-references

- **Kernel / Euler function** — a topology primitive (`bmesh_kernel_*`) that
  changes element counts by ±1 while preserving every cycle invariant. Surgery
  detailed in `RADIAL_EDGE_STRUCTURE.md` §8.
- **Mid-level function** — a `BM_*` operation composing kernels into a useful
  unit (split, collapse, rotate, dissolve, join, splice, separate).
- **Domain** — the selector passed to `BM_iter_new` / `BM_ITER_*` naming which
  cycle or mesh-wide list to walk.
- **Walker (`BMW_*`)** — a multi-step connectivity traversal (shell, loop, ring,
  island) built on iteration + queries.
- **Header flag (`HFlag`)** — a persistent per-element bit (select / hidden /
  seam / smooth / tag). Tool flags (transient, layered) are separate; see
  `BMESH.md` §7.
- **Tool-flag layer** — a pushed/popped transient per-element flag bank used as
  operator scratch and as walker masks.

**Companion documents:** [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md)
(structure + Euler operators), [`BMESH.md`](BMESH.md) (storage, flags, slots,
custom data, iteration model).
