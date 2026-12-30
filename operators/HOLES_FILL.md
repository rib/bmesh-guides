# Holes Fill

This document describes the **holes-fill** operation: the "find every open hole
in this surface (up to a size limit) and cap it" tool. The input is a *set of
edges*; the operator treats them as a boundary edge net, discovers the minimal
closed cycles those edges bound, caps each with **one face**, optionally throws
away any cap with too many sides, and finally copies the surrounding surface's
material/UV/smooth attributes (and coherent winding) into the new faces.

It is the kernel behind the editor's "fill holes" command — the tool that
patches the open boundary loops of a mesh in bulk. Where
[edgeloop-fill](EDGELOOP_FILL.md) demands the input already be clean closed
loops (one n-gon per loop) and [triangle-fill](TRIANGLE_FILL.md) tiles arbitrary
regions with a sweep triangulation, holes-fill sits between them: it accepts an
arbitrary boundary-edge selection, *discovers* the holes by a minimal-cycle
search over those edges, and caps each discovered hole with a single n-gon — then
filters the result by perimeter size and inherits attributes from the
surrounding mesh.

```
   input: a surface with a triangular hole         after holes_fill (sides=0):
   (its three rim edges are selected)              the hole capped by one tri

        ___________                                 ___________
       |  \      / |                               |  \######/ |
       |   \    /  |                               |   \####/  |
       |    \  /   |              ===>             |    \##/   |
       |     \/    |                               |     \/    |   one new
       |  (hole)   |                               |  (capped) |   triangular
       |___________|                               |___________|   face
```

The single most important classification fact — the one that resolves a standing
open item in
[`../../bmesh-parity/FOLLOWUPS.md`](https://github.com/kurn-app/bmesh-parity/blob/main/FOLLOWUPS.md) under "Fill
family ↔ CDT" — is that **holes-fill is not a triangulation operator and does not
consume the
[Constrained Delaunay triangulation prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/constrained_delaunay.md).**
It caps each discovered hole with *one* face whose perimeter is the hole's own
boundary cycle; there is no interior diagonal, no sweep, and no circumcircle
test. Its fill engine is a **boundary-edge minimal-cycle search** — the shared
*edgenet fill* core — not a constrained-Delaunay solver. See §1.1.

---

## 1. Parameters

At the operator (BMOP) level holes-fill takes one element buffer and one knob:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The boundary edges to treat as the hole rims. The operator tags exactly these edges and runs the minimal-cycle fill over the tagged subset only (§3, §4). An edge participates in a cap only while it is *fillable* — wire (no face) or boundary (exactly one face); see §4.1. |
| `sides` | int | `0` | The **maximum** perimeter vertex count a cap may have to be kept. After every hole is filled, any new face with **more than** `sides` corners is deleted (§5). `0` is the sentinel for *no limit* — every cap is kept regardless of size. |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `faces.out` | face set | Every **new** face the operator created and kept — one n-gon per filled hole that survived the `sides` filter (§5). A hole left unfilled (too many sides, or no closable cycle) contributes nothing. |

There is **no `normal` parameter** and no `mat_nr` / `use_smooth` knob: holes-fill
does not let the caller choose orientation or material. Instead it *inherits* both
from the surrounding surface — winding is made coherent with, and material / UV /
smooth attributes are copied from, an adjacent face, either pre-existing or a cap
resolved earlier (§6). Only a cap with no chain of shared edges to an existing face
(such as the cap of a free wire loop) has no surface to inherit from; its winding is
set by a recalculate-face-normals pass over such caps (§6.3).

The operator carries the `NORMALS_CALC` and `SELECT_FLUSH` type flags.

### 1.1 Holes-fill is not a triangulation — no CDT dependency

This is the load-bearing classification fact. Holes-fill produces, per discovered
hole, **one face with as many corners as the hole's boundary cycle has
vertices**. It introduces no interior edge and no interior vertex inside a hole,
so there is no triangulation to compute, no choice of diagonals
(contrast [`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §1.2.4), and no
circumcircle or Delaunay question of any kind. The fill engine is a graph search
over the tagged boundary edges (§4), not a geometric triangulator.

**Consequence for the CDT prerequisite.** The
[FOLLOWUPS "Fill family ↔ CDT"](https://github.com/kurn-app/bmesh-parity/blob/main/FOLLOWUPS.md) breakdown listed
holes-fill among the "likely CDT consumers." That guess resolves to **no:
holes-fill does not consume the `CdtProvider`.** It belongs with
[`edgeloop_fill`](EDGELOOP_FILL.md) on the *non-triangulating* side of the fill
family: its output is a single n-gon per hole, not a triangle soup. A loopmesh
implementation needs the shared edgenet minimal-cycle search plus an n-gon face
builder; it must not reach for a triangulation library. (The CDT remains relevant
only to fill operators whose contract is genuinely "Delaunay triangulation of a
constrained region," which this is not.) Because each cap is a single n-gon — and
because the §6 winding-coherence pass makes the cap's orientation *determinate* —
the canonical hole-in-a-surface case is **directly isomorphism-comparable**
(winding-sensitively) against BMesh, with no need for the invariant/property
comparison layer triangle-fill's raw fill requires (§8).

### 1.2 Relationship to the edgenet fill

Holes-fill is, structurally, a thin convenience wrapper over a shared **edgenet
fill** core plus two post-passes:

1. tag the input edges as the boundary net (§3);
2. run the edgenet minimal-cycle fill over the tagged net (§4) — *this is the
   shared core*;
3. apply the `sides` perimeter cap by deleting oversized caps (§5);
4. inherit surrounding attributes and coherent winding into the caps (§6).

The minimal-cycle core in §4 is the same engine the `edgenet_fill` operator is
built on; this guide documents it to implementable depth here because holes-fill
is the first of that family to be distilled. A future `EDGENET_FILL.md` would
share §4 verbatim and differ only in its pre-processing and parameters. One
caveat worth stating up front: BMesh's holes-fill passes the *boundary-edge*
tagging into the core but does **not** thread `sides` into the search — the
search runs unconstrained and `sides` is enforced afterwards by deletion (§5).
That is a deliberate "workaround" shape in BMesh, not an incidental detail; §5
explains why it is observable.

---

## 2. The structural picture

The operator is **additive over a fixed vertex set**, then selectively
**subtractive** for the `sides` cap:

- **No vertex is created.** Every corner of every cap is an existing endpoint of
  an input (or net-reachable) edge.
- **No edge is created for a simple hole.** When a hole's rim is already a closed
  cycle of tagged edges, the cap's perimeter *is* that cycle and every side
  already exists. (The shared core can in principle close a cap across a chord
  that exists in the tagged net; it never invents a brand-new edge — every cap
  side is looked up among existing edges, §4.6.)
- **One face is created per discovered hole**, spanning that hole's minimal
  boundary cycle (§4), then — if `sides != 0` and the cap is too large — deleted
  again (§5).
- **Surviving caps inherit attributes and winding** from an adjacent existing
  face or an earlier-resolved cap (§6).

The radial-cycle consequence mirrors the other fills: each rim edge that
previously bordered exactly one face (the rim of a hole in an existing surface)
gains its cap and becomes manifold; each rim edge that previously bordered no
face (a free wire loop) gains its first face. An edge that reaches two bordering
faces stops being *fillable*; for a hole in an existing surface that is what
keeps its rim from being capped twice. A free-wire rim edge, by contrast, still
borders only one face after its single cap and therefore stays fillable — so
what stops *it* being re-capped is not loss of fillability but the overlap
test (§4.4); see the termination argument in §4.5.

---

## 3. Phase 1 — tagging the boundary net

The operator first marks its working set. It clears the working tag on **all**
edges and faces of the mesh, then sets the tag on exactly the input `edges`.
Everything downstream — which edges the search may step along, which faces are
"new" — is keyed off this tag.

```rust
clear_tag(all_edges);
clear_tag(all_faces);
for e in input_edges {
    set_tag(e);
}
```

Because the tag is cleared mesh-wide first, only the caller's edges are ever
considered as hole rims; the surrounding surface's edges are untagged and act
purely as context (their faces are the "existing" faces §6 inherits from).

---

## 4. Phase 2 — the edgenet minimal-cycle fill (the core)

This is the heart of the operator. Over the tagged boundary net, it repeatedly
takes the first cycle the §4.2 search accepts, refines it (§4.5) and creates a
face over it, until no fillable tagged edge remains. The search is a **two-front
breadth-first walk** that grows outward from a seed edge along tagged edges until
the two fronts meet, closing a cycle.

### 4.1 Which edges are fillable ("step-ok")

An edge may be stepped along only when it is **tagged and not yet manifold** —
concretely, it carries the working tag *and* borders **zero or one** face (it is
wire or boundary). An edge that already borders two faces is full: capping it
again would make it non-manifold, so the search skips it.

```rust
fn fillable(e: EdgeKey) -> bool {
    is_tagged(e) && face_count_around(e) <= 1   // wire or boundary
}
```

Fillability decides which edges a walk may *cross*. A second mechanism governs
which edges *remain in the net at all*, and it treats **failed** and
**successful** seeds asymmetrically:

- A seed that closes **no acceptable cycle** (every cycle it can reach is
  refused by §4.3 or §4.4, or it can close nothing) is **removed from the
  tagged net** — untagged outright. That edge can then no longer serve as a
  path edge *or* a connecting edge for any later seed.
- A **successful** seed is different: the edges of an accepted cap **stay
  tagged**. They may be re-queued and seeded again later, since capping them
  does not retire them.

So the net shrinks monotonically as failed seeds are pruned, while a cap's own
edges remain available. There is **no global "each edge may be seeded only
once" rule** — what stops a region being capped twice is the overlap test
(§4.4), not a per-edge one-shot guard.

This asymmetry carries the two properties the gate relies on. Failed-seed
*removal* is what makes a gate refusal **final** (§4.3): the very edge a
refused cycle needed to close is gone from the net, so no later seed can
reconstruct it. And the same monotonic shrinking is what **terminates** the
search even for a free wire loop, where a freshly-capped rim edge still borders
only one face and so stays fillable (§4.5) — termination comes from the net
draining, not from any seed-once bookkeeping.

### 4.2 The two-front path search

The seed is a fillable edge, chosen as §4.5 describes. Its first endpoint
([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.1) roots the **near** front and its second endpoint
roots the **far** front.
Each search attempt gives its two fronts a fresh pair of labels, so marks left on
vertices by earlier attempts never count as claimed by this one.

Each claimed vertex records four things:

- its front;
- its **predecessor**, the vertex it was reached from (a root's predecessor is
  the other root);
- the face bordered by the edge it was reached through (for a root, the seed's
  face, or none if the seed is wire);
- the **spans-distinct-faces flag** (§4.3). A root's flag is raised when the
  seed is wire. A newly claimed vertex's flag is raised when its predecessor's
  flag is raised, or the edge it was reached through is wire, or that edge's
  face differs from the face recorded at the predecessor. The flag therefore
  belongs to the vertex's half-path, and two branches of one front can differ.

Following predecessors from any claimed vertex leads back to its root. That chain
is the vertex's **half-path**.

The search runs in **rings**. Ring 0 holds the two roots. A ring's vertex list is
a stack: ring 0 processes the far root first, then the near root, and every later
ring processes its vertices newest first. To process a vertex `v`:

1. Walk `v`'s edges in disk-cycle order, starting at `v`'s disk anchor
   ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.1, §6.5). For a mesh
   built by creating edges one at a time, that is the order in which `v`'s edges
   were created. Skip any edge whose other end is `v`'s predecessor.
2. Count every remaining edge as a **candidate**, usable or not. If the edge is
   fillable (§4.1), look at its other end `w`:
   - `w` already on `v`'s front: ignore the edge.
   - `w` on the opposite front: the edge is a possible **connecting edge**. It is
     accepted when the §4.3 gate passes (`v`'s or `w`'s flag is raised) and the
     §4.4 overlap test passes. Acceptance ends the search at once. After a refusal
     the walk goes on to `v`'s next edge.
   - `w` not claimed in this attempt: claim it for `v`'s front, set its
     predecessor to `v`, record the edge's face, set its flag as above and push
     it onto the next ring's list.
3. **Chain continuation.** If `v` had exactly one candidate edge and that edge
   claimed a new vertex, pop that vertex straight back off the next ring's list
   and process it now, as part of the current ring. A front running along a chain
   of net vertices with one onward edge each therefore covers the whole chain in
   one ring.

When a ring's list runs out, the next ring's list becomes current and the
**cost** (rings completed) rises by one. If that list is empty, the search has
failed and the seed is untagged (§4.1).

A search may carry a **budget**. Before each ring starts, if the cost has reached
the budget, the search stops with no result and the seed keeps its tag. The main
search has no budget; the refinement searches of §4.5 do.

```
   seed edge (a, b): a roots the near front, b roots the far front.
   They touch across the connecting edge (x, y):

        a --near--> ... --near--> x
        |                         |   <- connecting edge x-y: x is on the near
        b --far---> ... --far---> y      front, y on the far front

   cycle = near half-path + connecting edge + far half-path + seed
   (§4.6 fixes the order its corners are written in)
```

The cost is how many whole rings passed before the connecting edge turned up. A
cycle found in ring 0 is accepted as it stands. A costlier one is checked for a
shorter alternative by the §4.5 refinement before a cap is built.

### 4.3 The spans-distinct-faces gate — only close across a genuine boundary

Not every meeting of the two fronts is a real hole. If both fronts walked only
along edges that all border the *same* existing face, the cycle they trace lies
*inside* that one face, and capping it would duplicate that face. The search
guards against this with the **spans-distinct-faces** flag each claimed vertex
carries for its half-path (§4.2). The flag rises the moment a half-path stops
being confined to a single existing face — either because it has now touched
edges belonging to two different existing faces, or because it has stepped along
a wire edge (which borders no face at all). A connecting edge is accepted **only
when the half-path of at least one of its two ends has the flag raised** — i.e. the cycle genuinely separates
distinct surrounding regions (or open space) rather than sitting wholly within
one face.

This is the rule that lets holes-fill run safely over a selection that happens to
include interior edges of an existing surface: a cycle that would merely re-cap
part of a single existing face is refused.

**The flag follows each half-path, is seeded from the seed edge, and the
connecting edge is not consulted.** Three details make this gate implementable — and they are the
details that separate it from a tempting but *wrong* simplification:

1. **Seeded from the seed edge's face.** A front does not start "unconfined";
   it starts confined to whatever face the *seed* edge borders. If the seed edge
   is wire (borders no face), both fronts start with the flag already raised
   (the cycle touches open space from the outset). Otherwise both fronts start
   confined to the seed edge's single bordering face, and each subsequent step
   compares the stepped edge's bordering face against the face recorded at the
   predecessor, which is the seed's face while the flag is down.
2. **Sticky.** A vertex inherits a raised flag from its predecessor, so once a
   half-path has left the seed face, every extension of it stays flagged.
3. **The connecting edge's own face is never folded in.** Acceptance consults
   only the flags at the connecting edge's two ends, not the face (or wireness)
   of the connecting edge across which they touch. The connecting edge is the one
   edge of the cycle that neither front traversed as a path step, so its face
   plays no part in the decision.

Detail (3) is the load-bearing one. The gate is **not** equivalent to the
whole-cycle test "the cycle's edge set borders ≥ 2 distinct faces, or contains a
wire edge." Those two tests agree only when the distinguishing edge is one a
front actually *traversed*. They diverge precisely when the **only** edge that
escapes the seed face is the connecting edge itself: each front then stays
confined to the single seed face, so the half-path gate **refuses**, while a
whole-cycle test — seeing the connecting edge's wire-ness or third face — would
**accept** and stack a spurious cap.

This divergence is reachable with a stray interior-edge net inside one existing
face. Take an isolated quad `0-1-2-3` (the lone face) plus a wire diagonal
`(0,2)`, and select `{(0,1), (1,2), (0,2)}`. The minimal cycle is the triangle
`0-1-2`: two quad-perimeter edges (each bordering the one face) plus the wire
diagonal.

**Whether this triangle is refused is a property of the gate *and the seed
order*, not of the gate alone.** The seed fixes the two roots, and that in turn
fixes which edge ends up as the bare connecting edge — so the three seedings of
this fixture do not all agree:

- **Seed the perimeter edge `(0,1)` first** — which is what the fill does, since
  it draws seeds in mesh/insertion order and a perimeter edge precedes the wire
  diagonal. Roots are `0` (near) and `1` (far). The far front reaches the apex
  `2` along the *perimeter* edge `(1,2)`, still confined to the face; the near
  front sits at root `0`. The two fronts meet across the wire diagonal `(0,2)`,
  the bare connecting edge between the roots. Neither front traversed a wire or a
  second face, the connecting edge's wire-ness is not consulted, so both flags
  stay low and the gate **refuses**. This is the path the operator actually
  takes, and the cap is declined.
- **Seed `(1,2)` instead.** Roots are `1` (near) and `2` (far). The far front
  now *traverses* the wire diagonal `(0,2)` as a path step to reach `0`, which
  raises its flag (a wire step always raises the flag, detail 1). The fronts
  then meet across `(0,1)`, and because the far flag is up the gate would
  **accept** — here the wire is a traversed path edge, not the connecting edge.
- **Seed the wire diagonal `(0,2)` itself.** Both fronts start flag-raised
  (detail 1: a wire seed lifts both flags from the outset), so the gate would
  **accept**.

So this configuration is refused *because* the fill seeds a perimeter edge first
and the two fronts then bridge across the wire — **not** because the gate
refuses it under every seeding. (A whole-cycle gate, by contrast, sees the wire
diagonal in the edge set under *any* seeding and caps the interior triangle — a
spurious overlap regardless of seed order.)

**A refused seed is removed from the net, which is what makes the refusal
final.** The "seed `(1,2)` would accept" branch above never actually runs,
because of *how* a failed seed is retired (§4.1). When the first seed `(0,1)`
closes no acceptable cycle it is not merely barred from being seeded again — it
is **removed from the tagged net outright** (untagged), so it can serve as
neither a path edge nor a connecting edge for any later seed. With `(0,1)` gone,
a subsequent seed of `(1,2)` can no longer meet its opposing front across
`(0,1)` — the connecting edge it needed is simply not there — so it closes no
cycle either and is removed in turn, and likewise for `(0,2)`. The net drains to
empty and the interior triangle is never capped.

This finality therefore rests on **net-removal of failed seeds, not on a
"seed each edge only once" rule**. If a refused seed merely stopped being
*offered* as a seed but stayed in the net as a still-fillable edge, the `(1,2)`
seeding would later reconstruct the triangle (far front traverses the wire,
raises its flag, accepts across the still-present `(0,1)`). It is precisely
because the failed seed's edge is pruned from the net that no such
reconstruction is reachable.

A correct implementation therefore tracks the flag **per claimed vertex**, seeds
it from the seed edge's bordering face, propagates it stickily along each
half-path, and at a meeting consults only the flags at the two ends — never the connecting edge's
own face. To match the oracle on this fixture it must additionally **seed in
BMesh's order** (a face-bordering edge before the wire diagonal, so the wire
lands as the bare connecting edge) and **remove a failed seed's edge from the
net** (so the refusal cannot be undone by a later seeding). Implementing the
gate as a property of the assembled whole-cycle edge set over-accepts on exactly
the interior-edge-net configuration above, regardless of seed order.

### 4.4 The overlap test

A connecting edge that passes the gate of §4.3 is next tested against the faces
already in the mesh, including caps built earlier in the same call. Call a face
**contained** when it has no more corners than the candidate loop and every one of
its vertices is on the loop. A contained face refuses the loop unless a face examined
after it cancels the refusal. Only the last face examined counts.

**Visit order.** Let `v` be the vertex being processed (§4.2) and `w` the other
end of the connecting edge. The test visits the loop's corners in this order:

1. from the root of `w`'s front along `w`'s half-path to `w`;
2. from the root of `v`'s front along `v`'s half-path to `v`.

`v` is therefore always last. This is not the corner order of §4.6, which depends
on the connecting edge's endpoint order instead.

**The scan.** The answer starts as accepted. At each corner, walk the corner's
faces in loops-of-vert order
([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5):

- Skip a face with more corners than the loop. Skip a face that this test has
  already found not contained.
- If the face is contained, the answer becomes refused and the scan moves to the
  next corner. The faces behind it at this corner are not examined here. A
  contained face is never skipped, so it is examined again at each later corner
  where the walk reaches it.
- If the face is not contained, the answer becomes accepted and the walk goes on
  to the corner's next face.

The answer after the last corner decides. A corner with no face to examine leaves
it unchanged. Hidden faces are examined like any other.

```rust
enum Verdict { Accepted, Refused }

/// One corner's verdict, or `None` when it has no face to examine.
fn corner_verdict(
    corner: VertKey,
    on_loop: &HashSet<VertKey>,
    found_outside: &mut HashSet<FaceKey>,
) -> Option<Verdict> {
    let mut verdict = None;
    let fits = |face: &FaceKey| corner_count(*face) <= on_loop.len();
    for face in faces_in_fan_order(corner).filter(fits) {
        if face_verts(face).all(|vertex| on_loop.contains(&vertex)) {
            return Some(Verdict::Refused);
        }
        // `insert` is false for a face an earlier corner already examined.
        if found_outside.insert(face) {
            verdict = Some(Verdict::Accepted);
        }
    }
    verdict
}

fn overlap_verdict(visit: &[VertKey]) -> Verdict {
    let on_loop = visit.iter().copied().collect();
    let mut found_outside = HashSet::new();
    visit
        .iter()
        .filter_map(|&corner| corner_verdict(corner, &on_loop, &mut found_outside))
        .last()
        .unwrap_or(Verdict::Accepted)
}
```

The size test must come before the vertex test. A face that touches a vertex twice can
have more corners than the loop and still have every vertex on it: `[0,1,2,0,3,4]` has
six corners, all on the five-corner loop `0, 1, 2, 3, 4`. It is skipped and does not
refuse the loop. The `found_outside` check can come before or after the vertex test,
because no face in that set is contained.

An equivalent statement: take the last visited corner that has a contained face.
The loop is accepted if and only if there is no such corner, or some corner
visited after it has a face that is not larger than the loop and has not been
examined yet. A face that also touches an earlier corner has been examined there,
unless it stood behind a contained face in that corner's walk.

Two results follow:

- A contained face that has `v` as a corner always refuses. In particular, a loop
  with exactly the vertices of an existing face that touches each of them once is
  always refused.
- The storage order of faces does not matter by itself. The order of the faces at
  one corner does, and it follows from the disk and radial cycles.

**Each connecting edge is tested from both ends.** A refused edge keeps its tag and
the search goes on (§4.2). When the search first tests the edge `(v, w)`, `w` is
claimed but not yet processed. If the search is still running when `w`'s turn comes,
it finds the same edge again and tests the same loop with the two half-paths
swapped, so that `w` is last. The loop is closed if either test accepts it. A budget
(§4.5) can stop the search between the two tests. Each test starts afresh: nothing
but the mesh carries over from an earlier test or an earlier loop.

**Worked example.** Vertices `0` to `5` form a hexagon. The triangle `[0,2,4]` is
built first, then a second triangle, the spur, on one hexagon corner and two new
vertices `6` and `7`. The wire edges `(0,1) (1,2) (2,3) (3,4) (4,5) (5,0)` follow
and are the selection. The seed is `(0,1)`, with near root `0` and far root `1`.
The near front claims `5` and `4`, the far front `2` and `3`, and the connecting
edge is `(3,4)`.

[![Both inputs have the selected wire hexagon 0–1–2–3–4–5–0 and the triangle 0–2–4–0. The second face is the spur 3–6–7–3 above and 5–6–7–5 below.](../assets/illustrations/holes-fill-spurs-light.webp)](../assets/illustrations/holes-fill-spurs-light.webp)

*The heavy strokes mark the six selected wires. In both inputs the
only face inside the hexagon is triangle 0–2–4–0. Above, the spur
3–6–7–3 extends to the left, with 6 above 7. Below, the spur
5–6–7–5 extends to the lower right, with 6 below and to the left
of 7. Each spur touches the hexagon at just one vertex.*

<details markdown>
<summary>Text diagram</summary>

```
        2 ------- 1
       /           \        near half-path:  0, 5, 4
      3             0       far half-path:   1, 2, 3
       \           /        (the triangle [0,2,4] and the spur are not drawn)
        4 ------- 5
```

</details>

In the first mesh `5` has one onward edge, so chain continuation (§4.2) processes `4`
before `3`. In the second, the spur's two edges at `5` also count as candidates, so `4`
waits for the next ring and `3` comes first.

| Spur | Processed vertex | Visit order | Last corner with a contained face | Corners after it | Result |
|---|---|---|---|---|---|
| `[3,6,7]` | `4` | 1, 2, 3, 0, 5, 4 | `4` | none | refused |
| | `3` | 0, 5, 4, 1, 2, 3 | `2` | `3`, with the spur | accepted |
| `[5,6,7]` | `3` | 0, 5, 4, 1, 2, 3 | `2` | `3`, no face | refused |
| | `4` | 1, 2, 3, 0, 5, 4 | `4` | none | refused |

The first mesh gets the cap `[0,5,4,3,2,1]` on top of the triangle. The second
gets no cap: the scan examines the spur at `5`, then the triangle again at `4`.

Two variations of the first mesh:

- **A spur with seven corners.** It is larger than the loop and is skipped. With six
  corners it still cancels the refusal.
- **A face that touches two corners.** Replace the spur by the quad `[2,6,3,7]`, which
  touches both `2` and `3`. Built after the triangle, it stands behind the triangle
  at `2`, is first examined at `3`, and the loop is accepted. Built before the
  triangle, it is examined at `2`, skipped at `3`, and the loop is refused.

**After a refusal.** The seed's tag depends on how the search ends (§4.2):

- **It runs out of vertices to process.** The seed is untagged (§4.1), and no later
  search can close a loop through it.
- **It accepts another loop, or stops on its budget.** The seed keeps its tag. A later
  search can test the refused loop again, on the mesh as it is by then.

Holes-fill and edge-net fill have no other way to cap a loop refused from both ends.
Contextual create can still cap it through its loop fill
([`CONTEXTUAL_CREATE.md`](CONTEXTUAL_CREATE.md) §8).

### 4.5 Minimality refinement, seed order and termination

**Refinement.** A cycle found at cost 0 (§4.2) is accepted as it stands. For a
costlier cycle, the operator looks for a cheaper one through each of its sides:

1. Walk the candidate's corners in the §4.6 order and pair each corner with the
   one before it: corner 0 with the last corner, then corner 1 with corner 0, and
   so on.
2. Skip the pair joined by the seed edge. For every other pair, run a new search
   seeded on the edge joining them, with the budget set to the current best cost.
3. If that search finds a cycle, the cycle replaces the candidate and its cost
   becomes the new budget.

The sides walked are always those of the original candidate, not of a
replacement. Once a replacement at cost 0 is found, every later refinement search
stops on its budget before ring 0 and changes nothing. A refinement search that
runs out of net before reaching its budget fails like any other, and its seed is
untagged (§4.1).

**Seed order.** After a cap is built (§4.6), each of its sides that is still
fillable is pushed onto a **seed stack**, walking the cap's corners in order (the
side from corner `i` to corner `i + 1`). The next seed is popped from the top of
the stack; a popped edge that is no longer fillable is discarded. Entries left
from earlier caps stay below. When the stack is empty, the next seed is the first
fillable edge in mesh edge order.

The last side pushed is the cap's closing side, from its last corner back to
corner 0. By §4.6 that side is the seed of the search that produced the cap. So
the first seed after a cap is that cap's own seed, and the following seeds walk
backwards around the cap. Its rim edges stay tagged; re-seeding them either finds
a cell next to the cap or closes no acceptable cycle and is untagged. The loop keeps drawing
seeds until no fillable tagged edge is left.

**Termination.** It does not rest on every cap turning its rim manifold. That holds
for a hole in an existing surface (its rim edges go from one bordering face to
two, so they drop out of the fillable set, §4.1) but **not** for a free wire
loop: capping a wire loop takes each rim edge from zero bordering faces to one,
and a boundary edge with a single face is still fillable under §4.1. What
actually bounds the loop is twofold:

1. **Failed seeds are pruned from the net.** A seed that closes no acceptable
   cycle is removed from the tagged net (§4.1), so it is never available again —
   as a seed, a path edge, or a connecting edge. The net therefore shrinks
   monotonically with every fruitless seed. (Note this is *not* a "seed each
   edge at most once" rule: a successful cap's rim edges stay tagged and may be
   re-queued — see point 2 for what stops them re-capping.)
2. **The overlap test (§4.4) refuses the duplicate back-side cap.** A
   successful cap's rim edges stay tagged and fillable (a freshly-capped wire
   rim still borders only one face), so they *can* be re-queued as seeds. But a
   seed on the now-boundary rim that tries to close the *same* cycle from the
   other side produces a candidate with exactly the just-created cap's vertices.
   §4.4 always refuses such a loop, whatever other faces touch it, and that
   now-failed seed is then pruned by point 1.
   No rim is capped twice even though its edges stay nominally fillable.

Together these guarantee the fill halts and no hole is double-capped, for both
the surface-hole and the free-wire-loop case: every seed attempt either creates
one of finitely many caps or is removed from the net, and the net never grows.
Because point 1 prunes rather than merely flagging, point 2 is doing real work —
without the overlap test a re-queued rim edge could re-cap the back side; a
one-shot-seed guard would mask that bug instead of exposing it.

### 4.6 Building the cap face

The cap is a **single n-gon** over the accepted cycle. Each side is looked up
among the existing edges; the operator never creates an edge. The new face
is tagged "new" so the later passes (§5, §6) find exactly the faces this
operator created.

**Corner order.** Let `c1` and `c2` be the accepted connecting edge's first and
second endpoints. The cap's corners, starting from its first corner, are:

1. the root of `c2`'s front, then along `c2`'s half-path out to `c2`;
2. `c1`, then back along `c1`'s half-path to its root.

```rust
fn cap_corners(connecting: Edge) -> Vec<Vertex> {
    let [c1, c2] = connecting.endpoints();     // first, second
    let mut corners = half_path_from_root(c2);   // root(c2) .. c2
    let mut tail = half_path_from_root(c1);      // root(c1) .. c1
    tail.reverse();                              // c1 .. root(c1)
    corners.extend(tail);
    corners
}
```

The cap therefore runs along the connecting edge from its **second** endpoint to
its **first**. Its closing side, from the last corner back to corner 0, is the
seed edge, run from the root of `c1`'s front to the root of `c2`'s front. Which
root that is depends on which front `c1` lies on, so the connecting edge's
endpoint order fixes the cap's winding, not the seed's. After a §4.5 replacement, the
replacement's own connecting edge and seed apply.

No winding vote against neighbouring faces is taken at build time. Two caps that
share an edge may be built wound inconsistently. §6 settles the final
orientation.

```
   seed (0,1): near root 0, far root 1.
   Connecting edge (3,4): first endpoint c1 = 3 lies on the near front,
   second endpoint c2 = 4 on the far front.

        3 ----- 4          corners: 1, 4, 3, 0
        |       |          (root(c2) = 1 .. c2 = 4, then c1 = 3 .. root(c1) = 0)
        0 ----- 1          sides: 1->4, 4->3 (connecting edge, c2 -> c1),
                                  3->0, 0->1 (seed, root(c1) -> root(c2))
```

---

## 5. Phase 3 — the `sides` perimeter cap (post-fill deletion)

The `sides` parameter is **not** a search-time constraint. The minimal-cycle fill
of §4 runs to completion first, capping *every* discoverable hole regardless of
size. Only afterwards, if `sides != 0`, does the operator walk the new faces and
**delete** any whose corner count exceeds `sides`:

```rust
if sides != 0 {
    for f in new_faces {
        if corner_count(f) > sides {
            kill_face(f);   // leaves the hole open again
        }
    }
}
```

A hole whose boundary has `sides` or fewer vertices is kept; one with more is
filled and then removed, leaving that hole open in the final mesh. `sides == 0`
skips the deletion entirely, so every cap survives.

This "fill-then-delete" shape (a deliberate workaround in BMesh, because the size
limit is not threaded into the search) has two parity-relevant consequences a
faithful implementation must reproduce:

- **The cap of an oversized hole is genuinely created and then killed.** A naive
  implementation that instead *declines to seed* oversized holes can diverge,
  because creating a cap turns its rim edges manifold (§4.1) and re-queues them —
  which can change whether and how an *adjacent* smaller hole is discovered
  before the oversized cap is deleted. The observable contract is: search as if
  unconstrained, then remove oversized caps.
- **The size test is on the cap, not the input.** `sides` bounds the number of
  corners of the *created face*, which equals the discovered minimal-cycle
  length — not the raw count of selected edges.

For the common case (one selected closed rim of `n` edges → one `n`-gon cap), the
cap's corner count is exactly `n`, so `sides = n` keeps it and `sides = n − 1`
removes it — the clean contrast that pins this parameter (§8).

---

## 6. Phase 4 — attribute inheritance and winding coherence

Holes-fill then runs [face-attribute-fill](FACE_ATTRIBUTE_FILL.md) once, with the
surviving caps as its destination faces and both `use_data` and `use_normals` set.
Caps deleted by §5 take no part. Every other face of the mesh is a source from the
start, and each cap becomes a source as soon as it resolves, so a cap can inherit from
an existing face or from another cap.

### 6.1 Custom-data inheritance (`use_data`)

**Face attributes** (material index, smooth flag, face-domain custom-data) come from
one source face per cap and pass from cap to cap. Every cap the flood reaches carries
a record that originated on the surrounding surface.

**Loop attributes** (UVs, vertex colours) are copied corner by corner under
[`FACE_ATTRIBUTE_FILL.md`](FACE_ATTRIBUTE_FILL.md) §4.5. For caps this means:

- **A side has at most one donor.** A cap is built only across edges that border at
  most one face (§4.1), so each of its sides has at most one other face: an existing
  face or another cap. A cap that has not resolved yet donates nothing.
- **The first corner**, where the outgoing side wins, is corner 0 of §4.6.
- **At a vertex inside the hole**, where only caps meet, every corner stays at default.

**Cap order.** All caps that border an existing face are in the first ring, and they
resolve in reverse storage order ([`BMESH.md`](../BMESH.md) §3). When no face has been
deleted from the mesh before the call, that is the reverse of the order in which §4.5
built them. Each resolves through its last side, in §4.6 corner order, that borders an
existing face. That side also picks the face whose face attributes it copies. Caps
that touch only other caps follow in later rings.

The example below caps a pentagonal hole, split by two wire edges, with three
triangles. Vertices `0`–`4` are the rim, and `5`–`9` are the tips of five existing
triangles, one across each rim edge:

[![Three caps fill the pentagon. Wire 0–2 becomes the edge shared by A and B, and wire 0–3 the edge shared by B and C.](../assets/illustrations/holes-fill-pentagon-light.webp)](../assets/illustrations/holes-fill-pentagon-light.webp)

*The caps reuse the selected rim and both wires, shown in heavy
strokes. At vertex 0, follow `S4@0` across 4–0 into C, across
0–3 into B and across 0–2 into A. Across 0–1, S0 supplies A
with face data only. The tints repeat. Use the table to identify
the donors.*

<details markdown>
<summary>Text diagram</summary>

```
   S0 = [1,0,5]   S1 = [2,1,6]   S2 = [3,2,7]   S3 = [4,3,8]   S4 = [0,4,9]
   then wire edges (0,2) and (0,3)

                3
              / | \
         S3 /   |   \ S2         rim edges:   S0 across 0-1, S1 across 1-2,
          /     |     \                       S2 across 2-3, S3 across 3-4,
        4   C   |  B   2                      S4 across 4-0
          \     |   .' /
        S4 \    | .'  /          wire edges:  0-2 between A and B,
             \  |' A / S1                     0-3 between B and C
                0 - 1
                 S0
```

</details>

The faces are built in the order listed, each creating its missing edges closing edge
first, and the wire edges follow with `0` as their first endpoint. All five rim edges
and both wire edges are selected. The fill builds `A = [1,2,0]`, `B = [2,3,0]` and
`C = [3,4,0]`, in that order, so they resolve `C`, `B`, `A`. Write `Sk@v` for the loop
data of face `Sk` at vertex `v`:

| Cap | Face data from | First corner | Second corner | Third corner |
|---|---|---|---|---|
| `C` | `S4` | `3`: `S3@3` | `4`: `S3@4` | `0`: `S4@0` |
| `B` | `S2` | `2`: `S2@2` | `3`: `S2@3` | `0`: `S4@0`, from `C` |
| `A` | `S0` | `1`: `S1@1` | `2`: `S1@2` | `0`: `S4@0`, from `B` |

- **`C` at `4`** lies between `S3` and `S4`. The incoming side `3-4` wins.
- **`A` at `1`** lies between `S0` and `S1`. It is the first corner, so the outgoing
  side `1-2` wins.
- **`B` at `0`** lies between two caps. `C` has resolved and `A` has not, so `C`
  supplies it.
- **`A` at `0`** lies between `B` and `S0`. The incoming side is `2-0`, so `B` supplies
  it, with the value `B` took from `C`. `S0` gives `A` its face data but no corner data.

Holes-fill has no `mat_nr` or `use_smooth` parameter because each cap takes these
values from its surroundings.

### 6.2 Winding coherence (`use_normals`)

Two faces sharing a manifold edge have coherent normals exactly when they
traverse that shared edge in **opposite** directions (the same coherence rule as
[`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §4 and [`EDGELOOP_FILL.md`](EDGELOOP_FILL.md)
§5). For each cap it resolves, the flood compares the direction the cap traverses the
shared edge with the direction its source face does. The source is an existing face or
a cap resolved earlier. If they agree, the cap is **flipped**.

```
   the source face traverses the shared edge  1 -> 0.

   cap traverses 0 -> 1 (opposite)  -> coherent  -> keep
   cap traverses 1 -> 0 (same)      -> incoherent -> flip the cap
```

For a cap that the flood reaches, this coherence pass overrides the §4.6 corner
order: the cap ends up wound to match its source face.

### 6.3 Caps the flood never reaches

A cap with no chain of shared edges leading to an existing face is never visited
by the §6 flood. Every cap of a free wire loop, or of a free net of loops, is such
a cap. Its attributes stay at their defaults. The operator collects these caps,
refreshes each one's normal from its §4.6 corner order, and runs
[recalculate-face-normals](RECALC_FACE_NORMALS.md) over exactly that set.

Recalculate-face-normals splits the caps into components joined by manifold
edges, picks one seed cap per component by the outermost-corner test of
[`RECALC_FACE_NORMALS.md`](RECALC_FACE_NORMALS.md) §5.1, and winds the whole
component to agree with the seed (§5.2 there). For flat free caps, §5.1 step 3
there gives two outcomes:

- **The caps lie in a plane through the origin** with exactly-zero out-of-plane
  coordinates, for example a net drawn in `z = 0`. The seed cap keeps its §4.6
  corner order and every other cap in the component is wound to match it. The free-cap
  winding then follows from §4.5 seed order and §4.2 search order (which cycles
  are found, which connecting edge closes each), §4.6 (each cap's corner order)
  and the §5.1 seed choice.
- **A component of several caps in a plane off the origin.** The component ends
  facing away from the origin side of its plane. The §4.6 corner orders decide
  only which caps get flipped.

A single cap off the origin, or any component whose outward test lands within
rounding of zero, has no rule for its winding; see §5.1 step 3 there.

---

## 7. Edge cases

- **Empty / under-edged input.** Fewer than three fillable edges can close no
  cycle; the search finds nothing and the operator creates nothing. `faces.out`
  is empty.
- **A simple hole in a surface (the canonical case).** One selected closed rim of
  `n` edges, each bordering one existing face, is capped by one `n`-gon, wound
  coherently with the surface (§6.2) and inheriting its attributes (§6.1). This
  is the directly-isomorphism-comparable case (§8).
- **A free wire loop (no surrounding surface).** Capped by one n-gon with no
  surface to inherit from. Attributes stay default. Recalculate-face-normals
  orients the cap (§6.3).
- **`sides` smaller than a hole's perimeter.** The hole is filled, then its cap
  is deleted (§5), leaving it open. With `sides = 0` the same hole stays filled.
  This is the parameter contrast pair (§8).
- **Multiple holes in one call.** Each discoverable hole is capped independently
  in the single invocation; the output is one cap per surviving hole. The fill
  loop (§4.5) re-queues rim edges so adjacent holes are found in turn.
- **A selection that is exactly an existing face's own boundary.** Selecting all
  edges of an existing face (each bordering that one face, none wire) is refused:
  the §4.3 gate keeps both fronts confined to that single face, so neither flag
  rises. If the face touches each of its vertices once, the §4.4 test would refuse
  the loop too, because it has exactly the face's vertices.
- **A loop that contains a smaller face.** The §4.4 test refuses it unless the last face
  it examines is not contained in the loop. In that case the loop is capped over the
  smaller face. §4.4 has a worked example of each result.
- **A selection that includes interior edges of an existing face.** The
  spans-distinct-faces gate (§4.3) refuses to close a cycle that lies within a
  single existing face, and the overlap test (§4.4) refuses a cap with exactly the
  vertices of an existing face that touches each of them once. Neither compares
  positions, so a cap can still cover part of a face that it does not contain. For the
  half-path gate's harder case — a stray net whose *only* wire or distinct-face edge
  is the meeting edge, e.g. an isolated quad plus a wire diagonal selected as two
  perimeter edges and the diagonal — the refusal
  depends on **the gate together with BMesh's seed order and failed-seed
  net-removal**, not on the gate alone: seeding a perimeter edge first (as BMesh
  does) leaves the wire as the bare connecting edge, so both flags stay low and
  the gate refuses, and the failed seed is then pruned from the net so no later
  seeding can reconstruct the triangle across the now-removed connecting edge.
  (A whole-cycle reading of the gate would wrongly cap it under *any* seeding;
  see §4.3.)
- **A hole that cannot be closed (open chain in the net).** If no two fronts ever
  meet across the tagged edges (the selection has no closable cycle), no cap is
  created for that component; the operator fills what it can and leaves the rest.
- **Non-planar hole boundary.** Holes-fill has no projection plane and does not
  require planarity: it caps any closed boundary cycle with one n-gon regardless
  of how non-planar the rim is. `NORMALS_CALC` computes a representative normal.

---

## 8. Equivalence and testing

Holes-fill is **directly isomorphism-comparable** against BMesh: each hole yields
exactly one n-gon over a fixed vertex/edge set (no interior diagonals, §1.1), and
every cap's winding is fixed, by the §6.2 coherence pass for a surface hole and by
§6.3 for a free loop. The contract is captured by ordinary canonical-form
equivalence ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)), compared
**winding-sensitively**.

- The **vertex and edge sets are exactly comparable.** The operator creates
  neither for a simple hole, so the output verts/edges are precisely the input's.
- The **face set is exactly comparable** by incidence: one n-gon per surviving
  hole, its corners exactly the hole's boundary vertices.
- **Winding is comparable winding-sensitively** in both cases: §6.2 fixes it for
  a surface hole, §6.3 for a free loop, except where the §6.3 outward test lands
  within rounding of zero without being exactly zero.
- **Inherited attributes** (material, smooth, UVs) are comparable only by a
  canonical form that captures the relevant attribute kind — a topology-only
  canonical form is blind to them. Pin a material / smooth inheritance case by
  reading the cap's slot back explicitly, or by extending the canonical form to
  capture the attribute (see "Canonical-form coverage" in the harness notes).

Strong cases to cover (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed):

- **Simple surface hole → single n-gon (winding-sensitive).** Cap the open rim of
  a surface (e.g. a face grid with one cell omitted) and assert one cap of the
  right arity, coherent winding, the verts/edges preserved. The strict canonical
  case.
- **`sides` contrast pair.** On a hole whose boundary has `n` vertices: with
  `sides = n` (or `0`) the cap survives; with `sides = n − 1` the cap is removed
  and the hole stays open. The contrast pin is what makes the `sides` row
  meaningful — without it a regression that ignores `sides` still passes the
  "fills" half.
- **Free wire loop → single n-gon.** Cap a free convex ring lying in a plane
  through the origin; assert one n-gon, winding-sensitive isomorphism (§6.3).
- **Attribute inheritance.** Cap a hole in a surface whose surrounding faces carry
  a non-default material / smooth flag / UV layer; assert the cap inherited it
  (§6.1) — read back the cap's slot explicitly if the canonical form is
  topology-only.
- **Several caps in one hole.** Give every surround corner a distinct value; §6.1 has
  a worked input.
- **Multiple holes in one call.** A surface with two separate holes; assert two
  caps, one per hole, in a single invocation.
- **A loop that contains a face.** The accepted and refused meshes of §4.4, which
  differ in the spur's corner, its size, or the order two faces are built in.
- **Under-edged / unclosable input (rejection).** A sub-3-edge set or an open
  chain; assert nothing is created.

### Self-test scaffold status

The `bms_holes_fill` FFI shim (and its capturing `bms_holes_fill_out` variant,
which surfaces `faces.out`) now exists in `bmesh-sys`, driving the `holes_fill`
BMOP via its slot-form (`holes_fill edges=%eb sides=%i`). A runnable A/B
self-test scaffold has landed against it (`tests/op_holes_fill.rs`), covering the
simple surface-hole winding-sensitive cap, the `sides` keep/delete contrast pair,
the free-wire-loop cap (§6.3), and the `faces.out` slot
as a position-keyed face multiset. Each test runs the BMesh-side operator twice —
once as the oracle, once inside a marked stand-in block — and asserts the two
canonical forms match; the stand-in block is the future replacement target for
the loopmesh path. The attribute-inheritance (§6.1) row now has its own scaffold
too (`holes_fill_surface_hole_cap_inherits_material_smooth_uv`): a hole capped on
a surface whose ring faces uniformly carry a non-default material slot, the
smooth flag, and a constant per-corner UV, pinned both by an **explicit slot
read-back** (the cap must carry the inherited material, smooth flag, and corner
UVs) and by a **layer-aware canonical equality** that captures the material
(bridged via the `mat_nr` face-header field) and the loop UV layer. The bare
topology + position canonical form is blind to inherited material / UV / smooth,
and even the layer-aware form has no bridge for the per-face smooth bit — so
smooth inheritance is pinned only by the explicit read-back. The
**multiple-holes** case now has its own pair of runnable scaffolds
(`holes_fill_two_separate_holes_cap_each_independently` and
`holes_fill_faces_out_two_separate_holes_is_two_quads`): a single invocation over
two vertex-disjoint square holes (a 5x3 face grid with two non-adjacent centre
cells omitted) caps each independently, asserting two coherently-wound quad caps
(winding-sensitive) and a `faces.out` slot of exactly two faces. Because the two
rims share no vertex or edge, the fill treats them as wholly separate cycles —
no shared seed/connecting edge, so the §4.3 spans-distinct-faces gate is never
the deciding factor. The malformed-input rejection row now has its own
cross-backend A/B arms (`tests/op_holes_fill.rs`): a **sub-3-edge set**
(`holes_fill_sub_three_edge_set_creates_nothing`), an **open chain**
(`holes_fill_open_chain_creates_nothing`), and a **face's own boundary**
(`holes_fill_face_boundary_only_refused`, the clean §4.3-decider — both backends
refuse) all pass cross-backend. The fourth sub-case, a **stray interior-edge
net inside a face** (`holes_fill_interior_wire_net_in_face_refused`, on
`Fixture::quad_with_interior_wire_diagonal`), is also a cross-backend arm and is not
ignored: both backends refuse the interior triangle, because the only wire edge is the
connecting edge and neither half-path raises its flag (§4.3).
