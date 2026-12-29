# RM.13 Bevel chamfer winding

**Ready for the guide.** On 2026-12-29 the illustration reviewer
passed all 12 checks and kept all 14 labels. The document reviewer
confirmed that the phone image and text agree on all 14 labels
and that the text alone accounts for all three walks.

## Reading task and sizes

Which way does each face cross the shared chamfer in
[Bevel §6.1](../../operators/bevel/06-00-restitching-incident-faces.md#61-the-interior-closed-fan-case)?
In the lower panel, the arrow above the dark horizontal edge points
right and the arrow below points left.

The reviewer inspected 11 views of the light figure. These included
[the WebP](../../assets/illustrations/bevel-chamfer-winding-light.webp)
and its PNG at 1440 × 2880, a 780 × 1560 phone PNG and eight captures
of the built page. At both 390 × 844 CSS px (2×) and 1440 × 2100 CSS px
(1×), the captures show the figure in color and grayscale, the caption
and the expanded diagram. The reference was
[RM.12 Bevel adjacent corners](bevel-adjacent-corners.md).

## Walks and identities

| View | Fixture face | Corners | Loops |
|---|---|---|---|
| Before | `f_i` | `prev → v → next → prev` | `L0 → L1 → L2 → L0` |
| After | `rebuilt` | `prev → r_(i+1) → r_i → next → prev` | `L9 → L10 → L11 → L12 → L9` |
| After | `cap` | `r_i → r_(i+1) → r_(i+2) → r_i` | `L13 → L14 → L15 → L13` |

The outer triangle keeps its vertices and edges. The three spokes
`e_i`, `e_(i+1)` and `e_(i+2)` keep their IDs and end at the corresponding
new ring vertices, each 1.6 units from the former junction. The cut
removes `v`, the three triangles and their nine loops. The three
rebuilt quads and triangular cap have 15 new loops. Each new edge
(`chamfer`, `chamferLeft`, `chamferRight`) belongs to one quad and the cap.

## Checklist

| Check | Evidence | Result |
|---|---|---|
| Supports the passage | The two filled arrows straddle a single edge. The upper face crosses in descending ring order and the cap in ascending order. | Pass |
| Preserves the text diagram | The image links to itself. Descriptive alt text and an italic caption precede the collapsed `<details markdown>` with `<summary>Text diagram</summary>`. With the image hidden, §6.1 and the unchanged 675-byte fenced block identify both spokes and the replacement pair. The caption supplies the outer closing edge and the cap’s return via the third vertex. | Pass |
| Keeps only needed text | The state headings distinguish the two meshes. Repeated names fix the outer corners and identify the face to trace. The two spoke names, v, the ring indices and cap identify the change and both users of the chamfer. | Pass |
| Identifies each label's target | The spoke names sit below their respective diagonals, clear of the endpoints. Each ring name sits beside its own dot. All text clears the outlines and inset strokes. No leaders are needed. | Pass |
| Uses spatial information | The outer triangle stays fixed. The three spokes that met at v now stop at three different corners of the cap. The two uses of its top edge are visible together. | Pass |
| Shows the correct topology | L0 enters v on e_(i+1) and L1 leaves on e_i. L10 starts at r_(i+1) and L13 at r_i on the same chamfer. All three walks above close. No spoke reaches v after the cut. No entry pointer is shown. | Pass |
| Explains displaced geometry | Each inset follows its face just inside the edges. The bold dot corresponds to the corner where the outgoing arrow starts. The caption explains the inset arrows. | Pass |
| Distinguishes different relationships | In grayscale the dark mesh edges and vertex dots remain separate from the thin inset perimeters. Open chevrons continue the walks beyond the bold dots and filled heads. | Pass |
| Controls overlap | At 2× on the phone, using gray levels below 210/255 for strokes, L13 clears the chamfer by six rows (3 CSS px) and L10 by seven. At least 30 rows separate the two strokes, including the edge. The closing parenthesis of the left ring label clears its dot by about 4 CSS px. No strokes cross. | Pass |
| Keeps identities and style consistent | **Identity** — prev and next stay fixed. The lower f_i labels the rebuilt quad. **Style** — dots, arrows and chevrons match RM.12. Both f_i fills use opaque blue `#CBE2F1`. The cap uses `#E1D9EF` and the muted sides use `#E8EEF4`. | Pass |
| Fits the document | The artwork occupies 356 × 712 and 891 × 1782 CSS px below the paragraph that gives the replacement order. The labels and both outer triangles fit without clipping. | Pass |
| Reads on a phone | At 390 CSS px the two ring indices remain distinct and the thin cap chevrons can be followed through the return in grayscale. No zoom or sideways scroll is needed. Only the expanded ASCII scrolls within its code block. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies the input | Separate from corner names | Centered above the mesh | Keep |
| prev | Before | Start of the incoming use | Left outer dot | Above the dot | Keep |
| next | Before | End of the outgoing use | Right outer dot | Above the dot | Keep |
| f_i | Before | Face whose corner is cut | Blue triangle | Inside its inset | Keep |
| e_(i+1) | Before | Spoke entering v in this walk | Left diagonal | Below its interior, clear of both ends | Keep |
| e_i | Before | Spoke leaving v | Right diagonal | Below its interior, clear of both ends | Keep |
| v | Before | Vertex to remove | Three-spoke junction | Just below and right of the junction | Keep |
| After | Lower | Identifies the result | Separate from corner names | Centered below the divider | Keep |
| prev | After | Same start on the shortened spoke | Left outer dot | Above the dot | Keep |
| next | After | Same end on the shortened spoke | Right outer dot | Above the dot | Keep |
| f_i | After | Rebuilt face to trace | Blue quad | Inside its inset above the rightward arrow | Keep |
| r_(i+1) | After | Start of L10 | Left chamfer endpoint | Below and left of its dot | Keep |
| r_i | After | Start of L13 | Right chamfer endpoint | Below and right of its dot | Keep |
| cap | After | Second face using the chamfer | Lavender triangle | Below the leftward arrow and above the return chevrons | Keep |

## Automated checks

The WebP and PNG differed at zero pixels. Verification passed all 15
saved scenes, including 69 objects in RM.13. The 11 embedded source
snapshots matched disk and all 22 topology tests passed.

SPDX-License-Identifier: CC0-1.0
