# Bridge Loops

This document describes the **bridge-loops** operator: the "stitch two edge
loops together with a strip of quads" tool. Given a set of selected edges
that group into two or more **edge loops** (open chains or closed rings of
edges), bridge-loops builds a band of new faces spanning each consecutive
pair of loops, sewing them into one connected surface. It is the operator
behind the editor's *Edge → Bridge Edge Loops* and the loft-style "connect
two profiles" workflow.

The operator decomposes into three layers, and this guide follows that
shape:

1. **Loop discovery and grouping** (§3) — the selected edges are flooded
   into edge loops; the operator validates the count and parameter
   combination, then decides *which* loops pair with which (§4).
2. **Pairwise alignment** (§5) — for each consecutive loop pair, the two
   loops are matched up: directions reconciled, winding chosen so the new
   band's faces agree with the surrounding mesh, the shorter loop padded to
   the longer's length, closed loops rotated to their lowest-distance
   offset, and an optional `twist_offset` applied.
3. **Band construction** (§6) — the aligned vertex sequences are walked in
   lockstep, emitting one quad (or a triangle where a vertex repeats) per
   step. When the two loops have *different* vertex counts, the band is
   built coarse and then refined by a triangulate + beautify pass (§7). An
   alternative `use_merge` mode (§8) welds the two loops together vertex-for-
   vertex instead of building a band.

The per-step face creation stands on plain element-create plus per-loop
customdata copy — bridge-loops adds **no new Euler operator** of its own;
its novelty is entirely in the alignment heuristics (§5) and the loop
grouping (§4). The mismatched-length refinement (§7) and the merge mode
(§8) delegate to the **triangulate** + **beautify-fill** and **weld-verts**
operators respectively.

---

## 1. Parameters and output slots

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The selected edges. They are flooded into edge loops (§3); the operator needs at least two loops to do anything. |
| `use_pairs` | bool | `false` | Grouping mode. When clear, the loops form one chain and each consecutive pair is bridged (and optionally the last-to-first pair if `use_cyclic`). When set, the loops are bridged **two at a time** as disjoint pairs — loop 0 with loop 1, loop 2 with loop 3, and so on — and the count must be even (§4.1). |
| `use_cyclic` | bool | `false` | When set (and `use_pairs` is clear, and there are more than two loops), the chain is closed: after bridging loop `n−1` to loop `n`, the operator also bridges the last loop back to the first, so a stack of loops becomes a closed tube. Forced off whenever `use_merge` is set (§8). |
| `use_merge` | bool | `false` | When set, the operator does **not** build a band of faces — it **welds** the two loops together vertex-for-vertex (§8), collapsing the pair into a single loop. Requires every loop to have the same number of vertices (§3.1). |
| `merge_factor` | float | `0.5` | Only consulted when `use_merge` is set. The interpolation fraction along each weld pair: `0.0` snaps the merged vertex onto loop A's position, `1.0` onto loop B's, `0.5` to the midpoint (§8). Customdata is blended by the same fraction. |
| `twist_offset` | int | `0` | Only consulted for **closed** loop pairs, and only when non-zero. After the lowest-distance rotation (§5.4) aligns the two rings into `A_i → B_i`, a non-zero `twist_offset = t` re-shifts the rung correspondence to `A_i → B_{(i − t − 1) mod n}` (floored modulo, `n` = loop length), spiralling the band; `t = 0` leaves §5.4 untouched. The sign and the one-time `−1` reference correction are load-bearing — see §5.6. Lets the caller correct or introduce a deliberate twist. |

| Output | Type | Contents |
|---|---|---|
| `faces.out` | face set | Every face of every band: the faces §6 created or reused, or on an unequal pair all the triangles that §7 leaves in their place. Empty when `use_merge` is set (no faces are created; the loops are welded). |
| `edges.out` | edge set | Every edge of a band face that does not lie along either loop: the **rungs**, plus the diagonals of an unequal pair's triangles (§6.3, §7.4). Empty when `use_merge` is set. |

There is no geometry solve beyond the alignment heuristics; the band faces
are planar-agnostic (they simply connect existing vertex positions). New
band faces copy per-face and per-loop customdata from existing faces (§6.2). The merge mode interpolates vertex positions and vertex
customdata by `merge_factor` (§8).

---

## 2. The structural picture

Take two open four-vertex edge loops, one above the other, each a chain of
three edges:

[![Four rungs join a0 to b0, a1 to b1, a2 to b2 and a3 to b3 across two open chains.](../assets/illustrations/bridge-loops-open-band-light.webp)](../assets/illustrations/bridge-loops-open-band-light.webp)

*The four heavy vertical edges are the new rungs. Each of the two
middle rungs separates adjacent quads in the band of three.*

<details markdown>
<summary>Text diagram</summary>

```
   loop A:   a0 --- a1 --- a2 --- a3
   loop B:   b0 --- b1 --- b2 --- b3

   bridge ->

   a0 --- a1 --- a2 --- a3
   |      |      |      |
   b0 --- b1 --- b2 --- b3

   three new quads: (b0,b1,a1,a0), (b1,b2,a2,a1), (b2,b3,a3,a2),
   four new rung edges: {a0,b0}, {a1,b1}, {a2,b2}, {a3,b3}
   (the four verticals; the loop edges already existed).
```

</details>

Each step of the band walk takes one edge of loop A (`a_i → a_{i+1}`) and
the matching edge of loop B (`b_i → b_{i+1}`) and closes the quad between
them. For an open loop of `k` edges this yields `k` quads; for a closed loop
of `k` edges it yields `k` quads (the walk wraps around).

```
   two closed triangles (rings of 3 edges), one smaller and inside:

       a0                       a0
      /  \                     /||\
     a2--a1     bridge ->     a2-+-a1     a band of 3 quads (3 rungs)
                              |\ | /|     connecting the outer ring
       b0                     | b0  |     a0,a1,a2 to the inner ring
      /  \                    |/   \|     b0,b1,b2
     b2--b1                   b2---b1
```

The element-count delta of bridging one open pair of `k`-edge loops is
`+0 V, +(k+1) E, +k F`: an open loop has `k+1` vertices, so the band has
`k+1` rungs (all the new edges) and `k` quads. For a closed pair it is
`+0 V, +k E, +k F` (`k` rungs, `k` quads). No vertices are created in the band path; the
band reuses the existing loop vertices. (The `use_merge` path *removes*
vertices — see §8.)

---

## 3. Loop discovery

The operator first tags every input edge, then walks the tagged edges into
**edge loops**. A loop is either **open** (a chain with two distinct endpoints)
or **closed** (a ring). Each discovered loop records its ordered vertex sequence
(§3.2) and a cached **centre** (§3.3), used by the alignment (§5) and ordering
(§4.3) heuristics.

When no vertex has more than two input edges, the loops are the connected chains
and rings of the selection, and every input edge lies in exactly one of them.

A vertex with three or more input edges is a **branch vertex**. A walk that
finds more than one way on at a vertex discards the whole loop it was building.
The edges it crossed on the way are used up. The other edges at the branch
vertex stay available, and a later walk can still build a loop from them. What
survives depends on the edge storage order and on the stored vertex order of
each seed. §3.2 gives the rule and §3.4 works through examples.

After discovery the operator validates (§3.1) and groups (§4).

### 3.1 Validation

Three checks gate the operator, each an immediate cancel (a no-op leaving
the mesh unchanged) rather than a partial result. They see only the loops that
discovery kept. A discarded loop is not an error, is not counted, and its length
is not compared:

- **Fewer than two loops.** Bridging needs two loops to span. One loop (or
  none) cancels.
- **`use_pairs` with an odd loop count.** Pair mode bridges loops two at a
  time, so an odd count leaves one loop unpaired — the operator cancels
  rather than silently dropping it.
- **`use_merge` with unequal loop lengths.** The merge mode welds loops
  vertex-for-vertex (§8), so every loop must have the same number of vertices.
  Edges are not compared: a ring of four vertices and an open chain of four
  vertices pass, though they have four and three edges. A mismatch cancels. The
  face-building path tolerates unequal lengths and pads (§5.5).

### 3.2 Seed edge and vertex order

Discovery visits the tagged edges in the mesh's edge storage order
([`../BMESH.md`](../BMESH.md) §3, *Storage order*). The order of the `edges`
slot plays no part; the slot only says which edges are tagged. An edge that is
still tagged when its turn comes becomes the **seed** of a new loop. The loops
that are kept enter the loop list in the storage order of their seeds.

Name the seed's endpoints `s0` and `s1` in the edge's stored order, `verts[0]`
then `verts[1]` ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§4.2). Edge creation stores them in the order the caller passed them. The
vertex list is built by two walks along tagged edges:

1. Start at `s1` and walk away from `s0`, inserting each vertex at the
   front of the list.
2. Start at `s0` and walk away from `s1`, appending each vertex at the
   back.

Two pieces of state last for the whole discovery: the edge tags, and a
**listed** mark on every vertex that any walk has put in a list. A walk whose
start vertex is already listed adds nothing, and the other walk runs as usual.
Only the start vertex is tested this way: a walk that arrives at a vertex listed
by an earlier loop still adds it to its own list.

At each vertex, the start included, the walk adds the vertex to the list, marks
it listed, and counts the tagged edges there. The count leaves out any edge that
leads back to the vertex the walk came from; at `s1` that is `s0`, and at `s0`
it is `s1`. The edges counted are the **ways on**.

| Ways on | What the walk does |
|---|---|
| none | It ends. The vertex is an end of an open loop. |
| one | It untags that edge and crosses it. If the far end is the vertex this walk started from, the loop is closed and the walk ends. Otherwise the walk goes on from the far end. |
| two or more | The loop is discarded, and all of these edges stay tagged. If this was walk 1, walk 2 does not run. |

A loop that ends with fewer than two vertices in its list is discarded too. The
list is empty when both of the seed's endpoints were already listed.

Discarding a loop undoes nothing: the edges its walks crossed stay untagged and
its vertices stay listed. The seed is untagged only when a walk crosses it to
close a ring. In every other case it stays tagged, whether the loop is kept or
not. It cannot seed again, but later walks count it and can cross it.

The rest of this section describes a selection with no branch vertex. `s1` is
then never listed when walk 1 starts, and each loop's seed is its earliest edge
in storage order.

The finished list crosses the seed edge from `s1` to `s0`. For an open chain,
the head is the endpoint reached from `s1`'s side and the tail is the endpoint
reached from `s0`'s side. Since `s1` always comes before `s0`, the head is
never `s0`: when `s0` is a free end of the chain, it is the tail.

For a closed ring, walk 1 goes all the way round and reaches `s0` last. The
next step crosses the seed back to `s1`, which closes the ring, and walk 2 adds
nothing because `s0` is listed. The list starts at `s0`, continues to `s0`'s
other neighbour (the one that is not `s1`), and ends at `s1`. The wrap step from
tail to head is the seed edge, crossed `s1 → s0`.

```
   open chain, edges created (0,1), (1,2), (2,3); seed (0,1): s0 = 0, s1 = 1

   walk 1, from 1 away from 0:   [1]  ->  [2, 1]  ->  [3, 2, 1]
   walk 2, from 0 away from 1:   [3, 2, 1, 0]          head 3, tail 0

   ring, edges created (0,1), (1,2), (2,3), (3,0); seed (0,1)

   walk 1, from 1 away from 0:   [1] -> [2, 1] -> [3, 2, 1] -> [0, 3, 2, 1]
   next step returns to 1: closed. List [0, 3, 2, 1]: the ring runs
   against the order its edges were created in.
```

On a band with no existing faces this order fixes the winding of every band
face (§5.7).

### 3.3 Loop centre

A loop's centre is a length-weighted average of its vertex positions. Treat
the vertex list as cyclic, for an open loop as well: after the tail comes the
head, through a closing segment that is not an edge of the mesh. Each vertex
`p_i` gets the weight `w_i` = (distance to the previous vertex) + (distance to
the next vertex), both taken cyclically. The centre is `Σ w_i p_i / Σ w_i`,
and the origin when every weight is zero.

On an open chain the closing segment adds the end-to-end distance to the
weights of the head and the tail.

Both sums are `f32` sums that start with the tail, then take the head, the second
vertex and so on to the one before the tail. The weighted sum is then multiplied
by the reciprocal `1 / Σ w_i`, computed once. The centre is therefore independent
of the walk direction and of a ring's first vertex only up to rounding.

The operator computes every centre once, right after discovery, on the list as
discovery left it (§3.2). It does not recompute a centre when a later step flips or
rotates the list, and it reuses the centre for the loop ordering (§4.3) and for
every pair the loop takes part in (§5).

The last bits of a centre can decide the band's winding. Two rings side by side in
one plane have normals perpendicular to the line between their centres, so the sign
of the products in §5.2 and §5.3 is the sign of a rounding error unless the
coordinates make it exactly zero. Two open chains on one line depend on it in the
same way.

### 3.4 Selections with a branch vertex

Take a ring `b, p, q, r` with a tail from `b`. The tail is one edge `b–t`, or two
edges `b–t` and `t–u`. Vertex `b` has three input edges. The table lists the
edges in storage order, each written `(verts[0], verts[1])`:

```
   q --- p
   |     |
   r --- b --- t --- u
```

| Edges in storage order | Loops kept |
|---|---|
| `(b,p) (p,q) (q,r) (r,b) (b,t)` | none |
| `(b,t) (b,p) (p,q) (q,r) (r,b)` | none |
| `(p,q) (q,r) (r,b) (b,p) (b,t)` | open `[q, p]` |
| `(b,p) (p,q) (q,r) (r,b) (b,t) (t,u)` | open `[u, t]` |
| `(b,t) (t,u) (b,p) (p,q) (q,r) (r,b)` | none |
| `(t,u) (b,t) (b,p) (p,q) (q,r) (r,b)` | closed `[b, r, q, p]` |

The stored vertex order matters as well. With `(q,p)` in place of `(p,q)`, the
third row keeps open `[t, b, r, q, p]`.

The third row as listed, step by step:

1. Seed `(p,q)`. Walk 1 crosses `q–r` and `r–b`. At `b` it finds two ways on,
   `b–p` and `b–t`, so the loop is discarded. `q`, `r` and `b` are listed. `p`
   is not, because walk 2 did not run. The seed stays tagged.
2. Seed `(b,p)`. Walk 1 starts at `p` and finds one way on, the first seed. It
   crosses to `q` and ends there. Walk 2 adds nothing, because `b` is listed.
   The kept list `[q, p]` does not contain this loop's own seed edge `b–p`.
3. Seed `(b,t)`. `b` is listed and `t` has no way on, so the list is `[t]` and
   the loop is discarded.

In the last row the tail's far edge `(t,u)` goes first. It crosses `t–b` before
its loop is discarded at `b`. That leaves `b` with only its two ring edges, and
the ring is found whole.

A figure 8, two rings through one vertex, follows the same rule. With rings
`c, p, q` and `c, r, s`, the storage order `(c,p) (p,q) (q,c) (c,r) (r,s) (s,c)`
keeps nothing. The order `(p,q) (r,s) (c,p) (q,c) (c,r) (s,c)` keeps the open
loops `[q, p]` and `[s, r]`.

When walk 1 is skipped because `s1` is listed, an open loop's list starts at
`s0`, so `s0` can be the head. A ring's list is the same whichever walk builds
it.

Two kept loops can share a vertex. The edges
`(y,x) (x,b) (b,t) (t,u) (w,z) (b,w)`, in that storage order, keep the open loops
`[u, t]` and `[z, w, b, t]`:

[![The paths from u and from z both end at t. Only the path from z crosses the seed edge b–t.](../assets/illustrations/bridge-loops-shared-end-light.webp)](../assets/illustrations/bridge-loops-shared-end-light.webp)

*Before step 3, the heavy line shows the list `[u, t]` kept at
step 2. After step 3, the heavy line shows the additional list
`[z, w, b, t]`. Both lists end at `t`.*

<details markdown>
<summary>Text diagram</summary>

```
   y --- x --- b --- t --- u
               |
               w --- z
```

</details>

1. Seed `(y,x)` crosses `x–b` and is discarded at `b`.
2. Seed `(b,t)` skips `b`, which is listed, and walks from `t`. It keeps
   `[u, t]`, and the seed `b–t` stays tagged.
3. Seed `(w,z)` walks `z`, then `w`, `b`. At `b` the only way on is that old
   seed, so the walk crosses it to `t`, where no tagged edge is left.

Two kept loops share at most one vertex, and no vertex is shared by three. Once
a loop is kept, the only edges still tagged at any of its vertices are its seed
and any edges parallel to the seed: every other edge there was crossed, or the
walk would have found a second way on. A ring has crossed its seed too, so no
later walk reaches it. In an open loop, a later walk can arrive only by crossing
the seed, from an endpoint whose own walk was skipped because it was already
listed. If the seed has a parallel edge, that walk finds two ways on and is
discarded. Otherwise it arrives at the other endpoint, which is an end of the
kept loop. No tagged edge is left there, so the later loop ends there as well,
and no third loop can reach it. §6, §7.5 and §8.2 say what the band and the weld
do with the shared vertex.

---

## 4. Grouping — which loop pairs with which

With two valid loops the grouping is trivial: bridge loop 0 to loop 1. With
**more than two** loops the operator must decide the pairing, and the rule
depends on `use_pairs`.

### 4.1 Pair mode (`use_pairs = true`)

The loops are bridged in disjoint consecutive pairs: `(0,1)`, `(2,3)`,
`(4,5)`, … Each pair is independent — pair mode is "bridge several separate
two-loop spans in one call". The loop count must be even (§3.1). Before
pairing, the loops are sorted (§4.3) so that the geometrically closest loops
end up adjacent in the list, which is what makes "pair up the loops" do the
intuitive thing when the caller selects several rings at once.

### 4.2 Chain mode (`use_pairs = false`)

The loops form a single chain: bridge `(0,1)`, then `(1,2)`, then `(2,3)`,
… so a stack of `n` loops produces `n−1` bridged bands (a swept tube). If
`use_cyclic` is set and there are more than two loops, one extra band closes
the chain: `(n−1, 0)`, turning the open stack into a closed loop of bands.

In both modes, when there are more than two loops the operator first
**orders** them so consecutive loops in the list are spatially consecutive
(§4.3). A set of rings is then bridged in the order they are physically
stacked, whatever order their edges arrived in.

### 4.3 The order of the loop list

With exactly two loops there is no ordering pass. The list stays in discovery
order (§3.2): loop 0 is the loop whose seed edge comes first in edge storage
order.

With more than two loops the operator rebuilds the list greedily:

1. Take the mean of all loop centres (§3.3): their sum in list order, multiplied by
   the reciprocal of their number. The first loop is the one whose
   centre has the largest squared distance from that mean. On a tie, the
   earlier loop in discovery order wins.
2. Repeatedly append the remaining loop with the lowest score against the
   loop appended last. On a tie, the earlier remaining loop wins.
   - Chain mode: the score is the squared distance between the two centres.
   - Pair mode: the score is `d · ((1 − |u · n_last|) + (1 − |u · n_cand|))`,
     where `d` is the distance between the two centres, `u` the unit vector
     between them, and `n_last`, `n_cand` the two loops' normals. Each normal
     follows §5.2's closed-path rule, normalization and fallback included,
     over the loop's discovery order, for open loops too. A loop whose normal points
     along the line between the centres scores lower.

The operator bridges `(list[i], list[i+1])` and offers `list[i]` as loop A
(§5).

A loop's state carries over from one pair to the next. Every flip in §5.1–§5.3
reverses the loop's stored vertex list, and §5.4 and §5.6 rotate loop B's
stored list in place. A padded B (§5.5) is a copy, so its rotations are lost;
its flips happened before the copy and stay. In chain mode loop `i+1` takes part
in both pair `(i, i+1)` and pair `(i+1, i+2)` (which of A or B it plays in each
depends on the §5 swap), so the second pair starts from the direction the first
pair left. Under `use_cyclic` the closing pair
`(n−1, 0)` likewise sees loop 0 as pair `(0, 1)` left it. Bands built by
earlier pairs are faces of the mesh, so the §5.3 vote can run on later pairs
even when the input mesh had no faces.

---

## 5. Pairwise alignment

Given one loop pair `(A, B)`, the band can only be built once the two loops'
vertex sequences are matched up so that step `i` of A corresponds to step
`i` of B. This is the heart of the operator. The alignment runs as a fixed
sequence of adjustments, each handling one degree of freedom.

The pair arrives as `(list[i], list[i+1])` (§4.3). Let A be the longer
loop: the operator swaps the pair only when the first loop has strictly fewer
vertices than the second, so with equal lengths A is `list[i]`. With
`len(A) ≥ len(B)`, the padding step (§5.5) always pads B.

Throughout, write `between_loops_dir` for the vector from B's centre to A's
centre (§3.3), unnormalized: `between_loops_dir = centre(A) − centre(B)`. It
is computed once per pair, after the swap.

The pair takes the **closed path** only when both loops are closed. If either
loop is open, the pair takes the **open path**: §5.1 runs, both loops get the
axis-aligned normal of §5.2 (a closed loop in a mixed pair too), and the band
walk of §6 stops at the end of the lists instead of wrapping.

A **flip** reverses a loop's stored vertex list and negates its stored normal.
The normal is not recomputed after a flip.

### 5.1 Direction reconciliation (open path)

Open chains have a head and a tail, and the two loops may run in opposite
directions, with A's head over B's tail. Walking them in lockstep then twists
the band into an hourglass. To detect this, the operator forms each loop's
**end-to-end direction**, `d = head − tail`. It removes the component along
`between_loops_dir` from each by taking `(d × between_loops_dir) ×
between_loops_dir`. That vector is the perpendicular part of `d`, negated and
scaled by `|between_loops_dir|²`; both loops get the same negation and scale,
so in exact arithmetic the sign of their dot product is unchanged. If the dot
product of the two projected vectors is negative, B is flipped.

The test runs in `f32` with `between_loops_dir` unnormalized, and its products
can overflow once `|d_A| · |d_B| · |between_loops_dir|⁴` passes about `3.4e38`,
which is near `2.6e6` when the three lengths are equal. If the products for two
axes overflow with opposite signs, the dot product is NaN, the comparison is
false, and B is not flipped. With `d_A = (s, s, 0)`, `d_B = (−s, s/2, 0)` and the
loops `s` apart along z, B is flipped at `s = 1e6` and not at `s = 1e7`.

If either projected vector is exactly the zero vector (all three components
zero, no tolerance), the operator compares the unprojected `d` vectors
instead. This happens when a loop runs exactly along `between_loops_dir`, as
with two collinear segments placed end to end.

### 5.2 Loop normals and the facing test

Each loop gets a normal. The rule depends on the path:

- **Closed path.** Each loop's normal is the Newell sum
  ([`../BMESH.md`](../BMESH.md) §11.1.3) of its vertex list in its current
  order. The sum starts with the (tail, head) pair, then takes (head, second),
  (second, third) and so on to the tail. It follows the walk direction by the
  right-hand rule: reversing the list negates it, up to rounding.
- **Open path.** Let `axis` be `between_loops_dir` normalized as in
  [`../BMESH.md`](../BMESH.md) §11.1.4. It is the zero vector when the two
  centres coincide, and also when both centres are finite but more than about
  `1.84e19` apart, where the squared distance overflows. Sum one term per
  consecutive vertex pair of the cyclic list, in the closed path's order:

  ```rust
  // For each consecutive pair (p_prev, p_curr), beginning with (tail, head):
  let d = p_curr - p_prev;
  acc += d.cross(axis.cross(d));   // equals axis * |d|^2 - d * dot(d, axis)
  ```

  Each term is the axis with its component along that segment removed, scaled
  by `|d|²`. The term is unchanged when `d` is negated, so the sum depends on
  the loop's walk direction only through rounding, and its dot product with `axis`
  is not negative beyond rounding.

The order of the pairs decides the normal of a ring whose area cancels. Take the
hourglass ring

```
0 (3.4, -1.1, 0.3)   1 (6.4, -1.1, 2.3)   2 (3.4, 0.9, 0.3)   3 (6.4, 0.9, 2.3)
```

with wire edges stored in the order (0,1), (1,2), (2,3), (3,0), and above it the
square `(3.4, -1.1, 4.3)`, `(7.4, -1.1, 4.3)`, `(7.4, 2.9, 4.3)`, `(3.4, 2.9, 4.3)`.
The seed edge is (0,1), so the hourglass's list is `[0, 3, 2, 1]` (§3.2). It encloses
no area. Starting with (tail, head), the pair (1, 0), its sum in `f32` is
`(0, 0, -2.4e-7)`, which is far longer than the limit below, and the normal is
`(0, 0, -1)`. Ending with that pair, the sum is exactly zero and the normal is the
fallback `(0, 0, 1)`: the rungs then join other vertices.

Either sum is normalized as in [`../BMESH.md`](../BMESH.md) §11.1.4, in `f32`.
If the length that step returns is below `1e-10`, the normal's `z` component is
then set to `1`. The test reads the returned length, not the normalized vector,
and the two disagree when the squared length overflows:

| Squared length of the sum | Returned length | Normal |
|---|---|---|
| at most `1e-35` | `0` | `(0, 0, 1)` |
| above `1e-35`, length below `1e-10` | the length | `(n_x, n_y, 1)`, not unit length |
| finite, length at least `1e-10` | the length | the unit vector |
| overflows to infinity | infinity | `(0, 0, 0)`; `z` is not set |

The last row applies when the sum is longer than about `1.84e19`. A planar
ring's sum is twice its area, so a square ring overflows once its side passes
about `3.04e9`. A 2-vertex chain across `axis` has a sum of length `2 L²` and
overflows at the same length `L`. In far larger loops the sum itself overflows.
A sum with a NaN component returns length `0` and gives `(0, 0, 1)`. One with an
infinite component and no NaN returns infinity and gives NaN in that component,
and every comparison below is false for a NaN.

This `z = 1` fallback is the one exception to the sign rule above. An open loop
whose every segment, including tail to head, lies along `axis` has a zero sum
and gets `(0, 0, 1)`. Two 2-vertex chains lying along the z axis, one above the
other, both fall back this way; with `between_loops_dir = (0, 0, −2)` both dot
products are `−2`.

The operator then records `dot_a = normal(A) · between_loops_dir` and
`dot_b = normal(B) · between_loops_dir`, with `between_loops_dir`
unnormalized. These two values are computed once, before any flip in this
section, and §5.3 reuses them. With `eps = 1e-5`:

- **No-depth case.** If `|between_loops_dir|² < eps`, or both `|dot_a| < eps`
  and `|dot_b| < eps`, there is no usable axis between the loops. Two coplanar
  concentric rings fall in this case. The operator only makes the normals
  agree: if `normal(A) · normal(B) < 0`, B is flipped. Two loops whose normals
  both overflowed to `(0, 0, 0)` also land here, even when they are far apart.
  If either normal is `(0, 0, 0)` the product is zero and B is not flipped.
- **General case.** Otherwise, if exactly one of `dot_a` and `dot_b` is
  negative, B is flipped.

On the open path, unless a loop takes the fallback, both normals have a
non-negative dot product with `between_loops_dir`, so the general case never
flips B there.

### 5.3 Outward test and face-winding vote (build mode only)

When `use_merge` is clear, two steps follow §5.2. The merge path (§8) creates
no faces and skips both.

**Step 1, outward test.** This runs for every build-mode pair, whether or not
the mesh has faces. If `(normal(A) + normal(B)) · between_loops_dir < 0`, both
loops are flipped. The normals are the ones §5.2 left, so a B flipped there
contributes its negated normal. When `between_loops_dir` is the zero vector
the product is zero and nothing flips.

**Step 2, boundary-edge vote.** This runs only when the mesh holds at least
one face anywhere; the test is the mesh's face count, not faces on the loops.
Each loop gets a signed tally. Walk each consecutive vertex pair `(v, v_next)`
of the loop's list: a closed loop includes the tail-to-head pair, an open loop
stops at the tail. Skip the pair unless the edge `{v, v_next}` exists and is a
boundary edge (exactly one face). Otherwise that face's corner on the edge
runs either `v → v_next` (along the loop) or `v_next → v` (against it):

| Loop | Face runs along the loop | Face runs against the loop |
|---|---|---|
| A | +1 | −1 |
| B | −1 | +1 |

Given how a band face crosses the two loops' edges (§6.1), a positive count
means the existing face and the band would cross the shared edge in opposite
directions, which is what a consistently wound surface needs.

If both tallies are zero, nothing flips. Otherwise the operator decides two
flip marks, both starting clear:

1. If `|dot_a| < eps` and A's tally is negative, set A's mark and negate A's
   tally. Do the same for B with `|dot_b|` and B's tally. These are loops
   whose normal gave §5.2 nothing to work with, so the faces they border
   decide their direction alone.
2. If the sum of the two tallies is negative, toggle both marks.
3. Flip each loop whose mark is set.

Bridging the open ends of two existing tubes this way gives a band wound
consistently with the tube walls.

### 5.4 Lowest-distance rotation (closed path)

On the closed path there is no head/tail to anchor the correspondence — a
ring can start its walk at any vertex. A bad choice spirals the band or
crosses the rungs. The operator picks the rotation of loop B that minimises
the total rung length: it tries each starting offset of B against A's fixed
start, sums the vertex-to-vertex distances `Σ |A_i − B_i|` (with an early
cutoff once a candidate exceeds the best so far), and rotates B to begin at
the offset with the smallest total. This lines the two rings up so each rung
takes the shortest hop, which is the visually correct "straight across"
bridge.

Offsets are tried starting from B's current head and moving forward through
its list. A candidate replaces the best only when its total is strictly
smaller, so on a tie the earliest offset wins. The rotation runs after §5.5's
padding, so a padded B is rotated as the padded copy. Rotation changes which
B vertex starts the walk, not the walk direction, so it never changes the
band's winding.

### 5.5 Length padding (unequal loops)

If A is strictly longer than B (more vertices), the band walk needs a B
vertex for every A vertex. The operator makes a working copy of B and
**expands** it to A's length by repeating vertices. A step between two copies
of the same B vertex builds a **triangle** instead of a quad (§6.1). The
finished band then goes through the §7 refinement. (The copy is freed after the
pair is bridged; the original B loop keeps its length for any further pairing,
along with any flips §5.1–§5.3 made, §4.3.)

Each repeat goes next to its original, so the list order of B is unchanged.
The placement has two stages:

1. While twice the current length is less than `len(A)`, repeat every entry
   once: `[b0, b1, b2]` becomes `[b0, b0, b1, b1, b2, b2]`.
2. Let `s` be the length now and `d = len(A) − s` the entries still missing.
   Repeat the entries at positions `ceil((2k + 1) · s / (2d)) − 1` for
   `k = 0 .. d − 1`. Positions count from 0 in the list stage 1 left.

| `len(B)` → `len(A)` | Padded B |
|---|---|
| 2 → 3 | `b0 b0 b1` |
| 3 → 4 | `b0 b1 b1 b2` |
| 3 → 5 | `b0 b0 b1 b2 b2` |
| 3 → 10 | `b0 b0 b0 b1 b1 b1 b1 b2 b2 b2` |

The placement decides which A edges get triangles. §7.2 says when the
refinement leaves them in place.

### 5.6 Twist offset (closed path)

After §5.4's lowest-distance rotation has fixed the baseline correspondence
`A_i → B_i`, a non-zero `twist_offset` applies a *further* cyclic rotation to
loop B, re-shifting which B vertex each A vertex pairs with. This spirals the
band deliberately — useful to correct an off-by-one alignment the
lowest-distance heuristic landed on, or to introduce an intentional twist
when lofting between two rings. The twist composes with §5.4: it is applied to
the *already-rotated* loop B, so its effect is measured relative to the
straight-across correspondence, not relative to B's discovery order. It is
**only** consulted for closed loop pairs (open loops are anchored by §5.1/§5.3
instead) and only when its value is non-zero.

The sign and reference conventions are *not* the naïve "rotate B by
`twist_offset`": there are two pitfalls a reader will hit if they implement it
that way, and both must be honoured to match the reference behaviour.

**1. The positive sense is negative on the rung index.** Let `n` be the
(equal, post-padding) length of the two loops and let `B_i` denote the loop-B
vertex that §5.4 paired with `A_i`. For a **non-zero** `twist_offset = t`,
the rung correspondence becomes

```
    A_i  ->  B_{(i - t - 1) mod n}        (n = loop length, t != 0)
```

where `mod` is the **floored** modulo (the Python `%` / GLSL `mod` sense:
the result is always in `0 .. n-1`, even for negative arguments). So a
*positive* `twist_offset` advances each A vertex to a B vertex with a
*lower* baseline index (loop B effectively turns in the `+i` direction
underneath the fixed A walk). A *negative* `twist_offset` turns it the
other way. Concretely, for `n = 4`:

```
    t =  0 :  A0->B0  A1->B1  A2->B2  A3->B3   (identity; see pitfall 2)
    t =  1 :  A0->B2  A1->B3  A2->B0  A3->B1   (shift of +2 on the index)
    t =  2 :  A0->B1  A1->B2  A2->B3  A3->B0   (shift of +1)
    t = -1 :  A0->B0  A1->B1  A2->B2  A3->B3   (identity again; pitfall 2)
```

Note the consequence: BMesh's `t = 2` produces the same connectivity that a
naïve "rotate B left by `t`" (`A_i -> B_{(i + t) mod n}`) would produce at
`t = 1`. An implementor matching only "twist rotates the rungs by `t`" in the
obvious sense will land one step off and with the wrong sign.

**2. The `-1` reference correction appears only when the twist fires.** The
`- 1` term in the formula above is *not* present at `twist_offset = 0` — at
zero the operator skips the twist step entirely and leaves §5.4's
`A_i -> B_i` untouched. The `- 1` is introduced the moment any non-zero twist
is applied (it comes from the reference vertex the rotation anchors on, which
sits one step back from the loop's start). The practical effects:

- The mapping is **discontinuous** in `twist_offset` across zero. Going from
  `t = 0` to `t = 1` shifts the rung index by `-2`, not `-1`, because the
  one-time `- 1` correction switches on at the same moment. Going from
  `t = 1` to `t = 2` shifts it by the expected `-1`.
- Because of the `- 1`, `twist_offset = -1` is the value that *reproduces*
  the identity `A_i -> B_i`, the same connectivity as `twist_offset = 0`.
  Two distinct offsets thus collapse to the no-twist result. Do **not**
  assume `+t` and `-t` are mirror images of each other around the identity:
  the family of mappings is the single ramp `B_{(i - t - 1) mod n}` over the
  non-zero integers (which, modulo `n`, cycles through all `n` rotations),
  with `t = 0` punched out to the un-shifted identity. To reason about how
  any two twist values relate, evaluate the formula for each — never negate
  or subtract the raw offsets.

An implementor can reproduce both `t = 1` and `t = 2` (and the
identity-at-`t = -1` quirk) by applying exactly the single formula
`A_i -> B_{(i - t - 1) mod n}` for every non-zero `t`, and skipping the step
(leaving `A_i -> B_i`) when `t == 0`. Equivalently, treating the
post-§5.4 loop B as a cyclic list and choosing its new starting vertex to be
the one `t` positions before the *last* entry (with the floored-modulo wrap)
yields the same correspondence.

### 5.7 The band's winding

§6.1 gives the direction in which a band face crosses each loop's edge. Where
both loops run in direction `t` at a rung, the face normal therefore points
along `t × between_loops_dir`. The list directions after
§5.1–§5.3 therefore fix the winding of the whole band. The result per kind of
pair:

- **Open path, neither loop lying along the axis, in the general case or with a
  normal overflowed to `(0, 0, 0)`.** When no loop takes §5.2's `(0, 0, 1)`
  fallback, neither §5.2's general test nor §5.3's outward test can fire (§5.2,
  last paragraph). On a mesh with no faces the vote does not run, so A keeps the
  direction it was discovered in (§3.2), and §5.1 sets B to match unless its dot
  product is NaN. Two overflowed normals put the pair in the no-depth case
  instead, with the same result: a zero normal gives no negative product, so
  neither §5.2 nor the outward test flips a loop. A loop lying along
  `between_loops_dir` takes the fallback, and then the outward test can flip both
  loops.
- **Closed path, general case, neither normal overflowed.** §5.2 and §5.3's
  outward test leave both ring normals with a positive dot product with
  `between_loops_dir`, whatever the discovery directions were. Each ring then
  runs counter-clockwise about `between_loops_dir`, and the band faces point out
  of the tube.
- **Closed path, a normal overflowed to `(0, 0, 0)` (§5.2).** In the general case
  that ring keeps its discovery direction, whether it is A or B, and the other
  ring still ends counter-clockwise about `between_loops_dir`. In the no-depth
  case §5.2 flips nothing. The outward test then flips both rings if the other
  ring's normal has a negative dot product with `between_loops_dir`; otherwise
  both keep their discovery directions. Nothing makes the two directions agree,
  so the band can come out twisted. The last example below shows this.
- **No-depth case, neither normal overflowed.** §5.2 makes B agree with A. When
  the two centres are exactly equal, `between_loops_dir` is zero, the outward
  test sees a zero product, and A's discovery direction decides the winding.
  When the centres differ only by rounding, the outward test reads the sign of
  that rounding.
- **Any pair on a mesh with faces.** The vote of §5.3 can override the above,
  including on later pairs of a chain that see the bands built earlier (§4.3).

Worked example, two open loops on a mesh with no faces. Vertices 0–3 sit at
`(0,0,0)`, `(1,0,0)`, `(2,0,0)`, `(3,0,0)` and vertices 4–7 at the same `x`
with `y = 1`. The edges are created as `(0,1)`, `(1,2)`, `(2,3)`, `(4,5)`,
`(5,6)`, `(6,7)`.

1. Discovery (§3.2): loop 0 is `[3, 2, 1, 0]` and loop 1 is `[7, 6, 5, 4]`,
   both running towards `−x`.
2. Centres (§3.3): `(1.5, 0, 0)` and `(1.5, 1, 0)`. The lengths are equal, so
   A is loop 0 and `between_loops_dir = (0, −1, 0)`.
3. §5.1: both end-to-end directions are `(3, 0, 0)`; no flip.
4. §5.2: both open-path normals are `(0, −1, 0)`, so `dot_a = dot_b = 1`. This
   is the general case with equal signs; no flip.
5. §5.3: the outward product is `2`; no flip. The mesh has no faces, so there
   is no vote.
6. §6: the first quad is `(7, 6, 2, 3)`, which visits `(3,1)`, `(2,1)`,
   `(2,0)`, `(3,0)`. That is counter-clockwise seen from `+z`, matching
   `t × between_loops_dir = (−x) × (−y) = +z`. All three band faces face `+z`.

Starting the lists at vertices 0 and 4 instead gives the quad `(4, 5, 1, 0)`
first and a band facing `−z`, every face reversed.

Worked example, no-depth pair. An outer square ring 0–3 at `(−2,−2,0)`,
`(2,−2,0)`, `(2,2,0)`, `(−2,2,0)` has edges created `(0,1)`, `(1,2)`, `(2,3)`,
`(3,0)`. An inner ring 4–7 at `(−1,−1,0)`, `(−1,1,0)`, `(1,1,0)`, `(1,−1,0)`
has edges created `(4,5)`, `(5,6)`, `(6,7)`, `(7,4)`.

1. Discovery: the outer list is `[0, 3, 2, 1]`, clockwise seen from `+z`
   (normal `−z`). The inner list is `[4, 7, 6, 5]`, counter-clockwise (normal
   `+z`). The outer ring's seed `(0, 1)` comes first in storage order, so it
   is loop 0, and with equal lengths it is A (§4.3, §5).
2. Both centres are exactly the origin, so `between_loops_dir` is zero: the
   no-depth case. The normals disagree, so B flips to `[5, 6, 7, 4]` with
   normal `−z`.
3. The outward product is zero; no flip.
4. §5.4 rotates B to `[4, 5, 6, 7]` (total rung length `4√2`).
5. The first quad is `(4, 5, 3, 0)`, counter-clockwise seen from `+z`. All
   four band faces face `+z`.

Worked example, overflowing rings on a mesh with no faces. Ring 0–3 is the
square `(0,0,0)`, `(s,0,0)`, `(s,s,0)`, `(0,s,0)`, and ring 4–7 is the same
square at `z = s`. Creating a ring's edges as `(0,1)`, `(1,2)`, `(2,3)`, `(3,0)`
gives the list `[0, 3, 2, 1]`, clockwise seen from `+z`; creating them as
`(3,2)`, `(2,1)`, `(1,0)`, `(0,3)` gives `[3, 0, 1, 2]`, counter-clockwise. Ring
4–7 works the same way. Ring 0–3's edges are created first, so A is ring 0–3,
and `between_loops_dir` points along `−z`.

- At `s = 1e9` both normals are unit vectors. All four combinations of creation
  order give the same tube, facing outward, with the face `(0, 1, 5, 4)`.
- At `s = 4e9` both normals are `(0, 0, 0)` and no loop is flipped. Two clockwise
  lists give that same outward tube. Two counter-clockwise lists give the tube
  facing inward, with the face `(4, 5, 1, 0)`.
- If only one ring is counter-clockwise at `s = 4e9`, the band is twisted. Two
  offsets of §5.4 tie for the smallest total, and the earlier one wins. With only
  ring 4–7 counter-clockwise the rungs are 0–4, 1–7, 2–6 and 3–5, and one face is
  `(0, 1, 7, 4)`. With only ring 0–3 counter-clockwise they are 0–6, 1–5, 2–4 and
  3–7, and one face is `(0, 3, 7, 6)`.

---

## 6. Band construction

With the two loops aligned, the band is built by walking both vertex
sequences in lockstep. At each step the walk holds two consecutive A
vertices (`v_a`, `v_a_next`) and the matching two B vertices (`v_b`,
`v_b_next`), and closes one face spanning them.

```rust
// Conceptual. A and B are aligned, equal-length vertex sequences
// (B padded per §5.5 if it was shorter). For closed loops the walk
// wraps; for open loops it stops when either sequence runs out.
fn build_band(mesh, loop_a, loop_b, is_closed) -> Vec<Face> {
    let mut faces = Vec::new();
    let (mut a, mut b) = (loop_a.first(), loop_b.first());
    loop {
        let (a_next, b_next) = step_both(loop_a, loop_b, a, b, is_closed);
        if a_next.is_none() || b_next.is_none() { break; }  // open: ran out

        let (v_a, v_a_next) = (a.vert, a_next.vert);
        let (v_b, v_b_next) = (b.vert, b_next.vert);

        // Find the source corners *before* creating the new face (§6.2).
        let (l_a, l_a_next) = source_corners(mesh, v_a, v_a_next);
        let (l_b, l_b_next) = if v_b != v_b_next {
            source_corners(mesh, v_b, v_b_next)
        } else {
            let corner = first_corner_at(mesh, v_b);
            (corner, corner)
        };
        let example_face = l_a.or(l_b).map(|corner| mesh[corner].face);

        // The sources are listed in the same order as the vertices.
        let (verts, sources) = if v_b != v_b_next {
            // Normal quad step.
            (vec![v_b, v_b_next, v_a_next, v_a], vec![l_b, l_b_next, l_a_next, l_a])
        } else {
            // Padding step (§5.5): B vertex repeated -> triangle.
            (vec![v_b, v_a_next, v_a], vec![l_b, l_a_next, l_a])
        };
        let shares_vertex = has_repeated_vertex(&verts); // duplicate-vertex guard
        if !shares_vertex {
            let face = match face_on(mesh, &verts) {
                Some(existing) => existing, // corners stay as they are
                None => create_face_with_corners(mesh, &verts, &sources),
            };
            copy_face_data(mesh, example_face, face); // no-op for None or itself
            faces.push(face);
        }

        if a_next == loop_a.first() { break; }  // closed: wrapped
        (a, b) = (a_next, b_next);
    }
    faces
}
```

Two structural details:

- **Already-existing face guard.** Before creating each band face the
  operator checks whether a face with the same vertices in the same cyclic
  order, in either direction, already exists (the loops might already be
  partially bridged, or share geometry). If so it reuses that face rather than
  creating a duplicate. A face that visits them in another order is not reused.
  The reused face still takes new face data (§6.2).
- **Duplicate-vertex guard.** If the four (or three) corner vertices are not all
  distinct — for instance the two loops share a vertex (§3.4), so `v_b` equals
  `v_a` or `v_a_next` — the step is skipped (no face), because a face with a
  repeated corner is degenerate. This is a defensive guard for selections where
  the loops touch.

### 6.1 Quad vs triangle steps

A normal step (the two B vertices differ) emits a **quad** `(v_b, v_b_next,
v_a_next, v_a)`. A **padding** step (§5.5 left `v_b == v_b_next`, the same B
vertex repeated) emits a **triangle** `(v_b, v_a_next, v_a)` — the quad
degenerates because two of its corners coincide, so the operator builds a
triangle fanning from the single B vertex to the A edge. The triangle steps
are exactly the places where the longer loop A has "extra" edges the shorter
loop B cannot match one-to-one.

The corners are listed in face order, starting at `v_b`. A quad crosses B's
edge `v_b → v_b_next`, in B's list direction, and A's edge
`v_a_next → v_a`, against A's list direction. The winding this gives the band
is worked through in §5.7.

### 6.2 Customdata on the band faces

Band faces copy their data and never interpolate it. Before creating a step's
face, the operator looks up a source corner for each end of the A edge (`l_a` at
`v_a`, `l_a_next` at `v_a_next`) and of the B edge (`l_b`, `l_b_next`). It sees
the mesh as the earlier steps left it.

**Finding the source corners.** For the two ends of a loop edge:

1. **The edge has a face.** Take the face on the edge's radial entry. Its
   corners at the two ends are the two sources. The entry is the face attached
   last unless a removal has moved it
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5), so in a
   chain a middle loop's edge gives the face the previous pair created there.
2. **The edge has no face.** Look up each end alone with `first_corner_at`. Walk
   the vertex's edges in disk order from the disk anchor and stop at the first
   edge that has a face. The source is the corner at this vertex of the face on
   that edge's radial entry. A vertex with no face gives no source.
3. **Only one end has a source.** The other end uses the same corner, although
   it belongs to a different vertex.

A padding step has no B edge. It looks up its repeated vertex with
`first_corner_at`, even when B's edges have faces, and uses the result as both
`l_b` and `l_b_next`.

`first_corner_at` accepts any face at the vertex. That can be a face that borders
neither loop, or a band face built by an earlier step.

**Copying corners.** A created quad copies `l_b`, `l_b_next`, `l_a_next`, `l_a`
to its corners in face order. A created triangle copies `l_b`, `l_a_next`, `l_a`.
A corner without a source keeps the default corner data. A reused face keeps its
own corners.

**Copying face data.** The example face is the face of `l_a`, or the face of
`l_b` when `l_a` has no source. The band face copies its customdata, material
index, stored normal and every flag except selection: a created face starts
unselected, and a reused face keeps its own selection, whatever the example's
is. No later step decides anything by the copied normal, and the refresh on
return ([`../BMESH.md`](../BMESH.md) §11.3) replaces it. The operator then sets
the general tag on every band face, whatever the example's was. The copy applies
to reused faces too, unless the example is the reused face itself. With no
example, a created face gets default customdata, material 0 and flat shading, and
a reused face is unchanged.

Because A comes first, a source found through a vertex on A outranks a face on
B's edge. Take a wire loop A with no faces at its vertices, and a B whose every
edge has a face. Step 0 finds nothing on A and copies its face data from B's
face. From step 1 on, `v_a` is a corner of the previous band face, so that face
is the example. The whole band ends up with the material of the B face used at
step 0.

### 6.3 The `edges.out` rung set

The operator marks every edge of every band face, then walks both loops and
unmarks each loop edge. `edges.out` is what remains. On an equal-length pair
these are the rungs. On an unequal pair they are the rungs and diagonals of the
refined band (§7.4). A rung that existed before the call is included, because
the marking does not ask whether an edge is new.

---

## 7. Mismatched-length refinement

A pair whose loops had different vertex counts before padding gets its band
refined as soon as it is built, before the operator moves to the next pair.
Equal-length pairs keep their quads and skip this section. The refinement works
on the pair's band faces together, reused faces (§6) included. Faces of earlier
bands and of the surrounding mesh are not part of it.

1. **Triangulate.** Split every band quad with the BEAUTY quad policy
   ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
   §6.3). Each quad is split alone: the flip test first, then area over
   perimeter. A quad created by §6 has its first loop at `v_b`, so an exact tie
   takes the diagonal `v_b_next – v_a`. Triangles from padding steps are left as
   they are. If a split recreates a triangle the mesh already had, both copies
   stay.

   The quads are split in face storage order ([`../BMESH.md`](../BMESH.md) §3),
   not in step order. The two differ when a step reused an older quad or when a
   new face filled a freed slot. The order does not change any quad's diagonal.
   It decides two things:

   - **The radial entry of a rung.** A split attaches new triangles to the quad's
     edges. A rung between two quads therefore has its entry on a triangle of the
     quad split later. A rung between a quad and a padding triangle has it on the
     quad's triangle, whichever step came first. If the rung rotates, the face
     on its entry at that moment supplies the material and customdata of both
     new triangles ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
     §9, "Edge rotate").
   - **The order in which new diagonals are created**, and so their place in the
     edge storage order that seeds step 3. That affects the result only when two
     rotations cost exactly the same.
2. **Tag the sides.** Clear the tag on every vertex of A, then set it on every
   vertex of B. A vertex on both loops ends up tagged. The operator does not
   restore the tags. After it returns, each vertex of an unequal pair still has
   the tag its last such pair gave it, and the caller's earlier value is lost.
   Other vertices keep the tag they had.
3. **Beautify.** Run beautify-fill ([`BEAUTIFY_FILL.md`](BEAUTIFY_FILL.md))
   once, over the whole band:

   | Input | Value |
   |---|---|
   | `faces` | every triangle of this pair's band |
   | `edges` | every edge of the mesh, in storage order |
   | `use_restrict_tag` | `true` |
   | `method` | `ANGLE` |

An edge is a candidate only when its two faces are both in `faces`
(BEAUTIFY_FILL.md §3), which leaves the edges between two band triangles. Those
include the rungs between neighbouring steps as well as the diagonals from step
1, so a rotation can produce an edge that no split of a single quad could. A
loop edge never rotates. When the loops share no vertex, it borders at most one
triangle of the band; §7.5 covers loops that share one.

The band stays triangulated. No later step joins triangles back into quads.

### 7.1 What the tag restriction allows

This section is about loops that share no vertex; §7.5 covers the others. After
step 1 every band triangle has one loop edge, on A or on B, and its third vertex
on the other loop. Every edge between two band triangles therefore joins
an A vertex to a B vertex. Its two apexes are the far ends of the neighbouring
loop edges, and the restriction compares their tags (BEAUTIFY_FILL.md §6.2):

| The two triangles' loop edges | Apexes | Rotation |
|---|---|---|
| both on A | both on A | blocked; the new edge would join two A vertices |
| both on B | both on B | blocked; the new edge would join two B vertices |
| one on A, one on B | one on each loop | allowed; the new edge joins A to B |

An allowed rotation leaves one triangle on the same A edge and one on the same
B edge, and swaps their order along the band. Every triangle keeps one loop
edge, so the table holds for the whole descent and the band never gains an edge
between two vertices of the same loop.

### 7.2 What the ANGLE metric changes

ANGLE compares the fold across the current edge with the fold across its
replacement, and rotates only for a strictly smaller fold (BEAUTIFY_FILL.md
§4.1). On a flat band with no overlapping and no zero-area triangles both folds
are zero, so nothing rotates: the result is the padding of §5.5 plus the quad
splits of step 1, whatever the two lengths are. Normals that round differently
can leave a tiny non-zero cost on a flat band; coordinates whose normals come out
exact avoid this. Beautify can change a band whose loops do not lie in one plane,
or a flat band with overlapping or zero-area triangles.

Worked example, a rung that rotates. Loop A has edges created `(0,1)`, `(1,2)`
and loop B has the edge `(3,4)`, on a mesh with no faces:

| Vertex | Position |
|---|---|
| 0 | `(0, 0, 0)` |
| 1 | `(1, 0, 0)` |
| 2 | `(3, 0, 1)` |
| 3 | `(2, 1, 0)` |
| 4 | `(4, 1, 0)` |

1. Discovery gives A = `[2, 1, 0]` and B = `[4, 3]`, and no flip fires. The
   padded B is `[4, 4, 3]`.
2. The walk builds the triangle `(4, 1, 2)` and the quad `(4, 3, 0, 1)`. The
   quad splits along `1–3`.
3. Rung `1–4` has apexes 2 (on A) and 3 (on B), so it may rotate. The fold
   across it is about 57.7°. Across `2–3` it would be 30°. The cost is negative
   and the rung rotates. Diagonal `1–3` lies between coplanar triangles, costs
   zero, and stays.
4. The rotation re-scores `1–3`. Its apexes are now 0 and 2, both on A, so it
   is blocked and the pass ends.

[![The heavy rung changes from 1–4 to 2–3. The diagonal 1–3 and triangle on 0, 1 and 3 stay in place.](../assets/illustrations/bridge-loops-rung-light.webp)](../assets/illustrations/bridge-loops-rung-light.webp)

*The heavy rung joins 1 to 4 before the beautify pass and 2 to 3
after it. Looking down the Z axis hides the height of vertex 2,
one unit above the other four vertices at z = 0.*

<details markdown>
<summary>Text diagram</summary>

```
   after triangulation            after beautify        (not to scale)

   3-----------4                  3-----------4
   |\        / |                  |\ \        |
   | \      /  |                  | \   \     |
   |  \    /   |                  |  \     \  |
   |   \  /    |                  |   \      \|
   0----1------2                  0----1------2
```

</details>

The result is `{0,1,3}`, `{1,2,3}`, `{2,3,4}`. Triangulating each face without
the beautify step gives `{0,1,3}`, `{1,3,4}`, `{1,2,4}`.

Worked example, a rung the restriction blocks. The edges are the same and the
positions are:

| Vertex | Position |
|---|---|
| 0 | `(−1, 0, 0)` |
| 1 | `(0, −2, 0)` |
| 2 | `(1, 0, 1)` |
| 3 | `(−1, 2, 0)` |
| 4 | `(0, 2, 0)` |

The lists and the padding are as before, and the quad `(4, 3, 0, 1)` splits
along `0–4`. Rung `1–4` has a fold of 45°, and `0–2` would lower it to about
25.2°. Its apexes 0 and 2 are both on A, so it stays. Diagonal `0–4` may rotate
but costs zero. The result is `{0,3,4}`, `{0,1,4}`, `{1,2,4}`. With
`use_restrict_tag` clear, the pass would replace `1–4` with the chord `0–2` and
give `{0,3,4}`, `{0,1,2}`, `{0,2,4}`.

### 7.3 Pairs, chains, twist and merge

The refinement runs once per unequal pair, in chain, cyclic and pair mode alike.
Each run clears the face tags first, so its `faces` holds only its own band. In
a chain the next pair sees the refined triangles, not the coarse band: they are
the existing faces that its winding vote (§5.3) and customdata copy (§6.2) read.

On the closed path the padded B is rotated (§5.4) and twisted (§5.6) before the
band is built. The refinement then applies to that band by the same rules. The
merge path never reaches it, since unequal lengths cancel (§3.1).

### 7.4 Outputs and element data

`faces.out` holds every triangle of the refined band, whether or not it rotated.
`edges.out` holds every edge of those triangles that is not a loop edge,
following §6.3; an edge that was rotated away is gone and its replacement is
listed. For loops of `k` and `m` vertices that share no vertex (§7.5), when no
step was skipped:

| Pair | Triangles in `faces.out` | Edges in `edges.out` |
|---|---|---|
| open path | `k + m − 2` | `k + m − 1` |
| closed path | `k + m` | `k + m` |

The first example above reports three faces and the edges `0–3`, `1–3`, `2–3`
and `2–4`. Both slots are filled at the end of the call, once for all pairs, in
storage order.

- **Triangulate.** The triangles, their corners and the diagonal take their
  flags and data from the split quad as
  [`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §9.5,
  "Flags and data on the output", describes.
- **Rotation.** The new edge, the two triangles and their corners take their
  data as [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge
  rotate", describes. When neighbouring steps copied different faces (§6.2), a
  rotated triangle can carry the material of the step next to it. A rung or
  diagonal that existed before the call passes its own data to its replacement.
  The others have only default data to pass on.

### 7.5 Loops that share a vertex

The two loops of an unequal pair can share an end vertex `v` (§3.4). What
changes from §7.1 and §7.4 depends on where `v` falls once the lists are flipped
and padded:

- **`v` on the same rung of both lists.** The one step at that rung is skipped
  (§6). `faces.out` holds one triangle fewer than §7.4's count if that step
  repeats a B vertex, and two fewer otherwise. `edges.out` holds `k + m − 3`
  edges in both cases. The neighbouring rung can fall on A's edge at `v`. That
  edge still borders one band triangle, which then has two loop edges.
- **`v` on different rungs.** No step is skipped, and `faces.out` holds
  `k + m − 2` triangles. A rung or a quad's diagonal can fall on a loop edge at
  `v`. That edge then borders two or three band triangles, one triangle can have
  two loop edges, and `edges.out` is one shorter than §7.4's count for each rung
  or diagonal that falls on a loop edge.

In both cases:

- A quad that splits along a loop edge at `v` reuses that edge and does not
  create a second one
  ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
  §9.4). One of its halves can then have the same three vertices as a padding
  triangle. Both stay (step 1).
- `v` ends up tagged, because step 2 tags B last. It counts as a vertex of B. A
  rotation can therefore join `v` to another vertex of A.
- Loop edges still never rotate. B's edge at `v` can lie between two band
  triangles, but both apexes are then untagged vertices of A, and the
  restriction blocks it. An edge with three faces is not a candidate.

Worked example, the shared pair of §3.4 on a mesh with no faces. The edges are
`(y,x) (x,b) (b,t) (t,u) (w,z) (b,w)` in storage order:

| Vertex | Position | Vertex | Position |
|---|---|---|---|
| y | `(1, −8, 0)` | u | `(2, 0, 0)` |
| x | `(1, −5, 0)` | w | `(1, −1, 0)` |
| b | `(6, −1, 0)` | z | `(−4, −1, 0)` |
| t | `(0, 0, 0)` | | |

1. A is `[z, w, b, t]`. B is found as `[u, t]`, flips to `[t, u]` and pads to
   `[t, t, u, u]`.
2. The walk builds the triangle `(t, w, z)`, the quad `(t, u, b, w)` and the
   triangle `(u, t, b)`. The quad splits along `u–w`.
3. Loop edge `t–u` borders `(t, u, w)` and `(u, t, b)`. Its apexes `w` and `b`
   are both on A, so it stays. The triangle `(u, t, b)` has two loop edges,
   `t–u` and `b–t`.
4. Nothing rotates. Rung `u–b` has a fold of 180°, but `t–w` in its place would
   have the same fold, so the cost is zero. `faces.out` holds four triangles.
   `edges.out` holds four edges, `t–z`, `t–w`, `u–b` and `u–w`, where two loops
   of these lengths that share no vertex give five.

With `b`, `u`, `w` and `z` at `(1, −2, 0)`, `(4, 0, 0)`, `(−3, −2, 0)` and
`(−6, −2, 0)` instead, the quad splits along the loop edge `b–t`. That edge
borders three triangles, `{t, u, b}` appears twice in `faces.out`, and
`edges.out` holds only `t–z`, `t–w` and `u–b`.

---

## 8. The merge mode (`use_merge`)

When `use_merge` is set the operator does not build a band — it **welds**
the two loops into one. Merge requires the two loops to have equal length
(§3.1), so the §5 "A is the longer side, B is padded" swap is immaterial
here — there is nothing to pad and no length to reconcile. After alignment
(§5, but skipping the build-mode-only winding vote of §5.3, and with
`use_cyclic` forced off), the two equal-length vertex sequences are walked
in lockstep and each A vertex is mapped onto the matching B vertex — **A is
the removed side**, B survives. Before welding, each B vertex's position
is moved along the A→B segment by `merge_factor` (`interp(A_i, B_i,
merge_factor)`), so the merged loop sits at the chosen point between the two
inputs. Its vertex layers are written by the vertex-pair blend from A to B at the
same factor, which copies every layer of A at `merge_factor <= 0` and leaves B's
layers alone at `merge_factor >= 1` ([`../BMESH.md`](../BMESH.md) §10.4.2).
The pair's vertex→vertex map is then handed to the **weld-verts**
operator ([`WELD_VERTS.md`](WELD_VERTS.md)), which removes the A vertices,
rewires their incident edges and faces onto the surviving B vertices, and
cleans up any edges or faces that collapse.

The merge mode therefore *removes* the A loop entirely — element counts go
down, not up — and produces no `faces.out` / `edges.out` (no band geometry
is created). It is the "zip two loops shut" operation, the inverse in spirit
of a band-building bridge. Because it requires equal loop lengths (§3.1) it
has no padding or refinement path.

### 8.1 One weld per pair

Each pair is welded before the next pair is aligned, and its map holds only that
pair's vertices. With three loops `[L0, L1, L2]` in list order (§4.3):

1. Pair `(L0, L1)` moves `L1`'s vertices and welds `L0` onto them. `L0` is gone.
2. Pair `(L1, L2)` reads `L1` where the first pair left it: its moved positions,
   and its list with any flip or rotation (§4.3). The centres are still the ones
   computed at discovery (§3.3). This pair moves `L2`'s vertices and welds `L1`
   onto them.

In chain mode only the last loop in the list survives. In pair mode the second
loop of each pair does.

Unless two loops share a vertex (§8.2), no vertex is both a key and a value of
the same map. A face on `L0` is rebuilt by the first weld and again by the
second, and it survives. Putting both pairs into one map would chain it,
`L0 → L1 → L2`, and lose that face ([`WELD_VERTS.md`](WELD_VERTS.md) §7).

Worked example. Three rows of vertices at `x = 0, 1, 2` lie at `y = 0`, `1` and
`2`, created and joined by edges in that order. A quad stands on the first row,
with its fourth vertex at `(1, 0, 5)`. The input is the six row edges; the
quad's other two edges are not in it. `merge_factor` is `0.25`. The list order
is `y = 0, 1, 2`. The first pair leaves the middle row at `y = 0.25`, and the
second leaves the last row at `0.25 + 0.25 · (2 − 0.25) = 0.6875`. The result
has four vertices, four edges and the quad, now standing on the row at
`y = 0.6875`. One weld with all six map entries leaves the same vertex and edge
counts and no face.

### 8.2 Loops that share a vertex

Two kept loops can share one vertex `v`, an end of both (§3.4). When they form a
pair, the result depends on the rungs `v` falls on:

- **The same rung.** `v` is mapped to itself and is deleted, along with every
  edge and face still on it ([`WELD_VERTS.md`](WELD_VERTS.md) §7). That includes
  faces that touch neither loop anywhere else.
- **Different rungs.** `v` is the target of one entry and the key of another.
  The map is chained, and [`WELD_VERTS.md`](WELD_VERTS.md) §7 describes the
  outcome. Rungs are processed from the head of the lists, moving B's vertex at
  each one, so a later rung that reads `v` as its A vertex reads the moved
  position.

Example of the first case, with `merge_factor = 0.5`. The edges, in storage
order, are `(0,1) (1,2) (2,3) (3,4) (4,7) (7,8) (5,6) (2,5)`:

| Vertex | Position | Vertex | Position |
|---|---|---|---|
| 0 | `(−2, 0, 0)` | 5 | `(1, −1, 0)` |
| 1 | `(−1, 0, 0)` | 6 | `(2, −1, 0)` |
| 2 | `(0, 0, 0)` | 7 | `(3, 1, 0)` |
| 3 | `(1, 1, 0)` | 8 | `(4, 1, 0)` |
| 4 | `(2, 1, 0)` | | |

Discovery keeps `[8, 7, 4, 3]` and `[6, 5, 2, 3]`. The map is `8 → 6`, `7 → 5`,
`4 → 2`, `3 → 3`. Vertices 0, 1, 2, 5 and 6 remain, with the edges `0–1`, `1–2`,
`2–5` and `5–6`.

Example of the second case, with the same edges and `merge_factor`:

| Vertex | Position | Vertex | Position |
|---|---|---|---|
| 0 | `(4, −8, 0)` | 5 | `(−4, −4, 0)` |
| 1 | `(2, −6, 0)` | 6 | `(−4, 0, 0)` |
| 2 | `(0, −4, 0)` | 7 | `(4, 0, 0)` |
| 3 | `(0, 0, 0)` | 8 | `(6, 0, 0)` |
| 4 | `(2, 0, 0)` | | |

§5.1 flips the second loop to `[3, 2, 5, 6]`, so the map is `8 → 3`, `7 → 2`,
`4 → 5`, `3 → 6`. The first rung moves vertex 3 to `(3, 0, 0)`, and the last
rung reads it there and moves vertex 6 to `(−0.5, 0, 0)`. Vertices 0, 1, 2, 5
and 6 remain. The edges are `0–1`, `1–2`, `2–5`, `5–6`, and `2–6`, which is
`2–3` carried on to vertex 6.

An edge outside the loops, from some vertex `x` to one of A's vertices, can take two steps:
`x–8` becomes `x–3` and then `x–6`. The second step depends on the edge slots
([`WELD_VERTS.md`](WELD_VERTS.md) §5.1.1). An earlier pair's weld frees slots (§8.1). If
`x–3` takes one that comes before `x–8`, the weld does not visit `x–3`. It is then deleted with
vertex 3, and `x–6` is not made.

For example, put a third loop in front of these two, with its edges stored first and its centre
farthest away, and add an edge `x–8` stored last. The first pair welds the third loop onto
`[8, 7, 4, 3]` and frees its edge slots. In the second pair, `x–3` takes one of them, and `x`
ends without an edge. A selected vertex 8 does not make vertex 6 selected, because 3 is stored
before 8 ([`WELD_VERTS.md`](WELD_VERTS.md) §3.2). A selected vertex 3 does.

A later pair that uses a removed vertex has no defined result. The first pair to
contain `v` in its A loop removes it. If the other loop that contains `v` takes
part in a later pair, that pair reads a removed vertex. BMesh does not check for
this. It reads whatever the freed element holds, and the same input can give
different meshes from one run to the next. An implementation has no result to
match here and only has to stay safe. For each shared vertex: in chain mode this
happens unless the two sharing loops are the last two in the list, and in pair
mode it happens when `v` lies in the first loop of one pair and in either loop
of a later pair. A selection with no branch vertex never reaches it, because its
loops share no vertex.

---

## 9. Edge cases and A/B taxonomy

The following cases have well-defined behaviour and are the natural pins for
an A/B comparison against BMesh's `bridge_loops`.

- **Two open equal-length loops (the headline case).** Two parallel open
  chains of `k+1` vertices each; bridging emits `k` quads and `k+1` rungs,
  net `+0 V, +(k+1) E, +k F`. The canonical pin: a clean quad strip joining
  the two chains, every face wound as §5.7 derives from the discovery order.

- **Two closed equal-length loops (a tube).** Two rings of `k` vertices;
  bridging emits `k` quads and `k` rungs, closing a tube between them. Pins
  the closed-loop walk (§6, wrap) and the lowest-distance rotation (§5.4) —
  the rings line up so the band goes straight across rather than spiralling.

- **Two loops with mismatched vertex counts.** A `k`-vertex loop bridged to
  an `m`-vertex loop (`k > m`); the band is padded with triangles (§5.5/§6.1)
  then refined (§7). Where nothing rotates (§7.2) the band pins the padding and
  the quad splits only. To pin the beautify step, use loops that do not lie in
  one plane, such as the two worked examples in §7.2. Compare the triangles, and
  both output slots.

- **`use_merge` on two equal-length open loops.** The two loops are welded
  vertex-for-vertex; element counts *decrease*; no band faces. Pins the §8
  merge path and the `merge_factor` position blend. Natural **contrast pair**
  with the default build path on the *same* fixture: build mode adds a band,
  merge mode collapses the loops — the discriminator is whether faces are
  created at all.

- **`merge_factor` contrast.** `use_merge` with `merge_factor = 0.0` (merged
  vertices land on loop A's positions) vs `1.0` (on loop B's). Pins that the
  factor is load-bearing — the survivor positions differ.

- **`use_cyclic` on three or more loops.** Three stacked rings bridged with
  `use_cyclic` clear (two bands, an open tube) vs set (three bands, a closed
  cycle of bands). The contrast pin: the extra last-to-first band, and the
  resulting closed surface. (`use_cyclic` is a no-op for exactly two loops
  and whenever `use_merge` is set.)

- **`use_pairs` on four loops.** Four loops bridged as two disjoint pairs
  `(0,1)`, `(2,3)` vs chain mode's three bands `(0,1)`, `(1,2)`, `(2,3)`.
  Pins the §4.1 pair grouping and the even-count validation.

- **`twist_offset` on a closed pair.** Two rings bridged with `twist_offset =
  0` vs a non-zero offset; the band's rung connectivity re-shifts to
  `A_i → B_{(i − t − 1) mod n}` (§5.6), spiralling the tube. Because the
  mapping is discontinuous across zero and carries a one-time `−1` reference
  correction, the natural pins are `t = 1` and `t = 2` against the BMesh
  oracle — `t = 1` shifts the rung index by `+2`, `t = 2` by `+1` (for
  `n = 4`). Pins the §5.6 twist sign and offset convention.

- **Direction-reversed open loops.** Two open loops discovered running in
  opposite directions; without §5.1's flip the band would twist into an
  hourglass. Pins that the direction reconciliation fires.

- **Open loops whose direction test overflows.** §5.1's pair at `s = 1e6` and
  `s = 1e7`. B is flipped only at the smaller size. Pins that §5.1 runs in `f32`
  on the unnormalized `between_loops_dir`, and that a NaN dot product flips
  nothing.

- **Loops whose normal overflows.** §5.7's last example at `s = 1e9` and
  `s = 4e9`, with each creation order. Add a pair where only one ring overflows,
  and two open 2-vertex chains of length `4e9` one above the other. Pins that
  §5.2 tests the returned length, not the normalized vector. Put the second loop
  at positive `z`: with `between_loops_dir` along `+z`, a normal wrongly set to
  `(0, 0, 1)` flips neither loop when both overflow, and the band matches anyway.

- **A branch vertex in the selection.** The ring with a tail and the figure
  8 of §3.4, beside enough other loops to pass §3.1, in several storage orders.
  Pins which loops are discarded, and that the edges left at the branch can still
  form a loop.

- **Two loops that share a vertex.** §8.2's first example, built and merged, with
  and without an unrelated face on the shared vertex. The build skips the step at
  that vertex and leaves the face alone. The merge deletes the vertex and the
  face.

- **Unequal loops that share a vertex.** §7.5's two examples, plus a pair with
  the shared vertex on one rung. Compare both output slots. Pins the doubled
  triangle and the shorter `edges.out`.

- **`use_merge` with the shared vertex on different rungs.** §8.2's second
  example. Pins the moved position that the last rung reads, and the edge `2–6`.

- **A star that cancels.** Edges `(0,1) (2,3) (0,4) (0,5)` with vertex 0 at the
  origin and the others at `(10,0,0)`, `(0,1,0)`, `(8,1,0)`, `(−1,0,0)`,
  `(0,−1,0)`. Every loop seeded at vertex 0 is discarded and one loop is left, so
  the call cancels with fewer than two loops, with or without `use_merge`.

- **`use_merge` on three loops with a face on the first.** Pins the weld per pair
  (§8.1): the face survives.

- **Fewer than two loops / odd count under `use_pairs` / unequal lengths
  under `use_merge`.** Each is a cancel — a complete no-op leaving the mesh
  unchanged (§3.1). Pins the validation gates.

The headline pins worth A/B-comparing as the operator's spine:

1. **Open equal-length bridge** — the clean quad strip (`+k F`, `+(k+1) E`).
2. **Closed equal-length bridge** — the tube, exercising the lowest-distance
   rotation.
3. **Build-vs-merge contrast** — `use_merge` clear (band created) vs set
   (loops welded, counts drop) on the same fixture.
4. **Mismatched-length bridge** — the triangulate + beautify refinement.

---

## 10. Equivalence and testing

Two bridge-loops implementations are compatible if, for every selection,
parameter tuple, and input mesh, the post-operator meshes are **isomorphic**
per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md). The one exception is a
merge in which a later pair uses a removed vertex (§8.2), which has no defined
result. The observable contract:

- **Topology** — the band faces (quads, with triangles where the loops
  differ in length) and their rung edges. For closed loops, the rung
  correspondence is fixed by the lowest-distance rotation (§5.4) plus
  `twist_offset` (§5.6); for open loops by the direction reconciliation
  (§5.1) and winding vote (§5.3).
- **Winding** — every band face's winding is part of the contract, on a free
  band as much as next to existing faces. §5.7 derives it from the discovery
  order (§3.2), the loop order (§4.3) and the flips of §5.1–§5.3. Compare band
  faces with their winding, not up to reflection.
- **Positions** — band vertices are the *existing* loop vertices, unmoved;
  the build path creates no new vertices, so positions are exact (no
  arithmetic). The merge path moves the surviving vertices to
  `interp(A, B, merge_factor)` — an exact lerp, compared within the
  canonical-form position quantum.
- **Attributes** — band-face per-loop / per-face customdata is copied
  verbatim from the sources of §6.2; merge-path vertex
  customdata is blended by `merge_factor` — both only pinned where the
  canonical form captures the relevant layer kind.
- **Refinement topology** — for the mismatched-length path, the diagonals of
  the refined band are observable. They follow from the padding (§5.5), the quad
  split and the restricted ANGLE pass (§7).

What is **not** observable and must not be asserted: the iteration order of
`faces.out` / `edges.out`, the exact element indices of the new geometry,
and — on the mismatched-length path — any choice the beautify pass leaves
genuinely tied (a symmetric band may admit several equally-optimal
diagonals, and the tie-break is not part of the contract).

---

## 11. Complexity

For a loop pair of lengths `k` (longer) and `m`:

- Loop discovery: O(selected edges), plus one scan of a vertex's edges each
  time a walk visits it.
- Loop ordering (more than two loops): O(loops² ) centre-distance comparisons
  in the simple realization (loops are few).
- Per-pair alignment: O(`k`) for the direction / normal / winding passes; the
  lowest-distance rotation (§5.4) is O(`k²`) in the worst case (each starting
  offset summed over the ring), with the early-cutoff making it far cheaper
  in practice.
- Band build: O(`k`) faces, each O(face size) for the customdata copy.
- Mismatched-length refinement (§7): the triangulate + beautify of the band,
  O(`k · log k`) for the beautify heap over the band's `O(k)` triangles.

Total: linear-ish in the bridged region, dominated by the per-face
customdata transfer on attribute-carrying meshes, with the only superlinear
term the (cutoff-bounded) closed-loop rotation search.

---

## 12. Inverse and relationship to neighbouring operations

- **`use_merge` is the inverse in spirit of the build path** — the build
  path adds a band between two loops; the merge path collapses two loops
  into one. There is no exact inverse operator (deleting the band faces and
  the rung edges restores the two separate loops, the natural undo).

- **Weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) is the engine under the
  §8 merge path — bridge-loops in merge mode is a vertex-pair-map builder in
  front of weld-verts, much as remove-doubles / pointmerge / collapse are
  ([`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md),
  [`POINTMERGE.md`](POINTMERGE.md), [`COLLAPSE.md`](COLLAPSE.md)). The
  distinction is the map source: bridge pairs vertices by loop alignment,
  the doubles family by proximity, pointmerge unconditionally, collapse by
  edge connectivity.

- **Triangulate + beautify-fill**
  ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md))
  and [`BEAUTIFY_FILL.md`](BEAUTIFY_FILL.md) are the engines under the §7
  refinement. Bridge-loops runs beautify-fill with the ANGLE metric and the tag
  restriction, so every rotated edge still joins one loop to the other (§7.1).

- **Extrude** ([`EXTRUDE.md`](EXTRUDE.md)) builds side walls between a
  selection and its duplicate; bridge-loops builds a band between two
  *independent* loops the caller supplies. Both produce a quad band, but
  extrude generates the second loop (the duplicate), while bridge takes both
  as input.
