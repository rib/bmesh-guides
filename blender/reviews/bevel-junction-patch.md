# RM.16 Bevel junction patch

## Reading task and sizes

How do three strips close around one patch, and where does the fourth
spoke end? In [Bevel §7.6.1](../../operators/bevel/07-06-00-multi-edge-junction.md#761-boundverts-and-their-interleaving-in-disk-order),
follow each heavy spoke to its strip and find the one heavy side it
shares with the patch. Trace the thin spoke to the corner between the
two strips on the left.

The [light WebP](../../assets/illustrations/bevel-junction-patch-light.webp)
and PNG measure 1440 × 2880 px. The phone PNG measures 780 × 1560 px.
The built page was checked in color and grayscale at 390 × 844 CSS px
(2×) and 1440 × 2100 CSS px (1×).

## Geometry and incidence

Both panels look from +Z at the same scale. The normal points out of
the page. The stored disk at `v` runs `g0 → g2 → u → g1 → g0`. With two
faces on each spoke, the first marked spoke `g0` seeds the walk. Its
first stored neighbor is `g2`. All four face corners vote against this
clockwise order, so §7.6.1.2 reverses the array to `g1, u, g2, g0`.
The last slot gives the origin. The winding walk runs counterclockwise
from `g0` through `g1`, `u` and `g2` back to `g0`.

The cut has one segment, sharp corners, the default profile, OFFSET 1
and `loop_slide` off. The angles from +X to the four spokes are 0°,
140°, 180° and 260° in walk order. Each boundvert lies one unit from
both flanking spoke lines. The patch follows `B0 → B1 → B2 → B0`.

| Spoke | Forward sector | Meet in XY | Side on patch | Opposite strip use |
|---|---|---|---|---|
| g0 | g0 → g1 | B0 (0.364, 1) | B2 → B0 (L44) | B0 → B2 (L21) |
| g1 | g1 → u → g2 | B1 (−1.085, −0.395) | B0 → B1 (L42) | B1 → B0 (L25) |
| g2 | g2 → g0 | B2 (0.839, −1) | B1 → B2 (L43) | B2 → B1 (L41) |

The crop cuts each marked spoke four units from `v`. At each cut the
two P points lie a unit to either side of the spoke. These six points,
the left endpoint U at (−4, 0) and the four rim spans between the cuts
stay fixed. The three G dots on the crop, `v`, the marked spokes and
their original faces and loops disappear. Each strip spans a whole cut.
The four rebuilt triangles keep their rim spans. The two on the left
share `u`, which runs from U to B1 in L31 and back in L35.

| State | Face | Closed boundary | Loops |
|---|---|---|---|
| Before | f0 | v → G0 → P0+ → P1− → G1 → v | L0–L4 |
| Before | f1a | v → G1 → P1+ → U → v | L5–L8 |
| Before | f2 | v → G2 → P2+ → P0− → G0 → v | L9–L13 |
| Before | f1b | v → U → P2− → G2 → v | L14–L17 |
| After | strip0 | B2 → P0− → P0+ → B0 → B2 | L18–L21 |
| After | strip1 | B0 → P1− → P1+ → B1 → B0 | L22–L25 |
| After | rebuilt0 | B0 → P0+ → P1− → B0 | L26–L28 |
| After | rebuilt1a | B1 → P1+ → U → B1 | L29–L31 |
| After | rebuilt2 | B2 → P2+ → P0− → B2 | L32–L34 |
| After | rebuilt1b | B1 → U → P2− → B1 | L35–L37 |
| After | strip2 | B1 → P2− → P2+ → B2 → B1 | L38–L41 |
| After | patch | B0 → B1 → B2 → B0 | L42–L44 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The three heavy spokes lead the eye to the three heavy sides below. Each labeled quad touches one side. The fourth spoke ends at one dot on the triangle. | Pass |
| Preserves the text diagram | The self-linked image’s alt text gives the walk, sides and join. The italic caption explains the local crop and the slope of u. The collapsed Text diagram retains all 938 bytes including fences and final newline. It gives the outside view, sector order and two corners per spoke. The paragraphs below explain the strip ends and shared corner. | Pass |
| Keeps only needed text | The two headings mark time. Repeating g0, g1 and g2 maps edges to faces, and repeating u tracks the only thin spoke. The remaining names locate the vertex and its three replacements. | Pass |
| Identifies each label's target | Each upper edge name sits beside its middle. Each lower g name lies inside a quad. B0, B1 and B2 sit beside separate dots outside the heavy boundary. The lower u sits below the thin line away from B1. | Pass |
| Uses spatial information | The left endpoint stays in place. The horizontal line to v now slopes down to B1. The unchanged rim spans align the strips with the three selected directions. | Pass |
| Shows the correct topology | The boundaries above give each patch side exactly two opposite uses. The two triangles touching u end at B1. No selected spoke continues through a strip and no center dot remains. The image shows incidence without disk links or entry arrows. | Pass |
| Explains displaced geometry | All dots use the fixture coordinates. The lower position of B1 follows from the actual offset meet, as the caption explains. There is no inset, projection guide or exploded view. | N/A |
| Distinguishes different relationships | The fills look similar in grayscale. The wider, darker spokes and triangle still stand out from the rim and u. Round dots show the joins. Each strip name remains inside its own four edges. The caption explains the stroke weights. | Pass |
| Controls overlap | The closest label is the upper g1 beside its diagonal. Its full box clears the stroke by 4.6 CSS px on the phone and 11.7 on desktop. Even the narrow gap beside B0 measures 6.7 and 17.2 CSS px. All edges meet at dots with no crossings. | Pass |
| Keeps identities and style consistent | **Identity.** The g labels move from edges to the corresponding strip faces. Edge u keeps its name and left end. **Style.** As in RM.15, dark dots identify vertices and heavy lines show the change. Both panels use opaque blue (#CBE2F1) above and lower left, lavender (#E1D9EF) upper left and green (#CDE6DB) lower right. The new g0 and g2 strips use lavender. The g1 strip and patch share green, separated by a heavy side. | Pass |
| Fits the document | The image inside the border measures 356 × 712 and 891 × 1782 CSS px. The small v and outermost dots remain clear. Both panels fill the column without clipping. The caption and disclosure precede the paragraph on the two sides of a spoke. | Pass |
| Reads on a phone | At 390 CSS px both panels fit together. The 1 in B1 stays distinct from the thin edge alongside it. The slope from the left dot to B1 remains visible without zoom or horizontal scrolling. The expanded ASCII scrolls within its own code block. | Pass |

For each label the clearance is the shortest distance from the rectangle
enclosing the visible letters to the nearest other mark. Pixel edges
below 185/255 in the grayscale captures count as ink, with 235/255 for
the pale divider. Measuring from the visible g1 glyphs gives 5.7 and
15 CSS px to the spoke. The divider clears After by 9 and 22 CSS px.

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies input | Separate heading | Above fan | Keep |
| g0 | Before | Starts the winding walk | Only heavy horizontal | Above its middle on the right | Keep |
| g1 | Before | Closes the B0 sector | Heavy diagonal to upper left | Above and right of midspan | Keep |
| u | Before | Locates the unselected spoke | Only thin spoke | Below the horizontal on the left | Keep |
| g2 | Before | Closes the B1 sector | Only heavy spoke below v | Right of midspan | Keep |
| v | Before | Names the original center | Beside the four-way join | Just above and right of the dot | Keep |
| After | Lower | Identifies result | Separate heading | Below divider | Keep |
| g0 | After | Pairs g0 with B2–B0 | Inside right quad | Between its horizontal edges | Keep |
| g1 | After | Pairs g1 with B0–B1 | Inside upper left quad | Centered between sloping sides | Keep |
| u | After | Tracks the shortened spoke | Thin edge from left dot | Below its middle, left of B1 | Keep |
| g2 | After | Pairs g2 with B1–B2 | Inside bottom quad | Between the two steep sides | Keep |
| B0 | After | Names the g0 to g1 meet | Top dot of triangle | Above the dot | Keep |
| B1 | After | Locates the shared end of u | Only patch dot on u | Below and left of the dot | Keep |
| B2 | After | Closes the ring back to B0 | Lowest dot of triangle | Below and right of the dot | Keep |

## Automated checks

All 22 topology tests passed. Scene verification covered 18 scenes,
including 80 objects in RM.16 and the 14 text objects listed above.
The 11 embedded sources matched disk. Checks on the saved coordinates
confirmed the crop, all six signed offsets within 0.0000001 of ±1,
positive face areas and opposite uses on every interior edge. The
PNG and WebP differed at zero pixels. The strict site build passed.
Chromium verified the self-link, italic caption and disclosure at
both viewport widths.

SPDX-License-Identifier: CC0-1.0
