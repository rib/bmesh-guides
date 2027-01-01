# Create Icosphere

**Create-icosphere** makes a sphere of triangles from a regular icosahedron, 12 vertices and 20
triangles. Above level 1 it cuts each edge of the icosahedron into equal parts, fills each triangle
with a grid of smaller ones, and moves the vertices out to the sphere. The 12 first vertices have
five edges each and all others six, so the vertices are spread more evenly than on the
longitude/latitude sphere of [`CREATE_UVSPHERE.md`](CREATE_UVSPHERE.md).

The operator only adds to the mesh. It reads no element that was there before, and does not merge
with any. It works in four steps:

1. Make the icosahedron (§2).
2. Write the UVs of its 60 corners, if asked to (§4).
3. Above level 1, call [`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) on its 30 edges (§3).
4. Apply the matrix (§2.4).

The order in storage and the UVs follow from these steps (§8.2), so an implementation that makes
the icosahedron in the order of §2 and calls the same subdivision gets both.

---

## 1. Parameters

| Parameter | Type | Meaning |
|---|---|---|
| `subdivisions` | int | The level. At level `n` each edge of the icosahedron is in `k = 2^(n − 1)` parts, and each of its triangles becomes `k²` triangles. Level 1 and everything below it give the icosahedron itself. §7 has the upper limit. |
| `radius` | float | The distance of the vertices from the origin, before `matrix`. At level 1 the ring vertices are short of it by up to 1.1e-5 of the radius (§2.1). §7 has zero and negative values. |
| `matrix` | 4×4 matrix | Applied to every vertex at the end (§2.4). |
| `calc_uvs` | bool | Write UVs to the active per-loop layer of two floats (§4). Without such a layer the flag does nothing. |

| Output slot | Type | Meaning |
|---|---|---|
| `verts.out` | vertices | Every vertex that the operator made, in storage order (§8.2). The edges and faces are not returned. |

The operator asks for normals to be recomputed and the selection to be flushed when it ends, as
create-circle does ([`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) §1).

---

## 2. The icosahedron

### 2.1 Vertices

Two vertices are on the z axis, `B` at the bottom and `T` at the top. The other ten are in two
rings of five, the lower ring `L` and the upper ring `U`.

Number the meridians from 0 to 9, 36° apart. Meridian `M` is at the angle `36° · M`, from `+x` at
0 towards `+y`, which is counter-clockwise seen from `+z`. Meridian numbers wrap: 10 is 0 and −1
is 9. The upper ring has a vertex on each even meridian, and the lower ring one on each odd
meridian. `U4` is the upper vertex at 144°, and `L9` the lower one at 324°. **East** means towards
the next higher meridian and **west** towards the next lower. Seen from outside with `+z` up, east
is to the right.

The rings unrolled, with repeated vertices in brackets:

```
M          0     1     2     3     4     5     6     7     8     9    (0)   (1)

upper      U0 -------- U2 -------- U4 -------- U6 -------- U8 ------- (U0)
             \       /   \       /   \       /   \       /   \       /
               \   /       \   /       \   /       \   /       \   /
lower            L1 -------- L3 -------- L5 -------- L7 -------- L9 ------- (L1)
```

`T` has an edge to each of the five upper vertices, and `B` one to each of the five lower ones.
Each ring closes: `U8–U0` and `L9–L1` are edges. Ten edges join the rings, each from an upper
vertex to the lower ones on the two meridians beside it. The last of them, from `L9` to `U0`,
closes the band. That is `5 + 5 + 5 + 5 + 10 = 30` edges.

**Positions**, as fractions of the radius. `T` is at `(0, 0, 1)` and `B` at `(0, 0, −1)`. Upper
vertices are at height `+0.447215` and lower ones at `−0.447215`. The horizontal coordinates
depend on how many meridians the vertex is from the x axis, on whichever side:

| Meridians from the x axis | `\|x\|` | `\|y\|` |
|---|---|---|
| 0 (meridians 0 and 5) | 0.894425 | 0 |
| 1 | 0.7236 | 0.52572 |
| 2 | 0.276385 | 0.85064 |

`x` is positive on meridians 8, 9, 0, 1 and 2, and negative on the others. `y` is positive on
meridians 1 to 4 and negative on 6 to 9. For example, `L3` is two meridians from the x axis, so it
is at `(−0.276385, 0.85064, −0.447215)`.

Use these numbers. They were read from BMesh at radius 1 and 200, and they are not the coordinates
of an exact icosahedron. For the exact one, the height is `1/√5` and the distance from the axis
`2/√5`. BMesh's height is larger by 1.4e-6, and its horizontal coordinates are smaller by 2.2e-6
to 1.11e-5. The ring vertices are therefore inside the sphere at level 1, by 1.3e-6 to 1.08e-5 of
the radius. Above level 1 they are projected onto it (§3), and then differ from the exact corners
in direction only, by up to 6.3e-6 in a coordinate.

**Order of creation:**

1. `B`.
2. The lower ring, from meridian 9 westward: `L9`, `L7`, `L5`, `L3`, `L1`.
3. The upper ring, from meridian 8 westward: `U8`, `U6`, `U4`, `U2`, `U0`.
4. `T`.

### 2.2 Faces

Each triangle has one corner on a meridian `M` of its own, and the other two on the meridians
`W = M − 1` and `E = M + 1` beside it. Call `M` the middle of the triangle. A corner on an apex
also counts as being on `M`. There are four kinds of triangle, five of each:

- **Bottom**: `B` and two lower vertices.
- **Up**: two lower vertices and the upper one above them.
- **Down**: two upper vertices and the lower one below them.
- **Top**: two upper vertices and `T`.

They are made in this order, with the first corner first:

| Kind | Middles `M`, in order | Corners |
|---|---|---|
| Bottom | 8, 0, 6, 4, 2 | `(B, L_E, L_W)`, but at `M = 0` `(L_W, B, L_E)` |
| Up | 0, 8, 6, 4, 2 | `(L_W, L_E, U_M)` |
| Down | 9, 7, 5, 3, 1 | `(L_M, U_E, U_W)` |
| Top | 9, 7, 5, 3, 1 | `(U_W, U_E, T)` |

Every kind goes westward around the axis. The bottom triangle at `M = 0` is the exception: it is
second instead of first, and its first corner is `L9` instead of `B`. The winding is the same as
in the others. For a positive radius every face looks outward.

The subdivision lays out its grid from the first corner (§3).

### 2.3 Edges

The faces make the edges. A face looks for an edge between each two of its corners and makes the
ones that are missing. It takes its sides in this order: last corner to first, first to second,
second to third. The corner named first becomes the first stored end of a new edge. This is the
face-create rule of [`CREATE_CONE.md`](CREATE_CONE.md) §3.1.

The 30 edges, in the order they are made:

| Faces | New edges |
|---|---|
| Bottom, `M = 8` | `(L7, B)`, `(B, L9)`, `(L9, L7)` |
| Bottom, `M = 0` | `(L1, L9)`, `(B, L1)` |
| Bottom, `M = 6` and then 4 | `(L_W, B)`, `(L_E, L_W)` |
| Bottom, `M = 2` | `(L3, L1)` |
| Up, each | `(U_M, L_W)`, `(L_E, U_M)` |
| Down, each | `(U_E, U_W)` |
| Top, `M = 9` | `(T, U8)`, `(U0, T)` |
| Top, `M = 7`, then 5, then 3 | `(T, U_W)` |
| Top, `M = 1` | none |

A new edge goes to the back of the disk cycle of both ends, so the first edge of a vertex is the
first one in this order that touches it.

### 2.4 Transform

`matrix` is applied last, to every vertex that the operator made, as a point (with the translation
column). The subdivision projects onto a sphere around the origin, so it must run on the
untransformed positions. UVs do not depend on `matrix`.

---

## 3. Subdivision to a geodesic sphere

At level `n > 1`, subdivide the 30 edges of §2.3 with these parameters of
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md), and the others at their defaults:

| Parameter | Value |
|---|---|
| `cuts` | `2^(n − 1) − 1`, which is `k − 1` |
| `use_grid_fill` | on |
| `use_sphere` | on |
| `smooth` | `radius`, sign included. With `use_sphere` it is the radius of the sphere (SUBDIVIDE_EDGES.md §9.4.2). |

Level 2 makes 1 cut in each edge, level 3 makes 3, and level 4 makes 7. The rest is that operator's
own behaviour:

| What | Section of SUBDIVIDE_EDGES.md |
|---|---|
| The cuts of an edge: their places, their order, the order of the pieces and their stored ends | §3.1, §3.3 |
| The order in which edges are cut (storage order) | §3 |
| The order in which faces are filled (the face stored last goes first) | §4.4 |
| The grid in a triangle, its new elements in order, and which small triangle keeps the slot of the old one | §9.5.2. Its corner `c0` is the face's first corner (§2.2). |
| The projection, and when positions are read and written | §9.0, §9.4 |
| UVs of the new corners | §3.3, §7.2, §9.5.2 |

All three sides of every face are cut, and no two faces share more than one edge, so every face
takes the full grid and no connect is refused. The sphere has no other case of that operator.

**First corners of the small triangles.** Name the points of a grid `t[i][j]` as SUBDIVIDE_EDGES.md
§9.5.2 does: row 0 is the face's third corner, the last row is the side from the first corner to the
second, and `j` counts away from the side between the third and the first. Every small triangle is
of one of two kinds, and starts at the corner written first:

```
pointing at the third corner:    (t[i+1][j], t[i+1][j+1], t[i][j])
pointing away from it:           (t[i][j],   t[i+1][j+1], t[i][j+1])
```

This follows from where a face split puts the first corners of its two halves
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3, "First loops"). The winding is
that of the old face.

Two triangles that share an edge share its cut vertices, because the edge is cut once. Nothing has
to be merged afterwards.

One triangle at level 2, before and after the projection. `M`, `N` and `P` are the cuts of `AB`,
`BC` and `CA`. The letters run clockwise here, against the corner order of the face.

```
   flat                                   on the sphere, seen from outside

            A                                       A
           / \                                   .-' '-.
          /   \                                 /       \
         P-----M                               P---------M
        / \   / \                             / \       / \
       /   \ /   \                           /   \     /   \
      C-----N-----B                         C     \   /     B
                                             '-.   \ /   .-'
                                                '---N---'
```

Both have six vertices, six edges around the outside (`A–P`, `P–C`, `C–N`, `N–B`, `B–M`, `M–A`) and
three inside (`M–P`, `P–N`, `N–M`), and so four triangles. The projection moves vertices and changes
no connection. Each of `M`, `N` and `P` is also in the grid of the triangle on the other side of
its edge.

**What is projected.** The cut vertices go from the straight edge to the sphere. The 12 first
vertices are projected too, as ends of cut edges. Vertices inside a triangle appear from level 3
on. They are not taken from the flat triangle. Each row of the grid is an edge between two cut
vertices that are already on the sphere. That edge is cut into equal parts, and the new vertices
are projected from there.

**All cuts of an edge are made at once.** Subdividing level `n − 1` once more would give the same
counts and connections, but from level 3 on other positions. Take an edge from `A` to `B`, which are
63.43° apart seen from the origin. At level 3 the first cut is a quarter of the way along the
straight edge, and its projection is 14.55° from `A`. Halving twice would project the middle of
`AB` first, and then the middle between `A` and that point, which is 15.86° from `A`.

---

## 4. UV population (`calc_uvs`)

With `calc_uvs` set and an active per-loop layer of two floats, the icosahedron gets a flat net:
its 20 triangles unfolded into one strip, as seen from outside. Every other corner layer keeps the
default of its type ([`../BMESH.md`](../BMESH.md) §13), which is 0 for a second UV layer. Without an
active UV layer, or with the flag clear, nothing is written and no layer is made.

A vertex has one UV in each of several places where the net is cut, so the UVs belong to corners
and not to vertices. They do not depend on `radius` or `matrix`.

**Spacing.** Columns are `1/11 = 0.0909091` apart in `u`, and rows `h = 0.1574605` in `v`. Both are
within 1e-6 of BMesh's values. The exact height of an equilateral triangle with side `2/11` is
`√3/11 = 0.1574592`. It is not close enough: at the top row the error is 4.5e-6.

**Row.** It depends on the vertex only:

| Corner at | `v` |
|---|---|
| `B` | 0 |
| the lower ring | `h` |
| the upper ring | `2h` |
| `T` | `3h` |

**Column.** It depends on the triangle's middle `M` (§2.2), and on where the corner is in the
triangle:

```
c = 1 + (M + 3) mod 10

corner on M, or on an apex:   u = c / 11
corner on W:                  u = (c − 1) / 11
corner on E:                  u = (c + 1) / 11
```

`u` grows eastward. The strip starts with the triangles whose middle is meridian 7, at `c = 1`, and
ends with those whose middle is meridian 6, at `c = 10`. So the upper ring is cut at `U6`, and the
lower ring at `L7`:

```
column     0     1     2     3     4     5     6     7     8     9     10    11

v = 3h           T           T           T           T           T
               /   \       /   \       /   \       /   \       /   \
             /       \   /       \   /       \   /       \   /       \
v = 2h     U6 -------- U8 -------- U0 -------- U2 -------- U4 -------- U6
             \       /   \       /   \       /   \       /   \       /   \
               \   /       \   /       \   /       \   /       \   /       \
v = h            L7 -------- L9 -------- L1 -------- L3 -------- L5 -------- L7
                   \       /   \       /   \       /   \       /   \       /
                     \   /       \   /       \   /       \   /       \   /
v = 0                  B           B           B           B           B
```

The points by row:

| Row | Columns |
|---|---|
| `T` | 1, 3, 5, 7, 9 |
| Upper ring | `U6` 0, `U8` 2, `U0` 4, `U2` 6, `U4` 8, `U6` 10 |
| Lower ring | `L7` 1, `L9` 3, `L1` 5, `L3` 7, `L5` 9, `L7` 11 |
| `B` | 2, 4, 6, 8, 10 |

**Worked check**, one triangle of each kind, with the corners in the order of §2.2:

| Triangle | `c` | UVs |
|---|---|---|
| Bottom, `M = 0` | 4 | `L9` (0.272727, 0.157461), `B` (0.363636, 0), `L1` (0.454545, 0.157461) |
| Up, `M = 6` | 10 | `L5` (0.818182, 0.157461), `L7` (1, 0.157461), `U6` (0.909091, 0.314921) |
| Down, `M = 7` | 1 | `L7` (0.090909, 0.157461), `U8` (0.181818, 0.314921), `U6` (0, 0.314921) |
| Top, `M = 3` | 7 | `U2` (0.545455, 0.314921), `U4` (0.727273, 0.314921), `T` (0.636364, 0.472382) |

**After subdivision.** Write the 60 UVs before the subdivision, which carries them on. A cut in an
edge gives each of its two faces a new corner, with a UV between that face's own two corners. Where
the net is cut, the two faces get different UVs. A vertex inside a triangle gets its UV in the same
way from the two ends of its row. The result is the UV triangle divided evenly, up to rounding. The
projection moves positions only, so a UV stays where it was on the flat triangle.

---

## 5. Algorithm, end to end

`base` is indexed by the vertex names of §2.1. `net_uv` is the rule of §4.

```rust
fn create_icosphere(mesh: &mut Mesh, params: &IcosphereParams) -> Vec<Vertex> {
    let mut base = HashMap::new();
    for name in base_vertices_in_order() {                              // §2.1
        base.insert(name, mesh.add_vertex(base_position(name) * params.radius));
    }

    let uv_layer = params.calc_uvs.then(|| mesh.active_uv_layer()).flatten();
    let mut edges = EdgeSet::new();
    for triangle in base_triangles_in_order() {                         // §2.2
        let face = mesh.add_face(triangle.corners.map(|name| base[name]));
        edges.extend(mesh.edges_of(face));
        if let Some(layer) = uv_layer {
            for (corner, name) in mesh.corners_of(face).zip(triangle.corners) {
                mesh.set_uv(layer, corner, net_uv(triangle.middle, name));
            }
        }
    }

    let mut made: Vec<Vertex> = base.into_values().collect();
    if params.subdivisions > 1 {
        made.extend(subdivide_edges(mesh, &edges, SubdivideParams {     // §3
            cuts: (1 << (params.subdivisions - 1)) - 1,
            use_grid_fill: true,
            use_sphere: true,
            smooth: params.radius,
            ..Default::default()
        }).new_vertices);
    }

    made.sort_by_key(|&vertex| mesh.slot(vertex));
    for &vertex in &made {
        mesh.set_position(vertex, params.matrix.transform_point(mesh.position(vertex)));
    }
    made
}
```

---

## 6. Element-count delta

With `k = 2^(subdivisions − 1)`, and `k = 1` at level 1 and below:

| Element | Count | Breakdown |
|---|---|---|
| ΔV | `10·k² + 2` | 12 first vertices, `30(k − 1)` cuts, and `10(k − 1)(k − 2)` inside the 20 triangles |
| ΔE | `30·k²` | `30k` pieces of the first edges, and `30k(k − 1)` inside the triangles |
| ΔF | `20·k²` | `k²` in each triangle |
| ΔLoops | `60·k²` | three for each face |
| V − E + F | `2` | a closed sphere |

| `subdivisions` | `k` | ΔV | ΔE | ΔF |
|---|---|---|---|---|
| 1 and below | 1 | 12 | 30 | 20 |
| 2 | 2 | 42 | 120 | 80 |
| 3 | 4 | 162 | 480 | 320 |
| 4 | 8 | 642 | 1920 | 1280 |
| 6 | 32 | 10242 | 30720 | 20480 |

Nothing that was in the mesh before is changed, so the counts add to those already there. The
radius does not change them.

---

## 7. Edge cases

**Level 1 and below.** Levels 1, 0 and every negative one skip the subdivision and give the same
icosahedron.

**High levels.** The operator has no upper limit of its own. Blender's editor stops at 10, where
there are already 5.2 million faces. The number of cuts is computed in a signed 32-bit integer.
Level 31 is the last one for which it is defined, with `2^30 − 1` cuts. Above it the computation
overflows and BMesh's result is undefined, so there is no result to match. An implementation
chooses what to do there and says so in its documentation.

**`radius = 0`.** Every vertex is at the origin, at every level. All elements are made and none are
merged, so the counts, the order and the UVs are those of any other radius. The uvsphere of radius
0 is different, because it merges its vertices ([`CREATE_UVSPHERE.md`](CREATE_UVSPHERE.md) §7).

**Negative radius.** The corner order, the storage order and the UVs are those of a positive radius.
The positions depend on the level, because the projection with a negative radius moves a point
through the origin to the other side. Compare with the sphere of radius `|r|`. Each vertex is where
that sphere has it ("same side"), or at the opposite point:

| Level | The 12 first vertices | Points on their edges | Points inside their faces |
|---|---|---|---|
| 1 and below | opposite | | |
| 2 | same side | same side | |
| 3 and above | same side | same side | opposite |

The icosahedron is built with the negative radius, so it starts on the opposite side. The projection
brings its vertices and the cuts of its edges back. Points inside a face are cut from rows between
cuts that are already back, and their projection takes them across. So level 1 is a sphere turned
inside out, level 2 is the same as with `|r|`, and from level 3 on the surface runs through itself.

**Very small and very large radii.** The projection needs the square of a vertex's distance from
the origin in `f32`. If that is `1e-35` or less, or infinite, it puts the vertex at the origin
(SUBDIVIDE_EDGES.md §9.4.1 has the lower limit; in the upper case the radius divided by infinity is
0). This happens to every vertex at a radius of 1e-18 and of 1e20, above level 1, and to none at
1e-17 and 1e19. Level 1 has no projection and keeps its positions.

**A mesh with elements in it.** They keep their slots and values, even where the sphere touches
them. New elements take free slots first (§8.2).

---

## 8. Equivalence and testing

Two implementations are compatible if, for the same parameters, the meshes are isomorphic by
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md), and stored alike by §8.2. BMesh gives the same
mesh in every run, so everything can be compared directly:

- **Counts and connections**, by §6.
- **Positions**, within 4 units in the last place of the radius in each coordinate, without a
  matrix. An exact icosahedron fails this by far (§2.1).
- **Winding and first corners**, by §2.2 and §3.
- **UVs**, by §4: within 1e-6 at level 1, and 1e-5 above it.
- **Storage**, by §8.2.

### 8.1 Strong A/B cases

- Level 1, which shows the order and the numbers of §2 alone.
- Level 2, which has cuts and no points inside a triangle, and level 3, which has both.
- A level below 1 against level 1.
- Radius 0, a negative radius at levels 1, 2 and 3, and a positive radius other than 1.
- A matrix that moves, turns and scales, with UVs.
- Two UV layers, one layer with the flag clear, and the flag set without a layer.
- A mesh that holds other elements, with and without free slots, and in the same places.

### 8.2 Storage order

A new element takes the slot freed last, or the first one never used if none is free
([`../BMESH.md`](../BMESH.md) §3). `verts.out` lists the vertices by slot, and a walk over the mesh
meets every element by slot. The operator frees nothing.

On a mesh without free slots, the vertices are stored in this order:

1. The 12 of §2.1, in the order given there.
2. The cuts, edge by edge in the order of §2.3. In an edge, they go from its first stored end to its
   second.
3. The points inside the triangles, from the last face of §2.2 to the first. In a triangle, they go
   row by row (SUBDIVIDE_EDGES.md §9.5.2).

Edges come in the same way:

1. The 30 of §2.3. Each slot then holds the last piece of its edge, from the last cut to the second
   stored end.
2. The other pieces, edge by edge, from the first stored end.
3. The edges inside the triangles, from the last face to the first.

The 20 slots of §2.2 each keep the small triangle at the first corner of the old face. The other
`20(k² − 1)` small triangles follow, from the last face to the first, and in a face in the order of
SUBDIVIDE_EDGES.md §9.5.2.

On such a mesh, the first edge of each vertex is the one stored first among the edges that touch it.

**With free slots**, the order of creation in §2 is the same, and the slots are not. The subdivision
goes by slot: it cuts first the edge in the lowest slot, and fills first the face in the highest. So
the order in which edges are cut and faces are filled can then differ from that of §2. New elements
are still made one by one and take the free slots, newest first. The first edge of a vertex then no
longer follows from the slots. It follows from the disk cycles: a new edge goes to the back (§2.3),
and a cut changes them as [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1 gives.

---

## 9. Relationship to neighbouring operators

- **[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md)** does all the work above level 1 (§3).
- **[`CREATE_UVSPHERE.md`](CREATE_UVSPHERE.md)** makes a sphere with poles and a seam, mostly of
  quads. It computes UVs from positions, and this operator from the net.
- **[`CREATE_CUBE.md`](CREATE_CUBE.md)** also unfolds a solid into a net that is given by the place
  of each face.
- **[`CREATE_CONE.md`](CREATE_CONE.md)** and **[`CREATE_CIRCLE.md`](CREATE_CIRCLE.md)** are the
  other round primitives. Like this one, they only add to the mesh and apply `matrix` last.
