# Bevel §7.10.1 — corner reaches on one spoke

[Guide passage](../../operators/bevel/07-10-edge-clamp-overlap.md#7101-the-visits) ·
[Light render](../../assets/illustrations/corner-reaches-light.webp)

When do the two reaches use the full length of 1–2? Trace the
offsets to each cross, then left to its ring. Read the spans
from opposite ends of the same intact spoke.

## Scene checks

Blender 5.3.0 verified all 202 objects in RM.103 Bevel corner
reaches. Both panels have face f with head L0. L0, L1, L2 and L3
start at 0, 1, 2 and 3 and use near, s, far and rim respectively.
The cropped face has one radial use per edge. The two states
have identical geometry and incidence. Both spans have length d.
The lower view retains distinct point IDs for the coincident
meets and feet. The thirteen text objects agree with the list
below. The lossless WebP matches the rendered pixels.

## Visual review

2026-12-30 — Ready. The illustration reviewer checked the
1440 × 2400 WebP, 780 × 1300 phone export and the built page
at 390 × 844 and 1440 × 2100 CSS px. All twelve checks passed
and all thirteen labels earned Keep. The published WebP matches
the measured sample byte for byte. The document reviewer confirmed
the walk, both measurement origins and the common midpoint against
the guide and its unchanged sketch.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The gap between the two left spans closes at d = 0.75. One tick marks their common end where the two feet coincide. | Pass |
| Preserves the text diagram | The linked image and alt text precede the italic caption and collapsed Text diagram. With images hidden, the two definitions in the sketch locate the reaches. The caption gives the walk, settings, symbols and sums. Closing restores the page at each width. | Pass |
| Keeps only needed text | The headings distinguish offsets. The numbered corners identify the visit. The three cross labels distinguish two meets from one shared position. | Pass |
| Identifies each label’s target | The numbers sit outside the corners. Each name sits to the right of its own cross, clear of both dashes. The equality sits beside the only lower cross. | Pass |
| Uses spatial information | At equal scale the two rings at ¼ and ¾ of 1–2 give way to one at ½. Above, the spans leave 189 and 237 device rows between them on phone and desktop. Below they meet. | Pass |
| Shows the correct topology | From +Z follow 0 → 1 → 2 → 3 → 0 clockwise in both panels. All four dots and sides survive. The line of s continues through each hollow ring. No split occurs. | Pass |
| Explains displaced geometry | Horizontal dashes carry each meet to its foot on 1–2. Thin ticks align each outer span with its own endpoint and foot. | Pass |
| Distinguishes different relationships | In gray the four solid dots stay distinct from the rings and crosses. The dashed lines meet at crosses inside the face. Thin ticks join the rings to heavier spans outside. | Pass |
| Controls overlap | The closest number, 0, clears its dot by at least 7 columns and 4 rows on the phone, 9 and 5 on desktop. The upper rings clear the spans by at least 37 and 47 columns and the crosses by 73 and 91. See measurements below. | Pass |
| Keeps identities and style consistent | The same corners and edges bound f in both panels. The pale blue fill retains its tint and opacity. Dashes, solid dots, rings and crosses match the measured sample. One lower ring and one cross show coincidence. | Pass |
| Fits the document | The 358 × 595 and 893 × 1487 CSS px image boxes contain every mark and heading. The floating phone control clears the image. The caption follows directly below. | Pass |
| Reads on a phone | At 390 CSS px both underscores, the equality and the thin middle tick remain clear without zoom. Only the expanded sketch scrolls horizontally. | Pass |

Use the centres of the dark pixel bounds (L < 80) of the dots
and rings. Compare the ring centre to the point at each fraction
from 1 toward 2, in device pixels. Colour and grayscale give
the same y readings.

| Width | Upper near y / expected | Upper far y / expected | Lower common y / expected |
| --- | --- | --- | --- |
| 390 CSS px at 2× | 573 / 572.75 | 382 / 382.25 | 1070.5 / 1070.5 |
| 1440 CSS px at 1× | 711 / 710.75 | 472.5 / 472.25 | 1334 / 1334.25 |

The largest horizontal error is 0.625 device pixels. At L < 180
each meet label clears the horizontal dashes by at least 14 rows
on the phone and 18 on desktop. The closest vertical dashes
leave 17 and 22 columns respectively.

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| d = 0.375 | Upper | Smaller offset | Separate reaches | Centred above | Keep |
| 0 | Upper | Near neighbour end | Lower right dot | Below right | Keep |
| 1 | Upper | Near origin v | Lower left dot | Below | Keep |
| 2 | Upper | Far origin w | Upper left dot | Above | Keep |
| 3 | Upper | Far neighbour end | Upper right dot | Above right | Keep |
| x_near | Upper | Meet near 1 | Lower cross | Above right | Keep |
| x_far | Upper | Meet near 2 | Upper cross | Below right | Keep |
| d = 0.75 | Lower | Limiting offset | Touching reaches | Centred above | Keep |
| 0 | Lower | Near neighbour end | Lower right dot | Below right | Keep |
| 1 | Lower | Near origin v | Lower left dot | Below | Keep |
| 2 | Lower | Far origin w | Upper left dot | Above | Keep |
| 3 | Lower | Far neighbour end | Upper right dot | Above right | Keep |
| x_near = x_far | Lower | Coincident meets | Common cross | Above right | Keep |
