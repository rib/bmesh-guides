# Dissolve Limit

This document describes the **dissolve-limit** operation in detail: the
"greedily merge co-planar faces and collinear chains until removing the
next element would alter the surface by more than a tolerance" tool. It
is the fourth member of the dissolve family. The three predecessors —
[`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md),
[`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md), and
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) — are all *destructive
selection-driven* merges: the caller hands the operator a fixed input
set, the operator processes every element of the set in iteration order,
and the topology surgery happens unconditionally (modulo per-element
classification guards). Dissolve-limit is the family's first
**priority-driven** member: the inputs are *candidate* sets rather than
strict work sets, and the operator runs a greedy heap-driven sweep that
visits candidates from smallest dihedral / corner angle to largest,
stopping the moment the next candidate's angle exceeds the supplied
limit.

The headline use of dissolve-limit is **co-planar simplification** /
**limited decimation**: pass every edge and vert of a mesh that came in
from a CAD import (or a marching-cubes meshing pass, or a triangulated
import filter) as input, set the angle limit to a few degrees, and the
operator merges away every diagonal / collinear / co-planar artefact
while leaving every hard edge intact. The operator is also the
underlying primitive behind Blender's "Limited Dissolve" mesh-edit
operator, which exposes the same parameter set verbatim.

Dissolve-limit factors into two greedy passes:

1. **Edge pass.** Repeatedly pop the lowest-dihedral candidate edge from
   a heap, dissolve it via `BM_faces_join_pair`, and re-score the
   formerly-incident edges of the merged face. Stop when the next pop's
   dihedral exceeds the limit.
2. **Vert pass.** Repeatedly pop the lowest-corner-angle candidate vert
   from a heap, collapse it via `BM_vert_collapse_edge`, and re-score
   the survivors. Stop when the next pop's corner angle exceeds the
   limit.

A vert is collapsible only when it is an edge-pair (modulo a degeneracy
check, §6.2), so the edge pass acts as a *gate* on which verts the
second pass can even consider: a vert that was 3-valence before the
edge pass becomes a candidate only if the edge pass demoted it. The
heap discipline means inputs are *not* processed in caller-supplied
order; the order is the dynamic priority of the heap — and, among
candidates of *equal* priority (the common case on coplanar input),
the heap's own tie discipline, which is fully determined and part of
the contract (§5.5).

The two passes share three pieces of new machinery introduced by this
operator and *not* present in the three predecessors:

- **The `delimit` bitmask** (§3) — a hard filter on which edges /
  verts the operator may consider at all, independent of the angle
  limit. Any edge that crosses a delimiter (a material seam, a UV
  seam, a sharp-flag edge, a non-contiguous-normal edge, or a smooth
  / hard boundary) is given an *invalid cost* and never popped, no
  matter how shallow its dihedral.
- **The `angle_limit` clamp** (§4) — the operator clamps the
  caller-supplied `angle_limit` to π/2 (90°) before either pass runs.
  This is a hard-coded Blender editor convention; an angle_limit of
  π gets you exactly the same result as π/2. The clamp is silent.
- **The `use_dissolve_boundaries` toggle** (§7) — when on, the
  vert pass uses a simpler *unconditional* edge-pair collapse and
  skips the corner-angle test, dissolving every edge-pair vert in
  the candidate set regardless of its angle. This is Blender's
  "also collapse trailing boundary chains into a single segment"
  shortcut for boundary cleanup workflows.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | Candidate edges for the §5 edge pass. Each is heap-inserted with its dihedral cost; popped lowest-first; dissolved via `BM_faces_join_pair` if still manifold at pop time. Non-manifold / wire / boundary / delimited edges are given a sentinel cost and never popped. |
| `verts` | vert set | (required) | Candidate verts for the §7 vert pass. Each is heap-inserted with its corner-angle cost; popped lowest-first; collapsed via `BM_vert_collapse_edge` if still edge-pair and non-degenerate at pop time. |
| `angle_limit` | float (radians) | (caller-supplied) | The dihedral / corner-angle tolerance. **Clamped to π/2 (90°)** before either pass runs (§4). At `0` the vert pass collapses nothing, and the edge pass merges only across an edge whose cost rounds below `−1` (§4). The §7 sweep ignores the limit. At π/2 (or anything above) every non-delimited manifold edge that folds by up to 90° passes the edge gate, 90° included. |
| `use_dissolve_boundaries` | bool | `false` | Vert-pass mode toggle (§7). When `false`, the vert pass uses a heap + corner-angle gate. When `true`, the vert pass becomes an unconditional linear sweep that collapses every still-edge-pair candidate vert with no angle test. |
| `delimit` | int bitmask | `0` | Hard filter on which candidates are *eligible* at all. Bits enumerated in §3. An edge that crosses any set delimiter is treated as if its cost were `+∞` and never popped. The same logic applies transitively to verts: a vert touching a delimited edge contributes the *un-modulated* corner angle to its cost, foregoing the dihedral-modulated form that non-delimited verts use. |

The operator emits one output buffer: `region.out`. Each successful
`BM_faces_join_pair` of the edge pass marks the face it returns. After the vert
pass, one sweep over the mesh's faces puts every marked face in the buffer, in
the mesh's face order. A merged face that a later merge consumed is gone by then,
and so is one that a vert-pass collapse killed (§6), so the buffer names only
live faces, each once. The vert pass marks no face. A marked face that it only
shortens stays in the buffer.

The five parameters interact:

- `delimit` filters before both passes — a delimited edge is given
  the sentinel cost in the edge pass and is never popped, so the
  edge pass cannot dissolve it. A vert touching a delimited edge
  has its corner-angle cost computed *without* the dihedral
  modulation (§6.1), making it less likely to be popped early — but
  it can still be popped.
- `angle_limit` gates *both* passes after the clamp to π/2.
- `use_dissolve_boundaries` only affects the vert pass; the edge
  pass is identical either way.
- `edges` and `verts` are processed in two separate passes, edge
  first. There is no interaction between the two input sets. In the
  heap-driven pass, a vert that does not have two edges is scored like
  any other. It may be popped, and §6.3 then rejects it (§6.1). Only the
  §7 sweep skips it without scoring it.

The operator does not have `use_face_split` (the n-gon pre-pass of
dissolve-verts and dissolve-edges) — the priority-driven sweep means
the operator does not know up front which faces will end up sharing
which corners, so a structural pre-pass is not applicable.

---

## 2. The structural picture

The operator's effect on a typical "imported CAD strip" fixture: a
4x1 strip of coplanar quads with collinear interior edges, where each
interior edge has dihedral ≈ 0 and the six straight verts along its two
long sides have corner angle ≈ 0.

```
   before:                                    after edge pass:

           v4      v5      v6                         v4      v5      v6
   +-------+-------+-------+-------+          +-------+-------+-------+-------+
   |       |       |       |       |          |                               |
   |  f_0  e0 f_1  e1 f_2  e2 f_3  |   -->    |           f_merged            |
   |       |       |       |       |          |                               |
   +-------+-------+-------+-------+          +-------+-------+-------+-------+
           v1      v2      v3                         v1      v2      v3

   10 V, 13 E, 4 F                            10 V, 10 E, 1 F
   dihedral 0 at e0, e1, e2

                                              after vert pass:

                                              +-------------------------------+
                                              |                               |
                                              |           f_merged            |
                                              |                               |
                                              +-------------------------------+

                                              4 V, 4 E, 1 F
                                              corner angle 0 at v1 .. v6
```

For a single coplanar interior edge `e` whose two adjacent faces have
identical normals, the edge-pass surgery is the *same* per-edge
surgery as
[`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §3 row 3: two faces merge
into one, the edge and its two loops are destroyed, the merged face's
boundary is the symmetric difference of the source perimeters.

For a single straight side vert `v` (two incident edges with
corner angle 0) the vert-pass surgery is the same per-vert collapse
as [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §5.3: the two incident
edges merge into one, the vert is killed, the surrounding face's
loop cycle skips the corner.

The structural novelty is the **stopping criterion**: where
dissolve-edges processes its input *unconditionally* (modulo the
per-edge classification dispatch), dissolve-limit stops the moment
the next candidate's *angle cost* exceeds the limit, leaving any
remaining candidates in the heap untouched. This is what makes the
operator "limited": the caller picks the angle threshold, and the
operator preserves every feature whose dihedral / corner angle is
above that threshold.

For non-flat fixtures the picture is similar but partial: only the
candidates that pass the angle gate get dissolved, the rest survive.
See §8 for the worked partial-fold case.

---

## 3. The `delimit` bitmask

`delimit` is an **OR-combination** of five bits, each naming a kind of
geometric / semantic boundary the operator must not cross. Setting a
bit *adds* a constraint; the bitmask is conservative — any set bit is
sufficient to disqualify a candidate edge from the edge pass.

| Bit | Conceptual meaning | What disqualifies an edge |
|---|---|---|
| `NORMAL` | Faces flanking the edge wind opposite directions (one is "inside out" relative to the other). | The edge is **not contiguous** — the two flanking faces' loops at the edge run in the same direction along the edge rather than opposite directions. This is the per-edge form of "the two face normals are flipped relative to each other". |
| `MATERIAL` | The two adjacent faces have different material indices. | `f_a.mat_nr != f_b.mat_nr` for the two faces flanking `e`. (Material indices are per-face integer attributes; loopmesh exposes them via the face attribute layer.) |
| `SEAM` | The edge is flagged as a UV-unwrap seam. | The edge has the `BM_ELEM_SEAM` header flag set. |
| `SHARP` | The edge is flagged as "hard / not smoothed". | The edge has the `BM_ELEM_SMOOTH` header flag *cleared* (the flag is positive-presence for smooth, so "not smooth" means sharp). |
| `UV` | The edge is a UV-island boundary (the per-loop UVs on each face don't match at the edge). | In at least one UV layer, the two faces' UVs do not match at one of the edge's two ends (rule below). (The check is loop-CD-aware: if there are no UV layers, the bit is silently cleared up front by the operator and never tested.) |

**When two UVs match.** Pair the two faces' corners by vertex, at each end of the edge.
The two UVs `p` and `q` at a vertex match if

```rust
let d = p - q;
d.x * d.x + d.y * d.y < 1e-5 // f32, strict
```

A distance of `sqrt(1e-5)`, about 0.00316, or more is a mismatch. So is one whose square
rounds to exactly the `f32` nearest `1e-5`. The limit is absolute, in UV units, and does
not depend on the size of the UV island. Each end and each layer is judged alone, and one
mismatch makes the edge a boundary. Join-triangles' `cmp_uvs` uses the same test
([`JOIN_TRIANGLES.md`](JOIN_TRIANGLES.md) §4.2).

The five-bit packing corresponds to:

```
const DELIM_NORMAL:   u32 = 1 << 0;  // 0x01
const DELIM_MATERIAL: u32 = 1 << 1;  // 0x02
const DELIM_SEAM:     u32 = 1 << 2;  // 0x04
const DELIM_SHARP:    u32 = 1 << 3;  // 0x08
const DELIM_UV:       u32 = 1 << 4;  // 0x10
```

The integer values are part of the operator's public surface (Blender
exposes them by name in the Python API and bakes them into Blend file
preset data); any loopmesh implementation must match the bit numbering
exactly.

### 3.1 The `UV` bit auto-clears when there are no UV layers

If `delimit & UV` is set but the mesh has zero `CD_PROP_FLOAT2`
(UV) layers, the operator clears the bit before either pass runs (and
records nothing — the caller doesn't see the masking). This is a
silent fast-path: with no UV data to delimit against, the bit is a
no-op anyway, and skipping the per-edge loop-CD test avoids reading
non-existent attribute storage.

### 3.2 How `delimit` enters the edge pass

For each candidate edge in the input set, the edge pass computes a
**cost** that drives the heap. The cost is:

- If the edge is **non-manifold** (radial-cycle length ≠ 2), or if
  a bit set in
  `delimit` marks the edge as a delimiter (§3): the cost is a **sentinel
  value** (`COST_INVALID`,
  conceptually `+∞`).
- Otherwise: the cost is `−dot(no_a, no_b)`, with a sign flip when the
  edge is non-contiguous (the two faces' edge winding disagrees) —
  see §5.1 for the exact form.

A heap-top whose value is `+∞` always fails the `cost < threshold`
comparison the pass uses to decide whether to pop the next element, so
**delimited and non-manifold edges are not popped**. They sit in
the heap at that cost unless a merge re-scores them (§5.2 step 4).

### 3.3 How `delimit` enters the vert pass

The vert pass's cost computation is a multiplicative blend of the
vert's *corner angle* and the *dihedral angle of its incident edges*:

- For a vert whose canonical incident edge `v.e` is manifold and the
  vert is **not** a delimiter (no incident manifold edge is itself
  delimited): the cost is the *modulated* form
  `(corner_angle / (π/2)) * (edge_dihedral / (π/2)) * (π/2)`. This
  multiplicative form makes a vert with a sharp surrounding dihedral
  expensive even if its corner angle is small (and vice versa).
- For any other vert (`v.e` is non-manifold, or any incident manifold
  edge crosses a delimiter): the cost is the *unmodulated* corner
  angle `BM_vert_calc_edge_angle(v)`.

The unmodulated form is more conservative — it does not penalise
sharp dihedrals at delimited verts — so a delimited vert can still
be popped early if its corner angle is small. This is the operator's
deliberate carve-out: the user said "don't cross this delimiter
*horizontally* (in the edge sense)", but did not necessarily say
"don't dissolve verts that happen to sit on the delimiter". A vert
sitting on the corner of a material boundary can still be collapsed
if its two incident edges along the boundary are nearly collinear.

See §6.1 for the full form.

---

## 4. The `angle_limit` clamp

Immediately on entry, the operator computes:

```
angle_limit_used = min(angle_limit, π/2)
```

The hard π/2 cap is a *Blender editor convention*: angles above 90°
correspond to fold-backs whose two-face dihedral has the two faces
nearly facing each other (or each other's backs), and the operator
treats those as unconditionally too sharp to dissolve. The cap is
silent — a caller passing `angle_limit = π` gets exactly the same
result as `angle_limit = π/2` and no warning is emitted.

In the cosine-domain comparison the edge pass uses (§5.1), the cap
manifests as:

```
angle_limit_cos_neg = −cos(angle_limit_used)
```

The `f32` nearest π/2 is slightly above π/2, so at `angle_limit_used = π/2` the
threshold is not `0` but `4.371139e-8`. An edge whose cost (`−dot`, from `−1` for
coplanar faces to `+1` for a full fold-back) is below that is popped. So a fold
of exactly 90°, whose cost is `0`, is merged at a limit of π/2, and any
measurably sharper fold is kept. One float lower, the threshold is `−7.55e-8` and the 90°
fold is kept.

For the vert pass, the comparison is in the radians domain directly:
`cost < angle_limit_used`. A vert whose corner-angle cost is strictly
less than `angle_limit_used` is popped.

At `angle_limit = 0` the two gates are `cost < −1` for edges and `cost < 0` for
verts:

- **Verts.** No vert passes. The corner angle and the dihedral of §6.1 are never
  negative. An exactly straight vert costs `0`, or slightly more after rounding,
  and stays.
- **Edges.** An exactly flat edge whose faces store the same normal `n` costs
  `−n·n`. That is `−1`, and the edge stays, if `n·n` rounds to exactly `1`. A
  stored normal has unit length only to within rounding, so `n·n` can also come
  out just below or just above `1`. Below `1` the edge stays. Above `1` its cost
  is below `−1` and it is merged. Which one happens depends on the plane and on
  the size of the faces. In the plane `z = 0` the stored normal is `(0, 0, ±1)`,
  or for some sizes `(0, 0, ±0.99999994)`, so `n·n` is never above `1` and the
  edge always stays. In a tilted plane it can be above `1`. If the
  faces run the same way along the edge, the cost is the dot product itself, and
  the edge is merged if that rounds below `−1`.
- **The `use_dissolve_boundaries` sweep** (§7) has no gate. It ignores the limit
  and still collapses every candidate vert with two edges.

Below about `2.4e-4` radians the single-precision cosine of the limit is `1`, so
the edge pass has the same gate as at `0`. The vert pass compares radians and
still tells such a limit from `0`.

From `0` up, raising the limit only lets more candidates through each gate.

---

## 5. The edge pass

The edge pass runs first, before any vert is considered. It is a
priority-driven sweep over the `edges` candidate set.

### 5.1 The cost function

For each candidate edge `e`:

- If `e` is **not manifold** (radial-cycle length ≠ 2), cost is
  `COST_INVALID` (a sentinel value larger than any real cost).
  The test counts loops, so an edge that one face uses twice passes it. If
  the face runs along it both ways, the cost is `−n·n`, about `−1`, and the
  edge is popped. The join then declines, because it is given the same face
  twice, and step 5 of §5.2 applies. If the face runs along it the same way both
  times, the cost is `+n·n`, about `+1`, and the edge is not popped. The same test in §6.1 gives a vert whose
  `v.e` is such an edge an `e_angle` of `0`.
- If `delimit != 0` and `e` is a delimiter (per §3), cost is
  `COST_INVALID`.
- Otherwise, compute the **signed dot product** of the two face
  normals:

  ```
  d = dot(f_a.no, f_b.no)
  if e is contiguous:        cost = −d
  if e is not contiguous:    cost = +d
  ```

  The sign flip ensures that for both contiguous and non-contiguous
  edges, "coplanar / no fold" corresponds to a *low* cost. A
  contiguous coplanar edge has `d ≈ 1`, so `cost ≈ −1` (very low,
  popped early). A non-contiguous coplanar edge would have `d ≈ −1`
  (the normals point opposite directions because one face's winding
  is flipped), so `cost = +d ≈ −1` (same low cost). Either way,
  coplanar edges sit at the bottom of the heap and get popped first.

The cost lies in `[−1, +1]`, or is the sentinel `COST_INVALID`. Rounding can put
it just outside that range, which matters at `angle_limit = 0` (§4).

`f_a.no` and `f_b.no` are the stored normals. The operator recomputes stored
normals only on the faces its edge-pass merges create (§5.2) and on the faces
around each vert-pass collapse (§6.2). Every other face is scored with the
normal the caller left ([`../BMESH.md`](../BMESH.md) §11.3). The §6.1 dihedral
and the §6.3 ear projection read stored face normals the same way.

With zero stored normals both passes change:

- **Edge pass.** Every manifold candidate that is not delimited costs `0`, so at
  any `angle_limit` below `π/2` no edge is popped, and at `π/2` all of them pass
  the gate (§4).
- **Vert pass.** The §6.1 dihedral of two zero normals is `0`, so every
  candidate vert whose `v.e` is manifold and not delimited scores `0` and is
  popped at any positive `angle_limit`, subject to §6.3, until a neighbouring
  collapse refreshes the normals of the faces around `e_new` and §6.2 steps
  5–6 re-score it with the real dihedral.

### 5.2 The pop-and-merge loop

The pass loops:

1. **Pop check.** Peek the heap's top element. If the heap is empty
   or the top element's cost is **≥** `−cos(angle_limit_used)`, exit
   the loop. (The threshold is the negated-cosine form because the
   cost itself is negated dot, and we want to compare against the
   negated cosine of the angle directly.) When several candidates
   tie at the same cost, as every edge between faces that all store the
   normal `(0, 0, 1)` does at `−1.0`, §5.5 determines which one sits on top.
2. **Pop and re-verify.** Pop the top element, call it `e`. Re-test
   `BM_edge_is_manifold(e)` because the topology around `e` may have
   changed since the cost was computed (a previous merge may have
   demoted `e` from manifold to non-manifold, or vice versa).
3. **Attempt the merge.** Call `BM_faces_join_pair(bm, e.l,
   e.l.radial_next, delete=false, double_out=none)`. It returns the merged
   face `f_new` on success or `null` on failure.

   `f_new` can be a face that was already in the mesh. The call passes no
   double out-parameter, so if the union duplicates another face, the join
   kills the union and returns that face
   ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.2). Step 4 treats it like a
   new face: its normal is recomputed and it is put in `region.out`.

   The **non-deleting** mode
   ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.6) is deliberate, and
   this operator is — with dissolve-edges and dissolve-verts — one of its
   three canonical callers. It kills the two flanking faces **by name**
   (so no [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.4 survivor can
   appear behind the pass's back, whatever the pair's shape — and note
   that step 2's manifoldness re-test means the *deleting* mode would not
   leave one here either, though for a contingent reason rather than an
   unconditional one; see that document's §4.1.6, "could a deleting join
   leave a survivor here?")
   and leaves what its classification collected **standing**: `e` itself
   becomes a **wire** edge rather than being destroyed by the join, and a
   vertex buried between two shared edges keeps its (now face-less) disk.
   The pass sweeps all of it in §5.4 — which is why §5.4 exists and why it
   is mesh-wide rather than seeded. Deferring the removal is what keeps the
   pass's own bookkeeping coherent: the heap-table indirection (§5.3) and
   the vert-pass input array are indexed by element, and a cascade firing
   inside the primitive would free elements those tables still name, mid-loop.
4. **If merge succeeded:** mark the heap node corresponding to `e`
   as removed (set its slot in the heap-table to `null`), set
   `f_new.no` to the freshly-recomputed face normal, mark `f_new`
   with the operator's output flag (so `region.out` picks it up),
   and **re-score** the edges of `f_new`. Each non-`e` perimeter
   edge of `f_new` is looked up in the heap-table (via a per-edge
   "input-index" stored as the edge's `BM_elem_index`); if it's
   still in the heap, its cost is recomputed (the dihedral may have
   shifted because the merged face's normal differs from the
   pre-merge `f_a` or `f_b` normal) and its heap position updated.
5. **If merge failed:** the heap node's cost is set to `COST_INVALID`
   in place. The node stays in the heap and in the heap-table, so the edge waits at
   the bottom until a later merge re-scores it. Step 4 does that whenever the edge
   is on the outline of a merged face. The edge then has a real cost again, and is
   popped and tried again if that is below the limit.

   Example: `[0, 1, 5, 2]`, `[0, 2, 4, 5, 3]` and `[0, 3, 5, 1]`, nearly flat, with
   candidates `{0, 2}` and `{0, 3}`, of which `{0, 2}` has the lower cost. Its two
   faces also share vertex 5, so its join is refused. The merge across `{0, 3}` makes
   `[0, 2, 4, 5, 1]`, which shares `{1, 5}` with the first face, and re-scores
   `{0, 2}`. The second try succeeds and one face is left, `[2, 4, 5]`. With
   `{0, 2}` as the only candidate all three faces stay.

   The join is refused when the outline of the two faces is not one simple cycle
   ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.3), for example when they also
   share a vertex away from `e`. An edge whose faces an earlier merge has taken is
   not manifold, and step 2 stops it before the join.

   Both faces stay. If they ran the same way along `e`, the one that does not
   hold `e`'s radial entry is left reversed (§4.5 there). Its stored normal is not
   negated, and no cost is recomputed at this point. The pass reads the reversed
   winding in two places:

   - *A later merge.* An edge of that face keeps the cost it had. If it is
     popped, the join finds the face as it now runs.
   - *A later re-score* (step 4), when the face across the edge is the one that
     merged and the reversed face still stands. The edge has changed between
     contiguous and not, while the reversed face's stored normal has not turned, so
     the sign of its cost flips (§5.1). On a nearly flat pair the cost goes from
     about `−1` to about `+1`, and the edge is not merged. Under `BMO_DELIM_NORMAL`
     it can become a delimiter or stop being one.

   If the reversed face itself merges, step 4 computes the union's normal from the
   union's winding. The two agree again, and the edges of the union get their
   ordinary costs.

   Example: the flat faces `[0, 1, 2, 3]` and `[0, 1, 4, 2, 5]` run the same way
   along `{0, 1}` and share vertex 2. A strip of two quads, `[3, 2, 6, 7]` and
   `[7, 6, 8, 9]`, climbs gently from `{2, 3}`. The candidates are `{0, 1}`,
   `{2, 3}` and `{6, 7}`, and `{6, 7}` has a smaller fold than `{2, 3}`. The join
   across `{0, 1}` comes first, is refused and reverses the quad. The merge across
   `{6, 7}` re-scores `{2, 3}`, which then stays. Without `{0, 1}` in the
   input, both edges of the strip are merged.
6. **Loop.**

The pass also maintains a `BM_ELEM_TAG` flag on every mesh edge,
initially set to `BM_edge_is_wire(e)`. This flag is consulted by the
cleanup step (§5.4) to distinguish "edge was wire on entry" from
"edge became wire because of a merge".

### 5.3 The heap-table indexing trick

The pass uses an integer-indexed lookup from edge to heap-node:

- A `heap_table` array of length `einput_len` is allocated.
- Each edge `e` in the input is assigned `BM_elem_index(e) = i`,
  where `i` is its position in the input array.
- `heap_table[i]` is the heap-node pointer for `e`.
- When the pass needs to update an edge's cost (during the §5.2
  step 4 re-score), it looks up the edge's heap-node via
  `heap_table[BM_elem_index(e)]` and calls the heap's "update
  node value" primitive directly — no heap search needed.
- When an edge is merged, its node leaves the heap and its `heap_table`
  slot is nulled, so subsequent re-scores skip it. An edge whose merge
  failed keeps both (§5.2 step 5).

This is the standard "tagged-pointer heap" pattern Blender uses
across many of its priority-driven mesh operators (decimation,
beautify-fill, etc.). The dirty-bit invariant the loopmesh side
must preserve: after the edge pass, `BM_elem_index` on the input
edges is set to "dirty" (the values are no longer meaningful
indices into the input array) and the mesh's `elem_index_dirty`
bit for edges is set. The vert pass independently invalidates
the vert index table the same way.

### 5.4 Cleanup after the edge pass

Once the loop exits, the pass sweeps the mesh:

1. Iterate every edge in the mesh.
2. If the edge has become wire (`BM_edge_is_wire(e)` is true) and
   was *not* marked wire on entry (the `BM_ELEM_TAG` is false),
   kill it. Then, if either endpoint vert is now isolated (`v.e ==
   null`), kill the vert too — but **also** clear the vert's slot
   in the vert-pass's input array (looked up via a reverse table
   from `BM_elem_index(v)` to the input position) so the vert pass
   doesn't try to operate on a freed vert.

The reverse-table trick mirrors the edge-pass's `heap_table` —
both are integer-tag indirections through `BM_elem_index`. The vert
pass's own indexing is set up at the start of §6.

This cleanup catches the case where a face-merge orphans a perimeter
edge: e.g. two coplanar quads sharing two edges (a "lens" topology
that occurs after some merges) — the second merge consumes the
intermediate face entirely, leaving a perimeter edge with no
adjacent face. The cleanup kills it, and if its endpoints had no
other incident edges, kills them too.

### 5.5 The equal-cost pop order

Tied costs are common. Edges between flat faces that all store the same normal
have the same cost, bit for bit. For a stored normal of `(0, 0, 1)` it is `−1.0`.
For other normals it can be a neighbouring float (§4), and the edges still tie as
long as the stored normals are identical. Normals computed from different faces
of one plane can differ in the last bits, and then the
costs can differ too and the cheaper edge pops first. The order among tied
candidates is observable.

**Why it is observable.** Each merge copies its per-face data from the
face on the popped edge's *radial entry*, the first-passed-loop donor
rule of [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §3.1. And this
operator's merge is a member of the **face-join family**, which
**constructs** its union as a new face
([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face
join"); constructing a face mints a fresh loop on every perimeter edge
and so — by the radial **append** rule
([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5) —
re-seats the *merged* face onto the radial entry of every perimeter edge
it now owns. So a chain of merges along a strip
is a **donation chain**: the face whose customdata survives to the end
depends on which edge popped first, second, third. Two orders that
produce the same final topology can still produce different surviving
per-face attributes. This is the axis §11 previously declared out of
contract; it is *in* contract, and the rest of this section states it.

> **Where the re-seat comes from — and why extrude does *not* get it.**
> The re-seat this section depends on is **not** a rule about joining.
> It is an emergent consequence of **constructing a face**: no operator
> in the model ever assigns a radial entry, and entries move only by
> §6.5's append and removal rules
> ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5, "There
> is no third rule"). The face-join family constructs, so it re-seats.
> The **Euler** join-face-kill-edge
> ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.4) reuses
> a face handle and re-splices loops in place, so it mints nothing and
> re-seats nothing — which is exactly why extrude's wall absorption
> ([`EXTRUDE.md`](EXTRUDE.md) §7.3), the one operator built on that Euler
> primitive, leaves its perimeter entries untouched. This operator's
> donor fingerprint and extrude's untouched entries are **not** in
> tension; they are the same rule read at two different call sites. An
> implementation that hoists the re-seat into a shared join primitive
> gets this section right and breaks §7.3.

#### 5.5.1 It is a heap artifact — and the heap is fully specified

The order is **not** a geometric or topological rule. It is a
deterministic artifact of the specific priority queue the operator is
built on: an **array-backed binary min-heap** with three tie
conventions that, together, fix the order completely.

1. **Insertion promotes ties.** A new node is appended at the array's
   tail and sifted up. The sift-up stops only when the parent is
   **strictly cheaper**; on an exact tie it *swaps*. So a newly
   inserted node whose cost ties everything already in the heap climbs
   **all the way to the root**, pushing every node on its root-path one
   step down that path.

2. **Extraction does not sink ties.** Removing the root moves the
   array's **last** node into the root slot and sifts it down. The
   sift-down descends only into a **strictly cheaper** child; on an
   exact tie it stays put. So under a full tie the node that was at the
   array's tail becomes — and remains — the new root.

3. **A re-score to an unchanged value is a no-op.** The re-score of
   §5.2 step 4 sifts up on a strictly smaller cost and down on a
   strictly larger one; an equal cost touches nothing. If the merged faces
   keep the stored normal `(0, 0, 1)`, every re-score gives `−1.0` again, so
   the merges leave the order of the remaining nodes to conventions 1 and 2.

Note also that the pass never calls a general "pop" — it *peeks* the
root, and on a successful merge removes **that** node (§5.2 step 4). On
a tie that is the same thing as popping the root, so convention 2
governs.

The consequence, for `m` candidates whose costs are all exactly equal
and whose input-array slots are `0 .. m`:

```rust
// The post-build array layout. `tree[i]` holds an input slot.
fn tied_heap_layout(m: usize) -> Vec<usize> {
    let mut tree = Vec::new();
    for slot in 0..m {
        tree.push(slot);              // appended at the tail …
        let mut i = tree.len() - 1;
        while i > 0 {                 // … then promoted to the root,
            let parent = (i - 1) / 2; //    because every swap is a tie.
            tree.swap(parent, i);
            i = parent;
        }
    }
    tree
}

// The pop order. The root goes first; thereafter each extraction hoists
// the array's current tail into the root, where it stays (ties don't sink).
fn tied_pop_order(m: usize) -> Vec<usize> {
    let tree = tied_heap_layout(m);
    let mut order = vec![tree[0]];
    order.extend((1..m).rev().map(|i| tree[i]));
    order
}
```

Spelled out for the first few `m`:

| `m` | post-build array | **pop order (input slots)** | reverse-input-index order |
|---|---|---|---|
| 1 | `[0]` | `0` | `0` |
| 2 | `[1,0]` | `1, 0` | `1, 0` |
| 3 | `[2,0,1]` | `2, 1, 0` | `2, 1, 0` |
| 4 | `[3,2,1,0]` | **`3, 0, 1, 2`** | `3, 2, 1, 0` |
| 5 | `[4,3,1,0,2]` | **`4, 2, 0, 1, 3`** | `4, 3, 2, 1, 0` |
| 6 | `[5,3,4,0,2,1]` | **`5, 1, 2, 0, 4, 3`** | `5, 4, 3, 2, 1, 0` |
| 7 | `[6,3,5,0,2,1,4]` | **`6, 4, 1, 2, 0, 5, 3`** | `6, 5, 4, 3, 2, 1, 0` |
| 8 | `[7,6,5,3,2,1,4,0]` | **`7, 0, 4, 1, 2, 3, 5, 6`** | `7, 6, 5, 4, 3, 2, 1, 0` |

#### 5.5.2 The trap: "last in, first out" is only true up to `m = 3`

The two rightmost columns agree for `m ≤ 3` and diverge from `m = 4`
onward. **An implementation calibrated on a two- or three-way tie will
conclude the rule is "reverse input index" (LIFO among equals) and will
be wrong on every larger tie.** The highest-index candidate *does*
always pop first — that much is genuinely LIFO, and it is convention 1
in action — but from the second pop onward the order is a walk *down*
the post-build array, not a walk down the input indices.

There is no shorter closed form worth trusting — the second pop is slot
`0` at `m = 4` and `m = 8` but slot `2` at `m = 5` and slot `4` at
`m = 7`. The honest statement of the rule is **"simulate the heap"**:
run the twelve lines of §5.5.1 rather than reach for a comparator.

#### 5.5.3 What an implementation must do

The order is reproducible **only** by reproducing the heap's tie
conventions. It is *not* reachable by any tie-breaking comparator over
a total order (`(cost, input_index)` ascending or descending, or any
other fixed key): a total-order heap has no ties at all, so its pop
order among equal costs is a *sorted* sequence in the tiebreak key —
and `3, 0, 1, 2` is not sorted under any key that doesn't already
encode the answer.

So a parity implementation needs an **indexed array binary min-heap**
of its own, with:

- `insert(cost, payload) -> node` — append at the tail, sift up,
  swapping unless the parent is *strictly* cheaper (ties swap).
- `remove(node)` — swap the node up to the root along its parent chain
  unconditionally, then hoist the array's tail into the root and sift
  down, descending only into a *strictly* cheaper child (ties stay).
  When both children are cheaper than the node, it swaps with the
  cheaper one, or with the left one if they are equal.
- `pop() -> payload` — `remove` on the root. The array's tail moves to the
  root and sifts down as above.
- `update(node, cost)` — sift up when strictly cheaper, sift down when
  strictly costlier. When equal, the node stays where it is.
- `peek_root()` — for the §5.2 / §6.2 step-1 gate.

plus the `heap_table[input_slot] -> node` indirection of §5.3, so a
re-score is an in-place `update` and not a re-insertion. (A
"lazy-deletion" heap that pushes a *duplicate* entry on re-score
instead of updating in place changes the array layout and therefore the
tie order, even with matching comparators — the update must be
in-place.)

Everything above applies verbatim to the **vert pass** heap (§6.2),
which is the same structure with a different payload and cost function.
The vert pass inserts only the non-null surviving slots of the input
array (§5.4), so its `m` is the count of survivors, and the slot numbers
its tie order is stated in are the *heap insertion positions*, not the
original input indices.

#### 5.5.4 Worked, oracle-confirmed trace

Take the flat `n`-quad strip of §2, generalised: quads `f_0 … f_{n−1}`
left to right, interior edges `e_0 … e_{n−2}` (with `e_i` between `f_i`
and `f_{i+1}`), fed to the operator as the edge candidate array in
left-to-right order, empty vert set, `angle_limit = π/2`.

```
   f_0    e_0   f_1    e_1   f_2    e_2   f_3    e_3   f_4
 +------+------+------+------+------+------+------+------+
 |      |      |      |      |      |      |      |      |
 |      |      |      |      |      |      |      |      |
 +------+------+------+------+------+------+------+------+
   input slot:  0            1            2            3
```

The strip lies in the plane `z = 0`. Its unit quads and the faces merged from
them store the normal `(0, 0, 1)`, so every `e_i` scores exactly `−1.0`, the heap
is fully tied, and §5.5.1 applies. Give each `f_i` a distinct per-face customdata
value; after the sweep the mesh is a single face, and that face's customdata names
the edge that popped first and the donation chain that followed. This makes the
pop order directly readable off the oracle.

For `n = 5` (`m = 4`, the smallest tie that discriminates), the pop order
is `e_3, e_0, e_1, e_2`:

| step | popped | entry of the popped edge | merge | re-seat |
|---|---|---|---|---|
| 1 | `e_3` | `f_4` | `f_3 ∪ f_4 → A` (donates `f_4`) | `e_2`'s entry ← `A` |
| 2 | `e_0` | `f_1` | `f_0 ∪ f_1 → B` (donates `f_1`) | `e_1`'s entry ← `B` |
| 3 | `e_1` | `B` | `B ∪ f_2 → C` (donates `f_1`) | `e_2`'s entry ← `C` |
| 4 | `e_2` | `C` | `C ∪ A → D` (donates `f_1`) | — |

Surviving customdata: **`f_1`**. Under a reverse-input-index tie-break
the order would be `e_3, e_2, e_1, e_0`, the chain would run right-to-left
from `e_3`'s entry, and the survivor would be **`f_4`**. Under an
ascending-index tie-break the survivor would also be `f_1` — so `m = 4`
separates the heap artifact from reverse-index but *not* from ascending;
`m = 2` separates it from ascending but *not* from reverse-index. Only
the whole family separates all three.

The oracle's donor for the natural (left-to-right) input, and what each
candidate rule predicts:

| `m` (`= n−1`) | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| **oracle donor** | `f_1` | `f_2` | `f_3` | `f_1` | `f_1` | `f_6` | `f_5` | `f_1` |
| heap artifact (§5.5.1) | `f_1` | `f_2` | `f_3` | `f_1` | `f_1` | `f_6` | `f_5` | `f_1` |
| reverse input index | `f_1` | `f_2` | `f_3` | `f_4` | `f_5` | `f_6` | `f_7` | `f_8` |
| ascending input index | `f_1` | `f_1` | `f_1` | `f_1` | `f_1` | `f_1` | `f_1` | `f_1` |

The §5.5.1 simulation reproduces the oracle at every `m` from 1 to 8,
and continues to reproduce it when the candidate array is fed in a
*permuted* order (which relabels input slots without changing the mesh)
— confirming that the order is a function of the input **slot** through
the heap, and nothing else. Both facts are pinned by
`dissolve_limit_equal_cost_pop_order_matches_bli_heap_simulation` and
`dissolve_limit_equal_cost_four_way_tie_is_not_reverse_input_index` in
`bmesh-compat-tests/tests/op_dissolve_limit.rs`.

---

## 6. The vert pass

After the edge pass exits and cleans up, the operator turns to the
vert candidate set. The flow branches on `use_dissolve_boundaries`:

- If `use_dissolve_boundaries == false` (the default): run the
  heap-driven sweep of §6.1–§6.3 (this section).
- If `use_dissolve_boundaries == true`: run the unconditional sweep
  of §7 instead.

### 6.1 The cost function

For each candidate vert `v` that survived the edge-pass cleanup
(i.e. is not `null` in the input array — §5.4):

- Compute the vert's `corner_angle`. For a vert
  whose disk cycle has exactly two edges and the two edges' "other
  endpoints" are `a` and `b`, this is the **supplement** of the
  angle subtended at `v`: `corner_angle = π − angle(a − v, b − v)`.
  The supplement convention is what makes a **collinear** corner the
  cheapest: when `v` sits exactly on the straight line through `a`
  and `b`, the subtended `angle(a − v, b − v)` is ≈ π, so
  `corner_angle ≈ 0` — the smallest possible cost, popped first. A
  sharp 90° corner subtends `angle(a − v, b − v) ≈ π/2`, so
  `corner_angle ≈ π/2`; a fold-back where the two edges nearly
  overlap subtends ≈ 0, so `corner_angle ≈ π` — the most expensive.
  This matches the worked examples of §2 and §8 (straight side
  verts have corner angle ≈ 0) and the supplement convention used
  for the analogous blended angle in
  [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §5.2.1. A vert with more or
  fewer than two incident edges has no such corner, and its `corner_angle` is
  `π/2`. The modulation below still applies to it.

- If `v.e` is **manifold** *and* `v` is not a delimiter vert:
  modulate the cost by the dihedral angle of `v.e`:

  ```
  // unsigned angle between the stored normals of v.e's two faces, [0, π]
  e_angle = face_angle(v.e)
  cost = ((corner_angle / (π/2)) * (e_angle / (π/2))) * (π/2)
  // equal to corner_angle * e_angle / (π/2) in exact arithmetic; the f32 steps are below
  ```

  This scales both inputs into the unit interval `[0, 1]` (using
  π/2 as the unit), multiplies them, then re-expands back to
  radians. The geometric intent: a vert is "easy to dissolve" only
  if *both* the corner angle (collinearity of its two edges) and
  the surrounding dihedral (coplanarity of the faces it sits on)
  are small. With the supplement convention of §6.1, a collinear
  pass-through vert has `corner_angle ≈ 0`; the moment its two
  edges bend away from collinear, `corner_angle` grows toward π/2
  (a right-angle bend) and beyond. A vert lying across a sharp
  dihedral ridge — where the two faces it sits on fold sharply but
  its two edges still run nearly straight along the ridge crest —
  has a small corner angle on its own, yet the large `e_angle`
  dihedral term drives the modulated cost up, so the multiplicative
  form rejects it. Conversely, a vert whose two edges bend sharply
  in the plane is rejected by the large `corner_angle` term even if
  the surrounding faces are coplanar.

- Otherwise (`v.e` non-manifold, or `v` is a delimiter): cost is
  just `corner_angle` (un-modulated). The delimited vert's corner
  angle is the only thing that matters; the dihedral modulation is
  skipped because the dihedral across a delimited edge is
  "meaningless" by the caller's own declaration that the delimiter
  is not to be crossed.

**How the two angles are computed.** Both use one single-precision function on
two vectors that are already unit length or zero:

```rust
fn angle_between_units(p: Vec3, q: Vec3) -> f32 {
    if p.dot(q) >= 0.0 {
        2.0 * ((p - q).length() / 2.0).clamp(-1.0, 1.0).asin()
    } else {
        PI - 2.0 * ((p + q).length() / 2.0).clamp(-1.0, 1.0).asin()
    }
}

// The zero vector if the squared length is at most 1e-35.
fn unit_or_zero(d: Vec3) -> Vec3 {
    let squared = d.dot(d);
    if squared > 1e-35 { d * (1.0 / squared.sqrt()) } else { Vec3::ZERO }
}

corner_angle = PI - angle_between_units(unit_or_zero(v - a), unit_or_zero(v - b));
e_angle = angle_between_units(f_a.no, f_b.no); // as stored, not normalized again
cost = ((corner_angle * (1.0 / HALF_PI)) * (e_angle * (1.0 / HALF_PI))) * HALF_PI;
```

`PI` and `HALF_PI` are the nearest `f32` values, `dot` sums in the order `x`, `y`,
`z`, and no operation is fused. Swapping the two vectors gives the same bits, so
it does not matter which edge or face comes first.

The form matters near `0`. If the two unit directions are exact opposites, `p + q`
is zero and the corner costs exactly `0`. Otherwise rounding gives an exactly
straight corner a cost of a few `1e-7` at most. An arccosine of the dot product
turns one rounding step in the cosine into `3.5e-4` radians, so it can put a
straight corner above a small limit.

A zero vector gives a fixed angle, never NaN:

| Input | Angle |
|---|---|
| both edges have zero length | `corner_angle = π` |
| one edge has zero length | `corner_angle = 2π/3` |
| both stored normals are zero | `e_angle = 0` |
| one stored normal is zero | `e_angle = π/3` |

**A candidate without exactly two edges** costs, from its `corner_angle` of `π/2`:

| `v.e` and `v` | Cost | In the loop |
|---|---|---|
| `v.e` manifold, `v` not a delimiter | the dihedral of `v.e` (`π/2 * e_angle / (π/2)`), so `0` between faces with the same normal | popped if below the limit; §6.3 then rejects it and its cost becomes `COST_INVALID` |
| `v.e` boundary, wire or non-manifold, or `v` a delimiter, or no edge at all | `π/2` | never popped, since the limit is at most `π/2` and the gate is strict |

Such a vert is never collapsed while it lacks two edges. Its cost still affects
the result, because it takes part in the §5.5 heap layout and so in the order of
the other candidates' ties. For example, two neighbouring corners `c0` and `c1`
of an octagon each turn by 45°, and collapsing either raises the other above a
limit of 50°. Given `[c0, c1]`, the pass pops `c1` and leaves `c0`.
Add a third candidate `x` that has three edges and a flat `v.e`:

```
insert c0, c1, x     [x, c0, c1]     x costs 0 and climbs to the root
pop x, reject it     [c0, x, c1]     x sinks below the left of two equal children
pop c0                               c0 collapses, and c1 stays
```

The `π/2` cost differs from `COST_INVALID` as well. A guard-rejected candidate
sinks below a `π/2` node but not below a `COST_INVALID` one. If a removal then
moves the array's tail, and §6.2 step 6 revives the rejected candidate, it climbs
from another position and changes the order of later ties.

### 6.2 The pop-and-collapse loop

The loop is structurally identical to §5.2 but with a different
cost-function and a different per-pop surgery:

1. **Pop check.** Peek the heap's top. If empty or the top's cost
   is **≥** `angle_limit_used`, exit. (The vert-pass comparison is
   in radians directly, not negated-cosine.) Equal-cost ties resolve
   exactly as in the edge pass — same heap, same tie conventions
   (§5.5). Straight verts tie at `0` if the normalized directions of their
   two edges are exact opposites, or if `v.e` is manifold, not delimited, and
   its faces store normals that are equal bit for bit.
2. **Pop and re-verify.** Pop `v`. Test the **degeneracy guard**
   (§6.3). If degenerate,
   set the heap node's cost to `COST_INVALID` and continue (don't
   collapse).
3. **Collapse.** Collapse `v` along `v.e` with the vert-collapse of
   [`../BMESH_API.md`](../BMESH_API.md) §5, deleting `v` and removing any
   doubled face the merge leaves. The two incident edges merge into one
   survivor `e_new`; the vert is killed.
4. **Refresh the normals.** Recompute the stored normal of every face around
   `e_new`, all of them before any re-score. Steps 5 and 6 read these normals
   for `e_angle`. An endpoint scored with the old ones can land on the other
   side of the limit.
5. **Re-score the endpoints.** For each endpoint vert of `e_new` that is still
   in the heap, recompute its cost and update its node. Its corner angle has a
   new far end, and its dihedral may have changed.
6. **Re-score around the faces (degeneracy reopening).** Take the loops of
   `e_new`'s radial cycle in order from its entry. For each such loop `l`, walk
   the corners of its face from `l.next.next`, in the face's own direction, and
   stop before `l.prev`. Re-score a visited vert only if it is still in the heap
   and its cost is `COST_INVALID`.

   The walk leaves out three corners: the two ends of `e_new` and the corner
   just before it, `l.prev`. If the vert at `l.prev` was rejected, this
   collapse does not reopen it, unless the walk of another loop reaches it. A
   later collapse still can. In a triangle `l.next.next` is `l.prev`. The stop
   test runs after the step, so there the walk visits all three corners,
   `l.prev` first.

   The order of the walk decides ties. Updating a rejected vert to a real cost
   lifts it past equal costs (§5.5.1), so of two verts reopened at the same cost
   the one visited last can pop first. The start depends on `e_new`, not on the
   face's first loop.
7. **Loop.**

### 6.3 The degeneracy guard

The degeneracy guard is a pre-collapse predicate on `v` that
prevents collapses which would produce **self-intersecting** faces
or **flipped corners**. The predicate runs three sub-checks:

1. **Edge-pair check.** If `v` does not have exactly two incident
   edges, the guard reports degenerate. §6.1 lists which of these verts get
   this far.
2. **Wire passthrough.** If either incident edge of `v` is wire,
   return `false` (allow the collapse — wire edges have no face
   geometry to invalidate).
3. **Straight-corner cutoff.** Normalize the two edge directions `v − a` and
   `v − b` and take their dot product `c`, all in single precision. `c` is the
   cosine of the subtended angle, not of the supplement `corner_angle` that the
   cost uses. If `|c| ≥ 1 − ε`, with `ε = 2⁻²³` (`1.1920929e-7`, the
   single-precision machine epsilon), skip the ear check and allow the collapse.

   `1 − ε` is two floats below `1`, so the check is skipped only on corners that are
   straight almost to the last bit. In exact arithmetic the cutoff is a turn of `4.9e-4`
   radians, or 0.028°. Rounding in the two normalizations moves it either way.
   Above a turn of about `9e-4` radians the ear check always runs. Below that,
   the corner's direction and edge lengths also decide. The check is usually
   skipped on the straightest corners, but it can run even on an exactly straight
   one: with the edges along `+(0, 1, 15)` and `−(0, 1, 15)`, `|c|` is three
   floats below `1`. The absolute value makes the same cutoff apply to a
   spike, whose two edges run back over each other.

   The width of the cutoff decides whether a shallow corner collapses. Take a
   corner that turns by 0.46°, with another vertex of the face halfway up its
   ear. The ear check runs, finds that vertex and keeps the corner. If it were
   skipped, the new edge would pass on the far side of that vertex and the face
   would cross itself. A corner at `(0, 0, 0)` with neighbours `(±1, 1e-4, 0)`, a
   turn of 0.011°, has `|c| = 1` and does collapse, even with a vertex of its
   face at `(0, 5e-5, 0)` in its ear.

   If `|c| < 1 − ε`, for every face that
   touches the to-be-merged corner with more than 3 corners, run the
   per-face ear check on each of the face's corners at `v`. It performs two
   checks against the **ear triangle**
   `(prev, v, next)` — the triangle formed by `v` and its two
   loop-neighbours, which is the area swept up by replacing the two
   edges through `v` with the single weld edge `prev → next`:
   - **Adjacent-corner non-flip.** For each of the two ear-adjacent
     corners (`prev` and `next`) that is *not* itself an edge-pair
     vert, check that the corner does not change orientation when the
     weld edge replaces the old corner edge. For `prev`, with `before` the
     corner before it, compare the sign of the 2D cross product of
     `(before, prev, v)` with that of `(before, prev, next)`. For `next`,
     with `after` the corner after it, compare `(after, next, v)` with
     `(after, next, prev)`. The sign has three values: negative, zero and
     positive. Any difference is degenerate, so a weld edge exactly in line
     with the neighbouring edge rejects the collapse unless the old corner
     was straight too.

     Because an exact zero decides here, the arithmetic is part of the rule.
     Project the face's corners as the next check does: subtract the position
     of `v` first, then take the dot product with each axis. For the triple
     `(outer, corner, other)`, where `corner` is `prev` or `next`, both
     differences are taken from `corner`:

     ```rust
     fn side(outer: Vec2, corner: Vec2, other: Vec2) -> f32 {
         let to_outer = outer - corner;
         let to_other = other - corner;
         to_outer.x * to_other.y - to_other.x * to_outer.y
     }
     ```

     Every step is rounded to `f32`, with no fused multiply-add. Swapping the
     two differences negates the result exactly, so it changes no comparison.
     Taking the differences from another of the three points can round a
     nearly straight triple to a different sign, or to zero.
   - **Point-in-triangle.** Project the ear triangle into the 2D axis
     frame of the face's stored normal, the frame of
     [`../BMESH.md`](../BMESH.md) §10.1.1. A zero stored normal drops `z`, as
     a normal of `+z` does. Positions are taken relative to `v` for precision.
     Flip the triangle to a consistent winding if it came out concave. Then,
     for every other corner of the face, test whether its vert lies inside
     the ear triangle. A vert exactly on the triangle's boundary counts as
     inside. If any does, the new edge would cut that vert off, and the
     corner is degenerate.

     Only three corners are left out: the one at `v` being tested, and the
     ones before and after it. If the face visits `v` a second time, as in the
     middle of a spur that it runs along and back, that other corner is tested.
     It lies on the tip of the ear, so the collapse is always rejected once the
     ear check runs. Such a vert collapses only past the cutoff above, for
     example where the spur folds straight back on itself.
   - Returns `true` (degenerate) on the first failure of either
     check.
4. **Otherwise** (corner past the cutoff, or all faces tri / ears
   clear): return `false` (allow).

The geometric upshot of step 3: the guard fires precisely when the
candidate vert sits at a corner whose **ear triangle swallows another
vertex of the same face** (or whose collapse would flip an adjacent
corner). This is achievable on a single n-gon (n ≥ 5) with one
*wide-open* corner — small enough corner cost to pass the angle gate
and be popped — that has a witness vertex sitting inside its ear. The
witness can be a sharp dent that never passes the angle gate on its own
(the plain guard-fires case), or — as the reopening case below needs —
a *second* wide-open corner that is itself a clean candidate but
happens to sit inside the first corner's ear. See the worked
"degeneracy guard" cases in §8.

The guard's purpose is to keep the operator's output topologically
clean. A degenerate vert is *not removed from the heap*; instead its
cost is set to `COST_INVALID`, and the §6.2 step 6 loop may
reactivate it later if a *separate* collapse — one for which the
degenerate vert is a **non-endpoint** of the welded edge (endpoints are
handled by step 5) — removes whatever was occupying its ear, resolving
the degeneracy (§8 "degeneracy reopening").

---

## 7. The `use_dissolve_boundaries` sweep

When `use_dissolve_boundaries == true`, the §6 heap-driven vert pass
is replaced by a much simpler **unconditional linear sweep**:

```
for each vert v in the candidate set:
    if v is non-null AND BM_vert_is_edge_pair(v):
        BM_vert_collapse_edge(bm, v.e, v, delete=true, ..., true);
```

There is no heap, no cost function, no angle test, no degeneracy
check. Every still-edge-pair candidate is collapsed in the input
array's iteration order.

The semantic intent: "after the edge pass has merged as many
faces as it could, sweep the entire vert candidate set and collapse
any edge-pair vert outright — including boundary verts whose two
edges sit on the mesh perimeter". Without this flag, the heap-based
vert pass would refuse to collapse a boundary edge-pair vert with a
sharp angle (because the corner-angle cost would exceed the limit);
*with* the flag, those boundary verts collapse anyway. The shortcut
is most useful in mesh-cleanup workflows where the caller has
already vetted the input set externally (e.g. by hand-selecting a
ring of verts to "smooth out").

The trade-off: the unconditional sweep ignores the per-vert
degeneracy guard, so a caller passing a too-aggressive input set
can produce self-intersecting faces. This is part of the flag's
documented behaviour — the caller takes responsibility for the
input.

---

## 8. Edge cases and worked scenarios

Cases worth calling out:

- **Empty `edges` AND empty `verts`.** Both passes' heaps are
  empty; the pop loop exits immediately. Cleanup runs but has
  nothing to sweep. No-op.

- **Empty `edges`, non-empty `verts`.** Edge pass exits
  immediately; cleanup is a no-op for edges but may iterate verts.
  Vert pass runs normally and may collapse some verts.

- **Non-empty `edges`, empty `verts`.** Edge pass runs normally;
  vert pass has nothing to do. Useful for "merge coplanar faces but
  leave all vert connectivity intact".

- **`angle_limit = 0`.** The vert pass collapses nothing. The edge pass
  merges only across an edge whose cost rounds below `−1`, which can happen on
  an exactly flat edge in a tilted plane and does not in the plane `z = 0` (§4).
  To leave the mesh alone, pass empty sets or do not call the operator.

- **`angle_limit = π/2` (or larger).** Per §4 the value is
  clamped to π/2. The edge pass pops every non-delimited
  non-fold-back edge; the vert pass pops every non-degenerate
  edge-pair vert with a low-enough modulated cost. This is the
  default-equivalent "limited dissolve" parameter set.

- **`angle_limit` very small (e.g. 0.001 rad).** Only true-flat
  (within float-noise) edges and true-collinear verts pass the
  gate. Useful for "remove the diagonals of a triangulated quad
  mesh but preserve everything that has any curvature at all".

- **Coplanar 4-quad strip, default parameters, no delimit.** All
  three interior edges have `dot(no_a, no_b) = 1` so cost = `−1`,
  all popped in the fully-determined tie order of §5.5 (which,
  at a 3-way tie, happens to be reverse input index — the
  coincidence §5.5.2 warns about). The topology of the result does
  not depend on the order, but the surviving face's customdata
  does. The six straight side verts then have
  corner angle `0` and sit on the boundary of the merged face, so all
  six pop and collapse. Final state: one quad with `4 V, 4 E, 1 F`
  out of an initial `10 V, 13 E, 4 F`. Net `−6 V, −9 E, −3 F`.

- **Folded-pair fixture (two quads sharing an edge with 90°
  dihedral) at `angle_limit = π/4`.** The shared edge has
  `dot(no_a, no_b) = 0`, so `cost = 0`. The threshold is
  `−cos(π/4) = −0.707`, so the edge is never popped and the mesh is
  unchanged. At `angle_limit = π/2` the threshold is `4.37e-8` (§4).
  The edge passes, and the two quads merge into one bent face.

- **Strip with one sharp ridge (e.g. 4 coplanar quads with one
  60° fold between quads 2 and 3) at `angle_limit = π/4`.** The
  three interior edges have costs `[−1, −0.5, −1]`, with
  `−cos(60°) = −0.5` at the ridge. The threshold is
  `−cos(π/4) ≈ −0.707`, so the two flat edges are popped and the
  ridge is not. Two of three interior edges
  dissolve, the sharp ridge survives. Then in the vert pass, the
  straight side verts of the two flat halves collapse. The two verts at
  the ends of the ridge have three edges and stay.

- **`delimit = MATERIAL`, two coplanar quads with different
  material indices.** The shared edge would have `cost = −1`
  without delimit, but with `delimit & MATERIAL` set, the
  delimiter check sees `f_a.mat_nr != f_b.mat_nr` and returns
  true, so cost is `COST_INVALID`. The edge is never popped.
  The mesh is unchanged even at `angle_limit = π/2`.

- **`delimit = NORMAL` on a non-contiguous coplanar pair (two
  coplanar quads with opposite winding).** Without `NORMAL`, the
  cost is `+dot(no_a, no_b)` because the edge is non-contiguous;
  the two normals are antiparallel, so `dot = −1`, and `cost =
  −1` — the edge would be popped. With `NORMAL`, the delimiter
  check returns true, the cost is `COST_INVALID`, and the edge
  survives. The bit's purpose is to preserve winding-discrepant
  boundaries even when they look "geometrically flat".

- **`delimit = SEAM` with no SEAM-flagged edges.** Every edge's
  delimiter check sees no SEAM flag set, so no delimiter fires.
  Behaves exactly as `delimit = 0`. The pre-pass §3.1 UV
  auto-clear has *no analogue* for the other bits — SEAM is
  always tested, just always returns false.

- **`delimit = UV` with zero UV layers.** Per §3.1, the bit is
  silently cleared before the pass runs. Behaves exactly as
  `delimit = 0`.

- **`delimit = SEAM | MATERIAL | SHARP` simultaneously.** Any
  one delimiter is sufficient — the check is `delim_set &
  (SEAM_test | MATERIAL_test | SHARP_test) != 0`. A SEAM-flagged
  edge between two same-material smooth faces is delimited; so is
  a material-boundary edge between two non-SEAM smooth faces;
  etc. The combined mask rejects the *union* of the individual
  rejections.

- **A candidate vert that the edge pass orphaned** (the cleanup
  killed it because it became isolated). §5.4 cleared its slot
  in the vert input array; the vert pass sees `null` at that
  index and skips it. No use-after-free.

- **A candidate vert whose `v.e` was non-manifold on entry but
  became manifold after the edge pass.** The cost was computed
  *during the vert pass*, after the edge pass's cleanup, so the
  cost uses the *post-edge-pass* topology. If the vert is now an
  edge-pair, the corner-angle cost is real; if it has more
  incident edges, `corner_angle` is `π/2`, and the cost is the dihedral of
  `v.e` if that is manifold and `v` is not a delimiter (§6.1).

- **A candidate vert that is delimited by a non-manifold edge.**
  §6.1 routes it to the un-modulated form (the dihedral
  modulation requires manifold `v.e`). The corner angle alone
  determines whether it gets popped — which is permissive,
  letting an "easy" collinear corner collapse even at a
  delimiter.

- **Degeneracy guard fires (single concave n-gon).** Take a
  single pentagon with one wide-open corner `v0` whose ear
  triangle `(v_prev, v0, v_next)` contains another vertex `w` of
  the same face. `v0`'s corner is open enough that its
  unmodulated cost (it sits on a single face, so `v0.e` is a
  boundary edge → non-manifold → cost is the §6.1 `corner_angle`,
  which is small for an open corner) is well below `π/2` and the
  heap pops it. But the corner is *not* nearly straight, so §6.3
  step 3 runs the 2D test, finds `w` inside the ear, and returns
  `true` (degenerate). The collapse is skipped, `v0`'s heap node
  is set to `COST_INVALID`, and the mesh is unchanged. The
  distinguishing observation: an otherwise-identical fixture with
  `w` *lifted out* of the ear collapses `v0` normally — the only
  difference is whether a vertex occupies the ear, isolating the
  guard from the angle gate. This is illustrated on a pentagon for
  brevity; the reopening case below uses an octagon for room.

- **Degeneracy reopening (§6.2 step 6).** Extend the principle of
  the previous case so the witness `w` can be evicted from `v0`'s
  ear by a *separate* collapse — one that does **not** touch
  `v0`'s incident edges. This is what distinguishes step 6 from
  step 5. After any collapse, the **two endpoints** of the newly
  welded edge are re-scored unconditionally by step 5 (which can
  revive a `COST_INVALID` node), while step 6 re-scores only
  the other perimeter verts that its walk visits, and only the ones that
  were `COST_INVALID`. So to land in step 6, `v0` must be a
  **non-endpoint** of the triggering collapse's weld edge, which
  rules out collapsing `v0`'s loop-neighbour (that would weld an
  edge with `v0` as an endpoint, reviving `v0` via step 5, not
  step 6).

  The clean construction makes the **witness itself** the
  triggering candidate. Give `w` its own wide-open corner with an
  empty ear, and position `w` geometrically inside `v0`'s ear but
  **not adjacent to `v0`** (its loop-neighbours are two other
  verts, neither of which is `v0`). Two candidate verts: `v0` (the
  guard-blocked open corner, cheaper cost, pops first) and `w`
  (the witness, also a clean candidate, more expensive but still
  below `π/2`). Pop order: `v0` pops first → guard fires (because
  `w` is in its ear) → demoted to `COST_INVALID`. Then `w` pops →
  collapses cleanly → `w` vanishes from the polygon, so `v0`'s ear
  — whose shape is *unchanged* because `v0`'s neighbours were never
  touched — is now empty. The step-5 re-score touches only the two
  endpoints of `w`'s weld edge (neither is `v0`); `v0` is reached
  by the **step-6** loop, which walks the merged face's perimeter,
  finds `v0` as a non-endpoint that was `COST_INVALID`, and
  re-evaluates it. `v0` pops again, the guard re-runs against the
  now-clear ear, and the collapse succeeds. Net: both verts
  collapse. The contrast: feeding only `v0` (without `w` as a
  candidate) removes nothing — nothing evicts the witness, so the
  guard fires permanently. Because `w` is non-adjacent to `v0`,
  `v0`'s revival cannot be step 5 (which only touches `w`'s
  weld-edge endpoints) — it is unambiguously step 6.

- **`use_dissolve_boundaries = true` with `angle_limit = 0`.**
  The edge pass still runs, and merges only what §4 lets through at
  `0`. The vert pass then runs the unconditional sweep
  (§7) — every edge-pair candidate collapses, regardless of
  angle. This is the canonical "collapse all my chains" call,
  and it pairs naturally with an empty `edges` input.

- **Customdata on a merged face.** Each `BM_faces_join_pair`
  call inside the edge pass follows the same donor rule as
  [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §3.1: the new merged face
  copies the per-face data of the first-passed loop's face. The edge
  pass passes `e.l` first and `e.l.radial_next` second, so the face
  whose loop is `e.l` is the donor. Across a *chain* of merges this compounds:
  the merged
  face re-seats itself as the radial entry of its own perimeter
  ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.3), so the next
  merge along the chain donates from the *running* merged face,
  not from a pristine sibling. Which source face ultimately wins
  is therefore decided by the pop order — including the
  equal-cost pop order of §5.5. Pinning per-face CD identity in an
  A/B test requires both sides to construct the mesh in matching
  order, feed the candidate array in matching order, *and* run a
  heap with matching tie conventions.

- **Customdata on the surviving edge after a vert-pass
  collapse.** `BM_vert_collapse_edge` follows the rule of
  [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6. The vert's disk
  anchor is freed. The other edge keeps its identity and CD, even
  when an older edge already joins the two outer verts. In both vert
  passes it also keeps its own flags. Dissolve-verts, dissolve-edges
  and dissolve-faces combine them with the freed edge's.

- **`region.out` enumeration order.** The mesh's face order, not the
  heap-pop order (§1). Compare it as a set.

---

## 9. Implementation pseudocode

A whole-of-operator outline. Both passes follow the same
heap-update-loop shape; the `use_dissolve_boundaries` branch in the
vert pass swaps it for a linear sweep.

```rust
fn dissolve_limit(mesh: &mut Mesh, params: DissolveLimitParams) {
    // §4 — clamp angle_limit to π/2.
    let angle_limit = params.angle_limit.min(PI / 2.0);
    let angle_limit_cos_neg = -angle_limit.cos();

    // §3.1 — auto-clear UV bit if there are no UV layers.
    let mut delimit = params.delimit;
    if delimit.contains(Delimit::UV) && uv_layer_count(mesh) == 0 {
        delimit.remove(Delimit::UV);
    }

    // ---- Edge pass (§5) ----
    let mut e_heap = Heap::new();
    let mut e_heap_table: Vec<Option<HeapNode>> = vec![None; params.edges.len()];

    // §5.2 — initialise BM_ELEM_TAG = is_wire on every mesh edge.
    for e in iter_all_edges(mesh) {
        set_edge_tag(mesh, e, is_wire(mesh, e));
        set_edge_index(mesh, e, -1);
    }

    // §5.3 — heap-table indexing.
    for (i, &e) in params.edges.iter().enumerate() {
        let cost = edge_dissolve_cost(mesh, e, delimit);
        e_heap_table[i] = Some(e_heap.insert(cost, e));
        set_edge_index(mesh, e, i as i32);
    }

    // §5.2 — pop-and-merge loop.
    while let Some(top) = e_heap.peek_top() {
        if top.cost >= angle_limit_cos_neg {
            break;
        }
        let e = top.value;
        let i = edge_index(mesh, e);

        if !is_manifold(mesh, e) {
            e_heap.update_cost(top.node, COST_INVALID);
            continue;
        }

        let l_a = e.first_loop();
        let l_b = l_a.radial_next();
        // Non-deleting (§4.1.6 of DISSOLVE_FACES): both faces die by name,
        // `e` is left as a wire edge, and §5.4's sweep — not the join —
        // removes it.
        let f_new = faces_join_pair(mesh, l_a, l_b,
                                    /* delete = */ false, /* double_out = */ None);

        if let Some(f_new) = f_new {
            e_heap.remove(top.node);
            e_heap_table[i as usize] = None;

            update_face_normal(mesh, f_new);
            mark_for_region_out(mesh, f_new); // collected after the vert pass, §1

            // §5.2 step 4 — re-score perimeter edges of f_new.
            for l in face_loops(mesh, f_new) {
                let j = edge_index(mesh, l.e);
                if j != -1 {
                    if let Some(node) = e_heap_table[j as usize] {
                        let cost = edge_dissolve_cost(mesh, l.e, delimit);
                        e_heap.update_cost(node, cost);
                    }
                }
            }
        } else {
            e_heap.update_cost(top.node, COST_INVALID);
        }
    }

    // §5.4 — vert reverse-lookup for the post-edge-pass cleanup.
    ensure_vert_index(mesh);
    let mut vert_reverse: Vec<i32> = vec![-1; mesh.vertex_count()];
    let mut v_input: Vec<Option<VertRef>> = params.verts.iter().map(|&v| Some(v)).collect();
    for (i, &v) in params.verts.iter().enumerate() {
        vert_reverse[vert_index(mesh, v) as usize] = i as i32;
    }

    // §5.4 — cleanup wire / isolated remnants.
    let edges_snapshot: Vec<EdgeRef> = iter_all_edges(mesh).collect();
    for e in edges_snapshot.into_iter().rev() {
        if is_wire(mesh, e) && !edge_tag(mesh, e) {
            let v1 = e.v1;
            let v2 = e.v2;
            kill_edge(mesh, e);
            for v in [v1, v2] {
                if vert_edge_count(mesh, v) == 0 {
                    let rev = vert_reverse[vert_index(mesh, v) as usize];
                    if rev != -1 {
                        v_input[rev as usize] = None;
                    }
                    kill_vert(mesh, v);
                }
            }
        }
    }

    // ---- Vert pass ----
    if params.use_dissolve_boundaries {
        // §7 — unconditional sweep.
        for opt_v in v_input.iter() {
            if let Some(v) = opt_v {
                if is_edge_pair(mesh, *v) {
                    vert_collapse_edge(mesh, v.e, *v, /* delete = */ true);
                }
            }
        }
        return;
    }

    // §6 — heap-driven sweep.
    for v in iter_all_verts(mesh) {
        set_vert_index(mesh, v, -1);
    }

    let mut v_heap = Heap::new();
    let mut v_heap_table: Vec<Option<HeapNode>> = vec![None; params.verts.len()];

    for (i, opt_v) in v_input.iter().enumerate() {
        if let Some(v) = opt_v {
            let cost = vert_dissolve_cost(mesh, *v, delimit);
            v_heap_table[i] = Some(v_heap.insert(cost, *v));
            set_vert_index(mesh, *v, i as i32);
        }
    }

    while let Some(top) = v_heap.peek_top() {
        if top.cost >= angle_limit {
            break;
        }
        let v = top.value;
        let i = vert_index(mesh, v);

        if vert_collapse_is_degenerate(mesh, v) {
            v_heap.update_cost(top.node, COST_INVALID);
            continue;
        }

        let e_new = vert_collapse_edge(mesh, v.e, v, /* delete = */ true);

        if let Some(e_new) = e_new {
            v_heap.remove(top.node);
            v_heap_table[i as usize] = None;

            // §6.2 step 4 — refresh every face normal first.
            for l in radial_loops(mesh, e_new) {
                update_face_normal(mesh, l.f);
            }

            // §6.2 step 5 — re-score endpoints of e_new.
            for v_other in edge_verts(mesh, e_new) {
                let j = vert_index(mesh, v_other);
                if j != -1 {
                    if let Some(node) = v_heap_table[j as usize] {
                        let cost = vert_dissolve_cost(mesh, v_other, delimit);
                        v_heap.update_cost(node, cost);
                    }
                }
            }

            // §6.2 step 6 — reopen rejected verts. The stop test follows the
            // step, so a triangle is walked all the way round.
            for l in radial_loops(mesh, e_new) {
                let mut l_iter = l.next.next;
                loop {
                    let j = vert_index(mesh, l_iter.v);
                    if j != -1 {
                        if let Some(node) = v_heap_table[j as usize] {
                            if heap_node_value(node) == COST_INVALID {
                                let cost = vert_dissolve_cost(mesh, l_iter.v, delimit);
                                v_heap.update_cost(node, cost);
                            }
                        }
                    }
                    l_iter = l_iter.next;
                    if l_iter == l.prev {
                        break;
                    }
                }
            }
        } else {
            v_heap.update_cost(top.node, COST_INVALID);
        }
    }
}

// §5.1 — per-edge cost.
fn edge_dissolve_cost(mesh: &Mesh, e: EdgeRef, delimit: Delimit) -> f32 {
    if !is_manifold(mesh, e) || edge_is_delimiter(mesh, e, delimit) {
        return COST_INVALID;
    }
    let mut d = dot(face_normal(mesh, e.f_a()), face_normal(mesh, e.f_b()));
    if !is_contiguous(mesh, e) {
        d = -d;
    }
    -d
}

// §6.1 — per-vert cost.
fn vert_dissolve_cost(mesh: &Mesh, v: VertRef, delimit: Delimit) -> f32 {
    let alpha = vert_calc_edge_angle(mesh, v); // π/2 if not edge-pair, and still modulated (§6.1)
    if v.has_manifold_canonical_edge() && !vert_is_delimiter(mesh, v, delimit) {
        let beta = edge_calc_face_angle(mesh, v.e);
        let per_right_angle = 1.0 / HALF_PI; // f32 steps as in §6.1
        return ((alpha * per_right_angle) * (beta * per_right_angle)) * HALF_PI;
    }
    alpha
}
```

`Heap` in the outline above is **not** a generic priority queue and
**not** a comparator over `(cost, input_index)`. It is the indexed
array binary min-heap of §5.3 with the tie conventions of §5.5.3:
`insert` promotes ties to the root, `remove` hoists the array tail into
the root and does not sink ties, and `update_cost` is an *in-place*
sift that no-ops on an unchanged value. Substituting any other
priority queue changes the operator's observable output on tied input.

The Euler-operator inventory the algorithm uses (per
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8):

- **The composed face join**, pairwise form (`BM_faces_join_pair`,
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face
  join") — for the per-edge face-merge in §5.2.
- **JEKV** / **vertex collapse** (`BM_vert_collapse_edge`) — for
  the vert-pass collapses in §6.2 and the §7 sweep.
- **Edge kill** / **vert kill** — for the §5.4 cleanup.

No SEMV, no SFME (no `use_face_split` pre-pass), no edge-separate, no
vertex-separate. The only loop-reverse is the one inside the pairwise join,
for two faces that run the same way along the edge
([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.5). The operator's surgery
primitives are a strict subset of dissolve-edges'.

---

## 10. Complexity

For an input of `E` candidate edges and `V` candidate verts on a mesh
of `E_mesh` edges and `V_mesh` verts:

- **Edge pass setup:** O(`E + E_mesh`) — heap construction plus
  the per-mesh-edge wire-tag initialisation.
- **Edge pass main loop:** O((`P_edge` + `R_edge`) · log `E`),
  where `P_edge` is the number of edges actually popped (bounded by
  `E`) and `R_edge` is the total number of cost-update operations
  across all merges (bounded by the sum of merged face perimeters,
  which is O(`total faces touched × avg face size`)). Each heap
  operation is O(log `E`).
- **Edge-pass cleanup (§5.4):** O(`E_mesh`).
- **Vert pass setup:** O(`V`) (heap) + O(`V_mesh`) (per-mesh vert
  index initialisation).
- **Vert pass main loop:** O((`P_vert` + `R_vert`) · log `V`),
  same shape as the edge pass with `R_vert` = total re-score work
  across all collapses.
- **`use_dissolve_boundaries` sweep:** O(`V`).

Total: O((`E` + `V`) · log(`E` + `V`) · F_avg + `V_mesh` +
`E_mesh`), where `F_avg` is the average per-merge re-score work
(small on most meshes).

The dominant terms in practice are the heap operations. For an
all-flat fixture with `E = V = N` and trivial re-score work, the
operator is O(`N` log `N`), strictly worse than the linear
dissolve-edges + dissolve-verts combination — the priority discipline
is a real cost. The trade-off is what the priority discipline buys:
*correctness* in the presence of partial-fold inputs, where naive
order-of-iteration dissolve would produce results that depend on
input ordering.

Persistent allocations: the two heap structures, the two heap-tables
(both arrays of length max(`E`, `V`)), the vert reverse-lookup
(length `V_mesh`), and the wire-tag bits on every mesh edge.

---

## 11. Equivalence and testing

Two dissolve-limit implementations are considered compatible if, for
every operator-parameter tuple and every input mesh, the post-dissolve
meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)**, *including* per-face
customdata identity on merged faces.

> **Correction (previously stated the opposite).** Earlier revisions of
> this section listed "heap tie-breaker order" as a *tolerated*
> divergence — "the canonical-equivalence assertion is therefore
> tolerant to face / edge identity reshuffling". **That is wrong and is
> withdrawn.** The equal-cost pop order is fully determined (§5.5), and
> since [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.3's entry-reseat
> rule makes the merged face the radial entry of its own perimeter, the
> pop order decides *which source face's customdata survives* a chain of
> merges. It is observable, it is in contract, and an implementation
> whose heap ties differently is **not** compatible. Two candidates
> cannot pin the rule: reverse-input-index and the real order coincide
> for every tie of size ≤ 3 and diverge from size 4 (§5.5.2). Match the
> heap, not a comparator (§5.5.3).

The remaining tolerated divergences are:

- **Floating-point determinism.** The cost function uses `dot`
  (single precision) and `cos` (single precision) in the
  comparison. Different math libraries can produce slightly
  different cost values around the `angle_limit` boundary. Two
  candidates whose costs straddle `−cos(angle_limit)` by less
  than the float-noise envelope may be on opposite sides of the
  threshold in the two implementations. Pin tests must use angle
  limits with comfortable margins (at `angle_limit = π/2`,
  avoid folds close to 90° that are not exact).
- **`region.out` enumeration order.** The slot is filled by a
  whole-mesh face sweep at the operator's tail, so its order is
  mesh-iteration order, not pop order. The canonical comparison
  treats it as a set.

**Customdata identity on each merged face is *not* a tolerated
divergence.** The first-passed loop's face wins
([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §11), "which loop is first"
follows the entry-reseat rule
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.3), and the chain that
selects the ultimate donor follows the equal-cost pop order of §5.5.
All three are determined. Both sides must construct the mesh in
matching order, feed the candidate arrays in matching order, and run
the *same heap* (§5.5.3).

Strong A/B cases to cover (building on the fixtures in
`bmesh-compat-tests/src/fixtures.rs`):

- **Coplanar 4-quad strip at `angle_limit = π/4`.** Every
  interior edge has dihedral 0, every straight side vert has corner
  angle 0. Edge pass dissolves all three interior edges, vert
  pass collapses all six side verts. Final mesh is one quad.
  Pins the headline "limited decimation" case.

- **Coplanar 4-quad strip at `angle_limit = 0`.** The
  strip in the plane `z = 0` is
  unchanged. Pair it with a flat pair in a
  tilted plane whose stored normal has a dot product with itself above `1`:
  that edge is merged.

- **Folded strip (two coplanar groups joined by a 90° ridge
  edge).** At `π/4` only the coplanar interior edges of each group
  dissolve. At `π/2` the ridge, whose cost is `0`, dissolves too, and one
  float below `π/2` it stays. Pins the gate and the threshold of §4.

- **Coplanar pair with `use_dissolve_boundaries = true` and
  `angle_limit` just below the candidate vert's corner angle.**
  Without the flag, the corner-angle test rejects the vert and
  no collapse happens. With the flag, the heap is bypassed and
  the vert collapses anyway. Pins the §7 flag's effect.

- **Coplanar pair with `delimit = MATERIAL` and matching
  materials.** No delimiter fires; behaves as `delimit = 0`.
  Pins the "MATERIAL bit doesn't fire when materials match"
  branch.

- **Coplanar pair with `delimit = MATERIAL` and mismatched
  materials.** The interior edge is delimited; the edge pass
  cannot pop it; mesh is unchanged. Pins the delimiter
  rejection. *(Pinning this requires per-face material-index
  attribute setting in the fixture and shim — see "Implementor
  Notes" below.)*

- **`delimit = UV` with zero UV layers.** Per §3.1 the bit is
  silently cleared; behaves as `delimit = 0`. Pins the
  auto-clear fast-path.

- **`delimit = NORMAL` on a non-contiguous coplanar pair.**
  Without the bit, the cost is `+dot ≈ −1` (low, popped early);
  with the bit, the delimiter check fires and the edge survives.
  Pins the contiguous-check branch of the delimit predicate.

- **Degeneracy guard fires vs clear ear.** A single concave
  pentagon whose one wide-open corner has another vertex inside
  its ear triangle: the candidate passes the angle gate but the
  §6.3 point-in-triangle test rejects the collapse, so the mesh
  is unchanged. Pair it with a contrast fixture (same corner,
  witness lifted out of the ear) that collapses normally. The
  guard's firing is observable through topology alone — no
  diagnostic hook needed. Pins §6.3.

- **Straight-corner cutoff.** A corner with a vertex inside its ear, at
  turns of 0.011°, 0.11° and 0.46°. It collapses only at the first.
  The first has
  neighbours at `(±1, 1e-4, 0)` (§6.3). Pins `ε`.

- **Candidates without two edges.** Tied corners, plus a candidate with
  three edges, once with a flat manifold `v.e` and once with a boundary
  `v.e`. Which corners stay shows the cost. Pins §6.1.

- **Reopening walk.** A rejected corner just before the new edge stays, and
  the same outline wound the other way collapses it. Two neighbouring corners
  reopened at the same cost: which one goes does not change with the face's
  first loop. Pins the walk in §6.2 step 6.

- **Normals before scores.** A seam vert whose cost is above the limit with
  the old face normals and `0` with the new ones: it collapses. Pins §6.2
  step 4.

- **Fold check at zero.** A weld edge in line with the neighbouring edge, and
  a vertex exactly on the weld edge: both corners stay. Pins §6.3.

- **Angles at zero.** Verts between two faces with zero stored normals,
  one straight and one bent past the limit: both collapse. An exactly
  straight corner whose two edges run along a tilted direction, at a limit of
  `1e-4`: it collapses. Pins the angle form in §6.1.

- **Degeneracy reopening.** A single concave octagon with two
  open candidate corners: the cheaper one (`A`) is initially
  guard-blocked because a witness vert `W` sits in its ear, and
  `W` is *itself* the second candidate (a clean wide-open corner,
  non-adjacent to `A`). `A` pops first and is demoted; `W` pops
  and collapses, removing the witness from `A`'s ear without
  touching `A`'s incident edges; the §6.2 step-6 loop then reopens
  `A` (a non-endpoint of `W`'s weld edge) and it collapses on its
  second pop. Feeding both collapses two verts; feeding only the
  blocked one collapses zero. The non-adjacency of `W` to `A` is
  what makes the revival step 6 (not step 5 — step 5 only re-scores
  the weld-edge endpoints). Pins §6.2 step 6.

- **Equal-cost pop order on a ≥4-way tie.** A flat `n`-quad strip
  with distinct per-face customdata, all `n − 1` interior edges fed
  as candidates. The surviving face's customdata names the donation
  chain, and hence the pop order (§5.5.4). The tie must be **at
  least 4-way** (`n ≥ 5`) to separate the real order from
  reverse-input-index, and the family must span `m = 1 … 8` to
  separate it from ascending-index as well. Pins §5.5.

---

## 12. Sequencing in the dissolve family

Dissolve-limit is the fourth and structurally most distinct of the
five dissolve operators. The first three are *unconditional* — they
process every input element in iteration order, with classification
guards that gate *which* surgery happens per element but not
*whether* it happens. Dissolve-limit is *priority-driven* — the heap
sweep decides at each step which element to dissolve next, and the
sweep stops when the cheapest remaining candidate exceeds the limit.

- **dissolve-verts** ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)) —
  vert-set input, one `BM_faces_join_pair` across each spoke that has two
  faces at its turn. Unconditional.
- **dissolve-edges** ([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md)) —
  edge-set input, per-edge `BM_faces_join_pair`. Unconditional.
  Optional `use_verts` post-pass with a *static* angle gate (the
  blended angle test of [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md)
  §5.2) — but the gate is per-vert, not heap-ordered, so the
  operator does not stop early.
- **dissolve-faces** ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md)) —
  face-set input, per-region `BM_faces_join`. Unconditional.
  Optional `use_verts` post-pass with a purely-topological gate
  (no angle test at all).
- **dissolve-limit** (this document) — edge-set + vert-set input,
  priority-driven two-pass sweep. The heap, the cost functions,
  the `delimit` bitmask, and the `angle_limit` clamp are all new
  machinery not shared with any of the three predecessors. The
  per-surgery primitives — `BM_faces_join_pair` for the edge
  pass, `BM_vert_collapse_edge` for the vert pass — *are* shared,
  inherited respectively from dissolve-edges' §6.4 and
  dissolve-edges' §5.3.

The shared per-surgery primitives mean a loopmesh implementation
that already has `LoopMesh::faces_join_pair` and
`LoopMesh::vert_collapse_edge` (which it will, for
`dissolve_edges`'s sake) can build `dissolve_limit` on top
without new mid-level surgery. The new code is entirely in the
*priority-sweep + cost-function + delimit-filter* layer.

The blended-angle test of dissolve-edges'
[`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) §5.2 is **not** reused
here — dissolve-limit's vert-pass cost is the simpler
*multiplicative* form of corner angle × edge dihedral, scaled to
the unit interval. The two angle tests are independently designed
for their respective contexts: dissolve-edges' blended angle is a
geometric tolerance test for the *single-vert post-merge* case;
dissolve-limit's modulated cost is a *priority ordering* across
many candidates.

For the degeneracy check on a candidate collapse, see
[§6.3](#63-the-degeneracy-guard) above.
