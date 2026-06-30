# Laplacian Smooth Vertices

This document describes the **smooth-laplacian-vert** operation: BMesh's
"Laplacian Smooth" relaxation tool. Where the plain
[`SMOOTH_VERT.md`](SMOOTH_VERT.md) tool moves each vert toward the *unweighted*
average of its edge-neighbours in one explicit step, smooth-laplacian relaxes
the named verts by **solving a sparse linear system** whose coefficients are the
**cotangent weights** of the surrounding triangles, normalised by local area.
The result is the curvature-aware relaxation classical differential-geometry
texts call *Laplacian smoothing*: it preserves shape features far better than
the uniform average because the weights respond to the mesh's actual geometry.

Like [`SMOOTH_VERT.md`](SMOOTH_VERT.md) and [`TRANSFORM.md`](TRANSFORM.md), this
is a **position-only** operator: it changes **no topology** and **no attribute
other than position** (and the cached normals position feeds). It adds **no
Euler operator** of its own — `ΔV = ΔE = ΔF = 0`. The single "output" is the
mutated mesh; there is no output slot (§1).

Everything subtle about it — and everything where a parity implementation can
diverge — lives in five places:

1. **The implicit-step model.** One operator call assembles and solves **one**
   linear system (a single backward-Euler smoothing step), not an explicit
   gradient step and not an internal iteration loop. The "repeat count" of the
   UI tool is the caller looping the operator. Covered in §3.
2. **The cotangent weight assembly.** How the per-corner cotangents are summed
   into per-vertex weights and a per-vertex 1-ring area, and how those become
   the matrix coefficients. This is the parity battleground and is covered in
   §4.
3. **The region and free-variable split.** Two independent selections drive the
   operator: the `verts` slot (which verts are *free* to move) and the face
   `SELECT` flags (which faces form the *smoothing region*). Covered in §5.
4. **Boundary handling.** Verts on the rim of the region — topological boundary
   or adjacent to an unselected face — are relaxed with a *different*, uniform
   edge-length weighting governed by `lambda_border`, not the cotangent weights.
   Covered in §6.
5. **The post-solve validation and volume restore.** An edge-length sanity gate
   rejects blown-up verts, the `use_*` axis flags gate write-back, and
   `preserve_volume` rescales the result to restore the pre-smooth volume.
   Covered in §7 and §8.

A clear statement of what is **numerically determined** (the smoothed positions,
pinned by an A/B comparison at tolerance) versus what is an artifact of the
solver or assembly order is in §10.

---

## 1. Parameters

| Parameter | Type | Meaning |
|---|---|---|
| `verts` | vertex set | The vertices that are **free to move**. Every other vertex of the mesh is pinned at its current position and acts as a fixed boundary condition for the solve (§5). The set carries no closure: a vert not named here never moves, even if it is a neighbour of a free vert. |
| `lambda_factor` | float | The smoothing strength (the classical λ) for **interior** verts, applied through the cotangent-weighted Laplacian. Larger values relax more aggressively per call. `0` makes the interior system the identity (every interior vert stays put — §3.2 / §9). Also written *lambda* / *factor* in the UI. |
| `lambda_border` | float | The smoothing strength for **boundary** verts (§6), applied through a uniform edge-length-weighted Laplacian over the rim edges rather than the cotangent weights. `0` pins the boundary verts. Decoupling it from `lambda_factor` lets the caller relax the interior while holding (or differently relaxing) the rim. |
| `use_x` / `use_y` / `use_z` | bool | Per-world-axis write-back gate. The full 3-D solution is always computed; a coordinate is written back into the live position only for an enabled axis, exactly like [`SMOOTH_VERT.md`](SMOOTH_VERT.md) §5. With all three clear the operator is a position no-op. |
| `preserve_volume` | bool | When set, the mesh's signed volume is measured before and after the solve, and the smoothed verts are uniformly rescaled (about the origin, on the enabled axes) to restore the original volume (§8). Counteracts the characteristic shrinkage of Laplacian smoothing. |

The operator emits **no output slot**. It mutates the named verts' positions in
place. It carries the framework's **normals-recalc** behaviour: after the solve,
the affected faces' and verts' cached normals are recomputed from the new
positions (the same `NORMALS_CALC` behaviour [`TRANSFORM.md`](TRANSFORM.md) §5.1
describes).

There is **no `repeat` / iteration-count slot.** One call performs one solve
(§3).

---

## 2. The structural picture

Smooth-laplacian moves verts and nothing else. Take a single interior vert `c`
of a triangulated surface with a fan of incident triangles. One call relaxes `c`
toward a position determined by its neighbours **weighted by the cotangents of
the angles opposite the spokes** — flat, well-shaped neighbourhoods barely move;
sharply-curved ones move more, and along the local mean-curvature direction:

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

The element counts are **invariant**: every vert/edge/face/loop and every
incidence is exactly as it was. The neighbours `n0..n5` (if not themselves in
the free set) do not move, but their positions feed the system. The only
observable change is the position layer (and the cached normals derived from
it). This makes the equivalence contract (§10) a **position comparison on a fixed
combinatorial mesh**, like [`TRANSFORM.md`](TRANSFORM.md) §8 and
[`SMOOTH_VERT.md`](SMOOTH_VERT.md) §8 — never an isomorphism-up-to-relabelling
search.

`ΔV = ΔE = ΔF = 0`. Smooth-laplacian adds **no Euler operator** of any kind.

---

## 3. The implicit-step model

This is the first place smooth-laplacian departs sharply from
[`SMOOTH_VERT.md`](SMOOTH_VERT.md). Smooth-vert is an **explicit** step: each
target is a closed-form lerp toward a local average, computed against a snapshot
and applied. Smooth-laplacian is **implicit**: it forms a global linear system
coupling all free verts and solves it.

### 3.1 One solve per call

For a system that assigns each free vert `i` a 3-D unknown `x_i`, the operator
builds and solves

```
   (I + λ · L̃) x = x_old
```

where `x_old` is the stack of current free-vert positions, `L̃` is the
area-and-weight-normalised cotangent Laplacian of the region (§4), and `λ` is
`lambda_factor` for interior rows and (with a different, uniform weighting)
`lambda_border` for boundary rows. The three coordinate channels (`x`, `y`, `z`)
share the **same** matrix and are solved as three right-hand sides; they do not
interact, so the relaxation is isotropic across axes (the `use_*` flags only
gate which solved channels are written back, §7.2).

Because the unknown appears on **both** sides (the Laplacian is applied to the
*solved* positions, not the input positions), this is a **backward-Euler /
implicit** smoothing step. Implicit smoothing is unconditionally stable: large
`lambda_factor` cannot make it oscillate or explode the way a large explicit
step would. That stability is the whole reason for solving a system instead of
taking an explicit cotangent step.

The system is solved **once per operator call.** There is no internal
convergence loop and no `repeat` parameter. The UI "Laplacian Smooth" tool's
repeat count is implemented by the *caller* invoking the operator that many
times; each invocation re-reads the (now moved) positions, re-derives the
cotangent weights and areas from them, and solves a fresh system. A parity
implementation must perform exactly one assemble-and-solve per call (mirroring
[`SMOOTH_VERT.md`](SMOOTH_VERT.md) §4.1's one-pass-per-call rule).

### 3.2 The free / pinned split as boundary conditions

Every vertex of the mesh is a variable of the linear system, but only the
`verts`-slot members are **free**; all others are **locked** at their current
coordinate. A locked variable contributes its fixed value to the right-hand side
of any free row that references it but is never itself solved for. This is how an
interior selection relaxes against a held surround (§5). With `lambda_factor`
and `lambda_border` both `0` the free rows reduce to the identity (`x = x_old`)
and the call is a position no-op.

### 3.3 No faces — no-op

If the mesh has **no faces at all**, the operator returns immediately without
touching anything. The cotangent assembly is face-driven (§4): a face-free mesh
has no triangles to weight, so there is nothing to smooth. (A *wire* vert in an
otherwise-faced mesh is handled separately — §9.)

---

## 4. Cotangent weight assembly

This is where parity is won or lost. The assembly walks the region twice — once
over corners to accumulate per-vertex weights and areas, once over corners and
rim edges to lay the off-diagonal matrix coefficients — using the per-vertex
accumulators as the normalisation.

### 4.1 The cotangent of a corner

For a triangle with corners `A`, `B`, `C`, the cotangent at corner `A` (the
angle `∠BAC`) has a clean cross/dot form that avoids an explicit `acos`:

```rust
// cot(angle at A in triangle A,B,C) = (AB · AC) / |AB × AC|.
fn cot_at(a: Vec3, b: Vec3, c: Vec3) -> f32 {
    let ab = b - a;
    let ac = c - a;
    let cross = ab.cross(ac);
    let denom = cross.length();
    if denom > FLT_EPSILON { ab.dot(ac) / denom } else { 0.0 } // degenerate: 0
}
```

The numerator is the dot product of the two edge vectors out of `A`; the
denominator is the length of their cross product (twice the triangle area). When
the triangle is degenerate (the cross product underflows), the cotangent is
defined to be **0** rather than infinite — this is the load-bearing guard that
keeps a sliver triangle from poisoning the matrix (§9).

### 4.2 Per-corner accumulation

The region is the set of **selected faces** (§5). For each selected face the
assembly visits every corner. At a corner the three relevant verts are the
corner vertex `curr`, its predecessor `prev`, and its successor `next` around
the face loop. These three define a **corner triangle** `(prev, curr, next)`
— for a triangle face this *is* the face; for an n-gon it is the local
fan-triangle pivoting on the corner. From that corner triangle the assembly
takes:

- The triangle **area**, added into the *ring area* of all three of its verts.
  A vertex's ring area is thus the sum of the corner-triangle areas around it —
  a 1-ring area proxy (it is **not** divided by 3 or reduced to a Voronoi cell;
  the divisor that turns it into a normalised weight comes later, §4.4).
- The three corner **cotangents** (each halved): `cot` at `curr`, at `next`, and
  at `prev`. These are stashed per-corner (they will become off-diagonal
  coefficients in §4.3) **and** summed into the *vertex weight* of each of the
  three verts.

The per-vertex weight of a vertex accumulates, over every corner triangle that
touches it, the cotangents of the angles *at the other two corners* of that
triangle. This is exactly the classical statement that the cotangent weight of
edge `(i, j)` is `cot α + cot β`, where `α` and `β` are the two angles opposite
that edge in the two triangles sharing it — the assembly simply gathers those
opposite-angle cotangents one corner-triangle at a time as it sweeps the region.

```rust
// Conceptual accumulation over all selected faces.
for face in selected_faces {
    for corner in face.corners() {            // loop cycle of the face
        let (prev, curr, next) = corner.triple();
        let area = tri_area(prev.co, curr.co, next.co);
        if area < MIN_AREA { mark_zero_area(curr); }  // §9
        ring_area[prev] += area;
        ring_area[curr] += area;
        ring_area[next] += area;

        let c_curr = cot_at(curr.co, next.co, prev.co) * 0.5;
        let c_next = cot_at(next.co, prev.co, curr.co) * 0.5;
        let c_prev = cot_at(prev.co, curr.co, next.co) * 0.5;

        stash_corner_cotangents(corner, c_curr, c_next, c_prev); // §4.3 off-diagonals
        vweight[prev] += c_curr + c_next;
        vweight[curr] += c_next + c_prev;
        vweight[next] += c_curr + c_prev;
    }
}
```

### 4.3 The off-diagonal coefficients

After §4.4 rescales each vertex's `vweight` into a **per-spoke off-diagonal
scale** (the quantity `−λ / (4 · vweight_raw[i] · ring_area[i])` — note it
carries `vweight_raw[i]` in its denominator), a second sweep over the same
selected-face corners lays the matrix off-diagonals. For a corner triangle
`(prev, curr, next)`, each *ordered* pair of its triangle vertices that are both
eligible (not zero-area, not boundary — §6) gets a coefficient of the form

```
   matrix[row][col]  +=  (stashed corner cotangent for that pair) · scale[row]
```

so the entry into row `i` from neighbour `j` is the cotangent weight of the
`(i, j)` spoke times `i`'s own per-spoke off-diagonal scale. The Laplacian's
defining property — each row of the `L̃` part sums to zero — falls out as
follows. Call the **row Laplacian magnitude** the quantity
`λ / (4 · ring_area[i])`; this is a *different* quantity from the per-spoke
off-diagonal scale above (the row Laplacian magnitude does **not** carry
`vweight_raw`). The diagonal (§4.4) contributes `+ row-Laplacian-magnitude`. The
off-diagonals of the same row sum to `− row-Laplacian-magnitude`: each spoke
contributes `cotangent · per-spoke-off-diagonal-scale`, and because the row's
spoke cotangents add up to exactly `vweight_raw[i]`, the `vweight_raw[i]` in the
per-spoke scale's denominator cancels, collapsing the off-diagonal sum to
`−λ / (4 · ring_area[i])`. Diagonal and off-diagonal sum therefore cancel and
the `L̃` row sums to zero. The matrix is assembled per-row-scaled and is **not**
kept perfectly symmetric (row `i`'s entries use `i`'s scale, row `j`'s use
`j`'s); the linear least-squares solve tolerates this.

### 4.4 Diagonal and normalisation

Each free interior vertex `i` (not zero-area, with non-zero ring area) gets:

- Its right-hand side set to its current coordinate (`x_old`).
- Its `vweight[i]` rescaled into the **per-spoke off-diagonal scale**
  `−lambda_factor / (4 · vweight_raw[i] · ring_area[i])` (the same quantity §4.3
  names). The `4 · area · Σweight` denominator is the classical
  cotangent-Laplacian normalisation. The differential-geometry literature writes
  the per-spoke weight as `((cot α + cot β) / 2) / (4 · area · Σ weights)` — the
  `/ 2` is the **same halving** §4.2 and §4.5 apply when summing the corner
  cotangents into `vweight`; the guide's halved convention is consistent
  throughout, and the parenthetical's full per-spoke weight (numerator and
  denominator) is *not* the operative coefficient — the coefficient the assembly
  actually lays is `(halved corner cotangent) · per-spoke-off-diagonal-scale`
  (§4.3).
- Its diagonal set to `1 + lambda_factor / (4 · ring_area[i])` (the `+` part
  being the row Laplacian magnitude of §4.3).

The `1 +` is the identity term of `(I + λL̃)`; the `λ / (4·area)` is the
diagonal of the normalised Laplacian, balancing the negative off-diagonals so
the row sums to `1` (the constant function is preserved — a flat region is a
fixed point).

A vertex that is zero-area **or** has zero ring area (a free vert not connected
to any selected face — e.g. a wire vert, the `nan`-guard case of §9) gets a
**pure identity row** (diagonal `1`, RHS its own coordinate, no off-diagonals),
so it stays exactly put.

### 4.5 Why the area normalisation matters for parity

Two implementations that both "use cotangent weights" can still disagree because
the *normalisation* differs: dividing by Voronoi area vs. barycentric area vs.
the summed corner-triangle area used here, or normalising per-row vs.
symmetrically, changes the solved positions. A parity implementation must
reproduce **this** normalisation: ring area = **sum of incident corner-triangle
areas** (undivided), per-spoke weight = `(cot + cot)/2` halves summed into
`vweight`, diagonal = `1 + λ/(4·ring_area)`, per-spoke off-diagonal scale =
`−λ/(4·vweight_raw·ring_area)`. Matching the *solver* is not enough; matching
the *assembly* is the gate (this is exactly the caveat the
[Laplacian solve prerequisite](../../bmesh-parity/prerequisites/laplacian_solve.md)
flags).

### 4.6 A worked one-fan example

A single corner triangle makes the conventions concrete. Take the right triangle
with corners `A = (0, 0, 0)`, `B = (1, 0, 0)`, `C = (0, 1, 0)` as one selected
face, and treat `A` as the free interior vertex (a real interior vertex needs a
full fan; one triangle suffices to show the arithmetic).

**Cotangents (§4.1).** The angle at `A` is the right angle, so `cot A = 0`; the
two base angles are 45°, so `cot B = cot C = 1`. Halving (§4.2): the per-corner
contributions are `0`, `½`, `½`.

**Ring area (§4.2), and why the triple-count is intentional.** The triangle area
is `½`. It is added into the ring area of **all three** corners:
`ring_area[A] = ring_area[B] = ring_area[C] = ½`. This looks like the area is
"counted three times", and an implementor may be tempted to divide it out — do
**not**. `ring_area[i]` is *vertex i's own* sum of incident corner-triangle
areas; a shared triangle legitimately belongs to the 1-ring of each of its three
corners, and each vertex independently needs the full incident-area sum. There is
no global de-duplication, and the triple-count never disturbs the row-sum-to-1
property, because the *same* `ring_area[i]` appears in both the diagonal and the
off-diagonal sum of row `i` and cancels there (shown below).

**Per-vertex weight (§4.2).** Each vertex accumulates the halved cotangents of
the angles at the *other two* corners:

```
   vweight_raw[A] = ½·cot B + ½·cot C = ½ + ½ = 1
   vweight_raw[B] = ½·cot A + ½·cot C = 0  + ½ = ½
   vweight_raw[C] = ½·cot A + ½·cot B = 0  + ½ = ½
```

**Row `A` (§4.3 / §4.4).** With `λ = lambda_factor`:

```
   diagonal[A]                  = 1 + λ / (4 · ring_area[A]) = 1 + λ / (4·½) = 1 + λ/2
   per-spoke off-diagonal scale = −λ / (4 · vweight_raw[A] · ring_area[A])
                                = −λ / (4 · 1 · ½)            = −λ/2
   row Laplacian magnitude      = λ / (4 · ring_area[A])      = λ/2
```

The off-diagonal into `B` uses the cotangent opposite spoke `A–B`, i.e. the
halved `cot C = ½`; into `C` it uses halved `cot B = ½`:

```
   matrix[A][B] = ½ · (−λ/2) = −λ/4
   matrix[A][C] = ½ · (−λ/2) = −λ/4
   off-diagonal sum of row A  = −λ/4 + −λ/4 = −λ/2  =  − row Laplacian magnitude
```

The `vweight_raw[A] = 1` in the scale's denominator is exactly the sum of the
row's spoke cotangents (`½ + ½`), so it cancels and the off-diagonal sum
collapses to `−λ/2` — equal and opposite to the diagonal's `+λ/2` Laplacian part.
The `L̃` row sums to zero; the full row (`1 + λ/2` on the diagonal, `−λ/2` off)
sums to `1`, so a flat fan is a fixed point (§4.4). This is the cancellation §4.3
describes, in numbers.

---

## 5. The region and the free-variable split

Two **independent** selections drive the operator, and conflating them is a
classic parity bug:

1. **The `verts` slot** names the vertices that are **free to move** (§3.2).
   Only these are unlocked in the solve; everything else is a fixed boundary
   condition. This is a BMOP element-buffer input.
2. **The face `SELECT` flags** name the faces that form the **smoothing region**
   — the faces whose corner triangles contribute cotangent weights and ring
   areas (§4). A face that is not selected contributes nothing to the assembly,
   and a vertex all of whose incident-region faces are unselected has no
   cotangent support.

The natural use is: select the faces of the patch to smooth, and put that
patch's interior verts in the `verts` slot. A free vert with **no selected
incident face** falls through to the identity row (§4.4) and stays put. A
selected face whose verts are all locked still contributes its weights to the
(locked) boundary rows the free interior rows reference.

> Implementation note for testing: because the region is carried by the face
> `SELECT` flags rather than a dedicated slot, a faithful harness sets those
> flags before invoking the operator — typically selecting the whole mesh as the
> region and naming the verts to relax in the `verts` slot. The rim of the
> selected region then behaves as boundary (§6) exactly as a topological
> boundary would.

---

## 6. Boundary handling

Two **distinct** edge notions are in play here, and the guide keeps them apart
deliberately — the single word "boundary edge" is the trap. Define, up front:

- **Topological-rim edge** — an edge incident to **exactly one face** (the open
  rim of the surface). This depends on connectivity alone, never on any
  selection.
- **Region-selected edge** — an edge carrying the region's `SELECT` flag. "In
  the region" *for an edge* means precisely "`SELECT`-flagged". The region is
  named by selected *faces* (§5); an edge is in the region only if it too carries
  the flag. The usual harness selects faces but leaves edges unselected, so it
  has **no** region-selected edges and every topological-rim edge qualifies for
  the length sweep of §6.2.

These two notions classify *verts* and supply the *length weights* by different
rules, described next.

### 6.1 Which verts are boundary

A free vertex is classified **boundary** when **either**:

- it is incident to at least one **topological-rim edge** (a 1-face edge), **or**
- it is incident to at least one face that is **not** in the region (an
  unselected face) — i.e. it sits on the rim of the selected patch (a
  *region-rim* vert).

The second clause is why a vert can be boundary on a **closed** manifold that has
no 1-face edges at all: bordering an unselected face is enough.

### 6.2 The length-weight (rim) edge set

Boundary rows are assembled from a **uniform edge-length** weighting, not the
cotangent weights — and the edge set supplying those weights is **narrower** than
the boundary-vert classification of §6.1. The distinction is load-bearing:

> The length weights come from exactly the **topological-rim edges that are not
> region-selected**: every edge with exactly one incident face and without the
> `SELECT` flag. Each such edge of length `L` contributes `1 / L` into a
> per-vertex **`length_sum`** for *both* of its endpoints. A qualifying edge
> shorter than the minimum-length threshold instead marks both endpoints
> zero-area (§9), pinning them rather than contributing a weight.

Note what this set does **not** include: a *region-rim* edge that has two
incident faces (interior to the surface, but bordering the unselected patch) is
**not** a topological-rim edge, so it contributes **no** length weight.
Consequently a region-rim vert on a closed manifold — boundary by the §6.1 second
clause, yet with no 1-face edges incident — accumulates an **empty `length_sum`
of zero**. This case is handled by the guard in §6.3, not by widening the edge
set.

### 6.3 The boundary row (and the empty-`length_sum` guard)

For a boundary vertex `i`:

- the diagonal is `1 + lambda_border · 2`, and
- each contributing rim edge `(i, j)` lays
  `matrix[i][j] += (1 / L) · length_scale[i]`, where
  `length_scale[i] = −lambda_border · 2 / length_sum[i]` is the boundary
  analogue of the interior per-spoke off-diagonal scale (§4.4).

**The empty-`length_sum` guard.** `length_sum[i]` can legitimately be zero — the
closed-manifold region-rim case of §6.2, or any boundary vert whose only
qualifying rim edges fell below the min-length threshold. The `length_scale` is
therefore computed with the **same `nan`-avoidance philosophy as §9**: when
`length_sum[i] == 0`, `length_scale[i]` is **defined to be `0`**, never
`−2·lambda_border / 0`. This keeps the divide-by-zero `nan` out of the matrix.
Such a vert also has **no rim off-diagonals at all** (it had no qualifying rim
edges to lay any), so its row collapses to `(1 + 2·lambda_border) · x_i = x_old`
— a well-defined row, not a `nan`. A parity implementation must reproduce this
guard, not just the happy-path formula.

The cotangent off-diagonals and the length off-diagonals are **mutually
exclusive per row**: an interior (non-boundary) vert's row gets cotangent
off-diagonals (§4.3); a boundary vert's row gets length off-diagonals (possibly
none, per the guard). The interior cotangent pass never reaches a boundary vert —
those off-diagonals are laid only between pairs that are *both* non-boundary
(§4.3) — so the two kinds never mix in one row.

The effect: the interior of the patch relaxes with curvature-aware cotangent
weights at strength `lambda_factor`, while the rim relaxes (or, at
`lambda_border = 0`, stays pinned) with a gentler uniform length weighting at
strength `lambda_border`. Setting `lambda_border = 0` is the usual way to hold
the patch boundary fixed while smoothing its interior — the boundary diagonal
becomes `1`, the off-diagonals vanish, and each boundary row is the identity.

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
   edge, so each contributes nothing to its own length_sum — the §6.3 guard, not
   a length weight, is what keeps their rows finite.
```

A parity implementation must classify boundary the same way (topological-rim
**or** region-rim), draw the length weights from the **narrower** topological-rim
edge set (§6.2), apply the length-based `lambda_border` row, **and** carry the
empty-`length_sum` guard — or it will diverge (or `nan`) on meshes with a region
rim.

---

## 7. Post-solve validation and write-back

After the solve succeeds, the solution is filtered and applied.

### 7.1 The edge-length sanity gate

Before writing anything, every mesh edge's **solved** length is compared to its
**original** length. If an endpoint's neighbourhood blew the edge up or
collapsed it — solved length above a fixed maximum percentage of the original,
or below a fixed minimum percentage — **both** endpoints are marked zero-area
and excluded from write-back (they keep their input positions). This rejects the
rare runaway the assembly can produce on pathological neighbourhoods (near-zero
weights, extreme aspect triangles) without aborting the whole operator. It is a
per-vert safety clamp, not a parameter; a parity implementation needs the same
gate (with the same threshold ratios) to match BMesh on degenerate inputs.

### 7.2 Axis-gated write-back

For each free vert that survived the gate (not marked zero-area), the solved
coordinate is written back into the live position **only on enabled axes**: an
enabled `use_x` writes the solved `x`, a disabled one leaves the original `x`.
This is identical to [`SMOOTH_VERT.md`](SMOOTH_VERT.md) §5 — the full 3-D
solution is always computed, the flags gate only which channels land. With all
three axes clear the operator is a position no-op (the system is still
assembled and solved, then discarded; only normals-recalc runs).

---

## 8. Volume preservation

When `preserve_volume` is set, the operator brackets the write-back with a
volume measurement and applies a uniform rescale to counteract the shrinkage
characteristic of Laplacian smoothing (relaxing a convex bump pulls mass
inward, shrinking the enclosed volume):

1. Measure the mesh's signed volume `v_before` **before** writing the solved
   positions.
2. Write the solved positions (§7.2).
3. Measure the signed volume `v_after`.
4. If `v_after` is non-zero, compute the isotropic scale factor
   `β = (v_before / v_after)^(1/3)` (volume scales as the cube of a linear
   factor) and multiply every **free** vert's coordinate by `β` on the enabled
   axes only.

```rust
if preserve_volume {
    let v_before = mesh_volume();        // signed, before write-back
    write_solution();                    // §7.2
    let v_after = mesh_volume();
    if v_after != 0.0 {
        let beta = (v_before / v_after).cbrt();
        for v in free_verts {
            if use_x { v.co.x *= beta; }
            if use_y { v.co.y *= beta; }
            if use_z { v.co.z *= beta; }
        }
    }
}
```

Notes that bear on parity:

- The rescale is **about the origin**, not the mesh centroid — it multiplies
  coordinates directly. The operator does not recentre first, so the volume
  restore also slightly translates an off-origin mesh. A parity implementation
  must rescale about the origin to match.
- It scales only the **free** verts (the `verts` slot), and only on enabled
  axes; locked verts are untouched, so the restore is exact only when the free
  set carries the volume change. Anisotropic axis locks make the cube-root
  rescale approximate (it is still applied as written).
- The volume is the BMesh signed-volume measure over all faces; on an **open**
  mesh this is not a true enclosed volume, so `preserve_volume` on an open patch
  applies a well-defined but geometrically loose rescale. It is most meaningful
  on a closed surface.

---

## 9. Degenerate and edge cases

- **No faces in the mesh.** Immediate no-op (§3.3) — nothing is assembled.

- **Zero-area corner triangle.** A corner triangle below the minimum-area
  threshold marks its corner vertex zero-area; that vertex gets a pure identity
  row and stays put (§4.4). The cotangent itself also degrades gracefully to `0`
  (§4.1), so a single sliver does not produce infinities in neighbouring rows.

- **Free vert with no selected incident face (incl. wire verts).** Its ring area
  is zero, so it takes the identity row and stays put. This is the explicit
  guard against wire-edge verts producing `nan` in the solve: a vert reachable
  only through wire edges, or simply not adjacent to any region face, contributes
  no cotangent support and must not be divided by a zero area. A parity
  implementation needs the **ring-area-non-zero** test (not just the zero-area
  flag) to reproduce this.

- **Boundary vert with `lambda_border = 0`.** Identity row — the rim is pinned
  (§6). The usual "smooth interior, hold boundary" setup.

- **`lambda_factor = 0`.** Every interior row is the identity; the interior is
  pinned (§3.2). With `lambda_border = 0` too, the whole call is a position
  no-op.

- **Negative or very large `lambda_*`.** Not clamped. Implicit smoothing is
  stable for large positive λ; the edge-length gate (§7.1) catches the rare
  runaway. Negative λ is applied as written (an un-physical sharpening) and the
  caller owns the consequences.

- **Runaway / collapsed edges after the solve.** Caught by the edge-length gate
  (§7.1): the offending verts are reverted to their input positions rather than
  written.

- **Non-manifold edge in the cotangent sum.** The assembly sweeps **per face
  corner**, so an edge shared by three or more faces contributes one corner
  triangle per incident face-corner; its endpoints accumulate weight from each.
  There is no special non-manifold handling — the per-corner sweep simply visits
  each incident corner once, so a non-manifold edge is over-weighted in
  proportion to its face count. A parity implementation must sweep per corner
  (not per distinct edge) to match.

- **Solve failure.** If the linear solve fails to produce a solution, the
  operator leaves all positions unchanged (no write-back, no volume restore).

- **All axes clear.** Position no-op; only normals-recalc runs (§7.2).

- **Empty `verts`.** No free variables; every vert is locked, the solve is the
  trivial identity, nothing moves.

---

## 10. Equivalence and testing

Two smooth-laplacian implementations are compatible if, for every
`(verts, region, lambda_factor, lambda_border, use_*, preserve_volume)` and
input mesh, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — and because the operator
changes no topology, the isomorphism reduces to a **position comparison on a
fixed combinatorial mesh**, like [`TRANSFORM.md`](TRANSFORM.md) §8 and
[`SMOOTH_VERT.md`](SMOOTH_VERT.md) §8.

What is **numerically determined** (and therefore the parity gate):

- **The smoothed positions.** Unlike a constructive operator, Laplacian
  smoothing has a *defined numeric answer* — the solution of the assembled
  system. Two implementations must land each free vert at the same position
  **within a tolerance**. The tolerance must be loose enough to absorb a
  *different sparse solver* (a parity implementation is expected to use its own
  solver, not BMesh's) but tight enough to catch an *assembly* divergence — a
  wrong cotangent, area normalisation, boundary classification, or λ convention
  moves the solution well outside solver noise. This is the
  [Laplacian solve prerequisite](../../bmesh-parity/prerequisites/laplacian_solve.md)'s
  **Tier-1 numeric A/B** gate.

- **Topology** — identical to the input: same counts, incidence, loop cycles. A
  regression that created, dropped, or reordered any element is wrong. The cheap
  first pin.

- **Customdata** — byte-identical to the input on every layer. A pure position
  edit touches no customdata (the [`TRANSFORM.md`](TRANSFORM.md) §5.2 contract).

What is **not** observable / not part of the contract:

- The internal matrix assembly order, the solver's iteration count, and the
  exact float bit pattern of intermediate sums. Only the final positions
  (at tolerance) are pinned.
- The cached normals, except up-to-sign if the canonical form captures them
  ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)); most scaffolds rely on the
  topology+position pin.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Headline cotangent relaxation.** Smooth the **interior** verts of a non-flat
  surface (e.g. the domed grid) with the whole mesh as the region,
  `lambda_factor > 0`, `lambda_border` chosen, all axes enabled. Pins the
  cotangent assembly + solve (§4) — each interior vert moves to its solved
  curvature-aware position. The dome makes it observable (a flat region is a
  fixed point, §4.4).

- **`lambda_factor = 0` no-op contrast.** Same fixture, `lambda_factor = 0`
  (and `lambda_border = 0`); nothing moves. The lower-bound contrast that makes
  the headline pin meaningful.

- **Axis-lock contrast pair.** `use_x` only vs all axes on the same fixture: the
  locked axes' coordinates must equal the input, the enabled axis relaxes (§7.2).

- **Boundary / `lambda_border` contrast pair.** Free the rim verts too;
  `lambda_border > 0` vs `lambda_border = 0`. With it zero the rim is pinned;
  with it positive the rim relaxes under the uniform length weighting (§6).

- **`preserve_volume` contrast pair.** A **closed, asymmetric** fixture — the
  **asymmetric hexagonal bipyramid**, not a symmetric solid — with
  `preserve_volume` on vs off: the on-run's smoothed verts are rescaled to
  restore the pre-smooth volume (§8), landing at a different position than the
  off-run. The asymmetry is **required for a non-vacuous pin**: on a symmetric
  solid the Laplacian shrink is itself (close to) a uniform scaling about the
  origin, so the cube-root rescale round-trips smooth-then-rescale back to the
  identity and the contrast collapses. The bipyramid's apex-vs-rim asymmetry
  makes the shrink non-uniform, so the rescale genuinely cannot return the verts
  to their input positions — the landed scaffold
  (`smooth_laplacian_preserve_volume_rescales` /
  `smooth_laplacian_preserve_volume_off`) uses exactly this shape.

- **Degenerate stay-put.** A zero-area (collinear) face: its verts are marked
  zero-area and kept at their input positions (§9). Pins the sliver guard.

### 10.1 Canonical-form coverage note

The position and topology cases are pinned by the standard topology-only
canonical form (quantised positions are the vertex bucket key, so a wrong
smoothed position lands a vert in a different bucket — the same mechanism
[`SMOOTH_VERT.md`](SMOOTH_VERT.md) §8.1 relies on). Because the smoothed
positions are *computed* (not copied), the position-quantisation tolerance may
need loosening to absorb solver noise while still catching assembly divergence
(§10). The **customdata-untouched** axis needs the layer-aware canonical form;
the **normals** axis is reduced up-to-sign, so scaffolds rely on the
topology+position pin.

---

## 11. Relationship to neighbouring operators

- **smooth-vert** ([`SMOOTH_VERT.md`](SMOOTH_VERT.md)) is the *uniform* cousin:
  an explicit single-step lerp toward the unweighted neighbour average, with no
  linear system, no cotangent weights, no area normalisation, and no boundary or
  volume machinery. Smooth-laplacian is the heavier, curvature-aware,
  globally-coupled relaxation; smooth-vert is the cheap, fully-local one. Both
  are position-only, add no Euler operator, and share the position-comparison
  equivalence contract (§10). The headline difference for an implementor: smooth-
  vert is closed-form and order-independent via a snapshot; smooth-laplacian
  requires a sparse solve and is order-independent because it solves a system,
  not because it snapshots.

- **transform / translate / scale / rotate** ([`TRANSFORM.md`](TRANSFORM.md))
  are the connectivity-blind position-only operators — a fixed affine map per
  vert. Smooth-laplacian's per-vert map depends on the *entire region's*
  geometry through the solve, the strongest coupling of any operator in this
  family.

- The **Laplacian solve** is a [shared
  prerequisite](../../bmesh-parity/prerequisites/laplacian_solve.md): the sparse
  SPD assemble-and-solve. This guide is the operator-side companion that pins the
  **assembly** half (weights, areas, boundary, λ) the prerequisite flags as the
  place parity is actually decided; the prerequisite owns the solver-adoption
  half.
</content>
</invoke>
