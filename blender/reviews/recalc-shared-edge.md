# RM.66 Recalculate Face Normals

## Reading task

Which face reverses its use of edge 1–2 in
[Recalculate Face Normals §4.3](../../operators/RECALC_FACE_NORMALS.md#43-worked-propagation)?
Find the two starts near vertex 1 in Before. In After, follow
the right arrow down from its new start near 2. The left arrow
keeps its original direction.

The [light WebP](../../assets/illustrations/recalc-shared-edge-light.webp)
and the PNG measure 1440 × 2160. The preview is 780 px wide.
Built pages at 390 × 844 and 1440 × 2100 CSS px show both stages
in colour and grayscale. With the image hidden, open and close
Text diagram. The phone captures include both ends of the trace.

## Identity audit

Both faces are in the input. The unit squares have centres
(−1.5, 0.5, 0) and (−0.5, 0.5, 0). With the factor 1/2 in §5.1,
the component centroid is (−0.5, 0.25, 0). Vertex 3 is farthest
at squared distance 2.8125. Its direction from the centroid
lies in the plane z = 0. The dot product with the corner normal
is zero, so A seeds the flood without flipping. Both initial
uses of 1–2 start at 1, so the flood reverses B.

| Panel | Face | From head through return | Loops in order | Outgoing edges |
|---|---|---|---|---|
| Both | A | 0 → 1 → 2 → 3 → 0 | A0, A1, A2, A3 | 01, 12, 23, 30 |
| Before | B | 1 → 2 → 5 → 4 → 1 | B1, B2, B5, B4 | 12, 25, 54, 41 |
| After | B | 1 → 4 → 5 → 2 → 1 | B1, B4, B5, B2 | 41, 54, 25, 12 |

All six vertices, seven edges, two faces and eight loops
survive. At vertices 0 to 5 the disk anchors stay 01, 01,
12, 23, 54 and 25 respectively. A0 and B1 remain the face
heads. Each B loop keeps its vertex and takes the edge of
its former predecessor. The radial entry stays on B on all
four of its edges.

| Edge | Radial from entry before | Radial from entry after |
|---|---|---|
| 12 | B1 → A1 → B1 | B2 → A1 → B2 |
| 25 | B2 → B2 | B5 → B5 |
| 54 | B5 → B5 | B4 → B4 |
| 41 | B4 → B4 | B1 → B1 |

The remaining three boundary edges 01, 23 and 30 keep their
single loops A0, A2 and A3. Each returns to itself.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Compare the two upward arrows above with the opposed arrows below. Only B’s start moves from the lower end to the upper end. | Pass |
| Preserves the text diagram | The linked image, alt text and italic caption precede the disclosure. The original trace records both full cycles in each state. The paragraph on the consistent pair stays visible. | Pass |
| Keeps only needed text | Two stage names distinguish the views. Vertex numbers match the worked cycles. The face letters identify the arrows’ owners. | Pass |
| Identifies each label's target | Each number sits directly beyond its dot. A and B sit inside their own inset boundaries. All text clears the marks without leaders. | Pass |
| Uses spatial information | The two thin perimeters run on opposite sides of a single shared stroke. The right perimeter reverses around the same four corners. | Pass |
| Shows the correct topology | The two quads retain their heads and share only 1–2. The upper pair highlights A1 and B1. The lower pair highlights A1 and B2. The tables give the complete walks. | Pass |
| Explains displaced geometry | Each small dot sits at the inset corner nearest its mesh vertex. The caption links the dots to the solid arrows. Faint chevrons continue each face walk. | Pass |
| Distinguishes different relationships | In grayscale the larger points join mesh edges. Each arrow leaves a smaller dot and has a filled tip. The caption explains the separate inset paths. | Pass |
| Controls overlap | At grayscale threshold 128 the closest label, 0, clears its dot by 7.5 CSS px on the phone and 18 on desktop. Each arrowhead clears the shared stroke by 14.5 and 36 respectively. Start dots leave at least 18 and 46. No strokes cross. | Pass |
| Keeps identities and style consistent | **Identity.** Both face letters and all six vertex numbers stay in place. **Style.** The opaque blue and lilac fills, inset dots and solid arrows follow [RM.58](edgenet-fill-winding.md). Sampled RGB values for A are (203, 226, 241) within one level and for B (225, 217, 239) in both panels. | Pass |
| Fits the document | At 358 and 893 CSS px including the border, both views fit with room for 1 above the divider and 2 below the headings. The figure follows the two-quad description. | Pass |
| Reads on a phone | The faint right chevrons and the small start near 2 remain visible at 390 CSS px. The whole figure fits without zoom or horizontal scrolling. The original trace scrolls inside its code block. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies equal starts | Names the upper pair | Above 2 | Keep |
| 0 | Upper | Starts A’s cycle | Left end of 01 | Below lower left dot | Keep |
| 1 | Upper | Starts both uses | Shared lower vertex | Below middle dot | Keep |
| 2 | Upper | Ends both uses | Shared upper vertex | Above middle dot | Keep |
| 3 | Upper | Ends A’s listed corners | Left end of 23 | Above upper left dot | Keep |
| 4 | Upper | Closes B back to 1 | Right end of 41 | Below lower right dot | Keep |
| 5 | Upper | Follows 2 on B | Right end of 25 | Above upper right dot | Keep |
| A | Upper | Names the seed | Owns left arrow | Centre of left square | Keep |
| B | Upper | Names the neighbour | Owns right arrow | Centre of right square | Keep |
| After | Lower | Identifies opposite starts | Names the lower pair | Below divider, above 2 | Keep |
| 0 | Lower | Retains A’s head | Left end of 01 | Below lower left dot | Keep |
| 1 | Lower | Starts A’s use and ends B’s | Shared lower vertex | Below middle dot | Keep |
| 2 | Lower | Ends A’s use and starts B’s | Shared upper vertex | Above middle dot | Keep |
| 3 | Lower | Returns to 0 on A | Left end of 23 | Above upper left dot | Keep |
| 4 | Lower | Now follows 1 on B | Right end of 41 | Below lower right dot | Keep |
| 5 | Lower | Now leads to 2 on B | Right end of 25 | Above upper right dot | Keep |
| A | Lower | Identifies the unchanged face | Owns upward arrow | Centre of left square | Keep |
| B | Lower | Identifies the reversed face | Owns downward arrow | Centre of right square | Keep |

## Automated checks

The packed light scene matches the fixture and all eleven source
snapshots match disk. The check covered all eighteen labels, the
four arrows, fixed positions, face heads, loop identities, disk
anchors and radial entries. PNG and WebP match pixel for pixel.
The built article preserves the five code blocks, table and links.

## Verdict

**Pass.** The illustration-reviewer passed all twelve checks,
confirmed the measured gaps and kept all eighteen labels.
The doc-reviewer approved the figure, fixture, alt text,
caption and unchanged trace. Both verified the face cycles,
the two retained heads and all four changes of radial entry
on B. All eleven captures preserve the reading task across
the two widths.
