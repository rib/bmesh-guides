# 6. Re-stitching the incident faces

This is where the corner is actually cut off. Each face `f` that had `v` as a
corner is rewritten so that the single corner vertex `v` is replaced by the
**two ring verts** of `f`'s two edges that met at `v`.

> **"Rewritten" is a statement about the *result*, not the mechanism.** The
> operator does not mutate `f`'s loop cycle in place. It **constructs a new face**
> from the new corner list — through the *same* shared face-construction step every
> minted bevel face goes through, with `f` itself as the template — and `f` stays
> alive until every new and rebuilt face in the whole operation has been built,
> after which the originals are killed as a batch and then the beveled verts are
> freed (§5.2.1 fact (c), §6.3). This matters for two reasons and is easy to lose:
> the attribute blends of §5.2 read `f` **pre-bevel** as their donor (§5.2.1 fact
> (a)), and a face touching *two* beveled corners is rebuilt exactly **once**, with
> both corners already expanded. An in-place rewrite gets the topology right and
> the customdata systematically wrong.

## 6.1 The interior (closed-fan) case

For an interior vertex, every incident face `f_i` is bounded by two consecutive
incident edges `e_i` and `e_(i+1)` (§3.2). In `f_i`'s boundary loop the corner
sequence `… , prev, v, next, …` runs through `v` between the two neighbours on
those two edges — and **which neighbour is which is fixed by §3.2, not free**:
`f_i` is by definition the face that *leaves* `v` along `e_i`, so in `f_i`'s own
winding `next` lies on `e_i` and `prev` lies on `e_(i+1)`. The re-stitch replaces
the single `v` with the pair `r_(i+1), r_i` — in **that** order, which is the one
that keeps `f_i`'s winding, because the edge that replaces each original edge
ends on that edge's own ring vert (§6.2's picture), so the ring vert adjacent to
`next` must be `next`'s own edge's ring vert, `r_i`:

[![Before the cut, f_i enters v on e_(i+1) and leaves on e_i. After the cut, f_i crosses the chamfer from r_(i+1) to r_i and the cap crosses it in reverse.](../../assets/illustrations/bevel-chamfer-winding-light.webp)](../../assets/illustrations/bevel-chamfer-winding-light.webp)

*Three triangles meet at `v`. A one-segment bevel cuts each spoke 1.6 units
from `v`, leaving three quads around a triangular cap. The inset arrows
follow the face boundaries. In both views `f_i` closes along the outer
edge from `next` to `prev`. The cap runs from `r_i` to `r_(i+1)`, then
through the third ring vertex and back to `r_i`.*

<details markdown>
<summary>Text diagram</summary>

```
   face f_i before:   ... prev --- v --- next ...
                                  /   \
                       (on e_(i+1))   (on e_i)      <- f_i LEAVES v along e_i

   face f_i after:    ... prev --- r_(i+1) --- r_i --- next ...
                                      \______________/
                                       the chamfer edge (r_i, r_(i+1)),
                                       shared with the cap face — and traversed
                                       here in DESCENDING ring order, which is
                                       why the cap, running ASCENDING (§5.1),
                                       crosses it the opposite way
```

</details>

So each interior incident face gains **one corner per disk step it spans** (one
extra vertex in its boundary) and one chamfer edge per step, and those chamfer
edges are the edges it shares with the cap face. In the ordinary case a face spans
exactly one step and so gains exactly one corner and one edge, `(r_i, r_(i+1))`.
The **one** exception in the whole of §3–§6 is the closed-fan wire host of §7.2.1:
a wire's ring vert is slotted between two spokes that *do* share a face, so that
face spans two steps — it picks up **three** ring verts and has **two** chamfer
edges (traversed, in the host face's winding, `r_(i+1) → r_wire → r_i`, the same
descending sense as the ordinary one-step case). Everything else here is unchanged, including the
manifold conclusion: after the walk, every chamfer edge is on exactly two faces —
its incident face and the cap — so the result is manifold (§5.1).

## 6.2 The boundary (open-fan) case — the ring still closes, and it is still capped

When `v` lies on a mesh boundary, its incident edges form an **open** fan: two of
its spokes are boundary edges and the sector between them carries no face. The
tempting conclusion — "so the ring is an open chain and there is nothing to cap"
— is **wrong from valence 3 up**, and it is the single most expensive mistake an
implementor of this operator can make. It happens to be true at valence 2, which
is why it survives casual testing (a grid *corner* is valence 2; a grid *edge
midpoint* is valence 3).

**The rule.** The ring is the **disk cycle** of `v`, and a cycle has no ends. The
open fan does not open the ring — it merely means that one step of the ring, the
one that crosses the faceless **gap**, has no incident face on its
edge. So:

- Every incident face is re-stitched exactly as in §6.1, and has the chamfer edge of
  its own sector as a side.
- The ring is **closed** across the gap by one further edge, `(r_(n−1), r_0)`, which
  no re-stitched face uses.
- The whole ring — all `n` ring verts, the `n − 1` chamfer edges and the one gap
  edge — is **capped by an n-gon**, exactly as for an interior corner (§6.1).

Counts, therefore, are the interior counts: `+(n−1)` V, `+n` E, `+1` F (§2.3). At
valence 2 the "cap" would be a two-corner polygon and is not minted, the ring is
the single chamfer edge, and the deltas collapse to `+1 / +1 / +0` — the
degenerate case the old, wrong rule was accidentally right about.

**What the cap spans.** The cap is exactly the region the re-stitch cut away:
the union of the `n − 1` corner wedges (each rebuilt face's triangle
`r_i, v, r_(i+1)`), closed off across the gap by the straight chord
`r_(n−1) — r_0`. Traversed as a polygon, its boundary is "chamfer, chamfer, …,
chamfer, chord". Because the chord replaces the two-segment path
`r_(n−1) → v → r_0` along the boundary, the boundary of the mesh is itself
chamfered at `v`: it leaves the old boundary line and cuts the corner. When the
two boundary spokes are collinear (the common case: a vertex in the middle of a
straight boundary run) the chord lies *on* the old boundary line and the cap is
degenerate-free and flush; when they meet at an angle, the chord cuts across the
boundary corner and the mesh's outline changes there — that is intended.

```
   BOUNDARY VERTEX v, valence 3. Spokes e_0, e_1, e_2 in disk order; faces
   f_0 (spanning e_0..e_1) and f_1 (spanning e_1..e_2). The sector from e_2
   back round to e_0 carries no face — that is the GAP.
   Drawn as seen from OUTSIDE the surface, so the disk order e_0 → e_1 → e_2
   runs CCW on the page: right, then up, then left.

   before:                        after:

           e_1                                  e_1   <- e_1 SURVIVES, its
            |                                    |    v-end re-pointed
            |                                    |    onto r_1
      f_1   |   f_0                             r_1
            |                         f_1'     /   \     f_0'
            |                                /  cap  \
   ---------v---------              ----- r_2 --->--- r_0 -----
   e_2             e_0                    e_2         e_0
                                     (e_0 and e_2 survive too, re-pointed
        (gap below)                   onto r_0 and r_2)

   3 ring verts, 3 ring edges: the chamfers r_0—r_1 (shared with f_0')
   and r_1—r_2 (shared with f_1'), plus the chord r_2—r_0 across the GAP, which
   only the CAP uses. One triangular cap over all three.
   The cap is exactly the union of the two wedges (r_0,v,r_1) and (r_1,v,r_2).
   Delta: +2 V (3 ring verts − v), +3 E, +1 F.

   The arrow on the chord shows the cap's boundary walk, and it points the way
   the two rules of §5.1 — which are one rule — force it: the cap runs WITH the
   disk order, r_0 → r_1 → r_2 → r_0 (CCW on the page, so its normal comes out
   of the page, towards the viewer, i.e. OUTWARD), and therefore crosses every
   chamfer edge OPPOSITE to the face that shares it — f_0' walks r_1 → r_0 and
   f_1' walks r_2 → r_1, each descending, per §6.1. The chord r_2 → r_0 is the
   one leg the cap walks alone.
```

**Winding.** Unchanged from §5.1: the cap runs the ring in the disk order, wound
against the direction each re-stitched face traverses the chamfer edge it shares
with the cap. The gap edge is the one ring edge the cap does *not* share with a
face, so it ends up with a radial count of **1** — it is a new **boundary** edge
of the mesh, which is exactly right: a boundary corner must stay on the boundary.
Every chamfer edge still ends with radial count 2 (its face plus the cap), so the
surface is closed where it was closed and open where it was open.

**Multiple gaps — including the non-manifold corner, and this is measured.**
Nothing above depends on there being only one gap. A corner whose disk has several
faceless sectors closes **each** gap step with its own cap-minted edge and still
gets exactly **one** cap n-gon over the whole ring. Two shapes reach this:

- A **wire spoke sitting in a gap of its own** (§7.2.1's vertex-mode box).
- A **non-manifold corner whose disk holds two or more disjoint fans** — the
  bow-tie: two triangles meeting at a single shared vertex and sharing no edge.
  The corner is eligible (§2.1: manifoldness is an *edge*-mode precondition), and
  its disk order is a single ring even though its faces are not: the winding walk
  of §3.2 traverses a maximal chain of face-sharing spokes, stops when the chain
  runs out, **restarts** on the next unvisited spoke (§6.6.1), and the chains are
  concatenated into one cyclic order. Each chain's internal order is pinned by
  face-sharing; the **steps between chain ends are the gaps**.

  Asked directly, the reference agrees. Bow-tie corner, valence `n = 4`, two
  fans of two spokes each, so `s = 2` faced steps and `2` gap steps; offset 0.25.
  In: 5 V / 6 E / 2 F. Out: **8 V / 10 E / 3 F**, face sizes `[4, 4, 4]` — the
  two triangles each rebuilt one side larger (two quads), and **one quad cap** over
  all four ring verts, closing both gaps. That is §2.3's multi-gap row exactly:
  `+(n−1) = +3` V, `+n = +4` E (two chamfers shared with a rebuilt face, two gap
  edges on the cap alone), `+1` F. Pinned by
  `bevel_vertex_multi_gap_bowtie_corner_gets_one_quad_cap_oracle`.

  > **One caveat, at three or more chains.** With exactly two chains the cyclic
  > order is fully determined: whichever chain the walk starts on, the ring is the
  > same cycle up to rotation, so the gap edges and the cap are invariant and a
  > whole-canonical A/B compare is sound. From **three** chains up, *which* chain
  > follows which is an artefact of the walk's start and of visit order — the same
  > freedom §7.2.1 documents for a wire's slot on a closed fan — so different chain
  > orders mint different gap edges. Counts and the cap's size are still invariant
  > (`n` ring edges, one `n`-gon cap); the *identity* of the gap edges is not, and
  > should not be hard-compared without matching the disk order exactly.

### 6.2.1 The extreme case: a corner with no faces at all (the wire star)

Take the previous paragraph to its limit: a vertex whose spokes are **all** wires,
so that *every* step of its disk is a gap. Nothing about vertex bevel requires a
face (§2.1), and the reference does not decline such a corner — it bevels it, and
the general rule produces the answer with no special case:

- Each wire gets its own ring vert, slid along itself by the offset (§4), and the
  wire is re-pointed onto it (§8.3.0.4 — trivially, since a wire's own ring vert
  lies on it).
- No face is re-stitched, so **no** ring edge is minted by a re-stitch.
- For `n ≥ 3` the cap mints **all `n`** ring edges and closes the ring with an
  n-gon. The result is a free-floating polygon whose corners are the beveled ends
  of the wires — a triangle for a 3-wire hub, a quad for a 4-wire hub.
- For `n = 2` there is no cap, but the single ring edge `(r_0, r_1)` is **still
  minted** — and here it cannot come from a re-stitch, because there is no face.
  It is minted directly by the operator (the §5 pseudocode's `n == 2` branch).
  The two wires end up joined by a new wire edge; the hub is gone.
- The original hub vertex is freed like any other beveled corner (§5.1.1).

Count-wise this is just §2.3 with `s = 0`. Worked, at `offset = 0.25`, on a hub
at the origin with three wires to `(±1, 0, 0)` and `(0, 1, 0)` — 4 V / 3 E / 0 F
in, **6 V / 6 E / 1 F** out: three ring verts at `(±0.25, 0, 0)` and
`(0, 0.25, 0)`, the three wire stubs re-pointed onto them, three ring edges, and
one triangular cap. With only two wires (hub plus `(1,0,0)` and `(0,1,0)`, 3 V /
2 E / 0 F) the result is **4 V / 3 E / 0 F**: two ring verts, two re-pointed
wires, one new ring edge joining them, no face.

Every ring edge of a face-less star has radial count 1 (`n ≥ 3`, the cap on one
side and nothing on the other) or 0 (`n = 2`, the lone ring edge, which is a
**wire**). The `n = 2` case is the one §6.3's `edges.out` rule has to carve out:
that ring edge bounds *nothing* — no minted face, no rebuilt one — and is
nevertheless reported, where an ordinary chamfer edge that merely fails to touch
a minted face is withheld. (At `n ≥ 3` no carve-out is needed: the ring edges
touch the minted cap and are reported by the ordinary rule.) And because there is
no face to share an edge with, the cap's winding is unobservable here (§5.1).

## 6.3 Identity: the killed faces and the killed vertex

**The incident faces do not survive.** §6's blockquote said the re-stitch is a
*build-new*, not a mutate-in-place, and identity is where that stops being a
mechanism detail. Each incident original face `f` is **killed** — once every new
and rebuilt face in the whole operation has been constructed — and the polygon
standing in its place is a **new face with new identity**, built from `f`'s
expanded corner list with `f` itself (pre-bevel) as its template. The teardown, with
the step numbers of §5.2.1 fact (c) (§6.3.1 gives the full order of creation and removal):

```
   0. analyse the TAGGED verts; UNTAG each one that fails the §2.1 eligibility
      test — it is not beveled, and must not be swept in step 5
   ... all new + rebuilt faces constructed ...
   4. kill the original incident faces (the batch collected while rebuilding)
   5. kill every TAGGED vertex — v and its fellow beveled corners
```

**Step 5 is a sweep over the *tagged* vertices, not a targeted free of `v` alone**
— so the tag state of *every* vertex in the mesh is part of this operator's
contract, and two clears keep the victim set honest:

- every vertex **minted** from `v` has its tag cleared at creation (§5.2.1 step 1),
  because the create-from-example mint copies `v`'s tag along with its block; and
- every **selected-but-ineligible** vertex has its tag cleared at step 0 (§2.1),
  because it will still be sitting in the mesh, tagged and un-beveled, when the
  sweep runs.

Drop the second clear and the operator **deletes** an isolated or single-edge
vertex that happened to be in the input set — geometry BMesh leaves untouched. With
both in place, the sweep's victims are exactly the vertices that have a bevel
record, and an implementation may assert that.

No loop references `v` by then, but its original edges are still incident to it, without
faces. BMesh kills them with the vertex (§6.3.1). Re-pointing the original edges gives the same
shape, but not the same result. Each edge would keep its slot, its place in the disk cycle of its
far vertex, and its selection. In BMesh the new edge has a new slot, joins that disk cycle as a
new edge, and is not selected.

**What "rebuilt" costs the rebuilt face.** Being minted from a template (§6.6
stage 1 — the create-from-example facility of [`../BMESH.md`](../../BMESH.md) §13), a
rebuilt original comes out carrying the original's whole per-face attribute block,
its material slot, its cached normal, and **all its header flags except the
selection bit**. So a *selected* original face is rebuilt as an **unselected**
face, while its seam / smooth / hidden bits carry across. Selection is the only
per-face axis the rebuild loses; on every other axis a rebuilt original is
observationally its predecessor — same layers, same slot (§6.6 exempts survivors
from the `material` stamp, and stage 1's copy is a no-op for them since the
template *is* the face itself), same corners apart from `v` expanded into its
ring-vert pair. What it is **not** is the same element: "survivor" in §6.6's sense
means "keeps its own attributes", not "keeps its identity".

**What is surfaced as output — and the rebuilt faces are deliberately NOT.** The
output rule is *not* "everything I created". Per domain:

- **`verts.out`** — every **minted** vertex (ring, profile, patch-interior, apex).
  Simple: the operator flags each one at creation.
- **`faces.out`** — every **minted** bevel face (cap, strip, fills, patch) and
  **nothing else**. The **rebuilt** originals are *withheld*: although they are new
  faces by identity, the operator explicitly excludes them, so a caller that
  selects `faces.out` gets the bevel surface and not the re-stitched surround. This
  is a deliberate asymmetry between *identity* ("a new face") and *reporting* ("not
  one of the operator's results"), and an implementation that surfaces its rebuilds
  hands the caller a visibly larger selection than the operator does.
- **`edges.out`** — **an edge is reported iff it is incident to at least one minted
  bevel face.** Not "every edge I created": the withholding of the rebuilt faces is
  paired with a withholding on edges, in the same step. When the operator rebuilds
  an original face it walks that face's edges and *drops* from the edge output every
  one that touches no minted face. The withholding is therefore driven **entirely by
  the rebuilt faces**: an edge can only be dropped if some rebuilt face walks it. (The
  lone exception is the ring of a **face-less beveled vertex** — a wire star, §6.2.1 —
  at valence 2, where there is no cap *and* no rebuilt face, so the ring edge bounds
  nothing whatsoever and no rebuild walk ever gets the chance to withhold it. It *is*
  reported. Read the exception narrowly: the discriminating property is the **vertex**
  being face-less, not the ring edge merely failing to touch a *minted* face — the
  valence-2 §6.2 boundary corner below is precisely a case where the chamfer edge
  touches no minted face and is nonetheless **withheld**, because it does bound the
  rebuilt original. In particular a **wire spoke** re-attached by §8.3.0.4 is **not**
  reported either — it is a new edge, but it touches no minted face.)

**That edge rule has a visible consequence on the *valence-2* boundary case (§6.2),
and it is easy to mistake for a bug.** Bevel one **corner** vertex of an open grid at
`segments = 1`: the corner has two incident edges, so its ring has two boundverts —
below the minimum for a cap — and **no cap face is minted** (this is the valence-2
degenerate case of §2.3, *not* a general property of boundary corners: the valence-3
boundary vertex next door along the same edge **is** capped). The single chamfer
edge spanning the two ring verts is therefore created only as a side-effect of
rebuilding the one incident original face, and it touches **no minted face**. So it
is withheld — and *this* is why the exception above is scoped to a face-less **vertex**
and not to a face-less edge: the corner here does have incident faces, its chamfer edge
does bound the rebuilt original, and the exception must not fire for it. The operator
returns:

```
   verts.out : the 2 ring verts
   edges.out : EMPTY          (the chamfer edge touches no minted face)
   faces.out : EMPTY          (no cap was minted; the rebuilt original is withheld)
```

An implementation that reports "the edges I created" hands back one edge here where
BMesh hands back none.

> **Track "is an output" on a different marker from the kill-sweep tag.** Read
> literally, "the ring verts are surfaced in `verts.out`" and "clear the tag on
> every minted vert" (§5.2.1 step 1) look like a contradiction. They are not: BMesh
> accumulates the output sets on a *separate* per-element marker (an operator-local
> flag, distinct from the tag header flag) and only *at the very end*, after the
> kill sweep has already run, re-projects that marker onto the tag so the BMOP's
> output slots can be harvested from it. In other words the tag means "kill me"
> during the run and "I am an output" after it. A loopmesh implementation is under
> no obligation to reuse one bit for two jobs and should not: keep an explicit
> output set (or a second flag) for the reporting, and reserve the kill-sweep tag
> for the verts to be freed. If you *do* fuse them, the ordering is not negotiable —
> the output marks may only be written into the tag after step 5.

None of the original geometry outside `v`'s one-ring is touched, so the operation
is local and composes by simple addition when several **non-adjacent** verts are
beveled in one call. When two beveled verts share an edge their one-rings overlap
on that edge; the surgery for that case is §6.4 (and the offset-reduction that
keeps the two rings from colliding when the offset is large is `clamp_overlap`,
§4.4). A face touching *two* beveled corners is killed once and rebuilt **once**,
with both corners already expanded — a consequence of the deferred-kill schedule,
and one an incremental in-place rewrite gets wrong.

### 6.3.1 Order of creation and removal

The order decides which slots the new faces and loops take ([`../BMESH.md`](../../BMESH.md) §3).
Every step below finishes for the whole mesh before the next one starts. "Each beveled vertex"
means in vertex storage order, and "each beveled edge" in edge storage order.

| Step | `affect = VERTICES` | `affect = EDGES` |
|---|---|---|
| 1 | For each beveled vertex: create its new vertices, then its cap (§5), or the edge between its two new vertices if it has two wires and no face | For each beveled vertex: create its new vertices, then the faces that fill its corner (§7.6, §8.3 to §8.5) |
| 2 | — | For each beveled edge: create its strip, one face per segment (§7.1, §8.3.0) |
| 3 | For each beveled vertex: rebuild the faces around it, then re-attach its wires (§8.3.0.4) | The same |
| 4 | Kill the original faces | The same |
| 5 | For each beveled vertex: kill its edges, then the vertex | The same |

No face is killed before step 4. By then every cap, corner fill, strip and rebuilt face exists.
Do not kill an original face right before or after its own replacement is created.

**Step 1, the new vertices.** Create the vertices on the ring first, in ring order from the
ring's first one (§7.6.1.2 says which that is), and the profile and inner vertices after them.
With more than one segment, the fill of §8.11 takes the place of the cap. Ring order is not
the stored disk order: at a corner of a lone quad, with two edges of one face each, the ring
starts on the edge that comes last in the disk.

**Steps 1 and 2, the faces inside one fill or strip.**

- *Adjacency grid* (§8.5): the quads in the order of their first corner `(i, j, k)`, with `i`
  outermost, then `j`, then `k`, each from 0 up. With odd `segments`, the centre face comes last.
- *Cutoff* (§8.3.2): one cut face per sector in ring order, then the bottom face.
- *Strip*: quad 1 to quad `segments` of §8.3.0, where `p` is the first stored end of the edge
  and its chain starts at the first, in ring order, of the two boundverts beside the edge.

This section does not give the order for the terminal fan (§8.3.0.2).

**Step 3, the rebuilt faces.** Visit the faces around each beveled vertex in the order of the fan
([`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §6.5), and skip a face that an
earlier vertex has rebuilt already. The new corner list starts at the first corner of the
original face and follows its loop cycle. A beveled corner contributes its new vertices at its
place in the list. Creating the face creates its missing edges first, the one that closes the
ring before the others, then the face and its loops from the first corner on. So the loops take
their slots in the order of the corner list.

**Step 4, the original faces.** Killing a face frees its loops from its first corner on, then
the face. BMesh kills the originals in an order that depends on their memory addresses. It is
neither storage order nor the order of step 3, and can differ between two runs on the same
mesh. So with two or more original faces, which freed slot is reused first is not fixed. What
is fixed:

- The bevel's own faces and loops never take a slot of an original face, because the originals
  are still alive.
- After the bevel, the free lists of faces and loops have the slots of the originals on top. The
  next faces and loops take those slots before any other.
- With one original face the order is fixed too. The next face takes its slot, and the next
  loops take the slots of its loops, last corner first.

An implementation can kill the originals in any order. The order of step 3 is a good choice.

**No pool is emptied.** The face and loop pools hold the new elements when the last original is
killed, so they are never reset, even if the bevel replaces every face of the mesh (BMESH.md §3).

**Step 5, the edges.** Every edge that touches a beveled vertex is still there at step 5, without
faces. Killing the vertex kills those edges from the disk anchor on, then frees the vertex. The
edge that takes the place of such an edge in the result is a new element. It gets the original's
attributes (§6.5) and was created with the first new face that uses it, or in step 3 if it is a
wire. Where this guide says that an original edge survives with its end re-pointed, it describes
the shape of the result, not the identity or the slot of the edge.

**Radial order.** An edge with neither end beveled keeps its place in the mesh, and its faces can
be rebuilt. In step 3 the loop of each new face goes in right after the entry of the radial cycle
and becomes the entry (RADIAL_EDGE_STRUCTURE.md §6.5), while the loops of the originals are still
in the cycle. Step 4 then removes the original loops. None of them is the entry, so the entry
stays on the last face built, and the order of the kills does not matter.

With one or two faces on the edge, killing each original before its replacement is created gives
the same cycle. With three or more it can give another one. Take an edge with the loops of the
faces `A`, `B`, `C` in radial order and the entry on `A`, where only `A` is rebuilt, as `A'`:

```
all built first    A B C   ->  A' joins after A   A A' B C   ->  kill A   A' B C
killed first       A B C   ->  kill A, entry B    B C        ->  A' joins after B   A' C B
```

Both cycles are written from the entry on, except the one with `A` still in it. In the second,
`B` and `C` have changed places.

**Example.** A mesh has one quad, in face slot 0 with loops in slots 0 to 3, and all four corners
are beveled with one segment. Each corner has two edges, so there are no caps (§2.3). Step 3
creates an octagon in face slot 1 with loops in slots 4 to 11. Step 4 frees the loop slots 0, 1, 2
and 3, then face slot 0. A triangle made next takes face slot 0 and loop slots 3, 2 and 1.

## 6.4 Adjacent corners: two beveled verts sharing an edge

§3–§6.3 specify the surgery for **one** beveled vertex in isolation, where every
incident edge has exactly one beveled endpoint. This subsection lifts that to the
case where **two** beveled verts `a` and `b` share an original edge
`E = {a, b}`, so `E` has *both* endpoints beveled. This is the topology the
`clamp_overlap` contrast pins (§4.4.3, cube verts `0`/`1` on edge `{0,1}`), and
it is the first place the "purely local, deltas just add" framing of §2.3 breaks
down — the two corners' one-rings overlap on `E`, and the face(s) straddling `E`
belong to *both* corners at once.

The governing principle is a **separation of placement from surgery, against the
original mesh**. Both corners' ring verts are placed first, each read off the
*original* edge geometry; only then is any face cut. This is what keeps the two
corners independent despite sharing `E`: neither corner's surgery is allowed to
run before the other corner has captured the geometric basis (the original
direction and length of `E`) that its own placement depends on.

### 6.4.1 The shared edge yields two ring verts on the original edge

Edge `E = {a, b}` is, from `a`'s point of view, just one of `a`'s incident edges
— it gets a ring vert `r_a` slid back from `a` toward `b` by `a`'s slide distance
`d_a` (§4). From `b`'s point of view `E` is likewise one of `b`'s incident edges,
giving a ring vert `r_b` slid back from `b` toward `a` by `d_b`. So the single
shared edge produces **two** ring verts, one owned by each corner:

```
   original edge E:        a *======================* b
                             |<--- d_a -->|    |<-- d_b -->|
   ring verts placed:       a *----------r_a    r_b-------* b
                                         \________/
                                       the surviving inner segment of E
```

The non-negotiable requirement: **both `r_a` and `r_b` are measured from the original edge
`E`** — its original endpoints `a`, `b` and original direction `normalize(b − a)`. `r_a = a +
normalize(b − a)·d_a` and `r_b = b + normalize(a − b)·d_b = b − normalize(b − a)·d_b`. An
implementation that beveled `a` to completion *first* — cutting `a`'s corner and thereby
replacing the edge `{a, b}` with a shorter edge `{r_a, b}` — would then place `r_b` by sliding
along that *recreated, shortened* chamfer edge, measuring `d_b` from `r_a` instead of from the
original `a`. That yields the wrong position for `r_b` (and a wrong inner-segment length). The
fix is structural, not numeric: **place every ring vert of every beveled corner before
performing any corner's face surgery.** Concretely, gather each beveled vertex's local frame
(its disk-ordered incident edges, their far endpoints, and the resulting slide distances) up
front while the mesh is still pristine, place all ring verts, and only then build the caps
(§5) and rebuild the faces (§6.1). With that ordering, `E`'s original `a`→`b` direction and
length `L = |b − a|` are still readable when `r_b` is placed, because `E` is still there.

When `clamp_overlap` is off and `d_a + d_b > L`, the two ring verts **cross past
each other** along `E` (`r_a` lands beyond `r_b`), producing a self-overlapping
inner segment — the §4.4.3 unclamped case; at `offset = 1.5` on the cube this is
`r_a = (−0.5, −1, −1)` past `r_b = (0.5, −1, −1)`. With `clamp_overlap` on, the
effective offset is reduced so `d_a + d_b ≤ L` and the two verts never cross
(§4.4.2).

### 6.4.2 The clamped degenerate: collapse to a coincident pair, not a merge

The boundary case is `d_a + d_b == L` exactly — the offset clamped right to the
collision point (§4.4.2's `edge_collision_offset`). Then `r_a` and `r_b` land at
the **same point** on `E`. On the §4.4.3 cube example with the clamp engaged
(`offset = 1.5`, effective offset `1.0`, `L = 2`, `d_a = d_b = 1.0`) both verts
land at the shared-edge midpoint `(0, −1, −1)`.

This is a *coincident pair of two distinct ring verts*, **not** a single merged
vertex. The clamp reduces the slide distances so the two rings just touch; it
does **not** add a topological merge step that would weld `r_a` and `r_b` into
one. Each corner still owns its own ring vert at that point:

- `r_a` remains a vertex of `a`'s ring and `a`'s cap;
- `r_b` remains a vertex of `b`'s ring and `b`'s cap;
- the surviving inner segment of `E` between them has length **zero** — a
  degenerate (zero-length) edge connecting two coincident verts.

So the clamped-collapse result has two coincident verts joined by a zero-length
inner-segment edge, each participating in its own corner's surgery exactly as in
the non-collapsed case. (BMesh's later mesh-cleanup passes may weld coincident
verts, but that welding is *not* part of the bevel surgery itself and is outside
the kernel-operator contract this guide pins — the operator's own output is the
coincident pair.) Pinning whether the two are one shared vertex or two coincident
verts is exactly the question the §4.4 A/B scaffold's canonical comparison
answers against the oracle; the surgery rule is "two coincident verts, zero-length
inner segment."

### 6.4.3 Re-stitching a face with two adjacent beveled corners

A face `f` that has `E = {a, b}` on its boundary has **both** of `f`'s corners at
`a` and `b` beveled. The §6.1 re-stitch rule still applies, *per corner,
independently*: it is applied once at `a`'s corner and once at `b`'s corner,
walking `f`'s boundary loop a single time and swapping each beveled corner vertex
for the appropriate pair of that corner's ring verts.

The subtlety is what happens to the loop edge `E` that sits **between** the two
beveled corners. At `a`'s corner, the two incident edges of `f` are `E` and `f`'s
*other* `a`-edge; `a`'s corner is replaced by `r_a` (the ring vert of `E`) and
the ring vert of that other edge, with a new chamfer edge between them (§6.1). At
`b`'s corner, symmetrically, `b` is replaced by `r_b` (the ring vert of `E` from
`b`'s side) and the ring vert of `f`'s other `b`-edge, with `b`'s chamfer edge
between *those*. The boundary edge `E` itself, which connected `a` to `b`, is
replaced by one between **`r_a` and `r_b`**, the **surviving inner segment**. So `f`'s
boundary, around the `E` side, goes:

[![The boundary runs from prevA through a and b to nextB. After the cuts it runs from prevA through r_a', r_a, r_b and r_b' to nextB. Both walks return to prevA.](../../assets/illustrations/bevel-adjacent-corners-light.webp)](../../assets/illustrations/bevel-adjacent-corners-light.webp)

*Bevel the two valence-two corners `a` and `b` of a single quad with
one segment each. The new face has six sides. The heavy edge `r_a`–`r_b` takes the place of `E`
between the two sloping chamfers. In both views the inset
arrows follow the boundary back along `nextB`–`prevA`.*

<details markdown>
<summary>Text diagram</summary>

```
   f before, around the E side:

       ... prevA --- a ======= b --- nextB ...
                     |    E    |
                  (a's other  (b's other
                   f-edge)     f-edge)

   f after re-stitch (both corners cut):

       ... prevA --- r_a' --- r_a ----- r_b --- r_b' --- nextB ...
                       \_______/   \_____/   \_______/
                     a's chamfer  in place of  b's chamfer
                        edge       E (r_a–r_b)   edge

   where r_a' = ring vert of a's other f-edge,
         r_b' = ring vert of b's other f-edge.
```

</details>

`E` is replaced by a new edge `r_a`–`r_b` with `E`'s attributes (§6.5). Each corner's chamfer edge
(`r_a'`–`r_a` and `r_b'`–`r_b`) is a new edge, created by that corner's cap, or by the re-stitch
if there is no cap. The segment `r_a`–`r_b` sits *between* the two chamfer edges. Each chamfer
edge takes its per-edge customdata by inheritance from an original incident edge, per §6.5:
**the donor is that rebuilt face's winding-outgoing original edge at the corner
in question** (§6.5.1) — *not* the owner of whichever endpoint the boundary walk
reaches first.

Read it straight off the diagram above, and note that the two corners of the
*same* face answer differently:

- At **`a`**, `f` arrives along `a`'s other `f`-edge (from `prevA`) and *leaves*
  along `E`. So `f`'s winding-outgoing edge at `a` is **`E`**, and `a`'s chamfer
  edge `r_a'`–`r_a` inherits **`E`'s** per-edge block.
- At **`b`**, `f` arrives along `E` and *leaves* along `b`'s other `f`-edge. So
  `f`'s winding-outgoing edge at `b` is **that other edge**, and `b`'s chamfer
  edge `r_b`–`r_b'` inherits **its** block — not `E`'s.

The asymmetry is not a special case for shared edges; it is the winding-outgoing
rule applied twice in one face. `E` donates at whichever endpoint `f` *leaves*
along `E`, and at the other endpoint `f` merely arrives along it. When `E` is
manifold, the **other** face straddling it traverses `E` in the **opposite**
direction — that is just the consistent-winding condition that gives the surviving
segment its radial count of 2 — so *that* face's chamfer picks up `E`'s block at
the *other* endpoint. `E`'s block therefore does reach one chamfer at each of `a`
and `b`, but in a **different face** at each.
This is the same endpoint flip that §7.7.3 regime 1 turns into a rule for edge
bevel.

When `f` is the *only* face straddling `E` from the relevant side, this is the
whole story. When `E` is an interior (manifold) edge with two incident faces,
**both** incident faces are re-stitched this way; each has `r_a`–`r_b` in place of `E`
on its boundary, so the surviving segment ends with radial count 2 — the two
re-stitched faces — exactly the manifold condition (§5.1). In the clamped-collapse
degenerate (§6.4.2) the surviving segment has zero length, but it is still a real
edge on both faces' boundaries; the topology is unchanged, only the geometry
degenerates.

### 6.4.4 Cap interaction across the shared edge

§5.1 builds each corner's cap over that corner's ring, sharing each chamfer edge
between the cap and the one incident face that re-stitch §6.1 cut. With two
adjacent beveled corners the question is whether the two **caps** interact across
`E` — and the answer is **no, the caps are independent**.

`r_a` belongs to `a`'s ring and `r_b` to `b`'s ring; they are *different* ring verts on
*different* caps. The surviving inner segment `r_a`–`r_b` is **not** a chamfer edge of either
cap — it is the edge that replaces `E` (§6.4.3), which lives on the re-stitched **faces** that
straddled `E`, not on either cap. Each cap's boundary is built only from *its own* corner's
ring verts:

- `a`'s cap is bounded by `a`'s ring verts, including `r_a` but **not** `r_b`;
- `b`'s cap is bounded by `b`'s ring verts, including `r_b` but **not** `r_a`.

Concretely, walking `a`'s cap around to `r_a`, the cap edge leaving `r_a` is one
of `a`'s *own* chamfer edges (`r_a` to the next vert in `a`'s ring), shared with
one of `a`'s re-stitched incident faces — never the `r_a`–`r_b` segment. So the
two caps **do not share an edge** and there is **no connecting fill face** between
them: they are two separate cap polygons that happen to have their nearest verts
(`r_a` and `r_b`) joined by the surviving segment of `E`, which belongs to the
re-stitched original faces. The chamfer-endpoint that §5.1 assumed "lies on
exactly the incident face + the cap" still does — for each cap's *own* chamfer
edges. The `r_a`–`r_b` segment is simply a different kind of edge (the replacement
of an original edge, on two rebuilt faces), not a chamfer edge, so §5.1's
two-faces-per-chamfer-edge invariant is untouched.

Putting §6.4.1–§6.4.4 together, the adjacent-corner surgery is: **place both rings from the
original mesh first (§6.4.1); build each corner's cap over its own ring only (§6.4.4);
re-stitch each straddling face on both corners, with `r_a`–`r_b` in place of `E` (§6.4.3);
and, if the offset clamped to the collision point, accept `r_a` and `r_b` as a coincident pair
joined by a zero-length edge (§6.4.2)** — no merge, no connecting face, no recomputation of
either corner from the other's chamfer.

## 6.5 Per-edge customdata on the new edges (single-segment vertex bevel)

§6.1–§6.4 specify *which* new edges appear and how they re-link. This subsection
specifies **what per-edge customdata each freshly-minted edge carries**, for the
single-segment vertex bevel. It is the rule that distinguishes "the chamfer edge
exists" from "the chamfer edge holds the right per-edge attributes" — the second
half of the parity contract once the canonical comparison captures per-edge
layers ([`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md), and §9's customdata
axis).

Two kinds of edge come out of a vertex bevel, and they get their per-edge
customdata two different ways:

1. **Edges that take the place of an original.** Each original edge `e_i` of `v` is replaced by a
   new edge that ends at `r_i` (at `r_a` and `r_b` for a shared edge, §6.4.3). It takes the
   original's customdata and all its header flags except selection.

2. **New chamfer / fill edges.** The new edges are the ring/chamfer
   edges `(r_i, r_(i+1))` that close each cut corner (§6.1) and bound the cap
   (§5.1). These edges did not exist before the bevel, so they have no prior
   value to keep — their per-edge customdata is **inherited from an original
   incident edge of `v`** by the rule below. Defaulting them to zero (rather
   than inheriting) is exactly the divergence the canonical CD comparison
   catches.

### 6.5.1 The inheritance rule for chamfer / fill edges

The cap creates each chamfer edge, or the re-stitch does if there is no cap (§6.3.1).
Either way the edge gets its attributes in the re-stitch: cutting face `f_i`'s `v` corner
into the pair of ring verts `r_(i+1)`, `r_i` (in that order, §6.1's descending corner run)
puts the edge `(r_i, r_(i+1))` in the rebuilt face, which copies them onto it. The
inheritance rule is stated against that rebuild, because it is where the source is
unambiguous.

Each ring vert has an unambiguous **owning edge**: the original incident edge of
`v` that it was slid along (§4). A face `f` incident to `v` has exactly *two* of
`v`'s edges on its boundary, so its rebuilt corner contributes exactly two ring
verts, owned by those two edges. The rule picks one of the two:

> **A new edge on a rebuilt face's corner inherits the per-edge
> customdata of that face's _winding-outgoing_ original edge at `v`** — the edge
> along which `f`'s corner at `v` *leaves*, i.e. the one `f`'s loop at `v` points
> towards. (The other of the two, the edge the corner *arrives* along, is the
> winding-incoming one and is **not** the donor.)

"Winding-outgoing at `v`" is the same relation the disk walk is oriented by
(§7.6.2, *"The sense of the disk walk"*), so with the disk indexed in that sense —
`e_i → f_i → e_(i+1)`, which makes `e_i` the winding-outgoing edge of `f_i` at
`v` — the rule reads:

> **The chamfer edge on face `f_i`, running between the ring verts
> `r_i` and `r_(i+1)`, inherits the per-edge customdata of `e_i`.**

**Do not restate this as "the first endpoint of the new edge in the face's
boundary walk", and prefer not to say "leading" / "trailing" at all here.** The
two words are the trap: they name one position in the *disk fan* order and the
*opposite* position in the *rebuilt face's boundary walk*, so any sentence built
on them is ambiguous and half the time inverted. Walking `f_i`'s rebuilt boundary
in the face's own winding order visits the **winding-incoming** side's ring vert
`r_(i+1)` **first** and the **winding-outgoing** side's `r_i` **second** — so the
donor is the owner of the ring vert the boundary walk reaches *second*. Say
"winding-outgoing" and "winding-incoming"; they mean the same thing at every
site in this document, whichever order you happen to be enumerating in. The oracle is unambiguous here (a cube corner with a distinct value on each
of the three incident edges gives each of the three rebuilt faces its own outgoing
edge's value), and getting the endpoint the wrong way round rotates the three
chamfer values by one around the cap — a permutation, so counts and topology are
untouched and only a value-comparing canonical form catches it.

Implemented as a re-stitch that records, per rebuilt face, its winding-outgoing
`v`-edge and copies that edge's per-edge layers onto the new corner edge, this is
a single pass with no geometry of its own.

The same rule covers the **cap** edges without a separate step, because the cap
and the rebuilt faces share the chamfer edges (§5.1). On an interior fan every cap
edge is in a rebuilt face and gets its attributes there. The edges that only the cap
has are the **gap-step** edges (§2.3's table) — the closing edge of an open fan (§6.2), one
per gap on a multi-gap corner, and all `n` of them on a face-less wire star
(§6.2.1). A gap edge has no incident original face to inherit from, so it takes
a default per-edge block.

### 6.5.2 Why the rule reproduces the A/B observation

The discriminating A/B case (§9's customdata axis) bevels the two adjacent cube
corners `0` and `1`, having tagged each cube edge with a distinct per-edge value
and the shared edge `{0,1}` with a marker value. After the bevel, each of the
three chamfer edges around a corner's cap carries the value it gets from the rebuilt face it is
on: that of the face's winding-outgoing edge at the corner. The shared edge
`{0,1}` is the winding-outgoing edge at corner `0` of exactly one of corner `0`'s
three faces, and at corner `1` of exactly one of corner `1`'s, so `{0,1}`'s marker
value appears on exactly **one chamfer edge per corner fill** (plus, of course, on
the edge that replaces `{0,1}` itself, §6.4.3). A default-fill
implementation instead leaves every chamfer edge at zero, which the
layer-capturing canonical comparison flags as a per-edge divergence at
otherwise-identical topology and position; an implementation that reads the
*incoming* edge instead of the outgoing one leaves the values **rotated by one**
around the cap, which the same comparison flags just as loudly. Copying each
rebuilt face's winding-outgoing `v`-edge's block onto that face's chamfer edge is
exactly what closes both gaps.

### 6.5.3 Scope

This rule is the per-edge customdata story for the **single-segment** vertex
bevel only. It does **not** cover: per-loop / per-face customdata interpolation
across the chamfer (the loop-data interpolation hooks of
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §10, still part of
the §8 surface); the multi-segment vmesh edges (where one chamfer edge becomes a
run of profile edges and the owning-edge association is per-segment, §8); the
**edge**-bevel edges — the strip's longitudinal edges, the endpoint chains, and
the junction fill — which have their own donors and are specified in **§7.7**
(with the cross weld's extra donation in §8.3.0.3); or the seam / sharp **flag**
propagation (`mark_seam` /
`mark_sharp`, §6.7), which is a *contiguity-aware* variant of this copy — the same
owning-edge source, but with the flag suppressed where it would not be
continuous around the rebuilt face. The bare per-edge-CD copy here is the
foundational case those build on.
