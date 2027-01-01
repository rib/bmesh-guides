# Extrude region

This document describes the **region extrude** operation in detail: the
high-level "lift a selected patch of faces off the surface and stitch a ring of
side walls around what got lifted" tool that, with inset and bevel, is one of
the three load-bearing modifier-stack operators.

Extrude in BMesh comes in four shapes that share a name but apply to different
domains:

- **Region extrude** (the main subject of this chapter) operates on a selected
  set of faces, edges, and verts simultaneously. It duplicates the selection,
  stitches side walls between original and duplicate around the region's
  *open* boundary, and removes the original interior. The result is that the
  duplicated region "rises" off the surface; a caller then translates the
  duplicate, but the topology surgery is independent of motion.
- **Discrete (per-face) extrude** operates on each selected face independently:
  each input face is duplicated in place, ringed by its own set of four-vert
  walls, and the original is removed. Neighbouring selected faces do not see
  each other.
- **Edge-only extrude** operates on selected edges with no face input. It
  duplicates the edges and builds one quad per input edge spanning the original
  and the duplicate. There is no "interior" to detach — there were no faces
  to begin with.
- **Per-vertex extrude** operates on selected verts: each vert is duplicated
  and connected to its original by a fresh wire edge. Useful for growing
  skin-modifier armatures and similar wire networks.

The four share a winding-aware side-quad construction (§5) and the same
loop-data copy pattern (§4.3); their topology surgery is otherwise disjoint.
Region extrude is described first and in full (§§2–8); discrete, edge-only,
and per-vertex variants are described as simplifications in §§9–11.

Contrast with **inset** ([`INSET.md`](INSET.md)): inset shrinks the region
inward in its own plane and stitches walls between the original boundary and
the *shrunken* boundary; extrude lifts the region perpendicular-ish to its
plane and stitches walls between the original boundary and a *duplicate*
boundary at the same position. Both ship a region detached from its surround
inside a ribbon of new walls; the difference is geometric, not topological.
Notably, with `thickness == 0` and `depth == 0`, region inset's topology
output is the same as region extrude's with the duplicate left in place —
both are "selection detached from surround, surrounded by zero-thickness
walls" — but the two operators reach that state by different surgeries and
expose different output buffers.

---

## 1. Parameters

Region extrude takes one element buffer of mixed geometry — verts, edges,
and faces — and a small bag of booleans that fine-tune what comes out:

| Parameter | Type | Meaning |
|---|---|---|
| `geom` | mixed element set | The selection. Verts, edges, and faces may all appear; the operator routes each by its kind. Duplication covers each named face's edges and verts, but the delete decision reads only the edges named in `geom` (§3.1). |
| `edges_exclude` | edge → empty map | Edges in this set get no side wall between original and duplicate. An excluded edge that is wire when its wall would be built has its *original* killed, plus any of that edge's endpoints left without edges (§4.6). |
| `use_keep_orig` | bool | If set, leave the original interior in place: both the original and the duplicate exist after the operator, joined by the side walls. If clear (the default), the original interior is deleted so only the duplicate remains, joined to the surround by the walls. Deletion also needs a named edge of `geom` with a face outside the input (§3.2.1). |
| `use_normal_flip` | bool | Reverse the side wall winding. The default winding is chosen so that walls' outward face normals point away from the duplicated face (see §4.2); flipping inverts that choice. |
| `use_normal_from_adjacent` | bool | Take each wall's winding cue from the original edge's radial entry, as it stands when the wall is built, instead of from the duplicate face's loop. With no loop left on the original edge the cue is a fixed value. §5 gives the rule and the cases where it changes the result. Spin sets it on every step after the first. |
| `use_dissolve_ortho_edges` | bool | While building the walls, absorb each wall whose original edge carries exactly one face, when that face is roughly *perpendicular* to the average lift normal. The wall is joined into that face, which is one of: the surround (originals deleted), a kept input face on a mesh-boundary edge (originals kept, §7.5), or the one face of a named edge with no input face (either way). Geared at the extrude-manifold gesture (lifting a face whose neighbours stand at right angles, e.g. the top of a box), where the operator would otherwise leave a sliver wall on each perpendicular side. The gate reads the stored face normals, which the operator does not refresh first (§7.1, §7.2). |
| `use_select_history` | bool | Carry the editor's selection history across the extrude: where the history names an element that's been extruded, rewrite the entry to name the duplicate, and drop the other entries. Pure bookkeeping; topology is unaffected. |
| `skip_input_flip` | bool | If set, do not flip the original input faces when they are kept (§6.1). Used by chained operators (e.g. spin) that manage orientation themselves. |

The output is a single mixed element buffer, `geom.out`, holding the
**lifted duplicate only** — the geometry the duplicate sub-operator (§3.4)
produced, and *only* that:

- every duplicated vert,
- every duplicated edge,
- every duplicated face (the new "top cap" of the extrusion).

The side wall faces and the walls' *vertical* edges are **not** in the
buffer, even though the operator creates them (§4). The operator forwards
the duplicate sub-operator's own output slot verbatim as its own `geom.out`
(see §12); the walls are built after that forwarding and are never tagged
into the slot. Wall faces are *not* tagged "selected" by the operator
itself; a caller that wants a particular selection state on the walls must
locate them another way (e.g. by walking the radial cycle of a duplicate
boundary edge), not by reading them out of `geom.out`.

The buffer is therefore the lifted-duplicate region — what the originals
were copied to — not the union of cap plus walls. The original elements are
deleted when the delete pass runs (`use_keep_orig` clear *and* a named
input edge with a surround face) and kept otherwise (§3.2.1).

---

## 2. The structural picture

Region extrude is best understood by classifying every element of `geom` by
its role and then applying surgery class by class. The classes the operator
distinguishes (informally first, formally in §3):

- **Input faces** — every face in `geom`. These will be *duplicated*. Their
  originals are deleted only when the delete pass actually runs — i.e. when
  a named input edge has a surround (non-input) face on its radial
  (`any_external == true`) and `use_keep_orig` is clear. Otherwise the
  originals are kept (see §3.2.1).
- **Input edges** — every edge in `geom`, *plus* every edge of an input
  face, for duplication and wall building. Only the edges named in `geom`
  take part in the delete decision (§3.1). Two kinds matter, distinguished
  by their *region radial count* — how many of the radial faces of the edge
  are input faces:
  - **Boundary edge** — region radial count of 1 (manifold boundary of the
    region) or, when the operator declines a non-manifold case, of 0
    (wire-style input). Boundary edges get a side wall built; their
    duplicate's edge becomes the "top" side of the wall.
  - **Interior edge** — region radial count ≥ 2 with no non-input face
    adjacent. These edges are *fully inside* the region. They are still
    duplicated (so the duplicated faces have edges to bind to), but get no
    side wall. The original is deleted with the rest of the interior when
    the delete pass runs (`any_external == true`) and the edge itself is
    named in `geom`. An interior edge that is not named survives as a wire
    edge. If the delete pass never runs, every interior edge survives
    alongside the kept originals (see §3.2.1, §6).
- **Input verts** — every vert in `geom`, *plus* every vert of an input
  edge, *plus* every vert of an input face. Each is duplicated. Whether the
  original is deleted is decided by the *vert deletion test* in §3.2, which
  does not care whether the vert was named.
- **Isolated input verts** — verts named in `geom` with no named edge and
  no named face incident (§3.4). Each is duplicated and linked to its
  duplicate by a fresh wire edge (§3.5).
- **Wire input edges** — named edges with no face. Each is duplicated, is
  in the boundary map, and gets a quad wall unless it is in
  `edges_exclude`, in which case its original is killed (§4.6, §8.3).
- **Named edges with only non-input faces** — named edges that have faces,
  none of them input. Each is duplicated, is in the boundary map and gets
  a wall. Its faces are outside the input, so with `use_keep_orig` clear
  it sets `any_external` (§3.2).

The simple worked case — a 3×3 quad grid with the centre face and its
edges and verts in `geom`, nothing in `edges_exclude`, defaults
elsewhere — looks like:

```
       before                  after, from above        after, cap moved up

 ┌────┬────┬────┐          ┌────┬────┬────┐                d'────────c'
 │    │    │    │          │    │    │    │               ╱│        ╱│
 ├────d────c────┤          ├────d────c────┤              a'────────b'│
 │    │ F  │    │   -->    │    │none│    │              │ │       │ │
 ├────a────b────┤          ├────a────b────┤              │ d───────│─c
 │    │    │    │          │    │    │    │              │╱        │╱
 └────┴────┴────┘          └────┴────┴────┘              a─────────b

 F is the input face       F is deleted; its edges       cap a'b'c'd', links aa', bb',
                           and the 8 faces round         cc' and dd', and a wall quad
                           it stay                       on each of ab, bc, cd and da
```

The cap `a'b'c'd'` is the duplicate of `F` and has the same size. The
operator creates it at the coordinates of `F` (§4.1), so the links have
length zero and the walls no area until the caller moves the cap. The
right-hand view shows the mesh after that move, without the eight
surrounding faces.

The centre face's four edges are all region-boundary: each also has one of
the four neighbours on it. The centre face is marked for deletion; its four
edges and verts are not, because each touches a neighbour. The duplicate
sub-operator copies the face with its edges and verts, and the copy inherits
the face's customdata and loops. The delete pass then kills the original
centre face, leaving the four neighbours attached to the original boundary
edges. Only after that are the walls built: four new edges linking each
original vert to its duplicate, and four quads, each spanning an original
boundary edge and its duplicate. The original edges become the bottom side
of the walls.

The rest of this document walks every phase and edge case of that procedure
to handle multi-face regions, isolated input verts, mesh-boundary edges,
non-manifold radials, `use_keep_orig`, the various winding flags, and the
optional ortho-edge dissolve.

---

## 3. The phases

The operator runs its steps in this order. Each later step reads the state
the earlier ones left, so the order is observable.

1. **Tag input** (§3.1). Mark the faces and edges named in `geom` with the
   `INPUT` flag. Named verts get no flag.
2. **Decide what to delete** (§3.2). When `use_keep_orig` is clear, walk
   the named edges, mark interior ones `DEL`, and record whether any named
   edge has a face outside the input (`any_external`). Then mark `DEL` on
   every vert left with nothing outside the deletion set, and on every
   input face. These marks matter only if the delete pass runs.
3. **Duplicate** (§3.4). Run the *duplicate* sub-operator on `geom`. It
   copies every named vert, edge and face, plus the edges and verts of each
   named face. It returns an old→new *boundary map* of the edges that will
   get walls, and an old→new *isolated-vert map* of the lone named verts.
4. **Delete the originals** (§6). If `any_external` is true, kill every
   `DEL`-flagged face, then edge, then vert. Region edges with a surround
   face keep it; mesh-boundary edges of the region are left with no face.
5. **Flip kept originals** (§6.1). If the delete pass did not run and
   `skip_input_flip` is clear, reverse every input face.
6. **Build the walls** (§4, §5). For each boundary-map entry, apply
   `edges_exclude` (§4.6), test the ortho-dissolve gate (§7.2), pick the
   winding (§5), build a four-vert quad spanning the original edge and its
   duplicate, and copy attributes onto it from the face across the
   original edge (§4.3). If the gate fired, join the wall into that face
   at once (§7.3).
7. **Link isolated verts** (§3.5). Build a wire edge from each isolated
   named vert to its duplicate.
8. **Collapse** (§7.4). Only with `use_dissolve_ortho_edges`: collapse the
   recorded verts that the joins left at degree 2 or less.

So deletion and the kept-original flip both happen before any wall
exists. Every read that wall construction makes of an original edge's
radial cycle (the winding cue, the attribute source, the dissolve gate)
sees the mesh after deletion and after the flip.

If `use_keep_orig` is set, step 2 makes no decisions and step 4 never runs:
the original interior and the duplicate both persist, and the walls sit
*between* the two copies of the region.

The rest of this chapter unpacks each step.

### 3.1 Flagging the input

Tagging uses two operator-scratch flag bits, freshly pushed at the start of
the operator (see [`BMESH.md`](../BMESH.md) §7 on the layered tool-flag
system). One bit, conceptually `INPUT`, marks input elements; the other,
`DEL`, marks elements the delete pass (§6) should kill.

`INPUT` is set on exactly the faces and edges named in `geom`. There is no
closure: a named face does not flag its edges, and named verts are not
flagged at all. Two parts of the operator see different input sets as a
result:

- **Duplication and walls** use the closed set. The duplicate
  sub-operator (§3.4) copies each named face together with its edges and
  verts, and its boundary map covers every edge of a named face. A named
  face gets its walls whether or not its edges are named.
- **The delete decision** (§3.2) reads only the named edges. An edge of a
  named face that is not itself named is never tested, never marked
  `DEL`, and cannot set `any_external`.

The consequence for a faces-only `geom`: no edge is tested, so
`any_external` stays false, nothing is deleted, and the kept originals are
flipped (§6.1) unless `skip_input_flip` is set: the kept-original result of
§3.2.1, whatever `use_keep_orig` says. To get the "duplicate replaces
original" result, a caller names each face's edges too. Interactive callers
pass the whole selection, which includes them.

Naming the verts changes only duplication (a named vert with no named
edge or face becomes an isolated vert, §3.5). The vert deletion test in
§3.2 runs over every vert of the mesh, named or not.

### 3.2 Deciding what to delete

The edge walk runs only when `use_keep_orig` is clear; with it set,
`any_external` stays false and the marks below are never acted on. The
question is *which originals sit strictly inside the region?* A face is
inside if it is input. A named edge is inside if every face on its radial is
input and there are at least two. A vert is inside if every incident edge is
named and marked `DEL`, and every incident face is input.

The walk:

```rust
/// Returns `any_external`. `named` is the `INPUT` bit of §3.1, set on
/// named faces and named edges only.
fn decide_deletes(mesh: &mut Mesh, named: FlagBit, del: FlagBit,
                  use_keep_orig: bool) -> bool {
    let mut any_external = false;

    if !use_keep_orig {
        for edge in mesh.edges().filter(|e| mesh.has(*e, named)) {
            // Walk the radial from its entry, counting input faces until the
            // first face outside the input.
            let mut input_faces = 0;
            let mut sees_outside = false;
            for face in mesh.radial_faces(edge) {
                if !mesh.has(face, named) {
                    sees_outside = true;
                    break;
                }
                input_faces += 1;
            }
            if sees_outside {
                any_external = true;
            } else if input_faces >= 2 {
                mesh.set(edge, del); // interior edge
            }
        }
    }

    // Every vert of the mesh with at least one edge, named or not.
    for vert in mesh.verts().filter(|v| mesh.has_edges(*v)) {
        let edges_all_deleted = mesh.edges_of_vert(vert)
            .all(|e| mesh.has(e, named) && mesh.has(e, del));
        let faces_all_input = mesh.faces_of_vert(vert)
            .all(|f| mesh.has(f, named));
        if edges_all_deleted && faces_all_input {
            mesh.set(vert, del);
        }
    }

    for face in mesh.faces().filter(|f| mesh.has(*f, named)) {
        mesh.set(face, del);
    }

    any_external
}
```

A one-face edge (a mesh-boundary edge of the region) is never marked:
it has fewer than two input faces. It survives the delete pass as a wire
edge when its only face is deleted, and then serves as the bottom of its
wall.

A vert with no edges is skipped by the vert test. If it is named, it is
an isolated input vert and is handled in §3.5.

The boolean `any_external` records whether the delete pass (§6) has
anything to do. If no named edge saw a non-input face, the pass does not
run.

#### 3.2.1 The `any_external` gate governs *every* deletion, faces included

The `DEL` marks are candidates. The delete pass (§6) acts on them only if
`any_external` is true, that is, at least one named edge has a non-input
face on its radial. The verdict is one for the whole call; there is no
per-face decision. When it is true, every `DEL`-flagged element is killed,
so every input face goes. When it is false, the pass never runs:

- No input face is deleted, even with `use_keep_orig` clear. The `DEL`
  marks on the faces are never acted on.
- No interior edge or vert is deleted either.
- The kept originals are flipped (§6.1) unless `skip_input_flip` is set.
  The flip is gated on "the delete pass did not run", not on
  `use_keep_orig`.

With `use_keep_orig` clear and `any_external` false, the result is the
same as with `use_keep_orig` set: original kept and flipped, duplicate cap
built, walls between them.

Examples, each with the faces' edges named in `geom`:

- An **isolated single face** (every edge has only that face) gives
  `any_external` false: original kept and flipped.
- A **closed shell** with every face selected (all six faces of a cube)
  gives `any_external` false: originals kept and flipped, no walls (every
  edge is interior); see §8.8.
- A **single face of a closed solid** (the cube's top face) gives
  `any_external` true: each of its four edges has a side face. The top is
  deleted, and the cube goes from 6 faces to 10: 5 surviving cube faces,
  4 walls and 1 duplicate cap.
- A selection where only one face touches a surround still deletes every
  input face, including faces of the same selection that are locally
  isolated.

A faces-only `geom` keeps its originals in every one of these (§3.1). For
the cube's top face that gives 11 faces: the 6 cube faces with the top
flipped, 4 walls, and 1 cap.

A test harness that drives the BMesh side with a faces-only `geom` and then
kills the surviving input faces does not reproduce the edges-named call.
The walls in the two runs are built with different faces on the original
edges, so the winding cue (§5) and the attribute source (§4.3) can differ
even where the final face counts agree.

A vert on the region boundary survives the delete pass. It has at least one
edge that is not marked `DEL`: a one-face edge (never marked) or an edge
with a surround face. The vert test of §3.2 sees that edge and keeps the
vert, which the wall needs as a corner.

### 3.3 Non-manifold and the "input touches more than two of my radial" case

Walls go only on edges with fewer than two input faces (§3.4), so a
non-manifold edge is handled by how many of its faces are input:

- **Exactly one input face, one or more non-input faces.** A boundary edge.
  It is not deleted, because it has a non-input face, and a wall is built
  between it and its duplicate. With the originals deleted, the edge loses
  its input face before the wall is added, so a radial-3 edge stays
  radial 3. With the originals kept, it becomes radial 4. The operator
  does not try to make the edge manifold.
- **Two or more input faces and at least one non-input face**, such as
  two input faces and one surround. The edge is never marked `DEL`,
  because it sees a face outside the input; with `use_keep_orig` clear it
  sets `any_external`. It is not in the boundary map, so no wall is built.
  When the delete pass runs, the original edge keeps only its non-input
  faces, while its duplicate carries the duplicated input faces. Nothing
  joins the two along that edge: the result has an unwalled seam there.
  With the originals kept, the original edge also keeps its input faces,
  and still no wall joins it to the duplicate.

A named edge whose every radial face is input, such as four input faces
meeting at one edge, is interior by the edge test (all input, at least
two). It is marked `DEL` and duplicated, and the duplicate carries the same
radial fan, so the duplicate is non-manifold too. No wall is built.

### 3.4 The duplicate sub-operator

The duplicate step runs a free-standing *duplicate* sub-operator that
deep-copies a set of elements and returns source↔duplicate maps. It flags
every element named in `geom` with its own input bit, then:

- Copies each named vert to a fresh vert at the same position, with
  attributes. The pair goes in a bidirectional *vert-map*.
- Copies each named edge, and each edge of a named face, to a fresh edge
  whose first vert is the copy of the source's first vert and whose second
  vert is the copy of its second. The pair goes in an *edge-map*. If fewer
  than two of the source edge's radial faces are named, the pair also goes
  in the *boundary map*, keyed by the original edge.
- Copies each named face to a fresh face over the duplicate verts in the
  same loop order, with face and loop attributes, including the cached
  face normal. The pair goes in a *face-map*.
- Records each named vert with no named face and no named edge incident in
  the *isolated-vert map*. §3.5 links these.

The copies are made in one pass over all of `geom` per kind: every named vert,
then every named edge, then every named face, each in storage order. An edge that
is not on a named face is copied in its place among the others, not after the
region's edges. All the copies are made before the call deletes, flips or builds
anything, so none of them takes a slot that the call frees, and at each duplicate vert
the copied edges come before the vertical. The verticals (§4.5) and the wires of §3.5
are made after the delete pass and can take slots freed since the copies were made. They
can then be stored before the copies. [`DUPLICATE.md`](DUPLICATE.md) §3 gives the order
for the verts and edges that are not named. The order shows where two edges named in
`geom` join the same two verts: the copy of the one stored first comes first at both
duplicate verts, and the collapse of §7.4 merges into that one.

Each copy, loops of a duplicate face included, takes every header flag of
its source except the selection bits of its domain
([`BMESH_API.md`](../BMESH_API.md) §9), and comes out unselected.
A duplicate edge has its source's seam and smooth bits, so a sharp edge
duplicates as sharp. A duplicate face has its source's smooth bit. Hidden
and the general-purpose tag carry over on verts, edges and faces alike.
Nothing later in the operator changes a copy's tag. The duplicate cap in §4
is this copy, so the cap's flags are the input face's, with or without
`use_keep_orig`.

The boundary map is keyed on exactly the edges that get walls: edges of
the region with one named face, plus named edges with none (wire edges, or
faced edges with no named face). A named face's edges are in it whether or
not they are named, so walls do not depend on §3.1's closure rule.

When the mesh has the skin modifier's per-vertex customdata layer,
region extrude clears the root flag on every vert the duplicate step
created, as soon as that step returns. The flag is a bit in that layer,
so clearing it changes no topology, and a mesh without the layer is left
alone. Originals keep their flag: repeated region extrudes along a skin
chain leave the root on the vert where it started. With `use_keep_orig`
clear, a root on an original that the delete pass removes (§3.2, §6) is
lost, because its duplicate, the vert that replaces it, had the flag
cleared.

The delete pass and the kept-original flip run next, before any wall is
built. Wall construction reads the original edges' radial cycles as those
two steps left them (§4, §5).

### 3.5 Isolated input verts

An isolated input vert is one named in `geom` with no named edge and no
named face touching it (§3.4). After duplication it has a duplicate at
the same position but nothing connecting them. The operator joins the two
with a wire edge. The wire stores the original as its first vert and the
duplicate as its second. It stores them the other way round if the original has
exactly one edge, that edge has no face, and the original is its first vert.
The wire then continues the direction of the existing edge. This is the rule of
per-vertex extrude (§11.1). For example, name verts `0` and `1`, the ends of a
loose edge stored as `(0, 1)`, and leave the edge unnamed: the wires are stored
as `(0', 0)` and `(1, 1')`.

The wires are made after every wall. BMesh keys the isolated-vert map by address and
visits it in hash order, which is neither storage order nor address order. It can differ
between two builds of the same mesh, so the order in which the wires are made is not
fixed. The copies of the isolated verts do not depend on
it: they are made with the other named verts, in storage order (§3.4). A vert named twice
in `geom` is copied once and gets one wire.

---

## 4. Wall construction

Walls are built after the duplicate step, the delete pass and the
kept-original flip (§3). Every boundary edge then has a known duplicate.
Wall construction walks the boundary map and builds one wall per entry:

```
                v1_dup ──── e_dup ──── v2_dup        (duplicate side, top of wall)
                  │                       │
                  │                       │
                v1_old ──── e_old ──── v2_old        (original side, bottom of wall)
```

with `(v1_old, v2_old)` always distinct (vert-separate is *not* run in
extrude — see §4.1) and `e_old != e_dup` always. The wall is a quad in the
typical case; it cannot reduce to a triangle the way an inset's wall can,
because there's no vertex-coincidence path in extrude.

### 4.1 Why no vert-split

A subtle but load-bearing structural difference from inset (§5 of
[`INSET.md`](INSET.md)): extrude *never* splits the original verts.
Inset's offset solver separates each boundary vert into one fan-instance
per side, because it then needs to move the tagged-side instance inward
while leaving the untagged side in place. Extrude doesn't move anything —
the duplicates are at the same position as the originals when the
operator returns — so no per-vert splitting is needed; the verts of the
duplicate set are *separately created* by the duplicate sub-operator, not
*separated* from the originals.

The consequence is that extrude's surgery is structurally simpler than
inset's: no vertex-separate, no per-vert fan classification, no
multi-fan glue step. The Euler operators it uses are pure element
creation plus the delete pass's element deletion.

### 4.2 Wall winding

A wall is a directed quad and the side of which its normal faces matters
to the caller and to lighting. The winding is chosen so that the wall's
outward normal is consistent with the *enclosing* face on the side that
keeps it. There are three options, parameterised by `use_normal_flip` and
`use_normal_from_adjacent`:

1. **Default (`use_normal_from_adjacent` off, `use_normal_flip` off).** The
   winding follows the *duplicated* face's loop direction across the
   boundary edge. Concretely: if the duplicate face's first loop on this
   edge runs `v1_dup → v2_dup`, the wall winds `(v1_old, v2_old, v2_dup,
   v1_dup)` so the wall's loops on the duplicate edge run *opposite* the
   duplicate face's loop — which is what consistent radial winding
   demands. The default is appropriate for "user clicks extrude and
   drags up" — the wall's outward normal points away from the lifted
   region's outward normal.
2. **`use_normal_flip` flips the above.** Useful when the user has
   selected from the back side, or when extrude is being inverted into
   solidify (see §11.2).
3. **`use_normal_from_adjacent` on.** Take the winding cue from the
   loop at the original edge's radial entry rather than from the
   duplicated face. That loop belongs to whatever face is the entry once
   the delete pass and the flip have run: a surround face, or a kept
   input face. With no loop left, the cue is a fixed value. §5 gives the
   cases. Spin uses it so that each step's walls follow the previous
   step's walls instead of the duplicate.

In all three modes, the resulting wall's outward normal is well defined.
What `use_normal_flip` does is flip the *meaning* of the choice; the
operator builds a normal-consistent wall either way.

### 4.3 Wall loop customdata

A wall has four loops, and all four are filled from a **single source loop
pair** read across the *original* boundary edge. The wall is built so that
its first loop sits on the original edge `e_old`. In this section `v1_old`
and `v2_old` name the first and second verts of the wall's §5 order, so that
loop runs from `v1_old` to `v2_old`, and `v1_dup`, `v2_dup` are their
duplicates. The corners of the wall are:

```
          v1_dup ──────── e_dup ──────── v2_dup       (duplicate side, top)
            │ l_far_1              l_far_2 │
            │                              │
         link_1                         link_2
            │                              │
            │ l_near_1            l_near_2 │
          v1_old ──────── e_old ──────── v2_old       (original side, bottom)
```

Each loop is a corner at one vert and uses the edge that leaves that vert in
the wall's order, so only one loop of the wall is on `e_old`:

| Loop | Corner at | Edge used | Runs to |
|---|---|---|---|
| `l_near_1` | `v1_old` | `e_old` | `v2_old` |
| `l_near_2` | `v2_old` | `link_2` | `v2_dup` |
| `l_far_2` | `v2_dup` | `e_dup` | `v1_dup` |
| `l_far_1` | `v1_dup` | `link_1` | `v1_old` |

The source is read by stepping once round `e_old`'s radial cycle from
`l_near_1`. The loop found there is its face's single use of `e_old`, and that
face is the *source face*. The loop is the source face's corner at one end of
`e_old`. The next loop round the source face is its corner at the other end;
that loop uses a different edge. Name the two corners by vert: `src_1` is the
one at `v1_old` and `src_2` the one at `v2_old`. If the source face runs
against the wall along `e_old`, the loop on `e_old` is `src_2`; if it runs with
the wall, that loop is `src_1`.

- `src_1` is copied to `l_near_1` and `l_far_1`, the corners at `v1_old` and
  `v1_dup`.
- `src_2` is copied to `l_near_2` and `l_far_2`, the corners at `v2_old` and
  `v2_dup`.

So the top and bottom of each side of the wall carry the same values, and the
wall repeats the source face's values from one end of `e_old` to the other.

**The source face** is the face of the loop that follows the wall's own
loop in `e_old`'s radial cycle, read right after the wall is built. Face
construction splices the wall's loop in directly after `e_old`'s radial
entry ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5,
"Where a new radial loop splices in"). The source is therefore the loop
that followed the entry before the wall arrived. If the wall's loop is
alone on `e_old`, nothing is copied: the wall keeps default loop data and
default face attributes, and inside the operator's body a zero stored normal
(§4.7).

The delete pass and the kept-original flip have already run (§3), so the
source depends on which faces are still on `e_old`:

| `e_old` when its wall is built | Source face |
|---|---|
| Originals deleted; the edge had one surround face | The surround. |
| Originals deleted; mesh-boundary edge (its only face was the deleted input face) | None. Default data. |
| Originals kept; mesh-boundary edge | The kept input face, after its flip. |
| Originals kept; the edge also has one surround face | Whichever of the two faces is *not* the entry. In a cycle that has only been appended to, the entry is the face built last, so the source is the face built first. |
| Wire edge named in `geom` | None. Default data. |
| Named edge whose faces are all non-input | The face whose loop followed the entry; with one face, that face. Deletion and the flip never touch it. |
| Several faces remain on the edge | The face whose loop followed the entry. |

The flip keeps each face's place in the radial cycle, and the entry stays
on the same face ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§8.6). A flip reverses the face's loop cycle but leaves each corner's data
at its vert, so the source values at `v1_old` and `v2_old` do not change.

A worked check on `two_quads_shared_edge` extruding face 0, with corner
UVs `(0,0),(1,0),(1,1),(0,1)` at verts `v0,v1,v2,v3` on face 0 and
`(1,0),(2,0),(2,1),(1,1)` at `v1,v4,v5,v2` on face 1:

- **Face 0 and its edges in `geom`.** The shared edge `v1–v2` has face 1,
  so the delete pass runs and kills face 0 before the walls. The shared
  edge's wall sources from face 1: `(1,0)` at `v1`, `(1,1)` at `v2`. The
  three mesh-boundary edges are left with no face, so their walls get
  default (zero) UVs.
- **Face 0 alone in `geom`**, or face 0 with its edges and verts and
  `use_keep_orig` set. Nothing is deleted (§3.1, §3.2.1) and face 0 is
  flipped. The three mesh-boundary walls source from face 0: `(0,0)` and
  `(1,0)` on `v0–v1`, `(1,1)` and `(0,1)` on `v2–v3`, `(0,1)` and
  `(0,0)` on `v3–v0`. On the shared edge face 1 was built last and is
  the entry, so the source there is face 0. Its values at `v1` and `v2`
  happen to equal face 1's.

Every wall column carries the same value top and bottom in both runs.

In all cases the duplicate face's *own* loop customdata is untouched by
wall construction — it was set by the duplicate sub-operator in §3.4 from
the original face's loops. So when the source is a surround face that
carried a UV seam exactly on the boundary edge, the seam ends up split:
the wall's loops take the surround-side values, while the duplicate cap's
adjacent loops keep the duplicated face's values. That split is the
intended outcome for a tool that separates two regions that used to be
one.

The same source face also gives the wall its face-level data: the face
attribute block, the material slot, the stored normal (§4.7) and the
header flags. The wall takes every header flag of the source face except
the face selection bits ([`BMESH_API.md`](../BMESH_API.md) §9), then
clears hidden. A smooth source therefore
gives a smooth wall, a tagged source gives a tagged wall, and a hidden source
still gives a visible wall. A wall with no source face keeps the flags of a new
face: all clear, so it is flat, visible and untagged, even if the deleted input
face was tagged. Edge-only extrude (§10) uses the same copy, but
reads it on the wall's bottom edge, which can be a parallel edge instead of the
named one (§10.1). Discrete extrude (§9) differs; its walls
copy the original face itself and keep hidden.

In a region extrude, the wall's bottom edge is `e_old` and its top edge is
`e_dup` (flags from §3.4). The copy above changes no edge of the wall. §4.4
gives the flags of the two vertical edges.

### 4.4 Vertical edge hflag inference

Region extrude creates each vertical edge between `v_old` and `v_dup`.
It sets the edge's seam and smooth bits from the duplicates of the
original edges at `v_old` that carry two or more input faces. No other
flag is inferred: the edge starts unselected, visible and untagged.

When wall construction has to create the vertical edge between `v_old`
and `v_dup` (§4.5 reuses an existing one without reading anything), it first
reads the disk cycle of `v_dup`, the top of the column, and keeps every
edge there with two or more faces. Those are exactly the duplicates of the
original edges at `v_old` that carry two or more input faces. The set
covers more than the edges §3.2 calls interior. It also holds the §3.3
edge with two or more input faces and a surround face: that edge is never
marked `DEL` and gets no wall, but its duplicate carries the duplicated
input faces and is kept.

The disk of `v_dup` holds only duplicates and, once a wall at this column
exists, its vertical edge. The §3.5 isolated-vert wires are built after
all walls. A duplicate of a boundary-map edge, a named wire included, has
at most its cap face when the vertical edge is made, so it drops out: a
wall built earlier on that edge would already have made the vertical edge
at `v_dup`, and §4.5 would have reused it.

The duplicates carry their originals' flags (§3.4), so the read sees the
input's flags as they were when the operator started, even where the
delete pass has removed the originals. The combine rule, over the kept
edges:

- **Seam** is set when any kept edge is a seam.
- **Smooth** is cleared (the edge is sharp) when any kept edge is sharp.
  The vertical edge stays smooth only if every kept edge is smooth.

With no kept edge, the vertical edge keeps the flags every new edge starts
with: smooth set (not sharp), seam and the tag clear
([`BMESH_API.md`](../BMESH_API.md) §9).

```rust
/// None means "leave the creation defaults".
fn vertical_edge_seam_sharp(mesh: &Mesh, v_dup: Vert) -> Option<(bool, bool)> {
    let multi_face: Vec<Edge> = mesh
        .disk_edges(v_dup)
        .filter(|&e| mesh.radial_len(e) >= 2)
        .collect();
    if multi_face.is_empty() {
        return None;
    }
    let seam = multi_face.iter().any(|&e| mesh.is_seam(e));
    let sharp = multi_face.iter().any(|&e| !mesh.is_smooth(e));
    Some((seam, sharp))
}
```

Each vertical edge reads its own column, so the two verticals of one wall
can differ. Worked cases:

- **A single input face** has no edge with two input faces, so every
  vertical edge gets the defaults, whatever seams or sharp edges the
  surround has.
- **Both faces of `two_quads_shared_edge`** with the shared edge `v1–v2`
  marked seam and sharp: the verticals at `v1` and `v2` are seam and sharp,
  and the four corner verticals are not. Extruding face 0 alone with the
  same marks gives no seam and no sharp vertical, although the marked edge
  touches `v1` and `v2`.
- **All three faces of `open_disk_fan(3)`** (apex `0`; spokes `0–2` and
  `0–3` each carry two input faces) with only `0–2` marked seam: the verticals at `0` and `2`
  are seams, and those at `1`, `3` and `4` are not.

Only region extrude infers these bits. Edge-only extrude (§10), discrete
extrude (§9), per-vertex extrude (§11.1) and the isolated-vert wire
(§3.5) create their new edges with the defaults.

### 4.5 Vertical edge sharing

The wall's two vertical edges are *shared with their neighbouring wall*
where the same vert sits on two boundary edges. Concretely: when wall
construction processes boundary edge `e1` and creates a vertical edge at
endpoint `v`, and then processes boundary edge `e2` that also has `v` as an
endpoint, the second wall reuses the same vertical edge — it doesn't create
a parallel one. The check is "does an edge already exist between `v_old` and
`v_dup`?"; if yes, reuse; if no, create.

This is what gives a multi-edge region's walls a clean *ring*: each
boundary vert contributes exactly one vertical edge to the wall ring,
shared between the two walls that meet at that vert. Without sharing, the
ring would be a stack of independent quads with paired-but-distinct
vertical edges, leaving wire edges threaded through the ring.

The verticals are made with the walls, after every copy of §3.4 and after the delete
pass. Each takes the newest-freed edge slot, and a new one only when none is free
([`../BMESH.md`](../BMESH.md) §3). A free slot can come from:

- the delete pass, which frees the `DEL`-flagged edges in storage order, so the one
  stored last is taken first (§6);
- an excluded wire edge killed earlier in the walk (§4.6);
- an earlier join (§7.3);
- before the call, if the copies left it free.

BMesh visits the boundary map in hash order, like the isolated-vert map (§3.5), so the
order in which the walls are made is not fixed. The order of the two verticals within
one wall is fixed. Call the first two verts of the wall's §5 order its *first* and
*second* corner:

1. If the vertical at the second corner is missing, make it, with the original as its
   first vert and the duplicate as its second.
2. If the vertical at the first corner is missing, make it, with the duplicate as its
   first vert and the original as its second.

The stored ends follow the wall's loops: the wall runs up the vertical at its second
corner and down the one at its first. A wall that finds a vertical in place leaves its
slot and its stored ends alone. A vert can be the second corner of one wall and the
first of the next, so the wall that made the shared vertical decides its ends. The walls
of a loose named edge (§8.3) follow the same two steps, and share the vertical at a
corner of the region. Edge-only extrude stores the same ends but makes the two in the
other order (§10).

Example: a wall with first corner `0` and second corner `1`, and one with first corner `1`
and second corner `2`. The verticals are made in this order:

| Wall built first | Verticals, by stored ends |
|---|---|
| `0–1` | `(1, 1')`, `(0', 0)`, `(2, 2')` |
| `1–2` | `(2, 2')`, `(1', 1)`, `(0', 0)` |

`use_normal_flip` swaps the two corners of every wall, and with them the order and the
stored ends.

A later extrude reads these ends if the vertical has lost its faces, for example after
its walls are deleted. Named in `geom` as a loose edge, it then gives its wall the
winding of its stored ends (§5). While a face is on it, the winding does not depend on
them.

### 4.6 `edges_exclude`

The `edges_exclude` slot is checked twice per boundary-map entry, in this
order, as part of wall construction:

- **Excluded and wire.** If the original edge has no face at that moment
  and is in `edges_exclude`, the *original* edge is killed, and so is
  each of its endpoints left with no edge. The duplicate edge and its
  verts stay. Nothing else happens for this entry.
- **Excluded.** Otherwise, if the edge is in `edges_exclude`, no wall is
  built. The original and the duplicate edge both stay, with nothing
  stitching them.

"Wire at that moment" is read after the delete pass (§3), so it covers two
kinds of edge:

- a wire edge named in `geom` (§8.3);
- a mesh-boundary edge of the region whose only face was an input face
  that the delete pass killed. Excluding such an edge removes the original
  edge. Its endpoints usually keep other edges and survive. The
  duplicate cap keeps its copy of the edge.

With the originals kept, a region edge always still has the kept input
face, so excluding it only suppresses the wall.

### 4.7 Wall stored face normal

The operator does not compute a geometric normal for a wall. In the same
copy that fills the wall's loops (§4.3), it copies the source face's whole
face attribute block, stored face normal included. Inside the operator's
body, and in any operator that runs extrude nested, the wall's stored normal
is therefore the source face's stored normal at the moment the wall is built.
When there is no source face (§4.3 table), the wall keeps the zero normal
that face creation gives it. An outermost run's return refreshes every
normal ([`../BMESH.md`](../BMESH.md) §11.3), and since extrude moves no
vertex every wall is then zero-area and stores `(0, 0, 0)`
([`../BMESH.md`](../BMESH.md) §11.1.4). The rest of this section gives the
body values.

Let `n` be an input face's stored normal when the
operator starts. The duplicate step copies `n` onto the duplicate cap. The
kept-original flip (§6.1) then reverses the kept input face and negates
its stored normal to `−n`. Walls are built after that (§3). So:

- A wall whose source is a kept input face gets `−n`: equal to the kept
  face beside it and opposite to the duplicate cap.
- With `skip_input_flip`, the kept face still carries `n`, and so does
  the wall.
- A wall whose source is a surround face gets that surround's normal.

A later pass that reads wall normals before any refresh sees these
values. Solidify runs extrude nested, so there is no refresh between the
two, and [`SOLIDIFY.md`](SOLIDIFY.md) §4.4 (fallback 1) and §7.4 read them: the
non-manifold-vertex normal sums the stored normals of
the faces around a duplicate vert, duplicate wings and walls alike.
Solidify reverses its input before calling extrude, so with `n0` the
input's original orientation, extrude sees `n = −n0`: the wings carry
`−n0`, and walls sourced from the kept faces carry `+n0`. On the
non-manifold solidify fixture, a duplicated spine vert with three
(wing, wall) pairs sees walls `{+x, +z, +z}` and wings `{−x, −z, −z}`.
The six normals cancel in opposite pairs, up to the single-precision
residual examined in [`SOLIDIFY.md`](SOLIDIFY.md) §7.4. An implementation
that gave the walls the cap's normal, or recomputed them, would not cancel.

Inside the body a wall is still zero-area (in solidify, before the offset)
and has no geometric normal of its own. An implementation that recomputes the
wall's normal at that point gets zero instead of the copied value and diverges
in solidify; see [`SOLIDIFY.md`](SOLIDIFY.md) §7.4 for the worked
consequence. An implementation that keeps the copied value at an outermost
extrude's return diverges the other way, since BMesh returns zero there.

---

## 5. Wall winding — the full rule

Section 4.2 sketched the three winding modes. The full rule decides one
boolean per wall, `reverse_wall`, and then combines it with
`use_normal_flip`. It runs while the wall is being built: after the delete
pass and the kept-original flip (§3), and before the wall's own loops
exist. `radial_entry()` is the edge's radial entry
([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5), and
`l.vert` is the vert a loop starts at.

```rust
fn wall_vert_order(e_old: EdgeRef, e_dup: EdgeRef,
                   use_normal_from_adjacent: bool,
                   use_normal_flip: bool) -> [VertRef; 4] {
    let reverse_wall = if use_normal_from_adjacent {
        // The original edge's entry loop, whatever face it belongs to now.
        match e_old.radial_entry() {
            Some(l) => l.vert == e_old.v1,
            None => true,
        }
    } else {
        // The duplicate face's loop; failing that, the original edge's.
        match (e_dup.radial_entry(), e_old.radial_entry()) {
            (Some(l_dup), _) => l_dup.vert != e_dup.v1,
            (None, Some(l_old)) => l_old.vert == e_old.v1,
            (None, None) => false,
        }
    };

    if reverse_wall == use_normal_flip {
        [e_old.v1, e_old.v2, e_dup.v2, e_dup.v1]
    } else {
        [e_old.v2, e_old.v1, e_dup.v1, e_dup.v2]
    }
}
```

`e_dup.v1` is the copy of `e_old.v1` (§3.4). `e_dup` carries at most one
loop at this point, from the duplicate face, because a boundary-map edge
has at most one input face and its wall does not exist yet. A duplicate
face copies its source's loop order, so its loop on `e_dup` starts at the
copy of whichever vert the input face's loop on `e_old` started at.

The four verts go to face construction in that order. The edges around the
quad are `[e_old, side_a, e_dup, side_b]`, where `side_a` is the vertical
edge at the second vert of the order and `side_b` the one at the first.
Either may already exist from a neighbouring wall. §4.5 gives the order in
which the missing ones are made and the ends they store.

The default branch makes the wall's loop on `e_dup` run opposite the
duplicate face's loop there, which is what consistent winding needs
([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4). Its second
arm covers a named edge whose duplicate has no face: an edge with faces of
which none is input. Its last arm covers a named wire edge.

### 5.1 Which loop the adjacent cue reads

With `use_normal_from_adjacent` set, the cue is the original edge's radial
entry at wall time, and nothing else. The entry follows the two maintenance
rules of [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5.
Face construction moves the entry onto the new face's loop. A killed entry
loop hands it forward to its radial successor. The flip leaves it on the
same face (§8.6 there). In a cycle that has only been appended to, the
entry is the loop of the face built last.

| Original edge before the extrude | Originals deleted | Originals kept |
|---|---|---|
| One input face, one surround face | The surround's loop, the only one left once the input face is killed. | The loop of whichever face is the entry: the input face if it was built after the surround, else the surround. |
| One input face, mesh boundary | No loop left: `reverse_wall = true`. | The kept input face's loop, after its flip. |
| Wire edge named in `geom` | No loop: `reverse_wall = true`. | No loop: `reverse_wall = true`. |
| One input face, several surround faces | The entry after the kill: unchanged if it was a surround loop, else the input loop's radial successor. | The entry, which may be the input face's loop. |
| Named edge, all of its faces non-input | The entry, a non-input face's loop. | The same. |

"Originals kept" means the delete pass did not run (§3.2.1).

### 5.2 When the adjacent cue changes the wall

The two branches agree whenever the loop the adjacent cue reads runs
opposite the duplicate face's loop. On a consistently wound mesh:

- **A surround loop** runs opposite the input face's loop, so it agrees
  with the default. Setting the flag changes nothing on these walls.
- **A kept and flipped input loop** also runs opposite, so it agrees too.
- **A kept input loop under `skip_input_flip`** runs the same way as the
  duplicate's loop. Every wall whose entry is that loop reverses.
- **No loop** gives `reverse_wall = true`. The default gives `true` when
  the input face's loop on the edge starts at `e_old.v2`, and `false`
  when it starts at `e_old.v1`. Face construction creates a missing edge
  with its first vert where the face's loop starts. So when the input
  face was the first face built on the edge, the default is `false` and
  setting the flag reverses the wall. The reversed wall winds the same
  way as the cap along `e_dup`, so the two are inconsistently wound.
- **A named wire edge**: the default gives `false` and the flag gives
  `true`, so the wall always reverses.
- **A named edge whose faces are all non-input** has no duplicate face, so
  the default falls through to the original edge's entry and applies the
  same test as the adjacent branch. The flag changes nothing.

On an inconsistently wound mesh the surround loop can run the same way as
the input face's loop, and then the flag reverses that wall too.

Two configurations from the compat-test fixtures:

- `cube`, top face `[3, 2, 6, 7]` with its edges and verts in `geom`,
  `use_keep_orig` and `skip_input_flip` set. The top is built after the
  four side faces, so on each of its four edges the entry is the top's
  loop, unflipped. The flag reverses all four walls. With
  `skip_input_flip` clear, or with `use_keep_orig` clear (the top is
  deleted and each edge is left with its side face), the flag changes
  nothing.
- `two_quads_shared_edge` or `corner_of_two_ortho_walls`, the first face
  with its edges and verts in `geom`, `use_keep_orig` clear. That face is
  built first, so it creates its edges with its loop starting at
  `e_old.v1`. The delete pass leaves its mesh-boundary edges with no
  loop, and the flag reverses their walls. The walls on edges shared with
  another face read that face's loop and do not change.

## 6. The delete pass and the kept-original flip

The delete pass runs right after the duplicate step and before any wall
is built (§3). It runs only if `any_external` is true (§3.2.1). It kills
the `DEL`-flagged elements, faces first, then edges, then verts, each kind in
storage order:

- Every input face.
- Every named interior edge (§3.2). Killing a face never takes its edges
  with it, so an interior edge that was not named survives as a wire
  edge, and so do its verts.
- Every vert the vert test marked: one whose edges were all marked and
  whose faces were all input.

After the pass, before the walls:

- Original interior faces, named interior edges and interior verts are
  gone.
- Each boundary edge that had a surround face keeps it, as its only face
  (or faces, on a non-manifold edge).
- Each mesh-boundary edge of the region has no face left. It is still
  in the boundary map, gets its wall like any other, and is the case
  §4.3, §4.6 and §5.1 treat as "no loop".
- Boundary verts survive (§3.2.1).
- The duplicate verts, edges and faces are all present.

Wall construction then rings the duplicate with walls whose bottom edges
are these surviving originals.

The order of the deletes decides which slot each new element takes, because
the slot freed last is taken first ([`../BMESH.md`](../BMESH.md) §3). The first
wall takes the slot of the input face stored last, the next wall that of the one
stored before it, and so on. When those are used up, the walls take the face
slots that were free before the call and that the duplicate caps left, newest
freed first, and then new ones. Input faces 0, 2 and 3 with three walls, face 1
beside them and no free slot leave the faces stored as

```
wall  face 1  wall  wall  cap 0  cap 2  cap 3
```

Only the walls that stay count here, because a joined wall gives its slot back
(§7.3). If fewer stay than there were input faces, the slots of the input faces
stored first remain free. The next face made takes the last-stored of them, unless
the collapse removed a wall (§7.4). That wall's slot was freed later and is taken
first. The next vert made takes the slot of the deleted vert stored last, unless a
later step freed another (§4.6, §7.4).

A reference to a deleted input face can therefore name a wall or a later face.
The duplicate caps are found through `geom.out` (§12) or the face-map (§3.4).

If the pass does not run, because `use_keep_orig` is set or `any_external`
is false, the original interior persists, and the walls are built between
it and the duplicate. They take the face slots that were free before the call
and that the caps left, newest freed first, and then new ones. Spin (which
chains steps) and solidify (§11.2) rely on the originals staying.

### 6.1 The flip of kept originals

When the delete pass did not run, for whatever reason (§3.2.1), every
input face is reversed (its loop cycle and its stored normal), unless
`skip_input_flip` is set. The flip runs after the delete decision and
before the walls, so wall construction sees the kept faces already
flipped (§4.3, §4.7, §5.1).

The flip faces the kept originals away from the duplicate, so the
original, the walls and the cap close into a shell with consistent
normals.

`skip_input_flip` lets a caller that manages orientation itself (spin)
keep the input faces as they were. It also changes which way the kept
faces' loops run on the original edges, which the adjacent winding cue
reads (§5.2).

---

## 7. The optional ortho-edge dissolve

`use_dissolve_ortho_edges` works inside wall construction (§3, step 6), so
the delete pass and the kept-original flip have already run. Each wall's
gate is tested just before that wall is built, and the join follows as soon
as it exists; the vert collapse (§7.4) runs after every wall and every
isolated-vert wire is in place. Its purpose is to join a wall into the face
on its original edge when that face's stored normal is perpendicular to the
average lift normal (§7.2). The canonical use is the *extrude-manifold*
gesture: lifting the top face of a box where the box's vertical side faces
are perpendicular to that top. Without the dissolve, each lifted top edge
sprouts a thin wall trapped between the rising cap and the side it grew out
of; with it, those walls merge into the side faces so the box simply grows
taller with clean corners.

### 7.1 The gate reads stored normals

The gate of §7.2 compares the stored normals of the faces. It never
computes one from the corners, and the operator does not refresh the stored
normals on entry. The refresh when the operator returns
([`../BMESH.md`](../BMESH.md) §11.3) comes after the gate.

Each cap carries the normal its input face had stored when the operator
started (§4.7), and a surround carries its own. A caller that has moved
vertices, or has built faces and not refreshed them, gets the walls that the
old normals pick:

- A flat neighbour of a flat region, with a stale normal in the plane of the
  region, takes its wall. With a current normal it would not.
- An upright neighbour with a stale normal along the lift keeps its wall
  separate.
- A new face stores the zero normal, which is perpendicular to every lift. If
  every stored normal is zero, the gate picks each wall whose edge had exactly
  one face.

A caller that wants the geometric test refreshes the normals first. The
examples in §7.3 and §7.4 assume current normals.

### 7.2 The gate — orthogonality of surround to the average lift normal

Two quantities drive the gate:

- The **average lift normal** `n_avg`: the sum of the caps' stored normals,
  normalised. The sum is in `f32`, starts at zero and takes the caps in their
  own storage order, read after the duplicate step (§3.4) and before the delete
  pass (§6). The order in which the caller names the faces does not matter.
  In a mesh with no free face slots, the caps' storage order is that of their
  input faces. Free slots can change it: the caps are made in the input faces'
  storage order, but each takes the newest-freed slot
  ([`DUPLICATE.md`](DUPLICATE.md) §3, [`../BMESH.md`](../BMESH.md) §3).
  If the squared length of the sum is at most `1e-35` in `f32`, a length of
  about `3.16e-18`, `n_avg` is `+Z`. That covers cap normals that cancel, caps
  whose normals are all zero, and a call that names no face. A sum with a `NaN`
  component gives `+Z` too. A longer sum gives its own direction, unless its
  squared length overflows. A finite sum then gives the zero vector
  ([`../BMESH.md`](../BMESH.md) §11.1.4).
- The **surround normal** `n_s`: the stored normal of the one face on the
  original edge, read before that edge's wall exists. The gate applies
  only when the edge has exactly one face at that moment. With the
  originals deleted, that face is the surround the wall is stitched
  against, and a mesh-boundary edge has no face left and is never a
  candidate. With the originals kept, the region's edges qualify only
  where a kept input face sits alone on a mesh-boundary edge (§7.5). A
  named edge with exactly one face, not an input face, qualifies either
  way: its face is never deleted or flipped. A join leaves the surround's
  stored normal unchanged ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §8.4), so a surround on several boundary edges is tested with the same
  normal each time.

For each boundary-map entry, the wall is marked for dissolution when
**the surround is perpendicular to the average lift normal**:

```rust
fn average_lift_normal(caps_in_storage_order: &[FaceRef]) -> Vec3 {
    let mut sum = Vec3::ZERO;
    for cap in caps_in_storage_order {
        sum += cap.stored_normal();
    }
    let squared = sum.dot(sum);
    if squared > 1e-35 {
        sum * (1.0 / squared.sqrt())    // BMESH.md §11.1.4
    } else {
        Vec3::Z
    }
}

fn wall_dissolves(n_avg: Vec3, e_orig: EdgeRef) -> Option<FaceRef> {
    if !e_orig.has_exactly_one_face() {
        return None;                    // nothing to join, or no single face
    }
    let surround = e_orig.any_loop().face();
    let cos = n_avg.dot(surround.stored_normal());
    if cos.abs() > 1e-4 {
        None                            // the wall stays
    } else {
        Some(surround)
    }
}
```

The arithmetic is that of [`../BMESH.md`](../BMESH.md) §11.1: no multiply and
add are fused, and `dot` adds its `x`, `y` and `z` products in that order.

The cutoff is inclusive. All values are `f32`: a wall stays only when `|cos|`
is strictly above `1e-4` rounded to `f32`. At exactly that value the wall
dissolves, and at the next `f32` it stays. Write the test this way round. A
`NaN` cosine is not above the cutoff, so the wall dissolves.

With unit normals the band is about 0.006 degrees to either side of a right
angle. The sign of the cosine does not matter. Reversing the surround therefore
does not change the gate, but it can change whether the join succeeds (§7.3).

With current normals and a single flat cap, a surround in the plane of the
cap has `|cos|` near 1 and its wall stays. That wall is the step that the
extrude makes in a flat patch.

*Example: the order of the sum.* Four upright input faces store the normals
`n`, `m`, `-n` and `-m`, in storage order, in a mesh with no free face slots.
For many directions `n + m - n - m` leaves a rest of a few `1e-8` in `f32`. The
rest is horizontal and far above
the fallback length, so the lift is horizontal. In the order `n`, `-n`, `m`,
`-m` the sum is zero and the lift would be `+Z`, which picks other walls.
Naming the faces in that order does not change the result, whether the
originals are deleted or kept.

### 7.3 The merge — joining the wall into its surround, and what gets recorded

For every wall the gate selects, the operator immediately performs the
merge, in lock-step with the boundary walk:

1. *Join* the wall face with its surround by killing the shared original
   edge between them, using the join-face-kill-edge Euler operator (§8.4
   of [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)). The wall
   and the surround coalesce into a single larger face. The original
   boundary edge disappears in the join.

   The join frees the wall's face slot, and the next wall takes it. The walls
   that stay therefore take the slots they would take if the joined walls had
   never been built. Joining all the walls at the end would leave the faces in
   another storage order, and other slots free. The order in which the walls are
   built decides which wall is in which slot. Which slots hold walls is the same
   for every order, with two exceptions:

   - the order can change which walls are refused, as below;
   - the collapse can remove a refused wall (§7.4), and the slot that frees
     depends on when the wall was built.

   > **This absorption uses the *Euler* join, and therefore moves no
   > radial entries.** The distinction is not cosmetic and it is
   > *observable*, so it must be reproduced exactly. The Euler join
   > (§8.4) **reuses** the surround face's handle: the wall's loops are
   > re-stamped onto it **in place**, no fresh loop is minted, and so —
   > by the entry-motion discriminant of
   > [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5 ("There
   > is no third rule") — **every perimeter edge of the enlarged face
   > keeps its radial entry exactly where it was**, on the same loop, at
   > the same cyclic position. Only the killed boundary edge's own radial
   > cycle goes away, with the edge.
   >
   > This is the **opposite** of what the *composed* face join does
   > ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face
   > join") — the merge used throughout the dissolve family and by edge
   > rotate. That one **constructs** its union as a new face, so it mints
   > a fresh loop on every perimeter edge and re-seats each of those
   > edges' entries onto the union. Both routes reach the same topology
   > here; they differ only in the radial entries they leave behind, and
   > that difference is invisible below radial 3.
   >
   > An implementation that substitutes the constructing join for this
   > one — or that folds the perimeter re-seat *into* its Euler-join
   > primitive so that every caller inherits it — will produce the right
   > topology with the **wrong** entries on any surround edge of radial
   > ≥ 3. The dissolve family's donor fingerprint
   > ([`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md) §5.5,
   > [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.3) depends on the
   > re-seat happening; **this** operator depends on it *not* happening.
   > The two facts are consistent only because the re-seat belongs to
   > **face construction**, not to joining.

   The Euler join refuses some walls
   ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.4). A refused
   wall stays as a separate face, and its edges and vertices are still recorded
   as in step 2. If the surround visits no vert twice, there are two causes:

   - *The wall and the surround share a second edge.* This happens when two
     neighbouring boundary edges lie on one surround. The join of the first wall
     gives the surround the vertical at the vertex between them, and the second
     wall uses that vertical too. Example: the cap `[0, 1, 2, 3, 4]`, with its
     edges and verts in `geom`. Its border runs straight through vertex 1, and
     the upright face `[2, 1, 0, 5, 6]` is on both `{0, 1}` and `{1, 2}`.
     Extruding the cap makes five walls and joins one of the two on the upright
     face. Vertex 1 is then on two edges and collapses (§7.4), which leaves the
     other wall a triangle. The result has 11 vertices, 16 edges and 6 faces.
   - *The wall and the surround run the same way along the boundary edge.* With
     both winding flags clear, the wall runs the same way as the region face did
     on that edge (§5). It is refused if the surround ran that way too, that is,
     if the two faces were wound against each other. `use_normal_flip` reverses
     the wall, so it is then refused where the two were wound consistently. With
     `use_normal_from_adjacent`, or on an edge with no region face, the wall
     takes its direction from the surround. It is then refused only if
     `use_normal_flip` is set. §7.5 covers a kept input face as the surround.

   BMesh visits the boundary edges in the order of a map keyed by element
   address. That order decides two things:

   - *Which walls are joined*, where neighbouring walls on one surround could
     each be. With two, either one is joined. With three, either both outer
     walls are joined or the middle one alone. In the first case both vertices
     of the middle wall collapse (§7.4), which leaves it two corners and
     removes it. For a cap of six edges, three of them on the one surround, the
     result has 5 faces, against 7 when the middle wall is the one joined.
   - *The radial entry of a vertical that two walls share.* The wall built last
     is the entry.

   The winding can fix the first of these. With both winding flags clear, take the region `[p, u, x, w]`,
   `[v, u, x, y]`, `[v, q, z, y]`, with its middle face wound against the other
   two, and the upright face `[q, v, u, p, r, s]` on `{p, u}`, `{u, v}` and
   `{v, q}`. Every order joins the walls on `{p, u}` and `{v, q}` and refuses
   the one on `{u, v}`.
2. Before the join, while the wall and its two verticals still exist, the
   operator records what §7.4 needs:
   - It flags two of the wall's edges: the original boundary edge `e_old` and
     one vertical, the one from the second to the third vert of the §5 order.
     With both winding flags clear, that is the vertical at the vert where the
     region face's loop on `e_old` ended. `use_normal_flip` moves it to the other
     end.
     It does not flag `e_dup`, nor the vertical at the wall's first vert. That
     vertical is flagged only if another selected wall has its second vert
     there. A successful join removes `e_old` and leaves the flagged
     vertical. A refused join leaves both.
   - It appends both ends of `e_old` to an ordered list of verts, each vert at
     most once.

A vert is on the list only if the gate selected a wall at it, joined or
refused. The list is complete before any vertex collapses.

### 7.4 The vertex collapse — the live-degree test

After the last wall, the operator walks the vert list of §7.3 once, in order. It
collapses a vert if two edges or fewer meet at it at that moment, and leaves it
otherwise. The count includes the effect of earlier collapses. The edge flags of
§7.3 play no part in this test.

A join removes the boundary edge it runs along, so a vert between two joined
walls loses both its boundary edges. A vert beside a wall that the gate kept still
has that wall's boundary edge and its own vertical, so it collapses only if no
other edge is left there.

A listed vert never has fewer than two edges. Its own vertical stays until the
vert collapses. Each surround that a wall joined also keeps a second edge there,
because the first join gives it the vertical and the next wall on the same
surround at that vert is then refused. A neighbour that collapses onto the vert
takes one edge away and brings its own other edge.

**The edge collapsed along.** The collapse is Join Vert, Kill Edge (§8.5 of
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)) with its three options
`check_double`, `kill_degenerate_faces` and `delete` set. It removes one of the
two edges, merges the vert into that edge's other end and moves the second edge
there. The operator looks only at the vert's disk anchor
([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.1). If the anchor is
flagged, the collapse runs along it. Otherwise it runs along the edge after the
anchor, flagged or not.

The anchor is the edge that has been at the vert longest. An original edge is
older than the vertical, and an edge moved to the vert by an earlier collapse is
younger. This gives:

| Flagged | Collapse runs along |
|---|---|
| One of the two | That one |
| Both | The anchor |
| Neither | The edge after the anchor |

In these examples `geom` holds the region's faces with their edges and verts, and
the winding flags and `use_keep_orig` are clear. In the second and third, every edge of the region without a surround is in `edges_exclude`. Such an
edge is killed (§4.6), so it gets no wall and leaves no edge at the vert.

- *One flagged, the vertical.* The upright faces `[1, 0, 4, 5]` and `[0, 3, 6, 4]`
  meet below corner 0 of the cap `[0, 1, 2, 3]`. Vert 0 is left on `{0, 4}` and its
  flagged vertical, and merges into `0'`.
- *One flagged, the boundary edge.* The region is `[1, 0, 6]` and `[1, 2, 7]`, with the
  upright face `[0, 1, 2, 4, 5]` and with `{0, 6}`, `{1, 6}`, `{1, 7}` and `{2, 7}`
  excluded. The wall on `{0, 1}` joins and the one on `{1, 2}` is refused. Neither
  flags the vertical at 1, so vert 1 merges into vert 2.
- *Both flagged.* The region is `[1, 2, 7]` and `[3, 2, 8]`, with the upright face
  `[1, 2, 3, 4, 5]` and with `{1, 7}`, `{2, 7}`, `{2, 8}` and `{3, 8}` excluded. The wall
  on `{1, 2}` is refused and the one on `{2, 3}` joins, and both flag the vertical at 2.
  Vert 2 merges into vert 1 along `{1, 2}`. The vertical survives with its own data and
  now joins 1 and `2'`.
- *Neither flagged.* The caps `[0, 1, 2]` and `[0, 3, 2]` are wound against each other,
  with the upright faces `[1, 0, 4, 5]` and `[3, 0, 4, 6]`. Both walls at 0 have it as
  their first vert. The anchor is `{0, 4}`, so vert 0 merges into `0'` along the vertical.

The choice can show in corner data. In the example at the end of §7.3, let `u`
collapse first, along the flagged `{u, v}`. Its vertical moves to `v`. Vert `v`
is then left on two verticals: its own, which no wall flags and which is the
anchor, and the flagged one from `u`. It merges into `u'` along the flagged one.
The upright face runs from `v` to `u` and on to `u'`. It ends with its own corner
values of `u` at `u'` and of `v` at `v'`. A collapse of `v` along its own vertical
would leave the values of `u` at `v'`.

**What the collapse writes.** It blends no corner or vertex values. In a face that
runs from the target to the killed vert along the collapsed edge, the corner at the
target ends with every value the corner at the killed vert had.

If an edge already joins the target to the far end of the moved edge, that older
edge stays with its data and takes the moved edge's faces. Where several do, the
lookup of §8.5 step 3 picks one. The operator does not look for duplicate faces.
This is not the vertex collapse of the dissolve operators
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6).

**When a face is removed.** A collapse removes a face left with fewer than three
corners. If every surround has at least three corners and visits no vert twice, that
is always a refused wall whose two lower verts have both collapsed, so it stands
between two joined walls on one surround. After the second collapse the refused wall
has two sides: the copy of its boundary edge, and the moved edge, which also carries
the surround. The moved edge is merged into the edge the lookup finds, and the wall is
removed after that. Under the same condition one collapse removes at most one face.

A surround that is a 2-gon can be removed in the same collapse as the refused wall
beside it. Let it lie on two parallel edges between `u` and `v`, with a triangle of
the region on each, and with the other edges of both triangles in `edges_exclude`.
Each triangle runs along its edge in the opposite direction to the surround, and
both winding flags are clear. The surround's stored normal is zero, so the gate
picks both walls. One joins, and the other then shares both verticals with the
surround and is refused. Each of the two faces has four corners, `u`, `v` and their
copies. The first collapse leaves both on the same three verts, and the second
removes both. They are freed in the order of
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5 step 4, here the
surround and then the wall, whichever wall was built first. So the next new face
takes the slot of the wall.

Where a surround of three or more corners stays, three results follow:

- *The surround goes to the edge the lookup finds*, even if the refused wall was on
  another. In the example at the end of §7.3, add a closed tetrahedron to the
  region with a second edge between `u` and `v`, stored before the boundary edge.
  Make it symmetric about the plane of the upright face, so that `n_avg` stays
  perpendicular to that face's normal.
  Both edges are named, so the tetrahedron's is copied first (§3.4) and the lookup
  finds its copy. The surround joins that edge's two faces, and the copy of the boundary edge
  keeps its cap alone.
- *The radial entry of the merged edge can depend on the order of the walls.* The
  moved edge started as a vertical that two walls shared (§7.3), and carries the
  surround and the refused wall in the order those two walls were built. With one cap on the
  edge the lookup finds, the walk round it starts at the surround in some runs and
  at the cap in others.
- *With no cap on that edge the entry is fixed*, because the surround is alone on
  it. The copy of an excluded wire edge between `u` and `v` is such an edge.

**Faces over the same vertices.** Two faces can end up there when the older edge is
in the caps, and all of them stay:

- *Two faces around the region.* The region is the triangles `(v, a, u)` and `(v, b, u)`,
  and the faces `(a, v, u, b, q, p)` and `(b, v, u, a, p, q)` stand around it. Once `v`, `u`,
  `a` and `b` have collapsed, the two faces have the same six vertices in different orders.
- *A face and a cap.* A quad of the region has region faces on two opposite sides, and a
  face outside the region has the same four edges. If its four corners all collapse, that
  face ends up on the four edges of the quad's cap. It is a true duplicate.

#### Worked traces — the L-fold and the closed cup collapse alike

The signal is subtle precisely because two visibly different topologies
reach the *same* corner-local state and therefore get the *same*
verdict. Both collapse:

- **L-fold / two-ortho-surround corner** (`corner_of_two_ortho_walls`).
  The cap shares one boundary corner — vert `c` — between two surrounds
  that are each perpendicular to the lift. `c` carries, before the
  extrude, the two cap edges into the surrounds plus the shared
  surround-surround vertical edge. Lifting the cap dissolves *both*
  flanking walls; the two joins kill *both* cap edges at `c`. What
  remains at `c` is the shared surround-surround vertical edge and the
  one wall vertical (`c → c_dup`, shared by the two walls via §4.5) —
  **degree 2**. The vert collapses, fusing `c` into `c_dup` along the
  flagged wall vertical; the two surrounds end up meeting in a single
  clean edge. The cap's *other* two boundary corners are also on the
  vert list of §7.3: each is a corner where exactly
  *one* incident wall dissolved (the surround edges `{1,2}` and `{2,3}`
  shared with the cap put verts 1 and 3 onto the list when their one
  flanking wall dissolved). What keeps them off the collapse, though, is
  the live degree: each retains a surviving wall vertical (from its
  mesh-boundary cap edge) plus its *other* surround edge, leaving it at
  degree 3, so the live-degree test declines them.

- **Closed cup** (`open_box_cup`: a floor face with four standing walls
  all around it). Extruding the floor dissolves *all four* walls (each
  is orthogonal to the lift). At **every** floor corner the two flanking
  floor edges are killed by the joins, leaving the corner with its
  pre-existing cup vertical edge and the one new wall vertical — again
  **degree 2**. So the collapse fires at all four corners; each floor
  corner fuses into its duplicate. An A/B
  test of the cup must assert that the floor corners are gone.

The contrasting case — the test *declining* — is **not** a closed/open
distinction and **not** "some neighbouring wall was kept" used as an
explicit signal. It is simply a listed vert that is still degree ≥ 3
when the walk reaches it. That happens whenever the vert kept any edge
the joins didn't consume: a surviving (non-orthogonal, non-dissolved)
wall's vertical, an un-dissolved cap edge, or any third surround edge.
The L-fold's two mesh-boundary corners above are exactly this: on the
vert list, but degree 3, so skipped. Collapsing them would tear a
surviving wall, which is why the live-degree guard exists — but the
guard is expressed as a degree count, not as wall bookkeeping.

A live collapse thus needs a vert where the dissolves consumed every
edge except a clean two-edge through-chain. The two smallest topologies
that produce one are the L-fold's single shared corner and *every*
corner of the closed cup; see §14 and the `corner_of_two_ortho_walls`
and `open_box_cup` fixtures.

### 7.5 The dissolve with the originals kept

`use_dissolve_ortho_edges` does not check `use_keep_orig`. With the
originals kept (`use_keep_orig` set, or `any_external` false), the gate of
§7.2 still runs for every wall, but a different face passes it:

- **An edge with a surround** still carries the kept input face, so it has
  at least two faces. It is never a candidate. The walls an
  extrude-manifold gesture would absorb are all kept.
- **A mesh-boundary edge** carries only the kept input face, so the gate
  tests that face. If it is perpendicular to `n_avg`, the wall is joined
  into the kept input face (§7.3), and its corners go on the collapse
  list (§7.4).
- **A named edge with one non-input face** and no input face behaves as
  it does with the originals deleted (§7.2).

`n_avg` sums the duplicate caps' normals, which are copies of the stored input
normals from before the flip. The kept face's normal is negated by the
flip, which the absolute value in the gate ignores. The tested face adds to
the lift itself, because its cap is in the sum.

With current normals, a kept input face can be perpendicular to `n_avg` in
these cases:

- The input region bends.
- The face has no area, so its normal is zero.
- The cap normals cancel and the lift is `+Z`. Two quads in the plane `x = 0`,
  wound against each other, store `+X` and `-X`. The gate picks the wall on each
  of their mesh-boundary edges.

Stale or zero normals can pick walls on any region. One kept face with a
zero stored normal gives the lift `+Z` and a cosine of 0, so the gate picks
the wall on each of its mesh-boundary edges. Three quads in a flat row that
store `-X`, `+Z` and `+X` give the lift `+Z`, and the walls on the outer two
are picked. Two examples with current normals:

- **One face with area, or a flat region wound one way.** Every kept face is
  parallel to `n_avg` (`|cos| = 1`), so nothing dissolves. The L-fold
  (`corner_of_two_ortho_walls`) with only its cap in `geom` and
  `use_keep_orig` set gives the same mesh with the flag on and off: its two
  surround edges still carry the cap, and its two mesh-boundary edges carry
  the cap, which is parallel to the lift.
- **All five faces of `open_box_cup`**, with their edges and verts in
  `geom`. The input is surround-free, so the originals are kept whatever
  `use_keep_orig` says. Opposite cup walls cancel in `n_avg`, leaving the
  floor's normal. The four rim edges are the only boundary-map entries,
  and each carries only its cup wall, which is perpendicular to `n_avg`.
  All four rim walls are joined into the kept cup walls. Each rim vert is
  then left with its cup vertical and its wall vertical, degree 2, and is
  collapsed. The flag-on result has 12 verts and 10 faces (5 kept, 5
  duplicate), against 16 verts and 14 faces with the flag off.

The join is the Euler join of
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.4, which
refuses two faces whose loops on the shared edge run the same way. When
it refuses, the wall stays, but its corners and edges were already
recorded for §7.4. Under the default cue with `use_normal_flip` clear,
the wall's loop on `e_old` runs the same way as the input face's original
loop on that edge, and `use_normal_flip` reverses it. So, with the
default cue:

- a kept, flipped input face (or a surround, after deletion) accepts the
  join when `use_normal_flip` is clear and refuses it when set;
- a kept input face under `skip_input_flip` refuses it when
  `use_normal_flip` is clear and accepts it when set.

With `use_normal_from_adjacent` on a one-face edge, the cue reads the
very face the gate picked, so the wall always opposes it and the join
succeeds when `use_normal_flip` is clear. A named edge with no input face
gets that cue from both branches (§5.2), so its join behaves the same way.

---

## 8. Edge cases

The following cases have well-defined behaviour but are easy to get
wrong. As in §14, `geom` holds each input face with its edges and verts
unless a case says otherwise.

### 8.1 Isolated single face (no input neighbours)

Every edge of the face is a boundary edge (region radial 1). The
operator builds a wall on every edge. **The result depends on whether the
face is surround-free** (§3.2.1):

- **Truly isolated** (no edge has a non-input neighbour face → the whole
  input is surround-free, `any_external == false`): the delete pass never
  runs, so the **original face is kept** (and flipped per §6.1) *even
  under `use_keep_orig = false`*. The output is original face + duplicate
  cap + N walls — the same topology `use_keep_orig = true` would give.
  This is the easy case to get wrong: the original is *not* deleted,
  because there was no surround to detach it from.
- **Attached to a larger mesh on at least one side** (some edge has a
  non-input neighbour face → `any_external == true`): the delete pass
  runs, the **original face is deleted**, and the duplicate is the new top
  cap. The attached neighbours remain bound to the original boundary
  edges, now also the lower side of the walls.

In both cases the mesh-boundary verts of the original face are preserved
(the boundary edges kept them) and connected to the duplicate face's
verts via the walls' vertical edges; the difference is solely whether the
original *face* survives.

### 8.2 Holes in the selected region

A region with a hole — say a tagged annulus — has *two* boundary rings:
the outer perimeter and the inner perimeter of the hole. Both are
mixed-radial against non-input faces (the surround for the outer, the
hole's face for the inner). Wall construction walks the boundary map and builds
walls on both rings, with the same per-wall winding rule. The duplicated
annulus rises off the surface still annulus-shaped; the original
annulus is deleted; the surround on the outside and any face inside the
hole both remain, now connected to the duplicate via the inner and outer
wall rings.

### 8.3 Wire edges in the input

A wire edge (radial 0) named in `geom` has no faces. It is duplicated by
the duplicate sub-operator and recorded in the boundary map (no named face
on it, §3.4). Then, during wall construction:

- If the edge is in `edges_exclude`, the *original* edge is killed, and
  so is each of its endpoints left with no edge (§4.6). Its duplicate
  stays as a wire edge.
- Otherwise a quad is built with `e_old` and `e_dup` as its horizontal
  sides and vertical edges between the original and duplicate endpoints.
  Neither edge has a loop, so the winding comes from the last arms of
  §5's rule: `reverse_wall` is `false` by default and `true` with
  `use_normal_from_adjacent`, then combined with `use_normal_flip`. With
  both flags clear the quad is `[e_old.v1, e_old.v2, e_dup.v2,
  e_dup.v1]`. There is no source face, so the wall's loop data and face
  attributes are defaults and its stored normal is zero (§4.3, §4.7).

The result is that an isolated wire edge gets thickened into a quad
ribbon — sometimes the user's intent (skin modifier), sometimes not. The
`edges_exclude` lever exists precisely so a caller can suppress this for
the wire edges where it's unwanted.

### 8.4 Two disjoint input regions

Two input regions that don't share any verts or edges are extruded
independently. Each ring of boundary edges produces its own wall ring
around its own duplicate. The output buffer holds the copies of both, grouped by
kind and in storage order (§14), so the two regions can alternate in it.

Two input regions that *share* a vert (say, two faces touching at a
corner with no shared edge between them, and that vert in `geom`) are
extruded as a single connected input — the corner vert is duplicated
once, and the two walls meeting at the corner share its vertical edge.

### 8.5 An input face whose neighbours are also all input

If every face touching an edge is input, the edge's region radial count
equals its full radial count (i.e. all radial faces are input). The edge
is flagged for deletion; no wall is built. The duplicate of that edge
sits inside the duplicated region, supporting the duplicate faces, just
as the original supported the originals.

### 8.6 Non-manifold T-junction with one input face

An edge with three radial faces, one of which is input and two of which
are not, has region radial count 1. It is a boundary edge. A wall is
built between it and its duplicate. With the originals deleted, the
original edge keeps its two non-input radials and now also bears the new
wall (radial count 3 still,
just with different participants). The duplicate edge has only the
duplicate face on it (radial 1). Both edges are kept. An A/B test should
pin this configuration.

### 8.7 `geom` contains a vert with no input edge or face

This is the *isolated input vert* case from §3.5. The vert is duplicated;
a wire edge is built between original and duplicate; no walls anywhere.
The output buffer carries the new (duplicate) vert but **not** the wire
edge: the wire edge is built in §3.5 *after* the duplicate sub-operator's
slot has already been forwarded, so it is never a member of `geom.out`
(see §12). Only the duplicate vert is a buffer member.

### 8.8 `use_keep_orig` with an entirely interior input (no `any_external`)

Take a closed shell, such as all six faces of a cube. With `use_keep_orig`
set, the delete decision's edge walk is skipped and the delete pass does
not run. The result is the original cube in place, flipped unless
`skip_input_flip` is set (§6.1), a duplicate cube at the same position,
and *no walls*, because every edge is interior. The two cubes coincide
but share nothing. Most callers follow this with a translate on the
duplicate.

With `use_keep_orig` clear the result is the same, because the shell has
no surround face (§3.2.1).

### 8.9 `edges_exclude` contains an interior edge

An interior edge (region radial ≥ 2, fully input) is *not* in the
boundary-map (the duplicate sub-operator only added boundary edges to
it). So `edges_exclude` membership for an interior edge has no effect: wall
construction only iterates the boundary map and never sees the interior
edge. The edge is still duplicated, and still deleted when it is named and
the delete pass runs; the exclude flag is ignored.

This is the expected behaviour (interior edges can't have walls to
exclude), but is worth knowing — a caller passing in an interior edge
through `edges_exclude` will not see an error, just a silent no-op for
that edge.

---

## 9. Discrete (per-face) extrude

The *discrete face extrude* variant treats each selected face
independently. There is no notion of "boundary between selected and
unselected" — every selected face is its own one-face region. The phases
collapse to:

1. **Mark the face for deletion.** The original face is going to be
   removed and replaced by a fresh copy.
2. **Copy the face.** Use the face-copy Euler-adjacent helper to produce
   a duplicate face: a new face with new verts and new edges, at the
   same positions, with face/edge/loop customdata copied. This is *not*
   the duplicate sub-operator (which would have shared verts with input
   neighbours); it produces a face that is structurally disconnected from
   the rest of the mesh. Create all the verts first, in corner order from
   the face's first loop, then all the edges in the same order, then the
   face. The edge that copies side `i` is stored with the copy of corner
   `i + 1` as its first endpoint and the copy of corner `i` as its second,
   whichever way round the original is stored.
3. **Build walls around each loop.** Walk the original face's loop cycle
   and the duplicate's loop cycle in lockstep. For each pair of adjacent
   loops `l_org` and `l_new`, build a four-vert wall spanning the source
   edge to the duplicate edge, using a **single, fixed vertex order**
   (§9.1). Loop customdata on the wall is copied four-way from the
   original loop and its successor (per the same near/far pattern as §4.3
   but with the original face's loops as the source rather than a
   surround face's). The wall is created with the original face as its
   example, so it takes that face's attributes and every header flag
   except the face selection bits ([`BMESH_API.md`](../BMESH_API.md) §9),
   hidden and the tag included. Its vertical edges get the creation
   defaults (§4.4). The copied face, edges and verts take their sources'
   flags as in §3.4. The first wall creates the vertical edge at corner 1,
   stored from original to duplicate, and then the one at corner 0, stored
   from duplicate to original. Each later wall creates the one at its
   successor corner, stored from original to duplicate, and the last wall
   creates none. The wall's bottom edge is the one that
   `BM_edge_exists(corner i, corner i + 1)` returns for the two original
   verts ([`BMESH_API.md`](../BMESH_API.md) §6). That is the source edge
   unless a coincident twin is met first. The twin then gets the wall and
   keeps its own flags and attributes.
4. **Kill the original face.** Run the delete sub-operator restricted to
   `DEL_ONLYFACES` so the edges and verts of the original face survive
   — they are needed as the bottom of the walls.

Steps 1 to 3 run for one input face at a time, in the order the caller gives
them. Step 4 runs once, after the last face, so no new element takes the place of
a deleted face. It kills the originals in storage order, not in the caller's order
([`DELETE.md`](DELETE.md) §3.1).

The output buffer `faces.out` holds the copied faces, hidden ones included, in
the storage order of the copies. It does not hold the walls, and there is no output for
verts or edges. The copies are made in the caller's order and each takes the
newest-freed face slot, so with free slots before the call the list can be in neither
the caller's order nor the storage order of the originals.

The discrete variant has no `edges_exclude`, no `use_keep_orig` (every
input face is, by definition, extruded; keeping the original would mean
two co-located faces, which the operator doesn't expose), no
`use_normal_from_adjacent` (there's no surround context to inherit
winding from — the original face *is* the context), and no ortho-edge
dissolve.

Discrete extrude never touches the skin root flag (§3.4). The face copy
gives each new vert its source's skin-layer value along with its other
attributes, so every copy of a root vert is a root too. A root vert
shared by `k` input faces gets `k` copies, and the mesh ends with `k + 1`
roots, since the original vert survives the face-only delete.

### 9.1 `use_normal_flip` is accepted but has no effect

This is the load-bearing detail of the discrete variant, and the one
that most easily diverges from region extrude: **the discrete operator
accepts a `use_normal_flip` parameter but never acts on it.** The flag
is part of the operator's input signature (so a caller can pass it
without error), yet the discrete code path neither branches on it nor
reads it. Setting `use_normal_flip = true` produces **identical output** to
`use_normal_flip = false`: same cap winding, same wall winding, same
loop-data placement.

Concretely, neither of the two pieces the flag could affect is touched:

- **The duplicate cap face is *never* reversed.** The cap is a direct
  copy of the original face, made with the face-copy helper (§9 step 2),
  which preserves the original's loop order exactly. There is no
  conditional normal-flip of the cap anywhere in the discrete path —
  not under `use_normal_flip`, not under any other condition. The cap
  always carries the original face's winding.
- **Each wall ring uses one fixed vertex order, independent of the
  flag.** For each original-edge / duplicate-edge pair the wall quad is
  always wound the same way: start at the *successor* corner on the
  original edge, cross up to the successor corner on the duplicate edge,
  come back along the duplicate edge to its first corner, and drop back
  down to the original's first corner. There is no second branch: unlike region
  extrude's `wall_vert_order` (§5), the discrete path computes
  no `reverse_wall`, performs no XOR against `use_normal_flip`, and
  has no alternate ordering to fall into. Every wall is built with the
  ordering above regardless of the flag's value.

This is the deliberate contrast with **region** extrude (§5) and
**edge-only** extrude (§10), both of which *do* honour `use_normal_flip`
by XOR-ing it into the wall winding decision. The discrete variant is the
lone outlier: among the four extrude shapes it is the only one whose wall
construction ignores the flag, and it is the only one that produces a cap
by straight copy with no orientation choice at all.

The practical consequence for an implementation matching this operator:
**do not flip the discrete walls (or the discrete cap) on
`use_normal_flip`.** A discrete extrude that reverses its wall ring (or
its cap) when the flag is set will produce a shell that is *not*
orientation-isomorphic to this operator's output, because this operator
leaves both unchanged. If the goal is parity, the flag must be a no-op
in the discrete path: read it (or accept it) but make no winding
decision from it. The winding-sensitive equivalence to assert is the
simplest one possible — that the flag-on and flag-off discrete results
are *identical to each other*, since this operator builds the same
topology and the same winding either way. Note this is a different
convention from region extrude: the discrete fixed order above is its
own thing, not a recomputation of the region rule (§5), so the discrete
walls need not match the unflipped region walls vertex-for-vertex even
though both are "the unflipped case".

The result is that each input face rises off the surface *individually* —
two adjacent input faces produce *two* extrusions, with walls between
*each* face and the surrounding (unselected) mesh, and *also* walls
between the two extrusions where they used to share an edge. This is the
"each face is its own island" behaviour, distinct from region extrude
where two adjacent input faces would produce *one* lifted patch with no
internal wall between them.

---

## 10. Edge-only extrude

The *edge-only extrude* variant takes selected edges and no face input.
The phases:

1. **Tag inputs.** Mark each input edge and both endpoints with the
   `INPUT` flag.
2. **Duplicate.** Run the duplicate sub-operator on just the verts and
   edges. Faces are not in the input, so none get duplicated — the
   duplicate set is just verts and edges. The duplicate sub-operator
   still produces a boundary-map; here every input edge is in it (radial
   is at most 2, and since there are no input faces, the duplicate's
   region radial count is 0). If the mesh has the skin layer, clear the
   root flag on every duplicate vert, as region extrude does (§3.4).
   Originals keep theirs.

   The ends are named along with the edges. So the copies of all the ends are
   made first, in the storage order of the originals, then the copies of the edges, in the
   storage order of theirs. The caller's order has no effect. Each copy takes the
   newest-freed slot of its kind, and a new one when none is left.
3. **Build a wall per input edge.** For each boundary-map entry, build a
   four-vert quad over the ends of the original and of its duplicate. Winding
   uses the adjacent branch of §5's rule on every edge: `reverse_wall`
   is true when the original edge's radial entry loop starts at its
   first vert, and true when the edge has no loop, then combined with
   `use_normal_flip` as in region extrude. The wall's first corner is the first
   vert of that order. §10.1 says which edges the wall is built on.

   Walls share verticals, and store their ends, as in §4.5. Where both of a
   wall's verticals are missing, the one at the first corner is made before
   the one at the second, the reverse of region extrude. With
   `use_normal_flip` clear, a lone loose edge stored as `(0, 1)` has a wall
   with first corner `1`, so its verticals are `(1', 1)` and then `(0, 0')`.
   Region extrude with both winding flags clear gives the same edge a wall
   with first corner `0`, and makes `(1, 1')` and then `(0', 0)`.

   The verticals are made after all the copies. Each takes the newest-freed
   edge slot that the copies left, and a new one when none is left. Nothing
   is deleted here, so every such free slot was free before the call. The
   order of the walls is not fixed, as in §4.5.

Edge-only extrude has no deletion phase — the originals are kept,
because they may still be attached to non-input faces in the surround.
The result is "each input edge has a quad lifted off it; if the input
was a contiguous strip of edges, the quads form a continuous ribbon".

The wall takes its loop customdata, and the face data of §4.3, by the rule of
§4.3, read on the wall's bottom edge (§10.1). If no face was on that edge, they have
their default values.

The edge-only variant is useful for extruding the boundary of a
sub-mesh, or for growing ribbons from open edge curves. It is
structurally simpler than region extrude because there's no interior to
delete.

### 10.1 The edges of a wall, and parallel edges

An edge-only wall is built from its four verts alone. Each of its edges is looked up
by its two ends, and created if there is none. With `a` and `b` the wall's first and
second corner and `a'` and `b'` their copies, the steps are:

1. the vertical `(a', a)`: looked up, or created with these stored ends;
2. the bottom edge: looked up from `a` to `b`;
3. the vertical `(b, b')`: looked up, or created with these stored ends;
4. the top edge: looked up from `b'` to `a'`.

The lookup is the one of [`BMESH_API.md`](../BMESH_API.md) §6. It returns the first
edge that it meets in the two disk cycles. As a rule that is the oldest edge between the two
verts. The bottom and the top are always found.

With two parallel edges between the same verts, the edge found need not be the one named.
Suppose first that the lookups from `a` to `b` and from `b` to `a` find the same edge. Call
it the *front* edge and the other one the *back* edge. The table and the rules for two named
edges below assume this. Every wall between these verts then stands on the front edge,
whichever edge was named:

| What the wall gets | Where it comes from |
|---|---|
| Bottom edge | The front edge. |
| Top edge | The copy of the named edge. If both are named, the copy that was made first, which is that of the edge stored first. |
| Winding | The named edge: its stored ends and its own radial entry. |
| Loop and face data | The face that §4.3 finds on the front edge. |

So when the back edge alone is named, it gets no wall, and a face on it gives the wall its
direction but no data. The copy still has the back edge's attributes and flags.

If both edges are named, both are copied and two walls are built on the same four verts
and the same four edges. The copy made second has no face, and the back edge gains
none. The front edge is usually the one stored first. After a slot was reused or an edge
end was moved, it need not be, and then the walls join one edge to the copy of the other.

The two walls are built in the order of the boundary map, which is not fixed. The order
can change the winding of the front edge's wall:

- The back edge's wall does not depend on the order, as no wall is ever added to the back
  edge.
- If the front edge's wall is built first, its winding comes from the faces that were on
  the front edge before the call, or from the rule for an edge with no loop.
- If it is built second, the back edge's wall is already the radial entry of the front
  edge and gives the winding. The front edge's wall then runs against the back edge's
  wall with `use_normal_flip` clear, and the same way with it set.

For example, take two loose edges that are both stored as `(0, 1)`, name both, and leave
the flip clear. If the front edge's wall is built first, both walls have the corners
`1, 0, 0', 1'`. If it is built second, it has `0, 1, 1', 0'`.

Both walls take their data from the same face in either order. The first wall goes in
directly after the radial entry and becomes the entry. The second goes in after the first,
and so before the same loop. With no face on the front edge, both have default data.

The two lookups can find different edges once an edge end or a disk anchor was moved
([`BMESH_API.md`](../BMESH_API.md) §6). There is then no single front edge. For each wall in
turn, take the winding from the named edge's radial entry at that moment, which may be an
earlier wall, then look up the bottom from `a` to `b`, and read the data on the edge found.
The top is as in the table. With both edges named, the order of the walls can change the
winding, the bottom edge and the data of either wall.

A region extrude does not look up the bottom or the top. Its walls, those of named loose
edges included, stand on the boundary edge itself and on that edge's own copy, so two
named parallel edges get a wall each. It looks up the verticals only (§4.5).

### 10.2 Output

The output buffer `geom.out` holds, in this order:

1. the copied verts;
2. the copied edges;
3. the walls.

Each of the three groups is in the storage order of its own elements. The verticals are not in
the buffer, and no original is. Copies of hidden elements are hidden, and are listed like
the others.

This differs from region extrude, whose `geom.out` has no walls (§12). A caller that moves the
output has to move the verts only, as with a region.

No face is copied or deleted, so the walls are the only new faces. Each takes the
newest-freed face slot, and a new one when none is left. Which slots hold walls is therefore
fixed. Which wall is in which of them depends on the order of the walls.

---

## 11. Per-vertex extrude and solidify

### 11.1 Per-vertex extrude

The *per-vertex extrude* variant takes selected verts and no other
input. For each input vert:

1. Create a duplicate vert at the same position, with the original as
   its example. It takes the original's attributes and every header flag
   except selection, hidden and the tag included
   ([`BMESH_API.md`](../BMESH_API.md) §9). It also takes the original's stored
   normal as it is, stale or not.
2. Connect the original to the duplicate with a fresh wire edge. The edge
   gets the creation defaults (§4.4).

The verts are taken in the caller's order, each with its wire before the next vert. Each
new element takes the newest-freed slot of its kind, and a new one when none is left.
A vert named twice gets two duplicates and two wires, and all of them are in the output.
The wire-endpoint rule below reads the mesh as it is at that moment: naming a loose vert
`0` twice stores the first wire as `(0, 0')` and the second as `(0'', 0)`.

The result is a set of "antennae" sticking out from the original verts;
the caller typically translates the duplicates outward to grow a wire
skeleton. There are no walls (no faces), no deletions.

The operator includes a small consistency tweak: if the original vert
was a *wire endpoint* (i.e. only attached to wire edges, with the vert
being `v1` of its sole edge), the operator swaps original and duplicate
in the wire edge it builds so the new wire continues to wind outward
from existing wires.

The operator does not refresh normals on return, unlike the other three. The stored
normals of the originals do not change, and each duplicate still has its
original's. A caller can therefore move the duplicates along their stored normals without a
refresh.

There are two output buffers. `verts.out` holds the duplicates and `edges.out` the new
wires. Each is in the storage order of its own elements, hidden duplicates included. With
free slots before the call, neither need be in the caller's order, and the two can differ
from each other: entry `i` of `edges.out` need not end at entry `i` of `verts.out`. To pair
them, read the ends of each wire.

For example, name verts `2, 0, 1` in that order, with two free vert slots before all the
verts and no free edge slot. The later of the two slots was freed last. The copy of `2`
takes it, the copy of `0` takes the other, and the copy of `1` is stored at the end.
`verts.out` is then `0', 2', 1'`, while `edges.out` is the wires of `2`, `0` and `1`.

If the mesh has the skin layer (§3.4), the operator clears the root flag
on each input vert right after creating its duplicate. The duplicate
copied the flag first, so a root moves from the original to the
duplicate; the endpoint swap above reorders the wire edge only and does
not change which vert holds it. Extruding the new tip again moves the
root again, so a chain grown this way keeps one root, on its newest vert.

### 11.2 Solidify

The *solidify face region* variant is region extrude wearing a
trench-coat:

1. Flip the input faces' normals.
2. Run region extrude with `use_keep_orig = true`, so the original (now
   flipped) faces and the duplicates both persist with walls between
   them.
3. Compute high-quality smoothed vertex normals over the marked region.
   A vertex that is non-manifold *with respect to the marked region*
   (or non-manifold in the full mesh) takes the plain geometric vertex
   normal instead of the smoothed estimate — see
   [`SOLIDIFY.md`](SOLIDIFY.md) §4.4 for the precise fallback rules.
4. Translate the duplicate verts along those normals by a user-supplied
   thickness, weighted by per-corner solid angle so that thicker-cornered
   geometry inflates more than thinner-cornered. Because the duplicate's
   normals point *opposite* the input faces' original facing (the phase-1
   flip), a positive thickness moves the duplicate to the side away from
   that original facing — see [`SOLIDIFY.md`](SOLIDIFY.md) §5.4 for the
   sign convention.

Solidify is the canonical use of `use_keep_orig`: the original region is
kept as one surface of the solid, the duplicate is the opposite surface,
the walls are the side surfaces, and the result is a closed, thick shell.

---

## 12. Output and downstream contracts

This section covers region extrude only. The outputs of the others are in §9
(`faces.out` of discrete extrude), §10.2 (`geom.out` of edge-only extrude) and §11.1
(`verts.out` and `edges.out` of per-vertex extrude).

After a successful region extrude, the operator exposes one element
buffer, `geom.out`, containing the **lifted duplicate only**:

- Every duplicated vert.
- Every duplicated edge.
- Every duplicated face (the new "top caps").

That is the complete membership. The wall faces and the walls' vertical
edges are **not** in `geom.out`, despite being created by the operator;
neither are any wire edges the operator builds between isolated input
verts and their duplicates (§3.5). The originals — if not deleted — are
also not in the buffer.

The reason is mechanical, not incidental: the region operator does not
maintain its own output tool-flag and sweep it into the slot. It runs the
duplicate sub-operator (§3.4), which has already populated *its* own
output slot with exactly the duplicate verts/edges/faces, and the region
operator forwards that slot wholesale as its own `geom.out`. Walls,
vertical edges, and wire edges are all created in later phases (§4) that
run *after* this forwarding, so they never enter the slot. Concretely:
extruding one quad (or a cube's top face) yields 4 dup verts + 4 dup
edges + 1 cap = 9 elements; two adjacent faces yield 6 dup verts + 7 dup
edges + 2 caps = 15 elements (the seventh edge being the duplicate of the
interior shared edge between the two caps).

Callers iterate the buffer to perform their downstream work — typically a
*translate* sub-operator that displaces the lifted duplicates along a
chosen direction, completing the visible extrusion. Because the slot is
the duplicate region, translating it moves the cap and (because the walls
share the cap's boundary verts) drags the walls along implicitly; the
walls do not need to be — and are not — listed in the slot for this to
work.

Other observable contracts:

- *Index tables are invalidated.* The operator creates and (typically)
  destroys many elements. Any element-index table or cached index from
  before the call is stale by the time the call returns. See
  [`BMESH_API.md`](../BMESH_API.md) on index-table dirty bits.
- *The active face, if it was extruded, becomes the duplicate.* If the mesh's
  active face was in the input, its duplicate becomes active, whatever
  `use_select_history` says and whether or not the originals are deleted
  ([`../BMESH_API.md`](../BMESH_API.md) §9).
- *Selection history, if `use_select_history` was on, is remapped.* An entry
  that was duplicated is replaced by its duplicate, and every other entry is
  dropped.
- *Normals are recomputed on return* from an outermost run (§4.7).

---

## 13. Complexity

Region extrude is linear in the mesh size, not only the input size,
because several steps scan the whole mesh:

- Tagging is O(|`geom`|).
- With `use_keep_orig` clear, the delete decision scans every edge of
  the mesh for the tag, costing O(|E|) plus O(radial) per named edge. Its
  vert test runs either way and visits every vert of the mesh with at
  least one edge, costing O(|V| × average degree), and its face marking
  scans every face. The duplicate sub-operator scans the whole mesh once
  more, and so does the kept-original flip when it runs.
- The duplicate sub-operator is otherwise linear in the input size: one
  vert created per input vert, one edge per input edge, one face per
  input face, plus the boundary-map build, which is one map insert per
  edge with region radial < 2.
- Wall construction is linear in the boundary-map size: one wall built per
  boundary edge. The vertical-edge reuse check (§4.5) is one disk-cycle
  lookup per endpoint per wall — O(1) amortised over all walls because
  each vert sees its own vertical edge created once and looked up at
  most a constant-bounded number of times.
- The delete pass scans the mesh for `DEL` flags and kills at most the
  input.

No allocations beyond the boundary-map and isolated-vert-map (both
proportional to input boundary), the tool-flag bits, and the output
buffer. The operator uses no scratch arrays sized larger than the
boundary; the duplicate sub-operator uses bidirectional hash maps sized
proportional to the input, which dominate. There is no per-input-edge
heap allocation in either case once the maps are sized.

For a region of N input faces with B boundary edges:

- New elements: B walls + N duplicate faces + (depending on input
  topology) up to N×k duplicate verts/edges where k is the average
  per-face vert/edge count. So O(N + B) new elements.
- Time: O(N + B), modulo the duplicate sub-operator's hash-map cost.

---

## 14. Equivalence and testing

Two extrude implementations are considered compatible if, for every
operator-parameter tuple and every input mesh, the post-extrude meshes
are **isomorphic per [`MESH_COMPARISON.md`](../MESH_COMPARISON.md)**.
Floating-point attribute values are compared to within a small tolerance.
Loop-customdata copies are exact.

The order of `geom.out` is part of the contract. It lists the duplicate verts, then the
edges, then the faces, each in the storage order of the duplicates
([`DUPLICATE.md`](DUPLICATE.md) §9). A comparison of the meshes as stored can also check
the order of the copies (§3.4) and, with every wall under one name, which face slots hold
walls (§6), subject to the two exceptions of §7.3. It must leave out what follows from the
order of the walls and of the isolated-vert wires, which is not fixed (§3.5, §4.5): which
wall is in which slot, and the places of the verticals and of those wires.

The stored ends of the isolated-vert wires are fixed (§3.5). So are those of a vertical
whose vert is the first corner of every wall there, or the second corner of every wall
there; a vertical with one wall is the simplest case. Compare these always. The ends of
any other vertical depend on which wall was built first. If both meshes build the walls
in one order, the slots and stored ends of all verticals must agree.

The other three variants can be compared as stored too:

- Discrete extrude: everything. The order of its walls is fixed (§9).
- Edge-only extrude: the places of the copies, the slots that hold walls, and the order of
  `geom.out` (§10.2). Which wall is where, the places of the verticals, and the
  stored ends of a vertical that several walls share follow from the order of the walls. If
  two parallel edges are both named, so do the winding of their walls and, where the two
  lookup directions find different edges, the bottom edges and the data (§10.1). Compare
  these only if both meshes build the walls in one order.
- Per-vertex extrude: everything, the order of both buffers and the stored normals before
  any refresh included (§11.1).

The walls that `use_dissolve_ortho_edges` picks must be the same. The sum, its
order, the fallback and the cutoff of §7.2 are part of the contract, on the
stored normals of §7.1.

The duplicate sub-operator's vert/edge/face maps must exist and be
bidirectional (source ↔ duplicate). An A/B comparison that pins both
maps is much stronger than one that pins only `geom.out`.

Strong A/B cases to cover (and the fixtures from
`bmesh-compat-tests/src/fixtures.rs` they should be built on). Unless a
case says otherwise, `geom` holds each input face with its edges and
verts. A faces-only `geom` is a different call (§3.1) and should be
tested as its own case.

- **Single isolated quad** — the canonical lone-face extrude. All four
  edges are boundary. Two sub-cases, distinguished by surround (§3.2.1,
  §8.1):
  - **Surround-free** (the quad alone, no neighbour on any edge) under
    default `use_keep_orig = false`: the delete pass never runs, so the
    original quad is *kept* (and flipped, §6.1). Result is 4 walls + 1
    duplicate cap + 1 kept original = **6 faces**, 8 verts (4 original,
    4 duplicate). Building the A/B assertion off the old "5 faces"
    count is wrong — the surround-free original is not deleted.
  - **Surround-attached** (the quad shares at least one edge with a
    non-input neighbour face): `any_external == true`, the delete pass
    runs, the original quad is deleted, and the result is 4 walls + 1
    duplicate cap = **5 faces**, 8 verts.
- **3×3 quad grid, centre face selected** — the canonical "interior of
  a larger mesh" extrude. 4 walls + 1 cap; original boundary edges are
  the lower side of the walls; outer ring of the grid stays attached.
- **3×3 quad grid, centre row of three faces selected** — multi-face
  region. 6 walls (the perimeter of the 1×3 strip) + 3 caps; the
  interior edges between the three selected faces are deleted, not
  walled.
- **3×3 quad grid, all nine faces selected** — entire surface extruded.
  Every original edge is interior except the outer ring; 12 walls + 9
  caps; the outer ring of mesh-boundary edges is the wall ring.
- **Single triangle, selected** — n-gon != 4 case, single isolated
  face.
- **Single hexagonal n-gon, selected** — n-gon != 4 case, exercises the
  duplicate sub-operator's variable-length face-create path.
- **Two non-adjacent quads selected** — multi-region test. Two
  independent wall rings + two caps.
- **Two adjacent quads selected, sharing one edge** — single-region
  test with one interior edge. 6 walls + 2 caps, the shared edge is
  deleted.
- **Annulus (face with a hole) selected** — multi-component boundary
  test. Two wall rings (outer and inner), one cap.
- **Non-manifold T-junction, one of the three faces selected** —
  mixed-radial test (§3.3). Wall built between the selected face's
  edge and its duplicate; original edge stays radial 3 (two non-input
  + one wall).
- **Non-manifold T-junction, two of the three faces selected** — the
  second §3.3 case. The T-edge sees the third face, so it is not deleted
  and sets `any_external`; with two input faces it gets no wall. The two
  selected faces become one duplicated patch, and the original T-edge
  keeps only the third face, leaving an unwalled seam.
- **Non-manifold edge, every face selected** — four input faces on one
  edge. The edge is interior (§3.3), deleted, and its duplicate carries
  the same four-face fan.
- **Wire edges in input, with and without `edges_exclude`** — wire
  duplication, and the exclusion that kills the original wire edge
  (§4.6, §8.3).
- **Isolated input verts** — wire-edge creation from §3.5.
- **Flag combinations** — `use_keep_orig`, `use_normal_flip`,
  `use_normal_from_adjacent`, `use_dissolve_ortho_edges`,
  `use_select_history`, `skip_input_flip`. Pick each fixture so the flag
  under test changes BMesh's result. `use_normal_from_adjacent` does
  nothing on a consistently wound surround (§5.2), so use the cube's top
  face under `use_keep_orig` + `skip_input_flip`, or a face with
  mesh-boundary edges and the delete pass running
  (`two_quads_shared_edge`, `corner_of_two_ortho_walls`).
  `use_dissolve_ortho_edges` with the originals kept needs a bent region
  with mesh-boundary edges, such as all of `open_box_cup` (§7.5).
- **Edge-only and per-vert variants** on the same fixtures — these
  cover §10 and §11.1 respectively.
- **Repeated extrude** (extrude, translate, extrude again) — exercises
  `use_normal_from_adjacent` and the wall-winding chain.
- **Orthogonal-surround dissolve test** for `use_dissolve_ortho_edges`
  (§7.2). Extrude one face whose surviving boundary surround is
  *perpendicular* to the cap — e.g. the top face of a cube, whose four
  vertical sides are orthogonal to the top. With the flag on and current
  face normals, each ortho wall is absorbed into its side face. Refresh the
  normals on both sides first: with zero normals the gate picks these walls
  whatever the geometry (§7.1). Always pair it with a
  **coplanar-surround contrast**: extrude the centre face of a flat
  co-planar strip with the flag on; with current normals *nothing*
  dissolves (`|cos| ≈ 1` for the coplanar neighbours), so the result is
  identical to the flag-off run. The contrast is what proves the gate
  keys on orthogonality rather than on "any surround present".
- **Stored-normal tests** for `use_dissolve_ortho_edges` (§7.1, §7.2, §7.5).
  Give both sides the same stored normals, run BMesh without a refresh on
  entry, and require that the stored normals pick other walls than current
  ones would. Cover a stale surround, stale and zero input normals, kept input
  faces, and a named edge with no input face. Then test the two limits: a
  cosine of exactly the cutoff and the next `f32`, and cap normals that
  cancel, sum to the longest fallback length, or sum to the next length. To test
  the order of the sum, name the input faces in an order other than their
  storage order, on normals where the two orders give different lifts. Repeat
  with face slots freed so that the caps are stored in another order than their
  input faces.
- **Live vertex collapse test** for `use_dissolve_ortho_edges` (§7.4).
  Extrude a face that meets *two* orthogonal surrounds at a single
  boundary corner (the `corner_of_two_ortho_walls` fixture). With current
  normals both adjacent walls dissolve, and the shared corner vert is
  reduced to an edge-pair vert and collapsed away. The fixture's other
  two boundary corners each land on the vert list because *one*
  incident wall dissolved there (their shared surround edge), but they
  retain a surviving wall vertical plus their other surround edge and so
  stay degree 3, so the live-degree test declines them — the same fixture
  therefore exercises **both** the collapse branch (the shared corner)
  and the declined branch (the two degree-3 corners).
- **Closed-cup collapse test** for `use_dissolve_ortho_edges` (§7.4).
  Extrude the floor of `open_box_cup` (a floor face ringed by four
  standing walls). With current normals all four walls dissolve and *every*
  floor corner is reduced to an edge-pair vert and collapsed away — the
  cup is **not** spared. This pins the discriminator: the collapse is a
  live-degree-2 test, not a closed/open-region distinction, so the cup
  collapses exactly as the L-fold corner does. Starting from 8 verts,
  the floor's 4 duplicates bring the count to 12, and the 4 corner
  collapses bring it back to 8.

For each, a strong assertion is `CanonicalMesh::from_loopmesh(&lm) ==
CanonicalMesh::from_bmesh(&bm)` after the operator runs on the
identically-constructed input pair.
