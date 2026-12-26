# Split-edges (edge-separate)

This document describes the **split-edges** operation: BMesh's
*edge-separate* / "open a seam" tool. Given a set of selected edges,
split-edges **peels them apart** so that faces which previously shared a
selected edge no longer do. Each selected interior (manifold) edge is
duplicated once per face that pulls away from it, and the vertices that
those edges run through are duplicated as needed so that the disk fan
around each affected vertex is cut into separate, no-longer-welded fans.
The result is the same surface with one or more **open seams** running
along the selected edges — the geometry is unstitched, not removed.

This is a *low-level seam-opening* primitive, and it is easy to confuse
with two superficially similar operations the firewall documents
elsewhere — keep the distinction firmly in mind:

- It is **not** `edge_split` (the *subdivide* Euler operator that inserts a
  midpoint vertex into one edge, lengthening the mesh's edge count along
  that edge). That operator splits an edge *across its length*; this one
  splits faces apart *along* their shared edge. See the split-edge-make-vert
  Euler operator ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §8.1) for the subdivision primitive.
- It is **not** [`SPLIT.md`](SPLIT.md) (the "tear a whole selection loose"
  operator that *duplicates the selection's closure and deletes the
  originals*). That operator detaches a region into a disjoint **copy** of
  itself; split-edges detaches the surface **along a curve** without copying
  or deleting any faces — every original face survives, only its edge/vertex
  *sharing* changes.

Split-edges is the operator-level wrapper over two Euler-style separate
primitives this document develops in full: **edge-separate** (peel one
face off a manifold edge onto a fresh duplicate edge, §3) and
**vert-separate** (cut a vertex's disk into connected fans, giving each
disconnected fan its own duplicate vertex, §4). The wrapper's own logic is
tagging discipline plus the `use_verts` knob (§2, §5); all the topological
surgery lives in the two primitives.

---

## 1. Parameters and output slots

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The edges to peel apart. Each manifold (radial ≥ 2) edge in the set becomes a seam: every face on its radial cycle past the first is pulled onto its own duplicate of the edge (§3). A boundary edge (radial-1) or wire edge (radial-0) in the set is a no-op for that edge — there is nothing to unstitch — but its endpoints still participate in vertex separation (§4). |
| `verts` | vert set | (empty) | Only consulted when `use_verts` is set. Restricts *which* vertices may be cut apart, so a caller can open a seam along an edge but leave a chosen endpoint welded (the "rip half an edge at a vertex" case — §5). Ignored entirely when `use_verts` is clear. |
| `use_verts` | bool | `false` | Selects the vertex-eligibility rule. When clear (default), **every endpoint of every selected edge** is eligible to be cut (§4). When set, only the vertices named in `verts` are eligible; an eligible vertex is cut, an ineligible one stays welded so its fans remain joined across the seam (§5). |

| Output | Type | Contents |
|---|---|---|
| `edges.out` | edge set | Every edge along the opened seam after separation — the **original** selected edges **plus** the coincident duplicates peeled off them. Splitting one radial-`k` manifold edge contributes `k` entries (the original plus `k − 1` duplicates), so a caller can re-find the full seam, not just the edge it named. A boundary / wire selected edge (nothing peeled) contributes only itself. |

There is no geometry-removal context, no customdata blending, and no
geometric solve: split-edges only re-wires the radial and disk cycles and
creates fresh duplicate elements. New elements (duplicate edges and
vertices) copy their source element's attributes verbatim — each duplicate
has exactly one source, so this is a copy, never an interpolation (the same
contract as [`DUPLICATE.md`](DUPLICATE.md) §4).

---

## 2. The structural picture

Take two quads `A` and `B` sharing a single interior edge `e = {1, 2}`.
Splitting `e` peels the two quads apart along that edge: the shared edge
becomes **two** coincident edges (one bordering `A`, one bordering `B`),
and the two shared vertices `1` and `2` each become **two** coincident
vertices (one in each quad's fan), because each vertex's disk no longer
forms a single connected fan once the only edge joining the two sides is
cut.

```
   before (e = {1,2} selected):        after split_edges:

   3 ---- 2 ---- 5                      3 ---- 2  2'---- 5
   |      |      |                      |      |  |      |
   |  A   e  B   |          =====>      |  A   e  e' B   |
   |      |      |                      |      |  |      |
   0 ---- 1 ---- 4                      0 ---- 1  1'---- 4

   one shared edge e,                   two coincident edges e (with A)
   two shared verts 1, 2                and e' (with B); verts 1, 2 each
                                        doubled into 1/1' and 2/2'.
                                        The strip is now two free quads.
```

`e` and `e'` are coincident (same endpoint positions); they are drawn
displaced only to make the seam legible. The net change is `+2 V, +1 E,
+0 F`: the surface is unchanged in face count and geometry, but the strip
is now two faces that merely touch along a seam rather than share it.

A few structural facts fall straight out of this and recur in the edge
cases (§6):

- **Boundary edges open nothing.** If `e` had only one face (a mesh
  boundary edge), there is nothing on its far side to peel away — the edge
  already belongs to a single face. Selecting it is a no-op for the edge
  itself.
- **The vertex split is the load-bearing half.** Duplicating the edge
  alone would leave both copies still sharing the endpoints, so the two
  faces would still pivot around the same vertices. It is the *vertex*
  separation (§4) — cutting each endpoint's disk into the fans that are
  still connected through *unselected* edges — that actually frees the
  pieces. An interior vertex whose disk stays connected after the edge cut
  (because some unselected edge still bridges the two sides) is **not**
  duplicated.
- **A seam that does not fully cross a vertex leaves it welded.** If only
  *some* of the edges meeting at a vertex are selected, the vertex's disk
  may still be one connected fan afterwards, in which case the vertex stays
  single. This is what makes partial seams (a seam that stops in the
  middle of a face fan) behave sensibly, and it is the same mechanism the
  `use_verts` flag exploits deliberately (§5).

---

## 3. Edge-separate — peel one face off a manifold edge

The first primitive operates on a single manifold edge `e` (radial cycle
length ≥ 2) and a single loop `l_sep` on that edge's radial cycle. It
**peels `l_sep`'s face off `e`** onto a fresh duplicate edge:

```rust
// Conceptual. Precondition: e has at least two faces on its radial cycle
// (it is interior / non-manifold), and l_sep is a loop whose edge is e.
fn edge_separate(mesh, e, l_sep) -> Edge {
    // Make a fresh edge between the same two endpoints, copying e's
    // attributes verbatim. It starts with an empty radial cycle.
    let e_new = mesh.create_edge(e.v1, e.v2, copy_attrs_from = e);

    // Move l_sep's radial membership from e to e_new: remove the loop
    // from e's radial cycle, append it to e_new's, and re-point the
    // loop at its new edge.
    e.radial_remove(l_sep);
    e_new.radial_append(l_sep);
    l_sep.edge = e_new;

    e_new   // now radial-1 (just l_sep's face); e is shorter by one face.
}
```

The postcondition: `e`'s radial cycle is one face shorter, `e_new`'s radial
cycle holds exactly the one face that was peeled off, and both edges still
connect the same endpoints (they are coincident). The two faces that used
to be radial-adjacent across `e` now sit on *different* edges and so no
longer share an edge — though they still share both endpoints until the
vertex split (§4) cuts those.

To split a manifold edge `e` of radial length `k` so every face gets its
own edge, edge-separate is applied repeatedly: peel the first loop off onto
a new edge, then the next, and so on, until `e` is reduced to a single face
(radial-1). A radial-`k` edge thus becomes `k` coincident edges, one per
face. (A boundary edge, radial-1, supports no separation — there is only
one face, nothing to peel.)

This primitive is the same **edge-separate** kernel that
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8 lists among
the radial-cycle surgeries; split-edges is its first operator-level
consumer. Its exact inverse is **edge-splice** (§7): merge two coincident
edges' radial cycles back into one and delete the duplicate.

---

## 4. Vert-separate — cut a disk into connected fans

The second primitive operates on a single vertex `v` and the set of `v`'s
incident edges that have been **tagged** for separation. It cuts `v`'s disk
into the **connected fans** that survive once the tagged edges are peeled,
giving every fan except the last one found its own fresh duplicate vertex.

The work is in three stages: separate the tagged edges around `v` (§4.1),
split `v` into one vertex per connected fan (§4.2), and a conditional
cleanup that splices any accidental duplicate edges back (§4.3). The third
stage is a guard that no-ops in the common 2-manifold case, as §4.3
details.

### 4.1 Stage 1 — separate the tagged edges around `v`

Walk `v`'s disk. For each tagged edge that is still manifold, apply
edge-separate (§3) repeatedly until that edge is reduced to a single face.
This duplicates the edge into one coincident copy per face, so that no two
faces around `v` share a *tagged* edge any more. Boundary and wire tagged
edges are skipped here (they support no separation).

After this stage, the faces around `v` are joined to one another only
through `v`'s **untagged** edges (and through any tagged edge that was a
boundary edge, which still carries its single face). The tagged interior
edges have become "cut lines" in the fan.

### 4.2 Stage 2 — split `v` into one vertex per connected fan

Now partition the faces and edges around `v` into **connected fans**: two
faces are in the same fan if you can walk from one to the other across a
shared edge *that still has both faces on its radial cycle* (i.e. an
untagged interior edge, or a tagged edge that was a boundary edge). Each
maximal such group is one fan.

```rust
// Conceptual. `v` is the vertex; its tagged interior edges have already
// been edge-separated in stage 1 (§4.1), so faces are joined only across
// shared edges whose radial cycle still has both of them.
fn vert_separate_into_fans(mesh, v) {
    // Collect v's incident edges. The last connected fan found keeps v itself;
    // every fan found before it gets a fresh duplicate vertex.
    let total_edges = v.disk_edges().count();
    let mut handled = 0;

    loop {
        // Flood one fan: start from one of v's edges, follow the radial
        // neighbours through faces, collecting every edge reachable
        // without crossing a cut. (A cut is where a tagged edge was
        // peeled so the radial neighbour is no longer present.)
        let fan_edges = flood_one_fan(v);
        handled += fan_edges.len();

        if handled == total_edges {
            // The last fan is left attached to the original v. Done.
            break;
        }

        // Other fans remain on v: give this one its own copy of v and
        // re-point every edge of this fan from v onto the new vertex.
        let v_new = mesh.create_vert(v.co, copy_attrs_from = v);
        for e in fan_edges {
            e.disk_swap_vert(from = v, to = v_new);
        }
    }
}
```

The last fan found stays attached to `v`; each fan found before it is moved onto a
fresh duplicate `v_new` at the same position with `v`'s attributes copied verbatim.
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7 gives the order in
which the fans are found and the disk order each vertex ends with. So a vertex whose disk splits into `f`
connected fans yields `f` coincident vertices (the original plus `f − 1`
duplicates). A vertex whose disk stays a single fan (some untagged edge
still bridges the cut) is **not** duplicated at all — it is left as one
vertex even though edges around it were separated.

### 4.3 Stage 3 — splice accidental duplicate edges back

Stages 1 and 2 can over-produce: edge-separate (§4.1) duplicates an edge
*before* the vertex split knows whether the two sides will end up on the
same vertex or different vertices. If, after the vertex split, two
coincident edges turn out to connect the **same** pair of (possibly newly
duplicated) endpoints — because the fan they belonged to did not actually
get separated — they are a redundant double edge. A cleanup pass merges any
such pair back via **edge-splice** (§7): the two edges' radial cycles are
combined onto one edge and the other is deleted.

This pass is what guarantees the operator never leaves a duplicate edge
between an identical vertex pair (the "split off the edge but not its verts"
corner case the `use_verts` rule also guards against — §5). In the common
2-manifold case it does nothing; it matters only where a vertex's disk
stayed connected (no split) yet an edge around it had been separated, or
where the `verts` restriction left an endpoint welded.

---

## 5. The vertex-eligibility rule and `use_verts`

The wrapper's only real decision is **which vertices stage 2 (§4.2) is
allowed to cut**. Edge separation (§4.1) always runs on every tagged
manifold edge; it is the vertex split that frees the pieces, and the
eligibility rule gates exactly that.

### 5.1 Default — `use_verts = false`

Every endpoint of every selected edge is eligible. After tagging the input
edges, the wrapper tags **both endpoints** of each tagged edge, then runs
vert-separate (§4) on each tagged vertex. This is the "open the whole seam"
behaviour: wherever a selected edge runs, both of its vertices are cut into
fans, so the seam opens fully along its length.

### 5.2 Restricted — `use_verts = true`

Only the vertices named in the `verts` slot are eligible. The wrapper tags
the input edges *and* the named verts, and vert-separate runs only on the
named verts. An edge endpoint that is **not** in `verts` is left welded:
its disk is not cut, so the fans on either side of the seam stay joined
through that vertex even though the edge between them was separated.

This is the "rip half an edge" capability — a caller can open a seam along
an edge but pin one of its endpoints so the surface stays connected there,
which is exactly what a vertex-rip tool needs (cut along an edge from a
boundary inward, hinging on the far vertex).

### 5.3 The both-endpoints-unflagged guard

The restricted mode has one degenerate combination to guard against. If a
tagged edge has **neither** endpoint eligible (both omitted from `verts`),
stage 1 would still peel the edge onto a duplicate, but stage 2 would cut
*neither* endpoint — leaving two coincident edges between the same vertex
pair, i.e. a redundant double edge that the §4.3 splice would then have to
clean up (or, worse, that would survive as a genuine duplicate). To avoid
relying on the cleanup for correctness, the wrapper detects a tagged edge
whose both endpoints are ineligible and **forces both of them eligible**
for that edge. The effect: an edge you ask to split always has at least one
endpoint cut, so the two copies never end up welded at both ends. This is a
rare corner case (you would normally name at least one endpoint), but it is
the invariant that keeps the output free of accidental double edges.

---

## 6. Edge cases and A/B taxonomy

The following cases have well-defined behaviour and are the natural pins
for an A/B comparison against BMesh's `split_edges`.

- **Single interior edge between two quads (the headline case).** The
  shared edge is duplicated once; both endpoints' disks split into two fans
  each, so both endpoints double. Net `+2 V, +1 E, +0 F` (§2). The two
  quads become a touching-but-unstitched pair. The canonical pin: the
  post-split mesh is two disjoint quads sharing no edge and no vertex, each
  a self-contained 4-cycle.

- **Boundary edge selected.** A radial-1 edge has nothing to peel; the
  edge is left untouched and (with `use_verts = false`) its endpoints'
  disks stay single fans (no interior edge was cut), so nothing changes.
  Net `+0/+0/+0`. Pins that boundary edges are no-ops for the edge itself.

- **Wire edge selected.** A radial-0 edge supports no separation and bounds
  no face; selecting it changes nothing. Net `+0/+0/+0`.

- **Non-manifold interior edge (radial ≥ 3) selected.** An edge shared by
  three or more faces is peeled into one edge per face: a radial-3 edge
  becomes three coincident edges (`+2 E`), and each endpoint's disk splits
  into three fans (`+2 V` per endpoint that fully separates). Pins that
  edge-separate iterates correctly past the 2-manifold case — the same
  radial-cycle surgery the radial-edge structure is designed for. The
  `Fixture::nonmanifold_book(3)` book-spine edge `{0,1}` is the canonical
  shape (three triangular pages hinged on one spine edge). With
  `use_verts = false`, splitting the radial-3 spine of that book yields a
  combined net `+2 E` (the spine becomes three coincident edges) and up to
  `+4 V` — each spine endpoint's disk fans into three, so each endpoint that
  fully separates adds two duplicate verts (`+2 V` per endpoint, both
  endpoints separating gives `+4 V`). Each page detaches into a free
  triangle touching the others only at coincident endpoints.

- **Chain of selected edges meeting at a shared interior vertex.** When two
  (or more) selected edges share an endpoint `v`, `v`'s disk is cut by
  *both* edges at once: stage 1 separates each tagged edge, and stage 2
  partitions `v`'s disk into however many connected fans remain. The
  vertex's duplication count is driven by the *fan count*, not the edge
  count — a vertex where two seams cross can split into more than two
  vertices. Pins that the vertex split is fan-connectivity-driven, not a
  per-edge doubling.

- **Interior edge whose endpoint stays bridged by an unselected edge.** If
  a selected edge runs between two vertices but one endpoint also carries an
  *unselected* interior edge bridging the two sides of the seam, that
  endpoint's disk stays a single connected fan and the vertex is **not**
  duplicated — only the other endpoint (if its disk does split) doubles.
  Pins the "partial seam leaves the hinge vertex welded" rule (§2, third
  bullet).

- **`use_verts = true`, both endpoints named (fires fully).** Equivalent to
  the default for that edge — the seam opens fully because both endpoints
  are eligible. The "fires" half of the `use_verts` contrast pair (§5.1).

- **`use_verts = true`, one endpoint named (rips half).** The named
  endpoint is cut; the unnamed endpoint stays welded, so the two faces pull
  apart at one end and hinge at the other. The discriminator versus the
  default is the **vertex count**: the default doubles both endpoints
  (`+2 V` on the two-quad fixture), the restricted single-endpoint case
  doubles only one (`+1 V`). This is the natural **contrast pair** with the
  default-eligibility case — same fixture, same selected edge, differing
  only in `use_verts` / `verts` — and pins that the eligibility rule
  actually gates the vertex split. Without the contrast, a regression that
  ignored `use_verts` and always cut both endpoints would still pass a
  single one-endpoint assertion if the topology happened to match.

- **Empty edge set.** No edges tagged, no verts cut: a whole no-op,
  `edges.out` empty.

The headline pins worth A/B-comparing as the operator's spine are:

1. **Manifold seam opens** — the two-quad single-edge case (`+2 V, +1 E,
   +0 F`, two disjoint quads).
2. **`use_verts` contrast pair** — `use_verts = false` doubles both
   endpoints vs `use_verts = true` with one named endpoint doubling only
   one. The vertex count is the discriminator.
3. **Non-manifold fan separation** — the radial-3 book-spine edge splits
   into three coincident edges and three fans.

---

## 7. Equivalence and testing

Two split-edges implementations are compatible if, for every selection and
input mesh, the post-split meshes are **isomorphic** per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md). The observable contract:

- **Topology** — every selected manifold edge of radial length `k` is
  replaced by `k` coincident edges (one per face); every affected vertex
  whose disk splits into `f` connected fans is replaced by `f` coincident
  vertices; faces are unchanged in count, in corner count, and in winding.
  An unselected, boundary, or wire edge is unchanged, and a vertex whose
  disk stays one fan is not duplicated.
- **Positions** — every duplicate vertex sits at its source's exact
  position (the operator moves nothing; equality is exact, no arithmetic).
  Duplicate vertices are therefore *coincident* — a canonical comparison
  that sorts by position must tie-break coincident verts by connectivity,
  exactly as the project's `CanonicalMesh` already does.
- **Attributes** — each duplicate edge / vertex carries its source's
  attributes verbatim (a copy, not an interpolation; one source per
  duplicate) — only pinned if the canonical form captures the relevant
  layer kind.
- **`edges.out`** — as a set, every edge along the opened seam after
  separation: the live originals plus the coincident duplicates peeled off
  them (a radial-`k` split edge contributes `k` entries). Order is not part
  of the contract.

What is **not** observable and must not be asserted: which duplicate edge a
given face ends up on (the partition of faces across the `k` coincident
edges is an internal choice — only that *some* valid partition leaving each
edge radial-1-or-shorter results is observable), the iteration order of
`edges.out`, and the exact element indices of the duplicates.

---

## 8. Complexity

Split-edges is linear in the touched region:

- Tagging: O(selected edges + named verts).
- Edge-separate (§3 / §4.1): O(1) per peeled face, summed over the radial
  lengths of the selected edges — O(total selected loops).
- Vert-separate (§4.2): per affected vertex, a disk + fan flood, O(disk
  edges + incident loops); summed, O(total incident loops of affected
  verts).
- Splice cleanup (§4.3): O(coincident-edge groups), each group's
  same-endpoint check being small (radial counts are rarely > 2).

Total: linear in the mesh region the selection touches, with no search, no
geometric solve, and no fixed-point iteration. The only allocations are the
duplicate elements and the small per-vertex fan working sets.

---

## 9. Inverse

The inverse of split-edges is to **re-stitch the seam**: weld each
duplicate vertex back onto the vertex it was copied from and splice each
duplicate edge back onto its original (§7 / §4.3 use the same edge-splice
primitive in reverse). A [`WELD_VERTS.md`](WELD_VERTS.md)-style merge keyed
on coincidence reconstructs the original sharing — which is exactly what
the doubles-removal cleanup does after an operation that opened seams it
did not mean to keep. Split-edges itself records no map for this (its only
output is `edges.out`), so the inverse relies on the duplicate vertices
remaining coincident with their sources, which the operator guarantees.
