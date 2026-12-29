# RM.63 Inset hub

## Reading task

Which two of the six corners at H lie behind the walls?
In [Inset §6.3.1.1](../../operators/INSET.md#6311-the-behind-pair-at-a-fan-hub-which-two-inset-faces),
cross H–C from wall A to wall B. Then cross each wall's heavy
edge and locate the corner at H in the triangle on the other side.

The [light WebP](../../assets/illustrations/inset-hub-light.webp)
and its PNG measure 1440 × 2016. The phone preview is 780 px wide.
The built page captures at 390 × 844 and 1440 × 2100 CSS px
show the figure in colour and grayscale, the caption and both
states of Text diagram with the image hidden. A separate phone
capture shows the right end of the open sketch.

## Identity audit

H has already moved in Before. Below it, the original centre C
joins the two original seam edges L–C and C–R. The crop omits
their untagged neighbours. From left to right the inset arc runs
P0 → P1 → P2 → P3 → P4. Five spokes connect these points to H.
All nine vertices and eleven edges stay fixed. After adds H–C,
P0–L and P4–R. No element disappears.

| Panel | Face | From head through return | Loops in order | Opaque fill, RGB |
|---|---|---|---|---|
| Both | T0 | H → P1 → P0 → H | T0_H, T0_P1, T0_P0 | 203, 226, 241 |
| Both | T1 | H → P2 → P1 → H | T1_H, T1_P2, T1_P1 | 225, 217, 239 |
| Both | T2 | H → P3 → P2 → H | T2_H, T2_P3, T2_P2 | 205, 230, 219 |
| Both | T3 | H → P4 → P3 → H | T3_H, T3_P4, T3_P3 | 203, 226, 241 |
| After | A | H → P0 → L → C → H | A_H, A_P0, A_L, A_C | 225, 217, 239 |
| After | B | P4 → H → C → R → P4 | B_P4, B_H, B_C, B_R | 205, 230, 219 |

The crop lists the four triangles first, then A and B. This
order sets the radial entries for the illustration. H–P0 anchors
H and C–L anchors C in both views.

| Edge in After | Radial walk from entry | Corners at H |
|---|---|---|
| H–C | B_H → A_C → B_H | A_H and B_H |
| H–P0 | A_H → T0_P0 → A_H | A_H and T0_H |
| H–P4 | B_P4 → T3_H → B_P4 | B_H and T3_H |

From A, H–C leads to B. Crossing H–P0 from A gives T0_H
(`behind_wall`). Crossing H–P4 from B gives T3_H (`behind_B`).
T1 and T2 lie between the two end triangles and neither shares
an edge with either wall. T0 and T3 share only H.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The gap between the two central dots becomes one vertical edge. It separates A and B. The two heavy horizontal strokes separate the walls from the end triangles. | Pass |
| Preserves the text diagram | The linked figure has alt text and an italic caption. Text diagram holds the original fence and its note. The note counts the two inner triangles. The caption gives both stages and both crossings with the image hidden. | Pass |
| Keeps only needed text | Six labels identify the construction stages, two vertices and two faces. The caption names the corners reached from each wall. | Pass |
| Identifies each label's target | H and C sit closest to their respective dots, in the gap. A and B sit inside the left and right quads. No leader overlaps the six corners. | Pass |
| Uses spatial information | One dot gathers all six corners. Follow the two inner sectors up from that dot between the diagonals. | Pass |
| Shows the correct topology | Four triangles keep their twelve corners. A and B add eight. The two walls traverse H–C in opposite directions and each reverses its own triangle's heavy edge. | Pass |
| Explains displaced geometry | The upper gap separates the moved hub from the original centre. Each stays in place as the new sides connect corresponding points. The caption calls this a schematic. | Pass |
| Distinguishes different relationships | In grayscale the thin vertical side ends at H where the two heavy edges meet. Dots mark every junction. The repeated tints carry no corner values. | Pass |
| Controls overlap | At a grayscale threshold of 128, H has the smallest gap to a mesh mark, 6.5 CSS px on the phone and 15 on desktop. C clears its dot by 7.5 and 19 respectively. There are no unmarked crossings or winding arrows. | Pass |
| Keeps identities and style consistent | Identity. The nine dots line up across the divider and the triangular faces keep their tints. Style. The opaque fills, dark dots and heavy edge treatment match RM.62. Here the caption identifies the heavy edges as the two inset edges. | Pass |
| Fits the document | At 390 and 1440 CSS px the image occupies 358 and 893 px including its border. Both headings, the ends of the lower row and the dots at H are visible. The explanation and three steps remain outside Text diagram. | Pass |
| Reads on a phone | The H and C labels are closest to each other in the central gap. Each is about 15 CSS px tall. The figure needs no zoom or sideways scrolling. The original sketch scrolls inside its own block. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies the stage before wall construction | Covers the open gap and four triangles | Above P2 | Keep |
| H | Upper | Names the moved hub | Five spokes end at this dot | Just below the dot | Keep |
| C | Upper | Distinguishes the original centre | Two original seam edges meet here | Just above the lower middle dot | Keep |
| After | Lower | Identifies the stage with both walls | Applies to the whole closed fan at H | Below the divider, above P2 | Keep |
| A | Lower | Identifies the starting wall | Shares the left heavy edge with T0 | Centred in the left quad | Keep |
| B | Lower | Identifies the neighbour across H–C | Shares the right heavy edge with T3 | Centred in the right quad | Keep |

## Automated checks

The packed light scene matches the fixture and the eleven source
snapshots match the files on disk. The scene check confirmed
the six text objects, both highlights, the face heads and the
unchanged positions relative to the panels. The full PNG and
WebP agree pixel for pixel. The built article preserves all
23 code blocks, six tables and prior links.

## Verdict

**Pass.** The illustration-reviewer passed all twelve checks
and kept all six labels. The doc-reviewer verified the fixture,
WebP, caption, alt text and unchanged sketch against §6.3.1.1.
Both traced the wall crossings to T0_H and T3_H. All eleven
page captures preserve the reading task at the two widths.
