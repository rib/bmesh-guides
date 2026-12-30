# Smooth Laplacian Vert §6.3 — two rims on one grid

[Guide passage](../../operators/SMOOTH_LAPLACIAN_VERT.md#63-the-boundary-row-and-the-empty-length_sum-guard) ·
[Light render](../../assets/illustrations/laplacian-rims-light.webp)

Which vertices take boundary rows without length weights? Compare
the corners of the unselected face above with the endpoints of the
heavy edges below.

## Scene checks

Blender 5.3.0 verified 178 objects in RM.101 Laplacian rims.
Both panels have the same 20 vertices, 31 edges, 12 faces and
48 loops. Fourteen edges have one radial use each. Only these
edges are heavy in the lower panel. Each of the other seventeen
edges has two uses. The four b vertices are the corners of f11.
Each has four incident edges with two uses apiece. The two
unlettered interior vertices are v31 and v32. All 50 text
objects matched the fixture. The published WebP matches
the rendered PNG pixel for pixel.

## Visual review

2026-12-30 — Ready. The illustration reviewer inspected the
1440 × 2592 WebP, 780 × 1404 phone export and built page at
390 × 844 and 1440 × 2100 CSS px. The document reviewer confirmed
that the caption, alt text, fixture and original diagram agree
with the two boundary rules in §§6.1–6.3.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The four b vertices touch the unselected face. None touch a heavy edge in the lower panel. | Pass |
| Preserves the text diagram | The linked image has descriptive alt text and an italic caption. With images hidden, Text diagram shows the original grid, full key and explanation. Closing restores both views. | Pass |
| Keeps only needed text | Headings separate the two readings. A square identifies each face’s selection. Repeated o and b labels identify the same vertices in both panels. | Pass |
| Identifies each label’s target | Each o lies outside one rim vertex. Each b sits diagonally outward from the hollow cell beside one corner. Each square sits in its own face. | Pass |
| Uses spatial information | The second face from the left in the middle row stays in place. Both panels align its four corners and the two unlettered dots one column farther right. | Pass |
| Shows the correct topology | The fourteen heavy edges close around the grid. Each b has four thin incident edges. Seventeen thin edges remain in the lower panel, including all four sides of f11. No vertex, edge, face or loop changes. See walks below. | Pass |
| Explains displaced geometry | The two grids use the same positions and view without insets or offsets. | N/A |
| Distinguishes different relationships | Eleven filled squares and one hollow square remain distinct in gray. The opening spans 21 device columns on the phone and 28 on desktop. Heavy strokes connect only o vertices. | Pass |
| Controls overlap | The b labels at v11 and v21 clear the horizontal edges immediately above by 10 device rows on the phone and 13 on desktop in colour and gray at L < 200 in both panels. The gap is 11 in the phone export and 22 at full size. Dots mark all joins. | Pass |
| Keeps identities and style consistent | The same vertices retain their class in both views. The opaque face tints match throughout, blue near RGB 203/226/241, violet 225/217/239 and mint 205/230/219. | Pass |
| Fits the document | The 358 × 643 and 893 × 1606 CSS px image boxes retain every outer label. The caption explains why the four b vertices receive no length weights. | Pass |
| Reads on a phone | The b stems and hollow square remain legible without zoom at 390 CSS px. Only the expanded text diagram needs internal horizontal scrolling. | Pass |

From the upper left, trace the heavy rim clockwise through
v03 → v13 → v23 → v33 → v43 → v42 → v41 → v40 → v30 → v20 →
v10 → v00 → v01 → v02 → v03. The unselected face f11 follows
v11 → v21 → v22 → v12 → v11. Its edges stay thin.

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Selected faces | Upper | Selection | Grid | Centred above | Keep |
| o | Upper | Outer boundary | v03 | Left | Keep |
| o | Upper | Outer boundary | v13 | Above | Keep |
| o | Upper | Outer boundary | v23 | Above | Keep |
| o | Upper | Outer boundary | v33 | Above | Keep |
| o | Upper | Outer boundary | v43 | Right | Keep |
| o | Upper | Outer boundary | v42 | Right | Keep |
| o | Upper | Outer boundary | v41 | Right | Keep |
| o | Upper | Outer boundary | v40 | Right | Keep |
| o | Upper | Outer boundary | v30 | Below | Keep |
| o | Upper | Outer boundary | v20 | Below | Keep |
| o | Upper | Outer boundary | v10 | Below | Keep |
| o | Upper | Outer boundary | v00 | Left | Keep |
| o | Upper | Outer boundary | v01 | Left | Keep |
| o | Upper | Outer boundary | v02 | Left | Keep |
| b | Upper | Corner of f11 | v11 | Below left | Keep |
| b | Upper | Corner of f11 | v21 | Below right | Keep |
| b | Upper | Corner of f11 | v22 | Above right | Keep |
| b | Upper | Corner of f11 | v12 | Above left | Keep |
| ■ | Upper | Selected face | f02 | Centred | Keep |
| ■ | Upper | Selected face | f12 | Centred | Keep |
| ■ | Upper | Selected face | f22 | Centred | Keep |
| ■ | Upper | Selected face | f32 | Centred | Keep |
| ■ | Upper | Selected face | f01 | Centred | Keep |
| □ | Upper | Unselected face | f11 | Centred | Keep |
| ■ | Upper | Selected face | f21 | Centred | Keep |
| ■ | Upper | Selected face | f31 | Centred | Keep |
| ■ | Upper | Selected face | f00 | Centred | Keep |
| ■ | Upper | Selected face | f10 | Centred | Keep |
| ■ | Upper | Selected face | f20 | Centred | Keep |
| ■ | Upper | Selected face | f30 | Centred | Keep |
| Outer edges | Lower | Weight sources | Grid | Centred above | Keep |
| o | Lower | Weight endpoint | v03 | Left | Keep |
| o | Lower | Weight endpoint | v13 | Above | Keep |
| o | Lower | Weight endpoint | v23 | Above | Keep |
| o | Lower | Weight endpoint | v33 | Above | Keep |
| o | Lower | Weight endpoint | v43 | Right | Keep |
| o | Lower | Weight endpoint | v42 | Right | Keep |
| o | Lower | Weight endpoint | v41 | Right | Keep |
| o | Lower | Weight endpoint | v40 | Right | Keep |
| o | Lower | Weight endpoint | v30 | Below | Keep |
| o | Lower | Weight endpoint | v20 | Below | Keep |
| o | Lower | Weight endpoint | v10 | Below | Keep |
| o | Lower | Weight endpoint | v00 | Left | Keep |
| o | Lower | Weight endpoint | v01 | Left | Keep |
| o | Lower | Weight endpoint | v02 | Left | Keep |
| b | Lower | Empty length sum | v11 | Below left | Keep |
| b | Lower | Empty length sum | v21 | Below right | Keep |
| b | Lower | Empty length sum | v22 | Above right | Keep |
| b | Lower | Empty length sum | v12 | Above left | Keep |
