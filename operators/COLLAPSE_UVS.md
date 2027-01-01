# Collapse UVs

This document describes the **collapse-uvs** operation: BMesh's standalone
"snap each connected UV island to its bounding-box midpoint" tool. Given a set
of input **edges**, collapse-uvs walks the per-loop customdata layers that carry
an interpolation rule (UV layers, colour layers — the *has-math* layers of
[`COLLAPSE.md`](COLLAPSE.md) §6.1), finds the **islands** of corners that a
flood along the input edges gathers (§3), and overwrites every corner of each island
with a single value: the **component-wise midpoint of the island's value range**
(its axis-aligned bounding-box centre). Nothing topological changes — no vertex
moves, no element is created or killed, no edge is relinked, no winding flips,
and no *non-loop* customdata is touched. Only the per-loop values on the
has-math loop layers are rewritten, and only on the corners the input edges pull
into an island.

Collapse-uvs is the **pure customdata** sibling of the `uvs = true` blend that
[`COLLAPSE.md`](COLLAPSE.md) §6 runs as a sub-pass of the vertex-merging
`collapse` operator. They share the **identical** primitive — the loop-data
island flood (§6.2 there) and the component-wise min/max-midpoint snap (§6.3
there). The difference is *framing*, not algorithm:

| | `collapse` with `uvs = true` | collapse-uvs (this op) |
|---|---|---|
| Input slot | `edges` (+ `uvs` bool) | `edges` |
| Runs the UV-island blend | **yes**, as a pre-merge sub-pass | **yes**, as the whole operator |
| Also merges vertices | **yes** (welds the component to a survivor) | **no** — *only* the blend runs |
| Topology after | changed (verts fused, faces re-pointed) | **unchanged** |
| Why the blend runs *before* anything | so the about-to-be-reaped corners can be averaged while they still exist | there is nothing after — the blend *is* the operator |

So collapse-uvs is what you get if you take `collapse`, keep its UV-island
blend, and **delete the weld**. Because the canonical home for the shared
primitive is already [`COLLAPSE.md`](COLLAPSE.md) §6, this document does **not**
restate the flood or the snap in full — it specifies collapse-uvs's own *input
model*, its *all-layers* iteration, and the consequences of running with **no**
topology surgery, and cross-references §6 for the primitive itself.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | an edge element buffer | (required) | The edges whose endpoints stitch corners into islands. Each input edge is **marked**; the island flood conducts across marked edges only (§3). Any edge set: a single edge, a connected run, a disjoint scatter, or every edge in the mesh. |

The operator emits **no output slot**: the per-loop values are edited in place
and there is no new geometry to report.

There is **no** `uvs` flag (collapse-uvs *is* the UV pass, so there is nothing to
gate), **no** direction flag, and **no** layer-index parameter: collapse-uvs
processes **every** has-math per-loop layer (§4), not a single selected one.
This is the headline contrast with the `faces`-driven UV permuting siblings
([`REVERSE_UVS.md`](REVERSE_UVS.md), [`ROTATE_UVS.md`](ROTATE_UVS.md)), which act
on a *single active* layer and take a `faces` slot. Collapse-uvs takes an
**edges** slot and acts on **all** participating loop layers at once.

The operator carries no normal-recompute or multires framework tag: it changes
neither geometry nor winding, so nothing derived needs refreshing.

### 1.1 What the input edges mean

The `edges` slot is **not** a list of corners to snap and **not** a face set.
It decides where the island flood can go (§3). Concretely:

- An edge **in** the input set is a conductor: the flood goes along it inside
  a face, and across it into another face where the corners agree.
- An edge **not** in the input set does not carry the flood from one of its
  ends to the other. It does not separate corners at one vertex: at each end of
  a marked edge, every corner there with an equal value joins, in any face.

Marking an edge does not by itself remove a UV seam on it. Inside one face, the
corners at the two ends of a marked edge go into one island whatever their UVs,
with two exceptions: an earlier flood already took one of them, or the corner
that the edge's loop runs to has a NaN ([`COLLAPSE.md`](COLLAPSE.md) §6.2).
Between the two faces, corners are compared at each end, under the limit of
[`COLLAPSE.md`](COLLAPSE.md) §6.2. For one marked edge `{v0, v1}` between two
faces that run it in opposite directions, as neighbours with consistent winding
do:

| The two faces' UVs | Islands | Result |
|---|---|---|
| agree at both ends | one | all four corners get one midpoint |
| agree at one end only | one | all four corners get one midpoint, so the difference at the other end is removed |
| differ at both ends | two | each face's two corners get that face's midpoint, and the seam stays |

For example, let face 0 have `(0.1, 0.2)` and `(0.5, 0.8)` at the two ends,
and face 1 `(10.1, 10.2)` and `(10.5, 10.8)`. They differ at both ends, so
face 0's corners become `(0.3, 0.5)` and face 1's `(10.3, 10.5)`. Before the
operation the UVs also changed along the edge within each face; that is the
spread it removes.

Marking further edges can change the answer. A connected run of marked edges
gathers every corner that the flood reaches along it into one island, and a
marked boundary edge can bring in a side whose values differ at both ends
([`COLLAPSE.md`](COLLAPSE.md) §6.2).

A loop's *own* edge is the loop's `l.edge` — the edge from `l.vert` to
`l.next.vert`. A loop **seeds** a flood iff its own edge is a marked input edge
(§3). Loops whose own edge is unmarked never seed, though they can be pulled into
an island reached from a seed (the around-the-vertex expansion of
[`COLLAPSE.md`](COLLAPSE.md) §6.2 reaches them through the pivot vertex).

---

## 2. What "collapse" means here — value snap, not topology

The word *collapse* in this operator's name refers to **collapsing a range of
UV values onto a single point**, not to collapsing geometry. Read it as "snap an
island's spread of corner values down to one value". A two-corner island whose
corners carry UVs `A` and `B` collapses both corners to `(A + B) / 2`
component-wise; a four-corner island collapses all four to the centre of their
joint bounding box.

```
   one island, four corners with distinct UVs (u,v):
        (0.0, 0.0)   (0.4, 0.1)   (0.2, 0.5)   (0.1, 0.3)

   component-wise range:
        u in [0.0 .. 0.4]   ->  mid_u = 0.20
        v in [0.0 .. 0.5]   ->  mid_v = 0.25

   after collapse-uvs every corner of the island carries:
        (0.20, 0.25)
```

The midpoint is `(min + max) / 2` **per scalar component independently** — *not*
a mean, *not* a vector norm, *not* "the most central corner". This is the §6.3
snap of [`COLLAPSE.md`](COLLAPSE.md) verbatim; see §6.4 there for a worked
example that distinguishes the midpoint `(0.20, 0.50)` from the mean
`(0.1667, 0.40)` on a three-corner island. Byte colours are halved and cut to
whole bytes before the sum, so they can land below the midpoint (§6.3 there).

The corner **vertices**, **edges**, and **loop cycles** are all unchanged. Each
loop still sits at the same vertex, bounded by the same edges, in the same place
in the same loop cycle. Only the has-math loop layers' *payloads* on island
corners are overwritten. After collapse-uvs the mesh is **topologically
identical** to the input — only some per-loop values changed.

---

## 3. Island identification — the loop-data flood (shared with COLLAPSE.md §6.2)

Collapse-uvs identifies islands with the **same** loop-data island flood that
[`COLLAPSE.md`](COLLAPSE.md) §6.2 specifies in full. The essentials, restated
only as far as needed to fix collapse-uvs's behaviour:

- **Seeding.** A loop `l` seeds an island flood iff its own edge `l.edge` is a
  marked input edge. A global visited-set guarantees each loop is emitted once,
  so each island is flooded exactly once however its loops are first reached.
- **Expansion.** From a loop on a marked edge, the flood looks at every corner
  at both ends of that edge, in every face there, and at the loops on those
  corners' edges. A loop joins if its value at that vertex equals the value
  of the corner the flood came from. A loop that starts at the other end of
  its edge must also be on a marked edge. A loop on a marked boundary edge
  that runs into the vertex joins without a comparison. §6.2 there has the
  exact steps, and the limit within which two values are equal.
- **Per layer, independently.** The flood is re-run per participating layer
  (§4). A corner's UV island and its colour island are computed separately and
  need not coincide.

One run of marked edges can therefore have several islands in one layer. The
two sides of a marked edge that is a UV seam stay apart when their UVs differ
at both of its ends, and each is snapped to its own midpoint (§1.1).

> **Primitive loopmesh will need.** Exactly the §6.2 loop-island flood helper —
> parameterised by the marked-edge mask, the layer offset, and the layer's
> equals predicate, with a global visited-set. Collapse-uvs reuses it unchanged;
> the only difference from `collapse`'s use is that collapse-uvs runs it for
> **every** participating layer (§4) rather than as a sub-step of a merge.

---

## 4. Layer selection — every has-math loop layer, not just the active one

This is collapse-uvs's defining difference from the `faces`-driven UV operators.
Where [`REVERSE_UVS.md`](REVERSE_UVS.md) / [`ROTATE_UVS.md`](ROTATE_UVS.md) act
on the **single active** UV layer, collapse-uvs processes **every per-loop layer
that satisfies the has-math predicate** — the same predicate of
[`COLLAPSE.md`](COLLAPSE.md) §6.1:

- **Float2** UV layers — participate (the common case). *All* UV layers, not
  just the active one: a mesh with two UV layers has *both* collapsed, each with
  its own independent island flood.
- **Color** (float RGBA) and **byte colour** (8-bit RGBA) layers — participate.
  Collapse-uvs snaps colour islands by the same component-wise midpoint over the
  four channels, with the byte arithmetic of §6.3 there for byte colour.
- **Float (scalar)**, **Float3**, legacy non-math UV maps, ints/bools/strings —
  **skipped** entirely (they interpolate, or not, but carry no equals/min-max —
  see §6.1 there). Left byte-for-byte untouched.

The operator iterates its loop-domain layers in registration order and runs the
flood-and-snap (§3, §6.3) on each participating one. **There is no "active
layer" concept here** — every qualifying layer is collapsed, independently.

### 4.1 Early-out when nothing participates

Before doing any work the operator checks whether **any** per-loop layer is
has-math. If none is — a mesh with no UV and no colour loop layer, or one whose
only loop layers are scalar/Float3 — collapse-uvs **returns immediately** and is
a no-op. It does not error and creates no layer. This is the same has-math
early-out the `collapse` blend takes (§6.1 there, "`uvs = true` on a mesh with
no interpolating loop layers").

If at least one layer participates, the operator marks the input edges and runs
the per-layer pass; the early-out is purely the all-layers-skipped fast path.

---

## 5. Algorithm, end to end

```rust
fn collapse_uvs(mesh: &mut Mesh, params: CollapseUvsParams) {
    // 5.0 Early-out: nothing to do if no per-loop layer is has-math (§4.1).
    if !mesh.loop_layers().any(|layer| layer_is_has_math(layer.cd_type)) {
        return;
    }

    // 5.1 Mark the input edges as conductors for the island flood (§1.1, §3).
    let marked: EdgeMask = params.edges.iter().copied().collect();

    // 5.2 For every participating per-loop layer, flood-and-snap independently.
    for layer in mesh.loop_layers().filter(|l| layer_is_has_math(l.cd_type)) {
        // Seed at every loop whose own edge is a marked input edge; flood by the
        // steps of §6.2; snap each island by §6.3 before looking for the next
        // seed. One visited-set serves the whole layer.
        let mut visited = LoopSet::new();
        for face in mesh.faces() {
            for l in mesh.loops_of_face(face) {
                if marked.contains(mesh.loop_edge(l)) && !visited.contains(l) {
                    let island = flood_loop_island(mesh, l, &marked, layer, &mut visited); // §3 / §6.2
                    snap_island_to_bbox_midpoint(mesh, &island, layer);                    // §6.3
                }
            }
        }
    }
}
```

The operator introduces **no Euler operator** and performs **no topological
change**. Some load-bearing properties:

- **Topology-invariant.** Vertex positions, edges, loop cycles, winding,
  normals, and all non-loop customdata are unchanged. A topology-only canonical
  form sees collapse-uvs as a **no-op** — it pins nothing about the operator
  (§7.1).
- **Per-layer independence.** Each participating layer is flooded and snapped on
  its own; the UV result never depends on the colour layer's values and vice
  versa.
- **Order-independence of the result.** The snap depends only on the min and max
  per component over an island, so the value every island lands on is
  independent of the order its loops were visited (the flood order does not
  change the bounding box). Two implementations that flood in different orders
  reach the same per-island midpoint. The exception is an island with a NaN in a
  UV, where only the values gathered after the last NaN count
  ([`COLLAPSE.md`](COLLAPSE.md) §6.3, with the order in §6.2). The order of the
  seeds can matter, because a later flood compares values that an earlier snap
  may have changed ([`COLLAPSE.md`](COLLAPSE.md) §6.2).
- **A second run can change the values again.** It reads the values of the
  first run, by the same rules:
  - Byte colour: each odd channel goes down by one, because both halves drop
    their fraction ([`COLLAPSE.md`](COLLAPSE.md) §6.3). A first result of
    `(5, 11, 225, 127)` becomes `(4, 10, 224, 126)`. If the islands
    stay the same, a third run changes nothing more. A lowered value can also
    become equal to a neighbouring corner's, and then the islands join on the
    next run.
  - UV and float colour: an island whose corners share one value keeps it,
    except for a float-colour component that is not positive. A negative one is
    halved again, and a 0 stays within about `1.2e-38` of 0 (§6.3 there). Two
    islands that touch and whose midpoints are now within the limit of §6.2
    join, and move to a common midpoint.

### 5.1 Why it must run as one snap per island, not per edge

A naïve "for each marked edge, average its two straddling corners" implementation
diverges the moment an island spans **three or more** corners: pairwise edge
averages would land each corner on a *different* value (and depend on edge
order), whereas the island snap lands **every** corner of the island on the
**one** bounding-box midpoint. The whole island must be gathered first (§3),
then snapped once (§6.3). This is the same per-island-not-per-edge subtlety
[`COLLAPSE.md`](COLLAPSE.md) §6.2/§6.3 calls out for the merge blend, and it is
the row a naïve implementation gets wrong.

---

## 6. Equivalence and testing

Two collapse-uvs implementations are compatible if, for every input edge set,
the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) with the participating loop
layers captured** and matching per corner. The observable contract:

- **Topology / counts** — *unchanged*. Same verts, edges, loops, faces; same
  winding; same normals. A topology-only canonical form sees collapse-uvs as a
  **no-op** (§7.1).
- **Each participating loop layer** — every island's corners carry the island's
  component-wise bounding-box midpoint (§2 / §6.3 there). Pinned **only if the
  canonical form captures per-loop values** for that layer (§7.1).
- **Non-participating loop layers and all non-loop customdata** — unchanged in
  value (§4).

### 6.1 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`, decorating each with
`with_loop_uv` (and, where relevant, `with_loop_color`):

- **Two quads, shared edge, like-valued seam → one island (headline).** A
  `two_quads_shared_edge` whose two faces' corners at the shared edge `{1, 2}`
  carry the *same* UV on both sides (so the seam is coherent) but the four island
  corners carry a *spread* of distinct UVs. Marking the shared edge floods both
  faces' like-valued corners into one island and snaps them to the bounding-box
  midpoint. The UV-capturing canonical form pins exactly that midpoint — and
  distinguishes it from a mean (§5.1).

- **No-op contrast — topology unchanged.** The same collapsed mesh's *topology*
  (compared without the UV layer) is isomorphic to the untouched input:
  collapse-uvs changes no incidence. Pins that the signal comes from the loop
  layer, not from any structural change.

- **Seam preserved — two islands, snapped separately (real pin).** A
  `two_quads_shared_edge` whose two faces carry **different** UVs at both ends of
  the shared edge (§1.1). Marking the shared edge keeps the two sides as two
  islands (§3, value-equality gate) and snaps each to *its own* side's midpoint;
  the seam survives. A regression that welds the seam (one island over both
  sides) lands a single midpoint on all corners and diverges here.

- **No marked edge, no flood (contrast).** The same like-valued
  fixture run with the shared edge **not** in the input set. With no marked edge
  the flood never seeds across it, the two faces stay independent, and (absent
  any within-face marked edge) nothing snaps. Pins that the input-edge set, not
  mere adjacency, drives the flood (§1.1). The contrast partner to the headline.

- **All UV layers collapsed, not just the active one (real pin).** With **two**
  UV layers present (`quad_two_uv_layers`), collapse-uvs floods and snaps
  **both** — unlike the `faces`-driven siblings, which touch only the active
  layer (§4). The layer-aware canonical compare captures both layers; a
  regression that collapsed only the first (or only the "active") layer diverges
  the second layer's captured values.

- **Colour layer collapsed too (real pin).** A fixture decorated with a per-loop
  `Color` (RGBA) layer alongside its UVs: collapse-uvs snaps the colour island
  by the same component-wise midpoint over four channels (§4). Pins that the
  participation predicate admits colour, not only UV.

- **No has-math loop layer — no-op (documented).** On a fixture with no UV and
  no colour loop layer (only topology, or only a scalar/Float3 loop layer),
  collapse-uvs is a no-op (§4.1): the early-out fires, nothing is snapped, no
  layer is created. A topology-only no-op check; documents the absent-layer
  branch.

- **Two runs.** On the UVs of the headline case a second run with the same edges
  changes nothing. On a byte-colour layer whose first result has an odd
  channel, it lowers that channel by one (§5). Compare after each run.

### 6.2 Canonical-form coverage note — loop-layer capture is mandatory

Collapse-uvs is a **no-op under a topology-only canonical form**: it changes no
incidence, no winding, no normal. A scaffold that compares only topology pins
**nothing** — an implementation that correctly snaps and one that does nothing
produce topologically identical meshes. To pin collapse-uvs meaningfully the
canonical form **must capture the participating loop layers' per-loop values**,
via the layer-aware snapshot (`from_*_with_layers` with a `Loop`-domain `Float2`
spec for each UV layer, `Color` for each colour layer). The harness already
canonicalises per-loop CD layers in canonical face-cycle order — collapse-uvs is
therefore harness-observable, *if* the participating layers are included in the
captured specs. The same coverage rule the `collapse` `uvs = true` rows follow
(§6 there) applies here, since the captured value is the identical snapped
midpoint.

**Fixtures must seed a genuine value spread on each island.** If an island's
corners already share one value, its bounding box is a point and the snap of a
UV is a no-op — a correct collapse and a do-nothing implementation are indistinguishable
on that island (a false pass). Every value-pinning scaffold above seeds **a
spread of distinct corner values within the island** so the midpoint genuinely
differs from each corner's original value, and (for the seam case) seeds
**different values across the seam** so the two-island behaviour is observable.

---

## 7. Edge cases

- **Single marked edge, coherent corners.** Floods the like-valued corners its
  two endpoints reach into one island and snaps them; the minimal observable
  case.
- **Connected run of marked edges.** Floods every corner that §3 reaches along the
  run into one island (across all conducting edges) and snaps once — *not*
  several pairwise edge averages (§5.1).
- **UV seam across a marked edge.** If the sides differ at both ends they stay
  two islands and the seam is preserved; if they agree at one end they are one
  island and it is not (§1.1).
- **Multiple UV / colour layers.** Each participating layer is flooded and
  snapped independently (§4); all are collapsed, not just the active/first one.
- **No has-math loop layer.** Whole-operator no-op via the early-out (§4.1) — no
  error, no layer created.
- **Non-participating loop layers (scalar Float, Float3, legacy UV).** Left
  untouched — only has-math layers are snapped (§4).
- **Single-corner island.** The corner's value is its own min and max. A UV keeps
  its value. An odd byte goes down by one, and a negative float-colour
  component is halved ([`COLLAPSE.md`](COLLAPSE.md) §6.3).
- **Loop / wire elements in input.** The input slot is an **edge** buffer; a
  wire edge with no incident loops conducts nothing (no loops seed from it) and
  contributes no island. A loose vertex cannot appear in an edge buffer.
- **Empty input.** No edges marked — no seed loops — a no-op.
- **Double application.** A second run lowers odd bytes by one and can join
  islands that the first run brought close together (§5).

### 7.1 Topology-invariance and the no-op-under-topology framing

Because collapse-uvs runs **no** Euler operator and moves **no** geometry, the
*entire* observable effect lives in the participating loop layers. Restating the
two halves of the equivalence contract for emphasis:

- Compared **without** the loop layers, the post-collapse mesh is isomorphic to
  the input — collapse-uvs is invisible. (This is the §6.1 "no-op contrast"
  pin.)
- Compared **with** the participating loop layers captured, each island's
  corners carry the bounding-box midpoint — collapse-uvs is observable. (This is
  every value-pinning case in §6.1.)

A scaffold that omits the loop-layer capture pins the *former* and misses the
*latter*, i.e. pins nothing about the operator. Capturing the loop layers is the
hard prerequisite (§6.2).

---

## 8. Relationship to neighbouring operators

- **`collapse` with `uvs = true`** ([`COLLAPSE.md`](COLLAPSE.md) §6) is the
  vertex-merging sibling that runs collapse-uvs's *exact* island-flood-and-snap
  primitive as a **pre-merge sub-pass**, then welds the component down to a
  survivor. Collapse-uvs is "that sub-pass, standalone, with the weld removed":
  same flood (§6.2 there), same snap (§6.3 there), but **no** topology change.
  The single canonical home for the shared flood/snap primitive is
  [`COLLAPSE.md`](COLLAPSE.md) §6; this document specifies only the standalone
  operator's input model, all-layers iteration, and topology-invariance.

- **`dissolve_degenerate`** ([`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md)
  §5.2) reaches collapse-uvs *transitively*: it composes `collapse` with
  `uvs = true`, which runs the same primitive at every collapse site. Both
  operators therefore depend on §6's exactness.

- **reverse-uvs / rotate-uvs** ([`REVERSE_UVS.md`](REVERSE_UVS.md),
  [`ROTATE_UVS.md`](ROTATE_UVS.md)) are the *permuting* loop-CD operators to
  contrast against (§1, §4): they take a **`faces`** slot, act on a **single
  active** UV layer, and **permute** the per-corner values (reflect / cycle)
  without changing any value. Collapse-uvs takes an **`edges`** slot, acts on
  **every** has-math loop layer, and **overwrites** corners with a *new* value
  (the island midpoint) — it is lossy where the permuting operators are
  bijective. The three together cover the loop-CD-editing operator family:
  permute (reverse/rotate) versus snap (collapse-uvs).
