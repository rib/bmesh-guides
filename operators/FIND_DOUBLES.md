# Find Doubles

This document describes the **find-doubles** operation: the spatial
*dedup-map builder* that sits in front of weld-verts
([`WELD_VERTS.md`](WELD_VERTS.md)). Given a set of input verts, find-doubles
discovers which of them are close enough together (within a distance
threshold) to be considered the "same" point, picks one survivor per cluster,
and produces a **map** from each non-survivor onto its chosen survivor. It does
**not** touch topology: no vert is removed, no edge or face is rewritten. Its
whole output is the map.

That map is exactly the `targetmap` weld-verts consumes
([`WELD_VERTS.md`](WELD_VERTS.md) §1): each map entry `(v_src → v_tar)` says
"`v_src` is a duplicate of `v_tar`". The two operators compose to form
**remove-doubles**: remove-doubles is find-doubles immediately followed by a
weld-verts on the resulting map. Splitting the two apart lets a caller inspect,
edit, or augment the dedup decision before any geometry is destroyed — the
editor's "merge by distance", for instance, builds the map once and can weld it
later, and other tools (mirror, symmetrize) merge a find-doubles map with their
own seam map before a single combined weld.

Find-doubles makes **no topological decision of its own** about *how* to merge —
that is weld-verts' job. Its only decisions are geometric (which verts are
within `dist` of each other) and a choice (which vert of a cluster is the
survivor). Everything about how the merge then plays out — collapsed edges,
reaped faces, duplicate faces — is inherited from weld-verts and is not the
concern of this document.

In the operator taxonomy find-doubles is a pure **query / analysis** operator:
it reads positions and (in one mode) connectivity, and writes only an output
map slot. The input mesh is unchanged on return.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | vert set | (required) | The candidate verts to dedup. Only these verts are considered; a vert outside this set is never a source and never a target, even if it sits exactly on top of an input vert. A vert can be listed more than once, and each copy counts (§6.1). |
| `keep_verts` | vert set | empty | A subset of "protected" verts that may be chosen as survivors but are **never** mapped away. A keep-vert always maps to itself (so it can absorb others) and is never the *key* of a map entry, even if `verts` lists it twice. See §5. |
| `dist` | float | (required) | The merge distance. Comparisons are made on squared distance against `dist²` to avoid the square root. The boundary depends on the mode: the spatial pass merges a vert at exactly `dist` (`<= dist²`, §3.1), and the connected pass does not (`< dist²`, §4.1). The connected pass uses `dist²` only, so the sign of `dist` has no effect there. In the spatial pass a negative `dist` merges nothing, except where rounding hides it (§3.1). |
| `use_connected` | bool | `false` | When clear, proximity is judged purely spatially over all input verts (the §3 k-d tree pass). When set, two verts merge only if they are within `dist` **and** reachable from one another along the mesh's incidence — both across incident edges *and* across the non-edge-adjacent corners of incident n-gon faces — with every step staying within `dist` of the cluster origin (the §4 connected pass). |

The operator emits one output slot:

- `targetmap.out` — a **mapping** slot (vert → vert, the `MAP_ELEM` map kind,
  [`../BMESH.md`](../BMESH.md) §8 on the operator system and slots). Each entry `(v_src → v_tar)`
  records that `v_src` should weld onto `v_tar`. A survivor or an unmatched vert
  has no key in the map, unless `verts` lists it more than once (§6.1). See §6 for
  the exact emission rule.

What is deliberately *not* here, by contrast with weld-verts: no
`use_centroid` (find-doubles never moves a vert; survivor position is whatever
the chosen survivor already had — though see §4.4 on how the survivor is
*selected* using a centroid), and no topology-output buffer (nothing is
deleted or rebuilt).

---

## 2. The structural picture

Find-doubles partitions the input verts into **clusters** of mutually-close
verts, picks one **survivor** per cluster, and maps the rest of the cluster
onto that survivor. The output is the set of (non-survivor → survivor) arrows.

```
   input verts (positions shown), dist large enough to group the
   three-point cluster on the left but not reach the lone vert on the right:

        a               cluster {a, b, c}: survivor s picked by §4.4,
        |  \            the other two map onto it.
        b   c                 .                        d
                              (lone vert d: no neighbour within dist,
                               so it is NOT a key and NOT mapped)

   targetmap.out (suppose s = b is chosen survivor):
        a -> b
        c -> b
        (b: survivor, omitted)
        (d: unmatched, omitted)
```

The map has **one entry per non-survivor**. A cluster of `k` verts contributes
`k − 1` entries (every member except the survivor). A singleton "cluster" — a
vert with no neighbour within `dist` — contributes **zero** entries. Treating
every input vert as belonging to exactly one cluster (singletons included, each
its own one-member cluster with itself as the survivor), each cluster emits
"all members but its survivor," so the total map size is
`(input verts) − (number of clusters)` — exactly the number of verts that get
welded away.

If `verts` lists no vert twice, the map is flat: no survivor is a key, and every value is a
vert that stays. Weld-verts does not follow chains ([`WELD_VERTS.md`](WELD_VERTS.md) §7), so
each cluster then ends at its survivor. A vert listed twice breaks this. It can map onto
itself, or onto a vert that maps onto a third, and the map has to be passed on that way. §6.1
gives each case. The count above is then of copies, not of verts.

---

## 3. The spatial pass (`use_connected = false`)

The default mode judges proximity purely on position, ignoring connectivity. A
vert in one corner of the mesh can merge with a vert in another corner if their
positions are within `dist`. This is the "merge by distance" behaviour: snap
together anything that coincides geometrically, regardless of whether the verts
were ever connected.

### 3.1 The search tree

The pass looks verts up in a 3D search tree (a k-d tree). The order of the points in the
tree decides which vert each search starts from, and so which vert survives and which
cluster takes a vert that two could claim. An implementation has to build the same tree and
walk it in the same order. All arithmetic is `f32`, without fused multiply-add.

**Building it.** Make a list of points, one for each input vert in input order. Each holds
the vert's position and its index in the input. To arrange a list on an axis, starting with
the whole list and `x`:

1. Reorder the list with `select_middle` from
   [`BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §7.3, by the
   coordinate on the axis. The point at position `len / 2` (rounded down) is the node.
2. Arrange the points before it, the low subtree, and the points after it, the high
   subtree, each on the next axis. `x` is followed by `y`, `y` by `z` and `z` by `x`.

An empty list is left alone. A list of one point is a node on `x`, at whatever depth it is.
The tree needs no links, because the node of any subtree is at
the middle of its part of the list.

The arranged list is also the **search order** of §3.3 and §3.4: the low subtree, then the
node, then the high subtree, at every level. While no two compared coordinates are equal,
the search order depends on the positions only, whatever order the verts are given in. The
input order matters where coordinates are equal, because `select_middle` moves equal points.
If the input is two verts that differ only in `z`, the second is searched first.

**Searching it.** A search has a centre, which is the position of one of the points. At each
node, starting at the root, let `s` be the node's coordinate and `c` the centre's on the
node's axis:

1. If `c + dist < s`, search the low subtree only. The node is not tested.
2. Otherwise, if `c - dist > s`, search the high subtree only. The node is not tested.
3. Otherwise test the node. It is found if its squared distance to the centre is
   `<= dist * dist`. Then search the high subtree, and after it the low one.

The points are found in the order of these steps: a node, then its high subtree, then its
low one. This is not the search order above. It matters only for the rounding of the sum in
§4.4.

A vert at exactly `dist` is found, unlike in the connected pass (§4.1).

**What a search skips.** Steps 1 and 2 can skip a point that the test in step 3 would
accept, for two reasons:

- The sums are rounded. This matters where the difference of two coordinates is not exact in
  `f32`: one is small next to `dist`, or they have opposite signs.
- The squares leave the range of `f32`. With `dist` below about 2.6e-23, `dist * dist` is 0,
  and so is the squared distance of points that are further apart than `dist` but as close as
  that. With `dist` above about 1.8e19, `dist * dist` is infinite and step 3 accepts every
  distance that is not NaN. Steps 1 and 2 still compare with `dist` itself, but only on the
  axes of the nodes on the way.

Two results of the rounding:

- Reach can be one-sided. Take `dist` 1, vert 0 at `(-1, 0, 0)` and vert 1 at
  `(2e-8, 0, 0)`. From vert 0, `c + dist` is 0, which is below 2e-8, so step 1 skips vert 1.
  From vert 1, `c - dist` rounds to -1, so vert 0 is tested. The squared distance rounds to
  1, and it is found.
- The axis of a single point shows. Take `dist` 1, vert 0 at `(-4.4703484e-8, 0, 0)`, vert 1
  at `(1, 0, 0)` and vert 2 at `(-5, 0, 0)`. Vert 0 is the root and 1 its high subtree. From
  vert 0, `c + dist` rounds to a value just below 1, so vert 1 is skipped on `x`. On `y`, the
  axis of its depth, it would be found.

**When a search misses its own centre.** With finite positions and a `dist` that is not
negative, a search always finds its own centre. It can miss it in these cases:

- The centre has an infinite or NaN coordinate. Its distance to itself is NaN, which is not
  `<= dist * dist`. If the coordinate is infinite and `dist * dist` overflows to infinity, it
  still finds other verts.
- Another vert has a NaN coordinate. No comparison with NaN is true, so `select_middle` can
  leave points on the wrong side of a node, and steps 1 and 2 then skip them. The node with
  the NaN skips nothing itself and is never found.
- `dist` is negative. Its sign is not checked. Step 1 or 2 applies at a node unless `dist` is
  lost in rounding, that is, unless `c + dist` and `c - dist` both round to `s`. Step 3 then
  compares with `dist * dist`, which is not negative. So two verts at `(1, 1, 1)` merge with
  `dist` -1e-9, and two at the origin do not.

### 3.2 The per-vert target

The pass fills an array `target`, indexed like the input. A slot holds one of:

- `-1`: empty. A later search or flood can still claim the vert.
- The vert's own index: it is a keep-vert, the survivor of a cluster, or a lone vert that
  was closed by its own search (§3.4). Nothing claims it any more.
- Another index: the vert maps onto that one.

Once a slot is filled, §3.4 never changes it. The connected pass uses the same array and
never changes a filled slot, but it leaves the slot of a lone vert empty (§4.1).

### 3.3 Keep-verts take what they reach

Each `keep_verts` member that is in the input gets its own index in its slot. Then a search
around each of them claims every vert found that is not itself a keep-vert:

- A vert within reach of several keep-verts maps onto the nearest of them.
- If two are equally near by squared distance, it maps onto the one with the lower index.

The order of these searches makes no difference. No centre is computed here, and a claimed
vert claims nothing in turn.

### 3.4 Clusters of the remaining verts

Go through the verts in search order (§3.1). Skip a vert whose slot is filled. Any other is
the **start** of a cluster:

1. Search around it, and list every vert found whose slot is empty, in the order found. The
   start is one of them unless the search missed it (§3.1).
2. If the list is empty, go on to the next vert. The slot of this one stays empty.
3. Add the start to the end of the list, whether or not it is there already.
4. Choose the survivor from the list by §4.4, and write its index to the slot of every vert
   in the list. The start is always in it, so its slot is always filled here.

A start that finds only itself goes through steps 3 and 4 too. It is its own survivor, and
its filled slot keeps later starts from claiming it. This matters where reach is one-sided:
in the first example of §3.1, vert 0 is searched first and finds only itself. Vert 1 then
reaches it, but 0 is taken, and the map is empty.

A vert within reach of two starts goes to the one that comes first in search order, however
near the other is. Reach is measured from the start only. Two members can be up to twice
`dist` apart, and a vert that is within `dist` of the survivor but not of the start stays
out.

```
   along x, dist = 1:

      1 ------- 2 --------- 0
      0        0.75        1.6

   The search order is 1, 2, 0. Vert 1 starts, finds 2 and claims it. Vert 2 is skipped.
   Vert 0 finds 2 and itself, but 2 is taken, so 0 stays alone. The map is { 2 -> 1 }.
```

---

## 4. The connected pass (`use_connected = true`)

The connected mode adds a topological constraint: two verts merge only if they
are close **and** linked through a path of close verts along mesh edges. This is
the mode "limit by connected geometry" uses — it prevents a fold that brings two
unrelated sheets within `dist` of each other from being welded, because the two
sheets are not edge-connected through the near region.

### 4.1 The flood from each unclaimed vert

Go through the input verts in order. Skip a vert that maps onto another. Any other vert `i`,
whether its slot is empty or holds its own index, is a **seed**. Flood from it:

1. Take `i`'s position as the cluster origin. Leave its slot as it is.
2. Push `i` onto a work stack.
3. While the stack is not empty, pop a vert `c` and go through its candidate neighbours (the
   two stepping modes below). Claim a candidate `o` if it is an input vert, its slot is empty
   and its squared distance to the origin is `< dist * dist`: set `target[o] = i` and push
   `o`. The test is strict, unlike the spatial pass's `<=` (§3.1). If the input lists `o`
   more than once, its slot here is that of the first copy (§6.1).

**The seed's own slot** is filled only when the flood claims the seed itself. The seed is a
candidate like any other vert, at distance 0:

- A seed that claims another vert always gets its slot filled. The first vert it claims is a
  neighbour, and when that one is popped, the seed is a candidate of it. The seed is then a
  survivor that nothing can claim.
- A seed that claims nothing usually keeps an empty slot, and a later flood can claim it.
- The exception is a seed that a face of more than three sides visits twice. From one of its
  corners the other is a candidate, so the seed claims itself. It then has a filled slot and
  no cluster, and no later flood can claim it.

A flood can therefore claim any vert with an empty slot, seeds before it in the input
included, and it goes on through them. It neither claims nor passes through a vert whose
slot is filled or that is not in the input.

[![Wires 0–2 and 1–2 meet at vertex 2, outside the unit circle around 0 above and inside the unit circle around 1 below.](../assets/illustrations/find-doubles-open-seed-light.webp)](../assets/illustrations/find-doubles-open-seed-light.webp)

*Each candidate must lie strictly inside the seed’s unit circle.
Vertex 1 lies inside the first circle, but no edge joins 0 to 1.
The only neighbour of 0 is 2, outside the circle, so 0 stays open.
Seed 1 claims 2. From 2 it claims both 0 and itself, measuring
both distances from 1. The map `{0 → 1, 2 → 1}` omits survivor 1
as a key. The mesh stays unchanged.*

<details markdown>
<summary>Text diagram</summary>

```
   dist = 1, wire edges 0-2 and 1-2:

          2 (0.6, 0.9)          0 to 2 is 1.08, 1 to 2 is 0.95, 0 to 1 is 0.9
         / \
        0   1
     (0, 0) (0.9, 0)

   Seed 0: its only neighbour, 2, is too far. It claims nothing and its slot stays empty.
   Seed 1: claims 2. From 2 the candidates are 0, which is within dist of 1 and open, and
   1 itself. Both are claimed. The map is { 0 -> 1, 2 -> 1 }.
```

</details>

The order within a flood makes no difference to the map. A flood claims every vert that it
can reach from the seed through open input verts within `dist` of the origin, whichever it
visits first. The order of the seeds does matter.

The candidate neighbours of a stepping vert `c` come from **two** stepping
modes, both consulted:

- **Edge step.** Every vert across an edge incident to `c` — that is, the disk
  of `c` ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.1 on the
  disk cycle). This is the obvious "walk along the mesh's wireframe" step.
- **Face-corner step.** For each face incident to `c`, if that face has **more
  than three sides** (`f.len > 3`), every *other* corner of the face that is
  **not** edge-adjacent to `c` is also a candidate. On a triangle every other
  corner is already an edge-neighbour, so the face-corner step adds nothing
  there and is skipped; on a quad or larger n-gon it reaches the corner(s)
  "across the interior" of the face, which no edge connects directly to `c`.
  If the face visits `c` more than once, do this from each of its corners,
  leaving out only that corner and the two beside it. The other corners of `c`
  are then candidates.

The face-corner step is what lets the flood claim a vert that sits at the *far*
corner of a shared n-gon. Two verts that are diagonally opposite across one
quad — never joined by an edge — are still candidates for one another through
their common face, and merge if within `dist` of the origin. The flood
continues until no reachable candidate (by either step) is close enough. Every
vert it claims is mapped onto `i` (the seed becomes the survivor — see §4.4 on
why the seed is the natural survivor in this mode).

### 4.2 Distance is measured to the cluster origin, not the stepping vert

The proximity test compares each candidate against the **origin** `co` (the
seed vert's position), not against the vert currently being stepped from. This
keeps a cluster from "creeping": a chain of verts each within `dist` of its
neighbour but drifting steadily away from the seed does **not** all collapse
into one cluster — only verts within `dist` of the *seed* join. A chain longer
than `dist` end-to-end therefore breaks into multiple clusters, one seeded at
each point where the running distance from the previous seed first exceeds
`dist`.

```
   verts a-b-c-d along an edge chain, each consecutive pair within dist
   but a..d spanning more than dist. use_connected flood seeded at a:

      a --- b --- c --- d
      |<--- dist --->|
      origin = a; b and c are strictly within dist of a and join; d is NOT within
      dist of a, so d does not join a's cluster. d later seeds its own.

   Result: cluster {a, b, c} with survivor a, and singleton {d}.
   targetmap: b -> a, c -> a.   (d unmatched, omitted.)
```

The spatial pass also measures from the start of a cluster (§3.4), but it takes the starts
in the order of the tree instead of the input, and lets a central member survive. The two
modes can therefore give different maps for the same input and `dist`.

### 4.3 The connectivity guard

The flood steps only along the mesh's incidence — across incident edges and
across the non-edge-adjacent corners of incident n-gon faces (§4.1). So two
input verts that are within `dist` but share **no** incidence path of close
verts — neither an edge-path nor a common face — are not merged in this mode.
The guard is about *shared incidence*, not strictly *shared edges*: a vert
reachable only as the far corner of a common quad or larger n-gon **does**
merge (via the face-corner step), even though no edge directly joins the two.
What stays excluded is a vert that is close in space but genuinely
disconnected — sharing neither an edge nor a face with the cluster.

A vert with no incident edges *and* no incident face (a fully isolated input
vert) claims nothing and no flood reaches it, so it contributes no map entry.
This is the connectivity guard that distinguishes §4 from §3, where an isolated
vert can still merge with a coincident neighbour by pure proximity.

### 4.4 Choosing the survivor of a cluster

In the **connected mode** the survivor is the seed of the flood (§4.1). It need not be the
member with the lowest index, because a flood can claim an earlier seed.

In the **spatial mode** it is the member closest to the cluster's centre, where the start
counts twice:

1. If the list of §3.4 has two entries, the survivor is the one with the lower index, and no
   centre is computed. Normally the two are the start and itself, which makes a lone vert its
   own survivor. They are different verts only if the search missed the start and found
   exactly one other. A start that finds itself and one other gives three entries.
2. Otherwise add up the positions of the entries in list order, from zero, and divide each
   component by the number of entries. The start is normally there twice, so it counts twice.
3. The survivor is the entry with the smallest squared distance to that point. Among equal
   distances, the lowest index wins.

NaN distances make the order of the comparison matter. The start is the best at first, and
each vert found is compared with the best in the order of the list. It takes over if it is
closer, if it is equally close with a lower index, or if either distance is NaN.

The survivor keeps its own position. The centre only selects it.

For a **pair** the centre is one third of the way from the start to the other vert, so the
start survives. That is the vert that comes first in the search order, whichever index it
has. There are two exceptions. Verts at the same position are equally far from the centre,
and the lower index survives. The same can happen when two verts are only a few units in the
last place apart, where rounding decides the distances.

In a **larger cluster** the second count pulls the centre towards the start. Take `dist` 0.6
and a triangle with vert 0 at `(0.5, 0, 0)`, vert 1 at `(0.25, 0.35, 0)` and vert 2 at the
origin. Vert 2 has the lowest `x` and is the start. The centre is `(0.1875, 0.0875, 0)`,
which is 0.21 from vert 2 and 0.27 from vert 1, so vert 2 survives. The plain average,
`(0.25, 0.117, 0)`, would be closest to vert 1.

**Worked example: a pair.** Five verts, with `dist` 0.01 and no keep-verts. Only 0 and 2 are
in reach of each other:

| Vert | `x` | `y` | `z` |
|---|---|---|---|
| 0 | -2.6120768 | -3.6108599 | -3.1296902 |
| 1 | 1.3928604 | -3.4960785 | -1.151474 |
| 2 | -2.6127167 | -3.614334 | -3.132866 |
| 3 | 1.65242 | -3.3159256 | 0.9512787 |
| 4 | -1.5601273 | -3.050827 | 2.121811 |

1. By `x` the verts are 2, 0, 4, 1, 3. The middle one, 4, is the root. The low subtree holds
   0 and 2, and the high one 1 and 3.
2. The subtrees are split on `y`. Position `len / 2` of two points is the second, so the one
   with the higher `y` is the node and the other is its low subtree. That puts 2 before 0,
   and 1 before 3.
3. The search order is 2, 0, 4, 1, 3. Vert 2 is the start of the pair, and the map is
   `{ 0 -> 2 }`.

With the positions of 0 and 2 exchanged, the search order is 0, 2, 4, 1, 3 and the map is
`{ 2 -> 0 }`. The survivor is at the same position as before.

Other verts affect the choice even when they are out of reach, because they change the axis
that separates the pair. Put vert 0 at `(0, 0.1, 0)` and vert 1 at `(0.1, 0, 0)`, with
`dist` 0.5. With a third vert at `(5, 1, 0)`, the root is vert 1 and `x` puts vert 0 first,
so 0 survives. Add a fourth at `(6, 3, 0)`: the root is now vert 2, the pair is split on
`y`, and vert 1 survives.

---

## 5. The `keep_verts` set

`keep_verts` is the "anchor" set: verts that may collect duplicates but must
never be welded away. The editor uses it so that, when merging a new piece onto
an existing model, the existing model's verts are the ones that survive.

Each keep-vert's slot is set to its own index before any search, and no step changes such a
slot. If the input lists the vert twice, this goes for both copies:

- **A keep-vert is never a key.** The emission rule of §6 skips a slot that holds its own
  index.
- **In the spatial mode, every other vert within `dist` of a keep-vert maps onto the
  nearest one** (§3.3). This is settled before the first cluster is formed, so it does not
  depend on which vert would have started one. A vert that is near such a claimed vert, but
  not near the keep-vert, is not drawn in. It can still join a cluster of the verts left
  over (§3.4), where the rule of §4.4 applies as usual.
- **In the connected mode** a keep-vert is a seed like any other, in its place in the input
  order (§4.1). It does not go first and nearness does not count. As its slot is filled, the
  floods of other seeds neither claim it nor pass through it.

In the connected mode an ordinary vert beside a keep-vert can miss it. Take three verts in a
chain of wire edges, all within `dist` of each other, with the last one kept. Vert 0 claims
vert 1 and is then closed, and the keep-vert claims nothing: the map is `{ 1 -> 0 }`. With
only one ordinary vert before the keep-vert, that vert claims nothing, stays open, and maps
onto the keep-vert.

For the spatial mode, take the row in §3.4 with vert 1 as the keep-vert. Vert 2 maps onto 1.
Vert 0 is in reach of 2 only and stays.

### 5.1 Two keep-verts in one cluster

Two keep-verts within `dist` of each other both survive, and neither maps onto the other.

---

## 6. Emitting the map (the self-mapping omission rule)

After the array `target` is fully populated, walk it once and emit the output
map. For each input vert `i` with mesh handle `v_i`:

- If `target[i] == -1`, no cluster claimed the vert, and its own search found
  nothing (§3.4, step 2) or its own flood claimed nothing (§4.1). Emit nothing.
- If `target[i] == i`, the vert is a keep-vert, the survivor of a cluster or a
  lone vert. Emit nothing. Others may map onto it, but it has no arrow of its
  own.
- Otherwise (`target[i]` is some other index `j`) — emit the map entry
  `v_i → verts[j]`: vert `i` welds onto survivor `j`.

```
   target array after the spatial pass (input order a, b, c, d; survivor = b):
      a: 1   (-> b)        emit  a -> b
      b: 1   (== own idx)  emit  nothing (survivor)
      c: 1   (-> b)        emit  c -> b
      d: 3   (== own idx)  emit  nothing (lone)

   targetmap.out = { a -> b, c -> b }
```

A survivor is told by its absence as a key. Do not write a `v → v` entry for it: weld-verts
deletes every key, so it would delete the survivor too ([`WELD_VERTS.md`](WELD_VERTS.md) §7).

The rule compares indices, not verts. If the input lists a vert twice, the slot of one copy
can hold the index of the other, and the entry emitted for it is `v → v`. Emit it. BMesh
does, and the weld then deletes the vert.

If clustering found no duplicates at all (every slot is `-1` or holds its own
index), the map is empty. An empty map welded by
weld-verts is a no-op ([`WELD_VERTS.md`](WELD_VERTS.md) §7), so remove-doubles
on an input with nothing within `dist` leaves the mesh unchanged.

### 6.1 A vert listed more than once

Nothing removes repeats from `verts`. Each copy has an index and a slot of its own. The
examples use verts `a`, `b`, `c` and `d` at `x` = 0, 0.5, 1 and 1.5, with `y` and `z` 0. Edges
join each to the next, and `dist` is 0.75, so each reaches only the ones beside it.

**In the spatial mode** every copy is a point of the tree, all at one place. A search
normally finds them together, and each counts in the centre of §4.4:

| The vert | Example | Map | After the weld |
|---|---|---|---|
| survives a cluster | `[a, a, b]`, `[a, b, a]` | `a → a`, `b → a` | `a` and `b` are both deleted |
| has no other vert in reach | `[b, b]` | `b → b` | `b` is deleted |
| is merged onto another | `[a, b, b]` | `b → a` twice | as for `[a, b]` |
| is a keep-vert | `[a, a, b]`, keeping `a` | `b → a` | as for `[a, b]` |

In the first two rows the survivor is the copy with the lowest index, and every other copy
maps onto it. The copies can also decide which vert survives. In `[b, b, a]` the search starts
from `a`, which counts twice for that, and `b` counts twice by its copies. Both are equally
far from the centre, so the lower index wins and the map is `a → b`, `b → b`. The start
matters: with the same row along `-x`, `[a, b, b]` starts from `b` and gives `a → b`, `b → b`.

**Copies in different clusters.** Rounding can skip one copy and not another, because
they are different nodes of the tree (§3.1). The copies can then go to different clusters,
and the map holds two entries with one key and different values. One copy can also survive its
cluster while the other is merged elsewhere, which makes a chain. Find-doubles emits both
entries. The weld uses one of them, in remove-doubles and for any other map in which a key has
several values ([`WELD_VERTS.md`](WELD_VERTS.md) §1.1). It is chosen as follows:

- Go through the entries in the order in which they are put into the weld's map. In
  remove-doubles that is the input order of their keys. Keep the values of each key in a list,
  and put each new value at the front.
- After entry 4, 9, 13, 28, 51, 99, 193, 391, 774, 1540, 3075, 6157, 12309, 24579, 49153, 98326,
  196611, 393232, 786438, 1572877, 3145740, 6291463, 12582945, 25165851, 50331660 or 100663318
  has been put in, reverse every list. Entries are counted from 1, and every one counts,
  whatever its key.
- When all are in, the front value is used.

So of two entries the later one is used, unless an odd number of these counts lie between its
own number and the size of the map, both included. Take entries 3 and 4 with one key. In a map
of 4 to 8 entries the value of entry 3 is used, in one of 9 to 12 that of entry 4, and in one of
13 to 27 that of entry 3 again.

If the output of find-doubles goes to a separate weld instead, the choice is not fixed. BMesh
then copies the entries into the weld's map in an order that depends on memory addresses.

**In the connected mode** a flood can claim only the first copy of a vert. The slot of a later
copy stays empty, unless the vert is a keep-vert. So no vert maps onto itself, and none has two
arrows:

- `[a, a, b]` and `[a, b, a]` give `b → a`, as `[a, b]` does.
- `[b, b]` gives nothing, even if a face visits `b` twice. The flood then claims the first
  copy, which is the seed.

A later copy is still a seed, in its own place in the input, even if the first copy has been
merged. From there it claims what it reaches and the earlier floods did not. Those verts map
onto one that is itself a key, and the map is a chain:

- `[a, b, b, c]` and `[a, b, c, b]` give `b → a`, `c → b`. The flood from `a` does not reach
  `c`. The weld deletes `b` and `c`, and any face that had a corner at `c`
  ([`WELD_VERTS.md`](WELD_VERTS.md) §7).
- In `[a, b, d, b, c]`, `d` is a seed before the second `b` and claims `c` first. The map is
  `b → a`, `c → d`.

---

## 7. Edge cases

Cases worth calling out:

- **No verts within `dist`.** No slot holds the index of another vert; the map is empty; the mesh
  (when this feeds remove-doubles) is unchanged.

- **Exactly coincident verts.** Their squared distance is 0, so the spatial mode merges them
  for any `dist` that is not negative. The connected mode merges them only for a `dist` whose
  square is above 0, and only if they are linked (§4.3): by an edge, by a face of more than
  three sides, or through other verts that the same flood claims. The copies that an import
  leaves on a seam are usually not linked, so only the spatial mode removes them.

- **The `dist = 0` boundary is mode-dependent.** At `dist = 0` the threshold is
  `dist² = 0`, and the spatial / connected boundary conventions (§3.1, §4.1)
  diverge: even exactly coincident verts (squared distance `0`) satisfy the
  spatial pass's non-strict `0 ≤ 0` but **fail** the connected pass's strict
  `0 < 0`. So with `dist = 0`, the spatial mode still removes exact duplicates,
  whereas the connected mode merges nothing and the map is empty. A small
  positive `dist` lets the connected mode merge coincident verts that are linked.

- **A chain longer than `dist`.** It breaks into several clusters in both modes, because
  distance is measured from the start (§3.4) or the seed (§4.2). The clusters can differ:
  the spatial mode takes the starts in search order, and the connected mode in input order.

- **A vert close to two different clusters.** The first cluster to reach it claims it: the
  order is that of §3.4 in the spatial mode and of §4.1 in the connected mode. A keep-vert
  in the spatial mode is the exception (§3.3).

- **Keep-vert with no nearby ordinary verts.** Pre-seeded as its own survivor,
  reached by no cluster, emitted as nothing. A no-op for that vert.

- **Two keep-verts within `dist`.** Both survive; neither maps onto the other
  (§5.1).

- **Isolated input vert (no incident edges and no incident face).** In spatial
  mode it can still merge with a coincident neighbour (proximity ignores
  connectivity). In connected mode it merges with nothing, because it has
  neither an edge nor a face to step across (§4.3).

- **Vert outside the input set sitting on an input vert.** Ignored — only
  `verts` members are considered. The coincident outsider neither merges nor is
  merged onto. (Remove-doubles' caller is responsible for putting every vert it
  wants deduped into the input set.)

- **A survivor is not a key.** It is left out of the map (§6). Only a vert that the input
  lists more than once can map onto itself (§6.1).

- **Find-doubles never modifies topology.** On return the mesh is bit-for-bit
  the same; only the output map slot is populated. Any visible change happens
  later, when weld-verts consumes the map.

---

## 8. Implementation pseudocode

```rust
fn find_doubles(mesh: &Mesh, params: FindDoublesParams) -> TargetMap {
    let verts = &params.verts;            // input verts, fixed order
    let n = verts.len();

    // target[i] in { -1, i, j }: see §3.2.
    let mut target = vec![-1isize; n];

    // §3.3 / §5 — pre-seed keep-verts as their own survivors.
    let has_keep = !params.keep_verts.is_empty();
    if has_keep {
        for i in 0..n {
            if params.keep_verts.contains(verts[i]) {
                target[i] = i as isize;
            }
        }
    }

    if params.use_connected {
        let dist_sq = params.dist * params.dist;
        // §4 — connected flood, distance measured to the seed origin with a
        // STRICT test (`< dist_sq`), unlike the spatial pass's `<= dist_sq`.
        // Only the square of `dist` is used, so its sign has no effect.
        // Vert handle -> input index, that of the first copy of a repeated vert (§6.1).
        let index_of = build_vert_to_index(verts);
        let mut stack: Vec<usize> = Vec::new();
        for i in 0..n {
            if target[i] != -1 && target[i] != i as isize {
                continue; // already claimed by an earlier flood
            }
            // An empty slot stays empty until a flood claims `i`, its own included.
            let origin = position(mesh, verts[i]);
            stack.push(i);
            while let Some(c) = stack.pop() {
                // Candidates come from BOTH stepping modes (§4.1): the verts
                // across incident edges, and — for incident faces with more
                // than three sides — that face's corners across from each
                // corner of `c`. `i` itself can be a candidate.
                let mut try_claim = |o| {
                    let Some(oi) = index_of.get(o) else { return };
                    if target[oi] != -1 {
                        return; // claimed (incl. pre-seeded keep)
                    }
                    if len_sq(position(mesh, o), origin) < dist_sq {
                        target[oi] = i as isize;
                        stack.push(oi);
                    }
                };
                // Edge step.
                for e in disk_edges(mesh, verts[c]) {
                    try_claim(other_vert(mesh, e, verts[c]));
                }
                // Face-corner step (n-gons only; triangles add nothing).
                for f in incident_faces(mesh, verts[c]) {
                    let ring = face_verts(mesh, f); // one entry for each corner
                    let sides = ring.len();
                    if sides <= 3 {
                        continue;
                    }
                    for corner in (0..sides).filter(|&at| ring[at] == verts[c]) {
                        // Leaves out `corner` and the corners before and after it.
                        for step in 2..=sides - 2 {
                            try_claim(ring[(corner + step) % sides]);
                        }
                    }
                }
            }
        }
    } else {
        cluster_by_distance(mesh, verts, params.dist, &mut target); // §3, below
    }

    // §6 — emit the sparse map: skip -1 and self-index (survivor or lone).
    let mut map = TargetMap::new();
    for i in 0..n {
        let t = target[i];
        if t == -1 || t == i as isize {
            continue;
        }
        // v_src -> v_tar. Keep an entry whose key is there already, or is the value (§6.1).
        map.insert(verts[i], verts[t as usize]);
    }
    map
}
```

The spatial pass, with the tree of §3.1. `next_axis` goes from `x` to `y` to `z` to `x`.
`select_middle` is the function of
[`BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §7.3, used here over
this 3D `Point`:

```rust
#[derive(Clone, Copy)]
struct Point {
    at: Vec3,
    index: usize, // in the input
}

/// Put the list in search order.
fn arrange(points: &mut [Point], axis: Axis) {
    if points.is_empty() {
        return;
    }
    select_middle(points, |point| point.at[axis]);
    let middle = points.len() / 2;
    arrange(&mut points[..middle], next_axis(axis));
    arrange(&mut points[middle + 1..], next_axis(axis));
}

/// Call `found` with each point within `dist` of `centre` and its squared distance.
fn search(
    points: &[Point],
    axis: Axis,
    centre: Vec3,
    dist: f32,
    found: &mut impl FnMut(usize, f32),
) {
    if points.is_empty() {
        return;
    }
    // A single point is on `x`.
    let axis = if points.len() == 1 { Axis::X } else { axis };
    let middle = points.len() / 2;
    let node = &points[middle];
    let (low, high) = (&points[..middle], &points[middle + 1..]);
    if centre[axis] + dist < node.at[axis] {
        search(low, next_axis(axis), centre, dist, found);
    } else if centre[axis] - dist > node.at[axis] {
        search(high, next_axis(axis), centre, dist, found);
    } else {
        let distance_sq = len_sq(node.at, centre); // (dx*dx + dy*dy) + dz*dz
        if distance_sq <= dist * dist {
            found(node.index, distance_sq);
        }
        search(high, next_axis(axis), centre, dist, found);
        search(low, next_axis(axis), centre, dist, found);
    }
}

fn cluster_by_distance(mesh: &Mesh, verts: &[Vert], dist: f32, target: &mut [isize]) {
    let at = |i: usize| position(mesh, verts[i]);
    let mut points: Vec<Point> =
        (0..verts.len()).map(|i| Point { at: at(i), index: i }).collect();
    arrange(&mut points, Axis::X);

    // §3.3 — at this point only keep-verts have a filled slot.
    let is_kept: Vec<bool> = target.iter().map(|&t| t != -1).collect();
    let mut claims: Vec<Option<(f32, usize)>> = vec![None; verts.len()];
    for keeper in points.iter().map(|point| point.index).filter(|&i| is_kept[i]) {
        search(&points, Axis::X, at(keeper), dist, &mut |i, distance_sq| {
            let claim = (distance_sq, keeper);
            if !is_kept[i] && claims[i].is_none_or(|held| displaces(claim, held)) {
                claims[i] = Some(claim);
            }
        });
    }
    for (slot, claim) in target.iter_mut().zip(claims) {
        if let Some((_, keeper)) = claim {
            *slot = keeper as isize;
        }
    }

    // §3.4
    for start in points.iter().map(|point| point.index) {
        if target[start] != -1 {
            continue;
        }
        let mut found = Vec::new(); // normally includes `start`
        search(&points, Axis::X, at(start), dist, &mut |i, _| {
            if target[i] == -1 {
                found.push(i);
            }
        });
        let survivor = match found[..] {
            [] => continue,
            [only] if only == start => start, // a lone vert
            [other] => start.min(other),      // the search missed `start`
            _ => most_central(&found, start, at),
        };
        for i in found.into_iter().chain([start]) {
            target[i] = survivor as isize;
        }
    }
}

/// The vert closest to the centre of `found`, in which `start` has one more share (§4.4).
fn most_central(found: &[usize], start: usize, at: impl Fn(usize) -> Vec3) -> usize {
    let found_sum = found.iter().fold(Vec3::ZERO, |sum, &i| sum + at(i));
    let shares = found.len() + 1;
    let centre = (found_sum + at(start)) / shares as f32;
    let ranked = |i: usize| (len_sq(centre, at(i)), i);
    let (_, survivor) = found.iter().map(|&i| ranked(i)).fold(ranked(start), |held, rival| {
        if displaces(rival, held) { rival } else { held }
    });
    survivor
}

/// Whether the first of two squared distances, each with its vert, wins over the second: the
/// shorter does, then the lower index. NaN rules no vert out, so it wins, and loses to any.
fn displaces(rival: (f32, usize), held: (f32, usize)) -> bool {
    match rival.0.partial_cmp(&held.0) {
        Some(order) => order.then(rival.1.cmp(&held.1)).is_lt(),
        None => true,
    }
}
```

Find-doubles introduces **no Euler operator and no topology mutation**. Its
entire toolkit is a spatial index (or a disk-walk flood), an integer array, and
a map-emission pass. The composition with weld-verts is what turns the map into
geometry; find-doubles itself is read-only on the mesh.

---

## 9. Complexity

Let `n = verts.len()` be the input size.

- **Spatial pass (§3).** Building the k-d tree is O(`n log n`); the
  duplicate-clustering query is O(`n log n`) in the well-distributed case
  (each point's `dist`-ball query is O(`log n + k`) for `k` reported
  neighbours). Worst case (all points coincident) degrades to O(`n²`) because
  every point is in one giant ball.
- **Connected pass (§4).** Each input vert is claimed at most once, and each
  claim visits the vert's disk **and** the corners of its incident n-gon faces;
  total work is O(`n + E_inc + C_inc`) where `E_inc` is the incident edges and
  `C_inc` the incident face-corners traversed — O(`n + E + L`) over the mesh
  (`L` total loops/corners). No spatial index is built. The vert→index map is
  one O(`n`) build.
- **Emission (§6).** One O(`n`) pass.

So spatial is O(`n log n`) typical and connected is O(`n + E`). Both are linear
or near-linear; neither rebuilds mesh topology, which is what lets
remove-doubles dedup a large vert set cheaply before the (also linear)
weld-verts pass.

---

## 10. Equivalence and testing

Find-doubles' observable output is the **map**, not a mesh. Two implementations
are compatible iff, for every `(verts, keep_verts, dist, use_connected)` and
input mesh, they produce the **same target map** — the same
`(v_src → v_tar)` arrows, repeats included, judged by vertex *identity* under the canonical
position bucketing ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)).

Two subtleties make the comparison sharper than "same map":

- **Survivor identity matters.** Two implementations must agree on which vert of a cluster
  survives (§4.4). Another choice changes the value of every arrow of that cluster, even
  when the partition is the same.

- **Order is part of the contract.** The connected mode depends on the input order. The
  spatial mode depends on the order of the tree in §3.1. The map is the same only if
  the tree is built and searched as written there and every start fills its slot as in §3.4.
  Equal distances, coincident verts, overlapping clusters and one-sided reach then agree too.

Because find-doubles never mutates the mesh, the most direct A/B comparison is
to **read back the two `targetmap` slots and compare them as sorted lists of vertex
pairs**, canonicalised by position, so that two equal arrows count as two. A second, *coarser* comparison that needs no map
read-back is available by composition: run find-doubles **then** weld-verts on
both sides and compare the resulting meshes ([`WELD_VERTS.md`](WELD_VERTS.md)
§10) — i.e. compare the **remove-doubles outcome**. The composed comparison is
weaker (two different maps can weld to isomorphic meshes — e.g. a cluster of
three is welded to the same single point regardless of which member survives,
when `use_centroid` is off and the survivors coincide in position), so the
*map* comparison is the primary pin and the composed-mesh comparison is the
fallback when only the merged mesh is observable.

Strong A/B cases to cover (building on
`bmesh-compat-tests/src/fixtures.rs`):

- **A near-coincident cluster within `dist`.** A fixture with two or three
  verts inside `dist` of each other (and the rest well separated): pins the
  basic spatial cluster + survivor choice + omission of the survivor from the
  map. The `pointmerge_cluster` builder (verts placed on a small ring) or a
  dedicated near-coincident cluster fixture serves here.

- **`dist` threshold contrast — fires vs blocks.** Same fixture, two `dist`
  values straddling the cluster's spread: with the larger `dist` the cluster
  merges (map non-empty); with a `dist` below the cluster's separation the map
  is **empty**. The contrast pin makes the threshold row meaningful — a
  regression that ignores `dist` and always (or never) merges fails one side.

- **`keep_verts` protects a survivor.** A cluster of two with one member in
  `keep_verts`: the keep-vert must be the *value* of the single arrow (the
  other vert maps onto it), regardless of index order. Contrast with the same
  cluster and no keep-vert, where the first in search order survives. If the
  keep-vert is the other one, the two runs give opposite arrows.

- **A keep-vert's reach.** An ordinary vert between two keep-verts, nearer to the one with
  the higher index, and one that is close to a claimed vert but not to a keep-vert (§5).

- **Survivor of a pair.** The worked example of §4.4, as given and with the two positions
  exchanged. The same pair with one and with two verts far away. Two verts that differ only
  in `z`. The higher index survives in some of these and the lower in others.

- **Survivor of a 3+ cluster.** The triangle of §4.4, where the start survives because it
  counts twice, and a cluster of coincident verts, where the lowest index does.

- **Two clusters that compete for a vert.** The row of §3.4.

- **Rounded reach.** The two examples of §3.1. Both maps are empty.

- **Positions that are not finite.** With `dist` 1e20, vert 0 at `(1, 0, 0)` and vert 1 at
  `(0, -inf, 0)`: 1 is searched first, misses itself and finds 0, so 0 survives. A vert with
  a NaN coordinate among finite ones (§3.1).

- **A negative `dist`.** Two verts at the origin stay apart. Two at `(1, 1, 1)` with `dist`
  -1e-9 merge (§3.1).

- **An open seed in connected mode.** The three verts of §4.1. An ordinary vert before a
  keep-vert, alone and with a neighbour of its own (§5). A seed that a face visits twice.

- **Random vertex sets.** Dense clouds, points on a lattice (equal coordinates and
  distances), copies, small clusters far from the origin, and coordinates within a few units
  in the last place of 0 and `±dist`, where reach is often one-sided. Each with and without
  keep-verts.

- **`use_connected` vs spatial divergence.** A fold/chain fixture where two
  verts are within `dist` spatially but not edge-connected through the near
  region (or a chain longer than `dist` end-to-end): the spatial pass merges
  them into one cluster, the connected pass does not. The contrast pin for the
  `use_connected` row.

- **Empty result is a no-op.** All input verts separated by more than `dist`:
  the map is empty; the composed remove-doubles leaves the mesh unchanged.

- **Survivor left out.** For any cluster of verts listed once, the survivor is not a key in
  the map (§6).

- **A vert listed twice.** Each list of §6.1, in both modes, with the entries of the map
  compared as a sorted list, so that two equal ones count as two. Random lists with repeats.

The map read-back path (compare the `targetmap` arrows directly) and the
connected-vs-spatial divergence case together exercise the two axes unique to
find-doubles: the sparse-survivor map shape, and the two proximity models.

---

## 11. Relationship to neighbouring operators

- **weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) is the consumer. Find-doubles
  produces the `targetmap`; weld-verts performs the surgery. Find-doubles is
  responsible for a flat map when `verts` has no repeats (§2), and for the entries of §6.1
  when it has; weld-verts is responsible for everything that happens *to* the mesh once the
  map exists.

- **remove-doubles** is the composition `find_doubles` → `weld_verts`. It is the
  single most common caller and the reason find-doubles exists as a separable
  step: remove-doubles wires the two together with no intervening edit, but
  exposing find-doubles separately lets callers inspect or augment the map
  first.

- **pointmerge** ([`WELD_VERTS.md`](WELD_VERTS.md) §11) is the *forced* sibling:
  rather than discovering clusters by distance, it maps **every** selected vert
  onto one chosen target unconditionally, then welds. It bypasses find-doubles
  entirely — there is no proximity test — but produces a map of the same shape
  for weld-verts.

- **mirror / symmetrize** build a reflected copy and then merge the reflected
  verts onto their originals within a seam distance. They use a find-doubles-like
  proximity merge at the symmetry plane, combined with their own reflection map,
  before a single weld-verts pass. The proximity half of their map is exactly a
  find-doubles query restricted to the seam region.

- **collapse** ([`WELD_VERTS.md`](WELD_VERTS.md) §11) does *not* go through
  find-doubles — it welds an edge's two endpoints unconditionally — but it
  produces the same single-arrow map shape find-doubles would for a coincident
  pair.
