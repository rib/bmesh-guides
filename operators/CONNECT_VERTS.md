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
| `faces_exclude` | face set | empty | Faces that must never be split, regardless of how many tagged corners they carry. Their sides between tagged corners are still reported (§3.1). The editor uses this to protect hidden faces. |
| `check_degenerate` | bool | `false` | When set, each candidate chord is tested against the face's projected outline before it is cut, and dropped if it fails (§5.2). When clear, a cheaper *optimal* pairing filter is used instead (§5.1). |

The operator emits one output buffer:

- `edges.out` — the set of edges that "connect two tagged verts". This
  includes both the **newly created** chord edges *and* any **pre-existing
  edge** whose two endpoints are both tagged (those count as already-connected
  pairs — a no-op for that pair, but still reported). See §7 for why the
  pre-existing-edge entries matter.

Note what is **not** a parameter, by contrast with the dissolve family:

- No `use_verts` / `use_face_split` post- or pre-passes. Connect-verts is
  a single forward pass; it never collapses verts or merges faces.
- No angle threshold. `check_degenerate` drops chords by the rule of §5.2, which
  does not measure how well shaped the pieces are.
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

[![Three chords enclose T and leave cap c1 at vertex 1, c2 at 3 and c3 at 5.](../assets/illustrations/connect-verts-hexagon-light.webp)](../assets/illustrations/connect-verts-hexagon-light.webp)

*Both views keep the six corners fixed. The stars mark the tagged vertices.
Follow the heavy chords from 2 through 4 and 0 back to 2. The first cut
from 0 to 2 leaves the original face f on c1, the cap at 1. The result
sketch below rearranges the corners.*

<details markdown>
<summary>Text diagram</summary>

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

</details>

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
3. For each input vert `v`, walk the face corners at `v` in fan order
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5, `fan_loops`).
   For the face `f` of each corner:
   - If `f` is EXCLUDE-marked, do not collect it. Step 4 still applies.
   - Otherwise mark `f` with a FACE_TAG mark (once — re-visits are
     idempotent). If `f` has **more than three corners** (`f.len > 3`),
     push it onto the candidate-face work list. Triangles are deliberately
     *not* pushed (see §3.3).
4. While walking `v`'s loops, also seed `edges.out` for **adjacent tagged
   pairs**: if the corner *before* `v` on a face is also tagged, flag the
   edge into `v`'s predecessor into `edges.out`; likewise for the corner
   *after* `v`. This records the "these two tagged verts are already joined
   by an existing edge" no-op pairs (§7) before any splitting begins. It is done
   on every incident face, excluded faces and triangles too.

The candidate-face list may contain a face once even though several of its
corners are tagged — the FACE_TAG mark dedups it. Order in the list follows
the order of the input verts and then the fan of each. The per-face
phase pops faces off its end, so the face collected last is connected first. That
order decides which new edges and faces are stored first. It can also decide which of
two faces is cut, when both have the same two tagged corners (§4.2).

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
1 with anchor 2, and so on. A closing pair joins the first anchor and the last. It
comes last in the list and is stored as (first, last), so its chord runs from the
first anchor to the last. Each pair is a *candidate chord*.

The pairing is "chain through the anchors in cycle order, then close the
loop", **not** "all pairs" (that would be the full diagonal set, which
would over-cut). With `m` anchors the consecutive scheme produces up to `m`
candidate chords (the chain of `m − 1` plus the closing one). Four
rules trim this set down:

- **Adjacent anchors are skipped.** If two consecutive anchors are
  *immediate neighbours* on the face (the corner between them is zero
  corners away — they're directly adjacent around the loop), there is no
  chord to draw: they're already joined by a face edge. The candidate is
  dropped. This applies to the closing pair too: if the first and
  last anchors are adjacent, the closing chord is dropped.
- **The closing pair is skipped when it duplicates the first (the `m = 2`
  case).** With exactly two anchors, "chain" emits the single chord
  {anchor 0, anchor 1}, and "close" would emit {anchor 0, anchor 1} — the
  same pair again. The closing chord is therefore dropped whenever it would
  re-emit the very first candidate, so two non-adjacent anchors yield
  exactly one chord, not two coincident ones.
- **A pair that this call has already joined is dropped.** If an edge joins the two
  vertices, and the operator made or adopted that edge as a chord in a face it
  connected earlier, the pair is dropped. Only consecutive pairs are tested, not the
  closing pair. An edge that is in `edges.out` only because both its ends are tagged
  (§3.1 step 4) does not count. The test is made when the face is paired, after the
  faces before it were cut and before the filter of §5.
- **With no consecutive pair left, there is no closing pair.** If the rules above drop
  every consecutive pair, the face is left alone.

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
all-pairs scheme could place crossing chords; the consecutive scheme cannot,
unless the outline crosses itself (§5.2).

---

## 5. The legality / optimality filter

Before any chord is cut, the candidate chord list for a face is passed
through one of two filters, selected by `check_degenerate`. Both operate by
*nulling out* candidate chords that should not be drawn; survivors proceed
to the split phase.

### 5.1 `check_degenerate = false`: the optimal filter

Two vertices can both be corners of several faces. This filter picks one of those
faces, the chord's **owner**, and drops the chord from `f` if `f` is not the owner. All
of `f`'s chords are tested before any of them is cut.

The owner is looked up again for each face that pairs the two vertices. Take the chord from
`a` to `b`, in the direction §4.2 gives it on `f`:

1. Walk the face corners at `a` in fan order, `fan_loops` in
   [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5.
2. For each one, take the first corner at `b` on the same face, in loop order from the
   face's first corner. Skip the face if it has none, or if the two corners are
   neighbours on it.
3. Score the pair of corners that is left.
4. The highest score wins, and on a tie the one met first.

**Which faces compete.** Every face at the two vertices as the mesh is now, `f` among
them. Faces in `faces_exclude`, hidden faces and pieces cut earlier in this call are not
left out. A triangle never competes, because all its corners are neighbours. If an
excluded face wins, the chord is cut nowhere.

A face that visits `a` twice competes once for each visit. On a face that visits `b`
twice only the first visit counts, so swapping the two ends can change the owner.

**The score** is the dot product of the unit normals of the two pieces the chord would
leave. For a chord that stays inside a flat face it is about 1, wherever the chord divides
the corners. Bending the face along the chord lowers it. A chord that leaves a flat concave
face can give two pieces that wind opposite ways, and then it is about -1. In `f32`:

```rust
/// `l_a` and `l_b` are corners of one face, and not neighbours.
fn split_score(mesh: &Mesh, l_a: LoopRef, l_b: LoopRef) -> f32 {
    match (piece_normal(mesh, l_a, l_b), piece_normal(mesh, l_b, l_a)) {
        (Some(n1), Some(n2)) => n1.x * n2.x + n1.y * n2.y + n1.z * n2.z,
        _ => -1.0, // a piece has no area
    }
}

/// The unit normal of the corners from `first` on to `last`, both included. `None` if
/// the normalisation of BMESH.md §11.1.4 gives the zero fallback.
fn piece_normal(mesh: &Mesh, first: LoopRef, last: LoopRef) -> Option<Vec3> {
    let mut sum = Vec3::ZERO;
    let mut prev = mesh[mesh[last].vert].position; // the side from last to first is added first
    for corner in corners_from_to(mesh, first, last) {
        let curr = mesh[mesh[corner].vert].position;
        sum.x += (prev.y - curr.y) * (prev.z + curr.z);
        sum.y += (prev.z - curr.z) * (prev.x + curr.x);
        sum.z += (prev.x - curr.x) * (prev.y + curr.y);
        prev = curr;
    }
    normalize_unless_zero(sum)
}
```

This is Newell's sum of [`../BMESH.md`](../BMESH.md) §11.1.3, for a piece of any length.
The face's stored normal is not read. Two flat faces often differ only in the last bits
of their scores, so the width, the order of the terms and scaling by the reciprocal of the
length (§11.1.4 there) all decide owners.

**One face or none.** A face that competes alone wins whatever its score, even -1. If no
face competes, the chord is dropped. That needs a face that visits `b` twice, where the
first visit is next to `a`.

**Ties.** Faces that both leave a piece without area tie at -1. Any higher score beats
them. The case in §11 of two faces that share the tagged pair is such a tie.

Two faces can pair the same vertices in opposite directions. Both then get the same
scores, but one walks the fan of `a` and the other the fan of `b`. If the two faces tie
for the highest score, the two fans can meet them in different orders:

- Each face names the other. Neither is cut.
- Each face names itself. The one connected first is cut, and the other then drops the
  pair (§4.2).

The faces are scored as they are when `f` is filtered. Once the owner has been cut, `a`
and `b` are neighbours in its pieces, and `f` could win. The rule of §4.2 for pairs
already joined drops the pair before that.

### 5.2 `check_degenerate = true`: the legal filter

With degeneracy checking on, this filter replaces the optimal one. It projects the
face to 2D. If the outline counts as convex, every chord is legal. Otherwise each
chord is tested against the corners at its ends, then against the sides of the
outline, then against the other candidates. A chord that fails is dropped.

The tests work on corners of the face, not on vertices, and compute in `f32` with
the operand order shown. No comparison has a tolerance, apart from the cutoff below
which a vector counts as zero.

**The projection.** Project every corner with `face_frame` of the face's *stored*
normal ([`../BMESH.md`](../BMESH.md) §10.1.1). Do not recompute the normal, and do
not use the negated frame that triangulation uses: it mirrors the outline and
reverses the corner angles below. The result is not flipped to a fixed winding. A
current normal always gives a counter-clockwise outline, whichever way the face is
wound in space.

**When an outline counts as convex.** Take the cross product of the two sides at
each corner. The outline is convex unless one product is above zero and another is
below.

```rust
fn counts_as_convex(points: &[Vec2]) -> bool {
    let n = points.len();
    let turn = |i: usize| {
        let before = points[(i + n - 1) % n] - points[i];
        let after = points[i] - points[(i + 1) % n];
        before.x * after.y - before.y * after.x
    };
    !((0..n).any(|i| turn(i) > 0.0) && (0..n).any(|i| turn(i) < 0.0))
}
```

A product of exactly zero is ignored, so these also count as convex:

- an outline with straight corners, or with a side that doubles back on itself;
- a face that projects onto a point, or onto a line if every product computes to zero;
- a concave outline whose only reflex corner is doubled by a second corner at the
  same place, because both products there are zero;
- an outline that crosses itself but always turns the same way, such as a
  five-pointed star.

A convex outline skips every test below, including the one between chords. A chord
along a straight side is therefore legal, even when the piece it cuts off has no
area. On a star, a chord outside the face is legal too.

Rounding can give a straight corner a tiny turn either way. If it goes against the
other corners, the outline is not convex and the chord tests run. The same happens to
a face that projects onto a slanted line, when its corners get turns of both signs.

**The corner angles.** Before the chord tests, subtract the mean of the projected
corners from each: sum them from the face's first corner, multiply by
`1.0 / n as f32`, and subtract. The convexity test uses the points before this step.
Everything below uses the centred points, including the tests for equal points.

If the two ends of a chord are equal points, the chord passes this test. Otherwise, at each end, turn clockwise from the previous side to the next side.
The chord must be met on the way or at the end:

```rust
// `chord` runs from this corner to the other end. All three are unit vectors.
fn chord_leaves_corner_legally(to_previous: Vec2, to_next: Vec2, chord: Vec2) -> bool {
    clockwise_angle(to_previous, chord) <= clockwise_angle(to_previous, to_next)
}

fn clockwise_angle(from: Vec2, to: Vec2) -> f32 {
    let sine = from.y * to.x - from.x * to.y;
    let cosine = from.x * to.x + from.y * to.y;
    let angle = f32::atan2(sine, cosine);
    if angle < 0.0 {
        (f64::from(angle) + std::f64::consts::TAU) as f32
    } else {
        angle
    }
}
```

`to_previous` points to the previous corner and `to_next` to the next one. If a
neighbour's projected point equals the corner's, use the corner beyond it, moving at
most `n - 3` more corners. At the second end `chord` is the first end's unit vector
negated.

To make a unit vector, divide each component by the length: `v.x / length` and
`v.y / length`, with `length = (v.x * v.x + v.y * v.y).sqrt()`. Do not multiply by the
reciprocal, as [`../BMESH.md`](../BMESH.md) §11.1.4 does for normals. The last bits
differ, and that changes which chords are legal along slanted sides. A vector whose
squared length is at most `1e-35` becomes zero.

**The sides of the outline.** Drop a chord that crosses a side at an interior point
of both. Skip the two sides that meet at each of its end corners.

```rust
fn cross_inside(a0: Vec2, a1: Vec2, b0: Vec2, b1: Vec2) -> bool {
    let (a, b, gap) = (a1 - a0, b1 - b0, a0 - b0);
    let divisor = a.x * b.y - a.y * b.x;
    if divisor == 0.0 {
        return false; // parallel, or one segment has no length
    }
    let along_a = (gap.y * b.x - gap.x * b.y) / divisor;
    let along_b = (gap.y * a.x - gap.x * a.y) / divisor;
    0.0 < along_a && along_a < 1.0 && 0.0 < along_b && along_b < 1.0
}
```

The side is segment `a`. It runs from a corner to the next in loop order, so the
closing side runs from the last corner to the first. The chord is segment `b`, in the
order §4.2 stored it. Touching a corner, ending on a side, or running along a side is not a crossing.

**The other candidates.** Go through the remaining chords in pairing order. Drop a
chord if `cross_inside` holds between it, as `a`, and any *later* chord that is still
there, as `b`. Skip pairs that share an end corner. Of two chords that cross, the
earlier goes. On an outline that does not cross itself, this test finds nothing,
because the chords of §4.2 do not interleave.

**Straight corners on an outline that is not convex.** The rules above give:

| Chord | Result |
|---|---|
| Between two corners of one straight side, over the straight corners between them | legal |
| From a straight corner into the face | tested like any other |
| Through a corner elsewhere on the outline, touching it only | legal |
| Along one side, over a notch, and along a side in line with the first | legal, though it leaves the face over the notch |

The table assumes exact arithmetic. When the lines are slanted, rounding can drop a
chord in the first, third and last rows:

- **The corner angles** (first and last rows). The chord points along a side, at the
  limit of the allowed turn. The unit vectors to the near and the far corner can differ
  in the last bit, which can put the chord outside the turn.
- **The side test** (first, third and last rows). A side that the chord runs along or
  touches can compute as crossed. Sides that share an end corner with the chord are
  skipped, so in the first row this takes two or more straight corners under the chord.

An implementation has to follow the operand order above to drop the same chords.

**A stored normal that is not current.** A zero stored normal selects the zero-normal
frame, which drops `z`. A face lying in `xy` whose true normal points along `+z` is
tested exactly as with that normal. One whose true normal points along `−z` is
projected clockwise. On a concave face the angle test then keeps chords that run
outside and drops chords that run inside. The convexity and crossing tests do not
depend on the winding. Any other face is flattened onto `xy`, which distorts it, and a
face perpendicular to `xy` becomes a segment, which counts as convex if every product
computes to zero. A nonzero normal
left from before the corners moved is used the same way.

The two filters answer different questions — "which shared face owns this
chord?" (optimal) versus "is this chord legal on this face's outline?" (legal) —
and a caller picks based on whether the input geometry is trusted to be
well-behaved. The editor uses `check_degenerate = true` for interactive
use (geometry may be arbitrary); batch tools that have already validated
their input use the cheaper default.

---

## 6. The split phase

After filtering, the surviving candidate chords for the face are cut one at
a time. This phase has a subtlety the dissolve `use_face_split` pre-pass
does not: **the face identity changes as chords are cut**, so each chord
is cut in the face that the split before it created (§6.1).

### 6.1 Re-resolving the face per chord

The working face is the face itself for the first chord. After each split it is the
**new** face that the split returned
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). No other piece is
ever looked at again.

A chord is kept as two vertices, not as the two corners that §4 paired. Just before
the cut, look each vertex up on the working face: take its first corner in loop order,
starting at the face's first corner. §8.3 there says which corner is first after a
split. Then split from the first vertex's corner to the second's.

On a face that visits each tagged vertex once, the new face always has both ends of
every later chord. The surviving handle keeps the corners from the chord's first end
round to its second. The new face has the rest, and the later anchors and the first
one are there. This also holds when §5 dropped some of the chords.

On a face that visits a tagged vertex more than once, the lookup can find another visit
than the one that was paired. The cut then runs from that corner, the split is
refused, or an end of a later chord is missing. §6.4 covers the last two.

### 6.2 Pre-existing edge between a tagged pair

If a candidate chord's two endpoints already happen to be joined by an edge
— a wire edge, or an edge of any face — connect-verts invokes SFME's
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
a **duplicate face** — a sub-face with the same edges as a face that is already
there. This is the caller-side cleanup that SFME's edge-reuse
variant leaves to its caller
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.1). The
triangulate operator can also leave duplicates when it reuses an edge, but it tests for
them differently, by the triangle's third vertex
([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §9.4). After each reuse split, connect-verts checks
both resulting sub-faces for a duplicate and **defers** removal until cutting stops in
the face, whether its chords are all cut or one ended it early (§6.4). Removing a piece
sooner could remove the working face of the next chord (§6.1).

**Which faces are duplicates.** A piece is a duplicate if another face has its edges in
the same cyclic order, in either direction and from any corner. The number of corners is
then the same too. Two faces over the same vertices are not enough:

| The piece is `(a, b, c, d)`, and there is a face | Duplicate |
|---|---|
| `(c, d, a, b)` or `(c, b, a, d)` on the same edges | yes |
| `(a, b, d, c)`, the same vertices in another order | no |
| `(a, b, c, d)` with a second edge between `c` and `d` | no |

A duplicate is on every edge of the piece, so only the faces on the piece's first edge
are looked at. This is the test of [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.2. Excluded
and hidden faces count. The piece is the one removed, and the other face stays. If both
pieces have a duplicate, both are removed.

**A piece can be its own duplicate.** The search looks at every other corner on the first
edge, and one of those can be on the piece itself. The piece then matches itself if its
edges read the same from that corner, which happens in two shapes:

- It runs out along some edges and back along the same ones, as `(a, b, a, c)` does. Take
  the face `(a, b, a, c, d)` with `a`, `b` and `c` given: the chord `a`–`c` leaves this
  piece, and it is removed with no other face there.
- It goes round the same edges more than once.

A piece that only uses its first edge twice is no duplicate of itself. Whether the search
meets the piece or another duplicate first makes no difference, because the piece is
removed either way. Only a face that visits a tagged vertex more than once can leave such
a piece.

The search after a join is the same one, but never finds the union itself: the union has
each of its edges once.

A duplicate is recorded by one of its corners, not as a face. For the piece that kept
the old face, that is the corner at the chord's first vertex. For the new face, it is
the corner at the second vertex. When cutting stops, the face that has the recorded
corner **then** is removed. A later chord can split the duplicate and leave that corner
in another piece, and the piece removed is then not a duplicate.

For example, take the face `(a, z, b, c, m, d, n)` with `a`, `b`, `c` and `d` given, and
an excluded face `(a, b, c, m, d, n)`. `check_degenerate` is on and all three chords are
legal. With it off, the excluded face can win `c`–`d` and `a`–`d` (§5.1), and those chords
are then dropped.

1. The chord `a`–`b` adopts the edge between them. The new face `(b, c, m, d, n, a)` is a
   duplicate, recorded by its corner at `b`.
2. The chord `c`–`d` cuts off `(c, m, d)`, and the corner at `b` goes to the new face.
3. The chord `a`–`d` splits that into `(a, b, c, d)` and `(d, n, a)`. The corner at `b` is
   in the first, so `(a, b, c, d)` is removed.

On the overwhelmingly common path (no pre-existing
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

### 6.4 A chord that cannot be cut

Two things stop a chord:

- **An end is missing.** The working face has no corner at one of the two vertices.
- **The split refuses.** The two corners found are adjacent on the working face. This is
  the split's only refusal here
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). It does not
  look at positions, so a chord that leaves a concave or zero-area face is still cut.

Both have the same result:

1. No more chords are cut in that face, even ones that could be.
2. The chords already cut in it stay, and stay in `edges.out`.
3. The chord that failed records no duplicate. Those recorded by earlier chords of the
   face are still removed, once each (§6.3).
4. The remaining faces are connected as usual.
5. The operator raises an error that says the vertices could not be connected, once for
   each such face. The error has the highest level, but it stops nothing: `edges.out`
   is filled in the normal way, and the caller has to ask whether an error was raised.

Report the unfinished face to the caller, and do not panic.

**When it happens.** Only a face that visits a tagged vertex more than once can get
here. On any other face §4.2 drops adjacent pairs, a cut does not make the ends of a
later chord adjacent, and §6.1 shows that no end goes missing. Three examples, each
with the first corner listed first:

| Face | Given | What happens |
|---|---|---|
| `(a, t, p, a, q, x)` | `a`, `t`, `x` | The chords from `t` to the second `a` and from there to `x` are looked up at the first `a`, next to both. The first of them that §5 kept is refused. `t`–`x` could be cut and is not. |
| `(a, c, n, e, a, g, h, i)` | `a`, `n`, `h` | `a`–`n` is cut, which makes `a` and `n` adjacent in the new face. The chord from `n` to the second `a` is looked up there. Refused. |
| `(a, p, x, q, a, r, y, s)` | `a`, `p`, `x`, `y`, `s` | The first chord runs from `x` to the second `a`, and is looked up at the first. The new face is `(a, p, x)`. The next chord ends at `y`, which is missing. |

**Cases with no defined result.** Do not run any of them on BMesh:

- *A chord between two visits to one vertex.* Two anchors can be two visits to the same
  vertex, as on `(a, b, a, c)` with only `a` given. The operator has no check for this.
  Both lookups find the same corner, and the split is given one corner twice. Refuse
  the chord as above. The chord does no harm if an earlier one has already ended the
  face.
- *A refusal on a face that duplicates another.* The side that joins the two adjacent
  corners counts as an existing edge (§6.2), so the working face is checked for a
  duplicate although it was not split. If it has one, it is recorded once per end and
  killed twice. Record nothing for the refused chord. If an earlier chord recorded the
  face, remove it once.
- *Two recorded corners in one face.* Two chords can each record a duplicate, and both
  corners can be in the same face when cutting stops (§6.3). That face is killed twice.
  Remove it once. This one needs no refusal.

The three cases with no defined result, and the raised error, come from reading the
operator. Runs confirm the rest, with `check_degenerate` on and off.

---

## 7. The `edges.out` buffer

The operator reports into `edges.out`:

- every **newly created** chord edge (flagged at §6.1 as each split
  returns its new edge), and
- every **pre-existing edge** both of whose endpoints are tagged (flagged
  at collection time, §3.1 step 4).

Both are reported whether or not a face was left unfinished (§6.4).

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

- **Two tagged verts sharing two faces.** At most one of the faces is cut between them.
  With `check_degenerate` off, it is the owner that the optimal filter picks (§5.1), and
  neither is cut if the owner is an excluded face. Neither is cut either if the two tie,
  pair the vertices in opposite directions, and each names the other (§5.1).
  With the check on, it is the first face connected in which the chord is legal, so the
  collection order decides (§3.1). The other face drops the pair, because the chord already
  joins it (§4.2). The exception is a closing pair, which is not dropped: a face with
  three or more anchors can be cut along the same edge again. The edge is adopted
  (§6.2), and ends up with four faces.

- **Excluded face.** A face in `faces_exclude` is never collected and never
  split, even if all its corners are tagged (§3.1 step 3). Its existing
  edges between tagged corners are still reported in `edges.out` (§3.1 step 4).

- **Concave face with a chord that leaves the face.** With
  `check_degenerate = true` the legal filter drops a chord that starts outside
  the corner at either end or crosses a side. It keeps one that leaves the face
  only over a notch between two sides in line (§5.2). With
  `check_degenerate = false` the optimal filter does *not* perform this
  geometric test — it only resolves shared-face ownership — so any such chord
  is still cut. The split does **not** fail on it
  (§6.4: refusal is topological adjacency only, never geometry); it succeeds
  and yields two sub-faces whose outlines overlap in space. The damage is
  geometric, not structural — the mesh stays topologically valid, but the
  result is not what the caller wanted. Callers feeding concave geometry
  should set `check_degenerate`.

- **Face that visits a tagged vertex more than once.** A chord can be cut from
  another visit than the one paired, or end the face early (§6.1, §6.4).

- **Triangle with two or three tagged corners.** Excluded from splitting
  at collection (§3.3). Its existing edges between tagged corners are still
  reported in `edges.out`. No cut.

- **Non-manifold face corner.** Connect-verts operates on the loop cycle of
  a single face; the radial cycle of the face's edges is irrelevant to the
  chord-finding. A face whose edges are non-manifold is split the same way
  as a manifold one — the new chord edge is a fresh interior edge with a
  radial cycle of length 2 (the two sub-faces), regardless of how
  non-manifold the perimeter edges are.

- **Degenerate (zero-area) face.** The operator does not detect one. The legal
  filter projects it by its stored normal, which is zero if it is current. If the
  projected corners lie on a line and every turn computes to zero, the outline
  counts as convex and every chord is legal (§5.2). The optimal filter
  scores the face -1 only if the sum for one of the two pieces gives the zero fallback.
  Rounding often leaves a small rest instead, and the score then depends on it. The face is
  still cut if no other competes (§5.1). Callers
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
        for l in fan_loops(mesh, v) {
            let f = l.face;
            if !is_face_excluded(mesh, f) && !is_face_tagged(mesh, f) {
                mark_face_tagged(mesh, f);
                if face_len(mesh, f) > 3 {
                    candidate_faces.push(f); // §3.3 skips triangles
                }
            }
            // §3.1 step 4 / §7 — record already-connected adjacent pairs, on
            // excluded faces too.
            if is_vert_input(mesh, l.prev.vert) {
                flag_into_edges_out(mesh, l.prev.edge);
            }
            if is_vert_input(mesh, l.next.vert) {
                flag_into_edges_out(mesh, l.edge);
            }
        }
    }

    // §4–§6 — per-face: pair anchors, filter, split.
    while let Some(f) = candidate_faces.pop() { // last collected, first cut (§3.1)
        let anchors = collect_anchors_in_cycle_order(mesh, f); // §4.1
        // §4.2 — `is_chord` is true for an edge flagged by `flag_as_chord` below, and
        // not for one that is only in edges.out.
        let mut chords = consecutive_pairs(&anchors);
        chords.retain(|&(l_a, l_b)| {
            !are_adjacent(l_a, l_b)
                && !edge_between(mesh, l_a.vert, l_b.vert).is_some_and(|e| is_chord(mesh, e))
        });
        if chords.is_empty() {
            continue; // no closing pair either
        }
        let closing = (anchors[0], anchors[anchors.len() - 1]);
        if !are_adjacent(closing.0, closing.1) && chords[0] != closing {
            chords.push(closing);
        }
        if params.check_degenerate {
            null_illegal_chords(mesh, f, &mut chords); // §5.2
        } else {
            chords.retain(|&(l_a, l_b)| chord_owner(mesh, l_a.vert, l_b.vert) == Some(f)); // §5.1
        }
        cut_chords(mesh, f, &vertex_pairs(&chords)); // §6
    }
}

// §6 — cut surviving chords, re-resolving the working face each time (§6.1).
fn cut_chords(mesh: &mut Mesh, f0: FaceRef, chords: &[(VertRef, VertRef)]) {
    let mut working = f0;
    let mut corners_of_doubles: Vec<LoopRef> = Vec::new();
    for &(a, b) in chords {
        // §6.2 — does an interior/wire edge already join a–b? If so, the
        // split adopts it (SFME's edge-reuse variant, §8.3.1) instead of
        // allocating a duplicate.
        let edge_exists = edge_between(mesh, a, b).is_some();
        // §6.1 — the first corner of each vertex on the working face. `split` is
        // None if an end is missing, if both ends are one vertex, or if the
        // corners are adjacent.
        let split = match (
            face_corner_loop(mesh, working, a),
            face_corner_loop(mesh, working, b),
        ) {
            (Some(l_a), Some(l_b)) if a != b => {
                face_split_reusing(mesh, working, l_a, l_b, edge_exists)
                    .map(|(f_new, e_new)| (l_a, l_b, f_new, e_new))
            }
            _ => None,
        };
        let Some((l_a, l_b, f_new, e_new)) = split else {
            report_unfinished_face(mesh); // §6.4
            break;
        };
        flag_as_chord(mesh, e_new); // also in edges.out (§7)
        if edge_exists {
            // §6.3 — only the reuse path can create a duplicate sub-face.
            // Record it by its corner: `l_a` is on `working`, `l_b` on `f_new`.
            for corner in [l_a, l_b] {
                if has_duplicate(mesh, corner.face) { // by edges, not vertices
                    corners_of_doubles.push(corner);
                }
            }
        }
        working = f_new; // §6.1 — always the new face
    }
    // §6.3 — the faces that have the corners now, each once.
    let doubles: Set<FaceRef> = corners_of_doubles.iter().map(|corner| corner.face).collect();
    for f_dup in doubles {
        kill_face(mesh, f_dup);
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
- Legal filter (§5.2): O(`n`) for an outline that counts as convex. Otherwise
  O(`n·m + m²`): each candidate is tested against every side and every other
  candidate.
- Split phase (§6): O(`m`) face-splits, each O(face size of the sub-face
  being cut) for the loop-cycle surgery and per-loop customdata transfer.

Per-face: O(`n·m + m²`) worst case with `check_degenerate`, O(`n`) on an outline
that counts as convex.

For the whole operator over an input vert set of size `V` whose incident
faces total `F` candidates with total corner count `C`:

- Collection (§3): O(`V + C`) — each input vert's disk is walked once; each
  candidate face is marked once.
- Per-face processing: O(`C`) cumulative for pairing and splitting, plus
  the legal filter's `n·m + m²` term per concave face.

Total: O(`V + C`) on the convex / default-filter path; the legal filter
adds a term per concave face that is small for the typical handful of tagged
corners.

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

- **`check_degenerate = true` on the boundary cases of §5.2.** On a concave face: a
  chord along a straight side, one over a notch, one touching a corner, and one from a
  doubled corner. Also a concave face `2e-7` across, two chords that cross, and a
  clockwise face with a zero stored normal.

- **Two faces sharing the tagged vert pair.** `chain_through_edge_pair_verts(1)` with
  the two ends of the chain tagged. Both are corners of both faces, and one face is cut.
- **The owner of a shared chord** (§5.1). A face where the two are neighbours; a flat face
  beside a bent one whose corners the chord bisects better; ties at 1 and at -1; an
  excluded owner; a face that visits one end twice; and random faces.
- **Faces over the same vertices as a piece** (§6.3). The same edges in either winding,
  another order, and a parallel edge.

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
  connect-verts uses (and it shares connect-verts' legality rule, §5.2),
  but it picks the diagonal itself by a flattest-halves search and recurses,
  rather than chording a caller-named selection.

The vert-pair connect operator (`connect_vert_pair`, Blender's "connect two
specific verts along the shortest in-face path") is a *different* algorithm —
a path-finding cut across possibly several faces between exactly two verts —
and is documented separately when it lands. Connect-verts (this document) is
the multi-vert, per-face, selection-driven form.
