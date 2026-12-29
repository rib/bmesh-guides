# RM.84 Bevel pipe clamp

## Reading task

Which end of the chord receives the square-in sample at y = −0.0667?
In the planar example in [Bevel §8.5.5.5(f.6)](../../operators/bevel/08-05-05-05f6-pipe.md#pipe-replant-planar),
read the signed x values from left to right. The cross lies outside
the chord at −0.333. The dot sits inside the ring at −0.200.
The other ring at +0.200 is empty.

Reviewed the 1440 × 1440 light render and
[lossless WebP](../../assets/illustrations/bevel-pipe-clamp-light.webp),
the 780 px preview and the built page at 390 × 844 and 1440 × 2100
CSS px in colour, grayscale and with images hidden.

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The dashed extension ends at the dot on the nearer bound. The solid chord continues to the right. The caption fixes y, so the reader can identify the one coordinate that changes. | Pass |
| Preserves the text diagram | The self-linked image names the sample and result. The italic caption identifies the station, cross, vertex and bounds. Only the original rule opens under Text diagram. The frame definitions, nearest-point explanation, worked coordinates in (y, x) order and restriction to eligible slots stay visible. | Pass |
| Keeps only needed text | Each number gives one transverse coordinate. The caption carries the common station. | Pass |
| Identifies each label's target | Each signed number centres above or below one mark. The nearer bound has its own line below the ring, separating the two negative labels. | Pass |
| Uses spatial information | The distance from the sample to the nearer bound is 0.133 at the printed precision. Its dashed extension spans about a third of the 0.400 chord. | Pass |
| Shows the correct topology | The only mesh vertex shown is the filled dot. The cross and both rings serve as references. Neither stroke denotes a mesh edge. There are no faces, loops or traversals. | Pass |
| Explains displaced geometry | All marks retain their measured positions. | N/A |
| Distinguishes different relationships | The cross, concentric dot and ring, and empty ring keep their shapes in grayscale. The heavy span and dashed extension meet at the result. The caption explains the marks. | Pass |
| Controls overlap | The dot and ring share a centre, with clear space above and below the dot. The closest label is −0.200 below that ring. The chord ends at the centre of the empty ring. No lines cross. | Pass |
| Keeps identities and style consistent | Identity. The lower bound receives the result without assigning that bound to a ring-walk endpoint. Style. The WebP matches the measured-section sample byte for byte. The dark vertex, ink rings and cross, muted dashes and teal span keep their roles. There are no face tints. | Pass |
| Fits the document | The figure spans 358 and 893 CSS px including borders. The square leaves space above and below the single station so the horizontal scale uses the available width. All signs, dashes and the caption fit at both widths. | Pass |
| Reads on a phone | At 390 CSS px the dot remains distinct from its ring and the minus signs are legible without zoom or horizontal scrolling. | Pass |

## Clearances

Measured in CSS px on the grayscale page captures. Label gaps
use the vertical bounds of the ink. The dot gaps use the column
through the centre of the ring.

| Gap | 390 | 1440 |
| --- | ---: | ---: |
| −0.333 to cross | 16 | 39 |
| −0.200 to ring | 10.5 | 27 |
| +0.200 to ring | 12.5 | 31 |
| Dot to ring above and below | 4 | 10 |

## Label inventory

| Text | Location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| -0.333 | Left | Base x outside the bounds | Only cross | Above the sample | Keep |
| -0.200 | Centre left | Lower bound and clamped x | Only ring with a dot | Below the result | Keep |
| +0.200 | Right | Upper bound of the chord | Only empty ring | Above the far end | Keep |

## Scene and page checks

The packed scene contains one isolated vertex with no disk entry,
edges, faces or loops. All three labels and the measured strokes
agree with the fixture. The eleven source snapshots match disk.
The five section tests pass, including both orders of the bounds.
The PNG and WebP agree in RGB.

The strict build keeps the 16 code blocks, four tables and
previous links. Both ends of the rule are readable with 255 CSS px
of internal scroll on the phone. The full rule fits on desktop.
The closed and reclosed captures match byte for byte at both widths.

SPDX-License-Identifier: CC0-1.0
