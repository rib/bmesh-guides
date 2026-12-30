# Bevel §8.9.5.1 — the raw control and the emitted rim sample

[Guide passage](../../operators/bevel/08-09-05-00-miter-profile.md#8951-segments-general-outer-miter-arc-sampling) ·
[Light render](../../assets/illustrations/arc-resample-light.webp)

Where does the two-segment rim sample land on the asymmetric
fan? Follow the rings from B_1 to B_3. Match the ring at Q_2
in the detail and follow the chord right to the cross at s_1.

## Saved scene checks

Blender 5.3.0 verified the 22 objects of RM.111 Bevel arc
resample. The camera looks from +Z toward the plane. The empty
mesh has no incidence. Four spans, six rings, two strokes of a
cross, one cropped span and eight labels have measurement IDs.
Both views use Q_2 as their origin. The overview scale is 10.
The detail shows the first 11.4% of Q_2–Q_3 at scale 367.

`LinkedDetailTests.test_resample` checks all ten distances
between the five source points against the printed 3D frame.
Applying the two-chord fraction 0.64429865 to the length of
the four chords puts the sample 0.0080306 units along local +X
from Q_2, or 0.0506222 of Q_2–Q_3. The crop preserves the
original segment ID and leaves the span whole through s_1.

## Visual review

2026-12-30 — Ready. The illustration reviewer checked the
1440 × 1440 WebP, the 780 × 780 preview and the built passage
in colour and grayscale at both widths. All twelve checks
passed. The document reviewer confirmed the descending order,
the two uses of the profile and the text with images hidden.
Reclosing restored the phone capture exactly. Only four pixels
on the rounded right edge of the desktop summary changed,
by at most two levels per channel.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | Find Q_2 at the left end of the horizontal chord. The lower cross separates the rim sample from the raw control. | Pass |
| Preserves the text diagram | The self-link's alt text gives the descending order. The italic caption identifies both uses. With images hidden, Text diagram opens on the two-chord fraction, the five points in order, the four-chord fractions and the emitted coordinate. Reclosing leaves the three frame points, the raw coordinate and the 0.00803 comparison visible. | Pass |
| Keeps only needed text | The five names above identify all four chords. The three below identify the common start, the sample and the continuation. | Pass |
| Identifies each label's target | Upper Q_2 and Q_3 sit under separate rings. Below, s_1 sits over the only cross and “to Q_3” sits above the unmarked end. | Pass |
| Uses spatial information | The third chord runs right in both views. Enlarging its start makes the short step from Q_2 to s_1 visible. | Pass |
| Shows the correct topology | The source path runs B_1 → Q_1 → Q_2 → Q_3 → B_3 and stops. The cross marks a position on one unbroken chord. No mesh dots or return edge appear. | Pass |
| Explains displaced geometry | The repeated Q_2 ring and rightward span locate the detail. “to Q_3” tells the reader the line continues past the crop. | Pass |
| Distinguishes different relationships | Even in grayscale the hollow ring and diagonal cross differ in shape. The line passes through the cross. | Pass |
| Controls overlap | B_1 clears its ring. Q_3 and B_3 remain distinct at the last turn. The lower ring and cross are separated by a long stretch of line. | Pass |
| Keeps identities and style consistent | Identity stays with Q_2 in both views. The dark rings, teal spans and dark cross match the approved sample. There are no face fills, arrows or tints. | Pass |
| Fits the document | Both views fit in one square between the raw listing and the caption. The blank band separates the enlarged span from the full path. | Pass |
| Reads on a phone | The small 1 in s_1 and both strokes of its cross are legible without zoom. Only the wide listings need horizontal scrolling inside their blocks. | Pass |

Count clear device pixels in the built colour and grayscale
captures. Expand each label's tight box at luminance below 180
until it meets another mark or label. For ring and cross gaps,
count columns between dark boxes below 74 to exclude the
connecting stroke.

| CSS viewport | Image box in CSS px | B_1 to ring | Q_2 to Q_3 labels | Q_3 to B_3 rings | Lower ring to cross |
| --- | --- | --- | --- | --- | --- |
| 390 × 844 at 2× | 358 × 358 | 12 | 68 | 49 | 238 |
| 1440 × 2100 at 1× | 893 × 893 | 15 | 85 | 61 | 297 |

## Label inventory

Each gap measures the clearance from the full text box to
the nearest other ink, in CSS pixels at phone and desktop
widths respectively.

| Text | View | Value | Target | Position | Gap | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| B_1 | Overview | Start at 90° | Leftmost ring | Above | 6 / 15 | Keep |
| Q_1 | Overview | First turn at 67.5° | Second ring | Above the descending path | 8 / 20 | Keep |
| Q_2 | Overview | Raw 45° control | Ring starting the horizontal chord | Below its left end | 8.5 / 21 | Keep |
| Q_3 | Overview | Next point at 22.5° | Ring at the upward turn | Below the right end of the chord | 8.5 / 21 | Keep |
| B_3 | Overview | End at 0° | Last ring | Above at far right | 7.5 / 20 | Keep |
| Q_2 | Detail | Shared origin | Only ring below | Under the left end | 11.5 / 29 | Keep |
| s_1 | Detail | Emitted rim sample | Only cross | Above the cross | 12.5 / 30 | Keep |
| to Q_3 | Detail | Continuation beyond the crop | Third chord | Above its unmarked right end | 15.5 / 39 | Keep |
