# Transform §2 — the same quad at two positions

[Guide passage](../../operators/TRANSFORM.md#2-the-structural-picture) ·
[Light render](../../assets/illustrations/transform-quad-light.webp)

How can a reader see both the doubled width and the one-unit rise?
Follow 0 → 1 → 2 → 3 → 0 in each panel, then locate (0, 1)
on the two fixed scales. Check which vertex occupies it.

## Scene checks

Blender 5.3.0 verified all 58 objects of `RM.98 Transform quad` in
the saved light pair. In the packed asset, both panels have four
vertices, four edges, one face and four loops. L0 through L3 follow
the same corners and return to L0. Every edge has one radial use.
The coordinates follow (x, y, z) → (2x, y + 1, z). The ruler
points stay fixed. Both views have four corner labels, six tick
labels and one heading. The exported WebP matches the rendered PNG
pixel for pixel.

## Visual review

2026-12-30 — Ready. The illustration reviewer inspected the 1440 × 2880
WebP, the 780 × 1560 phone export and the built page in colour and
grayscale at 390 × 844 CSS px (2×) and 1440 × 2100 CSS px (1×).
Eleven checks passed. One did not apply. The documentation reviewer
confirmed the map, all four corner identities and the text equivalent
at both widths.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | Edge 0–1 spans one interval at y = 0 above and two at y = 1 below. Each face is one interval high. | Pass |
| Preserves the text diagram | The self-link opens the WebP. The alt text gives both changes and the italic caption distinguishes ticks from IDs. With images hidden, Text diagram reveals both coordinate lists and drawings in the unchanged 435-byte fence. The following counts, loop order and +Z normal remain visible. | Pass |
| Keeps only needed text | The headings order the states. The four corner IDs track the same vertices through the move. Both copies of each scale anchor the comparison. | Pass |
| Identifies each label’s target | Each inside number sits beside one solid dot. Each outside number aligns with one tick. Neither set touches a stroke. | Pass |
| Uses spatial information | Equal tick spacing shows 3 at (0, 1) before and 0 there after. The same left edge now reaches (0, 2). | Pass |
| Shows the correct topology | In both panels f follows 0 → 1 → 2 → 3 → 0 counterclockwise. The edge order is e0 → e1 → e2 → e3 → e0 and the loop order is L0 → L1 → L2 → L3 → L0. All elements survive. None are added. | Pass |
| Explains displaced geometry | All four dots show the actual positions. There is no display offset, inset or exploded view. | N/A |
| Distinguishes different relationships | Even in gray the heavy boundary and solid corner dots stand apart from the thin rulers and dotless ticks. | Pass |
| Controls overlap | The tightest gap is between the upper x scale and divider. The 0 clears it by 11 device rows on the phone and 13 on desktop. No strokes cross. See measurements below. | Pass |
| Keeps identities and style consistent | Each ID stays beside the same corner. Both panels use the same dark outline, dots and opaque blue face (RGB 203, 226, 241). | Pass |
| Fits the document | At 358 × 714 and 893 × 1784 CSS px both rulers fit. The empty intervals above and below the quad show the one-unit rise. Scrolling down reveals the caption. | Pass |
| Reads on a phone | At 390 CSS px even the lower x tick 2 clears the floating button with the image just below the header. No zoom or sideways scrolling is needed to read the figure. | Pass |

At luminance below 240 the upper x labels 0, 1 and 2 each clear
the divider by 11 device rows (5.5 CSS px) on the phone. On desktop
the gaps are 13, 14 and 14 rows. The 0 clears its tick by 15 and
19 rows respectively. The minimum divider gap measures 12 rows in
the phone export and 22 at full size. With the image top at 54 CSS px
on the phone, the lower x label 2 ends at device row 1521. There
are 25 clear rows before the floating button border at 1547.

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Input | Unit square | Centred above | Keep |
| 0 | Upper | Start of walk | Dot at (0, 0) | Inside lower left | Keep |
| 1 | Upper | Original width | Dot at (1, 0) | Inside lower right | Keep |
| 2 | Upper | Original far corner | Dot at (1, 1) | Inside upper right | Keep |
| 3 | Upper | Future position of 0 | Dot at (0, 1) | Inside upper left | Keep |
| 0 | Upper | Left side | x tick 0 | Below left tick | Keep |
| 1 | Upper | Right side | x tick 1 | Below middle tick | Keep |
| 2 | Upper | Future width | x tick 2 | Below right tick | Keep |
| 0 | Upper | Original base | y tick 0 | Left of bottom tick | Keep |
| 1 | Upper | Original top | y tick 1 | Left of middle tick | Keep |
| 2 | Upper | Future top | y tick 2 | Left of top tick | Keep |
| After | Lower | Result | Transformed rectangle | Centred below divider | Keep |
| 0 | Lower | Start at the old position of 3 | Dot at (0, 1) | Inside lower left | Keep |
| 1 | Lower | Doubled width | Dot at (2, 1) | Inside lower right | Keep |
| 2 | Lower | New far corner | Dot at (2, 2) | Inside upper right | Keep |
| 3 | Lower | Raised top | Dot at (0, 2) | Inside upper left | Keep |
| 0 | Lower | Left side | x tick 0 | Below left tick | Keep |
| 1 | Lower | Original width | x tick 1 | Below middle tick | Keep |
| 2 | Lower | Right side | x tick 2 | Below right tick | Keep |
| 0 | Lower | Original base | y tick 0 | Left of bottom tick | Keep |
| 1 | Lower | Raised base | y tick 1 | Left of middle tick | Keep |
| 2 | Lower | Raised top | y tick 2 | Left of top tick | Keep |

SPDX-License-Identifier: CC0-1.0
