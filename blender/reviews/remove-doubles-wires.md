# RM.67 Remove Doubles wires

## Reading task

Which vertices stay in place when a and c map to b in
[Remove Doubles §2](../../operators/REMOVE_DOUBLES.md#2-the-structural-picture)?
Trace a–b and b–c to their shared dot. Look directly below
b and d to find the only two dots left.

The [light WebP](../../assets/illustrations/remove-doubles-wires-light.webp)
and the PNG measure 1440 × 1440. The preview is 780 px wide.
Compare the built page in colour and grayscale at 390 × 844
and 1440 × 2100 CSS px. With the image hidden, open and close
Text diagram at both widths.

## Identity audit

The wire ab runs from a (0, 1) to b (0, 0). The wire bc runs
from b to c (1, 0). The isolated vertex d lies at (3, 0).
All four vertices have z = 0. In connected mode with b first
and a merge distance of 1.5, the two neighbours of b each
lie at squared distance 1, below 2.25. Both map to b.
Each wire then has both endpoints at b, so the weld removes
ab and bc along with a and c. It adds nothing. Vertices b and d
keep their coordinates. Neither state has faces or loops.

| Vertex | Disk from anchor through return before | Disk after |
|---|---|---|
| a | ab → ab | Vertex removed |
| b | ab → bc → ab | Empty |
| c | bc → bc | Vertex removed |
| d | Empty | Empty |

Both wires have empty radials. No entry pointers or traversal
arrows appear in the drawing.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The two strokes meet at b above. Only b and d remain below, directly under their earlier positions. | Pass |
| Preserves the text diagram | The self-linked image names both wires and both survivors in its alt text. The italic caption gives the map. Text diagram reveals just the original edge walk, including the outside-edge condition. The count paragraph stays visible. | Pass |
| Keeps only needed text | The two headings order the states. Each letter identifies a vertex in the example. Repeating b and d distinguishes the survivor from the untouched vertex. | Pass |
| Identifies each label's target | The letters a and b sit to the left of their dots and c and d to the right. Each name clears its nearest dot and any wire. No leader is needed. | Pass |
| Uses spatial information | Both views use the same scale. The gap beyond c separates d from the cluster. The empty space above the lower b shows where a disappeared. | Pass |
| Shows the correct topology | Follow a down to b, then right to c. The two strokes share one corner. No stroke reaches d or connects the remaining dots. The table gives the disks. | Pass |
| Explains displaced geometry | Both panels use the same plan view without insets, projections onto another plane or displaced marks. | N/A |
| Distinguishes different relationships | In grayscale the solid dots are wider than the two wires. The pale divider touches no dot. The figure uses no key. | Pass |
| Controls overlap | At grayscale threshold 128, the nearest labels b and d clear their dots by 12.5 CSS px on the phone and 31 on desktop in both panels. Neither wire crosses another stroke. | Pass |
| Keeps identities and style consistent | **Identity.** The b and d labels keep the same offsets and the dots stay three units apart. **Style.** The dark dots, thin blue-gray wires and centred headings match the input of [RM.59](edgenet-prepare-square.md). Neither panel has a fill. | Pass |
| Fits the document | The square fits at 358 and 893 CSS px including the border. Both stages and the caption appear together. The blank span below keeps the original distance between b and d. | Pass |
| Reads on a phone | At 390 CSS px the small c and the wire ending at its dot remain distinct. Both panels fit without zoom or sideways scrolling. The original text scrolls within its code block. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Specifies the input | Covers all four dots | Centred at the top | Keep |
| a | Upper | First source | Upper end of ab | Left of the top dot | Keep |
| b | Upper | Common target | Only corner | Left of the joint | Keep |
| c | Upper | Second source | End of bc nearest d | Right of the middle dot | Keep |
| d | Upper | Unmatched vertex | Only isolated dot | Right of the last dot | Keep |
| After | Lower | Specifies the result | Covers both remaining dots | Centred below the divider | Keep |
| b | Lower | Identifies the survivor | Aligned with the former joint | Left of the first dot | Keep |
| d | Lower | Confirms d survives separately | Aligned with the isolated input | Right of the last dot | Keep |

## Scene checks

The packed light scene matches both fixture snapshots. The pair
check verified geometry and framing. The disk anchors, empty
radials, eight text objects, fixed survivor positions and eleven
embedded source files match the fixture and source directory.
The WebP and PNG have identical RGB pixels.

SPDX-License-Identifier: CC0-1.0
