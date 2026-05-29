# Collapse

This document describes the **collapse** operation: the
*connected-selection vertex-merge* operator. Its caller-facing job is
the one its name suggests — "collapse these edges" — but the surgery it
actually performs is broader than a per-edge pinch. Collapse takes a set
of input edges, groups them into **connected components** (vertex
shells), and fuses *every vertex in a component down to a single
survivor* parked at the component's centroid. A lone input edge is the
smallest such component (two verts → one); a connected run of input
edges is one component however long the run; a branching cluster of
input edges is still one component.

Collapse is the operator the dissolve-degenerate cleanup composes for
its short-edge and ear-clip batches (see
[`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md) §5.3 / §7, the two
batched `collapse` invocations); this document is the canonical home for
the algorithm those sections refer to. It is also a close cousin of [`POINTMERGE.md`](POINTMERGE.md) and
[`WELD_VERTS.md`](WELD_VERTS.md): all three end by handing a
`targetmap` to weld-verts and letting that operator perform the actual
topology rewrite. Where pointmerge fuses *one* caller-named set to *one*
caller-supplied point, and weld-verts applies an *arbitrary*
caller-supplied map, collapse *derives* its map from the connectivity of
an input **edge** set — one survivor and one centroid **per connected
component**.

In the operator taxonomy collapse is a **destructive
connectivity-driven merge**: the caller names edges, the operator floods
each edge's connected shell, and every shell becomes a single vertex.
The operator makes no geometric decision (no distance test, no angle
test); the *only* geometry it computes is each component's centroid,
which is where that component's survivor lands.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The edges whose endpoints are to be merged. The set seeds the connected-component flood (§3): every vertex reachable from an input edge by walking only *other input edges* ends up in the same component and fuses to one survivor. An edge not in the set is invisible to the flood. |
| `uvs` | bool | `false` | When set, per-loop customdata that carries an interpolation rule (UVs, vertex colours) is **blended to the component centroid in UV/colour space** *before* the topology merge, via the companion `collapse_uvs` pass (§6). When clear, no customdata blend runs and the loop customdata that survives is whatever weld-verts copies through unchanged. |

The operator declares **no output slot**. Its only visible effect is the
mutated mesh: every input-edge shell reduced to a single vertex at its
centroid, with incident edges and faces rewritten (and any degenerate
faces reaped) by the weld it delegates to.

### 1.1 What the input set means

The input is an **edge** set, not a vertex set, and this is
load-bearing. The connected-component flood (§3) walks the *vertex
shell* of each input edge but steps only across **other input edges** —
so two input edges sharing a vertex are in the same component, but an
input edge and a *non-input* edge sharing a vertex are not connected for
flooding purposes. The caller scopes the merge by choosing which edges
go in the set; edges left out neither merge nor conduct the flood.

A single input edge is therefore the minimal collapse: a component of
exactly two verts, fused to their midpoint. This is the case
[`WELD_VERTS.md`](WELD_VERTS.md) §11 calls "the smallest possible weld"
and that [`POINTMERGE.md`](POINTMERGE.md) §5 covers under "two input
verts joined by an edge" — here reached through the edge-set door rather
than the vertex-set door, and landing at the *centroid* rather than at a
caller-supplied point.

---

## 2. The structural picture

The simplest case: one input edge between two regular faces.

```
   before (input set = { e }):           after:

   +-------+-------+                      +------+------+
   |       |       |                      |      |      |
   |  f_a  e  f_b  |          -->         | f_a  |  f_b |
   |       |       |                      | tri  |  tri |
   +--v0---+--v1---+                      +-----v_m-----+

   e = {v0, v1} is the lone input edge.   v0 and v1 fuse to v_m at the
                                          midpoint of {v0, v1}; f_a and
                                          f_b each lose a corner and (if
                                          they were quads) become tris.
```

The shared edge is drawn schematically end-on: only its two endpoints
`v0` and `v1` are the input-edge endpoints that fuse. The two top
corners belong to the *outer* boundary of `f_a` / `f_b`, are not part of
the input edge, and stay put — they are not labelled because nothing
happens to them.

`v0` and `v1` are the whole connected component; their centroid is the
edge midpoint; both map onto a single survivor at that midpoint. The two
incident faces each had the edge as one side; after the merge each
visits the survivor where it used to visit two distinct corners, so each
loses a corner. A quad becomes a triangle; a triangle whose two
remaining corners now coincide drops below three distinct corners and is
reaped entirely (the degenerate-face contract inherited from weld-verts,
[`WELD_VERTS.md`](WELD_VERTS.md) §5.2).

A longer component — a chain or a cluster of input edges — collapses the
same way but to *one* point for the whole component:

```
   before (input set = { e0, e1, e2 }):        after:

     v0 --e0-- v1 --e1-- v2 --e2-- v3            v_m   (single survivor)

   four verts, three input edges, all in        all four verts fuse to
   one connected component.                      the centroid of
                                                 {v0, v1, v2, v3}.
```

All four verts are one component (each input edge connects to the next
through a shared vertex), so the centroid is the average of all four
positions and a single survivor lands there. This is *not* three
independent pairwise collapses to three different midpoints — it is one
component, one centroid, one survivor.

The per-element delta is best stated per component. For a component with
`k` vertices and any number of input edges among them:

- **−(k − 1) verts** — the component's `k` verts fuse to one survivor.
- **edges** — every input edge inside the component collapses to zero
  length and is removed; every edge from a component vert to an
  *outside* vert is re-pointed onto the survivor (and merges away if the
  survivor already had that edge), exactly as in
  [`WELD_VERTS.md`](WELD_VERTS.md) §5.1.
- **faces** — any face all of whose surviving corners collapse below
  three distinct verts is reaped; the rest are rebuilt around the
  survivor.

Two disjoint components produce two survivors, each at its own
centroid; the components do not interact.

---

## 3. Algorithm overview

Collapse runs four phases:

1. **Optional UV blend (§6).** If `uvs` is set, run the `collapse_uvs`
   pass first: for every per-loop customdata layer that has an
   interpolation rule, walk each connected *loop-data island* across the
   input edges and snap every loop's value in that layer to the island's
   centroid value. This happens *before* the topology surgery so the
   loops still exist to be averaged.
2. **Mark the input edges.** Flag every edge of the input set with
   a transient mark so the component flood (§5) can recognise them.
3. **Per-component flood and survivor pick (§4, §5).** Iterate the
   mesh edges. For each marked edge not yet consumed by an earlier
   flood, walk its **vertex shell over marked edges** to gather the
   whole connected component: accumulate the sum of every endpoint
   position (counting each edge's two endpoints), pick the survivor, and
   add a `(source → survivor)` entry to a weld targetmap for every
   non-survivor vert in the component. Snap every component vert's
   position to the centroid.
4. **Delegate to weld-verts.** Hand the assembled targetmap to
   weld-verts ([`WELD_VERTS.md`](WELD_VERTS.md)) and let it perform the
   edge/face rewrite, the degenerate-face reap, and the deferred delete.

The operator does **not** iterate to a fixed point and does **not** make
geometric decisions. It is a connectivity flood plus a centroid average
plus a delegated weld.

The connected-component walk is the operator's one genuinely distinctive
step; everything after it is weld-verts'. The walk is a vertex-shell
flood masked to the input-edge set — see §5.

---

## 4. Survivor and centroid rules

These two rules are the entirety of collapse's per-component policy.

### 4.1 The centroid

For a component, accumulate **each input edge's two endpoint positions**
and divide by the count of endpoints accumulated. Note this is a sum
over *edges' endpoints*, not over distinct verts: a vertex shared by two
input edges in the component contributes its position **twice** (once
per incident input edge). The centroid is therefore an
*edge-endpoint-weighted* average, not a plain vertex average — a vertex
with more incident input edges pulls the centroid toward itself more
strongly.

```
   component with verts {v0, v1, v2} and input edges
   e0 = {v0, v1}, e1 = {v1, v2}:

   sum = v0 + v1   (from e0)
       + v1 + v2   (from e1)
   count = 4
   centroid = (v0 + 2*v1 + v2) / 4     # v1 counted twice

   v1 (the shared, higher-valence vert) is weighted double.
```

Every vertex in the component is then moved to this centroid *before*
the weld, so the survivor sits exactly there and the non-survivors
(about to be deleted) are coincident with it at delete time.

### 4.2 The survivor

The survivor is **the first endpoint of the *last* edge the component's
flood yields**. The flood (§5) accumulates its component's edges onto a
stack as it walks; once the whole component is gathered, the survivor is
read from the edge on top of that stack — i.e. the most recently visited
edge — taking the first of its two endpoints (in the same iteration
order [`POINTMERGE.md`](POINTMERGE.md) §3 uses: "the first vert in the
input set's iteration order", here applied to the last-visited edge's
endpoint pair). Every other vertex in the component maps onto this
survivor in the weld targetmap.

> **Why "last", not "lower-indexed".** The survivor is *not* chosen by
> vertex index — it is whichever endpoint the flood happens to reach
> last. Earlier descriptions that called it "the lower-indexed vert" were
> imprecise; the engine reads the survivor off the flood stack's top, so
> its identity tracks the *flood order*, not the index ordering. Because
> the survivor's position is forced to the centroid (below), index-based
> phrasing happens to be harmless when only position is compared — but it
> is wrong as a description of *identity*, which is what survivor choice
> actually governs.

The survivor's *position* is the centroid (§4.1), so survivor position
is order-independent. The survivor's **identity** — which mesh handle
persists, which per-vert customdata and header flags it keeps — depends
on which edge the flood reaches last and which of that edge's two
endpoints is taken first. This is an **order-dependent contract** in the
same sense as [`POINTMERGE.md`](POINTMERGE.md) §3: a parity
implementation must walk the input edges in the same order, and read the
survivor off the same end of the walk, to keep the same survivor
identity. Survivor *position* and the *topology* outcome are
order-independent; survivor *identity* is not. See §9 for which axes are
observable.

Each non-survivor vertex is entered into the targetmap exactly once,
even when the flood reaches it along two distinct paths within the same
component. The implementation tracks which verts have already been
mapped (a transient per-vertex tag) and inserts a `(source → survivor)`
entry only the first time it encounters a given non-survivor vertex.

---

## 5. The connected-component flood

The flood is a **vertex-shell walk masked to the input-edge set**. Seeded
at one endpoint of a marked edge, it visits every edge reachable by
repeatedly stepping from a vertex to its other incident *marked* edges,
and from those edges to their far endpoints. The walk yields edges; the
component is the set of all vertices appearing as an endpoint of any
yielded edge.

```
   input set marked with • ; flood seeded at v0 of e0:

        v0 •e0• v1 •e1• v2          all three edges marked → one
                 •                  component { v0, v1, v2, v3 }.
                 e2
                 •
                 v3

   A non-input edge incident to any of these verts is NOT stepped
   across — it is invisible to the flood — so it neither extends the
   component nor merges. Its far vertex stays put and its connection to
   the (now-merged) survivor is re-pointed by the weld (§5 of
   WELD_VERTS.md), not by the flood.
```

Properties of the flood worth stating precisely:

- **It is masked to the input set.** Only marked (input) edges conduct.
  This is what makes the *edge* set — not the vertex set — the unit of
  scoping: a vertex incident to one input edge and three non-input edges
  is in the input edge's component, but the three non-input edges do not
  pull their far verts in.
- **A branch is one component.** A vertex with three incident input
  edges floods all three branches into a single component; the result is
  one survivor, not one-per-branch.
- **Each component is flooded once.** The mesh-edge iteration that seeds
  floods skips edges already consumed by an earlier component's flood
  (the per-vertex tag and the walker's own visited-set prevent
  re-seeding), so each connected component is processed exactly once
  regardless of which of its edges the outer iteration reaches first.
- **Output is component-order-independent.** Two implementations that
  seed components in a different order, or flood a component's edges in a
  different order, produce the same final mesh (same survivors-by-
  position, same centroids, same weld targetmap up to survivor-identity
  within each component — see §9).

---

## 6. The `uvs` customdata blend

When `uvs` is set, a companion pass runs *before* the topology surgery
and blends per-loop customdata that carries an interpolation rule (UV
layers, vertex-colour layers — any per-loop layer the customdata system
marks as "has math"). Layers without an interpolation rule are left
untouched.

The blend is a **loop-data island** flood, structurally parallel to the
vertex-shell flood of §5 but walking *loops* rather than verts: starting
from a loop on an input edge, it gathers every loop connected to it
across the marked edges within one customdata layer, computes the
**midpoint of that island's value range** (the average of the
per-island min and max for the layer), and snaps every loop in the
island to that midpoint value.

The salient facts for a parity implementation:

- The blend runs **per interpolating layer**, independently. Each UV
  layer, each colour layer, blends within its own island flood.
- It runs **before** the weld, so the loops still exist. After the weld
  reaps loops at collapsed corners, the *surviving* loops already carry
  the blended value.
- It is a **min/max midpoint**, not a true average of every loop value.
  For a two-loop island this coincides with the average; for larger
  islands it is the centre of the bounding range, which a parity
  implementation must match rather than substituting a mean.
- With `uvs` **clear**, none of this runs; the loop customdata that
  survives is whatever weld-verts copies through from the original
  loops unchanged ([`WELD_VERTS.md`](WELD_VERTS.md) §5.4).

The dissolve-degenerate cleanup always passes `uvs = true`
([`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md) §5.2) because its
intent is a clean post-cleanup mesh with coherent UVs; callers wanting a
topology-only collapse leave `uvs` clear.

---

## 7. Edge cases

Cases worth calling out because they are easy to get wrong:

- **Empty `edges` input.** No edge is marked; the flood seeds nothing;
  the weld targetmap is empty; the weld is a no-op. The mesh is
  unchanged. (Collapse never inspects geometry, so it cannot "find"
  anything to collapse without an input edge.)

- **A single edge between two regular quads.** The two endpoints are one
  component; they fuse to the midpoint; both quads lose a corner and
  become triangles. Net delta `−1 V, −1 E, 0 F` (assuming neither quad
  degenerated). This is the headline case and the structural picture of
  §2.

- **A connected chain of `k` input edges (`k + 1` verts in a line).**
  All `k + 1` verts are one component; they fuse to the
  edge-endpoint-weighted centroid (§4.1; interior chain verts are
  counted twice, the two ends once each); a single survivor remains. Net
  delta `−k V, −k E` plus whatever faces along the chain degenerated.
  This is the case [`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md) §8
  ("A chain of two sub-tolerance edges in a row") delegates here.

- **A triangle all three of whose edges are in the input set.** The
  three verts are one component; they fuse to the triangle's
  (edge-weighted) centroid; the face's three corners all become the
  survivor, so it drops below three distinct corners and is reaped. Net
  delta `−2 V, −3 E, −1 F` — the whole triangle becomes a point.

- **A wire edge (radial cycle empty) in the input set.** The flood and
  the weld treat it like any other edge: its two endpoints fuse to their
  midpoint, the wire edge collapses to zero length and is removed. No
  face is involved. A wire *chain* in the input set floods to one
  component and collapses to a single vert exactly as a face-bounded
  chain does. (This is the case [`WELD_VERTS.md`](WELD_VERTS.md) §7
  "wire edge whose endpoint is welded" reaches from the edge side.)

- **A non-manifold edge (radial cycle length 3 or more) in the input
  set.** The flood marks and walks it like any other edge; the weld
  re-points *every* incident face's corner onto the survivor
  independently ([`WELD_VERTS.md`](WELD_VERTS.md) §7, non-manifold
  path). All faces meeting at the collapsed edge lose a corner; those
  that degenerate are reaped, the rest keep the survivor as a corner.
  There is no non-manifold rejection.

- **Two disjoint input edges in separate mesh islands.** Two components,
  two survivors, two centroids; the islands never interact. Output is
  identical to collapsing each separately.

- **An input edge whose two faces are wound oppositely (non-contiguous
  shared edge).** The flood and centroid are winding-agnostic (they read
  only positions and connectivity). The weld re-points each face's
  corner independently regardless of winding; the surviving faces keep
  their own windings. No special handling.

- **A face that becomes self-intersecting or non-planar after the
  collapse.** Collapse runs no planarity or self-intersection check. The
  merge proceeds unconditionally; the resulting face may be non-planar.
  Avoiding degenerate post-collapse geometry is the caller's
  responsibility (the same contract as
  [`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md) §8's
  "self-intersecting after a collapse" note).

- **A face two non-adjacent corners of which are in the same component.**
  This is the non-adjacent self-merge the weld handles by pre-splitting
  the face along the chord before merging
  ([`WELD_VERTS.md`](WELD_VERTS.md) §4). Collapse inherits this
  unchanged: a long-perimeter face that wraps around a collapsing
  component is chorded first so it never becomes a self-touching face.

- **`uvs = true` on a mesh with no interpolating loop layers.** The §6
  pass finds nothing to blend and returns immediately; the result is
  identical to `uvs = false`. The flag only matters when an
  interpolating per-loop layer (a UV or colour layer) is present.

- **`uvs = true` vs `uvs = false`, same topology.** The two differ only
  in the surviving loops' customdata values, never in which elements
  survive. The flag is a customdata knob, not a topology knob — the
  contrast pin for it is a per-loop-layer value comparison, not an
  element-count comparison (§9).

---

## 8. Implementation pseudocode

A whole-of-operator outline. Phases follow §3–§6.

```rust
fn collapse(mesh: &mut Mesh, params: CollapseParams) {
    // §6 — optional per-loop customdata blend, BEFORE the topology merge.
    if params.uvs {
        collapse_uvs(mesh, &params.edges); // per interpolating layer, island midpoint
    }

    // Phase 2 (§3) — mark the input edges so the flood recognises them.
    for &e in &params.edges {
        set_input_mark(mesh, e);
    }

    let mut targetmap: Map<VertRef, VertRef> = Map::new();

    // Phase 3 (§4, §5) — per-component flood, centroid, survivor.
    for e_seed in iter_all_edges(mesh) {
        if !is_input_marked(mesh, e_seed) {
            continue;
        }
        // Flood e_seed's vertex shell across marked edges only, gathering the
        // whole component and accumulating its edge-endpoint-weighted centroid.
        let mut centroid = Vec3::ZERO;
        let mut endpoint_count = 0;
        let mut component_edges = Vec::new();
        for e in vert_shell_walk_masked(mesh, endpoint0(e_seed), INPUT_MARK) {
            component_edges.push(e);
            centroid += position(mesh, endpoint0(e));
            centroid += position(mesh, endpoint1(e));
            endpoint_count += 2;
        }
        if component_edges.is_empty() {
            continue; // already consumed by an earlier component's flood
        }
        centroid /= endpoint_count as f32;

        // §4.2 — survivor is the first endpoint of the LAST edge the flood
        // yielded (the most recently visited edge in the component).
        let survivor = endpoint0(*component_edges.last().unwrap());

        // Snap every component vert to the centroid, and map each non-survivor
        // vert onto the survivor exactly once (a vert reached by two paths in
        // the same component must be inserted only the first time it is seen).
        let mut already_mapped = VertSet::new();
        for &e in &component_edges {
            for v in [endpoint0(e), endpoint1(e)] {
                set_position(mesh, v, centroid); // §4.1 snap to centroid
                if v != survivor && already_mapped.insert(v) {
                    targetmap.insert(v, survivor);
                }
            }
        }
    }

    // Phase 4 — delegate the actual rewrite to weld-verts.
    weld_verts(mesh, WeldVertsParams { targetmap, use_centroid: false });
}
```

The Euler / BMOP inventory:

- **`collapse_uvs`** (the §6 pass) — a loop-data island flood plus a
  customdata min/max-midpoint snap. Runs only when `uvs` is set, only on
  interpolating layers.
- **vertex-shell flood masked to the input set** (§5) — the one walk
  unique to collapse.
- **weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) — the engine that
  performs the edge/face rewrite, the collapsed-edge removal, the
  degenerate-face reap, and the deferred delete. Collapse runs it with
  `use_centroid = false` because it has *already* placed every vertex at
  the component centroid (§4.1); letting weld-verts recompute a centroid
  would double-average.

Collapse adds no Euler operator of its own. Like pointmerge and
remove-doubles it is a *map builder* in front of weld-verts; its
contribution is the connectivity flood and the edge-endpoint-weighted
centroid.

---

## 9. Equivalence and testing

Collapse's observable output is a **mesh**, so two implementations are
compatible iff, for every (`edges`, `uvs`) and input mesh, the
post-operator meshes are **isomorphic** per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md), modulo:

- **Survivor identity / handle reuse.** §4.2 keeps the first endpoint of
  the *last* flooded edge as the survivor; an implementation that keeps a
  different component vertex produces an isomorphic mesh with a different
  handle and different surviving per-vert customdata. The canonical
  comparison ignores handles and indices, so survivor *identity* is not
  observable through topology + position alone. A survivor-identity pin
  needs the canonical form to capture per-vert customdata (or an
  explicit read-back). The topology and survivor *position* axes are the
  primary contract and are always observable.

- **Component-flood order.** §5's flood may seed components and walk a
  component's edges in different orders across implementations; the
  final mesh is order-independent on the topology + position axes.

- **Centroid float tolerance.** The edge-endpoint-weighted centroid
  (§4.1) is a float average; two implementations agree within the
  position-quantisation epsilon of the canonical comparison.

- **`uvs` per-loop blend.** The `uvs = true` blend (§6) is observable
  only when the test captures the per-loop customdata layer (UVs /
  colours) and the canonical form compares it. When the canonical form
  is topology + position only, the `uvs` axis is the natural follow-up,
  not the first pin — the topology outcome is identical with `uvs` on or
  off (§7).

> **Canonical-form coverage caveat.** The strongest collapse pins are
> topology + survivor position, both captured by the standard
> [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) canonical form. The
> `uvs`-blend pin distinguishes "loops blended" from "loops copied
> through" and needs the canonical form to capture the per-loop UV
> layer (the harness's `*_with_layers` capture does this); without that
> capture the `uvs` row pins only that the topology is unchanged by the
> flag, which is itself part of the contract.

Strong A/B cases to cover (building on
`bmesh-compat-tests/src/fixtures.rs`):

- **Single-edge collapse on a two-quad strip.** Input set = the shared
  edge of `two_quads_shared_edge`. The two endpoints fuse to the
  shared edge's midpoint; both quads become triangles. Pins the
  headline §2 case and the single-component / two-vert path.

- **Multi-edge connected chain → single survivor.** A `coplanar_strip`
  or a purpose-built collinear chain whose interior edges are all in
  the input set: the whole chain floods to one component and collapses
  to a single survivor at the edge-weighted centroid. Pins the §5
  flood-as-one-component contract (this is the case a naive
  per-edge-pairwise implementation would get wrong — it would produce
  several midpoints instead of one centroid).

- **Branching cluster → single survivor.** An input edge set forming a
  Y or a star at one vertex (e.g. the four edges incident to the centre
  vertex of `grid_3x3`): all branches flood into one component, one
  survivor. Pins that a branch is *not* several components.

- **`uvs = true` blends loop customdata (with the contrast pin).** A
  `two_quads_shared_edge` (or strip) decorated with a distinct per-loop
  UV per corner via `with_loop_uv`, collapsing the shared edge with
  `uvs = true`, captured with the loop-UV layer. The contrast scaffold
  runs the *same* fixture and input with `uvs = false`: the topology is
  identical but the surviving loops' UVs differ (blended-to-centroid vs
  copied-through). The pair is what makes the `uvs` row meaningful — a
  regression that ignores the flag passes the topology assertion either
  way, so only the captured-layer comparison distinguishes them.

- **Wire-edge collapse.** `wire_edge_pair`: a single wire edge with no
  incident face collapses its two endpoints to the midpoint, leaving one
  vert and no edges. Pins the radial-empty path (§7).

- **Empty input is a no-op.** Any fixture, empty input edge set: the
  mesh is unchanged. The lower-bound contrast that pins "the operator
  never merges geometry the caller did not name."

- **Disjoint-component double survivor.** Two input edges in separate
  islands (e.g. two non-adjacent edges of `bowtie`, or edges from two
  loose components): two survivors at two centroids, no interaction.
  Pins the per-component independence of §5.

The single-edge case and the multi-edge-chain case together exercise
the two axes unique to collapse: that the input is an *edge* set whose
*connectivity* (not pairing) decides the merge, and that each connected
component collapses to *one* centroid survivor.

---

## 10. Relationship to neighbouring operators

- **weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) is the engine.
  Collapse derives a `targetmap` from the connectivity of an input edge
  set and hands it to weld-verts with `use_centroid = false` (collapse
  has already placed the verts at the component centroid). Everything
  about *how* the merge rewrites edges and faces is weld-verts'.

- **pointmerge** ([`POINTMERGE.md`](POINTMERGE.md)) is the
  forced-merge sibling: it fuses one *vertex* set to one *caller-
  supplied* point. Collapse fuses each connected component of an *edge*
  set to that component's *centroid*. Both build a flat targetmap and
  weld; they differ in how the survivor's position is chosen (caller
  point vs centroid) and in what scopes the merge (a vertex set vs an
  edge set's connectivity).

- **remove-doubles** ([`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md)) merges
  by *proximity*; collapse merges by *connectivity*. Remove-doubles
  consults a distance threshold; collapse consults none. Both end in a
  weld.

- **dissolve-degenerate**
  ([`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md)) is the principal
  *consumer* of collapse: its §5.3 and §7 batches each invoke collapse
  (with `uvs = true`) on a flagged edge subset. The chain-handling and
  degenerate-face cleanup that dissolve-degenerate relies on are the
  per-component flood and the weld reap documented here.

- **edge-collapse Euler operator (JVKE)**
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5) is
  the *single-edge* kernel form. The collapse BMOP does **not** call it
  directly — it routes the merge through weld-verts — but a lone-input-
  edge collapse is the same surgery JVKE performs, landing at the
  midpoint rather than at a retained endpoint.
