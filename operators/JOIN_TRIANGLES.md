# Join Triangles

This document describes the **join-triangles** operation: the "take these
triangles and glue adjacent pairs back together into quads" tool. It is the
*inverse* of [`triangulate`](../BMESH_POLYGON_TRIANGULATION.md) — where
triangulate cuts an n-gon down into a fan of triangles, join-triangles walks a
set of triangles and merges manifold pairs back into four-sided faces.

At the concept level it is "for every interior edge shared by two triangles,
optionally remove that edge so the two triangles become one quad". But it is
not a blind sweep: each candidate edge is gated by a set of **delimit**
predicates (don't merge across a seam, a material boundary, a sharp edge, a
UV-island boundary, a vertex-colour boundary, or a fold sharper than a
threshold), and the surviving candidates are merged in a **greedy
best-quad-first** order so that, when two candidate merges compete for the same
triangle, the one that produces the better-shaped quad wins.

Each merge is the pairwise form of the composed face join
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face join"),
called on the two triangles flanking the chosen edge (§5.4). It builds the quad
as a new face over the pair's four outer edges and removes the shared edge and
both triangles. The quad's four corners are the two triangles' four distinct
corners.

[![The diagonal e from 0 to 2 separates t0 at upper left from t1 at lower right. After the join one new quad fills the same square without the diagonal.](../assets/illustrations/join-triangles-pair-light.webp)](../assets/illustrations/join-triangles-pair-light.webp)

*The join removes the heavy diagonal e between 0 and 2 and replaces
t0 and t1 with one new quad. Follow the same four outer edges
from 0 to 1 to 2 to 3 and back to 0 in both views.*

<details markdown>
<summary>Text diagram</summary>

```
   input: two triangles sharing interior edge {0, 2}      after the merge

        3 ___________ 2                                 3 ___________ 2
        |          ,'|                                  |             |
        |   t0   ,'  |                                  |             |
        |      ,'    |             -->                  |   quad      |
        |    ,' e    |   (e = shared edge {0,2})        |             |
        |  ,'    t1  |                                  |             |
        |,'__________|                                  |_____________|
        0            1                                  0             1

   t0 = {0, 2, 3}     t1 = {0, 1, 2}                    quad = {0, 1, 2, 3}
   e = {0, 2} (the shared diagonal)                     (the diagonal is gone)
```

</details>

The headline use is **retopology cleanup**: a mesh that was triangulated for
export, import, or boolean work is run through join-triangles to recover a
predominantly-quad surface, with the delimit gates protecting the seams,
material borders, and hard edges the artist wants kept, and the greedy
quality ordering producing well-shaped quads (squares and rectangles
preferred over slivers and parallelograms).

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | face set | (required) | The candidate faces. Only faces that are triangles (exactly three corners) participate; non-triangles in the set are ignored (§3.1). |
| `cmp_seam` | bool | `false` | Delimit gate: when set, an edge flagged as a **seam** is never merged across (§4.1). |
| `cmp_sharp` | bool | `false` | Delimit gate: when set, an edge that is **not smooth** (the sharp flag) is never merged across (§4.1). |
| `cmp_materials` | bool | `false` | Delimit gate: when set, an edge whose two triangles carry **different material indices** is never merged across (§4.1). |
| `cmp_uvs` | bool | `false` | Delimit gate: when set, an edge that is a **UV-island boundary** (per-loop UVs do not match across it) is never merged across (§4.2). |
| `cmp_vcols` | bool | `false` | Delimit gate: when set, an edge that is a **vertex-colour boundary** (per-loop colours do not match across it) is never merged across (§4.2). |
| `angle_face_threshold` | float (radians) | `π` (disabled) | Delimit gate: when below `π`, an edge whose two triangles' face normals diverge by more than this angle is never merged across — the **fold** gate (§4.3). At the default `π` the gate is disabled (no fold is too sharp). |
| `angle_shape_threshold` | float (radians) | `π` (disabled) | Delimit gate: when below `π`, an edge whose resulting quad would have a corner deviating from a right angle by more than this amount — or whose quad would be **flipped** (the two triangles of either diagonal cut face opposite ways) — is never merged across (§4.4). At the default `π` the gate is disabled (any quad shape is allowed). |
| `topology_influence` | float (0–2) | `0` | When non-zero, lets already-good quads in the neighbourhood pull their neighbouring candidate edges toward the front of the merge order, so the result flows into existing grid topology (§6). At `0` (default) the merge order is pure quad-quality (§5). |
| `deselect_joined` | bool | `false` | Output-selection control only: when set, the operator reports the **un-merged** input triangles in `faces.out` instead of the merged quads (§7). Has no effect on the resulting topology. |

The operator emits one output buffer:

- `faces.out` — by default, the set of **merged quads** produced by the
  operator (one per successful merge). When `deselect_joined` is set,
  this instead carries the input triangles that were **not** merged. The
  buffer drives BMesh's selection-flush framework; for topology comparison it
  is treated as a set ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)) and the
  canonical comparison ignores it, comparing the resulting mesh (§8).

Note what is **absent** by contrast with the dissolve family
([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md)):

- **No region walk.** Join-triangles does not partition the input into
  connected regions; it works edge-by-edge. The unit of merge is a single
  manifold edge between two triangles, never a region of three or more faces.
- **No `use_verts` post-pass.** The operator never collapses verts; every
  merge removes exactly one edge and keeps all four corner verts of the
  resulting quad. A vert that ends up as an edge-pair after a
  merge is left as-is.
- **No `min_vertices` / n-gon target.** The output faces are always quads (the
  merge of two triangles), never larger n-gons. The operator as documented here
  only ever produces quads.

---

## 2. The structural picture

The operator is a filter-then-greedy-merge pipeline over the *interior edges*
of the input triangle set. Each successful merge is one pairwise face join
(§5.4):

```
   stage 0                 stage 1                stage 2
   (input tris)            (candidate edges)      (greedy merges applied)

    a strip of triangles    the subset of          a quad-dominant mesh;
    (here, 6 in a row,      interior edges          each merged edge gone,
     paired by diagonals)   that pass every         the unmergeable / gated
                            delimit gate            edges still present

    +___+___+___+          +___+___+___+          +___+___+___+
    |\1 |\3 |\5 |          |\  |\  |\  |           |   |   |   |
    | \ | \ | \ |    -->   | \ | \ | \ |    -->    |   |   |   |
    |0 \|2 \|4 \|          |  \|  \|  \|           |   |   |   |
    +___+___+___+          +___+___+___+           +___+___+___+
    (tris 0..5: each cell   (the three diagonals    (each surviving
     split by a diagonal     are the candidate       diagonal merged;
     into a lower + upper    edges, one per cell)    cells are now quads)
     triangle)
```

For one successful merge of a triangle pair sharing edge `e`:

- **−1 edge** — the shared edge `e` is removed by the join.
- **−1 face** — the two triangles become one quad.
- **0 verts** — every corner survives; the merge never kills a vert.

For an input set in which `k` candidate edges are ultimately merged, the net
delta is **−k edges, −k faces, 0 verts**. The number `k` is *not* simply the
candidate-edge count: candidate edges compete for triangles, and once a
triangle has been consumed by one merge it is no longer a triangle, so any
*other* candidate edge that touched it is silently dropped when its turn comes
(§5.3). The greedy order (§5) decides which competing candidate wins each
contested triangle.

A triangle with no qualifying interior edge — every edge non-manifold, on the
boundary, gated out, or shared only with a non-triangle — is left untouched
(zero delta). A face that is not a triangle is never touched.

---

## 3. Candidate-edge gathering

Before any merge, the operator builds the set of **candidate edges**: edges
that *could* be merged. The gathering has three filters, applied in order.

### 3.1 Mark the input triangles

The operator iterates the input `faces` and tags every face that is a triangle
(`face_len == 3`) with an INPUT mark. Non-triangle faces in the input set are
skipped here and never tagged. This INPUT tag is the membership test the
edge filter uses next: a candidate edge must have an INPUT-tagged triangle on
*both* sides.

```rust
for f in input_faces {
    if face_len(mesh, f) == 3 {
        mark_face_input(mesh, f);
    }
}
```

### 3.2 The mergeable-edge predicate

The operator iterates **every edge of the mesh** (not just edges of the input
faces — the per-edge index is also assigned in this pass, see §6). An edge `e`
is a candidate iff **all** of:

1. `e` is **manifold** — exactly two faces on its radial cycle
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §3). A boundary
   edge (radial-1) or a non-manifold edge (radial ≥ 3) is never a candidate.
2. **Both** of `e`'s two faces are INPUT-tagged triangles. (The face-pair query
   already guarantees they are the only two faces on the radial; §3.1
   guarantees the tag means "triangle in the input set".)
3. `e` is **not a delimit edge** — it passes every enabled delimit gate (§4).

Only edges passing all three become candidates. The candidate's **join quality**
(§5.1) is computed at this point and the edge is inserted into the priority
queue keyed by that quality.

```rust
for (i, e) in iter_all_edges(mesh).enumerate() {
    set_edge_index(mesh, e, i); // used by §6 topology re-prioritisation
    if let Some((f_a, f_b)) = edge_face_pair(mesh, e) {
        if is_input_tri(mesh, f_a) && is_input_tri(mesh, f_b)
            && !is_delimit_edge(mesh, e, &delimit)
        {
            let quad = quad_corners_across(mesh, e); // §3.3
            let quality = quad_error(quad);          // §5.1 — lower is better
            queue_insert(&mut queue, e, quality);
        }
    }
}
```

### 3.3 The quad-corner reconstruction

The four corners of the quad that *would* result from merging across a
candidate edge `e` are read off the radial-edge structure directly, without
performing the merge. `e` has two loops, one on each triangle; the quad's four
corners are, in cycle order:

- one endpoint of `e`,
- the **apex** of the second triangle (the corner of `e`'s radial-opposite
  loop's *previous* loop — i.e. the triangle's third vert, not on `e`),
- the other endpoint of `e`,
- the **apex** of the first triangle (the third vert of `e`'s own loop's
  triangle, not on `e`).

```rust
// Two triangles share edge `e`. `l` is one of e's loops; `l_op` is the
// loop on the radial-opposite triangle. The quad winds:
//   e.start  ->  l_op-apex  ->  e.end  ->  l-apex
fn quad_corners_across(mesh: &Mesh, e: EdgeRef) -> [VertRef; 4] {
    let l = e.loop_a();
    let l_op = l.radial_next();
    [l.vert(), l_op.prev().vert(), l.next().vert(), l.prev().vert()]
}
```

This reconstruction is used both for the join-quality measure (§5.1) and for
the `angle_shape_threshold` gate (§4.4).

---

## 4. The delimit gates

A candidate edge is rejected (becomes a *delimit edge*) if it fails any
enabled gate. Each gate is independently switchable by its parameter; a gate
whose parameter is off (the bool gates) or at `π` (the angle gates) is skipped
entirely. A gate only reads the mesh, so the order they are checked in has no
effect on the result.

### 4.1 Flag and material gates

These three read per-element state directly and are the cheapest gates:

- **`cmp_seam`** — reject if `e` carries the seam flag.
- **`cmp_sharp`** — reject if `e` is **not** smooth (the smooth flag is
  cleared, i.e. the edge is a hard / sharp edge). Note the polarity: the gate
  fires on the *absence* of the smooth bit.
- **`cmp_materials`** — reject if the two triangles' material indices differ.

### 4.2 Customdata-island gates

These reject an edge that is a boundary between two **customdata islands** —
regions whose per-loop attribute values disagree across the edge:

- **`cmp_uvs`** — reject if the edge is **not contiguous** in any UV (`Float2`)
  loop layer. Contiguity means the per-loop UV values on the two faces' loops
  at both shared endpoints match, within the tolerance below; a mismatch (a UV
  seam) rejects the edge.
  Every UV layer is checked; one mismatched layer is enough to reject.
- **`cmp_vcols`** — the same contiguity test against the vertex-colour loop
  layers (both the byte-colour and float-colour layer kinds are consulted).

The contiguity test is the per-loop customdata comparison documented for
edge-island detection generally (cf. the UV-island reasoning in
[`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md) §3, specifically the `UV` row of the
§3 bitmask table): pair
the two flanking loops by
shared endpoint vertex, compare the layer value at each endpoint, and treat any
mismatch as an island boundary. Two values match when the sum of their squared
component differences is strictly below a fixed limit:

| Layer | Components | Limit | Largest offset in one component |
|---|---|---|---|
| UV | 2 × `f32` | `1e-5` | 0.00316 |
| float colour | 4 × `f32`, alpha included | `0.001` | 0.0316 |
| byte colour | 4 × `u8`, alpha included | `0.001`, in byte units | 0, so the bytes must be equal |

The limits are absolute. They do not scale with the size of the UV island.

### 4.3 The fold gate (`angle_face_threshold`)

When `angle_face_threshold` is below `π`, the operator precomputes its cosine
once. A candidate edge is rejected if the dot product of its two triangles'
stored face normals is strictly less than that cosine:

```rust
// The fold gate is active only when angle_face_threshold < PI; at the
// default PI it is skipped entirely (no fold is too sharp).
if angle_face_threshold < PI && dot(f_a.normal, f_b.normal) < angle_face_cos {
    return true; // delimit
}
```

Between two triangles that wind consistently across the edge, the angle between the
normals is the fold: a 90° fold is left split if the threshold is below 90°. The gate
does not correct for winding. If one triangle is wound against the other, its normal
points the other way, and the gate sees `π` minus the fold. A flat pair wound against
each other has a dot product of −1. It counts as a 180° fold and stays split at any
threshold whose cosine is above that.

### 4.4 The shape gate (`angle_shape_threshold`)

When `angle_shape_threshold` is below `π`, the operator examines the *shape* of
the quad the merge would produce (reconstructed per §3.3). The gate rejects in
two situations:

1. **Flipped quad.** The quad `v1 v2 v3 v4` (§3.3 order, so the shared edge is
   `v1 v3`) is cut along each of its diagonals. If the two triangles of either cut
   face opposite ways, the edge is rejected whatever the threshold:

   ```rust
   fn is_flipped(v1: Vec3, v2: Vec3, v3: Vec3, v4: Vec3) -> bool {
       let (a, b, c, d) = (v1 - v2, v2 - v3, v3 - v4, v4 - v1);
       a.cross(b).dot(c.cross(d)) < 0.0      // cut v1 v3: v1 v2 v3 and v3 v4 v1
           || b.cross(c).dot(d.cross(a)) < 0.0 // cut v2 v4: v2 v3 v4 and v4 v1 v2
   }
   ```

   The products are taken in 3D and `f32` on unnormalized vectors, with no
   projection onto a plane. Only a strictly negative product rejects. A cut with a
   triangle of no area gives 0, so a quad with an exactly straight corner passes.

   If one of the two source triangles has no area, the cut `v1 v3` gives 0 and the other
   cut decides. The pair passes if that triangle's apex lies between the ends of the
   shared edge or on one of them, and is rejected if it lies beyond. With the shared
   edge (0, 0)–(1, 0) and `v4` at (0, 1), a `v2` at (0.5, 0) passes and one at (2, 0) is
   rejected.

   The test rejects a quad whose edges cross. It also rejects a dart, a simple quad with
   one reflex corner. For the dart (0, 0), (2, −1), (0.5, 0), (2, 1), whose dent is at
   the third corner, the cut into the dent gives two triangles that both face up; the
   other cut gives two that face opposite ways. A dart is rejected whichever of the
   two is the shared edge. A pair folded by more than 90° is rejected too.
2. **Corner deviation.** Otherwise the edge is rejected if any corner is off a right
   angle by strictly more than `angle_shape_threshold`. The four deviations are the
   ones that §5.1 term 2 sums: `|∠(dᵢ, dᵢ₊₁) − π/2|`. A straight corner deviates by
   `π/2`, the largest value possible, and each end of an edge without length by `π/6`
   (§5.1).

The shape gate is what biases join-triangles toward rectangle-like quads when
the artist sets it: a long thin sliver (two corners near 0° and two near 180°)
deviates far from right angles at every corner and is rejected before it can be
created.

---

## 5. The greedy merge order

The candidate edges that survive every gate are merged **best-quad-first** via
a priority queue keyed on the join-quality measure (§5.1). The operator pops
the lowest-error (best) candidate, attempts the merge, and repeats until the
queue is empty.

### 5.1 The join-quality (quad-error) measure

Each candidate edge is scored by the **error** of the quad it would produce —
lower error is a better quad and is merged first. The error is the sum of three
non-negative terms, each measuring one way the quad departs from an ideal flat
rectangle. Let the quad corners be `v1, v2, v3, v4` in cycle order.

Every angle in this operator is taken between two vectors by
[`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md) §6.1's `angle_between_units`, after each
vector has gone through its `unit_or_zero`. That function measures the chord between
the two unit vectors, and an arccosine of the dot product does not give the same keys.
A zero vector has a defined angle: `π/3` to any unit vector, and 0 to another zero
vector. Below, `∠(p, q)` stands for that function, and all the arithmetic is `f32`
except where noted.

1. **Non-planarity.** Each diagonal splits the quad into two triangles. The term is
   the sum of the two fold angles over `2π`:

   ```rust
   fn unit_normal(p: Vec3, q: Vec3, r: Vec3) -> Vec3 {
       unit_or_zero((p - q).cross(q - r))
   }
   fn fold(n: Vec3, m: Vec3) -> f32 {
       let equal = (n - m).abs().max_element() <= f32::EPSILON; // 2⁻²³
       if equal { 0.0 } else { angle_between_units(n, m) }
   }
   fn planarity_term([v1, v2, v3, v4]: [Vec3; 4]) -> f32 {
       let first = fold(unit_normal(v1, v2, v3), unit_normal(v1, v3, v4));
       let second = fold(unit_normal(v2, v3, v4), unit_normal(v4, v1, v2));
       (first + second) / (2.0 * PI)
   }
   ```

   The normals are computed from the corners; the stored face normals play no part.
   They are compared after normalization, so the term does not depend on the size of
   the quad. A square folded by 90° along the shared diagonal scores 0.446 with sides
   of 0.01 or of 100000. A flat convex quad scores 0, up to rounding. In a flat dart one
   cut has opposite normals, which scores 0.5. A split with one zero-area triangle
   scores 1/6.

2. **Non-rectangularity (co-linearity).** Take the four perimeter directions
   `dᵢ = unit_or_zero(vᵢ − vᵢ₊₁)`, with `v₅ = v1`. The term is

   ```text
   ( |∠(d₁,d₂) − π/2| + |∠(d₂,d₃) − π/2| + |∠(d₃,d₄) − π/2| + |∠(d₄,d₁) − π/2| ) / 2π
   ```

   Four right angles score 0, and four corners that are each straight or folded back
   score 1. Each end of an edge without length deviates by `π/6`.

3. **Concavity (area imbalance).** The quad is triangulated both ways
   (`{v1v2v3, v1v3v4}` and `{v2v3v4, v4v1v2}`) and the unsigned areas of each
   pairing are added. The term is `1 − area_min / area_max`, or 1 if the larger sum
   is 0. A triangle's area is half the length of `(p − q) × (q − r)`. Both pairings of
   a flat convex quad add up to its area, so it scores 0, up to rounding. One pairing of a dart covers
   more than the quad: the dart of §4.4 has sums of 0.5 and 3.5, and scores 0.857.

```rust
fn quad_error(q: [Vec3; 4]) -> f32 {
    planarity_term(q) + rectangularity_term(q) + concavity_term(q)
}
```

The three terms together rank candidate merges so that **flat, rectangular,
convex** quads are produced before skewed, folded, or concave ones. This is the
operator's central quality contract: two implementations agree on the merge
*outcome* only if they agree on this ranking (§8).

### 5.2 The pop-and-merge loop

```rust
while let Some((e, popped_key)) = queue.pop_min() {
    if let Some(quad) = try_join_pair(mesh, e) { // §5.3
        if !deselect_joined {
            mark_face_out(mesh, quad);           // §7 output selection
        }
        if topology_influence != 0.0 {
            reprioritise_neighbours_of_quad(mesh, &mut queue, quad, popped_key, topology_influence); // §6.2
        }
    }
    // a failed merge is simply skipped — no retry, no error.
}
```

Each pop performs at most one merge. On success the new quad goes to the output
slot unless `deselect_joined` is set (§7), and, when `topology_influence` is
active, it re-scores its neighbours with the key it was popped with (§6.2). On
failure the candidate is dropped. §9 has the whole operator.

### 5.3 Stale candidates: a triangle already consumed

The priority queue is built once, up front. As merges proceed, a candidate
edge `e` popped later may find that one (or both) of its triangles has *already
been merged* into a quad by an earlier, higher-quality merge. The merge
primitive guards against this: before attempting the join it re-checks that
*both* faces flanking `e` are still triangles (`face_len == 3`). If either is
now a quad, the candidate is **declined** — `try_join_pair` returns `None`, the
pop is dropped, and the loop continues.

This stale-skip is the mechanism by which competing candidates resolve: when
two candidate edges share a triangle, whichever pops first (the better quad)
consumes the shared triangle, and the other candidate is declined when its turn
comes because its triangle is no longer a triangle. There is no pre-emptive
removal of the loser from the queue — it is simply skipped on pop, which is
cheaper than searching the queue to evict it.

### 5.4 The merge primitive

The merge is the pairwise form of the composed face join
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face join"),
in its deleting mode. It is called with the candidate edge's radial-entry loop
(`l` in §3.3) first and the other loop on the edge second, so the triangle
holding `l` is the join's first face. If the two triangles wind against each
other across the edge, the join reverses the second one first
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.6), and the
quad winds as the first triangle does. Dissolve-edges, dissolve-verts and
dissolve-limit call the same pairwise join in its non-deleting mode
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9 lists every
caller). Join-triangles differs in which edges it feeds the join (the gated,
quality-ordered candidates) and in requiring both faces to be triangles.

The join builds the quad as a new face over the pair's four outer edges, then
kills the shared edge, which removes both triangles. So:

- The quad is a new face, not one of the triangles reshaped. Its first loop is
  set as described in "The union's first loop and winding"
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9); §6.2
  walks the quad from it.
- On each of the quad's four edges, the radial entry moves onto the quad's new
  loop ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5).
- The quad copies the first triangle's per-face data: material index, face
  customdata, and the smooth and hidden flags (selection is not copied). Each
  corner copies the per-loop data of the source loop on the same perimeter edge
  (§8).
- The quad copies the first triangle's stored normal, and the operator's body
  never recomputes it. On `folded_two_tris(5π/6)`, whose triangle normals are
  30° apart, the quad stores the entry triangle's normal, 15° from the quad's
  own, for the rest of the run. §6.3 reads this stored normal when the quad
  re-scores its neighbours.

The operator carries the framework's normals-refresh flag
([`../BMESH.md`](../BMESH.md) §11.3). Run as the outermost operator, it returns
with every stored normal in the mesh recomputed, so the output quad stores its
own geometric normal. Run nested inside another operator, the quad keeps the
entry triangle's normal until an outer operator carrying the flag returns.

Which triangle is first depends on the edge's radial order, not on the order of
the `faces` slot. On a freshly built pair the entry loop belongs to the
triangle created second ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§6.5), whichever order the two triangles are passed in.

The kernel join-face-kill-edge
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.4) gives a
different result on the same tri-pair. The quad would be the first triangle's
handle reshaped, not a new face, and no radial entry on the four perimeter
edges would move. The two joins also differ on an edge with more than two
faces, which the kernel join refuses and the composed join builds a face
across; §3.2 item 1 keeps such edges out of the queue, so that case never
reaches the merge.

**A face already over the quad's four edges.** §3.2 tests only the edge between the
two triangles, so the quad's four sides can have other faces, and one face can be on all
four. It is then the quad's double ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.2). The
operator has it reported and does nothing with it, so the merged quad and the existing
face both stay, whichever way the existing face winds. Only the merged quad goes into
`faces.out` (§7). It has the first triangle's data as usual.

Example: the square 0-1-2-3 is cut into `[0, 1, 2]` and `[0, 2, 3]`, and a quad
`[0, 1, 2, 3]` covers it too. The merge across `{0, 2}` leaves two quads. The existing
quad need not come from the input. Cover the square with `[0, 1, 2]`, `[0, 2, 3]`,
`[0, 1, 3]` and `[1, 2, 3]`, and the merges across `{0, 2}` and `{1, 3}` each give a quad.
The second one's double is the first. Both quads stay and both go into `faces.out`.

### 5.5 The priority queue, its insertion order, and its tie-break

The merge order in §5.2 is the pop order of a **binary min-heap** keyed on the
§5.1 quad-error. Three properties of that heap are load-bearing for cross-
implementation parity, and an implementor aiming to reproduce a *tie-sensitive*
outcome (§6.4 mechanism 2) has to pin all three.

**Insertion order.** Candidates are pushed in a **single pass over the whole
mesh's edge list** — the same pass that assigns each edge its index (§3.2). The
push order is therefore the mesh's intrinsic edge-iteration order, *not* the
order of the input `faces` slot and *not* a per-face traversal of each
triangle's three edges. Concretely: edge `e₀`, edge `e₁`, … in mesh-edge order;
every `eᵢ` that survives the §3.2 filter is pushed at the moment it is visited,
keyed on `quad_error(quad_corners_across(eᵢ))`. On a freshly built mesh this
edge order coincides with **edge-creation order**, which is the one degree of
freedom a fixture controls on both back-ends.

**Comparison has no secondary key.** The heap orders strictly by quad-error:
`a` outranks `b` iff `a.error < b.error`. There is no tie-break field — no
edge index, no insertion sequence number, no element pointer — folded into the
comparison. So when two candidates carry *exactly equal* error (the congruent-
quad case of §6.4), the heap's comparison is indifferent to them and their
relative pop order is decided entirely by **where each one happens to sit in the
heap's backing array**.

**The equal-error pop order is a structural artifact, not a rule.** That array
position is a deterministic-but-opaque function of the heap's sift mechanics:
how a freshly inserted node bubbles up (a newly pushed node *overtakes* an
equal-valued ancestor, because "not strictly greater" does not stop the bubble),
and how each pop moves the last array element into the vacated root and sifts it
back down (an equal-valued child does *not* displace its parent on the way
down). The upshot is that an equal-error tie does **not** resolve to a clean,
nameable rule such as "first-inserted wins" or "lowest-index wins". It resolves
to whatever the array layout produces after the exact sequence of pushes and
pops that preceded the contested pop. Two implementations reproduce the same
equal-error winner only if they reproduce *both* the insertion order above *and*
the heap's push/pop sift mechanics — i.e. only if the second uses an array-
backed binary min-heap with the same indifferent-on-equal comparison and the
same move-last-to-root pop. A queue with any other shape (a different heap, a
balanced tree, a sorted vector, or a heap that folds in a secondary
tie-break key) will pop equal-error candidates in a different order even when fed
an identical insertion sequence.

This is the same heap as dissolve-limit's
([`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md) §5.5.3 states its conventions). There
the tie order decides which face's customdata a merged face keeps and which verts
stay. Here it can decide which
triangle is left un-merged (§6.4).

---

## 6. The `topology_influence` re-prioritisation

By default (`topology_influence == 0`) the merge order is pure quad-quality
(§5.1). When the parameter is non-zero, the operator lets **already-good quads
in the neighbourhood** lower the error of their adjacent candidate edges, so the
merge flows into existing grid-like topology even when a slightly worse-shaped
quad would have to be built to do so.

This is a heuristic refinement, not a change to the topology rules — every
merge is still a gated, manifold tri-pair face join. The mechanism:

### 6.1 Seeding from pre-existing quads

After the queue is built (§3.2), and only when `topology_influence` is non-zero
and the queue holds at least one candidate, the operator walks the input
`faces` slot once more, in slot order. Every face with four corners re-scores
its neighbourhood (§6.2) with the seed error

```text
err_q = quad_error(quad corners, from its first loop) × (2 − topology_influence × 0.99)
```

`quad_error` is the §5.1 measure. `0.99` is the same constant that caps the
multiplier in §6.3. The factor is `1.01` at influence 1, `0.515` at influence
1.5 and `0.02` at influence 2.

Below influence `1 / 0.99 ≈ 1.0101` the factor is above 1, so a pre-existing
quad seeds with an error worse than its own shape. It can then only pull a
candidate whose key is above that inflated error, because §6.3 skips a
re-score whose `err_q` exceeds the candidate's key. At influence 2 a
pre-existing quad seeds with 2% of its shape error. A quad with error 0 seeds
with 0 at every influence.

Only quads in the slot seed. A quad that borders the input triangles but was
not passed in `faces` has no effect. Seeding runs before any merge, so each key
it starts from is the §5.1 error, less any discount an earlier seed applied.

### 6.2 Re-scoring after each merge

After every successful merge (§5.2) the new quad re-scores its neighbourhood
with `err_q` equal to the key its edge was popped with. That key is the edge's
§5.1 error if nothing re-scored it, and its discounted key if something did.
The new quad's error is not recomputed from its corners. A discount therefore
carries forward: a candidate pulled down by a good quad builds a quad that
pulls its own neighbours toward the same low key.

**Neighbourhood.** A quad `Q`, seeded or freshly merged, re-scores these
edges. Walk `Q`'s four edges from its first loop. A freshly merged quad's first
loop is set by the face join that built it, whose first face is the triangle
holding the merged edge's radial-entry loop (`l` in §3.3): the quad starts at
the vertex of that triangle's first loop, or at the next loop's vertex when the
first loop lies on the merged edge
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "The union's
first loop and winding"). For each edge that is manifold with a triangle `T` on
the far side, take `T`'s other two edges in this order: the edge of the loop
before `T`'s loop on that `Q` edge, then the edge of the loop after it. Each of
those that is manifold with a triangle on its own far side is a target, and the
`Q` edge it was reached through is its **shared edge** for §6.3. One quad
yields at most eight targets, re-scored in this order, which fixes the order of
the heap updates (§5.5). A target that is not in the queue (never a candidate,
gated out, or already popped) is skipped by §6.3.

A merged quad with a double (§5.4) has at least two faces on each side. A triangle
beyond a side makes three, so that side is not manifold and nothing is re-scored
through it. Example: put a quad over the split square of
`contested_tri_beside_split_square` (§6.4). At influence 2 with `err_U = 1/150` the
aligned candidate wins without that quad and the rival wins with it.

**Compounding.** The target list is not de-duplicated. An edge between two
triangles that both touch `Q` (typical where a fan meets one of `Q`'s corners)
is reached once through each triangle and re-scored twice, each time with its
own shared edge. Every re-score, from the same quad or a later one, starts from the
edge's current key, so discounts compound. Two re-scores against the same
`err_q` with multipliers `m₁` and `m₂` leave
`err_q + (err_e − err_q)(1 − m₁)(1 − m₂)`, in either order.

### 6.3 The influence formula

A target edge with current key `err_e` is re-scored by a quad `Q` with error
`err_q` (§6.1 or §6.2) across shared edge `s`:

1. If the edge is not in the queue, or `err_q > err_e`, nothing changes. Equal
   errors also leave the key as it is.
2. `a` is the alignment of `C`, the quad the target would build, against `Q`
   across `s` (defined below). `a` lies in `[0, 1]`.
3. `m = min(topology_influence × a, 0.99)`. The cap applies to the product, not
   to the influence alone.
4. The key becomes `err_e + (err_q − err_e) × m`, which is
   `err_q + (err_e − err_q)(1 − m)`. The queue updates the edge's entry in
   place. A lower key sifts up the heap the way a fresh push does (§5.5); an
   unchanged key does not move.

At least 1% of the gap `err_e − err_q` always remains, so a re-scored key
never reaches `err_q`. At influence 2 any `a ≥ 0.495` saturates the
multiplier at `0.99`. Below saturation the discount scales linearly with both
the influence and the alignment.

**Alignment.** `a` compares the edge directions of `Q` and `C` after `C` is
unfolded into `Q`'s plane. Let `q₀ … q₃` be `Q`'s corners, listed from its
first loop, and `c₀ … c₃` be `C`'s corners in §3.3 order.

1. **Unfold.** Rotate `C` about the line through `s` by the angle that carries
   `C`'s normal onto `Q`'s normal, both measured in the plane perpendicular to
   that line. `C`'s normal is `unit_or_zero((c₀ − c₂) × (c₁ − c₃))`, and `Q`'s is its
   stored normal. Let `l` be the loop on `s` of the triangle that `C` and `Q` share
   `s` through, `o` its vertex and `e` the next loop's vertex:

   ```rust
   let axis = unit_or_zero(o - e);
   let in_plane = |n: Vec3| n - axis * n.dot(axis);
   let (to, from) = (in_plane(q_normal), in_plane(c_normal));
   let mut turn = angle_between_units(unit_or_zero(to), unit_or_zero(from));
   if from.cross(to).dot(axis) < 0.0 {
       turn = 2.0 * PI - turn;
   }
   ```

   The two corners of `C` that are the vertices `o` and `e` stay where they are,
   compared as vertices, not by position. Any other corner `c` moves to
   `o + R(c − o)`. With `x, y, z` the axis, `k = cos(turn)`, `m = sin(turn)` and
   `h = 1 − k`, `R` has the rows

   ```text
   k + h·x·x      h·x·y − z·m    h·x·z + y·m
   h·x·y + z·m    k + h·y·y      h·y·z − x·m
   h·x·z − y·m    h·y·z + x·m    k + h·z·z
   ```

   Call the unfolded corners `c′ᵢ`. Three degenerate inputs have a defined result:

   - If one of `to` and `from` is zero, the cross product is 0 and `C` turns by
     `+π/3`. That happens when `C`'s two halves cancel (its apexes lie on a parallel to
     the target edge, on one side of it) or when `Q` stores a zero normal, as a quad
     merged from a zero-area entry triangle does (§5.4).
   - If both are zero, `C` does not turn.
   - If `s` has no length, the axis is zero and `R` is `cos(turn)` times the identity.
     `C` is scaled about `o`, and its directions are reversed when the two normals are
     more than 90° apart.

   If a corner of `C` has the same position as `e` but is another vertex, it lies on
   the axis and still goes through `R`. Rounding can move it off `e` by a last bit, and
   the edge between the two then has a direction instead of the zero vector. Its angle
   can be anything, so the score of such a `C` depends on the exact steps above.
2. **Edge directions.** `q̂ᵢ = unit_or_zero(qᵢ − qᵢ₊₁)` and
   `ĉᵢ = unit_or_zero(c′ᵢ − c′ᵢ₊₁)`, indices mod 4. `∠` is §5.1's angle, in
   `[0, π]`. An edge without length takes part, with §5.1's angle for a zero vector.
3. **Score.**

   ```text
   D₀ = Σᵢ ∠(q̂ᵢ, ĉᵢ)
   D₁ = Σᵢ ∠(q̂ᵢ, ĉᵢ₊₁)
   a  = max(0, 1 − min(D₀, D₁, 4π − D₀, 4π − D₁) / π)
   ```

   The sums run over `i` from 0 to 3 in `f32`. For the two complements, each step
   adds `π − ∠` with `π` in `f64` and rounds the new sum to `f32`. The last line is
   `1 − (min / 4) / (π/4)`, with `min / 4` in `f32` and the rest in `f64`, rounded to
   `f32`.

`a` is 1 when every edge of `C` is parallel to its partner in `Q`, and 0 once
the edges are off by 45° on average.

If no edge is zero, `4π − D₀` equals `Σᵢ ∠(q̂ᵢ, −ĉᵢ)`, and likewise for `D₁`. When `C` is a
parallelogram, `−ĉᵢ = ĉᵢ₊₂`, so the four terms are the four cyclic pairings of
the two edge lists and the starting corners do not matter. For other shapes
they do: a trapezoid next to a congruent copy of itself scores 1 or 0
depending on where `Q`'s list starts. `Q`'s list starts at its first loop (for
a freshly merged quad, see §6.2) and `C`'s at §3.3's first corner.

`Q`'s normal is its stored face normal, so the mesh's face normals must be
current before the operator runs (the §4.3 fold gate reads them too). For a
freshly merged quad that is the entry triangle's normal (§5.4), so on a
non-flat quad the alignment's unfold (step 1) turns `C`'s normal onto the entry
triangle's normal, not onto the quad's geometric normal. The refresh on return
(§5.4) comes after every re-score, so it does not change this.

Values on flat, consistently wound meshes, where the unfold angle is 0:

| `Q` | `C` | `a` |
|---|---|---|
| parallelogram | same four edge directions as `Q` (the next cell of a parallelogram grid) | 1 |
| square | 60°/120° parallelogram sharing one side with `Q`, its other pair of sides 30° off `Q`'s | 2/3 |
| square | square turned 45° | 0 |

Because of step 1, a fold about the shared edge alone leaves `a` unchanged.
Only edge directions that disagree after unfolding lower `a`.

The whole re-prioritisation is an ordering heuristic. It changes which merges
happen first, and so which candidates win contested triangles (§5.3), but it
never enables a merge that a gate forbade or disables a merge a gate allowed.
With `topology_influence == 0` none of §6 runs and the order is pure §5.1
quality.

### 6.4 When the influence is observable: a flipped contested winner

Because §6 only reorders the queue, it is *unobservable* unless the reorder
actually changes the merge set — which happens only at a **contested triangle**
(§5.3) where the influence-biased order pops a different candidate first. Where
no triangle is contested, every candidate eventually merges regardless of order,
so influence changes nothing observable.

The subtlety is *what kind* of order change the influence has to cause. The
re-prioritisation can only ever *lower* a candidate's error toward a
grid-aligned neighbour quad's, never raise it (§6.3). So if two candidates that
contest the same triangle already sit at **different** §5.1 errors and the
better-shaped one is the grid-aligned one, the influence merely reinforces the
order it would have had anyway — nothing flips. The flip needs the influence to
change *which candidate pops first*, and there are two ways that can happen:

1. **A genuine error gap is overcome.** The grid-aligned candidate builds a
   measurably *worse* quad (higher §5.1 error) than its unaligned competitor;
   the §6.3 discount lowers the aligned candidate's error past the competitor's,
   so the aligned one now pops first. This is reachable only when the
   competitor's error is not already at the floor — the discount is capped short
   of fully matching the neighbour quad (§6.3), so against a *perfect-error*
   (zero-error) competitor the aligned candidate can never win no matter how
   high `topology_influence` is set. See the general note at the end of this
   section.

2. **A §5.1 tie is broken the other way.** The two contesting candidates build
   **equal-§5.1-error** quads. At `topology_influence == 0` the priority queue
   has no quality basis to separate them and no secondary tie-break key (§5.5),
   so *which* one pops first is an artifact of the heap's array layout — a
   function of the whole-mesh edge insertion order and the heap's sift mechanics
   (§5.5, §8), not of quality. Turning the influence on discounts the
   grid-continuing candidate *below* the tie, so it now pops strictly first,
   ahead of its equal-error rival. The heap layout no longer decides; the
   alignment discount does. This is the mechanism the
   `contested_tri_topology_influence` fixture exercises — see below. Note the
   parity consequence (§8): the influence-on flip is reproducible across
   implementations because §6.3 makes it geometry-determined, whereas the
   influence-off winner is *not* reproducible without also matching the queue's
   equal-key behaviour, which is the by-design iteration-order-bound case.

Either way, the candidate that pops first consumes the contested triangle `T`,
and its rival is **declined** when its turn comes because `T` is no longer a
triangle (§5.3). The two settings therefore merge a different pair across `T`,
build a different quad, and leave a **different triangle un-merged**. The
resulting meshes have the **same vertex, edge, and face counts** but different
incidence, so they are **not isomorphic**
([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)) — the cleanest observable
signature of the parameter.

#### The tie-break flip, concretely

The pinned fixture (`contested_tri_topology_influence`) is an equal-error
case — mechanism (2). One contested apex triangle has two candidate partners,
and the two quads they would build are **congruent**: same area, same
side-length multiset, same corner-angle deviations. Every term of the §5.1
quad-error measure (planarity, rectangularity, concavity) is invariant under
congruence, so the two candidates score *exactly equal* error. There is no
"better-shaped" quad here — that is the point.

- At `topology_influence == 0`, the equal-error tie is broken by the heap's
  array layout — a function of the whole-mesh edge insertion order and the
  sift mechanics, with no semantic tie-break rule behind it (§5.5, §8). Some
  candidate pops first, consumes the apex, and its rival is declined. One
  specific triangle survives un-merged — but *which* one is queue-internals-
  dependent and not pinnable across implementations that have not aligned both
  their insertion order and their equal-key sift behaviour.
- At `topology_influence == 2`, the pre-existing quad's grid-alignment discount
  (§6.3) lowers *one* of the two tied candidates — the one that continues the
  quad's grid row — strictly below the tie. It now pops ahead of its rival
  regardless of insertion order, consumes the apex, and the *other* rival is
  declined. A **different** triangle survives un-merged.

Both outcomes are **7 V / 9 E / 3 F** (one quad, one quad, one leftover
triangle); they differ only in *which* quad and *which* leftover triangle, hence
the non-isomorphism. The parameter is genuinely observable on this fixture not
because the influence picked a worse-but-aligned quad over a better one, but
because it converted an order-dependent §5.1 tie into a determinate,
alignment-driven choice — and chose the opposite candidate from the one the
tiebreak happened to pick at influence 0.

#### General note: overcoming a real error gap (mechanism 1)

Mechanism (1) flips a contested winner across a non-zero error gap. Take an
aligned candidate with §5.1 error `err_A`, re-scored once by a quad with error
`err_q` at multiplier `m` (§6.3), and an unaligned rival with key `err_U` that
nothing re-scores. The aligned candidate pops first, and wins the contested
triangle, when

```text
err_q + (err_A − err_q)(1 − m) < err_U
```

A fixture for this mechanism makes the rival merely better than the aligned
candidate, not perfect, and keeps the aligned candidate the only edge any quad
re-scores. The A/B suite has three pairs of arms on two fixtures, each pair
bracketing one quantity. Both fixtures contest an apex triangle `Ta` whose
aligned partner `Tc` touches the influencing quad and whose rival partner `Tb`
does not:

| Fixture | Influencer, `err_q` | `err_A`, `a`, influence, `m` | Flips at `err_U` | Holds at `err_U` | Brackets |
|---|---|---|---|---|---|
| `contested_tri_beside_split_square` | square merged in-run, 0 | 1/3, 2/3, 2, 0.99 | 1/150 | 1/600 | cap in `(0.98, 0.995)` |
| `contested_tri_beside_split_square` | square merged in-run, 0 | 1/3, 2/3, 1.2, 0.8 | 1/12 | 1/20 | `a` in `(0.625, 0.708)` at this pair |
| `contested_tri_beside_sheared_quad` | pre-existing 60°/120° parallelogram, `1/3 × 0.515` | 1/3, 1, 1.5, 0.99 | 0.2 | 0.15 | seed factor at influence 1.5 in `(0.444, 0.596)`, given the cap |

The rival is a right trapezoid whose two slanted corners are `φ` off a right
angle, giving `err_U = φ / 180` for `φ` in degrees. On the first two rows the
influencer is a square split by its diagonal, so it merges first with key 0,
and no pre-existing quad takes part. On the third the parallelogram is passed
in `faces`, and the aligned candidate continues its grid exactly.

---

## 7. Output selection

The operator records faces into `faces.out` according to `deselect_joined`:

- **`deselect_joined == false` (default).** Each successful merge flags its new
  quad into `faces.out`. The slot ends up holding every merged quad. A face
  that was already over the same edges (§5.4) is not in it.
- **`deselect_joined == true`.** Instead of flagging merged quads, the operator
  flags **every input triangle** into `faces.out` up front, and a triangle that
  *is* merged is not removed from the slot (its quad simply isn't added). The
  net effect, after the selection-flush framework prunes dead faces, is that the
  slot reports the triangles that survived un-merged.

This parameter affects only the reported selection, never the resulting
topology — the same merges happen either way. For A/B topology comparison the
slot is ignored (§8).

---

## 8. Equivalence and testing

Two join-triangles implementations are compatible if, for every parameter tuple
and input mesh, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **`faces.out` enumeration order** — a set; the canonical comparison ignores
  it and compares the resulting mesh topology.

- **The exact merge set.** Because candidate edges compete for triangles
  (§5.3), the set of edges actually merged depends on the **merge order**,
  which is the join-quality ranking (§5.1) plus, when active, the
  `topology_influence` re-prioritisation (§6). Two implementations agree on the
  outcome only if they reproduce the same ordering. The join-quality measure is
  a deterministic function of the quad geometry, so a faithful implementation of
  §5.1 lands the same merges; this is the operator's central parity surface.

- **Equal-error ties are heap-structure-bound, not rule-bound.** When two
  contesting candidates carry *exactly equal* §5.1 error (the congruent-quad
  case — §6.4 mechanism 2), the priority queue (§5.5) has no quality basis to
  separate them, and its comparison folds in **no secondary tie-break key**. The
  winner is therefore decided by the candidates' positions in the binary-heap
  backing array, which is a deterministic-but-opaque function of (a) the
  **insertion order** — a single whole-mesh edge-iteration pass (§5.5), i.e.
  edge-creation order on a freshly built mesh — and (b) the heap's **push/pop
  sift mechanics**. There is no nameable rule ("first-inserted wins", "lowest
  index wins") that reproduces it; an implementation matches the equal-error
  winner only by reproducing *both* (a) and (b) — an array-backed binary
  min-heap with an indifferent-on-equal comparison and a move-last-to-root pop,
  fed the same insertion sequence. The result is topologically observable,
  because the tie decides which triangle is consumed at a contested apex (§5.3),
  the two equal-error winners leave a *different* leftover triangle and the
  resulting meshes are non-isomorphic (§6.4), which
  [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md) does not tolerate. A pin of a tie-sensitive
  influence-0 case is therefore only meaningful between two implementations that
  have *deliberately* aligned both their candidate insertion order and their
  queue's equal-key sift behaviour; absent that alignment the case is expected
  to diverge and the correct treatment is to mark it (an `#[ignore]`d A/B test
  with a reason string), not to weaken the §5.1 spec. Turning `topology_influence`
  on removes the dependence entirely: the alignment discount (§6.3) breaks the
  tie deterministically by geometry (§6.4 mechanism 2), which is why the
  influence-2 arm of the contested fixture *is* cross-implementation pinnable
  while the influence-0 arm is not.

- **Sub-face customdata identity.** Each merged quad takes its customdata from
  the two source triangles (§5.4). The triangle holding the shared edge's
  radial-entry loop (`l` in §3.3) gives the per-face data. Each of the quad's
  new corners copies the per-loop data of the source loop on the same perimeter
  edge. Pinning this requires per-face and per-loop customdata on the source
  triangles and matching the merge order.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **One manifold tri-pair → one quad.** The minimal case: two triangles sharing
  one interior edge, default parameters. The shared edge is merged; the result
  is a single quad. This is the simplest meaningful pin and reduces to a single
  pairwise face join (§5.4), so the composed join on the two triangles is a
  faithful oracle for the resulting topology without invoking the full
  operator. Its first face decides the quad's per-face data, so an oracle for
  that must pass the entry triangle first or run the operator. A direct join
  leaves the copied stored normal in place, while the operator returns the
  refreshed one (§5.4), so a stored-normal oracle must run the operator.

- **A tri-strip → a row of quads.** A run of triangles forming a strip, default
  parameters: alternate interior edges merge into quads, and the competing
  candidates resolve via the greedy order. Pins §5.3 (contested triangles) and
  §5.1 (quality ordering).

- **A mixed tri + quad set → only the tri-pairs merge.** An input set
  containing both triangles and an already-quad face: the quad is ignored as
  input (§3.1 only tags triangles), and only the manifold tri-pairs among the
  triangles merge. Pins the triangle-only filter.

- **A non-coplanar tri-pair, `angle_face_threshold` bracketing.** Two triangles
  folded at a known dihedral: with `angle_face_threshold` above the fold the
  pair merges; with it below the fold the gate blocks the merge and both
  triangles survive. A "blocks" / "merges" contrast pair pins §4.3.

- **A seam / sharp / material-flagged shared edge, delimit bracketing.** A
  tri-pair whose shared edge carries a seam (or sharp, or material boundary):
  with the matching `cmp_*` flag the edge is gated out and the pair survives;
  with the flag off the pair merges. Each is a "blocks" / "contrast" pair
  pinning the §4.1 gates.

- **`topology_influence` reordering a contested merge.** A configuration where
  the pure-quality order (§5.1) and the topology-influenced order (§6) merge a
  *different* candidate for a contested triangle, producing a different final
  quad layout. Pins §6.

Because the merge set is geometry- and order-dependent, the A/B harness runs the
BMesh operator as the oracle and pins the resulting mesh, rather than asserting
hand-computed deltas for the multi-merge cases; the single tri-pair case admits
fixed-count assertions (`−1 E, −1 F, 0 V`) as a sanity backstop.

---

## 9. Implementation pseudocode

A whole-of-operator outline tying §3–§7 together:

```rust
fn join_triangles(mesh: &mut Mesh, params: JoinTrianglesParams) {
    let delimit = build_delimit_data(mesh, &params); // §4 gate config

    // §3.1 — tag input triangles.
    for f in &params.faces {
        if face_len(mesh, f) == 3 {
            mark_face_input(mesh, f);
            if params.deselect_joined {
                mark_face_out(mesh, f); // §7 — pre-flag for the deselect mode
            }
        }
    }

    // §3.2 — gather candidate edges into the priority queue.
    let mut queue = Queue::new();
    for (i, e) in iter_all_edges(mesh).enumerate() {
        set_edge_index(mesh, e, i); // §6 lookup
        match edge_face_pair(mesh, e) {
            Some((f_a, f_b))
                if is_input_tri(mesh, f_a)
                    && is_input_tri(mesh, f_b)
                    && !is_delimit_edge(mesh, e, &delimit) =>
            {
                let quad = quad_corners_across(mesh, e); // §3.3
                queue.insert(e, quad_error(quad));       // §5.1
            }
            _ => {}
        }
    }

    // §6.1 — seed influence from pre-existing quads (only if active).
    let influence = params.topology_influence;
    if influence != 0.0 && !queue.is_empty() {
        for f in &params.faces {
            if face_len(mesh, f) == 4 {
                // The corners run from the face's first loop.
                let seed_error = quad_error(face_corners(mesh, f)) * (2.0 - influence * 0.99);
                reprioritise_neighbours_of_quad(mesh, &mut queue, f, seed_error, influence);
            }
        }
    }

    // §5.2 — greedy pop-and-merge.
    while let Some((e, popped_key)) = queue.pop_min() {
        // §5.3 — decline if either side is no longer a triangle.
        if let Some(quad) = try_join_pair(mesh, e) {
            if !params.deselect_joined {
                mark_face_out(mesh, quad); // §7
            }
            if influence != 0.0 {
                // §6.2 — the new quad passes on the key it was popped with.
                reprioritise_neighbours_of_quad(mesh, &mut queue, quad, popped_key, influence);
            }
        }
    }

    // §7 — emit faces.out from the FACE_OUT-flagged set.
    emit_faces_out(mesh);
}
```

The single primitive this operator stands on:

```rust
// §5.4 — join the two triangles on either side of a manifold edge into one
// quad, removing the edge. Returns the new quad, or None when either side is
// no longer a triangle (the §5.3 stale-candidate guard).
fn try_join_pair(mesh: &mut Mesh, e: EdgeRef) -> Option<FaceRef> {
    // `e` is manifold (§3.2), so its radial cycle holds exactly two loops.
    let entry_loop = radial_entry(mesh, e);
    let other_loop = radial_partner(mesh, entry_loop);
    let entry_triangle = loop_face(mesh, entry_loop);
    let other_triangle = loop_face(mesh, other_loop);

    // §5.3: an earlier merge may already have turned either side into a quad.
    let still_a_pair = face_len(mesh, entry_triangle) == 3 && face_len(mesh, other_triangle) == 3;
    if !still_a_pair {
        return None;
    }

    // §5.4: the pairwise composed join, entry side first. It reverses the
    // other triangle if the two wind against each other, and the quad copies
    // the entry triangle's per-face data and stored normal (the stored normal
    // until the refresh on return). A double of the quad is left alone.
    composed_face_join_pair(mesh, entry_loop, other_loop)
}
```

The topology inventory:

- **The pairwise composed face join**
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face
  join"), applied once per successful merge. The merged quad's first loop,
  winding and per-face data follow from it, and so does its stored normal
  until the refresh on return (§5.4).

No SEMV, SFME, vertex collapse or vertex kill is needed, and no face is killed
except the two triangles the join removes: join-triangles only ever removes
edges by fusing faces, never splits or collapses.

---

## 10. Complexity

For an input of `F` faces with `E` mesh edges and `C` candidate edges:

- **Tagging** (§3.1): O(`F`).
- **Candidate gathering** (§3.2): O(`E`) edge visits, each with O(1) delimit
  checks and an O(1) quad-error computation, plus O(`C`) queue insertions at
  O(log `C`) each → O(`E` + `C` log `C`).
- **Greedy merges** (§5.2): O(`C`) pops at O(log `C`) each; each successful
  merge is one O(1) face join. With `topology_influence` active, each merge also
  re-scores up to a constant number (≤ 8) of neighbour candidates, each an
  O(log `C`) heap-update → still O(`C` log `C`).

Total: **O(`E` + `C` log `C`)**. The dominant cost on practical inputs is the
per-candidate quad-error computation and the heap operations; the topological
surgery is a fixed set of pointer reroutings per merge.

The persistent allocations are the candidate priority queue (one node per
candidate edge) and, when `topology_influence` is active, an edge-indexed array
mapping each edge to its queue node (so a re-score can find and update the node
in O(1) before the O(log `C`) heap fix-up).

---

## 11. Relationship to neighbouring operators

- **`triangulate`** ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md))
  is the inverse: it *adds* diagonals to cut faces into triangles;
  join-triangles *removes* diagonals to fuse triangle pairs into quads. They are
  not exact inverses on a round trip — triangulate then join-triangles need not
  reproduce the original n-gons, because join-triangles only ever builds quads
  and only merges where the gates and quality ordering lead it.

- **The dissolve family** ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md),
  [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md),
  [`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md)) shares the pairwise face join
  (§5.4); dissolve-faces calls its n-input form once per region. The
  difference is the *selection of edges to merge*: dissolve-edges
  merges every selected edge's face pair unconditionally; dissolve-limit merges
  every face pair whose dihedral is within an angle limit, in a greedy
  smallest-angle-first order; join-triangles merges only **triangle** pairs,
  gated by the delimit predicates, in a greedy best-quad-shape-first order. Of
  the three, dissolve-limit is the closest cousin — both are greedy heap-driven
  gated merges — but their cost functions differ (dissolve-limit ranks by
  dihedral angle, join-triangles by quad shape) and join-triangles restricts to
  triangles whereas dissolve-limit accepts any face pair.

- **`connect_verts_concave`** ([`CONNECT_VERTS_CONCAVE.md`](CONNECT_VERTS_CONCAVE.md))
  also pairs a triangulate over-cut with a face-join merge-back, but its merge
  condition is *convexity preservation*, not quad quality, and it triangulates
  its own input first. Join-triangles takes an already-triangulated input and
  merges by shape quality; connect-verts-concave triangulates then merges by
  convexity. Both stand on the same face join with different merge
  criteria.
