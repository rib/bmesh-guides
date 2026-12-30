# Bevel §8.9.4.1 — the foot on the start line

[Guide passage](../../operators/bevel/08-09-04-spread.md#8941-a-large-spread-to-offset-ratio-how-the-miter-reaches-the-8221-2-band) ·
[Light render](../../assets/illustrations/skew-feet-light.webp)

Which foot supplies mid when the profile order reverses under
reflection? From the first square follow the thin line to the
ring, then cross the heavy span to the other foot.

## Scene checks

Blender 5.3.0 verified the 26 objects in RM.106 Bevel skew feet.
Both meshes are empty. The lines, anchor squares, heavy span
and symbols are measurements. All eight strings match the list
below. Each saved foot agrees with the worked coordinates within
1e−6. Each span has length 0.08922387 and a dot product below
1e−8 in magnitude with both line directions. The published WebP
matches the approved sample byte for byte.

## Visual review

2026-12-30 — Ready. The illustration reviewer checked the
1440 × 2880 WebP,
the 780 × 1560 phone export and the built page at 390 × 844
and 1440 × 2100 CSS px. All twelve checks passed. All eight
labels earned Keep. The document reviewer confirmed the line
order, selected feet, separation and unchanged listing.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | Trace R → ring → cross → A1 above and B3 → ring → cross → R below. The line through B3 mirrors the line through A1 and now supplies mid. | Pass |
| Preserves the text diagram | The self-linked image, alt text and italic caption precede Text diagram. With images hidden, the anchor rules, caption, original coordinates and mirror paragraph recover both selections. | Pass |
| Keeps only needed text | The profile orders identify the starts. Each anchor has its own label and each selected foot carries mid. | Pass |
| Identifies each target | R sits above right of the inner square. A1 and B3 sit below their own squares. Each mid lies beside its ring, clear of the line. | Pass |
| Uses spatial information | R stays in the same projected position. Its line reaches the ring above and the cross below. The view foreshortens the common perpendicular. | Pass |
| Shows correct topology | No vertices, edges, faces or loops appear in either panel. No disk, radial or face walk applies. Each square identifies a line anchor. | Pass |
| Explains displaced geometry | Thin segments connect the two feet to their respective anchors in one shared view. The heavy span joins the two nearest points. | Pass |
| Distinguishes different relationships | In gray the heavy span contrasts with the thin lines. A hollow ring selects the first foot and the cross marks the second. | Pass |
| Controls overlap | The closest label is the lower mid beside the descending line. The two symbols remain separate in both views. See the measurements below. | Pass |
| Keeps identities and style consistent | R keeps its name and A1 reflects to B3. Both panels use the same hollow squares, ring and cross. The heavy span stays teal. Neither panel has a face fill. | Pass |
| Fits the document | All marks fit inside the 358 × 714 and 893 × 1784 CSS px boxes. The floating phone control clears the lower square and its label. | Pass |
| Reads on a phone | The lower mid and both profile orders remain legible without zoom. Within the figure only the expanded listing scrolls sideways. | Pass |

Measure the clear border around each label’s dark pixel bounds
at L < 180. Count rows between the dark bounds of the ring and
cross at L < 78 to exclude the connecting span. Values are the
minimum across colour and grayscale, in device pixels.

| Width | Upper mid | Lower mid | Closest anchor label | Upper symbols | Lower symbols |
| --- | --- | --- | --- | --- | --- |
| 390 CSS px at 2× | 15 | 4 | 10 | 57 | 57 |
| 1440 CSS px at 1× | 20 | 5 | 13 | 71 | 71 |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| R to A1 | Upper | Profile order | First pair | Centred above | Keep |
| R | Upper | Start | Inner square | Above right | Keep |
| A1 | Upper | End | Far square | Below right | Keep |
| mid | Upper | Selected foot | Ring on R’s line | Above | Keep |
| B3 to R | Lower | Reversed order | Reflected pair | Centred above | Keep |
| B3 | Lower | Start | Far square | Below right | Keep |
| R | Lower | End | Inner square | Above right | Keep |
| mid | Lower | Selected foot | Ring on B3’s line | Below | Keep |
