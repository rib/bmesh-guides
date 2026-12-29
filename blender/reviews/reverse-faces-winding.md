# RM.68 Reverse Faces winding

## Reading task

In [Reverse Faces §2](../../operators/REVERSE_FACES.md#2-what-reverse-means-winding-and-normal),
which edge does the loop at a use after reversal? Follow the
first arrow out of the lower left corner in each panel. Trace
each walk back to a and match its direction to the implied normal.

The [light WebP](../../assets/illustrations/reverse-faces-winding-light.webp)
and PNG measure 1440 × 2064. The preview is 780 px wide.
Compare the built page in colour and grayscale at 390 × 844
and 1440 × 2100 CSS px. Hide the image and toggle Text diagram
at both widths.

## Identity audit

In the view from +Z, a (0, 0), b (3, 0), c (3, 2) and d (0, 2)
lie in the XY plane. Face F retains all four loops and starts
at La in both views. Each inset dot belongs to the nearest
vertex. Each arrow follows that loop’s outgoing edge.

- Before, La → Lb → Lc → Ld → La visits a → b → c → d → a.
  The first two steps go right and up. The normal points out
  of the page (+Z).
- After, La → Ld → Lc → Lb → La visits a → d → c → b → a.
  The first two steps go up and right. The normal points into
  the page (−Z).

| Edge | Before | After | Sole radial entry before → after |
|---|---|---|---|
| ab | La from a to b | Lb from b to a | La → Lb |
| bc | Lb from b to c | Lc from c to b | Lb → Lc |
| cd | Lc from c to d | Ld from d to c | Lc → Ld |
| da | Ld from d to a | La from a to d | Ld → La |

Each radial walk returns immediately to its sole loop. The
disk anchors at a, b, c and d remain ab, ab, bc and cd.
The reversal adds and removes no elements.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | At a the first arrow follows ab to the right above and da upward below. The caption relates each walk to its normal. | Pass |
| Preserves the text diagram | The linked image names both windings in its alt text. With the image hidden, the italic caption and original sketches give both walks through the return and both normal signs. Text diagram hides only the first fence. | Pass |
| Keeps only needed text | The headings order the two views. The four letters in each allow a complete walk without looking back to the other view. | Pass |
| Identifies each label's target | Each letter sits level with one dark outer dot, beyond the perimeter. No letter lies between two corners or needs a leader. | Pass |
| Uses spatial information | The same outer rectangle frames both walks. At b the outgoing arrow changes from up to left while a stays the first corner. | Pass |
| Shows the correct topology | The table accounts for each directed edge use and its replacement. Both walks visit all four fixed corners once before returning to a. | Pass |
| Explains displaced geometry | Each inset start lies diagonally inward from the corresponding vertex. The caption identifies the dots. The inset sides parallel the mesh edges. | Pass |
| Distinguishes different relationships | The outer strokes join larger dots. In grayscale, filled arrowheads and smaller start dots distinguish the inset walk from the outline. There is no key. | Pass |
| Controls overlap | At grayscale threshold 128 the a and d label bounds clear their dots by 13 CSS px on phone and 32 on desktop. The left arrowhead clears the boundary by 11.5 and 28. The vertical tips clear the next dot by at least 18.5 and 45. No strokes cross. | Pass |
| Keeps identities and style consistent | **Identity.** Each label stays at its corner and each loop keeps its start. **Style.** Both panels use the same opaque blue fill, RGB (203, 226, 241) at interior samples, as face A in [RM.66](recalc-shared-edge.md). The inset dots and solid heads match that face. | Pass |
| Fits the document | The figure fits at 358 and 893 CSS px including the border. Both views and the caption appear together. The pale centres keep the four arrows separate. | Pass |
| Reads on a phone | At 390 CSS px the small c stays distinct from the upper right dot. The short vertical arrows and all four starts read without zoom or horizontal scrolling. Only the original code block scrolls sideways. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies the original winding | Covers the whole input | Centred above the quad | Keep |
| a | Upper | Start and return | Rightward first step | Left of lower left dot | Keep |
| b | Upper | Second corner | Upward step | Right of lower right dot | Keep |
| c | Upper | Third corner | Leftward step | Right of upper right dot | Keep |
| d | Upper | Last corner | Downward return | Left of upper left dot | Keep |
| After | Lower | Identifies the reversal | Covers the whole result | Centred below the divider | Keep |
| a | Lower | Same start and return | Upward first step | Left of lower left dot | Keep |
| d | Lower | New second corner | Rightward step | Left of upper left dot | Keep |
| c | Lower | Same third corner | Downward step | Right of upper right dot | Keep |
| b | Lower | New last corner | Leftward return | Right of lower right dot | Keep |

## Scene checks

The packed pair matches both fixture snapshots. The scene
check confirmed framing, labels, loop starts and directions,
head, anchors and all four radial entries. The eleven packed
sources match disk. The WebP and PNG have identical RGB pixels.

SPDX-License-Identifier: CC0-1.0
