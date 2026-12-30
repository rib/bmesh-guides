# Bevel §8.5.5.5(f.5) — the planar meet between two arcs

[Guide passage](../../operators/bevel/08-05-05-05e-parity-and-profile-variants.md#centreline-seeds) ·
[Light render](../../assets/illustrations/planar-meet-light.webp)

Why does the line through the two boundverts cross E at their
midpoint here? Follow E from v through the ring. Compare the
two spans from the crosses to the ring on this flat fan.

## Scene checks

Blender 5.3.0 verified the 17 objects of RM.105 Bevel planar meet.
The crop contains E from v to w. At each endpoint the disk runs
E → E. The radial cycle is empty. The crop contains no faces or
loops. The crosses lie at (−0.2, 0.3) and (0.2, 0.3) and the ring
at (0, 0.3). These marks and the two spans belong to the measurement
layer. All six text objects agree with the inventory. The lossless
WebP matches the render pixel for pixel.

## Visual review

2026-12-30 — Ready. The illustration reviewer checked the
1440 × 1440 WebP, 780 × 780 phone export and built views at
390 × 844 and 1440 × 2100 CSS px. All twelve checks passed.
All six labels earned Keep. The document reviewer confirmed
the equal offsets, the planar midpoint, the skew rule and the
complete text diagram.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The horizontal pair straddles E. Equal distances from the crosses put the crossing at their midpoint in this plane. | Pass |
| Preserves the text diagram | The linked image, alt text and italic caption precede Text diagram. With images hidden the sketch gives the fan settings, indices, coordinates and two offsets. The caption identifies the unit spoke and retains the skew rule. | Pass |
| Keeps only needed text | The two indices identify the pair, v and E orient the crop and the two values let the reader compare the spans directly. | Pass |
| Identifies each label’s target | Each index sits outside its own cross. The two values sit above separate spans. E sits beside the upper interior, well clear of the top dot. | Pass |
| Uses spatial information | The ring sits 30% up E, on the row of both crosses and halfway between them. See the distances below. | Pass |
| Shows the correct topology | Follow the vertical stroke from the solid v dot through the hollow ring to the upper dot. Only these endpoints are mesh vertices. Each disk returns to E. | Pass |
| Explains displaced geometry | The +Z view shows both offsets in the spoke’s own plane. Each heavy line runs from a cross to the ring without displacement. | Pass |
| Distinguishes different relationships | In gray the narrow spoke passes through the ring. The two heavy horizontal spans end at crosses. No solid dot occurs at the crossing. | Pass |
| Controls overlap | The closest labels are the two values. Both clear their spans by 17 rows on phone and 21 on desktop. Each cross clears the ring by 93 and 117 columns respectively along its span. | Pass |
| Keeps identities and style consistent | The left index is i+1 and the right is i, as in the sketch. As in the preceding proposal figure, solid dots identify mesh vertices, crosses mark boundverts and rings mark constructed points. Heavy teal lines measure distances here. | Pass |
| Fits the document | Both the 358 × 358 and 893 × 893 CSS px boxes show the entire spoke, both crosses and all six names and values. The surrounding explanation of offset symmetry stays visible outside the disclosure. | Pass |
| Reads on a phone | The plus sign, braces and both decimal points remain legible at 390 CSS px without zoom. Only the expanded sketch scrolls sideways. | Pass |

Measure centres of dark pixel bounds at L < 75. Colour and
grayscale give the same device pixel readings. Both crosses
share the ring's row. The midpoint error is zero.

| Viewport | Length of E | Ring above v / expected | Each span / expected |
| --- | --- | --- | --- |
| 390 CSS px at 2× | 587 | 176 / 176.1 | 117 / 117.4 |
| 1440 CSS px at 1× | 735 | 220 / 220.5 | 147 / 147 |

At L < 180 the left name clears its cross by 22 and 27 columns,
the right by 21 and 27. E clears the spoke by 19 and 25 columns.
The lower endpoint clears v by 20 and 26 rows.

## Label inventory

| Text | Location | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| v | Bottom | Fan junction | Lower solid dot | Below | Keep |
| E | Upper interior | Shared spoke | Vertical stroke | Right | Keep |
| B_{i+1} | Left | Boundvert at x = −0.2 | Left cross | Left | Keep |
| B_i | Right | Boundvert at x = 0.2 | Right cross | Right | Keep |
| 0.2 | Left of E | Distance from B_{i+1} | Left span | Centred above | Keep |
| 0.2 | Right of E | Distance from B_i | Right span | Centred above | Keep |
