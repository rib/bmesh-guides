# RM.65 Poke fan

## Reading task

Which triangle takes each side of the square in
[Poke §2](../../operators/POKE.md#2-the-structural-picture)?
Follow v0 → v1 → v2 → v3 → v0 in both panels. Find t0 at
the top, t1 on the right, t2 at the bottom and t3 on the left.
Trace the four spokes from those corners to one dot at v_c.

The [light WebP](../../assets/illustrations/poke-fan-light.webp)
and PNG measure 1440 × 2880. The preview is 780 px wide. Built
pages at 390 × 844 and 1440 × 2100 CSS px show colour, grayscale,
the caption and the disclosure open and closed with the image
hidden. A separate phone capture shows the right end of the sketch.

## Identity audit

The square has side length 4 at z = 0. Each corner has equal
weight in `MEAN_WEIGHTED`. With offset 0 and relative offset off,
v_c lands at (0, 0, 0). The original four vertices and sides
stay in place. Face f and F0–F3 disappear. Four new triangles
share four new spokes. The fan has twelve loops.

| Panel | Face | From head through return | Loops in order | Opaque fill, sampled RGB |
|---|---|---|---|---|
| Before | f | v0 → v1 → v2 → v3 → v0 | F0, F1, F2, F3 | 202, 225, 240 |
| After | t0 | v0 → v1 → v_c → v0 | A0, B0, C0 | 225, 217, 239 |
| After | t1 | v1 → v2 → v_c → v1 | A1, B1, C1 | 205, 230, 219 |
| After | t2 | v2 → v3 → v_c → v2 | A2, B2, C2 | 203, 226, 241 |
| After | t3 | v3 → v0 → v_c → v3 | A3, B3, C3 | 225, 217, 239 |

Attach 01, 12, 23 and 30 in order. At v0, v1, v2 and v3 the disk
anchors remain 01, 01, 12 and 23. The sole radial entries on
the four sides change from F0–F3 to A0–A3. Each returns to
itself. The centre disk follows s0 → s1 → s2 → s3 → s0.

| Spoke | Stored endpoints | Radial walk from entry |
|---|---|---|
| s0 | v_c, v0 | B3 → C0 → B3 |
| s1 | v1, v_c | C1 → B0 → C1 |
| s2 | v2, v_c | C2 → B1 → C2 |
| s3 | v3, v_c | C3 → B2 → C3 |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The first change inside the square is a dark dot where the four new strokes meet. Every outer side runs along a different triangle. | Pass |
| Preserves the text diagram | A self-link, descriptive alt text and italic caption precede Text diagram. The original sketch, caption and following cycles identify each side and spoke with the image hidden. | Pass |
| Keeps only needed text | Sixteen labels distinguish the stages, surviving corners, centre and five faces. The settings stay in the caption. | Pass |
| Identifies each label's target | Corner names sit outside their dots. Each face name sits at its centroid. The dark v_c sits above the only interior dot, below the lighter t0. | Pass |
| Uses spatial information | The aligned top edges match v0–v1 on f to the base of t0. Following the square clockwise gives t1, t2 and t3 in turn. | Pass |
| Shows the correct topology | Four original edges and corners remain. The new triangle on each side uses that side in the original direction. Each spoke has two opposite uses. | Pass |
| Explains displaced geometry | All original vertices stay fixed. The centre is new. | N/A |
| Distinguishes different relationships | In grayscale the four spokes remain distinct against the pale faces. The solid dot at their common end marks a junction. The letters v and t distinguish a vertex from a triangle. | Pass |
| Controls overlap | At grayscale threshold 128, v2 clears its dot by 10.7 CSS px on the phone and 27.3 on desktop. The closest spoke to v_c runs to v1, with 12.7 and 31.1 CSS px of clearance. The centre label also clears t0 and the dot. | Pass |
| Keeps identities and style consistent | Identity. The four corner labels and positions repeat unchanged. The new triangle IDs replace f. Style. Opaque blue, violet and green fills and dark dots match RM.64. The colours repeat across different faces. Their labels identify them. | Pass |
| Fits the document | The figure occupies 358 and 893 CSS px including the border. Both headings and all corner names fit. The cycle paragraph remains outside the disclosure. | Pass |
| Reads on a phone | Even the underscore in v_c remains distinct between the upper spokes. The lowercase letters in that label are about 11 CSS px tall. The whole figure fits without zoom or sideways scrolling. The original sketch scrolls within its own block. | Pass |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identifies the input | Applies to the single face | Above square | Keep |
| v0 | Upper | Starts the clockwise walk | First corner of f | Left of top left dot | Keep |
| v1 | Upper | Ends the first side | Top right corner | Right of top right dot | Keep |
| v2 | Upper | Starts the bottom side | Bottom right corner | Right of bottom right dot | Keep |
| v3 | Upper | Starts the closing side | Bottom left corner | Left of bottom left dot | Keep |
| f | Upper | Names the face to remove | Only enclosed region | Centre of square | Keep |
| After | Lower | Identifies the result | Applies to the fan | Below divider, above fan | Keep |
| v0 | Lower | Starts t0 | Outer end of s0 | Left of top left dot | Keep |
| v1 | Lower | Starts t1 | Outer end of s1 | Right of top right dot | Keep |
| v2 | Lower | Starts t2 | Outer end of s2 | Right of bottom right dot | Keep |
| v3 | Lower | Starts t3 | Outer end of s3 | Left of bottom left dot | Keep |
| v_c | Lower | Identifies the new shared vertex | One dot joins four spokes | Between upper spokes below t0 | Keep |
| t0 | Lower | Matches the top side | Borders v0–v1 | Top triangle centroid | Keep |
| t1 | Lower | Matches the right side | Borders v1–v2 | Right triangle centroid | Keep |
| t2 | Lower | Matches the bottom side | Borders v2–v3 | Bottom triangle centroid | Keep |
| t3 | Lower | Matches the left side | Borders v3–v0 | Left triangle centroid | Keep |

## Automated checks

The packed light scene matches the fixture and all eleven source
snapshots match disk. The scene check covered the sixteen text
objects, four fixed points, disk anchors, spoke endpoints, radial
entries and face cycles. The PNG and WebP agree pixel for pixel.
The built article retains all eight code blocks, three tables and
earlier links.

## Verdict

**Pass.** The illustration-reviewer passed all eleven applicable
checks, confirmed the measured gaps and kept all sixteen labels.
Displaced geometry does not apply. The doc-reviewer confirmed
that the WebP agrees with the PNG, fixture, caption, alt text
and unchanged sketch. Both verified all five face cycles, the
centre disk and the four spoke radials. All eleven captures
preserve the reading task at both widths.
