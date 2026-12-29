# RM.18 Bevel profile chain

## Reading task and sizes

[Bevel §8.2.2](../../operators/bevel/08-02-00-boundvert-placement.md#822-what-segments-2-does-introduce-the-per-boundvert-profile-chain)
asks how the profile chain changes when the segment count increases
from one to three. Follow the chord between the two boundverts in the
upper panel. Find those same endpoints below and trace the three
straight edges through the new samples.

The [light WebP](../../assets/illustrations/bevel-profile-chain-light.webp)
and source PNG measure 1440 × 2640 px. The phone PNG measures 780 × 1430 px.
The built page was checked in color and grayscale at 390 × 844 CSS px
(2×) and 1440 × 2100 CSS px (1×).

## Profile geometry

Both views look down the Z axis at the unit cell, with u increasing
to the right and v increasing upward. The endpoints stay at (0, 1)
and (1, 0). In §8.6.4 the default circle gives (sin θ, cos θ) at
30° and 60° for the two interior samples, before any fill resampling.
At each of those samples u + v is about 1.366. The upper chord has
u + v = 1 throughout.

| Setting | Open chain | Edges |
|---|---|---|
| Before, one segment | B_k → B_(k+1) | chord |
| After, three segments | B_k → P1 → P2 → B_(k+1) | P0-P1, P1-P2, P2-P3 |

The lower chain uses the same endpoint IDs as the upper one.
Its first and last samples are P0 and P3. Neighboring chains share
these endpoints and lie outside the view. The fixture contains only
the displayed paths. It has no faces, loops or radial entries.

## Checklist

| Check | Evidence | Result |
|---|---|---|
| Supports the passage | The diagonal gives a reference for the two bends below. The same endpoint dots frame both settings. | Pass |
| Preserves the text diagram | The image links to itself. The alt text gives both paths. The italic caption names the settings and endpoint aliases. The collapsed Text diagram preserves all 300 bytes of the original fence including the final newline. | Pass |
| Keeps only needed text | Two headings distinguish the settings. Four endpoint labels match them across panels. P1 and P2 identify the new samples. | Pass |
| Identifies each label's target | Endpoint names sit just left of the dots in both views. P1 lies above the first bend and P2 to the right of the second. | Pass |
| Uses spatial information | The same scale and offset put the new samples visibly above the diagonal joining the fixed endpoints. The text diagram shows their order. | Pass |
| Shows the correct topology | The paths above are open. Three distinct edges replace the chord. The lower chain has two new vertices and no line joining its endpoints directly. | Pass |
| Explains displaced geometry | The figure stays in the unit cell. No insets, displaced marks or projections onto other planes appear. | N/A |
| Distinguishes different relationships | In grayscale the dark dots stand out against the thinner, lighter edges. The pale divider separates the two views. | Pass |
| Controls overlap | The upper B_(k+1) text box comes closest to the chord at 6.36 CSS px on the phone and 16.97 CSS px on desktop. The two bends join at dots. No edges cross. | Pass |
| Keeps identities and style consistent | **Identity.** Both B labels stay on the same endpoints. **Style.** The round dots and plain strokes match the vertex and ordinary edge colors of RM.17 (#213B54 and #647B91). Neither panel has a face tint, arrow or entry marker. | Pass |
| Fits the document | The image spans 356 × 653 and 891 × 1634 CSS px inside the border. The open space beside the upper chord leaves the lower path easy to compare at the same scale. No clipping. The caption and disclosure follow immediately below. | Pass |
| Reads on a phone | Both settings fit together without zoom or sideways scrolling. The parentheses, underscore and plus sign in B_(k+1) remain distinct. P1 clears its dot by 11.5 CSS px. | Pass |

The clearance measurement takes the shortest distance from each
rectangular text bound to another mark, excluding the width of the
occupied pixels. The grayscale ink threshold is 185/255, or 235/255
for the divider. The upper B_(k+1) box clears the nearest chord pixel
by nine blank pixels on each axis at 2×.

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Matches the one-segment setting in the caption | Outside the chain | Centered above chord | Keep |
| `B_k` | Upper | First boundvert | Only dot in upper left | Left of chord start | Keep |
| `B_(k+1)` | Upper | Next boundvert | Only dot in lower right | Left of chord end | Keep |
| After | Lower | Matches the three-segment setting | Separated by divider | Centered above chain | Keep |
| `B_k` | Lower | Same first boundvert, now P0 | Leftmost dot | Left of chain start | Keep |
| `P1` | Lower | First interior sample | First bend | Above and slightly right of dot | Keep |
| `P2` | Lower | Second interior sample | Second bend | Right of dot and slightly above | Keep |
| `B_(k+1)` | Lower | Same next boundvert, now P3 | Lowest dot | Left of chain end | Keep |

## Automated checks

All 22 topology tests passed. The scratch scene verified 20 objects.
The tracked blend's 11 embedded sources matched disk. Its stored
topology passed checks of sample coordinates, equal chord lengths,
open edge incidence and fixed endpoint IDs. Its eight text objects
match the inventory. The PNG and WebP differed at zero pixels. The
strict site build passed. Chromium checked the link, caption and
disclosure at both widths.

SPDX-License-Identifier: CC0-1.0
