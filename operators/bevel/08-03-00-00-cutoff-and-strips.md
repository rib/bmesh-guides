# 8.3 [V-CUT] Cutoff vmesh fill (`vmesh_method == CUTOFF`)

`vmesh_method` chooses how the multi-segment corner patch is *filled* once [P]
has placed the boundvert ring (§8.2). The default `ADJ` tiles the corner with a
rounded subdivided grid blending the arriving profile strips (the [V-ADJ] stub).
`CUTOFF` is the alternative: instead of rounding the corner, it **slices it off
with a flat cut**, producing a small set of flat polygons whose interior is
combinatorially simple — and, in the common 3-way case, *forced*, which is what
makes it strictly A/B-comparable.

The mental model: imagine the rounded `ADJ` corner as a dome over the ring; the
cutoff replaces the dome with a set of flat faces that fold down from the ring to
a lower **bottom ring** of corner verts, like chamfering the dome flat. Each
sector contributes one flat "cut" face spanning its profile chain; the bottom
ring of corner verts is closed off by one bottom face.

**A note on what cutoff presupposes.** Everything below — the cut faces, the
bottom face, the down-push — runs *after* the per-boundvert profile chains
(§8.2.2) and the per-edge **multi-segment strips** (§8.3.0) already exist. The
cutoff fill mints no chain vert and no strip face of its own; it consumes the
profile-chain verts as its cut faces' top edges and adopts the chain edges the
strips already built. So the strip construction (§8.3.0) is a prerequisite of
cutoff, not a part of it — and, crucially, it is the same strip-and-vmesh
machinery the adjacency grid uses, which is why the default-profile cutoff is
**not** a self-contained [P]-only fill (§8.3.6).

## 8.3.0 The multi-segment strip along each beveled edge

Before any corner can be filled, each beveled edge must shed its **multi-segment
strip** — the `segments`-wide ribbon of faces running the length of the edge,
the multi-segment generalisation of the single-segment strip quad (§7.1 item 2 /
§7.6). This is the structure §8.3.2's cut faces adopt their top edges from, and
§7.6 only ever built the `segments = 1` case (a single quad); the multi-segment
strip is distilled here.

**The two endpoints each contribute a profile chain.** A beveled edge `E` runs
between two endpoints, `p` and `q`. *Each* endpoint is a junction-or-terminal
corner with its own boundvert ring (§7.6.1 / §8.2.1) and its own profile chains
(§8.2.2). The strip of `E` spans the **rung-to-rung** correspondence between
`E`'s profile chain at `p` and `E`'s profile chain at `q`:

- At endpoint `p`, edge `E` owns a chain `P_0^p, P_1^p, …, P_segments^p` running
  across the patch-boundary edge on `E`'s side of `p`'s ring. `P_0^p` and
  `P_segments^p` are two of `p`'s boundverts (the two flanking `E`, §7.6.1); the
  interior `P_1^p … P_(segments−1)^p` are the [S] profile-chain samples
  (§8.2.2) — even-**chord** samples of the profile curve at the general `r`
  (§8.6.4), which coincide with even-arc samples only on the circular default.
- At endpoint `q`, symmetrically, `E` owns a chain `P_0^q, …, P_segments^q`.

**The strip is `segments` quads stacked along the edge.** Number the rungs so
that rung `k` of the strip joins `p`'s chain sample `k` to `q`'s chain sample
`segments − k` (the two chains run *toward* each other, so `p`'s sample `0` pairs
with `q`'s sample `segments`, and vice-versa). The strip is then the `segments`
quads, one per `k` from `1` to `segments`:

[![The p chain runs from P0^p to P3^p above the q chain from P3^q to P0^q. The three quads follow counterclockwise paths and traverse each shared edge in opposite directions.](../../assets/illustrations/bevel-strip-winding-light.webp)](../../assets/illustrations/bevel-strip-winding-light.webp)

*Before shows the two profile chains laid out as straight rows.
After joins sample `i` at `p` to sample `3 − i` at `q` along the
length of `E`. Each inset dot starts a directed edge use.
Follow its arrow around the quad. Both short sides run toward
lower sample indices.*

<details markdown>
<summary>Text diagram</summary>

```
   strip of E at segments = 3 (4 rungs at each endpoint):

      p's chain:   P0^p --- P1^p --- P2^p --- P3^p     (across p's ring on E's side)
                    |        |        |        |
      strip quads:  | quad1  | quad2  | quad3  |        (segments = 3 quads)
                    |        |        |        |
      q's chain:   P3^q --- P2^q --- P1^q --- P0^q     (q's chain, reversed)

   quad k (k = 1..segments) has four corners, two on each endpoint's chain:
       p side:  P_(k-1)^p  and  P_k^p
       q side:  P_(segments-k)^q  and  P_(segments-k+1)^q

   and they are walked in THIS directed cycle (the direction is part of the
   rule — see below).  Arrows are the traversal order, not the geometry:

       P_(k-1)^p          ──▶  P_(segments-k+1)^q   along the LENGTH of E
       P_(segments-k+1)^q ──▶  P_(segments-k)^q     ACROSS E at q, index DOWN
       P_(segments-k)^q   ──▶  P_k^p                along the LENGTH of E
       P_k^p              ──▶  P_(k-1)^p            ACROSS E at p, index DOWN
                                                    — closes the cycle
```

</details>

Each quad therefore has two **long** sides running along the strip — one on each
adjacent original face's side, the *longitudinal* edges of §6.7.5.1 — and two
**short** sides running across `E`, one at each endpoint. (Two vocabularies meet
here. The numbering sentence above calls the `k`-th chain-to-chain
correspondence "rung `k`", which is a longitudinal edge; §7.8.3 reserves *rung*
for a short side and *rail* for the outermost two longitudinal edges. Where it
matters below, the sides are named by what they do — "along the length of `E`"
versus "across `E`" — so neither convention has to be picked.)

**The cycle above is directed, and the direction is part of the rule.** Index
each chain **forward from that endpoint's `P` side label** (§7.8.3's
`prev_face(E)` end), i.e. `P_0^p = P(p)` and `P_segments^p = N(p)`.

> **Mind the glyph collision.** `P_k^p` with a subscript is a *chain sample* —
> the `k`-th vert of `p`'s profile chain along `E`. `P(p)` with parentheses is a
> *side label* — the boundvert on the `prev_face(E)` side at `p`. They are
> different things that happen to start with the same letter, and the sentence
> above says the two coincide only at the endpoints of the chain: `P_0^p` (the
> sample) *is* `P(p)` (the label), and `P_segments^p` is `N(p)`. No interior
> sample carries a side label at all.
>
> **And note the labels are available here.** `P(·)` / `N(·)` are defined at
> **every** beveled endpoint — junction or terminal — because they are read off
> that endpoint's normalised rotational order and `E`'s two flanking-face slots
> in it (§7.8.1(a), §6.6.1), which exist wherever `E` arrives at a beveled
> vertex. §7.8.6's **"Junctions are out of scope"** bullet restricts the *collapse*
> (§7.8.2) to terminals; it does not restrict the labels — it says so explicitly,
> naming this subsection — and this subsection's general multi-segment strip is
> entitled to them at both of its ends.

With that indexing, the
emitted cycle is exactly the one drawn — leave `p`'s chain at sample `k−1`, cross
to its cross-label partner at `q`, step **down** `q`'s chain, and close by
stepping **down** `p`'s. Reading both chains *forward* instead — `P_(k−1)^p —
P_k^p — P_(segments−k)^q — P_(segments−k+1)^q` — gives the same four corners, the
same pairing, and the **reverse** face. §7.8.3's "The strip's absolute winding"
states the rule, its two equivalent readings, and the one configuration (the
inconsistently-wound flank pair) where no adjacent face is available to recover
the direction after the fact.

At `segments = 1` this collapses to the single quad
`P_0^p — P_1^q — P_0^q — P_1^p` — i.e. `P(p) — N(q) — P(q) — N(p)`, which is the
cycle §7.8.3's label-anchored `strip_quad` pseudocode spells out. Cite that
pseudocode for the direction, **not** §7.1's `aL—bL—bR—aR`: as §7.8.3 now
records, §7.1's `L` / `R` names are never anchored to `prev_face(E)` /
`next_face(E)`, so on the consistently-wound pair assumed here that sequence reads
as either this cycle or its reverse depending on which way a reader binds them
(and where the flanks disagree it loses the pairing too — §7.8.3). §7.8.3 also derives the direction
from §5.1's radial-2 condition using no `L` / `R` naming at all, which is the
form to check an implementation against. With that reading, the foundational
strip is recovered here winding included.

**Both ends carry interior chain verts.** The load-bearing point for cutoff is
that the strip carries the profile chain at **both** its ends — at the junction
end *and* at the terminal far end. There is no asymmetry where one end is a full
`segments + 1` chain and the other a single point: every endpoint of every
beveled edge owns a conceptual corner record — the same per-beveled-vertex
junction structure on both ends — carrying a profile chain on `E`'s boundvert
pair, so both ends of the strip have `segments + 1` rungs. The terminal far end
therefore is **not** a single absorbed vertex the way the single-segment close
treated it (§7.4): at `segments ≥ 2` the strip arrives at the terminal a full
`segments + 1` rungs wide, and the terminal's two flanking boundverts plus the
mirrored interior chain verts are what receive it. What the terminal does **not**
get — and this corrects an earlier framing — is a *fill face*: as §8.3.0.1 shows,
a valence-3 terminal still closes with **no** corner polygon even at `segments ≥
2`. The full chain is present; the fill is absent. (Where the terminal *would*
add a fill face is a higher-valence terminal — §8.3.0.1.)

### 8.3.0.1 The valence-3 terminal far end at `segments ≥ 2`

A terminal endpoint is one where exactly **one** beveled edge `E` arrives, with
the rest of the disk made of unbeveled legs. Its corner is built by the
**single-beveled-edge boundary builder** — a distinct code path from the
multi-beveled-edge junction builder of §7.6, and the source of the most important
correction in this subsection: **what fill (if any) a terminal gets is decided by
how many boundverts the ring ends up with, and a valence-3 terminal ends up with
exactly two — so it gets no fill face at all, even at `segments ≥ 2`.**

This must be stated carefully because the earlier framing of this subsection was
wrong. It claimed every multi-segment terminal builds a full cutoff fill. It does
not. The accurate rule has three cases, keyed on the terminal's disk valence.

(The **junction** with a two-boundvert ring — a vertex where exactly *two* beveled
edges arrive — obeys the same "two boundverts ⇒ no fill" rule, but resolves its
two boundary arcs by a **weld** rather than by the mirror-copy this subsection
describes, because it has two profiles to reconcile instead of one. That case is
§8.3.0.3.)

**The boundvert ring at a terminal (the single-beveled-edge builder).** Number
the disk so `E` is the beveled edge and walk the disk from `E`:

- **First boundvert** — the meet of `E`'s preceding leg and `E`, placed by the
  **terminal leg meet of §7.5.1** (`terminal_strip_vert`, called with
  `first = leg_prev`, the disk **predecessor**). This is *not* §7.6.2's junction
  solve and does *not* use §7.6.2's perpendicular recipe: the two offset lines are
  built from the **local normal the three-regime dispatch selects** (§7.5.1,
  "Three regimes") — an edge-cross normal in the ordinary regime, the sector
  face's own normal in the shallow regime — and the meet is the closest-approach
  point on the **first** line, here `leg_prev`'s own line (which, carrying
  offset 0, is the leg itself). Nothing about a single arriving edge makes this
  planar: at a **regime-2** terminal the two lines are genuinely skew, and there
  is no plane containing the leg for a "planar offset-in-plane" to happen in.
  This boundvert **owns `E`'s profile chain** (it is the chain's `start`).
- **Second boundvert** — the meet of `E` and `E`'s following leg, the *same*
  §7.5.1 solve at the next disk position, so here `first = E` and the meet lands
  on **`E`'s offset line**, laterally `offset` off `leg_next` — not on
  `leg_next`'s line. The terminal ring is asymmetric by construction; see
  §7.5.1's "Which line is 'first'" for the measurement that pins it. Only when
  the two lines happen to be coplanar (a planar terminal, or any regime-3 sector)
  do the two readings coincide. This is the chain's `end`.
- Both flanking boundverts are then subject to the **zero-offset span clamp** of
  §7.5.2, which can snap either of them bodily onto its leg's far endpoint —
  **but only because they were placed by a meet.** Under `PERCENT` / `ABSOLUTE`
  the two flanking boundverts are placed by a plain slide along the leg instead
  (§7.5.3, and §7.5.2's "armed on the meet, not on the terminal"); there is then
  no meet to post-check, and their overshoot is caught by
  [§4.1's slide clamp](04-ring-vert-placement.md#slide-clamp), landing them `5e-5` **short** of the
  endpoint rather than exactly on it. The `5e-5`-versus-`0` difference is
  `offset_type`-keyed here, and §4.4.1's
  [three-guard table](04-ring-vert-placement.md#three-overshoot-guards) tabulates it.
- **One on-edge vert per *additional* leg** — for each unbeveled leg that is **not
  adjacent to `E`** (i.e. legs strictly between the two `E`-flanking legs in disk
  order), one vert slid along that leg from the terminal vertex (§7.5). This is an
  **unbeveled-leg boundvert** in §6.6.1's exact sense — a boundvert like any other,
  just one placed by a plain slide rather than by a leg-meet solve, and §6.6.1's
  donor rule (`prev_face` of its unbeveled edge) applies to it unchanged. Where this
  subsection needs to *name* it, it calls it a **leg vert**; that is a nickname for
  the fill's fan pivot, not a new element class. Its slide distance is the beveled
  edge's spec offset, **lengthened by `√2` in two cases and only those two**:

  ```text
     leg_slide_distance = offset_spec(E) · (√2  if profile_type == CUSTOM
                                                or (profile_type == SUPERELLIPSE
                                                    and profile < 0.25)
                                            else 1)
  ```

  **`offset_spec(E)` is the offset *specified* for `E`** — the per-edge width the
  caller asked for (the operator's `offset`, as modulated by any per-edge weight or
  `offset_type` conversion, §7.2). It is deliberately **not** the *reconciled* offset
  that §7.6.4's width-reconciliation pass may have settled on for `E` at a **junction**
  elsewhere along it: reconciliation can pull `E`'s offsets away from spec at one end
  and, per §7.6.4.4, that adjustment ripples as far as this terminal — but the leg
  slide still reads the **unreconciled specified** value. An implementer arriving here
  straight from §7.6.4 will instinctively reach for the reconciled number; that
  diverges. Read spec.

  **Why `√2`, geometrically.** Think of the terminal's cross-section in the profile
  plane as living inside a box: the two `E`-flanking boundverts sit one `offset` out
  along their respective rim directions, which meet at a right angle in that plane, so
  every point a profile can sweep lies inside a square of side `offset` anchored at the
  terminal vertex. The **round and flat** superellipse cross-sections (`profile ≥ 0.25`)
  bow *towards* the terminal vertex — they stay well inside that square, hugging the
  chord, so a fill pivot placed a plain `offset` out along the leg already sits outside
  everything they sweep. The **concave-notch** half of the family (`profile < 0.25`) and
  an **arbitrary custom** profile do the opposite: they can push out towards the square's
  far **corner**, and the corner is `offset·√2` from the terminal vertex, not `offset`.
  A fill pivot left at the plain `offset` would then lie *inside* the swept
  cross-section, and the fill faces hinged on it would cut through the profile surface.
  Sliding the pivot to the worst-case corner distance — `offset·√2` — puts it at or
  beyond anything those profiles can reach, so the fill can never slice into the sweep.
  The factor is a bound, not a fit: it is the box diagonal, and it is applied to the
  whole of both families rather than solved per profile.

  Read the gate exactly as written: the test on `profile` is **strict**, so the
  straight-chord value `profile = 0.25` itself (§8.6.2) does **not** trip it — the
  whole `profile ≥ 0.25` half of the superellipse family (flat chord, round arc,
  square) slides the **plain** offset, and only the concave-notch half *below*
  `0.25`, plus every **custom** profile regardless of its shape, slides `offset·√2`.
  The slide is keyed on the profile *type* alone, never on the custom curve's
  sample chain — the chain itself (however the control points evaluate to it, per
  §8.6.3.1) does not enter this decision.
  Do not confuse this with the **offset-meet** factor `1/sin(θ/2)` that places the
  two `E`-flanking boundverts (§7.5.1) — that one is keyed on the **dihedral
  angle** (and also yields `offset·√2` at a right dihedral), never on the profile.
  Two distinct `√2`s, two distinct causes. (§8.3.0.2.1 measures the plain-offset
  arm at `profile = 0.25` against `profile = 0.5` and finds the leg vert
  byte-identical, which is what the strict `<` predicts.)

  **This rule is not a `segments ≥ 2` rule and not a cutoff rule.** It is stated
  here because this is where the leg vert is first named, but it lives in the
  boundvert-ring construction that every terminal runs: it applies at
  `segments = 1` (§7.5's `n ≥ 4` bullet), under **[V-ADJ]** exactly as under
  **[V-CUT]**, and it is entirely independent of `segments`. A sweep over
  `segments` at fixed `profile` and fixed `offset` reads the leg vert at the
  *identical* coordinate every time.

  **It is also not §8.6.4's working curve.** The `profile < 0.25` predicate here
  and the `r < 1` predicate that selects §8.6.4's anti-diagonal working curve are
  the *same threshold* (§8.6.2 maps `profile = 0.25` to `r = 1`) but they are
  unrelated mechanisms: §8.6.4 changes how the **profile chain's interior samples**
  are spaced along a cross-section, and its effects are confined to the chain
  (§8.6.4's scope statement says so). This rule changes where a **leg vert** — a
  boundvert on an edge the profile never touches — is placed. Anything that
  displaces a leg vert and *only* a leg vert is this rule, not that one. The
  coincident threshold makes them easy to conflate and the conflation sends a
  reader to the wrong subsection.

  <a id="leg-slide-clamp-knee"></a>

  **Interaction with §4.1's slide clamp — the knee at `|leg| / √2`.** The
  lengthened distance is fed to the ordinary
  [slide primitive](04-ring-vert-placement.md#slide-primitive), so it meets
  §4.1's guard unchanged: if it exceeds the leg's own length the vert is placed
  a fixed `5e-5` **short of the leg's far endpoint**, and stays there however
  much larger the requested distance grows. Because the two branches feed that
  guard *different* distances, they have **different knees** on the same leg:

  ```text
     leg length L,  requested offset t,  leg slide distance d

       profile >= 0.25 (and superellipse):  d = t          clamps when t > L
       profile <  0.25,  or custom type:    d = t·√2       clamps when t > L/√2

     so the concave / custom branch starts clamping at
         t = L / √2  =  0.70711 · L
     while the round / flat / square branch does not clamp until t = L.
  ```

  That is what makes this guard reachable on realistic input **by the
  profile-keyed route**: on the `profile ≥ 0.25` branch a leg vert only clamps
  once the offset exceeds the
  entire leg, which `clamp_overlap` (§4.4) normally prevents and which a caller
  rarely asks for. On the concave / custom branch it clamps from **`70.7 %` of
  the leg**, comfortably inside the range a user sweeps. (It is not the *only*
  route: §4.3's `WIDTH` / `DEPTH` re-measurement is profile-blind and can hand
  the primitive an overshooting slide from a small offset on any profile — see
  §4.1's "profile is not the only route in". The clamp therefore belongs in the
  slide primitive, not on this branch.) An implementation that
  applies the `√2` but omits §4.1's clamp diverges over the whole band
  `t ∈ (L/√2, L]`, and the divergence **grows linearly with the offset** — the
  reference's answer is pinned at `L − 5e-5` while the un-clamped answer keeps
  running out to `t·√2`.

  **Worked, on a leg of length `0.4`** — a hexagonal tube of radius `0.4`, whose
  circumferential edges are therefore each exactly `0.4` long. Bevel **one**
  circumferential edge of an interior ring, at `profile = 0` (square-in, deep in
  the concave band). Each of its two endpoints is a disk-valence-4 terminal (two
  circumferential spokes, two axial), so each has exactly **one** non-adjacent
  leg — the *disk-opposite* one, i.e. the next circumferential edge round — and
  that leg carries the single leg vert. Knee at `0.4/√2 = 0.282843`:

  ```text
     offset t   d = t·√2    clamps?   leg-vert distance from the terminal vertex
     0.20       0.282843    no        0.282843
     0.28       0.395980    no        0.395980
     t = L/√2   0.400000    no*       0.400000     (idealised knee — NOT a sample)
     0.30       0.424264    yes       0.39995      = 0.4 − 5e-5
     0.32       0.452548    yes       0.39995
     0.35       0.494975    yes       0.39995
     0.39       0.551543    yes       0.39995

     * the knee row is the exact real number L/√2 = 0.2828427124746..., and it is
       an idealised boundary, not a measurement. §4.1's trigger is a strict `>`,
       so a slide that resolves to EXACTLY L is not clamped and lands on the far
       endpoint itself — but "exactly" is the whole content of the row, and it
       is unreachable in f32: the printed 6-digit 0.282843 already resolves to
       0.40000007 > 0.4 and CLAMPS, and even the nearest f32 to L/√2 has to
       survive `d` being recomputed from f32 coordinates. Do not use this row as
       a test point. The two rows that bracket it (0.28 and 0.30) are the pins;
       one f32 step above the true knee the vert jumps back to 0.39995.
  ```

  The `0.39995` column is **constant** past the knee — that flatness is the
  fingerprint of the clamp, and it is what distinguishes "clamped" from any
  smooth alternative placement rule. Concretely, on that prism with the terminal
  vertex at `(0.2, 0.34641, z)` and the leg's far endpoint at
  `(−0.2, 0.34641, z)`, every offset from `0.30` upward puts the leg vert at
  `(−0.19995, 0.34641, z)`; an unclamped implementation puts it at
  `(0.2 − t·√2, 0.34641, z)`, i.e. `0.094975` *past* the **far vertex** at
  `t = 0.35` — `9497` quanta of the `1e-5` position grid the canonical comparison
  quantises to ([`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md)) — inverting the
  leg. The quantity an A/B run actually reports is the slightly larger one: the
  divergence is measured against the *clamped* answer at `−0.19995`, not against
  the far vertex at `−0.2`, so it is `0.095025` — **`9502` quanta**, exactly five
  more, the `5e-5` gap itself. Either number is orders of magnitude outside the
  tolerant band (five quanta at these coordinates); the distinction matters only
  because this section is about not confusing "onto the endpoint" with "`5e-5`
  short of it". The whole
  difference is carried by a single mirrored pair of
  vertices — one leg vert per terminal, the two terminals of the one beveled edge
  — with `V`/`E`/`F` unchanged: §4.1's local-footprint signature. Nothing else in
  the operation participates. In particular the reading is **unchanged** by
  `segments`, **unchanged** by `vmesh_method`, and unaffected by what happens at
  the *other* end of the beveled edge: adding more beveled edges there turns that
  endpoint into a §7.6 junction, which uses an entirely different builder, but
  this endpoint is still a terminal with one arriving beveled edge and still
  places its leg vert by this rule. A leg vert clamped `5e-5` short of its far
  endpoint is therefore **not** evidence of anything junction- or fill-related;
  it is this rule and §4.1's guard, and nothing else.

The count of boundverts is therefore `2 + (number of legs not adjacent to E)`, and
**the boundvert count is the fill's discriminant**: two ⇒ no fill, three ⇒ fan,
four or more ⇒ one whole n-gon. Since the ring always carries the two `E`-flanking
boundverts, that count is equivalently "two plus the leg verts", and it is a
function of the terminal's disk valence alone. Keep it in view; §8.3.0.2 turns it
into the fill's one discriminant (with a single profile-**type**-keyed exception at
the three-boundvert case):

| terminal valence (disk edges) | legs not adjacent to `E` (= **leg verts**) | boundverts | fill |
|---|---|---|---|
| **3** (1 beveled + 2 legs) | **0** | **2** | **none** |
| **4** (1 beveled + 3 legs) | **1** | **3** | one fill face, **fanned** from the single leg vert — *unless* a **custom** profile puts that leg vert in the profile plane, which emits it whole (§8.3.0.2) |
| **5** (1 beveled + 4 legs) | **2** | **4** | one fill face, emitted **whole** — no diagonals |
| `n ≥ 5` (1 beveled + `n−1` legs) | `n−3` | `n−1` | one fill face, emitted **whole**; never fanned |

**The valence-3 case (the cube terminal) — no fill face.** With exactly two legs,
neither is "between" the two `E`-flanking legs, so **no on-edge vert is added**;
the ring has just the **two** `E`-flanking boundverts. A two-boundvert terminal
ring is the *through-strip* / weld degenerate: there is no corner polygon to fill,
so the fill kind is **none**. Instead:

- the second (non-chain-owning) boundvert receives the beveled edge's interior
  chain verts **mirrored across in reverse** — interior sample `k` of the
  chain-owning boundvert becomes interior sample `segments − k` of the other — so
  the strip's far rung is the full `segments + 1`-wide chain, and the strip simply
  **runs through** the terminal;
- the original corner vertex is consumed and the surviving unbeveled faces absorb
  the through-strip's boundverts and chain verts along their boundary, exactly the
  single-segment "third face grows" close (§7.4) generalised to a `segments + 1`-
  wide run. No new cut face, no bottom face, no apex.

So the §7.4 "absorbed corner, grows one side" picture **does** carry into the
multi-segment cube terminal — but generalised: instead of absorbing 2 strip verts,
the surviving faces absorb the full `segments + 1` through-chain. The terminal
adds chain verts but **zero fill faces**.

**The through-chain's profile plane is snapped flat to the terminal's rim
(§8.2.2.1).** The chain verts a valence-3 (or higher) terminal contributes are
sampled with the **terminal-far-end plane override**: the profile plane is the
triangle through the terminal vertex and the chain's two endpoints, not the
default `start–mid–end` mid-plane. Because the terminal endpoints and vertex sit
in the plane of the un-beveled legs, this keeps the whole far-end cross-section
flat in that rim plane instead of bulging off along the tilted beveled edge. This
override fires for **every** terminal whose disk has three or more edges, and it
is a frequent silent divergence: skipping it leaves the far-end interior samples
lifted a fraction of `offset` off the rim (see the §8.2.2.1 worked reflex-fixture
numbers). It is independent of what fill (if any) the terminal gets — the
valence-3 through-strip and the valence-≥4 fill-face terminal both snap.

**The higher-valence terminal (valence ≥ 4) — one fill face, *not* a cutoff.**
When a third boundvert appears (an on-edge vert on a non-adjacent leg), the ring
has three or more verts and the terminal *is* given a fill — the ring walk
(chain-owning boundvert, chain interior verts, the chain's `end` boundvert, then
the on-edge leg vert(s)) closed into a polygon, regardless of `vmesh_method`. The
terminal builder does **not** route through the cutoff (or adjacency) machinery;
`CUTOFF` and `ADJ` only ever apply at a **multi-beveled-edge junction** (two or
more beveled edges meeting at the vertex, §7.6 / §8.3).

Whether that closed ring is then **cut into a fan of triangles** or **emitted
whole as a single n-gon** is decided by the **boundvert count** in the table
above:

- **three boundverts (valence 4 — exactly one leg vert)** — the ring is fanned
  from that leg vert. *Exception:* under the **custom** profile type, if the leg
  vert happens to lie in the profile plane, the ring is emitted whole instead
  (§8.3.0.2).
- **four or more boundverts (valence ≥ 5 — two or more leg verts)** — the ring is
  emitted **whole**, with **no** interior diagonals at all, at every profile type.

The ring's **size** is *not* the discriminant, and the profile **value** is not
either; the only profile-keyed influence is the profile-**type** exception above.
Both have been mis-stated here before. **§8.3.0.2 pins the rule, and the fill, to
implementable depth** — the exact vertex set and count, the boundvert-count rule
with its counterexample and its custom-profile exception, each vert's placement
recipe, the winding, and the surrounding re-stitch — with worked oracle numbers;
the paragraph here is only the shape.

**Consequence for the cube-corner CUTOFF scaffold.** Only the junction vertex
`v0` (three beveled edges meeting) is a cutoff fill: it alone builds the
§8.3.2 cut faces + bottom face/apex. Each of the three terminal far ends `v1`,
`v3`, `v4` is a **valence-3 terminal with one beveled edge** — boundvert count 2,
fill **none**: their beveled edges' strips run through with the chain mirrored,
the surviving cube faces absorbing the run. So the scaffold's geometry is **one**
cutoff corner plus **three** through-strip terminals, *not* four cutoff corners.
An implementation that tries to build a cutoff (or any) fill at the terminals will
over-produce faces and fail the strict A/B; the terminals must be closed by the
through-strip / absorb path. This is the single most consequential correction to
the prior framing of this subsection.
