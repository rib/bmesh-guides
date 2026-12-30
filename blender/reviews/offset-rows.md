# RM.89 and RM.90 Offset Edgeloops row splits

## Reading task

Which part of the face stays at each row in
[Offset Edgeloops §3.4](../../operators/OFFSET_EDGELOOPS.md#34-phase-4-re-split-the-touched-faces-into-rails)?
Trace the [first rail](../../assets/illustrations/offset-rows-first-light.webp)
beside f, then the [second rail](../../assets/illustrations/offset-rows-second-light.webp)
beside g.

The illustration and documentation reviews found both pairs ready.
The visual review covered the two 1440 × 2880 light renders, their
WebPs and 780 px previews, and the built page at 390 × 844 and
1440 × 2100 CSS px in colour, grayscale and with images hidden.

## Checklist

| Check | First split | RM.89 | Second split | RM.90 |
| --- | --- | --- | --- | --- |
| Supports the passage | The rail a0'–a1' leaves f at row a with g below it. | Pass | The heavy rail b0'–b1' leaves g at row b with h between the rails. | Pass |
| Preserves the text diagram | The linked image names f and row a. The italic caption explains the asterisk. Text diagram shows the first arrow and the complete key. | Pass | The alt text names g and row b. The caption identifies the repeated view. The disclosure keeps the second arrow, primes and key. | Pass |
| Keeps only needed text | The headings separate the stages. Eight names per panel identify the ends of the four cuts. Face names distinguish the two parts. | Pass | The headings distinguish the repeated state from the result. The same vertex names locate the second rail and the three letters track ownership. | Pass |
| Identifies each label's target | The original names align with the rings, primes with the adjacent dots. The f label moves inside the upper strip. | Pass | The b primes align with the ends of the heavy stroke. The g label lies below it and h above. | Pass |
| Uses spatial information | Opening the gaps at both rows reveals eight corners above and six on g below. | Pass | The middle state has the same scale and placement. Both narrow quads close between a row and its rail. | Pass |
| Shows the correct topology | Eight vertices and eight edges survive. The split adds a0'–a1' and g. | Pass | Eight vertices and nine edges survive. The split adds b0'–b1' and h. Both pairs keep all earlier faces. | Pass |
| Explains displaced geometry | Bent dashes connect each primed dot to its original ring. The caption explains the separation. | Pass | Each primed point still links to the same ring. The caption limits both gaps to the drawing. | Pass |
| Distinguishes different relationships | The short solid edges and bent dashes remain distinct in grayscale. No dot marks a bend. | Pass | The second rail remains heavier than the bottom edge in grayscale. No bend looks like a vertex. | Pass |
| Controls overlap | At phone and desktop widths a1' clears the nearest dash by 14.43 and 36.13 CSS px. Each bend clears its edge by 20.02 and 50.12 CSS px. | Pass | The same clearances apply around a1' and all four bends. The dots clear the rings by 3.28 and 8.21 CSS px throughout. | Pass |
| Keeps identities and style consistent | Face f survives at a. Its blue tint and opacity stay fixed. The new g is lavender. | Pass | The same f and g keep their blue and lavender tints and opacity. Green h fills the middle. The caption identifies the heavy rail. | Pass |
| Fits the document | At 358 and 893 CSS px including borders the primes and both ends of each row stay inside the margins. | Pass | The same framing holds the repeated view and the three quads. Both rings at b remain visible. | Pass |
| Reads on a phone | The prime on a1' and the ring interiors remain clear. The image and its text diagram fit without horizontal scrolling. | Pass | Both b edges and all four short vertical edges are traceable without zoom. The second diagram fits too. | Pass |

## Face walks

| View | Face | Boundary through return |
| --- | --- | --- |
| RM.89 Before | f | a0' → a0 → a1 → a1' → b1' → b1 → b0 → b0' → a0' |
| Both after the first split and after the second | f | a0' → a0 → a1 → a1' → a0' |
| RM.89 After and RM.90 Before | g | a0' → a1' → b1' → b1 → b0 → b0' → a0' |
| RM.90 After | g | b1' → b1 → b0 → b0' → b1' |
| RM.90 After | h | b0' → a0' → a1' → b1' → b0' |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | RM.89 upper | Cuts before either split | Panel heading | Above row a | Keep |
| a0 | RM.89 upper | Original on a | Ring around dot | Left of ring | Keep |
| a1 | RM.89 upper | Original on a | Ring around dot | Right of ring | Keep |
| a0' | RM.89 upper | Cut on a | Dot below a0 | Left of dot | Keep |
| a1' | RM.89 upper | Cut on a | Dot below a1 | Right of dot | Keep |
| b0' | RM.89 upper | Cut on b | Dot above b0 | Left of dot | Keep |
| b1' | RM.89 upper | Cut on b | Dot above b1 | Right of dot | Keep |
| b0 | RM.89 upper | Original on b | Ring around dot | Left of ring | Keep |
| b1 | RM.89 upper | Original on b | Ring around dot | Right of ring | Keep |
| f | RM.89 upper | Input face | Eight corners | Centre of face | Keep |
| After | RM.89 lower | First split result | Panel heading | Above row a | Keep |
| a0 | RM.89 lower | Original on a | Ring around dot | Left of ring | Keep |
| a1 | RM.89 lower | Original on a | Ring around dot | Right of ring | Keep |
| a0' | RM.89 lower | Rail end on a | Dot below a0 | Left of dot | Keep |
| a1' | RM.89 lower | Rail end on a | Dot below a1 | Right of dot | Keep |
| b0' | RM.89 lower | Cut on b | Dot above b0 | Left of dot | Keep |
| b1' | RM.89 lower | Cut on b | Dot above b1 | Right of dot | Keep |
| b0 | RM.89 lower | Original on b | Ring around dot | Left of ring | Keep |
| b1 | RM.89 lower | Original on b | Ring around dot | Right of ring | Keep |
| f | RM.89 lower | Input face | Blue quad | Inside upper strip | Keep |
| g | RM.89 lower | Face at b | Six corners | Below first rail | Keep |
| Before | RM.90 upper | Second split input | Panel heading | Above row a | Keep |
| a0 | RM.90 upper | Original on a | Ring around dot | Left of ring | Keep |
| a1 | RM.90 upper | Original on a | Ring around dot | Right of ring | Keep |
| a0' | RM.90 upper | Rail end on a | Dot below a0 | Left of dot | Keep |
| a1' | RM.90 upper | Rail end on a | Dot below a1 | Right of dot | Keep |
| b0' | RM.90 upper | Cut on b | Dot above b0 | Left of dot | Keep |
| b1' | RM.90 upper | Cut on b | Dot above b1 | Right of dot | Keep |
| b0 | RM.90 upper | Original on b | Ring around dot | Left of ring | Keep |
| b1 | RM.90 upper | Original on b | Ring around dot | Right of ring | Keep |
| f | RM.90 upper | Input face | Blue quad | Inside upper strip | Keep |
| g | RM.90 upper | Face at b | Six corners | Below first rail | Keep |
| After | RM.90 lower | Second split result | Panel heading | Above row a | Keep |
| a0 | RM.90 lower | Original on a | Ring around dot | Left of ring | Keep |
| a1 | RM.90 lower | Original on a | Ring around dot | Right of ring | Keep |
| a0' | RM.90 lower | Rail end on a | Dot below a0 | Left of dot | Keep |
| a1' | RM.90 lower | Rail end on a | Dot below a1 | Right of dot | Keep |
| b0' | RM.90 lower | Rail end on b | Dot above b0 | Left of dot | Keep |
| b1' | RM.90 lower | Rail end on b | Dot above b1 | Right of dot | Keep |
| b0 | RM.90 lower | Original on b | Ring around dot | Left of ring | Keep |
| b1 | RM.90 lower | Original on b | Ring around dot | Right of ring | Keep |
| f | RM.90 lower | Input face | Blue quad | Inside upper strip | Keep |
| g | RM.90 lower | Face at b | Lavender quad | Below heavy rail | Keep |
| h | RM.90 lower | New face | Green quad | Between rails | Keep |

## Scene and page checks

Both packed scenes match their fixtures. The repeated mesh,
labels, links and panel settings agree. Excluding the headings
and aligning the panels, the maximum RGB difference is 2/255
per channel. Both WebPs match the corresponding PNGs in RGB.
The second also matches the renderer sample.

With images hidden, each disclosure shows its own split.
The three original views and both arrows retain their spacing.
Both blocks include the asterisk key. The paragraph on tags,
selection and order stays visible. Reclosing each block restores
the closed capture byte for byte at both widths.

SPDX-License-Identifier: CC0-1.0
