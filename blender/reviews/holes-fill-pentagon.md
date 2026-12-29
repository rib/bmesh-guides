# RM.61 Holes Fill pentagon

## Reading task

How can A inherit face data from S0 while its corner at 0 gets
data from S4? In [Holes Fill §6.1](../../operators/HOLES_FILL.md#61-custom-data-inheritance-use_data),
find the two wires and the five outer triangles. Then use the
table's third corner column to follow the value around vertex 0.

The review covers the 1440 × 2880 PNG and
[light WebP](../../assets/illustrations/holes-fill-pentagon-light.webp),
the 780 px preview and the built page at 390 × 844 and 1440 × 2100
CSS px. Both sets of captures include colour, grayscale, caption,
the disclosure open and closed with the image hidden, and the table.
The phone views also show the right end of the sketch, the last
column of the table and the explanation below.

## Face and edge identities

Trace 0 → 1 → 2 → 3 → 4 → 0 in both panels. Each heavy side
has one outer triangle and each tip joins both ends of that
side by two light edges. The two heavy wires inside the opening
start with no faces. In After, 0–2 separates A and B, and 0–3
separates B and C. Each selected edge now has two opposite uses.

| Face | From its head through return | Heavy edges | Opaque fill, RGB |
|---|---|---|---|
| S0 | 1 → 0 → 5 → 1 | 0–1 | 203, 226, 241 |
| S1 | 2 → 1 → 6 → 2 | 1–2 | 225, 217, 239 |
| S2 | 3 → 2 → 7 → 3 | 2–3 | 205, 230, 219 |
| S3 | 4 → 3 → 8 → 4 | 3–4 | 203, 226, 241 |
| S4 | 0 → 4 → 9 → 0 | 4–0 | 225, 217, 239 |
| A | 1 → 2 → 0 → 1 | 1–2, 0–2, 0–1 | 205, 230, 219 |
| B | 2 → 3 → 0 → 2 | 2–3, 0–3, 0–2 | 203, 226, 241 |
| C | 3 → 4 → 0 → 3 | 3–4, 4–0, 0–3 | 225, 217, 239 |

The caps resolve in reverse build order. Follow `S4@0` across
4–0 into C. Across 0–3, C supplies B while A is unresolved.
Across 0–2, B supplies A before A reaches the closing side
0–1. The value stays at 0. S0 across 0–1 gives A its face
record. S1 supplies A's other two corners, at 1 and 2.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy rim and the two lines from 0 stand out first. The lower panel places C, B and A in successive sectors around that dot, with S4 on one side and S0 on the other. | Pass |
| Preserves the text diagram | The image links to itself. Alt text names the caps on each wire. The italic caption identifies the selection and traces the donors at 0. With the image hidden, Text diagram reveals the five original triples, wires and sketch. Closing it leaves the build order, donor table and explanations visible. | Pass |
| Keeps only needed text | The headings distinguish the two states. The tip numbers appear once. Repeating the rim numbers and outer face names makes both the input and the donor table readable against their own panels. Each cap has one letter. | Pass |
| Identifies each label's target | The rim numbers sit outside the dots, between the outer triangles. The tip numbers sit farther out. All face names lie wholly inside their own triangles, including the narrow S2 and S3. No leader is needed. | Pass |
| Uses spatial information | The same junction at 0 anchors both wires. After the fill, 0–3 divides C from B and 0–2 divides B from A. The two cap boundaries can be followed to the same dot without changing vertex. | Pass |
| Shows the correct topology | All ten dots, seventeen edges, five outer faces and fifteen existing loops survive. Only A, B, C and their nine loops appear. The table above lists each closed cycle. No arrows suggest transfer along an edge. | Pass |
| Explains displaced geometry | Both panels share one plan view from +z. No geometry is displaced or shown in an inset. | N/A |
| Distinguishes different relationships | In grayscale the heavy rim and wires remain darker and thicker than the ten edges to the tips. The face letters and borders separate the fills. The caption directs readers to the table for donors. No colour key is needed. | Pass |
| Controls overlap | The tightest label gap lies under tip 5. The six edges at 0 meet at one dot. The diagonal to 2 and steeper line to 3 separate above it. There are no free crossings or overlaid loop strokes. | Pass |
| Keeps identities and style consistent | **Identity.** Rim and source names retain their positions. Tip dots stay fixed when their numbers drop out. **Style.** The dark inputs and opaque palette match [RM.60](grid-fill-quads.md). C and S4 share a tint but so do A and S2, which share no edge. The table identifies the actual sources. | Pass |
| Fits the document | At 358 and 893 CSS px wide, both panels fit between the example and caption. The blank sectors above correspond to the three new faces below. The narrow 1 clears the sloping edge to tip 5. | Pass |
| Reads on a phone | At 390 CSS px the S2 and S3 labels remain legible without zoom. Both wires are traceable from 0 without sideways scrolling. The open sketch and the existing table scroll locally by 139 and 144 CSS px respectively. All three third corners read `S4@0`. | Pass |

## Clearances

In the grayscale views, counting pixels below 170 in luma, the
label 5 clears its dot by 11 device rows on the phone (5.5 CSS px)
and 15 on desktop. Projecting the full text bounds into the page
gives minimum gaps of about 11 and 28 CSS px from S2 to 2–7 and
15 and 38 from S3 to 3–4. The 0 label clears its dot by about
8.5 and 21 CSS px.

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identify the opening | Unfilled pentagon | Above 3 | Keep |
| 0 | Upper | Start both wires | Lower left rim dot | Below left, between S4 and S0 | Keep |
| 1 | Upper | End the bottom side | Lower right rim dot | Below right, between S0 and S1 | Keep |
| 2 | Upper | Find the shallower wire's far end | Right rim dot | Right, between S1 and S2 | Keep |
| 3 | Upper | Find the steeper wire's far end | Top rim dot | Above, between S3 and S2 | Keep |
| 4 | Upper | Trace the return to 0 | Left rim dot | Left, between S3 and S4 | Keep |
| 5 | Upper | Complete the S0 triple | Lowest tip | Below dot | Keep |
| 6 | Upper | Complete the S1 triple | Rightmost tip | Right of dot | Keep |
| 7 | Upper | Complete the S2 triple | Upper right tip | Above right of dot | Keep |
| 8 | Upper | Complete the S3 triple | Upper left tip | Above left of dot | Keep |
| 9 | Upper | Complete the S4 triple | Leftmost tip | Left of dot | Keep |
| S0 | Upper | Match tip 5 to 0–1 | Bottom triangle | Inside, below 0–1 | Keep |
| S1 | Upper | Match tip 6 to 1–2 | Lower right triangle | Inside, right of 1–2 | Keep |
| S2 | Upper | Match tip 7 to 2–3 | Upper right triangle | Inside, above 2–3 | Keep |
| S3 | Upper | Match tip 8 to 3–4 | Upper left triangle | Inside, above 3–4 | Keep |
| S4 | Upper | Match tip 9 to 4–0 | Lower left triangle | Inside, left of 4–0 | Keep |
| After | Lower | Identify the result | Capped pentagon | Below divider, above 3 | Keep |
| 0 | Lower | Follow all three third corners | Common rim dot | Below left, between S4 and S0 | Keep |
| 1 | Lower | Find A's first corner | Lower right rim dot | Below right, between S0 and S1 | Keep |
| 2 | Lower | Identify the edge joining A and B | Right rim dot | Right, between S1 and S2 | Keep |
| 3 | Lower | Identify the edge joining B and C | Top rim dot | Above, between S3 and S2 | Keep |
| 4 | Lower | Locate C's second corner | Left rim dot | Left, between S3 and S4 | Keep |
| S0 | Lower | Find A's face donor | Bottom triangle | Inside, below A | Keep |
| S1 | Lower | Find A's first two corner donors | Lower right triangle | Inside, across 1–2 from A | Keep |
| S2 | Lower | Find B's face donor | Upper right triangle | Inside, across 2–3 from B | Keep |
| S3 | Lower | Find C's first two corner donors | Upper left triangle | Inside, across 3–4 from C | Keep |
| S4 | Lower | Start the trace at 0 | Lower left triangle | Inside, across 4–0 from C | Keep |
| A | Lower | End the corner trace | Last cap to resolve | Between 0–2 and 0–1 | Keep |
| B | Lower | Follow the intermediate copy | Middle cap | Between 0–3 and 0–2 | Keep |
| C | Lower | Find the first copy | First cap to resolve | Between 4–0 and 0–3 | Keep |

## Automated checks

The packed light scene matches all eleven source snapshots.
The checks covered 30 text objects, both edge lists, all highlights,
face heads and opposite uses of each selected edge after the fill.
The PNG and WebP match pixel for pixel.

The strict site build passed. The §6.1 fence matches byte for
byte. The built article retains all eleven code blocks, four
tables and previous links. Both disclosure checks opened and
closed only the sketch. The last column fits on desktop and
comes fully into view when the phone table scrolls right.

## Sign-offs

The illustration-reviewer passed all eleven applicable checks
at T3 and retained all 30 labels. Displaced geometry does not
apply. The reviewer confirmed the repeating tints, the clearance
at tip 5 and the trace at vertex 0 at both reading widths.

The doc-reviewer confirmed that both panels, the caption, the
text diagram and the table agree with the A/B fixture and
[Face Attribute Fill §4.5](../../operators/FACE_ATTRIBUTE_FILL.md#45-custom-data-inheritance-use_data).
In resolution order C, B, A, the face donors are S4, S2, S0.
The first two corners come from S3, S2, S1 respectively.
Each third corner receives `S4@0`. These relationships remain
readable with the image hidden.
