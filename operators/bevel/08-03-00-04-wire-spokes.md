# 8.3.0.4 Wire spokes on a beveled vertex's disk — inert during layout, re-attached to the nearest boundvert

A **wire** spoke is an incident edge of the beveled vertex with **no faces at all**
(radial count 0 —
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §6.2). §7.2.1 already
said what it does *not* do in edge mode: it is not in the disk, not a leg, not a
sector bound, not absorbed, never offset, and it does not raise the valence `n` that
every count in §8.3.0.2 is keyed on. This subsection says what *does* happen to it,
because "inert" does not mean "untouched" — the vertex the wire hangs off is
**consumed** by the bevel (§6.3), and an edge cannot outlive an endpoint.

**The rule, in one sentence.** After **every** beveled vertex's ring is final and
before **any** beveled vertex is freed, a global post-pass re-attaches each wire
spoke to the boundvert — of the ring of the beveled vertex it hung off — that lies
**closest to the wire's far endpoint**, keeping the wire's far endpoint, its
identity, and its attributes.

**It is a global phase, not a per-vertex one.** This is the ordering an implementor
gets wrong first. The post-pass may have to consult the ring at the wire's **far**
end (both ends of a wire can be beveled), so it cannot be interleaved into a
"build ring, then post-pass, then next vertex" loop: the first of the two vertices
would see no ring at the far end, conclude the far end survives, and attach the wire
to a vertex that is about to be consumed — **silently destroying the wire**, which is
precisely the failure this section exists to prevent. The phase order is (lettered, to
keep it distinct from §6.3's numbered *teardown* schedule, which phase E is a part of):

```text
    A.  lay out every beveled vertex's ring          (§7.5 / §7.6 / §8.3.0.2)
    B.  build the EDGE-mode strips and fills         (§7.1 / §8.3.0.2)
    C.  re-stitch the original faces                 (§6.1 / §6.2)
    C'. mint the VERTEX-mode cap                     (§5 step 4 / §5.1) — AFTER C,
                                                     because it ADOPTS the chamfer
                                                     edges C minted and only CREATES
                                                     the gap ones (§2.3's provenance)
    D.  ---- WIRE POST-PASS: this section ----       every beveled vertex, all rings final
    E.  free the consumed vertices                   (§5.1.1's loose-vertex free,
                                                      = §6.3's teardown step 5)
```

Phase B is the *edge*-mode fill machinery only. The vertex-mode **cap** is not a
phase-B fill: it runs at C′, after the re-stitch, precisely because its
adopt-or-create step depends on which chamfer edges C has already built (§5.1). Read
"cap = fill = phase B" and you invert §2.3's mint/adopt provenance — the cap would
mint every ring edge and the re-stitch would find them already there.

Phases C/C′ and D may be interleaved per vertex (neither reads the other's output);
phase E must not begin until phase D has ended for *all* of them.

```rust
// The wire post-pass. Runs over every beveled vertex, AFTER every beveled vertex's
// ring is final and its ring verts are minted, and BEFORE any of them is freed.
fn reattach_wire_spokes(mesh: &mut Mesh, beveled: &[VertexKey]) {
    for &v in beveled {
        let Some(ring) = ring_of(v) else { continue };   // no ring ⇒ nothing to attach to
        for wire in wire_spokes_of(v) {                  // radial_count(wire) == 0
            let far = other_vertex(wire, v);

            // Where does the far end live now? If it was beveled too, it is also
            // about to be consumed, and the wire must land on ITS ring.
            let (near_vert, far_vert): (VertexKey, VertexKey) = match ring_of(far) {
                Some(far_ring) => {
                    // Both ends beveled: pick the closest boundvert PAIR, minimising
                    // over the full |boundverts| x |far boundverts| product. Note the
                    // OUTER loop is this vertex's own ring (point 3): the far end runs
                    // its own visit later, with ITS ring outermost.
                    let (near_bv, far_bv) = argmin_pair(
                        ring.boundverts(), far_ring.boundverts(),
                        |a, b| distance_sq(a.co, b.co));
                    (near_bv.vert, far_bv.vert)
                }
                None => {
                    // Far end survives untouched: pick the boundvert closest to it.
                    let near_bv = argmin(
                        ring.boundverts(),
                        |b| distance_sq(b.co, position(far)));
                    (near_bv.vert, far)
                }
            };

            // Re-create the wire between the chosen endpoints, carrying the original
            // edge's attribute block. If that edge already exists (the far end's own
            // turn in this same pass got there first, and picked the same pair),
            // reuse it, do not double it. This collapses the two visits into one edge
            // whenever the pair argmin is STRICT — and, when it is not, deliberately
            // does not: see point 3.
            create_edge_if_absent(mesh, near_vert, far_vert, /* attrs from */ wire);
        }
    }
    // The original wire edges die with their vertices in the ordinary sweep (phase E).
}
```

Note what both arms scan and what they return. The candidate set is spelled out in the
code — `ring.boundverts()`, never `ring` — because that *is* the rule (point 1), not a
convention of these helpers: a scan over the ring's vertices would sweep in the profile
chain's interior rungs and is the mistake point 1 exists to kill. Both arms bind the
result at the **same** type — two vertex keys, one from the near ring and one either
from the far ring or the far end itself — with the boundvert → minted-ring-vertex
projection (`.vert`) happening in both arms, not one.

Equivalently, and this is the framing to implement if your kernel can do it: the wire
edge is **re-pointed** — its `v`-side endpoint is swapped from `v` to the chosen ring
vertex, and everything else about it (identity, flags, crease, bevel weight, every
per-edge customdata layer) stays put. The delete-and-recreate spelling above and the
re-point spelling are observationally the same, *provided* the recreated edge carries
the original's attribute block; a recreate that mints a default-valued edge is a
per-edge-customdata divergence (§7.7), not a topology one, so it will pass a
topology-only comparison and fail an attribute-aware one.

**The five things the rule pins.**

<ol markdown>
<li markdown="block" value="1">

**Which elements are candidate attachment points: boundverts, and only
   boundverts.** The attachment set is the ring's **boundverts** — `n − 1` of them at
   a terminal (§8.3.0.2's count) and `s` of them, one per sector, at a junction
   (§7.6.1). It is **not** the ring's *vertex* set: the ring also carries the
   beveled edge's profile-chain **interior rungs** (§8.3.0.2's "peaks"), and those
   are *not* boundverts (§8.3.0.2, "Boundvert, not a new element class"). Nor is a
   vmesh-interior or patch vert a candidate. This is what makes the rule
   `segments`-independent (point 4), and it is **not** merely a simplification: the
   oracle keeps it even when a **non-boundvert ring vertex** is *strictly nearer* the
   tip.

   The counterexample is worth stating precisely, because it kills the simplification
   an implementor actually reaches for — *"argmin over the ring's verts"* — and not a
   strawman. Bevel the centre-edge of the 3×3 grid-with-wire at `segments = 2` with
   the tip one unit directly above the centre. The ring is
   `[start, interior_1, end, leg]`; on this flat grid `interior_1` (the peak) lands on
   the **midpoint of the `start`–`end` chord**, which is exactly where the consumed
   centre vertex used to be — distance² **1.0** from the tip, while every one of the
   three boundverts is at distance² **1.0625**. The strictly nearer vertex is *on the
   ring*, and the wire still goes to a boundvert. **The argmin is over the ring's
   boundverts, not over the ring.**

   > **There is no "fill centre" to be tempted by, either.** The terminal fill mints
   > **no centre vertex at any `segments`**: at three boundverts the ring is fanned
   > *from the leg vert*, and at four or more it is emitted whole with no diagonals
   > and no interior at all (§8.3.0.2). If your builder produced a vertex at the
   > consumed terminal's old position and called it a fan centre, it is over-built —
   > that position belongs to `interior_1`, and minting a pivot there is the "fan
   > trap" §8.3.0.2 exists to prevent.

</li>
<li markdown="block" value="2">

**Which boundvert: the geometrically nearest one to the wire's far end.** The
   metric is plain Euclidean distance between the boundvert's *final* position (after
   the width-reconciliation pass of §7.6.4 — the ring is finished before the post-pass
   runs) and the far endpoint's position. Squared distance gives the same argmin; use
   it. The scan runs the ring's boundverts in cyclic order, keeping a *strictly*
   smaller distance — so an exact tie goes to the **earlier** boundvert in that order.
   The origin of the scan is the ring's head: **`start`** at a terminal (§8.3.0.2's
   ring order), and at a junction — where there is no `start` — the boundvert of the
   **first sector the disk walk enters**, `B_0` in §7.6.1's numbering. **Implement the
   head-anchored strict-`<` scan; do not *assert* its outcome.** The distinction
   matters: the scan is what the reference does and it makes your own output
   deterministic, so write it — but neither the tie-break nor the junction's scan origin
   is an observable you may pin cross-backend, because `B_0` is fixed by where the disk
   walk was anchored, which is an order-of-construction artefact of exactly the kind the
   warning below is about. Skipping the scan (leaving junction ties arbitrary) is *not*
   what this licenses.
</li>
<li markdown="block" value="3">

**The far end is untouched — unless it is itself beveled.** In the ordinary case
   the far endpoint is some other vertex of the mesh that the bevel never looks at
   (typically a valence-1 tip): it is **not** moved, not split, not consumed. If the
   far end *is* also a beveled vertex, then it too is being consumed, and the wire has
   to land on a boundvert at *both* ends: the pair chosen is the one minimising the
   distance **between** the two rings' boundverts (a full `|ring_v| × |ring_far|`
   argmin — both rings are tiny, so the quadratic scan is free).

   **The wire is visited once per beveled endpoint, and each visit scans the product
   with its *own* ring as the outer loop.** That is the shape of the rule, and it is
   load-bearing, so do not "optimise" the double visit into a single dedup'd pass per
   wire: the two are *not* equivalent. When the pair argmin has a **strict** minimum,
   the criterion is symmetric, both visits select the same pair, and the
   `create_edge_if_absent` of the sketch above collapses them into one edge — that is
   the whole of the ordinary case. When it does **not** — when two distinct candidate
   pairs are *exactly* equidistant — each visit takes the first minimum **in its own
   ring's order** under the strict-`<` rule of point 2, the two visits can therefore
   land on **different** pairs, the dedup has nothing to collapse, and the wire is
   re-created **twice**: two face-less edges where the untied case has one, i.e.
   **`+1 E`**.

   **This is measured, not feared.** Take the two-grid wire fixture with a **pure-`x`**
   shift, so the two centres are `(1, 1, 0)` and `(4, 1, 0)`, and bevel them
   **towards each other** — grid A's centre along `+x`, grid B's centre along `−x` — so
   the rings are mirror images across the wire's midpoint (`offset = 0.25`,
   `segments = 1`):

   [![The original wire joins A to B. After the cut, two wires join matching flanks of the mirrored rings.](../../assets/illustrations/bevel-wire-tie-light.webp)](../../assets/illustrations/bevel-wire-tie-light.webp)

   *This plan view isolates the wires and the two triangular fills.
   In this example A’s visit joins the two −y flanks below and B’s
   visit joins the two +y flanks above. Each heavy wire has squared
   length 9. The space between them has no face.*

   <details markdown>
   <summary>Text diagram</summary>

   ```text
       ring A (centre (1,1,0), beveled +x)   ring B (centre (4,1,0), beveled −x)
         −y flank  (1.00, 0.75, 0)             −y flank  (4.00, 0.75, 0)
         +y flank  (1.00, 1.25, 0)             +y flank  (4.00, 1.25, 0)
         leg vert  (0.75, 1.00, 0)             leg vert  (4.25, 1.00, 0)

       the product's minimum is d² = 9.0 EXACTLY, and TWO pairs attain it:
           (A −y flank ↔ B −y flank)      and      (A +y flank ↔ B +y flank)
       — a tie between pairs that differ in BOTH elements.
   ```

   </details>

   The oracle emits **two** wire edges here: `(1, 0.75, 0)–(4, 0.75, 0)` **and**
   `(4, 1.25, 0)–(1, 1.25, 0)`. A's visit, scanning its own ring outermost, takes the
   first of the two tied pairs; B's visit, scanning *its* ring outermost, takes the
   other; neither sees the other's edge as its own. Contrast the *translate*-symmetric
   arrangement (bevel **both** centres along `+x`): the minimum is again tied, but the
   two tied pairs **share** their far element (B's leg vert), so both visits break the
   tie toward the same near boundvert, and the oracle emits **one** wire. The doubling
   is specific to a tie between pairs that differ in both elements — but it is real, and
   an implementation that dedups per wire instead of per visit will not reproduce it.

   **This is a closest-*pair* argmin, and that is oracle-probed, not inferred.** The
   cheaper reading — *each end independently picks the boundvert nearest the far
   endpoint's **old** position* — agrees with it on every ordinary fixture, because
   when both rings are small compared with the wire the minimisation separates and the
   two rules coincide. They part company only when a ring's radius is comparable to
   the wire's length, and there the oracle takes the closest pair. Worked: two 3×3
   grids whose centres are `(1, 1, 0)` and `(1.5, 1.6, 0)`, wire between them,
   `offset = 0.4`, the first grid's centre beveled along `+x` and the second's along
   `+y` (so the two rings are *not* translates of one another and nothing ties):

   [![The wire between centres A and B moves to the +y flank of A and the −x flank of B.](../../assets/illustrations/bevel-wire-pair-light.webp)](../../assets/illustrations/bevel-wire-pair-light.webp)

   *This plan view isolates the wire and the two triangular fills.
   The heavy line joins `A +y` to `B −x` after the cut. Its squared
   length is 0.05. Choosing `B leg` by distance to the old centre A
   would give a squared length of 0.29.*

   <details markdown>
   <summary>Text diagram</summary>

   ```text
       ring A                          ring B
         −y flank  (1.0, 0.6, 0)         −x flank  (1.1, 1.6, 0)   ◀── the oracle's far end
         +y flank  (1.0, 1.4, 0)  ◀──    +x flank  (1.9, 1.6, 0)
         leg vert  (0.6, 1.0, 0)         leg vert  (1.5, 1.2, 0)   ◀── per-end rule's far end

       closest pair over the 3 × 3 product:   (1.0,1.4) ↔ (1.1,1.6)   d² = 0.05
       per-end argmin to the far old centre:  (1.0,1.4) ↔ (1.5,1.2)   d² = 0.29
   ```

   </details>

   The oracle re-points the wire onto `(1.1, 1.6, 0)`. Scan the product.
</li>
<li markdown="block" value="4">

**`segments ≥ 2` changes nothing.** The boundvert count is a function of the disk
   alone — `n − 1` at a terminal (§8.3.0.2, "How you count"), `s` at a junction
   (§7.6.1) — and is independent of `segments`; the attachment set is that boundvert
   set; and the post-pass is the same. A larger `segments` moves the boundverts (they
   are the same two flanking verts plus the same leg verts, just with more profile
   rungs *between* them) and adds interior verts to the fill, but never adds an
   attachment candidate. In particular the wire never attaches to a profile-chain
   rung, however much closer to it one might happen to lie (point 1).
</li>
<li markdown="block" value="5">

**Wire spokes carry nothing across the bevel.** They have no faces, hence no corner
   run, hence no role in the seam / sharp propagation of §6.7.1.1 (which is an AND over
   a rebuilt face's corner run) and no role in the customdata donor rules of §6.6.1
   (which are keyed on faces). A wire spoke is not a donor for anything. What it does
   keep is its *own* edge attributes, per the re-point framing above.

</li>
</ol>

**Is the re-pointed wire in `edges.out`?** **No.** §6.3's output rule reports a new
edge iff it is incident to at least one **minted bevel face**, and the re-attached
wire — still face-less by construction — touches none. It is not "new" in the sense
the output slots mean, either: it is the *same* edge, re-pointed. §6.3's exception is
narrower than it may look: it fires for the ring chain of a beveled vertex that has **no
incident faces at all**, so that its chain bounds nothing whatsoever — not for every
face-less edge the operator touches. A wire spoke re-attached here hangs off a vertex
that *did* have faces (that is what gave it a ring to land on), so the exception does
not reach it. (If you carry §6.3's exception in a form that says "wire edges of the
bevel are reported", or in a form keyed on the *edge* being face-less rather than the
*vertex*, tighten it — the §6.2 boundary corner is a face-less-edge case that is
nonetheless **withheld**.)

---

> ### ⚠ The "nearest boundvert" rule is only well-posed when the argmin **discriminates**
>
> The rule is a genuine Euclidean argmin, and on a tip that leans toward one
> boundvert it is unambiguous and reproducible. But the argmin is over a *ring*, and a
> ring is (near enough) a circle: a far endpoint lying on the **axis through the
> beveled vertex** is equidistant from every boundvert, so the argmin is an exact
> `n − 1`-way tie in exact arithmetic — and in floating point the winner is then
> decided by rounding noise in coordinates that were produced by **different placement
> paths** (a flanking strip vert comes from an offset-line meet, §7.5.1; a leg vert
> comes from a slide along its leg, §4). Two boundverts that are mathematically the
> same distance away can land ULPs apart.
>
> This is **not** a hypothetical. Beveling the centre edge of the 3×3 grid whose
> centre carries a wire straight up the axis, the three boundverts all sit at
> distance² `offset² + 1` from the tip — and the oracle's answer *changes with the
> offset*:
>
> ```text
>   offset   boundvert the wire lands on          why
>   ──────   ─────────────────────────────────    ────────────────────────────────
>   0.25     the flanking strip vert at −y        all three distance² EXACTLY equal
>            (first in ring order)                (0.0625 + 1, exactly representable)
>                                                 ⇒ the strict-< scan keeps the first
>   0.30     the flanking strip vert at +y        the three distance² differ by ULPs;
>            (NOT first in ring order)            +y happens to round a hair smaller
>   0.30,    the flanking strip vert at −y        same ring, same rule — only the tip
>   tip 50×  (first in ring order)                moved along the axis; now the +2500
>   further                                       term rounds the ULP gap away again
> ```
>
> So: **the tie-break in point 2 is real (it is what the reference's strict-`<` scan
> from the ring's head — `start` here — does), but on an exact tie you are not
> observing the tie-break — you
> are observing which of three "equal" numbers happened to round smallest.** It is
> stable for a given mesh, offset and build, and it is *not* stable across any of
> them.
>
> **Consequences you must act on.**
>
> - **Never use an on-axis wire tip as the worked example for the rule, and never
>   assert *which* boundvert wins for one in an A/B test.** The counts (13/18/6 and
>   friends, below) are insensitive to the choice, so a count assertion is safe; a
>   canonical-topology assertion is **not** — it can see which boundvert carries the
>   wire, and it will fail on a rounding difference that means nothing.
>
>   **That count-safety is a statement about the *single-end* tie only.** It holds
>   because *which* boundvert of one ring receives the wire cannot change how many
>   elements exist. A **both-ends pair tie** is a different animal and is **not**
>   count-safe: the two ends' visits can select different tied pairs, the wire is minted
>   **twice**, and the edge count moves by **`+1 E`** (point 3, with the measured
>   two-grid case). Do not A/B a tied both-ends configuration on counts either — it is
>   unassertable on *every* axis, not merely on canonical topology.
> - **Do test the rule on an off-axis tip**, where one boundvert is the strict nearest
>   by a wide margin. That is the fixture that actually discriminates, and it is the
>   one the worked example below leads with.
> - **Do assert the tie-insensitive parts even on-axis**: the counts, and — the sharp
>   one — that the wire lands on a *boundvert* at all rather than on the strictly
>   nearer **interior chain rung** `interior_1`, which is a ring vertex but not a
>   boundvert (point 1).
> - Implement the strict-`<` scan from the ring's head anyway. It costs nothing, it is
>   what the reference does, and it makes your own behaviour deterministic even where
>   the *comparison* to another implementation cannot be.

---

**Worked oracle — a 3×3 grid with a wire spoke at its centre.** Take the 3×3 vertex
grid (9 verts, 12 edges, 4 quads; centre vertex `c = (1,1,0)`), add a wire vertex
`tip` and a wire edge `c–tip`: **10 V / 13 E / 4 F**. Bevel the single edge
`E = c–b` at `offset = 0.25`, where `b = (2,1,0)` is the mid-right **boundary**
vertex. Both endpoints of `E` are terminals:

- **At `c`:** the disk has **four** faced spokes (`E` plus three grid legs: `−y`,
  `−x`, `+y`) and one wire — face-bearing valence `n = 4`, the wire excluded (§7.2.1).
  So: **3 boundverts** — `start` and `end` flanking `E` (landing on the `−y` and `+y`
  legs at `(1, 0.75, 0)` and `(1, 1.25, 0)`), plus **1 leg vert** (`n − 3 = 1`) on the
  one non-flanking leg, the `−x` one, at `(0.75, 1, 0)`. Three boundverts ⇒ a
  **fanned** fill (§8.3.0.2).
- **At `b`:** a **boundary** terminal (§8.3.0.2.2) of face-bearing valence `n = 3` —
  **2 boundverts**, **no fill**.

**Put the tip off-axis, at `(0.4, 1, 1)`** — leaning out over the `−x` leg. Then the
argmin is decisive, and there is nothing to argue about:

```text
    distance² from tip (0.4, 1, 1) to each of c's three boundverts
    ──────────────────────────────────────────────────────────────
      leg vert   (0.75, 1.00, 0)   0.35² + 0²    + 1  =  1.1225   ◀── strict minimum
      start      (1.00, 0.75, 0)   0.60² + 0.25² + 1  =  1.4225
      end        (1.00, 1.25, 0)   0.60² + 0.25² + 1  =  1.4225
```

and the oracle re-points the wire onto the **leg vert at `(0.75, 1, 0)`** — at
`segments = 1`, `2` and `3` alike (point 4). Lean the tip the other way, to
`(1, 1.6, 1)`, and the same mesh hands the wire to the **`+y` flanking strip vert at
`(1, 1.25, 0)`** instead. Same ring, same rule, different winner, no rounding involved:
that is what a discriminating fixture buys you.

**The counts, derived.** At `segments = 1`:

```text
    verts  9 − 1 (c consumed) − 1 (b consumed) + 3 (c's ring) + 2 (b's ring)  = 12
           + 1 (the wire tip, untouched)                                      = 13

    edges  12 original grid edges
           − 1  E itself, consumed                               ⇒ 11 survive
             ·  c's three legs   — RE-POINTED onto ring verts, not new: no delta
             ·  b's two legs     — likewise: no delta
           + 3  ring edges at c  (start–end, end–leg, leg–start)
           + 1  ring edge at b   (its two boundverts joined: start–end)
           + 2  strip rails      (start_c–start_b, end_c–end_b: the chamfer's sides)
                                                                 ⇒ 11 + 6 = 17
           + 1  the wire — re-pointed, so neither created nor destroyed     = 18

    faces  4 rebuilt originals + 1 strip quad + 1 fan triangle                  = 6
```

**13 V / 18 E / 6 F** — which is exactly what the oracle emits. Note how the edge
column works: a *leg* is re-pointed (survives, no delta), the beveled edge `E` is
consumed, and the **new** edges are exactly the ring edges plus the strip rails. That
is the column implementations most often get wrong, because it is tempting to count
the legs as new.

The face-size multiset is the sharper check, and it comes out too: `[3, 4, 4, 4, 5, 5]`
— the fan **triangle**; the strip **quad**; the two faces radial to `E`, which each
replace one corner at `c` and one at `b` with a single boundvert and so stay **quads**;
and the two faces *away* from `E`, whose corner at `c` is bounded by two legs that land
on **different** boundverts (a flank and the leg vert) and so each gain a vertex,
becoming **pentagons**.

Raising `segments` moves only the strip and the fan — the boundvert count, and hence
the wire's attachment set, is untouched (point 4). At `segments = s` each terminal's
ring gains `s − 1` interior verts on the arc from `start` to `end` (§8.3.0.2's
`interior_1 … interior_(s−1)`):

```text
    segments = 1:  13 V / 18 E /  6 F     (1 strip quad, 1 fan triangle)
    segments = 2:  15 V / 22 E /  8 F     (2 strip quads, 2 fan triangles)
    segments = 3:  17 V / 26 E / 10 F     (3 strip quads, 3 fan triangles)
```

Each step adds `+2 V / +4 E / +2 F`, and every one of those is placeable:

```text
    +2 V   one ring-arc interior vert at c, one at b
    +4 E   +1 ring-arc edge at c   (the start→end arc gains a sub-edge)
           +1 ring-arc edge at b   (likewise)
           +1 strip rail           (rails run c-side vert → b-side vert, one per
                                    profile rung: s + 1 of them, so +1 per step)
           +1 fan spoke at c       (the fan radiates from the leg vert to every
                                    ring-arc vert: s + 1 of them, so +1 per step)
    +2 F   +1 strip quad, +1 fan triangle
```

In every case: **the wire-free grid's own answer for `E`, plus one vertex and one
edge.**

**The `+1 V / +1 E` identity, scoped.** Let `M∖w` be the mesh with the wire spoke `w`
deleted **and its far tip deleted too** — which is only a well-formed comparison when
that tip is **loose after `w` goes**, i.e. the tip has valence 1. In that case, for
any bevel selection not containing `w`:

```text
    bevel(M)  ==  bevel(M∖w)  +  the tip vertex  +  the one wire edge
                  \__________/
                   isomorphic, element for element, face size for face size
```

— i.e. **+1 V / +1 E / +0 F**. If the far tip is *not* loose (the wire is a chord
between two vertices that are otherwise connected), then `M∖w` is `M` minus the wire
edge only, and the identity reads **+0 V / +1 E / +0 F**. Either way the wire
contributes **no face and no ring vert**; only its own two elements, or its one.

The **+0 V / +1 E / +0 F** reading is the one the both-ends case lands in, and it is
the cleanest statement of what the post-pass has to preserve. Two disjoint 3×3 grids
joined only by a wire between their centres (18 V / 25 E / 8 F), with one edge beveled
at each centre so that *both* wire endpoints are consumed, comes out at
**24 V / 35 E / 12 F** at `segments = 1` — which is exactly twice the wire-free
single-grid answer (12 V / 17 E / 6 F each) **plus the one wire edge**. The wire's
elements are conserved, not recreated: get the phase order wrong and the count drops
to 34 E with the wire silently gone.

Had the wire been counted as a leg, `c` would have read as valence 5 → **4** boundverts
→ the fill switches from a fan to a **whole n-gon** and the ring gains a vert: `14 V` at
`segments = 1`, not 13, with a quad where the oracle has a triangle. The identity above
is therefore not just a count coincidence — it is the observable signature of the wire
having stayed out of the layout.

**Three ways to get this wrong.**

- **Declining the bevel.** A guard that refuses to build a corner whose disk carries a
  face-less spoke (typically because the corner-ring walk, being a walk over face
  corners, cannot *reach* a wire and so fails a "did I cover the whole disk?" check)
  declines a bevel the reference performs. The guard is asking the right question of the
  wrong set: the walk must cover every **faced** spoke, and the wire is legitimately not
  among them. Fix the *denominator* (`n` = face-bearing valence, §7.2.1), do not widen
  the walk.
- **Carrying the wire as a "leg the fill does not span".** Tempting, and wrong: it
  smuggles the wire back into the boundvert count and flips the fill's shape at exactly
  the valences that matter. There is no such thing as a leg without a boundvert. The wire
  is not in the layout at all — its entire interaction with the bevel is the post-pass
  above.
- **Silently destroying the wire.** The complement of the previous error, and the worst
  of the three: if the corner walk simply ignores the wire and the original vertex is
  then freed as "loose", the wire edge and its tip go with it. The post-pass is what
  stops that; it must run for **every** beveled vertex, not only the ones that got a
  fill — and, per the phase order above, it must run for every beveled vertex *before*
  any of them is freed, or a both-ends-beveled wire is destroyed by exactly this route.
