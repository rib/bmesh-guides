# RM.50 Create Cone wall

## Reading task

Why do the two outward-facing wall quads in
[Create Cone §3](../../operators/CREATE_CONE.md#3-edge-and-face-construction)
walk rung 0 in opposite directions? Find the single line between
`b_0` and `t_0` in After. Trace the arrow on either side, then
follow each quad through its return.

Reviewed the [light WebP](../../assets/illustrations/create-cone-wall-light.webp)
at 1440 × 2880, the 780 px wide preview and twelve built page captures.
At 390 × 844 and 1440 × 2100 CSS px, these show colour, grayscale,
the caption and each Text diagram open alone with both images hidden.
Two further phone captures show the right ends of the expanded tuples.

## Boundary walks

For the eight-segment cylinder in [RM.49](create-cone-caps.md),
the ring positions at indices 1, 0 and 7 are (√2, √2), (0, 2)
and (−√2, √2) in the XY plane. The heights are −1.25 and +1.25.
The camera looks from the +Y side and slightly above. Both face
normals have positive Y. Screen right is −X.

| Loop | Face | Outgoing edge | Start and end |
|---|---|---|---|
| S0 | segment_1 | rung_0 | b_0 → t_0 |
| S1 | segment_1 | top_rim | t_0 → t_1 |
| S2 | segment_1 | rung_1 | t_1 → b_1 |
| S3 | segment_1 | bottom_rim | b_1 → b_0 |
| C0 | closing | rung_7 | b_7 → t_7 |
| C1 | closing | top_closing | t_7 → t_0 |
| C2 | closing | rung_0 | t_0 → b_0 |
| C3 | closing | bottom_closing | b_0 → b_7 |

In both panels S0 → S1 → S2 → S3 → S0 follows
b_0 → t_0 → t_1 → b_1 → b_0 counterclockwise. In After,
C0 → C1 → C2 → C3 → C0 follows b_7 → t_7 → t_0 → b_0 → b_7
counterclockwise. S0 runs up the right side of the left quad.
C2 runs down the left side of the right quad.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | One rung joins the two central vertices. The arrow to its left points up and the one to its right points down. Both quads present their outer faces to the viewer. | Pass |
| Preserves the text diagram | The self-linked image’s alt text names both complete exterior walks. The italic caption identifies the eight-segment cylinder and accounts for the six intervening quads. With images hidden, the collapsed Text diagram opens to the original side tuple alone. The closing tuple, fan introduction and cap disclosure stay outside it. | Pass |
| Keeps only needed text | Two headings distinguish the drawing states. The ten vertex names locate the steps in the two walks and let a reader match segment 1 across panels. No extra loop or edge labels compete with them. | Pass |
| Identifies each label's target | Every top name sits above its vertex and each bottom name below it. The two central names appear once each per panel, directly in line with rung 0. All underscores and digits clear the marks and the divider. | Pass |
| Uses spatial information | The near rung projects slightly lower than rungs 1 and 7. Both panels hold the left quad in place, so the reader sees exactly where the last quad meets it. | Pass |
| Shows the correct topology | Four vertices, four edges, the face and S0–S3 survive. The lower panel adds b_7, t_7, their rung, two rim edges, the closing face and C0–C3. The walks above share only rung 0 and its two ends. No element disappears. | Pass |
| Explains displaced geometry | As the caption explains, each inset dot starts an arrow. Each dot lies inside its face near the corresponding mesh corner. Each arrow parallels its outgoing edge and the faint perimeter continues to the next inset dot. | Pass |
| Distinguishes different relationships | In grayscale the larger dark vertices and plain mesh edges frame the smaller dots and filled arrowheads. The central edge stays continuous between the opposing arrows. No key or entry pointer is needed. | Pass |
| Controls overlap | The closest gaps along the shared edge occur at the S0 and C2 arrowhead wings. In the grayscale captures the light strip on each side of the rung stays at least 4.5 CSS px wide on the phone and 12 on desktop. The closest label, b_0, clears its vertex by about 6.7 and 16.8 CSS px. No lines cross. | Pass |
| Keeps identities and style consistent | **Identity.** Segment 1 retains its four names, positions and arrow directions. RM.49 uses the same names for the four rim vertices. **Style.** The opaque blue fill `#CBE2F1` survives in both panels. The closing face uses opaque violet `#E1D9EF`. These match the bottom and top fills of [RM.49](../../assets/illustrations/create-cone-caps-light.webp). Both figures use dark vertex marks, solid mesh edges, inset dots, fine perimeters and filled arrowheads. | Pass |
| Fits the document | The image fits the 358 and 893 CSS px frames between the wall introduction and the caption. The open space at upper right corresponds to the closing face below. The lower b_0 clears the frame. | Pass |
| Reads on a phone | At 390 CSS px both panels fit together. The indices 1 and 7 and both heads beside rung 0 remain legible in grayscale without zoom. Only expanded code scrolls sideways, by 39 CSS px for the wall and 144 for the caps. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the isolated first quad | upper drawing | centred above the panel | Keep |
| t_1 | upper | start the descent on rung 1 | upper left vertex | above the left end of the top rim | Keep |
| t_0 | upper | end the ascent on rung 0 | upper right vertex | above the right end of the top rim | Keep |
| b_1 | upper | start the bottom return | lower left vertex | below the left end of the bottom rim | Keep |
| b_0 | upper | start and close segment 1 | lower right vertex | below the foot of rung 0 | Keep |
| After | lower | identify the drawing with the closing face | both quads | centred between the divider and the wall | Keep |
| t_1 | lower | match the descent on rung 1 | top of the left rung | above the left end of the top rim | Keep |
| t_0 | lower | end S0 and start C2 | single shared top vertex | above the middle rung between the two rim edges | Keep |
| t_7 | lower | turn onto the closing top edge | top of the right rung | above the right end of the top rim | Keep |
| b_1 | lower | match the first bottom return | foot of the left rung | below the left end of the bottom rim | Keep |
| b_0 | lower | start S0 and end C2 | single shared bottom vertex | below the middle rung at the low point of the rim | Keep |
| b_7 | lower | start and close the last quad | foot of the right rung | below the right end of the bottom rim | Keep |

## Clearance measurements

Across the overlap, count consecutive grayscale pixels of at least
210 out of 255 immediately beside each side of the rung. The minimum
on either side was 9 device pixels at 2× on the phone and 12 at 1×
on desktop. These counts measure the visible gaps in the captures.

Projecting the packed geometry to the 356 and 891 CSS px image
widths inside the borders gives the following distances to the
edge of rung 0. These exclude the widths of the marks.

| Mark on either side | Phone (CSS px) | Desktop (CSS px) |
|---|---:|---:|
| Arrowhead wing | 4.51 | 11.30 |
| Shaft | 10.00 | 25.04 |
| Start dot | 8.22 | 20.58 |

## Automated checks

The packed pair check verified the coordinates, outward normals,
face heads, directed loops, shared rung, unchanged arrow positions,
tints and label bounds. All eleven source snapshots match disk.
The render and WebP have identical pixels.

The strict site build passed. The side fence matches byte for byte.
All eight code blocks, four tables and previous links survive.
Each disclosure opened and closed independently at both widths.
