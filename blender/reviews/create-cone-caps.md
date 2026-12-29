# RM.49 Create Cone caps

## Reading task

How do the triangles in the same sector of the two fans face outward
in [Create Cone §3](../../operators/CREATE_CONE.md#3-edge-and-face-construction)?
Match both centres and both rim edges across the panels. Compare the
two arrows on the right, then follow each boundary back to its centre.

Reviewed the [light WebP](../../assets/illustrations/create-cone-caps-light.webp)
at 1440 × 2304, the 780 px wide preview and nine built page captures.
At 390 × 844 and 1440 × 2100 CSS px the captures show colour, grayscale,
the caption and the open Text diagram with the image hidden. The
remaining phone capture shows the right end of the tuples.

## Boundary walks

The oblique view from above projects +Z upward. Both radii are 2.
At angles 0 and π/4 the two rim positions in the XY plane are (0, 2)
and (√2, √2). Each triangle has its centre at (0, 0) in that plane.
The bottom lies at z = −1.25 and the top at z = +1.25.

| Loop | Face | Outgoing edge | Start and end |
|---|---|---|---|
| B0 | bottom | bottom_0 | centre_bottom → b_0 |
| B1 | bottom | bottom_rim | b_0 → b_1 |
| B2 | bottom | bottom_1 | b_1 → centre_bottom |
| T0 | top | top_1 | centre_top → t_1 |
| T1 | top | top_rim | t_1 → t_0 |
| T2 | top | top_0 | t_0 → centre_top |

B0 → B1 → B2 → B0 follows centre_bottom → b_0 → b_1 → centre_bottom
clockwise. The normal points along −Z. T0 → T1 → T2 → T0 follows
centre_top → t_1 → t_0 → centre_top counterclockwise. The normal
points along +Z.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The two vertical arrows point in opposite directions. The bottom arrow runs down and the top arrow runs up, showing the reversal in the §3 tuples. | Pass |
| Preserves the text diagram | The self-linked image names both complete walks in the alt text. The italic caption identifies sector 0–1 of eight, the two drawing states and the outward normals. With the image hidden, the collapsed Text diagram opens to the two original tuples alone. The fan introduction and winding explanation remain outside it. | Pass |
| Keeps only needed text | Before and After distinguish the two drawings. The six names in each panel let the reader match centres and rim endpoints to the tuples at a = 1. No loop IDs or other labels compete with the arrows. | Pass |
| Identifies each label's target | Both headings centre over their panels. Each centre name ends just left of its dot. Rim names sit right of the endpoints, with index 0 above 1. All underscores clear the strokes and other labels. | Pass |
| Uses spatial information | Both panels keep the same view and scale. The top triangle stays above the bottom one. The two parallel rims let the reader compare direction from the same side. | Pass |
| Shows the correct topology | Both isolated centres and the four rim vertices survive, along with the two rim edges. Four spokes join each centre to its own two endpoints. The two faces have the six outgoing uses listed above. No element disappears and no line joins the fans. | Pass |
| Explains displaced geometry | The caption identifies each inset dot as the start of an arrow. Each dot lies inside its own corner and the arrow parallels its outgoing edge. A fine line continues to the next dot. | Pass |
| Distinguishes different relationships | In grayscale the dark mesh vertices remain distinct from the smaller inset dots. Filled arrowheads carry direction against the pale faces. The outer edges have no arrows. | Pass |
| Controls overlap | The sloping arrowheads come closest to a spoke at 2.74 and 6.84 CSS px on phone and desktop. Each rim arrow tip clears the next dot by 5.67 and 14.15. The nearest inset dots clear their rim vertices by 11.52 and 28.73. The closest label, centre_top, clears its vertex by 8.29 and 20.67. No strokes cross. | Pass |
| Keeps identities and style consistent | Each name stays with the same dot across the panels. The dark vertices, outer strokes, inset dots and filled arrows match the [terminal fan](../../assets/illustrations/bevel-terminal-fan-light.webp). The bottom and top fills use the same opaque blue `#CBE2F1` and violet `#E1D9EF` respectively. | Pass |
| Fits the document | The image fits the 358 and 893 CSS px frames between the fan introduction and the caption. The blank gaps between centres and rims above become the triangles below. All marks clear the frame. | Pass |
| Reads on a phone | At 390 CSS px the small rim indices and the tips beside the sloping spokes remain distinct without zoom. Only the expanded code block scrolls sideways, by 144 CSS px. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the drawing before the triangles | both isolated centres and rim edges | centred above both rows | Keep |
| centre_top | upper | locate the top fan origin | upper isolated dot | left of the dot at mid-height of the top rim | Keep |
| t_0 | upper | locate the lower index on the top rim | upper end of the top wire | right of the endpoint, above t_1 | Keep |
| t_1 | upper | locate the higher index on the top rim | lower end of the top wire | right of the endpoint, below t_0 | Keep |
| centre_bottom | upper | locate the bottom fan origin | lower isolated dot | left of the dot at mid-height of the bottom rim | Keep |
| b_0 | upper | locate the lower index on the bottom rim | upper end of the bottom wire | right of the endpoint, above b_1 | Keep |
| b_1 | upper | locate the higher index on the bottom rim | lower end of the bottom wire | right of the endpoint, below b_0 | Keep |
| After | lower | identify the drawing with triangles | both filled faces | centred below the divider and above the faces | Keep |
| centre_top | lower | start and close the top walk | left corner of the top triangle | left of the vertex where the two top spokes meet | Keep |
| t_0 | lower | end the upward rim walk | top triangle’s upper right vertex | right of the vertex, above t_1 | Keep |
| t_1 | lower | start the upward rim walk | top triangle’s lower right vertex | right of the vertex, below t_0 | Keep |
| centre_bottom | lower | start and close the bottom walk | left corner of the bottom triangle | left of the vertex where the two bottom spokes meet | Keep |
| b_0 | lower | start the downward rim walk | bottom triangle’s upper right vertex | right of the vertex, above b_1 | Keep |
| b_1 | lower | end the downward rim walk | bottom triangle’s lower right vertex | right of the vertex, below b_0 | Keep |

## Automated checks

The packed pair check verified the positions, loops, face heads,
normals, arrow geometry and label bounds. The clearances use projected
geometry at the two image widths. All eleven source snapshots match
disk. The rendered PNG and exported WebP have identical pixels.

The strict site build passed. The original fence matches byte for
byte. All eight code blocks, four tables and prior links survive.
Text diagram opened and closed at both widths.
