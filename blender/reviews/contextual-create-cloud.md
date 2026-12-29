# RM.48 Contextual Create cloud

## Reading task

Which way does the new face wind around the six loose vertices in
[Contextual Create §10](../../operators/CONTEXTUAL_CREATE.md#10-branch-7-the-vert-cloud-n-gon-last-resort)?
Match the points above to the corners below. Trace the inset arrows
from the rightmost corner until they return to it.

Reviewed the [light WebP](../../assets/illustrations/contextual-create-cloud-light.webp)
at 1440 × 2592, the 780 px wide preview and the built page at 390 × 844
and 1440 × 2100 CSS px. Checked colour and grayscale at both widths,
then hid the image and opened Text diagram.

## Boundary walk

The camera looks from +Z with +Y up. R, UR, L and LL are the four
unique extreme picks. The diagonals R − L and UR − LL have cross
product (0, 0, 189), so this view looks from the reference normal’s
tip. R sorts first. No existing face votes, so the new face keeps
the clockwise order and its normal points along −Z.

| Start | Outgoing side of F | Edge | Loop |
|---|---|---|---|
| Right | R → LR | e1 | L1 |
| Lower right | LR → LL | e2 | L2 |
| Lower left | LL → L | e3 | L3 |
| Left | L → UL | e4 | L4 |
| Upper left | UL → UR | e5 | L5 |
| Upper right | UR → R | e0 | L0 |

The closing edge e0 is created first. L0 at UR is the face head.
The walk from R follows L1 → L2 → L3 → L4 → L5 → L0 → L1.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The six separated dots above become corners of one filled hexagon below. The arrow from the rightmost dot heads down and left toward the lower right corner. | Pass |
| Preserves the text diagram | The image links to itself. The alt text names the six vertices, fill and full clockwise return. The italic caption gives the viewpoint and explains why the sort holds. The collapsed Text diagram opens to the original sketch alone. With the image hidden, the three steps and following paragraph remain outside it. | Pass |
| Keeps only needed text | Before and After identify the input and result. All six positions are distinct. The reader can follow the arrows without fixture IDs or a key. | Pass |
| Identifies each label's target | Both headings sit on the centre line above their own state. The gap below Before separates it from the highest point. After clears the divider by about 8 CSS px on the phone. | Pass |
| Uses spatial information | The view from +Z keeps both panels at the same scale. The highest point sits to the right and the lowest to the left in both, so the reader can match the corners and follow the angular sort. | Pass |
| Shows the correct topology | All six vertices survive. The result adds six boundary edges, one face F and the six loops listed above. Follow R → LR → LL → L → UL → UR → R. Nothing is removed. The face has no spokes, diagonals or interior vertices. | Pass |
| Explains displaced geometry | Each inset dot sits just inside its matching mesh vertex. Its arrow parallels the outgoing side. A fine stroke continues from the arrow tip to the next dot. The caption identifies the inset arrows. | Pass |
| Distinguishes different relationships | In grayscale the dark outer dots still mark the vertices. The smaller inner dots, filled arrowheads and fine continuations remain distinct against the pale face. Only the inner circuit carries direction. | Pass |
| Controls overlap | All six arrowhead wings nearest the outer edges tie for the smallest gap at 6.63 CSS px on the phone and 16.53 on desktop. LR has the closest dot and vertex at 8.76 and 21.86. The LR → LL tip clears the next dot by 12.84 and 32.04. No strokes cross. | Pass |
| Keeps identities and style consistent | Each vertex keeps its position and dark mark. The opaque blue fill `#CBE2F1` matches face 0 in RM.09. The six inset dots and arrows use the same weight and ink throughout. No entry marker singles out a corner. | Pass |
| Fits the document | Both views fit within the 358 and 893 CSS px image frames between the three steps and the caption. The empty centre above becomes the face below. All headings and marks clear the frame. | Pass |
| Reads on a phone | At 390 CSS px the fine stroke from the bottom arrow to LL remains visible without zoom. The whole circuit fits the page width. Only the expanded sketch scrolls sideways, by 162 CSS px. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the input | six loose points | centred above the cloud | Keep |
| After | lower | identify the result | one filled hexagon | centred below the divider and above the face | Keep |

## Automated checks

The isolated scene verified with 42 objects. All 50 packed scenes
verified and the eleven source snapshots match disk. The packed
cloud preserves the coordinates, ordered endpoints, face head and
outgoing loops listed above. The clearance figures use projected
geometry at each image width. All 22 topology tests passed.

The strict site build passed. The original fence matches byte for
byte. All seven code blocks, three tables, ordered lists and previous
links survive. The §5 and §10 disclosures open independently at
both widths.
