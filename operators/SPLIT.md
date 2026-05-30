# Split

This document describes the **split** operation: BMesh's "tear a selection
loose" tool. Split takes a selection — any mixture of verts, edges, and faces
named in a single buffer — and replaces it, in place, with a **topologically
disjoint copy** of itself. The selected region is detached from the geometry it
used to share boundary with: where the selection met the rest of the mesh, the
two now part along a seam, each side holding its own private copy of the former
shared verts and edges.

Split does almost no work of its own. It is a thin composition of two operators
this firewall already documents in full:

1. **Duplicate** ([`DUPLICATE.md`](DUPLICATE.md)) — clone the selection's
   closure into a fresh, disjoint, coincident copy, recording the
   correspondence maps.
2. **Delete** ([`DELETE.md`](DELETE.md)) — remove the *originals* with the
   **faces** context, so the clone is left standing where the selection used to
   be, now sharing nothing with the surrounding mesh.

The slogan is: **split = duplicate the closure, then delete the originals.**
Everything subtle about split is inherited from those two halves; the only
genuinely split-specific logic is (a) an optional pre-pass that widens what
counts as "the originals to delete" (the `use_only_faces` flag, §4), and (b) a
small fix-up of the boundary correspondence map after the source side is gone
(§5). This document develops both and pins the element-count deltas and the
edge-case taxonomy, but defers the closure walk, the customdata copy, the
correspondence maps, and the delete contexts to the two underlying chapters
rather than re-deriving them.

---

## 1. Parameters and output slots

Split takes the same mixed-type input buffer as duplicate, plus one flag:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `geom` | mixed element set (verts ∪ edges ∪ faces) | (required) | The selection to tear loose. Read by element kind and routed through duplicate's closure walk ([`DUPLICATE.md`](DUPLICATE.md) §3): a face implies its edges and verts, an edge implies its endpoints. The caller need not name the implied lower elements. |
| `dest` | mesh pointer | none (same mesh) | Optional destination mesh, forwarded to duplicate's `dest` slot ([`DUPLICATE.md`](DUPLICATE.md) §8.5). When null, the clone lands in the *same* mesh as the source (the in-place tear, which is the case this document develops and the only one a loopmesh consumer needs today). When set, the clone lands in a different mesh and the originals are still deleted from the source. |
| `use_only_faces` | bool | `false` | When set, the original-removal also sweeps up the **orphaned extremities** the default path leaves behind — the endpoints of a torn wire edge, and any vert whose every edge was torn — so *nothing* of the selection's loose geometry survives. See §4. When clear (the default), the **whole** input `geom` is still flagged for removal (every named vert, edge, and face — §3.3), so a *named* loose wire edge or loose vert is itself deleted; only the verts the faces-context cascade never reaches (an unnamed endpoint of a named wire edge) are spared, surviving as orphaned loose verts. |

Split emits a reduced version of duplicate's output family:

| Output | Type | Contents |
|---|---|---|
| `geom.out` | mixed element set | The **clone** elements — the new disjoint copy. This is copied verbatim from duplicate's `geom.out` ([`DUPLICATE.md`](DUPLICATE.md) §1). It is the headline output: "the split-off piece". |
| `boundary_map.out` | edge→edge map | The frontier-edge correspondence, *but with a key fix-up* (§5): for a frontier edge whose **source** edge was deleted (it was solely owned by the selection), the entry uses the **clone** edge as both key and value, since the source key no longer exists. For a frontier edge whose source survived (shared with an unselected face), the entry is the ordinary `source → clone` couple. |
| `isovert_map.out` | vert→vert map | Copied verbatim from duplicate's `isovert_map.out` ([`DUPLICATE.md`](DUPLICATE.md) §6.2) — the isolated selected verts mapped to their clones. |

Note what split **drops** relative to duplicate: there is no `geom_orig.out`
(the originals are about to be deleted, so echoing them back is pointless), and
the full bidirectional `vert_map` / `edge_map` / `face_map` are **not** exposed
as split outputs. The per-kind maps are still computed *internally* (duplicate
produces them, and split reads `face_map` once — §3 — to keep the active face
pointing at a live element after the source face is killed), but split only
re-exposes the two filtered frontier maps a stitching consumer needs.

There is no separate "delete context" parameter. The original-removal context is
fixed at the **faces** context (§4); `use_only_faces` is the only knob that
changes it, and it changes it by *widening the delete set* rather than by
selecting a different context enum.

---

## 2. The structural picture

For a selection of two adjacent quads `A` and `B` sharing edge `e` inside a
larger grid, split tears `{A, B}` away from their neighbours along the
selection's outer perimeter:

The surrounding grid keeps its 3-column shape (now with a 2-cell hole where the
selection used to be); the 2-quad clone `{A', B'}` is drawn displaced to the
right purely to make it legible — it is in fact *coincident* with the hole (cf.
[`DUPLICATE.md`](DUPLICATE.md) §2's offset convention).

```
   before (A, B selected inside a grid):     after split (A, B torn loose):

                                             surrounding grid       clone
                                             (3 cols, hole)      (coincident,
                                                                  drawn offset)
   +----+----+----+                          +----+    +              +----+----+
   |    | A  | B  |                           |    |                   | A' | B' |
   +----+----+----+              =====>       +----+    +              +----+----+
   |    |    |    |                            |    |    |    |
   +----+----+----+                           +----+----+----+

   A, B share edge e with                     The grid is left with a 2-cell
   the surrounding grid faces                 open hole; A', B' still share
   along their outer perimeter                their own clone of e (interior
                                              to the copy) but the seam where
                                              A, B met the grid is now an open
                                              boundary on both sides
```

The clone `{A', B'}` is a faithful disjoint copy (duplicate's contract): `A'`
and `B'` still share *their* clone of the interior edge `e` (it was interior to
the selection, copied once, radial-2 in the copy — [`DUPLICATE.md`](DUPLICATE.md)
§3.4 / §6.1), but every edge on the selection's *outer* perimeter is now an open
boundary edge on the clone, because the surrounding grid faces were not copied.
On the original side, the surrounding grid keeps every edge it shared with an
unselected face (the **faces**-context keep-alive, [`DELETE.md`](DELETE.md)
§4.2), so the grid is left with an open boundary exactly where the selection
used to weld onto it.

The net effect is a *seam*: a curve that was one set of edges (shared between
selection and surroundings) becomes **two** coincident sets — one on the clone,
one on the surroundings — no longer welded. That seam is precisely what
`boundary_map.out` enumerates (§5).

For an **isolated** selection (no shared boundary with anything unselected — e.g.
the whole connected component, or a free-floating patch), split is observably a
**no-op on topology**: duplicate makes a coincident copy, then delete removes the
original, and the mesh is left with a single copy in the same place. The element
*identities* change (every element is a fresh clone) but the canonical form is
unchanged. This is the degenerate case worth keeping in mind: split only
*observably* does something when the selection has a boundary shared with
unselected geometry.

---

## 3. The algorithm

Split runs three steps. Two of them are whole operators documented elsewhere;
the third is the active-face fix-up.

### 3.1 Step 1 — duplicate the closure

Forward `geom` (and `dest`) to a **duplicate** sub-operator and run it
([`DUPLICATE.md`](DUPLICATE.md) §3). This produces:

- the clone elements (duplicate's `geom.out`),
- the bidirectional per-kind maps (`vert_map` / `edge_map` / `face_map`),
- the filtered `boundary_map` and `isovert_map`.

Nothing is deleted yet; at this instant the mesh holds *both* the originals and
the coincident clone. The originals are still flagged as the input selection.

### 3.2 Step 2 — keep the active face pointing at a survivor

A mesh tracks an "active face" (a UI/selection-model pointer). If the active
face is in the selection, it is about to be deleted in step 3, leaving the
pointer dangling. Split consults duplicate's `face_map` (the forward
`source → clone` direction) to find the active face's clone and re-points the
active face at it, so the active face survives the tear as the clone of the one
that was active before. This reads `face_map` once; it changes no topology and is
invisible to a topology-only canonical comparison. It is the *only* reason split
needs the full `face_map` that it does not otherwise re-expose (§1).

### 3.3 Step 3 — delete the originals (faces context)

Flag every element of the input `geom` (verts, edges, and faces) as
"to-be-deleted". This flags exactly the elements **named in the buffer**, not
their closure — a named loose wire edge and a named loose vert are themselves
flagged, but the *endpoints* of a named wire edge are **not** (they were neither
named nor implied by a selected face). If `use_only_faces` is set, widen that
flag set first (§4). Then delete the flagged originals with the **faces**
context ([`DELETE.md`](DELETE.md) §4): the flagged faces are killed, and any
boundary edge/vert *solely owned* by the flagged region is killed with them,
while any boundary geometry still shared with an unselected face is **kept**
(the §4.2 keep-alive).

Because the whole named buffer is flagged, a named loose wire edge survives both
of the faces-context keep-passes (nothing unflagged holds it) and is **deleted**
along with the faces — its original collapses and only the clone remains. The
one thing the default path does *not* reach is a vert that the faces cascade
never visits: the endpoint of a named wire edge is never flagged (the cascade
flags verts only through faces, and the keep-pass only spares — never adds —
verts of *un*flagged edges). Such an endpoint is left standing as an orphaned
loose vert, doubled with its clone. That orphan — not the wire edge — is the
only thing kept "doubled" by the default path, and it is exactly what
`use_only_faces` sweeps (§4).

The keep-alive is the load-bearing half of the tear. It is why the surrounding
mesh keeps its side of the seam: an edge shared between a selected face and an
unselected face has both on its radial cycle; the selected one is deleted, the
unselected one survives, so the edge survives — on the *original* side. The
clone, meanwhile, has its own private copy of that edge (made by duplicate),
which is now a boundary edge of the clone. So one shared edge becomes two: the
survivor on the grid, the clone on the torn-off piece.

The delete is run through the operator-flag variant of the delete context (it
operates on the elements split flagged, not on a fresh `geom` buffer), but the
**faces**-context semantics are exactly those of [`DELETE.md`](DELETE.md) §4:
conditional downward cascade with the shared-boundary keep-alive. A
pre-deletion callback runs the §5 boundary-map fix-up *before* any source edge
is freed, so the map can still read the source pointers.

### 3.4 Why faces and not faces-only

Split deletes the originals with **faces**, not **faces-only**, precisely
because it *wants* the conditional downward cascade: the solely-owned interior
edges and verts of the selection must go (they would otherwise be left as
dangling wire on the original side, duplicated uselessly), while the shared
boundary must stay (it still belongs to the surrounding mesh). **faces-only**
would leave every original edge and vert standing as wire — wrong for a tear.
The **faces** keep-alive is exactly the "delete what the region solely owned,
keep what it shared" rule split needs. See [`DELETE.md`](DELETE.md) §4.2 and §5.1
for the contrast.

---

## 4. `use_only_faces` — sweep the orphaned extremities

It is tempting to read the default path as "tear only the faces, leave the loose
geometry doubled". That is **wrong**, and the element-count deltas prove it. The
default path flags the *whole* named buffer (§3.3), so a **named** loose wire
edge and a **named** loose vert are themselves deleted — their originals
collapse and only the clones remain. What the default path leaves standing is
narrower: the **endpoints of a torn wire edge**, which the faces-context cascade
never flags (they are neither named nor held by a selected face). Those
endpoints survive as orphaned loose verts, each doubled with its clone.

`use_only_faces` says: don't leave even those orphaned extremities behind. It
widens the delete-flag set before step 3 so that a vert all of whose edges were
torn — and an edge all of whose faces were torn — is swept too. The widening
runs as two "solely-owned" passes over the **whole mesh**:

```rust
// Conceptual, run only when use_only_faces is set, after duplicate and
// before the faces-context delete. `flagged` is the to-be-deleted set,
// seeded with the whole input `geom`.

// (a) Flag every edge all of whose faces are themselves flagged — i.e.
//     an edge the selection solely owns (including a wire edge, which has
//     no faces at all and so trivially has "no unflagged face").
for e in mesh.edges() {
    let held_by_outsider = e.faces().any(|f| !flagged(f));
    if !held_by_outsider {
        flag(e);
    }
}

// (b) Flag every vert all of whose edges are now flagged — a vert the
//     selection solely owns. This is what catches the orphaned endpoint of
//     a torn wire edge: once (a) has flagged that edge, the endpoint has
//     "no unflagged edge" and is swept. (A *named* loose vert was already
//     flagged by the seed; a *clone* loose vert, having no edge, is caught
//     here vacuously.)
for v in mesh.verts() {
    let held_by_outsider = v.edges().any(|e| !flagged(e));
    if !held_by_outsider {
        flag(v);
    }
}
```

The two passes are the same "solely-owned" test the **faces** context computes
internally (§4 of [`DELETE.md`](DELETE.md)), lifted out and applied to the
*whole mesh* up front. Run whole-mesh, the passes catch what the face-seeded
cascade misses: a vert whose only edges were the torn wire edges (vacuously "no
unflagged edge") gets flagged, so the orphaned endpoints the default path leaves
standing are swept. Because the passes run *after* duplicate, they also range
over the freshly-made **clone** loose parts — a clone wire edge has no face and
a clone loose vert has no edge, so each is vacuously solely-owned and gets
flagged too. The net effect under the flag is that *all* of the selection's
loose geometry disappears: original endpoints, original named loose verts, and
even the clone's loose copies. (The face-bounded clone is untouched: its verts
and edges are held by the surviving clone face, so they fail the solely-owned
test.)

The flag is only ever *added*, never removed — the widening can only delete
more, never keep more. An edge or vert still held by an unselected, unflagged
*face* fails the test and is not flagged, so shared boundary is still spared
exactly as under the default. The difference between the two settings is
entirely about the selection's loose **extremities**, not its named loose
elements (which the default already deletes — §3.3):

- **Default (`use_only_faces = false`):** named loose wire edges and named loose
  verts are torn (their originals deleted, only the clone left), but the
  **endpoints** of a torn wire edge are spared and survive as orphaned loose
  verts — each doubled with its clone.
- **`use_only_faces = true`:** those orphaned endpoints are swept too, and so
  are the clone's own loose parts → the selection's loose geometry vanishes
  entirely, leaving only the face-bounded clone.

This makes the two settings a natural **contrast pair** on a fixture that mixes
a face with a loose edge and/or loose vert: same selection, same duplicate,
differing only in whether the orphaned extremities (and clone loose parts) are
swept. The observable discriminator is the *vert count* — the default keeps the
spared endpoints (net `+2 V` on the §7 fixture), the flag sweeps them along with
the clone loose parts (net `−3 V`). See §7.

---

## 5. The `boundary_map.out` key fix-up

Duplicate's `boundary_map` is keyed `source_edge → clone_edge` for every
frontier edge ([`DUPLICATE.md`](DUPLICATE.md) §6.1). After split deletes the
originals, some of those **source** keys no longer exist — specifically the
frontier edges the selection *solely owned*, which the **faces**-context delete
just freed. A map entry whose key is a freed element is unusable (and unsafe to
hand back).

Split fixes this with a pre-deletion callback that rewrites the map as it copies
it from duplicate's output to split's output:

```rust
// Conceptual, run BEFORE the faces-context delete frees any source edge,
// so the `flagged`/`source` pointers are still live to test and read.
for (source_edge, clone_edge) in dupe.boundary_map.iter() {
    let key = if flagged(source_edge) {
        // The source edge is about to be deleted (solely owned by the
        // selection). Its key would dangle, so use the clone as BOTH key
        // and value: a self-map the consumer can detect as "source gone".
        clone_edge
    } else {
        // The source edge survives (shared with an unselected face), so
        // the ordinary source -> clone correspondence stays valid.
        source_edge
    };
    split.boundary_map.insert(key, clone_edge);
}
```

So `boundary_map.out` has two kinds of entry after split:

- **Surviving-source frontier edge** (shared with an unselected face, kept by
  the keep-alive): `source_edge → clone_edge`. The consumer can find both sides
  of the seam — the survivor on the surrounding mesh and the clone on the torn
  piece.
- **Deleted-source frontier edge** (solely owned by the selection, freed by the
  delete): `clone_edge → clone_edge`. A self-map. The source side of the seam
  no longer exists (there was no unselected face to keep it), so the map points
  at the clone for both, and the consumer detects "the original is gone" by the
  key equalling the value.

The `isovert_map.out` deliberately gets **no** such fix-up — and this asymmetry
with `boundary_map` is a real behavioural choice, not an oversight. Like
duplicate's other maps it is a forward, **source-keyed** map,
`source_vert → clone_vert` ([`DUPLICATE.md`](DUPLICATE.md) §6.2), and split
copies it **verbatim** from duplicate's output *before* the delete runs. The
copy therefore captures each couple as `source_vert → clone_vert` with the
original source vert as the key.

The consequence shows up whenever the source of an isovert couple is deleted —
which, for a **named** loose vert, happens under **either** flag setting (the
default already flags the whole named buffer, §3.3; `use_only_faces` additionally
sweeps the clone's loose vert). The isolated selected vert's **source** is
deleted by the **faces** delete — exactly the situation that would strand a
solely-owned frontier edge's `boundary_map` key. But because the isovert copy
already happened and is **not** revisited by the pre-deletion callback, the
deleted source's key is **left in place as a dangling key**: the
couple stays `source(dead) → clone`, *not* rewritten to `clone → clone` the way
the boundary map's deleted-source branch is. The key is a freed pointer that
must never be dereferenced; it remains distinct from the value (the live clone),
so the couple is never a self-map. A consumer reaches the surviving clone
through the **value**, and detects "source gone" by the entry's source no longer
being a live element (or by reconciling against `geom.out`) — *not* by the
key-equals-value test that flags a deleted-source `boundary_map` entry.

This split between the two maps is intentional: the boundary map exists to let a
stitching consumer walk *both* sides of an edge seam, so a stranded edge key is
actively worth rewriting to the clone; the isovert map only ever needed to name
the free-floating clone *point*, which the value already does, so the cheaper
verbatim copy is kept and the dangling source key is tolerated rather than
fixed. (The per-kind `vert_map` / `edge_map` / `face_map` are not re-exposed at
all, so their own now-dangling source keys never escape the operator.)

The boundary-map fix-up is therefore the single map-rewriting subtlety split
adds on top of "duplicate then delete". It exists so a downstream stitching
consumer (mirror, symmetrize, a UI seam walker) can always reach the clone side
of an *edge* seam through `boundary_map`, even where the original side was torn
away entirely; the isovert map reaches its clone side through the couple value
and needs no rewrite.

---

## 6. Element-count deltas

Let the selection's **closure** ([`DUPLICATE.md`](DUPLICATE.md) §3) contain `Vc`
distinct verts, `Ec` distinct edges, and `Fc` faces. Duplicate adds exactly that
many clones (it is purely additive — [`DUPLICATE.md`](DUPLICATE.md) §2):

```
after duplicate:   +Vc verts, +Ec edges, +Fc faces   (the clone)
```

The delete then removes the originals under the **faces** context. Partition the
selection's boundary the same way [`DELETE.md`](DELETE.md) §10 does:

- All `Fc` selected faces are deleted.
- A selected edge is deleted iff it is **solely owned** by the selection — every
  face on its radial cycle was selected. A **named wire edge** (no faces at all)
  qualifies vacuously and is deleted under **either** flag setting (the whole
  named buffer is flagged — §3.3); `use_only_faces` does not change this. Call
  that count `Ed`. The shared boundary edges (`Ec − Ed`, each still on a
  surviving unselected face) are **kept**.
- A **named** selected vert is deleted under either setting (it is in the flagged
  buffer). An **unnamed endpoint** of a torn wire edge is the subtle case: under
  the default it is **kept** (orphaned, doubled with its clone — the faces
  cascade never flags it), and only under `use_only_faces` is it swept by the §4
  pass (b). Call the total deleted-vert count `Vd`. The shared boundary verts
  (`Vc − Vd`, each held by a surviving face) are always kept; the orphaned
  endpoints are the verts whose kept/swept status flips with the flag.

So the original-side delta is `−Fc faces, −Ed edges, −Vd verts`, and — adding the
duplicate's `+Vc / +Ec / +Fc` clone — the overall split delta is:

```
net change:   +(Vc − Vd) verts,  +(Ec − Ed) edges,  +0 faces
              (clone added, solely-owned originals removed, shared kept)
```

Note the **face** term: every selected face is deleted on the original side and
exactly one clone face replaces it, so the net face change is always `+Fc − Fc =
0`. Split never changes the face count (it only re-identifies which face objects
exist) — a fact the `Fixture::grid_3x3_faces` interior-tear scaffold confirms
against the BMesh oracle (face count unchanged at 9). Only verts and edges shift,
and only by the *shared* boundary the surroundings keep.

Two limiting cases make this concrete:

- **Fully isolated selection** (no shared boundary — the whole component, or a
  free-floating patch). Every closure edge and vert is solely owned, so
  `Ed = Ec` and `Vd = Vc`. The net change is `+0 V, +0 E, +0 F`: split is a
  topological no-op (the clone exactly replaces the deleted original in the same
  place; only identities change). §2.

- **Interior selection** (every boundary edge shared with an unselected face — a
  patch torn from the middle of a larger mesh). No boundary edge or vert is
  solely owned, so `Ed = 0` everywhere except the selection's *internal* edges
  (which are interior to the selection, hence solely owned, hence deleted on the
  original side but those don't touch the surroundings). Concretely the net
  change adds the clone's full boundary as new geometry while leaving the
  surrounding mesh with an open seam — the surroundings lose nothing (no
  surrounding face is touched) but the selection's own original faces and
  solely-owned interior are removed and replaced by the disjoint clone.

For a single quad torn from the interior of a grid (all four perimeter edges
shared): `Vc = 4, Ec = 4, Fc = 1`; none of the four perimeter edges is solely
owned (each borders a surrounding face), so `Ed = 0, Vd = 0`. Net:
`+4 V, +4 E, +0 F` — the clone quad is added whole (its four new verts and four
new boundary edges), the original quad's face is removed (offsetting the clone
face, so face count holds) but its four shared edges and corners are kept (now
bordering the grid's new open boundary), and the grid is left with a quad-shaped
hole that the clone sits coincident inside.

---

## 7. Edge cases and A/B taxonomy

The following cases have well-defined behaviour. Most are inherited directly from
duplicate (the clone half) and delete-**faces** (the removal half); the
split-specific ones are `use_only_faces` and the boundary-map fix-up.

- **Single quad, isolated (the whole mesh).** Duplicate makes a coincident
  copy; the **faces** delete removes the original quad and its four solely-owned
  edges and corners. Net `+0/+0/+0` — a topological no-op (§2 / §6). The minimal
  identity-only split. Pins that split degenerates to a no-op when nothing is
  shared.

- **Single quad torn from a grid interior.** The headline tear: the four
  perimeter edges are shared with surrounding faces, so they are kept on the
  original side and the clone gets its own four boundary edges. Net `+4/+4/+0`
  (§6 — the clone face offsets the deleted original, so face count holds). The
  surrounding grid is left with a quad-shaped open boundary; the clone
  sits coincident in the hole. Pins the keep-alive seam and the
  surviving-source `boundary_map` entries (all four → `source → clone`).

- **Two adjacent selected faces.** The shared interior edge is copied once by
  duplicate (radial-2 in the copy, absent from `boundary_map` —
  [`DUPLICATE.md`](DUPLICATE.md) §3.4 / §6.1) and deleted on the original side
  (solely owned by the selection). The selection's *outer* perimeter is the
  frontier. Pins that the clone's two faces stay welded across their shared
  clone edge while the pair tears loose as one connected piece.

- **Selected face with a solely-owned boundary edge.** A perimeter edge of the
  selected face that borders *no* unselected face (e.g. the selection is a patch
  on the mesh's open boundary). Its source is deleted by the **faces** context,
  so its `boundary_map` entry is the **self-map** `clone → clone` (§5). Pins the
  deleted-source branch of the fix-up.

- **Selected loose wire edge, default `use_only_faces = false`.** Duplicate
  copies the wire edge and its two endpoints; the **named** wire edge is flagged
  with the rest of the buffer (§3.3) and **deleted** by the faces delete (it
  survives both keep-passes — nothing unflagged holds it). Its two **endpoints**,
  though, are never flagged (neither named nor held by a selected face), so they
  are **kept** — surviving as orphaned loose verts, each doubled with its clone.
  Result: the wire edge is *not* doubled (`+0 E` net), but the two endpoints are
  (`+2 V` net). Pins the default behaviour and is the contrast partner for the
  next case.

- **Selected loose wire edge, `use_only_faces = true`.** The §4 widening flags
  the orphaned endpoints (pass (b): once the wire edge is flagged, each endpoint
  has no unflagged edge) and also the clone's own loose wire and endpoints (each
  vacuously solely-owned), so the faces delete sweeps them all. Result: the
  selection's loose geometry vanishes entirely (`−3 V` net on the §7 fixture).
  This is the `use_only_faces` **blocks/fires contrast pair** with the previous
  case — same fixture, same selection, differing only in the flag — and is the
  natural pin for the `use_only_faces` row (see the matrix). The discriminator is
  the *vert count*: `+2 V` default vs `−3 V` flag-on.

- **Mixed selection (a face + a disjoint wire edge + a loose vert).** Routes
  through duplicate's three-kind pass ([`DUPLICATE.md`](DUPLICATE.md) §3). Under
  the default, the face is torn loose *and* the named wire edge and named loose
  vert are deleted (the whole named buffer is flagged — §3.3); what remains
  doubled is only the wire edge's two unnamed endpoints (orphaned loose verts).
  Under `use_only_faces`, those endpoints — and the clone's own loose parts — are
  swept too, leaving only the face-bounded clone. Pins the cross-kind
  interaction of the flag and the orphaned-endpoint discriminator.

- **`isovert_map` carry-through.** A selected loose vert's clone is recorded in
  `isovert_map`; split copies it verbatim (§5). A *named* lone loose vert has no
  endpoints to spare, so it is deleted on the original side under **either** flag
  setting (the default already flags it — §3.3; `use_only_faces` additionally
  sweeps the clone's loose vert). The clone is left as the sole survivor the map
  points at. Pins the isovert output and the source-keyed, no-fix-up key contract
  (§5).

- **Empty selection.** Duplicate is a no-op, delete is a no-op, all output slots
  empty. A whole no-op.

- **Active-face re-point.** If the active face is selected, split re-points it at
  its clone (§3.2). Topology-invisible; observable only through the active-face
  pointer, which a topology-only canonical comparison does not capture. Not a
  scaffold target under the current harness.

The two contrast axes worth A/B-pinning as **pairs**:

1. **`use_only_faces` on a face-plus-loose-edge fixture** — the loose-wire pair
   above. `split_use_only_faces_drops_loose_edge` (flag on → orphaned endpoints
   and the clone's loose parts swept; `−3 V` net) paired with
   `split_use_only_faces_zero_keeps_loose_edge` (flag off → named wire edge and
   loose vert still deleted, but the wire's two unnamed endpoints spared as
   orphaned loose verts; `+2 V` net). The discriminator is the *vert count*, not
   whether the named loose originals die — they die either way. The contrast is
   the whole point: without the `false` pin, a regression that always swept (or
   never swept) the orphaned endpoints still passes the single `true` assertion.

2. **Boundary-map key fix-up: shared vs solely-owned frontier** — the interior
   tear (all `source → clone`) paired with the boundary patch (a self-mapped
   `clone → clone` entry). Pins both branches of §5.

---

## 8. Equivalence and testing

Two split implementations are compatible if, for every selection and input mesh,
the post-split meshes are **isomorphic** per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md). The observable contract,
distilled from the two halves:

- **Clone topology** — exactly duplicate's contract
  ([`DUPLICATE.md`](DUPLICATE.md) §9): one clone vert per closure vert, one clone
  edge per closure edge, one clone face per selected face, internally stitched as
  the source region was.
- **Original-side removal** — exactly the **faces** context's contract
  ([`DELETE.md`](DELETE.md) §4.2): selected faces gone; solely-owned boundary
  gone; shared boundary kept.
- **Positions** — each clone vert at its source's exact position (duplicate moves
  nothing; equality is exact, no arithmetic).
- **Customdata** — each clone carries its source's attributes verbatim
  ([`DUPLICATE.md`](DUPLICATE.md) §4) — **only pinned if the canonical form
  captures the relevant layer kind** (the canonical-coverage caveat of
  [`DUPLICATE.md`](DUPLICATE.md) §9 applies unchanged; the project's
  `CanonicalMesh` captures vert/edge/face/loop CD on the position-sorted fast
  path).
- **`boundary_map.out`** — as a *set* of `(key, value)` couples, with the §5
  fix-up applied: surviving-source frontier edges as `source → clone`,
  deleted-source frontier edges as `clone → clone`. Map order is not part of the
  contract.
- **`isovert_map.out` / `geom.out`** — verbatim from duplicate.

What is **not** observable and must not be asserted: the internal endpoint order
of cloned edges, the iteration order of any output buffer, the exact element
indices of the clones, and the active-face pointer (a selection-model detail).

Because split is a strict composition, an implementation that already has a
parity-correct `duplicate` ([`DUPLICATE.md`](DUPLICATE.md)) and a parity-correct
`delete` **faces** context ([`DELETE.md`](DELETE.md) §4) reduces split to: call
the first, re-point the active face, run the §4 widening if `use_only_faces`,
call the second with the §5 boundary-map fix-up callback. The A/B surface to pin
is therefore small and mostly about the *composition* (the seam, the fix-up, the
flag) rather than re-pinning the two halves' internals.

---

## 9. Complexity

Split is the sum of its two halves, each linear in the touched region:

- Duplicate: O(closure verts + closure edges + selected loops)
  ([`DUPLICATE.md`](DUPLICATE.md) §10).
- The `use_only_faces` widening (when set): two mesh-wide passes, O(V + E) plus
  the per-element incidence walks, dominated by O(total incident loops).
- Delete (**faces** context): three mesh-wide mark passes plus the three-phase
  sweep, O(V + E + F) ([`DELETE.md`](DELETE.md) §11).
- The boundary-map fix-up: one pass over duplicate's `boundary_map`, O(frontier
  edges).

Total: linear in the mesh region the selection touches, with no search, no
geometric solve, and no fixed-point iteration. The only allocations are the two
sub-operators' buffers and the maps.

---

## 10. Inverse

Split has **no clean inverse**: it deletes information (the original elements and
their identities are gone, replaced by clones at the same place). It is *not*
duplicate's inverse — duplicate adds a clone and keeps the originals, split adds
a clone and deletes the originals, so "duplicate then delete-the-clone" is a
no-op while "duplicate then delete-the-originals" *is* split
([`DUPLICATE.md`](DUPLICATE.md) §11). The practical way to undo a split is the
same as for delete: rejoin the torn seam by welding the clone's frontier verts
back onto the surrounding mesh's kept boundary verts (a
[`WELD_VERTS.md`](WELD_VERTS.md)-style stitch keyed by `boundary_map`), which is
exactly the operation **mirror** / **symmetrize** perform in reverse when they
weld a reflected duplicate back at its seam.
