# Subdivide Edges

This document describes the **subdivide-edges** operation: BMesh's
edge-driven, face-aware refinement tool. Hand it a set of edges and a
**cut count**, and it splits every named edge into `cuts + 1` equal
segments (inserting `cuts` fresh midpoint verts per edge). It then
**re-splits each face touched by a cut** so that the face stays a clean
polygon (or polygons) rather than an n-gon with stray verts dangling on
its rim. The *pattern* the re-split applies depends on **how many of that
face's edges were cut** and (for some quad cases) on a strategy parameter.

The per-face re-split is what makes this the standard "Subdivide" tool
rather than a bare midpoint-inserter: the standard subdivide drives the
operator with the re-split patterns **enabled** (the gating flags
`use_grid_fill` and `use_single_edge` on, `quad_corner_type` at its
`STRAIGHT_CUT` default). Which pattern fires for a given face is selected
by three inputs, and an implementor should know which input drives which
pattern (the full catalogue is §5 / §6):

> **Pattern gating (empirically pinned).** The per-face pattern table is
> populated from three knobs:
>
> - **`use_single_edge`** drives the **one-edge-cut** patterns: a quad
>   with one cut edge re-splits per §5.1 (1 quad → 3 fragments); a
>   triangle with one cut edge re-splits per §6.1 (connect midpoint to the
>   opposite apex, 1 tri → 2 tris). With this flag off, a one-edge-cut
>   face is instead left as a flat-cornered n-gon.
> - **`use_grid_fill`** drives the **all-edges-cut** patterns: a quad with
>   all four edges cut re-splits per §5.4 (one inner vert, the "plus"
>   split into a 2×2 grid); a triangle with all three edges cut re-splits
>   per §6.3 (the inner-triangle 1-to-4 split, no inner vert).
> - **`quad_corner_type`** selects among the alternative patterns for the
>   **quad-with-two-adjacent-cut-edges** case (§5.2): `INNERVERT` / `PATH`
>   / `FAN` each lay down distinct interior geometry, while `STRAIGHT_CUT`
>   (the default) leaves the two-adjacent case to the plain
>   two-midpoint-connect fallback (cut the corner off straight across).
>
> The A/B scaffolds in `bmesh-compat-tests/tests/op_subdivide_edges.rs`
> drive the operator with `use_grid_fill` and `use_single_edge` **on** and
> `quad_corner_type = STRAIGHT_CUT` — i.e. the standard-subdivide
> configuration — and pin the re-split topologies of §5 / §6 directly
> against the BMesh BMOP.

This guide develops the **core uniform single-cut** form: `cuts = 1`, no
smoothing, no fractal displacement, linear-along-edge attribute
interpolation. The smoothing / fractal / corner-strategy parameters are
surveyed in §9 for completeness and tracked as separate parity rows, but
the algorithm they modify is the same skeleton documented here.

The operator is purely **additive in spirit** — it never removes a
vert, edge, or face that the caller cares about; it inserts midpoint
verts (and, when a re-split pattern is gated on, connecting edges and the
fragments of the re-split). It is the underlying primitive behind
Blender's "Subdivide" mesh-edit tool and behind several primitive
constructors (the spherical primitives subdivide a coarse cage). It is
*not* a global Catmull–Clark surface subdivision — there is no smoothing
of the limit surface by default, and unselected edges are left exactly
as they are. It is "Catmull–Clark-*style*" only in the sense that the
re-split patterns are the same quad-into-four / tri-into-four cuts a
Catmull–Clark step would make on a fully-selected mesh.

For the per-edge midpoint kernel split this operator leans on, see
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8 (the
split-edge-make-vert Euler operator, `bmesh_kernel_split_edge_make_vert`,
exposed for refinement as `BM_edge_split` / `BM_edge_split_n`). For the
per-face connecting split, see the face-split Euler operator
(`BM_face_split`, the split-face-make-edge / SFME form) in the same
section. This operator is a *composition* of those two Euler operators
plus a per-face pattern dispatcher.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The edges to cut. Each is split into `cuts + 1` equal segments. An edge **not** in this set is never cut, but a face *bordered* by a cut edge is still re-split (§4). |
| `cuts` | int | `1` | Number of midpoint verts to insert per edge. `cuts = 1` is the core single-midpoint case (this guide). `cuts = N` inserts `N` evenly-spaced verts (§3.3) and the per-face patterns generalise to grids of `N+1` × `N+1` cells; that generalisation is a separate parity row (§9). |
| `smooth` | float | `0.0` | Catmull–Clark smoothing offset (§9.1). At `0.0` (the core) midpoints land exactly on the straight segment between the edge's endpoints. |
| `smooth_falloff` | enum | `SMOOTH` | The falloff curve applied to the `smooth` offset (§9.1). No effect when `smooth = 0`. |
| `fractal` | float | `0.0` | Random displacement magnitude (§9.2). At `0.0` (the core) no displacement. |
| `along_normal` | float | `0.0` | Fraction of the fractal displacement constrained to the surface normal (§9.2). No effect when `fractal = 0`. |
| `seed` | int | `0` | RNG seed for the fractal displacement (§9.2). No effect when `fractal = 0`. |
| `quad_corner_type` | enum | `STRAIGHT_CUT` | Pattern strategy for the **quad-with-two-adjacent-cut-edges** case only (§5.2). One of `INNERVERT`, `PATH`, `FAN`, `STRAIGHT_CUT`. The core single-cut quad cases (1, 4 cut edges) and every triangle case are unaffected. Separate parity row (§9.3). |
| `use_grid_fill` | bool | `false` (BMOP) / on for standard subdivide | Drives the **all-edges-cut** patterns: the §5.4 quad plus-split and the §6.3 tri 1-to-4 split. For `cuts = 1` the four-edge quad fill is the one-inner-vert "plus"; the flag's grid-vs-fan distinction only matters for `cuts ≥ 2`. Part of the core (the §5.4 / §6.3 patterns this guide develops). |
| `use_single_edge` | bool | `false` (BMOP) / on for standard subdivide | Drives the **one-edge-cut** patterns (§5.1 / §6.1): a quad with one cut edge re-splits into three fragments, a triangle into two. With it off, the one-edge case is left as a dangling-midpoint n-gon. Part of the core (the §5.1 / §6.1 patterns this guide develops). |
| `use_only_quads` | bool | `false` | Only re-split quad faces; skip triangles and n-gons. Used by loop-cut. Separate parity row (§9.3). |
| `use_sphere` | bool | `false` | Project each new midpoint onto the unit sphere (for spherical primitive construction). Separate parity row (§9.4). |
| `use_smooth_even` | bool | `false` | Maintain an even offset when smoothing (§9.1). No effect when `smooth = 0`. |

The operator emits three output buffers:

- `geom_inner.out` — the geometry created *inside* a re-split face: the
  inner edges (and, for the four-cut quad and three-cut tri, the inner
  vert) that the pattern added.
- `geom_split.out` — the new midpoint verts and the edge-halves produced
  by splitting the input edges.
- `geom.out` — the union: every vert, edge, and face the operator
  created or replaced. The headline output.

Like the dissolve family's `region.out`, these are operator-framework
plumbing for selection flush; downstream consumers may treat them as
sets, not ordered lists (per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)).

For the **core** this guide develops, the relevant parameters are `edges`,
`cuts` (held at `1`), the pattern gates `use_grid_fill` and
`use_single_edge` (on, so the §5 / §6 re-splits fire — the
standard-subdivide configuration), and `quad_corner_type` (held at
`STRAIGHT_CUT`). The smooth / fractal / sphere parameters are at their
no-op defaults.

---

## 2. The structural picture

The diagrams below show the re-split outcomes the standard subdivide
produces — midpoints `m*` inserted on the cut edges, and the connecting
interior edges (the re-split) laid down by the §5 / §6 pattern. The
right-hand fragments are what the operator emits when driven the standard
way (`use_grid_fill` / `use_single_edge` on); see §1's pattern-gating note
for which flag drives which pattern.

Cutting a single edge of a quad, then cutting all four:

```
   cut 1 edge of a quad:                cut all 4 edges of a quad:

   v3 --------- v2                      v3 --- m2 --- v2
   |            |                       |      |      |
   |     f      |                       m3 --- c  --- m1
   |            |                       |      |      |
   v0 --- m --- v1                      v0 --- m0 --- v1

   edge {v0,v1} cut at m;               4 edges cut at m0..m3;
   face re-split by connecting          one inner vert c at the
   m into the interior to two            centre; four "plus" edges
   targets (see §5.1).                  m0-c, m1-c, m2-c, m3-c.
   1 face -> 3 faces.                   1 face -> 4 faces.
```

Cutting one edge or all three of a triangle:

```
   cut 1 edge of a tri:                 cut all 3 edges of a tri:

        v2                                   v2
       /  \                                 /  \
      /    \                              m2 -- m1
     /  f   \                             / \  / \
    /        \                           /   \/   \
   v0 -- m -- v1                        v0 - m0 - v1

   edge {v0,v1} cut at m;               3 edges cut; the three
   connect m to apex v2.                midpoints form an inner
   1 face -> 2 faces.                   triangle, splitting the
                                        original into 4 tris.
```

The common thread: **the midpoint insertion is per-edge and
shape-agnostic**; the **face re-split is per-face, pattern-keyed** by how
many of that face's edges carry a fresh midpoint. The pattern is chosen by
cut count: a face with one cut edge becomes two or three fragments (§5.1 /
§6.1, driven by `use_single_edge`), a fully-cut quad becomes four (§5.4,
driven by `use_grid_fill`), a fully-cut triangle becomes four (§6.3). A
face whose edges were *not* cut is always untouched.

For a selection that cuts a *shared* interior edge of two faces, the
midpoint vert is created **once** (by the single kernel edge-split) and is
shared by both adjacent faces' loop cycles, so the two faces stay welded
across the midpoint — no crack. Each face sees the shared edge as one of
its cut edges and is re-split independently from that one shared midpoint.
This shared-midpoint property is what lets subdividing every edge of a
grid produce a finer grid with no cracks.

---

## 3. Phase one — per-edge midpoint insertion

Before any face is touched, the operator walks the `edges` input and
splits each one. This phase is pure
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8
split-edge-make-vert: it does not look at faces at all.

### 3.1 The single-cut split

For `cuts = 1`, each input edge `e = {v_a, v_b}` is split once:

```
   before:   v_a -------------- v_b        (edge e)

   after:    v_a ----- m ------ v_b        (edges e and e_new)
```

A new vert `m` is inserted at the geometric midpoint
`0.5·(v_a.co + v_b.co)`. The original edge `e` is retained as one half
(say `{v_a, m}`); a new edge `e_new` is created for the other half
(`{m, v_b}`). The split-edge-make-vert Euler operator does this while
**preserving every radial cycle**: each loop of each face that used `e`
is duplicated so the face now has both `{v_a, m}` and `{m, v_b}` in its
loop cycle, with `m` as a new corner between them. After this phase, a
face that had one cut edge is momentarily an `(n+1)`-gon with `m`
sitting as a flat (180°) corner on its rim — the re-split of phase three
removes that flatness by connecting `m` into the face's interior.

The midpoint vert `m` is **tagged** as "inner / newly created" so phase
three can distinguish original corners from inserted midpoints when it
walks each face's loop cycle (§4.1).

### 3.2 Where the midpoint lands (the cut position)

For the core, the cut position is the exact parametric midpoint
`t = 0.5`. The operator also supports an optional **per-edge
cut-parameter override** — a fractional-position value supplied
per input edge — that places the single cut at an arbitrary
`t ∈ (0, 1)` along the edge; when absent (the common case) `t = 0.5`.
The `smooth` / `fractal` parameters then *displace* the midpoint off
the straight segment (§9), but at their `0.0` defaults the midpoint
stays exactly on the chord.

The cut position is **directional**: `t` is measured from the edge's
first endpoint. For an A/B comparison this matters only when the
per-edge cut-parameter override is non-trivial; at `t = 0.5` the
midpoint is the same regardless of endpoint order.

### 3.3 N>1 cuts (deferred)

For `cuts = N`, the edge is split into `N + 1` equal segments by
inserting `N` evenly-spaced verts at `t = i/(N+1)` for `i = 1..=N`. The
per-edge kernel split is invoked `N` times (or once via the
multi-vert split-edge form), and the per-face patterns of §5 / §6
generalise from "connect two verts" to "lay down a row/grid of
connecting edges". This generalisation is **deferred** to a separate
parity row (§9.5); the rest of this guide assumes `cuts = 1`.

---

## 4. Phase two — per-face pattern dispatch

Once every input edge has its midpoint(s), the operator iterates the
faces touched by the cuts and decides, per face, **which re-split
pattern to apply**. This is the operator's distinguishing logic.

**Which pattern fires is gated by flags** (§1's pattern-gating note):
`use_single_edge` enables the one-cut patterns (§5.1 / §6.1) and
`use_grid_fill` enables the all-edges patterns (§5.4 / §6.3); the standard
subdivide has both on, so the dispatch table below is its actual behaviour.
With a gating flag off, the corresponding case is instead left as a
flat-cornered n-gon (the midpoint is inserted by §3 but not connected into
the interior).

### 4.1 Counting a face's cut edges

For each candidate face, walk its loop cycle and count how many of its
edges were in the `edges` input (equivalently: how many of its loop
corners are freshly-inserted midpoint verts, tagged in §3.1). Call this
count `cut_count`, and record the **rotation** — *which* of the face's
edges were cut, and in what cyclic positions.

The pattern is then keyed by the pair **(face corner count, cut_count)**
plus, for the ambiguous quad-two-edge case, the cut edges' relative
positions (adjacent vs opposite) and the `quad_corner_type` strategy:

| Face | `cut_count` | Pattern | Section |
|---|---|---|---|
| Triangle | 1 | connect midpoint → opposite apex | §6.1 |
| Triangle | 2 | single corner cut (connect the two midpoints) | §6.2 |
| Triangle | 3 | inner triangle (4-way split) | §6.3 |
| Quad | 1 | connect midpoint → two opposite corners (3 fragments) | §5.1 |
| Quad | 2 (opposite edges) | connect the two midpoints straight across | §5.2 |
| Quad | 2 (adjacent edges) | INNERVERT / PATH / FAN / STRAIGHT_CUT | §5.2 |
| Quad | 3 | mixed path (two fragments + a corner split) | §5.3 |
| Quad | 4 | one inner vert, "plus" 4-way split | §5.4 |
| n-gon | any | generic: connect each midpoint pair across the interior | §7 |

A face with `cut_count = 0` is never visited — it has no midpoint and
needs no re-split.

### 4.2 The pattern is matched by rotation, not by a fixed corner

Because a face's "first" loop is an arbitrary artefact of construction
order, the dispatcher does **not** assume the cut edges sit at any
particular cyclic index. It rotates a canonical pattern template around
the face's loop cycle until the template's "this edge is cut / this edge
is not" mask lines up with the face's actual cut mask. The matched
rotation supplies the **start corner** the pattern's surgery is phrased
relative to. Two implementations that walk the loop cycle in the same
direction and match the same rotation produce identical fragments; the
canonical comparison (§8) is tolerant of the residual face-identity
reshuffling either way.

### 4.3 The fallback when no template matches

Some cut configurations have no dedicated template — e.g. an n-gon with
a scattered subset of edges cut, or a quad-two-adjacent case when the
strategy params disable the dedicated patterns. For those, the operator
falls back to a **generic connect** (§7): pair up the midpoints around
the rim and connect each pair (or each midpoint to the nearest suitable
corner) with face-split Euler operators, accepting whatever fragments
result. The generic path never *fails* to consume the cuts — it always
produces a valid (if less regular) re-split — but its fragment count and
shape are less predictable than the dedicated patterns', so A/B tests
prefer the dedicated-pattern fixtures (§8).

---

## 5. Quad re-split patterns (cuts = 1)

Every quad pattern below is phrased relative to the **start corner** the
§4.2 rotation supplies. Label the quad's corners `v0, v1, v2, v3` in
loop order starting at that corner, and write `m01` for the midpoint on
edge `{v0, v1}`, `m12` on `{v1, v2}`, and so on. A pattern only names the
midpoints that actually exist for its `cut_count`.

### 5.1 Quad, one edge cut

The cut edge is `{v0, v1}`, midpoint `m01`. Immediately after the §3
split the face is a pentagon `v0, m01, v1, v2, v3` with `m01` a flat
(180°) corner on the rim. With `use_single_edge` on (the standard
subdivide), the operator connects `m01` across into the interior,
re-splitting the quad:

```
   v3 ---------------- v2          v3 ---------------- v2
   |                   |           | \       f2      / |
   |        f          |    ==>    |   \           /   |
   |                   |           | f1  \       /   f3|
   |                   |           |       \   /       |
   v0 ----- m01 ------ v1          v0 ----- m01 ------ v1

                                   m01 connected into the
                                   interior to v3 and to v2;
                                   three fragments f1, f2, f3.
```

With `use_single_edge` on, the operator connects the dangling midpoint
`m01` into the interior with **two** connecting edges — `m01`→`v3` and
`m01`→`v2` — splitting the original quad into **three triangular
fragments**: `f1 = {v0, m01, v3}`, `f2 = {m01, v2, v3}`, and
`f3 = {m01, v1, v2}`. (With `use_single_edge` off, the single-edge quad
case is not re-split — the pentagon stands; that flat-n-gon contrast is a
separate parity row.) The pinned contract is "the dangling midpoint `m01`
is connected into the interior to `v3` and to `v2`, re-splitting the quad
into three fragments with no flat-corner n-gon".

This is Euler-consistent with **5V / 7E / 3F**: the §3 edge-split adds the
midpoint vert and one edge half (`+1V / +1E`), then the two interior
connecting edges are the two face-splits (split-face-make-edge, `+2E`,
each turning one face into two), taking the lone quad to three fragments.

This is the single-cut quad case A/B tests pin with the `quad` fixture
and one selected edge (§8): 1 quad → 3 faces.

### 5.2 Quad, two edges cut

Two sub-cases, distinguished by whether the cut edges are **opposite** or
**adjacent**:

**Opposite edges** (`{v0,v1}` and `{v2,v3}` cut, midpoints `m01`, `m23`):
connect them straight across, splitting the quad into two quads. This is
the canonical "loop cut" and has no strategy choice:

```
   v3 ---- m23 ----- v2
   |        |         |
   |   f1   |   f2    |       (m01-m23 straight cut)
   |        |         |
   v0 ---- m01 ----- v1
```

**Adjacent edges** (`{v0,v1}` and `{v1,v2}` cut, midpoints `m01`, `m12`):
this is the only case the `quad_corner_type` strategy governs. The four
strategies all consume the same two midpoints but lay down different
interior geometry:

- `STRAIGHT_CUT` (default): connect `m01` → `m12` directly, cutting off
  the corner at `v1` as a triangle and leaving a pentagon. Detailed in
  §5.2.1. 1 quad → 2 fragments.
- `PATH`: the `m01` → `m12` corner cut, plus a **chained second cut**
  across the remaining pentagon (the `v0` → `v2` diagonal). Detailed in
  §5.2.3. 1 quad → 3 fragments, no inner vert.
- `FAN`: spoke **both** midpoints to the far corner `v3` (the corner
  diagonally opposite the shared corner `v1`), fanning the quad from
  `v3`. Detailed in §5.2.4. 1 quad → 3 fragments, no inner vert.
- `INNERVERT`: the `m01` → `m12` corner cut, then introduce an **inner
  vert** on that cut and spoke it to the far corner `v3`. Detailed in
  §5.2.2. 1 quad → 3 fragments, and the only strategy that adds an inner
  vert.

The four strategies are listed above in *behavioural* order with the
default first; do **not** read that as their integer order. The enum's
integer values run **`INNERVERT = 0`, `PATH = 1`, `FAN = 2`,
`STRAIGHT_CUT = 3`** — the default (`STRAIGHT_CUT`) is the *last* value,
not the zeroth. An implementation that passes the strategy as an integer
must use that mapping; the default core invocation passes `3`.

```
   STRAIGHT_CUT:              FAN (from v3):

   v3 ----------- v2         v3 ----------- v2
   |             /|          |\           _/ m12
   |          m12 |          | \        _/   |
   |         /    |          |  \     _/     |
   v0 - m01 ----- v1         v0 - m01 ------ v1
        (corner v1 cut off)       (fan to v3)
```

All four strategies share the same **shared corner `v1`** anchor (found
by the §4.2 rotation matching the cut mask `{1,1,0,0}`) and the same far
corner `v3` (the corner two steps from `v1`). They differ only in the
interior geometry laid down once `m01`, `m12` exist. The element deltas
over an isolated quad (4 V / 4 E / 1 F) are:

| Strategy | Inner vert | Fragments | ΔV | ΔE | ΔF | V / E / F |
|---|---|---|---|---|---|---|
| `STRAIGHT_CUT` | no | tri + pentagon | +2 | +3 | +1 | 6 / 7 / 2 |
| `PATH` | no | tri + quad + tri | +2 | +4 | +2 | 6 / 8 / 3 |
| `FAN` | no | tri + quad + tri | +2 | +4 | +2 | 6 / 8 / 3 |
| `INNERVERT` | yes (`c`) | 4-gon + quad + quad | +3 | +5 | +2 | 7 / 9 / 3 |

`STRAIGHT_CUT` is detailed in §5.2.1, the three non-default strategies in
§5.2.2 (`INNERVERT`), §5.2.3 (`PATH`), and §5.2.4 (`FAN`).

#### 5.2.1 Adjacent edges, `STRAIGHT_CUT` (the default, implementable)

This is the default-parameter outcome for the two-adjacent-edge quad, and
the only adjacent-case strategy the core develops. It is a **single
corner cut**, not a fan or grid: exactly one connecting edge is laid down,
straight across the corner the two cut edges share.

Setup. Label the quad's corners `v0, v1, v2, v3` in loop order from the
§4.2 start corner, with the two cut edges being `{v0,v1}` and `{v1,v2}`
— i.e. the two edges meeting at the **shared corner `v1`**. After the §3
per-edge split the face is momentarily a hexagon whose loop cycle reads

```
   v0 → m01 → v1 → m12 → v2 → v3 → (back to v0)
```

with `m01` on edge `{v0,v1}` and `m12` on edge `{v1,v2}`, both flat (180°)
corners on the rim, and `v1` the still-sharp shared corner sitting
*between* the two midpoints.

Surgery. Lay down **one** connecting edge with a single face-split Euler
operator (split-face-make-edge, see
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8): connect
`m01` → `m12`, cutting straight across the shared corner. This is the only
interior edge the strategy adds.

```
   before (post-§3 hexagon):        after STRAIGHT_CUT:

   v3 ----------- v2                v3 ----------- v2
   |              |                 |              |
   |              m12               |             m12
   |              |                 |          ／  |
   |              |                 |       ／     |
   v0 -- m01 --- v1                 v0 -- m01 --- v1
                                          (m01 → m12 cut)
```

Resulting faces — **exactly two**, no inner vert:

- A **triangle** carved off the shared corner: corner ring
  `{m01, v1, m12}`. This is the small "cut-off corner" — the only
  fragment that contains the shared corner `v1`.
- A **pentagon** holding the rest of the quad: corner ring
  `{v0, m01, m12, v2, v3}` (the connecting edge `m01–m12` is its fifth
  side; `v1` is *not* on this fragment).

So `cut_count = 2` adjacent under `STRAIGHT_CUT` takes **1 quad → 2
fragments (1 triangle + 1 pentagon)**. Contrast the opposite-edge case
(§5.2 above), which produces 2 *quads* via a cut between two midpoints
that do **not** share a corner; the adjacent case's single cut is the
shared-corner diagonal instead.

Element delta (single isolated quad, `cuts = 1`):

- **Verts:** `+2` — the two rim midpoints `m01`, `m12`. No inner vert is
  created (unlike the four-edge §5.4 plus-split). `4 → 6`.
- **Edges:** `+3` — the two cut edges are each halved (`+2`) and the one
  `m01–m12` connecting cut is added (`+1`). `4 → 7`.
- **Faces:** `+1` — the lone quad becomes the triangle + pentagon pair.
  `1 → 2`.

This is Euler-consistent: the two §3 edge-splits contribute `+2V / +2E`
(each split adds a vert and one edge half), then the single face-split
contributes `+1E / +1F`.

Attribute interpolation. The two rim midpoints `m01`, `m12` follow the
ordinary §7.2 two-source-linear rule — each is the `t = 0.5` blend of its
own cut edge's endpoints (per-vert CD), and its per-loop CD is the
along-that-edge lerp. There is **no inner vert**, so the §5.4 polygon-wide
centroid blend does not arise here. The triangle and pentagon fragments
each inherit the original quad's per-face CD verbatim (the §7.2
one-source-per-fragment copy, like [`DUPLICATE.md`](DUPLICATE.md) §4); the
connecting edge `m01–m12` and its two loops take default / copied
attributes the same way any face-split's new edge does.

Rotation tolerance. Per §4.2 the strategy is phrased relative to the
shared corner `v1`, found by rotating the template until the cut mask
`{1,1,0,0}` (two adjacent edges cut, two uncut) lines up — not by assuming
a fixed loop index. The two cut edges' shared corner is unambiguous (only
one corner is flanked by two cut edges), so unlike the symmetric
opposite-edge mask there is no rotation tiebreak: both backends pick the
same `v1` and produce congruent fragments. The §8 canonical comparison is
tolerant of which fragment keeps the original face's identity.

#### 5.2.2 Adjacent edges, `INNERVERT`

The only adjacent-case strategy that adds a vertex *interior* to the
quad. It begins exactly like `STRAIGHT_CUT` — one `m01` → `m12` cut
across the shared corner — then drops an inner vert onto that fresh cut
and spokes it outward.

Setup. The same post-§3 hexagon as §5.2.1, loop cycle
`v0 → m01 → v1 → m12 → v2 → v3`, shared corner `v1` between the two rim
midpoints, far corner `v3` two steps from `v1`.

Surgery, in order:

1. **Corner cut.** Face-split `m01` → `m12`, the shared-corner diagonal.
   This carves the corner triangle `{m01, v1, m12}` off the hexagon and
   leaves the pentagon `{v0, m01, m12, v2, v3}` — identical to the
   `STRAIGHT_CUT` intermediate.
2. **Inner vert.** Insert a new vert `c` at the **midpoint of the
   `m01–m12` cut** just laid down (a split-edge-make-vert on that fresh
   interior edge — see
   [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8). Both
   faces sharing the `m01–m12` edge see `c`: the corner triangle's edge
   gains `c` as a flat (180°) rim corner, turning it into the 4-gon
   `{m01, v1, m12, c}`; the pentagon's `m01–m12` side likewise gains `c`.
3. **Spoke.** Face-split `c` → `v3`, the far corner. This splits the
   pentagon along `c–v3` into two quads: `{v0, m01, c, v3}` and
   `{v3, c, m12, v2}`.

```
   before (post-§3 hexagon):        after INNERVERT:

   v3 ----------- v2                v3 --------- v2
   |              |                 | \        / |
   |              m12               |  \      /  |
   |              |                 |   c----m12 |
   |              |                 |  /     \   |
   v0 -- m01 --- v1                 v0-m01----v1
                                    (m01-m12 cut, inner vert c
                                     at its midpoint, spoke c->v3)
```

Resulting faces — **three**, one of which holds the inner vert `c` on
two of its sides:

- A **4-gon** at the shared corner: ring `{m01, v1, m12, c}` (the only
  fragment with `v1`; `c` is a flat corner on its `m01–m12` side, split
  in two by the inner vert).
- Two **quads** filling the rest: `{v0, m01, c, v3}` and
  `{v3, c, m12, v2}`, meeting along the `c–v3` spoke.

Element delta (isolated quad, `cuts = 1`): **+3 V / +5 E / +2 F** →
**V 7 / E 9 / F 3**. The two §3 splits give `+2V / +2E`; the corner cut
gives `+1E / +1F`; the inner-vert split of that cut gives `+1V / +1E`;
the `c–v3` spoke gives `+1E / +1F`. INNERVERT is the **only** adjacent
strategy with `ΔV = +3` — the extra vert is `c`.

Attribute interpolation. The two rim midpoints follow the ordinary §7.2
two-source-linear rule. The inner vert `c` is the §7.2 *two-source*
blend of the `m01–m12` edge's endpoints at `t = 0.5` (i.e. the average
of `m01` and `m12`) — **not** the polygon-wide centroid blend of §5.4's
four-edge inner vert, because `c` is born from a single interior
edge-split, not a face-wide fill. Each fragment inherits the original
quad's per-face CD verbatim (§7.2 one-source copy); the new interior
edges and their loops take copied/default attributes the way any
face-split's new edge does.

#### 5.2.3 Adjacent edges, `PATH`

A two-cut chain with no inner vert. It lays the same `m01` → `m12`
corner cut as `STRAIGHT_CUT`, then **chains a second cut across the
remaining pentagon** to its far diagonal.

Setup. Same post-§3 hexagon, shared corner `v1`, far corner `v3`.

Surgery, in order:

1. **Corner cut.** Face-split `m01` → `m12` — the shared-corner
   diagonal, carving off the corner triangle `{m01, v1, m12}` and
   leaving the pentagon `{v0, m01, m12, v2, v3}`.
2. **Chained cut.** Face-split the pentagon along its `v0` → `v2`
   diagonal (the two pentagon corners that are *not* `v3` and not on the
   `m01–m12` side's far end). This splits the pentagon into the quad
   `{v0, m01, m12, v2}` and the triangle `{v0, v2, v3}`.

```
   before (post-§3 hexagon):        after PATH:

   v3 ----------- v2                v3 --------- v2
   |              |                 |          /|
   |              m12               |        /  m12
   |              |                 |      /   \ |
   |              |                 |    /      \|
   v0 -- m01 --- v1                 v0--m01-----v1
                                    (m01-m12 corner cut, then
                                     v0→v2 chained second cut)
```

Resulting faces — **three**, no inner vert:

- The corner **triangle** `{m01, v1, m12}` (holds `v1`).
- A central **quad** `{v0, m01, m12, v2}` between the two cuts.
- A far-corner **triangle** `{v0, v2, v3}` (holds `v3`, bounded by the
  two uncut original edges `{v3,v0}` and `{v2,v3}`).

Element delta (isolated quad, `cuts = 1`): **+2 V / +4 E / +2 F** →
**V 6 / E 8 / F 3**. Two §3 splits (`+2V / +2E`), the corner cut
(`+1E / +1F`), the chained cut (`+1E / +1F`). PATH and FAN share the
same V/E/F triple but differ in fragment shape and in which corners the
second cut touches.

Attribute interpolation. Both rim midpoints follow the §7.2 two-source
rule; there is no inner vert, so no face-wide blend arises. Each
fragment copies the original quad's per-face CD (§7.2).

#### 5.2.4 Adjacent edges, `FAN`

A fan from the far corner, no inner vert. Rather than cut across the
shared corner, FAN spokes **both** rim midpoints to the far corner `v3`.

Setup. Same post-§3 hexagon, shared corner `v1`, far corner `v3` (two
steps from `v1`).

Surgery — two spokes, no shared-corner diagonal:

1. **First spoke.** Face-split `m01` → `v3`. This carves the triangle
   `{v3, v0, m01}` off the hexagon (the wedge between the far corner and
   the first cut edge's outer half).
2. **Second spoke.** Face-split `m12` → `v3`. This carves the triangle
   `{v3, m12, v2}` off the remaining region (the wedge between the far
   corner and the second cut edge's outer half).

The region left between the two spokes is the quad `{v3, m01, v1, m12}`,
which **contains the shared corner `v1`** — unlike `STRAIGHT_CUT` /
`PATH` / `INNERVERT`, FAN never cuts across `v1`, so `v1` stays a real
corner of a fragment.

```
   before (post-§3 hexagon):        after FAN:

   v3 ----------- v2                v3 --------- v2
   |              |                 |\  \__      |
   |              m12               | \    \__  m12
   |              |                 |  \      \_/|
   |              |                 |   \      / |
   v0 -- m01 --- v1                 v0--m01----v1
                                    (spokes m01→v3 and m12→v3)
```

Resulting faces — **three**, no inner vert:

- A **triangle** `{v3, v0, m01}` (bounded by the uncut edge `{v3,v0}`).
- A central **quad** `{v3, m01, v1, m12}` (the only fragment holding the
  shared corner `v1`).
- A **triangle** `{v3, m12, v2}` (bounded by the uncut edge `{v2,v3}`).

Element delta (isolated quad, `cuts = 1`): **+2 V / +4 E / +2 F** →
**V 6 / E 8 / F 3**. Two §3 splits (`+2V / +2E`) plus the two spokes
(each `+1E / +1F`). Same triple as PATH, distinct topology: FAN's two
new edges both terminate at `v3` (a degree-4 fan hub), whereas PATH's
two cuts chain `m01–m12` then `v0–v2`.

Attribute interpolation. Both rim midpoints follow the §7.2 two-source
rule; no inner vert, so no face-wide blend. Each fragment copies the
original quad's per-face CD (§7.2). The far corner `v3` keeps its
original attributes (it is an original corner, not a new vert) but
becomes a degree-4 hub after the fan.

### 5.3 Quad, three edges cut

Three of the four edges carry a midpoint (say `m01`, `m12`, `m23`; edge
`{v3,v0}` uncut). The pattern lays down a small path: connect the two
"end" midpoints to interior targets and the "middle" midpoint across, so
the quad splits into a triangle and two quads (or three fragments,
depending on rotation). The uncut edge stays whole on one side:

```
   v3 ---- m23 ----- v2
   |        |    \    |
   |        |     m12        ({v3,v0} uncut; m01, m12, m23 connected
   |        |    /    |        into the interior)
   v0 ---- m01 ----- v1
```

### 5.4 Quad, four edges cut

All four edges carry a midpoint (`m01, m12, m23, m30`). With `use_grid_fill`
on (the standard subdivide), the operator inserts **one inner vert `c`** at
the quad's centre and connects each of the four rim midpoints to it — the
"plus" 4-way split into a 2×2 grid:

```
   v3 ---- m23 ----- v2
   |        |         |
   m30 ---- c ------ m12       (inner vert c; 4 spokes; 1 quad -> 4 quads)
   |        |         |
   v0 ---- m01 ----- v1
```

For `cuts = 1`, this single-inner-vert plus is the pattern `use_grid_fill`
produces; the flag's grid-vs-fan distinction only becomes a genuinely
finer grid for `cuts ≥ 2`. The inner vert `c` lands at the quad's
centroid; its attributes are interpolated from the four corners (§7.2). The
A/B scaffold for the `quad`-all-four-edges case pins this plus-split (1
quad → 2×2 grid, +5 V, 4 faces) directly against the BMOP (§8).

---

## 6. Triangle re-split patterns (cuts = 1)

Triangle corners labelled `v0, v1, v2` from the §4.2 start corner;
midpoints `m01`, `m12`, `m20` on the respective edges.

### 6.1 Triangle, one edge cut

Cut edge `{v0, v1}`, midpoint `m01`. With `use_single_edge` on (the
standard subdivide), the operator connects `m01` to the opposite apex
`v2`, splitting the triangle into two triangles (with `use_single_edge`
off the triangle is instead left as a 4-corner n-gon, `m01` flat on the
rim):

```
        v2                      v2
       /  \                    /| \
      /    \         ==>      / |  \
     /  f   \                /  |   \
    v0 - m01 - v1           v0 m01  v1
                            (connect m01 -> v2)
```

The A/B scaffold for the `tri`-one-edge case pins the apex-connect split
(1 tri → 2 tris) directly against the BMOP (§8).

### 6.2 Triangle, two edges cut

Two of the triangle's three edges carry a midpoint (say `m01` on `{v0,v1}`
and `m12` on `{v1,v2}`; edge `{v2,v0}` uncut). The two cut edges meet at the
**shared corner `v1`**. This is the direct triangle analogue of the
quad-adjacent `STRAIGHT_CUT` case (§5.2.1): a **single** corner cut, one
connecting edge, no inner vert and no second diagonal.

After the §3 per-edge split the face is momentarily a pentagon whose loop
cycle reads

```
   v0 → m01 → v1 → m12 → v2 → (back to v0)
```

with `m01` and `m12` flat (180°) corners on the rim and `v1` the still-sharp
shared corner sitting *between* the two midpoints.

Surgery. Lay down **one** connecting edge with a single face-split Euler
operator (split-face-make-edge): connect `m01` → `m12`, cutting straight
across the shared corner `v1`. This is the only interior edge the pattern
adds.

```
        v2                      v2
       /  \                    /    \
      /   m12       ==>       /     m12     (m01 -> m12 corner cut:
     /  f   \                /     ／ |      peel the shared corner v1
    v0 - m01 - v1           v0 - m01  v1     off as a small triangle)
```

(The `{v2,v0}` edge is uncut, so there is no `m20`; the right-hand diagram
labels only the two midpoints that exist. The quad fragment `{v0, m01,
m12, v2}` is the region above/left of the `m01–m12` cut; the small triangle
`{m01, v1, m12}` is the corner below/right of it.)

Resulting faces — **exactly two**, no inner vert:

- A **triangle** carved off the shared corner: corner ring
  `{m01, v1, m12}`. This is the only fragment that contains `v1`.
- A **quad** holding the rest: corner ring `{v0, m01, m12, v2}` (the
  connecting edge `m01–m12` is one of its sides; `v1` is *not* on this
  fragment, and the uncut edge `{v2,v0}` is its fourth side).

So `cut_count = 2` on a triangle takes **1 triangle → 2 fragments (1 small
triangle + 1 quad)**. Unlike the quad-adjacent case (which leaves a
pentagon), the triangle's remaining fragment is a quad, because the
uncut edge contributes only one extra corner rather than two.

Element delta (single isolated triangle, `cuts = 1`):

- **Verts:** `+2` — the two rim midpoints `m01`, `m12`. No inner vert.
  `3 → 5`.
- **Edges:** `+3` — the two cut edges are each halved (`+2`) and the one
  `m01–m12` connecting cut is added (`+1`). `3 → 6`.
- **Faces:** `+1` — the lone triangle becomes the small-triangle + quad
  pair. `1 → 2`.

This is Euler-consistent: the two §3 edge-splits contribute `+2V / +2E`,
then the single face-split contributes `+1E / +1F`. There is **no** second
diagonal cut across the quad fragment — a second cut would instead give
`+2E / +2F` (V 5 / E 7 / F 3), which is *not* the pinned outcome.

The cut is fixed (the shared-corner diagonal); unlike the quad-adjacent
case there is no `quad_corner_type` strategy choice. As in §5.2.1, the
shared corner is unambiguous — only one corner is flanked by two cut edges
— so both backends pick the same `v1` and produce congruent fragments. The
§8 canonical comparison is tolerant of which fragment keeps the original
face's identity.

### 6.3 Triangle, three edges cut

All three edges carry a midpoint. With `use_grid_fill` on (the standard
subdivide), the three midpoints form an **inner triangle**; connecting them
splits the original triangle into **four** congruent triangles (the classic
1-to-4 triangle subdivision, no inner vert needed):

```
         v2                         v2
        /  \                       /  \
       /    \          ==>       m20 -- m12
      /  f   \                   / \    / \
     /        \                 /   \  /   \
    v0 - m01 - v1              v0 - m01 -- v1

   3 edges cut; midpoints m01, m12, m20 connected pairwise.
   1 tri -> 4 tris (centre tri + 3 corner tris).
```

The three connecting splits are `m01`→`m12`, `m12`→`m20`, `m20`→`m01`.
This is the triangle analogue of the quad four-edge case but produces a
*flat* 4-way split with no inner vert (the centre triangle's corners are
the three midpoints). The A/B scaffold for the `tri`-all-three-edges case
pins this 1-to-4 split (1 tri → 4 tris, +3 V, 9 edges) directly against the
BMOP (§8).

---

## 7. The generic fallback and attribute interpolation

### 7.1 Generic connect

When the §4.1 dispatch finds no dedicated template (an n-gon, or a
strategy-disabled case), the operator connects the rim midpoints into the
interior with whatever face-split sequence consumes them validly — pairing
opposite midpoints where it can and connecting odd midpoints to the
nearest corner otherwise. The result is topologically valid but its
fragment count is configuration-dependent; §8 steers A/B fixtures to the
dedicated-pattern shapes (tri / quad) to keep the comparison crisp.

### 7.2 Attribute interpolation at the new verts

Two kinds of new vert get attributes:

- **Edge midpoint `m`** (every cut). Its per-vert customdata is the
  **linear blend** of the edge's two endpoints at the cut parameter `t`
  (so `0.5·a + 0.5·b` for the core midpoint). Each **loop** that gains
  `m` as a corner gets per-loop customdata (UVs, vertex colours)
  linearly interpolated *along that loop's edge* — i.e. blended between
  the two loops of the face that flanked the cut edge, at the same `t`.
  This is a straight lerp, the same family of per-element interpolation
  the dissolve / poke / inset operators use, but here always between
  exactly two sources along one edge (never a polygon-wide blend).
  Because the blend is two-source-linear, an A/B test that decorates the
  fixture with a UV layer can pin that the midpoint's UV is the average
  of the edge endpoints' UVs — *subject to the canonical form actually
  comparing the UV axis* (§8).

- **Inner vert `c`** (four-edge quad, §5.4). Its per-vert customdata is
  the blend of the **face's** corner verts (the centroid blend, equal
  weights for a quad). Its loop customdata is the per-corner average of
  the face's loops. This is the one place subdivide does a polygon-wide
  (rather than along-one-edge) blend.

No new edge or face introduces attributes of its own beyond what it
inherits: a split fragment's per-face customdata is **copied** from the
original face (verbatim, like
[`DUPLICATE.md`](DUPLICATE.md) §4 — each fragment has exactly one source
face), and a halved edge's per-edge customdata is copied from the edge it
was split from. Only the genuinely *new* verts (midpoints, inner verts)
are interpolated; everything else is a copy.

---

## 8. Equivalence and testing

Two subdivide-edges implementations are compatible if, for every
`(edges, cuts)` tuple and every input mesh, the post-subdivide meshes are
**isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Fragment-face identity reshuffling.** Which fragment of a re-split
  face keeps the "original" face's identity, and the iteration order of
  the output buffers, depend on loop-cycle start corner and split order.
  The canonical comparison is tolerant of face/edge identity reshuffling;
  what is pinned is the *set* of fragments (their corner rings) and the
  midpoint/inner vert positions.

- **Pattern rotation tiebreak.** When a face's cut mask is symmetric (e.g.
  a quad with two opposite edges cut — two rotations match), the chosen
  rotation can differ between implementations without changing the
  resulting topology, because the two rotations produce congruent
  fragments. A/B fixtures should avoid configurations whose distinct
  rotations produce *non-congruent* fragments unless both sides' rotation
  direction is known to match.

- **Floating-point determinism on midpoint positions.** Midpoints are a
  single lerp at `t = 0.5`; for the core (no smooth, no fractal) the
  result is bit-stable up to the canonical position quantum. Smoothing /
  fractal introduce trig / RNG and need the §9 tolerances.

- **Attribute-axis coverage.** A scaffold that decorates the fixture with
  a UV (or other CD) layer to pin the §7.2 midpoint interpolation only
  pins that axis if `bmesh-compat-tests/src/canonical.rs` actually
  compares it. Confirm the canonical form captures the relevant layer
  kind before relying on a decorated scaffold; otherwise the assertion
  pins topology only (the value-comparison axis is the natural follow-up
  — see the project's canonical-coverage rule).

Strong A/B cases to cover (building on the fixtures in
`bmesh-compat-tests/src/fixtures.rs`). The scaffolds landed in
`op_subdivide_edges.rs` drive the operator the standard-subdivide way
(`use_grid_fill` and `use_single_edge` on, `quad_corner_type =
STRAIGHT_CUT`), so each face is genuinely re-split; the expected element
deltas below are the **observed** BMOP outcomes, pinned cross-backend:

- **Quad, one edge cut.** `quad` fixture, one perimeter edge selected.
  Pins the §3 midpoint insertion + §5.1 single-edge re-split: +1 midpoint
  vert, the cut edge halved plus the interior connects (7 E total), 1 quad
  → 3 faces.

- **Quad, two adjacent edges cut (`STRAIGHT_CUT`, default).** `quad`
  fixture, two edges sharing a corner selected (e.g. `{0,1}` and `{1,2}`).
  Pins §3 over two edges + the §5.2.1 single corner cut at the default
  `quad_corner_type`: +2 rim midpoints (6 V), 7 E, 1 quad → **2 fragments
  (1 triangle + 1 pentagon)**, no inner vert. Contrast the opposite-edge
  case (2 quads) — same cut count, different topology because the cut
  edges share a corner.

- **Quad, all four edges cut.** `quad` fixture, all four perimeter edges
  selected. Pins §3 over four edges + the §5.4 plus-split: +4 rim
  midpoints + 1 centre vert (9 V), 12 E, 1 quad → 2×2 grid (4 faces).

- **Triangle, one edge cut.** `tri` fixture, one edge selected. Pins §3 +
  the §6.1 connect-to-apex split: +1 midpoint (4 V), 5 E, 1 tri → 2 tris.

- **Triangle, two adjacent edges cut.** `tri` fixture, two edges sharing
  a corner selected (`{0,1}` and `{1,2}`). Pins §3 over two edges + the
  §6.2 single corner cut: +2 rim midpoints (5 V), 6 E, 1 tri → **2
  fragments (1 small triangle `{m01,v1,m12}` + 1 quad `{v0,m01,m12,v2}`)**
  via the single `m01`→`m12` corner cut, no inner vert.

- **Triangle, all three edges cut.** `tri` fixture, all three edges
  selected. Pins §3 + the §6.3 1-to-4 split: +3 midpoints (6 V), 9 E, 1
  tri → 4 tris.

- **Shared interior edge of two quads.** `two_quads_shared_edge` fixture,
  the shared edge selected. Pins the §2 crack-free shared-midpoint
  contract: the midpoint is created **once** and shared by both faces'
  loop cycles (7 V), and each quad re-splits independently from it via
  §5.1 — crack-free across the shared midpoint, 2 faces → 6 faces.

- **Whole grid subdivided.** `grid_3x3` (or `grid_3x3_faces`) with every
  edge selected. Pins the full-mesh re-split and the crack-free shared-edge
  behaviour at scale (every interior quad becomes a 2×2 grid sharing rim
  midpoints, producing the finer grid with no cracks).

- **Quad with a UV layer, all four edges cut.** Pins the §7.2 linear
  midpoint UV interpolation (each rim midpoint's UV is the average of its
  edge's two corners; the §5.4 inner vert's UV is the face-corner average)
  — *subject to the canonical-form coverage note above*.

---

## 9. Deferred parameters (survey)

The following parameters modify the §3–§7 skeleton but are **not** part of
the core this guide develops. They are surveyed here so an implementor
knows what the full operator surface looks like, and each is tracked as a
separate parity row.

### 9.1 `smooth` / `smooth_falloff` / `use_smooth_even`

After a midpoint is placed on its chord, the smooth offset pushes it off
the chord along an interpolated direction derived from the edge
endpoints' normals — approximating where a Catmull–Clark limit surface
would put it. `smooth_falloff` selects the curve mapping cut-parameter to
offset magnitude; `use_smooth_even` keeps the offset even across uneven
edges. At `smooth = 0` (the core) every midpoint stays on its chord and
these are no-ops. Deferred.

### 9.2 `fractal` / `along_normal` / `seed`

A seeded RNG displaces each midpoint by a random vector scaled by
`fractal`; `along_normal` constrains a fraction of that displacement to
the surface normal. Used for terrain-style roughening. At `fractal = 0`
(the core) no displacement. Deferred — and inherently hard to A/B-pin
exactly because it depends on matching the RNG sequence; a parity test
would compare against a fixed seed with BMesh's exact RNG, or compare
statistical properties only.

### 9.3 Corner strategies (`quad_corner_type`, `use_only_quads`)

The pattern gates `use_grid_fill` (§5.4 / §6.3 all-edges) and
`use_single_edge` (§5.1 / §6.1 one-edge) are **part of the core** — the
standard subdivide drives them on, and the §5 / §6 patterns are written for
that configuration. What remains deferred here:

- **`quad_corner_type` default strategy** (`STRAIGHT_CUT`) for the
  quad-two-adjacent case is **part of the core** and fully specified in
  §5.2.1 (one straight `m01–m12` corner cut → 1 triangle + 1 pentagon,
  `+2V / +3E / +1F`). It is the default-parameter outcome, so an
  implementor must produce it for a defaults-driven subdivide; a backend
  that *declines* the adjacent case (inserting the two midpoints but
  laying no cut) diverges from BMesh at default params.
- **`quad_corner_type` non-default strategies** (`INNERVERT` / `PATH` /
  `FAN`) for the quad-two-adjacent case are now **fully distilled** in
  §5.2.2 (`INNERVERT`), §5.2.3 (`PATH`), and §5.2.4 (`FAN`) — each with
  its surgery order, fragment rings, and V/E/F deltas (INNERVERT
  V 7 / E 9 / F 3 with an inner vert; PATH and FAN both V 6 / E 8 / F 3
  with no inner vert). They share the §5.2.1 shared-corner anchor and the
  far corner `v3`, differing only in interior geometry: `PATH` chains the
  corner cut with a `v0–v2` second cut, `FAN` spokes both midpoints to
  `v3`, `INNERVERT` drops a vert on the corner cut and spokes it to `v3`.
  Each is pinned by a runnable self-test scaffold in
  `bmesh-compat-tests/tests/op_subdivide_edges.rs`
  (`subdivide_edges_quad_two_adjacent_edges_innervert` / `_path` / `_fan`)
  driving the BMesh BMOP with the strategy's `quad_corner_type` integer;
  the loopmesh dispatch for these strategies (and a `SubdivideParams`
  corner-type setter) is the remaining implementation work.
- **`use_only_quads`** — restricts the per-face re-split to quad faces,
  skipping triangles and n-gons; used by loop-cut. **Specified at
  `cuts = 1` below; the multi-cut interaction is deferred to §9.5.**

  The gate sits in front of the per-face dispatch (§4 / §5 / §6), *not*
  in front of the per-edge midpoint insertion (§3). The two passes are
  independent: every cut edge gains its midpoint and is halved by §3
  regardless of `use_only_quads`, because midpoint insertion walks the
  cut-edge set, not the touched-face set. The gate then filters the
  per-face pass — when a touched face has a corner count other than 4,
  that face is dropped from re-split dispatch and left as a flat-cornered
  n-gon: the §3 midpoint(s) dangle as 180° corners on its rim, exactly
  the same "midpoint inserted, no interior connection" outcome as a
  gate-off face (the §1 pattern-gating note). A touched *quad* still
  re-splits by its normal §5 pattern (§5.1 one-edge, §5.2 two-edge,
  §5.4 four-edge).

  The discriminating configuration is a cut edge **shared between a quad
  and a non-quad**. The shared midpoint is created once by the kernel
  edge-split and is seen by both faces' loop cycles (the §2 / §4
  shared-edge contract), so the strip stays crack-free. With
  `use_only_quads` on, the quad side re-splits (its §5.1 one-edge
  pattern fires off the shared midpoint) while the non-quad side is left
  flat — the midpoint sits as a 180° corner on the non-quad's rim, raising
  its corner count by one but not splitting it. With `use_only_quads`
  **off** (the default), both faces re-split off the shared midpoint
  (§5.1 / §6.1), so the two configurations produce distinct topology on
  the non-quad side: this is the contrast that makes the gate observable.
- The **`use_grid_fill` grid-vs-fan divergence for `cuts ≥ 2`**: for
  `cuts = 1` the four-edge quad fill is the same one-inner-vert plus
  either way, so the divergence only appears once §9.5 (multi-cut) lands.

### 9.4 `use_sphere`

Projects each new midpoint onto the unit sphere after placement, for
constructing spherical primitives from a coarse cage. Deferred.

### 9.5 Multi-cut (`cuts ≥ 2`)

Generalises the per-edge split to `N` evenly-spaced midpoints (§3.3) and
the per-face patterns to `(N+1) × (N+1)` grids / tri-fans. The dispatch
key is the same `(face corners, cut_count)`; only the per-pattern surgery
scales up. Deferred — the core pins `cuts = 1` first.

---

## 10. Complexity

For an input of `E` cut edges on a mesh whose touched faces have total
perimeter `P`:

- **Phase one (midpoint insertion):** O(`E · cuts`) — one kernel
  edge-split per cut, each O(1) amortised (radial-cycle-preserving local
  surgery).
- **Phase two/three (dispatch + re-split):** O(`P`) to count cut edges
  per touched face and match rotations, plus O(fragments) face-split
  Euler operators, each O(1) amortised. The pattern dispatch is a small
  constant-bounded table lookup per face.
- **Attribute interpolation:** O(1) per new vert (a two-source or
  face-wide lerp), O(loops) per re-split face for the per-loop blends.

Total: O(`E · cuts + P`). Linear in the size of the cut region. No
search, no heap, no fixed-point iteration — subdivide is a single forward
pass, which is why it is cheap enough to drive interactive loop-cut and
primitive construction.

Persistent allocations: the per-face vert tables the multi-cut patterns
build (for `cuts ≥ 2`), and the output buffers. For the `cuts = 1` core
the per-face working set is a handful of vert pointers.

---

## 11. Inverse

Subdivide-edges' rough inverse is **unsubdivide** (and, for the regular
grid case, dissolving the inserted midpoint verts and inner verts to
merge the fragments back). It is only an inverse in the regular-grid
sense: a uniformly-subdivided quad can be un-subdivided by dissolving the
inner vert and the four rim midpoints (each an edge-pair after the
fragments merge), restoring the original quad. An irregular subdivide
(mixed cut counts per face) has no clean inverse because the fragment
shapes don't recompose to the originals. See the dissolve family
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md),
[`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md)) for the per-element removal the
grid-case inverse composes.
