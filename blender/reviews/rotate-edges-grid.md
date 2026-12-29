# RM.70 Rotate Edges grid

## Reading task

Which of the five selected edges in
[Rotate Edges §5](../../operators/ROTATE_EDGES.md#5-the-selection-sweep-interaction-worked)
survives the sweep? Follow 3–4 from the left midpoint to the
centre in both panels. Check where the two heavy edges through
4 meet below.

The [light WebP](../../assets/illustrations/rotate-edges-grid-light.webp)
and PNG measure 1440 × 2880. The preview is 780 px wide.
Compare the built page in colour and grayscale at 390 × 844
and 1440 × 2100 CSS px. Hide the images and open and close
each Text diagram separately.

## Identity audit

The nine vertices stay fixed. The rim follows
0 → 1 → 2 → 5 → 8 → 7 → 6 → 3 → 0. Edges 3–4, 4–5, 4–7 and
4–8 also survive. The upper right triangles G and H retain
all six loops. Read each face from its head through the return.
Each loop ID pairs its face letter with the vertex it leaves.

| Input face | Walk | Output face | Walk |
|---|---|---|---|
| A | 0 → 1 → 4 → 0 | M | 3 → 0 → 1 → 3 |
| B | 0 → 4 → 3 → 0 | O | 3 → 1 → 2 → 3 |
| C | 1 → 2 → 5 → 1 | P | 4 → 3 → 2 → 4 |
| D | 1 → 5 → 4 → 1 | L | 5 → 4 → 2 → 5 |
| E | 3 → 4 → 7 → 3 | I | 6 → 3 → 4 → 6 |
| F | 3 → 7 → 6 → 3 | J | 7 → 6 → 4 → 7 |
| G | 4 → 5 → 8 → 4 | G | 4 → 5 → 8 → 4 |
| H | 4 → 8 → 7 → 4 | H | 4 → 8 → 7 → 4 |

With `use_ccw` false each join starts on the entry face.
Each split gives both outputs fresh face and loop IDs relative
to the input triangles. The last join consumes two intermediate
faces, N (4 → 3 → 1 → 4) and K (4 → 1 → 2 → 4).

| Removed edge | Joined faces | Split | Output halves |
|---|---|---|---|
| 3–7 | F and E | 6 → 4 | I and J |
| 1–5 | D and C | 4 → 2 | K and L |
| 0–4 | B and A | 3 → 1 | M and N |
| 1–4 | N and K | 3 → 2 | O and P |

The final radial entries on 3–4, 4–5, 4–7 and 4–8 are P4,
L5, J4 and H4. The entries on 6–4, 4–2, 3–1 and 3–2 are
J6, P2, O3 and P3. All rim entries are singletons. Every disk
retains its anchor. The centre disk starts at 3–4.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy edges above are 1–5, 3–7, 0–4, 3–4 and 1–4. Below, 3–4 remains thin beside the four new heavy edges. | Pass |
| Preserves the text diagram | The self-link names 3–4 in the alt text. With images hidden, the italic caption, original grid and round table give both groups and the refusal. The two disclosures open independently. | Pass |
| Keeps only needed text | The two headings distinguish the edge sets. Each number matches a dot to the sketch or trace. | Pass |
| Identifies each label's target | The eight outer numbers sit beyond the rim. Only 4 sits inside, next to the centre dot in each view. | Pass |
| Uses spatial information | The two aligned segments 2–4 and 4–6 meet at the centre dot. A single replacement edge from 2 to 6 would run through that vertex. | Pass |
| Shows the correct topology | Each grid has nine dots, sixteen edges and eight triangles. The lower heavy edges join 4–6, 2–4, 1–3 and 2–3. The tables give all face walks and replacements. | Pass |
| Explains displaced geometry | No displaced marks or insets. | N/A |
| Distinguishes different relationships | Heavy dark strokes stand out in grayscale against thin edges. The divider touches neither mesh. No key is needed. | Pass |
| Controls overlap | At grayscale threshold 128, label 1 clears its dot by 7 CSS px on phone and 17 on desktop. Label 4 clears 3–4 by at least 9 and 22. A vertical cut 24% of the way from 3 toward 1 shows 10.5 and 27 between 3–2 and 3–1. Strokes meet only at dots. | Pass |
| Keeps identities and style consistent | **Identity.** All dots align. Label 4 sits northwest above and southwest below to avoid new diagonals. **Style.** The opaque fills match [RM.69](rotate-edges-diamond.md) at modal RGB (203, 226, 241), (225, 217, 239) and (205, 230, 219). G and H keep their tints. The caption assigns the two edge groups by stroke weight. | Pass |
| Fits the document | Both panels fit together at 358 and 893 CSS px including borders. A short vertical scroll reveals the full phone caption. The round table stays outside the disclosure. | Pass |
| Reads on a phone | At 390 CSS px the thin 3–4 and the two heavy edges from 3 to the bottom row remain distinct without zoom or sideways scrolling. The original grid scrolls inside its code block. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Selection | All five inputs | Centred above grid | Keep |
| 0 | Upper | Start of 0–4 | Bottom left | Left | Keep |
| 1 | Upper | Two inputs | Bottom midpoint | Below | Keep |
| 2 | Upper | Reference for 2–3 | Bottom right | Right | Keep |
| 3 | Upper | Start of 3–4 and 3–7 | Left midpoint | Left | Keep |
| 4 | Upper | Three inputs | Centre | Northwest | Keep |
| 5 | Upper | End of 1–5 | Right midpoint | Right | Keep |
| 6 | Upper | Reference for 4–6 | Top left | Left | Keep |
| 7 | Upper | End of 3–7 | Top midpoint | Above | Keep |
| 8 | Upper | End of untouched 4–8 | Top right | Right | Keep |
| After | Lower | Result | All four new edges | Centred below divider | Keep |
| 0 | Lower | Lost diagonal | Bottom left | Left | Keep |
| 1 | Lower | End of short edge from 3 | Bottom midpoint | Below | Keep |
| 2 | Lower | End of long edge from 3 | Bottom right | Right | Keep |
| 3 | Lower | Surviving 3–4 | Left midpoint | Left | Keep |
| 4 | Lower | Joint on 2–4–6 | Centre | Southwest | Keep |
| 5 | Lower | Lost 1–5 | Right midpoint | Right | Keep |
| 6 | Lower | End of 4–6 | Top left | Left | Keep |
| 7 | Lower | Lost 3–7 | Top midpoint | Above | Keep |
| 8 | Lower | End of untouched 4–8 | Top right | Right | Keep |

## Scene checks

The packed light scene matches both fixture snapshots. The pair
check verified framing and stroke emphasis. A separate check
confirmed all heads, radial entries, disk anchors, twenty text
objects and eleven packed sources. The PNG and WebP have
identical RGB pixels.

SPDX-License-Identifier: CC0-1.0
