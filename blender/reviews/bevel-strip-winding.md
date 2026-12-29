# RM.20 Bevel strip winding

## Reading task and sizes

How do the samples at p pair with those at q, and which way does
each quad traverse the two chains in
[Bevel §8.3.0](../../operators/bevel/08-03-00-00-cutoff-and-strips.md#830-the-multi-segment-strip-along-each-beveled-edge)?
Read the two rows left to right. Compare the two arrows beside each
interior vertical edge.

The [light WebP](../../assets/illustrations/bevel-strip-winding-light.webp)
and source PNG measure 1440 × 2016 px. The phone copy is 780 × 1092 px.
The built page was checked in color and grayscale at 390 × 844 CSS px
(2×) and 1440 × 2100 CSS px (1×).

## Pairings and winding

The two open paths retain all eight vertices and six short edges.
Left to right, the top row reads P0^p, P1^p, P2^p, P3^p and the
bottom row reads P3^q, P2^q, P1^q, P0^q. The strip adds one long edge
per column, three faces and twelve loops. Nothing is removed.

| Face | Walk from the upper left | Loops in order | Outgoing edges in order |
|---|---|---|---|
| quad1 | P0^p → P3^q → P2^q → P1^p → P0^p | L0–L3 | long0, q2, long1, p0 |
| quad2 | P1^p → P2^q → P1^q → P2^p → P1^p | L4–L7 | long1, q1, long2, p1 |
| quad3 | P2^p → P1^q → P0^q → P3^p → P2^p | L8–L11 | long2, q0, long3, p2 |

On long1, L2 points up and L4 down. On long2, L6 points up and
L8 down. Each short side goes from a higher index to a lower one.
The rows are schematic. The spacing carries no profile measurements.

## Checklist

| Check | Evidence | Result |
|---|---|---|
| Supports the passage | The four columns pair index i at p with 3 − i at q. Each quad takes the left column downward and the right column upward. | Pass |
| Preserves the text diagram | The self-link, alt text and italic caption give the layout and direction. The collapsed Text diagram retains the 1,131-byte fence including its final newline. The rule inside gives all three walks above. | Pass |
| Keeps only needed text | Two headings distinguish the inputs and strip. The same eight sample names locate each pairing in both views. The three face names select the numbered walks. | Pass |
| Identifies each label's target | Each sample name sits directly above or below one dot. Each face name lies inside its four arrows. | Pass |
| Uses spatial information | The space between rows in Before becomes three quads in After. At P1^p the two insets show where quad1 returns along p and quad2 leaves for q. | Pass |
| Shows the correct topology | The three closed walks above account for all twelve uses. Two opposing uses share each interior vertical edge. The six short sides each have one use. | Pass |
| Explains displaced geometry | Each inset follows its own face. The four dot positions correspond to the four nearby mesh corners. The caption explains the straight rows and the loop glyphs. | Pass |
| Distinguishes different relationships | The larger dark mesh dots lie on the outlines. The smaller inset dots start filled arrows. Grayscale preserves their separation and both directions on each shared edge. | Pass |
| Controls overlap | The p labels clear their dots by 5.5 CSS px on the phone and 15 on desktop. L2 and L8 have the closest arrowheads to the shared edges, with 6.5 and 16 CSS px clear respectively at the two widths. There are no crossings. | Pass |
| Keeps identities and style consistent | **Identity.** Both rows retain names and positions. **Style.** Inset dots and filled arrows match RM.13. All twelve uses participate. The first two opaque tints match its blue #CBE2F1 and lavender #E1D9EF. The third quad uses the palette's opaque green #CDE6DB. | Pass |
| Fits the document | At 356 × 498 and 891 × 1247 CSS px inside the border, both rows align across views. The open upper panel shows where the new edges will go. All labels clear the frame. | Pass |
| Reads on a phone | Both panels, the caption and disclosure fit together. The numeral and caret in P1^p remain legible and the three face labels clear their arrows by at least 13.5 CSS px. No zoom or horizontal scrolling is needed. | Pass |

Count blank pixels between the rectangular text bounds and the
nearest mark, with grayscale ink below 185/255 and the pale divider
below 235/255. Scan the horizontal clearance to the left and right
of each shared edge along the full height of its inset arrows.
On the phone long1 clears L2 and L4 by 6.5 and 7 CSS px, long2 clears
L6 and L8 by 7 and 6.5. Desktop gives 16 and 17, then 17 and 16.

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies input chains | Outside mesh | Above p | Keep |
| `P0^p` | Before | Start of p | First column | Above left end | Keep |
| `P1^p` | Before | Pairs with index 2 | Second column | Above second dot | Keep |
| `P2^p` | Before | Pairs with index 1 | Third column | Above third dot | Keep |
| `P3^p` | Before | End of p | Fourth column | Above right end | Keep |
| `P3^q` | Before | End of q | First column | Below left end | Keep |
| `P2^q` | Before | Pairs with index 1 | Second column | Below second dot | Keep |
| `P1^q` | Before | Pairs with index 2 | Third column | Below third dot | Keep |
| `P0^q` | Before | Start of q | Fourth column | Below right end | Keep |
| After | Lower | Identifies joined strip | Outside mesh | Below divider | Keep |
| `P0^p` | After | Start of quad1 | Top of long0 | Above left end | Keep |
| `P1^p` | After | Start of quad2 | Top of long1 | Above second dot | Keep |
| `P2^p` | After | Start of quad3 | Top of long2 | Above third dot | Keep |
| `P3^p` | After | Return along p in quad3 | Top of long3 | Above right end | Keep |
| `quad1` | After | First walk | Blue inset | Center left | Keep |
| `quad2` | After | Middle walk | Lavender inset | Center | Keep |
| `quad3` | After | Third walk | Green inset | Center right | Keep |
| `P3^q` | After | Start along q in quad1 | Bottom of long0 | Below left end | Keep |
| `P2^q` | After | Start along q in quad2 | Bottom of long1 | Below second dot | Keep |
| `P1^q` | After | Start along q in quad3 | Bottom of long2 | Below third dot | Keep |
| `P0^q` | After | Turn upward in quad3 | Bottom of long3 | Below right end | Keep |

## Automated checks

All 22 topology tests passed. The scratch scene verified 97 objects.
The tracked blend's 11 source snapshots matched disk. Checks of the
packed scene confirmed the 21 labels, three face cycles, twelve arrow
anchors and both radial pairs. The PNG and WebP differ at zero pixels.
The site built strictly. Chromium checked the self-link, italic caption
and opening of the disclosure at both widths.

SPDX-License-Identifier: CC0-1.0
