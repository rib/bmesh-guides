# RM.01 Edge radial

**Visual verdict — ready.** All 12 checks pass. The inventory covers
20 occurrences of text. Scene verification is separate.

## Reading task and sizes

In [§4.2, Edges and Radial Cycles](../../RADIAL_EDGE_STRUCTURE.md#42-the-three-cycles),
which way does each quad use e0, and where do the stored radial links lead?
Find A and B, trace each directed use to the projected ring and match it to
the flat face and the box below. Find both entry arrows and follow both
walks back to their starting loop.

I inspected [edge-radial-light.webp](../../assets/illustrations/edge-radial-light.webp)
at 1440 × 1900 and its 780 × 1029 phone copy. The WebP matched the full
PNG pixel for pixel in RGB. I checked Chromium captures of a temporary
copy of the guide with its existing stylesheets and the new image and
caption. The artwork was 891 CSS px wide at 1440 × 1580 and 356 CSS px
wide inside a 358 px border box at 390 × 844. I also inspected the phone
artwork in grayscale at its 712 device pixels across.

## Traces

The black pointer on the ring and the one over the chart both give
`e0.radial_start = F3(loop3)`.

| Path | Visited IDs |
| --- | --- |
| Ring arcs and chart next | F3(loop3) → F1(loop1) → F2(loop2) → F3(loop3) |
| Chart prev | F3(loop3) → F2(loop2) → F1(loop1) → F3(loop3) |

The flat drawings keep A at the lower left and B at the lower right.
I followed each heavy arrow along e0 and the three lighter sides back
to its dot. The two other corners below use the IDs from
[the fixture](../fixtures.json) to distinguish them in this audit.

| Displayed use | Fixture face and loop | Winding from the dot | Projected tick |
| --- | --- | --- | --- |
| F3(loop3) | F2, L8 | A → B → C1 → D1 → A | Upper left, green |
| F1(loop1) | F0, L0 | A → B → C0 → D0 → A | Right, blue |
| F2(loop2) | F1, L4 | B → A → D2 → C2 → B | Lower left, purple |

## Checklist

| Check | Answer and observation | Result |
| --- | --- | --- |
| Supports the passage | First locate the three heavy arrows beside A–B. The purple one points back toward A. The three flat boundaries isolate that reversal, while the chart shows how the same three uses link across faces. | Pass |
| Preserves the text diagram | The image links to its full-size asset. The alt text identifies e0, the projections and the entry. The italic caption fixes A on the left and B on the right for the flat views. The closed `<details markdown>` with `<summary>Text diagram</summary>` gives the same three directed uses, entry and complete walks recorded above. Its prose explains the projections and starts a separate end-on example for e with its own entry. | Pass |
| Keeps only needed text | Each face ID locates an oblique quad and identifies the corresponding flat boundary. Each qualified loop name locates a ring tick and a chart node. The repeated entry labels identify two pointers in different views. The key separates directed uses from the two links. No title, extra summary or source line occupies the render. | Pass |
| Identifies each label's target | The e0 leader ends inside the dark edge, clear of A and B. The F1 and F2 leaders reach face interiors. F3 sits inside its own winding. Ring leaders pick out the two left ticks and F1(loop1) stands beside the right tick. No letter, parenthesis or underscore touches a stroke or another label. | Pass |
| Uses spatial information | The three quads spread from one edge. F1 passes in front of F2 near B. Flattening each face above its own chart node makes the purple start at B visible even where the oblique view is narrow. The F2(loop2) tick and box name the same use. | Pass |
| Shows the correct topology | e0 joins A to B. The blue and green starts pair with A and the purple one with B. Every bold segment lies on its owner's closed inset. The table above records each winding, both complete radial walks and the correspondence between display names and fixture IDs. The arcs follow stored successors. | Pass |
| Explains displaced geometry | Each inset follows the outline of its quad. The dotted extensions reach distinct dots inside the ring and line up with their respective ticks. The flat drawings put the same edge along the bottom, with the orientation given in the caption. Each sits directly above the matching loop box. | Pass |
| Distinguishes different relationships | The dark open next arrow matches the arcs and upper links. The paler open prev arrow matches the lower links. The loop sample has a start dot and solid head like the heavy edge uses. In grayscale the dotted projections, named ticks, black entry pointers, filled heads and separate return paths remain traceable. | Pass |
| Controls overlap | F1 and F2 are the closest uses. In the 2× phone capture the blue and purple shafts leave about 11 device pixels of clearance, about 8 near the start dots. F2 fades behind F1 but stays distinct. The dotted lines cross the ring without forming ticks at the crossings. The lower tick label clears the purple projection. No text touches the chart frames or leaders. | Pass |
| Keeps identities and style consistent | **Identity.** The overview and detail share A, B, e0, the same three face and loop names, tick positions and entry. **Style.** The book and flat faces share start dots, heavy filled arrows and lighter winding marks. The overview uses the same dotted guides, open link heads, black entry and two return paths. The extra space between chart nodes aligns them with their flat faces. See the tint check below. | Pass |
| Fits the document | At 891 and 356 CSS px the portrait image sits under the radial heading. The gap below the quads separates their corners from the flat views. The tiny winding heads, rightmost loop name and both outer return bends fit inside the frame. The caption gives the endpoint convention directly below the key. | Pass |
| Reads on a phone | At 390 CSS px the palest start was the purple dot behind F1. I could follow it to its leftward arrow and match it to the right-hand flat face. Both entry underscores, the final digits in the loop names and the lighter reverse arrowheads remained legible. The whole image fit between the heading and caption without zoom or horizontal scrolling. | Pass |

The [overview](../../assets/illustrations/cycles-context-radial-light.webp)
and detail both use 0.44 face opacity. I compared unobstructed 10 × 10 px
patches in both oblique views and the three flat faces. Mean RGB values
agreed within one level per channel of green (232, 242, 239) for F3,
blue (231, 240, 248) for F1 and purple (239, 237, 247) for F2. The darker
region in the book follows the overlap of F1 and F2.

## Label inventory

| Text | Panel or location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| A | Book | Identifies the two forward starts | Lower left dark endpoint of e0 | Below left of the dot outside F2 | Keep |
| B | Book | Identifies the reversed start | Upper right dark endpoint of e0 | Above the dot and clear of the dotted guides | Keep |
| e0 | Book | Names the shared edge | Horizontal leader reaches the dark segment | Left of A, leader ends beyond the dot in the edge interior | Keep |
| F3 | Book | Assigns the green use | Inside the upper quad | Between the inset sides, clear of their chevrons | Keep |
| F1 | Book | Assigns the blue use | Leader enters the narrow quad | Below right, leader reaches inside the boundary | Keep |
| F2 | Book | Assigns the reversed use | Leader reaches the purple interior | Right of the lower quad, beyond its sloping outline | Keep |
| e0.radial_start | Ring | Identifies the edge field selecting the first tick | Black pointer targets the green tick | Above the black dot, left of the green name | Keep |
| F3(loop3) | Ring | Locates the entry use | Short leader points to the green tick | Above the ring with space beside the entry arrow | Keep |
| F1(loop1) | Ring | Identifies the successor of the entry | Only tick on the right | Right of the blue tick, level with it | Keep |
| F2(loop2) | Ring | Locates the use that links back to the entry | Short leader to the purple tick | Below the ring, away from projections | Keep |
| F3 | Flat views | Matches the first rightward use to its quad | Inside the green perimeter | Center of left rectangle | Keep |
| F1 | Flat views | Distinguishes the second rightward use | Inside the blue perimeter | Center of middle rectangle | Keep |
| F2 | Flat views | Names the quad whose start is on the right | Inside the purple perimeter | Center of right rectangle | Keep |
| e0.radial_start | Chart | Locates the first box for both walks | Vertical black pointer to F3(loop3) | Between left flat face and pointer dot | Keep |
| F3(loop3) | Chart | Gives the starting and return node | Receives entry and inner return | First box below F3 | Keep |
| F1(loop1) | Chart | Identifies the intermediate node on the forward walk | Between F3 and F2 uses | Middle box below F1 | Keep |
| F2(loop2) | Chart | Identifies the first reverse step | Receives the outer return | Last box below F2 | Keep |
| next | Key | Decodes the ring and forward links | Darker open right arrow | Right of left sample | Keep |
| prev | Key | Decodes the reverse links | Lighter open left arrow | Right of middle sample | Keep |
| loop | Key | Identifies one directed edge use | Blue dot and filled arrow | Right of last sample | Keep |

SPDX-License-Identifier: CC0-1.0
