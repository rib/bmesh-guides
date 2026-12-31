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
what happens when a vert is *both* a key and a value (a chained map). The
operator does **not** resolve chains by a transitive map lookup; each lookup is
direct-once. (One pass — the edge rewrite — nonetheless *iterates* its own
one-step rule and so flattens chains for the edges that survive, while the face
rebuild does not; §5.1.1 and §7 spell out the resulting split.) Each key maps to
exactly one value (the map is single-valued on keys); many keys may share one
value (many sources welding onto one survivor — the centroid-cluster case).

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

As each source is marked, merge its header flags into its target's. The weld uses the
same merge for edges (§5.1) and for a face that doubles another (§5.3):

| Flag | On the element that stays |
|---|---|
| hidden | set only if both had it |
| sharp (edge) | set only if both had it |
| seam (edge) | set if either had it |
| smooth (face) | set if either had it |
| selected | set if either had it |
| selected in the UV editor (face) | set if either had it |
| tag | set if either had it |

So a visible vertex welded onto a hidden one leaves the target visible. The merge does not
depend on which of the two stays. With several sources on one target, merge them one at a
time: the target ends up hidden only if it and every source were.

BMesh stores sharp as a cleared smooth flag, which is why sharp is lost where smooth is
gained.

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

For each face, walk its loop cycle from its first corner. For a corner `l` whose
vert is a source, look up its target `v_tar`, and find the first loop `l_tar` at
`v_tar` on the same face, counting from the face's first corner. If there is one,
and it is **neither `l` itself nor an immediate neighbour of `l`** on the face, then
welding `l`'s vert onto `v_tar` would make the face touch `v_tar` twice across a
non-trivial span. That is the pinch.

If the test fails at `l`, go on to the next corner. The next pinch can be at another
visit to the same source, or at another source. Only the first visit to the target is
tested, so a corner beside it is passed over even if a later visit to the target is
further away. Two sources that share a target are not a pinch unless the target itself
is on the face.

A vertex mapped to itself needs its own test. At a second visit to `v`, the target `v` has
its first visit elsewhere on the face, so the rule above asks for a split with `v` at both
ends. Pass that corner over and go on to the next one (§7).

| Face | Map | Split |
|---|---|---|
| `[0, 1, 2, 3, 1, 4, 5]` | 1 → 0 | The first 1 is beside 0. The second 1 to 0. |
| `[0, 1, 2, 0, 3, 4, 5, 6]` | 1 → 0, 4 → 0 | 1 is beside the first 0, and the second 0 is not tried. 4 to the first 0. |
| `[0, 1, 2, 3, 1, 4, 7, 0, 5, 6]` | 1 → 0 | The second 1 to the first 0, not to the second. |

The adjacency exclusion matters: if `l_tar` is immediately next to `l` around
the face, the merge just shortens one edge to nothing (handled cleanly by the
edge/face passes below), so no pre-split is needed. Only a *non-adjacent*
self-merge needs the chord.

### 4.2 The split

When a pinch is found, split the face along the chord from `l` to `l_tar` using
the face-split primitive (SFME,
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). Pass these two
loops, not their vertices. The face keeps the corners from `l` up to `l_tar`, and
the new face gets the rest. The chord is always a new edge, even if an edge already
joins the two vertices. This divides
the face into two sub-faces, one on each side of the chord. The merge of `l`'s
vert onto `v_tar` now happens along the new chord's shared corner rather than
across the interior of one face.

A single face may need **several** such splits (it may have multiple
independent corner-pairs being merged together). After cutting one chord, repeat
§4.1 on the original face, now shorter, and finish it before repeating it on the new
face. Each walk starts at that face's own first corner
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3, "First loops"),
and stops when no corner passes the test. The order decides where the new faces are
stored. On `[0, 1, 2, 3, 1, 4, 5, 1, 6, 7]` with 1 → 0, the first chord leaves
`[7, 0, 1, 4, 5, 1, 6]` and `[0, 1, 2, 3, 1]`, each written from its first corner, and
the second splits the former. If no face slot is free before the weld, it ends with
`[7, 0, 6]`, `[0, 2, 3]` and `[0, 4, 5]`, in storage order. Each new face keeps the slot
that its split gives it (§6.1).

A face can still visit its target twice after this, because a corner beside the first
visit is passed over. What happens to it depends on the ring that the rebuild makes, with
collapsed sides left out. The face is dropped if that ring still repeats a vertex (§5.3) or
has fewer than three corners (§5.2). Otherwise it is rebuilt. With 1 → 0,
`[0, 1, 0, 3, 4]` is not split, both sides at 1 collapse, and `[0, 3, 4]` is left.

Each cut is one SFME call; the chord edges it creates are ordinary interior edges
that the later edge pass will treat like any other.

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
  (the existing edge is the survivor); otherwise **create** a fresh `{v1', v2'}`
  edge with the old edge's customdata and every header flag but selection.
  Either way the *old* edge `{v1, v2}` is marked for deletion — its role is taken
  over by the survivor edge. Then, in both cases, merge the old edge's header
  flags into the survivor's (§3.2).

So after this pass, for every edge that touched a source there is a
corresponding survivor edge between the substituted endpoints (unless it
collapsed), and the old edge is flagged to die.

#### 5.1.1 The pass re-visits edges it creates — iterative re-pointing

The substitution above is **direct-once**: an endpoint is replaced by its
*immediate* map value, never chased transitively through a chain of map
entries. But the edge pass is a **mesh-wide walk over the live edge set**, and a
fresh `{v1', v2'}` edge created mid-walk is appended to that set, so the same
walk **re-visits it before finishing**. When it does, the newly created edge is
substituted by the exact same rule as any other edge. This matters only when the
re-pointed endpoint is *itself* a source (a chained map, §7): the second visit
re-points the created edge again.

Concretely, with a chained map `{a → b, b → c}` and a survivor edge `{x, a}`
(where `x` is not a source):

1. First visit re-points `{x, a} → {x, b}` (created or reused), and marks the
   original `{x, a}` for deletion.
2. The walk re-visits the just-created `{x, b}`. Now endpoint `b` *is* a source
   (its map entry is `b → c`), so the rule fires again: `{x, b} → {x, c}`
   (created or reused), and `{x, b}` is in turn marked for deletion.
3. `{x, c}` is re-visited; `c` is not a source, so it is left untouched and
   survives.

The net effect is that a *surviving* edge does get carried all the way to the
**end of the chain** (`c`), not by a transitive map lookup but by **iterating
the one-step rule over each edge the pass keeps minting**. Each intermediate
edge along the way (`{x, b}` here) is delete-marked and dies in §6. This is the
one place the operator's behaviour is *not* a pure direct-once substitution of
the static map, and it is specific to the edge pass: the face rebuild (§5.2)
does **not** re-iterate this way (see §5.2's note on the intermediate edge), so
edges and faces can reach different endpoints under a chained map. §7 traces the
full divergence.

Note the asymmetry this exposes between the edge pass and the *positional* /
*per-corner* substitution used elsewhere: §3's centroid clustering and §5.2's
ring rebuild both read the static map exactly once per element and never
re-iterate, so they realise the literal direct-once map. Only the edge pass,
by re-walking its own output, effectively flattens chains **for the edges that
survive**.

For a **non-chained** (well-formed) map this subsection changes nothing: every
re-pointed edge's new endpoints are map *values*, which in well-formed input are
never themselves keys, so the re-visit finds no source endpoint and the rule
never fires a second time. The iterative re-pointing is dormant unless the map
is chained — see §7's confirmation that the ordinary rows are unaffected.

### 5.2 The face pass

Walk every face `f`. First scan its corners: does any corner's vert map (is a
source)? Does any of its edges carry the collapse-bit from §5.1? If no corner is
a source, the face is untouched. Otherwise the face must be **rebuilt** around
the substituted verts, dropping the collapsed edges:

1. Mark the original face for deletion. A rebuild in §5.3 takes the mark off again.
2. Compute the face's *substituted corner count*: `f.len` minus the number of
   collapse-bit edges on it. If this is **below 3**, the face has degenerated to
   a sliver (a 2-gon or 1-gon) and **is not rebuilt** — it is simply dropped
   (its delete mark stands, and it gets no new corners). This is how a
   triangle two of whose corners merge together, or a quad three of whose
   corners merge, vanishes entirely.
3. If the count is 3 or more, build the **replacement corner list** by walking
   the original face's loop cycle and, for each loop, taking the substituted
   vert and the survivor edge that leads to the *next* substituted vert
   (§5.1), skipping any step where the two consecutive substituted verts are
   equal (a collapsed edge contributes no corner). The result is an ordered
   ring of distinct verts and the survivor edges between them.

   The substitution here is **strictly direct-once and is not re-iterated** —
   unlike §5.1's edge walk, the ring rebuild reads each corner's map value
   exactly once. So under a chained map `{a → b, b → c}`, a corner on source
   `a` becomes `b` (its *direct* value), **not** `c`, even though `b` is itself
   a source that will be deleted in §6. The ring therefore can still contain a
   delete-marked intermediate vert.

   A side with neither end mapped keeps the edge it is on. If a second edge joins the
   same two vertices, a lookup could return that one and move the face onto it.

   For a side with a mapped end, look up the edge between the two substituted vertices in
   the live mesh. Pass the vertex of the side's own corner first and that of the next
   corner second. When several edges join the two vertices, the order can decide which one
   comes back ([`../BMESH_API.md`](../BMESH_API.md) §6). Two faces that run along the same
   pair of vertices in opposite directions can then land on different edges. Because §5.1 deferred all deletions, the
   collapsed/intermediate edges are still present at rebuild time, so the
   rebuild will happily pick up a **delete-marked** edge (e.g. the original
   `{a, b}` edge, or an intermediate `{x, b}` edge §5.1 already superseded with
   `{x, c}`) to span a ring step. That is intentional: the rebuilt face is only
   provisional. If any edge or vert it leans on is delete-marked, §6's cascading
   sweep reaps the rebuilt face along with that element. This is exactly why a
   chained map drives the rebuilt face to **die** while the edge pass's
   surviving re-pointed edges live on (§7).

### 5.3 Rebuilding the face

From the rebuilt corner ring:

- **If a face with that corner ring already exists**, in either winding, the old face is
  its double. The ring is discarded, the old face keeps its delete mark, and its flags are
  merged into the existing face's (§3.2). If the existing face was itself rebuilt earlier in
  this pass, it has already lost its selection (table below), so it ends up selected only if
  the old face is. This is the duplicate-face contract
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5).

  The lookup covers every face still in the mesh, whether or not it is marked for
  deletion. That includes the face being rebuilt. A face whose ring comes out as its own,
  because a vertex is mapped to itself or the map permutes the corners, is its own double:
  it keeps the mark and goes in the sweep's face pass (§6.1).
- **If the corner ring would re-use a vert twice** (the rebuild walk lands on a
  vert already placed in the ring — a self-touch the §4 pre-split was meant to
  prevent but that a pathological many-to-one map can still reach), the rebuild
  **bails**: no face is created and the old face just dies. This is the
  conservative guard against emitting an invalid self-touching face.
- **Otherwise** the face itself takes the new ring and loses its delete mark. It keeps its
  handle, its storage slot, its per-face customdata and its material slot. Its first corner is the first one in
  the ring, so it comes from the first corner of the old cycle that contributes one. Each
  new corner copies the per-loop customdata of the old corner it comes from.

  Attach the new corners to their edges, in ring order, before detaching the old ones, and
  detach the old ones before going on to the next face. A new corner goes in after the
  edge's radial entry and becomes the entry
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5). If the old corner is
  the entry and is detached first, the new one goes in one place further round.

  One way to do this is to build the ring as a temporary face, exchange the corner cycles
  of the two faces, and delete the temporary face with the old corners. Triangulation can
  use the same exchange to keep its source face
  ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §9.5).
  Creating a new face and deleting the original in §6 gives the same topology but not the
  same result: the face moves to another slot, later walks over the faces meet it at another
  time, and a caller's handle to it is dead.

  The rebuilt face's other state:

  | State | After the rebuild |
  |---|---|
  | smooth, hidden, tag | as before |
  | selected, and selected in the UV editor | cleared |
  | UV vertex and UV edge selection of its corners | cleared, although the corners copy their per-loop customdata |
  | stored normal | as before, not computed from the new ring |
  | tool flags, of this operator and of every operator it runs inside | cleared |

  The outermost operator recomputes every normal when it returns
  ([`../BMESH.md`](../BMESH.md) §11.3) and flushes the selection (§6 there). In vertex or
  edge mode the flush can select the face again. In face mode the face stays deselected.

#### 5.3.1 Marks of the calling operator

An operator that runs a weld may have marked elements with tool flags
([`../BMESH.md`](../BMESH.md) §7), and may collect its output from the marks afterwards.
The weld leaves the caller's marks like this:

| Element | Caller's mark after the weld |
|---|---|
| a vertex that stays, targets included | unchanged |
| an edge that stays, including one that replaced edges are merged into | unchanged |
| an edge made in §5.1 | none, even if the edge it replaces had one |
| a face that is not rebuilt, including one that others became doubles of | unchanged |
| a rebuilt face | none |
| a new half of a split (§4.2) | none |

No mark moves from a deleted element to the one that takes its place. So a list built from
marks set before the weld leaves out every face that had a source among its corners, and
every edge that had one as an end. The rebuilt faces are still in the mesh, under the same
handles. An implementation that keeps a list of handles, and drops the dead ones after the
weld, would wrongly keep them.
[`MIRROR.md`](MIRROR.md) §1 and [`SYMMETRIZE.md`](SYMMETRIZE.md) §1 collect `geom.out` this
way. [`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md) §6 reads its input marks after a
weld.

### 5.4 Customdata on survivors

- **Per-vert:** the surviving target keeps its own vertex customdata; sources'
  vertex customdata is discarded (§3). Centroid affects position only.
- **Per-edge:** a *created* survivor edge is seeded from the old edge it
  replaces (the first old edge that maps to that survivor); a *reused* survivor
  edge keeps its own customdata. The header flags of every old edge that folds
  onto it are merged into its own (§3.2). That includes the edge a created one
  replaces: creation copies every flag but selection, and the merge adds the
  selection. So if no other edge folds onto it, a created edge ends with exactly
  the old edge's flags.
- **Per-face:** a rebuilt face keeps its own per-face customdata.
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
rewritten edge, every source vert, and every face that was dropped or became a
double, a single **delete-tagged** sweep
([`DELETE.md`](DELETE.md) §8, the *tagged-only* context) removes everything
carrying the delete-bit. The sweep does not expand the tagged set — it never
cascades *downward* to drag in sub-elements a survivor still needs — but each
individual removal is a kernel element-kill that cascades **upward** through the
incidence it bounds ([`DELETE.md`](DELETE.md) §3): killing a tagged vert first
kills every edge still incident on it, and killing an edge first kills every
face still incident on it. So the *reach* of the sweep is the upward closure of
"incident on a tagged vert/edge," not merely the set of tagged elements
themselves.

For well-formed input this distinction is invisible, because nothing a survivor
references is ever tagged: a survivor edge or face is built (§5.1, §5.3) only
out of *substituted* verts, and in well-formed input every substituted vert is a
map **value** — a target, never a key, hence never delete-marked. The cascade
therefore touches only the doomed old elements and stops at the survivors. The
cascade *does* bite in exactly one situation: a chained map (§7), where a map
value is itself a key and so stays delete-marked through the whole run.

Under a chained map the cascade splits the chained edges and the chained faces
into **different** fates, and getting that split right is the subtle part of the
contract:

- **A face the §5.2 rebuild stitched onto a still-marked intermediate vert (or
  onto a delete-marked intermediate edge) is reaped.** The rebuild does only
  direct-once substitution (§5.2), so its ring can still name an intermediate
  source vert, and it can lean on a still-tagged intermediate edge that §5.1
  superseded. The sweep kills that vert/edge and the cascade drags the rebuilt
  face down with it. This is why the chained-map face count collapses to zero in
  §7.

- **A survivor edge that §5.1's iterative re-pointing (§5.1.1) carried to the
  *end* of the chain is *not* reaped.** Its endpoints are the chain's terminal
  value (`c` in `{a → b, b → c}`) plus some non-source vert — neither of which is
  delete-marked — so no tagged vert is incident on it and the cascade never
  reaches it. The *intermediate* edge it superseded (`{x, b}`) is itself
  delete-marked and dies, but its terminal replacement (`{x, c}`) lives.

The decisive question — "what happens to a re-pointed survivor edge whose
endpoint is itself a delete-marked source?" — is therefore answered **in §5.1's
edge pass, not in §6's sweep**: such an edge is re-pointed *again* onto that
source's own target the moment the pass re-visits it (§5.1.1), so by the time §6
runs the surviving edge already lands on a non-marked terminal vert and escapes
the cascade. It is *not* the case that the cascade silently keeps an edge on a
deleted vert, nor that the edge is reaped: the edge is spliced forward in §5.1
and survives at the chain's end. The naïve reading — re-point once, then let the
sweep reap the edge that lands on a doomed vert — undercounts surviving edges;
§5.1.1 is what corrects it.

The survivor edges and faces created/adopted in §5 are not *directly* tagged and
survive **unless** the cascade reaches them through a still-tagged vert or a
still-tagged edge, as just described.

This is why the operator marks-then-sweeps rather than deleting inline: the
edge and face passes need to read the *original* (pre-deletion) topology to
build the substituted rings, so deletion is deferred to the very end, the same
deferral discipline dissolve-verts uses (§6 there) and connect-verts uses for
duplicate faces ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.3).

### 6.1 Storage slots

These rules use the slot order of [`../BMESH.md`](../BMESH.md) §3, *Storage order*: a new
element takes the slot freed last, or a new slot at the end when none is free.

**Survivors.** No element that survives changes its slot.

| Element | Slot after the weld |
|---|---|
| a face with no source, or one that others became doubles of | its own |
| a rebuilt face | its own, however many faces are rebuilt |
| the half of a split that keeps the face (§4.2) | the face's |
| the new half of a split | the one it took at the split |
| an edge made in §5.1 | the one it took when it was made |

New halves and new edges are made before the weld frees any slot. They use up slots that
were free before it, newest first, and then go to the end.

**Rebuilds.** A rebuild leaves the free face slots as they were. An implementation that uses
a temporary face must free its slot before going on to the next face.

**The sweep.** It takes the faces first, then the edges, then the vertices. Each pass goes
through its kind in storage order and deletes the marked elements:

1. Faces that were dropped or became doubles, of themselves too (§5.3).
2. Collapsed and replaced edges. Deleting an edge first deletes the faces still on it, in
   radial order from the entry. Only a map with a key among its values leaves any (§7).
3. Sources. Deleting a vertex first deletes the edges still on it, in disk order from the
   anchor, again only with such a map.

The slot freed last is the first one used again. Without such a map, the next face made
after the weld therefore takes the slot of the last face in storage order that was dropped
or became a double, and the ones after it the slots of the earlier such faces, going
backwards. Then come the slots that were free before the weld and that no split has taken.
Edges and vertices follow the same pattern.

For example, take a square of 2 × 2 cells over vertices 0 to 8, in rows of three, with each
cell cut into two triangles. No slot is free. Weld 4 onto 3:

| Slot | Before | After the weld | After four more faces |
|---|---|---|---|
| 0 | `[0, 1, 4]` | `[0, 1, 3]` | |
| 1 | `[0, 4, 3]` | free | second new face |
| 2 | `[1, 2, 5]` | `[1, 2, 5]` | |
| 3 | `[1, 5, 4]` | `[1, 5, 3]` | |
| 4 | `[3, 4, 7]` | free | first new face |
| 5 | `[3, 7, 6]` | `[3, 7, 6]` | |
| 6 | `[4, 5, 8]` | `[3, 5, 8]` | |
| 7 | `[4, 8, 7]` | `[3, 8, 7]` | |
| 8 | | | third new face |
| 9 | | | fourth new face |

For a chained map, take a 3 × 3 grid of quads over vertices 0 to 15, in rows of four. Each
face starts at its lowest corner and goes on to the vertex after it. No slot is free. The
faces were added in slot order, and each one made its missing edges in this order: first
the closing edge, from its last corner to its first, then the others from the first corner
on. Under `{5 → 6, 6 → 7}`, faces 0, 1, 3 and 4 are rebuilt on vertex 6, and the edge pass
of the sweep deletes them in the order 4, 1, 0, 3. The next four faces take slots 3, 0, 1
and 4. Another edge order can give another face order.

---

## 7. Edge cases

Cases worth calling out because they are easy to get wrong:

- **Empty map.** No vert is a key, so nothing is marked, no pass does anything,
  nothing is deleted. The mesh is unchanged.

- **A target is also a source (chained map `a → b`, `b → c`).** The operator
  does **not** chase chains transitively *through the static map*. Each map
  lookup substitutes a key by its *direct* value once. But the **edge pass
  iteratively re-points the edges it creates** (§5.1.1), so a surviving edge is
  carried forward step by step to the chain's terminal value, while the
  **face rebuild** does only a single direct-once substitution per corner
  (§5.2) and leans on the still-alive intermediate edges. The two passes
  therefore reach *different* endpoints, and the §6 cascade keeps the edges but
  reaps the faces. The whole outcome is still a fixed function of the static map
  and the mesh, so it is **deterministic**; it is simply generally **not** what
  the caller wanted, because the edge result has been chain-flattened while the
  face result has not. Callers (remove-doubles, find-doubles) are responsible
  for pre-flattening their maps so that every value is a *final* survivor not
  itself a key. This is a "garbage in, garbage out" contract, not a guarded
  error.

  Concretely, take the `pentagon` (corner ring `0-1-2-3-4`, ring edges
  `{0,1},{1,2},{2,3},{3,4},{4,0}`) under the chained map **`{0 → 1, 1 → 2}`** —
  vert `1` is both the value of `0`'s entry and the key of its own entry.
  Tracing the guide's own passes:

  - **§3** delete-marks `0` and `1`; `2,3,4` are untouched.
  - **§4** finds no pinch: `0`'s target `1` and `1`'s target `2` are each
    *adjacent* on the ring, so no chord is cut.
  - **§5.1** walks the live edge set:
    - `{0,1}`: both endpoints substitute (`0→1`, `1→2`) to differing verts
      `{1,2}` → reuse the existing `{1,2}` edge; `{0,1}` marked delete.
    - `{1,2}`: substitutes to `{2,2}` → collapse-marked and delete-marked.
    - `{2,3}`, `{3,4}`: neither endpoint a source → untouched.
    - `{4,0}`: `0` substitutes to `1`, giving `{4,1}` (differs) → **create
      `{4,1}`**; original `{4,0}` marked delete.
    - **The pass now re-visits the freshly created `{4,1}` (§5.1.1).** Endpoint
      `1` *is* a source (`1 → 2`), so the rule fires again: `{4,1}` differs from
      `{4,2}` → **create `{4,2}`**; the intermediate `{4,1}` is marked delete.
    - The pass re-visits `{4,2}`: neither `4` nor `2` is a source → untouched,
      so `{4,2}` is a **terminal survivor**.
  - **§5.2** rebuilds the pentagon face: substituted corner count `5 − 1 = 4 ≥ 3`,
    so it rebuilds. Direct-once substitution gives the ring `(1,2,3,4)` (the
    collapsed `1→2` step contributes no corner). To span the ring step from
    corner `4` back to corner `1`, the rebuild's edge-existence query returns the
    still-alive (but delete-marked) intermediate `{4,1}` — *not* the terminal
    `{4,2}`, because the ring vert is `1`, not `2`. To span `1→2` it picks up the
    still-alive (collapse/delete-marked) `{1,2}` edge.
  - **§5.3** finds no duplicate and no repeated vert, so the face **becomes the
    4-gon `(1,2,3,4)`** spanning `{1,2}`, `{2,3}`, `{3,4}`, `{4,1}`. Note the
    ring still contains vert `1` (still delete-marked) and leans on edges `{1,2}`
    and `{4,1}` (both delete-marked) — nothing in §5.2/§5.3 strips those marks.
  - **§6**'s cascading sweep runs faces → edges → verts:
    - Tagged **edges** `{0,1}`, `{1,2}`, `{4,0}`, `{4,1}` are killed. Killing
      `{1,2}` (and `{4,1}`) cascades upward to the rebuilt 4-gon — which used
      them as boundary edges — **reaping the 4-gon**. **Final surviving face
      count F = 0.**
    - Tagged **verts** `0` and `1` are killed. By now no *surviving* edge is
      incident on either: the terminal `{4,2}` is on verts `4` and `2`, so the
      vert-kill cascade reaches nothing new.

  **Surviving edges: `{2,3}`, `{3,4}`, and `{4,2}` — three edges, including the
  chain-flattened `{4,2}`.** The re-pointed perimeter edge survived because
  §5.1.1 spliced it forward off the doomed intermediate vert `1` onto `1`'s own
  target `2`; the naïve "re-point once, then let the sweep reap `{4,1}` with
  vert `1`" reading would wrongly report only two edges. The three surviving
  verts are `{2,3,4}`.

  The *flattened* intent — merge `0` onto `1` and keep `1` as the survivor — is
  the single-entry map **`{0 → 1}`** (vert `1` is now a value only, never a key).
  Now the edge pass re-points `{0,1}` and `{4,0}` onto `1` and finds, when it
  re-visits the created `{4,1}`, that `1` is *not* a source — so no second
  re-point fires and `{4,1}` is a terminal survivor. The face rebuild produces
  the same `(1,2,3,4)` ring, but vert `1` and edge `{4,1}` are now **not**
  delete-marked, so §6 kills only vert `0` and its doomed old edges; the 4-gon
  **survives** (**F = 1**) and the surviving edges are the full ring
  `{1,2},{2,3},{3,4},{4,1}`. The sole difference between the two readings is
  whether the rebuilt ring's verts/edges are still delete-marked when §6 runs;
  the surviving-face count (1 vs 0) is the observable that discriminates them,
  and the surviving-edge sets differ in kind (a closed ring on `1` vs the open
  set `{2,3},{3,4},{4,2}` whose `{4,2}` betrays the chain-flatten).

- **A vertex mapped to itself (`v → v`).** `v` is a key, so §3.1 marks it for
  deletion, and being its own target does not save it. Every edge and face at
  `v` after the rewrite goes with it in §6, including those moved there from
  another source. Their other vertices stay, unless they are keys too. An entry
  like this is not the same as leaving `v` out of the map.

  The edge pass marks the edges at `v` as it does those at any source, although their ends
  do not change: looking up `{v, x}` returns that edge, or one parallel to it. The sweep
  therefore deletes them in its edge pass, in storage order. If they were left for the
  vertex pass, they would go in the disk order of each vertex, and new edges would take
  the slots in another order (§6.1). A face with no other source is its own double (§5.3).

  A face that visits `v` twice, on corners that are not neighbours, must not be split
  between them. BMesh does split it, which makes an edge from `v` to itself
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). It then usually
  does not return: with only 0 → 0, it hangs on `[0, 1, 2, 0, 3, 4]` alone or beside
  other faces. Where it did finish, the self-made edge and every face at `v` were gone,
  as this section says. Passing the corner over (§4.1) gives that result every time.

  Bridge-loops builds
  one when its two loops share a vertex that falls on the same rung
  ([`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §8.2).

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
        merge_header_flags_onto(mesh, v_tar, v); // §3.2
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
    //
    // This walks the *live* edge set, and edges created below are appended to
    // it, so the same walk re-visits them (§5.1.1). That re-visit is what
    // chain-flattens a surviving edge whose re-pointed endpoint is itself a
    // source: `{x, a}` -> `{x, b}` (created) -> re-visited -> `{x, c}`. An
    // implementation that snapshots the edge set up front and skips its own
    // freshly created edges will under-count surviving edges on chained maps.
    for e in edges_of_mesh_including_newly_created(mesh) {
        let [v1, v2] = endpoints(mesh, e);
        let v1p = map.get(v1).unwrap_or(v1);
        let v2p = map.get(v2).unwrap_or(v2);
        if !map.contains(v1) && !map.contains(v2) {
            continue; // neither end is a source; one mapped to itself is (§7)
        }
        if v1p == v2p {
            mark_collapse(mesh, e);
            mark_delete(mesh, e);
        } else {
            let survivor = edge_between(mesh, v1p, v2p)
                .unwrap_or_else(|| create_edge(mesh, v1p, v2p, /*from*/ e)); // not selected
            // Reused or created. A created edge lacks only `e`'s selection.
            merge_header_flags_onto(mesh, survivor, e);
            mark_delete(mesh, e); // a created intermediate edge gets re-pointed
                                  // again and is itself marked here on re-visit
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
        // Skips collapsed sides. A side with neither end mapped keeps its own edge.
        // Any other takes edge_between(this corner's vertex, the next corner's).
        let ring = rebuild_substituted_ring(mesh, f, map);
        // Either winding, marked faces and `f` itself included.
        if let Some(existing) = face_exists(mesh, &ring.verts) {
            merge_header_flags_onto(mesh, existing, f);
            continue; // `f` keeps its mark, also when `existing` is `f`
        }
        if ring.has_repeated_vert() {
            continue; // §5.3 self-touch bail
        }
        // Same handle, slot, per-face customdata and stored normal. The new
        // corners go onto their edges before the old ones come off.
        give_new_corners(mesh, f, &ring);
        clear_selection(mesh, f);
        clear_tool_flags(mesh, f); // the caller's too (§5.3.1)
        unmark_delete(mesh, f);
    }

    // §6 — Phase D: one delete-tagged sweep, face -> edge -> vert order, each
    // kind in storage order (§6.1).
    delete_tagged(mesh);
}
```

The Euler/primitive inventory:

- **Face-split (SFME)** — the §4 pre-split, one call per non-adjacent
  self-merge chord.
- **Edge create / edge lookup** — the §5.1 edge re-pointing.
- **Corner replacement / face lookup** — the §5.3 rebuild / duplicate adoption.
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
use_centroid)` and input mesh:

- the post-operator meshes are isomorphic per
  [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md);
- every surviving element is in the slot that §6.1 gives it;
- the free slots are used again in the order that §6.1 gives.

Two points qualify the comparison:

- **Customdata seeding** (§5.4). A created survivor edge takes its customdata
  from the old edge it replaces, and a rebuilt face keeps its own; pinning
  this requires per-edge / per-face / per-loop customdata on the source mesh and
  matching the §5.4 source rule. The *topology* outcome is customdata-independent
  and is the primary axis.

- **Centroid float tolerance.** With `use_centroid`, the survivor position is an
  average; two implementations agree within the position-quantisation epsilon of
  the canonical comparison.

The canonical comparison ignores storage. To test the slots, compare the faces in storage
order, then make a few vertices, edges and faces after the weld and compare where they go.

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
