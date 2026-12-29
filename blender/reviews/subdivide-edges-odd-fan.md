# RM.72 Subdivide Edges odd fan

**Ready.** The illustration-reviewer passed all eleven applicable
checks and kept all 16 labels. Displacement was N/A. The doc-reviewer
confirmed that the figure and text agree at both widths.

## Reading task

Why do three cuts on one edge give five triangles in
[Subdivide Edges §9.5.3.1](../../operators/SUBDIVIDE_EDGES.md#9531-one-edge-quad-the-half-split-two-hub-fan)?
Trace both spokes from the median cut. Find the third side of
the middle triangle on the original rim.

The [light WebP](../../assets/illustrations/subdivide-edges-odd-fan-light.webp)
and PNG measure 1440 × 2880 px. The phone preview is 780 px wide.
The built page captures show colour, grayscale and both disclosure
states with images hidden at 390 × 844 and 1440 × 2100 CSS px.

## Identity audit

From +Z with +Y up, follow F counterclockwise from its head at v0.
The rim runs v0 → m_1 → m_2 → m_3 → v1 → v2 → v3 → v0. In that
order L0 through L6 leave their vertices on r0 through r6. All
seven vertices, edges and outgoing loops survive. The rim edges
keep their singleton radial entries and the vertices keep their
disk anchors. Four splits add four edges, four faces and eight
loops. Nothing is removed.

Each split takes the cut first. As in
[Split Face §8.3](../../RADIAL_EDGE_STRUCTURE.md#83-split-face-make-edge-sfme),
the new face takes the spoke from cut to hub. Its use starts
the radial walk. The reverse use initially belongs to F and can
pass to the next triangle with its boundary. Each row returns
to its first use.

| Spoke | Radial walk | Faces |
|---|---|---|
| s1, m_1–v3 | up1 → down1 → up1 | T1 → T2 → T1 |
| s2, m_2–v3 | up2 → down2 → up2 | T2 → T3 → T2 |
| s3, m_2–v2 | up3 → down3 → up3 | T3 → T4 → T3 |
| s4, m_3–v2 | up4 → down4 → up4 | T4 → F → T4 |

The first two splits pass F’s old head to the new triangle.
The third keeps F’s head at m_2 and gives T3 the preceding
corner at v3. The last leaves F at the v1 end of the run.

| Face | First loop | Counterclockwise walk |
|---|---|---|
| T1 | L0 | v0 → m_1 → v3 → v0 |
| T2 | L1 | m_1 → m_2 → v3 → m_1 |
| T3 | down2 | v3 → m_2 → v2 → v3 |
| T4 | L2 | m_2 → m_3 → v2 → m_2 |
| F | L3 | m_3 → v1 → v2 → m_3 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy V leads from m_2 to both hubs. The uncut top edge closes the fifth triangle between the two pairs of side triangles. | Pass |
| Preserves the text diagram | The self-linked image names the cuts and their hubs in its alt text. The italic caption explains the outline. With images hidden, Text diagram opens only the original N = 3 sketch. The prose lists all four spokes and the uncut third side. The N = 4 sketch stays visible. The §7.1.3 disclosure opens and closes independently. | Pass |
| Keeps only needed text | Before and After distinguish stages. Both sets of seven names locate the cuts, orient the square and distinguish the hubs without referring back to the other panel. | Pass |
| Identifies each label's target | Each of the five bottom labels sits directly below one dot. The two hub names sit above the end dots of the uncut edge. No label sits between two targets. | Pass |
| Uses spatial information | The cuts stay at quarter intervals. Below, the two thinner spokes connect m_1 to the left hub and m_3 to the right. Only m_2 reaches both. | Pass |
| Shows the correct topology | The same seven dots bound one face above and five triangles below. Eleven edges include the four spokes. Only s3, r5 and s2 form the heavy outline m_2 → v2 → v3 → m_2. See the walks above. | Pass |
| Explains displaced geometry | Neither panel uses an inset or displaces geometry. | N/A |
| Distinguishes different relationships | In grayscale, the top edge changes from a thin rim stroke to the same dark weight as the median spokes. Both outer spokes remain distinct. The caption explains the emphasis. | Pass |
| Controls overlap | The shortest label-to-dot gaps at v0, m_2 and m_3 are 8.5 CSS px on phone and 21 on desktop. The closest names, m_2 and m_3, have 18 and 45 px between them. The upper underscores clear the divider by 9.5 and 23 px. Hub labels clear dots by at least 10.5 and 26 px. Ink uses grayscale below 128 and the divider below 235. Spokes meet at dots and never cross. | Pass |
| Keeps identities and style consistent | **Identity.** All seven dots and labels align across panels. F survives at v1. **Style.** The opaque fills match [RM.71](subdivide-edges-corner-cell.md). Modal RGB is (203, 226, 241) for F and T3, (225, 217, 239) for T1 and T4, and (205, 230, 219) for T2. The palette repeats. The outline singles out T3. | Pass |
| Fits the document | The two panels fit together at widths of 358 and 893 CSS px including borders. The empty interior above shows one face. All dots, thin spokes and underscores clear the frame. A short vertical scroll shows the full phone caption. | Pass |
| Reads on a phone | At 390 CSS px all three underscores remain visible. The narrow wedges at v3 and v2 open into distinct triangles. The figure needs no horizontal scroll or zoom. The N = 3 and N = 4 text blocks scroll internally by 34 and 273 CSS px. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Stage after cuts | One face | Centred above hubs | Keep |
| v3 | Upper | Hub beside v0 | Top left dot | Above | Keep |
| v2 | Upper | Hub beside v1 | Top right dot | Above | Keep |
| v0 | Upper | Start of cut order | Left end of base | Below | Keep |
| m_1 | Upper | First quarter | First interior base dot | Below | Keep |
| m_2 | Upper | Median cut | Centre of base | Below | Keep |
| m_3 | Upper | Third quarter | Last interior base dot | Below | Keep |
| v1 | Upper | End of cut order | Right end of base | Below | Keep |
| After | Lower | Stage after four splits | Five triangles | Centred below divider | Keep |
| v3 | Lower | Hub for m_1 and m_2 | Left end of heavy top edge | Above | Keep |
| v2 | Lower | Hub for m_2 and m_3 | Right end of heavy top edge | Above | Keep |
| v0 | Lower | Left corner of T1 | Left end of base | Below | Keep |
| m_1 | Lower | Cut reaching only v3 | Foot of left thin spoke | Below | Keep |
| m_2 | Lower | Cut reaching both hubs | Point of heavy V | Below | Keep |
| m_3 | Lower | Cut reaching only v2 | Foot of right thin spoke | Below | Keep |
| v1 | Lower | Corner of surviving F | Right end of base | Below | Keep |

## Scene checks

The packed light scene matches both fixture snapshots. All eleven
embedded sources match disk. The pair check verified framing, geometry,
labels and emphasis. A separate check confirmed all five face heads,
four radial pairs, surviving rim uses and anchors, and 16 text objects.
The PNG and WebP have identical RGB pixels. The strict build retained
all 90 code blocks, 32 tables and existing links.

SPDX-License-Identifier: CC0-1.0
