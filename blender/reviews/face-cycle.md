# RM.03 Face loop cycle review

**Render.** The light render at `blender/previews/face-loop-light.png`,
reviewed at 1180 px and 960 px and in grayscale at 1180 px.

**Passage and reading task.** [Faces and Loop Cycles, §4.2](../../RADIAL_EDGE_STRUCTURE.md#faces-and-loop-cycles--the-loops-around-a-face)
and [Loop cycle traversal, §6.3](../../RADIAL_EDGE_STRUCTURE.md#63-loop-cycle--boundary-of-a-face).
Trace the quad's winding and match each directed use to its face, start
vertex, and edge in the linked-list inset.

## Checklist answers

| Check | Answer and observation | Result and any follow-up |
| --- | --- | --- |
| Supports the passage | The blue arrows follow the face winding from each inset corner. The small right-hand graph identifies the same loops and their stored links. | Pass for the reviewed render. |
| Keeps only needed text | The header, summary, footer, source citation, and two prose notes repeat information the passage can carry. The individual edge and vertex IDs are used by the inset references. | **Fail** on the inherited prose. Record the removals below before guide placement. |
| Identifies each label's target | Each edge ID sits outside its neutral edge. Each loop ID sits inside its blue side. The corner vertex IDs sit outside the neutral vertices, while every inset dot touches its own arrow. | Pass. |
| Uses spatial information | The left view locates the start vertex before the outgoing direction. The inset exposes reverse links and lists the referenced face, vertex, and edge. | Pass. |
| Shows the correct topology | The winding and forward graph both show `L0 → L1 → L2 → L3 → L0`. The pale links show `L0 → L3 → L2 → L1 → L0`. The inset triplets and the start dots agree with the fixture. | Pass. |
| Explains displaced geometry | Every thin inset side is parallel to its mesh edge. The four blue dots lie just inside their corresponding neutral corner dots. | Pass. |
| Distinguishes different relationships | In grayscale the larger inset dots and heavy solid arrows identify winding, while thin outline strokes connect the perimeter. In the schematic the two link directions have distinct strokes and labeled samples. | Pass. |
| Controls overlap | The nearest arrow/label pairs are `L1` and `L3` on the vertical sides. Both labels are inside the rectangle and clear of their shafts. The inset and mesh corner dots remain distinct at 960 px. | Pass. |
| Keeps identities and style consistent | The same `L0` names the lower edge use and the first linked node. The inset outline, blue starting dots, and solid winding arrows match RM.01 and the boundary view of RM.04. The schematic colors identify next and prev with its key. | Pass for the winding update. |
| Fits the document | Nothing clips at either review width. The inset's face/vertex/edge triplets are the smallest labels. | Pending final page width and placement. |

## Label inventory

| Text | Occurrence | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| `F0` | Mesh center | Names the owner referenced by the graph. | Fill surrounds the label. | Centered inside all four sides. | Keep. |
| `e0` | Mesh bottom | Maps to the first triplet. | Nearest the plain bottom mesh edge. | Outside that edge, halfway along. | Keep. |
| `e1` | Mesh right | Maps to the second triplet. | Nearest the plain right edge. | Outside the right midpoint. | Keep. |
| `e2` | Mesh top | Maps to the third triplet. | Nearest the plain top edge. | Above the top midpoint. | Keep. |
| `e3` | Mesh left | Maps to the fourth triplet. | Nearest the plain left edge. | Outside the left midpoint. | Keep. |
| `v0` | Mesh lower-left | Names `L0`'s vertex. | Closest to the neutral lower-left dot. | Outside both adjoining sides. | Keep. |
| `v1` | Mesh lower-right | Names `L1`'s vertex. | Closest to the neutral lower-right dot. | Outside both adjoining sides. | Keep. |
| `v2` | Mesh upper-right | Names `L2`'s vertex. | Closest to the neutral upper-right dot. | Outside both adjoining sides. | Keep. |
| `v3` | Mesh upper-left | Names `L3`'s vertex. | Closest to the neutral upper-left dot. | Outside both adjoining sides. | Keep. |
| `L0` | Mesh lower arrow | Names the first directed use. | Closer to the inset arrow than the mesh edge label. | Above the blue shaft. | Keep. |
| `L1` | Mesh right arrow | Names the second directed use. | Nearest the upward arrow. | Left of that arrow and inside the face. | Keep. |
| `L2` | Mesh top arrow | Names the third directed use. | Nearest the leftward arrow. | Below the top shaft. | Keep. |
| `L3` | Mesh left arrow | Names the returning use. | Nearest the downward arrow. | Right of the left shaft. | Keep. |
| `L0` | Inset top node | Identifies the target of the entry pointer. | Beside the node that receives the dark arrow. | Right of the top dot. | Keep. |
| `F0 / v0 / e0` | Inset top reference | States the three elements of `L0`. | Close to the top node and separate from its ID. | Above and to the right. | Keep. |
| `L1` | Inset right node | Identifies the second loop. | Adjacent to the right dot. | Outside the link cycle. | Keep. |
| `F0 / v1 / e1` | Inset right reference | States the three elements of `L1`. | The nearest node is `L1`. | Below the right node. | Keep. |
| `L2` | Inset bottom node | Identifies the third loop. | Adjacent to the bottom dot. | To the right of the dot. | Keep. |
| `F0 / v2 / e2` | Inset bottom reference | States the three elements of `L2`. | Below `L2` and clear of the arrows. | Under the bottom dot. | Keep. |
| `L3` | Inset left node | Identifies the last loop before return. | Adjacent to the left dot. | Outside the link cycle. | Keep. |
| `F0 / v3 / e3` | Inset left reference | States the three elements of `L3`. | The nearest node is `L3`. | Below the left node. | Keep. |
| `FACE LOOP CYCLE` | Inset heading | Names the linked walk. | Sits over the inset alone. | Above the entry field. | Keep. |
| `F0.loop_start = L0` | Inset entry field | Identifies the face's stored head. | Uses the same face and loop names as the mesh. | Above the graph, near the entry pointer. | Keep. |
| `next` | Inset legend | Identifies forward links. | The sample shows its heavier arrow. | Beside the first sample. | Keep. |
| `prev` | Inset legend | Identifies reverse links. | Its arrow backs the preceding sample's direction. | Beside the second sample. | Keep. |
| `L0 → L1 → L2 → L3 → L0` | Inset order line | Repeats the forward path present on the mesh and graph. | The return is explicit. | Under the key. | Move to prose. |
| `List v0, v1, v2, v3: the head starts at L0.` | Inset first note | Gives creation context for the head. | Names the same loop and vertices already labeled. | Below the order line. | Move to prose. |
| `Each edge joins l.vert to l.next.vert.` | Inset second note | Explains the incidence invariant. | It is general prose about the sketch. | Beneath the first note. | Move to prose. |
| `RADIAL MESH  /  STRUCTURE STUDIES` | Top heading | Identifies the illustration series. | Applies to the whole figure. | Above the title. | Remove at guide placement. |
| `One face. Four directed edge uses.` | Top title | Names the quad example. | Applies to both views. | Above the summary. | Move to caption. |
| `Each loop starts at one vertex and follows one edge of this face.` | Top summary | Describes the spatial glyphs in prose. | Fits the heading rather than any particular mark. | Above both drawings. | Move to prose. |
| `A loop is one directed edge use. A face-loop cycle links all the loops bounding that face.` | Footer note | Restates the passage's definition. | Talks about both panels. | Below the drawings. | Move to prose. |
| `vertex` | Footer key | Explains the neutral dot. | Dot next to text. | In the key row. | Keep. |
| `edge` | Footer key | Explains the neutral stroke. | Straight sample next to text. | In the key row. | Keep. |
| `face` | Footer key | Explains the filled region. | Swatch next to text. | In the key row. | Keep. |
| `per-face Loop` | Footer key | Explains the shared winding arrow. | Dot and filled head match the mesh glyph. | In the key row after the solid sample. | Keep. |
| `RADIAL_EDGE_STRUCTURE.md §4.1–4.3 / §6.3` | Footer source | Locates the corresponding passage in the guide. | Reads as a source mention. | At the far right. | Omit from the guide image. |

The inventory covers 37 rendered labels. The winding update passes scene
verification, and the review records the legacy text to trim for guide use.

SPDX-License-Identifier: CC0-1.0
