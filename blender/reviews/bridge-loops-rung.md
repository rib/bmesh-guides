# RM.45 Bridge Loops rung

## Reading task

Which rung rotates in the first example in
[Bridge Loops §7.2](../../operators/BRIDGE_LOOPS.md#72-what-the-angle-metric-changes)?
Locate 1–3 in both views and find the triangles on either side
of the heavy edge.

Reviewed the [light WebP](../../assets/illustrations/bridge-loops-rung-light.webp)
at 1440 × 1620, the 780 px wide preview and the built guide at
390 × 844 and 1440 × 2100 CSS px in colour and grayscale.
Checked the expanded text diagram at both widths.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The dark rung connects 1 and 4 above and 2 and 3 below. The lighter diagonal stays between 1 and 3. | Pass |
| Preserves the text diagram | The self-linked image names both rungs and the fixed diagonal in its alt text. The italic caption keys the headings to the beautify pass. Text diagram opens the unchanged paired sketch. The result sets and blocked example remain outside it. | Pass |
| Keeps only needed text | Before and After identify the stages. Both sets of five labels let the reader check each triangle against the vertex sets in the text. | Pass |
| Identifies each label's target | The numbers 0, 1 and 2 sit below their own dots. The other two numbers sit above the top corners. No leaders are needed. | Pass |
| Uses spatial information | The outline 0 → 1 → 2 → 4 → 3 → 0 stays fixed. The lower heavy edge meets the thin diagonal at 3. Above, they meet at 1. | Pass |
| Shows the correct topology | The triangle 3 → 0 → 1 → 3 survives. The two triangles 4 → 1 → 2 → 4 and 3 → 1 → 4 → 3 share 1–4. Beautify replaces them with 3 → 1 → 2 → 3 and 4 → 3 → 2 → 4 sharing 2–3. All five original vertices remain. | Pass |
| Explains displaced geometry | The caption explains that the view down Z hides the unit rise at 2. The coordinate table places the other four vertices at z = 0. Both panels preserve the plan positions. | Pass |
| Distinguishes different relationships | In grayscale the dark, heavy rung stands out against the lighter boundary and diagonal in each panel. | Pass |
| Controls overlap | Labels 0, 1 and 2 clear their dots by about 18 device px at 2× on the phone, or 9 CSS px, and 22 CSS px on desktop. The divider clears After by about 10 and 26 CSS px respectively. No edges cross. | Pass |
| Keeps identities and style consistent | Each number tracks the same vertex. The opaque green fill (#CDE6DB) stays on 0, 1 and 3. Blue (#CBE2F1) and lavender (#E1D9EF) distinguish the faces on the heavy edge in each panel. These tints match RM.44. | Pass |
| Fits the document | Both views fit the 358 and 893 CSS px frames. The caption immediately below explains the projection. All labels clear the edges of the frame. | Pass |
| Reads on a phone | At 390 CSS px the narrow digit 1 and the oblique edges meeting at 3 remain distinct without zoom or sideways motion. The expanded sketch scrolls within its box. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the triangulated band | input to beautify | centred above 3 | Keep |
| 0 | upper | locate fixed triangle | leftmost bottom dot | below | Keep |
| 1 | upper | start original rung | middle bottom dot | below | Keep |
| 2 | upper | identify elevated apex | rightmost bottom dot | below | Keep |
| 3 | upper | end fixed diagonal | upper left dot | above | Keep |
| 4 | upper | end original rung | upper right dot | above | Keep |
| After | lower | identify result | band after beautify | under divider above 3 | Keep |
| 0 | lower | match fixed triangle | leftmost bottom dot | below | Keep |
| 1 | lower | follow retained diagonal | middle bottom dot | below | Keep |
| 2 | lower | start replacement rung | rightmost bottom dot | below | Keep |
| 3 | lower | locate both diagonals' common end | upper left dot | above | Keep |
| 4 | lower | see former endpoint off the rung | upper right dot | above | Keep |

## Automated checks

The isolated scene verified with 44 objects. The WebP matches the
rendered PNG. The packed asset preserves all five coordinates, both
triangle sets, the highlighted rungs and the label lists. The new
rung and both replacement faces have fresh IDs. All eleven source
snapshots match disk.

The strict build passed. The original text, eleven code blocks,
fifteen tables and previous links remain intact. At both widths
Text diagram starts closed and opens to a single code block.
