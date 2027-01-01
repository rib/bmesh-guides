# Bevel

This document describes the **bevel** operation: the "round off this edge or
this corner into a smooth, multi-faceted transition" tool. Where a sharp edge
or a pointed vertex meets the rest of the surface at an abrupt crease, bevel
replaces the crease with a strip (for an edge) or a cap (for a vertex) of new
geometry that bridges the two — at its simplest a single new chamfer, at its
richest a many-segment fillet following a custom profile curve.

Bevel is the largest and most geometry-heavy operator in the kernel. The
topological surgery (which verts, edges, and faces appear and how they are
stitched) is only half of it; the other half is a numeric **placement** problem
— solving for where each new vertex sits so that adjacent bevels meet cleanly,
profiles are evenly spaced, offsets are measured consistently, and the result
does not self-overlap. Blender solves the placement half with a dedicated
geometry solver (including a linear-algebra step for the multi-segment
intersection patches). This guide does **not** present that solver as a solver:
it works stage by stage from the constraints each placement has to satisfy, and
each section states how far its own distillation reaches. It starts from:

- the operator's purpose and its **complete parameter / slot surface** (§1), so
  the parity matrix records the full gap; and
- the **foundational single-segment vertex bevel** in enough algorithmic
  detail to implement it from this guide alone (§3–§6).

It also lifts that foundation to the **single isolated edge** under
`affect == EDGES` (§7), so the simplest edge bevel — one manifold edge, one
segment — is implementable from this guide too.

Everything beyond those two foundations — the multi-edge junction, multiple
segments, the profile curve, miters, normal/seam/material propagation — is the
subject of **§8, the multi-segment machine**, and most of it is now carried
there at the same implementable depth as §3–§7: the sub-stage map (§8.1),
multi-segment boundvert placement (§8.2), the `CUTOFF` fill (§8.3), the `ADJ`
adjacency-grid fill and its general-ring dispatch (§8.5), profile sampling
(§8.6), per-element bevel weights (§8.7), `loop_slide` (§8.8), miters (§8.9), the
`harden_normals` / `face_strength_mode` post-pass (§8.10), and vertex-mode
multi-segment routing (§8.11). `offset_type` under `affect == EDGES`, including
the per-side `offset_l` / `offset_r` values it produces, is §7.9, and
`clamp_overlap` under `affect == EDGES` is §7.10. §8.4 maps each parameter to the
section that documents it.

The single primitive at the bottom of the simplest case is ordinary
face-construction plus vertex-creation, the same kernel primitives the
constructive operators stand on
([`CREATE_VERT.md`](CREATE_VERT.md), [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8);
bevel adds no new Euler operator, it composes existing ones with a heavy
placement computation.

[![Three wires meet at v. After the cut, e0 joins A to r_0, e1 joins B to r_1 and e2 joins C to r_2. The three new endpoints form a triangle.](../assets/illustrations/bevel-wire-star-light.webp)](../assets/illustrations/bevel-wire-star-light.webp)

*This one-segment bevel replaces `v` with a triangular cap. The three
wires have equal length before the cut. A, B and C stay fixed as each
wire shortens to half its length. The heavy lines mark the three new
edges of the cap.*

<details markdown>
<summary>Text diagram</summary>

```
   a single beveled vertex of valence 3 (three incident edges), one segment

        before                              after

            * v                              A
           /|\                               |
          / | \                          e0  |          (r_0, r_1, r_2 = the new
         /  |  \                              r_0           ring verts, one per
        /   |   \                            /  \           incident edge, offset
       e0  e1   e2          -->             /    \          from v along that
      /     |     \              (r_2,r_0) / cap  \ (r_0,r_1)   edge)
     A      B      C                      /  face  \
     (the three neighbours)              r_2 ------ r_1   the three ring/chamfer
                                          |  (r_2,r_1) |    edges (r_0,r_1),
                                      e2  |            | e1  (r_1,r_2), (r_2,r_0)
                                          |            |     are the triangular
                                          C            B     cap's three sides;
                                                            each original edge
                                                            e_i now terminates
                                                            at its ring vert r_i
```

</details>

## Contents

The guide is split into the pages below. Section numbers are global across the pages, so a
citation such as `BEVEL.md §8.5.5.5(f.6)` resolves through this list.

- [1. Purpose, slots, and parameters](bevel/01-purpose-and-parameters.md)
    - [1.1 Input / output slots](bevel/01-purpose-and-parameters.md#11-input-output-slots)
    - [1.2 Parameters](bevel/01-purpose-and-parameters.md#12-parameters)
- [2. Preconditions and the structural picture](bevel/02-preconditions.md)
    - [2.1 Preconditions](bevel/02-preconditions.md#21-preconditions)
    - [2.2 The two top-level algorithms](bevel/02-preconditions.md#22-the-two-top-level-algorithms)
    - [2.3 Count delta for the foundational case](bevel/02-preconditions.md#23-count-delta-for-the-foundational-case)
- [3. The foundational case: single-segment vertex bevel](bevel/03-single-segment-vertex-bevel.md)
    - [3.1 What the operation produces](bevel/03-single-segment-vertex-bevel.md#31-what-the-operation-produces)
    - [3.2 The local frame: edges, faces, and their interleaving](bevel/03-single-segment-vertex-bevel.md#32-the-local-frame-edges-faces-and-their-interleaving)
- [4. Placing the ring verts (single segment, `OFFSET`)](bevel/04-ring-vert-placement.md)
    - [4.1 The *slide distance* is clamped to the edge length — and *where* the clamped vertex lands](bevel/04-ring-vert-placement.md#41-the-slide-distance-is-clamped-to-the-edge-length-and-where-the-clamped-vertex-lands)
    - [4.2 The cap-vertex (segment count and parity)](bevel/04-ring-vert-placement.md#42-the-cap-vertex-segment-count-and-parity)
    - [4.3 Measuring the slide from a non-`OFFSET` target (`offset_type`)](bevel/04-ring-vert-placement.md#43-measuring-the-slide-from-a-non-offset-target-offset_type)
    - [4.4 `clamp_overlap` — limiting the offset so bevels never collide](bevel/04-ring-vert-placement.md#44-clamp_overlap-limiting-the-offset-so-bevels-never-collide)
    - [4.4.1 Relationship to the §4.1 overshoot guard](bevel/04-ring-vert-placement.md#441-relationship-to-the-41-overshoot-guard)
    - [4.4.2 The vertex-bevel collision offset](bevel/04-ring-vert-placement.md#442-the-vertex-bevel-collision-offset)
    - [4.4.3 Worked example: two adjacent cube corners on a shared edge](bevel/04-ring-vert-placement.md#443-worked-example-two-adjacent-cube-corners-on-a-shared-edge)
- [5. Building the ring and the cap](bevel/05-00-ring-and-cap.md)
    - [5.1 Ring order and cap winding](bevel/05-00-ring-and-cap.md#51-ring-order-and-cap-winding)
    - [5.1.1 Removing the original vertex](bevel/05-00-ring-and-cap.md#511-removing-the-original-vertex)
- [5.2 Customdata on the new geometry](bevel/05-02-customdata.md)
    - [5.2.1 The per-vertex rule: mint from the corner, then blend from a donor face](bevel/05-02-customdata.md#521-the-per-vertex-rule-mint-from-the-corner-then-blend-from-a-donor-face)
    - [5.2.1.1 The per-corner donor list](bevel/05-02-customdata.md#5211-the-per-corner-donor-list)
    - [5.2.2 The closed form for a single-segment ring vert](bevel/05-02-customdata.md#522-the-closed-form-for-a-single-segment-ring-vert)
    - [5.2.3 The edge-bevel case: the owning edge is the *leg*, not the beveled edge](bevel/05-02-customdata.md#523-the-edge-bevel-case-the-owning-edge-is-the-leg-not-the-beveled-edge)
    - [5.2.4 Multi-segment: profile verts, patch interior, and the template-less case](bevel/05-02-customdata.md#524-multi-segment-profile-verts-patch-interior-and-the-template-less-case)
    - [5.2.4.1 The reproducible selection for the even-`segments` vertex-mode welded apex](bevel/05-02-customdata.md#5241-the-reproducible-selection-for-the-even-segments-vertex-mode-welded-apex)
    - [5.2.4.2 The chain-interior verts of the [V-ADJ] vmesh fill (vertex mode, even `segments ≥ 4`)](bevel/05-02-customdata.md#5242-the-chain-interior-verts-of-the-v-adj-vmesh-fill-vertex-mode-even-segments-4)
    - [5.2.4.3 The centre n-gon corner verts of the [V-ADJ] vmesh fill (vertex mode, odd `segments ≥ 3`)](bevel/05-02-customdata.md#5243-the-centre-n-gon-corner-verts-of-the-v-adj-vmesh-fill-vertex-mode-odd-segments-3)
    - [5.2.5 The per-loop half, and what remains scoped out](bevel/05-02-customdata.md#525-the-per-loop-half-and-what-remains-scoped-out)
    - [5.2.6 The UV-merge post-pass — reconciling per-loop values around a beveled corner](bevel/05-02-customdata.md#526-the-uv-merge-post-pass-reconciling-per-loop-values-around-a-beveled-corner)
- [6. Re-stitching the incident faces](bevel/06-00-restitching-incident-faces.md)
    - [6.1 The interior (closed-fan) case](bevel/06-00-restitching-incident-faces.md#61-the-interior-closed-fan-case)
    - [6.2 The boundary (open-fan) case — the ring still closes, and it is still capped](bevel/06-00-restitching-incident-faces.md#62-the-boundary-open-fan-case-the-ring-still-closes-and-it-is-still-capped)
    - [6.2.1 The extreme case: a corner with no faces at all (the wire star)](bevel/06-00-restitching-incident-faces.md#621-the-extreme-case-a-corner-with-no-faces-at-all-the-wire-star)
    - [6.3 Identity: the killed faces and the killed vertex](bevel/06-00-restitching-incident-faces.md#63-identity-the-killed-faces-and-the-killed-vertex)
    - [6.3.1 Order of creation and removal](bevel/06-00-restitching-incident-faces.md#631-order-of-creation-and-removal)
    - [6.4 Adjacent corners: two beveled verts sharing an edge](bevel/06-00-restitching-incident-faces.md#64-adjacent-corners-two-beveled-verts-sharing-an-edge)
    - [6.4.1 The shared edge yields two ring verts on the original edge](bevel/06-00-restitching-incident-faces.md#641-the-shared-edge-yields-two-ring-verts-on-the-original-edge)
    - [6.4.2 The clamped degenerate: collapse to a coincident pair, not a merge](bevel/06-00-restitching-incident-faces.md#642-the-clamped-degenerate-collapse-to-a-coincident-pair-not-a-merge)
    - [6.4.3 Re-stitching a face with two adjacent beveled corners](bevel/06-00-restitching-incident-faces.md#643-re-stitching-a-face-with-two-adjacent-beveled-corners)
    - [6.4.4 Cap interaction across the shared edge](bevel/06-00-restitching-incident-faces.md#644-cap-interaction-across-the-shared-edge)
    - [6.5 Per-edge customdata on the new edges (single-segment vertex bevel)](bevel/06-00-restitching-incident-faces.md#65-per-edge-customdata-on-the-new-edges-single-segment-vertex-bevel)
    - [6.5.1 The inheritance rule for chamfer / fill edges](bevel/06-00-restitching-incident-faces.md#651-the-inheritance-rule-for-chamfer-fill-edges)
    - [6.5.2 Why the rule reproduces the A/B observation](bevel/06-00-restitching-incident-faces.md#652-why-the-rule-reproduces-the-ab-observation)
    - [6.5.3 Scope](bevel/06-00-restitching-incident-faces.md#653-scope)
- [6.6 The `material` parameter — material index on the new bevel faces](bevel/06-06-material.md)
    - [6.6.1 Choosing the representative adjacent face (the stage-1 donor)](bevel/06-06-material.md#661-choosing-the-representative-adjacent-face-the-stage-1-donor)
    - [6.6.1.1 The representative face for the single-segment vertex cap](bevel/06-06-material.md#6611-the-representative-face-for-the-single-segment-vertex-cap)
    - [6.6.1.2 What the ring-spanning donors are *not* invariant to — known divergence](bevel/06-06-material.md#6612-what-the-ring-spanning-donors-are-not-invariant-to-known-divergence)
    - [6.6.1.3 Template-less mints — the fills that pass no donor at all](bevel/06-06-material.md#6613-template-less-mints-the-fills-that-pass-no-donor-at-all)
    - [6.6.1.4 The interpolation-seam override — when the donor is chosen by tie-break](bevel/06-06-material.md#6614-the-interpolation-seam-override-when-the-donor-is-chosen-by-tie-break)
    - [6.6.1.4.0 Condition (2) in detail — which layers are read, and how values are compared](bevel/06-06-material.md#66140-condition-2-in-detail-which-layers-are-read-and-how-values-are-compared)
    - [6.6.1.4.1 The component id — how the faces are numbered](bevel/06-06-material.md#66141-the-component-id-how-the-faces-are-numbered)
    - [6.6.2 Which faces are affected — summary](bevel/06-06-material.md#662-which-faces-are-affected-summary)
    - [6.6.3 Scope](bevel/06-06-material.md#663-scope)
- [6.7 The `mark_seam` / `mark_sharp` parameters — propagating the seam / sharp edge flags](bevel/06-07-00-mark-seam-sharp.md)
    - [6.7.1 Two independent mechanisms, only one of which the parameter gates](bevel/06-07-00-mark-seam-sharp.md#671-two-independent-mechanisms-only-one-of-which-the-parameter-gates)
    - [6.7.1.1 The corner-segment contiguity rule, made precise](bevel/06-07-00-mark-seam-sharp.md#6711-the-corner-segment-contiguity-rule-made-precise)
    - [6.7.2 Vertex bevel (`affect == VERTICES`): the parameter is inert](bevel/06-07-00-mark-seam-sharp.md#672-vertex-bevel-affect-vertices-the-parameter-is-inert)
    - [6.7.3 Isolated single-edge edge bevel: the parameter is inert too](bevel/06-07-00-mark-seam-sharp.md#673-isolated-single-edge-edge-bevel-the-parameter-is-inert-too)
    - [6.7.4 Multi-edge junction edge bevel: where `mark_seam` / `mark_sharp` fire](bevel/06-07-00-mark-seam-sharp.md#674-multi-edge-junction-edge-bevel-where-mark_seam-mark_sharp-fire)
- [6.7.5 The multi-segment extension: bridging as a run of profile segments](bevel/06-07-05-multi-segment-flags.md)
    - [6.7.5.1 The two edge classes a multi-segment strip introduces](bevel/06-07-05-multi-segment-flags.md#6751-the-two-edge-classes-a-multi-segment-strip-introduces)
    - [6.7.5.2 Mechanism (1) at `segments ≥ 2`: the two outer longitudinal edges, plus any corner run](bevel/06-07-05-multi-segment-flags.md#6752-mechanism-1-at-segments-2-the-two-outer-longitudinal-edges-plus-any-corner-run)
    - [6.7.5.3 Mechanism (2) at `segments ≥ 2`: bridge a gap as a profile-segment run](bevel/06-07-05-multi-segment-flags.md#6753-mechanism-2-at-segments-2-bridge-a-gap-as-a-profile-segment-run)
    - [6.7.5.4 The terminal far end and miter crossings](bevel/06-07-05-multi-segment-flags.md#6754-the-terminal-far-end-and-miter-crossings)
    - [6.7.5.5 Scope](bevel/06-07-05-multi-segment-flags.md#6755-scope)
- [7. The foundational edge bevel: one isolated single-segment edge](bevel/07-00-isolated-edge-bevel.md)
    - [7.1 What the operation produces](bevel/07-00-isolated-edge-bevel.md#71-what-the-operation-produces)
    - [7.2 Why "isolated" is the foundational restriction](bevel/07-00-isolated-edge-bevel.md#72-why-isolated-is-the-foundational-restriction)
    - [7.2.1 Which spokes count — the *face-bearing* disk valence](bevel/07-00-isolated-edge-bevel.md#721-which-spokes-count-the-face-bearing-disk-valence)
    - [7.3 Placing the four strip verts (single segment, `OFFSET`)](bevel/07-00-isolated-edge-bevel.md#73-placing-the-four-strip-verts-single-segment-offset)
    - [7.3.1 The §4.1 / §4.4 guards still apply, per side](bevel/07-00-isolated-edge-bevel.md#731-the-41-44-guards-still-apply-per-side)
    - [7.4 Worked count delta: one cube edge](bevel/07-00-isolated-edge-bevel.md#74-worked-count-delta-one-cube-edge)
- [7.5 Closing a terminal endpoint (general valence)](bevel/07-05-terminal-endpoint.md)
    - [7.5.1 Where the two terminal strip verts actually go — the leg meet](bevel/07-05-terminal-endpoint.md#751-where-the-two-terminal-strip-verts-actually-go-the-leg-meet)
    - [7.5.2 The zero-offset span clamp](bevel/07-05-terminal-endpoint.md#752-the-zero-offset-span-clamp)
    - [7.5.3 `loop_slide`, `PERCENT`, and `ABSOLUTE` at a terminal](bevel/07-05-terminal-endpoint.md#753-loop_slide-percent-and-absolute-at-a-terminal)
    - [7.5.4 The zero-length beveled edge — bevel it, and pin its boundverts to the endpoint](bevel/07-05-terminal-endpoint.md#754-the-zero-length-beveled-edge-bevel-it-and-pin-its-boundverts-to-the-endpoint)
    - [7.5.5 The two-spoke terminal](bevel/07-05-terminal-endpoint.md#755-the-two-spoke-terminal)
- [7.6 The single-segment multi-edge junction](bevel/07-06-00-multi-edge-junction.md)
    - [7.6.1 Boundverts and their interleaving in disk order](bevel/07-06-00-multi-edge-junction.md#761-boundverts-and-their-interleaving-in-disk-order)
    - [7.6.1.1 Which spokes count at a junction — the face-bearing disk, applied](bevel/07-06-00-multi-edge-junction.md#7611-which-spokes-count-at-a-junction-the-face-bearing-disk-applied)
    - [7.6.1.2 Where the ring starts — index 0, the traversal origin, and the partially-beveled junction](bevel/07-06-00-multi-edge-junction.md#7612-where-the-ring-starts-index-0-the-traversal-origin-and-the-partially-beveled-junction)
- [7.6.2 The pairwise offset-line meet-point](bevel/07-06-02-offset-line-meet.md)
- [7.6.3 The patch face and the count delta](bevel/07-06-03-patch-face-and-width.md)
    - [7.6.4 Width reconciliation around the junction](bevel/07-06-03-patch-face-and-width.md#764-width-reconciliation-around-the-junction)
    - [7.6.4.1 The unknowns are per *edge-end*, not per edge](bevel/07-06-03-patch-face-and-width.md#7641-the-unknowns-are-per-edge-end-not-per-edge)
    - [7.6.4.2 Two residual families, weighted 1.0 : 0.2](bevel/07-06-03-patch-face-and-width.md#7642-two-residual-families-weighted-10-02)
    - [7.6.4.3 The single-junction closed form (the realizable `segments = 1` case)](bevel/07-06-03-patch-face-and-width.md#7643-the-single-junction-closed-form-the-realizable-segments-1-case)
    - [7.6.4.4 Why "carry the apex offset to the terminal" overshoots by exactly 1.04×](bevel/07-06-03-patch-face-and-width.md#7644-why-carry-the-apex-offset-to-the-terminal-overshoots-by-exactly-104)
    - [7.6.4.5 The reconciliation feeds a *second* placement pass](bevel/07-06-03-patch-face-and-width.md#7645-the-reconciliation-feeds-a-second-placement-pass)
    - [7.6.4.6 Scope and the symmetric no-op](bevel/07-06-03-patch-face-and-width.md#7646-scope-and-the-symmetric-no-op)
    - [7.6.5 Endpoint valence interaction](bevel/07-06-03-patch-face-and-width.md#765-endpoint-valence-interaction)
    - [7.6.6 Reflex sectors — the base sharp junction still closes](bevel/07-06-03-patch-face-and-width.md#766-reflex-sectors-the-base-sharp-junction-still-closes)
    - [7.6.7 What the single-segment junction leaves to other sections](bevel/07-06-03-patch-face-and-width.md#767-what-the-single-segment-junction-leaves-to-other-sections)
- [7.7 Per-edge customdata on an edge bevel](bevel/07-07-edge-customdata.md)
    - [7.7.1 The edge that replaces an unbeveled leg keeps its block](bevel/07-07-edge-customdata.md#771-the-edge-that-replaces-an-unbeveled-leg-keeps-its-block)
    - [7.7.2 The beveled edge's own block: the two outer longitudinal edges](bevel/07-07-edge-customdata.md#772-the-beveled-edges-own-block-the-two-outer-longitudinal-edges)
    - [7.7.3 A rebuilt face's corner run: the winding-outgoing original](bevel/07-07-edge-customdata.md#773-a-rebuilt-faces-corner-run-the-winding-outgoing-original)
    - [7.7.4 Worked oracle — the cube](bevel/07-07-edge-customdata.md#774-worked-oracle-the-cube)
    - [7.7.5 Scope](bevel/07-07-edge-customdata.md#775-scope)
- [7.8 Inconsistently-wound flanks — the one-sided strip](bevel/07-08-inconsistently-wound-flanks.md)
    - [7.8.1 The trigger: a flank whose winding disagrees with its endpoint's orientation](bevel/07-08-inconsistently-wound-flanks.md#781-the-trigger-a-flank-whose-winding-disagrees-with-its-endpoints-orientation)
    - [7.8.2 Why the disagreeing flank collapses](bevel/07-08-inconsistently-wound-flanks.md#782-why-the-disagreeing-flank-collapses)
    - [7.8.3 The resulting topology](bevel/07-08-inconsistently-wound-flanks.md#783-the-resulting-topology)
    - [7.8.4 Interaction with `segments`](bevel/07-08-inconsistently-wound-flanks.md#784-interaction-with-segments)
    - [7.8.5 Attributes, donors, and the interpolation seam](bevel/07-08-inconsistently-wound-flanks.md#785-attributes-donors-and-the-interpolation-seam)
    - [7.8.6 Scope and what is *not* pinned](bevel/07-08-inconsistently-wound-flanks.md#786-scope-and-what-is-not-pinned)
- [7.9 `offset_type` in edge mode](bevel/07-09-edge-offset-type.md)
    - [7.9.1 The per-side offsets](bevel/07-09-edge-offset-type.md#791-the-per-side-offsets)
    - [7.9.2 `WIDTH` and `DEPTH`: the `OFFSET` placement at a per-edge offset](bevel/07-09-edge-offset-type.md#792-width-and-depth-the-offset-placement-at-a-per-edge-offset)
    - [7.9.3 `PERCENT` and `ABSOLUTE`: slides along existing edges](bevel/07-09-edge-offset-type.md#793-percent-and-absolute-slides-along-existing-edges)
    - [7.9.4 `segments ≥ 2`](bevel/07-09-edge-offset-type.md#794-segments-2)
    - [7.9.5 Scope and A/B pins](bevel/07-09-edge-offset-type.md#795-scope-and-ab-pins)
- [7.10 `clamp_overlap` in edge mode](bevel/07-10-edge-clamp-overlap.md)
    - [7.10.1 The visits](bevel/07-10-edge-clamp-overlap.md#7101-the-visits)
    - [7.10.2 Applying the limit](bevel/07-10-edge-clamp-overlap.md#7102-applying-the-limit)
    - [7.10.3 `PERCENT` and `ABSOLUTE`](bevel/07-10-edge-clamp-overlap.md#7103-percent-and-absolute)
    - [7.10.4 How the limit composes with `offset_type` and weights](bevel/07-10-edge-clamp-overlap.md#7104-how-the-limit-composes-with-offset_type-and-weights)
    - [7.10.5 Worked limits](bevel/07-10-edge-clamp-overlap.md#7105-worked-limits)
    - [7.10.6 A/B pins](bevel/07-10-edge-clamp-overlap.md#7106-ab-pins)
- [8. The multi-segment machine](bevel/08-00-multi-segment-machine.md)
    - [8.1 The multi-segment vmesh-patch machine — sub-stage map](bevel/08-00-multi-segment-machine.md#81-the-multi-segment-vmesh-patch-machine-sub-stage-map)
- [8.2 [P] Multi-segment boundvert placement](bevel/08-02-00-boundvert-placement.md)
    - [8.2.1 The ring is the §7.6 ring, unchanged](bevel/08-02-00-boundvert-placement.md#821-the-ring-is-the-76-ring-unchanged)
    - [8.2.2 What `segments ≥ 2` *does* introduce: the per-boundvert profile chain](bevel/08-02-00-boundvert-placement.md#822-what-segments-2-does-introduce-the-per-boundvert-profile-chain)
- [8.2.2.1 The profile cell and its 3-D frame](bevel/08-02-02-01-profile-cell.md)
    - [8.2.2.1.1 The [V-ADJ] boundary resample — the emitted chain is not the raw profile](bevel/08-02-02-01-profile-cell.md#82211-the-v-adj-boundary-resample-the-emitted-chain-is-not-the-raw-profile)
    - [8.2.3 The even/odd central-vertex parity (a [P]-adjacent note)](bevel/08-02-02-01-profile-cell.md#823-the-evenodd-central-vertex-parity-a-p-adjacent-note)
- [8.3 [V-CUT] Cutoff vmesh fill (`vmesh_method == CUTOFF`)](bevel/08-03-00-00-cutoff-and-strips.md)
    - [8.3.0 The multi-segment strip along each beveled edge](bevel/08-03-00-00-cutoff-and-strips.md#830-the-multi-segment-strip-along-each-beveled-edge)
    - [8.3.0.1 The valence-3 terminal far end at `segments ≥ 2`](bevel/08-03-00-00-cutoff-and-strips.md#8301-the-valence-3-terminal-far-end-at-segments-2)
- [8.3.0.2 The valence-≥4 terminal fill, pinned (the poly-fill builder: when to fan, when not to)](bevel/08-03-00-02-terminal-fill.md)
    - [8.3.0.2.1 The flat/straight profile terminal — pinned by oracle](bevel/08-03-00-02-terminal-fill.md#83021-the-flatstraight-profile-terminal-pinned-by-oracle)
    - [8.3.0.2.2 The boundary (open-fan) terminal — same ring, same fill, no special case](bevel/08-03-00-02-terminal-fill.md#83022-the-boundary-open-fan-terminal-same-ring-same-fill-no-special-case)
- [8.3.0.3 The two-boundvert ring (`n == 2` — at a junction, typically but not synonymously `s == 2`) at `segments ≥ 2` — the welded chain, and **no fill under either method**](bevel/08-03-00-03-two-boundvert-ring.md)
- [8.3.0.4 Wire spokes on a beveled vertex's disk — inert during layout, re-attached to the nearest boundvert](bevel/08-03-00-04-wire-spokes.md)
- [8.3.1 The two vertex families](bevel/08-03-01-cutoff-fill.md)
    - [8.3.2 The faces: one cut face per sector, plus one bottom face](bevel/08-03-01-cutoff-fill.md#832-the-faces-one-cut-face-per-sector-plus-one-bottom-face)
    - [8.3.3 Placing the corner verts (the "down" push)](bevel/08-03-01-cutoff-fill.md#833-placing-the-corner-verts-the-down-push)
    - [8.3.3.1 Worked example — the valence-6 closed-apex ring (the `1/sin θ` over-push trap)](bevel/08-03-01-cutoff-fill.md#8331-worked-example-the-valence-6-closed-apex-ring-the-1sin-over-push-trap)
    - [8.3.4 The 3-way collapse: when the bottom face vanishes — and when it must not](bevel/08-03-01-cutoff-fill.md#834-the-3-way-collapse-when-the-bottom-face-vanishes-and-when-it-must-not)
    - [8.3.4.1 The anti-parallel opposite-pair re-tile (the "pipe" override)](bevel/08-03-01-cutoff-fill.md#8341-the-anti-parallel-opposite-pair-re-tile-the-pipe-override)
    - [8.3.5 When cutoff is combinatorially canonical (strict A/B) — and when it isn't](bevel/08-03-01-cutoff-fill.md#835-when-cutoff-is-combinatorially-canonical-strict-ab-and-when-it-isnt)
    - [8.3.6 The [S] dependency the default-profile cutoff carries](bevel/08-03-01-cutoff-fill.md#836-the-s-dependency-the-default-profile-cutoff-carries)
- [8.4 The parameter-by-parameter coverage map](bevel/08-04-coverage-map.md)
- [8.5 [V-ADJ] Adjacency-grid vmesh fill (`vmesh_method == ADJ`) — the forced `segments = 2` 3-way case](bevel/08-05-00-adj-fill.md)
    - [8.5.1 The tri-corner special case (what makes the cube corner forced)](bevel/08-05-00-adj-fill.md#851-the-tri-corner-special-case-what-makes-the-cube-corner-forced)
    - [8.5.2 The unit-octant grid at `segments = 2`](bevel/08-05-00-adj-fill.md#852-the-unit-octant-grid-at-segments-2)
    - [8.5.3 The faces: one quad per sector, meeting at the apex](bevel/08-05-00-adj-fill.md#853-the-faces-one-quad-per-sector-meeting-at-the-apex)
    - [8.5.4 When ADJ is combinatorially canonical (strict A/B) — the cube corner is](bevel/08-05-00-adj-fill.md#854-when-adj-is-combinatorially-canonical-strict-ab-the-cube-corner-is)
- [8.5.5 The general adjacency grid — larger `segments` and non-symmetric corners](bevel/08-05-05-00-general-grid.md)
    - [8.5.5.1 The control net and refinement by subdivision](bevel/08-05-05-00-general-grid.md#8551-the-control-net-and-refinement-by-subdivision)
    - [8.5.5.2 Reaching a non-power-of-two segment count](bevel/08-05-05-00-general-grid.md#8552-reaching-a-non-power-of-two-segment-count)
    - [8.5.5.3 The superellipsoid snap](bevel/08-05-05-00-general-grid.md#8553-the-superellipsoid-snap)
    - [8.5.5.4 The even/odd centre parity at the cube corner](bevel/08-05-05-00-general-grid.md#8554-the-evenodd-centre-parity-at-the-cube-corner)
    - [8.5.5.5 The general grid — non-symmetric and general-valence corners](bevel/08-05-05-00-general-grid.md#8555-the-general-grid-non-symmetric-and-general-valence-corners)
- [8.5.5.5(d) Non-power-of-two segment counts](bevel/08-05-05-05d-non-power-of-two.md)
- [8.5.5.5(e)–(f.5) Centre parity and the profile-grid variants](bevel/08-05-05-05e-parity-and-profile-variants.md)
- [8.5.5.5(f.6) The pipe](bevel/08-05-05-05f6-pipe.md)
- [8.5.5.6 Tier-2 invariants and the A/B comparison (cube corner)](bevel/08-05-05-06-invariants-and-oracle.md)
    - [8.5.5.7 Tier-2 invariants for the general ring](bevel/08-05-05-06-invariants-and-oracle.md#8557-tier-2-invariants-for-the-general-ring)
    - [8.5.5.8 Worked oracle — the curved-profile cube corner](bevel/08-05-05-06-invariants-and-oracle.md#8558-worked-oracle-the-curved-profile-cube-corner)
- [8.6 [S] Profile sampling — the general cross-section and sampler](bevel/08-06-00-profile-sampling.md)
    - [8.6.1 The cross-section curve: the superellipse family](bevel/08-06-00-profile-sampling.md#861-the-cross-section-curve-the-superellipse-family)
    - [8.6.2 Mapping the `profile` scalar to the exponent `r`](bevel/08-06-00-profile-sampling.md#862-mapping-the-profile-scalar-to-the-exponent-r)
- [8.6.3 `profile_type` and `custom_profile`](bevel/08-06-03-00-custom-profile.md)
    - [8.6.3.1 The custom-profile evaluation model: control points → sample chain](bevel/08-06-03-00-custom-profile.md#8631-the-custom-profile-evaluation-model-control-points-sample-chain)
- [8.6.3.1(6) The custom-profile handedness rule](bevel/08-06-03-01-6-handedness.md)
- [8.6.4 The spacing rule: even chord length along the cross-section](bevel/08-06-04-spacing-and-parity.md)
    - [8.6.5 Even/odd `segments` interaction](bevel/08-06-04-spacing-and-parity.md#865-evenodd-segments-interaction)
- [8.7 [W] Per-element bevel weights — scaling the offset locally](bevel/08-07-bevel-weights.md)
    - [8.7.1 The two weight layers](bevel/08-07-bevel-weights.md#871-the-two-weight-layers)
    - [8.7.2 The `use_weights` gate, and the present-vs-absent split](bevel/08-07-bevel-weights.md#872-the-use_weights-gate-and-the-present-vs-absent-split)
    - [8.7.3 How a weight maps to the effective offset](bevel/08-07-bevel-weights.md#873-how-a-weight-maps-to-the-effective-offset)
    - [8.7.4 Value range, defaults, and clamp conventions](bevel/08-07-bevel-weights.md#874-value-range-defaults-and-clamp-conventions)
    - [8.7.5 Segment-count independence — [W] does not need the vmesh machine](bevel/08-07-bevel-weights.md#875-segment-count-independence-w-does-not-need-the-vmesh-machine)
    - [8.7.6 The driving-path requirement (and the "set every element" caveat)](bevel/08-07-bevel-weights.md#876-the-driving-path-requirement-and-the-set-every-element-caveat)
    - [8.7.7 Edge bevel, path by path](bevel/08-07-bevel-weights.md#877-edge-bevel-path-by-path)
    - [8.7.7.1 Isolated edges and terminals](bevel/08-07-bevel-weights.md#8771-isolated-edges-and-terminals)
    - [8.7.7.2 Junctions with distinct weights](bevel/08-07-bevel-weights.md#8772-junctions-with-distinct-weights)
    - [8.7.7.3 Under each `offset_type`](bevel/08-07-bevel-weights.md#8773-under-each-offset_type)
    - [8.7.7.4 `loop_slide`](bevel/08-07-bevel-weights.md#8774-loop_slide)
    - [8.7.7.5 Zero weights](bevel/08-07-bevel-weights.md#8775-zero-weights)
    - [8.7.7.6 `segments ≥ 2`](bevel/08-07-bevel-weights.md#8776-segments-2)
    - [8.7.7.7 Linearity, and where it fails](bevel/08-07-bevel-weights.md#8777-linearity-and-where-it-fails)
    - [8.7.7.8 A/B pins](bevel/08-07-bevel-weights.md#8778-ab-pins)
- [8.8 [L] `loop_slide` — sliding a boundvert onto a silhouette edge](bevel/08-08-loop-slide.md)
    - [8.8.1 The setup — what a junction sector looks like](bevel/08-08-loop-slide.md#881-the-setup-what-a-junction-sector-looks-like)
    - [8.8.2 The firing condition — which boundverts land on a leg](bevel/08-08-loop-slide.md#882-the-firing-condition-which-boundverts-land-on-a-leg)
    - [8.8.2.1 Case A — junction-sector firing (`loop_slide`-gated)](bevel/08-08-loop-slide.md#8821-case-a-junction-sector-firing-loop_slide-gated)
    - [8.8.2.2 Case B — terminal-edge strip verts (unconditional, *not* `loop_slide`-gated)](bevel/08-08-loop-slide.md#8822-case-b-terminal-edge-strip-verts-unconditional-not-loop_slide-gated)
    - [8.8.3 The slide placement — meet on the leg's line, then average](bevel/08-08-loop-slide.md#883-the-slide-placement-meet-on-the-legs-line-then-average)
    - [8.8.3.1 The slide runs *twice*, and the final apex sits on the reconciled offset](bevel/08-08-loop-slide.md#8831-the-slide-runs-twice-and-the-final-apex-sits-on-the-reconciled-offset)
    - [8.8.4 The recorded flank-sine ratio (interaction with the width pass)](bevel/08-08-loop-slide.md#884-the-recorded-flank-sine-ratio-interaction-with-the-width-pass)
    - [8.8.5 The observability regime — irregular junctions only](bevel/08-08-loop-slide.md#885-the-observability-regime-irregular-junctions-only)
    - [8.8.6 Dependency summary](bevel/08-08-loop-slide.md#886-dependency-summary)
- [8.9 [M] Miters — reshaping the corner at reflex / non-reflex junctions](bevel/08-09-00-miters.md)
    - [8.9.1 The reflex / non-reflex sector classification](bevel/08-09-00-miters.md#891-the-reflex-non-reflex-sector-classification)
- [8.9.2 The outer miter (reflex sector)](bevel/08-09-02-outer-miter.md)
    - [8.9.2.1 Multi-face reflex PATCH closure](bevel/08-09-02-outer-miter.md#8921-multi-face-reflex-patch-closure)
    - [8.9.2.2 Multi-face reflex ARC closure (even `segments`)](bevel/08-09-02-outer-miter.md#8922-multi-face-reflex-arc-closure-even-segments)
    - [8.9.2.3 Multi-face reflex ARC closure (odd `segments`)](bevel/08-09-02-outer-miter.md#8923-multi-face-reflex-arc-closure-odd-segments)
- [8.9.3 The inner miter (non-reflex sector)](bevel/08-09-03-inner-miter.md)
    - [8.9.3.1 Per-face donors at the inner miter — edge ownership, centre columns, and the centre polygon](bevel/08-09-03-inner-miter.md#8931-per-face-donors-at-the-inner-miter-edge-ownership-centre-columns-and-the-centre-polygon)
    - [8.9.3.2 The `segments = 1` miter — the patch-face cap](bevel/08-09-03-inner-miter.md#8932-the-segments-1-miter-the-patch-face-cap)
- [8.9.4 `spread`](bevel/08-09-04-spread.md)
    - [8.9.4.1 A large `spread`-to-`offset` ratio — how the miter reaches the §8.2.2.1 `2°` band](bevel/08-09-04-spread.md#8941-a-large-spread-to-offset-ratio-how-the-miter-reaches-the-8221-2-band)
- [8.9.5 The miter profile and how the fill spans it](bevel/08-09-05-00-miter-profile.md)
    - [8.9.5.1 Segments-general outer-miter arc sampling](bevel/08-09-05-00-miter-profile.md#8951-segments-general-outer-miter-arc-sampling)
    - [8.9.5.2 Flanking cross-section chains at general `segments`](bevel/08-09-05-00-miter-profile.md#8952-flanking-cross-section-chains-at-general-segments)
- [8.9.5.3 The outer-miter cap as the general valence-`(s+1)` grid](bevel/08-09-05-03-outer-miter-cap.md)
    - [8.9.5.4 `spread = 0` — the degenerate arc chord, end to end](bevel/08-09-05-03-outer-miter-cap.md#8954-spread-0-the-degenerate-arc-chord-end-to-end)
- [8.9.6 Element-count deltas](bevel/08-09-06-counts-and-scope.md)
    - [8.9.7 Interaction with [P], [V-*], [L], and [W]](bevel/08-09-06-counts-and-scope.md#897-interaction-with-p-v-l-and-w)
    - [8.9.8 Dependency and scope](bevel/08-09-06-counts-and-scope.md#898-dependency-and-scope)
- [8.10 The shading post-pass: `harden_normals` and `face_strength_mode`](bevel/08-10-shading-post-pass.md)
    - [8.10.1 `face_strength_mode` — the per-face weighted-normal strength tag](bevel/08-10-shading-post-pass.md#8101-face_strength_mode-the-per-face-weighted-normal-strength-tag)
    - [8.10.2 `harden_normals` — hardening the loop split-normals across the bevel](bevel/08-10-shading-post-pass.md#8102-harden_normals-hardening-the-loop-split-normals-across-the-bevel)
- [8.11 Vertex-mode multi-segment: ring, profile, and fill routing](bevel/08-11-vertex-multi-segment.md)
    - [8.11.1 (a) The ring is the §4 slide ring, unchanged by `segments`](bevel/08-11-vertex-multi-segment.md#8111-a-the-ring-is-the-4-slide-ring-unchanged-by-segments)
    - [8.11.2 (b) The profile is unconditionally `mid = corner vertex`, `projection_dir = 0`](bevel/08-11-vertex-multi-segment.md#8112-b-the-profile-is-unconditionally-mid-corner-vertex-projection_dir-0)
    - [8.11.3 (c) Vertex mode is always the [V-ADJ] adjacency grid](bevel/08-11-vertex-multi-segment.md#8113-vertex-mode-is-always-the-v-adj-adjacency-grid)
    - [8.11.4 Stage [VV] — assembling a vertex-mode multi-segment cap](bevel/08-11-vertex-multi-segment.md#8114-stage-vv-assembling-a-vertex-mode-multi-segment-cap)
- [9. Equivalence and testing](bevel/09-equivalence-and-testing.md)
- [10. The FFI shape a future scaffold needs](bevel/10-ffi-shape.md)
- [11. Relationship to neighbouring operators](bevel/11-neighbouring-operators.md)
