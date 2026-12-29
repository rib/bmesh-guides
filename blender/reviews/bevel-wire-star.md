# RM.41 Bevel wire star

## Reading task

Where does each wire end after a one-segment bevel at v in the
[Bevel introduction](../../operators/BEVEL.md)? Follow e0 from A,
e1 from B and e2 from C. Each ends at v above and halfway along
its original span below. The three new endpoints bound the cap
as in [§6.2.1](../../operators/bevel/06-00-restitching-incident-faces.md#621-the-extreme-case-a-corner-with-no-faces-at-all-the-wire-star).

Reviewed the [light WebP](../../assets/illustrations/bevel-wire-star-light.webp)
at 1440 × 2880, its 780 × 1560 preview and the built guide at
390 × 844 and 1440 × 2100, including grayscale.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The three thin wires meet at one dot above. Below they end at three separate corners of a filled triangle. | Pass |
| Preserves the text diagram | The self-linked figure names all three endpoint changes in its alt text. The italic caption explains the equal cuts and heavy sides. Text diagram reveals the full sketch and explanation. | Pass |
| Keeps only needed text | The headings distinguish the two states. Each repeated name tracks a wire or fixed neighbour. The changed names identify the removed hub and the three new vertices. | Pass |
| Identifies each label's target | Each spoke name sits a perpendicular offset from the midpoint of its wire. The corner labels sit beside the dots, clear of all three sides. | Pass |
| Uses spatial information | A stays above, B lower right and C lower left at one scale. The cut leaves half of each original span. | Pass |
| Shows the correct topology | The three wires lose v as their common endpoint. They now join A to r_0, B to r_1 and C to r_2. The three new edges bound one cap, r_0 → r_1 → r_2 → r_0. There is no winding mark. | Pass |
| Explains displaced geometry | The two views use the same positions for the three neighbours. Neither view uses an inset or displaced geometry. | N/A |
| Distinguishes different relationships | Phone grayscale shows the wires at 120, the heavier ring at 42 and the fill at 221 out of 255. The triangle encloses the former hub position. | Pass |
| Controls overlap | At gray levels below 170/255 the nearest label is C to its dot in both panels. The gap measures 8.1 CSS px on the phone and 20 on desktop. No strokes cross. | Pass |
| Keeps identities and style consistent | Both views use the same slate wires and dark blue dots. The opaque pale blue cap has a dark outline keyed by the caption. | Pass |
| Fits the document | The panels fit the 358 and 893 CSS px frames. The upper space around v makes room for the matching triangle below. Contents stays outside the disclosure. | Pass |
| Reads on a phone | The small v is 10.5 CSS px high. The edge e1 and corner r_1 remain distinct without zoom or sideways movement. The expanded sketch scrolls internally. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify input | three wires | above group | Keep |
| A | upper | fix top neighbour | top dot | right | Keep |
| B | upper | fix right neighbour | lower right dot | right | Keep |
| C | upper | fix left neighbour | lower left dot | left | Keep |
| v | upper | identify cut | shared hub | below | Keep |
| e0 | upper | trace first wire | A–v | left of midpoint | Keep |
| e1 | upper | trace second wire | B–v | above right of midpoint | Keep |
| e2 | upper | trace third wire | C–v | above left of midpoint | Keep |
| After | lower | identify result | capped wires | above group | Keep |
| A | lower | match top neighbour | top dot | right | Keep |
| B | lower | match right neighbour | lower right dot | right | Keep |
| C | lower | match left neighbour | lower left dot | left | Keep |
| e0 | lower | match first wire | A–r_0 | left of midpoint | Keep |
| e1 | lower | match second wire | B–r_1 | above right of midpoint | Keep |
| e2 | lower | match third wire | C–r_2 | above left of midpoint | Keep |
| r_0 | lower | locate end of e0 | top cap corner | right | Keep |
| r_1 | lower | locate end of e1 | right cap corner | below left | Keep |
| r_2 | lower | locate end of e2 | left cap corner | below right | Keep |

## Automated checks

The isolated scene passed verification with 40 objects. The packed
fixture retains A, B and C and places the other ends at the three
midpoints. The ring edges and label lists match the source. All
eleven embedded source snapshots match disk.

The strict build passed. The image links to itself. The article
retains its original text, fenced sketch and prior links. At both
widths Text diagram starts closed and expands to one code block.
Contents and its 229 links remain visible in both states.
