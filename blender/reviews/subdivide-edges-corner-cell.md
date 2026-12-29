# RM.71 Subdivide Edges corner cell

**Ready.** The illustration-reviewer passed all eleven applicable
checks and kept all 22 labels. Displacement was N/A. The doc-reviewer
confirmed the figure and text agree at both widths.

## Reading task

Which cell of G still holds both ends of a pair on F in
[Subdivide Edges §7.1.3](../../operators/SUBDIVIDE_EDGES.md#713-granularity-per-connect-not-per-face-partial-stripping-is-real)?
Follow the two shared rims through v1. Compare the single face
above with the sixteen quads below.

The [light WebP](../../assets/illustrations/subdivide-edges-corner-cell-light.webp)
and its PNG measure 1440 × 2880 px. The phone preview is 780 px
wide. The built page captures show colour, grayscale and the
open and closed disclosure with the picture hidden at 390 × 844
and 1440 × 2100 CSS px.

## Identity audit

Both panels show G’s side of the pillow. Follow its rim clockwise
from the original head at v0 through A1 → A2 → A3 → v1 → B1 →
B2 → B3 → v2 → g34 → g24 → g14 → v3 → g03 → g02 → g01 → v0.
In that order each vertex starts one of the loops L0 through L15
on r0 through r15. All sixteen vertices, edges and outgoing loops
survive. The rim entries are singletons in this view.

In [§9.5.1](../../operators/SUBDIVIDE_EDGES.md#951-fully-cut-quad-the-n1-n1-grid),
take c0 at v0. Write gij for the vertex in column i and row j,
counting right and down from zero. For each bar i from 1 through 3,
the fill adds gi1, gi2 and gi3. The retained span runs from gi3 to
gi4. The three new spans start at gi0, gi1 and gi2 in order. For
each column i from 1 through 4, the three cross edges start at
gi1, gi2 and gi3 and each runs one step left.

G keeps the cell at v2. The three bars create C03, C13 and C23.
Each cross edge then creates the cell directly above it. Read the
sixteen cells below by position. Each walk starts at its head.
A fresh loop ID gives the cell and its side, N, E, S or W.

| Cell | Clockwise walk |
|---|---|
| C00 | v0 → A1 → g11 → g01 → v0 |
| C10 | A1 → A2 → g21 → g11 → A1 |
| C20 | A2 → A3 → g31 → g21 → A2 |
| C30 | A3 → v1 → B1 → g31 → A3 |
| C01 | g01 → g11 → g12 → g02 → g01 |
| C11 | g11 → g21 → g22 → g12 → g11 |
| C21 | g21 → g31 → g32 → g22 → g21 |
| C31 | g31 → B1 → B2 → g32 → g31 |
| C02 | g02 → g12 → g13 → g03 → g02 |
| C12 | g12 → g22 → g23 → g13 → g12 |
| C22 | g22 → g32 → g33 → g23 → g22 |
| C32 | g32 → B2 → B3 → g33 → g32 |
| C03 | g03 → g13 → g14 → v3 → g03 |
| C13 | g13 → g23 → g24 → g14 → g13 |
| C23 | g23 → g33 → g34 → g24 → g23 |
| G | g33 → B3 → v2 → g34 → g33 |

The 24 interior edges carry 48 fresh loops. Each radial walk
visits the other side and returns. A cross edge starts on the
cell above. Each bar starts on the left before cutting. Each
split switches sides on both resulting spans. From top to bottom
the entries therefore lie on the right, left, right and right.
The rim disks retain their anchors. At each bar’s first two
interior vertices the anchor points up after the next split.
At the third it points down.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy square at v1 draws the eye to the only cell with cuts from both rims. A3 and B1 face each other across its empty interior. | Pass |
| Preserves the text diagram | The self-link names the change and both cuts in the alt text. The italic caption gives all three decisions. With the image hidden, the prose identifies the unfilled quad and the sketch places `##` at v1. Text diagram toggles that sketch alone. The pair list stays visible. | Pass |
| Keeps only needed text | Before and After distinguish the two stages. Four corners orient each square and six cuts identify the three candidate pairs. | Pass |
| Identifies each label's target | The five top names align with individual dots. B1 through B3 align with the three right-hand cuts. The bottom two names sit directly below the end dots. | Pass |
| Uses spatial information | In both panels A3 sits one step left of v1 and B1 one step below. A2 and B2 sit two steps away in different cells after the fill. A1 and B3 are three steps away. | Pass |
| Shows the correct topology | The intact sixteen-sided face gains nine interior dots and 24 edges. Four rows of four quads leave no diagonals. Only r3, r4, cross41 and bar30 have heavy strokes. See the walks above. | Pass |
| Explains displaced geometry | Neither panel displaces geometry or uses an inset. | N/A |
| Distinguishes different relationships | In grayscale all four heavy sides remain darker and thicker than the other grid lines. Every junction has a dot. The caption explains the outline without a separate key. | Pass |
| Controls overlap | The closest gaps are below the upper v2 and v3 labels. The pale divider clears them by 8 CSS px on phone and 19 on desktop. In both panels v2 and v3 clear their dots by 8.5 and 21. A3 and B1 clear theirs by at least 10.5 and 27. The headings clear the top labels by 13 and 33. Measurements use grayscale below 128 for ink and below 235 for the divider. | Pass |
| Keeps identities and style consistent | **Identity.** All sixteen rim dots and the ten vertex names align across panels. **Style.** Opaque fills match [RM.70](rotate-edges-grid.md) at modal RGB (203, 226, 241), (225, 217, 239) and (205, 230, 219). G keeps its blue tint. The palette repeats across cells. Only the heavy outline identifies the shared cuts. | Pass |
| Fits the document | Both panels fit together at widths of 358 and 893 CSS px including borders. The open space in Before shows the intact face. All marks clear the frame. A short vertical scroll brings the full phone caption into view. | Pass |
| Reads on a phone | At 390 CSS px the small dot at B1 stays distinct from the heavy corner. The two rims and four rows are legible without zoom or horizontal scrolling. The sketch and pair list scroll 174 and 406 CSS px inside their code blocks. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Stage after rim cuts | Single face | Centred above labels | Keep |
| v0 | Upper | Start of shared rims | Top left | Above | Keep |
| A1 | Upper | Pairs with B3 | First top cut | Above | Keep |
| A2 | Upper | Pairs with B2 | Middle top cut | Above | Keep |
| A3 | Upper | Pairs with B1 | Last top cut | Above | Keep |
| v1 | Upper | Shared corner | Top right | Above | Keep |
| B1 | Upper | Pairs with A3 | First right cut | Right | Keep |
| B2 | Upper | Pairs with A2 | Middle right cut | Right | Keep |
| B3 | Upper | Pairs with A1 | Last right cut | Right | Keep |
| v2 | Upper | End of second rim | Bottom right | Below | Keep |
| v3 | Upper | Unshared corner | Bottom left | Below | Keep |
| After | Lower | Stage after grid fill | Sixteen cells | Centred below divider | Keep |
| v0 | Lower | Start of top row | Top left | Above | Keep |
| A1 | Lower | Three steps from v1 | Top dot of first bar | Above | Keep |
| A2 | Lower | Two steps from v1 | Top dot of second bar | Above | Keep |
| A3 | Lower | Dropped pair | Top left of heavy cell | Above | Keep |
| v1 | Lower | Corner touching both rims | Top right of heavy cell | Above | Keep |
| B1 | Lower | Dropped pair | Bottom right of heavy cell | Right | Keep |
| B2 | Lower | Two steps from v1 | Right endpoint of second row of cross edges | Right | Keep |
| B3 | Lower | Three steps from v1 | Right endpoint of third row of cross edges | Right | Keep |
| v2 | Lower | Cell retaining G | Bottom right | Below | Keep |
| v3 | Lower | End of left column | Bottom left | Below | Keep |

## Scene checks

The packed light scene matches both fixture snapshots and all eleven
embedded sources match disk. The pair check verified framing and
emphasis. A separate check confirmed all heads, radial entries,
disk anchors and 22 text objects. The WebP and PNG have identical
RGB pixels. The strict build retained all 90 code blocks, 32 tables
and existing links.

SPDX-License-Identifier: CC0-1.0
