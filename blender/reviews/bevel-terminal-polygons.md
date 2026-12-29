# RM.23 and RM.24 Bevel terminal polygons

## Reading task

Which leg follows end and which returns to start when the terminal
fill stays whole? Compare the two one-segment examples in
[Bevel §8.3.0.2](../../operators/bevel/08-03-00-02-terminal-fill.md#terminal-leg-numbering).
Each image shows a separate terminal. Read the isolated ring above
and the corresponding face below, looking from outside.

Inspected both light WebPs at 1440 × 2112 px and both phone copies at
780 × 1144 px. Each image inside the page border measures 356 × 522
CSS px at 390 × 844 (2×) and 891 × 1307 CSS px at 1440 × 2100 (1×).
Checked both page sizes in color and grayscale.

## RM.23 · [Quad](../../assets/illustrations/bevel-terminal-quad-light.webp)

The valence-five ring runs start → end → leg_1 → leg_2 → start.
All four vertices and edges e0 through e3 survive in place. Adding
one quad gives each edge one use, L0 through L3 in the same order.
Nothing is removed. The face has no centre vertex or diagonal.

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The right side closes the walk from leg_2 to start. Nothing joins leg_2 to end. | Pass |
| Preserves the text diagram | The self-link, alt text and italic caption precede a collapsed Text diagram. Its 805 bytes give the walk, one-quad result and warning against the wrong diagonal. | Pass |
| Keeps only needed text | Two headings identify the stages. Four names per stage identify the flanks and both leg vertices. | Pass |
| Identifies each label's target | The top names sit above their own corners and the lower names below them. Neither lower label reaches the divider. | Pass |
| Uses spatial information | The empty rectangle gains a tint and exactly one perimeter walk. The missing leg_2–end diagonal is easy to check across the open centre. | Pass |
| Shows the correct topology | From start follow the arrows left, down, right and up. The four uses close at start. | Pass |
| Explains displaced geometry | Each inset dot starts one arrow, as the caption explains. The dot beside leg_2 starts the upward use. | Pass |
| Distinguishes different relationships | In grayscale the upper ring has only dark corners and straight edges. The lower face retains its tint and smaller start dots with filled arrows. | Pass |
| Controls overlap | Both lower names clear their vertex dots by 7.5 CSS px on the phone. The closest arrowhead clears the bottom edge by 5.5 on the phone and 13 on desktop. No crossings. | Pass |
| Keeps identities and style consistent | **Identity.** All four names stay fixed. **Style.** The opaque blue #CBE2F1 and inset arrows match the upper face in RM.21. Here the centre stays clear. | Pass |
| Fits the document | At both widths the caption identifies valence five. The unfilled area above provides the reference for the lower face. No labels clip. | Pass |
| Reads on a phone | The thin 1 in leg_1 and its underscore are distinct. The full pair and caption fit without zoom or sideways scrolling. | Pass |

### Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identify input | Above both flanks | Top centre | Keep for stage |
| start | Upper | Locate first flank | Top right | Above dot | Keep for ring origin |
| end | Upper | Locate other flank | Top left | Above dot | Keep for first leg |
| leg_1 | Upper | Identify first leg | Bottom left | Below dot | Keep for adjacency to end |
| leg_2 | Upper | Identify last leg | Bottom right | Below dot | Keep for closure |
| After | Lower | Identify fill | Below divider | Centre | Keep for stage |
| start | Lower | Locate first arrow | Top right | Above dot | Keep for departure and return |
| end | Lower | Follow downward arrow | Top left | Above dot | Keep for first leg |
| leg_1 | Lower | Locate rightward use | Bottom left | Below dot | Keep for bottom edge |
| leg_2 | Lower | Locate upward use | Bottom right | Below dot | Keep for direct return |

## RM.24 · [Pentagon](../../assets/illustrations/bevel-terminal-pentagon-light.webp)

The valence-six ring runs start → end → leg_1 → leg_2 → leg_3 → start.
The five vertices and edges e0 through e4 stay in place. The pentagon
adds five loops L0 through L4, one per edge in the order above. Nothing
is removed. Neither a centre vertex nor a diagonal appears.

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The two lower slopes meet at leg_2. The right slope leads to leg_3 before the return to start. | Pass |
| Preserves the text diagram | The self-link, alt text and italic caption precede the pentagon's own Text diagram. Its 568 bytes retain the five names, order and whole-face count. | Pass |
| Keeps only needed text | The two headings distinguish stages. Both sets of five names locate the two flanks and three legs. | Pass |
| Identifies each label's target | The side labels sit below and just outside the two widest corners. The central leg_2 sits below the lowest dot. | Pass |
| Uses spatial information | The upper outline and filled face share one bottom point. It separates the two lower sides, making the extra step via leg_3 visible. | Pass |
| Shows the correct topology | The first arrow goes left from start. The next three pass through leg_1, leg_2 and leg_3. The fifth returns to start. | Pass |
| Explains displaced geometry | As the caption explains, each inset dot marks a use. At leg_2 the dot just above the vertex starts the arrow toward leg_3. | Pass |
| Distinguishes different relationships | In grayscale the five inset dots and solid arrowheads remain distinct from the darker mesh vertices and plain outline. | Pass |
| Controls overlap | The closest name, leg_2, clears the vertex by 7.5 CSS px on the phone and 18 on desktop. The narrowest arrow gaps are about 5.25 on the phone and 13.75 on desktop. No crossings. | Pass |
| Keeps identities and style consistent | **Identity.** All five names keep their corners. **Style.** The opaque blue #CBE2F1, matching arrowheads, type size and scale agree with RM.23. | Pass |
| Fits the document | The separate caption identifies valence six. At both widths every corner fits and the uninterrupted fill shows one face. | Pass |
| Reads on a phone | The 3 on the right stays clear of the sloping edge. Both views and caption fit without zoom or sideways scrolling. | Pass |

### Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identify input | Above both flanks | Top centre | Keep for stage |
| start | Upper | Identify first flank | Top right | Above dot | Keep for ring origin |
| end | Upper | Find other flank | Top left | Above dot | Keep for first leg |
| leg_1 | Upper | Identify first leg | Leftmost | Below left of dot | Keep for adjacency to end |
| leg_2 | Upper | Identify middle leg | Lowest corner | Below dot | Keep for the extra step |
| leg_3 | Upper | Identify last leg | Rightmost | Below right of dot | Keep for closure |
| After | Lower | Identify result | Below divider | Centre | Keep for stage |
| start | Lower | Locate first arrow | Top right | Above dot | Keep for departure and return |
| end | Lower | Follow left slope | Top left | Above dot | Keep for first leg |
| leg_1 | Lower | Find start of descent to bottom | Leftmost | Below left of dot | Keep for lower left side |
| leg_2 | Lower | Follow the turn | Lowest corner | Below dot | Keep for transition to leg_3 |
| leg_3 | Lower | Locate final upward use | Rightmost | Below right of dot | Keep for return to start |

## Measurement and automated checks

Use the rectangular bounds of each label in grayscale captures.
Count ink below 185/255 and the divider below 235/255. Sample the
gap perpendicular to each edge. The pentagon's closest phone gaps
lie beside end → leg_1 and leg_3 → start. Its side labels clear the
slopes by at least 9 CSS px.

All 22 topology tests passed. Blender 5.3.0 verified the isolated
42-object and 51-object scenes and all 26 packed scenes. The 11
embedded sources match disk. The saved fixtures preserve both rings
and all nine arrow starts, edges and owners. The strict build passed.
At both widths each self-link targets its image and the disclosure
under its italic caption opens on click. Joining the two diagram
bodies reproduces all 1,373 bytes of the original in order.

## Review decisions · 2026-12-29

- **Illustration reviewer — Pass for both figures.** All 24 checks
  pass. Keep all 22 labels. The nine arrows follow their respective
  faces and the closest bottom labels clear the dots by 7.5 CSS px
  on the phone.
- **Document reviewer — Ready for both figures.** At both widths,
  the valences, names and outside winding agree with the two ring
  walks. Both diagrams preserve the full 1,373 bytes together,
  including the warning about the incorrect diagonal.

SPDX-License-Identifier: CC0-1.0
