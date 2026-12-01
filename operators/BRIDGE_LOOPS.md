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
| `use_merge` | bool | `false` | When set, the operator does **not** build a band of faces — it **welds** the two loops together vertex-for-vertex (§8), collapsing the pair into a single loop. Requires every loop to have the *same* edge count (§4.1). |
| `merge_factor` | float | `0.5` | Only consulted when `use_merge` is set. The interpolation fraction along each weld pair: `0.0` snaps the merged vertex onto loop A's position, `1.0` onto loop B's, `0.5` to the midpoint (§8). Customdata is blended by the same fraction. |
| `twist_offset` | int | `0` | Only consulted for **closed** loop pairs, and only when non-zero. After the lowest-distance rotation (§5.4) aligns the two rings into `A_i → B_i`, a non-zero `twist_offset = t` re-shifts the rung correspondence to `A_i → B_{(i − t − 1) mod n}` (floored modulo, `n` = loop length), spiralling the band; `t = 0` leaves §5.4 untouched. The sign and the one-time `−1` reference correction are load-bearing — see §5.6. Lets the caller correct or introduce a deliberate twist. |

| Output | Type | Contents |
|---|---|---|
| `faces.out` | face set | The new band faces created by the operator (§6) — including any faces produced by the §7 refinement pass. Empty when `use_merge` is set (no faces are created; the loops are welded). |
| `edges.out` | edge set | The new **rung** edges of the band — the edges running *between* the two loops, but **not** the loop edges themselves (which already existed). Computed by tagging every edge of every band face, then un-tagging the edges that lie along either input loop (§6.3). Empty when `use_merge` is set. |

There is no geometry solve beyond the alignment heuristics; the band faces
are planar-agnostic (they simply connect existing vertex positions). New
band faces inherit per-face and per-loop customdata from the loop side they
border (§6.2). The merge mode interpolates vertex positions and vertex
customdata by `merge_factor` (§8).

---

## 2. The structural picture

Take two open four-vertex edge loops, one above the other, each a chain of
three edges:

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

The operator first tags every input edge, then floods the tagged edges into
**edge loops**: maximal chains of edges connected end-to-end through shared
vertices, where each interior vertex has exactly two tagged edges. A loop is
either **open** (a chain with two distinct endpoints, each a vertex with one
tagged edge) or **closed** (a ring, every vertex with exactly two tagged
edges). Each discovered loop records its ordered vertex sequence (§3.2) and a
cached **centre** (§3.3), used by the alignment (§5) and ordering (§4.3)
heuristics.

A vertex with three or more tagged edges is a branch point and breaks the
flood — the loops on either side of it become separate loops. The operator
makes no attempt to resolve branches; it is the caller's responsibility to
select a clean set of loops.

After discovery the operator validates (§3.1) and groups (§4).

### 3.1 Validation

Three checks gate the operator, each an immediate cancel (a no-op leaving
the mesh unchanged) rather than a partial result:

- **Fewer than two loops.** Bridging needs two loops to span. One loop (or
  none) cancels.
- **`use_pairs` with an odd loop count.** Pair mode bridges loops two at a
  time, so an odd count leaves one loop unpaired — the operator cancels
  rather than silently dropping it.
- **`use_merge` with unequal loop lengths.** The merge mode welds loops
  vertex-for-vertex (§8), which requires every loop to have the same edge
  count. A length mismatch cancels. (Note this is *stricter* than the
  face-building path, which tolerates unequal lengths and pads — §5.5.)

### 3.2 Seed edge and vertex order

Discovery visits the tagged edges in the mesh's edge storage order
([`../BMESH.md`](../BMESH.md) §1, *Storage order*). The order of the `edges`
slot plays no part; the slot only says which edges are tagged. The first tagged
edge not yet claimed by a loop becomes the **seed** of a new loop. Each loop's
seed is therefore its earliest edge in storage order, and the loops enter the
loop list in the storage order of their seeds.

Name the seed's endpoints `s0` and `s1` in the edge's stored order, `verts[0]`
then `verts[1]` ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§4.2). Edge creation stores them in the order the caller passed them. The
vertex list is built by two walks along tagged edges:

1. Start at `s1` and walk away from `s0`, inserting each vertex at the
   front of the list.
2. Start at `s0` and walk away from `s1`, appending each vertex at the
   back.

The finished list crosses the seed edge from `s1` to `s0`. For an open chain,
the head is the endpoint reached from `s1`'s side and the tail is the endpoint
reached from `s0`'s side. Since `s1` always comes before `s0`, the head is
never `s0`: when `s0` is a free end of the chain, it is the tail.

For a closed ring, walk 1 goes all the way round and reaches `s0` last. The
next step would return to `s1`, which closes the ring, and walk 2 adds
nothing. The list starts at `s0`, continues to `s0`'s other neighbour (the one
that is not `s1`), and ends at `s1`. The wrap step from tail to head is the
seed edge, crossed `s1 → s0`.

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
weights of the head and the tail. The centre does not depend on walk
direction or on which vertex a ring starts at. The operator computes every
centre once, right after discovery, and reuses it for the loop ordering (§4.3)
and for every pair the loop takes part in (§5).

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

1. Take the mean of all loop centres (§3.3). The first loop is the one whose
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
so the sign of their dot product is unchanged. If the dot product of the two
projected vectors is negative, B is flipped.

If either projected vector is exactly the zero vector (all three components
zero, no tolerance), the operator compares the unprojected `d` vectors
instead. This happens when a loop runs exactly along `between_loops_dir`, as
with two collinear segments placed end to end.

### 5.2 Loop normals and the facing test

Each loop gets a normal. The rule depends on the path:

- **Closed path.** Each loop's normal is the Newell sum
  ([`../BMESH.md`](../BMESH.md) §11.1.3) of its vertex list in its current
  order, including the tail-to-head pair. It follows the walk direction by
  the right-hand rule, so reversing the list negates it.
- **Open path.** Let `axis = normalize(between_loops_dir)`, or the zero vector
  when `between_loops_dir` is zero. Sum one term per consecutive vertex pair of
  the cyclic list, including tail to head:

  ```rust
  // For each consecutive pair (p_prev, p_curr), tail -> head included:
  let d = p_curr - p_prev;
  acc += d.cross(axis.cross(d));   // equals axis * |d|^2 - d * dot(d, axis)
  ```

  Each term is the axis with its component along that segment removed, scaled
  by `|d|²`. The term is unchanged when `d` is negated, so the sum does not
  depend on the loop's walk direction, and the sum's dot product with `axis`
  is never negative.

Either sum is normalized as in [`../BMESH.md`](../BMESH.md) §11.1.4, which
yields the zero vector when the squared length is at most `1e-35`. If the
length before normalizing is below `1e-10`, the normal's `z` component is then
set to `1`. The result is `(0, 0, 1)` when §11.1.4 produced the zero vector,
and otherwise `(n_x, n_y, 1)`, which is not unit length. This fallback is the
one exception to the sign rule above. An open loop whose every segment,
including tail to head, lies along `axis` has a zero sum and gets `(0, 0, 1)`.
Two 2-vertex chains lying along the z axis, one above the other, both fall
back this way; with `between_loops_dir = (0, 0, −2)` both dot products are
`−2`.

The operator then records `dot_a = normal(A) · between_loops_dir` and
`dot_b = normal(B) · between_loops_dir`, with `between_loops_dir`
unnormalized. These two values are computed once, before any flip in this
section, and §5.3 reuses them. With `eps = 1e-5`:

- **No-depth case.** If `|between_loops_dir|² < eps`, or both `|dot_a| < eps`
  and `|dot_b| < eps`, there is no usable axis between the loops. Two coplanar
  concentric rings fall in this case. The operator only makes the normals
  agree: if `normal(A) · normal(B) < 0`, B is flipped.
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
**expands** it to A's length by inserting repeated vertices — the extra
steps reuse an existing B vertex, so those steps of the band collapse a quad
into a **triangle** (two of its corners coincide; §6.1). This coarse,
triangle-padded band is then refined by the §7 triangulate + beautify pass
so the extra geometry is distributed evenly rather than bunched at the
padding points. (The copy is freed after the pair is bridged; the original
B loop keeps its length for any further pairing, along with any flips §5.1–§5.3
made, §4.3.)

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

- **Open path, general case, neither loop lying along the axis.** When no
  loop takes §5.2's `(0, 0, 1)` fallback, neither §5.2's general test nor
  §5.3's outward test can fire (§5.2, last paragraph). On a mesh with no faces
  the vote does not run, so A keeps the direction it was discovered in
  (§3.2), and §5.1 sets B to match. A loop lying along `between_loops_dir`
  takes the fallback, and then the outward test can flip both loops.
- **Closed path, general case.** §5.2 and §5.3's outward test leave both
  ring normals with a positive dot product with `between_loops_dir`, whatever
  the discovery directions were. Each ring then runs counter-clockwise about
  `between_loops_dir`, and the band faces point out of the tube.
- **No-depth case.** §5.2 makes B agree with A. When the two centres are
  exactly equal, `between_loops_dir` is zero, the outward test sees a zero
  product, and A's discovery direction decides the winding. When the centres
  differ only by rounding, the outward test reads the sign of that rounding.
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

        // Grab loop-customdata sources from the existing faces on the
        // loop edges *before* creating the new face (§6.2).
        let (l_a, l_a_next) = source_loops_on_edge(mesh, v_a, v_a_next);
        let (l_b, l_b_next) = source_loops_on_edge(mesh, v_b, v_b_next);

        let face = if v_b != v_b_next {
            // Normal quad step.
            create_or_reuse_quad(mesh, [v_b, v_b_next, v_a_next, v_a])
        } else {
            // Padding step (§5.5): B vertex repeated -> triangle.
            create_or_reuse_tri(mesh, [v_b, v_a_next, v_a])
        };
        copy_loop_and_face_customdata(mesh, face, l_a, l_a_next, l_b, l_b_next);
        faces.push(face);

        if a_next == loop_a.first() { break; }  // closed: wrapped
        (a, b) = (a_next, b_next);
    }
    faces
}
```

Two structural details:

- **Already-existing face guard.** Before creating each band face the
  operator checks whether a face on exactly those vertices already exists
  (the loops might already be partially bridged, or share geometry). If so
  it reuses that face rather than creating a duplicate.
- **Duplicate-vertex guard.** If the four (or three) corner vertices are not
  all distinct — for instance the two loops share a vertex, so `v_b` equals
  `v_a` or `v_a_next` — the step is skipped (no face), because a face with a
  repeated corner is degenerate. This is a defensive guard for selections
  where the loops touch.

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

The new band faces are not interpolated — each band face borders one edge of
A and one edge of B, and it copies its per-loop customdata **verbatim** from
the loops of the existing faces on those two edges (the four corner loops of
a quad copy from `l_b`, `l_b_next`, `l_a_next`, `l_a` respectively). The
per-face customdata is copied from whichever loop side furnished an example
face (A's edge preferred, else B's). The contract is a copy, not a blend, so
the band faces' UVs / colours pick up the surrounding faces' values along
their shared edges — only pinned where the canonical form captures the
relevant layer kind.

### 6.3 The `edges.out` rung set

The operator reports the band's **rung** edges — the new edges running
between the loops — but not the loop edges (which pre-existed). It computes
this by tagging *every* edge of every band face into `edges.out`, then
walking both loops and **un-tagging** each loop edge. What remains is
exactly the cross edges. The set is order-insensitive; it matters only to a
caller consuming the slot (e.g. to re-select the new geometry).

---

## 7. Mismatched-length refinement

When the two loops have different vertex counts, the §6 band is built with
triangle padding (§5.5/§6.1) bunched wherever the longer loop has extra
edges, which looks lumpy. The operator post-processes the just-built band to
even it out:

1. **Triangulate** every band face (the quads and triangles are all
   triangulated, with face normals computed first so the triangulation is
   well-oriented). This turns the band into a triangle mesh.
2. **Beautify-fill** the triangulated band: the beautify pass rotates
   interior diagonals to improve triangle quality, *restricted* so an edge
   rotation may only connect vertices on the **same** loop side (each loop's
   vertices are tagged with which side they came from, and the beautify
   restriction honours that tag). This redistributes the triangulation so
   the extra geometry from the longer loop is spread evenly across the band
   rather than concentrated at the padding points.

The refinement runs only on the unequal-length path; equal-length bridges
emit clean quads (§6) and skip it. Both the triangulate and beautify faces
are folded into `faces.out`, and their edges into `edges.out`. The
refinement is delegated to the **triangulate** and **beautify-fill**
operators ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
covers the triangulate kernel and the beautify diagonal-swap pass).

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
merge_factor)`) and its vertex customdata is blended from A by the same
fraction, so the merged loop sits at the chosen point between the two inputs.
The accumulated vertex→vertex map is then handed to the **weld-verts**
operator ([`WELD_VERTS.md`](WELD_VERTS.md)), which removes the A vertices,
rewires their incident edges and faces onto the surviving B vertices, and
cleans up any edges or faces that collapse.

The merge mode therefore *removes* the A loop entirely — element counts go
down, not up — and produces no `faces.out` / `edges.out` (no band geometry
is created). It is the "zip two loops shut" operation, the inverse in spirit
of a band-building bridge. Because it requires equal loop lengths (§3.1) it
has no padding or refinement path.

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
  then refined (§7). Pins the triangulate + beautify refinement path. The
  exact triangulation is governed by the beautify heuristic, so the parity
  pin is the *topology after refinement* (face/edge counts and incidence),
  not a specific diagonal.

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
per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md). The observable
contract:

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
  verbatim from the bordering existing faces (§6.2); merge-path vertex
  customdata is blended by `merge_factor` — both only pinned where the
  canonical form captures the relevant layer kind.
- **Refinement topology** — for the mismatched-length path, the triangulated
  + beautified band's topology is observable; the specific interior
  diagonals follow the beautify heuristic
  ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)),
  which both implementations must share to match.

What is **not** observable and must not be asserted: the iteration order of
`faces.out` / `edges.out`, the exact element indices of the new geometry,
and — on the mismatched-length path — any choice the beautify pass leaves
genuinely tied (a symmetric band may admit several equally-optimal
diagonals, and the tie-break is not part of the contract).

---

## 11. Complexity

For a loop pair of lengths `k` (longer) and `m`:

- Loop discovery: O(selected edges) — one flood.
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
  is the engine under the §7 refinement. Bridge-loops shares the beautify
  diagonal-swap heuristic, here restricted to same-loop-side diagonals.

- **Extrude** ([`EXTRUDE.md`](EXTRUDE.md)) builds side walls between a
  selection and its duplicate; bridge-loops builds a band between two
  *independent* loops the caller supplies. Both produce a quad band, but
  extrude generates the second loop (the duplicate), while bridge takes both
  as input.
