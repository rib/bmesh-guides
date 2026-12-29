# RM.04 Three cycles in context

**Visual verdict — ready for all three figures.** Each passes the 12 checks below.
The inventory covers 45 occurrences of text across the three renders. This
review concerns what a reader can see. Scene verification is separate.

## Passage and task

[The three cycles, §4.2](../../RADIAL_EDGE_STRUCTURE.md#42-the-three-cycles)
and the [guide introduction](../../docs/index.md) show the same three quads.
Which items do the stored links visit from each entry, and where does
`next` go from `F1(loop1)` in each of its two cycles? Find the four
edges at A, the three uses of A–B and their projected marks, and the four
directed sides of F1. Match each to its chart and follow both returns.

I inspected the light [disk](../../assets/illustrations/cycles-context-disk-light.webp),
[radial](../../assets/illustrations/cycles-context-radial-light.webp) and
[face](../../assets/illustrations/cycles-context-face-light.webp) renders at
1440 × 1560 and the 780 × 845 phone copies. Each full PNG matched its WebP
pixel for pixel in RGB. In Chromium I used temporary copies of both page
layouts with their existing stylesheets and the new images, captions and
disclosures in place of the old overview. At 1440 × 1200 the artwork was
891 CSS px wide. At 390 × 844 and 2× density it was 356 CSS px wide
inside a 358 px border box on both pages. I also inspected grayscale
copies of the phone artwork at its in-page width.

## Walks read from the arrows

The dark return takes the inner path below the boxes. The light return
takes the outer path. Each black pointer selects the first item below.

| Entry | next | prev |
| --- | --- | --- |
| `A.disk_start` | e0 → e3 → e4 → e9 → e0 | e0 → e9 → e4 → e3 → e0 |
| `e0.radial_start` | F3(loop3) → F1(loop1) → F2(loop2) → F3(loop3) | F3(loop3) → F2(loop2) → F1(loop1) → F3(loop3) |
| `F1.loop_start` | F1(loop1) → F1(loop2) → F1(loop3) → F1(loop4) → F1(loop1) | F1(loop1) → F1(loop4) → F1(loop3) → F1(loop2) → F1(loop1) |

The spatial arrows give the same three forward walks. In particular, from
F1(loop1) the radial steps to F2(loop2) on e0. The boundary steps to
F1(loop2) at B.

## Checklist

| Check | Answer and observation | Result |
| --- | --- | --- |
| Supports the passage | Look first at the four heavy strokes at A, then the three directed uses beside e0, then the four blue arrows inside F1. The repeated F1(loop1) in the two lower charts makes its two distinct successors easy to compare. | Pass |
| Preserves the text diagram | On both pages each self-link has descriptive alt text, an italic caption and a closed `<details markdown>` with `<summary>Text diagram</summary>`. With images hidden, “Disk at A” gives A–B and the other three edge owners. “Radial at e0” gives the three directions and explains the dotted projections. “Boundary of F1” locates A, B and both remaining corners and compares successors. The three entry assignments and all six walks agree with the table above. | Pass |
| Keeps only needed text | The mesh IDs locate geometry and the same names in boxes identify the ends of links. The two radial entry labels locate separate pointers on the ring and chart. The disk key has only the two links. The other keys add the directed use. No headings, restated walks or citations occupy the images. | Pass |
| Identifies each label's target | The disk e4 leader meets the descending edge between vertices. The radial e0 leader reaches the dark segment beyond A. F1 and F2 leaders end inside their thin and lower quads. The four boundary leaders reach separate blue arrows. Even the parentheses and entry underscores leave clear space before strokes and dots. | Pass |
| Uses spatial information | The disk shows why e4 belongs at A despite the overlap of two faces. The radial shows which use runs back toward A. The boundary makes the turn at B visible. The charts place e4, F2(loop2) and F1(loop2) in stored order independent of their positions in the drawing. | Pass |
| Shows the correct topology | e0 runs from A to B. From A, e3 goes left on F1, e4 down on F2 and e9 up on F3. On e0, F3 and F1 start at A and F2 starts at B. Around F1 the four dots start at A, B, the lower corner and the left corner, then return to A. The ring's green, blue and purple ticks follow the radial chart. See the six complete walks above. | Pass |
| Explains displaced geometry | Disk links connect the heavy edges named in the chart. The radial's faint closed perimeters pair each inset dot with its corner. Dotted extensions reach the upper, right and lower projected dots in the same order as their ticks. In the boundary view each blue dot sits just inside one gray corner. | Pass |
| Distinguishes different relationships | The dark open right arrow matches next and the lighter open left arrow matches prev in all three charts. Both samples remain visible. The blue dot and filled arrow match the directed uses, with hue following the owner. In grayscale the opposing arrowheads, separate return paths, black entry dots, dotted guides, tick labels and filled loop heads still distinguish the walks. | Pass |
| Controls overlap | No text touches a stroke, dot or other text. The closest shared-edge uses are blue F1 and purple F2. At 2× in the phone page they leave about 11 device pixels between parallel shafts and about 8 near the start dots. The purple start is paler behind F1 but stays distinct. A guide crosses the ring without a tick there. The disk arc across e0 continues to e9 with no junction dot. The boundary leaders cross gray outlines and end on separate blue marks. | Pass |
| Keeps identities and style consistent | **Identity.** A stays left of B even where e0 slopes up toward B. The radial and boundary use the same F1(loop1) for A → B. **Style.** The three views share dot starts, open link heads, dark entries and the same translucent faces. See the tint and reference comparison below. | Pass |
| Fits the document | At 891 and 356 CSS px the views stack below the introduction or cycle definitions. The outer returns and rightmost radial label stay inside the border. Space separates the chart entry from the mesh and the key from the returns. The small prev arrowheads and dotted guides remain visible beside the captions. | Pass |
| Reads on a phone | At 390 CSS px, e4 beside its leader, the underscore in e0.radial_start, the pale purple start and the last digits of F1(loop2) and F1(loop3) were the demanding details. All were legible without zoom. Each portrait image, its chart and key fit together. Page scroll width was 390 CSS px on both pages. | Pass |

### Tint and reference comparison

The three context views use 0.44 face opacity. Mean RGB in unobstructed
10 × 10 px patches was within one level per channel of (231, 240, 248)
on blue F1, (239, 237, 247) on purple F2 and (231, 242, 239) on green
F3 across the three renders. The darker patch where F1 covers F2 follows
their overlap. At review time the separate radial detail used lighter fills (0.29) and
a different view, with the same owners, directed uses, dotted guides and
entry. At review time, the wire disk at V and the single quad F0 nearby
had their own IDs and teal link keys. Here orange identifies the selected cycle across
all three views, as the disk caption and each key show.

## Label inventory

Each row covers one occurrence in a render. Both pages reuse the same assets.

### Disk at A

| Text | Panel or location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| A | Mesh | Locates the disk base | Only dark vertex at the junction | Above left of the dot, between e3 and e9 | Keep |
| B | Mesh | Identifies the other end of e0 | Outer dot where three quads meet | Right of the junction, clear of the lower edge | Keep |
| e0 | Mesh | Finds the anchor in space | Long dark edge toward B | Above the middle of A–B, right of the arc | Keep |
| e3 | Mesh | Finds the F1 edge at A | Only dark stroke going left | Above the left spoke, clear of A | Keep |
| e4 | Mesh | Finds the F2 edge under F1 | Short leader picks the steep spoke | Right of the stroke, leader ends between A and its lower endpoint | Keep |
| e9 | Mesh | Finds the F3 edge at A | Only dark stroke going up | Left of the upper spoke, away from its outer dot | Keep |
| A.disk_start | Chart entry | Names the vertex field | Black pointer targets e0 | Over its dot and the first box | Keep |
| e0 | Chart | Sets the start and return | Receives the entry and inner return | Center of first box | Keep |
| e3 | Chart | Names the successor of e0 | Separate from the e4 link | Center of second box | Keep |
| e4 | Chart | Connects the obscured spoke to the walk | Between e3 and e9 | Center of third box | Keep |
| e9 | Chart | Names the edge that returns to e0 | Beside both long paths | Center of last box | Keep |
| next | Key | Decodes the forward walk | Dark right arrow | Right of left sample | Keep |
| prev | Key | Decodes the reverse walk | Pale left arrow | Right of right sample | Keep |

### Radial at e0

| Text | Panel or location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| A | Mesh | Locates two starts and one destination | Left dark end of e0 | Below left of the dot, outside the purple side | Keep |
| B | Mesh | Locates the reversed start | Right dark end of e0 | Above the dot, clear of the dotted guides | Keep |
| e0 | Mesh | Names the common edge | Horizontal leader reaches the dark stroke | Left of A, ending inside A–B beyond the dot | Keep |
| F3 | Mesh | Assigns the upper use | Inside the green perimeter | Upper left quad, clear of winding marks | Keep |
| F1 | Mesh | Locates the face used again below | Leader enters the narrow blue quad | Below right, ending inside the face beyond the outline | Keep |
| F2 | Mesh | Assigns the reverse use | Leader enters the purple quad | Right of the lower quad, ending inside its inset | Keep |
| e0.radial_start | Ring entry | Specifies which tick starts the walk | Black arrow points to green tick | Above the black dot, left of the green name | Keep |
| F3(loop3) | Ring | Names the first projected use | Short leader to the entry tick | Above ring, leader clears pointer tip | Keep |
| F1(loop1) | Ring | Locates the shared node | Adjacent to the sole right tick | Right of ring, level with blue tick | Keep |
| F2(loop2) | Ring | Names the reversed use | Leader to lower purple tick | Below ring, away from dotted lines | Keep |
| e0.radial_start | Chart entry | Matches the chart start to the ring | Vertical black pointer to F3(loop3) | Above first box, below the mesh | Keep |
| F3(loop3) | Chart | Gives the return target | Receives black pointer and inner return | Center of first box | Keep |
| F1(loop1) | Chart | Gives the node whose next link changes | Between F3 and F2 uses | Center of second box | Keep |
| F2(loop2) | Chart | Identifies the radial successor of F1(loop1) | Starts the inner return | Center of third box | Keep |
| next | Key | Connects ring arcs to chart links | Dark right arrow | Right of first sample | Keep |
| prev | Key | Identifies the reverse path | Pale left arrow | Right of middle sample | Keep |
| loop | Key | Separates an edge use from a link | Dot and filled arrow | Right of last sample | Keep |

### Boundary of F1

| Text | Panel or location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| A | Mesh | Finds the first corner | Gray junction beside first blue start | Above left, outside both faces | Keep |
| B | Mesh | Locates the second start | Right junction beside second blue dot | Right of the corner, above the leader | Keep |
| F1 | Mesh | Names the quad being walked | Inside the blue perimeter | Between opposite arrows, right of the faint crossing edge | Keep |
| F1(loop1) | Mesh | Finds the use shared with the radial | Leader reaches blue shaft from A | Above A–B, ending before the first filled head | Keep |
| F1(loop2) | Mesh | Identifies the turn at B | Leader reaches the short outgoing blue arrow | Lower right, crossing the outline clear of B | Keep |
| F1(loop3) | Mesh | Identifies the long return side | Leader ends on the lower blue shaft | Below the quad, clear of its lower corner | Keep |
| F1(loop4) | Mesh | Locates the last side toward A | Leader reaches the short left arrow | Left of A, ending beyond the left start dot | Keep |
| F1.loop_start | Chart entry | Names the face head field | Black pointer to F1(loop1) | Above the dot over the first box | Keep |
| F1(loop1) | Chart | Sets the shared start and return target | Receives entry and inner return | Center of first box | Keep |
| F1(loop2) | Chart | Names the boundary successor at B | F1 prefix distinguishes the radial successor | Center of second box | Keep |
| F1(loop3) | Chart | Places the lower side in winding order | Between second and last uses | Center of third box | Keep |
| F1(loop4) | Chart | Gives the predecessor of the head | Beside both long paths | Center of last box | Keep |
| next | Key | Matches thin winding arrows to forward links | Dark right arrow | Right of first sample | Keep |
| prev | Key | Identifies the reverse walk | Pale left arrow | Right of middle sample | Keep |
| loop | Key | Identifies a single directed side | Blue dot and filled arrow | Right of last sample | Keep |

SPDX-License-Identifier: CC0-1.0
