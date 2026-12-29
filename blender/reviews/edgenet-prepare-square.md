# RM.59 Edge-Net Prepare square

## Reading task

Which edge closes the single chain in
[Edge-Net Prepare §5.1](../../operators/EDGENET_PREPARE.md#51-one-chain-one-connecting-edge)?
Follow the three sides from a at bottom left to b at top left,
then find the new wire in the lower panel. Check both ends of
that wire and the empty square it closes.

The review covered the 1440 × 2880 PNG and
[light WebP](../../assets/illustrations/edgenet-prepare-square-light.webp),
the 780 px preview and eleven captures of the built page.
At 390 × 844 and 1440 × 2100 CSS px the captures show the figure
in colour and grayscale, the caption and the disclosure open
and closed with the image hidden. One more phone capture shows
the right end of the expanded sketch.

## Chain and bridge

The unit square uses vertices 0–3 of
`Fixture::three_sides_of_square(1.0)` in order. In the drawing
only the two free ends have labels. The fixture IDs v1 and v2
identify the lower and upper right corners.

| Edge | Stored pair | Side | Panels |
|---|---|---|---|
| e01 | (a, v1) | bottom | both |
| e12 | (v1, v2) | right | both |
| e23 | (v2, b) | top | both |
| e03 | (a, b) | left | After |

Before, follow a–v1–v2–b. After, follow a–v1–v2–b–a.
The last step crosses the bridge from b back to a. The bridge
itself stores a first and b second, as §5 specifies.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Compare the gap between a and b above with the single heavy stroke below. Both panels show four corner dots and an empty interior. | Pass |
| Preserves the text diagram | The self-link has alt text locating the gap and the new wire. The italic caption explains the square and the bend in the sketch. With the image hidden, the unchanged sketch shows the three original links and the return between the same ends. Only the sketch toggles. The one-edge exception and §5.2 remain visible. | Pass |
| Keeps only needed text | Before and After identify the two stages. The two endpoint names in each view connect the marks to the sketch. The two interior vertices of the chain need no names in the drawing. | Pass |
| Identifies each label's target | Each letter is left of its own dot, clear of the adjacent horizontal stroke and the new vertical stroke. The headings sit centrally above their squares. No leaders are needed. | Pass |
| Uses spatial information | A fixed plan view leaves the missing side clear. Following the two right corners puts the free ends directly above one another. The new side joins those ends without a bend. | Pass |
| Shows the correct topology | The four vertices and three input wires survive. The closed walk above adds only e03. No intermediate dot, diagonal, face or loop appears. Nothing is removed. | Pass |
| Explains displaced geometry | Neither panel displaces any geometry or uses an inset. The caption explains the routing of the return stroke in the text sketch. | N/A |
| Distinguishes different relationships | In grayscale the added wire is darker and wider than the three original sides. The endpoint dots extend beyond its width. The interior stays the same colour as the background. No key is needed. | Pass |
| Controls overlap | The closest gap is between the divider and After. The lower b remains separate from the end of the heavy stroke. Strokes meet only at corner dots and never cross. See the measurements below. | Pass |
| Keeps identities and style consistent | **Identity.** Both letters, four dots and three original strokes keep their positions. **Style.** The headings, wire strokes and vertex dots match [RM.57](edgenet-fill-grid.md). The sole heavy stroke marks the new wire described by the alt text and caption. Both panels remain unfilled. | Pass |
| Fits the document | At 358 and 893 CSS px wide the squares fit between the single-edge exception and the caption. All letters and corner dots clear the frame. Empty space inside both outlines shows that prepare leaves the loop without a face. | Pass |
| Reads on a phone | At 390 CSS px the smaller lowercase a and both end dots remain distinct. The entire path and return fit without zoom or sideways scrolling. Only the expanded sketch scrolls sideways, by 139 CSS px. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the input | open square | centred above top side | Keep |
| a | upper | locate the start | bottom left free end | left of dot | Keep |
| b | upper | locate the end after three sides | top left free end | left of dot | Keep |
| After | lower | identify the prepared net | closed square | centred below divider | Keep |
| a | lower | identify the first bridge endpoint | bottom left junction | left of dot | Keep |
| b | lower | identify the second bridge endpoint | top left junction | left of dot | Keep |

## Visible clearances and stroke widths

The grayscale captures give these gaps in CSS px, counting pixels
with luma below 235 as marks. Both panels have the same letter gaps.

| Gap | Phone | Desktop |
|---|---:|---:|
| Divider to After | 8 | 20 |
| b to its dot | 11 | 29 |
| a to its dot | 11.5 | 30 |

The widths below are estimates from grayscale pixel coverage.

| Stroke | Phone, CSS px | Desktop, CSS px |
|---|---:|---:|
| New left wire e03 | 3.2 | 8.0 |
| Original right wire e12 | 2.0 | 4.95 |

## Automated checks

The packed scene check verified all eleven source snapshots, fixed
vertex positions, seven depicted wire segments and the highlight on
e03 alone. Both states have empty radial cycles. Projecting the
scene geometry gives nominal widths of 3.3 and 8.3 CSS px for e03
on phone and desktop, respectively, and 2 and 5 for e12. The
nominal letter gaps are about 12 and 30 CSS px.

The PNG and WebP have identical RGB pixels. The strict site build
passed. All five code blocks, two tables and prior links survive.
The §5.1 fence matches byte for byte. The disclosure opened and
closed at both widths.
