# RM.02 Vertex disk

**Visual verdict — ready.** All 11 applicable checks pass. One is N/A. The inventory covers all
16 occurrences of text. Scene verification is separate from this review.

## Reading task and sizes

[Vertices and Disk Cycles, §4.2](../../RADIAL_EDGE_STRUCTURE.md#42-the-three-cycles)
asks which edges share V. Why does the first forward step take us from
the left spoke to the right? Find all four wire edges and their endpoints,
locate the entry and follow both walks back to it. Compare the order of the
boxes with the positions of the spokes.

I checked [vertex-disk-light.webp](../../assets/illustrations/vertex-disk-light.webp)
at 1440 × 1560 against the full PNG, which matched it pixel for pixel in RGB.
I examined the 780 × 845 phone copy and Chromium captures of a temporary
guide page with the current image, caption and existing stylesheets. At
1440 × 1200 the artwork was 891 CSS px wide. At 390 × 844 it was 356 CSS px
wide inside the 358 px border box. I also checked the 712 device pixels of
artwork in grayscale at the phone's 2× density.

## Walks read from the chart

The black pointer from `V.disk_start` selects `e0`. The wire edges attached
in the order given in the first text example. The links follow that order
even where the next edge lies across V.

| Link | Walk through the return | Path below the boxes |
| --- | --- | --- |
| `next` | e0 → e1 → e2 → e3 → e0 | Inner path from e3 back to e0 |
| `prev` | e0 → e3 → e2 → e1 → e0 | Outer path from e0 to e3, then left through the row |

## Checklist

| Check | Answer and observation | Result |
| --- | --- | --- |
| Supports the passage | Start with the black dot at V. Its left and right spokes are e0 and e1. Their adjacent boxes and rightward arrow show why the first step crosses V even though e2 and e3 are closer in angle. | Pass |
| Preserves the text diagram | The full-size link has alt text naming V, the wire edges and both directions. The italic caption calls out e0 → e1. A closed `<details markdown>` with `<summary>Text diagram</summary>` follows. The first diagram gives all five vertices, four spokes, the same entry and both complete walks above. Its prose gives attachment order and empty radials. The separate eVA example explicitly puts B above V and C on the right. | Pass |
| Keeps only needed text | The endpoint names pin down this example. Edge names identify geometry above and link targets below. Removing the field would lose the owner of the pointer. The two key labels distinguish the returns. No title, subtitle, note, citation or other footer repeats the passage. | Pass |
| Identifies each label's target | A through D sit beyond the outer dots. V occupies the gap above left of the junction. Horizontal edge names sit above the middle of each stroke, vertical ones to the right. None needs a leader. The entry label clears the dot, each box encloses one ID and each key label sits beside its arrow. | Pass |
| Uses spatial information | The cross puts e2 above V and e3 below. Both lie between e0 and e1 on an angular sweep, while the chart links e0 straight to e1. The common IDs let the reader switch between the two orders. | Pass |
| Shows the correct topology | The heavy spokes join V to A on e0, B on e1, C on e2 and D on e3. The four boxes name edges. There are no faces or loops on these wires. The black entry and both arrow paths give the walks recorded above. | Pass |
| Explains displaced geometry | No perimeter, projection or exploded element appears. The lower row is a link chart keyed by edge name. | N/A |
| Distinguishes different relationships | The dark orange right arrow matches the upper links and inner return. The paler left arrow matches the lower links and outer return. Both remain visible in grayscale. Direction, separate paths and the black dot with a downward arrow distinguish the two walks and the entry without hue. | Pass |
| Controls overlap | In the phone capture about 8 device pixels separate the entry underscore from the pointer dot, and about 10 separate the e0 label from its spoke. The return strokes have over 20 clear pixels between them. The central dot marks a junction. No links cross and no shared-edge loop strokes occur. | Pass |
| Keeps identities and style consistent | **Identity.** The four edge IDs agree between mesh and chart. This example uses V as its base, distinct from A in the preceding overview. **Style.** Both disk figures use a dark central dot, thick black incident edges, the same pale boxes, black entry, open arrowheads and two return paths. Here the chart alone carries the links, leaving the wire cross clear. The text identifies the wires, so there are no face tints or projections to match. | Pass |
| Fits the document | At 891 and 356 CSS px the drawing follows the disk heading and the caption identifies the first step directly below the key. Clear space around the four spokes keeps D apart from the entry label. Even the small prev arrowhead and both outer bends stay inside the frame. | Pass |
| Reads on a phone | At 390 CSS px the underscore in V.disk_start and the thin numeral in e1 were the smallest details I checked. Both were legible. The mesh, chart, key, caption and closed disclosure fit together without zoom or horizontal scrolling. | Pass |

## Label inventory

| Text | Panel or location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| V | Mesh center | Identifies the disk base | Only dot with four incident edges | Above left of the junction, clear of both spokes | Keep |
| A | Mesh left | Locates the far end of e0 | Leftmost dot | Left of dot on the horizontal axis | Keep |
| B | Mesh right | Identifies the endpoint opposite A | Rightmost dot | Right of dot on the horizontal axis | Keep |
| C | Mesh top | Distinguishes the upper endpoint in this example | Highest dot | Centered above the dot | Keep |
| D | Mesh bottom | Identifies the far end of e3 | Lowest mesh dot | Centered below the dot, well right of the chart entry | Keep |
| e0 | Mesh left | Locates the entry edge | Between A and V | Above the left spoke at its midpoint | Keep |
| e1 | Mesh right | Locates the first successor across V | Between V and B | Above the right spoke at its midpoint | Keep |
| e2 | Mesh top | Maps the third visit to C | Between V and C | Right of the upper spoke at its midpoint | Keep |
| e3 | Mesh bottom | Maps the last forward visit to D | Between V and D | Right of the lower spoke at its midpoint | Keep |
| V.disk_start | Chart entry | Names the stored field that selects e0 | Black pointer leads to the first box | Centered above the pointer dot | Keep |
| e0 | Chart | Marks the start and forward return | Receives the black pointer and inner return | Center of first box | Keep |
| e1 | Chart | Names the first forward step | Immediately follows e0 | Center of second box | Keep |
| e2 | Chart | Places the upper spoke in stored order | Between e1 and e3 | Center of third box | Keep |
| e3 | Chart | Identifies the first reverse step | Receives the outer return | Center of fourth box | Keep |
| next | Key | Names the forward arrows | Darker rightward sample | Right of the left sample | Keep |
| prev | Key | Names the reverse arrows | Lighter leftward sample | Right of the right sample | Keep |

SPDX-License-Identifier: CC0-1.0
