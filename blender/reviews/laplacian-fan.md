# Smooth Laplacian Vert §2 — the height of a fan

[Guide passage](../../operators/SMOOTH_LAPLACIAN_VERT.md#2-the-structural-picture) ·
[Light render](../../assets/illustrations/laplacian-fan-light.webp)

How far does the bump fall in one solve? Compare the centre dot
with the line through n0 and n3. Follow the six spokes back to the
same rim and check the label change from c to c'.

## Scene checks

Blender 5.3.0 verified the 68 objects of RM.100 Laplacian fan.
Only c moves. All 7 vertices, 12 edges, 6 faces and 18 loops
keep their IDs. Each spoke has two radial uses and each rim edge
one. Every face starts at c, visits the next rim vertex and its
clockwise predecessor, then returns to c. Both heading and seven
vertex labels per panel match the saved geometry. The published
WebP matches the rendered PNG pixel for pixel.

## Visual review

2026-12-30 — Ready. The illustration reviewer inspected the
1440 × 2592 WebP, the 780 × 1404 phone export and the built page
at 390 × 844 and 1440 × 2100 CSS px. The document reviewer confirmed
the figure, caption and original sketch agree with the solve in §2.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The centre stays halfway across the fan. Its height above the line through n0 and n3 halves in one solve. | Pass |
| Preserves the text diagram | The linked image has descriptive alt text and an italic caption. With images hidden, Text diagram reveals both drawings and the equation. The caption gives the worked heights. Closing restores the original view. | Pass |
| Keeps only needed text | The headings order the views. The seven names in each panel let readers match each spoke and identify the centre. | Pass |
| Identifies each label’s target | Each rim name sits outside its corner. Both centre labels sit below the dot between the lower spokes. | Pass |
| Uses spatial information | Both views keep n0 and n3 level at the same scale. In all four measurements below, the lower height is within 0.08 device pixels of half the upper height. | Pass |
| Shows the correct topology | Both panels have the same clockwise rim and six triangles. All seven vertices, twelve edges, six faces and eighteen loops survive. There is no edge from n0 to n3. See walks below. | Pass |
| Explains displaced geometry | Both views show the model positions without insets or display offsets. | N/A |
| Distinguishes different relationships | All six spokes stand apart in gray. Navy dots mark the junctions. No strokes cross. | Pass |
| Controls overlap | At L < 200 the apostrophe clears the spoke to n4 by 9 device columns on the phone and 11 on desktop in colour and gray. The gap is 9 at 780 px and 18 at full size. | Pass |
| Keeps identities and style consistent | Only c changes its displayed name. Opposite faces keep matching opaque tints in both panels, blue near RGB 203/226/241, violet 225/217/239 and mint 205/230/219. | Pass |
| Fits the document | The 358 × 643 and 893 × 1606 CSS px image boxes retain both headings and all corner names. The caption identifies the reference line. | Pass |
| Reads on a phone | At 390 CSS px, n1 and the apostrophe on c' remain legible without zoom. Only the expanded text diagram needs internal horizontal scrolling. | Pass |

Measure the centre dot above the mean height of n0 and n3 in
device pixels.

| Viewport width | Colour before → after | Gray before → after |
| --- | --- | --- |
| 390 CSS px at 2× | 122.94 → 61.45 | 122.91 → 61.38 |
| 1440 CSS px at 1× | 154.08 → 77.05 | 154.08 → 77.02 |

The rim runs n0 → n1 → n2 → n3 → n4 → n5 → n0 in both views.
The lower panel displays c as c'. The face walks by ID stay fixed.

| Face | Both panels |
| --- | --- |
| f0 | c → n1 → n0 → c |
| f1 | c → n2 → n1 → c |
| f2 | c → n3 → n2 → c |
| f3 | c → n4 → n3 → c |
| f4 | c → n5 → n4 → c |
| f5 | c → n0 → n5 → c |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Input | Initial fan | Centred above | Keep |
| n0 | Upper | Left height reference | Left dot | Left | Keep |
| n1 | Upper | First upper spoke | Upper left dot | Above left | Keep |
| n2 | Upper | Second upper spoke | Upper right dot | Above right | Keep |
| n3 | Upper | Right height reference | Right dot | Right | Keep |
| n4 | Upper | First lower spoke | Lower right dot | Below right | Keep |
| n5 | Upper | Second lower spoke | Lower left dot | Below left | Keep |
| c | Upper | Initial height | Hub | Below between lower spokes | Keep |
| After | Lower | One solve | Relaxed fan | Centred above | Keep |
| n0 | Lower | Left height reference | Left dot | Left | Keep |
| n1 | Lower | Fixed first upper spoke end | Upper left dot | Above left | Keep |
| n2 | Lower | Fixed second upper spoke end | Upper right dot | Above right | Keep |
| n3 | Lower | Right height reference | Right dot | Right | Keep |
| n4 | Lower | Fixed first lower spoke end | Lower right dot | Below right | Keep |
| n5 | Lower | Fixed second lower spoke end | Lower left dot | Below left | Keep |
| c' | Lower | Solved height | Same hub | Below between lower spokes | Keep |
