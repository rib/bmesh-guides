# RM.14 Bevel cap donor

**Ready for the guide.** On 2026-12-29 the illustration reviewer passed
11 checks, found one inapplicable and kept all 13 labels. The document
reviewer confirmed that the fixture, built figure and text agree on
the fan origin, donor, cap and rebuilt neighbors.

## Reading task and sizes

Which face gives a single-segment vertex cap its face attributes in
[Bevel §6.6.1.1](../../operators/bevel/06-06-material.md#6611-the-representative-face-for-the-single-segment-vertex-cap)?
Follow the heavy outline from the triangle above `v` in Before to the
central cap in After. The rebuilt quad above the cap still carries the
name `f_prev`.

The [light WebP](../../assets/illustrations/bevel-cap-donor-light.webp)
and its PNG measure 1440 × 2880 px. The phone PNG measures 780 × 1560 px.
The built page captures show the figure in color and grayscale, the
caption and the expanded text diagram at 390 × 844 CSS px (2×) and
1440 × 2100 CSS px (1×). The reviewer inspected all 11 views and used
[RM.13](../../assets/illustrations/bevel-chamfer-winding-light.webp)
as the visual reference.

## Walks and identities

| Spoke | Original endpoints | Next spoke | Face crossed | Rebuilt quad | Cap use and opposite quad use |
|---|---|---|---|---|---|
| `e[0]` | v–A | `e[1]` | `f_next` | B → r1 → r0 → A → B | L9 r0 → r1, L13 r1 → r0 |
| `e[1]` | v–B | `e[k-1]` | `f_third` | C → r2 → r1 → B → C | L10 r1 → r2, L17 r2 → r1 |
| `e[k-1]` | v–C | `e[0]` | `f_prev` | A → r0 → r2 → C → A | L11 r2 → r0, L21 r0 → r2 |

From outside, walk counterclockwise from the upper-left spoke down
across `f_next`, then up to the right across `f_third`. Cross the top
face `f_prev` to return to `e[0]`. The cap follows `chamfer01`,
`chamfer12` and `chamfer20` in that order.

The spokes attach to `v` in table order. Each face leaves along the
current spoke and arrives along the next one. The three votes add to
+3, so the fan starts at the upper left. Edges AB, BC and CA survive,
as do all three spokes. In table order, the spokes now end at r0, r1
and r2, each 1.45 units from the old center. The outer vertices A, B
and C remain fixed. The cut removes `v`, the three original faces and
L0–L8. The cap and three quads use new loops L9–L23.

## Checklist

| Check | Evidence | Result |
|---|---|---|
| Supports the passage | The two heavy triangular outlines pick out the original donor and the new cap. The rebuilt top quad shares one heavy edge with the cap. Its other three edges are thin. | Pass |
| Preserves the text diagram | The image links to itself. Its alt text names the donor and recipient. The italic caption covers the three 1.45-unit cuts, fixed outline, stage 1 copy and both slot outcomes. The collapsed `Text diagram` retains the 1,006-byte fenced fan. Its three wedges and §6.6.1.1 give the full walk with the image hidden. | Pass |
| Keeps only needed text | The headings distinguish states. The spoke and vertex names locate the walk. Each face name occurs once per view in which the face or its replacement appears. | Pass |
| Identifies each label's target | The two upper spoke labels sit below their respective diagonals. The third lies just right of the vertical spoke. Face names lie inside their own polygons. | Pass |
| Uses spatial information | The same outer triangle frames both views. The three lines that met at v can be followed to three separate corners around the new cap. | Pass |
| Shows the correct topology | The table follows the fan through its return. The cap runs r0 → r1 → r2 → r0, with one opposite quad use per chamfer. No entry pointer or winding arrows appear. | Pass |
| Explains displaced geometry | Both panels show front views at one scale. There is no inset, projection or exploded part to track. | N/A |
| Distinguishes different relationships | Darker, thicker edges separate the donor and cap from the neighboring faces in grayscale. Vertex dots still mark the corners. The caption explains the outlines. | Pass |
| Controls overlap | At 2× on the phone, eight clear device columns (4 CSS px) separate e[1] from its spoke at gray levels below 185/255. Both f_third labels clear the outer edge by about 5.8 CSS px. Edges meet only at dots. | Pass |
| Keeps identities and style consistent | **Identity** — the quads keep their names and positions. The cap has its own label. **Style** — the headings, vertex dots, aligned triangles and blue top face match RM.13. The top, left and right faces retain opaque blue `#CBE2F1`, lavender `#E1D9EF` and green `#CDE6DB`. The blue cap shares its donor’s tint. The caption explains the heavy outlines. | Pass |
| Fits the document | The content occupies 356 × 712 and 891 × 1782 CSS px. Both panels fit between the end of step 3 and the caption with the v, underscores and corner dots clear. | Pass |
| Reads on a phone | The brackets, minus sign and numeral in e[k-1] remain legible at 390 CSS px in grayscale. The image fits without zoom or horizontal scrolling. The expanded ASCII scrolls within its own code block. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies the input | Separate from element names | Above the outer triangle | Keep |
| `f_prev` | Before | Names the donor | Inside the heavy outline | Top wedge | Keep |
| `e[0]` | Before | Identifies the fan head | Upper-left spoke | Below the diagonal, away from its ends | Keep |
| `e[k-1]` | Before | Starts the return | Upper-right spoke | Below the diagonal, away from its ends | Keep |
| `v` | Before | Identifies the vertex to cut | Only three-spoke junction | Just above the dot | Keep |
| `f_next` | Before | First face crossed | Left triangle | Between left outline and vertical spoke | Keep |
| `f_third` | Before | Second face crossed | Right triangle | Between vertical spoke and right outline | Keep |
| `e[1]` | Before | Separates the first two faces | Vertical spoke | Immediately right of the stroke | Keep |
| After | Lower | Identifies the result | Separate from element names | Below the divider | Keep |
| `f_prev` | After | Distinguishes the rebuilt top face from the cap | Upper quad | Above the cap | Keep |
| `cap` | After | Identifies the recipient | Inside the heavy outline | Central triangle | Keep |
| `f_next` | After | Matches the first crossed face to its quad | Left quad | Left of the cap | Keep |
| `f_third` | After | Matches the second crossed face to its quad | Right quad | Right of the cap | Keep |

## Document review

The document reviewer traced the same fan and cap in the fixture and
the guide. Stage 1 copies the original `f_prev` block to the cap. The
cap keeps the inherited slot for `material < 0`. For `material >= 0`
stage 2 overwrites only that slot. Each rebuilt quad retains its own
block and slot in both cases. The alt text, caption, diagram and prose
supply the walk and cut without the image.

## Automated checks

The WebP and source PNG differed at zero pixels. Verification passed all
16 saved scenes, including 47 objects in RM.14. All 11 embedded sources
matched disk. The browser checks confirmed the self-link, italic caption
and disclosure behavior at both widths.

SPDX-License-Identifier: CC0-1.0
