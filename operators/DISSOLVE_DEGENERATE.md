# Dissolve Degenerate

**Dissolve-degenerate** collapses edges shorter than a tolerance and clips
**ears**, which are face corners folded back on themselves so that their two sides
nearly coincide. It is the fifth and last member of the dissolve family. The other four,
[`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md),
[`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md),
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) and
[`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md), remove what the caller selects, with
per-element guards. Here the input edge set only says what may be tested. Two
tests on the vertex positions, both against `dist`, decide what goes.

Use it before operators that need non-degenerate geometry (`triangulate`, `bevel`, plane
bisection, booleans), or after ones that can leave short edges and folded faces (import
filters, lattice deforms, snapped edits). At `dist = 0` it collapses nothing for
its length, and clips only the corners whose computed gap is exactly 0 (§8).

Unlike its siblings, dissolve-degenerate **owns no surgery primitives
of its own**: it composes the higher-level `collapse` operator and the
two Euler operators **split-edge-make-vert (SEMV)** and
**split-face-make-edge (SFME)**
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1, §8.3)
to do its work. The short-edge pass (§5) marks edges and collapses them. The ear
pass (§6) then walks the mesh that is left, splits edges and faces, and marks edges
in turn, and a second `collapse` (§7) takes those.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | Candidate edges for the §5 short-edge pass and the §6 ear-clip pass. An edge outside the set is never collapsed for its length, and no corner that has it as a side is tested. |
| `dist` | float | (caller-supplied) | Geometric tolerance (world units). The short-edge pass §5 collapses any input edge whose squared length is below `dist * dist`. The ear-clip pass §6 clips any corner whose fold gap (§4) is at most `dist`. §8 says what `dist = 0` does. |

The operator emits no output buffers. Each run of short edges becomes one vertex. Each
ear's two sides become one edge, from the corner vertex to the point where the far
end of the shorter side is merged. That edge may have no face (§6.2.4).

The two parameters interact:

- The set limits what is tested, so a caller can keep the cleanup to a region. Pass
  every edge to clean the whole mesh. An edge outside the set can still be
  collapsed in §7, as the third side of a clipped triangle (§6.2.1) or as
  a diagonal that was there before the split (§6.2).
- `dist` is a single tolerance shared by both passes. There is no
  separate "edge tolerance" / "ear tolerance" knob — they are the same
  number.

Compared to [`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md), the closest
sibling: dissolve-limit gates on a *dihedral* angle tolerance and runs
a heap-driven priority sweep; dissolve-degenerate gates on a *length /
distance* tolerance and runs an iteration-order sweep with a single
re-cleanup batch. Dissolve-limit is "remove what's visually
indistinguishable"; dissolve-degenerate is "remove what's numerically
broken".

---

## 2. The structural picture

For a manifold mesh with a single sub-tolerance edge `e = (v0, v1)`
between two regular faces, the surgery is:

```
   before:                              after:

   +------ v0 -----+                    +               +
   |       |       |                    | \           / |
   |  f_a  e  f_b  |        -->         | f_a  v_m  f_b |
   |       |       |                    | /           \ |
   +------ v1 -----+                    +               +

   |e| < dist; e sits between two       e gone; v0 and v1 merged into
   manifold faces.                      a single vert v_m at the
                                        midpoint; each face has lost a
                                        corner, and the two share only
                                        v_m.
```

The short edge is removed by the `collapse` BMOP (§5.2; full algorithm
in [`COLLAPSE.md`](COLLAPSE.md)), which floods each connected run of
flagged edges into one component and merges that component to a single
survivor at its centroid — for a lone short edge this is exactly an
edge-collapse to the midpoint (cf.
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5).
The two endpoints `v0` and `v1` are merged into one vert `v_m`. A face
that used the collapsed edge loses a corner, and is dropped if fewer than
three are left.

For an `n`-edge contiguous chain of sub-tolerance edges all in the
input set, the whole chain is one component and reduces to a single
vert in one step. It goes to the centroid of [`COLLAPSE.md`](COLLAPSE.md) §4.1, which counts a
vertex once for each flagged edge at it: the vertices of a two-edge chain weigh 1, 2 and 1.
Collapsing the edges one at a time to their midpoints gives another point, which depends on
the order. The flood order of [`COLLAPSE.md`](COLLAPSE.md) §5.1
decides which of its verts stays. That vert keeps its own vertex layers,
and the choice can decide whether a face stays
([`COLLAPSE.md`](COLLAPSE.md) §4.2).

A folded corner whose two sides are both in the input set is clipped by §6. The
surgery joins the far end of the shorter side to the point at the same distance
along the longer side with a diagonal, and §7 collapses the diagonal. The corner
vertex stays where it was.

The counts change as follows:

- A component of `k` vertices loses `k − 1` of them in a collapse. Each edge that
  §6 splits adds one vertex.
- Every flagged edge goes, and edges that come to join the same two vertices
  merge into one.
- A face goes when a collapse leaves it fewer than three corners. A triangle whose
  three edges are short becomes one vertex.

---

## 3. Algorithm overview

The operator runs three sequential phases over the input edge set:

1. **§5 Short-edge pass.** Iterate every edge of the mesh; for each
   input edge whose squared length is below `dist * dist`, mark with
   the **collapse-pending flag**. Also clear the loop-tested flag on every
   loop of the mesh, for §6.
2. **§5.3 First collapse batch.** If any edges were flagged in §5,
   invoke the `collapse` BMOP on the flagged subset. Every flagged
   edge is collapsed; endpoints merge; degenerate adjacent faces are
   cleaned up by the collapse operator.
3. **§6 Ear-clip pass.** Iterate every edge of the mesh; for each
   *surviving* input edge with a non-empty radial cycle, walk the
   radial cycle and test each loop for the **ear condition**: the loop's
   previous edge around its face is also an input edge, neither side is flagged
   for collapse, and the fold gap of §4 is at most `dist`. Apply the surgery of §6.2, which
   flags one edge for collapse.
4. **§7 Second collapse batch.** If any edges were flagged in §6,
   invoke the `collapse` BMOP again on the flagged subset.

The two-batch shape is significant: the §5 collapses run *before* the
§6 walk so that the ear-clip pass sees the post-collapse topology
rather than re-discovering ears that were already going to be collapsed
by the short-edge pass. The §7 batch finishes the job — the joining
edges §6 introduced are scheduled for collapse separately because the
ear-clip pass cannot collapse them mid-walk without invalidating the
radial cycle it is iterating.

The operator does not iterate to a fixed point. A single
edge-pass / ear-pass / cleanup-pass cycle is one invocation of the
operator. One call can leave folded corners that another would clip; see §10.

The collapse-pending flag is a **transient tool-flag**
(see [`../BMESH.md`](../BMESH.md) §7), allocated for the duration of
the operator and discarded at finish. It is not visible to callers and
does not survive the operator. The flag is set on edges only; verts
and faces have no role in the per-edge gating beyond their geometry
(used to compute lengths and fold gaps).

---

## 4. The fold gap

The ear-clip pass §6 looks for **ears**: face corners folded back on themselves,
so that the two sides nearly coincide. A loop names the corner. The **corner
vertex** is the loop's vertex, the **incoming side** is the previous loop's edge,
from the previous corner vertex to this one, and the **outgoing side** is the
loop's own edge, from this vertex to the next.

The test measures the **fold gap**: the distance from the far end of the shorter
side to the point at the same distance along the longer side.

```text
   folded, gap near 0:

            /------- p
      corner
            \------- q ------- next

   straight, gap = 2 * shorter side:

      p ------- corner ------- q ------- next

   p: the far end of the shorter side, here the previous corner vertex
   q: the point at the same distance from the corner along the longer side
```

With an angle `a` between the two sides, both taken outwards from the corner, the gap is
`2 * min(len_prev, len_next) * sin(a / 2)`. It is zero for a corner folded back
on itself and largest, twice the shorter side, for a straight one.

So a corner with a side of at most `dist / 2` is clipped at any angle, and a straight
corner is clipped only then. An input side that was at least `dist` long in §5
and has not changed since gives a straight corner a gap of at least `2 * dist`. The
first collapse can move a vertex and leave an input side shorter than that. Take
`dist = 0.01` and a chain of short edges between vertices at 0, 0.009 and 0.018 on the
x axis, with an input edge of length 0.0101 from the first of them to a vertex at 0.0101.
The chain merges at 0.009 and the edge is then 0.0011 long. If the first vertex is the one that
stays, the edge is still an input edge (§6.1), and a straight corner at its other end is
clipped.

Compute it in `f32` from the two directions:

```rust
fn fold_gap(mesh: &Mesh, l: LoopRef) -> (f32, f32, f32) {
    let corner = position(mesh, loop_vert(mesh, l));
    let to_prev = position(mesh, loop_vert(mesh, loop_prev(mesh, l))) - corner;
    let to_next = position(mesh, loop_vert(mesh, loop_next(mesh, l))) - corner;

    let (u_prev, len_prev) = normalize_or_zero_with_length(to_prev);
    let (u_next, len_next) = normalize_or_zero_with_length(to_next);

    let gap = (u_prev - u_next).length() * len_prev.min(len_next);
    (gap, len_prev, len_next)
}
```

`normalize_or_zero_with_length` is the routine of
[`../BMESH.md`](../BMESH.md) §11.1.4 with the length it returns. Its details
decide which corners are clipped at small `dist`:

- **Reciprocal.** It multiplies each component by the rounded `1 / len`. At
  `dist = 0` a division gives other answers. Sides `(7, 0, 0)` and `(41, 0, 0)`
  lie exactly on each other, but 41 times the rounded `1 / 41` is the next
  value below 1. The gap is above 0 and the corner stays. For `(3, 3, 0)` and
  `(5, 5, 0)` the two directions come out equal and the corner is clipped, where
  a division leaves a gap.
- **Short side.** A side whose squared length is at most `1.0e-35`, which is a
  length of about `3.16e-18`, has a zero direction and a length of exactly 0. The
  gap is then 0 at any angle.
- **Long side.** A side longer than about `1.84e19` has an infinite squared
  length, so its direction is zero and its length infinite. If the other side is
  ordinary, the gap is the length of that side at any angle. If both overflow, the
  gap is zero times infinity, which is NaN.

The corner is clipped when:

```
  gap <= dist
```

Test it in this form. A NaN gap fails the comparison, and the corner stays. The
opposite test, `gap > dist` to skip, lets the NaN through.

The edge-length test in §5 compares squared lengths, `length_sq < dist * dist`. It is strict
and does not use the normalisation.

---

## 5. Phase 1 — short-edge collapse

For every edge `e` in the mesh (the iteration is whole-mesh, not
restricted to the input set):

### 5.1 Per-edge marking

- If `e` is in the input set and `length_sq(e) < dist * dist`, mark `e` with the
  **collapse-pending flag**.
- Whether or not `e` is an input edge, **clear the loop-tested flag** on every
  loop in its radial cycle. The walk of §6 sets the flag when it tests a loop.

A loop is in the radial cycle of one edge, its outgoing one, so this pass and the
walk of §6 both reach a corner from its outgoing side. The flag is still needed.
A surgery splits edges, which moves loops to another radial cycle, and the walk
then goes round that cycle from a new start (§6.3). It can meet a loop that it has
already tested.

The §5 marking is one pass over every edge of the mesh. The cost is
O(|E|) work for the per-edge test and O(sum of radial cycle lengths)
work for the loop-flag clear, which on a manifold mesh is also O(|E|)
(every loop is in exactly one edge's radial cycle).

### 5.2 The `collapse` BMOP

When the §5 pass flagged at least one edge, the operator invokes
BMesh's `collapse` BMOP on the flagged subset. The `collapse` operator
takes a set of edges, groups them into connected components, and merges
all the verts of each component onto one of them
([`COLLAPSE.md`](COLLAPSE.md) §3). The operator handles:

- **Chains of input edges.** Flagged edges that share an endpoint are in
  one component. The `collapse` operator maps every vert of the component
  onto one survivor and merges them all at once
  ([`COLLAPSE.md`](COLLAPSE.md) §5).
- **Degenerate faces produced by the collapse.** When a face had a
  flagged edge as one of its corners, the collapse removes one of its
  loops; if that brings the face's corner count below 3, the face is
  killed and its remaining loops are cleaned up.
- **UV / customdata preservation.** The `uvs=true` slot tells the
  `collapse` operator to also blend per-loop customdata at the
  collapse site. This blend is the `collapse_uvs` pass, fully specified
  in [`COLLAPSE.md`](COLLAPSE.md) §6 (the canonical home): a per-layer
  loop-data island flood (§6.2) followed by a per-component min/max
  midpoint snap (§6.3). Note this is a *different* rule from the vertex
  position centroid — the position merge uses the edge-endpoint-weighted
  centroid of [`COLLAPSE.md`](COLLAPSE.md) §4.1, whereas the customdata
  blend uses the bounding-box midpoint of the island's per-loop values,
  which is not a weighted mean. Byte-colour layers are blended too, and
  lose the fraction of each half ([`COLLAPSE.md`](COLLAPSE.md) §6.3). Two
  UVs or float colours within the limits of §6.2 there count as equal.

The dissolve-degenerate operator always passes `uvs=true` — the
customdata cleanup is part of the intended semantics, not a separate
opt-in. Callers wanting topology-only collapse without customdata
blending must use a different operator (e.g. a bare edge-collapse Euler
operator, JVKE — see
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5).

### 5.3 Why one batched call

Each individual collapse could be invoked as a single edge-collapse
Euler operator (JVKE) per edge. The batched `collapse` operator is used
instead for three reasons:

- **Single normals-update.** The `collapse` operator defers normals
  recalculation to a single pass after the whole operator completes,
  rather than the implicit refresh per pairwise collapse that the
  per-edge form would do.
- **Chain handling.** The operator merges each connected run of flagged
  edges in one step. A loop of single collapses would have to look up
  again the ends of each edge whose neighbour it has already collapsed.
- **Tool-flag locality.** The collapse-pending flag is set on the
  edges; the BMOP reads the flag set directly, avoiding a per-call
  parameter list of edge pointers (which would also have to be kept
  alive and re-validated as collapses kill edges).

---

## 6. Phase 2 — ear clip

After the §5 collapses, every surviving input edge is re-walked for
the ear-clip pass. The walk is whole-mesh again; per surviving edge
`e` whose radial cycle is non-empty:

### 6.1 Per-loop ear test

For each loop `l` in `e`'s radial cycle:

- Skip `l` if it is loop-tested. Otherwise mark it loop-tested, whatever the
  tests below decide.
- Skip if the loop's previous edge around its face, the incoming side, is not
  in the input set. At the start of a walk the outgoing side is `e`, an input
  edge, so both sides have to be candidates. After a surgery the walk can be on a
  new edge, which is not in the input set (§6.3). The outgoing side needs no test of its own:
  it is an input edge or a piece cut from one. An edge that the §5 collapse made in place of an
  input edge is not in the input set ([`WELD_VERTS.md`](WELD_VERTS.md)
  §5.3.1), so neither corner at its ends is tested. An input edge that
  the collapse left in place, or merged others into, still is.
- Skip if either side has the collapse-pending flag. The edges flagged in §5 are
  gone by now, so the flag comes from an earlier surgery in this pass: on the
  third side of a triangle (§6.2.1), or on an existing edge that a split took as its
  diagonal (§6.2).
- Compute the fold gap of §4. Go on to the surgery only if `gap <= dist`.

For example, take a triangle with sides of 2, 2.0095 and 0.0103 and `dist = 0.01`. The
gap is below `dist` at the corner between the two long sides, and also at the one
between 2.0095 and 0.0103. If the walk reaches the first corner first, its surgery
flags the side of 0.0103, and the second corner is skipped. If it reaches the second
corner first, the surgery splits the side of 2.0095 and the mesh that is left is
another one.

### 6.2 Per-shape ear surgery

**Every face split in this section** runs between the two loops beside the corner under
test, from the previous one to the next. The input face keeps the triangle, and the
new face gets the rest. If an edge already joins the two vertices, the split
adopts it as the diagonal
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.1), and that
edge is flagged for collapse.

On a face that visits a vertex more than once, those loops need not be the
first visits. Take `[0, 1, 8, 2, 3, 9, 0, 5, 2, 6, 10, 4, 7]` with an equal ear
at 5. The split runs from the second visit to 0 to the second visit to 2, and
the triangle is `[0, 5, 2]`. In §6.2.2 and §6.2.3, find the two loops again
after the edge split, because one of them is now at the new vertex.

**An ear with one vertex on both sides**, as in `(a, b, a, c)` at `b`, has two sides
of the same length, because both join `a` and `b`. It is an equal ear (§6.2.1) with no
diagonal. BMesh does not test for this. The split takes the first edge in the disk cycle
of `a` as its diagonal, whatever that edge is, and the collapse merges that edge's ends.
On `[0, 5, 0, 2, 3]` beside `[5, 4, 6]` and `[6, 4, 7]`, with `{0, 5}` as input, the edge
taken is `{0, 3}`: the first face is gone, the other two stay, and the mesh is valid. On
other meshes with such an ear BMesh crashes. An implementation that refuses the split and
flags nothing keeps the ear, which differs from BMesh on that mesh.

**The triangle at the ear** goes in §7, unless a later surgery in another face cuts one of its
sides (§6.4). The corner counts below are for a face that no other surgery cuts.

Three sub-cases, distinguished by the relationship between `len_prev`
and `len_next`:

#### 6.2.1 Equal-length ear (`|len_prev - len_next| <= dist`)

The far ends of the two sides are close to each other. Merging them closes the
ear.

- **Triangle face (side count is 3).** Flag the loop's next edge around the face,
  which is the side opposite the corner. §7 merges its two ends, which
  leaves the triangle two corners. The opposite side is flagged even if it is not in the input set. This is
  the only edge of the original mesh, besides a diagonal that already exists,
  that the operator can collapse without its being an input edge.
- **Larger face.** Split the face between the previous and the next corner vertex
  with split-face-make-edge (SFME,
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3), and flag the
  diagonal. The split leaves a triangle with the ear at its tip and an
  `(n−1)`-gon. §7 merges the diagonal's two ends, and the
  other face is left with `n − 2` corners. On a quad that is two, and that face goes
  too.

#### 6.2.2 `len_prev < len_next` (incoming side shorter)

- Split the outgoing side at the fraction `len_prev / len_next` from the corner
  vertex, with split-edge-make-vert (SEMV,
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1). The new
  vertex is at `corner + (len_prev / len_next) * (next - corner)`, as far from the corner as
  the previous corner vertex, and at most `dist` from it, up to rounding. In
  a layer whose type does not interpolate it copies the corner vertex
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1).
- The piece next to the corner is a new edge. The far piece keeps the original
  edge, and with it the input flag.
- Split the face between the previous corner vertex and the new vertex, and flag
  the diagonal.

§7 merges the new vertex with the previous corner vertex. The face then runs from
there along the far piece of the longer side and has `n − 1` corners. If the input face
was a triangle, that is two, and nothing is left of it. Its third side and the far piece then join the same two vertices and become one
edge, which stays.

#### 6.2.3 `len_next < len_prev` (outgoing side shorter)

The mirror image:

- Split the incoming side at the fraction `len_next / len_prev` from the corner
  vertex. The piece next to the corner is again the new edge, and the new vertex copies
  the corner vertex's non-interpolating layers as in §6.2.2.
- Split the face between the new vertex and the next corner vertex, and flag the
  diagonal.

§7 merges the new vertex with the next corner vertex. The corner counts are those of §6.2.2.

#### 6.2.4 What the surgery leaves

The collapse in §7 merges the two ends of the diagonal, at their midpoint if
nothing else joins them. The corner vertex is not one of them and does not move.
The two edges from it to the diagonal's ends become one. If no other face used
either of them, that edge has no face, and the corner vertex stays on it. The
operator does not remove such an edge or vertex.

```text
   face [p, c, n, x, y], folded at c, p nearer than n
   c is one vertex, drawn twice so that its two sides can be told apart

   before                                after

        y ------------------ x                y ------------------ x
         \                  /                  \                  /
    c --- p                /              c --- m ------------- n
    c ------------------- n
                                          m: p and the new vertex, merged
                                          c-m: no face
```

With sides of equal length `n` merges with `p` as well, and the face is
`[m, x, y]`.

**A side of no length** (§4) has a gap of 0, so the corner is clipped at any `dist` if the
walk reaches it. §5 removes such an input edge first, unless `dist * dist` is no
greater than its squared length. At `dist = 0`, two sides of no length make an equal
ear. One of them makes an unequal ear, and the other side is cut at fraction
0. The new vertex is then at the corner vertex's position, and the near piece has no
length. What happens to another face on the side that was cut depends on which side that was:

- **The outgoing side was cut.** The walk goes on round the near piece (§6.3). In a face
  that runs the same way as the ear's, it reaches the corner at the corner vertex.
  In a face that runs the other way, it reaches the corner at the new vertex. Either
  has the near piece as its outgoing side and a gap of 0. It is clipped in the same way if its
  incoming side is an input edge and it has not been tested.
- **The incoming side was cut.** The walk stays on the edge it was on and does not go
  round the near piece. No corner is clipped through that piece in this call.

### 6.3 Where the walk goes after a surgery

The walk steps to the next loop in the radial cycle that the current loop `l` is
now in, which depends on the surgery. Call the edge that the walk is on `w`. It
starts as the input edge `e`.

| Surgery at `l` | Edge the walk goes on round |
|---|---|
| Equal sides, on a triangle | `w`, unchanged |
| Equal sides, on a larger face | `w`, unchanged |
| Outgoing side shorter: the incoming side is split | `w`, unchanged |
| Incoming side shorter: the outgoing side, `w`, is split | the piece of `w` next to the corner, a new edge |

In the first three cases, `w` keeps both its ends. The corner at its other
end, in a face that runs the other way, is tested in the same walk, with the guards of §6.1.

In the last case `l` is on the near piece. Every face round `w` has one loop on the
near piece and one on the far piece after the split. One of the two is the loop that was on
`w`, which keeps its loop-tested flag whichever piece it is on. The other is at the new
vertex and starts with the flag clear. The walk goes on round the near piece
and does not return to the far one:

- In a face that runs the same way as `l`'s along `w`, the loop on the near piece is the old
  one, at the corner vertex. It is tested unless it was before.
- In a face that runs the other way, the loop on the near piece is the new one, at the new
  vertex. Its incoming side is the far piece. If `w` was `e`, that piece is an input
  edge, so the corner is tested. It is straight, and stays unless the near piece
  is at most `dist / 2` long (§4).
- The corner at the far end of `w`, in a face that runs the other way, is on the far
  piece with the old loop. If it was not tested before the split, this call does not
  test it. A later call can clip it (§10).

The near piece becomes `w`, and a later surgery in the walk can split it again. The far piece
of that split is a part of a new edge, and not an input edge. A corner with it as
incoming side is not tested, even where the next near piece has no length.

After a split, the walk takes `l` as its new start and stops when it comes back to
it. With the old start it might not stop. If the walk started at a face that runs the other
way along `w`, its loop is now on the far piece, and the near piece's cycle never
reaches it. After the triangle case no cycle has changed, and restarting makes no difference.

A restarted walk passes loops that it has tested. The loop-tested flag skips them, and
this can show in the result. Two faces that run the same way along `w` both have a
corner at one vertex. The first has a gap just above `dist` and stays. The second is
clipped and `w` is cut short. The first corner's shorter side, and with it its gap, may now be small
enough. It is not tested again in this call.

The edges of the mesh are visited in storage order. The edges that the splits make
are not input edges, so the pass does not start a walk from them (§6.4).

The §6 walk's cost is O(sum of radial cycle lengths on surviving
input edges) plus O(1) for each corner test. On a
manifold mesh both terms are O(|E|) per operator invocation.

### 6.4 Storage order

The operator goes through the mesh's edges in storage order
([`../BMESH.md`](../BMESH.md) §3, *Storage order*) in §5.1 and again in §6, and each
collapse does so to find its seeds ([`COLLAPSE.md`](COLLAPSE.md) §5.1). The pass of §6 sees
the edges as the first collapse left them. The order of the caller's list has no effect.

**Slots.** §6 deletes nothing. Each surgery makes these elements, in this order:

1. The split of a side, if there is one, makes the new vertex and the near piece. The
   near piece runs from the corner vertex to the new one. The far piece keeps the slot of the
   original edge, and its direction.
2. The face split makes the diagonal, unless it adopts an edge, and the new face. The
   diagonal runs from the vertex before the corner to the one after it. An adopted edge keeps its
   own slot and direction.

The input face keeps the triangle, and what is left of the face is in the new face's slot. §7
drops the triangle, and a handle to the input face is then dead after the call, unless a
surgery in another face has cut one of the triangle's two sides. The triangle then has a fourth
corner at the cut. If that corner does not merge with the others, three are left and the
triangle stays, in the input face's slot. An equal ear on a triangle makes no face.

A new element takes the slot of its kind that was freed last, and a slot at the end when none is
free. A first collapse frees faces, edges and vertices, each kind in storage order
([`WELD_VERTS.md`](WELD_VERTS.md) §6.1). So the first edge that §6 makes takes the last edge
slot freed, and the next one the slot before. New faces and vertices do the same with the slots
of their kind. A later edge can thus be stored before an
earlier one, and either can be stored before an input edge that the pass has yet to reach.

The pass skips a new edge wherever it is stored. One that has the slot of an input
edge deleted by the first collapse is still not an input edge. If you keep the input set or the
collapse-pending flags by slot, clear both when an edge is made.

**The vertex that stays.** §7 floods over the flagged edges. Their places in storage give the
seeds, and the disk order at each vertex gives the rest of the walk. A new edge goes to the end
of the disk at both its ends. At a new vertex the far piece comes first, then the near piece, then
the diagonal ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1, §8.3). The first end of the
edge taken last stays ([`COLLAPSE.md`](COLLAPSE.md) §4.2). For a flagged edge that
touches no other, that is its first end:

| Surgery | Vertex that stays |
|---|---|
| Equal sides, on a triangle | the first stored end of the third side |
| Equal sides, on a larger face | the previous corner vertex, or the first stored end of an adopted edge |
| Incoming side shorter | the previous corner vertex |
| Outgoing side shorter | the new vertex. The next corner vertex goes, and its layers with it |

Where flagged edges touch, the slots can decide. Take these points at `z = 0` and
`dist = 0.01`, with the faces `[9, 10, 11]`, `[0, 1, 2, 3, 4]` and `[5, 6, 2, 7, 8]` made in
that order:

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| (1, 0.004) | (0, 0) | (1, 0) | (3, 4) | (1, 5) | (1, −0.004) | (2, 0) | (3, −4) | (1, −5) | (8, 0) | (8.005, 0) | (8, 0.005) |

The corners at 1 and 6 are folded, with equal sides. Their diagonals are `(0, 2)`, made first,
and `(5, 2)`. They touch at 2, so 0, 2 and 5 become one vertex:

- With only the sides of the two corners as input, the first collapse does not run. The diagonals go
  to the end, `(0, 2)` first. The flood takes `(0, 2)`, then `(5, 2)`, and 5 stays.
- With the three sides of the small triangle as input too, the first collapse frees their
  slots, which are 0, 1 and 2. `(0, 2)` takes slot 2 and `(5, 2)` slot 1. The flood starts at
  `(5, 2)` and ends on `(0, 2)`, and 0 stays.

---

## 7. Phase 3 — second collapse batch

The §7 pass invokes the `collapse` BMOP of §5.2 on the edges that §6 flagged: one
diagonal for each face that was split, and the third side of each triangle with
equal sides (§6.2.1).

The §7 batch is structurally identical to §5.3 — same BMOP, same
`uvs=true` slot. The only difference is the input set (the §6-flagged
edges, which are a different set than §5's). §6.4 says which vertex of each
component stays. A corner that the first
batch blended and that the second reaches is blended again, so an odd
byte-colour channel can go down by one even where the corners agree
([`COLLAPSE.md`](COLLAPSE.md) §6.3). The two batches could in
principle have been merged into one §5-only pass if §6's surgeries
could be made to flag edges that §5 had already flagged — but that
would require §6 to run *before* §5, which would defeat the "give §6
a clean post-collapse topology to walk" property.

After §7 the operator returns. No further passes; no convergence loop.

---

## 8. Edge cases

Cases worth calling out because they're easy to get wrong:

- **Empty `edges` input.** The §5 input-flag check never fires (every
  edge sees a `false` for the input-set test); the §6 walk's "is the
  loop's previous edge in the input set" check also never fires. The
  operator
  is a complete no-op. The mesh is unchanged even if it contains
  degeneracies.

- **`dist = 0`.** The §5 test is strict and no squared length is below 0, so no edge
  is collapsed for its length, not even one of length 0. The §6 test takes a corner
  whose computed gap is exactly 0. That is a corner with a side of at most about
  `3.16e-18`, at any angle, or one whose two computed directions are equal or differ by less
  than about `2.6e-23`, because the square of the difference underflows to 0. An exact
  fold does not always give such directions, and they do not need an exact fold (§4).
  After the surgery, the edge left at the corner vertex is as long as the shorter side. It
  has length 0 only if that side had none, and another surgery in the same
  call can still take such an edge. To collapse zero-length edges, pass a small positive `dist`.

- **A very small positive `dist`.** `dist * dist` underflows to 0 below about `2.6e-23`.
  The §5 test then takes no edge.

- **Very large `dist`.** The §5 pass collapses every input edge whose
  length is below `dist`, which on a normal mesh is *every interior
  detail edge*. The §6 pass clips every corner between two input edges whose
  fold gap is at most `dist`. At `dist = 1000` on a unit-cube mesh,
  the operator typically reduces the mesh to a single vert or to a few
  isolated verts. The operator does not guard against this — it is
  the caller's responsibility to pass a sensible `dist`.

- **A single sub-tolerance edge between two regular quads.** §5
  collapses the edge; the two quads each lose a corner and become
  triangles sharing a vert. No corner of a regular face is folded, so §6 clips
  nothing. Net delta:
  `−1 V, −1 E, 0 F`.

- **A chain of two sub-tolerance edges in a row.** §5 flags both edges.
  They are one component, and the batched `collapse` call merges its three
  verts into one.

- **A triangle whose all three edges are sub-tolerance.** §5 flags
  all three; the batched `collapse` call merges its three verts at once,
  and the face is dropped. The final mesh
  has one vert where the triangle used to be. Net delta: `−2 V, −3 E,
  −1 F`.

- **An equal ear on a triangle whose third side is not in the input set.** The
  third side is collapsed all the same (§6.2.1). The input set protects an edge from the
  tests, and not from this.

- **A folded corner with one side that is not in the input set.** It is not tested,
  whichever side that is.

- **A folded corner with a side shorter than `dist`.** §5 collapses the side if it
  is in the input set, and the corner is gone before §6. A side that gets short
  through that collapse is still there, and §6 tests it (§4).

- **A folded corner with a side flagged in §6.** It is skipped (§6.1). Only an
  earlier surgery in the same pass can have set the flag.

- **A short edge on a wire (radial cycle empty).** §5 flags the edge
  (the length test is purely geometric, no topology check). The
  `collapse` BMOP collapses it; the two endpoint verts merge.
  Wire edges are handled identically to face-bounded edges by the
  collapse operator.

- **A short edge on a non-manifold T-junction (radial cycle length 3
  or more).** §5 flags the edge; the `collapse` BMOP collapses it.
  All three (or more) faces meeting at the edge lose a corner; the
  faces that were sharing the edge now share the merged vert. The
  collapse handles this correctly by rerouting every incident loop
  onto the merge target.

- **A face that becomes self-intersecting after a collapse.** The
  `collapse` operator does not run a planarity / self-intersection
  check; the collapse proceeds unconditionally, and the resulting face
  may be non-planar or self-intersecting. The operator does not guard
  against this — it is the caller's responsibility to pick a `dist`
  that avoids degenerate topology in the post-collapse state.

- **Mixed input edges spanning two disconnected components.** Each
  component is processed independently; the per-edge §5 and §6 work is
  local to each edge's incident topology. The two batches in §5.3 and
  §7 each see edges from both components but process them
  independently. Output is the same as calling the operator separately
  per component.

---

## 9. Implementation pseudocode

A whole-of-operator outline. The phases follow §5–§7 exactly.

```rust
fn dissolve_degenerate(mesh: &mut Mesh, params: DissolveDegenerateParams) {
    let dist = params.dist;
    let dist_sq = dist * dist;

    // §5.1 — per-edge marking + per-loop flag clear
    let mut any_short_edges = false;
    for e in iter_all_edges(mesh).collect::<Vec<_>>() {
        if is_input_edge(mesh, e) && edge_length_sq(mesh, e) < dist_sq {
            set_collapse_pending(mesh, e);
            any_short_edges = true;
        }
        if !radial_is_empty(mesh, e) {
            for l in radial_walk(mesh, e) {
                clear_loop_tested(mesh, l);
            }
        }
    }

    // §5.3 — first collapse batch
    if any_short_edges {
        collapse_bmop_on_flagged(mesh, /* uvs = */ true);
    }

    // §6 — ear-clip walk + per-corner surgery
    let mut any_ears = false;
    for e in iter_all_edges(mesh).collect::<Vec<_>>() {
        if !is_input_edge(mesh, e) || radial_is_empty(mesh, e) {
            continue;
        }
        let mut l_first = first_radial(mesh, e);
        let mut l_iter = l_first;
        loop {
            if is_loop_tested(mesh, l_iter) {
                l_iter = radial_step(mesh, l_iter);
                if l_iter == l_first { break; }
                continue;
            }
            set_loop_tested(mesh, l_iter);

            let e_prev = loop_prev_edge(mesh, l_iter);
            let e_this = loop_edge(mesh, l_iter);
            if !is_input_edge(mesh, e_prev) { /* skip */ }
            else if is_collapse_pending(mesh, e_this)
                 || is_collapse_pending(mesh, e_prev) { /* skip */ }
            else {
                let (gap, len_prev, len_next) = fold_gap(mesh, l_iter); // §4
                if gap <= dist { // false for a NaN gap
                    apply_ear_surgery(mesh, l_iter, dist, len_prev, len_next);
                    any_ears = true;
                    l_first = l_iter; // §6.3: `l_iter` may be on a new edge now
                }
            }

            l_iter = radial_step(mesh, l_iter);
            if l_iter == l_first { break; }
        }
    }

    // §7 — second collapse batch
    if any_ears {
        collapse_bmop_on_flagged(mesh, /* uvs = */ true);
    }
}

// Every `face_split` below cuts between the two loops beside `l`, with an
// existing edge reused. The split (§8.3) refuses two adjacent loops, which
// happens only in a triangle, and two loops at one vertex, which happens only
// in the equal-length branch (§6.2). BMesh does not refuse the latter. The other two branches split an edge
// first, so the face has at least four corners and one loop is at a new vertex.
fn apply_ear_surgery(mesh: &mut Mesh, l: LoopRef, dist: f32,
                     len_prev: f32, len_next: f32) {
    if (len_prev - len_next).abs() <= dist {
        // §6.2.1 — equal-length ear
        if face_corner_count(mesh, face_of(l)) == 3 {
            set_collapse_pending(mesh, loop_next_edge(mesh, l));
        } else {
            if let Some((_, e_split)) = face_split(mesh, face_of(l),
                                                   loop_prev(mesh, l),
                                                   loop_next(mesh, l)) {
                set_collapse_pending(mesh, e_split);
            }
        }
    } else if len_prev < len_next {
        // §6.2.2 — incoming edge shorter
        edge_split(mesh, loop_edge(mesh, l), loop_vert(mesh, l),
                   len_prev / len_next);
        let (_, e_split) = face_split(mesh, face_of(l),
                                      loop_prev(mesh, l),
                                      loop_next(mesh, l))
            .expect("the edge_split above left at least four corners");
        set_collapse_pending(mesh, e_split);
    } else {
        // §6.2.3 — outgoing edge shorter
        edge_split(mesh, loop_prev_edge(mesh, l), loop_vert(mesh, l),
                   len_next / len_prev);
        let (_, e_split) = face_split(mesh, face_of(l),
                                      loop_prev(mesh, l),
                                      loop_next(mesh, l))
            .expect("the edge_split above left at least four corners");
        set_collapse_pending(mesh, e_split);
    }
}
```

The Euler-operator and higher-level-operator inventory the algorithm
uses (per
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8):

- **`collapse` operator** — the heart of both §5.3 and §7. It maps every
  vert of each component onto one of them and hands the map to weld-verts
  ([`WELD_VERTS.md`](WELD_VERTS.md)), which rewrites the edges and faces
  and drops the degenerate faces.
- **split-edge-make-vert (SEMV, §8.1)** — for the asymmetric ear cases
  §6.2.2 and §6.2.3 to equalise the corner's incident edge lengths
  before the face-split.
- **split-face-make-edge (SFME, §8.3)** — for the non-triangle
  equal-length case §6.2.1 and for the asymmetric cases §6.2.2/§6.2.3,
  to introduce the diagonal that the §7 batch will collapse.

No face-join (JFKE), no direct edge-collapse (the operator does not call
the edge-collapse Euler operator directly; it goes through the
`collapse` operator), and no fan-walk
(cf. [`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §3.1) appear in
dissolve-degenerate. The operator is a thin driver layer over the
`collapse` operator and the two SEMV/SFME Euler operators.

---

## 10. Convergence and the fixed-point pattern

One call runs §5, §6 and §7 once. It can leave corners that a second call clips:

- **A corner that the collapse makes.** Take a spike, with its tip at 0 and pairs of
  vertices at distances 1, 2 and 3 down its two sides, nearly touching. Only the corner at the tip is
  folded. The first call merges the pair at distance 1. The corner at the merged
  vertex is now folded, between the pair at distance 2, and the second call clips
  that. Each call merges one pair.
- **A corner that the walk leaves** on the far piece of a split edge, or that it
  tested too early (§6.3).

For a fixed point, call the operator in a loop, with every edge then live as input.
The edges that the previous call made are not in its input set.

```rust
for _ in 0..MAX_ITERATIONS {
    let before = snapshot(mesh);               // positions and faces
    mesh.dissolve_degenerate(mesh.edges(), dist);
    if snapshot(mesh) == before { break; }
}
```

Counts do not show that a call changed nothing. A surgery on an unequal ear
adds a vertex and an edge, and the collapse can take away as many. Take these points at
`z = 0` and `dist = 0.01`, with the faces `[3, 1, 0, 6, 7]` and `[2, 0, 1, 4, 5]` made in
that order:

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| (0, 0) | (2, 0) | (1, 0.003) | (0, −0.004) | (5, 3) | (1, 4) | (−3, −3) | (1, −4) |

The walk round `{0, 1}` starts in the second face. Its corner at 0 is clipped and
`{0, 1}` is cut at 1 from vertex 0, so the folded corner at 1 in the first face is on
the far piece and is left. The second call clips it. The mesh has 8 vertices, 9
edges and 2 faces before the first call, after it, and after the second.

Keep the cap. The operator does not guarantee that repeated calls settle.

A common alternative is to interleave dissolve-degenerate with the
operator that produced the degeneracy in the first place (e.g. run
dissolve-degenerate after each subdivide pass), which keeps each
invocation's work bounded and avoids the fixed-point loop entirely.

---

## 11. Complexity

For an operator invocation over an input set of `m` edges on a mesh
with `|E|` edges total:

- §5.1 (per-edge marking + per-loop flag clear): O(|E| + sum of radial
  lengths) = O(|E|) on a manifold mesh.
- §5.3 (collapse BMOP on §5-flagged edges, in the worst case `m`):
  O(m + sum of face corners around the collapsed edges) per the
  `collapse` BMOP's own cost analysis.
- §6 (ear-clip walk): O(|E| + sum of radial lengths) for the walk
  itself; per-clip, the surgery is O(per-face perimeter) for the
  face-split and O(1) for the edge-split. Total: O(|E| + clips × n).
- §7 (collapse BMOP on §6-flagged edges, in the worst case one per
  clipped corner): same as §5.3.

Total: O(|E| + m + clips × n) per invocation. The fixed-point loop in
§10 adds a factor of the iteration count, which is bounded by the
caller's MAX_ITERATIONS rather than by the operator.

No persistent allocations. The collapse-pending flag and the
loop-tested flag are transient tool-flag layers; the `collapse` BMOP's
own working memory is O(m) and is freed at finish.

The dominant constant factor on practical inputs is the customdata
blend the `collapse` BMOP runs on each merged vert / loop, which is
proportional to the number of CD layers and is dwarfed by the
topology surgery cost on bare-bones meshes.

---

## 12. Equivalence and testing

Two dissolve-degenerate implementations are considered compatible if,
for every (`edges`, `dist`) and every input mesh, the post-cleanup
meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** and each collapse keeps
the same vert. What a comparison has to take into account:

- **Collapse target choice.** Each connected run of flagged edges merges
  into one vert, and both implementations must keep the same one. It is the
  first stored end of the last edge that the flood takes, in the order of
  [`COLLAPSE.md`](COLLAPSE.md) §5.1. The canonical comparison does not see
  which vert was kept when only positions are compared, because the survivor
  moves to the centroid. The choice does show in the vert's own layers, and
  it can decide whether a face stays ([`COLLAPSE.md`](COLLAPSE.md) §4.2).
- **Iteration order of the §5 marking pass.** The pass only sets flags, so
  its order has no effect: every short input edge is flagged before the
  batched `collapse` call, which does not depend on the order in which the
  flags were set. The `collapse` itself does depend on the order in which the
  mesh stores its edges, and on the disk order at each vert.
- **Iteration order of the §6 ear-clip walk.** The walk visits radial
  cycles in edge order, then loops within a radial cycle in cycle
  order. The walk's outcome depends on whether the per-corner surgery
  fires *first* on a loop or on the next loop reached by the radial step.
  §6.3 has cases where the order decides whether a corner is clipped in this
  call, and §6.1 has one where it decides which of two corners is.
- **Slots.** The order in which §6 makes elements, and the free slots that they take, can
  decide which vertex stays (§6.4). Compare meshes that have free slots, and ones where the
  first collapse frees some.
- **Rounding in the fold gap.** At `dist = 0` the rounding of the normalisation
  decides which folds are clipped, so follow §4 exactly. At an ordinary `dist`, keep
  test corners away from a gap of exactly `dist`.

Strong A/B cases to cover (built on the fixtures in
`bmesh-compat-tests/src/fixtures.rs` plus new fixtures the
dissolve-degenerate test file introduces):

- **No-op on a clean mesh, `dist = 0`.** Pass every edge of a clean
  fixture (e.g. `grid_3x3`) with `dist = 0`. No short edges, no
  folded corners; the §5 and §6 marks fire on nothing; the §5 and §7
  batches are not invoked. Mesh unchanged. Pins the no-op fast path.
- **No-op on a clean mesh, small positive `dist`.** Same input but
  `dist = 0.01`. Still no edges below tolerance; mesh unchanged. Pins
  that a non-zero `dist` does not introduce false positives on a
  clean fixture.
- **Two-quad strip with one short shared edge.** A two-quad fixture
  where the shared edge has been engineered to length 0.001, with
  `dist = 0.01`. §5 collapses the shared edge; the two quads become two
  triangles sharing a vert, whichever end survives. Pins the headline single-short-edge case.
- **Single triangle with all three edges short.** A triangle whose
  edges are all below `dist`. §5 merges its three verts at once; the
  triangle becomes a single vert. Pins the full-face collapse path.
- **Single triangle with collinear verts, edges above `dist`.** Put the
  vertices `a`, `b` and `c` on a line in that order, with every edge as input.
  The corner at `b` is straight and stays. The corners at `a` and `c` are folded.
  The pass reaches one of them first, say `c`, with sides `{b, c}` and `{a, c}`. It
  is an unequal ear: `{a, c}` is cut at the distance of `b` from `c`, and the
  diagonal joins the cut to `b`. What is left of the face is the triangle of `a`,
  `b` and the cut. Its corner at `a` now has two equal sides, and its surgery flags
  the same diagonal again. §7 merges the cut and `b`. Both triangles go, and the
  edges `{a, b}` and `{b, c}` are left with no face. All three vertices stay in
  place. With `a`, `b` and `c` at 0, 1 and 2 BMesh leaves 3
  vertices, 2 edges and no face.
- **A folded corner of each shape.** Use folds that are slightly open, and a
  different value on each face corner, so that the merged corner's value shows which corners
  met. Cover equal sides on a triangle and on a larger face, and a shorter
  incoming and a shorter outgoing side. Add a straight corner that must stay.
- **The walk.** Cover the cases of §6.3, in both orders of the faces round the edge.
- **The limits of the corner test.** At `dist = 0`, cover a side of no length on each
  side of the corner and on both, a right angle with a side just below and just above the
  normalisation limit, and exact folds on which the reciprocal and a division
  disagree. Cover two sides that overflow.
- **Chain of three short edges in a row, iterative cleanup.** A
  fixture where three consecutive collinear edges are all below `dist`
  and lie on the boundary of an open strip. §5 collapses all three
  in one batch; the chain reduces to a single vert. Pins the chain
  handling within the `collapse` BMOP.
- **Two parallel near-zero-length edges sharing a vert.** A wire
  fixture where two short edges meet at a common vert. §5 collapses
  both; the three verts (one shared, two far endpoints) merge into
  one. Pins the multi-edge-per-vert case.
- **Empty input set, mesh with degeneracies.** A fixture with a
  short edge; pass an empty `edges` set. §5 does not fire (the input
  check rejects every edge); the short edge survives. Pins the
  "input set is a filter" property — the operator never cleans
  geometry the caller did not opt into.

---

## 13. Sequencing in the dissolve family

The dissolve family is now complete. In rough order of caller
intent:

- **[dissolve-verts](DISSOLVE_VERTS.md)** — input is a vert set;
  join faces in pairs across each spoke of the input vert that has two
  faces at its turn ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.3), then
  remove the vert. Introduces the garbage-collect machinery.
- **[dissolve-edges](DISSOLVE_EDGES.md)** — input is an edge set;
  merge the face on each side of every input edge. Reuses the GC
  machinery; adds `use_verts` + `angle_threshold` post-pass.
- **[dissolve-faces](DISSOLVE_FACES.md)** — input is a face set;
  merge each topologically-connected island into one face. Uses the
  many-input face-join primitive in place of pairs, which is *not* a
  chain of JFKE calls but a boundary construction plus an edge/vertex-kill
  cascade ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.2, §9.1).
- **[dissolve-limit](DISSOLVE_LIMIT.md)** — input is a vert + edge
  candidate set; greedily merge co-planar / collinear elements within
  an angle tolerance. First geometry-aware sibling; introduces the
  heap-driven priority sweep, the `delimit` bitmask, and the π/2
  clamp.
- **dissolve-degenerate** (this document) — input is an edge
  candidate set; collapse short edges and clip corners folded back on
  themselves, within a *distance* tolerance. It is the only sibling that composes the
  `collapse` BMOP.

The five together cover the full BMesh dissolve surface. Callers
typically chain them: `dissolve-degenerate` as a pre-pass to ensure
numeric cleanliness, then `dissolve-limit` for visual simplification,
then targeted `dissolve-verts` / `dissolve-edges` / `dissolve-faces`
for specific topology edits.
