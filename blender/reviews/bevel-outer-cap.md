# RM.40 Bevel outer cap

## Reading task

How can a reader distinguish m_arc from APEX by counting edges within
the [two-segment outer ARC cap](../../operators/bevel/08-09-05-03-outer-miter-cap.md)?
Compare the rim with the complete cap in the symmetric octagonal
bipyramid example.

Reviewed the [light WebP](../../assets/illustrations/bevel-outer-cap-light.webp)
at 1440 × 2400, its 780 × 1300 preview and the built page at 390 × 844
and 1440 × 2100, including grayscale.

## Boundary and faces

In both panels the rim follows B_1 → m_arc → B_3 → m_A1 → M_12 →
m_A2 → M_23 → m_A3 → B_1. The lower view adds APEX and four edges,
one to each rim mid. The fixture uses the following boundaries.
The schematic draws no winding arrows.

| Quad | Corners through the return |
|---|---|
| Q0 | B_1 → m_A3 → APEX → m_arc → B_1 |
| Q1 | B_3 → m_arc → APEX → m_A1 → B_3 |
| Q2 | M_23 → m_A2 → APEX → m_A3 → M_23 |
| Q3 | M_12 → m_A1 → APEX → m_A2 → M_12 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | In the lower view two rim edges and one spoke meet at m_arc. Four spokes meet at APEX. | Pass |
| Preserves the text diagram | The self-linked image and alt text identify the two vertices. The italic caption maps APEX to ◆ even with Text diagram closed. The full schematic and key expand before the odd case. | Pass |
| Keeps only needed text | Each heading keys a panel to the caption. Repeated names identify the same rim vertices. APEX marks the added centre. | Pass |
| Identifies each label's target | Rim names sit outside their own dots. APEX sits just above and right of the dot where all four heavy edges meet. The caption identifies that dot. | Pass |
| Uses spatial information | The two squares align at one scale. A reader can follow the top mid down to the common corner of the four quads. | Pass |
| Shows the correct topology | All eight boundary vertices and edges remain. The lower cap has nine vertices, twelve edges and the four quads listed above. Each spoke belongs to two quads. | Pass |
| Explains displaced geometry | Neither panel displaces a point or uses an inset. | N/A |
| Distinguishes different relationships | In phone grayscale the spokes read 41–42, the rim 119 and the fills 220–223 out of 255. The shared central dot marks a connection. | Pass |
| Controls overlap | After clears the divider by 7 CSS px on phone and 18 on desktop. At gray levels below 170/255 the nearest mesh marks are the top dots to the underscores at 7.5 and 19 CSS px. APEX clears the vertical spoke by 8.5 and 21 CSS px. | Pass |
| Keeps identities and style consistent | The rim names, dots and slate edges match across panels. Opaque fills follow the light palette with blue on Q0 and Q3, lavender on Q1 and mint on Q2. | Pass |
| Fits the document | Both squares and side labels fit inside the 358 and 893 CSS px frames. The open upper square reserves the same space as the four faces below. | Pass |
| Reads on a phone | At 390 CSS px m_A1 and M_12 remain distinct. Both edge counts are readable without zoom or sideways scrolling. The expanded text block scrolls internally. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | isolate rim | open square | above | Keep |
| B_1 | upper | arc start | upper left dot | above | Keep |
| m_arc | upper | arc sample | top mid | above | Keep |
| B_3 | upper | arc end | upper right dot | above | Keep |
| m_A1 | upper | first flank | right mid | right | Keep |
| M_12 | upper | join first two flanks | lower right dot | below | Keep |
| m_A2 | upper | second flank | bottom mid | below | Keep |
| M_23 | upper | join last two flanks | lower left dot | below | Keep |
| m_A3 | upper | return to B_1 | left mid | left | Keep |
| After | lower | identify full cap | four quads | above | Keep |
| B_1 | lower | left neighbour of m_arc | upper left dot | above | Keep |
| m_arc | lower | count three cap edges | top mid | above | Keep |
| B_3 | lower | right neighbour of m_arc | upper right dot | above | Keep |
| m_A1 | lower | right spoke endpoint | right mid | right | Keep |
| M_12 | lower | match Q3 corner | lower right dot | below | Keep |
| m_A2 | lower | bottom spoke endpoint | bottom mid | below | Keep |
| M_23 | lower | match Q2 corner | lower left dot | below | Keep |
| m_A3 | lower | left spoke endpoint | left mid | left | Keep |
| APEX | lower | count four cap edges | central dot | above right | Keep |

## Automated checks

The isolated scene passed verification with 62 objects. The packed
scene retains all eight rim edges and positions. The cap degrees
and label lists match the fixture. All eleven source snapshots match
disk.

The strict site build passed. The article retains its original text,
sixteen code blocks, two tables and existing links. The image links
to itself. At both widths Text diagram starts closed and opens to
one block.
