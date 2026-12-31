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
| `edges` | edge set | (required) | The edges to peel apart. Each manifold (radial ≥ 2) edge in the set becomes a seam: its faces come apart onto duplicates of the edge, except those that still share both of its endpoints afterwards (§4.3). A boundary edge (radial-1) or wire edge (radial-0) is never duplicated, but its endpoints are cut like any others (§4.2). |
| `verts` | vert set | (empty) | Only consulted when `use_verts` is set. Restricts *which* vertices may be cut apart, so a caller can open a seam along an edge but leave a chosen endpoint welded (the "rip half an edge at a vertex" case — §5). Ignored entirely when `use_verts` is clear. |
| `use_verts` | bool | `false` | Selects the vertex-eligibility rule. When clear (default), **every endpoint of every selected edge** is eligible to be cut (§4). When set, only the vertices named in `verts` are eligible; an eligible vertex is cut, an ineligible one stays welded so its fans remain joined across the seam (§5). |

| Output | Type | Contents |
|---|---|---|
| `edges.out` | edge set | The selected edges and the duplicates left of them. A radial-`k` edge contributes one entry for each group of its faces that still shares both endpoints, so at most `k`. A boundary or wire edge contributes only itself. Hidden edges are cut but, by default, not listed (§7). |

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
  already belongs to a single face. Selecting it never duplicates the edge.
  Its endpoints are still cut if their disks have more than one fan (§4.2).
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
    // customdata and every header flag but selection. It starts with an
    // empty radial cycle.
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
own edge, edge-separate is applied repeatedly: peel the loop at `e`'s radial
entry onto a new edge, and repeat until `e` is reduced to a single face
(radial-1). The entry moves on to the next loop each time
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7), so the
loop that comes last in the forward walk from the entry stays on `e`. A
radial-`k` edge thus becomes `k` coincident edges, one per face. (A boundary
edge, radial-1, supports no separation — there is only one face, nothing to
peel.)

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
split `v` into one vertex per connected fan (§4.2), and splice back the
duplicate edges that still join the same two vertices (§4.3).

### 4.1 Stage 1 — separate the tagged edges around `v`

Walk `v`'s disk. For each tagged edge that is still manifold, apply
edge-separate (§3) repeatedly until that edge is reduced to a single face.
This duplicates the edge into one coincident copy per face, so that no two
faces around `v` share a *tagged* edge any more. Boundary and wire tagged
edges are skipped here (they support no separation).

After this stage, the faces around `v` are joined to one another only
through `v`'s **untagged** edges. The tagged interior
edges have become "cut lines" in the fan.

### 4.2 Stage 2 — split `v` into one vertex per connected fan

Now partition the faces and edges around `v` into **connected fans**: two
faces are in the same fan if you can walk from one to the other across a
shared edge *that still has both faces on its radial cycle*, which is an
untagged interior edge. Each maximal such group, with all of its edges at `v`,
is one fan. A wire edge is a fan by itself, tagged or not.

The cut therefore also separates parts that no tagged edge joined. If `v` is
eligible, a wire edge comes off the faces it hangs from, and two groups of
faces that share only `v` (a pinch vertex) come apart. Selecting a wire or
boundary edge at `v` is enough to make `v` eligible (§5).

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
fresh duplicate `v_new` at the same position, with `v`'s customdata and hidden flag. The
duplicate is not selected, even if `v` is (§7).
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7 gives the order in
which the fans are found and the disk order each vertex ends with. So a vertex whose disk splits into `f`
connected fans yields `f` coincident vertices (the original plus `f − 1`
duplicates). A vertex whose disk stays a single fan (some untagged edge
still bridges the cut) is **not** duplicated at all — it is left as one
vertex even though edges around it were separated.

### 4.3 Stage 3 — splice duplicate edges back

Stages 1 and 2 can over-produce: edge-separate (§4.1) duplicates an edge
*before* the vertex split knows whether the two sides will end up on the
same vertex or different vertices. If, after the vertex split, two
coincident edges turn out to connect the **same** pair of (possibly newly
duplicated) endpoints — because the fan they belonged to did not actually
get separated — they are a redundant double edge. A cleanup pass merges any
such pair back via **edge-splice** (§7): the two edges' radial cycles are
combined onto one edge and the other is deleted.

Compare the edges peeled from one edge `e` with `e` first, then the copies from the last
peeled to the first. Of a pair, the one that comes first in that list survives: `e` if it is
one of them, otherwise the copy peeled later. The splice merges no flags: the survivor keeps
its own, so a pair of copies leaves an unselected edge even if `e` is selected.

Splice only after stage 2, and take the edges separated at `v` in the reverse of the order in
which stage 1 separated them. The order decides which slots the deleted copies free first, and
so where later copies are stored.

Example: a selected edge has three faces, and two of them also share an uncut edge at each
of its ends. The two stay on one edge and the third comes off. If the third face is the one
that stayed on `e` (§3), it has the selected edge, and the two share an unselected copy.
Otherwise the two have `e`, still selected, and the third has the copy.

All three stages run at one vertex before the next vertex is cut. The operator goes through the
edges in storage order and, for each tagged one, cuts the first endpoint and then the second if
they are eligible (§5), each vertex once.

The walk is over the live mesh, not a list made at the start. A copy is tagged like its
original, so the walk visits it too if it is stored after the current edge. This matters when a
copy takes a free slot that comes before other tagged edges: its other endpoint is then cut
before theirs. For example, cutting `a` copies the edge `a`-`b` into a free slot before the
tagged edge `c`-`d`, while `a`-`b` itself is stored after `c`-`d`. Then `b` is cut before `c`
and `d`. A new vertex is never eligible.

Because each vertex goes through all three stages, an edge put back at its first endpoint is
separated again at its second. By then the splice has changed its radial order
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7). With three or more faces,
a different one can then stay on `e`. Say `e` reads `C, A, B` and its faces are joined at the
first endpoint. Separating leaves `B` on `e`; splicing `A` back and then `C` makes it read
`C, B, A`. Separating at the second endpoint then leaves `A`.

This pass is what guarantees that the operator never leaves two copies of an
edge between the same two vertices. It is needed on ordinary manifold meshes:
where a seam ends at an interior vertex, the last edge is separated there, the
vertex stays whole, and the edge is spliced back. If the edge's other endpoint
is then cut into fans, the edge is separated for good.

---

## 5. The vertex-eligibility rule and `use_verts`

The wrapper's only real decision is **which vertices are cut**. All three
stages of §4 run at each eligible vertex, and none of them runs at any other
vertex. A tagged edge is therefore separated only at its eligible endpoints.

### 5.1 Default — `use_verts = false`

Every endpoint of every selected edge is eligible. After tagging the input
edges, the wrapper tags **both endpoints** of each tagged edge, then runs
vert-separate (§4) on each tagged vertex. This is the "open the whole seam"
behaviour: wherever a selected edge runs, both of its vertices are cut into
fans, so the seam opens fully along its length.

### 5.2 Restricted — `use_verts = true`

Only the vertices named in the `verts` slot are eligible. The wrapper tags
the input edges *and* the named verts, and vert-separate runs only on the
named verts and those that §5.3 adds. Any other endpoint is left welded: its
disk is not cut, so the fans on either side of the seam stay joined through that
vertex even if the edge between them was separated at its other endpoint.

This is the "rip half an edge" capability — a caller can open a seam along
an edge but pin one of its endpoints so the surface stays connected there,
which is exactly what a vertex-rip tool needs (cut along an edge from a
boundary inward, hinging on the far vertex).

### 5.3 The both-endpoints-unflagged guard

In the restricted mode a tagged edge can have **neither** endpoint named in
`verts`. No stage would then run at either end, and the edge would not be split
at all. The wrapper makes **both endpoints eligible** for such an edge, so every
selected edge has at least one eligible endpoint.

The check goes through the tagged edges once, in storage order, before any vertex is cut. An
endpoint it makes eligible counts for the edges after it. On a path `a`-`b`-`c` with no vertex
named, if `a`-`b` is stored first, it makes `a` and `b` eligible. `b`-`c` then has an eligible
endpoint, so `c` is not made eligible and stays welded. If `b`-`c` is stored first, `a` stays
welded instead. The order in which the caller lists the edges has no effect.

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

- **Boundary edge selected.** A radial-1 edge has nothing to peel, so it is
  not duplicated. If each endpoint's disk is a single fan, nothing changes:
  net `+0/+0/+0`. At a pinch vertex, where two groups of faces share only that
  vertex, the groups come apart: `+1 V` for each extra group.

- **Wire edge selected.** A radial-0 edge is not duplicated either. It is a fan
  by itself, so at an endpoint that has other edges it comes off them: `+1 V`
  for a wire that hangs from a quad. A wire alone changes nothing.

- **Non-manifold interior edge (radial ≥ 3) selected.** An edge shared by
  three or more faces is peeled into one edge per face. If no other edge joins
  the faces, a radial-3 edge becomes three coincident edges (`+2 E`), and each
  endpoint's disk splits into three fans (`+2 V` per endpoint). Pins that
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

- **Topology** — every selected edge ends as one edge for each group of its
  faces that still shares both endpoints. A radial-`k` edge therefore ends as at
  most `k` coincident edges, and as one if neither endpoint came apart. Every
  eligible vertex whose disk splits into `f` connected fans is replaced by `f`
  coincident vertices, and one whose disk stays one fan is not duplicated. Faces
  are unchanged in count, in corner count, and in winding. An unselected,
  boundary, or wire edge is not duplicated, but its fan may move to a copy of an
  endpoint.
- **Positions** — every duplicate vertex sits at its source's exact
  position (the operator moves nothing; equality is exact, no arithmetic).
  Duplicate vertices are therefore *coincident* — a canonical comparison
  that sorts by position must tie-break coincident verts by connectivity,
  exactly as the project's `CanonicalMesh` already does.
- **Attributes** — each duplicate edge / vertex carries its source's
  customdata verbatim (a copy, not an interpolation; one source per
  duplicate) — only pinned if the canonical form captures the relevant
  layer kind.
- **Header flags** — a duplicate edge has its source's seam, sharp and hidden
  flags, and a duplicate vertex its source's hidden flag. Neither is selected.
  The original keeps every flag, so splitting a selected edge leaves one of the
  coincident edges selected. §3 and §4.3 say which faces that edge has. Faces
  keep all of theirs. An outermost run then does the selection flush
  ([`../BMESH.md`](../BMESH.md) §6).
- **`edges.out`** — the selected edges and the copies left of them, in storage order. By
  default hidden ones are left out, though they are cut like the others. A hidden edge's
  copies are hidden too, so none of them is listed. A caller that turns off the operator's
  option to respect hidden elements gets them as well.
- **Which faces keep the original edge** — fixed by §3 and §4.3. The selection
  flag shows it, and so does a caller's handle to the edge.

A comparison of the meshes as stored can also check the places of the duplicates. They follow
from §4.1 to §4.3 and from which slots were free before.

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
