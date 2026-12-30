# Working on radial mesh illustrations

Read [README.md](README.md), [../RADIAL_EDGE_STRUCTURE.md](../RADIAL_EDGE_STRUCTURE.md)
§4 and §6, and the relevant operator guide before editing an illustration.
This directory belongs to the standalone `bmesh-guides` Git repo.

## Current scope

The Blender file contains 114 static teaching figures. They show a three-face
radial book, a four-edge vertex disk, a quad's face-loop cycle, three orthographic
views of the same mesh (one per adjacency cycle) and two walks around an L-shaped
polygon. Four more scenes show an edge split, a face split, an edge collapse
and a loop reversal. Two Beautify Fill scenes show the AREA example and
how the radial entry names the corners of a quad. Thirty-nine Bevel scenes show
the edge between adjacent cuts, the opposite uses of a shared chamfer,
the original face that gives a cap its face attributes, the strip that
replaces a cube edge, the triangle where three strips meet, the two
long edges that inherit the original edge's attributes, the profile
chain at one and three segments, the welded chain of a folded tee,
the winding of three strip quads, the two triangles of a terminal fan,
the boundary edge of an open fan after the cut, the intact quad and
pentagon at terminals of valence five and six, the closest pair of
ring vertices for a wire, the two wires on mirrored rings, the
five sides of a cut face, the four quads of a square patch, the
leg shared by two square-in chains, the sample visited on a pipe rim,
the middle samples of concave and circular profiles, the jump
over two control points in a custom profile, the difference
between striding and resampling a custom chain, the winning spans
on mirrored control polygons, three ring corners on a cube,
the two runs on a folded tee, the final reflection of a concave
profile, the outward winding of the cube’s hexagonal cap, the
alternating arc and edge samples on the two-segment rim, the four
quads of an outer miter cap, the triangular cap of a wire star,
the clamp at one station of a planar pipe, the closing distances
for even and odd segment counts, the source row of a successor chain,
two corner reaches meeting halfway along a spoke, both centreline
proposals at a sharp boundvert, the planar crossing between two arcs,
the selected feet on two pairs of skew lines and the location
of a resampled point on a miter arc. The sliver weld compares
three angles at two origins.
Two Bisect edges scenes show the flat corners of a quad and a
triangle with one or all edges cut. Three Bridge Loops scenes show
the four new rungs between two open chains, the rotation of a
rung between two triangles and the shared endpoint of two paths.
Connect Verts shows three chords dividing a hexagon into a
central triangle and three caps.
Two Contextual Create scenes show how two wires close an open
chain through an isolated vertex and how six loose vertices form
a clockwise hexagon. Two Create Cone scenes show the opposite
windings of two cap triangles in the same sector and the opposite
uses of one rung by two wall quads. Create Cube shows the eight
corners before and after the six quads join them. Create Grid
shows twelve vertices in output order and the six cells they bound.
Two Create UV-Sphere scenes show adjacent quads at the equator and
the two pole triangles that share rims with one quad. Dissolve
Faces shows a quad that survives under the new octagon until
cleanup. Edgeloop Fill shows a wire hexagon and the single face
that reuses all six edges. Two Edge-Net Fill scenes show four
quads that reuse the twelve edges of a wire grid and the reversal
of the upper left quad when normals are recalculated. Two Edge-Net
Prepare scenes show a single wire closing the left side of a square
and the two ways to join a pair of open chains.
Find Doubles shows how the second seed reaches the first
through their only common neighbour.
Grid Fill shows four new quads meeting at the centre of an
eight-edge wire frame. Two Holes Fill scenes show three caps sharing
one corner of a pentagonal hole and two possible spur locations
on a wire hexagon. Two Inset scenes show two corners
sliding along different rails at one seam and two walls meeting
at the moved hub of a fan. Join Triangles shows one new quad
on the four outer edges of two triangles. Four Offset Edgeloops
scenes show both splits of a face between rows, the three
segments of a rail along one row and the two cap settings at
an endpoint. Poke shows four
triangles sharing one new vertex at the centre of a square.
Recalculate Face Normals shows two quads that use their shared
edge in the same direction until the right quad reverses.
Remove Doubles shows both wires collapsing onto b while b
and the isolated vertex d stay in place.
Reverse Colors compares the colours at four corners after reversing
the face or its colours. Reverse Faces shows both windings of a quad
from the same corner. Reverse UVs shows the active UV at each
corner after reversing the face or reversing that layer.
Two Rotate Edges scenes show the replacement diagonal of a
diamond and the five selected edges of a grid, four of which
rotate. Two Smooth Laplacian Vert scenes show a fan centre dropping
halfway to the rim plane and four boundary vertices with no length
weights. Smooth Vertices shows the centre dropping to the mean
of its four edge neighbours. Solidify shows the three wing windings at a T-junction
before the flip. Two Subdivide Edge-Ring scenes compare the barrel bow with
the distance to each LINEAR point and show the radial displacement
at two levels of a closed band. Eleven Subdivide Edges scenes show
the two joins from one midpoint, the one cell of a four-by-four
grid that holds cuts from both shared rims, the two spokes from the
median cut in a five-triangle fan, the middle quad at four cuts,
the four spokes that meet at one hub under FAN, the chain
through two chord midpoints under INNERVERT, the three
parallel diagonals under PATH, the triangle between three edge
midpoints, the single corner cut under STRAIGHT_CUT, the two
passes on a quad with three cut edges and the quad left after
cutting one corner off a triangle. Transform shows a unit quad
doubling in width and rising one unit. Three Triangle Fill scenes show four
triangles inside a hexagon, six around a triangular hole and opposite
windings on a square and a rectangle. Two Wireframe
scenes show the strut quads that share one inset edge and the four
shell pairs around an open window.

`build.py` creates editable Blender scenes from `fixtures.json` and
`styles.json`. All ninety-eight published pairs are in `figures`.
The pipe clamp, closing chord, successor row, barrel bow, radius,
parallel seeds and planar meet each use a single measured section in `figures`. The seed circles,
transformed quad and corner reaches each use a measured pair.
The skew feet use a spatial pair. The arc resample and sliver angles
use linked details. Keep the three display group samples and the
`icosphere-projection` motion sample in `samples`.
Keep the four outline samples `crossed-strip`, `reflex-pentagon`,
`fold-perimeter` and `fan-b` there too, along with the `collapse-chain`
vertex name sample. The three measured samples are `face-chords`,
`guard-heights` and `half-quad`. The three spatial samples are `petal-drops`,
`planar-sweeps` and `pentagon-drop`. Keep the corner value sample
`corner-pivot` there too.
Select samples only in scratch.
`radial_topology.py` reads static incidence and entries. It runs no operations
or animations. Existing ASCII illustrations remain in place. See README
for tested versions and current rendering limits.

## Resume through MCP

1. Call Blender MCP `get_addon_status`, then `get_scene_info` with valid field
   identifiers such as `settings`, `details`, and `materials`.
2. Confirm Blender can read this checkout. Python executes in the user's live
   Blender, potentially outside the agent's filesystem namespace.
3. Read the source files before regenerating. Ask for missing paths only when
   the shared checkout cannot be established.
4. Use `runpy.run_path(path_to_build_py, run_name="radial_illustrations")` in
   each call. MCP Python variables do not persist between calls.
5. Build, render and inspect actual images before exporting the final asset.
   Prefer `look(image=absolute_render_path)` for reviewing renders.
   If it fails on a `/tmp/blender_look_…png` path, this bwrap has private `/tmp`:
   inspect the shared-checkout PNG with the local image viewer instead.
6. Run the topology tests and `verify_scene.py`; update previews and these
   documents when the workflow, scene inventory, or supported scope changes.

If tools cannot connect, confirm the add-on is installed and enabled in the
profile for the running Blender version and listening on port 9876.
Use the same release of `mcp-for-blender` for the client command and the
add-on installer. See the [setup instructions](README.md#setup-and-connection-troubleshooting).

Run Blender inside the same bwrap environment as the MCP server so
screenshots can use the shared `/tmp`. The launcher mounts the existing
Blender profile read-write, so add-on installs and preference changes persist.
Check port 9876 before launching a second listener.

## Semantic rules

- A loop is one directed use of one edge by one face, starting at one vertex.
  It is not the whole closed boundary. Its outgoing edge joins its vertex
  to the next corner's vertex. Show separate uses when faces share an edge.
- Legends use a point for vertex, line for edge, rectangle for face, and
  a dot followed by a directed arrow for a loop.
- Draw winding with the shared inset perimeter and loop arrow methods.
  The bold dot sits at the inset corner corresponding to the loop's
  start vertex. The arrow follows its outgoing side. Keep the inset
  small so the inset dot and the actual mesh vertex read as a pair.
- Labels identify their own marks. Use a leader to the interior of an
  edge if proximity would make its label read as a vertex name.
- Disk nodes are edges. Their links are per endpoint; an edge belongs to two
  different vertex disks. Wire edges belong to disks and have empty radials.
- Radial nodes are loops. Do not sort them by geometric face angle or imply
  that the cycle is an angular sweep.
- Use a consistent face color across the spatial mesh, radial boundary
  drawings, and the projected radial section. Draw each radial loop as the emphasized
  directed segment on its owning face's faint closed boundary. Orient the
  face drawings using the same shared-edge endpoints. Keep the entry
  pointer and radial next/prev arrows attached to the loop nodes. Draw
  the face-boundary successor on the owning face.
- Make the oblique spatial radial the main figure. Draw a faint inset
  perimeter and winding chevrons in each owning face. Start the bold
  shared-edge glyph at a matching dot on its inset corner. Continue the
  inset sides with dotted guides to a perpendicular section past the rear
  endpoint. Use arcs on a common circle around the projected dots. Match
  ticks to those dots and end each arc with a chevron near its successor
  tick. Use a dark chevron for the entry arrow to the first tick.
- Use the same consecutive, face-qualified display labels throughout the
  radial book. Preserve fixture IDs in object metadata. Keep the logical
  next/prev inset secondary. The overview reuses the projected radial view and shares display names
  between its radial and face-cycle panels.
- Face cycles follow winding. Heads, disk anchors, and radial entries are
  observable identities, not arbitrary choices of a visually convenient node.
- In the L-shaped polygon, keep the input and walk in one scene. Use
  `rm_panel` on the objects to distinguish `input` from `walk`. The arrows
  track coordinate indices. Reversing the walk leaves the stored loops
  unchanged, so keep loop IDs off the reverse arrows.
- The contextual face panel uses the same face-colored winding glyph as
  the radial panel. Matching face tints and the marked vertices `A` and
  `B` help compare the mesh across panels. The quad detail's inset shows
  stored next and prev links in addition to the spatial face winding.
- For fixtures built only by appending: disks start at the first attached
  edge; radials start at the latest attached loop; face heads start at the
  first listed corner. Refer to the guides for removal and reseating rules.
- For `before_after`, give each state its own incidence and list loops from
  the face head. Set `radial_entries` when an edge starts elsewhere in its
  cycle. A wire has no entry. Keep domain and ID fixed across a change of
  endpoints, ownership or array order. Use one scale and face palette.
  Derive the entry pointer from the selected edge. Two loops at the same
  vertex each start at the inset corner of their own face.
- In a pair, `presentation.moved_vertices` lists the shared IDs whose
  XYZ coordinates change. For example, the `icosphere-projection`
  sample lists `["M", "N", "P"]`. Omission or `[]` fixes all shared
  positions. Keep each vertex ID and use its own panel’s coordinates
  for its dot, incident edges, corners and labels. Use one view
  without rotations or overrides. Keep display offsets fixed.
  Select the sample from `samples` in a scratch copy of `fixtures.json`.
- Set `vertex_names` inside either panel of a pair. Each omitted
  name defaults to the ID. In `collapse-chain` the lower panel
  maps v2 to v_m. Anchor the label to v2 at its new position.
  Keep selections, offsets and metadata tied to IDs even when two
  vertices share a name. Select the sample from `samples` in scratch.
- In `connect-verts-hexagon`, keep the same face ID f under
  the labels f and c1. The three heavy edges meet only at the stars.
- In `subdivide-edges-one-edge`, keep the face ID f on f3 beside
  v1. The radial entry of each heavy edge starts at m01.
- Name alternatives with `presentation.before.heading` above and
  `presentation.after.heading` below. Each heading replaces just that
  panel’s “Before” or “After” text. Keep `before` and `after` as the
  state keys and `rm_panel` IDs. Leave headings out of element IDs,
  measurements and filenames. Only paired panels can have headings.
- For crossed or nonplanar boundaries, use `outline_faces` on the
  single `mesh_outline` view or the individual panel of a pair.
  Keep the stored loop order, complete edges and original coordinates.
  Place each inset start closest to its own projected vertex, with an
  arrow along its outgoing side. Use separate lanes for shared uses.
  Leave every crossing without a vertex free of dots and arrowheads.
  Omit fills and diagonals on these faces. Review both the rim and
  the inset through the return in grayscale.
- For a paired display group, keep positions and incidence in the
  model. Offset each vertex in the camera plane with its edges,
  corners and labels. Draw a ring at the original projection and
  link each displaced dot to it with dashes. Bend the link when
  a real edge joins the same endpoints. A ring on an edge adds
  no junction. A shared group label names all its members.
  Explain in the caption which gaps exist only in the drawing.
- For measured sections keep +X right, +Y up, z = 0 and one scale for
  both axes and panels. A hollow ring or a cross is a measurement mark.
  A solid dot identifies a mesh vertex, even inside a ring. Keep guide
  paths, extensions, spans and circles out of mesh incidence. Explain
  the marks in the caption when using a section in a guide.
- Anchor slides, meets and feet to the edges they measure. Keep
  the whole edge visible through each hollow ring. Use dashes for
  offset lines and crosses for their meets. If two meets coincide,
  keep both IDs and mark just one. Draw a shared line once. Shift
  both ends of each dimension equally and join them to their
  measured points with thin ticks.
- For `linked_detail`, mark each detail's anchor in the overview.
  Use one uniform scale per view. Preserve direction and point
  order. Label cropped paths by their continuation. Place angle
  readings outside the narrow wedges. In `sliver-angles`, measure
  delta and phi at v and alpha at B_1. In `arc-resample`, preserve
  the Q_2–Q_3 chord through the cross at s_1. The ring at Q_2
  identifies the raw control in both views.
- Measure spatial sweeps on the original 3D rays. Project the
  sampled arc into the shared view and point its chevron toward
  the second ray. Keep the angle and z labels in model units.
  Mark a plane projection with a cross. On skew lines draw
  squares at the anchors and a heavy span between feet. The
  ring selects the first foot and the cross marks the second.
  Keep all construction marks separate from the mesh.
- Loop-direction arrows, cycle links, and entry pointers have different
  meanings. Retain distinct visual treatments and a legend.
- Each corner value belongs to one loop. In either panel of a pair,
  place its label inside the filled face beside the highlighted
  start dot. Use separate labels for equal values on distinct loops,
  even at a shared vertex. Preserve the inset winding and arrowheads.
  In `corner-pivot` trace the two uses of the heavy edge in opposite
  directions. In `reverse-colors-winding` and `reverse-uvs-winding`
  keep L0 at v0 in both views.
- Illustration offsets and annotation-plane projection are presentation.
  Preserve the underlying incidence and explain displaced or exploded views.

Use the existing original-prose guides as the conceptual reference. Do not read
Blender mesh-kernel implementation sources for this renderer. Follow the parent
project's guide-firewall delegation instructions if an actual conceptual gap
requires source research. Keep third-party add-on code outside this repo.

## Source, ownership and persistence

- Edit the disk Python/JSON sources first. Blend text blocks are snapshots and
  are overwritten on rebuild; blend-only edits are not reproducible unless
  promoted into source or explicitly recorded as an intentional exception.
- IDs identify semantic elements, not Blender object indices or mesh-array
  indices. Do not silently renumber existing fixtures.
- The contextual overview repeats the same topology in three scenes. Use
  `rm_panel` with the element ID to identify each depiction. Contextual cycle
  links must be derived from topology, and their source/destination metadata
  must agree with that cycle's actual traversal.
- Only remove or replace datablocks tagged with the exact illustration `rm_owner`.
  Preserve unrelated scenes, objects, materials, files, and user edits. Managed
  illustration objects may be regenerated within an authorised editing task.
- `save_asset()` exports only managed scenes and texts, then `pack_asset.py`
  finalises the file in a separate factory-startup background Blender. Do not
  replace it with a whole-session save that includes unrelated user content.
- Do not enable automatic text execution or add startup handlers. The asset
  must remain usable as a normal scene without the MCP add-on.
- Changing viewpoints requires regeneration so text, labels and schematic
  overlays are oriented correctly. Review every new angle for occlusion.
- Query installed Blender RNA when using version-sensitive properties or enum
  values; some dynamic enum lists under-report options. Use checked assignment
  and report unsupported properties clearly. Find shader nodes by type.
- Keep styles independent of topology. Finish style experiments by rebuilding
  the intended tracked preset; do not leave a dark experiment in the light asset.

## Verification and version control

From the `bmesh-parity` workspace root, render to scratch first.
`--export-webp` uses ImageMagick 7 (`magick` with WebP support).

```bash
scratch="${AGENT_RUNNER_TMPDIR:?}/export-pipeline"
blender --background --factory-startup --python-exit-code 1 \
  --python repos/bmesh-guides/blender/build.py -- --style light \
  --output "$scratch/figure.blend" --render-dir "$scratch/renders" \
  --export-webp "$scratch/assets"
```

Inspect each lossless WebP under `$scratch/assets` at full size and its
780-pixel-wide `-phone.png` beside the render under `$scratch/renders` at
390 CSS pixels. After review, regenerate the tracked scene and all WebPs
in `repos/bmesh-guides/assets/illustrations/` and run the checks.

```bash
blender --background --factory-startup --python-exit-code 1 \
  --python repos/bmesh-guides/blender/build.py -- --style light --export-webp
python -m unittest discover -s repos/bmesh-guides/blender -p test_topology.py
blender --background repos/bmesh-guides/blender/radial-mesh.blend \
  --python-exit-code 1 --python repos/bmesh-guides/blender/verify_scene.py
```

In live Blender, `runpy.run_path(path_to_verify_scene_py, run_name="__main__")`
checks managed scenes while allowing unrelated scenes to remain open. If the
machine's Blender needs the documented library-path wrapper, use it.

Render and review each changed figure using the
[illustration review checklist](../ILLUSTRATION_REVIEW.md). Check element correspondence,
both link directions, entry pointers, text bounds, label collisions and face
overlap. Check that the inset start dot and its arrow share a corner,
and that the arrow follows the loop's outgoing edge. Compare hues for
the same faces in the overview. Check face ownership and the closed
perimeter, plus the projected arrows' plane membership and target gaps. Exercise
zero/singleton/two-member insets when changing cycle layout.
Tests of the conceptual model are not BMesh A/B parity evidence. Kernel tests
and performance gates apply when the kernel itself changes.

Track `.blend` via the guide repo's existing Git LFS pattern; keep source changes
in ordinary Git. Keep reviewed PNGs in ignored `previews/`, temporary output in
ignored `renders/`, and numbered backup blends out of commits. Exclude generated
preview/render images from commits. Do not commit or push
unless instructed. Never add `Claude-Session` links to commit messages.

SPDX-License-Identifier: CC0-1.0
