# RM.31 Bevel profile samples

## Reading task

Which side of the chord joining (0,1) to (1,0) contains the middle
sample in [Bevel §8.6.1](../../operators/bevel/08-06-00-profile-sampling.md#861-the-cross-section-curve-the-superellipse-family)?
Match the two endpoints across the views. Compare the two coordinates
at each bend with 0.5.

Inspected the [light WebP](../../assets/illustrations/bevel-profile-samples-light.webp)
at 1440 × 2160 and the 780 × 1170 preview. Checked the built page in
colour and grayscale at 390 × 844 (2×) and 1440 × 2100 (1×). Inside
the border the image measures about 356 × 534 and 891 × 1337 CSS px.

## The two chains

At profile 0.1 the solver reflects the working sample in step 5
of §8.6.4 to emit (m,m) with m = √0.1. At profile 0.5 the
circular shortcut uses θ = π/4, giving m = 1/√2. Step 1 lists
both values as a numerical check. The coordinate sums locate the
bends relative to u + v = 1. The displayed middle coordinates
are rounded.

| Panel | Profile | Order in the unit cell | 2m |
|---|---|---|---|
| Before | 0.1 | (0,1) → (0.31623,0.31623) → (1,0) | ≈ 0.63246 |
| After | 0.5 | (0,1) → (0.70711,0.70711) → (1,0) | ≈ 1.41421 |

Each view has two straight chords. The endpoints keep their IDs.
The lower chain has its own middle vertex and two new edges.
Neither chain closes.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The bend above sits toward the origin from the line between endpoints. The bend below sits toward (1,1). The coordinate sums confirm the change of side. | Pass |
| Preserves the text diagram | The image links to itself. Its alt text locates both bends and the italic caption gives the settings. The equation and domain remain visible in the opening definition. Text diagram opens to the unchanged equation and both ordered chains. | Pass |
| Keeps only needed text | The headings identify the profiles named in the caption. Three pairs per view account for every sample. | Pass |
| Identifies each label's target | The short pairs sit to the outside of their endpoints. The five-place values lie beside the only bends, above and right of the upper dot and below and left of the lower dot. | Pass |
| Uses spatial information | The matching endpoints make the change in slope visible. The upper chain starts steeply and ends shallowly. The lower one starts shallowly and ends steeply. | Pass |
| Shows the correct topology | Three dots and two edges follow each sequence in the table. There is no direct edge between endpoints, fill or winding glyph. | Pass |
| Explains displaced geometry | The two views use the same unit cell, scale and orientation. No inset or displaced marks. | N/A |
| Distinguishes different relationships | The positions, dot sizes and labels distinguish the middle samples in grayscale. There is no colour key. | Pass |
| Controls overlap | The upper (1,0) label clears the divider by 11 CSS px on the phone and 28 on desktop. The closest label to a chord is the upper middle pair. The nearest dark pixel centres there are about 13.2 and 33.1 CSS px apart respectively. Neither chain crosses itself. | Pass |
| Keeps identities and style consistent | Both endpoints keep their dots, labels and positions. As in RM.30 the slate edges connect samples. Only the middle dot in each view is enlarged. Neither view uses face tints. | Pass |
| Fits the document | Both panels and their caption fit at each width. The long values use the space between the two chords. The separate solution for v follows the disclosure. | Pass |
| Reads on a phone | At 390 CSS px the two final digits of 0.70711 stay distinct. The six labels fit without zoom or sideways scrolling. Both chains fit within the expanded text panel. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | select profile 0.1 | concave chain | above chain | Keep |
| (0,1) | upper | start the comparison | first dot | left | Keep |
| (0.31623,0.31623) | upper | locate concave sample | middle dot | above right | Keep |
| (1,0) | upper | establish endpoint chord | last dot | right | Keep |
| After | lower | select profile 0.5 | circular chain | above chain | Keep |
| (0,1) | lower | match start | first dot | left | Keep |
| (0.70711,0.70711) | lower | locate circular sample | middle dot | below left | Keep |
| (1,0) | lower | match end | last dot | right | Keep |

## Automated checks

The isolated scene passed `verify_scene.py` with 20 objects. Checked
the packed coordinates, edge endpoints, distinct middle and edge IDs,
empty radial links and eight text objects. Both middle samples satisfy
2m^r = 1 within 10⁻¹⁴. All eleven source snapshots match disk. The
strict build passed. At both widths the equation remained in the
introduction and both chains appeared in the expanded disclosure.
