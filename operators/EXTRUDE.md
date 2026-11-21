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

The four share a winding-aware side-quad construction and the same loop-data
copy pattern (§5, §6); their topology surgery is otherwise disjoint. Region
extrude is described first and in full (§§2–8); discrete, edge-only, and
per-vertex variants are described as simplifications in §§9–11.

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
| `geom` | mixed element set | The selection. Verts, edges, and faces may all appear; the operator routes each by its kind. A face in `geom` implies its edges and verts are also part of the input (see §2.1). |
| `edges_exclude` | edge → empty map | Edges in this set will *not* get a side wall built between original and duplicate, and (when wire) any wire boundary edge in the set is also killed outright. Useful to suppress walls on particular seams of the input. |
| `use_keep_orig` | bool | If set, leave the original interior in place — both the original and the duplicate exist after the operator, sharing the same boundary side walls. If clear (the default), the original interior is deleted so only the duplicate remains, sharing walls with the surround — **but only when the input has a surround face on some edge.** A surround-free input (an isolated face, or a closed shell) leaves the originals in place even with this flag clear, because the deletion pass is gated on the presence of a surround (§3.2.1). |
| `use_normal_flip` | bool | Reverse the side wall winding. The default winding is chosen so that walls' outward face normals point away from the duplicated face (see §4.2); flipping inverts that choice. |
| `use_normal_from_adjacent` | bool | Take side-wall winding cues from the *surrounding* (un-extruded) face's loop direction rather than the duplicated face's. Used when chaining extrudes (e.g. spin) so successive iterations' side walls stay consistent. |
| `use_dissolve_ortho_edges` | bool | After building the walls, dissolve any boundary wall whose surviving surround face is roughly *perpendicular* to the average lift normal of the extruded region — an "orthogonal edge" wall — absorbing it into that surround. Geared at the extrude-manifold gesture (lifting a face whose neighbours stand at right angles, e.g. the top of a box) where the operator would otherwise leave a thin sliver wall on each already-perpendicular side. The gate reads cached face normals; see §7.1–§7.2 for the exact predicate and the normal-validity precondition. |
| `use_select_history` | bool | Carry the editor's selection history across the extrude: where the history names an element that's been extruded, rewrite the entry to name the duplicate. Pure bookkeeping; topology is unaffected. |
| `skip_input_flip` | bool | If set, do not flip the normals of the original input faces when `use_keep_orig` is on. Used by chained operators (e.g. spin) that want to keep the original orientation rather than let extrude flip them as part of its kept-original cleanup. |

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
deleted when the delete pass runs (the default *and* a surround on some
input edge) or kept otherwise — with `use_keep_orig`, or for a surround-free
input even under `use_keep_orig = false` (§3.2.1).

---

## 2. The structural picture

Region extrude is best understood by classifying every element of `geom` by
its role and then applying surgery class by class. The classes the operator
distinguishes (informally first, formally in §3):

- **Input faces** — every face in `geom`. These will be *duplicated*. Their
  originals are deleted only when the delete pass actually runs — i.e. when
  the selection touches a surround (non-input) face on some input edge
  (`any_external == true`) and `use_keep_orig` is clear. A surround-free
  input keeps its originals even with `use_keep_orig` clear (see §3.2.1).
- **Input edges** — every edge in `geom`, *plus* every edge of an input
  face. Two kinds matter, distinguished by their *region radial count* — how
  many of the radial faces of the edge are input faces:
  - **Boundary edge** — region radial count of 1 (manifold boundary of the
    region) or, when the operator declines a non-manifold case, of 0
    (wire-style input). Boundary edges get a side wall built; their
    duplicate's edge becomes the "top" side of the wall.
  - **Interior edge** — region radial count ≥ 2 with no non-input face
    adjacent. These edges are *fully inside* the region. They are still
    duplicated (so the duplicated faces have edges to bind to), but get no
    side wall, and the original is deleted along with the rest of the
    interior *when the delete pass runs* (`any_external == true`). If the
    whole input is surround-free, the delete pass never runs and the
    interior edge survives alongside the kept originals (see §3.2.1, §6).
- **Input verts** — every vert in `geom`, *plus* every vert of an input
  edge, *plus* every vert of an input face. Each is duplicated. Whether the
  original is deleted is decided by the *vert deletion test* in §3.3.
- **Isolated input verts** — verts that are flagged "input" by the caller
  but whose every incident edge and face is *also* input or otherwise marked
  for deletion. These verts have nothing to anchor a wall to and would
  otherwise become orphaned by the deletion phase. They are connected to
  their duplicates by a fresh wire edge (§3.5).
- **Wire input edges** — edges in `geom` with no face on either side. These
  duplicate but get no side wall (no face context to wind a quad against);
  they may also be suppressed entirely by `edges_exclude`. See §8.3.

The simple worked case — a 3×3 quad grid with the centre face in `geom`,
nothing in `edges_exclude`, defaults elsewhere — looks like:

```
                                                    ┌────┐
       ┌────┬────┬────┐       ┌────┬────┬────┐      │┌──┐│
       │    │    │    │       │    │    │    │      ││  ││
       ├────┼────┼────┤       ├────┼────┼────┤      │└──┘│
       │    │ TT │    │  -->  │    │ ←← │    │      └────┘
       ├────┼────┼────┤       ├────┼────┼────┤
       │    │    │    │       │    │    │    │
       └────┴────┴────┘       └────┴────┴────┘
                                                duplicated face,
            before                 after        viewed in side-on lift
```

The centre face's four edges are all region-boundary: their non-input radial
face is one of the four neighbours. The centre face itself is duplicated;
the duplicate inherits the face's customdata and loops. The four original
edges and the centre face get marked for deletion; four new vertical edges
spring up between original and duplicate verts; four side-wall quads are
built spanning each boundary edge to its duplicate. After the deletion
phase, the original centre face is gone and the four neighbouring faces
remain attached to the *original* boundary edges, which now also serve as
the bottom side of the four walls. The duplicate face is the new top cap,
ready to be translated upward by the caller.

The rest of this document walks every phase and edge case of that procedure
to handle multi-face regions, isolated input verts, mesh-boundary edges,
non-manifold radials, `use_keep_orig`, the various winding flags, and the
optional ortho-edge dissolve.

---

## 3. The phases

The operator runs five phases. Phase ordering matters because later phases
read flags set by earlier ones, and the duplicate sub-operator (§4) needs
the deletion flags to be settled before it runs.

1. **Tag input.** Mark every input element (face, edge, vert) with a fresh
   operator-scratch flag, plus every implied element (faces' edges and
   verts, edges' verts).
2. **Decide what to delete.** Walk the input edges and verts; mark each one
   that should be deleted because it sits strictly inside the region with
   the *delete* flag. This is the phase that distinguishes boundary edges
   (kept, used as the wall's lower side) from interior edges (deleted).
3. **Duplicate and side-link.** Run the *duplicate* sub-operator on the
   input set; it produces a duplicate of every input vert / edge / face,
   plus an old→new boundary map of the boundary edges, plus an old→new
   isolated-vert map of the lone input verts. Track that map.
4. **Build the walls.** For each boundary edge, look up its duplicate via
   the boundary map and build a four-vert quad spanning the two; copy
   loop-customdata from the other radial loop across the original edge
   onto the wall (§4.3).
   For each isolated input vert, build a wire edge spanning original and
   duplicate (§3.5).
5. **Delete the originals.** If the region had any face neighbour outside
   the input (i.e. some boundary edge had a non-input face on it), run the
   delete sub-operator on the elements flagged in phase 2. This removes the
   original interior; the boundary edges remain, now functioning as the
   walls' lower side.

If `use_keep_orig` is set, phase 5 is skipped entirely and phase 2 also
makes no delete-flag decisions — both the original interior and the
duplicate persist, sharing their boundary edges via the walls. Phase 4's
walls then sit *between* two living copies of the region.

The rest of this chapter unpacks each phase.

### 3.1 Phase one — flagging the input

Tagging uses two operator-scratch flag bits, freshly pushed at the start of
the operator (see [`BMESH.md`](../BMESH.md) §7 on the layered tool-flag
system). One bit, conceptually `INPUT`, marks every input element; the
other, `DEL`, marks elements that phase 5 should delete.

Tagging is *closed under implication*. The user's `geom` set may name a
face without naming its edges; the operator implies them:

- For every input face, also flag its loop-edges as `INPUT`, and recursively
  their endpoints as `INPUT`.
- For every input edge, also flag its endpoints as `INPUT`.
- Input verts named directly stay flagged whether or not any incident edge
  or face is also input.

After this closure, the `INPUT` set is precisely the union of (named verts,
endpoints of named edges, verts of named faces, named edges, edges of named
faces, named faces). This is the input boundary; the rest of the mesh is
untouched.

### 3.2 Phase two — deciding what to delete

The deletion question is: *which input elements are strictly inside the
region?* A face is strictly inside if it's input (trivially). An edge is
strictly inside if all its radial faces are input. A vert is strictly
inside if all its incident edges and faces are also marked for deletion.

The walk:

```rust
fn decide_deletes(mesh: &mut Mesh, inp: FlagBit, del: FlagBit) -> bool {
    let mut any_external = false;

    // Edges: an input edge is interior iff its whole radial is input
    // *and* the radial has at least 2 faces. Manifold boundaries (radial
    // 1) are interior with respect to the deletion question — there's no
    // surround on the other side that needs them — but the algorithm
    // treats them as boundary for *wall*-construction purposes (§5).
    for e in mesh.edges_iter().filter(|e| has_flag(e, inp)) {
        let mut all_input = true;
        let mut count = 0;
        for f in mesh.radial_faces(e) {
            count += 1;
            if !has_flag(f, inp) {
                all_input = false;
                any_external = true;
                break;
            }
        }
        if count > 1 && all_input {
            set_flag(e, del);
        }
    }

    // Verts: interior iff all incident edges and faces are themselves
    // input-or-deleted, after the edge pass has settled.
    for v in mesh.verts_iter().filter(|v| has_flag(v, inp)) {
        let any_non_input_edge = mesh.edges_of_vert(v)
            .any(|e| !has_flag(e, inp) || !has_flag(e, del));
        let any_non_input_face = mesh.faces_of_vert(v)
            .any(|f| !has_flag(f, inp));
        if !any_non_input_edge && !any_non_input_face {
            set_flag(v, del);
        }
    }

    // Faces: every input face is, by definition, "interior" to the input.
    for f in mesh.faces_iter().filter(|f| has_flag(f, inp)) {
        set_flag(f, del);
    }

    any_external
}
```

A wire vert (no incident faces, no incident edges) flagged as input is
treated as an isolated input vert and handled via §3.5 instead — the
deletion test ignores it because the test only fires on verts that *have*
incident geometry.

The boolean `any_external` records whether phase 5 actually has anything
to do: if no boundary edge ever saw a non-input face, the entire input
forms a closed shell with no outside neighbour, and there's no original
"interior" worth deleting (everything in the input shares walls with
duplicates only). In that case phase 5 short-circuits.

#### 3.2.1 The `any_external` gate governs *every* deletion, faces included

The `DEL` flag set on faces (and on interior edges and verts) is a
*candidate* mark, not a commitment. Whether phase 5 acts on it at all is
decided by the single `any_external` verdict computed
above: **the delete pass runs if and only if at least one input edge has
a non-input face on its radial.** This is one all-or-nothing verdict for
the whole operator invocation — there is no per-face decision. When it is
true, every `DEL`-flagged element is removed (so every input face is
deleted, exactly as the simple worked case suggests). When it is **false**
— the input selection had a surround face on *none* of its edges — the
delete pass never runs, and so:

- **No input face is deleted.** The originals persist in place, even
  though `use_keep_orig` is clear, *because there was no surround to
  detach them from.* The `DEL` flag they carry is simply never acted on.
- **No interior edge or vert is deleted** either, for the same reason
  (none were `DEL`-flagged anyway when the whole input is surround-free,
  but even if they were, the un-run delete pass leaves them).
- **The kept originals are then flipped** (§6.1) — the same flip the
  `use_keep_orig` path performs — because the originals are now in the
  same "kept alongside duplicates, ringed by walls" configuration that
  `use_keep_orig` produces. The flip is gated on "the delete pass did
  *not* run," not on the `use_keep_orig` parameter, so a surround-free
  input under `use_keep_orig = false` is flipped too (unless
  `skip_input_flip` is set).

The consequence is the load-bearing surprise for an implementer: **with
`use_keep_orig = false`, a selection that has no surround face on any of
its edges produces the *same* topology the `use_keep_orig = true` path
would — original kept (and flipped), duplicate cap built, walls between
them.** The `use_keep_orig` flag only changes the outcome when the input
*does* have a surround somewhere; for a fully surround-free input the two
settings coincide. The discriminator that makes the originals vanish is
*the presence of a surround face on an input edge*, not the
`use_keep_orig` flag.

What counts as "surround-free"? An input edge contributes a surround when
its radial cycle holds at least one face that is *not* in the input. So:

- An **isolated single face** (every edge mesh-boundary, radial 1, the
  one face being the input) is surround-free → original kept and flipped.
- A face **welded into a larger mesh** on at least one edge (that edge has
  an un-selected neighbour face) is *not* surround-free → that one
  external edge sets `any_external = true`, and then *every* input face of
  the invocation is deleted, including any face of the same selection that
  happened to be locally isolated.
- A **closed shell** with no outside (e.g. all six faces of a cube
  selected) is surround-free → originals all kept and flipped, no walls
  (every edge is interior); see §8.8.
- A **single face of a closed solid** (e.g. just the top face of a cube)
  *is* surround-touching: each of the top's four edges has a side face of
  the cube as a non-input radial → `any_external == true` → the original
  top is deleted. A cube extruded on its top this way goes from 6 faces
  to 10: the 5 surviving cube faces (4 sides + bottom) + 4 new walls + 1
  duplicate cap, with the original top gone. This is the direct positive
  contrast to the surround-free closed-shell case above — a single
  surround on an input edge flips the verdict from "kept" to "deleted."

Because the verdict is global, the rule "isolated inputs are preserved"
is only correct when the *entire* selection is surround-free. A locally
isolated face sharing a selection with a surround-touching face is *not*
preserved — the surround elsewhere flips the global verdict and deletes
it along with the rest.

This gate is what an A/B harness must reproduce. A common shortcut on the
BMesh side is to post-kill the surviving original input faces so the
result matches a "duplicate always replaces original" implementation; if
the implementation under test instead *keeps* surround-free originals (as
BMesh does), the harness must drop that post-kill and compare the kept-
original topology directly.

The asymmetry between "edge interior iff full radial is input AND radial ≥
2" and "vert interior iff all incident edges and faces are input or
deleted" is important. A vert sitting on the mesh boundary, with one of
its incident edges being a manifold boundary of the input, must still
*survive* phase 5 — it's the lower-left corner of a wall and the walls
need both their endpoints in place. The vert's incident manifold-boundary
edge has radial 1 so it never got the `DEL` flag from the edge pass; the
vert's test sees that edge as not-deleted and therefore keeps the vert.

### 3.3 Non-manifold and the "input touches more than two of my radial" case

A non-manifold input edge — radial 3 or more, some input, some not — is
treated as a boundary edge. The edge is not deleted (it has a non-input
radial face that wants to keep using it), and a wall is built between it
and its duplicate. The wall's existence raises the edge's region radial
count by one; the original edge becomes radial 4 (one input face moved
away, one wall added, and the remaining non-input radials), which is still
non-manifold. This is the unique correct outcome — the operator does not
try to manifold-ise a non-manifold input. An A/B test should pin this no-
manifold-isation outcome.

A non-manifold input edge whose *every* radial is input — e.g. four input
faces meeting at one edge — is still classified interior by the edge pass
(all radial faces are input, radial > 1). It gets the `DEL` flag, gets
duplicated, and the duplicate carries the same radial fan. No wall is
built. Whether the duplicate is itself non-manifold (it is) is a property
the caller inherits.

### 3.4 Phase three — the duplicate sub-operator

Phase three delegates to the *duplicate* sub-operator, which is a
free-standing operator: a self-contained "deep-copy this set of elements
into freshly-allocated counterparts and return the source-↔-duplicate
maps" pass. Conceptually:

- For each `INPUT`-flagged vert, create a fresh vert at the same position
  with attribs copied from the source. Record `source → duplicate` and
  `duplicate → source` in a *vert-map* (bidirectional so callers can walk
  either way).
- For each `INPUT`-flagged edge, create a fresh edge between the
  duplicates of its two endpoints. Record the source/duplicate pair in an
  *edge-map*. *Additionally*, if the edge's region radial count is less
  than 2 (i.e. one input face on it, or none — that is, a boundary edge),
  record it in a separate *boundary-map* — this is what phase 4 will scan.
- For each `INPUT`-flagged face, create a fresh face binding the duplicate
  verts in the same loop order, with attribs and loop-customdata copied.
  Record in a *face-map*.
- For each input vert that turns out to have no input edge and no input
  face on it (so it sits alone in the input set with respect to the
  selection it came in via), record it in a separate *isolated-vert-map*
  — these will get wire edges added in §3.5.

The duplicate sub-operator's *boundary-map* has the precise semantic phase
4 needs: it is keyed exactly on the input edges whose region radial count
is at most 1, which by §3.2 are exactly the edges that should get walls.
"At most 1" rather than "exactly 1" because input wire edges (radial 0)
are also in the map; phase 4 then has to choose what to do with them
(§8.3).

Crucially, the operator at this point is still preserving both originals
*and* duplicates: the originals haven't been deleted yet. Phase 4 reads
the originals' radial cycles for winding decisions and Phase 5 deletes
them at the end.

### 3.5 Isolated input verts

An isolated input vert is one named in `geom` but with no input edge or
face touching it after closure. After duplication it has a duplicate at
the same position but nothing connecting them. To keep the duplicate from
being a true orphan, the operator builds a wire edge between original and
duplicate, picking the endpoint pair so the new edge winds consistently
with any wire-endpoint state the original already had (so that subsequent
extrudes of the chain continue to grow outward).

The isolated-vert pass also runs after every other wall has been built, so
it can use a "no-double" creation protection (skip creating an edge if
one already exists between the two endpoints) to avoid producing
duplicate wires when the same source vert is named twice in the input
through different paths.

---

## 4. The wall-construction phase (phase four)

After phase three, every boundary edge has a known duplicate. Phase four
walks the boundary-map and builds one wall per entry:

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
creation plus, in phase 5, element deletion.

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
3. **`use_normal_from_adjacent` on.** Take winding cues from a *non-input*
   neighbour face of the boundary edge — i.e. from the *surround* of the
   region — rather than from the duplicated face. Used by chained
   operators (`spin` being the canonical case) where the duplicate face's
   normal at iteration N+1 is determined by iteration N's wall, not by
   the original face. This option allows the chain to grow with
   consistent normals all the way around a closed loop.

In all three modes, the resulting wall's outward normal is well defined.
What `use_normal_flip` does is flip the *meaning* of the choice; the
operator builds a normal-consistent wall either way.

### 4.3 Wall loop customdata

A wall has four loops, and all four are filled from a **single source
loop pair** read across the *original* boundary edge. The wall is built so
that its first loop sits on the original edge `e_old`, running from
`v1_old` to `v2_old` (the §5 winding rule guarantees this ordering). Label
the wall's four loops in cycle order starting from that edge:

```
              l_far_1 ──── e_dup ──── l_far_2        (duplicate side, top)
                  │                       │
                  │                       │
              l_near_1 ─── e_old ──── l_near_2       (original side, bottom)
```

- `l_near_1` sits at `v1_old`, `l_near_2` at `v2_old` — the two loops on
  the original edge.
- `l_far_2` sits at `v2_dup`, `l_far_1` at `v1_dup` — the two loops on the
  duplicate edge.

The source is the **other loop across `e_old`** — i.e. the loop belonging
to whatever face shares the original edge with the wall, found by stepping
once around `e_old`'s radial cycle from the wall's own loop. Call that
face the *source face* and its two loops on `e_old` the *source loops*. By
endpoint:

- The source loop at `v1_old` (call it `src_1`) is copied to **both**
  `l_near_1` and `l_far_1` — the near and far corners that sit over
  `v1_old`'s column.
- The source loop at `v2_old` (`src_2`) is copied to **both** `l_near_2`
  and `l_far_2` — the corners over `v2_old`'s column.

So each *column* of the wall (the near corner on the original edge and the
far corner directly above it on the duplicate edge) inherits the single
source-loop value at that column's original vertex. The wall therefore
reads as a vertical extrusion of the source face's corner data: the top
and bottom of each side carry identical attributes, and any across-edge
gradient the source face had is reproduced left-to-right across the wall.

**Which face is the source face is the load-bearing detail, and it is
decided uniformly by "the other radial loop across `e_old`":**

- **Surround present (the original edge had a non-input face).** The
  source face is that *surround* face, and the wall becomes attribute-
  transparent between the surround and itself: the surround's per-corner
  values flow continuously over the wall into the lifted duplicate.
- **No surround (the original edge was a mesh boundary — only the selected
  face was attached).** The other radial loop across `e_old` is the
  *original selected face's own loop* on that edge. The wall therefore
  inherits the **original selected face's per-corner data at `v1_old` and
  `v2_old`** — *not* default-zero. Concretely: the source loops are the
  two loops the about-to-be-relifted face had on `e_old`, at exactly those
  two verts, mapped column-for-column as above.

The two cases are the *same rule* — "copy from the source loops across
`e_old`" — differing only in which face happens to supply that loop. There
is no special-cased zero for the no-surround case; the only configuration
that yields default loop data is one where `e_old` has *no* other radial
loop at all (a genuinely isolated wire edge with no face on either side —
see §8.3), which never arises for a face-region boundary edge because the
original selected face always furnishes that loop.

A worked check on `two_quads_shared_edge` extruding face 0 (corner UVs
`(0,0),(1,0),(1,1),(0,1)` at verts `v0,v1,v2,v3`): the shared edge
`v1–v2` is a surround edge, so its wall sources from the surround face's
loops — `(1,0)` at `v1` and `(1,1)` at `v2`. The three mesh-boundary edges
have no surround, so each sources from face 0's own loops: the `v0–v1`
wall gets `(0,0)` and `(1,0)`; the `v2–v3` wall gets `(1,1)` and `(0,1)`;
the `v3–v0` wall gets `(0,1)` and `(0,0)`. Every wall column carries the
same value top and bottom. This is the behaviour an A/B test pins; the
earlier "no surround → default zero" reading was wrong.

In all cases the duplicate face's *own* loop customdata is untouched by
wall construction — it was set by the duplicate sub-operator in §3.4 from
the original face's loops. So when the source is a surround face that
carried a UV seam exactly on the boundary edge, the seam ends up split:
the wall's loops take the surround-side values, while the duplicate cap's
adjacent loops keep the duplicated face's values. That split is the
intended outcome for a tool that separates two regions that used to be
one.

The face-level customdata (per-face material, smoothness flags, the
seam/sharp hflags on the wall face itself) is copied from the same source
face onto the wall, so the wall reads as an extension of its source. The
hflag merge rule for the new *vertical* edges is described in §4.4.

### 4.4 Vertical edge hflag inference

The two vertical edges of a wall (between `v1_old`-`v1_dup` and
`v2_old`-`v2_dup`) are not duplicates of anything; they're fresh edges
that the wall needs as its left and right sides. Their persistent hflags
(seam, sharp, smooth — see [`BMESH.md`](../BMESH.md) §6 on hflags) are
inferred from the surround:

- For each of the two endpoint verts, walk the disk cycle through the
  *originally-existing* manifold-interior edges (radial ≥ 2, not a
  mesh-boundary), and look at their hflags.
- The new vertical edge gets *enabled* hflags only if at least one
  surround edge had them enabled (so seam-flag propagation is permissive).
- The new vertical edge gets *disabled* hflags only if *all* surround
  edges had them disabled (so smooth-flag preservation is conservative).

This is a small heuristic but it matters: a chain of extrudes along a
seam should propagate the seam flag down the new vertical edges; a chain
along a smooth surface should keep the verticals smooth. An A/B test
should pin this hflag inference against BMesh.

If both endpoints have no surround interior edges to read (e.g. an
extrude of an isolated face), the new vertical edges take default hflag
values.

### 4.5 Vertical edge sharing

The wall's two vertical edges are *shared with their neighbouring wall*
where the same vert sits on two boundary edges. Concretely: when phase 4
processes boundary edge `e1` and creates a vertical edge at endpoint `v`,
and then processes boundary edge `e2` that also has `v` as an endpoint,
the second wall reuses the same vertical edge — it doesn't create a
parallel one. The check is "does an edge already exist between `v_old`
and `v_dup`?"; if yes, reuse; if no, create.

This is what gives a multi-edge region's walls a clean *ring*: each
boundary vert contributes exactly one vertical edge to the wall ring,
shared between the two walls that meet at that vert. Without sharing, the
ring would be a stack of independent quads with paired-but-distinct
vertical edges, leaving wire edges threaded through the ring.

### 4.6 `edges_exclude`

The `edges_exclude` slot is checked twice per boundary edge:

- *Before wall construction.* If the edge is wire (radial 0) *and* in
  `edges_exclude`, the duplicate edge is killed outright (and any
  endpoints of that duplicate that have become orphaned by the kill are
  killed too). The original wire edge stays where it is. This handles the
  "user excluded a wire edge but the duplicate would otherwise have been
  a stranded wire" case.
- *For wall construction.* If the edge is in `edges_exclude` (wire or
  not), the wall face for this edge is not built. The original and
  duplicate edges both exist, with no wall stitching them — the
  exclusion is "build no wall here".

The two checks together let a caller surgically suppress walls at chosen
seams (e.g. where they want a hole left in the side of the lifted region)
while still extruding the duplicate cleanly.

### 4.7 Wall stored face normal

A freshly-built wall is a brand-new quad with no normal of its own — the
face-create call leaves its cached face normal uninitialised. The operator
does **not** recompute a geometric normal for the wall. Instead, in the
**same** customdata-copy pass that fills the wall's loops (§4.3), it copies
the *whole face attribute block* — including the **cached face normal** —
from the **source face** onto the wall. The source face is the same one
§4.3 names: the face on the other radial loop across the wall's base edge
`e_old`. For a face-region boundary edge that source is:

- the **surround** face, when the original edge had a non-input neighbour;
  or
- the **original selected face itself**, when the edge was a mesh boundary
  (no surround). After the kept-original handling has run, this is the
  selected face *at its current winding*.

So the wall's stored normal is **inherited verbatim from its base-edge
neighbour's stored normal at copy time** — it is not derived from the
wall's own four corners (which may even be degenerate, see below). This is
a direct field copy of the cached normal, not a recompute: whatever value
the source face carries in its normal cache at the instant the wall is
built becomes the wall's normal, and nothing later refreshes it unless a
normals-update pass runs over the wall.

The **timing relative to the kept-original flip (§6.1) is load-bearing,
and it is subtle** — easy to get backwards. The order of events, for the
surround-free / `use_keep_orig` path where the originals are kept, is:

1. **Walls are built**, and in the same per-wall customdata-copy pass the
   wall's whole face block — including the cached face normal — is copied
   from the source face. The kept-original flip *has not run yet*. So at
   the instant the copy happens, the source kept-original face is still at
   its **input winding** and still carries its **input stored normal** `+n_i`.
   That `+n_i` is what lands in the wall's normal cache, by a direct field
   copy (not a recompute).
2. **Then the kept-original flip (§6.1) runs**, after every wall is built
   and before the operator returns. The flip reverses the *kept-original
   face's* loop winding and negates the *kept-original face's* stored
   normal (`+n_i → −n_i`). The flip touches only the kept input faces. The
   walls are distinct faces that already exist with their normals filled;
   nothing in the flip pass revisits them.

The conclusion an implementor must take away is therefore the opposite of
the naive reading. The wall does **not** carry `+n_i` because "the source
was already un-flipped at copy time and stays that way" — the source is
*not* un-flipped at the end; it ends up flipped to `−n_i`. The wall carries
`+n_i` because the **copy happened before the flip** (capturing the input
`+n_i`), and the flip that later negates the *source's* stored normal does
**not** propagate into the already-built wall's cached normal. The wall and
its source kept-original part ways the moment the wall is built; the wall is
frozen at the pre-flip value, the kept original moves on to the post-flip
value. A consumer reading wall normals immediately after extrude therefore
sees the wall's *pre-flip* inherited `+n_i`, even though the kept original
beside it now reads `−n_i`.

This rule matters whenever a downstream pass reads wall face normals
*before* any normals-refresh — most importantly [`SOLIDIFY.md`](SOLIDIFY.md)
§4.4 (fallback 1) and §7.4, where the non-manifold-vertex normal is
accumulated from the **stored** normals of the post-extrude incident faces
(duplicate wings **and** walls). The duplicate wing is a freshly-built cap
with mirrored winding, so its stored normal is `−n_i`. The wall carries the
pre-flip inherited `+n_i`, as just derived. So the (wing, wall) pair at a
shared duplicate vertex contributes **exactly opposite** stored normals
(`−n_i` and `+n_i`), and a symmetric fan of such pairs cancels.

This is exactly what the live oracle shows on the non-manifold solidify
fixture: at a duplicated spine vertex with three incident (wing, wall)
pairs, the three walls carry stored normals `{+x, +z, +z}` while the three
duplicate wings carry `{−x, −z, −z}` — sign-for-sign opposite, so the
`π/2`-weighted sum over the six faces cancels to zero (modulo the
single-precision residual examined in [`SOLIDIFY.md`](SOLIDIFY.md) §7.4).
The walls reading the *un-flipped* `+n_i` is precisely what makes the fan
symmetric; if an implementation instead copied the source's *post-flip*
`−n_i` onto the wall (the mistake the timing makes seductive), the (wing,
wall) pairs would *reinforce* (`−n_i` and `−n_i`) instead of cancelling,
and the duplicate spine vertex would shoot off along a spurious direction —
the falsified mechanism this fixture exists to retire.

A degenerate wall (a zero-area quad, which is exactly the pre-offset state
in solidify) has **no** meaningful geometric normal of its own; the
inherited stored normal is the only sensible value, and an implementation
that instead recomputes the wall's geometric normal at that moment gets zero
and diverges. See [`SOLIDIFY.md`](SOLIDIFY.md) §7.4 for the worked
consequence.

---

## 5. Wall winding — the full rule

Section 4.2 sketched the three winding-mode options. The full rule, in
pseudocode and accounting for both flags simultaneously, is:

```rust
fn wall_winding_vert_order(e_old: EdgeRef, e_dup: EdgeRef,
                           use_normal_from_adjacent: bool,
                           use_normal_flip: bool) -> [VertRef; 4] {
    let edge_normal_flip = if !use_normal_from_adjacent {
        // Orient as a loop of e_dup (the duplicate) — picks up the
        // duplicate face's winding.
        if let Some(l) = e_dup.first_loop() {
            !(l.v == e_dup.v1)
        } else {
            // e_dup had no faces yet — fall back to the original's loop
            // direction, with the sign flipped to match.
            !(e_old.first_loop().map_or(true, |l| l.v == e_old.v1))
        }
    } else {
        // Take cues from the original (surround) face.
        !(e_old.first_loop().is_some_and(|l| e_old.v1 != l.v))
    };

    if edge_normal_flip == use_normal_flip {
        [e_old.v1, e_old.v2, e_dup.v2, e_dup.v1]
    } else {
        [e_old.v2, e_old.v1, e_dup.v1, e_dup.v2]
    }
}
```

The four verts are then handed to face-create in the same order. The
edges around the quad come from `[e_old, side_a, e_dup, side_b]` where
`side_a` is the freshly-shared vertical edge at the first endpoint of the
chosen winding and `side_b` is the vertical edge at the second. Both
sides may exist already from a previous wall (the §4.5 sharing rule); if
not, they're created.

The intuition for the rule: *the wall must contribute a loop on `e_dup`
that runs opposite to the duplicate face's loop on `e_dup`.* That's the
radial-consistency requirement (see [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§4). Picking `edge_normal_flip` from `e_dup`'s first loop and then
flipping if `use_normal_flip` is asserted gives exactly that. The
`use_normal_from_adjacent` branch is the *fallback* for chained extrudes
where the duplicate face hasn't been linked into anything else yet — its
first loop's direction is just whatever the duplicate sub-operator gave
it, which may not be what the caller wants in iteration two of a spin
chain. Reading from the original's loops instead makes the chain
self-consistent.

---

## 6. Phase five — deletion

If phase 2 found at least one boundary edge with a non-input neighbour
(`any_external == true`), phase 5 runs. **If `any_external == false`,
phase 5 does not run at all — including for faces** (§3.2.1): the input
was surround-free, so its originals are kept (and flipped, §6.1) and the
rest of this list does not apply. When phase 5 *does* run:

- Delete every face flagged `DEL`. This is every input face.
- Delete every edge flagged `DEL` *if it would be orphaned*. This is every
  edge whose only adjacent faces were input faces — i.e. exactly the
  interior edges. Boundary edges have a non-input neighbour and survive.
- Delete every vert flagged `DEL`. This is every input vert with no
  surviving incident edge or face — i.e. interior verts of a multi-face
  selection. Boundary verts have at least one survivor (the boundary
  edge) and survive.

After phase 5:

- Original interior faces are gone.
- Original interior edges are gone.
- Original interior verts are gone.
- Original boundary edges remain, now wrapped around the duplicate region
  via the walls.
- Original boundary verts remain, each connected to its duplicate by a
  vertical edge of a wall.
- Duplicate verts, edges, and faces are all present.
- Wall quads connect originals to duplicates around the boundary ring.

If `use_keep_orig` is set, phase 5 is skipped and the original interior
also persists, sharing its boundary with the duplicate region through the
walls. This is useful for chained operators (e.g. *spin*) that need both
copies for the next iteration, and for *solidify* (§11.2).

### 6.1 The post-delete flip of kept originals

A subtle invariant runs **whenever the originals are kept** — and not when
`skip_input_flip` is set. After the walls are built and before the
operator returns, every original input face has its normal flipped. The
reasoning: the originals stay in place and now have the walls on the
"outside" of where they used to live; their outward normals would point
*into* the cavity formed by the walls if not flipped. Flipping them makes
their normals point outward again, consistent with a closed double-shell
view of the result.

The precise gate is "**the delete pass did not run**" — i.e.
`any_external == false` — *not* the `use_keep_orig` parameter. There are
two ways the originals end up kept, and both trigger the flip:

- `use_keep_orig` is set (phase 5 deliberately skipped); or
- `use_keep_orig` is clear but the input was surround-free, so
  `any_external == false` and the delete pass never ran (§3.2.1).

`skip_input_flip` is the escape hatch for callers (spin, again) who know
they want the originals' orientation preserved across iterations and
will handle normals separately.

When the delete pass *does* run (`any_external == true`, regardless of
`use_keep_orig`), the originals are gone, so the flip question doesn't
arise.

---

## 7. The optional ortho-edge dissolve

`use_dissolve_ortho_edges` runs only when set, and only after phase 4's
walls are all built and phase 5's deletion has settled. Its purpose is to
absorb a wall back into its surround whenever the wall stands at a *right
angle* to the lift — an "orthogonal edge" wall — rather than leaving a
needle-thin sliver face perched on the side of an already-perpendicular
neighbour. The canonical use is the *extrude-manifold* gesture: lifting
the top face of a box where the box's vertical side faces are
perpendicular to that top. Without the dissolve, each lifted top edge
sprouts a thin wall trapped between the rising cap and the side it grew
out of; with it, those walls merge into the side faces so the box simply
grows taller with clean corners.

### 7.1 Precondition — cached face normals must be valid

The dissolve test is a comparison of two **cached face normals** (§7.2),
and it is only meaningful when those caches hold the faces' true
geometric normals. The operator does *not* recompute normals itself: it
reads whatever `face.normal` each face currently carries. In a host that
keeps face normals up to date across edits (the usual editing context)
this is exactly the geometric normal. In a context where face normals
have never been computed — freshly built faces whose normal cache is
still zero, or a mesh edited without a normals refresh — the test
degenerates: a zero surround normal makes the dot product zero
regardless of geometry, so the gate fires for *every* boundary wall
that has a surviving surround, dissolving walls the geometric test would
have kept.

An implementation matching this operator must therefore decide, against
its reference, whether the dissolve runs against *live* normals or
against a possibly-stale cache, and reproduce the same choice. The
predicate below is stated in terms of the cached normals the operator
actually reads; a parity test that wants to exercise the *geometric*
predicate must ensure both sides enter the operator with valid face
normals (see §14).

### 7.2 The gate — orthogonality of surround to the average lift normal

Two quantities drive the gate:

- The **average lift normal** `n_avg`: the sum of the duplicate cap
  faces' cached normals, normalised. If that sum normalises to zero
  (e.g. the caps' normals cancel, or all are zero), fall back to `+Z`.
- The **surround normal** `n_s`: the cached normal of the single face
  that survives on the original boundary edge after phase 5. This face
  exists only when the original edge is, *after deletion*, a true
  boundary edge — exactly one incident face. That face is the surround:
  the un-extruded neighbour the wall was stitched against.

For each boundary-map entry, the wall is marked for dissolution when
**the surround is perpendicular to the average lift normal**:

```rust
fn wall_dissolves(n_avg: Vec3, e_orig: EdgeRef) -> Option<FaceRef> {
    // Only a wall whose original edge is now a genuine boundary edge
    // (one surviving face) has a surround to merge into.
    if !e_orig.is_boundary() {
        return None;            // no surround → never dissolve
    }
    let surround = e_orig.any_loop().face();   // the lone survivor
    let cos = n_avg.dot(surround.normal());     // both cached normals
    if cos.abs() <= 1e-4 {
        Some(surround)          // ~90° between surround and lift → dissolve
    } else {
        None                    // any non-right angle → keep the wall
    }
}
```

The threshold `1e-4` is a fixed near-zero cutoff on the cosine, so the
gate accepts roughly the band within a hundredth of a degree of a right
angle. The test is on the **absolute** value of the cosine, so it makes
no distinction between a surround tilted `+90°` and one tilted `−90°`;
either orientation that puts the surround edge-on to the lift qualifies.

The orientation of the test is the load-bearing detail and the easy one
to get backwards: **the gate fires when surround and lift are
orthogonal (`|cos| ≈ 0`), and is *blocked* when they are coplanar
(`|cos| ≈ 1`)**. A wall whose surround lies *in the same plane* as the
cap (a coplanar neighbour, `|cos| ≈ 1`) is deliberately kept — that wall
is a real fold the user introduced by lifting one face out of a flat
patch, and absorbing it would silently re-flatten the extrusion.

### 7.3 The merge — joining the wall into its surround, and what gets recorded

For every wall the gate selects, the operator immediately performs the
merge, in lock-step with the boundary walk:

1. *Join* the wall face with its surround by killing the shared original
   edge between them, using the join-face-kill-edge Euler operator (§8.4
   of [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)). The wall
   and the surround coalesce into a single larger face. The original
   boundary edge disappears in the join.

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
2. *Just before* the join — while the wall face and its two side
   (vertical) edges still exist — the operator records the merge's
   imprint for §7.4. Two distinct things are recorded, and the
   distinction is load-bearing:
   - The wall's two **horizontal** edges are flagged as
     *collapse-candidate edges*. These are the original boundary edge
     (`e_old`, about to be killed by the join) and the *near-side
     vertical* edge of the wall — the edge `f_verts[1] → f_verts[2]`
     in the §5 winding, i.e. the wall's left or right side running from
     the original ring up to the duplicate ring. (The cap-side
     horizontal `e_dup` is *not* flagged.) After the join, the only one
     of these that survives is that vertical side edge; it carries the
     collapse-candidate flag into §7.4.
   - Both **endpoints of the original boundary edge** are appended to an
     ordered *collapse-candidate vert list*, each vert added **at most
     once** (a dedupe flag on the vert prevents a vert shared by two
     dissolved walls from being listed twice). This list is the *only*
     thing §7.4 iterates.

The recording is **incremental and selective**: a vert lands on the
candidate list *only* because at least one wall incident to it
dissolved. A boundary vert all of whose walls were kept (no orthogonal
surround) never reaches the list at all. The list therefore captures
"verts touched by a dissolve," not "all boundary verts" — and it is
captured *during* the merges, against the pre-collapse topology, not
re-derived afterward.

Because the merges run in lock-step with the boundary walk, the whole
candidate-vert list is complete before any vertex collapse runs.

### 7.4 The vertex collapse — the live-degree test

After every qualifying wall has been merged, the operator walks the
collapse-candidate vert list once and applies a single, purely
*topological* test to each vert, evaluated against the **live**
disk cycle at that moment:

> Collapse the vert if and only if its current disk cycle has **at most
> two edges** — degree 1 (a loose-edge endpoint) or degree 2 (an
> edge-pair vert). Otherwise leave it untouched.

There is **no** closed-region-versus-open-boundary signal, no count of
"how many walls dissolved here versus were kept," and no comparison of
the survivors against the candidate-edge flags to *decide whether* to
collapse. The decision is the live degree and nothing else. The
candidate-edge flag recorded in §7.3 is consulted only *after* the
decision, to choose **which** of the two surviving edges the collapse
is taken along (see below). The reason the rule is expressible this way:
each dissolved wall's join removes exactly the original boundary edge
that ran into the vert, so a vert whose every incident wall dissolved
sheds one edge per dissolved wall and is driven down toward degree 2,
whereas a vert with a surviving (kept) wall retains that wall's vertical
edge and stays at degree ≥ 3.

The collapse itself uses the edge-collapse mid-level operation (Join Vert,
Kill Edge — §8.5 of [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md):
kill the vert, fuse its two surviving edges into one). Of the two survivors, the
operator collapses **along the one carrying the collapse-candidate edge
flag** if either does — that flagged survivor is the wall's vertical
side edge from §7.3, so the vert is fused *up its own vertical* into its
duplicate, and the non-flagged survivor (the surround/chain edge the
vert sat mid-way on) reconnects to the duplicate. If neither survivor is
flagged (a pure loose-edge case), the collapse is taken along the vert's
first disk edge.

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
  candidate list — but for the §7.3 reason: each is a corner where exactly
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
  corner fuses into its duplicate. **BMesh collapses the closed-cup
  corners**, exactly as it collapses the L-fold corner. There is no
  "cup declines" exception — the earlier belief that a closed cup is
  spared was an unverified assumption and does not match BMesh. An A/B
  test of the cup must assert the floor corners are collapsed away.

- **Degree-1 loose endpoint** (a wire fan: a single quad cap with one
  bare wire edge dangling off a boundary corner `c`, that corner's only
  surround being one orthogonal wall). Lifting the cap dissolves the wall
  and the join kills `c`'s cap edge; what remains at `c` is the one wall
  vertical and the dangling wire — but the wire's far end is loose, so
  after the join `c` sits at the *end* of a one-edge stub on the disk
  side that lost both face edges, reaching the walk at **degree 1**.
  Neither survivor carries the candidate-edge flag in this pure
  loose-edge case, so the collapse is taken along `c`'s first disk edge:
  `c` fuses into its duplicate and the wire reconnects to `c_dup`. This
  is the branch the rule's "degree 1 (a loose-edge endpoint)" clause and
  the "neither survivor is flagged" fallback cover.

The contrasting case — the test *declining* — is **not** a closed/open
distinction and **not** "some neighbouring wall was kept" used as an
explicit signal. It is simply a candidate vert that is still degree ≥ 3
when the walk reaches it. That happens whenever the vert kept any edge
the joins didn't consume: a surviving (non-orthogonal, non-dissolved)
wall's vertical, an un-dissolved cap edge, or any third surround edge.
The L-fold's two mesh-boundary corners above are exactly this: on the
candidate list, but degree 3, so skipped. Collapsing them would tear a
surviving wall, which is why the live-degree guard exists — but the
guard is expressed as a degree count, not as wall bookkeeping.

A live collapse thus needs a vert where the dissolves consumed every
edge except a clean two-edge through-chain. The two smallest topologies
that produce one are the L-fold's single shared corner and *every*
corner of the closed cup; see §14 and the `corner_of_two_ortho_walls`
and `open_box_cup` fixtures.

---

## 8. Edge cases

The following cases have well-defined behaviour but are worth calling out
because they are the easy ones to get wrong:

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
hole's face for the inner). Phase 4 walks the boundary-map and builds
walls on both rings, with the same per-wall winding rule. The duplicated
annulus rises off the surface still annulus-shaped; the original
annulus is deleted; the surround on the outside and any face inside the
hole both remain, now connected to the duplicate via the inner and outer
wall rings.

### 8.3 Wire edges in the input

A wire edge (radial 0) named in `geom` has no faces. It is duplicated by
the duplicate sub-operator and recorded in the boundary-map (because its
radial count is < 2). Then in phase 4:

- If the edge is in `edges_exclude`, the duplicate is killed and so are
  any of its orphaned endpoint verts (§4.6).
- Otherwise, a wall face for a wire edge cannot be built (no face context
  to wind against), so the operator builds a quad anyway, using `e_old`
  and `e_dup` as the two horizontal sides and freshly-created vertical
  edges between the original and duplicate endpoints. The quad's winding
  is undefined because there are no source loops to read; in practice the
  operator picks an arbitrary consistent winding. Loop customdata on this
  wall is default-initialised.

The result is that an isolated wire edge gets thickened into a quad
ribbon — sometimes the user's intent (skin modifier), sometimes not. The
`edges_exclude` lever exists precisely so a caller can suppress this for
the wire edges where it's unwanted.

### 8.4 Two disjoint input regions

Two input regions that don't share any verts or edges are extruded
independently. Each ring of boundary edges produces its own wall ring
around its own duplicate. The output buffer concatenates both. No
interaction.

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
built between it and its duplicate; the original edge keeps its two
non-input radials and now also bears the new wall (radial count 3 still,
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

If the input is a closed shell — say, the user selected all six faces of
a cube — phase 2 finds no boundary edge with a non-input neighbour and
returns `any_external = false`. Phase 5 then short-circuits (it had
nothing to delete anyway). The result is: original cube still in place,
duplicate cube also in place at the same position, *no walls* (every edge
was interior). The two cubes coincide spatially but are independent. Most
callers would follow this with a translate on the duplicate.

If `use_keep_orig` is *not* set, the result is the **same**: because the
input is surround-free, `any_external == false`, the delete pass never
runs, and the originals are kept (and flipped, §6.1) alongside the
duplicate cube. A surround-free closed shell is exactly the case where
`use_keep_orig` makes no difference (§3.2.1) — both settings keep the
original. The earlier reading that `use_keep_orig = false` here leaves
"just the duplicate cube" was wrong: that outcome only occurs when the
input has a surround face somewhere to trigger the delete pass, which a
closed shell by definition does not.

### 8.9 `edges_exclude` contains an interior edge

An interior edge (region radial ≥ 2, fully input) is *not* in the
boundary-map (the duplicate sub-operator only added boundary edges to
it). So `edges_exclude` membership for an interior edge has no effect on
phase 4 — the wall-construction phase only iterates the boundary-map and
never sees the interior edge. The edge is still duplicated and still
flagged for deletion in phase 2; the exclude flag is effectively ignored.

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
   the rest of the mesh.
3. **Build walls around each loop.** Walk the original face's loop cycle
   and the duplicate's loop cycle in lockstep. For each pair of adjacent
   loops `l_org` and `l_new`, build a four-vert wall spanning the source
   edge to the duplicate edge, using a **single, fixed vertex order**
   (§9.1). Loop customdata on the wall is copied four-way from the
   original loop and its successor (per the same near/far pattern as §4.3
   but with the original face's loops as the source rather than a
   surround face's).
4. **Kill the original face.** Run the delete sub-operator restricted to
   `DEL_ONLYFACES` so the edges and verts of the original face survive
   — they are needed as the bottom of the walls.

The discrete variant has no `edges_exclude`, no `use_keep_orig` (every
input face is, by definition, extruded; keeping the original would mean
two co-located faces, which the operator doesn't expose), no
`use_normal_from_adjacent` (there's no surround context to inherit
winding from — the original face *is* the context), and no ortho-edge
dissolve.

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
  extrude's `wall_winding_vert_order` (§5), the discrete path computes
  no `edge_normal_flip`, performs no XOR against `use_normal_flip`, and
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
   region radial count is 0).
3. **Build a wall per input edge.** For each boundary-map entry, build a
   four-vert quad spanning the original and duplicate edges. Winding
   follows the same `use_normal_flip` rule as region extrude (§4.2),
   reading the original edge's first-loop direction if it has any face
   on it, or an arbitrary consistent direction if not.

Edge-only extrude has no deletion phase — the originals are kept,
because they may still be attached to non-input faces in the surround.
The result is "each input edge has a quad lifted off it; if the input
was a contiguous strip of edges, the quads form a continuous ribbon".

The wall's loop customdata uses the same "other loop across the original
edge" rule as §4.3 — each wall column copies from the source loop the
adjacent face has on the original edge (when there is one). Unlike region
extrude, edge-only extrude has *no input face*, so a wire input edge has
no other radial loop at all; in that genuinely-faceless case the wall's
loop customdata is default-initialised.

The edge-only variant is useful for extruding the boundary of a
sub-mesh, or for growing ribbons from open edge curves. It is
structurally simpler than region extrude because there's no interior to
delete.

---

## 11. Per-vertex extrude and solidify

### 11.1 Per-vertex extrude

The *per-vertex extrude* variant takes selected verts and no other
input. For each input vert:

1. Create a duplicate vert at the same position with attribs copied.
2. Connect the original to the duplicate with a fresh wire edge.

The result is a set of "antennae" sticking out from the original verts;
the caller typically translates the duplicates outward to grow a wire
skeleton. There are no walls (no faces), no deletions.

The operator includes a small consistency tweak: if the original vert
was a *wire endpoint* (i.e. only attached to wire edges, with the vert
being `v1` of its sole edge), the operator swaps original and duplicate
in the wire edge it builds so the new wire continues to wind outward
from existing wires.

A skin-customdata integration also runs here — duplicates of verts
carrying a skin-modifier attribute have the "root" flag cleared on the
duplicate, so a chain of extruded skin verts has exactly one root.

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
- *The active face, if it was extruded, becomes the duplicate.* If
  `act_face` was in the input, it is remapped to its duplicate via the
  duplicate sub-operator's face-map.
- *Selection history, if `use_select_history` was on, is remapped* — any
  named element that was extruded is rewritten to its duplicate.
- *Normals are scheduled for recompute.* The operator is in the class
  whose framework auto-marks per-vertex / per-face normals dirty on
  commit. Implementations matching this behaviour should either
  recompute normals before returning or expose a per-element
  normal-dirty bit so the next consumer recomputes them lazily.

---

## 13. Complexity

Region extrude is linear in the input size:

- Phase 1 is O(|input verts| + |input edges| + |input faces|) — closure
  over implied elements is one pass per kind.
- Phase 2 is O(|input edges| × average radial) + O(|input verts| ×
  average degree). For manifold inputs (radial ≤ 2, degree small) both
  are effectively linear in the input size.
- Phase 3 (the duplicate sub-operator) is linear in the input size: one
  vert created per input vert, one edge per input edge, one face per
  input face, plus the boundary-map build, which is one map insert per
  edge with region radial < 2.
- Phase 4 is linear in the boundary-map size: one wall built per
  boundary edge. The vertical-edge reuse check (§4.5) is one disk-cycle
  lookup per endpoint per wall — O(1) amortised over all walls because
  each vert sees its own vertical edge created once and looked up at
  most a constant-bounded number of times.
- Phase 5 is linear in the *deleted* set, which is at most the input
  size.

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
are **isomorphic per [`MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- the order of the duplicate verts/edges/faces in the output buffer
  (which follows the duplicate sub-operator's own emission order, which
  in turn follows the original elements' iteration order). The buffer
  holds the lifted duplicate only (§12) — wall faces and vertical edges
  are not in it — so the only ordering non-determinism here is the
  duplicate sub-operator's element order, never wall or vertical-edge
  order;
- floating-point comparisons on attribute values to within a small
  tolerance (loop-customdata copies are exact, but
  `use_dissolve_ortho_edges`' threshold test uses a fixed `0.0001`
  comparison that may differ between implementations).

The duplicate sub-operator's vert/edge/face maps must exist and be
bidirectional (source ↔ duplicate). An A/B comparison that pins both
maps is much stronger than one that pins only `geom.out`.

Strong A/B cases to cover (and the fixtures from
`bmesh-compat-tests/src/fixtures.rs` they should be built on):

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
- **Non-manifold T-junction, two of the three faces selected** —
  fully-input-non-manifold test. The T-edge is interior (all radial
  input) so it's deleted; both selected faces become a single
  duplicated patch.
- **Wire edges in input, with and without `edges_exclude`** — wire
  duplication, exclude-kills-duplicate behaviour from §4.6 / §8.3.
- **Isolated input verts** — wire-edge creation from §3.5.
- **All `use_*` flag combinations** on a representative cube or grid
  fixture — `use_keep_orig`, `use_normal_flip`,
  `use_normal_from_adjacent`, `use_dissolve_ortho_edges`,
  `use_select_history`, `skip_input_flip`.
- **Edge-only and per-vert variants** on the same fixtures — these
  cover §10 and §11.1 respectively.
- **Repeated extrude** (extrude, translate, extrude again) — exercises
  `use_normal_from_adjacent` and the wall-winding chain.
- **Orthogonal-surround dissolve test** for `use_dissolve_ortho_edges`
  (§7.2). Extrude one face whose surviving boundary surround is
  *perpendicular* to the cap — e.g. the top face of a cube, whose four
  vertical sides are orthogonal to the top. With the flag on and face
  normals valid, each ortho wall is absorbed into its side face. The
  gate's orientation is the thing under test, so this case must be run
  with **valid cached face normals** (§7.1) — a stale/zero-normal run
  degenerates the gate and masks the predicate. Always pair it with a
  **coplanar-surround contrast**: extrude the centre face of a flat
  co-planar strip with the flag on; with valid normals *nothing*
  dissolves (`|cos| ≈ 1` for the coplanar neighbours), so the result is
  identical to the flag-off run. The contrast is what proves the gate
  keys on orthogonality rather than on "any surround present".
- **Live vertex collapse test** for `use_dissolve_ortho_edges` (§7.4).
  Extrude a face that meets *two* orthogonal surrounds at a single
  boundary corner (the `corner_of_two_ortho_walls` fixture). With valid
  normals both adjacent walls dissolve, and the shared corner vert is
  reduced to an edge-pair vert and collapsed away. The fixture's other
  two boundary corners each land on the candidate list because *one*
  incident wall dissolved there (their shared surround edge), but they
  retain a surviving wall vertical plus their other surround edge and so
  stay degree 3, so the live-degree test declines them — the same fixture
  therefore exercises **both** the collapse branch (the shared corner)
  and the declined branch (the two degree-3 corners).
- **Closed-cup collapse test** for `use_dissolve_ortho_edges` (§7.4).
  Extrude the floor of `open_box_cup` (a floor face ringed by four
  standing walls). With valid normals all four walls dissolve and *every*
  floor corner is reduced to an edge-pair vert and collapsed away — the
  cup is **not** spared. This pins the discriminator: the collapse is a
  live-degree-2 test, not a closed/open-region distinction, so the cup
  collapses exactly as the L-fold corner does. Starting from 8 verts,
  the floor's 4 duplicates bring the count to 12, and the 4 corner
  collapses bring it back to 8.

For each, a strong assertion is `CanonicalMesh::from_loopmesh(&lm) ==
CanonicalMesh::from_bmesh(&bm)` after the operator runs on the
identically-constructed input pair.
