# RM.27 Bevel cut face

## Reading task

How does the two-segment cut face in
[Bevel §8.3.2](../../operators/bevel/08-03-01-cutoff-fill.md#832-the-faces-one-cut-face-per-sector-plus-one-bottom-face)
get five sides? Follow the chain across P1, then follow the five
arrows in the lower panel. This schematic isolates one sector.
The outside view mirrors the diagram horizontally.

Inspected the [light WebP](../../assets/illustrations/bevel-cut-face-light.webp)
at 1440 × 1728 and the phone preview at 780 × 936. On the built page
the image inside its border measures 324 × 389 CSS px at 390 × 844
(2×) and 835 × 1002 CSS px at 1440 × 2100 (1×). Inspected both
widths in color and grayscale.

## Winding

Both views retain P0, P1 and P2 and edges e01 and e12 in place.
P0 is B_k and P2 is B_(k+1). The lower view adds two corner vertices,
three edges and one face with five loops. Nothing disappears.

| Loop on cut | Start → next | Edge |
|---|---|---|
| L0 | C_k → P0 | right |
| L1 | P0 → P1 | e01 |
| L2 | P1 → P2 | e12 |
| L3 | P2 → C_(k+1) | left |
| L4 | C_(k+1) → C_k | bottom |

The counterclockwise walk returns to C_k. The strip omitted from
this view uses P2 → P1 and P1 → P0 on its two quads (§8.3.0).

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The distinct P1 dot splits the horizontal run into two sides. The bottom has one return arrow. | Pass |
| Preserves the text diagram | The image links to itself. Alt text gives the walk and the italic caption gives the aliases. Text diagram opens to the original indented fence with all five corners. | Pass |
| Keeps only needed text | Two headings distinguish the stages. The names locate every vertex in each stage. | Pass |
| Identifies each label's target | Each name lines up with a dark dot outside the profile or below the bottom edge. The parentheses on the left stay inside the image. | Pass |
| Uses spatial information | Matching columns keep both chain edges aligned while the face closes beneath them. | Pass |
| Shows the correct topology | Five dots start the five uses listed above. The two leftward top arrows share a corner at P1. The rightward bottom arrow closes at C_k. | Pass |
| Explains displaced geometry | The caption explains the inset starts. At P1 the smaller inset dot lies directly below the mesh vertex. | Pass |
| Distinguishes different relationships | In grayscale the heavy directed strokes stay distinct from the thin outline. The unfilled chain above has no loop marks. | Pass |
| Controls overlap | The P1 arrow tip stops 13.5 CSS px from the inset dot on the phone and 35 on desktop. The inset dot clears the mesh vertex by 4.5 and 13 respectively. No marks cross. | Pass |
| Keeps identities and style consistent | **Identity.** Both views retain the same endpoint labels and middle sample. **Style.** The opaque blue face (dominant #CBE2F1), inset dots and filled arrowheads match RM.23. | Pass |
| Fits the document | The space below the upper chain matches where the lower face appears. The shared-corner paragraph follows the disclosure inside the cut-face item. The bottom face gets the next item. | Pass |
| Reads on a phone | Both stages, caption and disclosure fit together. The plus sign and parentheses in C_(k+1) remain legible without zoom or sideways scrolling. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identify input | Above the chain | Top centre | Keep for stage |
| P0 | Upper | Locate B_k | Right endpoint | Above dot | Keep for first sample |
| P1 | Upper | Split chain | Middle dot | Above dot | Keep for interior sample |
| P2 | Upper | Locate B_(k+1) | Left endpoint | Above dot | Keep for final sample |
| After | Lower | Identify result | Above face | Below divider | Keep for stage |
| P0 | Lower | Locate first top use | Top right | Above dot | Keep for turn |
| P1 | Lower | Locate second top use | Top middle | Above dot | Keep for two edges |
| P2 | Lower | Find downward use | Top left | Above dot | Keep for turn |
| C_k | Lower | Locate head | Bottom right | Below dot | Keep for start and return |
| C_(k+1) | Lower | Locate bottom use | Bottom left | Below dot | Keep for second corner |

In grayscale, count ink below 185/255 for mesh and label bounds.
The lower left corner name clears its vertex by 8 CSS px on the
phone and 20 on desktop (rows 982–1001). The After heading clears the divider
(ink below 235/255) by 7 and 18 respectively. The phone’s P1
vertex ends at row 660 and the inset dot starts at 670.
For the gap along the faint inset, count the darker ink below 155/255.
On row 675 the dot ends at column 426 and the arrow begins at 454.
On desktop row 781 those columns are 722 and 758.

## Automated checks

All 22 topology tests passed. Blender 5.3.0 verified the isolated
44-object scene and all 29 packed scenes. All 11 embedded sources
match disk. The saved states preserve the two edges and three
samples. The five starts and outgoing edges and all ten labels
match the lists above. The strict build passed. At each width the
browser checked the image link, caption, disclosure opening, two
list items and the paragraph between the diagram and the next item.

## Review decisions · 2026-12-29

- **Illustration reviewer — Pass.** All twelve checks pass. Keep
  all ten labels. The lower left name clears its vertex by 8 CSS px
  on the phone and 20 on desktop.
- **Document reviewer — Ready.** The five directed uses and the
  opposing strip directions agree. The original diagram, caption
  and two list items match the walk at both widths.

SPDX-License-Identifier: CC0-1.0
