# RM.11 Beautify Fill entry

**Visual verdict — ready.** On 2026-12-29 the illustration reviewer
passed all 12 checks and kept all 11 label occurrences.

## Reading task and sizes

How does the radial entry of e name the four corners in
[Beautify Fill §2](../../operators/BEAUTIFY_FILL.md#2-the-structural-picture)?
Start at the open pointer. The upper loop starts at v2 and runs to v4.
Its apex is v1. The lower loop starts at v4 and its apex is v3.

The reviewer inspected [beautify-entry-light.webp](../../assets/illustrations/beautify-entry-light.webp)
and its source PNG at 1440 × 2250, the 780 × 1219 phone PNG, the built
figure, caption and disclosure at 390 × 844 CSS px (2×) and 1440 × 1860
CSS px (1×), and the grayscale phone crop `gray390.png`. The references
were [RM.10 Beautify Fill AREA](beautify-area.md) and
[RM.09 Loop reverse](radial-loop-reverse.md).

## Walks and identities

The boundary follows v1→v2→v3→v4→v1 in both views. Before, the radial
walk on e is `upper2→lower4→upper2`. The filled arrows mark the first
step in each input face walk. After shows only which vertices the new
faces connect.

| View | Face | Corners | Loops in the fixture |
|---|---|---|---|
| Before | Upper | v2→v4→v1→v2 | upper2→upper4→upper1→upper2 |
| Before | Lower | v4→v2→v3→v4 | lower4→lower2→lower3→lower4 |
| After | Left | v1→v2→v3→v1 | left1→left2→left3→left1 |
| After | Right | v4→v1→v3→v4 | right4→right1→right3→right4 |

## Checklist

| Check | Evidence | Result |
|---|---|---|
| Supports the passage | The open pointer selects the upper start at v2. Its rightward arrow identifies v4, leaving v1 above and v3 below as the two apexes. | Pass |
| Preserves the text diagram | The WebP links to itself. The alt text gives both closed input walks. The italic caption explains the pointer and filled arrows, and like the prose makes the result conditional on rotation. The unchanged fence in the collapsed `<details markdown>` with `<summary>Text diagram</summary>` gives both triangle pairs. | Pass |
| Keeps only needed text | The headings distinguish current and candidate splits. The entry label selects one use of e. Repeated vertex names let readers match each new triangle to the original corners. | Pass |
| Identifies each label's target | Each vertex name sits outside the outline beside a single dot. The entry label and its pointer stand apart from the heading and the names. | Pass |
| Uses spatial information | The two diamonds align at equal scale. The dark horizontal v2–v4 becomes the vertical v1–v3 while all four sides stay fixed. | Pass |
| Shows the correct topology | The walks above close on their starting corners. If e rotates, e13 replaces e and the left and right faces and their six loops replace the upper and lower faces and their loops. Only Before marks an entry. | Pass |
| Explains displaced geometry | Each faint inset runs parallel to its triangle's sides. Matching corners locate the two start dots on opposite sides of e. The caption identifies the dots as the starts of the directed uses. | Pass |
| Distinguishes different relationships | In grayscale the open black pointer, two dots with opposing filled heads, faint return chevrons and heavy diagonal remain distinct. The caption keys the marks. | Pass |
| Controls overlap | In the 2× phone crop, columns 232–479 at gray levels below 155 give at least 44 device rows between the two loop strokes. The upper head clears e by 13 rows at x=441 and the lower by 12 at x=269. The pointer crosses v1–v2 without a dot and stops clear of the inset above the upper start. Both v4 labels clear their dots by 17 device px. | Pass |
| Keeps identities and style consistent | **Identity** — v1 through v4 stay at the same tips. **Style** — the opaque lilac and blue input faces and green and blue candidates match RM.10. The caption explains that tints distinguish faces within each view. The dots, filled arrows and open entry pointer match RM.09. | Pass |
| Fits the document | At both widths the image fits between the prompt to name the corners and the radial entry paragraph. The headings and outermost labels clear the frame. | Pass |
| Reads on a phone | At 390 CSS px the pointer tip and faint return chevrons remain traceable in the 356 CSS px artwork. Both views fit without zoom or sideways scrolling. Only the opened ASCII scrolls inside its box. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Current split | Isolated heading | Centered above v1 | Keep |
| entry | Before | Selects the radial entry | Open pointer aims at the upper start dot | Above left, clear of v1 and the heading | Keep |
| v1 | Before | Entry face apex | Top dot | Upper right of the top tip | Keep |
| v2 | Before | Start of the upper loop | Left endpoint of e | Left of its dot | Keep |
| v3 | Before | Other apex | Bottom dot | Lower right of the bottom tip, above the divider | Keep |
| v4 | Before | Start of the lower loop | Right endpoint of e | Right of its dot | Keep |
| After | Lower | Candidate split | Isolated heading | Centered below the divider, above v1 | Keep |
| v1 | After | Upper endpoint of v1–v3 | Top dot on the vertical diagonal | Upper right of the top tip | Keep |
| v2 | After | Left apex | Only left dot | Left of its dot | Keep |
| v3 | After | Lower endpoint of v1–v3 | Bottom dot on the vertical diagonal | Lower right of the bottom tip, inside the frame | Keep |
| v4 | After | Right apex | Only right dot | Right of its dot | Keep |

## Automated checks

The full PNG and WebP differed at zero pixels. The saved light scene
passed verification with 49 objects across both states. All 11 embedded
source files matched disk.

SPDX-License-Identifier: CC0-1.0
