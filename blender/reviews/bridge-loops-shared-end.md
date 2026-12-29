# RM.46 Bridge Loops shared end

## Reading task

Where do the two open paths meet in
[Bridge Loops §3.4](../../operators/BRIDGE_LOOPS.md#34-selections-with-a-branch-vertex)?
Find the branch at b and follow the old seed b–t in the second list.

Reviewed the [light WebP](../../assets/illustrations/bridge-loops-shared-end-light.webp)
at 1440 × 1620, the 780 px wide preview and the built guide at
390 × 844 and 1440 × 2100 CSS px in colour and grayscale.
Checked the expanded text diagram at both widths.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy paths approach t from opposite sides. Only the second follows b–t. | Pass |
| Preserves the text diagram | The image links to itself. Its alt text names the two starts and the common end. The italic caption gives both lists. Text diagram opens the unchanged sketch and leaves the edge order, both lists and all three numbered steps visible. | Pass |
| Keeps only needed text | Before and After distinguish the stages either side of step 3. Repeating the seven names lets the reader match the two paths to the same wires. | Pass |
| Identifies each label's target | The five names above each row align with separate dots. The labels w and z sit below the lower pair. No leaders are needed. | Pass |
| Uses spatial information | The branch drops from b to w. Vertex t sits one edge to the right of b, directly above z. The gap between t and z stays open. | Pass |
| Shows the correct topology | Both views keep (y,x), (x,b), (b,t), (t,u), (w,z), (b,w) in that order. Step 2 keeps u → t. Step 3 adds z → w → b → t. Both lists survive. Neither closes. No vertices or edges are added or removed. | Pass |
| Explains displaced geometry | Both views use identical positions without insets or displacement. | N/A |
| Distinguishes different relationships | In grayscale the heavy stroke ends at t from the right above and from the left below. The thin wires y–x and x–b remain visible outside both paths. | Pass |
| Controls overlap | The descender of y clears its dot in both panels by about 16 device px at 2× on the phone, or 8 CSS px, and 20 CSS px on desktop. The divider clears After by about 8.5 and 22 CSS px respectively. No wires cross. | Pass |
| Keeps identities and style consistent | The same lowercase names identify all seven vertices in both panels. As in RM.45, heavy edges use dark ink (#172D44) and thin edges use slate (#647B91). The caption keys the change in highlight. The wires have no face fills. | Pass |
| Fits the document | The whole figure fits the 358 and 893 CSS px frames. The caption immediately below relates the highlights to steps 2 and 3. No mark clips. | Pass |
| Reads on a phone | At 390 CSS px the t label and changes in stroke weight remain clear without zoom or sideways motion. The expanded sketch fits too. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify step 2 | first kept list | centred above b | Keep |
| y | upper | locate first seed start | leftmost dot | above | Keep |
| x | upper | trace discarded approach | second dot | above | Keep |
| b | upper | locate skipped branch | three-wire junction | above | Keep |
| t | upper | end first list | fourth dot | above | Keep |
| u | upper | start first list | rightmost dot | above | Keep |
| w | upper | locate next seed | lower bend | below | Keep |
| z | upper | locate future start | lower right dot | below | Keep |
| After | lower | identify step 3 | additional list | under divider above b | Keep |
| y | lower | check excluded seed | leftmost dot | above | Keep |
| x | lower | check excluded approach | second dot | above | Keep |
| b | lower | turn onto old seed | three-wire junction | above | Keep |
| t | lower | find shared end | fourth dot | above | Keep |
| u | lower | match first path's start | rightmost dot | above | Keep |
| w | lower | turn upward | lower bend | below | Keep |
| z | lower | start second path | lower right dot | below | Keep |

## Automated checks

The isolated scene verified with 44 objects. The WebP matches the
rendered PNG. The packed states have identical topology. All six
ordered endpoint pairs, highlights and labels match the fixture.
All eleven source snapshots match disk.

The strict build passed. The existing text, eleven code blocks,
fifteen tables, numbered lists and previous links remain intact.
The two earlier disclosures open independently. At both widths
Text diagram starts closed and opens to a single code block.
