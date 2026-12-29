# RM.28 Bevel square patch

## Reading task

Where do the two lines through X end in the planar four-segment patch
in [Bevel §8.5.5.5(f.5)](../../operators/bevel/08-05-05-05e-parity-and-profile-variants.md)?
Start at the top midpoint and trace the column to the bottom
centreline. From the left midpoint trace the row to the right
centreline. Both traces pass through a single vertex.

Inspected the [light WebP](../../assets/illustrations/bevel-square-patch-light.webp)
at 1440 × 2400 and its 780 × 1300 phone preview. Checked the built
page in colour and grayscale at 390 × 844 (2×) and 1440 × 2100 (1×).
Inside its border the image measures 356 × 593 and 891 × 1485 CSS px.

## Topology

The upper view isolates the eight boundary edges. Follow B_i → k=1
→ C_i → CL_i[1] → v → CL_{i-1}[1] → C_{i-1} → j=1 → B_i.
The lower view keeps all eight vertices and edges and adds X,
four edges and four quads. Each midpoint belongs to two quads.
The four face walks below start at their stored heads.

| Quad | Position | Walk |
|---|---|---|
| Q0 | upper left | B_i → j=1 → X → k=1 → B_i |
| Q1 | upper right | C_i → k=1 → X → CL_i[1] → C_i |
| Q2 | lower left | C_{i-1} → CL_{i-1}[1] → X → j=1 → C_{i-1} |
| Q3 | lower right | v → CL_i[1] → X → CL_{i-1}[1] → v |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Two heavy lines meet at the only interior dot. Follow k=1 down to CL_{i-1}[1] and j=1 across to CL_i[1]. | Pass |
| Preserves the text diagram | The self-link has alt text identifying X and both indices. The italic caption gives the endpoints. The disclosure opens on the original sketch. The line definitions remain outside it. | Pass |
| Keeps only needed text | The two headings identify the views in the caption. Each boundary label locates one surviving vertex. X identifies the added one. | Pass |
| Identifies each label's target | Labels sit outside their corners and midpoints. X sits just above and right of its dot, well away from the middle of the purple cell. | Pass |
| Uses spatial information | The right and bottom sides share v. The column meets the bottom side at its midpoint, the row the right side at its midpoint. | Pass |
| Shows the correct topology | The four walks above use each interior edge in opposite directions. The centre carries one dot. The lines join there. | Pass |
| Explains displaced geometry | The two views share one scale and orientation. No exploded parts, projections or inset marks. | N/A |
| Distinguishes different relationships | Heavy interior edges and thinner rim stay distinct in grayscale. The colour tints help count the cells. No key or direction glyphs are needed. | Pass |
| Controls overlap | The closest label is X. Its left edge clears the vertical stroke by 7 CSS px on the phone and 18 on desktop. Its bottom clears the horizontal stroke by 8 and 20 CSS px. No labels touch. | Pass |
| Keeps identities and style consistent | The eight dots and names align across views. As in RM.27 the boundary is slate and the vertex dots dark. The light preset gives Q0 and Q3 the same blue tint, Q1 purple and Q2 green at the default opacity. The diagonal pair meet only at X. | Pass |
| Fits the document | Both widths show the entire figure above its caption. The outer brackets of the right label and the bottom braces clear the frame. The empty square above gives the reference perimeter. | Pass |
| Reads on a phone | At 390 CSS px the braces, minus sign and brackets in CL_{i-1}[1] remain separate. The smallest rim dots are about 6 CSS px across. Both lines can be traced without zoom or horizontal scrolling. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | isolate boundary | upper square | above k=1 | Keep |
| B_i | upper | grid origin | first corner | above left | Keep |
| k=1 | upper | column start | top midpoint | above dot | Keep |
| C_i | upper | start of right centreline | upper right corner | above dot | Keep |
| CL_i[1] | upper | row target | right midpoint | right of dot | Keep |
| v | upper | common end | lower right corner | below dot | Keep |
| CL_{i-1}[1] | upper | column target | bottom midpoint | below dot | Keep |
| C_{i-1} | upper | start of bottom centreline | lower left corner | below dot | Keep |
| j=1 | upper | row start | left midpoint | left of dot | Keep |
| After | lower | identify filled patch | lower square | above k=1 | Keep |
| B_i | lower | orient grid | first corner | above left | Keep |
| k=1 | lower | trace down | top midpoint | above dot | Keep |
| C_i | lower | trace to v | upper right corner | above dot | Keep |
| CL_i[1] | lower | end of horizontal trace | right midpoint | right of dot | Keep |
| v | lower | common end | lower right corner | below dot | Keep |
| CL_{i-1}[1] | lower | end of vertical trace | bottom midpoint | below dot | Keep |
| C_{i-1} | lower | trace to v | lower left corner | below dot | Keep |
| j=1 | lower | trace across | left midpoint | left of dot | Keep |
| X | lower | shared vertex | centre dot | just above and right | Keep |

## Automated checks

The isolated scene passed `verify_scene.py` with 62 objects.
The packed light scene has nine text objects above and ten below.
Checked 8 vertices, 8 edges and no faces above, then 9 vertices,
12 edges, 4 faces and 16 loops below. Each internal edge has
one use from X and one toward X. All eleven source snapshots match
the files on disk. The strict site build passed. Both page widths
opened the collapsed text and retained the separate line definitions.
