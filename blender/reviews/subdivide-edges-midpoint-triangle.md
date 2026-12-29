# RM.77 Subdivide Edges midpoint triangle

## Reading task

Which of the four fragments in
[Subdivide Edges §5.3](../../operators/SUBDIVIDE_EDGES.md#53-quad-three-edges-cut)
has only midpoints as corners? Follow the two diagonals to m12.
The triangle between them shares its heavy side with the quad.

I checked the [light WebP](../../assets/illustrations/subdivide-edges-midpoint-triangle-light.webp)
at 1440 × 2880 px, the 780 px preview and the built page at
390 × 844 and 1440 × 2100 CSS px. At each width I checked colour,
grayscale and the text diagram with the images hidden.

## Identity audit

Before the connects, the single face F starts at L0. Its loops
L0 through L6 use r0 through r6 in order around
v0 → m01 → v1 → m12 → v2 → m23 → v3 → v0.
Each of the seven vertices keeps its position and disk anchor.
Each rim edge keeps its sole radial loop. Three splits add three
edges, three faces and six loops. Nothing is removed.

By the [first loop rules](../../RADIAL_EDGE_STRUCTURE.md#83-split-face-make-edge-sfme),
L0 moves to A on the first split and from A to C on the last.
It precedes the first endpoint m01 both times. F therefore starts
at L1 and A ends up starting at m01m12. On the intervening split
L0 stays on A away from either endpoint, so B starts on the
new edge at m23.

| Face | Head | Counterclockwise walk |
|---|---|---|
| F | L1 | m01 → v1 → m12 → m01 |
| A | m01m12 | m01 → m12 → m23 → m01 |
| B | m23m12 | m23 → m12 → v2 → m23 |
| C | L0 | v0 → m01 → m23 → v3 → v0 |

The illustration shows the shared edges. The fixture records
both uses of each edge. Its last listed use starts each radial
walk in the endpoint order given in §5.3.

| Edge | Stored ends | Radial walk | Faces |
|---|---|---|---|
| s1 | m01–m12 | m01m12 → m12m01 → m01m12 | A → F → A |
| s2 | m23–m12 | m23m12 → m12m23 → m23m12 | B → A → B |
| s3 | m01–m23 | m01m23 → m23m01 → m01m23 | C → A → C |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The two diagonals meet at one dot on the right. The heavy edge closes the triangle between them. Only the upper and lower triangles include corners of the square. | Pass |
| Preserves the text diagram | The image links to itself. The alt text lists the three connects in order and the italic caption identifies the heavy edge. With images hidden the pair list and explanation give both endpoints of every connect. Text diagram toggles just the original square with all seven names. The paragraph below gives all four regions and counts, followed by the higher cut counts. | Pass |
| Keeps only needed text | The two stage labels distinguish the cut rim from the finished faces. The four corner names locate the uncut side and the two corner triangles. Each midpoint name identifies two connects. Repeating the names lets the reader follow each dot between panels. | Pass |
| Identifies each label's target | Each stage sits above its square. Three names align with individual dots at the top and three at the bottom. Only m12 sits to the right, level with its dot and well clear of both right corners. | Pass |
| Uses spatial information | The matching +Z views with +Y up keep the square fixed. The uncut side v3–v0 spans the full height of the quad. Across the heavy edge the triangle points to m12. | Pass |
| Shows the correct topology | The seven rim dots and seven rim edges remain. Three interior edges join only midpoints, with no interior dot. Each belongs to the midpoint triangle and one neighbour as traced above. | Pass |
| Explains displaced geometry | Both panels show the mesh directly at one scale. There are no projections onto a second plane or displaced marks. | N/A |
| Distinguishes different relationships | The fills look alike in grayscale. Both thin diagonals remain continuous and the heavier vertical stroke still separates the triangle from the quad. The caption explains the stroke. No key is needed. | Pass |
| Controls overlap | The closest dots to labels are on the bottom rim. Each dot sits clear of its label. Lines meet only at dots, including the four edges at m12. There are no crossings or loop glyphs. See the gaps below. | Pass |
| Keeps identities and style consistent | **Identity.** The same labels stay on the same vertices. F survives at v1 as in [PATH](subdivide-edges-path.md). **Style.** Both figures use dark dots, a heavy last edge and opaque fills. Modal RGB values here are blue (203, 226, 241) on F and C, violet (225, 217, 239) on A and green (205, 230, 219) on B, matching PATH. | Pass |
| Fits the document | The image spans 358 and 893 CSS px including borders. Both squares fit with room for m12 on the right. On desktop the preceding lines, figure and caption fit together. On the phone a short vertical scroll brings After and the full caption together. | Pass |
| Reads on a phone | At 390 CSS px I could distinguish m12 from m23 and follow both thin edges to m12 without zoom or sideways scrolling. The square sketch and all ordered pairs fit at the left of their text blocks. Scrolling within each block reveals the ends of its notes. | Pass |

Measurements in CSS px use grayscale bounding boxes below 128
for text and dots and below 235 for the divider. Stroke widths
use pixels below 165 near the middle of each edge, with the
diagonal samples divided by √2.

| Measurement | Phone | Desktop |
|---|---:|---:|
| Closest labels, each stage to m23 | 13 | 33 |
| Closest label to dot, v0 and m01 | 8.5 | 21 |
| m12 to dot | 10.5 | 27 |
| m12 to right margin | 19 | 47 |
| After to divider | 9 | 21 |
| Thin m01–m12 | 2.1 | 4.2 |
| Thin m23–m12 | 1.8 | 4.9 |
| Heavy m01–m23 | 3.5 | 8 |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Rim cuts in place before the connects | One undivided face | Centred above the top row of names | Keep |
| v0 | Upper | Start of the cut run | Bottom left corner | Below its dot | Keep |
| m01 | Upper | Cut on v0–v1 | Middle dot on the base | Below it, between v0 and v1 | Keep |
| v1 | Upper | Corner between the first two cut sides | Bottom right corner | Below its dot | Keep |
| m12 | Upper | Cut on the middle side | Only dot between v1 and v2 | To its right | Keep |
| v2 | Upper | Corner between the last two cut sides | Top right corner | Above its dot | Keep |
| m23 | Upper | Cut on v2–v3 | Middle dot on the top edge | Above it, between v3 and v2 | Keep |
| v3 | Upper | Start of the uncut side | Top left corner | Above its dot | Keep |
| After | Lower | Result of all three connects | Four faces below the divider | Centred between the divider and top row of names | Keep |
| v0 | Lower | Lower end of the quad’s uncut side | Bottom left corner | Below its dot | Keep |
| m01 | Lower | Start of the first and last connects | Heavy edge meets the base | Below the junction | Keep |
| v1 | Lower | Corner cut off by the first connect | Bottom right corner | Below its dot | Keep |
| m12 | Lower | Shared end of the two diagonals | Their only meeting point on the right rim | To the right of the junction | Keep |
| v2 | Lower | Corner cut off by the second connect | Top right corner | Above its dot | Keep |
| m23 | Lower | Start of the second connect and end of the last | Heavy edge meets the top rim | Above the junction | Keep |
| v3 | Lower | Upper end of the quad’s uncut side | Top left corner | Above its dot | Keep |

## Scene checks

The packed light scene passed the pair checks. Both topology
snapshots and all eleven embedded source files match disk.
Additional checks covered the three midpoint positions along
the rim, all disks, loop heads and radial entries, the three
edge directions, the single highlight and all 16 text objects.
The WebP matches the PNG pixel for pixel in RGB.

The strict build preserved all 90 code blocks, 32 tables and
prior links. The closed and reclosed screenshots match byte
for byte at each width. On the phone the sketch scrolls 86 CSS
px within its block and the list scrolls 229. Neither the page
nor the image scrolls sideways.

SPDX-License-Identifier: CC0-1.0
