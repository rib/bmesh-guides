# Offset edge loops

This document describes the **offset-edge-loops** operation: BMesh's
"lay a parallel edge loop down on each side of a selected edge loop, *changing
only topology*" tool. It is the topology kernel under the editor's "Offset Edge
Loops" / "Offset Edge Slide" command. Hand it a connected run of edges (an edge
loop, or any edge selection), and it inserts the new wireframe that *would*
flank that selection — one parallel rail on each side — without moving anything:
the new verts land on existing edges and the new loops sit coincident
with the input until a follow-up edge-slide pushes them apart.

That last point is the operator's defining restriction and the source of most of
its subtlety. **Offset-edge-loops never displaces a vertex.** Every vert it
creates is dropped onto an existing edge at its selection end (parameter
`t = 1.0` measured from the far endpoint, see §3.3), so geometrically the
new loop is *coincident* with the
selection it flanks. The operator's entire job is to install the **connectivity**
of the offset rails; positioning them is left to a separate edge-slide pass that
the caller runs afterwards. An A/B comparison therefore pins **topology and
incidence**, not vertex displacement — the new verts sit on top of old ones until
slid (see §8).

Unlike a true loop-cut ([`SUBDIVIDE_EDGERING.md`](SUBDIVIDE_EDGERING.md), which
cuts *across* a ring of quads and slides the cut to a parameter), offset-edge-loops
runs *alongside* the selection: it splits the **transverse** edges that cross the
selected loop, then re-splits the faces those edges border so each flanking rail
becomes a real edge loop. The two operations are duals — loop-cut adds a loop
perpendicular to a face ring; offset adds loops parallel to an edge run — and they
share the per-face split machinery of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8 (the
split-edge-make-vert and split-face-make-edge Euler operators, exposed as
`BM_edge_split` / `BM_face_split` / `BM_face_split_n`).

---

## 1. Parameters

| Slot | Direction | Type | Default | Meaning |
|---|---|---|---|---|
| `edges` | in | edge set | (required) | The edge selection to flank. Typically a connected edge loop, but any edge subset is accepted; the operator works on whatever transverse junctions the selection creates (§3.1). |
| `use_cap_endpoint` | in | bool | `false` | Controls what happens at the **open ends** of the selection. When `true`, the parallel rails are carried around the endpoint, capping the loop with a short connecting edge. When `false`, the endpoint is left open — the rails stop at the junction and the would-be cap vert is dissolved away (§5). |
| `edges.out` | out | edge set | — | The set of **new** edges created by the operator — the segments that make up the inserted parallel rails (and, when `use_cap_endpoint`, the cap edges). This is the operator's only output buffer; it is framework plumbing for selection flush, and downstream consumers may treat it as a set, not an ordered list (per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)). |

There is **no cut-count slot.** A single invocation inserts exactly **one
parallel rail on each flanked side** of the selection. The editor's "number of
cuts" control is realised by *re-invoking* the operator (or by a separate
loop-cut pass), not by a parameter here — the BMOP itself is the one-loop
primitive. An implementor reproducing a multi-loop offset composes repeated
single-loop offsets; the per-invocation contract documented below is the unit of
parity.

There is **no offset-distance / factor slot either**, for the reason given in the
introduction: the operator changes topology only and places every new vert at
`t = 1.0` on its host edge. Distance is a downstream edge-slide concern.

---

## 2. The structural picture

The cleanest case is a straight run of selected edges cutting across a strip of
quads. Below, the selected edges are the **interior horizontal** edges of a 3×3
grid's middle row (drawn `=`); offset-edge-loops drops a parallel rail just above
and just below that row.

In the AFTER picture the two new rails are drawn as `·` rows immediately above
and below the selected `o===o` row — but that vertical gap is **only for
legibility**. Every new rail vert is *coincident* with the selection vert
directly beside it (`t = 1.0`, §3.3); the rails truly sit **on top of** the
selection row until a later edge-slide pushes them apart. Read each `·` as
sitting on the `o` it is drawn next to.

```
   BEFORE (selected edges marked =):        AFTER (two coincident rails, · = new verts):

   o---o---o---o                            o---o---o---o
   |   |   |   |                            |   |   |   |
   o---o---o---o                            o---o---o---o
   ‖ = ‖ = ‖ = ‖   <- selected row          ·=·=·=·=·=·=·   <- upper rail (coincident w/ selection row)
   o===o===o===o                            o===o===o===o   <- selected edges (unchanged identity, same row)
   |   |   |   |                            ·=·=·=·=·=·=·   <- lower rail (coincident w/ selection row)
   o---o---o---o                            o---o---o---o
                                            |   |   |   |
                                            o---o---o---o
```

(The `·` rails and the `o===o` selection row above are drawn on three separate
text lines, but all three lie in the same place, to within the rounding of §3.3:
each `·` lands on the `o` it flanks. The split is topology-only, no displacement.)

Each **transverse** edge — a `|`/`‖` edge that *crosses* the selected run, i.e.
an untagged edge incident to a vert that the selection also touches — is split
once, dropping a new vert (`·`) onto it. The faces those transverse edges border
are then re-split so the new verts are joined into a continuous rail running
parallel to the selection. The selected edges themselves keep their identity and
position; the rails are laid **coincident** with the selection — one new rail
vert on top of each selection vert — and are separated from it only by the
follow-up edge-slide.

The reason the operator only cares about a special subset of verts is junction
geometry. Consider one selected vert and the edges around it:

```
        untagged (transverse)
              |
              |
   tagged ----o---- tagged        a "mixed" vert: incident to both a
   (selected) |     (selected)    tagged edge and an untagged edge.
              |                    This is where a rail must turn off
           untagged                the selection.
```

A vert all of whose incident edges are tagged (a purely *interior* selection
vert) needs no rail turn-off there; a vert with no tagged edge is not on the
selection at all. Only a **mixed** vert — one touching *both* a tagged and an
untagged edge — is a junction where the parallel rail must branch off the
selection. These mixed verts are the operator's working set (§3.1).

---

## 3. The algorithm

The operator runs in four phases over the selection: tag and collect, filter to
mixed verts, split the transverse edges, then re-split the touched faces into
rails. A fifth optional phase trims the endpoint caps.

A single bit of bookkeeping threads through all phases: **new verts are
detected by index.** Before any surgery the operator refreshes every existing
vert's index and the freshly-created verts are left with the sentinel index
`-1`. Throughout the later phases, "is this vert one I just made?" is answered by
"is its index `-1`?" — there is no separate flag for it. An implementor needs an
equivalent "newly created this call" marker on verts.

### 3.1 Phase 1 — tag the selection, collect candidate verts

Clear the working tag on all verts, edges, and faces. Walk the `edges` input;
for each selected edge, set its tag and push both its endpoints onto a candidate
list (de-duplicating: a vert already tagged is not pushed twice). After this
pass the candidate list is every vert touched by the selection, and every
selected edge carries the tag.

### 3.2 Phase 2 — filter to mixed (junction) verts

Walk the candidate list. For each candidate vert, scan its incident edges and
note whether it sees any *tagged* edge and any *untagged* edge. Keep the vert
only if it sees **both**; drop it otherwise. (A vert seeing only tagged edges is
interior to the selection; one seeing only untagged edges cannot occur here
because every candidate came from a tagged edge, but the both-required test
states the intent.) The survivors are the **mixed verts** of §2 — the junctions
where a rail turns off the selection.

If, after filtering, no mixed vert remains (the selection had no transverse
edges at all — e.g. it was a closed loop bounding nothing, or an isolated wire
run), the operator has nothing to flank and returns the mesh unchanged.

### 3.3 Phase 3 — split the transverse edges

For each mixed vert `v`, walk its incident edges again:

- For each **untagged** (transverse) edge `e` at `v`: tag every face incident to
  `e` (these are the faces a rail will cross, marked for the re-split phase),
  then split `e` at parameter `t = 1.0` measured *from `v`'s far endpoint* — i.e.
  the new vert lands at `v`'s position, coincident with `v`. This is the
  split-edge-make-vert Euler operator of
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8: `e` keeps one
  half, a new edge takes the other half, and a new vert (index `-1`) is inserted.
  Because `t = 1.0` from the far end, the new vert is positioned *on top of* `v`
  — this is the "topology only, no displacement" property (the introduction): the
  rail is laid coincident and slid later.

  Coincident here means to within rounding. The cut computes each coordinate of
  the new vert as `far + (row - far)` in single precision, where `far` is the far
  endpoint's coordinate and `row` is `v`'s, and no later step replaces the result.
  With `far = 1000.1` and `row = 0.1`, the difference rounds to `-1000.0` and the
  new coordinate is `0.099975586`. Do not write `v`'s position over it.

  The new vert takes its stored normal and its flags, except selection, from the
  far endpoint, because the cut is measured from there. Its layers come from `v`
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10, §10.1).
- For each **tagged** edge at `v`: leave it alone, but count it.

The tagged-edge count per mixed vert distinguishes a **through junction** (two or
more tagged edges — the selection passes straight through `v`) from an
**endpoint junction** (exactly one tagged edge — the selection *ends* at `v`).
Mark endpoint junctions; they drive the cap logic in §5.

After this phase every transverse edge incident to a mixed vert carries a new
coincident vert, and every face a rail will cross is tagged.

### 3.4 Phase 4 — re-split the touched faces into rails

Now walk the loops of every mixed vert and, for each loop whose face is tagged
and is *not* already a triangle, split that face so the new transverse verts are
joined by a real edge — the rail segment. The split chosen depends on the face's
shape and on how many of its corners are new verts. Let `l` be the loop at the
mixed vert inside a tagged face `f`:

**Case A — both flanking corners are new (a quad after two transverse splits).**
If `l.next.v` and `l.prev.v` are *both* new verts (index `-1`), the rail passes
straight across `f` between them. Split `f` from `l.prev` to `l.next`
(split-face-make-edge, §8 of the structure guide); the new edge is the rail
segment. Tag the new edge for the output buffer. This is the bread-and-butter
case — every quad the selection's interior row crosses splits this way, yielding
the `o-·-o` rail rungs of §2.

```
   tagged face f (was a quad):           split l.prev -> l.next, cutting off l.v:

   l.v(o) ------- l.next(·new)        l.v(o) ------- l.next(·new)
     |                 |                 |             /  |
     |        f        |       split     |         /      |    new edge = rail segment
     |                 |       ---->     |     / rail     |    (the l.prev -> l.next diagonal)
   l.prev(·new) ------ o               l.prev(·new) ----- o
```

`l.v` (top-left) is the **mixed vert itself** — an *existing* vert, not new.
Only the two flanking corners `l.next.v` and `l.prev.v` are new (the `·new`
verts dropped by the two transverse splits at this quad). The split edge runs
`l.prev` → `l.next` as a diagonal, slicing the `l.v` corner off into its own
triangle; that diagonal *is* the rail segment. (The fourth corner, opposite
`l.v`, is whatever existing vert the quad already had.)

**Case B — a longer face, the selection runs along one of its sides (an n-gon,
`n > 4`).** When the face is bigger than a quad and exactly one of `l`'s flanking
edges is tagged (`l.e` tagged XOR `l.prev.e` tagged — i.e. the rail enters `f` on
a transverse edge while the selection runs *along* one of `f`'s sides rather than
straight across a single quad), the rail has to be threaded along that whole
side. This is the case where the chord misreading bites, so state the postcondition
first and the mechanism second.

**Postcondition (the invariant to match).** The rail laid across `f` is a
**multi-segment chain**, with **one rail vert dropped coincident with every run
vert along the side the selection occupies** — interior through-junctions
included, *not* stepped over. If the selection runs along a side touching run
verts `r0, r1, …, rk` (in order along the rim), the rail is the chain

```
   near-r0 → on-r1 → on-r2 → … → on-r(k-1) → near-rk
```

with a coincident rail vert at *each* interior run vert `r1 … r(k-1)` and an
end rail vert dropped coincident with each end run vert `r0` and `rk` (also at
`t = 1.0`, per §3.3). The `near-` label on the two end verts marks their *role*
— a chain endpoint, where the selection terminates the rail — not a non-coincident
inset position. An interior rail vert is given its run vert's position
unchanged, and an end rail vert lies on its run vert to within the rounding of
§3.3. It is emphatically **not** a single
`near-r0 → near-rk` chord that skips the interior run verts — that under-produces
by exactly one rail vert and one rail segment per interior junction.

**Mechanism (why the interior rail verts appear).** Only `l.next.v` need be new
to enter the branch (the transverse split at `l`'s mixed vert dropped it). The
operator then looks two corners back:

  - If `l.prev.prev.v` is also new, the side spans just one interior corner, so a
    single split from `l.prev.prev` to `l.next` lays the whole rail. Untag `f`.
  - Otherwise the side runs further along the rim, so the operator **walks
    backwards** along `f`'s loop cycle from `l.prev`, collecting the position of
    every consecutive new vert until it reaches a non-new vert. It then performs a
    **multi-vertex face split** (the `BM_face_split_n` conceptual anchor,
    [`../BMESH_API.md`](../BMESH_API.md)): it first cuts
    a single new edge from the back-stop corner to `l.next`, then **subdivides
    that new edge once per collected position**, dropping a fresh coincident vert
    at each. Those subdivision verts are the interior rail verts — one per
    through-junction the side crosses. Tag every segment of the resulting chain
    for the output, and untag `f`.

The subtlety the chord reading missed: the interior rail verts are **not** the
transverse-split verts collected by the walk (those came from edges crossing the
*selection*, which on an n-gon side may all live on the opposite, quad-flanked
rail). The interior rail verts are created *by the face split itself* — the
split-edge-make-vert sub-steps that subdivide the rail edge place a coincident
vert at every run vert the side passes through, so the rail threads run vert `r1`,
`r2`, … on the way across rather than chording over them. The count the walk
collects is exactly the number of intermediate coincident verts to insert; a chord
inserts zero and is wrong whenever the side is longer than two run verts.

The note worth carrying: because a through junction is always reached from *both*
sides as the loops are walked, the backward walk in one direction suffices — the
operator never needs a symmetric forward walk, since the opposite mixed vert's
pass covers the other direction.

```
   tagged n-gon f, selection runs along its TOP side r0–r1–r2–r3
   (·new = coincident rail vert; the rail must thread on-r1 and on-r2):

   r0 === r1 === r2 === r3        <- selected run along f's top side
    \                     /          (each rk also flanked by the rail)
     a ----------------- b        <- f's far rim (existing verts)

   AFTER the Case-B split — lower rail is a 3-SEGMENT chain, NOT a chord:

   r0 === r1 === r2 === r3
   ·near ·on   ·on   ·near        <- rail verts: near-r0, on-r1, on-r2, near-r3
    \  \   |     |    /  /            (each · coincident with the rk above it)
     \  ·near—·on—·on—·near /         rail chain: near-r0 → on-r1 → on-r2 → near-r3
      a ------------------- b         (three segments, one rail vert per junction)

   WRONG (the chord misreading — steps over r1, r2):

   r0 === r1 === r2 === r3
   ·near               ·near        <- only the two end rail verts; r1, r2 skipped
    \  \              /  /
     \  ·near————————·near /         rail chain: near-r0 → near-r3  (ONE segment)
      a ------------------- b         — under-produces 2 verts + 2 edges here
```

**Triangles are skipped here.** A tagged face that is already a triangle is not
re-split in this phase (the `l.f.len != 3` guard) — a transverse split that
turned a quad into a triangle-plus-quad already placed the rail edge; there is no
further interior edge to add. This is also why the §3.3 split is `t = 1.0`
(coincident) rather than a midpoint: it keeps the touched faces' shapes
predictable for this dispatch.

### 3.5 Output

The new edges tagged across §3.4 (and the cap edges of §5, when capping) are
collected into `edges.out`. These are exactly the rail segments — the inserted
parallel-loop edges. No verts or faces are reported in the output buffer; the
new verts are reachable from the new edges.

---

## 4. Element deltas

For one transverse edge crossed by the selection, the operator adds:

- **+1 vert** — the coincident new vert dropped on the transverse edge (§3.3).
- **+1 edge** for the transverse split (the far half), **+1 edge** for the rail
  segment that joins it across the face (§3.4).
- **+1 face** per face that a rail fully crosses (each Case-A / Case-B split
  raises the face count by one).

**A Case-B n-gon side adds one extra vert and one extra rail segment per interior
through-junction.** A quad in Case A contributes one rail vert and one rail
segment, because the rail crosses it between exactly two new flanking verts. A
single n-gon whose side carries the selection across `k` run edges (so `k+1` run
verts on that side, of which `k-1` are interior through-junctions) is split
**once** — it gains one face — but its rail is the §3.4 multi-segment chain: it
drops a coincident rail vert at *every* run vert on that side, so it adds **`k+1`
rail verts and `k` rail segments** along that one face, not the two-of-each a quad
would. Reading the n-gon rail as a single chord (one segment, two end verts) is
the parity bug §3.4 Case B guards against: it under-produces by exactly `k-1`
verts and `k-1` edges — one of each per interior through-junction stepped over.

For the straight-run picture of §2 (a selection of `k` collinear interior edges
crossing `k+1` transverse edges per side, flanked on both sides by quads), the
rails add roughly `2(k+1)` verts and a comparable number of edges and faces — the
exact count depends on how many faces each rail crosses and on the cap setting.
When one flanking side is a single n-gon instead of a band of quads, that side
still contributes its full `k+1` coincident rail verts and `k` rail segments (per
the previous paragraph) even though it is only **one** face split. The
load-bearing invariant for parity is therefore not a single closed-form count but
the **incidence structure**: each rail is a connected edge run parallel to the
selection threading a coincident vert at *every* run vert it flanks (interior
through-junctions included), and the touched faces are split exactly once per rail
crossing (§8).

A through junction crossed on both sides contributes its splits on both sides; an
endpoint junction contributes a cap or an open end per §5.

---

## 5. Endpoint caps (`use_cap_endpoint`)

The open ends of the selection are where the two flanking rails would otherwise
dangle. An **endpoint junction** (a mixed vert with exactly one tagged edge,
§3.3) is the last vert of the selection on that end. What happens there is the
`use_cap_endpoint` decision:

- **`use_cap_endpoint = true` — cap the loop.** The rail is carried around the
  endpoint: the would-be cap vert and its connecting edge are kept, so the two
  rails are joined by a short cap edge across the end of the selection. The face
  split that produces the cap edge runs exactly as the Case-A split of §3.4 (the
  endpoint's tagged face is split between its two new flanking verts). Visually
  the offset loop is *closed* around the end:

```
   use_cap_endpoint = TRUE          the rails meet around the endpoint:

         upper rail
   ·----------o
   |          ‖
   |          ‖ <- selected edge ending here
   |          ‖
   ·----------o
         lower rail
        ^
        cap edge joins the two rails around the open end
        (left ·----· is the kept cap edge; o = the selection's end vert)
```

- **`use_cap_endpoint = false` — open the loop (default).** The cap is removed.
  The face split at the endpoint is **suppressed** (the §3.4 Case-A split is
  guarded by "cap requested *or* this is not an endpoint"), so no cap edge is
  created there. Then, in a cleanup pass, any new (index `-1`) vert that ended up
  as a **2-valence edge-pair vert** dangling off the endpoint is dissolved by the
  join-edge-kill-vert Euler operator
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8) — merging its
  two collinear edge halves back into one and removing the stray cap vert. The
  rails stop cleanly at the junction instead of wrapping around it:

```
   use_cap_endpoint = FALSE         the rails stop, no cap edge:

         upper rail
   ----------o
             ‖
             ‖ <- selected edge ending here
             ‖
   ----------o
         lower rail
        ^
        the two rails dangle open here — no cap edge, and the would-be cap
        vert has been dissolved away (its two collinear halves merged back)
```

The only visible difference from the TRUE picture is the **left side**: TRUE
keeps the vertical `·----·` cap edge (and its two cap verts) joining the rails;
FALSE removes both, so the upper and lower rails simply end as open stubs. The
`o===o` selection edge and everything to its right are identical under both
settings.

This cleanup is deferred and batched: while scanning a mixed vert's incident
edges the operator collects the qualifying cap verts (2-valence, new, on the far
end of an incident edge) and dissolves them *after* the scan, so the dissolve
never mutates the edge fan it is still iterating. An implementor should likewise
gather-then-kill rather than killing mid-iteration.

`use_cap_endpoint` only ever affects the **endpoint** junctions; interior /
through junctions are split identically under both settings. A fixture whose
selection has no open end (a closed selected loop) is therefore *insensitive* to
`use_cap_endpoint` — both values produce the same mesh, which makes such a
fixture useless as the parameter's contrast (§8).

---

## 6. Degenerate and edge cases

- **Empty edge set.** No edge is tagged, no candidate vert is collected, the
  mixed-vert set is empty, and the operator returns the mesh unchanged with an
  empty `edges.out`.
- **No mixed verts (selection has no transverse edges).** If every candidate
  vert sees only tagged edges — e.g. the selection is a closed loop that bounds
  no faces on the offset side, or an isolated wire run with no crossing edges —
  the §3.2 filter empties the working set and the operator returns unchanged
  (the §3.2 early-out). There is nothing to flank.
- **A selected wire edge (no incident faces).** Its endpoints can still be mixed
  verts (if a transverse *faced* edge meets them), in which case the transverse
  edges are split as usual; but a wire edge contributes no face to the §3.4
  re-split, so no rail segment crosses it. A purely-wire selection with only wire
  transverse edges yields the split verts but no rails — and under
  `use_cap_endpoint = false` those split verts are dissolved straight back, so a
  wire-only selection is effectively a no-op.
- **Triangle in the touched-face set.** Skipped by §3.4's `len != 3` guard — a
  triangle already carries its rail edge after the transverse split, so it gets
  no further interior split.
- **Large face / fan crossed by several transverse splits.** Handled by the
  Case-B backward walk of §3.4: all the new verts on that face's rim are threaded
  by one multi-vertex face split into a single rail chain.
- **Non-manifold transverse edge** (a transverse edge with three or more
  incident faces). The split-edge-make-vert step is radial-cycle-preserving and
  splits it like any other (§3.3); each radial face is then a candidate for the
  §3.4 re-split. The rail crosses every radial face that the §3.4 dispatch
  selects; the operator does not special-case the spine beyond the standard
  per-face split. (This is a lightly-exercised corner — see §8 for the matrix
  note.)
- **Selection that is a single isolated edge** with no transverse edges at its
  endpoints (both endpoints purely on tagged edges, which for a lone edge means
  both are degree-1). No mixed vert survives the §3.2 filter, so the operator is
  a no-op — there is nothing alongside to offset.

---

## 7. Attribute interpolation

Each new transverse-split vert is created by the split-edge-make-vert Euler
operator at `t = 1.0` from the far endpoint, so its per-vert customdata is the
linear blend of the host edge's two endpoints at `t = 1.0` — i.e. it inherits the
attributes of the **coincident** selection vert, as a
degenerate edge of the §7-style two-source blend used throughout
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §7.2. Loops gaining the new vert as a
corner take per-loop customdata interpolated along their edge at `t = 1.0`,
landing on the corresponding selection-vert loop's values. The rail-segment edges
created by the §3.4 face splits take their per-edge customdata from the face
split's standard rule (the new edge interpolates from the loops it is threaded
between). Because the operator is topology-only and places verts coincident, the
attribute result is the natural "duplicate the selection vert's attributes onto
its rail vert" — there is no displacement-driven re-interpolation.

A layer whose type does not interpolate is copied instead, and the two kinds of
new vert copy from different places:

- **Transverse-split vert (§3.3).** The vert copies the selection vert it lies on.
  The split is measured from the transverse edge's far endpoint, so this is the
  `t >= 1` case of
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1. Each new
  corner copies the corner before it in its own face. In a face that runs along
  the edge away from the selection vert, that is the corner at the selection vert.
  In a face that runs toward it, it is the corner at the edge's far endpoint.
- **Interior rail vert (§3.4, Case B).** The n-point face split inserts these, and
  each one copies the vert the split ends at, `l.next.v`. That is the
  transverse-split vert on the mixed vert `l.v`, so every interior rail vert of
  the chain holds `l.v`'s value, not the value of the run vert it lies on. In each
  of the two faces its corner copies the corner at the end of the rail where that
  face's run along the rail starts. Layers that interpolate are blended again from
  the face as it was before the split, at the run vert's position
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3, *Wrappers*).

As elsewhere, an A/B test that decorates the fixture with a UV (or other CD)
layer only pins the interpolation axis if
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)'s canonical form (i.e.
`bmesh-compat-tests/src/canonical.rs`) actually compares that layer kind;
otherwise the comparison pins topology only.

---

## 8. Equivalence and testing

Two offset-edge-loops implementations are compatible if, for every
`(edges, use_cap_endpoint)` pair and every input mesh, the post-offset meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Element-identity reshuffling.** Which half of each split edge keeps the
  original identity, which side of a face split is the "new" face, and the
  iteration order of `edges.out` all depend on split order and are tolerated by
  the canonical comparison. What is pinned is the **incidence**: the set of rail
  verts (each coincident with its selection vert), the rail edges' connectivity,
  and every touched face's loop-cycle membership after the splits.
- **Coincident placement.** Every new vert lands at `t = 1.0` on its host edge,
  i.e. on top of the selection vert it flanks. The canonical position comparison
  sees the new vert at an existing vert's coordinates, or off them by the rounding
  of §3.3. This is expected, since the rail is laid coincident and only slid by a
  later pass.
  Tests pin topology and incidence, **not** a non-trivial displacement (there is
  none, §1).
- **Cap presence under the parameter.** The load-bearing contrast for
  `use_cap_endpoint` is whether the endpoint cap edge exists: `true` keeps a cap
  edge joining the two rails around the open end; `false` suppresses the split
  *and* dissolves the cap vert, leaving the rails open. A backend that ignored
  the flag would produce one of the two regardless and fail the other's fixture.

**Oracle requirement (FFI).** Offset-edge-loops has no faithful proxy among the
existing shims: it is neither a pure edge split nor a pure loop cut, and its cap
behaviour and transverse-junction filtering are unique to it. The A/B oracle must
call BMesh's dedicated `offset_edgeloops` BMOP directly (a `bms_offset_edgeloops`
shim taking the `edges` buffer and the `use_cap_endpoint` bool, returning — or at
least running — the offset). No combination of `subdivide_edgering`,
`subdivide_edges`, or `bisect_edges` reproduces the rail-with-cap topology.

Strong A/B cases to cover (building on the fixtures in
`bmesh-compat-tests/src/fixtures.rs`):

- **Grid interior row, both rails (headline).** `grid_3x3_faces` (or
  `grid_5x5_faces`), select the interior horizontal edge run. Pins §2 / §3: two
  parallel rails appear, one above and one below the selection; every transverse
  edge gains a coincident vert and every crossed quad is split once. This is the
  Case-A bread-and-butter row.
- **`use_cap_endpoint = true` on an open selection.** Same grid, an interior run
  that *ends* inside the grid (an open-ended selection), `use_cap_endpoint =
  true`. Pins §5: the rails are joined by a cap edge around the endpoint
  junction.
- **`use_cap_endpoint = false` (contrast).** Identical fixture and selection,
  `use_cap_endpoint = false`. Pins §5's open-loop path: the endpoint split is
  suppressed and the cap vert dissolved, so the rails stop open. This is the
  contrast pin that makes the `true` row meaningful — without it a backend that
  always (or never) caps still passes the other case.
- **Closed selected loop (cap-insensitive).** A selection forming a closed loop
  with faces on both sides. Pins that interior/through junctions are split
  identically under both `use_cap_endpoint` values (the flag only touches
  endpoints, §5) — a cross-check, not a contrast.
- **n-gon crossed by the rail (Case-B walk-back).** A fixture with a face larger
  than a quad on the offset side (e.g. a pentagon or hexagon adjacent to the
  selection), so the §3.4 backward walk threads the rail across several new verts
  in one face split.
- **Triangle in the touched set.** A fixture mixing a triangle into the offset
  side, pinning the §3.4 `len != 3` skip (the triangle is not further split).
- **Empty / no-mixed-vert no-ops.** Empty `edges`, and a closed loop bounding no
  faces, both pinning the §6 early-outs (mesh unchanged, empty `edges.out`).
- **Non-manifold transverse edge.** `nonmanifold_book(3)`-style spine as a
  transverse edge, pinning the §6 radial-cycle-preserving split (lightly
  exercised; flag in the matrix).

The headline and cap-contrast rows are the parity-critical pair; the rest broaden
coverage of the §3.4 dispatch and the §6 degenerate paths.

---

## 9. Complexity

For a selection of `E` edges touching `V` candidate verts, of which `M` are mixed:

- **Tag + collect:** O(`E`).
- **Filter:** O(`V` · max edge-degree) — each candidate scans its edge fan once.
- **Transverse splits:** O(`M` · degree) edge splits, each O(1) amortised
  (radial-cycle-preserving local surgery).
- **Face re-splits:** O(`M` · degree) face splits; the Case-B backward walk adds
  a term linear in the crossed face's perimeter, but each face is walked once.
- **Cap cleanup:** O(`M`) join-edge-kill-vert calls under `use_cap_endpoint =
  false`.

No global search and no fixed-point iteration: a constant number of forward
passes over the selection's local neighbourhood. Persistent allocations are the
candidate-vert stack and the output edge buffer.

---

## 10. Inverse

Offset-edge-loops' inverse is to **dissolve every inserted rail edge and rail
vert**: each rail segment is a §3.4 face-split edge whose removal rejoins the two
fragments ([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md)), and each rail vert is a
2-valence edge-pair vert after the rail edges are gone, so dissolving it merges
its transverse halves back into the original transverse edge
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)). Because the operator only ever splits
(never welds, except the §5 cap cleanup which is itself a dissolve), removing the
`edges.out` set and the coincident verts they bound restores the original mesh —
exactly when `use_cap_endpoint = false`; with `use_cap_endpoint = true` the cap
edges are part of `edges.out` and dissolve too. The inverse is clean for any
selection because no face is ever merged into a non-original shape — every new
face is a fragment of an original face on a rail crossing.
