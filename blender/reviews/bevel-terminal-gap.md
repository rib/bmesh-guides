# RM.22 Bevel terminal gap

## Reading task

Which edge of the fill triangle in
[Bevel §8.3.0.2.2](../../operators/bevel/08-03-00-02-terminal-fill.md#83022-the-boundary-open-fan-terminal-same-ring-same-fill-no-special-case)
spans the gap? Find the empty quarter before the cut and count the
directed uses beside each of the three edges afterward.

Inspected the [light WebP](../../assets/illustrations/bevel-terminal-gap-light.webp)
at 1440 × 2820 px and the 780 × 1528 phone copy. In the built page the
image measures 356 × 697 CSS px inside the border at 390 × 844 (2×)
and 891 × 1745 CSS px at 1440 × 2100 (1×). Checked both in color
and grayscale.

## Incidence and winding

Looking from outside mirrors the text diagram horizontally. Walk
counterclockwise at v from leg_a through E, leg_b and leg_c back to
leg_a. The intervening sectors hold f1, f2, f3 and the gap. E lies
between f1 and f2. The fixture uses N, W, S and R for the top, left,
bottom and right ends of the spokes.

| Face | Before | After |
|---|---|---|
| f1 | v → N → NW → W → v | start → N → NW → A → start |
| f2 | v → W → SW → S → v | end → B → SW → S → end |
| f3 | v → S → SE → R → v | leg → end → S → SE → R → leg |
| strip | — | end → start → A → B → end |
| fill | — | start → end → leg → start |

The six outer vertices N, NW, SW, S, SE and R stay fixed. At the
left crop A and B replace W. The cut removes E and v. Shortened
leg_a, leg_b and leg_c meet start, end and leg respectively.
Three rebuilt faces replace the original faces and loops. The strip
adds two long sides and the crop edge A–B. The fill adds three edges.

| Fill use | Neighbor use | Radial count |
|---|---|---|
| start → end | strip, end → start | 2 |
| end → leg | rebuilt f3, leg → end | 2 |
| leg → start | none | 1 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy edge below borders the same empty quadrant as the two exposed legs above. Only one arrow follows that edge. | Pass |
| Preserves the text diagram | The image links to itself. Alt text and italic caption identify the exposed edge. The collapsed Text diagram opens to the complete 2,891-byte fence with the plan, sectors, ring and radial table. | Pass |
| Keeps only needed text | The headings separate the stages. Eight names locate the input spokes, center and sectors. Five names identify the ring vertices and two neighbors. | Pass |
| Identifies each label's target | Each spoke name lies beside its midpoint. Each vertex name sits by a dark dot. The lower f3 is inside the clipped face, beyond the sloping arrow. | Pass |
| Uses spatial information | The empty quadrant stays on the right above leg_c. Follow its lower edge to leg, then follow the heavy edge to start. | Pass |
| Shows the correct topology | The walks above account for the three faces at v and all five after the cut. Of the three triangle sides, two have opposite uses and one has no neighbor. | Pass |
| Explains displaced geometry | Each small inset dot belongs to the nearest mesh corner on its own face. The strip and f3 show faint chevrons on their remaining sides. The caption explains the mirrored view and the five bold uses. | Pass |
| Distinguishes different relationships | In grayscale the heavy edge still has white space outside, unlike the two shared sides. Dark filled arrows with starting dots remain distinct from the pale open chevrons. | Pass |
| Controls overlap | The smallest phone gap beside a shared side is 4.5 CSS px at the strip arrowhead. The lone arrow beside the heavy edge clears it by about 4.25 CSS px. The closest label, leg, clears its dot by over 5 CSS px. No strokes cross. | Pass |
| Keeps identities and style consistent | **Identity.** Each rebuilt sector keeps its name and tint. Strip and fill have distinct face IDs. **Style.** RM.20 uses the same opaque blue #CBE2F1, lavender #E1D9EF and green #CDE6DB. Blue repeats on strip and f3, lavender on fill and f1. Each pair meets only at a vertex. Heavy strokes mark E before and the exposed side after, as the caption explains. | Pass |
| Fits the document | The same crop in both panels leaves the gap visible. The five inset dots remain distinct. The caption and disclosure follow the full image at both widths. | Pass |
| Reads on a phone | The underscore in leg_c stays clear of the horizontal spoke. All five arrows and the letters on the three legs are readable without zoom or lateral scrolling. | Pass |

## Label inventory

Gaps are in CSS px, phone / desktop, from each text bounding box
to the nearest mark. On grayscale captures use ink below 185/255
and divider below 235/255. Scan perpendicular to the edges across
the full arrow spans. On start–end the strip and fill arrows clear
the edge by 4.5 / 12 and 5 / 12 respectively. Along end–leg both
arrows clear the edge by about 4.9 / 11.5 or more. The exposed
leg–start edge has about 4.25 / 10 clear.

| Text | Panel | Value | Clarity | Position and gap | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identify input | Above patch | Top center, 20 / 51 | Keep for stage |
| v | Upper | Locate terminal | Beside central dot | Upper right of dot, 7 / 16 | Keep for spoke origin |
| leg_a | Upper | First flank | Beside north spoke | Right of midpoint, 14.5 / 36 | Keep for start |
| E | Upper | Beveled edge | Between f1 and f2 | Above midpoint, 8 / 20 | Keep for strip location |
| leg_b | Upper | Second flank | Beside south spoke | Right of midpoint, 13.5 / 35 | Keep for end |
| leg_c | Upper | Nonadjacent leg | Along right spoke | Above midpoint, 5.5 / 13 | Keep for gap |
| f1 | Upper | First sector | Above E | Upper left face, 47 / 117 | Keep for E incidence |
| f2 | Upper | Second sector | Below E | Lower left face, 60.5 / 152 | Keep for E incidence |
| f3 | Upper | Last occupied sector | Right of leg_b | Lower right face, 36.5 / 91 | Keep for comparison |
| After | Lower | Identify result | Below divider | Centered, 7.5 / 19 | Keep for stage |
| start | Lower | First ring corner | Upper end of strip | Right of dot, 11 / 29 | Keep for walk |
| end | Lower | Second ring corner | Lower end of strip | Below left of dot, 8.5 / 21 | Keep for join |
| leg | Lower | Third ring corner | Tip of triangle | Above right of dot, 5.2 / 13.9 | Keep for exposed side |
| strip | Lower | First neighbor | Inside quad | Left of vertical arrows, 47 / 118 | Keep for reverse use |
| f3 | Lower | Second neighbor | Inside pentagon | Below sloping arrows, 35.4 / 89 | Keep for reverse use |

## Automated checks

All 22 topology tests passed. Blender 5.3.0 verified the isolated
94-object scene and all 24 packed scenes. Checked the 11 embedded
sources against disk, all 15 labels, the five arrow owners and
starts, and the radial members of the three fill edges. The strict
site build passed. At both widths the link targets the WebP, the
caption uses emphasis and the closed disclosure opens on click.

## Review decisions · 2026-12-29

- **Illustration reviewer — Pass.** All twelve checks pass. Keep
  all fifteen labels. The eight face walks, grayscale readability
  and measured clearances agree with the captures at both widths.
- **Document reviewer — Ready.** The mirrored spoke order, five
  directed uses and radial counts of 2, 2 and 1 agree with the
  fixture, caption, text diagram and table at both widths.

SPDX-License-Identifier: CC0-1.0
