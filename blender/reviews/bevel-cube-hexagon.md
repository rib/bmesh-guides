# RM.38 Bevel cube hexagon

## Reading task

Which way does the one-segment ARC patch wind in
[Bevel §8.9.3.2(g)](../../operators/bevel/08-09-03-inner-miter.md#seg1-miter)?
Look from outside the cube. Start at the first listed coordinate
(1, −0.45, −0.75) and trace the arrows to the next five corners
and back to the first.

Inspected the [light WebP](../../assets/illustrations/bevel-cube-hexagon-light.webp)
at 1440 × 2880 and its 780 × 1560 preview. On the built page the
image occupies 356 and 891 CSS px inside the border at 390 × 844
(2×) and 1440 × 2100 (1×), respectively.

## Boundary comparison

The settings give separate faces. The SHARP triangle follows
X → Y → Z → X in the fixture. Each corner gives way to a pair on
the same cube face. The lower panel shows a single ARC hexagon.
Its inset arrows each start beside the first vertex of one edge.

| SHARP corner | ARC start | Directed edge | Loop |
|---|---|---|---|
| X | 1 | e12, 1 → 2 | L1 |
| X | 2 | e23, 2 → 3 | L2 |
| Y | 3 | e34, 3 → 4 | L3 |
| Y | 4 | e45, 4 → 5 | L4 |
| Z | 5 | e56, 5 → 6 | L5 |
| Z | 6 | e61, 6 → 1 | L6 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The six arrows run counterclockwise from the rightmost corner. The normal (1, −1, −1) points toward the reader. | Pass |
| Preserves the text diagram | The self-linked image names both settings and the full return in its alt text. The italic caption keys the six numbers to the preserved listing. Text diagram expands to include the introduction, coordinates and winding explanation. | Pass |
| Keeps only needed text | Before and After identify the settings in the caption. Each numeral locates one coordinate. No loop IDs repeat those positions. | Pass |
| Identifies each label's target | Each numeral lies outside its vertex, clear of the boundary. The two headings sit above their respective faces. | Pass |
| Uses spatial information | The top edge of the triangle matches the length and horizontal placement of 2–3. The surrounding space above preserves the scale of the smaller patch. | Pass |
| Shows the correct topology | The three SHARP corners become three pairs. Follow 1 → 2 → 3 → 4 → 5 → 6 → 1 on straight sides without intermediate vertices or an apex. | Pass |
| Explains displaced geometry | Each inset dot pairs with a dark vertex. The arrow runs parallel to its outgoing side. The caption explains the dots. | Pass |
| Distinguishes different relationships | Dark vertices sit on the boundary. In grayscale each filled arrowhead reads at 93/255 against a pale fill. Faint continuations lead to the next dot. | Pass |
| Controls overlap | At gray levels below 170/255, label 5 clears its dot by 6.3 CSS px on the phone and 16.1 on desktop, the closest label pair. The top arrowhead clears the edge by 6.5 and 16 CSS px. No sides cross. | Pass |
| Keeps identities and style consistent | The same view and scale preserve the three pair locations. The opaque blue and lavender fills follow the face palette. They nearly match in grayscale at 221 and 220/255. Shape, numbers and inset arrows still distinguish both patches and the directed walk. | Pass |
| Fits the document | Both panels fit below the cube table at both widths. With the listing collapsed the caption supplies the six corners for the next paragraph. | Pass |
| Reads on a phone | At 390 CSS px the narrow 1 and low 5 stand about 16 CSS px high. All six sides can be traced without zoom or sideways scrolling. The expanded code block scrolls internally. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify SHARP | triangle | centred above | Keep |
| After | lower | identify ARC | hexagon | centred below divider | Keep |
| 1 | lower | locate first coordinate and return | rightmost dot | right | Keep |
| 2 | lower | start the upper edge | upper right dot | above right | Keep |
| 3 | lower | end the first listing row | upper left dot | above left | Keep |
| 4 | lower | start the second listing row | leftmost dot | left | Keep |
| 5 | lower | start the lower edge | lower left dot | below left | Keep |
| 6 | lower | start the closing edge | lower right dot | below right | Keep |

## Automated checks

The isolated scene passed `verify_scene.py` with 49 objects. The packed
fixture has both outward cycles, the listed coordinates and the eight
labels in their panels. All eleven source snapshots match disk.

The strict build passed. The original article text, all five code blocks,
five tables and previous link targets survived the disclosure. The image
links to its own asset. Text diagram starts closed and opens to one
coordinate block with the return at both viewport widths.
