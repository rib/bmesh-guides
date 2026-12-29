# RM.54 Create UV-Sphere caps

## Reading task

How does each pole triangle in
[Create UV-Sphere §3](../../operators/CREATE_UVSPHERE.md#3-edge-and-face-construction)
traverse the rim it shares with the quad? Start at the upper
edge of the quad in Before. Match it to the edge between the
quad and the north triangle in After. Compare the arrow on
each side, then repeat at the lower rim.

The illustration review covered the 1440 × 2880 render and
[light WebP](../../assets/illustrations/create-uvsphere-caps-light.webp),
the 780 px preview and twelve captures of the built page. At
390 × 844 and 1440 × 2100 CSS px these show colour, grayscale,
the caption and each Text diagram open alone with images hidden.
Two phone captures show the right ends of the code blocks.

## Boundary walks

With u = 6, v = 3 and radius 2, the rings at heights 1 and −1
have the same radius √3. From outside the sector with north up,
longitude 1 appears on the left. All three walks run
counterclockwise.

| Panel | Face | Loops through return | Vertices through return |
|---|---|---|---|
| Both | band | Q0 → Q1 → Q2 → Q3 → Q0 | P(2,0) → P(1,0) → P(1,1) → P(2,1) → P(2,0) |
| After | north | N0 → N1 → N2 → N0 | north_pole → P(1,1) → P(1,0) → north_pole |
| After | south | S0 → S1 → S2 → S0 | south_pole → P(2,0) → P(2,1) → south_pole |

On north_rim, N1 runs right and Q1 runs left. On south_rim,
S1 runs left and Q3 runs right.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | Each horizontal edge in After separates a pair of opposed arrows. The two triangles take opposite longitude steps on their rims. | Pass |
| Preserves the text diagram | The image links to itself. The alt text gives all three walks. The italic caption gives the change from four latitude segments to three, the exterior view and the rim directions. With the images hidden, both original pole tuples open together. The band tuple has its own disclosure. The fan introduction and winding explanation stay visible. | Pass |
| Keeps only needed text | The headings identify the crops. Four point names per view connect the quad to the band tuple. Each apex name identifies the start of one pole tuple. | Pass |
| Identifies each label's target | The ring names sit level with the dots on their own side. Each pole name sits beside one apex. The commas, parentheses and underscores clear the outlines and other labels. | Pass |
| Uses spatial information | The single band spans both equal rims. The quad stays in place so the viewer can see where the two triangles meet it. | Pass |
| Shows the correct topology | The four points, four edges, quad and Q0–Q3 persist. After adds two poles, four spokes, two triangles and six loops. Each rim has one edge and two uses in the walks above. Nothing disappears. | Pass |
| Explains displaced geometry | Each smaller inset dot starts an arrow inside its face near the corresponding mesh vertex. The faint perimeter leads from each tip to the next dot. The caption explains the inset start. | Pass |
| Distinguishes different relationships | In grayscale the filled arrowheads and inset starts remain distinct from the plain edges and larger vertex dots. No key or entry pointer appears. | Pass |
| Controls overlap | The rim arrows have continuous gaps along both edges. The two triangle heads tie for the smallest gap, with eight clear device-pixel rows on the phone. The spokes meet only at marked vertices. | Pass |
| Keeps identities and style consistent | **Identity.** The four labels, tint, positions and arrows of the quad match across panels. **Style.** The full-opacity blue and lilac match [RM.53](create-uvsphere-bands.md). Mint distinguishes the third face. The sampled RGB values are (203, 226, 241), (225, 217, 239) and (205, 230, 219). Dots and arrows follow the same convention. | Pass |
| Fits the document | The 358 and 893 CSS px images fit after the fan introduction. Space above and below the isolated quad reserves the pole positions. The lowest label clears the frame. | Pass |
| Reads on a phone | At 390 CSS px both panels fit without zoom. The underscore in south_pole and the smaller triangle heads remain visible. Only the expanded code scrolls sideways, by 57 CSS px for the band and 45 for the caps. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the isolated quad | first crop | centred above the quad | Keep |
| P(1,1) | upper | turn from Q1 to Q2 | upper left dot | left of the upper rim | Keep |
| P(1,0) | upper | start Q1 | upper right dot | right of the upper rim | Keep |
| P(2,1) | upper | start Q3 | lower left dot | left of the lower rim | Keep |
| P(2,0) | upper | start and close the quad walk | lower right dot | right of the lower rim | Keep |
| After | lower | identify the crop with both triangles | second drawing | centred below the divider | Keep |
| north_pole | lower | start and close the north walk | upper apex | right of the top dot | Keep |
| P(1,1) | lower | start N1 and end Q1 | upper left join | left of the upper rim | Keep |
| P(1,0) | lower | start Q1 and end N1 | upper right join | right of the upper rim | Keep |
| P(2,1) | lower | start Q3 and end S1 | lower left join | left of the lower rim | Keep |
| P(2,0) | lower | start S1 and end Q3 | lower right join | right of the lower rim | Keep |
| south_pole | lower | start and close the south walk | lower apex | right of the bottom dot | Keep |

## Clearance measurements

The grayscale captures give these minimum clear rows between
each arrow and its rim at a threshold of 180 out of 255.

| Rim | Arrow | Phone at 2× (device px) | Desktop at 1× (device px) |
|---|---|---:|---:|
| Upper | N1 above | 8 | 10 |
| Upper | Q1 below | 10 | 13 |
| Lower | Q3 above | 10 | 13 |
| Lower | S1 below | 8 | 10 |

## Automated checks

The packed scene check verified the lattice coordinates, outward
normals, face heads, directed loops, rim incidence, fixed quad
and label bounds. All eleven source snapshots match disk. The
PNG and WebP pixels agree.

The strict site build passed. The pole fence matches byte for
byte. All six code blocks, three tables and prior links survive.
Both disclosures opened and closed independently at both widths.
