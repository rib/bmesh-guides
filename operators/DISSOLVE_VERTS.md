# Dissolve Verts

This document describes the **dissolve-verts** operation in detail: the
"remove every input vertex and re-stitch the surrounding faces back into
one face per fan" tool. It is the simplest member of the dissolve family
and the foundation the other two — dissolve-edges and dissolve-faces —
reuse the same fan-merge machinery for.

Dissolve-verts is, in BMesh's operator taxonomy, a *destructive
selection-driven local merge*: a set of vertices in, the same mesh out
minus those of them that can be dissolved, with the faces that touched each
dissolved vertex merged into one *per topologically-connected fan of faces
around the vert*. Some input verts stay, such as a bowtie vert or the end of a
wire edge; §3 gives the cases. The operator preserves the surrounding silhouette of the mesh
wherever possible — every edge that was on the mesh's outline before is
still on it after — and only re-stitches the *interior* fans.

For the single-vertex convenience entry point (`BM_vert_dissolve`),
see [`../BMESH_API.md`](../BMESH_API.md) §5 — that helper handles one
vertex at a time with no parameters and is *conceptually* the same
repair, but it is **not the same algorithm**, and the difference is
observable in three ways:

- **(a) The helper sequences its fan joins differently, and therefore
  lands on a different per-face customdata donor.** Both forms merge
  the fan out of the same pairwise join primitive, and both take each
  individual join's per-face attributes from the same place (the face
  on the joined edge's radial entry — §6.3). But the set-input form
  offers every spoke of the vert once, in disk order, whereas the helper
  reserves two spokes,
  merges the fan into **two halves**, and joins those halves last
  (§6.7). The two orders pick different winners on the same mesh: on
  the four-quad `grid_3x3` centre the set-input form's merged octagon
  carries fixture **face 1**'s block and the helper's carries fixture
  **face 3**'s. Neither is "the" dissolve-verts rule — each entry
  point has its own, and an A/B test must compare like with like.
- **(b)** The optional `use_face_split` and `use_boundary_tear`
  pre-passes alter the mesh's topology *before* any vertex is removed,
  which changes which fans the operator sees. The helper has no
  parameters and no pre-passes.
- **(c)** The two can leave different elements even with the pre-passes off: at
  a vert with wire edges (§3), and on boundary fans, where the helper often
  leaves the vert in place (§6.7).

Difference (a) carries over to another operator: the per-vert coarsening step of
[`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) dissolves *through the helper*, so
its merged faces inherit by the helper's rule (§6.7), not by this
operator's (§6.3).

For the higher-level helpers this operator shares structural plumbing
with — dissolve-edges and dissolve-faces (the other two destructive
local merges) — see [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) and
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md). Dissolve-edges reuses the
pairwise join and the garbage collection of §6 here. Dissolve-faces uses
neither (§12).

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | vert set | (required) | The input vertices. Each is processed independently in iteration order; the two pre-passes visit them in storage order instead (§4.1). |
| `use_face_split` | bool | `false` | Pre-pass: before any vert is removed, draw a diagonal across every n-gon (`n ≥ 4`) the vert sits on, separating the vert into a corner of a triangle. See §4. |
| `use_boundary_tear` | bool | `false` | Pre-pass: for any input vert with more than two edges, at least one of them a boundary edge, slice the n-gons at the vert as `use_face_split` does, then kill every edge at the vert and every face still touching it. The rest of each sliced face survives unless it touches another torn vert (§5.1). See §5. |

The operator emits no output buffers. Its visible effect is the absence
of the input verts that could be dissolved (each killed, along with the loops,
edges, and faces the surgery freed). §3 gives the ones that stay. The surviving faces and edges retain their pre-call
handles.

The two pre-pass bools are independent — they may both be set, in which
case `use_face_split` runs first (across every input vert), then
`use_boundary_tear` runs (across just the non-edge-pair, boundary
inputs) — and neither is implied by the other. Both default off.

---

## 2. The structural picture

For a single input vertex `v` with a manifold fan of `k` faces around it
(the disk cycle of `v` has `k` edges and the radial of each of those
edges has length 2, so `v` lives in the interior of a manifold surface),
the surgery is:

```
   before:                              after:

   +------+------+                      +-------------+
   |      |      |                      |             |
   |  f_2 |  f_1 |                      |             |
   |      |      |                      |             |
   +------v------+         -->          |  f_merged   |
   |      |      |                      |             |
   |  f_3 |  f_0 |                      |             |
   |      |      |                      |             |
   +------+------+                      +-------------+

   k = 4 spoke edges incident at v       the k spoke edges are gone,
   (up, down, left, right),              v is gone, and the k faces
   k = 4 faces meeting at v              have been merged into one
   (one per quadrant).                   f_merged whose boundary is
                                         the outer perimeter of the
                                         original 4-face fan.
```

The k faces fanning around `v` are joined into one single face
(`f_merged`) whose boundary is exactly the union of the perimeters of
the input faces minus the `2k` corner loops that touched `v`. The `k`
spoke edges that were incident at `v` are deleted: each spoke was
*interior* to the region the merge swallowed, so it is no longer on the
perimeter of any face and carries **no loops at all** — its radial cycle
is empty and the edge is wire (not "bounded by `f_merged` on both
sides"; the merged face's perimeter runs *around* the spokes, not along
them). The operator's cleanup pass garbage-collects the wire edges the
surgery produced, and the vertex `v` is then deleted.

For a `k`-face fan, the surgery yields:

- **−1 vertex** (`v`),
- **−k edges** (the spokes; the perimeter edges of the merged face
  survive),
- **−(k − 1) faces** (k faces merge into 1).

For non-manifold or boundary `v`, the picture is more nuanced — see §3
for the fan-walk that classifies the topology around `v`, and §7 for
the per-configuration outcomes.

The single-vertex convenience entry point `BM_vert_dissolve` (see
[`../BMESH_API.md`](../BMESH_API.md) §5) is a one-shot version of this
same surgery, with a fixed dispatch table for the manifold,
edge-pair-boundary, isolated-vert, and wire cases (no parameters; no
batch input; no pre-passes; no garbage-collect step). The BMOP set-input
form has no such dispatch. It runs the phases of §6 over all the input verts,
after the pre-passes, and ends with a garbage collection. The two
can differ at wire edges (§3), on boundary fans, and in the merged face's
customdata (§6.7).

---

## 3. Pre-dissolve classification of an input vert

Before the surgery happens, each input vert is classified by the shape
of its incident topology — that classification determines which Euler
operators the surgery resolves to. The four classes are:

| Class | Condition on `v` | Outcome |
|---|---|---|
| **Isolated** | No incident edges (`v.e == None`). | Vertex is killed outright. The mesh otherwise unchanged. |
| **Wire-only** | One or more incident edges, all of them wire (each edge's radial cycle is empty, see [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2). | Decided by the number of edges at `v` when phase 4 reaches it. **Two:** they collapse into one edge and `v` is killed. **One, or three or more:** `v` and its edges stay. See *Wire edges* below. |
| **Edge-pair on a face boundary** | Exactly two incident edges, and the two edges together bound a single face. This is the "vert sitting on the edge of an open patch" case. | The vert is removed via an edge-collapse (`BM_vert_collapse_edge`); the two edges merge into one, the face loses one corner. |
| **Manifold fan** | `v`'s incident faces form a single topologically-connected fan — every face reachable from every other by stepping across a shared interior (radial-2) edge of `v`, with no edge of `v` having radial length ≥ 3, and at most two of `v`'s edges being boundary edges (radial length 1). `BM_vert_is_manifold(v)` returns true. This **includes** boundary fans: a fan whose two outermost spokes are boundary edges and whose interior spokes are radial-2 still satisfies the manifold predicate, because a single-face-user (boundary) edge is permitted — only a loose edge, a radial-≥3 edge, or a *third* boundary edge breaks it (see [`../BMESH_API.md`](../BMESH_API.md) §6, `BM_vert_is_manifold`). | **(This column is the *set-input* form's outcome.)** The fan's interior (radial-2) spokes are joined pairwise, merging the fan's faces into one face if BMesh refuses none of the joins (§6.3, *A refused spoke*). For a **fully-interior** fan (no boundary edge) this consumes every spoke and `v` along with them — `−1 V, −k E, −(k−1) F`. For a **boundary** fan (two boundary spokes), the joins consume only the `k−1` interior spokes; afterwards `v` is left with exactly its two boundary spokes, i.e. it is now a 2-valence edge-pair on the boundary, and a final edge-collapse removes it (§7). This is the main case the operator exists to handle. **The single-vert helper reaches a *different* outcome on the boundary sub-case** — it reserves two spokes before joining anything, and on most boundary fans it leaves `v` standing (whatever it returns). That outcome is indexed by §6.7's `R` rule, not by this row; read it before assuming "a manifold boundary fan dissolves" of the helper. |
| **Multi-fan / non-manifold** | `BM_vert_is_manifold(v)` returns false and `v` has a face: two or more fans of faces meet only at `v`, or some edge at `v` has three or more faces, or both. | **Every spoke with two faces at its turn is joined across, as in a single fan.** Each fan of two or more faces becomes one face. What is left at `v` then decides whether it goes. See *More than one fan* below. A bowtie vert has one face in each fan, so nothing joins and nothing changes. |

**Wire edges.** Phase 1 (§6.1) kills the wire edges at an input vert only if the
vert has a face. The vert's class is then the one its remaining edges give it. A
quad corner with a wire edge on it, for example, loses the wire edge and
dissolves as an edge-pair, and a bowtie vert loses the wire edge and stays.

Killing a wire edge does not delete its far end. If the far end is input too, the
edges and faces it has left decide what happens to it. Otherwise it stays, unless
the clean-up takes it (§6.4). That happens to an inner vert of a run of edges that
two joined faces share: with faces `[0, 1, 5, 2, 3]` and `[0, 4, 2, 5, 1]`, a wire
edge `{0, 5}` and input `[0]`, vert 5 goes with the run.

At an input vert with no face, phase 1 kills nothing:

| Edges at `v` | Result |
|---|---|
| 0 | `v` is killed. |
| 1 | No change. |
| 2 | The collapse of §6.6. The disk anchor `v.e` is killed. The other edge moves to join the two far ends, and keeps its own custom data. It gets the combined flags of the two (§6.6, *Flags of the edge that is left*). |
| 2, and an edge already joins the far ends | The same, and that older edge is spliced into the moved one: its faces move over, and its own flags and data are lost. |
| 3 or more | No change. |

Edges are counted when phase 4 reaches `v`, in input order, so an earlier step
can change the row:

- *Phase 1 at another vert.* Let a wire edge join `v`, which has no face, to an
  input vert that has one. Phase 1 kills that edge at the other end, whatever the
  input order. `v` is then killed if it had no other edge, stays if one is left,
  and collapses if two are.
- *An earlier collapse.* A collapse that splices away an older edge takes one edge
  from each far end. Let vert 0 have wire edges to 1, 2 and 3, and let a wire edge
  join 1 and 2. With input `[1, 0]`, the collapse of 1 leaves vert 0 with two
  edges, so it collapses as well and one edge `{2, 3}` is left. With input
  `[0, 1]`, vert 0 has three edges at its turn and stays.
- *A boundary tear* (§5.1), which can take every face from `v` before phase 1 runs.

An earlier collapse can leave a vert that had a face with one edge too. On a lone
triangle `[0, 1, 2]` with input `[0, 1]`, the collapse of 0 removes the face and
leaves the edge `{1, 2}`, so vert 1 stays. With input `[1, 0]`, vert 0 stays
instead.

Take a chain of wire edges `{0, 1}`, `{1, 2}`, `{2, 3}` whose verts have no other
edges. With input `[1, 2]`, the collapse of 1 leaves an edge `{0, 2}`, and the
collapse of 2 leaves `{0, 3}`. If vert 0 is input as well it has one edge at its
turn, so it stays.

The single-vert helper `BM_vert_dissolve` treats wire edges differently:

| Edges at `v` | Helper | Set-input operator |
|---|---|---|
| One wire edge | Kills the edge and `v`. | No change. |
| Two wire edges | Collapses them. The edge left keeps only its own flags. | Collapses them and combines the flags. |
| Three or more wire edges | No change. | No change. |
| Wire edges and at least one face | No change, except with two edges whose disk anchor is the wire one (§6.7). | Kills the wire edges, then goes by the faces. |

Use the set-input operator as the oracle for wire edges.

**More than one fan.** Phase 3 looks at each spoke by itself and never asks whether
the faces at `v` form one fan. Phase 4 then counts the edges that are left at `v`:

- An open fan leaves two, its outer spokes. This includes a fan of one face.
- A closed fan leaves none.
- A spoke with three or more faces at its turn stays, and so does a refused spoke
  (§6.3).

With no edge left `v` is deleted, with two it is collapsed (§6.6), and with more it
stays. The results with both pre-passes off, where no join is refused:

| Fans at `v` | Faces left | `v` |
|---|---|---|
| Open, of 2 and 1 triangles: `[0, 1, 2]`, `[0, 2, 3]`, `[0, 4, 5]` | `[0, 1, 2, 3]` and `[0, 4, 5]` | stays |
| Open, of 2 and 2 | one for each fan | stays |
| Open, of 3 and 1 | one for each fan | stays |
| Closed, and one open: `[0, 1, 2]`, `[0, 2, 3]`, `[0, 3, 1]`, and the quad `[0, 4, 6, 5]` | `[1, 2, 3]` and `[4, 6, 5]` | collapsed, so the open fan's face loses its corner at `v` |
| Closed, and one triangle | the closed fan's only, as the collapse kills the triangle (§6.6) | collapsed |
| Closed, and two open | one for each fan | stays |
| Two closed | one for each fan | deleted |

*An edge with three or more faces.* It has no loop pair, so it is skipped, but the
other spokes of the same faces are joined. With `[0, 1, 2]`, `[0, 1, 3]` and
`[0, 1, 4]` on the edge `{0, 1}` and `[0, 2, 5]` beside the first, dissolving vertex 0
joins the first and the last into `[0, 1, 2, 5]`. The other two faces and vertex 0 stay.

A join across another spoke can take two faces off such an edge. The faces are counted
when the edge's own turn comes, and each edge has one turn:

- `[0, 1, 2]`, `[0, 2, 3]`, `[0, 3, 1]` close a ring around vertex 0 and become
  `[1, 2, 3]`. A fourth face `[0, 1, 5, 4]` is then alone on `{0, 1}`. Vertex 0 has two
  edges left and collapses, which leaves `[1, 5, 4]`.
- Let two faces, `[0, 1, 4]` and `[0, 1, 5]`, be on `{0, 1}` beside that ring instead.
  If the turn of `{0, 1}` comes before the ring has closed, the edge has more than two
  faces and is skipped. Both faces and vertex 0 stay. If its turn comes after, which it
  does when `[0, 2, 3]` is built first, the two are joined and vertex 0 collapses.
  Both run from 0 to 1, so the join reverses one of them. The joins of the ring have
  moved the edge's radial entry on from `[0, 1, 5]`, the face built last, to
  `[0, 1, 4]`. That face gives the data and the winding, and the result is `[1, 4, 5]`.

This table of classes is a *descriptive* classification — it names the shapes
of incident topology and the outcome each one earns. The single-vertex
helper `BM_vert_dissolve` computes the class explicitly (it calls
`BM_vert_is_manifold` and the edge-count predicates, then dispatches —
see [`../BMESH_API.md`](../BMESH_API.md) §5). The **set-input form does
not classify by `BM_vert_is_manifold` at all.** After phase 1, it realises the
table's outcomes through a pair of predicate-driven phases (§6):

- **Phase 3** offers each edge of every non-edge-pair input vert once, and joins
  across it if it has exactly two faces at that moment. Boundary edges
  (radial-1) and radial-≥3 edges have no loop-*pair* to join, so they are
  silently skipped.
- **Phase 4** re-tests `BM_vert_is_edge_pair` on each input vert *after*
  the joins and collapses any that are now 2-valence.

The two phases compose to produce exactly the per-class outcomes in the
table. The boundary-fan row is the case where this matters most: its one
interior spoke is joined in phase 3 (merging the fan into a single
boundary face), which leaves `v` holding only its two boundary spokes,
so phase 4's `BM_vert_is_edge_pair` test — which was *false* before the
join (3 incident edges) — now reports *true*, and the collapse fires.
**It is therefore wrong to gate the set-input surgery on a
`BM_vert_is_manifold` check up front.** That would leave alone every vert with
more than one fan that has something to join.

The BMOP form also layers a batch pre-pass on top of phases 3–4 — once a
vert's `use_face_split` or `use_boundary_tear` pre-pass has run, the
topology phases 3–4 see *may change*, and the post-pre-pass topology is
what drives the surgery. In particular, `use_face_split` is specifically
designed to *demote* an n-gon-interior fan vert into a triangle-interior
shape, so the merged face after surgery is a clean
quad-from-two-triangles rather than a wide n-gon-merged-with-n-gon.

### 3.1 The fan walk

For a vert `v` in the manifold *interior* class (no boundary edge), the
**fan walk** is the ordered enumeration of the `k` faces around `v`, in
disk-cycle order. The walk is *canonically anchored* — it is not "start
from any face" — and pinning the anchor matters because it determines
the merged face's customdata winner (§6.3). The anchor has two parts:

1. **Start edge: the vert's disk anchor, `v.e`.** Every
   vert stores exactly one incident edge as the **anchor** of its disk cycle (the
   `any_edge` accessor of [`../BMESH_API.md`](../BMESH_API.md) §2 — a
   misleadingly permissive name; it is *the* anchor, not any edge). The
   fan walk begins at the *face on a chosen side* of `v.e`, never an
   arbitrary face. Under the standard build order, `v.e` is the
   **first edge that was ever created incident at `v`** — see "Disk
   order is build order" below — so the anchor is derivable from
   topology plus element-creation order, not from runtime chance. When
   the first face to reach `v` creates two of its edges at once (the
   usual case), the **intra-face sub-rule** below picks which of those
   two becomes `v.e` — and it has **three** cases, keyed on where `v`
   sits in that face's vertex ring: the face's *closing* edge wins at
   both of its own endpoints (the ring's first and last elements), and
   the *incoming* perimeter edge wins everywhere else. Do not shorten
   this to "the incoming edge wins"; the ring's last vertex is a
   counterexample, and it is the one the boundary-fan fixtures of §6.7
   are built on.

2. **Radial side at the start edge: the start edge's *radial entry*,
   `(v.e).any_loop` — i.e. the loop `e.l` names.** An interior edge has
   two radial loops, one per flanking face; the walk's first face is
   the one carrying `v.e`'s radial entry. The entry is **not** an
   attachment: it is the pointer the append and removal rules of
   [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5
   leave behind (a new loop splices in *after* the entry and the entry
   moves *onto* it; a removed loop re-seats the entry *forward onto its
   successor*, and only when the removed loop **was** the entry).
   **Read the stored pointer; do not re-derive it from build order.**

   > **Why this warning is load-bearing *here* specifically.** On a
   > pristine two-face edge the entry happens to be the loop of the
   > **second-built** face, and the worked examples below hand-trace it
   > that way because the fixtures are freshly built. But dissolve-verts
   > **kills faces as it runs** (§6.3 merges the fan pairwise, §6.6
   > collapses). A vertex processed later in the same invocation
   > therefore reads its fan on radial cycles from which loops have
   > *already* been removed — at which point the entry has re-seated and
   > the cycle's forward order is no longer attachment order, so
   > "second-built" names the wrong loop. An implementation that computes
   > the anchor from build order rather than reading the current entry is
   > correct on a single-vertex fixture and wrong on a multi-vertex one.
   > The same applies to `v.e` itself: killing an edge re-seats the disk
   > anchor forward
   > ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5),
   > so re-read it too.

```rust
fn fan_walk(v: VertRef) -> Vec<FaceRef> {
    let mut faces = Vec::new();
    // Anchor: v's disk anchor, then that edge's radial entry. NOT "any
    // loop" — both halves are canonical, and both are READ from the
    // element, never re-derived from build order.
    // Step past a wire anchor exactly as the disk walk of
    // RADIAL_EDGE_STRUCTURE.md §6.5 (step 1) does: the anchor may carry no
    // loops, and a wire edge has no face to start the fan on. (Phase 1 of
    // the surgery kills the wire edges at every input vert that has a face
    // before phase 3 ever walks a fan, so in
    // this operator the fallback never fires — but the walk is defined for
    // any vert, and the two fragments must agree.)
    let e_start = first_non_wire_from_disk_anchor(v)?;   // v.e, or its first
                                                         // non-wire successor
    let l_first = radial_entry(e_start);   // e_start.l, the side we start on
    let mut l = l_first;
    loop {
        faces.push(face_of(l));
        // Cross the spoke whose loop in l's face is l-prev (i.e. the
        // edge of l's face that exits v away from l). Take that
        // spoke's radial-other loop, which is on the next face of
        // the fan.
        let l_radial = radial_other(prev_in_face_cycle(l), v);
        l = l_radial;
        if l == l_first {
            return faces;
        }
    }
}
```

For a closed (interior) manifold fan, this walk visits every face
exactly once and returns the faces in disk-cycle order, then closes back
on the start face. Phase 3 does not run this walk. It takes the spokes in
disk order (§6.3), which need not be the order in which they lie around `v`.
The first element of the returned list, the face carrying `(v.e).l`, gives the
first join its data on an interior fan. §6.3, *Which face gives its data*, says
when that face's data is also what the fan ends with.

**Disk order is build order — and stays that way.** A vert's disk cycle
is a circular linked list; each new incident edge is spliced in *behind
the existing anchor*, and the anchor `v.e` is left untouched once set.
When the anchor edge is **removed**, the anchor re-seats *forward* onto
its disk successor. So `v.e` is the **earliest-attached surviving**
incident edge, and stepping the disk in the "next" direction from `v.e`
visits the incident edges in attachment order restricted to the
survivors, unless an operation has set the anchor directly
([`../BMESH_API.md`](../BMESH_API.md) §7). This is a standing invariant,
not a pristine-mesh reading
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5, "the
disk invariant"). (The disk-cycle iterator `BM_EDGES_OF_VERT` of
[`../BMESH_API.md`](../BMESH_API.md) §7 is exactly this start-at-`v.e`,
step-"next" walk.)

**The radial side has no such invariant** — that asymmetry is the trap.
A radial *append* splices the new loop in after the entry and drags the
entry **onto** it, so on an append-only cycle the entry sits on the
**last**-attached loop and the forward order is attachment order. Both
readings expire on the first removal (RADIAL_EDGE_STRUCTURE.md §6.5).
Use them to hand-trace the freshly built fixtures below; **implement the
entry**, by maintaining the append and removal rules and reading the
stored pointer. Together, the current disk anchor and the current radial
entry make the fan's first face a pure function of the mutation history
— which is what lets an A/B test reproduce BMesh's customdata winner
(§6.3, §11), on a fixture whose build order is known *and* on a mesh the
operator has already been mutating.

**Sub-rule — intra-face edge-creation order fixes the anchor when one
face introduces two of a vert's edges.** "Disk order is build order"
settles the relative order of edges introduced by *different* faces, but
a vert is usually first reached by a single face whose construction
creates *two* edges at that vert at once: the edge arriving at the vert
and the edge leaving it along that face's perimeter. Which of those two
becomes `v.e` depends on the order the face-build creates its perimeter
edges, and that order is fixed:

> When a face is built from an ordered vertex ring
> `[v0, v1, …, v(n−1)]` and its perimeter edges do not yet exist, the
> build creates the **closing edge `v(n−1)–v0` first**, then the
> **opening edges in ascending ring order**: `v0–v1`, then `v1–v2`, …,
> then `v(n−2)–v(n−1)`. (This is the `BM_face_create_verts` perimeter
> contract — see [`../BMESH_API.md`](../BMESH_API.md) §3.)

Number the creation steps in that order: step 1 is the closing edge
`v(n−1)–v0`; step `j + 2` is the opening edge `vj–v(j+1)`, for
`j = 0 … n−2`. Every ring vertex `vk` is touched by exactly two of these
perimeter edges, and if the face is the **first** to reach `vk`, the
**earlier-created** of the two becomes `vk`'s disk anchor — the later one
splices in behind it without displacing it (the disk invariant above).
Which one that is depends on **where in the ring `vk` sits**, and there are
**three** cases, not two:

| Position of `vk` in the ring | Its two perimeter edges on this face | Creation steps | Anchor `v.e` |
|---|---|---|---|
| **seam, `k = 0`** | closing `v(n−1)–v0`; opening `v0–v1` | 1; 2 | the **closing** edge `v(n−1)–v0` |
| **middle, `1 ≤ k ≤ n−2`** | incoming `v(k−1)–vk`; outgoing `vk–v(k+1)` | `k+1`; `k+2` | the **incoming** edge `v(k−1)–vk` |
| **last, `k = n−1`** | incoming `v(n−2)–v(n−1)`; **closing** `v(n−1)–v0` | `n`; **1** | the **closing** edge `v(n−1)–v0` |

The last row is the one that is easy to get wrong, and it is not academic.
For `k = n−1` the vertex's "outgoing" perimeter edge *is* the closing edge —
created **first**, before the whole opening sweep — so the closing edge wins,
not the incoming one. Read the two special rows together and the rule
collapses to a single sentence:

> **The closing edge `v(n−1)–v0` is the anchor at *both* of its endpoints
> (`v0` and `v(n−1)`); every other vertex the face introduces takes its
> *incoming* perimeter edge as its anchor.**

The practical consequence: listing the *same* directed cycle from a
different starting element — `[v, a, b]` versus `[a, b, v]`, identical
winding, identical topology, identical mesh — moves `v` between the seam and
the last position and hands it a **different** anchor. In `[v, a, b]`, `v` is
the seam and the closing edge is `{b, v}`, so `v.e = {b, v}`. In `[a, b, v]`,
`v` is last and the closing edge is `{v, a}`, so `v.e = {v, a}`. One free
choice in how a face is *listed* selects which of `v`'s two corners in it
becomes the anchor. That is exactly the degree of freedom separating the
`open_disk_fan` fixture from `open_disk_fan_boundary_anchor` (§6.7) — and
with it, whether the single-vert helper's base spoke lands on an interior or
a boundary edge, which is what decides the whole outcome there.

This is the rule the §6.3 worked example below derives `v.e` from — no
guessing, no "e.g.".

The same fan is the conceptual input to `BM_faces_join` (§5) for the
n-way merge; whether the n-input form and the pairwise form pick the
*same* winner is examined in §6.5.

For a **boundary** manifold fan, the walk is *open*, not closed: starting
from the boundary-most face, stepping across interior spokes visits every
face of the fan once and then steps off into the second boundary edge,
whose radial-other loop does not exist — the walk terminates there rather
than closing. This open walk is still a single, unambiguous fan; it is
just bounded by the mesh's outline at both ends. The set-input form does
not perform this walk explicitly (it joins interior spokes directly, §6.3),
but the open-walk picture is the right mental model for *which* faces fuse
into the boundary fan's single merged face.

For a genuinely non-manifold vert, no single fan walk exists: a bowtie's
disk cycle splits into two disjoint single-face rings with no spoke
bridging them, and a T-junction's radial-≥3 spoke has no well-defined
"next face" to step to. The single-vert helper's `BM_vert_is_manifold`
precondition rejects both. The set-input form joins whatever spokes have two
faces (§3, *More than one fan*).

---

## 4. The `use_face_split` pre-pass

When the input includes verts that sit at the corner of an n-gon
(`n ≥ 4`), naively removing the vert would merge two n-gons into one
even larger n-gon — wider than the source faces and often visually
undesirable. The `use_face_split` pre-pass addresses this by drawing a
diagonal across every such n-gon *before* the vert is removed, so the
vert ends up isolated inside a triangle and the post-dissolve merge
produces a clean quad rather than a wider n-gon.

### 4.1 What the pre-pass does

For every input vert `v` that has **more than two incident edges**
(`BM_vert_is_edge_pair(v) == false`), and for every corner `l` at `v`
whose face `f` has a corner count `> 3`:

- Take the loops before and after `l` on `f`. Call their vertices `v_prev`
  and `v_next`.
- If **neither** `v_prev` nor `v_next` is itself an input vert (both
  will survive the dissolve), split `f` from the corner at `v_next` to
  the corner at `v_prev` using SFME with its reuse flag set
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3,
  §8.3.1). The result is two faces: `f` itself, now the `(n−1)`-gon with every
  corner except `v`, and a new triangle `(v_prev, v, v_next)`.

The skip when either of `v_prev` / `v_next` is *also* an input vert is
deliberate: if both endpoints of the diagonal will be dissolved next,
adding the diagonal is wasted work, and worse, it would leave the
adjacent n-gon as a temporary state the surgery has to walk through.
The pre-pass conservatively skips such cases.

**A face that visits a vertex more than once.** The split takes the two loops
beside `l`, not the first loops of `f` at `v_prev` and `v_next`. On
`[0, 1, 2, 3, 0, 5, 2, 6]` with input 5, both neighbours are second visits. The
new triangle is `[0, 5, 2]` and `f` becomes `[0, 1, 2, 3, 0, 2, 6]`.

If `f` visits `v` itself twice, each of those corners is tested in turn, on its face as the
earlier slices left it. On `[v, a, v, b]` the slice at the first corner leaves `f` as a
triangle that still has the second, so the second is not sliced.

If `v_prev` and `v_next` are the same vertex, there is no diagonal to draw. BMesh
does not test for this and leaves a broken mesh
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). Refuse the
split, leave the face as it is, and go on to the next corner. The dissolve that
follows treats that face like one the pre-pass never reached.

BMesh can still finish with a valid mesh, when the dissolve goes on to delete the broken
face. The two results then differ. With faces `[0, 2, 4]`, `[3, 0, 4]`, `[1, 0, 2, 3, 2]`
and `[2, 3, 0]` and input `[0, 3]`, BMesh leaves no face. If the cut at 3 is refused, the
face `[2, 1, 2, 4]` is left.

**The input face keeps the large part.** SFME leaves the input face on the
boundary that runs forward from its first corner to its second. Going
forward from `v_next` to `v_prev` passes every corner except `v`. Two
things follow:

- **Selection.** `f` stays selected if it was, and the new triangle is
  never selected. Both parts have the same face layers, material index and
  other face flags (§8.3's table), so those do not show which part is `f`.
- **A later slice on the same face.** Every other corner is still on `f`,
  so a second input vertex there is sliced from the same face. Take a
  hexagon `[0, 1, 2, 3, 4, 5]` with inputs 0 and 3. The slice at 0 splits
  from 1 to 5: `f` becomes `[1, 2, 3, 4, 5]` and the new triangle is
  `(5, 0, 1)`. The slice at 3 splits from 4 to 2: `f` becomes
  `[1, 2, 4, 5]` and the new triangle is `(2, 3, 4)`.

  Splitting from `v_prev` to `v_next` draws the same first diagonal but
  leaves `f` on the triangle `(5, 0, 1)`. A slice at 3 that still names `f`
  then finds neither of its corners there, and the second diagonal is lost.

**An edge already there.** If an edge already joins `v_prev` and `v_next`,
the split adopts it: that edge becomes the diagonal, keeps its own flags and
layers, and gains the two faces of the split. No edge is added. If there is
none, the diagonal is a new edge with default flags and layers. The pre-pass
does not check whether either part duplicates an existing face.

**Order.** The pre-pass visits the vertices in storage order
([`../BMESH.md`](../BMESH.md) §3), not the order of the `verts` input. It makes each split before it looks at the next corner,
so the `> 3` test reads the face as the earlier slices left it. A slice
never changes which corners are next to a later input vertex, because the
diagonal's two ends are not input vertices.

The visiting order applies to every face, because it can change the result.
The cases below assume a face that visits no vertex twice.

- **Five or more corners.** Every input vertex on the face that has more than
  two edges and passes the neighbour test is sliced. The corner set of each
  part does not depend on the order, and `f` is always the part between the
  diagonals. `f`'s first corner can depend on it (§8.3, "First loops").
  Take the pentagon `[0, 1, 2, 3, 4]` with first corner 0 and inputs 0 and 2.
  Slicing at 0 and then 2 moves the first corner to 1 and then to 4. Slicing
  at 2 and then 0 leaves it at 0 and then moves it to 1. Both orders leave
  `f` on the corners 1, 3 and 4.
- **A quad whose opposite corners are both input, each with more than two
  edges.** The slice at the first leaves `f` a triangle, and the second is
  not sliced. On `[0, 1, 2, 3]` with inputs 0 and 2, the slice at 0 leaves
  `f` as `(1, 2, 3)`. If the quad was selected, `(1, 2, 3)` is selected and
  `(3, 0, 1)` is not, whichever of 0 and 2 the caller listed first. The final
  mesh shows this when either triangle is left unjoined, for example when 0
  and 2 have only boundary edges.

### 4.2 Effect on the surgery

The counts in this section assume that the neighbour test skipped no face
at `v`, so that every face there is now a triangle, and that no face at `v`
was sliced at another input vert too. A skipped face keeps all its corners
and enters the merge whole. A face sliced at `m` verts leaves an
`(nᵢ − m)`-gon instead of an `(nᵢ − 1)`-gon (§4.1).

In that case `v` is ringed by triangle-sized fan slices. The downstream
fan-walk + join step (§6.3) merges the `k` triangles back into one face — the *same* face
the n-gons would have merged into, except that all `n_i − 3` "extra"
corners per source n-gon (the corners that didn't touch `v`) are now
shared between the surviving `(n_i − 1)`-gon and the merged face, rather
than dragged into the merged face directly.

The user-visible difference, after the full operator runs, is:

- **Without `use_face_split`:** on an **interior** fan the merged face's
  corner count is `Σᵢ nᵢ − 2k` (every source face contributes `nᵢ − 2`
  corners to the union: `v` itself is swallowed, and each of the `k`
  joined spokes retires one further corner per face it separated). For
  `v` at a 4-fan of pentagons, the merged face would be a 12-gon.

  On a **boundary** fan the post-operator count is `Σᵢ nᵢ − 2k + 1`
  instead, and it gets there in two stages. Such a fan has only `k − 1`
  interior spokes to join (its two boundary spokes are radial-1 and are
  never joined), so one glue fewer runs: the *merged* face — the one §6.7
  works in, while `v` is still a 2-valence corner of it — has
  `Σᵢ nᵢ − 2(k − 1)` corners. The operator then runs the phase-4 collapse
  on that 2-valence `v` (§7), which retires `v` for **one corner more**,
  leaving `Σᵢ nᵢ − 2(k − 1) − 1 = Σᵢ nᵢ − 2k + 1`. On an all-triangle fan
  the two figures are `3k − 2k = k` (interior) and `3k − 2k + 1 = k + 1`
  (boundary, post-collapse) — but those hold **only** on an all-triangle
  fan; apply the formula, not the triangle shorthand.
- **With `use_face_split`:** on an **interior** fan the merged face's
  corner count is **`k`**. Each source face has been cut down to a
  triangle at `v`, so the merged face is exactly the ring of the `k`
  diagonals — one per source face — and a `k`-face fan therefore merges
  into a `k`-gon. (Count it: the `k` triangles have `3k` corner slots.
  `k` of them are at `v` and the merge swallows them. The other `2k` are
  the diagonals' endpoints, and each such endpoint is shared by two
  adjacent triangles — so they account for `2k / 2 = k` *distinct*
  surviving corners.) For `v` at a 4-fan of pentagons, the merged face is
  a **quad**; each surviving source pentagon becomes a separate quad (the
  `(n−1)`-gon left outside the triangle the diagonal cut off).

  On a **boundary** fan the same substitution applies to the first
  bullet's boundary formula (`nᵢ = 3` for every slice), giving
  `3k − 2k + 1 = **k + 1**` post-collapse corners — not `k`. The pre-pass
  does not change *which* stages run, only the `nᵢ` they run on.

`use_face_split` is therefore the right knob for "remove these verts as
if they were never inserted", and the off-default is "merge whatever was
around the vert into one wide face".

### 4.3 Why not the boundary helper

A vert that is already an edge-pair (two incident edges) cannot be
n-gon-split — it doesn't have three different corners on the same face
to draw a diagonal between. The pre-pass simply skips edge-pair input
verts. For those, the surgery is handled by the edge-pair-collapse
branch of the per-vert dispatch (§3); no pre-pass intervention is
needed because removing an edge-pair vert never widens the surrounding
face — the face on each side of the pair loses one corner, which is
strictly fewer, not more.

---

## 5. The `use_boundary_tear` pre-pass

A vert on a mesh boundary (some of its incident edges have radial cycle
length 1 — see [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§6.2) has no faces *outside* the boundary edge to fuse with on that
side. The face-join phase cannot operate on a boundary spoke directly —
there is only one face there for a join to take loops from — so the
default surgery *repairs* a boundary fan rather than tearing it: it
joins the fan's **interior** (radial-2) spokes only, leaving the two
boundary spokes alone, then collapses the now-2-valence corner across
the boundary (§3 manifold-fan row, §7). This is a clean,
hole-free outcome: a boundary fan corner dissolves and the boundary
outline simply continues across its position. That is the **set-input
form's** behaviour, and it holds for a boundary fan of any size.

**The single-vert helper is a different story, and the difference is not
just the customdata donor.** It routes boundary fans through its
manifold-fan path (§3), and that path reserves two spokes before it joins
anything — so whether it reaches the clean outcome depends on **where the
reserved spokes land**, not on the fan being clean. When both reserved
spokes are the fan's two boundary spokes it dissolves the corner exactly
as the set-input form does; in every other configuration it merges the fan
**part or all of the way and then leaves the vertex behind**, usually
returning false. §6.7's "Boundary fans" subsection derives the full rule.
So "only a *genuinely* non-manifold boundary shape makes the helper return
false" is **false**: a perfectly manifold three-face boundary fan makes it
return false too — and a manifold boundary fan of quads makes it return
*true* without removing the vertex. The set-input form has no such failure
mode.

`use_boundary_tear` exists for the opposite intent: when the caller does
**not** want the surface repaired but wants the dissolve site *torn
open*. Where an input vert with more than two edges touches a boundary, the
operator slices the n-gons at the vert (§4.1), then kills every edge at the
vert and every face still touching it. The rest of each sliced face survives
and keeps its diagonal, unless it touches another torn vert (§5.1). An edge that loses its only face is left as wire. It is a deliberately destructive alternative to
the default repair, not a prerequisite for boundary verts to dissolve.

### 5.1 What the pre-pass does

For every input vert `v` whose edge count is **not** exactly 2
(`BM_vert_is_edge_pair(v) == false`) and which has at least one
**boundary edge** incident (an edge `e` with radial length 1, where
`BM_edge_is_boundary(e)` returns true):

- Run the n-gon diagonal pre-pass of `use_face_split` on `v` (so the
  surrounding n-gons are pre-triangulated at the corner; this gives the
  tear a clean termination). The neighbour test of §4.1 here asks whether
  `v_prev` or `v_next` is also being torn, not whether it is an input vert.
- Then, kill every edge incident at `v` *and* every face those edges
  belong to once the slices are made. The cleanup leaves a "hole" in the
  mesh: the perimeter vertices of the destroyed faces survive, but the faces
  and the spoke edges that bounded them are gone. A perimeter edge of a
  destroyed face becomes wire (radial = 0) if no other face uses it. A
  diagonal stays in use as long as the rest of the sliced face survives.

Concretely the tear reuses **the same corner-splitting pre-pass routine
`use_face_split` runs**, in its *edge-deleting* mode: one pass that
performs the diagonal-split phase and then the destroy-everything phase
over the same target set. (The pseudocode of §9 models this as one
`face_split_pre_pass` with a `delete_edges` switch.)

Every slice is therefore made before anything is destroyed. The destroy
phase kills the new triangles, which touch the torn verts. The input face
holds the rest (§4.1), so it survives with its selection unless it touches
another torn vert. A hexagon torn at corners 0 and 3 is sliced at both and
keeps `[1, 2, 4, 5]`. A quad `[0, 1, 2, 3]` torn at 0 and 2 is sliced only at
0 (§4.1), and the rest, `(1, 2, 3)`, dies at 2. Its diagonal `{1, 3}` is then
left as wire, unless another face uses it.

*A neighbour that loses all its faces.* Phase 1 runs after the tear and sees only
the faces that are left. An input vert that was not torn itself, but whose faces
all died, is therefore a vert with no face, and the edge counts of §3 decide:

- Triangles `[0, 1, 2]` and `[0, 2, 3]`, input `[0, 1]`. Vert 0 is torn. Vert 1 is
  an edge-pair, so it is not. It is left with the wire edge `{1, 2}`, and both
  stay.
- Pentagon `[0, 1, 2, 3, 4]` with triangles `[1, 0, 5]` and `[4, 3, 6]`, input
  `[0, 2, 4]`. Verts 0 and 4 are torn, and the pentagon dies unsliced because they
  are neighbours on it. Vert 2 is left with two wire edges, which collapse into
  `{1, 3}`.
- The two triangles again, input `[0, 1, 2]`. Verts 0 and 2 are torn. Vert 1 is
  left with no edge and is killed.

In the last example vert 3 also loses both its edges. It is not an input vert, and
by phase 1 it has no face to be marked through (§6.1), so it stays as an isolated
vert.

### 5.2 When it applies

`use_boundary_tear` only marks verts that are **not edge-pairs and have
at least one boundary edge**. The edge-pair-boundary case
("vertex sitting on the open edge of a strip") goes through the standard
per-vert edge-collapse dispatch (§3) instead — there's no widening to
worry about for an edge-pair vert, so tearing is overkill. Likewise,
fully-interior verts (no boundary edge) are not marked; for those the
default surgery already produces a clean merged face.

The result of the tear is *not* a closed surface — it deliberately
leaves a hole at every torn vert. Callers that wanted "remove these
verts and re-stitch a hole-free surface" should use the default
`use_boundary_tear=false`. The tear is meant for workflows where the
caller wants to *remove material* at the dissolve site, not heal it.

### 5.3 Interaction with `use_face_split`

`use_boundary_tear` *re-runs* the face-split logic internally (via the
shared corner-splitting pre-pass routine) regardless of whether
`use_face_split` is also set in the outer call. The two pre-passes are
sequential:
`use_face_split` runs first on the full input vert set; then the
boundary-tear classification picks out the subset of input verts that
qualify for tearing and runs the destructive pre-pass on those. The
order matters because the face-split pre-pass can change the shape of the
faces the tear then slices and kills.

---

## 6. Topology surgery

After the optional pre-passes, the operator runs three sequential
phases over the input vert set, each across every input vert before
moving to the next phase:

### 6.1 Phase 1 — seed the garbage-collect bits and kill wire edges beside faces

For every input vert `v`:

- Mark `v` with the **garbage-collect bit** (a transient tool-flag, see
  [`../BMESH.md`](../BMESH.md) §7), whether or not it has a face.
- For every face with a corner at `v`, walk the face's whole perimeter and mark
  the vert and the edge of every corner on it, not only of the corner at `v`.
- If `v` has at least one face, walk its disk cycle and **kill every wire edge**
  (`BM_edge_is_wire` returns true: radial cycle is empty). If `v` has no face,
  kill nothing. Its wire edges stay and are not marked (§3, *Wire edges*).

The marks reach edges that do not touch `v`. Quads `[0, 1, 2, 3]` and
`[0, 4, 2, 1]` share the edges `{0, 1}` and `{1, 2}`. Dissolving vert 0 joins them
across `{0, 1}`, and `{1, 2}` is then without a face too. It was marked as an edge
of both quads, so phase 4 kills it, and with it vert 1, which has no edge left.
Phase 4 then collapses vert 0, which leaves the triangle `[3, 4, 2]`. Marking only
the edges at vert 0 and their ends would leave `{1, 2}` in the mesh.

The cleanup (§6.4) deletes only elements marked here, and only once they are
wire or isolated. A mark is set through a face, or because the vert is input. An
edge that is already wire in phase 1 is therefore never swept, even at a marked
vert: with a wire edge `{1, 5}` added to the two quads, vert 1 and
`{1, 5}` stay. So does a vert outside the input that phase 1 finds isolated.

### 6.2 Phase 2 — flag edge-pair verts

For every input vert `v`:

- Test whether `v` is an edge-pair (`BM_vert_is_edge_pair` returns
  true). If so, mark it with the **edge-pair-pending bit**. The edge
  pairs are *not* dissolved here — the actual collapse happens in
  phase 4 — but the flag is set *before* phase 3 so that the test sees
  the pre-phase-3 topology rather than the partially-modified state
  phase 3 produces.

The flag-then-act split is a recurring pattern in the dissolve family
and matters because phase 3's face joins may *change* a neighbouring
vert's edge count — collapsing two triangles into a quad across a
joined edge can demote a neighbour from "edge-pair" to "not", or vice
versa. By snapshotting the predicate before the joins, the operator
avoids feedback loops where joining around one vert changes the
classification of the next.

### 6.3 Phase 3 — merge each non-edge-pair fan

For every input vert `v` that is **not** flagged as edge-pair:

- For each edge `e` incident at `v` whose radial cycle has exactly two
  loops (`BM_edge_loop_pair(e)` returns the two loops), call
  `BM_faces_join_pair` on those two loops. This is the pairwise form of
  the composed face join
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face
  join"): it builds a new face over the two faces' outer boundary, copying
  per-face data from the face on the first-passed loop, and kills both
  input faces. `e` is left as a wire edge (property 3 below).

**The order.** The input verts are taken in input order. At a vert's turn, its spokes
are taken in disk order: from the anchor `v.e` as it stands then, stepping `next`, each
once (§3.1). A join in this phase never adds, removes or reorders an edge of a disk, so
the list of spokes may be collected at the start of the vert's turn. Everything else is
read when the spoke's own turn comes, because the joins before it change all of it:

- how many faces the spoke has, which decides if it is joined across at all;
- which face holds its radial entry. That face is passed first, and its radial partner
  second;
- whether the two faces' loops start at the same vertex. If they do, the second face is
  reversed before the join ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.5).

**A refused spoke.** BMesh refuses a join when the outline of the two faces is not one
simple cycle ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Failed
join*). The commonest cause is that they also share a vertex away from the spoke, on no
edge that both use. The operator ignores the refusal:

- The joins already made stand, and the later spokes are still tried.
- Both faces of the refused spoke stay, with the spoke. No slot is taken or freed.
- If the second face was reversed for the join, it stays reversed. Its first corner, its
  layers and flags, and every radial entry are as they were. The stored normals of the
  whole mesh are recomputed when the operator returns, so its normal ends on the side its
  new winding gives.

The two faces may share another spoke, or the spoke's other end may be input too. The same
join is then tried again and refused again, unless a join in between has changed one
of the faces. The direction test runs at every attempt. A retry finds the two loops
running opposite ways and reverses nothing, unless one of the faces has been reversed
since by a join across another spoke. A spoke with both its loops on one face is
different: a reversal turns both loops, so if they run the same way, every attempt reverses
the face again ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.5). The face
`[0, 1, 2, 3, 4, 2, 3, 5]` with inputs 2 and 3 is offered `{2, 3}` twice and ends as it
began.

Example: `[3, 2, 1, 0, 4]`, `[3, 0, 1]` and `[1, 4, 2]`, with inputs 0 and then 1.

1. At vertex 0 the join across `{0, 1}` is refused. The loops run opposite ways.
2. At vertex 1 the join across `{1, 2}` is refused, and leaves the first face reversed.
3. Next, `{0, 1}` is tried again. Its loops now run the same way, so the first face, which
   does not hold the entry, is reversed again. The join is refused.

All three faces end as they began.

Example, wound the same way: `[0, 1, 2, 3]` and `[0, 1, 4, 2, 5]`, built in that order,
with input vertex 0. They meet on `{0, 1}` and again at vertex 2. The pentagon holds the
radial entry, so the quad is reversed, and the join is refused. The mesh ends with
`[0, 3, 2, 1]` and `[0, 1, 4, 2, 5]`. With the faces built in the other order, the
pentagon ends reversed. With the pentagon given as `[1, 0, 5, 2, 4]`, the two run opposite
ways along `{0, 1}` and nothing changes at all.

Example, one refusal in a fan: `[0, 1, 6, 2]`, `[0, 2, 7, 3]`, `[0, 3, 8, 7, 4]` and
`[0, 4, 9, 5]`. The middle two also share vertex 7. The joins across `{0, 2}` and
`{0, 4}` succeed and the one across `{0, 3}` is refused. Two faces are left,
`[0, 1, 6, 2, 7, 3]` and `[0, 3, 8, 7, 4, 9, 5]`, whichever of the three spokes comes first.

*What phase 4 then does with `v`* depends only on the edges left there. The spokes
joined across have no face and are swept. In the open fan above vertex 0 keeps the
edges to 1, 3 and 5, so it stays. In a closed fan the last two faces share two spokes. If both
are refused, those two edges are all that is left at `v`, and it is collapsed.
Example: `[0, 1, 5, 2]`, `[0, 2, 6, 3]`, `[0, 3, 7, 4]` and `[0, 4, 6, 1]` end as
`[1, 5, 2, 6, 3, 7, 4]` and `[1, 4, 6]`, with one edge `{1, 4}` between them and
no vertex 0.

A later join can also remove the cause of a refusal. In `[0, 1, 5, 2]`,
`[0, 2, 4, 5, 3]`, `[0, 3, 5, 1]` the first join is across `{0, 2}` and is refused,
because the first two faces share vertex 5. The third face fills the gap between them. It
joins the first, and their union then joins the second, which leaves `[2, 4, 5]`.

The operator joins pair by pair at every valence. §6.5 says how the result differs from
a single `BM_faces_join` over the fan.

Three properties of this sweep decide the customdata below. All three are
specific to the **set-input** form:

1. **One pass, no restart.** The spokes are enumerated *once*, in disk
   order from the anchor `v.e`, and the enumeration is not re-seeded
   after a join. (The disk iterator has already stepped past the
   current spoke by the time the join runs, so the join is free to
   consume it.)
2. **No spoke is reserved.** Every radial-2 spoke of `v` is offered to
   the sweep — there is no "keep this one out of the merge" edge. A closed
   fan of `k` faces takes `k − 1` joins. The last of them also takes both
   faces off the one spoke that is left, so that spoke is wire and its turn
   does nothing.
3. **Nothing is deleted during the sweep.** The joins run in their
   *no-delete* mode: the faces they consume are killed, but the spent
   spokes and the vert itself are left behind as wire/isolated debris
   for phase 4's garbage-collect sweeps (§6.1, §6.4). That is why the
   disk enumeration remains well-defined for the whole pass even though
   every spoke is being retired underneath it.

A note on customdata: each join-pair call uses the rule of
`BM_faces_join_pair` (see [`../BMESH_API.md`](../BMESH_API.md) §5),
which takes the *first-passed* face as the donor. The merged
face is freshly created and seeded from that first-passed face's
attributes; the second-passed face contributes none of its per-face
customdata. The first-passed loop is the one the phase's edge walk
yields first — and that walk is canonically anchored, so "first" is
reproducible:

- **Which edge fires first.** Phase 3 enumerates `v`'s edges with the
  disk-cycle iterator (`BM_EDGES_OF_VERT`), which starts at the
  disk anchor `v.e` and steps in the disk "next"
  direction (§3.1, [`../BMESH_API.md`](../BMESH_API.md) §7). The first
  edge that qualifies — **the first radial-2 (loop-pair) edge in that
  order** — drives the first join. The qualifier is load-bearing:
  boundary (radial-1) and radial-≥3 spokes have no loop *pair* and are
  skipped, so on a **boundary fan** whose anchor happens to be one of
  its two boundary spokes the first join fires on a *later* edge of the
  disk. Only on a **fully-interior** fan is every spoke radial-2, and
  only there is the firing edge `v.e` itself.
- **Which side of that edge wins.** The join is called as
  `BM_faces_join_pair(l_a, l_b, delete=false, double_out=none)` with `l_a`
  the firing edge's **radial entry** (`e.l`) and `l_b` its radial partner.
  The donor of the merged face's per-face customdata is `l_a`'s face. The
  entry is read from the edge, not derived from build order (§3.1, point 2);
  on a *pristine*
  two-face edge it reads as the loop of the **second-built** of the two
  flanking faces, which is how the worked examples below hand-trace it —
  but by the time this phase runs on a *later* vertex of the same
  invocation, faces have already been killed and that reading no longer
  holds.

- **Which mode the join runs in.** Both of the join's axes
  ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.6–§4.1.7) are pinned by
  this call site, and neither takes its default reading. `delete = false`
  is the **non-deleting** mode: each pairwise call kills its two flanking
  faces **by name** and leaves the dissolved spoke standing as a **wire
  edge** rather than destroying it — which is precisely why the operator
  needs the garbage-collect bits it seeded in §6.1 and the sweeps it runs
  in §6.4 (kill the GC-flagged edges whose radial is now empty, then the
  GC-flagged verts whose disk is now empty). The dissolved vertex `v`
  itself is removed by that sweep, not by the joins. `double_out = none`
  is the **reuse** form: on the rare region that produces a coincident
  face, the join resolves the overlap itself and hands back the
  pre-existing face. Together with dissolve-edges and dissolve-limit, this
  operator makes the non-deleting mode the *majority* calling convention
  in the dissolve family — `dissolve_faces` is the exception, not the rule.

**Which face gives its data.** Each join takes the union's per-face data, and its
winding, from the face on the spoke's radial entry. Read the stored entry at the spoke's
turn. Earlier joins move it in two ways
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5):

- A join builds a new face, which puts a new loop on every edge of its outline. That loop
  becomes the edge's entry.
- The join then kills its two faces. If one of them holds an edge's entry, the entry moves
  to the next loop in the edge's radial cycle.

For a spoke that has never had more than two faces, this comes to:

| The two faces | The one passed first |
|---|---|
| Neither was made by a join | the one on the stored radial entry |
| One was made by a join | that one |
| Both were made by joins | the one made later |

The table does not hold for a spoke that has had three or more faces. There a join across
another spoke can take away the union that held the entry, and leave it on an original
face. Two examples with input vertex 0:

- `[0, 1, 4]`, `[0, 5, 3]`, `[0, 5, 2]`, `[0, 2, 1]`, `[0, 3, 4, 2]`, `[0, 2, 6]`. The edge
  `{0, 2}` has four faces. The join across `{0, 1}` leaves a union on it, and the
  joins across `{0, 3}` and `{0, 5}` take the other two faces off. At its turn it has that
  union and `[0, 2, 6]`, and the original face holds the entry. The faces end as
  `[1, 2, 6, 4]` with the data of `[0, 2, 6]`, and `[2, 5, 3, 4]` with that of
  `[0, 3, 4, 2]`.
- `[0, 2, 4]`, `[0, 1, 3]`, `[0, 2, 1]`, `[0, 4, 1]`, `[0, 3, 1, 4]`. The join across
  `{0, 2}` leaves a union on `{0, 1}`. The union made across `{0, 3}` is a double of
  `[0, 4, 1]`, so it is dropped and that face kept (§8). At its turn `{0, 1}` has the first
  union and `[0, 4, 1]`, and the entry is on `[0, 4, 1]`. One face is left,
  `[1, 2, 4]`, with that face's data.

> **Set-input donor rule.** Follow the joins in spoke order and read the entry at
> each. Suppose that no spoke has ever had more than two faces, that no join is refused,
> that no union is dropped for a double, and that every join after the first has the
> union made last on one side.
> Then the fan ends with the data of the first join: the radial-entry face of the
> **first radial-2 spoke in disk order from `v.e`**. A fan of up to three faces always
> meets the last condition.

*Two parts that meet.* Disk order follows the order in which edges were attached, so
consecutive spokes in it need not be neighbours around `v`. Take the open fan
`[0, 1, 2]`, `[0, 4, 5]`, `[0, 2, 3]`, `[0, 3, 4]`, built in that order. Vertex 0's
spokes with two faces come in the order `{0, 2}`, `{0, 4}`, `{0, 3}`:

1. Across `{0, 2}`: `[0, 2, 3]` holds the entry and gives its data to the first union.
2. Across `{0, 4}`: neither face is that union. `[0, 3, 4]` holds the entry and gives its
   data to a second one.
3. Across `{0, 3}`: both faces are unions, and the second was made later.

The fan ends as `[1, 2, 3, 4, 5]` with the data of `[0, 3, 4]`, although the first
join took its data from `[0, 2, 3]`. The winding follows the same rule. With
`[0, 1, 2]` and `[0, 2, 3]` turned round, the first union is wound against the second,
is reversed at the third join, and the result has the same winding as before.

*The first radial-2 spoke is not always the anchor.* On a fully-interior fan every spoke
has two faces, so the first join is across `v.e` itself. On a boundary fan the anchor can
be a boundary spoke, which is skipped.

That step generalises into the rule the whole dissolve family's
customdata flow rests on. State it once, here, and reuse it — **with
its bounds**, which are as load-bearing as the rule:

> **The join-donor rule.** Every **pairwise** face-join in the dissolve
> family takes the merged face's per-face customdata from the **radial
> entry face of the edge it joins across**. Nothing else about the
> surgery — element indices, build order, geometric fan order — enters
> into it.
>
> And because the family **constructs** its union, each join re-seats
> every perimeter edge's entry onto that union
> ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5,
> "There is no third rule"). Under the conditions of the set-input donor rule
> above, that union is the donor of the next join each time, and the first
> join's winner survives to the end.

**The bound that matters most, because it is the one that has already
caused a regression:** the re-seat above is **not** a property of
"joining". It is a property of **constructing a face**, and it follows
mechanically from the append rule — there is no deliberate "seat the
union on its perimeter" step anywhere in the model
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5's
entry-motion discriminant). The **Euler** join-face-kill-edge
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.4) is a
*different* primitive that reaches the same topology by **reusing** one
input face's handle and re-splicing the other's loops in place. It
mints no loop, and therefore **moves no radial entry at all**. The
dissolve family never calls it; extrude's wall absorption
([`EXTRUDE.md`](EXTRUDE.md) §7.3) does, and its entries correspondingly
stay put.

So: *"a join re-seats the perimeter"* is **false** as a universal. The
true statement is *"a face **construction** seats itself on its
perimeter"*, and the dissolve family inherits the re-seat only because
its join happens to construct. Do not move the re-seat into a shared
join primitive; put it where the model puts it — in face construction.

Three further bounds, each of which a naive reading gets wrong:

1. **The convenient shorthand "an edge's entry is the most recently
   created face incident to it" is a *reading*, not the rule.** It holds
   on radial cycles that have only ever been **appended** to, and on
   radial-2 (manifold) edges. It is an *append*-order statement.
   Removal re-seats the entry *forward onto its successor*, and only
   when the removed loop **was** the entry (§3.1, point 2) — so on a
   **radial-≥3** edge that a surgery has removed a loop from, the entry
   lands on the successor of the removed loop, which is in general
   **neither** the most recently created face nor the second-most-recent.
   Safe scope: *manifold (radial-≤2) edges, and any edge no removal has
   touched since the last face was created on it.* Every edge this
   operator joins across is radial-2 by construction, so the shorthand is
   sound here; do not export it to a radial-≥3 context. The invariant
   statement — good everywhere — is §6.5's pair of local rules.
2. **The donor rule is about the *pairwise* join only.** The **n-input**
   join (§6.5) does not consult any radial entry at
   all: its donor is `faces[0]`, the first entry of the array the caller
   hands it. Dissolve-faces (§12) merges its islands with exactly that
   form, so its donor is chosen by the island walk's ordering, not by an
   entry. "Entry face of the joined edge" is a statement about the
   pairwise join and nothing else. (The n-input join still **constructs**
   its union, so it re-seats perimeter entries just as the pairwise one
   does — but it constructs it **once**, so each perimeter edge is seated
   exactly once, never once per intermediate pair. See
   [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face
   join".)
3. **After a duplicate-edge splice (§6.6) the entry moves with the
   loops.** The splice migrates the dying duplicate's loops onto the
   surviving edge (appending them to *its* radial cycle), so the
   survivor's entry is re-seated by those appends and is then the last
   loop migrated, not whatever the survivor's entry was before. A
   schedule that collapses before its final join (§6.7's step 2 can, in
   principle, run a reaping collapse ahead of the final half-join) must
   re-read the surviving edge's entry *after* the splice, never cache it
   across one.

Given the entry-reseat rule, **the order in which the joins fire** decides a
fan's final customdata donor. The single-vert helper joins in another order
(§6.7) and can end with another donor. Compare each entry point only with its
own BMesh counterpart.

> **Worked example (the `grid_3x3` centre).** The four quads are built
> in order `f0 = [0,1,4,3]`, `f1 = [1,2,5,4]`, `f2 = [3,4,7,6]`,
> `f3 = [4,5,8,7]`, all verts pre-created and no edges existing before
> the faces. We derive `v.e` for the centre vert 4 step by step.
>
> Vert 4 is first reached by `f0 = [0,1,4,3]` — it appears in no
> earlier face. Within `f0`'s ring `[v0=0, v1=1, v2=4, v3=3]`, vert 4
> sits at ring position `k = 2` with `n = 4`, i.e. the **middle** row of
> §3.1's table (`1 ≤ k ≤ n−2`) — neither the seam `v0` nor the ring's
> last element, so neither of the two closing-edge rows applies. Its two
> perimeter edges on `f0` are the **incoming** edge `v1–v2 = {1,4}` and
> the **outgoing** edge `v2–v3 = {4,3}`. Apply the §3.1 intra-face
> order (closing edge first, then the ascending opening sweep) to `f0`:
>
> | Build step | Edge created | Ring pair |
> |---|---|---|
> | 1 (closing) | `{3,0}` | `v3–v0` |
> | 2 | `{0,1}` | `v0–v1` |
> | **3** | **`{1,4}`** | **`v1–v2` (incoming at vert 4)** |
> | 4 | `{4,3}` | `v2–v3` (outgoing at vert 4) |
>
> So `{1,4}` is created at step 3, *before* `{4,3}` at step 4. Vert 4
> had no prior incident edge, so `{1,4}` — the first edge created at
> vert 4 — becomes the disk anchor: **`v.e = {1,4}`**. The later `{4,3}`
> splices in behind the anchor and does not displace it. This is the
> incoming-edge-wins net result of the §3.1 sub-rule; there is no other
> consistent outcome.
>
> Now resolve the side. The edge `{1,4}` is shared with `f1 = [1,2,5,4]`,
> which is built *second* and reuses `{1,4}` (the "do not duplicate"
> reuse appends `f1`'s loop to `{1,4}`'s radial cycle, and the append
> rule re-seats the **entry** `e.l` onto it — this fixture is pristine,
> so the entry reads as the last-attached loop). So `(v.e).l` is `f1`'s
> loop. The first — and
> CD-deciding — join therefore passes `f1` as `l_a`, and **the merged
> octagon inherits `f1`'s per-face customdata**, fixture face 1, not
> `f0`. (Had `{4,3}` instead been `v.e`, its second-built sharer is
> `f2`, and face 2 would win — but the intra-face order above rules
> `{4,3}` out as the anchor, so face 2 does not win.) An implementation
> whose fan walk starts on `f0`'s side, anchors on `{4,3}`, or sweeps
> perimeter edges in a different order picks the wrong winner here;
> aligning its build order and its walk to start at `v.e = {1,4}` and
> take the `e.l` side reproduces BMesh exactly.
>
> Each of the remaining two joins has the running union on one side.
> After the first join the merged face `F₁ = f1 ⊕ f0` has been created,
> so by the entry-reseat rule every surviving spoke on its perimeter —
> `{4,3}` and `{5,4}` — now has `F₁` as its entry face. The sweep
> reaches `{4,3}` next: entry `F₁`, partner `f2`, donor `F₁` → `F₂`.
> Then `{5,4}`: entry is now `F₂`, partner `f3`, donor `F₂` → `F₃`. By
> the time the sweep reaches the fourth spoke `{4,7}` the fan is one
> face, that spoke is wire, and the iteration is a no-op. `F₃` carries
> `f1`'s block, unchanged from the first join. Cross-checked against
> the oracle: the merged octagon's per-face layer reads fixture face
> 1's value.
>
> **The single-vert helper, on this very fixture, answers face 3.**
> Same mesh, same vertex, same join primitive — different schedule
> (§6.7). This is the single most common way an A/B test of this
> operator goes wrong.

> **Worked example (a boundary fan — where the `(v.e).l` shorthand
> breaks).** Take `hexagon_with_two_triangle_tabs`: a hexagon
> `[0,1,2,3,4,5]` built first (face 0), then a triangle tab on edge
> `{0,1}` (face 1) and another on `{2,3}` (face 2). Corner vert 0 is a
> two-face boundary fan: it carries the interior spoke `{0,1}` (shared
> by the hexagon and tab 1) and two boundary spokes.
>
> Vert 0 is the hexagon's **seam** vertex `v0`, so by the §3.1 sub-rule
> its first-created incident edge is the hexagon's *closing* edge
> `{5,0}` — created at build step 1, before the opening edge `{0,1}` at
> step 2. So **`v.e = {5,0}`**, and `{5,0}` is a **radial-1 boundary
> edge whose only face is the hexagon**. The `(v.e).l` shorthand would
> therefore name face 0.
>
> **It is wrong here, and BMesh says so.** Phase 3 *skips* `{5,0}` — a
> radial-1 edge has no loop pair — and fires on the first radial-2 spoke
> in disk order, which is the interior spoke `{0,1}`. That edge's entry
> is the last face attached to it: the **tab**, fixture face 1. The
> merged boundary face carries **face 1**'s block, not face 0's, and the
> A/B arm `dissolve_verts_boundary_fan_face_cd_identity_single_corner`
> pins exactly that **by value**: it asserts that the tab's block survives
> and that the hexagon body's block does **not** — so it refutes the
> shorthand, rather than only showing the two backends agreeing. This is why the donor rule keeps its "first
> radial-2 spoke" qualifier: drop it and the boundary fan — a shape this
> operator fully supports (§3, §7) — is mispredicted.

For verts that *are* flagged as edge-pair, this phase is skipped — they
are collapsed in phase 4 instead. (The flag-then-act pattern: phase 2's
flag carves the input set into "join here" and "collapse here", and
phase 3 only touches the "join here" subset.)

**The boundary-fan corner threads through this phase.** Take the
two-face case: a boundary fan corner with one interior radial-2 spoke
and two boundary spokes is *not* flagged in phase 2 — it has three
incident edges, so it is not an edge-pair before phase 3 runs. Phase 3
therefore *does* process it: its single interior spoke qualifies for
`BM_edge_loop_pair`, so the two faces of the fan (e.g. one body face
and one tab face) fuse into one, and that interior spoke is consumed.
A `k`-face boundary fan generalises this: it has `k − 1` interior
spokes, each joined in turn (§7), and once the last is consumed, what
remains incident at `v` is just the two boundary spokes — `v` is now a
2-valence vert on the boundary, if none of the joins was refused. It does not get an edge-pair flag retroactively (the flag was
snapshotted in phase 2); instead phase 4 re-tests the predicate fresh
(§6.4) and catches it there.

### 6.4 Phase 4 — collapse edge-pair verts and garbage-collect

After every fan-merge is done:

- For every garbage-collect-flagged edge whose radial cycle is empty
  (i.e. the edge is now wire after the joins), kill it. This sweeps
  away the spoke edges that became internal-to-the-merged-face
  artefacts of phase 3, and any other edge that the joined faces shared
  (§6.1). An edge that was already wire in phase 1 is not flagged and stays.
- For every input vert `v` that is an edge-pair **at this point**, run
  the **edge-collapse primitive** (`BM_vert_collapse_edge`) on `v`. The
  predicate is tested *fresh* here over the whole input set — it is
  **not** the phase-2 flag. This matters in both directions: a vert that
  *was* an edge-pair in phase 2 may have stopped being one (a
  neighbouring join changed its count), and — the load-bearing case — a
  vert that was *not* an edge-pair in phase 2 may have *become* one
  because phase 3 consumed one of its spokes. The **boundary-fan corner**
  is exactly the second case: 3 edges before phase 3, 2 edges after, so
  it qualifies for collapse here even though it carried no edge-pair flag.
  A vert with no face and two wire edges qualifies in the same way.
  The collapse splices the two incident edges into one, removing `v` and
  one of its edges, and — crucially — **reaps any adjacent face that the
  collapse pushed below 3 sides** (see §6.6). On a boundary fan, the two
  spliced edges are the two boundary spokes, and the merged face (the
  single face the phase-3 join produced) loses one corner across the
  boundary.
- For every garbage-collect-flagged vertex whose edge count is now zero
  (i.e. the vert is isolated after the joins and collapses), kill it.
  This sweeps away an interior-fan vert, an input vert that was isolated
  from the start, and a faceless input vert that lost its last edge in phase 1
  at the other end or in a tear. It also takes an inner vert of a run of edges
  that two joined faces shared (§6.1). A wire-only input vert that still has an
  edge is not isolated and stays.

The order — wire edges first, then edge-pair collapses, then isolated
verts — is significant: each step can produce work for the next. The
join in phase 3 leaves wire spokes; killing those wire spokes reduces
some surviving edge-pair-flagged verts to single-edge verts and they no
longer qualify for collapse (which is why phase 4 *re-tests* the
edge-pair predicate); the collapses in turn may strand verts that lost
both edges, which the final isolated-vert sweep handles.

### 6.5 Why join-pair and not join-many

`BM_faces_join` ([`../BMESH_API.md`](../BMESH_API.md) §5) takes any number of
faces and merges them in one call. BMesh does not use it here. The operator calls
the pairwise form, which passes two faces to the same join
([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.5), once per spoke at every valence.

One join over the whole fan gives the same outline only when no join is refused either
way, and it can still differ in the rest of the mesh. A compatible implementation must
reproduce the pairwise schedule. The differences:

- **A refused spoke.** One call merges all of the fan or nothing. The pairwise joins keep
  what succeeded (§6.3, *A refused spoke*).
- **A fan that one call refuses though every pairwise join succeeds.** This happens when
  three faces of the fan use one edge away from `v`, and an early join takes two of them
  off it. Example: `[0, 1, 2]`, `[0, 4, 6, 2, 1]`, `[3, 5, 6, 4, 0]`, `[0, 2, 1, 3]` with
  input vertex 0. Three of them use `{1, 2}`. The first join is between the first and the
  last, and the fan ends as `[1, 3, 5, 6, 2]`.
- **A double part of the way.** Each join looks for a double of its own union (§8, *A fan
  whose outline is already a face of the mesh*), and the double can be a face of the same
  fan. In `[1, 3, 0, 2, 4]`, `[2, 0, 1, 4]`, `[1, 0, 3]`, the union of the first and
  the last has the outline of the second. The union is dropped and the second face kept.
  Vertex 0 then has two edges and one face and is collapsed, which leaves `[1, 4, 2]`.
  The three faces together have no outline at all, so one call would be refused.
- **More than one fan at `v`.** One call over all of them is refused, unless the union's
  outline still comes out as one cycle.
- **Data and winding.** Each pairwise join reads the stored radial entry (§6.3, *Which face
  gives its data*). One call takes the
  data of the first face in its list, and winds the union as the first face in the list
  that has an edge on the outline. The two can differ where the faces are not wound
  alike, where the joins make two parts that meet, or where a spoke has had three or more
  faces.
- **Storage slots.** A union is allocated before the two faces are freed, first the one
  passed first and then the other
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Storage slots*). The
  first union takes the slot that was already free, or a new one at the end. Every later
  union takes the slot that the join before it freed last, which is the slot of that
  join's second face. The result of a fan of three or more faces therefore sits in the
  slot of a face of the mesh. One call puts it where the first union went. Example: in a
  mesh of three triangles `[0, 1, 2]`, `[0, 2, 3]`, `[0, 3, 4]`, in slots 0 to 2, the
  first union goes to slot 3 and frees slots 1 and 0. The second goes to slot 0. One call
  would leave the result in slot 3.

The single-vert helper is *also* pairwise, and it *also* scans from
`v.e` — and it still picks a different winner, because "pairwise from
the anchor" does not pin the schedule. The helper reserves two of the
spokes from the merge and joins the two resulting halves last, so its
final donor is not the first join's donor at all. See §6.7; do not
assume the two entry points agree.

### 6.6 The edge-collapse primitive and degenerate-face reaping

The edge-collapse used in phase 4 (`BM_vert_collapse_edge`, the
join-edge-kill-vert Euler operator — **JEKV**,
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.2) is a
**cross-operator primitive**. (Do not confuse the acronym with **JVKE**,
the general edge-collapse of §8.5: this phase's primitive is the degree-2
join, §8.2.) The same primitive — with the same
degenerate-reaping contract described here — is reused by
dissolve-edges and dissolve-faces (their `use_verts` post-pass, §12) and by
dissolve-limit whenever a 2-valence vert needs to be removed.
The reaping behaviour is therefore a property of the *primitive*, not a
quirk of dissolve-verts.

**The kill-degenerate / kill-duplicate reaping contract documented in
this section is shared by *both* of BMesh's vert-collapse primitives —
`BM_vert_collapse_edge` (phase 4 here) and `BM_vert_collapse_faces`
(see [`../BMESH_API.md`](../BMESH_API.md)).** Both expose the same pair
of reaping flags (`kill_degenerate_faces` / `kill_duplicate_faces`),
and both apply the two face kills described below when those flags are set.
Both also splice a duplicate edge, whatever the flags say.
`BM_vert_collapse_edge` is `BM_vert_collapse_faces` with `t = 1` and face joining
off, so it makes the same corner and vertex writes (*Corner and vertex data*
below). Only `BM_vert_collapse_faces` offers another `t` or the face-joining route.
This is why a caller that composes on `BM_vert_collapse_faces` — for
example the single-vert dissolve helper that the
[`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) operator builds on (its §5.1.1) —
gets the same "triangle corner reaps to nothing" result described here,
even though it never touches `BM_vert_collapse_edge`. When a guide
section or note points at §6.6 as "the reaping contract," read the
contract as belonging to the shared reaping flags, not to either named
primitive in particular.

#### What the primitive does

Given a 2-valence vert `v` whose two incident edges are `e_kill`
(connecting `v` to the neighbour `v_target`) and `e_old` (connecting `v`
to the neighbour `v_old`) — the naming of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8 — the
collapse:

1. Writes `v_target`'s values onto `v` and onto some of the corners at `v`
   (*Corner and vertex data* below), then re-points `e_old` so it spans
   `v_target – v_old` directly, removing `v` from the picture.
2. For **every** loop in `e_kill`'s radial cycle (i.e. on every face
   that had `v` as a corner), unhooks that face's corner loop at `v`
   and **decrements that face's side count by one**. A face that had
   `v` as one of its corners now has one fewer side.
3. Frees `e_kill` and (when `delete`) `v`.

The side-count decrement in step 2 is where a face can go degenerate.

#### Corner and vertex data

Both routes of the collapse, this one and the face-joining one below, begin with
the same two writes. They come before the test of `v`'s valence, before any join
and before any split, so they stay when one of those refuses or fails.

1. **Corners.** In each face on `e_kill` that runs from `v_target` to `v`, the
   corner at `v` takes the values of the same face's corner at `v_target`. In a
   face that runs from `v` to `v_target` nothing is written. The write is a blend
   with weight 1 on `v_target` and 0 on `v`, so it is a copy in every layer whose
   type interpolates. A layer whose type does not (strings and 8-bit integers,
   for example, [`../BMESH.md`](../BMESH.md) §10.1.4) keeps the value at `v`.
2. **The vertex.** `v` takes every layer of `v_target`, including those that do
   not interpolate.

*The plain route* then frees the loop that lies on `e_kill` in each face. In a
face that runs from `v_target` to `v` that is the corner at `v_target`, and the
corner at `v` moves to `v_target` in its place. In the other direction it is the
corner at `v`. A shortened face therefore ends with these values at `v_target`:

| The face runs | Layers that interpolate | Layers that do not |
|---|---|---|
| `v_target` to `v` | its corner at `v_target` | its corner at `v` |
| `v` to `v_target` | its corner at `v_target` | its corner at `v_target` |

Example: quads `[0, 1, 4, 2]`, `[0, 2, 5, 3]` and `[0, 3, 6, 1]` around vertex 0.
The dissolve of vertex 0 collapses it along `{0, 1}`. The third quad runs from 1
to 0. It ends as `[1, 3, 6]`, and its corner at 1 has the UV the quad had at 1 but
the string the quad had at 0.

*Which operators make the writes.* Every collapse of a 2-valence vertex in
dissolve-verts, dissolve-edges, dissolve-faces, dissolve-limit and the single-vert
helper makes them. With a plain collapse the vertex is deleted, so its own write
leaves nothing to see. The corner write does show, in the interpolating layers of a
face that runs from `v_target` to `v`. The ortho dissolve of `extrude_region` uses the
other edge collapse ([`EXTRUDE.md`](EXTRUDE.md) §7.4), which writes nothing. There
the same corner ends with all of its values from the corner at `v`.

*The face-joining route* frees no corner itself. Its first write shows wherever
`v` stays in the mesh:

- The join fails. The faces at `v` stay, and in each face that runs from
  `v_target` to `v` along `e_kill` the corner at `v` has `v_target`'s values.
- `v` has a spoke on the union's outline, as on a boundary fan. The union copies
  its corner at `v` from one of the input faces
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face
  join"), and that corner can be one just written. Example: the open fan
  `[0, 1, 5, 2]`, `[0, 2, 6, 3]`, `[0, 3, 7, 4]` ends as one face with vertex 0
  on it. The base spoke is `{0, 2}` and the first quad runs from 2 to 0, so the
  corner at 0 has the first quad's UV at 2, and its string at 0.

When the re-split fails, the union keeps the corners the join gave it. In all
these cases `v` itself holds `v_target`'s vertex layers. When the join removes
`v`, as on an interior fan with four or more spokes, nothing of either write is
left.

#### When a face goes degenerate

A face loses one side for each side it has on `e_kill`, and goes degenerate if fewer
than 3 are left. On a face that uses `e_kill` once, that happens exactly when it had
3 sides before the collapse: a **triangle-corner collapse**.
Removing `v` from a triangle's perimeter leaves a 2-gon (a face with two
sides), which is not a valid face: BMesh's face-validity invariant
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §5.1)
requires at least 3 sides. A face with 4+ sides that uses `e_kill` once drops
only to 3+ and survives.

A face that runs out to `v` and back along `e_kill` uses it twice and loses two sides, so
a quad `[v_target, v, v_target, w]` drops to 2 and is reaped. A face with every side on
`e_kill` loses them all and is reaped too. Reap each such face once, and leave it out of
the duplicate test below. BMesh does neither: it deletes a face with every side on
`e_kill` more than once, and tests the quad for a double after deleting it. On every mesh
tried with either face it crashed or never returned. A longer face that uses `e_kill`
twice stays, unless it has a double (*The duplicate-face kill* below).

A face can also run out to `v` and back along `e_old`. It loses no side there, but its
corner at `v` has to move to `v_target`
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.2, step 4). BMesh leaves
that corner at the dead vertex. Its mesh is valid at the end only if the
operator then removes the face as well. An implementation that moves the corner then
usually gets the same mesh: with faces `[4, 1, 5, 6, 5, 6]` and `[3, 4, 1, 4]`, dissolving
5 and 6 leaves the second face in both. The one exception found has `use_face_split` on,
and comes from a cut between two corners at one vertex (§4), not from the collapse.

```
   before collapse of v:                 after collapse of v:

       v_old                                 v_old
        /  \                                   |
   e_old    e_third                            | e_third   (the 2-gon's two
      /        \                               |            sides span the
     v ------ v_target        -->          v_target         same vert pair,
        e_kill                                              so it is reaped)

   triangle (v_target, v, v_old):        the 2-gon (v_target, v_old) bounded
   3 sides, v is one corner              by e_old and e_third is killed, and
                                         e_old and e_third are spliced into
                                         one surviving edge
```

#### The reaping contract

When the collapse primitive runs with its **kill-degenerate-faces**
behaviour enabled (the dissolve family always enables it), any face the
collapse pushed below 3 sides is **reaped** as part of the same
operation, before the primitive returns:

- The degenerate face itself is killed (its remaining loops are
  unhooked from their edges' radial cycles and freed, then the face
  record is freed).
- The collapse leaves the two surviving sides of the would-be 2-gon
  spanning the *same* vertex pair (`v_target – v_old`). One of them is
  the re-pointed `e_old`; the other is the triangle's third edge
  `e_third`, which already connected `v_target – v_old`. The collapse splices
  them into a single edge: `e_third`'s loops move onto `e_old`, and the empty
  `e_third` is killed. The splice does not depend on the kill flags. It
  happens before the face kills, and wherever an edge already joins
  `v_target` and `v_old`, whether or not a face went degenerate.

So the net result of collapsing a triangle corner is that the triangle
*vanishes entirely* — face, the collapsed vert, the collapsed edge, and
the redundant duplicate edge are all gone — leaving a single edge
between the two surviving neighbours.

**The duplicate-face kill.** With **kill-duplicate-faces** enabled (the
dissolve family always enables it too), the collapse then tests every face
that it shortened and that still has 3 or more sides. If the face has a double
by the test of [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.2, it is killed and
the double stays. The test runs after the splice, because until then the two
faces are on different edges between `v_target` and `v_old`. Faces are tested
one at a time, in the reverse of the order in which the radial walk from
`e_kill`'s entry meets them. If two shortened faces are each other's double,
the first one tested is killed and the other stays.

Test each shortened face once. BMesh tests a face once for every side it lost, so a face
that used `e_kill` twice and has a double is killed by the first test and read again by
the second, which can crash. A face can be its own double if it uses its first side twice.
It is killed like any other. `[0, 1, 2, 3, 2]` without vertex 1 is `[0, 2, 3, 2]`, whose
sides read the same forward from one side on `{0, 2}` and backward from the other, and
BMesh leaves no face. `[0, 1, 2, 3, 2, 1]` without 1 is shortened to its own double too,
but it uses `e_kill` twice, and BMesh crashes. Kill it once.

For example, a quad `v_target, v, v_old, w` lies next to a triangle
`v_target, v_old, w`, sharing the edges from `w`. Collapsing `v` shortens the
quad to a triangle and splices the triangle's third edge into the moved one. The
two triangles now have the same edges, so the shortened one is killed.

#### Flags of the edge that is left

The plain route changes no flag. The moved edge keeps its own, and an older edge
between `v_target` and `v_old` is deleted with its flags unread. Dissolve-verts,
dissolve-edges and dissolve-faces combine the flags of `v`'s two edges around each
collapse, in three steps:

1. **Before the collapse**, both edges of `v` get the same combined flags:

   | Flag | Neither edge has it | One has it | Both have it |
   |---|---|---|---|
   | Seam | clear | set | set |
   | Smooth | clear | set | set |
   | Selected | clear | set | set |
   | The general-purpose tags | clear | set | set |
   | Hidden | clear | clear | set |

   A sharp edge is one without the smooth flag, so the result is sharp only when
   both edges are sharp.
2. **The collapse** deletes `e_kill` and leaves `e_old` with the combined flags.
   The splice with an older edge comes after step 1, so the older edge's flags
   count for nothing: its seam is lost, and its hidden state does not carry over.
3. **After the collapse**, if the edge left is visible and either of its end
   vertices is hidden, it is deselected and hidden.

The flags of `v`, of the faces and of the corners play no part. Edge custom-data
layers are not combined: `e_old` keeps its own.

For example, let `e_kill` be a hidden, sharp seam and `e_old` a visible, smooth edge
with no seam. The edge left is a visible, smooth seam. The result is the same with
the two edges exchanged.

Collapses run one at a time, and each reads the flags the one before it left. When a
chain of edges is collapsed into one, a seam on any of them therefore reaches the
result.

*When the collapse refuses.* The primitive refuses a vertex whose two edges both run
to the same neighbour. Step 1 has already run, so both edges stay with the combined
flags. Step 3 is skipped.

*Selection counts.* Step 1 writes the selected flag without updating the mesh's count
of selected edges, and deleting an edge does not update it either. Only the deselection
in step 3 lowers it. The count can be wrong until the selection flush that ends the
outermost operator run, which counts the selected elements again. In vertex
select mode that flush also selects each visible edge whose two ends are selected and
deselects every other edge, which replaces the selected flag of step 1
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge rotate",
*Callers*).

*Which operators combine the flags.*

| Collapse | Flags of the edge left |
|---|---|
| Dissolve-verts phase 4 | combined |
| Dissolve-edges and dissolve-faces, `use_verts` pass | combined |
| Dissolve-limit, the angle-gated vertex pass and the `use_dissolve_boundaries` sweep | the moved edge's own |
| Unsubdivide, a vertex with two wire edges | the moved edge's own |
| The single-vert helper (§6.7), plain route only | the moved edge's own |

The last three also skip step 3, so they can leave a visible edge at a hidden vertex.
On the face-joining route no edge is moved: the helper's re-split makes a new one.

#### V/E/F deltas

Two cases, both for a single edge-collapse that finds no other edge between
`v_target` and `v_old` than the triangle's own:

| Collapse target | Face side count before | V | E | F |
|---|---|---|---|---|
| Corner of a face with 4+ sides | `n ≥ 4` | `−1` | `−1` | `0` |
| Corner of a triangle (3 sides) | `3` | `−1` | `−2` | `−1` |

The 4+-sided case is the "normal" collapse: the vert and one edge go,
the face merely loses a corner (`n → n−1`, still valid), no face is
reaped. This is the row already summarised in §7 for the edge-pair
class. The triangle-corner case loses an **extra** edge (the duplicate
spliced away) and an **extra** face (the reaped 2-gon). In the first row, an
edge that already joins `v_target` and `v_old` costs one more edge, and each
shortened face killed as a duplicate costs one more face.

Concretely, collapsing the lone interior corner of an isolated triangle
(`V=3, E=3, F=1`) yields `V=2, E=1, F=0`: a single edge between the two
surviving verts, no face. Without the reaping contract — i.e. if the
primitive merely decremented the side count and stopped — the 2-gon
would survive (`V=2, E=2, F=1`), which is an invalid mesh and a parity
divergence from BMesh.

#### Why this lives in the primitive

The multi-face dissolve cases never reach this branch on their own: a
manifold-interior fan merges via face-join (phase 3), which never leaves
a sub-triangle face. It is specifically the **edge-pair collapse on a
small face** — a triangle whose corner is being removed — that bottoms
out below 3 sides, and that is reachable from any dissolve mode that
collapses a 2-valence vert sitting on a triangle. Implementing the
reaping inside the collapse primitive (rather than as a dissolve-verts
post-check) is what keeps every caller correct without each one
re-deriving the cleanup.

#### The face-joining route — the collapse's *other* half

Everything above describes the **plain** route: kill `v`, fuse its two
edges, decrement the corner count of each face that had `v` as a corner,
reap anything that bottomed out. That is what `BM_vert_collapse_edge`
does, and it is all phase 4 ever needs.

The collapse-with-faces primitive (`BM_vert_collapse_faces`, see
[`../BMESH_API.md`](../BMESH_API.md) §5) exposes a **second, mutually
exclusive route**, selected by a `join_faces` bit. This is the route the
single-vert helper takes (§6.7), and it is not a variation on the plain
one — it is a different surgery that *does not perform the JEKV at all*:

> **The two routes are exclusive.** With `join_faces` **off**, the primitive
> runs the JEKV of [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
> §8.2 and nothing else. JEKV's precondition *is* that `v` is 2-valence, so on a
> `v` of any other valence the plain route **refuses outright**: it returns
> nothing and leaves the topology untouched. The writes of *Corner and vertex
> data* above are already made and stay. It also refuses when both edges at `v`
> join it to the same vertex. It has no other refusal. (The joining route's
> refusal below comes after the mesh has already been merged.) With `join_faces`
> **on**, the primitive runs an n-input face merge followed by a face split, and
> **never calls JEKV**. Whether `v` disappears on that route is therefore not
> the collapse's decision at all: it is a side effect of the merge.

**What the joining route does**, given the vert `v` and the edge `e_kill`
to collapse along:

1. Record two **split targets** — two of `v`'s neighbours — **before
   touching the mesh**:
   - the **base target** `v_target_base`: the far endpoint of `e_kill`;
   - the **successor target** `v_target_next`: the far endpoint of
     `e_kill`'s **disk successor** (the next edge round `v`'s disk, §3.1).

   Both are read off the *pre-merge* disk, because the merge in step 2
   destroys it. Note this is a purely topological choice — no geometry,
   no angles, no "widest corner" heuristic.
2. Merge **every** face still incident at `v` into one, with the merge's
   deleting mode on (`BM_faces_join`, §6.5). The list has one entry for each
   corner at `v`, so a face that visits `v` twice is in it twice. It starts with the
   face on the radial entry of the first edge, in disk order from `v`'s disk anchor,
   that has a face. With fewer than two entries, skip the merge and return nothing.
   A repeated face makes the merge fail if it has a boundary edge or is the only face
   in the list ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.6), and what the merge
   had found stays marked. It has a double of the merged face
   reported and leaves it alone ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.2),
   so step 3 works on the merged face, never on the double. If the merge fails,
   the route stops here. The merge swallows every
   edge that ends up *interior* to the union and, with it, any vertex the
   union orphans. `v` is orphaned — and so removed — **exactly when every
   one of its spokes was interior to the merged region**. If `v` still
   holds a spoke on the union's outline (a boundary spoke, say), `v`
   survives as an ordinary corner of the merged face.
3. Split the merged face between `v_target_base` and `v_target_next`,
   recreating an edge where `v`'s two spokes used to run, and **return
   that new edge**.

**What it returns, and when it refuses.** The route has three outcomes:

| Outcome | Returned | Mesh |
|---|---|---|
| The merge fails | nothing | the faces at `v`, its edges and `v` stay; the corner and vertex writes stay too |
| The merge succeeds, and the split refuses or a target is not on the merged face | nothing | merged, with no new edge |
| Both succeed | the new edge | merged and split again |

The merge fails, for example, when `v` has only two faces with the same edges: every
edge is then interior and the merged face would have no outline
([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.3 lists the failures). The rest of this
section is about a merge that succeeded.

Step 3 is an SFME
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3), whose
precondition is that the two target loops are distinct corners of the face
that are **not already adjacent** on its loop cycle. The targets are recorded as
vertices, so the primitive has to find a corner for each: the first one at that vertex
in the merged face's loop order, starting from the face's first corner. When those two
corners *are* neighbours, the split has no diagonal to draw and
**refuses** (§8.3 returns nothing and leaves the face untouched). The
primitive then has no edge to hand back, and returns nothing itself, although
the faces are already merged. A caller cannot tell this from a failed merge by the
return value.

After a successful merge, one test decides the return value. §6.7 uses it for the
helper's result:

> **Split-target adjacency test.** After a successful merge, the joining route
> returns an edge iff
> `v_target_base` and `v_target_next` are **not adjacent** on the merged
> face's loop cycle, each taken at its first corner there. A merged face that visits a
> target twice can have a perimeter edge between the two and still be split, because
> the edge is at the other corner. Both targets are read off `v`'s pre-merge disk from the
> **caller-supplied `e_kill`** — the far endpoint of `e_kill`, and the far
> endpoint of `e_kill`'s disk successor; adjacency is then a question about
> the *post-merge* face. Nothing about build order or "which face came
> first" enters the test.
>
> `e_kill` is the *caller's* choice of collapse edge, not a property of the
> primitive: this is a cross-operator primitive, and other callers pass
> other edges ([`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) §5.1.1 composes on it).
> The single-vert helper happens to pass the **disk anchor** `v.e` as
> `e_kill`, which is the only reason §6.7 can restate the same test in
> terms of `base`.

The interior-fan case is the tidy one, and it explains the route's name.
There `v`'s spokes are *all* interior, so step 2 orphans `v` and deletes
it, and step 3's split immediately re-parts the merged face along a
recreated edge — the "join then re-split" phrasing §6.7 uses. The
boundary case is where the two halves of the route come apart, because a
boundary spoke is never interior to anything: see §6.7's `R` rule.

### 6.7 The single-vert helper's schedule — a different customdata donor

The single-vert helper (`BM_vert_dissolve`, [`../BMESH_API.md`](../BMESH_API.md)
§5) reaches the same *topology* as the set-input form on a manifold fan
— one merged n-gon, the vert gone — but it gets there by a different
schedule of joins, and by the entry-reseat rule (§6.3) a different
schedule means a different customdata donor. This section derives the
helper's schedule so an implementation can reproduce its donor exactly.
Anything that dissolves a vertex *through the helper* inherits this rule
rather than §6.3's — most importantly the per-vert coarsening step of
[`UNSUBDIVIDE.md`](UNSUBDIVIDE.md).

**Which fans take this path.** `BM_vert_dissolve` is only the outer
dispatch: it settles the isolated / wire / edge-pair shapes itself and
hands **every fan** — interior *and* boundary — to `BM_disk_dissolve`,
whose sole precondition is the manifold-vert predicate, and that
predicate *admits boundary spokes* (§3, [`../BMESH_API.md`](../BMESH_API.md)
§5–§6). So a boundary fan is *routed* here; it is **not** true that it
therefore behaves like an interior one. The derivation below is stated for
the **interior** fan; the boundary case has its own rule, derived in
"Boundary fans" at the end of this section, and on most boundary fans the
helper **does not remove the vertex at all**. Read that subsection before
relying on this schedule for any vert that touches the mesh's outline;
[`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) coarsens boundary ("tee") verts through
this very helper.

**Order of the tests.** The helper takes the first case that applies:

1. `v` has no edge or one. It is deleted with the edge and any face on it. Returns true.
2. `v` is not a fan. If it has two edges and its disk anchor is wire, collapse along the
   anchor (*Two edges, one of them wire* below). Otherwise change nothing and return false.
3. `v` has two edges and one corner. Collapse along the anchor.
4. Some spoke shares no face with the anchor. The first in disk order is the keep spoke, and
   the halves schedule below runs.
5. There is no keep spoke. With two or three edges, take *Low-valence special cases* at the
   end of this section. With four or more, change nothing and return true.

In cases 2 and 3, and in the three-edge branch of case 5, the collapse along the anchor returns
true. The collapse is refused, and the helper returns false, in two cases: both edges at `v`
run to the same vertex (§6.6), or, in the three-edge branch, `v` does not have exactly two edges
after the join (*Marked spokes*). Case 2 also covers two wire edges.

`v` is a fan if each of its edges has one or two sides, at most two have one, and a walk from
corner to corner across the two-sided edges reaches every corner at `v`. Count sides and
corners, not faces. An edge with both sides on one face is crossed like any other, and a face
that visits `v` twice has two corners to reach. Such a face is no reason to refuse in advance:
the schedule runs until a join is refused, and the joins made by then stay.

**Two edges and at most one face.** A vertex between two wire edges, or with no wire
edge, two edges and a single corner on a single face, takes the plain collapse of §6.6
along its disk anchor, with both kill flags set. The corner and vertex writes are made first. The anchor is deleted and
the other edge moves, keeping its data. An older edge between the two outer vertices
is spliced into the moved one and deleted, whether it is a wire edge or has faces.
Example: dissolving vertex 0 of a lone triangle `[0, 1, 2]`, anchored on `{2, 0}`,
leaves one wire edge from 1 to 2 with the data of `{0, 1}`.

If the vertex has two edges, neither of them wire, and one face that visits it more than
once, the helper returns false and leaves every element in place. Count corners here, not faces.
`[0, 1, 2, 1, 2, 3]` at 1 is one case, where the face runs out and back along an edge, and
`[0, 1, 2, 3, 2, 1]` is another, where it passes through 1 twice. In the first the manifold
test refuses, and no value changes. The same goes for `[0, 1, 0, 2, 1, 2]` at 1, where the
face runs back along each edge once. The second passes that test and is refused later, so
the corner and vertex writes of §6.6 have been made and stay. That refusal comes from a merge
whose list has the face twice, so it leaves marks as well: dissolving 3 on
`[1, 3, 2, 4, 1, 3, 2, 5]` marks vertex 3, and a later join of that face with `[4, 2, 0]`
leaves 3 and its two edges in place. The dissolve operators do not
have this test, and collapse such a vertex (§6.6).

*Two edges, one of them wire.* The other edge then has a face that runs out to the vertex
and back along it, as `[1, 2, 3, 2]` does at 1 beside a wire edge `{1, 4}`. The disk anchor
decides:

- If the anchor is the face's edge, the helper returns false and changes nothing.
- If the anchor is the wire edge, the helper collapses the vertex along it and returns true.
  The face has no side on that edge, so BMesh leaves its corner at the dead vertex and the
  mesh is broken. Move the corner to the far end (§6.6): the face becomes `[4, 2, 3, 2]`.

**The pairwise step.** Every join the helper makes across an edge is the same step, before the
collapse and after it:

1. Take two loops: the edge's radial entry, and the loop after it in the radial cycle. On an
   edge with one side these are the same loop.
2. If both start at the same vertex, reverse the second loop's face
   ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.5).
3. If the two loops are on one face, the join is refused. Otherwise join the first loop's face
   with the second's, in that order, in the deleting mode, and leave a double alone
   (§6.6). Other faces on the edge do not matter to the step.

The face reversed in step 2 can also run out along an edge and back. BMesh can then leave a
broken mesh, never return or crash. Reverse the face as
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.6 describes and go on to step 3.
The join decides the answer as usual. `[1, 2, 0, 3, 2]` and `[3, 4, 0]` at 3 are joined to
`[2, 4, 0]`, and the helper returns true, where BMesh never returns.

If the join is refused, the helper returns false at once. The reversal stays, and so do the
marks on the edges and vertices that the join would have deleted
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Marks left by a join*). A
join refused on one face leaves marks too. Dissolve 2 on `[2, 3, 0, 2, 1, 0]` and `[0, 1, 4]`,
which is refused, and then 1. The second call joins the two faces to `[2, 4, 0, 3]` and leaves
`{0, 2}` as a wire edge. Without the first call it deletes `{0, 2}`.

**What the step does where a face visits the vertex twice.**

- *Both sides of the edge are on one face.* `[2, 3, 0, 2, 1, 0]` at 2, with the anchor
  `{0, 2}`, ends as `[2, 0, 1, 2, 0, 3]`. If the two sides run opposite ways, nothing changes.
- *A spoke of the halves schedule.* The scan of step 1 takes any spoke with exactly two sides,
  so it can come to one with both on one face. `[2, 4, 0, 1, 4, 0]` and `[0, 1, 3]` at 0 end
  with the first face reversed. Joins made before that stay: with `[0, 2, 1]`, `[0, 2, 3]` and
  `[3, 0, 4, 5, 0, 4]` at 0, the first two faces are joined to `[2, 3, 0, 1]` across `{0, 2}`,
  and the third is then reversed at `{0, 4}`.
- *The anchor has one side.* With three edges and no keep spoke, the step runs across the
  anchor without a test for a second side. The face is always reversed, and the join refused.
  `[2, 0, 3, 1, 0, 3]` at 3 ends as `[2, 3, 0, 1, 3, 0]`.

In all of these the join comes before the collapse, so no corner or vertex value has been
written.

**A join can delete a reserved spoke, or `v`.** A join deletes every edge that only its two faces use
([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.3). That can include a second spoke, for example
one that a face runs out along and back. It also deletes a vertex buried between the two. The
scan reads the disk again after each join and
goes on with what is left:

- *A spoke other than the base spoke* does not change the rest of the schedule. `[1, 0, 4]` and `[0, 2, 4, 0, 3]` at 0
  have the base spoke `{0, 1}` and the keep spoke `{0, 3}`. The join across `{0, 4}` deletes
  `{0, 3}` and vertex 3 too. Vertex 0 is left with two edges, and the collapse gives
  `[1, 2, 4]`. The helper returns true.
- *The base spoke* does not stop the scan either. `[1, 5, 3, 1, 4]`, `[5, 2, 1]` and
  `[1, 0, 2, 3]` at 1, with the base spoke `{1, 4}`, are joined across `{1, 5}`, which also
  deletes the base spoke. The next join, across `{1, 3}`, is refused, and the helper returns
  false with `[1, 0, 2, 3]` and `[5, 2, 1, 3]`. If no join is refused, BMesh goes on to
  collapse the deleted edge, and crashes, never returns or leaves a broken mesh. Return false
  there and keep the joins.
- *`v` itself* is deleted if both sides of each of its edges are on the two joined faces.
  This can happen in the scan and in the three-edge join of *Low-valence special cases*. BMesh
  goes on with the dead vertex and never leaves a valid mesh. After each join before the
  collapse, test whether `v` is alive. If it is not, stop, return false and keep the joins.
  `[0, 1, 2]` and `[0, 3, 2, 1, 3, 1]` at 1 have three edges at 1 and end as `[0, 3, 2]`.
  `[1, 4, 0, 1, 3, 0]` and `[2, 1, 4, 3, 1]` at 1 have four, and end in the scan as
  `[4, 3, 0]`. Do not make this test after the last join. If `v` is still there, that join does
  not delete it, and the join's own result is the answer.

**Marked spokes.** A deleting join leaves a marked edge or vertex in the mesh
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Marks left by a join*). The
marks can come from an earlier direct call of the helper or of the face join, or from an
earlier dissolve in the same operator run. They change the result in the three places below.

- *The join across a scanned spoke deletes nothing,* because the spoke is marked, or a buried
  vertex at either end of it is. Both faces stay, and
  the union is added beside them. The spoke still has two sides, but every spoke on the
  union's outline has gained one. The scan restarts as usual. If a spoke with one side is now
  up to two and comes earlier in the disk, it is taken next. If the scan picks the same spoke
  twice running, with no other join between, stop before the second join: return false and keep
  the joins. BMesh never returns there, because each
  further join adds another copy of the union and no spoke can drop back to two sides.
  Example: `[3, 8, 4, 0]`, `[0, 4, 9, 5]`, `[1, 6, 2, 0]`, `[0, 2, 7, 3]` and `[10, 11, 12]`.
  A direct join of the last three is refused and marks `{0, 2}`. At 0 the base spoke is
  `{0, 3}` and the keep spoke `{0, 5}`. The scan joins across `{0, 4}` and then `{0, 2}`,
  which adds `[2, 7, 3, 0, 1, 6]`. Spoke `{0, 1}` now has two sides and comes before `{0, 2}`.
  The join across it deletes vertices 1 and 6 and both its faces, and leaves `[2, 7, 3, 0]`.
  The next join, across `{0, 2}`, is refused, because the two faces there have the same edges.
  The helper returns false with `[2, 7, 3, 0]`, `[0, 3, 7, 2]`, `[10, 11, 12]` and
  `[4, 9, 5, 0, 3, 8]`.
- *The base spoke is marked, and a join leaves it wire.* The collapse takes the face-joining
  route of §6.6, which it leaves only for a base with exactly one side. The two targets are
  still the far ends of `base` and of its disk successor. The donor of the merge is the face
  on the radial entry of the first spoke, in disk order from `base`, that has a face.
  Example: `[2, 6, 3, 0, 2, 7, 1, 0]`, `[0, 3, 8, 4]` and `[0, 4, 9, 5]`. Dissolving 2 is
  refused with both sides of `{0, 2}` on the first face, and marks that edge. At 0 it is the
  base spoke, with the keep spoke `{0, 4}`. The join across `{0, 3}` leaves `{0, 2}` wire. The
  collapse merges the two faces that are left, splits the result between 2 and 1 and joins it
  again. The helper returns true with `[1, 7, 2, 6, 3, 8, 4, 9, 5, 0]`, and vertex 0 stays on it.

  If the merge has fewer than two corners at `v` to work on, for example because the wire
  base is the only spoke left, no join is tried. The collapse returns nothing after its vertex
  write, and the helper returns false.
- *The three-edge branch joins across a marked anchor,* or one with a marked buried vertex at
  either end. The anchor stays, so `v` still has three edges. The collapse makes its corner and
  vertex writes and is then refused. The helper returns false, and the join stays. Example:
`[0, 1, 5, 2]`, `[0, 2, 6, 3]`, `[0, 3, 7, 1]` and `[8, 9, 10]`, where a direct join of the
  first, second and fourth is refused and marks `{0, 2}`. Dissolving 0 then leaves the four
  faces and adds `[2, 6, 3, 0, 1, 5]`. A marked `v` that the join would bury stays in the same
  way.

**Four or more edges that all share a face with the anchor.** This is case 5 above. A face has
to visit the vertex more than once for it. `[0, 1, 2]` and `[0, 2, 3, 0, 4]` at 0, with the
anchor `{0, 2}`, is the smallest. No join is tried, so nothing is reversed even if one face has
both sides of a spoke.

**Mixed winding is accepted.** The helper does not test how the faces wind. A fan with
one face wound against the others dissolves as a consistent one does, with the same
return value and the same number of faces. A join across a spoke that both faces run
the same way reverses the second face (*A union that winds against its neighbour*
below). The merged face therefore winds as its donor did.

The fan path (`BM_disk_dissolve`) works with **two reserved spokes**:

- **The base spoke** is the vert's disk anchor, `v.e` — the same edge
  §6.3's sweep starts from, but here it is *excluded* from the merge
  and used at the very end as the edge the vert is collapsed along.
- **The keep spoke** is found by walking the disk forward from the
  anchor and taking the **first edge that shares no face with the
  anchor edge**. On an interior fan the spokes that share a face with
  `v.e` are exactly its two fan-neighbours (on a boundary fan whose
  anchor is a boundary spoke, its *one* fan-neighbour), so the keep
  spoke is the first non-neighbour of the base spoke **in disk order** —
  and disk order is attachment order (§3.1), *not* the geometric ring
  order, so derive it before you trust it. Keep, too, is excluded from
  the merge.

Because base and keep are two distinct, non-fan-adjacent spokes, they
**cut the fan's ring of faces into two contiguous arcs** — call them the
*halves*. Every other spoke lies strictly inside one half.

```
              keep
               |
        \      |      /
         \  f  |  f  /            base and keep (both drawn with `|`)
          \    |    /             are the two RESERVED spokes: they are
     f     \   |   /     f        never joined across. They cut the face
            \  |  /               ring into two contiguous arcs — the
   ----------- v -----------      halves. Every OTHER spoke — `\`, `/` AND
            /  |  \               the two horizontal `-` — lies strictly
     f     /   |   \     f        inside one half and is joined, so each
          /    |    \             half merges down to a single face. The
         /  f  |  f  \            halves meet only at the FINAL join, across
        /      |      \           the edge surviving v's collapse along base.
               |
              base

   half A = the arc of faces swept clockwise from base to keep
            (it wraps through BOTH the upper-right and lower-right
             sectors — a half is an ARC, not a hemisphere-above-the-line)
   half B = the arc swept the other way, base to keep, through the left
```

Read the two halves off the *ring*, not off the picture's top/bottom
split: each half runs from base **around** to keep, so it occupies the
faces on one side of the base–keep cut in **disk order**, which sweeps
past the horizontal, not just above it. Counting a half's faces off the
diagram's upper arc alone under-counts it — and the whole point of the
section is which half finishes last, which is a face-count-sensitive
question.

The schedule is then:

1. **Merge each half.** Repeatedly: scan the disk forward from the
   anchor, take the **first** spoke that is neither base nor keep and
   has exactly two sides, run the pairwise step across it, and **restart
   the scan from the anchor**. Stop when no spoke qualifies. Each join
   deletes the spoke it fired on, unless an earlier join left a mark
   there (*Marked spokes* below). Without marks each half is now a
   single face, and an interior fan has exactly two faces at `v`.

   The delete is not a contradiction of §6.3, where each join **leaves**
   its spoke standing as a wire edge: the two paths pass the join's
   `delete` parameter differently. This **single-vert helper** passes
   `delete = true` (the cascade removes the spoke as it goes, and the
   helper has no GC pass of its own to reap it later); the **set-input
   BMOP** of §6.3 passes `delete = false` and reaps the wire spokes in
   its §6.4 sweep. Both end with the spoke gone; only the *agent* of its
   removal differs. See [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.6
   for the axis, and §4.1.6's "could a deleting join leave a survivor
   here?" for why the helper's deleting mode is safe on a radial-2 spoke.
2. **Collapse the vert along the base spoke.** This is *not* a bare
   join-edge-kill-vert. The helper uses the **collapse-with-faces** form
   of the primitive (§6.6), and that form has two mutually exclusive
   routes, selected by whether the base spoke is a **boundary** edge:
   - **Base is interior** (which is *every* spoke of a fully-interior
     fan): the **face-joining route** of §6.6. A base that a mark has left
     wire, or that has more than two sides, takes it too (*Marked spokes*
     below). Merge every face still
     incident at `v` into one, then re-split the result between the far
     endpoints of `base` and of `base`'s disk successor. No JEKV runs on
     this route; `v` goes away only if the merge orphans it.
   - **Base is a boundary edge** (only possible on a boundary fan): no
     faces are merged; the primitive takes the plain join-edge-kill-vert
     route (§6.6, JEKV —
     [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.2),
     whose precondition is a 2-valence `v`.

   **On a fully-interior fan the outcome is the same either way**: step 1
   leaves `v` 2-valence, holding only base and keep, so the merge orphans
   it and it dies — `v` is gone, and base and keep have become the one
   recreated edge. **On a boundary fan neither of those is safe to assume.**
   The routes are genuinely different surgeries with different
   preconditions and different failure modes, and assuming the interior
   fan's "either way `v` is gone" is exactly what makes a boundary
   derivation go wrong: the plain route can **refuse** (leaving `v`
   3-valence in a half-merged mesh) and the joining route can **complete
   without removing `v` at all**. See "Boundary fans" below.
3. **Join the two halves across that surviving edge**, if that edge
   still has two or more sides. This is the pairwise step above, whatever the number
   of sides. On the interior-base route this re-merges the pair
   step 2's split just parted. This is the final join, and it is the one
   that decides the merged face's per-face customdata.

**The donor is the same either way, and here is why.** The n-input join of
step 2's interior-base route does *not* consult a radial entry (§6.3,
bound 2) — its donor is the **first face of the vert's face iteration**,
which is seeded from the vert's disk anchor and therefore reads as *the
radial entry of the base spoke*. Both half-faces sit on the base spoke, so
that entry is the **most recently created** of the two halves — i.e. **the
last-completed half**. Step 3's pairwise join, applied to the split's two
fragments, reads the same block. So "the donor is the last-completed half"
is true on the interior fan under **either** reading, and it is true for a
reason — not by coincidence: the two halves meet on the base spoke, and
every route through the collapse reads *that* spoke's entry. This is what
makes a literal implementation of the halves schedule reproduce BMesh's
topology *and* its donor on `grid_3x3` (face 3), `disk_fan(5)` and
`disk_fan(6)` (face 4).

Apply the entry-reseat rule (§6.3) to the collapse and the donor falls out:

> **Helper donor rule (interior fans).** Both half-faces are incident to
> the base spoke — each half is bounded by *both* reserved spokes — so
> the entry face the collapse reads there is whichever half-face was
> **created last**. The merged n-gon therefore inherits the per-face
> customdata of the **half that finished merging last** — and *within* a
> half, the same rule chains that half's donor forward from its own first
> join (a half is merged by the same running-survivor chain as §6.3, so a
> half carries **its own first join's** donor). The set-input form's
> answer, by contrast, is fixed by the *first* join of the whole fan
> (§6.3).
>
> **Scope: this is stated for a fully-interior manifold fan.** A boundary
> fan has its own rule — and on most boundary fans the vertex is **not
> removed at all**. See the next subsection.

**A union that winds against its neighbour.** Each pairwise join above is the
pairwise form of the composed join, which reverses the second face when the two
faces wind against each other ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§9, "Face join"). This can happen on a fan that starts consistently wound. When
two faces share a second edge that they run in the same direction, their union
runs part of the outline backwards, so at one spoke of `v` it now winds against
the next face. The join across that spoke reverses the next face and goes on.
Example: a fan of six hexagons on the spokes `{0, 1}` to `{0, 6}`, in which the
faces on `{0, 5}` also share such an edge. The joins run across the spokes to 1,
3, 5 and 6. The one across `{0, 5}` succeeds and deletes the second edge too, and
the one across `{0, 6}` finds two faces wound against each other. The dissolve
returns true and leaves one face.

**When a join fails.** Every join above is the composed face join. It fails when
the union's boundary is not one simple cycle, for example when the two faces of a
spoke also share a vertex away from it
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Failed join*).
The helper then returns false at once. The joins it has already made stay, and
`v` stays if step 2 has not removed it. When the two faces share a second edge
and the boundary is still one cycle, the join succeeds and deletes that edge as
well, unless a third face uses it. When they share the edge that follows the
spoke, the vertex between the two edges is deleted too, unless it has another
edge or a third face.

#### Boundary fans — the `R` rule

**A boundary fan's spokes do not form a ring.** With `k` faces there are
`k + 1` spokes, the two outermost of which are boundary (radial-1), and
the face "ring" is an **open chain**. Reserving two spokes on an open
chain does *not* cut it into two arcs the way it cuts a closed ring — so
the halves model of the interior derivation does not carry over, and the
outcome has to be derived from *where the reserved spokes land*.

```
   the open chain (k = 4 faces, k + 1 = 5 spokes at v):

      s0        s1        s2        s3        s4
       \        |         |         |        /
        \  f0   |   f1    |   f2    |   f3  /
         \      |         |         |      /
          -----------[ v ]-----------
     ^^^^                            ^^^^
   BOUNDARY                              BOUNDARY
   (radial-1)   <- the k−1 interior ->   (radial-1)
                    spokes are radial-2

   NOTE the horizontal rule is SCAFFOLDING, not edges: all five spokes
   s0 … s4 meet at the SINGLE vertex v, drawn `[ v ]` above; the dashes
   only spread the drawing out so the faces are legible. (In the
   interior-fan diagram earlier in this section the horizontal dashes
   ARE two spokes — do not carry that reading across.)

   The scan of step 1 can only join a RADIAL-2 spoke, so s0 and s4 are
   untouchable: they are still at v when the collapse runs, unless they
   were RESERVED. Hence R = |{base, keep} ∩ {s0, s4}| decides everything.

   Where base/keep land, in the three build orders traced below:

     open_disk_fan(k)                base = s1 (interior)   R = 0  (k ≥ 4)
       f0 listed [0,1,2]             keep = s3 (interior)
       → anchor is f0's closing                            (at k = 3, s3 IS
         edge, the INTERIOR spoke                           the far boundary
         it shares with f1                                  spoke → R = 1)

     open_disk_fan_boundary_anchor   base = s0 (BOUNDARY)   R = 1
       f0 listed [1,2,0]             keep = s2 (interior)     base boundary
       → anchor is f0's closing
         edge, now the OUTERMOST
         spoke (§3.1's last row)

     open_disk_fan_end_faces_first   base = s0 (BOUNDARY)   R = 2
       both END faces built first    keep = s4 (BOUNDARY)
       → the far boundary spoke is
         attached 3rd, so the keep
         search reaches it first
```

The keep search skips exactly the spokes that share a face with `base`
(`s1` when `base = s0`; `s0` and `s2` when `base = s1`), so a build order
that gets the *far* boundary spoke attached early enough is all it takes to
reserve it — which is why `R = 2` is not a small-fan privilege.

**The structural fact that governs everything here.** A boundary spoke is
radial-1: it has no loop pair, so the merge scan (step 1) **never joins
it**. It is therefore still incident at `v` when the collapse runs —
*unless it was one of the two reserved spokes*. And the collapse is only
ever handed a 2-valence vert by construction on an interior fan; on a
boundary fan it may be handed a 3- or 4-valence one, and what it does then
is what the whole rule turns on.

So the governing quantity is **not `k`**. It is:

> **`R` = how many of the two reserved spokes (`base`, `keep`) are
> boundary spokes.** `R ∈ {0, 1, 2}`.

Everything below is indexed by `R` (and, when `R = 1`, by *which* of the
two reserved spokes is the boundary one). `k` enters only as a face count.

##### Step 1 leaves a fan of `3 − R` faces

The scan joins exactly the interior spokes that are neither `base` nor
`keep`. A `k`-face boundary fan has `k − 1` interior spokes, of which
`2 − R` are reserved, so `k − 3 + R` get joined and each join costs one
face:

| `R` | spokes surviving at `v` after the scan | faces surviving at `v` | is `v` 2-valence? |
|---|---|---|---|
| 2 | `base`, `keep` (both boundary) | **1** | **yes** |
| 1 | `base`, `keep`, one unreserved boundary spoke | **2** | no (3-valence) |
| 0 | `base`, `keep`, both boundary spokes | **3** | no (4-valence) |

The arithmetic holds wherever the row is reachable, and it is the whole of
step 1's contribution. **Which rows are reachable depends on `k`** — not
because `k` drives the outcome, but because a small fan hasn't enough
spokes to place `base` and `keep` in every configuration:

| `R` | reachable from | why |
|---|---|---|
| 2 | `k ≥ 2` | Any `k`, given a build order that attaches the far boundary spoke before the keep search walks past it. **Not** a small-fan privilege — it is only the *usual* build orders that miss it at `k ≥ 3` (below). |
| 1 | `k ≥ 3` | At `k = 2` there is exactly one interior spoke, and it shares a face with *both* boundary spokes: anchoring on it leaves the keep search empty (the no-keep branch), and anchoring on a boundary spoke forces `keep` onto the *other* boundary spoke (`R = 2`). Neither yields `R = 1`. |
| 0 | `k ≥ 4` | `R = 0` needs **two interior spokes that share no face**. A `k = 3` fan has only two interior spokes and they are fan-neighbours (they flank the middle face), so the keep search cannot take the second one. |

##### Step 2 branches on whether `base` is a boundary edge

The collapse (§6.6) is entered with `base` as the edge to collapse along,
and the helper asks it to join faces **unless `base` has exactly one side**.
Without marks that means when `base` is interior.
That single bit picks between two entirely different surgeries — and each
has a different reaction to a `v` that is not 2-valence:

- **`base` boundary** → the plain **join-edge-kill-vert** route
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.2). That
  Euler operator's precondition *is* 2-valence, and it **refuses** (does
  nothing, reports failure) on anything else.
  - `R = 2` → `v` is 2-valence → it fires. `v` dies, `base` and `keep`
    fuse into one edge, the single surviving face loses a corner. If no
    edge joined their far endpoints before, the surviving edge carries one
    face and step 3's join does not fire. Otherwise the two edges are
    spliced, the shortened face is killed if it now duplicates another
    (§6.6), and step 3 joins across the edge if it still has two or more sides.
    `v` is gone either way. **Returns true**, unless that last join fails.

    Which two faces the last join takes follows from the splice, which puts the older
    edge's loops on the moved one in radial order
    ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7). The loop moved last is
    the entry, and the shortened face comes after it. So the join takes the face moved
    last and then the shortened face. If the shortened face has been killed, the second is
    the first of the moved faces that is left.

    With three or more sides on the edge, the join does not delete it. If the two faces share
    nothing else, a join that succeeds adds a face and keeps both of its inputs
    ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.6). Faces `[1, 2, 0]`, `[0, 2, 3]`,
    `[1, 3, 4]` and `[3, 1, 5]` at 0 end as `[2, 3, 1]`, the last two as they were, and a
    new face `[3, 4, 1, 2]`. The helper returns true. Three variants:

    - *Reversed first.* With `[3, 1, 4]` and `[1, 3, 5]` as the outer faces, the shortened
      face ends as `[2, 1, 3]` and the new face is `[1, 4, 3, 2]`.
    - *Refused.* With `[3, 1, 5, 2, 6]` and `[1, 3, 4]`, vertex 2 would be on the outline
      twice. The shortened face ends as `[2, 1, 3]`, no face is added, and the helper returns
      false, although `v` is gone.
    - *Shortened face killed.* With `[1, 2, 3]`, `[1, 3, 4]` and `[3, 1, 5]`, the shortened
      face doubles the first and dies. The join takes the other two and adds
      `[3, 4, 1, 5]`.

    Two sides can also be left on one face. `[1, 5, 2]`, `[1, 3, 1, 0]` and `[3, 2, 5, 1]` at
    2 end with the second face alone, on both sides of `{1, 3}`. The join is refused, and the
    helper returns false.
  - `R = 1` with `base` the boundary one → `v` is 3-valence → it refuses.
    **Returns false, having already merged the fan down to two faces** and
    written `v_target`'s values (§6.6, *Corner and vertex data*).
- **`base` interior** (`R = 0`, or `R = 1` with `keep` the boundary one) →
  the **face-joining** route (§6.6): merge *every* face still incident at
  `v` into one, then re-split. The merge has **no valence precondition** and
  does not care that boundary spokes are still standing. It swallows the
  whole fan — and because `v` still carries its (unjoined) boundary spokes,
  those spokes are on the union's **outline**, not interior to it, so the
  merge does not orphan `v` and cannot delete it (§6.6, step 2). `v` stays
  on the merged face's perimeter as an ordinary **2-valence corner**. So:

  > **Whenever `base` is interior, the entire `k`-face fan becomes a single
  > merged face and `v` survives.** The mesh is *always* mutated, and the
  > vertex is *never* removed. Nothing that happens afterwards changes
  > either fact.

  **The merged face's corner count.** It is the union of the whole fan, so
  it is *not* a function of `k` alone. Gluing the `k` faces along the
  `k − 1` interior spokes costs two corners per glue, giving

  > **`corners = Σᵢ nᵢ − 2(k − 1)`**, where `nᵢ` is the corner count of the
  > `i`-th fan face.

  On an **all-triangle** fan (`nᵢ = 3`) that degenerates to `3k − 2k + 2 =
  **k + 2**` — the figure the triangle-fan traces below measure. It is a
  special case, **not** the general rule: an all-quad fan (`nᵢ = 4`) merges
  to `4k − 2k + 2 = 2k + 2` corners, so `open_quad_fan(3)` leaves an
  **octagon**, not a pentagon. Apply the formula, not the shorthand. (This
  is the count **at the merge stage**, with `v` still a corner. §4.2 gives
  the same merge-stage figure and the same `Σᵢ nᵢ − 2k` versus
  `Σᵢ nᵢ − 2(k−1)` *interior*-versus-*boundary* distinction — but it then
  carries the boundary case one step further, through the collapse that
  retires `v`, to the *post-operator* `Σᵢ nᵢ − 2k + 1`. Same arithmetic,
  one stage apart.)

##### Step 2's re-split decides only the RETURN VALUE

After the face-joining merge, the collapse tries to recreate an edge where
`v` used to be by splitting the merged face between two of its corners. The
target-selection and refusal rules both belong to the primitive and are
documented with it — **§6.6, "The face-joining route"**; recapped here
because they are what the return value turns on. The two corners are **not**
chosen geometrically. They are:

> **the far endpoints of `base` and of `base`'s disk successor** (the spoke
> immediately after the anchor in disk order, §3.1), both read off the disk
> **before** the merge runs.

The split is an SFME
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3), which
requires its two target corners to be **non-adjacent** on the face's loop cycle
and returns `None` when they are. That gives the return value in its
**primitive, always-implementable** form:

> **Return rule.** The helper returns `true` iff `v_target_base` and
> `v_target_next` — the far endpoints of `base` and of `base`'s disk successor,
> read off `v`'s disk *before* the merge (§6.6) — are **not adjacent** on the
> merged face's loop cycle. Otherwise the SFME refuses and the helper returns
> `false`.
>
> Compute it exactly that way. Both targets are two field reads and a disk step;
> adjacency is one walk of the merged face. Nothing else is needed, and nothing
> else is *reliable* — see the pristine-mesh caveat below.

| The two split targets on the merged face | split (SFME §8.3) | helper returns |
|---|---|---|
| **adjacent** — their first corners (§6.6) are neighbours | refuses (non-adjacency precondition fails) | **false** |
| **not adjacent** | fires, drawing a diagonal | **true** — and then step 3 immediately joins the two fragments back together |

**The fixture-side reading (convenience only, and only on a pristine mesh).**
On a mesh no removal has touched, the anchor and its disk successor are `v`'s
two spokes in the **first face that ever attached edges to `v`** (§3.1's build
contract: whichever two of that face's perimeter edges meet at `v`, in whichever
order §3.1's three-case table assigns them — their *order* is irrelevant here,
the split takes both). Under that reading the table collapses to a rule of
thumb: if `v`'s first face was a **triangle**, its third edge still joins the
two targets on the fan's outline, so they are adjacent and the helper returns
**false**; if it was an **n-gon** (`n ≥ 4`), the face's other verts separate
them on the outline, so the split fires and the helper returns **true**.

That shorthand is how the traces below and the fixtures pick their expected
values, and it is exactly why it must not be ported literally. It assumes (a)
the anchor is still the first edge ever attached at `v`, and (b) that first face
attached **both** of `v`'s spokes. §3.1 warns that killing an edge re-seats the
disk anchor **forward**, and this operator kills edges as it runs — so on a mesh
the operator has already been mutating, "`v`'s first-built face" is not
recoverable and may not be what the anchor names any more. Implement the
adjacency test; use the first-face reading only to reason about a freshly built
fixture.

Both rows reach **the same end state** (they are different fixtures, not the
same mesh): one merged face of `Σᵢ nᵢ − 2(k−1)` corners, `v` surviving on it
as a 2-valence corner. The split-then-rejoin of the second row is a round
trip. It is also **donor-neutral**: a face split copies the source face's
per-face block into the fragment it creates, so both fragments carry the
merged face's block and re-joining them cannot change it.

> **Therefore: the helper's return value does not tell you whether the
> vertex was dissolved.** On a boundary fan of quads it returns **true**
> with the vertex still in the mesh. Callers must re-check `v` rather than
> trust the boolean. (A caller that reads `false` as "nothing happened" is
> equally wrong — see the `false` rows above, every one of which has already
> destroyed the fan.)

##### The donor

Two donor questions, answered by the same entry-reseat rule (§6.3):

- **Within step 1's scan**, each join takes its block from the joined
  spoke's radial entry — the most recently created of the two faces on it —
  and the survivor chains forward exactly as on an interior fan.
- **In step 2's face-joining route**, the n-input merge takes its block from
  the vert's first face in iteration order, which is seeded from the disk
  anchor and so reads as **the radial entry of `base`**: the most recently
  created of the faces flanking `base` at that moment. Because the scan's
  survivors are newer than any original fan face, that is in practice **the
  scan survivor sitting on `base`**, not an original face.

##### The complete rule

> **Boundary-fan rule for the single-vert helper.** Let `R` be the number of
> reserved spokes (`base` = the disk anchor; `keep` = the first spoke, in
> **disk** order, sharing no face with `base`) that are **boundary** spokes.
>
> | `R` | `base` | outcome | returns |
> |---|---|---|---|
> | 2 | boundary | **clean dissolve**: `k` faces → 1 merged face, `v` removed, `base`+`keep` fuse. `−1 V, −k E, −(k−1) F` if no edge joined their far ends before | `true`, unless a last join is refused |
> | 1 | boundary | fan merged **down to 2 faces** (hinged across the interior `keep`); `v` survives, 3-valence; nothing collapsed | `false` |
> | 1 | interior | fan merged **entirely** into **one merged face** of `Σᵢ nᵢ − 2(k−1)` corners (`k + 2` iff every fan face is a triangle); `v` survives as a 2-valence corner of it | `true` iff the two split targets are **non-adjacent** on the merged face (see below) |
> | 0 | interior | same as the row above (the scan just stops one face earlier; the collapse's merge finishes the job) | same as the row above |
>
> **The return value of the two interior-`base` rows, precisely.** It is the
> split-target adjacency test of §6.6, and nothing else: take
> `v_target_base` (the far endpoint of `base`) and `v_target_next` (the far
> endpoint of `base`'s disk successor), both read off `v`'s disk *before* the
> merge; the helper returns `true` iff they are **not adjacent** on the merged
> face's loop cycle. On a **pristine** fixture that reduces to the convenient
> reading "`false` if `v`'s first-built face was a triangle, `true` if it was an
> n-gon" — but that reading is a fixture-side convenience only, not the
> implementable condition, because this operator re-seats disk anchors as it
> runs. Implement the adjacency test.
>
> Every merged face in this table is the union of the whole fan, so its
> corner count is `Σᵢ nᵢ − 2(k−1)` — never `k + 2` unless the fan is
> all-triangles. An `open_quad_fan(3)` merges to an **octagon**.
>
> When no `keep` spoke exists at all, the helper never reaches this schedule
> — it takes the low-valence branch instead (below), which is where a
> two-face fan anchored on its interior spoke lands.

The rule is **nameable and computable**: `base` is a field read, `keep` is a
disk walk with a shared-face test, "boundary" is a radial-length test, and the
return value is one adjacency test between two disk-derived targets. An
implementation that
wants BMesh's behaviour bit-for-bit needs no heuristics — but it *does* need
BMesh's disk order (§3.1), because `R` is decided by it.

##### Worked traces

> **`open_disk_fan(k)` — an open `k`-triangle fan, apex `0`, rim `1 … k+1`,
> faces `f_i = [0, 1+i, 2+i]`. (`R = 0` at `k ≥ 4`; `R = 1`, `base`
> interior, at `k = 3`.)**
>
> Disk order at the apex (§3.1: closing edge first, then the opening sweep)
> is `{0,2}, {0,1}, {0,3}, {0,4}, … , {0,k+1}` — the anchor is `f0`'s
> *closing* edge `{0,2}`, an **interior** spoke, and `{0,1}` (boundary) sits
> second. Base = `{0,2}`; the keep search skips `{0,1}` (on `f0`) and
> `{0,3}` (on `f1`) and lands on `{0,4}` — boundary at `k = 3`, interior at
> `k ≥ 4`. Either way **`base` is interior**, so the fan is merged whole and
> the apex survives; and the first face `f0 = [0,1,2]` is a **triangle**, so
> the split's targets (verts `2` and `1`) are adjacent on the merged
> perimeter and the helper **returns false**.
>
> Donor: the scan's first pass fires on `{0,3}` (faces `f1`, `f2`; entry =
> the newer, `f2`), and that survivor then flanks `base` opposite `f0`.
> Being newer than `f0` it *is* `base`'s entry, so the merged face (a
> `(k+2)`-gon — this fan is all triangles) carries **fixture face 2** — at
> every `k`. Measured: `k = 3`, 5 V / 7 E / 3 F → 5 V / 5 E / 1 F; `k = 4`,
> 6 V / 9 E / 4 F → 6 V / 6 E / 1 F; `k = 5`, 7 V / 11 E / 5 F → 7 V / 7 E /
> 1 F. All `false`; all donor face 2. A *second* call then succeeds, because
> the surviving corner is now an edge-pair vert and takes the §3 collapse
> branch.
>
> **The same half-disc, anchored on a boundary spoke (`R = 1`, `base`
> boundary).** Build `f0` as the cycle `[1, 2, 0]` — the same winding, the
> apex merely listed last — and `f0`'s closing edge becomes `{0,1}`, the
> fan's outermost spoke. Disk order is now `{0,1}, {0,2}, {0,3}, …`; base =
> `{0,1}` (boundary), and the keep search skips `{0,2}` (shares `f0`) and
> takes `{0,3}` — **interior**. The scan joins every interior spoke but
> `keep`, stalling the fan at **two faces**, and the collapse's plain route
> refuses the 3-valence apex. Measured: `k = 3`, 5 V / 7 E / 3 F → 5 V /
> 6 E / **2 F**, `false`; `k = 4`, 6 V / 9 E / 4 F → 6 V / 7 E / **2 F**,
> `false`. Note this is a **different partial mesh** from the base-interior
> trace above — same fan, same `k`, different disk order.
>
> Donors — **two survivors, so two of them**, each the running survivor of
> the chain that produced it (§6.3's entry-reseat rule applied to the scan).
> At `k = 3` the only unreserved interior spoke is `{0,2}` (faces `f0`, `f1`;
> entry = the newer, `f1`), so the survivors are `f0 ⊕ f1` carrying **face 1**
> and the untouched `f2` carrying **face 2**. At `k = 4` the scan fires twice
> — `{0,2}` (`f0`, `f1`; entry `f1`) and `{0,4}` (`f2`, `f3`; entry `f3`) —
> giving survivors carrying **face 1** and **face 3**. Nothing merges them:
> `keep` is the hinge the collapse never crosses.
>
> **The same half-disc, built end faces first (`R = 2`).** Build the `{1,2}`
> end triangle first (apex-last, as above, so the anchor is the boundary
> spoke `{0,1}`), then the *far* end triangle `[0, k, k+1]` (whose closing
> edge is the other boundary spoke `{0,k+1}`), then the middle triangles.
> Disk order is `{0,1}, {0,2}, {0,k+1}, …`, so the keep search — skipping
> only `{0,2}`, which shares `base`'s face — reserves **the other boundary
> spoke**. `R = 2`: every unreserved spoke is interior, the scan joins them
> all, the apex is genuinely 2-valence, and the dissolve **completes**.
> Measured: `k = 3`, 5 V / 7 E / 3 F → 4 V / 4 E / 1 F, `true`; `k = 4`,
> 6 V / 9 E / 4 F → 5 V / 5 E / 1 F, `true`. This is the trace that shows
> the rule is indexed by `R` and not by `k`.
>
> Donor — and here `k` and `k + 1` genuinely **disagree**, which is worth
> following, because it is the clearest demonstration that the donor is a
> property of the *schedule*, not of the fan. Fixture faces are numbered in
> build order: `f0` = near end, `f1` = far end, `f2 …` = the middle
> triangles inwards from the near end. The collapse takes the plain route
> here (base is boundary), and the surviving edge carries one face, so
> **there is no final join**: the donor is simply the *last* survivor the
> scan chain leaves.
>
> - **`k = 3`** — one middle triangle, `f2`. Unreserved interior spokes, in
>   disk order: `{0,2}` (faces `f0`, `f2`) then `{0,3}` (faces `f1`, `f2`).
>   Pass 1 fires on `{0,2}`; entry is the newer face, `f2`; survivor
>   `S = f0 ⊕ f2` carries **f2**. Pass 2 fires on `{0,3}`, now flanked by
>   `f1` and `S`; `S` is newer, so it is the entry, and the final survivor
>   carries **f2** still. **Donor = fixture face 2.**
> - **`k = 4`** — two middle triangles, `f2` (near) and `f3` (far). Disk
>   order puts `{0,2}` first, then `{0,4}`, then `{0,3}`. Pass 1: `{0,2}`
>   (`f0`, `f2`; entry `f2`) → `S₁` carries **f2**. Pass 2: `{0,4}` (`f1`,
>   `f3`; entry `f3` — the *far* end's pair, which the near-end chain has
>   not touched) → `S₂` carries **f3**. Pass 3: `{0,3}` now flanks `S₁` and
>   `S₂`, and `S₂` was created **later**, so `S₂` is the entry. **Donor =
>   fixture face 3.**
>
> The asymmetry is not an off-by-one: at `k = 3` a **single** chain runs and
> its own donor rides all the way to the end; at `k = 4` the scan starts a
> **second, independent** chain at the far end, and the join that finally
> fuses the two chains reads the **younger** of the two survivors — the far
> chain's. Add one more face and the schedule, not the shape, changes hands.
>
> **`open_quad_fan(k)` — the n-gon first face (`base` interior, split
> fires).** `k` quads round an apex, `f_i = [0, rim_i, outer_i, rim_{i+1}]`.
> The anchor is again `f0`'s closing edge (interior), and its disk successor
> is again `f0`'s other spoke — but `f0` is a **quad**, so the apex's two
> neighbours in it (`rim_1` and `rim_0`) are separated by `outer_0`, which
> survives on the merged outline. The split therefore **fires**, step 3 joins
> the fragments straight back, and the helper **returns true — with the apex
> still in the mesh**, in exactly the state the triangle fan's `false`
> leaves. Measured (`k = 3`): 8 V / 10 E / 3 F → 8 V / 8 E / 1 F, `true`,
> apex 2-valence, donor **fixture face 2**. The survivor is an **8-gon**:
> `Σᵢ nᵢ − 2(k−1) = 12 − 4 = 8`, which is `2k + 2` for a quad fan — the
> `(k + 2)` of the triangle traces would have predicted a 5-gon, and this is
> the fixture that shows why that shorthand must not be generalised.

Each trace above is pinned by an A/B test:
`vert_dissolve_helper_boundary_fan_base_interior_merges_all_and_returns_false`,
`vert_dissolve_helper_boundary_fan_base_boundary_keep_interior_stalls_at_two_faces`,
`vert_dissolve_helper_boundary_fan_both_reserved_boundary_dissolves_cleanly`,
and
`vert_dissolve_helper_boundary_fan_ngon_first_face_returns_true_without_removing_the_vert`.
Each asserts the disk order it depends on **read back from the oracle**, then
the outcome and the surviving face's per-face donor by value.

##### The two-face fan, and why `UNSUBDIVIDE.md` may cite this section

A **two-face** boundary fan (3 spokes: 2 boundary, 1 interior) is the small
case of the same rule, and it is the only boundary fan that dissolves
cleanly under *both* of the build orders that occur in practice:

> **(i) Anchor is a boundary spoke → `R = 2`.** Base is boundary; the keep
> search steps forward and lands on the *other* boundary spoke (the only
> remaining spoke that shares no face with base). The fan's one interior
> spoke is the only thing the scan joins, `v` is then genuinely 2-valence,
> the collapse takes the plain route, and the surviving edge carries **one**
> face so there is **no final join**. **Donor = the interior spoke's radial
> entry**, i.e. the single join's donor. (If an edge already joined the two
> outer neighbours of `v`, the surviving edge can carry other faces and a
> final join can fire: see the `R = 2` case above.)
>
> **(ii) Anchor is the interior spoke → there is no keep spoke at all.**
> Every other spoke shares a face with the anchor, so the keep search comes
> back empty and the helper takes its **no-keep / low-valence branch**
> (below) rather than this schedule: one pairwise join across the **anchor**
> spoke, then the collapse of the now-2-valence vert, and no post-collapse
> join. **Donor = the anchor spoke's radial entry** — and the anchor *is*
> the interior spoke, so this is the same face as in (i).
>
> **Both branches land on the same donor: the entry face of the fan's single
> interior spoke** — which is also the **set-input** form's answer on the
> same fan (§6.3), the fan being small enough that "first join" and "only
> join" coincide.

Pinned by value:
`vert_dissolve_helper_boundary_fan_two_reserved_boundary_spokes_donor`
(`hexagon_with_two_triangle_tabs` corner 0, anchor = the hexagon's closing
edge `{5,0}`, so branch (i); donor = fixture face 1) and
`vert_dissolve_helper_boundary_fan_no_keep_spoke_donor` (`open_disk_fan(2)`,
anchor = `f0`'s closing edge `{0,2}`, so branch (ii); donor = fixture face
1).

[`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) §5.1 cites this section for its boundary
("tee") verts, and that citation is sound: a tee is a two-face fan by
definition (the eligibility table of [`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) §3
*defines* a tee as 2 boundary + 1 interior spoke), so it always lands in (i)
or (ii). The vertex goes, unless both its boundary edges run to one neighbour: the
join across the inner edge is then refused. If an edge already joined its two outer
neighbours, a last join can follow in (i) ([`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) §5.1). **Any other caller that hands a
`k ≥ 3` boundary vert to this helper is in the `R` table above**, where the
default expectation — "the vertex goes away" — is wrong more often than it
is right.

**One thing that does hold whenever the halves schedule runs at all.** The
base spoke is a *reserved* spoke, so it is never **joined across**, and no
join takes its donor from "the base spoke's flanking face" the way a naive
port of §6.3 would pick. (The collapse *reads* the base spoke's radial
entry — that is how the interior fan's last-completed half wins — but by
then that entry is a merged half-face, not an original fan face.) The
no-keep branch (ii) is the exception that proves the rule: with nothing
reserved, it joins across the anchor itself, and *there* the anchor's entry
face is the donor outright.

And on the interior fan, the two halves need not be merged in a tidy
A-then-B order: the restart-from-anchor scan interleaves them in disk
order, and a half made of three or more faces can itself be assembled out
of several sub-merges. None of that matters to the donor as long as the
entry-reseat rule is applied at every step — simulate the schedule and
read off the last-created face on the base spoke.

> **Worked example (the `grid_3x3` centre — compare §6.3).** Disk order
> at vert 4 is `{1,4}, {4,3}, {5,4}, {4,7}`, so base = `{1,4}`. Walking
> forward: `{4,3}` shares `f0` with the base → not it; `{5,4}` shares
> `f1` → not it; `{4,7}` shares neither `f0` nor `f1` → **keep =
> `{4,7}`**. The two reserved spokes cut the fan `{f0, f2, f3, f1}` into
> half A = `{f0, f2}` (interior spoke `{4,3}`) and half B = `{f1, f3}`
> (interior spoke `{5,4}`).
>
> The scan fires on `{4,3}` first (disk order): its entry face is `f2`,
> so half A merges to `A = f2 ⊕ f0` carrying **f2**'s block. Restart;
> the scan now fires on `{5,4}`: entry face `f3`, so half B merges to
> `B = f3 ⊕ f1` carrying **f3**'s block. No spoke is left to join. Vert
> 4 is collapsed along the base, and `A` and `B` are joined across the
> surviving edge — whose entry is the last-created face on it, `B`. The
> octagon carries **fixture face 3**'s per-face customdata. Confirmed
> against the oracle.
>
> **Second worked example (`disk_fan(6)` — a 6-triangle fan around an
> apex).** The fixture: apex vert `0`, rim verts `1 … 6`, faces built in
> order `f_i = [0, r_i, r_{i+1}]` with `r_i = 1 + i` (indices wrapping),
> so `f0 = [0,1,2]`, `f1 = [0,2,3]`, … `f5 = [0,6,1]`. Spoke `{0, r_j}`
> is shared by `f_{j−1}` and `f_j`.
>
> **Derive the apex's disk order first — do not assume it is the
> geometric ring order.** It is not, and a trace that assumes it fires
> on the wrong spoke and reaches the wrong answer. Disk order is
> *attachment* order from the anchor (§3.1), and the per-face perimeter
> contract (§3.1's sub-rule: closing edge first, then the opening sweep)
> fixes attachment order:
>
> | Face built | Ring | New spokes at the apex, in creation order |
> |---|---|---|
> | `f0` | `[0,1,2]` | apex is the **seam** `v0`, so the *closing* edge `{2,0}` is created first, then the opening `{0,1}` |
> | `f1` | `[0,2,3]` | apex is the seam again; closing `{3,0}` created; `{0,2}` already exists (reused) |
> | `f2` | `[0,3,4]` | `{4,0}` |
> | `f3` | `[0,4,5]` | `{5,0}` |
> | `f4` | `[0,5,6]` | `{6,0}` |
> | `f5` | `[0,6,1]` | none — both `{0,6}` and `{1,0}` already exist |
>
> So the apex's **disk order** — anchor first, then "next" in attachment
> order — is
>
> ```
>   v.e = {0,2}   {0,1}   {0,3}   {0,4}   {0,5}   {0,6}
>        (f0|f1) (f5|f0) (f1|f2) (f2|f3) (f3|f4) (f4|f5)
> ```
>
> — which is **not** the ring order `f0, f1, f2, …`; the `f5|f0` spoke
> sits *second*, right after the anchor, because it was the apex's second
> attached edge. Everything below depends on that.
>
> **Base and keep.** Base = `v.e = {0,2}` (faces `f0`, `f1`). Walk the
> disk forward: `{0,1}` shares `f0` → no; `{0,3}` shares `f1` → no;
> `{0,4}` (faces `f2`, `f3`) shares neither → **keep = `{0,4}`**. The cut
> gives half A = `{f1, f2}` and half B = `{f3, f4, f5, f0}` (the arc that
> wraps *through* the anchor's other side).
>
> **The restart-scan, in disk order**, joining the first non-reserved
> radial-2 spoke each pass and re-seeding from the anchor:
>
> | Pass | First eligible spoke | Faces on it | Entry (most recently created) | Result |
> |---|---|---|---|---|
> | 1 | `{0,1}` | `f5`, `f0` | `f5` | `X = f5 ⊕ f0`, carries **f5** (half B, partial) |
> | 2 | `{0,3}` | `f1`, `f2` | `f2` | `A = f2 ⊕ f1`, carries **f2** — **half A complete** |
> | 3 | `{0,5}` | `f3`, `f4` | `f4` | `Y = f4 ⊕ f3`, carries **f4** (half B, partial) |
> | 4 | `{0,6}` | `Y`, `X` | `Y` (created in pass 3, after `X`) | `B = Y ⊕ X`, carries **f4** — **half B complete** |
>
> Half A completed in pass 2, half B in pass 4, so **B is the
> last-completed half**. The vert is collapsed along the base and the
> final join fires across the surviving edge, whose entry is the more
> recently created of the two half-faces — `B`. The merged hexagon
> carries **fixture face 4**'s per-face customdata. Confirmed against the
> oracle. Note that neither the first-joined face (`f5`) nor the base
> spoke's entry face (`f1`) wins: only the *last-completed half* does.
>
> **`disk_fan(5)` runs the same way** (its apex disk order is
> `{0,2}(f0|f1), {0,1}(f4|f0), {0,3}(f1|f2), {0,4}(f2|f3), {0,5}(f3|f4)`;
> base `{0,2}`, keep `{0,4}`, half A `{f1,f2}`, half B `{f3,f4,f0}`).
> Pass 1 joins `{0,1}` → `X = f4 ⊕ f0` carrying **f4**; pass 2 joins
> `{0,3}` → half A complete carrying `f2`; pass 3 joins `{0,5}` (now
> flanked by `f3` and `X`, entry `X`) → half B complete carrying **f4**.
> Half B completes last, so the merged pentagon carries **fixture face
> 4**. Confirmed against the oracle.

**Low-valence special cases — the no-keep branch.** When the disk walk
finds *no* keep spoke, **every** spoke shares a face with the anchor. With two
or three edges at `v`, the helper then takes a dedicated branch instead of the
halves schedule. With four or more it changes nothing and returns true (case 5
of *Order of the tests*). Interior and boundary verts both reach the branch: a two-face *boundary* fan whose anchor is its
interior spoke lands here (branch (ii) of "Boundary fans" above), because
each of its two boundary spokes shares that fan's one face with the anchor.
The branch is:

- **Valence 3.** One pairwise join across the anchor spoke (donor = the
  anchor's entry face, by the universal rule), and then the collapse —
  and that is the whole branch. There is **no post-collapse join**. If the
  join deletes `v`, stop there and return false (*A join can delete a reserved
  spoke, or `v`* above). Otherwise, without marks, it leaves `v` 2-valent in both reachable shapes, but *what the
  collapse then finds at `v` differs*, and so does the endgame.

  Two things hold across **both** shapes, and it is worth stating them
  once before the shapes diverge, because they are easy to mis-derive:

  > **At valence 3 the collapse is never asked for face-joining.** It
  > always runs the collapse's **plain** route (§6.6) — `join_faces` off,
  > JEKV, nothing merged by the collapse itself. The route bit of §6.6 is
  > chosen by the **halves schedule** (which this branch does not run);
  > it is not re-derived per shape, and in particular it is **not** a
  > function of whether the surviving spokes are boundary edges. The
  > plain route is legal in both shapes for the one reason that matters —
  > the join left `v` 2-valence, which is JEKV's whole precondition.
  >
  > **The edge collapsed along is the *re-seated* disk anchor**, read off
  > `v` **after** the single join, not the anchor recorded before it. The
  > join destroys the spoke it merges across and re-seats `v`'s disk
  > entry (§6.3); the collapse then reads the anchor afresh. Whenever the
  > shapes below say "the anchor", they mean this post-join one.

  The two shapes are:

  - **The interior 3-fan** (three faces, three interior spokes). The
    single join merges two of the three faces, so after it `v` is a
    2-valence corner of **two** faces: the merged one and the one
    remaining fan face. The collapse pushes **both** their corner counts
    down. When the remaining fan face was a triangle, it bottoms out to a
    2-gon, and **§6.6's reaping / duplicate-splice contract disposes of
    it** — the reap, not a second join, is the endgame. This is the
    branch that makes a three-triangle fan collapse cleanly to a single
    triangle. When the remaining fan face had more corners it stays, one
    corner shorter, and the fan ends as two faces. Example: three quads
    around `v` leave a pentagon and a triangle. A fourth corner on either
    of the two merged faces makes no difference to this.
  - **The two-face boundary fan** (two faces, one interior spoke flanked
    by two boundary spokes, anchored on the interior spoke — branch (ii)
    of "Boundary fans" above). Here the single join across the anchor
    merges **both** faces, so after it `v` holds exactly **one** face,
    with its two boundary spokes on that face's outline. There is **no
    remaining fan face**, so **nothing is reaped**. The collapse runs the
    plain JEKV route on the 2-valence `v` — as it does in *every* no-keep
    shape (see the box above); that the two surviving spokes happen to be
    boundary edges here is a *consequence* of the shape, not the reason
    for the route. `v` dies, its two boundary spokes fuse into one, and
    the merged face simply **loses a corner**. It is killed only if it then
    duplicates another face (§6.6). And by §6.7's own corner
    formula the merged face has `Σᵢ nᵢ − 2(k−1) = Σᵢ nᵢ − 2` corners —
    **≥ 4** for any two faces — so it can never bottom out. Two triangles
    merge to a quad and the collapse leaves a triangle; two quads merge to
    a hexagon and the collapse leaves a pentagon.

  The **donor** claim is the same in both shapes: the merged face carries
  the anchor spoke's entry face, by the universal rule. Only the endgame
  (reap versus corner-loss) differs. [`UNSUBDIVIDE.md`](UNSUBDIVIDE.md)'s
  "tee" verts route through the *second* shape, so read that one before
  reasoning about a coarsened boundary.
- **Valence 2, with two faces.** The order is reversed: collapse first, join
  after. This collapse takes the face-joining route of §6.6. It merges the two
  faces, which deletes `v`, and splits the result between the two outer vertices
  along a new edge, even if an older edge already joins them. The join then
  merges the two halves across the new edge and deletes it. An older edge
  between the outer vertices keeps its data and its faces. The set-input
  operators run the plain collapse on the same vertex, and keep the moved edge.

  If the outer vertices are neighbours on the merged face, the split refuses
  (§6.6). The helper then returns false, with the faces merged and `v` deleted.
  Example: `[0, 1, 2]` and `[0, 2, 3, 1]` around vertex 0 leave the triangle on
  1, 2 and 3 and return false.

Both branches reduce to the same primitive contract (§6.6), so the
entry-reseat rule still predicts the donor; only the fan-halving
structure is absent.

---

## 7. Per-classification outcome summary

For each of the four pre-dissolve classes (§3), the post-surgery state
of an input vert `v`:

| Class | Surgery used | Mesh delta |
|---|---|---|
| Isolated (`v.e == None`) | Phase 4 isolated-vert sweep. | `−1 V`. No edges, faces, or loops involved. |
| Wire-only, two edges in phase 4 | Phase 4 edge collapse (§6.6). | `−1 V, −1 E`, or `−1 V, −2 E` if an edge already joins the far ends. |
| Wire-only, one edge or three or more in phase 4 | None. | No change. |
| Edge-pair on a face boundary, face has 4+ sides | Phase 4 edge collapse (§6.6). | `−1 V, −1 E`. The face on either side loses one corner; no face is reaped. |
| Edge-pair on a face boundary, face is a triangle | Phase 4 edge collapse (§6.6) with degenerate-face reaping. | `−1 V, −2 E, −1 F`. The triangle is pushed to a 2-gon and reaped; the redundant duplicate edge is spliced away. |
| Manifold interior fan, `k` faces (no boundary edge) | Phase 3 `(k−1)×BM_faces_join_pair`. | `−1 V, −k E, −(k−1) F`. The `k` faces merge into one. |
| Manifold **boundary** fan, `k` faces (2 boundary spokes, `k−1` interior spokes) | Phase 3 `(k−1)×BM_faces_join_pair` then phase 4 edge collapse (§6.6). | `−1 V, −k E, −(k−1) F`. Breakdown: the joins remove the `k−1` interior spokes (`−(k−1) E`) and merge `k → 1` face (`−(k−1) F`); the collapse then removes `v` (`−1 V`) and merges its two boundary spokes into a single edge (`−1 E`, total `−k E`), with the merged face merely losing a corner. If an edge already joins the far ends of the two boundary spokes, the splice removes one more edge, and if the shortened face then duplicates another it is killed, one more face (§6.6). No face goes below 3 sides on this row, because the merged face has `Σᵢ nᵢ − 2(k−1) ≥ 3k − 2k + 2 = k + 2 ≥ 4` corners for any `k ≥ 2` (and a `k = 1` "fan" is the edge-pair class, two rows up). A triangle can only be pushed to a 2-gon by *this* operator on the edge-pair rows, where the collapse meets an original face rather than a merged one. |
| More than one fan, or an edge with three or more faces | Phase 3 `BM_faces_join_pair` across each spoke that has two faces at its turn, then phase 4 by the edges left (§3, *More than one fan*). | Each open fan of `k` faces: `−(k−1) E, −(k−1) F`. Each closed one: `−k E, −(k−1) F`. Then `−1 V` if no edge is left at `v`, the deltas of a collapse (§6.6) if two are, and nothing more otherwise. With `use_face_split` a vert that stays leaves each face that was sliced and not joined in two parts (§4.1). With `use_boundary_tear`, see below. |

The rows for fans assume that no join is refused. With a refusal, count the joins
that succeed (§6.3, *A refused spoke*).

The rows for verts with faces leave out wire edges. Each wire edge at such a vert is
killed in phase 1, which adds `−1 E`, also on the last row.

The two edge-pair rows are the same surgery (§6.6) — they differ only in
whether the collapse pushes an adjacent face below 3 sides. A face with
4+ sides survives the corner removal; a triangle bottoms out at a 2-gon
and is reaped. **Invariant: no face below 3 sides ever survives a
collapse.** The duplicate-edge splice and the reaping that follows it
are performed inside the collapse primitive, so this holds for every
caller of the primitive, not just dissolve-verts.

The next two paragraphs make the assumptions of §4.2: no face at `v` was
skipped by the neighbour test, and none was sliced at a second input vert.

With `use_face_split` set, the *manifold interior fan* row's `k` is
1 per source-face *triangle slice* rather than 1 per source-face: the
pre-pass slices each surrounding n-gon into one triangle (containing
`v`) plus one `(n−1)`-gon (not containing `v`), so the post-join
merged face has **`k` corners** (the ring of the `k` diagonals — §4.2)
and the rest of each source face survives intact.

The *manifold boundary fan* row re-parameterises the same way — the
pre-pass changes only the `nᵢ` the row's two stages run on, not which
stages run. Every fan face is sliced to a triangle, so the row's
`Σᵢ nᵢ` becomes `3k`: the post-join merged face has
`3k − 2(k−1) = k + 2` corners, and the phase-4 collapse (§6.6) then
takes it to **`k + 1` corners** (§4.2). The collapse's degenerate
branch stays unreachable here for the same reason as in the unsliced
case, since `k + 2 ≥ 4` for every `k ≥ 2`. As on the interior row,
each source face's `(nᵢ − 1)`-gon remainder survives as its own face.

With `use_boundary_tear` set, the tear replaces the *manifold boundary fan*
row, and the last row where `v` has a boundary edge.
Edge-pair, wire-only and interior-fan verts are never torn (§5.2). If no other
torn vert shares a face with a torn `v`:

- Every edge at `v` is killed, wire edges included, and `v` goes with them.
- Every sliced face survives without its corner at `v`. Its diagonal remains.
- Every face at `v` that was not sliced is deleted: the triangles, and the
  faces the neighbour test skipped (§5.1).

Let `v` have `d` edges and `k` faces, of which `s` are sliced, `a` of them
along an edge that already existed (§4.1). The net delta is
`−1 V, (s − a − d) E, −(k − s) F`. For two quads
meeting at a boundary vert, `d = 3`, `k = s = 2` and `a = 0`:
`−1 V, −1 E, 0 F`.

---

## 8. Edge cases

Cases worth calling out because they're easy to get wrong:

- **Empty `verts` input.** The operator does nothing. No pre-passes run,
  no phases run, no garbage-collect happens.

- **Single input vert.** Only one vert is classified, only one
  fan is touched. The result can still differ from a `BM_vert_dissolve` call
  on the same vert: at wire edges (§3), on boundary fans, and in the merged
  face's customdata (§6.7). The helper has no pre-pass options either.

- **Multiple input verts with *disjoint fans*.** When no two input verts
  have a face in common, the joins do not interact: every vert's fan is
  read on radial cycles no earlier merge has appended to or removed from,
  so every merged face's donor is fixed by that vert's *own* anchor alone
  (§6.3), whatever the input order. Verts that share a face are the next
  bullet. The input order can still show in two other ways:

  - *Wire edges.* Input verts with no face can act on each other through wire
    edges, and their order can change the topology (§3, *Wire edges*).
  - *Two collapses onto the same far ends.* The later collapse keeps its own
    moved edge and splices the earlier one away (§6.6). With quads
    `[1, 0, 2, 3]` and `[1, 4, 2, 5]`, verts 0 and 4 share no face. Input
    `[0, 4]` leaves an edge `{1, 2}` with the data and flags from vert 4's
    edges, and input `[4, 0]` one with those from vert 0's. If the two
    shortened faces are doubles, as with `[1, 0, 2, 3]` and `[1, 4, 2, 3]`,
    the later one is killed.

  One call with several verts can also differ from one call per vert. Let `v`
  have only a wire edge to `w`, which has a face. One call with both kills the
  edge and then `v`. A call on `v` changes nothing, and a call on `w` after it
  kills the edge but leaves `v` as an isolated vert, because `v` is not input
  to that call.

- **Multiple input verts with *overlapping fans* (at least one face in
  common).** The fans union into one bigger fan and then into one merged
  face. Two shapes of overlap are worth separating, because the first is
  routinely mistaken for the whole story:

  - **Fans overlap *and* the verts share an edge.** The shared spoke sits
    between two flagged verts, so it vanishes: whichever vert is
    processed first consumes it (its two flanking faces are both in that
    vert's fan, so the join across it fires and the spoke goes wire), and
    by the second vert's turn it carries no loops and the sweep skips it.
    The merged face's corner count is the sum of corner counts over the
    union of fans, minus the corners of the killed shared edge and the
    two killed input verts.
  - **Fans overlap but the verts share *no* edge.** Two verts diagonally
    across one quad share that quad and nothing else. No spoke vanishes
    between them, yet the first merge still swallows the shared face — so
    the second vert's fan, at its turn, contains the *merge product*
    rather than that original face. Everything below applies here too.
    Edge-adjacency is only the special case in which the shared spoke
    additionally disappears.

  **Overlap is what lets the input array's order decide the merged face's
  customdata.** The verts are processed in the
  order the caller listed them; the merged face's per-face customdata
  donor is read from a radial entry *as it stands at each vert's turn*;
  and an earlier merge can move that entry. So in an overlapping
  configuration, reversing the input array can leave the topology, the
  corner count and every element delta identical while changing the
  *surviving block*. The `[7, 8]` / `[8, 7]` trace below does exactly
  that, which is why an implementation that processes the array in any
  other order is wrong, not merely differently-labelled.

  **Overlap is *necessary* for the order to change the merged face's donor,
  not sufficient.** Whether it does depends on which spoke
  each later vert's donor is read from at its turn — see the mechanism,
  then the qualifier, below. With disjoint fans the donor never depends on
  the order. With overlapping fans it can, but a particular overlapping pair on a
  particular fixture may still answer with the same block in both orders
  (the second trace below is one such pair). Never infer the donor from
  "the fans overlap" alone: derive it, per fixture, from step 4.

  The mechanism is §6.3's donor rule composed with §6.3's
  **construction-append** re-seat, and nothing more:

  1. Each vert's merge takes its donor from the **radial entry face of the
     first radial-2 spoke in disk order, read at the moment that vert is
     processed** — not from the mesh as the caller handed it in. This and the
     steps below assume the conditions of §6.3's set-input donor rule at that
     vert. Otherwise read the stored entry at every spoke.
  2. For the **first** vert, the disk and the radial cycles around it are
     pristine, so the donor is one of the original fan faces, exactly as
     the single-*input*-vert case of this operator gives it (§6.3's
     set-input donor rule — *not* the helper's rule of §6.7, which picks a
     different donor on the same fan).
  3. That merge **constructs** its union face `F`. Construction mints a
     fresh loop on **every perimeter edge of `F`**, and the radial
     **append** rule drags each of those edges' entries *onto* the new
     loop (§6.3, "the join-donor rule";
     [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5).
     So an edge with **exactly one** flank inside the merged region comes
     out of the merge with `F` as its entry — **displacing** whatever face
     was seated there before, *whether or not that face survived*. The
     displaced face is usually still alive: it is simply no longer the
     entry. Do not reach for the **removal** rule here ("the entry moves
     forward only when the removed loop *was* the entry", §3.1 point 2) —
     that rule governs a *dying* loop, and it mispredicts this case
     outright. The entry moves because a loop was **appended**, not
     because a face died.
  4. So a later vert's donor is decided by where its **first radial-2
     spoke, as it stands at that vert's turn**, sits relative to **the set
     of merge products standing at that turn**. With three or more input
     verts there can be *several* such products at once (each earlier
     vert whose fan was disjoint from the others built its own), so the
     test is against the set, not against a single "the merged region":
     - **Both flanks inside the *same* product** → the spoke is interior
       to that product, was consumed, and is now wire: the sweep skips it
       and applies the same test to the next spoke in disk order.
     - **Exactly one flank inside some product `F`** (the other flank
       being a pristine face) → the spoke is on `F`'s perimeter, its entry
       has been re-seated onto `F` by construction-append, and the vert
       donates `F`'s block — i.e. that earlier vert's winner is carried
       forward.
     - **Each flank inside a *different* product** → the spoke is *not*
       wire; it is a live radial-2 edge between two live merge products.
       **Both** constructions appended a loop to it, so its entry is the
       loop of the **more recently constructed** product, and that is the
       block the vert donates. (Two-input-vert configurations can never
       reach this branch — it needs at least two products already
       standing. This branch follows from the append rule and is pinned by
       `dissolve_verts_three_verts_two_products_bridging_vert_face_cd_donor`
       in `bmesh-compat-tests/tests/op_dissolve_verts.rs`, which dissolves a
       three-vert two-product configuration and asserts the donor by value
       on both backends.)
     - **Neither flank inside any product** → the spoke's radial cycle was
       never touched, its entry is still an *original* face, and the vert
       donates **that pristine face**. Every earlier vert's winner is
       **lost** from this vert's first join (though a later join in the
       same vert's sweep may still absorb an earlier product — the sweep
       continues, and it is the *first* join that fixes the donor).

     > **A three-vert instance of the third branch** — each flank inside a
     > *different* product. On `grid_5x5_faces`, dissolve `[7, 9, 8]`.
     > Verts 7 (fan `{0, 1, 5, 6}`) and 9 (fan `{2, 3, 7, 8}`) have
     > **disjoint** fans, so each builds its own product, in listed order.
     > Vert 8's fan `{1, 2, 6, 7}` overlaps **both**. At vert 8's turn its
     > anchor `{2, 8}` is flanked by face 1 (absorbed into vert 7's
     > product) and face 2 (absorbed into vert 9's product) — both flanks
     > are "inside a merged region", yet the spoke is emphatically *not*
     > wire: it is a radial-2 edge separating two live products. Its radial
     > cycle carries vert 7's appended loop, then vert 9's, so the entry is
     > the **later-constructed** product, vert 9's, and vert 8 donates
     > **vert 9's** block — which, since vert 9's own pristine anchor
     > `{3, 9}` seats on the second-built of its flanks, is fixture **face
     > 3**. A reader who applied the singular "both flanks inside → wire,
     > skip it" test here would skip a live spoke and mis-derive the donor.
     > This is a pinned contract, not a derivation:
     > `dissolve_verts_three_verts_two_products_bridging_vert_face_cd_donor`
     > asserts the face-3 donor by value on both backends, and contrasts it
     > with `[7, 8, 9]` on the *same* three verts, which chains to face 1.

  **The chaining claim, with the qualifier it must carry.** It is
  tempting to conclude that the donor chains transitively through every
  merge product and that the first-listed vert's winner therefore always
  survives to the end. That is **false as a universal**, and step 4's
  **last** branch ("neither flank inside any product") is the
  counterexample. Sharing a face (or even an
  edge) guarantees only that the *shared* faces are common to both fans;
  it says nothing about which spoke the later vert's donor is read from.
  A later vert's donor re-seats onto the running merge **only when that
  vert's first surviving radial-2 spoke flanks a face of the merged
  region** — which is true of every later vert in the `[7, 8]` and
  `[7, 8, 9]` traces below (each one's anchor happens to flank a face the
  earlier fan swallowed), but is **not** implied by adjacency, nor by fan
  overlap in general. The reversed diagonal `[14, 7]`, traced below, is
  the live counterexample on this very fixture: vert 7's anchor `{1, 7}`
  flanks faces 0 and 1, *neither* of them in vert 14's fan, so vert 7's
  first join reads a **pristine** entry and discards vert 14's winner
  outright. Treat the chain as a
  **consequence to be re-derived per fixture**, not a law: **never cache a
  vert's anchor, its entry, or the running donor across another vert's
  merge.** The whole rule lives in the re-read at each vert's turn (§3.1,
  point 2's warning is written for precisely this call site).

  > **Worked example (the 5×5 face grid, `[7, 8]` vs `[8, 7]`).** Take
  > `grid_5x5_faces`, whose 25 quads are built row-major, and dissolve the
  > two edge-adjacent interior verts 7 and 8. Vert 7's fan is fixture
  > faces `{0, 1, 5, 6}`, vert 8's is `{1, 2, 6, 7}`; either way the union
  > `{0, 1, 2, 5, 6, 7}` collapses to a single 10-gon with identical
  > counts. Both verts sit at a **middle** ring position in the face that
  > first reached them (§3.1's sub-rule), so their anchors are the
  > incoming perimeter edges `{1, 7}` and `{2, 8}` respectively, and on a
  > pristine cycle each anchor's entry is the **second-built** of its two
  > flanking faces: face 1 for `{1, 7}` (flanks 0 and 1), face 2 for
  > `{2, 8}` (flanks 1 and 2). But:
  >
  > - **Input `[7, 8]`.** Vert 7 goes first, on pristine cycles: anchor
  >   `{1, 7}`, entry **fixture face 1**, so the merged face `F` carries
  >   face 1's block. Now vert 8's turn. Its anchor is still `{2, 8}`, and
  >   `{2, 8}` has **exactly one** flank inside `F` — face 1 was absorbed;
  >   face 2 was not, and is **still standing**. So `{2, 8}` is a
  >   *perimeter edge* of `F`: constructing `F` appended a loop to it and
  >   dragged its entry onto that loop, displacing face 2. Entry is `F`;
  >   vert 8 donates `F`. **The 10-gon carries fixture face 1.** Note what
  >   did *not* happen: face 2 never died, so a reader who reaches for the
  >   removal rule concludes the entry is untouched, predicts face 2, and
  >   contradicts the oracle. The append is the whole story.
  > - **Input `[8, 7]`.** Vert 8 goes first, on pristine cycles: anchor
  >   `{2, 8}`, entry **fixture face 2**, so the merged face `G` carries
  >   face 2's block. Then vert 7's anchor `{1, 7}` has exactly one flank
  >   inside `G` (face 1 was absorbed, face 0 was not), so it too is a
  >   perimeter edge of `G`, its entry has been re-seated onto `G`, and
  >   vert 7 donates the running merge. **The 10-gon carries fixture face
  >   2** — and fixture face 1, the answer the other order gives, is one of
  >   the absorbed faces. The mechanism is the same append as above; that
  >   the displaced face happened to die here as well is incidental.
  >
  > Same mesh, same shape out, different surviving block. The A/B arms
  > `dissolve_verts_two_adjacent_interior_verts_face_cd_donor`, its
  > `..._reversed_input_order` contrast, and
  > `dissolve_verts_three_adjacent_interior_verts_chain_face_cd_donor`
  > (verts `[7, 8, 9]`, where vert 9's anchor `{3, 9}` is likewise a
  > perimeter edge of the running merge, so the chain does hold on that
  > fixture) assert the donor **by value** on both backends, so this is a
  > pinned contract, not an incidental observation.
  >
  > **Why "adjacent" is the wrong discriminant.** (Like the `[7, 8]` trace
  > above, this diagonal pair is A/B-pinned:
  > `dissolve_verts_interior_diagonal_pair_face_cd_donor_coincides_in_both_orders`
  > dissolves `[7, 14]` and `[14, 7]` and asserts the donor by value on both
  > backends — so every by-value statement below, including the coincidence
  > of the two orders, is an oracle-confirmed contract.) On the same
  > fixture, verts 7 and 14 share **no edge** — they are diagonal — but
  > their fans
  > (`{0, 1, 5, 6}` and `{6, 7, 11, 12}`) share **face 6**. That overlap
  > alone is enough to open the channel: dissolve `[7, 14]` and vert 7's
  > merge `F` swallows face 6, which puts vert 14's anchor `{8, 14}`
  > (flanked by face 6, absorbed, and face 7, not) on `F`'s perimeter —
  > so construction-append re-seats that edge's entry onto `F` and vert 14
  > donates `F`'s block, **face 1**, an entry no original face on `{8, 14}`
  > ever held. The later vert reads a *merge product*, not the mesh the
  > caller handed in, with no shared spoke anywhere in the configuration.
  > **Adjacency is not what opens the channel; fan overlap is.**
  >
  > What this pair does **not** show is a change of donor under reversal —
  > and it is worth being precise about why, because the temptation is to
  > assume overlap implies order-sensitivity. Reverse to `[14, 7]`: vert 14
  > goes first on a pristine `{8, 14}` and its product `G` carries the
  > second-built flank, face 7. Then vert 7's turn — and vert 7's anchor is
  > `{1, 7}`, flanked by faces **0 and 1**, *neither* of which is in vert
  > 14's fan. That is step 4's **last** branch: `{1, 7}`'s radial cycle was
  > never touched, its entry is still pristine, and vert 7's first join
  > donates **face 1** — discarding `G`'s winner, face 7. The chain then
  > carries face 1 through the rest of vert 7's sweep (every face vert 7
  > constructs has `{7, 8}` on its perimeter, so that edge's entry rides
  > the running merge rather than `G`), and the final union carries **face
  > 1** — the *same* answer `[7, 14]` gives. Both orders coincide here, for
  > the un-obvious reason that the reversed order's *later* vert reads a
  > **pristine** anchor that happens to name the very face the forward
  > order chains to.
  >
  > So **this** pair is an overlap example, not an order-observability
  > example. It is consistent with the qualifier above: **overlap is
  > necessary for order to be observable, not sufficient.**
  >
  > The coincidence is narrower than it looks, and it is worth stating
  > exactly, because both over- and under-generalising it will mislead the
  > next reader. What holds is a claim about **interior–interior**
  > diagonals on this fixture — two verts, each with a full four-face
  > interior fan, sharing exactly one face and no edge. For such a pair the
  > two orders are **asymmetric**: in one order the later vert's anchor
  > flanks the shared face and therefore *re-seats* onto the running merge
  > (the `[7, 14]` route), while in the other the later vert's anchor
  > flanks two faces the first vert never touched and therefore reads a
  > **pristine** entry (the `[14, 7]` route, step 4's last branch). They are
  > not the same mechanism at all. What makes the *answers* agree is a
  > coincidence of this row-major build order: the block the re-seating
  > route chains forward and the block the pristine route names happen to
  > be the same fixture face. Change the face build order and the two
  > routes come apart, even though the branch each order takes does not.
  >
  > **This pair is the last branch's only pin — guard it.** The `[14, 7]`
  > half of
  > `dissolve_verts_interior_diagonal_pair_face_cd_donor_coincides_in_both_orders`
  > is, across the whole suite, the sole A/B assertion that lands on step
  > 4's **last** branch ("neither flank inside any product"), where the
  > earlier vert's winner is **discarded** rather than chained. That makes
  > it the regression guard against the most natural wrong implementation:
  > one that caches the running donor (or the running merge product) across
  > verts and hands it to every later vert. Such an implementation answers
  > face 7 for `[14, 7]` — vert 14's own winner, carried forward — instead
  > of the pristine face 1 the oracle gives, and it reddens **only** this
  > arm; every other donor arm in the suite happens to take the re-seating
  > branch, where cached-donor and re-read-entry agree. If you are changing
  > the sweep, treat a failure here as "I cached something across a vert's
  > merge", not as a fixture quirk.
  >
  > **Diagonal does not mean order-blind.** Restricting the coincidence to
  > interior–interior pairs is not pedantry — a diagonal pair that is
  > **order-observable** exists on this very fixture. Take verts **1 and
  > 8**: opposite corners of face 1, no shared edge, so diagonal by the
  > same definition. Vert 1 sits on the top boundary, and its two boundary
  > spokes `{0, 1}` and `{1, 2}` are radial-1, so the sweep skips them
  > (§3.1) and its first qualifying spoke is the interior `{1, 7}`, whose
  > pristine entry is **face 1**. Then:
  >
  > - **`[1, 8]`.** Vert 1 goes first, donating **face 1**; its product
  >   covers `{0, 1}`. Vert 8's anchor `{2, 8}` (flanks 1 and 2) now has
  >   **exactly one** flank inside that product → step 4's second branch →
  >   re-seat → vert 8 donates the running merge. Final donor: **face 1**.
  > - **`[8, 1]`.** Vert 8 goes first on a pristine `{2, 8}`, donating
  >   **face 2**; its product covers `{1, 2, 6, 7}`. Vert 1's `{1, 7}`
  >   (flanks 0 and 1) now has exactly one flank inside that product →
  >   re-seat → vert 1 donates the running merge. Final donor: **face 2**.
  >
  > Different surviving block under reversal, with no shared spoke
  > anywhere: a diagonal, order-observable pin available on the existing
  > fixture. `dissolve_verts_diagonal_pair_face_cd_donor_is_order_observable`
  > in `bmesh-compat-tests/tests/op_dissolve_verts.rs` dissolves `[1, 8]`
  > and its reversed contrast `[8, 1]` and asserts both donors by value on
  > both backends. (The `[7, 8]` trace above remains the *adjacent*
  > order-observability contract; this one is the diagonal counterpart, and
  > neither subsumes the other.)
  >
  > The nearest existing coverage of the diagonal shape is
  > `vert_dissolve_helper_overlapping_fans_donor_reads_the_merged_face` — a
  > **loopmesh in-crate unit test**, not an A/B arm, exercising the §6.7
  > *helper* across two separate calls (4×4 grid, verts 5 then 10). It
  > shows a helper's second call reading the first call's merge product; it
  > does **not** pin this operator's within-call sweep, whose donor rule
  > (§6.3) differs from the helper's (§6.7).
  >
  > **Where the chain breaks.** The reversed diagonal above is one live
  > instance (vert 7's pristine anchor discards vert 14's winner); vert 8's
  > *other* spokes show the same break inside the *adjacent* pair, where it
  > is a near-miss rather than an actuality. `{8, 9}` is flanked by faces 2
  > and 7, **neither**
  > of which is in vert 7's fan `{0, 1, 5, 6}`. Vert 7's merge does not
  > touch that edge's radial cycle at all, so its entry is still a
  > pristine original face. Had the fixture's build order made `{8, 9}`
  > vert 8's anchor, `[7, 8]` would have donated an *original* face at
  > vert 8's turn and vert 7's winner would have been discarded. The
  > example above chains only because vert 8's anchor happens to be
  > `{2, 8}`, which does have a flank in vert 7's fan.

- **An entire connected island as input.** With every vert of a small closed
  mesh in the input, the joins run until two faces are left whose outlines are the
  same edges. Their union would have no outline, so that join is refused
  ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.3) and both faces stay for
  phase 4. That collapses the input verts one after another. The last collapse
  that finds the faces as triangles kills them, and a wire edge between two verts
  is left. On a tetrahedron and on a cube those are the last two input verts.

- **An input vert on a corner of the mesh boundary, `use_face_split =
  false`, `use_boundary_tear = false`.** Classified as edge-pair (if it
  has exactly two incident edges, one a boundary and one an interior)
  — phase 4 collapses it via the edge-collapse primitive. If the single
  incident face is a quad or larger, that face loses one corner and the
  boundary continues across `v`'s position as one edge instead of two.
  If the single incident face is a **triangle**, the collapse pushes it
  to a 2-gon and the primitive reaps it (§6.6): the triangle vanishes
  and a single edge is left between the two surviving neighbours
  (`−1 V, −2 E, −1 F`). This is the triangle-corner case the per-class
  table (§7) splits out.

- **An input vert that's a corner of the mesh boundary with more than
  two incident edges that still forms a single manifold fan,
  `use_face_split = false`, `use_boundary_tear = false`.** The canonical
  case is a vert with **one interior (radial-2) spoke and two boundary
  (radial-1) spokes** — a two-face fan (e.g. a body face plus a tab
  face) that opens onto the boundary. **The set-input operator dissolves
  this vert; it does not no-op.** It satisfies `BM_vert_is_manifold` (a
  boundary edge is permitted; only loose, radial-≥3, or a *third*
  boundary edge breaks the predicate — §3). Phase 3 joins the one
  interior spoke (fusing the fan's two faces into one boundary face),
  which demotes `v` to a 2-valence edge-pair on the boundary, and
  phase 4 collapses it. The merged boundary face loses one corner where
  `v` used to be; the boundary outline continues across `v`'s position
  as one edge instead of two. Net delta `−1 V, −k E, −(k−1) F` for a
  `k`-face fan (§7). This is the corrected behaviour — earlier
  descriptions that asserted a no-op here were wrong; BMesh's set-input
  form dissolves this vert.
  `use_boundary_tear` is *not* required to make such a vert dissolve;
  it is only needed for the deliberately destructive tear-and-leave-a-
  hole behaviour (§5).

  > **The delta above is the *set-input* form's, and only its.** The
  > single-vert helper `BM_vert_dissolve` routes the same vert through
  > its reserved-spoke schedule, whose boundary outcome is governed by
  > **§6.7's `R` rule** — not by `k`, and not by this row. It matches the
  > delta above **only when `R = 2`** (both reserved spokes are the fan's
  > boundary spokes), which the two-face fan of this bullet always
  > reaches, but a larger boundary fan usually does not. At `R = 1` with a
  > boundary `base` the helper stalls the fan at two faces and returns
  > `false`; with an interior `base` it merges the whole fan and **leaves
  > `v` standing** (returning `false` on a triangle fan, `true` on an
  > n-gon fan). Do not read this bullet as "the helper removes a boundary
  > fan vert at any `k`" — it does not, and its return value does not tell
  > you which happened (§6.7, [`../BMESH_API.md`](../BMESH_API.md) §5).

- **An input vert with more than one fan, or on an edge with three or more
  faces.** §3, *More than one fan*, gives the results, and §7 what the two
  pre-passes add. The single-vert helper refuses all of these verts, because
  `BM_vert_is_manifold` returns false.

- **Two faces of a fan that meet again away from the vert.** The join across their
  spoke can be refused (§6.3, *A refused spoke*). If they share an edge there and the
  outline is still one cycle, the join succeeds and the shared edge goes in the
  clean-up (§6.1).

- **A fan whose outline is already a face of the mesh.** On an interior fan the
  last join of phase 3 builds that outline. Phase 3 passes no double
  out-parameter (§6.3), so the join adopts the existing face: it kills the
  union it built and returns the other face
  ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.2). On a boundary fan the merged
  face still has `v` as a corner, so no face outside the fan duplicates it yet.
  The phase 4 collapse takes that corner off, and the duplicate-face kill
  removes the merged face (§6.6). Either way the existing face stays, and the
  mesh ends with one face fewer than the per-class table predicts.

  The single-vert helper `BM_vert_dissolve` → `BM_disk_dissolve` (§6.7), which
  [`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) uses, gives the same result on a boundary
  fan that it dissolves, and on an interior fan of three triangles. There too
  its collapse takes `v` off the merged face and kills it as a duplicate. On an
  interior fan of two faces, or of four or more, the helper's joins build the
  outline itself. They have the double reported and ignore the report, so both
  faces stay. The merged face has the donor's data by the rule of §6.7.

  The many-face join of §6.6 builds the outline first. If the split after it
  succeeds, the last join builds the outline again and the helper returns true. If
  the split refuses, the outline is built once and the helper returns false.
  Example: `[0, 1, 2]` and `[0, 2, 3, 1]` around vertex 0, beside a face
  `[1, 2, 3]`. Vertices 1 and 2 are neighbours on the merged triangle, so it is not
  split. Vertex 0 is gone, both triangles stay, and the helper returns false.

  A vertex that has only those two faces can be dissolved next. The set-input
  operator collapses it, which kills one of the two. The helper goes to the
  many-face join instead, which fails because every edge at the two faces is
  interior. It returns false and both faces stay.

- **Input vert whose customdata is non-trivial.** The vert's customdata
  is not interpolated onto any survivor — `v` is killed and its
  customdata is freed. Each join takes the merged face's per-face
  customdata from the stored radial entry (§6.3, *Which face gives its data*). The corners of
  the merged face keep their *own* per-loop customdata (they are the loops that
  lived on the source faces' outer perimeters and are not touched by the
  join). This is the "first-passed face wins" rule from
  [`../BMESH_API.md`](../BMESH_API.md) §5 (`BM_faces_join` / `_pair`),
  with the disk order of §3.1 fixing *which* face is first-passed.
  **This is the set-input form's rule only** — the single-vert helper's
  donor is the last-completed half (§6.7). When two input verts have
  **overlapping fans** (they share a face — with or without a shared
  edge), the entry the rule reads is the one standing at that vert's turn
  in the input array, and for the later vert that entry may already have
  been re-seated onto an earlier merge product rather than naming an
  original face — see the overlapping-fans bullet above for exactly when
  it has been, and when it has not.

- **`use_face_split = true` on a 3-fan vert where every face is already
  a triangle.** The pre-pass finds every face's corner count is 3 and
  skips the diagonal split. The downstream join behaves the same as
  without the pre-pass. This is the no-op-on-triangle property: setting
  `use_face_split` on a fully-triangulated mesh has zero effect.

- **`use_boundary_tear = true` on a vert with no boundary edges.** The
  pre-pass's marking condition (at least one boundary edge incident)
  fails and the vert is not marked. The default surgery proceeds as if
  `use_boundary_tear` were off.

- **`use_boundary_tear = true` on an edge-pair vert at the boundary.**
  The pre-pass's "not an edge-pair" condition fails — the vert isn't
  marked for tear. The default surgery handles it (edge collapse) and
  leaves a clean (non-torn) boundary. Callers wanting an
  edge-pair-corner tear must work around this restriction at a higher
  level (e.g. by adding a temporary third edge to the vert first).

---

## 9. Implementation pseudocode

A whole-of-operator outline. The four-phase structure is the same as
§6, with the pre-passes injected at the top.

```rust
fn dissolve_verts(mesh: &mut Mesh, params: DissolveVertsParams) {
    let verts: Vec<VertRef> = params.verts.iter().collect();

    // §3 / §4 — Pre-pass: n-gon corner diagonal split.
    if params.use_face_split {
        for &v in &verts {
            mark_vert(mesh, v, VERT_INPUT);
        }
        face_split_pre_pass(mesh, VERT_INPUT, /* delete_edges = */ false);
    }

    // §5 — Pre-pass: boundary tear (also re-runs the diagonal split
    // and then deletes the surrounding edges and faces).
    if params.use_boundary_tear {
        boundary_tear_pre_pass(mesh, &verts);
    }

    // §6.1 — Phase 1: seed GC bits, and kill the wire edges at every input
    // vert that has a face. A vert with no face keeps its wire edges, and
    // phase 4 collapses it if it has two (§3, Wire edges).
    for &v in &verts {
        mark_gc(mesh, v);
        let faces = faces_of_vert(mesh, v).collect::<Vec<_>>();
        for &f in &faces {
            // The whole perimeter, not only the corner at `v`.
            for l in loops_of_face(mesh, f) {
                mark_gc(mesh, vertex_of(l));
                mark_gc(mesh, edge_of(l));
            }
        }
        if faces.is_empty() {
            continue;
        }
        for e in disk_walk(mesh, v).collect::<Vec<_>>() {
            if is_wire(mesh, e) {
                kill_edge(mesh, e);
            }
        }
    }

    // §6.2 — Phase 2: snapshot edge-pair predicate before any joins.
    for &v in &verts {
        if is_edge_pair(mesh, v) {
            mark_edge_pair_pending(mesh, v);
        }
    }

    // §6.3 — Phase 3: join across the spokes of every non-edge-pair input vert.
    for &v in &verts {
        if is_edge_pair_pending(mesh, v) {
            continue;
        }
        // Disk order from the current anchor. The joins below change no disk.
        for e in edges_of_vert(mesh, v).collect::<Vec<_>>() {
            // Read now: earlier joins change the number of faces and the entry.
            // There is no test that the faces at `v` form one fan.
            if let Some((entry, partner)) = edge_loop_pair(mesh, e) {
                // `None` is a refusal. The next spoke is tried all the same.
                let _ = join_across(mesh, entry, partner);
            }
        }
    }

    // §6.4 — Phase 4: GC marked wire edges, collapse edge-pair verts, GC
    // marked isolated verts.
    for e in iter_all_edges(mesh).collect::<Vec<_>>() {
        if is_gc(mesh, e) && radial_is_empty(mesh, e) {
            kill_edge(mesh, e);
        }
    }
    for &v in &verts {
        // Fresh predicate, NOT the phase-2 flag. A boundary-fan corner
        // becomes a 2-valence edge-pair only after phase 3 fuses its one
        // interior spoke, so it qualifies here despite carrying no flag.
        // A vert with two wire edges and no face is collapsed here too.
        if is_edge_pair(mesh, v) {
            // §6.6 — collapse with both face kills enabled. A triangle
            // corner collapse reaps the resulting 2-gon and merges the
            // duplicate edge; a 4+-gon corner collapse loses a side, and
            // the face is killed if it then duplicates another. The edge
            // left takes the combined flags of v's two edges.
            let [first, second] = edges_at(mesh, v);
            combine_edge_flags(mesh, first, second);
            let edge_left = vert_collapse_edge(
                mesh,
                first_edge(mesh, v),
                v,
                /* delete                = */ true,
                /* kill_degenerate_faces = */ true,
                /* kill_duplicate_faces  = */ true,
            );
            if let Some(edge) = edge_left {
                hide_edge_at_hidden_vertex(mesh, edge);
            }
        }
    }
    for v in iter_all_verts(mesh).collect::<Vec<_>>() {
        if is_gc(mesh, v) && edge_count(mesh, v) == 0 {
            kill_vert(mesh, v);
        }
    }
}
```

The join of one spoke:

```rust
/// `entry` is the loop on the edge's radial entry and `partner` the other one.
fn join_across(mesh: &mut Mesh, entry: LoopRef, partner: LoopRef) -> Option<FaceRef> {
    let (first, second) = (face_of(mesh, entry), face_of(mesh, partner));
    if vertex_of(entry) == vertex_of(partner) {
        // Not undone if the join below is refused.
        loop_reverse(mesh, second);
    }
    // Refused if the outline is not one simple cycle. Kills both faces and leaves
    // the edges they shared as wire. Returns the double if there is one.
    faces_join(mesh, &[first, second], /* delete = */ false)
}
```

The two pre-pass helpers, in outline:

```rust
/// `mark` is a per-vertex operator flag, set on the verts to slice at.
fn face_split_pre_pass(mesh: &mut Mesh, mark: VertMark, delete_edges: bool) {
    let mut tear_targets = Vec::new();
    // Storage order, not the order of the operator's input (§4.1).
    for v in iter_all_verts(mesh) {
        if !is_marked(mesh, v, mark) || is_edge_pair(mesh, v) {
            continue;
        }
        for l in loops_of_vert(mesh, v) {
            // `face_of(l)` and its corner count are read here, after every
            // earlier split.
            if face_corner_count(mesh, face_of(l)) > 3
                && !is_marked(mesh, vertex_of(prev(l)), mark)
                && !is_marked(mesh, vertex_of(next(l)), mark)
            {
                // From `next(l)` to `prev(l)`: the input face keeps every
                // corner but `v`, and the new face is the triangle (§4.1).
                //
                // The `> 3` guard keeps the two corners from being adjacent.
                // They can still sit at one vertex, and the split then
                // refuses and the face is left as it is (§4.1).
                let _ = face_split(mesh, face_of(l), next(l), prev(l),
                                   /* reuse_existing_edge = */ true);
            }
        }
        if delete_edges {
            tear_targets.push(v);
        }
    }
    for v in tear_targets {
        while let Some(e) = first_edge(mesh, v) {
            kill_edge(mesh, e);
        }
    }
}

fn boundary_tear_pre_pass(mesh: &mut Mesh, verts: &[VertRef]) {
    // Per §5.2 — only verts that aren't edge-pairs AND have at least
    // one boundary edge incident.
    for &v in verts {
        if !is_edge_pair(mesh, v)
            && edges_of_vert(mesh, v).any(|e| is_boundary(mesh, e))
        {
            mark_vert(mesh, v, VERT_TEAR);
        }
    }
    face_split_pre_pass(mesh, VERT_TEAR, /* delete_edges = */ true);
}
```

The Euler-operator inventory the algorithm conceptually uses (per
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8):

- **The composed face join**, pairwise form (`BM_faces_join_pair`) — for
  the per-edge fan merge in phase 3, and for that only. The pairwise form
  is the many-input `BM_faces_join` called
  with two faces: a *boundary construction* (a fresh union face minted
  over the region's outer boundary) that here, in the non-deleting mode,
  kills the two source faces by name — see
  [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.2, §4.1.6 and §9.1, and
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9 ("Face
  join"). Nothing in dissolve-verts calls the many-input form with more
  than two faces; the fan merge is pairwise at every valence (§6.5).
- **SFME** (`BM_face_split`), with the reuse flag — for the n-gon corner
  diagonal drawn by
  the shared corner-splitting pre-pass routine, which both
  `use_face_split` and `use_boundary_tear` run (§4.1, §5.1).
- **JEKV** / **edge collapse** (`BM_vert_collapse_edge`, the degree-2
  join-edge-kill-vert of
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.2 — not
  the general JVKE of §8.5) — for the
  edge-pair branch of phase 4. Its contract for degenerate faces,
  duplicate edges and duplicate faces is §6.6; reaping a 2-gon internally
  uses **face kill** and **edge splice**, but these are subsumed by the
  collapse primitive and are not invoked directly by the operator.
- **Vertex kill** / **edge kill** — for the wire-edge and isolated-vert
  garbage collection in phases 1 and 4.

No SEMV, no edge-separate, no vertex-separate calls are needed. The only
loop-reverse is the one inside the pairwise join, for two faces that run the
same way along the spoke ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.5).
The operator is built entirely from the four primitives above.

---

## 10. Complexity

For a single input vert `v` with `k` incident edges and corner-count
sum `C = sum(n_i)` across the `k` incident faces, the per-vert cost is as
follows. The bounds take the valence of the surrounding verts as constant,
because a join also walks the disks of the verts on the two faces.

- Phase 1 (mark + wire-edge sweep): O(C + k).
- Phase 2 (edge-pair test): O(k).
- Phase 3 (up to `k` face joins): each `BM_faces_join_pair` walks both faces
  and builds a new union, so it is O(perimeter of the *current* merged face).
  That perimeter grows from O(n_0) to O(C), and every join walks it again. The
  total over the joins is O(k · C) in the worst case. A fan of `k` triangles
  reaches it, at O(k²).
- Phase 4 (per-vert participation in the GC sweeps): O(1) for the
  collapse branch, amortised O(1) for the per-edge / per-vert
  sweeps when factored across the whole operator's input.

Per-vert: O(k · C) in the worst case, which is O(C) where `k` is bounded.

For the operator as a whole over a `verts` input of size `V` with total
corner-count `C_total` across all incident faces:

- The four phases each scan the input once: O(V) outer iteration.
- The joins: O(J · C_total) in the worst case, for `J` joins over all the
  input verts. Where input verts share faces, a later vert's joins walk a face
  that earlier ones have already grown. If no two input verts share a face and
  their valence is bounded, the joins total O(C_total).
- Each active pre-pass walks every vert of the mesh to find the marked ones,
  O(mesh vertices), and its slices cost O(C_total), counting a face once for
  each input vert on it.
- The post-pass garbage collects are O(mesh size). The wire-edge sweep
  walks every edge of the mesh and the isolated-vert sweep every vert,
  testing the GC bit on each.

Total: O(J · C_total + V + mesh size) in the worst case.

No persistent allocations are introduced — the only working memory is
the input vert array, the GC bit set (a transient tool-flag layer), and
the per-vert constant-sized scratch arrays for the fan walk and
edge-pair-collapse arguments.

The dominant constant factor on practical inputs (say, dissolving the
20-valence centre vertex of a fan) is the customdata copy that
`BM_faces_join_pair` does on each merged loop; the topological surgery
itself is a fixed set of pointer reroutings per loop and is dwarfed by
the customdata cost.

---

## 11. Equivalence and testing

Two dissolve-verts implementations are considered compatible if, for
every operator-parameter tuple and every input mesh, the post-dissolve
meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Customdata identity on the merged face (set-input form).** Both
  implementations must pick *the same* source-face winner for the merged
  face's per-face customdata. For **this operator** the winner follows from the
  radial entry at each join (§6.3, *Which face gives its data*). Under the
  conditions of the set-input donor rule there, it is the
  **radial entry face of the first radial-2 spoke in disk order from
  `v.e`**. Read the entry, don't derive it from build order. On a freshly
  built mesh the entry reads as the loop of the second-built of the two faces
  flanking that spoke; once this operator has killed a face, it does
  not. Two A/B arms pin both halves of the rule:
  `dissolve_verts_face_cd_identity_disk_walk_first_wins` (interior fan,
  radial-2 anchor — on `grid_3x3` the winner is fixture face 1, not face
  0) and `dissolve_verts_boundary_fan_face_cd_identity_single_corner`
  (boundary fan, **radial-1 anchor** — on
  `hexagon_with_two_triangle_tabs` corner vert 0 the anchor is the
  hexagon's boundary closing edge, so the shorthand "the face on
  `(v.e).l`" would predict face 0, and the correct rule and BMesh both
  say **face 1** — the arm asserts the surviving blocks **by value**, so
  it *refutes* the shorthand rather than merely showing two backends
  agreeing). The high-valence arm
  `dissolve_verts_high_valence_fan_face_cd_donor_bmop` extends the same
  rule to `disk_fan(5)` / `disk_fan(6)`, where the sweep's chaining is
  actually exercised: the anchor is radial-2 and the donor is fixture
  **face 1** on both.
- **Customdata identity on the merged face (single-vert helper).** The
  helper is a *separate* contract with a *different* winner — the
  last-completed half's block (§6.7) — and must be A/B-tested against
  its own oracle. On `grid_3x3` the helper's winner is fixture face 3;
  on the `disk_fan(5)` apex it is fixture face 4, and on `disk_fan(6)`
  it is fixture face 4. **An A/B test must not cross the streams**:
  comparing a set-input implementation against the helper's oracle (or
  vice versa) reports a divergence that is an artefact of the mismatched
  entry points, not a parity bug. The distinguishing evidence that a
  test is mis-oracled rather than the implementation being wrong: the
  topology matches exactly and *only* the per-face layer differs, on a
  fan with **no** weld, **no** degenerate face, and **no** boundary —
  the two schedules are the sole remaining degree of freedom. Test the
  helper on **higher-valence fans (5-, 6-spoke), not just valence 4**.
  A valence-4 fan under-discriminates for a precise reason, and it is
  *not* that the halves are singletons — they are not (on `grid_3x3`
  half A = `{f0, f2}` and half B = `{f1, f3}`, two faces each, §6.7).
  It is that each half needs exactly **one** join, so a half's internal
  *chaining* is never exercised, and any schedule that merges the same
  two pairs in the same order lands on the same winner however it
  chains. Push to `disk_fan(5)` / `disk_fan(6)` and a half needs two or
  three joins, which separates the schedules — that is the cheapest
  input that does.
- **The single-vert helper on a boundary fan — vary the BUILD ORDER, not
  just `k`.** The outcome is indexed by `R` (§6.7's boundary-fan rule), and
  `R` is decided by the disk order, which is decided by the order the
  fixture's faces were built. A test suite that only grows `k` on one build
  order tests **one** row of the `R` table and will silently accept an
  implementation that gets the other three wrong. Six arms cover it, and
  every one of them **reads the fan's disk order back from the oracle**
  before asserting anything:
  `vert_dissolve_helper_boundary_fan_two_reserved_boundary_spokes_donor`
  (`hexagon_with_two_triangle_tabs` corner 0 — `R = 2` on a two-face fan)
  and `vert_dissolve_helper_boundary_fan_no_keep_spoke_donor`
  (`open_disk_fan(2)` — no keep spoke); then, at `k ≥ 3`,
  `vert_dissolve_helper_boundary_fan_both_reserved_boundary_dissolves_cleanly`
  (`R = 2`, clean, `true`),
  `vert_dissolve_helper_boundary_fan_base_boundary_keep_interior_stalls_at_two_faces`
  (`R = 1` boundary base — stalls at 2 faces, `false`),
  `vert_dissolve_helper_boundary_fan_base_interior_merges_all_and_returns_false`
  (base interior, triangle fan — the whole fan merged into one face, here a
  `(k+2)`-gon because the fan is all triangles; vert survives; `false`)
  and
  `vert_dissolve_helper_boundary_fan_ngon_first_face_returns_true_without_removing_the_vert`
  (base interior, quad fan — the *same end state*: whole fan merged, into an
  octagon this time, vert surviving — but `true`).
- **Assert the return value AND the vert's survival separately.** They are
  independent (§6.7): the helper returns `true` on a boundary quad fan it
  did not dissolve, and `false` on a boundary triangle fan it destroyed. A
  test that checks only one of the two passes on a backend that gets the
  other backwards.
- **Customdata identity on collapsed edges.** The edge that survives
  after an edge collapse (§6.6) keeps the customdata of whichever of
  the two input edges was the "kept" side of the collapse. Pinning
  this requires per-edge customdata in the test fixture. When the
  collapse also reaps a degenerate triangle (the triangle-corner case),
  the *reaped* 2-gon's per-face customdata is **freed, not interpolated
  onto any survivor** — the face simply ceases to exist, exactly as if
  it had been killed directly. The triangle's third edge is spliced into the
  moved edge and deleted, and gives it neither customdata nor flags. The edge
  left is the moved edge with its own customdata. In this operator its flags are
  combined from the removed vertex's two edges (§6.6). An A/B
  test that pins per-face / per-edge attributes around a triangle
  corner being dissolved will catch implementations that interpolate
  the reaped face's data, keep the 2-gon alive, or pick the wrong
  surviving edge.

- **No sub-triangle face survives a collapse.** This is a hard
  invariant, not a tolerance: a compatible implementation must reap the
  degenerate face during the collapse (§6.6), yielding `V=2, E=1, F=0`
  for a lone triangle corner — *not* the `V=2, E=2, F=1` an
  unreaped 2-gon would leave. The duplicate-edge splice and the subsequent
  reaping are both part of the collapse primitive's
  contract; an implementation that omits either diverges on topology
  (face count, edge count), which the canonical comparison catches even
  without per-element attribute pinning. This applies equally to every
  dissolve mode that collapses a 2-valence vert on a triangle
  (dissolve-edges `use_verts`, dissolve-limit, dissolve-degenerate),
  since they share the same primitive (§6.6, §12).
- **Iteration order of the input vert set.** The order can change the final
  mesh, so an implementation must process the verts in the order given. It can
  decide which verts stay (§3: the wire edges, and two corners of a lone
  triangle), which face the merged face takes its customdata from, and which
  edge is left when two collapses meet (§8). A/B tests must pass the input
  verts in the same order to both sides.
- **Iteration order of edges at a vert.** Phase 3 walks each input
  vert's edges and joins via each in turn, in disk-cycle order starting
  at the disk anchor `v.e` and stepping "next" (§3.1). This
  is not free-floating runtime state: `v.e` is the earliest-attached
  **surviving** incident edge at `v`, and the "next" direction visits the
  surviving incident edges in creation order ("Disk order is build
  order", §3.1), unless an operation has set the anchor directly
  ([`../BMESH_API.md`](../BMESH_API.md) §7). Pinning this is
  therefore the same as pinning the fixture's element-creation order;
  matching the build order on both A/B sides makes the disk order — and
  hence the customdata winner above — line up. The merged-face
  customdata winner is *not* a non-reproducible artifact: it is a
  deterministic function of topology plus that build order.

Strong A/B cases to cover (built on the fixtures in
`bmesh-compat-tests/src/fixtures.rs`):

- **Grid-centre interior vert, default parameters.** Dissolve the 4-valence
  centre of `Fixture::grid_3x3()`. Four manifold quads merge into one
  octagonal n-gon (8 corners — the perimeter of the original
  3x3 grid). This is the canonical manifold-interior case.
- **High-valence apex fan, both entry points, per-face customdata.**
  `Fixture::disk_fan(5)` and `Fixture::disk_fan(6)` with a distinct
  per-face value on every triangle, dissolving the apex. Run **two**
  symmetric arms — one through the set-input BMOP, one through the
  single-vert helper — because a valence-4 fan pins neither schedule's
  chaining (see the two customdata bullets above):
  - *Set-input* (`dissolve_verts_high_valence_fan_face_cd_donor_bmop`):
    the anchor is radial-2, so the first join fires on it and the donor
    is fixture **face 1** on both fans — carried unchanged through the
    single-pass chain. This is the direct evidence that the BMOP's chain
    keeps the **first** join's donor at valence > 4, and not just that
    it happens to agree on a 4-fan.
  - *Helper* (`vert_dissolve_helper_high_valence_fan_merged_face_cd_donor`):
    the donor is the last-completed half — fixture **face 4** on both
    fans (§6.7).

  The pair is the symmetric pin. Pinning only one of them is how a
  wrong-but-internally-consistent donor rule survives: the 4-fan agrees
  with almost anything.
- **Grid-centre interior vert, `use_face_split = true`.** Same fixture,
  but the pre-pass slices each surrounding quad with a diagonal first;
  the merged face is a quad and each source quad leaves an extra
  triangle behind. Pins the `use_face_split` path.
- **Two slices on one face.** `Fixture::hexagon_in_quad_ring()` with
  hexagon corners 0 and 3 as input and `use_face_split = true`, and
  `Fixture::hexagon_with_two_triangle_tabs()` with the same corners and
  `use_boundary_tear = true`. Both keep the face `[1, 2, 4, 5]` (§4.1).
- **Selection after a slice.** The same fixtures with every face selected
  and corner 0 as input. Compare each face's selection by its corner set:
  a count of selected faces can match when the wrong part is selected.
  `Fixture::quad_with_triangles_touching_opposite_corners()` with inputs
  `[0, 2]` and `[2, 0]` covers the visiting order (§4.1).
- **First corner after two slices.**
  `Fixture::pentagon_with_triangles_touching_corners_0_and_2()` with inputs
  `[0, 2]` and `[2, 0]`. The canonical form rotates each face, so read the
  first corner directly. It is vertex 4 for both (§4.1).
- **A diagonal that already exists.** `Fixture::hexagon_in_quad_ring()` with a
  raised triangle on corners 5 and 1, and corner 0 as input. Compare the edge
  count: a parallel edge changes no face's corners.
- **Isolated vert.** A mesh with a single isolated vertex, plus one or more
  unrelated isolated verts. Dissolve the lone vert.
  Pins the isolated-vert branch of phase 4.
- **Wire-only vert.** One, two and three wire edges at the input vert, and two
  whose far ends an edge already joins, wire or with a face. Give the two edges
  different flags and custom data. Add a chain with several input verts, and the
  two input orders of §3's example. The oracle must be the set-input operator,
  not the single-vert helper (§3).
- **Wire edges beside faces.** A wire edge at an edge-pair corner, an interior
  fan, a boundary fan and a bowtie vert, and one that joins an input vert with a
  face to an input vert without one (§6.1).
- **A shared edge away from the vert.** The two quads of §6.1, with and without
  the wire edge `{1, 5}`.
- **A neighbour of a torn vert.** The three examples of §5.1, with
  `use_boundary_tear = true`.
- **Bowtie corner vert.** `Fixture::bowtie()`'s vertex 2 (§3). This cannot show
  whether a longer fan at such a vert is joined.
- **Fans that meet only at the vert.** `Fixture::pinch_two_umbrellas(2, 1)`,
  `(2, 2)` and `(3, 1)`, a closed fan beside open ones, and an edge with three or
  more faces, with the two build orders of §3's example.
- **Refused joins.** The pair of §6.3 in both build orders, and its fans. Compare
  each face's winding. A corner set does not show a reversed face.
- **The storage slot.** Fans of three to eight faces with another face after
  them in the mesh. Compare the faces in storage order.
- **Two parts that meet, and an original face that holds the entry against a union.** The
  fans of §6.3 built in the order given there, with a value of its own on each face.
- **Bowtie corner vert, `use_boundary_tear = true`.** The same vert has four
  boundary edges, so it is torn: `−1 V, −4 E, −2 F`. The edges `{0, 1}` and
  `{3, 4}` are left as wire (§7).
- **Boundary manifold-fan corner vert.**
  `Fixture::hexagon_with_two_triangle_tabs()`'s corner verts 0 and 2 —
  each a two-face fan (hexagon body + one triangle tab) that opens onto
  the boundary with one interior radial-2 spoke and two boundary spokes.
  The operator must **dissolve** these verts (it is *not* a no-op):
  phase 3 fuses the tab into the hexagon across the interior spoke, then
  phase 4 collapses the now-2-valence corner across the boundary.
  Dissolving both `{0, 2}` reduces the mesh to a single hexagon
  (`8 V, 10 E, 3 F → 6 V, 6 E, 1 F`). This is the **contrast partner**
  of the bowtie: same "boundary corner with >2 incident
  edges" shape, but with an interior bridging edge present, which is
  what makes it dissolvable. Pins the corrected §3 / §7 / §8 boundary-
  fan classification; an implementation that gates the surgery on an
  up-front `BM_vert_is_manifold`-style "has a boundary edge → refuse"
  check leaves both corner verts alive (`8 V, 8 E, 1 F`) and diverges
  here.
- **Two grid centres with *disjoint fans*.** A grid large enough that two
  selected interior verts share **no face** — on `grid_5x5_faces`, verts
  **7 and 21** (the pair the tests use) qualify; on a 3×3-face grid *no*
  pair of interior verts does (any two of them share a quad), so the
  fixture must be sized for it. Both fans merge independently and neither
  donor is disturbed. Pins the multi-vert case where the surgeries are
  genuinely disjoint — the case of §8 in which input order does not change the donor.
  (Verts that merely fail to *share an edge* are **not** enough: diagonal
  neighbours still share a quad, so the later vert's donor is read through
  the earlier merge product rather than off the original mesh. Whether
  that changes the *value* is a per-fixture derivation — see §8.)
- **Edge-pair vert on an open strip boundary.** A pair of adjacent
  quads where the shared edge's far end has a vert with exactly two
  incident edges (one of which is a boundary edge). Dissolve that
  vert: the two boundary edges merge into one and the quad loses one
  corner (4 → 3 sides, still valid; no face reaped). Pins the
  4+-sided edge-pair-collapse branch of phase 4 (§6.6, top table row).
- **Edge-pair vert on a triangle corner.** A vert with exactly two
  incident edges sitting on the corner of a single triangle (so the
  collapse pushes that triangle below 3 sides). Dissolve that vert:
  the triangle is reaped to nothing and the redundant duplicate edge is
  spliced away, leaving a single edge between the two surviving
  neighbours — `V=2, E=1, F=0`. Pins the **degenerate-face-reaping**
  branch of §6.6; an implementation lacking the reaping leaves a
  `V=2, E=2, F=1` 2-gon and diverges here. (This is the case the
  multi-face quad → triangle variant does *not* reach, because it never
  bottoms out below 3 sides.)
- **Manifold interior vert with `use_boundary_tear = true`.** Same as
  the grid centre, but with the tear flag on. The flag should *not*
  trigger because the vert has no boundary edges; the surgery
  proceeds as if the flag were off. Pins the "no-op tear" classification
  of §5.2.
- **Boundary vert with `use_boundary_tear = true`.** An open-strip
  fixture with the corner-most boundary vert as input and the tear
  flag on. The corner's surrounding face is destroyed and replaced by
  wire stubs along the surviving boundary edges. Pins the actual
  tear path.

---

## 12. Sequencing in the dissolve family

The dissolve-verts operator is the simplest of three dissolve operators.
Dissolve-edges shares its pairwise join and its GC-bit cleanup, and
dissolve-faces shares neither:

- **dissolve-verts** (this document) — input is a vert set; the
  operator joins across each spoke of an input vert that has exactly two
  loops at its turn, in disk order (§6.3).
- **dissolve-edges** ([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md)) — input is an edge set; the operator joins the
  face on each side of every input edge (each edge invokes
  `BM_faces_join_pair` once), with an optional `use_verts` flag that
  cascades into vert collapses at the now-edge-pair verts that
  result from the edge dissolves. Those cascade collapses use the
  **same edge-collapse primitive** as phase 4 here, including its
  degenerate-face-reaping contract (§6.6) — a `use_verts` collapse that
  lands on a triangle corner reaps the 2-gon exactly as documented
  there. The GC-bit cleanup pattern is the same too. The angle-threshold and
  chain-tracking machinery dissolve-edges adds is not part of
  dissolve-verts.
- **dissolve-faces** ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md)) — input
  is a face set; the operator walks each selected face's "manifold
  island" of selected neighbours, joins each island into one face via
  `BM_faces_join` (the **many-input** form), and — under `use_verts` —
  runs a post-pass driven by a **mesh-wide pre-merge snapshot** of the
  edge-pair predicate: every vert that was *not* an edge-pair before the
  operator started but is one after the merges is collapsed,
  unconditionally and with no angle gate, chain-walk, or T-junction
  filter ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §6.1). The island walk
  is a distinct algorithm, and the **GC-bit cleanup pattern does *not*
  reappear**: the many-input join collects and kills the region's
  interior edges and buried verts itself, and the input faces die as
  collateral of those kills, so there is no GC bit to seed and no
  wire/isolated sweep to run ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md)
  §4.1.2, §12). **Note the donor
  consequence:** because the merge is the n-input join, its per-face
  customdata donor is `faces[0]` — the first face of the array the island
  walk hands over — and **not** any edge's radial entry. The entry-reseat
  donor rule of §6.3 is a statement about the *pairwise* join and does
  not govern this operator (§6.3, bound 2).

The dissolve-edges chapter links back to §6 here for the pairwise join, the
GC sweep and the collapse without re-defining them.
