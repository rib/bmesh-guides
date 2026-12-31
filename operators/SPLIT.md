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
| `dest` | mesh pointer | none (same mesh) | A destination-mesh slot **declared on the operator but inert in this BMesh cut** — the `split` operator's body never reads it, so the clone is *always* born in the source mesh and `dest`, if set, is left untouched (see §8). A genuine cross-mesh tear is therefore not something the `split` operator performs; it is a **composition a consumer builds** out of a cross-mesh `duplicate` ([`DUPLICATE.md`](DUPLICATE.md) §8.5) plus a same-mesh faces-`delete`. §8 derives that composition's semantics (and documents the inert-slot pitfall). §1–§7 develop the same-mesh tear in full — the only case the `split` operator itself implements. |
| `use_only_faces` | bool | `false` | When set, the original-removal also sweeps up the **orphaned extremities** the default path leaves behind — the endpoints of a torn wire edge, and any vert whose every edge was torn — so *nothing* of the selection's loose geometry survives. See §4. When clear (the default), the **whole** input `geom` is still flagged for removal (every named vert, edge, and face — §3.3), so a *named* loose wire edge or loose vert is itself deleted; only the verts the faces-context cascade never reaches (an unnamed endpoint of a named wire edge) are spared, surviving as orphaned loose verts. |

Split emits a reduced version of duplicate's output family:

| Output | Type | Contents |
|---|---|---|
| `geom.out` | mixed element set | The **clone** elements — the new disjoint copy. This is copied verbatim from duplicate's `geom.out` ([`DUPLICATE.md`](DUPLICATE.md) §1). It is the headline output: "the split-off piece". |
| `boundary_map.out` | edge→edge map | The frontier-edge correspondence, *but with a key fix-up* (§5): for a frontier edge whose **source** edge was deleted (no unselected face uses it, as for every named wire edge), the entry uses the **clone** edge as both key and value, since the source key no longer exists. For a frontier edge whose source survived (shared with an unselected face), the entry is the ordinary `source → clone` couple. |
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

Forward `geom` to a **duplicate** sub-operator and run it
([`DUPLICATE.md`](DUPLICATE.md) §3). Note the sub-operator is driven with `geom`
only — split does **not** hand its own `dest` slot down to the duplicate (that
slot is inert, §8), so the duplicate runs same-mesh and the clone is born in the
source mesh. This produces:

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
originals, some of those **source** keys no longer exist: the frontier edges
that no unselected face uses. These are the edges that only selected faces use,
and every **named wire edge**, which has no face at all (§3.3). A map entry whose key is a freed element is unusable (and unsafe to
hand back).

Split fixes this with a pre-deletion callback that rewrites the map as it copies
it from duplicate's output to split's output:

```rust
// Conceptual, run BEFORE the faces-context delete frees any source edge,
// so the `flagged`/`source` pointers are still live to test and read.
// `flagged` is the final delete set: the named elements and the closure of the
// named faces, widened under use_only_faces, less what unselected faces use.
for (source_edge, clone_edge) in dupe.boundary_map.iter() {
    let key = if flagged(source_edge) {
        // The source edge is about to be deleted. Its key would dangle, so use the clone as BOTH key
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

- **Surviving-source frontier edge** (used by an unselected face, kept by
  the keep-alive): `source_edge → clone_edge`. This includes a named edge that
  only unselected faces use. The consumer can find both sides
  of the seam — the survivor on the surrounding mesh and the clone on the torn
  piece.
- **Deleted-source frontier edge** (used by no unselected face, freed by the
  delete): `clone_edge → clone_edge`, a self-map. This includes a named wire edge,
  even one that hangs from a face. The source side of the seam no longer exists (there was no unselected face to keep it), so the map points
  at the clone for both, and the consumer detects "the original is gone" by the
  key equalling the value.

`use_only_faces` does not change which edges are of which kind. It does delete the
clone of a wire edge as well (§4). The couple of a named wire edge is still there,
but its key and its value are then both the deleted clone and must not be read. The
same goes for the clones of wire edges and loose verts in `geom.out`, which is
copied before the delete.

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

## 8. The `dest` (cross-mesh) case

> **Inert-slot pitfall — read this first.** The `split` operator *declares* a
> `dest` destination-mesh slot, but in this BMesh cut its operator body **never
> reads that slot**: the internal duplicate sub-operator (§3.1) is driven with
> `geom` only, so the clone is **always born in the source mesh** no matter what
> `dest` is set to. Setting `dest` on a direct `split` invocation does **not**
> tear into another mesh — it is silently ignored, the clone lands in the source
> mesh exactly as in the same-mesh case (§1–§7), and the `dest` mesh is left
> untouched (empty, if it was empty). A genuine cross-mesh tear is therefore
> **not an operation the `split` operator performs**; it is a *composition a
> consumer assembles by hand*. The rest of this section derives the semantics of
> **that composition** — what a correct cross-mesh tear must do — so an
> implementor (e.g. a loopmesh `split_into`) can build it directly. It is **not**
> a description of any `dest`-carrying `split` call.

A genuine cross-mesh tear is the two-mesh decomposition split's own algorithm
already exposes (§3): run the clone half **into the other mesh** and the removal
half **in the source mesh**. Concretely the consumer composes:

1. a **cross-mesh duplicate** of the selection's closure into `dest`
   ([`DUPLICATE.md`](DUPLICATE.md) §8.5) — duplicate *does* honour its `dest`
   slot, so the clone is born in `dest`; then
2. an **ordinary same-mesh faces-context delete** of the original selection in
   the source ([`DELETE.md`](DELETE.md) §4) — plus the §4 `use_only_faces`
   widening and the §5 boundary-map fix-up, exactly as the same-mesh split runs
   them.

The same-mesh default (`dest` null) is the identity special case — the only one
a loopmesh consumer needs today, and the only one the `split` operator itself
implements — and §1–§7 develop it in full; this section re-derives only what
changes when the two halves land in different meshes, rather than deferring it by
reference to the duplicate guide.

The headline simplification: **cross-mesh, the source side of split is exactly a
faces-context delete and nothing else.** Same-mesh, the source mesh transiently
holds *both* the originals and a coincident clone after step 1, and step 3 must
be careful to free only the flagged originals while leaving the clone standing in
the hole (§3.3). Cross-mesh, the clone never enters the source mesh at all — it
is created in `dest` — so step 3 operates on a source mesh that holds only the
originals (plus whatever was already there). There is no coincident clone to
spare, no risk of the delete catching it, and no clone left behind in the source:
the source is left with a plain torn seam, observably indistinguishable from
running a faces-context delete of the selection directly.

### 8.1 How the three-step composition changes

The §3 steps map onto the two meshes as follows.

- **Step 1 — duplicate the closure (now cross-mesh).** The consumer runs the
  duplicate half with **its own `dest` slot set** (a `duplicate` call honours
  `dest` even though the `split` operator does not, §8 intro), so duplicate's
  cross-mesh routing fires ([`DUPLICATE.md`](DUPLICATE.md) §8.5): the A→B→C
  closure walk is unchanged and all of its bookkeeping (selection membership, the
  per-element copied ledger, the isolation test, the in-selection radial count)
  reads the **source** mesh, but every clone vert/edge/face/loop is created in
  `dest`, and the verbatim customdata copy of duplicate §4 is replaced by the
  per-domain **(type, name) layer-layout remap**
  ([`DUPLICATE.md`](DUPLICATE.md) §8.5.2). This is the step a hand-built
  cross-mesh tear must drive explicitly — it is *not* reachable by setting the
  `split` operator's inert `dest` slot.

- **Step 2 — active-face re-point (does not apply cross-mesh).** The same-mesh
  step re-points the source mesh's active face at *its clone* through duplicate's
  `face_map` (§3.2), so the active-face pointer survives the deletion of the
  original. Cross-mesh that is not well-formed: a mesh's active face must be one
  of *that mesh's* faces, and the clone is now a face of `dest`, not of the
  source. The source mesh cannot adopt a destination face as its active face, and
  the destination mesh's own active-face pointer is an independent piece of state
  the tear does not touch. So cross-mesh the re-point is simply skipped; the
  source's active face follows ordinary delete behaviour (it is cleared if it was
  among the deleted originals). This is topology-invisible either way (§3.2) and
  not a scaffold target under the current harness.

- **Step 3 — delete the originals (source-mesh faces context, unchanged).** Flag
  the input `geom` (and run the §4 widening first if `use_only_faces` — see §8.3)
  and delete with the **faces** context, *in the source mesh*. Because the source
  holds no clone, this is exactly the same-mesh faces-context delete with the
  coincident-clone complication removed. The keep-alive is identical: a frontier
  edge shared with an unselected source face survives on the source side
  (§3.3 / [`DELETE.md`](DELETE.md) §4.2); a solely-owned frontier edge is freed.
  The seam the source is left with is the same seam as in the same-mesh case —
  the only difference is that the hole is *empty* (the clone is in `dest`) rather
  than filled by a coincident copy. The pre-deletion §5 boundary-map fix-up still
  runs here, while the source frontier edges are still live to test and read
  (§8.2).

### 8.2 Output slots cross-mesh

Split's reduced output family (§1) behaves cross-mesh as the corresponding
duplicate slots do ([`DUPLICATE.md`](DUPLICATE.md) §8.5.1), with one slot going
empty and the two maps now spanning two meshes:

- **`geom.out` comes back empty.** Duplicate assembles `geom.out` by scanning the
  **source** mesh for the new-element marker; cross-mesh the clones carry that
  marker in `dest`, so the source scan finds nothing and the duplicate half's
  `geom.out` is empty ([`DUPLICATE.md`](DUPLICATE.md) §8.5.1). A composed
  cross-mesh tear that mirrors split's reduced output family (forwarding the
  duplicate half's `geom.out`) therefore reports an **empty `geom.out` too**.
  (This is the slot whose contents would differ from the same-mesh routing — and
  note it is *not* what a direct `split` call with `dest` set returns: that call
  ignores `dest`, clones into the source mesh, and so reports the **full**
  same-mesh clone in `geom.out`, §8 intro.) A consequence specific to split's
  *reduced* output family is worth flagging: same-mesh, a caller that wants the
  full clone set reads `geom.out`; in the cross-mesh composition that buffer is
  empty, and the composition — mirroring split — does **not** re-expose the
  per-kind `vert_map` / `edge_map` / `face_map` (§1), which are duplicate's
  primary cross-mesh clone-enumeration handles. So through split's reduced
  outputs alone the clone is only *partially* enumerable cross-mesh: the values of
  `boundary_map.out` (frontier clone edges) and `isovert_map.out` (isolated clone
  verts) reach those clones, but the clone's face-interior verts, edges, and faces
  are reachable only by scanning `dest` or by calling duplicate directly. A
  cross-mesh consumer that needs the whole clone set should drive duplicate itself
  rather than split.

- **`boundary_map.out` spans two meshes.** It is keyed `source_edge → clone_edge`
  with the §5 fix-up applied; cross-mesh the key is a *source-mesh* edge and the
  value is a *destination-mesh* edge. The fix-up branches are unchanged in
  meaning: a **surviving-source** frontier edge (shared with an unselected source
  face) stays `source_edge → clone_edge` — a couple straddling the two meshes; a
  **solely-owned** frontier edge, whose source the faces delete frees, is rewritten
  to the `clone_edge → clone_edge` self-map, now a couple living *entirely in
  `dest`*. The fix-up still runs before any source edge is freed, so the source
  keys are live to test.

- **`isovert_map.out` spans two meshes, no fix-up.** It is the verbatim
  `source_vert → clone_vert` copy (§5), so cross-mesh the key is a source vert and
  the value is a dest clone. The deliberate no-fix-up asymmetry of §5 carries over
  unchanged: a deleted-source isovert couple keeps its now-dangling *source-mesh*
  key (never rewritten to a self-map) and the consumer reaches the surviving clone
  through the value.

**Cross-mesh map directionality caveat (index-keyed backends).** Both surviving
maps now pair a source-mesh handle with a destination-mesh handle, so they are
only safely usable when element handles are **globally unique** across the two
meshes (as Blender's pointer handles are). On a backend that keys elements by
**per-mesh integer index**, a clone born in an empty or low-population `dest`
reuses the same low indices the source already uses, so a single map cannot
distinguish a source key from a destination value of the same index, and the
self-map branch (`clone_edge → clone_edge`, both in `dest`) can collide with a
surviving-source branch (`source_edge → clone_edge`) at equal indices. Such a
backend must either tag each handle with its owning mesh or keep the cross-mesh
maps **forward-only** (`source → clone`, never the reverse) — it must not attempt
a colliding bidirectional cross-mesh map. This is the same handle-uniqueness
assumption duplicate's cross-mesh per-kind maps carry
([`DUPLICATE.md`](DUPLICATE.md) §8.5.1); it applies transitively to split's two
forwarded maps.

### 8.3 `use_only_faces` cross-mesh — the widening sweeps the *source* only

The §4 widening runs over the **whole mesh in which the delete happens** — and
cross-mesh that is the **source** mesh, never `dest`. This is the one place where
the cross-mesh result genuinely diverges from the same-mesh result, and it falls
straight out of *where the clone lives*.

Same-mesh, the §4 passes run after duplicate, so they range over a source mesh
that *also* holds the freshly-made clone loose parts; those clone loose parts are
vacuously solely-owned (a clone wire edge has no face, a clone loose vert has no
edge) and so get swept too, leaving only the face-bounded clone (§4). Cross-mesh,
the clone's loose parts are **destination** elements; the source-side widening
never visits them. So cross-mesh `use_only_faces`:

- **sweeps the source selection's loose extremities** — the orphaned endpoints of
  a torn source wire edge, and any source vert whose every edge was torn — exactly
  as same-mesh, because those are source elements the source-side passes reach; but
- **leaves the clone's loose parts standing in `dest`.** Nothing deletes from
  `dest` (duplicate is purely additive there — [`DUPLICATE.md`](DUPLICATE.md)
  §8.5.3), so the clone retains its *full* closure, loose wire edges and loose
  verts included.

The same-mesh contrast — "`use_only_faces` leaves only the face-bounded clone,
clone loose parts swept" (§4) — therefore holds only because source and clone
share a mesh there. Cross-mesh it splits in two: the **source** ends up with its
loose extremities swept (the same `Vd`-widening §6 records), while the **dest**
clone keeps everything duplicate made for it. A cross-mesh caller who wants the
clone's loose parts gone too must sweep them in `dest` as a separate step; split's
`use_only_faces` does not reach across the mesh boundary.

The default-flag (`use_only_faces = false`) behaviour needs no such caveat: the
default removal flags only the named source buffer and runs entirely source-side,
so the clone in `dest` is untouched under either flag setting — the flag only ever
changes *which source elements* are swept.

### 8.4 Element-count deltas cross-mesh

The same-mesh deltas of §6 net out within one mesh as `+(Vc − Vd) / +(Ec − Ed) /
+0`. Cross-mesh the additive and subtractive halves land in **different** meshes,
so they no longer cancel and must be read per mesh. Using §6's notation (closure
counts `Vc / Ec / Fc`; solely-owned-and-deleted `Ed` edges and `Vd` verts):

```
source mesh:   −Fc faces,  −Ed edges,  −Vd verts   (faces-context delete only;
                                                     no clone added here)
dest mesh:     +Fc faces,  +Ec edges,  +Vc verts   (full clone added; purely
                                                     additive, nothing deleted)
```

The face count is conserved only *across the pair* (`−Fc` in the source, `+Fc` in
`dest`), never within either mesh — the same-mesh `+0` face invariant (§6) is an
artefact of both halves sharing one mesh and does **not** survive the split into
two meshes. The source-side deltas are exactly [`DELETE.md`](DELETE.md) §10's
faces-context deltas for the selection; the dest-side deltas are exactly
duplicate's additive `+Vc / +Ec / +Fc` ([`DUPLICATE.md`](DUPLICATE.md) §8.5).

The §8.3 flag interaction shows up in the deltas too: `use_only_faces` enlarges
`Vd` (and any solely-owned `Ed`) on the **source** side by sweeping the orphaned
extremities, but the **dest** side stays a full `+Vc / +Ec / +Fc` regardless of
the flag, because the widening never reaches `dest`. The fully-isolated-selection
no-op of §6 also splits: cross-mesh it is not a no-op but a clean *move* — the
source loses the whole isolated component (`Ed = Ec`, `Vd = Vc`, all `Fc` faces)
and `dest` gains an identical component, so the selection is relocated rather than
torn.

### 8.5 Cross-mesh edge-case notes

- **Customdata fidelity is the destination's choice.** Each clone's attributes are
  copied through the (type, name) remap ([`DUPLICATE.md`](DUPLICATE.md) §8.5.2):
  a layer the destination lacks is dropped, a layer the source lacks is defaulted.
  Positions are unaffected (a structural field, not a layer), so a clone in a
  layer-poor `dest` still lands at its source's exact coordinates.
- **Stored normals.** The clone keeps the stored normals its sources had before the call.
  Only the source mesh is refreshed ([`DUPLICATE.md`](DUPLICATE.md) §8.5.4).
- **Empty / freshly-created destination.** The clone arrives in `dest` carrying
  only the attributes `dest` can hold; the source-side delete and seam are
  unchanged.
- **Destination already populated.** The clone is appended as brand-new `dest`
  geometry, aliasing nothing pre-existing and nothing in the source
  ([`DUPLICATE.md`](DUPLICATE.md) §8.5.3); the source-side tear is independent of
  `dest`'s prior contents.
- **`isovert_map` carry-through cross-mesh.** A selected loose vert's clone lands
  in `dest`; the couple is `source_vert(source) → clone_vert(dest)`. The source
  vert is deleted by the source-side faces delete under either flag setting (it is
  in the named buffer — §3.3), leaving the dangling-source-key contract of §5
  intact, now with a freed *source-mesh* key and a live *dest* value.

---

## 9. Equivalence and testing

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
- **Header flags** — each clone has its source's flags except selection
  ([`DUPLICATE.md`](DUPLICATE.md) §4.1). An original that is kept keeps all of its
  flags, so on a shared border it can be selected where the clone is not. An
  outermost run then does the selection flush ([`../BMESH.md`](../BMESH.md) §6).
- **`boundary_map.out`** — as a *set* of `(key, value)` couples, with the §5
  fix-up applied: surviving-source frontier edges as `source → clone`,
  deleted-source frontier edges as `clone → clone`. Map order is not part of the
  contract.
- **`isovert_map.out` / `geom.out`** — verbatim from duplicate.

A comparison of the meshes as stored can also check the slots of the clones, their endpoint
order and the order of `geom.out`. All three are as in duplicate
([`DUPLICATE.md`](DUPLICATE.md) §3, §9). The originals are deleted only after the clones are
made, so no clone takes the slot of an original.

What is **not** observable and must not be asserted: the iteration order of a map, and the
active-face pointer (a selection-model detail).

Because split is a strict composition, an implementation that already has a
parity-correct `duplicate` ([`DUPLICATE.md`](DUPLICATE.md)) and a parity-correct
`delete` **faces** context ([`DELETE.md`](DELETE.md) §4) reduces split to: call
the first, re-point the active face, run the §4 widening if `use_only_faces`,
call the second with the §5 boundary-map fix-up callback. The A/B surface to pin
is therefore small and mostly about the *composition* (the seam, the fix-up, the
flag) rather than re-pinning the two halves' internals.

---

## 10. Complexity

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

## 11. Inverse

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
