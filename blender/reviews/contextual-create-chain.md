# RM.47 Contextual Create chain

## Reading task

How does the isolated vertex v4 close the open chain in
[Contextual Create §5](../../operators/CONTEXTUAL_CREATE.md#5-branch-2-an-isolated-vert-closes-an-open-chain)?
Find both endpoints and trace the five wires before §6 fills the pentagon.

Reviewed the [light WebP](../../assets/illustrations/contextual-create-chain-light.webp)
at 1440 × 1872, the 780 px wide preview and the built page at 390 × 844
and 1440 × 2100 CSS px. Checked both widths in colour and grayscale,
then hid the image and opened Text diagram.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The two heavy diagonals in the lower view meet at v4. Follow them to v3 and v0, the two open ends above. The interior stays empty until §6. | Pass |
| Preserves the text diagram | The image links to itself. The alt text names the chain and both connections. The italic caption explains the heavy wires and the later fill. Text diagram starts closed. With the image hidden, the unchanged sketch shows all five names, the missing side and both additions. The scan order, action and fall-through stay outside it. | Pass |
| Keeps only needed text | Before and After distinguish the input from the closed net. The five names in each panel let the reader match the isolated vertex, both endpoints and both bends across the edit. | Pass |
| Identifies each label's target | Each name sits level with its dot. The lower v3 sits above the rising diagonal and v0 below the falling diagonal. Both clear the wires without leaders. | Pass |
| Uses spatial information | The view from +Z puts v4 halfway between the heights of v0 and v3, to their left. The same gap at the left of the chain frames the two additions below. | Pass |
| Shows the correct topology | The five vertices and three thin wires v0–v1–v2–v3 survive. Above, v4 stands alone. Below, trace v0–v1–v2–v3–v4–v0. Only v4–v0 and v4–v3 are new. Neither panel has a direct v3–v0 edge, face or winding mark. Nothing is removed. | Pass |
| Explains displaced geometry | All five vertices retain their positions at one scale. There is no inset or displacement. | N/A |
| Distinguishes different relationships | In grayscale both diagonals remain equally heavy and dark. The three thinner wires stay visible, including the continuous right side v1–v2. The caption identifies the additions. Neither arrows nor numbers give them an order. | Pass |
| Controls overlap | The closest pair is the lower v0 and wire v4–v0. The label bounds clear the wire by 4.6 CSS px on the phone and 12.7 on desktop. At luminance below 235 the visible ink clears it by 7.1 and 19.1 CSS px respectively in colour and grayscale. No wires cross. | Pass |
| Keeps identities and style consistent | Each name stays with the same dot across panels. As in the Bridge Loops rung (RM.45), thin wires use slate and heavy edges use dark ink. The caption explains the emphasis. The background shows through both views. | Pass |
| Fits the document | The 358 and 893 CSS px frames contain both panels and all labels without clipping. The short gap between panels separates the stages. The action precedes the figure and the caption immediately follows it. | Pass |
| Reads on a phone | At 390 CSS px the lower v0 and its adjacent diagonal remain distinct without zoom. The figure and page fit. Only the expanded code block scrolls sideways, by 191 CSS px, to show the right half of the sketch. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the open chain | input panel | centred above the top wire | Keep |
| v3 | upper | find the upper endpoint | left end of the top wire | left of its dot | Keep |
| v2 | upper | follow the upper turn | top right bend | right of its dot | Keep |
| v4 | upper | find the free vertex | isolated leftmost dot | left of the dot at mid-height | Keep |
| v0 | upper | find the lower endpoint | left end of the bottom wire | left of its dot | Keep |
| v1 | upper | follow the lower turn | bottom right bend | right of its dot | Keep |
| After | lower | identify the closed net | result panel | centred below the divider | Keep |
| v3 | lower | find the upper connection | top wire meets the rising diagonal | left of the dot, above the diagonal | Keep |
| v2 | lower | match the upper turn | top right bend | right of its dot | Keep |
| v4 | lower | locate the common endpoint | leftmost dot joining both diagonals | left of the dot at mid-height | Keep |
| v0 | lower | find the lower connection | bottom wire meets the falling diagonal | left of the dot, below the diagonal | Keep |
| v1 | lower | match the lower turn | bottom right bend | right of its dot | Keep |

## Automated checks

The isolated scene verified with 32 objects. The packed scene preserves
the five coordinates and the three ordered endpoint pairs. The lower
state appends (v4,v0) then (v4,v3) and highlights only those two edges.
The labels match the fixture. Both states have empty radial cycles and
no faces or loops. All eleven packed source snapshots match disk.

The strict site build passed. The original fence matches byte for byte.
The seven code blocks, three tables, ordered lists and previous links
survive. Text diagram opens to a single block at both widths.
