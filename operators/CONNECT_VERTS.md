# Connect Verts

This document describes the **connect-verts** operation: the "draw new
edges between selected vertices that share a face, cutting each such face
into pieces" tool. Where the dissolve family (see
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) and its siblings) *removes*
topology by merging adjacent faces, connect-verts is the constructive
inverse-in-spirit — it *adds* topology by splitting a face along chords
that join two of its corners. Each chord is built with the same
**face-split / SFME** primitive
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3) that
dissolve's `use_face_split` pre-pass
([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §4) already stands on; the novelty
here is entirely in *which* corner-pairs get chords, and in *what order*.
Connect-verts uses one wrinkle of SFME the simplest callers do not: on the
rare occasion that the two corners it is asked to connect are *already* joined
by an interior edge, it invokes SFME's **edge-reuse variant**
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.1) so it
adopts that edge rather than duplicating it.

The driving use is the editor's "Vertex → Connect Vertex Path" / "J"
shortcut: select a handful of verts on an n-gon and ask for them to be
joined up by new edges, cutting the n-gon into convex-ish sub-faces. The
operator is purely **local to each face**: a tagged vert influences only
the faces it is a corner of, and each such face is processed
independently. There is no cross-face propagation, no region walk, no
selection flush beyond tagging the freshly-created edges as output.

The operator's input is a **vertex set**, not an edge or face set. That
makes it the natural counterpart to the dissolve-verts operator (also
vert-seeded) but with the opposite effect: dissolve-verts removes the
fan around each input vert; connect-verts draws chords between input verts
across the faces that contain them.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | vert set | (required) | The input ("tagged") verts. Each face that has two or more tagged corners is a candidate for splitting. |
| `faces_exclude` | face set | empty | Faces that must never be split, regardless of how many tagged corners they carry. Tagged-but-excluded faces are skipped entirely. The editor uses this to protect hidden faces. |
| `check_degenerate` | bool | `false` | When set, each candidate chord is validated against the face's actual geometry (the chord must lie *inside* the face's projected polygon) before it is cut; chords that would exit the polygon are dropped. When clear, a cheaper *optimal* pairing filter is used instead (§5). |

The operator emits one output buffer:

- `edges.out` — the set of edges that "connect two tagged verts". This
  includes both the **newly created** chord edges *and* any **pre-existing
  edge** whose two endpoints are both tagged (those count as already-connected
  pairs — a no-op for that pair, but still reported). See §7 for why the
  pre-existing-edge entries matter.

Note what is **not** a parameter, by contrast with the dissolve family:

- No `use_verts` / `use_face_split` post- or pre-passes. Connect-verts is
  a single forward pass; it never collapses verts or merges faces.
- No angle threshold. The `check_degenerate` flag is a *legality* gate
  (does the chord stay inside the polygon?), not a *shape-quality* gate.
- No region walk. Each face is independent.

---

## 2. The structural picture

For a single face `f` with some of its corners tagged, the surgery is a
sequence of face-splits, each chord turning one face into two:

```
   before: a hexagon with corners 0..5; verts 0, 2, 4 tagged (*)

          3 --------- 2*
         /             \
        /               \
       4*    (face f)    1
        \               /
         \             /
          5 --------- 0*
```

After three chords {0,2}, {2,4}, {4,0} cut face `f` into four sub-faces.
The placement below is schematic — chosen for legibility, not as a true
regular hexagon — so the three chords read as three clean straight
segments. The three tagged corners 0, 2, 4 are the corners of the inner
triangle `T`; the three chords are exactly its edges (2*-4*, 4*-0*,
2*-0*), and they meet only at the starred corners. Each odd corner
(1, 3, 5) sits in its own cap, bounded by one chord plus two original
hexagon edges:

```
   after: inner triangle T = (2*, 4*, 0*). Its three sides ARE the
   three chords: the left side is chord 2*-4*, the right side is chord
   2*-0*, the bottom side is chord 4*-0*. Each odd corner caps one side.

        3---------------2*--------------1
         \             /  \             /
          \           /    \           /
           \   c2    /      \    c1   /
            \       /        \       /
             \     /          \     /
              \   /     T      \   /
               \ /              \ /
                4*--------------0*
                 \             /
                  \           /
                   \    c3   /
                    \       /
                     \     /
                      \   /
                       \ /
                        5
```

The three chords meet pairwise only at the starred corners 0, 2, 4 and
enclose the central triangle `T`. The three peripheral sub-faces are:

- `c2` = corner cap at 3 — perimeter 2-3-4 (hexagon edges 3-2*, 4*-3)
  closed by chord {4,2};
- `c1` = corner cap at 1 — perimeter 0-1-2 (hexagon edges 2*-1, 1-0*)
  closed by chord {2,0};
- `c3` = corner cap at 5 — perimeter 4-5-0 (hexagon edges 4*-5, 5-0*)
  closed by chord {0,4}.

The four sub-faces after the three cuts are `T`, `c1`, `c2`, `c3` (one
central triangle plus three corner caps).

Each chord `{a, b}` joining two tagged corners of `f` is realised by one
**face-split (SFME)** call: it inserts a new edge between the loops of `a`
and `b` on the *current* face containing both, and the face is divided into
two faces, one on each side of the new edge
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). The new
edge is flagged into `edges.out`.

The net delta for a face that receives `k` successful chords is:

- **+k faces** (each split turns one face into two),
- **+k edges** (each split makes one new edge),
- **0 verts** (connect-verts never creates or destroys a vertex; it only
  draws edges between *existing* corners).

The operator never touches a vert's position, never merges, never deletes
geometry (except the rare deferred duplicate-face cleanup of §6.3). It is
strictly additive in faces and edges.

---

## 3. Tagging and face collection

The operator runs in two phases: a **collection** phase that walks the
input verts to find candidate faces and seed the output flags, and a
**per-face** phase (§4–§6) that splits each candidate.

### 3.1 Collection

1. Tag every `faces_exclude` face with an EXCLUDE mark.
2. Tag every input vert with a VERT_INPUT mark.
3. For each input vert `v`, walk the loops around `v` (its disk of incident
   face corners). For each incident face `f`:
   - If `f` is EXCLUDE-marked, skip it.
   - Otherwise mark `f` with a FACE_TAG mark (once — re-visits are
     idempotent). If `f` has **more than three corners** (`f.len > 3`),
     push it onto the candidate-face work list. Triangles are deliberately
     *not* pushed (see §3.3).
4. While walking `v`'s loops, also seed `edges.out` for **adjacent tagged
   pairs**: if the corner *before* `v` on a face is also tagged, flag the
   edge into `v`'s predecessor into `edges.out`; likewise for the corner
   *after* `v`. This records the "these two tagged verts are already joined
   by an existing edge" no-op pairs (§7) before any splitting begins.

The candidate-face list may contain a face once even though several of its
corners are tagged — the FACE_TAG mark dedups it. Order in the list follows
the order input verts are iterated and their disks are walked; the per-face
phase pops faces off this list one at a time.

### 3.2 Why a vert-seeded collection, not a face scan

The operator could equivalently scan every face and count tagged corners.
The vert-seeded walk is chosen because the input is naturally a *vert set*
and the candidate faces are exactly the union of the input verts' incident
faces — walking the disks visits each candidate face at least once and no
non-candidate face at all. The dedup mark keeps the work list to one entry
per face.

### 3.3 Triangles are never split

A triangle has only three corners; any two of them are already adjacent
(joined by an edge of the triangle). There is no pair of *non-adjacent*
tagged corners to chord across, so a triangle can never be split by this
operator. Triangles are therefore excluded from the candidate list at
collection time (the `f.len > 3` gate). A triangle two or three of whose
corners are tagged still contributes its already-existing edges to
`edges.out` via the §3.1 step-4 adjacent-pair seeding, but is never cut.

---

## 4. Per-face pairing

For each candidate face `f`, the operator must decide **which pairs of
tagged corners get a chord**. This is the heart of connect-verts and the
part with the subtlest edge-case behaviour. The rule has two stages:
**adjacency filtering** of the tagged corners into a sequence, then
**consecutive pairing** of that sequence into chords.

### 4.1 The "isolated within its contiguous run" filter

Walk the loop cycle of `f` once. A corner `l` is a **pairing anchor** iff:

- its vert is tagged (VERT_INPUT), **and**
- it is *not* in the strict interior of a contiguous run of tagged corners
  — i.e. at least one of its two neighbours (`l.prev` or `l.next`) is
  **not** tagged.

The second condition is the key. Consider a run of three or more tagged
corners in a row around the face: `... A* B* C* ...` with A, B, C all
tagged and consecutive. The middle corner B has both neighbours tagged, so
B is **not** an anchor — it is skipped. The endpoints A and C of the run
*are* anchors (each has one untagged neighbour, on the run's outer side).

The intuition: tagged corners that are already adjacent are already
connected by the face's own edges; there is nothing to chord between them.
Only the *endpoints* of each contiguous tagged run participate in chording,
because only they face an untagged stretch across which a new chord could
usefully be drawn. A lone tagged corner (both neighbours untagged) is
trivially an anchor — it is the degenerate run of length 1.

```
   Tagged corners marked *. Walking the cycle, the anchors (A) are the
   tagged corners with at least one untagged neighbour:

     0*   1*   2*   3    4*   5
     A    .    A    -    A    -
     ^         ^         ^
     |         |         |
     run {0,1,2} endpoints 0 and 2 are anchors; the interior 1 is not.
     Isolated tagged corner 4 is an anchor (run of length 1).
```

### 4.2 Consecutive pairing of anchors

Collect the anchors in **cycle order** as they are encountered walking
`f`'s loop. Pair them up **consecutively**: anchor 0 with anchor 1, anchor
1 with anchor 2, ... and finally the last anchor back with the first
(closing the cycle). Each pair is a *candidate chord*.

The pairing is "chain through the anchors in cycle order, then close the
loop", **not** "all pairs" (that would be the full diagonal set, which
would over-cut). With `m` anchors the consecutive scheme produces up to `m`
candidate chords (the chain of `m − 1` plus the closing one). Two
suppression rules trim this set down:

- **Adjacent anchors are skipped.** If two consecutive anchors are
  *immediate neighbours* on the face (the corner between them is zero
  corners away — they're directly adjacent around the loop), there is no
  chord to draw: they're already joined by a face edge. The candidate is
  dropped. This applies to the closing "last → first" pair too: if the
  last and first anchors are adjacent, the closing chord is dropped.
- **The closing pair is skipped when it duplicates the first (the `m = 2`
  case).** With exactly two anchors, "chain" emits the single chord
  {anchor 0, anchor 1}, and "close" would emit {anchor 1, anchor 0} — the
  same pair again. The closing chord is therefore dropped whenever it would
  re-emit the very first candidate, so two non-adjacent anchors yield
  exactly one chord, not two coincident ones.

For the common cases this reduces to:

| Tagged corners on the face | Anchors | Chords drawn |
|---|---|---|
| Two non-adjacent tagged corners | both | one chord between them |
| Two adjacent tagged corners | both | none (already an edge) |
| Three tagged corners, all mutually non-adjacent | all three | three chords (a triangle of chords) — but see §4.3 |
| A contiguous run of three tagged corners | the two run-endpoints | one chord between the endpoints |
| One tagged corner | one anchor | none (a single anchor has no pair) |

### 4.3 More than two anchors: the cycle-chain shape

When a face has three or more anchors (three or more tagged corners no two
of which are adjacent), the consecutive-pairing-then-close scheme draws a
chord between each anchor and the next in cycle order, forming a closed
ring of chords *inside* the face. On a convex face this carves the face
into one central sub-face (bounded by the chord ring) plus one peripheral
sub-face per gap between consecutive anchors — exactly the "central polygon
+ corner caps" picture in §2.

The cycle-chain shape (rather than a fan from one anchor, or the full
all-pairs diagonal set) is what gives connect-verts its characteristic
output: the chords never cross each other inside the face, because
consecutive anchors in cycle order define a simple sub-polygon. A fan or
all-pairs scheme could place crossing chords; the consecutive scheme cannot.

---

## 5. The legality / optimality filter

Before any chord is cut, the candidate chord list for a face is passed
through one of two filters, selected by `check_degenerate`. Both operate by
*nulling out* candidate chords that should not be drawn; survivors proceed
to the split phase.

### 5.1 `check_degenerate = false`: the optimal filter

The default filter is a cheap topological-plus-angular test. For each
candidate chord `{a, b}`, it asks: *of the faces that both `a` and `b` are
corners of, is `f` the one where the chord between them is the "best"
in-face diagonal?* Concretely it walks the faces shared by `a` and `b`,
scores each by a **split-quality dot** (how cleanly the chord bisects the
shared corners — higher is better), and keeps the highest-scoring face. If
that winning face is **not** `f`, the candidate is nulled (the chord will be
— or has been — drawn on the other shared face instead, avoiding a
duplicate).

The tie-break is deterministic and worth pinning, because §11 requires
chord-cut order to be reproducible: the faces are visited in `a`'s
disk-iteration order, and a face replaces the current best **only on a
strictly higher** score. So when two shared faces score *equally*, the one
**encountered first** in `a`'s disk order wins — no later equal-scoring face
can displace it. For every input the feature matrix (§11) covers there is at
most one shared face per tagged pair, so the test reduces to "is `f` the
single shared face?" and the tie-break never arises; it is documented here
only so a parity implementation matches BMesh on the multi-shared-face
inputs a future test might add.

This filter guards the case where two tagged verts are corners of **two**
faces at once (they share more than one face). Without it, both faces would
draw a chord between the same vert pair, producing two coincident edges.
The optimal filter routes the chord to a single chosen face.

### 5.2 `check_degenerate = true`: the legal filter

When the caller asks for degeneracy checking, a stronger geometric test
replaces the optimal one. Each candidate chord is checked against the
face's **projected polygon**: the face's corners flattened to 2D in the
axis frame of the face's *stored* normal, the frame the vertex interpolation
hook uses ([`../BMESH.md`](../BMESH.md) §10.1.1). The filter does not
recompute that normal. A chord is **legal** iff the straight segment between
its two endpoints lies *inside* the polygon — it must not exit the face's
interior and re-enter (the "chord across the tips of a crescent-moon face"
case), and it must not coincide with or cross another candidate chord.
Illegal candidates are nulled.

A zero stored normal selects the zero-normal frame, which drops `z`. A face
lying in `xy` whose true normal points along `+z` is tested exactly as with
that normal. One whose true normal points along `−z` is projected mirrored
relative to its true frame. The inside test measures signed angles at the
chord ends, so on a concave face it then rejects chords that stay inside and
passes chords that leave; the edge-crossing tests are unaffected. Any other
face is flattened onto `xy`, which distorts it, and a face perpendicular to
`xy` becomes a segment; the test then answers for that projected shape.

A fully **convex** face short-circuits: every chord between two of a convex
polygon's corners lies inside it, so the legal filter passes them all
without the per-chord geometric test. The expensive interior/crossing test
only runs for concave faces.

The two filters answer different questions — "which shared face owns this
chord?" (optimal) versus "does this chord stay inside this face?" (legal) —
and a caller picks based on whether the input geometry is trusted to be
well-behaved. The editor uses `check_degenerate = true` for interactive
use (geometry may be arbitrary); batch tools that have already validated
their input use the cheaper default.

---

## 6. The split phase

After filtering, the surviving candidate chords for the face are cut one at
a time. This phase has a subtlety the dissolve `use_face_split` pre-pass
does not: **the face identity changes as chords are cut**, so each chord
must be drawn on whichever sub-face currently contains *both* its endpoints.

### 6.1 Re-resolving the face per chord

Each split turns the working face into two. A later chord's two endpoints
may now lie on *one* of those two halves (they cannot straddle, because
chords in cycle order never cross — §4.3). So before cutting chord `i`, the
operator must re-locate the loop of each endpoint *on the current working
face*, rather than caching the loops resolved up front.

**Which half the next chord lives on.** SFME's survival contract
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3) is what
makes the re-resolution well-defined: a split returns `(new_face, new_edge)`
where the **input face handle survives** as the half carrying the boundary
from `l_a` round to `l_b`, and `new_face` is the other half. Connect-verts
ignores which named handle ends up where and instead **re-derives** the
working face for each chord by looking up its two endpoints fresh: it
re-derives each endpoint's loop on the current working face, locating the
loop on whichever sub-face still has that endpoint as a corner (the
`face_corner_loop` lookup of §9). Because consecutive-cycle chords never
cross (§4.3), both endpoints of the next chord are always corners of exactly
one of the two sub-faces, and the fresh lookup lands the split there. If a
lookup returns null — an endpoint is no longer a corner of the face being
inspected — that chord simply isn't drawn on this face (it belongs to a
sub-face produced by a different cut, or was nulled by the filter).

The single authoritative listing of this loop is the `cut_chords` function in
§9: it does the fresh per-endpoint lookup, the §6.2 reuse decision, and the
§6.3 deferred-doubles collection in one place. The prose here describes that
listing; it is not duplicated as a separate, simpler block, because a block
that unconditionally chained `working = f_new` without the fresh lookup would
be wrong on the multi-chord path.

### 6.2 Pre-existing edge between a tagged pair

If a candidate chord's two endpoints already happen to be joined by an edge
that is *not on this face's perimeter* — an interior diagonal or a wire edge
that some prior operation left behind — connect-verts invokes SFME's
**edge-reuse variant** ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§8.3.1) rather than the plain split: it tests for the existing edge with an
edge-existence query and passes the resulting `edge_exists` boolean to the
face-split call, which then **adopts** that edge instead of allocating a
duplicate. This is still a single SFME call — no second Euler operator — and
it is the *only* place connect-verts departs from the plain face-split. It is
a rare case (connect-verts on a face that already carries an interior chord
between two of the very corners being connected — a configuration observed
in practice) but must be handled to avoid wire duplicates — see §8.

### 6.3 Deferred duplicate-face cleanup

Adopting a pre-existing edge via the §6.2 reuse path can occasionally produce
a **duplicate face** — a sub-face whose corner cycle exactly matches an
already-present face. This is the caller-side cleanup that SFME's edge-reuse
variant leaves to its caller
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.1), and it
is the same duplicate-face outcome the triangulate operator reaches by its own
edge-reuse route (see
[`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §9.4
for the duplicate-tri contract). After each reuse split, connect-verts checks
both resulting sub-faces for a duplicate and **defers** removal: it records the
offending sub-faces and kills them only after the whole face's chord list has
been processed (killing mid-loop would invalidate the working-face
re-resolution of §6.1). On the overwhelmingly common path (no pre-existing
interior edge between connected corners) the reuse variant is never invoked, no
duplicate is ever produced, and this cleanup is a no-op.

Note that connect-verts' duplicate handling is *not* the same machinery as
triangulate's. Triangulate builds its triangles through a
face-create-with-edge-reuse primitive and discovers duplicates by a radial
walk of the reused edge ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
§9.4); connect-verts builds its sub-faces through SFME and discovers
duplicates by the post-split per-sub-face check above. Both *avoid* duplicate
edges by reusing an existing edge, and both *defer* killing duplicate faces,
but they reach those outcomes through different primitives. The shared
discipline is the deferral, not the detection mechanism.

### 6.4 Split refusal is an invariant violation, not an expected outcome

The face split has exactly **one** refusal condition, and it is purely
topological: it declines when its two target corners are already **adjacent**
on the face ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§8.3). It has no geometric precondition — it does not measure the chord, does
not test whether the chord stays inside the polygon, and cannot fail on a
concave, self-overlapping, or zero-area face. Whatever the chord looks like in
space, if its endpoints are non-adjacent corners of the working face the split
succeeds and hands back a new face and a new edge.

Connect-verts never presents an adjacent pair: §4.2's suppression pass drops
every chord whose endpoints are neighbours in the loop cycle, and §6.1
re-derives both corners on the *current* working face before each call (a
chord whose endpoints no longer share a face is skipped, not split). So the
refusal is **unreachable by construction**, and §9 unwraps it as an internal
invariant assertion rather than handling it.

An implementation that nevertheless observes a refusal has a bug upstream of
the split — a chord list that escaped the suppression pass, or a stale working
face. Treat it as a fatal invariant violation (assert / panic), not as an
expected per-face error to report and recover from. The filters (§5) exist to
control *geometric quality*, not to keep the split from failing.

---

## 7. The `edges.out` buffer

The operator reports into `edges.out`:

- every **newly created** chord edge (flagged at §6.1 as each split
  returns its new edge), and
- every **pre-existing edge** both of whose endpoints are tagged (flagged
  at collection time, §3.1 step 4).

The second category is why `edges.out` is more than "the edges we made". A
caller that selects three collinear verts along an existing edge run
expects the operator to report the run as "connected" even though no new
edge was cut — the two already-adjacent tagged pairs are reported as their
existing edges. This gives the editor a single uniform "here is the set of
edges joining your selected verts" result whether or not a cut was needed,
which the selection-flush framework then highlights.

For A/B comparison this buffer is a **set**, not an ordered list: two
implementations may flag the same edges in different orders. The canonical
topology comparison ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)) does
not depend on `edges.out` at all — it compares the resulting mesh — so the
buffer's ordering is not an observable difference for parity purposes; it
matters only to callers that consume the slot directly.

---

## 8. Edge cases

- **Single tagged vert in a face.** One anchor, no pair, no chord. The
  face is collected (if it has a tagged corner and is an n-gon) but
  produces nothing. No-op for that face.

- **Two adjacent tagged verts.** Both are anchors, but they are immediate
  neighbours on the face — the §4.2 adjacency suppression drops the
  candidate. No chord. The existing edge between them is reported in
  `edges.out` (§3.1 step 4). No-op for the topology.

- **Two non-adjacent tagged verts.** One chord, one split. The canonical
  case: an n-gon with two opposite corners selected is cut into two
  sub-faces along the diagonal between them. This is the simplest
  meaningful test — and on a quad with two opposite corners tagged it is
  exactly one `face_split` along the diagonal, identical to the
  triangulate primitive's single cut.

- **Verts already sharing an edge inside the face.** Handled by the
  `edge_exists` reuse path (§6.2). The split reuses the existing interior
  edge rather than duplicating it; if a duplicate face results it is
  cleaned up per §6.3. No wire duplicate is left behind.

- **A contiguous run of three (or more) tagged corners.** Only the run's
  two endpoints are anchors (§4.1); the interior corners are skipped. One
  chord is drawn between the endpoints, cutting off the run as a sub-face.
  The interior corners stay on the perimeter of the cut-off sub-face,
  unconnected.

- **Three (or more) mutually non-adjacent tagged corners.** All are
  anchors; the consecutive-cycle pairing draws a ring of chords (§4.3),
  carving the face into a central sub-face plus corner caps. The chords do
  not cross because they connect consecutive anchors in cycle order.

- **Tagged verts in different faces.** Each face is processed
  independently (§3). A vert tagged on two faces contributes a corner to
  each face's anchor list separately; there is no cross-face chord. Two
  tagged verts that share no face produce no chord at all (there is no
  face containing both to split).

- **Two tagged verts sharing two faces.** The optimal filter (§5.1) routes
  the chord to a single chosen shared face so only one of the two faces is
  cut between them; the other face's candidate is nulled. Without this
  filter both faces would draw coincident chords. With `check_degenerate`,
  the legal filter independently confirms the chord stays inside whichever
  face it is drawn on.

- **Excluded face.** A face in `faces_exclude` is never collected and never
  split, even if all its corners are tagged (§3.1 step 3). Its existing
  edges between tagged corners are also not reported (the face is skipped
  before the step-4 seeding runs on its corners — the seeding runs per
  incident face and skips the excluded one).

- **Concave face with a chord that would exit the polygon.** With
  `check_degenerate = true` the legal filter (§5.2) nulls the chord; it is
  not cut, and the concave face is left intact for that pair. With
  `check_degenerate = false` the optimal filter does *not* perform this
  geometric test — it only resolves shared-face ownership — so a chord that
  exits a concave polygon is still cut. The split does **not** fail on it
  (§6.4: refusal is topological adjacency only, never geometry); it succeeds
  and yields two sub-faces whose outlines overlap in space. The damage is
  geometric, not structural — the mesh stays topologically valid, but the
  result is not what the caller wanted. Callers feeding concave geometry
  should set `check_degenerate`.

- **Triangle with two or three tagged corners.** Excluded from splitting
  at collection (§3.3). Its existing edges between tagged corners are still
  reported in `edges.out`. No cut.

- **Non-manifold face corner.** Connect-verts operates on the loop cycle of
  a single face; the radial cycle of the face's edges is irrelevant to the
  chord-finding. A face whose edges are non-manifold is split the same way
  as a manifold one — the new chord edge is a fresh interior edge with a
  radial cycle of length 2 (the two sub-faces), regardless of how
  non-manifold the perimeter edges are.

- **Degenerate (zero-area) face.** The optimal filter's angle test and the
  legal filter's projection both degrade on a zero-area face. The operator
  does not specially detect this; behaviour follows whatever the underlying
  angle/projection primitives return for the degenerate input. Callers
  should run a degeneracy cleanup
  ([`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md)) first if zero-area
  faces are possible.

---

## 9. Implementation pseudocode

```rust
fn connect_verts(mesh: &mut Mesh, params: ConnectVertsParams) {
    // §3.1 — tag excludes and inputs, collect candidate faces.
    for &f in &params.faces_exclude {
        mark_face_exclude(mesh, f);
    }
    let mut candidate_faces: Vec<FaceRef> = Vec::new();
    for &v in &params.verts {
        mark_vert_input(mesh, v);
    }
    for &v in &params.verts {
        for l in loops_of_vert(mesh, v) {
            let f = l.face;
            if is_face_excluded(mesh, f) {
                continue;
            }
            if !is_face_tagged(mesh, f) {
                mark_face_tagged(mesh, f);
                if face_len(mesh, f) > 3 {
                    candidate_faces.push(f); // §3.3 skips triangles
                }
            }
            // §3.1 step 4 / §7 — record already-connected adjacent pairs.
            if is_vert_input(mesh, l.prev.vert) {
                flag_into_edges_out(mesh, l.prev.edge);
            }
            if is_vert_input(mesh, l.next.vert) {
                flag_into_edges_out(mesh, l.edge);
            }
        }
    }

    // §4–§6 — per-face: pair anchors, filter, split.
    for f in candidate_faces {
        let anchors = collect_anchors_in_cycle_order(mesh, f); // §4.1
        let mut chords = consecutive_pairs_closing_cycle(&anchors); // §4.2
        drop_adjacent_and_redundant(mesh, f, &mut chords); // §4.2 suppression
        if chords.is_empty() {
            continue;
        }
        if params.check_degenerate {
            null_illegal_chords(mesh, f, &mut chords); // §5.2
        } else {
            null_non_optimal_chords(mesh, f, &mut chords); // §5.1
        }
        cut_chords(mesh, f, &chords); // §6
    }
}

// §6 — cut surviving chords, re-resolving the working face each time (§6.1).
fn cut_chords(mesh: &mut Mesh, f0: FaceRef, chords: &[(VertRef, VertRef)]) {
    let mut working = f0;
    let mut deferred_doubles: Vec<FaceRef> = Vec::new();
    for &(a, b) in chords {
        if a.is_null() {
            continue; // nulled by the filter (§5)
        }
        // §6.2 — does an interior/wire edge already join a–b? If so, the
        // split adopts it (SFME's edge-reuse variant, §8.3.1) instead of
        // allocating a duplicate.
        let edge_exists = edge_between(mesh, a, b).is_some();
        // §6.1 — re-derive each endpoint's loop on the *current* working
        // face. A null means this endpoint is no longer a corner of
        // `working` (it landed on a sub-face produced by another cut), so
        // skip this chord rather than splitting the wrong face.
        let (Some(l_a), Some(l_b)) =
            (face_corner_loop(mesh, working, a), face_corner_loop(mesh, working, b))
        else {
            continue;
        };
        // The split (§8.3 / its §8.3.1 reuse variant) reports refusal when
        // `l_a` and `l_b` are already adjacent corners of `working` — its only
        // refusal condition, and a purely topological one (§6.4). That is
        // unreachable here by construction: §4.2's suppression pass has
        // already dropped every adjacent anchor pair from `chords`, so every
        // surviving chord is a genuine diagonal. Unwrapping asserts that
        // invariant rather than handling a failure (§6.4).
        let (f_new, e_new) =
            face_split_reusing(mesh, working, l_a, l_b, edge_exists)
                .expect("§4.2 dropped every adjacent anchor pair");
        flag_into_edges_out(mesh, e_new);
        if edge_exists {
            // §6.3 — only the reuse path can create a duplicate sub-face.
            collect_doubles_after_split(mesh, working, f_new, &mut deferred_doubles);
        }
        // Continue from one of the two sub-faces; the next chord's fresh
        // lookup (§6.1) re-derives whichever sub-face actually has both its
        // endpoints, so the choice of handle here is not load-bearing.
        working = f_new;
    }
    for f_dup in deferred_doubles {
        kill_face(mesh, f_dup); // §6.3 deferred cleanup, after the chord loop
    }
}
```

The single primitive this operator stands on is **face-split (SFME)**,
documented in
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3 (and its
edge-reuse variant §8.3.1). The same primitive backs dissolve's
`use_face_split` pre-pass. Connect-verts adds no new Euler operator; its
entire contribution is the anchor-pairing logic (§4), the two pre-cut filters
(§5), and the working-face re-resolution (§6.1). The Euler-operator inventory:

- **SFME** (`BM_face_split`) — one call per surviving chord (§6).
- **Face kill** — only for the deferred duplicate cleanup of §6.3, on the
  rare `edge_exists` path.

No SEMV, no JFKE, no vertex-merge, no edge-collapse: connect-verts neither
creates verts nor removes any topology beyond the §6.3 duplicate sub-faces.

---

## 10. Complexity

For a single candidate face `f` with `n` corners and `m` tagged anchors:

- Anchor collection (§4.1): O(`n`) — one walk of the loop cycle.
- Consecutive pairing + suppression (§4.2): O(`m`).
- Optimal filter (§5.1): O(`m`) shared-face angle lookups.
- Legal filter (§5.2): O(`n + m²`) in the worst concave case (project the
  polygon once, then test each candidate against each other), short-circuit
  O(`n`) for convex faces.
- Split phase (§6): O(`m`) face-splits, each O(face size of the sub-face
  being cut) for the loop-cycle surgery and per-loop customdata transfer.

Per-face: O(`n + m²`) worst case with `check_degenerate`, O(`n`) without on
a convex face.

For the whole operator over an input vert set of size `V` whose incident
faces total `F` candidates with total corner count `C`:

- Collection (§3): O(`V + C`) — each input vert's disk is walked once; each
  candidate face is marked once.
- Per-face processing: O(`C`) cumulative for pairing and splitting, plus
  the legal-filter `m²` term per concave face.

Total: O(`V + C`) on the convex / default-filter path; the legal filter
adds a per-concave-face quadratic-in-tagged-corners term that is negligible
for the typical handful of tagged corners per face.

The dominant constant factor is the per-loop customdata transfer that each
face-split performs on the two sub-faces; the chord-finding logic is a
fixed pass over the loop cycle and is dwarfed by the customdata cost on
faces carrying UVs / colours.

---

## 11. Equivalence and testing

Two connect-verts implementations are considered compatible if, for every
operator-parameter tuple and every input mesh, the post-operator meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **`edges.out` enumeration order.** Reported as a set (§7); the canonical
  comparison ignores the buffer and compares the resulting mesh topology,
  so its ordering is not observable for parity.

- **Sub-face customdata identity.** Each face-split assigns per-face
  customdata to its two sub-faces from the parent face; two
  implementations must follow the same SFME customdata convention
  (the same one dissolve's `use_face_split` pre-pass already pins —
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). Pinning
  this requires per-face / per-loop customdata on the source face and
  matching the chord cut order between implementations.

- **Chord cut order.** When a face receives several chords, the order they
  are cut is the anchor cycle order (§4.2). The *resulting topology* is
  order-independent (the chords don't cross), but the customdata-inheriting
  sub-face identities can depend on cut order; matching anchor enumeration
  order keeps the two implementations' sub-face identities aligned.

Strong A/B cases to cover (building on
`bmesh-compat-tests/src/fixtures.rs`):

- **Quad, two opposite corners tagged → one diagonal cut.** The simplest
  meaningful case: `quad` fixture with verts 0 and 2 tagged. Result: the
  quad is cut into two triangles along the 0-2 diagonal. Equivalent to a
  single `face_split` — pins the §4.2 two-non-adjacent-anchors path.

- **Quad, two adjacent corners tagged → no cut.** `quad` with verts 0 and
  1 tagged. The §4.2 adjacency suppression drops the only candidate; the
  quad is unchanged. Pins the adjacency no-op and contrasts the diagonal
  case.

- **Pentagon / hexagon, three mutually non-adjacent corners tagged → chord
  ring.** `pentagon` with verts 0, 2, 4 tagged, or `hexagon` with verts 0,
  2, 4 tagged. Pins the §4.3 cycle-chain shape (central sub-face + caps).

- **Hexagon, a contiguous run of three tagged corners → one endpoint
  chord.** `hexagon` with verts 0, 1, 2 tagged (a run). Only 0 and 2 are
  anchors (§4.1); one chord is drawn between them. Pins the
  isolated-within-run filter.

- **Single tagged corner → no-op.** Any n-gon with one corner tagged. No
  pair, no chord.

- **Triangle tagged → never split.** `tri` with two or three corners
  tagged. Excluded at collection (§3.3); unchanged.

- **`check_degenerate = true` vs `false` on a concave face.** A concave
  n-gon (`concave_pentagon`) with two corners whose chord exits the
  polygon. With `check_degenerate = true` the chord is nulled and the face
  is unchanged; with `check_degenerate = false` the operator attempts the
  cut. This contrast pair pins the §5.2 legality gate against the §5.1
  optimal filter.

- **Two faces sharing the tagged vert pair.** `two_quads_shared_edge` with
  the two shared-edge endpoints *not* tagged but two *other* corners (one
  per quad) tagged such that they're corners of both — the optimal filter
  routes the chord to a single face. Pins §5.1 shared-face ownership.

The diagonal-cut case and the chord-ring case together exercise the two
defining axes of connect-verts: the single-chord face-split path it shares
with triangulate, and the multi-anchor cycle-chain pairing that is unique
to this operator.

---

## 12. Relationship to neighbouring operators

Connect-verts sits between two families:

- **The dissolve family** ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md),
  [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md),
  [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md)) is the *removal* counterpart.
  Dissolve-verts is also vert-seeded but merges the fan around each input
  vert; connect-verts draws chords between input verts. They are near-duals:
  dissolving the chord connect-verts just drew (via dissolve-edges on that
  edge) returns the original face.

- **Triangulate** (see
  [`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) and
  the `triangulate` row of the parity matrix) is the *exhaustive* version of
  the same cut: triangulate inserts chords until every face is a triangle;
  connect-verts inserts only the chords between *selected* corners. The two
  differ in both *which* chords they choose and *how* they cut. The
  chord-selection rule is geometric for triangulate (ear clip / beauty) versus
  the selection-driven anchor pairing of §4 for connect-verts. The cutting
  primitive also differs: triangulate builds each triangle with a
  face-create-with-edge-reuse primitive
  ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
  §9.4), whereas connect-verts uses SFME (and its edge-reuse variant §8.3.1).
  What the two genuinely *share* is the **deferral discipline** for
  duplicate-face cleanup — both detect duplicate faces after cutting and kill
  them at the end of the pass rather than mid-loop (§6.3) — not the detection
  mechanism, which is a radial walk for triangulate and a per-sub-face check
  for connect-verts.

- **`connect_verts_concave`** and **`connect_verts_nonplanar`** are sibling
  *face-set-driven* operators that share connect-verts' family name and goal —
  add interior edges to a face — but **not** its cutting primitive. Despite the
  shared name they do **not** call connect-verts or reuse its per-face split
  phase (§6). `connect_verts_concave`
  ([`CONNECT_VERTS_CONCAVE.md`](CONNECT_VERTS_CONCAVE.md)) reaches the convex
  decomposition by a different route entirely: it **fully triangulates** each
  concave face (the over-cut) and then **merges adjacent triangles back** with
  the Join-Face-Kill-Edge Euler operator wherever the merged face stays convex —
  triangulate + JFKE, not SFME chord-cutting. `connect_verts_nonplanar`
  ([`CONNECT_VERTS_NONPLANAR.md`](CONNECT_VERTS_NONPLANAR.md)) is the non-planar
  counterpart (split faces whose corners leave one plane beyond an
  `angle_limit`); it is the same family of automatic face-set tools, and — unlike
  `connect_verts_concave` — it *does* cut with **SFME**, the same primitive
  connect-verts uses (and it shares connect-verts' in-polygon legality test, §5.2),
  but it picks the diagonal itself by a flattest-halves search and recurses,
  rather than chording a caller-named selection.

The vert-pair connect operator (`connect_vert_pair`, Blender's "connect two
specific verts along the shortest in-face path") is a *different* algorithm —
a path-finding cut across possibly several faces between exactly two verts —
and is documented separately when it lands. Connect-verts (this document) is
the multi-vert, per-face, selection-driven form.
