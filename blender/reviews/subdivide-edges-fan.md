# RM.74 Subdivide Edges FAN

**Ready.** The illustration-reviewer passed all eleven applicable
checks and kept all 18 labels. Displacement was N/A. The doc-reviewer
confirmed that the five face heads, four radial entries, image
and text agree with the guide.

## Reading task

Which two of the four spokes at v3 bound the quad when FAN cuts
two adjacent edges twice in
[Subdivide Edges §9.5.3.6](../../operators/SUBDIVIDE_EDGES.md#9536-two-adjacent-edge-quad-innervert-path-and-fan)?
Follow the heavy lines to p2 and q1. Both cuts lie next to v1.

The [light WebP](../../assets/illustrations/subdivide-edges-fan-light.webp)
and source PNG measure 1440 × 2880 px. The phone preview is
780 px wide. The built guide was checked at 390 × 844 and
1440 × 2100 CSS px in colour, in grayscale and with images hidden.

## Identity audit

Viewed from +Z with +Y up, start at v0 at the lower left. Both
rims run v0 → p1 → p2 → v1 → q1 → q2 → v2 → v3 → v0. The cuts
divide the bottom and right sides into thirds. Before, F starts
at L0. Loops L0 through L7 leave the eight dots on r0 through
r7 in that order. Each remains its edge’s only radial loop.
Four splits add four edges, eight loops and four faces. All
eight vertices and their disk anchors survive. Nothing is removed.

The first two spokes split F. The next two split T2, the face
created by s2. On the last split the loop at p2 stays first
on Q. The reverse of s4 starts T2, following
[Split Face §8.3](../../RADIAL_EDGE_STRUCTURE.md#83-split-face-make-edge-sfme).
From the left side of the square to the top, the five faces are
as follows.

| Face | First loop | Counterclockwise walk |
|---|---|---|
| T1 | L0 | v0 → p1 → v3 → v0 |
| T3 | L1 | p1 → p2 → v3 → p1 |
| Q | L2 | p2 → v1 → q1 → v3 → p2 |
| T2 | down4 | v3 → q1 → q2 → v3 |
| F | down2 | v3 → q2 → v2 → v3 |

The disk at v3 follows attachment order r6 → r7 → s1 → s2 →
s3 → s4 → r6. The image shows incidence without disk arrows.
Each spoke’s radial walk starts at the cut. Explicit entries on
s1 and s3 preserve that start after the later splits.

| Spoke in creation order | Radial walk | Faces |
|---|---|---|
| s1, p1–v3 | up1 → down1 → up1 | T1 → T3 → T1 |
| s2, q2–v3 | up2 → down2 → up2 | T2 → F → T2 |
| s3, p2–v3 | up3 → down3 → up3 | T3 → Q → T3 |
| s4, q1–v3 | up4 → down4 → up4 | Q → T2 → Q |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy spokes lead from v3 to p2 and q1. Two short rim edges at v1 complete the only quad. | Pass |
| Preserves the text diagram | The self-link’s alt text lists the four cuts in connect order. The italic caption gives the quad walk. With images hidden, Text diagram opens only the original FAN sketch. Its dotted line to q2 matches the second connect in the prose. The other two examples and Counts stay visible. | Pass |
| Keeps only needed text | Before and After locate the stages. Each panel needs both pairs of cut names to follow the connects and the four corners to orient the two runs. The caption explains the heavy edges. | Pass |
| Identifies each label's target | Four names sit under the base dots, two above the top corners and two to the right of their own dots. The q labels align with the same heights in both views. | Pass |
| Uses spatial information | At v3 follow the six edges from the left side to the top by their other ends v0, p1, p2, q1, q2 and v2. The picture separates the two spokes at the left of the sketch and makes q2–v3 continuous. | Pass |
| Shows the correct topology | The eight rim dots stay fixed. The lower square has twelve edges, two triangles along the base, two on the right and an undivided quad. Only s3, r2, r3 and s4 trace v3 → p2 → v1 → q1 → v3. See the five walks above. | Pass |
| Explains displaced geometry | Neither panel displaces a mark or uses an inset. | N/A |
| Distinguishes different relationships | In grayscale the two heavy spokes and both short rim edges at v1 remain darker and thicker than the thin spokes to p1 and q2. The outline works without a colour key. | Pass |
| Controls overlap | At phone and desktop widths the closest text boxes, upper p2 and After, clear each other by 16.8 and 41.6 CSS px. Upper p1 and p2 clear the divider by 6.5 and 16. Minimum dot clearance is 8.5 and 21. At 20 and 50 px from v3 the closest spokes lead to q1 and q2 with 3.5 and 9 px between them. They meet only at the hub. | Pass |
| Keeps identities and style consistent | **Identity.** All eight names align. F survives along v2–v3. **Style.** The opaque palette matches [RM.73](subdivide-edges-even-fan.md). Modal RGB is (203, 226, 241) for F and T3, (225, 217, 239) for T1 and Q and (205, 230, 219) for T2. The quad changes tint between examples. Its heavy boundary identifies it in both. | Pass |
| Fits the document | Image widths including borders are 358 and 893 CSS px. The empty upper interior shows the intact face. The descenders on p1 and p2 and the thin line to q2 clear the frame. The floating phone control briefly covers part of “outline” in the caption. A short vertical scroll reveals the whole caption above Text diagram. | Pass |
| Reads on a phone | At 390 CSS px even the shallow spoke to q2 separates from the top rim. Its label clears the dot by 13 px. Both panels and the open FAN sketch fit without zoom or horizontal scrolling. | Pass |

Clearances use grayscale values below 128 for lettering and dots,
235 for the divider and 165 for strokes. The stroke check runs
rightward below v3 and then up to the right of v3 at the stated
offset. It crosses six separate dark strokes.

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Stage after rim cuts | One face | Centred over square | Keep |
| v0 | Upper | Start of first cut run | Left end of base | Below | Keep |
| p1 | Upper | First bottom cut | First interior base dot | Below | Keep |
| p2 | Upper | Bottom cut nearest v1 | Second interior base dot | Below | Keep |
| v1 | Upper | Corner shared by cut sides | Right end of base | Below | Keep |
| q1 | Upper | Right cut nearest v1 | Lower interior side dot | Right | Keep |
| q2 | Upper | Last right cut | Upper interior side dot | Right | Keep |
| v2 | Upper | End of second cut run | Top right corner | Above | Keep |
| v3 | Upper | Future hub | Top left corner | Above | Keep |
| After | Lower | Stage after four connects | Five faces | Centred below divider | Keep |
| v0 | Lower | Corner of T1 | Left end of base | Below | Keep |
| p1 | Lower | First connect | Foot of thin spoke | Below | Keep |
| p2 | Lower | Third connect | Left end of heavy base | Below | Keep |
| v1 | Lower | Shared corner on quad | Heavy rim bend | Below | Keep |
| q1 | Lower | Fourth connect | Top of heavy right edge | Right | Keep |
| q2 | Lower | Second connect | Thin spoke beside F | Right | Keep |
| v2 | Lower | Corner of surviving F | Right end of top edge | Above | Keep |
| v3 | Lower | Hub of all four spokes | Six incident edges | Above | Keep |

## Scene checks

The packed light scene matches both fixture snapshots. The eleven
embedded sources match disk. The pair checks verified RM.73 and
RM.74. Checks on RM.74 also confirmed all five face heads, four
radial pairs, eight rim entries, the four highlighted edges and
18 text objects. The WebP and PNG have identical RGB pixels.
The strict site build preserved 90 code blocks, 32 tables and all
existing links. At each width the closed view matched the view
after closing the sketch again, pixel for pixel.

SPDX-License-Identifier: CC0-1.0
