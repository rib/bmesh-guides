# RM.06 Edge split

**Visual verdict — ready.** On 2026-12-29 the illustration reviewer passed
all 12 checks and kept all 14 label occurrences. Automated scene checks
are recorded separately.

## Reading task and sizes

In [§8.1, Split Edge, Make Vert](../../RADIAL_EDGE_STRUCTURE.md#81-split-edge-make-vert-semv),
with A as the tail, which half keeps `edge`, and where does each face gain
a corner? Follow the dark line from A–B to M–B, then the opposing inset
arrows on either side of M.

The reviewer inspected
[radial-edge-split-light.webp](../../assets/illustrations/radial-edge-split-light.webp)
at 1440 × 2160, its 780 × 1170 phone copy, five captures of the built page
at 390 × 844 and 1440 × 1510 CSS px, and the phone artwork in grayscale.

## Checklist

| Check | Answer and observation | Result |
| --- | --- | --- |
| Supports the passage | A stays left, B right. The dark span labelled `edge` shrinks to the right half. Two inset starts flank one new M. | Pass |
| Preserves the text diagram | The WebP links to itself and has descriptive alt text. One italic caption precedes a collapsed `<details markdown>` block with `<summary>Text diagram</summary>` and the original fenced block before §8.2. The diagram gives incidence and identity. The caption supplies the tail, both walks and the meaning of the two dots. No entries are drawn. | Pass |
| Keeps only needed text | State headings orient the comparison. Repeated endpoint, face and edge names establish continuity. M and `e_new` identify additions. | Pass |
| Identifies each label's target | Neutral edge names center over segment interiors, well away from vertices. The blue arrows have their own blue starts and matching face name. Both upper arrows after the split match in style while only the right mesh segment retains the dark highlight. M aligns with the single central mesh point and both inset dots. No labels touch text or strokes. | Pass |
| Uses spatial information | Aligned endpoints and equal scale show which half changes identity. Separate upper and lower tracks reveal opposite uses of each half. | Pass |
| Shows the correct topology | The four traces below show both face boundaries through their returns. All original vertices, edges, faces and loops survive. Only M, `e_new`, `tM` and `bM` are added. | Pass |
| Explains displaced geometry | Faint inset rectangles parallel their face boundaries. The caption explains the dots above and below M. Each dot starts its own outgoing arrow. | Pass |
| Distinguishes different relationships | In grayscale the thick retained edge, thin new edge, larger mesh points, inset dots, solid arrows and faint return chevrons remain distinct. No separate key or link arrows. | Pass |
| Controls overlap | At 2× phone size about 5 device px separate the `tM` arrowhead from M–B. Opposing bold uses stay about 29 device px apart across the mesh line. About 10 device px separate each inset dot from M. A clears its vertex by at least 12 device px. The edge names clear the upper shafts by over 20 device px. No crossings. | Pass |
| Keeps identities and style consistent | **Identity.** Both panels use A, B, `F_top`, `F_bot` and `edge` consistently. **Style.** Both states use opaque blue `#CBE2F1` and lavender `#E1D9EF` fills. [RM.01](../../assets/illustrations/edge-radial-light.webp) uses the same hues at 0.44 opacity for overlapping faces. Here the faces lie flat and apart. The dots, arrows and faint perimeters match the reference. The highlight follows the original edge as the alt text and caption explain. | Pass |
| Fits the document | The artwork spans about 891 CSS px at 1440 and 356 at 390. Both panels fit between the inverse and caption. The underscores and small return chevrons stay clear. No clipped artwork or excessive margins. | Pass |
| Reads on a phone | At 390 × 844, `e_new`, both starts at M and the short leftward arrow from M are legible without zoom or horizontal scrolling. Only the expanded ASCII scrolls inside its code box. The caption fits. | Pass |

## Face traces

The returns use fixture IDs for the unlabelled vertices and loops.

| State | Face | Closed vertex walk | Closed loop walk |
| --- | --- | --- | --- |
| Before | `F_top` | A→B→C→D→A | `tA→tB→tC→tD→tA` |
| Before | `F_bot` | B→A→E→G→B | `bB→bA→bE→bG→bB` |
| After | `F_top` | A→M→B→C→D→A | `tA→tM→tB→tC→tD→tA` |
| After | `F_bot` | B→M→A→E→G→B | `bB→bM→bA→bE→bG→bB` |

Before, `tA` and `bB` use `edge`. After, `tA` and `bM` use `e_new`, while
`tM` and `bB` use `edge`. The image shows no disk or radial traversal.

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Establishes input | Isolated heading | Above first mesh | Keep |
| `F_top` | Before | Owns A→B | Blue ink matches winding | Upper face interior | Keep |
| `edge` | Before | Names original | Neutral ink matches dark span | Centered over A–B, clear of arrow | Keep |
| A | Before | Tail | Left mesh point | Outside left | Keep |
| B | Before | Far end | Right mesh point | Outside right | Keep |
| `F_bot` | Before | Owns B→A | Purple ink matches winding | Lower face interior | Keep |
| After | Lower | Establishes result | Isolated heading | Below divider | Keep |
| `F_top` | After | Same upper face | Blue winding preserved | Above both edge names | Keep |
| `e_new` | After | Names fresh half | Left span alone, neutral ink | Centered over A–M, clear of upper arrow | Keep |
| `edge` | After | Names surviving half | Dark span to right of M | Centered over M–B, clear of upper arrow | Keep |
| A | After | Preserved tail | Same left point | Outside left | Keep |
| B | After | Preserved far end | Same right point | Outside right | Keep |
| M | After | One new vertex | Neutral letter aligns with central mesh point and paired starts | Below lower start, above face name | Keep |
| `F_bot` | After | Same lower face | Purple winding preserved | Lower interior below M | Keep |

SPDX-License-Identifier: CC0-1.0
