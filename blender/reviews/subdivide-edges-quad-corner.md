# RM.78 Subdivide Edges quad corner

## Reading task

Which two faces share the new edge in
[Subdivide Edges §5.2.1](../../operators/SUBDIVIDE_EDGES.md#521-adjacent-edges-straight_cut-the-default-implementable)?
Start at the bottom midpoint m01 and trace the heavy edge to m12.
The short way around the rim between them passes through v1.
The long way passes through v2, v3 and v0.

I checked the [light WebP](../../assets/illustrations/subdivide-edges-quad-corner-light.webp)
at 1440 × 2880 px, the 780 px preview and the built page at
390 × 844 and 1440 × 2100 CSS px. I inspected colour and grayscale
at each width, then hid the images to check the text diagram.

## Identity audit

The upper view starts after the two edge splits. The six loops
L0 to L5 use r0 to r5 in order. Each vertex keeps its position
and disk anchor. Each rim edge keeps the same loop as its sole
radial entry. The face split adds s1, face A and two loops.
Nothing is removed.

| View | Face | Loops from head | Boundary through return |
|---|---|---|---|
| Before | F | L0, L1, L2, L3, L4, L5 | v0 → m01 → v1 → m12 → v2 → v3 → v0 |
| After | F | L1, L2, m12m01 | m01 → v1 → m12 → m01 |
| After | A | L0, m01m12, L3, L4, L5 | v0 → m01 → m12 → v2 → v3 → v0 |

The [strip](../../operators/SUBDIVIDE_EDGES.md#71-the-generic-two-edge-strip)
pairs L1 with L3, so F keeps the two edges through v1.
The former head L0 immediately precedes L1. Under the
[first loop rules](../../RADIAL_EDGE_STRUCTURE.md#83-split-face-make-edge-sfme)
L0 heads A and L1 heads F. The triangle uses s1 from m12 to m01.
The pentagon attaches last, giving s1 the radial walk
m01m12 → m12m01 → m01m12 (A → F → A). The drawing shows
their common side once. The fixture records both uses.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The only heavy stroke joins the two midpoints below. Follow it to find the triangle at v1 and the pentagon on the v3 side. | Pass |
| Preserves the text diagram | The self-linked image names both midpoints and STRAIGHT_CUT in its alt text. The italic caption identifies the faces. Text diagram opens just the original sketch. With images hidden the setup gives the full rim, Surgery gives the chord and the two bullets give both rings. The counts remain visible. | Pass |
| Keeps only needed text | Before and After distinguish the two stages. Repeating the six vertex names lets a reader trace either ring directly against the text. There are no edge names, titles or notes. | Pass |
| Identifies each label's target | Each corner name aligns vertically with one dot. m01 sits halfway between the lower names. Only m12 sits on the right at mid-height. The stage labels sit above their squares. | Pass |
| Uses spatial information | Looking from +Z with +Y up keeps the two flat corners fixed. Two short rim edges meet at v1. The longer return route includes both uncut sides. | Pass |
| Shows the correct topology | All six dots lie on the rim. One diagonal closes both rings traced above. Its ends have three incident edges each. There is no interior dot or second chord. | Pass |
| Explains displaced geometry | Both panels use the same scale with no inset, projection guides or exploded parts. | N/A |
| Distinguishes different relationships | In grayscale the fills look alike. The heavy stroke remains darker and wider than the thin rim. I could follow either boundary through its return using the dots. The caption explains the stroke and there is no key. | Pass |
| Controls overlap | The tightest gaps are below v0 and m01. Each digit clears the dot. The chord meets the rim only at dots, with no crossing or loop arrows. See measured gaps below. | Pass |
| Keeps identities and style consistent | **Identity.** The six labels stay fixed. The triangle at v1 keeps F as in [RM.77](subdivide-edges-midpoint-triangle.md). **Style.** Both use opaque blue for F and violet for A, with modal RGB (203, 226, 241) and (225, 217, 239). Both use dark dots and a heavy final edge. Here m01–m12 is the sole cut across the face. RM.77 highlights m01–m23 instead, as its caption explains. | Pass |
| Fits the document | The image spans 358 and 893 CSS px with borders. The right margin clears m12 in each view. The desktop viewport holds the end of Surgery, both panels and the caption. A short vertical scroll on the phone shows After with the entire caption. | Pass |
| Reads on a phone | At 390 CSS px the small digits of m01 and m12 remain distinct. The thin line from v1 up to m12 is continuous. Both panels fit without zoom or sideways scrolling. | Pass |

I measured gaps in CSS px on the grayscale page captures. Bounding
boxes use values below 128 for dots and text and below 235 for the
divider. For line widths I counted pixels below 165 halfway along
each edge, correcting the vertical sample across s1 by dividing by √2.

| Measurement | Phone | Desktop |
|---|---:|---:|
| Closest labels, upper m01 to After | 22.5 | 55 |
| Closest labels to dots, v0 and m01 | 8.5 | 21 |
| m12 to dot | 10.5 | 27 |
| m12 to right margin | 19 | 47 |
| After to divider | 9 | 21 |
| Thin left rim | 2 | 5 |
| Heavy m01–m12 | 3.5 | 8.5 |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Stage after the two rim cuts | Single blue face | Centred above both top names | Keep |
| v0 | Upper | Start of the rim walk | Bottom left corner | Below its dot | Keep |
| m01 | Upper | First cut on the rim | Only flat corner on the base | Below the middle dot | Keep |
| v1 | Upper | Corner shared by the cut sides | Bottom right corner | Below its dot | Keep |
| m12 | Upper | Second cut on the rim | Only flat corner on the right | Beside its dot, halfway up | Keep |
| v2 | Upper | End of the second cut side | Top right corner | Above its dot | Keep |
| v3 | Upper | Corner opposite v1 | Top left corner | Above its dot | Keep |
| After | Lower | Result of the face split | Two regions below the divider | Centred above both top names | Keep |
| v0 | Lower | Start of the pentagon walk | Left end of the short base of the pentagon | Below the left dot | Keep |
| m01 | Lower | First endpoint of the chord | Only junction on the base | Below the middle dot | Keep |
| v1 | Lower | Corner in the triangle alone | Right angle below the chord | Below the right dot | Keep |
| m12 | Lower | Second endpoint of the chord | Only junction on the right side | To the right of the dot at the same height | Keep |
| v2 | Lower | Next corner of the pentagon | Top of the right side | Above the right dot | Keep |
| v3 | Lower | Pentagon corner opposite v1 | Meeting of the two uncut edges | Above the left dot | Keep |

## Scene checks

The isolated pair passed scene verification with 44 objects.
In the packed light asset the pair checks passed and both topology
snapshots matched the fixture. Checks covered the 14 text objects,
two exact midpoints, disk walks, face heads, radial entries, s1
direction and sole highlight. The final counts are six vertices,
seven edges, two faces and eight loops. All eleven packed sources
matched disk. The WebP and PNG have identical RGB pixels.

The strict build preserved all 90 code blocks, 32 tables and
previous links. Closed and reclosed captures match byte for byte
at both widths. On the phone the sketch scrolls 34 CSS px within
its block and the setup loop order scrolls 61. Both fit on desktop.
Neither the page nor the figure scrolls sideways.

SPDX-License-Identifier: CC0-1.0
