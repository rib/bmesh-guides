# Region Extend

This document describes the **region-extend** operation: BMesh's
"grow / shrink a selection by one ring of incident geometry" tool — the kernel
behind the editor's *select-more* and *select-less* commands. Given a set of
selected elements (the input *region*), it computes **one ring's worth** of
geometry to add to (grow) or peel from (shrink) that region, and reports that
ring in an output slot.

Region-extend performs **no Euler operator and no geometry surgery at all**. It
creates nothing, kills nothing, and moves nothing — `ΔV = ΔE = ΔF = 0`. Its
entire job is a **topological query**: walk outward (or inward) from the input
region across the radial-edge incidence cycles
([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2) and mark the
elements that form the boundary ring. The "selection" it manipulates is just the
input/output element sets — the operator touches no persistent header flag (§2.4).
It belongs to the same *pure-query* family as the comparison helpers, not to the
constructive or surgical families.

What makes it more than a one-liner is that it walks three different element
*kinds* (vert / edge / face), it has a **grow vs shrink** direction, and it has
two boolean parameters that switch *which incidence cycle* the walk steps along.
The combinations are small but each has a distinct, observable contract, and the
**exact contents of the output ring** differ between grow and shrink — which is
what a parity check has to pin precisely.

---

## 1. Parameters and slots

### 1.1 Input slot

| Slot | Type | Meaning |
|---|---|---|
| `geom` | a mixed element buffer (verts / edges / faces) | The input region — the currently-selected geometry to grow from or shrink. May hold any mix of element kinds, but the walk consults only the kind the parameters select (§3): vert-mode reads only the input **verts**, face-mode reads only the input **faces**. Input edges are recorded as "original" (§2.1) but are never themselves a walk seed. |

### 1.2 Boolean parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `use_contract` | bool | `false` | **Direction.** `false` = grow (select-more): add the next ring *outside* the region. `true` = shrink (select-less): report the *boundary* ring *inside* the region (the part the editor then deselects). This single BMOP encodes **both** directions; see §1.3 on what the bare BMOP does vs what the editor wrapper does. |
| `use_faces` | bool | `false` | **Walk basis.** `false` = vert-based grow: seed from input verts and step across **edges** (an edge-connectivity grow). `true` = face-based grow: seed from input faces and step across **faces** (a face-adjacency grow). This chooses *which element kind seeds the walk and what the ring is made of* (§3.1 vs §3.2). |
| `use_face_step` | bool | `false` | **Step cycle.** Switches the per-seed step from the *edge* incidence to the *face* incidence. In **vert-mode** (`use_faces = false`): `false` steps a vert to its edge-neighbours; `true` steps a vert to **all faces touching it** (a diagonal, through-the-corner grow), plus wire edges. In **face-mode** (`use_faces = true`): `false` steps a face to its **edge-adjacent** faces (share an edge); `true` steps it to its **vertex-adjacent** faces (share only a corner — a diagonal face grow). See §4. |

### 1.3 Output slot

| Slot | Type | Meaning |
|---|---|---|
| `geom.out` | a mixed element buffer (verts / edges / faces) | The computed ring. **For grow:** the *newly-reached* geometry only — the next ring **outside** the input region; the input elements themselves are **not** included (§5.1). **For shrink:** the input region's **boundary** elements — the ones the editor will deselect to contract the region (§5.2). The slot is a mixed buffer because a single walk can reach more than one kind at once (e.g. a vert-mode grow reaches both edges and their far verts). |

There is **no** offset / ring-count slot: the operator computes exactly **one**
ring per invocation. Growing or shrinking by *k* rings is *k* invocations,
feeding each invocation's enlarged/reduced selection back in as the next `geom`.

> **What the bare BMOP does vs what the editor does.** The bare BMOP is a pure
> query: it reads `geom`, computes the ring, and writes `geom.out`. It does
> **not** itself flip any persistent **select** header bit, and it does **not**
> union the ring into the input region. The *editor wrapper* is what turns the
> reported ring into a selection change: for grow it **adds** `geom.out` to the
> selection; for shrink it **removes** `geom.out` from the selection. So the
> single `use_contract` switch produces, in both cases, a *set of boundary
> elements*, and the wrapper's add-vs-remove is what makes one "more" and the
> other "less" (§2.4, §5). A parity check on the bare operator compares the
> reported `geom.out` set (and/or the post-wrapper selection), not any header
> bit the BMOP never sets.

---

## 2. Concepts the walk relies on

### 2.1 "Original" vs "ring" marks

The operator uses two transient operator tool-flags (per-run scratch bits,
distinct from persistent header flags — see
[`BMESH.md`](../BMESH.md) on operator flags):

- **`ORIG`** — set on **every** input `geom` element (all kinds) at the very
  start. It records "this element was already in the region" so the walk can tell
  the region's interior from its frontier.
- **`RING`** — set on the elements the walk decides belong to the reported ring.
  At the end, every `RING`-flagged element of any kind is harvested into
  `geom.out` (§5).

The two flags are independent: an element can be `ORIG` (was in the input) and,
in the grow direction, **never** become `RING` (the input region itself is not
re-reported on a grow — §5.1). In the shrink direction the boundary input
elements become **both** `ORIG` and `RING` (they are in the input *and* are the
reported boundary — §5.2).

### 2.2 "Incident geometry" per element kind

The ring is built from whatever the walk reaches across one incidence step. The
neighbour relation depends on the seed kind and the step parameter:

- **From a vertex, across edges** (vert-mode, `use_face_step = false`): the
  vertex's incident edges and, through each, the edge's *other* endpoint. This is
  the vertex's disk cycle ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §4.2).
- **From a vertex, across faces** (vert-mode, `use_face_step = true`): every face
  touching the vertex (the faces around its disk), plus any wire edge at the
  vertex handled separately (§4.1).
- **From a face, across edge-adjacent faces** (face-mode, `use_face_step =
  false`): for each boundary edge of the face, the *other* faces in that edge's
  radial cycle.
- **From a face, across vertex-adjacent faces** (face-mode, `use_face_step =
  true`): for each corner of the face, every face touching that corner vertex —
  including faces that share only the corner, not an edge (a diagonal step).

### 2.3 Hidden geometry is skipped

Every candidate neighbour is checked against the persistent **hidden** header bit
and skipped when hidden. Hidden geometry neither becomes part of the ring nor
counts as a frontier for the "is this element on the boundary?" test in the grow
direction. (The shrink direction does **not** consult the hidden bit at all —
neither its boundary test nor its ring-marking — see §5.2.) A parity
implementation must honour the same direction-dependent hidden handling so a mesh
with hidden elements grows/shrinks identically.

### 2.4 No persistent header flag is touched

The operator reads the persistent **hidden** bit (§2.3) but **writes** none.
Neither the persistent **select** bit nor any other header flag is set or cleared
by the bare BMOP. All of its bookkeeping is on the two transient tool-flags
(§2.1), and its only output is the `geom.out` buffer. Selection is entirely the
editor wrapper's concern (§1.3). This is the cleanest possible observable
contract: the *mesh* is bit-for-bit unchanged; only the output buffer carries the
result.

---

## 3. The grow walk (`use_contract = false`)

Grow ("select-more") adds the ring **just outside** the region. The two
`use_faces` branches are independent algorithms that share only the `ORIG` /
`RING` bookkeeping.

### 3.1 Vert-mode grow (`use_faces = false`)

Seed kind: input **verts**. For each input vertex `v`:

1. **Frontier test.** Decide whether `v` is on the region's outer frontier:
   does `v` have at least one incident, non-hidden edge that is **not** `ORIG`
   (i.e. an edge leading *out* of the original selection)? If `v` has no such
   edge — every incident edge is already part of the input, or hidden — then `v`
   is fully interior and is **skipped** (it contributes nothing to the ring). This
   test is what keeps the grow to *one ring*: only frontier verts emit a ring.
2. **Step (edge cycle, `use_face_step = false`).** For each incident edge of `v`
   that is non-hidden and not yet `RING`: mark that **edge** `RING`, and mark the
   edge's **other endpoint** `RING`. The ring therefore contains both the
   crossing edges and the far verts those edges reach.

> **Edges between two original verts get reported.** The frontier/step logic keys
> off the *edge*'s `ORIG` mark, and on a vert-mode grow only **verts** are flagged
> `ORIG`, never edges. So an edge whose *both* endpoints are original verts is not
> `ORIG`, and it gets marked `RING` as a crossing edge — the grow "fills in" the
> edges spanning the selected verts as well as reaching outward. A parity check
> must reproduce this: the reported ring of a vert grow is not only the strictly-
> outward edges/verts but also any interior edge spanning two selected verts.

Pseudocode for one seed vertex:

```rust
// Vert-mode grow, edge step.
fn grow_vert_edge_step(mesh: &Mesh, v: Vert, mark: &mut Marks) {
    // 1. Frontier test: is there a way out of the region from v?
    let on_frontier = mesh.edges_of(v).any(|e| {
        !mark.is_orig(e) && !mesh.is_hidden(e)
    });
    if !on_frontier {
        return; // fully interior vertex emits no ring
    }
    // 2. Step across every non-hidden incident edge not yet ringed.
    for e in mesh.edges_of(v) {
        if !mark.is_ring(e) && !mesh.is_hidden(e) {
            mark.set_ring(e);
            mark.set_ring(mesh.other_vert(e, v));
        }
    }
}
```

The `use_face_step = true` variant of vert-mode grow is in §4.1.

### 3.2 Face-mode grow (`use_faces = true`)

Seed kind: input **faces**. The ring is made of **faces** only (no verts/edges
are individually marked here). For each input face `f`, for each corner of `f`:

- **Edge step (`use_face_step = false`).** Take the face-boundary edge at that
  corner and visit every *other* face in the edge's radial cycle. Mark each such
  neighbour `RING` **unless** it is already `ORIG` or already `RING`, or hidden.
  This is the ordinary "select faces edge-adjacent to the region" grow.
- **Vertex step (`use_face_step = true`).** Take the corner *vertex* and visit
  every face touching it. Mark each such face `RING` unless already `ORIG`/`RING`
  or hidden. Because two faces can share only a corner (a checkerboard diagonal),
  this reaches **diagonal** neighbours the edge step misses.

Pseudocode for one seed face:

```rust
// Face-mode grow.
fn grow_face(mesh: &Mesh, f: Face, use_face_step: bool, mark: &mut Marks) {
    for corner in mesh.corners_of(f) {
        let neighbours: Box<dyn Iterator<Item = Face>> = if use_face_step {
            Box::new(mesh.faces_of(corner.vert))      // share a corner
        } else {
            Box::new(mesh.faces_of(corner.edge))      // share that edge
        };
        for nf in neighbours {
            if !mark.is_orig(nf) && !mark.is_ring(nf) && !mesh.is_hidden(nf) {
                mark.set_ring(nf);
            }
        }
    }
}
```

Note the asymmetry with vert-mode: a face grow's ring is *faces only*, and the
original faces are **excluded** from the ring (the `is_orig` guard), so `geom.out`
is purely the new outer band of faces (§5.1).

---

## 4. What `use_face_step` adds in vert-mode (`use_faces = false`)

When `use_faces = false` and `use_face_step = true`, the vert-mode grow steps
through **faces** instead of edges. This is the "grow diagonally through faces"
mode: a selected vertex pulls in *whole faces* around it rather than just its
edge-neighbours.

### 4.1 The face step from a vertex

For a frontier vertex `v` (same frontier test as §3.1 step 1):

- For each non-hidden face touching `v` that is not already `RING`: mark the
  **face** `RING` **and flush** the mark down to all of that face's edges and
  verts (so the face's whole boundary becomes part of the ring, not just the face
  element). This face-mark-with-flush is why the diagonal grow pulls in the
  face's full rim.
- **Wire edges are handled separately.** A wire edge (an edge bounding no face —
  [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §2) at `v` would be
  invisible to a faces-only step, so after the face step the walk additionally
  visits `v`'s incident **wire** edges and rings each (and its other endpoint),
  exactly like the edge step of §3.1. Without this, a vertex whose only outward
  connection is a wire edge would fail to grow along it.

```rust
// Vert-mode grow, face step.
fn grow_vert_face_step(mesh: &Mesh, v: Vert, mark: &mut Marks) {
    let on_frontier = mesh.edges_of(v).any(|e| {
        !mark.is_orig(e) && !mesh.is_hidden(e)
    });
    if !on_frontier {
        return;
    }
    // Step across whole faces, flushing the ring mark to each face's rim.
    for f in mesh.faces_of(v) {
        if !mark.is_ring(f) && !mesh.is_hidden(f) {
            mark.set_ring(f);
            for corner in mesh.corners_of(f) {
                mark.set_ring(corner.edge);
                mark.set_ring(corner.vert);
            }
        }
    }
    // Wire edges have no face, so step them like the edge-step variant.
    for e in mesh.edges_of(v) {
        if mesh.is_wire(e) && !mark.is_ring(e) && !mesh.is_hidden(e) {
            mark.set_ring(e);
            mark.set_ring(mesh.other_vert(e, v));
        }
    }
}
```

---

## 5. What `geom.out` carries, per direction

This section pins the **exact contents** of the output ring for each direction:
§5.1 for grow (the §3 / §4 walk's harvest) and §5.2 for shrink. The shrink walk
itself is documented here too, since it has no separate §3/§4 algorithm section.

Shrink ("select-less") reports the region's **boundary** — the elements on the
*inner* edge of the selection that the editor then deselects to contract it.
Unlike grow, shrink never reaches *outside* the region; it marks elements that
are **already in** the input.

### 5.1 What grow reports

For **grow**, `geom.out` is exactly the set of `RING`-flagged elements, which are
all *newly reached* (the `is_orig` guards in §3.2, and the fact that the input
elements are never themselves marked `RING` in §3.1). So:

- **Vert-mode grow** reports the crossing **edges** and the far **verts** they
  reach (and, per the note in §3.1, any edge spanning two originally-selected
  verts). The originally-selected verts are **not** in `geom.out`.
- **Face-mode grow** reports the new outer band of **faces** only; the
  originally-selected faces are **not** in `geom.out`.

The editor wrapper unions this outward ring into the selection, enlarging the
region by one ring.

### 5.2 What shrink reports

For **shrink**, `geom.out` is the input region's **boundary** elements:

- **Vert-mode shrink (`use_faces = false`).** A vertex `v` is a boundary vertex
  when it has an incident element leading *out* of the region:
  - with `use_face_step = false`: `v` has an incident edge that is **not** `ORIG`
    (an edge to outside the region);
  - with `use_face_step = true`: `v` touches a face that is **not** `ORIG`, or has
    a **wire** edge that is not `ORIG`.

  Every boundary vertex `v` is marked `RING`, **and so are all of `v`'s incident
  edges**. The reported ring is therefore the region's rim verts plus their
  edges — the part of the selection that touches the outside. The editor
  deselects these, peeling one ring off.

  > **Shrink does not consult the hidden bit.** Unlike grow (§2.3), the shrink
  > path checks **no** `is_hidden` guard — not in the boundary test and not when
  > ring-marking. So a boundary vertex's incident edges are *all* marked `RING`,
  > including any hidden ones, and a hidden edge can also make a vertex count as
  > boundary. This is the true behaviour and is the opposite of grow's
  > hidden-skip; a parity implementation must reproduce the asymmetry. The
  > `shrink_vert_edge_step` / `shrink_face` pseudocode below deliberately omits
  > the hidden guard for this reason.

- **Face-mode shrink (`use_faces = true`).** A face `f` is a boundary face when,
  for some corner of `f`, a neighbouring face across that corner's edge
  (`use_face_step = false`) or across that corner's vertex (`use_face_step =
  true`) is **not** `ORIG` (i.e. the neighbour is outside the region). Such an
  `f` is marked `RING`. The reported ring is the band of region faces that abut
  the region's outside boundary; the editor deselects them.

```rust
// Vert-mode shrink, edge step.
fn shrink_vert_edge_step(mesh: &Mesh, v: Vert, mark: &mut Marks) {
    let on_boundary = mesh.edges_of(v).any(|e| !mark.is_orig(e));
    if on_boundary {
        mark.set_ring(v);
        for e in mesh.edges_of(v) {
            mark.set_ring(e);
        }
    }
}

// Face-mode shrink.
fn shrink_face(mesh: &Mesh, f: Face, use_face_step: bool, mark: &mut Marks) {
    for corner in mesh.corners_of(f) {
        let neighbours: Box<dyn Iterator<Item = Face>> = if use_face_step {
            Box::new(mesh.faces_of(corner.vert))
        } else {
            Box::new(mesh.faces_of(corner.edge))
        };
        if neighbours.into_iter().any(|nf| !mark.is_orig(nf)) {
            mark.set_ring(f);
            break; // one outside neighbour is enough to flag f
        }
    }
}
```

> **A boundary element is `ORIG` *and* `RING` under shrink.** Because shrink marks
> elements that are themselves in the input, a reported shrink element carries
> both flags. The harvest reads `RING`, so it appears in `geom.out`. This is the
> structural opposite of grow, where `geom.out` and the input are disjoint
> (§5.1). A parity check must compare the right set per direction: grow's
> `geom.out` is *new* geometry, shrink's is a *subset of the input*.

### 5.3 The harvest

Regardless of direction or mode, the final step is identical: gather **every**
element of any kind carrying the `RING` flag into `geom.out` (§2.1). The slot is
mixed because the walks mark different kinds — a vert grow marks verts and edges;
a vert-with-face-step grow marks verts, edges, and faces; a face grow marks
faces; a vert shrink marks verts and edges; a face shrink marks faces.

---

## 6. Algorithm, end to end

```rust
fn region_extend(mesh: &Mesh, geom: &[Elem], p: RegionExtendParams) -> Vec<Elem> {
    let mut mark = Marks::new(mesh);

    // 1. Flag every input element (all kinds) ORIG.
    for &e in geom {
        mark.set_orig(e);
    }

    // 2. Walk one ring, marking RING, per direction + mode + step.
    if p.use_contract {
        if !p.use_faces {
            for v in geom_verts(geom) { /* §5.2 vert shrink */ }
        } else {
            for f in geom_faces(geom) { /* §5.2 face shrink */ }
        }
    } else {
        if !p.use_faces {
            for v in geom_verts(geom) {
                if p.use_face_step { /* §4.1 */ } else { /* §3.1 */ }
            }
        } else {
            for f in geom_faces(geom) { /* §3.2 */ }
        }
    }

    // 3. Harvest every RING-flagged element of any kind into geom.out.
    mesh.elements().filter(|&e| mark.is_ring(e)).collect()
}
```

### 6.1 No Euler operator, no mesh mutation

Region-extend introduces **no Euler operator** and mutates **no** persistent mesh
state — not topology, not positions, not header flags (§2.4). Every cycle
invariant is trivially preserved because nothing is relinked. The operator's only
effect is the `geom.out` buffer. `ΔV = ΔE = ΔF = 0`.

---

## 7. Equivalence and testing

Because the operator changes nothing about the mesh, a whole-mesh canonical
comparison is **vacuous** (both sides are identical to the input). The
load-bearing comparison is the **`geom.out` element set**, compared cross-backend
as a position-keyed multiset via the output-slot infrastructure
([`MESH_COMPARISON.md`](../MESH_COMPARISON.md)); two implementations agree when
they report the *same ring of elements* for the same input region and parameters.

The axes a parity check must pin:

- **Direction (`use_contract`).** Grow reports the outward ring (disjoint from
  the input); shrink reports the inner boundary (a subset of the input) (§5).
  These are different sets even on the same fixture, so each is its own pin, and
  the grow/shrink pair on one fixture is a strong contrast.
- **Walk basis (`use_faces`).** Vert-mode reports edges + far verts (a mixed
  ring); face-mode reports faces only (§3). Pin both kinds of ring.
- **Step cycle (`use_face_step`).** On a fixture with diagonal adjacency (faces
  meeting only at a corner — e.g. a 3×3 face grid with a single centre/corner
  selected), the edge step and the vertex step reach **different** neighbours, so
  the two values of `use_face_step` produce **different** `geom.out`. This is the
  contrast that makes the `use_face_step` pin meaningful — a regression that
  ignored the parameter would report the same ring for both and one assertion
  would fail. Land the edge-step and vertex-step scaffolds as a pair on the same
  fixture.
- **Hidden-skip (§2.3).** A fixture with a hidden neighbour should report the
  same ring on both backends — i.e. the hidden element is excluded — once a
  hidden-flag input path exists.

### 7.1 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`:

- **Vert grow on a grid (headline).** Select one interior vertex of a face grid,
  grow vert-mode/edge-step, and compare `geom.out`: both sides report that
  vertex's four incident edges and their four far verts.
- **Face grow on a grid (headline).** Select one interior face of a 3×3 face
  grid, grow face-mode/edge-step, and compare: both sides report the four
  edge-adjacent faces (the plus-shaped ring), **not** the four diagonal faces.
- **`use_face_step` contrast pair (face-mode).** Same single-face grid selection;
  one scaffold grows with `use_face_step = false` (the four edge-adjacent faces),
  the contrast grows with `use_face_step = true` (all eight surrounding faces,
  including the four diagonal). The two `geom.out` sets differ, pinning that the
  parameter is honoured.
- **Vert shrink on a grid (direction contrast).** Select a 2×2 block of faces'
  worth of verts (a small filled patch), shrink vert-mode, and compare: both
  sides report the patch's rim verts and their edges (a subset of the input), not
  any outward geometry — the direction contrast against the grow cases.
- **Already-fully-selected region (no-op).** Select an entire closed mesh (e.g. a
  cube's every vertex / face), grow, and compare: both sides report an empty (or
  input-only-frontier) ring because there is nowhere to grow — the boundary test
  finds no way out. Pins the saturated-region behaviour.

---

## 8. Edge cases

- **Empty input region.** No seeds, so the walk marks nothing; `geom.out` is
  empty. No failure.
- **Already-fully-selected mesh.** A grow on a region with no outward frontier
  reports an empty (or input-internal) ring: every frontier test fails because no
  incident element is non-`ORIG` (§3.1, §3.2). Shrink on a fully-selected *closed*
  mesh reports nothing for the same reason (no boundary). A grow on a region that
  saturates an *open* mesh still has a rim and reports it.
- **Non-manifold incidence.** A face-mode grow across an edge in a radial cycle of
  three or more faces reaches **all** the other faces in that cycle (the walk
  visits the whole radial cycle, not just "the other one"); the ring is larger at
  a non-manifold edge. A vert-mode grow across a non-manifold vertex reaches every
  incident edge/face. The walk is defined purely by the incidence cycles, so it
  has well-defined behaviour with no manifold precondition.
- **Wire edges.** In vert-mode, wire edges participate in the edge step normally
  (§3.1); under `use_face_step = true` they are picked up by the dedicated
  wire-edge pass (§4.1) so a vertex still grows along a wire even though the face
  step would otherwise miss it. A purely wire mesh grows entirely through the wire
  passes.
- **Mixed vert/edge/face input.** The walk seeds only the kind the `use_faces`
  parameter selects (verts when `false`, faces when `true`); the other input
  kinds are still flagged `ORIG` (so they count as "inside the region" for the
  frontier/boundary tests) but are never themselves a seed. An input that is, say,
  all edges with `use_faces = false` produces no ring (no vert seeds), though its
  edges still mark the region interior — a subtlety to reproduce exactly.
- **Hidden neighbours.** Skipped from the ring and from the frontier test in the
  grow direction (§2.3).
- **No failure mode.** Any input is valid; the operator always succeeds, possibly
  with an empty `geom.out`.

---

## 9. Relationship to neighbouring operators

- **The radial-edge incidence cycles**
  ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2) are the only
  machinery region-extend uses: disk cycle (edges of a vert), radial cycle (faces
  of an edge), and the face-of-vert / face-of-edge incidence iterators. The
  operator is essentially a *named bundle of incidence queries* with the
  grow/shrink + step-cycle switches.

- **Select-more / select-less** are the editor commands that wrap this BMOP. The
  wrapper supplies the current selection as `geom`, picks `use_contract` from
  which command was invoked, and then **adds** (grow) or **removes** (shrink) the
  reported ring from the selection (§1.3). Multi-step "grow by N" loops the BMOP,
  re-feeding the updated selection each pass.

- **The dissolve / delete family** ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md),
  [`DELETE.md`](DELETE.md)) consumes selections region-extend produces but is
  otherwise unrelated — region-extend never mutates the mesh, only the selection
  set those operators then act on.
