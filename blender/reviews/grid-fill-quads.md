# RM.60 Grid Fill quads

## Reading task

Which paths does the caller supply, and how does Grid Fill reuse
the frame to make four quads? Compare the empty frame and the
four cells in the [Grid Fill introduction](../../operators/GRID_FILL.md).
Find the existing rails in both panels and trace every edge at C.

The review covers the 1440 × 2880 PNG and
[light WebP](../../assets/illustrations/grid-fill-quads-light.webp),
the 780 px preview and eleven captures of the built guide.
At 390 × 844 and 1440 × 2100 CSS px the captures show colour,
grayscale, the caption and two views with the image hidden, one
with Text diagram open and one closed. A second open view shows
the right end of the sketch on the phone.

## Frame and face identities

Starting at the lower left in both panels, follow
0 → 1 → 2 → 7 → 5 → 4 → 3 → 6 → 0.
The heavy sides are 0–1–2 and 3–4–5. The rails connect 0 to 3
through 6 and 2 to 5 through 7. Each of the eight wires gains
one face. Every edge from C has two uses.

| Edge from C | Direction | First use | Second use |
|---|---|---|---|
| C–1 | Down | f1 runs 1 → C | f3 runs C → 1 |
| C–7 | Right | f1 runs C → 7 | f2 runs 7 → C |
| C–4 | Up | f2 runs C → 4 | f4 runs 4 → C |
| C–6 | Left | f3 runs 6 → C | f4 runs C → 6 |

Discovery follows the first marked edge from 0 to 1 and reaches
2 (§3.4a). Lattice x increases to the left. With no votes from
the wires (§4.2), the fixture uses §7's base order. The cycles
run clockwise on the page. The figure leaves winding unmarked.

| Cell | Face | From the head through return | Opaque fill, RGB |
|---|---|---|---|
| Lower right | f1 | 1 → C → 7 → 2 → 1 | 203, 226, 241 |
| Upper right | f2 | C → 4 → 5 → 7 → C | 225, 217, 239 |
| Lower left | f3 | 0 → 6 → C → 1 → 0 | 205, 230, 219 |
| Upper left | f4 | 6 → 3 → 4 → C → 6 | 203, 226, 241 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy top and bottom edges stand out first. The opening between them gains a centre vertex and four unsplit quads. | Pass |
| Preserves the text diagram | The self-linked image has alt text naming the empty frame and four quads at C. The italic caption identifies the inputs, rails and new edges. With the image hidden, Text diagram reveals both original sketches, including the perimeter reuse and counts. Closing it leaves the caption and triangulation paragraph visible. | Pass |
| Keeps only needed text | The two headings distinguish input and result. Repeating 0–7 lets a reader follow the same paths in either panel. C names the sole new vertex. The caption handles the roles and counts. | Pass |
| Identifies each label's target | Each number sits outside its own dot, clear of the edges. C sits just above and right of the junction, far from the other three corners of that quad. The two headings clear the top row of numbers. No leaders are needed. | Pass |
| Uses spatial information | The aligned frames put 6 opposite 7 and 1 opposite 4. Only the lower view joins those pairs through C, showing which cells share each edge. | Pass |
| Shows the correct topology | Eight dots and eight edges survive in place. The lower panel adds C, four edges, four faces and sixteen loops. The tables above trace each shared edge and closed face. Nothing disappears. | Pass |
| Explains displaced geometry | Both panels look down from +z with the same scale. There are no displaced elements or insets. | N/A |
| Distinguishes different relationships | In grayscale the horizontal inputs remain darker and thicker than the rails. The solid lines from C separate even the nearly equal grey fills. The caption identifies the heavy strokes without a key. | Pass |
| Controls overlap | The narrowest gaps are under the bottom dots and beside C. The central dot is wider and darker than the four edges it joins. There are no free crossings or overlaid loop strokes. See measurements below. | Pass |
| Keeps identities and style consistent | **Identity.** All perimeter numbers keep their dots and neighbours. **Style.** Dots, thin strokes, headings and opaque tints match [RM.57](edgenet-fill-grid.md). Blue repeats on opposite cells. The heavier input strokes stay fixed as the caption explains. | Pass |
| Fits the document | At 358 and 893 CSS px wide, both panels fit without clipping. The empty area shows the whole unfilled opening. The caption keeps each path together above the disclosure. | Pass |
| Reads on a phone | At 390 CSS px the slim 1 is separate from the vertical edge above it in After. Both rails and the dot at C remain legible without zoom or horizontal scrolling. Only the expanded sketch scrolls sideways, by 144 CSS px. | Pass |

## Clearance measurements

In the grayscale captures, pixels below 170 in luma count as marks.
The gap below each bottom dot and the gap from C to the vertical
edge each span 12 clear device pixels on the phone (6 CSS px)
and 15 on desktop. C clears the horizontal edge by 7.5 and 18 CSS px
respectively. The input strokes span 3 and 7 CSS px, the left
rail 1.5 and 5, and the vertical edge at C 2 and 5.

## Automated checks

The packed light scene matches the fixture and all eleven source
snapshots. The check covered the shared positions, endpoints,
highlights, all 19 text objects, face heads and opposite uses
of each new edge. The PNG matches both the exported and placed
WebPs pixel for pixel.

The strict site build passed. The original introductory fence
matches byte for byte. All 15 code blocks, three tables and
previous links survive. Opening and closing the disclosure at
both widths toggles only the introductory sketch.

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identify the input | Empty frame | Centred above 4 | Keep |
| 0 | Upper | Start the perimeter walk | Lower left corner | Below dot | Keep |
| 1 | Upper | Count both bottom edges | Bottom midpoint | Below dot | Keep |
| 2 | Upper | Change from side to right rail | Lower right corner | Below dot | Keep |
| 3 | Upper | Meet the left rail | Upper left corner | Above dot | Keep |
| 4 | Upper | Count both top edges | Top midpoint | Above dot | Keep |
| 5 | Upper | Meet the right rail | Upper right corner | Above dot | Keep |
| 6 | Upper | Trace 0–6–3 | Left midpoint | Left of dot | Keep |
| 7 | Upper | Trace 2–7–5 | Right midpoint | Right of dot | Keep |
| After | Lower | Identify the result | Filled frame | Centred below divider | Keep |
| 0 | Lower | Confirm the return from 6 | Lower left corner | Below dot | Keep |
| 1 | Lower | End the downward edge from C | Bottom midpoint | Below dot | Keep |
| 2 | Lower | Close the lower right quad | Lower right corner | Below dot | Keep |
| 3 | Lower | Trace 6–3–4 | Upper left corner | Above dot | Keep |
| 4 | Lower | End the upward edge from C | Top midpoint | Above dot | Keep |
| 5 | Lower | Trace 4–5–7 | Upper right corner | Above dot | Keep |
| 6 | Lower | End the leftward edge from C | Left midpoint | Left of dot | Keep |
| 7 | Lower | End the rightward edge from C | Right midpoint | Right of dot | Keep |
| C | Lower | Locate the new vertex shared by all four faces | Centre junction | Just above and right of dot | Keep |

## Sign-offs

The illustration-reviewer passed all eleven applicable checks
at T3 and retained all 19 labels. Displaced geometry does not apply.
The doc-reviewer confirmed that the fixture, figure, alt text,
caption and original sketch agree with the introduction, §§1–4
and §7. Both reviewers checked all eleven page captures.
