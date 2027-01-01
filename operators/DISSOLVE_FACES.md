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

The operator emits one output buffer, `region.out`: the faces that the
successful merges end on. That is the union or, where the union has a
double, the adopted face (§4.2). Each face is listed once, though several
regions can end on it (§3). Failed regions contribute nothing. The buffer
is used by BMesh's selection-flush framework and may be ignored by
downstream consumers of the topology alone.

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
   |  f_a  |  f_b  |  f_c  |       -->      |       f_merged        |
   |       |       |       |                |                       |
   +-------+-------+-------+                +-----------------------+
           ^       ^
           e1      e2   <- the two interior shared edges

   n_a + n_b + n_c source corners.          The merged face has
   2 interior shared edges (e1, e2).        n_a + n_b + n_c - 4 corners
   Each interior edge contributes 1         (one corner per source face
   corner per source face it borders,       per interior edge is consumed).
   so 4 corners are consumed by the
   two interior edges.
```

The `n` faces in the region are replaced by one face `f_merged` whose
boundary is the **symmetric difference** of the input perimeters — every
edge that bounded an input face is on the merged perimeter except those
that bordered exactly *two* input faces on its radial cycle (the
interior shared edges). `f_merged` is a **freshly constructed** face laid
over that boundary, not a recycled input handle.

The interior shared edges are where all the subtlety lives, and §4.1.3
gives the exact rule. In outline: an interior edge is deleted when it is
genuinely manifold (nobody outside the region uses it); it is **left
completely untouched** when an out-of-region face also uses it; and a
vertex buried entirely inside the region is deleted instead of its
edges, taking them with it. **Input faces are never deleted directly**
— they die only as collateral of those edge and vertex deletions, which
means a region face that sits on none of them **survives the join**
(§4.1.4). The *operator* then cleans such survivors up in a separate
pass (§5), so the two surfaces have different deltas — see below.

For an `n`-face region, the **operator** (`dissolve_faces`) yields:

- **−(n − 1) faces** (`n` source faces replaced by 1) — counting §5's
  survivor mop-up, without which this would not hold;
- **−(i_total − i_kept) edges**, where `i_total` is the number of
  interior shared edges of the region and `i_kept` is the number of
  those that are **kept alive** — interior edges whose *total* radial
  cycle was ≥ 3, where two input faces met but an out-of-region face
  also used the edge (the §4.1.3 keep-alive case). Every other interior
  edge dies. Note it does **not** matter, for the count, *which* of the
  two deletion channels killed it: an interior edge is either collected
  directly into `kill_edges`, or it dies inside the disk of a
  region-enclosed vertex that was collected instead (§4.1.3). §7 spells
  out why those two channels **partition** the dying-edge set;
- **−m vertices**, where `m` is the number of region-enclosed vertices
  (§4.1.3) — verts with no line of sight out of the region. A vert
  incident to any boundary edge or any keep-alive edge is not one.

The **primitive** (`BM_faces_join`) yields the same deltas *only when*
every input face is incident to a collected edge or vertex. When some
input face is not, the primitive leaves it alive and the face delta is
correspondingly `−(n − 1) + (survivors)`, which can be zero or even
positive. §4.1.4 works the fixture; §3.3.1 case B works the extreme one,
where the join deletes nothing whatsoever and its net effect is `+1 F`.

If the input contains `k` disjoint connected regions, the surgery is
the per-region surgery applied independently `k` times.

Degenerate regions where the merge primitive fails outright (more than
two input faces on one edge's radial cycle; a union perimeter that will
not chain into a simple cycle; a union that would need a hole) cause the
operator to decline the merge on that region, and the region's input
faces survive intact — see §4.3 and §7. The "two of three input faces
share a non-manifold edge" case is **not** such a failure: the walker
crosses it (§3.3) and the join succeeds, via §4.1.3's keep-alive case.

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
> across an edge that input faces use exactly twice (regardless of how
> many other faces sit on that edge's radial cycle).

The predicate counts the loops of input faces on the radial cycle, not
the cycle's total length — see §3.3 for the full statement and the
worked book-spine example. The walk never crosses an edge with three or
more input uses, but a region can still contain one, and its join is then
declined (§4.3).

Every region is found before the first join. The regions are then joined
in the order they were found, which is the order of their first faces in
the `faces` slot. Finding a region after an earlier one has been joined
can give a different mesh, because the join takes input faces off their
edges. Take three quad pages on a spine, with a flap on page 0's outer
edge, and dissolve all four faces. The spine has three input faces, so
only page 0 and the flap merge, and three faces are left. After that join
the spine has two input faces, and a new walk would merge pages 1 and 2
across it.

The stored regions stay valid while the joins run. No face is in two
regions, and a join removes only edges and vertices whose every face is in
its own region (§4.1.3). It deletes no face of another region and changes
no corner, winding or loop head there. It does change which other faces
sit on a later region's edges: input faces that die leave them, and a new
union arrives unless a double is adopted (§4.2). So apply §4.1.3's tests when a region is joined, not when it is
found.

The order shows when several regions have the same perimeter. If no face
with that perimeter exists yet, the first successful join's union stays,
with that region's face data and winding, and each later region adopts it
as its double (§4.2). If one exists, every region adopts it.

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
`BM_faces_join`. The region is listed breadth-first from its seed, the
region's first face in the `faces` slot. Each face visits its edges from
its loop head, and each crossable edge (§3.3) appends the face across it
if that face is not yet listed. The order matters: the first face
supplies the union's per-face data, and the first boundary edge met
supplies its winding and loop head (§4.1.2).

### 3.3 The crossability predicate, in full

The walker's step rule, stated as the implementor would write it:

> **Crossability is defined on the pair `(edge, input-set)`, not on
> `edge` alone.** An edge `e` is crossable iff exactly two of the loops
> on `e`'s radial cycle belong to input faces, regardless of the radial
> cycle's total length.

To test this, mark every input face before the walk begins, and count the
loops on `e`'s radial cycle whose face is marked.

Loops and faces give the same count unless a face uses `e` twice, as when
its boundary runs along `e` and straight back. That face counts twice. If
one other input face is on `e`, the count is 3 and `e` is not crossed. If
none is, the count is 2 but there is no face to step to. Counting faces
instead would cross in the first case, and the join would then decline the
whole region (§4.3), including faces that merge without that step.

The "exactly 2" gate subsumes both the manifold case and the
"two-of-three" non-manifold case under a single rule, and excludes the
"all-three" non-manifold case:

| Radial cycle length | Input-face loops on radial | Crossable? |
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
shared edge (its **over-shared** defensive reject fires immediately), so
the walker does not cross such an edge. The join can still fail, for such
an edge in the region or for the region's boundary (§4.3).

#### 3.3.1 The book-spine example

Three triangles `f0`, `f1`, `f2` all share a single non-manifold spine
edge `e_spine = {v0, v1}`. The spine has exactly **two** endpoints,
`v0` and `v1`; every triangle's base corners land on those same two
verts, and each triangle's third corner (`v_top0`, `v_top1`, `v_top2`)
is its own. Three coplanar triangles cannot share one edge in a flat
drawing, so the picture below is a *hinge*: the spine `{v0, v1}` is the
book's binding and the three triangular pages fan out of the plane. The
drawing below is the view **down the hinge**, flattened onto the page:
`f0` splayed up-left, `f1` splayed up-right, `f2` hanging straight down.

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
pages are input decides whether the hinge edge is crossable (count the
input pages on the radial), and the surviving page (if any) is what keeps
the hinge edge — and its endpoints `v0`, `v1` — alive after a merge.

Case A — **all three triangles** in the input set. Crossability of
`e_spine`: 3 of its 3 radial faces are input → count is 3 → **not
crossable**. From `f0`'s seed, the walker tries to step across `e_spine`
and fails (and across `f0`'s other two edges, which are boundary edges
with radial-1 cycles — those have at most 1 input face on them, also not
2). `f0` becomes a singleton region, skipped per §3.1. The walker then seeds `f1`,
yields singleton, skips; seeds `f2`, yields singleton, skips. No merge.
Mesh unchanged.

Case B — **two of the three triangles** in the input set
(`f0` and `f1`; not `f2`). Crossability of `e_spine`: 2 of its 3 radial
faces are input → count is 2 → **crossable**. From `f0`'s seed, the walker
steps across `e_spine` to `f1`. The region is `{f0, f1}`.

This is the case where the folklore reading of the merge primitive is
most spectacularly wrong, so trace it against §4.1.3 rather than
assuming. The region `{f0, f1}` has exactly one interior edge — the
spine, an **interior edge** (two input faces on its radial). Ask §4.1.3's
question of it:

- Is either endpoint region-enclosed? Endpoint `v0`'s disk contains
  `{v0, v_top0}`, a one-face boundary edge → no. Same for `v1`. **Neither
  endpoint is region-enclosed.**
- Is the spine's *total* face count ≤ 2? No — it is **3** (`f2` is still
  on it). → **the keep-alive case: nothing is collected.**

So `kill_edges` and `kill_verts` are **both empty**. The primitive
constructs the union face from the four boundary edges (`{v0, v_top0}`,
`{v_top0, v1}`, `{v1, v_top1}`, `{v_top1, v0}`), which chain into the
quad `v0 → v_top0 → v1 → v_top1` — and then **kills nothing**, because
there is nothing in either kill set. `f0` and `f1` are *not* incident to
any collected edge or vertex, so per §4.1.4 they **survive**.

Result of the **primitive** on this region: the mesh gains a quad and
loses nothing. All three pages `f0`, `f1`, `f2` are still there, and the
new quad lies across `f0` and `f1`, overlapping both. Mesh delta:
**`+1 F, 0 E, 0 V`** — the join is purely *additive* here. (A three-page
book starts at 5 V, 7 E, 3 F and ends at 5 V, 7 E, **4 F**.)

Result of the **operator** (`dissolve_faces`) on the same input:
`−1 F, 0 E, 0 V` — the intuitive answer, but reached by a different
road. The operator's §5 cleanup pass deletes the input faces that the
join left alive, so `f0` and `f1` are removed after the join, leaving
the union quad and `f2`. The three-page book ends at 5 V, 7 E, **2 F**.
The spine survives throughout. It is *interior* to the region, so it is
never on the union quad's perimeter at all — and once `f0`'s and `f1`'s
loops go with them, it ends as a **radial-1 stub** on `f2`'s perimeter
alone.

The gap between those two answers — `+1 F` for the primitive, `−1 F`
for the operator — is entirely the work of §5's cleanup delete, and it
is the reason §5 exists. Do not attribute the face removal to the join.

Case C — **one of the three triangles** in the input set (`f0` only).
Crossability of `e_spine`: 1 of its 3 radial faces is input
→ count is 1 → not crossable. `f0`'s other two edges are also not
crossable (only `f0` is on them). `f0` is a singleton
region, skipped. Mesh unchanged.

#### 3.3.2 Reading the predicate against §4

The predicate's "exactly 2" rule is **the walker's contract with the
merge primitive**: every edge the walker crosses becomes an **interior
edge** of the emitted region in the merge primitive's own classification
(§4.1.1). The rule covers only
the edges the walker crosses. A region can also contain an over-shared
edge that was not crossed, and the join then declines it (§4.3).
Otherwise, what matters is what the primitive does with the region's
**interior** edges, and that is the three-way collection rule of §4.1.3,
which turns on the edge's *total* radial cycle length and on whether
either endpoint is region-enclosed.

The walker's contract does not promise that the join succeeds. Nor does it
promise that a successful join consumes every face in the emitted region:
a region whose faces are strung together through keep-alive chords is
perfectly admissible to the walker, and the join will leave some of those
faces alive (§4.1.4). The walker admits such regions; §5 is what cleans up
after them.

This shared-edge-count rule replaces the older "non-manifold edges are
not crossed" framing (used elsewhere in the dissolve family —
[`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §3 row 5 — where the predicate
is genuinely a binary "manifold edge yes / non-manifold edge no" because
that operator's input is edges, not faces). Dissolve-faces' walker is
sharper: it crosses non-manifold edges *when the input set happens to
provide exactly two consumers for the merge*.

### 3.4 The walker's edge mask

The walker is initialised with a face-mask (the mark on every input face)
but **no edge mask** — every edge is a candidate to cross,
subject only to §3.3's count of input-face loops. This means the operator
does not consult edge tags, edge attributes, or boundary status when
partitioning; only face-membership in the input set and the radial cycle
of the edge being crossed.

---

## 4. The per-region merge

For each multi-face region (§3.2), the operator calls the **many-input**
`BM_faces_join` (see [`../BMESH_API.md`](../BMESH_API.md) §5) with the
full region as input. The pairwise form calls it with two faces (§4.5).

### 4.1 What `BM_faces_join` does, conceptually

> **Read this section carefully if you are implementing the primitive.**
> The single most counter-intuitive fact about the many-input join is
> that **it never deletes an input face directly**. It deletes a
> *collected set of edges and vertices*, and the input faces die only
> as **collateral damage** of those kills. A region face that happens
> to sit on none of the collected edges and none of the collected
> vertices **survives the join** — and the freshly-built union face is
> laid down *on top of it*, overlapping it. §4.1.4 works a fixture
> where exactly this happens, and §4.1.3 gives the rule that predicts
> it. Every earlier revision of this document claimed otherwise; the
> claim was wrong and is corrected here.

#### 4.1.1 The three edge classes

Every edge of every input face is classified by its **region count** —
the number of loops on that edge's radial cycle whose faces are in the
region. §3.3's walker counts the same way, over the whole input. Three
classes exhaust the possibilities (an edge of an input face has at least
one such loop by construction, so a region count of zero cannot arise):

| Class | Region count | Role |
|---|---|---|
| **boundary edge** | 1 | goes on the union face's perimeter |
| **interior edge** | 2 | a candidate for deletion — routed by §4.1.3 |
| **over-shared edge** | 3 or more | the primitive **declines the merge** (§4.3) |

Note that an edge's class says nothing about its *total* radial cycle
length. A boundary edge may be non-manifold (one input face plus several
out-of-region faces); an interior edge may be non-manifold too, and
whether it is decides its fate in §4.1.3.

Throughout this document, "region count" always means the count above.
The **total face count** of an edge is the number of loops on its radial
cycle, in the region or not. Both counts take a face twice if it uses the
edge twice. Elsewhere "two input faces on an edge" means two such uses.

#### 4.1.2 The four steps

The primitive does exactly four things, in this order:

1. **Collect** the deletion sets — one set of edges (`kill_edges`) and
   one set of vertices (`kill_verts`) — by the rule in §4.1.3. This
   step *decides* what dies; nothing has been modified yet.
2. **Construct** the union face: a brand-new face whose corner cycle is
   the boundary-edge set chained into a simple cycle. Take the input
   faces in order, each from its loop head: the first boundary edge met
   is the union's first side, run in that face's direction, and the
   union's loop head is the corner where that side starts. Where input
   faces are wound opposite ways, the union takes that face's winding.
   The union is a *fresh* face, not a recycled input handle. Its
   per-face attributes are seeded from the **first input face** in
   the order passed to the call. Its per-corner attributes are
   transferred from the source loop found on each boundary edge's
   radial (§4.1.5 covers the winding-alignment rule that picks the
   right source corner). If the boundary cannot be chained into a
   simple cycle, the primitive fails here (§4.3) and nothing has been
   modified.
3. **Kill every edge in `kill_edges`.** An edge kill takes with it
   *every face on that edge's radial cycle*. This is the cascade that
   deletes input faces.
4. **Kill every vertex in `kill_verts`.** A vertex kill takes with it
   every edge in the vertex's disk, and each of those edge kills takes
   its radial faces. A second cascade, for the same purpose.

Note what is **absent** from that list: there is no step that walks the
input array and kills the faces. Steps 3 and 4 are the *only* way an
input face dies. (This is the contract of the primitive's **deleting**
mode — the mode `dissolve_faces` and the FFI shim use, and the only mode
the rest of this document describes unless it says otherwise. The
non-deleting mode inverts exactly this property; see §4.1.6.)

#### 4.1.3 The collection rule — which edges and vertices are killed

For each interior edge `e_int` (§4.1.1), ask one question first:

> **Is either endpoint of `e_int` a *region-enclosed* vertex?**

A vertex is **region-enclosed** when its entire neighbourhood lies
inside the region: it has at least one edge; **no** incident edge is a
wire edge or a boundary edge (every incident edge carries at least two
faces); and **every face on every incident edge's radial cycle is in the
input set**. Informally: the vertex is buried in the region's interior
with no line of sight to the outside world. The centre vertex of a 2x2
block of grid quads, with all four quads selected, is the canonical
example.

The answer routes to one of exactly three outcomes:

- **No endpoint is region-enclosed, and `e_int`'s _total_ face count is
  ≤ 2** (i.e. the edge is genuinely manifold: the two faces on it are
  the two input faces and nobody else). → **`e_int` joins `kill_edges`.**
  Killing it cascades into its two input faces, which is how they die.

- **No endpoint is region-enclosed, and `e_int`'s _total_ face count is
  > 2** (out-of-region faces also use this edge — the non-manifold
  chord). → **Nothing is collected at all.** The edge is not killed
  (killing it would take the out-of-region faces down with it, which the
  primitive refuses to do), and no vertex is collected in its place. The
  edge is simply *left alone*: it keeps every one of its radial loops,
  including the loops of the two input faces on it — **unless those
  faces are killed via some other edge of theirs.** This is the
  **keep-alive** case, and it is the sole source of the survivor
  behaviour in §4.1.4.

- **Some endpoint _is_ region-enclosed.** → **That vertex joins
  `kill_verts`** (deduplicated), **and `e_int` is _not_ added to
  `kill_edges`.** The edge dies anyway, as part of the vertex's disk,
  when step 4 kills the vertex. Collecting both would be a double kill.

Three consequences are worth stating explicitly, because they are what
make the rule coherent:

- **A region-enclosed vertex's disk consists entirely of genuinely
  manifold interior edges.** Take any edge `e` in the disk of a
  region-enclosed vertex `v`. By the predicate, `e` has at least two
  faces and *every* face on its radial is in the input set — so `e`'s
  region count equals its total face count. That count cannot be ≥ 3
  (that would make `e` an over-shared edge, which a region that joins
  cannot contain — the primitive declines outright on one, §4.1.1). So it is exactly 2: `e` is an interior edge
  whose total face count is 2 — the genuinely manifold kind. **A disk
  edge of a buried vertex is therefore never a boundary edge and never a
  keep-alive edge.** This is what licenses the "kill the vertex *instead
  of* the edge" shortcut: everything the vertex kill drags down was
  destined to die anyway.

- **An endpoint of a keep-alive edge can never be region-enclosed.** The
  keep-alive edge is in that vertex's disk, and it carries at least one
  out-of-region face on its radial — which is precisely what the
  region-enclosed predicate forbids. So the second and third bullets
  above can never fire for the same edge, and a vertex kill can never
  cascade through a keep-alive edge and take an out-of-region face with
  it. The two channels are disjoint by construction.

  Put together with the previous bullet, the two channels don't merely
  avoid overlapping — they **partition** the dying-edge set. Every
  interior edge that is not keep-alive dies exactly once: through
  `kill_edges` if neither endpoint is buried, and inside a buried
  endpoint's disk otherwise. §7's arithmetic rests on this.

- **The primitive never merges "across" a keep-alive edge.** A
  keep-alive edge is not a hinge that two faces are spliced through; it
  is a piece of topology the primitive steps around and leaves in place.
  The two input faces on it are related only by both being *inside* the
  union face's perimeter — which is a geometric coincidence, not a
  surgical one. An implementation that reaches the union by chaining
  pairwise merges through interior edges cannot reproduce this: a
  pairwise merge across the chord *necessarily* consumes both its faces.
  This is the load-bearing reason the union must be **constructed from
  the boundary**, not **spliced from the inputs** (see §9, and
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9's
  "mint once" property).

#### 4.1.4 The survivor rule, and a worked trace

Put the two channels together and the deletion rule for faces falls out
as a **derived** property rather than a primitive one:

> **An input face is killed by the join if and only if it is incident to
> at least one collected edge or at least one collected vertex.**
> Equivalently: iff it has at least one interior edge that is *genuinely
> manifold* (total face count ≤ 2), or at least one region-enclosed
> vertex on its corner cycle. An input face with neither **survives**,
> and the union face overlaps it.

Worked trace — **a row of three quads with a non-manifold chord.** This
is the smallest fixture that separates the true rule from the "all
inputs die" folklore. (It is a straight *row*, not the L of §8 and §11 —
that shape has no chord and is a different fixture.) Verts `0..7` lie in
the `z = 0` plane; verts `8..11` carry two quad fins out of plane.

[![The join removes 1–4 and adds the octagon 0 → 1 → 2 → 6 → 7 → 3 → 4 → 5 → 0. The quad f2 still follows 2 → 6 → 7 → 3 → 2. Both fins remain on 2–3.](../assets/illustrations/dissolve-faces-survivor-light.webp)](../assets/illustrations/dissolve-faces-survivor-light.webp)

*Before, the input row runs from `f0` through `f1` to `f2`.
The fins on 2–3 extend up to 8–9 for `f3` and down to 10–11 for
`f4`. Lines that cross without a dot pass at different depths.
After the join, the heavy outline encloses the new octagon.
Each inset dot starts an arrow around `f2`. This quad overlaps the
right end of the octagon. Cleanup in §5 removes `f2`.*

<details markdown>
<summary>Text diagram</summary>

```
   The row, seen face-on (z = 0). The chord {2,3} is the ONLY edge drawn
   with a doubled glyph (#). It carries two extra fins (f3 at +z, f4 at
   −z) that are NOT in the input set — seen end-on here, they fold out of
   the page from the chord to their far rims 8-9 and 10-11.

     5 ------- 4 ------- 3 ------- 7      input set = { f0, f1, f2 }
     |         |         #         |
     |   f0    |   f1    #   f2    |      f0 = 0, 1, 4, 5
     |         |         #         |      f1 = 1, 2, 3, 4
     0 ------- 1 ------- 2 ------- 6      f2 = 2, 6, 7, 3   <- the survivor
               ^         ^
             {1,4}     {2,3}              f3 = 2, 3, 9, 8    (+z, not input)
           manifold    radial-4 chord:    f4 = 3, 2, 10, 11  (−z, not input)
           interior    f1, f2, f3, f4
           edge

   12 V (0..11), 16 E, 5 F.  The octagon 0-1-2-6-7-3-4-5 is the region's
   boundary; the chord {2,3} and the manifold edge {1,4} are its only
   two interior edges.
```

</details>

Classify each edge of each input face (§4.1.1):

- `{1,4}` — on `f0` and `f1`, both input → region count 2 → **interior
  edge**. Endpoint `1` has `{0,1}` in its disk, a one-face boundary edge
  → not region-enclosed. Endpoint `4` has `{4,5}`, likewise → not
  region-enclosed. **Neither endpoint is region-enclosed**, and the
  edge's total face count is 2. → **`{1,4}` joins `kill_edges`.**
- `{2,3}` — on `f1` and `f2` (both input) *and* on `f3` and `f4` (both
  out of region) → region count is **2** (the count is over the *input
  set*), so it is an **interior edge**, not an over-shared one; the join
  does **not** fail. Endpoints `2` and `3` each have one-face boundary
  edges in their disks, so neither is region-enclosed. Total face count
  is **4 > 2**. → **the keep-alive case. Nothing is collected.**
- Every other edge of `f0`, `f1`, `f2` carries exactly one input face →
  region count 1 → **boundary edge**. There are eight of them: `{0,1}`,
  `{1,2}`, `{2,6}`, `{6,7}`, `{7,3}`, `{3,4}`, `{4,5}`, `{5,0}`.
- No vertex anywhere in this region is region-enclosed (every one of
  `0..7` touches a boundary edge). → **`kill_verts` is empty.**

So `kill_edges = { {1,4} }` and `kill_verts = { }`. Now run the steps:

- **Construct** the union from the eight boundary edges. They chain into
  the simple cycle `0 → 1 → 2 → 6 → 7 → 3 → 4 → 5`: an **octagon**
  spanning the whole row, *including f2's territory*. The chord `{2,3}` is
  an interior edge, so it is not on the union's perimeter.
- **Kill `{1,4}`.** Cascade: `f0` and `f1` die.
- **`kill_verts` is empty.** Nothing further dies.
- **`f2` was never touched.** Its only interior edge was the keep-alive
  chord; it had no region-enclosed vertex. It is still in the mesh,
  sitting *underneath* the octagon.

Final mesh: the octagon, the still-live `f2`, and the two fins `f3`,
`f4` — **four faces**, down from five. The face delta is `−1 F` (two
faces cascade-killed, one fresh union minted) where the folklore
"all three inputs die" would predict `−2 F`. Edges: `−1 E` (only
`{1,4}`; the chord survives). Verts: `0 V`. The union genuinely
overlaps `f2`, so the mesh is briefly self-overlapping. That is the
primitive's contract; §5 explains why the *operator* built on top of it
does not leave the mesh in that state.

The same rule bites even harder on a region whose interior edges are
*all* keep-alive: then `kill_edges` and `kill_verts` are both empty,
**nothing is deleted at all**, every input face survives, and the join's
only effect is to *add* the union face — a `+1 F` delta. §3.3.1 case B
works that fixture.

The merged face inherits the **per-face customdata of the first input
face** (in the order passed to the call) — note this is the first input
face, *not* the survivor, and it holds even when the first input face is
one of the ones the cascade kills. The union's boundary loops take their
per-loop customdata from their source loops on the corresponding
boundary edge (each boundary edge has exactly one input face on it by
definition, so the source is unambiguous).

#### 4.1.5 Cross-face winding alignment at interior edges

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

The merged face takes its winding from the first boundary edge the
construct step meets (§4.1.2), not from the interior edges. If every
interior edge is the opposite-direction case, all the input faces share
that winding. Across a same-direction edge the two faces are wound
opposite ways, so the merged face cannot run with both. On a boundary
edge where it runs against the input face, it clashes with any neighbour
outside the region that the input face agreed with.

The case also decides **how the construct step's per-loop
attribute transfer aligns each merged-face boundary loop with its source
loop**.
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
self-intersecting traversal of the union boundary, and the
reconciliation is to reverse one face's loop cycle before splicing.

The reference does **not** splice. It builds the union from the boundary
edge set and never touches the source faces' loop cycles, so the
loop-reverse question never arises for it; the same-direction check
survives only as the per-corner routing test for the attribute transfer
above.

> **Do not read this as licence to splice pairwise instead.** An earlier
> revision of this document claimed the boundary-reconstruction strategy
> and a pairwise-splice strategy "produce the same observable output
> mesh, so the choice is an implementor's call". **That is false**, and
> the falsehood is load-bearing. The two strategies agree only when
> every interior edge of the region is genuinely manifold. They diverge
> exactly on the §4.1.3 keep-alive case: a pairwise splice across a
> keep-alive chord *necessarily consumes both faces on it*, whereas the
> reference never merges across such an edge at all and leaves one (or
> both) of those faces standing (§4.1.4). Where they disagree, the
> pairwise result is a *different mesh* — a different face count, and a
> union face of a different perimeter. **Construct from the boundary.**
> See §9 and [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
> §9's "mint once" property, which makes the same point from the radial
> entry-order side.

#### 4.1.6 The `delete` parameter — the primitive's other mode

The many-input join takes a boolean `delete` alongside its face array
(see [`../BMESH_API.md`](../BMESH_API.md) §5). Everything above describes
`delete = true`, which is what `dissolve_faces` passes, what the FFI shim
passes, and what any caller wanting "merge these faces" means. It is
worth being precise about the other mode anyway, because the parameter's
name invites the wrong guess.

**The arity guard comes first, before either mode.** The primitive checks
the size of the face array *before* it classifies anything, and two sizes
never reach the mode fork at all:

- **An empty array is rejected.** Nothing is constructed, nothing is
  killed, the call fails (§4.3's null sentinel). This is a caller error,
  not a topological failure.
- **A one-face array is an identity no-op.** The primitive mints **no**
  union, kills **nothing** — in *either* mode — and hands the single
  input face straight back as the result. The returned handle *is* the
  input handle.

The one-face case matters because §4.1.6's description of the
non-deleting mode ("iterate the input array and kill each entry") is
otherwise read as unconditional. It is not: an implementor who applies it
literally at `n = 1` kills the lone face and mints a fresh union over its
own perimeter. The **face count** would coincide (`−(1 − 1) = 0` either
way), so a count-only test sees nothing — but the returned face's
*identity* differs (a fresh handle, not the input's), its per-corner data
has been re-transferred, and its perimeter edges have re-seated radial
entries. That is a visible divergence, and it hides from exactly the
assertions a delta-focused test makes. Guard the arity, then fork on the
mode.

(This is the *primitive's* contract. The **operator** never hands it a
one-face array — §3.1 skips singleton regions before the call — so §7's
singleton row is about a merge that never happens, not about this guard.
The two are different statements at different surfaces.)

**The array's entries must also be distinct.** The primitive takes the
input as a *set* of faces and does not de-duplicate it. A face listed twice
puts each of its boundary edges on the outline twice. No cycle can use an
edge twice, so the join is refused, in either mode and calling form, if the repeated face has
a boundary edge. An edge is one if the input faces, each counted once, have exactly one side
on it (§4.1.1). An edge with both its sides on the repeated face is therefore not one, even if
no other input face uses it. What the join collected stays marked, as after any
refused join. This holds for a direct caller too: `[0, 1, 2]` listed twice is refused, and so is
that list with `[2, 1, 3]` added.

- *The list holds one face only, repeated.* The join is always refused. If every edge has both
  sides on the face, there is no outline, which is a refusal as well. The pairwise join
  across an edge with both sides on one face is this case (§4.5,
  [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7).
- *The list has other faces, and the repeated face has no boundary edge.* The repeat adds
  nothing to the outline, and the join goes as without it. The deleting mode kills each
  collected element once, so `[0, 1, 2]`, `[1, 0, 3, 4]`, `[2, 1, 4, 5]`, `[0, 2, 5, 3]` and the first again give
  `[3, 4, 5]`. So do `[0, 1, 3, 1, 2]`, `[1, 0, 4, 5]`, `[2, 1, 5, 6]`, `[0, 2, 6, 4]` and the
  first again, which give `[4, 5, 6]`: both sides of `{1, 3}` are on the first face, and the join
  deletes vertex 3 with the edge. The non-deleting mode kills the face twice, the second time
  through a freed handle. In that mode a port should refuse any list with a repeat, before it
  changes the mesh.

The region walker (§3.3) emits each face once, so an operator
that sources its array from the walker satisfies this for free; a
hand-built array does not.

With `n ≥ 2`, `delete` does **not** mean "delete the input faces". It
selects *which elements the primitive removes*, and the two modes remove
**disjoint** kinds of thing:

| Mode | What the primitive removes | How input faces die |
|---|---|---|
| `delete = true` (the deleting mode) | the collected edges (`kill_edges`) and the collected vertices (`kill_verts`) | **by cascade**, as collateral of those kills — so a face incident to neither **survives** (§4.1.4) |
| `delete = false` | **every input face, by name** | **directly**; there are no survivors |

Read the second row carefully. In the non-deleting mode the primitive
skips both cascades entirely and instead kills each face in the input
array **explicitly, by name**. The classification of §4.1.1–§4.1.3 still
happens — the boundary edge set is needed to construct the union either
way — but nothing it collects is removed. The union face is constructed
identically. Only the *deleting* is different.

> **The word "collected", fixed.** Throughout this document **collected**
> names the *output of §4.1.3's classification* — the `kill_edges` and
> `kill_verts` sets — and nothing else. It is **mode-independent**: both
> modes classify the region identically and collect identically. The mode
> decides only whether the collected sets are **removed**. So "the
> collected centre vertex" is a true statement of a `delete = false` call
> even though that call removes nothing; the vertex is collected and left
> standing. (The complementary error is just as common and is why the
> convention is worth pinning: a **keep-alive** interior edge is collected
> into *nothing* by *either* mode — see §4.1.7. "Interior" and "collected"
> are different predicates.)

**The by-name kills run strictly last.** They occupy the same slot in the
four-step order (§4.1.2) that the two cascades occupy in the deleting
mode: *after* the union has been constructed, and *after* the per-loop
attribute transfer has read its sources (§4.1.2 step 2, §4.1.5). This is
not a stylistic ordering — it is a precondition. The transfer reads each
boundary loop's per-corner data **off the input faces' own loops**, so an
implementor who takes "iterate the input array and kill each entry" as
the mode's *definition* and runs it first destroys every source the
transfer needs and mints an under-initialised union. The mode changes
*what* is killed, never *when*: classify → construct → transfer → kill,
in both modes.

Two further consequences follow, and they are the two things a test on
this axis has to look at.

**(a) There are no survivors.** §4.1.4's survivor exists only because in
the deleting mode a face dies *by cascade*, and a face incident to
neither kill-set is never reached by one. The non-deleting mode does not
depend on reachability at all: it iterates the input array and kills each
entry. **Every input face dies, on every region shape** — that is the
mode's whole postcondition, and it is exactly the property §4.1.4 says
the deleting mode does *not* have. The two modes invert each other on it:
the deleting mode is guaranteed to leave the edges and verts tidy and may
leave a face behind; the non-deleting mode is guaranteed to leave no face
behind and *will* leave edges and verts untidy.

**What that does _not_ license is a universal face-delta claim.** "No
survivors" is about *which faces die*; the delta additionally counts what
was *minted*, and the mint is not unconditional. State the domain:

| Non-deleting call, with `n ≥ 2` | Faces killed | Union minted and kept | Face delta |
|---|---|---|---|
| Succeeds; no double, or a double under the **report** form (§4.1.7) | `n` (by name) | 1 | **`−(n − 1)`** |
| Succeeds; a double resolved by **reuse** (§4.1.7) | `n` (by name) | 0 — the fresh union is minted and then killed; the pre-existing coincident face is returned in its place | **`−n`** |
| Fails (§4.3: over-shared edge, no boundary edge, or the boundary will not chain) | 0 | 0 | **`0`** |

So the naive `−(n − 1)` holds **on a successful join of `n ≥ 2` faces
whose double, if any, is not resolved by reuse**. A reuse-resolved double
costs one face more (`−n`, the same extra face §4.2 and §7's "double face
produced" row already price in — the input faces die by name regardless,
so the double's cost is *additive* here, not an alternative to it), and a
failed join costs nothing. This is not pedantry: §5's mop-up is a
*detector* built on precisely this arithmetic (it fires on the excess of
the actual face count over the predicted one), and the A/B tests on this
axis assert face counts **by value**. Get the domain wrong and the
detector mis-fires on exactly the inputs it exists for.

Within that domain, §5's mop-up would have nothing to do — there is no
survivor for it to find.

**(b) The interior geometry is stranded, not disconnected.** Take a
region-interior edge (§4.1.1: exactly two input faces on its radial).
After the join, both of those faces are dead — killed by name — and the
edge is still there, holding whatever radial loops it had that did *not*
come from the input set:

- A **manifold** interior edge (total face count 2, i.e. its radial was
  the two input faces and nothing else) loses both of them and is left
  with an **empty radial cycle**: it becomes a **wire edge**, dangling
  inside the union face's territory.
- A **keep-alive** interior edge (§4.1.3 — the chord whose radial also
  carries out-of-region faces) keeps exactly those out-of-region faces.
  It is not a wire edge; it is an ordinary edge that has lost **both** of
  its input-face loops. Neither mode *deletes* this edge — but do not
  read that as "the two modes agree here". They agree the edge
  **survives**; they disagree about its **radial contents**, which is
  what a test on this axis actually reads.

  The deleting mode removes an input-face loop from the chord only when
  the cascade happens to reach that face *through some other edge of it*.
  The non-deleting mode removes **both**, unconditionally, because both
  faces die by name. So whenever a keep-alive chord carries a §4.1.4
  **survivor**, the modes leave different radials on it. §4.1.4's
  row-of-three is the demonstration and is not a special fixture: with
  `delete = true` the chord `{2,3}` ends carrying the survivor `f2` plus
  the two fins — radial **3**; with `delete = false` `f2` is killed by
  name, and the chord ends carrying the two fins alone — radial **2**.
  Same edge alive in both, different cycle on it.

  The precise statement, then: on a keep-alive chord the non-deleting
  mode loses **both** input-face loops, while the deleting mode loses
  only those whose faces the cascade reached by another route.

A **region-enclosed** vertex (§4.1.3's second channel) keeps its
**entire disk**, because every edge of that disk is by definition a
region-interior edge and none of them were removed. It survives as a
**wire vertex** — a vertex whose incident edges all still exist and all
now bound no face — sitting at the hub of a little wire fan inside the
union. It is *not* a **loose** vertex in this guide's sense (§4.4:
"loose" means *no incident edges at all*): the non-deleting mode strands
geometry, it does not disconnect it. A caller that wants the vertex gone
must sweep the wire fan first, at which point the vertex becomes loose
and can be killed.

Worked examples, both used as A/B fixtures:

- **A 2×2 block of quads** (9 V, 12 E, 4 F; the centre vertex is buried,
  the four spokes are its whole disk). `kill_edges` is **empty** —
  every interior edge has the buried centre as an endpoint, so §4.1.3
  routes it to the vertex channel — and `kill_verts = { centre }`.
  With `delete = true`: killing the centre takes its four spokes, which
  take all four quads, leaving the union square alone — **8 V, 8 E,
  1 F**. With `delete = false`: the classification is *identical* (the
  centre is collected just the same), it is simply not acted on — the
  four quads die by name, and the union square stands over **four wire
  spokes meeting at a wire vertex** — **9 V, 12 E, 1 F**. Same one face, same perimeter;
  one extra vertex and four extra (now face-less) edges. This is the
  clearest demonstration of the axis, because it exercises *both* the
  wire-edge and the wire-vertex leftovers at once.
- §4.1.4's **row-of-three** fixture (12 V, 16 E, 5 F). With
  `delete = true` the join ends at **4 faces** (the survivor `f2` still
  alive) and **15 edges** — the manifold interior edge `{1,4}` is gone,
  the chord is kept, and the chord's radial is **3** (`f2` + the two
  fins). With `delete = false` it ends at **3 faces** (`f0`, `f1`, `f2`
  all killed by name; the union and the two fins remain) and **16 edges**
  — `{1,4}` survives as a **wire edge** stranded inside the octagon,
  while the chord survives with a radial of **2** (the fins alone). Note
  the face delta here is `−(n − 1) = −2` (5 F → 3 F) and *not* `−n`:
  there is no double on this fixture. Note too that the edge count and
  the chord's radial *both* differ between the modes even though neither
  mode deleted the chord — this is the (b) contrast in numbers.
- §4.4's **pinch** fixture. With `delete = true` the pinch vertex is
  consumed. With `delete = false` it is still there, joined to the
  union's perimeter by two wire edges.

**Who actually calls this mode — and why it matters to a port.** The
non-deleting mode is not a curiosity with no users. Among the dissolve-family
operators that call the many-input join **at all**, it is the **majority**
convention: three pass `delete = false`, and only `dissolve_faces` passes
`delete = true`. A port of any of the three that quietly substitutes a
deleting join is porting a different algorithm. (One further family member,
[`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md), never calls the join at
all — it is a collapse / ear-clip pass — so it is outside this count, and no
statement here about "the family" should be read as reaching it.)

- [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §6.4 merges each input edge's
  face pair with `delete = false`, and then sweeps the orphaned geometry
  itself in its phase-5 garbage collection (§6.5 steps 1–2: kill the
  GC-seeded edges whose radial is now **empty**, then the GC-seeded verts
  whose disk is now **empty**).
- [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.3 does the same for each
  radial-2 spoke around the dissolved vertex, and sweeps in its §6.4 GC
  pass — which is what actually removes the spokes *and the dissolved
  vertex itself*.
- [`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md) §5.2 does the same for every
  edge it pops off its cost heap, and sweeps in its own §5.4 cleanup
  (kill every edge that became wire and was not wire on entry; kill any
  endpoint left isolated).

All three are exactly the caller this mode is *for*: one that wants the
guaranteed "every input face is gone" postcondition — no §4.1.4 survivor
can appear behind its back, **whatever the region shape**, and *that*
unconditionality is the point (the deleting mode reaches the same
postcondition at these three sites too, but only because of what their
gates happen to guarantee about the region — see "could a deleting join
leave a survivor here?" below) — and that intends
to sweep the orphaned wire geometry on its own schedule, because it has
bookkeeping (op-flag bits, a heap-table, an input array of vert
candidates) that must stay coherent across the surgery and would be
corrupted by a cascade firing inside the primitive.

The operator that does **not** use it is `dissolve_faces` itself: it
wants the tidy mesh, so it takes the cascade, and it handles §4.1.4's
survivor in its own §5 pass. Within the family it is the **exception**,
not the rule. The rest of this document assumes `delete = true` throughout
— but read that as "the rest of *this operator*", not "the rest of the
family".

**A sweep is not automatically the same thing as a cascade**, and a port
must check rather than assume. The two coincide only when the sweep's
reach covers everything the classification collected: every collected
edge does end with an empty radial and every collected vertex does end
with an empty disk (that is what "collected" means, §4.1.3), so a sweep
whose *seed set* is a superset of the collected sets removes precisely
what the cascade would have. All three operators above are built so that
it is, though each for its own reason:

- **dissolve-limit**'s sweep is *unseeded* and mesh-wide (it reaps every
  edge that became wire and was not wire on entry, and every endpoint left
  isolated), so the superset property is trivial.
- **dissolve-edges**' GC seed is *both full face perimeters* of every
  input edge. Every element either kill-set of that pair's join can name
  lies on one of those two perimeters — an interior edge of the pair is on
  both, and a buried vertex is a corner of both — so the seed contains
  them.
- **dissolve-verts**' seed is the least obvious of the three, because it
  is per-*fan* rather than per-edge-pair: phase 1 (§6.1 of that document)
  walks every loop of the dissolved vertex and flags each loop's vert and
  edge, so the seed is the union of the **full perimeters of every face in
  the fan**. Each side of a pairwise join is a face of that fan or a union
  made by an earlier join, whose outline is made of edges of the faces it
  replaced. So every
  element either of *that* join's kill-sets can name still lies inside the
  original seed. (Newly minted union faces bring no new edges or verts:
  the union is constructed over boundary edges that already existed, §4.1.2.)
  The seed is therefore a superset for every join in the fan, not just the
  first.

Where a port's own sweep is narrower than that — or absent — the modes are
**not** interchangeable, and §4.4's pinch is the fixture that shows it: with
`delete = true` the pinch vertex is *collected and consumed*, whereas
with `delete = false` it is left standing on two wire edges, and a sweep
that only reaps verts with an **empty** disk will not touch it until
those two edges have been reaped first.

**Could a deleting join leave a survivor here?** The superset argument
above covers the *edges and verts* the two modes disagree about. It says
nothing about **faces**, and faces are the asymmetric half: the
non-deleting mode's by-name kill can never leave a §4.1.4 survivor, the
deleting mode's cascade *can* — and no sweep in any of the three
operators would clean one up, because all three GCs reap only **edges and
verts, never faces**. A port that swaps the mode is therefore only safe if
it can show that **a survivor is unreachable at its call sites**. It can,
and here is the derivation, because it is the one thing that licenses the
substitution:

The derivation assumes that no earlier join of the run has marked the shared
edge or a vertex on it
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Marks left by a
join*). A deleting join passes over marked elements, so it can keep both inputs
even across a manifold edge. The non-deleting form that BMesh uses here ignores
the marks. A port that uses the deleting form at these sites must ignore them
too.

All three call sites join **exactly two faces** — the loop pair of a
single manifold edge. So take `n = 2`, a region of `f_a` and `f_b`:

1. **A successful join implies the pair shares at least one interior
   edge.** If it shares none, every edge of both faces is a boundary edge
   of the region, and the union's boundary is *two* disjoint cycles (or a
   figure-eight, if the faces touch at a vertex) — which will not chain
   into a simple cycle, so the join **fails** and deletes nothing (§4.3).
2. **If that shared edge is manifold, the cascade takes both faces.**
   Feed the edge through §4.1.3. Either *no endpoint is region-enclosed* —
   and then the ≤ 2-total-faces test passes by manifoldness, so the edge
   itself is collected into `kill_edges` — or *some endpoint is
   region-enclosed*, and that vertex is collected instead. **Either
   collected element is incident to both faces**: the edge carries `f_a`
   and `f_b` on its radial by construction, and a region-enclosed endpoint
   of it is a corner of both. So the cascade of step 3/4 reaches both, and
   both die. No survivor.
3. **This is universal over the pair's shape.** It does not care whether
   the pair shares exactly one edge, or two (§4.4's **pinch**, where the
   collected element is the buried vertex and the edges ride down inside
   its disk), or more. One manifold shared edge is all the argument needs.

**The one escape** — and it is real. Suppose *every* edge the pair shares
is **keep-alive** (total radial ≥ 3). Then no shared edge is collected;
and no vertex is either, because a region-enclosed vertex's disk consists
entirely of *genuinely manifold* interior edges (§4.1.3's first
consequence), of which this pair has none. Both kill-sets are **empty**,
the deleting join builds the union and destroys nothing, and **both inputs
survive underneath it** — §7's `s == n` row, instantiated at `n = 2`
(`+1 F, 0 E, 0 V`). Under the non-deleting mode the same input loses both
faces by name. This is the sharpest divergence the two modes have.

**All three operators exclude the escape by gating before they call.**
Dissolve-edges skips any edge with no loop *pair*; dissolve-limit re-tests
manifoldness at pop time; dissolve-verts only fires on radial-2 spokes. In
every case the shared edge that motivated the call is manifold **by
construction**, so step 2 applies and the escape cannot be entered. That —
not any property of the join itself — is why substituting the deleting
mode at these three sites is *gate-blind* rather than wrong.

Two corollaries a port should internalise:

- **The safety is the caller's, not the primitive's.** It is contingent on
  the gate. Widen any of these three to an `n > 2` region, or to an edge
  that was not manifold-tested, and the substitution becomes a live bug
  whose symptom — a stranded input face lying under the merge result,
  forever, because the GC never looks at faces — is exactly the kind of
  corruption that surfaces three operators later.
- **No A/B test can pin this**, in either direction. The survivor case is
  *unreachable* through these three operators, so there is no input that
  makes the mode difference observable at their surface; and the mode's
  own discriminating fixture (the §4.4 pinch) is reaped identically by
  their sweeps, per the superset argument. The pinch A/B pins are worth
  having — they hold the *agreement* down against a future narrowing of a
  sweep — but the no-survivor half of the claim is a proof obligation, not
  a test obligation, and it lives here in prose because there is nowhere
  else it can live.

#### 4.1.7 `delete` and double-reporting are independent axes

The many-input join has **two** boolean-ish parameters, and they are
frequently conflated because both are about "what the primitive cleans
up on its way out". They are orthogonal, and a reader who has only met
one of them will mis-predict the other.

The second axis is the **double out-parameter** of §4.2 — and note that
it is not a flag at all: the choice is made by *whether the caller passes
somewhere to write the answer*. Supplying the out-parameter selects the
**report** behaviour (both faces are left standing, and most callers leave it at
that; only `dissolve_faces` resolves the overlap). Omitting it selects the **reuse** behaviour (the primitive
resolves the overlap itself: it kills the union it just built and returns
the pre-existing coincident face in its place — customdata, flags and
all). See §4.2, and note the §9 consequence: the per-loop attribute
transfer is skipped **only** in the reuse case, because only there is the
freshly-built union about to die.

The four combinations, all reachable. **Read the table under its
precondition:**

> **The double column is conditional on a double existing at all.** A
> "double" is a pre-existing face whose edge cycle coincides with the
> union's boundary (§4.2), and on the overwhelming majority of inputs
> there is **no such face**. When there is none, the *report* and *reuse*
> forms do **exactly the same thing** — both return the fresh union, and
> they are indistinguishable but for the out-param write (report writes a
> null; reuse has nowhere to write). The two columns diverge **only** on
> a fixture that actually carries a coincident face. Everything the
> right-hand column says about "the pre-existing face" is therefore
> premised on one being found; with no double, it says nothing at all.

Note also that the `delete` column's phrasing is about the **collected**
sets (§4.1.3's `kill_edges` / `kill_verts`), never about "interior edges"
as a class. A keep-alive interior edge is collected into *nothing* and is
therefore **untouched by the cascade** — it is not one of the things that
"cascades away" in the `delete = true` row, and it is not one of the wire
edges in the `delete = false` row either (it keeps its out-of-region
faces). Conflating "interior" with "collected" is the single error class
this document has had to retract most often (§4.1.5's splice, §5.2's
delete context); the table says *collected* and means it.

| | **report** (out-param supplied) | **reuse** (out-param omitted) |
|---|---|---|
| **`delete = true`** | `dissolve_faces`' calling form, and the FFI shim's. The **collected** edges / verts cascade away (a keep-alive chord is untouched); §4.1.4 survivors possible. *If a double is found*, it is handed back beside a live union; if not, the union is simply returned. | The **collected** edges / verts cascade away (a keep-alive chord is untouched); §4.1.4 survivors possible. *If a double is found*, it is **returned as the result** and the fresh union is killed; if not, the fresh union is returned and this cell equals the report one. |
| **`delete = false`** | Every input face dies by name; no survivors; the **collected** edges and verts are left standing as wire edges and wire verts (a keep-alive chord stands too, but with a face still on it — not wire). *If a double is found*, it is handed back beside a live union; if not, the union is simply returned. | Every input face dies by name; no survivors; the same wire leftovers. *If a double is found*, it is returned as the result, the fresh union is killed, and the leftover wire geometry sits inside **it** — and the face delta is `−n`, not `−(n − 1)` (§4.1.6(a)). If not, the fresh union is returned and this cell equals the report one. |

Three of the four cells have callers. `(delete = true, reuse)` has none. §4.2
lists each caller with its cell and with what it leaves when there is a double.
Do not model `delete` and the double fork as one parameter.

Four things to hold on to:

1. **The return value's identity differs between the two double
   behaviours.** Under *report*, the returned face is always freshly
   minted, so it is necessarily distinct from every input face and from
   the double. Under *reuse* with a double present, the returned face is
   **pre-existing** — it may already carry header flags, a material slot
   and customdata that have nothing to do with the region, and the
   §4.1.5 per-loop transfer never ran on it.
2. **Nothing about the `delete` axis changes the double behaviour, and
   vice versa.** In particular the *reuse* form does not imply any extra
   deletion beyond killing the union it built, and `delete = false` does
   not stop the reuse form from adopting the pre-existing face.
3. **The call does not delete the double it finds, if the region is
   connected through its interior edges.** The deletion runs after the
   search, so a double it could reach would be returned or reported dead.
   It cannot reach one, because of this:

   > The union's edge cycle **is** the region's boundary-edge set, so a
   > double has *every* edge on the region's boundary, i.e. **no interior
   > edge at all** (§4.1.1).

   This holds because the search compares edges (§4.2). A face with the
   union's vertices but another edge between two of them can have an
   interior edge.

   - **`delete = true`.** The deletion is the two cascades, and neither
     reaches the double. A collected edge is an interior edge (§4.1.3), and
     the double has none. A collected vertex is region-enclosed, so it has
     no boundary edge, and every edge of the double is a boundary edge. This
     half does not need the region to be connected.
   - **`delete = false`.** The deletion kills the input array by name, so
     the double must not be in the array. In a connected region of two or
     more faces each face has an interior edge, so none is the double.

   The walker's regions are always connected this way (§3.2), and so are the
   two faces of a pairwise join. A caller that passes other faces loses the
   second half. §4.2 has an example in which an input quad is the double. With
   `delete = true` the quad stays. With `delete = false` it is killed by name,
   so the *reuse* form returns a deleted face and the *report* form reports one.

4. **An implementation therefore needs both axes to be expressible.** The
   `delete` axis is naturally a parameter; the double axis is naturally
   *two entry points* (one returning the resolved face, one returning
   `(union, Option<double>)`), because they differ in return *shape*, not
   just in behaviour. §9's pseudocode signature carries the two as
   `delete: Delete` and `report_double: ReportDouble` for exactly this
   reason.

### 4.2 The "double face" check

After `BM_faces_join` constructs the union, it looks for another face that
duplicates it, called the union's **double**. A double has the union's edges
in the same cyclic order, in either direction, and so the same number of
corners. Its winding, attributes and flags do not matter.

Matching vertices are not enough. Where two edges join one pair of vertices,
a face that uses the other edge is no double. For example, two triangles tile
the square 0-1-2-3, and a quad outside the region uses the sides {0,1}, {1,2}
and {3,0} and a second edge between 2 and 3. Joining the triangles leaves two
faces, the union and the quad.

**Which faces are looked at, and in what order.** A double is on every side of
the union, so the search looks only at the faces on the union's first side
(§4.1.2, step 2). It starts after the union's own loop there and follows the
radial cycle forward once round. A face with another number of corners is
passed over. For the rest, the loop on the first side gives the direction: if
it starts at the same vertex as the union's loop, both faces are followed
forward, otherwise one is followed backward. The edges are compared in step
until two differ. The first face whose edges all match is the double, and the
search stops there.

The union's loop was appended last, so it is the side's radial entry, and the
loop after it is the one that followed the previous entry
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5). If the
side has only ever been appended to, the faces are met in the order they were
attached, and the earliest attached double wins. Removing the entry or
splitting the edge can change that. Attach quads A and B to the union's first side, then a triangle
of the region, then one more face, and delete that last face. The entry moves
on to A, the union goes in after A, and the search meets B first.

**The region's own faces are not left out.** The search runs before any
deletion, so the search still meets them. In a region connected through its
interior edges none of them can match (§4.1.7, point 3). A face of the region
can still have the union's vertices. Take a quad with a second edge between two of its corners, and two
triangles that fill the gap between the two edges around a centre vertex. The
three faces join to a face with the quad's vertices, but the quad's own edge
there is interior, so the quad is no double. A search that compares vertices
can take it, and step 3 then deletes it.

In a region that is not connected, an input face can be the double. Join a
quad with a closed tetrahedron elsewhere in the mesh. Every edge of the
tetrahedron is interior, so the boundary is the quad's four edges and the quad
is the union's double. §4.1.7, point 3, says when the join then deletes it.

**Who resolves the double depends on how the primitive is called.** The
many-input join takes an optional out-parameter for reporting a double,
and its behaviour forks on whether the caller supplied one:

- **Caller does not want to know** (no out-parameter). The primitive
  resolves the double itself: it kills the face it just built, and
  returns the *pre-existing* face as the merge result — preserving that
  face's customdata.
- **Caller asks to be told** (out-parameter supplied). The primitive **keeps
  both faces**: it returns the newly built union *and* reports the
  pre-existing double separately. Resolving the overlap is now the
  caller's job, and only `dissolve_faces` does it. It kills the fresh union,
  adopts the pre-existing face and reports that one in `region.out`.

Every other caller that has the double reported ignores it and goes on with the union.

What each caller leaves:

| Caller | `delete` | Double | What is left of the two |
|---|---|---|---|
| `dissolve_faces` | true | reported | the existing face; the operator kills the union |
| `dissolve_edges`, `dissolve_verts`, `dissolve_limit` | false | reused | the existing face |
| `join_triangles` ([`JOIN_TRIANGLES.md`](JOIN_TRIANGLES.md) §5.4) | true | reported | both |
| `connect_verts_concave` ([`CONNECT_VERTS_CONCAVE.md`](CONNECT_VERTS_CONCAVE.md) §4.3) | true | reported | both |
| The single-vert helper, which `unsubdivide` uses: its joins across a spoke and its many-face join ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7) | true | reported | both; where a collapse then shortens the union, the collapse can kill it (§8 there) |
| `triangle_fill` with `use_dissolve` ([`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §7) | false | reported | both |
| The edge rotation of `rotate_edges` and `beautify_fill` ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge rotate") | true | reported | the existing face, and the two faces the union is split into |

Where both stay, the union is an ordinary new face. It has the data, stored normal and
flags of the join's first face (selection excepted), and it is the face the caller
flags for output and works on next. The existing face is not changed. Each side of the
union has one face more than if the double had been reused, so a later test for a
boundary or two-face edge can fail there.

So "the merged face is killed and the pre-existing one kept" is true of
the *operator* and of the no-out-parameter call, but **not** of the
primitive as the shim invokes it. This is the same
primitive-versus-operator split as the survivor rule (§4.1.4 / §5.1),
and it bites in the same way: a primitive-level A/B test sees both faces.

This fork is **independent of the `delete` parameter** (§4.1.6): all four
combinations are reachable and mean different things. §4.1.7 tabulates
them, and states the consequence for an implementation — the `delete`
axis wants a parameter, the double axis wants two entry points, because
the two calling forms differ in what they *return*, not merely in what
they do.

### 4.3 Successful versus failed merges

`BM_faces_join` returns the merged face on success and a null sentinel
on failure. Failure modes the operator must handle:

- **An over-shared edge (§4.1.1).** When any edge of any input face has a
  region count of three or more, the primitive declines immediately. The
  total face count does not matter: an edge with a radial cycle of length
  5 and a region count of 2 is an ordinary interior edge (§4.1.3's
  keep-alive case).

  The operator reaches this case too. The region walker (§3.3) does not
  cross an edge with three or more input uses, but it can reach the faces
  on that edge by other edges. Take three quad pages on a spine, bridge
  pages 0 and 1 with a quad and pages 1 and 2 with a triangle, and
  dissolve all five faces. The walk goes round by the bridges and puts all
  five in one region. The spine has three uses in it, so the join is
  declined, the mesh is unchanged, and `region.out` is empty.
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
- **No boundary edge.** When every edge of the region has a region count of two,
  the union has no perimeter to build a face from, and the join is declined.
  Create-circle's two-segment cap is such a region: two triangles on the same
  three edges ([`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) §7). The faces of a closed
  surface are another.
- **Genus > 0 union** (face with a hole). BMesh's face representation
  does not permit a face with an interior hole loop, so a region whose
  union *encloses* an unselected interior face manifests as a
  disconnected boundary (outer loop + hole loop) which the
  boundary-chaining step above rejects.

Every failure is detected before any surgery. The over-shared reject happens
during the classification scan, a missing boundary is found at the end of that
scan, and the boundary-chaining failure happens while constructing the union, which is still ahead of both kill steps
(§4.1). So a failed join of a region deletes and creates nothing. It does leave
internal marks on the interior edges and buried vertices it had found
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Marks left by
a join*). They cannot show in this operator, which joins each region once. On
failure, the operator additionally clears the cleanup flag on the failed
region's input faces, so §5's delete leaves them alone too; they survive in the
post-operator mesh exactly as they were pre-operator.

### 4.4 What does NOT fail: shared two-edges with a consumed pinch vertex

A natural intuition is that two faces sharing **two adjacent edges**
that meet at a vertex `v_pinch` would produce a "C-shape pocket" merge
failure — the would-be merged perimeter pinching at `v_pinch`. In
practice the merge **succeeds**, and it does so through §4.1.3's
*vertex* channel rather than its edge channel — which makes this the
cleanest worked example of that channel.

Example: a quad `{0,1,2,3}` and a triangle `{0,1,2}`, both in the input
set, share edges `{0,1}` and `{1,2}`. Apply §4.1.3 to each:

- Vertex `1`'s entire disk is `{0,1}` and `{1,2}`. Both carry exactly
  two faces (the quad and the triangle), neither is a boundary or wire
  edge, and every face on both radials is in the input set. Vertex `1`
  is therefore **region-enclosed** — it is buried inside the region with
  no line of sight out.
- So for both interior edges, the "some endpoint is region-enclosed"
  branch fires: **vertex `1` joins `kill_verts`, and neither edge joins
  `kill_edges`.**

The union is constructed from the boundary edges `{2,3}`, `{3,0}`,
`{0,2}` → the triangle `0 → 2 → 3`. Then the vertex kill fires: killing
vertex `1` takes its whole disk — edges `{0,1}` and `{1,2}` — and those
edge kills cascade into the quad and the triangle, which is how both
input faces die. **Result: merge succeeds, vert 1 gone, one triangular
face where two were before.** No "pinch" appears in the output because
the pinch vertex itself was consumed.

Observe that the input faces were killed here without a single edge ever
entering `kill_edges` — the entire deletion came through the vertex
cascade. And observe what an implementation that models the join as
"kill the interior edges, then kill the faces" — never implementing the
region-enclosed vertex channel at all — gets on this fixture. Its
*dying-edge* set coincides with the reference's: `{0,1}` and `{1,2}` die
either way, once directly and once inside vertex `1`'s disk. But an edge
kill does **not** remove the edge's endpoints. So vertex `1` is left
standing — a **loose vertex** with no incident edges, sitting inside the
merged triangle. The edge-only implementation ends at **4 V**; the
reference ends at **3 V**.

That is not a cosmetic difference, and it is the entire reason the vertex
channel exists as a channel rather than as an implementation detail of
the edge channel: **the two channels dispose of different *kinds* of
element.** The edge channel removes edges (and, by cascade, faces); only
the vertex channel removes the vertex. The same divergence shows up
larger on the standard region-enclosed-vertex fixture, the **2x2 block of
grid quads** with all four selected: the centre vertex is buried,
`kill_edges` is **empty**, `kill_verts = { centre }`, and the four
interior spokes die as part of the centre's disk. The reference goes
`9 V, 12 E, 4 F → 8 V, 8 E, 1 F`. An edge-only implementation kills the
same four spokes but leaves the centre behind as a loose vertex: `9 V`,
not 8. Implement the vertex channel.

The failure cases of §4.3 are an over-shared edge, no boundary edge and a
boundary that cannot chain. The operator does **not** specifically fail on "two faces share two edges" inputs unless those inputs happen
to also trigger one of those underlying conditions.

### 4.5 Why `BM_faces_join` and not `BM_faces_join_pair`

`BM_faces_join_pair` is a thin form of the same join. It takes the two loops of
one edge and passes their faces to `BM_faces_join`, the first loop's face
first. So it looks for a double (§4.2), fails on the same inputs (§4.3), and
takes the same `delete` and double parameters (§4.1.7). The union copies the
per-face attributes of the first loop's face, which is the many-input join's
rule for the first face in the list.

The pairwise form adds one step. If the two loops run along the edge in the
same direction, it first reverses the second loop's face
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.6). The
reversal does not negate the face's stored normal, and it is not undone if the
join then fails. After a failed join that normal points against the face's new
winding until it is recomputed. The face keeps its first corner, its data and its
flags, and every radial entry stays on the face that held it. The
direction test runs at every attempt, so a second attempt on the same two faces reverses
nothing unless one of them has been reversed again in between. The exception is an edge
with both its loops on one face, described below.

A failed pairwise join therefore changes the mesh only where the two faces ran the
same way along the edge. Example: `[0, 1, 2, 3]` and `[0, 1, 4, 2, 5]` share `{0, 1}`
and also vertex 2. If the second holds the radial entry, the failed join leaves the
first as `[0, 3, 2, 1]`.

*A face that uses an edge twice.* No join makes one, but a mesh can be built with one. The
test for a joinable edge counts loops, not faces, so there are two ways to meet it:

- The second face uses some other edge twice. It is reversed like any other face, and the
  join then goes by the usual rules. In the outline the twice-used edge counts as shared by
  two joined faces, so it is left out. `[0, 1, 2, 3, 4, 2, 3, 5]` runs along `{2, 3}` twice.
  Its join with `[0, 1, 6]`, which holds the entry on `{0, 1}`, succeeds and gives
  `[0, 5, 3, 4, 2, 1, 6]`. A square with a triangular hole, `[0, 1, 2, 4, 5, 6, 4, 2, 3]`,
  has two outlines once `{2, 4}` is left out. Its join with `[0, 1, 7]` is refused, and it
  is left as `[0, 3, 2, 4, 6, 5, 4, 2, 1]`.
- Both loops of the joined edge are on one face, which is then first and second at once.
  The join is always refused. The face is still reversed first if its two loops run the same
  way: the join across `{2, 3}` leaves the first face above as
  `[0, 5, 3, 2, 4, 3, 2, 1]`. That turns both loops, so they still run the same way, and
  every further attempt reverses the face again. Two attempts leave it as it began. Across
  `{2, 4}` of the square the loops run opposite ways, and nothing changes.

The second face can also run out along an edge and straight back, as
`[0, 1, 2, 3, 2, 4]` does on `{2, 3}`. If it has to be reversed, BMesh's result depends on
the face's first corner
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.6). For the join with
`[0, 1, 5]`, whose outline is one cycle:

- With the first corner where the way back ends, as in `[2, 4, 0, 1, 2, 3]`, the join
  succeeds and gives `[0, 4, 2, 1, 5]`.
- With the first corner at vertex 3, where the way back starts, BMesh never returns.
- With any other first corner the join is refused.

If a third face uses `{2, 3}`, or the way out is two edges long, most first corners make it
never return. Only the first outcome is worth reproducing. If the two faces run opposite
ways, nothing is reversed and the join succeeds.

Dissolve-edges ([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §6.4),
dissolve-verts ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.3) and
dissolve-limit ([`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md) §5.2) work edge by
edge, so they call the pairwise form, once per edge. They omit the double
out-parameter, so the join adopts a double: dissolve the diagonal of a square
that a quad also covers, and only that quad is left. Dissolve-faces works on
regions, which can have any number of faces, so it passes each one to the
many-input join.

---

## 5. Cleanup — the join-survivor mop-up

After every region has been processed (`BM_faces_join` called once for
each region of size ≥ 2; singleton regions skipped per §3.1; failed
regions left intact per §4.3), the operator runs a cleanup pass.

It is tempting to read this pass as "and now delete the faces we
merged". It is **not** that, and reading it that way is how the §4.1
folklore survived so long. On the overwhelming majority of inputs this
pass **deletes nothing, and is not even invoked** — the join's cascade
(§4.1 steps 3–4) has already taken every input face with it, so there is
nothing left to delete. The pass exists for exactly one purpose:

> **To mop up the input faces that `BM_faces_join` left alive** — the
> §4.1.4 survivors, whose only interior edges were keep-alive
> non-manifold edges and which therefore sat on no collected edge and no
> collected vertex.

The mechanism. When a region of two or more faces is found, each of its
faces gets a cleanup flag. All flags are therefore set before the first
join (§3). A region of one is never flagged, so the cleanup cannot delete
it. The flag is then cleared on:

- the result of each *successful* merge, which is the union or the
  adopted double (§4.2). This is only a safeguard, since a result never
  has the flag, as shown below;
- **every** input face of each *failed* merge (so a failed region's
  faces survive intact, per §4.3).

Every input face that is still flagged and still alive when the regions
are done is, by construction, a §4.1.4 survivor. A single `delete`
sub-operator scoped to the flagged faces removes them, and the
context it is invoked with is the **faces** context
([`DELETE.md`](DELETE.md) §4) — *not* a faces-only kill.

A union has no flag because it is made after the flags are set. An adopted
double has none either, so adopting it takes nothing from a later region.
It is one of three things:

- a face outside the input, which is never flagged;
- an earlier region's union;
- an input face that is a region of one. It is not in the region that
  adopts it, because every face of a region has an interior edge and a
  double has none (§4.1.7, point 3). So each of its edges is used once by
  that region and once by the double. With only those two input uses the
  walk would have crossed the edge and put the double in the region. Every
  edge therefore has a third input use, and none is crossed. For example,
  let two triangles tile a square, a quad cover it, and a further triangle
  stand on each side, all of them input. The two triangles merge and adopt
  the quad, and five faces are left.

§5.2 derives why the delete needs the faces context. The short version:
the faces context kills the flagged faces **and sweeps every edge and
vert those faces solely owned** — i.e. every edge left with no surviving
face on it, and every vert left with no surviving edge. A faces-only
kill would leave the survivor's orphaned edges standing as wire edges,
which is a *different mesh*.

> **An earlier revision of this section claimed the opposite** — that
> the delete "kills the flagged faces only", justified by the claim that
> "a survivor's every edge is either a boundary edge of the region (now
> on the union face's perimeter) or a keep-alive non-manifold edge
> (still needed by its out-of-region faces), so the survivor's deletion
> never orphans anything." **Both halves are false.** The context is not
> faces-only, and the survivor's deletion *can* orphan an edge. §5.2 is
> the counterexample and the corrected rule.

**How the operator knows whether to bother.** It keeps a running count
of the face total it *expects* to end with: starting from the mesh's
face count, each successful region of `n` faces subtracts `n − 1` (the
naive "n in, 1 out" arithmetic), and a double (§4.2) subtracts one more.
When the join behaves as folklore says, the actual face count lands
exactly on that expectation and the delete pass is skipped. When a
region leaves survivors, the actual count comes out **higher** than
expected — one extra face per survivor — and the mismatch is the signal
that fires the delete. The expected count is thus not merely
bookkeeping: it is the survivor *detector*, and the delete restores the
mesh to the face count the naive arithmetic predicted. This is why the
operator's observable face delta obeys `−(n − 1)` per region even though
the primitive underneath it does not.

The cleanup does *not* run a garbage-collect sweep of the kind that dissolve-verts and dissolve-edges use, because
`BM_faces_join` has already handled the interior edges and the
region-enclosed verts itself (§4.1.3). The dissolve-faces operator does
not flag its own GC bits.

### 5.1 What the operator therefore inherits — and what it does not

The §4.1.4 survivor behaviour is a **property of the primitive, not of
the operator.** Spelling out the consequences, because implementors will
hit both surfaces:

- **A direct caller of the many-input join** (`BM_faces_join` itself —
  the surface the A/B tests exercise via the FFI shim) **does** see
  survivors, and must reproduce them to be at parity. The join is a
  public primitive with its own contract; "the operator would have
  cleaned it up" is not a defence.
- **`dissolve_faces` does not expose the divergence.** Its region walker
  (§3.3) *does* happily admit a region containing a §4.1.4 survivor —
  the "exactly 2 input faces on the radial" gate crosses a keep-alive
  chord without hesitation, so such regions are reachable through the
  operator — but the §5 delete then removes the survivor, and the
  operator's output matches the naive expectation. An implementation
  whose *join* wrongly consumes the survivor will still produce the
  right answer *through `dissolve_faces`*, and will be caught only at
  the primitive's own surface. Do not take passing `dissolve_faces`
  tests as evidence that the join is correct.

### 5.2 Why the delete's context sweeps edges — the orphaned chord

The mop-up's delete context is a real decision with an observable
consequence, and this document previously got it backwards. Derive it.

**The trap in "still needed by its out-of-region faces".** The §4.1.3
keep-alive rule spares a chord because faces *outside the region* still
use it. But "out of region" is a statement relative to **the one region
the join was called for** — the join sees only the faces it was handed
(§3.3.2), so an out-of-region face is simply a face not in *that* batch.
It is not a promise that the face is outside the *operator's input*.

Take a chord that four input faces use and no others. The walker does not
cross it (§3.3), which can split those faces across two regions, two in
each. The first join spares the chord because the second region's faces
are on it. What the second join does depends on what the first left there.
If the first region has no survivor on the chord, the second join finds
only its own two faces and collects the edge, or an endpoint that is now
region-enclosed (§4.1.3). If a survivor remains, the second join spares
the chord too, and the mop-up then removes the last faces on it.

**The counterexample, worked.** Two fans meeting on a radial-4 chord
(11 V, 16 E, 6 F — the `two_fans_sharing_radial4_chord` fixture):

```
   Fan A: three quads tiling a hexagon about hub c, drawn face-on.
   Fan B: two more quads, ALSO on the chord {c,a}, folded out of the
          page along it, and sharing the manifold edge {a,s} with each
          other. Triangle {b,c,x} is NOT in the input; it folds out of
          the page along the spoke {c,b}.

                        p
          b ____________|____________ a
           /            |            \          input = fan A's 3 quads
          /   fanA_0    |   fanA_2    \                 + fan B's 2 quads
         /              |              \
        q ------------- c ============== a  <- chord {c,a}: radial 4
         \              |              /         (fanA_0, fanA_2, fanB_0, fanB_1)
          \   fanA_1    |             /
           \____________|____________/       spoke {c,b}: radial 3 (fanA_0,
                        d                                  fanA_1, triangle)
                        r                    spoke {c,d}: radial 2 (fanA_1,
                                                                    fanA_2)
```

- **Region A** = fan A's three quads. The walker crosses `{c,d}` (radial
  2, both faces input) and `{c,b}` (radial 3, exactly two input faces) —
  but **not** the chord, whose radial carries **four** input faces, so
  the "exactly 2" gate refuses it (§3.3). Region A's interior edges are
  therefore `{c,d}` (total face count 2 → manifold → `kill_edges`),
  `{c,b}` (keep-alive: the triangle is on it) and the chord (keep-alive:
  fan B is on it). Killing `{c,d}` cascades into the two quads that
  border it. **The third quad — the one whose only interior edges are
  the two keep-alive ones — survives** (§4.1.4). Union: the hexagon.
- **Region B** = fan B's two quads, connected to each other by their own
  manifold edge `{a,s}`. Region B's interior edges are `{a,s}` (manifold
  → `kill_edges`) and the chord — which, **at the moment region B's join
  runs**, still carries three faces (region A's survivor plus B's own
  two), so its total face count is 3 > 2 and it is keep-alive for B too.
  Killing `{a,s}` cascades into both of B's quads. Union: a quad.
- **Now §5 fires.** Region A's survivor is still flagged and still alive,
  so the delete kills it. But by now every *other* face that ever sat on
  the chord is gone — the two that region A's join cascaded through, and
  the two that region B's join cascaded through. The survivor is the
  chord's **last** face. Killing it leaves the chord with **zero**.

A faces-only delete would stop there, leaving the chord standing as a
**wire edge** from `c` to `a` — geometry no face references, minted by an
operator whose entire job is merging faces. The **faces** context does
not stop there: by [`DELETE.md`](DELETE.md) §4.2, an edge that bounded a
deleted face survives *iff at least one surviving face still uses it*,
and the chord now has none. **The chord is swept along with the
survivor.** Its endpoints `c` and `a` both live, because each is still
used by other surviving edges (the hexagon's rim, the spoke to the
triangle, fan B's union edges) — §4.2's vert rule.

Reference result: **11 V, 13 E, 3 F.** Three edges die: `{c,d}` (region
A's join), `{a,s}` (region B's join), and **the chord** (§5's sweep). No
vertex dies. Three faces remain: the two unions and the untouched
triangle.

**The rule, stated so it is derivable rather than asserted:**

> A §4.1.4 survivor's edges fall into two classes. Its **boundary** edges
> lie on the union face the join just minted, and that face is not flagged
> for deletion — so the faces context spares them, and their endpoints
> with them. Its **keep-alive** edges were spared by the join on the
> strength of faces *outside that region*, a guarantee that holds only for
> the duration of that region's join. Whether such an edge survives the
> **operator** is therefore decided at **delete** time, by whether any
> face at all is left on it — not by anything the join knew when it spared
> it. The faces context is exactly the mechanism that asks that question
> at the right moment.

Two corollaries worth keeping:

- **The mop-up cannot be hoisted into the per-region loop.** Kill region
  A's survivor *before* region B's join runs and the chord drops to two
  faces — B's own — at which point B classifies it as a *manifold*
  interior edge and collects it into `kill_edges` (§4.1.3, first branch).
  It then dies through the join rather than the sweep, and B's cascade
  runs through it. Run the mop-up after every region is joined, so that a
  survivor still counts when a later region tests the edge.
- **A survivor's deletion can orphan a vertex too**, by the same route:
  if *every* edge of some vertex is swept along with the survivor, the
  vertex goes with them. Nothing in this fixture triggers it (`c` and `a`
  each keep other edges), and no separate machinery is needed — the faces
  context's vert rule already covers it.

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
   §6.4). The edge left takes flags combined from both of the vert's edges
   ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6, *Flags of the edge that is
   left*).

The two-sub-phase split is essential: a vertex that was *already* an
edge-pair before the operator started is *not* a dissolve candidate.
The merges might leave it as an edge-pair still, but it was already in
that state — collapsing it would alter geometry that has nothing to do
with the merge. By snapshotting `is_edge_pair == false` pre-merge, the
operator carves out exactly the set of verts whose edge-pair-ness was
*caused by the merges*, and collapses only those.

### 6.2 What collapses, in plain shapes

Consider a 3x3 grid of quads. Dissolve the centre face and its right
neighbour, with `use_verts = true`. The two faces share one vertical
edge — the one whose endpoints are the two grid nodes between them.
After the merge:

- The two source faces become one 6-corner face.
- The shared edge's **top** endpoint used to have 3 incident edges (the
  shared edge itself, plus one along the grid row in each direction). The
  shared edge is a genuinely manifold interior edge, so it is collected
  and killed — and the vertex is *not* buried (it has boundary-ish edges
  reaching out into the un-dissolved grid), so it survives. But it also
  still carries the edge going *up* into the row above. Count after the
  merge: 3 incident edges → 2 along the merged face's perimeter and 1
  going up. Not an edge-pair. Not collapsed.
- The shared edge's **bottom** endpoint: same.
- No vert that was *not* edge-pair becomes one — so the `use_verts` pass
  collapses nothing on this fixture.

Now consider a **2x2 block of faces** dissolved out of a larger face
grid (four quads meeting at one interior node). The vertex at the block's
centre is **region-enclosed** (§4.1.3): every one of its four spokes has
two faces and all of them are in the input set. So it goes into
`kill_verts`, and `kill_edges` is **empty** — the join kills the vertex,
and the four spokes die *inside its disk* as a consequence. By the time
the `use_verts` post-pass runs, the vertex is already gone and its
sub-phase-0 mark went with it. The post-pass never sees it. (This is the
causality that matters: the vertex is not "left edgeless and then swept
up"; the vertex kill is what removes the edges.)

The case the `use_verts` post-pass *does* catch is the one where a
**genuinely manifold interior edge is killed at a vertex that survives**.
Dissolve the bottom row of quads out of a grid. Look at a vert on the
grid's **outer bottom rim** that sits at the foot of one of the row's
internal dividers — the vertical edge separating two adjacent dissolved
quads. Its disk pre-merge is exactly three edges:

- the two rim edges to its left and right along the grid's bottom
  boundary. Each carries **one** input face, so each is a **boundary**
  edge of the region (§4.1.1): both land on the merged face's perimeter
  and survive unchanged. The vert simply ends up sitting on a straight
  stretch of that perimeter;
- the divider going up, which carries **two** input faces and is
  genuinely manifold, so it is an interior edge of the region and is
  collected into `kill_edges`. The vert is not region-enclosed (its rim
  edges are one-face edges), so it survives the merge — but the divider
  does not.

3 incident edges → 2. The vert was **not** an edge-pair pre-merge and
**is** one post-merge, so it is exactly what sub-phase 0's snapshot
carved out, and sub-phase 1 collapses it. The merged rectangle loses a
corner for each such vert. §8's "long strip" bullet and §11's `use_verts`
fixture are this shape.

Contrast the divider's **other** endpoint, up inside the grid: it carries
the same two rim-ish edges plus a vertical edge into the row above, so it
goes 4 edges → 3. Still not an edge-pair, so it is not collapsed. The
demotion needs the vert to be down to two.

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

For each region (§3), the per-region outcome. **Two delta columns**,
because the primitive and the operator genuinely differ (§5.1): the
join column is what a direct caller of `BM_faces_join` observes, and the
operator column adds §5's survivor mop-up. Where the columns agree, the
distinction is invisible; where they differ, the difference is the whole
point of this section.

Notation: `n` = region size; `i_total` = **all** interior edges of the
region (§4.1.1: exactly two input faces on the radial); `i_kept` =
interior edges that are **kept alive** (an out-of-region face is also on
them when the region is joined — §4.1.3, collected into *nothing*); `m` = region-enclosed verts
(collected into `kill_verts`); `s` = **survivors** — input faces
incident to no collected edge and no collected vertex (§4.1.4).

**Why the edge term is `−(i_total − i_kept)` and not "the size of
`kill_edges`".** Interior edges die through *two* channels, and
`kill_edges` is only one of them:

- an interior edge with **no** region-enclosed endpoint is collected into
  `kill_edges` and killed in step 3;
- an interior edge with a region-enclosed endpoint is **not** collected
  at all — it dies in step 4, inside that vertex's disk.

Those two channels **partition** the dying-edge set. They cannot overlap
(§4.1.3: an edge is routed to exactly one of them), and between them they
cover every interior edge that isn't keep-alive — because, per §4.1.3's
first consequence, *a region-enclosed vertex's disk consists entirely of
genuinely manifold interior edges*, so nothing a vertex kill drags down
was destined to survive, and nothing destined to die escapes both
channels. Hence: every interior edge dies except the `i_kept` ones, and
the edge delta is `−(i_total − i_kept)` regardless of which channel did
the work.

Counting only `kill_edges` gets the headline 2x2-block fixture (§4.4)
**wrong**: there `kill_edges` is empty, yet four interior spokes die
inside the buried centre's disk. `i_total = 4`, `i_kept = 0`, `m = 1` →
`−4 E, −1 V`: `12 E → 8 E`, `9 V → 8 V`. ✔

**The operator column is per-region, and per-region deltas do _not_
always sum across regions.** Every row below is stated for one region in
isolation, which is exact whenever the regions of a call touch no common
element. They can touch one: a keep-alive edge is spared by the join on
the strength of faces *outside that region*, and those faces may belong
to **another region of the same call** (§5.2). When the mop-up kills the
last face on such an edge, a survivor, its **faces**-context delete
([`DELETE.md`](DELETE.md) §4.2) sweeps the edge, and its endpoints too if
they lose every edge. So the whole-call edge delta is

```
  sum over regions of −(i_total − i_kept)      (the per-region rows)
  − (keep-alive edges that the mop-up leaves with no faces)
```

and the second term is zero on every fixture where no two regions share
an edge — i.e. on essentially all of them, which is why the per-region
rows are the useful statement. §5.2 works the fixture where it is not
zero (`11 V, 16 E, 6 F → 11 V, 13 E, 3 F`: two per-region interior-edge
kills, plus the shared chord swept at the end).

| Region shape | Surgery used | Delta after the **join** | Delta after the **operator** |
|---|---|---|---|
| Singleton (1 input face) | None — walker skips per §3.1. | (not called) | No change. |
| Multi-face manifold region (`i_kept == 0`, so `s == 0`) | `BM_faces_join` once. Every input face has a manifold interior edge or a region-enclosed vert, so the cascade takes all of them. | `−(n−1) F, −(i_total − i_kept) E, −m V` — here that is simply `−i_total E`. | Same. §5's delete finds nothing to do and is skipped. |
| Multi-face region with keep-alive interior edges, but every input face still has *some* manifold interior edge or region-enclosed vert (`i_kept > 0`, `s == 0`) | `BM_faces_join` once; the `i_kept` edges are left untouched. | `−(n−1) F, −(i_total − i_kept) E, −m V`. The `i_kept` edges survive, keeping their out-of-region radial loops. | Same. §5 skipped. |
| **Multi-face region with `s > 0` survivors** — some input face's *only* interior edges are keep-alive, and it has no region-enclosed vert | `BM_faces_join` once. The union is constructed over the whole region's boundary, but the cascade never reaches the `s` survivor faces. | `−(n−1) + s` **F**, `−(i_total − i_kept) E, −m V`. The union **overlaps** the `s` survivors. When `s == n` (every interior edge is keep-alive and no vert is enclosed) this is `+1 F, 0 E, 0 V` and the join deletes *nothing*. | `−(n−1) F, −(i_total − i_kept) E, −m V` — §5's delete removes the `s` survivors, restoring the naive arithmetic. **This row is the only place the two columns differ, and it is where a pairwise-splice implementation diverges from the reference.** The edge term assumes the survivor's keep-alive edges still carry an out-of-region face once *every* region is done; when they do not, the **faces**-context delete sweeps them as well (§5.2) and the whole-call edge delta drops further. |
| Multi-face region, join fails (it has an over-shared edge, it has no boundary edge, its boundary cannot chain into a simple cycle, or the union would need a hole) | `BM_faces_join` returns null, with no element created or deleted (§4.3). | No change. | No change — the input faces survive; §5's flag is cleared for them. |
| Multi-face region, double face produced | Join succeeds; the union has the edge cycle of an existing face (§4.2). | With the report-the-double calling form (the one the operator and the shim use): **both** the union and the pre-existing face are alive. | `−n F, −(i_total − i_kept) E, −m V`. The operator kills the fresh union and adopts the pre-existing face as the `region.out` result. |

With `use_verts = true`, every row above is additionally subject to the
post-pass collapses (§6): every vert that was not-edge-pair pre-merge
*and* is edge-pair post-merge is collapsed, contributing `−1 V` and
`−1 E` per collapse. The number of such verts depends on the region
shape and may be zero (e.g. a single shared-edge merge has no such verts
under normal grid topology) or many (e.g. dissolving a row of quads
across a strip will leave one such vert at each end of the row).

For multi-region input, apply the rows in the order the regions are
joined (§3).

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
  the shared "pinch" vertex consumed by the join's vertex channel
  (§4.1.3); see §4.4 for the worked example. The merge only fails on this
  shape if the resulting perimeter still cannot chain into a simple
  cycle after the pinch vertex is killed, which is rare.

- **Three faces in a row, each sharing one edge with the next.** A
  three-face region. The walker yields the full set; `BM_faces_join`
  consumes all three at once and produces a single merged face with
  `n_a + n_b + n_c − 4` corners.

- **Disjoint input regions.** All are found first, then merged in the
  order of their first faces in the input (§3).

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
  (total radial ≥ 3). Whether the walker crosses such an edge depends on
  the **input-set count**, not the radial length (§3.3) — so this bullet
  splits:
  - If no edge of the face has exactly 2 input uses (§3.3), the
    walker cannot step anywhere from it, the face is a singleton region,
    and it is skipped per §3.1. Nothing is merged.
  - If some edge *does* have exactly 2 input uses, by two faces, the
    walker **does** cross it and the face joins a region — and if that
    is the face's only interior edge, it becomes precisely the §4.1.4
    survivor. Do not assume "all-non-manifold face ⇒ singleton".

- **Three or more faces all sharing one edge, all in the input set**
  (a non-manifold "book spine"; e.g. three triangles all incident at
  edge `{v0, v1}`). The walker (§3.3) does
  not cross the spine edge because its input-set count on the radial
  is 3, not 2. Each triangle becomes its own singleton region, skipped
  per §3.1. The mesh is unchanged. Even if a caller bypasses the
  walker and hands the merge primitive all three pages at once, the
  primitive's over-shared-edge check (§4.3) fails the merge and leaves
  them intact.

- **Two of three (or more) faces sharing a non-manifold edge in the
  input set** — e.g. the three-triangle book-spine fixture above with
  only two of the three triangles input. The walker (§3.3)
  *does* cross the spine because its input-set count on the radial is
  exactly 2, so the region is `{f0, f1}`. But the merge primitive does
  **not** consume them: the spine is the region's only interior edge and
  it is a §4.1.3 keep-alive edge, so `kill_edges` and `kill_verts` are
  both empty and the join **deletes nothing at all**. It merely
  constructs the union quad on top of `f0` and `f1`.
  - **Primitive delta: `+1 F, 0 E, 0 V`** — the three-page book goes
    from 3 faces to **4**. Both input faces are still alive, overlapped
    by the new quad.
  - **Operator delta: `−1 F, 0 E, 0 V`** — §5's cleanup deletes the two
    survivors, leaving the union quad and the untouched third page: 3
    faces to **2**. The spine ends as a radial-1 stub on `f2`'s
    perimeter.

  See §3.3.1 case B for the full walk-through. This bullet previously
  claimed the primitive "replaces `f0` and `f1`" with the merged face,
  for a `−1 F` primitive delta. That was wrong in both the mechanism and
  the number.

- **A region face whose _only_ interior edge is a keep-alive
  non-manifold edge** — the general form of the case above, and the one
  that catches implementations which merge pairwise. Such a face is
  incident to no collected edge and no collected vertex, so the join's
  cascade never reaches it: it **survives**, with the union face laid
  over the top of it. §4.1.4 works the fixture (a row of three quads, one
  manifold interior edge and one radial-4 chord: the join ends at 4
  faces, not 3). Through the *operator*, §5's cleanup deletes the
  survivor and the observable result is the intuitive one — which is
  precisely why this divergence hides from `dissolve_faces`-level tests
  and must be pinned at the primitive's own surface (§5.1).

- **Two regions of the same call sharing one chord.** Four input faces use
  the chord, so the walker does not cross it (§3.3), and two of them are in
  each region. If the first region's join leaves a survivor on the chord,
  the second join spares the chord too, and the mop-up's **faces**-context
  delete ([`DELETE.md`](DELETE.md) §4.2) **sweeps** it with the last
  survivor. If not, the second join removes the chord itself. The
  mop-up deletes only edges that every join spared. §5.2 works the first
  case in full: `11 V, 16 E, 6 F → 11 V, 13 E, 3 F`.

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
  walker-emit order*. The walker emits faces in breadth-first order from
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
        mark_face_input(mesh, f); // input, and not yet visited
    }

    // Every region is found, and its faces flagged, before the first join.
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
            untag_face_unvisited(mesh, f); // so we don't re-seed it
            mark_face_for_cleanup(mesh, f); // §5
        }
        regions.push(region);
    }

    // §4 — per-region many-input merge, in the order the regions were found.
    //
    // §5's survivor DETECTOR rides along: track the face count the naive
    // "n in, 1 out" arithmetic predicts. Any EXCESS over it once every
    // region is done is exactly the set of §4.1.4 survivors the join left
    // alive, and it is the signal that fires the cleanup delete.
    let mut expected_faces = face_count(mesh);
    for region in &regions {
        match faces_join(mesh, region, Delete::Yes, ReportDouble::Yes) {
            Ok((union, maybe_double)) => {
                expected_faces -= region.len() - 1;
                let surviving = match maybe_double {
                    Some(pre_existing) => {
                        // §4.2 — with the report-the-double calling form, the
                        // join keeps BOTH faces and hands the overlap back. The
                        // OPERATOR resolves it: kill the fresh union, adopt the
                        // pre-existing face as this region's result.
                        kill_face(mesh, union);
                        expected_faces -= 1;
                        pre_existing
                    }
                    None => union,
                };
                unmark_face_for_cleanup(mesh, surviving); // a safeguard (§5)
                emit_to_region_out(mesh, surviving); // once, if an earlier region gave it too
            }
            Err(_) => {
                // §4.3 — leave the region's input faces intact.
                for &f in region {
                    unmark_face_for_cleanup(mesh, f); // protect from cleanup-delete
                }
            }
        }
    }

    // §5 — cleanup: delete the faces still flagged for cleanup. On most
    // inputs this set is EMPTY — the join's cascade already took every
    // input face, the count lands on the prediction, and the delete is
    // never invoked. What survives flagged here is exactly the §4.1.4
    // survivors: region faces the join left alive because they sat on no
    // collected edge and no collected vertex.
    //
    // The delete runs with the FACES context (DELETE.md §4), which kills
    // the flagged faces AND sweeps every edge and vert they solely owned.
    // That sweep is not incidental tidying: a survivor's keep-alive edges
    // were spared by the join on the strength of faces outside THAT
    // region, and another region of this same call may have consumed
    // them. Such an edge can end here with zero faces on it, and the
    // FACES context is what removes it (§5.2). A faces-only delete would
    // strand it as a wire edge.
    //
    // This pass runs ONCE, after every region. Hoisting it into the loop
    // above would change how later regions classify a shared keep-alive
    // edge (§5.2, first corollary).
    if face_count(mesh) > expected_faces {
        delete_faces_flagged_for_cleanup(mesh, DeleteContext::Faces);
    }

    // §6.1 sub-phase 1 — post-merge edge-pair collapse.
    if params.use_verts {
        for v in iter_all_verts_mutable(mesh) {
            if !is_marked_for_use_verts(mesh, v) {
                continue;
            }
            if is_edge_pair_vert(mesh, v) {
                let _ = vert_collapse_edge_and_combine_flags(mesh, v); // §6.1
            }
        }
    }
}
```

The two helpers — `walk_island_manifold` and `faces_join` — are the
primitives this operator stands on. Their conceptual shapes:

```rust
// §3 — island walker: visit-set seeded at `seed`; step across edges with
// exactly two loops of input faces on the radial cycle, however many other
// loops are there (§3.3). Yields the visit set in breadth-first
// order. Returns a region of size 1 (just the seed) when no qualifying step
// exists from the seed.
fn walk_island_manifold(mesh: &Mesh, seed: FaceRef) -> Vec<FaceRef> { ... }

// §4 — many-input face merge. Returns Ok with the FRESHLY CONSTRUCTED
// union face and optionally a double-of-existing-face marker, or Err on
// failure (§4.3 modes; on failure nothing is modified).
//
// NOTE the postcondition of the DELETING mode (§4.1.6), which is NOT
// "the input faces are gone": on success, the collected edges and verts
// (§4.1.3) are gone, and each input face is gone IF AND ONLY IF it was
// incident to one of them. An input face incident to neither SURVIVES,
// overlapped by the union (§4.1.4). The caller is responsible for it if
// that is unwanted.
fn faces_join(mesh: &mut Mesh, region: &[FaceRef],
              delete: Delete, report_double: ReportDouble)
    -> Result<(FaceRef, Option<FaceRef>), JoinError> { ... }
```

Expanded, the merge primitive itself — this is the shape to implement:

```rust
enum RegionEdgeClass { Boundary, Interior, OverShared } // §4.1.1

fn classify_region_edge(mesh: &Mesh, e: EdgeRef, in_region: &FaceSet)
    -> RegionEdgeClass
{
    // The REGION COUNT: loops of region faces on e's radial, never the
    // radial's total length (§4.1.1). An edge of an input face always has at
    // least one, so `Boundary` is the floor.
    let region_loops = count_region_loops_on_radial(mesh, e, in_region);
    if region_loops >= 3 {
        RegionEdgeClass::OverShared
    } else if region_loops == 2 {
        RegionEdgeClass::Interior
    } else {
        RegionEdgeClass::Boundary
    }
}

fn faces_join(mesh: &mut Mesh, region: &[FaceRef],
              delete: Delete, report_double: ReportDouble)
    -> Result<(FaceRef, Option<FaceRef>), JoinError>
{
    // ---- §4.1.6's ARITY GUARD, ahead of both modes. An empty array is a
    // caller error; a ONE-face array is an identity no-op that mints no
    // union and kills nothing, in EITHER mode, and hands the input face
    // back as the result. Fork on `delete` only once past this.
    match region {
        [] => return Err(JoinError::EmptyInput),
        [only] => return Ok((*only, None)),
        _ => {}
    }

    let in_region = face_set(region);

    // ---- §4.1.2 step 1: CLASSIFY and COLLECT. Nothing is modified here.
    let mut boundary = Vec::new();   // the union's perimeter
    let mut kill_edges = Vec::new();
    let mut kill_verts = Vec::new();

    for &f in region {
        for e in face_edges(mesh, f) {
            match classify_region_edge(mesh, e, &in_region) {
                RegionEdgeClass::OverShared => return Err(JoinError::OverShared), // §4.3
                RegionEdgeClass::Boundary => boundary.push(e),
                RegionEdgeClass::Interior => {
                    // Route per §4.1.3.
                    let (v0, v1) = endpoints(mesh, e);
                    let enclosed0 = is_region_enclosed(mesh, v0, &in_region);
                    let enclosed1 = is_region_enclosed(mesh, v1, &in_region);

                    if !enclosed0 && !enclosed1 {
                        // Kill the edge -- but ONLY if nobody outside the
                        // region uses it. If somebody does, collect
                        // NOTHING: this is the keep-alive case, and the
                        // faces on this edge are not consumed through it.
                        if total_face_count(mesh, e) <= 2 && !already_collected(e) {
                            kill_edges.push(e);
                        }
                    } else {
                        // A buried vertex dies instead of the edge; killing
                        // it takes its whole disk (including e) with it, so
                        // collecting e as well would be a double kill.
                        if enclosed0 && !already_collected(v0) { kill_verts.push(v0); }
                        if enclosed1 && !already_collected(v1) { kill_verts.push(v1); }
                    }
                }
            }
        }
    }

    // ---- §4.1.2 step 2: CONSTRUCT the union over the boundary. Still no
    // deletion. Fails here (mesh untouched) if the boundary won't chain.
    let union = create_face_from_boundary(mesh, &boundary, /* attrs from */ region[0])
        .ok_or(JoinError::BoundaryWillNotChain)?;

    // §4.2 / §4.1.7 — the double check. Note this is NOT a third mode: the
    // question is only "is there a pre-existing face on this very edge
    // cycle", and WHO RESOLVES IT is decided by the calling form. Answer
    // three things at once, because they move together: what the caller
    // gets back, what it is told, and whether the union we just minted has
    // a future. With NO double the two calling forms coincide entirely —
    // both keep the union — which is why this is a match on the PAIR.
    // The search follows the radial cycle of the union's first side (§4.2).
    let double = find_face_with_same_edge_cycle(mesh, union);

    let (result, reported_double, union_survives) = match (double, report_double) {
        // Report form: the caller resolves the overlap, so both faces stay.
        (found, ReportDouble::Yes) => (union, found, true),
        // Reuse form + a double: the primitive resolves it by ADOPTING the
        // pre-existing face -- customdata, flags and all -- and dropping
        // the union it built a moment ago.
        (Some(pre_existing), ReportDouble::No) => (pre_existing, None, false),
        // Reuse form, no double: nothing to resolve.
        (None, ReportDouble::No) => (union, None, true),
    };

    // §4.1.5 — the per-loop attribute transfer, from each boundary edge's
    // single source loop. Its subject is the UNION, always: the only face
    // whose per-corner data this call is responsible for initialising is the
    // one it minted. (On the `union_survives` arm `result` and `union` are the
    // same face, so passing either would run the same transfer -- pass `union`
    // anyway, so the gate reads as what it is.) An ADOPTED face is never a
    // subject: it already has its own per-loop data and must keep it.
    //
    // The gate is exactly "does the union have a future".
    //
    // This runs BEFORE any kill below -- in EITHER mode. Its sources are the
    // input faces' own loops (§4.1.2 step 2), which the deleting mode's
    // cascade and the non-deleting mode's by-name kills are both about to
    // destroy. Transfer first, kill last (§4.1.6).
    if union_survives {
        copy_loop_attrs_from_source_loops(mesh, union, &in_region);
    } else {
        kill_face(mesh, union);
    }

    // ---- §4.1.2 steps 3 + 4: the DELETING. In the deleting mode the two
    // cascades are the ONLY thing that deletes an input face; each kill takes
    // the faces above it with it, and a face incident to neither kill-set
    // SURVIVES (§4.1.4). The other mode (§4.1.6) instead kills the input
    // faces by name -- so no survivors, ever -- and leaves everything the
    // classification collected standing, as wire edges and wire verts (disks
    // intact). Note an ADOPTED `result` survives either pass: a face coincident
    // with the union has no interior edge, so it is in no kill-set's incidence
    // and cannot be in the array of a connected region (§4.1.7 point 3).
    //
    // `region` should hold DISTINCT faces (§4.1.6). A repeat with a boundary
    // edge, or of the only face, has already failed above. The by-name arm
    // would kill any other repeat twice, so refuse it before the union is built.
    match delete {
        Delete::Yes => {
            for e in kill_edges { kill_edge(mesh, e); }  // takes e's radial faces
            for v in kill_verts { kill_vert(mesh, v); }  // takes v's disk, then their faces
        }
        Delete::No => {
            for &f in region { kill_face(mesh, f); }     // by name; no survivors
        }
    }

    Ok((result, reported_double))
}

// §4.1.3 — "buried in the region with no line of sight out".
fn is_region_enclosed(mesh: &Mesh, v: VertexRef, in_region: &FaceSet) -> bool {
    let disk = incident_edges(mesh, v);
    !disk.is_empty()
        && disk.iter().all(|&e| {
            total_face_count(mesh, e) >= 2                 // no wire, no boundary edge
                && radial_faces(mesh, e).all(|f| in_region.contains(f))
        })
}
```

The Euler-operator inventory the algorithm conceptually uses (per
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8):

- **Face construction** (an n-gon constructor over an ordered boundary
  edge cycle) — for the union face in §4.1.2's construct step. Note this
  is a *construction*, not JFKE: the union is a fresh face, and every
  boundary edge gains a freshly-minted loop. See
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9.
- **Edge kill** and **vertex kill** — §4.1.2's steps 3 and 4. These are
  the cascade, and they are the *only* deleters of input faces in the
  deleting mode (§4.1.6).
- **JEKV** / **vertex collapse** (`BM_vert_collapse_edge`) — for the
  `use_verts` post-pass in §6.1 sub-phase 1.
- **Face kill, plus the orphan sweep it implies** — for the §5
  cleanup-delete of the join's *survivors*, issued as a `delete`
  sub-operator with the **faces** context ([`DELETE.md`](DELETE.md) §4),
  not a faces-only kill. The context also removes any edge left with no
  surviving face and any vert left with no surviving edge; §5.2 shows the
  fixture where that is observable.

Notably **JFKE is not in this list.** The many-input merge is not a
chain of JFKE calls and must not be implemented as one.

### 9.1 The strategy choice is not a choice

An earlier revision of this section presented two interchangeable
strategies for the merge surgery — "boundary-reconstruction" and
"pairwise-splice" — and said the two "produce the same observable output
mesh; the choice is an implementor's call". **That is wrong, and it is
the single most expensive error this document has contained.** Recording
the correction here so it is not re-derived:

- **Boundary-reconstruction (the reference's strategy, and the only
  correct one).** Compute the region's boundary edge set, construct one
  fresh union face over it, then run the §4.1.3 cascade. The source
  faces' loop cycles are never spliced; they die (or don't) as collateral
  of the edge and vertex kills. No loop-reverse is ever needed — the
  same-direction case (§4.1.5) survives only as the per-corner routing
  test for the attribute transfer.

- **Pairwise-splice (wrong).** Repeatedly pick two region faces sharing
  an interior edge and splice their loop cycles through it. This *looks*
  equivalent, and on a fully-manifold region it is. It diverges on two
  axes, both observable:
  1. **Face survival.** A pairwise splice across a keep-alive chord
     necessarily consumes both faces on that chord. The reference never
     merges across such an edge at all, and leaves the faces standing
     (§4.1.4). Different face count, different mesh.
  2. **Radial entry order.** Even where the topology agrees, chaining
     `n − 1` pairwise merges re-seats each boundary edge's radial entry
     once per step, passing through intermediate seats the reference —
     which mints the union exactly *once* — never occupies. On any edge
     kept alive at radial ≥ 3 this is directly observable. See
     [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9's
     "mint once" property.

  A pairwise implementation cannot be patched into parity by special-
  casing the chord, because the two strategies disagree about *what the
  union face even is*: the reference's union spans the whole region's
  boundary — including the territory of a survivor face it does not
  delete — whereas a pairwise chain that refuses to cross the chord
  produces a *smaller* union covering only the faces it did splice.
  **Construct from the boundary.**

Other Euler operators not used at all: SEMV (split-edge-make-vert),
SFME (split-face-make-edge), edge-separate, and vertex-separate are not
needed by dissolve-faces in any of its sub-cases.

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
- Cleanup-delete (§5): O(`F`) — `delete` iterates the flagged set,
  which is bounded by the input size.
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
  matching order — the breadth-first seed and step order is what
  determines "first". For practical A/B testing this means: pass the
  input face set in matching order, and ensure both walkers' seed
  selection (typically "first unvisited input face") follows the same
  iteration order.
- **`region.out` order.** The buffer is filled once, at the end of the
  operator, in the mesh's face order. Compare it as a set. A merged face that a
  `use_verts` collapse killed is not in it.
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
  primitive's over-shared-edge check (§4.3) backstops the same outcome.)
  Either way: result unchanged. Pin the §3.3 case A + §3.1 path.

- **Non-manifold "book spine", two of three pages input.** Same 3-page
  fixture, but only two of the three triangles in the input set. The
  walker's input-set count on the spine is exactly 2, so the spine is
  crossed and the region is the two input triangles. **The two surfaces
  give different answers, and both are worth pinning:**
  - *At the primitive* (`BM_faces_join` directly): the spine is the
    region's only interior edge and it is keep-alive, so nothing is
    collected and **nothing is deleted**. The join *adds* the union quad
    on top of the two input triangles. `3 F → 4 F`; all three pages
    still alive. Pins §3.3 case B + §4.1.3's keep-alive case + §4.1.4's
    survivor rule.
  - *At the operator* (`dissolve_faces`): §5's cleanup deletes the two
    survivors. `3 F → 2 F` — the union quad plus the untouched third
    page; the spine ends as a radial-1 stub. Pins §5.
  This pair is the single highest-value test in the document: it is the
  only place where an implementation that merges pairwise still passes
  the operator-level test while failing the primitive-level one, and it
  is what makes §5.1's warning concrete.

- **A row of three quads with one manifold interior edge and one radial-4
  chord** (§4.1.4's worked fixture). At the primitive, the join ends at
  **4 faces**: the octagonal union, the still-live survivor it overlaps,
  and the two out-of-region fins. This is the general form of the case
  above (the book-spine version is the degenerate one where *every*
  input face survives). Pins §4.1.4 directly.

- **A 2x2 block of grid quads, all four selected** — the canonical
  region-enclosed-vertex fixture (§4.4). `kill_edges` is empty;
  `kill_verts` is the single buried centre vertex; the four interior
  spokes die as part of its disk. `9 V, 12 E, 4 F → 8 V, 8 E, 1 F`. Pins
  §4.1.3's vertex channel — and note it pins it *by the vertex count*: an
  implementation with no vertex channel kills the same four spokes but
  leaves the centre standing as a loose vertex (9 V, not 8), so the V
  delta is the discriminating assertion, not the E delta.

- **A pinch region: two faces sharing two adjacent edges** (§4.4). The
  smallest fixture for the vertex channel, and the one where the
  discriminating assertion is a *single stray vertex*. The pinch vertex
  between the two shared edges is region-enclosed, so `kill_edges` is
  empty and `kill_verts = { pinch }`; both shared edges die inside the
  pinch vertex's disk, and their deaths cascade into both input faces.
  The compat fixture is `quad_pentagon_shared_two_edges` — a quad and a
  pentagon sharing `{0,1}` and `{1,2}`, with vertex `1` the pinch:
  `6 V, 7 E, 2 F → 5 V, 5 E, 1 F`. An edge-only implementation reaches
  the same 5 E and 1 F but leaves the pinch vertex behind: **6 V**. Pin
  the vertex count.

- **`use_verts = true` on a fixture where the merge creates an
  edge-pair vert** — dissolve a row of quads where one of the
  perimeter verts of the merged region was previously a 3-valence
  T-junction with an unselected vertical edge. After the merge, that
  vert has only the vertical edge plus one along-the-merged-face
  edge = 2 — the post-pass collapses it.

- **`use_verts = false` baseline of the above** — same input,
  flag off, pin the contrast (the perimeter vert survives).

The pinch region and the `use_verts` cases together exercise the two
distinguishing axes of dissolve-faces relative to dissolve-edges: the
region-enclosed **vertex channel** of the many-input merge (§4.1.3),
which the pairwise primitive has no analogue for, and the
simpler-than-dissolve-edges' edge-pair collapse predicate.

**A warning about where to point these tests.** Because §5's cleanup
mops up the join's survivors, `dissolve_faces`-level A/B tests are
*blind* to the §4.1.4 divergence (§5.1). An implementation whose join
wrongly consumes survivors passes every operator-level test in this
list. The survivor rule can only be pinned by calling the many-input
join **directly**. Any parity claim for the join that rests solely on
`dissolve_faces` tests is unsupported.

---

## 12. Sequencing in the dissolve family

Dissolve-faces is the third and structurally simplest of the three
dissolve operators in this guide:

- **dissolve-verts** ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)) — input is
  a vert set; the operator merges the **fan** of faces around each input
  vert. Its phases kill the wire edges at a vert that has a face, then join
  the fan, collapse a vert left with two edges, or leave the vert alone
  ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §3). Uses pairwise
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
  infrastructure of the first two: `BM_faces_join` collects and kills
  the region's interior edges and buried verts itself, and the input
  faces die as **collateral** of those kills (§4.1.2). The `delete`
  sub-operator with the **faces** context appears only in the §5 cleanup,
  and only to mop up the **survivors** the join's cascade did *not*
  reach (§4.1.4) — on most inputs it is not even invoked. It is **not**
  "the pass that deletes the merged-away input faces"; there is no such
  pass. It does, however, carry the one edge-removal the joins never
  perform: the sweep of a keep-alive chord that the *other* regions of
  the same call emptied out (§5.2), which is dissolve-faces' nearest
  thing to a garbage-collect.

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
