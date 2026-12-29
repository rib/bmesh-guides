# RM.05 L-shaped polygon

**Visual verdict — ready.** The illustration reviewer passed all 12 checks
on 2026-12-29 and kept all 17 label occurrences. Scene verification is
recorded separately.

## Reading task and sizes

In [§7.1, Inputs and outputs](../../BMESH_POLYGON_TRIANGULATION.md#71-inputs-and-outputs),
how does hint −1 change the walk around the same L, and why is 3 the only
reflex corner? Compare the two starts, follow each side through the return,
then follow the descent from 4 to 3 and the turn toward 2.

The reviewer inspected
[polygon-l-walk-light.webp](../../assets/illustrations/polygon-l-walk-light.webp)
at 1440 × 2940, the 780 × 1593 phone copy, and the figure and caption in
the guide. At 390 × 844 CSS pixels (2×), the artwork measured 356 CSS px
across, 358 including the borders. At 1440 × 1350 CSS pixels (1×), the
artwork measured 891 CSS px across.

## Checklist

| Check | Answer and observation | Result |
| --- | --- | --- |
| Supports the passage | The first clues are `0 start` above the divider and `5 start` below it. The arrows reverse around the same notch. Walking down from 4, the turn toward 2 is left at 3. The turns at 2, 1, 0, 5 and 4 are right. | Pass |
| Preserves the text diagram | The image links to the full WebP. Its alt text gives both starts, directions and the turn at 3. The italic caption explains reverse reading and unchanged geometry. The collapsed `Text diagram` preserves the original L verbatim before the pair table. With the image hidden, the coordinates and diagram place all six IDs, the table gives the full input cycle, and the hint rule, closing side and paragraph below the table give the reversed cycle and turns. | Pass |
| Keeps only needed text | The two headings distinguish the orders. Each view needs its own six indices and starting point to trace independently. `reflex` singles out the turn under discussion. There is no extra key or summary. | Pass |
| Identifies each label's target | Each number sits outside the L next to a single dark vertex. The two 3s occupy the open notch, clear of both adjoining strokes. Each note follows its numeral on the same baseline. No leader is needed. | Pass |
| Uses spatial information | The two equally scaled Ls align 4 above 3 and 2 to its right. The upper arrows go left then up at 3. The lower arrows go down then right. | Pass |
| Shows the correct topology | With x right and y up, both views place 0 at (0,0), 1 at (2,0), 2 at (2,1), 3 at (1,1), 4 at (1,2) and 5 at (0,2). Input runs 0 → 1 → 2 → 3 → 4 → 5 → 0 counter-clockwise. Hint −1 runs 5 → 4 → 3 → 2 → 1 → 0 → 5 clockwise. All six sides survive. No loop IDs are assigned to reversed steps. | Pass |
| Explains displaced geometry | Each small blue dot pairs with a nearby dark corner, and its arrow runs parallel to the outgoing side. At lower 3 the dot lies inside the face, down and left of the dark notch vertex. Its arrow runs toward 2. | Pass |
| Distinguishes different relationships | The unbroken outline has round vertices. The inset follows each side with a dot and filled arrowhead. Shape and the words `start` and `reflex` carry the distinction in grayscale. There are no separate key samples. | Pass |
| Controls overlap | The closest label gaps are below the bottom dots at 0 and 1, about 9 device pixels (4.5 CSS pixels) on the phone page. The lower 4 → 3 arrow tip clears the outgoing dot at 3 by about 17 device pixels. No crossings or shared strokes obscure a connection. | Pass |
| Keeps identities and style consistent | **Identity.** Indices stay fixed as in the ASCII. The two `start` notes mark the first coordinates of the orders named above them. **Style.** Both panels match [face-loop-light.webp](../../assets/illustrations/face-loop-light.webp) in dark vertex dots, gray outline and blue inset arrows with filled heads. Both panels and the reference have the same pale blue face tint, averaging about RGB (231, 240, 248) in clear 50 × 50 patches of the opaque WebPs. The bare indices follow §7.1. The rust words annotate the coordinate order and turn. | Pass |
| Fits the document | At 1440 and 390 CSS pixels the image follows the coordinate list and precedes the caption, collapsed diagram and table. The notch gives `reflex` room. No label or arrow is clipped. At desktop width scrolling down brings the whole lower panel above the page controls. | Pass |
| Reads on a phone | At 390 CSS pixels the stacked artwork spans 356 CSS pixels. The small `start` notes, minus sign and arrowhead descending into the notch remain legible. Both returns are visible without zoom or sideways scrolling. The floating control sits between the bottom labels. | Pass |

## Label inventory

| Text | Panel or location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Input order | Upper heading | Identifies the supplied order | Spans the upper L | Centered above 5 and 4 | Keep |
| 0 | Input | First index and return | Lower-left dot | Directly below | Keep |
| start | Input | Selects the first step | Paired only with 0 | Right of 0 below the base | Keep |
| 1 | Input | End of the long first step | Lower-right dot | Directly below | Keep |
| 2 | Input | Turn toward the notch | Rightmost upper dot of the foot | Directly right | Keep |
| 3 | Input | Locates the notch before reversal | Sole inward corner | Above and right in open space | Keep |
| 4 | Input | End of ascent from 3 | Top of the inner vertical | Directly above | Keep |
| 5 | Input | Last index before the return | Upper-left dot | Directly above | Keep |
| Walk for hint −1 | Lower heading | Connects reversal to the hint | Spans the lower L | Centered below the divider | Keep |
| 5 | Walk | First index and return | Upper-left dot | Directly above | Keep |
| start | Walk | Selects the reversed first step | Paired only with 5 | Right of 5 above the top edge | Keep |
| 4 | Walk | Start of descent to 3 | Top of the inner vertical | Directly above | Keep |
| 3 | Walk | Joins 4 → 3 to 3 → 2 | Sole inward corner | Above and right in the notch | Keep |
| reflex | Walk | Names the only left turn | Paired with 3, well short of 2 | Right of 3 above the horizontal side | Keep |
| 2 | Walk | Destination after the left turn | Outer end of the short horizontal | Directly right | Keep |
| 1 | Walk | Turn onto the base | Lower-right dot | Directly below | Keep |
| 0 | Walk | Last index before returning to 5 | Lower-left dot | Directly below | Keep |

SPDX-License-Identifier: CC0-1.0
