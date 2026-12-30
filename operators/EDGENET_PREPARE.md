# Edge-Net Prepare

This document describes the **edge-net prepare** operation: the small
pre-processor that takes a raw edge net which is *almost* closed — one or two
**open chains** with dangling free endpoints — and adds the one or two
**connecting edges** that close it into a fillable loop. It is the step a caller
runs *before* [edge-net fill](EDGENET_FILL.md) when the selection does not yet
form a closed cycle: prepare manufactures the missing connecting edge(s), then
fill caps the now-closed loop with a face.

```
   Two open wire chains with free ends — an upper arc a..b and a lower arc
   c..d — before prepare:

      a o---o---o b
      c o---o---o d

   After edgenet_prepare, two connecting edges close the pair into one loop:

      a o---o---o b
        |       |     <- new edges a-c (left) and b-d (right)
      c o---o---o d

   The loop a..b..d..c..a is now closed and edgenet_fill can cap it.
```

The single most important accuracy point — and the one a reader coming from the
operator's informal "resolve T-junctions" description must internalise — is that
**prepare does *not* split T-junctions or repair branch vertices**. Its input
contract is a net in which every vertex touches **at most two** selected edges
(a disjoint union of simple open chains and simple closed loops). If any vertex
in the selection touches **three or more** selected edges (a T-junction, an
X-crossing, any branch), prepare **rejects the whole input and creates nothing**
(§3). What it actually does is far narrower than the name suggests: it **bridges
the free endpoints of open chains** with new edges. See §2 for the precise scope.

This chapter is the input-side companion to [`EDGENET_FILL.md`](EDGENET_FILL.md):
prepare's output (a closed loop) is fill's input. The two compose into a
pipeline — *prepare then fill* — but they are wholly **separate operators** with
disjoint effects (prepare adds edges and no faces; fill adds faces and no edges).
Fill never invokes prepare ([`EDGENET_FILL.md`](EDGENET_FILL.md) §1.2), and
prepare never caps anything. This guide documents only prepare.

---

## 1. Parameters

Edge-net prepare has the smallest slot surface in the fill family — one input
buffer, one output buffer, and **no knobs**:

| Parameter | Type | Meaning |
|---|---|---|
| `edges` | edge set | The raw edge net to close. The operator tags exactly these edges as its working net and considers only them: their incidence at each vertex, their chain structure, and the free endpoints it must bridge. Edges outside the set are pure context (they are not counted in the per-vertex degree, §3, and are never bridged). |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `edges.out` | edge set | The **whole prepared net** — every input edge that survived validation *plus* any new connecting edge(s), as a deduplicated set (§6.1). So a single open chain reports its chain edges plus one bridge; a pair reports both chains' edges plus two bridges; an already-closed loop or a lone single edge reports just its (unchanged) input edges; only a **branch-rejected** input (§3) reports an empty slot. See §6.1 for the no-duplicate subtlety: a connecting edge that coincides with a pre-existing edge is reported here without a new edge being created. |

There is **no material, smooth, normal, or `sides` slot** — prepare creates only
*edges*, which carry no such per-element data, and it computes no normals. Its
type flag is the inert one: it triggers **neither** a normals recompute **nor** a
selection flush (contrast [`EDGENET_FILL.md`](EDGENET_FILL.md) §1, which carries
`NORMALS_CALC | SELECT_FLUSH` because it makes faces). Prepare's only persistent
effect on the mesh is the new edge(s); everything else it touches is transient
operator-internal tagging.

---

## 2. The structural picture — what prepare actually mutates

Prepare is **purely additive, and only ever of edges**:

- **No vertex is created or moved.** Every endpoint it bridges is an existing
  free end of an input chain; the new edge simply joins two existing vertices.
- **No face is created.** Closing the loop is prepare's job; *filling* it is
  [edge-net fill](EDGENET_FILL.md)'s. Prepare leaves the loop open-faced.
- **At most two edges are created**, and only between the **free endpoints of
  open chains**:
  - a **single open chain** (one connected path of selected edges with two
    dangling ends) gets **one** new edge joining its two ends, closing it into a
    loop;
  - **two open chains** get **two** new edges that pair up their four free ends,
    joining the two chains into a single closed loop;
  - anything else — a branch in the net, a chain that is already a closed loop, a
    lone single edge, or a third-and-beyond chain — yields **no** new edge for
    that part (§4, §5).
- **Nothing is deleted**, and no existing edge is duplicated (the new edge is
  made with a no-duplicate guarantee, §6.1).

So the operator's entire observable footprint is "zero, one, or two new edges
between named existing vertices." The vertex set, the face set, all positions,
and all attributes are untouched. This makes prepare the structural inverse-in-
spirit of nothing in particular — it is simply a tiny edge-adding closer, not a
surgery on the existing net.

The radial-cycle consequence is minimal: each new edge starts as a **wire** edge
(it borders no face), exactly the state edge-net fill wants as input. A free open
chain's dangling endpoint had one incident selected edge before prepare; after
prepare it has two, so the closed loop is a clean cycle in which every vertex
touches exactly two edges — precisely the shape fill's minimal-cycle search
([`HOLES_FILL.md`](HOLES_FILL.md) §4) closes into a single cap.

---

## 3. Phase 1 — tag and validate the net

The operator first tags every input edge as its working net, then runs a single
**validation pass** over the tagged edges. For each tagged edge, at each of its
two endpoints, it counts how many **tagged** edges touch that vertex. If any
vertex's tagged count exceeds two — i.e. some vertex is incident to **three or
more** edges of the net — the net has a branch the operator cannot handle as a
simple chain, and it **bails out immediately, creating nothing**.

```rust
// conceptual; the count at a vertex includes the edge under inspection
fn net_is_simple(net: &[EdgeKey]) -> bool {
    for e in net {
        for v in [e.v1(), e.v2()] {
            if tagged_edges_around(v).count() > 2 {
                return false;   // a branch vertex -> reject the whole input
            }
        }
    }
    true
}
```

This is the crux of prepare's true scope. A simple open chain has interior
vertices of tagged-degree 2 and two endpoints of tagged-degree 1; a simple closed
loop has every vertex at tagged-degree 2. Both pass. A **T-junction** (a vertex
where three selected edges meet) or any higher branch has a tagged-degree-3+
vertex and **fails** — the operator does not split the junction, does not pick a
sub-path to keep, does not bridge anything: it returns having changed nothing.
The "prepare resolves T-junctions" shorthand is therefore misleading; the precise
contract is **"prepare requires an already-branchless net and rejects anything
else."**

The validation is all-or-nothing over the *entire* selection: a single branch
vertex anywhere voids the whole operation, even if other parts of the net are
clean open chains that could have been closed. A faithful implementation must
reproduce this global rejection, not a per-component one.

---

## 4. Phase 2 — trace up to two open chains

If the net validates, the operator walks it into **chains**. It repeatedly seeds
a new chain at the first unvisited input edge, in `edges` slot order, that has a
**free endpoint** — a vertex of tagged-degree exactly one — and then walks outward from that seed, hopping from
each edge to its next unvisited tagged neighbour around either shared vertex,
until the walk runs out of unvisited tagged neighbours (it has reached the chain's
other free end). Each visited edge is recorded into the current chain's ordered
edge list and marked visited so it is never re-walked.

```
   seed at a degree-1 end, walk to the other degree-1 end:

      (deg 1)                              (deg 1)
        a o---e0---o---e1---o---e2---o b
        ^                              ^
        seed here, walk e0 -> e1 -> e2, collecting [e0, e1, e2]
        with free ends a and b
```

Only edges with a **degree-1 endpoint** are ever seeded, so the seed is always a
genuine *end* edge of an open chain, and the walk traces the whole chain from one
free end to the other. The ordered edge list it builds remembers which end is
first and which is last, which §5 needs to extract the two endpoints.

The operator collects **at most two** chains: the first traced chain is the
primary, the second is the secondary, and **a third chain stops the loop** — once
two chains exist, no further seeding happens. A net of three or more disjoint open
chains therefore has only its first two closed; the rest are left open (§7). This
"two chains maximum" is a hard structural limit of the operator, not a tunable.

A purely **closed** loop in the net (every vertex tagged-degree 2, no degree-1
end) is **never seeded** — there is no free endpoint to start from — so a closed
component is silently skipped and contributes no chain. This is the intended
behaviour: a closed loop is already fillable and needs no connecting edge.

### 4.1 The already-closed guard

After tracing, the operator guards against a traced chain that turned out to form
a closed loop (its first and last edges already share a vertex, for a chain of
more than two edges). Such a chain needs no connecting edge:

- if the **primary** chain is already closed, it is discarded and the secondary
  chain (if any) is promoted to primary;
- if, after that, the (now) **secondary** chain is also already closed, it too is
  dropped;
- if **both** chains are already closed, the operator returns having added
  nothing.

In the normal flow this guard rarely fires (a closed component is not seeded in
the first place, §4), so it is best understood as a defensive drop of any chain
that does not actually need bridging. A faithful implementation should include it
so that the no-op cases agree with the oracle, but should not expect it to be the
deciding factor on ordinary open-chain input.

---

## 5. Phase 3 — extract endpoints and bridge

For each surviving chain, the operator identifies its **two free endpoints** —
the dangling vertex at the start and the dangling vertex at the end of the ordered
edge list. For a one-edge chain these are that edge's first and second
endpoints, in that order; for a longer chain, the start endpoint is the vertex of the first edge **not** shared
with the second edge, and the end endpoint is the vertex of the last edge **not**
shared with the second-to-last edge.

**Bridge direction.** Each connecting edge is created with a definite first and
second endpoint ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.1),
and that order is observable: a later fill winds its cap by the connecting edge's
endpoint order ([`HOLES_FILL.md`](HOLES_FILL.md) §4.6). With **start** and
**end** as just defined (the start is the free end of the chain's seed edge):

- one chain (§5.1): the bridge runs from the chain's start to its end;
- two chains (§5.2): both bridges run from a chain-one endpoint to its paired
  chain-two endpoint. The bridge from chain one's start is created first, the
  bridge from chain one's end second.

A bridge reused under §5.3 keeps the endpoint order it already had.

### 5.1 One chain — one connecting edge

A single surviving chain of **more than one edge** is closed by **one** new edge
joining its two free endpoints, turning the path into a loop. A chain of exactly
**one edge** is left alone: its two endpoints are the ends of an existing edge, so
"joining" them would merely duplicate that edge — prepare adds nothing (§7).

[![The upper square is open on the left. In the lower square, a heavy wire joins a at bottom left to b at top left.](../assets/illustrations/edgenet-prepare-square-light.webp)](../assets/illustrations/edgenet-prepare-square-light.webp)

*The chain from a to b follows three sides of a square. Prepare adds
one straight wire a–b and keeps all four vertices. The square has
no face. The text sketch bends the new edge to clear the chain.
Only the dots mark vertices.*

<details markdown>
<summary>Text diagram</summary>

```
   open chain a..b  ->  add edge (a,b)  ->  closed loop

      a o---o---o---o b        a o---o---o---o b
                                 \___________/   <- new connecting edge a-b
```

</details>

### 5.2 Two chains — two connecting edges, bowtie-avoided

Two surviving chains are joined into a single closed loop by **two** new edges.
Let chain one run from its start `a` to its end `b`, and chain two from its start
`c` to its end `d`. There are two ways to pair the ends: `{a–c, b–d}`, start to
start, or `{a–d, b–c}`, start to end. Prepare compares the quads the two pairings
close, and splits both along the diagonal that leaves `a`:

- `{a–c, b–d}` closes the quad `a, b, d, c`, split along `a–d` into the triangles
  `a, b, d` and `a, d, c`.
- `{a–d, b–c}` closes the quad `a, b, c, d`, split along `a–c` into the triangles
  `a, b, c` and `a, c, d`.

For each quad, take the dot product of its two triangles' unit normals. It is
`+1` when the quad is flat and both triangles turn the same way, and lower when
the quad folds or crosses itself in a **bowtie**. The pairing with the larger dot
product wins. A tie keeps `{a–c, b–d}`.

[![Clean ring joins a–c and b–d on the left and right. Bowtie joins a–d and b–c across the diagonals.](../assets/illustrations/edgenet-prepare-pairings-light.webp)](../assets/illustrations/edgenet-prepare-pairings-light.webp)

*The thin horizontal wires a–b and c–d are the two input chains
omitted from the text sketch. The heavy wires show the two possible
pairs of connecting edges. At X the bowtie’s wires cross without
a vertex. For these four corners, Prepare chooses the clean ring.*

<details markdown>
<summary>Text diagram</summary>

```
   ends a,b (chain 1) and c,d (chain 2). Two ways to close, each adding
   exactly two edges:

   (1) clean ring — join left-to-left and right-to-right, {a-c, b-d}:

          a o     o b
            |     |
            |     |
          c o     o d

   (2) bowtie — join the diagonals, {a-d, b-c}, crossing at X:

          a o     o b
             \   /
              \ /
               X
              / \
             /   \
          c o     o d

   each pairing adds exactly two edges; prepare keeps the clean ring (the
   pairing whose two triangles have the larger normal dot) and discards the
   bowtie.
```

</details>

Having chosen the pairing, the operator creates the two connecting edges between
the matched endpoints. Because both diagonals leave `a`, the pairing can depend on
which chain is chain one and which end it starts from, and on a tie also on where
chain two starts. The order of the `edges` slot decides which chain is chain one
and where a chain of two or more edges starts (§4); a one-edge chain starts at
its edge's first endpoint. None of this can change the pairing when the four ends
are the corners of a flat convex quad with each chain's two ends next to each
other, as in the diagram.

### 5.3 The no-duplicate guarantee

Every connecting edge is created with a **no-duplicate** guarantee: if the two
endpoints to be joined already have an edge between them, no second edge is made —
the existing edge is reused. This matters for two reasons. First, the mesh never
gains a parallel duplicate edge. Second, that pre-existing edge is still reported
in `edges.out` (§6.1), so the output slot can name an edge that prepare did not
actually create. A faithful implementation must honour the no-duplicate rule both
ways: do not add a parallel edge, and do surface the reused edge in the output.

---

## 6. Output and what is observable

### 6.1 The `edges.out` slot

`edges.out` reports the **whole prepared net**, not just the connecting edges: it
carries every input edge that survived validation **plus** any new connecting
edge(s), as a deduplicated edge set. Concretely:

- a single open chain → the chain's edges plus the one bridge (§5.1);
- a pair of open chains → both chains' edges plus the two bridges (§5.2);
- an already-closed loop or a lone single edge → just its input edges, no bridge
  added (§4, §5.1) — the slot is **not** empty here;
- a **branch-rejected** input (§3) → an **empty** slot: validation bails before
  the slot is filled, so nothing (not even the inputs) is reported.

This "report the whole net" behaviour is convenient for the *prepare then fill*
pipeline (§7): the slot hands a caller the complete closed net to pass straight to
[edge-net fill](EDGENET_FILL.md). The one **no-duplicate** wrinkle (§5.3): when a
connecting edge coincides with a pre-existing edge, that **existing** edge is
placed in `edges.out` even though no new edge was made. A faithful implementation
must therefore (a) report the input edges alongside the bridges, and (b) surface a
*reused* edge in the slot — the slot's contents are "the edges of the resulting
net," not strictly "edges this call created." The reused-edge distinction is
observable *only* through the slot, not through the mesh's edge set (which gains
nothing in the duplicate case).

### 6.2 Gate-visible vs gate-blind

Unlike a purely-internal reshuffle that leaves the canonical mesh identical (the
gate-blind situation a recent `flip_quad_tessellation`-style operator hit, where
the only observable was an explicitly read-back internal choice), **edge-net
prepare is genuinely gate-visible on the edge-set axis.** Its whole effect is to
*add edges to the mesh*, and any canonical form that captures edges by their
endpoint-vertex pair (the standard topology canonical form, see
[`MESH_COMPARISON.md`](../MESH_COMPARISON.md)) observes the new connecting edge(s)
directly:

- **The core effect needs no special read-back.** After prepare, the mesh has one
  or two more edges than before, between specific existing vertices; the canonical
  edge set reflects exactly that. An A/B comparison of the *whole mesh* after
  prepare pins the operator's behaviour on the topology axis with no capturing FFI
  required — the new edges are simply present.
- **No face, so no winding axis on prepare's own output.** The canonical form
  compares edges as unordered vertex pairs, so the two-chain pairing (§5.2) is
  observable as *which vertex pairs* gained an edge. That pairing follows
  from the four end positions and the chains' order and starts (§5.2), and is
  compared **value-sensitively** (the exact endpoint pairs must match). The
  bridges' endpoint order (§5) is not visible to that comparison, but it fixes the
  winding of a cap a later fill builds across the bridge, so a prepare-then-fill
  comparison observes it.
- **No-op cases are gate-visible too.** A rejected branch net (§3), a lone single
  edge (§7), an already-closed loop (§4), or a third chain (§7) all leave the edge
  set unchanged — which the canonical form sees as "identical mesh," i.e. a
  no-op, exactly matching the oracle.
- **Only the no-duplicate slot wrinkle (§6.1) is gate-blind.** Whether a reused
  pre-existing edge appears in `edges.out` is *not* visible in the mesh edge set
  (no edge was added), so pinning that specific sub-behaviour requires the
  capturing `edges.out` variant of the FFI and an explicit slot comparison. The
  *mesh* is a no-op there; only the *slot* differs.

The practical upshot for testing (§8): the operator's primary contract is pinned
by a plain whole-mesh canonical comparison after prepare; only the `edges.out`
no-duplicate nuance needs the capturing slot form.

---

## 7. Edge cases

- **A single open chain (more than one edge).** Closed by one connecting edge
  between its two free ends (§5.1). The minimal gate-visible case: the edge set
  gains exactly one edge.
- **A lone single edge.** Left untouched — joining its two ends would duplicate
  the edge, so nothing is created (§5.1). A gate-visible no-op.
- **Two open chains.** Joined into one loop by two connecting edges, the endpoint
  pairing chosen to avoid a bowtie (§5.2). The edge set gains exactly two edges,
  between the determinate matched pairs.
- **Two chains positioned so the naive pairing would cross.** The bowtie-avoidance
  test (§5.2) selects the clean-ring pairing; an A/B test must pin the *specific*
  endpoint pairs, not just the count, to exercise the heuristic.
- **A branch / T-junction (a vertex with three or more selected edges).** The
  whole input is **rejected** — prepare does **not** split the junction and
  creates nothing (§3). A gate-visible no-op over the whole mesh.
- **An already-closed loop in the net.** Never seeded (no free endpoint), so it is
  skipped and contributes no connecting edge (§4); if a traced chain turns out
  closed it is dropped by the §4.1 guard. No-op.
- **Three or more disjoint open chains.** Only the first two are traced and
  bridged; any further chain is left open (§4). The operator's hard two-chain
  limit.
- **A bridge that coincides with an existing edge.** No duplicate edge is created
  (§5.3); the existing edge is reused and reported in `edges.out`. The mesh edge
  set is unchanged for that bridge — a slot-only (gate-blind) effect (§6.2).
- **Composition with edge-net fill.** Running prepare then
  [edge-net fill](EDGENET_FILL.md) on the same selection (plus the new edges)
  closes an open chain into a loop and then caps it — the intended pipeline.
  Prepare alone adds no face; fill alone would leave an unbridged open chain
  uncapped ([`EDGENET_FILL.md`](EDGENET_FILL.md) §7).

---

## 8. Equivalence and testing

Edge-net prepare is **directly isomorphism-comparable** against BMesh on the
edge-set axis, and more cleanly than the face-making fills: it creates no faces,
so there is no winding or normal to reconcile, and the canonical form compares
edges as unordered pairs, so the comparison is a plain set comparison of "which
vertex pairs gained an edge." The bridges' endpoint order (§5) shows up only
downstream, in the winding of a prepare-then-fill cap.

- The **vertex set and face set are exactly comparable** — prepare changes
  neither, so they are identical before and after on both backends.
- The **edge set is exactly comparable**, value-sensitively: after prepare both
  backends must have added an edge between the *same* unordered vertex pair(s).
  This is captured by an ordinary topology canonical form
  ([`MESH_COMPARISON.md`](../MESH_COMPARISON.md)) over the whole mesh — no
  capturing FFI is needed for the core contract (§6.2).
- The **`edges.out` no-duplicate wrinkle** (§6.1) is the one axis a whole-mesh
  canonical form cannot see; pinning it requires the capturing slot form and an
  explicit comparison of the reported edge list.
- **No-op inputs** (branch rejection, lone edge, already-closed loop, third
  chain) are comparable as "identical mesh." Their `edges.out` slots also agree,
  but are only *empty* for a branch-rejected input (§6.1); a lone edge or
  already-closed loop reports its unchanged input edges, not an empty slot.

Strong cases to cover (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed — a single open
wire chain, a pair of facing open chains, a branched/T-junction net, and a
crossing-pairing pair):

- **Single open chain → one connecting edge (whole-mesh canonical).** A single
  open wire chain; assert the mesh gains exactly one edge, between the chain's two
  free ends, and nothing else changes. The minimal gate-visible pin.
- **Two open chains → two connecting edges, clean pairing.** A pair of facing open
  chains; assert two new edges between the determinate matched endpoint pairs (not
  the crossing pairs), the rest of the mesh unchanged. Pins the §5.2 pairing.
- **Bowtie-avoidance contrast.** Two chains positioned so the naive pairing would
  cross; assert the *specific* clean-ring endpoint pairs match the oracle. Without
  this, a regression that always pairs ends "in order" still passes the count
  half. The contrast that makes the §5.2 heuristic meaningful.
- **Branch / T-junction rejection (no-op).** A net with a degree-3 vertex; assert
  nothing is created and `edges.out` is empty (§3). Gate-visible no-op.
- **Lone single edge / already-closed loop (no-op).** Assert nothing is created
  (§5.1, §4).
- **`edges.out` no-duplicate slot.** A configuration whose bridge coincides with
  an existing edge; assert the mesh edge set is unchanged but `edges.out` names
  the reused edge — alongside the input chain edges the slot always reports
  (§6.1) — the one axis needing the capturing slot form.
- **Pipeline: prepare then fill.** Prepare an open chain, then
  [edge-net fill](EDGENET_FILL.md) the closed result; assert the loop is now
  capped by one n-gon — the intended composition (§7).

### Self-test scaffold status

**Landed.** The runnable A/B self-test scaffolds live in
`bmesh-compat-tests/tests/op_edgenet_prepare.rs`, driving the
`bms_edgenet_prepare` / `bms_edgenet_prepare_out` shims. Each test runs the BMesh
operator twice — once as the oracle, once inside a `STUB` block standing in for
the future `LoopMesh::edgenet_prepare` — and asserts the two canonical forms
match: a whole-mesh `CanonicalMesh` for the core edge-set effect (§6.2), plus the
captured `edges.out` slot for the no-duplicate wrinkle (§6.1). Nine scaffolds
cover the single-chain bridge, the facing pair, the bowtie-avoidance pairing on a
crossing-prone pair, branch rejection, the already-closed-loop and lone-edge
no-ops, the two-chain limit, the `edges.out` no-duplicate wrinkle, and the
prepare-then-fill pipeline. When the loopmesh side lands, each `STUB` block is
swapped for the commented-in `LoopMesh::edgenet_prepare` call alongside it.
