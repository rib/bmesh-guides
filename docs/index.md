# Radial Mesh Guides

These guides explain how to implement a **radial-edge mesh** for editing
3D surfaces. The first chapters describe how vertices, edges, faces, and
directed loops record connectivity, including non-manifold cases where
three or more faces share an edge. The operator guides trace how
extrude, dissolve, and bevel change those connections.

**Blender’s BMesh** is the worked example, with Weiler’s original
radial-edge structure as the foundation. The guides describe the data structures
and algorithms so you can build your own radial-edge mesh library that matches
BMesh’s behavior.

[![Three views of one mesh highlight the edges around a vertex, the loops around an edge, and the loops around a face. Each view includes its directed cycle.](assets/illustrations/three-cycles-one-mesh.webp)](assets/illustrations/three-cycles-one-mesh.webp)

*The same mesh, viewed through its three adjacency cycles.*

## AI Generated Content Disclaimer

Most of the content in this guide is AI generated, and there's a lot of
"load-bearing" fluff to wade through in the current writing style. Considering
the real lack of documentation on radial-edge meshes, I think it's still worth
publishing at this stage and hopefully the style and readability can improve
over time.

## Learn the structure

Start with the [three adjacency cycles](RADIAL_EDGE_STRUCTURE.md#42-the-three-cycles), then follow [cycle traversal](RADIAL_EDGE_STRUCTURE.md#6-cycle-traversal) and the [Euler operators](RADIAL_EDGE_STRUCTURE.md#8-the-euler-operators) that maintain those links.

## Look up an operation

Browse the operator groups in the sidebar or search for an operation such as [extrude region](operators/EXTRUDE.md), [bevel](operators/BEVEL.md), or [triangulate a face](BMESH_POLYGON_TRIANGULATION.md). The [BMesh design guide](BMESH.md) covers storage, attributes, selection, and indexing.

[CC0 1.0](LICENCES/CC0-1.0.txt)
