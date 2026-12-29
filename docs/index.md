# BMesh Guides

These guides explain how to implement a **radial-edge mesh** for editing
3D surfaces. The first chapters describe how vertices, edges, faces, and
directed loops record connectivity, including non-manifold cases where
three or more faces share an edge. The operator guides trace how
extrude, dissolve, and bevel change those connections.

**Blender’s BMesh** is the worked example, with Weiler’s original
radial-edge structure as the foundation. The guides describe the data structures
and algorithms so you can build your own radial-edge mesh library that matches
BMesh’s behavior.

[![Four dark edges meet at A. The disk starts at e0 and visits e3, e4 and e9 before returning to e0.](assets/illustrations/cycles-context-disk-light.webp)](assets/illustrations/cycles-context-disk-light.webp)

*The disk at `A` starts at the shared edge `e0`. Orange arrows show the `next` links.*

<details markdown>
<summary>Text diagram</summary>

```text
Disk at A
  e0 joins A to B on all three quads.
  The other edges at A are e3 on F1, e4 on F2 and e9 on F3.
  A.disk_start = e0
  next  e0 -> e3 -> e4 -> e9 -> e0
  prev  e0 -> e9 -> e4 -> e3 -> e0
```

</details>

[![The radial at e0 starts at F3(loop3). F3 and F1 use e0 from A to B, and F2 uses it from B to A.](assets/illustrations/cycles-context-radial-light.webp)](assets/illustrations/cycles-context-radial-light.webp)

*The radial cycle links the three uses of `e0` on the same mesh. The black arrow points to the entry at `F3(loop3)`.*

<details markdown>
<summary>Text diagram</summary>

```text
Radial at e0
  F3(loop3)  A -> B
  F1(loop1)  A -> B
  F2(loop2)  B -> A
  e0.radial_start = F3(loop3)
  next  F3(loop3) -> F1(loop1) -> F2(loop2) -> F3(loop3)
  prev  F3(loop3) -> F2(loop2) -> F1(loop1) -> F3(loop3)
```

The dotted lines project each use of `e0` to its mark on the radial
ring.

</details>

[![The boundary of F1 starts at F1(loop1) and follows the four sides back to A.](assets/illustrations/cycles-context-face-light.webp)](assets/illustrations/cycles-context-face-light.webp)

*The boundary of `F1` starts at `F1(loop1)` on `e0`. The next loop starts at `B`.*

<details markdown>
<summary>Text diagram</summary>

```text
Boundary of F1
  A --F1(loop1)--> B
  ^                |
  F1(loop4)        F1(loop2)
  |                v
  o <--F1(loop3)-- o

  F1.loop_start = F1(loop1)
  next  F1(loop1) -> F1(loop2) -> F1(loop3) -> F1(loop4) -> F1(loop1)
  prev  F1(loop1) -> F1(loop4) -> F1(loop3) -> F1(loop2) -> F1(loop1)
```

At `F1(loop1)`, the next radial link leads to `F2(loop2)` on the
same edge. The next boundary link leads to `F1(loop2)` at `B`.

</details>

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
