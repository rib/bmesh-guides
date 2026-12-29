# RM.86 Bevel successor row

## Reading task

Where does chain 1 read the first two rim samples in the five-segment
example in [Bevel §8.9.5.4(c)](../../operators/bevel/08-09-05-03-outer-miter-cap.md#saturating-g-rim)?
Follow the dashes up from the two rings to see which coordinate changes.

The illustration and documentation reviews found the figure ready.
The visual review covered the 1440 × 1440 light render, the
[WebP](../../assets/illustrations/bevel-successor-row-light.webp),
the 780 px preview and the built page at 390 × 844 and 1440 × 2100
CSS px in colour, grayscale and with images hidden.

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | Each ring on row 0 lies directly below a cross on row 2. Both readings keep positions 1.6 and 3.2. | Pass |
| Preserves the text diagram | The linked image names the two rows and positions in its alt text. The italic caption gives the setup and explains each mark. Text diagram reveals only the original row formula. The worked comparison, first-half restriction and provenance stay visible. | Pass |
| Keeps only needed text | The four labels identify two source rows and two fractional positions. The caption gives the settings. | Pass |
| Identifies each label's target | Each row label aligns with the left end of its horizontal line. Each number sits below its own ring on the dashed line. | Pass |
| Uses spatial information | The vertical alignment in a grid of square cells shows the two-row difference at both positions. | Pass |
| Shows the correct topology | The open comparisons run `profile-1 → reference-1` and `profile-2 → reference-2`. The seven solid guides mark integer coordinates. There are no mesh elements or cycles. | Pass |
| Explains displaced geometry | Follow each cross down its own dashed guide to the corresponding profile read. The caption identifies the grid as source positions for this example. | Pass |
| Distinguishes different relationships | Rings, crosses and dashes remain distinct in grayscale. The dashes cross row 1 without a sample mark. | Pass |
| Controls overlap | At phone and desktop widths the right ring clears column 3 by 9 and 22 CSS px and the right cross by 12 and 30. The closest label, 3.2, clears its ring by 10.5 and 27 CSS px. | Pass |
| Keeps identities and style consistent | Both columns give chain 1’s reads. Dark rings mark the profile and dark crosses mark the reference, as the caption explains. Thin gray lines mark the grid. No face tints apply. | Pass |
| Fits the document | The figure spans 358 and 893 CSS px including borders. The row labels fit beside the grid. The two fractional labels and rings clear its lower margin. | Pass |
| Reads on a phone | At 390 CSS px the 3.2 ring and its dashed line remain clear of column 3 without zoom. The figure and formula fit. The existing worked comparison scrolls inside its code block. | Pass |

## Label inventory

| Text | Location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| row 2 | Upper left | Identifies the reference row | Aligned with both crosses | Left of top line | Keep |
| row 0 | Lower left | Identifies the profile row | Aligned with both rings | Left of bottom line | Keep |
| 1.6 | Below grid | First fractional position | Left dashed guide | Centred below left ring | Keep |
| 3.2 | Below grid | Second fractional position | Right dashed guide | Centred below right ring | Keep |

## Scene and page checks

The packed scene has empty topology, three horizontal guides, four
vertical guides and two dashed pairs. At k = 1 and 2 the marks lie
at 8k/5. Chain 0’s table first reaches 1 at index 6, so the reference
reads row 8 − 6 = 2. All eleven embedded sources match disk.

The PNG and WebP agree in RGB. The built page preserves all 16 code
blocks and 12 block quotations. With images hidden, reclosing Text
diagram restores the closed capture byte for byte at both widths.

SPDX-License-Identifier: CC0-1.0
