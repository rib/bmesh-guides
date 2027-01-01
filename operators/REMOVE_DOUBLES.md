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
  models (`use_connected` off / on), the choice of survivor, the boundary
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
two sub-operators' contracts meeting (the shape of the map, the empty-map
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
| `verts` | vert set | (required) | The candidate verts to dedup. Only these are considered for merging; a vert outside the set is never a source and never a target. Forwarded verbatim to find-doubles' `verts`, repeats included (§5). |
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

[![Wires a–b and b–c meet at b. After the weld, only the isolated vertices b and d remain.](../assets/illustrations/remove-doubles-wires-light.webp)](../assets/illustrations/remove-doubles-wires-light.webp)

*In this example, Find Doubles maps `a` and `c` to `b`. Both wires
collapse onto `b`. Vertices `b` and `d` keep their original positions.*

<details markdown>
<summary>Text diagram</summary>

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

</details>

The net effect on element counts is **weld-verts'** delta
([`WELD_VERTS.md`](WELD_VERTS.md) §2) driven by **find-doubles'** map: the
number of verts removed equals the number of different map keys. If no vert is listed twice, that is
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
  verts are not keys, and the map is flat as long as `verts` lists no vert twice. With a
  repeat, the map can hold `v → v`, a chain, or several entries with one key
  ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §6.1). Do not remove repeats from the input, and keep
  `v → v` and chains in the map. If a key has several entries, pass them all on, in input
  order. The weld chooses one ([`WELD_VERTS.md`](WELD_VERTS.md) §1.1), and its choice depends on
  the number of entries, so leave none out. §5 says what the weld makes of the map.

A reasonable Rust shape (illustrative — the clustering body is find-doubles',
not repeated here):

```rust
fn remove_doubles(mesh: &mut Mesh, params: RemoveDoublesParams) {
    // The weld runs with use_centroid OFF, always (§1.1).
    let mut weld = WeldVerts::new(mesh, /*use_centroid=*/ false);

    // Run find-doubles' clustering (FIND_DOUBLES.md §3/§4/§4.4/§6),
    // but route each emitted arrow straight into the weld's input map
    // instead of an output slot. Every entry goes in, in input order, also
    // one whose key is there already: the weld chooses (WELD_VERTS.md §1.1).
    // The clustering is byte-for-byte the same routine find_doubles()
    // uses — with the protected set EMPTY, because remove-doubles has no
    // keep_verts input (§1.1).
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

- In the spatial mode, find-doubles selects the member closest to a centre of the
  cluster in which one vert counts twice ([`FIND_DOUBLES.md`](FIND_DOUBLES.md)
  §4.4). The survivor keeps its own position.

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

- **Exactly coincident verts.** For any `dist > 0` the spatial mode merges them. The
  connected mode does so only if they share an edge or a face of more than three sides, or
  are linked through other verts of the cluster ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §4.3
  and §7). To remove the copies that an import leaves on a seam, use the spatial mode with a
  small `dist`.

- **`dist = 0` is mode-dependent.** The spatial pass's non-strict `≤ 0` still
  merges exactly-coincident verts; the connected pass's strict `< 0` merges
  nothing ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §7). So `remove_doubles` with
  `dist = 0` removes exact duplicates in the default (spatial) mode and is a
  no-op in connected mode.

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

- **A vert listed twice.** The result depends on the mode
  ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §6.1):

  | The vert | Spatial mode | Connected mode |
  |---|---|---|
  | survives a cluster | the whole cluster is deleted, with every edge and face at any of its verts | survives, as if listed once |
  | has no other vert in reach | deleted, with every edge and face at it | stays |
  | is merged onto another | merged, as if listed once | merged, and can take along verts that only it reaches |

  For the spatial mode the table assumes that all copies end up in one cluster. Rounding can
  separate them. One copy can then survive its cluster while the other is merged elsewhere,
  which makes a chain, or the vert can have two targets
  ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §6.1).

  In the spatial mode the deleted vert is mapped onto itself
  ([`WELD_VERTS.md`](WELD_VERTS.md) §7). If a face visits that vert on two corners that are not
  neighbours, BMesh usually does not return. In the connected mode the verts taken along map
  onto a vert that is itself deleted, so a face that had a corner at one of them goes too. An
  edge from one of them to a vert that stays can end up on the first survivor
  ([`WELD_VERTS.md`](WELD_VERTS.md) §5.1.1).

- **No protected verts.** Unlike standalone find-doubles, remove-doubles has no
  `keep_verts` input (§1.1), so it cannot shield any vert from being welded
  away: within a cluster, the survivor is chosen entirely by the find-doubles
  rule ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §4.4), never overridden by a
  caller-supplied protected set. A caller who must keep a specific vert alive
  has to run find-doubles (with `keep_verts`) and weld the map itself.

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
compatible iff, for every `(verts, dist, use_connected)` and input mesh:

- the post-operator meshes are isomorphic per
  [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md);
- surviving elements are in the same storage slots, and the free slots are used again in
  the same order ([`WELD_VERTS.md`](WELD_VERTS.md) §6.1).

The map itself is not visible to the caller. Two different maps can give isomorphic meshes:
when three coincident vertices merge, the comparison passes whichever of them survives. The
slots do show which one it was, because the others' are free.

Two choices of find-doubles show in the merged mesh:

- **The survivor's position** (§4). `use_centroid` is off, so the merged vert is where the
  survivor was. If two implementations choose different survivors from a cluster
  ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §4.4), the merged vert is in different places and
  the comparison fails. A cluster of coincident verts cannot show this, so a fixture for it
  needs verts that are close but apart.

- **The order of the clusters.** The first cluster to reach a vert claims it. The spatial
  mode goes through the verts in the order of its search tree
  ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §3.1), and the connected mode in input order. Both
  orders are fully specified, so dense chains and clouds are valid fixtures. The claimed
  vert's edges show which cluster took it, even when the same positions survive.

The isomorphic comparison does not see storage. Test the slots as
[`WELD_VERTS.md`](WELD_VERTS.md) §10 describes.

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
  is find-doubles' choice ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §4.4). (A
  protected-survivor test belongs to find-doubles, not here.)

- **Empty result is a no-op.** All input verts separated by more than `dist`: the
  mesh is unchanged. The lower-bound contrast.

- **A vert listed twice.** Each row of the table in §5, in both modes, on a face and on wire
  edges, compared by slot.

- **Non-manifold / degenerate inputs.** Run the cleanup over a bowtie or a
  loose-vert set to confirm the inherited weld behaviour (no special non-manifold
  rejection, [`WELD_VERTS.md`](WELD_VERTS.md) §7) holds through the composition.

Because remove-doubles is the *composed-mesh* comparison of the two
sub-operators, the strongest pins are the ones that fire **both** halves: a
near-coincident cluster on a shared edge exercises find-doubles' clustering
*and* weld-verts' edge-collapse + face-reap in one shot, with the survivor
position pinning the choice of survivor.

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
