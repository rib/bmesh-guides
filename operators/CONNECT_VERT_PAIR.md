# Connect Vert Pair

This document describes **connect-vert-pair**, which joins two vertices with a cut
across the faces between them. It is the operator behind the editor's "Vertex → Connect
Vertex Path" when exactly two vertices are selected.

[`CONNECT_VERTS.md`](CONNECT_VERTS.md) draws chords between corners of one face.
Connect-vert-pair first finds a route from one vertex to the other through adjacent
faces. It splits every edge that the route crosses, which puts a vertex there, and then
gives all the vertices of the route to connect-verts, which cuts the faces. This document
covers the route and the splits.

```
   connect-verts:               connect-vert-pair:

   a*_________                   _______________________
    |\        |                 |       |       |       |
    |  \      |                 |       |       |       |
    |    \    |                 a*~~~~~~m1~~~~~~m2~~~~~~b*
    |      \  |                 |       |       |       |
    |________\|                 |_______|_______|_______|
              b*
   the chord a*–b* across       the route a* → m1 → m2 → b* across
   the one face they share      three faces, splitting two edges
```

If the two vertices are opposite corners of one face, the route is usually `{A, B}`
with no edge crossed, and the operator draws the single chord that connect-verts would.
If they are adjacent on an ordinary face, they already share a side and no chord is
drawn (§7).

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | vert set | (required) | The two vertices to connect, exactly two (§3.1). The first is *A*, where the search starts, and the second is *B*, the target. |
| `verts_exclude` | vert set | empty | Vertices that the route may not reach along an edge. It can still reach them across a face (§4.5). |
| `faces_exclude` | face set | empty | Faces that the route may not cross and that connect-verts may not split. |

The operator emits one output buffer:

- `edges.out` is the `edges.out` of the connect-verts call (§6), unchanged: the new
  chords, and every edge that was already there between two route vertices on one face
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §7). The edges are in the order the mesh
  stores them, not in route order.

There is no `check_degenerate` parameter. The connect-verts call always has it on (§6).

---

## 2. The two phases

1. **Route (§3 to §5).** Fit a plane through *A* and *B*, and search for a route from
   *A* to *B* that stays in it. Split each edge that the route crosses. The vertices of
   the route are *A*, *B*, the vertices it lands on and the new ones.
2. **Cut (§6).** Give the route vertices to connect-verts, which draws a chord across
   each face.

With `k` edges crossed and `m` chords drawn, the mesh gains:

- `k` vertices, one for each split
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1);
- `k + m` edges: each split adds one, and each chord adds one (§8.3 there), unless the
  chord adopts an edge that already joins its ends
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.2);
- `m` faces, less any duplicates that connect-verts removes (§6.3 there).

The strip drawn above has two crossings and three chords, so it gains 2 vertices, 5 edges
and 3 faces. `edges.out` has only the three chords. No existing edge joins two route
vertices there.

The route does not depend on the chords. If connect-verts drops one, the vertices that
the route put on the edges stay.

---

## 3. Setup

### 3.1 The number of vertices

If `verts` does not hold exactly two vertices, or one of them is null, nothing is cut and
`edges.out` is empty. The stored normals are still refreshed when the operator returns
([`../BMESH.md`](../BMESH.md) §11.3).

### 3.2 Arithmetic

The route depends on comparisons between nearly equal numbers. To choose BMesh's route
each time, compute as shown here: every value is `f32`, every operation rounds on its
own, a multiply and an add are never fused, and sums run left to right. `dot` adds its
products in the order `x`, `y`, `z`, and `cross` is that of
[`../BMESH.md`](../BMESH.md) §11.1. `normalize_or_zero` is the routine of §11.1.4 there:
it gives the zero vector if the squared length is at most `1e-35`. Here it also returns
the length, which is 0 in that case.

### 3.3 The cutting plane

The plane contains the segment from *A* to *B*. What is left to choose is how it turns
about the segment. It is chosen from a direction `up` that the plane also contains.

The normals read here are the stored ones, as the caller left them. The operator does
not compute them first ([`../BMESH.md`](../BMESH.md) §11.3), so a stale or zero normal is
used as it is.

```rust
struct Plane { axis: Vec3, offset: f32 }

/// `v` without its part along the unit vector `along`.
fn across(v: Vec3, along: Vec3) -> Vec3 { v - along * v.dot(along) }

fn fit_plane(mesh: &Mesh, a: VertexRef, b: VertexRef) -> Plane {
    let (d, _) = normalize_or_zero(mesh[a].position - mesh[b].position);

    // The vertex normals.
    let up_a = across(mesh[a].normal, d);
    let mut up_b = across(mesh[b].normal, d);
    if up_a.dot(up_b) < 0.0 { up_b = -up_b; }
    let (mut up, _) = normalize_or_zero(up_a + up_b);
    let (mut side, mut length) = normalize_or_zero(d.cross(up));

    // First fallback: a face at one of the ends.
    if length < 1e-8 {
        up = match best_face_direction(mesh, a, b, d) {
            Some(direction) => across(direction, d),     // not normalised
            None => Vec3::ZERO,                          // see "An undefined plane"
        };
        (side, length) = normalize_or_zero(d.cross(up));
    }

    // Last fallback: any direction at right angles to the segment.
    if length < 1e-8 {
        (up, _) = normalize_or_zero(ortho(d));           // BMESH.md §10.1.1
        (side, _) = normalize_or_zero(d.cross(up));
    }

    let volume = side.x * (d.y * up.z - d.z * up.y)
        - d.x * (side.y * up.z - side.z * up.y)
        + up.x * (side.y * d.z - side.z * d.y);
    let axis = if volume == 0.0 {
        vec3(1.0, 0.0, 0.0)                              // A and B in one place
    } else {
        d.cross(up) * (1.0 / volume)
    };
    Plane { axis, offset: axis.dot(mesh[a].position) }
}
```

`axis` is the normal of the plane. It has unit length up to rounding. It is not the same
as `side` in the last bits, so compute it as shown.

**The vertex normals.** Each normal is reduced to its part across the segment, and the two
parts are added at their reduced lengths. A normal close to the segment's direction
therefore counts for little. Do not normalise the parts first. Take a segment along `x`
and the normals `(0.8, 0.6, 0)` and `(0, 0, 1)`. The sum is `(0, 0.6, 1)`. Normalising
first would give `(0, 1, 1)`, and another plane.

If the parts point to opposite sides, *B*'s is negated, so normals that are exactly
opposite add up and do not cancel. With the normals `(0, 0.6, 0.8)` and `(0, 0, -1)`, `up`
is along `(0, 0.6, 1.8)`.

If each stored normal is zero or runs along the segment, neither has a part across it, and
the first fallback is used.

**First fallback: a face at an end.** Each face at *A* and *B* offers a direction: the
segment's own direction, projected into the face.

```rust
fn best_face_direction(mesh: &Mesh, a: VertexRef, b: VertexRef, d: Vec3) -> Option<Vec3> {
    let mut best: Option<(f32, Vec3)> = None;
    for end in [a, b] {
        for corner in fan_loops(mesh, end) {             // RADIAL_EDGE_STRUCTURE.md §6.5
            let normal = mesh[mesh[corner].face].normal; // as stored
            let (direction, length) = normalize_or_zero(across(d, normal));
            if length > 1e-8 {
                let cosine = direction.dot(d);
                if best.is_none_or(|(known, _)| cosine > known) {
                    best = Some((cosine, direction));
                }
            }
        }
    }
    best.map(|(_, direction)| direction)
}
```

The face whose plane makes the smallest angle with the segment wins, whichever end it is
at. Only a strictly higher cosine replaces the one before. Of equal faces at one end the
first in the fan is taken, and of equal faces at the two ends, *A*'s. Excluded faces
take part. A face is unusable if the segment runs along its normal, because its `length` is
then 0.

The direction of the best face is reduced to its part across the segment but not normalised.
The second test against `1e-8` is therefore on the sine of the angle between that face and
the segment. If it fails, the last fallback is used.

**Last fallback.** The best face can contain the segment. Its direction is then `d` itself,
and nothing is left across the segment. This sends the operator to the last fallback, even
if a worse face could have given a plane. A face whose stored normal is zero counts as
containing the segment. The plane then contains `ortho(d)`. For a segment along `x` that is
the direction `(0, 1, 1)`, and for one along `z` it is `(1, 1, 0)`, up to sign.

**Rounding on a slanted segment.** The fallbacks above are described as in exact arithmetic:

- a vertex normal along the segment has no part across it;
- a face is unusable if the segment runs along its normal;
- a face that contains the segment, or whose normal is zero, leads to the last fallback.

For a segment along an axis, `f32` gives the same. On a slanted segment, rounding can leave a
remainder of about `1e-8` to `1e-7` where the exact result is zero. The remainder can fall on
either side of each threshold, so only the computed `length` decides. The remainder depends on
the last bits of `d`, so a segment of another length in the same direction can go the other
way. For example:

- **Both vertex normals along the segment.** From `(0, 2, 3)` to `(0, -2, -3)` the remainder
  gives a direction, and the plane is `x = 0` whatever the faces are. From `(0, 1, 1)` to
  `(0, -1, -1)` the remainder is parallel to `d`, so `length` is 0 and the first fallback is
  used.
- **A face whose normal runs along the segment.** From `(0, 1, 1)` to `(0, -1, -1)`, with the
  normal `(0, 1, 1)` made unit length, the face is usable. Its direction rounds to `d`, and its
  cosine to 1 or the value just below it. It therefore beats a face that could have given a
  plane, and the last fallback is used.
- **Faces whose normals are zero.** From `(0, 2, 3)` to `(0, -2, -3)` the second `length` is
  `1.7e-8`. That passes the test, and the plane is `x = 0` and not that of the last fallback.

**An undefined plane.** If no face at either end is usable, BMesh's choice is undefined, and
the plane can differ from run to run. This is the case if all of these hold:

1. `d` is not zero.
2. The vertex normals give a `length` below `1e-8`.
3. The `length` in `best_face_direction` is at most `1e-8` for every face at *A* and at *B*,
   or there are no faces.
4. `d.x` or `d.y` is not zero.

There is no result to match, and the last fallback is a sound choice. If only the fourth
condition fails, the segment runs along `z`, and BMesh always takes the last fallback.

**A and B in one place.** If the squared distance between them is at most `1e-35`, `d` is
zero, every step above gives zero, and the plane is `x = A.x`. The stored normals have no
effect.

### 3.4 Sides and crossings

```rust
const TOLERANCE: f32 = 1e-4;

impl Plane {
    fn distance(&self, p: Vec3) -> f32 { self.axis.dot(p) - self.offset }

    fn contains(&self, p: Vec3) -> bool { self.distance(p).abs() <= TOLERANCE }

    /// Whether `p` and `q` are off the plane and on different sides of it.
    fn separates(&self, p: Vec3, q: Vec3) -> bool {
        let [p, q] = [self.distance(p), self.distance(q)];
        p.abs() >= TOLERANCE && q.abs() >= TOLERANCE && (p < 0.0) != (q < 0.0)
    }

    /// How far along from `p` to `q` the plane is.
    fn fraction(&self, p: Vec3, q: Vec3) -> f32 {
        let [p, q] = [self.distance(p).abs(), self.distance(q).abs()];
        p / (p + q)
    }

    fn crossing(&self, p: Vec3, q: Vec3) -> Vec3 {
        let t = self.fraction(p, q);
        p * (1.0 - t) + q * t
    }
}
```

A vertex is **on the plane** if `contains` holds, and an edge **crosses** it if `separates`
holds for its ends. A vertex exactly `1e-4` away is on the plane, and the edges at it can
also cross. An edge with an end nearer than that crosses nothing. The tolerance is a
distance. It does not scale with the mesh.

`contains` is tested for *B* as for any vertex. At coordinates in the thousands, rounding
alone can put *B* more than `1e-4` off a plane that was fitted through it. The route then
cannot end there, and nothing is cut. With *A* at `(3000, 7000, 1000)` and *B* at
`(3000.9, 7000.35, 1000.2)`, two neighbours in one quad, `edges.out` is empty, although an
edge joins them.

---

## 4. The route search

The search grows partial routes from *A* and takes up the shortest one each time.

### 4.1 States

A state is a partial route. It holds:

- the vertices it landed on and the edges it crossed, in order;
- the face or edge through which it reached the last of them, its **arrival**;
- its last point: the position of the last vertex, or the crossing point of the last edge;
- its length, the sum of the distances from point to point.

The first state holds *A*, has length 0 and has no arrival. To add a step, compute its
point, then add `(point - last_point).length()` to the length. The point on an edge is
`crossing(first, second)`, with the edge's ends in the order the edge stores them.

**Marks.** An edge or vertex is marked as soon as any state steps onto it, and *A* is marked
at the start. A marked element is ignored when steps are looked for. The mark stays even if
the state that made it leads nowhere.

The mark is tested when an element is looked at, and not again when the step is taken. Inside
a face, all sides are looked at before the first step onto a side, and all corners before the
first step onto a corner. An element is therefore stepped onto once, with one exception: one
search of a face can step onto the same element in both directions (§4.3).

### 4.2 Stepping a state

Take the shortest state from the queue (§4.4). If its last element is *B*, the search is
over and this is the route. Otherwise look for steps in the order below, and take each as
soon as it is found. Every step starts from the state as it was taken from the queue. Its last
element, last point and arrival stay the same for the whole search, even after a step has been
taken.

**From a vertex `v`:**

1. For each corner at `v` in fan order
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5), search its face
   (§4.3). Skip the face that is the arrival, and excluded faces. The search starts at this
   corner and leaves out what touches it: its two sides, the corner and its two neighbours.
   In a triangle only the one remaining side is searched.
2. For each edge at `v` in disk order, step to its other end if that vertex is on the
   plane, is not marked and is not in `verts_exclude`. Skip the arrival edge. This is how a
   route runs along an edge.

A face that visits `v` twice has two corners at `v` and is searched twice, from each. The
second search can find a farther crossing, because what the first one took is now marked.

**From an edge `e`:** for each corner on `e` in radial order from the entry, search its face
(§4.3), under the same two exceptions. The search starts at this corner and leaves out `e`
and its two ends.

The arrival is a face if the step was found inside one, and an edge in step 2. A state that
came along an edge therefore searches the faces on both sides of that edge.

### 4.3 The steps inside a face

A face can be crossed in several places, and the nearest can be a dead end. The search
keeps the nearest in each of two directions.

```rust
struct Nearest { direction: Option<Vec3>, squared: [f32; 2] } // both start at f32::MAX

impl Nearest {
    /// Which of the two directions `point` is the nearest in so far, if it is.
    fn test(&mut self, from: Vec3, point: Vec3) -> Option<usize> {
        let offset = point - from;
        let squared = offset.dot(offset);
        let Some(direction) = self.direction else {
            self.direction = Some(offset);
            self.squared[0] = squared;
            return Some(0);
        };
        let way = if offset.dot(direction) > 0.0 { 0 } else { 1 };
        (squared < self.squared[way]).then(|| {
            self.squared[way] = squared;
            way
        })
    }
}
```

`from` is the last point of the state as it was taken from the queue, whatever kind of element
it is on. It is the same for every face, for the sides and for the corners, even after a step
has been taken. With a new `Nearest` for the face:

1. Go through the sides in loop order, starting with the side after the starting corner's
   own. Ignore a side that does not cross the plane or is marked. Test the point
   `crossing(p, q)`, where `p` and `q` are the side's ends in the face's loop order.
2. Step onto the nearest side in the first direction, then onto the nearest in the other.
3. Go through the corners in loop order, starting two after the starting corner. Ignore a
   vertex that is off the plane or marked. Test its position against the **same**
   `Nearest`.
4. Step onto the nearest corner in the first direction, then onto the nearest in the other.
   A corner is stepped onto only if it beats the sides in its direction.

What follows from this:

- The first candidate that is not ignored sets the direction. It need not be the nearest.
- Marked elements are ignored before anything is compared. If the nearest side is marked,
  the next one in that direction is taken.
- On a tie the earlier one stays, and so a side beats a corner.
- Both directions can name the same element, and then both steps are taken. They make two
  states of equal length, and the second counts as a further step in §4.4. The extra state can
  change which of two equal routes is taken. It needs a face that visits the element twice:

  - A vertex has the same offset at both visits. It must be at `from`, and its first visit must
    be the first candidate of the face. That sets a direction of zero, so the second visit
    counts as the other direction. It is the nearest there unless another candidate in the same
    place came between.
  - A side can do the same. If its two visits run opposite ways, its crossing is also computed
    from each end in turn, and the two can differ in the last bits. They can then fall in
    different directions when the offset of the crossing is at about a right angle to the
    direction, even away from `from`.

  Do not test for these cases. Follow the computed offsets.
- One search can give up to four steps. If a corner is nearer than the crossing in its
  direction, both are taken.
- An offset at a right angle to the direction counts as the other direction, as does a
  point in the same place as `from`. If the first candidate has no offset, every later one
  counts as the other direction.

### 4.4 The queue

States wait in a binary min-heap in an array, ordered by length. Equal lengths are common
on symmetric meshes, and then the heap decides the route:

- **Insert.** Append the state, then swap it with its parent while the parent is strictly
  longer. A state that ties its parent stays below it.
- **Take the shortest.** Remove the root. Move the last entry of the array to the root and
  swap it down while a child is strictly shorter than it. Go to the shorter child, or to
  the left one if they are equal.

These are not the conventions of the queue in [`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md)
§5.5.1, where a new entry that ties moves up.

The order of insertion matters as well. When a state is taken and finds steps:

1. The first step extends the state itself, which is not put back yet.
2. Each further step makes a new state from the state as it was before the first step, and
   that state is inserted at once.
3. The state with the first step is inserted last.

A state that finds no step is dropped.

For example, take `A = (0, 0, 1)` and `B = (0, 0, -1)` joined by two ridges. One is `P0 P1`,
with `P0 = (1, -1, 0)` and `P1 = (1, 1, 0)`. The other is `Q0 Q1`, with `Q0 = (-1, -1, 0)` and
`Q1 = (-1, 1, 0)`. The faces are `A P0 P1`, `B P1 P0`, `A Q0 Q1` and
`B Q1 Q0`, stored in that order. The plane is `y = 0`, and both routes have the same length.
From *A* the first step is the ridge at `x = 1` and the second the one at `x = -1`. The
second is inserted first and stays above the other, so it is taken first and reaches *B*.
The cut runs over `x = -1`. With the two pairs of faces stored the other way round it runs
over `x = 1`.

### 4.5 The target and excluded vertices

*B* gets no special treatment in a step. It is stepped onto only if it is on the plane, and
in a face only if it is the nearest in its direction.

*B* is marked like any vertex, so the first state to step onto it is the only one that can.
(If it does so in both directions, §4.3, the two states have the same route.)
The route is therefore not always the shortest. Take a route over a ridge near *A* with
a long way down to *B*, 5.12 in all, and another over a ridge half-way, 4.12 in all. The
first ridge is nearer to *A*, so its state is taken first and steps onto *B*. The state over
the other ridge cannot. The search goes on until the first state is the shortest left, and
the longer route is cut.

`verts_exclude` is read only in step 2 of §4.2, along edges. Across a face, a route steps onto
an excluded vertex as onto any other and goes on from there. This holds for *B* too: if it is
excluded, it can be reached across a face but not along an edge.

If the queue runs empty, there is no route (§7).

---

## 5. Realising the route as verts

Go through the route from *B* back to *A*.

### 5.1 A vertex on the route

Nothing is made. The vertex is a route vertex.

### 5.2 An edge on the route

Split the edge ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1) from its
first stored end, which is the `tail` there. The new vertex is a route vertex. Since the walk
starts at *B*, the crossing nearest *B* is split first, and its vertex and edge are stored
first.

### 5.3 The crossing point

With `p` and `q` the edge's first and second stored ends, whichever way the route runs, the
new vertex is at

```rust
let t = plane.fraction(p, q);       // §3.4
let position = p + (q - p) * t;
```

The search used `crossing`, which rounds differently. Use this form for the vertex.

The split at `t` also blends the layers of the edge's ends and corners. In a layer whose type
does not interpolate the new vertex therefore copies `p`, unless `t` is 1 or rounds to 1,
where it copies `q`
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1).

---

## 6. The cut: delegating to connect-verts

The route vertices are *A*, *B*, every vertex the route landed on, and every new one. The
operator runs connect-verts ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)) with:

- `verts`: the route vertices, in the order the mesh stores them and not in route order. A
  new vertex that took a free slot comes at the place of that slot.
- `faces_exclude`: the caller's.
- `check_degenerate = true`, always.

The order of `verts` shows in the result. It is the order in which connect-verts
collects faces, and it cuts the face collected last first
([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §3.1). That decides which chords and new faces
are stored first. Take a row of three quads `F0`, `F1`, `F2`, and a route from vertex 0
on `F0` to vertex 7 on `F2` that crosses both shared edges. The crossing nearest vertex
7 becomes vertex 8 and the other one vertex 9. The order is 0, 7, 8, 9, which collects
`F0`, `F2`, `F1`. The chords are made as `8`–`9`, `7`–`8`, `0`–`9`.

A face that the route crosses once has two route vertices on its boundary, where the route
enters and where it leaves. Connect-verts pairs them and draws the chord
([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §4.2). A route can also cross one face several
times, and then connect-verts pairs all the route vertices on that face by its own rules. The
chords need not follow the route there.

Everything else is connect-verts' behaviour:

- **The single face-split (SFME) primitive** per chorded face
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3) — the same
  primitive connect-verts and dissolve's `use_face_split` pre-pass stand on.
- **The legality filter** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §5.2), because
  `check_degenerate` is on: a route segment whose chord fails it is dropped, as most
  chords that leave a concave face do.
- **Edge-reuse and deferred duplicate-face cleanup**
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.2/§6.3): if a route's two corners
  on a face were already joined by an interior edge, connect-verts reuses it.
- **`edges.out`** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §7), in the order the mesh stores
  the edges. A chord that took a free slot comes at the place of that slot.
- **A chord that cannot be cut** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.4).
  Connect-vert-pair does not check the sub-operator for an error. It copies
  `edges.out` and ends normally. The edges the route split stay split, the error stays
  raised, and connect-vert-pair adds none of its own.

  A call can reach this. The face `(d, t, p, d, q, s)` has `s`, `d` and `t` in line.
  The route from `s` to `t` goes by way of `d`, so all three are given to connect-verts. The
  chord from `t` to the second `d` is looked up at the first, next to `t`, and refused. Only
  the two sides are reported.

---

## 7. Edge cases

- **The two vertices share a face and are not adjacent on it.** The search steps straight
  from *A* to *B* if all of these hold:

  - the face is not excluded;
  - *B* is within the tolerance of the plane (§3.4);
  - no side or corner comes before *B* in its direction (§4.3).

  The route is then `{A, B}`, nothing is split, and the result is that of connect-verts on *A*
  and *B* with `check_degenerate` on. On a concave face a side can be nearer than *B*. The
  search then steps onto that side and goes on from there. If that does not lead to *B*,
  another route is cut, or nothing is if there is none.

- **The two verts are already adjacent (share an edge).** The route is the
  edge between them, unless *B* is excluded or rounds off the plane (§3.4, §4.5). On a
  shared face that visits each of the two once and has that edge on its boundary,
  connect-verts finds the pair adjacent and draws **no** chord
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §4.2 adjacency suppression); the
  existing edge is reported in `edges.out`. If every shared face is like that, the
  topology does not change. On a face that visits one of them twice, connect-verts also
  pairs the other with the visit it is not next to, and the two visits with each other.
  The second pair has no defined result if it is reached
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.4).

- **The same vert twice.** The route is the one vertex, and the plane does not matter. Nothing
  is cut if each face visits the vertex once. On a face that visits it twice, connect-verts
  pairs the two visits, which has no defined result
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.4).

- **No route.** The queue runs empty before *B* is taken. Nothing is split or cut, and
  `edges.out` is empty. The stored normals are still refreshed when the operator returns
  ([`../BMESH.md`](../BMESH.md) §11.3).

- **Route through an existing interior vert.** When a route vert the search
  lands on is an existing corner of two consecutive faces, no split occurs
  there (§5.1); connect-verts simply uses that corner as the shared anchor for
  both faces' chords.

- **Excluded face on the only route.** There is no route, and nothing is cut.

- **Excluded vertex on the route.** It blocks a route along an edge and not one across a face
  (§4.5).

- **Concave face.** The route can cross it several times. Connect-verts then drops each
  chord that fails the legality rule of [`CONNECT_VERTS.md`](CONNECT_VERTS.md) §5.2.

- **Curved surface.** There is one plane for the whole route, fitted at the two ends. If the
  surface bends away so that no side of a face crosses the plane, the route cannot go on
  there.

- **Wire edges.** A route can run along a wire edge whose two ends are on the plane. It
  cannot cross one, because only the sides of faces are tested for crossings. An isolated
  vertex gives no route.

---

## 8. Implementation pseudocode

```rust
fn connect_vert_pair(mesh: &mut Mesh, params: ConnectVertPairParams) -> EdgesOut {
    // §3.1
    let &[Some(a), Some(b)] = &params.verts[..] else {
        return EdgesOut::empty();
    };
    let plane = fit_plane(mesh, a, b); // §3.3

    // §4
    let mut marked = MarkedElements::with(a);
    let mut queue = RouteQueue::new(); // §4.4
    queue.insert(State::start(a, mesh[a].position));
    let route = loop {
        let Some(state) = queue.take_shortest() else {
            return EdgesOut::empty(); // no route
        };
        if state.last_element() == Element::Vertex(b) {
            break state;
        }
        let mut first = None;
        // §4.2 and §4.3. Each step adds its element to `marked`. The mark is tested when a
        // candidate is looked at, and not again when its step is taken (§4.1).
        for_each_step(mesh, &plane, &params, &state, &mut marked, |element, arrival| {
            let next = state.with_step(mesh, &plane, element, arrival); // §4.1
            if first.is_none() {
                first = Some(next);
            } else {
                queue.insert(next);
            }
        });
        if let Some(next) = first {
            queue.insert(next);
        }
    };

    // §5
    let mut route_verts = VertSet::from([a, b]);
    for element in route.elements_from_last_to_first() {
        match element {
            Element::Vertex(v) => route_verts.insert(v),
            Element::Edge(e) => {
                let [p, q] = mesh[e].verts;
                let t = plane.fraction(mesh[p].position, mesh[q].position);
                route_verts.insert(split_edge_at(mesh, e, p, t)); // §5.3
            }
        };
    }

    // §6
    connect_verts(mesh, ConnectVertsParams {
        verts: route_verts.in_storage_order(mesh), // not route order (§6)
        faces_exclude: params.faces_exclude.clone(),
        check_degenerate: true,
    })
}
```

The only topology change outside connect-verts is the edge split
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1), once for each edge
crossed.

---

## 9. Complexity

Let the route pass across faces `R` times and cross `C` edges. A face that it crosses several
times counts once for each pass, so `C ≤ R`. Let the strip the search explores have `E` edges
and `V` verts within the cutting plane's reach.

- **Route search (§4):** marking each element once (§4.1) bounds the total work at
  O(`E + V`) element visits; the heap operations add a log factor, giving
  O((`E + V`) log(`E + V`)) worst case. In practice the frontier stays small —
  the plane restriction prunes most of the mesh — so it behaves like a thin
  corridor walk.
- **Route realisation (§5):** O(`C`) edge splits, each O(1) plus the per-loop
  customdata transfer the split performs.
- **Cut (§6):** the connect-verts sub-pass over at most `R` candidate faces, with
  two anchors for each pass — O(`R`) face-splits plus connect-verts' per-face pairing /
  legality cost ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §10).

Total: dominated by the route search on a large mesh (the corridor walk) and by
the per-loop customdata transfer of the `C` splits + `R` chords on a face
carrying UVs / colours.

---

## 10. Equivalence and testing

Two implementations agree if their meshes are isomorphic by
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) after the same call. That needs the same
route: the same plane (§3.3), the same steps (§4.2, §4.3), and the same order among equal
lengths (§4.4). On a symmetric mesh another order cuts other faces. Both cuts are valid, but
the meshes differ.

With the arithmetic of §3.2 more can be compared: the bits of each new position, the slot and
storage order of every element, the blended layers, and `edges.out` as a list. This is what
the random search in the compat suite does, against a model written from §3 to §5. It leaves
out the calls whose plane is undefined (§3.3).

Inputs that tell a wrong rule from the right one:

- two triangles that meet in a ridge over the segment: the cut passes the ridge where the
  plane does, so its place shows `up` (§3.3);
- a slanted segment with the normals along it, and one whose faces have no normal (§3.3);
- two equal routes, with the faces stored in either order (§4.4);
- a face that the plane crosses on both sides of the last point, and twice on one side, with
  the nearest side already marked or not (§4.3);
- two equal routes, and a face at *A* that visits twice another vertex in the place of *A*, or
  a side that crosses the plane there (§4.3);
- a vertex exactly `1e-4` from the plane, and one farther off (§3.4);
- an excluded vertex on the plane, reached along an edge or across a face (§4.5);
- a route over a ridge near *A* that is longer than another one (§4.5).

---

## 11. Relationship to neighbouring operators

- **`connect_verts`** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)) is the operator
  connect-vert-pair *delegates the actual cut to* (§6). Connect-verts is the
  per-face, multi-vert, "draw chords between selected corners of one shared
  face" form; connect-vert-pair is the two-endpoint, path-finding form that
  *creates the verts* making the route a connect-verts problem and then calls
  it. When the two input verts are corners of one face, the result is usually
  the single connect-verts chord (§7). The two share the **face-split
  (SFME)** primitive and connect-verts'
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)) entire §4–§6 cutting machinery.

- **`bisect_plane`** ([`BISECT_PLANE.md`](BISECT_PLANE.md)) is the other
  plane-driven cutter: it slices the *whole mesh* by an explicit caller-given
  plane, cutting every straddling edge and splitting every straddling face.
  Connect-vert-pair is the *targeted* counterpart — the plane is *fitted* to
  two chosen endpoints (§3.3) and only one in-plane *route* between
  them is cut, not the whole intersection. Both split straddling edges at the
  plane-crossing point and both split the faces along the seam; bisect-plane
  does it globally and unconditionally, connect-vert-pair does it along a single
  searched corridor. They share the edge-split-at-crossing primitive
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1) and the
  signed-plane side test.

- **`connect_verts_concave` / `connect_verts_nonplanar`** are the sibling
  *face-set-driven* forms (split concave / non-planar faces along an
  automatically chosen diagonal). They share the connect-verts family name and
  the goal of adding interior face edges, but — unlike connect-vert-pair — they
  do **not** drive connect-verts' cutting machinery. `connect_verts_concave`
  ([`CONNECT_VERTS_CONCAVE.md`](CONNECT_VERTS_CONCAVE.md)) instead **fully
  triangulates** each concave face and then **merges the surplus triangles back**
  with the Join-Face-Kill-Edge Euler operator wherever convexity is preserved
  (triangulate + JFKE). `connect_verts_nonplanar` is the non-planar counterpart
  and is not yet documented.
