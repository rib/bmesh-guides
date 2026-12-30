# RM.92 Wireframe window

## Reading task

How do two vertices at each old corner frame one open window in
[Wireframe §2](../../operators/WIREFRAME.md#2-the-structural-picture)?
Compare the filled square above with the heavy inset square below.
From each inset corner follow both solid spokes to the shell dots.

Both reviewers found the figure ready. The visual review covered
the 1440 × 2880 light render, the [lossless WebP](../../assets/illustrations/wireframe-window-light.webp),
the 780 × 1560 preview and the built page in colour, grayscale
and with images hidden. The phone viewport was 390 × 844 CSS px
at 2× and the desktop viewport 1440 × 2100 CSS px at 1×.

## Checklist

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The heavy square frames empty space where the face used to be. Two dots at each hub supply the corners of the two quads on each side. | Pass |
| Preserves the text diagram | The image links to itself. The alt text names the eight quads and the italic caption explains the marks. With images hidden, Text diagram opens just the paired sketch, arrow and notes on the original vertices and face. The explanation of the superposed shells and the section through a strut stay visible. | Pass |
| Keeps only needed text | The headings give the order of the sketch’s arrow. The indices match the original corners to four h pairs and four single i vertices. | Pass |
| Identifies each label's target | Each numeral sits next to one dot. The h labels sit beside the rings and the i labels inside the corresponding corners. No label touches a mark or needs a leader. | Pass |
| Uses spatial information | At the same scale and XY positions as the original corners, the four rings locate one shell outline. The displaced dots trace the second. The two solid spokes diverge at each inset corner. | Pass |
| Shows the correct topology | All original elements disappear. Four inset and eight shell vertices bound four heavy edges, eight shell edges and eight spokes. Two quads use each heavy edge in opposite directions. There are no caps, edges between partners, loop glyphs or entry pointers. | Pass |
| Explains displaced geometry | Each + dot stays centred in its ring. Dashes lead from each inward − dot back to its projection at the same ring. The caption assigns this shift to the drawing alone. | Pass |
| Distinguishes different relationships | The caption distinguishes heavy inset edges, solid spokes, dots, rings and dashes. Even the paler rear diagonals can be followed in grayscale. | Pass |
| Controls overlap | The four + spokes cross vertical − edges without dots. Only solid dots join edges. The closest label h0 clears the ring at both widths. The dashes clear both solid strokes beside each ring. | Pass |
| Keeps identities and style consistent | Identity. The clockwise indices retain the same positions. Every h and i denotes new geometry. Style. The dark dots, heavy inset and blue, violet and green faces match RM.83. Here opacity 0.4 exposes the rear strokes. The rings and dashes match RM.91. The links run straight because no edge joins the partners. | Pass |
| Fits the document | The pair fills the column below the hollow-window paragraph at 358 × 714 and 893 × 1784 CSS px including borders. Both panels fit without clipping. | Pass |
| Reads on a phone | The narrow i1, short dashes at h0 and faint diagonal through the crossing remain legible without zoom or sideways scrolling. Both sketches and their arrow fit together. The trailing notes scroll 168 CSS px within the text block. | Pass |

The input face samples at RGB (233, 241, 248). In the lower panel
the exposed top strip measures (233, 243, 240) and its overlap
(230, 233, 240). The centre of the window matches the background
at (250, 251, 253). The faces in RM.83 are opaque.

## Closed walks

The inset outline follows i0 → i1 → i2 → i3 → i0. The shell
outlines follow pos0 → pos1 → pos2 → pos3 → pos0 and
neg0 → neg1 → neg2 → neg3 → neg0. The following walks start at
each face head in creation order.

| Panel | Face | Boundary through return |
| --- | --- | --- |
| Before | source | 0 → 1 → 2 → 3 → 0 |
| After | minus0 | i0 → i1 → neg1 → neg0 → i0 |
| After | plus0 | i1 → i0 → pos0 → pos1 → i1 |
| After | minus1 | i1 → i2 → neg2 → neg1 → i1 |
| After | plus1 | i2 → i1 → pos1 → pos2 → i2 |
| After | minus2 | i2 → i3 → neg3 → neg2 → i2 |
| After | plus2 | i3 → i2 → pos2 → pos3 → i3 |
| After | minus3 | i3 → i0 → neg0 → neg3 → i3 |
| After | plus3 | i0 → i3 → pos3 → pos0 → i0 |

## Label inventory

Gaps in CSS px give the distance from the text bounds to the
nearest mesh or correspondence mark on phone and desktop.

| Text | Panel | Value | Clarity | Position | Phone | Desktop | Decision |
| --- | --- | --- | --- | --- | ---: | ---: | --- |
| Before | Upper | Input stage | Filled square | Centred above top edge | 33.54 | 83.94 | Keep |
| 0 | Upper | Face start | Top left dot | Left of dot | 19.49 | 48.78 | Keep |
| 1 | Upper | First side end | Top right dot | Right of dot | 23.61 | 59.08 | Keep |
| 2 | Upper | Second side end | Bottom right dot | Right of dot | 19.59 | 49.02 | Keep |
| 3 | Upper | Return to 0 | Bottom left dot | Left of dot | 20.59 | 51.54 | Keep |
| After | Lower | Replacement stage | Open frame | Centred below divider, above top edge | 33.54 | 83.94 | Keep |
| h0 | Lower | pos0 and neg0 | Top left ring | Left of ring | 8.45 | 21.15 | Keep |
| h1 | Lower | pos1 and neg1 | Top right ring | Right of ring | 9.19 | 23.01 | Keep |
| h2 | Lower | pos2 and neg2 | Bottom right ring | Right of ring | 9.19 | 23.01 | Keep |
| h3 | Lower | pos3 and neg3 | Bottom left ring | Left of ring | 9.55 | 23.90 | Keep |
| i0 | Lower | Both spokes to h0 | Top left inset dot | Below and right | 9.02 | 22.58 | Keep |
| i1 | Lower | Both spokes to h1 | Top right inset dot | Below and left | 9.24 | 23.12 | Keep |
| i2 | Lower | Both spokes to h2 | Bottom right inset dot | Above and left | 11.20 | 28.02 | Keep |
| i3 | Lower | Both spokes to h3 | Bottom left inset dot | Above and right | 10.98 | 27.49 | Keep |

## Other clearances

The divider gap uses visible ink in the grayscale captures.
The remaining gaps use projected geometry in CSS px.

| Gap | Phone | Desktop |
| --- | ---: | ---: |
| Divider to After | 8.5 | 22 |
| + dot to inside of ring | 3.28 | 8.21 |
| Dash to horizontal edge at ring | 1.27 | 3.18 |
| Dash to diagonal spoke at ring | 1.35 | 3.38 |
| Crossing centre to inset dot perimeter | 18.66 | 46.69 |

## Scene checks

The packed asset contains 94 scenes. All eleven embedded sources
match disk. The RM.92 scene matches its fixture and the nine
walks above. The result has 12 vertices, 20 edges, eight quads
and four shell pairs. The source normal points along −Z, placing
each − vertex at z = 1.05 and each + vertex at z = −1.05.

## Page checks

The PNG and WebP pixels agree in RGB. The paired sketch and
surrounding text match the original guide. With images hidden,
reclosing Text diagram restores the closed capture byte for
byte at both widths.

SPDX-License-Identifier: CC0-1.0
