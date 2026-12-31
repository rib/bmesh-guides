# Delete

This document describes the **delete** operation: BMesh's general-purpose
geometry-removal utility. Unlike the dissolve family — which *merges* the
neighbourhood of the removed elements back into the surface — delete simply
**kills** a set of elements and optionally cascades the kill outward (or holds
it back) according to a **context mode**. It does no re-stitching: there is no
"merge the faces on either side", no fan re-triangulation, no perimeter union.
The only intelligence in the operator is *which elements the kill should reach*,
and that is entirely determined by the chosen context.

Delete is a low-glamour but load-bearing operator. It is the cleanup pass that
several higher-level operators lean on — for example, the
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §5 cleanup uses delete with the
**faces** context to drop the join's leftover faces while leaving their now-on-
the-merged-perimeter boundary edges and verts intact — *and* to sweep any edge
those faces were the last user of. So getting the context
taxonomy and its kill-ordering invariants exactly right matters beyond delete's
own callers.

The operator takes a single **mixed-type element buffer** (`geom`: any
combination of verts, edges, and faces) plus a **context** enum that selects one
of seven removal modes. The buffer is treated as a *seed set*; the context
decides how the seed is expanded (downward to incident lower-dimensional
elements, upward to bounded higher-dimensional elements, or not at all) and which
of those expanded elements are actually killed versus spared.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `geom` | mixed element set (verts ∪ edges ∪ faces) | (required) | The seed elements. Every one is marked, whatever its kind, and the context's sweeps decide which kinds the marks affect. **verts** reads only the vertices, **edges+faces** only the edges and **faces-only** only the faces. **edges** also reads the vertices (§7.1), and **faces**, **faces-keep-edges** and **tagged-only** read all three kinds (§4.1, §5.2, §8). The order of `geom` and repeated names have no effect. |
| `context` | enum | (required) | One of the seven modes in §2. Selects the kill-expansion policy. |

Delete emits **no output buffer**. Its observable result is the mesh minus the
killed elements; there is no "deleted geometry" slot to consume.

Two framework-level points worth stating up front, because they shape what
"correct" means for the operator:

- **Selection flush / validate.** The operator is registered with the mesh's
  selection-flush and selection-validate behaviour, so after a delete the
  remaining selection is made internally consistent (a face whose vert was just
  killed can no longer be selected, etc.). This is a side effect of the framework
  wrapper, not of the kill logic, and does not change which elements survive.
- **No customdata interpolation.** Because delete never *creates* a replacement
  element, there is nothing to interpolate. Surviving elements keep their
  attributes byte-for-byte; killed elements' attributes are discarded with them.
  This is the sharpest behavioural contrast with the dissolve family, every
  member of which produces at least one new survivor face whose attributes must
  be sourced from the inputs.

---

## 2. The context taxonomy

The context enum names *what dimension of geometry the seed nominates for
deletion* and *how far the kill is allowed to spread*. The seven modes:

| Context | Seed is read as | Kills | Spares | Typical use |
|---|---|---|---|---|
| **verts** | verts to delete | the seed verts, and — implicitly, via the kernel vert-kill — every edge and face incident to them | nothing incident survives | "delete these vertices and everything that touched them" |
| **edges** (§7) | edges to delete | the seed edges, their incident faces (implicitly, via edge-kill), and any seed-edge endpoint or named vert (§7.1) that is left *loose* (empty disk, no remaining edge) | endpoints still used by another surviving edge; any vert that was neither named (§7.1) nor a seed endpoint | "delete these edges; drop a vert only if nothing else holds it" |
| **edges+faces** (§7.5) | edges to delete | the seed edges and their incident faces (implicitly, via edge-kill) | *all* verts — even seed endpoints left loose | "delete these edges and the faces on them, but keep every vertex" |
| **faces-only** | faces to delete | only the seed faces themselves | every boundary edge and vert of those faces | "punch holes: remove the face elements, keep the wireframe" |
| **faces** | faces to delete, and edges and verts to delete with them (§4.1) | the seed faces, plus any boundary or named edge that no surviving face uses, and any boundary or named vert that no surviving edge uses | edges/verts still shared with an out-of-set face, and verts on a surviving wire edge | "delete this region of the surface and clean up the geometry it solely owned" |
| **faces-keep-edges** | as **faces** | the same as **faces**, named edges and verts included, except edges with exactly one face at op time (radial cycle length 1), which are always kept with their endpoints | what **faces** spares, and every edge already on the mesh boundary | like **faces**, but keeps the open-boundary edges a seeded face solely owned (does *not* keep interior edges that would only become boundary after deletion) |
| **tagged-only** | mixed verts/edges/faces to delete | exactly the seeded elements of each type, with no expansion in either direction | everything not seeded | "remove precisely this set and nothing else" — caller has already worked out the closure |

Three orthogonal axes underlie the table:

1. **Which dimension does the seed name?** verts / edges / faces / mixed.
2. **Does the kill cascade *downward*** to the elements the seed is built from
   (a face's edges and verts; an edge's verts)? The **faces** and
   **faces-keep-edges** contexts cascade downward but *conditionally* — only to
   sub-elements that no survivor still needs. **tagged-only** never cascades
   downward; **faces-only** never cascades downward.
3. **Does the kill cascade *upward*** to elements the seed bounds (the faces on
   an edge; the faces and edges on a vert)? This is implicit in the kernel
   element-kill primitives: killing a vert necessarily kills every edge and face
   that used it, and killing an edge necessarily kills every face that used it
   (see §3). The **verts**, **edges**, and **edges+faces** contexts rely on this
   upward cascade; the face-seeded contexts do not (a face-kill never forces a
   neighbour face to die).

The two contexts the rest of this document develops in full — **faces** and
**faces-only** — are exactly the pair that differ *only* in whether the
downward cascade runs. They are the cleanest illustration of the operator's one
real decision: "having killed the seed faces, do I also drop the geometry those
faces solely owned, or leave it standing as wire?"

---

## 3. The kill primitives and the upward cascade

Delete is built on three kernel element-kill primitives, one per element type.
They are the same primitives every destructive operator bottoms out in; the
[`BMESH_API.md`](../BMESH_API.md) anchors are `BM_vert_kill`, `BM_edge_kill`,
and `BM_face_kill`. What matters for delete is the **cascade each one performs
on its own**, before delete's context logic adds anything:

- **Face-kill** removes a single face: it unlinks the face's loop cycle from the
  radial cycles of its boundary edges and frees the face header and its loops.
  It touches **no** vert or edge — the boundary edges and verts survive with one
  fewer face on their radial / disk. Face-kill is therefore the *non-cascading*
  primitive: it is exactly "remove this 2-cell, leave its 1- and 0-cells alone".

- **Edge-kill** removes a single edge. Because an edge cannot be a boundary of a
  face that no longer has that edge, edge-kill **first kills every face on the
  edge's radial cycle** (each via face-kill), then unlinks the edge from the disk
  cycles of its two endpoints and frees the edge. The endpoints survive (now with
  one fewer edge on their disk). So edge-kill cascades *upward* to faces but not
  *downward* to verts.

- **Vert-kill** removes a single vert. A vert cannot be an endpoint of an edge
  that no longer has that vert, so vert-kill **first kills every edge on the
  vert's disk cycle** (each via edge-kill, which in turn kills the faces on those
  edges), then frees the vert. So vert-kill cascades upward through both edges
  and faces.

These upward cascades are why the **verts** / **edges** / **edges+faces**
contexts need almost no logic of their own: they seed the right element type,
optionally pre-mark some lower elements, and let the kernel's upward cascade do
the rest. The face-seeded contexts (**faces**, **faces-only**,
**faces-keep-edges**) are the interesting ones precisely because face-kill does
*not* cascade, so delete must decide for itself which lower elements to also
kill.

### 3.1 The mark / sweep discipline and its ordering invariant

Delete never kills an element the moment it decides to. It works in two phases:

1. **Mark.** Walk the mesh and set a transient per-element flag (a tool-flag /
   op-flag bit — see [`BMESH.md`](../BMESH.md) on transient flag layers) on every
   element the context wants gone. This phase only reads topology and sets bits;
   it mutates no connectivity.
2. **Sweep.** Walk the mesh once per element type and kill every marked element,
   **faces first, then edges, then verts**.

The **face-before-edge-before-vert sweep order is a hard invariant**, and it is
the reason the mark phase can use the simple non-cascading face-kill in the sweep
without tripping over the kernel's own cascades:

- If edges were swept before faces, edge-kill's upward cascade (§3) would re-enter
  the kill logic *the kernel chooses*, not the kill set the mark phase computed.
  In the faces contexts the mark phase has already resolved, per edge, whether it
  dies — and by construction a *marked* edge has no surviving face on its radial
  cycle (phase 1b unmarks every edge a spared face touches; see §4.3). So killing
  marked edges before the marked faces would not threaten a spared face, but it
  *would* make the kernel's cascade do the face kills instead of the sweep — kills
  the sweep is about to perform anyway, now happening out of order and on elements
  the sweep will revisit. Sweeping faces first keeps each kill a *leaf* kill: by
  the time the edge sweep runs, every doomed face is already gone, so each marked
  edge is freed by a plain edge-kill with an empty radial cycle and no cascade to
  surprise.
- Likewise, sweeping verts last means every marked vert has already lost its
  marked edges, so the vert-kill is a clean free with no surprise upward cascade
  into a survivor edge.

In other words: the sweep order is chosen so that each kill in the sweep is, in
practice, a *leaf* kill — the higher-dimensional elements that would have
cascaded are already marked-and-swept by the time we reach the lower-dimensional
one. The mark phase is responsible for marking a *closed* set under "if I mark
this face, I must also have decided about its edges and verts", and the sweep
order makes that closed set safe to kill bottom-of-the-cascade-first.

A second consequence: because the sweep iterates the mesh and kills as it goes,
it must use a **kill-safe iteration** (capture the next element before killing
the current one). This is a generic requirement of mutating a mesh during
iteration and is not specific to delete; it is noted here only because the sweep
walks the *entire* mesh element list rather than a private worklist, so the
iterator sees elements that may already have been freed by an earlier cascade.
Re-testing the mark bit on each candidate before killing it makes the sweep
idempotent against elements a prior kill already removed.

The sweeps also decide where later elements are stored. In all seven contexts each sweep
visits its kind in storage order ([`BMESH.md`](../BMESH.md) §3), whatever the order of `geom`.
A new element takes the slot freed last, except after a delete that empties a kind whose pool
has more than one chunk (BMESH.md §3). If a **faces** delete frees the faces in slots 1, 2, 6
and 7, the next four faces go to slots 7, 6, 2 and 1. Elements taken by a cascade are freed in
the order below instead.

A kill frees the elements it takes with it in this order, before its own slot:

- Killing a vertex kills the edges of its disk from the anchor on.
- Killing an edge kills the faces on it in radial order from the entry.
- Killing a face frees its corners in face order from the first corner.

So in the **verts** context the vertices are freed in storage order, but the edges and
faces are freed as each vertex takes them. In the **edges** and **edges+faces** contexts
the same goes for the faces. The other contexts free each kind in its own storage order,
apart from what an unclosed **tagged-only** seed takes by cascade.

---

## 4. The **faces** context

This is the headline face-seeded mode and the one [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md)
§5 builds on. Its contract:

> Kill the seeded faces. Of the edges and verts that bound them or that `geom` names, kill
> every edge that no surviving face uses, and every vert that no surviving edge uses. Leave
> the rest of the mesh untouched.

### 4.1 Preconditions

- `geom` names the faces to delete, if any. It may name edges and verts too, and naming one makes
  it a candidate, just as being on a seeded face does. A named wire edge and a named loose
  vert are deleted. A named edge that a surviving face uses is kept, and so is a named vert
  that a surviving edge uses.
- No requirement on manifoldness, connectivity, or selection state. A seed of
  one face, a connected patch, or scattered faces across the mesh are all valid;
  each face is processed by the same mark rule.

Split passes its whole selection through this context, so it depends on the named edges and
verts ([`SPLIT.md`](SPLIT.md) §3.3).

### 4.2 Postcondition / invariant

The candidates are the seeded faces, their boundary edges and verts, and the edges and
verts named in `geom`. After the operator:

- Every seeded face is gone.
- A candidate edge survives if and only if a surviving face uses it. A named wire edge has no
  face, so it is always deleted.
- A candidate vert survives if and only if a surviving edge uses it. A wire edge keeps
  its endpoints only if the wire itself survives, so a wire named in `geom` keeps neither.
- Nothing else is touched. An endpoint of a named wire edge is not a candidate for that
  reason alone: it must be named, or be a corner of a seeded face. Otherwise it stays, as a
  loose vert if it has no other edge.

An edge between a seeded face and a surviving one is therefore kept, along with both its
endpoints. Dissolve-faces relies on this: the perimeter edges of a merged region still border
the merged face, so the **faces**-context cleanup keeps them.

### 4.3 The mark algorithm

Delete does not count the survivors on each edge. It marks every candidate, then clears the
marks of those that a survivor uses:

```rust
// Phase 0: mark every named element of every kind, not only the faces.
for element in geom {
    mark(element);
}

// Phase 1a: mark every boundary element of every seeded face.
for f in mesh.faces() {
    if marked(f) {
        for loop_corner in f.loops() {
            mark(loop_corner.vert);
            mark(loop_corner.edge);
        }
    }
}

// Phase 1b: clear the marks of the elements that a surviving face uses.
for f in mesh.faces() {
    if !marked(f) {
        for loop_corner in f.loops() {
            unmark(loop_corner.vert);
            unmark(loop_corner.edge);
        }
    }
}

// Phase 1c: clear the marks of the endpoints of every surviving edge,
// whether the edge has a face or is a wire.
for e in mesh.edges() {
    if !marked(e) {
        unmark(e.v1);
        unmark(e.v2);
    }
}

// Phase 2: sweep, faces then edges then verts, each in storage order (§3.1).
for f in mesh.faces_kill_safe() { if marked(f) { face_kill(f); } }
for e in mesh.edges_kill_safe() { if marked(e) { edge_kill(e); } }
for v in mesh.verts_kill_safe() { if marked(v) { vert_kill(v); } }
```

The marking phases must run in this order:

- After 1b, an edge is marked if and only if it is a candidate that no surviving face uses.
- 1c reads those edge marks. A vert whose faces are all seeded can still have a surviving
  edge, such as a wire that is not named. Without 1c that vert would be killed, and the
  vert-kill would take the wire with it.
- The named edges and verts must be marked before 1b and 1c. A named wire has to be marked
  when 1c runs, or it would protect its endpoints.

There is one sweep per kind for the whole candidate set. Deleting the faces first and the
named wires and verts in later calls gives a different result: the first call sees the wire
as a survivor and keeps the corner it hangs from, and the later calls free their slots after
those of the faces' own edges and verts instead of among them (§3.1).

### 4.4 Edge cases

- **Shared boundary edge (the common case).** An edge between a seeded and a
  spared face: marked in 1a, unmarked in 1b. Survives. Its verts survive via 1b
  (still used by the spared face) and/or 1c (still used by the surviving edge).
- **Interior edge of the seed region.** An edge both of whose faces are seeded:
  marked in 1a, *not* unmarked in 1b (no survivor face touches it). Killed. Its
  verts die too *unless* some other surviving edge keeps them (1c).
- **Wire edge on a corner of the region, not named.** 1a does not mark a wire edge, since
  it bounds no face. The wire survives, so 1c keeps both its endpoints: the corner stays even
  if only seeded faces used it. Naming the corner in `geom` does not change this.
- **Wire edge on a corner of the region, named.** Take a quad `[0, 1, 2, 3]` whose corner 0
  is on no other face, with a wire from 0 to 4. A seed of the quad and the wire deletes both,
  and corner 0 with them, because no surviving edge uses it. Vert 4 was not a candidate, so
  it stays as a loose vert.
- **Named loose vert.** Deleted. It has no edge to keep it.
- **Named edge or vert in use.** A named side of a face that is not seeded stays, and so do a
  named corner of such a face and a named endpoint of a wire that is not named.
- **Interior vert of the seed region.** A vert whose edges are all killed was marked in 1a
  and never unmarked, so the vert sweep kills it.
- **Non-manifold boundary edge (radial ≥ 3).** An edge with three faces, two
  seeded and one spared: 1a marks it, 1b unmarks it (the spared face touches it).
  Survives with its radial cycle dropping from 3 to 1. Same keep-alive logic; the
  radial count is irrelevant — *any* surviving face on the edge keeps it.

---

## 5. The **faces-only** / faces-keep-edges contexts

### 5.1 faces-only

The simplest face-seeded mode, and the **faces** context's contrast:

> Kill exactly the seeded faces. Touch nothing else — every boundary edge and
> vert survives, including edges and verts the region solely owned.

The seeded faces are marked, and one sweep over the mesh kills them in storage order (§3.1).
There are no other marking passes and no downward cascade. Named edges and verts are ignored:

```rust
for f in seed_faces { mark(f); }

for f in mesh.faces_kill_safe() {
    if marked(f) { face_kill(f); }
}
```

Because face-kill (§3) leaves all 1- and 0-cells alone, the result is the seeded
faces' headers and loops removed, with their entire boundary wireframe — shared
*and* solely-owned — left standing. Deleting a single quad with **faces-only**
turns it into a four-edge wire loop with four corner verts; deleting it with
**faces** removes the quad and (if the quad owned all four edges) the wire loop
and corners too.

This pairing is the operator's purest expression of the conditional-downward-
cascade decision: **faces** and **faces-only** take the *same* seed and differ
*only* in whether §4.3's mark/unmark/sweep of the boundary runs. They are the
natural A/B pair to pin (see the `tests/op_delete_faces.rs` scaffolds).

### 5.2 faces-keep-edges

A refinement of **faces** with one extra carve-out. It runs the same §4.3
mark/unmark of boundary elements, but adds a rule applied just before the sweep:

> Any edge that is **already a boundary edge at the moment the operator runs** —
> i.e. its radial cycle currently has length 1 (exactly one face on it) on the
> mesh *as it stands before any deletion* — is *unmarked*, i.e. kept, regardless
> of whether the region solely owned it.

The test is on the edge's *present* radial count, not on a hypothetical
post-deletion count. An interior edge that is currently radial-2 (two faces on
its cycle) — even one whose *both* faces are seeded, so that it would only
*become* a boundary edge once the region is gone — fails this test and is **not**
spared: it stays marked and dies with the region. The carve-out fires only for
edges with exactly one face. A wire edge has none.

The intent, then, is narrower than "never let the delete open a new bare
boundary": it is to keep the *existing* open boundary that a
seeded face happened to be the sole owner of, rather than letting that face's
removal sweep away pre-existing fringe geometry. Where **faces** would drop such
a solely-owned fringe edge along with the face, **faces-keep-edges** leaves it
standing as wire. It does **not** synthesise new wire along edges that merely
*turn into* boundaries because the region around them was removed.

Concretely, the only difference from §4.3 is an extra unmark pass over edges,
gated on "is this edge a boundary edge *right now*?" (radial cycle length 1),
applied before phase 1c. Because the unmark of a kept edge and the rescue of its
endpoints happen in the same edge pass — an unmarked edge's verts are then also
unmarked when 1c flushes keep-marks from surviving edges down to their verts —
the kept edge's verts ride along and survive too. This ordering is unchanged by
the correction: the test simply evaluates the radial count on the live mesh
rather than on a projected post-sweep state. Verts that are left loose with no
surviving edge at all are still removed (the carve-out is about *edges* already
on the boundary, not about loose verts).

Named edges and verts are candidates here as in §4.1. A named wire edge has a radial cycle of
length 0, not 1, so this pass does not keep it and it is deleted. A named loose vert is
deleted too.

The tests are in `tests/op_delete_faces.rs` for the face-seeded contexts,
`tests/op_delete_verts.rs` for **verts** (§6), `tests/op_delete_edges.rs` for **edges** and
**edges+faces** (§7) and `tests/op_delete_tagged.rs` for **tagged-only** (§8).
`tests/op_delete_order.rs` covers mixed seeds and the order of the kills in all seven.

---

## 6. The **verts** context

This is the headline seed-by-lower-dimension mode, and the simplest context in
the whole taxonomy: it has no mark logic of its own at all. Its contract:

> Kill every seeded vert. As a consequence — entirely via the kernel vert-kill's
> upward cascade (§3) — every edge incident to a seeded vert and every face using
> any of those edges dies with it. Nothing incident to a seeded vert survives.
> Geometry that does not touch any seeded vert is untouched.

Where the **faces** context (§4) has to *decide* which lower-dimensional elements
to also remove (the conditional downward cascade, with its mark/unmark passes),
the **verts** context decides nothing. It seeds verts and lets the kernel's
upward cascade — which is *unconditional* — do the entire job. This is the
mirror image of **faces-only** (§5.1): faces-only is "kill the seed, cascade
nothing"; verts is "kill the seed, cascade everything upward".

### 6.1 Preconditions

- `geom` contains verts. Edges and faces in `geom` are ignored by this context —
  only the verts drive the kill.
- No requirement on manifoldness, connectivity, valence, or selection state. A
  seed of one isolated vert, an interior manifold vert, a boundary vert, a
  non-manifold hub, or a scattered set across the mesh are all valid; each seed
  vert is processed by the same single rule (kill it, let the cascade run).

### 6.2 Postcondition / invariant

After the operator:

- Every seeded vert is gone.
- Every edge that had a seeded vert as **either** endpoint is gone. (An edge
  cannot outlive an endpoint — see the §3 edge-kill / vert-kill cascade.)
- Every face that used **any** of those now-dead edges is gone. Equivalently: a
  face dies iff at least one of its corners was a seeded vert.
- No vert *not* in the seed is killed — **even a vert left completely loose by
  the cascade survives.** The verts context kills only the verts it was handed.
  A neighbour vert whose every incident edge died (because the edge's *other*
  endpoint was seeded) is left standing as an isolated point; the context does
  not chase the cascade downward to sweep it up. This is the sharpest contrast
  with the **edges** context (§2), which *does* sweep up seed-edge endpoints
  left loose by the kill in a follow-on loose-endpoint sweep, and with the
  **faces** context, which deletes a named vert, or a corner of a
  seeded face, that no surviving edge uses.

The asymmetry in that last bullet is the one genuinely surprising property of the
verts context and the thing the `tests/op_delete_verts.rs` scaffolds pin: the
kill propagates
*upward* without bound (every edge and face that touched a seed vert dies) but
never propagates *downward* to a non-seed vert, no matter how isolated the
cascade leaves it.

### 6.3 The mark algorithm

There is effectively no algorithm beyond "mark the seed, sweep the verts". In
the mark/sweep framing of §3.1:

```rust
// Phase 1 — mark: the seed verts, and nothing else. (No downward marking
// of edges/faces is needed: the kernel vert-kill cascades upward on its
// own during the sweep.)
for v in seed_verts {
    mark(v);
}

// Phase 2 — sweep: kill every marked vert in storage order, not in the
// order of the seed (§3.1). Each vert-kill (§3) first kills every edge on
// the vert's disk (each of which first kills every face on its radial
// cycle), then frees the vert. So the single vert sweep performs all the
// edge and face kills implicitly.
for v in mesh.verts_kill_safe() {
    if marked(v) { vert_kill(v); }
}
```

Two points connect this to the generic machinery:

- **No separate face or edge sweep is written.** Compare §4.3, where the faces
  context runs an explicit `face_kill` sweep, then an `edge_kill` sweep, then a
  `vert_kill` sweep, precisely because face-kill does *not* cascade and so each
  doomed lower element must be killed by name. Here the *single* vert sweep
  subsumes all three: by the time a marked vert is freed, its edges and their
  faces are already gone, killed by the same `vert_kill` call. The §3.1
  face→edge→vert ordering invariant is still respected, but it is enforced
  *inside* each `vert_kill` rather than across three top-level sweeps.
- **The sweep must still be kill-safe.** The vert sweep walks the whole mesh vert
  list while killing verts, and a single `vert_kill` can free *other* verts'
  edges (never other verts themselves, though). Capturing the next vert before
  killing the current one, and re-testing the mark bit, keeps the sweep correct —
  the same generic mutate-during-iteration requirement noted in §3.1.

### 6.4 Edge cases

- **Interior manifold vert.** A 4-valence interior grid vert: vert-kill removes
  its four disk edges, and each edge-kill removes the (up to two) faces on its
  radial cycle. For a regular interior grid vert all four surrounding faces die,
  the four spoke edges die, and the eight *outer* verts of those faces survive —
  several of them now with fewer incident edges, none of them killed. The result
  is a 2×2-face square hole (two faces wide and two faces tall — the four faces
  that met at the seed vert), ringed by surviving verts and the edges between
  them that did *not* touch the seed vert.
- **Boundary vert.** A vert on the mesh boundary (some incident edges are
  radial-1 or wire): every incident edge still dies (each is on the vert's disk),
  and every face on those edges dies. A boundary vert simply has fewer faces to
  cascade into than an interior one; the rule is unchanged.
- **Vert anchoring a wire edge.** A seeded vert that is an endpoint of a wire edge
  (a face-less edge): the wire edge is on the vert's disk, so vert-kill removes it
  too. The wire edge's *other* endpoint survives (it was not seeded) and is left
  loose if it had no other edge. So deleting a vert that anchors a wire drops the
  wire but spares the wire's far endpoint as an isolated point — the §6.2
  "loose-vert survives" rule in miniature.
- **Deleting one corner of a face.** Seeding a single corner vert of an otherwise
  untouched face kills the *whole face* (the face used two edges incident to that
  corner; both die, so the face dies), plus those two edges, plus the seed vert.
  The face's other corners survive, as do the face's edges that did not touch the
  seed corner — those become wire/boundary edges of whatever remains. This is the
  upward cascade reaching a face through just one of its corners.
- **Deleting every vert of a face.** Seeding all corners of a face (or all verts
  of the whole mesh) removes the face, all its edges, and all its verts — the
  mesh, or that connected piece of it, is erased entirely. There is no surviving
  loose geometry because every vert that could have been left loose was itself
  seeded.
- **Non-manifold hub vert.** A vert shared by three or more faces (e.g. the apex
  of a fan or the shared corner of a bowtie): every edge *on the hub's own disk*
  dies, and each such edge takes the faces on its radial cycle down with it. The
  cascade reaches only the hub's disk edges, not every edge of every face that
  touched the hub. Take the bowtie of two triangles `{0,1,2}` and `{2,3,4}`
  sharing only the hub vert `2`. The hub's disk holds exactly four edges —
  `{0,2}`, `{1,2}`, `{2,3}`, `{2,4}` — so vert-kill removes those four edges and,
  with them, *both* triangles (each triangle has two of its three edges on the
  hub's disk), plus the hub itself. The two triangle edges that do *not* touch the
  hub — `{0,1}` and `{3,4}` — are not on the hub's disk, so they **survive as wire
  edges**. The four non-shared corner verts `0`, `1`, `3`, `4` survive too (none
  were seeded), each kept alive as an endpoint of a surviving wire edge: `0` and
  `1` remain joined by wire `{0,1}`, and `3` and `4` by wire `{3,4}`. The corners
  are therefore left **pairwise-joined by surviving wire**, not as four isolated
  loose points — exactly the §6.2 loose-neighbour-survives rule, since each corner
  still anchors an edge that was never on the hub's disk. The net change is
  −1 V (the hub), −4 E (the four disk edges), −2 F (both triangles), leaving
  **4 V, 2 E, 0 F**. The non-manifold valence of the seed vert does not change the
  rule — the cascade is governed by the hub's disk, and edges off that disk are
  spared.

### 6.5 Contrast with the edges context

The verts context is often confused with the **edges** context (§7) because both
seed-by-lower-dimension and both lean on the upward cascade. The difference is
entirely in the *downward* direction:

| | seeds | upward cascade | downward sweep of left-loose verts |
|---|---|---|---|
| **verts** | verts | edges + faces (unconditional) | **none** — loose neighbour verts survive |
| **edges** | edges | faces (unconditional) | yes, but only seed endpoints and named verts left with no remaining edge, via the §7.3 loose-endpoint sweep |

So deleting the two endpoints of an edge with the **verts** context, versus
deleting that edge with the **edges** context, can leave different residue: the
verts context removes exactly those two verts and everything above them; the
edges context removes the edge, its faces, and then *also* any **seed
endpoint** the edge solely anchored (left with an empty disk). The full
edges-context treatment — including the keep-alive for an endpoint a survivor
edge still holds, and the **edges+faces** contrast that drops the
loose-endpoint sweep entirely — is §7.

---

## 7. The **edges** context

This is the second seed-by-lower-dimension mode (the first being **verts**,
§6), and the one whose downward behaviour is the most nuanced of the whole
taxonomy. Its contract:

> Kill every seeded edge. As a consequence — via the kernel edge-kill's
> upward cascade (§3) — every face on a seeded edge's radial cycle dies with
> it. Then, as a *bounded* downward sweep, remove an **endpoint of a seeded
> edge** if and only if that endpoint is left with **no remaining edge at
> all**. Spare every endpoint that still has at least one surviving edge, and
> touch no vert that was neither named nor an endpoint of a seeded edge.

The **edges** context sits exactly between **verts** (§6, which sweeps *no*
neighbour vert, even fully loose ones) and **faces** (§4, whose vert rule is
"die iff no surviving edge holds you, computed by mark/unmark"). Like verts,
it leans on the kernel's unconditional upward cascade to take out the faces;
unlike verts, it adds a *conditional* downward sweep — but the condition is
the simplest possible one: "did the kill leave this seed endpoint with an
empty disk?"

### 7.1 Preconditions

- `geom` contains edges. Faces in `geom` are ignored. A named vert is marked like an endpoint
  of a seeded edge, so it is deleted if it has no edge after the edge sweep: a named vert
  that was loose from the start goes, and one that a surviving edge uses stays.
- No requirement on manifoldness, connectivity, or whether the seed edges
  bound faces. A single wire edge, an interior manifold edge, a non-manifold
  (radial ≥ 3) edge, or a scattered set are all valid; each seed edge is
  processed by the same rule (kill it, let the face cascade run, then test
  its endpoints for looseness).

### 7.2 Postcondition / invariant

After the operator:

- Every seeded edge is gone.
- Every face that used a seeded edge is gone. (A face cannot outlive one of
  its boundary edges — the §3 edge-kill cascade.) Equivalently: a face dies
  iff at least one of its boundary edges was seeded.
- A vert that was an **endpoint of a seeded edge** survives **iff** at least
  one edge still uses it after the kill. A seed endpoint with an empty disk
  (every edge that touched it was itself seeded, *and* the upward cascade
  removed nothing else that held it) is swept up.
- A **named vert** survives under the same condition, whether or not a seeded edge touches it.
  Named verts that are loose before the call are therefore deleted.
- No vert that was neither named nor a seed endpoint is touched — **even one the cascade
  leaves completely loose.** A third-party vert whose every incident edge
  died because those edges' *other* endpoints anchored them to the seed
  region is *not* a seed endpoint of any killed edge unless one of its own
  edges was seeded; the loose-endpoint sweep only reconsiders named verts and
  verts that were directly on a seed edge.

The two surprising properties, and the ones the `tests/op_delete_edges.rs`
scaffolds pin:

1. **The loose test is per-endpoint and live.** Whether a seed endpoint is
   swept depends on its disk *after* all seed edges (and their cascaded
   faces) are gone — not on a count taken up front. An endpoint shared
   between a seed edge and a survivor edge is kept; an endpoint all of whose
   edges were seeded is swept.
2. **The downward sweep is scoped to seed endpoints and named verts.** This is the
   sharp contrast with the **faces** context, whose vert rule reaches *any*
   boundary vert of the region. The **edges** context never reasons about a
   vert that is neither named nor on a seeded edge.

### 7.3 The mark algorithm

Unlike the **faces** context (§4.3), the **edges** context needs no
mark/unmark reconciliation — the kernel cascade and a single liveness test do
all the work. In the mark/sweep framing of §3.1:

```rust
// Phase 1 — flush the seed marks down to the endpoint verts. Every seed
// edge additionally marks both of its endpoints with the SAME doom mark.
// (This is the only "downward" marking the context does, and it is
// unconditional — the conditional part is deferred to the sweep's liveness
// test below.)
// Verts named in `geom` get the mark too (§7.1).
for v in seed_verts { mark(v); }
for e in seed_edges {
    mark(e);
    mark(e.v1);
    mark(e.v2);
}

// Phase 2a — sweep the edges. Each edge-kill (§3) first kills every face on
// the edge's radial cycle, then unlinks the edge from its endpoints' disks
// and frees it. So this single edge sweep performs all the face kills
// implicitly; no separate face sweep is written.
for e in mesh.edges_kill_safe() {
    if marked(e) { edge_kill(e); }
}

// Phase 2b — loose-endpoint sweep. Kill a MARKED vert only if it is now
// loose (its disk is empty). A marked endpoint that still has a surviving
// edge is left standing.
for v in mesh.verts_kill_safe() {
    if marked(v) && v.is_loose() { vert_kill(v); }
}
```

Two points connect this to the generic machinery:

- **No separate face sweep, but a distinct loose-vert sweep.** Compare §6.3,
  where the **verts** context writes *only* a vert sweep (the cascade does
  everything) and §4.3, where the **faces** context writes all three sweeps
  (face-kill never cascades). The **edges** context is the hybrid: the edge
  sweep subsumes the face kills (upward cascade), but a *separate* vert sweep
  is still needed for the downward part — and that vert sweep carries the
  extra `is_loose()` guard that neither of the other contexts uses.
- **The `is_loose()` guard is what makes this context distinct from
  `verts`.** Drop the guard and the vert sweep becomes unconditional —
  identical to deleting both endpoints of every seed edge with the **verts**
  context. The guard is the entire behavioural difference: it keeps a seed
  endpoint that some *other* (non-seeded) edge still anchors.

### 7.4 Edge cases

- **Interior manifold edge (radial-2).** A seed edge shared by two faces:
  both faces die (the radial cascade), and the edge dies. Each endpoint is
  tested for looseness — for a typical interior grid edge each endpoint still
  has three other edges, so both endpoints survive; only the two faces and
  the one edge are removed, opening a two-face hole bounded by the survivors.
- **Boundary / wire seed edge.** A wire seed edge (no faces) cascades to no
  face; the edge simply dies and its two endpoints are looseness-tested.
  Deleting an *isolated* wire edge (whose endpoints have no other edge) sweeps
  up both endpoints — the whole 2-vert/1-edge component vanishes. Deleting a
  wire edge one of whose endpoints anchors a second edge keeps that endpoint.
- **Shared endpoint between a seed edge and a survivor edge.** Seed one edge
  of a vertex's disk and leave the others unseeded: the vert is a marked
  endpoint, but after the kill it still has its other edges, so the
  `is_loose()` test fails and it survives. This is the keep-alive that
  distinguishes edges from verts — under the **verts** context, seeding that
  vert would have taken its whole disk and all the faces down.
- **All edges of a face seeded.** Seed every boundary edge of a face: the
  face dies (any one seeded edge suffices), all its edges die, and each
  corner is tested. A corner with no edge outside the face is swept; a corner
  that also anchors an external edge survives. So seeding a lone quad's four
  edges erases the quad entirely (4 corners all go loose); seeding the four
  edges of one face in a larger mesh keeps the corners that neighbouring faces
  still hold.
- **Non-manifold edge (radial ≥ 3).** A seed edge with three or more faces:
  *every* face on its radial cycle dies (the cascade is exhaustive, not
  "first two"). The two endpoints are then looseness-tested as usual; their
  many other edges (the other spokes of a non-manifold fan, say) typically
  keep them. Deleting the spine edge of an `n`-page "book" (n triangles
  sharing one edge) kills the edge and all `n` triangles, but each spine
  endpoint still anchors `n` page edges, so both endpoints survive with those
  page edges left as wire — none of the page edges or apex verts is a seed
  endpoint, so the downward sweep never reaches them.
- **Third-party vert left loose by the cascade.** A vert that is neither named nor a seed
  endpoint is never swept by this context, and in practice is never even left
  loose. Edge-kill cascades *upward* to faces, not *downward* to sibling edges,
  so killing a seed edge removes the faces around it but none of the other
  edges anchoring a neighbouring corner vert. A non-seed-endpoint corner keeps
  all of its own edges (none was seeded) and therefore stays held. Even in the
  hypothetical where such a vert did go loose, the loose-endpoint sweep is
  scoped to seed endpoints and named verts, so it would still survive.

### 7.5 Contrast with the verts and edges+faces contexts

The three seed-by-lower-dimension modes differ only in their *downward*
behaviour; all three share the same unconditional upward cascade. The
**edges** context is the middle of the three:

| | seeds | upward cascade | downward sweep of endpoints/verts |
|---|---|---|---|
| **verts** | verts | edges + faces (unconditional) | **none** — loose neighbour verts survive |
| **edges** | edges | faces (unconditional) | seed endpoints and named verts, **only if** left loose (empty disk) |
| **edges+faces** | edges | faces (unconditional) | **none** — *every* vert survives, even a seed endpoint left loose |

The **edges+faces** context (§2) is the **edges** context minus the
loose-endpoint sweep: same seed, same edge-and-face kills, but named
verts are ignored, and the endpoint-flush and the loose-endpoint sweep of §7.3 are skipped, so even a
seed endpoint left with an empty disk is kept as an isolated point. That
single dropped sweep is the entire difference between the two contexts, which
makes them a natural contrast pair: same fixture, same seed edges, the
loose-endpoint sweep toggled by the context int alone. The
`tests/op_delete_edges.rs` scaffolds pin this pairing directly.

So deleting an edge three different ways can leave three different residues at
its endpoints: **verts** (seed the two endpoints) removes them and their whole
neighbourhoods; **edges** removes the edge, its faces, and any endpoint the
edge solely anchored; **edges+faces** removes the edge and its faces but keeps
both endpoints no matter what. The `tests/op_delete_edges.rs` scaffolds pin the
**edges**-context behaviour directly and pair it with the **edges+faces**
contrast on the loose-endpoint axis.

---

## 8. The **tagged-only** context

This mode reads all three kinds, as **faces** and **faces-keep-edges** do. It is the only one
of the three that adds no candidates and spares none: it kills the seeded elements of each
kind. The caller is presumed to have already computed the closure it wants removed and to hand
the operator that closure whole. Its contract:

> Kill exactly the seeded elements — every seeded face, every seeded edge, and
> every seeded vert — and *intend* to touch nothing else. There is no
> conditional downward cascade (as in **faces**), no loose-endpoint sweep (as
> in **edges**), and no reliance on the kernel's upward cascade to find more
> work (as in **verts**). Whatever the caller tagged is precisely the set the
> mode aims to remove.

The mode exists for callers that have *already* done the topological reasoning
— a higher-level operator that has walked the mesh, decided exactly which
verts, edges, and faces a transformation makes redundant, and tagged that whole
set. Such a caller does not want the operator second-guessing it with a
cascade; it wants a literal "remove these and only these" sweep.

### 8.1 Preconditions

- `geom` is a **mixed** element buffer: any combination of verts, edges, and
  faces. All three kinds are read, as in **faces** and **faces-keep-edges**
  (§4.1). Unlike those, tagged-only keeps no named element because a survivor uses it.
- No requirement on manifoldness, connectivity, or selection state.
- **The caller is responsible for closure.** See §8.3 — if the tag set is not a
  topologically closed kill set, the kernel kill primitives' own upward cascade
  (§3) will still fire during the sweep and remove untagged elements the caller
  did not name. This mode's "no cascade" property is an *intent*, enforced by
  the caller's choice of tags, not a guarantee the operator imposes on a
  malformed tag set.

### 8.2 Postcondition / invariant (for a closed tag set)

When the caller's tag set *is* closed — i.e. no tagged vert is used by an
untagged edge, and no tagged edge is used by an untagged face — the operator's
result is exactly:

- Every seeded face is gone.
- Every seeded edge is gone.
- Every seeded vert is gone.
- **Nothing else is touched.** No untagged element of any type is removed; no
  element is created.

That is the whole contract for the well-formed case, and it is what makes
tagged-only the literal-minded member of the family: the output mesh is the
input mesh minus exactly the tagged set, with no inference.

### 8.3 The mark algorithm and the closure-is-the-caller's-responsibility rule

There is no mark *computation* — the seed already names every element to kill.
The only structure is the sweep, and it obeys the same **face→edge→vert
ordering invariant** (§3.1) as the other contexts:

```rust
// Phase 1 — mark: exactly the seeded elements, each by its own type.
// No flushing down to sub-elements, no marking up to super-elements.
for f in seed_faces { mark(f); }
for e in seed_edges { mark(e); }
for v in seed_verts { mark(v); }

// Phase 2 — sweep, faces then edges then verts (the §3.1 invariant).
for f in mesh.faces_kill_safe() { if marked(f) { face_kill(f); } }
for e in mesh.edges_kill_safe() { if marked(e) { edge_kill(e); } }
for v in mesh.verts_kill_safe() { if marked(v) { vert_kill(v); } }
```

The subtlety — and the one property a tagged-only implementer must get exactly
right — is what happens when the tag set is **not** closed. The sweep uses the
plain kernel kill primitives (`face_kill`, `edge_kill`, `vert_kill`), and those
primitives **always** cascade upward (§3): killing an edge first kills every
face on its radial cycle, and killing a vert first kills every edge on its disk
(and their faces). The face→edge→vert sweep order makes each kill a *leaf* kill
**only when the set is closed**; when it is not, the cascade reaches untagged
elements:

- **Tagged edge, untagged faces on it.** The face sweep runs first and kills
  only *tagged* faces, so an untagged face on the edge's radial cycle survives
  phase 1 of the sweep. Then the edge sweep reaches the tagged edge and
  `edge_kill`s it — and `edge_kill` cascades up, killing that surviving
  untagged face *anyway*. So a tagged edge effectively drags its untagged
  faces down with it, exactly the **edges+faces**-context behaviour for that
  one edge. The "no upward cascade" intent is violated because the caller's tag
  set was not closed (it tagged an edge without tagging the faces that bound
  it).
- **Tagged vert, untagged edge on it.** The face and edge sweeps run first and
  kill only tagged faces/edges, so an untagged edge on the vert's disk survives
  to the vert sweep. Then `vert_kill` of the tagged vert cascades up, killing
  that surviving untagged edge (and any faces on it) — exactly the
  **verts**-context behaviour for that one vert. Again the cascade fires only
  because the caller tagged a vert without tagging its edges.
- **Tagged face, untagged edges/verts of it (the *benign* direction).** This is
  the case the sweep order handles gracefully: a tagged face is killed by
  `face_kill`, which does *not* cascade (§3), so its untagged boundary edges and
  verts survive untouched. Tagging a face but not its boundary is therefore
  safe — the face goes, the wire stays. This is the one direction in which an
  "unclosed" tag set still behaves like the literal-removal intent, because the
  missing elements are *below* the tagged one and face-kill never reaches
  downward.

The net rule to document for an implementer: **tagged-only kills the marked set
with the plain kill primitives in face→edge→vert order, and performs no
mark expansion of its own.** Closure is the caller's job; an unclosed tag set
that tags a lower-dimensional element without its higher-dimensional users will
still see those users removed by the kernel's upward cascade, while an unclosed
set that tags a higher-dimensional element without its lower-dimensional
sub-elements leaves those sub-elements standing. There is no loose-vert sweep
and no `is_loose` guard — verts are killed iff tagged, full stop (contrast the
**edges** context's §7.3 `is_loose` guard, which tagged-only does *not* use:
the vert sweep here is the unconditional "kill every marked vert" variant).

### 8.4 Worked example — same target, four contexts

For the contrast to teach anything, the worked example must sit inside a mesh
where the seeded region is genuinely *interior*: surrounded by faces that
survive every context. A single quad as the whole mesh will not do — there the
faces context simply erases everything and the four contexts collapse onto the
same "nothing left" outcome, hiding the very distinction the table exists to
show.

Take `Fixture::grid_5x5_faces` (a 6×6 vert grid → 25 quads, vert `v = y·6 + x`)
and the **interior 2×2 block** of faces `{6, 7, 11, 12}`. Those four faces meet
at the single interior vert **14**, whose disk is exactly the four **cross-edges**
`{8,14}`, `{13,14}`, `{14,15}`, `{14,20}` — each shared by two block faces and by
*no* face outside the block. The block's other eight boundary edges are each
shared with a surrounding grid face, so they (and the surrounding 21 faces) are
the ring that survives in every context. The only geometry ever at risk is the
block's four faces, its four cross-edges, and vert 14.

Suppose a caller wants to remove exactly that: the four block faces, the four
cross-edges, and the centre vert. The closed tag set is therefore:

- the 4 block faces,
- the 4 cross-edges,
- the 1 centre vert (14).

Under **tagged-only** with that closed set: the four faces are killed (each by
`face_kill`, no cascade), the four cross-edges are killed (each `edge_kill` now
finds an empty radial cycle, since its faces are already gone — a leaf kill), and
vert 14 is killed (its disk now empty — a leaf kill). The block's eight boundary
edges and their verts, and the 21 surrounding faces, are untouched (none tagged,
and the surviving ring spares them under the keep-alive rules). Net:
`−4 F, −4 E, −1 V`, leaving a hole bounded by the block's eight surviving boundary
edges.

The four contexts each *derive* that same outcome from a differently-typed,
**minimal** seed:

| Seed handed to the operator | Context | Result |
|---|---|---|
| centre vert 14 only | **verts** | `−4 F, −4 E, −1 V` — kernel upward cascade walks vert 14's disk, killing the four cross-edges and the four faces on them (§6.4 interior vert); the surrounding ring is untouched |
| the 4 cross-edges only | **edges** | `−4 F, −4 E, −1 V` — cascade kills the four block faces; vert 14 then has an empty disk and is swept as loose (§7.3); the ring's boundary edges and verts survive |
| the 4 block faces only | **faces** | `−4 F, −4 E, −1 V` — conditional downward cascade drops the four interior cross-edges (every face on each was seeded) and the now-loose centre vert 14; the eight boundary edges are each still on a surviving ring face's radial cycle, so the §4.2 keep-alive spares them (§4) |
| centre vert + 4 cross-edges + 4 faces (closed set) | **tagged-only** | `−4 F, −4 E, −1 V` — literal removal, no inference |

The faces row is the one that makes this fixture worth choosing over a single
isolated patch: the conditional downward cascade removes the block's interior
but the §4.2 keep-alive *halts* it at the ring, so the surrounding mesh stays.
All four rows converge on `−4 F, −4 E, −1 V` — but only because the caller fed
tagged-only the full closure that the other three contexts each *derive* from a
smaller seed. The point of the table is the contrast in **what the caller must
supply**: the cascading contexts expand a minimal seed of a single element type;
tagged-only expands nothing and demands the whole mixed set up front.

Now the *un*closed contrast, which is where tagged-only stops matching: tag only
the centre vert 14 **and** only one block face under **tagged-only**. The single
tagged face is killed by `face_kill` (no cascade) — its three untagged sibling
block faces survive that step. Then the centre vert sweep runs: `vert_kill` of
vert 14 cascades up its disk, killing all four cross-edges and *all four* block
faces (the three untagged ones included). So the unclosed tagged-only seed
`{vert 14, one face}` removes the same `−4 F, −4 E, −1 V` as the closed set — not
because tagged-only expanded the seed, but because the kernel's upward cascade
from the one tagged vert did. This is the §8.3 "tagged vert, untagged
edges/faces" rule in action, and the precise behaviour an implementer must
reproduce: tagged-only does not *protect* untagged elements from the kill
primitives' cascade; it merely declines to *add* anything to the kill set on its
own.

The same "−4 F, −4 E, −1 V" algebra holds for *any* "centre vert with its disk
edges and the faces around it" target, regardless of how much surrounding ring
the mesh provides; the interior 2×2 block above is chosen only so the faces
context has a ring to spare and the divergence stays visible. The A/B scaffolds
for this mode exercise the identical principle on the smaller `grid_3x3` shape
(its four quads, the four disk edges of that grid's centre vert, and the vert
itself) — the same closed set and the same unclosed `{centre vert, one face}`
cascade, just with no surviving ring around it, so its faces context would erase
the whole mesh. The arithmetic of the *tagged-only* path is identical on both
shapes; only the leftover wireframe (and what the other contexts would do)
differs.

### 8.5 The seed representation

An implementation with typed handles needs a seed that can hold all three kinds: three
lists, or one list of a tagged handle type. **tagged-only**, **faces** and
**faces-keep-edges** read all three kinds, and **edges** reads edges and verts (§1). Split
needs the mixed form for the **faces** context ([`SPLIT.md`](SPLIT.md) §3.3). A list of one
kind is enough for **verts**, **edges+faces** and **faces-only**, and for a caller of the
others that names one kind.

---

## 9. Why delete has no merge step (contrast with dissolve)

It is worth stating explicitly, because the operator name invites the confusion:
**delete is not a dissolve.** Dissolve-faces takes a region and produces a single
*merged* face whose perimeter is the union of the inputs' perimeters; the
interior shared edges are removed and the surrounding surface closes up over the
gap. Delete's **faces** context takes the *same* region and produces a *hole*:
the faces are gone, the solely-owned boundary is gone, and the surrounding
surface now has an open edge where the region used to be. No new face is created;
no perimeter is unioned; no customdata is interpolated.

The two operators *do* share the **faces**-context cleanup, but the shape of that
sharing is narrower than it looks and is easy to misremember. Dissolve-faces does
**not** delete its merged-away input faces: they die as *collateral* of the
merge's own edge and vertex kills
([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.2), and no delete is involved. Its
**faces**-context delete exists solely to mop up the faces the merge's cascade
**did not reach** — the *survivors* of
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.4 — and on most inputs there are
none and the delete is never invoked. What makes delete usable for that mop-up is
this section's keep-alive rule (§4.2), applied **at delete time to whatever faces
are actually left** — which is not the same as "the survivor's edges are all
still in use". A survivor's perimeter edges lie on the freshly-minted merged
face, so §4.2's edge rule spares them and only the redundant face header goes.
But a survivor's *keep-alive* edges were spared by the merge on the strength of
faces outside **that region**, and another region of the same dissolve call may
since have consumed them; such an edge can reach the delete with **no faces at
all** on it. §4.2's rule then removes it — correctly, and this is the only reason
dissolve-faces does not strand wire edges. See
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §5.2 for the fixture. The lesson is
general: **the faces context's keep-alive is evaluated against the live mesh at
the moment it runs**, never against a caller's stale belief about what needs
what.

---

## 10. Per-region outcome summary

For a seed of `n` faces forming a single connected patch, partition the patch's
boundary edges into two classes: `b` **shared** boundary edges (each still on at
least one surviving face's radial cycle) and `i` **interior / solely-owned**
boundary edges (every face on their radial cycle was seeded). The `b` shared
edges always survive — that is the §4.2 keep-alive — so only the `i` class is
ever at risk.

For **faces-keep-edges** alone, sub-divide `i` by the edge's *current* radial
count, measured on the live mesh before any deletion (§5.2): let `i_wire` be the
solely-owned edges that are *already* boundary edges at op time (radial cycle
length 1 — the seeded face is their sole user and they had no second face to
begin with), and `i_int = i − i_wire` the solely-owned edges that are currently
radial-2 (both their faces seeded) and would only *become* boundary once the
region is gone. **faces-keep-edges** spares `i_wire` and still removes `i_int`;
plain **faces** removes all of `i`.

| Context | Δ faces | Δ edges | Δ verts |
|---|---|---|---|
| **faces-only** | −n | 0 (all `b + i` kept) | 0 |
| **faces** | −n | −i (the `b` shared edges kept) | −(verts left with no surviving edge) |
| **faces-keep-edges** | −n | −i_int (the `b` shared edges and the `i_wire` already-boundary edges kept) | −(verts left with no surviving edge) |

The natural scaffold pair seeds an interior patch — one whose every boundary
edge is *shared* with a surrounding face (`b` = the whole outer ring) so the
patch's only at-risk geometry is its own interior cross-edges and the single
vert they meet at:

- **faces** on a 2×2 interior block of a 5×5 face grid: the four block faces die;
  the block's four **interior cross-edges** (the edges between adjacent block
  faces, each with both radial faces seeded — the `i` class) die; the block's
  **outer-ring** edges (the `b` class, each shared with a surrounding grid face)
  survive via the §4.2 keep-alive; and the single **interior centre vert** where
  all four cross-edges meet — having no surviving incident edge — goes loose and
  is killed in the vert sweep. The block's outer-ring verts each keep a surviving
  ring edge (1c) and stay. Net: −4 F, −4 E (the four cross-edges), −1 V (the
  centre).
- **faces-only** on the *same* seed: only the four block face headers go; *every*
  edge and vert — the four interior cross-edges and the centre vert included —
  stays standing as wire. Net: −4 F, 0 E, 0 V. This is the contrast pin: it
  asserts the interior geometry survives under faces-only exactly where it dies
  under faces.

These two share an input and a fixture and differ only in the context int, which
is the contrast-pair shape the parity matrix calls for.

---

## 11. Complexity

Both face-seeded modes are linear in the mesh size touched. **faces-only** is one
kill-safe face sweep: O(F). **faces** is three mesh-wide mark passes (O(V + E +
F) each, dominated by the per-face loop walks, so O(total loops)) plus the
three-phase sweep (O(F + E + V)). No per-element search, no priority queue, no
fixed-point iteration — delete is the cheapest member of its neighbourhood of
operators, which is part of why it is the cleanup primitive of choice.

---

## 12. Inverse

Delete has no inverse in the Euler-operator sense — it destroys information
(killed elements and their attributes are gone). The closest practical inverse is
to have *duplicated* the geometry before deleting (the **duplicate** operator) and
to re-link the copy, but that is a caller-level undo strategy, not a property of
delete itself.
