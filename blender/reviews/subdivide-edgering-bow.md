# RM.87 Subdivide Edge-Ring bow

## Reading task

Where does the perpendicular bow end at each third of the
barrel rung in [Subdivide Edge-Ring §6.2.3](../../operators/SUBDIVIDE_EDGERING.md#623-surface-placement)?
Compare the solid line from each dot to the ring with the longer
dashed line to the cross.

The illustration and documentation reviews found the figure ready.
The visual review covered the 1440 × 2016 light render, the
[WebP](../../assets/illustrations/subdivide-edgering-bow-light.webp),
the 780 px preview and the built page at 390 × 844 and 1440 × 2100
CSS px in colour, grayscale and with images hidden.

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | From each SURFACE dot the heavy line reaches the nearest point on the chord. The longer dashes reach the LINEAR point at the same t. | Pass |
| Preserves the text diagram | The self-link names both distances in its alt text. The italic caption explains the marks, settings and order of the feet. Text diagram opens both original SURFACE coordinates together. The worked example retains the handles, LINEAR points, distance pairs and warning about stale normals. | Pass |
| Keeps only needed text | The two fractions identify which sample has its foot above the cross and which below. The caption explains the measurements. | Pass |
| Identifies each label's target | Each fraction sits to the right of the only dot in its detail. Both measurement marks lie on the other side of the dot. | Pass |
| Uses spatial information | Two details at one scale show the change of order along the inclined chord. At 2/3 the ring lies above the cross. At 1/3 it lies below. | Pass |
| Shows the correct topology | The only vertices are `surface-1` and `surface-2`. For i = 1 and 2, `sample-i → foot-i` and `sample-i → linear-i` are open measurements. No mesh edges or cycles appear. | Pass |
| Explains displaced geometry | Each thin stroke follows the original chord. The solid line from the inserted vertex to its ring meets that chord at right angles. The dashes trace the displacement from LINEAR. | Pass |
| Distinguishes different relationships | The solid dot, hollow ring and cross remain distinct in grayscale. The heavy and dashed lines can each be traced back to the same dot. | Pass |
| Controls overlap | The two measurements meet only at the dot. Each label clears its dot by 19 CSS px on the phone and 47 on desktop. The vertical gap between ring and cross is 38.5 and 95 CSS px at 1/3 and 61 and 152 at 2/3. | Pass |
| Keeps identities and style consistent | Each fraction names the same sample as the coordinate block. Both details use dark dots, rings and crosses, heavy teal bows and muted dashes. No face tints apply. | Pass |
| Fits the document | Both details fit in the column at 358 and 893 CSS px including borders. The labels and both ends of each thin chord guide clear the margins. | Pass |
| Reads on a phone | At 390 CSS px both fractions and the closer pair of marks at 1/3 remain legible without zoom. Both coordinate lines fit without horizontal scrolling. | Pass |

## Label inventory

| Text | Location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| t = 2/3 | Upper detail | Identifies the second inserted vertex | Dot with the foot above the cross | Right of the dot | Keep |
| t = 1/3 | Lower detail | Identifies the first inserted vertex | Dot with the foot below the cross | Right of the dot | Keep |

## Scene and page checks

The packed scene contains two isolated vertices and two labels.
All eleven embedded sources match disk. Undoing the translations
recovers the SURFACE and LINEAR coordinates and the perpendicular
feet within 0.00001. At 1/3 and 2/3 the bows round to 0.037 and
0.047 and the full displacements to 0.041 and 0.053.

The PNG and WebP agree in RGB. The build preserves all 26 code
blocks. Reclosing Text diagram with images hidden restores the
closed capture byte for byte at both widths.

SPDX-License-Identifier: CC0-1.0
