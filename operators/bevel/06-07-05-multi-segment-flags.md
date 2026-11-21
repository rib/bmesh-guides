# 6.7.5 The multi-segment extension: bridging as a run of profile segments

At `segments ≥ 2` a beveled edge is no longer replaced by a single flat chamfer
strip; it sheds a **multi-segment strip** (§8.3.0) whose cross-section is the
`segments`-long profile chain (§8.2.2). The seam / sharp propagation carries over
from the single-segment rule of §6.7.1–§6.7.4 with exactly **one** structural
change — a bridged span, which at `segments = 1` was a *single* patch edge, is now
a **run of `segments` profile-segment edges** — plus one scope restriction:
the parameter-gated bridging fires **only at a genuine multi-edge junction**,
never at a terminal (§6.7.5.4). At a miter junction the bridging still fires for a
gap on the bunch side, regardless of whether the reflex sector is one wide face
(§6.7.5.4 case (3)) or a multi-face fan of absorbed legs (case (4)); what the miter
*does* change is mechanism (1), because splitting a sector's boundvert gives that
sector's **rebuilt faces** a **corner run** whose edges — the miter's fill chain —
inherit the flag under the unconditional §6.7.1.1 AND (§6.7.5.4 cases (2)–(4)).
*Which* of those faces owns which fill edges is decided by the miter mode's own face
partition, and that is what makes case (4) come out the other way from case (3).
The miter *can*
also perturb mechanism (2), but only when a bridge span's ring path actually enters
the split sector. That configuration is **reachable and pinned on both kinds of
miter** (§6.7.5.4 case (5)): at an **inner** miter the split sector sits on the bunch
side, right where the spans run, so case (6)'s arms drive it head-on with a *narrow*
(single-step) span; at an **outer** miter it is reached by a *long* (`m = 2`) span
whose anchor never touches the split sector, which case (5)'s long-span arm pair
drives on case (4)'s own octagonal driver. The outer-miter arms that predate that
pair dodge the configuration — by where they place the flags, not by any limit of the
fixtures, and for two different reasons (§6.7.5.4 case (5)).
Everything else (which mechanism, the gap criterion,
the "bridge nothing but the gap" invariant) is unchanged. This subsection makes
the "run of segments" precise by first naming the edge classes a multi-segment
strip / junction fill introduces, then re-stating each mechanism over them.

## 6.7.5.1 The two edge classes a multi-segment strip introduces

A beveled edge `E`'s multi-segment strip (§8.3.0) and the junction fills at its
two ends contribute new edges of two structurally distinct classes, and the flag
rules treat them differently:

- **Longitudinal (strip-length) edges.** The strip is `segments` quads sharing
  their long edges, so it has `segments + 1` longitudinal edge-lines running the
  length of `E` from one endpoint's cross-section to the other's — one per profile
  index `0 … segments` (§8.3.0). The two **outer** ones (index `0` and index
  `segments`) lie on the boundary between the strip and each of `E`'s two original
  adjacent faces; the `segments − 1` **interior** ones (index `1 … segments−1`) run
  along the interior of the fillet between two new strip faces. A fillet is a
  *ruled* sweep of the profile along the edge, so each longitudinal edge-line is a
  **single** edge spanning the whole length — the strip is subdivided only *across*
  the cross-section, never *along* the length (there are no intermediate rungs
  between the two endpoints).
- **Cross-section (ring) edges.** At each endpoint, `E`'s profile chain — the
  `segments + 1` samples `P_0 … P_segments` on that endpoint's ring, spanning the
  patch-boundary edge on `E`'s side (§8.2.2) — is a run of **`segments`** short
  edges `(P_0,P_1), (P_1,P_2), …, (P_(segments−1),P_segments)`. These are the
  multi-segment generalisation of the single-segment junction's direct patch edge
  `(B_(k−1), B_k)` (§6.7.4): at `segments = 1` the chain collapses to that one
  edge. At a **junction** end the chains lie on the **outermost ring** of the
  junction's vertex-mesh fill (the patch boundary), with a *new* fill face on their
  inner side; at a **valence-3 terminal** end (§8.3.0.1) there is no fill at all and
  the chain's inner side is the **rebuilt original face that absorbs the terminal** —
  which is why the same edge class is inert under mechanism (1)'s AND at a junction and
  *subject* to it at a valence-3 terminal (§6.7.1.1(a), §6.7.5.4). (At a terminal of
  valence `≥ 4` a fan / poly fill face *does* appear (§8.3.0.1 / §8.3.0.2) and the
  chain's inner side is that **new** face, not a rebuilt original — so the AND has no
  rebuilt face to run on; that case is stated-but-unpinned, §6.7.5.5.) The fill's *interior* rings
  that close the corner (§8.5) are a third class that **never** receives a seam /
  sharp flag under any mechanism.

## 6.7.5.2 Mechanism (1) at `segments ≥ 2`: the two outer longitudinal edges, plus any corner run

Mechanism (1) has two halves at `segments ≥ 2`, and they are worth naming
separately because the first is unconditional-per-edge and the second is the
per-face AND of §6.7.1.1. The **longitudinal** half is the subject of most of this
subsection. The **corner-run** half runs over **every rebuilt original face's corner
run, whatever its length** (§6.7.1.1(a′)) — that is the universal gate, and it is
the only one. What varies by regime is merely *how long* the runs are: at a
miter-free junction they are single ring verts (zero edges, so the gate does no
work), at a **mitered** sector they are the miter's fill chain, and at a
**valence-3 terminal** they are the beveled edge's far-end cross-section chain
(only at valence 3 — at a terminal of valence ≥ 4 the chain is absorbed by no
original face and so is no face's corner run; the runs there are the fill's
leg-side edges, §7.7.3 regime 2). The last of those has no
miter and no boundvert split in it, which is why "did this sector's boundvert get
split" is a **reason** and not a gate — see the closing paragraph and §6.7.5.4.

Mechanism (1)'s longitudinal half — the unconditional §6.5-style per-edge attribute
copy (§6.7.1 item 1) — flags, for a seamed / sharp beveled edge `E`, **exactly the
two outer longitudinal edges** of `E`'s strip (index `0` and index `segments`),
because those
are the edges the re-stitched adjacent faces rebuild along `E`'s two original
boundaries and thus the ones that inherit `E`'s per-edge attribute block. This is
the direct generalisation of the single-segment "two long strip-arrival edges
inherit `E`'s flag unconditionally" (§6.7.4): the count is still **two**, one per
adjacent face side, independent of `segments`. It holds at a junction end, at a
terminal end, and everywhere in between — it is a property of the attribute copy,
not of the junction fill.

> **What is being copied is the whole per-edge block, not the flag.** The
> statement above is the seam / sharp *projection* of §7.7.2, which specifies the
> same copy for every per-edge layer: the two outer longitudinal edges take `E`'s
> crease, bevel weight, and custom edge layers along with its seam and smooth
> bits, and the interior longitudinal edges take the layer default. Likewise the
> corner-run half below is the seam / sharp projection of §7.7.3 — with the one
> difference that the flags carry the §6.7.1.1 contiguity **AND** on top of the
> copy, which the underlying block copy does not have. Implement §7.7 first and
> this subsection becomes a refinement of it rather than a separate feature.

The **interior** longitudinal edges (index `1 … segments−1`) and every interior
vmesh-ring edge are **never** flagged by mechanism (1): they descend from no
original flagged edge (they are freshly minted on the fillet interior), so the
attribute copy hands them nothing to inherit. The corner-segment contiguity
correction of §6.7.1.1 still governs every edge of a rebuilt face's **corner run**
(§6.7.1.1(a′)), exactly as at `segments = 1`; it does not touch the longitudinal
class (whose two endpoints trace to the *same* edge `E`, §6.7.1.1(a)).

At a **miter-free** junction the corner run inside each rebuilt face is a *single*
boundvert, so the corner-segment class is empty and mechanism (1) really does stop
at the two outer longitudinal edges. A **miter** splits a sector's boundvert and
gives the rebuilt faces of that sector a corner run with real edges in it — the
miter's fill chain (§6.7.5.4 cases (3)–(4)). At a **terminal** the absorbing face's
corner run is the far-end cross-section chain (§6.7.5.4, terminal bullet). Those are
the only two places a non-empty corner run arises at `segments ≥ 2`, but the pass an
implementor writes should not know that: it should walk every rebuilt face, take its
corner run, and AND its two `v`-incident originals.

## 6.7.5.3 Mechanism (2) at `segments ≥ 2`: bridge a gap as a profile-segment run

The parameter-gated junction bridging of §6.7.4 carries over with the gap
criterion unchanged (in the **general** form §6.7.4 step 2 states it: delimit on any
flagged disk edge, count only beveled ones) and only the bridged geometry
generalised:

1. **The gap criterion is unchanged — but only against §6.7.4 step 2's general
   form.** Walk `v`'s disk; a *gap* is a maximal run of consecutive **unseamed**
   beveled edges flanked on both sides by a seamed **disk** edge. Its length `m` is
   counted in **beveled edges** only. A junction with all beveled edges seamed, none
   seamed, or only one seamed has no gap and bridges nothing — identical to
   `segments = 1`.

   **Counting and delimiting are two different tests, and unbeveled legs are only
   exempt from the first.** The walk visits **every** edge around `v`'s disk, beveled
   or not, and asks two separate questions of each:

   - *Is it flagged?* — the **delimiter** test. It applies to **every** disk edge.
     A flagged edge **ends** the current run and **starts** a span of its own,
     whether or not it is beveled. So a seamed **unbeveled leg** is a genuine
     delimiter: it terminates the gap that reaches it and becomes the anchor of the
     next span, exactly as a seamed beveled edge would.
   - *Is it beveled?* — the **counting** test. Only beveled edges increment the run
     length `m`. An **unflagged** unbeveled leg is therefore simply *skipped*: it
     neither ends the run nor lengthens it.

   **Beware the shorthand.** It is tempting — and this guide's own §6.7.4 worked
   examples invite it, because every fixture there leaves the legs unseamed — to
   read the criterion as "a gap is flanked by seamed **beveled** edges". On a
   junction with legs that reading is *wrong*, and the two readings disagree
   precisely at a **flagged leg**: the narrow reading walks straight past it (it is
   not beveled, so it neither delimits nor counts), merging two gaps that the
   general rule keeps separate. The general form above is the one to implement; the
   narrow one is only its restriction to leg-free junctions.

   The common misreading, then, is that legs are invisible to mechanism (2)
   altogether. They are invisible only while **unflagged**. Flagging a leg
   restructures the junction's gaps — it can split one gap into two, or shorten one
   — quite apart from whatever it does to mechanism (1)'s per-face AND.

   **A flagged leg is a full participant in the walk, and the oracle now says so.**
   Earlier drafts of this section left the flagged-leg branch un-certified: the two
   separate tests gave a *well-defined* answer, but no fixture pinned it. It is
   pinned now (§6.7.5.4 case (4b)), and the answer is the one the two tests predict,
   with **no** extra clause:

   - the leg **delimits** — it ends the run that reaches it, exactly as a flagged
     beveled edge would;
   - the leg **anchors** a span of its own, recorded at its **ring vertex** (defined
     once in §6.7.5.4 case (4b): the outermost-ring vertex the leg re-points onto). The span
     is then laid down from that vertex like any other, and it desynchronises under
     case (5)'s criterion like any other.

   The consequence worth internalising: at a junction whose *beveled* edges carry
   only **one** flag, the walk's termination clause would normally abort and bridge
   nothing (case (2)). Flag a **leg** as well and it no longer aborts — the leg is
   the second flagged disk edge, and a bridge appears where the leg-blind reading
   predicts none. That is the sharpest observable difference between the two
   readings, and it is what §6.7.5.4 case (4b)'s arms pin.
2. **Each bridged span is now the outermost-ring profile chain, all `segments`
   edges.** Where §6.7.4 flagged the *single* direct patch edge spanning each gap
   beveled edge, the multi-segment rule flags **every one of the `segments`
   cross-section edges** of that beveled edge's outermost-ring profile chain
   (§6.7.5.1) — the whole run `(P_0,P_1) … (P_(segments−1),P_segments)` rides the
   flag together, not just one edge of it. The bridge for a length-`m` gap is then
   the contiguous chain of `m · segments` outermost-ring edges running across the
   `m` gap beveled edges, the short arc directly across the gap (never the long way
   round the ring, §6.7.4).
3. **Only the outermost ring is touched.** The bridging walks the patch boundary
   (ring index `0`) and no deeper; the interior vmesh rings that fill the corner
   (§8.5) are never flagged. So even a large-`segments` junction fill with many
   interior edges receives the seam only along its boundary profile chains.

A seamed beveled edge's **own** cross-section chain is *not* flagged by mechanism
(2) (only *gap* — i.e. unseamed — beveled edges' chains are), exactly as at
`segments = 1` the seamed edges' own patch sides stayed unflagged (§6.7.4). The
seam stays continuous around the ring because each seamed edge's two outer
longitudinal edges (mechanism (1), §6.7.5.2) meet the neighbouring bridged chains
at the shared boundverts.

**Worked shape — the decorated cube corner at `segments = 2`.** Bevel the three
edges of cube vertex `v0` (`g_0 = e04`, `g_1 = e03`, `g_2 = e01` in disk order),
`segments = 2`, `vmesh_method = ADJ`, `offset = 0.25`, with `e01` and `e04` seamed
and `e03` the unseamed gap edge between them. Under `mark_seam`:

- Mechanism (1) flags the two outer longitudinal edges of each seamed strip
  (`e01` and `e04`) — four longitudinal edges total, unconditional.
- Mechanism (2) bridges the length-1 `e03` gap: the outermost-ring profile chain
  spanning `e03` is a run of **two** cross-section edges (`segments = 2`), and
  **both** are seamed — a two-edge bridge, versus the single-edge bridge of
  §6.7.4's `segments = 1` worked example.
- No interior fillet edge (longitudinal interior or interior vmesh ring) is
  seamed. `mark_seam` OFF flags neither the two-edge bridge nor anything else, so
  ON differs from OFF by exactly the two-edge gap chain — the non-vacuity contrast
  the §9 / §6.7.5 A/B scaffold pins.

`mark_sharp` runs the identical rule on the smooth bit.

## 6.7.5.4 The terminal far end and miter crossings

Two multi-segment sub-cases sit at the boundary of the mechanism (2) extension.
The **terminal far end** is fully distilled (below) and *is* implementable; the
**miter crossing** is distilled to implementable depth for the single-face reflex
**outer** miter (cases (1)–(3)), the **multi-face** reflex outer miter (case (4)) —
the case where the reflex sector absorbs several unbeveled legs and the outer miter
splits the sector's boundvert across the wide arc — the **flagged absorbed leg**
(case (4b), which lifts case (4) off its "legs are unflagged" assumption) — and the
**inner** miter (case (6)). The headline result, and the one an implementor most often gets wrong: **a
miter's fill chain is a corner run, so it inherits the seam / sharp bit under the
unconditional §6.7.1.1 AND — not under `mark_seam` / `mark_sharp`.** At a
single-face reflex sector that AND passes whenever both flanking beveled edges are
flagged (case (3)); at a multi-face one the (unflagged) absorbed legs break it
(case (4)). Case (5) states separately what the miter does to mechanism (2)'s ring
walk — and gives that walk's **termination clause**, without which a junction with
a single flagged edge over-flags its whole ring.

**Case (6) is not a footnote to the outer cases.** It states that none of the rule
depends on the miter being the *outer* one — but it is also the section's **only
oracle-pinned inner-miter treatment**, and the junction it works reaches the
desynchronised ring walk of case (5) *for free*: its split sectors sit on the bunch
side, exactly where the bridge spans run, so no special flag placement is needed to
drive the desync there.

Case (5)'s criterion is pinned by **two** contrast pairs, one per miter kind, and it
takes both to show that the criterion is the **span's ring path** and not the miter's
kind or presence:

- the **narrow** pair, on case (6)'s **inner**-miter junction: a single-step span
  whose anchor sits right beside the split sector (parameter wholly inert) against
  one whose anchor is followed by the *unsplit* sector (parameter bridges normally);
- the **long-span** pair, on case (4)'s **outer**-miter octagonal driver: an `m = 2`
  span that crosses a split sector its anchor never touches (`ARC`, half the bridge
  erased) against the same input with the sector unsplit (`SHARP`, full bridge).

Read (5) and (6) together.

- **Terminal far ends.** At a terminal — an endpoint where only **one** beveled
  edge arrives (§8.3.0.1) — mechanism (2) is inert, exactly as for the isolated
  single edge at `segments = 1` (§6.7.3): its "two or more beveled edges meet"
  precondition fails. At a valence-3 terminal there is no junction fill face at
  all — the terminal resolves to exactly two boundverts and the through-strip is
  simply capped by its own profile chain (the single fan/poly fill face appears
  only at valence ≥ 4, §8.3.0.1) — so there is no patch for the extension to walk.
  So at a valence-3 terminal only **mechanism (1)** applies — the
  through-strip's two outer longitudinal edges (§6.7.5.2) carry `E`'s flag, and
  the mirrored far-end cross-section chain (§8.3.0.1) is **not** bridged by
  mechanism (2), which never runs here.

  Mechanism (1)'s *corner-run* half, however, is **not** vacuous at a terminal, and
  the earlier flat claim that "no far-end cross-section edge is ever added to the
  seam" over-stated it. The far-end chain is the rebuilt boundary of the face that
  **absorbs** the terminal — the surviving face lying between the terminal's two
  unbeveled legs — so by §6.7.1.1(a′) it **is** that face's corner run, and it
  carries the flag exactly when **both** of that face's `v`-incident original edges
  carry it. At a valence-3 terminal those two edges are the terminal's **two
  unbeveled legs** (the beveled edge `E` is not incident to the absorbing face at
  all), so the correct statement is conditional:

  > **At a valence-3 terminal, the far-end cross-section chain is flagged iff both of
  > that terminal's two unbeveled legs are flagged** — and when it is, **all `segments`
  > edges of it** are, not just one. It stays clean in the fixtures whose legs are
  > unflagged — which is the *usual* case (a seam typically arrives along the beveled
  > edge, not along the legs), but not a rule. `E`'s own flag can never reach the
  > far-end chain, because `E` is not one of the absorbing face's two `v`-incident
  > edges: the AND it is not part of cannot pass on its account.

  **The valence-3 qualifier is load-bearing, not decorative.** The rule above is a
  *derived* statement of §6.7.1.1(a′), and the derivation uses valence 3 twice: it is
  what makes the far-end chain the corner run **of a rebuilt original face** (the
  single absorbing face), and it is what makes "the terminal's unbeveled legs" a
  **pair**, so that "both" names a two-input AND. At a terminal of valence `≥ 4`
  neither step survives: there are `≥ 3` unbeveled legs, so "both legs" is undefined,
  and per §8.3.0.2 the far-end chain bounds the **new fan / poly fill face** rather
  than a rebuilt original — the corner-run AND has no rebuilt face to run on there.
  The `≥ 4` case is therefore **stated but not pinned**; see the list at the end of
  §6.7.5.5. Do not lift the "both legs" phrasing out of its valence-3 context.

  This is the faithful multi-segment lift of §6.7.3 and *is* implementable; what is
  **not** distilled is any hypothetical *bridging* that would carry a seam *across* a
  terminal from one side of the disk to another — that would be mechanism (2), and
  mechanism (2) does not fire at a terminal.

  **The flagged-leg branch is oracle-established at valence 3** (it was un-pinned in
  earlier drafts). Bevel one edge of a cube, whose both endpoints are valence-3
  terminals, and read the flag count back off the result — the whole rule is visible in
  three rows, and it is **unconditional**: identical with `mark_seam` / `mark_sharp` on
  and off, as mechanism (1) must be.

  | terminal's legs flagged | flagged edges attributable to that terminal |
  |---|---|
  | neither | 0 |
  | one | 1 — the surviving leg only; the far-end chain stays **clean** |
  | both | `2 + segments` — the two surviving legs **plus every edge of the far-end chain** |

  The jump from one leg to two is **non-linear** (`1 + 1 = 2 + segments`, not `2`),
  which is the signature of an AND rather than an OR, and it is what the contrast arm
  exists to pin: an implementation that flagged the chain whenever *any* incident
  original was flagged, and one that never flagged it at all, each satisfy one row and
  fail the other. At `segments = 1` the "chain" is the single cross edge joining the
  strip's two terminal boundverts (`2 + 1 = 3` — the reduced instance already pinned
  cross-backend); at `segments ≥ 2` it is the full `segments`-edge profile chain, and
  **every** edge of it rides the flag together, exactly as a corner run does anywhere
  else (§6.7.1.1(a′)). Each terminal is judged independently: flag both legs at *both*
  ends of the beveled edge and the counts simply add.

  **Oracle-pinned** by
  `bevel_edge_mark_seam_terminal_far_end_chain_flagged_when_both_legs_seamed_multisegment_cube`
  (`segments = 2` and `3`, with the on/off unconditionality read-back), its
  `mark_sharp` companion
  `bevel_edge_mark_sharp_terminal_far_end_chain_flagged_when_both_legs_sharp_multisegment_cube`,
  and the mandatory contrast
  `bevel_edge_mark_seam_terminal_far_end_chain_clean_when_one_leg_seamed_multisegment_cube`.
  These three are **runnable self-test scaffolds** (both sides run the BMesh FFI inside
  a `STUB` block), so they pin the **oracle**; the `segments = 1` reduced instance is a
  real cross-backend arm and passes un-ignored
  (`bevel_edge_terminal_absorbed_corner_flags_cross_edge_when_both_legs_seamed_cube`).
- **Miter crossings.** How the seam / sharp flags behave when a beveled run meets
  a **reshaped miter corner** (the `SHARP` / `PATCH` / `ARC` outer/inner miters of
  §8.9) is the subtlest case, and it splits into **two independent questions**,
  which earlier drafts of this section conflated. Keep them apart:

  - **(i) Does the miter's own fill chain inherit the flag?** This is a
    **mechanism (1)** question, and the answer is **yes, under the §6.7.1.1(a′)
    corner-run AND** — the miter splits a sector's boundvert, so that sector's
    rebuilt face acquires a corner *run* whose edges are the fill chain, and a
    corner run is flagged exactly when both of the face's `v`-incident original
    edges are flagged. Being mechanism (1), it fires **whether `mark_seam` /
    `mark_sharp` are on or off**. This is the point the guide previously got
    wrong (it claimed the fill "descends from no flagged edge" and stays inert);
    the fill chain descends from the reflex face's own `v`-incident original
    edges, which at a *single-face* reflex sector are precisely the two flanking
    **beveled** edges.
  - **(ii) Does the miter desynchronise mechanism (2)'s ring walk?** This is a
    **mechanism (2)** question and is entirely separate. The bridging (§6.7.5.3)
    walks the junction's **outermost boundvert ring**, and for each flagged edge
    steps forward a number of ring boundverts equal to the following gap's length
    *counted in beveled edges*. That is a beveled-edge count applied as a
    boundvert count; the two agree only while the ring carries **exactly one
    boundvert per sector**. Absorbed unbeveled legs preserve that identity: they
    add **no ring vertex of their own** — at a miter-free sector they re-point onto
    that sector's single existing boundvert (§7.6.1); at a *mitered* sector they
    re-point onto whichever ring vertex the miter mode assigns them (the hub `B_2`
    under `PATCH`, an arc sample under `ARC` — §8.9.2), which the miter had already
    created. Either way the leg contributes nothing to the ring's vertex count. A
    **miter breaks the identity**: it inserts one extra boundvert (`ARC`) or two
    (`PATCH`) into its sector (§8.9.2 / §8.9.6). Whether that desynchronises a given
    bridge depends on **whether the split sector's boundverts fall inside the
    boundvert span that bridge steps across** — see case (5).

  Cases (1)–(4) below work question (i) out; case (5) states the answer to (ii);
  case (6) says which of the two miters (outer / inner) any of it depends on
  (answer: neither — it depends only on the boundvert **split**).

  1. **Mechanism (1)'s *longitudinal* half is never affected by any miter.** The
     unconditional per-edge attribute copy onto each seamed / sharp strip's **two
     outer longitudinal edges** (§6.7.5.2) is a property of the rebuilt adjacent
     faces, not of the junction ring, so it fires identically with or without a
     miter. A seam therefore always runs up each flanking seamed strip's two outer
     longitudinal edges and arrives at the junction's boundverts, miter or no miter.
     (Mechanism (1)'s *corner-run* half — §6.7.1.1(a′) — **is** affected: a miter
     is precisely what gives a sector's face a non-empty corner run. That is cases
     (2)–(4).)

  2. **A single seamed edge into a miter junction leaves the *parameter* inert —
     and the fill inert too, but for the corner-run reason.** With only one seamed
     beveled edge there is no gap (no unseamed beveled edge flanked on both sides
     by seamed ones), so mechanism (2) never runs — exactly as for the isolated
     single edge (§6.7.3). The flag appears solely through mechanism (1). The
     miter's fill chain **is** a corner run (§6.7.1.1(a′)) and so *is* a candidate
     for inheritance — but the reflex face's two `v`-incident original edges are
     the two flanking beveled edges, and only **one** of them is seamed, so the
     corner-run AND fails and the fill chain stays **unflagged**. The seam runs up
     the seamed strip's two outer longitudinal edges to the miter boundvert and
     stops there. This holds for every `miter_outer` / `miter_inner` setting — with
     one flagged flank there is nothing for the AND to pass. Pinned by
     `bevel_edge_mark_seam_single_edge_into_reflex_miter_is_inert_single_face_junction`.

  **The picture cases (3) and (4) turn on.** The whole difference between them is
  *how the reflex sector's rebuilt faces divide up the ring*, because the corner-run
  AND is evaluated **once per rebuilt face**. Both pictures below are the **same
  producible configuration** — `miter_outer = ARC`, `segments = 2` — drawn with the
  mitered sector's outermost ring flattened out, from the
  reflex sector's leading beveled flank `g_L` round to its trailing flank `g_R`.
  Under `ARC` the sector's ring is the arc's three samples `s_0 = B_1`, `s_1`,
  `s_2 = B_3` (§8.9.2.2's names), so the **fill chain is the two edges**
  `(B_1, s_1)` and `(s_1, B_3)` — the `ARC` row of case (3)'s table below. `✔` marks
  a flagged original edge, `✘` an unflagged one; `═` a flagged new edge, `─` an
  unflagged one, and each `║` **column** stands for a flanking strip's **two** flagged
  outer longitudinal edges (one per side of the strip, §6.7.5.2 — drawn as a single
  visual line, hence the `║×2` annotation), which mechanism (1)'s longitudinal half
  flags unconditionally in *both* pictures.

  > **Why `segments = 2` and not `1` — and what does *not* follow from that.**
  > The pictures are drawn at two segments because that is the smallest setting at
  > which the fill chain has an **interior sample** (`s_1`), i.e. two edges rather
  > than one, which is what makes the run/partition distinction between (3) and (4)
  > visible at all. It is **not** the smallest setting at which there is a chain to
  > flag. At `segments = 1` the chain is the single chord `B_1`–`B_3` — **a run of
  > one edge, not of zero** (§8.9.3.2(c) pins it as one plain ring edge) — and cases
  > (3) and (4) apply **unchanged**, with every "run" below read as a one-edge run.
  > Measured: the single-face reflex junction with both reflex flanks (`{0,1}`,
  > `{0,3}`) seamed, `miter_outer = ARC`, `offset = 0.2`, `segments = 1` — the
  > emitted seam set contains the `B_1`–`B_3` chord
  > `(−0.51500, 0.27005, 0.72995)–(0.51500, 0.27005, 0.72995)`, flagged by case
  > (3)'s corner-run AND. As case (3) notes, that flag is **mechanism (1)**, so it
  > is present with `mark_seam` **off** as well as on (verified: the two seam sets
  > are identical at one segment on this fixture). An implementation that skips the
  > corner-run AND at `segments == 1`, on the theory that a one-edge chain is not a
  > chain, drops a real seam edge.

```
  (3) SINGLE-FACE reflex sector — no absorbed legs; ONE rebuilt face f
      spans the whole arc.   [miter_outer = ARC, segments = 2]

        g_L(✔) ║×2               ║×2 g_R(✔)
               ║                   ║
              B_1 ═════ s_1 ═════ B_3
               └──────── f ────────┘

      f's two v-incident originals = { g_L , g_R }   → AND(✔,✔) = TRUE
      f's corner run = (B_1,s_1), (s_1,B_3)          → BOTH flagged (═)

  (4) MULTI-FACE reflex sector — MINIMAL SCHEMATIC of the same partition:
      the SAME arc, but the sector absorbs two unbeveled legs L_1, L_2.
      (The oracle-pinned octagonal driver absorbs FOUR legs and rebuilds the
      sector as FIVE faces, §8.9.2.2; the extra faces are further pinched
      flank/leg triangles with EMPTY corner runs, so the conclusion below is
      unchanged — two legs is simply the smallest partition that shows it.)
      Under ARC the two outermost legs take profile-sample indices 0 and
      `segments` (§8.9.2), i.e. they re-point onto the arc's ENDS B_1 and
      B_3.  They insert no ring vertex and subdivide no chain.

        g_L(✔) ║×2               ║×2 g_R(✔)
               ║                   ║
              B_1 ───── s_1 ───── B_3
              ╱                     ╲
        L_1(✘)         f_mid         L_2(✘)
        (f_lead is pinched to B_1; f_trail is pinched to B_3)

      f_lead   originals = { g_L , L_1 } → AND(✔,✘) = FALSE
               corner run = { B_1 } alone — ZERO edges: nothing to flag
      f_mid    originals = { L_1 , L_2 } → AND(✘,✘) = FALSE
               corner run = (B_1,s_1), (s_1,B_3) — the WHOLE fill chain
      f_trail  originals = { L_2 , g_R } → AND(✘,✔) = FALSE
               corner run = { B_3 } alone — ZERO edges: nothing to flag

      ⇒ the one face that OWNS the fill chain is flanked by two unflagged
        legs; the two faces that touch a flagged beveled edge own NO fill
        edge at all.  The whole fill stays unflagged (all ─).
```

  The arc, its three ring verts, its two fill edges and the two flagged flanks are
  *identical* in both pictures — and so are the four `║` longitudinal edges. The
  **only** thing that changed is the **face partition** of the reflex sector: where
  (3) has one face owning the whole run, (4) has three in the schematic (five on the
  four-legged octagonal driver the arms actually run, §8.9.2.2 — the surplus faces are
  empty-corner-run triangles, so the accounting below is the same), and the absorbed
  legs decide which of them owns what. Read off the real `ARC` rebuild (§8.9.2.2): a face's
  boundary threads the inclusive run of arc samples between its two bounding legs'
  assigned indices. With two legs the assignment is `L_1 → 0`, `L_2 → segments`, so
  `f_mid` (bounded by `L_1` and `L_2`) threads the **whole** run `s_0 … s_2` while
  each flank face (bounded by a beveled flank and one leg, whose indices coincide at
  a single end sample) threads a **single** sample and therefore has an **empty**
  corner run. The legs do **not** cut the chain into sub-chains — they cut the
  *sector* into faces, and the chain lands, entire, in the one face whose two
  originals are both unflagged.

  **The conclusion is mode-independent — check it against the other constructions.**

  - **`ARC`, odd leg count.** The single middle leg takes the bulge index
    `segments / 2` (§8.9.2), so **at `segments ≥ 2`** it falls on an interior sample
    and the run *is* cut in two — e.g. at `segments = 2` the two straddling faces
    own `(B_1, s_1)` and `(s_1, B_3)` respectively. (At `segments = 1` it does
    **not**: §8.9.2's index is a **floor**, so the middle index is `0` and the leg
    lands on the `B_1` end — there is no interior sample to cut at. The conclusion
    below is unaffected, and in fact arrives sooner: the one-edge chain lands
    entire in a single face bounded by two unflagged legs, exactly as in the
    even-leg-count case above.) But each straddling face still has an
    **unflagged leg on at least one side**: `L_mid` bounds both of them, and their
    other bounding original is either a further leg (three or more legs:
    `{L_k, L_mid}` / `{L_mid, L_(k+1)}`) or a flagged beveled flank (exactly one leg,
    which is also odd: `{g_L, L_mid}` / `{L_mid, g_R}`). Either way `L_mid` is
    unflagged, so both ANDs are still FALSE. Fill inert.
  - **`PATCH`.** There is no run to tile at all: every absorbed leg attaches to the
    single hub `B_2` and each interior reflex face is the bare triangle
    `[B_2, R_k, R_(k+1)]` (§8.9.2.1) — a corner run of **one vertex, zero edges**.
    The only non-empty corner runs in the sector are the two flank faces' **patch
    legs** (`B_1 → SH_lead → B_2` and `B_3 → SH_trail → B_2`), and their bounding
    originals are `{g_L, L_first}` and `{L_last, g_R}` — one flagged, one not. Both
    ANDs FALSE. Fill inert.
  - **`SHARP`.** No split, no fill chain, nothing to flag either way.

  In all three the reason is the same and it is *not* "the fill descends from
  nothing": it is that the multi-face partition puts an **unflagged leg on at least
  one side of every face that owns a fill edge**, while every face flanked by a
  flagged beveled edge owns no fill edge. That is the whole of case (4).

  3. **Two seamed flanks at a single-face reflex miter: the fill chain *is*
     flagged.** For a **single-face reflex outer miter** — a reflex sector that is
     one wide face with no absorbed unbeveled legs (§8.9.2) — that one wide face's
     two `v`-incident original edges *are* the two beveled edges flanking the reflex
     sector. When **both** of them are flagged, the corner-run AND of §6.7.1.1(b)
     passes and **every edge of the miter fill chain is flagged**. Concretely, for
     a sector split into `p` miter boundverts (`p = 2` for `ARC`, `p = 3` for
     `PATCH`, `p = 1` for `SHARP`), the chain has `(p − 1) · segments` edges and
     **all** of them carry the flag:

     | `miter_outer` | boundverts in the reflex sector | fill-chain edges at `segments = 1` | at `segments = 2` | flagged when both flanks flagged |
     |---|---|---|---|---|
     | `SHARP` | 1 (no split) | 0 — there *is* no fill chain | 0 | — (nothing to flag) |
     | `ARC`   | 2            | 1 (the bare chord)           | 2 | all of them |
     | `PATCH` | 3            | 2                            | 4 | all of them |

     The `segments = 1` column is the one that gets dropped: it is a **non-empty**
     run, and the AND passes on it exactly as at higher segment counts.

     Because this is mechanism (1), it fires **with `mark_seam` / `mark_sharp` off
     as well as on** — the parameter does not gate it. So a seam runs up one
     flanking strip's longitudinal edges, **continues across the arc / patch fill**,
     and runs back down the other flanking strip: the seam *does* cross the reflex
     miter corner. This is orthogonal to whatever mechanism (2) is doing on the
     narrow (bunch) side of the ring: a gap there is bridged by its own
     `segments`-run exactly as at a miter-free junction (§6.7.5.3) — but *only*
     because in this configuration the split sector's boundverts happen to lie
     outside every bridge's span. That is a property of the configuration, not a
     theorem; case (5) says when it fails.

     **Worked shape.** Apex `v0` of a solid whose disk at `v0` is two narrow
     triangles plus one wide quad; bevel all three apex edges, `segments = 2`,
     `miter_outer = ARC`, with the two edges flanking the wide quad seamed and the
     middle (narrow-side) edge unseamed. The result carries **8** seam edges:
     `2 × 2 = 4` outer longitudinal edges (mechanism (1), §6.7.5.2), `1 × segments
     = 2` gap-bridge edges across the unseamed middle edge (mechanism (2),
     §6.7.5.3), and `(2 − 1) × segments = 2` arc-fill edges across the reflex sector
     (mechanism (1) via the corner-run AND). Turning `mark_seam` **off** removes only
     the 2 gap-bridge edges — the 4 longitudinal and the 2 arc-fill edges remain,
     which is the sharpest available demonstration that the fill chain is *not*
     parameter-gated.

     **Pin status.** The A/B arm for this case,
     `bevel_edge_mark_seam_gap_bridge_with_reflex_miter_single_face_junction`, is a
     **real cross-backend test that passes un-ignored**. It was held `#[ignore]`d for
     one cycle while the implementation lacked the per-rebuilt-face corner-run AND
     (and so left the fill chain clean, at 6 seam edges instead of 8); both the guide
     gap and the implementation gap are now closed, and the arm runs as a routine
     parity pin. This case is therefore the **strongest** pin in §6.7.5.4: both
     backends are held to the rule, not just the oracle. The inner-miter arms of case
     (6) are weaker — they are self-test scaffolds, oracle-only (see case (5)'s "Read
     the pin honestly").

  4. **The multi-face reflex miter: the fill chain stays inert — because the
     absorbed legs break the AND, not because the fill "descends from nothing".**
     A **multi-face reflex miter** is the richer reflex configuration where the
     `> 180°` sector is not one wide face but a **fan of faces separated by absorbed
     unbeveled legs**; the outer miter reshapes that wide arc and splits the sector's
     boundvert exactly as in case (3) (§8.9.2 / §8.9.6). The observed outcome — **no
     fill edge is ever flagged, even with both flanking beveled edges flagged** —
     looks like the opposite of case (3), and the reason is the **face split**, not
     the miter:

     - The corner-run AND of §6.7.1.1(b) is evaluated **once per rebuilt face**, over
       *that face's* two `v`-incident original edges. In the single-face reflex
       sector there is one face and its two `v`-incident edges are the two flanking
       **beveled** edges — flag both and the AND passes (case (3)).
     - In the multi-face reflex sector the sector is rebuilt as **several** faces —
       two **flank** faces (each bounded by one beveled flank and the nearest absorbed
       leg) and one or more **interior** faces (bounded by two absorbed legs). The
       fill chain does not vanish; it is **distributed over those faces** by the miter
       mode's own face-boundary rule (§8.9.2.1 for `PATCH`, §8.9.2.2 / §8.9.2.3 for
       `ARC`), and every rebuilt face's corner run is whatever part of the ring it
       owns — **possibly none**. That last possibility is the crux, and it is why the
       "each fan face gets a sub-chain" picture is wrong: under `PATCH` every interior
       face is the bare triangle `[B_2, R_k, R_(k+1)]` fanning to the hub and so has a
       corner run of **one vertex, zero edges**; under `ARC` the faces tile *runs* of
       arc samples whose lengths follow the leg-index assignment, and most runs are a
       **single** sample (again zero edges).
     - Wherever a fill edge *does* land, the face that owns it is flanked by an
       absorbed **unbeveled leg** on at least one side — an interior face by legs on
       both sides, a flank face by its beveled flank on one side and a leg on the
       other. Unbeveled legs are, in every fixture pinned here, **unflagged**, so
       every such AND fails. And the faces that *do* touch a flagged beveled edge —
       the two flank faces — own either an empty corner run (`ARC`, where the flank
       face's run collapses to the single end sample `B_1` / `B_3`) or a patch leg
       whose *other* bounding original is an unflagged leg (`PATCH`). Either way:
       **no flagged fill edge anywhere.**
     - So case (4) is not a different rule; it is the **same** rule (the corner-run
       AND) evaluated on the sector's **real face partition**, which happens to put an
       unflagged leg on at least one side of every face that owns a fill edge. See the
       flattened-arc figure above and the mode-by-mode check that follows it.

     **Scope: this case assumes the absorbed legs are unflagged.** Every fixture
     pinned *in this case* leaves them so, and the result above ("the whole fill stays
     inert") is stated **for that configuration**. A *flagged* absorbed leg changes
     **both** mechanisms at once — it feeds mechanism (1)'s AND *and* it delimits and
     anchors in mechanism (2)'s walk. Earlier drafts declined to predict the combined
     outcome. **They no longer need to: it is worked out and oracle-established in
     case (4b) below, and it required no new rule — only the two existing rules,
     applied to legs as first-class disk edges.**

     **What the legs do *not* do to mechanism (2).** An absorbed leg — flagged or not
     — **inserts no ring vertex**: it re-points onto a ring vertex the sector already
     has (its single boundvert at a miter-free sector, §7.6.1; the hub `B_2` or an arc
     sample at a mitered one, §8.9.2). So the legs are *not* what puts mechanism (2)'s
     ring walk out of registration — **the miter's boundvert split is**, and it does so
     at a mitered sector whether or not any leg was absorbed. Case (5)'s criterion
     therefore applies to case (4)'s junction exactly as it applies to case (3)'s, and
     must be evaluated there too; do **not** read this paragraph as licence to skip it.
     What is true is the narrower statement: an *unflagged* absorbed leg is skipped by
     the gap count (§6.7.5.3 step 1) and adds no step to any span, so a gap whose span
     steps over one bridges its own `segments`-run and nothing more. An implementor who
     has cases (1)–(3) needs to add nothing for case (4) beyond keeping the gap count
     indexed on **beveled edges** and evaluating the corner-run AND **per rebuilt
     face**, over the miter mode's real face partition.

     **Oracle-pinned.** Verified by reading the seam / sharp flag state back off the
     result edges (the read-back path is §9's)
     after beveling bunched apex edges of a valence-8 reflex junction (the
     octagonal-bipyramid multi-face reflex driver, §8.9.2) with `miter_outer` set
     to each of `SHARP` (no boundvert split), `ARC` (one extra boundvert), and
     `PATCH` (two): mechanism (1) flags exactly the two outer longitudinal edges of
     every flanking flagged strip; each interior gap of length `m` (beveled edges)
     adds exactly `m · segments` outermost-ring seam / sharp edges when the parameter
     is on (and zero when off); **no arc / patch fill edge is flagged** (the fan's
     unflagged absorbed legs break every corner-run AND); and a gap whose span steps
     over an absorbed unbeveled leg bridges its own `segments`-run and nothing more.
     The `PATCH` and `SHARP` arms additionally read the seam-edge count back directly
     and assert the on−off delta is exactly `m · segments` (`= 4` for the contiguous
     length-2 gap at `segments = 2`). The scaffolds
     `bevel_edge_mark_seam_multi_face_reflex_miter_gap_bridge_octagonal` (`ARC`,
     contiguous length-2 gap),
     `bevel_edge_mark_sharp_multi_face_reflex_miter_gap_bridge_octagonal` (`ARC`,
     its sharp companion),
     `bevel_edge_mark_seam_multi_face_reflex_miter_absorbed_leg_gap_octagonal`
     (`ARC`, absorbed-leg-in-gap length-1 case),
     `bevel_edge_mark_seam_multi_face_reflex_miter_gap_bridge_octagonal_patch`
     (`PATCH`, the maximal-boundvert case, with the `= 4` seam-delta read-back), and
     `bevel_edge_mark_seam_multi_face_reflex_miter_gap_bridge_octagonal_sharp`
     (`SHARP`, the zero-boundvert baseline, with the same read-back) pin this.

     ---

     **Case (4b) — a *flagged* absorbed leg. The established rule.** This is the
     configuration case (4) used to decline to predict. It is now driven against the
     oracle on case (4)'s own octagonal apex, and the outcome is **exactly** what the
     two mechanisms give when a leg is treated as a **first-class disk edge**. No new
     clause is needed; what *is* needed is one definition, which both mechanisms then
     share:

     > **A leg's ring vertex — the canonical definition.** An unbeveled leg has no
     > boundvert of its own. It **re-points** onto exactly one vertex of the outermost
     > ring — its sector's single boundvert at a miter-free sector (§7.6.1), the hub
     > `B_2` under `PATCH`, its assigned arc sample under `ARC` (§8.9.2). Call that its
     > **ring vertex**. It is the leg's stand-in in **both** mechanisms: it terminates
     > the leg's side of a rebuilt face's **corner run** (mechanism (1),
     > §6.7.1.1(a′)), and it is the leg's **span-start** (mechanism (2), case (5)'s
     > walk, which cites this definition rather than restating it). One definition, two
     > uses — and the oracle honours both.

     Everything below is read off the octagonal multi-face reflex apex: four adjacent
     beveled edges `g_1 … g_4` in disk order, the `> 180°` reflex sector between `g_4`
     and `g_1` absorbing four unbeveled legs `L_5 … L_8` (in disk order after `g_4`),
     `segments = 2`. **Boundvert naming follows §8.9.2.1 / §8.9.2.2 throughout**: the
     sector's two flanking boundverts are `B_1` (on the leading flank `g_4`) and `B_3`
     (on the trailing flank `g_1`); `B_2` exists **only** under `PATCH`, where it is the
     promoted **hub** — under `ARC` there is no `B_2`, the arc simply runs from `B_1` to
     `B_3` through its interior samples. The sector's ring, per outer-miter mode, and
     where the legs land (`·` marks an interior fill sample):

     ```
     SHARP   g_4 ── B ── g_1
             fill chain: none (no split; B_1, B_2, B_3 all collapse to B)
             legs: L_5, L_6, L_7, L_8  → B

     ARC     g_4 ── B_1 ──·── B_3 ── g_1
             fill chain: B_1 ──·── B_3      (segments = 2 edges, 1 interior sample)
             legs: L_5, L_6 → B_1           L_7, L_8 → B_3

     PATCH   g_4 ── B_1 ──·── B_2 ──·── B_3 ── g_1
             patch leg A: B_1 ──·── B_2     (segments edges)
             patch leg B: B_2 ──·── B_3     (segments edges)
             legs: L_5, L_6, L_7, L_8  → B_2  (the hub)
     ```

     **(1) Mechanism (1): the fill lights up in *patches*, and the patch is a face's
     corner run.** The AND is unchanged — for every rebuilt face, AND its two
     `v`-incident originals over the ring run between their **ring vertices** — but a
     flagged leg can now make it pass. Which fill edges that reaches is decided
     entirely by the miter mode's face partition, i.e. by *which face owns which run*:

     | mode | face | its two originals | its corner run | flagging both ⇒ |
     |---|---|---|---|---|
     | `ARC` | the fan face between `L_6` and `L_7` | two legs | `B_1 → B_3` — the **whole** fill chain | the entire fill chain, `segments` edges |
     | `ARC` | fan faces `(L_5,L_6)`, `(L_7,L_8)` | two legs | **empty** (both legs share a ring vertex) | nothing |
     | `ARC` | the two flank faces `(g_4,L_5)`, `(L_8,g_1)` | one beveled, one leg | **empty** (flank and leg share `B_1` / `B_3` respectively) | nothing |
     | `PATCH` | every interior fan face | two legs | **empty** (all legs share the hub `B_2`) | nothing |
     | `PATCH` | leading flank face `(g_4,L_5)` | one beveled, one leg | patch leg A, `B_1 → B_2` | that patch leg, `segments` edges |
     | `PATCH` | trailing flank face `(L_8,g_1)` | one leg, one beveled | patch leg B, `B_2 → B_3` | that patch leg, `segments` edges |
     | `SHARP` | any | — | **empty** (no split, no fill) | nothing |

     So the two modes light up under **opposite** flag patterns, which is the cleanest
     possible statement that the rule is the partition and not the fill: under `ARC` it
     takes the **two legs that bound the fill run** (`L_6` and `L_7` — the pair whose
     ring vertices are the sector's two boundverts) and the flanks are irrelevant;
     under `PATCH` it takes a **beveled flank plus its nearest leg** and the interior
     legs are irrelevant. A non-adjacent leg pair (`L_5`, `L_7`) flags nothing under
     either — no single face is bounded by both. Read against case (4): the fill was
     inert there not because the fill is unflaggable but because *every* face owning a
     fill edge had an unflagged leg on one side. Flag the right legs and the same AND
     fires. As always this is mechanism (1), so it fires with `mark_seam` /
     `mark_sharp` **off** as well as on.

     **(2) Mechanism (2): a flagged leg delimits *and* anchors.** Both halves of case
     (5)'s walk apply to it verbatim. The delimiting half is observable in its purest
     form at a junction with only **one** flagged beveled edge — where the leg-blind
     reading predicts the walk **aborts** (case (2)'s termination clause) and bridges
     nothing:

     - flag `g_1` and the leg `L_6`. The run from `g_1` counts `g_2, g_3, g_4`
       (`m = 3`) and is terminated by `L_6`; the bridge lays `m · segments = 6`
       outermost-ring edges across those three chains. `L_6`'s own span then counts
       `m = 0` (the next flagged edge is the anchor `g_1`) and records nothing. With
       `L_6` **unflagged**, the identical input bridges **nothing at all** — one
       flagged beveled edge, walk aborts. `6` versus `0`: the leg is doing all the
       work, and the leg-blind reading cannot produce it. All three outer-miter modes
       agree here (the span runs entirely on the *bunch* side and never enters the
       sector).

     The anchoring half needs the flags placed so that the **leg** is the only edge
     with a non-empty run after it, and it brings case (5)'s desync with it:

     - flag `g_4` and the leg `L_6`. The run from `g_4` hits `L_6` at once
       (`m = 0`, nothing recorded); the **leg** anchors the junction's only span,
       `m = 3` (`g_1, g_2, g_3`), laid from `L_6`'s ring vertex.
       - `SHARP` — `L_6`'s ring vertex is the sector's single boundvert `B`, the ring
         is in registration, and all three chains are flagged: `+6`.
       - `ARC` — `L_6`'s ring vertex is `B_1`, the boundvert on the sector's **leading**
         side, so the span's **first** step is spent crossing the fill chain
         `B_1 → B_3`. That chain is the fan face `(L_6,L_7)`'s corner run, and *that*
         face's AND is FALSE here (`L_7` is unflagged), so mechanism (1)'s later assign
         **clears** it. Two chains survive, `g_3`'s is never reached: `+4`, not `+6`.
       - `PATCH` — same shape: `L_6`'s ring vertex is the hub `B_2`, so the first step is
         burnt on **patch leg B**, `B_2 → B_3` — the corner run of the *trailing* flank
         face `(L_8, g_1)`, whose AND is FALSE (`L_8` is unflagged), so it too is cleared:
         `+4`.

       The desync criterion of case (5) is therefore **agnostic to what anchored the
       span**. A leg-anchored span crossing a split sector comes up short exactly as a
       beveled-anchored one does, and the shortfall is again an *absence*, never a
       misplaced flag.

     Summary of the read-backs (seam-edge counts on the whole result mesh; `OFF` is
     mechanism (1) alone, and every leg that survives keeps its own flag, so it
     contributes 1 each). **Every row here is *asserted* by an arm** — a count read back
     off the oracle inside the scaffold named in the last column, not a number this
     guide derived and left unchecked:

     | flags | `miter_outer` | OFF | ON | ON − OFF | asserted by |
     |---|---|---|---|---|---|
     | `g_1` only (leg-unflagged contrast) | any | 2 | 2 | 0 — walk aborts | `…unflagged_absorbed_leg_leaves_lone_flagged_edge_inert…` |
     | `g_1`, `L_6` | `SHARP` / `ARC` / `PATCH` | 3 | 9 | **6** = `m · segments`, `m = 3` | `…flagged_absorbed_leg_anchors_bridge_span…` |
     | `g_4` only (leg-unflagged contrast) | any | 2 | 2 | 0 — walk aborts | `…unflagged_absorbed_leg_leaves_lone_flagged_edge_inert…` |
     | `g_4`, `L_6` | `SHARP` | 3 | 9 | **6** — leg-anchored, in registration | `…flagged_leg_anchored_span_desyncs_at_split_sector…` |
     | `g_4`, `L_6` | `ARC` / `PATCH` | 3 | 7 | **4** — leg-anchored, **desynced** | `…flagged_leg_anchored_span_desyncs_at_split_sector…` |
     | `g_1`, `g_4`, `L_6`, `L_7` | `ARC` | 8 | 12 | 4 — and the OFF baseline of 8 *contains the 2 fill-chain edges* (mechanism (1)) | `…flagged_leg_pair_flags_arc_fill_run…` |
     | `g_1`, `g_4`, `L_6`, `L_7` | `PATCH` | 6 | 10 | 4 — no fill edge: both legs share the hub `B_2`, so their fan face's run is empty | `…flagged_leg_pair_flags_arc_fill_run…` (the `PATCH` mirror-negative) |
     | `g_1`, `g_4`, `L_5` | `PATCH` | 7 | 11 | 4 — the OFF baseline of 7 *contains the 2 patch-leg edges* | `…flagged_leg_and_flank_flags_patch_leg…` |
     | `g_1`, `g_4`, `L_5` | `ARC` | 5 | 9 | 4 — no fill edge: the flank face's run is empty (flank and leg share `B_1`) | `…flagged_leg_and_flank_flags_patch_leg…` (the `ARC` negative) |

     **Implementor consequence — and it is a small one.** Do **not** special-case
     flagged legs. Give every leg its ring vertex, feed legs to the corner-run AND like
     any other `v`-incident original, and let the gap walk delimit on **every** flagged
     disk edge while counting only beveled ones. Both mechanisms then produce the
     oracle's answer with no branch on "is this edge beveled". The failure modes to
     watch for are the two readings this case forecloses: a walk that skips unbeveled
     edges entirely (it will bridge nothing in the `g_1 + L_6` row, where the oracle
     bridges six edges), and an AND that keys on boundverts rather than **ring
     vertices** (it will find no run to flag for a face bounded by two legs, and miss
     the entire `ARC` fill chain in the `L_6, L_7` row).

     **Oracle-pinned** by `bevel_edge_mark_seam_flagged_absorbed_leg_anchors_bridge_span_octagonal`
     (the `g_1 + L_6` delimit/bridge row, all three miter modes), its `mark_sharp`
     companion `bevel_edge_mark_sharp_flagged_absorbed_leg_anchors_bridge_span_octagonal`,
     `bevel_edge_mark_seam_unflagged_absorbed_leg_leaves_lone_flagged_edge_inert_octagonal`
     (the shared leg-unflagged contrast for both `g_1`-only and `g_4`-only — without it
     the bridge rows above are attributable to the fixture rather than to the leg),
     `bevel_edge_mark_seam_flagged_leg_anchored_span_desyncs_at_split_sector_octagonal`
     (the `g_4 + L_6` leg-anchored span, `SHARP` `+6` against `ARC` / `PATCH` `+4`),
     `bevel_edge_mark_seam_flagged_leg_pair_flags_arc_fill_run_octagonal` (mechanism
     (1) under `ARC`: the `L_6, L_7` fan face's run, with the single-leg and
     non-adjacent-pair negatives), and
     `bevel_edge_mark_seam_flagged_leg_and_flank_flags_patch_leg_octagonal` (mechanism
     (1) under `PATCH`: the flank face's patch leg, with the `ARC` negative on the same
     input). All six are **runnable self-test scaffolds** — both sides run the BMesh
     FFI inside a `STUB` block — so they pin the **oracle**, not cross-backend
     agreement; the oracle-side read-backs inside them are real pins today and survive
     the stub swap unchanged.

  5. **Does the miter desynchronise mechanism (2)? Sometimes — and the criterion is
     the *span's ring path*, not the miter's presence.** The criterion is pinned in
     **two** instantiations, one on each kind of miter: a **narrow** (single-step)
     span at an **inner** miter (case (6)'s arms), and a **long** (`m = 2`) span at
     an **outer** miter (the long-span pair at the end of this case, which drives the
     desync on case (4)'s own octagonal driver simply by moving the flags to the
     interior pair). The outer-miter arms that **predate** that pair — case (3)'s and
     case (4)'s two-flagged-flank arms, case (2)'s single-flagged-edge arm — all
     *dodge* the configuration, for two different reasons, and the bullets below say
     which reason saves which. Mechanism (2)'s walk (§6.7.5.3) is, faithfully
     stated, *count in beveled edges, step in boundverts*. The full walk, with the
     termination condition that the "idealised" reading of §6.7.5.3 leaves implicit:

     > **The operational walk.** Find any flagged edge around `v`'s disk; call it the
     > **start anchor** `a` and begin there. From the current flagged edge `e`, scan
     > forward in disk order, counting `m` = the number of **beveled** edges among the
     > unflagged edges you pass, and stop as soon as you reach a **flagged** edge `e'`
     > — *any* flagged edge, beveled or not (§6.7.5.3 step 1's delimiter test). Two
     > outcomes:
     >
     > - **You reached a flagged edge `e' ≠ e`.** Record `m` against `e`'s **span-start
     >   ring vertex** (defined below), then set `e := e'` and repeat — **stopping when
     >   `e'` is the start anchor `a`**, at which point every span has been recorded
     >   exactly once and the walk is complete. (Without that outer-loop stop the walk
     >   circles the disk forever: the disk is a *cycle*.)
     > - **You came all the way back round to `e` itself without meeting a different
     >   flagged edge.** Record **nothing** and stop. `e` is the disk's *only* flagged
     >   edge; there is nothing to bridge.
     >
     > **A flagged edge's span-start ring vertex.** For a flagged **beveled** edge this
     > is its **forward-side** boundvert — the boundvert in the sector the walk is about
     > to enter (§7.6.1: `g_k`'s forward-side boundvert is `B_k`). A flagged **unbeveled
     > leg** has no boundvert of its own, so "forward-side boundvert" is undefined for it; use
     > instead its **ring vertex** — case (4b)'s canonical definition, not restated
     > here. That vertex is on the outermost ring and is where the leg's span begins.
     > The walk is thereby total — every flagged disk edge has a span-start — and a
     > flagged leg's span is laid down like any other, from that vertex, at the `m` it
     > recorded. **Oracle-established** (case (4b)); it is no longer a convention this
     > guide adopts for want of a pin.
     >
     > Then, separately, for each span-start ring vertex carrying a recorded `m > 0`:
     > starting at that vertex, flag the next `m` **outermost-ring chains** in ring
     > order.

     **The termination clause is load-bearing.** Without it, a junction with exactly
     **one** flagged beveled edge and `s` beveled edges in total would record
     `m = s − 1` (every other beveled edge is unflagged) and flag nearly the whole
     ring. That is exactly case (2), and §6.7.4 already says it: *"a junction with
     only one seamed edge … is not a gap and bridges nothing."* The walk aborts
     without recording, and case (2)'s inertness — pinned, cross-backend, by
     `bevel_edge_mark_seam_single_edge_into_reflex_miter_is_inert_single_face_junction`
     — is exactly that abort. An implementation that omits the clause over-flags
     catastrophically on the single-flagged-edge junction.

     Given the walk, the desynchronisation question is: *does the recorded `m` (a
     count of **beveled edges**) equal the number of ring chains the span **should**
     cover?* The two agree exactly while the ring carries **one boundvert per
     sector**. A miter's split sector carries two (`ARC`) or three (`PATCH`), so:

     - **Any bridge span whose ring path enters a split sector desynchronises.** The
       span starts at its anchor's forward-side boundvert (§7.6.1) and steps `m` chains forward; if
       the split sector's extra boundverts fall anywhere inside those `m` chains, the
       span burns steps on the **miter fill chain** and comes up short at the far end,
       leaving the last gap edge's own chain unflagged. Operationally, that happens
       whenever the beveled edge immediately **preceding** the split sector in disk
       order (the sector's **leading flank**) is either the span's anchor *or* one of
       the gap's unflagged beveled edges.

     - **The write order settles what a desync actually *looks like*: missing bridge
       edges, never misplaced ones.** The two mechanisms do not run concurrently, and
       the order matters. **Mechanism (2)'s ring walk runs first**; **mechanism (1)'s
       per-rebuilt-face attribute copy runs after it**, and that copy **assigns** — it
       never ORs into whatever is already there. Per §6.7.1 / §6.7.1.1(a′) the pass
       makes two different assignments on a rebuilt original face `f`, and keeping them
       apart is the whole point:

       - every rebuilt **boundary** edge of `f` that descends from an original edge
         (the untouched far-side originals, and each beveled edge's **outer
         longitudinal** edge, which is `f`'s new boundary against that edge's strip)
         takes that original's own flag through the plain §6.5.1 per-edge copy;
       - `f`'s **corner run** — the ring edges lying between the ring verts of `f`'s two
         `v`-incident originals — takes the §6.7.1.1(a′) **AND** of those two originals.

       Only the corner run is the AND's business. So a rebuilt face whose AND is
       **FALSE clears** the flag across its corner run — and *only* there; its
       longitudinal boundary edges keep the flag their originals gave them, which is
       exactly why mechanism (1)'s longitudinal count survives a FALSE AND untouched —
       erasing anything the earlier ring walk had written onto that run.

       The steps a desynced span burns are, by construction, spent on the **miter fill
       chain** — and the fill chain *is* the split sector's rebuilt face's corner run
       (cases (2)–(4), (6)). So those steps are written and then immediately unwritten,
       unless the AND independently passes on that face — in which case the fill chain
       would have been flagged anyway, by mechanism (1), with the parameter off.
       Either way, **mechanism (2) never leaves a mark on a miter fill chain**. The
       span's short far end, by contrast, is a genuine absence: the gap edge's own
       outermost-ring chain is a **junction-patch** edge, owned by the fill patch and
       not by any rebuilt original face, so nothing runs later to write it. Net
       observable effect of a desync, therefore:

       > A desynchronised span shows up as **fewer** flagged edges than the idealised
       > "flag each gap edge's own chain" reading predicts — never as flagged edges in
       > the *wrong* place. Turning the parameter on can, in the fully-desynchronised
       > case, change **nothing at all**: the walk's marks land entirely on corner runs
       > that the subsequent per-face pass clears.

       That last sentence is directly observable. Take the inner-miter junction of
       case (6): an apex whose disk has **three** beveled edges bounding three sectors —
       two narrow (non-reflex) ones and one reflex — with `segments = 2`,
       `miter_inner = ARC`, and **`miter_outer = SHARP`**. The outer setting is
       load-bearing: it leaves the *reflex* sector **unsplit**, so the only split
       sectors in the mesh are the two narrow ones, and every count below is read
       against that. Flag the two beveled edges flanking **one** narrow sector. The
       third beveled edge is the only unflagged one, so there is a **single gap of
       length `m = 1`**, and the span's anchor is the flagged edge whose *following*
       sector is the **split narrow one**. The span's one step therefore lands on that
       sector's 2-edge arc fill chain instead of on the gap edge's own chain. That
       sector's rebuilt face has one flagged and one unflagged `v`-incident original —
       AND **FALSE** — so the per-face pass then clears both of those fill edges again.
       The result carries **6** flagged edges with the parameter **on**: the 4 outer
       longitudinal edges (mechanism (1), §6.7.5.2, `2` per flagged strip) plus the 2
       fill edges of the *other* narrow sector, whose two flanks are both flagged and
       whose AND therefore passes (mechanism (1)'s corner-run AND). Not 8 — the 2 the
       desynced span touched are gone. And **6 with the parameter off as well**: the two
       results are canonically identical, which is the sharpest possible statement that
       the desynced span contributed nothing. (Flip `miter_inner` to `SHARP` on the same
       input — no split, no fill chain — and the same span bridges normally: `4 → 6`, an
       on−off delta of `m · segments = 1 · 2`.)

       **The oracle arms.** This desync is pinned by
       `bevel_edge_mark_seam_inner_miter_arc_flags_fill_chain_single_face_sector` and
       its `mark_sharp` companion
       `bevel_edge_mark_sharp_inner_miter_arc_flags_fill_chain_single_face_sector`,
       which assert exactly the reading above: `ARC` / parameter-off and `ARC` /
       parameter-**on** are **canonically identical** at 6 flagged edges, while `SHARP`
       on the same flagged input goes `4 → 6` when the parameter is turned on.

       **And the contrast arm is what forces that reading.** On its own, "parameter ON
       ≡ OFF" admits a lazier explanation — *the inner miter simply makes `mark_seam` /
       `mark_sharp` inert at this junction*. It does not. Move the two flags one edge
       round the disk, onto the flanks of the **other** narrow sector, and everything
       else stays fixed: same fixture, same `miter_inner = ARC`, same two split narrow
       sectors, same two flagged edges, same single gap of length `m = 1`. The only
       thing that changes is *which* sector follows the span's anchor — and it is now
       the **reflex** one, left unsplit by `miter_outer = SHARP`. The span's one ring
       step lands squarely on the gap edge's own strip chain, exactly as at a
       miter-free junction, and the parameter bridges normally: `6 → 8`, an on−off
       delta of `m · segments = 1 · 2`, with ON canonically **differing** from OFF.
       That is `bevel_edge_mark_seam_inner_miter_arc_bridges_gap_anchored_outside_split_sector`.

       Read as a pair, the two arms say what no single arm can: the desync is **not** a
       property of the miter's existence but of **where the anchor sits** — a span
       desynchronises **iff its ring path enters a split sector**. An implementation
       that "handles miters" by suppressing bridging whenever a miter is present passes
       the first arm and fails the second.

       **Implementor consequence.** Do not try to "fix up" a desync by suppressing the
       ring walk's steps over a split sector, and do not OR mechanism (2)'s marks into
       the final flag state. Run the two mechanisms **in this order**, with mechanism
       (1) **assigning** (not accumulating) each rebuilt face's corner-run flag, and
       the erasure falls out for free. An implementation that runs mechanism (1) first,
       or that ORs, will leave stray flags on miter fill chains that the oracle clears —
       a divergence that only appears in the desynchronised configuration and is
       therefore easy to ship unnoticed.

     - **The earlier "only the immediately-preceding anchor can do it" claim was too
       narrow.** Counter-configuration inside this guide's own model: four beveled
       edges `g_1 … g_4` in disk order, the reflex sector between `g_4` and `g_1`, and
       the two **interior** edges `g_2`, `g_3` flagged. Then `{g_4, g_1}` is a
       legitimate length-2 gap; the span's anchor is `g_3` — **not** the sector's
       leading flank `g_4` — and its two-chain ring path runs `g_4`'s chain, then the
       miter fill chain, missing `g_1`'s chain entirely. The anchor need not touch the
       split sector; only the **span** need cross it.

       **This four-edge counter-configuration is now pinned by its own arms**
       (landed 2026-07-11 — see the three arms named at the end of this case). It is
       deliberately kept distinct from the worked example above: the arms of case (6)
       drive the desync on a **three**-beveled-edge apex, where the split sector
       *immediately follows the anchor* and the span is a single step — the narrow
       form. They confirm the **criterion** ("does the span's ring path enter a split
       sector?") but not the *general* form of it, in which a **longer** span crosses
       a split sector the anchor never touches. That general form is what the arms
       below add.

       **The general form is reachable on a driver this guide already uses**, and the
       oracle behaves exactly as the model above predicts. The recipe (executed
       verbatim by the arms; every number below reproduced first run):

       > Take case (4)'s multi-face reflex apex — the octagonal-bipyramid apex its own
       > arms already drive — with the **four adjacent** apex edges `g_1 … g_4`
       > beveled, `segments = 2`, leaving the `> 180°`
       > reflex sector between `g_4` and `g_1` (the sector that absorbs the four
       > unbeveled legs). Case (4)'s arms flag the two **outer** flanks `g_1`, `g_4`;
       > flag the two **interior** edges `g_2`, `g_3` instead and nothing else changes.
       > Now the gap is `{g_4, g_1}` — length `m = 2`, straddling the reflex sector —
       > and the span's anchor is `g_3`, *not* the sector's leading flank. Run it twice:
       > once with `miter_outer = ARC` (sector split) and once with `miter_outer =
       > SHARP` (sector unsplit). That is the contrast pair.

       Against the oracle, with `mark_seam` off both settings give **4** seam edges (the
       two flagged strips' `2 × segments` outer longitudinals, mechanism (1), §6.7.5.2).
       Turning `mark_seam` **on**:

       | `miter_outer` | reflex sector | seam edges ON | ON − OFF | idealised `m · segments` |
       |---|---|---|---|---|
       | `SHARP` | unsplit — no fill chain | 8 | **4** | 4 — full bridge, walk in registration |
       | `ARC`   | split — 2-edge fill chain | 6 | **2** | 4 — **half the bridge is missing** |

       The `ARC` row is the long-span desync, in the exact shape derived above: of the
       span's two chain-steps, one lands on the gap's own strip chain and the other is
       burned on the reflex sector's **fill chain**, which is that sector's rebuilt
       face's corner run — and whose per-face AND is **FALSE** here (the flanks `g_1`,
       `g_4` are unflagged, and the sector is multi-face besides, case (4)), so
       mechanism (1)'s later assign **clears** those two edges again. Net: `8 − 2 = 6`.
       Fewer flagged edges than the idealised reading predicts, never flagged edges in
       the wrong place — the observable stated in the block quote above, now with a
       **long** span and an anchor that never touches the split sector.

       **The multi-face-ness of the sector does not defeat this** — it is what
       *guarantees* the erasure branch. Case (4)'s point stands unchanged: an unflagged
       absorbed leg re-points onto its sector's existing boundvert and inserts **no**
       ring vertex, so the legs themselves keep the walk in registration; the one thing
       that knocks it out of registration is the **outer miter's boundvert split**,
       which `ARC` performs and `SHARP` does not. The two rows above differ in nothing
       else. And the same absorbed legs force the fill chain's AND to FALSE, so the
       desynced marks are certain to be cleared rather than coincidentally re-flagged.

       So: implement the walk **operationally** — count in beveled edges, step in ring
       boundverts — so both the narrow and the general form fall out together. An
       implementation that flags "one chain per gap edge" reproduces the `SHARP` row
       and misses the `ARC` row by two edges.

       **The long-span arms (landed 2026-07-11).** The pair above is pinned by
       `bevel_edge_mark_seam_multi_face_reflex_miter_arc_desyncs_long_span_octagonal`
       (asserts the OFF baseline of 4 and the desynced `4 → 6`, i.e. ON − OFF = 2
       against the idealised `m · segments = 4`) and its contrast
       `bevel_edge_mark_seam_multi_face_reflex_miter_sharp_bridges_long_span_octagonal`
       (same input, sector unsplit, the full `4 → 8`; it also asserts the two runs'
       OFF baselines *agree*, so the ON delta is attributable to the boundvert split
       and to nothing else). `bevel_edge_mark_sharp_multi_face_reflex_miter_arc_desyncs_long_span_octagonal`
       is the `mark_sharp` companion and reads back the same counts on the sharp bit —
       the desync is a property of the ring walk, not of the flag it carries. With
       these, §6.7.5.4's criterion is pinned in **both** its forms: the narrow one
       (case (6)'s arms, anchor adjacent to the split sector, single-step span) and
       the general one (here, `m = 2` span crossing a split sector the anchor never
       touches).
     - **Every outer-miter arm *predating the long-span pair* dodges the configuration
       — by where it puts the flags, not by what the fixture can express.** (The
       long-span arms just named are the proof of the second half: the same case-(4)
       driver reaches the desync the moment the flags move to the interior pair, with no
       change to the fixture at all.) The dodges are not all the same clause, and it is
       worth being precise about which one saves which:

       - The **two-flagged-flank** fixtures (case (3) and case (4)'s octagonal arms)
         dodge it *structurally*: the reflex sector's two flanking beveled edges are
         **both** flagged, so the gap following the leading flank has length `0`
         (`m = 0`, no run to step) and no span's ring path ever enters the split
         sector. That is why the fill chain's flagged state in case (3) is *entirely*
         a mechanism (1) effect, and why turning `mark_seam` off leaves it flagged.
       - The **single-flagged-edge** fixture (case (2)) has only **one** flagged flank
         and so does *not* dodge it structurally — it dodges it because the walk's
         **termination clause** fires first: the lone flagged edge finds no second
         flagged edge, records nothing, and no span is ever laid down to cross
         anything. Different clause, same outcome.

       The **inner**-miter junction of case (6) dodges nothing: its split sectors sit on
       the bunch side, right where the spans run, which is exactly why it is the driver
       that reaches the desync. Whether a given *configuration* of it desynchronises then
       turns on the anchor — which is what the arm pair above isolates.
     - **The desynchronised configuration is reachable — and its criterion is now
       oracle-pinned**, on the inner miter (case (6)), by the arm pair named above:
       `bevel_edge_mark_seam_inner_miter_arc_flags_fill_chain_single_face_sector` (+ its
       `mark_sharp` companion) for the desynced side, and
       `bevel_edge_mark_seam_inner_miter_arc_bridges_gap_anchored_outside_split_sector`
       for the un-desynced contrast.

       *Read the pin honestly:* all three arms are **runnable self-test scaffolds** —
       both sides run the BMesh FFI, inside a `STUB` block — so what they pin is the
       **oracle's** behaviour, not cross-backend agreement. `loopmesh` does not yet build
       this inner miter at all; when it does, the stub blocks are swapped and these
       become real A/B arms with no other change. This is a **weaker** standing than case
       (3)'s arm, which is a real cross-backend A/B test and passes un-ignored: there,
       both backends are held to the rule; here, only the oracle is.

       An implementor who reproduces the walk **operationally** (delimit on every
       flagged disk edge, terminate on return to the anchor, count in beveled edges,
       step in ring boundverts) and then runs mechanism (1)'s per-face assign **after**
       it gets the configuration right for free; one who reproduces the *idealised*
       "flag each gap edge's own chain" reading will diverge there. **Implement the
       operational form** — with the termination clause, and in the §6.7.1 order.

  6. **The inner miter follows the same rule; only the fixtures are outer.** Cases
     (2)–(5) are *worked* on the **outer** (reflex-sector) miter because that is where
     most of the pinned fixtures sit. The outer-ness is **incidental**. A non-sharp **inner**
     miter splits its non-reflex sector's boundvert too (an arc start plus a far-flank
     partner, §8.9.3), so by §6.7.1.1(a′):

     - that sector's rebuilt face acquires a **corner run** — the inner miter's own
       fill chain — and that chain carries the flag **iff both of the face's
       `v`-incident original edges carry it**, unconditionally, exactly as in case
       (3) / case (4). If the inner-mitered sector is one face flanked by two beveled
       edges, "both flanks flagged" passes the AND; if absorbed legs partition it,
       the same partition argument as case (4) applies;
     - and the inner miter's extra boundvert **desynchronises mechanism (2)'s ring
       walk** under exactly the criterion of case (5) — a split sector is a split
       sector, and the walk cannot tell which miter split it. An inner-mitered sector
       is *non*-reflex, so it sits on the same side of the disk as the bunch and a
       bridge span is rather **more** likely to cross it than to cross the reflex one.

     Both statements follow from the mechanisms, and **both are now oracle-pinned on
     the inner miter directly**. The driver is a **three-beveled-edge apex** — a disk of
     three sectors, two narrow (non-reflex) and one reflex, all three apex edges beveled
     — run with `miter_inner = ARC`, **`miter_outer = SHARP`**, `segments = 2`. The outer
     setting is load-bearing rather than incidental: it holds the reflex sector
     **unsplit**, so the only boundvert splits anywhere in the mesh are the *inner*
     miter's, on the two narrow sectors. Every count below is read against that, and two
     of the three beveled edges are flagged — the two flanks of **one** narrow sector —
     leaving exactly one unflagged beveled edge, i.e. a single gap of length `m = 1`.

     - the **fill-chain** statement by
       `bevel_edge_mark_seam_inner_miter_arc_flags_fill_chain_single_face_sector` and
       its sharp companion
       `bevel_edge_mark_sharp_inner_miter_arc_flags_fill_chain_single_face_sector`.
       **With the parameter off in both runs**, `miter_inner = SHARP` carries **4**
       flagged edges (mechanism (1)'s longitudinals only — 2 per flagged strip) against
       `ARC`'s **6**; the extra 2 are the flagged narrow sector's `(p − 1) · segments`
       fill chain. The parameter is off, so it cannot be what put them there. Note that
       the *other* narrow sector's fill chain, split by the very same miter but flanked
       by one flagged and one unflagged edge, stays **clean in the same mesh** — the AND
       biting twice, with opposite answers, on two sectors the same miter split. The
       `mark_seam` arm additionally reads back that flagging only **one** flank drops the
       count to **2**, the AND having failed on every rebuilt face;
     - the **desynchronisation** statement by the *same* two arms — which is the worked
       example of case (5): the span, anchored at the flagged edge whose **following**
       sector is a split narrow one, is spent on that sector's fill chain, so the result
       is canonically **identical** with the parameter on and off (6 either way), while
       the same span on the same input bridges normally (`4 → 6`) once `miter_inner` is
       `SHARP`. Its **contrast** — the arm that rules out the lazier "the inner miter
       just makes the parameter inert" reading — is
       `bevel_edge_mark_seam_inner_miter_arc_bridges_gap_anchored_outside_split_sector`,
       which moves the two flags onto the *other* narrow sector's flanks so that the
       anchor's following sector is the **unsplit** reflex one. Nothing else changes, and
       the bridge fires: `6 → 8` (`= m · segments = 1 · 2`), ON canonically differing
       from OFF. The criterion is therefore about the **anchor's following sector**, not
       about the miter's existence (§6.7.5.4 case (5)).

     *Pin status.* All three arms are **runnable self-test scaffolds** — both sides run
     the BMesh FFI inside a `STUB` block — so they pin the **oracle**, not cross-backend
     agreement. `loopmesh` does not build this inner miter yet; when it does, swapping
     the stub blocks turns them into real A/B arms with no other change.

     The inner miter's behaviour is stated in full here so an implementor does not read
     cases (2)–(5) as an outer-only special rule and gate the corner-run AND on
     `miter_outer`.

     **Do not gate the corner-run AND on the miter kind — and do not gate it on the
     boundvert split either.** The split is what *makes a junction sector's corner run
     non-empty*; it is a **reason**, not a gate. The gate is §6.7.1.1(a′)'s and it is
     unconditional: **for every rebuilt original face, AND its two `v`-incident
     originals over its corner run, whatever that run's length** (length `0` ⇒ nothing
     to do). Gating on "was this sector's boundvert split" gets cases (2)–(6) right by
     luck and then silently drops the **terminal**, whose absorbing face has a
     perfectly ordinary non-empty corner run — the far-end cross-section chain — with
     no miter and no split anywhere near it (§6.7.5.4, terminal bullet). A single
     unconditional per-face pass covers the terminal, both miters, the fan, and the
     miter-free junction (where it does no work) with no case analysis at all.

## 6.7.5.5 Scope

Combining §6.7.1–§6.7.5, the seam / sharp propagation this guide pins is:

- **Vertex bevel** and **isolated single-edge / terminal bevel** — the parameters
  are inert (§6.7.2 / §6.7.3 / §6.7.5.4); the flags appear only through the
  unconditional §6.5-style attribute inheritance (§6.7.1 item 1 / §6.7.5.2),
  including the corner-run AND, which at a **valence-3** terminal makes the far-end
  cross-section chain flagged **iff both of that terminal's two unbeveled legs are
  flagged** — oracle-established at every `segments`, and when it fires **all
  `segments` edges** of the chain carry the flag (§6.7.5.4, terminal bullet). Most
  fixtures leave the legs unflagged, which is why the chain is usually clean; that is a
  property of the input, not of the operator. **The `iff` is scoped to valence 3**: at
  a terminal of valence `≥ 4` there are `≥ 3` legs (so "both" names nothing) and the
  far-end chain bounds the *new* fan / poly fill face rather than a rebuilt original
  (§8.3.0.2), so the AND has no rebuilt face to run on — that case is on the
  stated-but-unpinned list below.
- **Multi-edge junction, single segment** — the parameters bridge the flag across
  each unseamed-gap beveled edge's single direct patch edge (§6.7.4).
- **Multi-edge junction, `segments ≥ 2`** — the same bridging, with each bridged
  span the outermost-ring profile chain of `segments` edges and only the outermost
  ring touched (§6.7.5.3).
- **Miter junction (single-face reflex miter)** — the miter splits the reflex
  sector's boundvert, so the reflex face acquires a **corner run** and the miter's
  fill chain is subject to the §6.7.1.1 AND. With **one** flanking beveled edge
  flagged the AND fails and the fill stays inert (case (2)); with **both** flagged
  it passes and **every** fill-chain edge is flagged — `0` edges for `SHARP`,
  `segments` for `ARC`, `2 · segments` for `PATCH` — **independently of `mark_seam`
  / `mark_sharp`** (case (3)). Mechanism (2) meanwhile bridges the narrow-side gaps
  exactly as at a miter-free junction — **in this flag placement**; that is a property
  of the configuration (the split sector's boundverts fall outside every bridge's span),
  not a theorem, and case (5)'s criterion applies here too.
- **Miter junction (multi-face reflex miter)** — the *same* corner-run AND, evaluated
  per rebuilt face over the **miter mode's real face partition** (§8.9.2.1 `PATCH`
  hub-fan, §8.9.2.2 / §8.9.2.3 `ARC` run-tiling). With the absorbed legs **unflagged**
  (the pinned configuration) every face that owns a fill edge has an unflagged leg on
  at least one side, and every face that touches a flagged beveled flank owns either
  no fill edge (`ARC`) or a patch leg whose other original is a leg (`PATCH`) — so the
  AND fails everywhere and the fill stays inert (§6.7.5.4 case (4)). Absorbed legs
  insert **no ring vertex**, so they add nothing to mechanism (2)'s ring walk — but
  the sector is still *mitered*, so case (5)'s desynchronisation criterion applies
  here exactly as at a single-face miter.
- **Flagged unbeveled legs** (§6.7.5.4 case (4b), oracle-established) — a leg is a
  **first-class disk edge** in both mechanisms, standing in via its **ring vertex**
  (the outermost-ring vertex it re-points onto). Mechanism (1): a rebuilt face bounded
  by two flagged originals — legs included — has its corner run flagged, so the miter
  fill lights up **in patches** decided by the mode's face partition (under `ARC`, the
  two legs bounding the fill run; under `PATCH`, a beveled flank plus its nearest leg,
  whose run is that flank face's patch leg; under `SHARP`, never). Mechanism (2): a
  flagged leg **delimits** a gap *and* **anchors** a span from its ring vertex — so a
  junction with a single flagged *beveled* edge, which would otherwise abort on the
  termination clause, bridges after all; and a leg-anchored span desynchronises across
  a split sector under case (5)'s criterion exactly as a beveled-anchored one does.
- **Miter ring-walk desynchronisation** — mechanism (2) counts in beveled edges and
  steps in ring boundverts; a split (mitered) sector **inside a bridge's span**
  shifts the run. Not reached by the outer-miter arms *predating the long-span pair*,
  *as they flag their fixtures* (either both reflex flanks are flagged ⇒ the gap after
  the leading flank is empty, or only one disk edge is flagged ⇒ the walk's termination
  clause aborts before laying any span) — a property of the flag placement, not of the
  fixtures, which *can* express it (case (5)'s recipe). The criterion is pinned as
  **two contrast pairs**, one per miter kind. **Narrow form**, at an **inner** miter
  (§6.7.5.4 case (5) / case (6)): one arm whose span's anchor is followed by a *split*
  sector, where the parameter is fully inert (ON ≡ OFF), against one whose anchor is
  followed by the *unsplit* reflex sector, where it bridges normally (`6 → 8`).
  **General form**, at an **outer** miter — a **longer** (`m = 2`) span crossing a
  split sector its anchor never touches, on case (4)'s own octagonal driver with the
  flags moved to the interior pair — pinned as of 2026-07-11 by its own `ARC` /
  `SHARP` arm pair (`4 → 6` against `4 → 8`; see the end of case (5)). Together the
  two pairs establish that the criterion is the **span's ring path**, not the miter's
  kind or presence. Implement the walk
  **operationally**, including its
  **termination clause** (a lone flagged edge records nothing and bridges nothing) and
  its **outer-loop stop** (halt on returning to the start anchor) — and run the two
  mechanisms in the order §6.7.1 gives, mechanism (2) **first** and mechanism (1)
  **assigning** each rebuilt face's corner run afterwards. That ordering is what makes
  a desync observable as **missing** bridge edges rather than misplaced ones: the
  desynced span's marks land on a miter fill chain, which is a corner run, and the
  later per-face pass clears it whenever its AND is FALSE (§6.7.5.4 case (5)).

**Stated but not pinned.** One configuration in this section is asserted by the text
above without an arm behind it, and it is named here so no reader mistakes it for a
measured rule:

- **A flagged unbeveled leg at a terminal of valence `≥ 4`.** The terminal rule
  (§6.7.5.4, terminal bullet) is pinned only at **valence 3**, where the far-end
  cross-section chain is the corner run of the single **rebuilt original** face that
  absorbs the terminal, and where the terminal has exactly **two** unbeveled legs so
  that "flagged iff *both* legs are" names a two-input AND. Neither premise holds at
  valence `≥ 4`: there are `≥ 3` legs, and per §8.3.0.2 the far-end chain bounds the
  **new fan / poly fill face**, not a rebuilt original — so §6.7.1.1(a′)'s per-rebuilt-
  face AND has nothing to run on there, and the guide does **not** predict which (if
  any) far-end edges a flagged leg reaches. All three landed terminal arms run on the
  cube's valence-3 terminal. Pinning this needs one arm on a high-valence terminal
  (bevel a *single* edge at the octagonal bipyramid's valence-8 apex and flag legs
  around it) plus whatever rule the read-back reveals; it is the natural next
  flagged-leg cycle.

The **two** entries this list previously carried — both turning on a flagged unbeveled
leg, an input class no arm on this operator then exercised — were put to the oracle on
2026-07-11 and are now armed (§6.7.5.4 **case (4b)** for the junction, the **terminal
bullet** for the valence-3 terminal; nine runnable self-test scaffolds between them),
and the rules they state are the *measured* ones, not the guide's extrapolation. What
they said, and what became of them, is worth keeping in view:

- a **flagged unbeveled leg at a junction** — the guide once declined to predict this,
  because the leg perturbs **both** mechanisms at once. The measured rule needed no new
  clause, only the **ring vertex** definition that lets a leg act as a first-class disk
  edge in each (case (4b));
- the **flagged-leg branch of the terminal's far-end rule** — predicted flatly (an
  **iff**), but only ever exercised on its FALSE branch. Its TRUE branch is now read
  back at every `segments`, **at valence 3**, and the multi-segment lift is exact: the
  *whole* `segments`-edge chain rides the flag (terminal bullet). What that cycle did
  *not* settle is the high-valence terminal, which is why the list above is not empty.

Note what did **not** belong on that list, and still does not: an outcome the guide
**derives** from sub-rules that *are* pinned, on an input class the arms *do* exercise,
is not "unpinned" merely because no single arm runs that exact configuration. Case (4)'s
**odd**-legged `ARC` reflex sector is the example to keep in mind — its legs are
unflagged like every other pinned fixture's, its geometry is oracle-pinned (§8.9.2.2's
five-leg trace), and its seam outcome (every face owning a fill edge has an unflagged
leg on at least one side ⇒ every AND FALSE ⇒ fill inert) follows from the same per-face
corner-run AND that case (4)'s even-legged arms pin. It is therefore *derived*, not
un-armed in this list's sense — even though every landed seam arm leaves the reflex
sector absorbing an even number of legs. (The long-span desync, which this list once
carried as an entry, was pinned on 2026-07-11 — see the end of case (5).)

A note on what "pinned" means for the configurations this section once listed as
un-pinned — the **inner** miter's fill chain, the **desynchronised** bridge span (in
both its narrow and its long-span form), and now the **flagged leg** (junction and
terminal). All are settled, by the three inner-miter arms of §6.7.5.4 case (6), the
three long-span arms of case (5), and the nine flagged-leg arms of case (4b) / the
terminal bullet — but the inner-miter and flagged-leg arms are **runnable self-test
scaffolds** (both sides run the BMesh FFI, inside a `STUB` block), so they pin the
**oracle's** behaviour, not cross-backend agreement. That is *weaker* standing than case (3)'s rule, whose arm is a real
cross-backend A/B test and passes **un-ignored** — there, both backends are held to
the rule; in the scaffolded arms, only the oracle is. The scaffolded families are
blocked differently, and the difference matters: the **inner**-miter arms are blocked
on missing loopmesh capability (`loopmesh` declines the inner miter at any junction
carrying a reflex sector), whereas the **flagged-leg** arms are blocked on a *rule*
loopmesh has not implemented rather than a construct it cannot build — its gap walk is
leg-blind and its corner-run AND keys on boundverts rather than on **ring vertices**
(case (4b)), so un-stubbing them is a question of extending two rules, on drivers it
already runs cross-backend. (The **long-span** arms of case (5) were un-stubbed and are
real cross-backend tests now.)

It does **not** cover the `harden_normals` shading-only normal adjustment, which
is a separate per-loop normal effect (§8.10), not an edge-flag propagation. The
bare per-edge-CD copy of §6.5 is the foundation all of this builds on — seam /
sharp ride that same copy, with the parameter adding only the junction-bridging
layer (single- or multi-segment) on top.
