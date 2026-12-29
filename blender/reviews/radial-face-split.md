# RM.07 Face split

**Visual verdict — ready.** On 2026-12-29 the illustration reviewer passed
all 12 checks and kept all 13 label occurrences. Automated scene checks
are recorded separately.

## Reading task and sizes

In [§8.3, Split Face, Make Edge](../../RADIAL_EDGE_STRUCTURE.md#83-split-face-make-edge-sfme),
which half keeps `F`, and how can both triangles wind clockwise while
sharing the new diagonal? Start with the blue face above the diagonal
and trace its return to v0.

The reviewer inspected
[radial-face-split-light.webp](../../assets/illustrations/radial-face-split-light.webp)
at 1440 × 2160, the 780 × 1170 phone copy and six built-page captures at
390 × 844 and 1440 × 1510 CSS px. The grayscale check used the 712-device-pixel
artwork from the phone page. The reference was [RM.06](radial-edge-split.md).

## Face walks

| Panel | Clockwise boundary from first loop | Fixture loops |
|---|---|---|
| Before `F` | v0→v1→v2→v3→v0 | L0→L1→L2→L3→L0 |
| After `F` | v0→v1→v2→v0 | L0→L1→d2→L0 |
| After `f2` | v3→v0→v2→v3 | L3→d0→L2→L3 |

`L0` and `L1` stay with `F`. `L3` and `L2` transfer to `f2`. New `d2` runs
v2→v0 on `F` and `d0` runs v0→v2 on `f2`. The fixture's radial walk from
entry is d0→d2→d0. The figure draws no entry pointer or radial link.

## Checklist

| Check | Evidence | Result |
|---|---|---|
| Supports the passage | One gray diagonal separates upper-right `F` from lower-left `f2`. The adjacent arrows point opposite ways. | Pass |
| Preserves the text diagram | The WebP links to itself and has descriptive alt text and one italic caption. The collapsed `<details markdown>` with `<summary>Text diagram</summary>` preserves the fence verbatim before “Radial entries”. The ASCII gives endpoints, halves and radial length. The caption gives all three closed walks and the directed pair. | Pass |
| Keeps only needed text | Headings distinguish states, repeated vertex names let readers retrace each walk, and face names identify the survivor and addition. | Pass |
| Identifies each label's target | All eight vertex names sit outside the mesh and align with dark outer points. All three face names lie inside their own inset boundary. No leaders are needed. | Pass |
| Uses spatial information | The aligned outer corners make the one new diagonal and the redistribution of top/right and left/bottom sides easy to locate. | Pass |
| Shows the correct topology | The walks above account for all four surviving vertices, four perimeter edges and their loops. The split adds one diagonal, one face and two loops. Nothing is removed. | Pass |
| Explains displaced geometry | Each closed inset parallels its face. At v0 and v2 the separate dots lie on the correct sides of the gray diagonal. Faint continuations reach the next inset corners. | Pass |
| Distinguishes different relationships | In grayscale the gray diagonal without an arrowhead, smaller inset starts, arrowheads and face names distinguish both uses even where tints look similar. There is no key or other link type. | Pass |
| Controls overlap | Perpendicular to the diagonal in the 2× phone capture, each arrowhead clears the edge by about 4 device px. Opposing bold strokes remain about 23 device px apart at the heads and 34–35 at midspan. Lower vertex labels clear their dots by about 10 device px. No crossings or text collisions. | Pass |
| Keeps identities and style consistent | **Identity** — v0 through v3 stay aligned and `F` stays blue. **Style** — opaque blue `#CBE2F1` and lavender `#E1D9EF`, neutral mesh, inset dots and solid arrowheads match RM.06. Here the caption follows every side, so every use is bold. | Pass |
| Fits the document | The artwork spans about 891 CSS px on desktop and 356 on the phone. It fits after the inverse with a single caption below. No clipping or excess margins. | Pass |
| Reads on a phone | At 390 × 844, `f2`, the faint continuation toward v2 and both diagonal starts remain legible. All three walks fit without zoom or sideways scrolling. Expanded ASCII alone scrolls inside its code box. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Input state | Isolated heading | Above quad | Keep |
| v0 | Before | First corner | Upper-left outer dot | Above | Keep |
| v1 | Before | First turn | Upper-right outer dot | Above | Keep |
| `F` | Before | Original face | Blue interior | Center | Keep |
| v3 | Before | Return corner | Lower-left outer dot | Below | Keep |
| v2 | Before | Split endpoint | Lower-right outer dot | Below | Keep |
| After | Lower | Result state | Isolated heading | Below divider | Keep |
| v0 | After | Shared endpoint and `F` start | Upper-left outer dot, clear of both starts | Above | Keep |
| v1 | After | Turn on `F` | Upper-right outer dot | Above | Keep |
| `F` | After | Survivor | Blue triangle | Upper right, inside inset | Keep |
| `f2` | After | New face | Lavender triangle | Lower left, inside inset | Keep |
| v3 | After | First corner of `f2` | Lower-left outer dot | Below | Keep |
| v2 | After | Shared endpoint and `d2` start vertex | Lower-right outer dot, clear of both starts | Below | Keep |

SPDX-License-Identifier: CC0-1.0
