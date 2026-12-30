# Triangle Fill §3.3 — opposite windings from vertex 0

[Guide passage](../../operators/TRIANGLE_FILL.md#33-which-side-the-fill-faces) ·
[Light render](../../assets/illustrations/triangle-fill-winding-light.webp)

Why does the first step from 0 follow e0 on the square and e3 on
the rectangle? Compare the two edge lengths, then trace each
dissolved outline back to 0 from the +Z view.

## Scene checks

Blender 5.3.0 verified the 60 objects of `RM.99 Triangle Fill winding`
in the saved light pair. In both panels the edges attach in order
e0, e1, e2, e3. The disk at 0 starts at e0 and visits e3 before
returning to e0. Each boundary edge has one radial use. The square
uses e0 → e1 → e2 → e3 → e0 and the rectangle uses
e3 → e2 → e1 → e0 → e3. Each face has four highlighted loops.
Both headings, eight vertex labels and four edge labels matched
the fixture. The WebP matches the rendered PNG pixel for pixel.

## Visual review

2026-12-30 — Ready. The illustration reviewer checked the 1440 × 1920
WebP, the 780 × 1040 phone export and the built page in colour and
grayscale at 390 × 844 and 1440 × 2100 CSS px. All twelve checks passed.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | Both walks start at 0. The square’s first arrow points right along e0 after a tie. The rectangle’s points up along the shorter e3. | Pass |
| Preserves the text diagram | The self-link, alt text and italic caption precede the collapsed Text diagram. With images hidden both annotated sketches retain the edge order, cross products and signs. | Pass |
| Keeps only needed text | The headings identify separate fills. Four numbers per panel let the reader trace the return. The two edge names identify the lengths compared at the seed. | Pass |
| Identifies each label’s target | The corner numbers sit beside individual outer dots. The edge labels lie outside the midpoints, clear of the endpoints. | Pass |
| Uses spatial information | Both left sides align and keep the same length. The lower bottom edge spans twice the width. | Pass |
| Shows the correct topology | Each independent fill has four vertices, four boundary edges, one face and no diagonal. The walks below trace all four loops of each face. | Pass |
| Explains displaced geometry | Each of the eight small inset starts pairs with the larger outer dot at its corner. The caption names the inset arrows. | Pass |
| Distinguishes different relationships | Triangular heads show the outgoing side from each inset start. All eight arrows remain distinct from the outer edges in gray. | Pass |
| Controls overlap | The divider clears the lower heading by 16 device rows on the phone and 20 on desktop. No strokes cross. See measurements below. | Pass |
| Keeps identities and style consistent | Both views keep 0 at lower left, e0 below and e3 left. Both faces have the same opaque pale blue tint, approximately RGB 203/226/241, with matching dots and arrowheads. | Pass |
| Fits the document | The 358 × 477 and 893 × 1190 CSS px image boxes retain both outlines. Blank space beside the square preserves the common scale. The caption explains the first steps. | Pass |
| Reads on a phone | The lower 1, both e3 labels and every inset start read at 390 CSS px without zoom or sideways page scrolling. | Pass |

Both disks at 0 follow e0 → e3 → e0. Read the outlines from the
seed at 0, viewed from +Z.

| Fill | Vertices | Outgoing edges | Loops | Facing |
| --- | --- | --- | --- | --- |
| Unit square | 0 → 1 → 2 → 3 → 0 | e0 → e1 → e2 → e3 → e0 | L0 → L1 → L2 → L3 → L0 | +Z |
| 2 × 1 rectangle | 0 → 3 → 2 → 1 → 0 | e3 → e2 → e1 → e0 → e3 | L0 → L3 → L2 → L1 → L0 | −Z |

At L < 240 in colour and gray, both e0 labels clear their rims
by 20 device rows at phone width and 26 on desktop. The divider
gaps above use the same threshold. At L < 200 the arrowhead on
the square’s left side clears its rim by 15 and 20 columns in
colour and 16 and 20 columns in gray, respectively.

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Unit square | Upper | Equal lengths | Square | Centred above | Keep |
| 0 | Upper | Seed and return | Lower left dot | Left | Keep |
| 1 | Upper | First step | Lower right dot | Right | Keep |
| 2 | Upper | Second step | Upper right dot | Right | Keep |
| 3 | Upper | Last step before return | Upper left dot | Left | Keep |
| e0 | Upper | First in tie | Bottom edge | Below midpoint | Keep |
| e3 | Upper | Equal length | Left edge | Left of midpoint | Keep |
| 2 × 1 rectangle | Lower | Unequal lengths | Rectangle | Centred above | Keep |
| 0 | Lower | Seed and return | Lower left dot | Left | Keep |
| 3 | Lower | First step | Upper left dot | Left | Keep |
| 2 | Lower | Second step | Upper right dot | Right | Keep |
| 1 | Lower | Last step before return | Lower right dot | Right | Keep |
| e0 | Lower | Longer side | Bottom edge | Below midpoint | Keep |
| e3 | Lower | Shorter side taken first | Left edge | Left of midpoint | Keep |
