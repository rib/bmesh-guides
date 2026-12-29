# RM.75 Subdivide Edges INNERVERT

## Reading task

How does INNERVERT connect the two chord midpoints to the far
corner at two cuts per edge in
[Subdivide Edges §9.5.3.6](../../operators/SUBDIVIDE_EDGES.md#9536-two-adjacent-edge-quad-innervert-path-and-fan)?
Trace p2 → c2 → q1 nearest v1 and p1 → c1 → q2 farther out.
Follow the heavier line from c2 through c1 to v3.

The [light WebP](../../assets/illustrations/subdivide-edges-innervert-light.webp)
measures 1440 × 2880 px. Review covered the full render, its
780 px phone preview and the built page at 390 × 844 and
1440 × 2100 CSS px in colour, grayscale and with images hidden.

## Identity audit

Both squares face +Z with +Y up. The rim runs
v0 → p1 → p2 → v1 → q1 → q2 → v2 → v3 → v0.
Before, F starts at L0. Loops L0 through L7 leave these eight
vertices on r0 through r7 in order. Each stays its edge’s only
radial loop. All eight vertices keep their coordinates and disk
anchors. Four face splits and two edge splits add two vertices,
six edges, four faces and twelve loops. Nothing is removed.

[Split Face §8.3](../../RADIAL_EDGE_STRUCTURE.md#83-split-face-make-edge-sfme)
gives the heads. Splitting F from p2 to q1 sends L0 to A.
Splitting A from p1 to q2 sends L0 to B. L0 preceded the cut at
p1, so A starts at L1. Splitting A from c2 to c1 sends L1 to C.
Splitting B from c1 to v3 sends L0 to D.

| Face | First loop | Counterclockwise walk |
|---|---|---|
| F | q1c2 | q1 → c2 → p2 → v1 → q1 |
| A | c1c2 | c1 → c2 → q1 → q2 → c1 |
| B | v3c1 | v3 → c1 → q2 → v2 → v3 |
| C | L1 | p1 → p2 → c2 → c1 → p1 |
| D | L0 | v0 → p1 → c1 → v3 → v0 |

Each chord splits from its p end immediately after creation.
[Split Edge §8.1](../../RADIAL_EDGE_STRUCTURE.md#81-split-edge-make-vert-semv)
leaves the original chord loops at p and q. The retained half
anchors the midpoint’s disk. At c2 = (5/6, 1/6) the walk runs
across2 → cut2 → chain2 → across2. At c1 = (2/3, 1/3) it runs
across1 → cut1 → chain2 → chain1 → across1.

Each chord’s radial rebuild visits the p use first and the q
use last. Both halves therefore start their walks in the reverse
direction. The four explicit entries preserve these starts.
The two chain edges start in stored order. Loop names give the
start and end vertices. The image shows incidence without arrows.

| Edge in creation order | Stored ends | Radial walk | Faces |
|---|---|---|---|
| across2 | c2–q1 | q1c2 → c2q1 → q1c2 | F → A → F |
| cut2 | p2–c2 | c2p2 → p2c2 → c2p2 | F → C → F |
| across1 | c1–q2 | q2c1 → c1q2 → q2c1 | A → B → A |
| cut1 | p1–c1 | c1p1 → p1c1 → c1p1 | C → D → C |
| chain2 | c2–c1 | c2c1 → c1c2 → c2c1 | C → A → C |
| chain1 | c1–v3 | c1v3 → v3c1 → c1v3 | D → B → D |

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The heavy chain leads from the short chord’s midpoint through the long chord’s midpoint to v3. It ends at c2, leaving the region between c2 and v1 open. | Pass |
| Preserves the text diagram | The image links to itself. Its alt text names both split chords. The italic caption gives the chain and the quad at v1. With images hidden, Text diagram opens only the unchanged INNERVERT sketch. It shows the rim, both midpoints and all six interior edges. The order above it, PATH, FAN and Counts stay visible. | Pass |
| Keeps only needed text | The two stage labels distinguish the face after the rim cuts from the five quads. The corner names orient both cut runs, the p and q labels pair the cuts and the c labels distinguish the two junctions. No title or key repeats the caption. | Pass |
| Identifies each label's target | The base labels align below their dots, the two upper corners above and q1 and q2 to the right. The c labels sit directly left of the corresponding dots, c1 in D and c2 in C. Each dot is nearer than any other dot. | Pass |
| Uses spatial information | The unchanged rim makes the parallel chords easy to compare. The shorter one lies halfway between v1 and the longer one. Three edges meet at c2 and four at c1. | Pass |
| Shows the correct topology | One face becomes five quads with ten dots and fourteen edges. Count c2 on the straight side of p2 → v1 → q1 → c2 → p2. The dot joins the two thin halves to one heavy edge. The five walks above cover every side. | Pass |
| Explains displaced geometry | No inset, projection guide or displaced vertex appears. | N/A |
| Distinguishes different relationships | In grayscale the chain remains darker and thicker than the rim and both chords. The midpoint dots distinguish the three-way end at c2 and four-way connection at c1. Neither is an unconnected crossing. | Pass |
| Controls overlap | The closest label box to a stroke is c2 beside c2–c1. See the measured gaps below. The two diagonal strokes on each side of each inner label remain separate all the way to the dot they share. | Pass |
| Keeps identities and style consistent | **Identity.** The eight rim names and positions match [RM.74](subdivide-edges-fan.md). Here F survives at v1. **Style.** Both figures use opaque fills. Modal RGB is (203, 226, 241) for F and C, (225, 217, 239) for A and D and (205, 230, 219) for B. The heavy ink marks the chain here and FAN’s quad there, as each caption explains. | Pass |
| Fits the document | The image spans 358 and 893 CSS px including borders. The open area above shows the single face. Even the thin p2–c2 line and p descenders clear their neighbours. The phone’s floating control covers “to” in the caption when the full figure is in view. A short vertical scroll shows the complete caption together with After. | Pass |
| Reads on a phone | At 390 CSS px the c2 label fits between both diagonals. The chain stops at a distinct dot. All 20 labels and the open sketch fit without zoom or sideways scrolling. | Pass |

Grayscale clearances in CSS px use the full rectangular bounds
of text and dots below 128, strokes below 165 and the divider
below 235. Diagonal gaps measure from the box to the nearest
stroke pixel.

| Pair | Phone | Desktop |
|---|---:|---:|
| c2 to chain | 5.3 | 12.7 |
| c2 to p2–c2 | 7.4 | 18.4 |
| c1 to chain | 8.5 | 21.2 |
| c1 to p1–c1 | 10.3 | 26.2 |
| Closest label and dot, v0 | 8.5 | 21 |
| Upper p1 and p2 to divider | 6.5 | 16 |
| Closest labels, upper p2 and After | 16.8 | 41.6 |

## Label inventory

| Text | Panel | Value | Clarity | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Stage after rim cuts | One face | Centred above square | Keep |
| v0 | Upper | Start of first run | Left end of base | Below | Keep |
| p1 | Upper | First cut from v0 | First interior base dot | Below | Keep |
| p2 | Upper | Cut nearest v1 on base | Second interior base dot | Below | Keep |
| v1 | Upper | Shared corner | Right end of base | Below | Keep |
| q1 | Upper | First cut from v1 | Lower interior side dot | Right | Keep |
| q2 | Upper | Cut nearest v2 | Upper interior side dot | Right | Keep |
| v2 | Upper | End of second run | Top right corner | Above | Keep |
| v3 | Upper | Far corner | Top left corner | Above | Keep |
| After | Lower | Stage after four connects | Five quads | Centred below divider | Keep |
| v0 | Lower | Original corner on D | Left end of base | Below | Keep |
| p1 | Lower | Start of long chord | Left cut on base | Below | Keep |
| p2 | Lower | Start of short chord | Right cut on base | Below | Keep |
| v1 | Lower | Shared corner on F | Right end of base | Below | Keep |
| q1 | Lower | End of short chord | Lower cut on right | Right | Keep |
| q2 | Lower | End of long chord | Upper cut on right | Right | Keep |
| v2 | Lower | Original corner on B | Top right corner | Above | Keep |
| v3 | Lower | Far end of chain | Top left corner | Above | Keep |
| c2 | Lower | Midpoint nearest v1 | Three edges meet | Left in C | Keep |
| c1 | Lower | Other midpoint | Four edges meet | Left in D | Keep |

## Scene checks

The packed light scene matches both fixture snapshots. All eleven
embedded sources match disk. The pair checks passed for RM.74
and RM.75. Additional checks verified the two disks, five face
heads, six interior radial pairs, eight rim loops and entries,
two heavy edges and twenty text objects. The WebP and PNG match
pixel for pixel in RGB. The strict build preserved all 90 code
blocks, 32 tables and prior links. Closing the sketch restored
the initial capture pixel for pixel at both widths.

SPDX-License-Identifier: CC0-1.0
