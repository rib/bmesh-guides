# Connect Verts §2 — three chords in a hexagon

[Guide passage](../../operators/CONNECT_VERTS.md#2-the-structural-picture) ·
[Light render](../../assets/illustrations/connect-verts-hexagon-light.webp)

Which cap keeps the original face? Follow the first cut from
0 to 2. Find c1 on the right between that chord and corner 1.

## Scene checks

Blender 5.3.0 verified 53 objects in RM.109 Connect Verts hexagon.
The five face label anchors match their polygon centres exactly.
The upper f and lower c1 both have face ID f and the same material.
All 19 text objects match the inventory below. The cut order
is 0–2, 2–4, 0–4. Each chord has opposite uses on T and its cap.
The six original loops keep their edges and radial entries.

## Visual review

2026-12-30 — Ready. The illustration reviewer checked the
1440 × 2880 light WebP, the 780 × 1560 preview and the built
passage at 390 × 844 and 1440 × 2100 CSS pixels in colour and
grayscale. All twelve checks passed and all 19 labels earned
Keep. The document reviewer confirmed the original face at c1,
the fixed positions in the figure and the rearranged corners
in the result sketch.

| Check | Observation | Result |
| --- | --- | --- |
| Supports the passage | c1 lies to the right of 0–2 between the thin edges from 1. The caption names it as the surviving f. | Pass |
| Preserves the text diagram | The self-link has alt text naming T and all three caps. With images hidden the italic caption gives the stars, chords and survivor. Only the result sketch toggles. The input, explanation and cap list remain visible. | Pass |
| Keeps only needed text | The headings distinguish the stages. The six names in each panel locate the same corners. Each face name identifies one region. | Pass |
| Identifies each target | Numbers sit outside their dots and face names sit inside the outlines. The 1 in c1 stays clear of the chord and the outer vertex 1. | Pass |
| Uses spatial information | Both panels keep the six positions in the input. The three added segments meet only at 0, 2 and 4. | Pass |
| Shows correct topology | The rim follows 0 → 1 → 2 → 3 → 4 → 5 → 0. T follows 2 → 4 → 0 → 2. The caps follow 0 → 1 → 2 → 0, 2 → 3 → 4 → 2 and 4 → 5 → 0 → 4. Three chords add three faces and six loops. Nothing is removed. | Pass |
| Explains displaced geometry | The drawing has no displaced vertices. The caption explains that the result sketch rearranges the corners. | Pass |
| Distinguishes relationships | In gray, the thick triangle stands out against the thin rim. The stars remain visible at all three junctions. | Pass |
| Controls overlap | c3 lies closest to the diagonal 4–0. The three chords share only endpoints. No crossings or separate loop strokes. | Pass |
| Keeps identities and style consistent | The original f and c1 share an opaque blue fill. c3 repeats blue. Use the name and position at 1 to identify the survivor. c2 is violet and T green. The six vertex labels and thin sides stay fixed. | Pass |
| Fits the document | The 358 × 714 and 893 × 1784 CSS px image boxes contain both panels above the caption. All stars clear the margins. | Pass |
| Reads on a phone | c3 and 4* both clear the sloping sides without zoom. The wide sketch scrolls within its code block. | Pass |

In both colour and gray, expand each tight text box at luminance
below 180 until another dark pixel enters. The table gives the
minimum clear gaps in device pixels. The closest vertex labels
are 0* and 4* on the phone and 0* on desktop.

| Viewport | Vertex | c1 | c2 | c3 | T |
| --- | --- | --- | --- | --- | --- |
| 390 CSS px at 2× | 15 | 19 | 12 | 10 | 78 |
| 1440 CSS px at 1× | 18 | 24 | 15 | 13 | 98 |

In the full render the opaque blue, violet and green fills sample
as RGB 203/226/241, 225/217/239 and 205/230/219. The desktop
samples differ by at most one per channel.

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Before | Upper | Input | Whole hexagon | Above | Keep |
| 0* | Upper | First tag | Bottom right dot | Below | Keep |
| 1 | Upper | First cap corner | Right dot | Right | Keep |
| 2* | Upper | Second tag | Top right dot | Above | Keep |
| 3 | Upper | Second cap corner | Top left dot | Above | Keep |
| 4* | Upper | Third tag | Left dot | Left | Keep |
| 5 | Upper | Third cap corner | Bottom left dot | Below | Keep |
| f | Upper | Original face | Hexagon | Centre | Keep |
| After | Lower | Result | Four pieces | Above | Keep |
| 0* | Lower | Joins 2 and 4 | Bottom right dot | Below | Keep |
| 1 | Lower | Corner of c1 | Right dot | Right | Keep |
| 2* | Lower | Joins 0 and 4 | Top right dot | Above | Keep |
| 3 | Lower | Corner of c2 | Top left dot | Above | Keep |
| 4* | Lower | Joins 0 and 2 | Left dot | Left | Keep |
| 5 | Lower | Corner of c3 | Bottom left dot | Below | Keep |
| c1 | Lower | Surviving face f | Cap at 1 | Right of 0–2 | Keep |
| c2 | Lower | Cap at 3 | Triangle 4, 2, 3 | Above 2–4 | Keep |
| T | Lower | Central face | Three chords | Centre | Keep |
| c3 | Lower | Cap at 5 | Triangle 5, 0, 4 | Below 4–0 | Keep |
