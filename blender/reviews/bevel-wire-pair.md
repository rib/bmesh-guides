# RM.25 Bevel wire pair

## Reading task

Which two ring vertices take the wire in the closest-pair example
in [Bevel §8.3.0.4](../../operators/bevel/08-03-00-04-wire-spokes.md),
point 3? Follow the heavy stroke from the two centres before the
cut to the closest flanks after it. Find the leg on ring B that an
independent scan would select.

Inspected the [light WebP](../../assets/illustrations/bevel-wire-pair-light.webp)
at 1440 × 2640 px and its 780 × 1430 phone preview. In the built list
the image inside the border measures 324 × 594 CSS px at 390 × 844 (2×)
and 835 × 1530 CSS px at 1440 × 2100 (1×). Checked color and grayscale.

## Incidence

The upper panel isolates the wire between A (1, 1) and B (1.5, 1.6).
Both centres disappear. The lower panel adds six ring vertices, six
perimeter edges, two triangular fills and their six loops. Both
triangles wind counterclockwise in the XY plane.

- A follows −y (1, 0.6) → +y (1, 1.4) → leg (0.6, 1) → −y.
- B follows +x (1.9, 1.6) → −x (1.1, 1.6) → leg (1.5, 1.2) → +x.

The edge `wire` now joins A +y to B −x. Neither face uses it.
The change in x is 0.1 and in y is 0.2, giving 0.05 squared.
From A +y to B leg the changes are 0.5 and −0.2, giving 0.29.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | One short dark segment joins the two flanks. The lower corner of B has only the two triangle sides. | Pass |
| Preserves the text diagram | The self-linked image has alt text and an italic caption. Text diagram opens to the original 505-byte fence. The table gives both flanks, the leg and both distances. The preceding paragraph gives the centres. | Pass |
| Keeps only needed text | Two headings separate stages. Two centre names and three candidate names distinguish the choices. | Pass |
| Identifies each label's target | The flank labels lie on different sides of the short wire, each next to a single corner. The leg label sits under the downward tip. | Pass |
| Uses spatial information | One scale keeps the original wire and shortened wire comparable. The B leg is farther across the gap from A +y than B −x is. | Pass |
| Shows the correct topology | The two walks above account for all six sides. The heavy stroke connects the triangles at two dots without continuing along either perimeter. | Pass |
| Explains displaced geometry | Both panels use the same plan view. No inset, projection line or exploded part appears. | N/A |
| Distinguishes different relationships | In grayscale the fills look similar. Their outlines, the heavier wire and the dots where three edges meet still identify both attachments. | Pass |
| Controls overlap | A +y clears the sloping side by 3.9 CSS px on the phone and 9.9 on desktop. The short wire spans about 48 CSS px between dot centres on the phone. No lines cross. | Pass |
| Keeps identities and style consistent | **Identity.** A and B identify each grid across both stages. The wire keeps its heavy stroke. **Style.** The opaque blue #CBE2F1 and lavender #E1D9EF follow RM.21. The highlighted wire follows RM.08. | Pass |
| Fits the document | The open space around the original wire preserves scale with the lower panel. The caption and disclosure stay inside point 3 before its concluding sentence. | Pass |
| Reads on a phone | Both panels fit together. The minus sign in B −x and the two ends of the wire remain distinct without zoom or sideways scrolling. | Pass |

## Label inventory

Gaps give phone and desktop clearance in CSS px. Measure each text
bounding box against the nearest mark in the grayscale captures,
using ink below 185/255 and divider below 235/255.

| Text | Panel | Value | Clarity | Position and gap | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identify input | Above both centres | Top centre, 45 / 116 | Keep for stage |
| A | Upper | Identify first grid | Lower endpoint | Left of dot, 8 / 22 | Keep for origin |
| B | Upper | Identify second grid | Higher endpoint | Right of dot, 10.5 / 28 | Keep for origin |
| After | Lower | Identify result | Above both fills | Below divider, 7 / 18 | Keep for stage |
| A +y | Lower | Find common choice | Upper tip of A | Left of dot, 3.9 / 9.9 | Keep for first flank |
| B −x | Lower | Locate closest flank | Left tip of B | Above dot, 9 / 23 | Keep for second flank |
| B leg | Lower | Locate alternative | Lowest point of B | Below dot, 9 / 23 | Keep for comparison |

## Automated checks

All 22 topology tests passed. Blender 5.3.0 verified the isolated
27-object scene and all 27 packed scenes. All 11 embedded sources match
disk. The saved wire has an empty radial and no entry at each stage.
Among the nine squared distances only A +y to B −x gives 0.05. The next
smallest is 0.29. The strict build passed. At both widths the image
links to itself, the disclosure starts closed and opens on click,
and the list contains points 1 through 5 in order.

## Review decisions · 2026-12-29

- **Illustration reviewer — Pass.** Eleven checks passed and one
  was inapplicable. Keep all seven labels. The wire ends remain
  distinct, and A +y clears the slope by 3.9 CSS px on the phone.
- **Document reviewer — Ready.** The closest of nine pairs and
  both empty wire radials agree with the figure. Both tables and
  the wording are intact. Points 3 through 5 remain in one list
  at both widths.

SPDX-License-Identifier: CC0-1.0
