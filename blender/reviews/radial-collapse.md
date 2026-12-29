# RM.08 Collapse

**Visual verdict — ready.** On 2026-12-29 the illustration reviewer passed
11 checks, marked one N/A and kept all 11 label occurrences. Automated
scene checks are recorded separately.

## Reading task and sizes

In [§8.5, Join Vert, Kill Edge](../../RADIAL_EDGE_STRUCTURE.md#85-join-vert-kill-edge-jvke-edge-collapse),
which edges survive when B merges onto M? Follow the thick wire left
from R. It stops at B before the collapse and reaches M afterward.

The reviewer inspected
[radial-collapse-light.webp](../../assets/illustrations/radial-collapse-light.webp)
at 1440 × 2160, the 780 × 1170 phone copy, all six captures of the built
page at 390 × 844 and 1440 × 1510 CSS px, and the phone artwork in
grayscale.

## Identity audit

M, T, U and R stay fixed. Edges `MT` and `MU` survive unchanged.
The edge `wire` moves from B–R to M–R. B and `MB` disappear.
The collapse splices `BT` and `BU` into `MT` and `MU`. The two closed
boundaries M–B–T–M and M–B–U–M disappear with their six loops
`tM`, `tB`, `tT`, `bM`, `bB` and `bU`. No elements are added.
All three result edges have empty radials. The figure shows no directed
traversal or entry pointer.

## Checklist

| Check | Answer and observation | Result |
| --- | --- | --- |
| Supports the passage | The thick wire extends to M, B’s dot vanishes and only three branches remain. | Pass |
| Preserves the text diagram | The WebP links to itself. Descriptive alt text and one italic caption accompany the image. A closed `<details markdown>` with `<summary>Text diagram</summary>` preserves the original fenced block before §8.6. The ASCII gives both edge sets. The caption identifies the moving wire, both splices, intermediate 2-gons and the effects of all three flags. | Pass |
| Keeps only needed text | State headings distinguish input and result. Repeated endpoints establish continuity. B appears only at the junction that disappears. | Pass |
| Identifies each label’s target | Exterior names align with individual dots. B sits above and just right of its four-edge junction, clear of B–T and B–R. | Pass |
| Uses spatial information | Aligned M, T, U and R show that only the horizontal wire changes endpoints. The empty area between the branches shows the loss of both triangles. | Pass |
| Shows the correct topology | The identity audit accounts for both triangles sharing M–B before. Only M–T, M–U and M–R remain after, without loop marks, entries or fill. | Pass |
| Explains displaced geometry | No inset, projection or exploded geometry. | N/A |
| Distinguishes different relationships | In grayscale the shared side still divides the fills and the thicker wire stands out. At 2× the wire is about 6 device px thick against 4 for M–B. No key. | Pass |
| Controls overlap | At 2× the closest text bounds are U to its dot at about 8 device px, then T at 11. M clears its dot by 15 and R by 19. B clears its junction vertically by about 18. Connections have dots. At B’s former position the line narrows from a 14 px dot to the uniform 6 px wire. No crossings. | Pass |
| Keeps identities and style consistent | **Identity.** The surviving labels align and the gray branches stay in place. **Style.** Opaque blue `#CBE2F1` and lavender `#E1D9EF` match [RM.06](../../assets/illustrations/radial-edge-split-light.webp). Both fills vanish with the faces. The highlight follows `wire` as explained in the caption. | Pass |
| Fits the document | Artwork spans about 891 CSS px on desktop and 356 on the phone. Both panels fit after the operator contract. Open space preserves scale and highlights removed geometry. No clipping. | Pass |
| Reads on a phone | At 390 × 844, B’s junction, U and the uninterrupted wire remain clear without zoom or horizontal scrolling. Even `kill_degenerate_faces` fits the caption. Expanded ASCII alone scrolls within its box. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Input | Isolated heading | Above triangles | Keep |
| T | Before | Upper far vertex | Top dot | Above | Keep |
| M | Before | Merge target | Left junction | Left | Keep |
| B | Before | Removed endpoint | Four-edge junction | Above right, clear of B–T | Keep |
| R | Before | Wire’s fixed end | Rightmost dot | Right | Keep |
| U | Before | Lower far vertex | Bottom dot | Below | Keep |
| After | Lower | Result | Isolated heading | Below divider | Keep |
| T | After | Retained M–T | Upper tip | Above | Keep |
| M | After | Surviving target | Three-wire junction | Left | Keep |
| R | After | Same wire’s fixed end | Rightmost dot | Right | Keep |
| U | After | Retained M–U | Lower tip | Below | Keep |

SPDX-License-Identifier: CC0-1.0
