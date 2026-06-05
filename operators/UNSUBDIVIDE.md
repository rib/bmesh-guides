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
other vertex. The actual per-vertex surgery is the same fan-merge the
dissolve family uses ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)): each
chosen vertex's surrounding faces are joined into one. So unsubdivide is
a *composition* of a parity-selection pass (which verts to remove) over
the vertex-dissolve fan-merge (how to remove each one).

For the per-vertex fan-merge this operator leans on, see
[`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §2 / §6 (the manifold-fan join)
and the single-vertex dissolve / edge-collapse Euler operators it stands
on ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8;
`BM_vert_dissolve`, `BM_vert_collapse_edge`, and the face-split
`BM_face_split` used by the n-gon pre-pass). For the disk-cycle walk
that classifies the topology around a vertex, see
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
arbitrary first seed (§4). The two classes are adjacent (every `a`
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

The flood fill picks whichever class does not contain the arbitrary first
seed; on a symmetric grid the two seed choices are mirror images of each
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
operator also rejects a shape if dissolving it would create a face that
**already exists** — i.e. if the ring of the vert's neighbours already
bounds a face, joining the fan would duplicate it; that vert is kept to
avoid the overlap. (The surrounding faces of an eligible vert need not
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
connected component at a time. Pick any unvisited eligible vert as the
**seed** and colour it *kept* (the seed survives). Then expand outward in
alternating waves: every unvisited eligible neighbour of a *kept* vert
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

---

## 5. The dissolve pass — removing the *removed* class

Once the colouring is done, the operator dissolves every vert the fill
coloured *removed* (§4). Each removal is the dissolve-family fan-merge
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §2 / §6), with an n-gon
pre-pass.

### 5.1 The per-vert surgery

For one *removed* vert `v`, re-confirm its shape (§3) and then:

- **Interior cross / interior tri-fan / boundary tee** (`v` bounds 4, 3,
  or 2 faces). For each surrounding face that is **larger than a
  triangle**, first lay a connecting cut across `v`'s corner of that face
  — a face-split ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §8) joining the two neighbours of `v` on that face — so that the corner
  at `v` becomes a clean triangle that can be peeled off. This is the
  n-gon pre-pass; on a pure quad grid every surrounding face is a quad,
  so each gets one such cut. Then **dissolve `v`**: the fan of faces
  around `v` is joined into a single face, removing `v` and its incident
  spokes ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6 manifold-fan join;
  for the boundary tee, the join consumes the one interior spoke and a
  final edge-collapse removes `v`, exactly as the boundary-fan row of
  [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §3 describes).

- **Wire pair** (`v` has two wire edges, no faces). Collapse the two wire
  edges into one ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §8 edge-collapse), removing `v` and welding its two neighbours into a
  single longer wire edge.

The n-gon pre-pass shapes how the fan welds: cutting each quad's corner
at `v` down to a triangle first means the subsequent fan join sweeps those
corner triangles into the merged face. Because only an independent half of
the detail verts are removed per step (§2), not every pre-pass diagonal is
absorbed cleanly — some survive as triangle edges in the coarsened mesh,
which is why a single step yields the *mix* of triangles and quads
measured in §5.2 rather than a lattice of clean coarse quads. Attribute
handling
follows the dissolve family: the merged face inherits per-face customdata
from one fan face per [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §11, and no
new vertex is created so there is no positional interpolation — the
surviving `o` corners keep their exact coordinates.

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
candidate set sharply (a triangulated grid's interior verts mostly fail
§3), and where a vert *is* removed the fan-merge can either weld a clean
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
      fan, and the center survives by the **two-colour flood-fill parity**
      of §4 — it simply lands in the *kept* colour class while an
      independent rim subset lands in *removed*. (Tagging **only** the rim
      reproduces the full whole-mesh result below, confirming the rim verts
      are the ones dissolved.)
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
hub. For `s = 4` the fill removes **two non-adjacent rim verts** (5 → 3,
the center plus two opposite rim verts surviving), collapsing the fan to
one triangle; for larger `s` an independent checkerboard subset of the
rim goes while the center stays, leaving a coarser triangle fan. The
implementable rule is the same §3–§5 composition — the *counts* differ
from the grid only because eligibility (for `s ≥ 4` the rim verts are
dissolvable boundary tees, while the center is held by flood-fill parity
for `s = 4` and excluded on edge count for `s ≥ 5`) and the rim ring's
parity shape which verts the fill removes.

A **uniformly triangulated grid** (every quad cell cut along one
diagonal) is the instructive opposite extreme. Its interior verts are
either valence-6 (the verts the diagonals pass through) or valence-4
(the others), and **none** of them matches a dissolvable §3 shape on this
diagonalisation: the valence-6 verts have too many spokes, and dissolving
a valence-4 vert here would re-create a face that already exists (the §3
already-bounds-a-face rejection). The measured result is a **complete
no-op** at every `iterations` count:

```
   triangulated_grid(2) :   9 V / 16 E /  8 F  -->  unchanged  (all iterations)
   triangulated_grid(4) :  25 V / 56 E / 32 F  -->  unchanged  (all iterations)
```

This is the honest catalogue answer for a fully-triangulated region:
unsubdivide does nothing, because its eligibility test is tuned to the
grid-vertex shapes (§3) and a clean triangulation presents none of them.
An implementor should expect a triangulated patch to pass through
untouched, not to be "coarsened anyway."

### 7.2 Mixed n-gon regions

A **mixed n-gon region** mixes triangles, quads and larger n-gons around
shared interior verts, so no global bipartite two-colouring exists (the
grid's clean `a`/`b` parity of §2 has no analogue). The operator still
runs the §3–§5 composition vertex-by-vertex: each tagged vert is tested
on its own local radial mix (§3), the eligible subgraph is two-coloured
(§4), and each removed vert's fan is welded with the n-gon pre-pass
(§5.1). What comes out is again **measured**, not derived from a pattern.

On the `mixed_ngon_patch` fixture (9 V / 13 E / 5 F — two triangles, two
quads, one pentagon, sharing interior verts), whole mesh tagged:

```
   iterations = 1 :  9 V / 13 E / 5 F  -->  6 V / 10 E / 5 F   (5 triangles)
   iterations = 2 :  6 V / 10 E / 5 F  -->  4 V /  4 E / 1 F   (single quad)
   iterations ≥ 3 :  4 V /  4 E / 1 F  -->  unchanged          (converged)
```

The first step removes three verts and, crucially, **re-triangulates** the
welded neighbourhood: the pentagon and quads are absorbed into a fan of
five triangles by the §5.1 pre-pass cuts, so the histogram flips from
`{tri:2, quad:2, pent:1}` to `{tri:5}` even though the face *count* is
unchanged at 5. The second step then coarsens that triangle fan down to a
single quad and the operator converges. Tagging only a sub-region (e.g.
the two interior verts `4`,`5`) restricts the coarsening to that
neighbourhood — measured 9/13/5 → 8/11/4 (`{tri:1, quad:3}`), one vert
removed — exactly the §6 partial-scope rule applied to an irregular patch.

The implementable takeaway for a mixed region: there is **no shortcut
formula** for the produced face mix. The correct implementation is the
literal §3–§5 composition; the A/B gate (§8) pins it to the oracle's
measured topology, and an implementation that matches §3 eligibility, §4
colouring and §5 fan-merge reproduces these counts without any
grid-specific special-casing.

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

- **Seed-parity choice.** The flood fill colours whichever class does not
  contain the arbitrary first seed (§4). On a symmetric grid the two seed
  choices are mirror images — which verts survive differs, the result up
  to isomorphism does not. A/B fixtures should use grids where both
  backends' seed selection lands the removed class on the same bipartition
  side, so the canonical comparison sees the *same* survivor set; the
  whole-mesh `grid_n_faces(4)` case does this because both backends drive
  the same `bms_unsubdivide` BMOP and so make the same seed choice. Avoid
  configurations whose two seed parities produce *non-isomorphic* results
  unless both sides' seed order matches.

- **Fan-merge face identity.** Which surrounding face keeps the "original"
  identity after a fan join, and the order the n-gon pre-pass cuts are
  laid, are construction artefacts the canonical comparison tolerates
  (the same tolerance [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §11 and
  [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §8 rely on). What is pinned is
  the *set* of welded faces (the measured mix of triangles and quads,
  §5.2) and the surviving verts' positions.

- **Position exactness.** No vertex is created — every surviving vert
  keeps its exact input coordinate — so the surviving positions are
  bit-stable (up to the canonical position quantum), with no tolerance
  needed for the core.

- **Per-face customdata identity.** A welded face inherits one fan face's
  per-face CD per [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §11. A scaffold
  that decorates the grid with a per-face CD layer only pins that axis if
  `bmesh-compat-tests/src/canonical.rs` captures it; confirm the canonical
  form covers the relevant layer kind before relying on a decorated
  scaffold (the project's canonical-coverage rule).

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
