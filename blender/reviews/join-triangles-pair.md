# RM.64 Join Triangles pair

## Reading task

Which edge and faces disappear in the
[Join Triangles introduction](../../operators/JOIN_TRIANGLES.md)?
Find the heavy diagonal e from 0 to 2 between t0 and t1. Follow
the same four outer edges around the new quad below.

The [light WebP](../../assets/illustrations/join-triangles-pair-light.webp)
and PNG measure 1440 × 2880. The phone preview is 780 px wide.
The built page captures show colour and grayscale at 390 × 844
and 1440 × 2100 CSS px. With the image hidden, the captures show
Text diagram closed and open, including the right end of the
sketch on the phone.

## Identity audit

Both squares keep 0 at bottom left, 1 at bottom right, 2 at top
right and 3 at top left. Attach 01, 12, 23 and 30 in order before
adding e. The disk anchors at 0, 1, 2 and 3 remain 01, 01, 12
and 23. Only 0 and 2 lose an incident edge.

| Panel | Face | From head through return | Loops in order | Opaque fill, sampled RGB |
|---|---|---|---|---|
| Before | t0 | 0 → 2 → 3 → 0 | A0, A2, A3 | 202, 225, 240 |
| Before | t1 | 0 → 1 → 2 → 0 | B0, B1, B2 | 225, 217, 239 |
| After | quad | 0 → 1 → 2 → 3 → 0 | Q0, Q1, Q2, Q3 | 205, 230, 219 |

At e, t1 attaches last. The radial walk goes from B2 (2 → 0)
to A0 (0 → 2) and back to B2. The join takes t1 first (§5.4).
Its head B0 uses the boundary edge 0–1. The new quad starts
there and follows the same winding
([Radial edge structure §9](../../RADIAL_EDGE_STRUCTURE.md#9-composing-higher-level-operations)).
On 01, 12, 23 and 30, the sole radial entries change from
B0, B1, A2 and A3 to Q0, Q1, Q2 and Q3. Each returns to itself.
The join removes e, both triangles and all six input loops.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy edge crosses the upper square from 0 to 2. The lower square encloses a single new face. | Pass |
| Preserves the text diagram | The self-link has alt text and an italic caption. Text diagram encloses the unchanged sketch. The caption and sketch give both face names, the shared edge and the perimeter with the image hidden. | Pass |
| Keeps only needed text | Two headings separate stages, eight numbers match corners, three face labels show the replacement and e names the edge that disappears. | Pass |
| Identifies each label's target | Each number sits directly outside its dot. The face names lie at their centroids and e sits beside the middle of the diagonal, clear of t1. | Pass |
| Uses spatial information | The upper square splits along a rising diagonal. Align the two pairs of opposite corners to see that the square below keeps its entire boundary. | Pass |
| Shows the correct topology | The input faces traverse e in opposite directions. The output follows 0 → 1 → 2 → 3 → 0 with four new loops. All four vertices and perimeter edges survive. | Pass |
| Explains displaced geometry | Both panels use the same view from +Z and show the actual positions. No element moves or projects onto a separate diagram. | N/A |
| Distinguishes different relationships | In grayscale the two triangle tints look alike. The heavier, darker diagonal and face names distinguish the two regions. Below, only the perimeter remains. | Pass |
| Controls overlap | At grayscale threshold 128 the nearest label to a mesh mark is 0 in both views. It clears its dot by 11 CSS px on the phone and 27 on desktop. The gap from e to its stroke measures 13.4 and 33.2 respectively. All junctions have dots. | Pass |
| Keeps identities and style consistent | Identity. The four numbers and dots keep their relative positions. The three distinct face IDs receive different fills. Style. The opaque blue, violet and green tints, dots and heavy ink match RM.63. Here the caption identifies the diagonal. | Pass |
| Fits the document | The figure spans 358 and 893 CSS px including the border. Both headings and all eight outer labels fit. The retopology paragraph remains outside the disclosure. | Pass |
| Reads on a phone | The smallest label e is about 12 CSS px tall beside the diagonal. Both panels fit without zooming or scrolling sideways. The original sketch scrolls inside its code block. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Marks the input | Applies to the split square | Above the top edge | Keep |
| 0 | Upper | Identifies the lower end of e | Beside the three-edge junction | Left of bottom left dot | Keep |
| 1 | Upper | Names the apex of t1 | Beside the two outer edges of t1 | Right of bottom right dot | Keep |
| 2 | Upper | Identifies the upper end of e | Beside the three-edge junction | Right of top right dot | Keep |
| 3 | Upper | Names the apex of t0 | Beside the two outer edges of t0 | Left of top left dot | Keep |
| t0 | Upper | Identifies the triangle at 3 | Above the diagonal | Inside the upper left triangle | Keep |
| t1 | Upper | Identifies the triangle at 1 | Below the diagonal and e label | Inside the lower right triangle | Keep |
| e | Upper | Names the edge removed | Closest stroke is the shared diagonal | Just below and right of its midpoint | Keep |
| After | Lower | Marks the result | Applies to the intact square | Below divider, above top edge | Keep |
| 0 | Lower | Locates the new face head | Same dot as the lower end of e above | Left of bottom left dot | Keep |
| 1 | Lower | Gives the next corner | Marks the end of the first side | Right of bottom right dot | Keep |
| 2 | Lower | Locates the other former endpoint | The right and top sides meet here | Right of top right dot | Keep |
| 3 | Lower | Completes the walk back to 0 | Top and left sides meet here | Left of top left dot | Keep |
| quad | Lower | Names the new face | Sole face inside the four edges | Centre of square | Keep |

## Automated checks

The packed light scene matches the fixture and all eleven source
snapshots match disk. The scene check covered the fourteen text
objects, the single heavy edge, the matching points, the disk
anchors, the radial entries and the three face cycles. The PNG
and WebP match pixel for pixel. The built article retains all
18 code blocks, four tables and earlier links.

## Verdict

**Pass.** The illustration-reviewer passed all eleven applicable
checks and kept all fourteen labels. Displaced geometry does
not apply. The doc-reviewer confirmed that the WebP matches the
render, fixture, alt text, caption and unchanged sketch. Both
verified the radial walk on e, the new quad's cycle and the four
sole perimeter entries. All eleven page captures preserve the
reading task at both widths.
