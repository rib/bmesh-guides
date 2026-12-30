# RM.95 Holes Fill spurs

## Reading task

Which corner of the selected hexagon has two extra edges in each
input to the [overlap test](../../operators/HOLES_FILL.md#44-the-overlap-test)?
Find both faces in each mesh and match the spur to its two rows
in the visit table.

The [light WebP](../../assets/illustrations/holes-fill-spurs-light.webp)
and PNG measure 1440 × 2880. The phone preview measures 780 × 1560.
The built figure including its border measures 358 × 714 CSS px at
390 × 844 and 893 × 1784 at 1440 × 2100. I checked both widths in
colour and grayscale and opened and reclosed the sketch with images
hidden.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Follow the heavy hexagon to its contact with the outer triangle. The spur touches 3 at the left in the first input and 5 at the lower right in the second. At 5 the first mesh has only wire 5–4 onward from 0. In the second mesh 5–6 and 5–7 also count as candidates. | Pass |
| Preserves the text diagram | The self-linked image names the selection and both faces per input in its alt text. The italic caption identifies the tips. With images hidden, Text diagram opens only the original hexagon, both half-paths and the note about omitted faces. The worked example, chain continuation and four rows stay outside. | Pass |
| Keeps only needed text | The two headings identify the alternatives in table order. Each set of six numbers lets the reader follow either visit sequence without looking across the divider. The caption identifies the outer tips by position. | Pass |
| Identifies each label's target | Each heading clears the 2 below it by 7 CSS px on the phone. Numbers sit outside the heavy perimeter, each next to one dot. The upper 3 clears the line to 6 and the lower 5 sits to the left of both spur edges. | Pass |
| Uses spatial information | Compare the vertical side 2–4 in both views. The spur on 3 lies to its left. The spur on 5 lies below and to its right. The fixed inner triangle touches three selected vertices and the spur just one. | Pass |
| Shows the correct topology | Count eight dots and two filled triangles in each input. Follow the six heavy wires 0–1–2–3–4–5–0 and thin edges 0–2–4–0 in both. Trace 3–6–7–3 above and 5–6–7–5 below. Neither face uses a selected edge. The three gaps around the inner triangle remain open. The panels compare separate inputs. | Pass |
| Explains displaced geometry | Neither mesh uses displaced dots, an inset or projection guides. | N/A |
| Distinguishes different relationships | In grayscale the selected wires are darker and thicker than the thin triangle sides. The two tints look similar in gray, but one face lies inside and the other outside. The white gaps around the inner triangle remain clear. | Pass |
| Controls overlap | The tightest label is the upper 3 beside the side to 6. Its bounds clear the stroke by 4.92 CSS px on the phone. Four distinct strokes meet at its dot. No lines cross without a dot. | Pass |
| Keeps identities and style consistent | **Identity.** The six shared numbers match the sketch. Each mesh uses its own 6 and 7. The headings distinguish two inputs where the [§6.1 pentagon](../../assets/illustrations/holes-fill-pentagon-light.webp) compares input and result. **Style.** Both figures use dark dots, heavy selected edges, thin slate sides and a pale divider. At full opacity the inner triangle matches S0’s blue (#CBE2F1) and the spur S1’s lilac (#E1D9EF). Neither uses arrows or entry marks. | Pass |
| Fits the document | Both widths show the pair between the worked example and its caption. The thin vertical stroke of 1 clears the top edge of the mesh. Space below the upper hexagon keeps the mesh aligned with the lower view, where the spur reaches close to the frame. Both outer tips fit. | Pass |
| Reads on a phone | The upper 3 fits in the angle between the spur and wire 3–2. Both tips of the lower spur clear the page controls and the frame. Neither view requires zoom or sideways scrolling. The sketch and table scroll locally by 150 and 253 CSS px. | Pass |

## Match the inputs to the visit table

The table lists visits along the two half-paths. The heavy stroke
shows the selected perimeter.

- **Spur at 3.** The visit 1, 2, 3, 0, 5, 4 ends on the inner
  triangle at 4 and refuses the loop. The visit 0, 5, 4, 1, 2, 3
  reaches the spur at 3 after the triangle at 2 and accepts it.
- **Spur at 5.** The visit 0, 5, 4, 1, 2, 3 leaves the refusal
  at 2 unchanged because 3 has no face. The visit 1, 2, 3, 0, 5, 4
  ends on the triangle at 4 and refuses the loop again.

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Spur at 3 | upper | match the first two table rows | input with the left spur | centred above the mesh | Keep |
| 0 | upper | start the near path | right point of the inner triangle | right of the dot | Keep |
| 1 | upper | start the far path | other end of the seed | above and right of the top right dot | Keep |
| 2 | upper | locate the last contained corner before the spur on the second visit | top of 2–4 | above and left of the dot | Keep |
| 3 | upper | find the spur on the far path | junction of four edges | above left of the dot, between 3–6 and 3–2 | Keep |
| 4 | upper | find the first processed end of 3–4 | bottom of 2–4 | below and left of the dot | Keep |
| 5 | upper | check the single onward edge | bend between 0 and 4 | below and left of the lower right dot | Keep |
| Spur at 5 | lower | match the last two table rows | input with the lower right spur | centred below the divider | Keep |
| 0 | lower | start the near path toward the spur | right point of the inner triangle | right of the dot | Keep |
| 1 | lower | start the far path | other end of the seed | above and right of the top right dot | Keep |
| 2 | lower | find the last contained corner on the first visit | top of 2–4 | above and left of the dot | Keep |
| 3 | lower | check the corner with no face | leftmost hexagon dot | above and left, clear of 3–2 | Keep |
| 4 | lower | find the contained corner after 5 on the second visit | bottom of 2–4 | below and left of the dot | Keep |
| 5 | lower | count the three onward edges | only contact with the spur | below and left of the dot, clear of 5–6 | Keep |

## Visible clearances

For each label I bounded the ink at luma below 240 on a scale of
0 to 255 and measured from the rectangle to the nearest other mark
at the same threshold. The shortest gap runs from the lower left
of the upper 3 to side 3–6. It measures 23.26 px at full size and
4.92 and 13.93 CSS px on the phone and desktop, in both colour and
grayscale. On the phone the nearest stroke pixel is at (219, 481)
and the label starts at x = 224 and ends at y = 471. The gap
between pixel edges spans four columns and nine rows at two device
pixels per CSS pixel.

## Automated scene and page checks

`test_panel_headings` passed. The packed light file has 97 scenes,
85 published pairs and eleven source snapshots matching disk.
The fixture file keeps three samples. On reopening, RM.95 passed
`verify_pair`. The 60 objects include fourteen text marks. In each
mesh the six triangle edges have singleton radials. All six
selected wires have empty radials. Their endpoints and order
match the selection in the worked example.

The WebP matches the PNG pixel for pixel. The strict site build
passed. At both widths the sketch alone toggles and the closed
and reclosed captures match byte for byte. The 231-byte fence
and surrounding prose and table match the original.
