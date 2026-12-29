# RM.10 Beautify Fill AREA

**Visual verdict — ready.** On 2026-12-29 the illustration reviewer
passed all 11 applicable checks and kept all ten label occurrences.

## Reading task and sizes

Why does AREA prefer a–c in the opening example of
[Beautify Fill](../../operators/BEAUTIFY_FILL.md)? Compare the length
of the dark diagonal in the two views of the same diamond.

The reviewer inspected [beautify-area-light.webp](../../assets/illustrations/beautify-area-light.webp)
at 1440 × 2592, the 780 × 1404 phone copy, and the figure, caption and
expanded diagram on the built page at 390 × 844 and 1440 × 1860 CSS px.
The style reference was [RM.07 Face split](radial-face-split.md).

## Checklist

| Check | Evidence | Result |
|---|---|---|
| Supports the passage | The dark vertical b–d gives way to the visibly shorter horizontal a–c. The caption explains why the shorter perimeter at equal area improves the score. | Pass |
| Preserves the text diagram | The WebP links to itself and has descriptive alt text and an italic caption. The original fence remains in a collapsed `<details markdown>` with `<summary>Text diagram</summary>`. The text gives both splits and all four names. | Pass |
| Keeps only needed text | The two headings order the states. Repeating a through d lets the reader match the four points to the ASCII in each view. | Pass |
| Identifies each label's target | Each letter sits outside the outline beside a single dot. None needs a leader. | Pass |
| Uses spatial information | Aligned tips at equal scale show the thin left and right triangles becoming fuller upper and lower triangles. | Pass |
| Shows the correct topology | Both outlines follow a→b→c→d→a. Removing b–d and the faces a→b→d→a and b→c→d→b leaves the same four corners and sides for the new a–c and faces a→b→c→a and d→a→c→d. No loop or entry arrows appear. | Pass |
| Explains displaced geometry | Neither view displaces the geometry or uses an inset. | N/A |
| Distinguishes different relationships | In grayscale the heavier diagonal, thinner boundary and round dots distinguish the edges and their endpoints. No key is needed. | Pass |
| Controls overlap | In the 2× phone capture, about 20 device px separate the divider from “After”. The closest letter, d, clears its dot by about 22 device px. Edges meet only at dots. | Pass |
| Keeps identities and style consistent | **Identity** — a, b, c and d keep their positions. **Style** — the dots, outlines, headings and opaque pale blue and lilac match RM.07. Lilac and blue distinguish the input faces, green and blue the output faces. The caption explains that tints distinguish faces within each view. | Pass |
| Fits the document | Both viewport widths leave the outlines intact and side margins for a and c. The caption and disclosure sit before the paragraph on the radial entry. | Pass |
| Reads on a phone | At 390 CSS px, c and the lower d remain legible in the 356 CSS px artwork. Both splits fit without zoom or sideways scrolling. Only the expanded ASCII scrolls inside its box. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Input split | Isolated heading | Centered above b | Keep |
| a | Before | Left apex | Only left dot | To its left | Keep |
| b | Before | Start of the entry face's use of b–d | Top dot | To its right, clear of heading | Keep |
| c | Before | Right apex | Only right dot | To its right | Keep |
| d | Before | Other endpoint of b–d | Bottom dot | To its right, above divider | Keep |
| After | Lower | Resulting split | Isolated heading | Centered above b, below divider | Keep |
| a | After | Left endpoint of a–c | Only left dot | To its left | Keep |
| b | After | Upper apex | Top dot | To its right, clear of heading | Keep |
| c | After | Right endpoint of a–c | Only right dot | To its right | Keep |
| d | After | Lower apex | Bottom dot | To its right, clear of frame | Keep |

## Automated checks

The WebP and full PNG differed at zero pixels. The saved scene verifier
checked 34 objects across the two states.

SPDX-License-Identifier: CC0-1.0
