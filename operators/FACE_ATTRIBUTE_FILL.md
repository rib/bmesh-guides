# Face Attribute Fill

This document describes the **face-attribute-fill** operation: the "make these
faces look like their neighbours" tool. The input is a *set of faces* — the
**destination** faces — and the operator rewrites each destination face's
attributes (and, optionally, its winding) by copying them from an **adjacent
face that is not in the set**. It changes **no topology**: not one vertex, edge,
or face is created, deleted, split, or merged. Only per-face data, per-corner
loop data, and face orientation can change.

It is the engine that lets a freshly-built patch of geometry blend into the
surface around it. When another operator manufactures new faces over an existing
surface — capping a hole, bisecting a mesh, stitching an edge net — those new
faces start with **default** attributes (material slot `0`, flat shading, zero
UVs, white colours; [`BMESH.md`](../BMESH.md) §13) and an **arbitrary** winding.
Face-attribute-fill is run afterwards with the new faces as its input set: each
new face inherits the material, smooth flag, loop data, and coherent winding of
the pre-existing surface it was dropped into.

```
   before: a default-attribute patch (##) dropped       after face_attribute_fill
   into a surface whose faces carry material/UVs (▒▒)    (## inherits ▒▒ + winding)

        ▒▒▒▒▒▒▒▒▒▒▒▒▒                            ▒▒▒▒▒▒▒▒▒▒▒▒▒
        ▒▒▒ ##### ▒▒▒                            ▒▒▒▒▒▒▒▒▒▒▒▒▒
        ▒▒▒ ##### ▒▒▒          ===>              ▒▒▒▒▒▒▒▒▒▒▒▒▒
        ▒▒▒ ##### ▒▒▒                            ▒▒▒▒▒▒▒▒▒▒▒▒▒
        ▒▒▒▒▒▒▒▒▒▒▒▒▒                            ▒▒▒▒▒▒▒▒▒▒▒▒▒
```

This is exactly the inheritance machinery that
[`HOLES_FILL.md`](HOLES_FILL.md) §6 invokes after capping its holes, and the
same machinery the edge-net fill and the editor's bisect use to settle the
attributes of faces they create. Where holes-fill bundles this step into a larger
"discover and cap" operator, face-attribute-fill *is* the bare inheritance pass,
exposed on its own so it can be pointed at any destination face set.

The single most important framing fact: **the input faces are destinations, not
sources.** A reader who assumes "the selected faces are the seeds whose data
spreads outward" has the direction exactly backwards. The data flows **from the
unselected surround into the selected set**, and the selected set is what gets
overwritten (§3).

---

## 1. Parameters

The operator takes one element buffer and two boolean knobs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | face set | (required) | The **destination** faces — the faces to overwrite. The operator marks exactly these (§3) and floods inheritance into them from the surrounding unmarked faces. A destination face with no path to any unmarked face is left untouched and reported in `faces_fail.out` (§5). |
| `use_normals` | bool | `false` | When set, make each resolved destination face's winding **coherent** with the unmarked neighbour it inherits from — flipping the face if the two traverse their shared edge in the same direction (§4.4). When clear, winding is left exactly as it was. |
| `use_data` | bool | `false` | When set, copy the neighbour's **face-domain attributes** (material index, face custom-data, the smooth flag) and fill the **per-corner loop data** (UVs, vertex colours) by copying from unmarked faces across the destination's sides (§4.5). When clear, no attribute is copied. |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `faces_fail.out` | face set | The destination faces the flood could **not** resolve — those for which no unmarked face was ever reachable (§5). Populated only when at least one input face fails; an all-success run leaves it empty. |

There is no `mat_nr` or `use_smooth` knob: the operator does not let the caller
*choose* values, only whether to inherit them. The values always come from the
surrounding surface, which is the whole point — the destination is made to
*match its context* rather than take caller-specified data. This mirrors
holes-fill's deliberate omission of those knobs ([`HOLES_FILL.md`](HOLES_FILL.md)
§1).

The operator carries the `NORMALS_CALC` type flag (so a representative face
normal is refreshed afterwards). It carries **no** select-flush flag and changes
no topology, so the selection and element tables it leaves behind are the input's
(§2).

### 1.1 Both flags are independent and both default off

`use_normals` and `use_data` are orthogonal: a caller can copy winding without
data, data without winding, both, or neither. The flood itself (§4) runs the same
way regardless — it walks the destination set and *resolves* each face — and the
two flags only decide *what is copied* at each resolved face. In particular, with
**both flags off** the operator still walks the set and still reports unreachable
faces in `faces_fail.out`, it just copies nothing into the reachable ones. The
`faces_fail.out` membership is therefore a property of **reachability alone**,
not of which flags are set (§5).

---

## 2. The structural picture

Face-attribute-fill is **purely a data/orientation rewrite over a fixed
topology**:

- **No element is created or destroyed.** Vertex, edge, and face counts are
  identical before and after. The radial, disk, and loop cycles are untouched.
- **Only destination faces change.** An unmarked face is never written; it is a
  read-only source. A marked face's face-data, loop-data, and/or winding may
  change, nothing else.
- **A flip reorders a face's loop cycle but not its vertex set.** When
  `use_normals` flips a destination face (§4.4), the face still spans the same
  vertices and edges; only the direction its loop cycle traverses them reverses.
  This is the one way the operator touches the loop cycle, and it is confined to
  destination faces.

Because nothing topological moves, equivalence is judged on the **attribute and
winding axes**, not on incidence (which is invariant by construction). A test
that compares only topology is blind to everything this operator does (§8).

---

## 3. Selection model — destinations versus sources

The operator partitions the mesh's faces into two classes using an internal
working tag:

1. Clear the working tag on **all** faces of the mesh.
2. Set the working tag on exactly the input `faces`.

A **tagged** face is a *destination* (to be overwritten); an **untagged** face is
a *source* (read-only context). Every decision downstream keys off this tag.

```rust
clear_tag(all_faces);
for f in input_faces {
    set_tag(f);
}
```

The tag does double duty. It marks the destination set *and* tracks
"still-unresolved": as the flood resolves a destination face it **clears that
face's tag** (§4.2), which simultaneously records that the face is done *and*
promotes it to a source for its still-tagged neighbours. So a freshly-resolved
face immediately becomes valid context for the faces around it — this is what
makes the inheritance propagate inward through a thick destination region
(§4.3).

When the flood finishes, any face that is *still* tagged was never reached: no
source was ever adjacent to it, directly or transitively. Those are the failures
(§5).

---

## 4. The flood

The heart of the operator is a **breadth-first flood** that starts at the
destination faces touching a source and works inward, one ring at a time, until
every reachable destination face has been resolved.

The walk is carried not on faces directly but on **loops** — a loop pins down
both the destination face *and* the specific shared edge across which it touches
a source, which is exactly the information the per-face resolution needs (§4.3,
§4.4). It uses two stacks, a *current* ring and a *next* ring, swapped each pass.
Within a ring the loop pushed last is taken first.

### 4.1 Seeding the frontier

The initial frontier is every loop of a destination face whose shared edge has a
**source** on the other side. Concretely, for each tagged face, walk its loops;
a loop qualifies when the radial cycle of its edge contains at least one
*untagged* face. Such a loop sits on the boundary between the destination region
and the surrounding surface — it is a place inheritance can flow.

Visit the tagged faces in storage order ([`BMESH.md`](../BMESH.md) §3), not in the
order the caller listed them, and each face's loops from its first loop onward.
Because the ring is a stack, the first ring is processed backwards: of the
destination faces that touch a source, the last in storage order resolves first,
through its last qualifying loop.

```rust
fn loop_touches_a_source(l: LoopKey) -> bool {
    // Walk the radial cycle of l's edge; qualify if any face there is untagged.
    radial_faces_around(l.edge).any(|f| !is_tagged(f))
}

for f in tagged_faces {                  // storage order
    for l in face_loops(f) {             // from f's first loop
        if loop_touches_a_source(l) {
            push(current_ring, l);
        }
    }
}
```

Two consequences worth stating:

- **Boundary edges are never frontiers.** A boundary edge (radial count 1) has
  only the destination face itself in its radial cycle; there is no source
  across it, so its loop never seeds the frontier. Inheritance flows only across
  an edge that a source also borders, however many faces share that edge. A
  destination face that touches the rest of the mesh *only* across boundary or wire
  edges cannot inherit and will fail (§5).
- **A fully-interior destination face is not seeded initially.** A destination
  face every one of whose neighbours is *also* a destination has no qualifying
  loop in this first pass; it is reached later, once one of its neighbours
  resolves and becomes a source (§4.3).

### 4.2 Ring propagation

Process the current ring by popping loops one at a time, last pushed first. For a
popped loop `l`, let `f = l.face`:

- If `f` is **already untagged**, it was resolved earlier this flood (a
  destination face can be reached from more than one direction); skip it.
- Otherwise resolve `f`:
  1. **Clear `f`'s tag** — it is now done, and a source for its neighbours.
  2. **Enqueue the next ring.** Walk the *other* loops of `f`, from the loop after
     `l` round to the loop before it; for each, walk the radial cycle of its edge,
     starting from the loop after it on that cycle, and push every loop whose face
     is **still tagged**. Those are `f`'s still-unresolved neighbours, now reachable
     because `f` just became a source.
  3. **Copy from the source across `l`'s edge** (§4.3) — done *after* the
     enqueue step (see §4.6 for why the order matters).

When the current ring is exhausted, swap it with the next ring and repeat. The
flood ends when both rings are empty.

```rust
while !current_ring.is_empty() {
    while let Some(l) = pop(current_ring) {
        let f = l.face;
        if !is_tagged(f) { continue; }      // resolved already; skip
        clear_tag(f);                        // mark done + promote to source
        for l_other in face_loops_after(l) { // l.next round to l.prev
            // l_other.radial_next onward
            for l_radial in radial_loops_around(l_other.edge) {
                if l_radial != l_other && is_tagged(l_radial.face) {
                    push(next_ring, l_radial);
                }
            }
        }
        resolve_face_from_source(l, use_normals, use_data);   // §4.3
    }
    swap(current_ring, next_ring);
}
```

Because the rings advance in lockstep, a destination face is resolved on the
**first** ring at which any source becomes reachable — the shortest path from the
surrounding surface. Each interior face takes its face data, through the faces
between, from a nearest part of the surround. Among equally near sources, the stack
order decides. An edge with three or more faces can break the nearest rule: the §4.3
walk may stop at a face resolved earlier in the same ring, even where a surround face
borders that edge too. The data can then come from one or more steps further away,
because such detours add up from face to face.

### 4.3 Choosing the source per resolved face

The loop `l` that resolved `f` pins the shared edge. To find the source, walk the
radial cycle of `l`'s edge past any *tagged* (still-destination) faces until the
first **untagged** face — that face is the source `f_src`, and its loop on the
shared edge is `l_src`. A face that was already resolved earlier in this same
flood is **not** walked past: resolving a face clears its tag and promotes it to a
source (§3), so it is untagged and is exactly the kind of face the walk stops at.
Only still-pending destinations remain tagged and are skipped.

```rust
fn resolve_face_from_source(l: LoopKey, use_normals: bool, use_data: bool) {
    let mut l_src = l.radial_next;
    while is_tagged(l_src.face) {
        l_src = l_src.radial_next;   // skip destination faces; stop at a source
    }
    // l_src.face is the unmarked source on the far side of l's edge.

    if use_data { copy_attributes(l.face, l_src.face, l, l_src); }   // §4.5
    if use_normals { make_coherent(l.face, l, l_src); }             // §4.4
}
```

A loop only ever enters a ring because it had a source-or-just-resolved neighbour
on its edge (§4.1, §4.2 step 2), so this walk is guaranteed to terminate on a
genuine untagged face — the resolution never runs without a source. When several
sources border the same edge (a non-manifold edge with multiple untagged faces),
the **first** one reached around the radial cycle wins; the choice is therefore
sensitive to radial order at a non-manifold edge, which a faithful implementation
must reproduce.

### 4.4 Winding coherence (`use_normals`)

Two faces sharing a manifold edge are coherently wound exactly when they traverse
that shared edge in **opposite** directions — the same coherence rule used by the
fill family ([`HOLES_FILL.md`](HOLES_FILL.md) §6.2,
[`EDGELOOP_FILL.md`](EDGELOOP_FILL.md) §5). Equivalently: the two faces' loops on
the shared edge originate at **different** vertices.

So the test is a single comparison. Let `l` be the destination face's loop on the
shared edge and `l_src` the source face's loop on the same edge. If they
originate at the **same** vertex, the two faces wind the edge the same way — they
are *incoherent* — so flip the destination face. If they originate at different
vertices, they are already coherent; leave the face alone.

```
   source face wound so its loop on the shared edge runs  v_a -> v_b.

   destination loop runs  v_b -> v_a  (origins differ)  -> coherent  -> keep
   destination loop runs  v_a -> v_b  (origins equal)   -> incoherent -> flip
```

```rust
fn make_coherent(f: FaceKey, l: LoopKey, l_src: LoopKey) {
    if l.vert == l_src.vert {     // same origin => same direction => incoherent
        face_flip(f);
    }
}
```

The flip is decided against the source the face resolved through. When the region can
be wound so that every edge its faces share, with each other and with the surround,
is coherent, the flood gives that winding and the result does not depend on the flood
order. Otherwise the result can depend on the §4.1 and §4.2 order, and on the radial
order of §4.3 at an edge with three or more faces: for example when two surround faces
disagree, or when two destinations and a surround face share one edge. A face with no
source is never resolved and keeps its original winding (§5).

### 4.5 Custom-data inheritance (`use_data`)

When `use_data` is set, each destination face receives two copies at the moment it
resolves, and is never written again. Both copy values verbatim; neither blends.

**Face-domain data.** The destination takes the whole face-attribute record of the
source chosen in §4.3: the **material index**, the per-face custom-data layers, and
the **smooth flag**. The source may be a destination resolved earlier, which already
holds a copied record, so face data reaches every face the flood reaches.

**Loop-domain data.** The destination's corners are filled side by side, without
reference to the §4.3 source. Walk the face's loops from its first loop, in the
winding it had before any §4.4 flip. For each side:

1. Look at the **next loop on the side's radial cycle** after the destination's own.
   If there is no other loop, or its face is still marked, this side supplies
   nothing. The walk does not continue round the radial cycle to a later unmarked
   face, as §4.3 does.
2. Otherwise that face is the side's **donor**. Its two loops at the ends of the
   shared edge supply the destination's two corners there, matched by vertex, so the
   donor's winding does not matter. If the donor visits the vertex more than once,
   the loop on the shared edge is the one used.
3. Each of the two corners takes the donor corner's complete loop data, every layer
   at once, unless an earlier side has already filled it.

```rust
fn fill_corners(f: FaceKey) {
    let mut filled = HashSet::new();
    for side in face_loops(f) {                  // from f's first loop
        let across = side.radial_next;
        if across == side || is_tagged(across.face) {
            continue;                            // no donor across this side
        }
        for corner in [side, side.next] {
            if filled.insert(corner) {
                copy_loop_data(shared_edge_corner(across, corner.vert), corner);
            }
        }
    }
}
```

A corner lies on two sides: the **incoming** side, which ends at it, and the
**outgoing** side, which starts at it. When both have a donor, the walk order picks
one:

- At the face's **first** corner, the outgoing side wins. The walk starts there and
  reaches the incoming side last.
- At **every other** corner, the incoming side wins.

When one side has a donor, that side supplies the corner. When neither has, the
corner keeps the data it had, which for a newly built face is the default.

**Resolved destinations are donors.** A destination resolved earlier, in this ring or
a previous one, is unmarked and donates whatever its corners hold at that moment. It
ranks equally with a face of the original surround: on the winning side it beats a
surround face on the other side. If its corner is still at default, the default is
copied and the corner counts as filled.

**Loop data stays at its vertex.** A donor corner supplies only a corner at the same
vertex. Values can pass from face to face around a vertex, but never along an edge
to another vertex. For a region of newly built faces this gives three cases:

- **No surround face borders a destination across an edge at the vertex.** Every
  destination corner there stays at default, whatever the order.
- **The corner has a surround donor across one of its sides.** It takes that donor's
  value unless a resolved destination on the other side wins. That destination's
  corner may itself be at default, and the default is then what the corner gets.
- **Only destinations border the corner, but others at the same vertex touch the
  surround.** It gets a value only if the neighbour that supplies it resolved earlier
  and already held one. Otherwise it stays at default, because its face is not
  revisited.

In a 3×3 block selected inside a larger quad grid, the four vertices in the block's
interior fall in the first case. Every corner at them stays at default, including all
four corners of the centre face, while the material and smooth flag reach all nine
faces.

**The result depends on the order of the faces and of their loops.** The §4.1 and
§4.2 stack order decides which neighbours are donors when a face resolves. The face's
first loop decides which side wins its first corner.
[`HOLES_FILL.md`](HOLES_FILL.md) §6.1 works through a case where both matter.

### 4.6 Why the copy is done after the enqueue

Within a resolved face, §4.2 enqueues the next ring *before* §4.3 copies from the
source. The ordering is load-bearing for `use_normals`: the copy step may
**flip** the destination face, which reverses its loop cycle and so changes which
loop is "next" around the face. By reading the face's loops to enqueue neighbours
*before* any flip, the flood's adjacency walk is taken against the face's original
orientation, and the flip afterwards cannot perturb which neighbours were
scheduled. A faithful implementation must enqueue first and mutate second; doing
the flip first can drop or double-schedule a neighbour.

The data copy also precedes the winding flip, so the §4.5 walk starts from the
face's first loop and runs in its original winding. The flip leaves each loop at its
vertex with the data it was given. It changes which corner follows which, not the
value at any vertex. Multires displacement grids are the exception: the flip remaps
each one to the new winding ([`REVERSE_FACES.md`](REVERSE_FACES.md) §3.3).

---

## 5. `faces_fail.out` — the unreachable destinations

After the flood, every destination face that is **still tagged** was never
reached — no source was adjacent to it directly or transitively. The operator
counts how many destination faces it resolved; if that count is less than the
input face count, it gathers the still-tagged faces into `faces_fail.out`.

A destination face fails when it has no path of shared edges to any unmarked face.
The reachable triggers:

- **The whole connected component is selected.** If every face of a connected
  surface is a destination, there is no unmarked face anywhere in it to inherit
  from; all of them fail. (The canonical clean case for an A/B test: select all
  faces of a closed surface, get them all back in `faces_fail.out`, unchanged.)
- **An isolated destination island.** A destination face (or clump) whose every
  outward edge is boundary/wire — touching no other face at all — can reach no
  source and fails.
- **A destination component cut off from sources.** A destination region whose
  only adjacencies are to other destination faces, never reaching a source even
  transitively, fails as a block.

A failed face is left **completely unchanged** — original winding, original
attributes — because resolution is the only thing that writes a face, and a
failed face is never resolved. `faces_fail.out` is populated independently of
`use_normals` / `use_data`: it is about reachability, not about what would have
been copied (§1.1). When every destination is reachable, the slot is empty.

---

## 6. Flag combinations

The two flags give four behaviours over the same flood:

| `use_data` | `use_normals` | Effect on each resolved destination face |
|---|---|---|
| `false` | `false` | Nothing copied. The flood still runs and `faces_fail.out` is still reported, but reachable faces are untouched. A pure reachability probe. |
| `true` | `false` | Inherit material / face-data / smooth / loop-data; winding left as-is. |
| `false` | `true` | Make winding coherent with the source; attributes left as-is. |
| `true` | `true` | Inherit attributes *and* coherent winding — the full "blend in" behaviour the fill family uses ([`HOLES_FILL.md`](HOLES_FILL.md) §6). |

The contrast between a flag *on* and the same flag *off* on an identical fixture
is what makes each flag's pin meaningful — without the off case, a regression
that ignored the flag entirely could still pass the on case if the fixture
happened to already match (§8).

---

## 7. Edge cases

- **Empty input.** No destination faces means the flood seeds nothing and
  resolves nothing; the resolved count equals the input count (both zero), so
  `faces_fail.out` stays empty and the mesh is unchanged.
- **A single destination face touching a source.** Resolved in the first ring;
  inherits directly. The minimal success case.
- **A thick destination region.** Boundary faces resolve first, then their
  interior neighbours transitively, ring by ring (§4.2). Every face takes its face
  data from a nearest source, with the §4.2 exception at edges of three or more faces;
  corner data follows §4.5.
- **Whole-component selection / isolated island.** No source reachable; every
  such face fails into `faces_fail.out`, unchanged (§5).
- **Disconnected destination regions.** Each connected destination region floods
  from its own surrounding sources, independently, in the single invocation. A
  region with a source nearby succeeds; a region with none fails — outcomes are
  per-region.
- **Destination bordering the surround only across boundary/wire edges.** Those
  edges are never frontiers (§4.1), so such a face cannot inherit and fails.
- **Non-manifold shared edge.** When a destination face's resolving edge borders
  several sources, the first source reached around the radial cycle is used
  (§4.3); the result is radial-order sensitive there. Corner data is stricter: only
  the next loop on the radial cycle can donate (§4.5).
- **Both flags off.** The flood runs as a reachability classifier only; nothing
  is copied but `faces_fail.out` is still correct (§1.1, §6).

---

## 8. Equivalence and testing

Face-attribute-fill changes no topology (§2), so a topology-only canonical form
sees **nothing** this operator does — it is the wrong yardstick here. The
behaviour lives entirely on the **attribute and winding axes**, and the test
strictness must match:

- **Winding (`use_normals`).** In a region that can be wound coherently with its
  surround, every resolved face's winding is fixed whatever the flood order (§4.4),
  so the `use_normals` cases are pinned **winding-sensitively** with signed normals
  (faces compared up to rotation only, the face normal compared signed) — the
  same strictness holes-fill uses for a surface hole
  ([`HOLES_FILL.md`](HOLES_FILL.md) §8). The `use_normals = false` contrast on
  the same fixture must show the winding **unchanged**, which the same
  winding-sensitive form captures.
- **Attributes (`use_data`).** Material index, the smooth flag, and loop layers
  (UVs, colours) are visible only to a **layer-aware** canonical form (or an
  explicit per-face slot read-back). Material bridges through the face header's
  material field and UV/colour through their named loop layers; the per-face
  smooth bit has no canonical bridge and must be pinned by explicit read-back, as
  in holes-fill ([`HOLES_FILL.md`](HOLES_FILL.md) §6.1, §8). The
  `use_data = false` contrast must show the destination's attributes still at
  their pre-op (default) values.
- **`faces_fail.out`.** Compared as a face set (position-keyed multiset). The
  whole-component-selection case pins the all-fail outcome; the single-success
  case pins the empty slot.

Strong cases to cover (building on fixtures in
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed):

- **`use_data` floods a destination from its neighbours.** A full face grid whose
  surrounding faces uniformly carry a non-default material / smooth flag / UV,
  with one interior face left default and selected as the destination; assert the
  destination inherits all three (layer-aware equality + explicit read-back).
- **`use_data = false` contrast.** Same fixture, data off; assert the destination
  stays at its default attributes.
- **`use_normals` flips an incoherent destination.** A two-face strip wound so
  the selected face is incoherent with its neighbour; assert the selected face is
  flipped coherent (winding-sensitive). Paired with the **`use_normals = false`**
  contrast (same fixture, normals off) asserting the winding is left alone.
- **Transitive flood into a thick region.** A larger grid with an interior block
  selected; assert the innermost destination face — reachable only transitively —
  inherits the **face data** (material / smooth uniform across the whole region,
  §4.5). Corners at vertices no surround face touches stay at default, so compare the
  loop layer exactly rather than asserting a uniform UV.
- **Corner tie-breaks.** Give every surround corner a distinct loop value, so the
  result shows which side supplied each destination corner. A uniform surround cannot
  show it. [`HOLES_FILL.md`](HOLES_FILL.md) §6.1 has a worked input.
- **Disjoint destination regions flood independently.** A grid with two separate
  destination blocks that share no edge, each surrounded by sources carrying a
  *different* attribute value; assert each block inherits from its own surround
  rather than bleeding across the gap, confirming each connected destination
  region floods from its local boundary.
- **`faces_fail.out` on a whole-component selection.** Select every face of a
  closed/standalone surface; assert all of them come back in `faces_fail.out`
  and nothing changed.
- **Empty input.** No destinations; assert a no-op with an empty `faces_fail.out`.

### Self-test scaffold status

The `bms_face_attribute_fill` FFI shim (and its capturing
`bms_face_attribute_fill_out` variant, surfacing `faces_fail.out`) is exposed in
`bmesh-sys`, driving the `face_attribute_fill` BMOP via its slot-form
(`face_attribute_fill faces=%eb use_normals=%b use_data=%b`). A runnable A/B
self-test scaffold has landed against it (`tests/op_face_attribute_fill.rs`):
each test runs the BMesh-side operator twice — once as the oracle, once inside a
marked stand-in (`STUB`) block — and asserts the two canonical forms match. The
stand-in block is the future replacement target for the loopmesh path. Coverage:
the `use_data` flood (layer-aware equality + explicit material/smooth/UV
read-back) and its data-off contrast; the `use_normals` coherence flip
(winding-sensitive with signed normals) and its normals-off contrast; the
transitive flood into a thick region; the disjoint-destination-regions flood
(`face_attribute_fill_disjoint_destinations_flood_independently`, each block
inheriting from its own surround); the `faces_fail.out` whole-component
selection; and the empty-input no-op — eight scaffolds in all.
