# Smooth Vertices

This document describes the **smooth-vert** operation: BMesh's "Smooth
Vertices" relaxation tool. Smooth-vert moves each input vertex toward the
**average position of its connected neighbours**, blended by a `factor`
weight, and writes the blended result back along the axes the caller enables.
It changes **no topology** and **no attribute other than position** (and the
cached normals that position feeds) — like [`TRANSFORM.md`](TRANSFORM.md), it
is a **position-only** operator that adds no Euler operator of its own.

The whole operation is a single Laplacian-style smoothing pass. Everything
subtle about it lives in four places:

1. **What "neighbour" means** — the connected verts reached through the
   smoothed vert's incident edges, and how the average is formed, covered in §3.
2. **The double-buffered evaluation order** — every target is computed against a
   **snapshot** of the input positions and applied only afterwards, so the pass
   is order-independent. This is parity-critical and is covered in §4.
3. **The per-axis enable flags and the mirror-clip** — which world-axis
   coordinates are actually overwritten, and the snap-to-plane behaviour near a
   mirror axis, covered in §5 and §6.
4. **The no-neighbour edge case** — a vert with zero incident edges stays put,
   covered in §3.2 and §7.

In the operator taxonomy smooth-vert is a **non-destructive, position-only,
single-pass** relaxation: every input vertex survives at a new position; every
edge, face, loop, and per-element attribute is exactly as it was. The only
"output" is the mutated mesh — there is no output slot (§1).

This is **one** smoothing iteration. BMesh's operator applies a single pass;
the editor tool that loops it (the "Smooth Vertices" UI repeat count) calls the
operator repeatedly. A parity implementation of the operator performs exactly
one pass per call (§4.1).

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | vertex set | (required) | The vertices to smooth. Only these verts move; verts not in the set keep their positions, even when they are a *neighbour* of a smoothed vert (they still contribute to a neighbour average — §3.1 — they just are not themselves relaxed). The set carries no closure: naming a face's verts smooths exactly those verts and no others. |
| `factor` | float | (caller-set) | The blend weight between a vert's **original** position and its neighbour average. `0` leaves the vert where it is; `1` snaps it all the way onto the neighbour average; intermediate values lerp between them (§3). Values outside `[0, 1]` are not clamped — the lerp is applied as given (an over-relaxation `factor > 1` pushes past the average; a negative `factor` pushes away from it), §7. |
| `use_axis_x` / `use_axis_y` / `use_axis_z` | bool | (caller-set) | Per-world-axis enable. The smoothed coordinate is written back only for enabled axes; a disabled axis keeps the vert's original coordinate on that axis (§5). With all three clear the operator is a no-op on positions. |
| `mirror_clip_x` / `mirror_clip_y` / `mirror_clip_z` | bool | (caller-set) | Per-axis mirror-clip. When set, a vert whose **original** coordinate on that axis is within `clip_dist` of the mirror plane (the `axis = 0` plane) has its **target** coordinate on that axis snapped to exactly `0`, so smoothing never pulls a near-plane vert off the mirror seam (§6). |
| `clip_dist` | float | (caller-set) | The tolerance band for the three `mirror_clip_*` flags: a vert is "on the mirror plane" for axis *a* when `|original_co[a]| <= clip_dist` (§6). |

The operator emits **no output slot**. Smooth-vert mutates the named verts'
positions in place; there is nothing to read back beyond the mesh itself (like
[`TRANSFORM.md`](TRANSFORM.md) §1, unlike [`MIRROR.md`](MIRROR.md), which
surfaces created geometry in `geom.out` — smooth-vert creates none).

The operator carries the framework's **normals-recalc** behaviour: after the
pass, the affected faces' and verts' cached normals are recomputed from the new
positions (the same `NORMALS_CALC` behaviour [`TRANSFORM.md`](TRANSFORM.md)
§5.1 describes).

---

## 2. The structural picture

Smooth-vert moves verts and nothing else. Take a small interior vert `c` of a
non-flat quad grid, with four edge-neighbours `n0..n3`. One smoothing pass with
`factor = 1` and all axes enabled drops `c` onto the centroid of `n0..n3`:

[![The four heavy edges join c to n0, n1, n2 and n3. The centre drops to their mean at c' while all eight outer vertices stay fixed.](../assets/illustrations/smooth-vert-mean-light.webp)](../assets/illustrations/smooth-vert-mean-light.webp)

*On this unit-spaced 3 × 3 grid, the eight outer vertices lie at
z = 0. Smooth only `c` once with `factor = 1`, all axes enabled
and mirror clipping off. Each heavy edge contributes its far
endpoint once. No edge joins `c` to an outer corner, so the four
corners contribute nothing. The centre drops from (1, 1, 1) to
(1, 1, 0) at `c'`. Each inset dot starts an arrow along one side
of a quad. Follow the arrows counterclockwise around each quad.*

<details markdown>
<summary>Text diagram</summary>

```
   before (c sits above the average of its 4 neighbours):

          n1
          |
    n0 -- c -- n2          c at (1, 1, h),  h ≠ avg of the n's
          |                 neighbours at various (x, y, z)
          n3

   after one pass (factor = 1):

          n1
          |
    n0 -- c'-- n2          c' = (n0 + n1 + n2 + n3) / 4
          |                 same 4 edges to c', same incident faces;
          n3                 only c's coordinate changed.
```

</details>

The element counts are **invariant**: every vert/edge/face/loop and every
incidence is exactly as it was. The neighbours `n0..n3` are not in the smoothed
set here, so they do not move — but their positions *fed* `c`'s average. The
only observable change is the position layer (and, downstream, the cached
normals derived from it). This is what makes smooth-vert's equivalence contract
(§8) a **position comparison on a fixed combinatorial mesh**, exactly like
[`TRANSFORM.md`](TRANSFORM.md) §8, rather than the isomorphism-up-to-relabelling
comparison the constructive operators need.

`ΔV = ΔE = ΔF = 0`. Smooth-vert adds **no Euler operator** of any kind.

---

## 3. The relaxation core

For a smoothed vert `v` the target position is built in three steps:
**average** the connected neighbours, then **blend** toward that average by
`factor`, then (conditionally) **clip** near a mirror plane.

### 3.1 The neighbour average

The neighbours of `v` are the **other endpoints of `v`'s incident edges** — the
connected verts reached one edge-step away. Concretely, walk `v`'s disk cycle
(the `EdgesOfVert` iterator, [`BMESH_API.md`](../BMESH_API.md)), and for each
incident edge take the endpoint that is *not* `v` (the
`BM_edge_other_vert` query, [`BMESH_API.md`](../BMESH_API.md)). The average is
the arithmetic mean of those endpoint positions:

```rust
// Conceptual. The neighbour average is the mean of the OTHER endpoint of every
// edge incident to `v`. Counting is per incident *edge*, not per distinct
// neighbour vertex (§3.1.1).
fn neighbour_average(v: Vert) -> Option<Vec3> {
    let mut sum = Vec3::ZERO;
    let mut count = 0;
    for e in edges_of_vert(v) {            // disk cycle, BM_EDGES_OF_VERT
        sum += position_of(other_vert(e, v)); // BM_edge_other_vert
        count += 1;
    }
    if count == 0 {
        None                                // no neighbours — §3.2
    } else {
        Some(sum / count as f32)            // arithmetic mean over incident edges (not distinct neighbours)
    }
}
```

The precise rules an implementor must pin:

- **Every incident edge contributes, with no filtering by edge kind.** The walk
  is over the full disk — manifold edges, boundary edges, and **wire edges**
  (edges with no incident face) all count equally. There is no "only manifold
  edges" or "only face edges" restriction (contrast
  [`RECALC_FACE_NORMALS.md`](RECALC_FACE_NORMALS.md) §4.2, whose flood *does*
  filter to manifold edges — smooth-vert does not). A wire edge dangling off a
  surface vert pulls that vert toward the wire's far endpoint just as a face
  edge would.

- **Neighbours that are not themselves in the smoothed set still contribute.**
  The average is over *all* of `v`'s connected verts, regardless of whether each
  neighbour is also being smoothed. A neighbour outside the input set is read at
  its (fixed) position; a neighbour inside the input set is read at its
  **snapshot** position (§4) — never at a half-updated value.

- **The average is unweighted.** Each neighbour contributes equally — there is
  no edge-length, angle, or area weighting. (The cotangent-weighted variant is a
  *different* operator, the Laplacian smooth; smooth-vert is the plain
  uniform-weight relaxation.)

#### 3.1.1 Counting is per incident edge, not per distinct neighbour

The sum and the divisor are both over **incident edges**, so a neighbour
reached by two edges is counted **twice**. This matters only in non-manifold
topology where a double edge (two distinct edges sharing both endpoints) joins
`v` to the same neighbour `n`: then `n`'s position is added twice and the
divisor counts both edges, so `n` is effectively double-weighted in the average.
A parity implementation must average **per incident edge** (mirror the disk
walk), not deduplicate to distinct neighbour vertices, or it will diverge on
double-edge fixtures. For ordinary manifold meshes (no double edges) the two
readings coincide.

### 3.2 The no-neighbour case

If `v` has **zero incident edges** (an isolated / loose vertex), there is no
neighbour average to form. The target is then `v`'s **own original position** —
the vert does not move:

```rust
let target = match neighbour_average(v) {
    Some(avg) => lerp(position_of(v), avg, factor), // §3.3
    None      => position_of(v),                    // isolated vert: stays put
};
```

This is the only place the algorithm special-cases the average; everywhere else
a vert has at least one edge. Note this fires on **edge count**, not face count:
a vert that has incident *wire* edges but no faces is **not** isolated — it has
neighbours (the wire far-ends) and is smoothed normally. Only a vert with an
empty disk takes the stay-put branch (§7).

### 3.3 The factor blend

With an average in hand, the target is a linear interpolation from the vert's
**original** position toward the average, parameterised by `factor`:

```rust
fn blend(original: Vec3, average: Vec3, factor: f32) -> Vec3 {
    // lerp: factor = 0 -> original; factor = 1 -> average.
    original + (average - original) * factor
}
```

- `factor = 0` reproduces the original position (a no-op on this vert).
- `factor = 1` snaps the vert fully onto the neighbour average.
- `factor` is **not** clamped to `[0, 1]`; an over-relaxation `factor > 1`
  overshoots past the average and a negative `factor` moves away from it (§7).
  The operator applies the lerp literally.

The blend reads the vert's **own** original position too — so for a smoothed
vert whose neighbours are also being smoothed, *both* the neighbour positions
and the vert's own position are read from the snapshot, never from a partially
applied result (§4).

---

## 4. Evaluation order — the double-buffered snapshot

This is the parity-critical determinism point. Smooth-vert is **double-buffered**:

1. **First pass — compute.** Iterate the smoothed verts. For each, read its
   neighbours' **current** positions (and its own current position) and compute
   its target into a **separate scratch buffer**, one slot per input vert. No
   position in the live mesh is written during this pass.
2. **Second pass — apply.** Iterate the smoothed verts again, writing each
   target from the scratch buffer back into the live position (subject to the
   per-axis enable flags, §5).

Because every target is computed against the input snapshot before any write
lands, the pass is **order-independent**: the result does not depend on the
order the verts are visited in, and a smoothed vert's neighbour average always
uses its neighbours' *pre-pass* positions even when those neighbours are
themselves in the smoothed set. A naive single-pass implementation that updated
positions in place would feed already-moved neighbour positions into later
verts' averages and produce an order-dependent, non-parity result.

```rust
fn smooth_vert(mesh: &mut Mesh, params: SmoothParams) {
    // Pass 1: compute every target against the INPUT snapshot. Nothing is
    // written to the live mesh yet, so neighbour reads see pre-pass positions.
    let mut targets: Vec<Vec3> = Vec::with_capacity(params.verts.len());
    for &v in &params.verts {
        let original = position_of(v);
        let mut target = match neighbour_average(v) {  // §3.1, reads live = snapshot
            Some(avg) => blend(original, avg, params.factor), // §3.3
            None      => original,                            // §3.2 no-neighbour
        };
        // Mirror-clip is computed into the target here (§6), keyed on `original`.
        apply_mirror_clip(&mut target, original, &params);
        targets.push(target);
    }

    // Pass 2: apply, honouring the per-axis enable flags (§5).
    for (&v, target) in params.verts.iter().zip(&targets) {
        let mut co = position_of(v);
        if params.use_axis_x { co.x = target.x; }
        if params.use_axis_y { co.y = target.y; }
        if params.use_axis_z { co.z = target.z; }
        set_position(v, co);
    }

    // Recompute / invalidate cached normals on the affected geometry (§5.1 of
    // TRANSFORM.md). No topology and no customdata is touched.
    mark_normals_dirty(mesh, &params.verts);
}
```

The scratch buffer is indexed in lockstep with the input vert iteration order —
the same order is walked in both passes, so target `i` belongs to input vert
`i`. The buffer holds the **full three-component target** for every vert
(including the mirror-clip result, §6) regardless of which axes are enabled; the
axis flags gate only the write-back in pass 2 (§5).

### 4.1 One pass per call

The operator performs **exactly one** smoothing pass. There is no internal
iteration count — repeated smoothing is the caller's job (the editor tool loops
the operator). A parity implementation must not fold multiple passes into a
single call; one call = one snapshot + one apply.

---

## 5. Per-axis enable flags

The three `use_axis_*` flags gate the **write-back**, not the computation. The
full three-component target is always computed (pass 1); pass 2 writes a target
component into the live position only for an enabled axis, and leaves the
original coordinate untouched on a disabled axis:

- `use_axis_x` set ⇒ the vert's `x` becomes the target's `x`; clear ⇒ the
  vert keeps its original `x`.
- Likewise for `use_axis_y` / `use_axis_z`.

So enabling only `x` produces a **horizontal-only** relaxation: each vert slides
along `x` toward the `x` of its neighbour average, while its `y` and `z` stay
fixed. Enabling all three is the full 3-D relaxation of §3. Enabling none is a
position no-op (the targets are computed and discarded; only the normals-recalc
runs).

A subtlety the implementor must keep straight: the **neighbour average is always
the full 3-D average** regardless of which axes are enabled. The axis flags do
not restrict which coordinates of the neighbours are averaged — they restrict
only which coordinates of the *result* are written. A disabled axis still
contributes its neighbour coordinates to the (discarded) target component; it
just is not written back.

---

## 6. Mirror-clip

The three `mirror_clip_*` flags implement a **snap-to-mirror-plane** guard so
that smoothing a half-mesh against a mirror modifier never drags a seam vert off
the plane. For each enabled clip axis *a*:

- Test the vert's **original** coordinate on that axis: it is "on the mirror
  plane" when `|original_co[a]| <= clip_dist`.
- When on the plane, **force the target coordinate on that axis to exactly
  `0`**, overriding whatever the neighbour-average blend produced for that axis.

```rust
fn apply_mirror_clip(target: &mut Vec3, original: Vec3, p: &SmoothParams) {
    // Keyed on the ORIGINAL coordinate, not the smoothed target: a vert that
    // STARTED within clip_dist of the axis-0 plane is snapped onto it.
    if p.mirror_clip_x && original.x.abs() <= p.clip_dist { target.x = 0.0; }
    if p.mirror_clip_y && original.y.abs() <= p.clip_dist { target.y = 0.0; }
    if p.mirror_clip_z && original.z.abs() <= p.clip_dist { target.z = 0.0; }
}
```

The load-bearing details:

- **The test is on the original coordinate, the action is on the target
  coordinate.** A vert qualifies for clipping based on where it *started*
  (within `clip_dist` of the plane); the clip then pins its *target* onto the
  plane. A vert that started outside the band is never clipped even if its
  smoothed target would land inside it.

- **The mirror plane is the `axis = 0` plane.** `mirror_clip_x` snaps to the
  `x = 0` plane (the YZ plane), `mirror_clip_y` to `y = 0`, `mirror_clip_z` to
  `z = 0`. The clip target is the exact value `0`, not the nearest in-band value.

- **Clip is a target edit, gated by the axis flag at write-back.** The clip
  writes into the same scratch target the blend produced (pass 1), so a clipped
  target coordinate only actually reaches the live position if the matching
  `use_axis_*` flag is also set (pass 2). If `mirror_clip_x` is set but
  `use_axis_x` is clear, the clip computes a `0` into the discarded `x` target
  and nothing is written — the clip is observable only on an enabled axis. A
  parity implementation that applied clip *after* the axis gate, or that keyed
  clip on the smoothed coordinate, would diverge.

- **Independent per axis.** Each axis's clip is decided and applied separately;
  a vert can be clipped on `x`, smoothed normally on `y`, and frozen on `z` all
  at once, depending on the three flag pairs and `clip_dist`.

---

## 7. Edge cases

- **Isolated / loose vert (no incident edges).** No neighbour average; the
  target is the vert's own original position — it does not move (§3.2). A valid
  input that does nothing for that vert.

- **Wire-only vert (incident wire edges, no faces).** **Not** isolated — its
  wire neighbours form the average and it is smoothed normally (§3.2). The
  no-neighbour branch keys on edge count, not face count.

- **Boundary vert.** A vert on an open boundary has neighbours on both the
  boundary and the interior; all incident edges contribute equally (§3.1). The
  operator does not specially pin boundary verts — to hold a boundary fixed the
  caller omits those verts from the input set or uses the axis flags / mirror
  clip. (This is the usual practical reason a smooth selection excludes the rim.)

- **`factor = 0`.** Every target equals its original; a position no-op (the
  normals-recalc still runs). A valid input.

- **`factor = 1`.** Every smoothed vert snaps fully onto its neighbour average.

- **`factor` outside `[0, 1]`.** Not clamped (§3.3): `factor > 1` over-relaxes
  past the average, `factor < 0` moves away from it. The operator applies the
  lerp literally; the caller owns the consequences.

- **All `use_axis_*` clear.** A position no-op — targets are computed and
  discarded; only the normals-recalc runs (§5).

- **Single enabled axis.** A constrained relaxation along that world axis only;
  the other two coordinates are frozen (§5).

- **Mirror-clip with no near-plane verts.** If no input vert starts within
  `clip_dist` of the relevant `axis = 0` plane, the clip flags change nothing —
  the band is empty (§6).

- **Empty `verts`.** Nothing is computed or moved; the operator is a no-op. A
  valid input that does nothing.

- **Smoothed vert whose neighbours are also smoothed.** Both the vert's own
  position and the neighbour positions are read from the **snapshot** (§4), so
  the result is order-independent — the pass is double-buffered, never reading a
  half-updated neighbour.

- **Degenerate / coincident neighbours.** If a vert's neighbours are coincident,
  the average is that coincident point — no special handling, no division issue
  (the divisor is the neighbour *count*, always ≥ 1 in this branch). Coincident
  verts produced by an aggressive `factor` are handled by the canonical
  comparison's coincident-vertex tie-break
  ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)).

---

## 8. Equivalence and testing

Two smooth-vert implementations are compatible if, for every
`(verts, factor, use_axis_*, mirror_clip_*, clip_dist)` and input mesh, the
post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — but because smooth-vert
changes no topology, the isomorphism reduces to a **position comparison on a
fixed combinatorial mesh**, exactly like [`TRANSFORM.md`](TRANSFORM.md) §8. The
observable contract:

- **Topology** — identical to the input: same vert/edge/face/loop count, same
  incidence, same loop cycles. A regression that created, dropped, or reordered
  any element is wrong. (Element-count invariance is the cheap first pin.)
- **Positions** — each smoothed vert at its blended-and-clipped target on the
  enabled axes, at its original coordinate on disabled axes; each un-smoothed
  vert at its input position. Position equality is within the canonical
  quantisation epsilon (the average + lerp is float arithmetic).
- **Customdata** — **byte-identical** to the input on every layer. A pure
  position edit touches no customdata layer (the same contract
  [`TRANSFORM.md`](TRANSFORM.md) §5.2 spells out). A scaffold that decorates the
  fixture with a CD layer and captures it via the layer-aware canonical form
  pins this.
- **Normals** — recomputed from the new positions (the `NORMALS_CALC`
  behaviour, §1); only pinned if the canonical form captures normals, and the
  canonical normal reduces up-to-sign ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)),
  so most scaffolds rely on the topology+position pin rather than normals.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Headline relaxation on a non-flat grid.** Smooth the **interior** verts of a
  domed quad grid (e.g. the `domed_graded_grid_5x5` fixture) with all axes
  enabled and a mid `factor`. Pins the neighbour-average + blend core (§3): each
  interior vert moves toward the mean of its four edge-neighbours. The headline
  case. (On a *flat* grid the symmetric neighbour mean equals the centre, so
  nothing moves — a non-flat grid is required to make the relaxation
  observable.)

- **`factor = 0` is a no-op.** Confirms the operator round-trips a zero blend
  without disturbing positions (§7) — the lower bound of the behaviour.

- **Single-axis relaxation (`use_axis_*` contrast).** The same fixture smoothed
  with only one axis enabled, contrasted against the all-axes run. Pins that the
  enable flags gate the write-back per axis (§5): the disabled axes' coordinates
  must be unchanged from the input, while the enabled axis relaxes. The contrast
  against the all-axes run proves the gate is observable.

- **Mirror-clip snaps a near-plane vert (mirror-clip contrast).** A fixture with
  verts straddling an `axis = 0` plane within `clip_dist`
  (e.g. `straddling_strip_x_near_plane`), smoothed with `mirror_clip_x` set and
  a `clip_dist` band that catches the near-plane verts, contrasted against the
  same run with `mirror_clip_x` clear. Pins §6: the near-plane verts' target `x`
  is forced to exactly `0` with the clip on, and is the free neighbour-average
  blend with the clip off. The contrast is what makes the clip pin meaningful —
  without it a future regression that ignored the flag entirely could still pass
  the "clip" assertion if the fixture happened to smooth toward the plane anyway.

- **No-neighbour vert stays put.** A fixture with a loose vert in the smoothed
  set; the loose vert's position is unchanged (§3.2 / §7). Pins the
  zero-neighbour branch.

- **Empty input.** No verts named; a no-op (§7). Confirms the operator accepts
  and ignores an empty selection.

- **Customdata untouched.** A fixture decorated with vert / face / loop CD
  layers, smoothed by a non-trivial `factor`, with the layers captured via the
  layer-aware canonical form (`from_*_with_layers`). Pins the position-only
  contract: the CD values survive the relaxation unchanged. This axis is only
  pinned if the canonical form captures the relevant layer kinds.

### 8.1 Canonical-form coverage note

The position and topology cases are pinned by the standard topology-only
canonical form (which compares quantised positions as the vertex bucket key, so
a wrong smoothed position lands a vert in a different bucket and the comparison
fails). The **customdata** axis needs the layer-capturing canonical form
(`from_*_with_layers`) — a topology-only comparison cannot see a CD value that
diverged at otherwise-identical topology (the same coverage caveat
[`TRANSFORM.md`](TRANSFORM.md) §8.1 describes). The **normals** axis is reduced
up-to-sign by the canonical form, so a scaffold should rely on the
topology+position pin for the relaxation rather than on the normal capture.

---

## 9. Relationship to neighbouring operators

- **transform / translate / scale / rotate** ([`TRANSFORM.md`](TRANSFORM.md) and
  its siblings) are the *other* position-only operators. They apply a fixed
  per-vert map (an affine matrix) that ignores connectivity; smooth-vert's
  per-vert map *depends on the vert's neighbours*, so its result couples
  neighbouring verts (through the snapshot, §4) in a way a transform never does.
  Both share smooth-vert's "position-only, no Euler operator, normals-recalc"
  shape and its position-comparison equivalence contract (§8), which is why this
  guide mirrors [`TRANSFORM.md`](TRANSFORM.md)'s structure.

- **The Laplacian smooth** (the cotangent-weighted variant) is a *different*
  operator: it weights each neighbour by mesh geometry (cotangent weights,
  boundary terms) and solves a system, where smooth-vert uses a plain uniform
  average and a single explicit pass. Smooth-vert is the simpler, fully-local
  relaxation; the Laplacian smooth is the heavier, globally-aware one.

- **recalc-face-normals** ([`RECALC_FACE_NORMALS.md`](RECALC_FACE_NORMALS.md))
  and the dissolve / connect operators change topology or winding; smooth-vert
  is the one operator in this neighbourhood that changes *only* coordinates and
  reads connectivity *only* to form a local average — its equivalence contract
  (§8) is a position comparison on a fixed mesh, never an isomorphism search.
  Note the contrast in edge-filtering: recalc-face-normals' flood is restricted
  to **manifold** edges (§4.2 there), whereas smooth-vert's neighbour walk
  counts **every** incident edge including wire edges (§3.1).
