# RM.55 Dissolve Faces survivor

## Reading task

Which quad in
[Dissolve Faces §4.1.4](../../operators/DISSOLVE_FACES.md#414-the-survivor-rule-and-a-worked-trace)
still uses 2–3 after the join? Find the two fins on that chord.
Trace the arrows around f2 in both views, then follow the heavy
outline of the octagon in After. This panel shows the four faces
present before cleanup removes f2.

The illustration review covered the 1440 × 2592 render and
[light WebP](../../assets/illustrations/dissolve-faces-survivor-light.webp),
the 780 px preview and nine captures of the built page. At 390 × 844
and 1440 × 2100 CSS px these show colour, grayscale, the caption
and the open Text diagram with the image hidden. A further phone
capture shows the right end of the expanded code.

## Boundary walks

| Panel | Face | Vertices through return |
|---|---|---|
| Before | f0 | 0 → 1 → 4 → 5 → 0 |
| Before | f1 | 1 → 2 → 3 → 4 → 1 |
| Both | f2 | 2 → 6 → 7 → 3 → 2 |
| Both | f3 | 2 → 3 → 9 → 8 → 2 |
| Both | f4 | 3 → 2 → 10 → 11 → 3 |
| After | octagon | 0 → 1 → 2 → 6 → 7 → 3 → 4 → 5 → 0 |

Only f2 has inset arrows. Its loops run
L2_2 → L2_6 → L2_7 → L2_3 → L2_2. In After the octagon and f2
share 2–6, 6–7 and 7–3. The chord 2–3 runs inside the octagon.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Start with the two fins on 2–3. The right quad keeps its arrows when 1–4 disappears. The new octagon covers the same area as the three input quads together. | Pass |
| Preserves the text diagram | The figure links to itself. The alt text gives both the octagon and f2 walks. The italic caption maps all five original faces and distinguishes the join from cleanup. With the image hidden, only the original row, face list and counts open in Text diagram. The edge classification stays visible. | Pass |
| Keeps only needed text | Two headings separate the stages. Each index connects a dot to the face list and its counterpart in the other panel. | Pass |
| Identifies each label's target | The row labels sit outside its two long sides. At the chord, 2 is to the left and 3 to the right, clear of the fin strokes. Each far rim has a label on either side. No leaders are needed. | Pass |
| Uses spatial information | The oblique view separates 8–9 above the row from 10–11 below. The reader can trace both fins back to the same chord. | Pass |
| Shows the correct topology | All twelve vertices stay fixed. Removing 1–4 kills f0 and f1 and their eight loops. The octagon adds eight new loops. The uses of 2–3 fall from four to three, leaving f2, f3 and f4. The join leaves fifteen edges and four faces. | Pass |
| Explains displaced geometry | Each inset dot sits inside f2 beside its own corner. It starts the outgoing arrow as explained in the caption. The face itself stays coplanar with the octagon. | Pass |
| Distinguishes different relationships | In grayscale the small inset dots and arrows trace f2 independently of the heavy outer boundary. The two fins and chord use ordinary strokes. Larger vertex dots mark joins. | Pass |
| Controls overlap | In both views 2–8 passes in front of 3–4 and 3–11 behind 2–6. Neither crossing has a dot. The inset stays clear of 3–11 and all three shared sides. See the measured gaps below. | Pass |
| Keeps identities and style consistent | **Identity.** All labels, fin positions and f2 arrows remain fixed. **Style.** The headings, dots and filled arrows follow [RM.54](create-uvsphere-caps.md). At 0.44 opacity the blue and lilac fins let the row remain visible. The mint fills of f2 and the octagon look nearly identical. The caption distinguishes the inset arrows from the heavy outline. | Pass |
| Fits the document | The 358 and 893 CSS px images follow the worked example’s introduction. The fins occupy the space above and below the row. Their extreme labels clear the headings, divider and frame. | Pass |
| Reads on a phone | At 390 CSS px the narrow 1 and both strokes of 11 remain clear. Both boundaries are traceable without zoom. Only the open text sketch scrolls sideways, by 144 CSS px. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the input | first drawing | centred above the upper fin | Keep |
| 0 | upper | start f0 | lower left of row | below dot | Keep |
| 1 | upper | locate 1–4 | near end of shared edge | below dot | Keep |
| 2 | upper | start f2 | near chord endpoint | below left of dot | Keep |
| 3 | upper | close f2 along the chord | far chord endpoint | above right of dot | Keep |
| 4 | upper | locate 1–4 | far end of shared edge | above dot | Keep |
| 5 | upper | close f0 | upper left of row | above dot | Keep |
| 6 | upper | start L2_6 | lower right of f2 | below dot | Keep |
| 7 | upper | start L2_7 | upper right of f2 | above dot | Keep |
| 8 | upper | trace 8–2 | near end of upper fin rim | left of dot | Keep |
| 9 | upper | trace 3–9 | far end of upper fin rim | right of dot | Keep |
| 10 | upper | trace 2–10 | near end of lower fin rim | left of dot | Keep |
| 11 | upper | trace 11–3 | far end of lower fin rim | right of dot | Keep |
| After | lower | identify the join result | second drawing | centred below divider | Keep |
| 0 | lower | start the octagon | lower left of row | below dot | Keep |
| 1 | lower | retain the near corner after 1–4 disappears | dot between 0 and 2 | below dot | Keep |
| 2 | lower | start the first shared side | near chord endpoint | below left of dot | Keep |
| 3 | lower | separate L2_3 from the octagon walk | far chord endpoint | above right of dot | Keep |
| 4 | lower | retain the far corner after 1–4 disappears | dot between 3 and 5 | above dot | Keep |
| 5 | lower | return to 0 | upper left of octagon | above dot | Keep |
| 6 | lower | turn from 2 toward 7 on both walks | lower right of octagon | below dot | Keep |
| 7 | lower | turn from 6 toward 3 on both walks | upper right of octagon | above dot | Keep |
| 8 | lower | follow 2–8 over the octagon | near end of upper fin rim | left of dot | Keep |
| 9 | lower | trace the surviving f3 rim | far end of upper fin rim | right of dot | Keep |
| 10 | lower | trace the surviving f4 rim | near end of lower fin rim | left of dot | Keep |
| 11 | lower | follow 3–11 behind the octagon | far end of lower fin rim | right of dot | Keep |

## Clearance measurements

The grayscale captures give these minimum clear device-pixel
rows between each arrowhead and the heavy outline at a threshold
of 180 out of 255.

| Side | Phone at 2× | Desktop at 1× |
|---|---:|---:|
| 7–3 | 18 | 21 |
| 2–6 | 17 | 22 |

At a threshold of 205 out of 255, the nearest inset mark leaves
15 clear device-pixel columns to the faint 3–11 on the phone
and 19 on desktop.

## Automated checks

The packed scene check verified fixed positions and labels, face
cycles, chord uses and arrow directions. All eleven source snapshots
match disk. The PNG and WebP pixels agree.

The strict site build passed. The full fence matches byte for byte.
All nine code blocks, eight tables and prior links survive. The
disclosure opened and closed at both widths.
