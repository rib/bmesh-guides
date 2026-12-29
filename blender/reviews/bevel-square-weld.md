# RM.29 Bevel square-in weld

## Reading task

How can two sectors count the same three vertices in opposite orders?
In [Bevel §8.5.5.5(f.4a)](../../operators/bevel/08-05-05-05e-parity-and-profile-variants.md),
follow sector 0 from B_0 to the origin, then up the heavy leg to B_1.
Read back down that leg for sector 1.

Inspected the [light WebP](../../assets/illustrations/bevel-square-weld-light.webp)
at 1440 × 2700 and the 780 × 1463 preview. Checked the built page
in colour and grayscale at 390 × 844 (2×) and 1440 × 2100 (1×).
Inside the border the image measures about 356 × 668 and 891 × 1671 CSS px.

## Chain indices

The first two edges run from (1,0,0) through (0.5,0,0) to the
origin in octant coordinates. The table gives each point on the
vertical leg once, with both of its grid indices. The lower view
isolates this leg. Both views show the same corner.

| Octant coordinates | Sector 1, read down | Sector 0, read up |
|---|---|---|
| (0,1,0) = B_1 | (1,0,0) | (0,0,4) |
| (0,0.5,0) | (1,0,1) | (0,0,3) |
| (0,0,0) = origin | (1,0,2) | (0,0,2) |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Follow the dark leg up from the bend. In the lower view, the right triples count up that leg and the left triples count back down it. | Pass |
| Preserves the text diagram | Alt text names the ascent and descent. The italic caption identifies k and both orders. The self-link opens the WebP. Text diagram retains the entire L and alias table. The welding rule stays outside. | Pass |
| Keeps only needed text | The headings distinguish the two views in the caption. Two labels start the chain above and three equalities account for the remaining samples below. | Pass |
| Identifies each label's target | B_0 and k=1 sit under their dots. Each lower row starts just right of a single dot and centres vertically on it. | Pass |
| Uses spatial information | The bend in sector 0 aligns with the last point of the descending half of sector 1. The two heavy edges retain their lengths. | Pass |
| Shows the correct topology | The upper chain has five dots and four edges. The lower view isolates three of those dots and the two edges between them. Both chains are open. No face or loop glyph appears. | Pass |
| Explains displaced geometry | The caption explains the isolation. The leg retains its panel coordinates and scale without any displacement. | N/A |
| Distinguishes different relationships | The shared leg stays darker and thicker than the horizontal run in grayscale. The aligned index pairs identify the two readings without a key. | Pass |
| Controls overlap | B_0's underscore clears the divider by 7 CSS px on the phone and 17 on desktop. The nearest dot-to-label gap is 8 and 20 CSS px respectively above. Below, each opening parenthesis clears its dot by at least 20 and 50 CSS px. No crossing or inset. | Pass |
| Keeps identities and style consistent | Both panels use the same two dark edges and vertex IDs on the leg. As in RM.28, the lighter stroke indicates context. Neither panel has a face tint. | Pass |
| Fits the document | The open area inside the L keeps the octant axes at equal scale. Both panels fit above the caption and the last word of the bottom row clears the right margin at both widths. | Pass |
| Reads on a phone | At 390 CSS px the commas in (1,0,1) and the digits 1 and 3 remain distinct. The dots are about 7 CSS px across. Both columns fit without zoom or sideways scrolling. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify full chain | L | centred above | Keep |
| B_0 | upper | sector 0 start | right endpoint | below dot | Keep |
| k=1 | upper | establish index direction | first midpoint | below dot | Keep |
| After | lower | identify isolated leg | three shared vertices | centred above | Keep |
| (1,0,0) = (0,0,4)   B_1 | lower | turn from sector 0 to sector 1 | top endpoint | right of dot | Keep |
| (1,0,1) = (0,0,3) | lower | match the two midpoint indices | halfway sample | right of dot | Keep |
| (1,0,2) = (0,0,2)   origin | lower | locate both half-chain ends | lower endpoint | right of dot | Keep |

## Automated checks

The isolated scene passed `verify_scene.py` with 23 objects.
Checked the packed chain coordinates, both retained edges, the
three aliases, seven text objects and empty radial links and entries.
All eleven source snapshots match the files on disk. The strict build
passed. Both page widths opened this diagram and the square patch
diagram independently.
