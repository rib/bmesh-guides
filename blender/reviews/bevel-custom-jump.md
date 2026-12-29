# RM.32 Bevel custom jump

## Reading task

Why does the split net in
[Bevel §8.6.3.1(4).3](../../operators/bevel/08-06-03-00-custom-profile.md#custom-profile-evaluation-model)
give a jump from P0 to P3 at n = 2? Locate the two selected spans
above. Compare their endpoints with the three dots below.

Inspected the [light WebP](../../assets/illustrations/bevel-custom-jump-light.webp)
at 1440 × 2400 and the 780 × 1300 preview. Checked the built page
in colour and grayscale at 390 × 844 (2×) and 1440 × 2100 (1×).
Inside the border the image measures about 324 × 540 and 835 × 1391 CSS px.

## Control points and slots

The upper control polygon runs from P0 at (1,0) through P1 at
(0.90,0.40), P2 at (0.60,0.55) and P3 at (0.10,0.60) to P4 at (0,1).
The view uses widget coordinates before the cell swap. Each curved
span has one link joining its endpoints.

| Selected span | First write | Second write |
|---|---|---|
| 0 | P0 at 0 | P1 at 1 |
| 3 | P3 at 1, replacing P1 | P4 at 2 |

Spans 1 and 2 have no allocation, so neither writes P2. The sampled
chain follows P0 → P3 → P4. The link P0–P3 is new. P3–P4 keeps
its endpoints and ID. Neither path closes.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The two heavy outer links have four endpoints. Only P0, P3 and P4 survive below. The diagonal directly joins the two selected starts. | Pass |
| Preserves the text diagram | The linked image names both selections and both output chords in its alt text. The italic caption gives both omissions. Text diagram retains the solid and dashed key and all three slots. The split-net table follows outside the disclosure. | Pass |
| Keeps only needed text | Two headings match the caption. The five control names locate the four spans. The three repeated names identify each output slot. | Pass |
| Identifies each label's target | P0 and P1 lie to the right of their dots, P3 and P4 to the left. P2 centres above the only dot between the thin links. | Pass |
| Uses spatial information | At equal scale the P0–P3 chord cuts across the bend through P1 and P2. The remaining steep P3–P4 chord keeps its position. | Pass |
| Shows the correct topology | Five dots with four consecutive links above become three dots with two links below. There is no dot on the new chord, no face and no loop arrow. | Pass |
| Explains displaced geometry | The shared coordinates stay fixed. No inset, projection or displaced element is present. | N/A |
| Distinguishes different relationships | In grayscale both outer strokes remain darker and thicker than the middle links. On the phone they measure about 3.5 CSS px across against about 2 on the middle run. The caption explains this key for the upper view. | Pass |
| Controls overlap | The nearest label is P2 above its dot. Dark pixel centres are about 12.5 CSS px apart on the phone and 31.1 on desktop. No link crosses another. | Pass |
| Keeps identities and style consistent | The two views align P0, P3 and P4. As in RM.30 dark strokes emphasize selected edges. Here the caption limits selection to the control polygon, so both output chords use normal weight. No face tints apply. | Pass |
| Fits the document | The two views fit in item 3 at both widths. The list keeps its three consequences, both omission bullets and the split-net table when the diagram opens. The lower view uses the same frame for direct comparison. | Pass |
| Reads on a phone | The numeral in P1 and the zero in P0 stay distinct at 390 CSS px. Both thin links remain traceable without zoom or sideways scrolling. The long original text diagram scrolls within its own block when expanded. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify control polygon | full net | above | Keep |
| P0 | upper | start span 0 | first point | lower right | Keep |
| P1 | upper | identify overwritten sample | end of span 0 | right of dot | Keep |
| P2 | upper | identify unwritten sample | meeting of skipped spans | above dot | Keep |
| P3 | upper | start span 3 | first point on left heavy link | left of dot | Keep |
| P4 | upper | end span 3 | last point | upper left | Keep |
| After | lower | identify output chain | sampled net | above | Keep |
| P0 | lower | slot 0 | start of jump | lower right | Keep |
| P3 | lower | slot 1 | end of jump | left of bend | Keep |
| P4 | lower | slot 2 | last sample | upper left | Keep |

## Automated checks

The isolated scene passed `verify_scene.py` with 26 objects.
Checked the packed coordinates, endpoints, selection weights,
empty radials and ten text objects. Replaying the writes from the
two selected spans gave the three output points in order. All eleven
source snapshots match disk.

The strict build passed. At both widths item 3 held the figure,
disclosure and explanation with the sketch open and closed. Item 4
followed it. Grouping the four items in one list preserved all 27
rendered code blocks, the eight-row table and link targets. Step (5)
follows the list.
