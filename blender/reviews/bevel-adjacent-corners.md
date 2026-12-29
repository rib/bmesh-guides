# RM.12 Bevel adjacent corners

**Visual verdict — ready.** On 2026-12-29 the illustration reviewer
passed all 12 checks and kept all 14 label occurrences. The document
reviewer found no discrepancies.

## Reading task and sizes

Which part of the boundary is still `E` after beveling both ends in
[Bevel §6.4.3](../../operators/bevel/06-00-restitching-incident-faces.md#643-re-stitching-a-face-with-two-adjacent-beveled-corners)?
Follow the heavy bottom edge from left to right. After the cuts it spans
half the original distance, with a new sloping chamfer at each end.

The reviewer inspected [bevel-adjacent-corners-light.webp](../../assets/illustrations/bevel-adjacent-corners-light.webp)
and its PNG at 1440 × 2160, the 780 × 1170 phone PNG and seven captures
of the built guide. The captures show the figure, caption and open
disclosure at 390 × 844 CSS px (2×) and 1440 × 1860 CSS px (1×), plus
the phone view in grayscale. The reference was
[RM.10 Beautify Fill AREA](beautify-area.md).

## Walks and identities

| View | Face | Corners | Loops in the fixture |
|---|---|---|---|
| Before | `f` | `prevA → a → b → nextB → prevA` | `L0 → L1 → L2 → L3 → L0` |
| After | `rebuilt` | `prevA → r_a' → r_a → r_b → r_b' → nextB → prevA` | `L4 → L5 → L6 → L7 → L8 → L9 → L4` |

The edge `closing` still runs from `nextB` to `prevA`. The vertical edges
`sideA` and `sideB` end at the new vertices `r_a'` and `r_b'` on their
lower ends. The original `E` now connects `r_a` to `r_b`. The new
`chamferA` connects `r_a'` to `r_a`, and `chamferB` connects `r_b` to
`r_b'`. The cut removes `a`, `b`, the quad and all four original loops.
The six-sided face has six new loops.

## Checklist

| Check | Evidence | Result |
|---|---|---|
| Supports the passage | The eye follows the heavy horizontal E. Its shorter span between two thinner slopes distinguishes the surviving edge from the two new edges. | Pass |
| Preserves the text diagram | The WebP links to itself. The alt text traces both walks and the italic caption closes them along nextB–prevA. The collapsed `<details markdown>` with `<summary>Text diagram</summary>` retains the 624-byte fenced diagram. With the image hidden, the diagram and prose identify both cuts and all four ring vertices. | Pass |
| Keeps only needed text | The headings distinguish the input from the result. Repeating the top names fixes the return path. The bottom names locate the old and new ends of E. Removing the primed labels would leave the other ends of the cuts unnamed. | Pass |
| Identifies each label's target | Each corner name clears its dot and the outline. E sits under the midpoint of the only heavy edge, well away from its ends. No leader is needed. | Pass |
| Uses spatial information | The top corners align at equal scale. Each vertical side now turns onto a slope before reaching the level of the original bottom edge. | Pass |
| Shows the correct topology | Both walks above return along the same top edge. The rebuilt face has two new chamfers and no cap, diagonal or trace of either removed corner. No entry pointer is shown. | Pass |
| Explains displaced geometry | The inset runs parallel to the boundary. The dot just inside a starts L1 and the dot inside r_a starts L6. Both filled arrows run right along E. The caption explains the inset winding. | Pass |
| Distinguishes different relationships | In grayscale, E remains heavier than either chamfer. Dots and filled heads distinguish the highlighted uses from the open chevrons on the rest of each walk. | Pass |
| Controls overlap | At 2× each filled head clears E by six full rows of face tint (3 CSS px). Counting pixels below gray level 155 leaves eight rows between the dark strokes, including the two partly shaded rows. The b ink clears its dot by about 7.4 CSS px. Even the full prevA text box clears its dot by about 3.5 CSS px. No strokes cross. | Pass |
| Keeps identities and style consistent | **Identity** — E and both top names persist. The caption identifies the new six-sided face. **Style** — headings, divider, vertex dots, line weights and opaque pastels match RM.10. Blue (203, 225, 241) gives way to lilac (225, 217, 239) for the new face. The inset dot and arrow match each face's hue. | Pass |
| Fits the document | Both panels fit between the paragraph introducing the boundary and the caption. At both widths the outer labels and underscores clear the frame, and the cuts sit directly below the original corners. | Pass |
| Reads on a phone | At 390 CSS px each prime spans about 2 × 6 CSS px. Both primes, the underscores and the sloping and return chevrons stay legible in grayscale. The 356 CSS px artwork needs no zoom or sideways scroll. Only the expanded ASCII scrolls within its box. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies the input quad | Isolated heading | Centered above the quad | Keep |
| prevA | Before | Start and return of the walk | Fixed upper left dot | Above the dot | Keep |
| a | Before | First end of E to cut | Bottom left dot | Below the dot | Keep |
| E | Before | Identifies the original span | Heavy horizontal edge | Centered below a–b | Keep |
| b | Before | Second end of E to cut | Bottom right dot | Below the dot | Keep |
| nextB | Before | Start of the closing edge | Fixed upper right dot | Above the dot | Keep |
| After | Lower | Identifies the rebuilt hexagon | Isolated heading | Centered below the divider | Keep |
| prevA | After | Same start and return | Fixed upper left dot | Above the dot | Keep |
| r_a' | After | Entry to the first cut | Dot at the foot of the left vertical | Left of the dot | Keep |
| r_a | After | New start of the use of E | Left end of the heavy span | Below the dot | Keep |
| E | After | Identifies the surviving segment | Heavy edge between the cuts | Centered below r_a–r_b | Keep |
| r_b | After | New end of the use of E | Right end of the heavy span | Below the dot | Keep |
| r_b' | After | Exit from the second cut | Dot at the foot of the right vertical | Right of the dot | Keep |
| nextB | After | Same start of the closing edge | Fixed upper right dot | Above the dot | Keep |

## Automated checks

The WebP and PNG differed at zero pixels. The saved light scene passed
verification with 54 objects across both states. All 11 embedded sources
matched disk.

SPDX-License-Identifier: CC0-1.0
