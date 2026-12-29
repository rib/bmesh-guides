# RM.09 Loop reverse

**Visual verdict — ready.** On 2026-12-29 the illustration reviewer passed
all 12 checks and kept all 24 label occurrences. Automated scene checks
are recorded separately.

## Reading task and sizes

In [§8.6, Loop reverse](../../RADIAL_EDGE_STRUCTURE.md#86-loop-reverse),
which loop replaces A on v1–v2, and does the entry move? Follow the black
pointer to B's purple start dot in each panel. Only the blue winding changes.

The reviewer inspected
[radial-loop-reverse-light.webp](../../assets/illustrations/radial-loop-reverse-light.webp)
at 1440 × 2160, the 780 × 1170 phone copy and six captures of the built
page at 390 × 844 CSS px (2×) and 1440 × 1510 CSS px (1×). The review
included a grayscale check of the phone artwork and comparisons with
[RM.06](../../assets/illustrations/radial-edge-split-light.webp) and
[RM.01](../../assets/illustrations/edge-radial-light.webp).

## Walks and identities

| View | Radial walk from entry | Face 0 | Face 1 |
| --- | --- | --- | --- |
| Before | `B→A→B` | v0→v1→v2→v3→v0 · `L0→A→A'→L3→L0` | v1→v4→v5→v2→v1 · `L4→L5→L6→B→L4` |
| After | `B→A'→B` | v0→v3→v2→v1→v0 · `L0→L3→A'→A→L0` | v1→v4→v5→v2→v1 · `L4→L5→L6→B→L4` |

A stays at v1, changing from v1→v2 to v1→v0. The existing corner `A'`
at v2 changes from v2→v3 to v2→v1, taking A's radial slot. B still runs
v2→v1. All vertices, edges, faces and loops survive. None are added.

## Checklist

| Check | Answer and observation | Result |
| --- | --- | --- |
| Supports the passage | The left start moves from the bottom to the top as `A'` replaces A. Both arrows now point down. The open black pointer still picks out B. | Pass |
| Preserves the text diagram | The self-linked WebP has descriptive alt text and one italic caption. The collapsed `<details markdown>` with `<summary>Text diagram</summary>` preserves the original block, including the wrong detach-and-append entry. Its cycles rotated to B match both caption walks. The introduction gives both input boundaries, the prose explains reversal and the three-loop example remains outside. | Pass |
| Keeps only needed text | State headings, face owners and six corner labels support the winding comparison. Loop names and both entry labels distinguish replacement from reseating. | Pass |
| Identifies each label's target | Vertex names sit outside their dots. Face names sit inside the corresponding outlines. A and `A'` sit left of the blue shaft, B right of the purple shaft. Each black `entry` pointer aims up and left at B's dot. | Pass |
| Uses spatial information | Aligned v2 and v1 make opposite uses above and parallel uses below easy to compare. Only the left perimeter chevrons reverse. | Pass |
| Shows the correct topology | The walks above return to their starts. After reversal `A'` and B start at separate inset corners of the same v2. The original heads `L0` and `L4` survive. | Pass |
| Explains displaced geometry | Faint inset rectangles parallel the actual outlines. Each bold start belongs to its own face on one side of the shared gray edge. | Pass |
| Distinguishes different relationships | In grayscale, solid dot-and-arrow uses, faint return chevrons, the plain mesh line and the diagonal open pointer remain distinct. The caption identifies the pointer. There is no separate key. | Pass |
| Controls overlap | At 2× phone size each pointer tip clears B's dot by about 6 device px. The two lower arrowheads are about 22 device px apart and each clears the shared edge by about 9. The start dots have about 37 px between them. The prime clears its shaft by about 17 px. No crossings. | Pass |
| Keeps identities and style consistent | **Identity.** Vertices, face ownership, B and the entry stay fixed. Only face 0 reverses. **Style.** Opaque blue `#CBE2F1` and lavender `#E1D9EF` match RM.06, as do the starts and filled arrowheads. The black open entry pointer follows RM.01's convention and targets the visible loop dot directly. | Pass |
| Fits the document | The artwork spans about 891 CSS px on desktop and 356 on the phone. It fits after the `{1,2}` introduction with both walks on one phone caption line. No clipping or excess margins. | Pass |
| Reads on a phone | At 390 × 844 the prime on `A'`, both v2 starts and the black pointer remain clear without zoom or horizontal scrolling. Expanded ASCII alone scrolls inside its box. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Input | Isolated heading | Above quads | Keep |
| v3 | Before | Left return | Outer corner | Above left | Keep |
| v2 | Before | B starts here | Shared top point | Above center | Keep |
| v5 | Before | Right return | Outer corner | Above right | Keep |
| entry | Before | Radial start | Open pointer to B's dot | Above face 1, clear of inset | Keep |
| face 0 | Before | Owner of A | Blue interior | Left of A | Keep |
| A | Before | Departing use | Blue upward shaft | Immediately left | Keep |
| B | Before | Entry use | Purple downward shaft | Immediately right | Keep |
| face 1 | Before | Owner of B | Lavender interior | Right of B | Keep |
| v0 | Before | Face 0 head vertex | Outer corner | Below left | Keep |
| v1 | Before | A starts here | Shared bottom point | Below center | Keep |
| v4 | Before | Right winding | Outer corner | Below right | Keep |
| After | Lower | Result | Isolated heading | Below divider | Keep |
| v3 | After | Reversed turn | Same outer point | Above left | Keep |
| v2 | After | Both starts | Shared top point | Above center | Keep |
| v5 | After | Fixed return | Same outer point | Above right | Keep |
| entry | After | Entry retained | Open pointer to right dot B | Above face 1, clear of both starts | Keep |
| face 0 | After | Reversed owner | Same blue interior | Left of `A'` | Keep |
| `A'` | After | Replacement | Prime beside blue downward use | Left of shaft | Keep |
| B | After | Unchanged use | Purple downward shaft | Immediately right | Keep |
| face 1 | After | Unchanged owner | Same lavender interior | Right of B | Keep |
| v0 | After | Preserved head vertex | Same outer point | Below left | Keep |
| v1 | After | Both uses end here | Shared bottom point | Below center | Keep |
| v4 | After | Fixed path | Same outer point | Below right | Keep |

SPDX-License-Identifier: CC0-1.0
