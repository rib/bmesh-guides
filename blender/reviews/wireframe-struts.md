# RM.83 Wireframe struts

## Reading task

How do both quads from a → b use the same inset edge in
[Wireframe §4.4](../../operators/WIREFRAME.md#44-the-strut-quads-bridging-original-edge-to-inset-edge)?
Start at the upper right of the tagged rectangle. In the lower
detail follow the two arrows beside the heavy edge.

Reviewed the 1440 × 1944 light render, the
[lossless WebP](../../assets/illustrations/wireframe-struts-light.webp),
the 780 px preview and the built page at 390 × 844 and 1440 × 2100
CSS px in colour, grayscale and with the image hidden.

## Walks

| Face | Vertices from the head | Loops from the head |
| --- | --- | --- |
| Original | a → b → c → d → a | La → Lb → Lc → Ld → La |
| − | inset_a → inset_b → neg_b → neg_a → inset_a | M0 → M1 → M2 → M3 → M0 |
| + | inset_b → inset_a → pos_a → pos_b → inset_b | P0 → P1 → P2 → P3 → P0 |

The upper view labels only a and b. The faint chevrons lead
down from b to c, right to d and up to a. Below, the − quad
runs left along the shared edge. The + quad runs right.

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The bold arrow from a to b points left. The detail puts one quad on each side of the heavy edge. Follow the − arrow in the original direction and the + arrow back. | Pass |
| Preserves the text diagram | The linked image names the source loop and pair. The italic caption explains the crop and both directions. Text diagram opens just the two original sketches. The definitions and ordered lists give all six names and both walks with the image hidden. | Pass |
| Keeps only needed text | The stages distinguish the source and its detail. The suffix on each new name traces it to a or b. The caption carries the extent of the crop. | Pass |
| Identifies each label's target | Both inset labels sit beside the ends of the dark stroke, between the sloping sides. The shell labels sit above or below their dots. None needs a leader. | Pass |
| Uses spatial information | The oblique view puts a on the right. The two shell vertices with suffix a align with it. Both inset vertices sit closer to the centre than their shell partners. | Pass |
| Shows the correct topology | The original face and its edges, vertices and loops survive outside the crop. The new pair has one shared edge between two inset vertices, four shell vertices and six further sides. The eight bold arrows follow the two cycles above. No entry pointers appear. | Pass |
| Explains displaced geometry | The lower detail uses the same camera and scale. All offsets belong to the model. No element moves for display. | N/A |
| Distinguishes different relationships | In grayscale the dark dots bound each mesh edge. Smaller dots start the filled arrows. Faint chevrons complete the input winding. The two heavy-edge arrows remain distinct without a key. | Pass |
| Controls overlap | M0 passes closest to the heavy edge. From the two starts to the tips both arrow strokes clear the edge and each other. The closest labels are neg_b and inset_b. Only dark dots join mesh edges. No edges cross. | Pass |
| Keeps identities and style consistent | Identity. The b end stays on the left in both panels. The opposing arrows name two uses of one edge. Style. As in RM.81 the palette uses blue (203, 226, 241) for the first face, then violet (225, 217, 239) and green (205, 230, 219) for the next two. All are opaque. Dots and filled heads retain their roles. The longer head on a → b keeps its direction legible in the shallow view. | Pass |
| Fits the document | The 358 and 893 CSS px image widths include the border. The shallow rectangle leaves room above it at the same scale as the detail. All ten labels fit. The heavy edge and its two arrows sit above the caption. | Pass |
| Reads on a phone | Even the short a beside the top right dot and the underscore in inset_b remain distinct. The arrow below the heavy edge still points clearly left. No zoom or horizontal scroll is needed for the figure. | Pass |

## Clearances

CSS px measured in the built grayscale captures. Label gaps
use visible ink bounds. Vertical samples at columns 570–869 of
the source cover both heads and both shafts beside the inset edge.

| Gap | 390 | 1440 |
| --- | ---: | ---: |
| Nearest label to vertex, pos_a and pos_b | 6 | 15 |
| Closest two labels, neg_b and inset_b | 45.5 | 114 |
| Divider to After | 9 | 22 |
| P0 head to shared edge | 3.5 | 8 |
| M0 head to shared edge | 2.5 | 5 |
| P0 shaft to shared edge at midpoint | 8.5 | 21 |
| M0 shaft to shared edge at midpoint | 5 | 12 |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Identifies source | Single tagged face | Centred above rectangle | Keep |
| a | Upper | Start of selected loop | Dot beside arrow start | Right of upper right corner | Keep |
| b | Upper | End of selected edge | Left end of top edge | Left of upper left corner | Keep |
| After | Lower | Identifies result detail | Two faces | Centred below divider | Keep |
| pos_b | Lower | End of + shell side | Left end of top edge | Above dot | Keep |
| pos_a | Lower | Start of + shell side | Right end of top edge | Above dot | Keep |
| inset_b | Lower | Head of + quad | Left end of shared side | Left of dot | Keep |
| inset_a | Lower | Head of − quad | Right end of shared side | Right of dot | Keep |
| neg_b | Lower | Start of − shell side | Left end of base | Below dot | Keep |
| neg_a | Lower | End of − shell side | Right end of base | Below dot | Keep |

## Scene and page checks

The eleven packed sources match the files on disk. Both snapshots
and all ten labels agree with the fixture. Within the detail there
are six vertices, seven edges, two faces and eight loops. The closing
edges na and pb attach first for their respective faces. The radial
walk from the inset edge’s entry is P0 → M0 → P0. The six remaining
sides each have one use in the crop.

The WebP and PNG agree in RGB. The strict build preserves the
17 code blocks, eight tables and previous links. The phone sketch
scrolls 34 CSS px inside its block. Both ends are readable. The
closed and reclosed captures match byte for byte at each width.

SPDX-License-Identifier: CC0-1.0
