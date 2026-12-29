# RM.85 Bevel closing chord

## Reading task

Where does the first closing measurement in
[Bevel §8.6.4](../../operators/bevel/08-06-04-spacing-and-parity.md#closing-chord-term)
stop? At four segments the heavy line reaches the diagonal sample.
At three it ends at the perpendicular foot halfway to the mirror.

Reviewed the 1440 × 2700 light render, the
[lossless WebP](../../assets/illustrations/bevel-closing-chord-light.webp),
the 780 px preview and the built page at 390 × 844 and 1440 × 2100
CSS px in colour, grayscale and with images hidden. The illustration
and documentation reviews both found the figure ready.

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | Follow the heavy chord to the cross at (m, m) above. Below, the line changes weight at the ring and continues to the mirror. | Pass |
| Preserves the text diagram | The linked image names both measured spans. The italic caption identifies the initial guess by linear spacing in u with L = 1. Text diagram opens both original formulas together. The explanation gives the mirror, perpendicular distance and full chord. | Pass |
| Keeps only needed text | Six labels identify the start, diagonal and second sample in each view. The caption gives the counts and explains the ring. | Pass |
| Identifies each label's target | Each L sits over its own cross. The pair (m, m) lies above the diagonal sample. The mirror label sits beside the lower right cross. Each diagonal has a label at its lower end. | Pass |
| Uses spatial information | At the same scale the upper endpoint sits on the curve. Below, the gap along the diagonal separates the ring from the curve. | Pass |
| Shows the correct topology | The open measurements follow `even-L → even-diagonal` and `odd-L → odd-foot → odd-mirror`. There are no mesh elements or cycles. The two fine guides cross without a sample in the lower view. | Pass |
| Explains displaced geometry | The heavy line from the lower L projects directly onto the diagonal at the ring. The chord continues straight through the foot to the reflected sample. | Pass |
| Distinguishes different relationships | Crosses mark samples and the ring marks the foot. Stroke weight separates the measured half from the fine continuation in grayscale. | Pass |
| Controls overlap | The lower chord and diagonal meet inside the ring. The closest label, mirror, clears the drawing by 8 CSS px on the phone and 21 on desktop. | Pass |
| Keeps identities and style consistent | Identity. L marks index 1 at each count. The upper crossing carries a sample and the lower one stays unmarked. Style. Both views use ink crosses, thin muted guides and a heavy teal span. The ring follows the measured section convention. No face tints apply. | Pass |
| Fits the document | Both views fit inside the list column at 326 and 837 CSS px including borders. The label and curve margins remain visible. The anchor, caption, disclosure, explanation and warning share the original list item. | Pass |
| Reads on a phone | The fine continuation from the ring to the mirror is traceable without zoom or horizontal scrolling. Both formulas fit. Only the trailing comments need 77 CSS px of internal scrolling. | Pass |

## Label inventory

| Text | Location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| L | Upper left | Starts the full chord | First cross | Above the start | Keep |
| (m, m) | Upper right | Identifies the supplied sample | Cross where the curve meets the diagonal | Above the end of the heavy line | Keep |
| u = v | Upper view | Locates the diagonal through the sample | Rising straight line | Right of its lower end | Keep |
| L | Lower left | Starts the half-chord | Cross at the heavy end | Above the start | Keep |
| mirror | Lower right | Identifies the reflected sample | Cross beyond the ring | Left and below the end of the fine line | Keep |
| u = v | Lower view | Locates the diagonal through the foot | Rising straight line | Right of its lower end | Keep |

## Scene and page checks

The packed scene has empty topology. Its six labels and measured
strokes match the fixture. All eleven embedded source files match
disk. Removing the upper view’s vertical offset of 0.75 gives two
copies of the same curve at r = 8. To within 0.00001 the upper span
measures 0.46591 to (m, m) and the lower one measures 0.27309 to
the perpendicular midpoint. The ring centre lies 0.15919 from the
curve along the diagonal.

The PNG and WebP agree in RGB. The strict build preserves all
22 list items and 15 code blocks. Reclosing Text diagram restores
the original hidden-image capture byte for byte at both widths.

SPDX-License-Identifier: CC0-1.0
