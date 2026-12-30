# Bevel §8.3.0.3 — the three angles of a sliver weld

[Guide passage](../../operators/bevel/08-03-00-03-two-boundvert-ring.md) ·
[Light render](../../assets/illustrations/sliver-angles-light.webp)

Why does the chord rise less steeply than the line from v to
B_0? Compare the sliver and the apex deficit at v. Move the
origin to B_1 and read the inclination of the chord.

## Saved scene checks

Blender 5.3.0 verified the 141 objects of RM.112 Bevel sliver
angles. The camera looks from +Z. The mesh is empty. All six
rings, the strokes and the 17 labels belong to the construction.
The overview uses scale 28. Each cropped view uses scale 100
on both axes with its origin fixed to the named ring.

`LinkedDetailTests.test_angles` checks the two meets at offset
0.005 and the rays, radii and arc samples. From the origin,
B_0 lies 0.14318127 to the left and 0.005 above E. B_1 lies
0.07167794 to the right on E's line. The apex measures 178°.
The chord rises 0.005 over a run of 0.21485920 for an angle
of 1.33309255°.

## Visual review

2026-12-30 — Ready. The illustration reviewer passed all twelve
checks and kept all 17 labels. The document reviewer confirmed
the geometry, the caption and the text with images hidden.
The review covered the 1440 × 2016 WebP, the 780 × 1092 preview
and the built passage in colour and grayscale at both widths.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | The two rings at v in the first two details give way to B_1 in the third. From B_1 the chord reaches the same height at B_0 over a longer run. | Pass |
| Preserves the text diagram | The linked image names the sliver, chord and origins. The italic caption gives all three angles. With the image hidden, Text diagram reveals both meets and the apex formula. Reclosing restores the initial view in all six captures. | Pass |
| Keeps only needed text | The overview names three points and two rays. Each detail needs its own origin, two directions and angle reading. | Pass |
| Identifies each label's target | The left labels flank the two rays. The origin sits under the only ring in each detail. Each reading sits outside its wedge. | Pass |
| Uses spatial information | The overview places v between the meets horizontally. The enlarged views separate the three pairs of rays without changing their inclinations. | Pass |
| Shows the correct topology | The chord joins B_0 and B_1. Its crossing with the branch has no ring or junction. The arcs measure angles and create no mesh edges or cycles. | Pass |
| Explains displaced geometry | The repeated rings match the origins above. The labels “to B_0” and “to v” identify where the cropped rays continue. | Pass |
| Distinguishes different relationships | In grayscale, follow the heavy continuous chord across the branch. In the φ detail the upper ray has dashes. In the α detail the lower ray has dashes. | Pass |
| Controls overlap | The closest label is the overview B_1 below its ring. The narrowest gap beside an arc is at α. Both rays remain distinct there. | Pass |
| Keeps identities and style consistent | The v ring stays on E and B_1 stays on its extension. Dark rings and a heavy teal span match the arc resample. The copper marks measure turns. Neither construction uses face fills. | Pass |
| Fits the document | All four views fit between the folded tee setup and the caption. The bands keep each angle reading with its own rays. The small v is 9.5 CSS px tall on the phone and 24 on desktop. | Pass |
| Reads on a phone | The 1.33° reading and shortest arc remain legible without zoom or horizontal scrolling. The coordinate listing scrolls within its own block. | Pass |

Count clear device pixels in colour and grayscale. For each
label expand the box of pixels below luminance 180 until it
meets other ink. For rings count columns with at least six
pixels below 74 to exclude dashes. Measure between rays just
left of each arc at column 168 on the phone and 210 on the
desktop, counting from the first pixel inside the image border.

| CSS viewport | Image box in CSS px | B_1 to ring | B_0 to branch labels | v to B_1 rings | B_0 ring to E | Rays beside δ, φ, α |
| --- | --- | --- | --- | --- | --- | --- |
| 390 × 844 at 2× | 358 × 500.39 | 11 | 37 | 150 | 30 | 30, 13, 7 |
| 1440 × 2100 at 1× | 893 × 1249.39 | 14 | 47 | 186 | 38 | 38, 17, 9 |

## Label inventory

Each gap gives the distance to the nearest other ink in CSS
pixels on phone and desktop respectively.

| Text | View | Value | Target | Position | Gap | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| B_0 | Overview | Sliver sector meet | Left ring | Above the start of the chord | 7.5 / 19 | Keep |
| branch | Overview | Upper sliver ray | Solid ray from v | Above its left end | 16 / 40 | Keep |
| E | Overview | Reference direction | Horizontal ray from v | Below its left end | 11 / 28 | Keep |
| v | Overview | Apex | Middle ring | Below E | 10.5 / 26 | Keep |
| B_1 | Overview | Leg-side meet | Right ring | Below chord end | 5.5 / 14 | Keep |
| branch | δ | End of turn | Upper solid ray | Above left end | 14 / 35 | Keep |
| E | δ | Start of turn | Lower solid ray | Below left end | 13 / 32 | Keep |
| delta = 4° | δ | Sliver angle | First arc | Above the branch | 10 / 25 | Keep |
| v | δ | Sliver origin | Right ring | Below shared end | 11 / 27 | Keep |
| to B_0 | φ | Continuation toward sliver meet | Upper dashed ray | Above left end | 11.5 / 29 | Keep |
| E | φ | Same reference as δ | Lower solid ray | Below left end | 13 / 33 | Keep |
| phi = 2° | φ | Apex deficit | Second arc | Above dashes | 8.5 / 21 | Keep |
| v | φ | Apex origin | Right ring | Below shared end | 11 / 27 | Keep |
| to B_0 | α | Chord continuation | Upper solid ray | Above left end | 11.5 / 29 | Keep |
| to v | α | Extension of E | Lower dashed ray | Below left end | 16.5 / 41 | Keep |
| alpha = 1.33° | α | Chord inclination | Shortest arc | Above chord | 7 / 19 | Keep |
| B_1 | α | New origin | Right ring | Below shared end | 6 / 16 | Keep |
