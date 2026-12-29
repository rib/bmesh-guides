# RM.57 Edge-Net Fill grid

## Reading task

Where does each cell of the wire grid in the
[Edge-Net Fill introduction](../../operators/EDGENET_FILL.md)
gain a quad, and which edges do two quads share? Match all
nine dots and twelve edges between the panels. Check the
centre junction and look for a diagonal inside each cell.

The review covered the 1440 × 2880 PNG and
[light WebP](../../assets/illustrations/edgenet-fill-grid-light.webp),
the 780 px preview and eleven captures of the built page. The
390 × 844 and 1440 × 2100 CSS px captures show the figure in colour
and grayscale, the caption and the disclosure open and closed with
the image hidden. An extra phone capture shows the right end of
the expanded sketch.

## Edge and face identities

Using the numbers in §6.2, the eight outer edges run
0 → 1 → 2 → 5 → 8 → 7 → 6 → 3 → 0 in both panels.
The other four edges connect 4 to the side midpoints. All
twelve begin as wires. After the fill each outer edge has
one use and each edge at 4 has two.

| From the centre | Edge | First use | Second use |
|---|---|---|---|
| Down | 1–4 | f1 runs 1 → 4 | f4 runs 4 → 1 |
| Left | 3–4 | f1 runs 4 → 3 | f2 runs 3 → 4 |
| Right | 4–5 | f3 runs 4 → 5 | f4 runs 5 → 4 |
| Up | 4–7 | f2 runs 4 → 7 | f3 runs 7 → 4 |

The fixture stores the final cycles from §6.2, after the second
cap flips. All four run counterclockwise from +z. The drawing
shows incidence only, with no arrows or vertex numbers.

| Cell | Face | From the head through return | Opaque fill, RGB |
|---|---|---|---|
| Lower left | f1 | 1 → 4 → 3 → 0 → 1 | 203, 226, 241 |
| Upper left | f2 | 7 → 6 → 3 → 4 → 7 | 225, 217, 239 |
| Upper right | f3 | 7 → 4 → 5 → 8 → 7 | 205, 230, 219 |
| Lower right | f4 | 5 → 4 → 1 → 2 → 5 | 203, 226, 241 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Compare the four empty squares above with the four filled squares below. The centre dot stays visible and each cell gains one quad with no diagonal. | Pass |
| Preserves the text diagram | The image links to itself. Alt text describes both grids. The italic caption gives the vertex and edge counts and the four shared edges. With the image hidden, Text diagram reveals the original two grids and four new faces. The triangulation paragraph stays visible. | Pass |
| Keeps only needed text | The two headings distinguish input from result. The caption supplies the counts. There are no element labels or instructions in the drawing. | Pass |
| Identifies each label's target | Each heading is centred above its own grid. The divider separates After from the wire grid. Both headings clear the top midpoint dots without leaders. | Pass |
| Uses spatial information | The view from +z preserves the square cells. The same centre dot joins four edges to the same side midpoints in both panels. | Pass |
| Shows the correct topology | All nine vertices and twelve edges survive. The lower panel adds four faces and sixteen loops. The rim, four shared edges and final face cycles are listed above. Nothing is removed. | Pass |
| Explains displaced geometry | The grids use a common plan view without insets, projections onto another plane or displaced elements. | N/A |
| Distinguishes different relationships | In grayscale the empty cells match the background. Solid edges separate all four shaded cells. Even the two blue quads remain distinct along 1–4. No key is needed. | Pass |
| Controls overlap | The centre dot is wider and darker than the four strokes ending there. It marks a join. There are no unconnected crossings. The closest gap is between the divider and After. See the measurements below. | Pass |
| Keeps identities and style consistent | **Identity.** All nine dots align across panels and the edge endpoints stay fixed. **Style.** The headings, dots, strokes and opaque blue match [RM.56](edgeloop-fill-hexagon.md). The palette repeats blue on f1 and f4. Their common edge remains visible. | Pass |
| Fits the document | At 358 and 893 CSS px wide both square grids fit between the heading and caption without clipping. The empty area above lets the reader see all four unfilled cells. | Pass |
| Reads on a phone | At 390 CSS px the centre dot on the wire grid and the thin edge between the blue quads remain clear without zoom or sideways scrolling. Only the expanded sketch scrolls sideways, by 174 CSS px. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the wire input | empty grid above the divider | centred above the top midpoint | Keep |
| After | lower | identify the four new quads | filled grid below the divider | centred between divider and top midpoint | Keep |

## Clearance measurements

Counting pixels with luma below 235 as marks, the divider and
After leave 16 clear device rows on the phone, or 8 CSS px,
and 20 on desktop. Each heading clears the top midpoint dot
by about 19.5 CSS px on the phone and 49 on desktop. Edge 1–4
is about 2 CSS px wide on the phone.

## Automated checks

The packed scene check verified eleven source snapshots, the
fixed vertex positions, the four face heads and cycles and the
two opposite uses of each shared edge. The PNG and WebP match
pixel for pixel.

The strict site build passed. The original fence matches byte
for byte. All three code blocks, three tables and prior links
survive. The disclosure opened and closed at both widths.
