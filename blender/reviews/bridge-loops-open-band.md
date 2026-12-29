# RM.44 Bridge Loops open band

## Reading task

Which four edges join the two open chains to form three quads in
[Bridge Loops §2](../../operators/BRIDGE_LOOPS.md#2-the-structural-picture)?
Find the two rungs shared by adjacent quads.

Reviewed the [light WebP](../../assets/illustrations/bridge-loops-open-band-light.webp)
at 1440 × 1800, the 780 × 975 preview and the built guide at
390 × 844 and 1440 × 2100 CSS px in colour and grayscale.
Checked the expanded text diagram at both widths.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The gap between the chains above becomes three filled quads below. Count four heavy verticals including the two ends. | Pass |
| Preserves the text diagram | The image links to itself. Its alt text names the four pairs. The italic caption identifies the shared rungs. Text diagram opens the original sketch with both lists. The band walk and closed rings remain outside it. | Pass |
| Keeps only needed text | Before and After distinguish input and result. Each repeated vertex name lets the reader match an original endpoint to a rung. | Pass |
| Identifies each label's target | The a labels sit above their own dots and the b labels below. The gap between columns makes leaders unnecessary. | Pass |
| Uses spatial information | Each rung connects matching indices. The fixed columns show how the middle two rungs each separate two adjacent quads. | Pass |
| Shows the correct topology | Both views keep a0 → a1 → a2 → a3 and b0 → b1 → b2 → b3. Neither chain wraps. Nothing is removed. Add a0–b0, a1–b1, a2–b2 and a3–b3. The quads follow b0 → b1 → a1 → a0 → b0, b1 → b2 → a2 → a1 → b1 and b2 → b3 → a3 → a2 → b2. Each shared rung runs up in the quad to its left and down in the quad to its right. | Pass |
| Explains displaced geometry | Neither panel displaces geometry or adds an inset. | N/A |
| Distinguishes different relationships | The three fills have similar grayscale values. The heavier, darker rungs still separate them and stand out from the original edges. | Pass |
| Controls overlap | The divider clears After by about 8 CSS px on the phone and 20 on desktop. The closest gap from a dot to a b label is about 10 and 25 respectively. No strokes cross or double up. | Pass |
| Keeps identities and style consistent | Each vertex retains its name and position. The opaque fills run left to right from pale blue (#CBE2F1, as in RM.43) through lilac (#E1D9EF) to green (#CDE6DB). The caption keys the dark rungs (#172D44). The horizontal edges stay slate (#647B91). | Pass |
| Fits the document | Both views fit the 358 and 893 CSS px frames without clipping. The upper gap matches the span of the rungs below. The caption sits directly below the figure. | Pass |
| Reads on a phone | At 390 CSS px a1, b1 and the two shared verticals remain distinct without zoom or sideways motion. The expanded sketch scrolls within its box. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify input | two open chains | centred above A | Keep |
| a0 | upper | start A | left endpoint of A | above | Keep |
| a1 | upper | locate first joint | first interior dot of A | above | Keep |
| a2 | upper | locate second joint | second interior dot of A | above | Keep |
| a3 | upper | end A | right endpoint of A | above | Keep |
| b0 | upper | start B | left endpoint of B | below | Keep |
| b1 | upper | locate first joint | first interior dot of B | below | Keep |
| b2 | upper | locate second joint | second interior dot of B | below | Keep |
| b3 | upper | end B | right endpoint of B | below | Keep |
| After | lower | identify result | filled band | under divider above A | Keep |
| a0 | lower | find left boundary | top of first rung | above | Keep |
| a1 | lower | find first shared edge | top of second rung | above | Keep |
| a2 | lower | find second shared edge | top of third rung | above | Keep |
| a3 | lower | find right boundary | top of last rung | above | Keep |
| b0 | lower | start left quad | foot of first rung | below | Keep |
| b1 | lower | start middle quad | foot of second rung | below | Keep |
| b2 | lower | start right quad | foot of third rung | below | Keep |
| b3 | lower | turn up last rung | foot of last rung | below | Keep |

## Automated checks

The isolated scene verified with 55 objects. The WebP matches the
rendered PNG. The packed asset preserves all eight positions, six
chain edges, four rung endpoint pairs, three face orders, highlights
and labels. All eleven source snapshots match disk.

The strict build passed. The existing text, eleven code blocks,
fifteen tables and previous links remain intact. At both widths
Text diagram starts closed and opens to a single code block.
