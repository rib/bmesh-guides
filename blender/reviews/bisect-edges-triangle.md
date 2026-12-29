# RM.43 Bisect edges triangle

## Reading task

Where are the four and six corners of face f in the triangle example in
[Bisect edges §2](../../operators/BISECT_EDGES.md#2-the-structural-picture)?
Match the base midpoints m and m0. Find m1 on the right slope and
m2 on the left in the lower view.

Reviewed the [light WebP](../../assets/illustrations/bisect-edges-triangle-light.webp)
at 1440 × 2016, the 780 × 1092 preview and the built guide at
390 × 844 and 1440 × 2100 CSS px in colour and grayscale. Checked
the expanded text diagram at both widths.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The single filled triangle has a large dot on the base in both views. The lower view adds a large dot on each slope. | Pass |
| Preserves the text diagram | The image links to itself. Its alt text locates each midpoint. The italic caption keys Before and After to independent selections on the original triangle. Each Text diagram opens its own unchanged sketch and leaves the following paragraph visible. | Pass |
| Keeps only needed text | The headings distinguish the selections. Each repeated v label anchors a turn and f identifies the one face. The m labels identify which edges were cut. | Pass |
| Identifies each label's target | The m1 and m2 labels sit outside their respective slopes, clear of the lines and dots. The base names flank the endpoints or sit below the midpoint. Both apex labels clear their headings. No leaders are needed. | Pass |
| Uses spatial information | The same scale and alignment place m and m0 halfway along the same base. The two new dots below sit halfway up the slopes at the same height. | Pass |
| Shows the correct topology | Both results retain v0, v1, v2 and face f. Each selected side becomes two pieces. Follow v0 → m → v1 → v2 → v0 above and v0 → m0 → v1 → m1 → v2 → m2 → v0 below. Both interiors are clear of edges and vertices. | Pass |
| Explains displaced geometry | Neither view displaces geometry or uses an inset. | N/A |
| Distinguishes different relationships | In grayscale the dark dots stand out from the rim. The larger midpoint dots divide straight strokes. The smaller dots mark changes in direction. | Pass |
| Controls overlap | The divider clears After by about 8 CSS px on the phone and 21 on desktop. The closest vertical gap between a mark and its label is below the m0 dot, about 9 and 22 respectively. No strokes cross. | Pass |
| Keeps identities and style consistent | Each v label tracks the same position. The face keeps its name and tint. The opaque pale blue fill (#CBE2F1) and slate edges (#647B91) match the quad in RM.42. | Pass |
| Fits the document | Both views fit the 358 and 893 CSS px frames without clipping. The space outside the slopes holds m1 and m2. The heading and v2 remain distinct above the apex. | Pass |
| Reads on a phone | At 390 CSS px the small corner dots and the digits of m1 and m2 remain clear without zoom or sideways movement. The expanded sketch scrolls within its own box. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | key the base selection | four-corner result | centred above v2 | Keep |
| v0 | upper | start the walk | left base dot | left | Keep |
| m | upper | locate the only split | base midpoint | below | Keep |
| v1 | upper | end the cut side | right base dot | right | Keep |
| v2 | upper | turn back to v0 | apex dot | above | Keep |
| f | upper | identify the one face | uninterrupted fill | inside above base | Keep |
| After | lower | key the three-edge selection | six-corner result | under divider above v2 | Keep |
| v0 | lower | match the start | left base dot | left | Keep |
| m0 | lower | match m above | base midpoint | below | Keep |
| v1 | lower | turn up the right slope | right base dot | right | Keep |
| m1 | lower | locate the second split | right midpoint | above right | Keep |
| v2 | lower | turn onto the left slope | apex dot | above | Keep |
| m2 | lower | locate the last split before v0 | left midpoint | above left | Keep |
| f | lower | confirm a single face | uninterrupted fill | inside above base | Keep |

## Automated checks

The isolated scene verified with 38 objects. The WebP matches the
rendered PNG. The packed scene preserves both rim walks, midpoint
positions, highlights and label lists. All eleven source snapshots
match disk.

The strict build passed. The original article text, both sketches,
previous links and tables remain intact. At both widths all four
combinations of open and closed disclosures leave the next paragraph
visible without widening the page.
