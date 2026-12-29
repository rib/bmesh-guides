# RM.39 Bevel cube mids

## Reading task

Where do the arc samples alternate with the edge cross-section samples
in the [Bevel §8.9.5 worked apex](../../operators/bevel/08-09-05-00-miter-profile.md)?
Match the six spread positions in the upper view to the same positions
below. From B_0 follow the twelve segments through the return.

Reviewed the [light WebP](../../assets/illustrations/bevel-cube-mids-light.webp)
at 1440 × 2880, its 780 × 1560 preview and the built guide at
390 × 844 and 1440 × 2100, including grayscale. The two image frames
are 358 and 893 CSS px wide.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Six isolated dots give the positions that seed the apex. Below, each pair of consecutive positions has a sample between them. The three heavy profiles alternate with three lighter ones. | Pass |
| Preserves the text diagram | The linked image gives the complete walk in its alt text. The italic caption explains both views and the strokes. Text diagram expands to both coordinate lists and the explanation between them. Step 1 follows in either state. | Pass |
| Keeps only needed text | Each heading keys a view to the caption. Repeated B labels locate the fixed points. Each m label names one sample in the second list. | Pass |
| Identifies each label's target | The B labels keep their offsets above and below. The m labels sit outside the rim beside their own dots. Even the narrow 1 in m_1 is clear. | Pass |
| Uses spatial information | The exterior view of RM.38 keeps B_0 left and B_3 right. Both panels use the same scale. The rim bends inward at m_0, m_2 and m_4 in this view. | Pass |
| Shows the correct topology | The six B positions remain. Six m positions and twelve segments appear below. Follow B_0 → m_0 → B_1 → m_1 → B_2 → m_2 → B_3 → m_3 → B_4 → m_4 → B_5 → m_5 → B_0. There are no direct B–B edges, face fills, winding arrows or apex. | Pass |
| Explains displaced geometry | The same positions align across the panels. There is no inset or displacement. | N/A |
| Distinguishes different relationships | The m_4 and m_1 dots span about 8 and 7 CSS px on the phone and 20 and 17 on desktop. Heavy and light strokes span about 3.5 and 2 CSS px on the phone, 8 and 5 on desktop. Phone grayscale cores read 41 and 120 out of 255. | Pass |
| Controls overlap | At gray levels below 170/255 the closest pair is the 4 in m_4 and the heavy segment toward B_4. The gap is 5.5 CSS px on the phone and 14.1 on desktop. No segments cross. | Pass |
| Keeps identities and style consistent | The B indices follow this calculation in both panels. Dark blue dots keep their identities and the caption keys the larger dots and heavy lines to arcs. Lighter slate strokes connect edge samples. | Pass |
| Fits the document | Both frames fit below the worked apex introduction. The open space above lets the six seed positions align with their counterparts below. All labels remain inside the frame. | Pass |
| Reads on a phone | At 390 CSS px m_1 and m_4 stay distinct and the return through m_5 is visible without zoom or sideways scrolling. The expanded code blocks scroll internally. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify seed inputs | isolated points | above group | Keep |
| B_0 | upper | start the ring | leftmost point | left | Keep |
| B_1 | upper | end first arc | upper left point | above left | Keep |
| B_2 | upper | start second arc | upper right point | above right | Keep |
| B_3 | upper | end second arc | rightmost point | right | Keep |
| B_4 | upper | start third arc | lower right point | below right | Keep |
| B_5 | upper | end third arc | lower left point | below left | Keep |
| After | lower | identify refinement inputs | sampled boundary | above group | Keep |
| B_0 | lower | locate return | between m_5 and m_0 | left | Keep |
| B_1 | lower | end first arc | between m_0 and m_1 | above left | Keep |
| B_2 | lower | start second arc | between m_1 and m_2 | above right | Keep |
| B_3 | lower | end second arc | between m_2 and m_3 | right | Keep |
| B_4 | lower | start third arc | between m_3 and m_4 | below right | Keep |
| B_5 | lower | end third arc | between m_4 and m_5 | below left | Keep |
| m_0 | lower | y-face arc | upper left heavy bend | left | Keep |
| m_1 | lower | +z cross-section | top light bend | above | Keep |
| m_2 | lower | x-face arc | upper right heavy bend | right | Keep |
| m_3 | lower | +y cross-section | lower right light bend | right | Keep |
| m_4 | lower | z-face arc | bottom heavy bend | below | Keep |
| m_5 | lower | −x cross-section | lower left light bend | left | Keep |

## Automated checks

The isolated scene passed verification with 52 objects. The packed
fixture matches the guide coordinates, twelve segments, arc highlights
and label lists. All eleven source snapshots match disk.

The strict site build passed. All 25 code blocks, three tables, original
article text and previous links survived placement. On both built widths
the image links to itself and Text diagram opens to two code blocks.
