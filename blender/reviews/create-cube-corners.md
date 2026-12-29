# RM.51 Create Cube corners

## Reading task

Which three corners share an edge with a given index in
[Create Cube §2.1](../../operators/CREATE_CUBE.md#21-the-eight-corners-and-their-creation-order)?
Match the eight loose points above to the eight dots below.
Start at 0 and follow the three directions to 4, 2 and 1.

The illustration review covered the 1440 × 3120 render and
[light WebP](../../assets/illustrations/create-cube-corners-light.webp),
the 780 px wide preview and eight captures of the built section.
At 390 × 844 and 1440 × 2100 CSS px, these show colour, grayscale,
the caption and the expanded Text diagram with the image hidden.

## Edge families and boundaries

With size 2 and the identity transform, the coordinates are ±1.
The view from (1, −2, 1) toward the origin puts 5 nearest and 2
farthest from the viewer. Each step below changes one sign from
negative to positive. In reverse, the same step clears that bit.

| Axis | Bit weight | Direction on the page | Edges |
|---|---|---|---|
| +x | 4 | down and right | 0 → 4, 1 → 5, 2 → 6, 3 → 7 |
| +y | 2 | up and right | 0 → 2, 1 → 3, 4 → 6, 5 → 7 |
| +z | 1 | straight up | 0 → 1, 2 → 3, 4 → 5, 6 → 7 |

The lower panel shows incidence without arrows or entry pointers.
These outward walks follow the fixture and the example in
[§3](../../operators/CREATE_CUBE.md#3-face-construction-and-winding).

| Face | Normal | Corners through the return |
|---|---|---|
| f0 | −x | 0 → 1 → 3 → 2 → 0 |
| f1 | +x | 4 → 6 → 7 → 5 → 4 |
| f2 | −y | 0 → 4 → 5 → 1 → 0 |
| f3 | +y | 2 → 3 → 7 → 6 → 2 |
| f4 | −z | 0 → 2 → 6 → 4 → 0 |
| f5 | +z | 1 → 5 → 7 → 3 → 1 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Find 0 at lower left in both views. Its three neighbours give the bit weights. The three families above account for all twelve edges. | Pass |
| Preserves the text diagram | The image links to itself. The alt text identifies both stages and the italic caption gives the view, three steps and both crossings. With the image hidden, Text diagram opens to the unchanged cube sketch and axis key alone. The sign table, formula and following paragraph stay visible. | Pass |
| Keeps only needed text | Two headings distinguish construction stages. Each of the eight numerals in each panel connects one mark to the sign table and its counterpart. There are no other labels. | Pass |
| Identifies each label's target | The outside numbers clear the silhouette. Inside, 2 sits above and left of the far dot and 5 below and right of the near dot. Each is on the clear side of its own vertical edge. | Pass |
| Uses spatial information | Corner 2 appears behind the middle of the −y face. Its three edges emerge through the tint. At the two crossings the near strokes continue across the lighter lines. | Pass |
| Shows the correct topology | All eight corners survive. After adds six quads sharing twelve edges, each with two opposite uses in the walks above. Every dot has three neighbours. No mark disappears. | Pass |
| Explains displaced geometry | Both views use the same positions and scale. There is no displacement or inset. | N/A |
| Distinguishes different relationships | In grayscale, the near strokes measure about 119 out of 255, rear strokes 163–164 and fill about 234. Edge 2–3 passes behind 1–5 and 2–6 behind 4–5. The lighter segments align across each darker stroke. Neither crossing has a dot. No key is needed. | Pass |
| Controls overlap | The closest label is 4 beside 4–6 in After. The distance between pixel centres is about 5.7 device px on the 2× phone and 7.1 on the 1× desktop. For 3 beside 1–3 the distances are 10.8 and 13.5. The other labels also clear the marks and text. | Pass |
| Keeps identities and style consistent | **Identity.** The indices, offsets and positions match across panels. **Style.** The headings, divider, dots and edge strokes match [RM.50](../../assets/illustrations/create-cone-wall-light.webp). The pale aqua and lilac tints here use 0.34 face opacity so the reader can follow the lighter rear edges named in the caption. | Pass |
| Fits the document | The figure fills the 358 and 893 CSS px frames after the index explanation. The space around the upper points corresponds to the lower faces. The lowest digit 4 and the rear dot 2 fit without clipping. | Pass |
| Reads on a phone | At 390 CSS px, the hardest line to trace is 2–6 behind 4–5. Its two segments stay aligned and legible in grayscale. Neither the figure nor the open sketch needs zoom or horizontal scrolling. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the loose points | first stage | centred above the points | Keep |
| 0 | upper | all signs negative | bottom of leftmost pair | below left of dot | Keep |
| 1 | upper | only z positive | top of leftmost pair | above left of dot | Keep |
| 2 | upper | only y positive | far point inside the outline formed by the points | above left of dot | Keep |
| 3 | upper | y and z positive | highest point | left and slightly above dot | Keep |
| 4 | upper | only x positive | lowest point | right and slightly below dot | Keep |
| 5 | upper | x and z positive | near point inside the outline formed by the points | below right of dot | Keep |
| 6 | upper | x and y positive | bottom of rightmost pair | below right of dot | Keep |
| 7 | upper | all signs positive | top of rightmost pair | above right of dot | Keep |
| After | lower | identify the assembled cube | second stage | centred below divider and above cube | Keep |
| 0 | lower | start all three positive steps | foot of 0–1 | below left of dot | Keep |
| 1 | lower | end the +z step from 0 | left end of 1–5 | above left of dot | Keep |
| 2 | lower | end the +y step from 0 | meeting of the three light edges | above left of dot, clear of 2–3 | Keep |
| 3 | lower | follow 2–3 behind 1–5 | highest dot | left and slightly above, clear of 1–3 | Keep |
| 4 | lower | end the +x step from 0 | foot of 4–5 | right and slightly below, clear of 4–6 | Keep |
| 5 | lower | locate the near edges at both crossings | junction of 1–5, 4–5 and 5–7 | below right of dot, clear of 4–5 | Keep |
| 6 | lower | follow 2–6 behind 4–5 | foot of 6–7 | below right of dot | Keep |
| 7 | lower | locate the opposite corner from 0 | meeting of the edges from 3, 5 and 6 | above right of dot | Keep |

## Automated checks

The packed scene check verified the sign coordinates, fixed labels,
three neighbours per corner, six outward face walks, opposite edge
uses and depth at both projected crossings. The eleven packed source
snapshots match disk. The WebP and PNG match pixel for pixel.

The strict site build passed. All eight code blocks, six tables and
prior links survive. The sketch and key match the original fence
byte for byte. The disclosure opened and closed at both widths.
