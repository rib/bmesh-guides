# Bevel §8.5.5.5(f.5) — two centreline proposals

[Guide passage](../../operators/bevel/08-05-05-05e-parity-and-profile-variants.md#centreline-seeds) ·
[Light render](../../assets/illustrations/parallel-seeds-light.webp)

Which parallel through B_i supplies each centreline? Follow the
dashes left to CL_i on the out edge and down to CL_{i-1} on the
in edge. Both rings mark proposals. Arbitration follows later.

## Scene checks

Blender 5.3.0 verified 36 objects in RM.104 Bevel parallel seeds.
The crop contains edges in (v to A) and out (v to C). Its disk at
v runs in → out → in. Each far endpoint has a singleton disk.
The crop has no faces and both radials are empty. The cross and
both rings belong to the measurement layer. The saved positions,
six labels and intact edges match the fixture. The WebP matches
the rendered pixels.

## Visual review

2026-12-30 — Ready. The illustration reviewer inspected the
1440 × 1440 WebP, 780 × 780 export and the built page at
390 × 844 and 1440 × 2100 CSS px.
All twelve checks passed and all six labels earned Keep. The
document reviewer confirmed the signed test, proposal indices
and preserved formulas in case 3.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | Starting at the cross, the two dashed segments reach different rings. Neither ring has priority. | Pass |
| Preserves the text diagram | The self-linked image, alt text and italic caption precede Text diagram. With images hidden, the caption gives the coordinates and the disclosure reveals the original AFTER and BEFORE formulas. The foot paragraph stays outside. | Pass |
| Keeps only needed text | The junction, two edge names, boundvert and both centreline indices are the six references needed to apply the formulas. | Pass |
| Identifies each label’s target | Both edge names sit along the interiors beyond the rings. CL_i sits left of its ring and CL_{i-1} below its own. The cross has B_i above right. | Pass |
| Uses spatial information | The parallel to the in edge reaches the out edge and vice versa. The rings sit 30% along each side from v. | Pass |
| Shows correct topology | Three solid dots mark v and the two far endpoints. The in edge runs right, the out edge up. Both pass through the hollow rings. No face walk appears in this crop. | Pass |
| Explains displaced geometry | Dashes trace both constructions back to the same cross. All positions lie in one XY frame. | Pass |
| Distinguishes different relationships | In grayscale the cross, rings and dashed paths remain distinct from the solid dots and continuous edges. | Pass |
| Controls overlap | The lower ring clears its label by 10 and 12 rows. The two rings each clear v by at least 140 and 175 pixels along their edges. See the other gaps below. | Pass |
| Keeps identities and style consistent | The labels use the same indices as the formulas. Both proposals have the same ring style. The solid mesh and dashed parallels follow the measured section convention. | Pass |
| Fits the document | The square image fits 358 × 358 and 893 × 893 CSS px. Neither the edges nor the braces clip. The open quadrant above right leaves both edge labels separate. | Pass |
| Reads on a phone | The braces and minus in CL_{i-1} remain clear without zoom. The floating control clears the diagram. Only the open formulas scroll sideways here. | Pass |

In device pixels at phone and desktop widths respectively, use
L < 180 for the gap from a label to its target. CL_i clears its
ring by 18 and 23 columns, B_i its cross by 12 and 16 and v its
dot by 12 and 14. The horizontal edge clears its label by 25 and
31 rows and the vertical edge by 36 and 45 columns.

Take the centres of dark pixel bounds (L < 75) for dots, rings and
the cross. Measure the distance from each ring to the point 30%
along its edge. Compare the left ring’s row and the lower ring’s
column with the cross.

| Viewport width | Left ring error | Lower ring error | Row gap | Column gap |
| --- | --- | --- | --- | --- |
| 390 CSS px at 2× | 0.40 | 0.51 | 0.5 | 0 |
| 390 gray | 0.46 | 0.50 | 0 | 0 |
| 1440 CSS px at 1× | 0.40 | 0.50 | 0 | 0 |
| 1440 gray | 0.53 | 0.64 | 0 | 0 |

## Label inventory

| Text | Location | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| v | Lower left | Shared origin | Junction dot | Below left | Keep |
| edge_in(i) | Bottom | Direction of first parallel | Horizontal spoke | Below its interior | Keep |
| edge_out(i) | Left | Direction of second parallel | Vertical spoke | Right of its interior | Keep |
| B_i | Interior | Common start | Cross | Above right | Keep |
| CL_i | Left | Sector after B_i | Ring on out | Left | Keep |
| CL_{i-1} | Bottom | Sector before B_i | Ring on in | Below | Keep |
