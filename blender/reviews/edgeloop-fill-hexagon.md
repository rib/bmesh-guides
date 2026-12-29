# RM.56 Edgeloop Fill hexagon

## Reading task

Which six edges does the face in the
[Edgeloop Fill introduction](../../operators/EDGELOOP_FILL.md)
reuse, and where does its first loop start? Compare the empty
hexagon with the undivided cap, then follow the inset arrows
from the head named in the caption.

The review covered the 1440 × 2592 PNG and
[light WebP](../../assets/illustrations/edgeloop-fill-hexagon-light.webp),
the 780 px preview and eleven captures of the built page. At
390 × 844 and 1440 × 2100 CSS px the captures show the figure
in colour and grayscale, the caption and the disclosure open
and closed with the image hidden. One more phone capture shows
the right end of the expanded sketch.

## Boundary walks

Before, the wire follows 0 → 1 → 2 → 3 → 4 → 5 → 0. The first
buffer pair (0,1) selects 0. At 0 the disk starts at e01, which
attached before e50. All six sides lack faces, so none votes.
The 0–0 tie keeps the walk direction and puts the face head at
the last vertex before the return to 0.

After, follow 5 → 0 → 1 → 2 → 3 → 4 → 5 clockwise from +z.
The face cycle is L5 → L0 → L1 → L2 → L3 → L4 → L5.

| Loop on F | Start and destination | Reused edge | Direction on the page |
|---|---|---|---|
| L5 | 5 → 0 | e50 | left across the bottom |
| L0 | 0 → 1 | e01 | up and left |
| L1 | 1 → 2 | e12 | up and right |
| L2 | 2 → 3 | e23 | right across the top |
| L3 | 3 → 4 | e34 | down and right |
| L4 | 4 → 5 | e45 | down and left |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | First compare the empty centre with the single blue fill. The same six strokes enclose each, with no diagonal or extra vertex. | Pass |
| Preserves the text diagram | The self-link has alt text describing the wire, cap and clockwise arrows. The italic caption gives both orders, the vote and the head. With the image hidden, Text diagram opens only the original sketch. Its labels and §5 give both walks above. The paragraphs on triangulation and winding stay visible. | Pass |
| Keeps only needed text | Before and After separate the two stages. Removing any numeral would interrupt the comparison with the other panel and the sketch. The caption carries the ordering rule. | Pass |
| Identifies each label's target | Each numeral sits outside its own vertex. The pairs 2 and 3 above and 0 and 5 below line up with the ends of the horizontal sides. The lone 1 and 4 flank the extreme dots. None needs a leader. | Pass |
| Uses spatial information | A fixed plan view keeps 5 at bottom right and 0 at bottom left. The reader can match the first outgoing arrow to the closing wire without rotating either view. | Pass |
| Shows the correct topology | All six vertices and all six ordered edge pairs survive. After adds F and the six loops listed above. Each side now has one use. Nothing is removed. The caption identifies L5 by its vertex, with no radial pointer. | Pass |
| Explains displaced geometry | Each small inset dot sits beside its own rim vertex. The caption explains that the arrow from that dot follows the outgoing edge. The faint trace parallels the rim on all six sides. | Pass |
| Distinguishes different relationships | In grayscale the solid vertex dots and unbroken outer strokes remain distinct from the inset dots and triangular arrowheads. The lower interior stays darker than the empty upper one. There is no separate key. | Pass |
| Controls overlap | The nearest text to a stroke is 0 and 5 above the divider. All arrowheads clear the rim. No edges cross and no side carries two arrows. See the gaps below. | Pass |
| Keeps identities and style consistent | **Identity.** Each numeral names the same dot in both views. **Style.** The rim, inset starts, filled arrows and opaque blue face match [RM.48](../../assets/illustrations/contextual-create-cloud-light.webp). The cap interior has RGBA (203, 226, 241, 255). Only After has a face and directed uses. | Pass |
| Fits the document | At 358 and 893 CSS px wide the stacked hexagons fill the column between the introduction and caption. Both headings and all outer digits clear the frame. The empty centre shows the absence of a face. | Pass |
| Reads on a phone | At 390 CSS px the narrow 1 remains separate from the left vertex. The small start dots and all six directions are legible without zoom or sideways scrolling. Only the expanded sketch scrolls sideways, by 121 CSS px. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the wire input | first drawing | centred above 2–3 | Keep |
| 0 | upper | start the walk | bottom left vertex | below dot, above divider | Keep |
| 1 | upper | first destination | leftmost vertex | left of dot | Keep |
| 2 | upper | start the top edge | top left vertex | above dot | Keep |
| 3 | upper | end the top edge | top right vertex | above dot | Keep |
| 4 | upper | turn toward 5 | rightmost vertex | right of dot | Keep |
| 5 | upper | close the wire to 0 | bottom right vertex | below dot, above divider | Keep |
| After | lower | identify the cap | second drawing | centred below divider | Keep |
| 0 | lower | end the first arrow and start L0 | bottom left vertex | below rim dot | Keep |
| 1 | lower | start L1 toward 2 | leftmost vertex | left of rim dot | Keep |
| 2 | lower | start L2 across the top | top left vertex | above rim dot | Keep |
| 3 | lower | start L3 toward 4 | top right vertex | above rim dot | Keep |
| 4 | lower | start L4 back to the head | rightmost vertex | right of rim dot | Keep |
| 5 | lower | locate the head and start L5 | bottom right vertex | below rim dot | Keep |

## Clearance measurements

In the phone capture the upper 0 and 5 clear the divider by
about 5.5–6 CSS px. On desktop the gap is about 14 CSS px.
The 0 clears its dot by about 6–7 CSS px on the phone and
16–18 on desktop. On the phone the side labels 1 and 4 clear
their dots by about 14 and 10 CSS px respectively. The heads
on 2 → 3 and 5 → 0 clear the rim by about 6.5 CSS px on the
phone and 16 on desktop.

## Automated checks

The packed scene check verified the eleven source snapshots,
fixed vertex and label positions, disk anchor, face head, loop
order and outgoing directions. The PNG and WebP pixels match.

The strict site build passed. The original fence matches byte
for byte. All five code blocks, five tables and prior links
survive. The disclosure opened and closed at both widths.
