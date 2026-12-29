# 7. The foundational edge bevel: one isolated single-segment edge

This section lifts the foundational treatment from the **vertex** algorithm
(§3–§6) to the **edge** algorithm — `affect == EDGES` — under the same narrow
regime: `segments == 1`, `offset_type == OFFSET`, default profile, no miters, no
flag propagation. It documents one shape only: a **single isolated manifold
edge** beveled on its own, where neither endpoint is itself shared with a
*second* beveled edge. That restriction is the exact analogue of the
single-isolated-vertex scope of §3: it isolates "build a strip of new faces
along one edge and close off each of its two ends" without the **multi-edge
junction solver** that fires when two or more beveled edges meet at one vertex.
That junction solver — the place the heavy geometry solver lives — is documented
in its own right in **§7.6**, at **one segment**: boundvert interleaving in disk
order (§7.6.1), the pairwise offset-line meet-point (§7.6.2), the single flat
patch face (§7.6.3), the width-reconciliation least-squares (§7.6.4), the
endpoint-valence interaction (§7.6.5), and the reflex-sector closure (§7.6.6).
Its `segments ≥ 2` continuation is §8's subject. Keeping it out of *this* section
is a scoping choice, not a coverage gap: §7 is the single-edge shape, and the
junction is a different construction that happens to reuse the same placement.
`offset_type` in edge mode, including the per-side `offset_l` / `offset_r`
values it gives each beveled edge, is §7.9.

Edge bevel adds no new Euler operator over vertex bevel. It is again
vertex-creation plus face-construction
([`CREATE_VERT.md`](../CREATE_VERT.md),
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §8), driven by a
placement computation; the new ingredient versus §3–§6 is that an *edge* sheds a
**two-sided** strip (one new vert on each adjacent face's side at each endpoint),
where a vertex shed a one-per-edge ring.

## 7.1 What the operation produces

Beveling a single manifold edge `E = {a, b}` — incident to exactly two faces, a
"left" face `fL` and a "right" face `fR` (the two members of `E`'s radial cycle,
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §6.2) — replaces the
sharp crease along `E` with:

1. **Four new "strip" verts** — *two per endpoint*. At endpoint `a`, one vert
   `aL` slid off `a` into `fL`'s side and one vert `aR` slid into `fR`'s side;
   symmetrically `bL` and `bR` at endpoint `b`. Each is placed a perpendicular
   offset distance away from the original edge line, inside the plane of its
   face (§7.3). These are the corners of the new chamfer face.
2. **A strip face** — a single quad `aL — bL — bR — aR` running the length of
   `E`, the flat chamfer that replaces the crease. (For `segments ≥ 2` this one
   quad becomes a run of `segments` quads across the profile: §8.2 builds the
   profile chain and §8.6 samples it.)

   **This sequence says which verts share a side; it does not fix the winding.**
   The `L` / `R` names are introduced above only as "the two members of `E`'s
   radial cycle" and are never anchored to an endpoint's `prev_face(E)` /
   `next_face(E)` slots, so `aL` may be either of the endpoint's two ring verts
   and the sequence reads as either this directed cycle or its reverse depending
   on how a reader binds them. That much holds here because this section's flank
   pair is consistently wound, so either binding gives the same *pairing* and only
   the direction is loose; on an inconsistently-wound pair the sequence loses the
   pairing as well, and §7.8.3 spells that out. The **directed** cycle is fixed by the label-anchored form in
   §7.8.3 ("The side-label pairing rule" for the sides, "The strip's absolute
   winding" for the direction, which derives it from §5.1's radial-2 condition
   without any `L` / `R` naming). Cite that form, not this one, whenever the
   direction is what is at stake.
3. **The endpoint corners absorbed by the surviving face.** Because each endpoint
   also carries *other, unbeveled* edges, the corner where `E` met them is cut
   back. For the foundational **valence-3** endpoint (the cube-edge case, §7.4)
   no *new* fill face is created at the corner: the one face at the endpoint that
   is **not** `fL` or `fR` — the face spanning the two unbeveled edges — simply
   **gains a corner**, its single endpoint vertex replaced by the endpoint's two
   strip verts, turning that face from an `m`-gon into an `(m+1)`-gon. (On the
   cube this is a quad → pentagon.) The general higher-valence endpoint close is
   §7.5; only at valence ≥ 4 does a distinct endpoint fill face appear.

   **Read this as the *interior* (closed-fan) valence-3 endpoint.** A **boundary**
   valence-3 endpoint has only **two** faces and they *are* `fL` and `fR` — there is
   no third face, nothing absorbs the corner, and no original face is rebuilt with
   an extra side. It still mints no fill face, but by the boundvert-count
   discriminant of §8.3.0.2.2 rather than by absorption: the strip's far rung closes
   the corner on its own and becomes a new mesh-boundary edge. See §7.5's carve-out.
4. **Re-stitched incident faces.** `fL` and `fR` each lose their `E` side and
   gain the strip's near long edge instead (`aL–bL` for `fL`, `aR–bR` for `fR`),
   so a quad stays a quad. The endpoints' *third* faces absorb the corner as in
   item 3. After re-stitching, every original face survives.
5. **The two original endpoints `a` and `b` are removed**, exactly as the
   beveled vertex was in §6.3 — after re-stitching, neither has any incident loop
   and both are freed by the loose-vertex primitive (§5.1.1).

The defining contrast with vertex bevel (§3.1): a vertex shed **one** ring vert
per incident edge and (interior) **one** cap face; an edge sheds **two** strip
verts per endpoint and **one** strip face running between the endpoints. At an
**interior** valence-3 endpoint the corner closes for free — absorbed into the
surviving third face as an extra corner — so the *only* new face for a single
isolated valence-3 edge is the strip quad itself. (At a **boundary** valence-3
endpoint the count is the same — still no new face beyond the strip — but for the
reason given in item 3's carve-out, not by absorption.)

## 7.2 Why "isolated" is the foundational restriction

The single-edge scope requires that **each endpoint of `E` is the endpoint of no
other beveled edge**. When that holds, each endpoint sees exactly one beveled
edge (`E`) surrounded by unbeveled edges, and the corner there closes locally —
for an **interior** valence-3 corner simply by the surviving third face absorbing
the two strip verts (§7.1 item 3; at a **boundary** valence-3 corner there is no
third face and the strip's far rung closes it instead, §7.5's carve-out), for
higher valence by a small fill spanning the unbeveled-edge
on-edge verts (§7.5). This is the "terminal edge" situation: `E` terminates at a
vertex without continuing into another bevel.

The moment a **second** beveled edge shares an endpoint with `E`, that endpoint
becomes a **junction**: two strips arrive at it and must be stitched together
around the vertex, their boundverts interleaved with any unbeveled edges, and —
for `segments ≥ 2` — filled with a vertex-mesh patch. The placement at a junction
is no longer "slide perpendicular in one face's plane"; it is a constrained
meet-point problem across several incident faces, which is where the
linear-algebra solver enters. That entire regime is deferred (§7.6). The
foundational row pins only the terminal-edge endpoints.

### 7.2.1 Which spokes count — the *face-bearing* disk valence

**Read this before §7.3, §7.5 or §7.6.** Every rule in §7 and §8 that says
**valence `n`** — the two flanking spokes of a terminal (§7.5), the leg count
`n − 3` (§8.3.0.2), the boundvert count `n − 1`, the sector count, the ring size —
reads `n` off "the disk of the beveled vertex". That phrase has to be pinned
*once*, up front, because it is **not** "the incident edges of `v`". In **edge
mode** the disk bevel uses is:

```rust
// The spoke set the whole edge-bevel layout is built on. This is the ONLY
// definition of "the disk" in §7 and §8; §7.5 and §7.6 both read `n` off it.
fn bevel_disk(v: VertexKey) -> Vec<EdgeKey> {
    incident_edges(v)                        // the stored disk cycle
        .filter(|e| radial_count(*e) >= 1)   // ... minus every face-less spoke
        .collect()
}
// n = bevel_disk(v).len()
```

A spoke qualifies iff it carries **at least one face**. The stored disk cycle of
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §4.2 supplies the
*cyclic order* of the survivors; it does not supply the *membership*. Two
consequences, and they pull in opposite directions:

- **A radial-1 spoke (a mesh-boundary edge) is a full leg.** It has a face, so it
  is in the disk, it takes its place in the disk order, it is walked, and — if it
  is not one of the two flanking the beveled edge — it receives its own boundvert
  exactly like an interior leg. Nothing about the boundary weakens it. (What the
  boundary *does* change is that the disk order is an **open fan**: the cyclic
  order still closes up, but one step of the cycle crosses the fan's faceless
  **gap** rather than a face. §8.3.0.2.2 states what that means for the fill.)
- **A radial-0 spoke (a wire edge) is not in the disk at all.** It has no face,
  so it is filtered out *before* the disk order is built. It is **not** a leg: it
  gets no boundvert, it is not one of the sector-bounding spokes, it is not
  absorbed into a sector, it is never offset, it never constrains a meet-point,
  and it does not appear in the ring in any form. It does not raise `n`. As far as
  the layout is concerned, the wire is not there.

The wire exclusion is easy to get wrong in *either* direction, and both errors are
observable:

- **Counting the wire as a leg** inflates `n` by one and therefore inflates the
  boundvert count by one — which, at exactly the valence where the fill's shape
  turns over (§8.3.0.2's 2 / 3 / ≥4 discriminant), changes a no-fill into a fan or
  a fan into a whole n-gon. Wrong face count, wrong face sizes.
- **Refusing to bevel a vertex whose disk carries a wire** is equally wrong: the
  bevel proceeds normally, and produces *exactly* the answer the same mesh without
  the wire would produce. The wire is **inert**, not disqualifying.

What happens to the wire *afterwards* is a separate, purely local phase, run once
every ring exists — see **§8.3.0.4**, which pins the re-attachment rule, its
count consequences, and its worked oracle. Read that section before implementing
any of this: the wire is inert during layout but it is **not** untouched, because
the original vertex it hangs off is consumed.

> **Vertex mode is the exception, and it is pinned.** Under `affect == VERTICES`
> (§3–§6) the disk is the **full** incident-edge set — wire spokes included — and
> a wire is an ordinary ring member: it gets its **own** ring vert, slid along
> itself by the offset (the §4 slide, with the wire as the slide edge), that ring
> vert is a corner of the cap n-gon like any other, and the wire edge is
> re-attached to it by the same §8.3.0.4 post-pass (trivially, since its own ring
> vert lies *on* the segment from the vertex to the far tip and so is the nearest
> candidate by construction). A wire also counts toward the "at least two incident
> edges" eligibility test of §2.1, so a vertex with one face-spoke and one wire is
> eligible in vertex mode — as is a corner with **nothing but** wires (§6.2.1).
>
> **Where the wire's ring vert lands in the disk order — and hence which face, if
> any, adopts it — depends on whether the fan is closed or open.** The rule the
> reference follows is one rule, but it has two visibly different outcomes, and
> conflating them is the standing trap here. The disk order is built by walking
> maximal chains of *face-sharing* spokes; a wire shares a face with nobody, so it
> can never be inside a chain. It is appended **where the chain runs out**:
>
> - **Closed fan → the wire lands inside a faced sector, and exactly one rebuilt
>   face grows by an extra corner.** The face chain wraps all the way round, so
>   "where it runs out" is the seam where the walk closed — and the two spokes on
>   either side of that seam *do* share a face. The wire's ring vert is dropped
>   between them, and that face picks it up as an extra corner on top of the two
>   ring verts it already gains: it grows by **two** sides, while every other
>   rebuilt face grows by one (§6.1). Worked: vertex-beveling the centre of the
>   3×3 grid-with-wire (10 V / 13 E / 4 F, wire tip above the centre) gives
>   **14 V / 18 E / 5 F** with face sizes `[5, 5, 5, 6]` + the pentagonal cap —
>   five ring verts (four legs + the wire), three quads → pentagons, and the one
>   quad whose sector holds the wire → a hexagon.
>   - **Which** face that is, is **not geometrically determined.** Nothing pins a
>     wire's slot in the disk order the way face-sharing pins a faced spoke's; the
>     seam the reference's chain walk closes on is an artefact of where the walk
>     started. Two implementations with different disk-anchor conventions can
>     legitimately hand the extra corner to *different* faces from the same input —
>     a genuine order-of-construction artefact, not an invariant. An A/B comparison
>     of a **closed-fan** vertex-mode wire fixture is therefore only safely asserted
>     up to that choice unless the disk order is matched exactly. (Contrast §6.6.1,
>     where a wire leg is a *degeneracy* that can starve the unbeveled-donor clause:
>     same spoke, different failure surface.)
> - **Open fan → the wire lands in the GAP, and NO rebuilt face adopts it.** Here
>   the chain runs from one boundary spoke to the other and stops, so "where it runs
>   out" is the faceless gap — and the wire is appended there, *regardless of where
>   the wire points geometrically*. A wire whose direction projects squarely into
>   the middle of a faced sector is **still** slotted into the gap. Consequences,
>   all of them observable:
>   - **Every rebuilt face grows by exactly one** (§6.1). Nothing grows by two.
>   - The wire's ring vert is a corner of the **cap** only — which exists, because
>     an open fan of valence ≥ 3 is capped like any other (§6.2). This is the reason
>     the open-fan wire case is *not* merely the closed-fan host-choice artefact
>     wearing a different hat: it changes the face-size **multiset**, not just which
>     face is which. An implementation that hands the wire's ring vert to a
>     chain-end face (the *closed*-fan answer) diverges in counts, not in a tie.
>   - **The host choice is not free here.** Unlike the closed fan, there is nothing
>     to choose: the gap slot is forced, so a whole-canonical-form A/B compare on an
>     open-fan wire fixture is sound.
>   - Worked (the forced case): a single quad, wire hanging off corner `1` into the
>     void — valence 3, one incident face. Beveling that corner gives
>     **7 V / 8 E / 2 F**, sizes `[3, 5]`: the quad grown by one to a pentagon, and
>     a **triangle cap** over the three ring verts (two faced spokes + the wire).
>   - Several wires on one open fan all queue up in the same gap; the cap absorbs
>     them all, and its size grows accordingly.
>
> The two modes agree on radial-1 spokes, which count in both.

## 7.3 Placing the four strip verts (single segment, `OFFSET`)

The two strip verts at an endpoint are placed by sliding **perpendicular to the
beveled edge**, in the plane of each adjacent face, by the offset distance. For
endpoint `a` with the edge direction `dir = normalize(b − a)`:

```rust
// One strip vert per (endpoint, adjacent-face-side).
// `face_no` is the unit normal of the face on that side (fL or fR).
// The slide direction is perpendicular to BOTH the edge and the face normal,
// i.e. it lies in the face's plane and runs square to the edge, pointing INTO
// the face. The sign (which way along that perpendicular) is chosen so the vert
// moves into the face interior, away from the crease.
fn strip_vert_position(endpoint: Vec3, dir: Vec3, face_no: Vec3, offset: f32) -> Vec3 {
    let into_face = cross(dir, face_no).normalize(); // in-plane, square to edge
    endpoint + into_face * offset
}
```

So `aL = strip_vert(a, dir, fL_normal, offset)`, `aR` uses `fR`'s normal (and the
opposite-sign perpendicular, since `fL` and `fR` lie on opposite sides of `E`),
and `bL`, `bR` are the same at endpoint `b`. The four verts form a quad straddling
`E`: `aL`/`bL` ride along `fL`'s side, `aR`/`bR` along `fR`'s side, each offset
the same perpendicular distance from the original edge line.

This is the edge-bevel analogue of §4's slide. Where vertex bevel slid **along**
each incident edge (the chord direction), edge bevel slides **across** the
beveled edge, in each adjacent face's plane. The foundational case uses one
`offset` on both sides. Under the other `offset_type` modes the edge carries a
left and a right offset at each endpoint (§7.9.1): `WIDTH` and `DEPTH` replace
`offset` by a per-edge value read from the dihedral, and `PERCENT` and `ABSOLUTE`
place the strip verts by sliding along the legs instead (§7.9.3).

> **`strip_vert_position` is an approximation that only holds at a *flat,
> square* terminal.** The "slide perpendicular in the adjacent face's plane"
> form above is the placement you get when the terminal corner is planar and the
> unbeveled leg leaves the endpoint at a right angle to the beveled edge —
> exactly the symmetric cube-edge terminal of §7.4. It is **not** the rule BMesh
> uses in general. At an **irregular, non-planar** terminal (the unbeveled legs
> leave at oblique angles and the two adjacent faces are not coplanar with the
> strip), this perpendicular-in-face slide lands the strip vert in the wrong
> place — by an error of order the offset itself (it reaches ~0.1 mesh unit at
> `offset ≈ 0.3` on a valence-3 non-planar corner). The placement BMesh actually
> uses is the **pairwise offset-line meet of the beveled edge against the
> adjacent unbeveled leg**, with the leg carrying offset 0. Like the junction
> meet-point of §7.6.2 it reduces to **intersecting two offset lines in 3-D** —
> but it builds those lines from a **different perpendicular recipe** than any
> §7.6.2 case (an edge-cross local normal, not a shared-face normal; §7.5.1
> states the recipe in full and stands on its own). §7.5 below states that rule;
> treat the `strip_vert_position` form here as the **planar special case** of it,
> useful for building intuition (and for the symmetric cube terminal of §7.4) but
> never as the implementation. Where the two disagree, §7.5's meet rule wins.

### 7.3.1 The §4.1 / §4.4 guards still apply, per side

A strip vert must not be slid so far that it overshoots the far side of its face
or crosses the strip vert coming the other way. The per-side overshoot guard is
the edge analogue of §4.1. `clamp_overlap` is the edge analogue of §4.4, but its
test is different: it visits each face at each endpoint and limits the offset
where a strip vert would slide off an unbeveled leg or where offset lines in one
face would meet (§7.10). The foundational isolated-edge case assumes `offset` is
small enough that the strip fits within both incident faces.

**"Analogue of" is not "the same guard", and the difference is positional.** A
strip vert is placed by a *meet*, not by a slide, so it does not go through
[§4.1's shared slide primitive](04-ring-vert-placement.md#slide-primitive) at all: when it runs past a
leg's far
endpoint it is the **span clamp** of §7.5.2 that catches it — snapping it
**exactly onto** that endpoint. §4.1's slide clamp, which stops `5e-5` **short**,
governs the placements that really are plain slides: this endpoint's leg verts
(§7.5's `n ≥ 4` bullet) and the whole of §4's vertex-mode ring. The two coexist at
a single valence-≥4 terminal, on different vertices of the same ring. Route each
by *how the vertex was placed*, not by *which structure it belongs to*; §4.4.1
[tabulates the three guards](04-ring-vert-placement.md#three-overshoot-guards).

## 7.4 Worked count delta: one cube edge

Take the [cube fixture](../../../bmesh-compat-tests/src/fixtures.rs) (8 V / 12 E /
6 F) and bevel a single edge, say `E = {0, 1}` — incident to the front face
`[0,1,2,3]` (`fL`) and the bottom face `[0,4,5,1]` (`fR`). Both endpoints are
valence-3 (`a = 0` carries `{0,1}`, `{0,3}`, `{0,4}`; `b = 1` carries `{0,1}`,
`{1,2}`, `{1,5}`), and no other edge is beveled, so each endpoint is a terminal
valence-3 corner (§7.5).

Looking straight onto the beveled edge (so `fL` is "above" and `fR` is "below"
the crease line), the crease line `a═══b` is replaced by the strip quad, and the
two original endpoints are each pulled apart into a left+right strip vert:

[![Above, fL and fR share edge E from a to b. Below, the strip shares aL–bL with fL and aR–bR with fR. Its short ends join aL to aR and bL to bR.](../../assets/illustrations/bevel-edge-strip-light.webp)](../../assets/illustrations/bevel-edge-strip-light.webp)

*The heavy lines mark `E` before the bevel and the outline of the only new face
after it. This view omits the two hidden faces and the two faces seen edge-on.
On the closed cube, each edge-on face shares a short end of the strip.*

<details markdown>
<summary>Text diagram</summary>

```
   before: the crease along E = {a,b}        after: the chamfer strip quad

         fL  (above the crease)                    fL  (re-stitched, still 4-gon;
   ......................                          .....................  E side
   :                    :                          aL ---------------- bL   now
   :          E         :                          |   strip quad      |   the
   a ==================== b          -->           |  (aL,bL,bR,aR)     |   long
   :                    :                          aR ---------------- bR   edge
   :....................:                          .....................  aL-bL
         fR  (below the crease)                    fR  (re-stitched, 4-gon; E side
                                                       now the long edge aR-bR)

   a,b removed; aL,aR,bL,bR new; the four-sided strip quad is the ONLY new face.
```

</details>

At a **valence-3** endpoint the corner closes for free: the one face at the
endpoint that is neither `fL` nor `fR` — call it the *third* face — had the
endpoint as a single corner, and now that corner is replaced by the endpoint's
two strip verts, so the third face simply grows by one side (quad → pentagon). No
separate triangle is minted:

```
   endpoint a, the third face (between the two unbeveled edges), before -> after

      ...--- a ---...               ...--- aL                       (the corner
             |             -->            /   \                      vertex a is
       (a was one corner               aL     aR  ...--- aR          replaced by
        of the third face)             the third face now runs       BOTH strip
                                       ... aL aR ... — one more       verts; +1
                                       corner than before            side)
```

**Count delta for this cube edge** (single isolated edge, both endpoints
valence-3 terminal):

- **Verts: +2.** `+4` strip verts (`aL`, `aR`, `bL`, `bR`), `−2` for the removed
  endpoints `a`, `b`. Net `+2` → **10 V**.
- **Faces: +1.** Only the strip quad is new. The two `E`-adjacent faces (`fL`,
  `fR`) stay 4-gons (each swaps its `E` side for the strip's long edge); the two
  *third* faces (one per endpoint) each gain a corner (quad → pentagon) but are
  not new; the remaining faces are untouched. Net `+1` → **7 F**.
- **Edges: +3.** Follows from the closed-surface Euler relation `V − E + F = 2`
  on the genus-0 cube: `10 − E + 7 = 2 ⇒ E = 15`, i.e. `+3` → **15 E**. (The new
  edges are the strip's two end edges `aL–aR`, `bL–bR` and the two long sides
  `aL–bL` / `aR–bR`, net of the one removed original edge `E`; the Euler relation is the
  reliable backstop and the scaffold (§9) asserts the exact totals against the
  BMesh oracle.)

Note this is the **same** `+2 V / +3 E / +1 F` delta as a single interior
valence-3 *vertex* bevel (§2.3) — unsurprising, since both replace a valence-3
corner with one new quad/triangle face and a handful of new verts. The shapes
differ (a strip straddling an edge vs. a cap over a vertex), which the
position-bucket canonical form (§9) distinguishes even though the counts match.
These exact totals are the structural sanity backstop the §9 scaffold asserts
against the oracle; the canonical-form equality is the real parity check.
