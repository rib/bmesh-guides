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
3. **The region and free-variable split — and the locked-vert origin trap.** Two
   independent selections drive the operator: the `verts` slot (which verts are
   *free* to move) and the face `SELECT` flags (which faces form the *smoothing
   region*). The trap: a non-free (locked) vert is **not** held at its own
   position — the solve sees it at the **origin**, so its coupling to free
   neighbours is *dropped*, and the operator's output is selection-dependent in a
   way the naive "reduced Dirichlet" reading misses. Covered in §3.2 / §5 (and
   the worked locked case in §4.7).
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
| `verts` | vertex set | The vertices that are **free to move**. Every other vertex is **locked** — never solved for and never moved — but, crucially, a locked vert is **not** a Dirichlet condition pinned at its *current* position. The solve is handed each *free* vert's coordinate and nothing else, so every locked vert is left at the solver's default value, the **origin** (§3.2). A free row's coupling to a locked neighbour is therefore **dropped**, not delivered at the neighbour's real position. The set carries no closure: a vert not named here never moves, even if it is a neighbour of a free vert. To relax an interior while genuinely holding a rim at its true position, free the rim **too** and set `lambda_border = 0` (§5 / §6) — do **not** lock the rim and expect it to act as a held boundary. |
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

The element counts are **invariant**: every vert/edge/face/loop and every
incidence is exactly as it was. The neighbours `n0..n5` do not move if they are
not themselves in the free set — but, contrary to first intuition, a locked
neighbour's *position does not feed the system as a held boundary value*. Only
**free** neighbours feed their true positions in; a **locked** neighbour is seen
by the solve as sitting at the origin (§3.2), so its spoke is effectively
dropped. This subtlety is why the diagram above is drawn with `c` and all its
ring verts **free** — that is the configuration in which the clean cotangent
relaxation holds (§5). The only observable change is the position layer (and the
cached normals derived from it). This makes the equivalence contract (§10) a
**position comparison on a fixed combinatorial mesh**, like
[`TRANSFORM.md`](TRANSFORM.md) §8 and [`SMOOTH_VERT.md`](SMOOTH_VERT.md) §8 —
never an isomorphism-up-to-relabelling search.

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
gate which solved channels are written back, §7.2). This clean `(I + λ·L̃)` form
is exact when the free set is **closed under adjacency** (every free vert's ring
neighbours are also free) — the §5 idiom. When a free vert borders a *locked*
vert the row is incomplete (the locked spoke is dropped and the system is a
genuine least-squares over the whole vertex set); §3.2 is where that subtlety
lives.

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

### 3.2 The free / locked split — and why locked ≠ "held at its position"

Every vertex of the mesh is a variable of the linear system over the **whole**
vertex set, but only the `verts`-slot members are **free**; all others are
**locked**. This much is the familiar locked-least-squares setup. The
**non-obvious** part — and the single place a faithful reimplementation most
easily diverges — is *what value a locked variable carries*.

The assemble-and-solve only ever assigns the solver the **free** verts'
coordinates. It does this exactly once, for the `verts`-slot members, before the
matrix is filled. It **never** assigns a coordinate to a locked vert. A locked
variable therefore keeps the solver's **default value, the origin `(0, 0, 0)`**.
A locked vert is consequently **not** a Dirichlet condition pinned at its own
current position — the solve sees it sitting at the origin.

Two consequences flow from this, and **both** are observable (they are exactly
what separates the parity-correct result from the intuitive "reduced Dirichlet"
one):

1. **A free row's coupling to a locked neighbour is dropped, not delivered.**
   When a free interior row references a locked neighbour, that off-diagonal
   coefficient would normally move to the right-hand side multiplied by the
   neighbour's position. But the neighbour's position, as the solve sees it, is
   the origin — so the product is **zero**. The spoke vanishes from the row
   entirely: it is removed from the matrix **and** contributes nothing to the
   RHS. The free row is left carrying a **full** diagonal Laplacian magnitude
   (built from *all* its spokes, §4.4) but only the off-diagonals of its **free**
   spokes, so the row no longer sums to one. The unbalanced diagonal pulls the
   solved position **toward the origin** — a small shrink whose size grows with
   `lambda_factor` and with how much weight the dropped spokes carried.

2. **The edge-length gate (§7.1) also sees a locked vert at the origin.** Because
   the gate reads the solver's variable values, an edge from a free vert to a
   locked vert is measured as the free vert's distance **to the origin**. For a
   free vert far from the origin this is large, blows past the gate's upper
   ratio, and **reverts that free vert to its input position** (§7.1).

The upshot: **the operator has no clean "hold this vert at its current position"
mechanism via locking.** The idiom for relaxing an interior while genuinely
holding a rim is to put the rim verts in the free set **too** and set
`lambda_border = 0` (§5 / §6): a free boundary vert with `lambda_border = 0` gets
an identity row, so it stays at its **true** position *and*, being free, feeds
that true position into the interior rows. Locking the rim instead feeds the
interior the origin and trips the gate. With `lambda_factor` and `lambda_border`
both `0` every free row is the identity (`x = x_old`) and the call is a position
no-op regardless.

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

> **Accumulation rule — read this before anything else in §4.** The region
> sweep visits every **corner** of every selected face, and at each corner it
> adds that corner triangle's **area** and **cotangents** into the accumulators
> of **all three** of the corner triangle's verts (`prev`, `curr`, `next`) —
> never into the pivot (`curr`) alone. The consequence is sharpest on a
> **triangle face**: the corner loop runs three times, and every one of those
> iterations uses the *same whole-face triangle*, so each of the face's three
> verts receives the face area (and its share of the cotangents) **three times
> over** — once per corner iteration. A `ring_area` is therefore *not* "the area
> of one fan triangle" but "the incident corner-triangle area, counted once per
> incident corner across every selected face that touches the vert."
>
> A naive **pivot-only** reading — accumulating each corner triangle only to its
> `curr` vert — makes every interior vert's `ring_area` come out roughly a
> **factor of three too small** on a triangulated region. Since the interior
> diagonal carries `λ / (4 · ring_area)`, a three-times-small `ring_area`
> inflates the Laplacian magnitude by ~3× and **over-smooths the free verts by
> about ×3**. That reading is **not** parity-correct. Accumulate to all three
> corners, on every corner iteration — the §4.6 worked example shows the numbers
> in full.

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
assembly visits every corner — so a triangle face is visited **three** times,
an n-gon `n` times. At a corner the three relevant verts are the corner vertex
`curr`, its predecessor `prev`, and its successor `next` around the face loop.
These three define a **corner triangle** `(prev, curr, next)` — for a triangle
face this *is* the whole face (so every one of its three corner iterations uses
the *same* triangle); for an n-gon it is the local fan-triangle pivoting on the
corner. From that corner triangle, **at every corner iteration**, the assembly
deposits into **all three** of `prev`/`curr`/`next` (per the §4 accumulation
rule — never `curr` alone):

- The triangle **area**, added into the *ring area* of all three of its verts.
  Because the deposit happens once per corner iteration and a triangle face has
  three of them all sharing the same triangle, that face contributes its area to
  each of its three verts **three times** — a vertex's ring area is the sum of
  incident corner-triangle areas counted once per incident corner, **not** the
  area of a single fan triangle and **not** divided by 3 or reduced to a Voronoi
  cell. The divisor that turns it into a normalised weight comes later (§4.4).
- The three corner **cotangents** (each halved): `cot` at `curr`, at `next`, and
  at `prev`. These are stashed per-corner (they will become off-diagonal
  coefficients in §4.3) **and** summed into the *vertex weight* of each of the
  three verts — again once per corner iteration, so a triangle face's
  cotangents land in each of its verts across all three iterations.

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
`(prev, curr, next)`, each *ordered* pair `(row, col)` of its triangle vertices
whose **row/pivot** vertex `row` is **interior-eligible** (not zero-area, not
boundary — §6) gets a coefficient of the form

```
   matrix[row][col]  +=  (stashed corner cotangent for that pair) · scale[row]
```

so the entry into row `i` from neighbour `j` is the **accumulated** cotangent
weight of the `(i, j)` spoke times `i`'s own per-spoke off-diagonal scale.

The gate is on the **row** vertex **alone**. The column vertex `col` is **not**
required to be interior-eligible: the directed `row → col` cotangent coefficient
is laid for **every** corner-triangle neighbour `col` of an interior-eligible
row — boundary, locked, and zero-area neighbours included. The neighbour's status
never suppresses the matrix-add; it changes only what the term **does at solve
time**, and that is the subtlety §3.2 warns about:

- When `col` is a **free** variable, the entry stays in the matrix and couples
  the two free unknowns. The neighbour's true position is solved for and feeds
  back into row `i`.
- When `col` is **locked** (any vert outside the `verts` slot), the entry folds
  out of the matrix and onto the right-hand side multiplied by the locked vert's
  **solver value** — which is the **origin** (§3.2), not its current position.
  The product is therefore **zero**: the spoke is **dropped**. Row `i` ends up
  with its diagonal and only its *free*-spoke off-diagonals, and the locked
  neighbour contributes nothing at all.

This is the heart of the operator's selection-dependence. A free interior vert
all of whose ring neighbours are also free solves a **complete**, balanced
Laplacian row. A free interior vert with one or more **locked** neighbours solves
an **incomplete** one — the locked spokes are silently dropped while the diagonal
still carries their share of the Laplacian magnitude (§4.4) — so its solved
position is biased toward the origin. Gating the *column* on interior-eligibility
as well (laying the entry only when *both* endpoints are non-boundary) would be a
**different** mistake: it would drop the off-diagonals to a *free* boundary
neighbour too, breaking the clean "free the rim, `lambda_border = 0`" idiom (§5).
So the matrix-add must stay gated on the **row** alone; it is the locked column's
**zero solver value**, not the matrix-add, that drops a locked spoke. The
boundary classification of §6 decides which *row type* a vert receives (interior
cotangent row vs. §6 length-weighted row); it never restricts which *columns* an
interior row may reference.

"Accumulated" is load-bearing and follows directly from the §4 accumulation
rule: the off-diagonal pass re-walks the same per-corner stashes the §4.2 sweep
laid down, and because each corner iteration deposited a halved cotangent into
all three of its verts, the spoke `(i, j)` collects a contribution from **every**
corner iteration that touched both `i` and `j` — for the two triangles that
share an interior spoke, from both, and for a lone triangle face, from all three
of its corner iterations. The cotangents that land in row `i`'s off-diagonals
are therefore the *same* halved cotangents that the §4.2 sweep summed into
`vweight_raw[i]` — the off-diagonal pass and the weight pass see one consistent
set of per-corner stashes.

The Laplacian's defining property — each row of the `L̃` part sums to zero —
falls out as follows. Call the **row Laplacian magnitude** the quantity
`λ / (4 · ring_area[i])`; this is a *different* quantity from the per-spoke
off-diagonal scale above (the row Laplacian magnitude does **not** carry
`vweight_raw`). The diagonal (§4.4) contributes `+ row-Laplacian-magnitude`. The
off-diagonals of the same row sum to `− row-Laplacian-magnitude`: each spoke
contributes `(accumulated halved cotangent) · per-spoke-off-diagonal-scale`, and
because the row's accumulated spoke cotangents add up — by construction — to
**exactly** `vweight_raw[i]` (the §4.2 sweep summed those very cotangents into
`vweight_raw[i]`, all-three-corners and all), the `vweight_raw[i]` in the
per-spoke scale's denominator cancels, collapsing the off-diagonal sum to
`−λ / (4 · ring_area[i])`. Diagonal and off-diagonal sum therefore cancel and
the `L̃` row sums to zero — **regardless** of the triple-counting, because the
*same* (triple-counted) `vweight_raw[i]` appears in both the off-diagonal scale
and the off-diagonal cotangent sum and divides out.

That row-sum-to-zero cancellation is exact **only when every column of row `i` is
free**. The cotangent sum over *all* of row `i`'s spokes equals `vweight_raw[i]`
by construction, so if all those spokes survive as matrix off-diagonals they
cancel the diagonal and the `L̃` row sums to zero — the constant function is
preserved and a flat, all-free fan is a fixed point (§4.4 / §4.6). But the
free/locked split of §3.2 does **not** preserve this. A locked column's spoke is
**not** relocated to the RHS at the neighbour's position — it is **dropped**
(folded against the origin, hence zero). So when row `i` has any locked neighbour,
its surviving off-diagonals sum to *less* than `vweight_raw[i]` (in magnitude),
the diagonal **over-balances** the row, and the row no longer sums to zero. That
residual imbalance is precisely the origin-pull of §3.2 — it is a real,
observable part of BMesh's output, not an assembly bug to be "fixed." A faithful
reimplementation must reproduce it: drop the locked spokes (treat the locked vert
at the origin), do **not** silently substitute the locked vert's true position
into the RHS. The matrix is assembled per-row-scaled and is **not** kept
perfectly symmetric (row `i`'s entries use `i`'s scale, row `j`'s use `j`'s); a
*free* boundary neighbour's own row is length-weighted (§6) and carries **no**
reciprocal cotangent term, so nothing requires the interior→boundary entry to be
matched by a boundary→interior one. The linear least-squares solve tolerates this
asymmetry.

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
  being the row Laplacian magnitude of §4.3). Here `ring_area[i]` is the
  **all-three-corners** accumulation of §4.2 / the §4 callout — the
  triple-counted sum, *not* the pivot-only one. Substituting a pivot-only
  `ring_area[i]` (~3× too small) inflates this diagonal's Laplacian term ~3× and
  over-smooths; it is the single likeliest place to break parity (§4.6 closes
  with the contrast in one number).

The `1 +` is the identity term of `(I + λL̃)`; the `λ / (4·area)` is the
diagonal of the normalised Laplacian. It balances the negative off-diagonals so
the row sums to `1` — the constant function is preserved and a flat region is a
fixed point — **but only when every off-diagonal spoke survives, i.e. when all of
`i`'s ring neighbours are free.** The diagonal's `λ / (4·ring_area[i])` is built
from the *whole* ring area (all spokes), whereas a locked neighbour's off-diagonal
is dropped at solve (§3.2 / §4.3). So a free interior vert with a locked neighbour
has a diagonal that out-weighs its surviving off-diagonals: its row sums to **more
than 1**, and the excess pulls the solution toward the origin. This is the
intended (selection-dependent) behaviour, not a normalisation error — see §3.2.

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
areas, accumulated to all three corners once per corner iteration** (undivided —
so a triangle face's area lands in each of its verts three times, §4 / §4.6),
per-spoke weight = `(cot + cot)/2` halves summed into `vweight` under the same
all-three-corners rule, diagonal = `1 + λ/(4·ring_area)`, per-spoke off-diagonal
scale = `−λ/(4·vweight_raw·ring_area)`. The pivot-only shortcut (accumulate only
to `curr`) yields a `ring_area` ~3× too small and over-smooths ~×3 — it is the
single most likely parity break here. Matching the *solver* is not enough; matching
the *assembly* is the gate (this is exactly the caveat the
[Laplacian solve prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/laplacian_solve.md)
flags).

### 4.6 A worked one-fan example

A single triangle face makes the conventions — and the triple-count — concrete.
Take the right triangle with corners `A = (0, 0, 0)`, `B = (1, 0, 0)`,
`C = (0, 1, 0)` as one selected face, and treat `A` as the free interior vertex
(a real interior vertex needs a full fan; one triangle suffices to show the
arithmetic). The numbers below are the ones the A/B comparison actually wants.

**The corner loop runs three times.** This face has three corners, so the §4.2
sweep iterates it **three** times — pivoting on `A`, then `B`, then `C`. At
*every* one of those iterations the corner triangle is the whole face (area `½`),
and the area and cotangents are deposited into **all three** verts (§4
accumulation rule). Nothing is pivot-only; nothing is deposited just once.

**Cotangents (§4.1).** The angle at `A` is the right angle, so `cot A = 0`; the
two base angles are 45°, so `cot B = cot C = 1`. Halving (§4.2): the per-corner
contributions are `0` (at `A`), `½` (at `B`), `½` (at `C`).

**Ring area — the triple-count, in numbers.** Each of the three corner
iterations adds the face area `½` to all three verts. So across the three
iterations each vert accumulates `½` **three times**:

```
   ring_area[A] = ring_area[B] = ring_area[C] = 3 · ½ = 3/2
```

The pivot-only misreading — "`A` is the pivot of exactly one corner iteration, so
`ring_area[A] = ½`" — is precisely the ×3 error the §4 callout warns about: it
undercounts `ring_area` threefold and triples the Laplacian magnitude. The
triple-count is intentional and is **not** divided out; the same `ring_area[i]`
appears in both the diagonal and the off-diagonal sum of row `i` and cancels
there (shown below), so it never disturbs the row-sum-to-1 property.

**Per-vertex weight (§4.2).** Each corner iteration deposits, into each of its
three verts, the sum of the halved cotangents at that vert's *two other* corners
in that iteration. Tabulating the three iterations (each row lists what its three
verts receive):

```
   pivot A:  A += ½cot B + ½cot C = 1   B += ½cot A + ½cot C = ½   C += ½cot A + ½cot B = ½
   pivot B:  B += ½cot C + ½cot A = ½   C += ½cot B + ½cot A = ½   A += ½cot B + ½cot C = 1
   pivot C:  C += ½cot A + ½cot B = ½   A += ½cot C + ½cot B = 1   B += ½cot C + ½cot A = ½
```

Summing each column over the three iterations:

```
   vweight_raw[A] = 1 + 1 + 1       = 3
   vweight_raw[B] = ½ + ½ + ½       = 3/2
   vweight_raw[C] = ½ + ½ + ½       = 3/2
```

`A` collects `1` from every iteration (it is a 90°-opposite vert each time);
`B` and `C` collect `½` apiece — three times over, again the triple-count.

**Row `A` (§4.3 / §4.4).** With `λ = lambda_factor`:

```
   diagonal[A]                  = 1 + λ / (4 · ring_area[A]) = 1 + λ / (4·3/2) = 1 + λ/6
   per-spoke off-diagonal scale = −λ / (4 · vweight_raw[A] · ring_area[A])
                                = −λ / (4 · 3 · 3/2)         = −λ/18
   row Laplacian magnitude      = λ / (4 · ring_area[A])      = λ/6
```

The off-diagonal into `B` uses the cotangent opposite spoke `A–B` (the angle at
`C`, halved to `½`); into `C`, the cotangent opposite spoke `A–C` (the angle at
`B`, halved to `½`). But each is **accumulated once per corner iteration that
touches both endpoints**, and for this lone triangle that is all three
iterations, so the accumulated spoke weight is `3 · ½ = 3/2` for *each* spoke:

```
   matrix[A][B] = (3/2) · (−λ/18) = −λ/12
   matrix[A][C] = (3/2) · (−λ/18) = −λ/12
   off-diagonal sum of row A  = −λ/12 + −λ/12 = −λ/6  =  − row Laplacian magnitude
```

The `vweight_raw[A] = 3` in the scale's denominator is exactly the sum of row
`A`'s accumulated spoke weights (`3/2 + 3/2`), so it cancels and the off-diagonal
sum collapses to `−λ/6` — equal and opposite to the diagonal's `+λ/6` Laplacian
part. The `L̃` row sums to zero; the full row (`1 + λ/6` on the diagonal, `−λ/6`
off) sums to `1`, so a flat fan is a fixed point (§4.4). This is the cancellation
§4.3 describes, in numbers — and note that *every* quantity carrying the
triple-count (`ring_area`, `vweight_raw`, the accumulated spoke weight) cancels
out of the row sum, which is why the triple-count is parity-correct rather than a
bug: it is consistent on both sides of the cancellation.

**This example assumes `A`, `B`, and `C` are all in the free set.** The
row-sum-to-zero cancellation above holds **only** because every spoke of row `A`
points to a **free** column — both `A–B` and `A–C` stay in the matrix, so the
off-diagonals sum to exactly `−λ/6` and balance the diagonal. The moment a
neighbour is **locked** instead of free, its spoke is **dropped** (folded against
the origin, §3.2 / §4.3): the diagonal keeps its full `+λ/6` but the surviving
off-diagonals no longer reach `−λ/6`, the row over-balances, and `A` is pulled
toward the origin. That selection-dependent case is worked through in §4.7. Note
this is the **opposite** of the old (incorrect) reading in which a locked
neighbour's position was delivered to the RHS as a Dirichlet constant — BMesh
delivers the **origin**, i.e. nothing.

A quick contrast to fix the magnitude in mind: the pivot-only misreading would
have used `ring_area[A] = ½` and `vweight_raw[A] = 1`, giving
`diagonal[A] = 1 + λ/2` — a Laplacian magnitude `λ/2`, **three times** the
parity-correct `λ/6`. That is the ~×3 over-smoothing in a single number.

### 4.7 A worked locked-neighbour example

§4.6 fixes the all-free assembly; this fixes the **selection-dependent** part —
what happens when a free interior vert's neighbours are **locked**. Take any
interior free vertex `C` (not zero-area, non-zero ring area, not a boundary vert)
whose ring neighbours are **all locked**. Every cotangent off-diagonal of row `C`
points to a locked column, so by §3.2 / §4.3 **every one is dropped** — folded
against the locked vert's solver value, the origin, hence zero. Row `C` collapses
to its **diagonal alone**:

```
   (1 + λ / (4 · ring_area[C])) · x_C  =  x_old_C
   ⇒  x_C  =  x_old_C  /  (1 + λ / (4 · ring_area[C]))
```

`x_C` is therefore a **pure shrink of the input position toward the origin** by
the factor `1 / (1 + λ / (4·ring_area[C]))` — it does **not** move toward its
neighbours' positions at all, because those positions never entered the system.
This is the headline contrast with the old reduced-Dirichlet reading, which would
have relaxed `C` toward the average of its (held) neighbours.

A concrete, A/B-checked instance: a regular hexagonal fan — one centre `C` and a
six-vertex rim — with the rim **locked**, the whole fan selected as the region,
and `lambda_border = 0`. Each of the six corner triangles has area `½`, so by the
§4.2 triple-count `ring_area[C] = 6 · 3 · ½ = 9`. Place `C` at `(0.3, 0.2, 0.5)`
and take `λ = 1`. Then `1 + λ/(4·9) = 1 + 1/36 = 37/36`, and

```
   x_C = (0.3, 0.2, 0.5) · 36/37 = (0.29189, 0.19459, 0.48649)
```

which is exactly what BMesh produces — straight toward the origin, *not* toward
the rim. Lock the rim and the centre shrinks; that is the operator's actual,
parity-required behaviour for a locked surround. (Were `C` near enough to the
edge-length thresholds, the §7.1 gate — which also sees the locked rim at the
origin — would instead revert `C` to its input entirely; see §7.1.) The clean
"relax the centre toward the held rim" result the old model promised is obtained
**only** by freeing the rim too with `lambda_border = 0` (§5 / §6), never by
locking it.

---

## 5. The region and the free-variable split

Two **independent** selections drive the operator, and conflating them is a
classic parity bug:

1. **The `verts` slot** names the vertices that are **free to move** (§3.2).
   Only these are unlocked in the solve and only these are handed their true
   coordinate; everything else is locked **at the origin** (§3.2), not at its own
   position. This is a BMOP element-buffer input.
2. **The face `SELECT` flags** name the faces that form the **smoothing region**
   — the faces whose corner triangles contribute cotangent weights and ring
   areas (§4). A face that is not selected contributes nothing to the assembly,
   and a vertex all of whose incident-region faces are unselected has no
   cotangent support.

The natural use is **not** "select the patch's faces and free only its interior
verts" — that locks the patch rim, and a locked rim is seen at the origin (§3.2),
which drops the interior→rim spokes and trips the §7.1 gate. The parity-correct
idiom is: **free every vertex of the region you want considered — interior *and*
rim — and use `lambda_border = 0` to hold the rim** (§6). A free rim vert with
`lambda_border = 0` gets an identity-style boundary row, so it stays at its
**true** position, and because it is free it feeds that true position into the
interior cotangent rows. That is the configuration in which the interior relaxes
toward a genuinely held boundary. A free vert with **no selected incident face**
falls through to the identity row (§4.4) and stays put.

> Implementation note for testing: because the region is carried by the face
> `SELECT` flags rather than a dedicated slot, a faithful harness sets those
> flags before invoking the operator — selecting the whole mesh as the region.
> To exercise the clean "hold rim, relax interior" behaviour, put **all** the
> region's verts in the `verts` slot and set `lambda_border = 0`; the rim then
> holds at its true position (§6) while the interior moves. Freeing only an
> *interior subset* and locking the rim exercises a **different**,
> selection-dependent path (locked verts at the origin, §3.2 / §4.7) and will
> **not** reproduce a held-boundary relaxation.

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

> **Independent of the §4 corner accumulation.** The length weights are gathered
> in a **separate sweep over edges**, not over face corners. Each qualifying rim
> edge contributes `1 / L` to a per-vertex `length_sum` for both endpoints, and
> nothing about that sweep touches `ring_area`, `vweight`, or the corner
> triple-count of §4. So the accumulate-to-all-three rule and its ×3 pitfall
> (§4) are **confined to the interior cotangent rows**; the boundary length
> weighting is unaffected by it. An implementer fixing a pivot-only `ring_area`
> bug in the interior assembly must leave the boundary `length_sum` sweep
> exactly as written — there is no corresponding triple-count to apply, because
> each rim edge is visited once as an edge, not three times as corners.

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

Everything in this section describes the row of a **free boundary vert** — one
that is in the `verts` slot *and* classified boundary. The cotangent off-diagonals
and the length off-diagonals are **mutually exclusive per row**: an interior
(non-boundary) free vert's row gets cotangent off-diagonals (§4.3); a free
boundary vert's row gets length off-diagonals (possibly none, per the guard). The
distinction is between **row types**, not between which *columns* a row may touch.
An interior cotangent **row** lays an off-diagonal toward **all** of its
corner-triangle neighbours — including boundary and zero-area ones — because the
off-diagonal pass gates on the **row/pivot** vert's interior-eligibility alone
(§4.3). But whether that off-diagonal **survives the solve** depends on the
*column* vert's free/locked status (§3.2 / §4.3):

- A **free** boundary vert appearing as a column of an interior row is a real
  coupling. Its own (length-weighted) row holds it — at `lambda_border = 0`, an
  identity row pinning it to its true position — and that true position feeds the
  interior row. This is the held-boundary relaxation, and it requires the
  boundary vert to be **free**.
- A **locked** vert appearing as a column of an interior row is seen at the
  **origin**: the off-diagonal folds to zero and the spoke is **dropped** (§3.2 /
  §4.7). Its actual position never reaches the interior row.

So the boundary classification decides which **row type** a *free* vert is
assembled into — an interior cotangent row (§4.3 / §4.4) or a §6 length-weighted
row. The free/locked split, separately, decides whether a *column* delivers a
held position or the origin. The two off-diagonal *kinds* never mix within one
row because each vert owns exactly one row of exactly one type.

The effect, **with the whole region free** (§5): the interior relaxes with
curvature-aware cotangent weights at strength `lambda_factor`, while the rim
relaxes (or, at `lambda_border = 0`, stays pinned) with a gentler uniform length
weighting at strength `lambda_border`. Setting `lambda_border = 0` while keeping
the rim **free** is the way to hold the patch boundary fixed at its true position
while smoothing the interior — the boundary diagonal becomes `1`, the
off-diagonals vanish, and each boundary row is the identity, so the rim stays put
*and* feeds its real position to the interior. Locking the rim instead (leaving it
out of `verts`) does **not** achieve this: it feeds the interior the origin (§3.2).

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
   edge, so each contributes nothing to its own length_sum — the §6.3 guard, not
   a length weight, is what keeps their rows finite.
```

</details>

A parity implementation must classify boundary the same way (topological-rim
**or** region-rim), draw the length weights from the **narrower** topological-rim
edge set (§6.2), apply the length-based `lambda_border` row, **and** carry the
empty-`length_sum` guard — or it will diverge (or `nan`) on meshes with a region
rim.

---

## 7. Post-solve validation and write-back

After the solve succeeds, the solution is filtered and applied.

### 7.1 The edge-length sanity gate

Before writing anything, the operator sweeps **every edge of the mesh** — *all*
edges, independent of the region/selection (this sweep is not gated on `SELECT`
or on incidence, unlike §6.2's narrower rim sweep) — and compares each edge's
**solved** length to its **original** length. Define, per edge `(a, b)`:

- `original_length` = distance between the two endpoints' **input** positions
  (their live `co`, read *before* any write-back happens, so the comparison uses
  the pre-smooth coordinates).
- `solved_length` = distance between the two endpoints' **solver variable
  values**. For a *free* endpoint that is its computed position; for a *locked*
  endpoint it is the solver's default, the **origin** (§3.2) — its real `co` is
  never consulted here.

The gate trips when the edge is **too stretched** *or* **too collapsed**:

```
   ratio = solved_length / original_length

   trip  if  ratio > 1.8           // stretched past 180% of the original
         or  ratio < 0.15          // collapsed below 15% of the original
```

Equivalently, written without forming the ratio (the form the comparison
actually uses, so a zero `original_length` never divides):

```
   trip  if  solved_length > original_length * 1.8
         or  solved_length < original_length * 0.15
```

The two thresholds are **fixed constants** — the maximum allowed ratio is
exactly **`1.8`** and the minimum exactly **`0.15`** — not parameters and not
derived from `lambda_*`. When an edge trips, **both** of its endpoints are
marked zero-area, which **excludes them from write-back**: they keep their
**input** positions (§7.2 writes back only verts whose zero-area flag is still
clear). Note the revert is *all-or-nothing per vert and across all axes* — a
tripped vert keeps its entire input coordinate, the axis gate of §7.2 does not
re-enter — and it is **symmetric**: a single blown-up edge reverts the verts at
*both* ends, even the end whose own incident edges were all well-behaved. A vert
can therefore be reverted because a *neighbour* dragged a shared edge out of
range.

This rejects the rare runaway the assembly can produce on pathological
neighbourhoods (near-zero weights, extreme-aspect triangles) without aborting
the whole operator. It is a per-vert safety clamp, not a tunable; a parity
implementation needs the **same two constants** (`1.8` upper, `0.15` lower) and
the **same comparison form** (solved-vs-original edge length, locked endpoints
measured at the origin, revert both endpoints to input) to match BMesh on
degenerate inputs *and* on the locked-surround case below.

**Worked cross-check — the locked-surround bracket.** The constant is most
visible on the §4.7 / §10 locked-rim case, where it is *not* catching numeric
noise but the deliberate origin treatment of locked verts. Consider a domed grid
whose interior is free and whose rim is **locked** (seen at the origin, §3.2).
Each free interior vert that borders a locked rim vert owns an edge whose
`solved_length` is measured as that free vert's **distance to the origin** (the
locked end sits at `(0,0,0)`). Suppose the original interior edges all have
length ≈ `1`. After the solve:

- A free interior vert sitting ≈ `1.5`–`1.7` from the origin has `ratio ≈
  1.5`–`1.7 < 1.8` on its origin-seen edge — **below** the cutoff, so it is
  **kept** (its solved, origin-pulled position is written, §4.7).
- A free interior vert sitting ≈ `3.3` from the origin has `ratio ≈ 3.3 > 1.8`
  — **above** the cutoff, so **both** endpoints of that edge trip and the free
  vert is **reverted to its input position**.

So the `1.8` cutoff partitions the rim-adjacent free interior verts exactly at
the `1.8`× boundary: everything with an origin-seen edge ratio under `1.8` moves,
everything over `1.8` reverts. (The locked rim verts are never written regardless
— they are not in the free set.) This is the mechanism §3.2's second consequence
and §7.1's "load-bearing subtlety" below describe, now with the numeric cutoff
pinned: a re-implementation using a looser upper bound would keep verts BMesh
reverts, and one using a tighter bound would revert verts BMesh keeps.

**Load-bearing subtlety — the gate reads a locked vert at the origin.** The
"solved" length of an edge is computed from the **solver's variable values**, not
from the mesh positions. For a free endpoint that value is its computed position;
for a **locked** endpoint it is the solver's default, the **origin** (§3.2) — the
locked vert's actual position is never consulted here, exactly as it is never
consulted in the assembly. So an edge from a free vert to a **locked** vert is
measured as the free vert's distance **to the origin**. Whenever that
distance-to-origin exceeds **`1.8`×** the edge's original length, the upper
threshold trips and the gate **reverts that free vert to its input position**;
for a free vert any appreciable distance from the origin this is almost always
the case. This is *why*
locking a surround does not produce a clean held-boundary relaxation (§3.2 / §5):
the free verts adjacent to the locked surround are routinely reverted, and those
that survive carry the origin-pull of §4.7. A parity implementation must measure
the locked endpoint at the origin too, or it will keep verts BMesh reverts (and
revert none where BMesh reverts many). When the whole region is free (the §5
idiom) there are no locked endpoints in the region and the gate only catches
genuine numeric runaways, as intended.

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

- **Free boundary vert with `lambda_border = 0`.** Identity row — the rim is
  pinned at its **true** position (§6), and being free it feeds that position to
  the interior. This (free rim + `lambda_border = 0`), **not** locking the rim, is
  the parity-correct "smooth interior, hold boundary" setup (§3.2 / §5).

- **Locked (non-free) vert as a neighbour.** A locked vert is seen by both the
  assembly and the §7.1 gate at the **origin**, never at its own position (§3.2).
  So a free vert adjacent to a locked vert (a) loses that spoke from its row —
  shrinking toward the origin (§4.7) — and (b) is reverted to input by the gate
  whenever its origin-seen edge stretches past `1.8`× its original length (§7.1).
  This makes the operator's
  output depend on the `verts` selection beyond merely "which verts move." Lock a
  surround only if you intend this; to hold a boundary cleanly, free it with
  `lambda_border = 0` instead (§5).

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
  [Laplacian solve prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/laplacian_solve.md)'s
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

- **Headline cotangent relaxation (whole region free).** Smooth a non-flat
  surface (e.g. the domed grid) with the whole mesh as the region **and every
  vert free** (rim included), `lambda_factor > 0`, `lambda_border = 0`, all axes
  enabled. This is the §5 idiom: the rim holds at its true position (identity
  boundary rows) and the interior relaxes toward it. Pins the cotangent assembly +
  solve (§4) against a genuinely held boundary, with **no** locked-vert origin
  effects to confound the comparison. The dome makes it observable (a flat region
  is a fixed point, §4.4).

- **Locked-subset (origin-pull) case.** Free **only** the interior verts and
  **lock** the rim, whole mesh as the region. This is the *selection-dependent*
  path of §3.2 / §4.7: locked rim verts are seen at the origin, so interior→rim
  spokes are dropped (interior verts shrink toward the origin) and the §7.1 gate
  reverts each interior vert whose origin-seen edge to a locked rim neighbour
  ends up longer than `1.8`× its original length (the upper-ratio cutoff). The
  result differs from the whole-region-free run above by a selection-dependent
  amount — it is **not** the reduced-Dirichlet relaxation a naive reading expects.
  A parity implementation must reproduce the origin treatment *and* the gate to
  match; this is the case the existing
  `smooth_laplacian_cotangent_relaxes_domed_grid_interior` scaffold exercises.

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
  prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/laplacian_solve.md): the sparse
  SPD assemble-and-solve. This guide is the operator-side companion that pins the
  **assembly** half (weights, areas, boundary, λ) the prerequisite flags as the
  place parity is actually decided; the prerequisite owns the solver-adoption
  half.
