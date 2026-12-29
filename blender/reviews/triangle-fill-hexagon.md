# RM.81 Triangle Fill hexagon

## Reading task

How do three diagonals divide the wire hexagon in the
[Triangle Fill introduction](../../operators/TRIANGLE_FILL.md)
into four triangles? Read the six numbers around the empty wire,
then follow the arrows on both sides of each new edge.

Reviewed the 1440 × 2880 render and
[lossless WebP](../../assets/illustrations/triangle-fill-hexagon-light.webp),
the 780 px preview and the built page at 390 × 844 and 1440 × 2100
CSS px. Checked the figure in colour and grayscale and the sketch
with the image hidden.

## Walks

The wire follows 0–1–2–3–4–5–0. All six corners and edges survive.
Each wire edge gains one use. The sweep starts at 3, visits 2,
4, 1 and 5 and ends at 0. The new faces wind counterclockwise
from +Z. Each inset dot starts one loop at the corresponding
vertex. No entry pointers appear.

| Face | Vertices from the head | Loops from the head |
| --- | --- | --- |
| A | 4 → 3 → 2 → 4 | A4 → A3 → A2 → A4 |
| B | 4 → 2 → 1 → 4 | B4 → B2 → B1 → B4 |
| C | 5 → 4 → 1 → 5 | C5 → C4 → C1 → C5 |
| D | 5 → 1 → 0 → 5 | D5 → D1 → D0 → D5 |

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The three heavy edges in the lower panel divide the empty upper outline into four triangles. No vertex appears in the middle. | Pass |
| Preserves the text diagram | The linked image names the wire and the four triangles. The italic caption gives all three diagonals and explains the opposing arrows. With images hidden, Text diagram opens only the original outline and result list. Each triple gives a walk above, closing at the first number. The comparison with Edgeloop Fill and the sweep explanation stay visible. | Pass |
| Keeps only needed text | Two stage names distinguish input and output. Each numeral identifies the same corner in the two stages. The caption carries the options. | Pass |
| Identifies each label's target | Each number lies outside the rim beside one dot. No number sits along a diagonal or between two dots. No leader is needed. | Pass |
| Uses spatial information | Edge 1–4 separates the two broad triangles. The other heavy edges cut off the corners at 3 and 0. The upper and lower positions of 1 align. | Pass |
| Shows the correct topology | A and B share 2–4, B and C share 1–4, C and D share 1–5. Each of the twelve arrows follows its outgoing edge in the walks above. No edge or vertex disappears. | Pass |
| Explains displaced geometry | Both meshes use the same positions. The inset arrows show winding on each face. There is no displaced geometry. | N/A |
| Distinguishes different relationships | In grayscale the thin rim, heavy diagonals and inward dots with filled arrowheads remain distinct. The paired arrows on 1–4 run right above it and left below. There is no separate key. | Pass |
| Controls overlap | The closest arrowheads along 1–4 are B1 on the phone and C4 on desktop. Both sloping diagonals also have clear space on each side. Only the dark mesh dots join edges. No edges cross. | Pass |
| Keeps identities and style consistent | Identity. Both panels retain 2 and 3 at the top, 0 and 5 below, as in RM.56. Style. The dark dots, thin rim and inset arrows match RM.56. A and D repeat its blue (203, 226, 241). B is violet (225, 217, 239) and C green (205, 230, 219), all at full opacity. The caption identifies the heavy additions. | Pass |
| Fits the document | At 358 and 893 CSS px across including the border, both panels fit between the comparison and the caption. The empty centre above shows that the input has no faces. Even the small inset dots remain separate from the rim. | Pass |
| Reads on a phone | At 390 CSS px the narrow 1 sits left of the only dot at that extreme. At 4 the three inset starts belong to distinct triangles. All four walks fit without zoom or horizontal scrolling. | Pass |

## Clearances

Measurements in CSS px from the built grayscale captures. The
label gaps use bounding boxes of visible ink. The arrow gaps
use vertical samples across edge 1–4.

| Gap | 390 | 1440 |
| --- | ---: | ---: |
| Closest label to vertex, 0 in both views | 8 | 20 |
| Closest two labels, Before to an upper corner number | 26.4 | 66.2 |
| Divider to After | 9 | 21 |
| B1 head to 1–4 | 2.5 | 7 |
| C4 head to 1–4 | 3 | 6 |
| Each shaft to 1–4 at the midpoint, minimum | 8.5 | 20 |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Identifies the input | Only empty outline | Centred above 2 and 3 | Keep |
| 0 | Upper | Start of wire walk | Left end of base | Below dot | Keep |
| 1 | Upper | First turn from 0 | Leftmost vertex | Left of dot | Keep |
| 2 | Upper | Start of top edge | Upper left corner | Above dot | Keep |
| 3 | Upper | End of top edge | Upper right corner | Above dot | Keep |
| 4 | Upper | Turn toward 5 | Rightmost vertex | Right of dot | Keep |
| 5 | Upper | Last corner before 0 | Right end of base | Below dot | Keep |
| After | Lower | Identifies the raw fill | Only panel with faces | Centred below divider | Keep |
| 0 | Lower | Turn on D from 1 to 5 | Left end of base | Below dot | Keep |
| 1 | Lower | End of 1–4 and 1–5 | Leftmost junction | Left of dot | Keep |
| 2 | Lower | Start of 2–4 on A | Left end of top edge | Above dot | Keep |
| 3 | Lower | Turn on A from 4 to 2 | Right end of top edge | Above dot | Keep |
| 4 | Lower | Head of A and B | Rightmost junction | Right of dot | Keep |
| 5 | Lower | Head of C and D | Right end of base | Below dot | Keep |

## Scene checks

The packed light scene matches the fixture, all fourteen text
objects and the eleven source snapshots. The six disk anchors
stay e01, e01, e12, e23, e34 and e45 in vertex order. The input
has no loops. The output has six vertices, nine edges, four faces
and twelve loops. The three new radial cycles from their entries
are B4 → A2 → B4, C4 → B1 → C4 and D5 → C1 → D5. The PNG and WebP
match pixel for pixel in RGB.

The strict build preserves all twelve code blocks, five tables
and previous links. The expanded sketch scrolls 156 CSS px
inside its block on the phone. Both ends are readable. On
desktop the whole block fits. The closed and reclosed captures
match byte for byte at each width.

SPDX-License-Identifier: CC0-1.0
