# RM.96 Offset caps

## Reading task

How does `use_cap_endpoint` change the connection between the two rails
in [Offset Edgeloops §5](../../operators/OFFSET_EDGELOOPS.md#5-endpoint-caps-use_cap_endpoint)?
Find the selected edge ending at v. Trace the cap through r above and
the healed edge to the right boundary below.

The illustration and documentation reviewers found the figure ready.
The visual review covers the 1440 × 2880 light render, the
[WebP](../../assets/illustrations/offset-caps-light.webp), the
780 × 1560 preview and the built guide at 390 × 844 and 1440 × 2100
CSS px in colour, grayscale and with images hidden.

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The heavy edge leads to v from the left. Above, the solid path u–r–d turns around v. Below, the two rails stop at u and d. | Pass |
| Preserves the text diagram | The self-linked image names both paths in its alt text. The italic caption explains the cuts and the shared edge. With images hidden, Text diagram opens both settings and their last line together. The setting descriptions, boundary case and §5.1 stay outside it. | Pass |
| Keeps only needed text | Two settings identify alternative results. Each u, v and d locates the same vertex for comparison. Only the upper grid needs r. | Pass |
| Identifies each label's target | The letters sit beside individual dots. The v nearest the cap lies inside the upper triangle, close to the central ring and clear of both diagonals. The r lies above and right of the tip. | Pass |
| Uses spatial information | Both rails and the central column stay aligned. The two triangles share the short horizontal edge v–r. Directly below it the eye can follow one edge all the way to the boundary. | Pass |
| Shows the correct topology | Four left quads persist. The original right faces are triangles above, each beside a new pentagon. The capped path runs p–u–r–d–q. Below, both originals have five sides and the rails stop at u and d. Healing removes r and the short piece v–r. The far piece now ends at v. | Pass |
| Explains displaced geometry | Two left cuts lead back to the left ring. The dashes from u and d lead to the ring at v. Above, the fifth link bends below v–r and leads back to that same ring. The caption locates the gaps in the drawing. | Pass |
| Distinguishes different relationships | In grayscale the selected edge stays thicker than the solid rails and cap. Dashes bend away from the solid spokes. No bend carries a dot. Below, no dot or dash interrupts the healed edge. | Pass |
| Controls overlap | The closest label in each panel is v beside its ring. Its bounding box clears the ring by 35.36 px at full size, 8.85 CSS px on the phone and 21.93 CSS px on desktop in both colour and grayscale. The ring encloses a distinct dot. Only dots join mesh edges. | Pass |
| Keeps identities and style consistent | Identity follows the left quads and the two original right faces across both panels. The §3.4 rail uses the same rings and dashes. The captions explain the different uses of the heavy stroke. | Pass |
| Fits the document | The figure fills 358 × 714 and 893 × 1784 CSS px including borders. Both headings fit on a single line. Even the leftmost bends keep a margin and the last row clears the phone controls. | Pass |
| Reads on a phone | The short link below v–r stays dashed all the way to the tip. Its r and both u labels are legible without zooming or scrolling sideways. Only the text fence needs 57 CSS px of local scrolling to reach the final word. | Pass |

## Identities and style

The right faces keep their lavender and green tints as each grows
from a triangle to a pentagon in the comparison. The two new outer
pentagons appear only with the cap. Colours repeat across the grid.
For example, the quad above the upper rail is green throughout.
The pale blue, lavender and green fills are opaque, with RGB values
(203, 226, 241), (225, 217, 239) and (205, 230, 219).

The [§3.4 rail](../../assets/illustrations/offset-rail-light.webp)
uses the same opaque blue and lavender, dots, rings and bent dashes
at the cuts. Its caption identifies the heavy rail. Here the caption
identifies the heavy selection, which ends at v in both views.

## Face walks

The fixture uses A, B, C across the top, L, v, R across the middle
and D, E, F across the bottom. The left cuts p and q lie at L. Both
triangles use v–r, in opposite directions.

| Setting | Face | Boundary through return |
| --- | --- | --- |
| true | upper-left | L → v → u → p → L |
| true | lower-left | v → L → q → d → v |
| true | above-rail | p → u → B → A → p |
| true | below-rail | q → D → E → d → q |
| true | upper-right | v → r → u → v |
| true | lower-right | v → d → r → v |
| true | above-cap | r → R → C → B → u → r |
| true | below-cap | d → E → F → R → r → d |
| false | upper-left | L → v → u → p → L |
| false | lower-left | v → L → q → d → v |
| false | above-rail | p → u → B → A → p |
| false | below-rail | q → D → E → d → q |
| false | upper-right | v → R → C → B → u → v |
| false | lower-right | v → d → E → F → R → v |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| `use_cap_endpoint = true` | Upper | Setting that joins the rails | Names the whole view | Centred above grid | Keep |
| u | Upper | Start of cap | Upper rail end | Above right of dot | Keep |
| v | Upper | Endpoint inside cap | Central ring | Above right of ring | Keep |
| r | Upper | Cut joining both cap edges | Tip of cap | Above right of dot | Keep |
| d | Upper | End of cap | Lower rail end | Below right of dot | Keep |
| `use_cap_endpoint = false` | Lower | Setting that heals the cut | Names the whole view | Below divider and above grid | Keep |
| u | Lower | Surviving upper cut | End of upper rail | Above right of dot | Keep |
| v | Lower | Start of healed span in the drawing | Central ring | Above right of ring | Keep |
| d | Lower | Surviving lower cut | End of lower rail | Below right of dot | Keep |

## Scene and page checks

The packed light scene passed `verify_pair` and matched both model
snapshots. Vertex, edge and face counts are 14, 21 and 8 above and
13, 18 and 6 below. The edge `far` has stored ends (R, r) above and
(R, v) below. Its loops keep their IDs. Both display groups retain
the shared offsets. The eleven embedded sources match disk.

The PNG and WebP match in RGB. The original fence and surrounding
text match the guide before placement. With images hidden, closing
Text diagram restores the original closed capture byte for byte at
both widths.

SPDX-License-Identifier: CC0-1.0
