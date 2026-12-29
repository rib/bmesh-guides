# RM.30 Bevel pipe rim

## Reading task

Which rim sample does the replant visit at four segments in
[Bevel §8.5.5.5(f.6.1)](../../operators/bevel/08-05-05-05f6-pipe.md#pipe-replant-window)?
Count from B_(i−1) to B_i along chain i−1. Then walk back one edge
from B_i. The larger dot has both the chain index and the grid
index that the replant visits.

Inspected the [light WebP](../../assets/illustrations/bevel-pipe-rim-light.webp)
at 1440 × 1920 and the 780 × 1040 preview. Checked the built page
in colour and grayscale at 390 × 844 (2×) and 1440 × 2100 (1×).
Inside the border the image measures about 356 × 475 and 891 × 1188 CSS px.

## Sample positions

This view isolates a chain crossing a pipe edge on a straight
tube with a general cap and a circular profile. In the unit cell
each sample is at (sin θ, cos θ) with θ = kπ/8. All four chords
have equal length. The strict window 2 < k < 4 includes only 3.
The raw sample already lies on its station's profile.

| Chain index | Cell coordinates, rounded | Mark |
|---|---|---|
| 0 | (0, 1) | B_(i-1) |
| 1 | (0.38268, 0.92388) | k=1 |
| 2 | (0.70711, 0.70711) | k=2 |
| 3 | (0.92388, 0.38268) | Larger dot, (i,1,0) = (i-1,0,3) |
| 4 | (1, 0) | B_i |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | From B_i the heavy edge leads to the only larger dot. The lower label gives its two index triples. | Pass |
| Preserves the text diagram | Alt text identifies sample 3. The caption gives both endpoints, the count and why the sample stays fixed. The image links to itself. Text diagram opens to the original equality. The slot ranges, following parenthesis and strict window stay outside. | Pass |
| Keeps only needed text | The headings distinguish the views in the caption. The upper labels locate the first half and the end of the chain. The lower equality identifies the visited sample. | Pass |
| Identifies each label's target | B_(i-1) sits below the first dot, k=1 below the second and k=2 above and right of the third. Both B_i labels align with the endpoint. The equality sits level with the larger dot. | Pass |
| Uses spatial information | Isolating the last edge leaves the same two points aligned across views. The endpoint is one step beyond the visited sample. | Pass |
| Shows the correct topology | Four straight edges connect the five dots in table order. Below, the last edge retains both endpoints. The other three edges are outside the view. There is no closing chord, face or loop arrow. | Pass |
| Explains displaced geometry | Neither endpoint moves. The view uses the same cell coordinates, scale and panel offset throughout. | N/A |
| Distinguishes different relationships | In grayscale the heavy stroke identifies the last edge. The dot at its upper end is slightly larger and darker than B_i. The equality singles it out even without the size difference. No key is needed. | Pass |
| Controls overlap | The closest pair is the 1 in k=1 and the edge toward k=2. The nearest dark pixel centres are about 5.7 CSS px apart on the phone and 14.2 on desktop. The lower equality clears its dot by about 26 and 64 CSS px. No lines cross. | Pass |
| Keeps identities and style consistent | Both panels retain the same vertex and edge IDs on the dark stroke. As in RM.29 the ink stroke is heavier than the slate context. Only sample 3 uses the larger near-black dot. Neither view has face tints. | Pass |
| Fits the document | The lower view keeps the upper edge position and uses the cleared left side for both triples on one line. The open area above the equality corresponds to the omitted chain. At both widths the figure and caption fit together. | Pass |
| Reads on a phone | At 390 CSS px the commas and minus sign in (i-1,0,3) stay separate. The visited dot measures about 9 CSS px across and the ordinary dots about 8. The four edges and both aliases can be read without zoom or horizontal scrolling. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify complete chain | full view | above chain | Keep |
| B_(i-1) | upper | start the count | sample 0 | below and left | Keep |
| k=1 | upper | first interior sample | second dot | below | Keep |
| k=2 | upper | excluded midpoint | third dot | upper right | Keep |
| B_i | upper | end the count | sample 4 | right | Keep |
| After | lower | identify isolated edge | detail | above equality | Keep |
| (i,1,0) = (i-1,0,3) | lower | connect slot to chain | sample 3 | left of upper dot | Keep |
| B_i | lower | start the backward step | sample 4 | right of lower dot | Keep |

## Automated checks

The isolated scene passed `verify_scene.py` with 22 objects.
Checked all five coordinates, four consecutive edges, empty radial
links and entries and eight text objects in the packed light scene.
Both panels highlight only the last edge and sample 3. Its diameter
is 1.15 times the endpoint diameter. All eleven source snapshots
match disk. The strict build passed. Both page widths opened the
formula and retained the surrounding ranges.
