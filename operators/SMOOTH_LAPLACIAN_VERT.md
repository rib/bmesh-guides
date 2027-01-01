# Laplacian Smooth Vertices

**smooth-laplacian-vert** moves vertices by solving one sparse linear system. Each
equation relates a vertex to its neighbours, with the cotangents of the facing
angles as weights, divided by the local area. The result follows the shape of the
triangles, where [`SMOOTH_VERT.md`](SMOOTH_VERT.md) takes the plain average of the edge
neighbours.

Only positions change, and the stored normals that follow from them. Every vertex,
edge, face and corner stays where it is in storage, with its data and flags, and each
face keeps its first corner. The operator has no output slot.

Two selections drive it. The `verts` slot names the **free** vertices, which can
move; the others are **locked**. The selected faces form the **region**, which
supplies the cotangents and the areas (§5).

These rules decide the result:

1. One call builds and solves one system (§3).
2. Locked vertices have equations too, and count as being at the origin (§3.2).
3. A corner triangle with almost no area pins its corner's vertex (§4.2), and a short
   rim edge pins both its ends (§6.2). A cotangent taken from a cross product of almost
   zero counts as zero (§4.1).
4. Vertices on the rim use edge lengths instead of cotangents (§6).
5. After the solve, both ends of an edge that grew or shrank too much go back to
   their input positions (§7.1).
6. `preserve_volume` rescales every free vertex about the origin (§8).

---

## 1. Parameters

| Parameter | Type | Meaning |
|---|---|---|
| `verts` | vertex list | The free vertices. A vertex that is not named never moves, but it still takes part in the system (§3.2). A vertex listed more than once still has one equation, but each copy adds to its diagonal and right side, changes its scale, and rescales it once more (§5.1). |
| `lambda_factor` | float | Smoothing strength for interior vertices, through the cotangent weights (§4). `0` takes the smoothing out of their equations. |
| `lambda_border` | float | Smoothing strength for rim vertices, through the lengths of the rim edges (§6). `0` takes the smoothing out of their equations. |
| `use_x`, `use_y`, `use_z` | bool | The axes on which results are written (§7.2). The system is always solved for all three. |
| `preserve_volume` | bool | Rescale the free vertices about the origin so that the size of the mesh's signed volume is what it was (§8). |

The factors are used as given, negative ones included. There is no repeat count. The
editor's tool repeats by calling the operator again.

On return the framework has refreshed every stored face and vertex normal of the mesh
([`BMESH.md`](../BMESH.md) §11.3).

---

## 2. The structural picture

Take one interior vertex `c` with a fan of triangles around it. One call moves `c`
toward a weighted mean of its neighbours:

[![The centre drops from height 1 to ½ above a fixed hexagonal rim. All six spokes still meet at the same vertex.](../assets/illustrations/laplacian-fan-light.webp)](../assets/illustrations/laplacian-fan-light.webp)

*Compare the centre dot with the line through `n0` and `n3`.
Here the rim is a regular hexagon of side 1 in the xy plane.
Select all six faces, free all seven vertices and set `lambda_border = 0`
to hold the rim. Enable all axes and turn off volume preservation.
Let A be the ring area at `c`, counting each triangle’s area three
times (§4.2). With `lambda_factor = 4A`, one solve halves the height
from 1 at `c` to ½ at `c'`.*

<details markdown>
<summary>Text diagram</summary>

```
   before (c is a bump above its 1-ring):

          n1 ___ n2
         /  \   /  \
       n0----c----n3        each spoke c-ni carries a weight built from
         \  /   \  /          the cotangents of the two angles that face it
          n5 ___ n4           across the two triangles sharing that spoke

   after one call (lambda_factor > 0):

          n1 ___ n2
         /  \   /  \
       n0----c'---n3        c' solved from  (I + λ L) x = x_old,
         \  /   \  /          L the area-normalised cotangent Laplacian.
          n5 ___ n4           Topology, edges, faces, attributes unchanged.
```

</details>

All seven vertices are free here. If the rim is locked instead, `c` does not see where
the rim is, and moves toward the origin (§4.7).

The operator adds no Euler operator: `ΔV = ΔE = ΔF = 0`.

---

## 3. The implicit-step model

[`SMOOTH_VERT.md`](SMOOTH_VERT.md) computes each new position directly from the old
ones. Here the new positions of all free vertices are the unknowns of one system.

### 3.1 One solve per call

If every vertex is free and has a face in the region, each vertex `i` has one equation and
the system is

```
   (I + Λ · L) x = x_old
```

`x_old` holds the input positions. `L` is the normalised Laplacian: cotangent weights in
the rows of interior vertices (§4) and length weights in those of rim vertices (§6). `Λ`
holds `lambda_factor` or `lambda_border` for each row. The coordinates `x`, `y` and `z`
are three right-hand sides of the same matrix and do not affect one another.

`L` is applied to the new positions, so this is one backward-Euler step. With positive
factors, sound triangles and every vertex free it does not overshoot, however large the
factor. Negative factors, obtuse triangles with negative weights, and locked vertices all
void that.

Each call measures the mesh afresh, builds the system once and solves it once.

### 3.2 Free and locked vertices

The unknowns are the free vertices. The equations come from free and locked vertices
alike, so there can be more equations than unknowns. The operator takes the
**least-squares** solution: the positions that make the sum of the squared errors of all
equations smallest.

Two rules cover locked vertices:

- **As a neighbour, a locked vertex is at the origin.** The solver gets the position of
  each free vertex and of no other. A term toward a locked vertex is a coefficient times
  zero, so leave it out. Nothing makes up for it on the diagonal or the right-hand side.
- **A locked vertex's own equation counts.** It has the off-diagonal terms toward its free
  neighbours, no diagonal term, and zero on the right. Neither factor is in it. Its terms
  are multiplied by the vertex's own sum of weights, where those of a free vertex in the
  region are divided by it.

The full list follows. Its rows for free vertices are for those listed once (§5.1 has the others).
`x_i` is the input position of `i`. `ring_area`, `weight_sum` and
`cot(i, j)` come from §4, `length_sum` and the edge length `L` from §6. A vertex is
**pinned** if a limit of §4.2 or §6.2 marks it, and a **rim** vertex or an **interior**
one by §6.1.

| Vertex `i` | Diagonal | Term toward `j` | Right |
|---|---|---|---|
| free, pinned | `1` | none | `x_i` |
| free, interior, has a region face | `1 + lambda_factor / (4 · ring_area[i])` | `-lambda_factor / (4 · weight_sum[i] · ring_area[i]) · cot(i, j)` | `x_i` |
| free, rim, has a region face | `1 + 2 · lambda_border` | `-2 · lambda_border / length_sum[i] / L` | `x_i` |
| free, no region face, on an unselected one-face edge | `1` | `length_sum[i] / L` | `x_i` |
| free, no region face, on no such edge | `1` | none | `x_i` |
| locked, pinned | none | none | `0` |
| locked, interior, has a region face | none | `weight_sum[i] · cot(i, j)` | `0` |
| locked, on an unselected one-face edge | none | `length_sum[i] / L` | `0` |
| any other locked vertex | none | none | `0` |

- A cotangent term goes to each `j` that shares a corner triangle with `i` (§4.3), pinned
  or not.
- A length term goes to each `j` across an unselected one-face edge from `i`, and only if `j`
  is not pinned (§6.3). `L` is the length of that edge. If all one-face edges at `i` are
  selected, `length_sum[i]` is 0 and `i` has no length terms.
- "Has a region face" is the test `ring_area[i] != 0`. A vertex on a region face whose
  corner triangles have no area at all is pinned already.
- The length equation of a vertex outside the region has neither factor in it, so
  `lambda_border = 0` does not remove it. Its terms are positive where those of a rim
  vertex in the region are negative.

**What a locked interior vertex does.** Its equation is `Σ cot(i, j) · x_j = 0` over its
free neighbours, scaled by `weight_sum[i]`. It asks for the weighted mean of those
neighbours to be at the origin, where the solver takes the vertex itself to be. Lock one
corner of the cube with corners at `±1`, free the other seven, select every face, and set
both factors to zero. At the locked corner `(1, 1, 1)`, `weight_sum` is 6 and `cot` is 2
toward each of its three edge neighbours and 0 toward the corners across the face
diagonals, so each term is 12. With `s` the sum of the three neighbours on one axis and
`s_old = 1`:

```
   x_j = x_j_old − 144 · s       s = s_old / (1 + 3 · 144) = 1/433
   (1, 1, −1)  →  (0.66744, 0.66744, −1.33256)
```

The other two neighbours move in the same way and the remaining four corners stay. A free vertex
can therefore move with both factors at zero.

**What a locked rim vertex does.** The same happens along the rim. A free rim vertex next
to a locked one on an unselected one-face edge moves even if `lambda_border` is 0. Take a lone quad with
corners `(−1, −1, 0)`, `(1, −1, 0.5)`, `(1.2, 1, 0)` and `(−1, 1.5, 0.5)`, lock the third
and set both factors to zero. The second moves to `(0.98502, −1.04977, 0.36301)` and the
fourth to `(−1.01343, 1.45539, 0.37721)`. With `lambda_border` at 0, no equation but
its own names the first corner, so it stays.

**To hold the rim and smooth the interior**, free every vertex, put every face in the region
and set `lambda_border = 0`. Each rim vertex then has the equation `x = x_old`, and being free it
is seen at its own place by the interior. Locking the rim gives another result: the
interior loses those terms and is drawn to the origin (§4.7), and the edge gate, which
also sees locked vertices at the origin, can send it back to its input (§7.1).

### 3.3 No faces — no-op

If the mesh has no faces, no position changes.

---

## 4. Cotangent weight assembly

A first pass over the corners of the region's faces adds up an area and a weight for each
vertex. A second pass over the same corners lays the off-diagonal terms.

Each corner has a **corner triangle**: the corner, the one before it and the one after it
in the face. At every corner, the area and the cotangents of its triangle go to **all three**
vertices of that triangle. A triangle face has the same corner triangle at each of its three
corners, so each of its vertices gets the face's area three times. Adding only to the
corner's own vertex gives a third of the area on a mesh of triangles, and smooths three
times as strongly.

**Precision.** Areas, cotangents, lengths, their sums, and each finished coefficient are
`f32`. Edges and faces are added in storage order and corners from the face's first. Each
coefficient is then widened. An entry of the matrix gets one term from each corner that lays
it (§4.3), and these are added in `f64`, in which the system is also solved.

An implementation must take the sums in `f32`. Where large cotangents of opposite sign cancel,
the `f32` sum can be exactly zero, which has a rule of its own (§4.4), and the `f64` sum is not.
Values next to a limit can also fall on its other side.

### 4.1 The cotangent of a corner

For a triangle `A`, `B`, `C`, the cotangent of the angle at `A` is

```rust
fn cot_at(a: Vec3, b: Vec3, c: Vec3) -> f32 {
    let (ab, ac) = (b - a, c - a);
    let doubled_area = ab.cross(ac).length();
    if doubled_area > f32::EPSILON { ab.dot(ac) / doubled_area } else { 0.0 }
}
```

The limit is `f32::EPSILON`, `2^-23` or about `1.19e-7`. It is measured against the length
of the cross product, which is twice the triangle's area. A cross product of exactly the
limit gives zero. Each of the three cotangents of a triangle makes this test with its own
cross product.

This limit lies far under the area limit of §4.2, so a triangle that fails it also pins the
corner it belongs to. What it changes is the neighbours. Put a corner `m` halfway along
the base edge `p`–`q` of a pyramid, slightly off the line. Its triangle has a large negative
cotangent at `m` and large positive ones at `p` and `q`. Above the limit they outweigh every
other triangle at `p`, and the weighted mean of `p`'s neighbours is `p` itself, so `p` stays.
At the limit and below they are zero, and `p` is smoothed by its other triangles.

### 4.2 Per-corner accumulation

```rust
const MIN_AREA: f32 = 1.0e-5;

for face in region {
    for corner in face.corners() {
        let [prev, curr, next] = corner.triangle();
        let area = (prev.co - curr.co).cross(curr.co - next.co).length() * 0.5;
        if area < MIN_AREA { pinned[curr] = true; }

        let triangle = [prev, curr, next];
        let half_cot = halved_cotangents(triangle);      // one per vertex (§4.1)
        for k in 0..3 {
            let (second, third) = ((k + 1) % 3, (k + 2) % 3);
            ring_area[triangle[k]] += area;
            weight_sum[triangle[k]] += half_cot[second] + half_cot[third];
        }
    }
}
```

Each vertex gets half the cotangents at the other two. Add those two first and the result to the
sum after, in `f32`, or the last digits differ.

The limit is `1.0e-5`, measured against the area of the corner triangle. An area of exactly
the limit is large enough. Only the corner's own vertex is pinned, not the other two. On a
triangle face all three are, since each has the same triangle at its own corner.

**The limits are absolute.** They do not follow the size of the mesh. A cube with sides of
`0.004` has corner triangles of `8e-6`, so every vertex is pinned and nothing moves. The
same cube a thousand times as large is smoothed.

A pinned vertex still collects areas and weights, and its triangles still count for the
others.

### 4.3 The off-diagonal coefficients

The weight between two vertices of a corner triangle is the halved cotangent at the third,
the angle that faces their edge. `cot(i, j)` is the sum of these over every corner triangle
that holds both `i` and `j`:

```rust
for triangle in corner_triangles(region) {
    let half_cot = halved_cotangents(triangle);
    for k in 0..3 {
        let (i, j) = (triangle[(k + 1) % 3], triangle[(k + 2) % 3]);
        for (row, column) in [(i, j), (j, i)] {
            if !pinned[row] && !is_rim(row) {
                matrix[row][column] += half_cot[k] * weight_scale[row];
            }
        }
    }
}
```

Only the **row** is tested. The column can be pinned, on the rim or locked. A term toward a
free vertex stays in the matrix, and a term toward a locked one comes to nothing (§3.2).
The row can be a locked vertex.

`j` need not share an edge with `i`. In a quad, the corner triangle at a corner also joins the
two corners beside it, across the diagonal.

### 4.4 Diagonal and normalisation

`weight_scale[i]` depends on the vertex:

| Vertex `i` | `weight_scale[i]` |
|---|---|
| free, interior, has a region face, listed once (§5.1 for more) | `-lambda_factor / (4 · weight_sum[i] · ring_area[i])` |
| locked | `weight_sum[i]` |

The halved cotangents that row `i` lays add up to `weight_sum[i]`, which divides out. So the
off-diagonal terms of a free row add up to `-lambda_factor / (4 · ring_area[i])`, the
opposite of what the diagonal adds to 1. If every neighbour is free, the row sums to 1. An
interior vertex whose faces are triangles and convex quads, all in one plane, then stays
wherever it is among its neighbours, provided that they stay. Flat faces of five or
more corners and flat concave quads do not give this in general, since their corner triangles
need not close around the vertex. If a neighbour is locked, its term is gone, the row sums to
more than 1 for a positive factor, and the vertex is drawn toward the origin.

**A weight sum of zero.** If the product `weight_sum[i] · ring_area[i]` is zero, the scale of
a free vertex is zero. The row has no off-diagonal terms left but keeps its diagonal, so

```
   x = x_old / (1 + lambda_factor / (4 · ring_area[i]))
```

In exact arithmetic the sum is positive. In each triangle a vertex gets
`(cot B + cot C) / 2 = sin A / (2 · sin B · sin C)`. In `f32` a large cotangent and its
near-opposite can cancel. In the triangle `A = (100, 0, 0)`, `B = (0, 0, 0)`,
`C = (w, w, 0)` with `w = 2^-22`, the cotangents at `B` and `C` come out as `1` and `-1`,
and `A` gets zero from it. Put two such triangles back to back, free all three vertices and set
`lambda_factor = 1e-4`. `A` goes to `(74.1001, 0, 0)`. Summed in `f64` the weights do not
cancel, and dividing by what is left gives another answer.

### 4.5 Which area and which weights

Other implementations of cotangent smoothing differ in the normalisation. This one uses:

- the sum of corner-triangle areas as added in §4.2, neither divided by three nor cut down to
  a Voronoi cell;
- halved cotangents, both in `weight_sum` and in the terms;
- a scale for each row, so the matrix is not symmetric.

### 4.6 A worked one-triangle example

Take the triangle `A = (0, 0, 0)`, `B = (1, 0, 0)`, `C = (0, 1, 0)` as the only selected face.
In a mesh that is this one triangle, `A`, `B` and `C` are all rim vertices and get the rows of
§6. To show the arithmetic of §4.2 to §4.4, this example treats `A` as if it were interior.
A real interior vertex has more triangles around it, and each adds to the same sums.

The face has three corners. At each, the corner triangle is the whole face, of area `½`, and
all three vertices get it:

```
   ring_area[A] = ring_area[B] = ring_area[C] = 3 · ½ = 3/2
```

The angle at `A` is right, so its cotangent is 0. Those at `B` and `C` are 1. At each corner, a
vertex gets half the sum of the cotangents at the other two vertices:

```
   corner at A:   A += ½ + ½     B += 0 + ½     C += 0 + ½
   corner at B:   B += ½ + 0     C += 0 + ½     A += ½ + ½
   corner at C:   C += 0 + ½     A += ½ + ½     B += ½ + 0
```

Each line starts at another vertex, so add up by the vertex named before `+=`, not down the
columns:

```
   weight_sum[A] = 1 + 1 + 1 = 3
   weight_sum[B] = ½ + ½ + ½ = 3/2
   weight_sum[C] = ½ + ½ + ½ = 3/2
```

Row `A`, with `λ = lambda_factor`:

```
   diagonal         = 1 + λ / (4 · 3/2)     = 1 + λ/6
   weight_scale[A]  = −λ / (4 · 3 · 3/2)    = −λ/18
   cot(A, B)        = 3 · ½ = 3/2           (the angle at C, once from each corner)
   cot(A, C)        = 3 · ½ = 3/2           (the angle at B)
   term toward B    = 3/2 · −λ/18           = −λ/12
   term toward C    = −λ/12
```

The two terms add up to `−λ/6` and the row to 1. If `B` is locked, the term toward it is left
out and the row sums to `1 + λ/12`.

### 4.7 A worked locked-neighbour example

Take a regular hexagon in the plane `z = 0`, centred on the origin, of area 3, cut into six triangles
by an interior vertex `c` at `(0.3, 0.2, 0)`. Free only `c`, select every face, and set
`lambda_factor = 1` and `lambda_border = 0`.

Each triangle gives `c` its area three times, so `ring_area[c] = 9`. All six neighbours are
locked, so the row of `c` keeps nothing but its diagonal. The rim vertices have length equations
(§6), but every term of those is toward another locked vertex. So

```
   (1 + 1/36) · x = x_old
   x = (0.3, 0.2, 0) · 36/37 = (0.29189, 0.19459, 0)
```

`c` moves straight toward the origin. With the rim free it stays, because the fan is flat
(§4.4).

---

## 5. The region and the free-variable split

The two selections are independent:

1. The **`verts` slot** names the free vertices.
2. The **selected faces** are the region. Their corner triangles give the cotangents and
   areas of §4. They also decide, with the one-face edges, which vertices are on the rim
   (§6.1).

The length weights of §6.2 and the volume of §8 come from the whole mesh, not from the
region.

A vertex with no region face has `ring_area = 0`. If it is free and on no unselected one-face
edge, as a vertex with only wire edges is, its equation is `x = x_old` and it stays, unless
`preserve_volume` rescales it (§8). The test for a zero area is needed for two reasons. Without
it the diagonal of a wire vertex divides by zero, and a vertex whose faces are all outside the
region gets the diagonal of a rim vertex. If the vertex is on an unselected one-face edge, its
equation has the length terms of §3.2 as well, and it can move with both factors at zero.

> Before the call, a binding has to set the selection flags of the region's faces and of the
> selected edges, which §6.2 reads, and clear those of all other faces and edges.

### 5.1 A vertex listed more than once

Nothing removes repeats from `verts`. A vertex with `n` copies is visited `n` times when the
diagonals and right sides are laid, when positions are written, and when the volume is restored.
Where the copies are in the list does not matter.

**The equation.** Each copy adds the same amounts again to the diagonal and to the right side. The
off-diagonal terms are laid only once, with a scale that depends on the number of copies. The sums
are the finished ones: `ring_area` and `weight_sum` over the region (§4.2), and `length_sum` over the
whole mesh (§6.2).

| Free vertex `i`, listed `n` times | Each copy adds to the diagonal | Each copy adds to the right side | Scale of its off-diagonal terms |
|---|---|---|---|
| interior, has a region face, not pinned | `1 + lambda_factor / (4 · ring_area[i])` | `x_i` | the `n`-th value of the `weight_scale` recurrence |
| rim, has a region face, not pinned | `1 + 2 · lambda_border` | `x_i` | the `n`-th value of the `length_scale` recurrence |
| pinned | `1` | `x_i` | none, it lays no such terms |
| no region face, not pinned | `1` | `x_i` | `length_sum[i]` for any `n` |

Each recurrence starts from the sum. The first copy applies the formula to the sum, and each further
copy applies the same formula to the scale before it:

```
   interior:   s₀ = weight_sum[i]     sₖ = −lambda_factor / (4 · (sₖ₋₁ · ring_area[i]))
   rim:        t₀ = length_sum[i]     tₖ = −(2 · lambda_border) / tₖ₋₁
```

If the product `sₖ₋₁ · ring_area[i]` is zero, `sₖ` is 0. If `tₖ₋₁` is zero, `tₖ` is 0. A scale that is
0 stays 0 for all further copies.

**Precision.** Compute the scales and the amount for the diagonal in `f32`. Take the product with
`ring_area` before the factor 4. Accumulate the diagonal and the right side in `f64`, with one addition
for each copy.

Apart from rounding, the second application undoes the first, so the scale alternates:

| Copies of `i` | `weight_scale[i]`, interior | `length_scale[i]`, rim |
|---|---|---|
| 1, 3, 5, … | `-lambda_factor / (4 · weight_sum[i] · ring_area[i])` | `-2 · lambda_border / length_sum[i]` |
| 2, 4, 6, … | `weight_sum[i]`, or 0 if `lambda_factor` is 0 | `length_sum[i]`, or 0 if `lambda_border` is 0 |

Implement the recurrence and not this table. The table leaves out the `f32` rounding of each step, and
a product that underflows to zero.

For an interior vertex whose neighbours are all free, let `a = lambda_factor / (4 · ring_area)`,
and let `m` be the weighted mean of the neighbours after the solve, with weights `cot(i, j)`:

```
   odd n:    x = (n · x_old + a · m) / (n · (1 + a))
   even n:   x = (n · x_old − weight_sum² · m) / (n · (1 + a))
```

With a positive factor, an odd count above 1 weakens the pull toward the neighbours and keeps the
full diagonal, so the vertex is drawn to the origin. An even count adds a multiple of `−m`. If `m` is
on the vertex's side of the origin, that pushes the vertex toward the origin and often past it.
However small the factor, the push stays, and only a factor of exactly 0 removes it. At a corner of a
cube of quads `weight_sum²` is 36, so such a vertex can end far from its neighbours. The gate of §7.1
then reverts it and the neighbours at the other ends of the failing edges.

**Pinned vertices and those with no region face** have no recurrence. A free vertex outside the
region on an unselected one-face edge keeps its raw length terms beside a diagonal of `n`, so the
terms count for less the more copies there are.

**With locked vertices.** If every vertex is free, the system is solved exactly, and multiplying a
whole equation by `n` changes nothing. A second copy of a pinned vertex then does nothing in the
solve. If locked vertices add equations, least squares has to spread an error (§3.2). The error of
an equation multiplied by `n` counts `n²` times, and its vertex gives way less. In the cube of §3.2,
with one corner locked and both factors zero, list the neighbour `(1, 1, −1)` twice. It goes to
`(0.88923, 0.88923, −1.11077)`, where listed once it goes to `(0.66744, 0.66744, −1.33256)`. The
other two neighbours move further than before.

**The write-back** (§7.2) gives every copy the same value, so a repeat changes nothing there.

**The rescale** (§8) multiplies each enabled coordinate by the scale once for each copy, one `f32`
product after another. A vertex listed twice is scaled by about `scale²`. This holds for pinned and
reverted vertices too. Both volumes are measured before the first product, so the
extra products do not change the scale. The repeats do change it through the solved positions. The
volume is not restored.

**Example.** Four triangles around a top vertex at `(0.01, −0.005, 0.82)`, with the rim corners at
`(±1 + 0.01, ±1 − 0.005, 0.02)`. Every vertex is free, `lambda_factor` is 60 and `lambda_border` is
0. The gate reverts nothing.

| Copies of the top | Solved position | With `preserve_volume` |
|---|---|---|
| 1 | `(0.01000, −0.00500, 0.42484)` | `(0.01245, −0.00623, 0.52896)` |
| 2 | `(−0.21711, 0.10855, −0.02938)` | `(−1.99784, 0.99892, −0.27032)` |
| 3 | `(0.00671, −0.00335, 0.41825)` | `(0.01315, −0.00657, 0.82000)` |
| 4 | `(−0.10602, 0.05301, 0.19279)` | `(−0.73063, 0.36532, 1.32858)` |

**Who can pass one.** The editor's tool fills the slot from the selection flags, and a flag holds
a vertex once. The scripting layer refuses a list that holds a vertex twice: it raises an error
before the operator runs. An element sequence is copied without that check, and the vertices of a
face (`face.verts`) come once for each corner. So a face that visits a vertex twice lists it
twice. A direct caller can pass any list.

The region and the selected edges are flags, so no face or edge can count twice. A binding that
takes lists sets the same flag again for a repeat.

---

## 6. Boundary handling

Two properties of an edge matter here:

- A **one-face edge** has exactly one face corner on it. Neither the region nor any selection
  plays a part.
- A **selected edge** carries the selection flag. It is a flag of the edge itself. Selecting
  a face through the editor sets it on the face's edges, and setting only the face's flag does
  not.

### 6.1 Which verts are boundary

A vertex is on the **rim** if

- it is on at least one one-face edge, or
- at least one of its faces is not in the region.

Any other vertex is interior. This holds for free and locked vertices. On a closed mesh the
second rule alone can put a vertex on the rim.

### 6.2 The length-weight (rim) edge set

Length weights come from every one-face edge that is not selected, in the whole mesh. An edge
whose face is outside the region counts too.

```rust
const MIN_LENGTH: f32 = 1.0e-5;

for edge in mesh.edges() {
    if !edge.has_one_face() || edge.is_selected() { continue; }
    let (a, b) = edge.ends();
    let length = (a.co - b.co).length();
    if length > MIN_LENGTH {
        inverse_length[edge] = 1.0 / length;
        length_sum[a] += inverse_length[edge];
        length_sum[b] += inverse_length[edge];
    } else {
        pinned[a] = true;
        pinned[b] = true;
    }
}
```

The limit is `1.0e-5`, measured against the edge's length. Here a value of exactly the limit
is too small, unlike in §4.2. Both ends of a short edge are pinned.

An edge that borders an unselected face but has two faces gives no length weight. A vertex can
therefore be on the rim with a `length_sum` of zero.

### 6.3 The boundary row (and the empty-`length_sum` guard)

```rust
for edge in length_weight_edges {
    let (a, b) = edge.ends();
    if !pinned[a] && !pinned[b] {
        matrix[a][b] += inverse_length[edge] * length_scale[a];
        matrix[b][a] += inverse_length[edge] * length_scale[b];
    }
}
```

Each term is the `f32` inverse of the length from §6.2 times the scale below, for free and locked vertices,
in the region or not. Dividing the scale by the length rounds differently.

Unlike a cotangent term, a length term needs **both** ends unpinned. If one is pinned, the other's
row loses the term and keeps `1 + 2 · lambda_border` on the diagonal. With a positive factor it is
drawn toward the origin. Take the face `(0, 0, 1)`, `(1, 0, 1)`, `(2, 0, 1)`, `(0, 2, 1)`, whose
second corner is straight and therefore pinned. Select the face, free all four vertices and set
`lambda_border = 0.25`. The third corner goes to `(1.34992, 0.12014, 0.74676)`. If only the row's own
vertex had to be unpinned, all four corners would stay at `z = 1`.

`length_scale[i]` depends on the vertex:

| Vertex `i` | `length_scale[i]` |
|---|---|
| free, has a region face, listed once (§5.1 for more) | `-2 · lambda_border / length_sum[i]`, or 0 if `length_sum[i]` is 0 |
| free, no region face | `length_sum[i]` |
| locked | `length_sum[i]` |

**A length sum of zero.** No edge gives such a vertex a length weight, so nothing reads its
`length_scale`. Setting it to 0 avoids a division by zero and has no other effect. The
diagonal stays, and the equation of a free vertex is `(1 + 2 · lambda_border) · x = x_old`. It is
not the identity. On a cube with one selected face, every vertex free and `lambda_border = 0.1`,
the four corners of that face move to `1 / 1.2` of their coordinates.

A row never has terms of both kinds. Rim vertices lay no cotangent terms, and a vertex on a
one-face edge is always on the rim. A rim vertex can still be a column in the row of an interior
neighbour (§4.3).

With `lambda_border = 0` the row of a free rim vertex in the region is `x = x_old`. If
every vertex is free, that holds the vertex in place, because a system with as many equations as
unknowns is solved exactly. A locked vertex adds an equation without adding an unknown. It can then
move the vertex, directly or through the equations of other free vertices, because least squares
spreads the error over all equations connected by shared vertices.

[![Selected faces surround one unselected quad with four b vertices. Only the outer edges supply length weights, and none touch a b vertex.](../assets/illustrations/laplacian-rims-light.webp)](../assets/illustrations/laplacian-rims-light.webp)

*All vertices are free and all edge selection flags are clear.
Above, ■ marks a selected face and □ the unselected face.
Below, only the heavy edges supply length weights.
Both `o` and `b` take boundary rows. Every edge at `b` has two faces,
so `length_sum` and `length_scale` are zero there. The two
unlettered dots (●) take cotangent rows.*

<details markdown>
<summary>Text diagram</summary>

```
   selected region (■) vs one unselected cell (□); the three vert classes:

       o --- o --- o --- o --- o
       |  ■  |  ■  |  ■  |  ■  |     ● interior  : all incident faces in-region and
       o --- b --- b --- ● --- o                   no 1-face edge → cotangent weights,
       |  ■  |  □  |  ■  |  ■  |                   lambda_factor
       o --- b --- b --- ● --- o     o topo-rim  : on a 1-face edge (open outer border)
       |  ■  |  ■  |  ■  |  ■  |     b region-rim: borders the unselected □ cell —
       o --- o --- o --- o --- o                   boundary by §6.1 even though all its
                                                   edges have two faces

   o (topo-rim) and b (region-rim) both take the lambda_border row; only ● takes
   the cotangent weights. The four b verts ring the □ cell and have no 1-face
   edge. Their rows have no length terms, only the diagonal 1 + 2 · lambda_border.
```

</details>

---

## 7. Post-solve validation and write-back

The solution is rounded to `f32`. Every step from here on uses the rounded values. If the system
cannot be solved, none of these steps run (§9).

### 7.1 The edge-length sanity gate

Before anything is written, each edge of the mesh is measured twice, wire edges and edges outside
the region included:

- its **input length**, from the positions in the mesh;
- its **solved length**, from the values in the solver: the solution for a free end, and the
  **origin** for a locked one.

```
   revert both ends  if  solved_length > input_length · 1.8
                     or  solved_length < input_length · 0.15
```

Both factors are `f32`, and a length of exactly the bound is kept. Both ends of such an edge keep
their input positions on every axis, even an end whose other edges are all within bounds. The solve
is not repeated without them. The gate goes by the values in the solver, whether or not an end
is pinned.

**The upper bound** mostly acts next to locked vertices. An edge from a free vertex to a locked one
has the free vertex's distance from the origin as its solved length. Far from the origin that is
more than 1.8 times the edge, and the vertex is reverted. Where the free vertices are about one
edge length from the origin, they are kept.

**The lower bound** acts where smoothing brings two free vertices together. Take a steep pair inside
a flat square:

```
   5 ───────── 4        0 = (−0.5, 0, 5)     1 = (0.5, 0, −5)
   │ ╲       ╱ │        2 = (−1, −1, 0)       3 = (1, −1, 0)
   │  0 ─── 1  │        4 = (1, 1, 0)         5 = (−1, 1, 0)
   │ ╱       ╲ │        faces  0-5-2   0-2-1   1-2-3
   2 ───────── 3               1-3-4   1-4-0   0-4-5
```

The edges 1–2 and 0–4 are not drawn. With every vertex free, `lambda_factor = 1e5` and
`lambda_border = 0`, vertices 0 and 1 are solved to within 1.15 of each other. Their edge was 10.05
long, so the ratio is 0.114 and both stay where they were. Every other edge keeps more than 0.18 of its
length. Without the lower bound the two would end at `±(0.5424, −0.1836, −0.0494)`.

### 7.2 Axis-gated write-back

Each free vertex that is neither pinned nor reverted gets the solution on the enabled axes. On the
others it keeps its input coordinate. With all three axes off no position changes.

---

## 8. Volume preservation

```rust
let before = volume() as f32;      // input positions
write_solution();                  // §7.2
let after = volume() as f32;       // new positions
if after != 0.0 {
    let scale = (before / after).powf(1.0 / 3.0);
    rescale_free_vertices(scale);  // on the enabled axes, see below
}
```

**The triangles.** `volume` covers every face of the mesh, in the region or not. Each is cut by the
**single-face form** of tessellation without the fixed-quad option
([`BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §5.5). A quad is ear-clipped
like a larger face, so a convex one is cut along 1–3, not 0–2. On a face that is not flat, another cut
encloses another volume and gives another scale. A fan from the first corner is not a substitute.

**The normals.** That form projects each face along its **stored** normal. Both measurements use the
normals that were stored when the operator was called. They are not refreshed before the first
measurement, nor between the two. If a stored normal is stale, it can change the cut, but the corners
of each triangle still follow the face's corner order. The projected positions do change between the
two, so a face can be cut differently before and after.

**The sum.**

```rust
fn volume() -> f64 {
    let mut sum = 0.0;
    for face in mesh.faces() {
        let mut part = 0.0;
        for [a, b, c] in triangles(face) { part += a.dot(b.cross(c)); }   // in f64
        sum += part * (1.0 / 6.0);
    }
    sum.abs()
}
```

The sum is in `f64`, over the faces in storage order and over the triangles of each in the order of the
tessellation, and `a` is the first corner of the triangle as the tessellation lists it. Keep that order.
Where the sum nearly cancels, the last digits are all that is left of it, and another order can give another
scale, or a zero where there was none.

The result is the **size** of the signed volume. If the sum changes its sign when the solution is
written, which an open mesh can do easily, the scale is still positive and the mesh is not turned
inside out.

**Zero volumes.** The test for zero is made on the `f32` value:

| Before | After | Result |
|---|---|---|
| any | 0 | no rescale |
| 0 | not 0 | the scale is 0: every free vertex goes to 0 on the enabled axes |

A flat mesh in a plane through the origin is in the first row, as long as the solution stays in that
plane. The second row needs parts that cancel. Take two open surfaces of triangles with the same positions and
opposite winding, and smooth only one. The volume is zero before and not after, and all free vertices
collapse to the origin.

**Volumes left over from cancelling terms.** If the terms of the sum cancel, or the solve puts the faces
in planes through the origin, the volume after it is mostly rounding. The scale follows that volume, so
it is mostly rounding too. Take two triangles about `0.01` across, with one corner locked and both factors
zero, whose shared edge the solve puts on a line through the origin. Two implementations wrote the same
positions but for the last digit of one coordinate. The volumes were `7.8e-17` and `2.0e-16`, and the
scales 1,158 and 850. Where the volume before is zero, such a difference can decide between no rescale
and a collapse to the origin.

The cut of a face can also turn on the last digit. Take a box with one side open and a pentagon among its
five faces, where the solve brings two of the pentagon's corners almost to the origin. One coordinate
differed by one unit in the last place. The pentagon, whose stored normal was zero, was then cut into
other triangles, and the volume was 1,146 where BMesh had 824.

**What is rescaled.** Every free vertex is, with no exception. Each of its coordinates on an enabled
axis is multiplied by the scale in `f32`, once for each copy of the vertex in `verts` (§5.1). Vertices
that were pinned, reverted by the gate, or are outside the region or on no face at all are scaled from
the positions they have. Locked vertices are not. The scale is about the origin and not about the mesh's
centre, so a mesh away from the origin also shifts. The volume is restored exactly only if every vertex
is free and listed once, and every axis is on.

---

## 9. Degenerate and edge cases

| Case | Result |
|---|---|
| the mesh has no faces | no position changes (§3.3) |
| `verts` is empty | no position changes, with `preserve_volume` too |
| a corner triangle under the area limit | its own vertex is pinned (§4.2) |
| an unselected one-face edge at or under the length limit | both ends are pinned (§6.2) |
| a cross product at or under the cotangent limit | that cotangent is zero (§4.1) |
| a free vertex on wire edges only, or on none | stays (§5) |
| a free vertex outside the region, on no unselected one-face edge | stays (§5) |
| a free vertex outside the region, on an unselected one-face edge | has unscaled length terms and can move (§3.2) |
| a vertex is listed more than once | its equation, its scale and its rescale change (§5.1) |
| a region face or a selected edge is listed more than once | the same as once (§5.1) |
| both factors zero | the unscaled length terms of the row above can still move the vertex whose equation they are in. The equation of a locked vertex can move the free vertices it names, and through them others that share an equation with them (§6.3) |
| a factor is negative or large | used as given; the gate catches most runaways (§7.1) |
| an edge with three faces or more | each corner triangle on it counts once, so its weight is larger |

"Stays" and "pinned" are about the solve. `preserve_volume` rescales these vertices with the rest (§8).

**A system that cannot be solved.** The solver forms the normal equations of §3.2, `Mᵀ M x = Mᵀ b`, and
factors that matrix. If a pivot is exactly zero, the operator stops: no position is written and no volume
is restored. Take a cube with one free vertex, one of its faces as the region and
`lambda_border = −0.5`. The vertex is on the rim with no one-face edge, so its diagonal is
`1 + 2 · −0.5 = 0` and it has no other term. No other equation mentions it. The mesh is left as it was.
A matrix that is only nearly singular is solved. Its result is mostly rounding, and another solver can
land somewhere else. Two inputs to avoid in a test are a `lambda_border` close to `−0.5`, and a free square
outside the region with four unselected one-face edges of length 2. Each row of that square is
`1, ½, 0, ½`, and moving its corners by `+d, −d, +d, −d` changes none of the four equations. A sliver
next to a locked vertex can do the same: its cotangents are squared in that vertex's equation (§3.2) and
again in `Mᵀ M`.

**A size where the matrix is singular.** Either outcome can occur: the operator stops, or it moves the
mesh. Take a free rectangle outside the region with four unselected one-face edges, and sides `w` and `h`
with `1/w + 1/h = 1` to within `f32` rounding. The square above is one. Where the rounded coefficients
are exactly singular, the last pivot is zero in exact arithmetic. In `f64` it is zero or a tiny number,
depending on how the earlier steps round. That changes with the order of the unknowns and with the order
in which the solver does its sums. Eliminating the same system in all 24 orders of the four corners, with
exchange of rows, gave a zero pivot in 16 of them for `1.72` by `2.3888888`. BMesh solves that one and
stops on `1.4` by `3.5000002`. Another solver can stop on other sizes, even with the same order of
unknowns.

If the system is solved, the corners can be off by `+d, −d, +d, −d` for any `d` on each axis, and the
gate of §7.1 reverts many of them. If it is not, the whole mesh stays, including parts that share no equation
with the rectangle.

**A very large unscaled term.** The factors scale the terms of a free vertex in the region that is listed
an odd number of times by its own sums, which keeps them moderate. The unscaled terms of §3.2 can be many
orders of magnitude larger than the rest of `M`, in three ways:

- **A very short rim edge**: an unselected one-face edge just over the length limit, which pins nothing. Its
  terms are unscaled in the equation of a free vertex outside the region, or of a locked one. An edge of
  length `1.1e-5` then puts entries near `1e10` in `M`, beside ones near `1`.
- **A sliver in the region at a locked interior vertex.** The row of that vertex multiplies each weight by
  the weight sum, which squares a large cotangent. Two vertices `0.0128` apart, in faces about 1,000 across,
  gave an entry near `7e14` beside ones from `1` to `30`.
- **A free vertex in the region listed an even number of times.** Unless the factor is 0, its scale is the
  raw sum (§5.1), so a sliver or a very short rim edge at it gives terms as large as those of a locked
  vertex.

In `Mᵀ M` these entries are squared. A solver that exchanges rows to put the largest entry on the diagonal,
without scaling the system first, can then lose most of its digits. BMesh's solver does this. Its result can
be far from the exact solution of its own equations, which changes the edges that the gate of §7.1 reverts.
Without row exchanges, or with the system scaled so that its diagonal is near 1, the same factorisation
stays close to the exact solution. The loss depends on the order of elimination, so many meshes with such a
term do not show it.

For the short edge, take two triangles outside the region that meet at one end of it, with every vertex free
and both factors zero. All coordinates are under 1. BMesh's solved positions are off by up to `0.58`. The
gate then reverts an edge at the shared vertex, which stays where it was. The exact solution passes the gate
there and puts that vertex within `2e-5` of the origin. In the mesh with the sliver, BMesh's solve is so far
off that the gate reverts five vertices that should move.

A large term can also make the last digit of the input count. In a mesh about `0.01` across, the equation
of a free vertex outside the region adds `97,444 · (x₀ + x₃)`, where `x₀` and `x₃` are corners that cancel.
Half a unit in the last place of the input then moves the exact solution by `2.3e-5`, 35 times the
tolerance of §10. Two implementations that were off by `2.0e-5` and `5.1e-6` are equally right.

---

## 10. Equivalence and testing

Since no element is made, removed or reordered, compare two implementations **vertex by vertex in storage
order**. No matching of elements is needed.

- **Topology and storage order** are those of the input, each face's first corner included.
- **Custom data and flags** are those of the input.
- **Positions** agree within a tolerance. The solver is free to choose. The coefficients are not: an error
  in an area, a weight, a limit or the kind of row moves vertices far outside solver rounding.
- **Stored normals** are those of the new positions. Where a face has almost no area its normal depends on
  rounding.

Compare the positions in two steps, since the rescale of `preserve_volume` enlarges any rounding before it:

1. **The write-back.** Run both implementations with `preserve_volume` off. Every position agrees within
   `1e-4` of the largest input coordinate.
2. **The rescale.** Run each again with it on. Take the implementation's own result of step 1 and work out
   the scale of §8 from the volumes of the input and of that result. The two results of one implementation
   differ on the free vertices and enabled axes by that scale, applied once for each copy of the vertex
   (§5.1), within `1e-5` of the largest coordinate of the rescaled mesh.

Locked vertices and coordinates on an axis that is off are the input's in both steps, bit for bit.

Two correct implementations can still differ by more in step 1 where the input is next to a decision: an
area, length or cross product at its limit, an edge at a bound of the gate, or a nearly singular matrix. Two
measures, both taken from one implementation with `preserve_volume` off, tell rounding from a wrong rule:

- **Precision of the weights.** Run it with the weights summed in single and in double precision. If it
  differs from itself by more than the tolerance, or takes another branch, the input does not decide the
  matter.
- **Digits lost in the solve.** Scale each column of the matrix `M` of §3.2 to unit length and take its
  condition number, the largest singular value over the smallest. Its square is that of `Mᵀ M`. Multiply the
  square by `2^-53`, and by the growth of the solution: the largest coordinate written over the largest input
  coordinate, where that is more than 1. If the product is over the tolerance, `1e-4` here, the solver's choice
  of elimination can show. A singular matrix is over it. The first measure can miss these, since both runs
  lose the same digits.

Neither measure sees the loss from a very large unscaled term (§9). The first changes only the weights, and
the second assumes a solver that loses no more than the scaled matrix makes it lose. In 40,000 random meshes,
two differed from BMesh for this reason with both measures under the tolerance. One had a short rim edge, and
a position was off by 24 times the tolerance. The other had a sliver at a locked interior vertex, and five
vertices that should move stayed. To confirm such a case, solve BMesh's equations exactly and see which side
is off.

Step 2 needs no such allowance, since it takes each implementation's own positions. The final positions of
two implementations can differ where step 1 agrees, if the volume is small beside the error it can have
(§8). To estimate that error, take for each written coordinate its `f32` rounding plus what the solve can
lose, multiply by how fast the volume changes with that coordinate, and add up the sizes.
If the error is small beside the volume, a third of their ratio is the relative error of the scale, and a
vertex listed `n` times gets `n` times that. If the error is as large as the volume, the scale can be
anything, and the volume can come out as zero in one implementation and not in the other. If the volume
before is zero, only that second case matters. The estimate does not see a face that is cut differently.
Beside a very large unscaled term (§9) a solve can lose more than this estimate.

Cases that separate the rules:

| Case | What it shows |
|---|---|
| a raised interior vertex, all free, `lambda_border = 0` | the cotangent rows (§4); a flat fan of triangles shows nothing |
| the same with the rim locked, near the origin and far from it | locked neighbours at the origin (§3.2) and in the gate (§7.1) |
| one interior vertex locked, both factors zero | the equation of a locked interior vertex (§3.2) |
| one rim vertex locked, both factors zero | the equation of a locked rim vertex (§3.2) |
| part of an open mesh outside the region, both factors zero | the unscaled length terms (§3.2) |
| an area, an edge and a cross product just above, at and below each limit | §4.1, §4.2, §6.2 |
| a mesh with sides of a few thousandths, and a large copy | absolute limits (§4.2) |
| a straight corner on the rim | both ends of a length term (§6.3) |
| `lambda_border` zero and not zero with the rim free | the rim rows (§6.3) |
| `use_x` alone and all axes | the write-back (§7.2) |
| a closed mesh of folded quads, with `preserve_volume` on and off | the volume's triangles (§8) |
| the same with a stored normal that is not current | the normals that choose them (§8) |
| an open mesh whose volume changes sign | the size of the sum (§8) |
| a vertex listed twice and three times, in the interior, on the rim, and pinned beside a locked vertex | §5.1; check that the gate does not revert the vertex |
| a vertex listed twice, with `preserve_volume` | a product for each copy (§5.1) |

For `preserve_volume`, use a shape without much symmetry. Smoothing a cube or an octahedron scales it
evenly, and the rescale then takes it straight back.

### 10.1 Canonical-form coverage note

A comparison that matches vertices by rounded position, as in
[`SMOOTH_VERT.md`](SMOOTH_VERT.md) §8.1, finds wrong positions but can fail where a value falls on
the edge between two roundings. Comparing by storage order avoids that.

---

## 11. Relationship to neighbouring operators

- [`SMOOTH_VERT.md`](SMOOTH_VERT.md) takes one explicit step toward the unweighted mean of the edge
  neighbours. It has no system, areas, rim rule or volume. Locked neighbours count at their own positions
  there.
- [`TRANSFORM.md`](TRANSFORM.md) applies one fixed map to each vertex and looks at no neighbour.
- The system needs a sparse solver for a square symmetric matrix, `Mᵀ M`. This guide gives its coefficients.
