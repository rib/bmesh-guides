# RM.19 Bevel folded tee

## Reading task and sizes

Where does the shared sample land in the first folded tee row of
[Bevel §8.2.2.1](../../operators/bevel/08-02-02-01-profile-cell.md#8221-the-profile-cell-and-its-3-d-frame)?
Find the two proposed samples between `B_0` and `B_1`. Compare them
with the welded sample below.

The [light WebP](../../assets/illustrations/bevel-folded-tee-light.webp)
and source PNG measure 1440 × 1872 px. The phone PNG measures 780 × 1014 px.
The color and grayscale page captures use 390 × 844 CSS px (2×) and
1440 × 2100 CSS px (1×).

## Geometry and incidence

The view looks from +Z onto the XY plane. The first branch is
B = (0, 1, 0). The two-segment example uses ADJ, offset 0.25 and
profile 0.5. At t = 1, the angle is 45°. With B_0 = (−0.25, 0.25)
and B_1 = (0.25, 0), both candidates have x = 0.

| Panel | Path | Interior y | Edges |
|---|---|---|---|
| Before, spoke | B_0 → chord_1 → B_1 | 0.125 | spoke0, spoke1 |
| Before, branch | B_0 → arc_1 → B_1 | (1 − √2/2)/4 ≈ 0.07322 | branch0, branch1 |
| After, weld | B_0 → w_1 → B_1 | mean of the two inputs ≈ 0.09911 | weld0, weld1 |

The two candidate paths share only their endpoints. Tracing the upper
outline gives B_0 → chord_1 → B_1 → arc_1 → B_0. The paths describe the
two inputs to the weld in §8.3.0.3. No face spans the outline. Only
B_0 and B_1 survive in the lower view, with two new edges through w_1.
The fixture contains no faces, loops or radial entries.

## Checklist

| Check | Evidence | Result |
|---|---|---|
| Supports the passage | The upper dots sit one above the other. The sole interior dot below lies at the mean height relative to the same endpoints. | Pass |
| Preserves the text diagram | The self-link and alt text identify both paths and their midpoint. The italic caption names the input sources and first row. The table stays visible. The collapsed Text diagram keeps the whole 581-byte sentence including its original 373-byte fence. | Pass |
| Keeps only needed text | Two headings identify the weld stages. The four endpoint occurrences align the views and three interior labels distinguish inputs from output. | Pass |
| Identifies each label's target | The spoke label sits above the upper dot and the branch label below the lower dot, outside the gap. Each endpoint name aligns vertically with its dot. | Pass |
| Uses spatial information | The bend at arc_1 falls below the straight path. The unchanged ends provide a reference for the smaller bend at w_1. | Pass |
| Shows the correct topology | The paths above account for four input edges and two output edges. No line joins the candidate dots. The result has one open chain. | Pass |
| Explains displaced geometry | Both views have the same scale, projection and offset. No inset or displaced element appears. | N/A |
| Distinguishes different relationships | In grayscale the straight and bent paths remain distinct. The dots are darker and wider than the strokes, and the divider is pale. | Pass |
| Controls overlap | The closest label is w_1 beside the incoming edge, with 7.21 CSS px clear on the phone and 19.42 on desktop. The paths converge at the endpoints and never cross. The two sample dots have 23 CSS px clear between them on the phone and 57 on desktop. | Pass |
| Keeps identities and style consistent | **Identity.** B_0 and B_1 keep their names and relative positions. **Style.** Round dots (#213B54) and plain edges (#647B91) match RM.18. Neither figure uses face tints or arrows. | Pass |
| Fits the document | The image occupies 356 × 463 and 891 × 1158 CSS px inside its border. All nine labels fit with margins. The caption and disclosure follow the image. | Pass |
| Reads on a phone | Both panels and the caption fit without zoom or sideways scrolling. At one quarter and three quarters of the horizontal span, the paths have 13 and 13.5 CSS px of vertical clearance. The underscore and numeral in chord_1 remain clear. | Pass |

Measure from the full rectangular text bounds to the closest ink,
excluding occupied pixels. Use a grayscale threshold of 185/255 for
the strokes, dots and text, and 235/255 for the divider. Count blank
rows between the two candidate paths at the same x values in the
desktop image to get 33 CSS px on both sides.

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies the two inputs | Outside paths | Centered above them | Keep |
| `B_0` | Upper | Common start | Leftmost dot | Below left end | Keep |
| `chord_1` | Upper | Spoke sample | Dot on straight path | Above and right of dot | Keep |
| `arc_1` | Upper | Branch sample | Dot at bend | Below and left of dot | Keep |
| `B_1` | Upper | Common end | Rightmost dot | Above right end | Keep |
| After | Lower | Identifies the weld result | Below divider | Centered above path | Keep |
| `B_0` | Lower | Preserved start | Leftmost dot | Below left end | Keep |
| `w_1` | Lower | Shared midpoint | Only interior dot | Above and right of bend | Keep |
| `B_1` | Lower | Preserved end | Rightmost dot | Above right end | Keep |

## Automated checks

All 22 topology tests passed. The scratch scene verified 24 objects.
The packed scene's 11 embedded sources matched disk. Its nine labels,
edge pairs and sample coordinates matched the inventory and midpoint
calculation. The PNG and WebP differed at zero pixels. The strict site
build passed. Chromium checked the self-link, italic caption and
disclosure at both widths.

SPDX-License-Identifier: CC0-1.0
