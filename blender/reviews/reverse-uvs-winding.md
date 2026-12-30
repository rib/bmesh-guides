# Reverse UVs §2.1 — winding and the active UV layer

[Guide passage](../../operators/REVERSE_UVS.md#21-contrast-with-reverse-faces) ·
[Light render](../../assets/illustrations/reverse-uvs-winding-light.webp)

Which operation changes the first step from v0 and which changes
the active UV there? Find v0 at the lower left of each quad and
compare the first arrow and letter.

## Scene checks

Blender 5.3.0 verified all 64 objects in RM.108 Reverse UVs
winding. Both panels use the same four vertices and edges. Each
letter’s anchor matches the start of its loop within 0.00001 scene
units. From L0 the upper arrows follow e3, e2, e1, e0 and the lower
arrows follow e0, e1, e2, e3. All 18 text objects match the
inventory. The WebP matches the full light PNG pixel for pixel.

## Visual review

2026-12-30 — Ready. The illustration reviewer checked the
1440 × 1980 WebP, the 780 × 1073 phone export and the built page
in colour and grayscale at 390 × 844 and 1440 × 2100 CSS px.
All twelve checks passed and all 18 labels earned Keep. The
document reviewer confirmed the active UV layer, common input,
both walks and the text diagram’s eight result pairs.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | On the left edge Reverse Faces points up. Its first corner keeps A. Reverse UVs points right along the bottom from the same corner, which now has D. | Pass |
| Preserves the text diagram | The image links to itself. Its alt text describes v0. The italic caption gives the input and both walks. With images hidden, Text diagram reveals the original corner–UV pairs in vertex order. The §2 example, §2.1 table, input pairs and following Reverse Faces link stay visible. | Pass |
| Keeps only needed text | Each operation name identifies a separate result. The four outer names and four inner letters recover the pairings in each view. | Pass |
| Identifies each target | Every vertex name sits outside its corner. Each letter sits inside the two inset sides that meet at the corresponding dot. | Pass |
| Uses spatial information | From v0 the top walk reaches v3 first and the bottom reaches v1 first. The arrow direction reverses on each of the four sides. | Pass |
| Shows correct topology | Reverse Faces follows v0 → v3 → v2 → v1 → v0 and reads A D C B A. Reverse UVs follows v0 → v1 → v2 → v3 → v0 and reads D C B A D. All vertices, edges, loops and the face survive. | Pass |
| Explains displaced geometry | The inset starts line up diagonally inward from the four outer dots. Each arrow follows the adjacent mesh side. | Pass |
| Distinguishes relationships | Each letter names a value on the active UV layer. Filled arrows and smaller dots give the walk. Both readings survive in gray. | Pass |
| Controls overlap | Lower D is closest to the left arrowhead. The four arrows clear the outer sides. The vertical tips stop short of the next dot in both views. No crossings or shared uses. | Pass |
| Keeps identities and style consistent | L0 stays at v0. Vertex positions and labels agree across panels. Both opaque fills sample as RGB 203, 226, 241 on desktop. Both walks use blue shafts and filled heads. | Pass |
| Fits the document | The 358 × 491.5 and 893 × 1227.125 CSS px boxes show both results together above the caption. No text clips. | Pass |
| Reads on a phone | At 390 CSS px the lower D, nearby arrowhead and v0 are legible without zoom. Only the open code block scrolls sideways within the figure. | Pass |

The gaps below are minima in device pixels across colour and
grayscale. For text, expand each tight box at L < 180 until another
dark pixel enters it. Count clear rows or columns between each
arrowhead and the outer edge at L < 150. Use L < 125 to separate
the dark vertical arrow tips and next dots from the faint inset.

| Viewport | Upper letter | Lower letter | Vertex name | Arrow to edge | Vertical tip to dot |
| --- | --- | --- | --- | --- | --- |
| 390 CSS px at 2× | 15 | 14 | 21 | 22 | 36 |
| 1440 CSS px at 1× | 20 | 18 | 26 | 27 | 44 |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Reverse Faces | Upper quad | Operation | First result | Above | Keep |
| v0 | Upper quad | Start | Bottom left dot | Left | Keep |
| v1 | Upper quad | Last | Bottom right dot | Right | Keep |
| v2 | Upper quad | Third | Top right dot | Right | Keep |
| v3 | Upper quad | Second | Top left dot | Left | Keep |
| A | Upper quad | v0 UV | L0 | Above right | Keep |
| B | Upper quad | v1 UV | L1 | Above left | Keep |
| C | Upper quad | v2 UV | L2 | Below left | Keep |
| D | Upper quad | v3 UV | L3 | Below right | Keep |
| Reverse UVs | Lower quad | Operation | Second result | Above | Keep |
| v0 | Lower quad | Start | Bottom left dot | Left | Keep |
| v1 | Lower quad | Second | Bottom right dot | Right | Keep |
| v2 | Lower quad | Third | Top right dot | Right | Keep |
| v3 | Lower quad | Last | Top left dot | Left | Keep |
| D | Lower quad | v0 UV | L0 | Above right | Keep |
| C | Lower quad | v1 UV | L1 | Above left | Keep |
| B | Lower quad | v2 UV | L2 | Below left | Keep |
| A | Lower quad | v3 UV | L3 | Below right | Keep |
