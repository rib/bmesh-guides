# Connect Verts Non-Planar

This document describes the **connect-verts-nonplanar** operation: the "take
these faces and, wherever one bends out of a single plane beyond a tolerance,
cut it along the diagonal that flattens it best, repeating until every piece is
flat enough" tool. It is the editor's "Face → Split → Split Non-Planar Faces"
command and the cleanup pass tools run when an n-gon's corners have drifted off
a common plane (e.g. after a deform, a boolean, or an import) and the renderer
or a downstream operator wants flatter faces.

Like [`CONNECT_VERTS_CONCAVE.md`](CONNECT_VERTS_CONCAVE.md) it belongs to the
`connect_verts` family (see [`CONNECT_VERTS.md`](CONNECT_VERTS.md) and its
path-finding sibling [`CONNECT_VERT_PAIR.md`](CONNECT_VERT_PAIR.md)) at the
*concept* level — "draw new edges between corners of a face" — and like
connect-verts-concave it is **automatic**: the caller names only the faces and a
tolerance; the operator decides every cut. But its primitive and its criterion
both differ:

- where connect-verts-concave reasons about **convexity** (does a corner turn
  the wrong way?), connect-verts-nonplanar reasons about **planarity** (do the
  corners lie in one plane?);
- where connect-verts is selection-driven and uses **face-split (SFME)**
  chord-by-chord, and connect-verts-concave over-cuts with **triangulation**
  then merges back with **JFKE**, connect-verts-nonplanar uses **face-split
  (SFME)** directly — exactly the same primitive connect-verts stands on
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3) — but
  chooses *which* diagonal to cut by a geometric search, and then **recurses**
  on the two halves until neither half is non-planar.

The shape of the algorithm is a **recursive best-fold split**: for one
non-planar face, find the single diagonal that divides it into two halves that
are *each* as flat as possible; if the two halves genuinely disagree about which
plane they lie in (their dihedral exceeds the tolerance), cut that diagonal and
process each resulting half the same way; otherwise leave the face alone. The
recursion bottoms out at triangles (always planar) and at faces already flat
within tolerance.

```
   input: one non-planar pentagon — its five corners do not lie in a plane;
   the "ridge" runs across the middle, so two roughly-flat halves meet at a
   fold. (Side view; `.` is the would-be flat plane, `^` the lifted ridge.)

        2
       /^\
      1   3        seen edge-on, the face is a shallow tent:
     /     \         corners 1-2-3 ride up on the ridge,
    0.......4        corners 0 and 4 sit near the base plane.

   the best diagonal to cut is the one whose two halves are each closest to
   flat — here the chord that runs *along* the ridge line (or across it,
   depending on the geometry), splitting the tent into two near-planar flaps.
```

The operator never has to *measure* the face's overall non-planarity against a
threshold to decide *where* to cut — it always cuts the flattest-halves
diagonal. The tolerance enters only as a **stop condition**: a candidate cut is
committed only if the two halves' planes are far enough apart (the fold across
the proposed diagonal is sharp enough). A face whose every diagonal would leave
two halves that already agree on a plane is left whole.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `angle_limit` | float (radians) | (caller-supplied) | The maximum fold angle a face may carry before it is split. A diagonal is cut only when the dihedral angle between its two halves' best-fit planes **exceeds** `angle_limit`. Larger values tolerate more bend (fewer cuts); `0` would split at the slightest fold. |
| `faces` | face list | (required) | The candidate faces, taken from the last to the first (§3). Each face with more than three corners is tested; faces flat enough (or already triangles) are left untouched. A face can be listed more than once (§3.6). |

That is the entire input surface. As with the other automatic family members,
note what is **absent** by contrast with [`CONNECT_VERTS.md`](CONNECT_VERTS.md):

- **No vertex set.** The input is *faces*. The operator chooses the corner pairs
  itself (§3); the caller names none.
- **No `check_degenerate` flag.** A built-in **legality** test (§3.3) is always
  applied to every candidate diagonal; there is no toggle.
- **No `faces_exclude`.** A face is processed iff it is in `faces`.

The `angle_limit` is supplied in **radians** but is consumed as its **cosine**:
the operator compares the cosine of the fold against `cos(angle_limit)` once,
up front, so all the per-diagonal comparisons are cheap dot products (§3.4). A
larger fold angle has a *smaller* cosine, so "fold exceeds the limit" becomes
"the halves' normal dot is **less than** `cos(angle_limit)`".

The operator emits two output buffers:

- `edges.out` — the new diagonal edges the operator cut. One edge per committed
  split (§3.4); the recursion adds each new edge as it is created.
- `faces.out` — every face the operator touched: for each committed split, both
  the surviving input-face handle and the newly created face are flagged, so a
  face that is split several times by the recursion appears once (re-flagging is
  idempotent) and every leaf piece is present.

Each buffer lists its elements once, in the order the mesh stores them and not in the order of
the cuts. An element that took a free slot comes at the place of that slot. An input face that
survives as one of its pieces keeps its own place. If nothing is cut, both buffers are empty.

---

## 2. The structural picture

For one non-planar face, the surgery is a sequence of single diagonal cuts, each
chosen to flatten and each recursed upon:

```
   stage 0           stage 1               stage 2
   (input)           (one best cut)        (recurse on each half)

    one face          two halves            leaf pieces
    (non-planar)      across the fold       (each flat within tolerance)

      _____             _____                 _____
     /     \           /     \               /     \
    |   ^   |   -->    |  /|   |    -->      | / | \ |
    |       |          | / |   |             |/  |  \|
     \_____/            \/__|__/              \___|___/
      bent              one chord             only the needed
                        along the fold        folds are cut
```

The piece counts drawn here are **illustrative only** — the actual number of
cuts is geometry- and tolerance-dependent (§2, final paragraph), not fixed by
this schematic.

The first cut (stage 0 → 1) draws the single diagonal whose two halves are each
as flat as the geometry allows. Each resulting half is then re-examined (stage 1
→ 2): if it is still non-planar beyond tolerance, it is split again the same
way; if it is flat enough or has become a triangle, it is a leaf. The recursion
terminates because every split strictly reduces the corner count of each half
(an `n`-gon splits into pieces of size `a` and `b` with `a, b < n` and
`a + b = n + 2`), and triangles are always planar.

The net delta for one face that ends up as `p` planar pieces:

- **+(p − 1) edges** — `p − 1` diagonal cuts (each split adds exactly one edge).
- **+(p − 1) faces** — the face becomes `p` faces.
- **0 verts** — like every member of the connect-verts family, this operator
  never creates or destroys a vertex; it only draws edges between *existing*
  corners.

A face that is **already planar within tolerance** (or a triangle) is left
completely untouched: zero delta. The planarity stop condition (§3.4) gates the
whole pipeline, so a flat input face is never cut.

The number of pieces `p` is **geometry- and tolerance-dependent**, not a fixed
function of `n`. A gently-bent face may need one cut; a saddle or a tightly
crumpled n-gon may need several. Because the cut set is chosen automatically and
recursively, the A/B test pins the result against BMesh's output rather than
asserting fixed counts for the multi-cut cases (§6).

---

## 3. Per-face processing: the recursive best-fold split

The operator maintains a **work stack** of faces to consider, seeded from the
input `faces` (only those with more than three corners — triangles can't be
split and are always planar). It repeatedly pops a face, tries to split it once,
and — on success — pushes the two halves back if they are still n-gons:

```rust
fn connect_verts_nonplanar(mesh: &mut Mesh, faces: &[FaceRef], angle_limit: f32) {
    let angle_limit_cos = angle_limit.cos(); // §1 — compared once, reused.
    let mut stack: Vec<FaceRef> = faces.iter()
        .copied()
        .filter(|&f| face_len(mesh, f) > 3) // triangles never split (§3.5)
        // repeats stay in (§3.6)
        .collect();

    while let Some(f) = stack.pop() {
        if let Some((f_kept, f_new)) = split_by_best_fold(mesh, f, angle_limit_cos) {
            // §3.4 — a cut was committed. Re-examine both halves.
            for half in [f_kept, f_new] {
                recompute_face_normal(mesh, half); // halves get fresh normals
                if face_len(mesh, half) > 3 {
                    stack.push(half);
                }
            }
        }
        // No cut → f is flat enough (or no legal diagonal); it is a leaf.
    }
}
```

The interesting work is all in `split_by_best_fold`, which has three stages:
**search** for the flattest-halves diagonal (§3.1–§3.2), **legality-filter** the
candidate (§3.3), and **commit** it iff the fold exceeds tolerance (§3.4).

### 3.1 Measuring a half's planarity

The search reasons about **half-faces**. A diagonal between two corners `l_a` and
`l_b` of a face divides its perimeter into two contiguous arcs: arc **A** runs
along the loop cycle from `l_a` round to `l_b`, and arc **B** runs from `l_b`
round back to `l_a`. Each arc, closed by the diagonal, is a sub-polygon — a
candidate half-face. The operator never builds these half-faces in the mesh
during the search; it reasons about them purely from the loop cycle.

For one half-face the operator needs two quantities:

1. **The half's best-fit normal.** Run **Newell's method** over the half's
   vertices — the standard area-weighted polygon normal that is robust to
   non-planarity ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
   discusses face normals; the n-gon-robust form is Newell's accumulation of
   cross terms around the perimeter). Crucially, the accumulation is taken over
   **only the arc's vertices** — from `l_a` to `l_b` inclusive — *not* the whole
   face. For the half from `l_a` to `l_b` the sum starts with the pair
   `(l_b, l_a)`, which is the diagonal, and then takes `(l_a, next)` and so on
   round to `l_b`. The other half starts with `(l_a, l_b)` and runs from `l_b` to
   `l_a`. A half of three corners is summed the same way, not with the triangle
   rule of [`../BMESH.md`](../BMESH.md) §11.1.1. The sum is normalised as in
   §11.1.4 there. This yields the plane the half *wants* to lie in.

   A half is **degenerate** when the length that the normalisation returns is
   exactly zero, which means a squared length of at most `1e-35`. There is no
   other tolerance. If either half is degenerate the diagonal is skipped. A half
   with corners `(0, 0, 0)`, `(0, -e, e)`, `(1, 0, 0)` has a sum of length
   `e·√2`: it is accepted at `e = 3e-18` and degenerate at `e = 2e-18`.

2. **The half's planarity error.** Project the half's vertices onto the axis of
   that best-fit normal (the "height" above the half's own plane) and sum the
   **absolute differences in height between consecutive vertices** around the
   arc, including the wrap from the last back to the first. This running total is
   zero when the arc is perfectly flat and grows with how much the arc ripples
   out of its plane. It is a cheap, monotone measure of "how non-planar is this
   half".

```rust
// Planarity error of one arc (half-face) against its own best-fit normal.
// Lower is flatter; exactly 0.0 means the arc lies in a plane.
fn half_planar_error(mesh: &Mesh, l_a: LoopRef, l_b: LoopRef, half_normal: Vec3) -> f32 {
    let axis = frame_with_third_axis(half_normal); // map normal to a +z axis
    let mut height_prev = project_height(mesh, l_b.vert, axis); // wrap start
    let mut error = 0.0;
    for l in arc_loops_inclusive(mesh, l_a, l_b) {
        let height = project_height(mesh, l.vert, axis);
        error += (height - height_prev).abs();
        height_prev = height;
    }
    error
}
```

A half of three corners has an error of zero in exact arithmetic, and only
rounding in `f32`. Both diagonals of a quad leave two such halves, so rounding
decides which one is cut, and the order of each half's sum is part of the rule.
The quad `(0.1, 0.2, 0.3)`, `(2.2, -0.3, 0.1)`, `(2.0, 1.6, -0.1)`,
`(-0.5, 1.5, 0.0)` is cut from its second corner to its fourth. Adding the
closing pair last cuts it from the first to the third.

The error is *not* a max deviation or an RMS — it is the **total absolute height
variation** walked around the arc. This makes it sensitive to ripple count, not
just amplitude, which is what biases the search toward diagonals that isolate a
single fold per half rather than diagonals that leave a wavy half on each side.

### 3.2 The search: the flattest-halves diagonal

The operator tries **every pair of non-adjacent corners** `(l_a, l_b)` of the
face (a diagonal must skip at least one corner on each side — adjacent corners
are already joined by a face edge, so they are not diagonals). For each
candidate diagonal it scores the **sum of the two halves' planarity errors** and
keeps the diagonal with the **smallest** sum:

```rust
fn find_best_fold_diagonal(mesh: &Mesh, f: FaceRef)
    -> Option<(LoopRef, LoopRef, f32 /* fold cos */)>
{
    let loops: Vec<LoopRef> = loop_cycle(mesh, f).collect();
    let n = loops.len();
    let mut best: Option<(LoopRef, LoopRef, f32)> = None;
    let mut best_error = f32::INFINITY;

    for i in 0..n {
        // i_b starts at i+2 so the two corners are never adjacent, and the
        // walk stops before wrapping so each unordered pair is tried once.
        for j in (i + 2)..n {
            let (l_a, l_b) = (loops[i], loops[j]);
            if loops_are_adjacent(mesh, l_a, l_b) {
                continue; // also catches the closing wrap-adjacent pair
            }
            // Each half gets its OWN best-fit normal from its own arc.
            let Some(no_a) = newell_normal_arc(mesh, l_a, l_b) else { continue };
            let Some(no_b) = newell_normal_arc(mesh, l_b, l_a) else { continue };

            let err = half_planar_error(mesh, l_a, l_b, no_a)
                    + half_planar_error(mesh, l_b, l_a, no_b);

            if err < best_error {
                // §3.3 — confirm the diagonal is geometrically legal before
                // accepting it as the new best.
                if diagonal_is_legal(mesh, f, l_a, l_b) {
                    best_error = err;
                    let fold_cos = dot(no_a, no_b); // §3.4 — fold across the cut
                    best = Some((l_a, l_b, fold_cos));
                }
            }
        }
    }
    best
}
```

The search is **O(n²)** per face (every corner pair), which is acceptable
because faces are normally small. Two normals (one per half) and two planar
errors are computed per candidate — both halves are scored *independently*, each
against its own arc's best-fit plane, so a diagonal that flattens one half but
crumples the other scores poorly and loses to a diagonal that balances them.

The **fold cosine** recorded for the winning diagonal is the dot product of the
two halves' best-fit normals. When the halves lie in the same plane this is `≈ 1`
(a flat join, no fold); when they fold sharply apart it drops toward `0` and
below. This single number is what §3.4 compares against the tolerance.

### 3.3 The legality filter

A diagonal can win only if it is **legal** by the rule of
[`CONNECT_VERTS.md`](CONNECT_VERTS.md) §5.2, which connect-verts applies under
`check_degenerate`. Every diagonal of an outline that counts as convex is legal,
including one along a straight side. On any other outline the diagonal has to pass the
corner angles at both ends and the crossing test against the sides.

Three things are specific to this operator:

- **One candidate at a time.** Each call of the rule gets a single diagonal, so the
  test between candidates never applies. The diagonal runs from `l_a` to `l_b`, in the
  order of §3.2's scan.
- **When it runs.** The rule is applied only to a candidate whose error is below the
  best so far (§3.2). One that fails leaves the best unchanged. The winner is the
  legal diagonal with the lowest error, and the first in scan order on a tie.
- **Which normal it projects by.** An input face is projected by the normal the
  caller left ([`../BMESH.md`](../BMESH.md) §11.3). Both halves of a cut have their
  stored normals recomputed right after the split (§3), before either is tested. An
  implementation that reads the stored normal must do the same.

The corners of a non-planar face can be in line in the projection and still be bent
out of its plane. The pentagon `(0, 0, 0)`, `(2, 0, 2)`, `(4, 0, 0)`, `(4, 2, 1)`,
`(0, 2, 1)` has a normal along `+z`, so its second corner is straight in the
projection. The diagonal from the first corner to the third runs along that side. It
leaves two flat halves, both with area, and it is the one cut.

On a face that is convex in the projection, the search is therefore for the
lowest-error diagonal of all. A face can be both concave and non-planar. This operator
does not remove concavity: it splits such a face along legal diagonals and the pieces
may still be concave. Use [`CONNECT_VERTS_CONCAVE.md`](CONNECT_VERTS_CONCAVE.md) for
that.

### 3.4 The commit condition: the fold must exceed the tolerance

The search returns the lowest-error legal diagonal together with its **fold
cosine** (§3.2). The operator commits the cut **only if the fold exceeds
`angle_limit`** — i.e. only if the two halves genuinely disagree about their
plane by more than the caller's tolerance:

```rust
fn split_by_best_fold(mesh: &mut Mesh, f: FaceRef, angle_limit_cos: f32)
    -> Option<(FaceRef, FaceRef)>
{
    let (l_a, l_b, fold_cos) = find_best_fold_diagonal(mesh, f)?; // §3.2/§3.3

    // A sharper fold has a SMALLER cosine. Cut only when the fold is sharper
    // than the tolerance allows (§1 cosine convention).
    if fold_cos < angle_limit_cos {
        // `l_a` and `l_b` are never adjacent (§3.2). The split refuses only
        // when both sit at one vertex, and the face is then left whole.
        let (f_new, e_new) = face_split(mesh, f, l_a, l_b,
                                        /* reuse_existing_edge = */ false)?;
        flag_into_edges_out(mesh, e_new);
        flag_into_faces_out(mesh, f);     // the surviving handle
        flag_into_faces_out(mesh, f_new); // the new half
        Some((f, f_new))
    } else {
        None // the flattest diagonal still joins two near-coplanar halves:
             // the face is flat enough — leave it whole.
    }
}
```

The asymmetry is the crux: the operator **always** finds the best diagonal, but
only **acts** on it when the best diagonal's halves fold past the limit. A face
whose every diagonal would leave two near-coplanar halves (a face that is flat
to begin with, or one whose ripple is gentler than the tolerance) yields a
`fold_cos ≥ angle_limit_cos` for its best diagonal and is left whole. This is
why `angle_limit` is a *stop* condition rather than a *where-to-cut* condition.

The single cut is a **face-split (SFME)**
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3): it inserts
the new edge between the loops of `l_a` and `l_b` and divides the face into two.
The new edge is flagged into `edges.out`; both halves into `faces.out`. The two
halves are returned to the work stack (§3) for recursive re-examination.

**Which corners.** The split takes the two loops that the search scored, `l_a` first.
`f` keeps the corners from `l_a` up to `l_b`, and the new face gets the rest. On a face
that visits a vertex more than once, a loop found again from its vertex can be another
visit. Take `[0, 1, 2, 3, 0, 5, 2, 6]` with the best diagonal between the second visits
to 0 and 2. `f` becomes the triangle `[2, 0, 5]` and the new face is
`[0, 1, 2, 3, 0, 2, 6]`. Between the first visits, the cut would take off
`[0, 1, 2]` instead.

The split always makes a new edge. If an edge already joins the two vertices, the new
one is parallel to it.

**When both corners are at one vertex.** The search also scores two visits to the same
vertex, and such a pair can win. Two flat triangles that share vertex 0 and are folded
against each other, as the one face `[0, 1, 2, 0, 3, 4]`, have their best diagonal
there. BMesh makes an edge from the vertex to itself and does not return. Refuse the
split and leave the face whole
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). The next best
diagonal is not tried.

### 3.5 Triangles and flat faces are leaves

A triangle has no diagonals (any two of its corners are adjacent), is always
planar, and cannot be split — it is excluded from the work stack at seeding and
whenever a split produces a triangular half (the `face_len > 3` gate in §3). A
larger face that is already flat within tolerance passes the length gate but
fails the commit condition (§3.4): its best diagonal's fold does not exceed the
limit, so no cut is made and it becomes a leaf. Both are strict no-ops.

### 3.6 A face listed more than once

Nothing removes repeats from `faces`, and each copy goes on the stack. The stack is popped from
the end, so **the last copy decides when the face is cut**. The result is that of the list with
only the last copy of each face.

By the time an earlier copy is popped, the face and all its pieces have been processed down to
leaves. The piece that kept the face's handle is a triangle, or was tested and left whole. The
test reads only the piece's corners and its stored normal, and neither has changed since, so the
second test also leaves it whole. Cuts in other faces do not affect it.

Take two folded faces `A` and `B`:

| List | Cut first | Same as |
|---|---|---|
| `[A, B]` | `B` | |
| `[A, B, A]` | `A` | `[B, A]` |
| `[A, A, B]` | `B` | `[A, B]` |
| `[A, A]` | `A` | `[A]` |

`[A, B]` and `[A, B, A]` leave the same pieces, but the new edges and faces are stored in another
order. `edges.out` and `faces.out` list each element once however often its face is named. If `A`
is flat, no copy of it does anything.

Keeping only the first copy of each face is wrong: it turns `[A, B, A]` into `[A, B]`.

**Who can pass one.** Not the editor's tool, which fills the slot from selection flags, nor a
script that passes a list. A script that passes an element sequence can, and so can a direct caller
([`REVERSE_FACES.md`](REVERSE_FACES.md) §5.1).

---

## 4. Customdata behaviour

The single primitive is **face-split (SFME)**, so the customdata behaviour is
SFME's, inherited verbatim — the same convention connect-verts
([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §11) and dissolve's `use_face_split`
pre-pass already pin
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3):

- **Per-face customdata** on the parent face is copied to both halves. A face
  split several times by the recursion propagates its per-face customdata down to
  every leaf piece.
- **Per-loop customdata** (UVs, vertex colours stored per corner) is carried by
  each surviving corner onto whichever half it lands on; the two new corners
  created at the diagonal's endpoints (one on each half) inherit from the
  corresponding parent corner at that vertex, per SFME's loop-data rule.
- **The new edge** has the default per-edge customdata
  ([`BMESH.md`](../BMESH.md) §13; it is a fresh interior edge), exactly as a connect-verts chord does.

Because the recursion applies SFME repeatedly, the customdata of a leaf piece is
the parent face's customdata threaded through one SFME per cut on its path —
order matters only insofar as the cut order is itself deterministic (§3.2 visits
corner pairs in a fixed cycle order, and the work stack is LIFO over a
deterministic seed). Two implementations that reproduce the same cut sequence
reach the same per-piece customdata.

---

## 5. Worked examples

### 5.1 Planar n-gon → no-op

A flat n-gon (any of `quad`, `pentagon`, `hexagon` in the XY plane) has every
diagonal joining two coplanar halves, so the best diagonal's `fold_cos ≈ 1`,
which is `≥ cos(angle_limit)` for any sensible tolerance. No cut.

- **Result:** unchanged. This is the contrast pin for §5.2 — the only difference
  being whether the face leaves its plane.

### 5.2 Folded quad → one diagonal cut

The smallest non-trivial case. A quad whose four corners do **not** lie in a
plane — a "folded card": corners `0` and `2` sit in the base plane while `1` is
lifted and `3` dropped (or both lifted by different amounts), so the quad
creases. The hinge — the line the two flaps fold about — is the `{0,2}` diagonal,
which stays in the base plane; the `{1,3}` diagonal runs across the fold, one
endpoint up and one down. There are exactly two diagonals (`{0,2}` and `{1,3}`),
and either one splits the quad into two **triangles** (a triangle is always
planar, so each half scores error `0`):

```
   edge-on side view, looking ALONG the {0,2} hinge line (corners 0 and 2
   are stacked behind each other on the base plane; `.` is the base plane):

           1                    cut {0,2}            1
          /                  (the hinge, seen      /:
         /                    end-on as `+`)      / :
   0,2  +. . . . .  -->                     0,2  +  :   -> two flat triangles
         \                                        \ :       hinged about {0,2}
          \                                         \:
           3                                         3

   the hinge {0,2} folds the lifted corner 1 and the dropped corner 3 onto
   two separate flat triangles.
```

- `n = 4`, and either diagonal yields two triangles, so in exact arithmetic both
  candidates score a planar error of zero. In `f32` the two computed errors often
  differ by rounding, and the lower one wins (§3.1). Only when they are equal does
  the scan order decide: `{0,2}` comes first, and a later diagonal must be strictly
  lower to replace it.
- If the winner's fold exceeds `angle_limit`, it is cut → two triangles. If the
  quad is flat (or its fold is gentler than the tolerance), no cut.
- **Result (folded, sharp fold):** 4 V, 4 → 5 E, 1 → 2 F. The folded quad
  becomes two flat triangles — identical to triangulating the quad along the
  selected diagonal.
- **Result (flat quad):** unchanged (§5.1).

The fold angle does not enter the error, so making one diagonal's fold sharper
than the other's does not make it win. The fold cosine only decides, through §3.4,
whether the selected diagonal is cut. An implementation has to compute the errors
in §3.1's order to select the same diagonal.

### 5.3 Non-planar pentagon → recursive multi-cut

A pentagon whose corners ride a shallow ridge (the intro tent figure). `n = 5`, so
the search considers the five diagonals; the lowest-error one splits the
pentagon into a triangle and a quad (or two pieces) whose halves are each
flatter than the whole. If the resulting quad is *still* folded beyond
tolerance, the recursion (§3) splits it again.

- The exact number of surviving cuts depends on the ridge geometry and the
  tolerance, so the A/B test pins the result against BMesh's oracle rather than a
  fixed count (§6).
- **Result:** 5 V, edges and faces increase by the number of recursive cuts; the
  leaves are each planar within tolerance.

### 5.4 Tolerance sweep on one fixture

The same folded fixture run at two tolerances is the cleanest way to pin the
commit condition (§3.4) as the operative gate:

- **Tight tolerance** (`angle_limit` smaller than the fold) → the operator cuts.
- **Loose tolerance** (`angle_limit` larger than the fold) → the operator leaves
  the face whole.

This contrast pair isolates `angle_limit` exactly as the dissolve-limit and
join-triangles angle rows isolate their thresholds: the fixture and input are
identical; only the tolerance differs, so a regression that ignored
`angle_limit` would pass one arm and fail the other (§7).

---

## 6. Equivalence and testing

Two connect-verts-nonplanar implementations are compatible if, for every input face list, `angle_limit`, and input mesh, the post-operator meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **The exact cut set.** Because the operator *chooses* its diagonals, two
  implementations only agree if they reproduce the same decisions: the
  **per-half Newell normal** and **planar-error** computations (§3.1), the
  **search order and tie-break** (§3.2 — corner pairs in cycle order,
  first-improvement on a strictly lower error), the **legality filter** (§3.3),
  the **commit condition** (§3.4 — fold cosine vs `cos(angle_limit)`), and the
  **recursion order** (the LIFO work stack over the deterministic seed). All are
  deterministic functions of the geometry and the tolerance, so a faithful
  implementation lands the same pieces. The two diagonals of a folded quad differ
  only in the rounding of their errors (§5.2), so the errors must be computed in
  `f32` in §3.1's order. When the computed errors are equal, the diagonal met first
  in the corner-pair scan wins, so the scan order must match too.

- **Sub-piece customdata identity.** Each split inherits per-face / per-loop
  customdata from the parent via SFME (§4). Pinning this requires per-face /
  per-loop customdata on the source faces and matching the cut order.

**The output buffers.** The mesh comparison does not look at `edges.out` and `faces.out`, so a
test has to read them separately. Their order is part of the result (§1). Compare each as a
list of places in storage, on a mesh whose free slots make that order differ from the order
of the cuts.

Because the surviving cut count is geometry- and tolerance-dependent, the A/B
harness runs the BMesh operator as the oracle on both sides rather than
asserting hand-computed deltas for the multi-cut cases; the single-diagonal
cases (§5.1, §5.2) *do* admit fixed-count assertions and use them as a sanity
backstop.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Planar n-gon → no-op.** `quad` / `pentagon` / `hexagon` in the XY plane: the
  best diagonal joins two coplanar halves, no cut. The contrast pin that makes
  the folded rows meaningful (a regression that splits *every* input face would
  fail this).

- **Folded quad → one diagonal cut.** A new `folded_quad` fixture (§7): a quad
  creased out of plane sharply enough to exceed a small tolerance; cut into two
  triangles along the crease diagonal. Pins the non-planar-triggers-split path
  and the minimal cut.

- **Folded quad, loose tolerance → no-op.** The same `folded_quad` fixture run
  with an `angle_limit` *larger* than its crease angle: the best diagonal's fold
  does not exceed the tolerance, so no cut. The contrast pair (with the row
  above) that isolates `angle_limit` as the gate (§5.4).

- **Non-planar pentagon → recursive multi-cut.** A new `nonplanar_pentagon`
  fixture (§7): a pentagon riding a ridge so its best diagonal isolates a fold
  and the recursion may cut again. The result is compared against the BMesh
  oracle (count is geometry-dependent).

- **Triangle → no-op.** `tri`: excluded by the `face_len > 3` gate outright.

- **Mixed input set** (a folded n-gon plus a flat n-gon in one call) → confirms
  each face is gated independently by its own planarity.

- **A repeated face.** `[A, B, A]` for two folded faces, compared by slot with `[B, A]` and
  `[A, B]` (§3.6).

---

## 7. Test fixtures

The planar cases reuse existing fixtures (`quad`, `pentagon`, `hexagon`, `tri`).
Two new fixtures are needed to give the operator something genuinely non-planar
to act on — every existing polygon fixture is built flat in the XY plane:

- **`folded_quad(fold)`** — a quad creased out of the XY plane: corners `0` and
  `2` on the base plane, with `1` and/or `3` displaced in `z` by an amount keyed
  to `fold` so the quad folds along one diagonal by a controllable angle. The
  two diagonals fold by different angles, which does not decide the one selected:
  that is the lower computed error (§5.2). This is the
  canonical minimal non-planar fixture and the one the `angle_limit` contrast
  pair (§5.4) runs at two tolerances.

- **`nonplanar_pentagon(ridge)`** — a pentagon whose middle corners are lifted
  onto a ridge by `ridge` while the outer corners stay near the base plane, so
  the face is a shallow tent (see the introduction tent figure / §5.3). The
  ridge makes the best diagonal
  isolate a single fold and can force the recursion to cut a second time,
  exercising the §3 recursion that a single-cut quad cannot.

Both fixtures are parameterised by their out-of-plane amount so a test can dial
the fold above or below a given `angle_limit` to drive both the "cuts" and
"no-op" arms from one builder (§5.4). Neither names the operator in its builder
name; both are named for the topology/shape (a folded quad, a ridged pentagon),
matching the fixture-naming convention.

---

## 8. Relationship to neighbouring operators

- **`connect_verts`** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)) is the
  *selection-driven* member of the family: the caller names corner pairs and the
  operator chords exactly those with **face-split (SFME)**. Connect-verts-nonplanar
  uses the **same SFME primitive** but chooses the corner pair itself by a
  geometric search and recurses; it shares connect-verts' legality test (§3.3 =
  CONNECT_VERTS §5.2) and its customdata behaviour (§4) but not its
  anchor-pairing logic.

- **`connect_verts_concave`** ([`CONNECT_VERTS_CONCAVE.md`](CONNECT_VERTS_CONCAVE.md))
  is the sibling *automatic* operator. The two are structurally parallel — both
  take a face set, both decide cuts from geometry, both leave triangles and
  qualifying faces untouched — but they differ on **criterion** (convexity vs
  planarity), on **primitive** (concave over-cuts with triangulation then merges
  back with JFKE; nonplanar cuts directly with SFME and recurses), and on
  **what they preserve** (concave guarantees convex output; nonplanar guarantees
  flat-within-tolerance output but may leave concavity). A face that is both
  concave and non-planar would be handled differently by each: concave removes
  the reflex corner, nonplanar flattens the fold.

- **`triangulate`** ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md))
  is the *exhaustive* relative: it cuts until every face is a triangle,
  regardless of planarity. Connect-verts-nonplanar stops as soon as every piece
  is flat enough, so on a gently-bent n-gon it cuts far fewer diagonals than
  triangulate would. On a folded quad they coincide (both produce two
  triangles), because the only way to flatten a folded quad *is* to triangulate
  it — but in general nonplanar leaves planar n-gons whole where triangulate
  would shatter them.

- **`dissolve_limit`** ([`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md)) is the
  *removal* counterpart that also reasons about an angle tolerance: it dissolves
  edges/verts whose removal stays within an angle limit (flattening by merging),
  whereas connect-verts-nonplanar *adds* edges to flatten by splitting. They are
  near-opposites — dissolve-limit simplifies coplanar regions into fewer faces;
  connect-verts-nonplanar subdivides non-coplanar faces into more.
