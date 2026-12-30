# RM.94 Find Doubles open seed

## Reading task

Why can seed 1 claim seed 0 in
[Find Doubles §4.1](../../operators/FIND_DOUBLES.md#41-the-flood-from-each-unclaimed-vert)?
Follow the two wires and compare vertex 2 with each circle.
Check the map against [§6](../../operators/FIND_DOUBLES.md#6-emitting-the-map-the-self-mapping-omission-rule).

The [light WebP](../../assets/illustrations/find-doubles-open-seed-light.webp)
and PNG measure 1440 × 2880. The phone preview measures 780 × 1560.
The built guide shows the figure at 358 × 714 and 893 × 1784 CSS px
including the border, in viewports of 390 × 844 and 1440 × 2100.
I checked both widths in colour and grayscale, then hid the image
and opened and reclosed the sketch.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Look first at 2. Its dot lies outside the first circle and inside the second. Though 1 lies in range of 0, no wire connects them directly. Only seed 1 can start along a wire. | Pass |
| Preserves the text diagram | The self-linked image names both wires and both tests in its alt text. The italic caption gives the strict threshold and the claims. With the image hidden, Text diagram opens only the original sketch, including all coordinates, distances and the map. The flood rule and visit order remain visible. | Pass |
| Keeps only needed text | Each heading identifies the origin. Each panel needs three numbers to distinguish the seed, the other endpoint and the common neighbour. | Pass |
| Identifies each label's target | The 0 and 1 sit below their own endpoints, slightly inward. The 2 sits to the right of the only junction. All three numbers clear both the wires and the circle. Each heading stands alone above its panel. | Pass |
| Uses spatial information | The two views keep the same scale and align each dot vertically with its other copy. The first arc passes below 2. The second passes above it. | Pass |
| Shows the correct topology | Both views have three dots, wires 0–2 and 1–2, and no face. Seed 0 cannot claim 2. Seed 1 follows 1–2, then reaches 0 along 2–0 and itself along 2–1. Both tests use origin 1 and can run in either order. The map `{0 → 1, 2 → 1}` omits the self-entry. Nothing moves, appears or disappears in the mesh. | Pass |
| Explains displaced geometry | There are no displaced dots, projections or insets. | N/A |
| Distinguishes different relationships | In grayscale the thin closed circle crosses the two thicker straight wires in the first view. Each wire runs through its crossing to a solid dot. Neither crossing has a dot. The caption identifies the circle as the strict distance limit. | Pass |
| Controls overlap | The tightest gap is between the lower circle and dot 2. Two clear device rows remain above the dot on the phone. The upper 2 and lower 0 are the closest labels to an arc. See the measurements below. | Pass |
| Keeps identities and style consistent | **Identity.** Both views use the sketch’s vertex numbers. The seed changes from 0 to 1. **Style.** The dark dots, slate input wires and pale divider agree with [Remove Doubles](../../assets/illustrations/remove-doubles-wires-light.webp). The headings name the two origins. There are no new wires to highlight and no face tints or arrows. | Pass |
| Fits the document | The full pair fits between the flood rule and the caption at both widths. The narrow 1 is clear of the rim. The empty side of each panel accommodates the shift in centre without moving the dots. | Pass |
| Reads on a phone | The dot at 2 in the lower panel is the hardest mark to separate from the circle. At 390 CSS px its entire top edge is visible without zoom. Only the open sketch scrolls sideways, by 220 CSS px to the ends of the notes. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Seed 0 | upper | identify the first origin | circle centred on 0 | centred above the first drawing | Keep |
| 0 | upper | locate the first seed | left endpoint of 0–2 | below and slightly right of its dot | Keep |
| 1 | upper | show a close vertex without a direct edge to 0 | right endpoint of 1–2 | below and slightly left of its dot, inside the rim | Keep |
| 2 | upper | find the neighbour out of range | junction of the two wires | right of the top dot, outside the rim | Keep |
| Seed 1 | lower | identify the new origin | circle centred on 1 | centred below the divider and above the second drawing | Keep |
| 0 | lower | locate the earlier seed still open | left endpoint of 0–2 | below and slightly right of its dot, inside the rim | Keep |
| 1 | lower | find the survivor reached on the return from 2 | right endpoint of 1–2 | below and slightly left of its dot | Keep |
| 2 | lower | find the first claim | junction of the two wires | right of the top dot, inside the rim | Keep |

## Visible clearances

The shortest line from dot 2 to the upper circle follows wire 0–2.
To see the opening between the wires, count clear rows below dot 2
in the upper view and above it in the lower view. In grayscale count
pixels brighter than 230 on a scale of 0 to 255. The phone uses
two device pixels per CSS pixel. Coordinates start at zero.

| Gap | Phone sample, device px | Phone, CSS px | Desktop sample, px | Desktop, CSS px |
|---|---|---:|---|---:|
| Dot 2 down to first circle | x = 421, y = 383–394 | 6 | x = 752, y = 413–427 | 15 |
| Dot 2 up to second circle | x = 418, y = 1079–1080 | 1 | x = 751, y = 1282–1284 | 3 |

On the phone the next column to the right, x = 422, catches the
sloping wire. Requiring luma of at least 240 leaves eight clear
rows there, y = 387–394, or 4 CSS px. Both counts measure vertical
openings. The shortest projected gaps appear separately below.

For the label bounds use ink darker than 175 and measure from
the nearest pixel edges. On the phone the lower 0 clears its
circle by 7.38 CSS px and the upper 2 by 7.43. On the desktop
the upper 2 is closest at 18.44 CSS px, followed by the lower 0
at 18.97. Including the lighter antialiasing pixels up to luma 239
still leaves 6.7 and 18.0 CSS px between the upper 2 and the arc.

## Automated scene and page checks

`test_section_circles` passed. The unit circles leave the incidence
unchanged. Both wires have empty radial cycles. The squared distances
from 0 and 1 to 2 are 1.17 and 0.90. From 1 to 0 the value is 0.81.

The light asset contains 96 scenes and eleven source snapshots
matching disk. On reopening, RM.94 passed `verify_pair`. Its 22
objects include eight text marks. The shortest projected gaps
between dot 2 and the saved circle strokes, allowing for the dot
radius and line thickness, are 17.82 and 4.42 px at full size,
4.40 and 1.09 CSS px on the phone and 11.02 and 2.74 CSS px on
the desktop, in panel order.

The WebP matches the PNG pixel for pixel. The strict site build
passed. The sketch and surrounding prose match the original.
At both widths the reclosed capture matches the closed capture
byte for byte.
