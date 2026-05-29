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
within `dist` of each other) and a tie-break (which vert of a cluster is the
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
| `verts` | vert set | (required) | The candidate verts to dedup. Only these verts are considered; a vert outside this set is never a source and never a target, even if it sits exactly on top of an input vert. |
| `keep_verts` | vert set | empty | A subset of "protected" verts that may be chosen as survivors but are **never** mapped away. A keep-vert always maps to itself (so it can absorb others) and is never the *key* of a map entry. See §5. |
| `dist` | float | (required) | The merge distance. Comparisons are made on squared distance against `dist²` to avoid the square root. The **boundary** at exactly `dist` is mode-dependent (this is load-bearing for parity — see §3.1 and §4.1): the spatial pass merges a vert at *exactly* `dist` (non-strict `≤ dist²`), while the connected pass does **not** (strict `< dist²`). |
| `use_connected` | bool | `false` | When clear, proximity is judged purely spatially over all input verts (the §3 KD-tree pass). When set, two verts merge only if they are within `dist` **and** reachable from one another along the mesh's incidence — both across incident edges *and* across the non-edge-adjacent corners of incident n-gon faces — with every step staying within `dist` of the cluster origin (the §4 connected pass). |

The operator emits one output slot:

- `targetmap.out` — a **mapping** slot (vert → vert, the `MAP_ELEM` map kind,
  [`../BMESH.md`](../BMESH.md) §8 on the operator system and slots). Each entry `(v_src → v_tar)`
  records that `v_src` should weld onto `v_tar`. **A vert maps to itself by
  omission**, not by an explicit self-entry: a survivor (and any unmatched
  vert) has *no* key in the map. See §6 for the exact emission rule, which is
  the single most error-prone part of the contract.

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

Crucially, the survivors form a set disjoint from the keys: no survivor is ever
a key, and no key is ever a value. This is the **flat-map invariant** that
weld-verts relies on — weld-verts does *not* chase chains
([`WELD_VERTS.md`](WELD_VERTS.md) §7), so find-doubles must guarantee that
every value it emits is a *final* survivor, never itself a duplicate of some
third vert. §4 and §6 are written to preserve exactly this.

---

## 3. The spatial pass (`use_connected = false`)

The default mode judges proximity purely on position, ignoring connectivity. A
vert in one corner of the mesh can merge with a vert in another corner if their
positions are within `dist`. This is the "merge by distance" behaviour: snap
together anything that coincides geometrically, regardless of whether the verts
were ever connected.

### 3.1 The proximity structure

Build a spatial index (a 3-D k-d tree is the natural choice) over the positions
of all input verts, keyed by the vert's **index within the input set** (not its
mesh index). The index supports the one query the algorithm needs: *given a
radius `dist`, report all groups of points that are within `dist` of each
other*. Conceptually this is a **duplicate-clustering** query — it walks the
points and, for each not-yet-claimed point, gathers every other point inside
the `dist` ball and forms a cluster.

The squared-distance comparison avoids any square root in the inner loop. In
the spatial pass the test is **non-strict**: a point is reported as a neighbour
when `len² ≤ dist²`, so a vert sitting at *exactly* `dist` from another **does**
cluster with it. This is the opposite boundary convention from the connected
pass (§4.1), which uses a strict `< dist²` test and so does **not** merge a vert
at exactly `dist`. The difference is observable only on the boundary, but it is
load-bearing for parity — a vert placed at the threshold merges under one mode
and not the other on the same `dist`.

### 3.2 The per-vert "duplicate target" array

The pass works through a single integer array `target` of length `verts_len`,
indexed by input-set position. Each slot holds one of:

- `-1` — "not yet classified / no duplicate found" (the initial value for a
  non-keep vert).
- `i` (its own index) — "this vert is a survivor / a target others may map
  onto".
- `j` (some other index) — "this vert is a duplicate of input vert `j`"; `j` is
  guaranteed to itself be a survivor (`target[j] == j` or `target[j] == -1`
  before it is finalised — see §4.4).

The clustering query fills this array: for each cluster it discovers, it picks
the survivor index (per §4.4), sets that slot to point at itself, and sets
every other cluster member's slot to the survivor's index. Slots that no
cluster ever claims stay `-1` (they are lone verts).

### 3.3 Seeding keep-verts as survivors

Before clustering runs, every `keep_verts` member's slot is pre-set to its own
index (`target[i] = i`), marking it a survivor up front. This forces the
clustering to treat a keep-vert as a fixed target: any ordinary vert that lands
in a cluster containing a keep-vert maps onto the keep-vert rather than onto
some other ordinary member. §5 covers the keep-vert semantics in full,
including what happens when two keep-verts fall in the same cluster.

---

## 4. The connected pass (`use_connected = true`)

The connected mode adds a topological constraint: two verts merge only if they
are close **and** linked through a path of close verts along mesh edges. This is
the mode "limit by connected geometry" uses — it prevents a fold that brings two
unrelated sheets within `dist` of each other from being welded, because the two
sheets are not edge-connected through the near region.

### 4.1 The flood from each unclaimed vert

Walk the input verts in order. For each vert `i` that is not yet claimed
(`target[i]` is `-1`, or it is its own survivor), start a **flood**:

1. Record `i`'s position as the **cluster origin** `co`.
2. Push `i` onto a work stack and treat it as the cluster's first member.
3. While the stack is non-empty, pop a member `c` and collect every **candidate
   neighbour** of `c` (the two stepping modes below). For each candidate `o`:
   - If `o` is an input vert (look its index up in a vert→index map built once
     at the start), **and** `o` is still unclaimed, **and** `o`'s position is
     within `dist` of the *cluster origin* `co` under a **strict** test
     (`len²(o, co) < dist²` — note the strict `<`, in contrast to the spatial
     pass's non-strict `≤` in §3.1), then `o` joins the cluster: set
     `target[o] = i` and push `o` onto the stack.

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

This is the defining behavioural difference from the spatial pass, where the
k-d-tree clustering uses its own internal grouping radius. The two modes can
therefore produce **different** maps on the same input and `dist`; the tests
in §10 (and the per-row parity matrix in `BMESH_PARITY.md`) pin each independently.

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
vert) seeds a cluster of size one and is never anyone's target or source — it
contributes no map entry. This is the connectivity guard that distinguishes §4
from §3, where an isolated vert can still merge with a coincident neighbour by
pure proximity.

### 4.4 Choosing the survivor of a cluster

The survivor is the cluster member whose map slot ends up pointing at itself;
every other member points at the survivor. The rule differs subtly between the
two modes, and the §3 spatial mode's rule is the more carefully specified:

- **Connected mode (§4).** The survivor is the **seed** of the flood — the
  first unclaimed vert encountered in input order that started the cluster.
  Members are claimed as they are reached and all point back at the seed.

- **Spatial mode (§3), cluster of exactly two.** No centroid is computed; the
  survivor is the member with the **lower input index**, for a stable,
  order-independent choice. The higher-index member maps onto it.

- **Spatial mode (§3), cluster of three or more.** Compute the cluster
  **centroid** (the average of all member positions). The survivor is the
  member **closest** to that centroid — the "most central" vert — with the
  **lower input index** breaking ties when two members are equidistant from the
  centroid. (The centroid here is only a *selection* device; unlike weld-verts'
  `use_centroid`, the survivor is **not moved** to the centroid — it keeps its
  own position.)

The centroid-closest rule for larger clusters picks a survivor near the
geometric middle of the duplicates, which keeps the survivor's position
representative of the group even though no averaging is applied. The
lower-index tie-break makes the choice deterministic, which the parity contract
(§10) requires.

If the cluster contains a keep-vert, the survivor selection is overridden — see
§5.

---

## 5. The `keep_verts` set

`keep_verts` is the "anchor" set: verts that may collect duplicates but must
never be welded away. The editor uses it so that, when merging a new piece onto
an existing model, the existing model's verts are the ones that survive.

The mechanism is the §3.3 pre-seed: each keep-vert's slot is set to its own
index before clustering. Two consequences follow:

- **A keep-vert is never a key.** Because its slot already points at itself, no
  clustering step overwrites it with another vert's index — the §3 / §4 passes
  only claim slots that are still unclaimed (`-1`). So a keep-vert is never the
  source of a map arrow. The §6 emission rule then skips any slot that points at
  itself, so the keep-vert produces no entry.

- **An ordinary vert in a keep-vert's cluster maps onto the keep-vert.** When an
  ordinary vert lands in a cluster that contains a pre-seeded keep-vert, the
  clustering directs it onto the keep-vert's index rather than onto some other
  ordinary member. The keep-vert wins the survivor role automatically because
  it was already a survivor before clustering began.

When **no** keep-vert exists, the whole keep machinery is skipped: no slot is
pre-seeded, and the §4.4 survivor rule alone decides each cluster's survivor.

### 5.1 Two keep-verts in one cluster

If two protected verts fall within `dist` of each other (and, in connected
mode, are edge-linked), both were pre-seeded as their own survivors. Neither is
ever claimed by the other (both slots are already non-`-1`), so **both
survive** and neither maps onto the other. The two protected verts simply
remain distinct, even though they are within merge distance — which is the
intended meaning of "keep": a protected vert is never removed, not even by
another protected vert. Ordinary verts near them may attach to whichever
protected vert the clustering reaches them through.

---

## 6. Emitting the map (the self-mapping omission rule)

After the array `target` is fully populated, walk it once and emit the output
map. For each input vert `i` with mesh handle `v_i`:

- If `target[i] == -1` — the vert found no duplicate. **Emit nothing.** It is a
  lone vert (others may not use it as a target either, since it was never made a
  survivor).
- If `target[i] == i` — the vert is a survivor (a keep-vert, or the chosen
  survivor of a cluster). **Emit nothing.** Others map onto it, but it has no
  arrow of its own.
- Otherwise (`target[i]` is some other index `j`) — emit the map entry
  `v_i → verts[j]`: vert `i` welds onto survivor `j`.

```
   target array after clustering (input order a, b, c, d; survivor = b):
      a: 1   (-> b)        emit  a -> b
      b: 1   (== own idx)  emit  nothing (survivor)
      c: 1   (-> b)        emit  c -> b
      d: -1  (no dup)      emit  nothing (lone)

   targetmap.out = { a -> b, c -> b }
```

The two **omission** cases — `-1` and self-index — are the crux of the
contract. The map is *sparse over survivors*: a survivor is identified by its
*absence* as a key, not by a `v → v` self-entry. Weld-verts depends on this:
were a survivor to appear as a `v → v` key, weld-verts would try to weld it onto
itself and the edge / face passes would treat its own edges as collapsing
([`WELD_VERTS.md`](WELD_VERTS.md) §5.1) — a bug. Find-doubles guarantees the
map carries only genuine non-survivor → survivor arrows.

If clustering found **no** duplicates at all (every slot is `-1` or a
pre-seeded keep self-index), the map is **empty**. An empty map welded by
weld-verts is a no-op ([`WELD_VERTS.md`](WELD_VERTS.md) §7), so remove-doubles
on an input with nothing within `dist` leaves the mesh unchanged.

---

## 7. Edge cases

Cases worth calling out:

- **No verts within `dist`.** Every slot stays `-1`; the map is empty; the mesh
  (when this feeds remove-doubles) is unchanged.

- **Exactly coincident verts.** Two verts at the same position have squared
  distance `0`, which is below any positive `dist²`, so for any `dist > 0` they
  cluster and one maps onto the other regardless of mode. This is the canonical
  "remove exact duplicates left by a Boolean / import" use — pick any small
  positive `dist` and the duplicates collapse.

- **The `dist = 0` boundary is mode-dependent.** At `dist = 0` the threshold is
  `dist² = 0`, and the spatial / connected boundary conventions (§3.1, §4.1)
  diverge: even exactly coincident verts (squared distance `0`) satisfy the
  spatial pass's non-strict `0 ≤ 0` but **fail** the connected pass's strict
  `0 < 0`. So with `dist = 0`, the spatial mode still removes exact duplicates,
  whereas the connected mode merges **nothing** — every vert stays its own
  survivor and the map is empty. Callers wanting to dedup exact coincidences
  robustly across both modes should use a small positive `dist` rather than
  relying on `0`.

- **A whole chain within `dist` of its seed.** In spatial mode, all members of
  the `dist` ball around the cluster cluster together regardless of chain
  length, because the k-d-tree query is purely radial. In connected mode the
  §4.2 origin-distance test caps a cluster at the `dist` ball around its *seed*,
  so a long chain breaks into several clusters. Same input, different maps —
  the §10 tests (and the per-row parity matrix in `BMESH_PARITY.md`) pin both.

- **A vert that is both close to two different clusters.** The first cluster (in
  input / flood order) to reach an unclaimed vert claims it; once claimed, its
  slot is no longer `-1` and no later cluster overwrites it. So cluster
  membership is decided by *who reaches the vert first*, which makes the
  partition deterministic given a fixed input order. This ordering dependence is
  the one place find-doubles' output depends on input vert order; §10 treats it
  as part of the contract a parity implementation must match.

- **Keep-vert with no nearby ordinary verts.** Pre-seeded as its own survivor,
  reached by no cluster, emitted as nothing. A no-op for that vert.

- **Two keep-verts within `dist`.** Both survive; neither maps onto the other
  (§5.1).

- **Isolated input vert (no incident edges and no incident face).** In spatial
  mode it can still merge with a coincident neighbour (proximity ignores
  connectivity). In connected mode it seeds a singleton cluster and merges with
  nothing, because it has neither an edge nor a face to step across (§4.3). A
  vert that has *no edge* but *does* sit on a shared n-gon is **not** isolated
  in this sense — the face-corner step can still reach it (§4.1).

- **Vert outside the input set sitting on an input vert.** Ignored — only
  `verts` members are considered. The coincident outsider neither merges nor is
  merged onto. (Remove-doubles' caller is responsible for putting every vert it
  wants deduped into the input set.)

- **Self-mapping never emitted.** A survivor is omitted from the map, never
  written as `v → v` (§6). This is what keeps the map flat for weld-verts.

- **Find-doubles never modifies topology.** On return the mesh is bit-for-bit
  the same; only the output map slot is populated. Any visible change happens
  later, when weld-verts consumes the map.

---

## 8. Implementation pseudocode

```rust
fn find_doubles(mesh: &Mesh, params: FindDoublesParams) -> TargetMap {
    let verts = &params.verts;            // input verts, fixed order
    let n = verts.len();
    let dist_sq = params.dist * params.dist;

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
        // §4 — connected flood, distance measured to the seed origin with a
        // STRICT test (`< dist_sq`), unlike the spatial pass's `<= dist_sq`.
        let index_of = build_vert_to_index(verts); // vert handle -> input idx
        let mut stack: Vec<usize> = Vec::new();
        for i in 0..n {
            if target[i] != -1 && target[i] != i as isize {
                continue; // already claimed by an earlier flood
            }
            // i is a survivor seed (own index or unclaimed).
            if target[i] == -1 {
                target[i] = i as isize;
            }
            let origin = position(mesh, verts[i]);
            stack.push(i);
            while let Some(c) = stack.pop() {
                // Candidates come from BOTH stepping modes (§4.1): the verts
                // across incident edges, and — for incident faces with more
                // than three sides — the corners of that face not already
                // edge-adjacent to `c`.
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
                    if face_side_count(mesh, f) <= 3 {
                        continue;
                    }
                    for o in face_corners_not_edge_adjacent(mesh, f, verts[c]) {
                        try_claim(o);
                    }
                }
            }
        }
    } else {
        // §3 — spatial k-d-tree duplicate clustering (NON-strict `<= dist_sq`).
        let tree = kdtree_build(verts.iter().map(|&v| position(mesh, v)));
        // For each discovered cluster, choose a survivor (§4.4) and point
        // every other member at it. Pre-seeded keep slots are treated as
        // fixed survivors and win the survivor role for their cluster.
        for_each_cluster(&tree, params.dist, &mut target, |cluster| {
            choose_spatial_survivor(mesh, verts, cluster, &target) // §4.4
        });
    }

    // §6 — emit the sparse map: skip -1 (lone) and self-index (survivor).
    let mut map = TargetMap::new();
    for i in 0..n {
        let t = target[i];
        if t == -1 || t == i as isize {
            continue;
        }
        map.insert(verts[i], verts[t as usize]); // v_src -> v_tar
    }
    map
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
input mesh, they produce the **same target map** — the same set of
`(v_src → v_tar)` arrows, judged by vertex *identity* under the canonical
position bucketing ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)).

Two subtleties make the comparison sharper than "same map":

- **Survivor identity matters.** Because the survivor is chosen by a specified
  tie-break (§4.4), two implementations must agree on *which* vert of a cluster
  is the survivor, not merely that some vert survives. A divergent tie-break
  produces a different *value* on every arrow of that cluster even though the
  partition is identical. The lower-index / centroid-closest rules are therefore
  load-bearing for parity, not cosmetic.

- **Order dependence is part of the contract.** When a vert is reachable from
  two clusters, the input/flood order decides which claims it (§7). A parity
  implementation must iterate the input verts in the same order and apply the
  same "first claim wins" rule to land the same partition.

Because find-doubles never mutates the mesh, the most direct A/B comparison is
to **read back the two `targetmap` slots and compare them as vertex-pair sets**,
canonicalised by position. A second, *coarser* comparison that needs no map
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
  cluster and **no** keep-vert, where the lower-index member is the survivor —
  if the keep-vert is the higher index, the two runs produce arrows pointing
  opposite directions, which pins the keep override.

- **Target tie-break on a 3+ cluster.** A cluster of three positioned so the
  centroid-closest member is unambiguous (and is *not* the lowest index): pins
  the §4.4 centroid-closest survivor rule against a naive lowest-index choice.

- **`use_connected` vs spatial divergence.** A fold/chain fixture where two
  verts are within `dist` spatially but not edge-connected through the near
  region (or a chain longer than `dist` end-to-end): the spatial pass merges
  them into one cluster, the connected pass does not. The contrast pin for the
  `use_connected` row.

- **Empty result is a no-op.** All input verts separated by more than `dist`:
  the map is empty; the composed remove-doubles leaves the mesh unchanged.

- **Self-mapping omission.** Any cluster: assert the survivor is **absent** as a
  key in the read-back map (not present as a `v → v` entry). Directly pins the
  §6 omission rule that weld-verts depends on.

The map read-back path (compare the `targetmap` arrows directly) and the
connected-vs-spatial divergence case together exercise the two axes unique to
find-doubles: the sparse-survivor map shape, and the two proximity models.

---

## 11. Relationship to neighbouring operators

- **weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) is the consumer. Find-doubles
  produces the `targetmap`; weld-verts performs the surgery. Find-doubles is
  responsible for the flat-map invariant weld-verts assumes (every value is a
  final survivor, never itself a key — §2, §6); weld-verts is responsible for
  everything that happens *to* the mesh once the map exists.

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
