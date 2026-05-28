# Dissolve Faces

This document describes the **dissolve-faces** operation in detail: the
"merge each topologically-connected island of selected faces into a single
face" tool. It is the third member of the dissolve family. The first,
[`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md), introduced the **garbage-collect**
cleanup discipline and the pairwise `BM_faces_join_pair` primitive; the
second, [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md), reused both and added the
`use_verts` post-pass concept. Dissolve-faces drops both: the per-region
join uses the **many-input** `BM_faces_join` primitive (because it merges
an arbitrary-sized connected region in a single call rather than one
shared edge at a time), and the `use_verts` post-pass is a *simpler*
predicate than dissolve-edges' (no chain-walk, no T-junction filter, no
angle gate).

Dissolve-faces, like its siblings, is a *destructive selection-driven
local merge*: a set of faces in, the same mesh minus those faces out, with
each topologically-connected subset of the input replaced by a single
merged face whose perimeter is the union of the subset's perimeters minus
the interior shared edges. The single optional parameter — `use_verts` —
runs a post-pass that collapses any vertex that ended up between exactly
two edges as a consequence of the merges *and was not already in that
state before the operator started*.

The headline use of dissolve-faces is **region merge**: pick a rectangle
of grid cells and dissolve them into one big rectangle; pick the eight
triangles of a sphere-cap and merge them into one octagon. The operator's
strength relative to dissolve-edges is that the caller specifies *what to
keep* (the faces' union) rather than *which edges to remove* (the
interior shared edges) — the operator works out which interior edges that
implies and runs one merge per island.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | face set | (required) | The input faces. Each is processed independently in island-walk order. |
| `use_verts` | bool | `false` | Post-pass: after the per-region merges have run, collapse every vertex that **was not an edge-pair before the operator started but is one now**. Inverse of "the surrounding edges were inserted as part of the same edit"; cross-link [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §3 row 3 and [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §5 for the same surgical primitive used in different driving contexts. |

The operator emits one output buffer: `region.out`, the set of merged
faces produced by the per-region `BM_faces_join` calls (one entry per
*successful* merge; failed regions contribute nothing). The output
buffer is used by BMesh's selection-flush framework and may be ignored
by downstream consumers of the topology alone.

Note what is **not** here, by contrast with dissolve-edges:

- No `use_face_split` pre-pass. The per-region merge is one `BM_faces_join`
  call over the whole connected region, not a series of pairwise joins
  through each interior edge, so the "widen the merged n-gon" problem
  the pre-pass exists to mitigate does not arise in the same way.
- No `angle_threshold`. The `use_verts` predicate is purely topological
  ("was this vert edge-pair before? if no and it is now, collapse it");
  there is no angle gate. The same vert-collapse primitive is used as in
  dissolve-edges, but with the much simpler intent layer described in §6.

---

## 2. The structural picture

For a single connected region of `n` input faces (a subset whose induced
sub-graph is connected via shared edges, see §3 for the precise notion
of "manifoldly connected" the walker uses), the surgery is:

```
   before: 3 input faces in a row, sharing two interior edges

   +-------+-------+-------+                +-----------------------+
   |       |       |       |                |                       |
   |  f_a  e1  f_b  e2  f_c |       -->     |       f_merged        |
   |       |       |       |                |                       |
   +-------+-------+-------+                +-----------------------+

   n_a + n_b + n_c source corners.          The merged face has
   2 interior shared edges (e1, e2).        n_a + n_b + n_c - 4 corners
   Each interior edge contributes 1         (one corner per source face
   corner per source face it borders,       per interior edge is consumed).
   so 4 corners are consumed by the
   two interior edges.
```

The `n` faces in the region are merged into one face `f_merged` whose
boundary is the **symmetric difference** of the input perimeters — every
edge that bounded an input face is on the merged perimeter except those
that bordered exactly *two* input faces on its radial cycle (the
interior shared edges). The interior shared edges' corner loops on the
input faces are deleted; the *edges themselves* are killed only when no
out-of-region face also uses them — see §4.1 step 2 and the keep-alive
sub-case below. The vertices that bordered only interior edges may
become isolated (if all their incident edges were interior and were
all killed) — those are killed as part of the join, and on the typical
"rectangle of grid cells" input the merged face's perimeter verts
survive unchanged.

For an `n`-face region, the surgery yields:

- **−(n − 1) faces** (`n` source faces merge into 1),
- **−i_killed edges**, where `i_killed` is the number of interior
  shared edges whose total radial cycle was length 2 (the manifold
  sub-case). Interior edges whose total radial cycle was ≥ 3 — i.e.
  edges where two input faces met but an additional out-of-region
  face also used the edge — survive (the §4.1 step 2 keep-alive
  sub-case) and are *not* counted here.
- **0 or more vertices** depending on whether any vert had all its
  incident edges interior to the region *and* killed (per the rule
  above; a vert with an incident surviving keep-alive edge stays).

If the input contains `k` disjoint connected regions, the surgery is
the per-region surgery applied independently `k` times.

For input edges that would carry more than two input faces on a single
edge's radial cycle and degenerate regions where the merge primitive
fails (e.g. when the union perimeter would self-intersect, or when
the union would form a face with a hole), the operator declines to
perform the merge on that region and the region's input faces survive
intact — see §4.3 and §7. The "two of three input faces share a
non-manifold edge" case is **not** a failure: it crosses (§3.3) and
the merge succeeds with the shared edge surviving on the un-input
face's perimeter (§4.1 step 2's keep-alive sub-case).

---

## 3. Region identification

Before any surgery happens, the operator partitions the input face set
into **regions of input faces connected by mergeable edges** via a
walker rooted at each unvisited input face. A "mergeable edge" is one
that the per-region merge primitive (§4.3) accepts; the walker's
crossability predicate (§3.3) is engineered to admit exactly those
edges. The walker is the same primitive BMesh uses internally for
selection-style island detection — its operation is:

> Starting from a seed input face, visit every face reachable by stepping
> across an edge **exactly two of whose radial-cycle faces are in the
> input set** (regardless of how many other faces sit on that edge's
> radial cycle).

The predicate is *input-set membership counted on the radial cycle*, not
total radial-cycle length — see §3.3 for the full statement and the
worked book-spine example. The predicate is the same one the per-region
merge primitive (§4.3) defends against on the failure side: the
walker's "count exactly 2" filter is precisely what keeps the merge
primitive from ever being handed a region whose interior includes >2
input-faces sharing a single edge.

### 3.1 Single-face regions

A region consisting of a single input face is **skipped**. The walker
detects this by requiring it can take *at least one step* before opening
a region — i.e. it needs a seed face *and* at least one walked-to face
to form a region of two. Singleton regions are silently discarded.

The intuition: a single face has nothing to merge — the would-be
"merged face" is just the input face. Producing no output is the same as
producing the input. The operator's effect on a single-face input is
therefore a no-op (modulo the `use_verts` post-pass, which still runs
across the whole mesh — see §6).

### 3.2 Multi-face regions

For regions of two or more faces, the walker emits the full set of
visited faces and the operator passes them as one batch to
`BM_faces_join`. The traversal order within a region is the walker's
arbitrary BFS / DFS order; the order is irrelevant because the merge
primitive consumes them as an unordered set.

### 3.3 The crossability predicate, in full

The walker's step rule, stated as the implementor would write it:

> **Crossability is defined on the pair `(edge, input-set)`, not on
> `edge` alone.** An edge `e` is crossable iff **exactly two** of the
> faces on `e`'s radial cycle belong to the input set, regardless of
> the radial cycle's total length.

Equivalently: count how many faces on `e`'s radial cycle are
FACE_MARK-tagged (where FACE_MARK is the per-face tag set on every
input face before the walk begins). The walker steps across `e` iff
that count is exactly 2.

The "exactly 2" gate subsumes both the manifold case and the
"two-of-three" non-manifold case under a single rule, and excludes the
"all-three" non-manifold case:

| Radial cycle length | Input faces on radial | Crossable? |
|---|---|---|
| 2 (manifold) | 2 (both input) | yes |
| 2 (manifold) | 1 (one input, one not) | no — the lone input face is on a boundary |
| 2 (manifold) | 0 | no — neither is input (the walk never visits a non-input face's edges anyway) |
| 3 (non-manifold "book spine") | 2 (two of three are input) | **yes** — count is 2 |
| 3 (non-manifold "book spine") | 3 (all three are input) | no — count is 3, not 2 |
| 3 (non-manifold) | 1 | no |
| 5 (non-manifold) | 2 (two of five are input) | **yes** — count is 2 |
| `k ≥ 3` | `m`, with `m == 2` | **yes** |
| `k ≥ 3` | `m`, with `m ≠ 2` | no |

The "exactly 2" predicate is the right number because **the walker is
looking for a pair of faces to merge across the edge**. The per-region
merge primitive (§4.3) cannot merge three input faces across a single
shared edge (its `rlen > 2` defensive reject fires immediately), so the
walker pre-filters: any edge that has more than two input faces on its
radial would, if crossed, end up handed to the merge primitive as
part of a region whose interior contains an unmergeable spine. The
walker's "count exactly 2" rule keeps such spines off-limits as
region-internal edges in the first place, partitioning the input into
sub-regions that the merge primitive can each handle.

#### 3.3.1 The book-spine example

Three triangles `f0`, `f1`, `f2` all share a single non-manifold spine
edge `e_spine = {v0, v1}`. The spine has exactly **two** endpoints,
`v0` and `v1`; every triangle's base corners land on those same two
verts, and each triangle's third corner (`v_top0`, `v_top1`, `v_top2`)
is its own. Three coplanar triangles cannot share one edge in a flat
drawing, so the picture below is a *hinge*: the spine `{v0, v1}` is the
book's binding and the three triangular pages fan out of the plane —
`f0` toward the viewer, `f1` in the plane of the spine, `f2` away from
the viewer.

```
   Three pages (f0, f1, f2) fanning about a single hinge edge {v0, v1}.
   The hinge is ONE edge with exactly TWO endpoints — not a subdivided
   chord. No vertex lies between v0 and v1. Each page is a closed
   triangle whose two slanted sides run to BOTH hinge endpoints; the
   pages fan out of the plane so they don't overlap. f0 fans up-left,
   f1 fans up-right, f2 fans straight down.

           v_top0                        v_top1
             /\                            /\
            /  \                          /  \
           /    \                        /    \
          /  f0  \                      /  f1  \
         /        \                    /        \
        /          \                  /          \
      v0 ======================================= v1   <- hinge e_spine
        \                                       /        = {v0, v1}
         \                                     /
          \                                   /
           \                f2               /
            \                               /
             \                             /
              \                           /
               \                         /
                \                       /
                 \                     /
                  \                   /
                   \                 /
                    \               /
                     \             /
                      \           /
                       \         /
                        \       /
                         \     /
                          \   /
                           \ /
                          v_top2

   f0 = {v0, v1, v_top0}     f1 = {v0, v1, v_top1}     f2 = {v0, v1, v_top2}

   e_spine = {v0, v1}: radial cycle length 3, threads f0 -> f1 -> f2 -> f0.
   All three triangles' base corners ARE v0 and v1; only the apex differs.
```

The case labels below read off this one picture: which of the three
pages carry the FACE_MARK tag decides whether the hinge edge is
crossable (count the *tagged* pages on the radial), and the surviving
page (if any) is what keeps the hinge edge — and its endpoints `v0`,
`v1` — alive after a merge.

Case A — **all three triangles** in the input set (`f0`, `f1`, `f2` all
FACE_MARK-tagged). Crossability of `e_spine`: 3 of its 3 radial faces
are FACE_MARK-tagged → count is 3 → **not crossable**. From `f0`'s
seed, the walker tries to step across `e_spine` and fails (and across
`f0`'s other two edges, which are boundary edges with radial-1 cycles —
those have at most 1 input face on them, also not 2). `f0` becomes a
singleton region, skipped per §3.1. The walker then seeds `f1`,
yields singleton, skips; seeds `f2`, yields singleton, skips. No merge.
Mesh unchanged.

Case B — **two of the three triangles** in the input set
(`f0`, `f1` FACE_MARK-tagged; `f2` not). Crossability of `e_spine`: 2
of its 3 radial faces are FACE_MARK-tagged → count is 2 → **crossable**.
From `f0`'s seed, the walker steps across `e_spine` to `f1`. The
region is `{f0, f1}`. The merge primitive (§4) sees a region of two
faces sharing edge `e_spine`; the spine has `rlen == 2` (two input
faces on its radial), so it qualifies as an interior shared edge of
the region; but the spine's *total* radial cycle is 3, not 2, because
`f2` is still on it. §4.1 step 2 handles this: the interior edge's
radial loops on the two merged-away input faces are killed; the
edge itself **stays alive** because it still has `f2`'s loop on its
radial. After the merge: a single merged 4-corner face replaces `f0`
and `f1`; `e_spine` survives as a now-radial-1 stub on `f2`'s
perimeter. Mesh delta: `−1 F, 0 E, 0 V` (one fewer face; the spine
edge survives; no verts killed because the spine endpoints retain
incidence to `f2`).

Case C — **one of the three triangles** in the input set (`f0` only).
Crossability of `e_spine`: 1 of its 3 radial faces is FACE_MARK-tagged
→ count is 1 → not crossable. `f0`'s other two edges are also not
crossable (their radials are radial-1; even if `f0` is FACE_MARK,
that's only 1 input face on the radial, not 2). `f0` is a singleton
region, skipped. Mesh unchanged.

#### 3.3.2 Reading the predicate against §4

The predicate's "exactly 2" rule is **the walker's contract with the
merge primitive**: every region the walker emits has interior shared
edges with `rlen == 2` (where `rlen` counts input-set faces on the
edge's radial) and only such edges. The merge primitive's §4.3
defensive reject (`rlen > 2` → fail) therefore never fires through the
walker — it is a backstop for callers that bypass the walker (e.g. a
direct call to the many-input merge with a hand-built face array). In
the BMOP-wrapped flow the §4.3 reject is dead code on the success
path; what matters is the merge primitive's `rlen == 2` interior-edge
branch (§4.1), which has *two* sub-cases depending on the edge's
*total* radial cycle length (§4.1 step 2).

This shared-edge-count rule replaces the older "non-manifold edges are
not crossed" framing (used elsewhere in the dissolve family —
[`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §3 row 5 — where the predicate
is genuinely a binary "manifold edge yes / non-manifold edge no" because
that operator's input is edges, not faces). Dissolve-faces' walker is
sharper: it crosses non-manifold edges *when the input set happens to
provide exactly two consumers for the merge*.

### 3.4 The walker's edge mask

The walker is initialised with a face-mask (FACE_MARK, set on every
input face) but **no edge mask** — every edge is a candidate to cross,
subject only to the "must have exactly two faces both of which are
FACE_MARK-tagged" rule above. This means the operator does not consult
edge tags, edge attributes, or boundary status when partitioning; only
face-membership in the input set and the radial cycle of the edge being
crossed.

---

## 4. The per-region merge

For each multi-face region (§3.2), the operator calls the **many-input**
`BM_faces_join` (see [`../BMESH_API.md`](../BMESH_API.md) §5) with the
full region as input. This is a different primitive from the per-edge
`BM_faces_join_pair` used by dissolve-edges and dissolve-verts — see
§4.5 for the comparison.

### 4.1 What `BM_faces_join` does, conceptually

The primitive computes the **boundary** of the input region (every edge
exactly one of whose radial-cycle faces is in the input set) and the
set of **interior shared edges** (every edge exactly two of whose
radial-cycle faces are in the input set). Both predicates count
input-set membership on the radial cycle, not total radial-cycle
length — see §4.1.5 for why the *total* length still matters at step
2 even though it is not part of the boundary/interior classification.
It then:

1. Allocates a new face whose corner cycle is the boundary, traversed
   in a winding consistent with the input faces' windings. The winding
   is reconstructed from the boundary edge set (an Eulerian chaining
   from a chosen start edge); §4.1.5 covers the per-corner attribute
   transfer that aligns the new face's loops with the corresponding
   source loop, including the case where two adjacent source faces use
   their shared interior edge in the same direction.
2. Kills the interior shared edges' corner loops on the merged-away
   input faces. The interior edge itself is killed **only if its total
   radial cycle, post-loop-removal, is empty** — i.e. only when no
   out-of-region face also uses the edge. When the interior edge has
   out-of-region radial loops (the non-manifold-edge-keep-alive
   sub-case discussed below), the edge survives with its radial cycle
   reduced to those surviving loops.
3. Kills the old face headers (the input faces themselves).
4. Kills any vertex that was *only* incident to edges killed by step
   2 (a vertex surrounded on all sides by killed interior edges with
   no surviving edges escaping). A vertex whose disk includes a
   surviving non-manifold-edge-keep-alive edge is **not** killed even
   if its other incident edges were all interior.

The merged face inherits the **per-face customdata of the first input
face** (in the order passed to the call). The surviving boundary loops
on the merged face keep *their own* per-loop customdata, unchanged from
their source faces (each boundary loop sat on the perimeter of exactly
one input face, and that face's per-loop customdata at that corner
becomes the per-loop customdata at the same corner on the merged face).

### 4.1.5 Cross-face winding alignment at interior edges

Each interior shared edge `e_int` of the region has, by construction
(§3.3's "exactly 2 input faces on the radial"), two input-face loops
on its radial cycle — call them `l_a` on face `f_a` and `l_b` on
face `f_b`. Because faces are oriented (their loop cycle has a
direction), `l_a` and `l_b` each traverse `e_int` in some direction
along its endpoint pair `(v0, v1)`. There are exactly two cases:

- **Opposite-direction case** — `l_a` traverses `e_int` as `v0 → v1`
  and `l_b` traverses it as `v1 → v0` (or vice versa). Equivalently,
  `l_a.start_vert != l_b.start_vert` at the shared edge: the two loops'
  shared-edge start vertices differ. This is the geometrically
  natural case: a manifold mesh's two adjacent faces' shared edge is
  always traversed in opposite directions by the two faces' loop
  cycles, because that's what makes their orientations consistent
  across the edge. Most real-world inputs land here.

- **Same-direction case** — `l_a` and `l_b` both traverse `e_int` as
  `v0 → v1`. Equivalently, `l_a.start_vert == l_b.start_vert`. This
  arises when the
  two faces have inconsistent windings across the shared edge — they
  both think `v0 → v1` is the "outgoing" direction. Most often this is
  a non-manifold or hand-built mesh where face orientations were not
  reconciled, but it can also arise post-edit (e.g. after a
  reverse-face operation on one of the two).

The merged face's winding is *determined by the boundary cycle*
(step 1) — it doesn't depend on the source faces' windings at the
interior edges, because the interior edges are not part of the
merged face's boundary. So the merged face is always well-oriented
regardless of which case obtains.

What *does* depend on the case is **how step 1's per-loop attribute
transfer aligns each merged-face boundary loop with its source loop**.
For each boundary loop `l_new` of the merged face on some boundary
edge `e_b`, the transfer must find the source loop on `e_b` — i.e.
the loop on the input-face side of `e_b`'s radial — and copy
per-loop attributes from it. The two endpoints of `e_b` are shared
between `l_new` and the source loop; whether they're in the same or
opposite order on the two loops determines which corner of the source
maps to which corner of the merged face. The transfer's per-corner
"same-vert vs other-vert" check (`l_source.start_vert == l_new.start_vert`?)
routes to the right source corner.

For an implementor distilling this rule, the operative test is at
each shared-edge crossing:

```rust
// Two loops on the same edge, one from each adjacent face.
let same_direction = l_a.start_vert == l_b.start_vert;
```

When `same_direction == false` (the common case), the two loop cycles
mesh together along `e_int` as-is: walking `l_a`'s cycle until `e_int`
and then stepping onto `l_b`'s cycle gives a continuous traversal of
the union region's boundary. When `same_direction == true`, the two
cycles do not mesh directly — splicing them would yield a
self-intersecting traversal of the union boundary. The reconciliation
is to reverse one face's loop cycle before splicing (an implementor
choice that may be deferred via the boundary-reconstruction strategy
of step 1, which doesn't splice the source loops at all; or made
explicit via a pairwise-splice strategy that does — see §9 for the
trade-offs).

Either way the *output* mesh is identical: the merged face is the
same n-gon with the same winding (determined by step 1's boundary
chaining) and the same per-corner attributes (copied per the
"same-vert vs other-vert" routing above). The same-direction case is
purely an internal scheduling concern for the surgery, not an
observable difference in the result.

### 4.2 The "double face" check

After `BM_faces_join` constructs the merged face, it scans the mesh for
a pre-existing face whose corner cycle is identical to the merged face's
boundary. If one exists, the merged face is a **double** — a face that
duplicates an already-present face's topology. In that case, the
operator:

1. **Keeps** the pre-existing face (so its customdata is preserved).
2. **Kills** the newly constructed merged face.
3. Uses the pre-existing face as the "result" reported in `region.out`.

This handles the corner case where the input region wraps around an
existing face — e.g. a "fin" geometry where the union of the input
faces' boundaries happens to coincide with a third unrelated face's
perimeter.

### 4.3 Successful versus failed merges

`BM_faces_join` returns the merged face on success and a null sentinel
on failure. Failure modes the operator must handle:

- **Too many input faces share an edge (`rlen > 2`).** Let `rlen(e)`
  be the number of input-set faces on edge `e`'s radial cycle (the
  same count §3.3 uses). When any edge of any input face has
  `rlen > 2` — i.e. three or more input faces all share that edge —
  the primitive declines immediately. `rlen > 2` is the **input-set
  predicate**, not "the edge has > 2 total radial faces": an edge
  with a radial cycle of length 5 has `rlen == 2` if only two of
  those five faces are in the input set, and crosses successfully
  (§4.1 step 2's keep-alive branch). The `rlen > 2` reject fires only
  when the input set itself contributes more than two faces to one
  edge's radial.

  In the BMOP-wrapped form, this case is **never reached on the
  success path** — the region walker (§3.3) pre-filters: an edge with
  `rlen > 2` would not be crossed (the predicate requires exactly 2,
  not more), so input faces sharing such an edge get partitioned into
  separate regions and the merge primitive sees each sub-region with
  `rlen ≤ 2` everywhere. The primitive's own `rlen > 2` reject is a
  defensive backstop for callers that bypass the walker (e.g. direct
  many-input merge from external code with a hand-built face array
  spanning a non-manifold spine).
- **Boundary that fails to chain into a simple cycle.** The merged
  face's perimeter is computed from the input's boundary edges (every
  edge with exactly one input face). When those boundary edges cannot
  be sorted into a single simple Eulerian cycle around the union
  region (the boundary-edge winding-sort step cannot produce a
  consistent winding and returns false),
  `BM_face_create_ngon` returns null and the merge fails. This catches
  pathological boundary shapes — disconnected components, missing
  edges due to fixture bugs, or perimeters that fork at a shared
  vertex.
- **Genus > 0 union** (face with a hole). BMesh's face representation
  does not permit a face with an interior hole loop, so a region whose
  union *encloses* an unselected interior face manifests as a
  disconnected boundary (outer loop + hole loop) which the
  boundary-chaining step above rejects.

On failure, the operator **leaves the failed region's input faces
intact** — they are not deleted by the cleanup step (§5), so they
survive in the post-operator mesh just as they were pre-operator.

### 4.4 What does NOT fail: shared two-edges with a consumed pinch vertex

A natural intuition is that two faces sharing **two adjacent edges**
that meet at a vertex `v_pinch` would produce a "C-shape pocket" merge
failure — the would-be merged perimeter pinching at `v_pinch`. In
practice the merge often **succeeds**: the two interior shared edges
*and* the shared pinch vertex (whose every incident edge was interior
to the region) are all killed by `BM_faces_join`'s cleanup steps (§4.1
steps 2 + 4), and the merged face's perimeter is the simple cycle
through the remaining boundary edges.

Example: a quad `{0,1,2,3}` and a triangle `{0,1,2}` share edges
`{0,1}` and `{1,2}`. The vertex `1` has only `{0,1}` and `{1,2}` as
incident edges — both interior — so step 4 of `BM_faces_join`
(`§4.1`) kills it. The merged face's perimeter is `{0,2,3}` — a clean
triangle. **Result: merge succeeds, vert 1 gone, one triangular face
left where two were before.** No "pinch" appears in the output because
the pinch vertex itself was consumed.

The genuine failure cases of §4.3 are the non-manifold-edge case and
the boundary-cannot-chain case; the operator does **not** specifically
fail on "two faces share two edges" inputs unless those inputs happen
to also trigger one of those underlying conditions.

### 4.5 Why `BM_faces_join` and not `BM_faces_join_pair`

Dissolve-edges (`DISSOLVE_EDGES.md` §6.4) calls `BM_faces_join_pair`
once per input edge — pairwise. Dissolve-verts
(`DISSOLVE_VERTS.md` §6.3) does the same, once per spoke around the
input vert. Both could in principle have called `BM_faces_join` with all
their per-region inputs at once and got the same final mesh; the
choice of pairwise call was a per-edge complexity tradeoff (`O(per-pair
perimeter)` per call, with `k` calls; the union-perimeter cost
amortises to the same `O(total perimeter)` regardless).

Dissolve-faces, by contrast, has no per-edge iteration to run — its
input is *regions*, not edges, and the natural primitive is the
whole-region merge. The many-input call also handles the double-face
detection (§4.2) and the partial-region failure modes (§4.3) in one
shot, which the pairwise form does not do. So the choice here is the
opposite of dissolve-edges': use the many-input primitive precisely
because there's no per-edge intermediate state to maintain.

The two primitives produce the same canonical merged mesh on inputs
where both succeed; their difference is in *how* they handle failure
and in *which* face's customdata survives (the first face in the list
for the many-input form; the first-passed loop's face for the pairwise
form — see [`../BMESH_API.md`](../BMESH_API.md) §5).

---

## 5. Cleanup

After every region has been processed (`BM_faces_join` called once for
each region of size ≥ 2; singleton regions skipped per §3.1; failed
regions left intact per §4.3), the operator runs a cleanup pass to
delete the input faces that have been *successfully* merged.

The implementation uses a per-face flag (FACE_ORIG, set on every input
face during region walking; cleared on the merged-face survivor of each
successful merge and on every input face of each failed merge) and then
issues a single `delete` operator scoped to FACE_ORIG-flagged faces with
context `DEL_FACES`. The effect of `delete` with `DEL_FACES` is to kill
the flagged faces themselves but leave their boundary edges and verts
alone — an exact match for the dissolve-faces intent, since the
boundary edges and verts of a merged region are now on the merged face's
boundary and must survive.

If no successful merge happened (every region was either a singleton or
a failure), the cleanup step is short-circuited — the `delete` operator
is not invoked.

The cleanup also does *not* run a garbage-collect sweep of the
`VERT_ISGC` / `EDGE_ISGC` style that dissolve-verts and dissolve-edges
use, because `BM_faces_join` itself handles the cleanup of interior
shared edges (manifold sub-case: kill the edge; non-manifold-keep-alive
sub-case: leave the edge with its surviving out-of-region radial loops
— §4.1 step 2) and now-isolated verts (§4.1 step 4) as part of the
merge. The dissolve-faces operator does not flag its own GC bits.

---

## 6. The `use_verts` post-pass

After the cleanup of §5, the operator optionally runs a vertex-collapse
post-pass to handle the "this vertex is now between exactly two edges,
collapse it" case.

### 6.1 The mark-then-collapse pattern

The pass has two sub-phases, with the marks set **before** any merge
happens and the collapses run **after** every merge has been cleaned up:

1. **Pre-merge marking** (sub-phase 0, run before §3). The operator
   iterates every vertex in the mesh and sets the per-vert mark to
   `!BM_vert_is_edge_pair(v)`. That is: a vert is marked iff it was
   **not** already an edge-pair at the time the operator started. The
   marking covers the entire mesh, not just verts touching the input.
2. **Post-merge collapse** (sub-phase 1, run after §5). The operator
   iterates every vertex in the mesh. For each marked vert that **is
   now** an edge-pair (the merges may have demoted it from `≥ 3` edges
   to exactly 2), it invokes the edge-pair-collapse primitive (the
   same `BM_vert_collapse_edge`-style call dissolve-edges'
   `use_verts` uses; see [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §5.3
   and the cross-reference there to [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)
   §6.4).

The two-sub-phase split is essential: a vertex that was *already* an
edge-pair before the operator started is *not* a dissolve candidate.
The merges might leave it as an edge-pair still, but it was already in
that state — collapsing it would alter geometry that has nothing to do
with the merge. By snapshotting `is_edge_pair == false` pre-merge, the
operator carves out exactly the set of verts whose edge-pair-ness was
*caused by the merges*, and collapses only those.

### 6.2 What collapses, in plain shapes

Consider a 3x3 grid of quads. Dissolve faces 4 (the centre) and 5 (its
right neighbour), with `use_verts = true`. The two faces share edge
{4-5-centre, 5-5-right}. After the merge:

- The two source faces become one 6-corner face.
- Vert {top of shared edge} used to have 3 incident edges (one going
  into face 4 above, one going up between face 7 and the new merged
  face, one going down through the new merged face). After the merge,
  it has 3 incident edges still — *not* an edge-pair, not collapsed.
- Vert {bottom of shared edge} same.
- No vert that *was* not edge-pair becomes one — so the `use_verts`
  pass collapses nothing on this fixture.

Now consider dissolving faces 4, 5, 7, 8 (the four bottom-right quads
of a 4x4 grid). The merge produces a single rectangle whose perimeter
includes the verts that used to be in the *interior* of the dissolved
region — those verts had 4 incident edges (each going to one of the
four quads), and all four edges were interior to the dissolved region
and got killed by the merge. Such verts have no remaining edges and
are killed by `BM_faces_join`'s step 4 (§4.1), so the `use_verts`
post-pass does not see them either way.

The case the `use_verts` post-pass *does* catch: dissolve a row of
quads in the middle of a grid, leaving a vert on the outer perimeter
that connected one of the dissolved quads to the grid above. That vert
used to have 3 incident edges (one up into the grid above, two along
the perimeter of two dissolved quads). After the merge, the two
along-the-perimeter edges become one along-the-perimeter edge (they
were on the boundary of the dissolved region, not interior, so they
survive but merge into one continuous segment — wait, no: each edge
survives as itself, the *vert between them* is just sitting on a
straight stretch of the merged face's boundary). The vert now has 2
incident edges (one up, one along) — it became an edge-pair. The
post-pass collapses it.

### 6.3 What does *not* collapse

A vertex that was already an edge-pair pre-merge is not marked, so even
if the merges leave it as an edge-pair (which they will — it had no
input-face-incident edges to alter), it is not collapsed. The
pre-existing edge-pair verts of the mesh are invariant under this
operator.

A vertex that was multi-edge pre-merge and is *still* multi-edge
post-merge is marked but the `is_edge_pair` re-test in sub-phase 1
returns false, so it is skipped.

A vertex that was multi-edge pre-merge and was *killed* by
`BM_faces_join` (its only edges were all interior to the dissolved
region) is gone by the time sub-phase 1 runs — its mark is gone with
the vert.

### 6.4 No chain-walk, no T-junction filter, no angle gate

Compare this to dissolve-edges' `use_verts`
([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §5.1 + §5.2):

- **No chain-walk.** Dissolve-edges walks along chains of pre-existing
  edge-pair midpoints because the user-intended dissolve target may not
  be a literal endpoint of the input edge. Dissolve-faces has no such
  "intended target somewhere else along a chain" concept — the marking
  is mesh-wide and purely "was edge-pair pre-merge". A vert mid-chain
  was already an edge-pair, so the predicate excludes it automatically.
- **No T-junction filter.** Dissolve-edges' T-junction rule
  ([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §5.1 third bullet) protects
  unselected faces from getting their corners collapsed when a chain of
  selected edges happens to touch them. Dissolve-faces does not need
  this because its "merges" never alter unselected faces — only the
  *selected* region's interior topology is touched, so any vert that
  becomes edge-pair as a result was on the boundary between selected
  and unselected. The pre-merge `is_edge_pair` snapshot already
  carves out exactly the verts whose status changed; there's no
  "incidental touch" risk.
- **No angle gate.** Dissolve-edges' `angle_threshold` is a *shape*
  filter (collapse only straight-enough corners). Dissolve-faces is
  purely topological (collapse every newly-edge-pair vert
  unconditionally). The reasoning: the user's intent when dissolving
  *faces* is "merge these into one face" — if a vert ends up
  topologically dispensable as a side effect, remove it. The angle
  test would let the user veto some of those removals on geometric
  grounds; the operator omits it. Callers who want angle-sensitivity
  can run dissolve-edges as a follow-up instead.

The trade-off: dissolve-faces' `use_verts` may produce visually
unexpected results on sharp folds (it will collapse a vert at a 90°
dihedral if the post-merge topology makes it edge-pair). That's the
documented behaviour; users wanting "merge faces but keep my hard
corners" should leave `use_verts = false`.

---

## 7. Per-region outcome summary

For each region (§3), the per-region outcome:

| Region shape | Surgery used | Mesh delta |
|---|---|---|
| Singleton (1 input face) | None — walker skips per §3.1. | No change. |
| Multi-face manifold region (`n ≥ 2`, `i_killed` killed-interior edges, `m` interior-only verts), join succeeds | `BM_faces_join` once on the region. | `−(n−1) F, −i_killed E, −m V`. |
| Multi-face region with one or more non-manifold-edge-keep-alive interior edges (`n ≥ 2`, `i_killed` interior edges with total radial 2, `i_kept` interior edges with total radial ≥ 3), join succeeds | `BM_faces_join` once on the region; §4.1 step 2 keep-alive sub-case fires for each `i_kept` edge. | `−(n−1) F, −i_killed E, −m V`. The `i_kept` interior edges survive on the perimeters of their out-of-region radial faces; verts incident to a surviving keep-alive edge are not killed. |
| Multi-face region, join fails (an edge with `rlen > 2` reached `BM_faces_join`'s defensive backstop, boundary cannot chain into a simple cycle, or genus > 0) | `BM_faces_join` returns null; region is skipped. | No change — the input faces survive. |
| Multi-face region, double face produced | `BM_faces_join` succeeds but the result is a duplicate of an existing face; the duplicate is killed and the pre-existing face becomes the "merged" face for `region.out`. | `−n F, −i_killed E, −m V`. (The `−n` reflects that the new merged face was killed *and* all `n` input faces were killed — net `−n`.) |

With `use_verts = true`, every row above is additionally subject to the
post-pass collapses (§6): every vert that was not-edge-pair pre-merge
*and* is edge-pair post-merge is collapsed, contributing `−1 V` and
`−1 E` per collapse. The number of such verts depends on the region
shape and may be zero (e.g. a single shared-edge merge has no such verts
under normal grid topology) or many (e.g. dissolving a row of quads
across a strip will leave one such vert at each end of the row).

For multi-region input, every row is applied per region independently.

---

## 8. Edge cases

Cases worth calling out:

- **Empty `faces` input.** The operator does nothing visible. The
  pre-merge `use_verts` marking still runs across the whole mesh if the
  flag is set, but with no merges happening, no vert changes from
  not-edge-pair to edge-pair, so the post-pass collapses nothing
  either.

- **Single-face input.** The walker hits a region of size 1 and skips
  it per §3.1. No merge, no cleanup. With `use_verts = true`, the pass
  marks every vert but the post-merge re-test finds none have changed
  status, so nothing collapses. **Net: no-op for this input.**

- **Two faces sharing exactly one edge.** Manifold-pair case;
  `BM_faces_join` succeeds; result is one merged face with
  `n_a + n_b − 2` corners. Identical outcome to dissolving the shared
  edge via `dissolve_edges`'s default-parameter path. Pinning this
  equivalence is the simplest meaningful A/B test for dissolve-faces.

- **Two faces sharing more than one edge.** Often **succeeds** with
  the shared "pinch" vertex consumed by `BM_faces_join`'s cleanup;
  see §4.4 for the worked example. The merge only fails on this
  shape if the resulting perimeter still cannot chain into a simple
  cycle after the pinch vertex is killed, which is rare.

- **Three faces in a row, each sharing one edge with the next.** A
  three-face region. The walker yields the full set; `BM_faces_join`
  consumes all three at once and produces a single merged face with
  `n_a + n_b + n_c − 4` corners.

- **Disjoint input regions.** Each is walked and merged independently
  in input-iteration order. The `region.out` buffer accumulates one
  entry per successful merge; failed regions contribute nothing.

- **L-shaped region** (three quads arranged in an L). All three quads
  share edges pairwise (the corner quad shares one edge with each of
  the two arm quads); the walker visits all three; `BM_faces_join`
  produces a single L-polygon (8 corners for a unit-cell L of three
  quads: 4+4+4 − 2×2 = 8).

- **Input region that includes a face on the mesh boundary.** No
  special handling — boundary edges of the input region are simply
  perimeter edges of the merged face. The merge proceeds as usual; the
  merged face's perimeter includes the boundary edges of the boundary
  input face.

- **Input region whose union encloses an unselected interior face**
  (genus-1 union in the planar sense). `BM_faces_join` fails because
  BMesh faces cannot have holes; the input faces survive.

- **Input that includes a face whose every edge is non-manifold**
  (radial ≥ 3). The walker treats every such edge as a region
  boundary, so the face ends up as a singleton region and is skipped
  per §3.1. The non-manifold-edge faces are not merged with anything.

- **Three or more faces all sharing one edge, all in the input set**
  (a non-manifold "book spine"; e.g. three triangles all incident at
  edge `{v0, v1}`, all three FACE_MARK-tagged). The walker (§3.3) does
  not cross the spine edge because its input-set count on the radial
  is 3, not 2. Each triangle becomes its own singleton region, skipped
  per §3.1. The mesh is unchanged. Even if a caller bypasses the
  walker and hands the merge primitive all three pages at once, the
  primitive's `rlen > 2` check (§4.3) fails the merge and leaves them
  intact.

- **Two of three (or more) faces sharing a non-manifold edge in the
  input set** — e.g. the three-triangle book-spine fixture above with
  only two of the three triangles FACE_MARK-tagged. The walker (§3.3)
  *does* cross the spine because its input-set count on the radial is
  exactly 2. The region is `{f0, f1}`; the merge primitive
  consumes them via §4.1's keep-alive path (§4.1 step 2's "interior
  edge stays alive when total radial cycle has surviving out-of-region
  loops"). Result: one merged 4-corner face replaces `f0` and `f1`;
  the spine edge survives as a now-radial-1 stub on `f2`'s perimeter.
  Mesh delta: `−1 F, 0 E, 0 V`. See §3.3.1 case B for the worked
  walk-through.

- **`use_verts = true` on a fixture where no vert changes status.**
  The pass runs but collapses nothing. The result is identical to
  `use_verts = false` on the same input. This is the canonical "two
  adjacent grid cells merged into a rectangle" case.

- **`use_verts = true` on a "long strip" fixture** — dissolving a row
  of quads in the middle of a grid that connects to perpendicular
  edges at each end. The merge yields a rectangle; the verts that
  used to be at the corners of the dissolved quads on the surviving
  edge between them are now between two surviving edges only —
  edge-pair — and the post-pass collapses them. Net: the rectangle
  becomes a polygon with two fewer corners than the naive merge would
  predict.

- **`use_verts = true` interacting with a pre-existing edge-pair
  vert.** If the mesh has an edge-pair vert at the time the operator
  starts (e.g. an artefact of a previous edit), the vert is *not*
  marked in sub-phase 0 (the predicate is `!is_edge_pair`). Even if
  the merges leave it as an edge-pair still, the post-pass does not
  collapse it. The operator preserves pre-existing edge-pair verts
  unconditionally.

- **`use_verts = true` interacting with a vertex killed by the merge.**
  A vert whose every incident edge was interior to a dissolved region
  is killed by `BM_faces_join` step 4 (§4.1). It was marked in
  sub-phase 0 (it was not edge-pair pre-merge), but by the time
  sub-phase 1 runs, the vert is gone. The mark is gone too. Nothing
  happens; no double-collapse, no use-after-free.

- **Customdata identity on the merged face.** The merged face inherits
  the per-face customdata of the *first input face in the region's
  walker-emit order*. The walker emits faces in BFS / DFS order from
  the seed; the seed is the first input face that hasn't yet been
  visited by another region's walk. So in practice the first face in
  the operator's input slot order that belongs to each region wins
  that region's identity. Pinning this in an A/B test requires
  per-face customdata on the source faces *and* ensuring the input
  faces are passed in the same order to both implementations.

- **Customdata identity on the merged face's boundary loops.** Each
  surviving boundary loop kept its source face's per-loop customdata
  unchanged. The merged face's boundary is a heterogeneous union of
  source faces' boundary loops; cross-pinning per-loop UVs / colours
  on a multi-face region exercises this.

---

## 9. Implementation pseudocode

A whole-of-operator outline. The marking-then-merging-then-collapsing
structure is the same as §3 + §4 + §5 + §6, with the `use_verts`
sub-phase 0 lifted to the top.

```rust
fn dissolve_faces(mesh: &mut Mesh, params: DissolveFacesParams) {
    let input: Vec<FaceRef> = params.faces.iter().collect();

    // §6.1 sub-phase 0 — mark non-edge-pair verts mesh-wide.
    if params.use_verts {
        for v in iter_all_verts(mesh) {
            if !is_edge_pair_vert(mesh, v) {
                mark_vert_for_use_verts(mesh, v);
            }
        }
    }

    // §3 — set the input face tag, then walk to partition into regions.
    for &f in &input {
        mark_face_input(mesh, f); // FACE_MARK | FACE_TAG-equivalent
    }

    let mut regions: Vec<Vec<FaceRef>> = Vec::new();
    for &seed in &input {
        if !is_face_tagged_unvisited(mesh, seed) {
            continue; // already visited by a previous region's walk
        }
        let region: Vec<FaceRef> = walk_island_manifold(mesh, seed);
        if region.len() < 2 {
            // §3.1 — singletons are skipped; walker yielded no second step.
            continue;
        }
        for &f in &region {
            untag_face_unvisited(mesh, f); // FACE_TAG off so we don't re-seed it
            mark_face_orig(mesh, f);       // FACE_ORIG: candidate for cleanup-delete
        }
        regions.push(region);
    }

    // §4 — per-region many-input merge.
    let mut any_success = false;
    for region in &regions {
        let n = region.len();
        match faces_join(mesh, region) {
            Ok((f_new, maybe_double)) => {
                let surviving = maybe_double.unwrap_or(f_new);
                if let Some(_double) = maybe_double {
                    // §4.2 — keep the pre-existing face, kill the new merge result.
                    kill_face(mesh, f_new);
                }
                unmark_face_orig(mesh, surviving); // protect merged face from cleanup-delete
                emit_to_region_out(mesh, surviving);
                any_success = true;
            }
            Err(_) => {
                // §4.3 — leave the region's input faces intact.
                for &f in region {
                    unmark_face_orig(mesh, f); // protect from cleanup-delete
                }
            }
        }
    }

    // §5 — cleanup: delete the still-FACE_ORIG-flagged faces (i.e. the
    // ones whose merge succeeded and which are not the merged-face
    // survivor). Boundary edges and verts of the deleted faces survive.
    if any_success {
        delete_faces_flagged_face_orig(mesh);
    }

    // §6.1 sub-phase 1 — post-merge edge-pair collapse.
    if params.use_verts {
        for v in iter_all_verts_mutable(mesh) {
            if !is_marked_for_use_verts(mesh, v) {
                continue;
            }
            if is_edge_pair_vert(mesh, v) {
                let _ = vert_collapse_edge_and_merge_hidden(mesh, v);
            }
        }
    }
}
```

The two helpers — `walk_island_manifold` and `faces_join` — are the
primitives this operator stands on. Their conceptual shapes:

```rust
// §3 — island walker: visit-set seeded at `seed`; step across edges
// whose radial cycle has exactly two faces, both of which are FACE_MARK
// tagged. Yields the visit set in BFS / DFS order. Returns a region of
// size 1 (just the seed) when no qualifying step exists from the seed.
fn walk_island_manifold(mesh: &Mesh, seed: FaceRef) -> Vec<FaceRef> { ... }

// §4 — many-input face merge. Returns Ok with the merged face and
// optionally a double-of-existing-face marker, or Err on failure
// (§4.3 modes). On success, the input faces and interior edges and
// interior-only verts are gone from the mesh; on failure, nothing is
// modified.
fn faces_join(mesh: &mut Mesh, region: &[FaceRef])
    -> Result<(FaceRef, Option<FaceRef>), JoinError> { ... }
```

The Euler-operator inventory the algorithm conceptually uses (per
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8):

- **JFKE** (many-input form, `BM_faces_join`) — for the per-region merge
  in §4.
- **JVKE** / **edge collapse** (`BM_vert_collapse_edge`) — for the
  `use_verts` post-pass in §6.1 sub-phase 1.
- **Vertex kill** / **edge kill** — internal to `BM_faces_join`'s
  cleanup of interior edges and interior-only verts.
- **Face kill** — for the §5 cleanup-delete of merged-away input faces
  (issued as a `delete` sub-operator with context `DEL_FACES`).

The Euler-operator inventory depends on which surgical strategy the
implementor picks for §4.1, and on whether the input regions stay on
the manifold path or hit the non-manifold-edge-keep-alive sub-case.
Two cases distinguish:

- **Default-parameter manifold path** (every interior edge has total
  radial cycle length 2, i.e. no out-of-region faces share any
  interior edge — the typical "rectangle of grid cells" input). No
  SEMV, no SFME, no loop-reverse, no edge-separate, no
  vertex-separate calls are needed. The region walker plus a
  many-input merge plus the standard cleanup primitives suffices.

- **Non-manifold-edge-keep-alive path** (some interior edge has
  `rlen == 2` but total radial cycle length ≥ 3 — the "two of three
  in the input set" book-spine case, §3.3 case B). The merge surgery
  must:
  - Detach the two doomed input-face loops from the interior edge's
    radial cycle (the edge survives at radial-`k − 2` length, where
    `k` was the original radial cycle length, since 2 of the `k`
    radial loops belonged to merged-away input faces).
  - Keep the interior edge alive (do not call edge-kill on it).
  - Keep the interior edge's endpoint vertices alive if they have any
    other incidence (they will — they're on the surviving radial
    loops). Step 2 of §4.1's "kill verts whose every incident edge
    was interior" predicate filters these out automatically.
  - If using a **pairwise-splice** strategy for the merge surgery
    (splice the two input faces' loop cycles directly through the
    interior edge), invoke a **loop-reverse** on one face's cycle
    when the same-direction case (§4.1.5) applies — otherwise the
    splice produces a self-intersecting boundary.
  - If using a **boundary-reconstruction** strategy (compute the
    union perimeter from boundary edges, build a new face directly
    via an ngon constructor that reorders the boundary edges into a
    simple cycle), the loop-reverse step is unnecessary because the
    source faces' loop cycles are never spliced — the merged face's
    winding is reconstructed from the boundary edges and the source
    loops are simply killed. The same-direction case still has to be
    detected at step 1's per-corner attribute transfer (§4.1.5), but
    only to route attribute copies to the correct source corner.

Other Euler operators not used by either strategy: SEMV
(split-edge-make-vert), SFME (split-face-make-edge), edge-separate,
and vertex-separate are not needed by dissolve-faces in any of its
sub-cases.

The operator is built from a region walker plus a many-input merge
plus the standard cleanup primitives, with the merge surgery
internally choosing between a no-loop-reverse boundary-reconstruction
form and a loop-reverse-on-same-direction pairwise-splice form. The
two strategies produce the same observable output mesh (§4.1.5); the
choice is an implementor's call about which primitives to compose.

---

## 10. Complexity

For a single multi-face region of `n` input faces with total source
corner count `C` and `i` interior edges:

- Region walk (§3): O(`n + i`) — the walker visits each face once and
  inspects each edge of each face once.
- `BM_faces_join` (§4): O(`C`) — the call constructs the union boundary
  (O(`C`)), creates the merged face (O(boundary size)), kills the
  interior edges and loops (O(`i`)), and kills any interior-only verts
  (O(`m` where `m ≤ i`)).
- Customdata handling: O(`boundary size × per-loop customdata size`)
  for the survivor-face's per-loop CD initialisation.

Per-region: O(`C`).

For the operator as a whole over a `faces` input of size `F` partitioned
into `R` regions with total source corner count `C_total`:

- The `use_verts = true` pre-mark scan (§6.1 sub-phase 0): O(`V_mesh`)
  — iterates every vert in the mesh, not just input-incident ones.
- Region partition (§3): O(`F + C_total`) — each input face is visited
  by the walker once; each edge of each input face is inspected at
  least once.
- Per-region merges (§4): O(`C_total`) cumulative.
- Cleanup-delete (§5): O(`F`) — `delete` iterates the FACE_ORIG-flagged
  set, which is bounded by the input size.
- The `use_verts = true` post-collapse (§6.1 sub-phase 1): O(`V_mesh`)
  for the iteration, plus O(per-collapse surgery) per actual collapse.

Total: O(`V_mesh + C_total`) when `use_verts` is set (the mesh-wide
scans dominate); O(`F + C_total`) when off.

The persistent allocations are the input face buffer, the
per-region face buffer (one per region), the BMOP flag-bit layer (one
bit per relevant element kind), and (when `use_verts` is set) no
explicit candidate-vert collapse buffer — the post-pass iterates the
mesh's vert table directly and collapses in-loop.

The dominant constant factor on practical inputs (dissolving a
contiguous 10x10 grid of quads into one face) is the per-loop customdata
copy that `BM_faces_join` does on each surviving boundary loop; the
topological surgery itself is a fixed set of pointer reroutings per
loop and is dwarfed by the customdata cost.

---

## 11. Equivalence and testing

Two dissolve-faces implementations are considered compatible if, for
every operator-parameter tuple and every input mesh, the post-dissolve
meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Customdata identity on each merged face.** The first face in the
  region's walker-emit order wins per `BM_faces_join`'s many-input
  convention (§4.1). Two implementations must walk each region in
  matching order — the BFS / DFS seed and step order is what
  determines "first". For practical A/B testing this means: pass the
  input face set in matching order, and ensure both walkers' seed
  selection (typically "first unvisited input face") follows the same
  iteration order.
- **`region.out` enumeration order.** The output buffer tracks per-merge
  successful results in walker-completion order. Implementations that
  re-order the input internally will emit `region.out` in a different
  order; the canonical comparison treats this buffer as set-equality,
  not list-equality.
- **Iteration order of the `use_verts` post-pass.** Sub-phase 1 walks
  the mesh's vert table in mesh-iteration order and collapses in-loop;
  each collapse modifies the surrounding topology. For most inputs this
  is benign (each collapse is local and doesn't change other
  candidates' edge-pair status), but a pathological case where two
  candidate verts are direct neighbours through a shared edge could
  see different results in different iteration orders. The canonical
  comparison's tolerance forgives this when the final merged mesh is
  topologically equivalent.

Strong A/B cases to cover (building on the fixtures in
`bmesh-compat-tests/src/fixtures.rs`):

- **Two adjacent quads of a grid → one rectangle.** The simplest
  manifold-pair case. Pin the per-region surgery on a 3x3 grid with
  faces 0 and 1 (the two bottom-row quads sharing edge {1,4}).
  Result: a 6-corner rectangle.

- **Three quads in an L-shape → one L-polygon.** Pick faces 0, 1, 2
  of a 3x3 grid (bottom-left, bottom-right, top-left) — they form an
  L. The walker visits all three (each is manifoldly connected to the
  next via a shared edge); the merge yields an 8-corner L-polygon.

- **Single-face input → no-op.** Pick face 0 of any fixture; the
  walker yields a singleton; the operator returns the mesh unchanged.

- **Two disjoint regions, two pairs of faces.** Pick faces 0+1
  (bottom row) and 7+8 (top row) of a 3x3 face grid; the operator
  emits two disjoint regions and merges each independently. Result:
  the bottom and top rows each become a single rectangle; the middle
  row is unchanged.

- **Non-manifold "book spine", all three pages input → all faces
  survive.** Build a fixture with three triangles all sharing one
  edge (the "3-page book"), with all three triangles in the input
  set. The walker's input-set count on the spine is 3, not 2, so
  the spine is not crossed; the input partitions into three
  singleton regions per §3.3 case A + §3.1, so no merge is
  attempted. (For callers that bypass the walker: the merge
  primitive's `rlen > 2` check (§4.3) backstops the same outcome.)
  Either way: result unchanged. Pin the §3.3 case A + §3.1 path.

- **Non-manifold "book spine", two of three pages input → merge with
  the spine edge surviving.** Same 3-page fixture, but only two of
  the three triangles in the input set. The walker's input-set
  count on the spine is exactly 2, so the spine is crossed; the
  region is the two input triangles; the merge primitive's §4.1
  step 2 keep-alive branch fires, killing the two input faces'
  spine loops but leaving the spine edge alive on the third
  triangle's perimeter. Result: one merged 4-corner face replaces
  the two input triangles; the third triangle is unchanged; the
  spine edge survives as a now-radial-1 stub. Pins the §3.3 case B
  + §4.1 step 2 keep-alive path. This is the test that distinguishes
  the §3.3 "exactly 2" predicate from the older "non-manifold edges
  are not crossed" predicate the rest of the dissolve family uses.

- **`use_verts = true` on a fixture where the merge creates an
  edge-pair vert** — dissolve a row of quads where one of the
  perimeter verts of the merged region was previously a 3-valence
  T-junction with an unselected vertical edge. After the merge, that
  vert has only the vertical edge plus one along-the-merged-face
  edge = 2 — the post-pass collapses it.

- **`use_verts = false` baseline of the above** — same input,
  flag off, pin the contrast (the perimeter vert survives).

The C-shape pocket and the `use_verts` cases together exercise the
two distinguishing axes of dissolve-faces relative to dissolve-edges:
the many-input failure mode and the simpler-than-dissolve-edges'
edge-pair collapse predicate.

---

## 12. Sequencing in the dissolve family

Dissolve-faces is the third and structurally simplest of the three
dissolve operators in this guide:

- **dissolve-verts** ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)) — input is
  a vert set; the operator merges the **fan** of faces around each input
  vert. Per-vert classification dispatch (§3) routes to fan-join,
  edge-collapse, wire-edge-sweep, or no-op. Uses pairwise
  `BM_faces_join_pair` for the per-spoke merge. Optional pre-passes:
  `use_face_split`, `use_boundary_tear`. Introduces the **GC bit**
  cleanup discipline.

- **dissolve-edges** ([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md)) — input is
  an edge set; the operator merges the face pair flanking each input
  edge. **One pairwise merge per input edge.** Optional pre-pass:
  `use_face_split` (vert-centred, not edge-centred). Optional
  post-pass: `use_verts` (with chain-walk + T-junction filter +
  `angle_threshold` gate). Reuses the GC infrastructure.

- **dissolve-faces** (this document) — input is a face set; the
  operator merges each manifoldly-connected **region** of input faces
  into one face. **One many-input merge per region.** Optional
  post-pass: `use_verts` (purely topological — no chain-walk, no
  T-junction filter, no angle gate). Does *not* use the GC
  infrastructure of the first two: `BM_faces_join` cleans up its own
  interior edges and verts, and the cleanup of merged-away input
  faces uses the standard `delete` sub-operator with `DEL_FACES`
  context.

The three operators sit at three increasingly-coarse granularities of
input: per-vert (a point), per-edge (a 1-cell), per-face-region (a
2-cell complex). The merge primitives they use track that granularity:
pairwise per spoke for dissolve-verts, pairwise per shared edge for
dissolve-edges, many-input per region for dissolve-faces.

The `use_verts` post-pass appears in both dissolve-edges and
dissolve-faces, but with **different** marking predicates and
**different** filter machinery:

- **dissolve-edges' `use_verts`** ([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md)
  §5.1): driven by the *input edge set*, with anti-degeneration
  guard, chain-walk, T-junction filter, and angle-threshold gate.
  Targets the verts adjacent to dissolved edges that the user
  "probably meant" to dissolve too.
- **dissolve-faces' `use_verts`** (this document §6.1): driven by the
  *mesh-wide pre-merge edge-pair predicate*, with no filters. Targets
  every vert whose edge-pair-ness was *caused by* the merges,
  unconditionally.

The two passes share only the surgical primitive — `BM_vert_collapse_edge`
— and not the candidate-selection logic.

When `dissolve_limit` and `dissolve_degenerate` (the remaining two
dissolve operators) land, they extend this family with:

- **dissolve_limit** — input is faces / edges / verts of the entire
  mesh; the operator filters them to those whose dissolve would keep
  the mesh's geometry within a specified angle tolerance, then runs
  the appropriate dissolve. Layers a *geometric* filter on top of the
  three operators here.
- **dissolve_degenerate** — input is the whole mesh; the operator
  finds zero-length edges and zero-area faces and removes them via
  cascading dissolves. Layers a *degeneracy detection* pass on top
  of the three operators here.

Both will be cross-linked from this document's §1 once their guides
land.
