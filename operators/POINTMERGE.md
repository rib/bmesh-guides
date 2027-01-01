# Pointmerge

This document describes the **pointmerge** operation: the simplest consumer of
the vertex-merge primitive. Where remove-doubles
([`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md)) and find-doubles
([`FIND_DOUBLES.md`](FIND_DOUBLES.md)) *discover* which verts should merge by a
geometric proximity test, pointmerge makes **no decision at all**: it merges
**every** input vert into one survivor, unconditionally, and parks that survivor
at a caller-supplied point. There is no distance threshold, no clustering, no
tie-break — the input set *is* the cluster, and which vert survives is fixed by
position in the input order.

Pointmerge is therefore the *forced* sibling of the doubles family. All three
operators end in the same place — a `targetmap` handed to weld-verts
([`WELD_VERTS.md`](WELD_VERTS.md)) — but they differ in how the map is built:

- **find-doubles** builds the map from a spatial / connected proximity scan
  and emits it for the caller (no surgery).
- **remove-doubles** builds the same map and welds it immediately (no surgery
  decision of its own beyond the proximity scan).
- **pointmerge** builds a *trivial* map — every input vert except one points at
  that one — moves the survivor to the merge point, and welds. No proximity is
  consulted; verts on opposite sides of the mesh merge just as readily as
  coincident ones.

Because pointmerge delegates the entire surgery to weld-verts, **almost
everything about how the merge plays out is inherited** from
[`WELD_VERTS.md`](WELD_VERTS.md) and is not restated here: collapsed edges,
reaped degenerate faces, adopted duplicate faces, the non-adjacent self-merge
pre-split, and the customdata-on-survivor rules are all the weld contract. What
*this* document adds is the small set of facts true of pointmerge
**specifically**: the two-slot parameter surface (and the slots it pointedly
does **not** have), how the single survivor and the merge point are chosen, the
move-to-target step that precedes the weld, and the divergences from
remove-doubles that are easy to get wrong.

In the operator taxonomy pointmerge is a **destructive forced merge**: like
remove-doubles it mutates the mesh, but unlike remove-doubles it makes the merge
*decision* by fiat (every input vert merges) rather than geometrically.

---

## 1. Parameters

Pointmerge's parameter surface is **two slots**, both inputs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | vert set | (required) | The verts to merge. **All** of them fuse into a single survivor — there is no proximity test, so membership is by inclusion in this set alone. A vert outside the set is never touched. The set is given as a list, and a repeat in it counts (§5). |
| `merge_co` | vec3 | (required) | The world-space point the survivor is moved to **before** the weld runs. This is the one position pointmerge writes; the non-survivors are deleted, so their positions are discarded. |

The mapping to weld-verts is direct and total: pointmerge synthesises a
`targetmap` in which every input vert *but the survivor* maps onto the survivor,
sets the survivor's position to `merge_co`, and runs weld-verts on that map.

### 1.1 What pointmerge deliberately does *not* expose

Pointmerge's slot shape is narrower than every other member of the merge family,
and the omissions are load-bearing for a parity implementation:

- **No `dist`, no `use_connected`.** Pointmerge does not consult geometry. It
  never measures a distance and never floods connectivity. Every input vert
  merges regardless of where it sits or whether it is connected to the others.
  This is the defining difference from remove-doubles
  ([`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md) §1): remove-doubles' whole job is the
  proximity decision; pointmerge has no such decision to make.

- **No `keep_verts`.** Like remove-doubles (and unlike standalone find-doubles),
  pointmerge has no protected set. The survivor is fixed by the §3 rule, and no
  caller-supplied set overrides it.

- **No `use_centroid`.** Weld-verts' `use_centroid` knob
  ([`WELD_VERTS.md`](WELD_VERTS.md) §3.3) would move the survivor to the cluster
  average. Pointmerge **never sets it** — the inner weld runs with
  `use_centroid = false`. The survivor's position is *not* the average of the
  input verts; it is exactly `merge_co`, which the caller supplied and pointmerge
  wrote onto the survivor *before* the weld (§4). The centroid machinery would in
  any case be redundant here: pointmerge has already placed the survivor where it
  wants it.

- **No output slot.** Pointmerge declares **no** `slots_out` at all — not the
  `targetmap.out` that find-doubles emits, not a `region.out`, nothing. Its only
  visible effect is the mutated mesh: every input vert but one removed, that one
  at `merge_co`, incident edges and faces rewritten by the weld. This matches
  remove-doubles' output-less shape ([`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md)
  §1) — the synthesised map is internal and never surfaced.

So the full parameter-to-sub-operator mapping is: `verts` minus the survivor
feeds weld-verts' `targetmap` (every value being the one survivor); `merge_co`
is written onto the survivor's position before the weld; weld-verts' only knob
(`use_centroid`) is hard-wired off.

---

## 2. The structural picture

```
   input verts {a, b, c, d} (positions irrelevant — no proximity test),
   merge_co = m:

        a      b
         \    /          survivor s = a (first in input order, §3);
          \  /           the rest map onto it:
           c            targetmap = { b -> a, c -> a, d -> a }
          /  \           and a is moved to m before the weld.
         d    (m)

   --- (a's position set to m; map fed to weld-verts directly) ---

   weld-verts (WELD_VERTS.md §2/§5) applies the map: every edge spanning two
   input verts collapses (both endpoints land on a); every edge from an input
   vert to an OUTSIDE vert is re-pointed onto a; every face all of whose corners
   are input verts degenerates below 3 distinct corners and is reaped; a face
   with some outside corners rebuilds around a.

        s = a @ m         result: the whole input set has fused to the single
                          survivor a, sitting at the merge point m. Outside
                          geometry that touched any input vert now touches a.
```

The net delta is **weld-verts'** delta ([`WELD_VERTS.md`](WELD_VERTS.md) §2)
driven by a *fully connected* many-to-one map: the number of verts removed is
the number of different input verts less one (every input vert but the survivor), if the input
lists the survivor once. If it lists it again, the survivor goes too (§5). Whether any
faces or edges survive depends entirely on how much of the input set was joined
to outside geometry — a face all of whose corners are input verts vanishes; an
edge between two input verts collapses. None of this is special to pointmerge; it
is the weld contract applied to the degenerate "one giant cluster" map.

---

## 3. Choosing the survivor and the merge point

Pointmerge's only genuinely operator-specific logic is *which* input vert
survives, and it is deliberately the simplest possible rule:

- **The survivor is the first vert in the input set's iteration order.** Walk
  the `verts` slot; the first vert encountered becomes the survivor. Every
  subsequent vert is mapped onto it. There is no check for the survivor itself: a second copy
  of it in the input gives the entry `s → s` (§5).

- **The merge point is written onto that survivor immediately.** As the survivor
  is identified, its position is overwritten with `merge_co`. This happens *as
  the survivor is picked*, before any other vert is examined and before the weld
  runs.

There is **no geometric tie-break** — no centroid-closest, no lower-index, no
distance comparison. The survivor is purely the first element the input iteration
yields. This makes pointmerge's survivor choice an **order-dependent contract**:
a parity implementation must iterate the input set in the same order BMesh's
operator framework yields it, or it will pick a different survivor.

In find-doubles, order decides which verts form a cluster, which cluster takes a vert that
two could claim, and which member survives, and so where the merged vert ends up
([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §3.4 and §4.4). In pointmerge every input vert is in
the one cluster and the survivor's position is always `merge_co`. Order decides only the
survivor's identity: which mesh handle persists, and whose customdata it keeps. §6 says why
that is observable. Its header flags do not depend on the order. The weld merges those of
every input vert into the survivor ([`WELD_VERTS.md`](WELD_VERTS.md) §3.2): it is hidden only
if all of them were, and selected if any was.

```
   input order (a, b, c, d), merge_co = m:

      survivor = a (first)        a's position := m
      b -> a   c -> a   d -> a    (the map; a omitted as a key — it is the value)

   Every value is `a`. `a` is a key only if the input lists it again.
```

---

## 4. The move-to-target step

The one phase pointmerge runs that weld-verts does not is the **move-to-target**:
the survivor's position is set to `merge_co` *before* the weld surgery. This
matters for ordering and for parity:

- It happens **before** the weld, so the weld's edge/face rebuild (which reads
  positions only incidentally — the surgery is topological, not geometric) and
  any downstream normal recompute see the final survivor position.

- It is the **only** position write pointmerge performs. The non-survivors keep
  their own positions right up until they are deleted by the weld's final sweep
  ([`WELD_VERTS.md`](WELD_VERTS.md) §6); those positions are then discarded with
  the verts. Nothing is averaged, blended, or interpolated. The survivor sits
  at `merge_co` and the rest simply vanish onto it.

This is the cleanest contrast with remove-doubles
([`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md) §4): remove-doubles never moves its
survivor (it keeps the chosen input vert's own position), whereas pointmerge
*always* moves its survivor — to a point the caller chose, which need not
coincide with any input vert. A pipeline that wanted "merge everything to the
selection centroid" supplies that centroid as `merge_co`; pointmerge itself does
not compute it.

---

## 5. Edge cases

Most edge cases are inherited from weld-verts; this section lists only those
where pointmerge's forced-merge shape changes or sharpens the inherited
behaviour. For the full surgery catalogue see
[`WELD_VERTS.md`](WELD_VERTS.md) §7.

- **A single input vert.** The first (and only) vert is the survivor; there are
  no other verts to map onto it, so the synthesised map is **empty**. The weld
  on an empty map is a no-op ([`WELD_VERTS.md`](WELD_VERTS.md) §7) — *except*
  that the survivor's position has already been set to `merge_co`. So pointmerge
  with one input vert is a **pure move**: the vert relocates to `merge_co` and
  nothing else changes. This is the one case where pointmerge mutates geometry
  without removing anything.

- **The survivor listed twice.** For `[s, a, s]` and `[s, s, a]` the map is `s → s`, `a → s`.
  The weld deletes every key, so `s` and `a` both go, with every edge and face at either of
  them ([`WELD_VERTS.md`](WELD_VERTS.md) §7). `[s, s]` deletes `s` in the same way. It is not
  the pure move that `[s]` is. If a face visits `s` on two corners that are not neighbours,
  BMesh usually does not return.

- **Another vert listed twice.** `[s, a, a]` maps `a` onto `s` twice. Both entries say the same,
  and the result is that of `[s, a]`.

- **Two input verts joined by an edge.** The survivor is the first; the second
  maps onto it; the edge between them collapses to zero length and is reaped
  ([`WELD_VERTS.md`](WELD_VERTS.md) §5.1). This is exactly an edge collapse to a
  caller-chosen point — the same surgery the high-level collapse operator
  performs, but with the survivor relocated to `merge_co` rather than kept at an
  endpoint.

- **Every input vert is a corner of one face.** All the face's corners
  substitute to the single survivor, so the face degenerates below 3 distinct
  corners and is dropped entirely ([`WELD_VERTS.md`](WELD_VERTS.md) §5.2). A
  triangle, quad, or n-gon all of whose corners are merged vanishes, leaving at
  most the survivor vert at `merge_co`. This is the canonical "collapse a face to
  a point" use.

- **Input verts spanning unconnected components.** Pointmerge does not check
  connectivity, so verts from entirely separate mesh islands fuse into one
  survivor just as readily as connected ones. The weld re-points each island's
  incident geometry onto the survivor independently
  ([`WELD_VERTS.md`](WELD_VERTS.md) §7, non-manifold / arbitrary-map path). This
  is impossible to reach through remove-doubles in connected mode, and reachable
  in spatial mode only if the verts happen to be within `dist`; pointmerge
  reaches it unconditionally.

- **Non-adjacent self-merge inside one face.** If two non-adjacent corners of a
  single face are both in the input set, welding them onto the survivor would
  pinch the face. The weld's §4 pre-split chords the face first
  ([`WELD_VERTS.md`](WELD_VERTS.md) §4); pointmerge inherits this unchanged.

- **Duplicate face after merge.** If the forced merge makes two faces' rebuilt
  corner rings coincide, the weld keeps the pre-existing face and drops the
  rebuilt duplicate ([`WELD_VERTS.md`](WELD_VERTS.md) §5.3). Inherited unchanged.

- **Empty input set.** No survivor, no map, nothing written — a complete no-op.
  (Contrast the single-vert case, which *does* write a position.)

- **`merge_co` coincident with an input vert.** No special case: the survivor is
  still moved to `merge_co` (a no-op move if it was already there) and the rest
  weld on. The result is indistinguishable from supplying that vert's own
  position as `merge_co`.

---

## 6. Equivalence and testing

Pointmerge's observable output is a **mesh**, so two implementations are
compatible iff, for every `(verts, merge_co)` and input mesh, the post-operator
meshes are **isomorphic** per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md).
This is the *composed-mesh* comparison the doubles family also uses
([`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md) §7): the synthesised map is internal
and unobservable, so the mesh is all the caller can see.

Two parity subtleties survive into the mesh comparison:

- **Survivor position is fixed and observable.** Because pointmerge always moves
  the survivor to `merge_co`, the surviving vert sits at exactly that point. The
  canonical position bucketing pins this directly — a regression that forgot the
  move (or that ran the inner weld with `use_centroid = true`, landing the
  survivor on the input average instead) puts the survivor at the wrong location
  and fails the comparison. The move-to-target / centroid-off contract (§4) is
  therefore load-bearing, not cosmetic.

- **Survivor *identity* is order-dependent.** Position is fixed by `merge_co`, but
  *which* input vert keeps living — and therefore which per-vert customdata the
  survivor carries — depends on the input iteration order (§3). Its header flags
  do not: they are merged from every input vert. When the test decorates input
  verts with distinct per-vert customdata, the survivor's surviving CD value is
  observable and order-sensitive. (Pinning this requires the canonical form to
  capture per-vert customdata; the topology-only comparison sees survivor
  *position* but not survivor CD. See the canonical-form coverage note below.)

> **Canonical-form coverage caveat.** The strongest pointmerge pins are
> topology + survivor position, both captured by the standard
> [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) canonical form. A
> *survivor-identity* pin that distinguishes "vert a survived" from "vert b
> survived" when both end at `merge_co` needs the canonical form to capture
> per-vert customdata (or an explicit read-back of the survivor's CD). When the
> A/B harness's canonical form is topology + position only, the survivor-identity
> axis is the natural follow-up, not the first pin.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Forced merge of a whole cluster to the merge point.** The
  `pointmerge_cluster(n, radius)` fixture (a single n-gon face over `n` source
  verts plus a target vert) is the canonical input: merge **all** of the source
  verts to a chosen `merge_co`, the source face degenerates and is reaped, and a
  single survivor remains at `merge_co`. Pins the basic forced merge + the §4
  move-to-target.

- **Merge point is honoured (position pin).** Same fixture, asserting the
  surviving vert lands at exactly `merge_co` — *not* at the input centroid and
  *not* at any source vert's original position. The pin that makes the
  move-to-target / `use_centroid`-off contract observable: a regression running
  the inner weld with centroid on would put the survivor on the average instead.

- **Two-vert collapse to a point.** A `two_quads_shared_edge` (or `tri`) merging
  two adjacent input verts to `merge_co`: the edge between them collapses, the
  adjacent faces lose a corner / reap, and the survivor sits at `merge_co`. Pins
  the edge-collapse path firing through pointmerge with the relocation.

- **Single input vert is a pure move.** One input vert and a `merge_co`
  elsewhere: the vert relocates, no element is removed (§5). The lower-bound
  contrast that isolates the move-to-target step from the weld surgery.

- **A vert listed twice.** The survivor twice, with the copies together and apart, with no
  other vert, and loose. Another vert twice. Each on a face and on wire edges, with merged
  verts that are neighbours on the face and that are not (§5).

- **Disconnected-island merge.** Input verts drawn from two unconnected islands
  (e.g. `loose_verts` or `bowtie`): both fuse into the single survivor regardless
  of connectivity, which no remove-doubles connected-mode run could reach. Pins
  the unconditional-merge contract that distinguishes pointmerge from the doubles
  family.

The cluster-to-merge-point case and the single-vert pure-move case together
exercise the two axes unique to pointmerge: the forced many-to-one map (no
proximity decision) and the move-to-target step (no other operator in the family
relocates its survivor).

---

## 7. Relationship to neighbouring operators

- **weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) is the engine. Pointmerge
  synthesises the trivial all-onto-one map and hands it to weld-verts with
  `use_centroid = false`. Everything about *how* the merge rewrites edges and
  faces is weld-verts', not pointmerge's. Pointmerge's only additions are the
  survivor choice (§3) and the move-to-target (§4).

- **remove-doubles** ([`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md)) is the
  proximity-driven sibling. Both weld to a single output-less mesh, but
  remove-doubles *discovers* clusters by distance and **never moves** its
  survivors, whereas pointmerge merges *everything* and **always moves** the one
  survivor to `merge_co`. The two are mirror images on the move axis: survivor
  stays put vs survivor relocates.

- **find-doubles** ([`FIND_DOUBLES.md`](FIND_DOUBLES.md)) is the map *builder*
  the doubles family uses. Pointmerge bypasses it entirely — there is no
  proximity scan. Its map has one value, the survivor, which is a key only if the input
  lists it twice (§5).

- **collapse** ([`WELD_VERTS.md`](WELD_VERTS.md) §11) welds an edge's two
  endpoints together — the two-input-vert pointmerge case, but keeping the
  survivor at an endpoint rather than moving it to an arbitrary point.

- **pointmerge_facedata** is the customdata-only cousin: instead of merging the
  topology, it averages the per-corner face customdata of a set of loops at a
  shared vertex. It shares pointmerge's "one chosen target, the rest fold onto
  it" framing but operates on loop customdata, not on the radial-edge topology,
  and performs no weld.
