# Create UV-Sphere

**Create-uvsphere** makes a longitude/latitude sphere: a stack of rings, quads between the
rings, and a fan of triangles around each pole. It is the round member of the family of
[`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) and [`CREATE_CONE.md`](CREATE_CONE.md).

The operator only adds to the mesh. It reads no element that was there before, and does not
merge with any. BMesh builds the sphere in four passes:

1. It makes one meridian, from pole to pole (§2.2).
2. It extrudes the meridian and turns the copy, once for each column (§2.2).
3. It merges the vertices that end up in one place, which closes the seam and the poles (§3.1).
4. It writes the UVs (§4) and applies the matrix (§2.3).

An implementation may build the same elements another way. The order in storage, the slots left
free, and the results at low counts and unusual radii all follow from these passes (§7, §8.2),
so composing the extrude, the turn and the merge is the simplest way to get them all.

---

## 1. Parameters

| Parameter | Type | Meaning |
|---|---|---|
| `u_segments` | int | The number of columns around the axis, which is the number of vertices in a ring. A value below 1 is taken as 1. A closed sphere needs at least 3. |
| `v_segments` | int | The number of bands from pole to pole. There are `v_segments − 1` rings between the poles. A value below 1 is taken as 1. A closed sphere needs at least 2. |
| `radius` | float | The distance of every vertex from the origin, before `matrix`. Zero leaves one vertex, and a negative radius leaves the seam and the poles open (§7). Blender's editor calls the property "Diameter" or "Size", but it is a radius. |
| `matrix` | 4×4 matrix | Applied to every vertex at the end (§2.3). |
| `calc_uvs` | bool | Write UVs to the active per-loop layer of two floats (§4). Without such a layer the flag does nothing. |

Create-cone with a count of 0 makes nothing. Create-uvsphere with a count of 0 or less makes
what it makes at 1, as create-grid does.

| Output slot | Type | Meaning |
|---|---|---|
| `verts.out` | vertices | Every vertex that the operator made and the merge left, in storage order (§8.2). The edges and faces are not returned. |

The operator asks for normals to be recomputed and the selection to be flushed when it ends, as
create-circle does ([`CREATE_CIRCLE.md`](CREATE_CIRCLE.md) §1).

---

## 2. Vertex layout

### 2.1 The lattice

Let `u` and `v` be the two counts after §1, and `r` the radius. Name the vertices by latitude `a`,
from 0 at the north pole to `v` at the south pole, and by longitude `j`, from 0 to `u − 1`:

```
φ_a = π · a / v          θ_j = 2π · j / u

P(a, j) = ( r · sin φ_a · sin θ_j,
            r · sin φ_a · cos θ_j,
            r · cos φ_a )
```

- `P(0, j)` is the north pole `(0, 0, r)` for every `j`, and `P(v, j)` the south pole
  `(0, 0, −r)`.
- For `a` from 1 to `v − 1`, the `u` points form a ring of radius `r · sin φ_a`. It starts on the
  `+y` axis and runs clockwise seen from `+z`, like the rings of create-cone
  ([`CREATE_CONE.md`](CREATE_CONE.md) §2.1). Create-circle runs the other way.

With `u = 6` and `v = 3` there are two rings of the same radius. Each pole has six edges, one to
every vertex of its ring, and each ring closes from longitude 5 back to 0:

```
 a = 0                        N                     6 edges from N, one to each
             ┌─────┬─────┬────┴┬─────┬─────┐        vertex of ring 1
             │     │     │     │     │     │
 a = 1   ┌──1,0───1,1───1,2───1,3───1,4───1,5──┐    6 ring edges, with the one
         └─────────────────────────────────────┘    from 1,5 back to 1,0
             │     │     │     │     │     │        6 edges between the rings
 a = 2   ┌──2,0───2,1───2,2───2,3───2,4───2,5──┐    6 ring edges, with the one
         └─────────────────────────────────────┘    from 2,5 back to 2,0
             │     │     │     │     │     │
             └─────┴─────┴────┬┴─────┴─────┘        6 edges to S
 a = 3                        S
```

That makes `2 · 6 + 2 = 14` vertices and `6 + 6 + 6 + 6 + 6 = 30` edges. The six columns have
six quads between the rings and six triangles at each pole.

### 2.2 The sweep

All arithmetic here and in §3.1 is `f32`, without fused multiply-add, unless stated. It decides
which of two vertices in one place survives the merge (§3.1), so use the same operations to get
the same vertex.

**The first meridian.** Go through `a` from 0 to `v`:

1. Make the vertex `P(a, 0)` at `(0, r · sin φ_a, r · cos φ_a)`.
2. If `a > 0`, make the edge from `P(a − 1, 0)` to `P(a, 0)`, with its ends stored in that order.

Take the sine and cosine of `φ_a` from an angle of at most 45 degrees, so that equal latitudes on
both sides of the equator get equal values and the poles are exactly on the axis:

| Latitude | Angle `x`, as `2π` times the fraction | `sin φ_a` | `cos φ_a` |
|---|---|---|---|
| `4a < v` | `2a / 4v` | `sin x` | `cos x` |
| `v ≤ 4a < 3v` | `(v − 2a) / 4v` | `cos x` | `sin x` |
| `3v ≤ 4a` | `2(v − a) / 4v` | `sin x` | `−cos x` |

**The steps.** Do this `u` times. The first step works on the first meridian, and each later one
on the copy that the step before it made:

1. Copy the `v + 1` vertices of the meridian, in the order of their slots.
2. Copy its `v` edges, in the order of their slots. A copy joins the copies of the two ends, in
   the stored order of the original.
3. Make a wall for each edge. In step `s`, counted from 0, the wall of band `a` is the quad

   ```
   ( P(a+1, s),  P(a, s),  P(a, s+1),  P(a+1, s+1) )
   ```

   with its first corner first. It uses the edge, its copy, and the two edges that lead from the
   ends to their copies. If these are missing, make `P(a+1, s+1)–P(a+1, s)` first, and then
   `P(a, s)–P(a, s+1)`, each with its ends stored in the order written here. They become edges of
   the rings.
4. Turn the copied vertices about the axis by `−2π / u`.

This is an edge-only extrude ([`EXTRUDE.md`](EXTRUDE.md) §10) followed by a rotate
([`ROTATE.md`](ROTATE.md)). The order in which step 3 takes the bands is called the **wall order**
of the step. It is not fixed, because BMesh takes it from a hash table of pointers
([`EXTRUDE.md`](EXTRUDE.md) §4.5). It can differ from one step to the next. An implementation may
choose any.

**The turn.** Compute the angle `−2π / u` in `f64` and round it to `f32`. Let `s` and `c` be its
sine and cosine, and `south` the `z` of the first meridian's south pole. Then:

```
k    = (1 − c) + c
lift = k · (−south) + south

x' = (x · c − y · s) + 0
y' = (x · s + y · c) + 0
z' = k · z + lift
```

`k` is 1 up to rounding. It is not exactly 1 at `u = 3` and `u = 4`, and there the copies of the
north pole move along the axis by about 1e-7 of the radius in a step. Each step works on the
rounded result of the one before, so errors add up. Computed in this way for radius 1 and up to
20,000 columns, the last copy of a vertex is less than `1.4e-7 · u` from the first.

After `u` steps the last copy, `P(a, u)`, lies on the first meridian. There are `(u + 1)(v + 1)`
vertices, `v(u + 1) + u(v + 1)` edges and `u · v` quads, and every quad at a pole has two corners
in one place.

### 2.3 Transform

`matrix` is applied to every remaining vertex as a point, after the merge and after the UVs. It
therefore changes neither the merge nor the UVs, whatever it scales or mirrors.

---

## 3. Edge and face construction

On a closed sphere the merge turns the walls of §2.2 into the faces below. Longitudes count
modulo `u`, so the last column ends on longitude 0.

**Quads between the rings.** For each `a` from 1 to `v − 2` and each `j`:

[![Before follows P(2,0) → P(1,0) → P(1,1) → P(2,1) → P(2,0). After also follows P(3,0) → P(2,0) → P(2,1) → P(3,1) → P(3,0).](../assets/illustrations/create-uvsphere-bands-light.webp)](../assets/illustrations/create-uvsphere-bands-light.webp)

*Both views isolate part of the same completed sphere with `u = 6`
and `v = 4`. From outside with north up, the clockwise step from
longitude 0 to 1 goes left on the page. This is the step called
“right” in the index order below. Before shows the upper quad.
After adds its neighbour to the drawing. Along the equator the
upper arrow runs from P(2,1) to P(2,0) and the lower arrow runs
back. Each inset dot starts an arrow.*

<details markdown>
<summary>Text diagram</summary>

```
band quad:  ( P(a+1, j),  P(a, j),  P(a, j+1),  P(a+1, j+1) )
```

</details>

The corners are lower-left, upper-left, upper-right and lower-right. "Upper" is towards the north
pole and "right" is the next longitude, `j + 1`. There are `v − 2` bands of `u` quads. They face
outward, and each shares its two ring edges with the bands above and below it.

**Triangles at the poles.** A wall at a pole loses the edge between its two pole corners:

[![Both panels follow P(2,0) → P(1,0) → P(1,1) → P(2,1) → P(2,0). After adds north_pole → P(1,1) → P(1,0) → north_pole and south_pole → P(2,0) → P(2,1) → south_pole.](../assets/illustrations/create-uvsphere-caps-light.webp)](../assets/illustrations/create-uvsphere-caps-light.webp)

*Keep `u = 6` and reduce `v` from 4 to 3. One band now separates
the pole fans. Both views show the same completed sector from
outside with north up and longitude 1 on the left. Before isolates
the quad. After includes the two triangles. From its inset dot,
the north triangle’s rim arrow points right and the south
triangle’s points left. The quad runs the other way on each rim.*

<details markdown>
<summary>Text diagram</summary>

```
north cap triangle (apex = north pole, rim = ring a = 1):
    ( north_pole,  P(1, j+1),  P(1, j) )

south cap triangle (apex = south pole, rim = ring a = v−1):
    ( south_pole,  P(v−1, j),  P(v−1, j+1) )
```

</details>

The north and south triangles are wound in opposite directions along their rims, so both face
outward. The first corner in storage is not the pole. A merged wall keeps the first corner of §2.2
that is left:

| Band | Corners as stored |
|---|---|
| 0 (north) | `P(1, j), N, P(1, j+1)` |
| 1 to `v − 2` | `P(a+1, j), P(a, j), P(a, j+1), P(a+1, j+1)` |
| `v − 1` (south) | `S, P(v−1, j), P(v−1, j+1)` |

With `v = 1` a wall is in both pole bands. §7 covers that.

### 3.1 The merge

The merge is the spatial remove-doubles ([`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md)) over all
vertices that the operator made, listed in the order of their slots. No other vertex takes part.

**The distance.** It is a third of the smaller of two lengths, the side of a band along a meridian
and the side of the ring next to the pole:

```
δ      = π / v                                   (π in f32)
along  = 2 · r · sin(δ / 2)
p      = (r · sin δ,  0,  r · cos δ)
around = length of  p − turn(p)                  (the turn of §2.2, without the lift)

distance = min(along, around) / 3
```

As real numbers, for a positive radius this is

```
distance = (2r / 3) · min( sin(π / 2v),  sin(π / v) · sin(π / u) )
```

Here and in §4, a length is `sqrt(x·x + y·y + z·z)`, with every step in `f32` and no scaling
against overflow or underflow. So `around` is 0 when it should be below about 2.6e-23, and infinite
when it should be above about 1.8e19. In the second case the distance is `along / 3`.

`along` has the sign of the radius and `around` is never negative. A negative radius therefore
gives a negative distance. Two counts depend on how `f32` rounds `π`:

| Count | Distance |
|---|---|
| `u = 1` | The turn is a full circle less 1.7e-7. `around` is `1.75e-7 · r · sin δ`, not 0, and the distance is `5.8e-8 · r · sin δ`. |
| `u = 2` | `around` is the diameter of the ring next to the pole. |
| `v = 1` | `sin δ` is −8.7e-8, not 0. For `u ≥ 2` the distance is `5.8e-8 · r · sin(π / u)`, and a little more where `k` is not 1: `5.4e-8 · r` at `u = 3` and `4.6e-8 · r` at `u = 4`. |
| `u = v = 1` | `5.1e-15 · r` |
| `v = 2` | `along` is `1.41 · r` and `around` is `2r · sin(π / u)`, which is the smaller from `u = 5` on. |

**What survives.** Each group of vertices within the distance keeps one, by
[`FIND_DOUBLES.md`](FIND_DOUBLES.md) §3.4 and §4.4, and the survivor keeps its own position:

- **A pole** has `u + 1` copies. The survivor is the copy nearest to the average of the list, in
  which the start of the search counts twice. If all copies have the same position, it is the one
  in the lowest slot, which is the first meridian's on a mesh without free slots. If `k` of §2.2 is
  not 1, the copies at the north pole are apart and another one survives: on an empty mesh the
  second of four at `u = 3`, `v = 2`, and the third of five at `u = 4`, `v = 3`.
- **A seam vertex** is a pair of `P(a, 0)` and `P(a, u)`. If their positions are equal to the bit,
  the lower slot survives. Otherwise it is the one that comes first in the order of the search
  tree, whichever slot it has. That order depends on rounding, and can differ between two rings of
  one sphere. At `u = 8`, `v = 6`, `r = 1` on an empty mesh, rings 1 to 3 keep `P(a, 0)` and rings
  4 and 5 keep `P(a, 8)`.

To get the same survivors, run the same search on the positions of §2.2. The choice does not
depend on the wall order. It can depend on the slots that were free before the call, because
they change the order of the list.

**What the merge does to the elements.** This is the weld of [`WELD_VERTS.md`](WELD_VERTS.md) §5
and §6. On a closed sphere with `u ≥ 3`:

1. *Edges.* Go through the edges by slot. One with a merged vertex at an end is replaced by the
   edge between the survivors. That edge is made if there is none yet, and takes a slot at that
   moment. Edges between two copies of one pole collapse.
2. *Faces.* Go through the faces by slot. Each wall at a pole and each wall beside a seam vertex
   that does not survive is rebuilt around the survivors. It keeps its slot. No face is lost.
3. *Freeing.* The collapsed and replaced edges are freed in the order of their slots, then the
   merged vertices in the order of theirs.

**When neighbours are joined.** Neighbouring vertices of a sphere are normally at least three
times the distance apart, so none are joined. They are in three cases, because the search compares
squares in `f32` ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §3.1):

- **Small radius.** Two vertices less than about 2.6e-23 apart have a squared distance of 0, and
  the square of the distance is 0 too. At a still smaller radius `around` is 0, and so is the
  distance itself. The search then goes on only to points that are level with its centre on the
  axis of each node, and joins those that it reaches. With 4 columns and 3 bands the
  sphere is closed at radius 1e-22 and has 9 vertices, 19 edges and 11 faces at 1e-24, on an empty
  mesh.
- **Small radius at `u = 1`.** The two meridians are at most `1.75e-7 · r` apart, so this starts
  below a radius of about 1.5e-16. With `v = 2`, both are there at radius 1e-15. At 1e-17 they are
  joined, and three vertices, two edges and no face are left.
- **Large radius.** Above a distance of 1.8e19 its square is infinite. With 4 columns and 3 bands
  the sphere is closed at radius 1e19, and has 7 vertices, 14 edges and 9 faces at 1e21. Above a
  radius of 1.7e38 the distance itself is infinite and one vertex is left.

**When the seam stays open.** The distance falls with more columns while the error of the turn
grows. At `v = 2` the last copy of the equator's vertex first ends out of reach at `u = 8502`.
Below that, the seam closes at every count. Above it, whether it closes changes from count to
count. At `u = 11499` the gap is 2.2 times the distance. The sphere then has one vertex and two
edges more than §6 says, and both meridians of the seam are boundaries. With more bands the seam
can stay open at some rings and close at others. More bands bring the limit down: to 5895 columns
at `v = 6`, 3676 at `v = 16`, 1862 at `v = 64` and 896 at `v = 256`. These limits come from the
arithmetic above. BMesh itself closes the seam at 8501 by 2 and 3675 by 16, and leaves it open at
8502 by 2, 3676 by 16, 11,499 by 2 and 896 by 256. With `v ≥ 2` the poles closed at every count
tried.

---

## 4. UV population (`calc_uvs`)

With `calc_uvs` set and an active per-loop layer of two floats, write a longitude/latitude unwrap
to that layer. It covers each face whose corners are all on vertices that the operator made. Other
layers keep their default, 0. The positions are those after the merge and before `matrix`.

`U` and `V` are the two coordinates of a UV. `u` and `v` are still the counts.

Go through the faces in storage order. For each:

1. **Middle.** If the face has three corners, take the mean of their `x` and of their `y`, pole
   included.
2. **Longitude.** For a corner at `(x, y, z)`, let `θ = atan2(y, x)`. If the face has three corners
   and both `|x|` and `|y|` are below **0.0001**, use the middle instead: `θ = atan2(middle.y,
   middle.x)`. This limit is a length, and does not scale with the radius.
3. **Seam.** If `θ` is within **0.0001** of `+π`, set it to `−π`.
4. Write, with the argument of `acos` clamped to −1 and 1,

   ```
   U = 0.5 + θ / 2π
   V = 1 − acos(z / length(x, y, z)) / π
   ```

5. **Wrap.** Find the largest `U` in the face. Add 1 to each corner's `U` that is more than
   **0.5** below it. The pole's corner takes part like the others.

When all faces are done, subtract the smallest `U` of all from every `U`.

The results:

- The north pole is at `V = 1` and the south pole at `V = 0`.
- Away from the poles, the faces around a vertex give it the same UV, or values of `U` that are
  1 apart at the seam.
- A pole has a different `U` in each of its triangles: the middle of that triangle. In the sphere
  of §2.1, the triangles over longitudes 0–1 and 1–2 give the north pole values of `U` that are
  one sixth apart.
- If `|x|` and `|y|` are below 0.0001 all along the ring next to a pole, as they always are below a
  radius of 0.0001, all three corners of its triangles have the same `U`. Quads are not affected.
- Above a radius of about 1.8e19 the length is infinite, and `V` is 0.5 at every corner. Near 1e-22
  the length loses most of its digits: at 4 columns and 3 bands the rings are at 0.3316 and 0.6684
  instead of 1/3 and 2/3. Where the length is 0, a corner with `z > 0` gets 1, one with `z < 0` gets
  0, and one with `z = 0` gets NaN.
- At `u = 2` the two rim corners of a triangle are 0.5 apart in `U` up to rounding, and the middle
  is on the axis up to rounding. So rounding decides whether step 5 moves a corner. Leave the UVs of
  `u = 2` out of a comparison.
- At `v = 1` and `u = 3` or `4`, every corner is on the axis, and `U` is 0 everywhere.
- With a negative radius the walls at the poles are still quads, so step 2 does not use the middle.
  Their pole corners are at `x = 0`, `y = 0`, where `θ` is 0 and `U` is 0.5 before the subtraction.
  The `+ 0` in the turn of §2.2 matters here: with `x = −0`, `θ` would be `π`.

---

## 5. Algorithm, end to end

`verts` and `edges` are indexed by latitude and by band.

```rust
fn create_uvsphere(mesh: &mut Mesh, params: &UvSphereParams) -> Vec<Vertex> {
    let columns = params.u_segments.max(1);
    let bands = params.v_segments.max(1);

    let mut meridian = first_meridian(mesh, bands, params.radius);      // §2.2
    let mut made = meridian.verts.clone();
    let turn = Turn::new(columns, meridian.verts[bands]);               // k and lift from §2.2

    for _ in 0..columns {
        let verts = mesh.copy_verts_by_slot(&meridian.verts);
        let edges = mesh.copy_edges_by_slot(&meridian.edges, &verts);
        for band in any_order(0..bands) {
            let (upper, lower) = (band, band + 1);
            // Makes the ring edge at the lower latitude first, then the one at the upper.
            mesh.add_wall([
                meridian.verts[lower],
                meridian.verts[upper],
                verts[upper],
                verts[lower],
            ]);
        }
        for &vert in &verts {
            mesh.set_position(vert, turn.apply(mesh.position(vert)));
        }
        made.extend(&verts);
        meridian = Meridian { verts, edges };
    }

    made.sort_by_key(|&vert| mesh.slot(vert));
    remove_doubles(mesh, &made, merge_distance(columns, bands, params.radius), false);  // §3.1
    made.retain(|&vert| mesh.is_live(vert));

    if params.calc_uvs {
        paint_sphere(mesh, &made);                                      // §4
    }
    for &vert in &made {
        mesh.set_position(vert, params.matrix.transform_point(mesh.position(vert)));
    }
    made                                                                // in slot order
}
```

---

## 6. Element-count delta

For `u ≥ 3`, `v ≥ 2` and a positive radius, within the limits of §3.1:

| Element | Count | Breakdown |
|---|---|---|
| ΔV | `u·(v − 1) + 2` | `v − 1` rings of `u` vertices, and two poles |
| ΔE | `u·(2v − 1)` | `u·(v − 1)` ring edges and `u·v` meridian edges |
| ΔF | `u·v` | `u·(v − 2)` quads and `2u` triangles |
| ΔLoops | `u·(4v − 2)` | two for each edge |
| V − E + F | `2` | a closed sphere |

With `v = 2` there is one ring, and the sphere is two fans of triangles. Nothing that was in the
mesh before is changed, so the counts add to those already there. §7 has the counts in all other
cases.

---

## 7. Edge cases

**Low counts.** All of these are valid meshes: every corner is on the edge to the next corner, and
no edge joins a vertex to itself. The counts are for radius 1.

| `u` | `v` | V, E, F | What is left |
|---|---|---|---|
| 1, 2, or 5 and more | 1 | 2, 1, 0 | The two poles and one edge between them. Every wall loses an edge at each pole and is dropped. |
| 3 | 1 | 5, 7, 3 | The south pole, and four copies of the north pole. |
| 4 | 1 | 6, 9, 4 | The south pole, and five copies of the north pole. |
| 1 | 2 or more | `2v, 3v − 1, v` | The poles are merged and the two meridians are not. |
| 2 | 2 or more | `2v, 3v − 1, v` | A flat disc of one layer. |

- **`v = 1`, `u = 3` or `4`.** The copies of the north pole are 1.2e-7 of the radius apart (§2.2).
  The distance is at most 5.4e-8 of the radius (§3.1), so they stay apart. The south pole does not
  move, and its copies merge. Each step leaves one triangle, with corners `S`, one copy of the
  north pole, and the next copy. An edge joins each copy to the next, and one joins each to `S`. At
  no other `u` up to 20,000 is the drift larger than the distance.
- **`u = 1`.** The last copy of a ring vertex is `1.75e-7 · r · sin φ_a` from the first, which is
  at least three times the distance. The poles are on the axis and merge. The result has a triangle
  at each pole and `v − 2` quads between the two meridians. All have almost no area.
- **`u = 2`.** The two walls of a band have the same corners after the merge, in opposite winding,
  and one of them stays. A wall without a merged corner is left as it is, and the other one is
  dropped. If both have a merged corner, the one in the lower slot is rebuilt and the other is
  dropped. That is the first step's, unless slots that were free before the call put the second
  step's first. The wall order can then decide which one stays, and with it the winding. The two
  edges of a ring also become one, the one whose ends both survive.

**Counts below 1** give the result of 1, on each axis.

**`radius = 0`.** All vertices are at the origin and the distance is 0. The search takes vertices at
distance 0, so all merge. One vertex is left, the one in the lowest slot, and no edge or face. The
weld first splits the walls that have the survivor and another corner opposite it, and those
halves go too. There is no face to write UVs to. The slots that were used are all free afterwards,
but for the survivor's.

**Negative radius.** The sphere is turned inside out through the origin, with the corner order of
§3 unchanged. The distance is negative, and a search with a negative distance finds nothing
([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §3.1), so nothing is merged. What is left is the result of
the sweep: `(u + 1)(v + 1)` vertices, `v(u + 1) + u(v + 1)` edges and `u · v` quads. The seam is
open. Each pole is a row of `u + 1` vertices in one place, or nearly so, with an edge from each to
the next. At `u = 8`, `v = 6` that is 63 vertices, 110 edges and 48 quads. §4 gives the UVs.

**No UV layer.** `calc_uvs` changes nothing. The mesh is the same as with the flag clear.

**A mesh with elements in it.** They keep their slots and values, even where the sphere touches
them. New elements take free slots first (§8.2).

---

## 8. Equivalence and testing

Two implementations are compatible if, for the same parameters, the meshes are isomorphic by
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md), and stored alike by §8.2. Compare:

- **Counts and connections**, by §6 and §7.
- **Positions**, within a tolerance that grows with the radius and with `u`, because BMesh's errors
  do (§2.2). `3e-7 · |r| · (u + 4)` is enough without a matrix.
- **Winding and first corners**, by §3.
- **UVs**, by §4, in a comparison that reads the UV layer. Leave them out at `u = 2`.
- **Storage**, by §8.2.

### 8.1 Strong A/B cases

- A sphere with quads, such as 8 by 6, and one without, such as 6 by 2.
- Each low count of §7, and counts of 0 and less against 1.
- Radius 0, a negative radius, and two different positive ones.
- A radius below 0.0001, for the UVs.
- A radius on each side of each limit in §3.1, and a count on each side of the one for the seam.
- A matrix that moves and turns, with UVs.
- A mesh that holds other elements, with and without free slots.

### 8.2 Storage order

A new element takes the slot freed last, or the first one never used if none is free
([`../BMESH.md`](../BMESH.md) §3). `verts.out` lists the vertices by slot, and a walk over the mesh
meets every element by slot. The order follows from the passes.

**The sweep.** On a mesh without free slots, count slots from the first new one:

| Made in | Vertices | Edges | Faces |
|---|---|---|---|
| The first meridian | `P(a, 0)` at `a` | band `a` at `a` | |
| Step `s`, from 0 | `P(a, s+1)` at `(s+1)(v+1) + a` | the copy of band `a` at `v + s(2v+1) + a`, then the `v + 1` ring edges in the wall order | the `v` walls from `s · v` on, in the wall order |

If slots were free, each row takes them first, newest first. A copied meridian is then stored in
another order than its source, and the next step copies it in that order.

The ring edges of a step come in the wall order like this: each wall makes the edge at its lower
latitude if it is missing, then the one at its upper latitude. The first wall to reach a latitude
also decides the order of the stored ends. Taking the bands from south to north gives the
latitudes `v, v − 1, …, 0`.

**The merge.** No element that stays is moved. Edges that the merge makes take the slots that are
still free, then the next new ones, in the order of the edges that they replace. The slots of the
merged elements are left free. The next vertex made after the call takes the slot of the merged
vertex stored last, the one after it the slot before that, and so on. Edges do the same with the
replaced and collapsed edges, and faces with the dropped walls.

If the merge leaves no edge or no face in the whole mesh, and the pool of that kind had more than
one chunk, the pool is reset and the next elements of that kind take slots 0, 1, 2 and so on
([`../BMESH.md`](../BMESH.md) §3, *Pool reset*). On a mesh made empty and at a positive radius, this
happens to the faces at `v = 1` from 585 columns on. At 584 the next face still takes the slot of
the last wall.

**The first edge of a vertex** is the oldest one left in its disk cycle. New edges go to the end of
the cycle, and the merge removes edges without moving the others. The ring edges at a vertex come
from two different steps, so the wall order does not change which edge is first.

**What the wall order changes:**

| | Fixed | Follows the wall order |
|---|---|---|
| Vertices | position and slot of each, `verts.out`, the slots left free | |
| Edges | the slots and ends of the meridians' copies, which vertices are joined | which ring edge is in which slot, the order of its two ends, the slots of edges made by the merge, and the order of the free slots |
| Faces | the slots in use by each step, the first corner, winding and UVs of each wall, the slots left free | which wall of a step is in which of its slots |
| First edges | the first edge of each vertex, by its two ends | its slot |
| At `u = 2` | the vertices, and the edges and faces by their vertices | which of two walls stays and so its winding, first corner and slot, and the face slots left free |

With `v = 1` there is one wall in each step, and everything is fixed.

To compare two implementations, read the wall order of each step from the slots of its faces.
Then build the result in that order and compare everything. At `u = 2`, where walls are dropped,
try each order that fits the walls that are left.

**Example: 3 columns, 2 bands, radius 1, an empty mesh, each step taking the lower band first.**
`N_s`, `E_s` and `S_s` are the vertices of meridian `s`. The sweep fills vertex slots 0 to 11, edge
slots 0 to 16 and face slots 0 to 5. The merge keeps `E_0`, `S_0` and `N_1`, and makes five edges in
slots 17 to 21. `N`, `S` and `E_j` below are the survivors:

| Place | Vertex | slot | Edge | slot | Face | slot |
|---|---|---|---|---|---|---|
| 0 | `E_0` | 1 | `(E_0, S)` | 1 | `S, E_0, E_1` | 0 |
| 1 | `S` | 2 | `(N, E_1)` | 2 | `E_0, N, E_1` | 1 |
| 2 | `N` | 3 | `(E_0, E_1)` | 5 | `S, E_1, E_2` | 2 |
| 3 | `E_1` | 4 | `(E_1, E_2)` | 10 | `E_1, N, E_2` | 3 |
| 4 | `E_2` | 7 | `(N, E_0)` | 17 | `S, E_2, E_0` | 4 |
| 5 | | | `(E_1, S)` | 18 | `E_2, N, E_0` | 5 |
| 6 | | | `(N, E_2)` | 19 | | |
| 7 | | | `(E_2, S)` | 20 | | |
| 8 | | | `(E_2, E_0)` | 21 | | |

The next vertices take slots 11, 10, 9, 8, 6, 5 and 0, and then slot 12. The next edges take 16,
15, 14, 13, 12, 11, 9, 8, 7, 6, 4, 3 and 0, and then 22. The next face takes slot 6.

---

## 9. Relationship to neighbouring operators

- **[`CREATE_CONE.md`](CREATE_CONE.md)** makes two rings with the same order around the axis and the
  same outward winding. It closes an end to a point only at a radius of 0, by collapsing edges.
- **[`CREATE_CIRCLE.md`](CREATE_CIRCLE.md)** makes one ring, in the opposite direction.
- **[`CREATE_GRID.md`](CREATE_GRID.md)** also raises a count below 1 to 1.
- **[`CREATE_ICOSPHERE.md`](CREATE_ICOSPHERE.md)** makes a sphere of triangles without poles.
- **[`EXTRUDE.md`](EXTRUDE.md)** §10, **[`ROTATE.md`](ROTATE.md)** and
  **[`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md)** are the three operators that this one runs.
