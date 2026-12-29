# RM.82 Triangle Fill hole

## Reading task

Which side of p–r gains a triangle in step 4 of the
[Triangle Fill sweep](../../operators/TRIANGLE_FILL.md#124-the-sweep)?
Look for the narrow triangle Cpr beside the empty hole. Trace the six
triangles in the order given by the table below the figure.

Reviewed the 1440 × 2880 render and
[lossless WebP](../../assets/illustrations/triangle-fill-hole-light.webp),
the 780 px preview and the built page in colour and grayscale at
390 × 844 and 1440 × 2100 CSS px. Checked the text with images hidden.

## Walks in the sweep frame

A–B–C–A encloses p–q–r–p. Each original edge becomes a boundary
with one face. Each new edge belongs to two triangles that use
it in opposite directions. Read these walks clockwise in the
sweep frame.

| Step | Walk from the head | Original side |
| --- | --- | --- |
| 2 | C → A → p → C | C–A |
| 3 | p → A → B → p | A–B |
| 4 | C → p → r → C | p–r |
| 5 | q → p → B → q | q–p |
| 6 | r → q → B → r | r–q |
| 7 | C → r → B → C | B–C |

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The light centre has three thin sides. To the left of p–r two heavy edges run to C, closing only the triangle outside the hole. | Pass |
| Preserves the text diagram | The linked image names both wires and the empty centre. The italic caption traces step 4. Text diagram opens only the original sketch with its vertex order and fan lists. With images hidden, the coordinates and seven steps still give the wires, splice and all six walks above. | Pass |
| Keeps only needed text | The two stage labels distinguish the inputs from the result. The six letters in each view locate the corners named in the step table. | Pass |
| Identifies each label's target | A, B and C sit beyond the outer edges. The lowercase names sit outside the inner triangle beside their dots. The p label sits above p–B and q clears r–B. No leaders are needed. | Pass |
| Uses spatial information | Both views align p vertically with its copy. In the lower view A–p marks the first splice. At C the edges lead to A, p, r and B in that order. | Pass |
| Shows the correct topology | All six vertices and both closed wires survive. Six new edges divide the band into the six triangles above. None crosses p–q–r–p. No entry or loop markers appear. | Pass |
| Explains displaced geometry | The two panels use the same sweep coordinates and scale. No element is displaced. | N/A |
| Distinguishes different relationships | In grayscale, the two thin boundaries still enclose the six heavy joins. The background inside pqr matches the blank exterior. No key is needed. | Pass |
| Controls overlap | The closest label to a stroke is p above p–B. B–p and B–q converge at B but the narrow strip between them stays visible. Joins only meet at dots. See the measurements below. | Pass |
| Keeps identities and style consistent | Identity. The six letters stay with the same vertices. Style. The dots, boundaries, heavy additions and opaque tints match RM.81. Steps 2 and 5 use blue (203, 226, 241), 3 and 6 violet (225, 217, 239), 4 and 7 green (205, 230, 219). The step table supplies direction, leaving the narrow faces clear of arrows. | Pass |
| Fits the document | At 358 and 893 CSS px including borders, both panels fit between the coordinates and caption. Even the short r remains clear of the joins. The empty area above the hole in Before shows the input wire has no faces. | Pass |
| Reads on a phone | At 390 CSS px the p and q descenders stay separate from the edges. The four edges at C remain traceable without zoom or horizontal scroll. | Pass |

## Clearances

CSS px in the grayscale captures. Label gaps use the bounds of
visible ink. Vertical samples near columns 342 and 970 of the source
image measure the gaps between the sloping edges away from their
shared ends.

| Gap | 390 | 1440 |
| --- | ---: | ---: |
| Closest label to vertex, C | 10.5 | 26 |
| p to p–B | 3.2 | 8.5 |
| q to r–B | 3.5 | 8.9 |
| Closest labels, stage name to A | 31.5 | 79 |
| Divider to After | 9 | 21 |
| C–A to C–p at column 342 | 19 | 47 |
| C–p to C–r at column 342 | 12 | 29 |
| B–p to B–q at column 970 | 3.5 | 9 |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Identifies input | Both wires empty | Above A | Keep |
| A | Upper | First vertex in sweep | Highest dot | Right of apex | Keep |
| B | Upper | End of AB | Rightmost dot | Right of wire | Keep |
| C | Upper | End of BC | Lowest dot | Left of wire | Keep |
| p | Upper | First inner vertex | Top of inner wire | Upper right of dot | Keep |
| q | Upper | End of pq | Rightmost inner dot | Below dot | Keep |
| r | Upper | End of qr | Lowest inner dot | Below dot | Keep |
| After | Lower | Identifies result | Six shaded triangles | Below divider | Keep |
| A | Lower | Start of splice | Sole outer apex | Right of apex | Keep |
| B | Lower | Common end of three joins | Rightmost dot | Right of wire | Keep |
| C | Lower | Start of step 4 walk | Both left joins meet here | Left of wire | Keep |
| p | Lower | End of splice | Top corner of hole | Above p–B | Keep |
| q | Lower | Head of step 5 face | Right corner of hole | Below dot above r–B | Keep |
| r | Lower | Third vertex at step 4 | Lowest corner of hole | Below dot between C–r and r–B | Keep |

## Scene and page checks

All eleven packed source texts match the files on disk. The two
snapshots agree with the fixture and all fourteen text objects.
In A, B, C, p, q, r order the disk anchors stay AB, AB, BC, pq,
pq, qr. Before has no faces or radial entries. After has six
vertices, twelve edges, six faces and eighteen loops. The new
radial cycles from their entries in storage order are

| Edge | Radial walk |
| --- | --- |
| pC | f4C → f2p → f4C |
| Ap | f3p → f2A → f3p |
| Bp | f5p → f3B → f5p |
| rC | f7C → f4r → f7C |
| Bq | f6q → f5B → f6q |
| Br | f7r → f6B → f7r |

The PNG and WebP match pixel for pixel in RGB. The strict build
preserves all twelve code blocks, five tables and previous links.
On the phone the sketch and table scroll internally by 109 and
44 CSS px respectively. Both ends are readable. At both widths
the closed and reclosed captures match byte for byte.

SPDX-License-Identifier: CC0-1.0
