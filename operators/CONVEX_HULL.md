# Convex hull

This document describes the **convex hull** operator: the "wrap a point cloud
in its smallest enclosing polytope" tool. The operator takes a set of input
vertices (and, optionally, the edges and faces those verts already belong to),
computes the 3D convex hull of the vertex *positions*, and materialises that
hull as faces in the mesh — reusing existing geometry where it lands on the
hull and reporting, through a family of output slots, which input elements
ended up *inside* the hull rather than on it.

It is important to separate two concerns up front, because the firewall between
them is exactly what makes this operator tractable:

- **The hull *geometry*** — "given these points, which subset is extremal, and
  how do the extremal points connect into outward-wound faces?" — is a pure
  computational-geometry question with no mesh involved. It is specified
  entirely by the [Convex hull (3D) prerequisite](../../bmesh-parity/prerequisites/convex_hull.md),
  which this document does **not** re-derive. The prerequisite hands back a
  neutral, index-based `HullTopology`: a set of on-hull input-vertex indices
  plus a set of outward-wound n-gon faces over those indices.
- **The hull *surgery*** — "given that topology, what edges and faces do we
  create or reuse in the mesh, which input elements do we mark interior or
  unused, and how do we route everything into the output slots?" — is this
  operator's job, and it is what the rest of this document develops.

The operator is, in the radial-edge taxonomy, an *additive* operator with a
classification pass: it never splits or merges existing faces, it only **adds**
hull faces (and the edges they need) on top of the existing mesh, then
**classifies** every input element as on-hull, interior, unused, or a hole. It
deletes nothing itself — deletion of the elements it tags as unused is left to
the caller (see §1.3 and §7).

For the customdata machinery the face-creation step leans on — two *verbatim*
copies, never an interpolation — see [`../BMESH.md`](../BMESH.md) §10 and §11 of
[`../BMESH_API.md`](../BMESH_API.md). The **per-face** layers are copied from a
single neighbouring "example" face via the `BM_elem_attrs_copy` anchor (carried
by the `template`/`f_example` argument of `BM_face_create_verts`); the
**per-loop** layers are copied separately, corner-by-corner, from the face
radially adjacent across each edge via the `BM_face_copy_shared` anchor —
vertex-matched per shared edge, so a neighbour of any corner count or winding
works. Both are verbatim block copies; contrast the *interpolation* hooks
`BM_loop_interp_from_face` / `BM_vert_interp_from_face` in the same section,
which the hull does *not* use (the new face's shared corners take a neighbour's
value directly, they are not barycentrically sampled). The face-creation call
itself is the
`BM_face_create_verts` anchor in [`../BMESH_API.md`](../BMESH_API.md) §3
(Creation and deletion). For the "create this edge only if it doesn't already
exist" deduplication the surgery relies on throughout, see the
`BM_edge_create` no-double anchor in §3 and the `BM_edge_exists` / `BM_face_exists`
query anchors in §6.

---

## 1. Parameters

At the operator (BMOP) level the convex hull takes a single mixed-type input
buffer and exactly one knob:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `input` | mixed element set (verts ∪ edges ∪ faces) | (required) | The seed selection. Only the **vertices** drive the hull computation — every vertex in the buffer contributes its position to the point cloud. Edges and faces in the buffer are *not* a source of points (their endpoints are points only if those endpoints are themselves in the buffer); they are present so the classification pass (§4) can decide whether an input edge/face ended up on the hull, interior, or a hole. |
| `use_existing_faces` | bool | `false` | When set, a hull triangle that is entirely covered by a pre-existing input face (the face's loop spans the same three verts and all of that face's edges lie on the hull) is **not** materialised as a new face; the existing face is reused in place and additionally classified as a *hole* (see §5). When clear, every hull triangle is materialised regardless of whether an existing face already occupies that footprint. |

The operator emits **four** output buffers, all mixed-type element sets:

| Output | Type | Contents |
|---|---|---|
| `geom.out` | mixed element set | Every vert, edge, and face that lies **on the hull** — the new hull faces and their edges, plus any reused existing faces/edges, plus all on-hull vertices. This is the headline output: "the hull". |
| `geom_interior.out` | mixed element set | Input elements that ended up strictly **inside** the hull: every input vertex not extremal, every input edge not on the hull, and all input faces minus those reused as holes (§4.2, §5). |
| `geom_unused.out` | mixed element set | The subset of the interior elements that are **unused by anything outside the input set** — an interior vertex all of whose incident edges and faces are themselves input, an interior edge all of whose faces are input, every interior face. These are the elements a caller can safely delete without disturbing geometry it didn't select. |
| `geom_holes.out` | mixed element set | When `use_existing_faces` is set: the reused existing faces (and edges all of whose faces are reused) that the hull "punched through" — faces that lie on the hull surface but were already there. A caller building a watertight result around a pre-existing patch uses this slot to find the seam. Empty when `use_existing_faces` is clear. |

There is no `delete_unused`, `make_holes`, or `make_ngons` parameter on the
BMOP itself. Those are **editor-tool** decisions layered *on top* of the
operator: the interactive convex-hull tool runs this BMOP and then, per its own
UI toggles, deletes the elements named in `geom_unused.out` and/or applies a
limited-dissolve to the faces named in `geom_holes.out` ∪ `geom.out` to merge
coplanar hull triangles into n-gons. The BMOP's contract is to *classify and
report*; the
*acting on* that classification belongs to the caller. A loopmesh consumer that
wants the editor's "delete unused" behaviour composes this operator with
[`DELETE.md`](DELETE.md) over the `geom_unused.out` set; one that wants n-gon
merging composes it with [`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md) over
`geom_holes.out` ∪ `geom.out`.

### 1.1 Why only verts drive the cloud

The hull is a property of *positions*. An edge or face in the input contributes
nothing geometrically that its endpoints don't already contribute. The reason
edges and faces are accepted in the input buffer at all is the classification
pass: the operator wants to tell the caller "this edge you gave me is now an
interior chord", "this face you gave me is buried inside the hull and is safe to
delete", or "this face happens to coincide with a hull facet, so I reused it as
a hole". Without the edges/faces in the input, the operator could still build
the same hull, but it could not report that finer-grained classification.

### 1.2 The minimum-input guard

The operator requires **at least three input vertices**. Fewer than three
points cannot bound a 2D facet, let alone a 3D polytope, so the operator
cancels with an error and makes no changes. (Three collinear points, or any
number of coplanar/collinear points, *do* pass this count guard and are then
handled by the prerequisite's degenerate-hull paths — see §8. The guard is a
count, not a non-degeneracy test.)

### 1.3 The operator deletes nothing

This is worth stating as its own contract because it is the most common
surprise: the convex hull operator **never removes an element**. Interior and
unused input elements are *tagged and reported*, not killed. After the operator
returns, every input element is still in the mesh; the new hull faces sit *on
top of* the old geometry. The caller decides what to remove. This keeps the
operator non-destructive and composable, and it means an A/B comparison of the
operator's own output must account for the surviving interior geometry, not just
the hull surface (see §9).

---

## 2. The structural picture

For an input of eight cube-corner vertices (no edges, no faces — a loose point
cloud), the hull is the cube's surface:

```
   input: 8 loose verts            after: 8 verts + 12 hull edges
   (cube corners)                  + 12 hull triangles

        4───────5
       /│      /│              The hull is the cube's surface. Each of
      / │     / │              the 6 square facets is fanned into 2
     7───────6  │     ====>    triangles along one diagonal, giving
     │  0────│──1              6 × 2 = 12 hull triangles.
     │ /     │ /
     │/      │/                Per facet, with one diagonal each (the
     3───────2                 specific diagonal is back-end choice, §3.1):

   the six facets, each split along a diagonal:

     7─6        1─5        4─5        0─4        3─2        7─6
     │╲│   →    │╲│        │╲│        │╲│        │╲│        │╲│
     3─2        2─6        0─1        3─7        0─1        4─5
    (front)   (right)    (back)    (left)    (bottom)    (top)
```

The headline structural facts:

- **No vertex is created.** Every hull vertex is an *existing* input vertex —
  the operator never invents a point, it only selects extremal ones. (This is
  the property that makes the on-hull vertex positions exactly equal across any
  two correct implementations: there is no positional drift, because hull verts
  are input verts.)
- **Edges are created on demand, deduplicated.** Each hull facet's boundary
  edges are created with a "no-double" discipline: if the edge already exists in
  the mesh (because the two endpoints were already connected), it is reused
  rather than duplicated. So a hull built over a point cloud that already has
  some of its hull edges wired up will reuse those edges.
- **Faces are created (or reused) per hull facet.** Each facet of the computed
  hull becomes one or more faces in the mesh. The BMesh operator always
  **fan-triangulates** each facet before building faces, so a newly-created hull
  face is always a triangle (a cube hull is 12 triangles, not 6 quads); a facet
  maps to a single face only when a coincident face is *reused* rather than built.
  Fanning every facet to triangles is therefore the **parity-safe default**;
  building a coplanar facet directly as one n-gon is a deliberate parity
  *divergence* — it yields a strictly coarser face set than BMesh over that
  facet, so the two outputs are no longer isomorphism-comparable — **not** a free
  back-end choice (see §3.1). This is a separate axis from the harmless
  triangulation freedom noted there: *which* diagonal or fan apex a facet is split
  along is parity-neutral-but-non-isomorphic, whereas *whether* the facet is split
  at all is what breaks parity. The coplanar n-gon merge a user sees in the editor
  is a downstream post-pass (§1), not part of the operator's contract.
- **Input geometry survives, reclassified.** Input verts that aren't extremal,
  input edges that aren't hull edges, and (almost) all input faces remain in the
  mesh and are reported in the interior/unused/holes slots.

The radial-cycle consequence is purely additive: every newly-created hull edge
starts with a radial cycle of the hull faces incident on it (two, on a closed
manifold hull). Every reused existing edge gains the new hull face(s) in its
radial cycle on top of whatever was already there — which is how a hull built
over a partially-faced input can produce a non-manifold edge (an existing
interior face plus two hull faces all sharing one edge). The operator does not
prevent that; it is the caller's job to delete the interior face (via
`geom_unused.out`) if a manifold result is wanted.

---

## 3. How the operator consumes hull topology

The geometry half produces, for the input vertex positions, a hull as a set of
outward-wound facets. This operator's first job is to turn those facets into a
flat list of **outward-wound triangles** keyed by the original input vertices,
because the face-creation and edge-deduplication surgery is phrased per
triangle.

### 3.1 Facet → triangle fan

A hull facet of `k` vertices `(h0, h1, …, h_{k-1})` in CCW order is fanned into
`k − 2` triangles all sharing the facet's first vertex:

```
   facet (a quad on the cube):        fanned:

   h0 ─────────── h1                  h0 ─────────── h1
   │               │                  │ ╲             │
   │               │       ====>      │   ╲    t0      │
   │               │                  │  t1  ╲         │
   h3 ─────────── h2                  h3 ──────╲───── h2

   t0 = (h0, h1, h2)
   t1 = (h0, h2, h3)
```

Each triangle inherits the facet's outward winding (the fan preserves CCW
order), so every spawned triangle's outward normal points the same way as the
facet's. The vertex indices in each triangle are **input-cloud indices**, which
the operator maps straight back to the mesh's vertex handles — no remapping,
no new verts.

Two things follow from triangulating at this stage:

- **The materialised hull is a triangle mesh by default.** A cube hull comes out
  as 12 triangles (6 quad facets × 2), not 6 quads, *unless* a downstream
  limited-dissolve over `geom_holes.out` ∪ `geom.out` merges the coplanar pairs
  back into quads (§1). This is the BMesh operator's actual behaviour: its hull-math
  back-end may emit n-gon facets, but the operator triangulates them before
  building faces, and the n-gon merge is an editor-level post-pass, not part of
  the BMOP.
- **The triangulation choice is not part of the contract.** Which diagonal a
  quad facet is split along, and the fan-apex vertex chosen for a larger facet,
  are implementation details of the hull-math back-end. Two correct
  implementations can legitimately produce *different* triangulations of the
  same facet — same vertices, same facet, different diagonals — and both are
  valid. This is the central reason the operator's surgery is **not**
  isomorphism-comparable across back-ends (see §9 and the prerequisite's
  "Testing modes").

> Note on the loopmesh hull-math back-end: the in-tree quickhull
> ([prerequisite](../../bmesh-parity/prerequisites/convex_hull.md)) already
> merges coplanar facets into single n-gons before returning. The operator can
> therefore *either* fan each n-gon into triangles to mirror BMesh's
> triangulated output, *or* build the n-gon facet directly as a single face.
> The two differ only in the facet's interior triangulation, never in the hull
> surface or the on-hull vertex set. **The parity-safe default is to fan to
> match BMesh.** BMesh's BMOP *always* triangulates every built facet (§3.1);
> an n-gon-direct loopmesh output would therefore have a strictly coarser face
> set than BMesh over the same facet, so the two are **not** isomorphism-
> comparable — the §9 strategy-1 gate needs both sides on an identical
> triangulation. Building n-gons directly is thus a deliberate parity
> *divergence*, not a parity-neutral choice: it remains an unresolved back-end
> option (a consumer that never A/B-compares against BMesh might prefer it), but
> it must not be selected for any output that is meant to match BMesh's.

### 3.2 Outward winding is load-bearing

The hull-math output guarantees every facet is wound CCW as seen from *outside*
the hull (outward normal by the right-hand rule). The operator relies on this:
it creates each face with the vertex order the facet gives, so the resulting
mesh face's stored normal points outward. A downstream operator asking "what is
this hull face's normal?" gets a consistent outward answer, and the whole hull
surface has coherent winding. The operator runs under the normals-recalc flag,
so face normals are brought up to date as part of its commit pass regardless.

---

## 4. Classifying input elements

Before (and after) building faces, the operator walks the input and assigns each
element to one of the classification buckets that feed the output slots. The
classification is flag-based: each input element accumulates marker flags
(*input*, *interior*, *on-hull*, *unused*, *hole*) as the passes run, and the
output slots are filled at the end from those flags.

### 4.1 Initial tagging

Every input element is tagged *input*. Every input **vertex** is *additionally*
tagged *interior* up front — the operator optimistically assumes every input
vertex is buried, then *clears* the interior flag on any vertex that turns out
to be a corner of a materialised hull triangle (§6). Input **edges** and
**faces** are not pre-tagged interior; their interior status is decided in §4.2.

### 4.2 Interior edges and faces

After the hull triangles are known, the operator builds a lookup of every
**hull edge** — every undirected vertex pair that bounds some hull triangle.
Then:

- An input **edge** whose endpoint pair is *not* a hull edge is tagged
  *interior* — it is a chord buried inside the polytope.
- Every input **face** is tagged *interior*. A hull facet is never an input face
  *qua* input face: it is either freshly built or (under `use_existing_faces`)
  reused-and-reclassified. So all input faces start interior, and only the
  `use_existing_faces` path (§5) pulls some back out.

### 4.3 On-hull marking happens during face output

The *on-hull* flag (which feeds `geom.out`) is set as the faces are
materialised, not in a separate pass — see §6. Every vertex, edge, and face that
ends up on the built/reused hull surface is flagged on-hull at the moment it is
created or reused.

---

## 5. The `use_existing_faces` path

When `use_existing_faces` is set, the operator tries to *reuse* an existing
input face instead of building a new hull triangle on the same footprint. This
matters for workflows that hull a point cloud which already carries some faces
(e.g. bridging an existing patch into a hull): the existing faces shouldn't be
shadowed by a duplicate hull triangle stacked on the same three verts.

The reuse test, applied per hull triangle, is:

1. Find an existing face incident on the triangle's first vertex that contains
   all three triangle vertices in its loop (i.e. an existing face occupying the
   triangle's footprint).
2. Check that *every edge of that existing face* lies on the hull (is a hull
   edge per §4.2). A face is only reusable if it is entirely a hull face — a
   face with even one interior chord edge is not a clean hull facet and is not
   reused.

If both hold, the hull triangle is **skipped** (no new face built for it), the
existing face is *un-marked* interior, and it is tagged a **hole**. "Hole" here
means "a face that was already in the mesh and now coincides with the hull
surface" — the term comes from the watertight-fill use case, where these reused
faces are the patches the hull was built *around* and which the caller may want
to bridge into or punch out.

After the reuse pass, a hole-cleanup pass runs:

- A hole face that touches a **boundary edge** (an edge with fewer than two
  faces) is *un-marked* as a hole — it is on the border of the patch, not a true
  interior hole, so it isn't reported in `geom_holes.out`.
- An input edge **all of whose faces are holes** (and which has at least one
  face) is itself tagged a hole, so the holes slot reports the edges of the
  reused patch too, not just its faces.

When `use_existing_faces` is clear, none of this runs: every hull triangle is
materialised as a fresh face even if an identical face already exists, and the
`geom_holes.out` slot comes back empty.

---

## 6. Building the hull faces (the surgery)

This is the core radial-edge surgery. The operator walks the triangle list and,
for each triangle that was **not** skipped by the reuse pass (§5):

1. **Create (or reuse) the three boundary edges.** For each of the triangle's
   three vertex pairs, create the edge with a no-double discipline: if an edge
   already connects those two verts, reuse it; otherwise create a fresh edge.
   This is what lets a hull built over a partially-wired cloud reuse existing
   connectivity. See the `BM_edge_create` no-double anchor in
   [`../BMESH_API.md`](../BMESH_API.md) §3, and the `BM_edge_exists` query in §6.
2. **Find or create the face.** First check whether a face already spans exactly
   these three verts (the `BM_face_exists` query, [`../BMESH_API.md`](../BMESH_API.md)
   §6). If one does, reuse it (and clear any stale interior/hole flags on it — it
   is now a live hull face). If none does, create a fresh triangular face from
   the three verts, in the facet's outward winding (§3.2), passing a neighbouring
   **example face** so the new face inherits sensible per-face and per-loop
   customdata (the `BM_face_create_verts` anchor, [`../BMESH_API.md`](../BMESH_API.md)
   §3).
3. **Copy customdata from neighbours — two distinct steps, both verbatim, never
   an interpolation.** The new triangle inherits attributes by two *separate*
   block copies that target two *different* domains, and an implementer must keep
   them distinct to match BMesh:

   - **Per-face layers** (and `mat_nr`, the stored normal, non-select flags) come
     from the single **example face** chosen in §6.1, copied as part of the
     `BM_face_create_verts` call itself — the example face is passed as that
     call's template (`f_example`) argument, which performs a verbatim per-face
     `BM_elem_attrs_copy` ([`../BMESH_API.md`](../BMESH_API.md) §11). This step
     copies **only** the per-face data; it does *not* fill in the triangle's
     per-corner loop data. After it runs, the new triangle's three loops still
     hold *default* customdata.

   - **Per-loop (per-corner) layers** are filled in by a *second*, independent
     pass (`BM_face_copy_shared`, [`../BMESH_API.md`](../BMESH_API.md) §11) run
     immediately after the face is created. This pass does **not** read the
     example face as a unit and does **not** broadcast any single corner across
     all three. Instead it walks the new triangle's three edges and, for each
     edge that already carries a neighbouring face, copies that neighbour's
     corner data onto the triangle's two corners at that edge's endpoints,
     **matched by vertex**: the new corner at vertex `v` receives the neighbour
     corner at the same vertex `v`, verbatim. The pairing is *per shared edge*
     and *per shared vertex*, so the neighbour's corner count and winding are
     irrelevant — an n-gon neighbour with five corners and the opposite winding
     still supplies exactly the two corners that sit on the shared edge, and only
     those. A triangle corner whose touching edges have no other face keeps its
     default loop data.

     **Each destination corner is written at most once — first shared edge in
     loop-iteration order wins.** A triangle corner sits on *two* of the
     triangle's edges, and both of those edges may carry a (different) neighbour.
     When they do, the corner is **not** written twice and **not** overwritten:
     the pass walks the triangle's corners in loop order, and the *first* shared
     edge reached that touches a given corner supplies that corner's data; a
     corner already filled by an earlier edge is left untouched when a later
     edge's neighbour would otherwise write it. So the precedence is purely the
     loop-iteration order of the new face's edges — the earlier-visited edge of
     the two that meet at a corner wins that corner, and the later one's
     contribution to that corner is dropped (its contribution to its *other*,
     still-unfilled endpoint corner still lands). An implementer must apply this
     write-once guard per corner to match BMesh; greedily overwriting a corner
     from the last neighbour that touches it diverges whenever two
     differently-attributed neighbours meet at one corner.

   The net effect: a hull face that borders pre-existing geometry inherits that
   geometry's *look* — per-face appearance from one example neighbour, per-corner
   appearance stitched edge-by-edge from whatever faces lie across its edges — so
   the hull surface takes on the appearance of the geometry it abuts rather than
   carrying default/zero customdata. That abutting geometry is often one of the
   operator's own *input* faces (the example criterion in §6.1 accepts any face
   that is an input face or simply not yet flagged hull-output, not only external
   surrounding faces), so "blend into the existing mesh" covers both blending
   into the wider mesh and inheriting from the input patch itself. Crucially this is **(b) a vertex-matched per-corner
   copy**, *not* (a) a broadcast of the example face's first corner and *not*
   (c) a barycentric interpolation across the example face. When no neighbouring
   geometry exists at all (a hull over a pure loose-vert cloud), the example
   lookup returns nothing, the per-face data falls back to defaults, and every
   loop keeps default customdata.
4. **Flag the face, its edges, and its verts on-hull**, so they land in
   `geom.out`. Each triangle corner vertex additionally has its *interior* flag
   cleared (§4.1) — being a corner of a built hull face proves it is extremal.

### 6.1 Choosing the example face (per-face data only)

The **example face** governs only the **per-face** copy of step 3; the per-loop
data is sourced separately and per-edge (see below). It is found by scanning the
triangle's three edges *in order* and taking the first edge that has a usable
adjacent face, where "usable" means a face that is **either an input face or a
face not (yet) flagged as a hull-output face** — i.e. an already-present
neighbour that is not one of the new hull faces this operator is building. The
scan stops at the first such face found (edge 0 before edge 1 before edge 2, and
the first face encountered on that edge), so the example is deterministic given a
fixed edge/radial order but *position-dependent* in general. This is a
best-effort "blend into the surrounding mesh" heuristic: if the hull triangle
abuts existing geometry it copies that geometry's per-face look; otherwise the
per-face data falls back to defaults. Note "surrounding" is loose here — because
the criterion accepts any input face (not just external geometry), the example
is frequently one of the operator's own input faces rather than mesh outside the
selection. The choice of example face affects
customdata values, not incidence, and is **not** part of the strict topological
contract.

**The per-loop source is *not* the example face.** The per-corner data of step 3
does not come from this single example face at all — it comes from
`BM_face_copy_shared`, which independently sources each of the new triangle's
corners from the face radially adjacent across *that corner's* shared edge,
vertex-matched (step 3, second bullet). So the three corners of one hull triangle
can legitimately draw their loop data from up to *three different* neighbouring
faces (one per shared edge), and none of those need be the same face that
supplied the per-face data. An implementer that (incorrectly) reuses the single
example face as the per-corner source — e.g. broadcasting the example's first
corner onto all three triangle corners — will diverge from BMesh on exactly the
common case this operator is built for: a hull triangle wedged against an n-gon
neighbour, where the correct result gives each shared corner the neighbour's
value *at the matching vertex* and leaves the third (unshared) corner at default.

### 6.2 The skipped triangles

For triangles that *were* skipped by the reuse pass (§5), no face is built, but
the operator still walks their three input edges and flags any that are input
hull edges (and not already holes) as on-hull, so the reused patch's edges show
up in `geom.out`. The triangle's three verts are flagged on-hull as well. This
keeps the `geom.out` slot complete — it contains the whole hull surface, built
and reused alike.

---

## 7. Tagging unused elements

After the faces are built, the operator decides which interior elements are
*unused* — safe to delete because nothing outside the input set depends on them.
The rule, per element kind:

- An interior **vertex** is unused iff *every* edge incident on it is an input
  edge **and** every face incident on it is an input face. If the vertex is
  touched by any non-input edge or face, it is load-bearing for geometry the
  caller didn't select, so it is left alone.
- An interior **edge** is unused iff *every* face incident on it is an input
  face. (An interior edge with no faces is trivially unused — there's nothing
  outside the input holding it.)
- Every interior **face** is unused. (A face is a top-level element; if it's
  interior, nothing depends on it being kept.)

Elements that pass these tests are tagged for the `geom_unused.out` slot. This
is the slot a caller drives a delete from when it wants the editor's "build the
hull and throw away the buried geometry" behaviour: delete `geom_unused.out`,
keep `geom.out`. Because the unused test guards against non-input incidence, the
delete is safe — it removes only geometry wholly contained in the input
selection and buried by the hull.

---

## 8. Edge cases

- **Fewer than three input verts.** The operator cancels (the count guard, §1.2)
  and makes no changes; all output slots are empty.
- **Exactly three input verts (a triangle).** The hull is a single (degenerate,
  zero-volume) facet — two coincident triangles back-to-back, or a single
  triangle, depending on the hull-math degenerate path. The operator builds the
  hull facet(s) and reports the result. Three collinear verts produce a
  degenerate (segment) hull with no facet; the operator builds no faces.
- **All-coplanar input (e.g. a flat grid of points).** The hull is a flat
  polygon. The hull-math back-end returns a single planar facet over the 2D
  boundary, interior points culled. The operator fans that facet into triangles
  (§3.1) before face creation, so the materialised output is triangles by
  default; the coplanar-merge back into an n-gon is a downstream limited-dissolve,
  not part of this operator. It tags every culled interior point
  interior/unused. This is the *commonest* mesh-input case (any planar selection)
  and must be handled correctly, not as an error.
- **Collinear input.** The hull is a 1D segment (two extreme endpoints, no
  facet). The operator builds no faces; the two endpoints are on-hull (reported
  in `geom.out` as verts), every other input vert is interior/unused.
- **Coincident (duplicate) input verts.** The hull-math back-end deduplicates
  coincident positions before computing the hull, so duplicates never appear as
  distinct hull verts. A duplicate that isn't chosen as the hull representative
  is an interior vertex (it sits *on* the hull surface but isn't a hull corner);
  the operator's interior/unused tagging handles it like any other buried vert.
- **Input already fully faced (hull over a closed mesh).** With
  `use_existing_faces` clear, the operator stacks fresh hull triangles on top of
  the existing faces, producing non-manifold edges (existing face + hull face on
  the same edge). With `use_existing_faces` set, the existing hull-coincident
  faces are reused as holes and no duplicate is built. The interior faces (those
  buried inside the hull) are tagged interior/unused either way.
- **Input verts plus some interior chord edges.** The chord edges (not on the
  hull) are tagged interior; if all their faces are input (or they have no
  faces), they are also unused. The hull is built over the verts regardless of
  the chords.
- **Non-input neighbour geometry present.** A hull face built adjacent to a
  pre-existing non-input face copies that neighbour's customdata (§6.1), and the
  interior/unused tagging refuses to mark any input element unused if a non-input
  element leans on it (§7). This is what keeps the operator safe to run on a
  selection embedded in a larger mesh.
- **Hull facet larger than a triangle (≥ 4 coplanar extreme verts).** The facet
  is fanned into triangles (§3.1) before face creation, so the materialised
  output is triangles by default; the coplanar-merge back into an n-gon is a
  downstream limited-dissolve, not part of this operator.

---

## 9. Equivalence and testing

The convex hull operator is **not naively isomorphism-comparable** against
BMesh, and this is a structural fact, not a tolerance problem. The reason:

- The on-hull **vertex set** *is* exactly comparable — hull verts are copies of
  input verts, so there is no positional drift and the on-hull vertex *positions*
  agree exactly across any two correct implementations. (The prerequisite calls
  this out: the isomorphism blocker is topological non-uniqueness, not float
  drift.)
- The hull **facet decomposition into triangles** is *not* comparable — BMesh
  builds on Bullet's hull, loopmesh builds on the in-tree quickhull, and the two
  legitimately triangulate a coplanar facet along different diagonals (§3.1).
  Same hull surface, different interior diagonals — both valid, non-isomorphic.

So the canonical, whole-mesh isomorphism check that pins most operators
([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)) does **not** apply directly to
this operator's default output. There are three comparison strategies, in
increasing order of what they need (these mirror the prerequisite's "Testing
modes" — see [`../../bmesh-parity/prerequisites/convex_hull.md`](../../bmesh-parity/prerequisites/convex_hull.md)):

1. **Injected isomorphism (strict, operator-logic).** If the same hull-math
   back-end feeds *both* sides — i.e. both the BMesh and loopmesh operators build
   their faces from the *identical* hull triangulation — then the surgery output
   *is* isomorphism-comparable, because the only legitimate divergence (the
   triangulation) has been collapsed. On the loopmesh side this is exactly what
   the `ConvexHullProvider` trait enables: inject a back-end that returns the
   same triangle list BMesh used. On the BMesh side this needs a
   **standalone-callable hull shim** (`bms_convex_hull`) so the test can run
   BMesh's hull, capture its triangle list, and feed it to both operators. That
   FFI does **not** exist yet, so this strategy is not landable today.
2. **Full-stack invariants (always available).** Run loopmesh's own operator and
   assert hull *invariants* on the result rather than isomorphism: the output is
   globally convex, contains every input point, every hull face is planar /
   convex / outward-wound, adjacent coplanar facets appear as separate fanned
   triangles (the operator does *not* merge them — that merge only happens under
   a downstream `make_ngons` / limited-dissolve, which this strategy does not
   run), and the on-hull
   vertex set equals the extremal subset of the input positions (an exact,
   free check — hull verts are input copies). This needs the invariant /
   property mesh-comparison layer described in `bmesh-parity/FOLLOWUPS.md`, which
   is **not yet built**.
3. **Prerequisite-level property tests (already ✅).** The hull *math* itself is
   property-tested at the prerequisite level (random clouds plus degenerate
   fixtures). These do not exercise the operator's surgery, but they pin the
   geometry half that the surgery consumes.

Because neither strategy (1) nor (2) is landable today (strategy 1 is blocked on
the `bms_convex_hull` FFI shim; strategy 2 on the unbuilt invariant layer), a
runnable A/B scaffold for this operator is **deferred**. The operator's
surgery is fully specified here for implementation; the comparison harness is
the gating follow-up. When the `bms_convex_hull` shim lands, strategy 1 becomes
the strict A/B gate and the natural first scaffold to write.

Strong cases to cover once a comparison strategy exists (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed):

- **Eight loose cube-corner verts, `use_existing_faces = false`.** The canonical
  hull-of-a-point-cloud case; pins the basic surgery and the triangulated cube
  output.
- **Cube verts already faced, `use_existing_faces = true` vs `false`.** The
  contrast pair for the reuse path: `true` reuses the existing faces as holes
  and builds no duplicates (`geom_holes.out` populated); `false` stacks fresh
  hull triangles (non-manifold edges, `geom_holes.out` empty).
- **Point cloud with interior points.** Pins the interior/unused classification
  — the buried points must land in `geom_interior.out` and `geom_unused.out`.
- **Coplanar grid of verts.** Pins the flat-hull degenerate path (single planar
  facet, interior points culled).
- **Collinear verts.** Pins the 1D degenerate path (two endpoints on-hull, no
  faces built).
- **Mixed selection embedded in a larger mesh.** Pins the non-input-neighbour
  safety: interior input elements leaned on by non-input geometry must *not* be
  tagged unused.
</content>
</invoke>
