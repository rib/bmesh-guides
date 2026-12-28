# Dissolve Edges

This document describes the **dissolve-edges** operation in detail: the
"remove every input edge and merge the two faces on either side of it
into one" tool. It is the second member of the dissolve family. The
first, [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md), introduced the
**garbage-collect** post-pass that this operator reuses without
re-defining; the **fan walk** of dissolve-verts §3.1 does *not* appear
here — dissolve-edges merges face *pairs* one edge at a time, never
fanning out from a single vert.

Dissolve-edges, like dissolve-verts, is a *destructive selection-driven
local merge*: a set of edges in, the same mesh minus those edges out,
with each input edge replaced by a single merged face if it sat between
two distinct faces. The set-input BMOP form adds two optional
post-passes — `use_face_split` and `use_verts` — that change which
*adjacent vertices* the operator also dissolves once the per-edge
face-merges have run, and one numeric parameter — `angle_threshold` —
that gates the vert dissolves on the blended edge-pair angle at each
candidate (§5.2).

The headline use of dissolve-edges is the **inverse of an edge cut**:
selecting an interior edge between two triangles and dissolving it
yields a quad, and selecting all the diagonals of a triangulated
quad-mesh yields the original quad-mesh — provided `use_verts` is on
and `angle_threshold` is wide. A wire or boundary edge in the input has no
pair of faces to merge, and survives (§3).

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The input edges. Each is processed independently in iteration order. |
| `use_verts` | bool | `false` | Post-pass: after the face-merges have run, dissolve any vertex that became an edge-pair (exactly two incident edges). Implements "remove these edges as if they were never inserted" — the inverse of a cut. See §5. |
| `use_face_split` | bool | `false` | Pre-pass: before any face-merge happens, draw a diagonal across every n-gon corner whose owning vert would become an edge-pair after the merges. Mirrors the dissolve-verts `use_face_split` pre-pass in shape (see [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §4). See §4. |
| `angle_threshold` | float (radians) | `π` (≈ 180°) | Gates `use_verts`. A candidate vert is only collapsed if the blended edge-pair angle at it (§5.2) is at most `angle_threshold − ε`. At the default `π`, every edge-pair vert qualifies; at `0`, none do (and the operator additionally short-circuits the `use_verts` pass entirely). See §6. |

The operator declares one output buffer, `region.out`, and never fills it. The
buffer is empty after every run, whatever was merged. Dissolve-faces and
dissolve-limit do fill theirs.

The four parameter knobs interact:

- `use_face_split` runs first, as a pre-pass, *before* any face-merge.
- The per-edge face-merges run unconditionally over the input set.
- `use_verts` runs last, as a post-pass, *after* every merge.
- `angle_threshold` only matters when `use_verts == true` *and* the
  threshold is meaningfully below π. At or below the epsilon floor
  (§5.2.6) the operator forces `use_verts` off entirely.

---

## 2. The structural picture

For a single input edge `e` between two distinct manifold faces `f_a`
and `f_b` (i.e. the radial cycle of `e` has length 2), the surgery is:

```
   before:                              after:

   +-------+-------+                    +---------------+
   |       |       |                    |               |
   |  f_a  e  f_b  |        -->         |    f_merged   |
   |       |       |                    |               |
   +-------+-------+                    +---------------+

   2 faces sharing edge e                 1 face whose perimeter is the
   in their radial cycle.                 union of f_a's and f_b's
                                          perimeters, minus the two
                                          corner loops that touched e.
```

The two faces `f_a` and `f_b` are merged into one face `f_merged` whose
boundary is the union of the perimeters of `f_a` and `f_b` minus the
two corner loops that touched `e`. The edge `e` and its two loops are
deleted. The vertices of `e` (`v1` and `v2`) **survive** unless
`use_verts` is on and the post-pass classifies them as edge-pair (see
§5).

For an input edge between an `n_a`-gon and an `n_b`-gon, the surgery
yields:

- **−1 edge** (`e` itself; the perimeter edges of both source faces
  survive),
- **−1 face** (the two faces merge into one; the merged face has
  `n_a + n_b − 2` corners),
- **0 vertices** under default parameters.

Compared to dissolve-verts, the per-edge surgery is *strictly local*:
it touches the two faces on either side of one edge, then moves on.
There is no fan-walk because the input is the edge, not the vert; the
"which faces participate" question is answered by the edge's radial
cycle directly.

For non-manifold, wire, or boundary edges, the picture changes — see
§3 for the per-edge classification.

---

## 3. Pre-dissolve classification of an input edge

Before the surgery happens, each input edge is classified by the shape
of its incident topology. Unlike dissolve-verts (where the
classification drives the *choice of Euler operator*), dissolve-edges'
classification only drives *whether the per-edge merge runs at all*:
the merge invoked is always `BM_faces_join_pair`, and it short-circuits
silently when its preconditions (exactly two faces) aren't met.

| Class | Condition on `e` | Outcome |
|---|---|---|
| **Wire** | Radial cycle empty (`e.l == None`, `BM_edge_is_wire(e)` true; see [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2). | The operator's per-edge merge attempt fails the `BM_edge_loop_pair` test and is skipped. The edge survives phase 4 unless the GC sweep finds it wire-with-the-GC-bit-set (it won't be — wire edges in the input are not seeded with the GC bit because the bit is only seeded around face-pair edges; see §6.1). **Net: no-op for this edge**, unless `use_face_split` adopts it as a diagonal. Phase 4 then joins the two parts of the slice across it, and the edge itself still survives (§4.1). |
| **Boundary** | Radial cycle length 1 (`BM_edge_is_boundary(e)` true). | Same: the `BM_edge_loop_pair` test fails (only one loop, not a pair), the merge is skipped. **Net: no-op for this edge.** |
| **Manifold face-pair** | Radial cycle length exactly 2; the two loops belong to two *distinct* faces (`BM_edge_face_pair(e, &fa, &fb)` returns true). | The headline case. `BM_faces_join_pair(bm, l_a, l_b)` is invoked; the two faces merge into one and `e` is killed. |
| **Self-radial** | Radial cycle length 2, but both loops belong to the *same* face (e.g. a "fin" — an n-gon with two of its perimeter loops sharing the same edge). | The `BM_edge_loop_pair` and `BM_edge_face_pair` tests count loops, so they pass. The join is refused, because it is given one face twice. **Net: the face is left reversed if its two loops run the same way along the edge, and otherwise nothing changes** ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.5). |
| **Non-manifold (3 or more radial)** | Radial cycle length ≥ 3. | `BM_edge_face_pair` returns false. The merge is skipped. **Net: no-op for this edge.** |

The dispatch table is intentionally permissive: anything that isn't a
"two distinct faces flanking the edge" is left unmerged. The
operator does **not** attempt to kill wire or boundary input edges
directly. Callers who want "remove this edge unconditionally including
wire and boundary edges" should use the lower-level edge-kill API.

### 3.1 What "merge" actually means

For the manifold face-pair case, `BM_faces_join_pair` is the pairwise
form of the **composed face join**
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face
join"), called in its non-deleting mode (this guide's §6.4). It builds
the merged face as a new face over the two faces' outer boundary and kills
both input faces. The new face copies its per-face
data from the face on the **first-passed loop** `l_a`, which takes the
role of `region[0]`.

Which physical face that resolves to is fixed by the
`BM_edge_loop_pair` ordering convention. `BM_edge_loop_pair(e, &l_a,
&l_b)` returns `l_a = e.l` (the dissolved edge's **radial entry**) and
`l_b = e.l`'s radial-next (the other loop of the two-loop radial cycle).
So **the merged face takes the per-face customdata, material, header
flags other than the selection flags, and stored normal of the face on
`e.l`**, the
dissolved edge's radial entry as it stands at that edge's turn.
Dissolve-verts joins across each spoke by the same rule
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.3, *Which face gives its data*).

The copied stored normal holds inside the operator's body only. When
dissolve-edges runs as the outermost operator, the framework recomputes
every stored normal on return ([`../BMESH.md`](../BMESH.md) §11.3; the
per-operator table under "The union's stored normal" in
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9).

A loopmesh-only implementor needs two things to reproduce this winner.
First, choose `l_a = e.l` as the first-passed loop (not `l_b`, not an
arbitrary loop of `e`). Second, resolve `e.l` **by reading the edge's
stored radial entry**, not by re-deriving it from the build order. The
entry is what the two local rules of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5 leave
behind: an appended loop splices in *after* the current entry and the
entry moves *onto* it; a removed loop re-seats the entry *forward onto
its successor*, and only when the removed loop **was** the entry.

> On a *pristine* two-face edge — one no loop has ever left — the entry
> reads as the loop of the **second-built** of the two flanking faces,
> and that is how the fixtures in §11 are hand-traced. It is a *reading*,
> not the rule. **Do not implement it.** Dissolve-edges takes a *set* of
> edges and merges faces as it goes (§5), so an edge later in the set can
> be flanked by a face that was born from an earlier merge, or sit on a
> radial cycle a previous kill has already re-seated — at which point
> "second-built" is meaningless and only the stored entry is right. An A/B
> comparison matches BMesh only if both the first-passed-loop choice and
> the *current* entry agree.

The merged face's *boundary* is the **symmetric difference** of the two
source faces' boundaries: every edge that bounded either source face
*except* `e` itself bounds the merged face exactly once.

The shape of the surgery is the same as the per-edge step of
dissolve-verts' phase 3 ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.3),
because dissolve-verts' fan-merge is decomposed into pairwise face
joins around each spoke. Dissolve-edges performs just one such join per
input edge; dissolve-verts performs `k` of them per input vert. The
algorithmic difference is the *what is in the input set*, not the
per-edge primitive.

---

## 4. The `use_face_split` pre-pass

When the input set includes edges whose endpoints would become
edge-pair verts *after* the merges (and `use_verts` is on), naively
running the merges might widen the post-merge n-gon at the
edge-pair-endpoint corners, just as dissolve-verts §4 describes for its
own setting. `use_face_split` addresses this by triangulating those
corners *before* any merge runs.

### 4.1 What the pre-pass does

The pre-pass operates over **vertices**, not edges. It runs in two
sub-passes:

1. **Mark candidate verts.** A vertex `v` is marked iff the count of
   `v`'s incident edges that are *not* in the input set ("untagged
   edges", where the input set is itself tagged) is at most 2. In other
   words: after the input edges are dissolved, `v` would have ≤ 2
   surviving edges — i.e. it would be an edge-pair (or less).

2. **Diagonal-split around marked verts.** For every marked vert `v`
   that is **not** already an edge-pair (i.e. currently has more than 2
   incident edges, so the marking came from "many input edges meet at
   v" rather than from `v` already being a corner), and for every corner
   at `v` whose face `f` has a corner count `> 3`, draw the diagonal
   between `prev_corner_of_v` and `next_corner_of_v`, provided **neither**
   is itself a marked vert. The split runs from `next_corner_of_v` to
   `prev_corner_of_v`, with SFME's reuse flag set
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.1).
   This uses the same internal `bm_face_split` helper that
   dissolve-verts' `use_face_split` uses (see
   [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §4.1) — same code path,
   different marking criterion.

   On a face that visits a vertex more than once, the two corners are the
   ones beside the corner being sliced, whichever visits they are. If both
   sit at one vertex, refuse the split and leave the face.
   [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §4.1 has the example.

The diagonal split slices each surrounding n-gon into a triangle
containing `v` plus an `(n−1)`-gon containing the rest of `f`'s
perimeter. `f` keeps the `(n−1)`-gon, and its selection with it. The
triangle is a new face and is never selected.

A second marked vert on `f` is therefore sliced from `f` as well. Marked
verts are visited in storage order ([`../BMESH.md`](../BMESH.md) §3), and each
split is made before the next corner is examined.
[`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §4.1 gives the reason, and what the
order changes: `f`'s first corner, and which corner of a quad is sliced when
opposite corners are both marked.

If an edge already joins the two neighbours of `v`, the split adopts it as the
diagonal. The edge keeps its own flags and layers and gains the two faces of
the split, and no edge is added.

The adopted edge can itself be an input edge. Phase 4 joins only across an
edge that has exactly two faces at its turn (§6.4), so the two extra faces
change what happens to it:

| Faces on the input edge before the slice | After one slice | Phase 4 |
|---|---|---|
| 0 (wire) | 2 | Joins the triangle back to the rest of `f`. The joined face has `f`'s original corners, but it is a new face and is not selected, even if `f` was ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face join"). The edge is left as wire again, and phase 5 does not collect it: phase 1 seeds only edges that have a face (§6.1). |
| 1 (boundary) | 3 | No join. |
| 2 | 4 | No join, although the edge would have been dissolved without the slice. |

An edge that already had more than two faces is not joined across either way.
This is the state right after the slice. Earlier joins in phase 4 can still
change an edge's face count, because a joined region drops an edge that lies
between its two faces.

Both parts can reach the final mesh here, because phase 4 joins only across
the input edges. Take a hexagon `[0, 1, 2, 3, 4, 5]` with a quad on each
side, and pass the edges that leave corners 0 and 3 outward. Each of the two
corners has two untagged edges, so both are marked. The result keeps the
triangles `(5, 0, 1)` and `(2, 3, 4)` and, between them, `[1, 2, 4, 5]`, which
is the input hexagon. The outer ends of the two edges are marked too, so the
neighbour test leaves every quad whole.

After the pre-pass, a marked vert with more than two edges sits at a fan of
triangles instead of a fan of n-gons, except on the faces the neighbour test
skipped. A marked vert with exactly two edges is never sliced.

### 4.2 Why a *vert* pre-pass for an *edge* operator

The slicing has to happen *around the vert that will become an
edge-pair*, not *around the edge being dissolved*. The vert is the
geometric centre of the widening — the merged face's boundary at `v`
sweeps through whatever corners of the surrounding faces touched `v`.
Slicing those n-gons at `v`'s corner cuts the touching corners off into
small triangles that the face-merge can sweep through cleanly; the rest
of each source face survives as an `(n−1)`-gon.

Assume that the neighbour test skipped no face at the vert, and that none of
those faces was sliced at a second marked vert (§4.1). The result, after the
full operator runs (merges + `use_verts` collapses), is then that the merged face's corner count is bounded by `2k`
per dissolved vert rather than `sum(n_i) − 2k`, where `k` is the
number of incident dissolved edges at the vert. This is the same
arithmetic as dissolve-verts §4.2, applied to the edge-driven setting.

### 4.3 Interaction with input-edge tagging

The pre-pass needs to know which edges are in the input set to compute
each vert's "untagged edge count". To this end, when `use_face_split`
(or `use_verts`) is set, the operator tags every input edge with
`EDGE_TAG` up front, *before* the pre-pass runs. The tagging is
internal — the operator's input set is the source of truth — and the
tag is cleared by the BMOP framework once the operator finishes.

### 4.4 When the pre-pass is a no-op

The pre-pass does nothing in any of these situations:

- `use_face_split` is `false` (the flag was never set on the operator).
- `use_face_split` is `true` but no vert in the mesh has ≤ 2 untagged
  edges (no candidate verts to slice around).
- Every candidate vert is already an edge-pair (the "more than 2
  incident edges" pre-condition fails — there's nothing to slice).
- Every triangle-only fan around a candidate vert is already triangles
  (the "corner count > 3" pre-condition fails — there's no n-gon
  diagonal to draw).

In particular, on a fully-triangulated mesh, `use_face_split` has no
effect because every face is already a triangle.

---

## 5. The `use_verts` post-pass

After the per-edge face-merges have run, some vertices that *used to*
have ≥ 3 incident edges may now have exactly 2. These are the
"would-have-been-removed-too" verts: in the inverse-of-a-cut workflow,
the user wants the dissolve to also remove the verts that the original
edge-insertion brought in.

`use_verts` does this in three sub-passes:

1. **Mark candidates** (pre-merge — see §6.1 for the full ordering).
   The dispatch is deliberately *not* "every now-edge-pair vert
   collapses". It is a more selective set of rules that handle several
   common edge-selection patterns (mid-chain dissolves, T-junctions,
   crossing-loop-cut dissolves, corner-incidental-touch leave-faces).
   The complete predicate is described in §5.1.

2. **Angle-test surviving candidates** (post-merge). For each marked
   candidate that is *still* an edge-pair after the merges, blend the
   raw edge-pair angle with the corner angle measured around the
   vert's stored normal (§5.2). The blend is computed entirely on the
   **post-merge** mesh — there is no pre-merge capture of normals or
   positions; the face normals it may read are recomputed live, and
   only when the candidate's primary edge has exactly two loops
   at that moment (§5.2.0, §5.2.2). If the angle is at most
   `angle_threshold − ε`, the vert remains marked; otherwise it is
   unmarked and survives (§5.2.6).

3. **Collapse marked candidates** (post-merge). Run
   `BM_vert_collapse_edge` on every vert still marked. Each collapse
   merges the two incident edges into one, removes the vert, and
   updates the surrounding face's loop cycle to skip that corner.

The three sub-passes correspond to the three "would I dissolve this
vert?" questions: *intent* (which verts does the caller mean?), *shape*
(is the vert smooth enough across the dissolved edge?), and *surgery*
(do the actual collapses).

### 5.1 Candidate-marking rules (the intent layer)

For each input edge `e` with exactly two loops, on the faces `f_a` and
`f_b`, and for each of `e`'s two endpoints `v_edge`, apply the rules
below. Edges with any other number of loops are skipped.

The test counts loops, not faces. An edge with both its loops on one face
passes it, with `f_a` and `f_b` the same face. Its own join is refused
(§3), but its endpoints are marked like any others, and other joins of the
run can leave a marked vertex with two edges. Example: a triangle
`[4, 6, 5]` fills the hole of the square `[0, 1, 2, 4, 5, 6, 4, 2, 3]`.
Dissolve `{2, 4}` and `{4, 5}` with `angle_threshold = π`. `{2, 4}` marks
vertex 2. The join across `{4, 5}` leaves the plain square, where vertex 2
has two edges, so vertex 2 goes and `[0, 1, 3]` is left. With only
`{4, 5}` in the input, vertex 2 stays.

- **Skip the triangle-to-quad anti-degeneration guard.** If both
  `f_a.len == 3` and `f_b.len == 3` (the merge produces a quad from
  two triangles) AND `e` is the only edge at `v_edge` with `EDGE_TAG`,
  skip marking `v_edge`. Phase 1 puts that tag on the input edges and on the
  unselected edges of their chains (§6.1). Rationale: collapsing the corner would shrink the
  freshly-merged quad back to a triangle (or worse, a wire), undoing
  the merge's "join two triangles into a quad" result. The guard
  applies with `use_face_split` on or off. It reads the faces before the
  pre-pass slices any (§6), so a triangle that the pre-pass makes does
  not count. Example: `[0, 1, 2]` and `[0, 2, 3]` with `{0, 2}` as input
  become `[0, 1, 2, 3]` for either value of the switch.

- **Walk to chain end.** If `v_edge` is already an edge-pair (two
  incident edges, both presumably in some chain through the mesh),
  walk along the chain — repeatedly following `BM_DISK_EDGE_NEXT` —
  until reaching a vertex that has more than 2 incident edges. That
  end-of-chain vertex becomes the marking candidate instead of
  `v_edge`. Rationale: when the user selects a chain of edges
  (e.g. a loop cut), the entire chain's collapses are unambiguously
  determined by what happens at the chain's *termini*. Marking only
  the chain-endpoint, not the mid-chain verts, avoids double-work and
  prevents intermediate verts from being individually angle-tested.
  The walk marks each edge it passes with `EDGE_CHAIN` (§6.1). If it
  comes to an edge that already has that mark, it stops and nothing is
  marked for this endpoint. The mark on `e` itself also stops it. That
  happens when two faces share their whole outline and every vertex on
  it has two edges, as on `[0, 1, 2, 3]` and `[0, 3, 2, 1]`. It also
  happens when one face goes round such a ring twice, as
  `[0, 1, 2, 0, 1, 2]` does. With one edge of the ring as input, nothing is
  marked and the join is refused. The second face is left reversed if both
  loops run the same way along the edge
  ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.5), and otherwise the mesh
  does not change. So the two faces above stay as they are, and the one
  face ends as `[0, 2, 1, 0, 2, 1]`.

- **T-junction / incidental-touch test.** This test reads the candidate:
  `v_edge`, or the end of the chain if the walk ran. Skip marking it if
  both of these hold:

  - It touches an *unselected* face: a face whose two perimeter edges at
    the vertex both lack `EDGE_TAG`. A vertex that is already marked passes
    without this check.
  - Its number of edges with `EDGE_TAG` is anything but one.

  Rationale: several dissolved edges that meet at a corner of an unselected
  face touch that face only incidentally, and dissolving the vertex would
  take the corner from it. With exactly one tagged edge, the dissolve ends
  there at a T on a loop cut, and the T-junction vertex should go too.

- **Otherwise:** mark the candidate vert (the post-merge angle test
  in §5.2 decides whether the collapse actually happens).

The marking is recorded on the vert itself; both ends of every input
edge are tested independently, so a vert can be marked from any of
the input edges that touch it.

### 5.2 The blended edge-pair angle (the shape layer)

#### 5.2.0 When and from what the angle is sampled

This sub-step runs **after every merge has completed** (phase 5,
§6.5 sub-step 3), and it reads the topology and geometry **as they
stand at that moment** — there is no pre-merge snapshot of normals,
positions, or face data feeding into it. Everything the angle test
needs is recomputed live, on the post-merge mesh, at the instant the
candidate is visited. There is nothing to "capture before the merges":
the inputs to the formula are simply read off the current mesh.

The operator visits each candidate vert that is *still* an edge-pair
(the merges may have demoted some candidates back below "edge-pair" —
e.g. if a triangle-anti-degenerate neighbour collapsed the surrounding
face away). For each such candidate `v`, the blended angle is a function
of:

- `v`'s two surviving incident edges and their far endpoints' positions
  (always available, since `v` is an edge-pair),
- `v`'s vertex normal `v.no`, read as stored on the vert and never
  recomputed by the operator (§5.2.2, §5.2.4),
- and — **only if it currently exists** — the pair of faces flanking
  the single edge `v.e` (`v`'s primary incident edge). This face pair
  may or may not exist post-merge; the formula has a well-defined branch
  for each case (§5.2.2).

The crucial consequence of "post-merge, read live" is that the two
faces that originally flanked the *dissolved input edge* are **gone** by
the time this runs — they were consumed into a single merged face by the
phase-4 merge. So the face pair the blended angle reads is **never** the
dissolved edge's old `(f_a, f_b)`. It is the pair of faces (if any) that
flank `v.e` *now*, in the post-merge mesh. In the canonical
inverse-of-a-cut case this pair does not exist at all — see §5.2.2 and
the worked example in §5.2.5.

#### 5.2.1 Definitions

Let `v` be the candidate, `e_0`, `e_1` its two surviving incident edges,
and `v_a` = far endpoint of `e_0`, `v_b` = far endpoint of `e_1`. Let
`v.e` denote `v`'s primary incident edge (the disk-cycle entry edge;
either `e_0` or `e_1` — the choice does not matter to the formula's two
branches because the branch hinges only on whether `v.e` has
exactly two loops).

- **Raw edge-pair angle:** `α_raw = π − ∠(v_a, v, v_b)`, the
  supplement of the corner angle. For a perfectly straight chain
  (`v_a`, `v`, `v_b` collinear), `α_raw = 0`. For a 90° corner,
  `α_raw = π/2`. This term is always computed. It is the whole result
  when the face-pair branch is not taken, and the `r`-weighted part of
  the blend when it is (§5.2.2).

#### 5.2.2 The face-pair branch (the only place normals enter)

The normal-axis term and the blend factor are computed **iff `v.e` has
exactly two loops in the post-merge mesh**. The loops can be on one face,
used twice. `f_a` and `f_b` below are then that face, so `r = 0` and
`α = α_normal`. When that branch is *not* taken, the result is simply `α = α_raw` and no normal is read at all.

When the branch *is* taken:

- **Live face normals.** Let `f_a`, `f_b` be the two faces currently
  flanking `v.e`. Their normals `no_a`, `no_b` are **recomputed from
  the faces' current geometry** at this point — *not* read from a cached
  per-face normal field. The merges that ran in phase 4 leave any cached
  face normals stale, so the algorithm derives `no_a`/`no_b` fresh from
  the live face corners. (This is the only normal-recompute in the
  operator; it is local to the two faces flanking `v.e`.)

- **Normal-axis angle:** `α_normal = π − ∠axis(v_a, v, v_b, v.no)`, the
  corner angle measured around the vertex normal `v.no`. §5.2.3 gives
  the projection and §5.2.4 the degenerate inputs. `v.no` is the
  vertex normal as stored on the vert when the operator runs. The
  operator never recomputes vertex normals, before the merges or
  after, so `v.no` is whatever the caller last computed: normally the
  normal of the pre-operator face fan, since the merges move no vert.
  When both incident edges already lie in the plane ⊥ `v.no`,
  `α_normal == α_raw`. Otherwise they can differ in either direction.
  When `v.no` is vertical and both neighbours sit the same distance
  below `v`, the corner reads straighter around the normal and
  `α_normal < α_raw` for any angle between the neighbours in plan
  (§5.2.7).

- **Blend factor:** `r = clamp(−dot(no_a, no_b), 0, 1)`, with `no_a`,
  `no_b` unit length. While the angle between the two face normals is
  at most 90° (coplanar faces through a right-angle fold), `dot ≥ 0`
  and `r = 0`. Past 90° `r` rises as `−cos` of the normal-to-normal
  angle, reaching 1 when the normals are antiparallel (the faces folded
  flat onto each other). `r` is not linear in the angle: at 120°
  between the normals `r = 0.5`.

- **Final blended angle:**

  ```text
  α = r · α_raw + (1 − r) · α_normal
  ```

  `r` weights the raw angle: the result is exactly `α_normal` at
  `r = 0`, exactly `α_raw` at `r = 1`, and linear in `r` between them.

**The no-live-two-face-edge case.** If `v.e` does not have exactly
two loops at compute time — it is a boundary edge (one loop), a wire edge
(none), or a non-manifold edge (three or more) — the face-pair branch is
skipped.
No normal is read, `r` and `α_normal` are never formed, and the result
is `α = α_raw`. This is the common case for the inverse-of-a-cut
workflow, because dissolving the input edge merges its two flanking
faces into one, leaving the candidate on the perimeter of that single
merged face with both of its surviving edges single-face (§5.2.5).

#### 5.2.3 The `∠axis(...)` projection convention

`∠axis(v_a, v, v_b, axis)` measures the corner angle at `v` after
projecting the two edge directions into the plane perpendicular to
`axis` (here `axis = v.no`):

1. Form the two edge direction vectors `d_a = v_a − v` and
   `d_b = v_b − v`.
2. Project each onto the plane through the origin with normal `axis`:
   `d_a⊥ = d_a − (d_a · axis) · axis`, likewise `d_b⊥`. The formula
   assumes `axis` is unit length and uses the stored `v.no` exactly as
   it is, without renormalising it (§5.2.4 covers a zero normal).
3. The angle is the unsigned angle between `d_a⊥` and `d_b⊥`, in
   `[0, π]`, measured after normalising both projected directions. The
   blended angle is only compared against `angle_threshold`, so it has
   no winding sign. `α_normal = π − (that angle)`.

The projection removes each edge direction's component along `v.no`,
so `α_normal == α_raw` when both edges already lie in the plane, and
the two differ by however much the out-of-plane components bent the
corner.

#### 5.2.4 Degenerate-normal handling

- **Zero-length vertex normal.** If the stored `v.no` is the zero
  vector, the projection subtracts nothing: `d_a⊥ = d_a`, `d_b⊥ = d_b`,
  so `α_normal == α_raw` and the blend returns `α_raw` whatever `r` is.
  A mesh whose vertex normals were never computed therefore behaves as
  if the whole angle test were raw-only. Do not add a guard that
  substitutes a computed normal; the zero normal is the stored state
  BMesh reads.

- **Stale vertex normal.** A non-zero `v.no` that no longer matches the
  geometry is used as stored. Do not recompute or renormalise it. With
  a non-unit `v.no` the projection removes the wrong amount of each
  edge direction, and the result still follows the §5.2.3 formula
  literally.

- **Zero projected direction.** The angle between the projected
  directions normalises each one first. A vector whose squared length
  is at most `1e-35` normalises to the zero vector instead of producing
  a NaN. The angle is then taken from the chord between the two
  normalised vectors, `2 · asin(|a − b| / 2)` when `a · b ≥ 0` and
  `π − 2 · asin(|a + b| / 2)` otherwise. This fixes two outcomes. If one
  incident edge points exactly along `v.no` and the other does not, the
  corner angle is `π/3` and `α_normal = 2π/3`. If both do, the corner
  angle is 0 and `α_normal = π`. The same rule applies to a zero edge
  direction in `α_raw`.

#### 5.2.5 Worked micro-example — the 90° fold

Take the fixture of two unit quads sharing edge `{1,2}` folded at
exactly 90° (`folded_two_quads(π/2)`):

```
   pre-merge:                         post-merge (dissolve {1,2}):

        4 --- 5   (tilted quad,            4 --- 5
       /|     |    in plane x = 1,        /       \
      / | f_b |    normal (-1,0,0))      /  merged  \
   0-+--1=====2     shared edge {1,2}   0----1     2----3
   |    |     |                              (1 and 2 now sit on the
   | f_a|     |  (flat quad [0,1,2,3],        perimeter of one hexagon
   3----+-----+   in plane z = 0,             0-1-4-5-2-3; edges {0,1}
                  normal (0,0,1))             and {1,4} each bound only
                                              the single merged face)
```

Positions: `0 = (0,0,0)`, `1 = (1,0,0)`, `2 = (1,1,0)`, `3 = (0,1,0)`,
`4 = (1,0,1)`, `5 = (1,1,1)`.

Dissolve input edge `{1,2}` with `use_verts = true`,
`angle_threshold = 0.5`:

1. **Phase 4 merge.** Faces `f_a = [0,1,2,3]` and `f_b = [1,4,5,2]`
   merge into one hexagon with perimeter `0-1-4-5-2-3`. Edge `{1,2}` and
   its two loops are gone. Both `f_a` and `f_b` no longer exist as
   separate faces.

2. **Candidates.** Verts 1 and 2 (the dissolved edge's endpoints) are
   marked in phase 2 (§5.1: neither face was a triangle so the
   anti-degeneration guard never fired; neither was pre-merge edge-pair;
   the T-junction test does not apply). Post-merge each is now an
   edge-pair: vert 1 keeps `{0,1}` and `{1,4}`; vert 2 keeps `{2,3}` and
   `{2,5}`.

3. **Blended angle at vert 1.** `v_a = 0 = (0,0,0)`, `v = 1 = (1,0,0)`,
   `v_b = 4 = (1,0,1)`. The corner directions are `d_a = (−1,0,0)` and
   `d_b = (0,0,1)` — perpendicular, so `∠(v_a, v, v_b) = π/2` and
   `α_raw = π − π/2 = π/2 ≈ 1.5708`.

   Now the face-pair branch: `v.e` is one of `{0,1}` / `{1,4}`, and
   **each of those is a perimeter edge of the single merged hexagon** —
   it has exactly **one** flanking face, not two. So the
   face-pair branch is **not taken**. No normals are read, `r` and
   `α_normal` are never formed, and the result is `α = α_raw ≈ 1.5708`
   (§5.2.2 no-live-two-face-edge case).

4. **Threshold test.** `α ≈ 1.5708`, `angle_threshold − ε ≈ 0.5`. Since
   `1.5708 > 0.5 − ε`, vert 1 is **unmarked and survives**. Vert 2 is
   identical by symmetry and also survives.

5. **Result.** The two quads are merged (`−1 E`, `−1 F`) but no vert
   collapses: 6 V, 6 E, 1 F.

The post-merge sampling decides this result. An implementation that
instead read the two source quads before the merge would take the
face-pair branch with `no_a = (0,0,1)`, `no_b = (−1,0,0)`, so `r = 0`
and `α = α_normal`. The stored normal at vert 1 is
`(−1,0,1)/√2`, the even blend of the two quad normals. Projected into
the plane ⊥ to it, `d_a` becomes `(−½,0,−½)` and `d_b` becomes
`(½,0,½)`, which are opposite, so `α_normal = 0` and both verts would
collapse (4 V). BMesh samples after the merge, finds no live two-face
edge, and returns `α_raw`. Recompute face normals only when `v.e` has
two faces at sampling time, and fall back to `α_raw` otherwise; nothing
needs to be captured before the merges.

#### 5.2.6 Threshold comparison and chain-walk override

A candidate keeps its mark, and is collapsed, iff
`α ≤ angle_threshold − ε`; it is unmarked and survives iff
`α > angle_threshold − ε`. `ε ≈ 0.0057` radians: it is `0.0001`
passed through a radians-to-degrees conversion, so it is about 0.33°
rather than 0.0001 rad. At the default `angle_threshold = π`, every
finite edge-pair angle passes, so every candidate vert collapses. (At the
default, the operator skips the angle math entirely via the
`dissolve_all` fast path; see §6.5 sub-step 3.) At `angle_threshold = 0`,
the operator additionally short-circuits the whole `use_verts` pass (see
§1) and no candidate is even marked.

The angle test is **skipped**, and `v` always collapses, if either of the
two edges left at `v` has the `EDGE_CHAIN` mark (§6.1). How `v` was marked
does not matter:

- A vertex that the chain walk of §5.1 reached takes the angle test like
  any other, unless an edge left at it has the mark. The join usually
  takes the whole chain away. Example: `[0, 1, 2, 6, 3]` and
  `[1, 4, 5, 6, 2]` share the chain `{1, 2}`, `{2, 6}`, and `{2, 6}` is
  the input. Vertex 1 is marked by the walk and ends on `{0, 1}` and
  `{1, 4}`, which have no mark. If they meet at a right angle, vertex 1
  stays at a threshold of 45° and goes at `π`.
- A boundary or wire input edge can carry the mark, and it outlasts the
  joins. Example: `[0, 1, 2, 3]` and `[1, 4, 5, 2]` share `{1, 2}`, and
  `{0, 1}` is a boundary edge whose end 0 has two edges. With `{1, 2}` as
  input, a right angle at vertex 1 keeps it at 45°. With `{0, 1}` in the
  input too, vertex 1 goes.

#### 5.2.7 Worked micro-example — the lifted petal fan

This example takes the face-pair branch. The fixture is
`quad_petal_fan_lifted(1.0)`: three quad petals around a centre vert 0
lifted to `(0,0,1)`. Inner-ring verts 1, 2, 3 sit at radius 1 and
angles 90°, 210°, 330°; petal tips 4, 5, 6 sit at radius 2 and angles
150°, 270°, 30°, all at `z = 0`. The faces are F0 `[0,1,4,2]`,
F1 `[0,2,5,3]` and F2 `[0,3,6,1]`. Vertex normals are current when the
operator starts; by the fan's three-fold symmetry the centre's stored
normal is `(0,0,1)`.

Dissolve the spoke `{0,1}` with `use_verts = true` and
`angle_threshold = 1.3`:

1. **Merge.** F0 and F2 merge into the hexagon `[0,3,6,1,4,2]`:
   7 V, 8 E, 2 F. Verts 0 and 1 are both marked (§5.1).

2. **Vert 1.** Its surviving edges `{1,4}` and `{1,6}` bound only the
   hexagon, so the fallback applies. Verts 4, 1, 6 are collinear, so
   `α = α_raw = 0`.

3. **Vert 0, raw angle.** Its surviving edges run to verts 2 and 3:
   `d_a = (−√3/2, −½, −1)`, `d_b = (√3/2, −½, −1)`. Then
   `cos ∠ = 0.5 / 2 = 0.25`, the corner angle is ≈ 1.3181 and
   `α_raw ≈ 1.8235`.

4. **Vert 0, face-pair branch.** `v.e` is `{0,2}` or `{0,3}`; either
   one is flanked by the hexagon and F1, so the branch is taken. The
   recomputed normals are ≈ `(0, 0.243, 0.970)` for the hexagon and
   ≈ `(0, −0.447, 0.894)` for F1. Their dot product is ≈ 0.759, so
   `r = 0`.

5. **Vert 0, normal-axis angle.** Projecting onto the plane ⊥ `(0,0,1)`
   drops the `z` components: `(−√3/2, −½)` and `(√3/2, −½)`, 120°
   apart. `α_normal = π − 2π/3 = π/3 ≈ 1.0472`.

6. **Blend and threshold.** `α = 0 · 1.8235 + 1 · 1.0472 ≈ 1.0472`.
   The threshold is `1.3 − ε ≈ 1.2943`. Both verts have
   `α ≤ 1.2943`, so both collapse: 5 V, 6 E, 2 F.

At `lift_z = 0` the fan is flat, `α_raw = α_normal = π/3`, and the
centre collapses. With a zero stored normal at vert 0 the projection changes nothing,
`α = α_raw ≈ 1.8235`, and the centre survives (§5.2.4).

### 5.3 The collapse surgery (the surgery layer)

For each candidate vert that survived the marking + angle test, the
operator combines the flags of the vert's two edges and then invokes
`BM_vert_collapse_edge`. [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6,
*Flags of the edge that is left*, gives the rule. The surgery is the same as the edge-pair branch
of dissolve-verts ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §3 row 3 +
§6.4): the two incident edges merge into one, the vert is killed, and
the two faces on either side of the original pair (now the same merged
face from the §3 surgery) each lose one corner.

The collapse pass is a single iteration of the mesh; it re-tests
`BM_vert_is_edge_pair` per vert (a previous collapse may have demoted a
neighbour out of edge-pair status, in which case the neighbour is
silently skipped). The pass does **not** loop until convergence — only
verts marked in §5.1 are candidates.

### 5.4 Cross-link to dissolve-verts §6.4

The collapse step is exactly the same Euler operation
(`BM_vert_collapse_edge`) and the same "re-test edge-pair before
calling" guard that dissolve-verts uses in its phase 4. The shared
infrastructure here is *just the surgical primitive* —
dissolve-edges' candidate selection is fundamentally different
(input-edge-driven with chain-walk and T-junction logic), and the two
operators do not share a marking pass.

---

## 6. Topology surgery

The operator runs in five phases. The phases are sequenced so that
predicates evaluated in earlier phases see the pre-modification
topology while later phases consume the marks.

### 6.1 Phase 1 — tag inputs and seed the garbage-collect bits

For every input edge `e`:

- If `use_face_split` or `use_verts` is set, mark `e` with
  `EDGE_TAG`. (This is the tag the pre- and post-passes use to
  detect "is this edge in the input set?".)
- Detect whether either endpoint of `e` is an edge-pair (`v1.is_edge_pair`
  OR `v2.is_edge_pair`). If so, mark `e` with `EDGE_CHAIN` — this
  edge is part of a chain through edge-pair midpoints. This does not
  depend on the faces at `e`: a wire or boundary edge gets the mark too.
- If `e` has exactly two loops (`BM_edge_face_pair` returns true, also
  when both are on one face), walk the perimeters of their faces and mark every loop's vert and
  edge with the **garbage-collect bit** (`VERT_ISGC`, `EDGE_ISGC`).
  Same role as the GC bit in dissolve-verts
  ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.1): the marked elements
  are candidates for the post-merge cleanup pass.
- If `e` passes the same test and both `use_verts` and `EDGE_CHAIN` are
  set, walk both ends
  of `e`'s chain (via `BM_DISK_EDGE_NEXT` on each endpoint) and tag
  every edge along the chain with `EDGE_TAG` too. This extends the
  "input set" to include the unselected chain edges that will dissolve
  *as a consequence* of the selected edge's removal — so the candidate
  count in §4.1 sees them.

A wire, boundary or non-manifold input edge does not pass the
`BM_edge_face_pair` test. It seeds no GC bit and starts no walk. It does
get `EDGE_TAG`, which the counts of §4.1 and §5.1 read, and `EDGE_CHAIN` if
an endpoint has two edges. That second mark shows only in the angle test
(§5.2.6). It never stops a chain walk, because no walk meets such an edge.
At a vertex with two edges, every face corner uses both, so both have the
same number of loops, and a walk starts from an edge with two. (A face that
runs out and back along an edge at the vertex is the exception.)

### 6.2 Phase 2 — mark `use_verts` candidates (if on)

Per the rules in §5.1, for every input edge with exactly two
loops, and for each of its two endpoints, mark the endpoint (or its
chain-end equivalent) with `VERT_MARK` unless one of the skip rules
applies.

This phase exists *before* the merges run so the predicates ("does
this vert have N tagged edges?", "does it touch an unselected face?")
evaluate against the pre-merge topology. The merges in §6.4 *would*
change these predicates' answers; the snapshot-before-action pattern
is the same as dissolve-verts §6.2.

### 6.3 Phase 3 — `use_face_split` pre-pass (if on)

Per the rules in §4.1, mark every vert in the mesh whose count of
*untagged* incident edges is ≤ 2 (the `VERT_TAG` marker, separate
from the `VERT_MARK` of §6.2 and `VERT_ISGC` of §6.1). Then run the
`bm_face_split` helper across the marked set, drawing diagonals
across the n-gons around each marked vert.

This phase is independent of phase 2 — neither affects the other's
markers. Both phases produce per-vert marks that subsequent phases
consume, but their marker bits are distinct.

### 6.4 Phase 4 — per-edge face-merges

For every input edge `e`:

- Test `BM_edge_loop_pair(e, &l_a, &l_b)`. If true (the edge has
  exactly two loops), call
  `BM_faces_join_pair(bm, l_a, l_b, delete=false, double_out=none)`.
  The two faces are merged into one face spanning the pair's outer
  boundary — the corners of both source faces, minus the corners that
  touched only `e`.
  `BM_edge_loop_pair` yields `l_a = e.l` (the dissolved edge's radial
  entry — §3.1) and `l_b = e.l`'s radial-next. The merged face is a
  **fresh** face
  ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.2 — the join *constructs*
  its union, it does not recycle an input handle), but it inherits the
  **per-face customdata** of the face on `l_a` (the join seeds the union
  from its first face), which is what "the face on `e.l` wins" means here.
- If `BM_edge_loop_pair` returns false (wire, boundary,
  or non-manifold per §3), the merge call is skipped silently.
- If the join is refused ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.3), both
  faces and the edge stay, and the next input edge is tried. If both faces ran
  the same way along `e`, the face on `l_b` is left reversed (§4.5 there). A later
  input edge on that face reads its new winding. Example: `[3, 2, 6, 7]`,
  `[0, 1, 2, 3]` and `[0, 1, 4, 2, 5]`, built in that order, with input
  `{0, 1}` and then `{2, 3}`. The first join is refused, because its faces share
  vertex 2, and leaves the quad as `[0, 3, 2, 1]`. The quad holds the entry on
  `{2, 3}`, so the second join winds its union as the reversed quad:
  `[0, 3, 7, 6, 2, 1]`.

**What `delete = false` means here — and what happens to `e`.** The
`delete` parameter of the join
([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.6) does *not* mean "delete
the input faces". Passed `false`, the join kills the two flanking faces
**by name** — their loops die with them, including the two loops on `e` —
and it does **not** run the cascade that would remove the geometry its
classification collected. So `e` itself is **not destroyed by the join**:
it is left standing with an **empty radial cycle**, a wire edge lying
inside the merged face. Phase 5's GC sweep (§6.5 step 1) is what destroys
it, and only because phase 1 seeded `e` with the garbage-collect bit.

Two reasons the operator wants it that way. First, the by-name kill is
unconditional: whatever the pair's shape, both flanking faces are gone
when the call returns, so no
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.4 "survivor" can appear
behind the operator's back. (The deleting mode would in fact *also* leave
no survivor here — but only because this section's `BM_edge_loop_pair`
gate has already established that `e` is **manifold**, and a two-face region joined
across a manifold shared edge always cascades into both its faces. That
derivation, and the one region shape where it fails, are in
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.6, "could a deleting join
leave a survivor here?". The mode's guarantee is *unconditional*; the
gate's is *contingent* — which is the difference a port should care
about.) Second, deferring the removal keeps the phase-1 bit flags
coherent — the operator, not the primitive, decides when marked elements
disappear, and its GC then reaps exactly what the cascade would have. That
equivalence is not free, and it is worth knowing why it holds: phase 1
seeds the garbage-collect bit on every edge and vert of **both full face
perimeters** of every input edge, and everything either kill-set of that
pair's join can name lies on those perimeters — so the seed is a superset
of the collected sets, and every collected element does end up radial-empty
(edges) or disk-empty (verts). A narrower seed would leave wire geometry
standing that the deleting mode would have consumed; the **pinch** of
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.4 (two faces sharing *two*
edges at a buried vertex) is the shape that exposes the difference, since
there the join collects the **vertex**, not the edges, and the sweep can
only reach the vertex *after* it has reaped the two wire edges that were
its disk.

Per-edge dispatch ordering: the input set is iterated by the BMOP
slot's own ordering (typically insertion order). Order-dependence is
discussed in §8.

### 6.5 Phase 5 — garbage collect + `use_verts` collapses

The cleanup pass runs in three sub-steps, in this order:

1. **GC orphaned edges.** Iterate every edge in the mesh; if it has
   the `EDGE_ISGC` bit AND its radial cycle is now empty (`e.l ==
   None`), kill it. This sweeps away the interior edges of any
   "fin"-like configuration that became wire after a face-merge,
   plus any other edge that lost both of its adjacent loops as a
   side-effect.

2. **GC orphaned verts.** Iterate every vert; if it has the
   `VERT_ISGC` bit AND `v.e == None` (no incident edges), kill it.
   This sweeps away any vert whose surrounding topology fully
   evaporated.

3. **`use_verts` post-pass.** Per §5, this runs in two sweeps over the
   mesh — an **angle-test sweep** that prunes the `VERT_MARK` set
   without touching topology, then a **collapse sweep** that acts on the
   survivors. Splitting them this way is what makes every angle the
   blend reads a *post-merge* angle uncontaminated by any earlier
   collapse (see the sequencing note below).

   *Angle-test sweep.* For each `VERT_MARK`-marked vert: re-test
   `BM_vert_is_edge_pair`; if false, clear its mark (the merges may have
   demoted it). Then decide whether to keep the mark, **in this order**:

   - **`dissolve_all` fast path.** If `angle_threshold > π − ε` (the
     default), keep the mark and compute no angle at all. At the default
     threshold every finite angle would pass anyway, so the angle math
     is skipped wholesale.
   - **Chain override.** Otherwise, if either of the vert's two edges has
     the `EDGE_CHAIN` mark, keep the vert's mark and skip the angle test
     (§5.2.6).
   - **Blended-angle test.** Otherwise, compute the blended angle
     (§5.2) **live on the current post-merge mesh** — sampling `v`'s two
     surviving edges, the stored `v.no`, and (only if the candidate's
     primary edge `v.e` has exactly two loops) the
     live-recomputed normals of the faces on them (§5.2.0–§5.2.2). If
     `α > angle_threshold − ε`, clear the mark; otherwise keep it.

   *Collapse sweep.* Iterate the verts that are still `VERT_MARK`-marked;
   for each, re-test `BM_vert_is_edge_pair` once more (a prior collapse
   in this same sweep may have demoted a neighbour) and, if still an
   edge-pair, collapse it (§5.3).

The angle-test-then-collapse sequencing matters: each collapse changes
the topology around its neighbour candidates (a vert's two incident
edges merge, the neighbour now has the merged edge as one of its
incident edges, the neighbour's `is_edge_pair` predicate is unchanged
but the angle around it shifts as the edge direction changes). The
operator does not re-evaluate the angle test for previously-skipped
candidates; the angle is sampled once per candidate, in the order the
mesh-iteration emits them.

The first two sub-steps (GC sweeps) cannot trigger the `use_verts`
pass — they only kill orphaned elements, never collapse edge-pairs.
The collapses in sub-step 3 may strand more verts (each collapse
removes one vert and one edge from the mesh, but the surviving edge
may have an endpoint that was *also* a candidate, in which case the
candidate is re-checked and may now be skipped). The pass does
**not** loop back to the GC sweeps after a collapse — any
collapse-orphaned wire edges or isolated verts that survive sub-step 3
are left in the mesh. (In practice, collapses don't orphan such
elements directly; they only ever merge two edges into one and
remove one vert. The GC sweeps in 1–2 are sufficient.)

---

## 7. Per-classification outcome summary

For each of the five edge classes (§3), the post-surgery state of an
input edge under default parameters:

| Edge class | Surgery used | Mesh delta |
|---|---|---|
| Wire (radial = 0) | None — phase 4 short-circuits on `BM_edge_loop_pair` failure; no GC seed in phase 1 either. | No change. Wire edges in the input survive, with `use_face_split` too, but phase 4 joins across one that the pre-pass adopted (§4.1). |
| Boundary (radial = 1) | None — phase 4 short-circuits on `BM_edge_loop_pair` failure. | No change. Boundary edges in the input survive. |
| Manifold face-pair (radial = 2, distinct faces) | Phase 4 `BM_faces_join_pair`. | `−1 E`, `−1 F`. Endpoints of `e` survive (unless `use_verts` collapses them in phase 5). |
| Self-radial (radial = 2, same face) | A join that is refused (§3). | No change, or the face is left reversed. With `use_verts` the endpoints are still marked (§5.1). |
| Non-manifold (radial ≥ 3) | None — `BM_edge_face_pair` returns false. | No change. |

With `use_verts = true` and `angle_threshold = π`, the manifold-pair
row additionally collapses every now-edge-pair endpoint of `e` (per
§5.1's filters): each collapse is `−1 V`, `−1 E`. For the canonical
"two triangles joined into a quad" case (both endpoints become 2-valent
but the anti-degeneration guard fires at both, so neither collapses;
see §5.1), the net change remains `−1 E, −1 F`.

With `use_verts = true` and `use_face_split = true`, the
pre-triangulation runs at corners around the candidate verts, adding
diagonal edges. Each diagonal is `+1 E`, `+0 V`, `+1 F`, or `+0 E` where it
adopts an existing edge (§4.1). An input edge adopted that way is no longer
a manifold face-pair at its turn if it had two faces, and is then not dissolved. The post-merge
state then has more (smaller) merged faces, and the post-collapse state
matches the expected "inverse of a triangulated quad-cut" topology.

Wire and boundary edges in the input survive whatever the parameters. With
`use_face_split`, a wire edge adopted as a diagonal is joined across in phase
4, which undoes that slice (§4.1). Callers who want to also kill wire / boundary
edges as part of a dissolve workflow should compose dissolve-edges
with explicit `BM_edge_kill` calls (or use a different operator).

---

## 8. Edge cases

Cases worth calling out:

- **Empty `edges` input.** The operator does nothing. No phases
  observe any input. The output `region.out` is empty.

- **Single input edge between two distinct faces.** The headline
  case: two faces merge into one, the edge dies, the endpoints
  survive. With `use_verts=false` and default parameters, this is
  the "remove this edge as a face boundary" operation in its purest
  form.

- **Two adjacent input edges sharing a vert.** Each edge merges
  *its* two faces; the surgeries are partially independent. If both
  merges succeed, the two source-face pairs become two merged faces,
  and the shared endpoint vert now has fewer incident edges. With
  `use_verts=true`, the shared endpoint may become a candidate
  (or be filtered out by §5.1's chain-walk or T-junction rules).

- **A chain of input edges (each shares an endpoint with the next).**
  The phase 4 merges run one at a time. The first merge reduces the
  number of faces by one and may reshape the chain's mid-vert's
  topology. The second merge then runs on the *post-first-merge*
  topology — and because `BM_edge_loop_pair` is re-tested, it may
  now apply to a different face pair than naive analysis would
  predict. In practice the chain dissolves cleanly: each merge consumes
  one edge and one face from the chain, and the final state has the
  chain replaced by one big merged face. With `use_verts=true`, the
  chain's interior verts (each now edge-pair) collapse, leaving
  exactly the two terminal verts of the chain.

- **Two input edges that bound the same pair of faces.** Whether the join
  succeeds depends on the boundary of the union
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Failed join*):

  - *One cycle.* The join across the first edge removes both faces, and both
    edges are left as wire. The second edge has no faces when its turn comes, so
    it is skipped. The GC sweep (§6.5) removes both edges. Example:
    `[0, 1, 2, 3]` and `[1, 0, 4, 6, 2, 3, 7, 5]` with `{0, 1}` and `{2, 3}`
    selected end as one face without either edge.
  - *One cycle, the two edges adjacent.* The same, and the GC sweep also removes
    the vertex between them. Example: `[0, 1, 2, 3]` and `[2, 1, 0, 4]` with
    `{0, 1}` and `{1, 2}` selected end as one quad without vertex 1.
  - *Two cycles.* The join fails on each edge, and both faces and both edges stay.
    Example: `[0, 1, 2, 3]` and `[1, 0, 4, 3, 2, 5]` with `{0, 1}` and `{2, 3}`
    selected. If the faces wind against each other, the first attempt leaves one
    of them reversed.

  In all three examples, selecting only `{0, 1}` gives the same result.

- **Input edge between an n-gon and a triangle (n ≥ 4).** The merge
  produces an `(n + 1)`-gon (n - 1 + 3 - 2 = n + 0 corners; wait —
  let me recount: source corners are `n` + `3`; subtract the 2 corners
  that touched the shared edge — one corner from each face — so the
  merged face has `n + 3 − 2 = n + 1` corners). Yes — `n + 1`
  corners. With `use_verts=true` and `use_face_split=false`, the
  triangle's "far" corner stays untouched (it didn't touch the
  dissolved edge and isn't an edge-pair); the n-gon's far corners
  also stay untouched. Only the *two endpoints of the dissolved
  edge* are candidates, and the anti-degeneration guard does *not*
  fire here (the n-gon-side endpoint is not in a "two triangles into
  a quad" scenario), so they collapse if angle-threshold permits.

- **Input edge connecting two faces with very different vert
  counts** (e.g. a 3-gon and an 8-gon). The merge produces a 9-gon.
  No special handling — n-gon merges work uniformly.

- **Input edge in a "fin"** (two perimeter loops of the same face
  share an edge). The join is refused, and can leave the face reversed (§3). With
  `use_verts` the edge still marks its endpoints (§5.1).

- **Input edge in a non-manifold configuration** (radial ≥ 3).
  The merge is skipped if the edge still has three or more faces at its
  turn, and the edge survives. The operator does **not** attempt any
  per-pair partial dissolve. Dissolve-verts skips such a spoke by the same
  test ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §3, *More than one fan*).

- **An entire closed loop of input edges**, e.g. the four edges of
  one face of a cube. Each merge adds one of the four side faces to the
  union. A later side also shares an upright edge with a side already in
  the union. That edge is left out of the outline and becomes wire with the
  input edge. The last union has the outline of the opposite face, so it is
  dropped for that face
  ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.2). The opposite face and its
  four verts are all that is left of the cube, whichever order the edges come in.

- **`use_verts = true`, `angle_threshold = 0.0`.** The operator
  requires `angle_threshold > ε` (§5.2.6) for `use_verts`, so it
  forces `use_verts = false`. The post-pass is entirely
  short-circuited. No vert is marked, no angle is computed, no
  collapse happens. This is a deliberate fast-path for "I only want
  to dissolve the edges, never the verts".

- **`use_verts = true`, `angle_threshold = 0.01` (just above the
  epsilon floor `ε ≈ 0.0057`).** `use_verts` is not forced off. A
  candidate collapses only if `α ≤ 0.01 − ε ≈ 0.0043` (§5.2.6), so
  only edge-pair verts on a nearly straight line are dissolved. Any
  threshold at or below `ε` instead forces `use_verts` off, as in the
  previous case.

- **`use_verts = true`, `angle_threshold = π` (default).** The
  `dissolve_all` fast path (§5.2.6, §6.5) keeps every candidate's mark
  without computing an angle, so every marked candidate (per §5.1)
  that is still an edge-pair is collapsed. This is the canonical "inverse of an edge
  cut" parameter set.

- **A chain candidate whose chain crosses an EDGE_CHAIN that's
  already been walked** (e.g. two intersecting selection chains).
  The §5.1 chain walk finds no end vert when it meets an edge that
  already has the `EDGE_CHAIN` mark; the candidate vert is then skipped
  with no marking. Avoids double-marking and avoids degenerate
  re-walks. The user's selection is allowed to be self-intersecting
  but the operator only acts on each chain's terminal vert once.

- **A vert that's both `VERT_MARK`ed (for collapse) and `VERT_ISGC`ed
  (for orphan-vert sweep).** The orphan sweep runs first (sub-step 2
  of phase 5); if the vert is by then isolated (`v.e == None`), it
  is killed by the orphan sweep and the collapse pass never sees it.
  If it still has edges, the orphan sweep skips it (its `v.e` is
  non-null) and the collapse pass handles it. The two cleanup paths
  do not conflict.

- **Customdata on the merged face.** `BM_faces_join_pair`'s donor
  rule (the new face copies from first-passed loop `l_a`'s face)
  determines which source face's per-face customdata the merged face
  carries; with `l_a = e.l` from
  `BM_edge_loop_pair`, the donor is the face on the dissolved edge's
  **radial entry** (§3.1, §6.4, §11). The two source faces' per-loop
  customdata for the surviving loops is unchanged; only the two
  loops that touched the dissolved edge are removed (and their
  customdata freed). Pinning the per-face customdata identity in an
  A/B test requires per-face attributes set distinctly on the two
  source faces.

- **Customdata on the surviving edge after a `use_verts` collapse.**
  The collapse deletes the vert's disk anchor and keeps the other edge with
  its customdata, even when an older edge already joins the two outer verts
  ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6). Its flags are combined from both of the
  vert's edges (§5.3). Pinning this requires per-edge customdata
  on the source edges. Same caveat as dissolve-verts §11.

---

## 9. Implementation pseudocode

A whole-of-operator outline. The five-phase structure is the same as
§6, with the pre-/post-passes injected at the right phases.

```rust
fn dissolve_edges(mesh: &mut Mesh, params: DissolveEdgesParams) {
    let edges: Vec<EdgeRef> = params.edges.iter().collect();

    // 0.0001 converted to degrees, then compared as radians (≈ 0.0057).
    let angle_eps = 0.0001_f32.to_degrees();
    let use_verts = params.use_verts && params.angle_threshold > angle_eps;
    let dissolve_all = params.angle_threshold > (PI - angle_eps);
    let use_face_split = params.use_face_split;

    // §6.1 — Phase 1: tag inputs, seed GC bits, mark chain edges.
    if use_face_split || use_verts {
        for &e in &edges {
            mark_edge_tag(mesh, e);
        }
    }
    for &e in &edges {
        // Whatever the number of loops on e.
        if is_edge_pair_vert(mesh, e.v1) || is_edge_pair_vert(mesh, e.v2) {
            mark_edge_chain(mesh, e);
        }
        // Some for exactly two loops; f_a == f_b when one face has both.
        if let Some((f_a, f_b)) = edge_face_pair(mesh, e) {
            for f in [f_a, f_b] {
                for l in loops_of_face(mesh, f) {
                    mark_vert_isgc(mesh, vertex_of(l));
                    mark_edge_isgc(mesh, edge_of(l));
                }
            }
            if use_verts && is_edge_chain(mesh, e) {
                walk_chain_and_tag(mesh, e, e.v1, EDGE_TAG);
                walk_chain_and_tag(mesh, e, e.v2, EDGE_TAG);
            }
        }
    }

    // §6.2 — Phase 2: mark `use_verts` candidates (§5.1 rules).
    if use_verts {
        for &e in &edges {
            let Some((f_a, f_b)) = edge_face_pair(mesh, e) else { continue };
            for v_edge in [e.v1, e.v2] {
                // Triangle-to-quad anti-degeneration guard, whatever
                // use_face_split is.
                if face_corner_count(mesh, f_a) == 3
                    && face_corner_count(mesh, f_b) == 3
                    && tagged_edges_count_at_most(mesh, v_edge, EDGE_TAG, 2) == 1
                {
                    continue;
                }
                let v_target = if is_edge_pair_vert(mesh, v_edge) {
                    // Marks each edge it passes with EDGE_CHAIN; None if it
                    // comes to one already marked, `e` included.
                    match find_end_of_chain(mesh, e, v_edge, EDGE_CHAIN) {
                        Some(v) => v,
                        None => continue,
                    }
                } else {
                    v_edge
                };
                if vert_touches_unselected_face(mesh, v_target, EDGE_TAG)
                    && tagged_edges_count_at_most(mesh, v_target, EDGE_TAG, 2) != 1
                {
                    continue;
                }
                mark_vert_mark(mesh, v_target);
            }
        }
    }

    // §6.3 — Phase 3: `use_face_split` pre-pass.
    if use_face_split {
        for v in iter_all_verts(mesh) {
            let untag = edges_of_vert(mesh, v)
                .filter(|&e| !is_edge_tag(mesh, e))
                .count();
            if untag <= 2 {
                mark_vert_tag(mesh, v);
            }
        }
        // DISSOLVE_VERTS.md §9, over the VERT_TAG set: storage order, each split
        // made from the marked corner's next corner to its previous one, with
        // reuse_existing_edge = true (§4.1).
        face_split_pre_pass(mesh, VERT_TAG, /* delete_edges = */ false);
    }

    // §6.4 — Phase 4: per-edge face merges.
    for &e in &edges {
        // edge_loop_pair yields l_a = e.l (the dissolved edge's primary
        // loop) and l_b = e.l's radial-next. The merged face copies its
        // per-face data from the face on l_a, the radial entry as it stands
        // at this edge's turn (§3.1).
        // The non-deleting mode: both faces die by name, `e` is left behind
        // as a WIRE edge, and phase 5's GC (not the join) destroys it.
        if let Some((l_a, l_b)) = edge_loop_pair(mesh, e) {
            let _ = faces_join_pair(mesh, l_a, l_b,
                                    /* delete = */ false, /* double_out = */ None);
        }
    }

    // §6.5 — Phase 5: GC + `use_verts` collapses.
    for e in iter_all_edges(mesh).collect::<Vec<_>>() {
        if is_edge_isgc(mesh, e) && radial_is_empty(mesh, e) {
            kill_edge(mesh, e);
        }
    }
    for v in iter_all_verts(mesh).collect::<Vec<_>>() {
        if is_vert_isgc(mesh, v) && edge_count(mesh, v) == 0 {
            kill_vert(mesh, v);
        }
    }
    if use_verts {
        // Two-pass collapse: angle-test first (without modifying the mesh),
        // then collapse, so each angle test sees the post-merge geometry.
        let mut to_collapse = Vec::new();
        for v in iter_all_verts(mesh) {
            if !is_vert_mark(mesh, v) { continue; }
            if !is_edge_pair_vert(mesh, v) { continue; }
            // §5.2.6: either remaining edge has the EDGE_CHAIN mark.
            if dissolve_all || edges_of_vert(mesh, v).any(|e| is_edge_chain(mesh, e)) {
                to_collapse.push(v);
                continue;
            }
            let angle = blended_edge_pair_angle(mesh, v);
            if angle <= params.angle_threshold - angle_eps {
                to_collapse.push(v);
            }
        }
        for v in to_collapse {
            if !is_edge_pair_vert(mesh, v) { continue; } // re-check; may have shifted
            let _ = vert_collapse_edge_and_combine_flags(mesh, v); // §5.3
        }
    }
}
```

The blended-angle helper (§5.2), spelled out so the face-pair branch
and the no-live-two-face-edge fallback are unambiguous. All reads are
against the **current post-merge mesh**; nothing is captured in advance:

```rust
fn blended_edge_pair_angle(mesh: &Mesh, v: VertRef) -> f32 {
    // v is known to be an edge-pair here (the caller re-tested it).
    let (e0, e1) = edge_pair_of(mesh, v);
    let v_a = other_vert(mesh, e0, v);
    let v_b = other_vert(mesh, e1, v);

    // Always computed; the whole result when the branch below is skipped.
    let raw_angle = PI - corner_angle(pos(mesh, v_a), pos(mesh, v), pos(mesh, v_b));

    // Face-pair branch: taken iff v's primary edge currently has exactly
    // two loops, on one face or two. If it doesn't (boundary, wire or
    // non-manifold edge), the result is `α_raw`.
    let Some((f_a, f_b)) = edge_face_pair(mesh, primary_edge(mesh, v)) else {
        return raw_angle;
    };

    // Cached face normals are stale after the merges: recompute live.
    let no_a = face_normal_recomputed(mesh, f_a);
    let no_b = face_normal_recomputed(mesh, f_b);

    let r = (-dot(no_a, no_b)).clamp(0.0, 1.0); // §5.2.2

    // Unsigned corner angle in the plane ⊥ the stored vertex normal
    // (§5.2.3); the normal is read as stored, never recomputed.
    let normal_angle =
        PI - corner_angle_on_axis(pos(mesh, v_a), pos(mesh, v), pos(mesh, v_b), stored_vert_normal(mesh, v));

    // r weights the raw angle (§5.2.2).
    r * raw_angle + (1.0 - r) * normal_angle
}
```

Two implementation notes that mirror BMesh's behaviour exactly:

- `corner_angle_on_axis` projects both edge directions into the plane
  perpendicular to the axis (`v.no`) and returns the **unsigned** angle
  between the projections — there is no winding sign (§5.2.3). A
  projected direction with squared length at most `1e-35` becomes the
  zero vector rather than a NaN, and a zero stored normal leaves both
  directions unprojected (§5.2.4).
- `face_normal_recomputed` derives each normal from the face's current
  corner positions; do **not** read a cached per-face normal field,
  which the phase-4 merges leave stale.

The Euler-operator inventory the algorithm uses (per
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8):

- **The composed face join**, pairwise form (`BM_faces_join_pair`,
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face
  join") — for the per-edge face-merge in phase 4.
- **SFME** (`BM_face_split`), with the reuse flag — for the n-gon corner
  diagonal in the
  `use_face_split` pre-pass (the same `bm_face_split` helper
  dissolve-verts uses; see [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §4
  and §6.5).
- **JEKV** / **vertex collapse** (`BM_vert_collapse_edge`) — for the
  `use_verts` post-pass collapses.
- **Vertex kill** / **edge kill** — for the GC sweeps at the start of
  phase 5.

No SEMV, no edge-separate, no vertex-separate calls are needed. The only
loop-reverse is the one inside the pairwise join, for two faces that run the
same way along the edge ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.5).

---

## 10. Complexity

For a single input edge `e` between two faces with corner counts `n_a`
and `n_b`, the per-edge cost is:

- Phase 1 (tagging + GC seed): O(`n_a + n_b`).
- Phase 2 (`use_verts` candidate marking): O(1 + chain walk). The
  chain walk is O(chain length), bounded by the worst-case mesh
  diameter through edge-pair midpoints but typically small.
- Phase 3 (`use_face_split`): O(faces incident at each candidate vert
  × that face's corner count). For a candidate vert with `k`
  surrounding faces totalling `C` corners, O(`C`).
- Phase 4 (per-edge merge): `BM_faces_join_pair` is O(`n_a + n_b`)
  for the loop-cycle splice + customdata copy.
- Phase 5: O(touched mesh) — each GC sweep iterates every flagged
  edge / vert, bounded by the union of seeds from phase 1.

Per-edge: O(`n_a + n_b + chain length`).

For the operator as a whole over an `edges` input of size `E` with
total edge-flanking-corner count `C_total`:

- Phase 1 + 2 each scan the input once: O(`E + total chain length`).
- Phase 3 scans every vert in the mesh: O(`V_mesh`) — note this is
  one of the few non-input-bounded scans the dissolve family does.
- Phase 4 scans the input once: O(`E + C_total`) on the merges.
- Phase 5 scans every edge and every vert in the mesh: O(`V_mesh +
  E_mesh`). Plus O(`marked candidates`) for the collapse pass.

Total: O(`V_mesh + E_mesh + C_total`) in the worst case (the
mesh-wide scans in phase 3 and phase 5 dominate). On a sparse input
relative to the mesh, the constant is small but the scans are still
linear in the mesh. There is no `O(E²)` or `O(E × diameter)` worst
case provided the chain walks terminate (they do — each chain edge
is walked at most twice, once per end).

The persistent allocations are just the input edge buffer, the BMOP
flag-bit layer (one bit per relevant element kind), and the
candidate-vert collapse buffer for sub-pass 5.3 (size bounded by the
mesh vert count).

---

## 11. Equivalence and testing

Two dissolve-edges implementations are considered compatible if, for
every operator-parameter tuple and every input mesh, the
post-dissolve meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Customdata identity on merged faces.** Both implementations must
  pick *the same* source-face winner for the merged face's per-face
  customdata. For each dissolved edge `e`, the winner is **the face on
  `e.l`** — the dissolved edge's **radial entry**, read from the edge and
  not re-derived from build order (§3.1, §6.4).
  `BM_edge_loop_pair(e, &l_a, &l_b)` returns
  `l_a = e.l` and `l_b = e.l`'s radial-next, and `BM_faces_join_pair`
  copies the per-face data of `l_a`'s face onto the new merged face. On a
  **pristine** flanking pair — no loop yet
  removed from `e`'s radial cycle — the entry reads as the loop of the
  **second-built** of the two faces, which is how the fixtures below are
  hand-traced; it is a reading of that state, not the rule, and it stops
  holding the moment an earlier dissolve in the same run has re-seated
  the cycle (§3.1). Dissolve-verts joins across each spoke by the same rule
  ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.3, *Which face gives its
  data*). An A/B test that pins
  distinct per-face attributes on the source faces — see
  `dissolve_edges_merged_face_cd_identity_first_passed_loop_wins` —
  catches implementations that anchor on the wrong loop or build the
  edge's radial cycle in the wrong order: on `grid_3x3_faces` dissolving
  the interior edge `{1,5}`, the correct winner is the face on that
  edge's radial entry, not the other flanking face. The iteration order
  of the input edge set only affects *which merged face* a given source
  face's customdata flows into when several edges merge overlapping face
  regions; for a single isolated edge the donor is fixed entirely by
  `e.l`.
- **Customdata identity on collapsed-edge survivors** (`use_verts`).
  Same rule as dissolve-verts §11; pinning requires per-edge
  customdata on the source edges.
- **Order of operations on chains.** The two-stage angle-test +
  collapse (§5.3 + §6.5 sub-step 3) sample the angle once per
  candidate; the per-candidate ordering matters for chains where one
  collapse's geometry change feeds the next candidate's angle (it
  doesn't, in BMesh's current implementation, because angles are
  sampled all-at-once, then collapses run all-at-once). Both A/B
  sides must follow this snapshot-then-act discipline.
- **The `region.out` buffer.** It is always empty (§1), so it has no order to
  compare.

Strong A/B cases to cover (building on the fixtures in
`bmesh-compat-tests/src/fixtures.rs`):

- **Single interior edge between two quads.** A 3x3 vertex grid: pick
  the shared edge between two adjacent quads. Default parameters.
  The two quads merge into a hexagon; the edge and its two loops are
  killed; no verts change. Pins the headline manifold-pair surgery.

- **Edge between two triangles producing a quad.** A triangulated
  quad fixture: pick the diagonal. Default parameters. The two
  triangles merge into a quad; the verts' valences are unchanged at
  this point. Pins the "inverse of a triangulate" base case (without
  the `use_verts` collapse).

- **Edge between two triangles, `use_verts = true`.** Same fixture
  as above, with `use_verts` on and a wide angle threshold. The
  merge produces a quad; the anti-degeneration guard fires at both
  endpoints (each endpoint has exactly one tagged edge `e`, both
  faces are triangles), so neither endpoint collapses. The result
  is identical to the `use_verts = false` case for this single-edge
  input — pins the anti-degeneration guard.

- **Wire edge in input.** A mesh with one wire edge plus some
  faces; the input is just the wire edge. The merge is skipped (no
  face pair). The wire edge survives. Pins the wire no-op branch.

- **Boundary edge in input.** A single triangle; the input is one
  of its boundary edges. The merge is skipped (only one adjacent
  face). The boundary edge survives. Pins the boundary no-op branch.

- **Chain of three collinear edges, `use_verts = true`.** Three edges
  along a straight line through a quad-grid where each interior
  vert is currently 4-valence (intersection of two grid lines). The
  three edges merge their respective face pairs (one merge per
  edge); the two interior verts then become edge-pair candidates;
  their blended angle is approximately 0 (the chain is straight);
  both collapse. The post-state has three quads merged into a
  longer rectangle and the two interior verts removed. Pins both
  the per-edge merge dispatch and the `use_verts` chain-collapse
  logic.

- **Chain of edges with a sharp dihedral mid-chain, narrow
  `angle_threshold`.** Same chain, but a vert of the chain sits at
  a fold-back angle. With `angle_threshold` set just below the
  blended angle, that vert is *not* collapsed; the surrounding
  verts (with smaller angles) are. Pins the angle test (§5.2).
  Note this only exercises the face-pair branch (§5.2.2) if the
  fold-back vert's primary edge still flanks two faces post-merge;
  if the merge leaves it on a single merged-face perimeter the test
  falls back to `α_raw` (the no-live-two-face-edge case, §5.2.5).

- **Single fold dissolved across a two-quad fold (the
  `folded_two_quads` family).** Two quads sharing one edge, folded at
  a dihedral, with that shared edge as the sole input. Dissolving it
  merges the two quads into one face, and **both** endpoints land on
  the single merged-face perimeter — so the angle test takes the
  no-live-two-face-edge fallback and reduces to `α_raw` at each
  endpoint (§5.2.5). At a 90° fold `α_raw = π/2`, so a threshold of
  `0.5` rejects both collapses (6 V, 6 E, 1 F). This is the canonical
  pin for the "post-merge sampling, branch not taken" path and the one
  the current 🔬 scaffold exercises.

- **Face-pair branch on a lifted fan (`quad_petal_fan_lifted`).**
  Dissolving one spoke leaves the centre an edge-pair whose primary
  edge still has two faces, so the branch is taken with `r = 0` and
  `α = α_normal`. At `lift_z = 1.0` the centre has `α_raw ≈ 1.8235`
  and `α_normal ≈ 1.0472`, so `angle_threshold = 1.3` collapses it
  (5 V, 6 E, 2 F; §5.2.7). This case tells the blend direction apart:
  an implementation that weights the raw angle by `1 − r` gets
  `α ≈ 1.8235` and keeps the centre (6 V, 7 E, 2 F). A threshold above
  both values, or `lift_z = 0`, collapses the centre under either
  weighting.

- **`angle_threshold = 0`, `use_verts = true`.** Confirm that
  `use_verts` is short-circuited: no candidate is marked, no
  collapse runs. The mesh after the merges is identical to the
  `use_verts = false` case. Pins the §1 short-circuit.

- **Multi-edge input where dissolve order matters.** Two adjacent
  edges of a quad selected as input. The first merge dissolves one
  edge, joining two faces; the second merge may now operate on a
  different face pair (or be a no-op if both merged faces used the
  second edge too, which leaves it wire). Pins the iteration-order
  sensitivity and ensures both A/B sides walk the input in matching
  order.

- **`use_face_split = true` on a candidate vert ringed by n-gons.**
  An n-gon-grid fixture where the input edges all converge on one
  vert; that vert would become an edge-pair after the dissolves.
  Without `use_face_split`, the post-merge n-gon at the vert is
  wide; with it on, the pre-triangulation slices the corners off
  and the post-merge n-gon is tight. Pins the pre-pass shape change.

- **Two slices on one face, and selection after a slice.**
  `Fixture::hexagon_in_quad_ring()` with `use_face_split = true`. With the
  spokes at corners 0 and 3 as input, the hexagon is cut twice (§4.1).
  With every face selected and only the spoke at corner 0 as input,
  `[1, 2, 3, 4, 5]` stays selected and `(5, 0, 1)` is not.

- **A diagonal that already exists.** The same fixture with an edge between
  corners 1 and 5 and the spoke at corner 0 as input. Compare the edge count.
  Cover the edge with one face outside the input, and as an input edge with
  no face and with two (§4.1).

- **T-junction case.** A loop cut crosses a chain of selected
  edges. The crossing vert is marked because exactly one selected
  edge ends at it (the chain's end) and the loop cut is
  unselected; the §5.1 rules dictate it *should* collapse. Pins
  the chain-end + T-junction marking interaction.

---

## 12. Sequencing in the dissolve family

Dissolve-edges sits between dissolve-verts and dissolve-faces in
algorithmic complexity:

- **dissolve-verts** (see [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)) —
  input is a vert set; the operator merges the fan of faces around
  each input vert. It takes the vert's spokes in disk order and joins
  across each one that has exactly two loops at its turn, with
  `BM_faces_join_pair`. Pre-passes: `use_face_split`, `use_boundary_tear`.
  Introduces the **garbage-collect** infrastructure.

- **dissolve-edges** (this document) — input is an edge set; the
  operator merges the two faces flanking each input edge. **One
  merge per edge**. Pre-pass: `use_face_split`.
  Post-pass: `use_verts` (with the angle-threshold gate).
  Reuses the GC infrastructure.

- **dissolve-faces** — input is a face set; the operator walks each
  selected face's "manifold island" of selected neighbours and
  merges each island into a single face via `BM_faces_join` (the
  many-input form). The walk is a distinct algorithm (`BMW_ISLAND_MANIFOLD`).
  Post-pass: `use_verts` (without the angle gate or the chain logic).
  Does **not** reuse the GC infrastructure: the many-input merge collects
  and kills the region's interior edges and buried verts itself, and the
  input faces die as collateral of those kills
  ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.2 + §5).

The `use_verts` post-pass is conceptually shared between
dissolve-edges and dissolve-faces: in both, it's "after the merges,
collapse any vert that became edge-pair". The dissolve-edges version
adds the chain-walk + T-junction + anti-degeneration rules (§5.1)
because the edge-input case has many more "did the user really mean
this?" patterns to filter. The dissolve-faces version is simpler:
just collapse every newly-edge-pair vert that was *originally* not
an edge-pair (the dissolve-faces marker pattern, recorded pre-merge).

The angle-threshold gate is unique to dissolve-edges. Dissolve-verts
and dissolve-faces do not consult vertex angles; they dissolve every
input element unconditionally (modulo their respective topology
preconditions).

When the dissolve-faces chapter lands, the GC infrastructure pattern
(§6.5 sub-steps 1–2 here, §6.4 in dissolve-verts) is the cross-link
target for "same cleanup".
