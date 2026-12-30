# RM.97 Solidify wings

## Reading task

Why do the coplanar wings reinforce each other when they use
the same spine in opposite directions? In
[Solidify §7.4](../../operators/SOLIDIFY.md#74-non-manifold-region-edges),
follow each winding before the flip, then find the second use
of 0→1 on the perpendicular wing.

The illustration and documentation reviewers found the figure ready.
The twelve checks cover the light render and [WebP](../../assets/illustrations/solidify-wings-light.webp)
at 1440 × 2880, the 780 × 1560 preview and the built passage at
390 × 844 and 1440 × 2100 CSS px in colour, in grayscale and with
images hidden. The reference is the
[radial book](../../assets/illustrations/edge-radial-light.webp).

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The heavy spine draws the eye to two opposing arrows above. Each circuit runs counterclockwise as seen from +z. The extra circuit below also goes from 0 to 1. | Pass |
| Preserves the text diagram | The image links to itself. The alt text identifies the panels and three directions. The italic caption identifies the outer pairs and explains the crossings. Text diagram opens just the original three rows. The spine coordinates, input normals, wall table and sum stay in the prose outside it. | Pass |
| Keeps only needed text | Two headings distinguish the subsets of the input. Fourteen numerals connect the dots to the three coordinate rows, including the six vertices held fixed. | Pass |
| Identifies each label's target | Each numeral is next to one exterior dot. Even 0, closest to the diagonal toward 2, clears the stroke in both views. No leaders are needed. | Pass |
| Uses spatial information | The same near-horizontal spine separates 2–3 at lower right from 4–5 at upper left. The lower panel shows the third reach to 6–7 at upper right without moving either of the first two. | Pass |
| Shows the correct topology | The five walks below each return to 0. Wing 2 adds two vertices, three edges, one face and four loops. Only 0–1 has multiple uses. The three edges from 0 to 2, 4 and 6 each have one. | Pass |
| Explains displaced geometry | Each dot on an inset starts the arrow parallel to the spine. Thin sides follow the outer edges back to the dot. The caption explains the deeper inset on wing 2. | Pass |
| Distinguishes different relationships | In grayscale the heavy spine, medium outer edges, filled arrows and thin chevrons remain distinct. Follow 0–6 across 1–5 without a vertex. No key, radial order or entry pointer is shown. | Pass |
| Controls overlap | The nearer 0→1 head clears the other shaft and the spine. The crossing of 0–6 with the rear arrow falls on its shaft, clear of both dot and head. See the measured gaps below. | Pass |
| Keeps identities and style consistent | Identities stay fixed at vertices 0–5. The radial book’s dot, filled arrow, open chevrons and three face colours carry over. See the opacity and outline comparison below. | Pass |
| Fits the document | Both panels fit between the page margins at each width. Both headings clear the outer numerals. The same scale leaves room above the first pair for the added wing below. | Pass |
| Reads on a phone | In the 390 CSS px viewport the lighter arrow above the spine remains traceable through wing 2. The small chevrons on the long sides and the short return 7→6 are visible without zoom or horizontal scrolling. | Pass |

## Walks before the flip

| Panel | Wing | Closed vertex walk | Spine loop | Normal |
| --- | --- | --- | --- | --- |
| Coplanar pair | 0 | 0→2→3→1→0 | W0_10 from 1 | +z |
| Coplanar pair | 1 | 0→1→5→4→0 | W1_01 from 0 | +z |
| Whole input | 0 | 0→2→3→1→0 | W0_10 from 1 | +z |
| Whole input | 1 | 0→1→5→4→0 | W1_01 from 0 | +z |
| Whole input | 2 | 0→1→7→6→0 | W2_01 from 0 | +x |

The blue, violet and green tints follow face order as in the radial
book. The paired views use opacity 0.33 throughout. The book uses
0.44. The lighter fill keeps the rear arrow visible where the green
face covers it. A common slate outline makes the thin chevrons
legible in grayscale. The wing colours remain on the filled arrows
and their dots. Samples inside the blue and violet faces in both
views give RGB (236, 243, 249) and (242, 240, 248). The green
face gives (236, 244, 242) away from the overlap. The corresponding
book samples are (229, 239, 247), (239, 237, 247) and (232, 242, 239).
The caption explains the winding marks.

## Clearance

The closest text bounds in both panels are the lower right of 0
beside edge 0–2. Measuring the gap from the full ink rectangle to
the nearest stroke gives 6.40 px at full size, 1.41 CSS px on the
phone and 4.24 CSS px on desktop. The curved digit leaves more
white space than its rectangle. The closest visible numeral ink
is on the lower 1 beside 1–7, with about 3.5 CSS px on the phone
and 8.5 CSS px on desktop.

The closest projected uses occur at the upper corner of wing 1’s
arrowhead beside wing 2’s shaft. In the full render the two shafts
are 41.87 px apart along their common perpendicular. Subtracting
the head half-width of 18.63 px and the shaft radius of 4.95 px
leaves 18.29 px. The two heads are offset along the spine. The
start dots are clear of the opposite heads.

| Visible gap beside a head | Full px | Phone CSS px | Desktop CSS px |
| --- | ---: | ---: | ---: |
| Wing 1 to wing 2 shaft | 18 | 4 | 11 |
| Wing 1 to heavy spine | 19 | 4.5 | 12 |
| Wing 0 to heavy spine | 29 | 6.5 | 18 |

The table counts clear pixels with luminance of at least 218 on a
scale of 0–255. Each value takes the shortest gap across vertical
cuts at the nearest head corner in colour and grayscale. The
smallest gap between uses spans eight device pixels on the phone.

## Text inventory

| Text | Panel | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Coplanar pair | Upper | Isolates the reinforcing faces | Both quads | Centred above them | Keep |
| 0 | Upper | Common start | Left spine end | Below | Keep |
| 1 | Upper | Start of 1→0 | Right spine end | Above right | Keep |
| 2 | Upper | First step from 0 on wing 0 | Lower tip | Below left | Keep |
| 3 | Upper | Turn toward 1 | Rightmost tip | Right | Keep |
| 4 | Upper | Return to 0 on wing 1 | Leftmost tip | Left | Keep |
| 5 | Upper | First turn after 1 | Upper tip | Above left | Keep |
| Whole input | Lower | Identifies all three input faces | Entire T-junction | Centred above it | Keep |
| 0 | Lower | Origin of three boundary edges | Left spine end | Below | Keep |
| 1 | Lower | End of both 0→1 uses | Right spine end | Above right | Keep |
| 2 | Lower | End of boundary edge 0–2 | Lower tip | Below left | Keep |
| 3 | Lower | Turn toward 1 on wing 0 | Rightmost tip | Right | Keep |
| 4 | Lower | End of boundary edge 0–4 | Leftmost tip | Left | Keep |
| 5 | Lower | End of edge crossing 0–6 | Upper left wing’s high corner | Above left | Keep |
| 6 | Lower | End of boundary edge 0–6 | Left end of 6–7 | Above left | Keep |
| 7 | Lower | Turn toward 6 on wing 2 | Right end of 6–7 | Above right | Keep |

## Scene and page checks

The packed light scene passed `verify_pair`. Its snapshots agree
with the fixture. The counts of vertices, edges, faces and loops
are 6, 7, 2 and 8 above and 8, 10, 3 and 12 below. Cross products
of the first two sides of each walk give the stated normals.
The eleven embedded sources match disk.

The WebP matches the rendered PNG in RGB. The original 200-byte
fence and surrounding text match the guide before placement.
With images hidden the reclosed capture matches the closed one
byte for byte at each width. Only the code block needs horizontal
scrolling to read the last coordinates on the phone.

SPDX-License-Identifier: CC0-1.0
