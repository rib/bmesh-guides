# RM.91 Offset Edgeloops rail

## Reading task

Which vertices does the face split insert on the three-segment
rail in [Offset Edgeloops §3.4](../../operators/OFFSET_EDGELOOPS.md#34-phase-4-re-split-the-touched-faces-into-rails)?
Locate both end cuts in the upper panel, then follow the heavy
rail between them in the lower panel.

The illustration and documentation reviews found the figure ready.
The visual review covered the 1440 × 2880 render, the
[WebP](../../assets/illustrations/offset-rail-light.webp), the
780 × 1560 preview and the built page at 390 × 844 and 1440 × 2100
CSS px in colour, grayscale and with images hidden.

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | Both ends r0' and r3' appear before the split. The heavy rail passes through two new dots r1' and r2' after it. | Pass |
| Preserves the text diagram | The linked image names both inserted points and the retained face in its alt text. The italic caption explains the marks. Text diagram opens the original two views, arrow and face roles. The endpoint rounding and k = 1 comparison remain visible. | Pass |
| Keeps only needed text | Headings distinguish the stages. The four names along the row locate the originals of the primed dots. Face labels and a and b identify which part survives. | Pass |
| Identifies each label's target | Each row name sits above its own dot or ring. The end primes sit outside the sides. The inner primes sit below the new dots. | Pass |
| Uses spatial information | The gap below the row exposes the eight corners of the retained face. The six-corner face borders a–b. | Pass |
| Shows the correct topology | All eight vertices and eight edges survive. The split adds two vertices, three edges and one face. Both faces use the rail in opposite directions. | Pass |
| Explains displaced geometry | Each dashed link returns to the ring at the original position. The caption attributes the gaps to the drawing. | Pass |
| Distinguishes different relationships | In grayscale the outer dashes bend around solid edges. At r1 and r2 only straight dashes lead to the rail. No dot marks a bend. | Pass |
| Controls overlap | At phone and desktop widths the closest label r1' clears its dot by 6.55 and 16.4 CSS px. Dots clear the inside of their rings by 3.28 and 8.21 CSS px. Bends clear the solid edges by 20.58 and 51.51 CSS px. | Pass |
| Keeps identities and style consistent | The input face f stays along the row. Its pale blue tint and opacity remain constant. The new face is lavender. The caption identifies the heavy rail. | Pass |
| Fits the document | Both views fit in the column at 358 and 893 CSS px including borders. The outer primes, dashes and base dots clear the margins. | Pass |
| Reads on a phone | The inner primes and three rail segments remain readable without zoom or sideways scrolling. The original sketch scrolls 80 CSS px within its block to reveal the far end. | Pass |

## Face walks

| Panel | Face | Boundary through return |
| --- | --- | --- |
| Before | f | r0' → r0 → r1 → r2 → r3 → r3' → b → a → r0' |
| After | f | r0' → r0 → r1 → r2 → r3 → r3' → r2' → r1' → r0' |
| After | new face | a → r0' → r1' → r2' → r3' → b → a |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Existing cuts | Panel heading | Above the row | Keep |
| r0 | Upper | Row start | Left ring | Above ring | Keep |
| r1 | Upper | First inner position | Second row dot | Above dot | Keep |
| r2 | Upper | Second inner position | Third row dot | Above dot | Keep |
| r3 | Upper | Row end | Right ring | Above ring | Keep |
| r0' | Upper | Existing left cut | Dot below r0 | Left of dot | Keep |
| r3' | Upper | Existing right cut | Dot below r3 | Right of dot | Keep |
| f | Upper | Input face | Eight corners | Centre of face | Keep |
| a | Upper | Base start | Lower left corner | Left of dot | Keep |
| b | Upper | Base end | Lower right corner | Right of dot | Keep |
| After | Lower | Split result | Panel heading | Above the row | Keep |
| r0 | Lower | Row start | Left end of row | Above ring | Keep |
| r1 | Lower | Source of r1' | Second ring | Above ring | Keep |
| r2 | Lower | Source of r2' | Third ring | Above ring | Keep |
| r3 | Lower | Row end | Right end of row | Above ring | Keep |
| f | Lower | Retained input face | Blue strip | Between inner dashes | Keep |
| r0' | Lower | Rail start | Left end of heavy line | Left of dot | Keep |
| r1' | Lower | First inserted vertex | Second rail dot | Below dot | Keep |
| r2' | Lower | Second inserted vertex | Third rail dot | Below dot | Keep |
| r3' | Lower | Rail end | Right end of heavy line | Right of dot | Keep |
| new face | Lower | Added region | Lavender six-corner face | Between rail and base | Keep |
| a | Lower | Base start | Lower left corner | Left of dot | Keep |
| b | Lower | Base end | Lower right corner | Right of dot | Keep |

## Scene and page checks

The packed light scene matches the fixture. The result has ten
vertices and eleven edges. Neither inner point shares an edge with
its original. The eleven embedded source files match disk.

The PNG and WebP agree in RGB. The original sketch and surrounding
text remain unchanged. With images hidden, reclosing Text diagram
restores the closed capture byte for byte at both widths.

SPDX-License-Identifier: CC0-1.0
