# RM.26 Bevel wire tie

## Reading task

Which four flanks receive the two wires in the mirrored example
in [Bevel §8.3.0.4](../../operators/bevel/08-03-00-04-wire-spokes.md),
point 3? Trace the original wire from A to B, then read the signs
at the ends of the two heavy lines between the triangular fills.

Inspected the [light WebP](../../assets/illustrations/bevel-wire-tie-light.webp)
at 1440 × 1440 px and the 780 × 780 phone preview. The image inside
the border on the built page measures 324 × 324 CSS px at 390 × 844
(2×) and 835 × 835 CSS px at 1440 × 2100 (1×). Checked both widths
in color and grayscale.

## Incidence

The upper panel isolates the wire from A (1, 1) to B (4, 1).
The cut consumes both centres and the original wire. The lower
panel shows six vertices and two triangular fills, each with three
edges and three loops. In the XY plane they run counterclockwise.

- A follows −y (1, 0.75) → +y (1, 1.25) → leg (0.75, 1) → −y.
- B follows +y (4, 1.25) → −y (4, 0.75) → leg (4.25, 1) → +y.

The two visits in this measurement add separate wires. A’s visit
joins A −y to B −y. B’s visit joins B +y to A +y. Each has
squared length 9. The fills share no edge and neither uses a wire.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The single horizontal wire gives way to two equal wires. Each ends on its own two flanks. | Pass |
| Preserves the text diagram | The image links to itself with alt text and an italic caption. Text diagram opens to the original 547-byte fence. The table gives both pairs and the following paragraph assigns the visits. | Pass |
| Keeps only needed text | The two headings separate the stages. A and B locate the centres. Four names identify the chosen flanks. | Pass |
| Identifies each label's target | Each name sits directly above or below one dot. The two outer leg dots lie farther from the labels. | Pass |
| Uses spatial information | Each centre aligns with its two replacement flanks. The wires share an x range and differ in height. | Pass |
| Shows the correct topology | The walks above close on the two outer triangles. The top and bottom wires each meet two different dots. Only the triangles have a tint. | Pass |
| Explains displaced geometry | Both panels use one plan scale. There are no displaced marks. | N/A |
| Distinguishes different relationships | In grayscale the thin triangle sides remain distinct from the heavy wires. The gap matches the background and the four signs remain clear. | Pass |
| Controls overlap | Both +y labels clear the dots by 5.5 CSS px on the phone and 15 on desktop. No edges cross. The wires have 37.5 and 97 CSS px of clear space between them at midspan. | Pass |
| Keeps identities and style consistent | **Identity.** A stays left and B right. Each visit creates a separate edge. **Style.** RM.25 uses the same opaque blue #CBE2F1 for A and lavender #E1D9EF for B, with heavy dark wires. | Pass |
| Fits the document | Both stages fit above the caption at either width. The open space above isolates the single wire at the same scale as the two below. | Pass |
| Reads on a phone | Even the short vertical strokes on the two plus signs are distinct. The two triangles and four attachment points fit without zoom or sideways scrolling. | Pass |

## Label inventory

Gaps are in CSS px, phone / desktop. Measure each label's rectangular
bounds against the nearest mark in the grayscale captures. Count ink
below 185/255 and divider below 235/255. At the centre column count
the clear rows between the two heavy wires.

| Text | Panel | Value | Clarity | Position and gap | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identify input | Over the single wire | Top centre, 73 / 187 | Keep for stage |
| A | Upper | Locate first centre | Left end | Above dot, 9 / 22 | Keep for grid identity |
| B | Upper | Locate second centre | Right end | Above dot, 9 / 22 | Keep for grid identity |
| After | Lower | Identify result | Over both wires | Below divider, 7 / 18 | Keep for stage |
| A +y | Lower | Left end of B’s choice | Upper left flank | Above dot, 5.5 / 15 | Keep for upper pair |
| B +y | Lower | Right end of B’s choice | Upper right flank | Above dot, 5.5 / 15 | Keep for upper pair |
| A −y | Lower | Left end of A’s choice | Lower left flank | Below dot, 7 / 19 | Keep for lower pair |
| B −y | Lower | Right end of A’s choice | Lower right flank | Below dot, 7.5 / 19 | Keep for lower pair |

## Automated checks

All 22 topology tests passed. Blender 5.3.0 verified the isolated
29-object scene and all 28 packed scenes. All 11 embedded sources
match disk. Only the wires have empty radials and no entry.
Of nine squared distances, two equal 9 and the next is 9.25.
The strict site build passed. At both widths the browser opened
the mirrored and closest-pair tables independently in point 3.
The five items remained in one ordered list.

## Review decisions · 2026-12-29

- **Illustration reviewer — Pass.** Eleven checks passed and one
  was inapplicable. Keep all eight labels. On the phone the wires
  have 37.5 CSS px between them and every label clears its nearest
  mark by at least 5.5 CSS px.
- **Document reviewer — Ready.** Both minimum pairs match the
  measured visits. Both wires have empty radials. The two tables
  open independently in point 3 and all five items stay in order
  at both widths.

SPDX-License-Identifier: CC0-1.0
