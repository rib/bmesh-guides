# RM.76 Subdivide Edges PATH

## Reading task

Which cuts does PATH join first at two cuts per edge in
[Subdivide Edges §9.5.3.6](../../operators/SUBDIVIDE_EDGES.md#9536-two-adjacent-edge-quad-innervert-path-and-fan)?
Start with p1–q2 between the quads. Trace p2–q1 beside v1,
then the heavy v0–v2 beside the large triangle. Count four
faces from v1 to v3.

Review covered the [light WebP](../../assets/illustrations/subdivide-edges-path-light.webp)
at 1440 × 2880 px, the 780 px preview and the built page at
390 × 844 and 1440 × 2100 CSS px. At each width I checked
colour, grayscale and the text diagram with images hidden.

## Identity audit

Both panels look from +Z with +Y up. Before, F starts at L0.
The eight loops L0 through L7 follow r0 through r7 around
v0 → p1 → p2 → v1 → q1 → q2 → v2 → v3 → v0.
Each loop stays its edge’s sole radial use. All eight vertices
keep their positions and disk anchors. Three face splits add
three edges, three faces and six loops. Nothing is removed.

The [first loop rules](../../RADIAL_EDGE_STRUCTURE.md#83-split-face-make-edge-sfme)
give the following heads. L0 precedes p1 and moves to A on the
first split, leaving F at L1. L1 precedes p2 and moves to B on
the second split, leaving F at L2. The last split starts at
A’s head v0. A keeps L0 and C starts one corner before v0.

| Face | Head | Counterclockwise walk |
|---|---|---|
| F | L2 | p2 → v1 → q1 → p2 |
| A | L0 | v0 → p1 → q2 → v2 → v0 |
| B | L1 | p1 → p2 → q1 → q2 → p1 |
| C | L7 | v3 → v0 → v2 → v3 |

Each new edge starts its radial walk in stored order.
The second split moves q2p1 from F to B without reattaching it.
The explicit entry on s1 keeps the walk starting on A even
though B comes later in the fixture. The image shows incidence
alone. The loop names below give each use’s start and end.

| Edge | Stored ends | Radial walk | Faces |
|---|---|---|---|
| s1 | p1–q2 | p1q2 → q2p1 → p1q2 | A → B → A |
| s2 | p2–q1 | p2q1 → q1p2 → p2q1 | B → F → B |
| s3 | v0–v2 | v0v2 → v2v0 → v0v2 | C → A → C |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The middle diagonal joins p1 to q2. The shorter one joins p2 to q1 next to v1. The heavy stroke singles out the last edge, v0–v2. The lead-in gives this order. | Pass |
| Preserves the text diagram | The self-linked image names all three pairs in its alt text. The italic caption identifies the heavy stroke and the two quads. With images hidden the lead-in gives the order and Text diagram reveals only the original PATH sketch. The eight names, three unbroken diagonals and four regions agree. INNERVERT, FAN and Counts stay outside. | Pass |
| Keeps only needed text | The stages distinguish the cut rim from the completed split. The p and q indices pair the cuts. The corner labels locate both triangles and the last diagonal. No title, legend or face names repeat the prose. | Pass |
| Identifies each label's target | Each p sits below its own dot and each q to its right. The four corner names sit above or below their own dots, clear of all strokes. Each stage names one square. | Pass |
| Uses spatial information | Starting at v1 and moving toward v3 crosses the short edge, the edge between the two quads, then the long edge. The fixed rim makes it clear that each diagonal has only two endpoints. | Pass |
| Shows the correct topology | One eight-sided face becomes triangle F, quad B, quad A and triangle C in that spatial order. All eight dots lie on the rim. The eleven edges account for every step of the four walks above. | Pass |
| Explains displaced geometry | The squares use the same coordinates and scale. There are no insets or displaced elements. | N/A |
| Distinguishes different relationships | Although the tints nearly merge in grayscale, each thin diagonal still spans the full distance between its two cuts. Only the last edge is darker and thicker. | Pass |
| Controls overlap | The upper p descenders come closest to the divider. All dots and labels are separate. Each diagonal meets the rim only at its endpoint dots. There are no crossings or loop arrows. See the gaps below. | Pass |
| Keeps identities and style consistent | **Identity.** The rim matches [FAN](subdivide-edges-fan.md) and [INNERVERT](subdivide-edges-innervert.md). F survives at v1 here. **Style.** The three views share opaque fills with modal RGB (203, 226, 241), (225, 217, 239) and (205, 230, 219). Here F and C share blue, A is violet and B green. The captions assign the heavy stroke to FAN’s quad, INNERVERT’s chain and PATH’s last edge. | Pass |
| Fits the document | The figure spans 358 and 893 CSS px including borders. The open upper square shows the single face before the connects. The lead-in, both panels and the caption fit together on desktop. On the phone a short vertical scroll shows After and the complete caption together. | Pass |
| Reads on a phone | At 390 CSS px p2 and q1 clearly mark the two ends of the shortest diagonal. Its thinner stroke remains continuous. All 18 labels and the opened sketch fit without zoom or horizontal scrolling. | Pass |

Gaps in CSS px use the full bounding boxes of grayscale pixels
below 128 for labels and dots, and a threshold of 235 for the
divider. The diagonal widths are perpendicular to the stroke,
estimated from one vertical sample below 165 near each midpoint.

| Measurement | Phone | Desktop |
|---|---:|---:|
| Upper p1 and p2 to divider | 6.5 | 16 |
| Closest label and dot, v0 and p2 | 8.5 | 21 |
| Closest labels, upper p2 and After | 16.8 | 41.6 |
| q1 and q2 to their dots | 13 | 31 |
| Thin p2–q1 | 2.1 | 4.9 |
| Heavy v0–v2 | 3.2 | 8.5 |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Stage after rim cuts | One face | Centred above square | Keep |
| v0 | Upper | Start of first run | Left end of base | Below | Keep |
| p1 | Upper | First cut from v0 | Left cut on base | Below | Keep |
| p2 | Upper | Cut nearest v1 on base | Right cut on base | Below | Keep |
| v1 | Upper | Shared corner | Right end of base | Below | Keep |
| q1 | Upper | First cut from v1 | Lower cut on right | Right | Keep |
| q2 | Upper | Cut nearest v2 | Upper cut on right | Right | Keep |
| v2 | Upper | End of second run | Top right corner | Above | Keep |
| v3 | Upper | Far corner | Top left corner | Above | Keep |
| After | Lower | Stage after three connects | Four faces | Centred below divider | Keep |
| v0 | Lower | Start of last diagonal | Left end of base | Below | Keep |
| p1 | Lower | Start of first diagonal | Left cut on base | Below | Keep |
| p2 | Lower | Start of second diagonal | Right cut on base | Below | Keep |
| v1 | Lower | Corner of small triangle | Right end of base | Below | Keep |
| q1 | Lower | End of second diagonal | Lower cut on right | Right | Keep |
| q2 | Lower | End of first diagonal | Upper cut on right | Right | Keep |
| v2 | Lower | End of last diagonal | Top right corner | Above | Keep |
| v3 | Lower | Corner of large triangle | Top left corner | Above | Keep |

## Scene checks

The packed light scene passed the pair checks. Both topology
snapshots and all eleven embedded sources match disk. Additional
checks covered the disk cycles, face heads, eight rim loops and
entries, three radial pairs, parallel directions, single highlight
and 18 text objects. The PNG and WebP match pixel for pixel in RGB.
The strict build preserved the 90 code blocks, 32 tables and all
prior links. Closing the sketch restored the original capture
byte for byte at both widths.

SPDX-License-Identifier: CC0-1.0
