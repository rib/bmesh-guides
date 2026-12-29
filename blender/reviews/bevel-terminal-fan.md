# RM.21 Bevel terminal fan

## Reading task

Which way does each triangle use the new diagonal in the two-segment
superellipse fan in [Bevel §8.3.0.2](../../operators/bevel/08-03-00-02-terminal-fill.md#terminal-fill-winding)?
Follow the face above, then compare the two arrows beside the
vertical edge below. The schematic looks from outside. It mirrors
the text diagram horizontally to show counterclockwise winding.

Inspected the [light WebP](../../assets/illustrations/bevel-terminal-fan-light.webp)
at 1440 × 2304 px and its 780 × 1248 phone preview. On the built
page the image inside the border measures 356 × 570 CSS px at
390 × 844 (2×) and 891 × 1426 CSS px at 1440 × 2100 (1×).
Checked both page views in color and grayscale.

## Winding

| View and fixture face | Walk from the first loop | Loop IDs | Outgoing edges |
|---|---|---|---|
| Before, F | start → peak → end → leg → start | L3, L0, L1, L2 | e30, e01, e12, e23 |
| After, F on the left | peak → end → leg → peak | L0, L1, d2 | e01, e12, diagonal |
| After, f2 on the right | start → peak → leg → start | L3, d0, L2 | e30, diagonal, e23 |

All four vertices and perimeter edges survive. L0 and L1 stay on F.
L3 and L2 move to f2. The split adds f2, one diagonal and its two
loops. Nothing is removed. The arrows start at small dots inside
each face, beside the corresponding dark vertices.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | One vertical edge splits the lower diamond. The left arrow rises from leg and the right descends from peak. | Pass |
| Preserves the text diagram | The self-link has alt text and an italic caption. Opening Text diagram reveals the original 569-byte fence. The text names the pivot and ring and the preceding sentence lists both triangles. | Pass |
| Keeps only needed text | The two headings distinguish the split stages. Each view labels just its four corners. | Pass |
| Identifies each label's target | Every name sits outside the outline, centered on its vertex horizontally or vertically. The descender on peak clears its dot in both views. | Pass |
| Uses spatial information | The corners stay aligned. The new diagonal runs down the formerly empty middle. Both uses fit on their own sides. | Pass |
| Shows the correct topology | The three closed walks above preserve all four boundary directions. Only the diagonal carries two arrows. | Pass |
| Explains displaced geometry | The caption explains the inset dots. At leg, the left dot starts the diagonal use and the right dot starts the side toward start. | Pass |
| Distinguishes different relationships | Grayscale makes the tints nearly identical. The solid edge, larger vertex dots, smaller inset dots and opposing filled arrowheads still distinguish both triangles and their directions. | Pass |
| Controls overlap | Both peak labels and both diagonal arrowheads clear their nearest mesh marks by 4.5 CSS px on the phone and 12 on desktop. The shafts and dots have more space. No lines cross. | Pass |
| Keeps identities and style consistent | **Identity.** Each corner keeps its name and position. **Style.** RM.07 uses the same opaque blue #CBE2F1 for F and lavender #E1D9EF for f2. The dot and arrow style follows RM.20. | Pass |
| Fits the document | Both panels fit between the triangle listing and the next example. The smallest marks, the inset dots, remain distinct. The caption and disclosure follow in normal reading order. | Pass |
| Reads on a phone | Both panels fit at once. The p in peak clears its vertex and both sides of the diagonal remain traceable without zoom or horizontal scrolling. | Pass |

## Label inventory

Each gap below gives phone and desktop clearance in CSS px.
Measure from the rectangular text bounds to the nearest mark
in the grayscale page captures. Count ink below 185/255 and
the divider below 235/255. Scan both sides of the vertical edge
along the full length of the inset uses. On the phone the narrowest
gaps span nine device pixels at rows 917 on the left and 1073 on
the right.

| Text | Panel | Value | Clarity | Position and gap | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identify the input | Above the whole ring | Above peak, 15.5 / 40 | Keep for stage |
| peak | Upper | Identify the interior sample | Top corner | Above dot, 4.5 / 12 | Keep for split target |
| end | Upper | Locate the second flank | Left corner | Left of dot, 11.5 / 30 | Keep for return to leg |
| leg | Upper | Locate the pivot | Bottom corner | Below dot, 7 / 18 to divider | Keep for fan origin |
| start | Upper | Find the first flank | Right corner | Right of dot, 13 / 34 | Keep for ring order |
| After | Lower | Identify the result | Below the divider | Above peak, 7 / 17 to divider | Keep for stage |
| peak | Lower | Locate the downward use | Shared top corner | Above dot, 4.5 / 12 | Keep for right triangle |
| end | Lower | Follow the left face | Left corner | Left of dot, 11.5 / 30 | Keep for left boundary |
| leg | Lower | Locate the upward use | Shared bottom corner | Below dot, 7.5 / 19 | Keep for left triangle |
| start | Lower | Follow the right face | Right corner | Right of dot, 13 / 34 | Keep for right boundary |

## Automated checks

The 22 topology tests passed. Blender 5.3.0 verified the isolated
65-object scene and all 23 packed scenes. The 11 embedded sources
match disk. The saved loop glyphs match the starts, faces and edges
above. The strict site build passed. At each width the link targets
the image itself and the disclosure starts closed and opens on click.

## Review decisions · 2026-12-29

- **Illustration reviewer — Pass.** All twelve checks pass and all
  ten labels stay. Both diagonal uses remain clear in grayscale,
  with 4.5 CSS px on the phone and 12 on desktop.
- **Document reviewer — Ready.** All three walks and both diagonal
  directions agree across the fixture, rendered page, caption,
  prose and unchanged text diagram at both widths.

SPDX-License-Identifier: CC0-1.0
