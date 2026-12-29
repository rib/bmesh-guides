# RM.52 Create Grid lattice

## Reading task

How do the twelve output indices in
[Create Grid §2.1](../../operators/CREATE_GRID.md#21-the-local-lattice)
form six rectangular cells inside a square? Read the loose points
left to right in rows 0–3, 4–7 and 8–11 from the bottom up. Find
those same vertices in the lower panel and trace the shared sides.

The illustration review covered the 1440 × 3120 render, the
[light WebP](../../assets/illustrations/create-grid-lattice-light.webp),
the 780 px wide preview and nine captures of the built page.
At 390 × 844 and 1440 × 2100 CSS px, the captures show colour,
grayscale, the caption and the expanded Text diagram with the
image hidden. A ninth capture shows the right end of the sketch
on the phone.

## Boundaries and shared edges

From +z, the ten rim edges run 0 → 1 → 2 → 3 → 7 → 11 → 10 → 9 →
8 → 4 → 0. The seven shared edges lie along 4–5–6–7 across the
middle and 1–5–9 and 2–6–10 vertically. Each line meets another
at a dot. Four edges meet at 5 and four at 6.

The drawing shows incidence without arrows or entry pointers.
The fixture walks each cell counterclockwise from its bottom left,
as in [§3](../../operators/CREATE_GRID.md#3-face-construction-and-winding).
The first cell climbs from 1 to 5 and the second returns from 5 to 1.

| Face | Cell | Output indices through the return |
|---|---|---|
| f0 | bottom left | 0 → 1 → 5 → 4 → 0 |
| f1 | bottom middle | 1 → 2 → 6 → 5 → 1 |
| f2 | bottom right | 2 → 3 → 7 → 6 → 2 |
| f3 | top left | 4 → 5 → 9 → 8 → 4 |
| f4 | top middle | 5 → 6 → 10 → 9 → 5 |
| f5 | top right | 6 → 7 → 11 → 10 → 6 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Start at 0 in each panel. The four marks across the bottom bound three columns. The three marks up the left side bound two rows. | Pass |
| Preserves the text diagram | The image links to itself. The alt text gives both stages. The italic caption gives the view, dimensions, output rows and shared edge 1–5. With images hidden, Text diagram reveals the original lattice and coordinate labels alone. The formulas, spacing and §2.2 stay visible. | Pass |
| Keeps only needed text | Two stage headings distinguish the loose and connected views. Removing any index would break the direct match between that point and its counterpart. | Pass |
| Identifies each label's target | Ten indices lie outside the rim. The interior 5 sits above left of its dot and 6 above right of its dot. Both clear the adjoining lines. | Pass |
| Uses spatial information | With size 3 and the identity transform, the square spans 6 units on each axis. Its cells are 2 wide and 3 high. The shared side 1–5 lies between the first two cells. | Pass |
| Shows the correct topology | The twelve fixed vertices gain 17 edges and six quads. No vertex disappears. The walks above use each rim edge once and each interior edge twice in opposite directions. | Pass |
| Explains displaced geometry | The panels share a scale and projection. There is no displaced part or inset. | N/A |
| Distinguishes different relationships | In grayscale, dark dots mark every junction, strokes separate the cells and the lighter fill shows their interiors. The rim has fill on one side and shared edges have fill on both. No key is needed. | Pass |
| Controls overlap | The closest numerals are 0, 2 and 3 below their dots in both panels. At a grayscale threshold of 180 out of 255, 9 clear rows of device pixels remain on the 2× phone and 12 on desktop. There are no unconnected crossings or loop glyphs. | Pass |
| Keeps identities and style consistent | **Identity.** Coordinates, indices and offsets stay fixed. **Style.** The headings, divider, dots and strokes match [RM.51](../../assets/illustrations/create-cube-corners-light.webp). The flat grid has no rear edges to expose. Each column repeats its pale blue, lilac or mint tint at 0.58 opacity. | Pass |
| Fits the document | The figure fits the 358 and 893 CSS px frames after the spacing paragraph. The open space between loose dots preserves the scale of the six cells below. The narrow 1 and both digits of 11 are distinct. | Pass |
| Reads on a phone | At 390 CSS px, the lower 3 remains readable beside the floating control. All indices and shared edges are visible without zoom or horizontal scrolling. Only the expanded sketch scrolls sideways, by 45 CSS px. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the loose vertices | first stage | centred above the points | Keep |
| 0 | upper | start the output | first bottom point | below dot | Keep |
| 1 | upper | first x step | second bottom point | below dot | Keep |
| 2 | upper | second x step | third bottom point | below dot | Keep |
| 3 | upper | end the first row | last bottom point | below dot | Keep |
| 4 | upper | start the next row | left point above 0 | left of dot | Keep |
| 5 | upper | match the column of 1 | second middle point | above left of dot | Keep |
| 6 | upper | match the column of 2 | third middle point | above right of dot | Keep |
| 7 | upper | end the second row | right point above 3 | right of dot | Keep |
| 8 | upper | start the last row | top point above 4 | above dot | Keep |
| 9 | upper | match the column of 5 | second top point | above dot | Keep |
| 10 | upper | match the column of 6 | third top point | above dot | Keep |
| 11 | upper | end the output | last top point | above dot | Keep |
| After | lower | identify the six cells | second stage | centred below divider | Keep |
| 0 | lower | start the rim and first cell | bottom left corner | below dot | Keep |
| 1 | lower | start the second cell | foot of 1–5 | below rim | Keep |
| 2 | lower | start the third cell | foot of 2–6 | below rim | Keep |
| 3 | lower | turn up the rim | bottom right corner | below dot | Keep |
| 4 | lower | start the fourth cell | left end of 4–5 | left of rim | Keep |
| 5 | lower | join four cells at 1–5 | left interior junction | above left, clear of 4–5 and 5–9 | Keep |
| 6 | lower | join four cells at 2–6 | right interior junction | above right, clear of 6–7 and 6–10 | Keep |
| 7 | lower | meet the right rim | right end of 6–7 | right of rim | Keep |
| 8 | lower | turn down the rim | top left corner | above dot | Keep |
| 9 | lower | end the first interior vertical | top of 5–9 | above rim | Keep |
| 10 | lower | end the second interior vertical | top of 6–10 | above rim | Keep |
| 11 | lower | turn left along the rim | top right corner | above dot | Keep |

## Automated checks

The packed scene check verified the eleven source snapshots,
coordinates, label positions, cell dimensions, six face walks,
normals and edge uses. The PNG and WebP match pixel for pixel.

The strict site build passed. The seven code blocks, two tables
and prior links survive. The sketch matches the original fence
byte for byte. The disclosure opened and closed at both widths.
