# RM.34 Bevel custom turns

## Reading task

Which span gets the extra advance at n = 4 in
[Bevel §8.6.3.1(4).1](../../operators/bevel/08-06-03-00-custom-profile.md#custom-profile-evaluation-model)?
Find the heavy link in each control polygon. Compare its endpoints
with the winning span in the score table.

Inspected the [light WebP](../../assets/illustrations/bevel-custom-turns-light.webp)
at 1440 × 2400 and the 780 × 1300 preview. Checked the built page in
colour and grayscale at 390 × 844 (2×) and 1440 × 2100 (1×). Inside
the border the image measures about 324 × 540 and 835 × 1391 CSS px.

## Control polygons and advances

Both paths start at P0 (1,0) and stop at P3 (0,1).
Reflect the upper polygon across y = x and reverse the order.
The two interior points exchange indices.

| Net | P1 | P2 | Heavy link | Advances |
|---|---|---|---|---|
| LATE_TURN | (0.85,0.10) | (0.20,0.35) | P2–P3 | [1, 1, 2] |
| EARLY_TURN | (0.35,0.20) | (0.10,0.85) | P0–P1 | [2, 1, 1] |

The control polygon bends 51.86° at P2 above and P1 below.
The ranking measures the turn between a span’s endpoint tangents.
The largest turn is 25.93° in both rows.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The last link above and the first below take the extra advance. Their endpoints identify the spans that score 25.93° in the table. | Pass |
| Preserves the text diagram | The linked image names both winners in its alt text. The italic caption distinguishes the tangent turn from the polygon bend. Text diagram contains both original coordinate rows with their turns. Both tables remain visible. | Pass |
| Keeps only needed text | The two headings key the caption. The four control indices in each view locate the spans. Only the interior names distinguish late from early. | Pass |
| Identifies each label's target | Each P0 lies to the right of its dot, each P3 to the left. The interior names clear both links at each bend. | Pass |
| Uses spatial information | The common frame aligns P0 and P3. The sharper bend changes from P2 above to P1 below, where the heavy first link ends. | Pass |
| Shows the correct topology | Follow P0 → P1 (late) → P2 (late) → P3 and P0 → P1 (early) → P2 (early) → P3. Both stop at P3. Only the endpoints coincide. All three links have distinct endpoint pairs across panels. | Pass |
| Explains displaced geometry | Both panels use widget coordinates directly. No inset or projection is present. | N/A |
| Distinguishes different relationships | In grayscale at phone width both heavy links measure about 3 CSS px across and the middle links about 2. The short P2–P3 link below remains clear. | Pass |
| Controls overlap | The closing parenthesis of P1 (early) comes closest to the heavy stroke from P0. At a gray cutoff of 185 out of 255 the nearest pixel centres are 7.6 CSS px apart on the phone and 19.9 on desktop. No links cross. | Pass |
| Keeps identities and style consistent | P0 and P3 keep their names. The headings, dots and chords follow RM.33. Here the caption explains the heavy stroke for two advances. No face tints apply. | Pass |
| Fits the document | At 324 and 835 CSS px the two views fit in item 1 with all four controls in each frame. The original code blocks scroll independently. | Pass |
| Reads on a phone | P1 (early) and both winning spans remain legible at 390 CSS px without zoom or sideways scrolling. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify LATE_TURN in the caption | first polygon | centred above | Keep |
| P0 | upper | start span 0 | first point | right of dot | Keep |
| P1 (late) | upper | locate the 12.65° turn | smaller bend | above dot | Keep |
| P2 (late) | upper | start winning span 2 | sharper bend | below dot | Keep |
| P3 | upper | end span 2 | last point | left of dot | Keep |
| After | lower | identify EARLY_TURN in the caption | reflected polygon | centred below divider | Keep |
| P0 | lower | start winning span 0 | first point | right of dot | Keep |
| P1 (early) | lower | end winning span 0 | sharper bend | below dot | Keep |
| P2 (early) | lower | locate the 12.65° turn | smaller bend | right of dot | Keep |
| P3 | lower | end span 2 | last point | left of dot | Keep |

## Automated checks

The isolated scene passed `verify_scene.py` with 26 objects. Checked
the packed coordinates, reflected order, unsigned control bends,
three links per path, stroke weights, empty radials and ten labels.
All eleven source snapshots match disk.

The strict build passed. The built page preserves all 27 code blocks
and previous link targets. At both widths the disclosure stays inside
item 1. Both the score table with its inverted measure and the allotment
table stay visible with the disclosure shut. Step (5) follows the list.
