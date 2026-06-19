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
| `cuts` | int | `1` | Number of midpoint verts to insert per edge. `cuts = 1` is the core single-midpoint case (the bulk of this guide). `cuts = N` inserts `N` evenly-spaced verts at `t = i/(N+1)` (§3.3) and the per-face patterns generalise to `(N+1) × (N+1)` lattices; that generalisation is now fully distilled in §9.5. |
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

The operator emits three output buffers. Each is the set of elements
carrying one of three internal marks the operator stamps as it works; the
marks **overlap**, and `geom.out` is their union. Getting the partition
right matters — an implementor re-deriving these buffers must reproduce
*which mark each created element gets*, not infer the buffers from a
"created vs. untouched" reading. The rules below are stated per mark; the
worked cardinalities in §1.1 pin them.

- **Split mark → `geom_split.out`.** Stamped during **phase one only**
  (§3), on the products of the per-edge midpoint split and *nothing else*.
  For each cut edge this is: every inserted midpoint vert, plus **both**
  edge-halves the cut leaves behind (the retained half and the freshly
  made half — and for `cuts = N`, all `N + 1` segment edges, re-stamped as
  the multi-cut walks the edge). No face ever carries the split mark, and
  **no element created by a per-face pattern (§5 / §6 / §7) carries it**.
  So `geom_split.out` is exactly the rim geometry of the cuts: `cuts`
  verts and `cuts + 1` edges per cut edge, zero faces. This buffer is the
  one the §8 A/B `geom_split.out` arm matches today.

- **Inner mark → `geom_inner.out`.** Stamped on two distinct populations,
  which is the fact the old prose missed:

  1. **Every inserted midpoint vert**, marked inner at creation in §3 — so
     *all* rim midpoints land in `geom_inner.out`, not just interior
     geometry. This is why a single-edge cut, whose only new element is one
     rim midpoint, yields `geom_inner.out = {1 vert, 0 edges, 0 faces}`:
     the midpoint is inner, and the §5.1 connecting edges/fragments are
     **not** marked inner (see below).
  2. **The interior geometry a *grid-style* pattern lays down** — the
     connecting edges, the interior lattice verts (themselves created by
     the same midpoint-insertion path of §3, hence inner), and the new
     interior faces. Only the **four-edge quad fill (§5.4)** and the
     **three-edge tri fill (§6.3)** stamp their interior edges and faces
     inner; so does the connecting edge of the **no-template two-edge
     fallback (§4.3 / §7.1)**. The corner-cut / fan patterns (§5.1, §5.2,
     §5.3, §6.1, §6.2) do **not** mark their connecting edges or fragment
     faces inner at all — their only inner contribution is the rim
     midpoints from rule 1.

  Concretely: a pattern's connecting edges and fragment faces are in
  `geom_inner.out` **iff** that pattern is one of the grid fills (§5.4,
  §6.3) or the two-edge fallback; the inner verts a grid fill subdivides
  into its lattice are always inner (they are §3 midpoints by another
  name), and so is the lone non-grid interior vert — the §5.2.2 INNERVERT
  vert `c` — which is born on the same §3 midpoint-insertion path and is
  therefore inner even though INNERVERT's connecting edges and fragment
  faces are not (see the §5.1 note). When mapping a pattern's created
  elements to slots, consult the
  per-pattern note in its §5 / §6 subsection (and §9.5 for the multi-cut
  lattices) — the inner-marking is pattern-dependent, not uniform.

- **`geom.out`** — the **union** of three mark-sets: the split mark, the
  inner mark, **and a third per-face "re-split" mark** stamped on every
  face the dispatcher chooses to re-split (§4), plus on every input edge at
  the very start. It is emphatically **not** "every vert/edge/face the
  operator created or replaced". A re-split face contributes to
  `geom.out` as the **single** face that carried the re-split mark (the
  one face the dispatcher flagged), *not* as all of its resulting
  fragments — fragments enter `geom.out` only through whatever inner mark
  their pattern did or didn't apply. So a single-edge-cut quad, whose §5.1
  pattern marks no fragment inner, contributes exactly **one** face to
  `geom.out` (the flagged original), giving `geom.out = {1 vert, 2 edges,
  1 face}` — far fewer than its three fragments. Where a grid fill *does*
  mark fragments inner (§5.4 / §6.3), those fragments add to the face
  count on top of the one re-split mark.

Like the dissolve family's `region.out`, these are operator-framework
plumbing for selection flush; downstream consumers may treat them as
sets, not ordered lists (per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)).

### 1.1 Worked slot cardinalities (the pinned oracle)

The two configurations below are pinned cross-backend in §8; their slot
counts are the load-bearing check on the partition rules above.

**Single-edge cut of a quad** (`cuts = 1`, one perimeter edge,
standard-subdivide flags, §5.1 fires):

| Slot | Verts | Edges | Faces | Why |
|---|---|---|---|---|
| `geom_split.out` | 1 | 2 | 0 | the one midpoint + its two edge-halves (§3) |
| `geom_inner.out` | 1 | 0 | 0 | only the midpoint is inner; §5.1 marks no fragment |
| `geom.out` | 1 | 2 | 1 | split ∪ inner ∪ {the one re-split-marked face} |

The `geom.out` face count is **1, not 3** — the three §5.1 fragments are
absent from every mark-set except the original face's re-split mark.

**Fully cut quad, `cuts = 2`, grid fill (§5.4 / §9.5.1)** — all four edges
cut, `use_grid_fill` on:

| Slot | Verts | Edges | Faces | Why |
|---|---|---|---|---|
| `geom_split.out` | 8 | 12 | 0 | 2 midpoints × 4 edges; 3 segment-edges × 4 edges (§3) |
| `geom_inner.out` | 12 | 12 | 8 | 8 rim midpoints + 4 interior lattice verts; the fill's interior edges and its 8 new fragment faces |
| `geom.out` | 12 | 24 | 9 | split ∪ inner ∪ re-split mark: 12 verts (8 shared), 12 split + 12 inner edges, 8 inner fragments + 1 re-split-marked original |

Here the grid fill marks its interior verts/edges/faces inner, so
`geom_inner.out` is rich; the `+1` face in `geom.out` over
`geom_inner.out` is the single original face carrying the re-split mark.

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

### 3.3 N>1 cuts (the multi-cut per-edge split)

For `cuts = N`, an input edge `e = {v_a, v_b}` is split into `N + 1`
equal segments by inserting `N` evenly-spaced verts. The cut at index
`i` lands at parameter

```
   t_i = i / (N + 1)          for i = 1 .. N
```

measured from the edge's first endpoint `v_a` (the cut parameter is
**directional**, exactly as in §3.2). So for `N = 2` the two midpoints
sit at `t = 1/3` and `t = 2/3`; for `N = 3` at `1/4, 2/4, 3/4`; and so
on. Each new vert's position is the chord lerp
`(1 - t_i)·v_a.co + t_i·v_b.co` (the smooth / fractal parameters then
displace it off the chord per §9, but at their defaults it stays on the
straight segment).

```
   before:   v_a ------------------------------ v_b      (edge e)

   N = 2:    v_a ------ m1 ------ m2 ------ v_b           (3 segments)
                       t=1/3     t=2/3

   N = 3:    v_a --- m1 --- m2 --- m3 --- v_b             (4 segments)
                   t=1/4  t=2/4  t=3/4
```

The kernel split is the same split-edge-make-vert Euler operator as the
single-cut case (§3.1), invoked `N` times along `e` (equivalently the
multi-vert split-edge form, `BM_edge_split_n`, which inserts all `N`
verts in one call). As in §3.1, **every radial cycle is preserved**:
each loop of each face incident to `e` is duplicated `N` times so the
face's loop cycle now reads `... v_a → m1 → m2 → ... → mN → v_b ...`,
with all `N` midpoints sitting as flat (180°) corners on the rim until
phase three re-splits the face. All `N` midpoints are **tagged** as
inner / newly created (§3.1) so the per-face dispatch can find them.

Because the midpoint insertion is purely per-edge and shared-midpoint
(§2), a cut **interior** edge gets its `N` midpoints **once**, seen by
both incident faces' loop cycles — so a multi-cut of a shared edge is
crack-free for the same reason the single-cut is (each midpoint vert is
a single shared element, not duplicated per face). This is what lets a
fully-multi-cut grid stay welded (§9.5).

The ordering of the `N` midpoints along the edge is the load-bearing
input to the per-face multi-cut re-split (§9.5): the patterns walk each
cut edge's midpoint run *in segment order* to build the `(N+1) × (N+1)`
lattice, so an implementation must record the midpoints per edge in the
`v_a → v_b` order the cuts were placed (or recover that order by sorting
on `t_i`).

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

**Output-slot note (§1).** This pattern marks **none** of its connecting
edges or fragment faces inner — its only contribution to `geom_inner.out`
is the rim midpoint `m01` (marked inner at insertion in §3). So in
`geom.out` this re-split face appears as the **single** re-split-marked
original face, not as three fragments. (Same rule for §5.2's corner-cut /
PATH / FAN strategies and §5.3: connecting edges and fragment faces are
un-marked; only their rim midpoints are inner. The §5.2 **INNERVERT**
strategy is the one exception among the non-grid quad patterns: its
interior vert `c` is born by the same midpoint-insertion path of §3, so
`c` **is** inner — but INNERVERT's connecting edges and fragment faces are
still un-marked, exactly like the others. So INNERVERT's
`geom_inner.out` is `{3 verts, 0 edges, 0 faces}`: the two rim midpoints
`m01`, `m12` plus the inner vert `c` — all three of its `ΔV = +3` verts,
and none of its `+5E / +2F` of edge/face geometry — cross-check the
§5.2.2 table.)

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

**Output-slot note (§1).** This grid fill is one of the two patterns that
**does** mark its interior geometry inner: the inner vert(s) `c`, every
interior connecting edge, and every new fragment **face** are stamped
inner, so they all land in `geom_inner.out` (alongside the rim midpoints,
which are inner for every pattern). One fragment keeps the original face's
identity and is *not* re-stamped, so `geom_inner.out`'s face count is one
short of the total fragment count; the missing face re-enters `geom.out`
through the per-face re-split mark. For `cuts = N` the fill subdivides its
plus-edges into the `(N+1) × (N+1)` lattice (§9.5.1) and marks **all** of
that lattice's interior verts/edges/faces inner — see §1.1's `cuts = 2`
worked counts.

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

**Output-slot note (§1).** Like §5.1, this pattern marks **no** connecting
edge or fragment face inner; only the rim midpoint `m01` is inner. The
single re-split-marked original face is the face this re-split contributes
to `geom.out`. (Same for the §6.2 two-edge corner cut.)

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

**Output-slot note (§1).** This is the second grid-style fill (with §5.4)
that marks its interior geometry inner: the three connecting edges and the
new fragment **faces** are stamped inner, so they enter `geom_inner.out`
(the three rim midpoints are inner as always; there is no interior vert at
`cuts = 1`). As in §5.4, one fragment keeps the original face's identity
and is not re-stamped, so the missing face re-enters `geom.out` via the
per-face re-split mark. For `cuts = N` the fill builds the triangular
lattice (§9.5.2) and marks all its interior verts/edges/faces inner.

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

**Output-slot note (§1).** The specific **two-edge no-template fallback**
(a face with exactly two cut edges that matched no dedicated pattern —
e.g. an n-gon with two cuts) marks each connecting edge it lays down
inner, so those edges enter `geom_inner.out`. This is the one non-grid
path that inner-marks a connecting *edge*; it does not mark fragment faces
inner. The broader generic connect for other cut counts marks nothing
inner beyond the rim midpoints.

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

- **Multi-cut (`cuts ≥ 2`), the canonical lattice cases (§9.5).** Drive
  the operator the standard-subdivide way with `cuts = 2` (and a
  `cuts = 3` spot-check) and pin the §9.5 lattice deltas:
  - Fully-cut quad, `cuts = 2` → the `3 × 3` grid (§9.5.1): `quad`
    fixture, all four edges, **V 16 / E 24 / F 9**; `cuts = 3` →
    **V 25 / E 40 / F 16**.
  - Fully-cut triangle, `cuts = 2` → the tri lattice (§9.5.2): `tri`
    fixture, all three edges, **V 10 / E 18 / F 9** (one interior vert);
    `cuts = 3` → **V 15 / E 30 / F 16** (three interior verts).
  - One-edge quad / triangle at `cuts = 2` (§9.5.3 fans):
    **V 6 / E 8 / F 3** and **V 5 / E 7 / F 3**.
  - Shared interior edge of two quads at `cuts = 2` (§9.5.4 crack-free):
    `two_quads_shared_edge`, shared edge, **V 8 / E 13 / F 6**.

---

## 9. Deferred parameters (survey)

The following parameters modify the §3–§7 skeleton but are **not** part of
the core this guide develops. They are surveyed here so an implementor
knows what the full operator surface looks like, and each is tracked as a
separate parity row.

### 9.1 `smooth` / `smooth_falloff` / `use_smooth_even`

After a midpoint is placed on its chord by §3, the `smooth` offset pushes
it **off the chord** toward where a Catmull–Clark limit surface would
bow the edge. The displacement is built per-midpoint from the **vertex
normals of the cut edge's two endpoints**: where those normals diverge
(a creased or curved region), the midpoint bulges out; where they agree
(a flat region) the midpoint stays on the chord and `smooth` is a no-op.
This is why `smooth` is only observable on **non-coplanar** geometry — a
flat grid has uniform vertex normals, so its endpoint normals never
diverge and the offset is identically zero.

This section is a **placement rule** layered on top of §3, not a change
to the per-face dispatch: it alters *only* where each inserted midpoint
lands. Every topology rule of §3–§7 (which edges are cut, which faces
re-split, fragment counts) is unchanged. The §3 chord position is the
`smooth = 0` instance of the rule below; the whole offset scales linearly
in `smooth`, so `smooth = 0` recovers the flat midpoint exactly.

#### 9.1.1 Inputs the placement reads

For a midpoint inserted on edge `e = {v_a, v_b}` at cut parameter
`t = perc` (the §3.2 / §3.3 directional parameter, `0.5` for a single
centre cut, `i/(N+1)` for the multi-cut runs):

- `co_a = v_a.co`, `co_b = v_b.co` — the endpoint positions. The flat
  chord position is `co_flat = lerp(co_a, co_b, t)` (the §3 midpoint).
- `no_a = v_a.no`, `no_b = v_b.no` — the endpoint **vertex** normals.
  The weighting convention here is load-bearing for floating-point parity
  and is pinned precisely in §9.1.5: BMesh uses the **angle-weighted**
  (Thürmer–Wüthrich) vertex normal — the incident face normals summed
  with each weighted by the *interior corner angle* the vertex subtends
  in that face, then renormalised — **not** an area-weighted or a plain
  unweighted average. These are the load-bearing inputs: the curved
  target is derived entirely from how `no_a` and `no_b` lean relative to
  the chord direction, so the weighting choice changes the bulge
  direction even at otherwise-identical geometry.
- `smooth` (the scalar parameter), `smooth_falloff` (a curve enum), and
  `use_smooth_even` (a bool) — the three knobs this row tracks.

A precondition: the endpoint vertex normals must be **current** before
the offset is computed. An implementation that defers normal computation
must ensure the cut edge's endpoint normals are up to date at placement
time, or the bulge direction is undefined. (For the chord-only core this
never mattered; for `smooth ≠ 0` it is a real ordering constraint.)

#### 9.1.2 The curved target (direction off the chord)

The curved position is the point a **circular arc** would reach at
parameter `t`, where the arc is chosen so that it passes through both
endpoints and meets the surface tangentially at each end. "Tangentially"
means the arc leaves each endpoint travelling in the plane perpendicular
to that endpoint's vertex normal — the same plane the surface is locally
flat in. Rather than walking the straight chord from `co_a` to `co_b`, the
midpoint rides this arc, so it bows off the chord by an amount that grows
with how far the endpoint normals lean away from being perpendicular to
the chord. Where both normals are already chord-perpendicular (a flat
strip), the arc straightens into the chord and there is no bow.

Reproducing the bulge to floating-point parity needs the arc's geometry
pinned exactly: it is a true circular arc with a definite centre and a
radius that varies along it, **not** "lerp along the chord, then push out
along the average normal." The rest of this subsection derives that arc
from its defining conditions and states the interpolation rule and the
degeneracy fallbacks. The pseudocode is illustrative geometry, with
descriptive names; the identifier choices and step ordering here are the
guide's, not anyone's source layout.

##### Geometry of the single arc

Take two endpoint positions `start`, `end`, a unit normal the arc must
respect at each (`normal_at_start`, `normal_at_end` — in the dual blend
below these are *not* simply the two raw vertex normals), the unit chord
direction `chord_dir = normalize(start − end)`, and a parameter `t`.

The arc lives in a single plane — the **arc plane** — that contains both
endpoints. Pick its normal `arc_plane_normal` as the chord-perpendicular
component of the two respected normals: average them, then take the part
orthogonal to the chord. Concretely `cross(average_normal, chord_dir)`,
renormalised, where `average_normal = normalize(normal_at_start +
normal_at_end)`. This direction is, by construction, perpendicular to the
chord and to the "up" that both endpoint normals share, so spinning a
radius in this plane sweeps the arc from one endpoint to the other.

The arc's **centre** is the point equidistant from the two endpoints whose
radius to each end is perpendicular to that end's respected normal — that
is what makes the arc tangent to the surface there. Within the arc plane
this is two linear constraints, one per endpoint: the centre lies on the
line through `start` along the in-plane part of `normal_at_start`, and on
the line through `end` along the in-plane part of `normal_at_end`. A third
constraint pins the result into the arc plane itself. Solving the three
together gives the centre; any reasonable formulation that enforces these
three conditions lands the same point. One direct way is to intersect
three planes:

```rust
fn arc_point(start, normal_at_start, end, normal_at_end, chord_dir, t) -> Vec3 {
    // Arc plane: perpendicular to the chord and to the shared "up".
    let average_normal = normalize(normal_at_start + normal_at_end);
    let arc_plane_normal = cross(average_normal, chord_dir);
    if length(arc_plane_normal) == 0.0 {
        // The respected normals are parallel to the chord: no bow exists.
        return lerp(start, end, t);
    }
    let arc_plane_normal = normalize(arc_plane_normal);

    // Centre = equidistant point whose radius is perpendicular to each
    // endpoint normal, confined to the arc plane. Express each condition
    // as a plane the centre must lie on, then intersect:
    //   - radius at `start` ⊥ normal_at_start  (in-plane part of that normal)
    //   - radius at `end`   ⊥ normal_at_end    (in-plane part of that normal)
    //   - centre lies in the arc plane itself.
    let in_plane_start = project_out(cross(arc_plane_normal, normal_at_start),
                                     arc_plane_normal);
    let in_plane_end   = project_out(cross(arc_plane_normal, normal_at_end),
                                     arc_plane_normal);
    let arc_center = match intersect_three_planes(
        plane_through(start, in_plane_start),
        plane_through(end,   in_plane_end),
        plane_through(start, arc_plane_normal),
    ) {
        Some(c) => c,
        // Near-parallel constraints: no finite centre, treat as straight.
        None => return lerp(start, end, t),
    };

    // Two radius vectors out of the centre, one to each endpoint.
    let radius_vec_start = start - arc_center;
    let radius_vec_end   = end   - arc_center;
    let radius_at_start = length(radius_vec_start);
    let radius_at_end   = length(radius_vec_end);
    let unit_radius_start = radius_vec_start / radius_at_start;
    let unit_radius_end   = radius_vec_end   / radius_at_end;

    // Sweep DIRECTION by great-arc interpolation; blend RADIUS LINEARLY.
    match slerp_unit(unit_radius_start, unit_radius_end, t) {
        Some(swept_direction) =>
            arc_center + swept_direction * lerp(radius_at_start, radius_at_end, t),
        // Endpoints diametrically opposite: no unique sweep, go straight.
        None => lerp(start, end, t),
    }
}
```

Either constraint endpoint anchors the in-plane confinement equally well;
what matters is that all three conditions hold simultaneously. The two
specifics that are easy to get wrong:

- **The radius varies — `lerp(radius_at_start, radius_at_end, t)`, never a
  constant.** Only the radius *direction* follows the great-arc sweep; its
  *length* is the straight linear blend of the two endpoint radii. On an
  asymmetric crease the two radii differ, and holding the radius fixed
  moves the midpoint off where BMesh places it.
- **The chord direction is `normalize(start − end)`** — start minus end —
  and that one sign convention has to flow through every step. It sets the
  sign of `arc_plane_normal`, which the in-plane projections and the plane
  that pins the arc plane all share; flipping it for some steps but not
  others computes a different centre. Keep the single `start − end`
  convention everywhere.

##### Why a dual blend, and which normal each arc respects

A single arc honouring `n_a` at one end and `n_b` at the other leaves a
visible kink down the middle of the swept strip when the two endpoint
normals differ. The fix is to build **two** one-sided arcs — each keyed to
a *single* endpoint's normal — and blend them across the edge. Each
one-sided arc treats the edge as if it were creased symmetrically about
its one endpoint:

- The **start-keyed** arc respects `n_a` at `co_a` and, at the far end
  `co_b`, the **reflection of `n_a`** across the chord. `n_b` plays no part.
- The **end-keyed** arc respects `n_b` at `co_b` and, at the near end
  `co_a`, the **reflection of `n_b`** across the chord. `n_a` plays no part.

Reflecting an endpoint's normal to stand in for the far-end normal is what
makes each arc one-sided: the far end behaves as a mirror image of the near
end, so the arc bulges purely according to that one endpoint's lean.
Blending the start-keyed and end-keyed results at the same `t` cancels the
midline kink.

```rust
let chord_dir = normalize(co_a - co_b);

// Start-keyed arc: driven entirely by n_a (its own reflection supplies
// the far-end normal).
let reflected_n_a = reflect(n_a, chord_dir);
let toward_start = if nearly_equal(n_a, reflected_n_a) {
    lerp(co_a, co_b, t)
} else {
    arc_point(co_a, n_a, co_b, reflected_n_a, chord_dir, t)
};

// End-keyed arc: driven entirely by n_b.
let reflected_n_b = reflect(n_b, chord_dir);
let toward_end = if nearly_equal(n_b, reflected_n_b) {
    lerp(co_a, co_b, t)
} else {
    arc_point(co_a, reflected_n_b, co_b, n_b, chord_dir, t)
};

let co_curved = lerp(toward_start, toward_end, t);
```

`reflect(n, chord_dir)` is the ordinary reflection of `n` in the plane
whose normal is `chord_dir`, i.e. `n − 2·(n·chord_dir)·chord_dir`. Note
this means the `average_normal` each `arc_point` call forms (§9.1.2 above)
is *not* the average of the two distinct endpoint normals — within a single
call it averages one endpoint's normal with that **same** normal's
reflection across `chord_dir`. The component of `n` along `chord_dir`
cancels under that average, so `average_normal` is exactly the
chord-perpendicular part of that one endpoint's normal — which is precisely
the "up" the arc plane needs.

Each arc has its own degeneracy guard, comparing an endpoint's normal
against **its own** reflection (`n_a` vs `reflect(n_a, chord_dir)` for the
start-keyed arc; `n_b` vs its reflection for the end-keyed arc). When a
normal coincides with its reflection it already lies in the
chord-perpendicular plane, so reflecting changes nothing and there is no
bow on that side — that arc collapses to the straight chord lerp. The
coincidence test uses a squared-distance threshold of `1e-5` between the
unit normal and its reflection.

The two arcs and their final `lerp(toward_start, toward_end, t)` produce
`co_curved`, the **maximum-bulge** target the midpoint would reach at full
smoothing, before the §9.1.3 magnitude factor scales it back. When both
endpoint normals are equal and perpendicular to the chord (the flat case),
both arcs degenerate and `co_curved = co_flat`, so `smooth` is a no-op on
flat geometry exactly as §9.1 states.

#### 9.1.3 The offset magnitude (how far toward the curved target)

The final placement is a lerp from the flat chord position toward the
curved target by a scalar `factor`:

```rust
let co_final = lerp(co_flat, co_curved, factor);
```

`factor` is assembled from three multiplicative pieces, in this order:

1. **Falloff shaping** (`smooth_falloff`). A tent function of the cut
   parameter, `tent = 1 − 2·|0.5 − t|` (peaks at `1` for the centre cut
   `t = 0.5`, falls to `0` at the endpoints), is run through the falloff
   curve and added to `1`:

   ```rust
   let mut factor = if falloff == Linear {
       1.0
   } else {
       1.0 + falloff_curve(falloff, 1.0 - 2.0 * (0.5 - t).abs())
   };
   ```

   The `1.0 +` base is load-bearing and must **not** be "corrected" out
   of the formula. At the *exact centre* cut (`t = 0.5`, a single
   midpoint), the tent peaks at `1`, and every non-linear falloff curve
   returns `1` at input `1` (SMOOTH: `3·1² − 2·1³ = 1`; SPHERE:
   `√(2·1 − 1²) = 1`; ROOT: `√1 = 1`; SHARP: `1² = 1`; INVERSE_SQUARE:
   `1·(2 − 1) = 1`). So at the centre `factor = 1.0 + 1.0 = 2.0` for
   *all* the non-linear curves, and the final `lerp(co_flat, co_curved,
   2.0)` **overshoots `co_curved` by ~2×** — uniformly, regardless of
   which non-linear curve is selected. The only curve that lands the
   centre midpoint *exactly* on `co_curved` is **LINEAR**, which pins
   `factor = 1.0` outright. The falloff curve choice therefore makes **no
   difference between the non-linear curves at a single centre cut** (they
   all overshoot identically); the curves only diverge from one another at
   *off-centre* multi-cut midpoints (§3.3), where the tent input is `< 1`
   and each curve shapes the sub-unit tent value differently. The curve
   enum and its shaping function (each maps `[0,1] → [0,1]`, monotonic,
   fixing `0↦0` and `1↦1` except as noted):

   | `smooth_falloff` | Shape of `falloff_curve(val)` | Effect on the bulge |
   |---|---|---|
   | `SMOOTH` (default) | smoothstep `3v² − 2v³` | gentle S-curve taper |
   | `SPHERE` | `sqrt(2v − v²)` | rounder, fuller near the ends |
   | `ROOT` | `sqrt(v)` | fast rise, full early |
   | `SHARP` | `v²` | slow rise, pinched |
   | `LINEAR` | bypassed — `factor` held at `1.0` | uniform full offset, no taper |
   | `INVERSE_SQUARE` | `v·(2 − v)` | similar to SPHERE, slightly fuller |

   `LINEAR` is special-cased *before* the curve: it pins `factor = 1.0`
   outright, skipping the tent entirely, so every midpoint (centre or
   off-centre) gets the same full offset landing exactly on `co_curved`.
   The non-linear curves instead all reach `factor = 2.0` at the centre
   cut (the 2× overshoot noted above), so at a single centre cut the
   observable distinction is *only* LINEAR (on-target) versus the
   non-linear curves (2× overshoot, all coincident). The non-linear
   curves diverge from *each other* only for off-centre multi-cut
   midpoints (§3.3), where the tent input drops below `1` and each curve
   tapers the bulge differently along the run.

2. **Even-offset shell factor** (`use_smooth_even`). When set, `factor`
   is multiplied by a **shell factor** derived from the two endpoint
   normals — the reciprocal of how much the averaged endpoint normal
   foreshortens, i.e. `1 / cos(half-angle between no_a and no_b)`. This
   compensates for uneven edge geometry so the bulge stays a consistent
   *height* rather than a consistent *fraction* across edges of differing
   crease angle. At a flat edge (parallel normals) the shell factor is
   `1.0`, so `use_smooth_even` is a no-op there; it only bites where the
   normals diverge.

   ```rust
   if use_smooth_even {
       factor *= shell_factor(no_a, no_b); // 1.0 when normals are parallel
   }
   ```

3. **The `smooth` scalar.** Finally `factor *= smooth`. This is the
   linear master gain: `smooth = 0` zeroes `factor`, so `co_final =
   co_flat` (the §3 chord midpoint — the core), and the offset scales
   linearly in `smooth`. As a micro-optimisation the final lerp is
   skipped when `factor == 1.0` (already on the curved target).

So the full assembly is:

```rust
let mut factor = falloff_base(falloff, t);   // step 1 (tent + curve, or 1.0 for LINEAR)
if use_smooth_even {
    factor *= shell_factor(no_a, no_b);      // step 2
}
factor *= smooth;                            // step 3 (master gain)
let co_final = lerp(co_flat, co_curved, factor);
```

The inserted midpoint's **vertex normal** is itself the lerp of the
endpoint normals at `t`, renormalised — so a chain of smoothed cuts keeps
plausible normals for any downstream pass.

#### 9.1.4 What `smooth` does *not* touch

- **Topology.** `smooth` moves verts; it never changes which faces
  re-split or how (§4–§7). A `smooth`-on subdivide of a quad is the same
  fragment set as `smooth = 0`, with the inserted verts displaced.
- **Attribute interpolation.** Per-vert / per-loop CD is still the §7.2
  along-edge lerp at `t`; the smooth offset is a *position* displacement
  only and does not re-weight customdata.
- **Original corners.** Only the newly inserted midpoints (and, for the
  four-edge quad, the inner vert) move; pre-existing corners keep their
  positions. The inner vert's `smooth` displacement is its own §5.4/§7.2
  centroid-blend placement, *not* part of the per-midpoint curved offset
  described here. (`use_sphere`, §9.4, is a separate, independently-gated
  option — it projects verts onto a sphere and is orthogonal to the
  `smooth` offset; neither implies the other.)

#### 9.1.5 A/B-pinning notes

The offset is a deterministic function of the endpoint positions,
endpoint vertex normals, `t`, and the three knobs — no RNG (contrast the
§9.2 fractal path, which is RNG-seeded and far harder to pin). So a
`smooth ≠ 0` subdivide is bit-stable up to the canonical position quantum
(`MESH_COMPARISON.md`; the compat harness quantises positions at
`1e-5`), and two backends that share the same vertex-normal convention
and the same arc/falloff/shell formulae land every midpoint at the same
quantised position.

The one cross-backend subtlety is the **vertex-normal convention**: the
bulge direction is read from `no_a`, `no_b`, so a backend whose
vertex-normal weighting differs from BMesh's will bow midpoints in a
slightly different direction even with identical positions. This row
**pins BMesh's convention exactly**, because the A/B oracle recomputes
per-vertex normals across the whole mesh before the BMOP and the bulge is
a direct function of those normals.

**The pinned convention: angle-weighted vertex normals.** BMesh computes
each vertex normal as the sum of its incident face normals, weighted by
the **interior corner angle** the vertex subtends in each face, then
renormalised. This is the Thürmer–Wüthrich (angle-weighted) scheme. It is
**not** area-weighted (the loopmesh side currently guesses area-weighted —
that guess must change to match), **not** an unweighted face-normal sum,
and **not** a plain count average. Precisely, for a vertex `v`:

```rust
let mut n = Vec3::ZERO;
for face_corner in faces_incident_to(v) {
    // The two face edges meeting at this corner of v, as unit vectors.
    let to_prev = normalize(prev_corner.co - v.co); // v -> previous corner
    let to_next = normalize(next_corner.co - v.co); // v -> next corner
    // Interior corner angle of the face at v.
    let angle = acos(clamp(dot(to_prev, to_next), -1.0, 1.0));
    n += face_corner.face.normal * angle;
}
let v_normal = if n != Vec3::ZERO { normalize(n) } else { Vec3::ZERO };
```

Two parity-critical sub-details:

- **The face normal used is the unit (already-renormalised) face normal**,
  *not* an area-scaled face normal. Area scaling is what would make this
  area-weighted; BMesh deliberately uses the unit face normal times the
  corner angle, so the angle is the *only* weight. A face contributes more
  to a vertex normal when the vertex sits at a wider corner of it, not
  when the face is larger.
- **The angle is the corner angle, computed from the two edge directions
  emanating from `v`** (the previous and next corners of that face in loop
  order). Equivalently it is `acos(−dot(e_in, e_out))` where
  `e_in = normalize(v − prev)` and `e_out = normalize(next − v)` are the
  in/out edge vectors in loop order — the same value, just expressed with
  the loop-order edge vectors rather than the corner-emanating vectors.
  BMesh clamps the dot through a safe `acos` so a degenerate (zero-length)
  edge does not produce a NaN; an implementation should clamp likewise.

A backend that reproduces this angle-weighting lands `no_a` and `no_b`
bit-for-bit (up to float order-of-summation noise, which the `1e-5`
position quantum absorbs after the bulge), so the §9.1.2 arc evaluates on
identical inputs. An A/B test should additionally drive a fixture whose
endpoint normals are unambiguous (a clean dihedral fold, where each crease
vert is shared by exactly the two fold quads so its angle-weighted normal
bisects the fold, and the flat verts' normals are the face normal) so any
residual weighting disagreement shows up as a gross position mismatch
rather than a sub-quantum drift. The canonical form already buckets verts
by quantised position, so a divergent bulge is caught directly as a
position mismatch — no canonical-form extension is needed for this row
(contrast the §7.2 UV row, which needs the layer-aware canonical form).

(The same angle-weighting feeds the §9.2 fractal path's `normal` basis and
the §9.1.3 even-offset shell factor, both of which read `no_a`/`no_b`; so
pinning the convention here pins it for those rows too.)

**FFI status — the position axis is now pinned.** The offset reads the
cut edge's endpoint **vertex** normals (the endpoint vertex normal
`v_a.no` / `v_b.no`). The test harness populates those by recomputing
per-vertex normals across the whole mesh *before* the subdivide BMOP, so
the curved target is real rather than the degenerate zero-normal collapse
onto the chord. With divergent endpoint normals a non-zero `smooth`
therefore produces an **observable** displacement, and the
position-bucketing canonical form catches it directly.

The runnable self-test scaffolds in
`bmesh-compat-tests/tests/op_subdivide_edges.rs` pin three things:

- `subdivide_edges_quad_smooth_displaces_midpoint` — the **displaced
  position**. On a 60° fold it cuts the flat-quad edge `{0,1}` (whose two
  endpoints have divergent normals) with `smooth = 1.0`, asserts the
  result is *not* equal to the `smooth = 0` core (the midpoint moved off
  the chord), and asserts the element counts are unchanged (the §9.1.4
  topology-invariance contract — a backend that mis-routed `smooth` into
  the per-face dispatch would fail it). It is paired with
  `subdivide_edges_quad_smooth_zero_keeps_chord_midpoint`, the `smooth = 0`
  contrast that keeps the midpoint on the chord.
- `subdivide_edges_quad_smooth_falloff_linear_vs_smooth` — the
  `smooth_falloff` distinction observable at a single centre cut: LINEAR
  lands the midpoint *on* `co_curved` (`factor = 1.0`) while the
  non-linear SMOOTH curve overshoots ~2× (`factor = 2.0`), so the two
  land in different position buckets (§9.1.3).
- `subdivide_edges_quad_smooth_even_shell_factor` — the `use_smooth_even`
  blocks/contrast on the non-parallel fold edge, where the shell factor is
  `> 1` and so the flag moves the midpoint further than the flag-off run.

Each scaffold's candidate side is a runnable STUB (the BMesh BMOP run a
second time, standing in for the future
`LoopMesh::subdivide_edges(.., smooth = ..)` call) and will become a real
cross-backend position A/B test the moment the loopmesh smooth path
lands — provided the loopmesh side shares BMesh's vertex-normal
convention (above). The two FFI hooks these scaffolds stand on are the
extended `subdivide_edges` shim (which now takes `smooth_falloff` and
`use_smooth_even` alongside `smooth`) and a per-vertex-normals-update
shim invoked before the BMOP.

### 9.2 `fractal` / `along_normal` / `seed`

`fractal` roughens the subdivision: each inserted vert is pushed by a
pseudo-random displacement whose magnitude scales with `fractal`, turning
a smooth subdivide into a terrain-style jitter. `along_normal` biases that
push toward the surface normal, and `seed` makes the whole jitter
reproducible. At `fractal = 0` (the core) there is no displacement and
this section is inert.

Like §9.1's `smooth` and §9.4's `use_sphere`, this is a **placement rule
layered on top of §3** — it changes *only where the inserted verts land*,
never the per-face dispatch. Every topology rule of §3–§7 and the §9.5
lattices is unchanged; a `fractal` subdivide produces the *same fragment
set* as the chord-only core, with the inserted verts displaced. So like
those rows it is observable as a **position-axis** difference, caught by
the position-bucketing canonical form (`MESH_COMPARISON.md`) with no
canonical-form extension needed.

The defining property — and what makes this row A/B-pinnable despite the
randomness — is that the displacement is a **deterministic function of
`seed` and each vert's position**, *not* a running RNG stream consumed one
draw per vert. The `seed` feeds the RNG exactly **once**, to derive a
single fixed 3-vector offset; every per-vert displacement is then a
deterministic noise sample at the vert's (offset) position. So two runs
with the same `seed` produce bit-identical displacements regardless of how
many verts are inserted or the order they are visited. This is the whole
reason a fixed-seed run can be A/B-pinned (§9.2.5).

#### 9.2.1 Seeding: the RNG is consumed exactly three times

When `fractal ≠ 0`, the operator seeds one RNG from the integer `seed`,
draws **three** floats from it, scales each by `200.0`, and stores the
result as a fixed per-operator offset vector `fractal_offset`:

```rust
let mut rng = SeededRng::new_hashed(seed);   // §9.2.2
let fractal_offset = [
    rng.next_float() * 200.0,
    rng.next_float() * 200.0,
    rng.next_float() * 200.0,
];
// rng is dropped here — never touched again.
```

That is the **only** use of the RNG in the entire operator. `fractal_offset`
is a constant for the whole subdivide pass; it shifts the domain at which
the noise function (§9.2.3) is sampled, so different seeds sample a
different region of the same fixed noise field and produce a different —
but, for a given seed, perfectly repeatable — jitter pattern. The
per-vert displacement reads `fractal_offset` but never advances the RNG.

#### 9.2.2 The RNG (reproducing the seed → offset mapping bit-for-bit)

To land `fractal_offset` on the same three floats BMesh computes, an
implementation must reproduce BMesh's RNG exactly. It is a 48-bit linear
congruential generator (the classic `java.util.Random` constants), seeded
through a small hash pre-pass. All arithmetic below is on unsigned 64-bit
integers.

**State and step.** The generator holds a 48-bit state `x`. One step is

```rust
const MULTIPLIER: u64 = 0x5DEECE66D;
const ADDEND: u64     = 0xB;
const MASK_48: u64    = 0x0000_FFFF_FFFF_FFFF;

fn step(x: &mut u64) {
    *x = (MULTIPLIER.wrapping_mul(*x).wrapping_add(ADDEND)) & MASK_48;
}
```

**A 32-bit draw** steps once and takes the top 31 bits of the 48-bit
state (a right shift by 17):

```rust
fn next_u32(x: &mut u64) -> u32 {
    step(x);
    (*x >> 17) as u32
}
```

**A float draw** reinterprets that draw as a signed 32-bit integer and
divides by `2^31`, giving a value in `[0, 1)` (BMesh's "int over
`0x80000000`" convention — the top bit of the 31-bit result is always
zero, so the signed reinterpretation is non-negative here):

```rust
fn next_float(x: &mut u64) -> f32 {
    let i = next_u32(x) as i32;        // top bit clear ⇒ non-negative
    (i as f32) / 2147483648.0_f32      // 0x8000_0000 as f32
}
```

**The plain seed → state map** packs the 32-bit seed into the high bits of
the state with a fixed low constant:

```rust
fn seed_plain(seed: u32) -> u64 {
    const LOW: u64 = 0x330E;
    ((seed as u64) << 16) | LOW
}
```

**The hashed seeding** (the variant the subdivide operator uses, the
`new_hashed` above) is a three-round whitening that mixes the raw seed
through a fixed 256-entry byte table before settling the state. It exists
so that small, similar integer seeds (0, 1, 2, …) still produce
well-separated offsets:

```rust
fn new_hashed(seed: u32) -> u64 {
    // PERM_BASE is the 256-byte base permutation (values 0..=255) that
    // underlies BMesh's noise system (§9.2.2.1). The RNG whitening only
    // ever indexes it at `& 0xFF`, so it touches only these first 256
    // entries; an implementation must use the *same* 256 bytes to match
    // bit-for-bit.
    let mut x = seed_plain(seed.wrapping_add(PERM_BASE[(seed & 0xFF) as usize] as u32));
    let s1 = next_u32(&mut x);
    x = seed_plain(s1.wrapping_add(PERM_BASE[(s1 & 0xFF) as usize] as u32));
    let s2 = next_u32(&mut x);
    x = seed_plain(s2.wrapping_add(PERM_BASE[(s2 & 0xFF) as usize] as u32));
    x   // final 48-bit state; next_float() draws begin here
}
```

`PERM_BASE` is the 256-byte base permutation that underlies BMesh's
Perlin-noise system, given in full in §9.2.2.1. **The RNG whitening here
uses only these first 256 entries** (it always masks the index with
`& 0xFF`), so for reproducing `fractal_offset` alone, shipping the
256-byte base is sufficient. The turbulence noise of §9.2.3 is a
*different* consumer of the same base and needs the **doubled (512-entry)**
form of it — see §9.2.2.1 for how the base is doubled and §9.2.3 for how
the turbulence indexes the doubled array. Either way the table is reference
data — a fixed constant array, the same kind of magic-number table a hash
or CRC ships — not an algorithm: it is reproduced verbatim as a constant
below, not transcribed from any source file's surrounding code. (An
implementation that only needs *statistical* parity, not bit parity, can
substitute any decent hash here — but then it can no longer be A/B-pinned
position-for-position against BMesh; see §9.2.5.)

After `new_hashed` settles the state, the three `next_float()` draws of
§9.2.1 produce `fractal_offset`. No further RNG draws occur.

##### 9.2.2.1 The base permutation table (`PERM_BASE`) and its doubling

`PERM_BASE` is a fixed permutation of the 256 byte values `0..=255` — each
of the values `0` through `255` appears exactly once, in the
implementation-defined scramble order below. It is the single table both
consumers share: the §9.2.2 RNG whitening (indexing the first 256 entries
at `& 0xFF`) and the §9.2.3 improved-Perlin gradient lookup (indexing a
*doubled* 512-entry form). It is pure reference data; reproduce these 256
bytes exactly.

```rust
const PERM_BASE: [u8; 256] = [
    162, 160,  25,  59, 248, 235, 170, 238, 243,  28, 103,  40,  29, 237,   0, 222,
    149,  46, 220,  63,  58, 130,  53,  77, 108, 186,  54, 208, 246,  12, 121,  50,
    209,  89, 244,   8, 139,  99, 137,  47, 184, 180, 151, 131, 242, 143,  24, 199,
     81,  20, 101, 135,  72,  32,  66, 168, 128, 181,  64,  19, 178,  34, 126,  87,
    188, 127, 107, 157, 134,  76, 200, 219, 124, 213,  37,  78,  90,  85, 116,  80,
    205, 179, 122, 187, 195, 203, 182, 226, 228, 236, 253, 152,  11, 150, 211, 158,
     92, 161, 100, 241, 129,  97, 225, 196,  36, 114,  73, 140, 144,  75, 132,  52,
     56, 171, 120, 202,  31,   1, 215, 147,  17, 193,  88, 169,  49, 249,  68, 109,
    191,  51, 156,  95,   9, 148, 163, 133,   6, 198, 154,  30, 123,  70,  21,  48,
     39,  43,  27, 113,  60,  91, 214, 111,  98, 172,  79, 194, 192,  14, 177,  35,
    167, 223,  71, 176, 119, 105,   5, 233, 230, 231, 118, 115,  15, 254, 110, 155,
     86, 239,  18, 165,  55, 252, 174, 217,   3, 142, 221,  16, 185, 206, 201, 141,
    218,  42, 189, 104,  23, 159, 190, 212,  10, 204, 210, 232,  67,  61, 112, 183,
      2, 125, 153, 216,  13,  96, 138,   4,  44,  62, 146, 229, 175,  83,   7, 224,
     41, 166, 197, 227, 245, 247,  74,  65,  38, 106,  22,  94,  82,  45,  33, 173,
    240, 145, 255, 234,  84, 250, 102,  26,  69,  57, 207, 117, 164, 136, 251,  93,
];
```

**The doubled (512-entry) permutation.** The improved-Perlin noise of
§9.2.3 folds two table lookups additively before indexing again, so an
effective index can land anywhere in `0..=511`. To avoid a runtime `& 255`
on every gather, the standard construction is to **mirror the base into a
512-entry array** — the first 256 entries are `PERM_BASE`, and entries
`256..512` repeat it:

```rust
const PERM: [u8; 512] = {
    let mut p = [0u8; 512];
    let mut i = 0;
    while i < 512 {
        p[i] = PERM_BASE[i & 255];   // first 256 = base, next 256 = same base again
        i += 1;
    }
    p
};
```

Equivalently `PERM[i] = PERM_BASE[i & 255]` for every `i in 0..512`. The
§9.2.3 noise indexes **`PERM`** (the doubled array), never `PERM_BASE`
directly: its additive index fold can exceed 255, and the doubling is
exactly what lets `PERM[base_value + small_offset]` read without a wrap.
Shipping only the 256-byte base (sufficient for §9.2.2's `fractal_offset`)
under-runs the table inside the turbulence and diverges. Reproducing
`fractal_offset` needs only the first 256; reproducing the per-vert
displacement needs the doubled 512.

#### 9.2.3 The per-vert displacement

The displacement routine runs **once per vert per cut edge**, and it is
applied to **two distinct populations** (§9.2.3.3 pins which verts and the
shared-endpoint rule):

1. **Each inserted midpoint** of the cut edge (the common case below), and
2. **both pre-existing endpoint verts** `v_a`, `v_b` of the cut edge — the
   original corners are jittered too, not just the new midpoints.

For each such vert `v` — after §9.1/§9.4 placement has already set its
position `co` (the chord midpoint, the smoothed point, or the sphere point;
see §9.2.6 for the ordering) — the displacement is built from a
**turbulence noise** sample evaluated at the vert's offset, scaled
position. Let the cut edge be `{v_a, v_b}` with current positions
`co_a`, `co_b` and vertex normals `no_a`, `no_b`.

> **Deferred write (load-bearing for the shared-endpoint rule, §9.2.3.3).**
> The routine does **not** mutate `v.co` in place. It reads `v.co` (the
> *pre-subdivide* position — for a midpoint, the §3/§9.1/§9.4 placement;
> for an endpoint, its original position) to build the noise sample, and
> writes the displaced result into a **scratch position store** keyed by
> vert. Only after every cut edge has been processed is the scratch store
> copied back into `v.co` for the whole mesh. So throughout phase one the
> noise sample point reads the *unchanged* position, never a position a
> previous edge already displaced — see §9.2.3.3 for why this makes the
> shared-endpoint case an overwrite, not an accumulation.

**1. Magnitude scale.** The displacement scales with the cut edge's
*length*, so the jitter is proportional to local feature size (a short
edge jitters less than a long one):

```rust
let edge_len = length(co_a - co_b);
let fac = fractal * edge_len;
```

**2. Sample point.** Shift the vert's position by the per-operator
`fractal_offset` and scale the whole thing by `10.0` (a fixed frequency
constant — larger means higher-frequency noise):

```rust
let sample = (co + fractal_offset) * 10.0;   // co is the vert's current position
```

Because `fractal_offset` is a per-operator constant (§9.2.1), `sample` is
a pure function of the vert position — so every inserted vert at the same
position gets the same displacement, and the same seed always samples the
same noise field.

**3. Three noise components.** Draw three scalar noise values from a
**turbulence** function at three coordinate permutations of `sample`,
recentre each to `[-0.5, 0.5)`, and scale by `fac`:

```rust
tvec[0] = fac * (turbulence(sample.x, sample.y, sample.z) - 0.5);
tvec[1] = fac * (turbulence(sample.y, sample.x, sample.z) - 0.5);
tvec[2] = fac * (turbulence(sample.y, sample.z, sample.x) - 0.5);
```

The three calls feed the *same* turbulence function the **same three
coordinates in three different orders** — `(x, y, z)`, `(y, x, z)`,
`(y, z, x)` — so the three components are decorrelated samples of one noise
field rather than three independent fields, and the exact argument order is
load-bearing for bit parity. `turbulence` here is a fixed multi-octave
(fractal-sum) Perlin-style noise: 16 octaves (`oct = 0..=15`), the "improved
Perlin" basis, the soft (non-`hard`) absolute-value convention, and unit
noise size. It is given to the bit in §9.2.3.1 (the single-octave improved
Perlin) and §9.2.3.2 (the octave summation). Reproducing BMesh's *exact*
float output requires reproducing both bit-for-bit. The improved-Perlin
gradient permutation is the **doubled (512-entry)** form of the same base
table the RNG whitening uses (`PERM`, §9.2.2.1) — and an implementation
indexes the doubled array, never the 256-byte base directly, because the
noise's additive index fold can exceed 255 (§9.2.3.1). This is the heaviest
part of a bit-exact port, and an implementation that wants only statistical
parity may substitute any smooth gradient noise with the same 0-mean,
comparable-variance profile (and forgoes position-pinning, §9.2.5).

##### 9.2.3.1 The single-octave improved-Perlin noise

The basis is Ken Perlin's *improved* noise (the 2002 revision): a 3-D
gradient noise on the integer lattice, with the quintic fade curve and the
12-direction gradient set. It is a published algorithm; the description
below is in this guide's own notation. Two scalar variants matter:

- **Signed** `perlin_signed(x, y, z)` — the raw improved noise. Its output
  is bounded in roughly `[-1, 1]` (the exact theoretical bound is
  `±sqrt(3)/2 ≈ ±0.866` for this gradient set, never quite reached).
- **Unsigned** `perlin_unsigned(x, y, z) = 0.5 + 0.5 · perlin_signed(x, y, z)`
  — the signed noise remapped into roughly `[0, 1]` (centred on `0.5`).
  **The turbulence of §9.2.3.2 sums the *unsigned* variant.** This is why
  §9.2.3 step 3 subtracts `0.5`: the turbulence output is centred near
  `0.5`, and the `- 0.5` recentres each component onto `0` so the
  displacement is symmetric about the unjittered position.

The signed noise:

```rust
fn perlin_signed(mut x: f32, mut y: f32, mut z: f32) -> f32 {
    // 1. Unit cube containing the point, and the in-cube fractional coords.
    let fx = x.floor();
    let fy = y.floor();
    let fz = z.floor();
    let x_cell = (fx as i32) & 255;   // wrap the lattice cell into 0..=255
    let y_cell = (fy as i32) & 255;
    let z_cell = (fz as i32) & 255;
    x -= fx;                          // fractional position within the cell
    y -= fy;
    z -= fz;

    // 2. Quintic fade (ease) curve applied to each fractional coordinate.
    let u = fade(x);
    let v = fade(y);
    let w = fade(z);

    // 3. Hash the 8 cube-corner coordinates by the additive-fold chain.
    //    PERM is the DOUBLED 512-entry table (§9.2.2.1); every index here
    //    is read from PERM, and the additive folds below can push an index
    //    above 255, which is exactly why the doubled array is required.
    let a  = (PERM[x_cell as usize] as i32) + y_cell;
    let aa = (PERM[a as usize] as i32) + z_cell;
    let ab = (PERM[(a + 1) as usize] as i32) + z_cell;
    let b  = (PERM[(x_cell + 1) as usize] as i32) + y_cell;
    let ba = (PERM[b as usize] as i32) + z_cell;
    let bb = (PERM[(b + 1) as usize] as i32) + z_cell;

    // 4. Trilinear blend of the 8 corner gradient dot-products.
    lerp(w,
        lerp(v,
            lerp(u, grad(PERM[aa as usize],       x,       y,       z),
                    grad(PERM[ba as usize],       x - 1.0, y,       z)),
            lerp(u, grad(PERM[ab as usize],       x,       y - 1.0, z),
                    grad(PERM[bb as usize],       x - 1.0, y - 1.0, z))),
        lerp(v,
            lerp(u, grad(PERM[(aa + 1) as usize], x,       y,       z - 1.0),
                    grad(PERM[(ba + 1) as usize], x - 1.0, y,       z - 1.0)),
            lerp(u, grad(PERM[(ab + 1) as usize], x,       y - 1.0, z - 1.0),
                    grad(PERM[(bb + 1) as usize], x - 1.0, y - 1.0, z - 1.0))))
}

fn perlin_unsigned(x: f32, y: f32, z: f32) -> f32 {
    0.5 + 0.5 * perlin_signed(x, y, z)
}
```

with the three primitives:

```rust
// Linear interpolation, t-first form: a at t=0, b at t=1.
fn lerp(t: f32, a: f32, b: f32) -> f32 { a + t * (b - a) }

// Quintic ease curve 6t^5 - 15t^4 + 10t^3 (improved-Perlin fade), written
// in the standard nested (Horner) form.
fn fade(t: f32) -> f32 { t * t * t * (t * (t * 6.0 - 15.0) + 10.0) }
```

The **gradient function** maps the low 4 bits of a hashed corner value to
one of 12 gradient directions (the edge-midpoints of a cube) and returns
the dot product of that gradient with the corner offset `(x, y, z)`. The
12 directions are encoded implicitly by which two of the three offset
components are summed and with which signs — there is no separate gradient
vector table:

```rust
fn grad(hash_value: u8, x: f32, y: f32, z: f32) -> f32 {
    let h = (hash_value & 15) as u32;          // low 4 bits -> 16 cases (12 distinct dirs)
    // First addend `u`: x for the low half of the cases, else y.
    let u = if h < 8 { x } else { y };
    // Second addend `v`: y for h < 4; x for the two cases h == 12 or h == 14;
    // else z. (This split is what folds 16 codes onto 12 directions: h=12,14
    // reuse the x-branch directions and h=13,15 reuse the z-branch ones.)
    let v = if h < 4 { y } else if h == 12 || h == 14 { x } else { z };
    // Sign each addend by the low two bits of h, then sum.
    (if h & 1 == 0 { u } else { -u }) + (if h & 2 == 0 { v } else { -v })
}
```

Three details are load-bearing for bit parity:

- **The fade curve is exactly `6t⁵ − 15t⁴ + 10t³`** (the improved-Perlin
  quintic), evaluated in the nested form shown — *not* the older cubic
  smoothstep `3t² − 2t³`. The two differ at every interior `t`, so a cubic
  fade diverges from BMesh immediately.
- **`lerp` takes `t` first** (`a + t·(b − a)`), and the nesting order is
  the standard improved-Perlin trilinear: interpolate the four `u`-pairs by
  `u`, those two results by `v`, and the two `v`-results by `w`. Reordering
  the nesting changes the float rounding.
- **Every table read is from the doubled `PERM`.** `x_cell + 1`, `a + 1`,
  `b + 1`, and the `+ 1` corners can reach index 256+, and the additive
  folds (`PERM[x] + y_cell`, then `PERM[that] + z_cell`) push intermediate
  indices toward 511. The doubling (§9.2.2.1) is precisely what makes those
  reads valid without an explicit wrap.

**Output range.** `perlin_signed` is centred on `0` and bounded by
`±0.866`; `perlin_unsigned` is therefore centred on `0.5` and bounded in
roughly `[0.067, 0.933]` — it never reaches the full `[0, 1]`. This matters
for §9.2.3.2: the turbulence is a convex average of `perlin_unsigned`
samples, so it inherits the same `≈0.5`-centred, sub-unit range, and the
`- 0.5` recenter of §9.2.3 step 3 yields a value bounded by roughly
`±0.43`, not the full `±0.5`.

##### 9.2.3.2 The 16-octave turbulence summation

The turbulence stacks 16 octaves (`oct = 0..=15`) of `perlin_unsigned`, each
at double the frequency and half the amplitude of the previous, then
normalises the sum back toward `[0, 1]`:

```rust
// noise_size, hard, basis are fixed by the call site (§9.2.3): the
// subdivide operator always passes noise_size = 1.0, hard = false, and the
// improved-Perlin basis (perlin_unsigned). They are shown for completeness.
fn turbulence(mut x: f32, mut y: f32, mut z: f32) -> f32 {
    const OCT: i32 = 15;                 // highest octave index; loop runs oct = 0..=OCT (16 octaves)

    // noise_size = 1.0  =>  inverse is 1.0, so the inputs are unscaled.
    // (For noise_size != 0, the inputs would be divided by noise_size first;
    // with 1.0 this is the identity and can be elided.)

    let mut sum = 0.0f32;
    let mut amp = 1.0f32;                 // amplitude: starts at 1, halves each octave
    let mut freq_scale = 1.0f32;          // frequency: starts at 1, doubles each octave
    for _ in 0..=OCT {                    // i = 0 ..= 15  (16 iterations)
        // soft path (hard = false): take the unsigned noise directly.
        // The hard path would instead use |2t - 1|; the subdivide operator
        // never selects it, so it is NOT applied here.
        let t = perlin_unsigned(freq_scale * x, freq_scale * y, freq_scale * z);
        sum += t * amp;
        amp *= 0.5;
        freq_scale *= 2.0;
    }

    // Normalise: divide by the sum of the amplitudes used. With OCT = 15
    // (16 octaves) that sum is 2^(OCT+1) - 1 = 65535, and the normaliser
    // 2^OCT / (2^(OCT+1) - 1) = 32768 / 65535.
    sum *= (1i32 << OCT) as f32 / ((1i32 << (OCT + 1)) - 1) as f32;
    sum
}
```

The exact conventions, each load-bearing:

- **Octave loop bound is inclusive: `0 ..= 15`, i.e. 16 octaves.** A
  half-open `0 .. 15` (15 octaves) drops the highest-frequency,
  smallest-amplitude term and diverges. The amplitude sequence is therefore
  `1, ½, ¼, …, 2⁻¹⁵` and the frequency-scale sequence is `1, 2, 4, …, 2¹⁵`.
- **Soft `fabs` convention = no `fabs` at all.** "Soft" (the `hard = false`
  path the subdivide operator always selects) means each octave contributes
  `perlin_unsigned(...)` *unmodified*. The `hard = true` path — which folds
  each octave through `|2t − 1|` to make sharp ridges — is **never** used
  here; an implementation must take the plain unsigned sample. This is the
  one place "soft fabs convention" is easy to misread as "apply a softened
  abs"; it means the opposite (skip the abs).
- **Normalisation is `sum · 2^OCT / (2^(OCT+1) − 1)`**, evaluated with the
  integer shifts shown: `(1 << 15) / ((1 << 16) − 1) = 32768 / 65535 ≈
  0.50000763`. The denominator `2^(OCT+1) − 1 = Σ amp = 1 + ½ + … + 2⁻¹⁵`
  is the total amplitude, so the factor renormalises the weighted sum back
  to the `perlin_unsigned` range (roughly `[0, 1]`, centred near `0.5`).
  Because each octave's `perlin_unsigned` is itself centred on `0.5`, the
  normalised turbulence is also centred near `0.5` — which is exactly the
  `0.5` that §9.2.3 step 3 subtracts. The output never spans the full
  `[0, 1]`: it inherits the `perlin_unsigned` sub-unit bound, so each
  recentred component `turbulence(...) − 0.5` lands in roughly `±0.43`.

With §9.2.2.1's table, §9.2.3.1's single-octave noise, and this octave
summation, the three `tvec` components of §9.2.3 step 3 are pure
deterministic float arithmetic — no remaining unspecified pieces — and a
backend that reproduces them lands every inserted vert in the same `1e-5`
position bucket as BMesh (the bit-exact tier of §9.2.5).

**4. Displacement basis.** The three components are applied along a frame
derived from the **average of the two endpoint vertex normals**. The frame
is built by a fixed closed-form construction (§9.2.3.4), *not* by a
least-aligned-axis cross-product:

```rust
let normal = 0.5 * (no_a + no_b);            // NOT renormalised — see note
let (base1, base2) = tangent_frame(normal);  // §9.2.3.4 — see length caveat

co += normal * tvec[0];
co += base1  * tvec[1] * (1.0 - along_normal);
co += base2  * tvec[2] * (1.0 - along_normal);
```

Three parity-critical subtleties in the basis:

- **`normal` is the plain average of the two endpoint normals and is
  *not* renormalised.** Its length therefore feeds into the
  along-normal component's magnitude (`normal * tvec[0]`): where the two
  endpoint normals diverge, the average is shorter, so the normal-direction
  jitter shrinks; where they agree, `|normal| = 1`. A backend that
  renormalises `normal` before building the frame will diverge on the
  normal-direction component on any non-flat edge. On a flat edge
  (`no_a == no_b`, both unit) `normal` is already unit and the subtlety
  vanishes.
- **The frame is not two unit vectors.** `base1` *is* a unit vector, but
  `base2` has length `|normal|` (see §9.2.3.4 for the derivation), so on a
  non-flat edge where `|normal| < 1` the third (`base2`) tangential
  component is attenuated by `|normal|` exactly as the normal component is.
  Only `base1`'s length is independent of `|normal|`. A backend that
  unit-normalises `base2` (e.g. by building a Gram–Schmidt orthonormal
  frame) will diverge on the `base2 · tvec[2]` term on any non-flat edge.
  On a flat edge (`|normal| = 1`) all three vectors are unit and the
  subtlety vanishes — which is why the flat-`Fixture::quad` scaffolds do
  not exercise this caveat, but a folded fixture would.
- **The two tangential components carry the `(1 - along_normal)` factor;
  the normal component does not.** This is what `along_normal` controls
  (§9.2.4). At `along_normal = 1` both tangential terms vanish regardless
  of `base1` / `base2`, so the `along_normal = 1` arm is **immune** to the
  basis construction — only the normal-direction term survives, and the
  endpoint-displacement rule of §9.2.3.3 is what that arm pins.

##### 9.2.3.3 Which verts get displaced (endpoints as well as midpoints)

The displacement of §9.2.3 is applied to **every vert of every cut edge**,
which is *two* populations, not one:

1. **Each inserted midpoint** of the cut edge — the obvious case, displaced
   as it is created (the noise sample reads the midpoint's freshly-placed
   §3/§9.1/§9.4 position).
2. **Both pre-existing endpoint verts** `v_a`, `v_b` of the cut edge — the
   original corners the cut edge connects. After all of the edge's midpoints
   are placed, the routine is invoked **once more on `v_a` and once more on
   `v_b`**, jittering them too. An implementation that displaces only the
   inserted midpoints (and leaves the original corners on their input
   positions) diverges from BMesh on **every** displaced run, because the
   shared corners move on the BMesh side.

This is the leading parity detail for the `fractal` row: it is independent
of `along_normal` and of the tangent basis, so even an `along_normal = 1`
(normal-only) run — whose midpoint position can be made bit-exact on its
own — still diverges if the endpoints are not displaced, because the corner
verts pick up a normal-direction jitter the midpoint-only port omits.

**The sampling convention for an endpoint.** When the routine runs on an
endpoint `v` (either `v_a` or `v_b`), it samples exactly as for a midpoint,
with these bindings:

- **Vert position the noise reads (`co`):** the endpoint's *own* position
  (`v.co`). The §9.2.3 step-2 sample point is `(v.co + fractal_offset) ·
  10.0` — the endpoint's original coordinates, **not** the midpoint's. So
  the two endpoints of a cut edge sample the noise field at two different
  points (their own positions), generally yielding different `tvec`s, and an
  endpoint's jitter is generally different from any of the edge's midpoints'.
- **Magnitude scale (`fac`):** the **same** cut-edge length and `fractal`
  the midpoints used — `fac = fractal · length(co_a − co_b)`, with `co_a`,
  `co_b` the cut edge's two endpoint positions. An endpoint does **not** use
  its own incident-edge lengths; it uses the length of the cut edge being
  processed.
- **Frame (`normal`, `base1`, `base2`):** the **same** average-normal frame
  the midpoints used for this cut edge — `normal = 0.5 · (no_a + no_b)`,
  then `tangent_frame(normal)` per §9.2.3.4. The endpoint does **not** use its
  own vertex normal as the frame; it uses the cut edge's averaged-endpoint
  normal, identical to the midpoint frame for that edge.
- **`perc` / interpolation factor:** an endpoint is conceptually sampled at
  the edge parameter it sits at — `v_a` at factor `0`, `v_b` at factor
  `1.0` — but in the `fractal`-only configuration this factor is **inert**:
  the §9.2.3 displacement does not read it at all (only the §9.1 smooth
  branch does, via `perc`). So for a fractal-only run the `0` / `1.0`
  endpoint factor changes nothing; it matters only when `smooth ≠ 0` is also
  active (§9.2.6), where the endpoint's smoothed position would be its own
  input position anyway (`perc = 0`/`1.0` ⇒ no off-chord smoothing of the
  corner).

**The shared-endpoint rule — overwrite, not accumulate.** A corner vert is
typically an endpoint of *several* cut edges at once (e.g. every edge of a
fully-cut quad shares its four corners with two cut edges each). The
displacement is **not summed** across those edges. Because the routine
writes to the deferred scratch store (the note in §9.2.3) and always reads
the corner's *unchanged* input `v.co` for the noise sample, each cut edge
that touches the corner **recomputes the corner's displaced position from
scratch and overwrites the scratch slot**. The result is therefore the
displacement contributed by the **last cut edge in the input edge list that
is incident to that corner** — a single application, not a running sum.

Two consequences an implementor must reproduce for bit parity:

- The corner's noise `tvec` is **the same regardless of which edge wrote
  it**, because the sample point `(v.co + fractal_offset)·10` depends only
  on the corner's own unchanged position, which every incident edge sees
  identically. What *does* vary per edge is the magnitude/frame: `fac` (the
  edge length) and the `normal`/`base1`/`base2` frame (the edge's averaged
  endpoint normal). So the surviving displacement is `tvec`-from-the-corner
  scaled by the **last incident edge's** length and projected onto the
  **last incident edge's** frame.
- Consequently the **order of the input edge list is observable** at shared
  corners whenever the incident cut edges differ in length or in averaged
  normal. Two backends that present the cut edges in the same order land the
  corner identically; a backend that reorders the edge set may land a shared
  corner on a different (but equally valid) last-writer displacement. On a
  flat, equal-length fixture (e.g. the axis-aligned unit `Fixture::quad`)
  every incident edge has the same length and the same `+z` averaged normal,
  so the last-writer ambiguity collapses and the corner is order-independent
  — which is why the flat-quad scaffolds are stable regardless of edge
  order. The order-sensitivity only surfaces on a fixture whose shared
  corner joins cut edges of differing length or differing averaged normal.

##### 9.2.3.4 The exact tangent basis (`tangent_frame`)

The frame `(base1, base2)` of §9.2.3 step 4 is a fixed closed-form function
of `normal` alone. It is **not** the "pick the least-aligned axis and take
two right-handed cross products" recipe; getting it bit-exact is what makes
the two `along_normal < 1` tangential components match cross-backend.

The geometric construction has a closed form. Let `normal = (nx, ny, nz)`
(the un-normalised averaged endpoint normal) and let
`f = nx² + ny²` — the squared length of `normal`'s projection onto the
**xy-plane** (only the x and y components, *not* the full 3-D length). When
that projection is non-degenerate, the two tangents are:

- **`base1 = (ny·d, −nx·d, 0)`**, with `d = 1 / √f`. This is the unit
  in-plane perpendicular to the xy-projection (`z = 0`), the seed of the
  frame.
- **`base2 = (nx·nz·d, ny·nz·d, −√f)`**. This is `normal × base1` written
  out and simplified; its length equals `|normal|`, **not** `1`.

Equivalently, naming each geometric step:

```rust
fn tangent_frame(normal: [f32; 3]) -> ([f32; 3], [f32; 3]) {
    let (nx, ny, nz) = (normal[0], normal[1], normal[2]);
    let xy_proj_sq = nx * nx + ny * ny;     // squared length of the xy-projection

    if xy_proj_sq > f32::EPSILON {
        let inv_xy_len = 1.0 / xy_proj_sq.sqrt();

        // First tangent: the unit in-plane perpendicular to the projection.
        let in_plane_perp = [ny * inv_xy_len, -nx * inv_xy_len, 0.0];

        // Second tangent: the substituted closed form of `normal × base1`.
        // Length is |normal| (not unit) — see the caveat below.
        let lifted_perp = [
            nx * nz * inv_xy_len,
            ny * nz * inv_xy_len,
            -xy_proj_sq.sqrt(),
        ];

        (in_plane_perp, lifted_perp)
    } else {
        // Projection vanishes: normal points (nearly) along ±z. Fall back to
        // an axis-aligned pair, with base1's x-sign taken from nz.
        let base1 = [if nz < 0.0 { -1.0 } else { 1.0 }, 0.0, 0.0];
        let base2 = [0.0, 1.0, 0.0];
        (base1, base2)
    }
}
```

Pin every detail of this, in order:

- **`xy_proj_sq` is the *xy-plane* squared length `nx² + ny²`**, never the
  full `nx² + ny² + nz²`. The whole construction is a "rotate the in-plane
  perpendicular up out of the xy-plane" trick anchored on the xy-projection;
  using the 3-D length breaks both basis vectors.
- **`d = 1 / √f`** — the reciprocal length of the xy-projection, used to
  unit-normalise `base1` (and only `base1`).
- **`base1 = (ny·d, −nx·d, 0)`** — the in-plane perpendicular to the
  xy-projection, with `z = 0`, scaled to unit length. Its sign/handedness
  is exactly this `(+ny, −nx)` ordering; the swapped/negated alternative
  `(−ny, +nx)` is the opposite-handed frame and diverges.
- **`base2 = (nx·nz·d, ny·nz·d, −√f)`** — the closed form of the cross
  product `normal × base1`. Its length is `|normal|`, **not** `1` —
  `base2` is unit *only* when `|normal| = 1` (a flat edge). This is the
  §9.2.3-step-4 caveat: do not re-normalise `base2`.
- **The degenerate branch** fires when the xy-projection all but vanishes
  (`f ≤ f32::EPSILON`), i.e. `normal` points essentially along ±z. There
  `base1 = (±1, 0, 0)` with the sign taken from `nz` (`−1` if `nz < 0`, else
  `+1`), and `base2 = (0, 1, 0)`. A flat, z-facing fixture like the
  axis-aligned `Fixture::quad` whose averaged normal is exactly `+z` lands
  in this branch (`f = 0`): there `base1 = (1, 0, 0)`, `base2 = (0, 1, 0)`,
  and `tvec[1]` slides the vert in `+x`, `tvec[2]` in `+y`. A backend that
  takes a generic "least-aligned axis" cross product on a `+z` normal would
  generally pick `+x` as the seed axis and produce a *different* in-plane
  pair, diverging on the `along_normal < 1` tangential components even on the
  flat quad.

Because the construction is a deterministic function of `normal` alone, two
backends that compute the same averaged `normal` (§9.2.3 step 4 reads the
same un-renormalised average) produce the identical frame. On the flat quad both
the `along_normal = 0` free-jitter and the `along_normal = 0.5` blend arms
depend on this frame; only the `along_normal = 1` arm is frame-independent
(§9.2.4).

#### 9.2.4 `along_normal`: biasing the jitter onto the normal

`along_normal ∈ [0, 1]` scales **only the two tangential components**
(`base1`, `base2`) by `(1 - along_normal)`, while the normal-direction
component (`normal * tvec[0]`) is untouched:

- `along_normal = 0` (default): all three components apply at full weight —
  the jitter is a free 3-D displacement (terrain-like roughening in every
  direction).
- `along_normal = 1`: the two tangential components are zeroed — the vert
  moves **only along the averaged normal** (`normal * tvec[0]`). This
  produces displacement-mapping-style roughening that pushes the surface in
  and out without sliding verts sideways, preserving the in-surface layout.
- `along_normal = 0.5`: tangential components at half weight; a blend.

`along_normal` does *not* renormalise or redistribute the removed
tangential magnitude into the normal direction — it simply attenuates the
tangential push. So increasing `along_normal` reduces the total
displacement magnitude (unless `tvec[1] == tvec[2] == 0`). It has no effect
when `fractal = 0` (no displacement at all).

#### 9.2.5 A/B-pinning notes

The displacement is, for a fixed `seed`, a **deterministic** function of
each displaced vert's position, the cut-edge length, the endpoint normals,
and the three knobs — the RNG is consumed once up front (§9.2.1), never per
vert. So a fixed-`seed` `fractal` subdivide is **reproducible**: two runs
of the *same* backend with the same `seed`, `fractal`, and `along_normal`
land every displaced vert in the same position bucket. Recall (§9.2.3.3)
that the displaced verts are **both** the inserted midpoints **and** the
cut edge's two original endpoints — a bit-exact port must displace the
corners too, or the canonical form diverges on the corner positions even
when every midpoint matches. This reproducibility is what licenses a
fixed-`seed` cross-backend *position* comparison: with the same `seed`,
`fractal`, and `along_normal`, a bit-exact loopmesh port and BMesh must
land every displaced vert in the same position bucket, so the
loopmesh-vs-BMesh assertion is meaningful even though the displacement is
"random".

Cross-backend parity has two tiers:

- **Bit-exact position parity** requires reproducing *both* the §9.2.2 RNG
  (including the 256-byte base permutation of §9.2.2.1, indexed only at
  `& 0xFF` for the whitening, and the three whitening rounds) *and* the
  §9.2.3 turbulence noise basis (16-octave improved-Perlin — the
  single-octave noise of §9.2.3.1 plus the octave summation of §9.2.3.2 —
  whose gradient permutation needs the *doubled* 512-entry form of that
  same base, §9.2.2.1) to the float, **and** reproducing the two placement
  details §9.2.3.3 / §9.2.3.4 pin: displacing the cut edge's two original
  endpoints (not just the inserted midpoints) under the overwrite/last-writer
  rule, and building the tangent frame by the exact closed-form
  `tangent_frame` of §9.2.3.4 (xy-projection seed, `base1` unit / `base2`
  length `|normal|`). This is achievable — it is pure integer/float
  arithmetic with no platform dependence beyond IEEE-754 — but it is the
  heaviest port in the operator. It also requires the **vertex normals to be
  initialised** on both backends before the run: with un-initialised (zero)
  normals the averaged `normal` is zero, the normal-direction component
  `tvec[0]` vanishes, and the two sides agree only by *both* dropping that
  term — a false match that breaks the moment one side initialises normals.
  Only with bit-exact parity (and matched normal initialisation) can a
  loopmesh-vs-BMesh A/B test compare positions directly (the
  position-bucketing canonical form at the `1e-5` quantum).
- **Statistical parity** (substituting any decent hash + gradient noise)
  cannot be position-pinned against BMesh; such a backend would be A/B
  tested by comparing *invariants* (topology unchanged per §9.2 above, the
  displaced run differs from the `fractal = 0` core, `along_normal = 1`
  constrains the displacement to the normal direction) rather than exact
  positions.

Four A/B tests in
`bmesh-compat-tests/tests/op_subdivide_edges.rs` exercise the operator on the
flat `Fixture::quad` (the jitter is observable on flat geometry — the noise
displaces midpoints regardless of normals; only the normal-direction
*magnitude* depends on the normals). The flat axis-aligned quad is a
deliberate simplification of two §9.2.3 subtleties: its `+z` averaged
normal lands in the degenerate `tangent_frame` branch (§9.2.3.4), so the
tangent frame is exactly `base1 = (1,0,0)`, `base2 = (0,1,0)`; and its four
corners join only equal-length, equal-normal cut edges, so the
shared-endpoint last-writer rule (§9.2.3.3) collapses to an
order-independent single application. A folded or unequal-length fixture
would exercise both subtleties.

The loopmesh `fractal` path has now landed, so the four tests are real
LoopMesh-vs-BMesh A/B tests rather than self-test scaffolds. One passes
cross-backend; the other three are kept as **runnable `#[ignore]`d A/B
tests** that exercise the live endpoint-displacement divergence
(§9.2.3.3) on demand (`cargo test -- --ignored`):

- `subdivide_edges_quad_fractal_zero_keeps_chord_midpoint` — the
  `fractal = 0` contrast, **passing cross-backend**: with no displacement the
  loopmesh and BMesh canonical forms match bucket-for-bucket.
- `subdivide_edges_quad_fractal_displaces_midpoint` — the **displaced
  position** (`#[ignore]`d). Cuts an edge with `fractal = 1.0`, `seed = 1`;
  asserts the result is *not* equal to the `fractal = 0` core (the midpoint
  moved off the chord) and that element counts are unchanged (the §9.2
  topology-invariance contract). It diverges cross-backend because loopmesh
  does not yet displace the cut edge's two **endpoints** (§9.2.3.3) — the
  inserted-midpoint position is bit-exact, but the corner verts differ.
- `subdivide_edges_quad_fractal_seed_determinism` — the **reproducibility**
  pin (§9.2.1, `#[ignore]`d): structured as a bit-exact cross-backend
  position comparison at a fixed seed. It is subject to the same
  endpoint-displacement divergence; loopmesh's own same-seed reproducibility
  is independently pinned by in-crate `--lib` tests and is not in question.
- `subdivide_edges_quad_fractal_along_normal_constrains_displacement` —
  the `along_normal` axis (§9.2.4, `#[ignore]`d): a run with
  `along_normal = 1.0` (normal only) differs from a run with
  `along_normal = 0.0` (free 3-D). This arm is **frame-independent**
  (§9.2.3.4) — at `along_normal = 1` the tangential terms vanish — so its
  cross-backend divergence is driven *purely* by the §9.2.3.3 endpoint
  displacement (the corners' normal-direction jitter), not by the tangent
  basis; it is the cleanest isolation of the endpoint-displacement gap.

These three `#[ignore]`d tests run un-ignored and green the moment the
loopmesh side adds the §9.2.3.3 endpoint displacement under the last-writer
overwrite rule. The FFI hooks they stand on are the `fractal`,
`along_normal`, and `seed` parameters already threaded through the
`subdivide_edges` shim, with `bms_mesh_vert_normals_update` run before the
BMOP so both backends see real `+z` normals.

#### 9.2.6 Ordering with `smooth` and `use_sphere`

`fractal` is the **last** placement step. The operator first computes the
vert's base position by one of the three mutually-exclusive branches of
§9.4.3 — `use_sphere` (radial snap), else `smooth ≠ 0` (the §9.1 curved
offset), else the plain §3 chord position — and *then*, if `fractal ≠ 0`,
adds the §9.2.3 displacement on top of whatever that branch produced. So:

- `fractal` alone roughens the chord midpoints (the common case).
- `smooth` + `fractal` roughens the smoothed (off-chord) points.
- `use_sphere` + `fractal` roughens the projected sphere points — a
  *roughened dome*. `use_sphere` and `fractal` are **not** mutually
  exclusive (only `use_sphere` and the §9.1 `smooth` offset are, §9.4.3);
  the radial snap runs first, the noise displaces off the sphere after.

Because the displacement reads the vert's *current* position as the noise
sample point (§9.2.3 step 2), the jitter pattern shifts when `smooth` or
`use_sphere` move the base position — the same seed produces a different
absolute displacement under different base placements, though it stays
deterministic for a fixed configuration.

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
  either way, so the divergence only appears for multi-cut — now
  specified in §9.5.3 (the flag selects the regular `(N+1) × (N+1)` grid
  fill over a degenerate fan fill once `N ≥ 2`).

### 9.4 `use_sphere`

`use_sphere` re-purposes the operator into the **dome / to-sphere** builder
that the spherical primitive constructors lean on: rather than leave each
newly-cut vert on its chord, it **projects that vert radially onto a
sphere** centred at the mesh origin. Feed it a coarse polygonal cage whose
corners already sit on (or near) that sphere, subdivide every edge, and the
inserted verts bulge outward to the sphere surface — turning a coarse cage
into a finer dome. It is the placement rule behind "subdivide a cube into a
sphere" and the recursive UV-/ico-sphere refinements.

Like §9.1's `smooth`, this is a **placement rule layered on top of §3** —
it changes *only where the inserted verts land*, never the per-face
dispatch. Every topology rule of §3–§7 (which edges are cut, which faces
re-split, fragment counts, the §9.5 multi-cut lattices) is unchanged; a
`use_sphere` subdivide produces the *same fragment set* as the chord-only
core, with the inserted verts moved onto the sphere.

#### 9.4.1 The projection

The sphere is **centred at the mesh origin `(0, 0, 0)`** — there is no
separate centre input; the operator does not compute a bounding-box or
centroid centre. Its **radius is the `smooth` parameter value**. `smooth`
is overloaded here: in the §9.1 path it is the off-chord offset gain, but
under `use_sphere` the §9.1 path is *not run* (see §9.4.3) and `smooth`
instead supplies the target radius.

For each inserted vert at chord position `co_chord` (the §3 midpoint, or a
§9.5 interior lattice node — whatever placement phase one/two already gave
it), the projected position is

```rust
let radius = smooth;                 // the `smooth` parameter, reused as radius
let co_sphere = normalize(co_chord) * radius;
```

i.e. keep the vert's **direction from the origin** and reset its **distance
from the origin** to `radius`. The direction is read from the vert's
*current* (chord) position, so a vert that already lies on the ray from the
origin through its final sphere point lands exactly right; one that sits
inside the sphere is pushed out along its own radial, and one outside is
pulled in. This is a pure radial snap — no normal, no tangent, no arc.

A degeneracy: a vert whose chord position is **at the origin** has no
defined radial direction (`normalize` of the zero vector). The projection
of such a vert is undefined / unstable, so A/B fixtures must avoid placing a
cut vert exactly at the origin (keep the origin off every cut edge's chord
and off every interior lattice node). Cages whose corners straddle the
origin symmetrically (a cube centred on the origin) are fine in practice
because no *edge midpoint* of such a cage lands on the centre.

#### 9.4.2 Which verts move (and the radius=`smooth` overload)

Only the verts the operator **creates** are projected — the same set §9.1's
offset touches:

- every **edge midpoint** inserted by §3 / §3.3 (single- and multi-cut), and
- every **interior lattice / inner vert** introduced by a §5.4 / §9.5 fill.

**Pre-existing corners are never moved.** So a cage whose corners are
already on the sphere of radius `smooth` keeps those corners put and only
the inserted verts snap outward — exactly the "refine the cage, keep the
hull" behaviour the primitive constructors want. If the cage corners are
*not* on that sphere, they stay off it (only the new verts are on it),
which is why the constructors build the initial cage on the sphere first.

The `smooth`-as-radius overload has a sharp consequence: `use_sphere` with
`smooth = 0` collapses **every inserted vert onto the origin** (radius
zero), which is almost never wanted. The meaningful invocation always
passes a non-zero `smooth` equal to the intended sphere radius (`1.0` for a
unit sphere). This contrasts the §9.1 path, where `smooth = 0` is the
no-op core — under `use_sphere` there is no "off" value of `smooth` that
recovers the chord; turning the *feature* off is done by clearing the
`use_sphere` flag, not by zeroing `smooth`.

#### 9.4.3 Interaction with `smooth` / `smooth_falloff` / `use_smooth_even`

`use_sphere` and the §9.1 curved-offset path are **mutually exclusive**, and
`use_sphere` wins: when the flag is set, the inserted vert is projected onto
the sphere and the entire §9.1 machinery (the dual-blend arc of §9.1.2, the
falloff assembly of §9.1.3, the even-offset shell factor) is **skipped**.
So `smooth_falloff` and `use_smooth_even` have **no effect** under
`use_sphere` — they only shape the §9.1 offset, which is not computed. The
only role `smooth` plays under `use_sphere` is as the radius (§9.4.1).

Concretely, the placement decision per inserted vert is a three-way branch
taken in this order:

1. **`use_sphere`** → radial snap onto the origin-centred sphere of radius
   `smooth` (this section). The §9.1 offset is not applied.
2. else **`smooth ≠ 0`** → the §9.1 curved off-chord offset.
3. else → the plain §3 chord position (the core).

The `fractal` displacement (§9.2), if enabled, is applied **after**
whichever of the three placements above ran — including after the sphere
projection — so `use_sphere` + `fractal` produces a roughened sphere (the
radial snap first, then the noise displacement on top). `use_sphere` and
`fractal` are therefore *not* mutually exclusive; only `use_sphere` and the
§9.1 `smooth` offset are.

#### 9.4.4 Single-cut vs multi-cut

The projection is per-inserted-vert and shape-agnostic, so it composes with
`cuts` exactly as the chord placement does:

- **Single cut (`cuts = 1`).** The one midpoint per cut edge is snapped to
  the sphere; the §5 / §6 re-split then connects it as usual. A fully-cut
  quad's §5.4 inner vert is also snapped (its chord position is the quad
  centroid, which it is projected outward from).
- **Multi-cut (`cuts = N`).** Each of the `N` rim midpoints per edge
  (§3.3) is snapped, and each §9.5 interior lattice node (the `N²`
  bilinear quad-grid verts, the `(N−1)N/2` barycentric tri-lattice verts)
  is snapped from its lattice chord position. The result is a denser dome:
  cutting every edge of a cube cage at `cuts = N` with `use_sphere` and
  `smooth = 1` gives an `(N+1)×(N+1)`-per-face spherical grid. The crack-
  free shared-edge contract (§2 / §9.5.4) is preserved — a shared edge's
  midpoints are created once and each is snapped once, so both incident
  faces' domes meet exactly on the sphere.

Because the inserted verts move onto the sphere while the original corners
do not, the canonical comparison (§8) sees a `use_sphere` run as the
*same topology* as the chord-only run with the inserted verts in *different
position buckets* — exactly the position-axis signature §9.1 has, and
caught the same way by the position-bucketing canonical form (no canonical-
form extension needed; contrast the §7.2 UV row).

#### 9.4.5 A/B-pinning notes

The projection is a deterministic function of each inserted vert's chord
position and the scalar radius — no RNG, no normals (contrast §9.1, whose
bulge direction reads the endpoint vertex normals and so depends on the
vertex-normal convention of §9.1.5). So a `use_sphere` subdivide is
bit-stable up to the canonical position quantum, and two backends that
share the "normalise-then-scale-by-`smooth`, origin-centred" rule land every
inserted vert in the same bucket. There is **no** vertex-normal-convention
subtlety to reconcile here, which makes `use_sphere` a *cleaner* position
pin than `smooth`.

The runnable self-test scaffolds in
`bmesh-compat-tests/tests/op_subdivide_edges.rs` pin:

- `subdivide_edges_quad_use_sphere_projects_midpoint` — the **projected
  position**. On a cage quad whose corners sit on the sphere of radius
  `smooth`, cut one edge with `use_sphere` and `smooth = R`; assert the
  result is *not* equal to the `use_sphere = false` chord run (the midpoint
  moved onto the sphere), and that the element counts are unchanged (the
  §9.4 topology-invariance contract — a backend that mis-routed
  `use_sphere` into the per-face dispatch would fail it). It is paired with
  `subdivide_edges_quad_use_sphere_off_keeps_chord_midpoint`, the
  `use_sphere = false` contrast that keeps the midpoint on the chord.
- `subdivide_edges_quad_use_sphere_all_four_edges_dome` — the four-edge
  case at the same radius, exercising the §5.4 inner vert's projection
  alongside the four rim midpoints.

Each scaffold's candidate side is a runnable STUB (the BMesh BMOP run a
second time, standing in for the future
`LoopMesh::subdivide_edges(.., use_sphere = true)` call) and becomes a real
cross-backend position A/B test the moment the loopmesh `use_sphere` path
lands. The FFI hook these scaffolds stand on is the `subdivide_edges` shim's
trailing `use_sphere` bool. (`use_sphere` is orthogonal to the `smooth`
offset, §9.1.4 — neither implies the other; the placement order is
§9.4.3.)

### 9.5 Multi-cut (`cuts ≥ 2`)

Multi-cut keeps everything about the single-cut operator — the same
per-edge midpoint phase (now §3.3, `N` evenly-spaced verts), the same
per-face dispatch key `(face corners, cut_count)` (§4.1), the same
pattern gates (§1), the same attribute-interpolation family (§7.2) — and
**scales the per-face surgery up** from "connect a vert or two" to "fill
a lattice". A pattern that produced a flat 1-to-2 / 1-to-3 / 1-to-4 split
at `cuts = 1` produces a `k`-deep version of the same split at
`cuts = N`. The cut parameter `N` is the operator's `cuts` input; the
single-cut sections (§5 / §6) are exactly the `N = 1` instances of the
rules below.

The element deltas pinned below are the **observed** standard-subdivide
BMOP outcomes (`use_grid_fill` / `use_single_edge` on,
`quad_corner_type = STRAIGHT_CUT`), and are what the A/B scaffolds in
`bmesh-compat-tests/tests/op_subdivide_edges.rs` assert cross-backend.

#### 9.5.1 Fully-cut quad — the `(N+1) × (N+1)` grid

When **all four** of a quad's edges are cut at `cuts = N` and
`use_grid_fill` is on, the quad is filled with a regular
`(N+1) × (N+1)` grid of cells. This is the multi-cut generalisation of
the §5.4 single-cut "plus" split (which is exactly the `N = 1`,
`2 × 2`-cell case).

Each of the four edges carries `N` rim midpoints (§3.3). The fill then
introduces a regular lattice of **interior verts** — `N × N` of them,
one at each interior grid node — and connects the lattice into a grid of
edges: the rim midpoints on opposite edges are joined by `N` "horizontal"
grid lines and `N` "vertical" grid lines through the interior nodes. The
result is `(N + 1)²` quad cells.

```
   cuts = 2, all four edges cut  →  3 × 3 grid of quad cells:

   v3 -- a -- b -- v2          rim midpoints: a,b (top)  c,d (bottom)
   |     |    |    |                            e,f (left) g,h (right)
   f --- p -- q -- g           interior lattice verts: p q r s (N×N = 2×2)
   |     |    |    |
   e --- r -- s -- h           9 quad cells, every interior node deg-4
   |     |    |    |
   v0 -- c -- d -- v1
```

Counts for a fully-cut quad at `cuts = N`, over the lone quad base
(4 V / 4 E / 1 F):

| Quantity | Formula | `N = 1` | `N = 2` | `N = 3` |
|---|---|---|---|---|
| Total verts | `(N + 2)²` | 9 | 16 | 25 |
| Rim midpoints | `4N` | 4 | 8 | 12 |
| Interior verts | `N²` | 1 | 4 | 9 |
| Total edges | `2(N + 1)(N + 2)` | 12 | 24 | 40 |
| Cells (faces) | `(N + 1)²` | 4 | 9 | 16 |

(The vertex total counts the four original corners plus `4N` rim
midpoints plus `N²` interior verts: `4 + 4N + N² = (N + 2)²`. At `N = 1`
the single interior vert is the §5.4 centre `c`.)

**Crack-free shared edges.** Because the `N` rim midpoints on a *shared*
interior edge are created once (§3.3) and seen by both faces, two
fully-cut quads sharing an edge produce two `(N+1) × (N+1)` grids that
**meet exactly** along that edge's `N` shared midpoints — no crack, the
same shared-midpoint contract as §2 but with `N` welds instead of one.
Subdividing every edge of a quad mesh at `cuts = N` therefore yields a
uniformly `N`-times-finer quad grid.

**Attribute interpolation.** Each rim midpoint is the §7.2 two-source
lerp of its edge's endpoints, now at `t = i/(N+1)` rather than `0.5`.
Each interior lattice vert is a **bilinear** blend of the quad's four
corners at its `(u, v)` grid coordinates (`u = col/(N+1)`,
`v = row/(N+1)`) — the multi-cut generalisation of the §5.4 single inner
vert's equal-weight centroid (which is the bilinear blend at the centre
`(0.5, 0.5)`). Per-loop CD follows the same bilinear rule across the
face's corner loops.

#### 9.5.2 Fully-cut triangle — the `(N+1)²`-cell tri lattice

When **all three** of a triangle's edges are cut at `cuts = N` and
`use_grid_fill` is on, the triangle is filled with the regular triangular
lattice: it is split into `(N + 1)²` small triangles. This is the
multi-cut generalisation of the §6.3 single-cut 1-to-4 split (the `N = 1`
case).

Each edge carries `N` rim midpoints. Unlike the `N = 1` case — where the
three midpoints meet pairwise and need **no** interior vert — the
multi-cut triangle lattice *does* introduce interior verts at the inner
lattice nodes: there are `(N - 1)N/2` of them (0 at `N = 1`, 1 at
`N = 2`, 3 at `N = 3`). Connecting the lattice nodes row-by-row yields
`(N + 1)²` congruent small triangles in the usual up/down alternating
arrangement.

```
   cuts = 2, all three edges cut  →  9 small triangles:

              v2
             /  \
            e    d           rim midpoints: a,b (bottom)  c,d (right)  e,f (left)
           / \  / \          interior lattice vert: p   ((N-1)N/2 = 1)
          f -- p -- c
         / \  / \  / \
        v0 - a -- b - v1
```

Counts for a fully-cut triangle at `cuts = N`, over the lone triangle
base (3 V / 3 E / 1 F):

| Quantity | Formula | `N = 1` | `N = 2` | `N = 3` |
|---|---|---|---|---|
| Total verts | `(N + 2)(N + 3)/2`* | 6 | 10 | 15 |
| Rim midpoints | `3N` | 3 | 6 | 9 |
| Interior verts | `(N − 1)N/2` | 0 | 1 | 3 |
| Total edges | `3(N + 1)(N + 2)/2` | 9 | 18 | 30 |
| Cells (faces) | `(N + 1)²` | 4 | 9 | 16 |

(*The total-vert column counts `3` corners `+ 3N` rim midpoints
`+ (N−1)N/2` interior verts; the closed form is the triangular lattice
node count. `N = 1`: `3 + 3 + 0 = 6`; `N = 2`: `3 + 6 + 1 = 10`;
`N = 3`: `3 + 9 + 3 = 15`.)

At `N = 1` the interior count is 0 — recovering §6.3's no-inner-vert
1-to-4 split — so this rule's interior verts first appear at `N = 2`.

**Attribute interpolation.** Each rim midpoint is the §7.2 two-source
lerp at `t = i/(N+1)`. Each interior lattice vert is the
**barycentric** blend of the three triangle corners at its lattice
barycentric coordinates — the natural extension of §7.2's face-wide
blend to a tri lattice (the `N = 1` case has no interior vert, so this
rule first bites at `N = 2`).

#### 9.5.3 Partially-cut faces — fans and mixed strips

The single-cut partial-cut patterns (§5.1 one-edge quad, §5.2 two-edge
quad, §5.3 three-edge quad, §6.1 one-edge tri, §6.2 two-edge tri)
generalise the same way: the cut edge's `N` midpoints fan or strip into
the interior rather than the single midpoint.

- **One-edge quad** (§5.1 at `N = 1` → 3 fragments). At `cuts = N` the
  single cut edge carries `N` midpoints; the standard-subdivide fan
  connects them into the interior toward the two opposite corners,
  producing a fan of `N + 1` fragments. Pinned outcome at `N = 2`:
  **V 6 / E 8 / F 3** (the cut edge split into 3 segments, two interior
  connecting cuts, three fragments).

- **One-edge triangle** (§6.1 at `N = 1` → 2 tris). At `cuts = N` the
  `N` midpoints on the cut edge each connect to the opposite apex,
  fanning the triangle into `N + 1` triangles. Pinned outcome at
  `N = 2`: **V 5 / E 7 / F 3**.

- **Two-edge / three-edge quad and two-edge triangle.** These follow the
  same "fan/strip the midpoint run" generalisation; the dispatch key is
  unchanged and the fragment count scales with `N`. Pinned standard-
  subdivide outcomes at `N = 2`: two-opposite-edge quad
  **V 8 / E 10 / F 3** (two parallel loop cuts → 3 quad strips);
  two-adjacent-edge quad (`STRAIGHT_CUT`) **V 8 / E 10 / F 3**;
  three-edge quad **V 10 / E 14 / F 5**; two-edge triangle
  **V 7 / E 9 / F 3**.

A face's re-split still depends only on **how many of its edges were
cut** (the §4.1 dispatch key) — `cuts = N` changes the *depth* of each
pattern, not which pattern is selected. The pattern gates (§1) and
`quad_corner_type` strategy (§5.2) keep their single-cut meaning; only
the surgery laid down behind each gate scales up.

**`use_grid_fill` grid-vs-fan at `cuts ≥ 2`.** This is the one place the
multi-cut behaviour *qualitatively* differs from single-cut. At
`cuts = 1` the four-edge quad fill is a single inner-vert "plus" no
matter how `use_grid_fill` reads (§5.4 note). At `cuts ≥ 2` the flag
genuinely selects between the regular `(N+1) × (N+1)` **grid** fill
(§9.5.1, flag on) and a degenerate fan fill (flag off / fall-back), so
the §9.5.1 grid is specifically the `use_grid_fill`-on outcome. The
scaffolds drive it on (standard subdivide).

#### 9.5.4 Crack-free shared multi-cut and the whole-mesh case

The §2 / §9.5.1 shared-midpoint contract makes multi-cut compose at
mesh scale exactly like single-cut: cutting a shared interior edge at
`cuts = N` inserts its `N` midpoints once, both incident faces re-split
off the same shared run, and the two re-splits meet crack-free along the
`N` welds. Pinned outcome for two quads sharing an edge, that shared edge
cut at `N = 2` (single-edge re-split on each quad off the shared
2-midpoint run): **V 8 / E 13 / F 6** (6 corners + 2 shared midpoints;
each quad → 3 fragments).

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
