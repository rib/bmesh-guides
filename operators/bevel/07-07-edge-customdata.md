# 7.7 Per-edge customdata on an edge bevel

§6.5 gave the per-edge customdata story for **vertex** bevel. This subsection
gives it for **edge** bevel, and it is a separate story because an edge bevel
mints a different set of edges (a strip, a cross-section chain per endpoint, a
junction fill) and sources them from different donors.

The point to take away first, because it is the one an implementor reading §6.7
alone will miss: **this is a copy of the whole per-edge attribute block — crease,
bevel weight, and every custom edge layer — not of the seam / sharp bits.** The
`mark_seam` / `mark_sharp` machinery of §6.7 is a *contiguity-gated variant* of
this copy that runs **on top of** it (§6.7.1 item 1 calls the copy out explicitly),
so an implementation that propagates only the seam / sharp booleans along these
edges will pass every flag test in existence and still silently drop every real
per-edge layer the mesh carries. Land the block copy first; the flag rules refine
it.

Nothing in this subsection is gated on `segments`, on `vmesh_method`, or on the
junction/terminal distinction: it is a property of the attribute copy, not of the
fill.

## 7.7.1 Surviving originals keep their block

Every original edge that is *re-pointed* rather than destroyed — each unbeveled
leg, whose `v` end moves onto the boundvert / strip vert that absorbed it (§7.6.1,
§7.5) — keeps its identity and therefore its per-edge customdata **unchanged**.
This is §6.5 item 1 verbatim. The beveled edge `E` itself is the one original that
does *not* survive: it is consumed by its strip, and its block lives on only
through the copies below.

## 7.7.2 The beveled edge's own block: the two outer longitudinal edges

A beveled edge `E`'s strip has `segments + 1` longitudinal edge-lines running the
length of `E` (§6.7.5.1). Exactly **two** of them inherit `E`'s per-edge block:

> **The two *outer* longitudinal edges of `E`'s strip — profile index `0` and
> profile index `segments` — take `E`'s whole per-edge attribute block.** These are
> the edges along which `E`'s two original adjacent faces `fL` and `fR` are
> re-stitched: each face loses its `E` side and gains the strip's near long edge in
> its place (§7.1 item 4), and the edge that *replaces* `E` on a rebuilt face's
> boundary inherits what `E` carried.

The count is **two, always** — one per adjacent face side, independent of
`segments`, and the same whether the strip's ends are terminals or junctions. The
`segments − 1` **interior** longitudinal edges inherit **nothing** (they are minted
on the fillet interior; no original edge lies along them, so there is nothing to
copy) and take the layer default.

[![Three quads replace E between fL and fR. Edge 0 borders the rebuilt fL and edge 3 borders the rebuilt fR. Edges 1 and 2 lie inside the strip.](../../assets/illustrations/bevel-strip-blocks-light.webp)](../../assets/illustrations/bevel-strip-blocks-light.webp)

*The view shows only the two cube faces beside `E` and the strip that
replaces it. Each number sits above its edge. The heavy lines `0` and
`3` inherit the whole per-edge attribute block from `E`. The thinner
lines `1` and `2` take the layer defaults.*

<details markdown>
<summary>Text diagram</summary>

```
   E's strip, segments = 3, seen from above (E ran left-to-right).
   segments + 1 = 4 longitudinal lines, drawn below. The two OUTER ones
   (index 0 and index 3) ARE the rebuilt faces' new boundaries -- they are
   lines of the strip, not extra lines outboard of it.

   ......... rebuilt fL's interior .........

       ══════════════════════════════════════  index 0  = rebuilt fL's new
                                                          boundary  <- E's block
       ──────────────────────────────────────  index 1  (strip interior) <- default
       ──────────────────────────────────────  index 2  (strip interior) <- default
       ══════════════════════════════════════  index 3  = rebuilt fR's new
                                                          boundary  <- E's block

   ......... rebuilt fR's interior .........

   Four lines total, not six. ══ carries E's per-edge block; ── takes the
   layer default. The segments - 1 = 2 interior lines are the only ones that
   default; at segments = 1 there are two lines, both outer, both inheriting.
```

</details>

## 7.7.3 A rebuilt face's corner run: the winding-outgoing original

The other half of the copy is the one that fills a *corner*, and it is the exact
rule §6.5.1 states for the vertex-bevel chamfer, generalised to a run:

> **Every edge of a rebuilt original face's corner run inherits the per-edge block
> of that face's _winding-outgoing_ original edge at the beveled vertex** — the
> edge along which the face's corner at `v` *leaves* (the same "winding-outgoing"
> relation the disk walk of §7.6.2 is defined by).

Read "corner run" as in §6.7.1.1(a′): when a face is re-stitched, its single corner
vertex `v` is replaced by a *run* of one or more new boundary vertices; the run's
**edges** are the ones this rule feeds. Every edge of the run takes the **same**
donor — the run's interior vertices own no original edge of their own, so there is
nothing per-edge to vary. Where the run is empty (a face whose `v` corner is
replaced by a single boundvert — the ordinary miter-free junction sector, §7.6.1),
the rule mints nothing and does nothing.

Three regimes produce a non-empty corner run on an edge bevel, and this one rule
covers all three:

1. **A valence-3 terminal (§7.1 item 3 / §8.3.0.1).** The one face at the endpoint
   that is neither `fL` nor `fR` — the face spanning the two unbeveled legs —
   absorbs `E`'s **whole far-end cross-section chain** as its corner run. So all
   `segments` chain edges take that face's winding-outgoing leg's block. *Which* of
   the two legs that is, is decided by the absorbing face's winding, and it **flips
   between the two endpoints of `E`** — so it is not "the leg on `fL`'s side" or any
   such fixed choice. Read it off the absorbing face.

   **Why it flips** (the reason matters, because a plausible-sounding wrong one
   invites a wrong fix). It is **not** that the disk walk runs oppositely at the two
   ends: on a consistently-wound surface the disk walks at both endpoints are
   oriented the same way (each is the §7.6.2 winding walk about that vertex's own
   outward normal). The flip comes from **`E` itself**: `fL` and `fR` traverse `E`
   in **opposite directions**, so the face that *leaves* a given endpoint along `E`
   — the face for which `E` is winding-outgoing there — is `fL` at one endpoint and
   `fR` at the other. Now run the §3.2 fan at endpoint `v`: with the disk in walk
   order `E, L1, L2` (`L1`, `L2` the two legs), the face between `E` and `L1` is the
   one whose corner leaves along `E`, and the absorbing face is the *next* one, the
   one between `L1` and `L2` — whose winding-outgoing leg is therefore `L1`, the leg
   it shares with that `E`-leaving face. Since the `E`-leaving face is `fL` at one
   end and `fR` at the other, the donated leg is the one adjacent to `fL` at one end
   and the one adjacent to `fR` at the other. An implementation must **not** encode
   this as "reverse the disk sense at the far endpoint" — the sense is the same at
   both; only `E`'s two side-faces swap which of them is the outgoing one.
2. **A terminal of valence ≥ 4 (§8.3.0.2).** Here `E`'s far-end chain is **not**
   absorbed by any original face — a *new* fan / poly fill face appears on its inner
   side — so the chain edges inherit **nothing** and take the layer default. What
   *does* inherit is the fill's other boundary edges: each rebuilt original face
   between two legs still has a corner run (its `v` corner is replaced by the pair of
   on-edge verts of its two legs), and that run's edge takes that face's
   winding-outgoing leg's block, exactly as in (1). This is the case a rule stated as
   *"the absorbed leg's block lands on the terminal's far-end chain"* gets wrong: at
   valence 3 the far-end chain **is** the corner run; at valence ≥ 4 it is not, and
   the copy lands on the fill's leg-side edges instead.
3. **A mitered sector (§8.9 / §6.7.5.4).** A miter splits a sector's boundvert, so
   that sector's rebuilt faces get a corner run with real edges in it — the miter's
   fill chain — and the same rule applies to them.

Two consequences worth naming, because both are silent under a topology-only gate:

- **A boundary terminal inherits nothing — when the gap falls between `E`'s two
  flanking legs.** The general rule is the one already stated: a rebuilt face's corner
  run takes that face's winding-outgoing leg, so **the terminal inherits iff some
  rebuilt face has a non-empty corner run at all**. A boundary terminal whose faceless
  **gap** sits directly "behind" `E` — i.e. `E`'s two disk-neighbours *are* the two
  boundary legs, which forces valence **3** — has no third face to absorb anything: no
  rebuilt face, no corner run, and the far-end chain takes the layer default. (An open
  cone's rim vertex is the standard example.) This does **not** generalise to every
  boundary terminal. A boundary terminal of valence ≥ 4 keeps genuine interior faces —
  §8.3.0.2.2's worked valence-4 open-fan terminal has `E` flanked by a radial-1 leg on
  one side and a radial-**2** leg on the other, with a third face that *is* rebuilt and
  *does* carry a corner run — and that face donates exactly as in regime (2) above.
  Read "boundary" strictly as radial-1 here: a radial-0 **wire** spoke is a different
  animal entirely — it is not a leg, it is not in the disk, and it neither donates nor
  receives anything (§7.2.1, §8.3.0.4 point 5). The two are routinely conflated and
  must not be.
- **A plain junction's chain inherits nothing.** At a multi-edge junction the
  re-stitched original faces meet the ring **at a single boundvert each** (§7.6.1) —
  they do not absorb the chain — so the cross-section chains and the whole
  vertex-mesh fill interior take the layer default. The **one** exception is the
  valence-4 "cross" weld, whose extra donation rule is §8.3.0.3's closing note; the
  ordinary `n == 2` weld (a valence-3 corner, two beveled edges, sharp miters)
  inherits nothing, and neither do the patch / fill edges of an `n ≥ 3` junction
  ring.

## 7.7.4 Worked oracle — the cube

Tag every cube edge with a distinct per-edge value and bevel **one** edge,
`E = {0,1}` (both endpoints valence-3 terminals; `v0`'s legs are `{0,3}` and
`{0,4}`, `v1`'s are `{1,2}` and `{1,5}`). At every `segments ∈ {1, 2, 3}`:

| New edge | Block it carries |
|---|---|
| The two outer longitudinal edges of `E`'s strip | `E`'s (`{0,1}`) |
| The `segments − 1` interior longitudinal edges | default |
| The `segments` far-end chain edges at `v0` | `{0,3}`'s — the winding-outgoing leg of the face absorbing `v0` |
| The `segments` far-end chain edges at `v1` | `{1,5}`'s — likewise at `v1` |
| Every re-pointed leg | its own, unchanged |

**Derive the two donor legs, don't take them on trust.** The cube corner `v0` is
already decorated in §6.6.1.1: its three surface edges are `{0,1}` (here `E`),
`{0,3}` and `{0,4}`, and its three incident faces are *front* (between `{0,1}` and
`{0,3}`), *left* (between `{0,3}` and `{0,4}`) and *bottom* (between `{0,4}` and
`{0,1}`) — with the fan `{0,1} → {0,3} → {0,4}` running in the §7.6.2 walk sense
(counter-clockwise about the corner's outward normal, §6.6.1.1 step 1). Read the
donor straight off that fan with §3.2's rule (the face between `e_i` and `e_(i+1)`
has `e_i` as its winding-outgoing edge):

- At `v0` the **absorbing** face — the one that is neither `fL` nor `fR`, i.e. the
  one spanning the two legs `{0,3}` and `{0,4}` — is **left**. It sits between
  `{0,3}` and `{0,4}` in the fan, so its winding-outgoing edge at `v0` is
  **`{0,3}`**. That is the donor, exactly as the table says. (And the `E`-leaving
  face at `v0` is *front*, the face between `{0,1}` and `{0,3}` — which is why the
  donated leg is the one *front* shares, per §7.7.3 regime 1's "why it flips".)
- At `v1` the same fan construction about `v1`'s own outward normal picks out
  `{1,5}` — the leg shared with whichever of `E`'s two side-faces leaves `v1` along
  `E`, and that is the *other* one of the pair.

The two terminals donating from *opposite* sides (`{0,3}` lies in `E`'s `fL`;
`{1,5}` lies in `fR`) is the discriminating observation: it rules out every
"whichever leg is on the left/right of `E`" reading and leaves only the
winding-outgoing rule of §7.7.3. It is *also* the observation that rules out the
wrong explanation §7.7.3 regime 1 warns about — the fan at `v1` is **not** reversed
relative to `v0`'s; only `E`'s outgoing side-face differs. Bevel a **second** edge at `v0` (say `{0,3}`) and
`v0` becomes an `s == 2` weld: its chain edges then carry **nothing** (no rebuilt
face absorbs them), while `{0,3}`'s own strip picks up its two outer longitudinal
edges and its far end at `v3` takes `{2,3}`'s block by the same rule.

## 7.7.5 Scope

This is the per-**edge** customdata story. It does not cover per-loop
interpolation across the strip (the loop-data hooks of
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §10; the value rule
is §5.2.5, the donor is the §8 stub), the **per-vertex** blend on the strip verts
(**§5.2.3** — the donor pair is the vertex and the far end of the *leg* the strip
vert sits on, never the beveled edge's far end), the `material`
index on the new faces (§6.6), or the seam / sharp **flags**, which take this copy
as their base and then gate it (§6.7 for the single-segment rules, §6.7.5.2 for the
`segments ≥ 2` restatement). The one edge-bevel per-edge copy *not* in this
subsection is the cross weld's, §8.3.0.3.
