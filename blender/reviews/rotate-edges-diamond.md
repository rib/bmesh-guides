# RM.69 Rotate Edges diamond

## Reading task

Which triangles share the new edge in
[Rotate Edges §2](../../operators/ROTATE_EDGES.md#2-the-structural-picture)?
Find e between the top and bottom triangles. Trace the heavy
line in the lower view to see which corners it joins.

The [light WebP](../../assets/illustrations/rotate-edges-diamond-light.webp)
and PNG measure 1440 × 2880. The preview is 780 px wide.
Compare the built page in colour and grayscale at 390 × 844
and 1440 × 2100 CSS px. Hide the image and toggle Text diagram
at both widths.

## Identity audit

Viewed from +Z, the perimeter runs a → b → c → d → a clockwise.
The disks at a, b, c and d start on ab, ab, bc and cd in both
panels. The four vertices and those four edges survive. The
rotation replaces e, both faces and all six loops.

| Face | Walk from the head | Loops through return |
|---|---|---|
| Top f_a | a → b → d → a | Aa → Ab → Ad → Aa |
| Bottom f_b | b → c → d → b | Bb → Bc → Bd → Bb |
| Left | c → d → a → c | Lc → Ld → La → Lc |
| Right | b → c → a → b | Rb → Rc → Ra → Rb |

On e the radial walk runs Bd → Ab → Bd. With `use_ccw` false,
f_b comes first in the join. The union starts at b and walks
b → c → d → a → b. Split from c to a. The left half starts
at c and the right half retains the head at b. These are the
two output cycles of the sketch with their starting points
set by the split. The new edge runs from c to a and its radial
walk goes Rc → La → Rc. On ab, bc, cd and da the single entries
change from Aa, Bb, Bc, Ad to Ra, Rb, Lc, Ld.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy stroke separates top from bottom above and left from right below. Its ends change from b and d to a and c. | Pass |
| Preserves the text diagram | The self-link names both diagonals in its alt text. The italic caption and original fence give the replacement and both pairs of triangles with the image hidden. The two sweep cases stay outside Text diagram. | Pass |
| Keeps only needed text | The headings order the views, the four letters locate the fixed corners in each, and e identifies the input edge. | Pass |
| Identifies each label's target | The e sits just above the middle of the sole horizontal edge, far from the outer dots. Each corner letter lies beside its dot outside the diamond. | Pass |
| Uses spatial information | The unchanged outline aligns the apexes of one triangle pair with the ends of the other diagonal. | Pass |
| Shows the correct topology | Each view has two triangles and five edges. Only the endpoints carry dots. The table gives the four cycles from their heads. | Pass |
| Explains displaced geometry | Both views keep the same scale and corner positions. There is no displaced geometry. | N/A |
| Distinguishes different relationships | In grayscale the dark diagonal stays heavier than the pale rim. The thin separator touches neither diamond. There is no key. | Pass |
| Controls overlap | At grayscale threshold 128 the bottom of e clears b–d by 7 CSS px on phone and 17 on desktop. The d label clears its dot by 12 and 30. No strokes cross. | Pass |
| Keeps identities and style consistent | **Identity.** Each vertex keeps its offset. The replacement edge has no e label. **Style.** The opaque blue, violet and green fills match [RM.10](beautify-area.md) at modal RGB (203, 226, 241), (225, 217, 239) and (205, 230, 219). Blue repeats on a new triangle. The caption identifies the new pair. | Pass |
| Fits the document | The views fit together at 358 and 893 CSS px including borders. A short vertical scroll brings the whole caption into the phone viewport. | Pass |
| Reads on a phone | At 390 CSS px the e stays clear of its edge and c stays clear of the divider. Both diagonals read without zoom or sideways scrolling. The original sketch scrolls inside its code block. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Input | Both original triangles | Centred above diamond | Keep |
| a | Upper | Top apex | Uppermost dot | Right of top | Keep |
| b | Upper | End of e | Rightmost dot | Outside right | Keep |
| c | Upper | Bottom apex | Lowest dot | Right of bottom | Keep |
| d | Upper | End of e | Leftmost dot | Outside left | Keep |
| e | Upper | Edge to replace | Only horizontal edge | Above midpoint | Keep |
| After | Lower | Result | Both new triangles | Centred below divider | Keep |
| a | Lower | End of new diagonal | Uppermost dot | Right of top | Keep |
| b | Lower | Right apex | Rightmost dot | Outside right | Keep |
| c | Lower | End of new diagonal | Lowest dot | Right of bottom | Keep |
| d | Lower | Left apex | Leftmost dot | Outside left | Keep |

## Scene checks

The packed light scene matches the fixture. The pair check
verified geometry and framing. Both face pairs, disk anchors,
radial entries, eleven text objects and eleven embedded sources
match the files on disk. The PNG and WebP have identical RGB pixels.

SPDX-License-Identifier: CC0-1.0
