# RM.01 Radial cycle review

**Render.** The light render of [RM.01 in the saved Blender asset](../radial-mesh.blend),
generated locally at `blender/previews/edge-radial-light.png`. Reviewed at
1200 px and 960 px wide. The grayscale check used 1200 px.

**Guide passage.** [Edges and Radial Cycles, §4.2](../../RADIAL_EDGE_STRUCTURE.md#edges-and-radial-cycles--the-loops-around-an-edge)
and the forward walk in [§6.2](../../RADIAL_EDGE_STRUCTURE.md#62-radial-cycle--faces-around-an-edge).
Final guide placement and caption are pending.

**Reading task.** Find the shared edge, identify one directed use on each
incident face, and trace the radial cycle from the edge's stored entry.

## Checklist answers

| Check | Answer and observation | Result and any follow-up |
| --- | --- | --- |
| Supports the passage | Start at the dark shared edge. The three inset arrows identify the loops that use it. The black arrow from `e0.radial_start` points to the first loop on the projected circle. | Pass for the reviewed render. |
| Keeps only needed text | The inventory accounts for 22 visible text objects. Each supplies an identity, an entry reference, or the meaning of a mark. The earlier endpoint names `A` and `B` were removable because the endpoint dots and arrow directions answer the reading task. | Pass. |
| Identifies each label's target | The hardest label was `e0`. Its text sits outside the faces, and a horizontal leader ends 79% of the way along the edge from the upper-right endpoint, visibly clear of both endpoint dots. The inventory checks the other placements individually. | Pass at 1200 px. |
| Uses spatial information | The left view shows the three faces actually meeting at one edge. The inset makes the forward and reverse links easier to follow. `F2(loop2)` appears on the reversed winding arrow, on the lower tick of the circle, and as the rightmost node of the inset. | Pass. |
| Shows the correct topology | All three loops use `e0`, one per face. Each bold arrow begins at its inset corner. The face of `F2(loop2)` winds in the opposite direction along the edge from the other two. From the entry, the next walk is `F3(loop3)` → `F1(loop1)` → `F2(loop2)` → `F3(loop3)`. The pale inset links show the reverse walk `F3(loop3)` → `F2(loop2)` → `F1(loop1)` → `F3(loop3)`. | Pass. The sequence agrees with the saved fixture. |
| Explains displaced geometry | Each thin inset contour follows its owning face. The dotted guides continue the inset shared-edge sides past the mesh. For example, the blue guide leaves the `F1` inset side, ends inside the circle, and lines up with the `F1(loop1)` tick. | Pass. |
| Distinguishes different relationships | The filled arrow with a start dot matches the winding key. The open chevron at the end of each thin arc matches the radial key. The black entry arrow uses that chevron shape on a straight shaft. In grayscale the outline, filled arrows, dots, and chevrons still read as distinct marks. In the inset the captions and upper and lower paths identify the two link directions. | Pass in color and grayscale. |
| Controls overlap | The packed area is beside `e0`, where the green and purple winding arrows approach one another. At 1200 px their heads remain distinguishable, and each has a separate start dot and perimeter. On the circle, the dotted blue guide crosses the ring and continues to a dot inside. The radial chevrons end just before their labeled target ticks. At the first tick, small gaps separate the copper tip below and the black entry tip to the right from the green tick. | Pass at 1200 px. Recheck the winding heads when the final display width is known. |
| Keeps identities and style consistent | Like RM.03, this view uses distinct marks for mesh edges and directed winding arrows. The mesh, circle, and inset share the display names, with the original loop IDs in the asset. The overview's middle panel shares the copper radial glyphs. The §4.2 passage uses the generic edge `e`, and the render uses the example ID `e0`. | Pending for guide placement. Introduce `e0` in the caption or prose and compare the radial conventions with figures that will appear nearby. |
| Fits the document | No labels or arrows are clipped at the two widths checked. The inset's `radial prev` text is the hardest to read at 960 px. The render and the referring paragraph have been reviewed separately. | Pending. Check them together at the final page width and increase inset text if needed. |

## Label inventory

Positions and clarity below refer to the 1200 px review.

| Text | Occurrence | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| `e0` | Mesh, left of the edge | Identifies the base edge named by the entry field. | The leader lands on the thick shared edge, away from its endpoint dots. | In open space to the left, with a horizontal leader into the edge's interior. | Keep. |
| `F1` | Mesh, upper-left face | Names the region that owns the first blue loop. | The fill around the label identifies the face, apart from the arrow labeled below it. | Inside the blue perimeter, away from the side and its chevrons. | Keep. |
| `F2` | Mesh, lower-left face | Names the region with the reversed edge use. | The label belongs to the purple fill, with the loop name nearer the bold arrow. | In the lower part of the purple perimeter, above the sloping inset side. | Keep. |
| `F3` | Mesh, right face | Identifies the owner of the entry loop. | The label sits in the green region, separated from the green loop label nearer the edge. | Inside the right half of the green perimeter. | Keep. |
| `F1(loop1)` | Mesh, blue winding arrow | Names the directed use on the blue face for comparison with the circle. | Its nearest bold mark is the blue arrow rather than the neutral edge. | Above the blue shaft, on the face side of the arrow. | Keep. |
| `F2(loop2)` | Mesh, purple winding arrow | Identifies the use whose direction is reversed along the shared edge. | The purple shaft is the nearest winding mark. The face name is lower down. | Below the shaft and inside the purple perimeter. | Keep. |
| `F3(loop3)` | Mesh, green winding arrow | Maps the first radial member back to a directed edge use. | The text sits in the green strip off the matching bold arrow. The nearby purple use has its own label below. | To the right of the highlighted stretch, above the lower green outline. | Keep. |
| `F1(loop1)` | Circle, upper-left tick | Names the destination of the first radial next link. | The blue tick is nearest the label and matches the blue projected dot. | Above and outside the tick, with clearance from the copper head that approaches just below the text. | Keep. |
| `F2(loop2)` | Circle, lower-left tick | Names the next loop after the blue tick. | The purple tick and projected dot identify the loop. The green mesh corner below it is a separate point. | Below the purple tick, clear of the copper tip to its left and the green mesh silhouette below. | Keep. |
| `F3(loop3)` | Circle, right tick | Names the loop referenced by `e0.radial_start`. | Both tips stop short of the tick. The black arrow approaches from the right and the copper arc from below. The text sits beside both tips. | To the right of the tick, clear of the black chevron and the copper tip below. | Keep. |
| `e0.radial_start` | Circle, black entry dot | Tells the reader which stored reference starts the walk. | The black chevron points from the labeled dot to the green tick. The copper chevrons end their arcs near their own targets. | Above the dot in open space at the upper right. | Keep. |
| `F3` | Inset, left face card | Names the face represented by the card attached to the first loop node. | It names the rectangular face. The qualified text below names its loop. | Centered inside the left card, above the solid direction arrow. | Keep. |
| `F1` | Inset, middle face card | Names the face of the next linked loop. | The card encloses the name and has its own connector to the node. | Centered inside the middle card. | Keep. |
| `F2` | Inset, right face card | Names the face whose card shows the opposite winding. | The name belongs to the card rather than the reversed arrow on its bottom edge. | Centered inside the right card. | Keep. |
| `F3(loop3)` | Inset, left node | Identifies the target of the edge's entry pointer and the start of both walks. | The entry arrow and links meet the pill that contains the text. | Centered in the left green pill below its card. | Keep. |
| `F1(loop1)` | Inset, middle node | Identifies the intermediate stop in the forward and reverse walks. | The label sits inside the node the links meet. | Centered in the middle blue pill below its card. | Keep. |
| `F2(loop2)` | Inset, right node | Names the loop where the forward path wraps back to the first node. | Both wrap paths attach to the pill containing this name. | Centered in the right purple pill below its card. | Keep. |
| `e0.radial_start` | Inset, entry pointer | Maps the spatial entry callout to the start of the schematic links. | Its dark arrow enters the first pill, separately from the copper path. | Over the short arrow to the left of the first node. | Keep. Check at final width. |
| `radial next` | Inset, upper path | Identifies the direction of the straight copper links. | It sits above the direct forward arrow, away from the lowered reverse path. | Above the link between the first two nodes. | Keep. Check at final width. |
| `radial prev` | Inset, lower path | Identifies the reverse links, which the larger circle omits. | Its position below the pale return arrow identifies that path. | Below the lower link between the first two nodes. | Keep. Smallest text to recheck. |
| `per-face Loop` | Legend, winding symbol | Explains the dot and filled arrow drawn on the inset face perimeters. | Immediately follows the straight symbol. The next key uses a curved line and open head. | To the right of the dot and filled arrow, below the mesh. | Keep. |
| `Radial next` | Legend, arc symbol | Explains the open chevrons on the projected circle. | The adjacent arc ends with the same open head as the spatial links. | To the right of the arc in the bottom key. | Keep. |

### Removed in the preceding revision

| Text | Occurrence | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| `A` | Mesh, upper-right endpoint | The reading task does not name either endpoint. Its dot still shows where the edge ends. | The old text identified a vertex outside the radial traversal. | Near the upper-right endpoint and the start of the dotted guides. | Remove. |
| `B` | Mesh, lower-left endpoint | The edge and the winding arrows are enough to read direction. Its dot still shows where the edge ends. | The old text identified a vertex outside the radial traversal. | Below and left of the lower-left endpoint. | Remove. |

Scene verification and the visual inventory are separate records. The
saved scene contains 22 text objects, which match the 22 retained rows above.
The pending checks concern use in the guide.

SPDX-License-Identifier: CC0-1.0
