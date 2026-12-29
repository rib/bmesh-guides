# RM.80 Subdivide Edges triangle corner

## Reading task

Which four sides bound the quad across the cut from v1 in
[Subdivide Edges §6.2](../../operators/SUBDIVIDE_EDGES.md#62-triangle-two-edges-cut)?
Start at v0, follow the base to m01 and take the heavy edge to
m12. Turn up the right side to v2. The unbroken left side leads
back to v0.

I checked the [light WebP](../../assets/illustrations/subdivide-edges-tri-corner-light.webp)
at 1440 × 2880 px and the 780 px preview. On the built page
I checked colour, grayscale and the text alone at 390 × 844 and
1440 × 2100 CSS px.

## Identity audit

Before shows the single face after the two rim splits. Each
loop L0 through L4 starts at the corresponding vertex in the
first row and uses the corresponding edge r0 through r4.

| Stage | Face | Loops from head | Boundary through return |
|---|---|---|---|
| Before | F | L0, L1, L2, L3, L4 | v0 → m01 → v1 → m12 → v2 → v0 |
| After | F | L1, L2, m12m01 | m01 → v1 → m12 → m01 |
| After | A | L0, m01m12, L3, L4 | v0 → m01 → m12 → v2 → v0 |

The [two-edge strip](../../operators/SUBDIVIDE_EDGES.md#71-the-generic-two-edge-strip)
pairs L1 at m01 with L3 at m12. F retains the path through v1.
L0 immediately precedes L1, so the [face split](../../RADIAL_EDGE_STRUCTURE.md#83-split-face-make-edge-sfme)
leaves L0 at the head of the new quad A and L1 at the head of F.
The only other additions are s1 and its two loops. A uses s1
from m01 to m12 and F uses it in reverse. A attaches last, so
the radial walk is m01m12 → m12m01 → m01m12 (A → F → A).
The drawing shows the common side once. Nothing is removed.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy edge draws the eye from the base to the right slope. It closes a small triangle around v1 and leaves four sides above and to the left. | Pass |
| Preserves the text diagram | The self-link opens the WebP. Its alt text names m01, m12 and their cut. The italic caption identifies the uncut fourth side. With images hidden the loop listing, Surgery and both face descriptions give the three walks above. Text diagram opens just the original paired sketch, including f on the single face. The explanation of v2–v0 and the counts stay visible. | Pass |
| Keeps only needed text | The stage names distinguish the rim split from the later face split. Each view needs all five names to trace the rings against §6.2. The single face above needs no name to distinguish it. No title or notes interrupt the walk. | Pass |
| Identifies each label's target | The base names align under separate dots. v2 sits alone over the apex, below the stage name. Only m12 sits beside the right slope. All twelve text bounds clear the mesh, each other and the divider. | Pass |
| Uses spatial information | In the +Z view the two flat corners stay put. The new edge runs parallel to the uncut left side. Both belong to the quad. | Pass |
| Shows the correct topology | Both midpoints have two incident edges above and three below. Only v1 lies in the small triangle apart from its two shared vertices. The left side has no m20. No interior dot or second chord interrupts either walk. | Pass |
| Explains displaced geometry | The aligned views share one scale. There is no inset, exploded part or displaced element. | N/A |
| Distinguishes different relationships | The two fills look alike in grayscale. The wider, darker cut still separates the two rings. Thin rim strokes continue to the junctions. The caption explains the heavy stroke and there is no key. | Pass |
| Controls overlap | The tightest gaps are under the base dots. Even the closest digit stays clear. The cut meets the rim only at two dots. There are no crossings or overlapping loop arrows. Measurements follow. | Pass |
| Keeps identities and style consistent | **Identity.** Each name stays with its dot, and F remains at v1 as in [RM.78](subdivide-edges-quad-corner.md). **Style.** Both figures use opaque blue for F and violet for A, with modal RGB (203, 226, 241) and (225, 217, 239). Both mark the sole chord with a heavy stroke between dark dots. Neither uses arrows or a projection. | Pass |
| Fits the document | The framed image spans 358 and 893 CSS px. Both panels fit at once, with room for m12 beside the slope. Desktop shows the end of Surgery and the caption together with the image. Scrolling down on the phone brings After and the full caption into view together. | Pass |
| Reads on a phone | At 390 CSS px I could distinguish the digits of m01 and m12, follow the two thin sections of the right slope and trace the cut to each dot without zoom or sideways scrolling. | Pass |

I measured the grayscale captures in CSS px. I used pixels below
128 for label and dot bounds and below 235 for the divider.
For the two parallel strokes I counted pixels below 165 along
a horizontal line through each midpoint and multiplied by 2/√5
to get the width perpendicular to the stroke.

| Measurement | Phone | Desktop |
|---|---:|---:|
| Closest label pair, each stage name to v2 | 13 | 33 |
| Closest labels to dots, v0 and m01 | 8.5 | 21 |
| v1 to dot | 9 | 21 |
| m12 to dot | 10.5 | 26 |
| After to divider | 9 | 21 |
| Thin v2–v0 | 1.8 | 4.5 |
| Heavy m01–m12 | 3.6 | 8.0 |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Stage with both rim splits complete | Only view with one face | Centred over v2 | Keep |
| v0 | Upper | Start of the five-corner walk | Left end of the base | Below left dot | Keep |
| m01 | Upper | First flat corner | Only dot between the base ends | Below middle dot | Keep |
| v1 | Upper | Shared corner of the cut sides | Right end of the base | Below right dot | Keep |
| m12 | Upper | Second flat corner | Sole dot halfway up the right side | Right of dot | Keep |
| v2 | Upper | Start of the uncut side | Sole apex | Above top dot | Keep |
| After | Lower | Stage with the new chord | Only view with two faces | Between divider and v2 | Keep |
| v0 | Lower | Start of the quad walk | Meeting of the base and the uncut side | Below left dot | Keep |
| m01 | Lower | Lower end of the chord | Sole junction on the base | Below middle dot | Keep |
| v1 | Lower | Corner in the triangle alone | Rightmost point beyond the cut | Below right dot | Keep |
| m12 | Lower | Upper end of the chord | Sole junction on the slope | Right of dot | Keep |
| v2 | Lower | Turn onto the fourth side | Apex of the quad | Above top dot | Keep |

## Scene checks

The isolated scene passed verification with 38 objects. Checks on
the packed light scene matched the two snapshots, all 12 text
objects, both exact midpoints and the common scale with RM.78.
The disk anchors in rim order stay r0, r0, r1, r2, r3. Each rim
edge retains its sole loop as radial entry. Both face heads,
the radial on s1 and the sole highlight on s1 passed. The result
has five vertices, six edges, two faces and seven loops. All
eleven source snapshots match disk. The PNG and WebP agree
pixel for pixel in RGB.

The strict build preserved the 90 code blocks, 32 tables and
previous links. The closed and reclosed captures match byte for
byte at both widths. On the phone the setup listing scrolls
17 CSS px and the paired sketch 109 CSS px within their blocks.
Both ends were checked. Neither the page nor the image scrolls
sideways. Both text blocks fit on desktop.

SPDX-License-Identifier: CC0-1.0
