# Subdivide Edges §5.1 — two joins from one midpoint

[Guide passage](../../operators/SUBDIVIDE_EDGES.md#51-quad-one-edge-cut) ·
[Light render](../../assets/illustrations/subdivide-edges-one-edge-light.webp)

Which triangle keeps f? From m01 trace the heavy edges first
to v3 and then to v2. The triangle on the right keeps m01–v1.

## Scene checks

Blender 5.3.0 verified the 44 objects of RM.110 Subdivide Edges
one edge. The five rim loops keep their vertices, edges and radial
entries. The two new edges have opposite uses. Each radial entry
starts at m01. The four face label anchors match their positions
exactly. The top label uses the four original corners to centre f
in the rectangle. Each lower label uses the three corners of its
triangle. The upper f and lower f3 have the same ID f and material.

## Visual review

2026-12-30 — Ready. The illustration reviewer checked the
1440 × 2160 WebP, 780 × 1170 preview and the built passage at
390 × 844 and 1440 × 2100 CSS px in colour and grayscale.
Eleven checks passed and one was N/A. All 16 labels earned Keep.
The document reviewer confirmed the isolated quad, join order,
three boundaries and surviving face.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | On this isolated quad, f3 lies between m01–v2 and v1. The caption identifies it as the surviving f. | Pass |
| Preserves the text diagram | The self-link names the two joins and f3 in its alt text. The italic caption gives the setting and order. With images hidden the sketch and following definitions supply all three boundaries. | Pass |
| Keeps only needed text | The headings identify the two stages. Five vertex names in each keep the rim aligned. The four face labels identify the input and three results. | Pass |
| Identifies each target | Corner names lie outside their dots, m01 below the middle dot. The four face labels lie well inside their regions. | Pass |
| Uses spatial information | The bottom middle dot stays halfway from v0 to v1. Only the lower view joins it to both upper corners. | Pass |
| Shows correct topology | The rim follows v0 → m01 → v1 → v2 → v3 → v0. From their heads f1 follows v0 → m01 → v3 → v0, f2 follows v3 → m01 → v2 → v3 and f3 follows m01 → v1 → v2 → m01. Two joins add two edges, two faces and four loops. Nothing is removed. | Pass |
| Explains displaced geometry | The geometry stays fixed. No displacement or inset. | N/A |
| Distinguishes relationships | Both heavy joins remain distinct from the thin rim in gray. Only the bottom middle dot belongs to both joins. | Pass |
| Controls overlap | f3 is the closest face label to a diagonal. The joins meet at m01 and diverge to the upper corners without crossing. Each has one stroke and two uses. | Pass |
| Keeps identities and style consistent | f and f3 have the same opaque blue fill. On desktop both sample as RGB 203/226/241, f1 as 224/216/238 and f2 as 205/230/218. Rim dots and labels stay fixed. | Pass |
| Fits the document | Both panels and the caption fit the viewport. The image boxes measure 358 × 536 and 893 × 1338.5 CSS px. | Pass |
| Reads on a phone | The m01 digits clear the midpoint and divider. The narrow f1 and adjacent join stay distinct at 390 CSS px. Only the expanded sketch needs sideways scrolling. | Pass |

For each label, expand its tight box at luminance below 180 and
count the clear pixels before another dark pixel enters. The last
column counts open pixels between the joins at 515/585 of the
image height. Values are minima across colour and grayscale,
in device pixels.

| Viewport | Vertex | f1 | f2 | f3 | Between joins |
| --- | --- | --- | --- | --- | --- |
| 390 CSS px at 2× | 16 | 31 | 75 | 25 | 64 |
| 1440 CSS px at 1× | 20 | 39 | 95 | 32 | 83 |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Rim split | Input | Above | Keep |
| v0 | Upper | First corner | Bottom left dot | Below | Keep |
| m01 | Upper | Midpoint | Bottom middle dot | Below | Keep |
| v1 | Upper | Other end of cut side | Bottom right dot | Below | Keep |
| v2 | Upper | Second target | Top right dot | Above | Keep |
| v3 | Upper | First target | Top left dot | Above | Keep |
| f | Upper | Parent | Five corners | Centre | Keep |
| After | Lower | Two joins | Result | Above | Keep |
| v0 | Lower | Corner of f1 | Bottom left dot | Below | Keep |
| m01 | Lower | Shared endpoint | Bottom middle dot | Below | Keep |
| v1 | Lower | Corner of f3 | Bottom right dot | Below | Keep |
| v2 | Lower | End of second join | Top right dot | Above | Keep |
| v3 | Lower | End of first join | Top left dot | Above | Keep |
| f1 | Lower | First new triangle | Triangle at v0 | Left of first join | Keep |
| f2 | Lower | Second new triangle | Triangle against v2–v3 | Between joins | Keep |
| f3 | Lower | Surviving face f | Triangle at v1 | Right of second join | Keep |
