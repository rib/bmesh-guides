# RM.79 Subdivide Edges strip cuts

## Reading task

Which cuts produce the five fragments at N = 2 in
[Subdivide Edges §9.5.3.4](../../operators/SUBDIVIDE_EDGES.md#9534-three-edge-quad)?
Before and After refer to the strip pass. Trace the two heavy
diagonals around v1 and v2 above. Find them again below and count
the quads from the uncut left edge toward b1–b2.

I inspected the [light WebP](../../assets/illustrations/subdivide-edges-strip-cuts-light.webp)
at 1440 × 2880 px, its 780 px preview and the built page at
390 × 844 and 1440 × 2100 CSS px. I checked both widths in colour
and grayscale and opened and reclosed the sketch with images hidden.

## Identity audit

The ten rim edges r0 through r9 follow v0 → a1 → a2 → v1 →
b1 → b2 → v2 → c1 → c2 → v3 → v0. Each keeps its sole loop
L0 through L9 respectively. The corners retain their disk anchors.
Each interior cut adds one edge, two loops and one face.
No element disappears.

| View | Face | Loops from head | Boundary through return |
|---|---|---|---|
| Both | F | b1a2, L2, L3 | b1 → a2 → v1 → b1 |
| Before | A | L0, L1, a2b1, L4, b2c1, L7, L8, L9 | v0 → a1 → a2 → b1 → b2 → c1 → c2 → v3 → v0 |
| Both | B | c1b2, L5, L6 | c1 → b2 → v2 → c1 |
| After | C | L0, a1c2, L8, L9 | v0 → a1 → c2 → v3 → v0 |
| After | D | L1, a2c1, L7, c2a1 | a1 → a2 → c1 → c2 → a1 |
| After | A | a2b1, L4, b2c1, c1a2 | a2 → b1 → b2 → c1 → a2 |

The [face split](../../RADIAL_EDGE_STRUCTURE.md#83-split-face-make-edge-sfme)
from a2 to b1 leaves the original face F at v1 and moves L0
to A. The split from c1 to b2 leaves L0 on A and creates B.
At the first strip cut L0 immediately precedes the corner at
a1. L0 moves to C and L1 heads A. At the next cut L1 precedes
the corner at a2. L1 moves to D and a2b1 heads A.

| Edge | Radial walk from entry | Faces |
|---|---|---|
| s1 | a2b1 → b1a2 → a2b1 | A → F → A |
| s2 | c1b2 → b2c1 → c1b2 | B → A → B |
| s3 | a1c2 → c2a1 → a1c2 | C → D → C |
| s4 | a2c1 → c1a2 → a2c1 | D → A → D |

The last split transfers c2a1 from A to D without changing its
radial links. The fixture sets the entry of s3 explicitly to
a1c2 on C because D comes last in face creation order.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy diagonals above end at the two b dots. Below, the two heavy verticals divide the octagon into three quads while both corner triangles stay in place. | Pass |
| Preserves the text diagram | The self-linked image names the four ordered pairs in its alt text. The italic caption identifies the heavy edges by pass. Text diagram contains just the original sketch, both pass lines and the count. With images hidden the N = 2 paragraph gives the pairs and the fragment table gives all five boundaries. | Pass |
| Keeps only needed text | The stage names distinguish the two sides of the strip pass. All ten vertex names in each view let the reader follow the corresponding rim and cuts without looking back at the other panel. No extra keys or titles appear. | Pass |
| Identifies each label's target | Each top or bottom name aligns with a single dot. Only b1 and b2 sit on the right and each has a distinct height. Each stage name sits above its own row of four names. | Pass |
| Uses spatial information | With +Y up, a1 and c2 share a column, as do a2 and c1. Starting from v0–v3 and crossing those columns in order leads to the quad between the triangles. | Pass |
| Shows the correct topology | In the rings above, a1 and c2 start as flat corners of the octagon. Both gain a third edge. At a2 and c1 the fourth edge connects the two dots directly. No interior cut reaches a v corner. | Pass |
| Explains displaced geometry | Both views are flat unit squares at one scale. Nothing is displaced or shown in an inset. | N/A |
| Distinguishes different relationships | The fills look similar in grayscale. Stroke weight still separates the two passes. Below, the thin diagonals and b1–b2 close the right quad against the second heavy vertical. The caption explains the weights. There is no key. | Pass |
| Controls overlap | The vertical at a2 and the diagonal to b1 diverge at the same dot, as do their counterparts at c1. No lines cross. The drawing shows each shared edge once without loop glyphs. The tightest label gaps are below. | Pass |
| Keeps identities and style consistent | **Identity.** All rim names stay in place. As in [RM.78](subdivide-edges-quad-corner.md), F remains the triangle at v1 after its corner cut. **Style.** Both scenes use opaque blue F and violet A, dark dots and the same line weights. Here each panel highlights its own pass as the caption explains. Tint samples follow below. | Pass |
| Fits the document | Both views fit inside 358 and 893 CSS px including borders. The space on the right holds b1 and b2 clear of the frame. On desktop the caption and disclosure fit below the whole figure. On the phone a vertical scroll brings the caption beside the lower view. | Pass |
| Reads on a phone | The small digits of c1 and c2 stay distinct below the stage names. I could trace the thin diagonals back to b1 and b2 without zooming or scrolling the image sideways. | Pass |

The modal RGB values inside F and A match RM.78 at (203, 226, 241)
and (225, 217, 239). B stays green (205, 230, 219). C repeats the
blue and D repeats the violet. The heavy a2–c1 separates the two
violet quads even in grayscale. All fills are opaque.

I measured these gaps and stroke widths in CSS px on the grayscale
captures. I used bounding boxes below gray level 128 for letters
and dots and 235 for the divider. For widths I counted pixels below
165 at the middle of each stroke and divided vertical samples across
the diagonals by √2.

| Measurement | Phone | Desktop |
|---|---:|---:|
| Closest labels, each stage name to c1 | 13.5 | 34 |
| Closest dots to labels, v0 and a2 in both views | 8.5 | 21 |
| b1 and b2 to their dots | 12.5 | 32 |
| b2 to right margin | 36.5 | 92 |
| Divider to After | 9 | 21 |
| Thin left rim | 2 | 5 |
| Diagonals above | 3.5 | 8.5 |
| Diagonals below | 2.1 | 4.2–5 |
| Strip cuts below | 3.5–4 | 8–9 |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Result of pass 1 | Square with two diagonals only | Centred above the top row | Keep |
| v0 | Upper | Start of the rim | Foot of uncut side | Below left corner | Keep |
| a1 | Upper | First bottom cut | Flat corner between v0 and a2 | Below second dot from left | Keep |
| a2 | Upper | Start of first diagonal | Junction beside v1 | Below third dot from left | Keep |
| v1 | Upper | Corner of first triangle | Right angle below b1 | Below right corner | Keep |
| b1 | Upper | End of first diagonal | Lower junction on right | Right of lower b dot | Keep |
| b2 | Upper | End of second diagonal | Upper junction on right | Right of upper b dot | Keep |
| v2 | Upper | Corner of second triangle | Right angle above b2 | Above right corner | Keep |
| c1 | Upper | Start of second diagonal | Junction beside v2 | Above second dot from right | Keep |
| c2 | Upper | Last cut in rim order | Flat corner between c1 and v3 | Above second dot from left | Keep |
| v3 | Upper | End of uncut side | Top left corner of octagon | Above left corner | Keep |
| After | Lower | Result of pass 2 | Square with two verticals | Centred below divider and above top row | Keep |
| v0 | Lower | Start of left quad | Foot of uncut side | Below left corner | Keep |
| a1 | Lower | Start of first strip cut | Foot of left vertical cut | Below second dot from left | Keep |
| a2 | Lower | Start of second strip cut | Foot of right cut where diagonal meets it | Below third dot from left | Keep |
| v1 | Lower | Surviving first corner | Triangle below thin diagonal | Below right corner | Keep |
| b1 | Lower | Lower end of right quad's short side | End of rising diagonal | Right of lower b dot | Keep |
| b2 | Lower | Upper end of that side | End of descending diagonal | Right of upper b dot | Keep |
| v2 | Lower | Surviving second corner | Triangle above thin diagonal | Above right corner | Keep |
| c1 | Lower | End of second strip cut | Four edges meet above a2 | Above second dot from right | Keep |
| c2 | Lower | End of first strip cut | Three edges meet above a1 | Above second dot from left | Keep |
| v3 | Lower | Return to v0 on left quad | Top of uncut side | Above left corner | Keep |

## Scene checks

The isolated pair passed verification with 78 objects. In the packed
light asset the pair checks passed, both snapshots matched the fixture
and the eleven source texts matched disk. Checks covered the six points
at thirds, 22 text objects, disk walks, face heads, radial entries,
chord directions and highlights. Vertex, edge, face and loop counts
are 10, 12, 3 and 14 above and 10, 14, 5 and 18 below. The rendered
PNG and WebP match pixel for pixel in RGB.

The strict site build preserved all 90 code blocks, 32 tables and
previous links. Closed and reclosed captures match byte for byte at
both widths. The sketch scrolls 63 CSS px within its block on the
phone. It fits on desktop. Neither page scrolls sideways.

SPDX-License-Identifier: CC0-1.0
