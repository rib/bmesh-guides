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
| `uvs` | bool | `false` | When set, per-loop customdata that carries an interpolation rule (UVs, vertex colours) is snapped, island by island, to the midpoint of the island's value range before the topology merge, via the companion `collapse_uvs` pass (§6). When clear, no customdata blend runs and the loop customdata that survives is whatever weld-verts copies through unchanged. |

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

The simplest case: one input edge between two quads.

```
   before (input set = { e }):        after:

   a1 ----- v1 ----- b1               a1           b1
   |        |        |                |  \       /  |
   |  f_a   e   f_b  |       -->      |f_a  v_m  f_b|
   |        |        |                |  /       \  |
   a0 ----- v0 ----- b0               a0           b0
```

`e = {v0, v1}` is the common edge of the two faces, with one endpoint at
each end. The edge is removed, and the faces become the triangles
`(a0, v_m, a1)` and `(b0, b1, v_m)`, which share only the vertex `v_m`. The
four outer corners `a0`, `a1`, `b0` and `b1` do not move.

`v_m` is not a new vertex. It is whichever of `v0` and `v1` survives (§4.2),
moved to the midpoint of `e`; the diagram renames it because its position
changed.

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

     v0 -e0- v1 -e1- v2 ----e2---- v3            v_m   (single survivor)
     x=0     x=1     x=2           x=6           x=2
```

All four vertices are one component, because each input edge meets the next
at a shared vertex. They fuse to one survivor at one centroid, not to three
pairwise midpoints. The centroid counts a vertex once for each input edge on
it (§4.1), so the weights here are 1, 2, 2, 1 and the divisor is 6:
`(0 + 2*1 + 2*2 + 6) / 6 = 2`. The plain average of the four positions would
be `9 / 4 = 2.25`.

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
   pass first: for every per-loop customdata layer that satisfies the
   has-math predicate (§6.1), walk each connected *loop-data island*
   across the input edges (§6.2) and snap every loop's value in that
   layer to the island's per-scalar-component min/max midpoint (§6.3 — the
   centre of the value's bounding box, *not* a mean). This happens
   *before* the topology surgery so the loops still exist to be blended.
2. **Mark the input edges.** Flag every edge of the input set with
   a transient mark so the component flood (§5) can recognise them.
3. **Per-component flood and survivor pick (§4, §5).** Go through the
   mesh's edges in storage order. For each marked edge not yet taken by an
   earlier flood, walk its **vertex shell over marked edges** to gather the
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
and scale the sum by the count of endpoints accumulated. Note this is a sum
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

The last bits of the result depend on how it is computed. To match BMesh's, use
single precision throughout:

1. Start from zero. Take the edges in the order of the flood (§5.1), and for each
   add the position of its first stored end, then that of its second.
2. Round `1 / count` to single precision, and multiply each axis of the sum by it.
   Dividing the sum by `count` can give another last bit unless `count` is a power
   of two.

For example, let the flood take `(a, b)`, `(a, d)` and `(b, c)`, each written with its
first stored end first. The `x` coordinates are `a = -0.9`, `b = 0.8`, `c = 1.0` and
`d = -0.6`. The sum times the rounded `1/6` is `0.033333354`. Dividing the same sum by 6
gives `0.03333335`. Adding `(b, c)` before `(a, d)` gives `0.033333343` either way.

Every vertex in the component is then moved to this centroid *before*
the weld, so the survivor sits exactly there and the non-survivors
(about to be deleted) are coincident with it at delete time.

### 4.2 The survivor

The survivor is **the first stored end of the last edge that the flood takes**.
§5.1 gives the order in which it takes them. Every other vertex of the component
maps onto the survivor in the weld's targetmap. Vertex indices play no part, and
neither does the order of the input set.

The choice decides five things:

- **Which vertex stays**, in its own storage slot and with its own vertex layers. The
  weld blends no vertex data ([`../BMESH.md`](../BMESH.md) §10.4.5), so the layers of
  the other vertices are lost.
- **Which edges stay.** An edge between the survivor and a vertex in no component stays,
  with its slot and its layers. At any other vertex of the component, such an edge is
  deleted. Its place is taken by the edge that already joins the survivor to the outside
  vertex, which keeps its own layers, or else by a new edge with a copy of the old one's
  layers ([`WELD_VERTS.md`](WELD_VERTS.md) §5.1, §5.4). An edge between two components
  stays only if both its ends are survivors.
- **Which faces stay.** Look at the runs of neighbouring corners that a face has in the
  component. One run shrinks to one corner, whichever vertex survives, and the face stays
  if at least three corners are left. With two or more runs, separated by corners outside
  the component, the survivor decides. If it is on the face, the weld first splits the face
  between a source and the survivor ([`WELD_VERTS.md`](WELD_VERTS.md) §4.1), and each piece
  with at least three corners left stays. If it is not, the merged face would visit the
  survivor twice, and it is dropped. In every case a face that becomes a double of another
  is dropped too ([`WELD_VERTS.md`](WELD_VERTS.md) §5.3).
- **Which slot a face is in.** The weld also splits a face with one run if the survivor is in
  the run and not next to every other corner of it. The piece that stays can then be the
  new half, in another slot. Take `[a, b, c, q, r]` with `a`, `b` and `c` in the component. If
  `a` survives, the face keeps its slot. If `c` does, the face itself is cut down to
  `[a, b, c]` and dropped, and the new half `[c, q, r, a]` becomes `[c, q, r]`.
- **The position's last bits**, through the order of the sum (§4.1).

Two collapses of one face show how the choice decides which faces stay. The face is `[a, p, q, c, r, s]`, and
the component joins its corners `a` and `c` by edges off the face. Each edge is written
with its first stored end first, and each vertex's disk holds its input edges in storage
order:

| Input edges, in storage order | Order taken | Survivor | What the face becomes |
|---|---|---|---|
| `(a, b)`, `(b, c)`, `(a, d)` | `(a, b)`, `(a, d)`, `(b, c)` | `b`, off the face | nothing: it is dropped |
| `(b, c)`, `(a, c)`, `(b, d)` | `(b, c)`, `(b, d)`, `(a, c)` | `a`, on the face | two triangles, on `a, p, q` and `a, r, s` |

The survivor's header flags do not depend on the choice. The weld merges those
of every vertex in the component into it ([`WELD_VERTS.md`](WELD_VERTS.md)
§3.2): it is hidden only if all of them were, and selected if any was.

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

```

The flood does not step across a non-input edge, so such an edge never
extends a component. Its far vertex can still be in a component, reached by
another route over input edges. The weld ([`WELD_VERTS.md`](WELD_VERTS.md)
§5) then decides what happens to the edge:

- Far vertex in no component: the vertex stays where it is and the edge now
  ends at the survivor. If the survivor already has an edge to that vertex,
  the two merge into one.
- Far vertex in another component: the edge joins the two survivors, and
  merges with any other edge that does.
- Far vertex in the same component: both ends weld to one survivor, and the
  edge is removed although it was not in the input.

Properties of the flood worth stating precisely:

- **It is masked to the input set.** Only marked (input) edges conduct.
  This is what makes the *edge* set — not the vertex set — the unit of
  scoping: a vertex incident to one input edge and three non-input edges
  is in the input edge's component, but the three non-input edges do not
  pull their far verts in.
- **A branch is one component.** A vertex with three incident input
  edges floods all three branches into a single component; the result is
  one survivor, not one-per-branch.
- **Each component is flooded once.** An edge that a flood has taken seeds no
  other, so a component is processed once however many input edges it has.

### 5.1 The order of the walk

The order is fixed by how the mesh is stored. The caller's list only sets marks, so the
order of the input and an edge named twice change nothing.

Two terms are used below. An edge's *first stored end* is the first of the two vertices it
stores ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2). A vertex's
*disk order* starts at its disk anchor and follows the disk's `next` links (§6.1 and §6.5
there).

**Seeds.** Go through all the mesh's edges in storage order
([`../BMESH.md`](../BMESH.md) §3, *Storage order*). Each marked edge that no flood has
taken yet seeds the next component.

**The walk.** It keeps a queue of edges, first in, first out:

1. Go to the seed's first stored end. Queue every marked edge there, in the vertex's disk
   order from its anchor. The seed is one of them, and not always the first.
2. Take the edge at the front of the queue.
3. At that edge's first stored end, queue every marked edge that has never been queued,
   in disk order. Then do the same at its second stored end.
4. Repeat steps 2 and 3 until the queue is empty. The edge taken last gives the survivor
   (§4.2).

An edge counts as seen when it is queued, not when it is taken. An edge that two queued
edges both reach therefore keeps the place that the earlier one gave it. Two marked edges
that join the same two vertices are queued one by one, and both count in the centroid (§4.1).

*A branch.* The stored edges are `e0 = (h, x)`, `e1 = (h, y)`, `e2 = (h, z)` and
`e3 = (x, w)`, first end first. All are marked, and `h`'s disk holds them in that order.

| Step | New in the queue | Queue after it |
|---|---|---|
| start at `h` | `e0`, `e1`, `e2` | `e0 e1 e2` |
| take `e0` | none at `h`, `e3` at `x` | `e1 e2 e3` |
| take `e1`, then `e2` | none | `e3` |
| take `e3` | none | empty |

The survivor is `x`, the first end of `e3`.

*A closed ring.* The stored edges are `e0 = (a, b)`, `e1 = (b, c)`, `e2 = (c, d)` and
`e3 = (d, a)`. The disk of `a` is `e0 e3`, and that of `d` is `e2 e3`.

| Step | New in the queue | Queue after it |
|---|---|---|
| start at `a` | `e0`, `e3` | `e0 e3` |
| take `e0` | none at `a`, `e1` at `b` | `e3 e1` |
| take `e3` | `e2` at `d`, none at `a` | `e1 e2` |
| take `e1`, then `e2` | none | empty |

The survivor is `c`, the first end of `e2`. The walk goes round both ways at once.

*A seed that is not first.* Storage order and disk order differ once an edge has been
deleted. A new edge takes the free slot, which can be before older edges, but goes to the
end of its vertices' disks. Let the slots hold `(a, z)`, `(a, b)`, `(b, c)` and `(z, w)`,
with `(a, z)` made last. It is the seed, but the disk of `a` is `(a, b)`, `(a, z)`. The
walk takes `(a, b)`, `(a, z)`, `(b, c)`, `(z, w)`, and the survivor is `z`. A walk that
took the seed first would end on `(b, c)` and keep `b`.

### 5.2 Storage after the collapse

No element that stays changes its slot. All making and freeing of elements is the weld's,
and [`WELD_VERTS.md`](WELD_VERTS.md) §6.1 gives the slots. The order in which the pairs
are entered into the map has no effect, because the weld goes through the mesh's elements
in storage order. No key of the map is a value of it, so the rules there for chained maps
do not apply.

---

## 6. The `uvs` customdata blend

When `uvs` is set, a companion pass (`collapse_uvs`) runs *before* the
topology surgery and blends per-loop customdata that carries an
interpolation rule, so the loops that survive the weld already agree on
their UV / colour values across the collapsed corner. It runs before the
weld precisely because the loops it averages are about to be reaped or
re-pointed — once weld-verts has rewritten the faces, the corners it
would have read no longer exist as distinct loops.

The pass has three pieces, each of which §6 must pin exactly: **which
layers participate** (§6.1), **which loops form an island** (§6.2), and
**what value the island snaps to** (§6.3). A worked numeric example
follows in §6.4. The salient framing facts:

- The blend runs **per participating layer**, independently. Each UV
  layer, each colour layer, gets its own island flood and its own snap;
  layers never interact.
- It runs **before** the weld, so the loops still exist. After the weld
  reaps loops at collapsed corners, the *surviving* loops already carry
  the blended value.
- It is a **per-scalar-component min/max midpoint**, not a true average of
  every loop value (§6.3). For two float values this coincides with the
  mean; for larger islands it is the centre of the value's bounding box,
  which a parity implementation must match rather than substituting a
  mean. Byte colours are also cut to whole bytes on the way (§6.3).
- With `uvs` **clear**, none of this runs; the loop customdata that
  survives is whatever weld-verts copies through from the original
  loops unchanged ([`WELD_VERTS.md`](WELD_VERTS.md) §5.4).

The dissolve-degenerate cleanup always passes `uvs = true`
([`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md) §5.2) because its
intent is a clean post-cleanup mesh with coherent UVs; callers wanting a
topology-only collapse leave `uvs` clear. Dissolve-degenerate is the
reason this section must be exact: its `collapse uvs=true` step (see
[`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md) §5.2) shares this
identical primitive, so the spec below is the single canonical home for
both operators' UV blend.

### 6.1 Which layers participate — the interpolating-layer predicate

The pass iterates **every per-loop customdata layer** and runs the blend
only on those that satisfy a single predicate, here called
**has-math**. A layer is has-math iff its element type provides *all
five* of these value operations:

1. **equals** — whether two values of the layer count as the same. The
   island flood uses it; the measure and limit for each type are in §6.2.
2. **add** — component-wise addition of one value into another.
3. **multiply** — scaling a value by a scalar factor.
4. **init-min-max** — set the running min and max to their start values. A
   UV starts at `+1e30` and `−1e30`, and a byte colour at 255 and 0. A float
   colour starts at the largest finite float for the min, but at the
   smallest positive normal float (about `1.18e-38`) for the max, which
   matters when every value is negative (§6.3).
5. **do-min-max** — fold one value into the running (min, max)
   accumulators component-wise.

If a layer's type is missing *any* one of these five, it is **skipped**
entirely — left byte-for-byte untouched by the pass. The predicate is a
property of the *type*, not of the individual layer or its data, so an
implementer can decide participation from the layer's type tag alone,
with no inspection of the values.

Concretely, for the per-loop layer types loopmesh must support, the
predicate resolves as:

| Per-loop layer type | Channels | Has-math? | In the blend? |
|---|---|---|---|
| **Float2** (modern UV) | 2 × f32 | yes | **yes** |
| **Color** (float colour, RGBA) | 4 × f32 | yes | **yes** |
| **Byte colour** (RGBA, 8-bit) | 4 × u8 | yes | **yes** |
| Float3 (e.g. a 3-vector attribute) | 3 × f32 | **no** (has interp, but no equals / min-max) | no |
| Float (scalar) | 1 × f32 | **no** (has interp, but no equals / min-max) | no |
| legacy UV map (pre-Float2) | 2 × f32 | **no** (no math ops) | no |
| Int / Int2 / Bool / String | — | no | no |

Two non-obvious consequences worth stating, because a naive
"interpolate every float layer" implementation gets them wrong:

- **A scalar Float per-loop layer is NOT blended.** Even though it is
  per-loop and numeric and *does* interpolate under face-split, its type
  carries no equals/min-max operations, so it fails has-math and is
  skipped. The blend is narrower than "every interpolating layer".
- **A Float3 per-loop layer is NOT blended either**, for the same
  reason — it has an interpolation rule but no equals/min-max, so it is
  skipped. Only the four-channel colour and two-channel UV (and the
  8-bit colour) types qualify.
- A byte-colour layer is blended because of its type. Whether the
  application uses it as a colour makes no difference.

The early-out: if *no* per-loop layer is has-math, the whole pass
returns immediately and the result is identical to `uvs = false`
(see §7, "`uvs = true` on a mesh with no interpolating loop layers").

> **Primitive loopmesh will need.** A per-layer-type predicate
> `layer_participates_in_collapse_blend(type) -> bool` returning true
> exactly for the three has-math per-loop types above, plus a
> per-component min/max accumulator and snap for each (§6.3). Describe
> them by type; do not gate on runtime values.

### 6.2 Which loops form an island — the loop-data island flood

An island is the set of loops that one flood reaches. The flood moves from
vertex to vertex along marked edges only. At each vertex it visits it
compares the corners of all the faces there.

**Seeding.** Take the faces in storage order, and the loops of each from its
first. A loop `l` seeds a flood if its own edge `l.edge` (from `l.vert` to
`l.next.vert`) is marked and no earlier flood of this layer visited `l`. An
unmarked loop never seeds, but a flood can reach it. Each island is snapped
(§6.3) before the next seed is looked for, so a later flood compares against
values that earlier islands may already have changed.

**Expansion.** Take a loop `l` off the frontier. If `l.edge` is unmarked, `l`
stays in the island and goes no further. Otherwise expand from two pivots,
`l` and `l.next`, which sit at the two ends of `l.edge`. For each `pivot`,
take each edge at `pivot.vert` and look at the loops on it. A loop that an
earlier step or flood visited is passed over.

- If some loop on the edge starts at `pivot.vert`, test every loop `r` on the
  edge:
  - An `r` that starts there joins when its value equals the pivot's, whether
    the edge is marked or not.
  - An `r` that starts at the other end joins when the edge is marked and the
    value of `r.next`, which is at `pivot.vert`, equals the pivot's.
- If no loop on the edge starts there, and the edge is marked and has exactly
  one loop, that loop joins without a comparison.
- Otherwise nothing on the edge joins.

```rust
fn expand(mesh: &Mesh, l: Loop, marked: &EdgeMask, layer: Layer, join: &mut impl FnMut(Loop)) {
    if !marked.contains(mesh.loop_edge(l)) {
        return;
    }
    for pivot in [l, mesh.next(l)] {
        let vertex = mesh.loop_vert(pivot);
        let starts_here = |r: Loop| mesh.loop_vert(r) == vertex;
        for edge in mesh.edges_of_vert(vertex) {
            let loops = mesh.loops_of_edge(edge);
            let is_marked = marked.contains(edge);
            if loops.iter().any(|&r| starts_here(r)) {
                for &r in &loops {
                    let corner = if starts_here(r) { r } else { mesh.next(r) };
                    let may_join = starts_here(r) || is_marked;
                    if may_join && layer.equal(mesh.value(corner, layer), mesh.value(pivot, layer)) {
                        join(r); // ignored if already visited
                    }
                }
            } else if is_marked && loops.len() == 1 {
                join(loops[0]); // the boundary loop runs into `vertex`: no comparison
            }
        }
    }
}
```

**Order of the loops.** This order shows in the result only when a UV is NaN
(§6.3). The seed is gathered first. After that, the loop that joined last is
the next to leave the frontier, and a loop is gathered when it leaves. Loops
join at `l` before `l.next`. At each pivot, take the edges in the order of the
vertex's loop fan ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§6.5), and the loops on an edge in radial order from the corner that the fan
reaches first. A boundary loop that joins without a comparison comes straight
after the edge on which its face has its corner at the vertex. Two of them
after one edge come in the radial order of those corners. `expand` above shows
which loops join, not this order: it meets a boundary loop at the loop's own
edge.

**Equal values.** The measure and the limit depend on the layer's type:

| Type | Equal when |
|---|---|
| UV (Float2) | the squared distance `du² + dv²` is below `1e-5`, so a distance below about 0.00316 |
| Float colour | the sum of the squared differences of all four channels is below `1e-3`, so a distance below about 0.0316 |
| Byte colour | all four channels are identical; alpha counts like the others |

Both limits are single-precision constants, and a value exactly at the limit is
not equal. The differences, squares and sum are computed in `f32` too. A value
with a NaN component equals nothing. Its loop can still be in an island with
others: as the seed, whose `next` is a pivot too; because the corner at the
other end of its marked edge matched; or through the one-loop rule, which
compares nothing. The limits apply to the whole value, not to each component:
two UVs that differ by 0.0023 in both `u` and `v` are not equal (squared
distance `1.058e-5`), though either difference alone would be within the limit.
Each comparison is with the current pivot, not with the seed, so the values in
an island can drift further apart than the limit.

**What this gives.** In the diagram, `e = {v0, v1}` is marked and letters
stand for the values at the corners. `•` marks the edge `e`. Faces `f_a` and
`f_b` both have `v0` and `v1`; `f_c` has only `v1`.

```
             d0 ------- d1
               \  f_c  /
                \ [b] /
     a1 -------- (v1) -------- b1
      |       [a] • [a]        |
      |  f_a      e      f_b   |
      |       [c] • [c]        |
     a0 -------- (v0) -------- b0
```

Seed at the loop of `f_a` on `e`. Its two pivots are the corners of `f_a` at
`v0` and `v1`, so both are in the island although `[a]` and `[c]` differ:
values are compared only at one vertex at a time. The corners of `f_b` match
at each end and join. The corner of `f_c` at `v1` has the value `[b]` and
stays out.

- When the two faces run the marked edge in opposite directions, their sides
  are separate islands only if their values differ at both ends. If they
  agree at one end, the flood enters the other face there and goes along the
  marked edge inside it to the other end, so all four corners are one island.
- A marked boundary edge can join two sides that differ at both ends. Take
  two quads whose UVs differ on both ends of the marked common edge, and
  mark as well the boundary edge of the second quad whose loop runs into
  that common edge. If the first quad comes first in storage order, its flood
  reaches that loop through the one-loop rule, without a comparison, and from it
  the whole second side. If the marked boundary edge is the one whose loop
  leaves the common edge instead, the sides stay apart.
- Two faces that run a marked edge in the same direction are not symmetric.
  Both loops on the edge start at the same vertex. At the other vertex no
  loop on the edge starts and there are two of them, so neither joins from
  there. If the values agree at the start vertex, the sides join. If they
  agree only at the other vertex, the second face's corner there joins as a
  loop that goes no further, and its loop on the marked edge seeds an island
  of its own.

**Parallels and differences vs the §5 vertex-shell flood:**

| | §5 vertex-shell flood | §6.2 loop-data island flood |
|---|---|---|
| Walks | edges (yields edges, collects verts) | loops (yields loops) |
| Conducts across | marked input edges only | marked input edges only |
| Extra gate | none (pure connectivity) | value-equality at the connecting corner, except for a marked boundary loop that runs into the vertex |
| Stops when | no more marked edges reachable | no unvisited loop can join by the steps above |
| Unit produced | one survivor + centroid per component | one snapped value per island |

The decisive difference is the **value-equality gate**. The §5 flood is
pure connectivity: a component is everything wired together through
marked edges. The §6.2 flood also compares values at each vertex, except
for the boundary loop above, so one component can hold several islands in a
layer, each snapped on its own.

> **Primitive loopmesh will need.** A loop-island flood helper
> parameterised by (a) the marked-edge mask, (b) the layer offset, and
> (c) the layer's equals predicate, yielding the loops of one island
> from a seed loop, with a global visited-set so each loop is emitted
> once. Structurally it mirrors the §5 walk but emits loops and compares
> values at each around-the-vertex step.

### 6.3 What the island snaps to — the component-wise min/max midpoint

Once an island's loops are gathered, every loop in it is snapped to a
single value computed as the **component-wise midpoint of the island's
value range**:

```
   for each scalar component k of the layer's value:
       lo[k] = min over all island loops of loop.value[k]
       hi[k] = max over all island loops of loop.value[k]
       mid[k] = half(lo[k]) + half(hi[k])
   then set every island loop's value to mid.
```

For a float, `half(x)` is `x * 0.5` and `mid` is the ordinary midpoint. For a
byte it is `x * 0.5` with the fraction dropped, as below.

The min and max are taken **independently per scalar component**, not by
any vector norm and not by picking a single "most central" loop. The
result is the **centre of the value's axis-aligned bounding box**:

- A **Float2 UV** value `(u, v)` snaps to
  `( (min_u + max_u)/2 , (min_v + max_v)/2 )`. The u-midpoint and
  v-midpoint are computed from independent u- and v-ranges; the result
  is generally *not* any loop's original value and *not* the mean of the
  values.
- A **Color** value `(r, g, b, a)` snaps to the component-wise
  bounding-box centre over all four channels independently.
- A byte colour snaps per channel, and becomes a byte again at each half:
  `mid = trunc(lo * 0.5) + trunc(hi * 0.5)`. The sum never exceeds 254, so
  it does not wrap.

| `lo`, `hi` | Halves | `mid` | Exact midpoint |
|---|---|---|---|
| 5, 7 | 2 + 3 | 5 | 6 |
| 10, 13 | 5 + 6 | 11 | 11.5 |
| 201, 251 | 100 + 125 | 225 | 226 |
| 0, 255 | 0 + 127 | 127 | 127.5 |
| 5, 5 | 2 + 2 | 4 | 5 |

Two odd extremes land one below the exact midpoint, and one odd extreme
drops the half. An odd channel therefore goes down by one even when every
loop of the island already has the same value, or when the island has only
one loop; an even one keeps its value. A test must compare bytes exactly.

A float-colour component with no value above the start of the running max
(§6.1) does not land on its midpoint. If all are negative, `mid` is
`lo * 0.5`: values of −1 and −3 give −1.5, and a second pass gives −0.75. If
all are 0, it is about `5.9e-39`.

A NaN is handled per component, and differently in the two float types. In a UV
pool a NaN replaces the running min and max, and the next value replaces the
NaN, so only the values gathered after the last NaN count; if a NaN is gathered
last, `mid` is NaN. In a float-colour pool a NaN is passed over wherever it
comes, and a component that is NaN in every loop gets half the largest `f32`,
about `1.7e38`.

| Values in gathering order | UV `mid` | Float-colour `mid` |
|---|---|---|
| NaN, 2, 4, 8, 16 | 9 | 9 |
| 1, 2, NaN, 8, 16 | 12 | 8.5 |
| 1, 2, 4, 8, NaN | NaN | 4.5 |
| all NaN | NaN | about `1.7e38` |

The gathering order is in §6.2 for an island, and in
[`AVERAGE_VERT_FACEDATA.md`](AVERAGE_VERT_FACEDATA.md) §6.1 for its pool.

Why min/max-midpoint and not a mean: the midpoint depends only on the
two extreme values per component, so it is **insensitive to how many
loops carry interior values** and, unless a UV is NaN, to the order they were
visited. A mean
would shift toward whichever value is duplicated more. Matching the
midpoint exactly is required for parity; substituting a mean diverges
the moment an island has three or more loops with non-symmetric values.

> **Primitive loopmesh will need.** For each has-math per-loop type, a
> `(init_minmax, fold_minmax, midpoint)` triple operating component-wise:
> seed `lo`/`hi` to the type's start values (§6.1), fold every island
> value into them, then write `half(lo) + half(hi)` per component. This is the
> same shape as the "average-vert-facedata" min/max-midpoint used
> elsewhere; collapse-uvs differs only in *which loops* it gathers
> (§6.2's island) before snapping.

### 6.4 Worked numeric example

A lone triangle with all three edges marked, and a different UV at each corner.
They are one island: a loop on a marked edge brings in its `next`, if no
earlier flood has it, because that loop is itself a pivot and equals itself
(unless it has a NaN, §6.2). Equality is asked only of corners at the same
vertex, so the UVs at different vertices of an island can be any distance
apart.

```
   island loops and their UVs:
       l0 : (0.0, 0.2)
       l1 : (0.4, 0.1)
       l2 : (0.1, 0.9)

   per-component min / max:
       u: min = 0.0, max = 0.4   ->  mid_u = (0.0 + 0.4) / 2 = 0.20
       v: min = 0.1, max = 0.9   ->  mid_v = (0.1 + 0.9) / 2 = 0.50

   snapped value written to ALL THREE loops:
       (0.20, 0.50)
```

Note the result `(0.20, 0.50)`:

- is **not** any input loop's value;
- is **not** the mean, which would be
  `((0.0+0.4+0.1)/3, (0.2+0.1+0.9)/3) = (0.1667, 0.40)` — distinctly
  different, because `l2`'s high v=0.9 and `l0`'s low u=0.0 are extremes
  that the midpoint centres on but the mean dilutes;
- couples the two components only through *which loops are extremal*:
  the u-midpoint comes from `l0` (min) and `l1` (max), the v-midpoint
  from `l1` (min) and `l2` (max) — each axis independent.

For floats, a two-loop island gives the mean of the two values (the
midpoint of a two-point range is its mean), which is why the simplest
shared-edge collapse (§9's `two_quads_shared_edge` UV pin) cannot
distinguish midpoint from mean — the contrast only appears at three or
more loops with non-symmetric values, as above. A parity test that wants
to pin the *midpoint* contract specifically must use a 3+-loop island
with values whose mean and bounding-box centre differ.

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

- **A face with two or more separate runs of corners in the same component.**
  If the survivor is one of the face's corners, the weld splits the face along
  a chord before merging ([`WELD_VERTS.md`](WELD_VERTS.md) §4). Otherwise the
  face is dropped. §4.2 has an example of each.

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
        collapse_uvs(mesh, &params.edges); // per has-math layer (§6.1), island by island
    }

    // Phase 2 (§3) — mark the input edges so the flood recognises them.
    for &e in &params.edges {
        set_input_mark(mesh, e);
    }

    let mut targetmap: Map<VertRef, VertRef> = Map::new();

    // Every edge that any flood has queued. It lasts across seeds, so that a
    // component already flooded yields nothing when another of its edges comes up.
    let mut queued = EdgeSet::new();

    // Phase 3 (§4, §5) — per-component flood, centroid, survivor.
    for e_seed in edges_in_storage_order(mesh) {
        if !is_input_marked(mesh, e_seed) {
            continue;
        }
        // Flood e_seed's vertex shell across marked edges only, in the order of
        // §5.1, gathering the whole component and summing its endpoints.
        let mut centroid = Vec3::ZERO;
        let mut endpoint_count = 0;
        let mut component_edges = Vec::new();
        for e in flood_in_order(mesh, endpoint0(e_seed), INPUT_MARK, &mut queued) {
            component_edges.push(e);
            centroid += position(mesh, endpoint0(e));
            centroid += position(mesh, endpoint1(e));
            endpoint_count += 2;
        }
        if component_edges.is_empty() {
            continue; // already consumed by an earlier component's flood
        }
        centroid *= 1.0 / endpoint_count as f32; // §4.1: not a division

        // §4.2 — the survivor is the first stored end of the edge taken last.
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

- **`collapse_uvs`** (the §6 pass) — a loop-data island flood (§6.2)
  plus a per-scalar-component customdata min/max-midpoint snap (§6.3). Runs only
  when `uvs` is set, and only on has-math per-loop layers (§6.1 — Float2
  UV, float Color, byte colour; scalar Float and Float3 are skipped).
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
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md), and each component keeps the
same vertex. What a comparison has to take into account:

- **Survivor identity.** The flood fixes which vertex stays (§4.2, §5.1). An
  implementation that keeps another one leaves other vertex layers, and can leave
  other faces, so the two meshes need not be isomorphic. The canonical comparison
  ignores handles and indices. To test the survivor itself, compare storage slots,
  or a vertex layer with a different value on each vertex.

- **Component-flood order.** It is part of the contract through the survivor. Two
  orders that keep the same vertex give the same mesh, up to the last bits of the
  centroid (§4.1).

- **Centroid float tolerance.** The edge-endpoint-weighted centroid
  (§4.1) is a float average; two implementations agree within the
  position-quantisation epsilon of the canonical comparison. With §4.1's order and
  scaling they agree bit for bit.

- **`uvs` per-loop blend.** The `uvs = true` blend (§6) is observable
  only when the test captures the per-loop customdata layer (UVs /
  colours) and the canonical form compares it. When the canonical form
  is topology + position only, the `uvs` axis is the natural follow-up,
  not the first pin — the topology outcome is identical with `uvs` on or
  off (§7).

> **Canonical-form coverage caveat.** The standard
> [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) canonical form captures
> topology and the survivor's position. It does not show which vertex
> survived, which needs the slot or layer check above. The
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
  identical but the surviving loops' UVs differ (snapped to the island
  midpoint vs copied-through). The pair is what makes the `uvs` row meaningful — a
  regression that ignores the flag passes the topology assertion either
  way, so only the captured-layer comparison distinguishes them.

- **Wire-edge collapse.** `wire_edge_pair`: a single wire edge with no
  incident face collapses its two endpoints to the midpoint, leaving one
  vert and no edges. Pins the radial-empty path (§7).

- **The survivor by slot.** The branch, the ring and the seed that is not first from §5.1,
  a chain with its seed in the middle, the two hexagons of §4.2, and a face with one run of
  three corners whose survivor is off it. Give each vertex a layer value of its
  own, and check which one is left.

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
