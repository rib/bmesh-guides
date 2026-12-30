# RM.93 Edge-Net Prepare pairings

## Reading task

How do the same two chains close into a ring or a bowtie in
[Edge-Net Prepare §5.2](../../operators/EDGENET_PREPARE.md#52-two-chains-two-connecting-edges-bowtie-avoided)?
Trace each option from a back to a. Which pairing wins here?

The review covers the [light WebP](../../assets/illustrations/edgenet-prepare-pairings-light.webp)
and PNG at 1440 × 2304, the 780 × 1248 phone preview and the
built guide at 390 × 844 and 1440 × 2100 CSS px. The image
occupies 358 and 893 CSS px across, including the border.
The captures show colour, grayscale and the disclosure with
images hidden. Compare the wire styles with the
[§5.1 square](../../assets/illustrations/edgenet-prepare-square-light.webp).

## The two closures

Both chains contain one edge. In each panel, a–b is above c–d.
Both run left to right. The upper and lower views show alternative
ways to connect their endpoints.

| Panel | First bridge | Second bridge | Closed walk |
|---|---|---|---|
| Clean ring | a to c | b to d | a–b–d–c–a |
| Bowtie | a to d | b to c | a–b–c–d–a |

Both walks take the second bridge from b and use the first
bridge in reverse to return to a. In the ring, d–c traverses
the second chain in reverse. The bowtie uses c–d in order.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy sides close a ring. The crossed pair below shows why the same four corners can also form a bowtie. Both scoring triangles turn the same way in the ring. The caption identifies it as the choice for these corners. | Pass |
| Preserves the text diagram | The self-link names both options and both pairs in its alt text. The italic caption supplies the thin chains omitted in the sketch and explains X. With images hidden the two quad orders, sketch and caption give both complete walks. Text diagram toggles only the original fence. The tie rule and endpoint order remain visible. | Pass |
| Keeps only needed text | The headings distinguish alternatives. Each panel needs all four letters to identify both ends of each heavy wire independently. | Pass |
| Identifies each label's target | Both headings centre over their wires. Each letter sits outside its own dot, clear of the wire and of the other three names. No leader is needed. | Pass |
| Uses spatial information | The four corners stay fixed. In the upper panel, the right side runs from b down to d. In the lower panel the diagonal goes to c. | Pass |
| Shows the correct topology | Four dots per panel. The two chains survive in each option. Each adds just its two bridges in the table. Nothing is removed. Neither drawing contains a face, loop glyph, entry or extra diagonal for scoring. | Pass |
| Explains displaced geometry | Both panels use the same positions and scale. There are no offsets, projections to trace or insets. | N/A |
| Distinguishes different relationships | In grayscale both horizontal wires are lighter and thinner than the bridges. The caption explains the distinction. The crossing lacks the dot that marks each junction. | Pass |
| Controls overlap | The smallest gap separates the divider from “Bowtie”. All eight letters clear their dots. The two diagonals continue straight through X without a dot or a join. | Pass |
| Keeps identities and style consistent | **Identity.** Each corner keeps its letter in both alternatives. The square in §5.1 uses a and b for the ends of a separate chain. **Style.** The same dark dots, slate input wires, heavier navy bridges, pale divider and empty interiors carry over. Neither figure uses arrows. Headings name options here and stages in §5.1. | Pass |
| Fits the document | The panels fit together between the tie rule and caption at both widths. The small c stays open and clear of the frame. The open centre of the ring makes the absence of a diagonal clear. | Pass |
| Reads on a phone | At 390 CSS px both walks and the crossing fit without zoom or sideways scrolling. Only the expanded sketch scrolls sideways. Its notes extend 168 CSS px beyond the block. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Clean ring | upper | identify the chosen pair | parallel bridges | centred over a–b | Keep |
| a | upper | start the ring trace | junction of a–b and a–c | left of top left dot | Keep |
| b | upper | locate the turn to d | junction of a–b and b–d | right of top right dot | Keep |
| c | upper | locate the return to a | junction of c–d and a–c | left of bottom left dot | Keep |
| d | upper | find the partner of b | junction of c–d and b–d | right of bottom right dot | Keep |
| Bowtie | lower | identify the crossing alternative | diagonal bridges | centred below divider and above a–b | Keep |
| a | lower | start the second trace | junction of a–b and a–d | left of top left dot | Keep |
| b | lower | locate the turn to c | junction of a–b and b–c | right of top right dot | Keep |
| c | lower | find the partner of b | junction of c–d and b–c | left of bottom left dot | Keep |
| d | lower | locate the diagonal return to a | junction of c–d and a–d | right of bottom right dot | Keep |

## Visible clearances

Count clear rows or columns between marks at luma below 240.
The colour and grayscale captures give the same gaps. Phone
captures have two device pixels per CSS pixel. The letters
clear their dots by the same amount in both panels.

| Gap | Full size, px | Phone, CSS px | Desktop, CSS px |
|---|---:|---:|---:|
| Clean ring to a–b | 103 | 25 | 64 |
| Divider to Bowtie | 34 | 8.5 | 21 |
| a to dot | 56 | 13 | 35 |
| b to dot | 57 | 13.5 | 35 |
| c to dot | 58 | 13.5 | 36 |
| d to dot | 55 | 13 | 34 |

## Automated checks

The focused `test_edgenet_prepare_pairings` passed. Both states
have empty radial cycles and no faces. Removing the two headings
leaves both topology snapshots unchanged.

The light file contains 95 scenes. All eleven embedded sources
match disk. The saved pair passed `verify_pair`. The two topology
snapshots, highlights, ten text marks and both walks match the
fixture. Each state has four vertices, four wires and no faces.
Only the scene name changed on promotion. The projected bounds
give 8.68 and 21.73 CSS px from the divider to “Bowtie” on phone
and desktop. The closest vertex label d clears its dot by 13.79
and 34.52 CSS px before rasterisation.

The WebP matches the sample byte for byte and the PNG pixel
for pixel. The strict site build passed. The original sketch and
surrounding prose are unchanged. With images hidden the reclosed
capture matches the closed capture byte for byte at each width.
