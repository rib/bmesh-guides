# Unsubdivide

This document describes the **unsubdivide** operator: BMesh's
pattern-based geometry reducer that, on a regular quad grid, coarsens the
mesh toward a result like a partial *undo* of a uniform single-cut
subdivide. Hand it a set of vertices and a count of `iterations`, and
each step dissolves an **every-other** (independent-set) subset of the
tagged verts, welding the faces around each removed vert together. One
step removes only one checkerboard class of the eligible verts (§2), so
it does **not** reach the coarse grid in a single pass; running it `n`
times steps a finely-subdivided grid through up to `n` levels of
coarsening until it converges (§5.3).

It is *related to* — but not an exact inverse of — the four-edges-cut
quad pattern of [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §5.4: where
subdivide inserts a midpoint on every grid edge and an inner vert at
every cell centre, unsubdivide finds *removable* verts again by a local
shape test (§3), two-colours them, and dissolves one colour class,
welding the faces around each removed vert. It cannot remove **both** the
edge-midpoint verts and the cell-centre verts in one step, because those
are adjacent and the dissolved set must stay an independent set (§2,
§4.3) — so a single step is a checkerboard half-coarsening, not a clean
de-subdivision. The operator keeps **no memory** of a prior subdivide; it
re-discovers removable verts purely from the current topology, so it
works on any grid-like region whether or not subdivide actually built it.
This is why it is a *decimator* (a geometry reducer) rather than a true
undo: on an irregular or partially-selected region it does the best
regular coarsening the topology admits and leaves the rest untouched.

The reduction is **not** an edge- or face-driven re-split; it is a
**vertex dissolve** driven by a two-colour flood-fill that picks every
other vertex. The actual per-vertex surgery is a fan-merge — but it is
**not** the set-input *dissolve-verts* BMOP path. It is the
**single-vertex dissolve helper** `BM_vert_dissolve` (which routes a
manifold-interior or boundary fan through `BM_disk_dissolve`), applied
once per chosen vertex (§5.1). The helper finishes one vertex before the next
one is tested, and it has its own donor rule (see below).
So unsubdivide is a *composition*
of a parity-selection pass (which verts to remove) over the
**single-vert** dissolve helper (how to remove each one).

> **The surgery is the single-vert helper, not the dissolve-verts
> BMOP.** Both remove a vert and weld the fan around it, and both collapse
> under the contract of [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6, which
> kills a face pushed below 3 sides and a shortened face that duplicates
> another. They differ in schedule. The set-input operator runs each phase over
> all its verts before the next phase ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)
> §6). The helper finishes one vert, collapse included, so unsubdivide can test
> the next one against the mesh that results (§5.1).
>
> They also differ on a cross whose outline, after the cuts of §5.1, is already a
> face of the mesh. The set-input joins adopt that face and leave one, while the
> helper leaves both. On the other two fans that unsubdivide dissolves, both
> paths leave one face ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §8).
>
> An implementation that omits the duplicate-face kill leaves extra faces where
> the oracle reaches a single clean one. The `triangulated_fan(4)` → 3/3/1 and
> `mixed_ngon_patch` iterations-2 → 4/4/1 pins (§7.1, §7.2) expose this.
>
> The two paths also disagree on **which source face's per-face
> customdata the merged face inherits**, because they schedule their
> fan-joins differently: the helper reserves two spokes, merges the fan
> into two halves, and joins those last, so its donor is the
> *last-completed half* ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7);
> the set-input BMOP joins across the spokes in disk order, and each join
> takes its donor from the spoke's radial entry (§6.3). Unsubdivide inherits the
> **helper's** rule. An implementation that composes unsubdivide on the
> BMOP fan-merge therefore diverges on per-face attributes even where it
> matches on topology — and because unsubdivide's later steps *collapse
> through* the merged face, a wrong donor also mis-reports the weld
> survivor downstream. Test unsubdivide's attribute flow on a fan of
> valence 5 or more: valence-4 fans are too small to separate several
> candidate schedules (§6.7).

For the per-vertex fan-merge this operator leans on, see the single-vert
dissolve helper `BM_vert_dissolve` / `BM_disk_dissolve` and the
edge-collapse-with-reaping primitive `BM_vert_collapse_faces`
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8;
[`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6 for the reaping contract the
final collapse relies on), plus the face-split `BM_face_split` used by the
n-gon pre-pass. The dissolve *family*'s shared fan-walk concept
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §2 / §6) is still the right
mental model for *which* faces fuse; the schedule, the donor and the
treatment of a double differ. For the disk-cycle walk that classifies the
topology around a vertex, see
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4 / §6.

This guide develops the **foundational core**: a single `iterations`
step over a regular quad grid, with the every-other selection and the
four-spoke / boundary-spoke fan dissolves. The **irregular / non-grid**
behaviour — what the operator produces on triangulated fans, mixed n-gon
regions, and (surveyed) non-manifold neighbourhoods — is catalogued to
implementable depth, with oracle-measured counts, in §7. The remaining
deferred sub-features (multi-step `iterations` convergence detail on
irregular regions, partial-selection border corner cases, sculpt/
editor-specific behaviour) are surveyed in §7b and tracked as separate
parity rows.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | vertex set | (required) | The verts eligible to be dissolved. Only a tagged vert can be removed; an untagged vert is always kept, and is also never used as a flood-fill seed. Selecting the **whole mesh** asks for a uniform coarsening; selecting a sub-region restricts the coarsening to that region (§6). |
| `iterations` | int | `1` | How many coarsening steps to apply. Each step removes one independent (checkerboard) class of the still-eligible verts (§4) — never all the detail verts at once. Clamped to at least `1`. Successive steps coarsen further, until a step finds nothing left to dissolve and the operator stops early (§5.3). |

The operator emits **no output buffer**: it mutates the mesh in place and
relies on the operator framework's selection-flush to refresh the
selection after the dissolves. (It is flagged for normal recomputation
and selection validation, but produces no `geom.out`-style slot of its
own.) Downstream consumers read the resulting mesh directly.

For the **core** this guide develops, the relevant parameters are
`verts` (typically the whole mesh, or a contiguous grid region) and
`iterations` held at `1`.

---

## 2. The structural picture

Unsubdivide's headline case is a regular quad grid. Take a `4 × 4`-cell
fine grid (a `5 × 5` vertex lattice). Its verts split into two colour
classes by their **bipartite parity** — the grid graph is bipartite, so
its verts two-colour cleanly, every vertex bordering only verts of the
other colour:

```
   a fine 4x4-cell grid (5x5 verts), all verts tagged:

   a --- b --- a --- b --- a          a = one bipartition class
   |     |     |     |     |          b = the other bipartition class
   b --- a --- b --- a --- b
   |     |     |     |     |          Every edge runs a---b: the grid
   a --- b --- a --- b --- a          graph is bipartite, so a checker-
   |     |     |     |     |          board two-colouring is consistent.
   b --- a --- b --- a --- b
   |     |     |     |     |
   a --- b --- a --- b --- a
```

The flood fill of §4 two-colours the *eligible* subgraph this way and
dissolves **one** colour class — the one that does **not** contain the
first seed (§4.2). The two classes are adjacent (every `a`
borders a `b`), so removing one class removes an **independent set**: no
two dissolved verts share an edge. This is the central invariant, and it
means one step does **not** strip out all the inserted detail of a prior
subdivide — only a checkerboard half of the eligible verts.

Concretely, run **one** unsubdivide step on the whole `4 × 4` grid
(`25 V / 40 E / 16 F`, all verts tagged). The measured result is:

```
   25 V / 40 E / 16 F   --( one step )-->   16 V / 28 E / 13 F
                                            (8 triangles + 5 quads)
```

Nine verts are removed (`25 → 16`) — one bipartition class of the
eligible interior. The result is **not** a clean coarse grid: because
only one independent class is dissolved (not every "detail" vert), and
because the per-vert fan dissolve lays an n-gon pre-pass diagonal across
each surrounding quad (§5.1), the welded faces come out as a *mix* of
triangles and quads — here 8 triangles and 5 quads. This is why
unsubdivide is described as a **decimator** that does "the best regular
coarsening the topology admits," not an exact inverse of subdivide: a
single step halves the eligible detail set and leaves an irregular —
though coarser — mesh.

The reason a single step cannot reach the clean coarse grid is exactly
the independent-set guarantee (§3, §4.3): the `x` edge-midpoint verts and
the `c` cell-centre verts of a subdivided grid are **adjacent and both
eligible**, so any one two-colouring places them in *different* classes
and removes only one of the two. Removing both would require the removed
set to contain two adjacent verts, which the flood fill forbids. Reaching
a fully coarsened grid therefore takes **more than one step** (§5.3, §7b):
each step removes a fresh independent class over the *current* topology,
and the operator converges after a small number of steps (for this `4 × 4`
grid, the result stabilises at `14 V / 25 E / 12 F` after the second
step; see §5.3).

The flood fill picks whichever class does not contain the first seed, which
is the first eligible vert in storage order (§4.2). On a symmetric grid the two seed choices are mirror images of each
other (which class of verts survives differs, the resulting topology up
to isomorphism does not). On an irregular region the fill still
two-colours what it can, and the dissolve only fires where a vert's local
fan actually matches one of the dissolvable shapes (§3).

---

## 3. Which verts are *eligible* to dissolve

Before any colouring, the operator decides which tagged verts are even
**candidates** for removal. A vertex is eligible only if its local
topology is one of the grid-vertex shapes whose fan can be cleanly
dissolved back. This is a purely local test on the vertex's incident
edges and faces — it counts how many incident edges are **interior**
(radial-2, shared by two faces), **boundary** (radial-1, on one face),
or **wire** (radial-0, on no face), and accepts only these shapes:

| Shape | Incident edges | Meaning in a grid | Dissolvable? |
|---|---|---|---|
| **Interior cross** | 4 edges, all interior (radial-2); 4 surrounding faces | A `c` cell-centre vert, or an `x` midpoint vert *interior* to the grid | yes |
| **Interior tri-fan** | 3 edges, all interior (radial-2); 3 surrounding faces | A grid vertex inside a triangulated patch | yes |
| **Boundary tee** | 3 edges: 2 boundary (radial-1) + 1 interior (radial-2); 2 surrounding faces | An `x` midpoint vert on the **rim** of the grid | yes |
| **Wire pair** | 2 edges, both wire (radial-0); 0 faces | A midpoint vert on a wire polyline | yes (collapse) |

Any other shape is **rejected** and the vert is kept: a corner vert
(2 boundary edges), a vert with five or more incident edges, a vert on a
non-manifold spine (an edge of radial length ≥ 3), and so on. The
operator also rejects a face-bounded shape if a face **already exists** with
exactly the vert's neighbours as its corners, in the order of the vert's disk
cycle, either way round.

List the neighbours once for each edge, not once for each vertex. If two edges at the vert run to
the same neighbour, it is in the list twice, and only a face that visits it twice can match.
Example: a vert with edges to 2 and 3 and two edges to 0 is not rejected because of a triangle
`[0, 2, 3]`.

For three neighbours any order fits. For four, the disk order has to be the
ring's. Disk order is attachment order, so it can differ, and the test then
misses a quad on the neighbours. Example: four triangles around vertex 1 over the
quad `[0, 2, 3, 4]`. With the disk order 2, 0, 4, 3 vertex 1 is kept. With
0, 2, 4, 3 it is eligible, and removing it leaves two faces on the quad's edges
(§5.1). (The surrounding faces of an eligible vert need not
themselves be quads; the test is on the *vertex's* edge/face counts, so a
triangulated grid is handled too.)

The crucial property: in a regular quad grid, **exactly** the `x` and `c`
verts pass this test for the interior-cross / boundary-tee shapes, and
the `o` corner verts fail it (a grid corner has 2 boundary edges; a grid
rim `o` between two `x` midpoints has 3 edges but the wrong radial mix).
So eligibility already isolates the inserted-detail class — the flood
fill of §4 then chooses which *eligible* verts actually get removed so
that no two removed verts are adjacent.

(The `x`/`c`/`o` labels here are a *detail-class* naming — edge-midpoint,
cell-centre, corner — orthogonal to §2's `a`/`b` **bipartition-parity**
labels. A given `x` or `c` vert belongs to one parity class or the other;
the two labellings classify the same verts along independent axes and are
not meant to line up.)

> **Why not just dissolve every eligible vert?** Because adjacent
> eligible verts would over-dissolve. On the fine grid above, an `x`
> midpoint and the `c` centre next to it are *both* eligible, but they
> are neighbours; removing both would merge across the coarse cell
> boundary and wreck the regular result. The two-colour flood fill (§4)
> is what enforces "remove an independent set" — no two removed verts
> share an edge — so the coarsening stays regular.

---

## 4. The every-other selection — a two-colour flood fill

The selection is the operator's distinguishing logic. It two-colours the
**eligible subgraph** — the graph whose nodes are the eligible verts (§3)
and whose edges are the mesh edges joining two eligible verts — so that
the set of verts actually removed is an **independent set**: no two
removed verts share an edge. Removing an independent set is what keeps a
coarsening step from merging across a cell boundary (§3's sidebar).

### 4.1 What "two-colour" means here

Think of each vert as being in one of three states during a step:

- **unvisited** — eligible (§3) but not yet reached by the fill.
- **kept** — coloured one colour; this vert survives the step.
- **removed** — coloured the other colour; this vert is dissolved.

Ineligible and untagged verts are never visited; treat them as a fixed
wall the fill colours up to but never past. They are always kept.

The two colours are just labels — "kept" and "removed" — alternating
across each edge of the eligible subgraph. The fill never needs a numeric
encoding; all it has to do is, on reaching a still-unvisited vert, give it
the **opposite** colour from the vert it was reached *from*.

### 4.2 The alternating front expansion

The fill is a breadth-first traversal of the eligible subgraph, one
connected component at a time. Take the first unvisited eligible vert in
storage order ([`../BMESH.md`](../BMESH.md) §3) as the **seed** and colour it
*kept* (the seed survives). The order of the `verts` input has no effect. Then
expand outward in alternating waves: every unvisited eligible neighbour of a *kept* vert
becomes *removed*; every unvisited eligible neighbour of a *removed* vert
becomes *kept*; repeat until the component is exhausted. Because the
front advances one ring per wave and each vert is coloured the first time
any wave reaches it (and never recoloured), the result is a breadth-first
two-colouring of the component.

In Rust-pseudocode terms, expressed as a frontier that flips colour each
wave:

```
fn two_colour_eligible(mesh) -> (kept: Set<Vert>, removed: Set<Vert>) {
    let mut colour: Map<Vert, Colour> = empty;   // eligible verts only
    for seed in mesh.eligible_verts() {
        if colour.contains(seed) { continue }     // already in a component

        colour.insert(seed, Kept);                // seed survives
        let mut frontier = vec![seed];
        let mut this_wave = Kept;

        while !frontier.is_empty() {
            let next_wave = this_wave.flip();      // Kept <-> Removed
            let mut next_frontier = vec![];
            for v in &frontier {
                for w in mesh.eligible_neighbours(v) {
                    if !colour.contains(w) {       // first wave to reach w wins
                        colour.insert(w, next_wave);
                        next_frontier.push(w);
                    }
                }
            }
            frontier = next_frontier;
            this_wave = next_wave;
        }
    }
    colour.partition_by_value()
}
```

A breadth-first *frontier* expansion (rather than a single depth-first
walker) matters on the boundary of the eligible region: a depth-first
walk can colour a ragged rim unevenly, leaving a lopsided removed set,
whereas the ring-by-ring front keeps the removed verts on a regular
diamond lattice in the grid interior.

On a bipartite grid the eligible subgraph is itself bipartite, so the two
colours land exactly on its two bipartition classes (§2's `a`/`b`). The
seed's colour fixes which class is *kept* and which is *removed*; the
other seed choice swaps them, giving the mirror-image result.

### 4.3 The independent-set guarantee

After the fill, no two *removed* verts are adjacent. A *removed* vert is
only ever coloured from a *kept* front, and every still-unvisited
neighbour it has is coloured *kept* on the next wave. So every edge of the
eligible subgraph runs between a kept vert and a removed vert — never
between two removed verts. (The only edges that can join two same-coloured
verts are odd-cycle seams, where the bipartition is inconsistent; on a
grid there are none.) This is precisely the independent-set property that
stops the coarsening from welding across a cell boundary (§3's sidebar):
because no two removed verts touch, each removal's fan is disjoint from
every other removal's fan, and the per-vert dissolves of §5 compose
cleanly.

A connected component that is a single isolated eligible vert — all of
whose neighbours are ineligible — colours its seed *kept* and finds no
unvisited neighbours, so it contributes nothing to the removed set and is
left in place. That is the correct no-op for a lone candidate.

### 4.4 Odd cycles: the colouring over-marks, the dissolve pass prunes

The independent-set guarantee of §4.3 holds only when the eligible
subgraph is **bipartite**. On a grid it always is — that is the whole
point of §2's clean `a`/`b` parity. But the operator is not grid-aware
(§7), and on an irregular region the eligible subgraph can contain an
**odd cycle**: a closed walk of odd length, which no two-colouring can
make consistent. The smallest example is a single triangle of three
mutually-eligible verts; the most common is the wheel-shaped eligible
subgraph of a small triangulated fan (§7.1), where the centre and each
adjacent pair of rim verts close a 3-cycle.

On an odd cycle the breadth-first front of §4.2 still runs unchanged —
it colours each vert the first time a wave reaches it and never recolours
— but the result is **not** a valid two-colouring: at least one edge of
the cycle ends up joining two *removed* verts (or two *kept* verts). The
front simply cannot alternate cleanly all the way around an odd loop;
somewhere the colours must clash. So the *removed* set the fill produces
on a non-bipartite component is **over-marked**: it can contain two verts
that share an edge, which §4.3 forbids on a bipartite component but
cannot prevent here.

The operator does **not** try to repair the colouring. Instead it leans
on a second line of defence in the dissolve pass (§5): **every marked
vert is re-validated against the live topology at the moment it is about
to be dissolved, and silently skipped if its fan no longer matches a
dissolvable shape (§3).** This is the load-bearing rule for odd cycles.
The colouring is a *cheap over-approximation* of what to remove; the
dissolve pass is where the removals actually become independent, because
once one vert of an adjacent marked pair is dissolved, its neighbour's
local fan is altered (a spoke disappears, two faces merge) and the
neighbour no longer presents one of the §3 shapes — so the live re-test
rejects it and it survives after all.

The net effect is that on an odd cycle the achievable removed set is
whatever an in-order sweep of the marked verts can dissolve before the
fan degrades — a *maximal* set of non-interfering removals drawn from the
over-marked set, not a graph-theoretic maximum independent set. Concretely
(this is exactly the §7.1 `s = 4` fan, verified against the oracle): the
fill seeds the centre *kept* and marks **all four** rim verts *removed*
(every rim vert is an eligible neighbour of the kept centre, so the first
collapse wave claims the whole rim at once). The dissolve pass then walks
the four marked rim verts in mesh order. The first two it reaches dissolve
cleanly; by the time it reaches the remaining two, the fan around the
centre has collapsed to a single triangle and those two no longer match a
boundary-tee, so the live re-test rejects them and they are kept. Two
*adjacent* rim verts are removed and two adjacent rim verts survive — a
removed set that is **not** edge-independent, which is only possible
because the cycle was odd. The centre is never removed: it was coloured
*kept* as the seed.

This is why an implementation must **re-confirm the §3 shape immediately
before each dissolve**, operating on the current (already-partly-dissolved)
topology, rather than trusting the colouring's removed set wholesale. On a
bipartite component the re-test never rejects anything (the removed set is
genuinely independent, so no removal disturbs another's fan), so this rule
costs nothing on the grid; on an odd-cycle component it is the only thing
that lands the operator on the oracle's removed set. See §5.1 for where
the re-validation sits in the per-vert surgery.

---

## 5. The dissolve pass — removing the *removed* class

Once the colouring is done, the operator dissolves every vert the fill
coloured *removed* (§4). Each removal goes through the **single-vertex
dissolve helper** `BM_vert_dissolve` (→ `BM_disk_dissolve` for a fan),
**not** the set-input dissolve-verts BMOP (see the warning in the intro,
and §5.1.1 below for why the difference matters), with an n-gon pre-pass
laid first. The marked verts are taken in storage order
([`../BMESH.md`](../BMESH.md) §3), not in the order the fill reached them, and each
one is finished before the next is examined.

### 5.1 The per-vert surgery

For one *removed* vert `v`, **re-confirm its shape (§3) against the live
topology and skip `v` entirely if it no longer matches** — this is the
odd-cycle pruning gate of §4.4, and it must run on the mesh as it stands
*after* the preceding removals in this pass, not on the topology the
colouring saw. The gate recounts `v`'s incident edges by radial class
(boundary / manifold / wire) and accepts only the four §3 shapes. It does
**not** repeat §3's already-bounds-a-face test. A vert whose neighbours have
come to bound a face during the pass is still dissolved, and the examples of
§5.1.1 depend on that.
A vert whose fan has been altered by an earlier dissolve (a neighbour
removed, two of its faces merged) is silently left in place. On a
bipartite component this gate never fires; on an odd-cycle component it is
what makes the achieved removed set independent (§4.4). When `v` still
matches, dissolve it:

- **Interior cross / interior tri-fan / boundary tee** (`v` bounds 4, 3,
  or 2 faces). For each corner at `v` on a face **larger than a
  triangle**, first lay a connecting cut across that corner
  — a face-split ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §8.3) joining the two neighbours of `v` on that face — so that the corner
  at `v` becomes a clean triangle that can be peeled off. "The corner cut"
  below gives its corners, edge and flags. This is the
  n-gon pre-pass; on a pure quad grid every surrounding face is a quad,
  so each gets one such cut (on an all-triangle fan it is a no-op — every
  face is already a triangle). Then **dissolve `v` through the single-vert
  helper**: the fan of faces around `v` is joined into one face *and the
  result is re-split / reaped so no degenerate face survives*. For an
  interior cross / tri-fan this consumes every spoke and `v` with them;
  for a **boundary tee** the join consumes the one interior spoke and a
  final edge-collapse removes `v`. After the pre-pass every face at `v` is a
  triangle, so the collapse of [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6
  acts as follows:

  - On a tee, the join makes a quad and the collapse shortens it to a
    triangle. If that triangle duplicates another face, it is killed.
  - On a tri-fan, one join makes a quad and leaves the third triangle. The
    collapse shortens the quad to a triangle and the third triangle to a
    2-gon, which is killed. The new triangle is killed too if it duplicates
    another face.
  - A cross is merged and re-split without that collapse, so neither kill runs.
    If a face already has the merged face's edges, both stay
    ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §8).

  §3's test does not prevent that last case, because it runs before the pass and can
  miss a quad. Example: in an octahedron with the ring 0, 3, 4, 5, tag vertex 0 and
  the two vertices 1 and 2 off the ring. Vertex 0 is the seed and the other two are
  removed. Removing 1 leaves a quad on the ring, and removing 2 leaves another.

  Two such faces count separately in every later shape test (§3). A ring edge with
  one more face outside has three faces and makes its ends ineligible, where a single
  quad would have left it interior. Hang two quads from ring vertex 4 of that octahedron,
  `[3, 4, 6, 7]` and `[4, 5, 8, 6]`, tag 4 and 6 as well and run two steps. The second
  step removes nothing. With one quad on the ring, 4 would be the second step's seed and
  6 would go.

- **Wire pair** (`v` has two wire edges, no faces). Collapse the two wire
  edges into one ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §8 edge-collapse), removing `v` and welding its two neighbours into a
  single longer wire edge. It is the edge that was not `v`'s disk anchor, and it
  keeps its own flags and customdata ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)
  §6.6).

**The corner cut.** Collect all the corners at `v` in fan order
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5) before the
first cut. Then, for each corner `l` whose face has more than three corners at that
moment:

1. Split the face from the loop before `l` to the loop after it, with the reuse flag
   set ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.1). The input face keeps the triangle at `v`, and the new face gets
   the rest. The two loops are the ones beside `l`, even where the face visits their
   vertices more than once: with `v = 5` on `[0, 1, 2, 3, 0, 5, 2, 6]`, the triangle is
   `[0, 5, 2]` between the second visits, and the rest is `[0, 1, 2, 3, 0, 2, 6]`.
2. Set the flags of the edge along the cut from the two edges of the face that meet
   at `l`. The edge is hidden, selected or a seam if either of the two is. It is sharp
   only if both are. Only this edge's own flags change: its two ends, its faces and
   the edges it was read from keep theirs.

If an edge already joins the two neighbours, the split adopts it. That edge keeps its
layers, but step 2 replaces its flags: a seam on it is lost if neither side is a seam.
A new edge has default layers.

A corner is cut even if one of its neighbours is itself marked *removed*.
`use_face_split` differs here: it skips such corners
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §4.1).

If both neighbours are the same vertex, as in `(a, v, a, c)`, BMesh leaves a broken mesh
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). Refuse the split,
set no flags, and go on to the next corner. The dissolve of `v` then runs as usual.

The n-gon pre-pass shapes how the fan welds: cutting each quad's corner
at `v` down to a triangle first means the subsequent fan join sweeps those
corner triangles into the merged face. Because only an independent half of
the detail verts are removed per step (§2), not every pre-pass diagonal is
absorbed cleanly — some survive as triangle edges in the coarsened mesh,
which is why a single step yields the *mix* of triangles and quads
measured in §5.2 rather than a lattice of clean coarse quads. Attribute
handling
follows the dissolve family, and specifically the **single-vert
helper's** donor rule — for an **interior** fan the merged face inherits
the per-face customdata of the **last-completed half** of the fan
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7; §11's *second* customdata
bullet). It is **not** the set-input BMOP's rule (§11's first bullet,
the radial entry at each spoke's turn), because unsubdivide dissolves
through the helper, not the BMOP.

**Caveat for boundary tees.** `DISSOLVE_VERTS.md` §6.7 characterises the
helper's boundary behaviour in general, indexed by **`R`** — how many of the
schedule's two reserved spokes (`base`, `keep`) are boundary spokes. What
makes a boundary **tee** safe is that it is a *two-face* fan, and a two-face
fan can only land in two of §6.7's configurations, both of which dissolve it
cleanly and both of which pick the **same donor: the entry face of the fan's
single interior spoke**:

- anchor on a boundary spoke → the keep search reserves the *other* boundary
  spoke (`R = 2`), the fan's one interior spoke is the only join the scan
  makes, and the collapse's plain route removes the vert. The surviving edge
  carries one face, so there is no final join, unless an edge already joined
  the tee's two outer neighbours (see below);
- anchor on the interior spoke → *no* keep spoke exists at all, so the
  helper takes its no-keep / low-valence branch: one join across the anchor,
  then the collapse.

Either way the donor is that single join's. The exception is a tee whose two
outer neighbours were already joined by an edge. The collapse splices the two
edges, and with a boundary anchor the helper then joins across the edge if two or
more sides are left on it ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7, `R = 2`).
The donor of that join is the face on the edge's radial
entry. The second step of §7.2 is an example with two sides. With three, the join adds
a face and keeps the others: `[1, 2, 0]`, `[0, 2, 3]`, `[1, 3, 4]` and `[3, 1, 5]` with 0 and
2 tagged lose vertex 2 and end as `[3, 4, 1, 0]`, `[1, 3, 4]`, `[3, 1, 5]` and `[1, 0, 3]`. If
the join is refused, the triangle can stay reversed. Unsubdivide does not read the helper's
answer.

The two anchor cases cover every tee: §3's table defines one as two boundary spokes and one
interior spoke, which is a two-face fan.

After the corner cuts each corner at `v` is on a triangle of its own, except a corner
`(a, v, a)`, which a port does not cut. Without such a corner, unsubdivide does not reach the
helper's rules for a face that visits `v` twice, for four or more edges that all share a face
with the anchor, or for a join that deletes a second spoke or `v`
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7). It never reaches the rule for a wire edge
beside a face, because §3 accepts no vertex with both.

*Two edges from `v` to the same neighbour.* A join at `v` can then be refused, because the union
would visit that neighbour twice. Example: `v` = 1 has one edge to 0, one to 2 and two to 3, in
the triangles `[1, 0, 3]`, `[1, 0, 3]`, `[1, 3, 2]` and `[1, 2, 3]`, each on its own edges
between 0 and 3 and between 2 and 3. The first two run the same way along `{0, 1}`, so the first
is reversed to `[1, 3, 0]`. The join is refused and `v` stays.

At a corner `(a, v, a)` BMesh's cut leaves a broken mesh. If the corner's two sides are one
edge, `v` is not a fan, and the helper returns false and changes nothing. If they are two edges
between the same vertices, `v` can still be a fan, and §6.7 applies in full.

What this does **not** license is generalising to a **larger** boundary fan.
§6.7's rule turns on `R`, and at a fan of three or more faces the usual build
orders reach `R = 1` or `R = 0`, where the helper merges the fan (wholly or
partly) and **leaves the vert standing** — returning `false` or even `true`
while doing so. So do not carry this attribute rule over to boundary verts of
higher valence, and do not assume a boundary vert dissolves just because the
call reported success. No new vertex is created, so there is no positional
interpolation — the surviving `o` corners keep their exact coordinates.

### 5.1.1 Why the single-vert helper, and the degenerating-fan endgame

Unsubdivide tests a vert against the live mesh and then removes it completely,
its collapse included, before it tests the next one (§5.1). The set-input
dissolve-verts operator joins around all its verts first and collapses
afterwards ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6), so it has no finished
mesh to test between two verts.

Over a removal sequence a fan can shrink until a tee's outer neighbours are
already joined by an edge. The tee's merged quad then shortens to a triangle
that can have the same edges as a face already there, and the collapse's
duplicate-face kill removes it
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6). The set-input operator's
collapse has the same kill enabled, so it is needed on either path and does not
separate them.

The `triangulated_fan(4)` whole-mesh step is the minimal worked example,
and it is **measured against the `bms_unsubdivide` oracle** — not derived
by hand. The colouring over-marks all four rim verts *removed* and keeps
the centre (§4.4). The dissolve pass walks the four marked rim verts in
mesh order, re-validating each against the live topology (§5.1 gate). The
observed sequence is:

```
   triangulated_fan(4): 5 V / 8 E / 4 F  (centre + r0..r3, four triangles)

   remove r0 :  -1 V / -2 E / -1 F  ->  4 V / 6 E / 3 F  (3-triangle fan,
                                                          NO doubled face)
   remove r1 :  -1 V / -3 E / -2 F  ->  3 V / 3 E / 1 F  (single triangle;
                                                          the collapsed
                                                          face duplicates it
                                                          and is killed)
   r2 (gate)  :  rejected — live shape is now a lone triangle corner
                 (2 boundary edges only), matching no §3 shape; kept
   r3 (gate)  :  rejected for the same reason; kept
```

Two adjacent rim verts (`r0`, `r1`) are removed; the two remaining rim
verts (`r2`, `r3`) are kept by the live-revalidation gate. The result is
**3 V / 3 E / 1 F**, a single clean triangle (face-arity sum, i.e. total
loop count, is exactly 3 — there is **no** coincident doubled face and no
surviving 2-gon at any point in the sequence). The intermediate after
`r0` is a clean 3-triangle fan (4 V / 6 E / 3 F, loop sum 9).

Removing `r1` joins its two triangles to the quad `r1, r2, c, r3`, where `c` is
the centre. The collapse of `r1` shortens the quad to `r2, c, r3` and splices
the older edge between `r2` and `r3` into the moved one. The remaining
triangle has the same three edges, so the shortened face is killed. No face
goes below 3 sides. An implementation that omits the duplicate-face kill ends
at 3 V / 3 E / 2 F, with two coincident triangles.

The same kill takes the `mixed_ngon_patch` second step to its single quad
(§7.2).

### 5.2 Element-count delta (core, one step, measured)

One unsubdivide step removes **one** bipartition class of the eligible
verts (§2, §4) — an independent set, not the whole "detail" set — so the
delta is a *checkerboard* half-coarsening, not the clean inverse of a
subdivide. The measured result on the headline fixture, the `4 × 4`-cell
fine grid (`5 × 5` verts), whole mesh tagged, `iterations = 1`:

```
   25 V / 40 E / 16 F   --( one step )-->   16 V / 28 E / 13 F
```

Nine verts are removed (`25 → 16`): the interior eligible class the seed
does not land on. The 13 surviving faces are a **mix of 8 triangles and
5 quads** — not 4 clean coarse quads. The triangles arise because the
per-vert fan dissolve (§5.1) lays an n-gon pre-pass diagonal across each
surrounding quad before welding, and because only an independent half of
the detail verts are removed, those diagonal cuts are not all swept up
into clean coarse cells; some survive as triangle edges in the coarsened
mesh.

The single step is **Euler-consistent** as a planar surface with one
boundary loop: `V − E + F = 16 − 28 + 13 = 1`, matching the input's
`25 − 40 + 16 = 1`. What it is *not* is the `2 × 2` coarse grid
(`9 V / 12 E / 4 F`) — reaching that would require removing both the
edge-midpoint and the cell-centre verts, which are adjacent and so cannot
both be in one step's independent removed set (§2). The clean coarse grid
is approached only across multiple steps, and even then the operator's
output on this fixture stabilises at an *irregular* coarsening rather than
the textbook `2 × 2` grid (§5.3).

### 5.3 The `iterations` loop and early termination

For `iterations > 1`, the colour-and-dissolve of §4–§5 is repeated. Each
step re-runs eligibility (§3) over the *current* topology — after a step,
some verts that were ineligible or kept may now match a dissolvable shape
relative to the now-coarser mesh, so the next step removes a fresh
independent class. The step that finds **no** verts to remove (an empty
removed set across the whole mesh) stops the loop early: once a step
dissolves nothing, no later step can find anything the current one
missed, so the operator returns. This is why an `iterations` count past
the grid's actual coarsening depth is harmless — the operator converges
and stops rather than corrupting the mesh.

Measured convergence on the headline `4 × 4`-cell grid (whole mesh
tagged), per step:

```
   iterations = 1 :  16 V / 28 E / 13 F   (8 tris + 5 quads)
   iterations = 2 :  14 V / 25 E / 12 F   (10 tris + 2 quads)
   iterations ≥ 3 :  14 V / 25 E / 12 F   (unchanged — converged)
```

The second step removes two more verts and stabilises the mesh; from the
third step on, no vert qualifies for removal, so the early-out fires and
the result is unchanged. Note the converged output (`14 V / 25 E / 12 F`)
is **not** the clean `2 × 2` coarse grid (`9 V / 12 E / 4 F`): the
independent-set constraint plus the n-gon pre-pass leave an irregular
triangle/quad coarsening, not a textbook de-subdivision. The clean coarse
grid is the *idealised* picture of §2; the operator's actual fixed point
on this fixture is the irregular mesh above. Any A/B test therefore pins
the **measured** counts, not the idealised ones (§8).

---

## 6. Selection scope and partial regions

Only **tagged** verts (`verts` input) are eligible (§3), and only
eligible verts seed or join the flood fill (§4). So selecting a
sub-region restricts the coarsening to that region: untagged verts are
never visited, acting as a wall the flood fill colours up to but never
past (§4.1). A vert on the boundary between the selected and unselected
region is kept if it is untagged, or eligible-and-coloured by the fill if
it is tagged and its local shape qualifies.

The result of a partial selection is therefore a region coarsened in
place, stitched to the untouched surroundings along the selection border.
The border faces (a coarser cell on one side, fine cells on the other)
end up as whatever the fan-merge leaves — typically a larger cell abutting
the unchanged fine cells, with the rim midpoint verts on the selection
border kept (their tee-shape spoke into the unselected region is not
radial-2 on both sides, so they fail eligibility or are walled off). The
precise border shape is a deferred row (§7b): the core this guide pins is
the *whole-mesh* coarsening of a fully-tagged regular grid, whose
measured one-step output is the irregular triangle/quad mesh of §5.2 —
not a clean coarse grid.

---

## 7. Irregular / non-grid region behaviour

Unsubdivide is not grid-aware. It runs the same eligibility test (§3),
two-colour fill (§4) and per-vert dissolve (§5) on *any* topology, doing
the best regular coarsening the local shapes admit and leaving the rest
untouched. The §3 table already decides accept/reject per vertex; this
section catalogues what the operator *produces* once eligible verts are
dissolved on non-grid neighbourhoods. The shapes below are described
conceptually and pinned with **oracle-measured** element counts and
face-arity histograms — the produced face mix on an irregular region is
not something to guess, because the n-gon pre-pass (§5.1) interacts with
the local fan in ways that depend on the surrounding arities.

The headline insight: on an irregular region the count delta is **not**
the grid's "remove one bipartition class" rule. Eligibility thins the
candidate set sharply (a triangulated grid's interior verts all fail
§3, see §7.1), and where a vert *is* removed the fan-merge can either weld a clean
coarse cell or leave a triangulated remnant, depending on the arities of
the faces around it.

### 7.1 Triangulated fans and triangulated grids

A **triangulated fan** is a central vertex ringed by triangles (the
center bounds `s` triangles meeting at `s` spokes), with the rim verts
joined edge-to-edge into a closed ring. Two facts govern its behaviour,
and the second is the one that actually drives the measured counts:

- The center is the only *interior* candidate: it has `s` radial-2 spokes,
  matching the interior tri-fan shape (§3) at `s = 3`, the interior cross
  at `s = 4`, and (for `s ≥ 5`) exceeding the four-edge cap so it fails
  eligibility on edge count. Each rim vert *looks like* a **boundary tee**
  (§3) — two radial-1 rim edges from the closed ring **plus** one radial-2
  spoke into the center, the dissolvable boundary-tee radial mix, not a
  rejected two-boundary-edge corner — but the boundary-tee radial mix is
  only the *first* §3 hurdle. A rim vert is eligible only if it also clears
  the already-bounds-a-face test (§3), and on a small fan it does not: for
  `s = 3` a rim vert's neighbour-ring already bounds the opposite fan
  triangle, so all three rim verts are **ineligible** (see the `s = 3`
  bullet below). For `s ≥ 4` the rim verts do clear it, so the eligible
  subgraph of a bare fan is the rim ring plus (for `s = 4`) the center —
  one connected component — and the two-colour fill (§4) selects an
  independent subset of it to remove.

- The vert that actually gets removed on a fan is a **rim** vert, not the
  center — but the center survives for *three different reasons* depending
  on how the fan is tagged, and none of them is the already-bounds-a-face
  guard. On a bare fan the center's neighbour-ring is the whole rim ring,
  which does **not** already bound a face, so the overlap test does **not**
  reject the center; for small `s` the center is in fact *eligible* (§3),
  and what keeps it is the colouring, not eligibility:
    - **Center-only tagging.** With only the center tagged, the eligible
      subgraph is a single lone vert — its rim neighbours are untagged and
      so never visited (§4.1). By §4.3's lone-component rule the seed is
      coloured *kept* and finds no unvisited neighbours, so nothing is
      removed: a no-op. (Confirmed against the oracle: center-only tagging
      passes through unchanged for every `s` measured, `s = 3..6`.)
    - **Whole-mesh tagging (`s = 4`).** With center and rim both tagged and
      all of them eligible, the eligible subgraph is the full `s + 1`-vert
      wheel `W₄` — a **non-bipartite** graph (every `center–rim[i]–rim[i+1]`
      triangle is an odd 3-cycle), so §4.4 governs, not §4.3. The fill seeds
      the **center** *kept* (it is the first eligible vert reached), and the
      first collapse wave marks **all four** rim verts *removed* at once,
      because every rim vert is an eligible neighbour of the kept center.
      That marked set is **not** independent — adjacent rim verts are both
      marked — so the dissolve pass's live re-validation (§4.4, §5.1) is what
      resolves it: walking the four marked rim verts in order, the first two
      (`r0`, `r1`) dissolve and the remaining two no longer match a
      boundary-tee against the now-collapsed fan, so they are skipped and
      survive. The `r1` removal shortens its merged face onto the remaining
      triangle, and the duplicate-face kill
      ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6) removes it, which gives
      the oracle's 3/3/1 (see the per-removal trace in §5.1.1). The center is *kept* throughout
      because it was the seed, never a marked rim vert. The achieved removed
      set is therefore **two adjacent rim verts**, and the two surviving rim
      verts are also adjacent — the odd-cycle outcome §4.4 describes.
      (Tagging **only** the rim reproduces the same result, confirming the
      rim verts are the ones dissolved and the center is held as the hub.)
    - **High-valence fans.** Once `s ≥ 5` exceeds the four-spoke interior
      cross, the center carries more than four incident edges and is
      **excluded at eligibility** by the §3 edge-count cap — not by the
      overlap guard.
  In all three cases the fan coarsens by removing an independent subset of
  the rim, and the center survives as the hub of the coarser fan.

- The `s = 3` fan is a **complete no-op**, and the §3 already-bounds-a-face
  test is what produces it — but the test fires at the **eligibility
  stage**, on the *rim* verts, before any colouring. Consider a rim vert
  of a 3-triangle fan: its neighbour-ring is the center plus the two
  adjacent rim verts, and on a 3-fan *that ring already bounds the
  opposite fan triangle*. So dissolving it would duplicate an existing
  face — and by §3 the operator rejects that shape outright, keeping the
  vert. All three rim verts fail eligibility for the same reason, so the
  eligible subgraph of a 3-fan is **just the center**: a single lone
  component. §4.3's lone-vertex rule then applies in its proper role — the
  center seeds *kept*, finds no eligible neighbours, and contributes
  nothing to the removed set. Nothing is removed and the fan passes
  through untouched. (Verified against the `bms_unsubdivide` oracle:
  `triangulated_fan(3)` measures `4 V / 6 E / 3 F → 4 V / 6 E / 3 F`,
  unchanged, under whole-mesh, rim-only, and center-only tagging alike.)
  For `s ≥ 4` a rim vert's neighbour-ring no longer bounds an existing
  face, so the rim verts become eligible, the fill colours them, and the
  fan coarsens.

Measured, whole-mesh, `iterations = 1`, on the closed fan
`triangulated_fan(s)` (`s + 1` V / `2s` E / `s` F, all triangles):

```
   s = 3 :  4 V /  6 E / 3 F  -->  4 V /  6 E / 3 F   (no-op, rim blocked)
   s = 4 :  5 V /  8 E / 4 F  -->  3 V /  3 E / 1 F   (single triangle)
   s = 5 :  6 V / 10 E / 5 F  -->  4 V /  6 E / 3 F   (3 triangles)
   s = 6 :  7 V / 12 E / 6 F  -->  4 V /  6 E / 3 F   (3 triangles)
   s = 8 :  9 V / 16 E / 8 F  -->  5 V /  8 E / 4 F   (4 triangles)
```

Two things to read off this. First, the output is **always all
triangles** — there is no quad pre-pass to leave behind on a fan made of
triangles, so the welded faces stay triangular. Second, the delta is not
"remove one class", and — confirmed against the oracle's survivor
positions — the **center is never the removed vert**; it survives as the
hub. For `s = 4` the fill removes **two *adjacent* rim verts** (5 → 3),
collapsing the fan to one **clean single triangle** (3 V / 3 E / 1 F, with
total loop count 3 — no doubled face, no surviving 2-gon). This is *not*
an independent removed set: the `s = 4` eligible subgraph is the
non-bipartite wheel `W₄`, so by §4.4 the colouring over-marks the whole
rim and the dissolve pass's live re-validation prunes it down to the two
consecutive rim verts (`r0`, `r1`) that can be removed before the fan
degrades (the surviving two rim verts are likewise adjacent). In the second
of those two removals (`r1`) the duplicate-face kill leaves the lone triangle
rather than two coincident ones. §5.1.1 has the per-removal V/E/F trace. The center is held *kept* because it is
the seed, not because of any clean parity. For larger `s` the center is **ineligible** (its
spoke count exceeds the four-edge cap, §3), so it never enters the fill at
all; the rim ring alone is two-coloured (and, for odd `s`, pruned at
dissolve time per §4.4), leaving a coarser triangle fan around the kept
center. The implementable rule is the same §3–§5 composition with the
§5.1 live-revalidation gate — the *counts* differ from the grid only
because eligibility thins the candidate set (for `s ≥ 4` the rim verts are
dissolvable boundary tees; the center is the seed for `s = 4` and
edge-count-excluded for `s ≥ 5`) and because the odd-cycle pruning of §4.4
decides which marked rim verts actually go.

A **uniformly triangulated grid** (every quad cell cut along one
diagonal, all in the same direction) does not change at any `iterations` count:

```
   triangulated_grid(2) :   9 V / 16 E /  8 F  -->  unchanged  (all iterations)
   triangulated_grid(4) :  25 V / 56 E / 32 F  -->  unchanged  (all iterations)
```

For a grid of at least two by two cells, the test of §3 gives:

| Vert | Edges | Eligible? |
|---|---|---|
| interior | 6 interior | no, more than four edges |
| on the rim, not a corner | 2 boundary, 2 interior | no, not a shape of §3 |
| a corner without a diagonal | 2 boundary | no |
| a corner with a diagonal | 2 boundary, 1 interior | yes, a boundary tee |

The two eligible corners have no eligible neighbour. Each is the seed of its own
component and is kept (§4.3), so nothing is removed.

In a grid of one cell the two corners on the diagonal are neighbours. The first is the
seed and the second is removed, which leaves one triangle:

```
   triangulated_grid(1) :   4 V /  5 E /  2 F  -->  3 V / 3 E / 1 F
```

### 7.2 Mixed n-gon regions

A **mixed n-gon region** mixes triangles, quads and larger n-gons around
shared interior verts, so no global bipartite two-colouring exists (the
grid's clean `a`/`b` parity of §2 has no analogue). The operator still
runs the §3–§5 composition vertex-by-vertex: each tagged vert is tested
on its own local radial mix (§3), the eligible subgraph is two-coloured
(§4), and each removed vert's fan is welded with the n-gon pre-pass
(§5.1). What comes out is again **measured**, not derived from a pattern.

#### The canonical mixed_ngon_patch (exact construction)

The face *mix* a mixed region produces has no shortcut formula, so it is
pinned by measurement — but the **input mesh itself must be specified
exactly**, or two implementers will build two different "mixed patches"
that merely share an arity histogram and then disagree on the produced
result (this guide previously pinned only the `{tri:2, quad:2, pent:1}`
histogram, which was too loose: distinct adjacencies with that histogram
coarsen to different face mixes). The canonical `mixed_ngon_patch` is the
following 9-vertex / 13-edge / 5-face mesh, all coplanar in `z = 0` and
wound CCW (normal `+z`). Build it vertex-for-vertex and face-for-face as
given:

```
   connectivity schematic (NOT to scale): the patch boundary is the
   heptagon v0-v1-v2-v8-v7-v6-v3; v4 and v5 are the two interior verts.
   v5 is bowed inward (drawn left of the v2/v8 column) so the four faces
   meeting at it — triR, triT, qB, pent — each enclose visible area. At
   the true pinned coords v2(2,0)/v5(2,1)/v8(2,2) are collinear at x=2,
   which makes triR=[2,8,5] a zero-area sliver and the v2-v8 edge hug
   that column; the layout below distorts position to show adjacency
   only, never geometry.

     v6 -------------------- v7
      |                     .  \
      |                  .´     \
      |   pent     v5 -´  \      \ triT
      |           / | \    \      \
     v3 --- v4 --´  |  \    \      \
      |      |  qB  |   \triR \      \
      | qA   |      |    \     \      \
     v0 --- v1 ---- v2 -- `----`----- v8

   v4's only spokes go to v3, v1, v5 (never to v2 or v8); v5's spokes
   go to v4, v2, v8, v7. Reading the segments:
     boundary edges: v0-v1 v1-v2 v2-v8 v8-v7 v7-v6 v6-v3 v3-v0
     interior edges: v3-v4 v1-v4 v4-v5 v5-v2 v5-v8 v5-v7
```

The picture above is only a routing sketch; the authoritative statement
is the **edge inventory** — exactly the 13-edge union of the five cycles,
each edge once, nothing outside the union:

```
   qA   : v0-v1  v1-v4  v4-v3  v3-v0
   qB   : v1-v2  v2-v5  v5-v4  (v4-v1 shared with qA)
   triR : v2-v8  v8-v5  (v5-v2 shared with qB)
   triT : v5-v8  v8-v7  v7-v5   (v5-v8 shared with triR)
   pent : v3-v4  v4-v5  v5-v7  v7-v6  v6-v3
```

There is **no** `v4-v7` edge (the pentagon walks `v4-v5-v7`, so `v4` and
`v7` are not adjacent), and the closing `v2-v8` diagonal of `triR` **is**
present. Because `v2`, `v5`, `v8` are collinear at the true coords,
`triR` is a degenerate (zero-area) triangle in the actual mesh even
though it is a valid face cycle; the schematic spreads it out only so the
adjacency is legible.

| Vertex | Position | Role |
|---|---|---|
| `v0` | `(0, 0)` | corner |
| `v1` | `(1, 0)` | bottom-edge midpoint |
| `v2` | `(2, 0)` | corner |
| `v3` | `(0, 1)` | left-edge midpoint |
| `v4` | `(1, 1)` | **interior hub** (borders qA, qB, pent) |
| `v5` | `(2, 1)` | **interior** (borders qB, triR, triT, pent) |
| `v6` | `(0, 2)` | corner |
| `v7` | `(1, 2)` | top-edge midpoint |
| `v8` | `(2, 2)` | corner |

The five faces, each given as a CCW vertex cycle (these exact cycles are
load-bearing — the produced mix depends on them, not just on the arities):

| Face | Vertex cycle | Arity |
|---|---|---|
| `qA`   | `[0, 1, 4, 3]`     | quad |
| `qB`   | `[1, 2, 5, 4]`     | quad |
| `triR` | `[2, 8, 5]`        | triangle |
| `triT` | `[5, 8, 7]`        | triangle |
| `pent` | `[3, 4, 5, 7, 6]`  | pentagon |

Note the adjacency this pins beyond the histogram: `v4` is the hub of
**three** faces (`qA`, `qB`, `pent`), `v5` is shared by **four**
(`qB`, `triR`, `triT`, `pent`), and `v8` is shared by the two triangles
and is a corner of the patch. An implementer who reproduces this exact
vertex set and these exact face cycles builds the same mesh the A/B
fixture builds, and reproduces the measured coarsening below; a patch with
the same histogram but a different hub valence or a different pentagon
cycle will **not** reproduce it.

#### Measured coarsening

Whole mesh tagged:

```
   iterations = 1 :  9 V / 13 E / 5 F  -->  6 V / 10 E / 5 F   (5 triangles)
   iterations = 2 :  6 V / 10 E / 5 F  -->  4 V /  4 E / 1 F   (single quad)
   iterations ≥ 3 :  4 V /  4 E / 1 F  -->  unchanged          (converged)
```

At `iterations = 1` the operator removes **exactly three verts** —
oracle-verified, these are `v2`, the hub `v4`, and `v7` — and the six
survivors are `v0, v1, v3, v5, v6, v8`. The welded neighbourhood is
**re-triangulated**: the §5.1 pre-pass cuts and the welds turn the pentagon
and quads into triangles. Four of the five resulting triangles surround `v5`
(`[1, 8, 5]`, `[1, 5, 3]`, `[3, 5, 6]`, `[5, 8, 6]`), and the fifth is
`[0, 1, 3]`. So the histogram flips from
`{tri:2, quad:2, pent:1}` to `{tri:5}` even though the face *count* is
unchanged at 5. (The eligible subgraph here is again non-bipartite, so the
§4.4 over-mark-then-prune behaviour applies; the three removals are the
maximal set the dissolve pass achieves over this adjacency.)

The **second step** then coarsens those five triangles to a single quad and the
operator converges. The fill keeps `v5` and marks its eligible neighbours `v6`
and `v8`, both boundary tees:

- Removing `v6` leaves the triangle `[3, 5, 8]` in place of its two faces:
  5 V / 8 E / 4 F.
- Removing `v8` shortens its merged face to `[1, 5, 3]` and splices the older
  edge between `v1` and `v3` into the moved one. The triangle `[1, 5, 3]` is
  already there, so the shortened face is killed (§5.1.1). The moved edge
  now has two faces, `[0, 1, 3]` and `[1, 5, 3]`, and the helper's final join
  merges them into the quad `[0, 1, 5, 3]`: 4 V / 4 E / 1 F.

This trace is worked by hand and agrees with the measured counts. Measured
against the `bms_unsubdivide` oracle, the
full two-step convergence on the whole patch is:

```
   iterations = 1 :  9 V / 13 E / 5 F  -->  6 V / 10 E / 5 F  ({tri:5}, loop sum 15)
   iterations = 2 :  9 V / 13 E / 5 F  -->  4 V /  4 E / 1 F  (single quad, loop sum 4)
   iterations ≥ 3 :  4 V /  4 E / 1 F  -->  unchanged (converged)
```

The `iterations = 2` end state is **4 V / 4 E / 1 F with total loop count
4**: one clean quad, no coincident faces and no surviving 2-gon. An
implementation that omits the duplicate-face kill cannot reach it. The
shortened face stays as a third face on the edge between `v1` and `v3`, so the
final join leaves more than one face.

Tagging only a sub-region (e.g. the two interior verts
`v4`,`v5`) restricts the coarsening to that neighbourhood — measured
9/13/5 → 8/11/4 (`{tri:1, quad:3}`), one vert removed — exactly the §6
partial-scope rule applied to an irregular patch.

The implementable takeaway for a mixed region: there is **no shortcut
formula** for the produced face mix, but the input adjacency above is
exact. The correct implementation is the literal §3–§5 composition (with
the §5.1 live-revalidation gate); the A/B gate (§8) pins it to the
oracle's measured topology, and an implementation that matches §3
eligibility, §4 colouring and §5 fan-merge — built on **this** patch —
reproduces these counts without any grid-specific special-casing.

### 7.3 Non-manifold neighbourhoods (survey)

Beyond manifold fans and patches, a tagged vert may sit on a
**non-manifold** neighbourhood: an edge of radial length ≥ 3 (three or
more faces sharing one edge — a "spine"), a wire spur hanging off a
face-bounded vert, or a bowtie vert where two face fans meet at a single
point. The §3 eligibility table already **rejects** the obvious
non-manifold shapes: a vert on a radial-≥3 spine fails the radial-mix
test (its spine edge is neither radial-1 nor radial-2), and a mixed
wire-plus-face vert matches none of the four accepted shapes. So the
*first-order* behaviour is conservative — non-manifold verts are kept,
and unsubdivide coarsens only the manifold grid-like parts around them,
stitching the coarsened region to the untouched non-manifold core.

What is **not** distilled to implementable depth here (and is honestly
deferred): the precise produced shapes when a tagged manifold region
*abuts* a non-manifold seam — e.g. whether a fan-merge that would weld
across a spine edge is suppressed, and what the border faces look like
where a coarsened patch meets a retained non-manifold vert. The wire-pair
collapse (§3, §5.1) is the one non-manifold-adjacent case the core *does*
pin (a midpoint on a pure wire polyline collapses cleanly). The
spine/bowtie border catalogue is left as a survey item; an implementor
should treat non-manifold verts as rejected-and-retained (the safe §3
default) until that border behaviour is pinned against the oracle.

---

## 7b. Other deferred sub-features (survey)

The items below remain surveyed for completeness and tracked as separate
parity rows; none is distilled to implementable depth here.

- **Multi-step convergence detail (`iterations ≥ 2`).** The core (§5.3)
  pins the loop structure and early-out. The exact per-step eligibility
  re-evaluation on a *partially* coarsened irregular region — which
  surviving verts become eligible at step `k` and in what order they
  colour — is the deferred detail; the clean-grid case is fully
  determined by §5.2 applied per step, and the irregular fixed points are
  pinned by §7.1–§7.2.

- **Partial-selection border shapes.** §6 pins the scoping rule (untagged
  verts wall the fill) and the clean-interior result. The precise face
  shapes left along an *irregular* selection border (mixed coarse/fine
  cells, ragged rim) are configuration-dependent and deferred.

- **Sculpt / multires-oriented behaviour.** The wider decimation tool the
  operator belongs to carries displacement-data resampling and a
  base-mesh notion that are editor/sculpt-specific and invisible to the
  mesh-kernel parity gate; these are out of scope here (the same class of
  exclusion the other operators' multires hooks carry).

---

## 8. Equivalence and testing

Two unsubdivide implementations are compatible if, for every
`(verts, iterations)` input and every mesh, the post-unsubdivide meshes
are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Position exactness.** No vertex is created — every surviving vert
  keeps its exact input coordinate — so the surviving positions are
  bit-stable (up to the canonical position quantum), with no tolerance
  needed for the core.

- **Per-face customdata identity.** A welded face inherits one fan face's
  per-face CD by the **single-vert helper's** donor rule — the
  last-completed half ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.7),
  *not* the set-input BMOP's first-join rule (§6.3). A scaffold
  that decorates the grid with a per-face CD layer only pins that axis if
  `bmesh-compat-tests/src/canonical.rs` captures it; confirm the canonical
  form covers the relevant layer kind before relying on a decorated
  scaffold (the project's canonical-coverage rule).

The rules fix three choices, so these must match:

- **The seed** is the first eligible vert in storage order (§4.2). With another seed the
  other class goes. On a symmetric grid that is the mirror image, and on an irregular
  region it can be a different mesh.
- **The order** of the removals (§5) and of the corner cuts at one vert (§5.1). It decides
  which verts go on an odd cycle (§4.4) and where the new faces are stored.
- **The half that keeps the face** at each corner cut: the triangle at the removed vert
  (§5.1). The canonical comparison does not show it. A comparison in storage order does.

Strong A/B cases to cover (building on the fixtures in
`bmesh-compat-tests/src/fixtures.rs`):

- **Whole-mesh single step on a `4 × 4` grid.** The `grid_n_faces(4)`
  fixture (5×5 verts) with every vert tagged and `iterations = 1`. Pins
  the **measured** §5.2 result: 25 V / 40 E / 16 F →
  **16 V / 28 E / 13 F** (8 triangles + 5 quads), one independent class
  removed. This is the headline core case and the scaffold landed for
  this row (`unsubdivide_grid4_whole_mesh_one_step`).

- **Two steps converge.** The same grid with `iterations = 2`. Pins §5.3:
  the second step removes two more verts to **14 V / 25 E / 12 F**
  (10 triangles + 2 quads), and a third step finds nothing to remove.

- **Iterations past convergence are a no-op.** The same grid with a large
  `iterations` (≥ 3). Pins the §5.3 early termination: the result equals
  the two-step converged grid (14 V / 25 E / 12 F), unchanged by the
  excess steps.

- **Boundary-rim verts.** A grid where the removed class includes rim
  midpoint verts (the boundary-tee shape, §3). Pins that the boundary-fan
  join + edge-collapse removes a rim midpoint cleanly, leaving the coarse
  rim edge whole.

- **Triangulated fan (irregular, §7.1).** The `triangulated_fan(6)`
  fixture (7 V / 12 E / 6 F, all triangles), whole mesh tagged,
  `iterations = 1`. Pins the measured §7.1 result **4 V / 6 E / 3 F**
  (three triangles): the all-triangle output confirms there is no quad
  pre-pass remnant to leave behind, and the count delta is the
  eligibility-thinned fan coarsening, not the grid's "one class" rule.
  Landed as `unsubdivide_tri_fan6_whole_mesh_one_step`.

- **Mixed n-gon region (irregular, §7.2).** The `mixed_ngon_patch`
  fixture (9 V / 13 E / 5 F — 2 tris + 2 quads + 1 pentagon), whole mesh
  tagged, `iterations = 1`. Pins the measured §7.2 result
  **6 V / 10 E / 5 F** (five triangles): the histogram flips
  `{tri:2, quad:2, pent:1}` → `{tri:5}` at unchanged face count as the
  pre-pass re-triangulates the welded neighbourhood. Landed as
  `unsubdivide_mixed_ngon_whole_mesh_one_step`.
