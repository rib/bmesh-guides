# RM.17 Bevel strip blocks

## Reading task and sizes

Which long edges inherit the attributes of `E` in
[Bevel §7.7.2](../../operators/bevel/07-07-edge-customdata.md#772-the-beveled-edges-own-block-the-two-outer-longitudinal-edges)?
Find `E` between `fL` and `fR`. Count the four numbered edges of the
three quads below. Trace the two heavy strokes to the rebuilt flanks.

The [light WebP](../../assets/illustrations/bevel-strip-blocks-light.webp)
and full PNG measure 1440 × 3120 px. The phone PNG measures 780 × 1690 px.
The built page was captured in color and grayscale at 390 × 844 CSS px
(2×) and 1440 × 2100 CSS px (1×).

## Incidence in the crop

As in RM.15 the camera looks from negative Y and Z at a cube of side 2.
Decreasing X runs to the right. Each old endpoint at (±1, −1, −1)
gives way to four points at the same X, with (Y, Z) = (−sin θ, −cos θ)
for θ = 0°, 30°, 60° and 90°. This is the circular profile at offset 1.
The cube's other four faces lie outside the crop.

| State | Face ID | Boundary in fixture order | Loops |
|---|---|---|---|
| Before | `fL` | a → b → 2 → 3 → a | L0–L3 |
| Before | `fR` | a → 4 → 5 → b → a | L4–L7 |
| After | `S0` | a0 → a1 → b1 → b0 → a0 | L8–L11 |
| After | `rebuiltL` | a0 → b0 → 2 → 3 → a0 | L12–L15 |
| After | `rebuiltR` | a3 → 4 → 5 → b3 → a3 | L16–L19 |
| After | `S2` | a2 → a3 → b3 → b2 → a2 | L20–L23 |
| After | `S1` | a1 → a2 → b2 → b1 → a1 | L24–L27 |

Vertices 2–5 and the six perimeter edges survive. The four legs join
the new outer endpoints. The bevel removes a, b, `E`, both original
faces and their loops. Each numbered edge joins ai to bi with opposite
uses in its two faces. The loop pairs from edge 0 through 3 are
L11/L12, L9/L27, L25/L23 and L21/L19. The short ends connect samples
on the same side of the image. Their donors follow §7.7.3.

## Checklist

| Check | Evidence | Result |
|---|---|---|
| Supports the passage | Two heavy lines match the stroke of E. Edges 0 and 3 border the flanks. Edges 1 and 2 divide the strip. | Pass |
| Preserves the text diagram | The self-linked image names the boundaries and interior edges in its alt text. The italic caption explains the crop and donors. The collapsed Text diagram retains all 1392 bytes including fences and final newline. | Pass |
| Keeps only needed text | Two state labels identify the comparison. The flank names tie each rebuilt face to its original. E and the four numbers identify every edge in the comparison. | Pass |
| Identifies each label's target | E and each number sit just above the midpoint of the named stroke. Each number is closer to the stroke below it than to the one above. The face labels sit inside their respective quads. | Pass |
| Uses spatial information | The fixed outline aligns the two views. The heavy outer edges of the strip are also the new boundaries of the rebuilt faces. | Pass |
| Shows the correct topology | The seven boundaries above account for the shared edges. The middle quad spans the old row of E with no extra edge. No arrows or entry pointers appear. | Pass |
| Explains displaced geometry | Both views use the same projection and scale. No marks are displaced. | N/A |
| Distinguishes different relationships | In grayscale the two darker, thicker boundaries remain distinct from the lighter interior lines. Only numbered edges participate in the comparison with E. | Pass |
| Controls overlap | On the phone the smallest gaps are 7.5 CSS px from E and 0 to their strokes. On desktop 0 is closest at 19 CSS px. The vertical edges meet the horizontal edges at dots without crossings. | Pass |
| Keeps identities and style consistent | **Identity.** The two flanks keep their display names with new face IDs. **Style.** As in RM.15 the opaque flanks are blue #CBE2F1 and lavender #E1D9EF. The three new quads alternate green #CDE6DB, blue and green. Heavy strokes here identify attribute copies, as explained in the caption. | Pass |
| Fits the document | The image occupies 356 × 771 and 891 × 1931 CSS px inside its border. All labels and dots clear the margins. | Pass |
| Reads on a phone | Both views fit together without zoom or sideways scrolling. The narrow 1 is legible between 0 and 2 and clears its edge by 8.5 CSS px. | Pass |

Clearances count blank rows from the text bounds to the closest mark
in the grayscale captures. The ink threshold is 185/255, or 235/255
for the pale divider. At 2×, 15 clear rows separate 0 from its stroke.

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies the input | Outside the mesh | Above upper rim | Keep |
| `fL` | Before | Names the upper neighbor | Inside blue face | Centered above E | Keep |
| `E` | Before | Names the donor | Only heavy stroke | Above midpoint | Keep |
| `fR` | Before | Names the lower neighbor | Inside lavender face | Centered below E | Keep |
| After | Lower | Identifies the result | Outside the mesh | Below divider | Keep |
| `fL` | After | Identifies the rebuilt upper face | Inside blue flank | Above 0 | Keep |
| `0` | After | Names the upper copy | Heavy shared boundary | Above midpoint near fL | Keep |
| `1` | After | Names the first interior edge | First thin line inside strip | Above midpoint between S0 and S1 | Keep |
| `2` | After | Names the second interior edge | Second thin line inside strip | Above midpoint between S1 and S2 | Keep |
| `3` | After | Names the lower copy | Heavy shared boundary | Above midpoint near fR | Keep |
| `fR` | After | Identifies the rebuilt lower face | Inside lavender flank | Below 3 | Keep |

## Automated checks

All 22 topology tests passed. The scratch scene verified 61 objects in
the pair. The packed scene's 11 source snapshots matched disk and
its 11 text objects matched the inventory. Checks on the saved topology
confirmed the profile samples and opposite uses of E and edges 0–3.
The source PNG and WebP differed at zero pixels. The strict site build
passed. Chromium checked the self-link, italic caption and disclosure
at both widths.

SPDX-License-Identifier: CC0-1.0
