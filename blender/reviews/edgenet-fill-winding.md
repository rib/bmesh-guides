# RM.58 Edge-Net Fill winding

## Reading task

Which cap in [Edge-Net Fill §6.2](../../operators/EDGENET_FILL.md#62-winding-of-caps-the-flood-never-reaches)
reverses when the normals are recalculated? Compare the arrows on
either side of 4–7 and 3–4. Follow each cap from its first corner
in the table through its return. At the centre, distinguish the
mesh vertex from the four inset dots that start its four loops.

The review covered the 1440 × 2880 PNG and
[light WebP](../../assets/illustrations/edgenet-fill-winding-light.webp),
the 780 px preview and fourteen captures of the built page.
At 390 × 844 and 1440 × 2100 CSS px the captures show the figure
in colour and grayscale, the caption, the disclosure open and
closed with the image hidden and the cap table. Two more phone
captures show the corner and winding columns and the explanation.

## Walks from +z

| Face | Position | Before | After |
|---|---|---|---|
| Cap 1 | Lower left | 1 → 4 → 3 → 0 → 1 | 1 → 4 → 3 → 0 → 1 |
| Cap 2 | Upper left | 7 → 4 → 3 → 6 → 7 | 7 → 6 → 3 → 4 → 7 |
| Cap 3 | Upper right | 7 → 4 → 5 → 8 → 7 | 7 → 4 → 5 → 8 → 7 |
| Cap 4 | Lower right | 5 → 4 → 1 → 2 → 5 | 5 → 4 → 1 → 2 → 5 |

Cap 2 keeps its head at 7. Its first loop changes from 7 → 4
to 7 → 6. At 4 the inset dot in Cap 2 starts 4 → 3 above and
4 → 7 below. All four faces end counterclockwise.

| Edge | Caps in order | Before | After |
|---|---|---|---|
| 4–7 | 2, 3 | 7 → 4 and 7 → 4 | 4 → 7 and 7 → 4 |
| 3–4 | 2, 1 | 4 → 3 and 4 → 3 | 3 → 4 and 4 → 3 |
| 1–4 | 1, 4 | 1 → 4 and 4 → 1 | 1 → 4 and 4 → 1 |
| 4–5 | 3, 4 | 4 → 5 and 5 → 4 | 4 → 5 and 5 → 4 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Look first at the parallel downward arrows between Caps 2 and 3. Below, the arrow in Cap 2 points up. Its other three arrows reverse too. | Pass |
| Preserves the text diagram | The image links to itself. Alt text names the reversal. The italic caption gives the view, stages, corner dots and final Cap 2 walk. With the image hidden, the numbered sketch and table supply the four built walks. The caption identifies the three that stay fixed. Only the original sketch toggles. | Pass |
| Keeps only needed text | The headings distinguish the stages. All nine vertex numbers locate table corners. Each cap name identifies a table row, including the two blue faces. | Pass |
| Identifies each label's target | Rim digits sit outside their own dots. The 4 above and right of the central dot is closer to it than to the nearest inset dot. Each cap name sits within its four arrows. All text bounds clear the strokes without leaders. | Pass |
| Uses spatial information | Vertex 7 stays at the top midpoint. Across 4–7 the two uses can be read side by side. Across 3–4 the leftward uses become opposite. | Pass |
| Shows the correct topology | All nine vertices, twelve edges, four faces and sixteen loops survive. Each loop stays at its vertex. Only Cap 2 changes its order and outgoing edges. The tables above trace all eight walks and the uses on each shared edge. | Pass |
| Explains displaced geometry | The four small dots around 4 sit one per cap. Each is the corner of an inset square parallel to the mesh sides. The caption ties each dot to the start of one outgoing arrow. | Pass |
| Distinguishes different relationships | In grayscale the larger dots join the grid strokes. Each filled arrow starts at a smaller dot and stops short of the next one on a faint perimeter. Both arrows remain distinct from the edge between them. There is no separate key. | Pass |
| Controls overlap | Vertex 4 is a join. No strokes cross without a join. Its label clears both grid lines, and even the arrows that point in the same direction on 3–4 have room on both sides of the edge. See the measurements below. | Pass |
| Keeps identities and style consistent | **Identity.** All vertex numbers and cap names stay fixed. The final grid matches [RM.57](edgenet-fill-grid.md). **Style.** Both panels keep its dots, strokes and opaque tints. Caps 1 and 4 are blue (203, 226, 241), Cap 2 lilac (225, 217, 239) and Cap 3 mint (205, 230, 219). The inset starts and filled arrows follow [RM.56](edgeloop-fill-hexagon.md). | Pass |
| Fits the document | The image occupies 358 and 893 CSS px at the two widths. The labels fit around the square grids, with clear margins at 3 and 5 and room for 0, 1 and 2 above the divider. The edge order, table and explanation stay outside the disclosure. | Pass |
| Reads on a phone | At 390 CSS px the four starts beside vertex 4 remain distinct. Both grids fit together and vertex 2 clears the floating control. All eight walks can be followed without zoom or sideways scrolling. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the built cycles | first grid | centred over 7 | Keep |
| 0 | upper | return to 1 in Cap 1 | bottom left vertex | below dot | Keep |
| 1 | upper | start Cap 1 | bottom midpoint | below dot | Keep |
| 2 | upper | return to 5 in Cap 4 | bottom right vertex | below dot | Keep |
| 3 | upper | end both uses of 4 → 3 | left midpoint | left of dot | Keep |
| 4 | upper | locate the four shared corners | centre junction | above right of dot, below Cap 3 inset | Keep |
| 5 | upper | start Cap 4 | right midpoint | right of dot | Keep |
| 6 | upper | close Cap 2 along 6 → 7 | top left vertex | above dot | Keep |
| 7 | upper | start Caps 2 and 3 | top midpoint | above dot | Keep |
| 8 | upper | locate the outermost corner | top right vertex | above dot | Keep |
| Cap 1 | upper | identify the other use of 4 → 3 | lower left quad | centred inside inset | Keep |
| Cap 2 | upper | find the clockwise cycle | upper left quad | centred inside inset | Keep |
| Cap 3 | upper | locate the seed face | upper right quad | centred inside inset | Keep |
| Cap 4 | upper | distinguish the second blue face | lower right quad | centred inside inset | Keep |
| After | lower | identify the final cycles | second grid | centred below divider | Keep |
| 0 | lower | confirm the return to 1 | bottom left vertex | below dot | Keep |
| 1 | lower | locate the unchanged head of Cap 1 | bottom midpoint | below dot | Keep |
| 2 | lower | trace 1 → 2 → 5 | bottom right vertex | below dot | Keep |
| 3 | lower | start the reversed use of 3–4 | left midpoint | left of dot | Keep |
| 4 | lower | separate the four outgoing directions | centre junction | above right of dot, below Cap 3 inset | Keep |
| 5 | lower | locate the unchanged head of Cap 4 | right midpoint | right of dot | Keep |
| 6 | lower | end the new first step of Cap 2 | top left vertex | above dot | Keep |
| 7 | lower | close Cap 2 and start Cap 3 | top midpoint | above dot | Keep |
| 8 | lower | confirm 5 → 8 → 7 in Cap 3 | top right vertex | above dot | Keep |
| Cap 1 | lower | check 4 → 3 against Cap 2 | lower left quad | centred inside inset | Keep |
| Cap 2 | lower | find the reversed cycle | upper left quad | centred inside inset | Keep |
| Cap 3 | lower | confirm the unchanged 7 → 4 | upper right quad | centred inside inset | Keep |
| Cap 4 | lower | check opposite uses along 1–4 and 4–5 | lower right quad | centred inside inset | Keep |

## Clearance measurements

The grayscale captures give the following distances in CSS px.
Pixels with luma below 170 count as marks.

| Measurement | Phone | Desktop |
|---|---:|---:|
| Left of numeral 4 to edge 4–7 | 4 | 10 |
| Bottom of numeral 4 to edge 4–5 | 4 | 11 |
| Centre of numeral 4 to mesh junction | 15.5 | 39 |
| Centre of numeral 4 to inset dot in Cap 3 | 21 | 53 |
| Arrowhead to shared edge | 18.5–19 | 47 |
| Between arrow marks across 3–4 in Before | 39.5 | 98 |

## Automated checks

The packed scene check verified the 28 text objects, fixed
positions, face heads and all 32 outgoing arrows. The final
topology matches RM.57 exactly. PNG and WebP pixels agree.

The strict site build passed. The introduction, numbered fence
and text after the disclosure match the original byte for byte.
All three tables, three code blocks and prior links survive.
The disclosure opened and closed at both widths. The sketch fits
both. The existing cap table scrolls horizontally by 258 CSS px
on the phone within its own box.
