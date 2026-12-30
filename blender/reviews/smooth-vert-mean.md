# Smooth Vertices §2 — four neighbours set the mean

[Guide passage](../../operators/SMOOTH_VERT.md#2-the-structural-picture) ·
[Light render](../../assets/illustrations/smooth-vert-mean-light.webp)

Which vertices set the new height of c? Follow the heavy edges
to n0, n1, n2 and n3. Compare the centre with the line through
n0 and n2. Check the four walks and the eight fixed outer dots.

## Scene checks

Blender 5.3.0 verified all 160 objects in RM.102 Smooth Vertices
mean. The two meshes share all 9 vertex, 12 edge, 4 face and 16
loop IDs. Only c moves. The four highlighted edges form its disk.
Each has two radial uses and each rim edge one. The saved outlines,
corner starts, directions and twelve strings match the fixture.
The lossless WebP matches the render pixel for pixel.

## Visual review

2026-12-30 — Ready. The illustration reviewer checked the
1440 × 2880 WebP, the 780 × 1560 phone export and the built page
at 390 × 844 and 1440 × 2100 CSS px. All twelve checks passed
and all twelve labels earned Keep. The document reviewer
confirmed the four walks and the worked mean agree with §2,
the caption and the original text diagram.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The four heavy edges meet at the raised dot. The same dot sits halfway between n0 and n2 below. No edge reaches from the centre to any outer corner. | Pass |
| Preserves the text diagram | The linked image has alt text and an italic caption. With images hidden, Text diagram reveals both crosses and the equation. The caption gives the grid, winding and worked heights. Reclosing restores the page at each width. | Pass |
| Keeps only needed text | The headings order the states. The ten vertex names match the two sketches. Each names a contributor or the centre. | Pass |
| Identifies each label’s target | Each n label sits outside the rim opposite a midpoint. The c and c' labels sit just below and right of the larger dot, inside the gap between the spokes and the lower right inset. | Pass |
| Uses spatial information | The equal views keep all eight outer dots within 0.25 device pixels of their panel positions. The centre rises a third of the way toward n1 in projection above and reaches the n0–n2 line below. | Pass |
| Shows the correct topology | All nine dots, twelve edges, four quads and sixteen directed uses survive. Every shared edge carries opposite arrows. See the four closed walks below. | Pass |
| Explains displaced geometry | Each inset dot sits inside the quad near its own mesh corner. Its arrow runs parallel to the outgoing edge. The thin continuation reaches the next start. | Pass |
| Distinguishes different relationships | In gray the heavy spokes join larger mesh dots, thin strokes form the rim, and arrowheads on separate insets show winding. No crossing or diagonal suggests another neighbour. | Pass |
| Controls overlap | The c' label clears the downward spoke by 7 and 9 columns, the apostrophe clears the right spoke by 7 and 10 rows. The upper left arrow pointing left clears the rim by 10 and 12 rows. See the shared edge check below. | Pass |
| Keeps identities and style consistent | Identity follows the same dot from c to c'. In both views f0 and f3 have blue arrows, f1 violet and f2 green. All four faces omit fills. Starts and arrowheads retain their shapes. | Pass |
| Fits the document | Both panels fit the 358 × 714 and 893 × 1784 CSS px boxes. No heading or label is clipped. The floating phone button stays clear of the grid and the names. | Pass |
| Reads on a phone | At 390 CSS px the apostrophe and the opposing uses of the short c–n1 edge remain distinct without zoom. Only the expanded sketch scrolls sideways. | Pass |

Measure the centre above the average y of n0 and n2 in device pixels.
The first rise should equal one third of the rise of n1. The
second should be zero.

| Width | Colour before → after | Gray before → after | Expected before |
| --- | --- | --- | --- |
| 390 CSS px at 2× | 86.43 → −0.26 | 86.43 → −0.28 | 86.67 |
| 1440 CSS px at 1× | 108.01 → −0.46 | 108.01 → −0.46 | 108.38 |

At L < 200, the closest opposing arrows flank c–n0 in the upper
panel. A vertical scan leaves 72 rows between them on the phone
and 91 on desktop, including the heavy edge. The upper arrowhead
clears the edge by 11 and 14 rows respectively. The two insets
on each vertical spoke sit farther apart.

## Face walks

Follow each counterclockwise walk in both panels. The lower view
labels c as c'. Each arrow starts at the inset dot for its corner.

| Face | Both views |
| --- | --- |
| f0 | c → n1 → upper left → n0 → c |
| f1 | c → n2 → upper right → n1 → c |
| f2 | c → n3 → lower right → n2 → c |
| f3 | c → n0 → lower left → n3 → c |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Input | Raised grid | Centred above | Keep |
| n0 | Upper | Left contributor | Left midpoint | Left | Keep |
| n1 | Upper | Upper contributor | Top midpoint | Above | Keep |
| n2 | Upper | Right contributor | Right midpoint | Right | Keep |
| n3 | Upper | Lower contributor | Bottom midpoint | Below | Keep |
| c | Upper | Original height | Raised centre | Below right | Keep |
| After | Lower | Result of one pass | Flat grid | Centred above | Keep |
| n0 | Lower | Left height reference | Fixed left midpoint | Left | Keep |
| n1 | Lower | Upper spoke endpoint | Fixed top midpoint | Above | Keep |
| n2 | Lower | Right height reference | Fixed right midpoint | Right | Keep |
| n3 | Lower | Lower spoke endpoint | Fixed bottom midpoint | Below | Keep |
| c' | Lower | Mean position | Same centre | Below right | Keep |
