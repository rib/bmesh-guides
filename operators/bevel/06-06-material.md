# 6.6 The `material` parameter — material index on the new bevel faces

§5–§6.5 specify *which* new faces a bevel produces (the cap, the edge-strip, the
junction patch) and how their per-edge customdata is set. This subsection
specifies the **material index** (the per-face material-slot number — BMesh's
`mat_nr`, the `material_index` per-face attribute in the loopmesh data model)
that each freshly-created bevel face carries. It is a leaf parameter on the
already-distilled single-segment surgery: it changes **no topology and no
placement**, only the material-slot value stamped on each new face. The rule
below governs every **newly-minted** bevel face — the vertex-bevel cap (§5), the
edge-bevel strip and endpoint fill (§7), the single-segment junction patch
(§7.6), and every §8 fill face — because material assignment is per-face and is
settled the moment each new face is constructed. **Re-stitched original faces are
exempt** from the parameter entirely. Read that exemption precisely, because §6.3
sharpened it: a re-stitched original *is* a newly-constructed face (the original is
killed and a new face is built from its expanded corner list), but it is
constructed with **itself, pre-bevel, as its template**, and stage 2 is
**suppressed** for it. So stage 1 copies its own block straight back — a no-op —
and no stamp follows. The result is a face carrying its own per-face block and its
own material slot, whatever `material` was (see the "two things stage 2 does not
reach" bullet at the end of this subsection, and §6.6.2's last row). "Survivor" in
this subsection therefore means **"keeps its own attributes"**, not "keeps its
identity" — and, per §6.3, it does not keep its selection bit either.

**`material` is not a two-regime switch. It is a single-field override applied
*after* an inherit that always happens.** This is the most important sentence in
the subsection, and the one an implementor is most likely to get wrong, because
the parameter's *name* and its `-1` sentinel both suggest an either/or. They are
not an either/or. Every new bevel face is minted through **one shared
face-construction step** (§6.6.1), and that step runs in two stages, in this
order:

1. **Stage 1 — inherit the whole per-face block from the representative.**
   Unconditionally, *whatever `material` is*. Each new face names a
   **representative adjacent original face** — one of the original faces the new
   face is built *next to*, chosen **per new face** from the originals local to
   the corner / edge / boundvert that face spans (§6.6.1) — and copies that
   face's **entire per-face attribute block**: every per-face customdata layer,
   **plus** the material-slot field, which is just one field of that block. There
   is no global inheritance source and no global default. The one exception is a
   face minted with **no representative at all**, which lands on the layer
   defaults (§6.6.1.3) — that is the *absence* of a donor, not a different
   regime of `material`.

2. **Stage 2 — stamp the material-slot field, if and only if `material >= 0`.**
   The single field `mat_nr` on the just-inherited block is overwritten with
   `material`. Nothing else on the block is touched: every other per-face layer
   still carries whatever stage 1 copied in. When `material < 0` (canonically
   `-1`) stage 2 does not run at all and the inherited slot survives.

So the sign of `material` decides exactly one thing: **whether the inherited
material slot survives stage 1 or is overwritten in stage 2.** It does *not*
decide whether an inherit happens.

The observable consequence, and the trap: with `material = 3`, a new cap face
adjacent to an original face carrying (slot `1`, some per-face tint `T`) comes
out as **(slot `3`, tint `T`)** — the explicit slot *and* the representative's
tint. The "stamp instead of inherit" reading — which would give (slot `3`,
*default* tint) — is wrong, and is only unobservable on a mesh that carries no
per-face customdata beyond the material slot. Do not use `material >= 0` as a
licence to skip the representative lookup.

Two things stage 2 does **not** reach:

- **Surviving (re-stitched, re-pointed) original faces are never
  re-materialised, under either sign.** They keep their own material and their
  own whole per-face block throughout, just as the edge that replaces an original
  keeps its per-edge customdata (§6.5 item 1). This holds even at `material >= 0`: the
  re-stitch's rebuilt face is exempt from stage 2 by construction (it is rebuilt
  *as if* `material` were `-1`, no matter what the caller passed), so a caller
  who paints the bevel with slot `3` does not repaint the surfaces around it.
  §6.6.2 records this as its own row.

  > **Carve-out — "exempt" is about the *per-face* stages only.** A re-stitched
  > original goes through the **same shared face-construction step** as every new
  > face: it is *built as a new face* from its new corner list, with **itself,
  > pre-bevel, as its template** (which is why stage 1 is a no-op for it — it
  > copies its own block back), and with stage 2 suppressed. But the step's
  > **per-corner per-vertex / per-loop blend** (§5.2.1 step 2) runs on it in full,
  > on **every** corner, with itself (pre-bevel) as the donor for every corner
  > (§5.2.1.1). Far from taking "neither stage" on that axis, the rebuilt faces are
  > the **last** writers of the ring verts and the **only** writers of the profile
  > verts (§5.2.1 fact (c), §5.2.4). Their idempotence on the *untouched* corners
  > is what makes them look inert (§5.2.1 property 3) — it is a property of the
  > blend, not an exemption from it. An implementation that skips the blend on
  > survivors gets the profile verts wrong at every `segments ≥ 2`.

- **Faces minted with no representative** skip stage 1 (they have nothing to
  copy from) but **still take stage 2**: default block, and slot = `material` if
  `material >= 0`, else the layer-default slot `0`. See §6.6.1.3.

## 6.6.1 Choosing the representative adjacent face (the stage-1 donor)

Every new face inherits not just the material slot but the **whole face-attribute
block** of its representative original face (its per-face customdata, of which
`mat_nr` is one field — the same `BM_elem_attrs_copy` convention a
face-construction primitive uses when given a template face,
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §10). **This
subsection is not scoped to `material < 0`.** It is stage 1 of §6.6, and stage 1
runs at every value of `material`; the sign of `material` only decides whether
the copied block's `mat_nr` field is subsequently overwritten (stage 2). Read
every "inherits" below as unconditional, and every reference to the resulting
*slot* as "unless `material >= 0` overwrote it".

Implementation consequence worth stating outright: **the representative lookup
cannot be gated on `material < 0`.** An implementation that skips the donor query
when an explicit slot was given will produce the right slot and the wrong
everything-else, and will only be caught by a fixture that carries a non-material
per-face layer.

**The one primitive every donor rule is expressed in: a boundvert's own
representative face.** Order the corner's incident edges into its **CCW edge
fan** — the cyclic sequence in which consecutive edges bound a common original
face, oriented counter-clockwise as seen from the corner's outward side (the same
walk that orders the ring-verts, §4 / §5.1; its *direction* is fixed by the
outward normal, so it is not a bookkeeping artifact — only its *starting edge*
is, §6.6.1.2). Two faces flank each fan edge `e`: the one **CCW-before** `e` (the
wedge between `e`'s predecessor and `e`) and the one **CCW-after** it. Call them
`prev_face(e)` and `next_face(e)`. On a **consistently wound** flank pair — and
*only* there — both have an equivalent winding-based characterisation that is
often easier to evaluate, and which ties this rule to the one §6.5.1 already uses
for edges:

> **Valid only when `e`'s two flanking faces are consistently wound** (their two
> loops at `e` run in opposite directions along it). Under that hypothesis:
> `next_face(e)` is the incident face whose **winding leaves `v` along `e`** (`e`
> is that face's winding-*outgoing* edge at the corner); `prev_face(e)` is the
> incident face whose **winding arrives at `v` along `e`** (`e` is its
> winding-*incoming* edge at the corner).

**Do not promote that equivalence to a definition.** The definition is the
fan-order one above it, which is **winding-blind**: it asks only which face
occupies the wedge before / after `e`, an incidence question. On an
**inconsistently wound** radial-2 edge the two flanks present the *same*-direction
loop at one endpoint, so the winding phrasing finds two arriving faces and no
departing one (or vice versa) and reports an **empty slot** — while the fan-order
definition fills both slots. Resolving the primitive by winding is therefore a
real mis-implementation, and it is the one §6.6.1.4's winding-blind box rules out
by name: it mis-files such a leg as a condition-(1) interpolation seam and
re-routes the corner's ring-spanning donors through the tie-break on a mesh the
reference leaves positional. Every winding-phrased restatement of `prev_face` /
`next_face` below inherits this qualifier — specifically the **open-fan fallback**
paragraph in this subsection, the **strip-quad donor** bullet, and the **§6.6.2
table**. Where a later restatement is phrased in winding terms without repeating
the hedge, read it as hedged.

**A boundvert's representative face is `prev_face` of the boundvert's own edge.**
"Its own edge" is the **beveled** edge it sits on when it has one, and otherwise
the **unbeveled** edge that produced it. Both cases occur in **both affect
modes** — an unbeveled-leg boundvert is *not* a vertex-bevel-only phenomenon:

- **Vertex bevel** (`affect == VERTICES`): no edge is beveled, so *every*
  boundvert is an unbeveled-leg boundvert, one per incident edge.
- **Edge bevel** (`affect == EDGES`): a boundvert that starts a beveled leg takes
  that leg's edge. But a junction where only *some* legs are beveled also mints
  boundverts on the **unbeveled** legs — the terminal-endpoint fan of §7.5 gives
  each unbeveled leg its own boundvert, and this is exactly the §6.7.4
  configuration (two of three cube edges beveled). An outer-miter split (§8.9)
  likewise leaves **one** of its two boundverts — the **arc *start*** `B_1`,
  whose own beveled edge is cleared but which keeps the reflex sector's *leading*
  flank edge `g_k` as a plain leg (§8.9.2, §8.9.5.3) — without a beveled edge of
  its own; the arc *end* `B_3` **retains** the trailing flank edge `g_(k+1)` and
  is *not* edge-less. For `B_1` and every other unbeveled-leg boundvert the rule
  is the same: `prev_face` of the boundvert's (unbeveled) edge — for `B_1` that
  is `prev_face(g_k)`, the non-reflex sector across `g_k`, worked through in
  §8.9.5.3.

**The open-fan fallback.** `prev_face(e)` is the face whose winding *arrives* at
the corner along `e` — again **only on a consistently wound flank pair**, per the
qualifier box above; the fan-order definition is what actually decides whether the
slot is empty, and the fallback chain below is entered only when *it* resolves
nothing. (Evaluating this paragraph's winding phrasing literally at an interior
corner of an inconsistently wound pair reports a spurious empty slot and takes a
fallback branch that, on such an input, must never be reached.) On the **first
leg of an open fan** (§6.2) — i.e. at a
corner on the mesh boundary — no face arrives along that leg, so the primitive
degrades in a fixed order. The degradation exists **only in the unbeveled
clause**, and it can, because of a hard invariant of this operator:

> **A beveled leg always has both of its flanking faces.** The operator bevels
> only **manifold** edges (§1.2's slot table, §2.1), so a beveled leg carries
> exactly two incident faces; and at any corner whose face fan walks as a
> **single chain** — which includes *every* boundary corner, where the walk simply
> starts at one of the two faceless legs and runs through to the other — the walk
> resolves both flanking faces of every leg that is not itself a fan end. A
> beveled leg is never a fan end (a fan end has fewer than two faces). So on a
> fan-walkable input the beveled clause's *missing* fallback is **never
> exercised**, and in particular **a mesh-boundary corner does not exercise it**.

The one input that *can* defeat that invariant is a corner whose fan **cannot** be
walked as a single chain: a **non-manifold vertex**, where two or more face fans
meet at one point with more than one faceless gap between them. There the fan walk
**restarts**, and a beveled edge that heads a restarted run has no fan-predecessor
to share a face with — so its arriving face is unresolved and its boundvert yields
*no* representative. That, and not the mesh boundary, is the degenerate route into
the template-less mint of §6.6.1.3. (In **vertex** bevel a corner with faceless —
**wire** — legs is the same degeneracy, and can starve the unbeveled clause too:
vertex mode keeps wire spokes in the disk and gives each one its own ring vert
(§7.2.1), so a wire's ring vert is a boundvert with no flanking face to donate from.
This is vertex mode only — in **edge** mode a wire is not in the disk at all and
never mints a boundvert, so it cannot starve anything; its whole story is §8.3.0.4.)

**But the wire route is pre-empted by the seam override *for the ring-spanning
fills only*, and you must read the two rules together — and mind the scope.** A
wire leg is a condition-(1) interpolation seam **unconditionally** (§6.6.1.4, the
wire-leg bullet — both of its flanking slots are empty), so a corner carrying one
is seam-carrying, and its **ring-spanning** fills leave the positional rule
entirely for the tie-break. Those fills take the `legs = all_legs(v)` arm exactly
when the bevel is an **edge** bevel with a single beveled leg at `v` **or** a
**vertex** bevel at odd `segments` (§6.6.1.4 states the arm; do not shorten it to
the vertex case alone). On that arm the tie-break's candidate set is built from
*every* incident leg, so it returns a donor as soon as the corner has **any**
faced leg at all (§6.6.1.4's incident-face corollary). So for the ring-spanning
fills the starved-boundvert route into a template-less mint does **not** fire at
an ordinary wire-plus-faces corner: it survives only where the tie-break has no
faced candidate to return — in the limit, the **full wire star** of §6.2.1, a
beveled vertex with no incident face whatsoever (and there the cap has no
original neighbour to inherit from in any case).

> **Two scope notes, both of which an implementor will otherwise get wrong.**
>
> - **The complementary arm is never reached with an empty leg set, so
>   `tie_break(&[])` does not arise.** The worry is the even-`segments` vertex
>   bevel, where no leg is beveled and `beveled_legs(v)` would be empty. It does
>   not arise, because in **vertex** mode the ring-spanning fill *is* the centre
>   n-gon (the single-segment cap being its `segments = 1` instance), and that
>   fill exists **only at odd `segments`** — the even case builds no ring-spanning
>   fill to need a donor at all. On the edge-bevel side the else-arm is only
>   selected when two or more legs are beveled, which is non-empty by
>   construction. The empty-candidate-set question is therefore vacuous rather
>   than merely unstated.
> - **The pre-emption covers ring-spanning fills only — the `segments ≥ 2`
>   per-sector faces are *not* overridden.** Those take their donors from the
>   positional primitive directly (§6.6.1's grid rule: each sector quad's corners
>   are fed from the **next** boundvert's representative, one diagonal corner
>   excepted where it takes its own boundvert's when that leg is not a seam), with
>   no tie-break anywhere in the path. Worse, the whole stage-1 inherit *and* the
>   per-corner interpolation are gated on the **first** corner slot alone: if that
>   slot is empty the face is minted fully template-less even when the other three
>   slots hold real faces. So a starved wire boundvert would structurally empty
>   the first slot of the sector before it. This is **not** a pinnable second
>   route into §6.6.1.3's mint, though, and it is not a counter-example to it: the
>   positional primitive is itself **under-defined** at a boundvert whose only leg
>   is face-less — no branch of it yields a face and the reference settles on no
>   particular value — so the wire-plus-faces corner at `segments ≥ 2` is
>   **unspecified territory, out of A/B scope**, not documented behaviour. Read
>   §6.6.1.3's "single residual route" as scoped to the **ring-spanning** fills
>   (which at `segments = 1` is every fill there is).
>
> Treat the paragraph above the box as describing the *positional* primitive's
> behaviour in isolation, not the donor a ring-spanning fill actually receives.

```rust
fn representative_face_of_boundvert(bnd: BoundVert) -> Option<Face> {
    if let Some(beveled) = bnd.own_beveled_edge {
        // No fallback here — and none is needed: on any fan-walkable input a
        // beveled leg's arriving face always exists (invariant above). It is
        // `None` only at a fan-broken non-manifold corner, and the faces fed
        // from such a boundvert are minted template-less (§6.6.1.3).
        return prev_face(beveled);
    }
    if let Some(first) = bnd.first_edge {
        return prev_face(first)                        // the arriving face, if any
            .or_else(|| next_face(first))              // else the *departing* face
            .or_else(|| prev_face(bnd.last_edge));     // else the far end of the run
    }
    // A boundvert owning no edge at all (a miter split can produce one):
    // borrow from the neighbours — but only through the *previous* boundvert's
    // last edge. If that boundvert owns no last edge, the primitive gives up;
    // it does not fall through to the next boundvert on its own.
    let prev_last = bnd.prev.last_edge?;
    next_face(prev_last)
        .or_else(|| prev_face(bnd.next.first_edge?))
}
```

The fallback is what keeps an **open fan** (§6.2) donor-fed: at a corner on the
mesh boundary the first leg of the fan has no arriving face, and its boundvert's
representative is the face that *departs* along it instead. §6.6.1.1's closed-fan
walk-through says "the previous face always exists, so it always wins" — that is
a statement about the *closed* fan only; the chain above is the open-fan answer.

This single definition is what every donor rule below reduces to.

With that, the donor of each new-face kind:

- **Vertex-bevel cap (§5), junction patch (§7.6.3), endpoint / terminal fill
  (§7.5), and the odd-`segments` centre n-gon (§8.5).** These are the
  **ring-spanning** fills: one face whose corners are the whole boundvert ring.
  Their donor is the representative face of the **ring's first boundvert** — the
  boundvert the ring enumeration is anchored at. So the donor *is* pinned by a
  rule (`prev_face` of that boundvert's edge), but *which* boundvert is first is
  the fan's starting-edge choice, and that is the one genuinely
  non-reconstructable input: **§6.6.1.1** works the rule through for the cap and
  **§6.6.1.2** records the non-invariance, which applies to *all* the
  ring-spanning fills, not just the cap.

- **Edge-bevel strip quad (§7.1), and the profile-strip run that generalises it
  at `segments ≥ 2` (§8.2.2).** The strip runs along the beveled edge `E` between
  its two flanking original faces. Its donor is **`prev_face(E)` evaluated at the
  endpoint the strip is anchored on** — equivalently, **on a consistently wound
  flank pair**, and this is the useful form: **the flanking face whose winding
  traverses `E` *into* that endpoint**. Two *consistently wound* flanking faces of
  a manifold edge traverse it in opposite directions, so this names exactly one of
  them; on an **inconsistently wound** pair the winding form names both or neither
  and must not be used — fall back to the fan-order definition, which stays
  well-defined (§6.6.1's qualifier box). Unlike the ring-spanning fills, **no fan
  anchor enters** — `prev_face(E)` is fixed by the fan's *direction*, which the
  outward normal determines. The only bookkeeping input is *which endpoint of `E`
  the strip is anchored on*; the operator uses the edge's **stored first
  endpoint** (an edge is an ordered pair internally, even though its topology is
  a set). Two engines that create edge `{a, b}` in the same vertex order — which
  a fixture built the same way on both sides does — agree on that endpoint and
  therefore on the donor. This is a materially weaker dependence than the fan
  anchor of §6.6.1.2, and it is why the strip donor is stated here as a rule
  rather than parked as unassertable; §6.6.1.2 spells out the difference. At a
  multi-segment strip the *same* flanking face donates to every quad strictly on
  its side of the centre line, with the far-side face donating to the quads
  strictly on the other side (§8.2.2). At **odd** `segments` one quad *straddles*
  the centre line and belongs to neither half; seam-free, its donor is the **near**
  flanking face — the same `prev_face(E)` the `segments = 1` quad takes, not the
  far face its past-the-midpoint position suggests. §6.6.2 states this explicitly,
  because it is the one donor that cannot be read off the near/far split.

- **Per-sector [V-ADJ] grid faces (§8.5) and the inner-miter ring (§8.9.3).**
  Each grid face lies in one boundvert's sector. **No anchor enters** — sector `i`
  is donated to from the neighbourhood of boundvert `i` whatever the ring
  enumeration started from — but *which* boundvert's rep it takes is
  **affect-mode-specific**, and there is one exception inside the sector:

  - **Edge bevel** (`affect == EDGES`): the sector's faces take **that sector's
    own** boundvert's rep. **Exception — the centre column at odd `segments`.**
    The column of grid faces that meets the centre n-gon (`k == segments/2`,
    §8.5) does *not* automatically take the sector's own rep. It takes it only
    when the sector's boundvert **has a beveled edge of its own** *and* that edge
    is **not an interpolation seam**. Otherwise — the boundvert has no beveled
    edge (an unbeveled leg, §6.7.4 / §7.5, or the outer-miter arc *start* `B_1`,
    §8.9, whose own beveled edge is cleared — **not** every miter-split boundvert:
    the arc *end* `B_3` **owns** the trailing beveled edge `g_(k+1)`, so it takes
    the first branch above, not this one), or
    its edge *is* an interpolation seam — the whole centre column's donor is the
    **§6.6.1.4 tie-break winner between this boundvert's rep and the *next*
    boundvert's rep**. This is still anchor-free (the two candidates are named
    positionally); it is the *pick between them* that goes through the tie-break.
    The rest of the sector's grid is unaffected.
  - **Vertex bevel** (`affect == VERTICES`): the sector's faces take the
    **next** boundvert's rep — `bnd.next`'s, not `bnd`'s. Reading the edge-bevel
    rule here is an off-by-one that lands the wrong donor on any
    material-straddling corner. (The lone qualification is the sector's
    diagonal band, where a corner of the quad interpolates from *this*
    boundvert's rep when its edge is not a seam; that affects per-loop
    interpolation, not the face's inherited block, whose donor stays the next
    boundvert's rep.)

  - **Miter-split boundverts — the two arc ends resolve through *different*
    arms, to *different* faces.** The outer-miter split (§8.9.2) replaces the
    reflex sector's meet-point with **two** boundverts, and they are **not**
    symmetric. The key geometric fact is that the reflex face `F` is the wide
    face the two flanking beveled edges bound, so `F` sits on **opposite fan
    sides** of them: `F = next_face(g_k) = prev_face(g_(k+1))`, where `g_k` is
    the sector's **leading** flank edge and `g_(k+1)` its **trailing** one.
    - The arc *end* `B_3` **owns** the trailing edge `g_(k+1)` (§8.9.2 hands it
      that edge as its `own_beveled_edge`). Its rep resolves through the
      primitive's **own-beveled-edge arm** (the first branch), taking
      `prev_face(g_(k+1))` = **`F`, the reflex face** — the wide face the arc
      replaced. So `B_3`'s fill is materially continuous with the reflex
      sector's own strip; it is the "natural" reflex donor.
    - The arc *start* `B_1` has its **own beveled edge cleared**, but it
      **keeps the leading edge `g_k`** as a plain (unbeveled-style) leg. Its rep
      resolves through the **`first_edge` arm** (the second branch), taking
      `prev_face(g_k)` — which is `g_k`'s *other* face (the reflex face is
      `next_face(g_k)`, not `prev_face(g_k)`), i.e. the **non-reflex sector
      adjacent across `g_k`**, *not* the reflex face. So `B_1` — though it
      anchors the reflex arc's other end — donates a non-reflex neighbour, the
      same block the meet-point sub-patch across `g_k` also inherits. `B_1` is
      the one split boundvert whose fill breaks from the reflex block.

    Neither arc end reaches the truly edge-less borrow-from-neighbours arm (the
    third / `prev.last_edge` branch); that arm serves a boundvert with **no edge
    pointer at all**, which the outer-miter split does not produce. The
    `first_edge` arm needs no fallback here either: `g_k` is a *beveled*
    (manifold) edge, so it always carries both flanking faces (the open-fan
    invariant above), and `prev_face(g_k)` is therefore always the non-reflex
    neighbour, never `None`. This all follows from the primitive (no new rule) —
    but because the *summary* wording (§6.6.2) reads "own sector's rep" flatly,
    it is easy to over-read as "both ends take the reflex face"; §8.9.5.3 works
    the outer-miter cap through and shows the reflex block reaching **exactly
    one** of the two arc-end sub-patches. Per `segments`: the arc-*end* `B_3`
    (owns `g_(k+1)`, non-seam) takes its reflex rep **directly** on every column,
    centre column included — it is not edge-less, so the §6.6.1.4 tie-break does
    not enter unless `g_(k+1)` is itself a seam. The arc-*start* `B_1` (no own
    beveled edge) takes its neighbour rep directly on its non-centre columns and,
    at **odd `segments`**, routes that *same* neighbour rep through the tie-break
    at its single centre column (against the next boundvert's rep — the tie-break
    is a *choice* between the two and need not return `B_1`'s own candidate). The
    inner miter splits its narrow sector by the **same** two-boundvert primitive,
    with the **same** edge ownership: its arc *start* `B_1` is the edge-less end
    (tie-break centre column), and its arc *end* `B_3` **owns** its trailing
    beveled edge (own-rep centre column) — `B_3` is *not* edge-less, and must not
    be routed through the tie-break. §8.9.3.1 works the inner case through, and
    also pins the separate donor of the junction's odd-`segments` centre n-gon
    (the **(anchor)** first-boundvert rep unless a genuine interpolation seam is
    present — a material boundary alone is not one).

- **Re-stitched original faces (§6.1 / §7.1).** For the *per-face* block: not
  donors' business — they keep their own whole block (§6.6, "two things stage 2
  does not reach"). For the **per-corner** blend of §5.2.1 they emphatically *are*
  donor-fed: their donor is **themselves, pre-bevel**, on every corner. See §6.6's
  carve-out.

- **The §8.3 CUTOFF fill.** No donor at all — see §6.6.1.3.

**One override sits on top of all of the above.** When the corner (or, for the
strip and the centre column, the beveled edge itself) carries an **interpolation
seam**, the positional donor is displaced by a **deterministic tie-break** among a
positionally-named candidate set. That override is §6.6.1.4. Two things about it
that an implementor working from this subsection must not get wrong:

- An **interpolation seam is not only a UV discontinuity.** An incident leg for
  which **the corner's fan walk yields no arriving face or no departing face**
  counts as an interpolation seam **unconditionally**, on any mesh, textured or
  not, with no reference to any customdata layer (§6.6.1.4). A **mesh-boundary
  leg** always satisfies that. So **every corner that touches the mesh boundary
  routes its ring-spanning fill through the tie-break**, even on a plain
  untextured cube-like fixture. An implementation that applies §6.6.1's positional
  ring-spanning rule at such a corner takes the **wrong** donor whenever the
  candidates differ. (A *non-manifold* leg is **not** covered by this clause
  unless the fan walk actually failed on it — see §6.6.1.4.) Note *which*
  boundary corners have a ring-spanning fill to route: in **vertex** mode every
  boundary corner from valence 3 up has a cap (§6.2), but in **edge** mode a
  boundary endpoint needs **valence ≥ 4** — i.e. three or more incident faces —
  before a distinct terminal fill exists at all (§7.5). §6.6.1.4 spells the
  consequence out.
- The override is **scoped per new-face kind**, not applied wholesale: it reaches
  the ring-spanning fills (corner-level test), the **centre quad** of an
  odd-`segments` strip and the single strip quad at `segments = 1` (edge-level
  test), and the **centre column** of an odd-`segments` [V-ADJ] sector. It reaches
  **no** strip face at even `segments` and no non-centre grid face at all. §6.6.2
  scopes it row by row.

For parity the load-bearing facts are: (a) the source is an **adjacent original
face**, never a global default and never material slot 0 unless an adjacent face
actually uses slot 0 — *except* at the fills of §6.6.1.3, which are minted with
no donor at all and therefore *do* read the layer defaults; and (b) the choice is
**stable per new face**, so a
uniformly-materialed input yields a uniformly-materialed result and a material
boundary running into the beveled region is reflected in which new faces pick up
which slot. On a mesh whose relevant original faces all share one material — the
common case — every representative carries that one material, so every new face
inherits it and the per-face tie-break is unobservable. The tie-break only
becomes observable when the beveled region straddles a material boundary, i.e.
when the corner's incident faces carry *different* slots.

### 6.6.1.1 The representative face for the single-segment vertex cap

This is the ring-spanning rule of §6.6.1 worked through on its simplest instance.
What it establishes about the *donor* — that it is the face on the trailing side
of the ring's first boundvert — carries verbatim to the junction patch, the
endpoint fill, and the odd-`segments` centre n-gon. What does **not** carry
verbatim is how the ring's first boundvert is found: this subsection's cap runs
the vertex-bevel reduction of [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin), while every junction-side
fill runs its edge-bevel form, which adds a beveled-spoke scan on top. Both are
the same three-step machinery; only the last step differs.

The vertex cap (§5.1) is the single n-gon that closes the ring of new ring-verts
after a corner `v` is sliced off. This subsection derives its donor on the
**closed** fan, which is the case with the most structure to exploit; §6.6.1.1's
open-fan fallback extends it to a **boundary** corner, which — from valence 3 up —
also has a cap (§6.2). A **face-less** corner (§6.2.1) has no incident original
face at all and therefore no donor: its cap is minted **template-less**, with a
default per-face block (the regime of §6.6.1.3), and an explicit `material >= 0`
still stamps the slot afterwards. It inherits the
**whole face-attribute block** of one specific incident original face of `v`
(stage 1 of §6.6 — at *every* value of `material`; if `material >= 0` the slot
field of that block is then overwritten, and the rest of it is not), selected as
follows. The selection is expressed entirely in terms of the operator's own
per-corner frame:

1. **Order `v`'s incident edges into the corner's CCW edge fan.** Take the
   surface edges meeting at `v` (the cube corner has three) and arrange them into
   a single cyclic sequence `e[0], e[1], …, e[k-1]` in which *consecutive* edges
   bound a common original face — the same disk/fan walk that orders the ring-verts
   and the cap's corners (§4, §5.1). The walk is oriented **counter-clockwise as
   seen from the corner's outward side** (the side the averaged incident-face
   normals point toward); if the face-sharing chain comes out clockwise, reverse
   it. After this step, the face lying *between* `e[i]` and `e[i+1]` in the fan is
   well-defined for every adjacent pair, and the fan closes up (the face between
   `e[k-1]` and `e[0]` exists too, because the corner is fully interior).

2. **Anchor the fan at its head edge `e[0]`.** The fan is a cycle, so it has no
   intrinsic "first" element from geometry alone; the operator picks a head edge
   `e[0]` to start the walk from. **What picks it is
   [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin)** — the shared ring-origin rule, whose vertex-bevel
   reduction is "the spoke array's slot 0", the array being seeded from `v`'s
   stored attachment order and then oriented to the walk sense. §6.6.1.2 is about
   the *consequence* of that (the donor is a construction artefact, not an
   isomorphism invariant), not about the rule. Every boundvert/ring-vert of the
   cap is then enumerated in fan order starting from the boundvert that `e[0]`
   produces.

3. **The cap inherits the face that sits CCW-*before* the head edge.** The cap's
   representative is the **"previous" original face of the head edge** — the face
   that lies between the *last* edge of the fan and the head edge, i.e. the face
   on the trailing (clockwise) side of `e[0]`. Equivalently: of the corner's `k`
   incident faces, the winner is the one bounded by the `(e[k-1], e[0])` pair, not
   the one bounded by `(e[0], e[1])`.

[![The fan around v returns from `e[k-1]` to `e[0]` across the top triangle f_prev, which donates its face attributes to the new triangular cap.](../../assets/illustrations/bevel-cap-donor-light.webp)](../../assets/illustrations/bevel-cap-donor-light.webp)

*In this closed, seam-free fan, a one-segment bevel replaces `v` with a
triangular cap. Each spoke ends at a different cap corner 1.45 units from
`v`. The outer triangle stays fixed. The heavy outlines mark the stage 1
copy of the entire face-attribute block from the original `f_prev` to the
cap. For `material < 0` the cap keeps the inherited slot. For
`material >= 0` stage 2 replaces only that slot. In both cases each
rebuilt quad keeps its original face’s block and slot.*

<details markdown>
<summary>Text diagram</summary>

```
   (viewed from outside the corner; ⊙ = outward normal, out of page)

       e[0]                       e[k-1]
          \                       /
           \      f_prev         /        f_prev (WINNER) = original face
            \   (top wedge)     /                            between e[k-1] and e[0]
             \                 /
              \               /
                  (v) ⊙
                   |
          f_next   |   f_third            f_next  = face between e[0] and e[1]
        (left      |      (right          f_third = face between e[1] and e[k-1]
         wedge)    |       wedge)
                   |
                 e[1]

   Three edge spokes only (k=3): e[0] upper-left, e[k-1] upper-right,
   e[1] straight down. The labeled walk e[0] -> e[1] -> e[k-1]
   sweeps counter-clockwise on the page (consistent with ⊙ out of page).
   The WINNER f_prev is the face on the "previous" (trailing) side of the
   head edge e[0] -- the wedge bounded by (e[k-1], e[0]).
```

</details>

The reason the cap takes the *previous* face rather than the *next* one is purely
the face-construction convention: when the cap n-gon is built from its corner
list, the example/template face it copies its whole attribute block from is the
representative of the **first** boundvert in that list, and that first boundvert's
representative — for a corner where no edge is itself beveled — is the previous
face of its own arriving edge. In the **closed** fan the previous face always
exists, so it always wins and the fallback chain of §6.6.1 never engages. The
**open** fan is a different story on two counts: the first leg of the fan has no
arriving face (so the fallback *does* engage — see §6.6.1's `representative_face_of_boundvert`),
**and** a boundary leg is an interpolation seam by definition, which routes the
cap's donor through §6.6.1.4's tie-break rather than through this positional rule
at all. Everything below in this subsection is therefore about the interior,
seam-free corner.

**Worked example — the decorated cube corner.** Bevel vertex `v0` of the cube
fixture (corner at `[1,-1,-1]`), whose three surface edges are `e01` (to
`[-1,-1,-1]`), `e03` (to `[1,1,-1]`), `e04` (to `[1,-1,1]`), with incident faces
front = between `e01` and `e03`, left = between `e03` and `e04`, bottom = between
`e04` and `e01`. Decorate front/left/bottom with three *distinct* material slots.
With the CCW fan anchored so the head edge is `e03`, the previous face of `e03`
(the face on its trailing side, between `e01` and `e03`) is **front** — so the cap
inherits front's slot, not left's and not bottom's. Anchoring at `e01` instead
would make the cap inherit bottom; anchoring at `e04` would make it inherit left.
That last sentence is the whole subtlety, and §6.6.1.2 is about it.

<a id="anchor-divergence"></a>

### 6.6.1.2 What the ring-spanning donors are *not* invariant to — known divergence

**Scope: every ring-spanning fill.** This subsection is *not* about the cap
alone. It applies to each new-face kind whose donor is the representative face of
the ring's **first** boundvert — the vertex cap (§5), the single-segment junction
patch (§7.6.3), the endpoint / terminal fill (§7.5, and the poly fills of
§8.3.0.1 / §8.3.0.2 built from it), and the odd-`segments` centre n-gon (§8.5).
It does **not** apply to the strip quad (§7.1 / §8.2.2) or to the per-sector
[V-ADJ] grid faces (§8.5) and inner-miter ring (§8.9.3): those name a boundvert
or an edge *directly*, so no ring anchor enters and their donors are pinned
outright by §6.6.1's rule.

The rule in §6.6.1 / §6.6.1.1 is fully determined *except for the choice of head
edge `e[0]`* (§6.6.1.1 step 2), which is what fixes the ring's first boundvert.

> **What fixes it is [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin), not this subsection.** The ring
> origin is a single mechanism shared by the vertex cap and every junction-side
> ring-spanning fill, and §7.6.1.2 states it in full: a seed read off `v`'s
> **stored** incident-edge order (last radial-1 spoke if the fan is open, else —
> under edge bevel — the first beveled spoke), a fan walk from that seed whose
> orientation is decided by an aggregate winding vote, and then, under edge bevel,
> a scan for the first beveled spoke **starting at the resulting array's last
> slot**. §7.6.1.2's "Scope" bullets give the per-mode reductions; the vertex-cap
> one is that the origin is simply the array's slot 0, with no beveled-spoke scan
> (there is nothing to scan *for* — every spoke gets a boundvert).
>
> Two earlier readings of the head edge appear in the wild and both are wrong.
> *"The head of `v`'s disk cycle"* is right only in one narrow case — vertex bevel
> on a **closed** fan whose walk came out unreversed, where the disk anchor and
> slot 0 happen to coincide. It is wrong for an **open** fan (the seed moves to
> the last radial-1 spoke, which need not be the anchor), wrong whenever the fan
> walk **reverses** (slot 0 then holds the seed's forward neighbour *in the final
> array order* — the last spoke the walk placed — not the seed), and wrong for
> **every** junction-side fill (the junction patch, the
> terminal fill, the centre n-gon), which additionally runs the beveled scan from
> the array's last slot. *"Whatever edge the operator happens to visit first"* is not a rule at all.
> This subsection's own claim — the one that survives, and its whole reason to
> exist — is the *consequence*: whatever the origin resolves to, it resolves out of
> **construction history**, not out of the corner.

The stored order §7.6.1.2's seed is read from is an **internal bookkeeping artifact
of how the mesh was constructed** (the sequence in which edges were attached to
`v`, per [`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §6.5), not a
property of the corner's geometry or topology. Note what is *not* in question: the
fan's **direction** is pinned by the corner's outward normal (§6.6.1.1 step 1), so
`prev_face` / `next_face` are themselves well-defined; only the fan's *starting
point* floats. Two meshes that are identical up to
[mesh isomorphism](../../MESH_COMPARISON.md) — same positions, same incidence, same
winding, same per-face materials — can disagree on the attachment order at `v`,
and therefore on where §7.6.1.2's seed lands, and therefore on which of the
equally-adjacent faces a ring-spanning fill inherits. All the candidate winners
are genuine incident faces of `v`; they differ only by a cyclic rotation of the
ring origin.

**Scope this pessimism carefully — it only bites at a seam-free corner.** The
anchor is read *only* when the corner has **no interpolation seam** at all; the
moment any incident edge is a seam the donor is taken by §6.6.1.4's tie-break
instead, and the anchor drops out of the picture. Since a **mesh-boundary leg
counts as a seam unconditionally** — the fan walk resolves no face on one of its
sides, and that alone is a seam, with no layer consulted (§6.6.1.4) — the
non-reconstructable regime is exactly: *a fully interior corner, all of whose
incident edges are loop-layer-contiguous.* A corner on the open edge of a plane or
grid is **not** in it — its donor is deterministic and hard-assertable. Everything
in the rest of this subsection is conditioned on the seam-free interior corner.

**But a boundary corner only *has* a ring-spanning donor if it mints a
ring-spanning fill**, and which boundary corners do depends on the affect mode and
the valence — the two obvious fixtures are dead ends (§6.6.1.4). In **vertex**
mode you need a boundary vertex of face-bearing valence **≥ 3** (a plane's or
grid's *corner* vertex is valence 2 and takes **no cap**, §2.3). In **edge** mode
you need an **open fan's apex** of face-bearing valence **≥ 4** with an *interior*
spoke beveled (a boundary endpoint with two faces is a valence-3 terminal and
mints **no fill**, §8.3.0.2.2; and beveling a boundary edge is a no-op, §2.1).

This makes the seam-free interior ring-spanning donor a **legitimately
non-reconstructable choice for an isomorphism-based parity check.** A consumer
that builds its own corner fan
will pick *some* incident face's slot — correct per the contract in §6.6 (an
adjacent original face, never a global default, never slot 0 unless adjacent) —
but it will only match a different engine's exact pick if it *also* reproduces
that engine's **ring origin** for the corner — which per [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin)
means all three of the seed, the fan walk's orientation, and (under edge bevel)
the last-slot beveled scan, not merely some "first edge" convention. The canonical
form ([`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md)) deliberately does **not**
constrain element ordering, so it neither requires nor rewards reproducing that
origin; the two engines can agree on every observable invariant and still stamp
different (but equally valid) slots on the cap or patch.

**Contrast with the strip quad's endpoint dependence.** The strip donor (§6.6.1)
keys on the beveled edge's *stored endpoint order* — also an internal artifact,
but a far tamer one. An edge's endpoint order is fixed once, at edge creation,
from the vertex order it was created with, and **nothing later disturbs it**; two
engines fed the same fixture build script create the same edge with the same
endpoint order.

The ring origin has no such immunity — and the reason is worth stating precisely,
because the obvious guess is wrong. It is **not** that the disk anchor drifts: the
anchor is *pinned* under insertion (a newly attached edge splices in just *before*
it and the anchor does not move), and it re-seats only when the anchor edge itself
is removed — see [`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §6.5.
What moves is the **seed**. §7.6.1.2 step 1 reads the seed by scanning *forward
from the anchor around the whole disk*, taking the last radial-1 spoke if the fan
is open and otherwise the first beveled one — so every later attachment lengthens
the scanned sequence and can capture the seed, with the anchor sitting perfectly
still throughout. A stable anchor buys a stable *place to start scanning*, not a
stable *answer*. So the strip
donor is stated as a **rule to reproduce**, while the ring-spanning donor is
stated as a **divergence to tolerate**. If a future canonical form ever grows an
edge-orientation axis, the strip rule becomes assertable outright; the
ring-spanning one would still not be.

Recommendation for parity tracking: treat the *specific donor* of a ring-spanning
fill under a material-straddling corner as a **documented known divergence**, not a
hard equality. What a parity check *can* soundly assert in this case is the
contract of §6.6 — the fill's slot is drawn from the multiset of `v`'s incident
faces' slots, and is never a default/zero unless an incident face uses it — rather
than which specific member of that multiset wins. An exact-match assertion is only
achievable if both engines are first made to agree on the corner's **ring origin**
— which, per [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin), means agreeing on the attachment order at
`v` and hence on the seed — which is outside what the canonical form models and is not required for feature or
performance parity — **or** if the corner carries an interpolation seam, which
routes the donor through the tie-break of §6.6.1.4 and removes the *anchor* from
the picture.

Read that last escape hatch with §6.6.1.4's own caveat, though: the tie-break
removes the fan anchor, but it is **not** unconditionally isomorphism-invariant
either. Its leading key (the interpolation-layer component id) is itself
**face-enumeration-order dependent** whenever the candidate faces fall in
*different* interpolation components. The regime in which the tie-break is a
genuine isomorphism invariant — and the ring-spanning donor therefore hard-A/B
assertable — is the one where **every candidate face lies in the same
interpolation component**, so the leading key ties and the pick falls to the
remaining keys (selection flag, material slot, bounding-box centre), all of which
are invariants. That regime includes, importantly, **any mesh with no float2
loop layer at all** — where the component key is not even computed — which is
exactly where a **boundary-leg-seamed** corner lives. So the sharpest
hard-assertable pin available today is a **boundary-touching corner on an
untextured fixture**, not a UV-island corner.

### 6.6.1.3 Template-less mints — the fills that pass no donor at all

§6.6.1 says every new face names a representative. **One class of fill does
not**, and the resulting faces land on the layer defaults. This is a real,
observable exception to the inherit rule, not a rounding error, and an
implementor who applies §6.6.1 uniformly will diverge from the operator.

**The general rule.** The stage-1 inherit is conditioned on a donor being
*supplied to the face-construction step*, not on a donor being *available in the
neighbourhood*. Every fill routine that mints faces hands the shared
face-construction step either a representative face, or a per-corner list of
donor faces (used for the per-loop interpolation of §5.2, whose first entry
doubles as the block donor), or **nothing**. When it hands nothing, no block is
copied and no per-loop interpolation runs: the face is minted **template-less**
and reads the **layer defaults** for every per-face layer, material slot `0`
included. Stage 2 still applies on top (§6.6), so:

```
    donor supplied?         material < 0                  material >= 0
    ---------------------   ---------------------------   ---------------------------
    yes (stage 1 runs)      donor's whole block           donor's whole block,
                            (slot = donor's slot)         slot overwritten = material
    no  (stage 1 skipped)   layer defaults                layer defaults,
                            (slot = 0)                    slot overwritten = material
```

Note the bottom-left cell: **slot `0` is reachable as a *default*, not as an
inherit.** On a mesh where no original face uses slot `0`, a slot-`0` output face
is the unambiguous fingerprint of a template-less mint — and is exactly what a
parity check should look for, because a "helpful" implementation that finds a
plausible adjacent donor anyway will produce a *non*-default block here and fail.

**Where it fires — and the strengthening worth stating loudly.** On **any input
whose beveled corners have walkable face fans** — which is every manifold input,
**boundary corners included** — the **[V-CUT] cutoff vmesh fill of §8.3** is the
**only** template-less site in the whole operator. Every other new-face site
resolves a representative: the beveled clause of §6.6.1's primitive is guaranteed
its arriving face by the manifold-beveled-edge invariant stated there, and the
unbeveled clause has its fallback chain. So "template-less" and "CUTOFF" are
interchangeable on well-formed input, and an implementation may treat a missing
donor anywhere else as a bug in its own fan walk.

The single residual route into a template-less mint elsewhere is the **fan-broken
non-manifold corner** of §6.6.1: where the corner's fan cannot be walked as one
chain, a beveled edge heading a restarted run has no arriving face, its boundvert
yields no representative, and a fill fed from it is minted template-less by the
same mechanism. That is a degenerate-input corner, not a fill kind — and note that
it is **not** the mesh boundary, which resolves normally.

**Why "single", given that §6.6.1 also describes a wire leg starving the
unbeveled clause — and the scope that qualifier carries.** A wire leg does starve
the *positional* primitive, but for a **ring-spanning** fill it never reaches this
mint: a wire leg is a condition-(1) seam unconditionally (§6.6.1.4), so those
fills take the tie-break instead, and on the `legs = all_legs(v)` arm — an edge
bevel with a single beveled leg at `v`, **or** a vertex bevel at odd `segments` —
that returns a donor whenever the corner has any faced leg. The wire route bottoms
out only at the **full wire star** of §6.2.1, where no incident face exists to
donate from at all — a vacuous case rather than a second live route.

Two scopes are therefore doing work in "single residual route", and both are
load-bearing (§6.6.1's box sources them):

- *Single route on an input with faces at the corner* — the full wire star is the
  vacuous escape.
- *Single route among the **ring-spanning** fills.* The tie-break override does
  not reach the `segments ≥ 2` **per-sector** faces, which read the positional
  primitive un-overridden, so a starved boundvert is not pre-empted there. That
  does not make it a second *documented* route: the positional primitive is
  under-defined at a boundvert whose only leg is face-less, so the
  wire-plus-faces corner at `segments ≥ 2` is unspecified and out of A/B scope
  rather than a template-less mint this section should claim.

Both of the cutoff fill's face kinds (§8.3.2) are affected:

- every **cut face** — the flat fold-down polygon of each sector, one per
  boundvert; and
- the **bottom face** over the corner ring, when the 3-way collapse (§8.3.4)
  does not remove it.

Both are minted with no donor: default per-face block, slot `0` unless
`material >= 0` stamps it. This is *not* because no adjacent original face
exists — the junction's originals are right there, and the ADJ fill (§8.5) at the
very same junction, at both parities of `segments`, finds and uses them
correctly. It is because the cutoff fill simply does not pass one. Read it as a
**quirk of the reference operator that parity requires you to reproduce**, not as
a principled statement that a cut face has no natural material; if a future
Blender version starts supplying a donor there, this exception disappears and
§6.6.1 becomes uniform again.

Every other new-face site named in this guide *does* supply a donor and *is*
covered by §6.6.1: the vertex cap (§5), the edge strip (§7.1) and its
multi-segment profile-strip generalisation (§8.2.2 / §8.3.0), the terminal fills —
fanned or whole (§7.5 / §8.3.0.1 / §8.3.0.2) — the single-segment junction patch
(§7.6.3), the multi-segment ADJ vmesh fill (§8.5) at even and odd `segments`
alike, the odd-`segments` centre n-gon (§8.5), and both miter fills — the
inner-miter ring (§8.9.3) and the outer-miter `PATCH` / `ARC` closures (§8.9.2 /
§8.9.5.3). The fan triangles a poly fill is split
into inherit through the split (the parent poly's block propagates to both
children, [`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §8), so
they need no donor of their own.

### 6.6.1.4 The interpolation-seam override — when the donor is chosen by tie-break

§6.6.1 selects donors positionally (`prev_face` of an edge or of a boundvert).
There is **one situation where the operator abandons the positional rule** and
picks the donor by an explicit, fully deterministic **tie-break** among the
candidate faces instead: when the geometry it is filling straddles an
**interpolation seam**.

**What an interpolation seam is — and what it is not.** It is *not* the seam
*flag* of §6.7 (`mark_seam`'s bit). An **incident edge** of the corner is an
interpolation seam when either of two independent conditions holds:

1. **The corner's fan walk resolved no arriving face, or no departing face, for
   it.** This is the precise condition, and it is worth stating in exactly those
   terms rather than as "has fewer than two faces": the test reads the *fan's* two
   flanking-face slots for the leg (§6.6.1's `prev_face` / `next_face`), and fires
   when either is empty. It is a seam **unconditionally** then — purely
   topological, with no reference to any customdata layer whatsoever, firing on the
   plainest untextured mesh. Which legs satisfy it:
   - **Every mesh-boundary leg.** Always. The open fan's two end legs each have one
     empty side. This is the clause the untextured boundary pins rest on (§6.6.1.2,
     §6.6.2, §9).
   - **Legs at a fan-broken corner** — a non-manifold vertex whose fan walk restarts
     (§6.6.1). The leg heading a restarted run has no fan-predecessor, so its
     arriving side is empty.
   - **Wire legs**, in **vertex** bevel only. A *wire leg* is an incident edge
     carrying **no** faces at all (radial-0) — a bare spoke, not a boundary edge,
     which has one. Vertex mode keeps wire spokes in the disk and mints a boundvert
     for each (§7.2.1, §6.6.1's fallback discussion), so a wire leg is present at
     the corner with **both** flanking slots empty and is a seam a fortiori. In
     **edge** mode a wire is not in the disk and never mints a boundvert, so it
     cannot make the corner seam-carrying at all (§8.3.0.4).
   - **Not** a merely non-manifold *edge*. An edge with three or more faces does
     not "miss" a face; if the fan walk assigned it both an arriving and a departing
     face, this clause does **not** fire and the test falls through to condition (2).
   - **Not** an **inconsistently wound** flank pair. The fan's slot-filling is
     winding-independent, exactly as the edge's own radial slots are (§7.8.5); the
     two sites do **not** disagree on this axis. See the box immediately below,
     which settles it — this used to be the guide's most tempting wrong inference.

   **Condition (1) is winding-blind — the fan's slots and the edge's slots agree.**
   Both stages that fill a leg's two flanking-face slots ask only *incidence*
   questions, never *direction* ones:

   - **Ordering the corner's legs.** The cyclic leg order is grown one leg at a
     time by asking, of the leg just placed, "which not-yet-placed leg of this
     corner shares a face with it, meeting it at this corner?" — answered by
     walking each face's corner cycle and taking the *other* corner-edge of the
     loop sitting at the beveled vertex. That step reads the loop in whichever
     direction the face happens to be wound; both windings answer.
   - **Assigning a face to each gap.** For each adjacent pair of legs, the gap
     between them takes a face that carries **consecutive corners on both legs** —
     again a pure adjacency test. Where more than one face qualifies (a
     non-manifold gap), one whose corner is *anchored at the beveled vertex* is
     preferred. That is a **preference among candidates**, not a filter: it can
     change *which* face lands in the slot, never whether the slot is filled.

   So a radial-2 edge whose two flanks are wound **inconsistently** still resolves
   a face into both of its endpoints' fan slots, and condition (1) does not fire on
   it at the **corner** level any more than it does at the **edge** level. A leg is
   a condition-(1) seam only when the gap beside it genuinely holds **no face**: a
   mesh-boundary gap, the gap at which a fan-broken corner's walk restarts, or a
   wire leg (vertex mode only) — the three affirmative bullets above, in list
   order.

   The mis-implementation this rules out: resolving a leg's arriving / departing
   face by *winding* (take the flank whose loop runs out of the vertex along the
   leg, and the flank whose loop runs into it) reports an **empty** slot at one
   endpoint of an inconsistently wound radial-2 edge — because both flanks present
   the same-direction loop there — and so mis-files that leg as a condition-(1)
   seam. That routes the corner's ring-spanning fills through the tie-break on a
   mesh the reference leaves positional, and it does so on an **untextured**
   fixture, where condition (2)'s zero-loop-layer short-circuit would otherwise
   guarantee "not a seam".
2. **Its two flanking faces disagree on a *blendable* loop layer.** ("Blendable"
   is a strictly narrower class than "interpolable" — the 32-bit integer and
   boolean loop layers *are* interpolable
   ([`../BMESH.md`](../../BMESH.md) §10.1.4) yet are **not** consulted here.
   §6.6.1.4.0(a) gives the closed list.) This test
   short-circuits to "contiguous" — *not a seam* — the moment the mesh has **zero
   loop layers**, before any topology is examined. That short-circuit is why
   condition (1) is the only one that can fire on an untextured mesh. When at least
   one loop layer exists, the edge must first present **exactly two loops in
   consistent winding** (one per flanking face, running in opposite directions
   along the edge); an edge that fails that pairing — a **fan-resolved non-manifold
   edge** with three or more loops, or a pair of flanking faces wound
   inconsistently — is a **seam** on that ground alone, whatever its layer values.
   Otherwise, compare at *both* endpoints of the edge the two faces' loop values on
   every **blendable** per-loop layer. Any disagreement makes the edge a seam. The
   archetype is an edge on a **UV-island boundary**. Which layers count as
   blendable, and what "disagreement" means numerically, are both narrower and more
   forgiving than they look — see §6.6.1.4.0, which settles them.

   The corollary an implementor must not miss: **a fan-resolved non-manifold edge
   is a seam iff the mesh has at least one loop layer.** On a zero-loop-layer mesh
   it is *not* a seam — condition (2) never looks at it, and condition (1) does not
   fire on it.

Consequences worth internalising, because two of them invert the naive reading:

- **"No UVs ⇒ no seams" is false.** Condition (1) means **every corner that
  touches the mesh boundary is seamed** on *any* mesh. So any ring-spanning fill
  at a boundary corner — the open-fan **cap** of a vertex bevel (§6.2), or the
  **terminal fill** of an edge bevel at a boundary endpoint (§7.5) — takes the
  tie-break, not the positional donor, on the plainest untextured fixture there
  is. It is only the **fully interior, loop-contiguous** corner that stays
  positional.

  **But mind which corners actually mint a ring-spanning fill**, or you will
  reach for a fixture that cannot exhibit the rule (both of the obvious ones are
  dead):

  - The operator bevels only **manifold** edges (§1.2, §2.1), so *beveling a
    boundary edge* is a no-op. The live edge-bevel arm is an **interior** edge
    with a **boundary endpoint**.
  - A boundary endpoint with only **two** incident faces is a **valence-3**
    terminal, and it mints **no fill face at all** — so there is no ring-spanning
    donor to observe there. The authority is the **boundvert-count discriminant**
    of §8.3.0.2.2: a terminal's boundvert count is `n − 1` for face-bearing
    valence `n` (§7.2.1), and **2 boundverts ⇒ no fill**. Do **not** reach for
    §7.1 item 3 / §7.5's `n = 3` bullet to justify this — those describe the
    *interior* (closed-fan) valence-3 terminal, where a genuine **third** face,
    neither `fL` nor `fR`, absorbs the corner. At a **boundary** valence-3
    terminal **there is no third face**: the endpoint's two faces *are* `E`'s two
    flanking faces, and the faceless gap sits directly behind `E`
    (§8.3.0.2.2 point 2, §7.7.3's first consequence bullet). Nothing absorbs
    anything and no face is rebuilt with a corner run; the strip's far rung
    `start–end` closes the corner by itself and becomes a new radial-1 **boundary**
    edge (§8.3.0.2.2 point 3). The **boundary endpoint** of an open two-quad
    plane's shared edge is exactly such a corner, and so is the **boundary
    endpoint** of a quad grid's interior edge. They exercise the seam rule **not
    at all** in edge mode. (Scope that to the *boundary* endpoint only: a 3×3
    grid's interior edges also have **interior valence-4** endpoints, which do
    mint a fill — but those are seam-free interior corners, so their donor is the
    positional one, not the tie-break.)

  What does exercise it in **edge** mode is a boundary corner with **three or
  more incident faces** (face-bearing valence ≥ 4) — an **open fan's apex** —
  with one of its *interior* spokes beveled. And in **vertex** mode the cap
  exists from valence 3 up, so a boundary corner *is* a live arm there — but name
  the corner precisely, because the obvious one is dead. An open two-quad plane
  has **six** boundary vertices; **four** of them are **valence 2** and take
  **no cap** at all (§2.3 — the trap §9 flags explicitly). The live corners are
  the **two endpoints of the shared edge**: three spokes, two faces, an open fan
  that *is* capped (§6.2).
- **A corner is seamed if *any* of its incident edges is** — beveled or not. A
  single seamed leg at a junction routes **all** of that corner's ring-spanning
  fills through the tie-break.
- **A vertex-level check exists too, but only for odd-`segments` vertex bevel.**
  There the corner is *additionally* declared seamed when the loops around the
  vertex disagree on a **blendable** layer (§6.6.1.4.0(a)) even though no single edge does (a
  discontinuity that only shows up as a fan-wide inconsistency). Edge bevel does
  not run this check.

  **This check is guarded, and the guard makes it inert as a donor-routing
  rule.** It can only *add* a seam to a corner where no incident edge has already
  registered a condition-(1) or per-edge condition-(2) seam — so it runs only on
  corners the edge-level tests already left contiguous, purely to ask whether the
  fan as a whole is still consistent. On a connected manifold fan it can never
  flip such a corner: if every edge-adjacent loop pair agrees, the whole ring is
  equal by transitivity, so any fan-wide disagreement must force at least one
  adjacent pair to disagree — and that pair is a per-edge condition-(2) seam that
  trips the guard first. An **open / boundary fan** — an apex on a radial-1
  **boundary** edge, the live vertex-mode arm — folds into this same branch: read
  as a *chain* rather than a closed ring, its transitivity argument is identical,
  so a fan-wide disagreement still forces some adjacent interior loop-pair to
  disagree and mints a per-edge condition-(2) seam. And independently — even
  before that chain argument is invoked — a boundary-touching apex is already a
  condition-(1) seam (the boundary-seam rule above, ~condition (1)), so the guard
  never sees such a corner as contiguous in the first place and the fan-wide check
  is inert there on that ground alone. A fan that is *connected* but non-manifold at an **edge**
  — a fan-resolved edge carrying **three or more loops** — is the same story from
  the other side: it never reaches the transitivity step as a clean manifold fan,
  but that fan-resolved edge is itself a per-edge condition-(2) seam (§6.6.1.4
  condition (2)), because a loop layer is present by this check's own precondition
  (odd-`segments` vertex bevel with a blendable layer), and a fan-resolved edge of
  three-plus loops is a seam on that ground alone. The only ring that can disagree
  with *no* per-edge condition-(2) seam is a non-manifold pinch (two fans sharing
  only the apex), whose walk necessarily crosses the fan-broken gap between the two
  fans — and that gap is itself a condition-(1) seam. So there is no observable *fan-wide-only* seam: every corner
  this check would mark is already seam-carrying by an edge-level condition, and
  interpolation-donor parity needs no separate fan-wide seam handling.
- The **edge-level** form of the test — is *this* beveled edge a seam — is what the
  strip's centre quad (§8.2.2) and the [V-ADJ] centre column (§8.5) key on, as
  opposed to the corner-level "any incident edge" form used by the ring-spanning
  fills.

**The candidate set.** The tie-break does not range over "the corner's incident
faces" directly — *as a construction*. (Read that as a statement about the
mechanism only: the corollary below shows that on the `legs = all_legs(v)` arm
the construction cannot actually *hide* a face, so the outcome **is** a minimum
over the incident faces. The mechanism and the outcome differ only when two or
more legs are beveled.) For a **ring-spanning** fill at corner `v` the set is
built like this, and the construction is part of the rule:

```rust
// Which legs contribute a candidate:
//   - edge bevel with >1 beveled leg at this corner: only the beveled legs
//   - edge bevel with exactly one beveled leg, or vertex bevel at odd
//     `segments`: every incident leg
let legs = if beveled_leg_count(v) == 1 || (affect == VERTICES && segments.is_odd()) {
    all_legs(v)
} else {
    beveled_legs(v)
};

let mut candidates = Vec::new();
for leg in legs {
    // Each leg first reduces its own two flanking faces to one, by the very
    // same tie-break: this is where `prev_face` stops being privileged.
    if let Some(winner) = tie_break(&[prev_face(leg), next_face(leg)]) {
        if !candidates.contains(&winner) && !boundary_projects_flat(v, winner) {
            candidates.push(winner);
        }
    }
}
tie_break(&candidates)          // second application: the donor
```

Two details in there matter. `boundary_projects_flat(v, face)` drops a candidate on
which the corner's boundary has almost no area. It reads positions and no UVs:

1. Move each of the corner's boundary points onto the nearer of `face`'s two edges at
   `v`, by squared distance to the segment. A point that counts as inside `face`
   (§5.2.1.1.1 (ii) and (iii)) stays where it is. On equal distances take the **first**
   edge in `face`'s winding order. The weight snap of §5.2.1.1.1 (i) takes the second.
2. Project the points with `face_frame` of `face`'s stored normal
   ([`../BMESH.md`](../../BMESH.md) §10.1.1).
3. Drop the candidate if the area of the polygon they make, in ring order, is less than
   `1e-4`. The area is absolute, not relative to the face.

The filter is applied
**only when a float2 loop layer is present** (the type gate of §6.6.1.4.0(a)), and if it eliminates *every* candidate
the first per-leg winner is used regardless. And `tie_break` is applied **twice**:
once per leg to pick between its two flanking faces, once over the survivors.

For the **strip's centre quad** and the **[V-ADJ] centre column** the candidate set
is just the two faces the fill sits between — the beveled edge's two flanking
faces, and the sector's own and next boundvert's reps, respectively — and
`tie_break` is applied once.

**The tie-break itself.** Compare candidates on the following keys, in order, and
keep the smallest; the first key that separates them wins. Nulls are not
candidates.

1. **Lowest interpolation-layer component id** (§6.6.1.4.1). **This key exists
   only when the mesh carries at least one loop layer of the 2-float type** —
   the type gate of §6.6.1.4.0(a), decided by the layer's **type alone**, *not*
   its name, role, or run-time contents — ***and* `segments` is odd.** In every
   other configuration — no float2 loop layer, or an even segment count — it is
   a constant and **ties for every candidate**.

   Note the corollary, and note precisely how far it reaches: what the float2
   gate decides is whether the partition is **built at all**, keyed on the mesh's
   *layer inventory*; it does **not** decide which layers the partition's edges
   are read from — those are the full blendable set (§6.6.1.4.1). So a
   *colour-only* discontinuity marks the edge a seam (the override fires) either
   way, but:
   - on a mesh carrying **no float2 loop layer at all**, no partition is built,
     so key 1 ties and the pick falls through to keys 2–4;
   - on a mesh that **does** carry a float2 loop layer, the partition is armed
     and its edges see the colour discontinuity, so the colour-only
     discontinuity **does** split components and key 1 is **live**.

   "Colour-only ⇒ key 1 tied" is therefore a statement about *float2-free
   meshes*, not about colour.
2. **Selected beats unselected.** This reads the candidate face's **own selection
   header flag** — the bit a fixture sets with `with_face_select` — not
   membership in the operator's input geometry. On an unselected-everything
   fixture it ties.
3. **Lowest material slot.** Note the direction: at a material-straddling seam the
   *smaller* slot number donates.
4. **Lowest bounding-box-centre z**, then **lowest x**, then **lowest y** — the
   geometric last resort. (Bounding-box centre = the midpoint of the face's
   axis-aligned extent, not the area centroid.)

If every key ties, the **first candidate in the order the set was built** wins;
that order is the corner's leg order, so a total tie re-introduces the fan anchor.
Faces with coincident bounding-box centres are the only way to reach it, so in
practice the tie-break is total.

**Corollary — on an untextured, unselected mesh the ring-spanning donor is
`argmin(material slot)` over the corner's INCIDENT faces.** This is the
observable form of the rule, and it is the one a parity check should hold the
implementation to. It follows from three facts, each of which has to be named or
the collapse looks like a coincidence:

1. **`legs = all_legs(v)`** on the arm that matters — an edge bevel with exactly
   one beveled leg at `v` (the terminal case), or a vertex bevel at odd
   `segments` (the cap case). So **every** incident face of `v` flanks at least
   one *considered* leg, and no incident face is excluded a priori.
2. **`tie_break` is a total order** (previous paragraph). So the per-leg reduce
   is a genuine **minimum** of the leg's two flanking faces, not an arbitrary
   pick — the smaller of the pair always survives it.
3. **An empty side is not a candidate.** At a fan-end leg — every mesh-boundary
   leg — one of `prev_face` / `next_face` resolves nothing, so the single face
   there wins its leg's reduce **unopposed**. An end face of an open fan is
   therefore never eliminated by the leg it is alone on.

Put together: the **globally minimal** incident face enters at least one reduce
(by 1) and wins every reduce it enters (by 2) — so it always reaches the second
pass, and being minimal it wins that too. Fact 3 is what keeps the *other* faces
honest: at an open fan the two **end** faces are candidates unconditionally, so
the minimum is being taken over a set that genuinely spans the fan rather than
one thinned by a missing-face artefact. With **no float2 loop layer** key 1 is
inert (§6.6.1.4.1) and
`boundary_projects_flat` never runs; on an **unselected** fixture key 2 ties. The
pick therefore reduces to **key 3, the lowest material slot**, over the *whole*
incident-face set:

> **donor(ring-spanning fill at `v`) = the incident face of `v` with the lowest
> material slot** — **including a face that does not flank the beveled spoke at
> all.**

Measured against the reference operator on an open fan of three faces about a
boundary apex (slots **1 / 5 / 3** in fan order), edge-beveling one *interior*
spoke: the terminal fill inherits **slot 1** — an *end* face of the fan, which is
not one of the beveled spoke's two flanking faces. A positional rule (`prev_face`
of the ring's first boundvert) cannot produce that, and no rule that only looks
at the beveled edge's own two faces can either.

**Where the collapse stops.** It is specific to the `legs = all_legs(v)` arm.
When an edge bevel has **two or more beveled legs** at `v`, `legs =
beveled_legs(v)`, and a face flanking no beveled leg is genuinely excluded — the
donor is then the minimum over the *beveled legs'* flanking faces, which can be a
strictly larger slot than the corner's global minimum.

#### 6.6.1.4.0 Condition (2) in detail — which layers are read, and how values are compared

Condition (2) has two free parameters that the prose above deliberately leaves to
this section, because both are counter-intuitive and an implementor who guesses
gets them wrong in *opposite* directions: the **set of layers** consulted is
narrower than "float-valued", and the **comparison** is far more forgiving than
exact.

**(a) Which loop layers are consulted — the blendable set.**

> **Read *and* write, where the caller writes.** This section is phrased as a
> *read* scope because condition (2) only ever reads. The set itself is not
> read-only: callers that both consult and modify loop layers — the corner
> merge of [`INSET.md`](../INSET.md) §6.3 is the case in point — bound their
> **writes** by the same list, leaving every non-member layer untouched. See
> [`INSET.md`](../INSET.md) §6.3.0. Do not read "consulted" as licensing a
> whole-block write once the set has approved the operation.

**The normative statement is a closed list keyed on layer type.** A loop layer
participates in condition (2) if and only if its *type* is one of the four
**blendable** kinds below; every other loop-layer type is skipped entirely and its
values are never read here. Membership is a property of the *type*, not of the
layer's name, role, or run-time contents — and it is **not** the same as "carries
floats".

| Kind | Blendable? |
|---|---|
| UV — a 2-component float layer | **yes** |
| RGBA colour, 4 floats | **yes** |
| RGBA colour, 4 bytes | **yes** |
| Original-space loop coordinate (a 2-float auxiliary) | **yes** |
| Scalar float | no |
| 3-component float vector | no |
| 32-bit integer, 8-bit integer, boolean, string | no |

*Why those four and not others — an explanatory aside, not the rule.* The list is
not arbitrary: the kinds on it are exactly those whose type carries a full
arithmetic vocabulary — its own equality predicate, an accumulate, a scale by a
scalar, and the pair of bounds primitives that seed and extend a running min/max.
A kind short of any one of those is off the list. That story is useful for
remembering the boundary, but **implement the list, not the story**: a crate whose
types happen to supply a different vocabulary will derive a different set.

**Two nested terms, kept straight.** The containment is two-tier and strict —
*interpolable* ⊋ *blendable* — and there is no third predicate hiding between
them:

- **Interpolable** ([`../BMESH.md`](../../BMESH.md) §10.1.4) — the widest: any layer
  type customdata knows how to interpolate at all. Includes the **32-bit** integer
  and boolean layers (as [`INSET.md`](../INSET.md) §6.3 notes in passing). It does
  **not** extend to the rest of the integer family: the 8-bit integer layer and
  the integer-vector types define no interpolation at all, and §10.1.4 names
  guessing the policy per-family as a divergence mechanism in its own right.
- **Blendable** (here) — strictly narrower: the four-row closed list above. This
  is the **same class** [`INSET.md`](../INSET.md) §6.3 calls a **math layer** and
  gates `use_interpolate`'s corner merge on. Same list, same five-part vocabulary
  test. INSET's *phrasing* there ("supports pairwise add and scalar multiply") is
  a loose gloss on that test — read literally on its own it would admit a scalar
  or 3-vector float layer, which neither gate does — but INSET's worked examples
  (UVs, colours) and its integer / boolean exclusions name exactly this set. Do
  not build two predicates: implement the list once and use it for both.

The genuine contrast to hold onto is therefore against *interpolable* only: a
32-bit integer or boolean loop layer **is** interpolable but is **not** blendable,
so it is read by neither condition (2) here nor INSET §6.3's merge gate.

Read the two halves of the blendable table together, because each is surprising on
its own:

- **A float-valued layer is not automatically consulted.** A *scalar* float loop
  layer and a *3-vector* float loop layer are both skipped. The 3-vector case is
  the sharpest: it does supply a scale and an accumulate, but not its own
  equality nor the bounds pair, so it falls out of the set. "Float ⇒ consulted"
  is therefore false, and an implementation that consults every float layer will
  seam edges the reference calls contiguous.
- **Integer and boolean loop layers are not consulted either** — in the negative
  direction this settles the question outright. A discontinuous boolean loop
  layer, or a discontinuous **32-bit** integer loop layer — the two that *are*
  interpolable, so the two an "interpolable ⇒ consulted" reading would wrongly
  admit — does **not** make an edge an interpolation seam, no matter how large
  the disagreement. Neither does a
  discontinuous scalar float layer. An implementation that decides membership
  from "does this layer's type define *some* blend rule" will admit all three
  families (the 32-bit integer layer blends and rounds, booleans blend by
  disjunction) and again over-seam.

The safe reading, then, is a **closed list keyed on layer type**, not a predicate
computed from the crate's own interpolation policy. Two texture-space kinds (UV,
original-space) and two colour kinds; nothing else.

**The float2-layer gate — a narrower *type* test, not a role test.**
Two places elsewhere in §6.6.1.4 arm a behaviour on a layer-inventory condition:
the `boundary_projects_flat` candidate filter, and the component-id key 1 with its
whole partition (§6.6.1.4.1). That gate is **not** blendability. It is satisfied
by exactly **one** row of the table above:

| Kind | Blendable (condition 2) | Arms the float2-layer gate |
|---|---|---|
| The **2-float loop layer type** (the UV layer type) | yes | **yes** |
| RGBA colour, 4 floats | yes | no |
| RGBA colour, 4 bytes | yes | no |
| Original-space loop coordinate (a *distinct* type holding two floats) | yes | no |
| everything else | no | no |

So the gate is "the mesh carries at least one loop layer of the **2-float
type**". Like blendability, this is decided by the layer's **type alone** — the
normative sentence at the top of this subsection applies unchanged: *not* the
layer's name, role, or run-time contents. In particular the gate is **not** "is
this layer used as a UV map": a float2 loop layer named or roled as anything at
all arms it, and an implementation that gates on a *UV role* will silently fail
to arm on such a layer. The original-space auxiliary does **not** arm the gate
— not because it fails some "2-float-ness" test, which it would pass, but
because it is a **different layer type** that merely happens to store two
floats. That distinct-type exclusion is the whole content of the disambiguation;
there is no role predicate anywhere in it.

Note what the gate is *keyed on*: the mesh's **layer inventory**, not the layer
that carried a given discontinuity. It switches key 1's partition and
`boundary_projects_flat` on or off wholesale; once on, the partition's own edges are
read from the **full blendable set** (§6.6.1.4.1), colours included. So the
correct scoping of key 1's corollary is: a *colour-only* discontinuity seams the
edge (condition 2 fires) and leaves key 1 tied **only on a mesh with no float2
loop layer at all**, where the partition is never built and
`boundary_projects_flat` never runs. Add a float2 layer anywhere on that mesh and
both arm — the colour discontinuity then splits components and key 1 goes live,
even though no float2 value disagrees anywhere.

**A trap in the interaction with the zero-layer short-circuit.** Condition (2)'s
opening short-circuit — "no loop layers at all ⇒ contiguous" — counts **every**
loop layer, blendable or not. So a mesh carrying only a *non-blendable* loop
layer (an integer flag, say) does **not** take the short-circuit: the winding /
pairing precondition still runs, and a fan-resolved non-manifold edge or an
inconsistently wound flank pair on such a mesh **is** a seam, even though not one
layer value is ever read. The corollary stated earlier — "a fan-resolved
non-manifold edge is a seam iff the mesh has at least one loop layer" — means
*any* loop layer, and this is the case that shows the distinction has teeth.

**(b) How two values are compared — tolerant, absolute, whole-vector.**

Each blendable type brings its **own** equality predicate, and every one of them
is tolerant. The shape is uniform: form the difference vector, sum the squares of
its components, and call the two values equal when that sum is **strictly below a
fixed constant**. Three properties follow, and all three matter:

- **Absolute, not relative.** The constant does not scale with the magnitude of
  the values. UVs at `1000.0` are compared against the same threshold as UVs at
  `0.001`.
- **Whole-vector, not per-component.** The test is on the summed squared
  difference across all components at once, so a large disagreement in one
  component can be reached by accumulating small ones across several.
- **Not ulp-scaled.** The thresholds are *coarse* relative to float precision —
  they are "these two corners were painted to the same place" tolerances, not
  round-trip-noise tolerances.

The constants, expressed as the largest disagreement still counted as agreement:

| Kind | Threshold on the summed squared difference | Equivalent distance |
|---|---|---|
| UV (2 floats) | `1e-5` | ≈ `3.16e-3` |
| Original-space loop coordinate | `1e-5` | ≈ `3.16e-3` |
| RGBA colour, 4 floats | `1e-3` | ≈ `3.16e-2` |
| RGBA colour, 4 bytes | `1e-3`, components on the `0..=255` scale | effectively **exact** |

The byte-colour row is worth reading twice: because its components are compared
on the integer `0..=255` scale, a difference of even one step contributes `1` to
the sum, which already exceeds `1e-3`. The tolerance is vacuous there, and byte
colour compares exactly. Every *float*-valued blendable kind, by contrast, has a
genuinely wide tolerance band.

In original pseudocode. Note the byte-colour arm: its components are **widened**
to `f32` and compared on the raw `0..=255` scale — they are **not** normalised to
`0..=1`. That single choice is what makes the byte row's tolerance vacuous, so it
belongs in the code, not only in the prose:

```rust
/// A blendable value, in the numeric scale its own equality predicate uses.
enum Value<'a> {
    Floats(&'a [f32]),   // UV, original-space, float RGBA — as stored
    Bytes(&'a [u8]),     // byte RGBA — widened to f32 on `0..=255`, NOT /255.0
}

fn as_compared_components(v: Value<'_>) -> Vec<f32> {
    match v {
        Value::Floats(xs) => xs.to_vec(),
        Value::Bytes(bs) => bs.iter().map(|&b| b as f32).collect(),  // 0..=255
    }
}

fn values_agree(kind: BlendableKind, a: Value<'_>, b: Value<'_>) -> bool {
    let (a, b) = (as_compared_components(a), as_compared_components(b));
    let sum_sq: f32 = a.iter().zip(&b).map(|(x, y)| (x - y) * (x - y)).sum();
    sum_sq < kind.equality_threshold()          // strict `<`, one constant per kind
}
```

Had the byte arm instead normalised to `0..=1`, the same `1e-3` constant would
admit ≈8 steps of disagreement in a single component (or ≈4 in each of the four
at once, the summed-square test being whole-vector) — a materially different
operator, seaming far fewer edges. It does not; one step of difference already
contributes `1.0` to the sum and separates the values.

**Why this is observable, and in which direction an exact compare fails.** An
implementation that compares exactly (`!=` on the raw values) reports *more*
seams than the reference: it seams every edge whose two flanks were painted to
UVs `2e-3` apart **in Euclidean distance over the whole 2-vector** (summed squared
difference `4e-6 < 1e-5`), or float colours `2e-2` apart **in Euclidean distance
over the whole 4-vector** (`4e-4 < 1e-3`), both of which the reference treats as
one continuous island. Read those margins as *whole-vector distances*, not
per-component slack: a per-component gap of `2e-2` on all four colour components
sums to `1.6e-3`, which **exceeds** `1e-3` and is a genuine disagreement. Downstream that shows as the wrong **donor** — the tie-break
override fires where the reference stayed positional. On a two-face strip whose
flanks carry distinct material slots, a sub-tolerance colour discontinuity is
enough to separate the two answers, and it separates them at `segments = 1`.

**NaN.** The strict `<` against the threshold is **false** whenever the sum is
NaN, and the difference-and-square chain propagates NaN out of either operand.
So a NaN component on either side is a **disagreement** — including NaN compared
against the *bit-identical* NaN. Consequences:

- A NaN in a blendable loop layer seams **every** edge whose flanking corners
  touch it. It seams the **vertex** too — but only where the vertex-level fan-wide
  variant of the check actually runs, i.e. **odd-`segments` vertex bevel**; edge
  bevel does not run that variant at all (§6.6.1.4), so there a NaN reaches the
  corner only via its incident edges.
- The reference does not special-case this; NaN-seaming is simply what falls out
  of the arithmetic. An implementor should reproduce it rather than "fix" it.
- This is the one point where an **exact** comparison happens to reach the same
  answer as the reference, since `NaN != NaN` is likewise true. Do not read that
  coincidence as evidence the compare is exact — the tolerance question is
  settled by the table above, on ordinary finite values.

#### 6.6.1.4.1 The component id — how the faces are numbered

Key 1 is the only key that is not a local property of the candidate face, and it
is the only one that is **not an isomorphism invariant**. It must be spelled out,
because "the components are numbered" is not implementable.

The partition itself is the obvious one: two faces are in the same component when
they are joined by a chain of edges across each of which the **blendable** loop
layers agree (condition 2 of the seam test above, read as its negation). It is
computed once, for the **whole mesh**, before any bevel surgery — and **only when
a float2 loop layer exists and `segments` is odd** — where the float2-layer gate
is the one-row *type* test of §6.6.1.4.0(a), *not* any blendable layer and *not*
a UV-role test. A mesh whose only blendable layers are colours (or the
original-space auxiliary, which is a different type) does **not** arm it.
Otherwise no partition is built at all and key 1 is inert.

Note the asymmetry this creates, since it decides observable donor behaviour:
the partition's *edges* are decided by the full blendable set (a colour
discontinuity does split components), but the partition is only **computed** when
a float2 loop layer is present.

The **numbering** is where the construction order leaks in:

```rust
// Faces are visited in the mesh's face-enumeration order.
let mut component = vec![None; mesh.face_count()];
let mut next_id = 0;
for f in mesh.faces_in_enumeration_order() {
    if component[f].is_some() { continue; }
    flood_fill(f, next_id, &mut component);   // across contiguous edges only
    next_id += 1;
}
```

So **a component's id is determined by the lowest face index it contains**:
components are numbered in increasing order of their first-encountered face. Then,
if there is **more than one** component, a *partial* canonicalisation runs, whose
only purpose is to nudge the visually-topmost and -bottommost components onto the
low ids. It does not fully achieve that, and reproducing it exactly is the point,
so read these steps literally and do **not** "fix" them into the canonicalisation
they look like they were reaching for:

1. Find the mesh's **topmost** face — the face with the greatest bounding-box-centre
   z — and the **bottommost** face, by least bounding-box-centre z. Ties are broken
   by taking the first such face in enumeration order. Call their component ids
   `top` and `bot`.
2. **Swap the id of the component containing face index 0** with `top`. That is a
   swap between two component *labels*: every face labelled with face 0's component
   id takes `top`'s id and vice versa. (Face index 0 is always in component `0`,
   since the flood fill visits it first — so this step exchanges labels `0` and
   `top`.)
3. If `bot` and `top` were **not the same component**, do a second swap. First
   re-read `bot` through the first swap: if `bot` was the id `0`, the component it
   named now wears `top`'s old id, so use `top` in its place. Then **swap the id of
   the component containing face index 1** with that (possibly re-read) `bot`.

Two things to note. The swaps are keyed on the components of **face index 0** and
**face index 1** — the first two faces in enumeration order — **not** on the literal
ids `0` and `1`; step 3 in particular swaps against whatever component face index 1
happens to fall in, which need not be component `1`. And consequently the procedure
*does not* reliably end with "top = 0, bottom = 1". It is a construction-order
artefact to reproduce, not a canonical form to rely on.

**What this means for parity.** The numbering is a **construction-order
dependence of the same family as the strip's stored-endpoint order** (§6.6.1.2):
it is **reproducible by an engine that enumerates faces in the same order**, which
a fixture built by the same script on both sides does — but it is **not** an
isomorphism invariant, and two isomorphic meshes built face-by-face in different
orders can label the same partition differently and hence pick different donors.

**Why this matters for parity — the corrected picture.** Keys 2, 3 and 4 are
isomorphism invariants (a header flag, a slot number, a bounding box). Key 1 is
not. Therefore:

- **When all candidates lie in the same component of the *blendable* partition,
  the donor is a genuine isomorphism invariant** and is **hard A/B assertable**.
  Key 1 ties, and keys 2–4 decide. This covers *every* mesh with **no float2
  loop layer** (key 1 is never even computed) and *every* even-`segments` bevel.
  It does **not** follow from a single UV island alone: once a float2 layer arms
  the partition, its edges are read from the whole blendable set, so a
  *colour* discontinuity splits components even though every float2 value
  agrees. On a float2-bearing fixture the condition is "one blendable
  component", which additionally requires the colour and original-space layers
  to be **continuous or absent**.
- **When the candidates straddle two interpolation components** — which is exactly
  the UV-island-boundary fixture that a naive reading of this subsection would
  reach for to "pin the cap exactly" — the pick is only **reproducible given the
  same face-enumeration order**, not invariant. It is assertable against a
  same-order fixture and is *not* a sound isomorphism-level equality.

So §6.6.1.2's known divergence does **not** simply evaporate at a seam. What
actually happens is that the seam swaps a *fan-anchor* dependence for either **no
dependence at all** (the common case: one component among the candidates) or a
*face-enumeration-order* dependence (multi-component). The A/B-assertable pin to
reach for is therefore the **boundary-touching corner on an untextured fixture** —
seamed by condition (1), key 1 inert, donor fully invariant — and **not** a
UV-island corner.

## 6.6.2 Which faces are affected — summary

Read the two right-hand columns together: **for every donor-fed row** they are the
*same* stage-1 inherit and differ only in whether stage 2 overwrites the slot field
(§6.6). "Whole block" means every per-face layer, material slot included. **Two rows
are exactly where that framing breaks, and they are the rows to read first:**

- the **§8.3 CUTOFF** row, where **stage 1 does not run** (no donor is supplied, so
  the block is the layer defaults — §6.6.1.3); and
- the **re-stitched original** row, where **stage 2 does not run** (a survivor is
  never re-materialised, at any value of `material` — §6.6).

The donor column names the stage-1 donor where there is one; "none" means the row is
template-less. Rows marked **(anchor)** carry §6.6.1.2's known divergence: the donor
is pinned by a rule — [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin)'s ring origin, which is fully
determined and reproducible given the mesh's construction history — but that rule
reads the corner's attachment order, which is not an
isomorphism invariant. The **(anchor)** mark applies **only at a seam-free interior
corner** — a corner with an interpolation seam (which includes *any* corner touching
the mesh boundary, whose boundary legs are seams unconditionally, §6.6.1.4) routes
the donor through the tie-break instead, and that
pick is anchor-free: an isomorphism invariant when the candidates share an
interpolation component, and otherwise reproducible given the same face-enumeration
order (§6.6.1.4.1).

| New face kind | Stage-1 donor (none ⇒ template-less, §6.6.1.3) | Resulting block at `material < 0` | Resulting block at `material >= 0` |
|---|---|---|---|
| Vertex-bevel cap (§5) | rep face of the ring's first boundvert = `prev_face` of the fan's head edge (§6.6.1.1). **Which spoke heads the fan is [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin)'s vertex-bevel reduction: the spoke array's slot 0** — *not* simply the head of `v`'s stored disk cycle, since the seed moves to the last radial-1 spoke on an open fan and the array may reverse. — **(anchor)** | donor's whole block | donor's whole block, **slot only** overwritten to `material` |
| Endpoint fill / junction patch / terminal fill, fanned or whole (§7.5 / §7.6.3 / §8.3.0.1 / §8.3.0.2) | rep face of the ring's first boundvert (§6.6.1), the first boundvert being fixed by [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin) — the **edge-bevel** form, which adds the beveled-spoke scan **from the array's last slot** on top of the seed-and-orient steps. At a **terminal** (`s == 1`) the scan is trivial but the association is anchored one step differently (§7.6.1.2's scope bullet): the first boundvert is the one whose sector *closes* at the beveled edge. — **(anchor)** | donor's whole block | donor's whole block, **slot only** overwritten |
| Odd-`segments` centre n-gon (§8.5) | rep face of the ring's first boundvert (§6.6.1), fixed by [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin) as for the row above — **(anchor)** | donor's whole block | donor's whole block, **slot only** overwritten |
| Edge-strip quad (§7.1) | `prev_face(E)` at the beveled edge's stored first endpoint (§6.6.1); on a *consistently wound* flank pair only, equivalently the flanking face whose winding traverses `E` *into* that endpoint — the winding form is undefined on an inconsistently wound pair, the fan-order form is not (§6.6.1) | donor's whole block | donor's whole block, **slot only** overwritten |
| Multi-segment profile-strip faces (§8.2.2 / §8.3.0) — the `segments ≥ 2` run that generalises the strip quad | **near** flanking face (= the strip quad's donor, `prev_face(E)` at the stored first endpoint) for the quads strictly on its side of the centre line; the **far** flanking face for the quads strictly on the other side. **At odd `segments` one quad straddles the centre line** and belongs to neither half: seam-free, its donor is the **near** flanking face — the same one the `segments = 1` quad takes, *not* the far one its position past the midpoint suggests (§8.2.2, and the note under this table). At a seam it is the §6.6.1.4 tie-break winner. | donor's whole block | donor's whole block, **slot only** overwritten |
| Per-sector [V-ADJ] grid faces (§8.5), inner-miter ring (§8.9.3), outer-miter cap grid (§8.9.5.3) | **affect-mode-specific, no anchor enters:** under **edge bevel**, that sector's *own* boundvert's rep face; under **vertex bevel**, the **next** boundvert's rep face (§6.6.1). **"Own boundvert's rep" is `representative_face_of_boundvert` of the sub-patch's anchoring boundvert — resolved through whichever arm of the primitive that boundvert's edge state selects.** The **outer-miter split** replaces the reflex sector's meet-point with **two** boundverts, and they resolve **asymmetrically** (§6.6.1's miter-split bullet, §8.9.5.3): the arc *end* that **owns** the reflex sector's trailing beveled edge `g_(k+1)` takes `prev_face(g_(k+1))` = the **reflex face** (§6.6.1's own-beveled-edge arm); the arc *start*, whose own beveled edge was cleared but which keeps the **leading** flank edge `g_k` as a plain leg, takes `prev_face(g_k)` = the **non-reflex sector adjacent across `g_k`** (§6.6.1's `first_edge` arm) — *not* the reflex face. So exactly **one** of the two arc ends (the reflex-owning end) carries the reflex block; the other inherits the same neighbour block its adjacent non-reflex meet-point sub-patch does. The **inner** miter splits its narrow sector by the **same** primitive with the **same** edge ownership (§8.9.3.1): its arc *end* `B_3` likewise **owns** its trailing beveled edge — so `B_3`'s centre column takes its own rep directly, and only the edge-less arc *start* `B_1` tie-breaks. `B_3` is *not* edge-less; do not route it through the tie-break. (The junction's odd-`segments` **centre n-gon** is a *separate* face with its own donor — the **(anchor)** first-boundvert rep unless an interpolation seam routes it to the junction-wide pick; the centre-n-gon row above, and §8.9.3.1, cover it. A material-only inner-miter junction's centre polygon is the §6.6.1.2 anchor divergence, not a §6.6.1.4 tie-break.) | donor's whole block | donor's whole block, **slot only** overwritten |
| [V-ADJ] **centre column** of a sector at **odd `segments`** (`k == segments/2`, §8.5) — edge bevel only | the sector's own boundvert's rep **iff** that boundvert has a beveled edge that is *not* an interpolation seam; **otherwise** the §6.6.1.4 tie-break winner between **this** and the **next** boundvert's reps — no anchor enters either way | donor's whole block | donor's whole block, **slot only** overwritten |
| Outer-miter fill faces (§8.9.2 `PATCH` / `ARC` closures) — the flat patch strip / stand-alone arc fill in the non-grid framing, **not** the §8.9.5.3 cap grid, which is the `[V-ADJ]` grid row above | the rep face of the boundvert the miter split **produced** — i.e. of the sector the fill closes (§6.6.1) — no anchor enters | donor's whole block | donor's whole block, **slot only** overwritten |
| **§8.3 CUTOFF cut face and bottom face (§8.3.2)** | **none — template-less (§6.6.1.3); stage 1 does *not* run** | **layer defaults; slot = `0`** | **layer defaults; slot = `material`** |
| Re-stitched / re-pointed original face (§6.1/§7.1) | n/a — not newly minted; keeps its own block | **unchanged** | **unchanged** — stage 2 does **not** reach it (§6.6) |

**The interpolation-seam override, scoped per row.** §6.6.1.4's tie-break displaces
the positional donor — it never changes the stage-1/stage-2 structure, only *which*
face donates — but it does **not** apply uniformly across the rows above. Exactly:

- **Ring-spanning rows** (cap, endpoint fill / junction patch / terminal fill, fanned
  or whole, odd-`segments` centre n-gon): a seam on **any** incident edge of the corner
  re-routes the donor. This is the row family where the override is the *norm*, not
  the exception, because a boundary-touching corner is always seamed (§6.6.1.4).
- **The odd-`segments` centre quad's *seam-free* donor — the one entry above you
  cannot read off the table's halves.** At odd `segments` the quad at the centre
  line straddles it, so "its side of the centre line" names nothing. Seam-free, the
  operator hands that quad a **per-corner** interpolation list ordered
  near/near/far/far, and a face's inherited block is taken from the **first** entry
  of that list — so the block donor is the **near** flanking face, `prev_face(E)` at
  the beveled edge's stored first endpoint: exactly the `segments = 1` strip quad's
  donor. The plausible-looking alternative (it sits past the midpoint, so it takes
  the far face) is **wrong**. The near/far split in that list *is* honoured, but only
  for the quad's per-loop interpolation — not for its face block.
- **Strip rows** (§7.1 / §8.2.2), keyed on a seam on **the beveled edge itself**:
  - `segments = 1`: the single strip quad's donor is re-routed. (This is the
    odd-`segments` centre-quad rule at `mid = 0`.)
  - **even `segments`**: **no** strip face's donor changes. Each half keeps its own
    flanking face — the seam is irrelevant to the block donor on this row.
  - **odd `segments >= 3`**: only the **centre** quad's donor is re-routed. The rest
    of the run keeps its positional donor, *including* the two quads flanking the
    centre — those are re-routed for per-loop *interpolation snapping* only, which
    does not touch the face's inherited block.
- **[V-ADJ] grid rows** (including the inner-miter ring and the outer-miter cap
  grid, each of which tiles a miter-split boundvert's sector): only the
  **centre column** at odd `segments`, and only under edge bevel (its own row
  above), is re-routed to the tie-break. Every other grid face keeps its
  positional donor. **Which** miter-split boundvert hits that tie-break is
  decided by the ordinary centre-column rule (the row above / §6.6.1.4), read
  against each boundvert's own edge state: a boundvert with **no own beveled
  edge** — the outer-miter arc *start*, whose `own_beveled_edge` is cleared, **and
  equally the inner-miter arc *start*** (§8.9.3.1) — tie-breaks
  *unconditionally* at odd `segments`, no seam required; a boundvert that
  **owns** a (non-seam) beveled edge — including the outer-miter arc *end*
  which keeps `g_(k+1)`, **and the inner-miter arc *end* `B_3`**, which owns its
  trailing beveled edge just the same (§8.9.3.1) — takes its own rep **directly**
  at the centre column, exactly like a clean-junction meet-point. The inner
  arc-end is **not** edge-less; the only edge-less end of *either* miter is the
  arc *start*.
  **And "keeps its positional donor" is not "keeps the reflex face."** The
  positional donor is that sub-patch's anchoring boundvert's §6.6.1 rep, and at
  an outer miter those two reps **split**: the arc *end* (owns `g_(k+1)`)
  resolves to the **reflex face**; the arc *start* (keeps the leading edge `g_k`
  as a plain leg) resolves to the **non-reflex sector across `g_k`** — a
  *neighbour*, not the reflex face. So the reflex block reaches exactly the
  arc-*end* sub-patch's grid faces (its centre column included, since it takes
  its own rep directly); the arc-*start* sub-patch's grid faces inherit the
  neighbour block on their non-centre columns, and its centre column runs the
  tie-break on top of that neighbour rep (§6.6.1's miter-split bullet, §8.9.5.3).
- **Outer-miter, CUTOFF, survivor rows**: unaffected. (The outer-miter *cap grid*
  is a [V-ADJ] grid row above, not this "outer-miter" row — the latter names the
  §8.9.2 `PATCH` / `ARC` **closure fill** faces, §6.6.2's outer-miter row.)

An implementation that applies the tie-break to a whole multi-segment strip, or to a
whole sector's grid, diverges.

The invariants a parity check can pin:

1. **The non-slot per-face layers of a new face are `material`-independent.**
   Beveling the same input twice, once at `material = -1` and once at
   `material = k >= 0`, must yield new faces whose per-face blocks agree on every
   layer *except* the material slot. This is the single sharpest test of the
   two-stage rule; a "stamp instead of inherit" implementation fails it
   immediately. It holds for the template-less faces too — their non-slot layers
   are the *defaults* under both signs, which is still agreement on every non-slot
   layer.
2. **Every *donor-fed* new face's block is *whole* — it names exactly one original
   face.** Decorate each original face so that two independent per-face layers
   encode the same donor identity; every donor-fed new face must then agree with
   itself about which original it came from. A slot-only inherit desyncs the pair.
   **Scope this one deliberately:** the §8.3 CUTOFF cut faces and bottom face are
   *excluded*, because they name **no** original face (invariant #3, §6.6.1.3) —
   they carry the default value on both decoy layers, which is self-consistent but
   is not "exactly one original". A parity check that applies #2 universally fails
   on precisely the fixture §6.6.1.3 blesses.
3. **The template-less fills read the defaults** (§6.6.1.3). On an input where no
   original face uses slot `0`, exactly the §8.3 cut faces (and the bottom face,
   if built) come out at slot `0` with a default block under `material < 0`; every
   other new face carries a non-default one.
4. **Surviving faces are untouched at every value of `material`.**

## 6.6.3 Scope

The **two-stage value rule** of §6.6 — inherit the representative's whole block,
then overwrite the slot field iff `material >= 0` — is **universal**: it holds at
every segment count, every `vmesh_method`, every miter mode, and for every face
the bevel mints. It is not a single-segment rule and it does not need restating
per fill.

What *is* per-fill is the **donor question**: which original face (if any) each new
face names as its representative. §6.6.1 answers it from a single primitive (a
boundvert's representative face) for every new-face kind this guide mints —
single-segment and multi-segment alike; §6.6.1.3 answers it for the one fill that
names none; and §6.6.1.4 gives the one override that displaces the positional
answer. §6.6.2's table collects every answer, and is meant to be exhaustive over
the new-face kinds §5–§8 produce: if a §8 fill mints a face kind that is not a row
there, that is a gap in the table, not a licence to guess. Where a §8 fill is still
a stub, it is its *donor* that is unspecified, never the value rule.

Per-loop / per-vertex customdata interpolation across the chamfer (UVs,
vertex colours) is a separate axis (**§5.2** / §6.5.3) and is **not** the
`material` parameter — `material` is exclusively the per-face material-slot
field. The two axes share the same **donor machinery**, but they read it at
different granularity, and conflating them is a live bug:

- The shared face-construction step is handed a **donor list** — one entry per
  corner of the face being built — plus, per corner, an optional weight-snap edge
  (§5.2.1.1).
- **Per-face** (this subsection) reads **one** face out of that list: its **first**
  entry, or the §6.6.1.4 override face when one is in force. That single face is
  what §6.6.1 names, and everything in §6.6.1 / §6.6.2 is about *it*.
- **Per-vertex / per-loop** (§5.2.1) reads **corner `i`'s own entry**. At the
  ring-spanning fills the list is genuinely per-boundvert, so §6.6.1's single face
  is the right donor **only for the first corner** and the wrong one for every
  other. Reusing it for all of them collapses each corner's blend back onto the
  beveled vertex (§5.2.1 fact (b)).

The value rules differ too (per-face *copies* the donor's block; per-vertex /
per-loop *interpolate* it over the donor's corners), and the granularity differs
as above — but the *absence* of a donor is shared: at the one fill that supplies
none (§6.6.1.3) the per-face block falls back to the layer defaults while the
per-vertex block falls back to the **beveled corner's** block (§5.2.4).
