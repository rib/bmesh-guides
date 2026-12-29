# RM.73 Subdivide Edges even fan

**Ready.** The illustration-reviewer passed all eleven applicable
checks and kept all 18 labels. Displacement was N/A. The doc-reviewer
confirmed that the figure and text agree at both widths.

## Reading task

Why does the fifth face stay a quad at four cuts in
[Subdivide Edges §9.5.3.1](../../operators/SUBDIVIDE_EDGES.md#9531-one-edge-quad-the-half-split-two-hub-fan)?
Compare the two heavy spokes with the pair in
[RM.72](subdivide-edges-odd-fan.md). At three cuts both leave m_2.
At four cuts they leave opposite ends of the span m_2–m_3.

The [light WebP](../../assets/illustrations/subdivide-edges-even-fan-light.webp)
and PNG measure 1440 × 2880 px. The phone preview is 780 px wide.
Both fans were checked on the built page in colour and grayscale
at 390 × 844 and 1440 × 2100 CSS px. With images hidden, the
N = 4 sketch now opens and closes independently of N = 3.
Both sketches, either one or neither can be visible. The prose
stays visible in all four states. The corner cell in §7.1.3 has
its own independent disclosure.

## Identity audit

Viewed from +Z with +Y up, F starts at the lower left. Follow
v0 → m_1 → m_2 → m_3 → m_4 → v1 → v2 → v3 → v0. Each cut
m_i lies at x = i/5 on the bottom edge. In this order L0 through
L7 leave the eight dots on r0 through r7. All eight vertices,
edges and outgoing loops survive. The rim keeps its disk anchors
and singleton radial entries. The four splits add four edges,
four faces and eight loops. Nothing is removed.

Each split takes the cut first. The new face takes the loop
from cut to hub and keeps the old head. F starts at the next
cut, following [Split Face §8.3](../../RADIAL_EDGE_STRUCTURE.md#83-split-face-make-edge-sfme).
Read the five faces from left to right.

| Face | First loop | Counterclockwise walk |
|---|---|---|
| T1 | L0 | v0 → m_1 → v3 → v0 |
| T2 | L1 | m_1 → m_2 → v3 → m_1 |
| Q | L2 | m_2 → m_3 → v2 → v3 → m_2 |
| T4 | L3 | m_3 → m_4 → v2 → m_3 |
| F | L4 | m_4 → v1 → v2 → m_4 |

Each radial walk starts on the cut-to-hub loop and visits
the reverse use before returning. The final split leaves
the reverse use of s4 on F at the right end of the fan.

| Spoke | Radial walk | Faces |
|---|---|---|
| s1, m_1–v3 | up1 → down1 → up1 | T1 → T2 → T1 |
| s2, m_2–v3 | up2 → down2 → up2 | T2 → Q → T2 |
| s3, m_3–v2 | up3 → down3 → up3 | Q → T4 → Q |
| s4, m_4–v2 | up4 → down4 → up4 | T4 → F → T4 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy base leads from m_2 to m_3. Their spokes reach opposite hubs. The empty interior shows why one quad sits between the two pairs of triangles. | Pass |
| Preserves the text diagram | The self-linked image names all four connections in its alt text. The italic caption identifies the heavy base. Text diagram opens only the original N = 4 sketch including its span annotation. With the image hidden the surrounding prose gives both hubs, the order from v0 and the uncut top edge. | Pass |
| Keeps only needed text | Before and After identify the two stages. The eight names in each panel orient the square and distinguish all four cuts. The caption explains emphasis. | Pass |
| Identifies each label's target | Six names line up below six separate base dots. Each hub name sits directly above one end of the top edge. In both views the middle names centre under their own dots. | Pass |
| Uses spatial information | The five equal rim spans stay fixed. Trace m_1 and m_2 up to v3, then m_3 and m_4 to v2. The upper panel places the short base before the four spokes appear below. | Pass |
| Shows the correct topology | The lower square has eight dots, twelve edges, four triangles and one quad. Only r2, s3, r6 and s2 trace the heavy walk m_2 → m_3 → v2 → v3 → m_2. No diagonal crosses Q. See the five walks above. | Pass |
| Explains displaced geometry | Both panels use the same plan view without an inset or displaced marks. | N/A |
| Distinguishes different relationships | In grayscale the short base and uncut top edge stay as dark as the two middle spokes. The thin outer spokes remain separate from the sides of the square. The caption identifies the outline without a key. | Pass |
| Controls overlap | In both panels m_2 and m_3 are closest at 5.5 CSS px on phone and 15 on desktop. The smallest gap from a label to its dot is 8.5 and 21 px. Hub labels clear dots by at least 10.5 and 26 px. The upper underscores clear the divider by 9.5 and 23 px. Measurements use grayscale below 128 for ink and below 235 for the divider. Spokes meet only at marked hubs. | Pass |
| Keeps identities and style consistent | **Identity.** All eight names and dots align across panels. F survives at v1. The cut indices follow rim order in both fans, in fifths here and quarters in RM.72. **Style.** The opaque fills match RM.72. Modal RGB is (203, 226, 241) for F and Q, (225, 217, 239) for T1 and T4, and (205, 230, 219) for T2. The outline identifies the middle face in both fans. | Pass |
| Fits the document | Both panels fit together at widths of 358 and 893 CSS px including borders. The open space above shows the unsplit interior. Dots, underscores and thin spokes clear the frame. A short vertical scroll shows the full phone caption. | Pass |
| Reads on a phone | At 390 CSS px the two middle labels and their underscores remain distinct. The heavy span connects two visible dots. No zoom or horizontal scroll is needed for either figure. The N = 3 and N = 4 text blocks scroll internally by 34 and 115 CSS px. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Stage after rim cuts | Single face | Centred above hubs | Keep |
| v3 | Upper | Hub beside v0 | Top left dot | Above | Keep |
| v2 | Upper | Hub beside v1 | Top right dot | Above | Keep |
| v0 | Upper | Start of cut order | Left end of base | Below | Keep |
| m_1 | Upper | First fifth | First interior dot | Below | Keep |
| m_2 | Upper | Start of middle span | Second interior dot | Below | Keep |
| m_3 | Upper | End of middle span | Third interior dot | Below | Keep |
| m_4 | Upper | Fourth fifth | Last interior dot | Below | Keep |
| v1 | Upper | End of cut order | Right end of base | Below | Keep |
| After | Lower | Stage after four splits | Quad between triangles | Centred below divider | Keep |
| v3 | Lower | Hub for m_1 and m_2 | Left end of heavy top edge | Above | Keep |
| v2 | Lower | Hub for m_3 and m_4 | Right end of heavy top edge | Above | Keep |
| v0 | Lower | Left corner of T1 | Left end of base | Below | Keep |
| m_1 | Lower | First cut reaching v3 | Foot of left thin spoke | Below | Keep |
| m_2 | Lower | Last cut reaching v3 | Left end of heavy span | Below | Keep |
| m_3 | Lower | First cut reaching v2 | Right end of heavy span | Below | Keep |
| m_4 | Lower | Last cut reaching v2 | Foot of right thin spoke | Below | Keep |
| v1 | Lower | Corner of surviving F | Right end of base | Below | Keep |

## Scene checks

The packed light scene matches the fixture snapshots and all eleven
embedded sources match disk. The pair checks verified geometry,
framing, labels and emphasis for both fans. The RM.73 checks also
confirmed all five face heads, four radial pairs, rim entries and
18 text objects. The WebP and PNG have identical RGB pixels.
The RM.72 image area matched its earlier captures pixel for pixel
in both colour modes at both widths. The strict build preserved all
90 code blocks, 32 tables and existing links.

SPDX-License-Identifier: CC0-1.0
