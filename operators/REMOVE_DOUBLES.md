# Remove Doubles

This document describes the **remove-doubles** operation: the standard
"merge by distance" cleanup. Remove-doubles is the named **composition** of
the two operators its sibling documents already cover end to end:

1. **find-doubles** ([`FIND_DOUBLES.md`](FIND_DOUBLES.md)) discovers which of
   the input verts are within a distance threshold of one another, picks one
   survivor per cluster, and produces a **map** from each non-survivor onto its
   chosen survivor — *without* touching topology.
2. **weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) consumes that map and
   performs the surgery: every source vert becomes its target, incident edges
   and faces are rewritten, collapsed edges and degenerate / duplicate faces
   are reaped.

Remove-doubles wires the two together with **no intervening edit**: it runs
find-doubles' clustering over the input verts, then immediately welds the
resulting map. The map is built straight into the weld operator's input slot
and executed in place — the caller never sees it. This is the difference from
calling find-doubles standalone, where the map is emitted as an output slot for
the caller to inspect, augment, or weld later (the editor's "merge by distance"
keeps them separable for exactly that reason; remove-doubles is the
fused convenience form).

Because remove-doubles is a pure composition, **almost everything about its
behaviour is inherited** from the two documents above and is not restated here:

- The clustering decisions — which verts are within `dist`, the two proximity
  models (`use_connected` off / on), the survivor tie-break, the boundary
  conventions at exactly `dist`, the order dependence — are *all* find-doubles
  ([`FIND_DOUBLES.md`](FIND_DOUBLES.md)). (The one find-doubles knob remove-doubles
  does **not** inherit is the `keep_verts` protected set — remove-doubles has no
  such input; see §1.1.)
- The surgery — collapsed edges, the non-adjacent self-merge pre-split,
  degenerate-face reaping, duplicate-face adoption, customdata flow, the
  deferred mark-then-sweep delete — is *all* weld-verts
  ([`WELD_VERTS.md`](WELD_VERTS.md)).

What *this* document adds is the small set of facts that are true of the
**composition specifically** and are easy to get wrong if you assume "just call
the two in sequence" without reading the seams: which parameters the wrapper
exposes (and, pointedly, which it does **not**), how the map is plumbed
directly into the weld rather than round-tripped, and the consequences of the
two sub-operators' contracts meeting (the flat-map guarantee, the empty-map
no-op, and the position-of-survivor question).

In the operator taxonomy remove-doubles is a **destructive cleanup**: unlike
find-doubles it mutates the mesh, and unlike a bare weld-verts call it makes
the merge *decision* itself (geometrically, via find-doubles) rather than
taking a caller-supplied map.

---

## 1. Parameters

Remove-doubles' parameter surface is a **strict subset** of find-doubles'
**input** parameters (§1 of [`FIND_DOUBLES.md`](FIND_DOUBLES.md)) — only three
of them — forwarded unchanged to the clustering pass:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | vert set | (required) | The candidate verts to dedup. Only these are considered for merging; a vert outside the set is never a source and never a target. Forwarded verbatim to find-doubles' `verts`. |
| `dist` | float | (required) | The merge distance. Squared-distance comparison; the at-exactly-`dist` boundary is mode-dependent ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §3.1 / §4.1). |
| `use_connected` | bool | `false` | Selects the proximity model: spatial (§3) when clear, connected edge-flood (§4) when set. Forwarded verbatim. |

There is **no `keep_verts` parameter** — see §1.1, where its absence is one of
the load-bearing divergences from standalone find-doubles.

Remove-doubles emits **no output slot** in the cut this document covers: its
visible effect is the mutated mesh (sources gone, incidence rewritten), exactly
the effect of the weld it runs.

### 1.1 What remove-doubles deliberately does *not* expose

Three omissions are load-bearing and a common source of mismatched
implementations:

- **No `keep_verts` set.** This is the most surprising one, because the
  composition story (§3) otherwise suggests remove-doubles inherits *everything*
  find-doubles can do. It does not inherit this. Standalone find-doubles honours
  a protected `keep_verts` set ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §5) — verts
  that may absorb others but are never welded away — because its operator
  *declares that input*. Remove-doubles' operator declares **only** `verts`,
  `dist`, and `use_connected`; it has **no keep-verts input at all**. The shared
  clustering helper that both operators call respects a protected set *only when
  the calling operator supplies one*, and remove-doubles supplies none. So
  **remove-doubles cannot protect any vert from being welded away**: within the
  input set, any member of a cluster may be chosen as the welded-away source.
  This is a genuine behavioural divergence from find-doubles, not a convenience
  default — a parity implementation must not add a keep-verts knob to
  remove-doubles. A caller who needs protected survivors must use find-doubles
  (with its `keep_verts`) and weld the resulting map separately.

- **No `targetmap` output.** Standalone find-doubles emits the map as an output
  slot; remove-doubles does not. The map is created inside remove-doubles,
  handed straight to the weld, and discarded. A parity implementation must not
  surface it (and, conversely, anything that *wants* the map should call
  find-doubles, not remove-doubles).

- **No `use_centroid`.** Weld-verts has a `use_centroid` parameter that, when
  set, moves each surviving target to the centroid of its cluster
  ([`WELD_VERTS.md`](WELD_VERTS.md) §1, §3.3). Remove-doubles **never** sets it:
  the inner weld runs with `use_centroid = false`, so every survivor keeps its
  **own position** and the non-survivors simply vanish onto it. There is no
  averaging. This is the single most observable difference between
  remove-doubles and a hand-rolled "find-doubles then weld with centroid"
  pipeline — see §4 for why it matters and §5 for the position contract.

The mapping from remove-doubles' parameters to the two sub-operators is
therefore total and trivial: the three parameters above feed find-doubles'
clustering (with find-doubles' own `keep_verts` left **empty**, since
remove-doubles has no such input); the weld is run with its only knob
(`use_centroid`) hard-wired off.

---

## 2. The structural picture

```
   input verts within dist (cluster {a, b, c}), one lone vert d:

        a               find-doubles (FIND_DOUBLES.md §2) clusters
        |              {a, b, c}, picks survivor s = b, maps the rest:
        b -- c                d
                                  targetmap = { a -> b, c -> b }
       (b is wired to a; c hangs off b via edge b-c)

   --- (no intervening edit; the map feeds weld-verts directly) ---

   weld-verts (WELD_VERTS.md §2) applies the map, rewriting each cluster
   edge by its endpoints' fate (mirroring WELD_VERTS §2's per-edge walk):

     - edge a-b: endpoint a maps to b, the other endpoint b is the
       survivor → both ends land on b, so the edge collapses to zero
       length and is reaped.
     - edge b-c: endpoint c maps to b, endpoint b is the survivor →
       again both ends land on b, so this edge also collapses and is
       reaped.

   (If a or c had carried a *further* edge to some outside vert, that
   edge would instead be re-pointed onto b — kept, not collapsed —
   because only one of its endpoints moved. Here every cluster-internal
   edge had both endpoints land on the survivor, so all collapse.)

        s = b           d        result: the cluster has collapsed to its
                                 survivor b (at b's own, unmoved position);
                                 d is untouched (it was never in a cluster).
```

The net effect on element counts is **weld-verts'** delta
([`WELD_VERTS.md`](WELD_VERTS.md) §2) driven by **find-doubles'** map: the
number of verts removed equals the number of map keys, which is
`(input verts) − (number of clusters)` ([`FIND_DOUBLES.md`](FIND_DOUBLES.md)
§2). Edges that spanned two now-merged verts collapse; faces that lose corners
below the 3-distinct minimum are reaped. None of this is special to
remove-doubles — it is the weld contract, and the composition adds nothing to
it.

---

## 3. The composition seam — plumbing the map directly into the weld

The one piece of genuinely remove-doubles-specific logic is *how* the map
reaches the weld. Rather than:

1. build the map,
2. read it out into some intermediate structure,
3. feed that structure to a fresh weld call,

remove-doubles short-circuits steps 2–3: it stands up the weld operator first,
then runs the **same clustering routine** find-doubles uses, writing each
discovered `(non-survivor → survivor)` arrow **directly into the weld's
`targetmap` input slot** as it is found. When clustering finishes, the weld is
executed and torn down.

This matters for parity in two ways:

- **The clustering pass is shared verbatim with find-doubles.** Remove-doubles
  and find-doubles call into the *identical* clustering implementation; the
  only difference is the destination of each emitted arrow (find-doubles writes
  its own output slot, remove-doubles writes the weld's input slot). A parity
  implementation should reuse its find-doubles clustering wholesale and vary
  only the sink, not re-derive the clustering. Any behavioural divergence
  between remove-doubles' and find-doubles' clustering is a bug.

- **The same omission rule applies.** Because the arrows come from the same
  emission pass ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §6), survivors and lone
  verts are **absent** as keys — never written as `v → v`. The weld therefore
  receives a *flat* map (every value is a final survivor, never itself a key),
  which is precisely the flat-map invariant weld-verts requires
  ([`WELD_VERTS.md`](WELD_VERTS.md) §1.1, §7). Remove-doubles satisfies this
  for free *because* it routes through find-doubles' emission; an
  implementation that builds the map some other way must independently
  guarantee flatness.

A reasonable Rust shape (illustrative — the clustering body is find-doubles',
not repeated here):

```rust
fn remove_doubles(mesh: &mut Mesh, params: RemoveDoublesParams) {
    // The weld runs with use_centroid OFF, always (§1.1).
    let mut weld = WeldVerts::new(mesh, /*use_centroid=*/ false);

    // Run find-doubles' clustering (FIND_DOUBLES.md §3/§4/§4.4/§6),
    // but route each emitted arrow straight into the weld's input map
    // instead of an output slot. The clustering is byte-for-byte the
    // same routine find_doubles() uses — with the protected set EMPTY,
    // because remove-doubles has no keep_verts input (§1.1).
    find_doubles_into(
        mesh,
        &params.verts,
        /*keep_verts=*/ &[], // remove-doubles never protects a vert
        params.dist,
        params.use_connected,
        |v_src, v_tar| weld.targetmap_insert(v_src, v_tar), // direct sink
    );

    // No intervening edit. Execute and tear down.
    weld.exec(mesh);
}
```

The `find_doubles_into` here is exactly the `find_doubles` of
[`FIND_DOUBLES.md`](FIND_DOUBLES.md) §8 with its final emission redirected from
"insert into output map" to "invoke this sink callback". Splitting the sink out
is the whole composition.

---

## 4. Why `use_centroid` is off (and what that means)

It is tempting to assume remove-doubles averages the cluster — "merge by
distance" sounds like it should land the survivor in the middle of the
duplicates. It does **not**. Two distinct centroid notions are in play and
neither moves the survivor:

- Find-doubles uses a centroid to *select* the survivor of a 3+ cluster (the
  member closest to the cluster centroid, [`FIND_DOUBLES.md`](FIND_DOUBLES.md)
  §4.4). This is a **selection** device only — the chosen survivor keeps its
  own position; nothing is averaged.

- Weld-verts' `use_centroid`, if set, would *move* the survivor to the average
  of itself and its sources ([`WELD_VERTS.md`](WELD_VERTS.md) §3.3). Remove-
  doubles leaves this **off**, so the survivor is not moved.

The combined contract: **the survivor of every cluster sits at the position of
whichever input vert find-doubles chose as survivor — unmoved.** For exactly
coincident duplicates (the canonical import / Boolean-cleanup case) this is
moot, since every cluster member is at the same point anyway. It is only
observable when the clustered verts are *near* but not coincident: remove-
doubles snaps them all to the survivor's exact location, **not** to their
average. A pipeline that wants the averaged behaviour must call find-doubles
and weld-verts separately, setting `use_centroid` on the weld itself.

---

## 5. Edge cases

Most edge cases are inherited; this section lists only the ones where the
*composition* changes or sharpens the inherited behaviour. For the full
catalogues see [`FIND_DOUBLES.md`](FIND_DOUBLES.md) §7 (clustering) and
[`WELD_VERTS.md`](WELD_VERTS.md) §7 (surgery).

- **No verts within `dist` → no-op.** Find-doubles produces an empty map
  ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §6, §7); an empty map welded by
  weld-verts changes nothing ([`WELD_VERTS.md`](WELD_VERTS.md) §7). So
  remove-doubles on an input with nothing within `dist` leaves the mesh
  bit-for-bit unchanged. This is the lower-bound contrast that makes the `dist`
  threshold observable.

- **Exactly coincident verts.** Squared distance 0 is below any positive
  `dist²`, so for any `dist > 0` they cluster and collapse to one survivor in
  either proximity mode ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §7). This is the
  canonical "remove exact duplicates left by an import / Boolean" use — pick any
  small positive `dist` and the duplicates fuse. (Because `use_centroid` is off,
  the survivor stays put — but for coincident verts that is the shared point
  anyway, §4.)

- **`dist = 0` is mode-dependent.** The spatial pass's non-strict `≤ 0` still
  merges exactly-coincident verts; the connected pass's strict `< 0` merges
  nothing ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §7). So `remove_doubles` with
  `dist = 0` removes exact duplicates in the default (spatial) mode and is a
  no-op in connected mode. Callers wanting robust dedup across both modes should
  use a small positive `dist`.

- **A shared edge collapses; a face reaps.** When two merged verts were the
  endpoints of a shared edge, that edge collapses to zero length and is removed,
  and any face that drops below 3 distinct corners is reaped — straight from the
  weld contract ([`WELD_VERTS.md`](WELD_VERTS.md) §5.1, §5.2). Remove-doubles on
  a near-coincident edge therefore behaves exactly like an edge collapse.

- **Non-adjacent self-merge inside one face.** If find-doubles maps two
  non-adjacent corners of the same face onto one survivor, the weld's §4
  pre-split chords the face first so it never becomes self-touching
  ([`WELD_VERTS.md`](WELD_VERTS.md) §4). §4.1 there says which corners the
  chord joins when the face visits one of the verts more than once.

- **Duplicate face after merge.** If merging makes two faces' rebuilt corner
  rings coincide, the weld keeps the pre-existing face and drops the rebuilt
  duplicate ([`WELD_VERTS.md`](WELD_VERTS.md) §5.3). Inherited unchanged.

- **No protected verts.** Unlike standalone find-doubles, remove-doubles has no
  `keep_verts` input (§1.1), so it cannot shield any vert from being welded
  away: within a cluster, the survivor is chosen entirely by the find-doubles
  tie-break ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §4.4), never overridden by a
  caller-supplied protected set. A caller who must keep a specific vert alive
  has to run find-doubles (with `keep_verts`) and weld the map itself.

- **Order dependence is inherited.** When a vert is reachable from two clusters,
  find-doubles' first-claim-wins partition decides which it joins
  ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §7). Remove-doubles inherits that
  determinism: a parity implementation must iterate the input verts in the same
  order to land the same merged mesh.

---

## 6. Complexity

Remove-doubles is the sum of its two phases, no more:

- **Clustering** is find-doubles' cost ([`FIND_DOUBLES.md`](FIND_DOUBLES.md)
  §9): O(`n log n`) typical for the spatial pass (worst case O(`n²`) for a giant
  coincident cluster), O(`n + E`) for the connected pass, where `n` is the input
  vert count.
- **Welding** is weld-verts' cost ([`WELD_VERTS.md`](WELD_VERTS.md) §9):
  O(`V + E + C`) over the mesh element / corner counts, plus a small number of
  face-splits proportional to the non-adjacent self-merges.

So remove-doubles is **O(`n log n` + `V + E + C`)** — near-linear in the mesh.
The direct map plumbing (§3) adds no asymptotic cost over running the two
operators separately; it merely skips the intermediate map read-out.

---

## 7. Equivalence and testing

Remove-doubles' observable output is a **mesh**, so two implementations are
compatible iff, for every `(verts, dist, use_connected)` and input
mesh, the post-operator meshes are **isomorphic** per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md). This is the *composed-mesh*
comparison [`FIND_DOUBLES.md`](FIND_DOUBLES.md) §10 calls the coarser fallback:
two different maps can weld to isomorphic meshes (e.g. a near-coincident cluster
of three collapses to one point regardless of which member survived, when the
survivors coincide in position). For remove-doubles that coarser comparison is
exactly the right granularity, because the map is internal and unobservable —
the mesh is all the caller can see.

Two parity subtleties survive the composition into the mesh comparison:

- **Survivor *position* is observable** (§4): because `use_centroid` is off, the
  survivor sits at the chosen input vert's exact position. If two
  implementations pick *different* survivors of a near-coincident cluster (a
  divergent find-doubles tie-break, [`FIND_DOUBLES.md`](FIND_DOUBLES.md) §4.4),
  the merged mesh has the surviving vert at a *different location*, which the
  canonical position bucketing catches. So the survivor tie-break is load-bearing
  for remove-doubles too, not just for the standalone find-doubles map. (For
  *exactly* coincident clusters this washes out — every member is at the same
  point — so a survivor-identity pin needs a near-but-not-coincident cluster.)

- **Spatial cluster-growth order.** On *transitively overlapping* `dist`-balls
  (a dense chain where each vert's ball reaches several neighbours), the partition
  depends on the clustering traversal order, and two backends with different
  spatial-index strategies can legitimately pick different survivors / partitions.
  The find-doubles guide steers fixtures to *unambiguous* clusters for exactly
  this reason ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §10); remove-doubles fixtures
  should do the same — use well-separated clusters or exactly-coincident groups,
  not dense overlapping chains, unless the implementations are known to share a
  traversal order.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **A near-coincident cluster within `dist` merges.** A fixture with a small
  group of verts inside `dist` of each other plus well-separated others: the
  cluster collapses to one survivor, the rest are untouched. Pins the basic
  composition. Because the cluster is *near* but not coincident, this also pins
  the survivor-position contract (§4).

- **`dist` threshold contrast — fires vs blocks.** The same fixture run with a
  `dist` above the cluster spread (merges; vert/edge/face counts drop) and with a
  `dist` below the cluster's separation (no-op; mesh unchanged). The contrast pin
  that makes the threshold meaningful — a regression ignoring `dist` fails one
  side.

- **Shared-edge collapse.** A fixture where two near-coincident verts are the
  endpoints of a shared edge: the edge collapses and adjacent faces lose a corner
  (or reap). Pins the weld surgery firing through the composition (the
  `two_quads_shared_edge`-style topology with one endpoint nudged near its
  neighbour).

- **`use_connected` vs spatial divergence.** A fixture where two verts are within
  `dist` spatially but not connected through the near region: the spatial pass
  merges them (mesh changes), the connected pass does not (no-op). The contrast
  pin for the `use_connected` row, observable as differing meshes.

- **No protected-survivor case.** Because remove-doubles has no `keep_verts`
  input (§1.1), there is no keep-verts row to pin: the survivor of every cluster
  is the find-doubles tie-break's choice, full stop. (A protected-survivor test
  belongs to find-doubles, not here.)

- **Empty result is a no-op.** All input verts separated by more than `dist`: the
  mesh is unchanged. The lower-bound contrast.

- **Non-manifold / degenerate inputs.** Run the cleanup over a bowtie or a
  loose-vert set to confirm the inherited weld behaviour (no special non-manifold
  rejection, [`WELD_VERTS.md`](WELD_VERTS.md) §7) holds through the composition.

Because remove-doubles is the *composed-mesh* comparison of the two
sub-operators, the strongest pins are the ones that fire **both** halves: a
near-coincident cluster on a shared edge exercises find-doubles' clustering
*and* weld-verts' edge-collapse + face-reap in one shot, with the survivor
position pinning the tie-break.

---

## 8. Relationship to neighbouring operators

- **find-doubles** ([`FIND_DOUBLES.md`](FIND_DOUBLES.md)) is the first half: the
  map builder. Remove-doubles runs find-doubles' clustering and routes its
  arrows straight into the weld (§3). Anything about *which* verts merge and
  *which* survives is find-doubles', not remove-doubles'.

- **weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) is the second half: the
  surgery. Remove-doubles runs it with `use_centroid = false` (§1.1, §4).
  Anything about *how* the merge rewrites edges and faces is weld-verts', not
  remove-doubles'.

- **pointmerge** ([`WELD_VERTS.md`](WELD_VERTS.md) §11) is the *forced* sibling:
  it maps **every** selected vert onto one chosen target unconditionally (no
  proximity test) and welds. It bypasses find-doubles entirely but produces a
  map of the same shape, and — unlike remove-doubles — it *does* move the
  survivor (to the supplied merge point).

- **collapse** ([`WELD_VERTS.md`](WELD_VERTS.md) §11) welds an edge's two
  endpoints unconditionally — the one-entry weld remove-doubles produces for a
  near-coincident pair sharing an edge, but driven by selection rather than
  distance.

- **mirror / symmetrize** ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §11) merge a
  reflected copy back onto the original at the seam using a find-doubles-like
  proximity merge combined with their own reflection map, then a single weld.
  They are remove-doubles' cleanup step generalised to a reflection.
