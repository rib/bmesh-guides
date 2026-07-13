# Dissolve Verts

This document describes the **dissolve-verts** operation in detail: the
"remove every input vertex and re-stitch the surrounding faces back into
one face per fan" tool. It is the simplest member of the dissolve family
and the foundation the other two — dissolve-edges and dissolve-faces —
reuse the same fan-merge machinery for.

Dissolve-verts is, in BMesh's operator taxonomy, a *destructive
selection-driven local merge*: a set of vertices in, the same mesh minus
those vertices out, with the faces that touched each dissolved vertex
merged into one *per topologically-connected fan of faces around the
vert*. The operator preserves the surrounding silhouette of the mesh
wherever possible — every edge that was on the mesh's outline before is
still on it after — and only re-stitches the *interior* fans.

For the single-vertex convenience entry point (`BM_vert_dissolve`),
see [`../BMESH_API.md`](../BMESH_API.md) §5 — that helper handles one
vertex at a time with no parameters and is *conceptually* the same
repair, but it is **not the same algorithm**, and the difference is
observable. Two wrinkles matter:

- **(a) The helper sequences its fan joins differently, and therefore
  lands on a different per-face customdata donor.** Both forms merge
  the fan out of the same pairwise join primitive, and both take each
  individual join's per-face attributes from the same place (the face
  on the joined edge's radial entry — §6.3). But the set-input form
  sweeps the vert's spokes in one pass and chains every join onto the
  *running* merged face, whereas the helper reserves two spokes,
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

Wrinkle (a) is not academic: the per-vert coarsening step of
[`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) dissolves *through the helper*, so
its merged faces inherit by the helper's rule (§6.7), not by this
operator's (§6.3).

For the higher-level helpers this operator shares structural plumbing
with — dissolve-edges and dissolve-faces (the other two destructive
local merges) — see [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) and
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md). The shared **fan walk** and
**garbage-collect** concepts are introduced here, in §3 and §6
respectively, and are reused there without duplication.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | vert set | (required) | The input vertices. Each is processed independently in iteration order. |
| `use_face_split` | bool | `false` | Pre-pass: before any vert is removed, draw a diagonal across every n-gon (`n ≥ 4`) the vert sits on, separating the vert into a corner of a triangle. See §4. |
| `use_boundary_tear` | bool | `false` | Pre-pass: for any input vert on a mesh boundary (i.e. with at least one boundary edge), tear the surrounding faces apart and then kill them, leaving the boundary itself as wire stubs. See §5. |

The operator emits no output buffers. Its visible effect is the absence
of the input verts (each killed, along with the loops, edges, and faces
the surgery freed); the surviving faces and edges retain their pre-call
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
form runs the same dispatch *per input vert* with the pre-passes layered
on, plus the post-pass garbage collection that ties the per-vert results
into a single consistent mesh state.

---

## 3. Pre-dissolve classification of an input vert

Before the surgery happens, each input vert is classified by the shape
of its incident topology — that classification determines which Euler
operators the surgery resolves to. The four classes are:

| Class | Condition on `v` | Outcome |
|---|---|---|
| **Isolated** | No incident edges (`v.e == None`). | Vertex is killed outright. The mesh otherwise unchanged. |
| **Wire-only** | One or more incident edges, all of them wire (each edge's radial cycle is empty, see [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2). | Every wire edge incident at `v` is killed (unconditionally — see §9 phase 1); then `v` is killed by the isolated-vert sweep. The other endpoints of those wire edges survive. (The single-vert helper `BM_vert_dissolve` differs here: for a 2-valence *wire*-edge-pair it *collapses* the two wire edges into one rather than killing both — see [`../BMESH_API.md`](../BMESH_API.md) §5. The set-input operator does not, because its phase-1 wire-kill runs before the edge-pair collapse phase can fire, so the vert is already edge-less by then.) |
| **Edge-pair on a face boundary** | Exactly two incident edges, and the two edges together bound a single face. This is the "vert sitting on the edge of an open patch" case. | The vert is removed via an edge-collapse (`BM_vert_collapse_edge`); the two edges merge into one, the face loses one corner. |
| **Manifold fan** | `v`'s incident faces form a single topologically-connected fan — every face reachable from every other by stepping across a shared interior (radial-2) edge of `v`, with no edge of `v` having radial length ≥ 3, and at most two of `v`'s edges being boundary edges (radial length 1). `BM_vert_is_manifold(v)` returns true. This **includes** boundary fans: a fan whose two outermost spokes are boundary edges and whose interior spokes are radial-2 still satisfies the manifold predicate, because a single-face-user (boundary) edge is permitted — only a loose edge, a radial-≥3 edge, or a *third* boundary edge breaks it (see [`../BMESH_API.md`](../BMESH_API.md) §6, `BM_vert_is_manifold`). | The fan's interior (radial-2) spokes are joined pairwise, merging the fan's faces into one face. For a **fully-interior** fan (no boundary edge) this consumes every spoke and `v` along with them — `−1 V, −k E, −(k−1) F`. For a **boundary** fan (two boundary spokes), the joins consume only the `k−1` interior spokes; afterwards `v` is left with exactly its two boundary spokes, i.e. it is now a 2-valence edge-pair on the boundary, and a final edge-collapse removes it (§7). This is the main case the operator exists to handle. |
| **Multi-fan / non-manifold** | The disk cycle of `v` does **not** reduce to a single fan: either two or more face-fans meet at `v` with no interior edge bridging them (a bowtie — two faces sharing only the vert), or some incident edge has radial length ≥ 3 (a T-junction / book spine), or `v` has three or more boundary edges. In all of these `BM_vert_is_manifold(v)` returns false and `v` is not solely wire-only. | **No-op for this vert.** No incident edge join reduces `v` to an edge-pair (bowtie: every spoke is a boundary, so no radial-2 join fires; T-junction: the radial-≥3 spoke has no loop-*pair* to join and the boundary spokes don't either), so neither the fan-join phase nor the edge-collapse phase touches `v`. It survives. The distinction from the boundary *fan* row above is precise: a boundary fan has **at least one** interior radial-2 edge bridging its faces (so a join can fire and demote `v` to an edge-pair); a bowtie has **zero** such bridging edges, so nothing fires. |

This table is a *descriptive* classification — it names the four shapes
of incident topology and the outcome each one earns. The single-vertex
helper `BM_vert_dissolve` computes the class explicitly (it calls
`BM_vert_is_manifold` and the edge-count predicates, then dispatches —
see [`../BMESH_API.md`](../BMESH_API.md) §5). The **set-input form does
not classify by `BM_vert_is_manifold` at all.** It realises the same
outcomes through a pair of unconditional, predicate-driven phases (§6):

- **Phase 3** joins every *radial-2* (interior) edge of every
  non-edge-pair input vert. Boundary edges (radial-1) and radial-≥3
  edges have no loop-*pair* to join, so they are silently skipped; only
  interior spokes fuse their two faces.
- **Phase 4** re-tests `BM_vert_is_edge_pair` on each input vert *after*
  the joins and collapses any that are now 2-valence.

The two phases compose to produce exactly the per-class outcomes in the
table. The boundary-fan row is the case where this matters most: its one
interior spoke is joined in phase 3 (merging the fan into a single
boundary face), which leaves `v` holding only its two boundary spokes,
so phase 4's `BM_vert_is_edge_pair` test — which was *false* before the
join (3 incident edges) — now reports *true*, and the collapse fires.
The bowtie and T-junction no-op precisely because neither phase ever
fires on them: phase 3 finds no joinable interior spoke, so phase 4
still sees a non-edge-pair vert and skips it. **It is therefore wrong to
gate the set-input surgery on a `BM_vert_is_manifold` check up front** —
doing so would incorrectly no-op the boundary fan, which BMesh dissolves.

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
   two becomes `v.e`: the *incoming* perimeter edge of that face wins.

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
    // the surgery kills wire edges before phase 3 ever walks a fan, so in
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
on the start face. The first element of the returned list — the face
carrying `(v.e).l` — is the customdata winner the set-input surgery
reproduces (§6.3), **and only because this fan is interior**: on a
boundary fan the anchor can be a radial-1 spoke that the surgery skips,
and the shorthand mispredicts. §6.3 states the rule with its qualifier;
use that one.

**Disk order is build order — and stays that way.** A vert's disk cycle
is a circular linked list; each new incident edge is spliced in *behind
the existing anchor*, and the anchor `v.e` is left untouched once set.
When the anchor edge is **removed**, the anchor re-seats *forward* onto
its disk successor. So `v.e` is always the **earliest-attached surviving**
incident edge, and stepping the disk in the "next" direction from `v.e`
visits the incident edges in attachment order restricted to the
survivors — a standing invariant, not a pristine-mesh reading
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

For a vert `vk` that the face introduces and that is *interior* to the
ring (`1 ≤ k ≤ n−1`, i.e. not the ring's seam vertex `v0`), its two
perimeter edges on this face are the **incoming** edge `v(k−1)–vk` and
the **outgoing** edge `vk–v(k+1)`. The incoming edge is created at
sweep step `k`; the outgoing edge at step `k+1` — so **the incoming
edge `v(k−1)–vk` is created first**. If `vk` had no prior incident edge
(this face is the first to reach it), the incoming edge becomes the disk
anchor `v.e`, and the outgoing edge — created one step later — splices in
behind the anchor without displacing it. **Net result: `v.e` is the
incoming perimeter edge `v(k−1)–vk` of the first face built at `vk`.**
(For the ring's seam vertex `v0`, the same machinery makes the
*closing* edge `v(n−1)–v0` the anchor, since it is created at step 1
before the opening edge `v0–v1` at step 2.) This is the rule the §6.3
worked example below derives `v.e` from — no guessing, no "e.g.".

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
precondition rejects both; the set-input form needs no explicit rejection
because its interior-spoke joins simply never fire on these shapes (§3).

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
(`BM_vert_is_edge_pair(v) == false`), and for every face `f` incident at
`v` whose corner count is `> 3`:

- Find `f`'s loop at `v`. Its `prev` and `next` loops are at the two
  perimeter vertices adjacent to `v` along `f`'s boundary; call them
  `v_prev` and `v_next`.
- If **neither** `v_prev` nor `v_next` is itself an input vert (both
  will survive the dissolve), split `f` along the diagonal `v_prev –
  v_next` using SFME ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §8.3). The result is two faces: a triangle `(v_prev, v, v_next)`
  containing `v` as its sole input corner, and an `(n−1)`-gon containing
  the rest of `f`'s perimeter.

The skip when either of `v_prev` / `v_next` is *also* an input vert is
deliberate: if both endpoints of the diagonal will be dissolved next,
adding the diagonal is wasted work, and worse, it would leave the
adjacent n-gon as a temporary state the surgery has to walk through.
The pre-pass conservatively skips such cases.

### 4.2 Effect on the surgery

After the pre-pass, every input vert that wasn't already an edge-pair is
now ringed by triangle-sized fan slices. The downstream fan-walk + join
step (§5) merges the `k` triangles back into one face — the *same* face
the n-gons would have merged into, except that all `n_i − 3` "extra"
corners per source n-gon (the corners that didn't touch `v`) are now
shared between the surviving `(n_i − 1)`-gon and the merged face, rather
than dragged into the merged face directly.

The user-visible difference, after the full operator runs, is:

- **Without `use_face_split`:** the merged face's corner count is
  `sum_i(n_i) − 2k` (every source face contributes `n_i − 2` corners
  to the union, where 2 corners come from the spoke joints). For `v` at
  a 4-fan of pentagons, the merged face would be a 12-gon.
- **With `use_face_split`:** the merged face's corner count is **`k`**.
  Each source face has been cut down to a triangle at `v`, so the merged
  face is exactly the ring of the `k` diagonals — one per source face —
  and a `k`-face fan therefore merges into a `k`-gon. (Count it: the `k`
  triangles have `3k` corner slots. `k` of them are at `v` and the merge
  swallows them. The other `2k` are the diagonals' endpoints, and each
  such endpoint is shared by two adjacent triangles — so they account for
  `2k / 2 = k` *distinct* surviving corners.) For `v` at
  a 4-fan of pentagons, the merged face is a **quad**; each surviving
  source pentagon becomes a separate quad (the `(n−1)`-gon left
  outside the triangle the diagonal cut off).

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
manifold-fan path (§3), and on a **two-face** boundary fan that path
reaches the same clean outcome. On a **`k ≥ 3`** boundary fan it can
instead merge the fan and then **fail**, returning false with the vertex
still in place and the mesh already altered — see §6.7's "Boundary fans"
subsection, which derives the two-face case and marks the rest
**uncharacterised**. So "only a *genuinely* non-manifold boundary shape
makes the helper return false" is **false**: a perfectly manifold
three-face boundary fan makes it return false too. The set-input form has
no such failure mode.

`use_boundary_tear` exists for the opposite intent: when the caller does
**not** want the surface repaired but wants the dissolve site *torn
open*. It tells the BMOP form "if the input vert touches a boundary,
don't repair — kill the faces that touched the vert and leave wire-edge
stubs in their place." It is a deliberately destructive alternative to
the default repair, not a prerequisite for boundary verts to dissolve.

### 5.1 What the pre-pass does

For every input vert `v` whose edge count is **not** exactly 2
(`BM_vert_is_edge_pair(v) == false`) and which has at least one
**boundary edge** incident (an edge `e` with radial length 1, where
`BM_edge_is_boundary(e)` returns true):

- Run the n-gon diagonal pre-pass of `use_face_split` on `v` (so the
  surrounding n-gons are pre-triangulated at the corner; this gives the
  tear a clean termination).
- Then, kill every edge incident at `v` *and* every face those edges
  belonged to. The cleanup leaves a "hole" in the mesh: the perimeter
  vertices of the destroyed faces survive, but the faces and the spoke
  edges that bounded them are gone, and the surviving perimeter edges
  on those faces become wire (radial = 0).

Concretely the tear reuses **the same corner-splitting pre-pass routine
`use_face_split` runs**, in its *edge-deleting* mode: one pass that
performs the diagonal-split phase and then the destroy-everything phase
over the same target set. (The pseudocode of §9 models this as one
`face_split_pre_pass` with a `delete_edges` switch.)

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
order matters because the face-split pre-pass changes which verts are
edge-pairs (it does not introduce edge-pairs, but it can change the
shape of the face the tear walks across).

---

## 6. Topology surgery

After the optional pre-passes, the operator runs three sequential
phases over the input vert set, each across every input vert before
moving to the next phase:

### 6.1 Phase 1 — kill wire edges and seed the garbage-collect bits

For every input vert `v`:

- Walk each loop of `v` and mark every loop's vert and edge with the
  **garbage-collect bit** (a transient tool-flag, see
  [`../BMESH.md`](../BMESH.md) §7). The marked elements are candidates
  for cleanup after the join phase: they're the elements that lived on
  the faces adjacent to `v` and might end up orphaned (wire edges,
  isolated verts) once the faces around `v` are merged.
- Walk `v`'s disk cycle and **kill every wire edge** (`BM_edge_is_wire`
  returns true: radial cycle is empty) the walk encounters. Wire edges
  at an input vert cannot participate in any face join — they have no
  faces to join — so deleting them up front simplifies phase 2.

The garbage-collect bit is what makes the cleanup pass (§6.4)
conservative: the operator only deletes elements that *it itself*
flagged in this phase, not arbitrary mesh elements that happen to be
isolated. This prevents the surgery from "discovering and removing"
pre-existing wire edges or isolated verts the caller may have
deliberately left around the input set.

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
  `BM_faces_join_pair` on those two loops. The two faces on either side
  of `e` are merged into one; `e` and the two corner loops on it are
  destroyed; the surviving face's loop cycle picks up the corner
  vertices that used to belong to the killed face.

The per-edge-pair join is repeated for every edge of `v` that qualifies
(radial-2). A vert with `k` such edges undergoes `k` successive
join-pair calls, each removing one spoke. The result is the same
merged face that a single `BM_faces_join` call over the `k` source
faces would have produced — see §6.5 — but the operator chooses
join-pair over join-multi here because the per-pair calls keep the
data-structure invariants intact between joins (and the perimeter of
the partial merge is well-defined at every step).

Three properties of this sweep are load-bearing for the customdata
rule below, and all three are specific to the **set-input** form:

1. **One pass, no restart.** The spokes are enumerated *once*, in disk
   order from the anchor `v.e`, and the enumeration is not re-seeded
   after a join. (The disk iterator has already stepped past the
   current spoke by the time the join runs, so the join is free to
   consume it.)
2. **No spoke is reserved.** Every radial-2 spoke of `v` is offered to
   the sweep — there is no "keep this one out of the merge" edge. Once
   the fan has collapsed to a single face, the spokes still incident at
   `v` have simply dropped out of that face's perimeter and carry no
   loops at all; they are wire, `BM_edge_loop_pair` fails on them, and
   the remaining iterations are no-ops.
3. **Nothing is deleted during the sweep.** The joins run in their
   *no-delete* mode: the faces they consume are killed, but the spent
   spokes and the vert itself are left behind as wire/isolated debris
   for phase 4's garbage-collect sweeps (§6.1, §6.4). That is why the
   disk enumeration remains well-defined for the whole pass even though
   every spoke is being retired underneath it.

A note on customdata: each join-pair call uses the rule of
`BM_faces_join_pair` (see [`../BMESH_API.md`](../BMESH_API.md) §5),
which keeps the *first-passed* face's per-face customdata. The merged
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
  The survivor's customdata comes from `l_a`'s face. The entry is read from the edge,
  not derived from build order (§3.1, point 2); on a *pristine*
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

Putting the two together:

> **Set-input donor rule.** The merged face inherits the per-face
> customdata of the **radial entry of the first radial-2 spoke in disk
> order from `v.e`**. On a fully-interior fan that spoke *is* `v.e`, so
> the rule collapses to the shorthand "the face on `(v.e).l`" — but the
> shorthand is **only** valid there. On a boundary fan whose anchor is a
> boundary spoke, `(v.e).l`'s face is *not* the donor; the first
> *interior* spoke's entry face is. Always apply the rule with its
> qualifier.

Subsequent join-pair calls along the fan re-seed from the *running*
merged face, not from any fresh source face. The mechanism is worth
naming precisely, because getting it slightly wrong is how the rule
below gets over-generalised: the pairwise join is a member of the
**face-join family**, which **constructs** its union as a *new* face
(see [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9,
"Face join"). Constructing a face mints one fresh loop on **every**
edge of its perimeter, and §6.5's radial **append** rule then drags
each such edge's **radial entry** onto that newly appended loop. So
every surviving perimeter edge's entry *becomes* the merged face's
loop, and the next join therefore passes the merged face as its `l_a`
again. The customdata winner chosen by the first join is thus carried
unchanged through the whole chain.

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
> "There is no third rule"). Composing the two: along a chain of
> pairwise joins, *the donor of each join is the running merged face*,
> so the first join's winner survives to the end.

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

Given the entry-reseat rule, the *only* thing that decides a fan's
final customdata donor is **the order in which the joins fire**. That
is exactly what differs between this operator and the single-vert
helper (§6.7): a chain that always re-consumes the running merged face
(here) carries the *first* join's donor to the end, while a schedule
that merges two independent halves and joins them last carries the
*last-created half's* donor. Read §6.7 before writing an A/B test —
comparing this operator against the helper's oracle (or vice versa) is
comparing two different rules and will report a false divergence.

> **Worked example (the `grid_3x3` centre).** The four quads are built
> in order `f0 = [0,1,4,3]`, `f1 = [1,2,5,4]`, `f2 = [3,4,7,6]`,
> `f3 = [4,5,8,7]`, all verts pre-created and no edges existing before
> the faces. We derive `v.e` for the centre vert 4 step by step.
>
> Vert 4 is first reached by `f0 = [0,1,4,3]` — it appears in no
> earlier face. Within `f0`'s ring `[v0=0, v1=1, v2=4, v3=3]`, vert 4
> sits at ring position 2 (interior, not the seam `v0`). Its two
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
> The remaining two joins are what the chain paragraph above describes.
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
2-valence vert on the boundary. It does not get an edge-pair flag retroactively (the flag was
snapshotted in phase 2); instead phase 4 re-tests the predicate fresh
(§6.4) and catches it there.

### 6.4 Phase 4 — collapse edge-pair verts and garbage-collect

After every fan-merge is done:

- For every garbage-collect-flagged edge whose radial cycle is empty
  (i.e. the edge is now wire after the joins), kill it. This sweeps
  away the spoke edges that became internal-to-the-merged-face
  artefacts of phase 3.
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
  The collapse splices the two incident edges into one, removing `v` and
  one of its edges, and — crucially — **reaps any adjacent face that the
  collapse pushed below 3 sides** (see §6.6). On a boundary fan, the two
  spliced edges are the two boundary spokes, and the merged face (the
  single face the phase-3 join produced) loses one corner across the
  boundary.
- For every garbage-collect-flagged vertex whose edge count is now zero
  (i.e. the vert is isolated after the joins and collapses), kill it.
  This sweeps away any input vert whose surrounding topology fully
  evaporated — a wire-only input vert reaches this branch.

The order — wire edges first, then edge-pair collapses, then isolated
verts — is significant: each step can produce work for the next. The
join in phase 3 leaves wire spokes; killing those wire spokes reduces
some surviving edge-pair-flagged verts to single-edge verts and they no
longer qualify for collapse (which is why phase 4 *re-tests* the
edge-pair predicate); the collapses in turn may strand verts that lost
both edges, which the final isolated-vert sweep handles.

### 6.5 Why join-pair and not join-many

`BM_faces_join` ([`../BMESH_API.md`](../BMESH_API.md) §5) takes an
arbitrary set of faces and merges them in one call. The operator
*could* use it — collect the `k` faces from the fan walk (§3.1) and
pass them as the input — and the result would be the same final
merged face. The single-vert helper `BM_vert_dissolve` also merges its
fan out of pairwise joins for the manifold-interior case — but out of a
*differently ordered* sequence of them (§6.7), which is why "both are
pairwise" is not enough to conclude the two agree.

The set-input operator's choice of `BM_faces_join_pair` per edge is a
performance trade-off: the per-pair form is O(1) on the join itself
(plus O(per-face perimeter) for the loop-cycle splice), where the
many-input form scans the full union perimeter once per call to detect
duplicates. For a vert with `k` edges where most pairs are clean, the
`k` join-pair calls are cheaper than one `BM_faces_join` call. (The
trade reverses at high valence, where the many-input form's single
perimeter scan would amortise better than `k` incremental splices — but
BMesh's observable behaviour today is pair-by-pair at every valence, and
that is what a parity implementation must reproduce, because the two
forms differ in donor, not just in cost.)

The two approaches produce the same canonical **topology** after the
operator finishes: the same merged face with the same boundary loop
sequence and the same surviving edges. The customdata winner, however,
coincides only when the two forms are anchored the same way, and that
is worth stating precisely because it is the load-bearing detail for
A/B parity:

- The **pairwise** form (what the set-input operator actually runs)
  resolves its winner to the **radial entry of the first radial-2 spoke
  in disk order from `v.e`** (§6.3) — which is `(v.e).l`'s face *only
  when the anchor is itself radial-2*, i.e. on a fully-interior fan.
  This is the form whose winner a compatible implementation must match.
- The **n-input** form (`BM_faces_join`) seeds the merged face's
  customdata from `faces[0]`, the *first entry of the face array it is
  handed*. It does **not** consult `v.e`, any disk anchor, or any radial
  entry — the caller decides `faces[0]`.

So the two forms pick the same winner **if and only if** the n-input
caller places, as `faces[0]`, the same face the pairwise chain would
have started on — i.e. the entry face of the first radial-2 spoke.
They are not guaranteed to coincide for an arbitrary face-array
ordering; the coincidence is a property of *anchoring the array to the
canonical fan walk* (§3.1), whose first element is exactly that face on
an interior fan. A caller that collects the fan with the §3.1 walk and
passes it array-order to `BM_faces_join` reproduces the pairwise winner;
a caller that sorts the array some other way (e.g. by element index)
does not. The set-input operator sidesteps the question entirely by
using the pairwise form, so for *this* operator the winner is the
first-radial-2-spoke entry face of §6.3 — never a face-array position.

The single-vert helper is *also* pairwise, and it *also* scans from
`v.e` — and it still picks a different winner, because "pairwise from
the anchor" does not pin the schedule. The helper reserves two of the
spokes from the merge and joins the two resulting halves last, so its
final donor is not the first join's donor at all. See §6.7; do not
assume the two entry points agree.

### 6.6 The edge-collapse primitive and degenerate-face reaping

The edge-collapse used in phase 4 (`BM_vert_collapse_edge`, the
JVKE/join-edge-kill-vert Euler operator of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8) is a
**cross-operator primitive**. The same primitive — with the same
degenerate-reaping contract described here — is reused by
dissolve-edges (its `use_verts` post-pass, §12), dissolve-limit, and
dissolve-degenerate whenever a 2-valence vert needs to be removed.
The reaping behaviour is therefore a property of the *primitive*, not a
quirk of dissolve-verts.

**The kill-degenerate / kill-duplicate reaping contract documented in
this section is shared by *both* of BMesh's vert-collapse primitives —
`BM_vert_collapse_edge` (phase 4 here) and `BM_vert_collapse_faces`
(see [`../BMESH_API.md`](../BMESH_API.md)).** Both expose the same pair
of reaping flags (`kill_degenerate_faces` / `kill_duplicate_faces`),
and both enact the identical 2-gon-reap-and-duplicate-splice behaviour
described below when those flags are set. The two functions differ only
in *what else* they do around the collapse (`BM_vert_collapse_faces`
interpolates along a parameter `t` and runs a join-then-split so it can
weld coincident faces); the degenerate-reaping endgame is the same.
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

1. Interpolates `v`'s vertex customdata and the per-loop customdata of
   the corner at `v` toward the surviving neighbour, then re-points
   `e_old` so it spans `v_target – v_old` directly, removing `v` from the
   picture.
2. For **every** loop in `e_kill`'s radial cycle (i.e. on every face
   that had `v` as a corner), unhooks that face's corner loop at `v`
   and **decrements that face's side count by one**. A face that had
   `v` as one of its corners now has one fewer side.
3. Frees `e_kill` and (when `delete`) `v`.

The side-count decrement in step 2 is where a face can go degenerate.

#### When a face goes degenerate

A face drops below 3 sides exactly when it had only 3 sides *before* the
collapse and `v` was one of its corners — a **triangle-corner collapse**.
Removing `v` from a triangle's perimeter leaves a 2-gon (a face with two
sides), which is not a valid face: BMesh's face-validity invariant
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §5.1)
requires at least 3 sides. A face with 4+ sides drops only to 3+ and
survives; only triangle corners bottom out.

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
  `e_third`, which already connected `v_target – v_old`. These are now a
  **duplicate edge pair**. The primitive's **kill-duplicate** behaviour (also enabled by
  the dissolve family) splices them into a single edge: the duplicate's
  loops migrate onto the survivor and the now-empty duplicate is killed.

So the net result of collapsing a triangle corner is that the triangle
*vanishes entirely* — face, the collapsed vert, the collapsed edge, and
the redundant duplicate edge are all gone — leaving a single edge
between the two surviving neighbours.

#### V/E/F deltas

Two cases, both for a single edge-collapse:

| Collapse target | Face side count before | V | E | F |
|---|---|---|---|---|
| Corner of a face with 4+ sides | `n ≥ 4` | `−1` | `−1` | `0` |
| Corner of a triangle (3 sides) | `3` | `−1` | `−2` | `−1` |

The 4+-sided case is the "normal" collapse: the vert and one edge go,
the face merely loses a corner (`n → n−1`, still valid), no face is
reaped. This is the row already summarised in §7 for the edge-pair
class. The triangle-corner case loses an **extra** edge (the duplicate
spliced away) and an **extra** face (the reaped 2-gon).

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
the **interior** fan, and the boundary case is treated separately — with
one configuration derived and the rest explicitly **uncharacterised** — in
"Boundary fans" at the end of this section. Read that subsection before
relying on this schedule for any vert that touches the mesh's outline;
[`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) coarsens boundary ("tee") verts through
this very helper, so the gap is load-bearing there.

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
   still has two faces, join its two flanking faces, and **restart the
   scan from the anchor**. Each join deletes the spoke it fired on, so
   the scan makes progress. Stop when no spoke qualifies. Each half
   is now a single face; the mesh has exactly two faces at `v`.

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
   of the primitive (§6.6), and that form has two routes, selected by
   whether the base spoke is a **boundary** edge:
   - **Base is interior** (every fan traced in this section): the
     primitive first **merges every face still incident at `v` in one
     n-input join**, then **re-splits** the result across `v`'s two
     surviving neighbours to recreate an edge where `v` used to be. So
     the two halves are already one face before step 3 runs; the split
     immediately parts them again along the recreated edge.
   - **Base is a boundary edge**: no faces are merged; the primitive
     takes the plain join-edge-kill-vert route
     ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8),
     removing `v` and fusing base and keep into one surviving edge.

   Either way `v` is gone and base and keep have become one edge — but the
   two routes are genuinely different surgeries, and confusing them is what
   makes a boundary derivation go wrong (see "Boundary fans" below).
3. **Join the two halves across that surviving edge**, if it still has
   two distinct faces. On the interior-base route this re-merges the pair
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
> **Scope: this is stated for a fully-interior manifold fan.** For a
> boundary fan see the next subsection — one configuration reduces to a
> clean rule, and the rest is an open gap.

#### Boundary fans — the two-face case, and the UNCHARACTERISED rest

**A boundary fan's spokes do not form a ring.** With `k` faces there are
`k + 1` spokes, the two outermost of which are boundary (radial-1), and
the face "ring" is an **open chain**. Reserving two spokes on an open
chain does *not* cut it into two arcs the way it cuts a closed ring — so
the halves model of the interior derivation does not carry over, and the
reachable configurations have to be enumerated by *where the reserved
spokes land*, not assumed.

**The structural fact that governs everything here.** A boundary spoke is
radial-1: it has no loop pair, so the merge scan **never joins it**. It is
therefore still incident at `v` when the collapse runs — *unless it was one
of the two reserved spokes*. And the collapse demands a **2-valence** vert.
Putting those together:

> **The halves schedule is well-formed on a boundary fan only when `base`
> and `keep` are *exactly the two boundary spokes*.** Any other assignment
> leaves at least one unjoined boundary spoke standing alongside base and
> keep, so `v` has ≥ 3 spokes when the collapse runs and the collapse's
> precondition is violated.

That condition is satisfiable on a **two-face** fan (3 spokes: 2 boundary,
1 interior) and, on the fixtures probed, *not* at `k ≥ 3`. So a two-face
boundary fan is the shape this guide characterises — and it reaches its
answer down **two different branches**, depending on where the disk anchor
sits:

> **(i) Anchor is a boundary spoke → the empty-half case.** `base = v.e` is
> boundary; the keep search steps forward and lands on the *other* boundary
> spoke (the only remaining spoke that shares no face with base). So both
> reserved spokes are boundary, and the fan's one interior spoke is the only
> thing the scan joins. After that join `v` is genuinely 2-valence. Base is
> a boundary edge, so the collapse takes the **plain join-edge-kill-vert
> route** (step 2, second bullet): no faces are merged, and the surviving
> edge carries **one** face. **There is no final join** — one half is empty.
> **Donor = the interior spoke's radial entry**, i.e. the single join's
> donor.
>
> **(ii) Anchor is the interior spoke → there is no keep spoke at all.**
> Every other spoke (`{v, a}` on one face, `{v, b}` on the other) *shares a
> face* with the anchor, so the keep search comes back empty and the helper
> takes its **no-keep / low-valence branch** (below) instead of the halves
> schedule: one pairwise join across the **anchor** spoke, then the collapse
> of the now-2-valence vert, and no post-collapse join. **Donor = the anchor
> spoke's radial entry** — and the anchor *is* the interior spoke, so this
> is the same face as in (i).
>
> **Both branches therefore land on the same donor: the entry face of the
> fan's single interior spoke.** That is also the answer the **set-input**
> form gives on the same fan (§6.3) — the fan is small enough that "first
> join" and "only join" coincide. The two entry points therefore agree on a
> two-face boundary fan, and could only come apart once a chain is deep
> enough to chain, which is precisely the case below that is *not*
> characterised.

Both branches are pinned by value, and **which** branch a fan takes is read
back from the oracle's disk walk rather than assumed:
`vert_dissolve_helper_boundary_fan_two_reserved_boundary_spokes_donor`
(`hexagon_with_two_triangle_tabs` corner 0 — anchor is the hexagon's
boundary closing edge `{5,0}`, so branch (i); donor = fixture face 1) and
`vert_dissolve_helper_boundary_fan_no_keep_spoke_donor` (`open_disk_fan(2)`
— anchor is `f0`'s closing edge `{0,2}`, which is the *interior* spoke, so
branch (ii); donor = fixture face 1). [`UNSUBDIVIDE.md`](UNSUBDIVIDE.md)'s
boundary ("tee") verts are two-face fans by definition, so they live here.

**Everything else is an open gap.** At `k ≥ 3` the anchor is an interior
spoke on any fan whose earliest-attached spoke is not on the outline — and
`base` is simply `v.e`. Once `base` is interior, an unjoined boundary spoke
survives to the collapse, `v` is **not** 2-valence, and the precondition
above is violated. (The mirror configuration — `base` boundary but `keep`
landing on an *interior* spoke, which is what the keep search picks at
`k ≥ 3` — violates it the same way, and is a distinct un-probed shape.) The
outcome is **not described by this guide**:

> **UNCHARACTERISED (`k ≥ 3` boundary fans, either reserved spoke
> interior).** The helper's behaviour here is *known to be neither of the
> two bullets a halves model would predict.* It is **not** "the final join
> doesn't fire": it is a **partial dissolve that reports failure**.
> Probed on `open_disk_fan(k)` (an open `k`-triangle fan whose apex anchor
> is an interior spoke, so `base` is interior), BMesh:
>
> - merges **every face of the fan** into a single `(k+2)`-gon — the join
>   loop consumes the interior spokes, and the collapse's interior-base
>   route (step 2, first bullet) merges what is left at `v` in one n-input
>   join;
> - then **fails to re-split**, because the two corners the split targets
>   turn out adjacent on the merged face;
> - and therefore **returns false with `v` still in the mesh**, demoted to
>   an ordinary 2-valence corner of the merged face.
>
> Measured: `k = 3`, 5 V / 7 E / 3 F → 5 V / 5 E / **1 F**, result
> `false`; `k = 4`, 6 V / 9 E / 4 F → 6 V / 6 E / **1 F**, result `false`.
> A caller that reads `false` as "nothing happened" is wrong — the mesh
> has been destructively altered. (A *second* call then succeeds, because
> the surviving corner is now an edge-pair vert and takes the §3 collapse
> branch.)
>
> What is **not** established: which faces get merged in which order for a
> general boundary fan, what the surviving face's customdata donor is as a
> **rule**, and how the answer varies with the base/keep configuration
> (`base` boundary + `keep` interior is a distinct, un-probed shape and may
> behave differently again). Do not extrapolate from the numbers above.
>
> This matters: [`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) §5.1 cites this section
> as its donor rule for boundary ("tee") verts. That citation is sound
> **only** for the two-face case above (which is all a tee ever is). The gap
> is tracked as `dissolve_verts:helper-boundary-fan-k3` in the parity
> dashboard's `FOLLOWUPS.md`, and probed — honestly, without asserting a
> rule — by
> `vert_dissolve_helper_boundary_fan_k3_partially_merges_and_fails`.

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
finds *no* keep spoke — i.e. **every** spoke shares a face with the anchor
— the helper cannot reserve anything and takes a dedicated branch instead
of the halves schedule. This happens at 3 incident spokes (and at 2, where
there is nothing to reserve), and note it is reached by **any** such vert,
interior or boundary: a two-face *boundary* fan whose anchor is its
interior spoke lands here (branch (ii) of "Boundary fans" above), because
each of its two boundary spokes shares that fan's one face with the anchor.
The branch is:

- **Valence 3.** One pairwise join across the anchor spoke (donor = the
  anchor's entry face, by the universal rule), and then the collapse —
  and that is the whole branch. There is **no post-collapse join**: after
  the single join, `v` is a 2-valence corner of the merged face and of
  the one remaining fan face, and collapsing it pushes the remaining
  face's corner count down. When that face was a triangle, the collapse
  bottoms it out to a 2-gon, and **§6.6's reaping / duplicate-splice
  contract disposes of it** — the reap, not a second join, is the
  endgame. (This is the branch that makes a three-triangle fan collapse
  cleanly to a single triangle.)
- **Valence 2.** The order is reversed: collapse first, join after —
  the surviving edge may still carry two distinct faces, and the join
  fuses them.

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
| Wire-only | Phase 1 wire-edge sweep + phase 4 isolated-vert sweep. | `−1 V, −w E` where `w` is the wire-edge count. |
| Edge-pair on a face boundary, face has 4+ sides | Phase 4 edge collapse (§6.6). | `−1 V, −1 E`. The face on either side loses one corner; no face is reaped. |
| Edge-pair on a face boundary, face is a triangle | Phase 4 edge collapse (§6.6) with degenerate-face reaping. | `−1 V, −2 E, −1 F`. The triangle is pushed to a 2-gon and reaped; the redundant duplicate edge is spliced away. |
| Manifold interior fan, `k` faces (no boundary edge) | Phase 3 `k×BM_faces_join_pair`. | `−1 V, −k E, −(k−1) F`. The `k` faces merge into one. |
| Manifold **boundary** fan, `k` faces (2 boundary spokes, `k−1` interior spokes) | Phase 3 `(k−1)×BM_faces_join_pair` then phase 4 edge collapse (§6.6). | `−1 V, −k E, −(k−1) F` when the merged face has 4+ sides. Breakdown: the joins remove the `k−1` interior spokes (`−(k−1) E`) and merge `k → 1` face (`−(k−1) F`); the collapse then removes `v` (`−1 V`) and merges its two boundary spokes into a single edge (`−1 E`, total `−k E`), with the merged face merely losing a corner (no face reaped). If the merged face is itself a triangle, the collapse pushes it to a 2-gon and reaps it per §6.6, costing one extra E and one extra F: `−1 V, −(k+1) E, −k F`. |
| Multi-fan / non-manifold (bowtie, T-junction, ≥3 boundary spokes) | None — neither phase 3 nor phase 4 fires (§3, §6.3–6.4). | Mesh unchanged; the input vert survives. |

The two edge-pair rows are the same surgery (§6.6) — they differ only in
whether the collapse pushes an adjacent face below 3 sides. A face with
4+ sides survives the corner removal; a triangle bottoms out at a 2-gon
and is reaped. **Invariant: no face below 3 sides ever survives a
collapse.** The reaping (and the duplicate-edge splice that follows it)
is performed inside the collapse primitive, so this holds for every
caller of the primitive, not just dissolve-verts.

With `use_face_split` set, the *manifold interior fan* row's `k` is
1 per source-face *triangle slice* rather than 1 per source-face: the
pre-pass slices each surrounding n-gon into one triangle (containing
`v`) plus one `(n−1)`-gon (not containing `v`), so the post-join
merged face has **`k` corners** (the ring of the `k` diagonals — §4.2)
and the rest of each source face survives intact.

With `use_boundary_tear` set, the *manifold interior fan* and edge-pair
rows for any boundary-touching `v` are replaced by the tear outcome:
all `k` faces deleted, all `k+(boundary count)` edges deleted, then `v`
killed. Net delta: `−1 V, −(k + b) E, −k F` where `b` is the number of
boundary edges originally at `v`.

---

## 8. Edge cases

Cases worth calling out because they're easy to get wrong:

- **Empty `verts` input.** The operator does nothing. No pre-passes run,
  no phases run, no garbage-collect happens.

- **Single input vert.** Trivial: only one vert is classified, only one
  fan is touched. The result is identical to a `BM_vert_dissolve` call
  on the same vert *except* for the pre-pass options — `use_face_split`
  and `use_boundary_tear` are not available on the single-vert helper.

- **Multiple non-adjacent input verts.** Each is processed
  independently; the surgeries do not interact (none of `v_i`'s
  incident topology overlaps any `v_j`'s). The output is the same as
  calling the operator with one vert at a time, in any order — modulo
  the customdata identity choice on merged faces, which the canonical
  comparison's tolerance allows.

- **Two adjacent input verts (sharing an edge).** The shared edge
  vanishes (it sits between two input verts, both flagged), and the
  fan walks for `v_1` and `v_2` *would have* tried to join the same
  surrounding faces. The operator handles this by virtue of running
  phase 3 over each input vert in turn, with the join-pair calls
  short-circuiting once an edge's radial cycle has been emptied by a
  previous join. The net effect: the two fans union into one bigger
  fan, then one merged face. The merged face's corner count is the
  sum of corner counts of the union of fans, minus the corners of the
  killed shared edge and the two killed input verts.

- **An entire connected island as input.** Every vert of a small
  closed mesh selected. After phase 3, every face has been merged
  into one face whose perimeter is empty (the union of fans covers the
  whole mesh and has no boundary edges left); that face cannot exist
  in a valid mesh, and BMesh's invariant ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §5.1) is violated. In practice `BM_faces_join` rejects the call when
  the union would have no boundary, so the join-pair sequence stops
  before producing the degenerate face — *some* verts survive,
  selection-dependent. This is a "garbage in, garbage out" edge case
  the operator does not specifically guard against; selecting *every*
  vert of a mesh is not a reasonable user input.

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
  face) that opens onto the boundary. **This vert is dissolved, not
  no-opped.** It satisfies `BM_vert_is_manifold` (a boundary edge is
  permitted; only loose, radial-≥3, or a *third* boundary edge breaks
  the predicate — §3), so the single-vert helper `BM_vert_dissolve`
  routes it through the manifold-fan path and removes it. The set-input
  form removes it too, by a different mechanism: phase 3 joins the one
  interior spoke (fusing the fan's two faces into one boundary face),
  which demotes `v` to a 2-valence edge-pair on the boundary, and
  phase 4 collapses it. The merged boundary face loses one corner where
  `v` used to be; the boundary outline continues across `v`'s position
  as one edge instead of two. Net delta `−1 V, −k E, −(k−1) F` for a
  `k`-face fan (§7). This is the corrected behaviour — earlier
  descriptions that asserted a no-op here were wrong; BMesh dissolves
  this vert in both the single-vert helper and the set-input form.
  `use_boundary_tear` is *not* required to make such a vert dissolve;
  it is only needed for the deliberately destructive tear-and-leave-a-
  hole behaviour (§5).

- **An input vert that's part of a bowtie (shared corner of two
  triangles that share no edge), `use_boundary_tear = false`.** The
  operator **no-ops** on this vert. The disk cycle of `v` splits into
  two disjoint single-face fans with **no interior (radial-2) spoke
  bridging them** — every one of `v`'s edges is a boundary edge. The
  single-vert helper refuses because `BM_vert_is_manifold` returns
  false (the fan-region walk visits fewer loops than are incident). The
  set-input form no-ops for the operationally equivalent reason that no
  phase fires: phase 3 finds no radial-2 spoke to join, so `v` is never
  demoted to an edge-pair, and phase 4 skips it. The distinction from
  the dissolvable boundary fan above is exactly the **absence of an
  interior bridging edge** — a bowtie has zero, a boundary fan has at
  least one.

- **An input vert that's a non-manifold "T-junction" — an edge meeting
  three or more faces at this vert.** The operator **no-ops** on this
  vert. One incident edge has radial cycle length ≥ 3. The single-vert
  helper refuses (`BM_vert_is_manifold` false). The set-input form
  no-ops because `BM_edge_loop_pair` returns false for a radial-≥3 edge
  (it is not a clean two-loop radial), so phase 3 cannot join across
  it; the vert's other (boundary) spokes don't join either, so `v` is
  never demoted to an edge-pair and phase 4 skips it. The mesh is left
  unchanged.

- **An input vert whose fan walk closes early because of a
  customdata-only "doubled face".** The join **reports the unmergeable
  coincident face back to its caller** through the optional
  double out-parameter (see `BM_faces_join`'s signature in
  [`../BMESH_API.md`](../BMESH_API.md) §5, and the fork it documents)
  and leaves that duplicate in place while killing the joined face; the
  operator's flag-based cleanup keeps the duplicate live. In the
  unlikely event this triggers, the
  merged-face count is one *less* than the per-class table predicts.
  This is a corner case the canonical comparison tolerates as long as
  both A/B implementations behave the same way.

  > **This "doubled face kept" behaviour is specific to *this*
  > operator's set-input path, and does not generalise to every caller
  > that dissolves a vert.** It is a property of the BMOP's flag-based
  > cleanup: phase 3 joins fan faces pairwise via
  > `BM_faces_join_pair`, and when a join would coincide with an
  > existing face the duplicate is *retained* rather than reaped. Other
  > dissolve-family entry points reach a *different* endgame on the same
  > degeneracy. In particular, the **single-vert helper**
  > `BM_vert_dissolve` → `BM_disk_dissolve` (which the *unsubdivide*
  > operator composes on, not this BMOP) finishes a degenerating fan
  > through `BM_vert_collapse_faces` with **degenerate-face reaping and
  > duplicate-edge splicing enabled** — so a triangle corner it collapses
  > is **reaped to nothing** (§6.6 — its reaping contract is a property
  > of the shared `kill_degenerate_faces` / `kill_duplicate_faces` flags
  > exposed by *both* collapse primitives, so it governs
  > `BM_vert_collapse_faces` here exactly as it governs the phase-4
  > `BM_vert_collapse_edge` named in §6.6), and the fan closes onto a
  > single clean face with *no* surviving doubled face. So the rule above is
  > **distinguished, not contradicted, by the reaping contract of §6.6**:
  > the "keep the doubled face" outcome is the set-input BMOP's
  > flag-cleanup behaviour, while "reap the degenerate corner" is the
  > collapse primitive's behaviour that every `BM_vert_collapse_faces`
  > caller (including the single-vert helper and the cascade collapses of
  > §12) gets. They differ because they run *different surgery code on a
  > degenerating fan*, not because the §6.6 contract is wrong. When you
  > need the "single clean face" endgame (e.g. matching the unsubdivide
  > oracle's converged counts), route the removal through the
  > reaping-enabled collapse, not the BMOP's keep-the-duplicate join.

- **Input vert whose customdata is non-trivial.** The vert's customdata
  is not interpolated onto any survivor — `v` is killed and its
  customdata is freed. The merged face inherits the customdata of the
  **radial entry face of the first radial-2 spoke in disk order from
  `v.e`** (§6.3) — which is `(v.e).l`'s face on a fully-interior fan
  (where the anchor is itself radial-2), and the first *interior*
  spoke's entry face on a boundary fan (where the anchor may be a
  radial-1 spoke the sweep skips). The surviving loops on the merged
  face keep their *own* per-loop customdata (they are the loops that
  lived on the source faces' outer perimeters and are not touched by the
  join). This is the "first-passed face wins" rule from
  [`../BMESH_API.md`](../BMESH_API.md) §5 (`BM_faces_join` / `_pair`),
  with the disk order of §3.1 fixing *which* face is first-passed.
  **This is the set-input form's rule only** — the single-vert helper's
  donor is the last-completed half (§6.7).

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
        face_split_pre_pass(mesh, &verts, /* delete_edges = */ false);
    }

    // §5 — Pre-pass: boundary tear (also re-runs the diagonal split
    // and then deletes the surrounding edges and faces).
    if params.use_boundary_tear {
        boundary_tear_pre_pass(mesh, &verts);
    }

    // §6.1 — Phase 1: seed GC bits and kill wire edges at every input vert.
    // Wire edges are killed unconditionally here — there is no
    // wire-edge-pair collapse special case in the set-input form (that
    // is the single-vert helper's behaviour; see §3, Wire-only row).
    // Because this runs before the edge-pair collapse phase, a
    // wire-edge-pair input vert is left edge-less and is removed by the
    // phase-4 isolated-vert sweep, not by a collapse.
    for &v in &verts {
        for l in loops_of_vert(mesh, v) {
            mark_gc(mesh, vertex_of(l));
            mark_gc(mesh, edge_of(l));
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

    // §6.3 — Phase 3: join faces around every non-edge-pair input vert.
    for &v in &verts {
        if is_edge_pair_pending(mesh, v) {
            continue;
        }
        for e in edges_of_vert(mesh, v).collect::<Vec<_>>() {
            if let Some((l_a, l_b)) = edge_loop_pair(mesh, e) {
                let _ = faces_join_pair(mesh, l_a, l_b);
                // (the call may fail for non-manifold radials; on
                // failure the operator skips this edge and continues)
            }
        }
    }

    // §6.4 — Phase 4: GC wire edges, collapse edge-pair verts, GC isolated verts.
    for e in iter_all_edges(mesh).collect::<Vec<_>>() {
        if is_gc(mesh, e) && radial_is_empty(mesh, e) {
            kill_edge(mesh, e);
        }
    }
    for &v in &verts {
        // Fresh predicate, NOT the phase-2 flag. A boundary-fan corner
        // becomes a 2-valence edge-pair only after phase 3 fuses its one
        // interior spoke, so it qualifies here despite carrying no flag.
        if is_edge_pair(mesh, v) {
            // §6.6 — collapse with degenerate-face reaping and
            // duplicate-edge splicing both enabled. A triangle corner
            // collapse reaps the resulting 2-gon and merges the
            // duplicate edge; a 4+-gon corner collapse just loses a side.
            let _ = vert_collapse_edge(
                mesh,
                first_edge(mesh, v),
                v,
                /* delete                = */ true,
                /* kill_degenerate_faces = */ true,
                /* kill_duplicate_faces  = */ true,
            );
        }
    }
    for v in iter_all_verts(mesh).collect::<Vec<_>>() {
        if is_gc(mesh, v) && edge_count(mesh, v) == 0 {
            kill_vert(mesh, v);
        }
    }
}
```

The two pre-pass helpers, in outline:

```rust
fn face_split_pre_pass(mesh: &mut Mesh, verts: &[VertRef], delete_edges: bool) {
    let mut tear_targets = Vec::new();
    for &v in verts {
        if is_edge_pair(mesh, v) {
            continue;
        }
        for l in loops_of_vert(mesh, v) {
            if face_corner_count(mesh, face_of(l)) > 3
                && !input_set_contains(mesh, vertex_of(prev(l)))
                && !input_set_contains(mesh, vertex_of(next(l)))
            {
                let _ = face_split(mesh, face_of(l), next(l), prev(l));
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
    let targets: Vec<VertRef> = verts.iter()
        .copied()
        .filter(|&v| !is_edge_pair(mesh, v)
            && edges_of_vert(mesh, v).any(|e| is_boundary(mesh, e)))
        .collect();
    face_split_pre_pass(mesh, &targets, /* delete_edges = */ true);
}
```

The Euler-operator inventory the algorithm conceptually uses (per
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8):

- **JFKE** (`BM_faces_join_pair`) — for the per-edge fan merge in phase
  3, and for that only. It is **not** the primitive the many-input
  `BM_faces_join` is built from: that form is a *boundary construction*
  (a fresh union face minted over the region's outer boundary) followed
  by an edge/vertex-kill **cascade** that takes the source faces as
  collateral — see [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.2 and
  §9.1, and [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §9 ("Face join"). Nothing in dissolve-verts calls the many-input form;
  the fan merge is pairwise at every valence (§6.5).
- **SFME** (`BM_face_split`) — for the n-gon corner diagonal drawn by
  the shared corner-splitting pre-pass routine, which both
  `use_face_split` and `use_boundary_tear` run (§4.1, §5.1).
- **JVKE** / **edge collapse** (`BM_vert_collapse_edge`) — for the
  edge-pair branch of phase 4. Its degenerate-face-reaping and
  duplicate-edge-splice contract is §6.6; reaping a 2-gon internally
  uses **face kill** and **edge splice**, but these are subsumed by the
  collapse primitive and are not invoked directly by the operator.
- **Vertex kill** / **edge kill** — for the wire-edge and isolated-vert
  garbage collection in phases 1 and 4.

No SEMV, no loop-reverse, no edge-separate, no vertex-separate calls are
needed. The operator is built entirely from the four primitives above.

---

## 10. Complexity

For a single input vert `v` with `k` incident edges and corner-count
sum `C = sum(n_i)` across the `k` incident faces, the per-vert cost is:

- Phase 1 (mark + wire-edge sweep): O(C + k).
- Phase 2 (edge-pair test): O(k).
- Phase 3 (k face joins): each `BM_faces_join_pair` is O(perimeter of
  the *current* merged face), which grows from O(n_0) to O(C). The
  total over the k joins is O(C).
- Phase 4 (per-vert participation in the GC sweeps): O(1) for the
  collapse branch, amortised O(1) for the per-edge / per-vert
  sweeps when factored across the whole operator's input.

Per-vert: O(C).

For the operator as a whole over a `verts` input of size `V` with total
corner-count `C_total` across all incident faces:

- The four phases each scan the input once: O(V) outer iteration.
- The cumulative work across all per-vert calls: O(C_total).
- The two pre-passes are also O(C_total) when active.
- The post-pass garbage collects are O(mesh size) — the wire-edge
  sweep walks every edge with a GC bit, the isolated-vert sweep walks
  every vert with a GC bit, and both sets are bounded by the union of
  the input verts' incident topology.

Total: O(C_total + V), linear in the topology touched by the input.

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
  face's per-face customdata. For **this operator** the winner is the
  **radial entry face of the first radial-2 spoke in disk order from
  `v.e`** (§3.1, §6.3). Concretely: start at the vert's disk anchor `v.e`
  (the earliest-attached *surviving* incident edge), step the disk
  forward to the first spoke that has a **loop pair** (a boundary or
  radial-≥3 spoke has none and is skipped — on a fully-interior fan this
  is `v.e` itself), take that edge's radial entry `e.l` (the loop the
  append/removal rules of
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5 left
  the pointer on — read it, don't derive it), and the merged face
  inherits *that loop's face's* per-face customdata. On a freshly built
  mesh the entry reads as the loop of the second-built of the two faces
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
- **The single-vert helper on a boundary fan — test the two-face case,
  and do NOT test a rule at `k ≥ 3`.** The helper's boundary behaviour is
  characterised only for a **two-face** fan (§6.7), where the donor is the
  single interior spoke's entry face down either branch. Two arms pin it
  **by value**, one per branch — and each reads the fan's disk order back
  from the oracle rather than assuming it, because the branch is *selected*
  by where the anchor sits:
  `vert_dissolve_helper_boundary_fan_two_reserved_boundary_spokes_donor`
  (`hexagon_with_two_triangle_tabs` corner 0 — boundary anchor, empty half)
  and `vert_dissolve_helper_boundary_fan_no_keep_spoke_donor`
  (`open_disk_fan(2)` — interior anchor, no keep spoke). Both → fixture
  face 1. At
  `k ≥ 3` the helper **merges the whole fan and then returns false with
  the vert still present** — a partial dissolve, not a clean outcome — and
  the guide deliberately does *not* state a rule for it.
  `vert_dissolve_helper_boundary_fan_k3_partially_merges_and_fails` is an
  oracle-only **probe** that records exactly that (and nothing more); it
  is not a parity pin, and a `loopmesh` implementation should not be held
  to its numbers until the case is characterised.
- **Customdata identity on collapsed edges.** The edge that survives
  after an edge collapse (§6.6) keeps the customdata of whichever of
  the two input edges was the "kept" side of the collapse. Pinning
  this requires per-edge customdata in the test fixture. When the
  collapse also reaps a degenerate triangle (the triangle-corner case),
  the *reaped* 2-gon's per-face customdata is **freed, not interpolated
  onto any survivor** — the face simply ceases to exist, exactly as if
  it had been killed directly. The surviving single edge between the
  two neighbours is the result of splicing the re-pointed collapsed
  edge into the triangle's pre-existing third edge; the **duplicate
  that is killed by the splice contributes no customdata to the
  survivor** (the splice keeps the destination edge's data). An A/B
  test that pins per-face / per-edge attributes around a triangle
  corner being dissolved will catch implementations that interpolate
  the reaped face's data, keep the 2-gon alive, or pick the wrong
  surviving edge.

- **No sub-triangle face survives a collapse.** This is a hard
  invariant, not a tolerance: a compatible implementation must reap the
  degenerate face during the collapse (§6.6), yielding `V=2, E=1, F=0`
  for a lone triangle corner — *not* the `V=2, E=2, F=1` an
  unreaped 2-gon would leave. The reaping and the subsequent
  duplicate-edge splice are both part of the collapse primitive's
  contract; an implementation that omits either diverges on topology
  (face count, edge count), which the canonical comparison catches even
  without per-element attribute pinning. This applies equally to every
  dissolve mode that collapses a 2-valence vert on a triangle
  (dissolve-edges `use_verts`, dissolve-limit, dissolve-degenerate),
  since they share the same primitive (§6.6, §12).
- **Iteration order of the input vert set.** Two implementations that
  process the input verts in a different order may produce different
  intermediate states (phase 3's joins around `v_1` change `v_2`'s
  fan-walk start), but the *final* mesh is order-independent provided
  no non-manifold / multi-fan verts are in the input. A/B tests should
  pass input verts in matching order to both sides.
- **Iteration order of edges at a vert.** Phase 3 walks each input
  vert's edges and joins via each in turn, in disk-cycle order starting
  at the disk anchor `v.e` and stepping "next" (§3.1). This
  is not free-floating runtime state: `v.e` is the earliest-attached
  **surviving** incident edge at `v`, and the "next" direction visits the
  surviving incident edges in creation order ("Disk order is build
  order", §3.1). Pinning this is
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
- **Wire-only vert.** A fresh `LoopMesh` with a single isolated vertex,
  plus one or more unrelated isolated verts. Dissolve the lone vert.
  Pins the isolated-vert branch of phase 4.
- **Bowtie corner vert.** `Fixture::bowtie()`'s vertex 2 — the shared
  corner of two non-edge-sharing triangles. The operator should
  **no-op** on this vert; both impls leave the mesh unchanged. Pins
  the multi-fan / non-manifold no-op branch.
- **Boundary manifold-fan corner vert.**
  `Fixture::hexagon_with_two_triangle_tabs()`'s corner verts 0 and 2 —
  each a two-face fan (hexagon body + one triangle tab) that opens onto
  the boundary with one interior radial-2 spoke and two boundary spokes.
  The operator must **dissolve** these verts (it is *not* a no-op):
  phase 3 fuses the tab into the hexagon across the interior spoke, then
  phase 4 collapses the now-2-valence corner across the boundary.
  Dissolving both `{0, 2}` reduces the mesh to a single hexagon
  (`8 V, 10 E, 3 F → 6 V, 6 E, 1 F`). This is the **contrast partner**
  of the bowtie no-op above: same "boundary corner with >2 incident
  edges" shape, but with an interior bridging edge present, which is
  what makes it dissolvable. Pins the corrected §3 / §7 / §8 boundary-
  fan classification; an implementation that gates the surgery on an
  up-front `BM_vert_is_manifold`-style "has a boundary edge → refuse"
  check leaves both corner verts alive (`8 V, 8 E, 1 F`) and diverges
  here.
- **Two non-adjacent grid centres.** A larger grid (`grid_3x3_faces`)
  with two non-adjacent interior verts selected. Both fans merge
  independently. Pins the multi-vert case where the surgeries are
  topologically disjoint.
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

The dissolve-verts operator is the simplest of three dissolve operators
that share the fan-walk and the GC-bit cleanup machinery introduced
here:

- **dissolve-verts** (this document) — input is a vert set; the
  operator merges fans around each input vert.
- **dissolve-edges** ([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md)) — input is an edge set; the operator joins the
  face on each side of every input edge (each edge invokes
  `BM_faces_join_pair` once), with an optional `use_verts` flag that
  cascades into vert collapses at the now-edge-pair verts that
  result from the edge dissolves. Those cascade collapses use the
  **same edge-collapse primitive** as phase 4 here, including its
  degenerate-face-reaping contract (§6.6) — a `use_verts` collapse that
  lands on a triangle corner reaps the 2-gon exactly as documented
  there. The fan walk concept does not appear in dissolve-edges, but
  the GC-bit cleanup pattern does. The angle-threshold and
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

This document's §3 ("fan walk") and §6 ("phases and GC") are the shared
infrastructure those two chapters link back to without re-defining.
