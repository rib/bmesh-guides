# RM.88 Subdivide Edge-Ring radius

## Reading task

How does the SMOOTH profile change the two interior radii in
[Subdivide Edge-Ring §6.3.4](../../operators/SUBDIVIDE_EDGERING.md#634-worked-shape-size-values-cuts-2)?
Follow each dashed line from the axis through the cross to the dot.

The illustration and documentation reviews found the figure ready.
The visual review covered the 1440 × 1680 light render, the
[WebP](../../assets/illustrations/subdivide-edgering-radius-light.webp),
the 780 px preview and the built page at 390 × 844 and 1440 × 2100
CSS px in colour, grayscale and with images hidden.

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | Both interior dots lie the same distance to the right of their crosses. Each dot stays level with its cross. The top and bottom dots sit at radius 1. | Pass |
| Preserves the text diagram | The linked image names both heights and the equal increases in its alt text. The italic caption gives h, the marks, radii and fixed endpoints. Text diagram opens only the original equations. The table, setup and comparisons with zero and negative factors stay visible. | Pass |
| Keeps only needed text | The two fractions identify the heights in the worked example. The caption explains the marks. | Pass |
| Identifies each label's target | Each height sits to the left of its own ring, level with the horizontal dashes. | Pass |
| Uses spatial information | The two crosses and both rim dots align vertically. The middle segment of the rung runs parallel to the centre axis farther out. | Pass |
| Shows the correct topology | The open rung runs `rim-A → final-1 → final-2 → rim-B`. Only these four dots are vertices. Three edges join them. The axis and measurements add no mesh elements. | Pass |
| Explains displaced geometry | At each level the dashes trace `ref-i → placed-i → result-i`. Follow the line from the axis ring through the LINEAR cross to the result dot. | Pass |
| Distinguishes different relationships | In grayscale the thin axis, dashed measurements and solid rung remain distinct. Hollow rings and crosses identify reference and placed positions. | Pass |
| Controls overlap | At phone and desktop widths the upper label clears its ring by 16.5 and 41 CSS px and the lower one by 22 and 55. Each cross clears its result dot by 61 and 151 CSS px. The dashes pass through the cross and end at the dot. | Pass |
| Keeps identities and style consistent | Each level matches its equation. Both rows use the same dark dots, hollow rings and crosses as the other measured sections. The caption explains their roles. No face tints apply. | Pass |
| Fits the document | At 358 and 893 CSS px including borders, the axis and all three segments fit inside the margins. Both labels and the two rim dots remain visible. | Pass |
| Reads on a phone | The longer 2h/3 label clears its ring. Both dashed paths are visible without zoom or sideways scrolling. The calculation block scrolls 51 CSS px internally to reveal the final heights. | Pass |

## Label inventory

| Text | Location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| 2h/3 | Upper left | Identifies the second level | Aligned with the upper dashed line | Left of the upper axis ring | Keep |
| h/3 | Lower left | Identifies the first level | Aligned with the lower dashed line | Left of the lower axis ring | Keep |

## Scene and page checks

The packed scene contains four vertices and three edges. All eleven
embedded sources match disk. With h = 2 the two interior dots lie
at heights 2/3 and 4/3. Both have radius 37/27 within 0.00001,
which rounds to 1.3704. The endpoints retain radius 1.

The PNG and WebP agree in RGB. The built page preserves all 26 code
blocks and five tables. With images hidden, reclosing Text diagram
restores the closed capture byte for byte at both widths.

SPDX-License-Identifier: CC0-1.0
