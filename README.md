# Radial-Edge Meshes, and the design of Blender's BMesh

These guides explain how to implement a **radial-edge mesh** for editing
3D surfaces. The first chapters describe how vertices, edges, faces, and
directed loops record connectivity, including non-manifold cases where
three or more faces share an edge. The operator guides trace how
extrude, dissolve, and bevel change those connections.

**Blender’s BMesh** is the worked example, with Weiler’s original
radial-edge structure as the foundation. The guides describe the data structures
and algorithms, so you can build your own radial-edge mesh library that matches
BMesh’s behavior.

Most of the content in this guide is AI generated, and there's a lot of
"load-bearing" fluff to wade through in the current writing style. Considering
the real lack of documentation on radial-edge meshes, I think it's still worth
publishing at this stage and hopefully the style and readability can improve
over time.

## Local guide preview

From this repository root, start the Zensical preview.

```sh
uvx --isolated zensical==0.1.3 serve
```

Open <http://127.0.0.1:8765/>. The preview rebuilds when you edit an existing
guide. Zensical follows the symbolic links in [`docs/`](docs/) to the original
Markdown and the published stills. When adding a guide, update the sidebar in
[`zensical.toml`](zensical.toml) and restart the preview. Edit the homepage in
[`docs/index.md`](docs/index.md). See the [Blender illustration workflow](blender/README.md)
for generating images to review.

To validate links and build the static site into `site/`, run
`uvx --isolated zensical==0.1.3 build --clean --strict`.

## Why radial-edge meshes?

A *boundary representation* describes a surface by its vertices, edges, and
faces together with the adjacency between them — "which faces meet at this
edge?", "which edges surround this vertex?", "what bounds this face?". Editing
operations (extrude, bevel, dissolve, subdivide, …) are mostly walks and small
local surgeries over those adjacencies, so the data structure that stores them
largely determines what is expressible and how fast it runs.

Classic half-edge and winged-edge structures assume a clean 2-manifold surface:
at most two faces per edge. Real editing — and especially the output of Boolean
operations — routinely produces **non-manifold** geometry: an edge shared by
three or more faces, wire edges, isolated vertices, surfaces pinched at a single
point. The *radial-edge* structure (Weiler, 1988) was designed to represent
exactly these cases, by letting an edge carry an arbitrary number of incident
faces and making the faces around an edge enumerable. That capability, in a
simplified form, is what underpins BMesh.

## The documents

Read in order; each builds on the previous.

1. **[`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md)** — the data
   structure itself. Weiler's original model, the simplification BMesh uses,
   the four elements (vertex / edge / loop / face) and the three cycles
   (disk / radial / loop) that wire them together, and the low-level **Euler
   operators** that mutate topology while preserving the structure's invariants.
   Start here.

2. **[`BMESH.md`](BMESH.md)** — the engineering layer a production system adds on
   top of the bare structure: data-oriented pooled storage, persistent flags and
   the selection model, transient tool-flag layers, the typed slot interface
   operators communicate through, custom-data attribute layers and their
   interpolation on topology changes (including the variable-length
   deform-weight layer, §10.4), index/lookup tables with dirty-bit
   maintenance, derived/cached data (including **face-normal computation** and
   its exact zero-area degenerate fallback, §11.1), and iteration. These are the
   ideas that make the structure scale and compose.

3. **[`BMESH_API.md`](BMESH_API.md)** — the shape of BMesh's low- and mid-level
   API (kernel/Euler functions, mid-level operations, queries, iteration macros,
   connectivity walkers, flags, indices, custom data), expressed as Rust
   pseudocode. This is the bridge to real algorithms: enough detail to build a
   compatibility layer over another radial-edge implementation, or to port BMesh
   operator algorithms onto one.

Alongside these, **[`MESH_COMPARISON.md`](MESH_COMPARISON.md)** explains how two
meshes can be checked for equivalence — by *isomorphism*, not exact equality —
which is the assumed basis for judging whether an implementation of any
radial-edge operation is compatible with BMesh (thus also guiding the level of
detail provided here). Read its **carve-out** ("cycle entries, radial order, and
face winding are *not* free") before relying on isomorphism as the whole
contract: the three cycle entry pointers, the order of a radial cycle, and each
face's winding are obliged to match even though a single isomorphism check
cannot see them.

Some algorithms are shared across multiple operators or contexts and earn
their own chapter so the per-operator docs can refer to them without
duplicating the detail:

- **[`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md)** — how
  BMesh turns an n-gon face into triangles. Covers the three-case dispatch
  (triangle / quad / n-gon), the 3D-to-2D axis-dominant projection, the
  quad-flip detection used by render-time tessellation, the five quad-method
  policies the destructive operator exposes, the ear-clipping kernel used
  for n-gons, and the diagonal-swap beautify pass. Shared between
  render-time tessellation and the destructive **triangulate** operator.

After the structural foundation, a growing set of per-operator chapters
distil the algorithms of the high-level modeling tools BMesh builds on top of
its Euler-operator core:

4. **[`EXTRUDE.md`](operators/EXTRUDE.md)** — the **extrude** family of
   operations: region extrude (the main subject — selection duplicated and
   side-walled), discrete per-face extrude, edge-only extrude, and per-vertex
   extrude. Input flagging and deletion classification, the duplicate
   sub-operator, wall construction with `use_normal_flip` /
   `use_normal_from_adjacent`, `use_keep_orig` for solidify-style chaining,
   the ortho-edge dissolve cleanup, and the wire / non-manifold / isolated-vert
   edge cases.

5. **[`INSET.md`](operators/INSET.md)** — the **inset** operation, in its two
   flavours (`inset_region` and `inset_individual`). Edge classification, per-vertex
   offset solver (`use_even_offset`, `use_relative_offset`, `use_edge_rail`),
   wall construction, loop-customdata merge at corners, the `depth` pass with
   its topological-distance length fallback, and the `use_outset` inversion.

6. **[`POKE.md`](operators/POKE.md)** — the **poke** operation: insert a
   centre vertex into a face and fan-triangulate around it. Covers the three
   `center_mode` formulae (`MEAN`, `MEAN_WEIGHTED`, `BOUNDS`), the
   `offset` lift along the face normal with `use_relative_offset` scaling,
   the customdata interpolation pattern (perimeter loops copy, apex loops
   interpolate once and reuse), and the output buffers.

7. **[`DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md)** — the
   **dissolve-verts** operation: remove a set of vertices and re-stitch
   the faces around each one into a single face per topologically
   connected fan. Covers the pre-dissolve classification (isolated /
   wire-only / edge-pair / manifold fan — interior *or* boundary /
   non-manifold), including why a boundary fan corner is dissolved rather
   than no-opped (join the interior spoke, then collapse the resulting
   2-valence vert), and the
   `use_face_split` pre-pass that keeps n-gon-vert removal from producing
   a wider n-gon, the `use_boundary_tear` pre-pass that opens holes at
   boundary input verts instead of healing them, and the four-phase
   surgery (GC seed + wire kill, edge-pair snapshot, per-edge face join,
   GC sweep + edge-pair collapse). Introduces the **fan walk** and
   **garbage-collect** infrastructure that the rest of the dissolve
   family reuses.

8. **[`DISSOLVE_EDGES.md`](operators/DISSOLVE_EDGES.md)** — the
   **dissolve-edges** operation: remove a set of edges and merge each
   input edge's two adjacent faces into one. Covers the per-edge
   classification (wire / boundary / manifold face-pair / self-radial /
   non-manifold), the `use_face_split` pre-pass (vert-centred,
   marking-criterion-driven) that mirrors the dissolve-verts pre-pass
   in shape, the `use_verts` post-pass with its chain-walk +
   T-junction + anti-degeneration candidate filters, the
   `angle_threshold`-gated angle test (blended raw + normal-axis
   angle), and the five-phase surgery sequencing. Reuses the
   garbage-collect infrastructure from `DISSOLVE_VERTS.md` and
   cross-links to the shared edge-pair collapse primitive.

9. **[`DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md)** — the
   **dissolve-faces** operation: take a set of faces and merge each
   topologically-connected (manifoldly-connected) subset into a
   single face. Covers the region walker that partitions the input
   via edges with **exactly two input faces on the radial** (whatever
   the radial's total length), and the many-input `BM_faces_join`
   primitive — whose headline contract is that it **never deletes an
   input face directly**: it constructs the union face over the
   region's *boundary*, then kills a collected set of interior edges
   and buried vertices, and the input faces die only as **collateral**
   of those kills. A region face incident to neither **survives**, with
   the union laid over the top of it. The `delete` sub-operator with
   `DEL_FACES` context appears only in the post-merge cleanup, and only
   to mop up those survivors. Also covers the two deletion channels and
   why they partition, the double-face detection, the
   boundary-cannot-chain failure mode, and the `use_verts` post-pass —
   a *simpler* form of dissolve-edges' post-pass with no chain-walk, no
   T-junction filter, and no angle gate, driven purely by the
   pre-merge "was this vert already an edge-pair?" snapshot.

10. **[`DISSOLVE_LIMIT.md`](operators/DISSOLVE_LIMIT.md)** — the
    **dissolve-limit** operation: greedy heap-driven coplanar
    simplification. The first *priority-driven* member of the
    dissolve family — inputs are candidate sets rather than strict
    work sets, and the operator pops the lowest-angle candidate
    next, stopping when the next pop would exceed the supplied
    limit. Covers the two-pass structure (edge pass first via
    `BM_faces_join_pair`, vert pass second via
    `BM_vert_collapse_edge`), the cost functions (cosine-domain
    for edges, multiplicatively-modulated radians for verts), the
    five-bit `delimit` bitmask (NORMAL / MATERIAL / SEAM / SHARP /
    UV) that hard-filters disqualified candidates, the silent
    `angle_limit` clamp to π/2, the `use_dissolve_boundaries`
    unconditional-sweep shortcut, and the degeneracy guard. Reuses
    the surgical primitives from dissolve-edges and dissolve-verts
    but adds entirely new priority-sweep + cost-function +
    delimit-filter machinery on top.

11. **[`DISSOLVE_DEGENERATE.md`](operators/DISSOLVE_DEGENERATE.md)** —
    the **dissolve-degenerate** operation: numeric cleanup pass that
    collapses input edges shorter than a `dist` tolerance and clips
    loop ears whose collinearity error is within `dist`. The fifth
    and final dissolve-family member, and the first *geometry-driven*
    sibling — the input edge set is a candidate filter, the actual
    work is gated by length / collinearity tests against vert
    coordinates. Covers the three-phase structure (short-edge mark,
    first batched `collapse`, ear-clip walk + second batched
    `collapse`), the collinearity-error metric (unit-vector chord
    length × shorter edge length), the per-shape ear surgery
    (equal-length triangle / non-triangle, asymmetric incoming-shorter
    / outgoing-shorter), and the caller-driven fixed-point loop
    required for full convergence. Composes the existing `collapse`
    BMOP and the `BM_edge_split` / `BM_face_split` Euler operators
    rather than owning new surgery primitives.

12. **[`DELETE.md`](operators/DELETE.md)** — the **delete** operation:
    BMesh's general-purpose geometry-removal utility. Unlike the dissolve
    family it does no re-stitching — it kills a seed set of elements and
    cascades the kill outward (or holds it back) according to a **context
    mode**. Covers the seven-mode context taxonomy
    (verts / edges / edges+faces / faces-only / faces / faces-keep-edges /
    tagged-only) and the three axes underlying it (seed dimension, downward
    cascade, upward cascade); the kernel kill primitives and their built-in
    upward cascades; the face-before-edge-before-vert sweep-order invariant
    and the mark/unmark discipline; and the two scaffold-target modes in
    detail — **faces** (mark/unmark/sweep boundary, sparing shared geometry)
    and **faces-only** (kill the face headers, keep the whole wireframe) —
    with their shared-boundary keep-alive, wire-edge, and isolated-vert edge
    cases. The §5 cleanup of [`DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md)
    builds on the **faces** context.

13. **[`CONNECT_VERTS.md`](operators/CONNECT_VERTS.md)** — the
    **connect-verts** operation: draw new edges between selected verts that
    share a face, cutting each such face into pieces. The constructive
    counterpart to the dissolve family — strictly additive in faces and
    edges, never moving or removing a vertex. Vert-seeded like
    dissolve-verts but opposite in effect. Covers the vert-seeded candidate
    collection and exclude/output tagging; the per-face **anchor pairing**
    rule (isolated-within-a-contiguous-run filter + consecutive-cycle
    pairing that closes the loop, with adjacency suppression); the two
    pre-cut filters (the default **optimal** shared-face-ownership filter
    and the `check_degenerate` **legal** in-polygon filter); the split phase
    with per-chord working-face re-resolution, `edge_exists` reuse, and
    deferred duplicate-face cleanup; the `edges.out` set semantics; and the
    full edge-case taxonomy (adjacent vs non-adjacent pairs, contiguous
    runs, single tagged vert, triangles, cross-face and shared-face pairs,
    non-manifold and degenerate inputs). Stands on the **face-split (SFME)**
    primitive ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8)
    that triangulate and dissolve's `use_face_split` pre-pass already use.

14. **[`WELD_VERTS.md`](operators/WELD_VERTS.md)** — the **weld-verts**
    operation: the foundational vertex-merge primitive that fuses each
    source vert in a vert→target map onto its target, rewriting every
    incident edge and face. The shared engine under remove-doubles,
    find-doubles, pointmerge, mirror/symmetrize, and the edge-collapse
    operator. Covers the map semantics (source verts removed, targets
    survive, no transitive chaining), the optional `use_centroid` position
    average, the non-adjacent self-merge **pre-split** (chord a face whose
    own two corners would merge), the edge-rewrite pass (collapse zero-length
    edges, re-point or reuse the rest), the face-rebuild pass (drop faces
    that fall below 3 corners, adopt pre-existing duplicates, copy per-loop
    customdata onto surviving corners), the deferred delete-tagged sweep, and
    the full edge-case taxonomy (edge-collapse-as-weld, triangle reaping,
    many-to-one pointmerge, non-manifold fans, wire edges, duplicate faces).
    Stands on **face-split (SFME)**, edge/face create, and the **delete-tagged**
    sweep ([`DELETE.md`](operators/DELETE.md) §8) — adds no new Euler operator.

15. **[`FIND_DOUBLES.md`](operators/FIND_DOUBLES.md)** — the **find-doubles**
    operation: the spatial *dedup-map builder* that sits in front of
    weld-verts. It discovers which input verts are within a distance threshold
    of one another, picks one survivor per cluster, and emits a vert→target
    **map** (the `targetmap` slot) **without** touching topology — the map
    weld-verts then consumes, the two composing to form remove-doubles. Covers
    the two proximity models (the default spatial / k-d-tree pass and the
    `use_connected` edge-flood pass, with the cluster-origin distance test that
    makes them diverge), the `dist` squared-distance threshold, the survivor
    tie-break (lower-index for pairs, centroid-closest with lower-index
    tie-break for larger clusters; seed-survivor in connected mode), the
    `keep_verts` protected-survivor set, and the **self-mapping omission** rule
    (survivors and lone verts are *absent* as keys, never written as `v → v`)
    that keeps the map flat for weld-verts. A pure query operator: it adds no
    Euler operator and leaves the mesh unchanged. Cross-links
    [`WELD_VERTS.md`](operators/WELD_VERTS.md) where the map is consumed.

16. **[`REMOVE_DOUBLES.md`](operators/REMOVE_DOUBLES.md)** — the
    **remove-doubles** operation: the standard "merge by distance" cleanup,
    which is the named *composition* of find-doubles (build the dedup map) and
    weld-verts (apply it) with no intervening edit. Almost everything is
    inherited from those two documents; this chapter covers only the
    composition seam — the four forwarded parameters (`verts`, `keep_verts`,
    `dist`, `use_connected`), the two pointed omissions (**no** `targetmap`
    output, **no** `use_centroid` — the survivor keeps its own unmoved
    position), the direct plumbing of find-doubles' arrows into the weld's
    input slot (which gives the flat-map guarantee for free), the empty-map
    no-op, and why survivor *position* becomes observable in the composed
    mesh. Cross-links [`FIND_DOUBLES.md`](operators/FIND_DOUBLES.md) and
    [`WELD_VERTS.md`](operators/WELD_VERTS.md) for the two halves.

17. **[`POINTMERGE.md`](operators/POINTMERGE.md)** — the **pointmerge**
    operation: the simplest consumer of weld-verts. Unlike the doubles family it
    makes **no** geometric decision — it merges *every* input vert into one
    survivor unconditionally (no `dist`, no `use_connected`, no `keep_verts`),
    moves that survivor to a caller-supplied `merge_co` point, and welds. The
    chapter covers the two-slot parameter surface and its pointed omissions, the
    first-in-input-order survivor rule, the move-to-target step (the one phase
    weld-verts doesn't have, and the mirror image of remove-doubles' never-move
    survivor), and the order-dependent survivor *identity* contract. Cross-links
    [`WELD_VERTS.md`](operators/WELD_VERTS.md) for the inherited surgery and
    [`REMOVE_DOUBLES.md`](operators/REMOVE_DOUBLES.md) for the proximity-driven
    contrast.

18. **[`COLLAPSE.md`](operators/COLLAPSE.md)** — the **collapse** operation:
    the connected-selection vertex-merge. Takes an input *edge* set, floods
    each edge's connected vertex shell into a component, and fuses every
    vertex of a component to a single survivor at the component's
    edge-endpoint-weighted centroid. Like pointmerge and remove-doubles it
    builds a `targetmap` and delegates to weld-verts; unlike them it scopes
    the merge by *edge connectivity*, not by a vertex set or a proximity
    test. The chapter covers the connected-component flood, the centroid /
    survivor rules, the optional `uvs` per-loop customdata blend, and the
    chain / wire / non-manifold edge cases. It is the canonical home for the
    `collapse` algorithm that [`DISSOLVE_DEGENERATE.md`](operators/DISSOLVE_DEGENERATE.md)
    §5.2 / §7 compose. Cross-links
    [`WELD_VERTS.md`](operators/WELD_VERTS.md) for the inherited surgery and
    [`POINTMERGE.md`](operators/POINTMERGE.md) for the forced-merge sibling.

19. **[`DUPLICATE.md`](operators/DUPLICATE.md)** — the **duplicate**
    operation: BMesh's foundational geometry-cloning primitive. Takes a
    mixed selection (verts ∪ edges ∪ faces in one buffer) and produces a
    topologically disjoint, geometrically coincident, attribute-identical
    copy of the selection's **closure** in place, leaving the originals
    untouched. The clone half of split / mirror / symmetrize / spin.
    Covers the three-pass element-kind routing and the shared vert/edge
    **ledger** that copies each closure element exactly once (a face
    implies its edges and verts; an edge implies its endpoints); the
    verbatim per-element customdata copy (never interpolation — each clone
    has exactly one source); the seven output slots (`geom_orig.out` /
    `geom.out` plus the bidirectional `vert_map` / `edge_map` / `face_map`
    and the filtered `boundary_map` — frontier edges with in-selection
    radial count < 2 — and `isovert_map` — selected verts with no selected
    incidence); the `use_edge_flip_from_face` winding hygiene for the
    duplicate-then-extrude composition; and the full edge-case taxonomy
    (loose verts, wire edges, partial-endpoint selection, un-named face
    sub-elements, shared and non-adjacent face pairs, non-manifold seed
    edges, the cross-mesh `dest` remap). Adds no Euler operator — pure
    element create + customdata copy. Cross-links
    [`DELETE.md`](operators/DELETE.md) (split deletes the originals;
    delete-the-clone is duplicate's inverse).

20. **[`SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md)** — the
    **subdivide-edges** operation: BMesh's edge-driven, face-aware
    refinement tool. Cuts every named edge into `cuts + 1` equal
    segments (inserting midpoint verts via the split-edge-make-vert
    Euler operator) and then **re-splits every touched face** by a
    pattern keyed on **how many of that face's edges were cut**. Covers
    the per-edge midpoint phase, the per-face pattern dispatch (the tri
    1/2/3-edge and quad 1/2/3/4-edge re-split templates, with ASCII
    diagrams), the rotation-matched start corner, the **narrow** two-edge
    fallback (it fires only at `cut_count = 2`, and only when the §4.3
    flat-corner guard passes — a template-less face with any other cut
    count is left flat, so there is *no* generic n-gon fan), the
    crack-free shared-edge behaviour, and the
    linear-along-edge attribute interpolation at the new midpoints
    (centroid blend at the four-edge quad's inner vert). Develops the
    **core uniform single-cut** form (`cuts = 1`, no smooth, no fractal,
    `STRAIGHT_CUT` corners) in full, distils the multi-cut (§9.5),
    `quad_corner_type` strategies (§5.2.2–§5.2.4), `use_only_quads` (§9.3),
    the **`smooth` off-chord offset placement** (§9.1 — the
    normal-guided spherical arc, the falloff/shell/`smooth` magnitude
    assembly, and the six `smooth_falloff` curves), and the **`use_sphere`
    to-sphere / dome projection** (§9.4 — the origin-centred radial snap of
    each inserted cut vert onto a sphere of radius `smooth`, mutually
    exclusive with the §9.1 offset), and surveys the remaining deferred
    parameters (`fractal` / output slots).
    Composes the split-edge-make-vert and split-face-make-edge Euler
    operators ([`../RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md)
    §8); cross-links [`DUPLICATE.md`](operators/DUPLICATE.md) for the
    verbatim per-fragment face-CD copy.

21. **[`SPLIT.md`](operators/SPLIT.md)** — the **split** operation: tear a
    selection loose into a topologically disjoint copy of itself, in place.
    A thin composition — **split = duplicate the closure, then delete the
    originals** — so it cross-links [`DUPLICATE.md`](operators/DUPLICATE.md)
    for the clone half (the three-pass closure walk, verbatim CD copy,
    correspondence maps, and the `boundary_map` / `isovert_map` frontier
    classification it re-exposes) and [`DELETE.md`](operators/DELETE.md) for
    the original-removal half (the **faces** context with its shared-boundary
    keep-alive, the load-bearing rule that leaves the surrounding mesh's side
    of the seam standing). Covers the reduced output-slot surface (`geom.out`,
    `boundary_map.out`, `isovert_map.out` — no `geom_orig` or per-kind maps);
    the `use_only_faces` flag that widens the delete set to sweep the
    **orphaned extremities** the default path leaves behind (the unnamed
    endpoints of a torn wire edge — the default already deletes *named* loose
    verts and wire edges, so only those spared endpoints, plus the clone's loose
    parts, flip with the flag); the `boundary_map.out` key fix-up that rewrites a
    deleted-source frontier edge to a `clone → clone` self-map; the
    element-count deltas (`+(Vc−Vd) / +(Ec−Ed) / +Fc`, degenerating to a no-op
    for a fully isolated selection); and the edge-case / A/B contrast taxonomy
    (isolated vs interior tear, the `use_only_faces` on/off pair, the shared
    vs solely-owned `boundary_map` branches). Adds no Euler operator of its
    own — the active-face re-point through duplicate's `face_map` is the only
    split-specific surgery beyond the two halves.

22. **[`MIRROR.md`](operators/MIRROR.md)** — the **mirror** operation: reflect a
    selection across a plane and weld the reflected copy back onto the original at
    the seam. A thin composition — **mirror = duplicate the selection
    ([`DUPLICATE.md`](operators/DUPLICATE.md)), reflect the clone across the
    mirror plane (a determinant-−1 transform that also flips the clone faces'
    winding so normals stay outward), optionally mirror the cloned UVs, then weld
    ([`WELD_VERTS.md`](operators/WELD_VERTS.md)) each clone whose original lies
    within `merge_dist` of the plane onto that original**. Covers the parameter
    surface (`geom`, `matrix`, `merge_dist`, `axis`, `mirror_u` / `mirror_v` /
    `mirror_udim`, `use_shapekey`); the reflection transform and the winding flip
    it induces (§3); the seam test that builds the weld map (clone → original,
    keyed on the original's mirror-space axis coordinate, §4); the UV-mirror flags
    — the one attribute axis mirror flips rather than copies verbatim (§5); the
    element-count deltas and the welded-strip worked example (§2); and the
    edge-case / A/B contrast taxonomy (welded vs disconnected `merge_dist`,
    winding-via-normals, UV fires-vs-verbatim). Adds **no Euler operator** of its
    own; cross-links [`DUPLICATE.md`](operators/DUPLICATE.md) for the clone half,
    [`WELD_VERTS.md`](operators/WELD_VERTS.md) for the seam merge, and
    [`FIND_DOUBLES.md`](operators/FIND_DOUBLES.md) for the proximity-merge sibling
    whose clustering the seam test replaces.

23. **[`SYMMETRIZE.md`](operators/SYMMETRIZE.md)** — the **symmetrize**
    operation: make the mesh symmetric across an origin coordinate plane by
    keeping one half and reflecting it onto the other. Mirror's near-twin and a
    thin composition — **symmetrize = bisect the input along the plane and
    discard the half the `direction` names (snapping near-plane verts onto the
    plane and reporting the cut seam), duplicate the surviving half
    ([`DUPLICATE.md`](operators/DUPLICATE.md)), reflect the clone by negating the
    axis coordinate and explicitly re-reverse the cloned faces so normals stay
    outward, then weld ([`WELD_VERTS.md`](operators/WELD_VERTS.md)) each clone of
    a bisect-reported seam vert back onto its survivor**. Covers the parameter
    surface (`input`, `direction`, `dist`, `use_shapekey`); the six-value
    signed-axis **direction** enum and which half it keeps vs discards (§2); the
    bisect-and-clear step that produces the kept half and the seam (§3); the
    reflect-and-rewind transform and why symmetrize re-reverses faces where
    mirror lets the geometric flip stand (§4); the seam-weld map built from the
    **bisect's reported on-plane verts** rather than a post-reflect distance test
    — the sharpest divergence from mirror's seam rule (§5); the element/symmetry
    contract and the edge-case taxonomy (straddling vs one-sided input, `dist`
    snap, on-plane edges/faces, the direction and `dist` A/B contrasts). Adds
    **no Euler operator** of its own; cross-links
    [`MIRROR.md`](operators/MIRROR.md) for the near-twin contrast,
    [`DUPLICATE.md`](operators/DUPLICATE.md) for the clone half, and
    [`WELD_VERTS.md`](operators/WELD_VERTS.md) for the seam merge.

24. **[`BISECT_PLANE.md`](operators/BISECT_PLANE.md)** — the **bisect-plane**
    operation: slice the mesh with an arbitrary plane, optionally throw away one
    or both sides, and report the cut seam. Symmetrize's cutting half, stood up
    as its own operator. Covers the plane definition (`plane_co` + `plane_no`
    and the signed-distance side test, §1, §3), the per-vert on-plane
    classification with the `dist` tolerance (§3), the `use_snap_center` snap
    that places near-plane verts exactly onto the plane (§3.1), cutting
    straddling edges at their crossing point (§4) and splitting straddling faces
    along the new seam (§4), the `clear_inner` / `clear_outer` half-clears (§4.1),
    the `geom.out` survivor and `geom_cut.out` seam slots (§1, §5), and the
    edge-case / winding taxonomy (§7, §8). Adds **no Euler operator** of its own;
    cross-links [`SYMMETRIZE.md`](operators/SYMMETRIZE.md) for the chief consumer,
    [`SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) for the shared edge-split,
    [`CONNECT_VERTS.md`](operators/CONNECT_VERTS.md) for the face-split, and
    [`DELETE.md`](operators/DELETE.md) for the half-clear.

25. **[`CONNECT_VERT_PAIR.md`](operators/CONNECT_VERT_PAIR.md)** — the
    **connect-vert-pair** operation: join *two specific* verts with a cut that
    threads across whatever faces lie between them, splitting each. The
    path-finding counterpart to [`CONNECT_VERTS.md`](operators/CONNECT_VERTS.md)
    (which only chords corners of *one shared face*): connect-vert-pair fits a
    **cutting plane** to the two endpoints and their normals (§3.3), runs a
    length-ordered **shortest-path search** confined to that plane (§4, with the
    touched-once termination guarantee and the closest-in-both-directions
    tie-handling that lets a route traverse a concave face), splits every edge
    the route crosses into a midpoint vert (§5, the one SEMV it owns), and then
    **delegates the actual cutting to connect-verts** with `check_degenerate`
    always on (§6) — so the per-face anchor pairing, legality filter, edge-reuse,
    and deferred duplicate-face cleanup are all inherited. Covers the
    exactly-two-verts gate, the `verts_exclude` / `faces_exclude` route
    constraints, the forwarded `edges.out` slot, the share-a-face degeneracy
    (reduces to one connect-verts chord), and the full edge-case taxonomy
    (already-adjacent no-op, no-route failure, excluded-face/vert routing,
    concave and non-planar strips, wire input). Stands on the **edge-split**
    primitive ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8.1) and
    connect-verts' §4–§6 machinery; cross-links
    [`CONNECT_VERTS.md`](operators/CONNECT_VERTS.md) for the cut it delegates and
    [`BISECT_PLANE.md`](operators/BISECT_PLANE.md) for the global plane-cut
    contrast.

26. **[`BISECT_EDGES.md`](operators/BISECT_EDGES.md)** — the **bisect-edges**
    operation: split each named edge at evenly-spaced midpoints and **stop**
    — no per-face re-split, no interior edges, no inner verts, the face count
    unchanged. Exactly the per-edge midpoint phase of
    [`SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) (§3 / §3.3) with the
    per-face pattern dispatch removed; a touched face is left as a
    flat-cornered n-gon (the midpoints sit as 180° rim corners). Covers the
    parameters (`edges`, `cuts`, the `edge_percents` per-edge cut-position
    override), the single-cut and multi-cut per-edge split, the element deltas
    (`ΔF = 0` always — the invariant distinguishing it from subdivide), the
    degenerate / wire / non-manifold cases, the two-source-linear midpoint
    interpolation, and the inverse (dissolve the midpoints — always clean
    because no faces were split). Crucially distinguishes itself from
    subdivide-edges-with-gates-off, which still runs an unconditional
    two-cut-edges-per-face connect that bisect-edges never does — the reason
    bisect-edges needs its own A/B oracle. Stands on the split-edge-make-vert
    Euler operator ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8);
    cross-links [`SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) for the
    shared per-edge mechanics and [`CONNECT_VERTS.md`](operators/CONNECT_VERTS.md)
    for the by-hand per-face re-split a caller composes on top.

27. **[`CONNECT_VERTS_CONCAVE.md`](operators/CONNECT_VERTS_CONCAVE.md)** — the
    **connect-verts-concave** operation: take a face set and cut every concave
    face into convex pieces, leaving convex faces and triangles untouched. The
    *automatic* member of the connect-verts family — the caller names only
    faces, not corner pairs, and the operator decides the cuts itself. Despite
    the family name it does **not** call
    [`CONNECT_VERTS.md`](operators/CONNECT_VERTS.md); it reaches the convex
    decomposition by **over-cutting then merging back**: fully triangulate each
    concave face with the beautify triangulator
    ([`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md) §7/§8),
    then greedily join triangle pairs back across each interior diagonal
    (**JFKE**, [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8.4)
    *only when* the merged face stays convex at both endpoints of the removed
    diagonal. Covers the per-corner reflex/convexity test and reflex tagging,
    the triangulate-over-cut step, the two-key diagonal ordering
    (reflex-vs-reflex pairs last, longest first within each class), the
    convexity-preserving merge-back predicate, the deferred doubled-face
    cleanup, the `edges.out` / `faces.out` slots, worked V/E/F deltas (concave
    quad → one diagonal, convex/triangle → no-op, concave pentagon →
    multi-cut), and the parity surface (the cut set is inherited almost
    entirely from the beautify triangulation). Stands on **triangulate** and
    **JFKE**; cross-links [`CONNECT_VERTS.md`](operators/CONNECT_VERTS.md) for
    the selection-driven contrast,
    [`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md) for the
    over-cut it stands on, and [`DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md)
    for the merge-back primitive.

28. **[`ROTATE_EDGES.md`](operators/ROTATE_EDGES.md)** — the **rotate-edges**
    operator: spin a *set* of selected edges to their other diagonal, given a
    direction flag. The operator-level layer over the single-edge edge-rotate
    of [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §9 — it adds the
    per-edge eligibility predicate (2-manifold, would-not-duplicate, and — for
    multi-edge selections only — would-not-degenerate), the selection-size
    guard dispatch, the disjoint-vs-shared-face strategy choice, the
    priority-ordered "boundaries first, then all" heap sweep with neighbour
    re-evaluation that makes the result depend on the *edge set* not its input
    order, the skip-don't-fail handling of ineligible edges, and the
    `edges.out` slot. Adds **no new Euler operator** — every rotation is one
    composed face join + SFME of the single-edge primitive; element counts are
    unchanged
    (only incidence moves). Cross-links
    [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §9 for the primitive
    it delegates to, [`DISSOLVE_FACES.md`](operators/DISSOLVE_FACES.md) for the
    shared filter-the-set / count-selected-neighbours discipline, and
    [`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md) for the
    beautify pass that rotates edges by a geometric heuristic rather than a
    selection.

29. **[`JOIN_TRIANGLES.md`](operators/JOIN_TRIANGLES.md)** — the
    **join-triangles** operator: the inverse of triangulate. Walk a set of
    triangles, gather the manifold interior edges shared by two input
    triangles that pass a set of **delimit** gates (seam, sharp, material, UV,
    vertex-colour, fold-angle, quad-shape), and merge the surviving candidates
    **best-quad-first** into quads via the composed face join
    ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §9). Adds the
    per-candidate join-quality (quad-error) measure, the greedy priority sweep
    with stale-candidate skipping, the optional `topology_influence`
    grid-flow re-prioritisation, and the `faces.out` / `deselect_joined`
    output-selection control. Cross-links
    [`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md) as the
    inverse, [`DISSOLVE_LIMIT.md`](operators/DISSOLVE_LIMIT.md) as the closest
    greedy-gated-merge cousin, and
    [`CONNECT_VERTS_CONCAVE.md`](operators/CONNECT_VERTS_CONCAVE.md) for the
    other triangulate-then-merge-back operator.

30. **[`SPLIT_EDGES.md`](operators/SPLIT_EDGES.md)** — the **split-edges**
    (edge-separate) operator: peel a set of selected edges apart so faces
    that shared a selected edge no longer do, opening one or more **open
    seams** along the selection without copying or deleting any face.
    Carefully distinguished from the *subdivide* edge-split Euler operator
    (which inserts a midpoint vertex — a different primitive) and from
    [`SPLIT.md`](operators/SPLIT.md) (which tears a whole selection into a
    disjoint duplicate). Covers the two underlying separate primitives —
    **edge-separate** (peel one face off a manifold edge onto a fresh
    coincident edge, iterated to one edge per face for a radial-`k` edge)
    and **vert-separate** (cut a vertex's disk into its connected fans,
    giving each disconnected fan its own coincident duplicate vertex) — the
    accidental-double-edge splice cleanup, the `use_verts` /
    `verts`-restricted vertex-eligibility rule (the "rip half an edge at a
    vertex" capability) with its both-endpoints-unflagged guard, the
    element-count deltas, and the edge-case / A/B taxonomy (manifold seam,
    boundary / wire no-ops, non-manifold radial-3 fan separation, crossing
    seams, the `use_verts` fires-vs-rips-half contrast pair). Stands on the
    edge-separate radial-cycle surgery
    ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8); cross-links
    [`SPLIT.md`](operators/SPLIT.md) for the region-tear contrast and
    [`WELD_VERTS.md`](operators/WELD_VERTS.md) for the re-stitch inverse.

31. **[`BRIDGE_LOOPS.md`](operators/BRIDGE_LOOPS.md)** — the **bridge-loops**
    operator: stitch two (or more) selected edge loops together with a strip
    of quads, sewing open chains or closed rings into one connected surface.
    Covers the loop discovery flood and validation (≥ 2 loops, even count
    under `use_pairs`, equal lengths under `use_merge`), the chain-vs-pairs
    grouping and proximity ordering with `use_cyclic` chain-closure, and the
    pairwise alignment heuristics that are the operator's heart — open-loop
    direction reconciliation (with the loops-aligned-to-`between_loops_dir`
    degenerate fallback), normal-aligned winding (including the no-depth concentric-rings
    case), the build-mode boundary-edge winding vote, the closed-loop
    lowest-distance rotation, the shorter-loop length padding, and the
    `twist_offset`. Then the band construction (quad steps, triangle steps at
    the padding points, the already-exists / duplicate-vertex guards, the
    verbatim per-loop / per-face customdata copy, and the `edges.out` rung-set
    computation), the mismatched-length triangulate + beautify-fill
    refinement, and the `use_merge` weld path (the `merge_factor` position /
    customdata blend that collapses the two loops into one). Adds **no Euler
    operator** of its own; cross-links
    [`WELD_VERTS.md`](operators/WELD_VERTS.md) for the merge engine,
    [`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md) for the
    refinement, and [`EXTRUDE.md`](operators/EXTRUDE.md) for the quad-band
    contrast.

32. **[`CONNECT_VERTS_NONPLANAR.md`](operators/CONNECT_VERTS_NONPLANAR.md)** —
    the **connect-verts-nonplanar** operation: take a face set and a fold
    tolerance and cut every face that bends out of a single plane beyond the
    tolerance along the diagonal that flattens it best, recursing on each half
    until every piece is flat enough. The *automatic, planarity-driven* member
    of the connect-verts family — the caller names only faces and an
    `angle_limit`, and the operator decides every cut. Like
    [`CONNECT_VERTS.md`](operators/CONNECT_VERTS.md) (and unlike
    [`CONNECT_VERTS_CONCAVE.md`](operators/CONNECT_VERTS_CONCAVE.md)) it cuts
    with **face-split (SFME)**
    ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8.3) — but it
    *chooses* the diagonal by an O(n²) search that scores each candidate by the
    summed planarity error of its two half-faces (each measured against its own
    Newell best-fit normal), filters by the same in-polygon legality test as
    connect-verts' `check_degenerate` path, and **commits the cut only when the
    fold across it exceeds `angle_limit`** — so the tolerance is a *stop*
    condition, not a where-to-cut one. Covers the per-half Newell normal +
    total-height-variation planar-error measure, the lowest-error legal-diagonal
    search and its tie-break, the cosine-fold commit gate, the recursive
    re-examination of both halves, triangles/flat faces as leaves, the
    SFME-inherited customdata behaviour, the `edges.out` / `faces.out` slots,
    worked V/E/F deltas (flat n-gon → no-op, folded quad → one cut, non-planar
    pentagon → recursive multi-cut, tolerance sweep), and the parity surface.
    Adds **no new Euler operator** — every cut is one SFME. Cross-links
    [`CONNECT_VERTS.md`](operators/CONNECT_VERTS.md) for the shared SFME
    primitive and legality test,
    [`CONNECT_VERTS_CONCAVE.md`](operators/CONNECT_VERTS_CONCAVE.md) for the
    sibling automatic operator (convexity vs planarity),
    [`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md) for the
    exhaustive triangulate relative, and
    [`DISSOLVE_LIMIT.md`](operators/DISSOLVE_LIMIT.md) for the angle-tolerant
    removal counterpart.

33. **[`TRANSFORM.md`](operators/TRANSFORM.md)** — the **transform** operation:
    apply a 4×4 matrix to the positions of a named vertex set. The simplest of
    the mesh-wide transform family — a pure per-vertex coordinate edit plus a
    normals-invalidation flag, with **no topology change and no customdata
    touched**. Covers the matrix convention (an affine 4×4 applied to the
    homogeneous point, so translation is included, stored column-major, §3); the
    `space` parameter (a *second* matrix that conjugates the first —
    `space⁻¹ · matrix · space` — with the all-zeros default acting as a "no
    space" sentinel that must not be inverted, §4); the determinant-sign rule
    (a negative-determinant matrix reflects positions but **does not rewind any
    face** — the sharp contrast with mirror/symmetrize, §3.1); what is and isn't
    touched (positions and cached normals yes; topology, customdata, and base
    positions-under-`use_shapekey` no, §5); the end-to-end algorithm (§6); the
    edge-case taxonomy (empty input, identity, partial vert selection, singular
    matrix, the `space` sentinel, §7); and the equivalence / A/B contract — a
    *position comparison on a fixed combinatorial mesh* rather than an
    isomorphism search, with the canonical-form coverage note for the CD and
    normals axes (§8). Adds **no Euler operator** of its own. Cross-links
    [`MIRROR.md`](operators/MIRROR.md) / [`SYMMETRIZE.md`](operators/SYMMETRIZE.md)
    for the reflect-and-manage-winding compositions built on the same
    position-reflection primitive, and the `translate` / `rotate` / `scale`
    siblings as restricted-matrix wrappers of the same core.

34. **[`TRANSLATE.md`](operators/TRANSLATE.md)** — the **translate** operation:
    shift a named vertex set by a single offset vector. The thinnest member of
    the mesh-wide transform family — [`TRANSFORM.md`](operators/TRANSFORM.md)
    restricted to a **pure-translation matrix** (identity linear block, offset in
    the translation column), so the guide is a one-section addendum that defers to
    TRANSFORM.md for the matrix convention, `space`, what-is-touched, and the
    equivalence contract. Covers the exact reduction to transform (§2 — and why
    the rigid normals recompute lands on the previous values); the `space`
    parameter's translate-specific subtlety (a pure-translation or sentinel
    `space` commutes with the offset and is a **no-op** — `space` is observable
    only through a frame with a non-trivial linear block, which re-aims the offset
    vector, §3); the edge cases inherited from transform (empty input, zero
    offset, no-closure partial selection — and the **absence** of any
    negative-determinant / singular-*matrix* case, since the linear block is
    always the identity, §4); and the equivalence / A/B contract — a position
    comparison on a fixed mesh, with the faithful oracle being transform fed the
    offset matrix (§5). Adds **no Euler operator**. Cross-links
    [`TRANSFORM.md`](operators/TRANSFORM.md) as its general form and `scale` /
    `rotate` as the sibling restricted-matrix wrappers.

35. **[`ROTATE.md`](operators/ROTATE.md)** — the **rotate** operation: spin a
    named vertex set about an axis through a centre point. A member of the
    mesh-wide transform family — [`TRANSFORM.md`](operators/TRANSFORM.md)
    restricted to a **rotation matrix recentred about a caller-supplied `cent`**,
    so the guide is a one-section addendum (sibling to
    [`TRANSLATE.md`](operators/TRANSLATE.md)) that defers to TRANSFORM.md for the
    matrix convention, `space`, what-is-touched, and the equivalence contract.
    Covers the parameter surface (a *rotation matrix* plus a separate `cent`, not
    an axis + angle pair, §1); the one thing rotate adds — the **pivot recentre**
    `T(cent)·R·T(-cent)`, which sets the matrix's translation column to
    `cent - R·cent` so a vert at `cent` stays fixed and every other vert maps to
    `R·(p - cent) + cent` (§2); the rigid, orientation-preserving normals
    recompute (normals rotate by `R`, winding untouched, §2); the `space`
    parameter's rotate-specific subtlety (genuinely **observable** because
    rotate's matrix has a non-trivial linear block — the mirror image of
    translate's almost-always-no-op `space`, §3); the edge cases (empty input,
    identity / zero-angle no-op, centre-not-origin, no-closure partial selection
    — and the **absence** of any negative-determinant / singular-*matrix* case,
    since a rotation has determinant +1, §4); and the equivalence / A/B contract
    — a position comparison on a fixed mesh, with the faithful oracle being
    transform fed the recentred rotation matrix (§5). Adds **no Euler operator**.
    Cross-links [`TRANSFORM.md`](operators/TRANSFORM.md) as its general form and
    [`TRANSLATE.md`](operators/TRANSLATE.md) / [`SCALE.md`](operators/SCALE.md) as
    the sibling restricted-matrix wrappers.

36. **[`SCALE.md`](operators/SCALE.md)** — the **scale** operation: stretch or
    shrink a named vertex set by a per-axis factor. A member of the mesh-wide
    transform family — [`TRANSFORM.md`](operators/TRANSFORM.md) restricted to a
    **diagonal scale matrix** (`diag(vec.x, vec.y, vec.z)` in the linear block,
    zero translation column), so the guide is a one-section addendum (sibling to
    [`ROTATE.md`](operators/ROTATE.md)) that defers to TRANSFORM.md for the matrix
    convention, `space`, what-is-touched, and the equivalence contract. Covers the
    parameter surface (`vec` factor vector, `space`, `verts`, `use_shapekey` —
    and, crucially, the **absence of a `cent` parameter**: scale has no pivot
    recentre of its own, unlike rotate, §1); the reduction to transform — building
    the diagonal matrix, which fixes the **world origin** by default (§2); how a
    caller recentres the scale about a point **through `space`** rather than a
    centre vector, with the conjugation-centre sign trap (a `+c` translation frame
    scales about `−c`, §3); the rigid-vs-non-rigid normals recompute (a
    non-uniform or negative scale genuinely changes shape, §2); and the three edge
    cases that distinguish scale from its rigid siblings — **non-uniform** (the
    general anisotropic case), **negative** factors (a reflection — negative
    determinant, geometric normal flip, but **no** winding change, §4), and
    **zero** factors (a singular-*matrix* collapse onto a plane/line/point, in
    place, distinct from a singular-*`space`* collapse onto the origin, §4). Adds
    **no Euler operator**. Cross-links [`TRANSFORM.md`](operators/TRANSFORM.md) as
    its general form and [`TRANSLATE.md`](operators/TRANSLATE.md) /
    [`ROTATE.md`](operators/ROTATE.md) as the sibling restricted-matrix wrappers.

37. **[`REVERSE_FACES.md`](operators/REVERSE_FACES.md)** — the **reverse-faces**
    operation: flip the winding of a set of faces (and their implied normals) in
    place. The smallest orientation-only operator — no topology change, no new or
    killed elements, and (apart from the optional multires flip) no customdata
    touched. A **thin wrapper** over the [`loop reverse`
    Euler operator](RADIAL_EDGE_STRUCTURE.md#86-loop-reverse) (§8.6): iterate the
    named faces, reverse each face's loop cycle (swap next/prev, reassign each
    loop's edge to its predecessor's, relink radial cycles, §3.1), negate the
    cached normal (§3.2), optionally re-orient each loop's multires grid under the
    `flip_multires` flag (§3.3), and let the framework refresh vertex normals.
    Covers the parameter surface (`faces`, `flip_multires`, §1); what "reverse"
    means for winding and normal (§2); the per-face surgery and why ordinary
    per-loop customdata (UVs etc.) is **not** flipped or interpolated, only its
    traversal order reverses (§3.1); faces-sharing-edges behaviour for full vs
    partial selections (§4); the order-independent, self-inverse algorithm (§5);
    and the crucial **testing** consequence — reverse-faces is a **no-op under a
    topology-only canonical form**, so the flip is observable only by comparing
    **normals** on a **partially-reversed multi-face mesh** (reverse one of two
    adjacent faces), exactly the up-to-sign argument symmetrize makes (§6.1).
    Edge-case taxonomy (single face, n-gon, reverse-all, degenerate zero-area
    face, empty input, `flip_multires` with no multires layer, double-reverse
    identity, §7). Adds **no Euler operator** of its own; cross-links
    [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8.6 for the wrapped
    Euler operator, [`SYMMETRIZE.md`](operators/SYMMETRIZE.md) §4 as the chief
    consumer (the re-reverse step), and [`MIRROR.md`](operators/MIRROR.md) as the
    contrast that omits the reverse pass.

38. **[`RECALC_FACE_NORMALS.md`](operators/RECALC_FACE_NORMALS.md)** — the
    **recalculate-face-normals** operation: BMesh's "Recalculate Outside /
    Inside" tool. Two phases — (a) recompute every input face's cached normal
    from its corner positions (the
    [`BMESH.md`](BMESH.md) §11.1 primitive), and (b) a per-connected-component
    flood-fill that re-winds faces to a winding consistent across shared
    **manifold** edges, seeded by a geometric **outermost-vertex outward test**
    so each component points outward (the "outside" convention). Covers the
    manifold-only component partition and the one-bit flip-parity propagation
    rule across a shared edge (`neighbour_flip = parent_flip XOR (l.vert ==
    l_other.vert)`, §4.1); the robust extreme-vertex seed test that fixes each
    component's outward orientation even across spikes (§5.1); the input-set
    flip restriction (§5.3); the `inside` variant as recalc-outside composed
    with a [`reverse_faces`](operators/REVERSE_FACES.md) sweep (§1.1, §5.4); and
    the edge-case taxonomy (non-manifold edges that stop the flood, boundary /
    wire edges, isolated and degenerate faces, already-consistent no-ops, open
    vs closed surfaces). Adds **no Euler operator** of its own — every flip is
    the loop-reverse primitive [`REVERSE_FACES.md`](operators/REVERSE_FACES.md)
    §3.1 wraps, driven by the global consistency walk rather than an explicit
    input set. Cross-links [`REVERSE_FACES.md`](operators/REVERSE_FACES.md) as
    the unconditional sibling and [`BMESH.md`](BMESH.md) §11.1 for the per-face
    normal recompute.

39. **[`CREATE_VERT.md`](operators/CREATE_VERT.md)** — the **create-vert**
    operation: insert a single loose vertex at a caller-supplied coordinate
    `co`. The smallest constructive operator — a **thin wrapper** over the
    no-example vertex-create kernel primitive
    ([`BMESH_API.md`](BMESH_API.md)): make one vertex at `co`, mark it with the
    run's new-element tool-flag, and surface it in the `vert.out` slot. Covers
    the single `co` input slot and `vert.out` output slot (§1); the new vertex's
    fully-defined initial state — position set to `co`, every per-vertex
    customdata layer **default-initialised** (never copied, because the BMOP
    takes no example vertex), the cached normal zeroed, and the header flags
    cleared then marked via the framework's transient output-flag convention
    (the persistent **select** bit is set only by the editor wrapper that
    flushes `vert.out`, not by the bare BMOP, §2); the no-Euler-operator
    algorithm and `ΔV = +1, ΔE = ΔF = 0` count delta (§3); the deliberate
    **no de-duplication / no snapping** literalness — two creates at the same
    `co` make two coincident vertices, with merge-on-create left to a composed
    [remove-doubles](operators/REMOVE_DOUBLES.md) / [weld](operators/WELD_VERTS.md)
    pass (§4); the equivalence contract — topology already pins the headline
    "one new loose vertex at `co`" while the customdata-default and
    header-flag/select axes need explicit capture (§5); and the edge-case
    taxonomy (empty mesh, coincident-with-existing, repeated `co`, customdata
    defaults, ambient selection, no failure mode, §6). Adds **no Euler
    operator** of its own; cross-links [`EXTRUDE.md`](operators/EXTRUDE.md) for
    the per-vertex extrude that *does* add connectivity, and
    [`REMOVE_DOUBLES.md`](operators/REMOVE_DOUBLES.md) /
    [`WELD_VERTS.md`](operators/WELD_VERTS.md) for the merge cleanup it composes
    with.

40. **[`REVERSE_UVS.md`](operators/REVERSE_UVS.md)** — the **reverse-uvs**
    operation: BMesh's "reverse the per-corner UVs around each selected face"
    tool, the first of the **customdata operators** (the `rotate_uvs` /
    `reverse_uvs` / `rotate_colors` / `reverse_colors` family). For each input
    face it reverses the order of the **active** UV layer's per-loop values
    around the loop cycle — corner `i` ends up with the UV that sat at corner
    `n − 1 − i` (a plain array reverse: no corner held fixed for even `n`, the
    centre corner fixed for odd `n`, §2 / §5.1) — while leaving **all** topology,
    winding, normals, and every non-active-UV layer untouched. Covers the single
    `faces` slot and the absence of any direction/layer parameter (§1); the
    value-not-loop framing and the explicit contrast with
    [`reverse_faces`](operators/REVERSE_FACES.md) (which reverses the *loop
    cycle*, carrying each loop's UV along unchanged — the mirror operation, §2.1);
    the active-UV-layer-only selection rule (non-active UV layers and the
    no-UV-layer no-op, §4); the per-face in-place permutation with no Euler
    operator (§3 / §5); worked quad / triangle / pentagon examples (§5.1); and
    the crucial **testing** consequence — reverse-uvs is a **no-op under a
    topology-only canonical form**, so A/B scaffolds must capture the **active UV
    layer** (`from_*_with_layers`) and seed **distinct, asymmetric** corner UVs,
    but (unlike reverse-faces) the change *is* observable on a single isolated
    face (§6.1). Edge-case taxonomy (single face, odd/even n-gon, no UV layer,
    non-active layers, empty input, double-reverse identity, §7). Adds **no Euler
    operator** of its own; cross-links [`REVERSE_FACES.md`](operators/REVERSE_FACES.md)
    as the structural twin to contrast against, and `reverse_colors` / `rotate_uvs`
    as the same-frame siblings (§8).

41. **[`ROTATE_UVS.md`](operators/ROTATE_UVS.md)** — the **rotate-uvs**
    operation: BMesh's "rotate the per-corner UVs around each selected face"
    tool, the cyclic-shift member of the customdata-operator family. For each
    input face it cycles the **active** UV layer's per-loop values around the
    loop cycle by **one corner**, with a `use_ccw` direction flag: `false`
    (forward) sets corner `i ← i−1 mod n` (the tail wraps to the head), `true`
    (backward) sets corner `i ← i+1 mod n` (the head wraps to the tail), and the
    two directions are exact inverses (§2 / §5.1 / §5.2). Unlike `reverse_uvs`,
    **no** corner is held fixed for any `n > 1`. Topology, winding, normals, and
    every non-active-UV layer are left untouched (§2.3 / §6). Covers the `faces`
    and `use_ccw` slots (§1); the exact corner-to-corner mapping for each
    direction with worked quad/triangle examples (§2 / §5.1); the
    active-UV-layer-only selection rule and no-UV-layer no-op (§4); the per-face
    in-place one-step permutation with no Euler operator (§3 / §5); and the
    **testing** consequence — like reverse-uvs it is a **no-op under a
    topology-only canonical form**, so A/B scaffolds capture the active UV layer
    and seed **distinct** corner UVs, which also pins forward ≠ backward (the
    `use_ccw` axis, §6.1 / §6.2). Cross-links
    [`REVERSE_UVS.md`](operators/REVERSE_UVS.md) as the reflection sibling and
    [`REVERSE_FACES.md`](operators/REVERSE_FACES.md) as the structural twin to
    contrast against (§2.4 / §8).

42. **[`REVERSE_COLORS.md`](operators/REVERSE_COLORS.md)** — the
    **reverse-colors** operation: BMesh's "reverse the per-corner colours around
    each selected face" tool, the **colour-layer counterpart of
    [`reverse_uvs`](operators/REVERSE_UVS.md)**. For each input face it reverses
    the order of a selected **colour** loop layer's per-loop values around the
    loop cycle — corner `i` ends up with the colour that sat at corner `n − 1 − i`
    (the *same* plain array reverse as reverse-uvs: no corner held fixed for even
    `n`, the centre corner fixed for odd `n`, §2 / §5.1) — while leaving **all**
    topology, winding, normals, and every non-selected layer untouched. Because
    the permutation rule is identical, the guide is a deliberate mirror of
    [`REVERSE_UVS.md`](operators/REVERSE_UVS.md); its two **load-bearing deltas**
    are (a) **layer selection by `color_index`** — the `color_index`-th colour-type
    loop layer (default `0`), rather than reverse-uvs's single active UV layer
    (§1 / §4) — and (b) **absent-layer handling**: when the requested colour layer
    does not resolve, reverse-colors **cancels** and leaves the mesh untouched,
    rather than reverse-uvs's *silent* no-op (§4.1) — observably identical at the
    mesh level, different in mechanism. Covers the `faces` and `color_index` slots
    (§1); the value-not-loop framing and the contrast with
    [`reverse_faces`](operators/REVERSE_FACES.md) (§2 / §2.1); the colour-index
    selection rule across the two colour-storage flavours (§4); worked
    quad/triangle/pentagon examples (§5.1); and the **testing** consequence —
    reverse-colors is a **no-op under a topology-only canonical form**, so A/B
    scaffolds must capture the selected **colour layer** (`from_*_with_layers` with
    a `Loop`/`Color` spec) and seed **distinct, asymmetric** corner colours, but
    (like reverse-uvs) the change *is* observable on a single isolated face (§6.1).
    Edge-case taxonomy including the absent-layer **cancel** branch and
    double-reverse identity (§7). Adds **no Euler operator** of its own;
    cross-links [`REVERSE_UVS.md`](operators/REVERSE_UVS.md) as the exact UV-domain
    twin, [`REVERSE_FACES.md`](operators/REVERSE_FACES.md) as the structural twin,
    and `rotate_colors` as the rotation sibling (§8).

43. **[`ROTATE_COLORS.md`](operators/ROTATE_COLORS.md)** — the **rotate-colors**
    operation: BMesh's "rotate the per-corner colours around each selected face"
    tool, the **colour-layer counterpart of
    [`rotate_uvs`](operators/ROTATE_UVS.md)** and the cyclic-shift sibling of
    [`reverse_colors`](operators/REVERSE_COLORS.md). For each input face it cycles
    a selected **colour** loop layer's per-loop values around the loop cycle by
    **one corner**, with a `use_ccw` direction flag: `false` (forward) sets corner
    `i ← i−1 mod n` (the tail wraps to the head), `true` (backward) sets corner
    `i ← i+1 mod n` (the head wraps to the tail), and the two directions are exact
    inverses (§2 / §5.1 / §5.2). Like `rotate_uvs` — and unlike `reverse_colors` —
    **no** corner is held fixed for any `n > 1`. Because the cyclic-shift rule is
    identical, the guide mirrors [`ROTATE_UVS.md`](operators/ROTATE_UVS.md); its
    two **load-bearing deltas** (carried over from
    [`REVERSE_COLORS.md`](operators/REVERSE_COLORS.md)) are (a) **layer selection
    by `color_index`** — the `color_index`-th colour-type loop layer (default
    `0`), rather than rotate-uvs's single active UV layer (§1 / §4) — and (b)
    **absent-layer handling**: when the requested colour layer does not resolve,
    rotate-colors **cancels** and leaves the mesh untouched, rather than
    rotate-uvs's *silent* no-op (§4.1) — observably identical at the mesh level,
    different in mechanism. Covers the `faces`, `use_ccw`, and `color_index` slots
    (§1); the value-not-loop framing and the contrast with
    [`reverse_colors`](operators/REVERSE_COLORS.md) /
    [`reverse_faces`](operators/REVERSE_FACES.md) (§2 / §2.4); the colour-index
    selection rule across the two colour-storage flavours (§4); worked
    quad/triangle examples in both directions (§5.1); and the **testing**
    consequence — rotate-colors is a **no-op under a topology-only canonical
    form**, so A/B scaffolds must capture the selected **colour layer**
    (`from_*_with_layers` with a `Loop`/`Color` spec) and seed **distinct** corner
    colours, which also pins forward ≠ backward (the `use_ccw` axis, §6.1 / §6.2).
    Edge-case taxonomy including the absent-layer **cancel** branch and the
    double-direction inverse identity (§7). Adds **no Euler operator** of its own;
    cross-links [`ROTATE_UVS.md`](operators/ROTATE_UVS.md) as the exact UV-domain
    twin, [`REVERSE_COLORS.md`](operators/REVERSE_COLORS.md) as the reflection
    sibling, and [`REVERSE_FACES.md`](operators/REVERSE_FACES.md) as the structural
    twin to contrast against (§8).

44. **[`COLLAPSE_UVS.md`](operators/COLLAPSE_UVS.md)** — the **collapse-uvs**
    operation: BMesh's standalone "snap each connected UV island to its
    bounding-box midpoint" tool. Takes an input *edge* set and, for **every**
    per-loop customdata layer that carries an interpolation rule (the *has-math*
    UV and colour layers of [`COLLAPSE.md`](operators/COLLAPSE.md) §6.1), finds
    the **islands** of like-valued corners the input edges stitch together and
    overwrites each island's corners with the **component-wise midpoint** of the
    island's value range (its axis-aligned bounding-box centre). It changes **no**
    topology — no vertex moves, no element is created or killed, no winding flips
    — so the *entire* observable effect lives in the loop layers. It is the **pure
    customdata** sibling of the `uvs = true` blend that
    [`COLLAPSE.md`](operators/COLLAPSE.md) §6 runs as a *pre-merge sub-pass* of the
    vertex-merging `collapse` operator: collapse-uvs is "that sub-pass, standalone,
    with the weld removed" — the **identical** island flood (§6.2 there) and
    min/max-midpoint snap (§6.3 there), minus the topology surgery. The chapter
    covers the input-edges-as-conduction-graph model (§1.1), the seam-preserving
    value-equality flood gate (§3), the **all-has-math-layers** iteration that
    distinguishes it from the `faces`-driven single-active-layer permuting siblings
    [`reverse_uvs`](operators/REVERSE_UVS.md) / [`rotate_uvs`](operators/ROTATE_UVS.md)
    (§4), the no-participating-layer early-out (§4.1), idempotence and
    topology-invariance (§5), and the **mandatory loop-layer capture** for
    meaningful A/B testing — collapse-uvs is a no-op under a topology-only
    canonical form (§6.2 / §7.1). Adds **no Euler operator**; cross-links
    [`COLLAPSE.md`](operators/COLLAPSE.md) §6 as the canonical home for the shared
    flood/snap primitive and
    [`DISSOLVE_DEGENERATE.md`](operators/DISSOLVE_DEGENERATE.md) §5.2 as the
    transitive consumer.

45. **[`AVERAGE_VERT_FACEDATA.md`](operators/AVERAGE_VERT_FACEDATA.md)** — the
    **average-vert-facedata** operation: BMesh's standalone "flatten the
    face-corner customdata around a set of vertices to one value" tool. Takes an
    input *vert* set and, for **every** has-math per-loop layer (UVs + colours,
    per [`COLLAPSE.md`](operators/COLLAPSE.md) §6.1), gathers **all** the loops
    incident to any selected vert (the vert's gateless loop fan) and overwrites
    every one of them with a **single** value per layer: the **component-wise
    midpoint** of the gathered corners' value range, pooled over **all** selected
    verts together. It changes **no** topology — so the *entire* observable
    effect lives in the loop layers. It reuses the **identical** per-scalar
    min/max-midpoint snap of [`COLLAPSE_UVS.md`](operators/COLLAPSE_UVS.md) §2 /
    [`COLLAPSE.md`](operators/COLLAPSE.md) §6.3, but differs in the **gather**
    (verts' loop fan, **no** value-equality gate) and the **pooling scope** (one
    global bounding box over the whole input set, **not** per island and **not**
    per vert), so unlike collapse-uvs it **flattens** a UV seam meeting at a
    selected vert rather than preserving it. The chapter covers the
    input-verts-as-pivots model (§1.1), the gateless per-vert loop-fan gather
    (§3), the **global single-pool** scope and its per-vertex-pool contrast
    (§4 / §4.1), seam flattening (§4.2), the all-has-math-layers iteration (§5),
    the no-participating-layer early-out (§5.2), idempotence and
    topology-invariance (§6), and the **mandatory loop-layer capture** for
    meaningful A/B testing — the operator is a no-op under a topology-only
    canonical form (§7.1 / §8.1). Adds **no Euler operator**; cross-links
    [`COLLAPSE_UVS.md`](operators/COLLAPSE_UVS.md) as the edge-driven,
    seam-preserving sibling and [`COLLAPSE.md`](operators/COLLAPSE.md) §6.3 as the
    canonical home for the shared snap primitive.

46. **[`POINTMERGE_FACEDATA.md`](operators/POINTMERGE_FACEDATA.md)** — the
    **pointmerge-facedata** operation: BMesh's "average the face-corner customdata
    around **one** snap vertex and stamp that averaged corner onto a set of verts"
    tool, and the *more complex* of the two standalone facedata averagers
    (sibling of [`AVERAGE_VERT_FACEDATA.md`](operators/AVERAGE_VERT_FACEDATA.md),
    customdata-only cousin of [`POINTMERGE.md`](operators/POINTMERGE.md)). It takes
    **two** input slots — a single `vert_snap` plus a `verts` target set — and runs
    two phases: (1) compute the **arithmetic mean** (*not* the bbox midpoint its
    sibling uses) of the snap vertex's incident corners, per has-math per-loop layer,
    parking it on the snap vertex's first corner; (2) **broadcast** that corner's
    **entire customdata block** (every per-loop layer, including non-has-math ones)
    onto every loop incident to any target vert. It performs **no weld and no
    topology change** — the *entire* observable effect lives in the loop layers. The
    chapter leads with the §0 table that pins the four independent axes on which it
    differs from average-vert-facedata (mean vs midpoint, single-pivot vs whole-pool,
    broadcast-to-a-different-set vs snap-in-place, whole-block-copy vs has-math-only),
    then covers the two-slot asymmetry (§1.1), the arithmetic-mean rule and divisor
    guard (§2), phase-one averaging and the transient state of the snap vertex's other
    corners (§3), phase-two whole-block broadcast (§4 / §4.1), the
    `vert_snap ∈ verts` overlap convention (§5), the end-to-end algorithm and
    idempotence (§6), edge cases (§7), and the **mandatory loop-layer capture** for
    meaningful A/B testing — the operator is a no-op under a topology-only canonical
    form (§7.1 / §8.1). Adds **no Euler operator**; cross-links
    [`AVERAGE_VERT_FACEDATA.md`](operators/AVERAGE_VERT_FACEDATA.md) as the
    confusable sibling and [`POINTMERGE.md`](operators/POINTMERGE.md) as the
    topology cousin whose name it shares.

47. **[`SMOOTH_VERT.md`](operators/SMOOTH_VERT.md)** — the **smooth-vert**
    operation: BMesh's "Smooth Vertices" relaxation tool. Moves each input
    vertex toward the **unweighted average of its connected neighbours** (the
    other endpoint of every incident edge, including wire edges, §3.1), blended
    from the vert's original position by a `factor` lerp (§3.3). A
    **position-only** operator in the [`TRANSFORM.md`](operators/TRANSFORM.md)
    family — `ΔV = ΔE = ΔF = 0`, no Euler operator, normals-recalc only — but,
    unlike transform's connectivity-blind affine map, its per-vert target
    *depends on neighbours*. Covers the neighbour-average definition and the
    per-incident-edge (not per-distinct-neighbour) counting rule (§3.1 / §3.1.1);
    the **double-buffered snapshot** evaluation that makes the single pass
    order-independent — every target is computed against the input positions and
    applied only afterwards (§4), the parity-critical determinism point; the
    one-pass-per-call contract (§4.1); the per-axis `use_axis_*` write-back gate,
    where the full 3-D average is always computed but only enabled-axis
    coordinates are written (§5); the `mirror_clip_*` + `clip_dist`
    snap-to-`axis=0`-plane guard, keyed on the **original** coordinate and gated
    by the axis flag at write-back (§6); the no-neighbour stay-put branch keyed
    on edge count not face count, so a wire-only vert is still smoothed (§3.2);
    the edge-case taxonomy (isolated / boundary / wire-only verts, unclamped
    `factor`, all-axes-clear no-op, empty input, §7); and the position-comparison
    equivalence contract with its customdata-untouched and canonical-form
    coverage caveats (§8 / §8.1). Cross-links
    [`TRANSFORM.md`](operators/TRANSFORM.md) as the connectivity-blind
    position-only sibling and
    [`RECALC_FACE_NORMALS.md`](operators/RECALC_FACE_NORMALS.md) for the contrast
    that its flood is manifold-edge-only whereas smooth-vert's neighbour walk
    counts every incident edge.

47a. **[`SMOOTH_LAPLACIAN_VERT.md`](operators/SMOOTH_LAPLACIAN_VERT.md)** — the
    **smooth-laplacian-vert** operation: BMesh's "Laplacian Smooth" relaxation
    tool. The curvature-aware cousin of [`SMOOTH_VERT.md`](operators/SMOOTH_VERT.md):
    instead of an explicit lerp toward the unweighted neighbour average, it
    **solves a sparse linear system** `(I + λ·L̃) x = x_old` whose coefficients
    are the **cotangent weights** of the surrounding corner triangles, normalised
    by local 1-ring area (§4). A **position-only** operator in the
    [`TRANSFORM.md`](operators/TRANSFORM.md) /
    [`SMOOTH_VERT.md`](operators/SMOOTH_VERT.md) family — `ΔV = ΔE = ΔF = 0`, no
    Euler operator, normals-recalc only — whose per-vert target depends on the
    whole region's geometry through the solve. Covers the **implicit
    backward-Euler step** model (one assemble-and-solve per call, no internal
    iteration, the UI repeat count is the caller looping, §3); the **cotangent
    assembly** — per-corner `(cot α + cot β)/2` accumulation, ring-area
    summation, and the `1 + λ/(4·area)` diagonal / `−λ/(4·Σweight·area)`
    off-diagonal normalisation that is the parity battleground (§4); the
    **region (face SELECT) vs free-variable (`verts` slot)** split (§5);
    **boundary handling** — topological-rim *or* region-rim verts relaxed by a
    uniform edge-length Laplacian at `lambda_border`, pinned at `0` (§6); the
    post-solve **edge-length sanity gate** and axis-gated write-back (§7); the
    `preserve_volume` origin-rescale (§8); the degenerate taxonomy (zero-area
    corners, wire/ring-area-zero verts taking identity rows, non-manifold
    over-weighting, §9); and the **numeric** equivalence contract — smoothed
    positions pinned at a tolerance loose enough for a different solver but tight
    enough to catch an assembly divergence (§10). Cross-links
    [`SMOOTH_VERT.md`](operators/SMOOTH_VERT.md) as the uniform/explicit cousin
    and the [Laplacian solve prerequisite](../bmesh-parity/prerequisites/laplacian_solve.md)
    as the solver half this guide's assembly half pairs with.

48. **[`SPIN.md`](operators/SPIN.md)** — the **spin** operation: BMesh's
    rotate-extrude (lathe / screw) tool. Sweeps a `geom` profile around an
    axis (`cent` + `axis`) through a total `angle` in `steps` even slices,
    emitting a band of new geometry per step so the profile traces a surface
    of revolution. A **composite** operator owning no Euler surgery: each step
    is built from region-extrude ([`EXTRUDE.md`](operators/EXTRUDE.md)),
    [`DUPLICATE.md`](operators/DUPLICATE.md), the
    [`ROTATE.md`](operators/ROTATE.md) affine transform, and
    [`TRANSLATE.md`](operators/TRANSLATE.md); spin's contribution is the
    *iterated* loop threading each step's output into the next. Covers the two
    sweep modes (`use_duplicate` clear → extrude the running ring into a
    connected band; set → duplicate the original profile into a disjoint fan,
    §3); the per-step angle bookkeeping (cumulative-angle-from-zero to avoid
    drift, **delta** rotation in extrude mode vs. **total** rotation in
    duplicate mode, §4.1); the extrude flag-threading that makes a multi-step
    sweep wind consistently (`use_normal_flip` only at step 1,
    `use_normal_from_adjacent` after step 1, `skip_input_flip` always,
    `use_keep_orig` tied to `use_merge`, §4.2); the `dvec` screw translation
    rotated into the step's frame (§4.3); the 360°-merge (`use_merge`) with its
    `steps >= 3` gate, identity-carried (not positional) final-to-original vert
    pairing, and three-stage vert/edge/face weld (§5); the element-count deltas
    per mode (§6); and the edge-case / A/B taxonomy (quarter-pipe, full-rev
    merge with merge-off + `steps=2` contrasts, face band, flip pin, duplicate
    fan, `dvec` helix, degenerate / negative-angle / empty cases, §7).
    Cross-links [`EXTRUDE.md`](operators/EXTRUDE.md) (the per-step engine and
    the winding flags it threads), [`DUPLICATE.md`](operators/DUPLICATE.md)
    (the duplicate-mode clone), [`ROTATE.md`](operators/ROTATE.md) /
    [`TRANSLATE.md`](operators/TRANSLATE.md) (the per-step transforms),
    [`MIRROR.md`](operators/MIRROR.md) / [`SYMMETRIZE.md`](operators/SYMMETRIZE.md)
    (the non-iterated composite siblings), and
    [`WELD_VERTS.md`](operators/WELD_VERTS.md) /
    [`REMOVE_DOUBLES.md`](operators/REMOVE_DOUBLES.md) (the merge engine the
    360° weld reuses).

49. **[`BEVEL.md`](operators/BEVEL.md)** — the **bevel** operation: round off
    a sharp edge or a pointed corner into a multi-faceted transition. The
    largest, most geometry-heavy operator in the kernel — a topological surgery
    (build a ring of offset verts and a cap/strip of new faces) wrapped around a
    numeric placement solver, and by a wide margin the longest chapter here.
    `BEVEL.md` holds the intro and the section index; the sections themselves
    live in the [`operators/bevel/`](operators/bevel/) pages. It
    pins the operator's purpose and the **complete** parameter / slot surface
    (§1, every BMOP slot — `offset`/`offset_type`, `segments`,
    `profile`/`profile_type`/`custom_profile`, `affect`, `clamp_overlap`,
    `material`, `loop_slide`, `mark_seam`/`mark_sharp`, `harden_normals`,
    `face_strength_mode`, `miter_inner`/`miter_outer`/`spread`, `vmesh_method`,
    and the `verts.out`/`edges.out`/`faces.out` buffers). The **foundational
    single-segment vertex bevel** is documented to implementable depth: ring
    placement along incident edges (§4), ring + cap construction and cap winding
    (§5), and the incident-face re-stitch for the interior closed-fan and
    boundary open-fan cases (§6). So is the **single-segment edge bevel** (§7) —
    the isolated manifold edge, the terminal leg meet, the multi-edge junction's
    boundvert ring and pairwise offset-line meet-point (§7.6), and the
    inconsistently-wound one-sided strip (§7.8). §8, **the multi-segment
    machine**, carries that machine at the same depth: the sub-stage map (§8.1),
    boundvert profile chains (§8.2), the `CUTOFF` fill
    (§8.3, including the pipe predicate of §8.3.4.1), the `ADJ` adjacency-grid
    fill and its general-ring dispatch (§8.5, §8.5.5.5), profile sampling and the
    superellipse family including custom curves (§8.6), per-element weights
    (§8.7), `loop_slide` (§8.8), **miters** (§8.9 — over three thousand lines:
    reflex classification, the outer and inner miters, the one-segment
    construction, arc sampling and the mitered cap, and the dispatch tables for
    which fill a mitered ring reaches), the `harden_normals` /
    `face_strength_mode` shading post-pass (§8.10), and vertex-mode multi-segment
    routing (§8.11). `offset_type` in edge mode, with the per-side
    `offset_l` / `offset_r` values it produces, is §7.9, and `clamp_overlap` in
    edge mode (the per-face collision visits and the single limit factor) is
    §7.10. §8.4 is the parameter-by-parameter coverage map; no forward stub
    remains. The matching
    parity rows in
    `bmesh-parity/operators/bevel.md` correspondingly run from ✅ through 🚧 and
    📝 — treat any ⏸ description of §8 as stale. Records the count deltas + A/B
    taxonomy (§9) and the `bms_bevel` FFI shape a scaffold needs (§10).
    Cross-links
    [`INSET.md`](operators/INSET.md) (the closest corner-cut-and-ribbon cousin),
    [`POKE.md`](operators/POKE.md) (the face-centre-fan dual), and
    [`CREATE_VERT.md`](operators/CREATE_VERT.md) /
    [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8 (the constructive
    primitives it stands on — bevel adds no new Euler operator).

50. **[`SUBDIVIDE_EDGERING.md`](operators/SUBDIVIDE_EDGERING.md)** — the
    **subdivide-edge-ring** operation: BMesh's loop-cut-style refinement.
    Takes one or more selected **edge rings** (families of edges parallel
    across a strip of quads), inserts `cuts` new parallel rings between the
    strip's rim rings, and stitches them across the strip. This chapter is a
    **foundational start**: it pins the operator's purpose and the complete
    BMOP parameter / slot surface (§1 — `edges`, `cuts`, `interp_mode`,
    `smooth`, `profile_shape`, `profile_shape_factor`, `faces.out`), defines
    what an edge ring is versus an edge loop (§2, with the radial-walk
    across-quads trace and its boundary / non-quad / cycle-closure
    terminations), and documents the **core uniform single-cut** form
    (`cuts = 1`, `interp_mode = LINEAR`, `smooth = 0`) to implementable depth:
    the per-rung midpoint split (§3, reusing the split-edge-make-vert Euler
    operator), the straight-cross strip fill (§4, one face-split per strip
    quad), the chord-midpoint ring geometry (§5), and the open/closed
    element-count deltas (§4.1). The `cuts ≥ 2` multi-ring band,
    `interp_mode` PATH/SURFACE, the `smooth` / `profile_*` bulge, and the
    `faces.out` slot are surveyed as **deferred parity rows** (§6). Cross-links
    [`SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) (the shared per-edge
    cut + the §5.2-opposite straight cross-cut),
    [`BRIDGE_LOOPS.md`](operators/BRIDGE_LOOPS.md) (the band-fill machinery,
    applied inside a strip instead of between boundary loops), and
    [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §4 / §8 (the
    disk/radial walk and the split Euler operators it stands on).

51. **[`UNSUBDIVIDE.md`](operators/UNSUBDIVIDE.md)** — the **unsubdivide**
    operation: BMesh's pattern-based grid coarsening, a result close to
    *undoing* a uniform single-cut subdivide. Takes a set of vertices and
    an `iterations` count and dissolves an **every-other** subset of them so
    that `2 × 2` blocks of grid cells merge back into one larger cell. This
    chapter documents the **foundational core** (a single step over a
    regular quad grid) to implementable depth: the §3 per-vertex eligibility
    test (interior-cross / interior-tri-fan / boundary-tee / wire-pair
    shapes, counted by incident-edge radial mix), the §4 two-colour flood
    fill that picks an independent set of grid-parity verts (the
    `INIT`/`IGNORE`/`COLLAPSE` marking and the alternating front expansion),
    and the §5 per-vertex fan-merge dissolve (the n-gon corner-cut pre-pass
    + manifold-fan join / boundary edge-collapse / wire collapse) with the
    §5.2 element-count delta and the §5.3 `iterations` early-out. The
    multi-step convergence detail, partial-region border shapes, irregular
    /non-grid behaviour, and sculpt/multires aspects are surveyed as
    **deferred parity rows** (§7). It is the conceptual inverse of the
    four-edges-cut quad plus-split of
    [`SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md) §5.4, and reuses the
    fan-merge of [`DISSOLVE_VERTS.md`](operators/DISSOLVE_VERTS.md) §2 / §6
    plus the split Euler operators of
    [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §8.

52. **[`CONVEX_HULL.md`](operators/CONVEX_HULL.md)** — the **convex hull**
    operation: take an input vertex set, compute the 3D convex hull of the
    vertex *positions*, and materialise it as faces in the mesh. The chapter
    is firewalled from the hull *math* (which lives in the now-✅
    [Convex hull (3D) prerequisite](../bmesh-parity/prerequisites/convex_hull.md))
    and develops only the **surgery + classification**: the §1 parameter set
    (`input` verts drive the cloud; the single `use_existing_faces` knob — no
    `delete_unused` / `make_holes` BMOP params, those are editor-tool
    post-passes), the §3 facet→triangle-fan consumption of the neutral
    `HullTopology`, the §6 per-triangle edge-reuse / face find-or-create
    surgery with §6.1 example-face customdata seeding, the §5
    `use_existing_faces` reuse-as-hole path, the §4/§7 interior/unused
    classification feeding the four output slots, and the §8 degenerate
    (coplanar / collinear / coincident) cases. §9 explains why the operator is
    **not** naively isomorphism-comparable (legitimate triangulation
    divergence vs Bullet) and the three comparison strategies, the strict one
    blocked on a `bms_convex_hull` FFI shim. Cross-links the prerequisite for
    the math and [`DELETE.md`](operators/DELETE.md) /
    [`DISSOLVE_LIMIT.md`](operators/DISSOLVE_LIMIT.md) for the editor-level
    delete-unused / n-gon-merge compositions.

53. **[`TRIANGLE_FILL.md`](operators/TRIANGLE_FILL.md)** — the **triangle
    fill** operation: take a *set of boundary edges*, discover the closed
    regions they enclose, and span those regions with triangles. The §1.1
    load-bearing fact is the fill engine is a **scanline sweep**, *not* a
    constrained-Delaunay triangulation — it does **not** consume the
    [CDT prerequisite](../bmesh-parity/prerequisites/constrained_delaunay.md);
    Delaunay-ness only enters via the optional `use_beauty` post-pass. The
    chapter develops the §1 parameter set (`edges`, `normal`, `use_beauty`,
    `use_dissolve`), the §3 robust fill-normal derivation, the §4
    winding-from-boundary vote (rim-of-a-hole case), the §5 per-triangle
    no-double face surgery, the §6 beautify edge-rotation post-pass, the §7
    `use_dissolve` join-to-n-gon post-pass, the §8 edge cases (open net,
    multi-loop annulus, non-planar, degenerate), and the §9 equivalence
    analysis — why the default fill is **not** naively isomorphism-comparable
    (non-unique interior triangulation) and the three comparison strategies,
    the cleanest being `use_dissolve = true` whole-mesh isomorphism. Cross-links
    [`CONVEX_HULL.md`](operators/CONVEX_HULL.md) for the parallel
    non-uniqueness argument and [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md)
    §9 for the composed face join the dissolve post-pass uses.

54. **[`SOLIDIFY.md`](operators/SOLIDIFY.md)** — the **solidify face region**
    operation: give a selected face sheet volume by keeping the original as the
    inner shell, duplicating it as the outer shell, walling the open boundary,
    and pushing the duplicate out along a smoothed per-vertex normal by a
    `thickness`. Structurally it is **region extrude with `use_keep_orig = true`**
    ([`EXTRUDE.md`](operators/EXTRUDE.md) §11.2) plus a preparatory winding flip,
    a high-quality smoothed region normal (§4: per-edge angle-weighted
    accumulation, π/2 boundary-edge heuristic, the two fallbacks), and a
    solid-angle-weighted shell-factor thickness offset (§5: `1/|dot(n_v,n_f)|`
    per-corner term, corner-angle-weighted mean, signed thickness). It adds **no
    new topology surgery**. Cross-links [`EXTRUDE.md`](operators/EXTRUDE.md) for
    the inherited duplicate-and-wall surgery and [`INSET.md`](operators/INSET.md)
    §8.2 for the parallel shell-factor construction.

55. **[`PLANAR_FACES.md`](operators/PLANAR_FACES.md)** — the **planar-faces**
    operation: iteratively flatten selected faces toward their own best-fit
    plane. Each non-triangle selected face contributes a point-and-normal plane
    (the face's length-weighted median center as the point — *frozen* at the
    input geometry — and the face's stored normal from before the call as the
    orientation, §3.2 / §4.1 / §4.3); every vertex is **orthogonally
    projected** onto its
    incident faces' planes and pulled toward the **mean** of those projections,
    blended by `factor` (§4.2 / §5.1). The `iterations` loop lets a **connected
    patch** of faces, which fight over shared verts, converge, with an early-out
    when a pass moves nothing (§5.3). A **position-only** operator in the
    [`SMOOTH_VERT.md`](operators/SMOOTH_VERT.md) / [`TRANSFORM.md`](operators/TRANSFORM.md)
    family — `ΔV = ΔE = ΔF = 0`, no Euler operator — that, unlike them, leaves
    every stored normal as it was, and whose
    declared `geom.out` slot is always **empty** (§1.1). **Triangles are skipped**
    on side count (§3.1). Contrasts smooth-vert (which averages neighbour
    *positions*, not face *projections*) and connect-verts-nonplanar (which
    *splits* a non-planar face rather than *flattening* it), §9.

56. **[`OFFSET_EDGELOOPS.md`](operators/OFFSET_EDGELOOPS.md)** — the
    **offset-edge-loops** operation: BMesh's "lay a parallel edge loop on each
    side of a selected edge loop, **changing only topology**" tool (the editor's
    "Offset Edge Loops" / "Offset Edge Slide" kernel). It splits the
    **transverse** edges that cross the selection — each split drops a new vert
    *coincident* with its junction vert at `t = 1.0`, so the rail is laid on top
    of the selection and only slid apart by a separate follow-up pass (§1 / §3.3)
    — then re-splits the touched non-triangle faces between their two new
    flanking verts so each rail becomes a real edge loop (§3.4 Case A, with a
    backward-walk Case B for n-gons crossed by several splits). Works on the
    **mixed** junction verts only — those touching both a selected and an
    unselected edge (§3.2). Open ends of the selection are either **capped** or
    left **open** with the cap vert dissolved, per `use_cap_endpoint` (§5). The
    BMOP has only `edges` / `use_cap_endpoint` in and `edges.out` out — **no
    cut-count slot** (one rail per side per call; multi-cut = re-invoke) and **no
    offset-distance slot** (topology only). Dual to the loop-cut of
    [`SUBDIVIDE_EDGERING.md`](operators/SUBDIVIDE_EDGERING.md) (perpendicular vs
    parallel), §8 / §10.

57. **[`WIREFRAME.md`](operators/WIREFRAME.md)** — the **wireframe** operation:
    replace a region of faces with a lattice of solid struts running along the
    region's edges, each original edge becoming a four-sided tube of quads and
    the face interiors left as open windows. Structurally a **per-face inset
    frame plus a two-sided strut bridge** — it reuses the in-plane *face
    tangent* inset direction and `use_even_offset` shell-angle correction of
    [`INSET.md`](operators/INSET.md) (§4.3 tangent + §5.2 even-offset), and
    offsets duplicated hub verts to
    *both* sides of the surface along the vertex normal like
    [`SOLIDIFY.md`](operators/SOLIDIFY.md) (§5). Covers the full slot surface —
    `thickness` / `offset` / `use_replace` / `use_boundary` / `use_even_offset`
    / `use_relative_offset` / `use_crease` / `crease_weight` / `material_offset`
    (the last read-but-not-applied at the BMOP layer, §9) — the strut-quad
    bridge and shared-edge tube closure (§4.4, §11.3), rim capping (§6),
    original-geometry replacement with the partial-selection keep-alive guard
    (§7), and the element-count / edge-case taxonomy (§11).

58. **[`REGION_EXTEND.md`](operators/REGION_EXTEND.md)** — the **region-extend**
    operation: the kernel behind the editor's *select-more* / *select-less*
    commands. A pure **topological query** (no Euler operator, `ΔV = ΔE = ΔF = 0`)
    that walks one ring of incident geometry outward (grow) or inward (shrink)
    from a selection and reports it in `geom.out`. Covers the full slot surface —
    `geom` in / `geom.out` out, `use_contract` (grow vs shrink direction),
    `use_faces` (vert-based edge grow vs face-based face grow), and
    `use_face_step` (step across the edge cycle vs the face cycle, i.e. orthogonal
    vs diagonal neighbours) — the exact `geom.out` contents per direction (the new
    outward ring for grow vs the inner boundary subset for shrink), and the
    hidden-skip / wire-edge / non-manifold / mixed-input edge cases.

59. **[`EDGELOOP_FILL.md`](operators/EDGELOOP_FILL.md)** — the **edgeloop-fill**
    operation: take a *buffer of edges* forming one or more simple closed loops and
    cap each loop with a **single n-gon** face. The §1.1 load-bearing fact is
    that this is **not** a triangulation — one face per loop, no interior edges
    or verts — so it does **not** consume the
    [CDT prerequisite](../bmesh-parity/prerequisites/constrained_delaunay.md)
    (resolving a `FOLLOWUPS.md` Fill-family↔CDT open question). The chapter
    develops the §1 slot set (`edges`, `mat_nr`, `use_smooth`), the §3
    vertex-collection + `#verts == #edges` count gate, the §4 exactly-two-loop-
    edges-per-vertex valence gate (all-or-nothing rejection, the behavioural
    contrast with [`TRIANGLE_FILL.md`](operators/TRIANGLE_FILL.md)'s tolerant
    region discovery), the §5 cycle walk (started from each loop's earliest
    buffer edge and steered by that edge's endpoint order and the start vertex's
    disk order) and the per-loop winding vote read from each side's radial entry
    (`with > against` reverses the walk; a tie, the free loop included, keeps
    it), the §6 already-faced idempotence skip, the §7 edge cases, and the §8
    equivalence analysis (directly isomorphism-comparable, winding compared for
    every loop). Cross-links [`TRIANGLE_FILL.md`](operators/TRIANGLE_FILL.md) for the
    general edge-net fill and [`MESH_COMPARISON.md`](MESH_COMPARISON.md) for the
    equivalence model.
60. **[`GRID_FILL.md`](operators/GRID_FILL.md)** — the **grid-fill** operation:
    span the rectangular region between **two opposing open edge loops** with a
    regular grid of **quad** faces. The §1.1 load-bearing fact mirrors the rest
    of the fill family: grid-fill is a *structured* fill (interpolated lattice of
    quads), **not** a triangulation, so it does **not** consume the
    [CDT prerequisite](../bmesh-parity/prerequisites/constrained_delaunay.md). The
    chapter develops the §1 slot set (`edges`, `mat_nr`, `use_smooth`,
    `use_interp_simple`), the §2 structural picture (the two side loops + two
    discovered rail loops form the grid boundary; only interior verts are
    created), the §3 input resolution (two-open-loop gate, rail discovery by
    wire/boundary walk, endpoint pairing/flip, span equalisation), the §4 grid
    addressing + winding vote, the §5 interior-vertex interpolation (default
    transform blend vs §6 `use_interp_simple` bilinear), the §7 attribute
    stamping (`mat_nr` / `use_smooth`) and `faces.out`, the §8 rejection /
    edge cases, and the §9 equivalence analysis. Contrast
    [`EDGELOOP_FILL.md`](operators/EDGELOOP_FILL.md) (one n-gon per closed loop)
    and [`TRIANGLE_FILL.md`](operators/TRIANGLE_FILL.md) (sweep triangulation of
    an edge net).
61. **[`BEAUTIFY_FILL.md`](operators/BEAUTIFY_FILL.md)** — the **beautify-fill**
    operation: given an existing patch of triangles + a set of rotatable edges,
    **rotate interior shared diagonals** toward a better-shaped (Delaunay-like)
    triangulation, repeating until no rotation improves the patch. The §4
    load-bearing fact is that this is a **greedy local hill-climb under a beauty
    cost metric**, driven by a **min-cost worklist** with a **per-edge
    visited-state guard** that prevents cycling — deterministic for a fixed
    input + metric, but a local (not global) optimum. The chapter develops the
    §1 slot set (`faces`, `edges`, `use_restrict_tag`, `method`) and §1.1
    relationship to loopmesh's existing per-polygon beauty pass (shared AREA
    kernel; the standalone op adds the ANGLE metric, the live-mesh edge-rotation
    driver, and the cycle guard), the §2 quad/diagonal structural picture, the
    §3 edge-eligibility gates, the §4 beauty cost metric (§4.1 ANGLE dihedral,
    §4.2 AREA area-over-perimeter), the §5 convergence loop (worklist +
    visited-state cycle prevention + bounded local re-score), the §6
    constraint-edge protection (by omission / `use_restrict_tag` / structural
    gates), the §7 invariant output picture, the §8 edge cases, and the §9
    equivalence analysis. Reuses the edge-rotate surgery of
    [`ROTATE_EDGES.md`](operators/ROTATE_EDGES.md) §2 and is the standalone form
    of [`TRIANGLE_FILL.md`](operators/TRIANGLE_FILL.md) §6's `use_beauty` pass.
62. **[`HOLES_FILL.md`](operators/HOLES_FILL.md)** — the **holes-fill** operation:
    take a *set of boundary edges*, discover the minimal closed cycles they bound,
    and cap each discovered hole with a **single n-gon**, then filter by perimeter
    size and inherit the surrounding surface's attributes + winding. The §1.1
    load-bearing fact mirrors [`EDGELOOP_FILL.md`](operators/EDGELOOP_FILL.md):
    this is **not** a triangulation — one face per hole, no interior diagonals —
    so it does **not** consume the
    [CDT prerequisite](../bmesh-parity/prerequisites/constrained_delaunay.md)
    (resolving the last `FOLLOWUPS.md` Fill-family↔CDT open item for holes-fill).
    §1.2 frames it as a thin wrapper over the shared **edgenet minimal-cycle
    fill** core (documented to implementable depth in §4). The chapter develops
    the §1 slot set (`edges`, `sides`), the §3 boundary-net tagging, the §4
    two-front breadth-first minimal-cycle search (§4.1 fillable/"step-ok" edges,
    §4.2 the two-front walk and its exact visiting order, §4.3 the spans-distinct-faces gate,
    §4.4 overlap rejection, §4.5 minimality refinement, seed order + termination, §4.6 cap
    build and corner order), the §5 `sides`
    post-fill deletion (the "fill-then-delete" workaround and why it is
    observable), the §6 attribute inheritance + winding coherence
    (§6.1 custom-data, §6.2 coherence vote, §6.3 recalculate-face-normals over
    caps the flood never reaches), the §7 edge cases, and the §8 equivalence
    analysis (directly isomorphism-comparable, winding-sensitively, for surface
    holes and free wire loops alike). Contrast
    [`GRID_FILL.md`](operators/GRID_FILL.md) (structured quad lattice) and
    [`TRIANGLE_FILL.md`](operators/TRIANGLE_FILL.md) (sweep triangulation).

63. **[`CREATE_GRID.md`](operators/CREATE_GRID.md)** — the **create-grid**
    operation: BMesh's planar-grid primitive constructor, which lays down a
    flat `x_segments` × `y_segments` field of quad faces spanning the square
    `[-size, +size]²` in the local `z = 0` plane, transforms every vertex by a
    4×4 `matrix`, and optionally paints a default unit-square UV unwrap. Purely
    constructive — no preconditions, no surgery on prior elements, never fails;
    it **appends** the grid to whatever the mesh holds. Covers the `x_segments`
    / `y_segments` segment counts (clamped to a minimum of 1, §1/§7), the
    `size` half-extent and even lattice spacing (§2.1), the **row-major**
    vertex layout and `verts.out` ordering `index(ix,iy) = ix + iy·(nx+1)`
    (§2.2), the per-vertex `matrix` transform (§2.3), the per-cell CCW quad
    construction via the **edge-reusing** face-create primitive so interior
    edges are shared (§3), the `calc_uvs` seamless `[0,1]²` unwrap keyed on
    per-cell build order (§4), the `ΔV/ΔE/ΔF/ΔLoops` count deltas (§6), the
    edge-case taxonomy (single-quad `1 × 1`, segment clamp, `size = 0` collapsed
    patch, missing UV layer, mirror transform, §7), and the equivalence /
    A/B contract (§8). The batched, connectivity-wiring sibling of the
    single-element [`CREATE_VERT.md`](operators/CREATE_VERT.md); stands on the
    face-create primitive
    ([`BMESH_API.md`](BMESH_API.md) §3 "Creation and deletion",
    `BM_face_create_verts`).

64. **[`CREATE_CUBE.md`](operators/CREATE_CUBE.md)** — the **create-cube**
    operation: BMesh's box primitive constructor, which places eight corner
    vertices at `(±off, ±off, ±off)` (with `off = size/2`, a **full** edge
    length unlike create-grid's half-extent), wires them into six outward-wound
    quads — one per axis-aligned side — via the **edge-reusing** face-create
    primitive so the result is a watertight closed shell (`V − E + F = 2`), and
    optionally paints a default cube-cross UV net. Purely constructive — no
    preconditions, no surgery, never fails; it **appends** the cube to whatever
    the mesh holds. Always exactly 8 verts / 12 edges / 6 quads (**no** segment
    parameter). Covers the corner-creation order and sign-bit `verts.out`
    labelling (§2.1), the per-corner `matrix` transform (§2.2), the six-face
    table and outward winding (§3), the `calc_uvs` cube-cross net keyed on
    build order (§4), the fixed `ΔV/ΔE/ΔF/ΔLoops` count deltas (§6), the
    edge-case taxonomy (the `size = 0` → **unit cube** override that diverges
    from create-grid's collapse, negative `size`, missing UV layer, mirror
    transform, §7), and the equivalence / A/B contract (§8). The closed-solid
    sibling of the flat [`CREATE_GRID.md`](operators/CREATE_GRID.md); stands on
    the face-create primitive
    ([`BMESH_API.md`](BMESH_API.md) §3 "Creation and deletion",
    `BM_face_create_verts`).

65. **[`CREATE_CIRCLE.md`](operators/CREATE_CIRCLE.md)** — the **create-circle**
    operation: BMesh's circular-polygon primitive constructor, which places
    `segments` vertices evenly spaced on the circle of radius `radius` in the
    local `z = 0` plane (vertex `a` at angle `2π · a / segments`, wound
    counter-clockwise from `+z`), closes them into an `n`-edge ring, and —
    when `cap_ends` is set — fills the ring with a cap: a single **n-gon**
    (`cap_tris = false`, built as a triangle fan then dissolved into one face)
    or a **triangle fan** from a centre apex (`cap_tris = true`). Transforms
    every vertex by a 4×4 `matrix` and optionally paints a default radial UV
    unwrap on the cap. Purely constructive — no preconditions, no surgery on
    prior elements (beyond the dissolve that forms the n-gon), never fails; it
    **appends** the circle to whatever the mesh holds. Covers the `segments`
    count and ring math (§2.1), the optional centre vertex (§2.2), the
    per-vertex `matrix` transform (§2.3), the ring / fan / n-gon construction
    and counter-clockwise winding (§3), the radial `calc_uvs` unwrap keyed on
    the inverse transform (§4), the cap-dependent `ΔV/ΔE/ΔF/ΔLoops` count
    deltas (§6), the edge-case taxonomy (`segments = 0` no-op, degenerate low
    segment counts, `radius = 0` collapse, uncapped/ignored flags, mirror
    transform, §7), and the equivalence / A/B contract (§8). The round, flat
    sibling of the rectangular [`CREATE_GRID.md`](operators/CREATE_GRID.md) and
    box [`CREATE_CUBE.md`](operators/CREATE_CUBE.md); the base layout the curved
    constructors (cone, uv-sphere) build on; stands on the face-create primitive
    ([`BMESH_API.md`](BMESH_API.md) §3 "Creation and deletion") and, for the
    n-gon cap, the dissolve-faces region-merge.

66. **[`CREATE_CONE.md`](operators/CREATE_CONE.md)** — the **create-cone**
    operation: BMesh's cone / cylinder / truncated-cone primitive constructor,
    which lays down **two** parallel rings of `segments` vertices — a bottom ring
    of radius `radius1` at local `z = -depth/2` and a top ring of radius
    `radius2` at `z = +depth/2` (each wound **clockwise** from `+z`, the opposite
    sign convention to create-circle) — joins them with a wall of `n` outward-
    wound side faces, and optionally fills each open ring with a cap (a single
    **n-gon** or a **triangle fan**, per `cap_tris`). When a ring's radius is `0`
    that ring **collapses to a single apex vertex** (a true cone) and its side
    faces become triangles; equal non-zero radii give a cylinder, distinct
    non-zero radii a frustum. Transforms every vertex by a 4×4 `matrix` and
    optionally paints a default strip-plus-cap-disc UV unwrap (the wall is
    unwrapped even when uncapped). Purely constructive — no preconditions, never
    fails; **appends** to whatever the mesh holds. Covers the two-ring layout and
    the sign twist (§2.1), the optional centre apexes (§2.2), the zero-radius
    apex collapse (§2.3), the per-vertex transform (§2.4), the wall / fan / n-gon
    construction and outward winding (§3), the strip + radial-disc `calc_uvs`
    unwrap (§4), the cap/radius-dependent `ΔV/ΔE/ΔF/ΔLoops` count deltas split
    into frustum and cone tables (§6), the edge-case taxonomy (`segments = 0`
    no-op, single / double apex collapse, `depth = 0` coplanar rings, negative
    `depth`, uncapped-but-UV'd wall, §7), and the equivalence / A/B contract
    (§8). The solid, two-ring elaboration of the flat single-ring
    [`CREATE_CIRCLE.md`](operators/CREATE_CIRCLE.md); stands on the face-create
    primitive ([`BMESH_API.md`](BMESH_API.md) §3 "Creation and deletion"), the
    edge-collapse Euler operation (apex collapse), and the dissolve-faces
    region-merge (n-gon caps).

67. **[`CREATE_UVSPHERE.md`](operators/CREATE_UVSPHERE.md)** — the
    **create-uvsphere** operation: BMesh's longitude/latitude sphere primitive
    constructor, which lays down a **stack** of constant-latitude rings —
    `v_segments − 1` interior rings between the two poles, each carrying
    `u_segments` vertices wound **clockwise** from `+z` (the same `(+sin θ,
    +cos θ)` convention as create-cone) — joins adjacent interior rings with quad
    bands and closes the topmost and bottommost rings off with a **triangle fan at
    each pole**. Every vertex lands at distance `radius` from the local origin;
    both segment counts are **clamped to a minimum of `1`** (a count of `0` builds
    a degenerate shell, *not* nothing — a deliberate divergence from create-cone's
    `segments = 0` no-op, and a match for create-grid's clamp). Transforms every
    vertex by a 4×4 `matrix` in a final pass and optionally paints a default
    **equirectangular** UV unwrap (longitude → `u`, latitude → `v`). Purely
    constructive — no preconditions, never fails; **appends** to whatever the mesh
    holds. Covers the lattice + pole layout and the longitude convention (§2.1),
    the sweep-vs-direct build and the internal own-vertex merge (§2.2 / §3), the
    final-pass transform (§2.3), the quad-band + pole-fan construction and outward
    winding (§3), the equirectangular `calc_uvs` unwrap (§4), the count deltas
    (`ΔV = u·(v−1)+2`, `ΔE = u·(2v−1)`, `ΔF = u·v`, χ = 2; the bicone at `v = 2`,
    §6), the edge-case taxonomy (segment clamp, low-count degeneracies,
    `radius = 0` collapse, negative `radius`, §7), and the equivalence / A/B
    contract including the `verts.out` don't-care slot-order note (§8). The closed,
    multi-ring elaboration of the two-ring [`CREATE_CONE.md`](operators/CREATE_CONE.md)
    (both ends collapsed to a pole, unconditionally); stands on the face-create
    primitive ([`BMESH_API.md`](BMESH_API.md) §3 "Creation and deletion") plus, in
    the reference operator, the edge-extrude / rotate / vertex-merge passes a
    direct build can skip.

68. **[`CREATE_ICOSPHERE.md`](operators/CREATE_ICOSPHERE.md)** — the
    **create-icosphere** operation: BMesh's **geodesic** sphere primitive
    constructor, which lays down a fixed **base icosahedron** (12 vertices, 20
    triangular faces, all at distance `radius`) and then — for `subdivisions > 1` —
    hands the base shell's 30 edges to the **edge-subdivision** operator
    ([`SUBDIVIDE_EDGES.md`](operators/SUBDIVIDE_EDGES.md)) in its triangular
    grid-fill / **spherical-projection** mode, splitting every edge into
    `k = 2^(subdivisions−1)` segments, replacing each base triangle with `k²`
    smaller triangles (split-edge vertices **shared** between neighbours), and
    projecting every new vertex out onto the sphere of radius `radius`. Unlike
    [`CREATE_UVSPHERE.md`](operators/CREATE_UVSPHERE.md) it has **no poles and no
    seam** — an all-triangle shell with the 12 base verts five-valent and the
    subdivision verts six-valent. Transforms every vertex by a 4×4 `matrix` in a
    final pass (after projection) and optionally paints a fixed default UV net.
    Purely constructive — no preconditions, never fails; **appends** to whatever the
    mesh holds. Covers the base vertex/face/edge layout (§2), the
    subdivision-to-geodesic scheme and shared split-edge dedup (§3), the **critical
    UV caveat** that the unwrap is **build-order/loop-index keyed, NOT position
    keyed** (the create-cube lesson, opposite of create-uvsphere — §4), the count
    deltas (`ΔV = 10k²+2`, `ΔE = 30k²`, `ΔF = 20k²`, χ = 2; §6), the edge-case
    taxonomy (`subdivisions ≤ 1` → bare icosahedron with no clamp/no-op, large
    levels, `radius = 0` collapse, negative `radius`, §7), and the equivalence / A/B
    contract including the `verts.out` don't-care slot-order note (§8). The geodesic
    sibling of the latitude/longitude [`CREATE_UVSPHERE.md`](operators/CREATE_UVSPHERE.md);
    stands on the face-create primitive ([`BMESH_API.md`](BMESH_API.md) §3
    "Creation and deletion") and the spherical edge-subdivision operator.

69. **[`FACE_ATTRIBUTE_FILL.md`](operators/FACE_ATTRIBUTE_FILL.md)** — the
    **face-attribute-fill** operation: take a *set of destination faces* and
    rewrite each one's attributes (and, optionally, winding) by inheriting them
    from an **adjacent face not in the set** — the bare attribute-inheritance
    pass that [`HOLES_FILL.md`](operators/HOLES_FILL.md) §6, the edge-net fill,
    and bisect all invoke after manufacturing new faces. Changes **no topology**
    (§2): only per-face data, per-corner loop data, and orientation. The
    load-bearing framing is that the input faces are **destinations, not
    sources** — data flows *from the unselected surround into the selected set*
    (§3). Develops the §1 slot set (`faces`, `use_normals`, `use_data`,
    `faces_fail.out`) and the §1.1 flag independence, the §3 destination/source
    tag model, the §4 breadth-first inward flood (§4.1 frontier seeding —
    boundary edges are never frontiers, §4.2 two-ring propagation, §4.3 per-face
    source selection, §4.4 the winding-coherence flip, §4.5 face + loop
    custom-data inheritance, §4.6 the enqueue-before-mutate ordering), the §5
    `faces_fail.out` unreachable-destination reporting, the §6 flag-combination
    table, the §7 edge cases, and the §8 equivalence analysis (winding-sensitive
    for the orientation axis, layer-aware / explicit read-back for the attribute
    axis, topology-blind). Shares the §4.4 coherence rule with
    [`HOLES_FILL.md`](operators/HOLES_FILL.md) §6.2 and
    [`EDGELOOP_FILL.md`](operators/EDGELOOP_FILL.md) §5.

70. **[`FLIP_QUAD_TESSELLATION.md`](operators/FLIP_QUAD_TESSELLATION.md)** — the
    **flip-quad-tessellation** operation: BMesh's "flip the diagonal a quad uses
    when split into two triangles" tool. For each input face it does exactly one
    thing — **advance the face's first loop by one corner around the loop cycle**
    (a no-op on non-quads, §4) — and marks the loop index table dirty (§2.1). No
    Euler operator, no incidence / winding / geometry / customdata change: only
    *which loop the face calls its start* moves (§2). That start governs the
    **implied fan-triangulation diagonal** — a quad fanned from its first corner
    splits across corners 0–2, so a one-step advance flips the diagonal to corners
    1–3 (§3); the consumer is
    [`BMESH_POLYGON_TRIANGULATION.md`](BMESH_POLYGON_TRIANGULATION.md)'s
    start-respecting `FIXED` quad method. Covers the start-vs-diagonal period
    contrast (start period 4, diagonal period 2 — two applications are a
    tessellation identity, §5.1), the orientation-preserving no-winding-change
    contrast with [`REVERSE_FACES.md`](operators/REVERSE_FACES.md) (§5.2), and a
    long **observability** treatment (§6): the operator is **gate-blind under the
    standard canonical mesh form** (a start rotation is exactly the freedom the
    canonical form normalises away — §6.1 — and the render-tessellation capture is
    start-relative too, §6.2), is observable only via an **absolute-vertex**
    tessellation capture or by composing with `FIXED` triangulate (§6.3), and is a
    genuine **gate-blind parity feature, not a display-only exclusion** (§6.4).
    Closes with the equivalence contract (§6.5), the strong-A/B taxonomy for when
    the observation path lands (§6.6), and the scaffolding/FFI-gap status (§7).
    The instructive contrast on observability is
    [`ROTATE_UVS.md`](operators/ROTATE_UVS.md) — which *re-pairs* corners with UV
    values and so is visible, where this operator re-pairs nothing (§6.1, §8).

71. **[`EDGENET_FILL.md`](operators/EDGENET_FILL.md)** — the **edge-net fill**
    operation: take an *arbitrary set of edges*, discover the minimal closed
    cycles they enclose, and cap each enclosed region with **one n-gon** — the
    general-edge-net generalisation of [`HOLES_FILL.md`](operators/HOLES_FILL.md).
    Built on the **same** shared minimal-cycle fill core, which §4 **reuses by
    reference** from [`HOLES_FILL.md`](operators/HOLES_FILL.md) §4 rather than
    restating. Like holes-fill this is **not** a triangulation (one face per cell,
    no interior diagonals), so it does **not** consume the
    [CDT prerequisite](../bmesh-parity/prerequisites/constrained_delaunay.md)
    (§1.1). The chapter develops the §1 slot set (`edges`, `mat_nr`, `use_smooth`,
    and the **inert** `sides` slot), §1.2's framing of the shared core and the
    *distinct* `edgenet_prepare` endpoint-bridging operator (which edge-net fill
    does **not** invoke — it never invents an edge), the §2 additive structural
    picture, §3 net tagging, §5 the caller's `mat_nr` / `use_smooth` per-face
    stamp, and §6 the attribute flood — including the load-bearing **§6.1
    stamp-vs-flood interaction** (the flood *overwrites* the caller's material /
    smooth for any cap reaching an existing surface, so the knobs are observable
    **only on free-net caps**), §6.2 the free-net winding rule
    (with a worked 2×2 grid), and §6.3 the inert `sides` slot (no post-fill deletion, the no-op
    contrast with holes-fill). Closes with the §7 edge-case taxonomy (free
    single-/multi-cell nets, surface-touching caps, open chains) and the §8
    equivalence analysis (winding-sensitive on free-net caps,
    value-sensitive on the material / smooth knobs where they survive). Contrast
    [`HOLES_FILL.md`](operators/HOLES_FILL.md) (boundary-hole intent, active
    `sides`, inherit-only) and [`EDGELOOP_FILL.md`](operators/EDGELOOP_FILL.md)
    (one clean closed loop per input).

72. **[`EDGENET_PREPARE.md`](operators/EDGENET_PREPARE.md)** — the **edge-net
    prepare** operation: the small input-side pre-processor that closes an
    *almost-closed* edge net — one or two **open chains** with dangling free
    ends — by adding the one or two **connecting edges** that make it fillable,
    so a subsequent [`EDGENET_FILL.md`](operators/EDGENET_FILL.md) can cap it.
    The smallest slot surface in the fill family: `edges` in, `edges.out` out,
    **no knobs**, inert `NOP` type flag — it creates only edges (no verts, no
    faces) and deletes nothing. The chapter's load-bearing accuracy point is that
    prepare does **not** split T-junctions: its input contract is a **branchless**
    net (§3), and any vertex with three or more selected edges (a branch) rejects
    the whole input. What it actually does is **bridge the free endpoints of open
    chains** — one new edge for a single chain (§5.1), two for a pair (§5.2, with
    a **bowtie-avoidance** endpoint-pairing test), under a **no-duplicate**
    guarantee (§5.3) and a hard **two-chain limit** (§4). §6 develops the
    observability picture — prepare is **gate-visible** on the edge set (the new
    edges are seen by an ordinary topology canonical form, with no winding/normal
    axis since edges are unordered), the **only** gate-blind axis being the §6.1
    `edges.out` no-duplicate wrinkle. Closes with the §7 edge-case taxonomy and
    the §8 equivalence analysis. The input-side companion to
    [`EDGENET_FILL.md`](operators/EDGENET_FILL.md) (which does **not** invoke
    prepare and never invents a connecting edge): the two compose as a pipeline
    *prepare then fill* but are wholly separate operators.

73. **[`CONTEXTUAL_CREATE.md`](operators/CONTEXTUAL_CREATE.md)** — the
    **contextual-create** operation: the editor's *make edge/face* (**F** key)
    kernel, a **dispatcher** that counts the selected verts / edges / faces and
    routes to one of several sub-behaviours rather than running a single
    algorithm. §1 gives the mixed `geom` slot and the `mat_nr` / `use_smooth`
    knobs and the `faces.out` / `edges.out` outputs; §1.1 frames the operator as
    a **cascade of `(totv, tote, totf)` guards** (each either returns or falls
    through), which §3–§10 develop in priority order: two verts → **one edge**
    (§4); an open chain plus one isolated vert (`totv == tote + 2`) → add two
    edges to fold the free vert in, then fall through (§5); any edges →
    [edge-net prepare](operators/EDGENET_PREPARE.md) then
    [edge-net fill](operators/EDGENET_FILL.md) (§6, making contextual create a
    **superset** of bare edge-net fill — it runs the prepare pre-pass); any
    faces → [dissolve faces](operators/DISSOLVE_FACES.md), run **even on a
    single face** so a lone face is a no-op (§7); more than two edges →
    [edgeloop fill](operators/EDGELOOP_FILL.md) as the around-existing-geometry
    fallback (§8); the **disabled, editor-history-only** select-line branch,
    triaged-excluded (§9); and the last-resort **vert-cloud n-gon** — angular
    sort about the centroid then cap, wound clockwise around an extreme-point
    reference normal unless a vote over faces already on the ring edges reverses
    it (§10). Closes with
    the §11 edge-case taxonomy (0/1 vert, already-edged pair, single face,
    branched selection) and the §12 per-branch equivalence analysis (whole-mesh
    canonical for the routing decision; winding-sensitive on free-net,
    vert-cloud and edgeloop caps;
    `mat_nr` / `use_smooth` by read-back). It **invents almost no geometry
    itself** — every fill delegates to an existing operator.

Further per-operator chapters will land here
as the parity work uncovers a need for them.

## Acknowledgments

Much of this documentation was written with help from Claude Code and
Opus 4.7, particularly in clarifying the concepts in Weiler’s original
papers and PhD thesis.

## License

This work is marked CC0 1.0. To view a copy of this mark, visit
<https://creativecommons.org/publicdomain/zero/1.0/> or see
[LICENCES/CC0-1.0.txt](LICENCES/CC0-1.0.txt).

SPDX-License-Identifier: CC0-1.0
