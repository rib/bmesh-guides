# Radial mesh illustrations

This directory contains a procedural Blender illustration system for the
four elements and three adjacency cycles described in
[RADIAL_EDGE_STRUCTURE.md](../RADIAL_EDGE_STRUCTURE.md). Reverse Colors and
Reverse UVs show per-corner values.
See [BMESH.md](../BMESH.md) for attribute interpolation. Start with [AGENTS.md](AGENTS.md) when resuming
work through Blender MCP. Use the [illustration review checklist](../ILLUSTRATION_REVIEW.md)
when preparing a figure for the guides.

[radial-mesh.blend](radial-mesh.blend) is an editable, generated scene asset.
The Python and JSON files beside it are the authoritative source. The blend
also includes source snapshots and these instructions as `RM/…` text blocks;
they do not execute automatically.

## Bootstrap scenes

| Scene | Example | Forward traversal from entry |
| --- | --- | --- |
| `RM.01 Radial cycle` | Inset face loops projected onto a circular radial section behind the mesh, with a smaller link diagram | `F3(loop3) → F1(loop1) → F2(loop2) → F3(loop3)` |
| `RM.02 Disk cycle` | Four wire edges meeting at vertex `V` | `e0 → e1 → e2 → e3 → e0` |
| `RM.03 Face loop cycle` | One quad face with four directed edge uses | `L0 → L1 → L2 → L3 → L0` |
| `RM.04 Three cycles in context / disk` | Four incident edges at `A` | `e0 → e3 → e4 → e9 → e0` |
| `RM.04 Three cycles in context / radial` | Three directed uses of `e0` | `F3(loop3) → F1(loop1) → F2(loop2) → F3(loop3)` |
| `RM.04 Three cycles in context / face` | The boundary of the blue quad | `F1(loop1) → F1(loop2) → F1(loop3) → F1(loop4) → F1(loop1)` |
| `RM.05 L-shaped polygon` | Input order above the walk for hint −1 | `0 → 1 → 2 → 3 → 4 → 5 → 0` and `5 → 4 → 3 → 2 → 1 → 0 → 5` |
| `RM.06 Edge split` | A is the tail. M–B keeps `edge` and A–M is `e_new`. | Along the split, `F_top` changes from A→B to A→M→B and `F_bot` from B→A to B→M→A. |
| `RM.07 Face split` | The new diagonal v0–v2 divides the quad into two triangles. | `F` changes from v0→v1→v2→v3→v0 to v0→v1→v2→v0. The new `f2` follows v3→v0→v2→v3. |
| `RM.08 Collapse` | B merges onto M. The highlighted wire B–R becomes M–R. | The three remaining wires M–T, M–U and M–R have empty radial cycles. |
| `RM.09 Loop reverse` | Face 0 reverses. Its corner `A'` at v2 takes A's slot on v1–v2. | B stays the entry. The radial walk changes from `B → A → B` to `B → A' → B`. |
| `RM.10 Beautify Fill AREA` | In a tall diamond, the shorter a–c replaces b–d. | The outline a→b→c→d→a stays fixed. Each new triangle has the same area and a shorter perimeter. |
| `RM.11 Beautify Fill entry` | The radial entry on e identifies the endpoints v2 and v4. The candidate diagonal joins the apexes v1 and v3. | The entry face follows v2→v4→v1→v2. The other face follows v4→v2→v3→v4. |
| `RM.12 Bevel adjacent corners` | Cutting a and b leaves E between two new chamfers. | `prevA → a → b → nextB → prevA` becomes `prevA → r_a' → r_a → r_b → r_b' → nextB → prevA`. |
| `RM.13 Bevel chamfer winding` | A one-segment cut at v turns three triangles into three quads around a triangular cap. | The rebuilt `f_i` follows `prev → r_(i+1) → r_i → next → prev`. The cap follows `r_i → r_(i+1) → r_(i+2) → r_i`. |
| `RM.14 Bevel cap donor` | The cap inherits the original `f_prev` block before any material override. | The fan crosses `f_next` from `e[0]` to `e[1]`, then `f_third` to `e[k-1]` and `f_prev` back to `e[0]`. |
| `RM.15 Bevel edge strip` | One quad replaces the cube edge E between fL and fR. | The strip shares aL–bL with fL and aR–bR with fR. Its ends join aL to aR and bL to bR. |
| `RM.16 Bevel junction patch` | The three marked spokes give way to three strips around one triangle. | The walk `g0 → g1 → u → g2 → g0` gives the patch `B0 → B1 → B2 → B0`. Edge `u` ends at `B1`. |
| `RM.17 Bevel strip blocks` | Three quads replace the cube edge E. | Edges 0 and 3 inherit E’s block. Edges 1 and 2 take the layer defaults. |
| `RM.18 Bevel profile chain` | The same two boundverts anchor the default profile at one and three segments. | B_k → B_(k+1) becomes B_k → P1 → P2 → B_(k+1). |
| `RM.19 Bevel folded tee` | The branch and spoke give two candidates for the same sample. | The weld joins B_0 to B_1 through w_1, the midpoint of arc_1 and chord_1. |
| `RM.20 Bevel strip winding` | Four long edges join the two profile chains. | The middle quad runs P1^p → P2^q → P1^q → P2^p → P1^p. |
| `RM.21 Bevel terminal fan` | A diagonal from leg to peak splits the terminal ring. | The left triangle follows peak → end → leg → peak and the right follows start → peak → leg → start. |
| `RM.22 Bevel terminal gap` | The gap between leg_c and leg_a leaves one side of the triangle exposed. | The fill runs start → end → leg → start. The strip uses end → start and f3 uses leg → end. |
| `RM.23 Bevel terminal quad` | At valence five, one segment gives a quad. | start → end → leg_1 → leg_2 → start |
| `RM.24 Bevel terminal pentagon` | At valence six, one segment gives a pentagon. | start → end → leg_1 → leg_2 → leg_3 → start |
| `RM.25 Bevel wire pair` | The wire moves from the two grid centres to the closest pair of ring vertices. | The wire joins A +y to B −x and has an empty radial in both views. |
| `RM.26 Bevel wire tie` | The mirrored rings give two closest pairs. | A’s visit joins A −y to B −y and B’s visit joins B +y to A +y. |
| `RM.27 Bevel cut face` | P1 divides the top of one cut face into two edges. | C_k → P0 → P1 → P2 → C_(k+1) → C_k |
| `RM.28 Bevel square patch` | Four quads meet at X. | From k = 1 go down through X to CL_{i-1}[1]. From j = 1 go right through X to CL_i[1]. |
| `RM.29 Bevel square-in weld` | Two sectors share the vertical leg. | Sector 0 rises from the origin to B_1. Sector 1 descends from B_1 to the origin. |
| `RM.30 Bevel pipe rim` | The replant visits sample 3 on a four-segment chain. | Walk back one edge from B_i to (i,1,0) = (i−1,0,3). |
| `RM.31 Bevel profile samples` | The middle sample changes sides of u + v = 1. | Follow two chords from (0,1) to (1,0) through the sample at (m,m), where m = √profile for these settings. |
| `RM.32 Bevel custom jump` | Selected spans 0 and 3 supply three samples. | P0 → P1 → P2 → P3 → P4 becomes P0 → P3 → P4. |
| `RM.33 Bevel custom stride` | The round reads every other sample of the eight-segment chain. | Output indices 0 → 1 → 2 → 3 → 4 read entries 0 → 2 → 4 → 6 → 8 above. Sampling four segments directly changes positions 2 and 3 below. |
| `RM.34 Bevel custom turns` | At n = 4 the sharpest span gets the extra advance. | Walk P0 → P1 → P2 → P3 in both views. The heavy link joins P2 to P3 above and P0 to P1 below. |
| `RM.35 Bevel cube ring` | Two ring corners have equal height at V. | B₀ → B₁ → B₂ → B₀ crosses e_x, e_y and e_z in order. |
| `RM.36 Bevel tee runs` | The continuation test groups three selected edges into two runs. | A–O–B follows the crease. O–C stays in the flat faces. |
| `RM.37 Bevel concave chain` | The final reflection moves all three interior samples. | Follow 0 → 1 → 2 → 3 → 4 in both chains. Sample 2 moves farthest. |
| `RM.38 Bevel cube hexagon` | The one-segment cap has three corners with SHARP and six with ARC. | From outside the cube follow 1 → 2 → 3 → 4 → 5 → 6 → 1 counterclockwise. |
| `RM.39 Bevel cube mids` | Three arc samples alternate with three edge cross-section samples. | B_0 → m_0 → B_1 → m_1 → B_2 → m_2 → B_3 → m_3 → B_4 → m_4 → B_5 → m_5 → B_0 |
| `RM.40 Bevel outer cap` | Four quads meet at APEX. | The rim follows B_1 → m_arc → B_3 → m_A1 → M_12 → m_A2 → M_23 → m_A3 → B_1. |
| `RM.41 Bevel wire star` | A single cut replaces the hub of three wires with a triangle. | From A, B and C follow e0, e1 and e2 to v above and to r_0, r_1 and r_2 below. |
| `RM.42 Bisect edges quad` | One midpoint gives five corners and four midpoints give eight. | Follow v0 → m → v1 → v2 → v3 → v0 above and v0 → m0 → v1 → m1 → v2 → m2 → v3 → m3 → v0 below. |
| `RM.43 Bisect edges triangle` | One midpoint gives four corners and three midpoints give six. | Follow v0 → m → v1 → v2 → v0 above and v0 → m0 → v1 → m1 → v2 → m2 → v0 below. |
| `RM.44 Bridge Loops open band` | Four rungs join two open chains to form three quads. | Follow b0 → b1 → a1 → a0 → b0 on the left. Each next quad starts one step farther along B. |
| `RM.45 Bridge Loops rung` | Beautify rotates one rung in the triangulated band. | Follow 0 → 1 → 2 → 4 → 3 → 0 in both views. The heavy edge changes from 1–4 to 2–3. |
| `RM.46 Bridge Loops shared end` | Two open paths end at t. | Follow u → t above and z → w → b → t below. Only the second crosses b–t. |
| `RM.47 Contextual Create chain` | Two new wires join v4 to the ends of an open chain. | Follow v0 → v1 → v2 → v3 in both views. Below, return to v0 through v4. |
| `RM.48 Contextual Create cloud` | Six loose vertices become the corners of one hexagon. | From the upper right, follow UR → R → LR → LL → L → UL → UR clockwise. |
| `RM.49 Create Cone caps` | Two fan triangles face outward in sector 0–1. | Follow centre_bottom → b_0 → b_1 → centre_bottom clockwise and centre_top → t_1 → t_0 → centre_top counterclockwise. |
| `RM.50 Create Cone wall` | Two wall quads share rung 0. | Follow b_0 → t_0 → t_1 → b_1 → b_0 on the left and b_7 → t_7 → t_0 → b_0 → b_7 on the right. |
| `RM.51 Create Cube corners` | Eight isolated vertices become the corners of six quads. | From 0 follow +x to 4, +y to 2 and +z to 1. |
| `RM.52 Create Grid lattice` | Three rows of four vertices form six rectangular cells. | Follow 0 → 1 → 5 → 4 → 0 and 1 → 2 → 6 → 5 → 1 on either side of 1–5. |
| `RM.53 Create UV-Sphere bands` | Two quads share one equatorial edge. | The upper quad follows P(2,1) → P(2,0) and the lower one P(2,0) → P(2,1). |
| `RM.54 Create UV-Sphere caps` | A single band separates two pole fans. | Follow north_pole → P(1,1) → P(1,0) → north_pole and south_pole → P(2,0) → P(2,1) → south_pole. |
| `RM.55 Dissolve Faces survivor` | Two fins share 2–3 with f1 and f2. The join removes f1 but leaves f2 under the new octagon. | Follow f2 around 2 → 6 → 7 → 3 → 2 in both views. |
| `RM.56 Edgeloop Fill hexagon` | One face reuses all six edges of the wire hexagon. | Walk 0 → 1 → 2 → 3 → 4 → 5 → 0 above. From the face head follow 5 → 0 → 1 → 2 → 3 → 4 → 5 below. |
| `RM.57 Edge-Net Fill grid` | Each cell of a 2×2 wire grid gains one quad. | From the centre follow the four shared edges to the side midpoints. |
| `RM.58 Edge-Net Fill winding` | Recalculating normals reverses only Cap 2. | Follow 7 → 4 → 3 → 6 → 7 above and 7 → 6 → 3 → 4 → 7 below. |
| `RM.59 Edge-Net Prepare square` | One straight wire closes the left side of a square. | From a follow the three sides to b. Below, return to a along the heavy edge. |
| `RM.60 Grid Fill quads` | Four new quads meet at C. | Follow 0 → 1 → 2 → 7 → 5 → 4 → 3 → 6 → 0 in both panels. Below, trace the edges from C to 1, 7, 4 and 6. |
| `RM.61 Holes Fill pentagon` | Three triangular caps meet at vertex 0. | Follow the rim 0 → 1 → 2 → 3 → 4 → 0. At 0 trace the corner data from S4 through C and B to A. |
| `RM.62 Inset one seam` | Both copies slide halfway along their rails. | Trace the wall from v2' → v1' → v1 → v2 → v2' between f0 and f1. |
| `RM.63 Inset hub` | Two walls bring the corner count at H from four to six. | Cross H–C from A to B. Cross each wall’s heavy edge to reach its end triangle. |
| `RM.64 Join Triangles pair` | The join removes the shared diagonal e and replaces t0 and t1 with one quad. | Follow 0 → 1 → 2 → 3 → 0 around the same perimeter in both views. |
| `RM.65 Poke fan` | Four triangles replace the square f. | Follow v0 → v1 → v_c → v0 around t0. Each next triangle starts one side farther clockwise. |
| `RM.66 Recalculate Face Normals` | Only B reverses. | A keeps 1 → 2. B changes from 1 → 2 to 2 → 1. |
| `RM.67 Remove Doubles wires` | Both wires collapse onto b. | Follow a–b–c above. Below, b and d remain in place with empty disks. |
| `RM.68 Reverse Faces winding` | The quad keeps its first corner at a. | The walk changes from a → b → c → d → a to a → d → c → b → a. |
| `RM.69 Rotate Edges diamond` | The new edge a–c replaces e. | Follow a → b → c → d → a around both diamonds. |
| `RM.70 Rotate Edges grid` | Four of five selected edges rotate. | From 3 follow the thin edge to 4 below, then trace the two new edges from 3 to 1 and 2. |
| `RM.71 Subdivide Edges corner cell` | Only the cell at v1 holds a cut from each shared rim. | Follow v0 → A1 → A2 → A3 → v1 → B1 → B2 → B3 → v2 in both views. |
| `RM.72 Subdivide Edges odd fan` | The median cut joins both hubs. | Follow the heavy triangle m_2 → v2 → v3 → m_2. |
| `RM.73 Subdivide Edges even fan` | The middle cuts join different hubs. | Follow the heavy quad m_2 → m_3 → v2 → v3 → m_2. |
| `RM.74 Subdivide Edges FAN` | Two cuts on each of two adjacent edges share one hub. | Follow the heavy quad v3 → p2 → v1 → q1 → v3. |
| `RM.75 Subdivide Edges INNERVERT` | Each chord gains a midpoint. | Follow the heavy chain c2 → c1 → v3. |
| `RM.76 Subdivide Edges PATH` | Three parallel edges divide one face into two triangles and two quads. | Follow p1–q2, then p2–q1 and finally the heavy diagonal v0–v2. |
| `RM.77 Subdivide Edges midpoint triangle` | Three midpoints bound a triangle. | Follow m01 → m12 → m23 → m01 beside the quad. |
| `RM.78 Subdivide Edges quad corner` | One edge cuts off the corner at v1. | Follow m01 → v1 → m12 → m01 and v0 → m01 → m12 → v2 → v3 → v0. |
| `RM.79 Subdivide Edges strip cuts` | Two cuts divide an octagon into three quads. | From v0–v3 cross a1–c2 and then a2–c1 to reach the quad a2 → b1 → b2 → c1 → a2. |
| `RM.80 Subdivide Edges triangle corner` | A single cut leaves a quad and a triangle. | Follow v0 → m01 → m12 → v2 → v0 and m01 → v1 → m12 → m01. |
| `RM.81 Triangle Fill hexagon` | Three diagonals divide a wire hexagon into four triangles. | Follow 4 → 3 → 2 → 4, 4 → 2 → 1 → 4, 5 → 4 → 1 → 5 and 5 → 1 → 0 → 5. |
| `RM.82 Triangle Fill hole` | Six triangles surround the empty hole pqr. | Follow C → p → r → C on the outside of p–r at step 4. |
| `RM.83 Wireframe struts` | The loop from a to b produces two quads. | The − side runs from inset_a to inset_b. The + side runs from inset_b to inset_a. |
| `RM.84 Bevel pipe clamp` | A square-in sample lies beyond the chord. | Follow the dashes from the cross at −0.333 to the dot at −0.200. |
| `RM.85 Bevel closing chord` | Four and three segments give different closing terms. | Follow the heavy line from L to (m, m) above and to the midpoint of the chord below. |
| `RM.86 Bevel successor row` | Chain 1 reads two positions on row 2. | Follow the dashes up from row 0 at 1.6 and 3.2. |
| `RM.87 Subdivide Edge-Ring bow` | The perpendicular bow is shorter than the gap to LINEAR. | Follow the solid stroke from each SURFACE dot to its foot on the chord. |
| `RM.88 Subdivide Edge-Ring radius` | The two interior radii increase equally. | Follow the dashes from each ring through the cross to the dot at the same height. |
| `RM.89 Offset Edgeloops first row` | The first rail splits the eight-corner face f. | Follow a0'–a1' between f and g. |
| `RM.90 Offset Edgeloops second row` | The second rail splits the six-corner face g. | Follow b0'–b1' between g and h. |
| `RM.91 Offset Edgeloops rail` | A split adds two vertices to the rail. | Follow the three heavy segments from r0' to r3' through r1' and r2'. |
| `RM.92 Wireframe window` | Eight quads replace one square. | Follow i0 → i1 → i2 → i3 → i0 around the window. Each inset corner connects to both vertices of its hub. |
| `RM.93 Edge-Net Prepare pairings` | Two pairs of wires can close the same two chains. | Follow a → b → d → c → a in the clean ring and a → b → c → d → a in the bowtie. |
| `RM.94 Find Doubles open seed` | Only the second unit circle contains vertex 2. | From 1 follow the wire to 2. From 2 the flood reaches both 0 and 1. |
| `RM.95 Holes Fill spurs` | A spur touches the selected wire hexagon at one vertex. | Follow 3 → 6 → 7 → 3 above and 5 → 6 → 7 → 5 below. |
| `RM.96 Offset caps` | The selected edge ends at v. | Follow the cap u → r → d above and the healed edge from v to the right boundary below. |
| `RM.97 Solidify wings` | Three input quads share one spine. | Wing 0 uses 1→0. Wings 1 and 2 both use 0→1. |
| `RM.98 Transform quad` | A unit quad doubles in width and rises one unit. | Follow 0 → 1 → 2 → 3 → 0 counterclockwise in both views. |
| `RM.99 Triangle Fill winding` | Two free fills share the seed and input edge order. | From 0 follow 0 → 1 → 2 → 3 → 0 on the square and 0 → 3 → 2 → 1 → 0 on the rectangle. |
| `RM.100 Laplacian fan` | One solve halves the height of the centre above a fixed hexagon. | Follow n0 → n1 → n2 → n3 → n4 → n5 → n0 in both panels. |
| `RM.101 Laplacian rims` | Four boundary vertices receive no length weights. | Follow the fourteen heavy edges back to the upper left. None reach the four b vertices. |
| `RM.102 Smooth Vertices mean` | The centre drops to the mean of four neighbours. | Follow the heavy edges from c to n0, n1, n2 and n3 in both panels. |
| `RM.103 Bevel corner reaches` | The two reaches meet halfway along spoke 1–2. | Follow 0 → 1 → 2 → 3 → 0 clockwise in both views. Measure from 1 up and from 2 down. |
| `RM.104 Bevel parallel seeds` | Each parallel through B_i proposes a different centreline. | Trace the horizontal dashes to CL_i and the vertical dashes to CL_{i-1}. |
| `RM.105 Bevel planar meet` | Two opposite offsets put the planar crossing halfway between the boundverts. | Trace E up from v through the ring. Compare the two spans of 0.2. |
| `RM.106 Bevel skew feet` | The first line supplies mid in both profiles. | Trace R → ring → cross → A1 above and B3 → ring → cross → R below. |
| `RM.107 Reverse Colors winding` | Both operations start at v0. Reverse Faces keeps A there. Reverse Colors puts D there. | Follow v0 → v3 → v2 → v1 → v0 above and v0 → v1 → v2 → v3 → v0 below. |
| `RM.108 Reverse UVs winding` | Reverse Faces leaves the active UV at v0 equal to A. Reverse UVs gives v0 the UV from v3. | Follow v0 → v3 → v2 → v1 → v0 above and v0 → v1 → v2 → v3 → v0 below. |
| `RM.109 Connect Verts hexagon` | Three chords enclose T. The cap c1 at corner 1 keeps f. | Follow the heavy triangle 2 → 4 → 0 → 2 and the right cap 0 → 1 → 2 → 0. |
| `RM.110 Subdivide Edges one edge` | Two joins from m01 split the isolated quad into three triangles. | Follow m01 → v3 then m01 → v2. The triangle m01 → v1 → v2 → m01 keeps f. |
| `RM.111 Bevel arc resample` | The rim sample lies on the third chord of the four-chord source. | Follow B_1 → Q_1 → Q_2 → Q_3 → B_3. Below, follow the chord from Q_2 through s_1 toward Q_3. |
| `RM.112 Bevel sliver angles` | The chord rises less steeply than the line from v to B_0. | Compare the 4° and 2° angles at v with the 1.33° angle at B_1. |

Generate local review images using the rendering workflow below. Preview and
render images are excluded from Git. The guide also has ASCII figures.

A **loop is one directed use of a single edge by one face**, starting at one
vertex. In the radial book, a faint closed trace follows each face's
perimeter just inside its mesh edges. Faint chevrons follow that face's
winding. The bold arrow for the shared-edge loop starts at a matching dot
on its inset corner. Dotted lines continue the inset sides to a section
behind the mesh. Thin copper arcs form a circle around the projected loop
dots. Each arc's chevron points toward the next loop's tick. A dark
chevron from the dot labeled `e0.radial_start` stops just before the first tick.

The radial circle and link diagram use the same display names
`F1(loop1)`, `F2(loop2)`, and `F3(loop3)`. These names number the illustrated
faces and their selected loops in face creation order. Blender metadata
retains the fixture IDs. In the smaller diagram, copper `next` and pale
`prev` arrows show the links in both directions.

The wire disk at `V` uses `layout: "stacked"`. It places the mesh above the
same chart and key as the overview disk. The black pointer marks `V.disk_start`.
The orange `next` links follow attachment order. The paler `prev` links
run in reverse. The first forward step from `e0` to `e1` crosses the hub.

The quad detail uses the same stacked layout. It keeps the fixture names
`F0` and `L0` through `L3`. Each loop name sits inside its side, opposite
the edge name outside. A blue dot near the starting vertex and a solid
arrow mark one directed use. An open orange arrow leads to the next dot.
Below the quad, `F0.loop_start` points to `L0` in the chart.

In the overview, the disk and radial links share thin orange arcs
with open chevrons and a gap before each target. The disk uses dark highlighted edges and a single
dot at `A`. Route disk links with `disk_link_controls` in panel-plane
coordinates and `disk_link_source_fractions` along the source edges.
Both settings are keyed by the source edge ID. Orange next links in the
face view extend each blue winding arrow and stop short of the next
corner dot. Matching face tints and the vertex labels `A` and `B` connect
the three views. Each panel's link chart marks the stored entry and shows
the forward and reverse links between named boxes.

Disk and radial order come from the stored links. Face angles may differ
from the stored order. The four-spoke disk fixture demonstrates that
difference explicitly.

In [polygon triangulation](../BMESH_POLYGON_TRIANGULATION.md) §7.1,
the L uses `layout: "polygon_walk"`. Both views share one scene. The
upper arrows follow the face's coordinate indices. The lower arrows
visit the indices in reverse order, starting at 5. The walk turns
left only at 3. Each arrow records the two indices in `rm_from` and
`rm_to`. The stored face cycle stays in input order.

## Files and ownership

| File | Purpose |
| --- | --- |
| `fixtures.json` | Named vertices, explicit edges in attachment order, faces in creation order, stable corner-loop IDs, camera and annotation settings |
| `radial_topology.py` | Blender-independent incidence model, cycle construction, explicit radial entries, validation and snapshots |
| `styles.json` | Light/dark palettes, stroke widths, labels and output resolution |
| `build.py` | Shared mesh, inset perimeter, winding, and marker drawing, plus scene export and rendering |
| `context_view.py` | Contextual panels for three cycles on the same mesh |
| `radial_view.py` | Shared-edge focus, flat face-boundary diagrams, and projected radial links |
| `pack_asset.py` | Finalise the scene-only export in a temporary background Blender, including camera workspace and default scene |
| `test_topology.py` | Tests for construction order, entries, edge-use direction, empty cycles and invalid incidence |
| `verify_scene.py` | Checks topology, framing, inset corner dots, directed boundaries, face tints and successor links |
| `previews/` | Ignored local review images generated from the illustration scenes |
| `renders/` | Ignored scratch output for camera/style experiments |

Generated datablocks carry `rm_owner = radial-mesh-illustrations-v1`. Rebuilding
replaces only datablocks carrying that exact ownership tag. Mesh elements,
annotations and cycle graphics have stable names; element objects also carry
`rm_element_id` and `rm_domain` custom properties. Each scene records its fixture,
style, guide section, full topology snapshot and presentation settings.

The builder creates its scenes in the connected Blender and selects the radial
scene in the UI. It preserves unrelated scenes and objects. Camera-mode/material
viewport settings are adjusted to make the illustrations visible.
`save_asset()` exports **only owned scenes and source texts** using Blender's
library writer, then finalises that export in a temporary background Blender.
The result is atomically moved into place. It produces a standalone `.blend`
without including the user's other scenes, changing their current file path,
or saving their work. Packing uses the running Blender's executable and inherited
environment, and does not load user preferences or enable add-ons.

The exported asset opens on the radial example with a camera-oriented workspace
that uses the illustration's background color.
Choose another scene in the top-bar scene selector. Render with F12.
All labels and arrows are editable Blender
objects, organised into `Surface`, `Vertices`, `Edges`, `Loops`, `Labels`,
`Cycle`, and `Layout` collections per figure.

## Blender MCP workflow

The current asset was built and verified with **Blender 5.3.0** and EEVEE.
The tested MCP setup uses **mcp-for-blender 2.1.8**, add-on protocol **13**.
The add-on runs inside Blender and listens on `localhost:9876`. The MCP
client starts a separate server over stdio to talk to that listener.

At the start of a session, call `get_addon_status` and `get_scene_info`. Confirm
the guide files are visible to Blender before building. Then execute this
Python through `execute_blender_code`, adjusting the root for another checkout:

```python
import runpy

root = "/path/to/bmesh-parity/repos/bmesh-guides/blender"
builder = runpy.run_path(root + "/build.py", run_name="radial_illustrations")
builder["build_all"](style_name="light")
builder["render_all"](percentage=100)
# After reviewing the renders, call builder["save_asset"]() to export.
```

Import the builder again in each MCP call: execution variables do not persist
between calls. Do not invoke it with `run_name="__main__"` through MCP, because
that routes through the command-line argument parser.

Inspect all 114 renders using MCP `look(image=absolute_path)` or the local
image viewer. A viewport screenshot is useful for interaction but does not
replace checking actual renders. To update the reviewed previews, render into
`root + "/previews"`; scratch renders go into `renders/` by default.

### Setup and connection troubleshooting

Configure your MCP client to start this stdio server.

```bash
uvx --isolated mcp-for-blender==2.1.8
```

Install the matching add-on into the profile for the Blender version you
run. On Linux with Blender 5.3, use the following command. Adjust `5.3`
for other versions.

```bash
uvx --isolated mcp-for-blender==2.1.8 install-addon --addons-dir \
  "${XDG_CONFIG_HOME:-$HOME/.config}/blender/5.3/scripts/addons"
```

To update, change the release pin in both commands and rerun the installer.
Enable **Interface: MCP for Blender** in Blender's Preferences → Add-ons
and save preferences. After restarting Blender, press N in the 3D viewport,
open **MCP for Blender**, and click **Start MCP Server** if needed.
See the [upstream integration guide](https://github.com/ahujasid/mcp-for-blender)
for other platforms.

In the parent workspace, `scripts/bubble_wrap_agent.sh` mounts the existing
host Blender profile read-write. Installation and saved preferences persist
in that profile. The `--isolated` option gives uv a temporary tool environment
even when its normal tool directory is read-only.

Run this from the parent workspace.

```bash
blender repos/bmesh-guides/blender/radial-mesh.blend
```

The sandbox launcher shares the host's dynamic linker cache and
configuration read-only when present. If the cache cannot resolve ROCm
or Intel oneAPI on the Arch Linux setup, use these library paths.

```bash
LD_LIBRARY_PATH="/opt/rocm/lib:/opt/intel/oneapi/compiler/latest/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
  blender repos/bmesh-guides/blender/radial-mesh.blend
```

Launch Blender graphically inside the same sandbox as the MCP server if you
want viewport screenshots. The two processes need to see the same temporary
files. When Blender runs outside that sandbox, render into the shared checkout
and inspect the PNG there. Check port 9876 before launching a second listener.

## Procedural editing

In `fixtures.json`, coordinates belong to the model; labels use camera-plane
offsets. Every face supplies ordered `vertices`, outgoing `edges`, and `loops`
of equal length. A loop's edge must connect its vertex to the next corner's
vertex. IDs must be unique within their domain.

Edges are explicitly created in the listed order before faces. This determines
each vertex's disk anchor and forward disk order. Faces attach their loops in
listed creation order. On these **append-only fixtures**, the radial entry is
the most recently attached loop and its successor wraps to the first attached
loop. Face heads start at the first listed corner. The inset entry and graph
are derived from the model, rather than handwritten.

### Compare two mesh states

Use `layout: "before_after"` to place two explicit meshes in one scene.
Four pairs in `figures` show the edge split, face split, collapse
and loop reversal in
[§8 of the radial edge guide](../RADIAL_EDGE_STRUCTURE.md#8-the-euler-operators).
Two more pairs show the opening AREA example and the radial entry in
§2 of [Beautify Fill](../operators/BEAUTIFY_FILL.md).
The seventh pair shows how a quad becomes a six-sided face in
[Bevel §6.4.3](../operators/bevel/06-00-restitching-incident-faces.md#643-re-stitching-a-face-with-two-adjacent-beveled-corners).
The eighth pair shows the two uses of one chamfer in
[Bevel §6.1](../operators/bevel/06-00-restitching-incident-faces.md#61-the-interior-closed-fan-case).
`presentation.face_names` gives the rebuilt quad the label `f_i` of
the original triangle while keeping their face IDs distinct.
The ninth pair follows the seam-free fan in
[Bevel §6.6.1.1](../operators/bevel/06-06-material.md#6611-the-representative-face-for-the-single-segment-vertex-cap).
Heavy outlines mark the original donor and the cap. Each rebuilt quad
keeps its original triangle’s name and tint.
The tenth pair shows the crease and strip in
[Bevel §7.4](../operators/bevel/07-00-isolated-edge-bevel.md#74-worked-count-delta-one-cube-edge).
It crops the cube to the two faces that share `E` and offsets each
strip corner by 0.5 along its leg. The heavy strokes follow `E` before
the cut and the four sides of the strip after it.
The eleventh pair shows the junction in
[Bevel §7.6.1](../operators/bevel/07-06-00-multi-edge-junction.md#761-boundverts-and-their-interleaving-in-disk-order).
The outside view looks along −Z. The spokes `g0`, `g1`, `u` and `g2`
make angles of 0°, 140°, 180° and 260° with +X, measured counterclockwise.
Each strip runs out to a cross section four units along its spoke.
With offset 1 on both sides and `loop_slide` off, each pair of offset
lines meets on the sector bisector. For sector angle θ the distance
from `v` to that corner is `1 / sin(θ / 2)`. The lower panel uses
`face_names` to label each strip with the name of its former spoke.
The twelfth pair returns to the two cube faces for
[Bevel §7.7.2](../operators/bevel/07-07-edge-customdata.md#772-the-beveled-edges-own-block-the-two-outer-longitudinal-edges).
With offset 1 and profile 0.5, the samples lie 30° apart on a circle.
The four numbered edges join matching samples at the two ends.
Heavy strokes mark `E` and the copies of its attribute block on edges
`0` and `3`, where the strip meets the rebuilt faces.
The thirteenth pair compares the default profile at one and three
segments in [Bevel §8.2.2](../operators/bevel/08-02-00-boundvert-placement.md#822-what-segments-2-does-introduce-the-per-boundvert-profile-chain).
Both views show only the open chain in the unit cell. The endpoints
stay at (0, 1) and (1, 0). The three-segment chain passes through
`P1` and `P2` at (sin θ, cos θ) for θ = 30° and 60° respectively.
The fourteenth pair shows the first folded tee in
[Bevel §8.2.2.1](../operators/bevel/08-02-02-01-profile-cell.md#8221-the-profile-cell-and-its-3-d-frame).
Both candidate paths run from `B_0` to `B_1` in the XY plane. With
two segments the spoke gives `chord_1` at y = 0.125 and the branch
gives `arc_1` at y = (1 − √2/2)/4. The lower view shows the shared
chain through their midpoint `w_1`.
The fifteenth pair in
[Bevel §8.3.0](../operators/bevel/08-03-00-00-cutoff-and-strips.md#830-the-multi-segment-strip-along-each-beveled-edge)
lays the two chains out in rows. The upper row counts from 0 to 3
and the lower row from 3 to 0. Four vertical edges join the matching
columns. Each shared edge has an upward arrow on the left and a
downward arrow on the right.
The sixteenth pair shows the two-segment fan in
[Bevel §8.3.0.2](../operators/bevel/08-03-00-02-terminal-fill.md#terminal-fill-winding).
Viewed from outside, the ring runs counterclockwise from `start`
on the right. Both triangles keep that winding. Their arrows run in
opposite directions along the new diagonal.
The seventeenth pair shows the open fan in
[Bevel §8.3.0.2.2](../operators/bevel/08-03-00-02-terminal-fill.md#83022-the-boundary-open-fan-terminal-same-ring-same-fill-no-special-case).
The local view keeps the empty sector at upper right. The heavy
stroke marks `E` before the cut and the exposed side of the fill
afterward. The strip and `f3` share the other two sides.
The eighteenth and nineteenth pairs show the whole faces in
[Bevel §8.3.0.2](../operators/bevel/08-03-00-02-terminal-fill.md#terminal-leg-numbering).
Both isolate the perimeter before adding a face. In the outside
view, follow the arrows from `end` to `leg_1` on the left and
from the last leg vertex to `start` on the right.
The twentieth pair shows the closest pair in point 3 of
[Bevel §8.3.0.4](../operators/bevel/08-03-00-04-wire-spokes.md).
Both panels use one plan scale. The heavy wire joins the +y flank
of A to the −x flank of B after the cut. The leg vertex of B is
the alternative an independent scan would pick.
The twenty-first pair shows the mirrored example in the same point.
Two heavy wires join flanks with matching signs. Neither wire has
a radial entry.
The twenty-second pair isolates a two-segment chain in
[Bevel §8.3.2](../operators/bevel/08-03-01-cutoff-fill.md#832-the-faces-one-cut-face-per-sector-plus-one-bottom-face).
The cut face keeps both chain edges. Its top arrows run left
from P0 through P1 to P2, opposite the strip’s uses.

The twenty-third pair shows the planar patch in
[Bevel §8.5.5.5(f.5)](../operators/bevel/08-05-05-05e-parity-and-profile-variants.md).
For four segments, the two centrelines each take two steps to v.
The lower view joins the four side midpoints to X. Each heavy
line consists of two mesh edges.

The twenty-fourth pair isolates the shared leg in
[Bevel §8.5.5.5(f.4a)](../operators/bevel/08-05-05-05e-parity-and-profile-variants.md).
The upper view shows all four edges of sector 0's chain. The lower
view keeps the two vertical edges in place. Each equality gives
sector 1's index triple on the left and sector 0's on the right.

The twenty-fifth pair shows the circular profile in
[Bevel §8.5.5.5(f.6.1)](../operators/bevel/08-05-05-05f6-pipe.md#pipe-replant-window).
Samples lie 22.5° apart in the unit cell. Both views mark the
last edge of chain i−1. The larger dot marks the only sample the
replant visits on this chain. Its position stays fixed.

The twenty-sixth pair compares two analytic profiles in
[Bevel §8.6.1](../operators/bevel/08-06-00-profile-sampling.md).
At two segments the middle sample lies on u = v. Both coordinates
are √0.1 for the concave profile and 1/√2 for the circle.
Only the labels round these values to five decimal places.

The twenty-seventh pair shows the split net in
[Bevel §8.6.3.1(4).3](../operators/bevel/08-06-03-00-custom-profile.md#custom-profile-evaluation-model).
The two heavy links in the control polygon identify the selected
spans by their endpoints. In the sampled chain P3 overwrites P1
and the sampler never writes P2.

The twenty-eighth pair compares two ways to sample LATE_TURN in
[Bevel §8.6.3.1(4).4](../operators/bevel/08-06-03-00-custom-profile.md#custom-profile-evaluation-model).
The larger dot marks output index 2. Both panels use widget coordinates.
Only indices 2 and 3 differ, so their labels name the sampling method.

The twenty-ninth pair compares the mirrored control polygons in
[Bevel §8.6.3.1(4).1](../operators/bevel/08-06-03-00-custom-profile.md#custom-profile-evaluation-model).
Reflect LATE_TURN across y = x and reverse the order to get EARLY_TURN.
The heavy link joins the endpoints of the span with the largest turn
between its endpoint tangents.

The thirtieth pair shows the cube corner in
[Bevel §8.6.3.1(6) A.2.1(vi)](../operators/bevel/08-06-03-01-6-handedness.md).
Look along the diagonal from V toward the cube centre. Each spoke
stops at a reference mark 0.5 units from V. The lower view adds
three isolated points at offset 0.25. The two beside e_z have
z = −0.75.

The thirty-first pair shows the two runs in
[Bevel §8.6.3.1(6) A.7](../operators/bevel/08-06-03-01-6-handedness.md).
Both panels use the same oblique view of the input. The pentagon
rises at 45° from the crease A–O–B. The upper view marks all three
selected edges. The lower view leaves the crease heavy and draws
the separate run O–C with a lighter stroke.

The thirty-second pair compares the two chains in
[Bevel §8.6.4](../operators/bevel/08-06-04-spacing-and-parity.md#concave-worked-chain).
At profile 0.1 and four segments, step 5 reflects the working
samples across u + v = 1. The larger dot marks index 2 in each
view. Both panels use the five-decimal coordinates in the tables.

The thirty-third pair compares the cube caps in
[Bevel §8.9.3.2(g)](../operators/bevel/08-09-03-inner-miter.md#seg1-miter).
The view looks from (1, −1, −1) toward the cube centre. Both caps
use the same scale. The numbers on the hexagon follow the coordinate
listing from (1, −0.45, −0.75) around to (0.75, −0.45, −1).
The final arrow returns to the first corner.

The thirty-fourth pair uses the same exterior view for the worked
apex in [Bevel §8.9.5](../operators/bevel/08-09-05-00-miter-profile.md).
The six spread arc ends keep their positions. Each two-segment
profile adds one sample between consecutive ends. The heavy strokes
follow the arcs through m_0, m_2 and m_4. The indices give the
order used to compute the apex.

The thirty-fifth pair shows the outer ARC cap in
[Bevel §8.9.5.3](../operators/bevel/08-09-05-03-outer-miter-cap.md).
Both panels use the square schematic of the text diagram. The lower
panel joins APEX to the four rim mids. Count three edges at m_arc
and four at APEX within the cap.

The thirty-sixth pair shows the wire star in the
[Bevel introduction](../operators/BEVEL.md). Each of the three
wires has length 5 before the cut. An offset of 2.5 places each
corner of the cap halfway along its wire.

The thirty-seventh pair compares two selections on the same quad in
[Bisect edges §2](../operators/BISECT_EDGES.md#2-the-structural-picture).
Each result uses one cut per selected edge. The bottom midpoint
`m` above and `m0` below coincide in model coordinates.

The thirty-eighth pair compares the triangle selections in the same
section. The base midpoint stays fixed. The lower panel adds `m1`
halfway up the right side and `m2` halfway up the left.

The thirty-ninth pair shows the two open chains in
[Bridge Loops §2](../operators/BRIDGE_LOOPS.md#2-the-structural-picture).
Each new rung joins vertices with matching indices. The two middle
rungs each bound two faces.

The fortieth pair shows the first band in
[Bridge Loops §7.2](../operators/BRIDGE_LOOPS.md#72-what-the-angle-metric-changes).
The view from +Z preserves the plan positions and hides the unit
height of vertex 2. The triangle on 0, 1 and 3 keeps its identity.
The two faces meeting at the heavy edge have new IDs after rotation.

The forty-first pair shows the shared endpoint in
[Bridge Loops §3.4](../operators/BRIDGE_LOOPS.md#34-selections-with-a-branch-vertex).
The six wires stay fixed. The heavy edges mark the list kept at
step 2 above and the additional list kept at step 3 below.

The forty-second pair shows the isolated vertex in
[Contextual Create §5](../operators/CONTEXTUAL_CREATE.md#5-branch-2-an-isolated-vert-closes-an-open-chain).
The lower view adds the wires from v4 to v0 and v3. The pentagon
has no face until the fill in §6.

The forty-third pair shows a free cloud in
[Contextual Create §10](../operators/CONTEXTUAL_CREATE.md#10-branch-7-the-vert-cloud-n-gon-last-resort).
The reference normal points along +Z toward the camera. The angular
sort starts at R on the right. The first loop of the new face runs
from UR to R along the closing edge.

The forty-fourth pair shows the two fans in
[Create Cone §3](../operators/CREATE_CONE.md#3-edge-and-face-construction).
An eight-segment cylinder has both radii set to 2, depth 2.5,
an identity transform and both cap flags set. The view from above
isolates sector 0–1. The bottom rim arrow points down and the top
rim arrow points up.

The forty-fifth pair shows the wall of the same cylinder in
[Create Cone §3](../operators/CREATE_CONE.md#3-edge-and-face-construction).
Viewed from outside, the quad at segment 1 climbs rung 0. The
closing quad descends it. The view from slightly above puts
rung 0 lower on the page than rungs 1 and 7.

The forty-sixth pair shows the eight sign combinations in
[Create Cube §2.1](../operators/CREATE_CUBE.md#21-the-eight-corners-and-their-creation-order).
With size 2 and the identity transform, each coordinate is −1 or
+1. The view from (1, −2, 1) toward the origin places corner 2
behind the centre of the −y face. The translucent faces let the
reader follow all three edges from 2.

The forty-seventh pair shows the lattice in
[Create Grid §2.1](../operators/CREATE_GRID.md#21-the-local-lattice).
With size 3 and the identity transform, the view from +z shows
three columns of width 2 and two rows of height 3. Output indices
5 and 6 mark the only vertices with four incident edges.

The forty-eighth pair shows two bands in
[Create UV-Sphere §3](../operators/CREATE_UVSPHERE.md#3-edge-and-face-construction).
The sphere has radius 2, six longitude segments and four latitude
segments. Viewed from outside with north up, longitude 1 appears
to the left of longitude 0. Both faces wind counterclockwise.

The forty-ninth pair shows both pole triangles in
[Create UV-Sphere §3](../operators/CREATE_UVSPHERE.md#3-edge-and-face-construction).
With three latitude segments, the two rims belong to one quad
in each sector. The north triangle follows its rim to the right
and the south triangle follows its rim to the left. The quad
uses each edge in the opposite direction.

The fiftieth pair shows the survivor in
[Dissolve Faces §4.1.4](../operators/DISSOLVE_FACES.md#414-the-survivor-rule-and-a-worked-trace).
The two fins on 2–3 reach 1.2 units above and below the row of
unit quads. The heavy outline traces the new octagon. The inset
arrows follow f2, which still shares three edges with the octagon
before cleanup removes f2.

The fifty-first pair shows the wire hexagon in the
[Edgeloop Fill introduction](../operators/EDGELOOP_FILL.md).
The view from +z puts 0 and 5 along the bottom. Edge (0,1)
comes first in both creation and buffer order. The walk starts
at 0 and leaves for 1. With no votes, the face keeps the walk's
direction and its first loop runs from 5 to 0.

The fifty-second pair shows the grid in the
[Edge-Net Fill introduction](../operators/EDGENET_FILL.md).
Both panels use the nine vertices and twelve edges of §6.2.
The lower panel uses the final face cycles after the second cap
flips. Only the fills change in this view. The four edges at
vertex 4 each separate two quads.

The fifty-third pair shows the same four caps in
[Edge-Net Fill §6.2](../operators/EDGENET_FILL.md#62-winding-of-caps-the-flood-never-reaches).
Before recalculating normals, Caps 2 and 3 both use 7 → 4.
Afterward Cap 2 uses 4 → 7. Its head stays at 7. Each inset
dot near the centre starts a different cap's loop at vertex 4.

The fifty-fourth pair shows the one-chain case in
[Edge-Net Prepare §5.1](../operators/EDGENET_PREPARE.md#51-one-chain-one-connecting-edge).
The chain follows three sides of a unit square from a at bottom
left to b at top left. The new edge stores a first and b second.
Both panels show wires only.

The fifty-fifth pair shows the frame in the
[Grid Fill introduction](../operators/GRID_FILL.md).
The heavy edges mark the two input sides. The first marked edge
runs from 0 to 1, so discovery reaches 2 as the lattice origin
(§3.4a). Lattice x increases to the left in this view. The wires
cast no votes, so §7's base order gives four clockwise quads.

The fifty-sixth pair shows the pentagon in
[Holes Fill §6.1](../operators/HOLES_FILL.md#61-custom-data-inheritance-use_data).
Heavy strokes mark the selected rim and both wires. The caps
reuse all seven edges. The fixture lists A, B and C in build
order. Read the table from C to A to follow the corner data
at vertex 0. The three repeating tints identify no donors.

The fifty-seventh pair shows the skewed example in
[Inset §5.6](../operators/INSET.md#56-one-seam-boundary-verts-the-mesh-boundary-case).
Only f0 is tagged. The heavy rails anchor v1 and v2 before the
split. The seam copy anchors v1' and v2' after it. With even
offset and thickness 1.5, the lower copy rises by 0.5 and the
upper copy drops by 0.75. Both move 1.5 units to the left.

The fifty-eighth pair shows the four tagged triangles of the fan in
[Inset §6.3.1.1](../operators/INSET.md#6311-the-behind-pair-at-a-fan-hub-which-two-inset-faces).
The upper panel starts after the hub has moved. The lower panel
adds the two walls and their three side edges. H–C belongs to both
walls. The two heavy edges each belong to one wall and one end
triangle. The drawing omits the untagged faces at C.

The fifty-ninth pair shows the square in the
[Join Triangles introduction](../operators/JOIN_TRIANGLES.md).
Triangle t1 attaches to e last, so its loop from 2 to 0 is the
radial entry. The join takes t1 first. Its first edge 0–1 lies
on the perimeter, so the new quad starts at 0 and goes to 1.

The sixtieth pair shows the square in
[Poke §2](../operators/POKE.md#2-the-structural-picture).
The sides keep their clockwise order from v0 at the upper left.
The centre disk starts at the spoke from v_c to v0. The other
three spokes store the outer corner first. Each spoke separates
two triangles that traverse it in opposite directions.

The sixty-first pair shows the two quads in
[Recalculate Face Normals §4.3](../operators/RECALC_FACE_NORMALS.md#43-worked-propagation).
Vertex 3 lies farthest from the component centroid, so A seeds
the flood. B keeps its first loop at 1 as its use of the shared
edge reverses. The radial entry moves from B1 to B2.

The sixty-second pair shows the two wires in
[Remove Doubles §2](../operators/REMOVE_DOUBLES.md#2-the-structural-picture).
In connected mode with b first and `dist` set to 1.5, both a and c
lie one unit from the seed b. Each maps to b, so both wires
collapse. The isolated vertex d stays three units to the right of b.

The sixty-third pair shows one quad in
[Reverse Faces §2](../operators/REVERSE_FACES.md#2-what-reverse-means-winding-and-normal).
Viewed from +Z, the loop at a points right toward b before
the reversal and up toward d afterward. Each loop keeps its
vertex and takes the edge its predecessor used.

The sixty-fourth pair shows the diamond in
[Rotate Edges §2](../operators/ROTATE_EDGES.md#2-the-structural-picture).
The last face to attach to e is f_b. With `use_ccw` false the
join starts at b on f_b. The split from c to a gives the left
triangle its first corner at c and the right one at b.

The sixty-fifth pair shows the grid in
[Rotate Edges §5](../operators/ROTATE_EDGES.md#5-the-selection-sweep-interaction-worked).
With `use_ccw` false the four rotations create edges from 6 to 4,
4 to 2, 3 to 1 and 3 to 2, in that order. Edge 3–4 stays in
place. Its last proposed replacement would pass through 4.

The sixty-sixth pair shows G in
[Subdivide Edges §7.1.3](../operators/SUBDIVIDE_EDGES.md#713-granularity-per-connect-not-per-face-partial-stripping-is-real).
With three cuts per side, G has sixteen rim vertices before
the fill. With the anchor at v0 in the upper left, the bars
of [§9.5.1](../operators/SUBDIVIDE_EDGES.md#951-fully-cut-quad-the-n1-n1-grid) run down the page.
The cell at v2 keeps G’s handle. The heavy outline marks
the cell at v1, where A3 and B1 lie opposite each other.

The sixty-seventh pair shows the three cuts in
[Subdivide Edges §9.5.3.1](../operators/SUBDIVIDE_EDGES.md#9531-one-edge-quad-the-half-split-two-hub-fan).
The upper view starts after the cuts on v0–v1. The first two
spokes go to v3 and the next two to v2. Each spoke’s radial
walk starts at the cut. The middle triangle has a heavy outline.
The triangle at v1 keeps the parent face.

The sixty-eighth pair shows four cuts in the same section.
Each cut has one spoke. The heavy outline follows the span
between the two middle cuts, their spokes and the uncut top
edge. Two triangles lie on each side of this quad.

The sixty-ninth pair shows the FAN template in
[Subdivide Edges §9.5.3.6](../operators/SUBDIVIDE_EDGES.md#9536-two-adjacent-edge-quad-innervert-path-and-fan).
The spokes connect p1, q2, p2 and q1 to v3 in that order.
The last two spokes bound the quad at v1. The triangle
along the top edge keeps the original face.

The seventieth pair shows INNERVERT in the same section.
The first chord runs p2 → c2 → q1 and the second p1 → c1 → q2.
The heavy chain joins c2 to c1 and c1 to v3. The quad at v1
keeps the original face and has a flat corner at c2.

The seventy-first pair shows PATH in the same section.
Connect p1 to q2, then p2 to q1. The heavy diagonal joins v0
to v2 last. The two quads share the first diagonal. Its
radial walk still starts at p1 after the second split moves
the opposite loop to the new quad.

The seventy-second pair shows the three cut edges in
[Subdivide Edges §5.3](../operators/SUBDIVIDE_EDGES.md#53-quad-three-edges-cut).
Connect m01 to m12 and m23 to m12 to cut off the corners at
v1 and v2. The heavy edge from m01 to m23 closes the midpoint
triangle. The quad on its left keeps the uncut side v3–v0.

The seventy-third pair shows the single corner cut in
[Subdivide Edges §5.2.1](../operators/SUBDIVIDE_EDGES.md#521-adjacent-edges-straight_cut-the-default-implementable).
The bottom and right sides already have midpoints. Joining
them leaves the triangle at v1 on the original face. The
pentagon starts at v0 and follows the new edge from m01 to m12.

The seventy-fourth pair shows the two passes in
[Subdivide Edges §9.5.3.4](../operators/SUBDIVIDE_EDGES.md#9534-three-edge-quad).
The octagon lies between v0–v3 and the triangles at v1 and v2.
The lower view adds the two strip cuts. The last split moves the
loop from c2 to a1 onto D. The radial walk on the first strip cut
still starts on C at a1.

The seventy-fifth pair shows the triangle in
[Subdivide Edges §6.2](../operators/SUBDIVIDE_EDGES.md#62-triangle-two-edges-cut).
The two cut sides meet at v1. The heavy edge joins their midpoints
and leaves the triangle at v1 on the original face. The new quad
starts at v0 and closes along the uncut side from v2.

The seventy-sixth pair shows the hexagon in the
[Triangle Fill introduction](../operators/TRIANGLE_FILL.md).
The rim starts with edge 0–1. All six corner magnitudes tie.
At 0 the shorter edge leads to 5, giving a normal toward +Z.
The sweep visits 3, 2, 4, 1, 5 and 0. Each heavy diagonal
separates two triangles that use it in opposite directions.

The seventy-seventh pair shows the nested triangles in
[Triangle Fill §1.2.4](../operators/TRIANGLE_FILL.md#124-the-sweep).
Both panels use the sweep coordinates. The heavy edges connect
the two wires. The step table gives the clockwise walks in this
frame, leaving room in the drawing to see the narrow triangle
Cpr beside the empty hole.

The seventy-eighth pair shows the two struts in
[Wireframe §4.4](../operators/WIREFRAME.md#44-the-strut-quads-bridging-original-edge-to-inset-edge).
The tagged rectangle has normals along +Z. With thickness 4,
zero bias and even offset, the inset edge lies two units
inside the rectangle. The shell edges lie two units above
and below it. The lower view isolates the pair for a → b.
Both quads use the same heavy edge.

The seventy-ninth and eightieth pairs show the face between
two rows in [Offset Edgeloops §3.4](../operators/OFFSET_EDGELOOPS.md#34-phase-4-re-split-the-touched-faces-into-rails).
The result of the first split starts the second pair at the
same scale. Face f stays at row a and g keeps row b.

The eighty-first pair shows the three-segment rail in Case B
of the same section. Only the two end cuts exist before the
split. The drawing opens the gap between the rail and the row
so the input face remains visible.

The eighty-second pair shows the replacement in
[Wireframe §2](../operators/WIREFRAME.md#2-the-structural-picture).
The square has side 4.6 and normals along −Z. With thickness
2.1, zero bias, even offset and no relative scaling, each inset
corner lies 1.05 inside both adjacent sides. The − and + vertices
lie at z = 1.05 and −1.05. Viewed from +Z, they project to the
same ring. The drawing shifts each − dot inward by 0.76 along
X and 0.31 along Y. Face opacity 0.4 keeps the rear edges visible.

The eighty-third pair compares the two ways to join the chains in
[Edge-Net Prepare §5.2](../operators/EDGENET_PREPARE.md#52-two-chains-two-connecting-edges-bowtie-avoided).
The heavy wires join a–c and b–d under “Clean ring” and a–d and b–c
under “Bowtie”. Only the four dots are vertices. The diagonals cross
without joining.

The eighty-fourth pair compares the unit circles in
[Find Doubles §4.1](../operators/FIND_DOUBLES.md#41-the-flood-from-each-unclaimed-vert).
The wires and vertices stay fixed. Vertex 2 lies outside
the circle centred on 0 and inside the one centred on 1.
Neither crossing in the first view adds a vertex.

The eighty-fifth pair compares the inputs in
[Holes Fill §4.4](../operators/HOLES_FILL.md#44-the-overlap-test).
The six heavy wires surround triangle 0–2–4–0 in both views.
The spur meets vertex 3 on the left or 5 at lower right.
Each mesh numbers its two outer tips 6 and 7. Their fixture IDs
start with `s3_` in the upper view and `s5_` in the lower view.

The eighty-sixth pair compares the two settings of `use_cap_endpoint` in
[Offset Edgeloops §5](../operators/OFFSET_EDGELOOPS.md#5-endpoint-caps-use_cap_endpoint).
Both views keep the four quads to the left of v. With the cap,
the two triangles at v share v–r. Without it, the far piece
keeps its ID and runs from R to v. The cuts at u and d still
lie at v in the model.

The eighty-seventh pair shows the symmetric T-junction in
[Solidify §7.4](../operators/SOLIDIFY.md#74-non-manifold-region-edges).
Both views precede the flip. The first isolates the coplanar
wings. In the whole input, wing 2 overlaps wing 1 in projection.
The two 0→1 arrows stay separate because the inset on wing 2
is larger. Face opacity 0.33 keeps the rear arrow visible.

The eighty-eighth pair shows the unit quad in
[Transform §2](../operators/TRANSFORM.md#2-the-structural-picture).
All four vertices move. Vertex 0 reaches the old position of
vertex 3 at (0, 1). The fixed ticks show edge 0–1 growing from
one unit to two as it rises from y = 0 to y = 1.

The eighty-ninth pair compares the two dissolved outlines in
[Triangle Fill §3.3](../operators/TRIANGLE_FILL.md#33-which-side-the-fill-faces).
Both disks at 0 start at e0. On the square the lengths tie, so
the first step from 0 follows e0 toward 1. On the rectangle e3
is shorter, so the first step follows e3 toward 3. The arrows
show winding viewed from +Z.

The ninetieth pair shows a fan of six triangles in
[Smooth Laplacian Vert §2](../operators/SMOOTH_LAPLACIAN_VERT.md#2-the-structural-picture).
The rim stays fixed. Only c moves, from z = 1 to z = ½.
The lower panel displays the same vertex as `c'`. Compare its
height above the line through n0 and n3 in both views.

The ninety-first pair compares selected faces and the outer edges
in [Smooth Laplacian Vert §6.3](../operators/SMOOTH_LAPLACIAN_VERT.md#63-the-boundary-row-and-the-empty-length_sum-guard).
Both panels use the same grid. The four b vertices surround the
unselected face. Only o vertices touch the fourteen heavy edges
that supply length weights.

The ninety-second pair shows the four quads in
[Smooth Vertices §2](../operators/SMOOTH_VERT.md#2-the-structural-picture).
The perimeter stays at z = 0. Only c moves, from z = 1 to z = 0.
The upper quads are nonplanar. Both panels show the four
outlines and their counterclockwise walks without fills.
The lower panel labels the centre `c'`.

The ninety-third pair compares two offsets in
[Bevel §7.10.1](../operators/bevel/07-10-edge-clamp-overlap.md#7101-the-visits).
The face stays intact. At d = 0.375 the two reaches leave half
the spoke free. At d = 0.75 the feet coincide at its midpoint.

The ninety-fourth pair compares two profiles in
[Bevel §8.9.4.1](../operators/bevel/08-09-04-spread.md#8941-a-large-spread-to-offset-ratio-how-the-miter-reaches-the-8221-2-band).
The ring selects the foot on the line through the start of each
profile. Reflection takes the line through A1 to the line through
B3. That line comes second above and first below.

The ninety-fifth pair compares two results from the same quad in
[Reverse Colors §2.1](../operators/REVERSE_COLORS.md#21-contrast-with-reverse-faces).
Read the letters in walk order from v0. Reverse Faces gives
A, D, C, B. Reverse Colors gives D, C, B, A.

The ninety-sixth pair uses the same quad for
[Reverse UVs §2.1](../operators/REVERSE_UVS.md#21-contrast-with-reverse-faces).
Each letter identifies the active UV at its corner. From v0 the
upper walk starts at A and reaches v3 first. The lower walk
starts at D and reaches v1 first.

The ninety-seventh pair shows the hexagon in
[Connect Verts §2](../operators/CONNECT_VERTS.md#2-the-structural-picture).
The stars mark 0, 2 and 4. The three chords join those vertices
without moving any corner. The first split from 0 to 2 leaves f
on the triangle 0 → 1 → 2 → 0. The label c1 marks this cap.

The ninety-eighth pair shows the isolated quad in
[Subdivide Edges §5.1](../operators/SUBDIVIDE_EDGES.md#51-quad-one-edge-cut).
The upper view starts after the cut on v0–v1. With
`use_single_edge` on, join m01 to v3 and then to v2.
The face f keeps the side m01–v1 and carries the label f3
in the lower view.

Each pair supplies `states.before` and `states.after` with its own vertices, edges
and faces. The builder validates both before replacing any scenes. It
records both snapshots in `rm_topology` under the same keys and marks each
panel's objects with `rm_panel`. The renderer reads the supplied results.
It does not run the Euler operators.

Keep IDs within each domain across the edit. In `radial-collapse`, the
edge called `wire` joins B to R before and M to R after. In
`radial-face-split`, two perimeter loops change owner. List each boundary
from its head, which is at v3 for f2 in that example. Face colors follow
IDs even when the order of faces changes.

Use `presentation.face_names` to give faces display names in both
panels. A panel's own `face_names` replaces the whole shared map
in that panel. Each unlisted face displays its ID. Use the ID for
`face_labels`, label offsets and tint. Giving a face a name leaves
it unlabelled unless `face_labels` selects it.

For example, `connect-verts-hexagon` sets
`"face_names": {"f": "c1"}` in `presentation.after`.
Run `python3 -m unittest test_topology.FaceNameTests` here.

Each state can specify `radial_entries` by edge ID. For example,
`"radial_entries": {"e12": "B"}` starts the walk at B in the reversed
mesh. The cyclic links stay in listed order. Omit the override for a
wire or for an edge whose last listed use is its entry.

Set `view`, `ortho_scale`, `resolution`, `model_scale`, `model_offset` and
`label_size` once in `presentation`. The offset is relative to each panel
centre. By default, surviving vertices keep their coordinates and
appear half a frame height apart. Place the four label lists, `label_offsets`,
`highlight_edges`, `highlight_loops` and inset choices under
`presentation.before` and `presentation.after`. Use empty lists when
no labels or loop glyphs apply. Each highlighted loop gets a dot and a
filled arrow on its own face. `entry_edge` selects the edge whose entry
gets a black open arrow. `entry_offset` places the word “entry” relative
to that loop's inset dot.

When a vertex moves, keep its ID and give each state its own XYZ
coordinates. In the shared `presentation`, list exactly the IDs
present in both states whose coordinates differ, in any order.
For example, `"moved_vertices": ["M", "N", "P"]` moves three points.
Use each ID once as a nonblank string. Omit the field or use `[]`
when all shared vertices stay fixed. Leave new and removed vertices
out of the list. Only `before_after` accepts this field.

Use a single `view` for a moving pair. Omit camera roll, model
rotations, `model_view`, `model_roll` and view overrides. The dot,
incident geometry, labels and any measurement anchored to the
vertex follow its position in each state. Display offsets apply
after projection and stay the same for each surviving vertex.

The `icosphere-projection` sample shows one top triangle from
[Create Icosphere §3](../operators/CREATE_ICOSPHERE.md#3-subdivision-to-a-geodesic-sphere).
A, B and C stay on the unit sphere. M, N and P move from the midpoints
of AB, BC and CA along rays from the origin to the sphere. The heavy
triangle M–N–P–M keeps all three neighbours. Viewed from (8, 0, 1),
N appears above the chord BC after projection. Run
`python3 -m unittest test_topology.MotionTests` in this directory.
To render the pair use the [scratch recipe](#check-one-pair-in-scratch)
with `id=icosphere-projection` and select from `samples`.

To change a vertex label, set `vertex_names` in `presentation.before`
or `presentation.after`. Each panel maps its own vertex IDs to text.
Use printable, nonempty names without surrounding whitespace.
Missing keys display the ID. Multiple vertices can share a name.
Keep `vertex_labels`, offsets, highlights, measurements and edge
endpoints keyed by ID. Naming a vertex leaves it unlabelled unless
`vertex_labels` selects it.

The `collapse-chain` sample follows
[Collapse §§4.1–4.2](../operators/COLLAPSE.md#4-survivor-and-centroid-rules).
Visit e0, e1 and e2 in order. The first endpoint of e2, v2, survives
at x = (0 + 1 + 1 + 3 + 3 + 7) / 6 = 2.5. The upper panel displays
v2 at x = 3. In the lower panel `"vertex_names": {"v2": "v_m"}`
labels the isolated vertex at its new position. Select
`id=collapse-chain` from `samples` in the
[scratch recipe](#check-one-pair-in-scratch). Run
`python3 -m unittest test_topology.VertexNameTests` in this directory.

Set `presentation.before.heading` to name the upper mesh and
`presentation.after.heading` to name the lower mesh. Omit either field
to keep “Before” or “After” in that panel. The same defaults apply to
pairs with measurements or display groups. Use a nonempty, printable
string without leading or trailing whitespace. Case, punctuation and
interior spaces appear as written. Keep the text short enough to fit
on one line. A shared `presentation.heading` is invalid. A single
`measured_section` has no heading.

### Label a value at a face corner

In either panel of a pair, use `corner_values` to label a subset of
`highlight_loops` on filled faces. For example, put this field in
`presentation.before` to place A beside the start dot of L0.

```json
{"corner_values": {"L0": {"text": "A", "offset": [0.39, 0.39]}}}
```

Use printable text without surrounding whitespace and a nonzero
[right, up] offset from the projected dot in scene units. Keep the
text inside the face, closest to its own start and clear of the
winding arrows. Use the loop ID even if the vertex label changes.
Omitting the field or using `{}` leaves the panel without values.
The `loop_labels` list controls loop names independently.

Each value has `rm_domain = corner_value`. Its `rm_panel` and
`rm_element_id` identify the panel and loop. The loop supplies
`rm_loop_face` and `rm_start_vertex`. The 3D inset start is
`rm_anchor_position`. The scene check compares the anchor and
text position to within 0.00001 scene units.

Run `python3 -m unittest test_topology.CornerValueTests` here.
In the [scratch recipe](#check-one-pair-in-scratch), select
`corner-pivot` from `samples`. Select `reverse-colors-winding` and
`reverse-uvs-winding` from `figures`.

- `corner-pivot` shows the ownership rule in
  [Collapse §6.2](../operators/COLLAPSE.md). In this synthetic
  example both faces along the heavy edge have [a] at v1. The
  third face meets them only at v1 and has [b] there.
- `reverse-colors-winding` compares the two results in
  [Reverse Colors §2.1](../operators/REVERSE_COLORS.md#21-contrast-with-reverse-faces).
  From v0 follow the upper arrow to v3 and the lower one to v1.
  The upper walk keeps A at v0. The lower walk puts D there.
- `reverse-uvs-winding` uses the same walks and labels for the
  active UV layer.

### Draw a face without a fill

Use `layout: "mesh_outline"` for a single mesh with at least one
unfilled face. Supply the same label and highlight lists as for a
panel of a pair. Put `outline_faces` in the presentation of the
single view, or in the individual `before` or `after` panel of a
`before_after` pair. Other faces keep their fills.

The outer keys are face IDs. For each face give every loop one
record and include all its loop IDs in `highlight_loops`. For
example, the `crossed-strip` sample uses

```json
{
  "highlight_loops": ["L0", "L1", "L2", "L3"],
  "outline_faces": {
    "strip": {
      "L0": {"offset": [-0.23, 0.25], "tip": 0.23},
      "L1": {"offset": [0.23, -0.25], "tip": 0.79},
      "L2": {"offset": [-0.37, -0.25], "tip": 0.23},
      "L3": {"offset": [0.37, 0.25], "tip": 0.79}
    }
  }
}
```

Each `offset` moves the inset start from the projected vertex by
[right, up] in scene units. Use a nonzero vector. The start must be
closer to its own vertex than to any other projected vertex. The
inset side must advance along the projected outgoing edge. A side
seen end-on fails this check. The arrow extends from the start
towards the next inset start. Set `tip` to a fraction strictly
between 0 and 1 that leaves a visible gap before the next dot.

The faint perimeter closes in stored loop order on a plane 0.25
scene units in front of the nearest vertex. The renderer draws
each mesh edge at full length and keeps every XYZ coordinate.
The perimeter carries the face ID and the ordered loop IDs.
The empty interior gives no surface or triangulation.

Choose one fixed view, scale and square or portrait frame. A pair
may declare moving vertices. Omit model and camera rotations, view
overrides, display groups, highlight overlays and XY section marks.
A single view has no heading.

Run `python3 -m unittest test_topology.OutlineTests` here. For the
[scratch recipe](#check-one-pair-in-scratch), select an ID from
`samples` in place of `figures`.

- `crossed-strip` follows cA → cB → sB → sA → cA in Bevel §7.8.3.
  Inset the two starts at each end into that end’s lobe. Both
  rail tips stop before the X. Neither rail has a vertex there.
- `reflex-pentagon` follows 1 → 2 → 3 → 4 → 5 → 1 from +Z in
  Bevel §8.9.3.2(g). The short sides are 1–2 and 3–4.
- `fold-perimeter` keeps the two filled quads above the unfilled
  perimeter 0 → 1 → 4 → 5 → 2 → 3 → 0 in Dissolve Edges §5.2.5.
- `fan-b` isolates two quads in Dissolve Faces §5.2. Follow
  c → a → s → t → c and a → c → u → s → a on opposite sides of
  c–a and a–s. Each shared edge has two uses within this crop.

### Separate projected vertices in a pair

Put `display_groups` in the panel that needs a wider drawing.
Every member of a group projects to the same point before the
offsets. The members may have different depths. The ring marks
that projection. Dashes connect the ring to each displaced dot.
A dot with offset [0, 0] stays inside the ring.

```json
{
  "display_groups": [
    {
      "id": "a0",
      "members": [
        {"vertex": "a0", "offset": [0, 0]},
        {"vertex": "a0'", "offset": [0, -1.08], "bend": [-0.39, -0.54]}
      ]
    }
  ]
}
```

Give each group a distinct ID within the panel. List each vertex
at most once. Use [right, up] in camera-plane scene units for
`offset` and the optional `bend`, both measured from the projected
source. A bend routes the dashes around a real edge connecting
the same dots. A single displaced member can show a point on an
edge. To name the whole group, add `"label": "h0"` and
`"label_offset": [0, 0.5]` to the group.

Use one view and scale across the pair. Omit rotations, view
overrides and measured sections. A surviving vertex keeps its
offset in both panels. An unlisted vertex has offset [0, 0].
Leave at least 0.32 units between ring centres, 0.16 between
displayed dots and 0.24 from each displaced dot to any ring
centre. Put a bend more than 0.14 from its source and more than
0.08 from the dot. Check the dashes by eye for overlap with
other strokes.

Only the drawing moves. The offset keeps the member's depth
and moves its incident geometry, labels and winding marks with
it. A face of zero model area needs a simple, planar boundary
with visible area after displacement. The rings and dashes use
`rm_domain = correspondence`. Each mark carries the group ID in
`rm_element_id`, the panel, role and part number. Each dash
also names its vertex in `rm_member`. The topology snapshot
keeps every model coordinate, edge and corner.

In the two row splits each primed point lies on its
original. The gaps at rows a and b
exist only in the drawing. Follow the bent dashes back to the rings.
The heavy edge b0'–b1' splits g and leaves h between the rails.

Three local samples check the drawing rules. `offset-cuts`
uses three then four coincident vertices in an oblique view.
`flat-triangle` pulls the middle point off a straight edge in the
drawing. `shell-pair` separates two dots at different depths
under one label. These are geometry checks, each with two panels.

Run `python3 -m unittest test_topology.DisplayTests` from this
directory. To check the second split and all three samples use the
[scratch recipe](#check-one-pair-in-scratch) and replace the
assignment to `data["figures"]` with

```python
ids = {"offset-rows-second", "offset-cuts", "flat-triangle", "shell-pair"}
records = data["figures"] + data["samples"]
data["figures"] = [record for record in records if record["id"] in ids]
```

Omit the render and export options to verify the saved scenes
alone. For a preview of the second split set `ids` to
`{"offset-rows-second"}` and keep the export options.

### Measure a section

Use `layout: "measured_section"` for a single XY drawing. Give it
the same mesh and label lists as one state of a pair. An empty
`vertices` object with empty `edges` and `faces` arrays gives a
construction drawing. Put the marks in `presentation.section`.
In a `before_after` figure put them in `presentation.before.section`,
`presentation.after.section` or both.

Use `view: [0, 0, 1]` and z = 0. Keep the camera and model unrotated.
The frame is square or portrait. Multiply both coordinates by
`model_scale`, add `model_offset`, then add the panel centre.
One scale serves both panels and every measured radius. Positions
are in model units. Stroke widths, symbol sizes, `label_size` and
label offsets are in the camera plane.

A section has a `points` list and optional `paths` and `circles`
lists. Give each item its own string `id` across all three lists.

- Use `xy: [x, y]`, `vertex` with an existing vertex ID or one of
  the constructions below. Omit `mark` for an invisible anchor. Use `"ring"` for
  a hollow comparison mark and `"cross"` for a sample. A ring on
  a vertex leaves the solid dot at its centre. To name a point,
  give it a `label` and an `offset` pair.
- A path lists point IDs in `points`. Use `role: "span"` for a
  heavy measured line, `"extension"` for dashes or `"guide"` for
  a thin line. A grid or tick uses separate guide paths. Adjacent
  points must differ.
- A circle takes a point ID in `centre` and a positive `radius`.
  A unit circle has the same diameter in both panels.

Measurement objects carry `rm_domain = measurement`, the item ID
in `rm_element_id`, a role in `rm_role` and a zero-based `rm_part`
for each stroke of a cross or dashed line. They create no mesh
elements. At a crossing, both paths or edges continue unbroken.
The verifier compares the actual saved strokes, symbols and labels
with the disk fixture.

`bevel-pipe-clamp` shows the [pipe clamp](../operators/bevel/08-05-05-05f6-pipe.md)
at y = −0.0667. Follow the dashed extension from the cross at
x = −0.333 to the nearer end of the heavy span. The dot in the
ring at −0.200 is the result. The other ring marks +0.200.
Use the [scratch recipe](#check-one-pair-in-scratch) with
`id=bevel-pipe-clamp` to render this single section.

`bevel-closing-chord` shows the first measurement in
[Bevel §8.6.4](../operators/bevel/08-06-04-spacing-and-parity.md#closing-chord-term).
Both views use the same part of the curve at r = 8. The upper view
adds 0.75 to v for display. Crosses mark samples. The lower ring
marks the perpendicular foot halfway to the mirror sample.
Use `id=bevel-closing-chord` in the scratch recipe.

`bevel-successor-row` shows the source grid in
[Bevel §8.9.5.4(c)](../operators/bevel/08-09-05-03-outer-miter-cap.md#saturating-g-rim).
Solid guides mark integer positions. Each dashed line joins a ring
on the profile row to a cross on row 2 at the same fractional
position. Use `id=bevel-successor-row` in the scratch recipe.

`subdivide-edgering-bow` compares two distances on the barrel in
[Subdivide Edge-Ring §6.2.3](../operators/SUBDIVIDE_EDGERING.md#623-surface-placement).
In (radius, z) subtract the LINEAR point (1.5 + 0.2t, 1 + t)
from each detail. Then shift the lower detail down by 0.032 at
t = 1/3 and the upper one up by 0.032 at t = 2/3. Both views
use the same scale. Each ring marks the perpendicular projection
of the SURFACE dot onto the chord. Use `id=subdivide-edgering-bow`
in the scratch recipe.

`subdivide-edgering-radius` shows the angle-zero rung in
[Subdivide Edge-Ring §6.3.4](../operators/SUBDIVIDE_EDGERING.md#634-worked-shape-size-values-cuts-2).
The section uses (radius, z) with h = 2. At both interior heights
the cross lies at radius 1 and the dot at 37/27. The three solid
segments join the four vertices of the rung.
Use `id=subdivide-edgering-radius` in the scratch recipe.

`find-doubles-open-seed` anchors a unit circle to vertex 0
under “Seed 0” and to vertex 1 under “Seed 1”. The squared
distances from the centres to vertex 2 are 1.17 and 0.90.
Use `id=find-doubles-open-seed` in the scratch recipe.

`transform-quad` uses fixed XY points for the two rulers. The ticks
stay in place as the vertices move. Use `id=transform-quad` in the
scratch recipe.

#### Measure from mesh edges

Give each point exactly one source. A construction can use a point
listed earlier in the same section. Edge names refer to the mesh in
that panel. Changing an endpoint moves the construction with it.

| Point source | Position |
| --- | --- |
| `"slide": {"edge": "g", "from": "0", "distance": 0.4}` | Walk 0.4 units along g from its endpoint 0. Either endpoint can start the walk. The distance must lie between zero and the edge length, inclusive. |
| `"meet": [["left", "right"], ["bottom", "top"]]` | Intersect the two lines through these pairs of points. Each line extends beyond the segment. |
| `"foot": {"point": "near", "edge": "s"}` | Drop a perpendicular from near to the line of s. Add `"clamp": true` inside the foot to keep the nearest point on the segment. |
| `"shift": {"point": "v", "by": [-0.23, 0]}` | Add the vector to v in model coordinates. Shift both ends equally to draw a dimension beside the mesh. |

Either line in a meet can take the form `{"edge": "s"}`. Add
`"left": 0.375` inside that object to offset the line to the left
as you walk from the first listed endpoint to the second. A negative
value moves it right. Alternatively, add `"through": "B"` to take
a parallel through B. Both lines need a direction and their
intersection must be unique. All inputs and results must be finite.

In the [scratch recipe](#check-one-pair-in-scratch), select
`corner-reaches`, `parallel-seeds` and `planar-meet` from `figures` and the
other three examples from `samples`.
Run `python3 -m unittest test_topology.FaceMeasurementTests` here.

- `face-chords` uses local (u, v) on the rectangle in Bevel §§7.9.3
  and 8.7.7.3. World position is (1 − u, v − 0.75, −0.5).
  Rings mark the slides. As w_h drops from 1 to 0.6 the cross
  moves left on the page from u = 0.4 to 0.24. World x rises
  from 0.60 to 0.76. Both horizontal chords stay at v = 0.3.
- `corner-reaches` shows the face in Bevel §7.10.1 from +Z.
  Follow 0 → 1 → 2 → 3 → 0 clockwise. Each offset lies
  to the right of the directed side. From each cross, follow the horizontal
  dashes to the ring on 1–2. The spans on the left measure from
  1 and 2. At d = 0.75 one ring marks both feet.
- `parallel-seeds` uses XY in
  [Bevel §8.5.5.5(f.5)](../operators/bevel/08-05-05-05e-parity-and-profile-variants.md#centreline-seeds).
  From B_i at (0.6, 0.6) trace the horizontal parallel to the ring
  on the out edge and the vertical parallel to the ring on the in
  edge. Use `id=parallel-seeds` in the scratch recipe.
- `planar-meet` uses XY in the same section. Equal spans of 0.2
  meet at (0, 0.3) on the intact spoke. The crosses mark B_{i+1} on
  the left and B_i on the right. Use `id=planar-meet` in the scratch recipe.
- `guard-heights` uses (u, z) in Bevel §8.7.7.5. Set u = y + 1
  above and u = 1 − x below. At u = 0 the upper crossing stays
  at z = 0.05. The lower one reaches 0.35 on the extension.
  The ring marks the clamped result at vertex 4, z = 0.25.
- `half-quad` uses XY on the unit square in Bisect plane §2.
  Two slides locate the trace at x = 0.5 above. The lower face
  has a mesh edge between the two new vertices there.

### Magnify a measured angle or part of a chord

Use `layout: "linked_detail"` with empty `vertices`, `edges` and
`faces`. Set `view` to [0, 0, 1]. Give the square or portrait
frame its `resolution`, `ortho_scale` and `label_size`. Describe
the planar construction once in `presentation.detail`.

- In `points`, give each point an `id` and an `xy` pair. For a
  sample inside a segment, give its ID and use the segment's name
  in `along` with a `fraction` strictly between zero and one.
- In `segments`, give each straight line an `id`, two ordered
  `ends` naming XY points and a `role`. Use `line` for a solid
  reference, `extension` for dashes and `span` for a heavy chord.
- In `views`, put the `overview` first. The views occupy equal
  bands from top to bottom. Give each an `id`, a point ID as
  `anchor`, an `origin` pair relative to the band centre and a
  positive `scale`. From the origin, draw each point at its XY
  displacement from the anchor times that scale. Each detail
  uses a larger scale than the overview. Both axes use the same
  scale. Widths, label offsets and angle radii use camera units.
- Each view has `paths` and `marks` lists. A path names a segment
  by `id`. Draw its entire length in the overview. Start the
  detail at the same named anchor on the overview. To show the
  first tenth only, set `crop` to [0, 0.1]. Give the path a
  `label` such as “to Q_3” and an `offset` from the displayed
  end. For each marked point give the point `id`, a `mark`
  of `ring` or `cross` and a label `offset`. Mark the anchor in
  both places. A mark on a chord leaves it continuous.
- To measure a turn, add `angle` to the view. It takes two
  outgoing path IDs in `rays`, a positive `radius` within both
  paths and a label `offset` from the middle arc sample. The
  sweep follows the shorter turn from the first direction to
  the second in steps of at most one degree. The label gives
  the view ID and the unsigned angle to two decimal places,
  omitting trailing zeros.

All strokes and text carry `rm_domain = measurement`. The view ID
is `rm_panel`. Follow `rm_origin_id`, `rm_sources`, `rm_xy` and
`rm_detail_scale` to check the correspondence. Each angle carries
`rm_degrees` before rounding. Run
`python3 -m unittest test_topology.LinkedDetailTests` here.
In the [scratch recipe](#check-one-pair-in-scratch) select
`arc-resample` or `sliver-angles` from `figures`.

- `sliver-angles` shows the sliver in
  [Bevel §8.3.0.3](../operators/bevel/08-03-00-03-two-boundvert-ring.md).
  From v compare E with the branch and then with the line to B_0.
  From B_1 compare the extension toward v with the chord to B_0.
  The three angles measure 4°, 2° and about 1.33°.
- `arc-resample` shows the asymmetric reflex fan in
  [Bevel §8.9.5.1](../operators/bevel/08-09-05-00-miter-profile.md).
  Follow B_1 through Q_1, Q_2 and Q_3 to B_3. On the enlarged
  start of the third chord, the ring marks Q_2 and the cross
  marks s_1 about 5.06% of the way to Q_3.

### Measure rays and projections in space

Use a `spatial` list in one or both panels of a `before_after`
pair. All XYZ values belong to the model. The panels share one
orthographic camera, scale and offset. Omit view overrides,
rotations, display groups and XY sections. A panel can show a
wire or an unfilled face with its loop arrows. For a construction
alone use empty vertices, edges and faces.

Each list item has a unique `id`. Define a point before using
it. Keep `offset` in camera-plane scene units for every label.
For example, these records mark a drop and its height.

```json
[
  {"id": "v", "vertex": "v"},
  {"id": "P", "xyz": [-0.3501, -0.2948, 0.0108]},
  {"id": "foot", "drop": ["P", "v"], "normal": [0.14, 0.14, 0.98],
   "mark": "cross", "height": true, "offset": [-0.06, 0.45]},
  {"id": "to_foot", "segment": ["v", "foot"], "role": "dash"}
]
```

- Use `xyz` or `vertex` for a point. A `drop` takes a source and
  an anchor on the plane. Remove the component from the anchor
  to the source along the given normal. Use `height: true` to
  print the resulting z coordinate. Leave the source unmarked
  if its projection would overlap the foot. For a visible point,
  choose `mark` from `ring`, `cross` and `square`. To name it,
  use `label` with `offset` in place of an automatic height label.
- For two skew lines, give each anchor and its direction, as in
  `"skew": [["R", [1, 1, -1]], ["A1", [0, 1.4, -1]]]`.
  Set `id` to the first foot's name and `other` to the second.
  Each foot lies on its line. The segment joining them is
  perpendicular to both directions. A ring selects the first
  foot and a cross marks the second. Use `label` and `offset`
  on this record to label the ring.
- A `segment` joins two point IDs. Set `role` to `line`, `dash`,
  `span` or `ray`. The span is heavy. A ray can take a positive
  `length` to show only part of a direction. Its optional label
  uses an offset from the displayed end.
- A `sweep` lists a centre and two ray points in order. Supply
  `normal`, positive `radius` and the angle label's `offset`
  from the middle arc sample. If the cross of the two directions
  points against the normal, use 360° minus the unsigned angle.
  Sample the arc in the plane of the rays at intervals up to 5°.
  For opposite rays supply a perpendicular normal to orient the
  half turn. Coincident directions give a 0° label without an arc.

In the [scratch recipe](#check-one-pair-in-scratch) select `skew-feet`
from `figures` and the other three examples from `samples`.
Run `python3 -m unittest test_topology.SpatialTests`
here. The saved measurement strokes carry ordered XYZ values
in `rm_xyz` and, where applicable, `rm_normal`, `rm_degrees` and
`rm_z`. The verifier projects them from the disk fixture and checks
each stroke, tip and label.

| Sample | Reading |
| --- | --- |
| `petal-drops` | The inner arc spans the wedge. The outer arc ends at the dashed ray to the plane projection. With the rounded inputs B overshoots by 47.2°. C stays inside by 34.5°. Subtract before rounding. |
| `planar-sweeps` | Reverse the rays to compare 90° and 270°. Opposite rays give 180° and coincident rays give 0°. |
| `skew-feet` | Follow the first named square to the ring marked mid. After reflection the first line passes through B3. The heavy span joins the feet. |
| `pentagon-drop` | The upper dashes lead from a to its foot. All five vertices move to the plane through the original length-weighted centre. Both boundaries follow a → b → c → d → e → a. |

### Choose the mesh focus

Use stable element IDs in the figure or panel's presentation settings.
`muted_context` draws quieter geometry around the selected elements. For
example, this selection emphasizes one vertex, one edge and one face:

```json
{
  "muted_context": true,
  "highlight_vertices": ["A"],
  "highlight_edges": ["e0"],
  "highlight_faces": ["F1"]
}
```

Highlighted vertices are larger and use `vertex_highlight_material` (default
`ink`). Highlighted edges are thicker and use `highlight_material` (also
`ink` by default). Highlighted faces use their assigned palette colors.
Set `tint_context_faces` to reuse those hues on unhighlighted faces even
when their mesh edges and vertices are muted. Choose labels independently with `vertex_labels`, `edge_labels`,
`face_labels` and `loop_labels`. The radial scenes derive their edge,
endpoint and face highlights from the selected radial base.

Additional settings include `view` (model toward camera), `camera_roll`,
`model_offset`, `model_scale`, per-ID `label_offsets`,
`edge_label_fractions`, `face_label_weights`, `leader_labels`, and
`face_opacity`. These settings affect the drawing.

### Draw the face cycle and radial cycle

The face and radial panels share `Illustration.face_perimeter()` and
`Illustration.winding_arrow()`. The perimeter is a closed line inset from
the actual mesh edges in the face plane. A bold dot marks the start of
each highlighted loop on the inset corner. The neutral mesh vertex and
the inset dot represent the same corner. The face-colored arrow follows
that loop's outgoing edge along the inset side.

`spatial_perimeter_inset` sets the default margin in model units before
figure scaling. `spatial_face_insets` overrides it by face ID. The inset
follows the original edges of simple planar faces. Use small positive
margins so the perimeter stays inside the face. `loop_labels` selects the
loop names to print in a face-cycle view. The face's entire winding is
drawn. Set `face_perimeter_material` in a panel to override the thin
perimeter stroke's palette role. The winding arrows retain their face inks.
In a face-cycle panel, `face_loop_arrow_fraction` sets the drawn arrow length
as a fraction of its side. `face_loop_label_fraction` places the label anchor
along that same side. Enable `show_cycle_links` for the face view to replace
the thin closed outline with individual next arrows. Each arrow follows the
inset side and stops before the next start dot.

The contextual fixture has `layout: "context"` and a `panels` list. The
builder gives each panel its own scene with a spatial view above its chart.
The key shows `next` and `prev` with open chevrons. Where loops are drawn,
a dot and a filled arrow show their direction. Each panel
chooses a cycle `domain` / `base`, model offset, labels, perimeter insets and highlight
colour. `model_view` and `model_roll` can reorient a panel's mesh independently
of the overview camera. `model_rotation` rotates the placed mesh in model
coordinates using an axis and an angle in degrees. The radial view
uses a half-turn about the purple face ray to exchange the endpoint and
blue and green face positions while keeping the projected fan shape.
`face_opacity` controls the fill tint. `zoom` uniformly magnifies a panel's
mesh, loop glyphs, labels and links before its chart is added. The panels
share one topology and one set of display names. Set `label_size` to
override the spatial text size. On the oblique radial view,
`screen_facing_heads` turns the wings of each bold arrowhead toward the
camera so the narrow face still shows a triangle. `winding_head_length`
limits its length. These settings preserve the start and tip on the
inset side. Scenes and objects carry `rm_panel` to distinguish repeated depictions of the same semantic ID.
Context link arrowheads record their cycle domain, base, source and destination.
Disk highlights can be projected onto an annotation plane with
`highlight_overlay` so edges behind translucent faces remain identifiable.
An edge label can use a fraction along its own edge and an explicit coloured
leader; the e4 disk label uses this to avoid suggesting a neighbouring edge.

Use `layout: "radial_book"` for the oblique spatial view and set the base edge
in `cycle.base`. Highlight the loops that use the edge. The rest of each
face boundary uses light chevrons to show winding.

Each highlighted arrow follows the inset side corresponding to the shared
edge. The dotted guides continue these sides parallel to the edge and meet
a plane perpendicular to it. `radial_projection_distance` sets the plane's
distance past the rear endpoint in model units. The arcs share one radius
that encloses all the projected dots. Colored ticks match the bearings of
the dots. `radial_link_target_gap` sets the gap along the arc before each
target tick, in model units before scaling. Short links cap the gap at
one fifth of their arc length.
Use `radial_winding_arrow_fractions` by loop ID to keep a winding head
clear of an overlapping face. This adjusts its length on the inset edge.
The oblique camera foreshortens the circle. The book uses the same pose
and tints as the overview. Both set `show_spatial_loop_labels` to false
so the mesh carries only vertex, edge and face labels. Use `label_offsets`
for the tick labels that have leaders.

In the smaller inset, each boundary diagram is projected into its face plane and
oriented with the base edge's first endpoint on the left, so opposite loop
directions remain visible. Its highlighted segment comes from the same
winding that supplies the faint boundary. Each flat face sits directly
above its loop's box in the shared chart. The chart gives
`draw_schematic` the horizontal positions of the boxes. The node order,
entry pointer and links in both directions come from the topology.

The contextual face panel and the quad detail use the same inset
winding and corner dots. Both show forward and reverse links in a chart
below the mesh.

Try the dark palette or another view without changing the default sources:

```python
builder["build_all"](
    style_name="dark",
    view_overrides={"edge-radial": [7, -9, 6]},
)
builder["render_all"]()
```

Changing camera position interactively rotates the baked text/layout too.
For a new documented angle, regenerate using `view` or `view_overrides`:
labels and the cycle inset will face the new camera. Review label offsets
afterwards; automatic collision avoidance is not implemented. The fixed inset
layout suits small teaching examples; larger cycles need layout adjustments.

The incidence model accepts isolated vertices, wire edges and n-gons. The inset
renderer handles zero, one, two and multiple members. Filled-face rendering
requires nonzero area in the drawing and at least three corners.
Use [display groups](#separate-projected-vertices-in-a-pair) to open
a flat boundary in a pair. For crossed or nonplanar faces,
[draw the boundary without a fill](#draw-a-face-without-a-fill).

## Batch generation and validation

Run these commands from the `bmesh-parity` workspace root. For WebP export,
install ImageMagick 7 with WebP support and put `magick` on Blender's `PATH`.
Set `AGENT_RUNNER_TMPDIR` to a scratch directory if running outside the runner.
To review a build without replacing any tracked files, run

```bash
scratch="${AGENT_RUNNER_TMPDIR:?}/export-pipeline"
blender --background --factory-startup --python-exit-code 1 \
  --python repos/bmesh-guides/blender/build.py -- --style light \
  --output "$scratch/figure.blend" --render-dir "$scratch/renders" \
  --export-webp "$scratch/assets"
```

`--export-webp` renders each scene once. It writes a lossless WebP with
the render's base name and a 780-pixel-wide PNG beside the original PNG.
For example, inspect `assets/edge-radial-light.webp` at full size and
`renders/edge-radial-light-phone.png` at 390 CSS pixels in the scratch
directory. The phone copy keeps the render's aspect ratio.

After review, omit the three output paths to update the tracked scene
and all WebPs in `repos/bmesh-guides/assets/illustrations/`. The PNGs
stay in `repos/bmesh-guides/blender/renders/` by default.

```bash
blender --background --factory-startup --python-exit-code 1 \
  --python repos/bmesh-guides/blender/build.py -- --style light --export-webp
python -m unittest discover -s repos/bmesh-guides/blender -p test_topology.py
blender --background repos/bmesh-guides/blender/radial-mesh.blend \
  --python-exit-code 1 --python repos/bmesh-guides/blender/verify_scene.py
```

Use `--render` alone for PNG renders without ImageMagick. `--output` controls
only the blend path. For faster review, add `--percentage 60` to the scratch
command. Export to the guide directory requires full size. Rendering inherits the
current scene's engine; the tested scenes use EEVEE with 256 render samples,
orthographic cameras, Standard colour management and emission materials for
consistent technical colours. The wire disk and quad detail render at
1440 × 1560 and write `vertex-disk-light.png` and `face-loop-light.png`
with the light preset. The radial book renders at 1440 × 1900 and writes
`edge-radial-light.png`.
The three overview scenes each render at 1440 × 1560. With the light preset
they write `cycles-context-disk-light.png`, `cycles-context-radial-light.png`
and `cycles-context-face-light.png`.
The two walks around the L share `polygon-l-walk-light.png` at 1440 × 2940.
The four radial edge pairs render at 1440 × 2160. The light preset writes
`radial-edge-split-light.png`, `radial-face-split-light.png`,
`radial-collapse-light.png` and `radial-loop-reverse-light.png`.
The tall diamond renders at 1440 × 2592 as `beautify-area-light.png`.
The wide diamond renders at 1440 × 2250 as `beautify-entry-light.png`.
The two bevel cuts render at 1440 × 2160 as `bevel-adjacent-corners-light.png`.
The two closed fans render at 1440 × 2880 as `bevel-chamfer-winding-light.png`
and `bevel-cap-donor-light.png`.
The cube edge renders at 1440 × 3120 as `bevel-edge-strip-light.png`.
The junction renders at 1440 × 2880 as `bevel-junction-patch-light.png`.
The three-segment strip renders at 1440 × 3120 as `bevel-strip-blocks-light.png`.
The profile chain renders at 1440 × 2640 as `bevel-profile-chain-light.png`.
The folded tee renders at 1440 × 1872 as `bevel-folded-tee-light.png`.
The strip winding renders at 1440 × 2016 as `bevel-strip-winding-light.png`.
The terminal fan renders at 1440 × 2304 as `bevel-terminal-fan-light.png`.
The open fan renders at 1440 × 2820 as `bevel-terminal-gap-light.png`.
The two whole faces render at 1440 × 2112 as `bevel-terminal-quad-light.png`
and `bevel-terminal-pentagon-light.png`.
The wire pair renders at 1440 × 2640 as `bevel-wire-pair-light.png`.
The mirrored rings render at 1440 × 1440 as `bevel-wire-tie-light.png`.
The cut face renders at 1440 × 1728 as `bevel-cut-face-light.png`.
The square patch renders at 1440 × 2400 as `bevel-square-patch-light.png`.
The square-in weld renders at 1440 × 2700 as `bevel-square-weld-light.png`.
The pipe rim renders at 1440 × 1920 as `bevel-pipe-rim-light.png`.
The profile samples render at 1440 × 2160 as `bevel-profile-samples-light.png`.
The custom jump renders at 1440 × 2400 as `bevel-custom-jump-light.png`.
The custom stride renders at 1440 × 2400 as `bevel-custom-stride-light.png`.
The mirrored controls render at 1440 × 2400 as `bevel-custom-turns-light.png`.
The cube ring renders at 1440 × 2400 as `bevel-cube-ring-light.png`.
The tee runs render at 1440 × 2400 as `bevel-tee-runs-light.png`.
The concave chain renders at 1440 × 2400 as `bevel-concave-chain-light.png`.
The cube caps render at 1440 × 2880 as `bevel-cube-hexagon-light.png`.
The two-segment rim renders at 1440 × 2880 as `bevel-cube-mids-light.png`.
The outer cap renders at 1440 × 2400 as `bevel-outer-cap-light.png`.
The wire star renders at 1440 × 2880 as `bevel-wire-star-light.png`.
The bisected quad renders at 1440 × 2016 as `bisect-edges-quad-light.png`.
The bisected triangle renders at 1440 × 2016 as `bisect-edges-triangle-light.png`.
The open band renders at 1440 × 1800 as `bridge-loops-open-band-light.png`.
The rung rotation renders at 1440 × 1620 as `bridge-loops-rung-light.png`.
The shared endpoint renders at 1440 × 1620 as `bridge-loops-shared-end-light.png`.
The chain closure renders at 1440 × 1872 as `contextual-create-chain-light.png`.
The cloud renders at 1440 × 2592 as `contextual-create-cloud-light.png`.
The cap triangles render at 1440 × 2304 as `create-cone-caps-light.png`.
The wall renders at 1440 × 2880 as `create-cone-wall-light.png`.
The cube renders at 1440 × 3120 as `create-cube-corners-light.png`.
The lattice renders at 1440 × 3120 as `create-grid-lattice-light.png`.
The bands render at 1440 × 2592 as `create-uvsphere-bands-light.png`.
The pole triangles render at 1440 × 2880 as `create-uvsphere-caps-light.png`.
The survivor renders at 1440 × 2592 as `dissolve-faces-survivor-light.png`.
The wire hexagon renders at 1440 × 2592 as `edgeloop-fill-hexagon-light.png`.
The wire grid renders at 1440 × 2880 as `edgenet-fill-grid-light.png`.
The cap windings render at 1440 × 2880 as `edgenet-fill-winding-light.png`.
The square renders at 1440 × 2880 as `edgenet-prepare-square-light.png`.
The four quads render at 1440 × 2880 as `grid-fill-quads-light.png`.
The pentagon renders at 1440 × 2880 as `holes-fill-pentagon-light.png`.
The single seam renders at 1440 × 2880 as `inset-one-seam-light.png`.
The fan hub renders at 1440 × 2016 as `inset-hub-light.png`.
The joined pair renders at 1440 × 2880 as `join-triangles-pair-light.png`.
The Poke fan renders at 1440 × 2880 as `poke-fan-light.png`.
The shared edge renders at 1440 × 2160 as `recalc-shared-edge-light.png`.
The two wires render at 1440 × 1440 as `remove-doubles-wires-light.png`.
The reversed quad renders at 1440 × 2064 as `reverse-faces-winding-light.png`.
The diamond renders at 1440 × 2880 as `rotate-edges-diamond-light.png`.
The grid renders at 1440 × 2880 as `rotate-edges-grid-light.png`.
The corner cell renders at 1440 × 2880 as `subdivide-edges-corner-cell-light.png`.
The odd fan renders at 1440 × 2880 as `subdivide-edges-odd-fan-light.png`.
The even fan renders at 1440 × 2880 as `subdivide-edges-even-fan-light.png`.
The adjacent-edge fan renders at 1440 × 2880 as `subdivide-edges-fan-light.png`.
The split chords render at 1440 × 2880 as `subdivide-edges-innervert-light.png`.
The PATH diagonals render at 1440 × 2880 as `subdivide-edges-path-light.png`.
The midpoint triangle renders at 1440 × 2880 as `subdivide-edges-midpoint-triangle-light.png`.
The quad corner renders at 1440 × 2880 as `subdivide-edges-quad-corner-light.png`.
The two passes render at 1440 × 2880 as `subdivide-edges-strip-cuts-light.png`.
The triangle corner renders at 1440 × 2880 as `subdivide-edges-tri-corner-light.png`.
The filled hexagon renders at 1440 × 2880 as `triangle-fill-hexagon-light.png`.
The triangular hole renders at 1440 × 2880 as `triangle-fill-hole-light.png`.
The strut pair renders at 1440 × 1944 as `wireframe-struts-light.png`.
The pipe clamp renders at 1440 × 1440 as `bevel-pipe-clamp-light.png`.
The closing chords render at 1440 × 2700 as `bevel-closing-chord-light.png`.
The successor row renders at 1440 × 1440 as `bevel-successor-row-light.png`.
The barrel bow renders at 1440 × 2016 as `subdivide-edgering-bow-light.png`.
The two radii render at 1440 × 1680 as `subdivide-edgering-radius-light.png`.
The two row splits render at 1440 × 2880 as `offset-rows-first-light.png`
and `offset-rows-second-light.png`.
The three-segment rail renders at 1440 × 2880 as `offset-rail-light.png`.
The open window renders at 1440 × 2880 as `wireframe-window-light.png`.
The two pairings render at 1440 × 2304 as `edgenet-prepare-pairings-light.png`.
The seed circles render at 1440 × 2880 as `find-doubles-open-seed-light.png`.
The two spurs render at 1440 × 2880 as `holes-fill-spurs-light.png`.
The cap settings render at 1440 × 2880 as `offset-caps-light.png`.
The input wings render at 1440 × 2880 as `solidify-wings-light.png`.
The quad renders at 1440 × 2880 as `transform-quad-light.png`.
The two outlines render at 1440 × 1920 as `triangle-fill-winding-light.png`.
The fan renders at 1440 × 2592 as `laplacian-fan-light.png`.
The grid renders at 1440 × 2592 as `laplacian-rims-light.png`.
The four quads render at 1440 × 2880 as `smooth-vert-mean-light.png`.
The two offsets render at 1440 × 2400 as `corner-reaches-light.png`.
The two proposals render at 1440 × 1440 as `parallel-seeds-light.png`.
The planar crossing renders at 1440 × 1440 as `planar-meet-light.png`.
The skew feet render at 1440 × 2880 as `skew-feet-light.png`.
The colour comparison renders at 1440 × 1980 as `reverse-colors-winding-light.png`.
The UV comparison renders at 1440 × 1980 as `reverse-uvs-winding-light.png`.
The three chords render at 1440 × 2880 as `connect-verts-hexagon-light.png`.
The two joins render at 1440 × 2160 as `subdivide-edges-one-edge-light.png`.
The miter arc renders at 1440 × 1440 as `arc-resample-light.png`.
The sliver angles render at 1440 × 2016 as `sliver-angles-light.png`.

These checks validate documentation assets; they do not change `loopmesh` or
replace its A/B parity tests. Visual review must still verify label readability,
correct arrow direction, visible entries, and understandable face overlap.

### Check one pair in scratch

To render one published pair, run the following in Bash from the workspace
root. It selects `radial-loop-reverse` from `figures` in a scratch copy.
Set `id` to `radial-edge-split`, `radial-face-split`, `radial-collapse`,
`beautify-area`, `beautify-entry`, `bevel-adjacent-corners`,
`bevel-chamfer-winding`, `bevel-cap-donor`, `bevel-edge-strip`,
`bevel-junction-patch`, `bevel-strip-blocks`, `bevel-profile-chain`,
`bevel-folded-tee`, `bevel-strip-winding`, `bevel-terminal-fan`,
`bevel-terminal-gap`, `bevel-terminal-quad`, `bevel-terminal-pentagon`,
`bevel-wire-pair`, `bevel-wire-tie`, `bevel-cut-face`, `bevel-square-patch`,
`bevel-square-weld`, `bevel-pipe-rim`, `bevel-profile-samples`,
`bevel-custom-jump`, `bevel-custom-stride`, `bevel-custom-turns`,
`bevel-cube-ring`, `bevel-tee-runs`, `bevel-concave-chain`, `bevel-cube-hexagon`,
`bevel-cube-mids`, `bevel-outer-cap`, `bevel-wire-star`, `bisect-edges-quad`,
`bisect-edges-triangle`, `bridge-loops-open-band`, `bridge-loops-rung`,
`bridge-loops-shared-end`, `contextual-create-chain`, `contextual-create-cloud`,
`create-cone-caps`, `create-cone-wall`, `create-cube-corners`,
`create-grid-lattice`, `create-uvsphere-bands`, `create-uvsphere-caps`,
`dissolve-faces-survivor`, `edgeloop-fill-hexagon`, `edgenet-fill-grid`,
`edgenet-fill-winding`, `edgenet-prepare-square`, `grid-fill-quads`,
`holes-fill-pentagon`, `inset-one-seam`, `inset-hub`, `join-triangles-pair`,
`poke-fan`, `recalc-shared-edge`, `remove-doubles-wires`,
`reverse-faces-winding`, `rotate-edges-diamond`, `rotate-edges-grid`,
`subdivide-edges-corner-cell`, `subdivide-edges-odd-fan`, `subdivide-edges-even-fan`,
`subdivide-edges-fan`, `subdivide-edges-innervert`, `subdivide-edges-path`,
`subdivide-edges-midpoint-triangle`, `subdivide-edges-quad-corner`,
`subdivide-edges-strip-cuts`, `subdivide-edges-tri-corner`,
`triangle-fill-hexagon`, `triangle-fill-hole`, `wireframe-struts`,
`offset-rows-first`, `offset-rows-second`, `offset-rail`, `wireframe-window`,
`edgenet-prepare-pairings`, `find-doubles-open-seed`, `holes-fill-spurs`, `offset-caps`,
`solidify-wings`, `transform-quad`, `triangle-fill-winding`, `laplacian-fan`,
`laplacian-rims`, `smooth-vert-mean`, `corner-reaches`, `skew-feet`,
`reverse-colors-winding`, `reverse-uvs-winding`, `connect-verts-hexagon` or
`subdivide-edges-one-edge`
to inspect another pair.

```bash
id=radial-loop-reverse
source_dir=repos/bmesh-guides/blender
mkdir -p "${AGENT_RUNNER_TMPDIR:?}/pairs"
dir=$(mktemp -d "$AGENT_RUNNER_TMPDIR/pairs/$id.XXXXXX")
cp "$source_dir"/*.{py,json,md} "$dir/"
python - "$dir/fixtures.json" "$id" <<'PY'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1])
data = json.loads(path.read_text())
data["figures"] = [next(record for record in data["figures"] if record["id"] == sys.argv[2])]
path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
PY
blender --background --factory-startup --python-exit-code 1 \
  --python "$dir/build.py" -- --style light --output "$dir/figure.blend" \
  --render-dir "$dir/renders" --export-webp "$dir/assets"
blender --background "$dir/figure.blend" --python-exit-code 1 --python "$dir/verify_scene.py"
```

Inspect `$dir/assets/$id-light.webp` and `$dir/renders/$id-light-phone.png`.
For a sample, set `id=offset-cuts` and replace the selection line with
`data["figures"] = [next(record for record in data["samples"] if record["id"] == sys.argv[2])]`.
This selects one sample for the scratch build only.

To refresh only the tracked blend after a renderer change,
run the original `build.py` with `--style light` and no export options.

## Git LFS and future sessions

The guide repo's `.gitattributes` tracks `blender/*.blend` with Git LFS. Python,
JSON and Markdown remain ordinary Git files. Generated previews and renders,
Python caches and numbered Blender backups are ignored.

On a fresh checkout, run `git -C repos/bmesh-guides lfs install` and
`git -C repos/bmesh-guides lfs pull`. To save a change,
regenerate, review the images, export the blend, and inspect the source diff.
Stage `.gitattributes`, `blender/radial-mesh.blend`, and the changed sources
together. Use `git -C repos/bmesh-guides lfs ls-files` after staging to confirm the asset is tracked.
Exclude generated preview/render images from commits. Commit or push only when
explicitly requested.

Future illustrations could show loop-domain attribute colours and longer
operation sequences. Animation should preserve semantic IDs across
snapshots and distinguish geometric movement from link/topology changes.
Document new semantics in the guides before illustrating them. Do not present
an interpolated render mesh as a valid intermediate topology state.

SPDX-License-Identifier: CC0-1.0
