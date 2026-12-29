# RM.53 Create UV-Sphere bands

## Reading task

How do the two outward quads in
[Create UV-Sphere §3](../../operators/CREATE_UVSPHERE.md#3-edge-and-face-construction)
use one equatorial edge? Locate P(2,1) and P(2,0) in both views.
In After, follow the arrow on each side of the line joining them.

The illustration review covered the 1440 × 2592 render and
[light WebP](../../assets/illustrations/create-uvsphere-bands-light.webp),
the 780 px wide preview and nine built page captures. At 390 × 844
and 1440 × 2100 CSS px these show colour, grayscale, the caption and
the expanded Text diagram with the image hidden. A further phone
capture shows the right end of the tuple.

## Boundary walks

On the sphere of radius 2 with u = 6 and v = 4, latitudes 1, 2 and 3
have heights √2, 0 and −√2. The view from (1, √3, 0) toward the
origin faces the sector between longitudes 0 and 1. With north up,
the clockwise step from 0 to 1 goes left. Both walks run
counterclockwise in this exterior view.

| Loop | Face | Outgoing edge | Start and end |
|---|---|---|---|
| U0 | upper | upper_0 | P(2,0) → P(1,0) |
| U1 | upper | north | P(1,0) → P(1,1) |
| U2 | upper | upper_1 | P(1,1) → P(2,1) |
| U3 | upper | equator | P(2,1) → P(2,0) |
| L0 | lower | lower_0 | P(3,0) → P(2,0) |
| L1 | lower | equator | P(2,0) → P(2,1) |
| L2 | lower | lower_1 | P(2,1) → P(3,1) |
| L3 | lower | south | P(3,1) → P(3,0) |

In both views U0 → U1 → U2 → U3 → U0 follows
P(2,0) → P(1,0) → P(1,1) → P(2,1) → P(2,0).
In After L0 → L1 → L2 → L3 → L0 follows
P(3,0) → P(2,0) → P(2,1) → P(3,1) → P(3,0).
U3 runs right above the equator. L1 runs left below it.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The horizontal edge between the widest pair of vertices has one arrow above it and one below. The two arrows point in opposite directions. | Pass |
| Preserves the text diagram | The image links to itself and the alt text names both walks. The italic caption identifies the crop, index direction and arrow starts. With the image hidden, Text diagram reveals the unchanged band tuple alone. The explanation of index order, fan passage and pole tuples stay visible. | Pass |
| Keeps only needed text | Two headings identify the views. Ten point names let the reader substitute the latitude and longitude indices in the tuple and compare the upper quad across views. | Pass |
| Identifies each label's target | Each name sits level with its own dot, outside the sector. All digits, commas and parentheses clear the marks. Each shared endpoint has one label per view. | Pass |
| Uses spatial information | The sector widens toward the equator from both sides. The upper quad stays in place, exposing where the southern quad meets it. | Pass |
| Shows the correct topology | The first four vertices, four edges, upper quad and U0–U3 survive. After adds P(3,0), P(3,1), three edges, the lower quad and L0–L3. The two walks above share one edge and its endpoints. Nothing disappears. | Pass |
| Explains displaced geometry | Each inset dot sits inside its face beside the corresponding vertex. The caption identifies it as the start of an arrow. The faint perimeter continues from the arrowhead to the next inset dot. | Pass |
| Distinguishes different relationships | In grayscale the dark vertex dots and plain mesh edges frame smaller inset dots with filled arrowheads. Each equatorial endpoint has two distinct inset starts in After. There is no key or entry pointer. | Pass |
| Controls overlap | No lines cross. Both arrows clear the equator throughout their overlap. The closest gap is at the lower arrowhead, with eleven clear device-pixel rows on the phone. See measurements below. | Pass |
| Keeps identities and style consistent | **Identity.** The upper quad keeps its labels, positions, tint and arrows. **Style.** The opaque blue and lilac fills, sampled at RGB (203, 226, 241) and (225, 217, 239), match [RM.50](create-cone-wall.md). So do the dots, fine perimeters and solid arrowheads. | Pass |
| Fits the document | Both views fit the 358 and 893 CSS px frames after the band introduction. Space below the first quad reserves the neighbour’s place. The lower labels clear the image boundary. | Pass |
| Reads on a phone | At 390 CSS px both panels fit without zoom. The commas in the point names and the clearance below the equator remain visible. Only the expanded tuple scrolls sideways, by 57 CSS px. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the isolated quad | first drawing | centred above the quad | Keep |
| P(1,1) | upper | turn south at longitude 1 | top left dot | left of the northern edge | Keep |
| P(1,0) | upper | turn onto the northern edge | top right dot | right of the northern edge | Keep |
| P(2,1) | upper | start the return along the equator | bottom left dot | left of the equator | Keep |
| P(2,0) | upper | start and close the upper walk | bottom right dot | right of the equator | Keep |
| After | lower | identify the paired quads | second drawing | centred below the divider | Keep |
| P(1,1) | lower | match the turn from U1 to U2 | top left dot | left of the northern edge | Keep |
| P(1,0) | lower | match the turn from U0 to U1 | top right dot | right of the northern edge | Keep |
| P(2,1) | lower | start U3 and end L1 | shared left dot | left of the equator | Keep |
| P(2,0) | lower | start L1 and end U3 | shared right dot | right of the equator | Keep |
| P(3,1) | lower | turn right along the southern edge | bottom left dot | left of the southern edge | Keep |
| P(3,0) | lower | start and close the lower walk | bottom right dot | right of the southern edge | Keep |

## Clearance measurements

At a grayscale threshold of 180 out of 255, the minimum clear
rows between the equator and each arrow in the captures were:

| Gap | Phone at 2× (device px) | Desktop at 1× (device px) |
|---|---:|---:|
| Above, U3 | 12 | 14 |
| Below, L1 | 11 | 14 |

## Automated checks

The packed scene check verified the lattice positions, face heads,
outward normals, directed loops, single equatorial edge, fixed
upper arrows and label bounds. All eleven source snapshots match
disk. The PNG and WebP pixels agree.

The strict site build passed. The original band fence matches byte
for byte. All six code blocks, three tables and prior links survive.
Text diagram opened and closed at both widths.
