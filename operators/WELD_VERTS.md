# Weld Verts

This document describes the **weld-verts** operation: the foundational
*vertex-merge primitive* on which the whole "merge geometry" family is built.
Where dissolve-verts ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)) removes a
vertex and re-stitches its surrounding fan into one face, weld-verts is
coarser and more general: it takes a **map from source vertices to target
vertices** and, for every entry, makes the source vertex *become* its target —
the source is removed and every edge and face that touched it is rewritten as
though it had been incident at the target all along.

Weld-verts is the shared engine under several higher-level operators that all
reduce to "decide which verts should coincide, then fuse them":

- **remove-doubles** and **find-doubles** build the map (verts within a
  distance threshold map to a chosen survivor) and hand it to weld-verts.
- **pointmerge** maps every selected vert to one shared target point.
- **mirror** / **symmetrize** weld a reflected copy back onto the original at
  the symmetry seam.
- the edge **collapse** operator welds an edge's two endpoints together.

Because all of those delegate here, the contract weld-verts honours — *how*
incident edges and faces are rewritten, *what* happens to edges that become
duplicates or zero-length, *what* happens to faces that lose corners below the
3-side minimum, and *which* element's customdata survives — is the contract
those operators inherit. This document is the single place that contract is
written down.

Weld-verts is, in the operator taxonomy, a *destructive map-driven global
merge*. Unlike the dissolve family it is **not** seeded by a topological
neighbourhood (a fan, a region): the map can pair up arbitrary verts anywhere
in the mesh, including verts that are not connected to each other. The operator
makes no geometric decisions of its own — it does not measure distances or
angles; the *caller* has already decided which verts merge by populating the
map.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `targetmap` | vert → vert map | (required) | Each entry `(v_src → v_tar)` means "weld `v_src` onto `v_tar`": `v_src` is removed and its incidence is transferred to `v_tar`. A vert that appears only as a *value* (a target, never a key) survives untouched. A vert in neither position is left alone entirely. |
| `use_centroid` | bool | `false` | When set, each surviving target is moved to the **centroid** of itself and all the sources that map to it, before any topology surgery. When clear, the target keeps its own position and the sources simply vanish onto it. |

The operator emits no topology output buffer in the cut this document covers;
its visible effect is the absence of every source vert and the rewritten
edges/faces. (BMesh's operator framework additionally flushes selection across
the map and recomputes normals as part of the operator wrapper; those are
framework concerns, not part of the merge algorithm, and a parity
implementation reproduces them at the call-site, not inside the core surgery.)

### 1.1 The map is a relation, not a function on both sides

The map's **keys** are the verts that disappear; its **values** are the verts
that survive. The two sets should be disjoint in well-formed input — see §7 for
what happens when a vert is *both* a key and a value (a chained map), which the
operator does **not** resolve transitively. Each key maps to exactly one value
(the map is single-valued on keys); many keys may share one value (many sources
welding onto one survivor — the centroid-cluster case).

---

## 2. The structural picture

The simplest non-trivial case: two verts joined by an edge, one welded onto the
other.

```
   before, map { v_src -> v_tar }:        after:

      a ---- v_tar                    a ---- v_tar
             |                               |
             | {v_tar, v_src}                |    the edge {v_tar, v_src}
             |                          b ---/     collapsed to nothing (its
      b -- v_src                              |    two endpoints became the
       \                                 c --/     same vert) and was removed;
        c                                          v_src is gone, and every
                                                   other edge that touched
                                                   v_src ({b, v_src},
                                                   {c, v_src}) now touches
                                                   v_tar.
```

The edge `{v_tar, v_src}` had both its endpoints become `v_tar` after the
weld, so it is a **zero-length / collapsed edge** and is removed. Every *other*
edge that touched `v_src` (`{b, v_src}`, `{c, v_src}`, …) is rewritten to touch
`v_tar` instead: if an edge `{b, v_tar}` already existed it is *reused* (the two
would-be-duplicate edges merge into one), otherwise a fresh `{b, v_tar}` edge is
created carrying the old edge's attributes. Faces that had `v_src` as a corner
are rebuilt with `v_tar` in its place; a face that ends up with fewer than three
*distinct* corners after the substitution is dropped.

The net delta is *not* fixed by a simple formula the way dissolve-verts' is,
because it depends on how much of the welded vert's neighbourhood already
coincided with the target's. The deltas are best understood per-element-class
(§3–§5):

- every source vert is removed: **−(number of map keys) V**;
- edges spanning a source and its own target collapse and are removed;
- edges spanning a source and a *third* vert are re-pointed, and merge away if
  the target already had that edge;
- faces are rebuilt, and any that degenerate below 3 corners are removed.

The one robust invariant is the **face-validity invariant** (the
degenerate-face + duplicate-face cleanup contract of the JVKE Euler operator,
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5): no face with
fewer than three distinct corners ever survives the weld, and no two faces with
the same corner cycle ever both survive.

---

## 3. Phase A — mark sources and resolve positions

The operator runs in a fixed sequence of mesh-wide passes. The first pass
classifies verts and (optionally) moves targets.

### 3.1 Mark every source vert

Walk every vert of the mesh. A vert that is a **key** in `targetmap` is a
*source*: mark it with a transient delete-bit (see
[`../BMESH.md`](../BMESH.md) §7 for the tool-flag model). Sources are the verts
that will be removed in the final delete pass (§6). A vert that is not a key —
including verts that are only *targets*, and verts mentioned nowhere — is left
unmarked.

### 3.2 Merge header flags onto the target

As each source is marked, fold its selection/visibility header flags into its
target's, so the survivor inherits a sensible combined select/hide state rather
than whichever happened to be set on the target. (The hidden bit is treated
specially — it is *not* force-merged — so welding a visible vert onto a hidden
one does not silently reveal the result.)

### 3.3 Cluster for centroid (only if `use_centroid`)

Group the sources by the target they map to. After all sources are marked, for
each target compute the average of the target's own position plus every source
position in its cluster, and write that centroid back onto the target. This is
the *only* geometric effect weld-verts has, and it happens **before** any
topology surgery so that the later passes see the final positions. When
`use_centroid` is clear, the target keeps its original position and the sources'
positions are simply discarded with the sources.

Note that source **vertex customdata is not interpolated onto the target.** The
target keeps its own per-vert attributes; the source's per-vert customdata is
freed with the source. (Per-loop and per-face customdata flow differently — see
§5.4. The centroid affects *position only*, never the customdata blend.)

---

## 4. Phase B — split faces whose own corners are being merged together

Before edges and faces are rewritten, one subtle case must be handled: a single
face two of whose corners are about to become the *same* vertex, where those two
corners are **not already adjacent** on the face. Welding them directly would
pinch the face into a figure-eight (the face would visit the merged vert twice
with material on both sides), which is not a valid face.

The fix is to **split such a face along the chord between the two corners
first**, so the merge happens on two separate, well-formed faces instead of one
self-touching one.

### 4.1 Detecting the pinch

For each face, walk its loop cycle. For a corner `l` whose vert is a source,
look up its target `v_tar`. If `v_tar` is *also* a corner of the *same* face —
i.e. the face already visits `v_tar` at some other loop `l_tar` — and `l_tar` is
**neither `l` itself nor an immediate neighbour of `l`** on the face, then
welding `l`'s vert onto `v_tar` would make the face touch `v_tar` twice across a
non-trivial span. That is the pinch.

The adjacency exclusion matters: if `l_tar` is immediately next to `l` around
the face, the merge just shortens one edge to nothing (handled cleanly by the
edge/face passes below), so no pre-split is needed. Only a *non-adjacent*
self-merge needs the chord.

### 4.2 The split

When a pinch is found, split the face along the chord from `l` to `l_tar` using
the face-split primitive (SFME,
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). This divides
the face into two sub-faces, one on each side of the chord. The merge of `l`'s
vert onto `v_tar` now happens along the new chord's shared corner rather than
across the interior of one face.

A single face may need **several** such splits (it may have multiple
independent corner-pairs being merged together). After cutting one chord, both
resulting sub-faces are re-examined for further pinches and split again as
needed — the pass repeats over each sub-face until no sub-face has a
non-adjacent self-merge left. Each cut is one SFME call; the chord edges it
creates are ordinary interior edges that the later edge pass will treat like any
other.

```
   A face whose corners 0 and 3 both weld onto the same target vert T
   (0 -> T, 3 already = T), with 0 and 3 non-adjacent:

        3=T --------- 2                3=T --------- 2
        /             |                / \           |
       /              |     split      /   \  chord  |
      4               |    ------->   4     \        |
       \              |                \     \       |
        \             |                 \     \      |
         0=T -------- 1                  0=T -------- 1

   The chord 0-3 cuts the pentagon into a triangle (3,4,0) and a
   quad (0,1,2,3). After the weld of 0 onto T (= 3):
     - the triangle (3,4,0) becomes (T,4,T) — only 2 distinct corners,
       so the face pass (§5.2) reaps it;
     - the quad (0,1,2,3) becomes (T,1,2,T): the collapsed chord edge
       drops out and it rebuilds to the triangle (T,1,2), with 3
       distinct corners — so **one sub-face survives as a triangle**.
   Without the pre-split the single pentagon would have tried to visit T
   twice across corners 0 and 3 — an invalid self-touching face — and
   §5.3's self-touch bail would have dropped the whole pentagon instead,
   leaving no surviving sub-face. The surviving triangle is therefore the
   observable that distinguishes "the §4 pre-split ran" from "it did
   not": a polygon of five or more sides with a non-adjacent self-merge
   keeps a sub-face only when the chord was cut first.
```

---

## 5. Phase C — rewrite edges and faces

With positions resolved (§3) and self-pinching faces pre-split (§4), the
operator rewrites the connectivity. This is two mesh-wide passes: edges first,
then faces.

### 5.1 The edge pass

Walk every edge `e = {v1, v2}`. Substitute each endpoint that is a source with
its target: `v1' = target_of(v1)` if `v1` is a source else `v1`, likewise `v2'`.
Three outcomes:

- **Neither endpoint is a source.** The edge is untouched.
- **Both substituted endpoints are the same vert** (`v1' == v2'`). The edge has
  collapsed to zero length — it now spans a single vertex. Mark it with a
  transient **collapse-bit** and mark it for deletion. It contributes nothing to
  the rewritten faces.
- **The substituted endpoints differ** (`v1' != v2'`). The edge must become
  `{v1', v2'}`. If an edge between `v1'` and `v2'` **already exists**, reuse it
  (the existing edge is the survivor and absorbs the old edge's selection/hide
  flags); otherwise **create** a fresh `{v1', v2'}` edge carrying the old edge's
  attributes. Either way the *old* edge `{v1, v2}` is marked for deletion — its
  role is taken over by the survivor edge. Header flags from the old edge are
  merged onto the survivor.

So after this pass, for every edge that touched a source there is a
corresponding survivor edge between the substituted endpoints (unless it
collapsed), and the old edge is flagged to die.

### 5.2 The face pass

Walk every face `f`. First scan its corners: does any corner's vert map (is a
source)? Does any of its edges carry the collapse-bit from §5.1? If no corner is
a source, the face is untouched. Otherwise the face must be **rebuilt** around
the substituted verts, dropping the collapsed edges:

1. Mark the original face for deletion.
2. Compute the face's *substituted corner count*: `f.len` minus the number of
   collapse-bit edges on it. If this is **below 3**, the face has degenerated to
   a sliver (a 2-gon or 1-gon) and **is not rebuilt** — it is simply dropped
   (its delete mark stands, and no replacement face is made). This is how a
   triangle two of whose corners merge together, or a quad three of whose
   corners merge, vanishes entirely.
3. If the count is 3 or more, build the **replacement corner list** by walking
   the original face's loop cycle and, for each loop, taking the substituted
   vert and the survivor edge that leads to the *next* substituted vert
   (§5.1), skipping any step where the two consecutive substituted verts are
   equal (a collapsed edge contributes no corner). The result is an ordered
   ring of distinct verts and the survivor edges between them.

### 5.3 Building (or adopting) the replacement face

From the rebuilt corner ring:

- **If a face with exactly that corner ring already exists**, the weld would
  have produced a duplicate. The pre-existing face is kept and **no new face is
  created** — the rebuilt ring is discarded. This is the duplicate-face contract
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5): two faces
  with the same corner cycle never coexist. The old (marked-for-delete) face
  dies; the survivor is the pre-existing duplicate, whose flags absorb the old
  face's.
- **If the corner ring would re-use a vert twice** (the rebuild walk lands on a
  vert already placed in the ring — a self-touch the §4 pre-split was meant to
  prevent but that a pathological many-to-one map can still reach), the rebuild
  **bails**: no face is created and the old face just dies. This is the
  conservative guard against emitting an invalid self-touching face.
- **Otherwise** create a fresh face from the rebuilt ring, copy the original
  face's per-face customdata onto it, and copy each *surviving* corner's
  per-loop customdata from the matching original loop. The freshly created face
  takes the original's place: the implementation swaps the new face's data into
  the old face's slot so callers holding the old face handle still see the
  rebuilt face, then frees the now-redundant temporary. (This in-place swap is
  an optimisation that preserves the original face's identity/handle; a parity
  implementation may instead create-then-delete, which is observably equivalent
  under isomorphism — see §10.)

### 5.4 Customdata on survivors

- **Per-vert:** the surviving target keeps its own vertex customdata; sources'
  vertex customdata is discarded (§3). Centroid affects position only.
- **Per-edge:** a *created* survivor edge is seeded from the old edge it
  replaces (the first old edge that maps to that survivor); a *reused* survivor
  edge keeps its own customdata. Header flags (select/hide) are merged from
  every old edge that folds onto it.
- **Per-face:** a created replacement face is seeded from the original face's
  per-face customdata.
- **Per-loop:** each surviving corner of a rebuilt face copies its per-loop
  customdata from the original loop at the same corner. Corners that vanished
  (collapsed edges) contribute nothing.

The canonical-form comparison ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md))
treats per-element customdata as an observable axis only when the test captures
those layers; the *topology* outcome (which verts/edges/faces survive and their
incidence) is the primary contract and is always observable.

---

## 6. Phase D — delete the marked geometry

After the edge and face passes have flagged every collapsed edge, every old
rewritten edge, every source vert, and every original face that was rebuilt or
dropped, a single **delete-tagged** sweep
([`DELETE.md`](DELETE.md) §8) removes everything carrying the delete-bit, in the
correct face→edge→vert order so no dangling references are left. The survivor
edges and faces created/adopted in §5 are *not* flagged and remain.

This is why the operator marks-then-sweeps rather than deleting inline: the
edge and face passes need to read the *original* (pre-deletion) topology to
build the substituted rings, so deletion is deferred to the very end, the same
deferral discipline dissolve-verts uses (§6 there) and connect-verts uses for
duplicate faces ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.3).

---

## 7. Edge cases

Cases worth calling out because they are easy to get wrong:

- **Empty map.** No vert is a key, so nothing is marked, no pass does anything,
  nothing is deleted. The mesh is unchanged.

- **A target is also a source (chained map `a → b`, `b → c`).** The operator
  does **not** chase chains transitively. Each key is substituted by its
  *direct* value once. So with `a → b` and `b → c`, edges/faces touching `a`
  are rewritten to `b` (not `c`), even though `b` is itself being removed onto
  `c`. The result depends on mesh-walk order and is generally **not** what the
  caller wants — callers (remove-doubles, find-doubles) are responsible for
  pre-flattening their maps so that every value is a *final* survivor not itself
  a key. This is a "garbage in, garbage out" contract, not a guarded error.

- **Both endpoints of an edge welded together** (`{v1, v2}` with `v1 → v2`, or
  both `v1 → t` and `v2 → t`). The edge collapses to zero length: §5.1 marks it
  collapse-and-delete, it contributes no corner to any rebuilt face, and it is
  removed in §6. Any face that used that edge loses one corner; if that drops
  the face below 3 corners it is reaped (§5.2). This is exactly the **edge
  collapse** primitive expressed as a one-entry weld, which is why the
  high-level collapse operator delegates here.

- **A triangle two of whose corners merge.** Substituted corner count is `3 − 1
  = 2`, below the minimum, so the triangle is dropped entirely (§5.2). Its third
  edge survives only if some *other* face or the edge pass keeps it; otherwise
  the triangle vanishes leaving a single edge or nothing, mirroring
  dissolve-verts' triangle-corner reaping
  ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6).

- **Many sources onto one target (pointmerge-style).** All sources in the
  cluster map to the same survivor; with `use_centroid` the survivor moves to
  the cluster centroid, otherwise it stays put. Every face spanning several of
  the merged verts collapses its inter-source edges and rebuilds; faces entirely
  inside the cluster (all corners merge to the one survivor) degenerate and
  drop.

- **Non-adjacent self-merge inside one face.** Handled by the §4 pre-split: the
  face is chorded before the weld so it never becomes self-touching. A
  *pathological* map that still drives a rebuilt ring to re-use a vert is caught
  by the §5.3 bail guard.

- **Duplicate face after weld.** Two faces whose rebuilt corner rings coincide
  (e.g. welding the two quads of a shared-edge pair so they both become the same
  triangle) → §5.3 keeps the pre-existing one and drops the rebuilt duplicate,
  honouring the no-coincident-faces invariant.

- **Wire edge whose endpoint is welded.** A face-less wire edge `{a, v_src}`
  with `v_src → v_tar` is re-pointed to `{a, v_tar}` by the edge pass (§5.1) like
  any other edge — reused if `{a, v_tar}` already exists, else created — and the
  old wire edge is deleted. A wire edge *between* a source and its own target
  collapses and is removed.

- **Non-manifold fan / spine at a welded vert.** The edge and face passes
  operate per-element and make no manifold assumption: a radial-≥3 edge whose
  endpoint is welded is re-pointed once (its radial faces are each rebuilt
  independently in the face pass). Welding the apex of a non-manifold fan
  rewrites every incident face; any that degenerate drop, the rest keep the
  target as a corner. There is no special non-manifold rejection — weld-verts is
  defined purely by the substitute-rewrite-reap contract.

- **Source vert with no incident geometry (isolated).** Marked for deletion in
  §3, touched by no edge or face pass, removed in §6. The target is unaffected
  except for the header-flag merge (and the centroid shift if enabled).

- **`use_centroid` with a single source per target.** The centroid of a target
  and one source is their midpoint, so the survivor moves halfway. With
  `use_centroid` off, the survivor stays at its own position. This is the only
  parameter that changes vertex *positions*; it never changes which elements
  survive.

---

## 8. Implementation pseudocode

```rust
fn weld_verts(mesh: &mut Mesh, params: WeldVertsParams) {
    let map = &params.targetmap; // v_src -> v_tar

    // §3 — Phase A: mark sources, merge flags, resolve centroid positions.
    let mut clusters: Map<VertRef, Vec<VertRef>> = Map::new();
    for v in verts_of_mesh(mesh) {
        let Some(v_tar) = map.get(v) else { continue }; // not a source
        mark_delete(mesh, v);
        merge_header_flags_onto(mesh, v_tar, v); // except HIDDEN
        if params.use_centroid && v_tar != v {
            clusters.entry(v_tar).push(v);
        }
    }
    if params.use_centroid {
        for (v_tar, sources) in &clusters {
            let mut sum = position(mesh, v_tar);
            for &s in sources { sum += position(mesh, s); }
            set_position(mesh, v_tar, sum / (sources.len() + 1) as f32);
        }
    }

    // §4 — Phase B: pre-split faces with a non-adjacent self-merge.
    for f in faces_of_mesh(mesh) {
        split_self_merging_face(mesh, f, map); // recursive over sub-faces
    }

    // §5.1 — Phase C edge pass.
    for e in edges_of_mesh(mesh) {
        let [v1, v2] = endpoints(mesh, e);
        let v1p = map.get(v1).unwrap_or(v1);
        let v2p = map.get(v2).unwrap_or(v2);
        if v1p == v1 && v2p == v2 {
            continue; // neither endpoint mapped
        }
        if v1p == v2p {
            mark_collapse(mesh, e);
            mark_delete(mesh, e);
        } else {
            let survivor = edge_between(mesh, v1p, v2p)
                .unwrap_or_else(|| create_edge(mesh, v1p, v2p, /*from*/ e));
            merge_header_flags_onto(mesh, survivor, e); // except HIDDEN
            mark_delete(mesh, e);
        }
    }

    // §5.2/§5.3 — Phase C face pass.
    for f in faces_of_mesh(mesh) {
        let touches_source = corners_of(mesh, f).any(|l| map.contains(vert(l)));
        if !touches_source { continue; }
        mark_delete(mesh, f);
        let collapsed = count_collapse_edges(mesh, f);
        if face_len(mesh, f) - collapsed < 3 {
            continue; // degenerate — dropped, not rebuilt
        }
        let ring = rebuild_substituted_ring(mesh, f, map); // skips collapsed edges
        if let Some(existing) = face_exists(mesh, &ring.verts) {
            merge_header_flags_onto(mesh, existing, f); // adopt the duplicate
            continue;
        }
        if ring.has_repeated_vert() {
            continue; // §5.3 self-touch bail
        }
        let f_new = create_face(mesh, &ring.verts, &ring.edges, /*cd from*/ f);
        copy_surviving_loop_cd(mesh, f, f_new, &ring);
        take_place_of(mesh, f, f_new); // in-place swap (or create-then-delete)
    }

    // §6 — Phase D: one delete-tagged sweep, face -> edge -> vert order.
    delete_tagged(mesh);
}
```

The Euler/primitive inventory:

- **Face-split (SFME)** — the §4 pre-split, one call per non-adjacent
  self-merge chord.
- **Edge create / edge lookup** — the §5.1 edge re-pointing.
- **Face create / face lookup** — the §5.3 rebuild / duplicate adoption.
- **Delete-tagged** — the single §6 cleanup sweep.

Weld-verts adds no new Euler operator of its own; it is a *composition*. Its
contribution is the substitute-rewrite-reap discipline and the precise rules for
collapsed edges, degenerate faces, and duplicate faces.

---

## 9. Complexity

Let `V`, `E`, `F` be the mesh element counts and `C` the total face-corner
count. The operator is a fixed number of mesh-wide passes:

- Phase A (§3): O(`V`) to mark + the centroid cluster build, plus O(cluster
  sizes) = O(map size) for the averaging.
- Phase B (§4): O(`C`) to scan corners, plus one SFME per pre-split (rare —
  only non-adjacent self-merges).
- Phase C edge pass (§5.1): O(`E`), each edge doing one O(1) map lookup and one
  O(valence) edge-existence query for the re-point.
- Phase C face pass (§5.2/§5.3): O(`C`) to rebuild rings, plus one
  face-existence query per rebuilt face (O(corner count)).
- Phase D (§6): O(`V + E + F`) for the tagged sweep.

Total: **O(`V + E + C`)** with a small number of SFME calls proportional to the
number of self-merging faces. There is no per-vert neighbourhood walk and no
region BFS — the cost is linear in the mesh, which is what lets remove-doubles
weld a large dedup map in one pass.

---

## 10. Equivalence and testing

Two weld-verts implementations are compatible if, for every `(targetmap,
use_centroid)` and input mesh, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Survivor element identity / handle reuse.** §5.3 swaps a rebuilt face into
  the original's slot to preserve the handle; an implementation that instead
  creates-then-deletes produces an isomorphic mesh with different internal
  indices. The canonical comparison ignores indices, so this is not observable.

- **Created-edge / created-face customdata seeding** (§5.4). When a survivor
  edge or face is *created* (not adopted from a pre-existing duplicate), its
  per-element customdata is seeded from the old element it replaces; pinning
  this requires per-edge / per-face / per-loop customdata on the source mesh and
  matching the §5.4 source rule. The *topology* outcome is customdata-independent
  and is the primary axis.

- **Centroid float tolerance.** With `use_centroid`, the survivor position is an
  average; two implementations agree within the position-quantisation epsilon of
  the canonical comparison.

Strong A/B cases to cover (building on
`bmesh-compat-tests/src/fixtures.rs`):

- **Two-quad strip, weld one shared-edge endpoint onto the other.** The shared
  edge collapses; the two quads each lose a corner. The canonical "edge
  collapse via weld" case — pins §5.1 collapse + §5.2 corner-drop. Use
  `two_quads_shared_edge` welding vert 1 → vert 2 (or 2 → 1).

- **Single quad, weld two opposite corners together.** A `quad` with `0 → 2`
  (non-adjacent self-merge) chords along 0–2, which splits the quad into
  triangles `(0,1,2)` and `(0,2,3)`. Welding 0 onto 2 collapses the shared 0–2
  chord in **both** sub-triangles, so each drops to 2 distinct corners and is
  reaped by §5.2 — **the whole face disappears**, leaving only the re-pointed
  perimeter edges (`{1,2}`, `{2,3}` re-pointed, and the original `{0,1}`/`{0,3}`
  re-pointed onto vert 2). This case is *not* a clean pre-split regression pin:
  it reaches the same end state (face gone) whether or not §4 runs, because
  without the pre-split §5.3's self-touch bail also drops the face. Use the
  pentagon case below to pin the pre-split distinctly.

- **Pentagon, weld two non-adjacent corners together (pre-split pin).** A
  `pentagon` with `0 → 3` (non-adjacent self-merge, §4.2's worked example). The
  chord 0–3 splits the pentagon into a triangle `(3,4,0)` and a quad
  `(0,1,2,3)`. After the weld the triangle reaps (2 distinct corners) but the
  quad rebuilds to the **surviving triangle `(1,2,3)`** (3 distinct corners).
  This is the case that actually distinguishes the §4 pre-split: *with* §4 a
  triangle survives, *without* §4 the whole pentagon hits §5.3's self-touch bail
  and drops, leaving no sub-face. The surviving triangle is the regression pin.

- **Single triangle, weld two corners together.** A `tri` with `0 → 1`: the
  triangle drops below 3 corners and vanishes (§5.2 reap), leaving a single
  edge between the surviving verts. Pins the degenerate-face drop.

- **Pointmerge-style: three coincident-target verts.** Several sources mapping
  to one target with and without `use_centroid` — pins the cluster centroid
  (§3.3) and the many-to-one rebuild.

- **Bowtie, weld the two outer corners of one wing.** A non-manifold input
  (`bowtie`) welding two verts that share no edge — pins the
  "arbitrary, possibly-disconnected map entry" path: no face self-merges, the
  two verts just fuse and any edge between them (none, here) is irrelevant.

- **Duplicate-face outcome.** Welding so two faces' rebuilt rings coincide —
  pins §5.3 duplicate adoption (the pre-existing face is kept, the rebuilt
  duplicate dropped).

- **`use_centroid` true vs false contrast.** Same fixture and map, toggling
  `use_centroid`: the survivor position differs (midpoint vs target-position)
  while the topology is identical. The contrast pin makes the centroid row
  meaningful.

The shared-edge collapse case and the pentagon self-merge case together
exercise the two structural axes unique to weld-verts: the edge-collapse path
(shared with the high-level collapse operator) and the self-pinch pre-split path
(shared with nothing else).

---

## 11. Relationship to neighbouring operators

- **find-doubles / remove-doubles** are the *map builders* in front of
  weld-verts. find-doubles scans for verts within a distance threshold and
  emits a `targetmap` (each duplicate → a chosen survivor) **without** merging;
  remove-doubles is find-doubles immediately followed by a weld-verts on that
  map. Both rely on weld-verts for the actual surgery, so the contract here is
  what they inherit.

- **pointmerge** maps every selected vert to one shared target (often the
  selection centroid) and welds — a special case of the many-to-one cluster.

- **collapse** (the edge-collapse operator) welds an edge's two endpoints
  together — a one-entry weld whose edge collapses per §5.1. It is the smallest
  possible weld.

- **mirror / symmetrize** build a reflected copy of one side, then weld the
  reflected verts onto their originals at the symmetry plane (within a merge
  distance), reusing weld-verts to stitch the seam.

- **dissolve-verts** ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)) is a *different*
  removal: it merges the fan *around* a vert into one face and removes the vert,
  whereas weld-verts moves a vert *onto another vert*. Dissolve preserves the
  silhouette and re-stitches; weld fuses two distinct verts into one. They share
  the deferred-delete discipline and the degenerate-face reaping invariant but
  not the surgery.
