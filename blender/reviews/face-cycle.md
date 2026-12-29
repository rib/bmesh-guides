# RM.03 Face loop cycle

**Visual verdict — ready.** All 12 checks pass. The inventory covers all
21 occurrences of text. Scene verification is separate.

## Reading task and sizes

In [§4.2, Faces and Loop Cycles](../../RADIAL_EDGE_STRUCTURE.md#42-the-three-cycles),
where does each directed use of F0 begin and which edge does it follow?
Match each inset dot to a corner and each blue arrow to an outgoing side.
Locate the stored head, follow the winding and trace both sets of links
back to the head.

I inspected [face-loop-light.webp](../../assets/illustrations/face-loop-light.webp)
at 1440 × 1560 and the 780 × 845 phone copy. The WebP matched the full
PNG pixel for pixel in RGB. Chromium captures showed the new image and
caption in a temporary copy of the guide with its existing stylesheets.
The artwork was 891 CSS px wide at 1440 × 1350 and 356 CSS px wide inside
a 358 px border box at 390 × 844. I also inspected the phone artwork in
grayscale at its 712 device pixels across.

## Traces

The black pointer gives `F0.loop_start = L0`. The four directed uses
match the [fixture](../fixtures.json) and the first text diagram.

| Loop on F0 | Start | Outgoing edge | Direction | Next corner |
| --- | --- | --- | --- | --- |
| L0 | v0 | e0 | Right along the bottom | v1 |
| L1 | v1 | e1 | Up the right side | v2 |
| L2 | v2 | e2 | Left along the top | v3 |
| L3 | v3 | e3 | Down the left side | v0 |

The orange links on the quad and the upper links in the chart both read
`next` L0 → L1 → L2 → L3 → L0. The inner return below the boxes closes
that walk. The outer return takes the first step of `prev`
L0 → L3 → L2 → L1 → L0. The second text diagram puts v0 at the top
left and reads loop0 → loop1 → loop2 → loop3 → loop0 from
`face.loop_start`. The change in viewpoint preserves the order.

## Checklist

| Check | Answer and observation | Result |
| --- | --- | --- |
| Supports the passage | Start at the lower left. The blue dot beside v0 starts L0 along e0. The open orange arrow continues to the start of L1 beside v1. The chart shows the same step and the link back. | Pass |
| Preserves the text diagram | The full-size link has alt text describing four loops, blue starts and both walks from L0. The italic caption gives the first directed use and explains orange. The closed `<details markdown>` with `<summary>Text diagram</summary>` keeps both original diagrams and their explanation unchanged. The first gives every pairing, the head and both walks above. The text before the second explains the new top-left origin and the names face and loop0 through loop3. | Pass |
| Keeps only needed text | Vertex and edge IDs locate the starts and sides. F0 names the owner. Each loop ID locates an arrow above and a node below. The entry field and three key labels distinguish the head, the two links and the directed use. No heading, restated walk, explanatory note or citation takes space in the image. | Pass |
| Identifies each label's target | Each vertex name sits beyond a corner dot. Each edge name faces the midpoint of its side. Blue names sit beside their own shafts, inside the quad. The centered F0 leaves all four sides clear. Chart IDs clear their frames and the field name clears its pointer. No leaders are needed. | Pass |
| Uses spatial information | At v2 the upward arrow on the right is the incoming use. The blue dot inside that corner starts L2 toward the left. Its chart box between L1 and L3 confirms the turn and the winding. | Pass |
| Shows the correct topology | Four dark corners enclose one face. Each inset start belongs to the vertex on the outgoing side given in the table. The winding returns to v0 through e3. The entry selects the first listed corner L0. The two chart paths visit all four loop IDs once before returning, in the orders recorded above. | Pass |
| Explains displaced geometry | The four blue dots sit just inside their own dark corners. Each inset segment runs parallel to the corresponding outer edge. The orange head stops short of the next blue dot, so the turn can be followed without confusing either dot with a mesh vertex. | Pass |
| Distinguishes different relationships | The key's blue dot and solid head match each loop. The darker open next arrow matches the winding links and upper chart arrows. The lighter open prev arrow matches the lower links. In grayscale I could follow the filled heads, open chevrons, black entry and separated return paths by shape and direction. | Pass |
| Controls overlap | At 2× in the phone capture about 13 clear device pixels separate L0 from its shaft. About 6 separate the lowest text of F0.loop_start from the pointer dot. The blue L0 tip and following orange stroke have about 5 pixels of clear space. The returns have over 20 pixels between them. No labels touch the drawing or one another. No shared-edge loops or crossing paths occur. | Pass |
| Keeps identities and style consistent | **Identity.** The same L0 through L3 appear in both views. This standalone quad uses F0 and v0 through v3 as in its text diagram. The earlier overview names a face in a different mesh. **Style.** Both figures use blue inset starts and filled arrows, orange open links, a black entry and the same chart and key. Both face tints use 0.44 opacity. Unobstructed 10 × 10 px patches on F0 and the overview's blue F1 both averaged RGB (231, 240, 248). | Pass |
| Fits the document | At 891 and 356 CSS px the quad sits under the section heading and the chart immediately below the quad. The central space separates F0 from the side labels. The uppermost e2, the outer return bends and the light prev arrowhead all fit inside the border. The caption names the same starting corner. | Pass |
| Reads on a phone | At 390 CSS px I could distinguish the narrow numeral in L1, e1 and v1 and read the underscore in F0.loop_start. The chart's lighter arrows and both returns remained traceable without zoom or horizontal scrolling. The whole image, caption and closed disclosure fit in one portrait viewport. | Pass |

## Label inventory

| Text | Panel or location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| F0 | Quad | Names the owner of all four uses | Only label in the open interior | Centered between all four sides | Keep |
| v0 | Quad | Locates the head corner | Lower left dark dot | Below and left of the corner | Keep |
| v1 | Quad | Locates the first turn | Lower right dark dot | Below and right of the corner | Keep |
| v2 | Quad | Locates the start of the leftward use | Upper right dark dot | Above and right of the corner | Keep |
| v3 | Quad | Locates the start of the closing use | Upper left dark dot | Above and left of the corner | Keep |
| e0 | Quad | Names the edge used by L0 | Outer line joining v0 and v1 | Below the bottom midpoint | Keep |
| e1 | Quad | Names the edge used by L1 | Outer line joining v1 and v2 | Right of the right midpoint | Keep |
| e2 | Quad | Names the edge used by L2 | Outer line joining v2 and v3 | Above the top midpoint | Keep |
| e3 | Quad | Names the edge used by L3 | Outer line joining v3 and v0 | Left of the left midpoint | Keep |
| L0 | Quad | Finds the directed use at the head | Blue arrow from the v0 inset dot | Above the rightward shaft | Keep |
| L1 | Quad | Identifies the use starting at v1 | Blue arrow from the lower right dot | Left of the upward shaft | Keep |
| L2 | Quad | Identifies the use starting at v2 | Blue arrow from the upper right dot | Below the leftward shaft | Keep |
| L3 | Quad | Identifies the use starting at v3 | Blue arrow from the upper left dot | Right of the downward shaft | Keep |
| F0.loop_start | Chart entry | Names the field selecting the head | Black pointer to L0 | Above the dot over the first box | Keep |
| L0 | Chart | Identifies the entry and forward return | Receives black pointer and inner return | Center of first box | Keep |
| L1 | Chart | Identifies the first forward step | Follows L0 and precedes L2 | Center of second box | Keep |
| L2 | Chart | Places the top side in winding order | Between L1 and L3 | Center of third box | Keep |
| L3 | Chart | Identifies the first reverse step | Receives the outer return | Center of last box | Keep |
| next | Key | Connects spatial succession to forward links | Dark orange open right arrow | Right of first sample | Keep |
| prev | Key | Names the reverse walk | Lighter open left arrow | Right of middle sample | Keep |
| loop | Key | Identifies a single directed use | Blue dot and filled arrow | Right of last sample | Keep |

SPDX-License-Identifier: CC0-1.0
