# RM.04 Three cycles in context review

**Render.** RM.04 in the [Blender asset](../radial-mesh.blend), rendered to
`blender/previews/three-cycles-one-mesh.png`. Reviewed in color at 1320 px
and 1050 px and in grayscale at 1320 px. Dark render also reviewed.

**Guide passage.** [The three cycles, §4.2](../../RADIAL_EDGE_STRUCTURE.md#42-the-three-cycles)
and [The loop as the shared node, §4.3](../../RADIAL_EDGE_STRUCTURE.md#43-the-loop-as-the-shared-node).

**Reading task.** Locate a vertex disk, edge radial, and face loop cycle on
the same mesh. Identify the shared loop and trace both walks that use it.

## Baseline findings before the layout edits

The previous render fails label clarity and overlap. The center's `F2` and
`F3` sit on inset perimeter lines, and the right panel puts all four
`F1(loopX)` names in the narrow face projection. The face-key sample is
too faint to identify. These are failures at the reviewed size.

The center's projected endpoint order differs from the side panels. The
reorientation needs to preserve the actual `A` and `B` identities. The disk's
face opacity is 0.19 and the other two
panels use 0.29, so matching base hues alone does not establish tint
continuity.

## Edit and review rounds

1. Reoriented the radial fan, moved labels out of the crowded areas, and
   matched the panel tints. The outlined face swatch became visible.
   Verification still failed because the right-panel `F1` label intersected
   the projected `e4` edge. Visual review also found the `F2(loop2)` tick
   label in the dotted guides.
2. Moved the right-panel `F1` label into the unobstructed face interior.
   Placed the `F2(loop2)` label above the projection with a leader to its
   tick. The expanded clearance check found the leader for `F1(loop4)`
   still too close to that text box.
3. Trimmed the leaders against padded text boxes and increased clearance
   around the center's `B` and `F2(loop2)` labels. The label-clearance and
   topology audits passed. The four right-panel loop names can be traced
   independently at 1320 px and 1050 px.

### Orientation follow-up

The reoriented center passed the label checks in round three, and its
purple and green loop strokes still merged in projection. The new
stroke-clearance check rejects that render specifically at the
`F2(loop2)` and `F3(loop3)` shafts. The current overview restores the
earlier oblique view. Both shafts are distinguishable at reading size.

### Cycle colors and disk-arrow update

The overview now uses one orange for the disk links, radial links, and
the thin face-cycle perimeter. Blue, purple, and green still identify
the faces. They share 0.44 opacity in all three panels. The disk's
highlighted edges are black. A single dot marks `A`.

The disk and radial links use the same shaft and chevron drawing method.
All four disk chevrons clear their target strokes. The smallest measured
head-to-stroke gap is 2.7 px at 1050 px, on the link from `e0` to `e3`.

### Direction and crossing follow-up

The old disk entry pointer overlapped the orange return head at `e0`.
That revision moved the pointer farther along `e0`. The long lower link goes
around the end of `e4`, and the outgoing link on `e3` starts closer to
`A` to clear that return path. The first routing attempt still crowded
the two orange paths at `e3`. Verification passes after separating them.

The `F2(loop2)` head now stops in the exposed part of the purple face.
In the right panel the blue arrows cover less than half of each inset
side, leaving enough orange to see the path around the face. The key
shows the open-headed next link and the thin loop perimeter.

### Boxed links and radial symmetry

The disk start now appears in the chart below the disk. The face panel
uses orange next arrows along its inset sides, each reaching almost to
the next loop's dot. The legend uses one orange link sample. Direction is shown by the
arrowheads and lanes in each chart.

All three charts use the same box, start dot, and two link styles. A
half-turn about the purple face ray exchanges the radial positions of
the end vertices and the blue and green faces. Its projection retains
the same silhouette. Face and vertex identities, the radial entry, and
the traversal order are still derived from the same fixture.

## Checklist answers

| Check | Answer and observation | Result and any follow-up |
| --- | --- | --- |
| Supports the passage | The three spatial views locate the disk, radial, and face cycle on one mesh. Each chart shows the corresponding stored entry and doubly linked walk. The blue `F1(loop1)` glyph identifies the same shared-edge use in both the center and right. | Pass for the reviewed render. |
| Keeps only needed text | The three chart entry names identify distinct stored fields. Box labels repeat the spatial IDs to make each link traceable. The chart replaces the old disk order and face entry equation. The orphaned loop perimeter key is gone. | Pass at the reviewed widths. Recheck beside the eventual caption. |
| Identifies each label's target | The outside winding labels still point to their blue arrows. The entry label above the radial ring has space from the `F3(loop3)` tick label. Chart IDs sit inside their boxes and the stored-entry label sits above the dark dot. | Pass at 1320 px and 1050 px. |
| Uses spatial information | The three views show the same face identities. The blue shared-side use on the right is the one projected to `F1(loop1)` in the radial view. The charts make the opposite link directions visible at each node. | Pass. |
| Shows the correct topology | The radial half-turn swaps the displayed positions of `A` and `B` and of `F1` and `F3`. The fixture identities and colors travel with their elements. The first boxes are `e0`, `F3(loop3)`, and `F1(loop1)` respectively. Every chart includes the next and prev links, including both returns. The face next arrows aim at the succeeding inset corner dots. | Pass. Verification checks box identity, entry, both link directions, and geometry. |
| Explains displaced geometry | The inset dots sit beside their mesh vertices. The dotted guides carry the shared-edge uses to the radial ring. In the right panel each thin orange arrow continues from the blue winding arrow toward the next inset dot. | Pass. |
| Distinguishes different relationships | One orange chevron in the legend identifies links. In the charts, upper links go right and lower links go left, with separate wrap paths. Filled blue heads indicate winding, and open orange heads indicate next links. The lane positions and head shapes still read in grayscale. | Pass at the reviewed widths. |
| Controls overlap | The disk has a single hub dot and no extra spatial entry arrow. Face next heads end before their target dots, chart arrows stop before their destination boxes, and the lifted radial entry label clears the tick label. | Pass. |
| Keeps identities and style consistent | **Identity.** The radial pose changes which positions the same named vertices and faces occupy. `F1(loop1)` and the blue glyph still match the face panel. **Style.** The three charts share box, start-dot, and arrow styles. The radial view also has an entry pointer at its projected ring. | Pass for this overview. |
| Fits the document | The charts and drawings fit at both widths. The pale reverse heads and box labels are the smallest marks at 1050 px. They are readable at that size. The overview has not yet been placed in the guide. | Pending target page width and passage placement. |

## Label inventory

Positions refer to the 1320 px review.

| Text | Occurrence | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| `VERTEX DISK` | Left heading | Names the first cycle. | Orange matches the disk links and the overview's cycle color. | Centered above the left fan. | Keep. |
| `A` | Left hub | Names the disk base and orients the fan. | The isolated dark hub dot is the closest vertex. | Upper left of the hub. | Keep. |
| `B` | Left outer endpoint | Provides the second orientation reference. | Beside the endpoint furthest along the black shared edge. | Beyond the edge end. | Keep. |
| `e0` | Left shared edge | Names the entry edge and matches the center. | Nearest the right-going black line. | Above that line away from the hub. | Keep. |
| `e3` | Left outer edge | Names the next disk edge. | Adjacent to the left-going black stroke. | Below the segment near its outer dot. | Keep. |
| `e4` | Left interior edge | Names the interior spoke. | Its short dark leader targets the correct spoke. | Right of the spoke, near its end. | Keep. |
| `e9` | Left upper edge | Names the last visited spoke. | The long black spoke is nearest. | Left of the spoke above the crowded links. | Keep. |
| `EDGE RADIAL` | Center heading | Names the center cycle. | Copper matches the projected arcs. | Centered above the mesh and circle. | Keep. |
| `A` | Center lower-left endpoint | Matches the disk hub and face start. | The dark endpoint is beside the label, with the inset dots set back by their faces. | Below and left of the true vertex. | Keep. |
| `B` | Center upper-right endpoint | Matches the other end of the shared edge. | The dark endpoint is just below the label. | Above the shared edge, away from the guide's start. | Keep. |
| `e0` | Center edge callout | Names the base for the radial. | The horizontal leader meets e0 between A and B. | Outside the fan to the left. | Keep. |
| `F1` | Center blue face | Names the same face as the right panel. | The leader ends inside the blue face. | Below and right of the blue strip. | Keep. |
| `F2` | Center purple face | Names the reversed loop's owner. | Its leader ends inside the purple face. | To the right of the lower purple face. | Keep. |
| `F3` | Center green face | Names the first radial loop's owner. | The label sits inside the green outline. | In the upper-left green face. | Keep. |
| `F1(loop1)` | Center right tick | Names the shared loop. | Aligns with the blue projected dot. | To the right of the tick. | Keep. |
| `F2(loop2)` | Center lower tick | Names the next member after F1(loop1). | The purple tick is nearest and separated from the green mesh tip. | Under the tick and above the green silhouette. | Keep. |
| `F3(loop3)` | Center upper-left tick | Names the stored first member. | The black entry arrow aims at the associated tick. | Above the tick and separate from the entry label. | Keep. |
| `e0.radial_start` | Center entry dot | Identifies the edge's entry reference. | The black arrow leads from the labeled dot to the first tick. | Above the dot and inside the divider. | Keep. |
| `FACE LOOP CYCLE` | Right heading | Names the cycle displayed on the right. | Blue type matches the highlighted winding. | Centered above the face fan. | Keep. |
| `A` | Right upper endpoint | Matches the disk hub and shared-loop corner. | The actual vertex is beside the blue inset dot. | Above and left of the true vertex. | Keep. |
| `B` | Right far endpoint | Matches the same endpoint in the other panels. | Beside the grey vertex at the outer edge. | To its right, outside the outline. | Keep. |
| `F1` | Right highlighted face | Names the owner of the four uses. | Blue fill contains the name. | In the unobstructed face interior, clear of the grey background edge. | Keep. |
| `F1(loop1)` | Right shared-side arrow | Connects the face walk to the radial walk. | The leader meets the shared-side blue arrow. | Above the inset, separated from the face title and other loop labels. | Keep. |
| `F1(loop2)` | Right inward-slanting arrow | Names the next winding use. | The leader picks out the blue side from B's inset corner. | Outside the face on the right. | Keep. |
| `F1(loop3)` | Right lower arrow | Names the use along the lower face side. | The leader meets the blue lower side. | Below and clear of the outer mesh edge. | Keep. |
| `F1(loop4)` | Right left-hand arrow | Names the use returning to the start. | Its leader lands on the short left inset side. | Outside at upper left, with a gap before its leader. | Keep. |
| `vertex` | Key, dot | Identifies a mesh vertex. | The mark is a single dot. | To the right of its sample. | Keep. |
| `edge` | Key, line | Identifies a mesh edge. | The mark is a plain stroke. | To the right of its sample. | Keep. |
| `face` | Key, fill | Identifies the tinted face region. | An opaque blue patch and outline are visible against the background. | To the right of the outlined swatch. | Keep. |
| `per-face Loop` | Key, dot and arrow | Explains the shared winding glyph. | The sample matches the solid arrow and start dot in the center and right panels. | To the right of the blue sample. | Keep. |
| `link` | Key, orange arc | Identifies the chevron arrows in the spatial views and charts. | The open head differs from the filled winding head. Arrow direction identifies the link's target. | To the right of the single orange arc. | Keep. |
| `e0` | Disk chart, first box | Names the stored entry edge. | Enclosed by the box under the start marker. | First in the row. | Keep. |
| `e3` | Disk chart, second box | Names the edge after e0. | Inside the box reached by the first orange arrow. | Second in the row. | Keep. |
| `e4` | Disk chart, third box | Names the next edge. | Inside its own box between e3 and e9. | Third in the row. | Keep. |
| `e9` | Disk chart, fourth box | Names the edge before return. | The orange wrap leaves its box. | Last in the row. | Keep. |
| `A.disk_start` | Disk chart, entry | Names the stored pointer. | Its dark arrow points to e0. | Above the first box and its dot. | Keep. |
| `F3(loop3)` | Radial chart, first box | Names the first radial loop. | The start pointer targets its box. | First in the row. | Keep. |
| `F1(loop1)` | Radial chart, middle box | Names the shared loop after the entry. | Its box receives the first orange arrow. | Between the other two boxes. | Keep. |
| `F2(loop2)` | Radial chart, last box | Names the member before return. | The orange wrap leaves its box. | Last in the row. | Keep. |
| `e0.radial_start` | Radial chart, entry | Names the same stored reference as the ring callout. | Its dark arrow targets the first box. | Above the entry dot below the mesh. | Keep. |
| `F1(loop1)` | Face chart, first box | Names the loop head and matches the radial view. | The dark entry arrow points to its box. | First in the row. | Keep. |
| `F1(loop2)` | Face chart, second box | Names the next winding use. | Its own box separates it from the neighboring names. | Second in the row. | Keep. |
| `F1(loop3)` | Face chart, third box | Names the third winding use. | Enclosed and linked to the adjacent boxes. | Third in the row. | Keep. |
| `F1(loop4)` | Face chart, last box | Names the use before return. | The orange wrap starts at its box. | Last in the row. | Keep. |
| `F1.loop_start` | Face chart, entry | Names the face's stored head. | Its pointer targets the box for the named loop. | Above the first box. | Keep. |

Scene verification passed. The inventory covers 45 text objects. Review
at final guide width is pending.

SPDX-License-Identifier: CC0-1.0
