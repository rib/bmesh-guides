# Triangle Fill

This document describes the **triangle-fill** operation: the "I have a set of
edges that enclose one or more empty regions — span those regions with
triangles" tool. The input is a *set of edges* (not a face, not a single
ordered loop); the operator discovers the closed regions those edges bound,
projects everything onto a best-fit plane, fills each region with a sweep-based
triangulation, and creates the resulting triangles as faces in the mesh. Two
optional post-passes refine the raw fill: **beautify** rotates the fill's
interior diagonals toward better-shaped (more Delaunay-like) triangles, and
**dissolve** removes the fill's interior edges to merge the triangles back into
larger n-gon faces.

It is the workhorse behind the editor's "fill" command on a selected edge loop.
Where `edgeloop_fill` caps a
*single* closed loop with one n-gon, triangle-fill is the general case: many
edges, possibly enclosing several regions and holes, filled with triangles.

```
   input: a closed loop of 6 edges            after fill (use_beauty=false):
   (no face inside)                           strip of 4 triangles

        2 ___________ 3                        2 _______ 3 _______ 4
        /             \                        | \       | \       |
       /               \                       |  \      |  \      |
      1                 4          ===>        |   \     |   \     |
       \               /                       |    \    |    \    |
        \             /                        |     \   |     \   |
         0 _________ 5                          1 _____\ 0 _____\ 5

   six boundary edges, no interior            interior edges 2-0, 3-0, 3-5
                                              give triangles (1,2,0)(2,3,0)
                                              (0,3,5)(3,4,5)
```

The single most important fact about this operator, and the one that governs
its entire test strategy, is in **§1.1**: triangle-fill's fill engine is a
**scanline sweep fill**, *not* a constrained-Delaunay triangulation. It does
**not** consume the [Constrained Delaunay triangulation
prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/constrained_delaunay.md). A
loopmesh implementation that fills with a CDT will produce a *valid but
different* triangulation, which has direct consequences for how the operator
can be A/B-compared (§9).

The face-creation primitive is the triangle form of `BM_face_create_quad_tri`
(the convenience tri/quad constructor, [`../BMESH_API.md`](../BMESH_API.md) §3),
called with a no-double discipline so a triangle whose three edges already exist
reuses them rather than duplicating. The beautify post-pass is the
`beautify_fill` operator (a sibling fill operator, tracked in the
[Fill operators](https://github.com/kurn-app/bmesh-parity/blob/main/BMESH_PARITY.md) overview);
the dissolve post-pass is built from the pairwise form of the composed face
join, `BM_faces_join_pair` ([`../BMESH_API.md`](../BMESH_API.md) §5;
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face join").

---

## 1. Parameters

At the operator (BMOP) level triangle-fill takes one element buffer and three
knobs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The boundary edges to fill. These are treated as an undirected edge *net* — the operator finds the closed regions they bound, it does **not** require them to be given in loop order. Both endpoints of every edge contribute their positions to the fill. |
| `normal` | 3-vector | `(0,0,0)` | The plane normal to project onto. When zero (the default), the operator *derives* a fill normal from the input geometry (§3). When supplied non-zero, it is used directly and the winding-from-boundary heuristic (§4) is skipped. |
| `use_beauty` | bool | `false` | When set, run a beautify pass after the raw fill: rotate the fill's interior edges toward a better-shaped (Delaunay-like) triangulation (§6). |
| `use_dissolve` | bool | `false` | When set, run a dissolve pass after the fill (and after beautify, if both are set): remove every *newly-created interior* edge, joining its two triangles into one face, so the fill comes out as larger n-gons instead of a triangle soup (§7). |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `geom.out` | mixed element set (edges ∪ faces) | Every **new** edge and **new** face the operator created. The input boundary edges are *not* in this slot (they pre-existed); only the interior fill edges and the fill faces are. After a dissolve pass, the joined n-gon faces and the surviving fill edges are reported. |

There is no input-vertex slot: every vertex the fill touches is already an
endpoint of an input edge. The operator **never creates a vertex** — it only
adds interior edges and faces over the existing endpoint set (§2). It also never
deletes an input edge; dissolve only removes edges the fill itself created.

Each new triangle is created with a zero stored normal, and the optional
beautify and dissolve passes run on those. A dissolve merge copies its first
face's stored normal
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "The union's
stored normal"), so a merged face also stores zero inside the body. The operator
carries the framework's normals-refresh flag, so when it runs as the outermost
operator every stored normal in the mesh is recomputed on return
([`../BMESH.md`](../BMESH.md) §11.3). Run nested inside another operator, its
faces keep the zero normal until an outer operator carrying the flag returns.

### 1.1 The fill mechanism is a sweep fill, not a CDT

This is the load-bearing design fact. Triangle-fill projects the input edge net
onto a 2D plane and runs a **scanline sweep triangulation** over the projected
edges — the same general-purpose polygon-with-holes fill engine the editor uses
elsewhere. That engine:

- handles **multiple disjoint regions** and **holes** in a single call (a region
  enclosing another region's loop is filled as an annulus, the inner loop left
  empty) — the region-discovery and hole-handling mechanism is detailed in
  §1.2;
- tolerates **loose edges** (edges in the input that don't bound any region)
  without crashing (the leaf-trim of §1.2.2);
- produces a triangulation that is *some* valid triangulation of each region —
  it is **not** Delaunay-optimal and makes **no** circumcircle guarantee.

The Delaunay-ness only enters *optionally*, and only as a **post-pass**: when
`use_beauty` is set, the beautify operator rotates the fill's interior diagonals
to *approach* a Delaunay triangulation by a local edge-rotation rule (§6). Even
then the result is a *beautified sweep fill*, not a from-scratch CDT, and it can
differ from a true CDT on co-circular configurations.

**Consequence for the CDT prerequisite.** The
[CDT prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/constrained_delaunay.md)
listed triangle-fill as its "clearest case" with an explicit hedge. The hedge
resolves to: **triangle-fill does not consume the `CdtProvider`.** A loopmesh
triangle-fill that is faithful to BMesh's *output* is built on a sweep fill +
optional beautify, not on `spade`. A CDT-backed fill is a legitimate alternative
*implementation* that produces a valid-but-different triangulation, so it cannot
be isomorphism-pinned to BMesh (§9) — but it is not what BMesh *does*. The CDT
remains the right tool for the operators whose contract is explicitly "Delaunay
triangulation of a constrained region"; triangle-fill's contract is "any valid
triangulation of the bounded regions, optionally beautified," which the sweep
engine satisfies directly.

### 1.2 Region discovery and hole association

§1.1 describes *what* the sweep engine does (multiple regions, holes, loose
edges) by its outcomes. This section describes *how*, in enough detail to
implement the region-discovery + with-holes fill from this guide alone. It runs
as four phases, in order, on the projected 2D edge net:

1. **Decompose the net into connected components** (§1.2.1).
2. **Drop loose edges and dangling chains** (§1.2.2).
3. **Coalesce overlapping components into fill regions** (§1.2.3), then
4. **Sweep-fill each region, with the sweep itself handling holes** (§1.2.4).

(Phases 3 and 4 together are the single "fill, holes and all" step; they are
split into two sub-sections only because the coalescing rule and the sweep are
independent ideas.)

The single most important structural fact — and the one that makes this far
simpler than it first appears — is in §1.2.3 (and §1.2.4 explains why it
works): **there is no separate point-in-polygon nesting test, and no explicit
hole→outer-loop pairing step.** The engine never computes "loop B is inside
loop A." Instead, two loops whose 2D bounding boxes overlap are thrown into the
*same* fill region, and the sweep-fill's own triangle-validity test (a
point-in-triangle check it must run anyway) naturally refuses to emit any
triangle that would cover the hole. The annulus "falls out" of the sweep; it is
never reasoned about directly.

#### 1.2.1 Net → connected components

The input is an undirected edge net over a shared vertex set. The first step
labels each vertex and edge with a **component number** so that two elements
share a number exactly when they're reachable from each other through the net.

This is plain connected-component labelling, with one wrinkle worth matching
for determinism. Walk the vertices in input order; for the first vertex still
unlabelled, assign it a fresh component number and then **flood the label
outward** across incident edges until no more elements can be reached:

```rust
let mut next_component = 0;
for v in verts {                       // input order
    if v.component.is_some() { continue; }
    let c = next_component; next_component += 1;
    v.component = Some(c);
    // flood: repeatedly sweep the *edge* list, pulling unlabelled
    // endpoints into component c, until a full sweep makes no progress.
    loop {
        let mut progressed = false;
        for e in edges {               // one full sweep of the edge list
            if e.a.component == None && e.b.component == Some(c) {
                e.a.component = Some(c); e.component = Some(c); progressed = true;
            } else if e.b.component == None && e.a.component == Some(c) {
                e.b.component = Some(c); e.component = Some(c); progressed = true;
            } else if e.component == None
                   && e.a.component == Some(c) && e.b.component == Some(c) {
                e.component = Some(c); progressed = true;   // diagonal within c
            }
        }
        if !progressed { break; }
    }
}
```

The flood is a fixed-point loop over the whole edge list rather than a
neighbour-following traversal — this is what lets it pick up an interior
*diagonal* edge (both endpoints already in the component, but the edge itself
not yet labelled), which a strict boundary walk would miss. The sweep direction
through the edge list does not affect the final labelling — only how many passes
the fixed point takes to settle — so an implementation may sweep in any fixed
direction.

After this step every vertex and edge carries a component number, and the net
is partitioned into `next_component` disjoint components. A simple closed loop
is one component; two disjoint loops are two components; the rim of an annulus
(outer loop + inner loop, not touching) is **two** components at this stage —
they have not yet been associated.

Call this the **region-find pass**: it isolates the distinct connected
sub-nets ("regions") of the input.

#### 1.2.2 Dropping loose edges and dangling chains

A region is bounded only by edges that participate in a closed cycle. Edges
that dangle — a vertex of valence 1, or a whole chain of edges leading to a
dead end — bound no region and must be pruned before filling, or the sweep
would try to fill across them.

The rule is an **iterative leaf-trim**: count edges per vertex, then repeatedly
remove every edge incident to a valence-1 vertex (decrementing the other
endpoint's count), until no valence-1 vertex remains.

```rust
// edge_count[v] already tallied from the net
let mut changed = true;
while changed {
    changed = false;
    for e in edges.iter_surviving() {
        // a leaf edge has at least one valence-1 endpoint; removing it
        // frees the *other* endpoint, so decrement that one's count.
        let other = if edge_count[e.a] == 1 {
            Some(e.b)
        } else if edge_count[e.b] == 1 {
            Some(e.a)
        } else {
            None
        };
        if let Some(other) = other {
            edge_count[other] -= 1;
            drop_edge(e);              // also retires the now-isolated leaf vertex
            changed = true;
        }
    }
}
```

A single dangling edge vanishes in one pass; a chain of `k` dangling edges
peels off one edge per pass from the free end inward. A vertex that is the
junction of three edges where one branch is a dead-end chain keeps its two
cycle edges and loses the chain. If trimming removes *every* edge (the net was
entirely open, no cycle anywhere), the fill produces nothing — this is the
"open chain that never closes" edge case in §8.

Call this the **loose-edge trim pass**. It is skippable when the caller
guarantees a clean simple loop (no dangling edges); triangle-fill always enables
it because its input is an arbitrary user edge selection.

> **One subtlety worth reproducing:** before the leaf-trim, the engine snaps a
> valence-1 vertex that lies *on* (within an epsilon of) another component's
> edge into that edge — splitting the edge at that point and welding the chain
> in. This rescues a "T-junction" where the user's selection touches a loop at
> a vertex that isn't one of the loop's own vertices. It is an epsilon-geometry
> nicety, not core to region discovery; a first implementation may omit it and
> simply trim such a vertex as a leaf. Note it as a known minor divergence.

#### 1.2.3 Hole association by bounding-box coalescing

After §1.2.1 the annulus is two components: an outer loop and an inner loop.
The sweep-fill in §1.2.4 has good *automatic* hole handling, but it fills one
component at a time — so the two loops of an annulus must first be **merged
into a single fill region** before the sweep runs, or the inner loop would be
filled as its own separate disk (exactly the wrong outcome).

The merge rule is deliberately crude and purely combinatorial — **no
point-in-polygon test, no signed-area test, no winding parity**:

- Compute each component's 2D axis-aligned bounding box (min/max of its
  projected vertex coordinates).
- Two components are *coalesced into one region* whenever their bounding boxes
  **overlap** (a cheap rectangle-intersection test). Coalescing is transitive
  and is computed as a union-find / target-map over the components: if A's box
  overlaps B's, B is retargeted to A; then anything overlapping B is also
  pulled under A, recursively.
- Coalescing relabels the merged component's vertices and edges to the target
  component number and unions the two bounding boxes.

```rust
// target[c] starts as c (each component is its own region)
for a in 0..num_components {
    if target[a] != a { continue; }       // already absorbed
    coalesce_overlapping_into(a, &boxes, &mut target);  // recursive, transitive
}
// then relabel: every component c with target[c] != c is merged into target[c]
```

Because the test is bounding-box overlap, an inner hole-loop (whose box is
strictly contained in the outer loop's box, hence overlapping it) is always
coalesced into its enclosing region — which is the goal. The crudeness is
intentional and is the reason the comment in
[`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) (§1,
out-of-scope note) defers hole handling "to a higher level": the higher level
does **not** do precise nesting; it does box-overlap coalescing and leans on
the sweep. Two genuinely-disjoint regions whose boxes happen to overlap
(e.g. two side-by-side loops with interleaving bounding boxes but no actual
nesting) are *also* coalesced and filled as one region — this is accepted; the
sweep still produces a valid triangulation of the combined vertex set, and the
box test is only an optimisation that decides which components to fill in one
sweep versus separately. The correctness of the final triangulation does not
depend on the box test being a true nesting test (§1.2.4 explains why).

Call this the **hole-coalesce pass**. It runs only when hole handling is
requested and there is more than one component. With a single component (a plain
simple loop) it is skipped entirely — which is the common case the existing
single-loop machinery (§5) already covers.

#### 1.2.4 The sweep fill, and why holes come out empty

Each surviving region (one component, or a coalesced set of components) is
triangulated by a **monotone-style sweep** over the projected 2D vertices. This
is the engine that replaces the ear-clip kernel for the with-holes case; it is
*not* the ear-clipping triangulator documented in
[`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §7 (that
one accepts only a single boundary in cycle order and has no hole support).

The idea is a **monotone sweep with an interior-vertex rejection test and a
hole-bridging splice**. Conceptually:

- Impose a total order on the region's vertices — top to bottom by projected
  height, breaking ties by horizontal position. This order is what makes the
  sweep monotone: the fill always advances "downward," never revisiting a vertex
  above the front.
- At each vertex keep its incident region edges in angular order (by the
  direction each edge departs the vertex), so that two angularly-adjacent edges
  bound a small open *wedge* with the vertex as its apex.

The sweep walks the vertices in that order and, at each apex, looks at a pair of
angularly-adjacent edges. The two far endpoints of those edges plus the apex
form a **candidate triangle** that the wedge is offering to fill. Each candidate
is resolved by one test:

1. **Candidate.** The wedge at an apex, together with the two endpoints its two
   bounding edges reach, proposes a triangle to emit.
2. **Interior-vertex test — the hole guard.** Check whether any *other*
   still-unconsumed region vertex lying below the apex falls strictly inside the
   candidate triangle. The inclusion check is the same closed three-edge
   side-test used by the ear-clip inclusion test
   ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
   §7.3) — a point is inside when it lies on the interior side of all three
   directed edges. Here, though, that test is not a performance refinement: it
   is *the* mechanism that makes holes work.
3. **Splice toward the sharpest interior vertex (on rejection).** If some vertex
   lies inside the candidate triangle, the triangle is rejected. Instead the
   sweep adds a fresh interior diagonal from the apex to the interior vertex
   that opens the **sharpest** corner at the apex — the one whose direction is
   closest to one of the wedge's bounding edges — then re-examines the now-split
   wedge. When that interior vertex belongs to a hole's loop, the new diagonal
   is a **bridge**: it stitches the hole's boundary into the region's boundary,
   after which the merged boundary is a single chain the sweep keeps consuming.
4. **Emit (on acceptance).** If no vertex lies inside, emit the candidate as a
   fill triangle, retire the wedge, and record the closing diagonal between the
   triangle's two lower corners (reusing it if it already exists) so the front
   advances past the gap the triangle just filled.

Repeat until every wedge has been resolved. The triangles emitted are *some*
valid triangulation of the region-with-holes — the same "any valid
triangulation" contract as §1.1 — with the **inner loop left empty**: any
candidate that would span the hole's interior necessarily encloses a hole-loop
vertex, so step 2 always rejects it and forces a bridging splice (step 3)
instead of an emit.

This is why §1.2.3's bounding-box coalescing does not need to be a true nesting
test: whether or not two coalesced loops are actually nested, the sweep's
per-candidate interior test independently refuses to fill across any loop that
sits inside a candidate triangle. Coalescing only decides *which vertices share
a sweep*; the sweep's geometry decides *what gets filled*. A parity-faithful
implementation must reproduce both the sharpest-corner splice choice (step 3)
and the inside/outside sense of the inclusion test (step 2), because together
they determine which valid triangulation is produced and where the bridge
diagonals land.

```
   annulus input: outer square loop + inner square loop (a hole)
   two components after §1.2.1; coalesced to one region by box overlap (§1.2.3)

        A───────────────B
        │               │     two square loops, the inner one a hole;
        │   a───────b   │     after coalescing (§1.2.3) their vertices share
        │   │ HOLE  │   │     one sweep region, but no triangle exists yet —
        │   │       │   │     the band between the loops is still empty.
        │   d───────c   │
        │               │
        D───────────────C

   After fill, the annular band is tiled by 8 triangles and the hole is empty.
   The single bridge diagonal A-a (step 3) splices the inner loop into the
   outer boundary, turning the annulus into one chain the sweep can walk; each
   of the band's four corner quads then splits into two triangles by one
   diagonal. Below, every visible diagonal stroke is one named band edge:

        A───────────────B       bridge   : A-a (closes the annulus)
        │ ╲     ╱       │       top quad   A-B-b-a -> (A,B,b)(A,b,a)   [diag A-b]
        │  a───────b    │       right quad B-C-c-b -> (B,C,c)(B,c,b)   [diag B-c]
        │  │ empty │ ╱  │       bottom q.  C-D-d-c -> (C,D,d)(C,d,c)   [diag C-d]
        │  │ hole  │    │       left quad  D-A-a-d -> (D,A,a)(D,a,d)   [diag D-a]
        │  d───────c    │
        │ ╲       ╱     │       Five fill diagonals total: bridge A-a plus
        D───────────────C       A-b, B-c, C-d, D-a; eight triangles, no edge
                               crosses the hole.

   The four interior hole edges a-b, b-c, c-d, d-a survive un-filled, bounding
   the empty hole; no candidate triangle ever covers the hole's interior
   because step 2's interior-vertex test always finds a hole vertex inside it.
```

When the fill faces are materialised back in the mesh (§5), the inner loop's
four edges remain as a hole rim with the fill's triangles on their *outer*
side only — exactly the annulus outcome §8 asserts.

---

## 2. The structural picture

The operator is purely **additive over a fixed vertex set**:

- **No vertex is created.** Every triangle corner is an existing endpoint of an
  input edge. There is therefore *no positional drift* in the vertex set: the
  output verts are exactly the input edge endpoints.
- **Interior edges are created with a no-double discipline.** Each fill triangle
  has up to three edges; the boundary edges already exist (they are input
  edges), and the interior diagonals are created fresh — unless a diagonal
  happens to coincide with an already-existing edge, in which case it is reused.
  Only the freshly-created interior edges land in `geom.out`.
- **Faces are created per fill triangle**, in a winding consistent with the
  derived or supplied normal (§3, §4). Each new triangle is flagged so the
  beautify and dissolve passes know which faces are "the fill" versus
  pre-existing geometry.

The radial-cycle consequence: each new interior edge starts with a radial cycle
of the two fill triangles flanking it; each input boundary edge gains its one
fill triangle on its radial cycle (so a boundary edge that previously had one
face — the region was a hole in an existing surface — becomes manifold, and a
boundary edge that had zero faces — a free wire loop — gains its first face).

---

## 3. Deriving the fill normal

The fill is a 2D operation, so the operator needs a plane to project onto. A
non-zero `normal` parameter supplies it directly. When `normal` is zero, the
operator derives one from the input edges by summing per-corner cross products
(§3.1, §3.2). Whichever way it was obtained, the normal also fixes which side the
fill faces before any winding vote (§3.3). The input loop need not be planar or
convex.

### 3.1 Corner normals

**Visit order.** Vertices are visited in the order they first appear while walking
the input `edges` buffer from its start, each edge contributing its first stored
endpoint and then its second. A vertex seen again later keeps its first position.
Both the corner list below and the fallback sum in §3.2 use this order.

**Which vertices are corners.** A vertex is a corner when exactly two edges of
the input set meet at it. Edges at the vertex that are not in the input set are
ignored. A vertex with three or more input edges is not a corner. The count is
taken over the whole input set before the loose-edge trim of §1.2.2, so the inner
vertices of a dangling chain are corners and contribute to the normal even
though the sweep later drops their edges.

**The corner normal.** At corner `v`, call `near` the far end of the shorter of
its two input edges and `far` the far end of the longer one. The corner normal is

```text
corner_normal = (near - v) × (far - v)
```

which is the normal of the triangle `v → near → far`. Lengths are compared as
squared lengths in single precision. When the two squared lengths are exactly
equal, the edges are taken in the order a walk of `v`'s disk cycle from its
anchor reaches them
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5, "The disk's
anchor edge"), not in input-buffer order. With `first` and `second` the far ends
of the edge reached first and second,

```text
corner_normal = (first - v) × (second - v)      // only when the lengths tie
```

On a vertex whose edges were created in order and never removed, disk order is
the order the two edges were attached to `v`. The corner's **magnitude** is the
squared length of `corner_normal`, summed `x² + y² + z²` in that order.

Negating both difference vectors leaves a cross product unchanged, bit for bit,
so it does not matter whether the directions are taken into `v` or out of it.
Swapping the two operands negates it, and the sign reaches the output face
winding (§3.3).

### 3.2 Accumulating the normal

1. **Sort** the corners by magnitude, largest first. Corners of equal magnitude
   keep visit order. BMesh sorts with the C library's `qsort`, which does not
   promise stability, but the GNU C library's implementation used by the
   reference build is a merge sort and keeps equal keys in order. A parity
   implementation uses a stable sort. The first corner after sorting is the
   **seed**: the corner of largest magnitude, and among equal magnitudes the
   first visited.
2. **Accumulate.** Set the running sum to the seed's corner normal. Then walk the
   sorted corners from the first, the seed included, so the seed is counted
   twice. Negate any corner normal whose dot product with the running sum is
   negative, and add it to the sum. A dot product of exactly zero keeps the
   corner's sign. Zero-magnitude corners (straight corners) add nothing.
3. **No corners at all.** When no visited vertex is a corner, the sum is
   instead the sum of the stored normals of every visited vertex. This fallback
   applies only when the corner list is empty. If corners exist but every one
   has zero magnitude (a closed collinear loop), the stored vertex normals are
   not consulted and the sum stays zero.
4. **Normalise, with a zero guard.** If the squared length of the vector is
   greater than `1e-35`, divide it by its length. Otherwise, including when any
   component is NaN (the comparison then fails), the fill normal is +Z. The
   guard runs on the supplied path as well. A `normal` parameter counts as
   supplied unless all three components are exactly zero, so a tiny or NaN
   supplied normal becomes +Z and the vote of §4 stays skipped.

```rust
const MIN_NORMAL_LENGTH_SQUARED: f32 = 1.0e-35;

/// Returns the fill normal and whether the §4 vote may run.
fn fill_normal(mesh: &Mesh, input_edges: &[EdgeRef], supplied: Vec3) -> (Vec3, bool) {
    let derived = supplied == Vec3::ZERO; // exact test on all three components
    let raw = if derived { corner_normal_sum(mesh, input_edges) } else { supplied };
    let length_squared = raw.length_squared();
    // `>` is false for NaN, so a NaN vector also falls back to +Z
    let normal = if length_squared > MIN_NORMAL_LENGTH_SQUARED {
        raw / length_squared.sqrt()
    } else {
        Vec3::Z
    };
    (normal, derived)
}

fn corner_normal_sum(mesh: &Mesh, input_edges: &[EdgeRef]) -> Vec3 {
    let visit_order = vertices_in_first_appearance_order(mesh, input_edges);
    let mut corners: Vec<(f32, Vec3)> = Vec::new();
    for &v in &visit_order {
        // the two input edges at v, in disk-walk order from v's anchor
        let Some([edge_a, edge_b]) = exactly_two_input_edges(mesh, v, input_edges) else {
            continue;
        };
        let to_a = mesh.position(mesh.other_vert(edge_a, v)) - mesh.position(v);
        let to_b = mesh.position(mesh.other_vert(edge_b, v)) - mesh.position(v);
        // shorter direction first; on an exact tie, disk order
        let corner_normal = if to_a.length_squared() > to_b.length_squared() {
            to_b.cross(to_a)
        } else {
            to_a.cross(to_b)
        };
        corners.push((corner_normal.length_squared(), corner_normal));
    }

    if corners.is_empty() {
        return visit_order.iter().map(|&v| mesh.stored_normal(v)).sum();
    }

    corners.sort_by(|a, b| b.0.total_cmp(&a.0)); // stable, largest first
    let mut sum = corners[0].1; // the seed, counted again in the loop
    for &(_, corner_normal) in &corners {
        sum += if sum.dot(corner_normal) < 0.0 { -corner_normal } else { corner_normal };
    }
    sum
}
```

The normal is derived once per call, from every input edge, before regions are
found. Two disjoint loops filled in one call share one projection plane and one
default facing.

### 3.3 Which side the fill faces

Every triangle the sweep emits faces along the fill normal `n`: seen from the tip
of `n`, its corners run counter-clockwise. This holds whether `n` was supplied or
derived, for every region in the call, including a region that is a single
3-vertex loop (§4.1). A supplied normal is final. A derived normal is the
default, and the winding vote of §4 may flip the whole fill.

The facing comes from the sweep's 2D frame. The projection uses a rotation whose
third axis is `-n`, so the 2D axes satisfy `x × y = -n`. At each apex the sweep
emits its candidate triangle (§1.2.4) as `(lower-left end, apex, lower-right
end)`, which is clockwise in that frame. Clockwise about `-n` is
counter-clockwise about `n`. An implementation that projects differently must
still produce triangles facing `+n`.

For a planar loop every corner normal is parallel to the plane normal, so the
alignment step only fixes signs and the derived normal points the same way as
the seed's corner normal. A free planar fill therefore faces the corner normal
(§3.1) of the seed (§3.2 step 1).

```text
   unit square, edges created and passed in the order
   e0 = 0-1, e1 = 1-2, e2 = 2-3, e3 = 3-0

     3 ─────── 2      all four corners tie on magnitude; the seed is vertex 0,
     │         │      the first endpoint of e0. Its edges tie on length, so
     │         │      disk order decides: e0 then e3, giving
     │         │      (1 - 0) × (3 - 0) = +Z.
     0 ─────── 1      Every fill triangle faces +Z, so the outline, and the
                      n-gon left by use_dissolve, wind 0 → 1 → 2 → 3.

   2 × 1 rectangle, same vertex and edge order

     3 ───────────────── 2    the corners still tie on magnitude, so the seed
     │                   │    is again vertex 0. Its edge e3 (length 1) is
     │                   │    shorter than e0 (length 2): near = 3, far = 1,
     0 ───────────────── 1    (3 - 0) × (1 - 0) = -Z.
                              Every fill triangle faces -Z, so the outline
                              winds 0 → 3 → 2 → 1.
```

The two shapes have the same vertex order and the same edge order, yet fill with
opposite windings, because the seed corner's edge lengths decide the sign.

---

## 4. Winding: agreeing with existing boundary faces

A free wire loop has no inherent "front" — either winding is equally valid. But
when the fill abuts existing faces (the loop is the rim of a hole in an existing
surface), the fill triangles should wind the *same way* as those neighbours so
the patched surface has coherent normals.

The operator detects this case while reading the input: if **any** input edge is
a **boundary edge** (an edge with exactly one face already — `BM_edge_is_boundary`,
[`../BMESH_API.md`](../BMESH_API.md) §6), the fill is "rim-of-a-hole" and a
winding vote is taken. This vote runs **only** when the normal was *derived*
(a supplied non-zero `normal` is taken as authoritative and skips the vote).

The vote runs after the sweep, over every triangle it produced in the call, and
before any face is built. For each triangle side, taken in the triangle's
winding as the directed pair `a → b`, look up an existing edge between `a` and
`b`. The side votes only if that edge exists, is in the input set, and is a
boundary edge. A boundary edge outside the input set does not vote, even when a
fill diagonal lands on it. The vote is:

- `+1` when the edge's one existing face runs it `b → a`, opposite to the
  triangle. The two faces would have coherent normals.
- `-1` when the existing face runs it `a → b`, the same way as the triangle.

If the total is negative, every fill triangle is flipped by swapping its second
and third corners. A total of zero or more keeps the sweep's winding, which faces
the derived normal (§3.3).

There is one tally and one decision per call, not per region. Triangles of every
region add to the same total, and the flip, when taken, applies to every region.
A region with no boundary input edge contributes nothing to the total but still
follows the decision: a free loop filled in the same call as the rim of a hole is
flipped whenever the rim is.

```
   Two faces that share one manifold edge have coherent normals exactly when
   they traverse that shared edge in OPPOSITE directions.

   In both panels the existing neighbour traverses the shared edge 1->0
   (its winding runs ... 1 then 0 ... along this edge).

   AGREE (keep)                                 DISAGREE (flip all fill tris)
   fill traverses 0->1, opposite the            fill traverses 1->0, same as
   neighbour -> coherent normals                neighbour -> incoherent normals

       existing face                                existing face
      ┌────[1->0]────┐                             ┌────[1->0]────┐
      0──────────────1                             0──────────────1
      └────[0->1]────┘                             └────[1->0]────┘
         fill (kept)                                  fill (flipped)
```

A fill triangle whose edge along the shared boundary runs *opposite* to the
neighbour's traversal is coherent and is kept; one that runs the *same*
direction as the neighbour is incoherent, and the whole fill is flipped to
restore coherence.

### 4.1 A 3-vertex loop

A closed loop of three edges is filled like any other region: its normal comes
from §3, the sweep emits one triangle facing it (§3.3), and the vote of §4
applies. Its three corners have the same magnitude in exact arithmetic, the
square of twice the triangle's area, but the single-precision values can differ
in their last bits. The seed rule (§3.2 step 1) compares the computed values,
so the seed is not always the first visited corner.

---

## 5. Building the fill faces (the surgery)

Once the sweep engine returns its list of triangles (each a triple of input
vertices) and the winding is settled, the operator materialises them:

For each fill triangle `(a, b, c)`:

1. **Create the face** with the triangle form of `BM_face_create_quad_tri`
   ([`../BMESH_API.md`](../BMESH_API.md) §3), passing the three verts and the
   no-double flag. The no-double discipline means: any of the three edges that
   already exists (the boundary edges always do; an interior diagonal might if
   the net pre-wired it) is reused, and only genuinely-missing edges are
   created. The face is built in the settled winding (§4).
2. **Flag the new face** as "fill" so the beautify and dissolve passes can find
   exactly the faces this operator created.
3. **Flag each of the face's edges that is *not* an input boundary edge** as a
   "new" interior edge. These are the edges that (a) go into `geom.out`, and (b)
   are the candidates the dissolve pass will remove (§7). Boundary input edges
   are never flagged new — they pre-existed and must survive.

Because the fill never creates a vertex and reuses every coincident edge, two
fill triangles sharing a diagonal share the *same* edge object, so that diagonal
ends up with both triangles on its radial cycle — exactly the manifold-interior
configuration the dissolve pass needs.

---

## 6. The `use_beauty` pass

When `use_beauty` is set, after the raw fill is built the operator runs the
**beautify_fill** operator over the fill faces and edges (the sibling fill
operator tracked in the [Fill operators](https://github.com/kurn-app/bmesh-parity/blob/main/BMESH_PARITY.md)
overview). Beautify walks the fill's interior edges and, for each manifold interior edge
shared by two fill triangles, considers **rotating** it: the edge `{a,c}` shared
by triangles `(a,b,c)` and `(a,c,d)` can be replaced by the *other* diagonal
`{b,d}` of the quad `a,b,c,d`. The rotation is taken when it improves a local
triangle-quality measure (an angle / circumcircle criterion that drives the
fill toward a Delaunay-like triangulation), and the pass repeats until no
rotation improves the fill.

The effect is purely a re-triangulation of the *interior*: the boundary edges
and the vertex set are untouched; only which interior diagonals are present
changes. The operator merges beautify's output faces and edges back into its own
"fill" flag set so the dissolve pass (if also requested) sees the beautified
edges.

The detailed edge-rotation rule and quality measure are the beautify operator's
own contract; this operator simply invokes it over the fill region. The key
point for triangle-fill is that beautify *approaches* but does not *guarantee* a
true CDT (§1.1): it is a local hill-climb from the sweep fill, so on degenerate
(co-circular) configurations it can settle on a different triangulation than a
from-scratch constrained-Delaunay solver would.

---

## 7. The `use_dissolve` pass

When `use_dissolve` is set, the operator removes the fill's interior edges to
merge the triangles into larger faces — turning a triangulated fill into an
n-gon (or a small set of n-gons) fill. This runs **after** beautify, so it
dissolves the beautified triangulation when both flags are set.

The pass walks every edge flagged "new" interior (§5) and, for each:

- If the edge is **manifold** (`BM_edge_is_manifold`,
  [`../BMESH_API.md`](../BMESH_API.md) §6 — exactly two faces on its radial
  cycle), join its two faces into one with `BM_faces_join_pair` (the composed
  face join's pairwise form in its non-deleting mode,
  [`../BMESH_API.md`](../BMESH_API.md) §5;
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9), then kill
  the now-edgeless edge. The joined face is re-flagged "new" so a chain of
  interior edges collapses progressively into one face.
- If the edge ended up with **no** faces (a loose interior edge — possible in a
  degenerate net), kill it.
- If the edge has **one or three-plus** faces (a non-manifold artifact of
  degenerate input), leave it alone — joining is undefined there.

The net result with `use_dissolve` set is that a simple convex loop fills to a
**single n-gon face** (every interior diagonal dissolved away), while a loop with
genuine concavities or holes dissolves as far as the manifold-join rule allows.
This is the path the editor's "fill then make n-gon" behaviour rides on.

```
   raw fill (4 triangles)                  after use_dissolve (1 n-gon)

     5 _______ 4 _______ 3                  5 _______ 4 _______ 3
     |       / |       / |                  |                   |
     |  A   /  |  C   /  |                  |                   |
     |     / B |     / D |       ===>       |                   |
     |    /    |    /    |                  |                   |
     0 _/______1 _/______2                  0 _______ 1 _______ 2

   strip fill, four triangles:             the three interior edges
     A=(5,4,0)  B=(0,4,1)                   4-0, 4-1, 3-1 are dissolved
     C=(4,3,1)  D=(1,3,2)                   by joins; the six boundary edges
   interior edges: 4-0, 4-1, 3-1           0-1-2-3-4-5 survive
```

Note dissolve only ever removes edges *the fill created*; the input boundary
edges are never flagged "new", so they always survive. A dissolve pass therefore
cannot dig past the fill region into the surrounding mesh.

---

## 8. Edge cases

- **Empty / single-edge input.** Fewer than three edges cannot bound a region;
  the sweep finds no triangles and the operator creates nothing. `geom.out` is
  empty.
- **Open (non-closed) edge net.** The sweep fills only the *closed* regions; a
  dangling chain of edges that doesn't close bounds no region and is ignored.
  No error — the operator fills what it can.
- **Multiple disjoint loops.** Each closed loop is a separate connected
  component (§1.2.1) and is filled independently in the one call; the output is
  the union of all fills. This is why the input is an edge *set*, not a single
  ordered loop. The loops are triangulated separately but share one derived
  normal (§3.2) and one winding decision (§4), so every loop faces the same side
  of that normal. (Disjoint loops whose 2D bounding boxes happen to overlap are
  coalesced into one sweep per §1.2.3, but still produce a valid triangulation
  of the combined vertex set.)
- **A loop enclosing a hole (annulus).** When one input loop sits inside
  another, the sweep fills the *annular* region between them and leaves the
  inner loop empty — the inner loop is treated as a hole, not filled. The
  mechanism (§1.2.3 / §1.2.4): the two loops are coalesced into one fill region
  by bounding-box overlap (no explicit nesting test), then the sweep's
  per-triangle interior-vertex test refuses to emit any triangle that would
  cover the inner loop, splicing bridge diagonals from the outer boundary to the
  inner loop instead. The hole "falls out" of the sweep; it is never reasoned
  about directly. This is the multi-loop / holes capability of the sweep engine
  (§1.1).
- **Non-planar input loop.** The fill is computed in the projection plane (§3),
  so a strongly non-planar loop is filled "as seen from" the derived normal. The
  triangulation is valid in projection; the 3D triangles inherit the input
  vertex positions, so they are non-planar in 3D but topologically correct. A
  badly non-planar loop can self-overlap in projection and produce a poor (but
  still valid-topology) fill — supplying an explicit `normal` is the escape
  hatch.
- **Collinear / degenerate input.** Collinearity by itself does *not* make the
  fill a no-op. A **closed** loop whose vertices are collinear still bounds a
  region topologically: the normal cannot be derived, so the +Z fallback (§3.2)
  takes over and projects the loop onto a line, but the sweep still emits the
  usual n−2 triangles for an n-vertex loop. Those triangles are *zero-area
  slivers* — degenerate in 3D, yet a topologically valid fan (correct vertex
  set, edge count, boundary preservation, and face-corner histogram). A
  5-vertex closed collinear loop, for instance, fills as 3 sliver triangles, not
  nothing. The "creates nothing" outcome belongs to input that bounds **no
  closed region at all** — fewer than three edges (see *Empty / single-edge
  input*) or an open chain that never closes (see *Open (non-closed) edge net*) —
  and is a consequence of there being no region to sweep, not of the geometry
  being collinear.
- **Loop is the rim of an existing hole.** The winding vote (§4) fires (some
  input edge is a boundary edge) and the fill is oriented to match the existing
  surface, patching the hole with coherent normals.
- **Interior diagonal already exists in the mesh.** The no-double face creation
  (§5) reuses it rather than duplicating; that pre-existing edge is *not* flagged
  "new", so a subsequent dissolve pass will not remove it.
- **`use_beauty` + `use_dissolve` together.** Beautify runs first (re-triangulate
  toward Delaunay), then dissolve collapses the beautified interior — so the
  n-gon boundary is the same as dissolve-without-beauty (dissolve removes *all*
  interior edges regardless of which diagonals beautify chose), but any interior
  edges that *survive* dissolve (non-manifold cases) reflect the beautified
  layout.

---

## 9. Equivalence and testing

Triangle-fill is **not naively isomorphism-comparable** against BMesh, and the
reason is the same structural fact as for the
[convex hull](CONVEX_HULL.md) (§9): the *vertex set* is exactly comparable but
the *interior triangulation* is not unique.

- The **vertex set is exactly comparable.** The fill creates no vertices, so the
  output verts are precisely the input edge endpoints — no positional drift, an
  exact free check.
- The **boundary is exactly comparable.** The input edges survive verbatim; the
  fill never removes or moves them.
- The **interior triangulation is not comparable** in the default
  (`use_beauty = false`) case. The sweep fill produces *a* valid triangulation,
  but a loopmesh implementation using a different sweep order — or a CDT (§1.1) —
  legitimately produces a *different* triangulation of the same region. Same
  boundary, same vertices, different interior diagonals; both valid,
  non-isomorphic.

This drives the comparison strategy, in increasing order of what each needs:

1. **`use_dissolve = true` whole-mesh isomorphism (the cleanest strict A/B).**
   When the fill is fully dissolved to a single n-gon (a convex / simple loop),
   the interior triangulation is *gone* — the result is one n-gon over the
   boundary, which **is** isomorphism-comparable regardless of how either side
   triangulated internally. This is the natural first strict scaffold: fill a
   convex loop with `use_dissolve = true` on both sides and compare canonical
   forms. It sidesteps the non-uniqueness entirely. (For loops that dissolve to
   more than one n-gon, the dissolved n-gon *set* is still far more stable than
   the raw triangulation, though not always unique.)
2. **Triangle-count + boundary invariants (always available, default case).**
   For the raw (`use_beauty = false`) fill, assert invariants rather than
   isomorphism: the output is exactly `region_vertex_count − 2` triangles per
   simply-connected region (the sweep, like any fan-free triangulation of a
   simple polygon, emits `n − 2` triangles), every output face is a triangle,
   the boundary edges all survive, the vertex set is unchanged, and the filled
   region's total area equals the polygon area (no gaps/overlaps). This needs the
   invariant/property mesh-comparison layer (`bmesh-parity/FOLLOWUPS.md`), which
   is not yet built.
3. **Injected-triangulation isomorphism (strict, default case).** If both sides
   are fed the *same* triangulation — i.e. loopmesh's fill and BMesh's fill use
   the identical interior diagonals — the raw output is isomorphism-comparable.
   This is the analogue of the convex-hull "inject the same hull" strategy and is
   the only way to strictly A/B the raw surgery; it needs a standalone-callable
   fill shim (see "Oracle availability" below).

### Oracle availability

Running BMesh's `triangle_fill` BMOP as an A/B oracle needs a `bms_triangle_fill`
FFI shim in `bmesh-sys`. **No such shim exists today.** The only triangulation
shim present (`bms_face_triangulate`) wraps the *triangulate-an-existing-face*
path, which is a different operation — it cuts an existing n-gon into triangles;
it does not fill a closed edge loop. The BMOP itself *is* compiled into the
vendored cut (it is a registered operator, unlike the convex-hull dead-end where
the BMOP was compiled out), so a shim is genuinely landable — it just hasn't been
written.

Until that shim lands, a runnable A/B scaffold is **deferred**: strategy 1 (the
clean `use_dissolve` whole-mesh isomorphism) is the first scaffold to write the
moment a `bms_triangle_fill` shim exists, because it is strict, needs no new
comparison infrastructure, and exercises the whole operator end to end.

Strong cases to cover once the shim lands (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed):

- **Convex loop, `use_dissolve = true`.** The clean strict-isomorphism case
  (strategy 1): fills to one n-gon, comparable regardless of triangulation.
- **Convex loop, default params.** The raw triangle fill; pinned by invariants
  (strategy 2) or injected triangulation (strategy 3) — `n − 2` triangles,
  boundary preserved.
- **Convex loop, `use_beauty = true`.** Pins the beautify post-pass; still
  triangulated, still invariant-comparable.
- **Concave loop.** Pins the sweep's handling of reflex corners (no ear across a
  concavity).
- **Annulus (loop enclosing a hole).** Pins the multi-region / hole handling —
  the inner loop must stay empty.
- **Rim-of-a-hole loop (boundary edges present).** Pins the winding vote (§4) —
  the fill must agree with the existing surface's normals.
- **Multiple disjoint loops in one call.** Pins the edge-set (not single-loop)
  contract.
