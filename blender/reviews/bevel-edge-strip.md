# RM.15 Bevel edge strip

## Reading task and sizes

How does a single segment replace edge `E` with one face in the cube
example in [Bevel §7.4](../../operators/bevel/07-00-isolated-edge-bevel.md#74-worked-count-delta-one-cube-edge)?
Match the left and right ends of the heavy line to the two short ends
of the heavy rectangle. Follow the two long sides to the faces that
share them.

The [light WebP](../../assets/illustrations/bevel-edge-strip-light.webp)
and full PNG measure 1440 × 3120 px. The phone PNG measures 780 × 1690 px.
The browser captures show the built page at 390 × 844 CSS px (2×) and
1440 × 2100 CSS px (1×), in color and grayscale.

## Incidence in the crop

The orthographic view looks at the crease from the negative Y and Z
sides. Decreasing X runs to the right. Both panels use one scale.
At each end, the L corner moves 0.5 along +Y and the R corner 0.5
along +Z from the old endpoint. The two hidden and two edge-on faces
lie outside the fixture. Each edge-on face on the complete cube shares
one short end with the strip.

| State | Face ID | Boundary in fixture order | Loops |
|---|---|---|---|
| Before | `fL` | a → b → 2 → 3 → a | L0–L3 |
| Before | `fR` | a → 4 → 5 → b → a | L4–L7 |
| After | `strip` | aL → aR → bR → bL → aL | L8–L11 |
| After | `rebuiltL` | aL → bL → 2 → 3 → aL | L12–L15 |
| After | `rebuiltR` | aR → 4 → 5 → bR → aR | L16–L19 |

L0 and L7 use `E` in opposite directions. The cut removes `a` (0),
`b` (1), `E` and L0–L7. Vertices 2–5 and the edges `top`, `bottom` and
`leg2` through `leg5` survive. Each leg ends at the new corner in its
own face. On `longL`, L11 opposes L12. On `longR`, L9 opposes L19.
L8 and L10 use `endA` and `endB` respectively. The image shows
adjacency only, as in §7.1.

## Checklist

| Check | Evidence | Result |
|---|---|---|
| Supports the passage | The heavy horizontal edge becomes a single heavy rectangle. There is no surviving crease across the strip or extra face at either end. | Pass |
| Preserves the text diagram | The self-linked image names the four pairings in its alt text. The italic caption explains the crop. The collapsed Text diagram keeps the original 893 bytes including fences and final newline. Its two views give the endpoints, quads and replacement sides. The paragraph below explains how a third face gains a side. | Pass |
| Keeps only needed text | The two headings distinguish the states. Repeating fL and fR identifies the shortened quads. The remaining names locate the old crease and the new face and corners. | Pass |
| Identifies each label's target | The E sits above midspan, clear of both endpoints. Each corner name sits outside its dot on the same row. All five face labels fit entirely inside their respective quads. | Pass |
| Uses spatial information | Both outer columns stay fixed. Each original endpoint lines up with two new dots, one on each long side of the strip. | Pass |
| Shows the correct topology | The boundaries above give one opposite pair of uses per long edge. The short sides run between corners on the same end. No arrows assert a particular binding of L and R to winding. | Pass |
| Explains displaced geometry | Both panels show the actual corner positions. There are no displaced marks, inset perimeters or exploded parts. | N/A |
| Distinguishes different relationships | In grayscale the three fills look similar. The dark outline and centered strip label still isolate the new face. Thin edges and round dots show the shortened legs. The caption explains both heavy strokes. | Pass |
| Controls overlap | The closest pair is the divider and After, with 9 CSS px clear on the phone and 22 on desktop. The closest mesh gap is E to its stroke, 12 and 30 CSS px respectively. Each phone corner label clears its dot by at least 13.5 CSS px. Edges meet at dots with no crossings. | Pass |
| Keeps identities and style consistent | **Identity.** The rebuilt faces have fresh IDs and retain the names fL and fR. **Style.** As in RM.14, dots mark vertices and heavier lines identify the change. Both panels use opaque blue `#CBE2F1` above and lavender `#E1D9EF` below. The new strip uses green `#CDE6DB`. | Pass |
| Fits the document | The figure occupies 356 × 771 and 891 × 1931 CSS px inside the border. The side margins leave room for the two-letter corner labels. Even the small a and the outer dots clear the frame. | Pass |
| Reads on a phone | At 390 CSS px both panels fit together. The R in aR stays distinct from the L in aL in grayscale without zoom or horizontal scrolling. The expanded ASCII scrolls inside its code block. | Pass |

Clearances count blank rows or columns in the grayscale captures.
Ink below 185/255 counts as a mark, with a threshold of 235/255 for
the pale divider. The 2× capture has 18 clear rows below the divider
and 24 between E and its stroke.

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies the input | Separate from element names | Above the mesh | Keep |
| `fL` | Before | Names the upper neighbor | Inside the upper quad | Centered well above E | Keep |
| `a` | Before | Locates endpoint 0 | Level with the left dot | Left of the crease | Keep |
| `E` | Before | Identifies the edge to bevel | Only heavy line | Just above its middle | Keep |
| `b` | Before | Locates endpoint 1 | Level with the right dot | Right of the crease | Keep |
| `fR` | Before | Names the lower neighbor | Inside the lower quad | Centered below E | Keep |
| After | Lower | Identifies the result | Separate from element names | Between divider and mesh | Keep |
| `fL` | After | Matches the rebuilt upper face | Inside the upper quad | Centered above the strip | Keep |
| `aL` | After | Pairs a with fL | Upper dot at the left end | Left of the dot | Keep |
| `bL` | After | Pairs b with fL | Upper dot at the right end | Right of the dot | Keep |
| `strip` | After | Names the only new face | Inside the heavy outline | Centered between the long sides | Keep |
| `aR` | After | Pairs a with fR | Lower dot at the left end | Left of the dot | Keep |
| `bR` | After | Pairs b with fR | Lower dot at the right end | Right of the dot | Keep |
| `fR` | After | Matches the rebuilt lower face | Inside the lower quad | Centered below the strip | Keep |

## Automated checks

The PNG and WebP differed at zero pixels. All 22 topology tests passed.
Verification covered 17 scenes, including 52 objects in RM.15. Its 14
text objects match the inventory. All 11 embedded source files matched
disk. The strict site build passed. Chromium confirmed the self-link,
italic caption and disclosure behavior at both widths.

SPDX-License-Identifier: CC0-1.0
