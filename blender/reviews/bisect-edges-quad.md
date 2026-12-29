# RM.42 Bisect edges quad

## Reading task

How many corners does face f have when one or all four edges of the
quad receive a single cut in [Bisect edges §2](../../operators/BISECT_EDGES.md#2-the-structural-picture)?
Find the large dot at m above and at m0 below. Follow both rims
through every dot to count five and eight corners.

Reviewed the [light WebP](../../assets/illustrations/bisect-edges-quad-light.webp)
at 1440 × 2016, the 780 × 1092 preview and the built guide at
390 × 844 and 1440 × 2100 CSS px in colour and grayscale. Checked
the expanded text diagram at both widths.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | One continuous fill occupies each rectangle. A single large dot breaks the bottom edge above. Below, every edge has a flat corner. | Pass |
| Preserves the text diagram | The self-linked image names all five midpoint labels in its alt text. The italic caption keys the headings to two selections on the original quad. Text diagram opens the full unchanged sketch. The triangle stays outside it. | Pass |
| Keeps only needed text | Before and After identify the two selections in the caption. The repeated corner names orient each walk. The midpoint names distinguish the two cases and f identifies the single face in each. | Pass |
| Identifies each label's target | Each vertex name sits outside its own dot, clear of the straight rim. Each f sits alone in the centre. No leaders are needed. | Pass |
| Uses spatial information | At the same scale m and m0 occupy the same bottom midpoint. The other three large dots below sit halfway along the right, top and left sides. | Pass |
| Shows the correct topology | Each selection keeps f and v0 through v3. Two pieces replace each selected side. Walk v0 → m → v1 → v2 → v3 → v0 above and v0 → m0 → v1 → m1 → v2 → m2 → v3 → m3 → v0 below. Neither interior has edges or vertices. | Pass |
| Explains displaced geometry | Neither view uses an inset or displaced geometry. | N/A |
| Distinguishes different relationships | In grayscale the larger dots and m labels mark the cuts. The straight lines through those dots distinguish flat corners from turns. | Pass |
| Controls overlap | The divider clears After by about 8 CSS px on the phone and 20 on desktop. The m0 label clears its dot by about 9 and 22 respectively. No strokes cross. | Pass |
| Keeps identities and style consistent | The four original vertex names and f stay fixed. Both panels use the same opaque pale blue fill (#CBE2F1) and slate edges (#647B91) as the RM.41 palette. | Pass |
| Fits the document | The figure fits the 358 and 893 CSS px frames without clipping. The space above the upper rim aligns the two views and accommodates m2 below. The caption follows both results. | Pass |
| Reads on a phone | At 390 CSS px the small corner dots and the digit in m1 remain clear without zoom or sideways movement. The wide text diagram scrolls within its own box. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | key the bottom selection | five-corner result | centred above | Keep |
| v0 | upper | start the walk | lower left dot | left | Keep |
| m | upper | locate the only split | bottom midpoint | below | Keep |
| v1 | upper | end the cut side | lower right dot | right | Keep |
| v2 | upper | follow the right side | upper right dot | right | Keep |
| v3 | upper | turn back to v0 | upper left dot | left | Keep |
| f | upper | identify the one face | uninterrupted fill | centre | Keep |
| After | lower | key the four-edge selection | eight-corner result | under divider above m2 | Keep |
| v0 | lower | match the start | lower left dot | left | Keep |
| m0 | lower | match m above | bottom midpoint | below | Keep |
| v1 | lower | turn up the right side | lower right dot | right | Keep |
| m1 | lower | locate the second split | right midpoint | right | Keep |
| v2 | lower | turn onto the top | upper right dot | right | Keep |
| m2 | lower | locate the third split | top midpoint | above | Keep |
| v3 | lower | turn onto the left side | upper left dot | left | Keep |
| m3 | lower | locate the last split before v0 | left midpoint | left | Keep |
| f | lower | confirm a single face | uninterrupted fill | centre | Keep |

## Automated checks

The isolated scene verified with 47 objects. The WebP matches the
rendered PNG. The packed scene preserves both rim walks, midpoint
positions, highlights and label lists. All eleven source snapshots
match disk.

The strict build passed. The original article text, both diagrams,
prior links and tables remain intact. Text diagram starts closed and
opens to a single code block at both widths.
