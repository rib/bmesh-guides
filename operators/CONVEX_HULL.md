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
  entirely by the [Convex hull (3D) prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/convex_hull.md),
  which this document does **not** re-derive. The prerequisite hands back a
  neutral, index-based `HullTopology`: a set of on-hull input-vertex indices
  plus a set of outward-wound n-gon faces over those indices. **The operator
  consumes only the second of these** — the facet list. The back-end's
  *vertex* list is never read, and on-hull status is never taken from it; see
  §3.1 and §4.3, where that distinction becomes decisive on degenerate input.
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
copies, never an interpolation — see §10 of [`../BMESH.md`](../BMESH.md) for the
layer model, and §11 of [`../BMESH_API.md`](../BMESH_API.md) for the copy hooks
themselves. The **per-face** layers are copied from a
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
| `use_existing_faces` | bool | `false` | When set, a hull triangle that is already covered by an existing face is **not** built as a new face; that face is reused in place and additionally classified as a *hole*. The candidate test is precisely §5's — **any** existing face incident on the triangle's first vertex whose loop **contains** the triangle's three verts (it need not be an *input* face, and it may be an n-gon with more corners than the triangle), all of whose edges are hull edges. Read §5 for the exact rule; do not read this cell as a narrower one. When clear, every hull triangle goes down the ordinary build path (§6) — which still **find-or-creates**, so an existing face spanning *exactly* the triangle's three verts is found and flagged on-hull rather than duplicated. The flag is therefore *not* "reuse vs duplicate": what it adds is reuse of a merely-*containing* face (an n-gon) and the hole classification. §5.1 has the full split; the "flag clear ⇒ stacked duplicates" reading is wrong. |

The operator emits **four** output buffers, all mixed-type element sets:

| Output | Type | Contents |
|---|---|---|
| `geom.out` | mixed element set | Every element the operator flagged **on-hull** (§4.3): all corners of every materialised hull triangle, every edge of one (freshly minted or pre-existing and reused by the no-double rule), and every face the **build path** put there — whether it created that face or the find-or-create *found* one already spanning the footprint (§6 step 2). **The §5 *reused* face is not here.** A face reached by the `use_existing_faces` skip path is never flagged on-hull; it reaches the caller through `geom_holes.out` alone (§5, §6.2). Mind the term collision: a *found* face (build path) **is** in `geom.out`; a *reused* face (skip path) **is not**. This is the headline output: "the hull surface the operator built". |
| `geom_interior.out` | mixed element set | Input elements that did **not** end up on the hull *surface the operator materialised*: every input vertex that is not a corner of a materialised hull triangle (on any non-degenerate input this is exactly the non-extremal subset — but the rule is materialisation, not geometry, and the two part company on a degenerate cloud: §4.1, §4.3, §8), every input edge not on the hull, and every input face **minus the two sets of faces that get their interior tag cleared**: (i) the faces the §5 reuse pass un-marked on the skip path — including one the hole cleanup later un-holes as a border facet, which is therefore in neither this slot nor `geom_holes.out`; and (ii) the faces the build path's find-or-create **found** already spanning a hull triangle, whose stale interior flag §6 step 2 clears as it flags them on-hull. Set (ii) is easy to forget because it has nothing to do with `use_existing_faces`: it is the *build* path, so it runs on **both** settings of the flag, and it is the *only* face un-tagging that happens when the flag is clear (§4.3, §5.1). |
| `geom_unused.out` | mixed element set | The subset of the interior elements that are **unused by anything outside the input set** — an interior vertex all of whose incident edges and faces are themselves input, an interior edge all of whose faces are input, every interior face. These are the elements a caller can safely delete without disturbing geometry it didn't select. Note the "interior" here is the *settled* flag of the row above: a face that find-or-create **found** (or that §5 reused) has had its interior tag cleared, so it is never unused — a face lying on the hull surface must never be reported safe-to-delete (§4.3). |
| `geom_holes.out` | mixed element set | When `use_existing_faces` is set: the faces the §5 skip path reused and the hole cleanup left holed (a reused face touching a boundary edge is un-holed and lands in *no* slot, §5), plus every input edge all of whose faces are holes. These are the patches that lie on the hull surface but were already there — the ones the hull "punched through". A caller building a watertight result around a pre-existing patch uses this slot to find the seam. Empty when `use_existing_faces` is clear. |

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
cancels with an error and makes no changes.

**The guard is a count, not a non-degeneracy test.** Three collinear points, or
any number of coplanar or collinear points, *pass* it and run the operator's
full pipeline. What happens to them is decided downstream, by whether the
back-end's facets survive the three-corner rule of §3.1: a coplanar cloud has a
genuine ≥ 3-corner facet and is materialised like any other input, while a
collinear cloud has none, so the triangle list comes out empty and the operator
materialises nothing. Neither is a special-cased "degenerate-hull path" inside
this operator — both fall out of the ordinary passes, and §8 works the
consequences out.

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
   facet (a quad on the cube):            fanned along the h0–h2 diagonal:

   h0 ──────── h1                    h0 ──────── h1
   │           │                     │ ╲         │
   │           │                     │   ╲  t0   │
   │           │      ====>          │     ╲     │
   │           │                     │  t1   ╲   │
   │           │                     │         ╲ │
   h3 ──────── h2                    h3 ──────── h2

   t0 = (h0, h1, h2)
   t1 = (h0, h2, h3)
```

Keep the triangles in this order: facets as the back-end reports them, and within a facet
`t0`, `t1` and so on. Corner 0 of each triangle is the facet's first vertex `h0`. §6 builds
the triangles in list order, and the example faces depend on it (§6.1).

Each triangle inherits the facet's outward winding (the fan preserves CCW
order), so every spawned triangle's outward normal points the same way as the
facet's. The vertex indices in each triangle are **input-cloud indices**, which
the operator maps straight back to the mesh's vertex handles — no remapping,
no new verts.

**Facets with fewer than three corners are discarded.** The fan formula
`k − 2` already says so — a `k = 2` "facet" (a segment) or a `k = 1` one
(a point) yields zero triangles — but it is worth stating as a rule in its
own right, because it is the *only* thing the operator does with a
sub-dimensional hull. A hull-math back-end that reports the degenerate hull of
a collinear cloud as a two-corner facet, or that reports no facet at all, is
handled identically: the triangle list comes out **empty**, and the operator
proceeds through the rest of its passes with nothing to materialise. Nothing
downstream special-cases this — §4, §5, §6 and §7 all simply run over an empty
triangle list. The observable consequences are worked out in §4.1, §4.3 and
§8's collinear bullet.

Note also what the operator does **not** consume: the hull-math back-end's
*vertex list*. The back-end may well report the two extreme endpoints of a
collinear cloud as "hull vertices" — that is a correct statement about the
1D hull as a geometric object. But the operator never reads that list to
decide on-hull status; the only channel from hull-math into the operator is
the **triangle list** (§4.3). This distinction is invisible on any
non-degenerate cloud, where the two agree, and is decisive on a degenerate one,
where they do not.

Two further things follow from triangulating at this stage:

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
> ([prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/convex_hull.md)) already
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

**The pass order is load-bearing.** The flags are accumulated and amended by
successive passes, and several of the rules below are only well-defined
relative to what has already run — §6.2's "flag any input hull edge that is
*not already a hole*" is meaningless unless §5's hole-tagging has finished
first, and §5's reuse test reads the hull-edge lookup that §4.2 builds. Run
the passes in exactly this order:

1. **Tag inputs.** Every input element gets *input*; every input **vertex**
   additionally gets the optimistic *interior* pre-tag (§4.1).
2. **Build the triangle list.** Take the back-end's facets, fan each to
   triangles, discard sub-three-corner facets (§3.1).
3. **Tag interior edges and faces.** Build the hull-edge lookup from the
   triangle list; tag non-hull input edges *interior* and every input face
   *interior* (§4.2).
4. **If `use_existing_faces`: the reuse pass**, marking each hull triangle
   skipped and its covering face un-interior + *hole* (§5), **then the hole
   cleanup pass**, which un-holes border faces and hole-tags the fully-holed
   input edges (§5). Both of these finish *before* any face is built.
5. **The output pass** over the triangle list: build-path surgery for the
   un-skipped triangles (§6), skip-path bookkeeping for the skipped ones
   (§6.2). This is where every *on-hull* flag is raised and every interior
   pre-tag is cleared.
6. **Tag unused elements** from the settled interior flags (§7).
7. **Fill the four output slots** from the final flags (§1).

Steps 4 and 5 are the pair an implementation is most likely to invert — doing
the reuse/cleanup work lazily, inside the per-triangle output loop. Don't:
cleanup must be complete before the first triangle is output.

**Definition — a *materialised* triangle.** The rest of this document leans on
one term — *materialised*, and only that one; the guide's "consume" is reserved
for the operator's reading of the back-end's output (§3), never for a triangle.
So pin *materialised* here and use it nowhere loosely:

> A hull triangle from the §3.1 list is **materialised** iff the operator
> either **built** a face for it (the §6 build path — a fresh face, or an
> already-existing face that find-or-create *found* on the same footprint) **or
> reused** an existing face for it (the §5 `use_existing_faces` skip path, whose
> per-triangle bookkeeping is §6.2). Materialisation is about the
> *triangle*, not about whether a face object was newly allocated: a skipped
> triangle is materialised, because a face now covers it.

The two paths differ in what they do to the mesh — the build path mints faces
and edges, the skip path mints nothing — but they are **identical in their
effect on the *vertex and edge* classification**: both flag the triangle's three
corners on-hull, both clear those corners' interior pre-tag (§4.1, §6 step 4,
§6.2), and both flag the triangle's three edges on-hull. They part company on the
**face**, and only there: the build path flags its face on-hull (`geom.out`), the
skip path leaves the covering face un-flagged and reports it as a hole instead
(`geom_holes.out`, §5, §6.2). A triangle is *un*-materialised only when it
never existed in the first place — i.e. only when the §3.1 triangle list left it
out (or was empty).

### 4.1 Initial tagging

Every input element is tagged *input*. Every input **vertex** is *additionally*
tagged *interior* up front — the operator optimistically assumes every input
vertex is buried, then *clears* the interior flag on any vertex that turns out
to be a corner of a **materialised** hull triangle, in the sense defined at the
head of §4: on the build path in §6 step 4, and on the `use_existing_faces` skip
path in §6.2. Input **edges** and **faces** are not pre-tagged interior; their
interior status is decided in §4.2.

The pre-tag is *only* ever cleared by materialisation. There is no second
source of truth — the operator does not re-derive "is this vertex extremal?"
from the geometry, and it does not consult the hull-math back-end's vertex list
(§3.1). Being extremal is not what clears the flag; being a **corner of a
triangle the operator actually materialised** is. So a run whose triangle list is
empty clears *nothing*, and every input vertex survives the operator still
tagged interior — however obviously extremal it may look geometrically. That
is not a special case bolted on for degenerate input; it is what the
optimistic-pre-tag design says when you run it with no triangles.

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

The *on-hull* flag (which feeds `geom.out`) is set as the triangles are
materialised, not in a separate pass — see §6. Every vertex and edge of a
materialised triangle is flagged on-hull at the moment that triangle is
processed, on either path; a **face** is flagged on-hull only on the build path
(§6 step 2 — created or found), never on the skip path, where the covering face
is reported as a hole instead (§5, §6.2).

**On-hull is a consequence of materialisation, never an independent judgement.**
The flag is only ever raised from inside the per-triangle loop of §6 — on the
triangle's three corners, on the three edges it created or reused, and on the
face it built or found; and, on the `use_existing_faces` skip path, on the
skipped triangle's three **corners** and on the reused patch's input **edges**
(§6.2). It is never raised by a geometric test, and it is never seeded from the
hull-math back-end's vertex list. Two invariants follow. They decide the
*materialisation-driven* degenerate cases of §8 — the collinear cloud and the
coplanar one. (They are not the whole of §8: the coincident-duplicate case, for
instance, is settled before the operator ever sees the cloud, by the back-end's
dedup.)

- **Empty triangle list ⇒ empty `geom.out`.** No triangle, no loop iteration,
  no flag raised, nothing in the slot — not even the verts, and not even when
  the cloud plainly has extremal points.
- **On-hull and interior are exact complements over the input vertices.** A
  vertex is on-hull iff it is a corner of some **materialised** triangle — in
  the §4 sense, i.e. one whose face the operator *built* **or** *reused* — and
  its interior pre-tag is cleared iff exactly that (§4.1). Both branches of
  materialisation do both halves: §6 step 4 raises on-hull and clears interior
  on the build path, §6.2 does the same on the skip path. So "on-hull" and
  "interior" partition the input vertex set for *any* input, degenerate or
  not — there is no third state and no overlap.

  This is the invariant an implementer is most likely to break, and the way it
  breaks is asymmetric: the skip path is easy to read as "no face built, so
  nothing to do here", and an implementation that raises on-hull on a skipped
  triangle's corners but forgets to clear their interior pre-tag puts every hull
  corner of a fully-reused patch in **both** `geom.out` and `geom_interior.out`
  — and §7 then names those live hull vertices *unused*, i.e. safe to delete.
  Clearing the pre-tag on the skip path is not an optimisation; it is what keeps
  the two slots complementary.

- **Faces are *not* a two-way partition, and their interior flag has *two*
  clears.** Unlike verts, an input face is not simply "on-hull xor interior": the
  §5 reused face is in neither (it is a hole, or — un-holed as a border facet —
  in no slot at all, §5). What matters for `geom_interior.out` is instead that an
  input face leaves the interior set by **two independent routes**, and an
  implementation must fire both:

  1. the **§5 skip path** un-marks it interior (and holes it) — `use_existing_faces` only;
  2. the **§6-step-2 find-or-create** un-marks it interior (and flags it on-hull)
     when it *finds* the face already spanning a hull triangle's footprint.

  Route 2 is the one that gets missed, because it lives on the *build* path and
  therefore runs regardless of `use_existing_faces` — an implementation that
  reasons about interior-clearing only in terms of the reuse pass will never fire
  it when the flag is clear. The consequence is the face-side twin of the vertex
  bug above: hull a fully-faced tetrahedron with `use_existing_faces = false`, and
  all four faces are found (not duplicated, §5.1) and reported in `geom.out` —
  yet, with route 2 missing, they also keep their §4.2 interior tag, so §7 calls
  all four *unused*. The operator then simultaneously tells the caller "these four
  faces are the hull surface" and "these four faces are safe to delete".

On the collinear cloud the invariant lands the same conclusion it always did,
and for a sharper reason than "nothing is built": an empty triangle list means
nothing is built **and** nothing is reused, so *no* triangle is materialised on
either branch, no corner is flagged, no pre-tag is cleared, and every input
vertex comes back interior (§8).

---

## 5. The `use_existing_faces` path

When `use_existing_faces` is set, the operator tries to *reuse* an existing
input face instead of building a new hull triangle on the same footprint. This
matters for workflows that hull a point cloud which already carries some faces
(e.g. bridging an existing patch into a hull): the existing patch shouldn't be
shadowed by fresh hull triangles stacked across it. Note the reuse test below is
strictly **broader** than the find-or-create the build path already performs
(§6 step 2) — that one matches a face spanning *exactly* the triangle's three
verts, this one matches any face whose loop *contains* them. §5.1 works out what
that difference does and does not buy; the common misreading, that without this
flag a coincident face gets duplicated, is wrong.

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
to bridge into or punch out. A skipped triangle is nonetheless **materialised**
in the sense defined at the head of §4 — a face covers it — so its own
classification bookkeeping still runs in full: its three corners are flagged
on-hull *and* have their interior pre-tag cleared, and its input hull edges are
flagged on-hull. That is §6.2.

After the reuse pass, and **before** any face is built (§4's pipeline, step 4), a
hole-cleanup pass runs:

- A hole face that touches a **boundary edge** (an edge with fewer than two
  faces) is *un-marked* as a hole — it is on the border of the patch, not a true
  interior hole, so it isn't reported in `geom_holes.out`.
- An input edge **all of whose faces are holes** (and which has at least one
  face) is itself tagged a hole, so the holes slot reports the edges of the
  reused patch too, not just its faces.

**A border face un-holed by that first bullet lands in *no* output slot at
all** — and that is correct, not an oversight. It is not in `geom_holes.out`
(just un-holed); it is not in `geom_interior.out` or `geom_unused.out` (the
reuse pass already cleared its interior tag, and it is never re-tagged); and it
is not in `geom.out` (the skip path never flags the *reused face* on-hull —
only the skipped triangle's corners and the patch's input edges, §6.2). The
face survives in the mesh, untouched and unreported; its verts and edges are
still reported on-hull, so the caller still sees the hull surface it sits on.
Nothing downstream needs to name it: a caller deleting `geom_unused.out` won't
touch it, which is exactly the point of un-holing a border facet.

### 5.1 What the flag actually buys — it is *not* "reuse instead of duplicate"

When `use_existing_faces` is clear, none of the above runs: no triangle is
skipped, no face is un-marked interior by the reuse pass, no face is holed, the
cleanup pass does not run, and `geom_holes.out` comes back empty.

**But the flag-clear path does not mint duplicates.** Every hull triangle then
goes down the build path of §6, and that path's step 2 is a *find-or-create*: it
first asks whether a face already spans **exactly** the triangle's three verts,
and reuses it if so. So an existing face whose footprint coincides with a hull
triangle is **found**, not duplicated — no fresh face is allocated, no pair is
stacked on the same three verts, and no edge acquires a third radial face on that
account. The found face is flagged on-hull and its §4.2 interior pre-tag is
cleared (§6 step 2), so it lands in `geom.out` and in neither
`geom_interior.out` nor `geom_unused.out`. Hull a fully-faced tetrahedron with
the flag **clear** and the mesh still has four faces afterwards, all four on-hull,
nothing interior (§8).

What the flag adds over that baseline is therefore narrower, and is exactly two
things:

- **(a) Reuse of a face that merely *contains* the triangle**, not just one that
  matches it exactly. §5's test accepts any existing face whose loop contains the
  triangle's three verts and all of whose edges are hull edges — an n-gon with
  more corners than three qualifies. Find-or-create's exact-footprint test does
  **not** see such a face, so with the flag clear a hull triangle *is* built on
  top of it. This is the case the flag exists for: a quad-faced cube, whose hull
  facets fan to triangles (§3.1), has no face spanning exactly three verts, so
  with the flag clear the triangles genuinely do stack on the quads (§8's
  fully-faced bullet), and with it set the quads are reused as holes instead.
- **(b) The hole classification.** A face reached by §5's skip path reports
  through `geom_holes.out` and is *not* flagged on-hull, whereas a face reached by
  find-or-create reports through `geom.out` and *is* (§4.3, §6.2). The
  hole-cleanup pass — un-holing border faces, hole-tagging fully-holed input
  edges — exists only on this path.

So the difference the flag makes on an **exactly-coincident** face is purely
*which slot the face comes out of* (`geom_holes.out` vs `geom.out`); the mesh is
the same either way. The difference it makes on a **containing but
non-coincident** face (the n-gon) is structural: stacked triangles vs a reused
n-gon.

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

   - **Per-face layers** (and `mat_nr`, the stored normal, smooth, hidden and tag) come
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
   Note this implication runs one way only: **the converse fails.** An extremal
   vertex is *not* thereby a corner of a built face, because on a degenerate
   cloud there may be no built faces at all (§8's collinear bullet). "Corner of
   a materialised triangle" is the rule; "extremal" is a corollary of it on
   non-degenerate input, never a substitute for it (§4.1, §4.3).
5. **Select the face** if it is not hidden, with its edges and vertices (§6.3).

### 6.1 Choosing the example face (per-face data only)

The **example face** governs only the **per-face** copy of step 3; the per-loop
data is sourced separately and per-edge (see below).

Look for it when the triangle's turn comes, before creating the face. Take the triangle's
sides in order: corner 0 to 1, 1 to 2, then 2 to 0. On each side, walk the faces of the edge
in radial order from its radial entry. The first usable face is the example, and the search
stops there. If no side has one, the triangle has no example and its per-face data stays at
the defaults.

A face is usable or not according to what it is at that moment:

| Face | Usable |
|---|---|
| in the operator's input | always, also after a triangle has found it |
| in the mesh before the operator, but not in the input | until a triangle finds it (§6 step 2) |
| built earlier in this pass | never |

A face that is only reused by the §5 skip path has not been found, so it stays usable.

The result depends on two orders:

- **The order of the triangles** (§3.1). A face outside the input can be the example of the
  triangles built before the one that finds it, and not of those after.
- **The radial order.** A new face's corner goes in after the edge's radial entry and becomes
  the entry ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5). Say an
  edge has two old faces, both usable, that read `B, A` from the entry. The first triangle
  built on the edge takes `B`. The walk is then `new, A, B`, so the second takes `A`.

Example: hull a tetrahedron that has one face, on vertices 1, 2 and 3. Suppose the triangles
come in the order 1-0-2, 0-3-2, the one on the old face, 3-0-1. The first two copy the old
face and the third finds it. If the old face is in the input, the fourth copies it too. If
not, the fourth has no example.

The choice changes the layers, material and flags of the built faces, never the incidence.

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

For triangles that *were* skipped by the reuse pass (§5), no face is built — but
the triangle is still **materialised** in the §4 sense (a face now covers it: the
reused one), so its classification bookkeeping runs in full, exactly as on the
build path:

1. The operator walks the triangle's three input edges and flags any that are
   input hull edges (and not already holes) as on-hull, so the reused patch's
   edges show up in `geom.out`.
2. The triangle's three **verts are flagged on-hull**.
3. Those same three verts have their **interior pre-tag cleared** (§4.1) — the
   *same* clear §6 step 4 performs on the build path. This step is easy to lose,
   because the eye reads the skip path as "nothing to do". Losing it is the bug
   §4.3 warns about: the corners of a fully-reused patch would come back on-hull
   *and* interior, and §7 would then report live hull vertices in
   `geom_unused.out` as safe to delete.

Note what is **not** in that list: the **reused face itself is never flagged
on-hull**, on either sub-step. So `geom.out` is complete in *verts and edges*
across both paths — every corner and every edge of every materialised triangle
is in it, built and reused alike — but it is **not** complete in *faces*: it
carries the build path's faces only (created, or *found* by find-or-create,
§6 step 2). The skip path's reused face reaches the caller through
`geom_holes.out` alone (§5) — or, if the hole cleanup un-holes it as a border
facet, through no slot at all (§5). Keep the two words apart: a *found* face is
in `geom.out`; a *reused* face is not.

What the skip path's three steps *do* guarantee is the invariant §4.3 rests on:
on-hull and interior stay exact complements over the input verts, on both paths.

### 6.3 Header flags

| Element | Smooth (face), seam and sharp (edge) | Hidden |
|---|---|---|
| created face, with an example face | smooth if the example is | hidden if the example is |
| created face, without one | not smooth | no |
| created edge | not a seam, not sharp | no |
| face, edge or vertex that was already there | kept | kept |

The example's selection is not copied. The operator then selects each face it creates or
finds (§6 step 2), as follows:

- If the face is hidden, select nothing.
- Otherwise select the face, and each of its edges and vertices that is not hidden.

Nothing is deselected. Hull a loose cloud and every hull face, edge and vertex comes back
selected. A triangle skipped by the reuse pass (§6.2) selects nothing, so if every
triangle is skipped the selection does not change.

One operator call can build both hidden and visible faces. Hull the vertices of a
tetrahedron that has one hidden face, and leave the face out of the input. The faces built
before the hidden face is found take it as their example, so they are hidden and not
selected. Once found, it is a hull-output face and no longer usable (§6.1). A triangle built
after that has no example: it is visible and selected, and so are its visible edges and
vertices.

This selection is part of the operator. The selection flush comes after it, when an
outermost run returns ([`../BMESH.md`](../BMESH.md) §6).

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
- **Exactly three non-collinear input verts (a triangle).** The hull is a
  single zero-volume facet, which a back-end may report either as one triangle
  or as a back-to-back **oppositely-wound pair** (a double-sided polygon). Either
  report materialises the same single triangle, and here that is a *derivable*
  fact, not merely an observed one: a 3-corner facet fans (§3.1) to itself —
  `k − 2 = 1` triangle, no apex or diagonal to choose — and **every** rotation
  and reflection of a 3-corner loop names the same vertex triple. So the second,
  reversed facet's fan is bound to yield the same triple as the first's, and the
  no-double find-or-create (§6 step 2) absorbs it onto the face the first one
  built, whatever loop-start the back-end used. The mesh ends up with one
  triangle. All three verts are on-hull. Contrast the coplanar bullet below,
  where the same-looking absorption argument is **not** free. Three *collinear*
  verts fall under the collinear bullet further down instead.
- **All-coplanar input (e.g. a flat grid of points).** The hull is a flat
  polygon: a genuine 2D facet with `k ≥ 3` boundary corners, interior points
  culled. The facet **is materialised**, so the coplanar case is *not* degenerate
  from the classification's point of view: the boundary corners are on-hull in
  the ordinary §4.3 way, and the culled interior points are interior/unused in
  the ordinary §4.1 way. The materialised output is triangles by default (§3.1);
  the coplanar-merge back into an n-gon is a downstream limited-dissolve, not
  part of this operator. This is the *commonest* mesh-input case (any planar
  selection) and must be handled correctly, not as an error.

  Back-ends differ in whether they report the flat hull as **one** facet or as
  an **oppositely-wound pair** (as with the three-vert case above). With a pair,
  the operator fans *both* — and whether the second fan is harmlessly absorbed
  by the no-double find-or-create depends on a condition worth stating, because
  for `k ≥ 4` it does **not** follow from the no-double rule alone:

  > The second facet's fan is absorbed **iff its loop starts at an endpoint of
  > the first fan's diagonal(s)** — i.e. iff the two fans pick the same
  > triangulation.

  Fanning is apex-anchored on the facet loop's *first* corner (§3.1), and §3.1
  also says that apex is a free back-end choice. So for a quad facet
  `(h0, h1, h2, h3)` the first fan cuts the diagonal `h0–h2`. A reversed facet
  reported as `(h0, h3, h2, h1)` re-fans on that same diagonal and its two
  triangles are *found*, not built: absorbed, one quad's worth of two triangles
  in the mesh. But a reversed facet reported as `(h1, h0, h3, h2)` fans on
  `h1–h3` instead: neither triangle exists, so **two more faces are built and a
  second diagonal edge `h1–h3` is minted**, leaving the flat patch covered
  *twice* — four triangles, both diagonals present, every boundary edge carrying
  two faces. That is a legal outcome of the rules as written; absorption is
  therefore an **observed property of the hull-math back-end's loop ordering**,
  not a consequence of the operator's contract. It happens to hold for the
  engine both backends run today (its reversed facet starts at a diagonal
  endpoint), which is why the flat-hull A/B agrees — but note the mode-1 A/B
  *cannot* validate absorption in general, since injection feeds both sides the
  identical facet pair and so can never exhibit the disagreeing case. An
  implementer writing a new back-end must not assume the absorption; if it wants
  the single-covered patch it must either report the flat hull as one facet or
  keep the reversed facet's loop anchored at an endpoint of the first fan's
  diagonal.
- **Collinear input (the 1D hull).** The hull collapses to a segment. Whatever
  the back-end reports — a two-corner "facet", or no facet at all — it has fewer
  than three corners, so it is discarded and the triangle list comes out
  **empty** (§3.1). Nothing is materialised, and the whole of the operator's
  output follows from that by §4.1 and §4.3, with no special case required:

  - The mesh is **untouched**: no face is built, and — since edges are only ever
    minted as a side-effect of building a triangle (§6) — no edge is built
    either.
  - `geom.out` is **empty** — of verts as well as of edges and faces. This is
    the part that most often trips an implementor: the segment's two extreme
    endpoints are *not* reported on-hull. They are extremal, and the hull-math
    back-end may well name them as the 1D hull's vertices, but on-hull is not a
    geometric judgement and does not read that list — it is raised only on the
    corners of a triangle the operator materialised (§4.3), and there are none.
  - **Every** input vert is *interior*: with no triangle materialised, no
    vertex's optimistic interior pre-tag is ever cleared (§4.1). The endpoints
    are interior alongside the intermediates.
  - **Every** input vert is therefore also a candidate for *unused*, and passes
    §7's test whenever its incidence is wholly within the input (a loose point
    cloud passes vacuously). So a bare collinear cloud of `n` loose verts comes
    back with all `n` verts in `geom_interior.out` **and** all `n` in
    `geom_unused.out`.
  - **Input edges go the same way, with no extra rule.** A collinear *polyline*
    (the verts fed together with the edges wiring them up) is a perfectly
    reasonable input, and it needs no special handling either: an empty triangle
    list makes §4.2's hull-edge lookup empty, so *no* input edge's endpoint pair
    is a hull edge and every one of them is tagged **interior**; each is then
    *unused* under §7 whenever all of its faces are input (a bare polyline has
    no faces, so it passes vacuously). A collinear polyline of `n` verts and
    `n − 1` edges therefore comes back with all `2n − 1` elements in
    `geom_interior.out` and all `2n − 1` in `geom_unused.out`, and none in
    `geom.out` — the segment's edges are not hull edges any more than its
    endpoints are hull verts.
  - `geom_holes.out` is **empty**: holes are reused hull *facets* (§5), and with
    an empty triangle list there is nothing to reuse — even under
    `use_existing_faces`.

  The reading to resist is "the hull exists as a segment, so its endpoints must
  be on the hull". The operator's `geom.out` does not mean "geometrically
  extremal"; it means "on the hull surface the operator built". A 1D hull has no
  surface, so it has no on-hull elements, and the operator's honest report is
  that the entire input is buried — which is exactly the right thing for the
  slot's consumer, since a caller deleting `geom_unused.out` after a collinear
  hull deletes the whole degenerate selection rather than leaving two orphan
  endpoints behind.
- **Coincident (duplicate) input verts.** The hull-math back-end deduplicates
  coincident positions before computing the hull, so duplicates never appear as
  distinct hull verts. A duplicate that isn't chosen as the hull representative
  is an interior vertex (it sits *on* the hull surface but isn't a hull corner);
  the operator's interior/unused tagging handles it like any other buried vert.
- **Input already fully faced (hull over a closed mesh).** The outcome splits on
  whether an existing face's footprint **exactly matches** a hull triangle, not on
  the flag alone — and the tempting one-liner "flag clear ⇒ duplicates get
  stacked" is false in the matching case (§5.1):

  - *An existing face spans exactly a hull triangle* (a triangulated tetrahedron,
    say). With `use_existing_faces` **clear**, the build path's find-or-create
    (§6 step 2) **finds** that face: no fresh face, no stacked pair, no
    non-manifold edge. The found face is flagged on-hull and its interior pre-tag
    cleared, so it comes out in `geom.out` and in neither `geom_interior.out` nor
    `geom_unused.out`. With the flag **set**, §5's skip path reuses the same face
    instead and reports it through `geom_holes.out` (un-flagged on-hull, §6.2).
    Either way the mesh keeps exactly its original faces; the flag changes only
    *which slot* they surface in. A fully-faced tetrahedron hulled with the flag
    clear therefore ends with four faces, not eight.
  - *No existing face matches a hull triangle* (a **quad**-faced cube: the hull
    facets fan to triangles, §3.1, and no face spans exactly three verts). With
    the flag **clear**, find-or-create has nothing to find, so a fresh triangle is
    built on top of each quad and the quad's edges end up carrying the quad *plus*
    a hull triangle — **this** is where the stacked, non-manifold result comes
    from, and it is a consequence of the footprints not matching, not of the flag
    being clear. With the flag **set**, §5's *contains* test does match (the quad's
    loop contains the triangle's three verts, and all four of its edges are hull
    edges), so the quad is reused as a hole and nothing is stacked.

  The interior faces (those buried inside the hull) are tagged interior/unused
  either way.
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
modes" — see [`../../bmesh-parity/prerequisites/convex_hull.md`](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/convex_hull.md)):

1. **Injected isomorphism (strict, operator-logic) — landed; this is the gate.**
   If the same hull-math back-end feeds *both* sides — i.e. both the BMesh and
   loopmesh operators build their faces from the *identical* hull triangulation —
   then the surgery output *is* isomorphism-comparable, because the only
   legitimate divergence (the triangulation) has been collapsed. On the loopmesh
   side that is what the `ConvexHullProvider` trait enables: inject a back-end
   that returns the same triangle list BMesh used. On the BMesh side it needs the
   hull engine to be **callable standalone**, so a test can capture the very
   triangle list the BMOP will consume and hand it to the loopmesh operator too;
   the harness does exactly this and then A/Bs the two meshes through the
   ordinary `CanonicalMesh` isomorphism gate
   ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)). Because the surgery — the
   fan, the no-double edge/face discipline, the reuse skip, the customdata seed —
   is *deterministic given a fixed triangle list*, this strategy pins **all** of
   §§3–7 exactly, including the four classification slots. It is the strict gate
   an implementer should expect to be held to, and it is what caught (and now
   pins) the reuse-path and ordering divergences the guide's §5/§6 call out.
2. **Full-stack invariants (complementary) — landed.** Run loopmesh's *own*
   quickhull path and assert hull *invariants* on the result rather than
   isomorphism: the output is globally convex, contains every input point, every
   hull face is planar / convex / outward-wound, adjacent coplanar facets appear
   as separate fanned triangles (the operator does *not* merge them — that merge
   only happens under a downstream `make_ngons` / limited-dissolve, which this
   strategy does not run), and the on-hull vertex set equals the extremal subset
   of the input positions (an exact, free check — hull verts are input copies).
   Stronger still, since the convex hull of a point set is *unique*, a brute-force
   reference hull can be recomputed from the input cloud alone (every vertex
   triple is a candidate supporting plane, kept iff all points lie on one closed
   side) and the operator's triangles merged back into maximal planar facets, so
   the *facet-for-facet* face structure is pinned without any BMesh oracle at all.
   **The extremal-subset check is only valid where a hull surface exists**: on a
   collinear cloud the on-hull set is empty while the extremal subset is not (§8),
   so the degenerate arm of this strategy must assert the §8 rule (nothing
   materialised ⇒ empty `geom.out`, all verts interior + unused), *not* the
   extremal-subset identity. This strategy complements strategy 1 rather than
   replacing it: it validates loopmesh's own back-end (which strategy 1 collapses
   away by injection), while strategy 1 validates the surgery.
3. **Prerequisite-level property tests (already ✅).** The hull *math* itself is
   property-tested at the prerequisite level (random clouds plus degenerate
   fixtures). These do not exercise the operator's surgery, but they pin the
   geometry half that the surgery reads.

**What an implementer should do with this today.** Strategies 1 and 2 are both
live in `bmesh-compat-tests/tests/op_convex_hull.rs`, so a loopmesh change to
this operator is A/B-gated the moment it is written — there is no deferred
harness to build first. Every §8 case below is already pinned there, **except
one**: the collinear cloud's *slot classification*, which is carried as a single
runnable-but-`#[ignore]`d A/B pin,
`convex_hull_ab_collinear_cloud_slot_classification`. That pin encodes exactly
the §4.1 / §4.3 / §8 rule this document derives — BMesh materialises no triangle,
so `geom.out` is empty (verts included) and *every* input vert, endpoints
included, comes back interior + unused — against a loopmesh side that currently
reports the two extreme endpoints on-hull.

**Un-ignoring that test is the acceptance criterion for the collinear work**:
bring loopmesh in line with §8 (stop seeding `geom.out` from the back-end's 1D
vertex list; let the empty triangle list leave every interior pre-tag standing),
then drop the `#[ignore]`.

#### 9.1 The collinear fix is *not* a one-line change — four landed assertions encode the old rule

It will **not** "pass with no other change". Four currently-passing,
**non-ignored** assertions still encode the old two-endpoints-on-hull rule and
will go red the moment loopmesh is corrected. They are **part of the collinear
work**, not collateral damage, and restating them is the acceptance criterion's
second half:

- `convex_hull_collinear_cloud_no_faces_two_endpoints_on_hull` and
  `convex_hull_collinear_oblique_cloud_two_endpoints_on_hull`
  (`bmesh-compat-tests/tests/op_convex_hull.rs`) — both are strategy-2
  (loopmesh-only invariant) tests, both assert `on_hull == 2`, and both cite this
  document's §8 as their authority for a rule §8 now forbids.
- `HullInvariants::assert_collinear_hull_endpoints` and
  `HullInvariants::assert_interior_classification_collinear`
  (`bmesh-compat-tests/src/canonical.rs`) — the helpers those two call. The first
  *hard-asserts* that the operator's on-hull set is exactly the two extreme
  endpoints; the second asserts the interior set is "input minus the extremal
  subset". Both are the extremal-subset identity that strategy 2's own paragraph
  above says the **degenerate arm must not do**.
- the in-crate loopmesh unit test
  `collinear_cloud_builds_no_faces_two_endpoints_on_hull`.

At the **operator** level, every one of these must be restated to the §8 rule:
*`geom.out` empty (verts included), `geom_holes.out` empty, every input vert
interior **and** unused, mesh untouched.*

#### 9.2 The layer confusion is the root of the bug — keep the two statements apart

These helpers went wrong by taking a true statement from one layer and asserting
it of another. Both statements below are correct; only one of them is about this
operator:

| Layer | Statement | Truth | Where it is pinned |
|---|---|---|---|
| Hull math (prerequisite) | "The extremal subset of a collinear cloud is its two extreme endpoints." | **True — and stays true.** The collinear fix does not touch it. | Strategy 3, at the [prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/convex_hull.md) level. |
| Operator (this doc) | "Those two endpoints are therefore reported in `geom.out`." | **False.** On-hull is raised only on the corners of a *materialised* triangle, and a collinear cloud materialises none (§3.1, §4.1, §4.3, §8). | Strategy 1's `convex_hull_ab_collinear_cloud_slot_classification`. |

The second does **not** follow from the first, and the whole of §4.3 is the
argument for why. An extremal-subset cross-check is still welcome in the
collinear regime — but what it must be checked *against* is
`geom_interior.out`, which contains the endpoints (along with everything else),
and never `geom.out`, which contains nothing at all. Nothing else in this
operator has a known mesh-level divergence.

The cases the harness covers (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed) — and which any
re-implementation should cover:

- **Eight loose cube-corner verts, `use_existing_faces = false`.** The canonical
  hull-of-a-point-cloud case; pins the basic surgery and the triangulated cube
  output.
- **Already-faced input, `use_existing_faces = true` vs `false`.** The contrast
  pair for the reuse path — and it needs *both* footprint regimes of §5.1 / §8 to
  be honest:
  - *Triangulated input* (the faced tetrahedron the harness uses): `true` reuses
    the four faces as holes (`geom_holes.out` populated, `geom.out` carries no
    face); `false` **finds** the same four faces via find-or-create — it does
    *not* stack duplicates — so `geom_holes.out` is empty, `geom.out` carries all
    four faces, and `geom_interior.out` / `geom_unused.out` are empty. That is
    what `convex_hull_ab_use_existing_faces_false_faced_tetrahedron` and
    `convex_hull_ab_use_existing_faces_false_found_face_is_not_interior` pin.
  - *Quad-faced input* (a cube): `true` reuses each quad as a hole (the *contains*
    test, §5); `false` stacks two fresh hull triangles on each quad (non-manifold
    edges, `geom_holes.out` empty), because no face spans exactly three verts for
    find-or-create to find.
- **Point cloud with interior points.** Pins the interior/unused classification
  — the buried points must land in `geom_interior.out` and `geom_unused.out`.
- **Coplanar grid of verts.** Pins the flat-hull path (a materialised planar
  facet, fanned; interior points culled).
- **Collinear verts — the one case the landed harness does *not* yet pin.** The
  rule to cover is the 1D degenerate path of §8: nothing materialised, so the mesh
  is untouched, `geom.out` and `geom_holes.out` are **empty**, and *every* input
  vert — endpoints included — comes back interior *and* unused. The discriminating
  assertion is the endpoints: an implementation that leaks the hull-math
  back-end's 1D vertex list into `geom.out` reports them on-hull and fails here
  while passing every non-degenerate fixture. **Today the harness asserts the
  opposite**: its two collinear strategy-2 tests still encode the old
  two-endpoints-on-hull rule, and the only pin of the correct rule is the
  `#[ignore]`d `convex_hull_ab_collinear_cloud_slot_classification`. §9.1 lists
  exactly what has to be restated.
- **Mixed selection embedded in a larger mesh.** Pins the non-input-neighbour
  safety: interior input elements leaned on by non-input geometry must *not* be
  tagged unused.
