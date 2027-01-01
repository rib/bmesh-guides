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
split-edge-make-vert Euler operator). For the per-face connecting split, see the
face-split Euler operator (`BM_face_split`, the split-face-make-edge / SFME form)
in the same section. This operator is a *composition* of those two Euler operators
plus a per-face pattern dispatcher.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The edges to cut. Each is split into `cuts + 1` equal segments, unless `edge_percents` places its cut. An edge listed twice is cut once, and the order of the list has no effect (§3). An edge **not** in this set is never cut, but a face *bordered* by a cut edge is still re-split (§4). |
| `edge_percents` | map from edge to float | empty | The position of the cut along individual edges (§3.2). Read only at `cuts = 1`. |
| `cuts` | int | `1` | Number of midpoint verts to insert per edge. `cuts = 1` is the core single-midpoint case (the bulk of this guide). `cuts = N` inserts `N` evenly-spaced verts at `t = i/(N+1)` (§3.3) and the per-face patterns generalise to `(N+1) × (N+1)` lattices; that generalisation is now fully distilled in §9.5. |
| `smooth` | float | `0.0` | Catmull–Clark smoothing offset (§9.1). At `0.0` (the core) midpoints land exactly on the straight segment between the edge's endpoints. |
| `smooth_falloff` | enum | `SMOOTH` | The falloff curve applied to the `smooth` offset (§9.1). No effect when `smooth = 0`. |
| `fractal` | float | `0.0` | Random displacement magnitude (§9.2). At `0.0` (the core) no displacement. |
| `along_normal` | float | `0.0` | Fraction of the fractal displacement constrained to the surface normal (§9.2). No effect when `fractal = 0`. |
| `seed` | int | `0` | RNG seed for the fractal displacement (§9.2). No effect when `fractal = 0`. |
| `quad_corner_type` | enum | `STRAIGHT_CUT` | Pattern strategy for the **quad-with-two-adjacent-cut-edges** case only (§5.2). One of `INNERVERT`, `PATH`, `FAN`, `STRAIGHT_CUT`. The core single-cut quad cases (1, 4 cut edges) and every triangle case are unaffected. Separate parity row (§9.3). |
| `use_grid_fill` | bool | `false` (BMOP) / on for standard subdivide | Drives the **all-edges-cut** patterns: the §5.4 quad plus-split and the §6.3 tri 1-to-4 split. With the flag **on**, the four-edge quad fill is the one-inner-vert "plus" at `cuts = 1` and the regular `(N+1) × (N+1)` grid at `cuts = N` (§9.5.1); with it **off**, the fully-cut face is not filled at all at any `cuts` — it stands as a flat-cornered n-gon. Part of the core (the §5.4 / §6.3 patterns this guide develops). |
| `use_single_edge` | bool | `false` (BMOP) / on for standard subdivide | Drives the **one-edge-cut** patterns (§5.1 / §6.1): at `cuts = 1` a quad with one cut edge re-splits into three fragments, a triangle into two (at `cuts = N` both fan deeper — §9.5.3.1 / §9.5.3.2, and the quad's fragment count is **not** `N + 1`). With it off, the one-edge case is left as a dangling-midpoint n-gon. Only quads and triangles have a one-edge pattern at all; a one-edge n-gon is never re-split (§4.3). Part of the core (the §5.1 / §6.1 patterns this guide develops). |
| `use_only_quads` | bool | `false` | Only re-split quad faces; skip triangles and n-gons. Used by loop-cut. Separate parity row (§9.3). |
| `use_sphere` | bool | `false` | Project every vert the operator makes, and both ends of every input edge, onto the sphere of radius `smooth` about the origin (for spherical primitive construction). Separate parity row (§9.4). |
| `use_smooth_even` | bool | `false` | Maintain an even offset when smoothing (§9.1). No effect when `smooth = 0`. |

The operator emits three output buffers. Each lists the elements that carry
certain internal marks when the operator ends, in the order given at the end
of this section. The marks **overlap**, and `geom.out` lists every element
that has any of them. Getting the partition
right matters — an implementor re-deriving these buffers must reproduce
*which mark each created element gets*, not infer the buffers from a
"created vs. untouched" reading. The rules below are stated per mark; the
worked cardinalities in §1.1 pin them.

- **Split mark → `geom_split.out`.** Stamped during the **edge-split pass
  only** (§3), on the products of the per-edge midpoint split and *nothing else*.
  For each cut edge this is: every inserted midpoint vert, plus **both**
  edge-halves the cut leaves behind (the retained half and the freshly
  made half — and for `cuts = N`, all `N + 1` segment edges, re-stamped as
  the multi-cut walks the edge). No face ever carries the split mark, and
  **no element created by a per-face pattern (§5 / §6 / §7) carries it**.
  So `geom_split.out` is exactly the rim geometry of the cuts: `cuts`
  verts and `cuts + 1` edges per cut edge, zero faces. This buffer is the
  one the §8 A/B `geom_split.out` arm matches today.

- **Inner mark → `geom_inner.out`.** Stamped on three distinct populations:

  1. **Every inserted midpoint vert**, marked inner at creation in §3 — so
     *all* rim midpoints land in `geom_inner.out`, not just interior
     geometry. This is why a single-edge cut, whose only new element is one
     rim midpoint, yields `geom_inner.out = {1 vert, 0 edges, 0 faces}`:
     the midpoint is inner, and the §5.1 connecting edges/fragments are
     **not** marked inner (see below).
  2. **The interior geometry a *grid-style fill* lays down** — its
     connecting edges, its interior lattice verts (themselves created by
     the same midpoint-insertion path of §3, hence inner), and its new
     interior faces. Exactly two patterns are grid fills: the **four-edge
     quad fill (§5.4)** and the **three-edge tri fill (§6.3)**, together
     with their multi-cut lattices (§9.5.1 / §9.5.2). They are the only
     patterns that stamp a fragment **face** inner.

  3. **Each connecting edge the generic two-edge fallback (§4.3 / §7.1)
     lays down** — its **edges only**, never its fragment faces. Be
     careful about *which* cases this covers, because the fallback is not
     an exotic n-gon-only path: it is the re-split for **every**
     template-less two-cut face, and that set includes the
     two-**opposite**-edge quad (§5.2), the `STRAIGHT_CUT`
     two-**adjacent**-edge quad (§5.2.1 — the *default* corner strategy),
     and the two-edge triangle (§6.2). All of those inner-mark their
     connecting cut(s).

  The patterns that lay down **no inner-marked edge or face** are precisely
  the *non-grid templates*: the one-edge quad fan (§5.1 / §9.5.3.1), the
  three non-default `quad_corner_type` strategies (§5.2.2 INNERVERT,
  §5.2.3 PATH, §5.2.4 FAN), the three-edge quad (§5.3 / §9.5.3.4), and the
  one-edge triangle (§6.1 / §9.5.3.2). Their connecting edges *and* their
  fragment faces appear in no slot at all. They still contribute **verts**:
  every vert the §3 insertion path creates is inner by rule 1, so their rim
  cut verts are in `geom_inner.out` — and so is INNERVERT's interior vert
  `c`, which is born on that same insertion path. The line these templates
  do not cross is the *edge/face* one, not the vert one.

  Concretely, the whole partition in three clauses. A connecting **edge**
  is in `geom_inner.out` iff a grid fill or the two-edge fallback laid it.
  A fragment **face** is in `geom_inner.out` iff a grid fill laid it. Every
  vert the §3 insertion path creates — rim cut vert, grid lattice vert,
  INNERVERT's `c` — is inner unconditionally. When mapping a pattern's
  created elements to slots, consult the per-pattern note in its §5 / §6
  subsection (and §9.5 for the multi-cut forms) — the inner-marking is
  pattern-dependent, not uniform.

- **`geom.out`** — the **union** of three mark-sets: the split mark, the
  inner mark, **and a third per-face "re-split" mark** stamped on every
  face the dispatcher **records** (§4.4), plus on every input edge at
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

> **When the re-split mark is stamped — and that it is never revoked.** The
> mark is applied in the **dispatch scan** (§4.4, pass one), the moment the
> face is *recorded*, and no later pass ever takes it off. It therefore says
> "the dispatcher recorded this face", **not** "this face was actually
> re-split". Five consequences, all observable in a pinned slot:
>
> - A face whose template is later **abandoned** (§7.0.3) keeps its mark, even
>   though it lays nothing.
> - A fallback face whose connects are **all dropped** by the §7.1.1
>   precondition keeps its mark, even though it stays whole.
> - A **template-less face with `cut_count` ∉ {2}** — the pentagon with one cut edge
>   of §4.3 — is *recorded* (with `use_only_quads` off, any non-zero cut count is
>   recorded) and so is **marked**, even though the apply pass finds no pattern for
>   it and leaves it flat. "Marked" and "re-split" genuinely come apart here.
> - The **flat-corner guard** (§4.3.1) keeps the mark off a cut face *only if no
>   template claimed it*. The guard zeroes the face's cut **count** before the
>   record decision, and the fallback's record decision is the one that reads that
>   count; so a guard-zeroed, template-less face is never recorded, hence never
>   marked. A guard-zeroed face that **did** match a template is recorded and marked
>   exactly as usual, because template matching keys on the face's cut-edge
>   **mask**, which the guard does not touch (§4.3.1, "it only bites the fallback").
>   Do not read the guard as a blanket "collinear cut edges ⇒ no mark".
> - With `use_only_quads` on, a face that did not have four corners before the
>   cuts is never recorded, so it is never marked, whatever its cut count (§9.3).
>
> An implementation that makes the mark conditional on "at least one connect
> landed" diverges on each of the first three; one that lets the guard suppress a
> *template* face's mark diverges on the fourth; one that records a face before
> testing `use_only_quads` diverges on the fifth.

**Order of the three lists.** Each list has its verts first, then its edges, then its
faces. Each kind is in the mesh's storage order once the last face has been split
([`../BMESH.md`](../BMESH.md) §3, *Storage order*), and no element is listed twice. An
element in two lists comes at its place in both. The order of making does not show: on a
mesh with free slots the first new element takes the slot freed last, so a rim vert made
late can come before one made early, a connecting edge before the input edges, and a grid
fill's new face before the face it was split from.

An implementation that gathers the elements as it makes them can sort each kind by slot at
the end. This operator deletes no vert, edge or face, so a slot does not change hands on
the way.

For example, take a mesh whose face slots 0, 1 and 2 are free, freed in the order 1, 0, 2,
and whose only face is a quad in slot 3. Cut all four edges once with `use_grid_fill` on.
The quad keeps slot 3 and the fill makes faces in slots 2, 0 and 1, in that order.
`geom_inner.out` lists faces 0, 1, 2 and `geom.out` lists 0, 1, 2, 3.

**`cuts = 0`.** No edge is cut, so `geom_split.out` and `geom_inner.out` are empty.
`geom.out` is not. The re-split mark is stamped before the first cut, so the list holds
every input edge, and every face that pass one records (§4.4) just as it would for a larger
count. Three wire edges give `geom.out = {0 verts, 3 edges, 0 faces}`. A quad with one
input edge gives `{0 verts, 1 edge, 1 face}`.

No face is split either, except a quad that matches `PATH` or `INNERVERT`: one with exactly
two input edges, which meet at a corner. Their templates end with a connect that needs no
cut. In the labels of §9.5.3.6, where the input edges meet at `v1`:

| Type | Connect, first-named vert first | Source face keeps | New face |
|---|---|---|---|
| `PATH` | `v0 — v2` | `{v0, v1, v2}` | `{v0, v2, v3}` |
| `INNERVERT` | `v1 — v3` | `{v1, v2, v3}` | `{v0, v1, v3}` |

The connect is targeted per §7.0. The new edge stores the first-named vert first. Neither it
nor the new face is in any list, and the source face is in `geom.out` as a recorded face.
Under `FAN` and `STRAIGHT_CUT` that quad stays whole. Every other face stays whole under
all four types, however many input edges it has and whatever the flags.

The mesh can also change because the ends of each input edge are displaced at any `cuts`
(§9.0):

- `use_sphere` moves them onto the sphere of radius `smooth`.
- `fractal` displaces them as in §9.2.3.3, after `use_sphere` if both are on. `along_normal`
  and `seed` act through it as at any other count.
- `smooth` without `use_sphere` leaves them in place up to rounding, and `along_normal`
  without `fractal` does nothing.

The last input edge in mesh edge order decides where a shared end goes (§9.0). A vert on
no input edge stays where it is. `geom.out` does not list the moved verts.

### 1.1 Worked slot cardinalities (the pinned oracle)

The three configurations below are pinned cross-backend in §8; their slot
counts are the load-bearing check on the partition rules above. Between
them they cover all three inner populations: a template that marks nothing
(the first), a grid fill that marks everything (the second), and the
two-edge fallback that marks its connect and nothing else (the third).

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

**Two adjacent edges of a quad, `STRAIGHT_CUT`** (`cuts = 1`, the default
corner strategy — so no template matches and the §7.1 two-edge fallback
fires, §5.2.1):

| Slot | Verts | Edges | Faces | Why |
|---|---|---|---|---|
| `geom_split.out` | 2 | 4 | 0 | 1 midpoint × 2 edges; 2 edge-halves × 2 edges (§3) |
| `geom_inner.out` | 2 | **1** | 0 | the two rim midpoints, plus the fallback's single `m01–m12` connect — the fallback inner-marks its **edge**, not its fragments |
| `geom.out` | 2 | 5 | 1 | split ∪ inner ∪ {the one re-split-marked face}: 4 split edges + the 1 inner connect |

This is the row that discriminates the fallback from a template. Under a
*template* strategy (INNERVERT / PATH / FAN, §5.2.2–§5.2.4) the same
fixture and the same two cut edges yield `geom_inner.out` with **zero**
edges, at every cut count (§9.5.3.6). Under `STRAIGHT_CUT`, the default, which
installs no template, the connect is inner. An implementation that treats `STRAIGHT_CUT` as
"just another corner template" gets the topology right and this slot
wrong.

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
cut count: at `cuts = 1`, a face with one cut edge becomes two or three
fragments (§5.1 / §6.1, driven by `use_single_edge`), a fully-cut quad
becomes four (§5.4, driven by `use_grid_fill`), a fully-cut triangle
becomes four (§6.3). A face whose edges were *not* cut is always untouched.
(At `cuts = N` the same pattern is selected but scales in depth, and the
fragment count is *not* simply the single-cut count times `N` — the
one-edge quad in particular has an odd/even asymmetry, §9.5.3.1. A face
that matches no pattern is re-split only if exactly two of its edges were
cut **and** those two edges are not collinear at a shared corner — the
flat-corner guard, §4.3.)

For a selection that cuts a *shared* interior edge of two faces, the
midpoint vert is created **once** (by the single kernel edge-split) and is
shared by both adjacent faces' loop cycles, so the two faces stay welded
across the midpoint — no crack. Each face sees the shared edge as one of
its cut edges and is re-split independently from that one shared midpoint.
This shared-midpoint property is what lets subdividing every edge of a
grid produce a finer grid with no cracks.

---

## 3. The per-edge midpoint insertion (pass two)

The operator walks the `edges` input and splits each one. This pass is pure
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8
split-edge-make-vert: it does not look at faces at all.

The listed edges are first gathered into a set, so an edge listed twice is cut
once and its faces match their patterns as usual. The set is cut in the mesh's
edge iteration order, whatever order the caller lists the edges in. That order
fixes the creation order of the cut verts and of the edge pieces.

It is called *pass two* because the per-face **dispatch scan** (§4.4, pass
one) runs **before** it, against each face's pre-cut ring; the re-split
(pass three) runs after. §4.4 gives the full three-pass sequence and says
which parts of it are observable. Nothing in this section depends on that
ordering — it is noted only so the pass numbers are consistent across the
guide.

### 3.1 The single-cut split

For `cuts = 1`, each input edge `e = {v_a, v_b}` is split once:

```
   before:   v_a -------------- v_b        (edge e)

   after:    v_a ----- m ------ v_b        (edges e and e_new)
```

A new vert `m` is inserted at the position §3.2 gives, the midpoint by
default. The original edge `e` is retained as one half; a
new edge `e_new` is created for the other half. The split-edge-make-vert
Euler operator does this while **preserving every radial cycle**: each loop
of each face that used `e` is duplicated so the face now has both halves in
its loop cycle, with `m` as a new corner between them. After this pass, a
face that had one cut edge is momentarily an `(n+1)`-gon with `m` sitting as
a flat (180°) corner on its rim — the re-split pass (§4.4) removes that
flatness by connecting `m` into the face's interior.

**Which half is retained is not arbitrary, and it is observable.** The
split-edge-make-vert operator takes a *target endpoint* and gives the fresh
half to it: the new edge `e_new` spans `{target, m}`, and the original edge
handle survives as the half spanning `{other, m}`
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1). Subdivide
always passes, as the target, the endpoint sitting in the cut edge's **first
endpoint slot** — `edge.verts[0]` in the two-slot layout the guides use for an
edge's stored endpoints (RADIAL_EDGE_STRUCTURE.md §4.1). Write those two slots
`s0 = edge.verts[0]` and `s1 = edge.verts[1]`:

```text
   e stored as (s0, s1)   ==>   e_new = {s0, m}    (fresh half, toward slot 0)
                                e     = {m, s1}    (retained half, toward slot 1)
```

The slots are an ordered pair, not a set, and which endpoint occupies slot 0 is
fixed when the edge is created — so this is a property an implementation must
*carry*, not one it may normalise away.

That matters for one reason only, but it is a load-bearing one: the retained
half becomes `m`'s **disk anchor**, which fixes the order in which `m`'s face
fan is enumerated — and §7.0.1's connect-carrier search resolves ties by
"first in that fan". §7.0.1 states the whole chain; RADIAL_EDGE_STRUCTURE.md
§8.1 ("Cycle entries the split leaves behind") is where the cycle bookkeeping
lives. An implementation free to pick either half must pick this one.

The midpoint vert `m` is **tagged** as "inner / newly created" so the
re-split pass can distinguish original corners from inserted midpoints when
it walks each face's loop cycle. Note the dispatch scan (§4.1) does **not**
use that tag — it runs before the cuts exist and keys on the *input edge
set* instead; the tag is read by the §7.1 fallback, which locates its cut-vert
runs on the post-cut ring.

> **The tag goes on every vert the call makes.** A fill makes verts in pass three
> (§5.2.2's and §5.4's `c`, and the interior verts of §9.5.1 and §9.5.2), and they
> carry the same tag. It is the inner mark of §1, and §7.1 reads it to find the two
> runs. Such a vert can land on the rim of a strip face still waiting, where it counts
> as a cut vert.

### 3.2 Where the midpoint lands (the cut position)

A single cut lands at `t = 1/2` unless the `edge_percents` map gives its edge
another `t`. The position is measured from the edge's first stored endpoint `v_a`,
whichever way a face runs along the edge:

```rust
// Single precision. The product is rounded before the sum.
m.co = v_a.co + (v_b.co - v_a.co) * t;
```

- The map is read only at `cuts = 1`. At any other count the cuts are evenly spaced
  (§3.3), as if the map were empty.
- An edge in `edges` with no entry is cut at `1/2`. An entry for an edge not in
  `edges` does nothing.
- Each edge has at most one entry. BMesh defines no result for an edge entered twice.
- An edge listed twice in `edges` is cut once (§3), at its position.

The operator does not clamp or reject `t`, so an implementation has to reproduce the
results at 0, at 1 and outside that range:

| `t` | Position of `m` | Vertex layers | Corner layers, in each face on the edge |
|---|---|---|---|
| `0 < t < 1` | between the ends | blended, `(1 − t)·a + t·b` | blended, `(1 − t)·a + t·b` |
| `0` | on `v_a`; the piece `v_a–m` has zero length | copied from `v_a` | blended at weights 1 and 0 |
| `1` | on `v_b`, up to rounding; the piece `m–v_b` has zero length | copied from `v_b` | blended at weights 0 and 1 |
| `t < 0` | on the edge's line, beyond `v_a` | copied from `v_a` | blended, `t` negative |
| `t > 1` | on the edge's line, beyond `v_b` | copied from `v_b` | blended, `1 − t` negative |

`a` is the value at `v_a` and `b` the value at `v_b`: of the two verts, or of the
face's own two corners there. The weights, the products and the sum are in single
precision, which decides ties in a 32-bit integer layer
([`../BMESH.md`](../BMESH.md) §10.1.4). The copies take every layer as stored. A
blend at weights 1 and 0 does not: it rounds an integer above `2^24`.

Outside `0..1` the corner blend extrapolates. On an edge from `x = 0` to `x = 4` with
the integers 10 and 20 at its ends, on the verts and on the corners, `t = 1.5` puts
`m` at `x = 6` with 20 on the vert and 25 on the corner. A byte colour is clamped to
0–255 after the blend. A boolean is true exactly when an end with a positive weight is
true. For `0 < t < 1` that is either end, on the vert and on the corner.

Millions of edge lengths out, `1 − t` rounds and the two corner weights may no longer
sum to one. The blend does not correct for it ([`../BMESH.md`](../BMESH.md) §10.1.4). A
UV coordinate or byte colour of 64 on both corners gives 32 at `t = −(2^23 − 0.5)`,
where the weights are `8388608` and `−8388607.5`, and 0 at `t = 2^25`.

A layer without interpolation, such as a string or an 8-bit integer, follows
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1. The vert holds
`v_a`'s value for `t < 1` and `v_b`'s for `t ≥ 1`. The new corner holds the value of
the corner before it in its face at every `t`.

The position changes no topology. Every face is re-split as it is at `t = 1/2`,
zero-length pieces included, and the output slots hold the corresponding elements.
`smooth` and `fractal` treat a cut with an entry differently from one without, even at
`t = 1/2` (§9.0).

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
on. Each new vert lies on the chord at `t_i`, up to rounding. It is computed as
`p + (v_b.co − p)·f_i` from the position `p` of the vert before it, with `f_i` as
below (the smooth / fractal parameters then displace it off the chord per §9, but
at their defaults it stays on the straight segment).

```
   before:   v_a ------------------------------ v_b      (edge e)

   N = 2:    v_a ------ m1 ------ m2 ------ v_b           (3 segments)
                       t=1/3     t=2/3

   N = 3:    v_a --- m1 --- m2 --- m3 --- v_b             (4 segments)
                   t=1/4  t=2/4  t=3/4
```

The kernel split is the split-edge-make-vert operator of §3.1, invoked `N`
times. Each cut targets the first stored endpoint of the retained edge, which
after the first cut is the vert just placed. The new edges are created in the
order `v_a–m1`, `m1–m2`, and so on, and the original edge ends up as the last
piece, `mN–v_b`. Each piece stores its endpoints in the order written here. The
multi-cut split listed in [`../BMESH_API.md`](../BMESH_API.md) §5 is not a
substitute: it cuts from the second endpoint, so it creates the verts in the
opposite order and rounds integer layers from the other end.

As in §3.1, **every radial cycle is preserved**: each loop of each face
incident to `e` is duplicated `N` times so the face's loop cycle now reads
`... v_a → m1 → m2 → ... → mN → v_b ...`, with all `N` midpoints sitting as flat
(180°) corners on the rim until the re-split pass (§4.4) re-splits the face. All
`N` midpoints are **tagged** as inner / newly created (§3.1) so the re-split pass
can find them.

Because the midpoint insertion is purely per-edge and shared-midpoint
(§2), a cut **interior** edge gets its `N` midpoints **once**, seen by
both incident faces' loop cycles — so a multi-cut of a shared edge is
crack-free for the same reason the single-cut is (each midpoint vert is
a single shared element, not duplicated per face). This is what lets a
fully-multi-cut grid stay welded (§9.5).

**Customdata at the `N` cut verts.** Cut `i` blends the value at the vert placed
just before it (`v_a` for the first cut) with the value at `v_b`:

```text
   x_0 = value at v_a
   x_i = (1 - f_i)·x_{i-1} + f_i·(value at v_b)      f_i = 1 / (N + 2 - i)
```

`f_i`, `1 - f_i` and the sum are all computed in single precision, which decides
ties in a layer that rounds ([`../BMESH.md`](../BMESH.md) §10.1.4).

A float layer gets the lerp at `t_i`, up to float rounding. A layer that rounds
(32-bit integers, [`../BMESH.md`](../BMESH.md) §10.1.4, and byte colours) rounds
at every cut, and the next cut reads the rounded value. A byte colour rounds each
channel to the nearest integer, halves up, and clamps to 0–255. With `v_a = 28`,
`v_b = 47` and `N = 2` the cuts hold 34 and 41. Cutting the same edge from the
other end gives 41 and 35, so the vert nearer 28 would hold 35.

Vertex layers follow this rule on the edge's endpoints. Corner layers follow it
once in each face on the edge, on that face's own two corners. Both start at the
edge's first stored endpoint `v_a`, also in a face whose loop runs from `v_b` to
`v_a`.

A layer whose type does not interpolate is copied by each cut
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1). With every
cut measured from the `v_a` side, all `N` cut verts hold `v_a`'s value.

The ordering of the `N` midpoints along the edge is the load-bearing
input to the per-face multi-cut re-split (§9.5): the patterns walk each
cut edge's midpoint run *in segment order* to build the `(N+1) × (N+1)`
lattice, so an implementation must record the midpoints per edge in the
`v_a → v_b` order the cuts were placed (or recover that order by sorting
on `t_i`). The run's *index* — not the cut vert's position in space — is
what the per-face patterns key on: the one-edge quad fan picks each cut
vert's hub from its index `i` within the run (§9.5.3.1), and the two-edge
strip pairs by index (§7.1). A face reads the run in **its own** loop
direction, which for the second face on a shared edge is the reverse of
the first's; both patterns are symmetric under that reversal, so no face
needs to agree with any other on the run's orientation.

---

## 4. Per-face pattern dispatch and re-split (passes one and three)

The operator decides, per face, **which re-split pattern to apply**, and then
applies it. This is the operator's distinguishing logic.

The dispatch is **not** a single sweep over the cut faces, and the difference
is observable. **Read §4.4 (the three passes) before §4.1** — every "pass N"
in this guide is numbered against that box, and §7.0.3 shows the numbering is
load-bearing. In brief: the faces are *matched and recorded* first (pass one,
against their pre-cut rings), *then* §3 cuts the edges (pass two), *then* the
recorded faces are re-split (pass three, in the reverse of the recorded order).

**Which pattern fires is gated by flags** (§1's pattern-gating note):
`use_single_edge` enables the one-cut patterns (§5.1 / §6.1) and
`use_grid_fill` enables the all-edges patterns (§5.4 / §6.3); the standard
subdivide has both on, so the dispatch table below is its actual behaviour.
With a gating flag off, the corresponding case is instead left as a
flat-cornered n-gon (the midpoint is inserted by §3 but not connected into
the interior). That face is still recorded (§4.4). One that `use_only_quads`
skips is not (§9.3).

### 4.1 Counting a face's cut edges

For each candidate face, walk its loop cycle and count how many of its
edges are in the `edges` **input set**. Call this count `cut_count`, and
record the **rotation** — *which* of the face's edges are in the input set,
and in what cyclic positions.

Note what the count is *not* keyed on: the scan runs in pass one, **before any
edge is cut** (§4.4), so at match time no midpoint exists and no loop corner is
a midpoint. The key is membership of the face's edges in the `edges` input,
full stop. (This is also why passes one and two may be fused without changing
the output — the key does not depend on the cuts. §4.3.1's guard likewise
reads the *pre-cut* edge directions.) The midpoint tags of §3.1 are read later,
by the §7.1 fallback, which has to locate its cut-vert runs on the *post*-cut
ring.

The real key is that **rotation** — the face's **cut-edge mask**, i.e. which
cyclic positions of its ring hold input edges. `cut_count` is just the mask's
popcount, and the table below indexes by it for readability, but the match is
performed against the mask (§4.2). Keep the two distinct, because they come
apart in exactly one place: the flat-corner guard (§4.3.1) **zeroes `cut_count`
and leaves the mask untouched**, so a template still matches a guard-hit face.
An implementation that dispatches templates off the guard-adjusted count instead
of the mask silently stops re-splitting flat-cornered faces that BMesh re-splits.

So: the **template** dispatch is keyed by **(face corner count, cut-edge mask)**
— equivalently the corner count, the *true* cut-edge count, and, for the
ambiguous quad-two-edge case, the cut edges' relative positions (adjacent vs
opposite) and the `quad_corner_type` strategy. This much is purely topological.
The **fallback** dispatch — what happens to a face no template claims — is
*not*: it is gated on the *guard-adjusted* `cut_count`, and the flat-corner
guard of §4.3 can therefore suppress the re-split of a two-cut face entirely.
Read the table below as the template key, and §4.3 as the rest of the rule:

| Face | `cut_count` | Pattern | Section |
|---|---|---|---|
| Triangle | 1 | connect midpoint → opposite apex (single-hub fan) | §6.1 |
| Triangle | 2 | *no template* → generic two-edge strip | §6.2 / §7.1 |
| Triangle | 3 | inner triangle (4-way split) | §6.3 |
| Quad | 1 | connect midpoint → **both** far corners (3 fragments) | §5.1 |
| Quad | 2 (opposite edges) | *no template* → generic two-edge strip | §5.2 / §7.1 |
| Quad | 2 (adjacent edges) | INNERVERT / PATH / FAN template; under `STRAIGHT_CUT`, *no template* → generic two-edge strip | §5.2 / §5.2.1 / §9.5.3.6 |
| Quad | 3 | template: middle-run fan + strip pass (the three midpoints connect pairwise at `cuts = 1`) | §5.3 / §9.5.3.4 |
| Quad | 4 | one inner vert, "plus" 4-way split | §5.4 |
| n-gon | 2 | *no template* → generic two-edge strip | §7.1 |
| n-gon | 1, 3, 4, … | **no re-split at all** — the face is left flat | §4.3 |

A face with `cut_count = 0` is never visited — it has no midpoint and
needs no re-split.

Note the three things the table is *not* saying. First, the dedicated
templates exist **only** for triangles and quads; an n-gon never matches
one, at any `cut_count`. Second, the generic fallback is **not** a
catch-all: it fires at `cut_count = 2` and nowhere else (§4.3). So a
pentagon with a single cut edge simply keeps its cut vert as a flat rim
corner and is never re-split — a fact worth internalising, because it is
the opposite of what "generic connect" suggests. Third, every row that
routes to the *fallback* — the `*no template*` rows, **including the
`STRAIGHT_CUT` half of the quad-two-adjacent row**, which is the guard's
most reachable case (§4.3.1, §5.2.1) — is additionally subject to the
**flat-corner guard** (§4.3): if that face's two cut edges meet at a corner
whose interior angle is ~180°, the fallback is suppressed and the face is
left flat. Only the `quad_corner_type` templates (INNERVERT / PATH / FAN)
take the quad-two-adjacent row off the fallback path; the *default*
strategy leaves it on it. The guard never touches a template row.

The fallback carries a second side-condition as well — a candidate connect
is dropped when **any other face currently carries both of its endpoint
verts** — but that one lives with the fallback itself (§7.1.1) rather than
in the dispatch, and not merely by preference: it **cannot** be decided in
the dispatch. It is a query against the **live mesh** at apply time, and
pass three's earlier faces have re-split by then; and it is taken **per
connect**, so a face's `N` candidates can disagree (§7.1.3). Do not try to
precompute it as a per-face property of the input topology — §7.1.2 is the
refutation of exactly that shortcut.

At `cuts = N` the dispatch key is unchanged; only the *depth* of the
matched pattern scales (§9.5). The quad-one-edge row in particular is not
a fixed 3-way split at `N > 1` — see §9.5.3.1.

### 4.2 The pattern is matched by rotation, not by a fixed corner

Because a face's "first" loop is an arbitrary artefact of construction
order, the dispatcher does **not** assume the cut edges sit at any
particular cyclic index. It rotates a canonical pattern template around
the face's loop cycle until the template's "this edge is cut / this edge
is not" mask lines up with the face's actual cut mask. The matched
rotation supplies the **start corner** the pattern's surgery is phrased
relative to. Rotations are tried in loop order, starting with the pattern's first
corner on the face's first corner. The first match is taken. Two implementations
that walk the loop cycle in the same direction and match the same rotation
produce identical fragments; the canonical comparison (§8) is tolerant of the
residual face-identity reshuffling either way.

That start corner is also the pattern's **anchor**: it is a rim corner of the
*pre-cut* face (an endpoint of the matched cut edge), so it survives §3's
edge splits, and the pattern's actual pair list is re-derived from it at
re-split time rather than snapshotted here (§7.0.3). Record the anchor, not
the pairs.

### 4.3 The fallback when no template matches

Some cut configurations have no dedicated template — an n-gon (which has
no template at *any* cut count), or a quad/tri whose cut mask no template
covers, or a quad-two-adjacent case when the strategy params disable the
dedicated patterns (`STRAIGHT_CUT` is exactly this: it is the *absence* of
a corner template, §5.2.1). For those the operator has **one** fallback,
and it is narrow:

> **On a face `use_only_quads` does not skip (§9.3), the fallback fires iff
> `cut_count = 2` *and* the flat-corner guard passes.** A template-less face with
> exactly two cut edges is re-split by the **generic two-edge strip** (§7.1) — the
> two runs of cut verts are zipped and joined with `cuts` connecting cuts —
> **unless** its two cut edges *share a corner* and are **collinear** at that
> corner, in which case the face is not re-split either. A template-less face with
> any *other* cut count — one, three, four, … — is **not re-split at all**. Its cut
> verts were already inserted on the rim by §3; a face the fallback declines simply
> keeps them as flat (180°) corners and stays a single (larger) n-gon.

So "generic connect" is not a universal safety net. A pentagon with one cut
edge, or with three, comes out of the operator as a single flat-cornered
6-gon / 8-gon, at every `cuts` value. That is BMesh's behaviour, not a
degradation to work around: an implementation that "helpfully" fans such a
face diverges. When the fallback fires *and every one of its connects survives
the dropped-connect precondition of §7.1.1*, its fragment count is exactly
`cuts + 1` (§9.5.3.3), so it is as predictable as the dedicated patterns — but
its *fragment shapes* depend on the rim, so A/B fixtures still prefer the
dedicated-pattern shapes for shape-sensitive assertions (§8). The precondition
is judged **per connect**, so the general count is `cuts + 1 − dropped`, and a
**partially stripped** face is a real outcome (§7.1.3) — do not read "the
fallback fired" as "the face has `cuts + 1` fragments". These counts are for a rim
no earlier fill has altered. On an altered one the search of §7.1 decides which
pairs there are. (The two side-conditions
are independent and both must clear *on this path*: the flat-corner guard below
decides whether a **template-less** face reaches the fallback at all, and the
§7.1.1 precondition decides, connect by connect, whether the cuts it would then
lay are actually laid. Neither touches a face a template *did* claim — the guard
in particular does not, §4.3.1.)

#### 4.3.1 The flat-corner guard (the one geometric side-condition)

Everything else in the dispatch is topology. This is not, and it is the
single place where the *positions* of a face's verts change **which**
faces get re-split. State it precisely:

> **Flat-corner guard.** Take a face with `cut_count = 2` whose two cut
> edges **share a vertex**. Let `u` and `w` be the two edges' direction
> vectors (either orientation — the test is on the *unsigned* cosine). If
>
> ```text
>     |cos θ| = |normalize(u) · normalize(w)|  >  1 − 5·10⁻⁵
> ```
>
> — i.e. the two cut edges are **collinear** to within about half a degree
> — then the face's **cut count is zeroed** for the rest of the dispatch: it
> is treated as though it had no cut edges at all *by the fallback*. The
> guard is evaluated **before** the cut edges are split, on the input
> geometry.
>
> What the zeroed count does and does not reach:
>
> - The **fallback** record is gated on the count, so a guard-zeroed face
>   that matches **no** template is not recorded — it is not re-split, it
>   contributes **no re-split mark** to `geom.out` (§1), and it keeps its
>   cut verts as flat rim corners.
> - **Template matching is not gated on the count.** It keys on the face's
>   cut-edge **mask** (which edges of the ring are cut — §4.2), and the
>   guard leaves the mask alone. So a guard-zeroed face that *does* match a
>   template is recorded, marked, and re-split exactly as if the guard had
>   never fired.
>
> The cut count therefore only ever *matters* on the fallback path, which is
> the one place it is read again (§7.1).

Three properties of the guard that matter for parity:

- **It only bites the fallback.** The guard's verdict is consulted only on
  the "no template matched" path. A face that *did* match a template — a
  quad under INNERVERT / PATH / FAN, a one-edge quad, a three-edge quad, a
  fully-cut face — re-splits normally even if its two cut edges are
  collinear. So the guard is not "skip degenerate faces"; it is
  specifically "don't lay a generic strip across a straight corner". This is
  pinned, not theoretical: a flat-cornered quad with its two flanking edges
  cut under `INNERVERT` re-splits and emits its interior vert exactly as an
  unflattened one does (§8's `flat_corner_quad` INNERVERT case). The guard must
  not suppress such a face's **re-split mark** either (§1, §4.4).
- **`|cos θ|`, not `cos θ`.** Because the sign is taken away, the guard
  catches both the **straight** corner (interior angle ~180°, the two cut
  edges continue each other) and the **spike** corner (interior angle ~0°,
  the two cut edges fold back onto one another). Both are configurations
  where the connect the strip would lay is degenerate or zero-length.
- **It is reachable on perfectly ordinary input.** A quad or n-gon with a
  180° rim corner is a legal, positive-area, non-self-intersecting face —
  it is exactly what a T-junction or a previously-subdivided neighbour
  leaves behind. Cutting the two edges that meet at that corner takes the
  guard's branch. Opposite cut edges never trip it (they share no vertex),
  and a non-degenerate triangle never trips it (its corners are never
  straight), so the reachable cases are: a **flat-cornered quad** under
  `STRAIGHT_CUT`, and a **flat-cornered n-gon**, each with the two edges
  flanking the flat corner selected.

The §8 case list pins the guard with a flat-cornered quad, against the
contrast of the same quad with two *opposite* edges cut (which is not
guarded and re-splits normally).

### 4.4 The three passes (the canonical sequence)

This is the pass numbering the rest of the guide uses. Nothing else in the
guide numbers passes; where an older reading of the operator would say "phase
one/two/three", read the box.

> **Pass one — dispatch scan (§4.1–§4.3).** Walk the mesh's faces **in mesh face
> order**, *before any edge is cut*. With `use_only_quads` on, first skip every face
> that does not have four corners, before counting its cut edges, applying the guard
> or matching a template (§9.3). Match each other face against its **pre-cut** ring
> (§4.1, §4.2). For every face the dispatcher **records**, store **four** things:
>
> | Stored | Meaning | Read back by |
> |---|---|---|
> | **pattern** | the matched template, or "none — fallback" | pass three's dispatch |
> | **face** handle | the face itself (it may *shrink* before its turn — §7.0.3(b)) | pass three |
> | **cut count** | how many of the face's ring edges are input edges — the ***true*** count (the popcount of the pre-cut cut-edge mask; the flat-corner guard of §4.3.1 does **not** alter it, see below) | the fallback (§7.1), which runs when it is 2 |
> | **anchor corner** (§4.2) | the corner the matched rotation starts at — ***template faces only***; a fallback face matched no rotation and has **no** anchor (§7.1 finds its runs from the cut-vert tags instead) | pass three's ring re-derivation (§7.0.3) |
>
> The pattern's **pair list is not stored** (§7.0.3 — this is the whole point).
> The `geom.out` **re-split mark** is stamped here, on every recorded face,
> and never revoked (§1).
>
> **A face is recorded iff `use_only_quads` did not skip it and either a template
> matched it, *or* — no template having matched — its cut count is non-zero *after
> the flat-corner guard (§4.3.1) has had its say*.** The guard's zero is an input to
> the record **decision**, not a stored value: **store the *true* count** (the table
> above), and let the guard speak only here. The guard gates the **fallback** record
> only — template matching keys on the cut-edge *mask*, which the guard does not
> touch, so a template-matched face is recorded and marked even when the guard fired
> on it (§4.3.1). Note also that the fallback record's condition is merely
> "non-zero", not "= 2": a face no pattern claims and the fallback then *declines*
> is still recorded and marked — with `use_only_quads` off, a one-cut pentagon is
> recorded, marked, and does nothing in pass three (§4.3).
>
> With that split, each consumer reads exactly one quantity and there is nothing
> to reconcile: **record decision**, after the `use_only_quads` test →
> guard-adjusted count (here, and nowhere else); **fallback** (§7.1) → the
> recorded count, 2 on every face it re-splits; **template dispatch** (§4.1) →
> the mask.
>
> **Pass two — edge splits (§3).** Every input edge is cut; every midpoint is
> inserted. Faces are untouched apart from gaining flat rim corners.
>
> **Pass three — apply (§5, §6, §7, §9.5).** Consume the recorded faces
> **last-recorded-first** — the reverse of pass one's order — and run each
> one's pattern against the ring that exists *at that moment*, re-derived from
> the anchor (§7.0.3).

> **If you store the zeroed count.** The reference does, so a template face the guard
> fired on is recorded with a count of 0 while two of its edges are cut. The output is
> the same, because only the fallback reads the stored count and such a face never
> reaches it. Do not work out the length of a rim from a zeroed count: `expected_len`
> (§7.0.3) needs the true one.

Two things about this sequence are observable and two are not:

- **Not observable:** whether you fuse passes one and two. The dispatch key is
  a function of the input edge set and the pre-cut corner counts and vertex
  positions only (§4.1, §4.3.1), so matching before or after the cuts yields the
  same records.
- **Not observable:** the pass-one *scan* order in isolation. It matters only
  through the reversal below.
- **Observable:** that pass three is the **reverse** of pass one. One face's
  connect can split *another* face (§7.0.1 property 1), so the apply order
  changes which face is whole when a given connect is targeted. §7.0.3's
  witness gives V 6 / E 9 / F 4 under reverse order and V 6 / E 10 / F 5 under
  forward order, on two plain manifold quads.
- **Observable:** that pass three re-derives, rather than replays, the pair
  list. §7.0.3 again.

A parity implementation must therefore record in mesh face order and apply in
the reverse of it — a LIFO stack of records is the natural shape, and is what
the reference does.

---

## 5. Quad re-split patterns (cuts = 1)

Every quad pattern below is phrased relative to the **start corner** the
§4.2 rotation supplies. Label the quad's corners `v0, v1, v2, v3` in
loop order starting at that corner, and write `m01` for the midpoint on
edge `{v0, v1}`, `m12` on `{v1, v2}`, and so on. A pattern only names the
midpoints that actually exist for its `cut_count`.

**Read [§7.0](#70-how-a-template-lays-a-connect) first.** Every template in
this section and in §6 and §9.5 is given as a **list of vertex pairs to
connect**, laid one after another. The pairs are named against the face's
*pre-split* corner ring, but by the time the second or third pair is laid
the original face has already been carved into fragments — so "connect
`a` to `b`" does not mean "split *the face*". §7.0 states the targeting
rule that makes the pair lists well-defined once the pairs are laid in the order
given; it is normative for every **template** below, and the pseudocode in §9.5
leans on it directly. It is *not* the rule the **fallback** uses — §5.2.1 and §6.2
are the fallback wearing a template's clothes, and §7.1 explains why they
bypass §7.0 and what they substitute for it.

### 5.1 Quad, one edge cut

The cut edge is `{v0, v1}`, midpoint `m01`. Immediately after the §3
split the face is a pentagon `v0, m01, v1, v2, v3` with `m01` a flat
(180°) corner on the rim. With `use_single_edge` on (the standard
subdivide), the operator connects `m01` across into the interior,
re-splitting the quad:

[![Two joins from m01 to v3 and v2 leave the original face f on the triangle f3 beside v1.](../assets/illustrations/subdivide-edges-one-edge-light.webp)](../assets/illustrations/subdivide-edges-one-edge-light.webp)

*The isolated quad already has a midpoint m01 on v0–v1. With
`use_single_edge` on, the first heavy edge joins m01 to v3 and the
second joins m01 to v2. The triangle f3 on the right keeps f.*

<details markdown>
<summary>Text diagram</summary>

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

</details>

With `use_single_edge` on, the operator connects the dangling midpoint
`m01` into the interior with **two** connecting edges — `m01`→`v3` and
`m01`→`v2` — splitting the original quad into **three triangular
fragments**: `f1 = {v0, m01, v3}`, `f2 = {m01, v2, v3}`, and
`f3 = {m01, v1, v2}`. (With `use_single_edge` off, the single-edge quad
case is not re-split — the pentagon stands; that flat-n-gon contrast is a
separate parity row.) The pinned contract is "the dangling midpoint `m01`
is connected into the interior to `v3` and to `v2`, re-splitting the quad
into three fragments with no flat-corner n-gon".

The second connect is laid *after* the first, so by then the pentagon has
already become two fragments and only one of them still carries both
`m01` and `v2`. That is not an accident of ordering to be reasoned about
per-pattern: it is the general **connect-targeting rule** of §7.0 — a
connect is applied to the smallest face holding both of its endpoints —
and every pair list in §5 / §6 / §9.5 relies on it.

The two pairs are laid **in that order** — `m01 — v3` first, then `m01 — v2` —
and each is named **first endpoint first**, which §7.0.1 makes normative (the
first-named endpoint is the vert whose face fan the carrier search scans, and
whose loop the face-split retains the parent on).

"Three fragments" is the count **when both connects are laid**, which is the
isolated-quad case and the common one. It is not unconditional: a connect can
be dropped (§7.0.2) or never nominated (§7.0.3) when a *neighbouring* face also
carries the pair. Be precise about what exposes the pattern to that. A face
across the **cut edge** alone does not: that is the ordinary shared-edge case,
the neighbour holds `m01` but neither `v2` nor `v3`, and the quad still gets its
three fragments. The exposure needs a **second** shared edge — a neighbour that
also carries `v2` or `v3` — which is the two-faces-share-two-edges "pillow"
configuration §7.1 shows is manifold-legal. §8 pins two such witnesses, and in
**both** the one-cut quad ends up divided into **two** fragments, not three.

Even then, "shares a second edge" is a warning, not a verdict: §8's
`quad_pentagon_shared_two_edges` pin shares two edges with a face holding `v2`
and *still* gives three fragments, because the contested connect's smallest
carrier turns out to be a fragment of the quad itself (§7.0.1). So the honest
assertion guidance is: assert three fragments freely on a quad whose *only*
shared edge is the cut edge; on anything else, derive the count from §7.0.1–
§7.0.3 rather than assuming it.

This is Euler-consistent with **5V / 7E / 3F**: the §3 edge-split adds the
midpoint vert and one edge half (`+1V / +1E`), then the two interior
connecting edges are the two face-splits (split-face-make-edge, `+2E`,
each turning one face into two), taking the lone quad to three fragments.

This is the single-cut quad case A/B tests pin with the `quad` fixture
and one selected edge (§8): 1 quad → 3 faces.

**Why *two* connecting edges, and not one.** The one-edge quad fan has two
candidate hubs — the two corners off the cut edge — and each cut vert
connects to the hub on **its own half** of the cut edge (§9.5.3.1). At
`cuts = 1` the lone midpoint sits exactly *on* the midline, so it is on
neither half and connects to **both** hubs. §5.1 is therefore not a special
case at all: it is the `N = 1` instance of the §9.5.3.1 half-split rule,
and its three fragments are that rule's `2·⌈N/2⌉ + 1` evaluated at `N = 1`.
Do **not** read this section as "the fan produces `N + 1` fragments" — at
`cuts ≥ 3` the odd-`N` median vert makes that count wrong (5 fragments at
`N = 3`, not 4). See §9.5.3.1 for the general rule and the `N = 1..5` table.
The one-edge **triangle** (§6.1) is the one that fans to a single hub, and
whose count genuinely is `N + 1` (§9.5.3.2).

**Output-slot note (§1).** This pattern marks **none** of its connecting
edges or fragment faces inner — its only contribution to `geom_inner.out`
is the rim midpoint `m01` (marked inner at insertion in §3). So in
`geom.out` this re-split face appears as the **single** re-split-marked
original face, not as three fragments.

The same "nothing inner" rule holds for the other **templates**: the three
non-default `quad_corner_type` strategies (§5.2.2 INNERVERT, §5.2.3 PATH,
§5.2.4 FAN), the three-edge quad (§5.3), and the one-edge triangle (§6.1).
It does **not** hold for the two-edge cases that reach the §7.1 fallback —
the two-**opposite**-edge quad (§5.2), the `STRAIGHT_CUT` two-adjacent
quad (§5.2.1), and the two-edge triangle (§6.2) — each of which
inner-marks its connecting **edge(s)**. Do not generalise this note from
"corner cut" to "any non-grid pattern"; the dividing line is *template vs
fallback*, not *fan vs cut*.

The **INNERVERT** strategy is the one place a non-grid pattern contributes
an inner *vert*: its interior vert `c` is born by the same
midpoint-insertion path of §3, so `c` **is** inner — while INNERVERT's
connecting edges and fragment faces stay un-marked, exactly like §5.1's.
So INNERVERT's `geom_inner.out` is `{3 verts, 0 edges, 0 faces}`: the two
rim midpoints `m01`, `m12` plus the inner vert `c` — all three of its
`ΔV = +3` verts, and none of its `+5E / +2F` of edge/face geometry —
cross-check the §5.2.2 table. Contrast the *default* `STRAIGHT_CUT` on the
same fixture, whose `geom_inner.out` is `{2 verts, 1 edge, 0 faces}`
(§1.1).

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
§5.2.2 (`INNERVERT`), §5.2.3 (`PATH`), and §5.2.4 (`FAN`). Those sections
describe one cut. §9.5.3.6 gives the three non-default strategies at any number
of cuts, with their creation order and the piece that keeps the source face's
handle.

#### 5.2.1 Adjacent edges, `STRAIGHT_CUT` (the default, implementable)

This is the default-parameter outcome for the two-adjacent-edge quad, and
the only adjacent-case strategy the core develops. It is a **single
corner cut**, not a fan or grid: exactly one connecting edge is laid down,
straight across the corner the two cut edges share.

Mechanically, `STRAIGHT_CUT` is not a *template* at all — it is the
strategy value that installs **no** adjacent-case template, so the face
falls through to the generic two-edge strip (§4.3 / §7.1). At `cuts = 1`
that strip is a single connecting cut, which is what this section
describes; at `cuts = N` it is `N` cuts and `N + 1` fragments (§9.5.3.3).
The other three strategies (§5.2.2–§5.2.4) *do* install a template and so
never reach the fallback.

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

[![Two adjacent sides of the quad have midpoints m01 and m12. STRAIGHT_CUT joins them with one edge across the corner at v1.](../assets/illustrations/subdivide-edges-quad-corner-light.webp)](../assets/illustrations/subdivide-edges-quad-corner-light.webp)

*The heavy edge from `m01` to `m12` separates the triangle at `v1`
from the pentagon containing `v3`.*

<details markdown>
<summary>Text diagram</summary>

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

</details>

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
along-that-edge lerp. There is no inner vert. The triangle and pentagon fragments
each inherit the original quad's per-face CD verbatim (the §7.2
one-source-per-fragment copy, like [`DUPLICATE.md`](DUPLICATE.md) §4); the
connecting edge `m01–m12` takes each layer's default, which is white in a
colour layer ([`../BMESH.md`](../BMESH.md) §13), and its two corners are copies
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3).

Rotation tolerance. Per §4.2 the strategy is phrased relative to the
shared corner `v1`, found by rotating the template until the cut mask
`{1,1,0,0}` (two adjacent edges cut, two uncut) lines up — not by assuming
a fixed loop index. The two cut edges' shared corner is unambiguous (only
one corner is flanked by two cut edges), so unlike the symmetric
opposite-edge mask there is no rotation tiebreak: both backends pick the
same `v1` and produce congruent fragments. The §8 canonical comparison is
tolerant of which fragment keeps the original face's identity.

**The flat-corner guard applies here (§4.3).** Because `STRAIGHT_CUT` is
the fallback and not a template, a quad whose two cut edges meet at a
~180° corner `v1` is **not re-split at all** under this strategy: the
midpoints are inserted on the rim and the face stays a flat-cornered
hexagon. The same quad under INNERVERT / PATH / FAN *is* re-split, because
those install templates and the guard never reaches them. This is the one
behaviour of §5.2.1 that is not derivable from the cut mask.

**Output-slot note (§1).** Unlike every template in §5, `STRAIGHT_CUT`
**does** mark its connecting edge inner — it is the §7.1 fallback, and the
fallback inner-marks each connect it lays (its fragment faces stay
un-marked). At `cuts = 1` that is `geom_inner.out = {2 verts, 1 edge, 0
faces}` (§1.1's third worked config); at `cuts = N` it is `{2N verts, N
edges, 0 faces}` (§9.5.3.3).

#### 5.2.2 Adjacent edges, `INNERVERT`

The only adjacent-case strategy that adds a vertex *interior* to the
quad. It begins exactly like `STRAIGHT_CUT` — one `m01` → `m12` cut
across the shared corner — then drops an inner vert onto that fresh cut
and spokes it outward.

Setup. The same post-§3 hexagon as §5.2.1, loop cycle
`v0 → m01 → v1 → m12 → v2 → v3`, shared corner `v1` between the two rim
midpoints, far corner `v3` two steps from `v1`.

Surgery, in order (each connect targeted per §7.0 — the smallest fragment
holding both endpoints; the `c → v3` spoke in particular is laid after the
corner cut has already carved the hexagon in two):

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

Step 2 is an edge split executed **in pass three**, so — exactly as in §5.4 —
this template can *raise* the corner count of any face sitting on the `m01–m12`
edge, including a **pending recorded neighbour** that step 1's connect had just
carved (§7.0.1's carrier search is not restricted to this quad). That neighbour can
get its old corner count back, and its own pattern then runs on the altered rim
(§7.0.3).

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
two-source-linear rule. The inner vert `c` is the §7.2 *two-source* blend of the
`m01–m12` edge's endpoints at `t = 0.5` (i.e. the average of `m01` and `m12`),
the rule §5.4's inner vert follows on its own bar. That cut is measured from
`m01`, the midpoint just before the shared corner in the face's loop order,
whichever corner the loop starts at and whatever order the edges are given in.
In a layer whose type does not interpolate `c` therefore copies `m01`
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1). Each
fragment inherits the original quad's per-face CD verbatim (§7.2 one-source
copy); the new interior edges take each layer's default, which is white in a
colour layer ([`../BMESH.md`](../BMESH.md) §13). The corners that a face split
adds are copies ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§8.3). The two corners that the cut at `c` adds are blended at `t = 0.5`, each
from its own face's corners at `m01` and `m12`. A layer whose type does not
interpolate copies the corner before the new one
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1).

#### 5.2.3 Adjacent edges, `PATH`

A two-cut chain with no inner vert. It lays the same `m01` → `m12`
corner cut as `STRAIGHT_CUT`, then **chains a second cut across the
remaining pentagon** to its far diagonal.

Setup. Same post-§3 hexagon, shared corner `v1`, far corner `v3`.

Surgery, in order (targeting per §7.0 — the chained cut lands on the
pentagon because that is the smallest fragment still holding both `v0` and
`v2`):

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
rule; there is no inner vert. Each
fragment copies the original quad's per-face CD (§7.2).

#### 5.2.4 Adjacent edges, `FAN`

A fan from the far corner, no inner vert. Rather than cut across the
shared corner, FAN spokes **both** rim midpoints to the far corner `v3`.

Setup. Same post-§3 hexagon, shared corner `v1`, far corner `v3` (two
steps from `v1`).

Surgery — two spokes, no shared-corner diagonal (targeting per §7.0: the
second spoke lands on the fragment the first spoke left holding both `m12`
and `v3`):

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
rule; there is no inner vert. Each fragment copies the
original quad's per-face CD (§7.2). The far corner `v3` keeps its
original attributes (it is an original corner, not a new vert) but
becomes a degree-4 hub after the fan.

### 5.3 Quad, three edges cut

Three of the four edges carry a midpoint (`m01` on `{v0,v1}`, `m12` on
`{v1,v2}`, `m23` on `{v2,v3}`; edge `{v3,v0}` uncut). The template lays
**three** connects, so the quad becomes **four** fragments (not three — see
§9.5.3.4, whose closed form gives `F = 4` at `cuts = 1`, and which pins it
against the BMOP).

The three connects are, verbatim, the three pairs

```text
   m01 — m12        (peels the v1 corner)
   m23 — m12        (peels the v2 corner)
   m01 — m23        (the strip cut against the uncut edge {v3,v0})
```

laid in that order, each targeted per §7.0. The endpoint order within each pair
is normative, not cosmetic (§7.0.1): the first-named vert is the one whose fan
is scanned for a carrier and whose loop the split retains the parent on. Note
the middle midpoint `m12` is named **second** in both of the pairs it appears
in. Note also what these pairs are **not**: no
connect goes to a *corner* of the quad. The three midpoints connect only to
each other, and the middle midpoint `m12` — the one on the edge flanked by
the two other cut edges — is the one that connects **twice**. (That "middle
run double-connects to its two flanking runs" shape is the whole of the
general template, §9.5.3.4; at `cuts = 1` each run is a single vert and the
three pairs above are what it degenerates to.)

[![One face with three edge midpoints splits into four faces. Connect m01 to m12, then m23 to m12 and finally m01 to m23.](../assets/illustrations/subdivide-edges-midpoint-triangle-light.webp)](../assets/illustrations/subdivide-edges-midpoint-triangle-light.webp)

*The heavy last edge from `m01` to `m23` separates the midpoint triangle on the right from the quad along the uncut edge `v3`–`v0`.*

<details markdown>
<summary>Text diagram</summary>

```
   v3----m23----v2
   |      |\\    |
   |      |  \\  |
   |      |    \\|
   |      |      m12          ({v3,v0} uncut. The three midpoints
   |      |    //|             connect pairwise: m01–m12, m23–m12,
   |      |  //  |             and m01–m23. No connect reaches a
   |      |//    |             corner of the quad.)
   v0----m01----v1
```

</details>

The four fragments are the two peeled corner triangles `{m01, v1, m12}` and
`{m12, v2, m23}`, the **midpoint triangle** `{m01, m12, m23}` they leave
between them, and the quad `{v0, m01, m23, v3}` against the uncut edge.
`V 7 / E 10 / F 4`, Euler-consistent: `7 − 10 + 4 = 1`.

At `cuts ≥ 2` this template keeps firing but grows a strip region against
the uncut edge and a fanned region on the middle run; the fanned region
reuses the *shape* of the §9.5.3.1 half-split rule (including its median
double-connect), so it inherits that rule's odd/even asymmetry — but its
two targets are the flanking **runs**, not corners. See §9.5.3.4 for the
surgery and the pinned counts.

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

**The pair list.** The "plus" is *not* four spokes from a pre-existing centre —
there is no centre to spoke from until the pattern makes one. The centre is born
**on the first connect**, exactly as INNERVERT's `c` is (§5.2.2), and the
remaining two connects hang off it. In order:

```text
   1.  connect  m01 — m23        (the first bar of the plus; splits the quad in two)
   2.  insert   c                (split-edge-make-vert on the m01–m23 edge just
                                  laid, at its midpoint — this is the inner vert)
   3.  connect  c   — m30        (first half of the second bar)
   4.  connect  m12 — c          (second half of the second bar)
```

Each connect is targeted per §7.0, and the endpoint order within each pair is
normative (§7.0.1) — note that `c` is named **first** in step 3 and **second** in
step 4. Step 2 creates `c` on the §3 midpoint-insertion path, so `c` is
inner-marked by the ordinary rule. Its vertex and corner layers are the
two-source blend of `m01` and `m23` (§7.2). For a float layer that equals the
average of the four corners, up to float rounding. An integer layer rounds twice,
at the rim cuts and again at `c`: corners `0, 1, 0, 0` give rim values
`m01 = 1` and `m23 = 0`, so `c` holds 1, where one average of the four corners
would give 0. Implement step 2 as an edge split.

Steps 3 and 4 are also where this pattern is exposed to §7.0's hazards: they name
`c`, a vert that did not exist when the pattern was matched, and their carriers
are *fragments* of the original quad. §8's `quad_four_cut` fixture is where a
no-carrier case has actually been hit in practice.

**Step 2 is a pass-three edge split, and that has a §7.0.3 consequence.** It adds
a flat corner to *every* face on the `m01–m23` bar — and if step 1's carrier was
not a fragment of this quad but a **pending recorded neighbour** (§7.0.1's search
ranges over the whole mesh), one of those faces is that neighbour, whose ring the
step-1 connect had just *carved*. Corner counts therefore do **not** only fall
during pass three. §5.2.2 has the same step, and §7.0.3 gives the consequence.

For `cuts = 1`, this single-inner-vert plus is the pattern `use_grid_fill`
produces; the same flag produces a genuinely finer `(N+1) × (N+1)` grid for
`cuts ≥ 2` (§9.5.1), by the same shape — lay the bars, subdivide each, then zip
the lattice. With the flag off, the fully-cut quad is not filled at any `cuts` —
it is left as a flat-cornered n-gon. With the placement options of §9 off, the
inner vert `c` lands at the average of the quad's four corners. The
A/B scaffold for the `quad`-all-four-edges case pins this plus-split (1
quad → 2×2 grid, +5 V, 4 faces) directly against the BMOP (§8).

**Output-slot note (§1).** This grid fill is one of the two patterns that
**does** mark its interior geometry inner: the inner vert(s) `c`, every
interior connecting edge, and every new fragment **face** are stamped
inner, so they all land in `geom_inner.out` (alongside the rim midpoints,
which are inner for every pattern). The cell at `v2`, the corner opposite the
pattern's first corner `v0`, keeps the original face's handle and is not
re-stamped, so `geom_inner.out`'s face count is one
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
to `geom.out`. This is a *template*, so the "nothing inner" rule applies.
It does **not** carry over to §6.2, which is the §7.1 fallback and *does*
inner-mark its corner cut.

### 6.2 Triangle, two edges cut

Two of the triangle's three edges carry a midpoint (say `m01` on `{v0,v1}`
and `m12` on `{v1,v2}`; edge `{v2,v0}` uncut). The two cut edges meet at the
**shared corner `v1`**. This is the direct triangle analogue of the
quad-adjacent `STRAIGHT_CUT` case (§5.2.1): a **single** corner cut, one
connecting edge, no inner vert and no second diagonal. Like that case, it
is not a template — the triangle has no two-edge template, so it reaches
the generic two-edge strip (§4.3 / §7.1), of which the single corner cut
is the `cuts = 1` instance. At `cuts = N` it becomes `N` cuts and `N + 1`
fragments (§9.5.3.3).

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

[![The triangle has midpoints m01 on the base and m12 on the right side. One cut from m01 to m12 separates the corner at v1.](../assets/illustrations/subdivide-edges-tri-corner-light.webp)](../assets/illustrations/subdivide-edges-tri-corner-light.webp)

*Across the heavy edge from the triangle at `v1`, the quad closes
along its fourth side, the uncut edge `v2–v0`.*

<details markdown>
<summary>Text diagram</summary>

```
        v2                      v2
       /  \                    /    \
      /   m12       ==>       /     m12     (m01 -> m12 corner cut:
     /  f   \                /     ／ |      peel the shared corner v1
    v0 - m01 - v1           v0 - m01  v1     off as a small triangle)
```

</details>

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

The §4.3 **flat-corner guard** formally applies here too (this is the
fallback, and the two cut edges always share `v1`), but it is unreachable
on a non-degenerate triangle: a triangle's corner is never straight. Only a
zero-area (collinear) triangle trips it.

**Output-slot note (§1).** This is the §7.1 fallback, not a template, so it
**does** inner-mark its connecting edge: `geom_inner.out = {2 verts, 1
edge, 0 faces}` at `cuts = 1` (the two rim midpoints plus the `m01–m12`
cut), and `{2N verts, N edges, 0 faces}` at `cuts = N` (§9.5.3.3). Its
fragment faces are *not* inner, and `geom.out` carries the one
re-split-marked original face.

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

The pair list is, in order,

```text
   m20 — m12
   m20 — m01
   m12 — m01
```

each targeted per §7.0 (and, per §7.0.1, each named first-endpoint-first — the
order within a pair is normative). The second and third in particular land on
the regions the earlier connects left behind, not on the original triangle: by
the time `m12 — m01` is laid, no face with all three midpoints on its rim
exists any more. If the first connect is refused, the other two are not laid
(§9.5.2).

This is the triangle analogue of the quad four-edge case but produces a
*flat* 4-way split with no inner vert (the centre triangle's corners are
the three midpoints). The A/B scaffold for the `tri`-all-three-edges case
pins this 1-to-4 split (1 tri → 4 tris, +3 V, 9 edges) directly against the
BMOP (§8).

**Output-slot note (§1).** This is the second grid-style fill (with §5.4)
that marks its interior geometry inner: the three connecting edges and the
new fragment **faces** are stamped inner, so they enter `geom_inner.out`
(the three rim midpoints are inner as always; there is no interior vert at
`cuts = 1`). The corner triangle at `v0`, the pattern's first corner, keeps the
original face's handle and is not re-stamped, so the missing face re-enters `geom.out` via the
per-face re-split mark. For `cuts = N` the fill builds the triangular
lattice (§9.5.2) and marks all its interior verts/edges/faces inner.

---

## 7. Connect targeting, the generic fallback, and attribute interpolation

§7.0 is **normative for every pattern in §5, §6 and §9.5** — it is where the
pair lists those sections give are turned into actual face-splits. It lives
here, rather than ahead of §5, only because §7.1 (the fallback) is the one
re-split path that *departs* from it, and the two are best read together.

### 7.0 How a template lays a connect

Every template in §5, §6 and §9.5 is expressed as a list of vertex **pairs**
to connect; the surgery underneath each pair is one face-split
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8). But the
pairs are named against the face's *pre-split* corner ring, while the splits
happen one after another and progressively carve that face up. So a connect
cannot simply target "the face": by the time the third pair is laid, the
original face has already become several fragments, and only one of them
still has both endpoints on its rim.

> **Connect targeting.** A connect between two verts is applied to the face
> with the **fewest corners** among those that carry *both* verts in their
> loop cycle. If no face carries both, the connect is a **no-op** — no edge
> is created and no fragment is split.

That is the *carrier selection* half of the primitive, and on its own it is
**not a sufficient specification**. A nominated connect can still evaporate
even when a carrier is found, and a nominated connect can fail to be
nominated at all. The three subsections below give the complete rule:

- **§7.0.1** — how the carrier is chosen (and what the choice deliberately
  ignores).
- **§7.0.2** — the **precondition** the chosen carrier must satisfy for the
  split to happen at all: it must hold the two endpoints **non-adjacent**.
  Fail it and the connect is silently dropped — with *no* retry on a larger
  carrier.
- **§7.0.3** — why a template's pair list must be **re-derived at apply
  time** from the face it is anchored to, and what happens when that face
  has been carved out from under it by *another* face's connect.

Every template's fragment count in §5, §6 and §9.5 — §5.1's "three
fragments", §6.1's `N + 1`, the grids — is stated on the assumption that
all of the template's connects survive §7.0.2 and §7.0.3. When they don't,
the face comes out with fewer fragments, or none at all, and that is
correct behaviour, not a failure to reproduce.

The §7.1 fallback below is the one re-split path that does **not** go through
this primitive: it splits the parent face directly and carries its own
(different, and stricter) precondition instead.

#### 7.0.1 Carrier selection: fewest corners, first minimum, adjacency-blind

The search is a scan over the faces around **one** of the pair's endpoints —
the **first-named** one — keeping the best carrier seen so far:

```rust
/// The carrier, with the corner at `first` and the corner at `second` that the
/// split is given (§7.0.2).
fn select_carrier(first: VertKey, second: VertKey) -> Option<(FaceKey, LoopKey, LoopKey)> {
    let mut best = None;
    // `corner_fan` is the loops-of-vert fan of RADIAL_EDGE_STRUCTURE.md §6.5: the
    // corners at `first`, in the corner-edge order that section gives. See "The
    // fan-walk order" below for the order, which the result depends on.
    for corner_a in corner_fan(first) {
        let face = face_of(corner_a);
        let strictly_smaller = match best {
            None => true,
            Some((carrier, _, _)) => corner_count(face) < corner_count(carrier),
        };
        if strictly_smaller {
            // Searches from the face's first corner, in loop order.
            if let Some(corner_b) = first_corner_at(face, second) {
                best = Some((face, corner_a, corner_b));
            }
        }
    }
    best
}
```

A face that visits `first` twice comes up twice, once for each of its corners there.
That changes nothing about which face is chosen. By the second time, the best carrier
so far has no more corners than this face, so the face does not replace it. It does decide which corner the split
starts from (§7.0.2).

**Which endpoint is "first" is normative.** Every pair list in §5, §6 and §9.5
is written as an *ordered* pair, and the order carries two consequences, so do
not normalise it away:

- the **first-named** vert is the one whose face fan is scanned — hence whose
  fan order breaks ties (below);
- the first-named vert's loop is the one handed to the face-split as `l_a`,
  which decides **which fragment keeps the parent's identity**
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3, and
  §7.0.3(b) below, where it is what shrinks a pending face rather than
  replacing it).

There is **no rule** that the first-named vert is a cut vert. It usually is,
but §5.2.3's PATH chains a connect between two original rim corners
(`v0 — v2`, no cut vert at all), §5.2.2's INNERVERT and §5.4's grid fill both
name a freshly-made *interior* vert first (`c — v3`, `c — m30`), and §5.4's
last connect names the interior vert **second** (`m12 — c`). Read the pair list
literally; it is the specification.

**The fan-walk order.** This is the part of the contract it is tempting to
treat as an internal detail. It is not: ties are reachable (two distinct faces
of equal corner count can both hold a pair — §8's `quad_quad_shared_two_edges`
pin), the strict `<` comparison means a tie goes to whichever tied face the fan
yields **first**, and the two choices produce *different meshes* (§7.0.3, and
§8's bullet on that fixture). So the fan order must be reproduced, not merely
respected.

The order itself is not this operator's invention — it is the standard
loops-of-vert fan, specified in full in
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5. Restated here
in the form the carrier search consumes it, because the search reads the fan to
its **end**, not just its head:

> **Corner-edge-major, radial-minor, and once per corner.** Each time a face visits the
> scanned vertex `v` it has two edges there but only one **corner** (the loop
> whose `vert` is `v`), and that corner sits on exactly one of the two: the edge
> the face traverses *away* from `v` — its **corner edge** at `v` (§6.5). The fan
> groups faces by corner edge:
>
> - the fan's **first face** is the face of the **radial entry** loop on the first
>   non-wire edge reached by walking `v`'s disk forward from its **disk anchor**
>   (first-attached edge) — its corner at `v`, reached by stepping one corner
>   forward along the face if that entry loop sits at the far endpoint. The pick is
>   the **entry** (§6.2), *not* "the last-attached face": those coincide only on a
>   radial cycle that has never had a loop removed, and subdivide reads fans on
>   edges whose radials the split has just rebuilt (§8.1), so the coincidence
>   cannot be relied on here;
> - the walk then proceeds **by corner edge in disk order, starting at that first
>   face's corner edge** — which is *not* in general the edge the seed walk
>   landed on — and within each corner edge, by that edge's **radial order**;
> - each incident face is yielded once per corner it has at `v`, not once per
>   (face, incident-edge) pair. That is once, unless the face visits `v` more than
>   once.

Two ways to get this wrong, both of which change the tie-break:

- **Yielding each face twice.** A walk phrased as "for each incident edge of `v`
  in disk order, for each face on that edge in radial order" visits every face
  **twice** — once at its corner edge and once at the edge it *arrives* on. That
  is not this fan. Nor is de-duplicating such a walk by first occurrence: the
  duplicate visits are harmless to the *strict* `<` comparison (a face compared
  twice never displaces itself), but the **order** is still wrong, because that
  walk can surface a face at its arrival edge — a position the real fan never
  yields it at.
- **Starting the group sequence at the seed edge.** The seed's corner-adjust step
  can move the first loop onto the first face's *other* edge at `v`; the group
  order starts *there*, and the seed edge's own group is reached last, on the
  wrap.

On a consistently wound manifold vertex each edge at `v` is the corner edge of
exactly one of its two faces, so the groups are singletons and the fan reduces to
"one face per edge, in disk order from the first face's corner edge".

**Where the two readings coincide, and where they part.** They coincide at a
scanned vertex of **valence 2 with two incident faces** — the cut midpoint of a
manifold interior edge, whose two edges are the two halves of the split edge and
whose two faces occupy both of them. Both readings then start at the same face
(the seed edge's radial-entry face) and have only one other face to yield. Every
contested-carrier endpoint in the §8 fixtures is such a midpoint, which is why
nothing there separates the readings and why the §7.0.2 / §7.0.3 witnesses below
are unaffected by this correction.

They can part as soon as the scanned vertex carries **three or more incident
faces**, because then the group sequence and the arrival-edge visits genuinely
diverge. Templates whose pair lists name such a vertex **first** are the exposure:
§5.2.3's last connect names the original corner `v0`, whose
valence is whatever the surrounding mesh gives it (2 on an isolated quad, 4 in a
grid), and §5.2.2's / §5.4's `c` becomes a 4-valent hub once its second bar lands.
A fixture that contests a carrier at one of those — rather than at a valence-2
midpoint — is the pin this rule still wants.

What §6.5 cannot tell you on its own is what those two entry pointers look like
at the moment this operator reads them, because by then the vertex being scanned
is usually one this operator *created* half a pass ago. §6.5 flags this
explicitly ("an operator that mutates topology before reading the fan must
account for the re-seat"), and RADIAL_EDGE_STRUCTURE.md §8.1 ("Cycle entries the
split leaves behind") supplies the missing piece. Composed for a fresh
midpoint `m` on a cut edge `e`:

> **The first face in a fresh midpoint's fan is the face that heads the retained
> half's radial cycle** — the face whose loop is that edge's current radial
> **entry**, i.e. the face the *preceding* split's radial rebuild processed last.
>
> Why: `m`'s **disk anchor** is the *retained* half of `e` (the half toward the
> endpoint in `e`'s *second* slot — §3.1), because the split attaches that half
> to `m`'s empty disk before the fresh half exists. So the fan's disk walk
> starts there — and within that edge, the radial walk starts at its **radial
> entry**, which the split has just re-seated onto the loop of the face its
> radial rebuild processed *last*.
>
> **The shortcut, and its scope.** For an edge's **first** cut, the retained
> half's pre-split radial cycle is still in *original attachment* order, so
> "processed last" resolves to the face attached to `e` **first**. So:
>
> - *first cut of `e`* → the fan's first face is the face attached to `e` first;
> - *later cuts of the same `e`* → **not** that face in general. §8.1's rebuild
>   leaves the retained handle's forward radial order **reversed** relative to
>   attachment, and multi-cut (§6) re-splits that same retained handle `cuts`
>   times, so the entry **alternates** with each cut: the 2nd midpoint's
>   fan-first face is the face attached *second*, the 3rd's is the first again,
>   and so on.
>
> Only the first form is pinned by the §8 fixtures (every contested-carrier
> fixture there uses `cuts = 1`). Do **not** hard-code it: an implementation
> that walks the real disk and radial cycles gets both forms for free, and one
> that hard-codes "face attached first" diverges at `cuts >= 2` on any contested
> carrier.

For the two witnesses below, `cuts = 1` and "attached first" is simply "built
first" — the fixture's face 0. That is the whole of the tie-break at those
fixtures, and it is derivable, not folklore; it is also what the A/B pin on
`quad_quad_shared_two_edges` independently confirms.

Three properties of the scan are load-bearing, and each is separately
observable:

1. **The candidate set is the whole mesh, not the dispatched face.** Any face
   holding both endpoints competes, including a *neighbouring* face that was
   never part of this template. This is what makes the cross-face effects of
   §7.0.3 possible at all.
2. **The comparison is strict, so ties go to the first minimum** — the smallest
   carrier the fan yields *first*, under the order just given. A carrier of
   *equal* size found later never displaces the incumbent.
3. **The scan is blind to whether the carrier can actually be split.** It
   never rejects a carrier for holding the two endpoints adjacently, and it
   never falls back to the next-smallest carrier. Splittability is checked
   *afterwards*, by §7.0.2, and a failure there is terminal for that connect.

Property (3) is the one an implementation is most tempted to "fix". Don't: a
carrier search that skipped adjacent-holding faces would pick a larger,
splittable face and lay an edge BMesh does not lay.

Across faces, selection is a **heuristic, not a theorem**. When several
*distinct* faces carry the pair, the rule just takes the smallest, with no
appeal to convexity, orientation, or to which face the template was dispatched
for — and that state **is reachable on manifold input**. It needs only a
neighbouring face that carries both endpoints of a connect, which happens as
soon as two faces share *two* edges (§7.1.1 spells out why that is
manifold-legal).

Work §7.1.1's own quad-and-pentagon shape — quad `(a, b, c, d)`, pentagon
`(a, b, c, e, f)`, sharing `{a,b}` and `{b,c}` — and cut **only** the shared
edge `{a,b}`, giving `m_ab`. The quad takes the §5.1 one-edge template, whose
ring is now `(a, m_ab, b, c, d)` and whose pair list is therefore

```text
   m_ab — d       (first)
   m_ab — c       (second)
```

Both connects have to be tracked, because they behave differently:

- **`m_ab — d` is uncontested.** The pentagon does not hold `d`. Only the quad
  carries the pair, so the quad is the carrier: its 5-ring splits into the
  4-corner fragment `{m_ab, b, c, d}` — which keeps the quad's identity, per
  §7.0.3(b) — and the new triangle `{d, a, m_ab}`.
- **`m_ab — c` is contested, and by then the quad is gone.** The carriers are
  the 6-corner pentagon (which does hold both `m_ab` and `c`) and the **4-corner
  fragment** the *first* connect just made. 4 < 6, so the fragment wins, and the
  second connect splits *it*, not the pentagon, giving `{m_ab, b, c}` and
  `{c, d, m_ab}`.

Two lessons, and the second is the one §7.0 exists to teach. First, the template
does land where it "meant" to — but only by an accident of corner count, not by
any preference for the dispatched face. Second, **the carrier was never the
dispatched face at all**: it was a *fragment* of it, a face that did not exist
when the pattern was matched. That is why the pair list cannot be resolved
against the face it was matched on (§7.0.3), and why "the quad beats the
pentagon" is the wrong mental model — the right one is "the 4-corner fragment
beats the pentagon".

Reproduce the rule as stated; do not "improve" it by preferring the dispatched
face, and do not assume the ambiguity cannot arise. §8 pins this exact
configuration (`quad_pentagon_shared_two_edges`, one shared edge cut →
V 7 / E 10 / F 4).

#### 7.0.2 The precondition: the carrier must hold the endpoints non-adjacent

The face-split primitive
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8) can only
divide a face along a **diagonal**: the two corners it is given must not be
consecutive in the carrier's loop cycle. If they are, the "split" would carve
off a two-corner region — a degenerate 2-gon — and the primitive refuses.

> **Adjacent-endpoints no-op.** Before a connect is laid, the two endpoints
> are located as corners of the selected carrier. If those two corners are
> **consecutive** in the carrier's loop cycle, in either direction, the split is
> **refused**. It creates nothing: no edge, no fragment, no output-slot entry, and
> no error. The connect is silently dropped.

So there are exactly **two** ways a nominated connect evaporates:

- **No carrier.** No face at all holds both endpoints (§7.0's headline rule).
- **Unsplittable carrier.** The fewest-corners carrier holds them adjacent —
  *even when a larger carrier exists that would have been splittable*. There
  is no retry. §7.0.1's property (3) is what makes this reachable: selection
  picked the carrier before anyone asked whether it could be split.

Both are silent no-ops. An implementation must **not** panic, assert, or
return an error here, and must **not** mint the 2-gon. (Blender's own debug
builds do trip an internal consistency check on the adjacent case — it is
treated there as a "cannot happen" — but the shipped behaviour is the
well-defined drop above, and the case *does* happen on ordinary manifold
input, so the drop is what a parity implementation must reproduce.) The one-edge
fans, the `PATH` and `FAN` strategies and the three-edge quad ignore a refused
connect. The fills are covered in §9.5.1 and §9.5.2.

`INNERVERT` treats its three connects differently (names as in §9.5.3.6):

| Connect not laid | What BMesh does |
|---|---|
| `c_{i+1} — c_i` | Skips it. `c_i` is the inner vert the next connect starts from, and the pattern goes on. |
| `c_1 — v3` | Skips it. This is the last connect. |
| `p_i — q_{N+1−i}` | Crashes: it goes on to cut the edge that was not laid. |

These come from runs on two faces that share two edges (§7.0.3 lists them). A refused
`c_{i+1} — c_i` occurred in 911 runs, and in 591 of them ending the pattern there
would have given another mesh. `p_i — q_{N+1−i}` was refused in 538 runs, all of which
crashed, so there is no result to match. It crashes in the same way when no face
carries that pair. This guide's choice for both cases is to end
the pattern: make no `c_i` and lay nothing more.

**A carrier that visits an endpoint twice.** The endpoint then has two corners on
the carrier, and the split needs one of them:

- for the **first-named** vert, the corner at which the carrier search (§7.0.1) first
  met the carrier: of the carrier's corners at that vert, the earliest in the vert's
  fan ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5);
- for the **second-named** vert, its first corner in the carrier's loop order, counted
  from the carrier's first corner as it is now. Face splits can move that corner
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3, "First loops").

The refusal tests these two corners only. If they are neighbours the connect is
dropped, even when the vert's other corner is not a neighbour. If they are not, the
connect is laid, even when the other corner is. In that case the carrier already has a
perimeter edge between the two verts, and the new edge is parallel to it.

A template's position (§7.0.3) gives the connect a vert, not a corner. The split can
therefore land on the other visit to that vert.

Take the quad `(a, b, a, c)` with four edges of its own, and cut the side from `b` to
the second `a` at `m`. The rim is `a, b, m, a, c`. The one-edge pattern (§5.1) nominates
`m — a`, then `m — c`. The search for `a` starts at the face's first corner:

| First corner of the face | Corner found for `a` | `m — a` | Result |
|---|---|---|---|
| the `a` before `b`, or `c` | the one before `b` | laid, beside the perimeter edge from `m` to the other `a` | V 4 / E 7 / F 3 |
| `b`, or the `a` after `m` | the one after `m` | dropped | V 4 / E 6 / F 2 |

`m — c` is laid in all four cases.

The first-named vert is usually one this call made, and a face visits that once unless
it uses the cut edge twice. It is an original corner in two cases on a rim no fill has
altered:

- `PATH`'s last connect (§5.2.3, §9.5.3.6) always starts at one.
- Any pattern can start at one when the rim visits its anchor vert twice. §7.0.3 counts
  positions from the anchor's first visit, which need not be the visit the pattern was
  matched at. On `(a, b, a, c)`, starting at the `a` before `b`, cut the side from the
  second `a` to `c` at `m`. The positions hold `b, a, m, c, a`, so the one-edge pattern
  joins `b — c` and `b — m`.

`PATH` shows the rule for the first-named vert. Take the quad
`(a, v1, v2, v3)`, cut once on each side of `v1`, beside an uncut pentagon that visits
`a` twice. After the first connect the quad's piece `(a, p_1, q_1, v2, v3)` has five
corners too, so the pentagon is the carrier of `a — v2` if the fan of `a` meets it
first. Suppose it does so at the pentagon's second `a`:

| Pentagon | `a — v2` from the second `a` | Result |
|---|---|---|
| `(a, x, a, y, v2)` | laid; the first `a` is next to `v2` | V 8 / E 13 / F 4 |
| `(a, x, a, v2, y)` | dropped; the first `a` is not next to `v2` | V 8 / E 12 / F 3 |

BMesh gave the mesh of these rules in every run that ended. On the quad `(a, b, a, c)`,
with one or two cuts, every set of cut sides, every first corner and, for two adjacent
sides, every corner type, 204 of 216 runs ended. Four of the others are `INNERVERT` at
two cuts, where no face carries `p_1 — q_2`. The other eight connect a vert to itself, as
below. Taking the last corner for the second-named vert would change 40 of the 204.
Refusing whenever a neighbour of either corner is at the other vert would change 12. In
1500 runs of `PATH` beside a quad or pentagon that visits one end of the last connect
twice, taking the first-named vert's first corner in loop order would change 186.

A connect can name one vert twice. `PATH`'s last connect does on `(a, b, a, c)` when both
sides at `b` are cut and the `a` before `b` is the face's first visit to `a`, and
likewise at `c`. BMesh has no defined result there: none of those eight runs returned.
Laying nothing is this guide's choice.

**Worked witness — the smallest one.** A quad `(v0, v1, v2, v3)` and a
triangle `(v1, v0, v2)` sharing the two edges `{v0,v1}` and `{v1,v2}` (the
"pillow corner" configuration of §7.1: `v1` has valence 2, and the mesh is
edge- and vertex-manifold throughout). The quad is **face 0**, the triangle
face 1. Cut **only** the shared edge `{v0,v1}`, giving the midpoint `m01`
(§8's fixture `quad_triangle_shared_two_edges` names it the same way — one
midpoint, named for the edge `{v0,v1}` it came from).

Get the *shape* right before the surgery, because it is counter-intuitive. The
two faces form a disk whose **outer boundary** is the triangle `v0 – v2 – v3`
(the quad's two private edges `{v2,v3}`, `{v3,v0}` and the triangle's private
edge `{v0,v2}`). The two shared edges run through the **interior** as the chain
`v0 – m01 – v1 – v2`, and the two faces are the regions either side of it. So the
*triangle* is the sliver between the chain and the boundary edge `{v0,v2}`, and
the *quad* is everything between the chain and `v2 – v3 – v0`. `v1` is an
interior vertex of valence 2 — its only two edges are the chain's.

```text
   the disk, after the §3 cut               the three nominated connects

              v3                        m01 — v3   runs up through the QUAD.
             /  \                                  Laid (by the quad, applied
            /    \                                 second). Splits it into
           /      \                                {v0, m01, v3} and
          /  QUAD  \                               {m01, v1, v2, v3}.
         /          \
        /  m01 --- v1 \                 m01 — v2   runs across the TRI.
       /  /   TRI   \  \                           Laid (by the triangle,
      v0 ------------- v2                          applied first). Splits it
                                                   into {m01, v0, v2} and
   the five segments are: v0–v3,                   {v1, m01, v2}.
   v3–v2 (the quad's private
   edges), v0–v2 (the triangle's     m01 — v2   nominated a SECOND time, by
   private edge, drawn once, the                the quad. DROPPED — see below.
   bottom line), and the interior
   chain v0–m01–v1–v2 (the two
   halves of the cut shared edge,
   plus the shared edge {v1,v2}).

   TRI  = (v1, m01, v0, v2)      [4-ring]
   QUAD = (v0, m01, v1, v2, v3)  [5-ring]
```

Both faces have `cut_count = 1`. The triangle takes §6.1 and nominates the
single pair `m01 — v2`; the quad takes §5.1 and nominates `m01 — v3` then
`m01 — v2`. The **triangle applies first** — pass three is the reverse of the
mesh face order (§4.4, §7.0.3(a)), and the triangle is face 1. That matters:
V/E/F would come out the same either way, but the *fragment set* would not.
Three nominations, **two** connects laid:

- the triangle's `m01 — v2` splits the 4-ring `(v1, m01, v0, v2)` into
  `{m01, v0, v2}` and `{v1, m01, v2}`;
- the quad's `m01 — v3` splits the 5-ring `(v0, m01, v1, v2, v3)` into
  `{v0, m01, v3}` and `{m01, v1, v2, v3}`;
- the quad's `m01 — v2` finds carriers `{m01, v1, v2, v3}` (4 corners) *and*
  both 3-corner triangles the first connect just made. Fewest corners picks a
  triangle — and in it, `m01` and `v2` are **adjacent**, joined by the very edge
  the triangle's connect laid. Precondition fails. **Dropped.**

Result: **V 5 / E 8 / F 4** — one rim midpoint, `{v0,v1}` halved, two connects,
one dropped, and no 2-gon anywhere. Note what this fixture is *not*: the pair
`(m01, v2)` is not un-carried, and the carrier the template "meant" (the
4-corner fragment) is perfectly splittable along it. The connect dies purely
because a *smaller* carrier exists and that smaller carrier is unsplittable.

This is also the project's **2-gon witness**: the drop here is forced by
*adjacency alone*, with no other rule in play, so an implementation that mints
the degenerate two-corner face instead of dropping is caught right here (§8).

**Output slots.** Both faces were *recorded* in pass one, so **both** carry the
re-split mark and both appear in `geom.out` — the drop of one connect does not
un-mark anything (§1). The dropped connect itself contributes nothing to any
slot: no edge was created, so there is nothing to mark.

(`m01` here is the same vert §8's fixture bullets call `m01`, and the same one
§7.0.3's witness — a different fixture, same shape and same cut — also calls
`m01`. The guide uses one name for one midpoint throughout.)

#### 7.0.3 A template is bound to its face, and its face can be carved away

The remaining behaviour cannot be explained by targeting a *pair*; it comes
from **when** and **against what** the pair list is produced. §4.4's three
passes are the whole story, and the split between them matters:

1. **Pass one — dispatch scan.** Walk the mesh's faces once, *before* any edge
   is cut, and for each face the dispatcher records, store the four things §4.4
   lists: the matched **pattern**, the **face** itself, its **cut count**, and —
   for a template face — an **anchor corner**, the corner the matched rotation starts at (§4.2), which is a *pre-cut* rim
   corner, chosen so that it survives the §3 edge splits intact. (A fallback
   face has no anchor; §7.1.) The pair list is **not** recorded here. (It
   *could* not be: the pairs name midpoints, and at this moment no midpoint
   exists.)
2. **Pass two — edge splits.** §3 runs, inserting every midpoint.
3. **Pass three — apply.** Walk the recorded faces and run each pattern. The
   pair list is built *now*, by reading the face's **current** loop cycle and
   rotating it so that the corner *following* the anchor is index 0 (that
   corner is the first cut vert of the matched cut edge, which is why the
   anchor is placed just before the cut run). The pattern then takes each vert it
   names from a fixed position on the ring that exists at this moment. The table
   in (b) gives the positions.

The tempting implementation — and the one a Rust port reaches for, because it
frees the pass-three walk from re-deriving anything — is to build each face's
pair list **once the cuts are in** (i.e. after pass two, before the apply pass
starts) and then just replay the recorded pairs. Call that the **snapshot**
implementation. It is well-defined, it is not what happens, and it produces a
different mesh; the witness below is where it parts company. Note the contrast
is *not* "snapshot at dispatch" — no implementation could snapshot pairs in
pass one, since the verts they name do not exist yet. It is **snapshot after
the cuts** versus **re-derive per face at apply time**.

Two consequences, both observable.

**(a) The apply pass runs in the *reverse* of the dispatch order.** The
recorded faces are consumed last-in-first-out: the face dispatched *last* is
re-split *first*. This is not a cosmetic detail — because one face's connects
can split another face (§7.0.1 property 1), the order changes which face is
whole when a given connect is targeted, and hence changes the output mesh.
Pin it: on §8's `quad_quad_shared_two_edges` fixture, the forward order and
the reverse order give genuinely different meshes (E 10 / F 5 vs E 9 / F 4).
A parity implementation must dispatch in mesh face order and apply in the
reverse of it.

**(b) A pending face's handle can be carved out from under it.** Because the
carrier search ranges over the whole mesh, the connect of a face applied
*early* can select, and split, a face whose own template is still pending. The
face-split retains the parent face on the side running from the connect's
**first** endpoint forward to its second
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3), so the
victim face does not disappear — it *shrinks*, becoming one fragment of
itself, while its other fragment is a new face. The pending record still
points at it, but the ring it points at is no longer the ring the pattern was
matched against, and the anchor corner may not even be on it any more.

> **Abandonment.** When a template face's turn comes, number the corners of its rim
> as it is now, in loop order from 0.
>
> - **Anchor on the rim:** position 0 is the corner after the anchor. On a rim that
>   visits the anchor vert twice, use the first visit in the face's corner order, even
>   if the pattern was matched at the other one.
> - **Anchor off the rim:** position 0 is the face's first corner itself. Edge splits
>   leave a face's first corner alone and face splits can move it
>   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1, §8.3).
>
> The pattern is the one pass one recorded. It takes each vert it names from the
> position in the table below, whatever vert is there now. Do not match the pattern
> again, and do not look for the cut verts.
>
> - **Every position its connects use is on the rim:** run the pattern.
> - **One of them is missing:** lay nothing at all. BMesh has no defined result here,
>   and skipping the whole face is this guide's choice.

**Positions.** The names are those of each pattern's own section, with `N` = `cuts` and
`i` from 1 to `N` unless a range is given. The formulas hold at every `N ≥ 1`. At one
cut, `m01` is `m_1`, `p_1` or `a_1`, `m12` is `q_1` or `b_1`, and `m23` is `c_1`. In
the fills at one cut, `m01`, `m12`, `m23` and `m30` are `g[1][0]`, `g[2][1]`, `g[1][2]`
and `g[0][1]`, and `m01`, `m12` and `m20` are `t[2][1]`, `t[1][1]` and `t[1][0]`.

| Pattern | Position of each vert | Highest used | Corners needed | Corners after pass two |
|---|---|---|---|---|
| One-edge triangle (§6.1, §9.5.3.2) | `m_i = i−1`, `v1 = N`, `v2 = N+1`, `v0 = N+2` | `N+1`, `v2` | `N+2` | `N+3` |
| One-edge quad (§5.1, §9.5.3.1) | `m_i = i−1`, `v1 = N`, `v2 = N+1`, `v3 = N+2`, `v0 = N+3` | `N+2`, `v3` | `N+3` | `N+4` |
| `INNERVERT`, `FAN` (§9.5.3.6) | `p_i = i−1`, `v1 = N`, `q_i = N+i`, `v2 = 2N+1`, `v3 = 2N+2`, `v0 = 2N+3` | `2N+2`, `v3` | `2N+3` | `2N+4` |
| `PATH` (§9.5.3.6) | as `INNERVERT` | `2N+3`, `v0` | `2N+4` | `2N+4` |
| Three-edge quad (§5.3, §9.5.3.4) | `a_i = i−1`, `v1 = N`, `b_i = N+i`, `v2 = 2N+1`, `c_i = 2N+1+i`, `v3 = 3N+2`, `v0 = 3N+3` | `3N+1`, `c_N` | `3N+2` | `3N+4` |
| Quad fill (§5.4, §9.5.1) | `g[i][0] = i−1` for `1 ≤ i ≤ N+1`; `g[N+1][j] = N+j`, `g[i][N+1] = 3N+2−i` and `g[0][j] = 4N+3−j`, each from 0 to `N+1`. So `c1 = N`, `c2 = 2N+1`, `c3 = 3N+2`, `c0 = 4N+3` | `4N+2`, `g[0][1]` | `4N+3` | `4N+4` |
| Triangle fill (§6.3, §9.5.2) | `t[N+1][j] = j−1` for `1 ≤ j ≤ N+1`; `t[i][i] = 2N+1−i` for `0 ≤ i ≤ N+1`; `t[i][0] = 2N+1+i` for `0 ≤ i ≤ N+1`. So `c1 = N`, `c2 = 2N+1`, `c0 = 3N+2` | `3N+1`, `t[N][0]` | `3N+2` | `3N+3` |

"Highest used" is the highest position a connect names, and it is the same expression
for odd and even `N`: the one-edge quad always joins `m_1` to `v3`, and the three-edge
quad always joins `a_1` to `c_N`. The three-edge quad and both fills name no corner of
the source face in any connect.

A name means its position and nothing more. On a rim one corner short with the anchor
still on it, the anchor is the last corner, one place below the position of `v0` or
`c0`. For the one-edge quad, `INNERVERT` and `FAN` that is the position of `v3`.

If the rim has more corners than pass two left, the pattern runs on the first
positions and ignores the rest. This comes from how the positions are read. No run
below reached it.

Pass two leaves a recorded face with

```text
    expected_len  =  pre_len  +  cuts × cut_count
```

corners, where `pre_len` is the pre-cut corner count and `cut_count` the number of the
face's edges that are input edges (§4.4). Use the true count, not one the flat-corner
guard has zeroed. A template face no neighbour altered therefore has every position.

**What BMesh does.** It has no test for an altered face. It copies the rim into a table
by position and runs the pattern on the table, which is not cleared between faces. A
missing position reads whatever an earlier face left there. The result can join those
verts, crash, or not return, so there is nothing to match. An A/B difference is a finding
about the reference only when a position is missing. On any other altered rim of a
template face it is a bug in the implementation. The exceptions are the refusals of
§7.0.2, §9.5.1 and §9.5.2 for which BMesh has no defined result. A strip face has
its own rule (§7.1).

**A carved face can get its corner count back.** A face-split leaves a face with fewer
corners, but an edge split adds a corner to every face on the edge. `INNERVERT` cuts
the edge it has just laid (§5.2.2). Suppose that edge was laid across a pending
neighbour. If the neighbour's handle stays on the side away from the shared corner
`v1`, as it does when the two faces are wound consistently, the neighbour loses `v1`
and gains `c` in its place. If the handle stays on the side at `v1`, the neighbour is
left with that small piece and is shorter.

Take the two quads `A = (v0, v1, v2, v3)` and `B = (v1, v0, v4, v2)`, built in that
order. Cut both shared edges under `INNERVERT` at `N = 2`. Name the cuts as `A` runs:
`p_1, p_2` on `v0–v1` and `q_1, q_2` on `v1–v2`.

1. `B` is applied first. Its first connect `q_1 — p_2` is held by both octagons, and
   the tie goes to `A`. That takes `v1` off `A`. The cut at `b_2` brings `A` back to
   eight corners: `(v0, p_1, p_2, b_2, q_1, q_2, v2, v3)`.
2. `B` joins `q_2 — p_1` across itself and cuts that edge at `b_1`. No face holds both
   `b_2` and `b_1`, so that connect is refused (§7.0.2). `b_1 — v4` is laid.
3. `A` has the expected eight corners, so its pattern runs. It joins `p_2 — q_1`, cut
   at `a_2`, and `p_1 — q_2`, cut at `a_1`. The first lands on the piece step 1 took
   off `A`, the second on `B`'s piece at `v1`. `a_2 — a_1` and `a_1 — v3` are refused.

The result is **V 13 / E 19 / F 7**:

```text
   {v0, p_1, p_2, b_2, q_1, q_2, v2, v3}      A's handle
   {v1, p_2, p_1, a_1, q_2, q_1}
   {v1, q_1, a_2, p_2}      {p_2, a_2, q_1, b_2}      {p_1, b_1, q_2, a_1}
   {v0, v4, b_1, p_1}       {v2, q_2, b_1, v4}
```

Abandoning `A` would give V 11 / E 15 / F 5. The same two quads give V 9 / E 12 / F 4
at one cut and V 17 / E 27 / F 11 at three.

**A shorter rim can have every position it needs.** Take the quads
`A = (v0, v1, v2, v3)` and `B = (v4, v2, v1, v0)`, built in that order. Use `FAN` with
one cut, and cut `v0–v1` at `p_1`, `v1–v2` at `q_1`, and `B`'s own edge `v0–v4` at `r`.

1. `B` has three cut edges and is applied first. Its first connect is `q_1 — p_1`. `A`
   has six corners and `B` seven, so it splits `A`, which keeps
   `(v0, p_1, q_1, v2, v3)`.
2. `B`'s other two connects, `r — p_1` and `q_1 — r`, split `B`.
3. `A` now has five corners, one short. Positions 0 to 4 hold `p_1`, `q_1`, `v2`, `v3`
   and `v0`. `FAN` at one cut uses 0, 2 and 4, so the pattern runs. It joins position
   0 to 4, which is `p_1 — v0`: refused, because those two are adjacent (§7.0.2). Then
   it joins position 2 to 4, which is `v2 — v0`, and that is laid.

The result is **V 8 / E 13 / F 6**:

```text
   {v0, v2, v3}             A's handle
   {v1, p_1, r, q_1}        B's handle
   {v1, q_1, p_1}      {v0, r, p_1}      {v2, q_1, r, v4}      {v0, p_1, q_1, v2}
```

Skipping `A` would give V 8 / E 12 / F 5. Looking up `p_1`, `q_1` and `v3` on the rim
would lay `p_1 — v3` and `q_1 — v3` and give V 8 / E 14 / F 7.

**The runs.** 24 080 runs on two quads, or a quad and a triangle, that share two
edges: one to three cuts, every corner type, both face orders and windings, all first
corners, and in part of them other edges cut too. Every run that ended matches a model
that reads the rim by position from the table, old entries included. That comparison
accepted either of two tied carriers, so it does not test §7.0.1's tie-break. The
counts below take the carrier §7.0.1 gives.

| Rim at the face's turn | Runs | BMesh |
|---|---|---|
| back at `expected_len`, template | 842 | ran the pattern in every one |
| back at `expected_len`, strip (§7.1) | 120 | laid nothing: §7.1.1 dropped every pair |
| shorter, every position used is there | 682 | ran the pattern in 488: 377 three-edge quads, 66 `FAN`, 45 `INNERVERT`. Crashed in 194, all triangle fills |
| shorter, a position missing | 3879 | laid nothing in 1063, laid other connects in 2036, crashed or did not return in 780 |
| shorter, strip (§7.1) | 2351 | laid nothing in 1715, laid connects in 204, crashed in 432 |
| longer | 0 | – |

The 842 are the second of two quads under `INNERVERT` (832, at one, two and three
cuts), and a fully cut triangle after an `INNERVERT` quad (10, at one cut). In three of
the ten the anchor was off the ring. No fill (§5.4, §6.3, §9.5.1, §9.5.2) gave an
altered neighbour its corner count back, also with quads that share opposite edges.

The 194 triangle fills were one corner short, so only the position of `c0` was
missing. No connect names `c0`. A zigzag connect was refused in every one of them, and
BMesh has no defined result for that. Run the fill and skip each refused zigzag
connect, which is this guide's choice (§9.5.2).

The **snapshot** implementation diverges on these inputs because it replays the verts
the whole rim held. The pattern takes the verts that are there now.

**Worked witness — the carved-away template.** Two quads, `A = (v0, v1, v2,
v3)` and `B = (v1, v0, v4, v2)`, sharing the two edges `{v0,v1}` and
`{v1,v2}` — the same pillow-corner shape as §7.0.2, with the triangle
replaced by a second quad so that the two faces are the *same size*. `A` is
**face 0**, `B` is face 1. Cut only `{v0,v1}`, giving `m01` (the same naming as
§7.0.2 and §8: one midpoint, named for its edge).

The disk again has the shared path as an **interior** chain — `v0 – m01 – v1 – v2`,
with `v1` an interior vertex of valence 2 — and the two faces are the regions
either side of it, closing on `v3` and `v4` respectively:

```text
   after the §3 cut (both faces are 5-rings)

            v0                    the chain  v0 — m01 — v1 — v2  runs down the
           / | \                  middle of the disk; v1 is interior, valence 2.
          / m01 \                 A is everything on v3's side of the chain,
         /   |   \                B everything on v4's side.
       v3  A | B   v4
         \   v1  /                A = (v0, m01, v1, v2, v3)     [5-ring]
          \  |  /                 B = (v1, m01, v0, v4, v2)     [5-ring]
           \ | /
            v2                    B is applied first (§4.4), and lays two chords:

                                    m01 — v2   carried by BOTH — see below
                                    m01 — v4   carried by B alone
```

Take `B`'s first chord slowly, because it is the whole section. `m01` and `v2`
are **non-adjacent corners of both 5-rings** — in `A = (v0, m01, v1, v2, v3)`
they sit at ring distance 2, and in `B = (v1, m01, v0, v4, v2)` at ring distance
2 the other way — so the chord is a legitimate diagonal of **`A` as much as of
`B`**, and both faces are carriers of it. *That* is the point of this fixture:
the pair `B` nominated is contested by a face that is not `B`, of exactly `B`'s
size, so the choice falls to the tie-break and nothing else. And the tie-break
gives it to **`A`** (step 1 below) — so `B`'s own chord carves up its
**neighbour**. Laying it cuts `A`'s 5-ring in two:

```text
   A's ring   (v0, m01, v1, v2, v3)      chord from m01 forward to v2
                   ^^^^^^^^^^^
   A KEEPS         {m01, v1, v2}         the sliver between the chord and the
                                         chain — a TRIANGLE (§7.0.3(b): the parent
                                         is retained on the side running from the
                                         first-named endpoint forward to the second)

   new face        {m01, v2, v3, v0}     everything on v3's side of the chord
```

So a 5-ring that was waiting its turn is now a **triangle**, and it still holds
`A`'s face handle and `A`'s pending record. Nothing about `B` changed. Both faces
are 5-rings after the cut, both take §5.1, and **four** connects are nominated:

```text
   A = (v0, m01, v1, v2, v3)      nominates   m01—v3, then m01—v2
   B = (v1, m01, v0, v4, v2)      nominates   m01—v2, then m01—v4
```

`A` was dispatched first, so by (a) **`B` is applied first**:

1. `B`'s `m01 — v2`. Carriers: `A` (5 corners) and `B` (5 corners) — a genuine
   **tie**. §7.0.1's strict comparison gives it to whichever the fan of the
   first-named endpoint (`m01`) yields first, and that is **`A`**: `m01`'s disk
   anchor is the retained half of the cut edge, whose radial entry the split
   re-seated onto the face attached to `{v0,v1}` **first** — face 0, which is
   `A` (§7.0.1, "the fan-walk order"). Only the fan's *first face* is at stake
   here, and it is the radial-entry face of that seed edge, so the corner-edge
   grouping of §7.0.1 does not enter (`m01` is a valence-2 midpoint: its two
   edges are the two halves of `{v0,v1}`, and both readings of the fan agree).
   So `B`'s connect **splits `A`**. `A`'s
   ring `(v0, m01, v1, v2, v3)` divides from `m01` forward to `v2`, and by the
   retention rule **`A` keeps `{m01, v1, v2}`** — a *triangle* — while
   `{m01, v2, v3, v0}` becomes a new face.
2. `B`'s `m01 — v4`. Only `B` carries `v4`; `B` is untouched, so it splits
   normally into `{m01, v0, v4}` and `{v1, m01, v4, v2}`.
3. `A`'s turn comes, but `A` is a **triangle** and its positions end at 2. The
   §5.1 pattern uses position 3 for `v3`. **Abandoned.** Neither `m01 — v3` nor
   `m01 — v2` is nominated at all.

Result: **V 6 / E 9 / F 4** — fragments `{m01, v1, v2}`, `{v0, m01, v2, v3}`,
`{m01, v0, v4}` and `{v1, m01, v4, v2}`. Only **two** of the four nominated
connects exist. Note in particular that `m01 — v3` is *not* dropped by a
precondition: the 4-corner fragment `{m01, v2, v3, v0}` holds `m01` and `v3` on a
perfectly splittable diagonal at that moment. It is never nominated, because
`A`'s rim is missing a position the template uses.

Note what this fixture does **not** witness: no connect here ever targets a
triangle, so §7.0.2's adjacent-endpoints drop never fires. `B`'s two connects
both land on intact 5-rings, and `A`'s template is abandoned before it nominates
anything. The 2-gon hazard is §7.0.2's to catch, not this one's.

**Output slots.** `A` was recorded in pass one, so it carries the re-split mark
and appears in `geom.out` — *even though its template laid nothing at all*.
Abandonment happens in pass three; the mark was stamped in pass one and is never
revoked (§1). An implementation that stamps the mark only when a connect
actually lands diverges here, in a pinned slot, while matching every topological
assertion.

**Get the tie wrong and the counts do not save you.** If the tied `(m01, v2)`
carrier resolves to `B` instead of `A`, `B` splits *itself* twice, `A` is never
carved, `A`'s template is therefore **not** abandoned, and the mesh comes out
**V 6 / E 10 / F 5** — fragments `{m01, v0, v4}`, `{v4, v2, m01}`,
`{v2, v1, m01}`, `{m01, v1, v2, v3}`, `{v3, v0, m01}`. That is a different mesh,
so the tie is genuinely load-bearing — but note it has the *same* V/E/F as the
forward-apply-order error of (a), whose fragments are different again
(`{m01, v1, v2}`, `{v2, v3, m01}`, `{v3, v0, m01}`, `{m01, v0, v4}`,
`{v4, v2, v1, m01}`). On this fixture the element counts separate right from
wrong but **do not identify which rule is wrong**. The fragment-set assertion is
the load-bearing one; see §8.

BMesh also lays nothing on `A` here, but only because of what `B` left in the table.
Do not drop the test on the grounds that every pair of a triangle's corners is adjacent
and would be refused anyway: BMesh does not take a missing position from the ring that
is left.

**What an implementation must therefore not do** (each of these gives a different
result on at least one of the examples of §7.0.1 to §7.0.3):

- Snapshot a face's pair list once the cuts are in, instead of re-deriving it
  per face at apply time (§7.0.3's "snapshot" implementation).
- Abandon a face whose rim has every position its pattern uses, because a vert made in
  pass three is on the rim, because the anchor is not, or because the rim is shorter.
- Find the cut verts or corners of an altered rim by name instead of by position.
- Restrict the carrier search to the face being re-split.
- Yield each face from the carrier fan once per incident edge instead of once per
  corner, at that corner's edge, or start the fan's group sequence at the seed edge
  rather than the first face's corner edge (§7.0.1).
- Apply the recorded templates in dispatch order rather than reverse.
- Resolve a carrier tie by anything other than the first-in-fan rule of §7.0.1.
- Re-target a connect to a larger, splittable carrier when the smallest one
  holds its endpoints adjacent.
- Panic, assert, or mint a 2-gon when the carrier holds them adjacent.
- Make the `geom.out` re-split mark conditional on a connect having landed.

### 7.1 The generic two-edge strip

When the §4.1 dispatch finds no dedicated template, the operator has
exactly one fallback and it applies **only** to faces with `cut_count = 2`
that also pass the flat-corner guard (§4.3). Everything else template-less
is left flat.

The fallback zips the two cut-vert runs together. Walk the face's loop
cycle; let `a_1 … a_N` be the cut verts of the first cut edge in loop
order, and `b_1 … b_N` those of the second. The runs face each other
*antiparallel* around the rim, so they are paired **outside-in**:

```text
   connect  a_1 ── b_N
            a_2 ── b_{N-1}
            ...
            a_N ── b_1          (N connecting cuts)
```

giving exactly **`N + 1` fragments** for every `N` and every face size
(§9.5.3.3) — *provided the connects are actually laid; the precondition of
§7.1.1 can take **any subset** of them away, down to and including all `N`*.
The pairing is what makes the cuts *not* cross: the strip fragments are the
bands between consecutive connects.

**The fallback does not use the §7.0 primitive.** Every one of its `N`
connects is a face-split of the **parent face handle itself** — the pairs are
resolved once, up-front, against the parent's loop cycle, and each split is
then applied to the parent. There is no "which fragment holds both
endpoints?" question to answer here, and no smallest-face search. ("Up-front"
means *at the moment the fallback face is re-split*, reading its loop cycle
then — the fallback is scheduled in the same recorded pass as the templates
and shares their reverse apply order, §7.0.3(a). Like a template, it does not
resolve its pairs ahead of its own turn — not in the dispatch scan, where the
cut verts do not yet exist, and not in a snapshot taken once the cuts are in.)

That is sound, but only under a convention worth stating, because the canonical
comparison does not check which fragment keeps the handle (§8). The two
conditions are:

1. Split-face-make-edge **retains the input face handle on the side carrying
   the boundary from `l_a` forward to `l_b`**
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3,
   "Returns / identity"), and
2. each connect is issued with **`a_i`'s loop as `l_a`** (the run walked
   forward, `b`'s walked backward).

Under those two, the side the parent keeps after the split at
`a_i — b_{N+1−i}` is the **inner band** — the side that still carries every
remaining pair — so the next split can again target the parent handle.
Reverse the two arguments and the parent keeps the *outer* band instead, and
the remaining pairs are no longer on it. If you would rather not depend on
the retention rule at all, the convention-free phrasing is: *each connect
lands on whichever fragment still carries both of its endpoints, which is
always the inner band* — the outside-in pairing is what guarantees such a
fragment exists and is unique, and no search is needed to find it. This holds on a rim
no earlier fill has altered. On an altered one a pair can have left the parent (step 5
below).

The reason the distinction from §7.0 matters at all: the fallback substitutes
its own precondition, below, for the §7.0 no-op-when-absent rule. An
implementation that routes the fallback through §7.0 will silently lose the
precondition and lay a connect BMesh drops.

**Finding the runs.** The strip takes its turn in the same reverse order as the
templates, so an earlier template's connect can have altered its face (§7.0.1). BMesh
does not test for that. It searches the rim as it now is, and the same search serves
every strip face. Read the rim in loop order from the face's first corner and number the
`L` corners 0 to `L − 1`. A **cut vert** is any vert this call has made, in pass two or
by an earlier fill (§3.1). `N` is `cuts`.

> **Rule.**
>
> 1. **First run.** `a` is the lowest position that holds a cut vert and whose
>    predecessor does not. The predecessor of position 0 is `L − 1`.
> 2. **Second run.** Look at position `(a + N + 1) mod L`. If it holds a cut vert, that
>    position is `b`, even when its predecessor is a cut vert too. Otherwise step forward
>    from it, round the end of the rim, to the first cut vert whose predecessor is not
>    one. That is `b`, and it can be `a` again.
> 3. **Pairs.** For `i` from 1 to `N`, pair `i` joins position `(a + i − 1) mod L` to
>    position `b + N − i`. Only the first of the two goes round the end. Do not check
>    again what is there: a pair can name an original corner, or one corner twice.
> 4. **Drop.** Test each pair with §7.1.1.
> 5. **Lay.** Take the pairs that are left in order. Split the parent face from the
>    pair's first corner to its second. Skip a pair when either corner is no longer on
>    the parent or the two are now neighbours on it, and go on with the next.
>
> Two cases read position `L`, one past the end:
>
> - **`b + N = L + 1`.** The second position of pair 1 is `L`.
> - **Step 1 finds no position**, because every corner is a cut vert or none is. Take
>   `a = L`, so the first position of pair 1 is `L`. `b` is `(N + 1) mod L` when every
>   corner is a cut vert, and `N mod L` when none is.
>
> In either case, or both at once, look at the strip faces that had their turn earlier in
> this call. If one of them then had more than `L` corners, leave out pair 1 and take
> pairs 2 to `N` by steps 3 to 5. If none had, lay nothing on the face.
>
> When `b + N > L + 1`, lay nothing on the face, whatever came before.

There is no other test. The rim's length is not compared with anything, a vert made in
pass three does not stop the strip, and a strip face has no anchor to look for (§4.4).

A strip face **has its turn** when pass three reaches it with no template and a cut count
of 2. Keep the largest `L` of those turns. It is taken before the search, so a strip face
counts even when nothing is laid on it. A template face does not count, nor does a face
with another cut count, nor one that pass one did not record (`use_only_quads`, §9.3; the
flat-corner guard, §4.3.1).

On a rim no fill has altered, position 0 is an original corner, because an edge split
leaves a face's first corner alone. The search then finds the runs of the two cut edges
and `b + N ≤ L`, so the pairs are the ones at the top of this section. A face split can
move the first corner ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§8.3). Position 0 can then hold a cut vert and a run can go round the end of the rim.

**Where BMesh has no defined result.** BMesh keeps the rim in a table that it refills for
each strip face and does not clear. A longer strip face earlier in the call has left one
of its own corners at position `L`. BMesh never joins a corner of another face, so pair 1
is not laid and the rest go on.

| Case | What BMesh reads | Result |
|---|---|---|
| `b + N = L + 1`, a longer strip face earlier in the call | that face's corner | defined |
| `b + N = L + 1`, no longer strip face before | an entry this call has not written | none: crashed in every run |
| no first run, a longer strip face earlier in the call | that face's corner | defined. No run reached a rim with no cut vert at all, so its `b` is from the source alone |
| no first run, no longer strip face before | an entry this call has not written | none: crashed in every run |
| `b + N > L + 1` | past the end, then before the start of the table | none: crashed or did not return |
| a pair that names one corner twice, survives step 4, and is still on the parent at its turn | the same corner for both ends | none: did not return |

In the rows with no result this guide's choice is to lay nothing on the face. In the last
row it is to leave out that pair and go on. At one cut `b + N` cannot pass `L`.

**Worked example.** Take the triangle `F = (v0, v1, v2)` and the quad
`G = (v0, v1, v2, v3)`, built in that order. Cut `v0–v1`, `v1–v2` and `v3–v0`. Name the
cuts `p_1 … p_N` from `v0` to `v1` and `q_1 … q_N` from `v1` to `v2`. `G` takes the
three-edge template and goes first. Its connects cut the corner at `v1` off `F`, so `F`
is left with one run of cut verts.

At two cuts `F` is `(v0, p_1, p_2, q_1, q_2, v2)`:

```text
   position    0     1     2     3     4     5         L = 6, N = 2
   corner      v0    p_1   p_2   q_1   q_2   v2
                     a                 b               a + N + 1 = 4, a cut vert

   pair 1      1 and 5     p_1 — v2      laid
   pair 2      2 and 4     p_2 — q_2     laid
```

`b` is the end of the run and not its start, so pair 1 ends on the corner `v2`. The
result is **V 10 / E 17 / F 8**, with `F` cut into `{v0, p_1, v2}`,
`{p_1, p_2, q_2, v2}` and `{p_2, q_1, q_2}`. Skipping `F` gives E 15 / F 6.

At three cuts `F` is `(v0, p_1, p_2, q_2, q_3, v2)`, three corners short:

```text
   position    0     1     2     3     4     5         L = 6, N = 3
   corner      v0    p_1   p_2   q_2   q_3   v2
                     a, b                              a + N + 1 = 5 holds v2, and the
                                                       walk 5, 0, 1 comes back to a
   pair 1      1 and 3     p_1 — q_2     laid
   pair 2      2 and 2     p_2 — p_2     dropped: pieces of G hold p_2 (§7.1.1)
   pair 3      3 and 1     q_2 — p_1     skipped: pair 1 has made them neighbours
```

The result is **V 13 / E 21 / F 9**, against E 20 / F 8 without the strip.

**The runs.** The rule gives BMesh's verts, edges with their stored ends, and faces, all
in stored order, on every run below that ended.

| Inputs | Runs with a strip on an altered rim | Ended | of these, BMesh laid an edge | Crashed |
|---|---|---|---|---|
| the 24 080 of §7.0.3, strip face of three or four corners | 2471 | 2039 | 204 | 432 |
| 24 000 more, a strip face of five to eight corners beside one to three other faces, one to four cuts | 2232 | 1407 | 819 | 825 |

Pair 1 was left out for `b + N = L + 1` in 121 runs of the second set. In 2162 of its 2232
runs the altered strip face began with five or more corners.

The rule also gives BMesh's result on every one of 83 inputs that leave a rim of cut verts
alone after a longer strip face. BMesh laid an edge in 10. One of that kind has the faces
`(v2, v1, v0)`, `(v2, v0, v1, v3)`, `(v2, v4, v1, v0)` and a hexagon `(v5 … v10)`, built
in that order, with `v0–v1`, `v2–v0`, `v5–v6` and `v8–v9` cut twice under `INNERVERT`.
The hexagon goes first, with ten corners. The two quads then leave the triangle four, all
cut verts. So `L = 4`, `N = 2`, `a = 4` and `b = 3`. Pair 1 is left out and pair 2 joins
positions 1 and 3. The result is **V 23 / E 33 / F 12**, against E 32 / F 11 with nothing
laid.

At `cuts = 1` this degenerates to the single connect the two-edge cases
describe — the two-opposite-edge quad's straight loop cut (§5.2), the
`STRAIGHT_CUT` corner cut (§5.2.1), and the two-edge triangle's corner cut
(§6.2) are all this same fallback, not three separate templates.

#### 7.1.1 The dropped-connect precondition

State it exactly as the reference applies it. Everything in the box is
**measured against the reference**, not derived — see §7.1.2 for why that
distinction earned its own subsection.

> **Dropped-connect precondition.** When pass three reaches a fallback face,
> each of its `N` candidate pairs is tested **separately**, and each test is a
> query against the **live mesh** — the mesh as it stands at that moment, i.e.
> *after* every earlier-applied face of pass three has already been re-split
> (§7.0.3(a) fixes that order) and *before* this face has been split at all.
>
> The connect `a_i — b_{N+1−i}` is laid **iff no face other than the one being
> re-split currently carries both of its endpoints as corners** and, on an altered rim,
> step 5 of §7.1 does not skip it.
>
> - "Carries" is plain **corner membership** — the two verts need not be
>   adjacent on that other face, and its size, winding, and cut status are all
>   irrelevant. If it holds both, the connect is dropped.
> - A dropped connect creates **no edge**; the two strip fragments it would
>   have separated survive as one merged fragment, and it contributes nothing
>   to any output slot (§1).
> - The verdict is taken **per pair**, so a face's `i`s can disagree. The face
>   comes out with
>
>   ```text
>       fragments = N + 1 − (number of pairs dropped)
>   ```
>
>   which is **any** value from `1` (all dropped) to `N + 1` (none dropped),
>   *including everything between*. A **partially stripped** face is a
>   reachable, ordinary outcome. On a rim an earlier fill has altered, the pairs
>   §7.1 leaves out or skips count as dropped too. Do not model the rule as an
>   all-or-nothing per-face verdict; see §7.1.2 and §7.1.3.

The same test takes a pair that names one corner twice (§7.1): any other face at that
vert drops it.

Note what the query is *over*: **verts**, not edges. Ask it of the two
endpoint verts' incident faces. It is tempting to phrase it over the two cut
edges instead (§7.1.2 is that temptation) — but at `cuts ≥ 2` the "cut edges"
are not even whole edges by the time the fallback runs; pass two has already
broken each into `cuts + 1` segments. The endpoint verts are the only things
that survive intact from the dispatch to the apply, and they are what the rule
reads.

Implementable shape:

```rust
// At apply time, on the fallback face `f`, whose N pairs have just been
// found on `f`'s rim as it now is (§7.1's search).
for (cut_vert, partner) in pairs {              // in order: a_1↔b_N, a_2↔b_{N-1}, …
    // The query is re-run here, *after* this face's own earlier face_splits.
    // That is reading (b); the box above states reading (a) — a snapshot taken
    // on arrival, before any of `f`'s own splits. The two are provably
    // indistinguishable, so this loop is faithful to the box: see §7.1.4.
    let co_occupied = mesh
        .faces_around_vert(cut_vert)            // the live disk-walk, now
        .any(|other| other != f && mesh.face_has_vert(other, partner));

    if co_occupied {
        continue;                               // dropped: no edge, fragments merge
    }
    if !can_split(f, cut_vert, partner) {       // an earlier pair moved one off `f`, or
        continue;                               // made them neighbours (§7.1, step 5)
    }
    let new_edge = mesh.face_split(f, loop_of(f, cut_vert), loop_of(f, partner));
    mark_inner(new_edge);                       // §1 rule 3
}
```

The walk may be seeded from either endpoint — the relation is symmetric, and
asking `a_i`'s fan whether any face also holds `b_{N+1−i}` gives the same
answer as the reverse.

**Both faces of a co-occupying pair drop, symmetrically** — the rule is
deliberately *not* a tiebreak. Which of two faces "should" own a cut they both
see is genuinely ambiguous, and the operator declines rather than guessing.
§7.0's fewest-corners heuristic, by contrast, *does* guess (it takes the
smallest) — which is why the two paths are kept apart, and why routing the
fallback through §7.0 quietly changes behaviour.

**It is not vacuous on manifold input.** Two distinct faces *can* be bounded by
a common pair of edges while the mesh stays edge- and vertex-manifold: take a
quad `(a, b, c, d)` and a pentagon `(a, b, c, e, f)`. They share `{a,b}` and
`{b,c}`; every edge still has radial length ≤ 2, and every vertex still has one
well-formed disk — `b` simply has **valence 2**, its only two edges being the
shared ones, and the two faces close around it like the corner of a pillow.
Nothing about this is degenerate or exotic. Cut `{a,b}` and `{b,c}` and *both*
faces reach the fallback (the quad as a `STRAIGHT_CUT` two-adjacent case, the
pentagon as an n-gon two-cut case), both pass the flat-corner guard, and — as
neither has been split when the other is reached — **both drop their connect**:
the mesh gains two rim midpoints and not one connecting edge. An implementation
that skips the check re-splits one or both faces and diverges here, on ordinary
input. §8 pins exactly this.

#### 7.1.2 The edge-pair reduction is *wrong*. Do not implement it

There is an appealing simplification of §7.1.1, and earlier revisions of this
guide asserted it as an equivalence. It is stated here **only** so it can be
recognised and rejected — it is one of the three confidently-worded rules on
this operator that has licensed a wrong implementation.

> **The reduction (FALSE).** *A cut vert on edge `e` is a corner of exactly the
> faces in `e`'s radial cycle. The two endpoints of any candidate pair are cut
> verts of the same two cut edges `e_a` and `e_b`. So "another face carries both
> endpoints" is equivalent to "`e_a` and `e_b` have a second common face" — a
> property of the **input** topology, decidable in the dispatch scan, and
> necessarily **uniform across all `N` pairs**.*

Every sentence of that is true **only before pass three starts cutting**, and
the premise expires the moment it is used. Pass three re-splits faces one at a
time; once a co-occupying face `G` has re-split **itself**, `G` is gone and its
fragments are new faces. Each fragment carries only *some* of `G`'s cut verts,
and no single fragment need carry both endpoints of a given pair any more. So:

- **literal ⟹ reduced** holds (if the two cut edges have no second common face,
  nothing can carry a pair, at any time), but
- **reduced ⟹ literal** does **not**. `e_a` and `e_b` having a second common
  face `G` no longer implies any *surviving* face carries a pair, because `G`
  may have shattered first.

And "shattered first" is not exotic: whether `G` re-splits before or after the
fallback face `F` is decided by pass three's apply order, which is the reverse
of the recorded order (§7.0.3(a)) and therefore by **face creation order** —
something no property of the mesh's topology can see.

**The counterexample, in prose.** Let `G` be a quad with **all four** of its
edges cut, so it takes the grid fill (§5.4 / §9.5.1). Let `F` be an n-gon
sharing exactly `G`'s two **opposite** edges `{v0,v1}` and `{v2,v3}` and owning
all its other edges, so `F` has `cut_count = 2`, matches no template, passes the
flat-corner guard (opposite cut edges share no vertex, §4.3.1), and lands on the
fallback. Both shared edges keep radial length 2; the mesh is edge- and
vertex-manifold throughout. Size `F` so that post-cut it has **more** corners
than `G` — a 7-gon against `G`'s quad does it — so that `G` wins the §7.0.1
carrier contest for its own `m01 – m23` bar and `F` is never carved by it.
(That sizing is a `cuts = 1` fact, and this counterexample is stated at
`cuts = 1`: post-cut, `G` has `4 + 4·cuts` corners and `F` has `7 + 2·cuts`, so
the margin **reverses at `cuts ≥ 2`** — `G` becomes the larger face and would
lose the contest. Nothing in §7.1.1 depends on the sizing; it is only there to
keep this one counterexample's carrier contest from muddying what it is showing.)

At `cuts = 1`, `F` has a single candidate pair: `m01 – m23`. Both are corners of
`G`. And now the order decides:

| pass-three order | what `F` sees | outcome |
|---|---|---|
| `F` applied first (`G` still whole) | `G` carries both `m01` and `m23` | drop; `F` stays a whole 9-ring. **V 12 / E 17 / F 5**, shapes `[4,4,4,4,9]` |
| `G` applied first (`G` has grid-filled) | `G` is gone; the grid's bar `m01 – m23` has itself been cut in two, and **no** cell holds both | lay; `F` is carved into a 5-gon + 6-gon. **V 12 / E 18 / F 6**, shapes `[4,4,4,4,5,6]` |

The reduction predicts the first row in **both** orders. The reference produces
the second row in the second order. The two are not equivalent, the reference
takes the rule **literally**, and a verdict precomputed in the dispatch scan is
therefore not merely a shortcut — it is a different operator.

#### 7.1.3 Granularity: per connect, not per face (partial stripping is real)

The reduction's corollary — "the verdict cannot differ between `i`s, so a face
lays all `N` connects or none" — dies with the reduction, and it dies *loudly*:
under the live-mesh query a co-occupying face can shatter **between two pairs of
a single face**, leaving some pairs co-held and others free.

Take the same pillow, but let `G` and `F` share two **adjacent** edges — `G` a
quad `(v0, v1, v2, v3)` with all four edges cut, `F` an n-gon on `G`'s `{v0,v1}`
and `{v1,v2}` (so `v1` is the valence-2 pillow corner), at `cuts = N ≥ 2`. `G`
grid-fills into an `(N+1) × (N+1)` lattice.

Unlike §7.1.2's opposite-edge shape, `F`'s two cut edges here **share** `v1`, so
the flat-corner guard (§4.3.1) genuinely applies to `F` and has to be cleared
rather than sidestepped — it is cleared by construction: on the fixture (`G` the
unit square, `F` folded away from it) the two edges meet at `v1` at a right
angle, `|cos θ| = 0`, nowhere near the guard's near-collinear threshold. `F`
therefore reaches the fallback, which is the whole point of the shape.

Now count which of `F`'s pairs any surviving cell of `G` can still carry:

[![G holds all six shared cuts before the fill. In the four-by-four grid, A3 and B1 lie opposite each other in the upper-right cell.](../assets/illustrations/subdivide-edges-corner-cell-light.webp)](../assets/illustrations/subdivide-edges-corner-cell-light.webp)

*The heavy outline marks the only cell of `G` with a cut from each shared rim.
With `G` filled first, `F` lays B3–A1 and B2–A2 but drops B1–A3.*

<details markdown>
<summary>Text diagram</summary>

```text
   G's grid at N = 3 — an (N+1) x (N+1) = 4 x 4 lattice of cells.
   Rim {v0,v1} (top, shared with F)   carries cut verts A1 A2 A3, A3 nearest v1.
   Rim {v1,v2} (right, shared with F) carries cut verts B1 B2 B3, B1 nearest v1.

        v0 ──── A1 ──── A2 ──── A3 ──── v1
         │      │       │       │  ##   │          ## = the corner cell at v1.
         ├──────┼───────┼───────┼───────┤ B1            It is the ONLY cell that
         │      │       │       │       │               touches BOTH shared rims,
         ├──────┼───────┼───────┼───────┤ B2            and the one cut vert it
         │      │       │       │       │               carries from each rim is
         ├──────┼───────┼───────┼───────┤ B3            exactly A3 and B1.
         │      │       │       │       │
        v3 ─────┴───────┴───────┴────── v2

   Every other cell carries cut verts of AT MOST ONE of the two shared rims, so
   it holds at most one endpoint of any of F's pairs and suppresses nothing.

   (The cells do also carry G's four ORIGINAL corners v0..v3, and F genuinely
   carries three of them — v0, v1, v2 are on F's rim.  That is harmless: F's
   candidate pairs join a CUT VERT of one shared rim to a CUT VERT of the other,
   so an original corner is never an ENDPOINT of a pair, and no cell can co-hold
   a pair by way of one.  The cells' other corners — G's interior grid verts and
   the cut verts of G's two UNSHARED rims — F does not carry at all.)
```

</details>

- A cell touches the `{v0,v1}` rim **or** the `{v1,v2}` rim, but only the single
  **corner cell at `v1`** touches both. That one cell carries exactly one cut
  vert of each: the ones **nearest `v1`** (`A3` and `B1` above).
- `F`'s outside-in pairing puts those two — the innermost of one run and the
  innermost of the other — in the **same** pair, precisely because the runs face
  each other antiparallel around the pillow corner.

So exactly **one** of `F`'s `N` pairs is co-held, and the other `N − 1` are
free:

```text
   N = 3, G applied first.  `A1 A2 A3` = cuts of {v0,v1}; `B1 B2 B3` = cuts of {v1,v2}
   (A3 and B1 are the two nearest v1).

        F's pairs (outside-in)        co-held by G's corner cell?
            B3 — A1                   no   →  LAID
            B2 — A2                   no   →  LAID
            B1 — A3                   YES  →  DROPPED
                                              ────────────────
                                              F → 3 fragments, not 4 and not 1
```

Measured, on exactly that shape (`G` = unit-square quad, `F` = hexagon):

| `cuts` | `F` applied first (`G` whole) | `G` applied first (`G` shattered) |
|---|---|---|
| 1 | drop the 1 pair — `F` whole (8-ring). **V 12 / E 16 / F 5** | **also drop** — the corner cell *still* holds both. **V 12 / E 16 / F 5** |
| 2 | drop both — `F` whole (10-ring). **V 19 / E 28 / F 10** | **lay 1 of 2** — `F` → `[5, 7]`. **V 19 / E 29 / F 11** |
| 3 | drop all three — `F` whole (12-ring). **V 28 / E 44 / F 17** | **lay 2 of 3** — `F` → `[4, 5, 7]`. **V 28 / E 46 / F 19** |

Three things to take from the table:

1. **Partial stripping is reachable and ordinary.** At `cuts = 2` and `3`, in the
   `G`-first order, `F` comes out with `N` fragments — neither `N + 1` nor `1`.
   Any implementation that carries one boolean per face is wrong here by
   construction, however that boolean is computed.
2. **Sampling one pair and generalising is also wrong** — and it is a *distinct*
   error from the reduction, because it can be wrong in either direction
   depending on which pair you happen to sample. The rule is `N` independent
   queries; run all `N`.
3. **The `cuts = 1` row is the control.** There, the one pair *is* the corner
   cell's pair, so the connect is dropped in **both** orders and the two readings
   coincide. It is worth pinning precisely because it shows the live-mesh query
   is not a licence to fire: a *fragment* co-holding the pair suppresses the
   connect just as the intact parent would. The query does not ask "did my
   original neighbour survive?" — it asks "does **anything** hold both of these
   verts right now?".

#### 7.1.4 The evaluation point, and why it cannot be observed

Two readings of §7.1.1's "at that moment" remain, and an implementor will want
to know which:

- **(a) Snapshot at face arrival.** All `N` queries are answered when pass three
  *reaches* the face, before any of that face's own splits are performed; the `N`
  verdicts are then acted on in order.
- **(b) Re-query before each connect.** The query for pair `i` is run
  immediately before laying connect `i`, so it can see the fragments the face's
  own earlier connects have just minted.

The reference does **(a)**. But the two are **provably indistinguishable**, and
the proof is worth carrying because it means an implementation may pick whichever
is more natural without an A/B risk:

> A face's own splits can never change the verdict of its own later pairs.
>
> Lay the connects in pairing order, `i = 1 … N`, and note first that a
> **dropped** pair mints no face at all, so only *laid* connects need be
> considered — and, crucially, the argument must not assume that the connects
> before `i` were laid (§7.1.3 shows they may not have been).
>
> Take the fragment minted by a laid connect `i`. It is bounded by connect `i`,
> the two rim arcs running outward from `a_i` and from `b_{N+1−i}`, and — on its
> far side — either the most recent *laid* connect `k < i`, or, if none of
> `1 … i−1` was laid, the face's own original rim. Either way that far boundary
> lies **outside-of / at** index `k ≤ i`. So every rim vert on the fragment lies
> on the outward side of connect `i`, which is to say: its `a`-run members all
> have index `≤ i`, and its `b`-run members all have index `≥ N+1−i`. (For
> `i ≥ 2`, when every earlier pair was laid, this collapses to the four verts
> `a_{i−1}, a_i, b_{N+1−i}, b_{N+2−i}`; when some were dropped the fragment is a
> merged band carrying more of them — but still none of index `> i` on the
> `a` run. At `i = 1` there is no earlier connect at all, so the fragment is the
> whole outer band bounded by the face's own rim, and `a_0` / `b_{N+1}` do not
> exist; the bound `≤ i` still holds, trivially.) This bound holds **whether or not** the intervening pairs were
> dropped, which is the only thing the rest of the proof needs.
>
> For such a fragment to change the verdict of a *later* pair `j > i`, it would
> have to carry `a_j`. But its `a`-run members all have index `≤ i < j`. It
> cannot. Hence every query returns the same answer under (a) and (b). ∎

The proof reads `a_i` and `b_i` as two separate runs. On an altered rim (§7.1) they can
overlap, and the choice still cannot be seen. A fragment minted by pair `i` shares only
that pair's two verts with the parent. If it holds both ends of a later pair, then either
an end has left the parent, or the later pair is pair `i` reversed and its ends are now
neighbours. Reading (b) drops such a pair and reading (a) skips it at step 5. A pair that
names one corner twice never shares that corner with a laid pair, because the two positions
of every pair have the same sum modulo `L`.

The retained parent is not a counterexample: it *does* carry every remaining
pair, but it is "the face being re-split" and the rule excludes it by name —
which is precisely why §7.1's parent-handle convention (above) and this rule are
stated together.

What the proof does **not** license is extending the same reasoning across
faces. *Other* faces' splits absolutely do change verdicts — that is the whole of
§7.1.2 and §7.1.3. The isolation is only between a face and *itself*.

#### 7.1.5 Why the precondition is upstream of connect targeting

> **This precondition reaches beyond the fallback's own fragment count.** It is
> tempting to file it as "a fallback face may come out as 1 fragment instead of
> `N + 1`" and move on. It is more than that: a fallback face that drops all its
> connects **is not split at all**, so it stays a single `n`-ring for the rest of
> pass three — and *other* faces' connects are targeted against the faces that
> exist at the moment they are laid (§7.0.1). Skipping the precondition therefore
> does not merely add fragments to the offending face; it mints small fragments
> that go on to **win carrier contests** they should never have entered, so a
> later template's connect lands on a different face and the divergence spreads
> to faces that were never template-less. The pillow shapes of §7.0.2 and §7.0.3
> are precisely where a fallback face and a template face contest the same pair —
> so on exactly the fixtures this guide uses to pin carrier selection, the
> precondition is *upstream* of the contest. Implement it before, not after,
> chasing a carrier-targeting divergence: a missing precondition looks exactly
> like a mis-ordered fan.

The coupling runs in **both** directions, which is the deeper reason this rule
cannot be pre-computed. A face's connects change which faces exist; which faces
exist changes the next face's verdicts (§7.1.2); those verdicts change which
fragments *that* face mints; and so on down the apply order. The precondition is
a fixed point of pass three's execution, not a property of the input mesh. Two
practical consequences:

- **The verdict is order-dependent, and legitimately so.** Two meshes that are
  isomorphic as *inputs* but differ in face creation order can subdivide to
  non-isomorphic outputs (§7.1.2's table is exactly that). This is one of the
  few places the operator is not creation-order-blind, and A/B fixtures for it
  must pin the creation order explicitly.
- **Nothing about the verdict may be carried on the pass-one face record.** The
  four things pass one records (§4.4) are all functions of the input, and this
  is not one of them. Contrast the flat-corner guard (§4.3.1), which *is* a
  function of the input geometry and *must* be decided in pass one, because by
  apply time the cut edges whose angle it measures no longer exist. Two
  side-conditions on the same fallback, evaluated at opposite ends of the
  operator, for the same reason in mirror image: each is read where its inputs
  are still true.

**Output-slot note (§1).** The **two-edge no-template fallback** marks each
connecting edge it lays down inner, so those edges enter `geom_inner.out`.
This is the one non-grid path that inner-marks a connecting *edge*; it does
not mark fragment faces inner. A connect the precondition drops is not laid,
so it contributes nothing to any slot. (There is no "generic connect" at any
other cut count to say anything about — the fallback fires at `cut_count = 2`
and nowhere else, §4.3.)

### 7.2 Attribute interpolation at the new verts

Two kinds of new vert get attributes:

- **Edge midpoint `m`** (every cut). Its per-vert customdata is the
  **linear blend** of the edge's two endpoints at the cut parameter `t`
  (so `0.5·a + 0.5·b` for the core midpoint). §3.2 gives the result when a
  caller's `t` is 0, 1 or outside that range. With several cuts the blend is
  repeated cut by cut, as §3.3 gives, and a layer that rounds can differ from
  one lerp at `t`. Each **loop** that gains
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

- **Interior vert** (§5.2.2, §5.4, §9.5.1, §9.5.2). It is made by cutting an
  edge the re-split has just laid, so it follows the same two-source rule along
  that edge, for vertex layers and for the corner layers of both faces on the
  edge. Its sources are the values already on the edge's two ends. At a rim cut
  vert those are blended values, and in an integer or byte-colour layer they are
  already rounded. No interior vert is blended from the face's corners in one
  step.

A connect gives each of the two faces a copy of the corner data at both of its
ends. In a layer that interpolates, every cell around an interior vert therefore
holds the same corner value there.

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

- **Fragment-face identity.** The canonical comparison ignores which fragment
  of a re-split face keeps the original face's handle, and does not look at the
  output buffers. Compare those as lists, by slot, on a mesh with free vert, edge
  and face slots (§1). The canonical comparison compares the set of fragments (their corner rings) and the
  midpoint and inner vert positions. The kept fragment is still determined by
  the face's first corner and the split order, and a caller can see it: it is
  the fragment missing from a grid fill's `geom_inner.out`, and the one that
  stays selected. §9.5.1 and §9.5.2 name it for the fully cut faces.

- **Pattern rotation tiebreak.** When a face's cut mask is symmetric (e.g.
  a quad with two opposite edges cut — two rotations match), the chosen
  rotation can differ between implementations without changing the
  resulting topology, because the two rotations produce congruent
  fragments. A/B fixtures should avoid configurations whose distinct
  rotations produce *non-congruent* fragments unless both sides' rotation
  direction is known to match. On a fully cut face every rotation matches, and
  the choice decides the kept handle, the creation order and the values in
  integer layers. Use §4.2's order there.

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
deltas below are the **observed** BMOP outcomes.

Most of the bullets below are pinned **cross-backend** (loopmesh and BMesh
canonical forms compared, passing). Some are not, and this section says so on
the bullet, using the same three labels §9.2 uses: **cross-backend** (a live
A/B pin), **runnable `#[ignore]`d** (a real A/B test held out for a *diagnosed*
loopmesh divergence, run with `cargo test -- --ignored`), and **oracle-only**
(the BMOP outcome is pinned, but no loopmesh candidate side is asserted yet,
because the divergence it would hit is already diagnosed elsewhere). Read an
unlabelled bullet as cross-backend; every number below is a measured BMOP
outcome either way.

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

- **Quad, three edges cut.** `quad` fixture, three of the four perimeter
  edges selected. Pins §3 over three edges + the §5.3 template: the three
  midpoints connect **pairwise** (`m01–m12`, `m23–m12`, `m01–m23`) and
  never to a corner — +3 midpoints (7 V), 10 E, 1 quad → **4 fragments**
  (2 corner triangles + the midpoint triangle + the quad against the uncut
  edge). At `cuts = 2` → **V 10 / E 14 / F 5**; at `cuts = 3` → **V 13 /
  E 19 / F 7** (§9.5.3.4). The `cuts = 3` row is the one that discriminates
  the median double-connect on the middle run; the face-shape multiset
  (3 tris + 4 quads) is what says *where*, since a corner-hubbed
  mis-transplant of §9.5.3.1 reproduces the same V/E/F. Counts alone
  **cannot** discriminate that mis-transplant, so the closed-form pin
  (`subdivide_edges_quad_three_edges_multicut_closed_form`) is paired with a
  **fragment-set** pin, `subdivide_edges_quad_three_edges_cuts2_fragment_set`,
  which asserts the five fragments' corner-position sets at `cuts = 2`
  directly — that is the assertion the guide's pair list actually stands on.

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
  edge's two corners; the §5.4 inner vert's UV is the average of the two rim
  midpoints its bar joins)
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
  - Corner data and the kept handle of a fully cut face (§9.5.1, §9.5.2):
    decorate a quad and a triangle with a UV and an integer corner layer, and
    pick integers for which one blend of the source corners gives another
    answer. Corners `4, 27, 15, 54` on the quad and `24, 10, 48` on the
    triangle do so at `cuts = 2` and `cuts = 3`. Rotate the face's first corner
    to test the kept handle.
  - Shared interior edge of two quads at `cuts = 2` (§9.5.4 crack-free):
    `two_quads_shared_edge`, shared edge, **V 8 / E 13 / F 6**.

- **The one-edge quad fan's odd/even asymmetry (§9.5.3.1) — the
  discriminating multi-cut case.** `cuts = 2` is *not* enough: it agrees
  with the (wrong) "`N + 1` fragments" reading. Pin the odd rows, where the
  median cut vert double-hubs:
  - `cuts = 3` → **V 7 / E 11 / F 5**, five *triangles*. An implementation
    that gives each cut vert one hub lays one connect fewer, so it produces
    **V 7 / E 10 / F 4** (the missing element is the median's second connect,
    an *edge*, and its absence merges two triangles into one un-fanned quad).
    The vertex set agrees; the **edge count discriminates** (11 vs 10), and so
    does the face count and the face-shape multiset (`[3,3,3,3,3]` vs
    `[3,3,3,4]`). Assert all three: the edge count is the cheapest witness that
    the *connect* is missing, the face-shape multiset is the one that says
    *where*.
  - `cuts = 4` → **V 8 / E 12 / F 5** (4 tris + 1 middle quad) and
    `cuts = 5` → **V 9 / E 15 / F 7** (7 tris) pin the alternation.
  - Contrast: the one-edge **triangle** at `cuts = 3` → **V 6 / E 9 / F 4**,
    which *is* `N + 1` (single hub, §9.5.3.2). The pair of scaffolds is what
    stops the quad's rule from being over-generalised to the triangle, and
    vice-versa.

- **Template-less faces are left flat (§4.3).** `pentagon` fixture, one
  edge cut, `cuts = 3` → **V 8 / E 8 / F 1**: an n-gon has no template at
  `cut_count = 1`, so it keeps its cut verts as flat rim corners and is
  never re-split. Same with three edges cut. This is the pin that stops an
  implementation from "helpfully" fanning an n-gon. Contrast the same
  pentagon with **two** edges cut, which *is* re-split by the §7.1 strip
  into `cuts + 1` fragments.

- **The flat-corner guard suppresses the fallback (§4.3).** A quad with a
  **180° rim corner** (`flat_corner_quad`: `(0,0)`, `(1,0)`, `(2,0)`,
  `(1,1)` — the corner at vertex `1` is straight), with the two edges
  *flanking* that corner cut, at the default `STRAIGHT_CUT`. The
  cut mask is `{1,1,0,0}` and no template installs, so the §7.1 strip would
  fire — but the guard sees two collinear cut edges sharing a corner and
  suppresses the re-split: **V 6 / E 6 / F 1**, one flat-cornered hexagon,
  no connect. The **contrast** is the same fixture with two *opposite*
  edges cut (`{0,1}` and `{2,3}`), which share no vertex, so the guard
  cannot apply and the strip fires normally: **V 6 / E 7 / F 2**. The
  contrast is what makes the pin meaningful — without it, "no re-split"
  could be explained by the fixture rather than by the guard.

- **…but the guard does *not* suppress a template (§4.3.1).** The **same**
  `flat_corner_quad` fixture, the **same** two flanking edges cut, switched to
  `quad_corner_type = INNERVERT`. The cut mask `{1,1,0,0}` now *does* install a
  template, and template matching never consults the guard-zeroed cut count — so
  the face re-splits exactly as an unflattened quad would, interior vert and all:
  **V 7 / E 9 / F 3**. This is the second half of the guard pin and it is the
  arm implementations break: it catches anyone who models the guard as a
  face-level "collinear cut edges ⇒ skip this face" veto (they get V 6 / E 6 / F 1
  here), and — because the face is recorded — anyone who lets the guard suppress
  the `geom.out` re-split mark (§1). Read the two bullets as one pin with two arms: the
  guard's reach is exactly the *fallback*, no wider.

  **Expect coincident geometry here — it is not a bug.** Because the corner at
  vertex `1` is straight, the two midpoints land at `m01 = (0.5, 0)` and
  `m12 = (1.5, 0)`, the corner cut `m01 — m12` runs *collinearly through* `v1`,
  the corner fragment it carves off is **zero-area**, and INNERVERT's interior
  vert `c` — the midpoint of `m01–m12` — lands at `(1, 0)`, i.e. **exactly on
  `v1`'s position**. Two coincident verts and a degenerate face are the correct
  pinned output: the counts are still V 7 / E 9 / F 3, the topology is still
  valid (no vert is merged, no face is dropped), and this degeneracy is
  *precisely why* the guard's fallback-only scope is worth pinning — BMesh
  declines to re-split the fallback in this configuration but happily builds the
  degenerate template. Do not "fix" it by welding `c` to `v1` or by culling the
  zero-area fragment; both diverge.

- **The two-edge fallback inner-marks its connect (§1 / §7.1).** `quad`
  fixture, two *adjacent* edges, default `STRAIGHT_CUT`,
  `geom_inner.out` → **{2 verts, 1 edge, 0 faces}** (§1.1). This is the
  slot arm that distinguishes fallback from template: the same fixture and
  the same cut edges under `INNERVERT` give **{3 verts, 0 edges, 0
  faces}**. An implementation that models `STRAIGHT_CUT` as a corner
  template passes every topology assertion and fails exactly here.

- **The §7.1.1 dropped-connect precondition, on manifold input.**
  `quad_pentagon_shared_two_edges` — a quad `(0,1,2,3)` and a pentagon
  `(1,0,5,4,2)` sharing the bent two-edge path `0–1–2`. It is edge- **and**
  vertex-manifold (every edge has radial length ≤ 2; the shared corner `1`
  simply has valence 2), which is the point: two faces bounded by a common
  *pair* of edges is not a non-manifold configuration, and the precondition
  is therefore **not** vacuous on manifold meshes.
  - Both shared edges cut → **V 8 / E 9 / F 2**. Both faces reach the
    fallback, both pass the flat-corner guard (the shared corner is ~63°),
    and *both* drop their connect: not one connecting edge is created and
    neither face re-splits.
  - The same at `cuts = 3` → **V 12 / E 13 / F 2**. Every one of the `3 + 3`
    candidate connects is dropped. Note *why*, because the reason is not the
    one an earlier revision of this guide gave: neither face is ever re-split,
    so each is still whole and still carries every one of the other's pairs
    when the other is reached. It is **not** an all-or-nothing rule producing a
    uniform verdict — it is `N` independent verdicts that happen to agree here
    (§7.1.3).
  - **Contrast** (the pin that makes the above mean something): cut `{0,1}`
    together with the quad's *private* edge `{2,3}`. The quad still falls
    through to the strip, but its second cut vert is in no other face, so the
    precondition passes and the connect fires — **V 8 / E 10 / F 3**. The
    drop above is caused by *another face co-holding both endpoints of the
    pair* — here the still-whole neighbour — not by the fixture, and not by
    any property of the cut edges as such (§7.1.2).

- **The precondition is a LIVE-MESH query, and it is per connect** (§7.1.2,
  §7.1.3). Two shapes, both a quad `G` with all four edges cut (so `G`
  grid-fills) plus a template-less n-gon `F` that shares two of `G`'s edges and
  therefore lands on the fallback. Both are edge- and vertex-manifold. Each is
  run in **both face creation orders**, which is what moves `G` before or after
  `F` in pass three's apply order (§7.0.3(a)) — the outcome differs, and that
  order-dependence is itself the finding.
  - **Opposite shared edges** (`F` a 7-gon on `G`'s `{v0,v1}` and `{v2,v3}`),
    `cuts = 1`. `F` applied first → `G` is whole and carries both of `F`'s cut
    verts → the connect is dropped: **V 12 / E 17 / F 5**, `[4,4,4,4,9]`
    (**cross-backend**: both readings of the rule coincide in this order, so
    loopmesh agrees today). `G` applied first → `G`'s grid has shattered the
    `m01 – m23` bar and no cell holds both → the connect **fires**:
    **V 12 / E 18 / F 6**, `[4,4,4,4,5,6]` (**runnable `#[ignore]`d**: loopmesh
    still decides the verdict off the *input* topology — §7.1.2's retired
    reduction — and drops the connect here; the oracle numbers are pinned and
    the divergence is diagnosed, not unknown). This is the arm that kills the
    edge-pair reduction, and it is the *pair* of orders that pins the
    order-dependence.
  - **Adjacent shared edges** (`F` a hexagon on `G`'s `{v0,v1}` and `{v1,v2}`,
    meeting at the valence-2 pillow corner `v1`), `cuts = 2` and `3`
    (**oracle-only**, both orders and both cut counts — a loopmesh candidate
    side would fail here for the *same* already-diagnosed reason as the
    `#[ignore]`d arm above, so these pin the BMOP outcome and are lifted
    cross-backend in the cycle that moves loopmesh's query to apply time). `G`
    applied first, its grid leaves exactly **one** cell — the corner cell at
    `v1` — carrying a cut vert of each shared edge, and the outside-in pairing
    puts those two in the **same** pair. So exactly one of `F`'s `N` pairs is
    dropped and the rest fire: at `cuts = 2`, **V 19 / E 29 / F 11** with `F` →
    `[5, 7]`; at `cuts = 3`, **V 28 / E 46 / F 19** with `F` → `[4, 5, 7]`.
    `F` is **partially stripped** — `N` fragments, neither `N + 1` nor `1`.
    The contrast order (`F` first, `G` whole) drops all `N`: **V 19 / E 28 /
    F 10** and **V 28 / E 44 / F 17**, `F` whole.
  - **The `cuts = 1` control on the adjacent shape** — **V 12 / E 16 / F 5** in
    **both** orders (**cross-backend**: the two readings coincide at `N = 1`, so
    this arm passes today *and* must still pass after the loopmesh fix). With
    one pair, that pair *is* the corner cell's pair, so the connect is dropped
    even after `G` has shattered. The live-mesh query is not a licence to fire:
    a surviving *fragment* suppresses a connect exactly as the intact parent
    would.

- **§7.0's fewest-corners rule with two distinct carriers, on manifold input.**
  The same fixture with only the shared edge `{0,1}` cut. The quad takes the
  §5.1 one-edge template, whose pair list is `m01 — v3` **then** `m01 — v2`.
  The *first* connect is uncontested (the pentagon does not hold `v3`) and
  splits the quad's 5-ring into the 4-corner fragment `{m01, v1, v2, v3}` and
  the triangle `{v3, v0, m01}`. The *second* connect is the contested one: the
  pentagon holds `m01` and `v2` too, so there are two carriers — the **4-corner
  fragment** and the 6-corner pentagon — and fewest-corners takes the fragment.
  Outcome **V 7 / E 10 / F 4** (quad → 3 fragments; pentagon left flat as an
  n-gon with one cut, §4.3). Note what actually wins: not "the quad over the
  pentagon" (the quad no longer exists by then) but a *fragment* of the quad.
  That the template lands where it meant to is an accident of corner count, not
  a theorem — which is exactly why the case is pinned rather than assumed away.
  §7.0.1 works this trace in full.

- **§7.0.2's adjacent-endpoints drop.** `quad_triangle_shared_two_edges` — a
  quad `(0,1,2,3)` and a triangle `(1,0,2)` sharing the bent path `0–1–2`;
  manifold, `1` has valence 2. Cut only `{0,1}` → **V 5 / E 8 / F 4**. Three
  connects are nominated, two are laid, and the quad's `m01 — v2` is dropped
  because its fewest-corners carrier is one of the two triangles the other
  connects just made, in which `m01` and `v2` are adjacent. This is the
  smallest witness that "fewest corners" is not a sufficient spec: the
  selected carrier can be one that *cannot be split*, and the required answer
  is a silent no-op — never a 2-gon, and never a retry on the larger,
  splittable carrier that also holds the pair.

  **This is the project's 2-gon witness.** An implementation that splits the
  triangle across its two adjacent corners `m01` and `v2` mints the degenerate
  two-corner face `{m01, v2}` right here, with every other rule of §7.0 held
  correct — the drop is forced by adjacency alone. (`quad_quad_shared_two_edges`
  below reaches a 2-gon only *via* a prior abandonment failure, so it does not
  witness this rule independently.)

- **§7.0.3's carved-away template.** `quad_quad_shared_two_edges` — the same
  shape with the pentagon replaced by a second quad `(1,0,4,2)`, so the two
  faces have *equal* corner counts. Cut only `{0,1}` → **V 6 / E 9 / F 4**,
  fragments `{m01, v1, v2}`, `{v0, m01, v2, v3}`, `{m01, v0, v4}`,
  `{v1, m01, v4, v2}`. Four connects are nominated and only two exist in the
  output. Three separate rules each have to be right to land it:
  - **apply order** — reverse (the pinned mesh). Forward gives V 6 / E 10 / F 5,
    fragments `{m01, v1, v2}`, `{v2, v3, m01}`, `{v3, v0, m01}`,
    `{m01, v0, v4}`, `{v4, v2, v1, m01}`.
  - **tie-break** — the tied `(m01, v2)` carrier must resolve to the face the
    fan of `m01` yields *first* (§7.0.1), which is the quad `(0,1,2,3)`. The
    other choice gives V 6 / E 10 / F 5, fragments `{m01, v0, v4}`,
    `{v4, v2, m01}`, `{v2, v1, m01}`, `{m01, v1, v2, v3}`, `{v3, v0, m01}`.
  - **abandonment** — the quad's own template must lay *nothing*, because its
    face has been reduced to a triangle by its neighbour's connect. An
    implementation that snapshots pair lists once the cuts are in instead lays
    `m01 — v3` on a splittable diagonal: V 6 / E 10 / F 5, fragments
    `{m01, v1, v2}`, `{m01, v2, v3}`, `{v3, v0, m01}`, `{m01, v0, v4}`,
    `{v1, m01, v4, v2}`.

  **What the counts can and cannot tell you.** The fixture is a disk
  (5 V / 6 E / 2 F, `V − E + F = 1`), so with `V = 6` fixed after the cut,
  `E − F = 5` *always*: two surviving connects give E 9 / F 4, three give
  E 10 / F 5, four give E 11 / F 6. **E 10 / F 6 cannot occur under any rule.**
  So the counts do separate right (E 9 / F 4) from wrong — each of the three
  deviations above is caught — but they do **not** say *which* rule broke: all
  three land on E 10 / F 5, and all three have face-shape multiset `[3,3,3,3,4]`.
  The **fragment-set assertion is the load-bearing one**: it is what separates
  the wrong-tie mesh from the other two, and it is the only assertion that pins
  the pinned mesh rather than merely its shape census. (Even it does not tell
  *everything* apart: on this fixture the forward-order and snapshot variants
  happen to produce the **same** fragment set, so if you need to discriminate
  those two from each other you need a second fixture. Both are caught here;
  neither is identified.)

  **It is not the 2-gon witness** — that is `quad_triangle_shared_two_edges`,
  above. Under the rules as stated, *no* connect on this fixture ever targets a
  triangle: `B`'s two connects land on intact 5-rings, and `A`'s template is
  abandoned before it nominates anything, so the adjacent-endpoints case (§7.0.2)
  is never even reached here. A 2-gon *can* appear on this fixture, but only in
  an implementation that has **already** broken abandonment (a snapshotted pair
  list replayed into the carved triangle) — which makes it a downstream artefact
  of that bug, not an independent test of the drop rule. Pin the 2-gon on
  `quad_triangle_shared_two_edges`, where adjacency alone forces it with every
  other rule held correct.

- **Generic two-edge strip at `cuts = 3` (§9.5.3.3).** Two-opposite-edge
  quad and two-adjacent (`STRAIGHT_CUT`) quad both → **V 10 / E 13 / F 4**;
  two-edge triangle → **V 9 / E 12 / F 4**. All are `N + 1` fragments with
  no odd/even asymmetry — the contrast that isolates the quad fan's
  asymmetry as a property of the *fan*, not of multi-cut generally.

- **Corner types at two or more cuts (§9.5.3.6).** `irregular_quad` with two
  adjacent edges cut, under each non-default `quad_corner_type`. The shape arms
  (`subdivide_edges_quad_corner_*_joins_*`) and the arms
  `subdivide_edges_quad_corner_*_multicut_at_every_vert` first check an edge that
  only their type lays: `c_2–c_1` for INNERVERT, `v0–v2` for PATH, `p_N–v3` for FAN.
  The second group puts the shared corner at each vert, with both windings and both
  edge orders, at two to four cuts.

- **An altered face with its corner count back (§7.0.3).**
  `quad_quad_shared_two_edges`, both shared edges cut under INNERVERT →
  **V 13 / E 19 / F 7** at two cuts and **V 17 / E 27 / F 11** at three. An
  implementation that abandons the first quad gives V 11 / E 15 / F 5 at two.

- **A shorter rim with every position it needs (§7.0.3).** Quads `(v0, v1, v2, v3)`
  and `(v4, v2, v1, v0)`, with `v0–v1`, `v1–v2` and `v0–v4` cut once under FAN →
  **V 8 / E 13 / F 6**. Skipping the first quad gives E 12 / F 5, and finding its
  verts by name gives E 14 / F 7.

- **The strip on an altered rim (§7.1).** `quad_triangle_shared_two_edges` with the
  triangle `(v0, v1, v2)` first and `v0–v1`, `v1–v2`, `v3–v0` cut →
  **V 10 / E 17 / F 8** at two cuts and **V 13 / E 21 / F 9** at three. Skipping the
  triangle gives E 15 / F 6 and E 20 / F 8. The other
  `subdivide_edges_strip_cuts*` arms cover a pentagon, verts made in pass three, a rim
  whose pairs are all dropped, and a first pair off the rim.

- **Crack-free shared edge at odd `cuts` (§9.5.4).** `two_quads_shared_edge`
  with the shared edge cut at `cuts = 3` → **V 9 / E 18 / F 10**: both
  faces take the 5-triangle odd fan off the same shared run, and the median
  cut vert double-hubs in *each* face (degree 6).

---

## 9. Deferred parameters (survey)

The following parameters modify the §3–§7 skeleton but are **not** part of
the core this guide develops. They are surveyed here so an implementor
knows what the full operator surface looks like, and each is tracked as a
separate parity row.

### 9.0 Which verts `smooth`, `fractal` and `use_sphere` move

The operator makes every new vert by cutting an edge: an input edge in pass two,
or an edge a pattern has just laid in pass three (§5.2.2, §5.4, §9.5.1, §9.5.2).
All three options are applied by one placement routine. It runs once for each new
vert and once more for each end of each input edge. A vert is displaced from the
two ends of the edge it is cut into, its *reference ends*:

| Vert | Reference ends `a`, `b` | Parameter `t` |
|---|---|---|
| Cut `i` of an input edge (§3.3) | the edge's first and second stored endpoints | `i/(N+1)`, or `0` if §3.2's map placed the cut |
| End of an input edge | the same two endpoints | `0` for the first, `1` for the second |
| Quad node `g[i][j]` (§9.5.1; at `N = 1` the centre `c` of §5.4) | the ends of bar `i`, `g[i][0]` and `g[i][N+1]` | `j/(N+1)` |
| Triangle node `t[i][j]` (§9.5.2) | the ends of bar `i`, `t[i][0]` and `t[i][i]` | `j/i` |
| INNERVERT's `c` (§5.2.2) | `m01` and `m12` | `1/2` |
| Corner on no input edge | – | not moved |

At `cuts = N`, INNERVERT makes `N` inner verts (§9.5.3.6). Each is cut once into the
middle of its own edge and follows the row for `c`, with that edge's ends. PATH and
FAN make no vert in pass three.

A cut placed by §3.2's `edge_percents` map has `t = 0` here, whatever its entry and
even when that is `1/2`. Its chord position is still the one the entry gives:

- With `smooth` and no `use_sphere`, the vert lands on the edge's first endpoint, up to
  rounding, at every falloff. Without `fractal`, the entry then decides only the layers.
- With `use_sphere`, it is projected from the entry's chord position. Without
  `fractal`, an entry of `1/2` gives the same result as no entry.
- With `fractal`, it moves as an evenly spaced cut at the same chord position would.
  With `smooth` as well and no `use_sphere`, the displacement sampled at the entry's
  chord position is added to the first endpoint.
- Its normal is the first endpoint's, renormalised. A bar that ends at the vert reads
  that normal. An entry of `1/2` can therefore move an interior vert under `fractal`,
  with or without `use_sphere`. Under `smooth` without `use_sphere` it also moves the
  rim vert itself.

```rust
struct ReferenceEnd { co: Vec3, no: Vec3 }

/// `chord` is where §3 puts the vert. For an end of an input edge it is the
/// vert's own input position.
fn placed_position(chord: Vec3, t: f32, a: ReferenceEnd, b: ReferenceEnd) -> Vec3 {
    let mut position = chord;
    if use_sphere {
        position = chord * (smooth / length(chord));             // §9.4.1
    } else if smooth != 0.0 {
        position = smooth_position(a, b, t);                     // §9.1.2, §9.1.3
    }
    if fractal != 0.0 {
        // §9.2.3: adds three components one after another.
        position = add_jitter(position, chord, distance(a.co, b.co), a.no, b.no);
    }
    position
}
```

The order of operations matters under `fractal` (§9.2.5). In §9, `lerp(a, b, t)` is
`(1 − t)·a + t·b`, and `normalize(v)` multiplies `v` by `1/length(v)`, or gives the
zero vector when the squared length is `1e-35` or less. A chord position is
computed differently: cut `i` lies at `p + (b − p)·f_i`, where `p` is the chord
position of the cut before it (`a` for the first) and `f_i` is §3.3's factor.

**Writes are deferred.** The routine reads the verts' positions and writes its
result to a separate store.

1. During pass two every position read is an input position or a chord position
   between input positions. The end of several input edges is written once for
   each of them, and the last write wins: that of the last such edge in mesh edge
   order (§3).
2. After the last input edge is cut, the stored positions of all verts are copied
   to the mesh together.
3. In pass three the ends of a bar, or of INNERVERT's corner cut, are rim verts at
   their *displaced* positions. The chord positions of the verts cut into it run
   between those, by the repeated lerp of §3.3. The routine displaces these new
   verts from there. It does not move the rim verts again.
4. After the last face, the stored positions are copied once more.

A fill therefore displaces an interior vert twice over: its chord follows the
displaced rim, and it is then displaced from that chord. Blending the face's
corners and then displacing the blend gives other positions. On a unit quad whose
neighbour across one side is folded up by 60°, with current vertex normals, one
cut with `smooth = 1` puts the centre 0.134 below the quad's plane, while the blend
of the corners stays in it.

**Normals.** The routine reads the normals stored on the reference ends. An input
vert has the normal the caller left on it ([`../BMESH.md`](../BMESH.md) §11.3). A
new vert is given one as soon as it is placed:

```rust
new_vert.no = normalize(lerp(a.no, b.no, t)); // the zero vector if the lerp is zero
```

This is the normal a bar reads at its ends in pass three. It is not recomputed
from the displaced positions or from any face. The operator recalculates all
normals only when it returns.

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
lands. §9.0 lists the verts it is applied to. Every topology rule of §3–§7 (which
edges are cut, which faces re-split, fragment counts) is unchanged. The §3 chord
position is the `smooth = 0` instance of the rule below; the whole offset scales
linearly in `smooth`, so `smooth = 0` recovers the flat midpoint exactly.

A cut placed by `edge_percents` is the exception. Its `t` here is 0 (§9.0), so
`co_flat` is the first endpoint, and any non-zero `smooth` puts the vert there, up to
rounding, on flat geometry and with zero stored normals too. At `smooth = 0`
this step is skipped, and the vert keeps §3.2's position. "The chord" and "the §3
midpoint" below mean a cut without an entry.

#### 9.1.1 Inputs the placement reads

The routine places a vert cut into an edge with ends `v_a` and `v_b` at parameter
`t`. These come from the §9.0 table: for a rim vert the input edge's endpoints, for an interior
vert the ends of its bar, at their displaced positions and with the normals given
them in pass two.

- `co_a = v_a.co`, `co_b = v_b.co` — the endpoint positions. The flat
  chord position is `co_flat = lerp(co_a, co_b, t)` (the §3 midpoint).
- `no_a = v_a.no`, `no_b = v_b.no` — the endpoint **vertex** normals.
  The weighting convention here is load-bearing for floating-point parity
  and is given in [`../BMESH.md`](../BMESH.md) §11.2.1: BMesh uses the **angle-weighted**
  (Thürmer–Wüthrich) vertex normal — the incident face normals summed
  with each weighted by the *interior corner angle* the vertex subtends
  in that face, then renormalised — **not** an area-weighted or a plain
  unweighted average. These are the load-bearing inputs: the curved
  target is derived entirely from how `no_a` and `no_b` lean relative to
  the chord direction, so the weighting choice changes the bulge
  direction even at otherwise-identical geometry.
- `smooth` (the scalar parameter), `smooth_falloff` (a curve enum), and
  `use_smooth_even` (a bool) — the three knobs this row tracks.

BMesh reads the endpoints' stored normals `v.no` as the caller left them. The
operator does not recompute them before placement; the framework refreshes
normals only on return ([`../BMESH.md`](../BMESH.md) §11.3). An implementation
that recomputes the endpoint normals inside the operator matches BMesh only
when the caller's stored normals were current. With zero stored normals the
§9.1.2 guards return the chord, so `smooth` has no effect; the §9.2.3.4 frame
falls back to the `x` and `y` axes with no normal term, so the fractal jitter
lands in `xy`. With `smooth = 0` and `fractal = 0` no position depends on the
normals.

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
radius, **not** "lerp along the chord, then push out along the average
normal." The rest of this subsection derives that arc from its defining
conditions and states the interpolation rule and the degeneracy fallbacks.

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
radius to each end runs along that end's respected normal — that
is what makes the arc tangent to the surface there. Within the arc plane
this is two linear constraints, one per endpoint: the centre lies on the
line through `start` along the in-plane part of `normal_at_start`, and on
the line through `end` along the in-plane part of `normal_at_end`. A third
constraint pins the result into the arc plane itself. Solving the three
together gives the centre. The conditions fix the point, but the order of
operations fixes its last bits, which `fractal` magnifies (§9.2.5). Evaluate it in
single precision as written:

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

    // Centre = the point where three planes meet. Each plane is held as its
    // normal and an offset:
    //   - centre lies on the line through `start` along normal_at_start
    //   - centre lies on the line through `end` along normal_at_end
    //   - centre lies in the arc plane itself.
    let plane_start = cross(arc_plane_normal, normal_at_start); // already in the arc plane
    let plane_end = cross(arc_plane_normal, normal_at_end);
    let offset_start = -dot(plane_start, start);
    let offset_end = -dot(plane_end, end);
    let offset_arc = -dot(arc_plane_normal, end);
    let (p, q, r) = (plane_start, plane_end, arc_plane_normal);
    let det = p.x * (q.y * r.z - q.z * r.y)
            - q.x * (p.y * r.z - p.z * r.y)
            + r.x * (p.y * q.z - p.z * q.y);
    if det == 0.0 {
        return lerp(start, end, t); // exactly zero, no tolerance
    }
    let arc_center = (cross(r, q) * offset_start
                    + cross(p, r) * offset_end
                    + cross(q, p) * offset_arc) * (1.0 / det);

    // Two radius vectors out of the centre, one to each endpoint.
    let radius_vec_start = start - arc_center;
    let radius_vec_end   = end   - arc_center;
    let radius_at_start = length(radius_vec_start);
    let radius_at_end   = length(radius_vec_end);
    let unit_radius_start = normalize(radius_vec_start);
    let unit_radius_end   = normalize(radius_vec_end);

    // Sweep DIRECTION by great-arc interpolation; blend RADIUS LINEARLY.
    match slerp_unit(unit_radius_start, unit_radius_end, t) {
        Some(swept_direction) =>
            arc_center + swept_direction * lerp(radius_at_start, radius_at_end, t),
        // Endpoints diametrically opposite: no unique sweep, go straight.
        None => lerp(start, end, t),
    }
}
```

Three details are easy to get wrong:

- **The radius is `lerp(radius_at_start, radius_at_end, t)`.** The two radii of a
  one-sided arc are equal except for rounding.
- **The chord direction is `normalize(start − end)`** — start minus end —
  and that one sign convention has to flow through every step. It sets the
  sign of `arc_plane_normal`, which all three planes share; flipping it for
  some steps but not others computes a different centre. Keep the single
  `start − end` convention everywhere.
- **A small arc is laid straight.** With `c` the dot product of the two unit
  radius vectors and `θ = acos(c)`, the sweep is

  ```rust
  let (w_start, w_end) = if c.abs() < 1.0 - 1.0e-4 {
      (((1.0 - t) * theta).sin() / theta.sin(), (t * theta).sin() / theta.sin())
  } else {
      (1.0 - t, t)
  };
  let swept_direction = unit_radius_start * w_start + unit_radius_end * w_end;
  ```

  and is not renormalised. It has no unique direction when `c < −1 + f32::EPSILON`.
  Below `θ ≈ 0.0141` the linear weights apply, and since the two radii of a
  one-sided arc are equal, the point lands on the chord. `θ` is twice the angle by
  which the endpoint's normal leans out of the plane perpendicular to the chord,
  so a lean under about 0.0071 radians (0.4°) gives no bow. A sweep that
  renormalises, or keeps the sines down to a smaller angle, moves `co_curved` off
  the chord by up to about 0.0018 of the edge's length there, which a centre cut
  doubles (§9.1.3).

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
whose normal is `chord_dir`, computed as `n − chord_dir·(2·(n·chord_dir))`. Note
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
   | `SMOOTH` (default) | smoothstep `3v² − 2v³`, evaluated as `3.0*v*v - 2.0*v*v*v` | gentle S-curve taper |
   | `SPHERE` | `sqrt(2v − v²)` | rounder, fuller near the ends |
   | `ROOT` | `sqrt(v)` | fast rise, full early |
   | `SHARP` | `v²` | slow rise, pinched |
   | `LINEAR` | bypassed — `factor` held at `1.0` | uniform full offset, no taper |
   | `INVERSE_SQUARE` | `v·(2 − v)` | less full than SPHERE for `0 < v < 1`: `0.889` against `0.943` at `v = 2/3` |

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
   foreshortens, i.e. `1 / cos(half-angle between no_a and no_b)`. It is computed
   as `1 / |dot(no_a, normalize(no_a + no_b))|`, or `1` when that dot product is
   below `1e-8` in magnitude. This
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

The new vert's own normal is the renormalised lerp of the endpoint normals at `t`
(§9.0). An interior vert's bar reads it.

#### 9.1.4 What `smooth` does *not* touch

- **Topology.** `smooth` moves verts; it never changes which faces
  re-split or how (§4–§7). A `smooth`-on subdivide of a quad is the same
  fragment set as `smooth = 0`, with the inserted verts displaced.
- **Attribute interpolation.** Per-vert / per-loop CD is still the §7.2
  along-edge lerp at `t`; the smooth offset is a *position* displacement
  only and does not re-weight customdata.
- **Input verts.** The routine runs on the ends of the input edges too (§9.0), at
  `t = 0` and `t = 1`, where the arc passes through the end itself. They keep
  their positions up to float rounding, which can reach a few 1e-5 on an arc of
  large radius.

Interior verts of a filled face do move, by the same rule as rim verts.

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
slightly different direction even with identical positions.

**The convention is the angle-weighted vertex normal** of
[`../BMESH.md`](../BMESH.md) §11.2.1 and §11.2.2: the sum of the unit normals of the
faces around the vertex, each weighted by the face's corner angle there. Those
sections give the arc cosine, the order of the sum and the fallback to the
normalised position. A backend that follows them has the same bits in `no_a` and
`no_b` as BMesh.

An A/B test should also use a fixture whose endpoint normals are unambiguous, so
that another weighting moves the cut far beyond the position tolerance. A clean
dihedral fold is one: the normal of a crease vert bisects the fold, and that of
every other vert is its face's normal.

The §9.2 fractal path and the §9.1.3 even-offset factor read the same `no_a` and
`no_b`.

The operator reads stored normals (§9.0), so the A/B tests refresh every vertex
normal on both sides before it runs.

The tests in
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

These compare loopmesh with BMesh on one rim cut. The
`subdivide_edges_*_smooth_moves_*` tests do so for the interior verts of a filled
quad and triangle and for INNERVERT's `c`, and
`subdivide_edges_smooth_keeps_a_nearly_flat_edge_straight` for the small-arc rule
of §9.1.2.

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
set* as the chord-only core, with the inserted verts and the ends of the cut
edges displaced (§9.0). So like
those rows it is observable as a **position-axis** difference, caught by
the position-bucketing canonical form (`MESH_COMPARISON.md`) with no
canonical-form extension needed.

The defining property — and what makes this row A/B-pinnable despite the
randomness — is that the displacement is a deterministic function of `seed`, the
vert's chord position and its reference ends (§9.0), *not* a running RNG stream
consumed one draw per vert. The `seed` feeds the RNG exactly **once**, to derive a
single fixed 3-vector offset; every per-vert displacement is then a
deterministic noise sample at the vert's (offset) chord position. Two runs on the
same mesh with the same `seed` therefore give identical displacements. No random
state passes from one vert to the next. This is the whole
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

§9.0 lists the verts this is applied to: every vert the operator makes, on the rim
and inside a filled face, and both ends of every input edge. For each, let `co_a`,
`co_b` and `no_a`, `no_b` be the positions and stored normals of its reference
ends, and `chord` its chord position. The displacement is built from a turbulence
noise sample at `chord` and is added to the position §9.1 or §9.4 gives (§9.2.6).

**1. Magnitude scale.** The displacement scales with the distance between the
reference ends, so the jitter is proportional to local feature size (a short
edge jitters less than a long one). For an interior vert that is the length of its
whole bar, between its displaced ends:

```rust
let edge_len = length(co_a - co_b);
let fac = fractal * edge_len;
```

**2. Sample point.** Shift the vert's chord position by the per-operator
`fractal_offset` and scale the whole thing by `10.0` (a fixed frequency
constant — larger means higher-frequency noise):

```rust
let sample = (chord + fractal_offset) * 10.0;
```

The sample point is the chord position also when `smooth` or `use_sphere` has
moved the vert off it. Because `fractal_offset` is a per-operator constant
(§9.2.1), the same seed always samples the same noise field.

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
backend that reproduces them lands every rim vert in the same `1e-5`
position bucket as BMesh (the bit-exact tier of §9.2.5; §9.2.5 covers interior
verts).

**4. Displacement basis.** The three components are applied along a frame
derived from the **average of the two endpoint vertex normals**. The frame
is built by a fixed closed-form construction (§9.2.3.4), *not* by a
least-aligned-axis cross-product:

```rust
let normal = 0.5 * (no_a + no_b);            // NOT renormalised — see note
let (base1, base2) = tangent_frame(normal);  // §9.2.3.4 — see length caveat

co += normal * tvec[0];
co += base1  * (tvec[1] * (1.0 - along_normal));
co += base2  * (tvec[2] * (1.0 - along_normal));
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

##### 9.2.3.3 The ends of an input edge

The interior verts of a filled face follow §9.0 without further rules. On an input
edge the displacement of §9.2.3 is applied to two populations:

1. **Each inserted midpoint** of the cut edge — the obvious case, displaced
   as it is created (the noise sample reads its chord position).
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
  branch does). So for a fractal-only run the `0` / `1.0`
  endpoint factor changes nothing; it matters only when `smooth ≠ 0` is also
  active (§9.2.6), where the endpoint's smoothed position would be its own
  input position anyway (`perc = 0`/`1.0` ⇒ no off-chord smoothing of the
  corner).

**The shared-endpoint rule — overwrite, not accumulate.** A corner vert is
typically an endpoint of *several* cut edges at once (e.g. every edge of a
fully-cut quad shares its four corners with two cut edges each). The
displacement is **not summed** across those edges. Because the routine
writes to the deferred store of §9.0 and always reads
the corner's *unchanged* input `v.co` for the noise sample, each cut edge
that touches the corner **recomputes the corner's displaced position from
scratch and overwrites the stored position**. The result is therefore the
displacement contributed by the last cut edge at that corner in the mesh's edge
iteration order, the order the edges are cut in (§3). It is a single application,
not a running sum, and the order of the caller's list does not matter.

Two consequences an implementor must reproduce for bit parity:

- The corner's noise `tvec` is **the same regardless of which edge wrote
  it**, because the sample point `(v.co + fractal_offset)·10` depends only
  on the corner's own unchanged position, which every incident edge sees
  identically. What *does* vary per edge is the magnitude/frame: `fac` (the
  edge length) and the `normal`/`base1`/`base2` frame (the edge's averaged
  endpoint normal). So the surviving displacement is `tvec`-from-the-corner
  scaled by the **last incident edge's** length and projected onto the
  **last incident edge's** frame.
- The mesh's edge order is therefore observable at a shared corner whenever its
  cut edges differ in length or in averaged normal. On a `2 × 1` rectangle whose
  edges are stored `3–0`, `0–1`, `1–2`, `2–3`, vert 0 moves by the long edge
  `0–1`, twice as far as the short edge `3–0` alone would move it, even when the
  caller lists `0–1` first. On a flat square every edge has the same length and
  averaged normal, so the choice of edge changes nothing.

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

        // Second tangent: `normal × base1`, from the finished base1.
        // Length is |normal| (not unit) — see the caveat below.
        let lifted_perp = [
            -nz * in_plane_perp[1],
            nz * in_plane_perp[0],
            nx * in_plane_perp[1] - ny * in_plane_perp[0],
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
  §9.2.3-step-4 caveat: do not re-normalise `base2`. The code above computes it
  from `base1`, which rounds differently from the closed form.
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
that the displaced verts include the cut edges' original endpoints as well as every
inserted vert — a bit-exact port must displace the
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

**Rounding inside a fill.** An interior vert samples the noise at a chord position
that depends on displaced rim positions. The noise is steep: its 16 octaves each
add a slope of the same size, so a last-bit difference at the rim grows by one or
two orders of magnitude in the interior. With `smooth` as well, evaluating the arc
centre of §9.1.2 in another order of operations moved the rim by up to 7e-5 and
some interior verts by up to 0.04 in random runs. Compare fixtures whose arcs are
well conditioned (a fold of tens of degrees), or allow for this.

The A/B tests in `bmesh-compat-tests/tests/op_subdivide_edges.rs` cover a rim cut
on the flat `Fixture::quad` (`subdivide_edges_quad_fractal_*`), where the `+z`
normals take the degenerate branch of §9.2.3.4, and filled faces and INNERVERT on
a 60° fold (`subdivide_edges_*_fractal_moves_*`), where the normals diverge.

#### 9.2.6 Ordering with `smooth` and `use_sphere`

`fractal` is the last placement step. The base position comes from one of the three
branches of §9.4.3: `use_sphere` (radial snap), else `smooth ≠ 0` (the §9.1
offset), else the plain chord position. If `fractal ≠ 0`, the §9.2.3 displacement
is then added to it. So:

- `fractal` alone roughens the chord positions.
- `smooth` with `fractal` roughens the smoothed positions.
- `use_sphere` with `fractal` roughens the sphere positions, which leave the sphere
  again.

The noise is sampled at the chord position in all three cases, never at the base
position. On an input edge the chord positions do not depend on `smooth` or
`use_sphere`, so each rim vert and each edge end gets the same displacement vector
whichever branch placed it. Inside a filled face the options do change the
displacement, because the bar's ends and the chord between them have moved.

### 9.3 Corner strategies (`quad_corner_type`, `use_only_quads`)

The pattern gates `use_grid_fill` (§5.4 / §6.3 all-edges) and
`use_single_edge` (§5.1 / §6.1 one-edge) are **part of the core** — the
standard subdivide drives them on, and the §5 / §6 patterns are written for
that configuration. The remaining cases:

- **`quad_corner_type` default strategy** (`STRAIGHT_CUT`) for the
  quad-two-adjacent case is **part of the core** and fully specified in
  §5.2.1 (one straight `m01–m12` corner cut → 1 triangle + 1 pentagon,
  `+2V / +3E / +1F`). It is the default-parameter outcome, so an
  implementor must produce it for a defaults-driven subdivide; a backend
  that *declines* the adjacent case (inserting the two midpoints but
  laying no cut) diverges from BMesh at default params.
- **`quad_corner_type` non-default strategies** (`INNERVERT` / `PATH` /
  `FAN`) for the quad-two-adjacent case are specified in
  §5.2.2 (`INNERVERT`), §5.2.3 (`PATH`), and §5.2.4 (`FAN`) — each with
  its surgery order, fragment rings, and V/E/F deltas (INNERVERT
  V 7 / E 9 / F 3 with an inner vert; PATH and FAN both V 6 / E 8 / F 3
  with no inner vert). They share the §5.2.1 shared-corner anchor and the
  far corner `v3`, differing only in interior geometry: `PATH` chains the
  corner cut with a `v0–v2` second cut, `FAN` spokes both midpoints to
  `v3`, `INNERVERT` drops a vert on the corner cut and spokes it to `v3`.
  The tests `subdivide_edges_quad_two_adjacent_edges_innervert`, `_path` and `_fan`
  cover them at one cut. §9.5.3.6 gives them at any number of cuts.
- **`use_only_quads`** — restricts the per-face re-split to quad faces,
  skipping triangles and n-gons; used by loop-cut. The rule is the same at every
  cut count. The gate reads a face's corner count before any edge is cut, so a
  quad stays a quad however many cuts its edges get.

  The gate sits in front of the per-face dispatch (§4 / §5 / §6), *not*
  in front of the per-edge midpoint insertion (§3). The two passes are
  independent: every cut edge gains its midpoint and is halved by §3
  regardless of `use_only_quads`, because midpoint insertion walks the
  cut-edge set, not the touched-face set. The gate then filters the
  per-face pass — when a touched face has a corner count other than 4,
  that face is dropped from re-split dispatch and left as a flat-cornered
  n-gon: the §3 midpoint(s) dangle as 180° corners on its rim, exactly
  the same "midpoint inserted, no interior connection" outcome as a
  gate-off face (the §1 pattern-gating note). Unlike a gate-off face it is
  skipped before the record decision of §4.4, so pass one does not record it
  and it gets no re-split mark. A touched *quad* still
  re-splits by its normal §5 pattern (§5.1 one-edge, §5.2 two-edge,
  §5.4 four-edge).

  The discriminating configuration is a cut edge **shared between a quad
  and a non-quad**. The shared midpoint is created once by the kernel
  edge-split and is seen by both faces' loop cycles (the §2 / §4
  shared-edge contract), so the strip stays crack-free. With
  `use_only_quads` on, the quad side re-splits (its §5.1 one-edge
  pattern fires off the shared midpoint) while the non-quad side is left
  flat — the midpoint sits as a 180° corner on the non-quad's rim, raising
  its corner count by one but not splitting it.

  With `use_only_quads` **off** (the default), what changes depends on the
  non-quad:

  - A triangle re-splits off the shared midpoint (§6.1, with `use_single_edge`
    on), so the mesh differs. So does a triangle or n-gon with two cut edges
    that the fallback splits (§7.1).
  - An n-gon with one cut edge, or with three or more, stays flat either way
    (§4.3). The mesh is the same and only `geom.out` differs: it lists the n-gon
    with the option off and leaves it out with it on.
- The **`use_grid_fill` fill shape for `cuts ≥ 2`**: with the flag on, the
  fully-cut quad's fill deepens from the `cuts = 1` one-inner-vert plus to
  the regular `(N+1) × (N+1)` grid (§9.5.1). With it off, the fully-cut
  face is left flat at *any* `cuts` — off is "no fill", not "a coarser
  fill" (§9.5.3.5).

### 9.4 `use_sphere`

`use_sphere` re-purposes the operator into the **dome / to-sphere** builder
that the spherical primitive constructors lean on: rather than leave each
newly-cut vert on its chord, it **projects that vert radially onto a
sphere** centred at the mesh origin, and the ends of the cut edges with it.
Feed it a coarse polygonal cage whose corners already sit on (or near) that
sphere, subdivide every edge, and the inserted verts bulge outward to the
sphere surface — turning a coarse cage into a finer dome. It turns a cube into a
sphere, and [`CREATE_ICOSPHERE.md`](CREATE_ICOSPHERE.md) uses it for every level above 1, in one
call.

Like §9.1's `smooth`, this is a **placement rule layered on top of §3** —
it changes *only where the inserted verts land*, never the per-face
dispatch. Every topology rule of §3–§7 (which edges are cut, which faces
re-split, fragment counts, the §9.5 multi-cut lattices) is unchanged; a
`use_sphere` subdivide produces the *same fragment set* as the chord-only
core, with the inserted verts and the ends of the cut edges moved onto the
sphere.

#### 9.4.1 The projection

The sphere is **centred at the mesh origin `(0, 0, 0)`** — there is no
separate centre input; the operator does not compute a bounding-box or
centroid centre. Its **radius is the `smooth` parameter value**. `smooth`
is overloaded here: in the §9.1 path it is the off-chord offset gain, but
under `use_sphere` the §9.1 path is *not run* (see §9.4.3) and `smooth`
instead supplies the target radius.

For each vert of the §9.0 table at chord position `co_chord` (for an interior
vert, between the projected ends of its bar; for the end of an input edge, its own
position), the projected position is

```rust
let radius = smooth;                 // the `smooth` parameter, reused as radius
let co_sphere = co_chord * (radius / length(co_chord)); // one division, then one multiplication
```

i.e. keep the vert's **direction from the origin** and reset its **distance
from the origin** to `radius`. The direction is read from the vert's
*current* (chord) position, so a vert that already lies on the ray from the
origin through its final sphere point lands exactly right; one that sits
inside the sphere is pushed out along its own radial, and one outside is
pulled in. This is a pure radial snap — no normal, no tangent, no arc.

A chord position at the origin has no direction. When its squared length is
`1e-35` or less, the vert is placed at the origin. Cages whose corners straddle the
origin symmetrically (a cube centred on the origin) are fine in practice
because no *edge midpoint* of such a cage lands on the centre.

#### 9.4.2 Which verts move (and the radius=`smooth` overload)

Every vert of the §9.0 table is projected:

- every rim cut vert, single- and multi-cut,
- every interior vert of a filled face and INNERVERT's `c`, and
- both ends of every input edge.

A corner on no input edge stays where it is. An input corner on the sphere of
radius `smooth` is projected onto itself, up to rounding, if `smooth` is positive. With a
negative `smooth` it goes to the opposite point. The icosahedron of
[`CREATE_ICOSPHERE.md`](CREATE_ICOSPHERE.md) §2.1 is slightly inside the sphere, so its corners move. A corner off the sphere moves
onto it: with `smooth = 1.5`, a cut edge's end at `(1.3, 1.2, 1.0)` goes to
`(0.960, 0.886, 0.738)`.

The `smooth`-as-radius overload has a sharp consequence: `use_sphere` with
`smooth = 0` collapses every vert in that list onto the origin (radius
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
radial snap first, then the noise displacement on top, sampled at the chord
position, §9.2.6). `use_sphere` and
`fractal` are therefore *not* mutually exclusive; only `use_sphere` and the
§9.1 `smooth` offset are.

#### 9.4.4 Single-cut vs multi-cut

The projection composes with `cuts` as §9.0 describes:

- **Single cut (`cuts = 1`).** The midpoint and both ends of each input edge are
  projected. The §5 / §6 re-split then connects the midpoints as usual. A fully cut
  quad's inner vert starts at the middle of the bar between two projected rim verts
  and is projected from there, not from the quad's centroid.
- **Multi-cut (`cuts = N`).** Each of the `N` rim cuts per edge is projected from
  its chord position between the input ends. Each interior node is projected from
  its chord position on its bar, between two projected rim verts. That is not the
  projection of the bilinear or barycentric blend of the corners, except where the
  cage is symmetric enough for both to lie on one ray.

A shared edge's cut verts are made once and projected once, so the domes of its
two faces meet on the sphere (§2 / §9.5.4).

The canonical comparison (§8) sees a `use_sphere` run as the same topology as the
chord-only run with verts in different position buckets.

#### 9.4.5 A/B-pinning notes

The projection is a deterministic function of each inserted vert's chord
position and the scalar radius — no RNG, no normals (contrast §9.1, whose
bulge direction reads the endpoint vertex normals and so depends on the
vertex-normal convention of §9.1.5). So a `use_sphere` subdivide is
bit-stable up to the canonical position quantum, and two backends that
share the "normalise-then-scale-by-`smooth`, origin-centred" rule and the order of
§9.0 land every vert in the same bucket. There is **no** vertex-normal-convention
subtlety to reconcile here, which makes `use_sphere` a *cleaner* position
pin than `smooth`.

The tests in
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

The cages of these tests have their corners on the sphere, so they do not show the
projection of the edge ends. `subdivide_edges_quad_cuts{1,2}_use_sphere_projects_the_edge_ends`
use a cage whose corners are off it.

### 9.5 Multi-cut (`cuts ≥ 2`)

Multi-cut keeps everything about the single-cut operator — the same
per-edge midpoint phase (now §3.3, `N` evenly-spaced verts), the same
per-face dispatch key `(face corners, cut-edge mask)` (§4.1), the same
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
`bmesh-compat-tests/tests/op_subdivide_edges.rs` assert cross-backend. §9.5.3.6 is the
exception: it sets each corner type in turn.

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

**Construction.** The fill is a sequence of connects and edge cuts. That sequence
decides the integer values, the kept handle and the creation order below.

Let `c0` be the anchor (§4.2) and `c1`, `c2`, `c3` the other corners in loop order.
Every edge is cut, so the first rotation tried matches and `c0` is the corner that was
the face's first in pass one. If a neighbour has altered the rim, take every rim node
from its position in §7.0.3's table instead. Name the grid nodes `g[i][j]` with
`0 ≤ i, j ≤ N + 1`: `i` counts from the side `c3–c0` to the side `c1–c2`, and `j`
counts from the side `c0–c1` to the side `c2–c3`.

```text
   N = 2:

   c3 ------ g[1][3] -- g[2][3] ------ c2        c0 = g[0][0]
   |            |          |            |        c1 = g[3][0]
   g[0][2] - g[1][2] -- g[2][2] - g[3][2]        c2 = g[3][3]
   |            |          |            |        c3 = g[0][3]
   g[0][1] - g[1][1] -- g[2][1] - g[3][1]
   |            |          |            |        bar i runs upward,
   c0 ------ g[1][0] -- g[2][0] ------ c1        g[i][0] to g[i][3]
```

```rust
// Bars, from the side c0–c1 to the side c2–c3.
for i in 1..=n {
    let bar = connect(g[i][0], g[i][n + 1]);
    g[i][1..=n] = cut_edge(bar, g[i][0], n); // §3.3, with v_a = g[i][0]
}
// Cross edges, one column of cells at a time.
for i in 1..=n + 1 {
    for j in 1..=n {
        connect(g[i][j], g[i - 1][j]);
    }
}
```

Each connect is targeted per §7.0, first-named vert first. Bar `i` is cut before
bar `i + 1` is laid. At `N = 1` this is the §5.4 pair list.

**Corner and vertex data.** A cell corner at a source corner keeps the source
corner's value. A rim node gets the §3.3 blend of the two source corners on its
side, measured from that edge's first stored endpoint. An interior node `g[i][j]`
gets the §3.3 blend along bar `i`, with `g[i][0]` as `v_a` and `g[i][N+1]` as
`v_b`. In a layer that interpolates, all four cells around an interior node hold
the same value there. Vertex layers follow the same rule.

For a float layer the result is the bilinear blend of the four corners at
`u = i/(N+1)`, `v = j/(N+1)`, up to float rounding. An integer or byte-colour
layer can differ from that blend, because every cut rounds. Take corner values
`4, 27, 15, 54` for `c0..c3`, with each side's edge stored in loop order, at
`N = 3`:

```text
   side c0–c1, cut from c0:   4 | 10  16  22 | 27      g[1][0] = 10
   side c2–c3, cut from c2:  15 | 25  35  45 | 54      g[1][4] = 45
   bar 1, cut from g[1][0]:  10 | 19  28  37 | 45      g[1][3] = 37
```

One bilinear blend gives 36 at `g[1][3]`.

**Positions.** With `smooth`, `fractal` and `use_sphere` off, an interior node lies
at the bilinear blend of the corner positions, up to float rounding. With any of
them on it is placed from the ends of its bar as §9.0 gives.

**The cell that keeps the source face's handle** is the one at `c2`, the corner
opposite `c0`, at every `N`. A connect leaves the carrier's handle on the side
that runs forward from the first-named vert (§7.0.1). Each bar therefore takes
the `c0` side off as a new face, and each cross edge takes off the cell nearer
the side `c0–c1`. The other `(N+1)² − 1` cells are new faces. They are the ones
in `geom_inner.out`, and they are not selected when the source face was.

**Refused connects.** The kept cell and the creation order below hold when every
connect lands on a fragment of this face (§7.0). A refused cross edge is skipped.
If a bar is refused, it is not cut and the next bar is laid; skip the cross edges
that name its missing nodes. The reference has no defined result for that last
case.

**Creation order.** The source face and the rim already exist when the fill
starts: the rim was made in pass two (§3). The fill then creates:

- **Verts:** bar by bar, `g[i][1]` to `g[i][N]`.
- **Edges:** for each bar, the connect's edge and then `N` more. The connect's
  edge ends up as the last piece, `g[i][N]–g[i][N+1]`. The others are
  `g[i][0]–g[i][1]` up to `g[i][N−1]–g[i][N]`. The cross edges follow in loop
  order. Each edge stores its endpoints in the order written here, a cross edge
  as `g[i][j]–g[i−1][j]`.
- **Faces:** one per bar, which ends up as the cell between bars `i − 1` and `i`
  on the side `c2–c3`, with the side `c3–c0` as bar 0. Then one per cross edge:
  the cell with corners `g[i−1][j−1]`, `g[i][j−1]`, `g[i][j]` and `g[i−1][j]`.

When several faces are filled, each fill finishes before the next begins, in the
last-recorded-first order of §4.4.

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

**Construction.** Let `c0` be the anchor, as in §9.5.1, and `c1`, `c2` the other two
corners in loop order. On an altered rim the nodes again come from §7.0.3's table. Name
the lattice nodes `t[i][j]` with `0 ≤ i ≤ N + 1` and `0 ≤ j ≤ i`. Row 0 is `c2`, row
`N + 1` is the side `c0–c1`, and `j` counts from the side `c2–c0` to the side
`c1–c2`.

```text
   N = 2:
                      t[0][0]                       c0 = t[3][0]
                     /       \                      c1 = t[3][3]
                 t[1][0] -- t[1][1]                 c2 = t[0][0]
                /       \  /       \
            t[2][0] -- t[2][1] -- t[2][2]           bar i runs along row i,
           /       \  /       \  /       \          t[i][0] to t[i][i]
       t[3][0] -- t[3][1] -- t[3][2] -- t[3][3]
```

```rust
// Bars, parallel to the side c0–c1, starting next to c2.
for i in 1..=n {
    let bar = connect(t[i][0], t[i][i]);
    t[i][1..i] = cut_edge(bar, t[i][0], i - 1); // §3.3, with v_a = t[i][0]
}
// Two connects per piece of bar i, zigzagging along the strip below it.
for i in 1..=n {
    for j in 0..i {
        connect(t[i][j], t[i + 1][j + 1]);
        connect(t[i][j + 1], t[i + 1][j + 1]);
    }
}
```

Bar `i` is cut `i − 1` times, not `N` times, so bar 1 is not cut. At `N = 1` this
is the §6.3 pair list.

**Corner and vertex data.** The rule is §9.5.1's. Source corners keep their
values, a rim node is the §3.3 blend along its side from that edge's first stored
endpoint, and an interior node is the §3.3 blend along its bar, from `t[i][0]`
to `t[i][i]` with `i − 1` cuts. In a layer that interpolates, all six cells
around an interior node hold the same value there.

For a float layer that is the barycentric blend of the three corners, up to
float rounding, with weights `(i − j)/(N+1)` for `c0`, `j/(N+1)` for `c1` and
`(N + 1 − i)/(N+1)` for `c2`. An integer or byte-colour layer can differ from
it. Take corner values `24, 10, 48` for `c0..c2`, with each side's edge stored in
loop order, at `N = 2`:

```text
   side c2–c0, cut from c2:  48 | 40  32 | 24      t[2][0] = 32
   side c1–c2, cut from c1:  10 | 23  36 | 48      t[2][2] = 23
   bar 2, cut from t[2][0]:  32 | 28 | 23          t[2][1] = 28
```

One barycentric blend gives 27 at `t[2][1]`.

**Positions.** With `smooth`, `fractal` and `use_sphere` off, an interior node lies
at the barycentric blend of the corner positions, up to float rounding. With any of
them on it is placed from the ends of its bar as §9.0 gives.

**The cell that keeps the source face's handle** is the one at `c0`, the
pattern's first corner, at every `N`. Each bar takes the `c2` side off as a new
face, which leaves the handle on the strip along `c0–c1`. The first connect in
that strip leaves it on the triangle at `c0`. The quad keeps its handle at the
opposite corner instead (§9.5.1). The other cells are new faces, in
`geom_inner.out` and not selected.

**Refused connects.** As in §9.5.1, the kept cell and the creation order hold when
every connect lands on a fragment of this face. If a bar is refused, the fill
stops there and keeps the bars already laid, with their cuts. No zigzag edge is
laid. This applies at `N = 1` too, where a refused first bar leaves the triangle
whole. If a zigzag connect is refused, skip it; the reference has no defined
result for that case.

**Creation order**, after the source face's handle and the rim:

- **Verts:** bar by bar, `t[i][1]` to `t[i][i−1]`.
- **Edges:** for each bar, the connect's edge, which ends up as the last piece
  `t[i][i−1]–t[i][i]`, and then `t[i][0]–t[i][1]` up to `t[i][i−2]–t[i][i−1]`.
  The zigzag edges follow in loop order. Each edge stores its endpoints in the
  order written here, a zigzag edge with its bar `i` vert first.
- **Faces:** one per bar, which ends up as the triangle `t[i−1][0]`, `t[i][0]`,
  `t[i][1]`. Then two per pass of the inner zigzag loop: first the triangle
  `t[i][j]`, `t[i][j+1]`, `t[i+1][j+1]`, then the triangle `t[i][j+1]`,
  `t[i+1][j+1]`, `t[i+1][j+2]`.

#### 9.5.3 Partially-cut faces — fans and mixed strips

The single-cut partial-cut patterns (§5.1 one-edge quad, §5.2 two-edge
quad, §5.3 three-edge quad, §6.1 one-edge tri, §6.2 two-edge tri)
generalise the same way: the cut edge's `N` midpoints fan or strip into
the interior rather than the single midpoint. But **the two fans differ**,
and §9.5.3.1 and §9.5.3.2 turn on the difference: the one-edge
*triangle* fan has a single hub, while the one-edge *quad* fan has **two**
hubs and a tie-break at the middle of the run.

##### 9.5.3.1 One-edge quad — the half-split two-hub fan

Label the quad `v0, v1, v2, v3` in loop order with the cut edge `{v0, v1}`
(§5's convention), and write `m_1 … m_N` for its `N` cut verts **in order
from `v0` toward `v1`** (so `m_i` sits at `t = i/(N + 1)` along the edge,
§3.3). The two corners *not* on the cut edge are the fan's two candidate
**hubs**:

- `v3` — the far corner adjacent to `v0` (the cut edge's first endpoint);
- `v2` — the far corner adjacent to `v1` (its second endpoint).

Every cut vert is connected into the interior. **Which hub it connects to
is decided by which half of the cut edge it lies in:**

> **The half-split rule.** Cut vert `m_i` connects to the hub on **its own
> side of the cut edge's midline**: to `v3` when `2i < N + 1` (it lies in
> the `v0` half), to `v2` when `2i > N + 1` (the `v1` half). The vert
> exactly **on** the midline — `2i = N + 1`, i.e. the median cut vert at
> `t = 1/2`, which exists **iff `N` is odd** — connects to **both** hubs.

That is the entire pattern. Note three consequences:

1. **`N = 1` is the median case.** The lone midpoint sits at `t = 1/2`, so
   it double-hubs and the quad becomes **3** fragments — which is exactly
   §5.1, recovered as the `N = 1` instance of this rule rather than as a
   special case.
2. **The rule is endpoint-symmetric.** Mirroring the cut edge (swapping
   `v0`/`v1`, hence `v3`/`v2`, and reversing the `m_i` order) maps the rule
   onto itself. So an implementation does **not** have to agree with any
   other on *which* endpoint it calls "first": the fan it produces is the
   same either way. (Two faces sharing a cut edge see it with opposite
   winding and still fan to congruent, crack-free results — §9.5.4.)
3. **The fragment count is not `N + 1`.** It is `N + 1` plus one extra
   fragment whenever `N` is odd, because the median vert lays down *two*
   connecting edges instead of one:

   ```text
   connecting edges  =  N + [N odd]
   fragments         =  N + 1 + [N odd]  =  2·⌈N/2⌉ + 1
   ```

The fan therefore alternates between two shapes as `N` grows. For **odd**
`N` the median vert splits the middle of the face into a triangle
`{m_med, v2, v3}` and every fragment is a triangle. For **even** `N` there
is no median vert, the two central cut verts hub on opposite corners, and
the middle fragment is a **quad** `{m_{N/2}, m_{N/2+1}, v2, v3}`:

[![Three cuts divide the bottom edge from v0 to v1. Four spokes split the face into five triangles. From left to right, m_1 joins v3, m_2 joins both hubs and m_3 joins v2.](../assets/illustrations/subdivide-edges-odd-fan-light.webp)](../assets/illustrations/subdivide-edges-odd-fan-light.webp)

*The heavy outline follows both spokes from the median cut `m_2`.
The uncut edge from `v2` to `v3` closes the middle triangle.*

<details markdown>
<summary>Text diagram</summary>

```text
  N = 3 (odd)  ->  4 connects, 5 fragments, all triangles

  v3 ---------------------------- v2
  | \ \                       / / |
  |   \   \               /   /   |
  |     \     \       /     /     |
  v0 ---- m_1 --- m_2 --- m_3 --- v1
```

</details>

Four strokes leave the rim, and no two cross: `m_1 -> v3` and `m_2 -> v3`
(both landing on the left hub), `m_2 -> v2` and `m_3 -> v2` (both landing on
the right hub). `m_2` is the median — `2i = 4 = N + 1` — so it is the one cut
vert with a stroke to *each* hub, and those two strokes are the sides of the
middle triangle `{m_2, v2, v3}`, whose third side is the uncut rim edge
`{v3, v2}`. Drop either of `m_2`'s strokes and that triangle merges with a
neighbour into a quad; drop them both and the fan is the wrong one.

[![Four cuts divide the bottom edge from v0 to v1. The spokes from m_1 and m_2 meet at v3. Those from m_3 and m_4 meet at v2, leaving two triangles on each side of a quad.](../assets/illustrations/subdivide-edges-even-fan-light.webp)](../assets/illustrations/subdivide-edges-even-fan-light.webp)

*The heavy span from `m_2` to `m_3` forms the base of the middle quad.
The two cuts connect to different hubs, leaving the quad intact.*

<details markdown>
<summary>Text diagram</summary>

```text
  N = 4 (even) ->  4 connects, 5 fragments: 4 triangles + 1 middle QUAD

  v3 ------------------------------------ v2
  | \ \                               / / |
  |   \   \                       /   /   |
  |     \     \               /     /     |
  v0 ---- m_1 --- m_2 --- m_3 --- m_4 --- v1
                  \_________/
                  the m_2-m_3 span: base of the middle QUAD
```

</details>

Again four strokes, but now a *different* four: `m_1 -> v3` and `m_2 -> v3`
(`2i = 2, 4 < N + 1 = 5`), `m_3 -> v2` and `m_4 -> v2` (`2i = 6, 8 > 5`).
No cut vert satisfies `2i = 5`, so **no** vert double-hubs and **nothing**
crosses the middle: the region between `m_2`'s stroke and `m_3`'s stroke is
left whole, and it is the quad `{m_2, m_3, v2, v3}` — bounded by those two
strokes, the rim segment `m_2 – m_3` below, and the uncut rim edge `{v3, v2}`
above. An interior edge anywhere in that region would be a fifth connect and
a sixth fragment, which the `F = 5` row below forbids.

The **fragment set** in full, for a lone quad at `cuts = N`. Each tuple is
written in the **parent face's winding**, in loop order — the parent's loop
cycle is `v0 → m_1 → … → m_N → v1 → v2 → v3`, and every tuple below is a
cyclic sub-order of it, per the face-split contract in
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8. The
consecutive-pair rows are keyed on the **same** `2i` test the surgery uses, so
an odd `N`'s median `m_k` (`2k = N + 1`) is deliberately counted in **both**
pair scans — it is the last vert hubbed on `v3` *and* the first hubbed on
`v2`:

| Fragment | Range | Count |
|---|---|---|
| `{v0, m_1, v3}` | always — the `v0` corner triangle | 1 |
| `{m_i, m_{i+1}, v3}` | each `1 ≤ i ≤ N−1` with `2(i+1) ≤ N + 1` (both hubbed on `v3`) | `⌊(N−1)/2⌋` |
| `{m_k, v2, v3}` | **odd `N` only** — the median triangle, `2k = N + 1` | `[N odd]` |
| `{m_{N/2}, m_{N/2+1}, v2, v3}` | **even `N` only** — the middle quad | `[N even]` |
| `{m_i, m_{i+1}, v2}` | each `1 ≤ i ≤ N−1` with `2i ≥ N + 1` (both hubbed on `v2`) | `⌊(N−1)/2⌋` |
| `{m_N, v1, v2}` | always — the `v1` corner triangle | 1 |

Summing (the middle row contributes exactly 1 either way):
`2 + 2·⌊(N−1)/2⌋ + 1 = 2·⌈N/2⌉ + 1 = N + 1 + [N odd]`. Spot-check
`N = 3`: the `v3` pair scan admits `i = 1` only (`2·2 ≤ 4`), the `v2` scan
admits `i = 2` only (`2·2 ≥ 4`), and `m_2` — the median — appears in **both**,
plus the median triangle. That is `1 + 1 + 1 + 1 + 1 = 5`, matching the `F = 5`
row below. (Reading the pair rows as a *partition* of the cut verts is the
mistake that yields 4 and loses the median triangle.)

**Which fragment keeps the parent face's handle** follows from the split order.
Each connect names its cut vert first, so the handle stays on the side toward
`v1` and ends on the corner triangle `{m_N, v1, v2}`. An odd `N`'s median lays its
`v3` connect before its `v2` connect, so the median triangle comes off as a new
face too. This holds when every connect lands on a fragment of this face (§7.0).
The canonical comparison ignores the handle (§8).

**Output-slot note (§1).** The fan is a corner-cut pattern, not a grid fill:
it marks **nothing** inner. Its connecting edges — *including the median's
second connect* — and its fragment faces are stamped neither inner nor
re-split, so they appear in **no** output slot. The only inner elements the
fan contributes are the `N` rim cut verts, which are inner by §3 (every
inserted cut vert is stamped inner at creation, whatever pattern later
consumes it). For a lone quad at `cuts = N` with one edge cut, the slots are
therefore `geom_split.out = {N verts, N+1 edges}` (the run plus the cut edge's
`N+1` segments), `geom_inner.out = {N verts, 0 edges, 0 faces}`, and
`geom.out = {N verts, N+1 edges, 1 face}` — **one** face, the re-split mark on
the parent handle, no matter how many fragments the fan produced. At `N = 1`
that is §1.1's pinned `{1V, 2E, 0F} / {1V, 0E, 0F} / {1V, 2E, 1F}`.

Counts over the lone quad base (4 V / 4 E / 1 F), all pinned against the
standard-subdivide BMOP:

| `cuts = N` | Verts `4 + N` | Edges `4 + 2N + [N odd]` | Fragments `N + 1 + [N odd]` | Shape |
|---|---|---|---|---|
| 1 | 5 | 7 | **3** | 3 tris (§5.1) |
| 2 | 6 | 8 | **3** | 2 tris + 1 quad |
| 3 | 7 | 11 | **5** | 5 tris |
| 4 | 8 | 12 | **5** | 4 tris + 1 quad |
| 5 | 9 | 15 | **7** | 7 tris |

(Euler check: `V − E + F = 1` for every row, as a disk must be.)

Sketched as an operator, the surgery is:

```rust
// The one-edge quad fan at `cuts = N`. `cut_verts[i]` is m_{i+1}
// (0-based), ordered from `v0` toward `v1`.
fn fan_one_edge_quad(v2, v3, cut_verts) {
    let n = cut_verts.len();
    for (zero_based, m) in cut_verts.iter().enumerate() {
        let i = zero_based + 1;              // 1-based position along the run
        if 2 * i <= n + 1 {                  // in the v0 half, or ON the midline
            connect(m, v3);
        }
        if 2 * i >= n + 1 {                  // in the v1 half, or ON the midline
            connect(m, v2);
        }
        // The two arms overlap on exactly one index — 2*i == n + 1, the median
        // vert of an odd run — and BOTH fire there. That extra connect is what
        // makes the fan's fragment count exceed N + 1.
    }
}
```

The `≤ / ≥` (rather than `< / >`) is the whole trick: the two conditions
are deliberately *not* a partition. They overlap on the single index
`2i = N + 1`, which exists only when `N` is odd, and that overlap is the
median vert's double-hub. `connect` is §7.0's: it splits the smallest face that
carries both verts, which after the first split is a fragment of the quad, and it
lays nothing when it is refused (§7.0.2).

**Why this matters for parity.** An implementation that connects each cut vert
to a single hub — "the nearest far corner", with no median tie-break — lays
`N` connects instead of `N + [N odd]`, so it produces `N + 1` fragments and
leaves the middle span un-fanned (a quad where the rule has two triangles at
odd `N ≥ 3`). Be precise about where that diverges:

- At **even** `N` the single-hub reading is *correct* — there is no median, the
  two rules coincide, and `N + 1` is the right answer. `cuts = 2` and `cuts = 4`
  therefore agree cross-backend and cannot discriminate.
- At **odd `N ≥ 3`** it is wrong by exactly one connect, hence one edge and one
  face: `N = 3` gives V 7 / E **10** / F **4** instead of V 7 / E **11** /
  F **5**. Both the edge count and the face count discriminate (§8) — the
  vertex set alone does not.
- At **`N = 1`** the single-hub reading is *also* wrong (it gives 2 fragments,
  not 3) — the lone midpoint *is* the median. It only looks correct in an
  implementation that additionally hard-codes §5.1 as a special case, which is
  the usual way this bug hides: the `N = 1` path is written from §5.1 and gets
  the double-hub for free, while the general `N` path is written from the
  single-hub reading and loses it again. So "everything below `N = 3` passes"
  is a property of that *pairing*, not of the single-hub rule, and it is why
  the first failing multi-cut row is `N = 3`.

The `N = 3` row above is the discriminating pin, and the `N = 5` row is the
one that stops the fix being special-cased at 3.

##### 9.5.3.2 One-edge triangle — the single-hub fan

The triangle's one-edge fan (§6.1 at `N = 1`) has **no** hub choice to
make: the only corner off the cut edge is the apex, so all `N` cut verts
connect to it. With the cut edge `v0–v1` and `m_1 … m_N` from `v0` toward `v1`, the
connects are `m_i — v2` for `i = 1 … N`, cut vert first. The handle ends on
`{m_N, v1, v2}`. Fragments: exactly `N + 1` triangles, for every `N`. Over
the lone triangle base: `3 + N` verts, `3 + 2N` edges, `N + 1` faces.
Pinned at `N = 2`: **V 5 / E 7 / F 3**; at `N = 3`: **V 6 / E 9 / F 4**.

This is the fan whose count really *is* `N + 1` — do not carry that
formula across to the quad (§9.5.3.1).

**Output-slot note (§1).** Like the quad fan, this is a corner-cut pattern and
marks **nothing** inner: its `N` spokes to the apex and its `N + 1` fragment
faces enter no slot. Inner is the `N` rim cut verts only, and `geom.out`
carries **one** face for the re-split triangle.

##### 9.5.3.3 Two-edge faces — the strip

A face with exactly **two** cut edges and no dedicated template (§4.3) —
the two-opposite-edge quad, the `STRAIGHT_CUT` two-adjacent-edge quad, the
two-edge triangle, an n-gon with two cut edges — is re-split by the
**generic strip** (§7.1). A quad with two adjacent cut edges under INNERVERT, PATH
or FAN has a template at every `N` and never reaches the strip (§9.5.3.6). The
strip zips the two runs of `N` cut verts together (first-of-one to
last-of-the-other, walking inward) and joins them by exactly `N` connecting cuts,
yielding exactly **`N + 1` fragments** for every `N`.
No hub, no tie-break, no odd/even asymmetry.

On a rim no earlier fill has altered, the one thing that can take that count away is
§7.1.1's dropped-connect precondition: each of the `N` pairs is dropped, independently,
if **any face other than the one being re-split carries both its endpoints at the moment
the face is reached**. The face then comes out with `N + 1 − dropped` fragments —
anywhere from `1` (every connect dropped, the face left un-split) to `N + 1`,
**including the values between**: a partially stripped face is a real,
reachable outcome (§7.1.3), and the verdict is a live-mesh query, not a
property of the input topology (§7.1.2). Reachable on ordinary manifold input
in every one of those forms — see §7.1.1–§7.1.3. If an earlier fill has altered the rim,
§7.1's search says which pairs are laid.

Pinned standard-subdivide outcomes: two-opposite-edge quad at `N = 2`
**V 8 / E 10 / F 3**, at `N = 3` **V 10 / E 13 / F 4**; two-adjacent-edge
quad (`STRAIGHT_CUT`) at `N = 2` **V 8 / E 10 / F 3**, at `N = 3`
**V 10 / E 13 / F 4**; two-edge triangle at `N = 2` **V 7 / E 9 / F 3**, at
`N = 3` **V 9 / E 12 / F 4**.

**Output-slot note (§1).** The strip is the one non-grid path that marks a
connecting **edge** inner: each of its `N` connects enters `geom_inner.out`
(§7.1). Its fragment **faces** are *not* inner, and — as everywhere — the
re-split face contributes one face to `geom.out`. So for a lone face with two
edges cut at `cuts = N`: inner = `{2N verts, N edges, 0 faces}`.

##### 9.5.3.4 Three-edge quad

The three-edge quad (§5.3) keeps its dedicated template at `cuts ≥ 2`.
Label the quad `v0, v1, v2, v3` in loop order with the **uncut** edge being
`{v3, v0}` (§5's convention, so the cut edges are `{v0,v1}`, `{v1,v2}`,
`{v2,v3}`), and name the three runs of cut verts, each **in loop order**:

- `a_1 … a_N` on `{v0, v1}` — ordered from `v0` toward `v1`;
- `b_1 … b_N` on `{v1, v2}` — the **middle** run, ordered from `v1` toward
  `v2`;
- `c_1 … c_N` on `{v2, v3}` — ordered from `v2` toward `v3`.

`b` is the middle run in the strong sense that its edge is the one flanked
by the other two cut edges; `a` and `c` are its **flanking runs**, and the
uncut edge `{v3, v0}` closes the rim from `c_N` back round to `v0`.

**The surgery — two passes.**

> **Pass 1 (the fanned pass).** Each middle-run vert `b_j` is joined
> **outside-in** to one of the flanking runs, chosen by which half of the
> middle run it lies in. The flanking run's vert is named first:
>
> ```text
>     a_{N+1−j} — b_j        when 2j ≤ N + 1     (the v1 half)
>     c_{N+1−j} — b_j        when 2j ≥ N + 1     (the v2 half)
> ```
>
> The two conditions are deliberately **not** a partition: they overlap on
> the single index `2j = N + 1`, which exists only when `N` is odd. That
> median `b_k` (`k = (N+1)/2`) therefore connects **twice** — once into each
> flanking run — for `N + [N odd]` connects in total.
>
> **Pass 2 (the strip pass).** The two flanking runs are then zipped
> directly to each other, outside-in, from the uncut edge inward:
>
> ```text
>     a_p — c_{N+1−p}        for  p = 1 … ⌊N/2⌋ + 1
> ```
>
> — `⌊N/2⌋ + 1` connects, **not** `N`. The zip stops at the innermost pair
> the fanned pass has not already walled off. (Running it further is not
> merely wasteful but a *no-op*: pass 1 has already separated `a_p` from
> `c_{N+1−p}` for every larger `p`, so no face carries the pair and §7.0's
> no-face clause applies. An implementation that runs the strip pass to
> `p = N` therefore still produces the right mesh — but only by accident,
> and only if it honours the no-op clause.)

Both passes lay ordinary connects, targeted per §7.0 (the smallest face
holding both endpoints). Pass 1 runs first, in ascending `j`, with the
`a`-side connect of an odd `N`'s median laid before its `c`-side connect;
pass 2 runs after, in ascending `p`. In every connect of both passes the vert written
first is the first-named one (§7.0.1).

Keep that order and that naming. While every connect lands on a fragment of this quad,
another choice gives the same fragments, but other stored edge ends, another creation
order and another piece with the source face's handle. When a neighbour holds both ends
of a connect it can give other fragments too, because the first-named vert settles a
carrier tie and decides which side keeps the carrier's handle.

**Creation order.** Each connect creates one edge, stored first-named vert first, and
one face. The table lists each face by the corners it ends with, for a quad whose
connects all land on its own fragments. The pass 1 connects run in ascending `j`, with
the median's `a` connect before its `c` connect.

| Connect | Face |
|---|---|
| `a_{N+1−j} — b_j`, with `2(j+1) ≤ N + 1` | `{a_{N−j}, a_{N+1−j}, b_j, b_{j+1}}` |
| `a_{N+1−j} — b_j`, the last one | `{a_k, b_k, c_k}` with `k = (N+1)/2` if `N` is odd, and `{a_{N/2+1}, b_{N/2}, b_{N/2+1}, c_{N/2}}` if `N` is even |
| `c_{N+1−j} — b_j`, with `j < N` | `{b_j, b_{j+1}, c_{N−j}, c_{N+1−j}}` |
| `c_1 — b_N` | `{b_N, v2, c_1}` |
| `a_1 — c_N` | `{v0, a_1, c_N, v3}` |
| `a_p — c_{N+1−p}`, with `p > 1` | `{a_{p−1}, a_p, c_{N+1−p}, c_{N+2−p}}` |

The source face's handle ends on `{a_N, v1, b_1}`, at every `N`.

**This is the §9.5.3.1 half-split rule's *shape*, not its rule.** Both use
the same `2·index ≤ / ≥ N+1` test and both double-connect a median at odd
`N`, which is why the two share an odd/even asymmetry and a `+[N odd]`
term. But §9.5.3.1's two targets are the quad's two far **corners** `v3` /
`v2`, held fixed for the whole run; here the two targets are *moving* verts
of the two flanking **runs**, indexed antiparallel (`N+1−j`). Nothing in
this template ever connects to a corner of the quad. Transplanting
§9.5.3.1's hubs literally reproduces the right V/E/F counts and the **wrong
mesh** — the counts cannot catch it, only the face-shape multiset (and the
`{v0, a_1, c_N, v3}` fragment) can.

At `N = 1` each run is one vert (`a_1 = m01`, `b_1 = m12`, `c_1 = m23`), the
median test `2·1 = 2 = N + 1` fires **both** pass-1 arms, and pass 2 runs
for `p = 1` only. The three pairs are `m01–m12`, `m23–m12`, `m01–m23` —
exactly §5.3's list.

At `N = 2` the median test fires no double-connect (`2j = 2` then `4`,
never `3`), so pass 1 is `a_2–b_1` and `c_1–b_2`, and pass 2 is `a_1–c_2`
and `a_2–c_1`:

[![Pass 1 joins a2 to b1 and c1 to b2. Pass 2 joins a1 to c2 and a2 to c1, leaving two triangles and three quads.](../assets/illustrations/subdivide-edges-strip-cuts-light.webp)](../assets/illustrations/subdivide-edges-strip-cuts-light.webp)

*Before the strip pass, the heavy diagonals from pass 1 cut off the corners at `v1` and `v2`. After pass 2, follow the three quads from the uncut side `v0`–`v3` across the two heavy cuts, first `a1`–`c2` and then `a2`–`c1`.*

<details markdown>
<summary>Text diagram</summary>

```
   v3---c2----c1----v2
   |     |     |\\\  |
   |     |     |   \ |
   |     |     |    \b2
   |     |     |     |
   |     |     |     |
   |     |     |    /b1
   |     |     |   / |
   |     |     |///  |
   v0---a1----a2----v1

   pass 1:  a2–b1, c1–b2      (the two corner peels)
   pass 2:  a1–c2, a2–c1      (the two strip cuts, outside-in)
   5 fragments: 2 tris + 3 quads.
```

</details>

**The fragment set**, in full, for a lone quad at `cuts = N`. Each tuple is
written in the parent face's winding, whose post-§3 loop cycle is
`v0 → a_1 … a_N → v1 → b_1 … b_N → v2 → c_1 … c_N → v3`:

| Fragment | Range | Count |
|---|---|---|
| `{v0, a_1, c_N, v3}` | always — the quad against the **uncut** edge | 1 |
| `{a_p, a_{p+1}, c_{N−p}, c_{N+1−p}}` | each `1 ≤ p ≤ ⌊N/2⌋` — the strip-pass bands | `⌊N/2⌋` |
| `{a_N, v1, b_1}` | always — the `v1` corner triangle | 1 |
| `{a_{N−j}, a_{N+1−j}, b_j, b_{j+1}}` | each `j ≥ 1` with `2(j+1) ≤ N + 1` — the `a`-side fan bands | `⌊(N−1)/2⌋` |
| `{a_k, b_k, c_k}`, `k = (N+1)/2` | **odd `N` only** — the median triangle | `[N odd]` |
| `{a_{N/2+1}, b_{N/2}, b_{N/2+1}, c_{N/2}}` | **even `N` only** — the middle quad | `[N even]` |
| `{b_j, b_{j+1}, c_{N−j}, c_{N+1−j}}` | each `j ≤ N−1` with `2j ≥ N + 1` — the `c`-side fan bands | `⌊(N−1)/2⌋` |
| `{b_N, v2, c_1}` | always — the `v2` corner triangle | 1 |

Summing: `4 + ⌊N/2⌋ + 2·⌊(N−1)/2⌋`, which is the `F` column below. At
`N = 1` the middle rows all collapse and the set is `{v0, a_1, c_1, v3}`,
`{a_1, v1, b_1}`, `{a_1, b_1, c_1}`, `{b_1, v2, c_1}` — §5.3's four
fragments, with the median triangle recovered as the midpoint triangle.

So the whole template is

```text
connects  =  N + [N odd] + ⌊N/2⌋ + 1
fragments =  connects + 1  =  4 + ⌊N/2⌋ + 2·⌊(N−1)/2⌋
V = 4 + 3N        E = 3N + 4 + connects
```

Instantiating, with the middle three rows pinned against the
standard-subdivide BMOP and `N = 1 / 5` pinned by the property scaffold
`subdivide_edges_quad_three_edges_multicut_closed_form`. Counts are *not*
the load-bearing pin here — as the paragraph above says, a corner-hubbed
mis-transplant of §9.5.3.1 reproduces every column of this table. The
assertion the pair list actually rests on is
`subdivide_edges_quad_three_edges_cuts2_fragment_set`, which pins the five
fragments' corner sets at `N = 2` element-by-element; read the two together.

| `cuts = N` | connects | V | E | F | Shape |
|---|---|---|---|---|---|
| 1 | 3 | 7 | 10 | **4** | 3 tris + 1 quad |
| 2 | 4 | 10 | 14 | **5** | 2 tris + 3 quads |
| 3 | 6 | 13 | 19 | **7** | 3 tris + 4 quads |
| 4 | 7 | 16 | 23 | **8** | 2 tris + 6 quads |
| 5 | 9 | 19 | 28 | **10** | 3 tris + 7 quads |

(Euler check: `V − E + F = 1` on every row.) Note the `N = 1` row: the
three-edge quad is a **four**-fragment split at `cuts = 1`, not three — §5.3
shows the shape, this row gives the count. Note also the shape column's own
odd/even alternation: odd `N` contributes the median *triangle* on top of
the two corner triangles, even `N` a middle *quad* — the same alternation
as §9.5.3.1, for the same reason.

**Output-slot note (§1).** A template, not a grid fill, and not the
fallback: it marks **nothing** inner but the `3N` rim cut verts, so
`geom_inner.out = {3N verts, 0 edges, 0 faces}`; one face (the re-split
mark on the parent handle) in `geom.out`.

##### 9.5.3.5 What multi-cut does *not* change

**Which pattern a face gets** still depends only on **which of its edges were
cut** — the **cut-edge mask** of the §4.1 dispatch key — and on the face's
corner count. `cuts = N` changes the *depth* of each pattern, not which pattern
is selected, and it never gives a template to a face that had none (an n-gon
with one cut edge is left flat at every `N`, §4.3). The pattern gates (§1) and
`quad_corner_type` strategy (§5.2) keep their single-cut meaning; only the
surgery laid down behind each gate scales up.

Of the fallback's **two** side-conditions, exactly **one** is `cuts`-independent,
and it is important not to lump them together:

- The **§4.3 flat-corner guard** *is* `cuts`-independent. It is evaluated on the
  **input** edges' directions, before any cut is inserted, so a face it
  suppresses is suppressed at every `N` — a flat-cornered quad under
  `STRAIGHT_CUT` is left un-re-split at `cuts = 1` and at `cuts = 9` alike.
- The **§7.1.1 dropped-connect precondition** is emphatically **not**. It is a
  **live-mesh, per-pair** query — asked of the mesh as it stands when pass three
  reaches the face, once earlier faces have already re-split — so its verdict
  varies with `N` on a *fixed* shape, and it can differ between two pairs of the
  *same* face. §7.1.3 measures precisely that: on one pillow, all connects drop
  at `cuts = 1`, while at `cuts = 2` and `3` only **one** of the `N` drops and
  the rest are laid. An earlier revision of this guide claimed the precondition
  reduced to a `cuts`-independent property of the cut edges' radial cycles;
  §7.1.2 refutes that reduction outright. Never precompute it once per face and
  reuse the verdict across `N` or across pairs.

With `use_single_edge` **off**, the one-edge quad at `cuts = N` is not fanned at
all: it stands as a flat-cornered `(4 + N)`-gon (at `N = 3`: **V 7 / E 7 / F 1**).

**`use_grid_fill`.** At `cuts = 1` the flag selects between the inner-vert plus
and the un-filled n-gon (§5.4). At `cuts ≥ 2` it selects between the regular
`(N+1) × (N+1)` grid (§9.5.1, flag on) and the un-filled n-gon (flag off). The
scaffolds drive it on (standard subdivide).

##### 9.5.3.6 Two-adjacent-edge quad — `INNERVERT`, `PATH` and `FAN`

These three corner types (§5.2) use one template each at every cut count. The rules
below hold for `N ≥ 1`; §5.2.2 to §5.2.4 are the case `N = 1`. At `cuts = 0`, `PATH` and
`INNERVERT` still lay one connect each (§1).

Label the quad `v0, v1, v2, v3` in loop order with the shared corner at `v1`, so the
cut edges are `v0–v1` and `v1–v2`. Only one rotation of the corners puts the two cut
edges there. The labels therefore depend neither on the face's first corner nor on
the order in which the caller lists the edges. Number the cuts in the face's loop
order, whichever way the edges are stored:

- `p_1 … p_N` on `v0–v1`, from `v0` to `v1`;
- `q_1 … q_N` on `v1–v2`, from `v1` to `v2`.

`INNERVERT` and `PATH` join `p_i` to `q_{N+1−i}`. The pair `p_N — q_1` is nearest the
shared corner and `p_1 — q_N` is farthest from it.

```rust
match quad_corner_type {
    InnerVert => {
        for i in (1..=n).rev() {
            let across = connect(p[i], q[n + 1 - i]);
            c[i] = cut_edge(across, p[i], 1); // at its middle; §3.3, with v_a = p[i]
            if i < n {
                connect(c[i + 1], c[i]);
            }
        }
        connect(c[1], v3);
    }
    Path => {
        for i in 1..=n {
            connect(p[i], q[n + 1 - i]);
        }
        connect(v0, v2);
    }
    Fan => {
        for i in 1..=n {
            connect(p[i], v3);
            connect(q[n + 1 - i], v3);
        }
    }
}
```

Each connect is targeted per §7.0, first-named vert first. `INNERVERT` starts with
the pair nearest the shared corner, and `PATH` with the pair farthest from it.
`INNERVERT` cuts each edge before it lays the next one.

`INNERVERT` at `N = 2`. The connects run in the order `p_2 — q_1`, `p_1 — q_2`,
`c_2 — c_1`, `c_1 — v3`:

[![INNERVERT splits one face into five quads. The two chords run p2 → c2 → q1 and p1 → c1 → q2.](../assets/illustrations/subdivide-edges-innervert-light.webp)](../assets/illustrations/subdivide-edges-innervert-light.webp)

*The heavy chain runs from `c2` through `c1` to `v3`. The quad
`p2 → v1 → q1 → c2 → p2` has a flat corner at `c2`.*

<details markdown>
<summary>Text diagram</summary>

```text
  v3-----------------------------------v2
   |  \                                |
   |     \                             |
   |        \                          |
   |           \                       q2
   |              \                 /  |
   |                 \           /     |
   |                    \     /        |
   |                       c1          q1
   |                    /     \     /  |
   |                 /           c2    |
   |              /           /        |
  v0-----------p1----------p2----------v1
```

</details>

`PATH` at `N = 2`, in the order `p_1 — q_2`, `p_2 — q_1`, `v0 — v2`:

[![PATH joins p1 to q2, then p2 to q1 and finally v0 to v2. All three diagonals run parallel without interior vertices.](../assets/illustrations/subdivide-edges-path-light.webp)](../assets/illustrations/subdivide-edges-path-light.webp)

*PATH adds the heavy diagonal `v0–v2` last. Between the
corner triangles, two quads share `p1–q2`.*

<details markdown>
<summary>Text diagram</summary>

```text
  v3-----------------------------------v2
   |                                /  |
   |                             /     |
   |                          /        |
   |                       /           q2
   |                    /           /  |
   |                 /           /     |
   |              /           /        |
   |           /           /           q1
   |        /           /           /  |
   |     /           /           /     |
   |  /           /           /        |
  v0-----------p1----------p2----------v1
```

</details>

`FAN` at `N = 2`, in the order `p_1 — v3`, `q_2 — v3`, `p_2 — v3`, `q_1 — v3`:

[![FAN splits one face by connecting p1, q2, p2 and q1 to v3. Two triangles lie along the bottom and two along the right side.](../assets/illustrations/subdivide-edges-fan-light.webp)](../assets/illustrations/subdivide-edges-fan-light.webp)

*All four spokes meet at `v3`. The heavy outline follows the quad
`v3 → p2 → v1 → q1 → v3`.*

<details markdown>
<summary>Text diagram</summary>

```text
  v3-----------------------------v2
   |\\ \ . . .                   |
   | \\    \   . . . .           |
   | \  \     \        . . . .   |
   |  \   \       \            . q2
   |   \   \          \          |
   |    \    \           \       |
   |     \     \             \   |
   |      \     \                q1
   |       \      \              |
   |       \        \            |
   |        \        \           |
  v0---------p1--------p2--------v1
```

</details>

**Counts**, for a lone quad (4 V / 4 E / 1 F). `STRAIGHT_CUT` is the strip of
§9.5.3.3, listed for contrast.

| Type | Verts | Edges | Faces | `N = 2` | `N = 3` | `N = 4` |
|---|---|---|---|---|---|---|
| `INNERVERT` | `4 + 3N` | `4 + 5N` | `2N + 1` | 10 / 14 / 5 | 13 / 19 / 7 | 16 / 24 / 9 |
| `PATH` | `4 + 2N` | `5 + 3N` | `N + 2` | 8 / 11 / 4 | 10 / 14 / 5 | 12 / 17 / 6 |
| `FAN` | `4 + 2N` | `4 + 4N` | `2N + 1` | 8 / 12 / 5 | 10 / 16 / 7 | 12 / 20 / 9 |
| `STRAIGHT_CUT` | `4 + 2N` | `4 + 3N` | `N + 1` | 8 / 10 / 3 | 10 / 13 / 4 | 12 / 16 / 5 |

**Creation order.** The source face and the rim already exist when the template
starts (§3.3). The tables list what each step creates, and each new face by the
corners it ends with. Rows run in creation order, with `i` counting as in the code.

`INNERVERT` creates the verts `c_N` down to `c_1`. Steps 1 to 3 repeat for each `i`:

| Step | Edges, with stored endpoint order | Face |
|---|---|---|
| 1. connect `p_i — q_{N+1−i}` | one, which step 2 leaves as `c_i–q_{N+1−i}` | `{c_{i−1}, c_i, q_{N+1−i}, q_{N+2−i}}` if `i > 1`, and `{v3, c_1, q_N, v2}` if `i = 1` |
| 2. cut it at `c_i` | `p_i–c_i` | – |
| 3. connect `c_{i+1} — c_i`, if `i < N` | `c_{i+1}–c_i` | `{p_i, p_{i+1}, c_{i+1}, c_i}` |
| last: connect `c_1 — v3` | `c_1–v3` | `{v0, p_1, c_1, v3}` |

`PATH`:

| Step | Edge | Face |
|---|---|---|
| connect `p_i — q_{N+1−i}` | `p_i–q_{N+1−i}` | `{v0, p_1, q_N, v2}` if `i = 1`, and `{p_{i−1}, p_i, q_{N+1−i}, q_{N+2−i}}` if `i > 1` |
| last: connect `v0 — v2` | `v0–v2` | `{v0, v2, v3}` |

`FAN` repeats both steps for each `i`:

| Step | Edge | Face |
|---|---|---|
| 1. connect `p_i — v3` | `p_i–v3` | `{v3, v0, p_1}` if `i = 1`, and `{v3, p_{i−1}, p_i}` if `i > 1` |
| 2. connect `q_{N+1−i} — v3` | `q_{N+1−i}–v3` | `{v3, q_{N−i}, q_{N+1−i}}` if `i < N`, and `{v3, p_N, v1, q_1}` if `i = N` |

**The piece that keeps the source face's handle.** A connect leaves the carrier's
handle on the side that runs forward from the first-named vert (§7.0.1).

| Type | Piece |
|---|---|
| `INNERVERT` | `{p_N, v1, q_1, c_N}`, at the shared corner |
| `PATH` | `{p_N, v1, q_1}`, at the shared corner |
| `FAN` | `{v3, q_N, v2}`, on the uncut edge that follows the second cut edge in loop order |

Winding the face the other way swaps the roles of the two cut edges, so `FAN` then
leaves the handle on the other uncut edge.

**Vertex and corner data.** `PATH` and `FAN` create no vert, and their connects copy
corner data ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3).
Every piece holds at each vert the value the face had there after pass two.

`INNERVERT`'s `c_i` is a one-cut blend, with factor `1/2`, of the values already
stored at `p_i` and `q_{N+1−i}`. A layer that rounds therefore rounds again. Take corner
values 4, 27 and 15 at `v0`, `v1` and `v2`, both edges stored in loop order, and
`N = 2`:

```text
   v0–v1, cut from v0:   4 | 12  20 | 27      p_1 = 12, p_2 = 20
   v1–v2, cut from v1:  27 | 23  19 | 15      q_1 = 23, q_2 = 19
   c_2 = (20 + 23)/2 → 22        c_1 = (12 + 19)/2 → 16
```

One blend of the three source corners gives 15 at `c_1`.

`p_i` is the end the cut is measured from, so a layer that does not interpolate
copies as follows ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§10.1):

- The vertex `c_i` holds `p_i`'s value. That is the value of the first stored
  endpoint of the edge `v0–v1` (§3.3), which can be `v0` or `v1`.
- A corner at `c_i` holds the face's value at `v1` in the pieces between
  `p_i–c_i–q_{N+1−i}` and the shared corner. It holds the face's value at `v0` in
  the pieces on the other side. Stored edge direction does not matter here.

**Positions.** `c_i` lies midway between `p_i` and `q_{N+1−i}`. With `smooth`,
`fractal` or `use_sphere` on, those two verts are its reference ends (§9.0), at their
displaced positions and with the normals stored on them. Displacing from the other end
gives the same place up to rounding, because `t = 1/2`.

**Output slots (§1).** As at one cut, no connect and no piece is marked inner:

| Type | `geom_split.out` | `geom_inner.out` | `geom.out` |
|---|---|---|---|
| `INNERVERT` | `2N` verts, `2N + 2` edges | `3N` verts | `3N` verts, `2N + 2` edges, 1 face |
| `PATH`, `FAN` | `2N` verts, `2N + 2` edges | `2N` verts | `2N` verts, `2N + 2` edges, 1 face |

The one face is the source face.

**`use_only_quads`** does not change the result on the quad. The gate reads the
corner count before the cuts (§9.3). A triangle or n-gon across one of the cut edges
keeps its `N` new corners and is not re-split.

**Neighbours that hold both ends.** The counts and orders above hold when every connect
lands on a piece of this face. A connect can land on a neighbour instead (§7.0.1), and
one can be refused (§7.0.2). §7.0.3 works an example with both.

#### 9.5.4 Crack-free shared multi-cut and the whole-mesh case

The §2 / §9.5.1 shared-midpoint contract makes multi-cut compose at
mesh scale exactly like single-cut: cutting a shared interior edge at
`cuts = N` inserts its `N` midpoints once, both incident faces re-split
off the same shared run, and the two re-splits meet crack-free along the
`N` welds. Corner layers stay separate across the shared edge: each face blends
its rim and interior corners from its own source corners, so a UV seam on the
edge is still a seam at every cut vert. Pinned outcome for two quads sharing an
edge, that shared edge
cut at `N = 2` (single-edge re-split on each quad off the shared
2-midpoint run): **V 8 / E 13 / F 6** (6 corners + 2 shared midpoints;
each quad → 3 fragments per §9.5.3.1's even-`N` row).

The two incident faces traverse the shared edge with **opposite** winding,
so each labels the run's endpoints in the opposite order. The §9.5.3.1 fan
is endpoint-symmetric, so this is harmless: each face fans off the same
shared cut verts to *its own* pair of far corners, and the two fans meet
along the run without a crack. At `N = 3` each quad takes the odd-`N`
5-triangle fan (the median cut vert double-hubs **in both faces**, becoming
degree 6): **V 9 / E 18 / F 10**.

---

## 10. Complexity

For an input of `E` cut edges on a mesh whose touched faces have total
perimeter `P`, with the passes numbered per §4.4:

- **Pass one (dispatch scan):** O(`F`) over the mesh's faces, and O(`P`) over
  the touched ones — counting each face's cut edges and matching the pattern
  rotation. The rotation match is a constant-bounded table walk per face
  (there are a fixed handful of templates, each of length ≤ 4).
- **Pass two (midpoint insertion, §3):** O(`E · cuts`) — one Euler edge-split
  per cut, each O(1) amortised (radial-cycle-preserving local surgery).
- **Pass three (re-split):** O(fragments) face-split Euler operators, each
  O(1) amortised — **plus the carrier search**, which is not free. Every
  connect a *template* lays runs the §7.0.1 scan: it walks the face fan of the
  connect's first-named vert and, for each candidate face, tests whether the
  second endpoint is on that face's ring. That is O(`fan · ring`) per connect —
  bounded by vertex valence times face size, i.e. O(1) on well-conditioned
  input but genuinely superlinear in the local degree. The §7.1 fallback splits
  the parent handle directly, so what it saves is the **smallest-carrier
  minimisation and its tie-break** — not the fan walk. Its own
  dropped-connect precondition (§7.1.1) is `N` **independent** live-mesh
  queries, one per candidate pair, each of them the same O(`fan · ring`)
  disk-walk-and-ring-test shape as the carrier scan. Asymptotically the fallback
  is therefore in the same class as a template; it is cheaper only by the
  constant factor of the minimisation.
- **Attribute interpolation:** one two-source blend per new vert, and one per
  corner created by an edge cut. A connect copies its corner data.
- **Output lists:** Sorting an output of `K` elements by slot adds O(`K log K`) (§1).

Total: O(`E · cuts + P + connects · fan · ring`), which on ordinary manifold
input is linear in the size of the cut region. Note what the shape of the
algorithm is *not*: it is **not** a single forward pass, and it does **not**
avoid search. It is three passes (§4.4), the last of which is consumed in
reverse and performs a bounded local search per connect. What it does avoid is
any *global* search, heap, or fixed-point iteration — which is why it is still
cheap enough to drive interactive loop-cut and primitive construction.

Persistent allocations: the record stack pass one builds (one entry per recorded
face — a LIFO, since pass three consumes it in reverse), the per-face vert
tables the multi-cut patterns build (for `cuts ≥ 2`), and the output buffers.
For the `cuts = 1` core the per-face working set is a handful of vert handles.

---

## 11. Inverse

No operator is an exact inverse. **Unsubdivide** coarsens a grid, but one step
removes the midpoints or the inner verts and never both. Two steps can restore a
grid of at least 2 × 2 quads that was cut once, if the seed of each is an original
vertex, which depends on the storage order ([`UNSUBDIVIDE.md`](UNSUBDIVIDE.md) §2).
A strip one quad wide is not restored. A
uniformly-subdivided quad can be restored by dissolving the
inner vert and the four rim midpoints (each an edge-pair after the
fragments merge), restoring the original quad. An irregular subdivide
(mixed cut counts per face) has no clean inverse because the fragment
shapes don't recompose to the originals. See the dissolve family
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md),
[`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md)) for the per-element removal the
grid-case inverse composes.
