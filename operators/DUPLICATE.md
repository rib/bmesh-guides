# Duplicate

This document describes the **duplicate** operation: BMesh's foundational
geometry-cloning primitive. Duplicate takes a selection — any mixture of
vertices, edges, and faces named in a single buffer — and produces a fresh,
**topologically disjoint copy** of that selection *in place*, sharing nothing
with the originals. The originals are left entirely untouched. Every cloned
element carries a verbatim copy of its source's customdata, and the operator
hands back a family of correspondence maps that let a caller relate each new
element to the original it came from (and vice versa).

Duplicate is a low-glamour but structurally load-bearing operator. It does no
geometric surgery of its own — no splitting, no merging, no offsetting — yet it
is the clone half of several higher-level tools. **Split** is duplicate followed
by a delete of the originals; **spin** chains duplicate (or extrude) around an
axis; **mirror** and **symmetrize** duplicate a selection, reflect the copy, and
weld it back at the seam. So getting duplicate's element-routing, its
copy-once-per-shared-element discipline, and its correspondence maps exactly
right matters well beyond duplicate's own callers.

The operator's one real subtlety is **closure**: a face named in the selection
implies its edges and verts whether or not the caller also named them, and an
edge implies its endpoints. Duplicate walks that implied closure and copies each
implied element exactly once, no matter how many selected elements reach it.
Everything else — the maps, the customdata copy, the edge cases — follows from
that closure walk plus a per-element "have I already copied this?" ledger.

For the customdata copy machinery this operator leans on (a verbatim
per-element attribute copy, *not* an interpolation), see
[`../BMESH.md`](../BMESH.md) §10 and the `BM_elem_attrs_copy` anchor in
[`../BMESH_API.md`](../BMESH_API.md) §11. Unlike the dissolve / poke / inset
family, duplicate never *interpolates* — each clone is a byte-for-byte
attribute copy of its source, because each clone has exactly one source.

---

## 1. Parameters

Duplicate takes a single mixed-type input buffer and three flags:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `geom` | mixed element set (verts ∪ edges ∪ faces) | (required) | The seed selection. Each entry is read by its element kind and routed per §3. A face implies its edges and verts (its **closure**); an edge implies its endpoints. The caller need not name the implied lower elements — duplicate walks the closure itself. |
| `dest` | mesh pointer | none (same mesh) | Optional destination mesh. When null, the copy lands in the *same* mesh as the source (the in-place case, which is the one this document develops in full and the one every loopmesh consumer needs). When set, the copy lands in a *different* mesh; see §8.5. |
| `use_select_history` | bool | `false` | When set, each entry of the mesh's selection history is replaced by its clone, in the same order, and an entry that was not copied is dropped. The active face, if it was copied, is replaced by its clone too ([`../BMESH_API.md`](../BMESH_API.md) §9). When clear, neither changes. The flag does not change which elements are copied or their topology. Only meaningful in the same-mesh case. |
| `use_edge_flip_from_face` | bool | `false` | When set, the clone of an edge with exactly one face has its endpoints swapped if that face's loop on the edge starts at the edge's first endpoint (§7). |

Duplicate emits a rich set of output slots — far more than most operators,
because its job is partly to *report the correspondence* between source and
copy:

| Output | Type | Contents |
|---|---|---|
| `geom_orig.out` | mixed element set | A verbatim copy of the input `geom` buffer — the **original** elements, echoed back so a caller that consumed the input slot can still find the sources. No new elements; just the input re-exposed. |
| `geom.out` | mixed element set | The **new** elements — every cloned vert, edge, and face, hidden ones included. This is the headline output: "the duplicate". |
| `vert_map.out` | element→element map | A **bidirectional** vert correspondence: each entry maps a source vert to its clone *and* the clone back to its source (both directions are inserted). See §5. |
| `edge_map.out` | element→element map | The same, bidirectional, for edges. |
| `face_map.out` | element→element map | The same, bidirectional, for faces. |
| `boundary_map.out` | edge→edge map | The subset of `edge_map` for edges that are **boundary relative to the selection** — a cloned edge fewer than two of whose source faces are in the selection. This is the "seam" map a stitching consumer (split, mirror) uses to find where the copy meets the original. See §6. |
| `isovert_map.out` | vert→vert map | The subset of `vert_map` for **isolated** seed verts — verts named in the selection that touch *no* selected edge and *no* selected face, so their clone is a free-floating point. See §6.2. |

The three per-kind maps are bidirectional by construction (the operator inserts
both `src → dst` and `dst → src` for every element it copies). The
`boundary_map` and `isovert_map` are *uni*directional `src → dst` subsets,
filtered by the selection-relative classification of §6.

There is no boolean to disable the customdata copy — the copy always happens,
verbatim, on every cloned element. There is no "copy-loose-only" or
"faces-only" filter on `duplicate` itself; that filtering belongs to **split**'s
`use_only_faces` slot, which post-processes duplicate's output rather than
changing what duplicate copies.

---

## 2. The structural picture

Duplicate makes a disconnected twin of the selection. For a selection of a
single quad face `f` with corners `v0..v3` and perimeter edges `e0..e3`:

```
   before (one quad selected):        after (quad + its disjoint clone):

   v3 --------- v2                     v3 --------- v2       v3'--------- v2'
   |            |                      |            |        |            |
   |            |                      |     f      |        |     f'     |
   |     f      |          =====>      |            |        |            |
   |            |                      |            |        |            |
   v0 --------- v1                     v0 --------- v1       v0'--------- v1'

   1 face, 4 verts, 4 edges           original untouched     a full disjoint
                                                              copy alongside it
```

The clone `f'` shares **nothing** with `f`: new verts `v0'..v3'` (at the *same
positions* as `v0..v3`, so the copy is geometrically coincident with the
original — duplicate does not move anything), new edges `e0'..e3'`, a new face
`f'`. The two quads occupy the same space but are topologically independent: the
clone's perimeter edges are radial-1 (one face, the clone) exactly as the
original's were before any neighbour, and no edge of the clone appears in any
disk or radial cycle of the original.

For a selection of `n` faces / `m` edges / `k` isolated verts, the surgery
yields:

- **+(copied verts)** — one new vert per *distinct* source vert in the closure
  of the selection (counted once even if reached through several selected
  elements).
- **+(copied edges)** — one new edge per *distinct* source edge in the closure.
- **+(copied faces)** — one new face per selected face.

and **removes nothing**. Duplicate is purely additive. The disk cycle of every
original vert is unchanged; the radial cycle of every original edge is
unchanged; no original loop is touched. All the new topology lives in fresh
elements that reference only each other.

The geometric coincidence (clone at the same coordinates as the source) is
intentional and is what makes duplicate composable: split deletes the source so
the clone stands alone where the source was; mirror reflects the clone off the
coincident position; spin rotates each clone away from the last. The caller is
expected to move the clone afterward via the `geom.out` buffer.

---

## 3. Element-kind routing and the closure walk

The input is a single buffer carrying verts, edges, and faces together. Each
element is routed by its kind, but the routing is not independent per kind —
the three passes share one **vert ledger** (source vert → clone) and
one **edge ledger** (source edge → clone) so that an element reached
through several selected elements is copied exactly once.

The operator runs three passes in a fixed order. The order matters because a
later pass relies on the ledgers the earlier passes filled.

Each pass takes its named elements in the storage order of the source mesh, not in the order
the caller names them. For each one it makes the clones that are still missing:

- for an edge, its first endpoint, its second endpoint, then the edge;
- for a face, its corners in loop order from the first loop, then its edges in the same
  order, then the face.

Each clone takes the next free slot of its kind in the destination mesh
([`../BMESH.md`](../BMESH.md) §3). In a mesh with no free slots the clones are therefore
stored in the order they are made.

### 3.1 Pass A — selected verts (with the isolation test)

Walk every vert named in the selection. For each one not already in the vert
ledger:

1. Copy it (create a clone at the same position, copy per-vert customdata, add
   `src → clone` and `clone → src` to `vert_map`, record `src → clone` in the
   vert ledger, tag the clone for the `geom.out` output buffer).
2. Decide whether the vert is **isolated within the selection**: does it touch
   any *selected* face, or (if not) any *selected* edge? If it touches neither,
   it is an isovert — record `src → clone` in `isovert_map` (§6.2).

The isolation test is what separates a free-floating selected point (which has
nowhere to be stitched) from a selected corner of a selected face (which the
face pass will reach anyway). The test reads the *source* element's incidence
against the selection flags, not the clone's.

### 3.2 Pass B — selected edges (closing endpoints first)

Walk every edge named in the selection. For each one not already in the edge
ledger:

1. **Close its endpoints.** For each endpoint vert not yet in the vert ledger,
   copy it now (same copy routine as pass A, minus the isolation test — an edge
   endpoint is by definition not isolated). This is the closure walk: a selected
   edge whose endpoints the caller did *not* name still gets its endpoints
   cloned, because an edge cannot exist without its verts.
2. Copy the edge itself: create a clone joining the two endpoint clones (looked
   up through the vert ledger), copy per-edge customdata, add both directions to
   `edge_map`, classify it for `boundary_map` (§6.1), record it in the edge
   ledger, tag the clone for `geom.out`.

### 3.3 Pass C — selected faces (corners first, then perimeter, then assemble)

Walk every face named in the selection. For each one, the work falls naturally
into three steps: clone the corner verts, then the perimeter edges, then
assemble the new face from them.

1. **Clone the corner verts.** For each corner vert of the face not yet in the
   vert ledger, copy it (same routine as pass B's endpoint copy). A corner the
   caller named explicitly, or that an earlier selected edge already reached, is
   skipped via the ledger.
2. **Clone the perimeter edges.** For each boundary edge of the face not yet in
   the edge ledger, copy it (same routine as pass B, including the `boundary_map`
   classification). A perimeter edge shared with another selected face, or named
   explicitly, is copied once.
3. **Assemble the new face.** Build the clone face: gather the clone verts and clone edges
   in the source face's loop-cycle order (looked up through the two ledgers),
   create the face, copy per-face customdata, copy each loop's customdata
   verbatim in loop order, add both directions to `face_map`, tag the clone for
   `geom.out`.

Because the face is built from clone verts and clone edges pulled out of the
ledgers, two selected faces that share an edge end up sharing the *clone* of
that edge — the clone region is internally stitched exactly as the source region
was. The ledgers are the entire mechanism: "look up the clone; if absent, make
it and record it."

### 3.4 Why the pass order is A → B → C

The order guarantees that by the time a face is built (pass C), every vert and
edge it needs already has a clone in the ledgers — either from an earlier pass
or from pass C's own vert/edge sub-passes. Running faces first would force the
face copy to create endpoint verts on the fly anyway, which is what the
sub-passes do; the explicit vert-then-edge-then-face ordering simply makes the
"create if absent" discipline uniform. The vert pass running *first overall* is
what lets the isolation test (§3.1) see a clean "this vert was named on its own,
before any edge or face reached it" signal — an isovert is precisely a
pass-A vert that no edge pass (B) or face pass (C) would have produced.

---

## 4. Customdata: verbatim copy, never interpolation

Every cloned element copies its source's customdata **verbatim**:

- **Cloned vert** — per-vert customdata block copied as-is from the source vert.
- **Cloned edge** — per-edge customdata block copied as-is.
- **Cloned face** — per-face customdata block copied as-is.
- **Cloned loop** — each loop of the clone face copies its source loop's
  per-loop customdata (UVs, vertex colours, etc.) verbatim, in loop order.

The material index, the stored normals and the flags (§4.1) are not in the block. They are
copied separately, so the remap does not affect them (§8.5.2).

This is the sharpest contrast with every face-splitting operator
([`POKE.md`](POKE.md) §6, [`INSET.md`](INSET.md) §10, the dissolve family):
those operators create a new element whose attributes must be *blended* from
several sources, so they interpolate. Duplicate's clone has exactly **one**
source — the element it is a copy of — so there is nothing to blend. The copy is
a straight attribute-block memcpy (modulo the layer-layout remap of §8.5 when
copying into a destination mesh with a different customdata layout).

Because the copy is verbatim, the clone carries its source's position, UVs, colours
and material index exactly.
A parity test that decorates the source with a UV layer and a material index can
assert the clone carries identical values — provided the canonical form captures
those axes (see §9).

### 4.1 Header flags

A clone takes every header flag of its source except selection:

| Clone | Taken from the source | Never taken |
|---|---|---|
| vertex | hidden, tag | selected |
| edge | hidden, seam, sharp, tag | selected |
| face | hidden, smooth, tag | selected, and selected in the UV editor |
| corner | tag | selected, and its vertex or edge selected in the UV editor |

The rule is the same for an element named in `geom` and for one the closure walk adds.
The source keeps all of its flags, so after duplicating a selection the originals are
selected and the clones are not.

These are the flags before the operator returns. An outermost run then does the selection
flush ([`../BMESH.md`](../BMESH.md) §6). In vertex mode it deselects an original edge or face
that was selected without its vertices. It selects no clone, because no clone vertex is
selected, and in edge mode no clone edge is.

Flags are copied into a `dest` mesh too. They are not customdata, so the layer plan of
§8.5.2 does not apply to them: a clone in a `dest` with no layers at all is still a seam,
sharp, hidden or smooth if its source is.

---

## 5. The per-kind correspondence maps

For each element it copies, duplicate records the correspondence in the matching
per-kind map — and it records it **both ways**:

```rust
// Conceptual, per copied vert (edges and faces are identical in shape):
fn copy_vert(src: VertRef) -> VertRef {
    let clone = create_vert_at(position_of(src));
    copy_vert_customdata(clone, src);
    vert_map.insert(src,   clone);   // forward:  source -> clone
    vert_map.insert(clone, src);     // backward: clone  -> source
    vert_ledger.insert(src, clone);
    clone
}
```

The bidirectionality means a consumer can ask "what is the clone of this source
vert?" *and* "what source did this clone come from?" against the same map. Split
uses the forward direction to move the active face to its clone before the
originals are deleted; mirror uses the forward direction to find each clone for the reflect
step.

The three maps (`vert_map`, `edge_map`, `face_map`) are populated for **every**
copied element of their kind — they are the complete correspondence, not a
filtered subset. The two filtered maps of §6 are subsets of these, selected by a
selection-relative classification.

A consumer should treat the maps' *contents* as the contract and their internal
ordering as unspecified — equivalence is by the set of `(src, dst)` pairs, not by
iteration order (per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)).

---

## 6. The boundary and isovert maps

These two maps classify cloned elements by their relationship **to the selection
boundary** — the frontier where the copied region meets geometry that was *not*
copied. They are what a stitching consumer (split, mirror, symmetrize) uses to
find the seam.

### 6.1 `boundary_map` — edges on the selection frontier

When duplicate copies an edge, it counts how many of that source edge's incident
faces are themselves *in the selection*. Call that count the edge's
**in-selection radial count**:

- **0** — a wire edge (no faces at all), or an edge none of whose faces were
  selected. The edge was named directly in the selection.
- **1** — a boundary edge of the selected region: exactly one of its faces is in
  the selection, so the copied region has an open edge here.
- **≥ 2** — an interior edge of the selected region: two or more selected faces
  share it, so the clone is fully surrounded within the copy.

An edge is added to `boundary_map` (as `source_edge → clone_edge`) **iff its
in-selection radial count is fewer than 2** — i.e. wire edges and
single-selected-face boundary edges, but *not* fully-interior edges. The
boundary map is therefore exactly "the edges where the copy is not internally
welded to a second copied face" — the frontier edges a stitch operation must
reconnect or reflect across.

```rust
// Conceptual, inside the edge copy:
let in_sel_radial = src.faces().filter(|f| selected(*f)).count();
let clone = create_edge(/* clone endpoints */);
// ... edge_map both directions, customdata copy ...
if in_sel_radial < 2 {
    boundary_map.insert(src, clone);   // frontier edge: record it
}
```

The "< 2, not exactly 1" threshold is deliberate: a wire edge (0 faces) is just
as much a frontier as a single-face boundary edge, because neither is welded to
a *second* copied face. The non-manifold case (≥ 3 faces, several selected) is
not specially handled — any count ≥ 2 means "interior enough", and the edge is
omitted from the boundary map. This is the one spot where duplicate makes a
coarse choice about non-manifold input; the threshold simply asks "is this edge
internal to the copied region (≥ 2 copied faces) or on its frontier (< 2)?"

### 6.2 `isovert_map` — selected verts with no selected incidence

When pass A (§3.1) copies a selected vert, it tests whether that vert touches
any *selected* face or any *selected* edge. If it touches **neither**, the vert
is **isolated within the selection** — its clone is a free-floating point with
no cloned edge or face attached — and it is recorded in `isovert_map` as
`source_vert → clone_vert`.

The isovert map is the vert-level analogue of the boundary map: it singles out
the cloned elements that have *no* higher-dimensional clone holding them, which a
stitching consumer must handle specially (there is no edge or face to reflect or
reconnect them through — they are just points).

A selected vert that *is* a corner of a selected face, or an endpoint of a
selected edge, is **not** an isovert: its clone is held by the cloned face / edge
and is reachable through `vert_map`. Unselected edges and faces do not count: a
named grid corner whose edges and faces are not selected is an isovert, although the source
itself is not loose.

### 6.3 How a consumer reads the two filtered maps

The two filtered maps exist for one reason: a consumer that copies a region and
then needs to *re-attach* the copy to (or reflect it off) the originals must
know **where the copy's frontier is**. `boundary_map` answers that for edges
(every frontier edge, with its source→clone correspondence) and `isovert_map`
answers it for the degenerate vert-only case. The fully-interior edges and the
face-or-edge-held verts are *not* on the frontier and so are absent from these
maps — a consumer never needs to stitch them, because they are already welded
within the copy.

This is why **split** can reuse duplicate wholesale: after duplicate makes the
copy, split deletes the originals and consults `boundary_map` to know which
clone edges were the frontier (and therefore which now-orphaned clone edges
correspond to deleted source edges — split rewrites those entries to be
self-mapping once the source is gone, since the source key no longer exists).

---

## 7. `use_edge_flip_from_face` — winding hygiene for the extrude composition

By default, a cloned edge's endpoint order (`v1`, `v2`) is copied directly from
its source edge. For most uses that is fine — endpoint order is an internal
detail, not observable topology. But there is one composition where it matters:
**extrude builds a wall off each frontier edge**, and the wall's winding depends
on the edge's endpoint order relative to the face it bordered. A duplicated
boundary edge whose face's loop starts at its first endpoint will, if extruded
directly, produce a wall with a flipped normal.

`use_edge_flip_from_face`, when set, fixes this at copy time: for a cloned edge
whose source edge is a **boundary edge** (exactly one face) and whose source
face's loop on that edge starts at `v1`, the edge's first endpoint, the clone's two
endpoints are swapped. If the loop starts at `v2`, the clone keeps the source's order.
The swap changes only the clone's internal `(v1, v2)` order — it does
*not* change which two verts the edge connects, nor any incidence — so it is
invisible to a topology-only canonical comparison but visible to a downstream
operator that reads endpoint order to choose a winding.

This flag is off by default and is only meaningful when the duplicate feeds an
extrude. Test it on the clone's stored endpoint order, with one source face that starts at the
first endpoint and one that starts at the second. A topology-only comparison cannot see the
flag.

### 7.1 The worked observability mechanism

The swapped endpoint order matters only if a later operator reads it. An extrude does so for
some edges:

- When the cloned edge still belongs to a cloned **face**, a region/face extrude
  derives the wall winding from the **face's loop direction**, not from the
  edge's `(v1, v2)` order. The swap is then overridden by the face context and
  produces no observable winding change.
- When the cloned edge is a **face-less wire**, an edge-only extrude has *no*
  face context to consult, so it falls back to the edge's `(v1, v2)` order to
  wind the wall. This is precisely the configuration the flag is designed for
  (the duplicated-edge extrude that motivated the flag), and it is the one where
  the swap becomes observable.

The selection that produces a face-less wire clone whose *source* still satisfies
the boundary precondition (`exactly one incident face`) is a **face's boundary
edge named *without* the face**. The source edge keeps its one face — so it is a
boundary edge and the §7 precondition can fire — but duplicate does not copy the
unselected face, so the clone is a lone wire.

Take a single quad with corners `s0` to `s3`. Edge `e` stores `s0` first and `s1` second, and the
quad's loop on `e` starts at `s0`, the first endpoint, so the flag swaps the clone's
endpoints. If the quad ran from `s1` to `s0`, the flag would change nothing. With `w0` and
`w1` the copies of `s0` and `s1`, the clone stores:

| The face's loop on `e` starts at | Flag clear | Flag set |
|---|---|---|
| `s0`, the first endpoint | `w0`, `w1` | `w1`, `w0` |
| `s1`, the second endpoint | `w0`, `w1` | `w0`, `w1` |

For the first row, with `h0` and `h1` the vertices extruded from `w0` and `w1`:

```
   select edge e only (NOT the quad face), then:
   duplicate(e)  ──►  clone wire edge e'  (face-less; source e is boundary)
   extrude_edge_only(e')  ──►  one wall quad off e'

   flag = false                      flag = true (swap fires)
   e' stores w0, w1                  e' stores w1, w0
   wall cycle:  w1 → w0 → h0 → h1    wall cycle:  w0 → w1 → h1 → h0
                (one orientation)                 (reversed orientation)
```

Both post-extrude meshes have **identical incidence and positions** — same verts,
same edges, same one wall face — and differ *only* in the wall face's directed
vertex-cycle order. So they compare:

- **equal** under the reflection-tolerant default canonicalisation (the flag is
  topology-invisible), and
- **unequal** under winding-sensitive canonicalisation (rotation-only face
  canonicalisation / signed normals), which is what exposes the flip.

No displacement of the lifted verts is needed: the winding is carried by the
wall face's cycle order itself, independent of whether the wall has non-zero
area. (Edge-only extrude leaves the lifted verts coincident with their sources,
so the wall is in fact zero-area until the caller displaces it; the cycle order
is still well-defined and is the signature that flips.)

The upstream, fully-deterministic cause is the clone edge's `(v1, v2)` order: with
the flag on it is the exact reverse of the flag-off order, while the endpoint
*set* is unchanged (the clone connects the same two positions either way). A
parity test can pin the flag either on that deterministic clone-edge-order axis
(robust, no coincident-vertex ambiguity) or on the post-extrude winding axis
(the end-to-end contract). See `bmesh-compat-tests/tests/op_duplicate_extrude_flip.rs`.

---

## 8. Edge cases

The following cases have well-defined behaviour and are worth calling out:

- **Isolated / loose seed vert.** A vert named in the selection with no incident
  edge or face: copied in pass A, recorded in `isovert_map` (§6.2). Its clone is
  a free-floating point at the same position. This is the minimal duplicate —
  one vert in, one vert out, one isovert-map entry.

- **Wire edge (face-less) selected.** An edge with no faces, named in the
  selection: copied in pass B, its two endpoints copied as part of the closure
  walk (§3.2). Its in-selection radial count is 0, so it lands in `boundary_map`
  (§6.1). The endpoints are *not* isoverts (they are held by the cloned wire
  edge), so they do **not** appear in `isovert_map`. The clone is a disjoint
  2-vert / 1-edge wire component.

- **Selected edge, only one endpoint also selected.** Irrelevant to duplicate's
  behaviour: the edge's closure copies *both* endpoints regardless of which the
  caller named (§3.2). Naming one endpoint, both endpoints, or neither alongside
  the edge produces the *same* clone (the ledger dedupes), differing only in
  whether the explicitly-named endpoint would have been an isovert had it been
  named *without* the edge — but since the edge reaches it, it never is. This is
  the closure rule doing its job: the caller cannot under-specify an edge's
  endpoints.

- **Face whose verts/edges aren't all individually selected.** The face's
  closure (§3.3) copies every corner vert and every boundary edge whether or not
  the caller named them. A selection of one face with none of its verts/edges
  named produces a complete clone of that face — verts, edges, loops, and all.
  The caller never needs to name a face's sub-elements; naming the face suffices.

- **Two selected faces sharing an edge.** The shared edge is copied once (the
  first face's edge pass creates it; the second face's edge pass finds it in the
  ledger and reuses it). The clone region is internally welded across the shared
  clone edge exactly as the source region was — the shared clone edge is radial-2
  in the copy. Its in-selection radial count is 2, so it is **absent** from
  `boundary_map` (it is interior to the copy). The region's *outer* perimeter
  edges (radial count 1) are the ones in `boundary_map`.

- **Two non-adjacent selected faces.** Each is copied independently; the two
  clones share nothing. The vert/edge ledgers never collide (the faces share no
  sub-element), so the result is two disjoint clone faces. Every perimeter edge
  of each (count 1) is a boundary-map entry.

- **Non-manifold seed edge (radial ≥ 3) with some faces selected.** The edge is
  copied once; its in-selection radial count is whatever number of its faces were
  selected. If ≥ 2 of them were selected, the edge is interior to the copy
  (absent from `boundary_map`); if < 2, it is a frontier edge (present). The
  clone edge's actual radial cycle in the copy holds only the *cloned* faces
  (those selected faces that were copied), not the unselected ones — duplicate
  copies only what was selected.

- **Empty selection.** The operator does nothing: `geom.out` is empty, all maps
  are empty, `geom_orig.out` is empty. A no-op.

- **Whole connected mesh selected.** Every vert, edge, and face is copied once
  via the ledgers; the result is a complete, disjoint, geometrically-coincident
  second copy of the mesh. Internal edges (radial-2) are absent from
  `boundary_map`; only the mesh's open-boundary / wire edges are present.

### 8.5 The `dest` (cross-mesh) case

When `dest` names a *different* mesh, the clones are born in **that** mesh
instead of the source mesh, and the verbatim customdata copy of §4 is replaced
by a **layer-layout remap**: the two meshes may declare their customdata layers
in a different order, or with different *sets* of layers, so the copy can no
longer assume a clone's attribute block has the same shape as its source's. This
is the one configuration where duplicate's copy machinery genuinely changes
shape; the closure walk, the maps, and the boundary/isovert classification do
not. The default (`dest` null) routes the clone into the source mesh and is the
identity special case of everything below — the only case a loopmesh consumer
needs today, and the one §1–§8 develop in full.

The `split` operator does **not** forward a `dest` slot here: its body never
reads `dest` and always clones into the source mesh ([`SPLIT.md`](SPLIT.md) §8).
A genuine cross-mesh tear is instead a **composition a consumer assembles by
hand** — a cross-mesh `duplicate(dest)` of the selection's closure (exactly the
mechanics this section describes) followed by a source-side **faces-context
delete** of the originals. The cross-mesh-duplicate machinery below is the half
that lands the clone in `dest`; the consumer pairs it with the delete itself.
[`SPLIT.md`](SPLIT.md) §8 derives that composition's split-specific details (the
boundary-map fix-up, the `use_only_faces` widening, the inert-slot pitfall).

#### 8.5.1 Two-mesh pass structure

The three-pass A→B→C closure walk of §3 runs **unchanged**. Only two things
move: *where* each created element is born, and *which* mesh the per-element
bookkeeping reads from.

- **All bookkeeping is source-side.** The selection membership, the per-element
  "already copied" ledger marks, the isolation test (§3.1), the in-selection
  radial count (§6.1) — every classification reads the **source** mesh's
  incidence and selection flags. They describe the source region and are local
  to it; the destination mesh plays no part in deciding *what* gets copied.
- **Every created clone is born in the destination mesh.** Each clone vert,
  edge, face, and loop is created in `dest`. The "new element" marker that
  distinguishes a clone from pre-existing geometry is set on the clone *in the
  destination mesh*.

The two ledgers (source vert → clone, source edge → clone) are keyed by
**source element identity** and store the destination clone as the value. This
is what makes the cross-mesh walk fall out for free: every lookup the walk
performs is "given this *source* endpoint / corner / perimeter edge, find its
one clone," and the answer is always a destination element. The ledger never
needs to know its key and value live in different meshes — it only ever maps one
source handle to one clone handle. Because a clone vert and a clone edge are
both destination elements, face assembly (§3.3) is well-formed cross-mesh: a
destination face is built from destination verts and destination edges, all
pulled from the ledgers.

**Output slots cross-mesh.** Four of the seven slots are unaffected; the
`geom.out` headline buffer is the one that changes:

- **`vert_map` / `edge_map` / `face_map`** — each entry now pairs a *source*
  handle with a *destination* handle. Cross-mesh, these maps are the **primary**
  way to enumerate the clones, since each carries the destination side of every
  copied element.

  **Directionality caveat — cross-mesh maps are forward-only on an index-keyed
  backend.** Same-mesh (§5) these per-kind maps are bidirectional: a single map
  can answer both `source → clone` and `clone → source`. That bidirectionality
  silently assumes element handles are **globally unique**, so the two directions
  never collide as keys — which holds when handles are global pointers. It does
  **not** hold for a backend whose handles are **per-mesh integer keys**: a clone
  born in an empty or low-population `dest` reuses the same low integer keys the
  source already uses, so a source handle and an unrelated clone handle can be
  *equal integers in different meshes*. A single `HashMap<K, K>` keyed by such a
  handle cannot store both directions cross-mesh without aliasing one onto the
  other. Cross-mesh, therefore, the correspondence maps are **forward-only**
  (`source → clone`); this is a complete clone enumeration (every copied element
  appears once as a value) and is the directionality a cross-mesh consumer should
  rely on. The in-place single-mesh maps stay bidirectional as ever (§5).
- **`boundary_map` / `isovert_map`** — `source → clone`, classification computed
  entirely source-side (§6), values are destination clones. Semantics
  identical to same-mesh.
- **`geom_orig.out`** — the input `geom` buffer echoed back; references source
  elements; unchanged.
- **`geom.out`** — assembled by scanning the **source** mesh for the
  clone-marker flag. Cross-mesh the clones carry that marker in the
  *destination* mesh, so the source scan finds nothing and **`geom.out` comes
  back empty**. This is deliberate: `geom.out` is a same-mesh convenience for
  "the new elements in *this* mesh." A cross-mesh caller reads the destination
  side of the per-kind maps to find the clones; it must not rely on `geom.out`.
  This is the single observable slot whose contents differ between the same-mesh
  and cross-mesh routings.

`use_select_history` (§1) is **same-mesh only** — the operator forbids it
cross-mesh, because the source and destination meshes carry independent
selection-history lists and there is no meaningful remap between them.

#### 8.5.2 The customdata layer-layout remap

Same-mesh, the source and destination customdata layouts are the *same* object:
a clone's attribute block is filled by a straight block copy at identical
offsets — the identity remap §4 already describes, with no name resolution and
no per-layer plan. Cross-mesh, the layouts can differ, so an attribute (say a
per-loop UV layer named `"UVMap"`) may sit at a different byte offset in the
destination's loop block than in the source's, or be missing from one side
entirely. The copy must therefore be mediated by a translation from the
source's block shape to the destination's.

Duplicate precomputes that translation **once per domain** — four small plans,
one each for the vert, edge, face, and loop blocks — *before* the closure walk
begins, and replays the relevant plan for every cloned element of that domain.
Building the plan once and replaying it is the whole performance point: a naive
alternative would re-resolve every layer by name for every element.

The plan is **destination-driven** and matches layers by **(type, name)**:

- Walk the **destination** mesh's layers for this domain. For each destination
  layer, look for a source layer of the **same type** *and* the **same name**.
  The (type, name) pair is the identity key — not the byte offset, not the
  layer's ordinal position. Two layers of the same type with different names do
  **not** match; same name, different type, do **not** match.
  - **Match found** → record a "copy from this source offset to this destination
    offset" step (a byte copy for a trivial layer, or the layer type's own copy
    routine for a layer whose values own heap data).
  - **No matching source layer** → record a "set this destination offset to the
    layer type's default" step. The clone gets a default-initialised value for a
    layer the source could not supply.
- A **source** layer with **no matching destination layer is never visited** —
  the walk is over destination layers — so its data is simply **dropped**: the
  clone has nowhere to put it.

```rust
// Conceptual: one plan per domain, built once before the walk.
struct RemapStep { src_offset: Option<usize>, dst_offset: usize, kind: LayerKind }

fn build_remap(src: &Layout, dst: &Layout) -> Vec<RemapStep> {
    dst.layers().map(|dl| {
        // identity is (type, name) — not offset, not ordinal position
        let src_offset = src.find(dl.layer_type, &dl.name).map(|sl| sl.offset);
        RemapStep { src_offset, dst_offset: dl.offset, kind: dl.layer_type }
    }).collect()
    // NB: a source layer absent from `dst` is never produced here -> dropped.
}

// Per clone element: replay the plan against the two blocks.
fn apply_remap(plan: &[RemapStep], src_block: &Block, dst_block: &mut Block) {
    for step in plan {
        match step.src_offset {
            Some(so) => copy_layer(step.kind, &src_block[so], &mut dst_block[step.dst_offset]),
            None     => set_default(step.kind, &mut dst_block[step.dst_offset]),
        }
    }
}
```

Per-domain copy contract under the remap:

- **vert / edge / face** — one block per element; the plan copies the matched
  layers and defaults the destination-only layers. It is still a **copy, never
  an interpolation** — duplicate has exactly one source per clone, so §4's
  copy-not-blend contract holds cross-mesh too; only the *offsets* are remapped.
- **loop** — the same, applied to each loop of the clone face in loop order,
  driven by the loop-domain plan.

The same-mesh path is the degenerate plan where every destination layer matches
a source layer at its own offset: every step is a copy, none is a default,
nothing is dropped — i.e. the identity, which is why the fast path collapses to
the direct block copy of §4.

The plans cover customdata layers only. BMesh stores these values on the element itself, so a
clone takes them from its source whatever layers `dest` has:

| Clone | Copied outside the plan |
|---|---|
| vertex | position, stored normal (§8.5.4), flags (§4.1) |
| edge | flags (§4.1), direction from first to second endpoint (reversed in the cases of §7) |
| face | material index, stored normal (§8.5.4), flags (§4.1), which corner is first |
| corner | flags (§4.1) |

An implementation may keep one of them in a layer, for example the material index or an edge's
seam. If `dest` lacks that layer, the implementation must add the layer before it copies a
value other than the default. Elements already in `dest` then read the default: material index 0, no seam.

#### 8.5.3 Cross-mesh edge cases

- **Empty / freshly-created destination.** A destination mesh that declares no
  layers for a domain yields an all-empty plan: the clone simply carries no
  attribute block for that domain. It keeps the values that are not layers, listed in
  §8.5.2. A face with material index 2 still has 2 in a new mesh, but its UVs are lost.
- **Destination already populated.** Clones are **appended** as brand-new
  destination elements; they never alias, reuse, or overwrite any existing
  destination element, and never alias a source handle. The destination's prior
  contents are untouched — duplicate is additive on the destination exactly as
  it is in place. Because the ledger only ever maps `source → fresh clone`, no
  lookup can return a pre-existing destination element.
- **Destination missing a source layer.** That layer's value is **dropped**
  from the clone — there is no destination slot to receive it. Duplicate does
  **not** grow the destination's layout to fit the source; the remap maps onto
  whatever the destination *already* declares. A caller that wants full fidelity
  must add the layer to the destination mesh *before* duplicating.
- **Destination has a layer the source lacks.** The clone's value for that layer
  is the layer type's **default**.
- **Partial layer overlap.** The clone carries the (type, name) intersection
  faithfully, defaults the destination-only layers, and drops the source-only
  layers — decided **independently per domain** (a UV layer present on both loop
  blocks is copied even if a vert colour layer is present on only one).
- **Interaction with `use_edge_flip_from_face`.** Orthogonal. The flip reads the
  *source* edge's boundary status and winding and swaps the *destination* clone
  edge's internal endpoint order (§7); it touches endpoint *order*, never
  attributes, so it composes with the remap without interference.

#### 8.5.4 Stored normals

A cloned vertex or face in `dest` has the stored normal of its source, as it was before the
call, even if that normal is out of date. Like a position, a stored normal is not a layer, so
the remap of §8.5.2 does not affect it.

The refresh on return ([`../BMESH.md`](../BMESH.md) §11.3) covers the source mesh only. The
normals in `dest`, those of the clones and those of the elements already there, are left as
they are. In place, source and destination are one mesh, so the clones' normals are refreshed.

---

## 9. Equivalence and testing

Two duplicate implementations are compatible if, for every selection and every
input mesh, the post-duplicate meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — the originals unchanged and
the clone a disjoint, coincident, attribute-identical copy of the selection's
closure. Specifically the observable contract is:

- **Topology of the clone** — one clone vert per distinct closure vert, one
  clone edge per distinct closure edge, one clone face per selected face, with
  the clone region internally stitched exactly as the source region (shared
  source edges → shared clone edges).
- **Positions** — each clone vert at its source's exact position (duplicate
  moves nothing; equality here is exact, not within a tolerance, because no
  arithmetic is performed).
- **Customdata** — each clone element's per-vert / per-edge / per-face / per-loop
  attributes equal to its source's, verbatim (§4). **This axis is only pinned if
  the canonical form captures it** — see the canonical-form note below.
- **Header flags** — each clone has its source's hidden, smooth, seam and sharp
  flags and is not selected; the originals keep theirs (§4.1). Compare them
  separately if the canonical form leaves them out.
- **The maps** — as *sets* of `(src, dst)` pairs: `vert_map` / `edge_map` /
  `face_map` bidirectional and complete; `boundary_map` exactly the
  in-selection-radial-count-< 2 edges; `isovert_map` exactly the no-selected-
  incidence verts. Map *order* is not part of the contract.

A comparison of the meshes as stored can also check:

- **Places** — the slot of each clone follows from the order in §3 and from which slots were
  free before.
- **Endpoint order** — a cloned edge stores its endpoints in its source's order, unless
  `use_edge_flip_from_face` swaps them (§7).
- **Buffer order** — `geom.out` lists the vertices, then the edges, then the faces, each in
  storage order. With free slots that can differ from the order they were made in.
  `geom_orig.out` keeps the caller's order.
- **Hidden clones** — the clone of a hidden element is hidden (§4.1) and is listed in
  `geom.out` like the others. This differs from split-edges, whose `edges.out` leaves hidden
  edges out ([`SPLIT_EDGES.md`](SPLIT_EDGES.md) §7).

The iteration order of a map is **not** observable and must not be asserted.

**Canonical-form note.** A scaffold that decorates the source with customdata
(UVs, a material index, a per-vert colour) to pin the §4 verbatim-copy contract
needs the canonical form to actually compare those attribute axes between the
two meshes' clone elements — otherwise the assertion only pins topology and the
attribute copy could silently diverge. Confirm
`bmesh-compat-tests/src/canonical.rs` captures the relevant layer kind before
relying on a decorated scaffold to pin §4; if it does not, either strengthen the
canonical form or add an explicit read-back assertion at the clone element (per
the project's canonical-coverage rule).

Strong A/B cases to cover (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`):

- **Single quad face.** The minimal face clone — pins the closure walk (all four
  verts + four edges copied from naming just the face), the four boundary-map
  entries (every perimeter edge radial-1), the empty isovert map, and the
  topology-disjoint coincident copy.
- **Single loose vert.** Pins the isovert path — one isovert-map entry, empty
  boundary map.
- **Single wire edge.** Pins the wire path — the edge in `boundary_map` (count
  0), both endpoints copied via closure, no isoverts.
- **Two adjacent faces sharing an edge.** Pins the copy-once-per-shared-edge
  ledger discipline and the interior-edge exclusion from `boundary_map` (the
  shared clone edge is radial-2, absent; the outer perimeter present).
- **Mixed selection (a face + a disjoint wire edge + a loose vert).** Pins the
  three-kind routing in one buffer — the face's closure, the wire edge's
  closure, and the isolated vert, each handled by its pass, with the maps
  partitioned correctly (face perimeter + wire edge in `boundary_map`, loose vert
  in `isovert_map`).
- **Quad with a UV layer and a material index.** Pins the §4 verbatim
  customdata copy (clone loops carry identical UVs; clone face carries the same
  material index) — *subject to the canonical-form coverage note above*.
- **Whole small mesh (e.g. a grid).** Pins the full-mesh copy and the
  interior-vs-boundary edge partition of `boundary_map` at scale.

---

## 10. Complexity

Duplicate is linear in the size of the selection's closure:

- One copy (constant-cost customdata block copy + a couple of map inserts) per
  distinct closure vert, per distinct closure edge, and per selected face.
- The per-face loop copy is O(corners) per face.
- The ledger lookups are O(1) amortised (hash maps keyed by source element).
- The boundary classification reads each copied edge's radial cycle once: O(edge
  radial length) per edge, summed to O(total selected loops).

Total: O(closure verts + closure edges + selected loops). No search, no
fixed-point iteration, no geometric solve. The only allocations are the output
buffers, the maps, and the two ledgers — all proportional to the closure size.
Duplicate is among the cheapest operators per element it touches, which is part
of why the higher-level tools lean on it as their clone primitive.

---

## 11. Inverse

Duplicate's inverse is to **delete the clone** (the `geom.out` buffer) with a
context that removes its closure — restoring the mesh to its pre-duplicate state,
since duplicate added only the clone and changed nothing about the originals.
This is exactly what **split** does *not* do (split deletes the *originals*, not
the clone), which is why split and duplicate are siblings rather than inverses:
duplicate + delete-the-clone is a no-op; duplicate + delete-the-originals is
split. See [`DELETE.md`](DELETE.md) for the delete contexts a clone-removal would
use, and [`DELETE.md`](DELETE.md) §12, which already notes "duplicate before
deleting" as the caller-level undo strategy duplicate underwrites.
