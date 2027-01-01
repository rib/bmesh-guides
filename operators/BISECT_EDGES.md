# Bisect edges

Bisect-edges cuts each edge of a list at `cuts` evenly spaced points and splits no
face. A face keeps its identity and gains one corner per cut on each of its edges: an
`n`-gon with `k` of its edges cut becomes an `(n + k·cuts)`-gon (§4). A new corner is
flat (180°) if its cut lies strictly inside an edge of nonzero length, as evenly spaced
cuts do. `edge_percents` can also place a cut on an end of the edge, which leaves a piece
of zero length, or beyond an end, where the rim doubles back along the edge's line (§3.1).

Bisect-edges is exactly the
**per-edge midpoint phase** of [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3 (and
§3.3 for multi-cut) with the per-face pattern dispatch (§4–§7 of that guide)
removed entirely. It is *not* "subdivide with the re-split gates off": even with
`use_single_edge` and `use_grid_fill` both off, subdivide-edges still runs a
two-cut-edges-per-face connect ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §4.3), and
it still splits a quad with three cut edges (§5.3 there). Bisect-edges connects nothing
in any face, whatever its number of cut edges. It therefore needs its own oracle for
parity testing (§8).

Because it only ever calls the split-edge-make-vert Euler operator and never
the split-face-make-edge one, bisect-edges introduces no interior edges and no
new faces at all. It is the minimal "refine the wireframe, leave the faces
alone" primitive — useful when a caller wants the midpoint verts as attachment
points (to weld other geometry onto, or to drive a later connect pass of its
own) but does *not* want the operator deciding how to triangulate the touched
faces.

For the per-edge kernel split this operator is built from, see
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8 (the
split-edge-make-vert Euler operator). The midpoint placement, attribute
interpolation, and shared-midpoint (crack-free) properties are all inherited
verbatim from [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3 / §3.3 / §7.2 and are cross-referenced rather than restated here.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge list | (required) | The edges to bisect. Each is split into `cuts + 1` equal segments by inserting `cuts` evenly-spaced midpoint verts, unless `edge_percents` places its cut. An edge listed twice is cut twice (§3). An edge **not** in this list is never cut, and — unlike subdivide-edges — a face bordered by a cut edge is **not** re-split either (§3). |
| `cuts` | int | `1` | Number of midpoint verts to insert per edge. `cuts = 1` inserts a single midpoint at the parametric centre `t = 0.5`, unless `edge_percents` gives the edge another position; `cuts = N` inserts `N` evenly-spaced verts at `t = i/(N+1)` (`i = 1..N`), exactly as [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3.3. |
| `edge_percents` | map from edge to float | empty | The position `t` of the cut along individual edges, measured from the edge's first stored endpoint. Read only at `cuts = 1`; at any other count the cuts are evenly spaced. An edge with no entry is cut at `1/2`, and an entry for an edge not in `edges` does nothing. `t` is not clamped (§3.1). Each edge has at most one entry. |

The operator emits one output buffer:

- `geom_split.out` holds every new vert, then every piece of every cut edge. The
  pieces include the one that keeps the input edge's handle, so an edge cut `N`
  times contributes `N` verts and `N + 1` edges. An edge listed twice at one cut
  contributes two verts and three edges.

The slot holds no input vert, no edge that was not cut and no face, although its
declared type admits faces. At `cuts = 0` it is empty, and each element is in it once.

The order is part of the result: all verts first, then all edges, each kind in the mesh's
storage order after the last cut ([`../BMESH.md`](../BMESH.md) §3, *Storage order*). It is
neither the order of `edges` nor the order of the cuts. On a mesh with no free slots the
new elements do come in the order they were made, after every older one. With free slots
the first new vert or edge takes the slot freed last, and a new edge can come before an
input edge. The order of `edges` fixes which new element is made first (§3)
and so which slot it takes, but the slot alone decides its place in the output.

For example, let vert slots 2, 7, 3 and 8 be freed in that order. Cutting four edges once
makes verts in slots 8, 3, 7 and 2, in that order, and the output lists 2, 3, 7, 8.

There is no `geom_inner.out` and no `geom.out`: bisect-edges creates no interior
geometry and re-splits no face. Subdivide-edges emits all three.

There is **no** `smooth`, `fractal`, `seed`, `quad_corner_type`,
`use_single_edge`, `use_grid_fill`, `use_only_quads`, or `use_sphere` parameter.
All of those modify the *displacement* of the midpoint or the *per-face re-split*
that subdivide-edges performs; bisect-edges does neither, so none of them apply.
Every cut vert lies on its edge's line at the cut parameter, up to rounding.

---

## 2. The structural picture

Bisecting one edge of a quad, then bisecting all four — note that, unlike
subdivide-edges, the face is **never** re-split: the midpoints stay flat on the
rim and the quad simply gains corners.

[![Face f gains a flat corner at m on the bottom edge or at m0, m1, m2 and m3 around the rim.](../assets/illustrations/bisect-edges-quad-light.webp)](../assets/illustrations/bisect-edges-quad-light.webp)

*Both examples start from the original quad. Before changing the selection,
cut only the bottom edge to give `f` five corners. After selecting all
four edges, cut each once to give `f` eight corners. The larger dots
mark the midpoints.*

<details markdown>
<summary>Text diagram</summary>

```
   bisect 1 edge of a quad:             bisect all 4 edges of a quad:

   v3 --------- v2                      v3 --- m2 --- v2
   |            |                       |             |
   |     f      |                       m3     f     m1
   |            |                       |             |
   v0 --- m --- v1                      v0 --- m0 --- v1

   edge {v0,v1} split at m;             4 edges split at m0..m3;
   face f is now a pentagon with        face f is now an octagon (8
   m a flat 180° corner. NO            corners) with m0..m3 all flat
   interior connect.                    on the rim. NO inner vert,
   1 face -> 1 face (5 corners).        NO connect. 1 face -> 1 face.
```

</details>

Bisecting one edge or all three of a triangle behaves the same way — the
triangle keeps being one face, just with more (flat) corners:

[![Face f gains a flat corner at m on the base or at m0 on the base, m1 on the right slope and m2 on the left.](../assets/illustrations/bisect-edges-triangle-light.webp)](../assets/illustrations/bisect-edges-triangle-light.webp)

*Both examples start from the original triangle with one cut per
selected edge. Before the selection changes, only the base is cut
and `f` has four corners. After the change, all three edges are cut
and `f` has six corners. The larger dots mark the midpoints.*

<details markdown>
<summary>Text diagram</summary>

```
   bisect 1 edge of a tri:              bisect all 3 edges of a tri:

        v2                                   v2
       /  \                                 /  \
      /    \                              m2    m1
     /  f   \                             /  f   \
    /        \                           /        \
   v0 -- m -- v1                        v0 -- m0 -- v1

   {v0,v1} split at m; the tri is       3 edges split; the tri is now a
   now a quad (flat corner m).          hexagon, all three midpoints flat.
   1 face -> 1 face.                    1 face -> 1 face.
```

</details>

The common thread: **midpoint insertion is per-edge and shape-agnostic, and
that is the entire operation.** Face corner counts grow by one per cut edge per
cut, but no face is split and the face count never changes. Compare
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §2, whose right-hand "after" diagrams
show the interior connects bisect-edges deliberately omits.

For a cut that lands on a **shared** interior edge of two faces, the midpoint is
created **once** (by the single kernel edge-split) and is seen by both adjacent
faces' loop cycles, so the two faces stay welded across the midpoint — the same
crack-free shared-midpoint property as [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md)
§2. Both faces simply gain the midpoint as a rim corner; neither is
re-split.

Bisect-edges is also **non-manifold-safe** by construction: because it never
inspects a face's loop cycle to choose a re-split, an edge with three or more
incident faces (a non-manifold "book spine") is split exactly like a manifold
one. Every radial face around the spine gains the shared midpoint as a
corner, the radial cycle is preserved by the kernel split, and no per-face
dispatch — which would have to make an arbitrary choice about *which* faces to
connect across — is ever run. This is one place bisect-edges is strictly more
robust than subdivide-edges's two-cut-edges fallback, which explicitly skips
ambiguous shared-edge cases.

---

## 3. The algorithm — per-edge midpoint insertion, and nothing else

The operator is a single forward pass over the `edges` input. For each named
edge it performs the per-edge multi-cut split and tags the new geometry; it
never looks at faces.

Unlike subdivide-edges ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3), it uses
the list as given. Edges are cut in list order, which fixes the creation order.
An edge listed twice is split again: the second pass cuts the piece that kept the
original handle, the one at the edge's second endpoint. At `cuts = 1` both passes use
the edge's `edge_percents` entry. The second measures it from the first cut, so the
verts land at `t` and at `t + (1 − t)·t`: `1/4` and `7/16` for an entry of `1/4`, and
`1/2` and `3/4` with no entry.

### 3.1 The single-cut split (`cuts = 1`)

Each input edge `e`, stored from `v_a` to `v_b`, is split once. A new vert `m` is
inserted at `v_a.co + (v_b.co − v_a.co)·t`, where `t` is the edge's `edge_percents`
entry, or `1/2` if it has none.

`t` may be 0, 1 or outside that range. At 0 or 1 `m` lands on an endpoint and one
piece has zero length. Outside the range `m` lies on the edge's line beyond the
nearer endpoint. For `t ≤ 0` the vert copies `v_a`'s layers and for `t ≥ 1` it copies
`v_b`'s, while the corner layers blend at the weights `1 − t` and `t` as given, one
of them negative outside the range. The table in
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3.2 gives every case, with the precision
and the layers that do not interpolate. Both operators follow it.

The original edge `e` keeps its handle as the piece `m–v_b`. A new edge `e_new` is
created for the piece `v_a–m`. This is exactly the split-edge-make-vert Euler
operator of [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3.1 and §3.2 — including
its radial-cycle preservation: every loop of every face incident to `e` is
duplicated so the face's loop cycle now reads `... v_a → m → v_b ...` with `m` a
new corner, flat if `0 < t < 1` on an edge of nonzero length. The difference from
subdivide-edges is purely what happens *next*: bisect-edges does nothing next.

The new vert `m`, the retained half `e`, and the new half `e_new` are all tagged
so the output buffer (§1) can collect them. (There is no separate "inner"
tagging because no inner geometry is created.)

### 3.2 Multi-cut (`cuts = N`)

For `cuts = N`, an input edge is split into `N + 1` equal segments by inserting
`N` evenly-spaced verts at `t_i = i/(N+1)` (`i = 1..N`), measured from the
edge's first stored endpoint `v_a`. Each new vert is placed from the one before it,
so its position is the chord's at `t_i` up to rounding. This is precisely the
multi-cut per-edge split of [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3.3, invoked
once per named edge.
All `N` midpoints sit as corners on every incident face's rim; none is connected
into any interior. The `edge_percents` map is not read when `N ≠ 1` (§1).

### 3.3 What is deliberately absent

After the edge loop, the operator collects `geom_split.out` and returns. There
is **no** second phase: no counting of cut edges per face, no rotation matching,
no pattern dispatch, no fallback connect, no inner-vert insertion. Every step
of [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §4–§7 is simply not present. An
implementor porting subdivide-edges into bisect-edges deletes the entire
per-face pass and keeps §3.

---

## 4. Postcondition and element deltas

After bisecting a list of edges at `cuts = N`:

- **Verts:** `+N` per cut edge — one new midpoint vert per cut. A cut edge
  shared by several faces still contributes only its `N` verts once (§2).
- **Edges:** `+N` per cut edge — each edge is split into `N + 1` segments, i.e.
  the original edge plus `N` new halves. No interior edges are ever added.
- **Faces:** **unchanged.** Every face keeps its identity and its per-face
  customdata; it merely gains one rim corner per (cut edge, cut) incidence.
  A face bordered by `k` of its edges being cut at `cuts = N` grows from an
  `n`-gon to an `(n + kN)`-gon.

For an isolated quad (4 V / 4 E / 1 F):

| Cut edges | `cuts` | ΔV | ΔE | ΔF | V / E / F |
|---|---|---|---|---|---|
| one edge | 1 | +1 | +1 | 0 | 5 / 5 / 1 (a pentagon) |
| two adjacent edges | 1 | +2 | +2 | 0 | 6 / 6 / 1 (a hexagon) |
| all four edges | 1 | +4 | +4 | 0 | 8 / 8 / 1 (an octagon) |
| all four edges | 2 | +8 | +8 | 0 | 12 / 12 / 1 (a 12-gon) |

For an isolated triangle (3 V / 3 E / 1 F): one edge → 4 V / 4 E / 1 F (a quad);
all three → 6 V / 6 E / 1 F (a hexagon). In every row the **face count is
unchanged** — that is the single invariant that distinguishes bisect-edges from
subdivide-edges, whose every comparable row *increases* F (compare
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §8: one-edge quad → 3 F, all-four quad
→ 4 F, one-edge tri → 2 F, all-three tri → 4 F).

These deltas are Euler-consistent with the kernel split's contribution alone:
each split-edge-make-vert adds exactly one vert and one edge and preserves
every face's existence (it lengthens loop cycles, it never splits them). With no
split-face-make-edge calls, `ΔF = 0` always.

---

## 5. Degenerate and edge cases

- **Empty edge list.** Nothing is cut; the mesh is returned unchanged and
  `geom_split.out` is empty. (A null edge buffer with length 0 is the same.)
- **A wire edge** (an edge with no incident faces). It is split exactly like a
  faced edge — a midpoint is inserted and the wire becomes two collinear wire
  segments. There is no face to leave un-split, so the result is unambiguous;
  the wire-edge case is in fact the *purest* expression of the operator.
- **A loose / boundary edge of a single face.** The face gains the midpoint as a
  rim corner and is otherwise untouched — exactly the §2 picture.
- **A non-manifold edge** (three or more incident faces). Split once; the shared
  midpoint is seen by every radial face's loop cycle (§2). No per-face dispatch
  runs, so there is no ambiguity about which faces to connect — the case that
  forces subdivide-edges into its skip-the-ambiguous-pair fallback simply does
  not arise here.
- **A near-zero-length / collinear edge.** The kernel split still places a
  midpoint at the parametric cut (a geometric average); the operator does not
  reject degenerate edges. The midpoint may coincide with an endpoint to within
  floating-point tolerance, but no topology is removed — bisect-edges is purely
  additive (§4).
- **`cuts = 0`.** No vert is inserted on any edge; the mesh is unchanged. (The
  default is `cuts = 1`; `cuts = 0` is a no-op that still validates the input.)

---

## 6. Attribute interpolation

Each new midpoint vert takes attributes by the same two-source-linear rule as
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §7.2: its per-vert customdata is the
linear blend of the edge's two endpoints at the cut parameter `t` (so
`0.5·a + 0.5·b` for the default midpoint, or the `t`-weighted blend for an
`edge_percents` entry inside `0..1`; §3.1 covers the rest), and each loop that
gains `m` as a corner takes per-loop customdata (UVs, vertex colours) linearly
interpolated along that loop's edge at the same `t`. Bisect-edges creates no
inner vert and no new face, so no per-face customdata is ever copied or
interpolated — every existing face keeps its attributes verbatim, and the only
interpolated elements are the midpoint verts and their loops. A halved edge's
per-edge customdata is copied from the edge it was split from, exactly as in
subdivide-edges.

A layer whose type does not interpolate is copied
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1). Every cut is
measured from the `v_a` side, so all `N` cut verts hold `v_a`'s value. The exception
is a cut placed at `t ≥ 1`, whose vert holds `v_b`'s.

As with subdivide-edges (§8 of that guide), an A/B test that decorates the
fixture with a UV (or other CD) layer only pins the interpolation axis if
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)'s canonical form (i.e.
`bmesh-compat-tests/src/canonical.rs`) actually compares that layer kind;
otherwise the comparison pins topology only.

---

## 7. Relationship to subdivide-edges and to connect

Bisect-edges sits one rung below subdivide-edges in the refinement family:

- [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) = **bisect-edges + per-face
  re-split**. Subdivide is bisect's §3 phase followed by the §4–§7 pattern
  dispatch. An implementation can (and the loopmesh side is expected to) realise
  bisect-edges by delegating to the same per-edge split machinery
  subdivide-edges uses, with the per-face dispatch switched off — see the note
  in [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §9.3 on the per-edge and
  per-face passes being independent.
- [`CONNECT_VERTS.md`](CONNECT_VERTS.md) is the natural *follow-on*: a caller
  that wants its own face re-split runs bisect-edges to lay down the midpoints,
  then connect-verts (or connect-vert-pair) to join chosen midpoints across the
  faces — composing, by hand, the per-face pass bisect-edges omits. This is the
  decomposition that makes bisect-edges useful: it separates "where the cuts go"
  from "how the faces are re-split", which subdivide-edges fuses into one call.

The midpoint placement, multi-cut spacing, shared-midpoint welding, and
attribute interpolation are **identical** to subdivide-edges; only the per-face
re-split is removed. Anywhere this guide would have repeated those mechanics, it
cross-references [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) instead.

---

## 8. Equivalence and testing

Two bisect-edges implementations are compatible if, for every `(edges, cuts)`
tuple (and `edge_percents` map) and every input mesh, the post-bisect meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Element identity.** The canonical comparison does not see which piece of a cut
  edge keeps the input edge's handle. It compares the positions of the cut verts and
  the loop cycle of every face. The handle is still fixed (§3.1), and so are each
  element's slot and the order of `geom_split.out` (§1). Compare the output as a list,
  by slot, on a mesh with free vert and edge slots. Without free slots, a list with the
  new elements in creation order passes too.
- **Floating-point determinism on midpoint positions.** Each midpoint is a
  single chord lerp at its cut parameter; for the default `t = 0.5` (and any
  fixed `edge_percents` value) the result is bit-stable up to the canonical
  position quantum. There is no smoothing or fractal term to introduce trig or
  RNG (those parameters do not exist here, §1).
- **Face-corner-count growth, not face splitting.** The load-bearing assertion
  for bisect-edges is the **opposite** of subdivide-edges's: the canonical form
  must show every touched face's corner count *grown* by the cut incidences and
  the **face count unchanged** (§4). A backend that accidentally re-split a face
  (e.g. by leaving subdivide's two-edge fallback enabled) would show a higher
  face count and fail.

**Oracle requirement (FFI).** Call BMesh's own `bisect_edges` operator (the
`bms_bisect_edges` shims). Subdivide-edges with `use_single_edge` and `use_grid_fill` off
is no substitute, because it still splits some faces. With `quad_corner_type` at
`STRAIGHT_CUT` and `cuts ≥ 1`:

| Cut edges on the face | Subdivide-edges with both flags off |
|---|---|
| one, any face | one face, as bisect-edges leaves it |
| two, any face | split by the two-edge fallback, unless its guard or its precondition stops it ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §4.3) |
| three, on a quad | split by a pattern that no flag turns off ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §5.3) |
| all three of a triangle, all four of a quad | one face, as bisect-edges leaves it |
| three or more, on a face with five or more corners | one face, as bisect-edges leaves it |

The two operators also differ in the edges they cut: an edge listed twice is cut once by
subdivide-edges and twice here (§3).

Strong A/B cases to cover (building on the fixtures in
`bmesh-compat-tests/src/fixtures.rs`), each pinning `ΔF = 0`:

- **Quad, one edge bisected.** `quad` fixture, one perimeter edge. Pins the §3
  single-cut split with the face left as a flat-cornered pentagon: V 5 / E 5 /
  **F 1**. Subdivide-edges with both flags off gives the same mesh.
- **Quad, two adjacent edges bisected.** `quad` fixture, edges `{0,1}` and
  `{1,2}`. The discriminating case: bisect leaves a hexagon (V 6 / E 6 / **F
  1**), whereas subdivide-with-gates-off would connect the two midpoints and
  split the face. This is the row that *requires* the dedicated oracle.
- **Quad, all four edges bisected.** `quad` fixture, all four perimeter edges.
  V 8 / E 8 / **F 1** (an octagon, four flat rim corners, no inner vert).
- **Triangle, all three edges bisected.** `tri` fixture, all three edges. V 6 /
  E 6 / **F 1** (a hexagon, no inner triangle — contrast subdivide's 1-to-4).
- **Shared interior edge of two quads.** `two_quads_shared_edge` fixture, the
  shared edge. Pins the §2 crack-free shared-midpoint contract with **both faces
  left un-split**: one midpoint created once, both quads become pentagons: V 7 /
  E 8 / **F 2**.
- **Non-manifold edge.** `nonmanifold_book(3)` (a spine shared by 3 faces), the
  spine edge. Pins §2 / §5: one shared midpoint, every radial face gains a flat
  corner, no per-face dispatch: V 6 / E 8 / **F 3**.
- **Wire edge.** `wire_edge_pair` (or any fixture with a wire edge), the wire
  edge. Pins the §5 pure-split case: the wire becomes two collinear segments,
  no face involved.
- **Multi-cut.** `quad` fixture, all four edges at `cuts = 2`: V 12 / E 12 /
  **F 1** (a 12-gon). Pins the §3.2 multi-cut spacing with the face still
  un-split.

---

## 9. Complexity

For an input of `E` cut edges at `cuts = N`:

- **Per-edge split:** O(`E · N`) — one kernel edge-split per cut, each O(1)
  amortised (radial-cycle-preserving local surgery).
- **No per-face phase.** Bisect-edges has no per-face counting, dispatch, or
  re-split, so it avoids the O(`P`) touched-face-perimeter term subdivide-edges
  pays ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §10). Its total cost is
  O(`E · N`) — linear in the number of cuts alone.
- **Output list:** Sorting an output of `K` elements by slot adds O(`K log K`) (§1).

No search, no heap, no fixed-point iteration: a single forward pass over the
edge list. Persistent allocations are just the output buffer.

---

## 10. Inverse

Bisect-edges' inverse is to **dissolve each inserted midpoint vert** (each is a
2-valence edge-pair vert after the bisect, so dissolving it merges its two edge
halves back into the original edge — see [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)
for the per-vert removal). Because bisect-edges never re-splits a face, its
inverse is **always clean**: there are no fragment faces to recompose (contrast
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §11, whose inverse must also dissolve
inner verts and merge fragments, and is only clean for the regular-grid case).
Dissolving every midpoint a bisect inserted restores the original mesh exactly,
for any cut configuration.
