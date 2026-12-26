# Connect Verts Concave

This document describes the **connect-verts-concave** operation: the "take
these faces and, wherever one is concave, cut it into convex pieces" tool. It
is the editor's "Face → Split → Make Faces Convex" command and the cleanup pass
several modelling tools run to guarantee their output has no reflex corners.

The naming places it in the `connect_verts` family (see
[`CONNECT_VERTS.md`](CONNECT_VERTS.md) and its path-finding sibling
[`CONNECT_VERT_PAIR.md`](CONNECT_VERT_PAIR.md)), and at the *concept* level it
is indeed "draw new edges between corners of a face to remove concavity". But
its **implementation does not call connect-verts at all**. Where connect-verts
is selection-driven — the caller names the corner pairs and the operator chords
exactly those — connect-verts-concave is fully *automatic*: the caller names
only the faces, and the operator decides the cuts itself. It reaches the convex
decomposition by a different route than chord-by-chord face-splitting:

1. **Over-cut.** Fully **triangulate** each concave face (every n-gon becomes a
   fan of triangles), using the beautify triangulator
   ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §7,
   §8). This is deliberately *too many* cuts.
2. **Merge back.** Walk the triangulation's new interior diagonals in a chosen
   order and, for each, **join** the two triangles it separates back into one
   face *if and only if* the merged face stays convex at both endpoints of the
   removed diagonal. Joining uses the composed face join in its
   deleting form ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9,
   "Face join"), the same primitive the dissolve family stands on
   ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md)).

The over-cut-then-merge-back shape is what gives the operator its quality: it
never has to *solve* the convex-decomposition problem directly (which diagonals
to draw on a concave n-gon is genuinely subtle), it just triangulates — a solved
problem — and then greedily un-does every cut that wasn't needed. What survives
is a set of convex faces whose dividing edges are exactly the diagonals that
were *required* to keep concavity out.

```
   input: one concave hexagon, reflex corner at 4 (R)
   perimeter cycle: 0 -> 1 -> 2 -> 3 -> 4 -> 5 -> 0

              1 ___________ 2
             /               \
            0                 3
             \               /
              \     4R      /     <- corner 4 is pulled UP into the interior
               \    /\     /          instead of sitting on the bottom edge;
                \  /  \   /           edges 3-4 and 4-5 fold inward, so the
                 \/    \ /            corner at 4 turns the wrong way (reflex)
                  5     `            (bottom run 3 -> 4 -> 5 is notched up at 4)
```

Here vertex 4 dents inward: walking the bottom of the polygon from `3` to `5`,
the corner `4` is lifted *up* toward the centre rather than sitting on the outer
perimeter, so the two edges meeting at it fold inward and its corner turns the
wrong way (reflex). A diagonal **incident to the reflex corner** — say 4-1 or
4-2 — cuts across the dent and isolates it from the rest of the polygon. The
operator's job is to add just enough such interior edges that no surviving face
has a reflex corner — and to add them along the triangulation it already trusts.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | face set | (required) | The candidate faces. Each face with more than three corners is tested for concavity; concave ones are decomposed, convex ones and triangles are left untouched. |

That is the entire input surface. Note what is **absent**, by deliberate
contrast with [`CONNECT_VERTS.md`](CONNECT_VERTS.md):

- **No vertex set.** The input is *faces*, not verts. The operator chooses which
  corners to connect on its own (§3); the caller does not name any pair.
- **No `check_degenerate` flag.** Convexity is the criterion throughout; there
  is no separate legality gate to toggle. The convexity test (§3.1, §4.3) is
  *always* applied — it is both the trigger and the merge-stop condition.
- **No `faces_exclude`.** A face is processed iff it is in `faces`; exclusion is
  expressed simply by leaving a face out of the input set.

The operator emits two output buffers:

- `edges.out` — the interior diagonal edges that **survive** the merge-back
  pass (the edges that actually divide the convex pieces). Each diagonal is
  flagged into this slot as the merge sweep visits it (§4.2); a diagonal the
  sweep then merges away is killed by its join and drops out of the live mesh,
  so the live members of this slot are exactly the surviving dividers. The
  observable set — the edges still present after the operator returns — is the
  surviving-divider set regardless of *when* in the sweep the flag bit is set.
- `faces.out` — every face that the operator touched: the original input face
  (which survives as one of the pieces — triangulation reuses the input face
  handle for one of its triangles) plus every new face created by triangulation
  and every face produced by a merge-back join.

For A/B comparison both buffers are **sets** ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md));
the canonical topology comparison ignores them and compares the resulting mesh
(§6).

---

## 2. The structural picture

For one concave face, the surgery is two opposite movements — a full
triangulation followed by a partial un-triangulation:

The three stages below are schematic — they show *what each stage does to the
cut set*, not the exact geometry of any one fixture (the visible dent of a
concave face is drawn in the intro figure above and in §5):

```
   stage 0          stage 1                  stage 2
   (input)          (triangulated)           (merged back to convex)

     one face         many triangles           a few convex pieces
     (concave)        (over-cut: n-2 tris)     (only needed cuts kept)

      _____            _____                     _____
     /     \          /|\ /|\                   /     \
    |       |        / | X | \                 |   |   |
    |       |       /  |/ \|  \                |    |  |
     \_____/         \_____/                    \_____/
       0 cuts          n-3 diagonals             c-1 surviving cuts
```

The triangulation (stage 0 → 1) introduces `n − 3` interior diagonals for an
`n`-gon, turning it into `n − 2` triangles. The merge-back pass (stage 1 → 2)
removes each diagonal whose removal keeps both adjacent regions convex, so a
diagonal survives only where it is genuinely separating a reflex corner from the
rest. The number of *surviving* interior edges is the number of cuts the convex
decomposition actually needs.

The net delta for one concave `n`-gon that ends up as `c` convex pieces:

- **+(c − 1) edges** — `c − 1` surviving interior diagonals (a planar subdivision
  of one face into `c` faces is separated by `c − 1` interior edges).
- **+(c − 1) faces** — the face becomes `c` faces.
- **0 verts** — like every member of the connect-verts family, this operator
  never creates or destroys a vertex; it only draws edges between *existing*
  corners. (Triangulation here is the diagonal-only variant — it never inserts a
  centre vertex.)

The intermediate triangulated state has more edges and faces than this; the
merge-back collapses the surplus. The *observable* delta above is measured input
→ final, after merge-back.

A face that is **already convex** (or a triangle) is left completely untouched:
zero delta. It is not even triangulated — the concavity test (§3.1) gates the
whole pipeline, so a convex input face never enters the triangulator.

---

## 3. Per-face processing: the concavity gate

The operator iterates the input `faces`. For each face `f`:

```rust
fn process_face(mesh: &mut Mesh, f: FaceRef) -> bool {
    if face_len(mesh, f) <= 3 {
        return false; // §3.2 — triangles can't be concave; skip.
    }
    if !tag_reflex_corners(mesh, f) {
        return false; // §3.1 — fully convex; skip.
    }
    split_by_concave(mesh, f); // §4 — triangulate + merge back.
    true
}
```

### 3.1 The concavity test and reflex tagging

A face is concave iff at least one of its corners is **reflex** (interior angle
greater than 180°, i.e. the corner turns the "wrong" way relative to the face
normal). The per-corner test is a **signed convexity test** against the face
normal, and it works the same way wherever the kernel reasons about corner
convexity (it is the single-corner case of the polygon-convexity reasoning in
[`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §5.1 /
§7.2). Conceptually:

1. Capture the face's **stored normal** once, before triangulating, and use that
   copy for the whole pass. The operator does not recompute it: the framework
   refreshes normals only when the operator returns
   ([`../BMESH.md`](../BMESH.md) §11.3), so the value is whatever the caller
   left. For five or more corners the §4.1 triangulation projects in the
   negated frame of the same stored normal
   ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
   §3.1). A zero stored normal makes every corner's dot product zero, so every
   corner tests reflex and no diagonal passes the §4.3 merge-back test. Every
   input face with four or more corners then comes out fully triangulated, and
   a face of five or more corners gets the zero-normal triangulation of
   [`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
   §7.5.
2. At each corner, take the two perimeter edges meeting there as **direction
   vectors pointing away from the corner vertex** — one toward the previous
   vertex along the cycle, one toward the next.
3. Form the corner's own **signed normal** as the cross product of those two
   incident directions. Its magnitude is the corner's turn; its *sign* (which
   way it points along the face-normal axis) encodes whether the corner turns
   the same way the face winds or the opposite way.
4. Compare the corner normal's orientation to the captured face normal by their
   dot product:
   - **agrees** with the face normal (dot is positive) → the corner turns *with*
     the winding and is **convex**;
   - **opposes** it (dot is zero or negative) → the corner turns *against* the
     winding and is **reflex** (concave).

The cross-product factors are taken in a fixed order consistent with the face's
winding, so a convex corner reliably yields the positive sign; using the
opposite order would simply invert the convention. What matters is that *one*
order is chosen and the same order is used for every corner and for the
merge-back test (§4.3).

While testing, the operator **tags the reflex corners' verts** with a TAG mark
and clears the mark on convex corners. This tag is consumed later by the
merge-back ordering (§4.2) — diagonals between two reflex verts are treated
specially. The function returns *true* iff any corner was reflex (the face is
concave) and *false* if every corner was convex.

```rust
fn tag_reflex_corners(mesh: &mut Mesh, f: FaceRef) -> bool {
    let mut is_concave = false;
    for l in loop_cycle(mesh, f) {
        if corner_is_convex(mesh, l) {
            clear_tag(mesh, l.vert);
        } else {
            set_tag(mesh, l.vert); // reflex corner
            is_concave = true;
        }
    }
    is_concave
}
```

A subtlety: the TAG is set **per vertex**, but the test is **per corner**. A
vertex that is a corner of several input faces is tagged according to whichever
of its corners was visited last. Because the operator processes one face at a
time and re-tags every corner of the face it is about to decompose immediately
before decomposing it (§3 calls `tag_reflex_corners` then `split_by_concave` for
the *same* face with nothing in between), the tags are always consistent with
the face currently being cut. The tag is a transient working flag, not a
persistent attribute.

### 3.2 Triangles and convex faces are skipped

A triangle has no diagonals and cannot be concave — its three corners are always
convex relative to its own normal — so it is excluded before the concavity test
(the `face_len <= 3` gate). A convex `n`-gon passes the length gate but fails the
concavity test (no reflex corner), so it too is skipped without triangulation.
Only faces that are **both** larger than a triangle **and** carry at least one
reflex corner are decomposed. Everything else is a strict no-op.

---

## 4. Decomposing one concave face

Given a concave face `f`, the decomposition runs in three steps:
**triangulate**, **order the diagonals**, **merge back**.

### 4.1 Triangulate

The face is fully triangulated in place with the diagonal-only beautify
triangulator ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
§7 for the ear-clip core, §8 for the beautify refinement). The triangulator:

- reuses the input face handle `f` for one of its output triangles and creates
  `n − 3` *new* triangle faces for the rest;
- creates `n − 3` *new* interior diagonal edges (the triangulation's chords);
- copies the source face's per-face and per-loop customdata onto every output
  triangle, following the triangulation customdata convention.

The choice of triangulation matters for *which* diagonals appear, and the
beautify pass ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
§8) is used specifically so the diagonals tend to connect nearby corners — that
makes the subsequent merge-back produce well-shaped convex pieces rather than
slivers. The beautify policy is the same one the n-gon triangulate path uses by
default; connect-verts-concave does not introduce a new triangulation mode.

The triangulator may report a **doubled face** — a triangle whose corner ring
coincides with a pre-existing face (the edge-reuse outcome documented in
[`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §9.4).
These are collected and **deferred**, killed only after the whole face's
merge-back pass completes (§4.4) — the same deferral discipline connect-verts
uses for its duplicate sub-faces ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.3).

The input face and every new triangle is flagged into `faces.out`. The `n − 3`
new diagonal edges are flagged into `edges.out` as the merge sweep visits each
one (§1, §4.2) — not at triangulation time — so a diagonal that the sweep
merges away is killed before it can persist; the slot's live members end up
being just the surviving dividers.

### 4.2 Order the diagonals

The merge-back pass is **greedy and order-sensitive**: joining across one
diagonal changes the shapes of the two faces it merges, which affects whether a
*later* join would stay convex. So the diagonals are sorted before the pass, by
two keys in priority order:

1. **Reflex-vs-reflex diagonals last.** A diagonal both of whose endpoints are
   TAG-marked reflex verts (§3.1) is the kind most likely to be a genuine,
   necessary divider — it spans between two concavities. Such diagonals are
   sorted to the *end* of the order so they are considered for merging *last*,
   after every other diagonal has had its chance. The intent is that they tend
   to *survive* (remain as dividers) rather than be merged away early in a way
   that forces uglier cuts elsewhere. Concretely: a diagonal where **both**
   endpoints are reflex sorts after one where they are not.

2. **Longest first (within each reflex class).** Among diagonals of the same
   reflex class, **longer** diagonals are considered first (sorted by squared
   length, descending). A long diagonal is more likely to be removable without
   re-introducing concavity (it spans a wide, gently-curving region), so trying
   the long ones first tends to merge away the most triangle area early, leaving
   the short necessary cuts for last.

```rust
fn diagonal_order_key(mesh: &Mesh, e: EdgeRef) -> (bool, f32) {
    let both_reflex = is_tagged(mesh, e.v1) && is_tagged(mesh, e.v2);
    let len_sq = edge_length_squared(mesh, e);
    // Sort ascending by `both_reflex` (false < true → reflex pairs last),
    // then descending by length (longest first) within each class.
    (both_reflex, -len_sq) // compared lexicographically, ascending
}
```

This ordering is part of the operator's observable contract: two
implementations must sort the diagonals the same way to reach the same convex
decomposition (§6). The comparison is a strict two-key lexicographic sort; ties
(equal reflex class *and* equal squared length) are resolved by the sort's
stability over the triangulator's diagonal-emission order.

### 4.3 Merge back

The diagonals are processed in the sorted order. For each diagonal edge `e`:

A diagonal can only be merged if it is **manifold and contiguous** — a true
interior radial-2 edge with its two faces wound oppositely across it
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §3). Every diagonal
the triangulator just created satisfies this (it separates two triangles of the
same face), but the test is made explicitly because a *prior* merge in this same
pass may have already consumed one of `e`'s faces, leaving `e` no longer a clean
interior edge. (When a join merges two faces across some *other* edge, the edge
`e` we are about to consider can end up on the perimeter of the merged face if it
was shared — but in a triangulation-of-one-face the diagonals are
edge-disjoint at their interiors, so this is the radial-validity guard, not a
common case.)

The diagonal `e` is the shared edge of two triangles. Its two endpoint
vertices, call them the **diagonal endpoints**, are the only corners whose
shape changes when the triangles merge: every other corner of the merged
polygon is untouched. The **convexity-preserving** test therefore asks a
localised question — *if the two triangles were fused into one face by removing
`e`, would the merged polygon still be convex at each of the two diagonal
endpoints?* — and merges only when the answer is yes at **both**.

To picture the merged corner at one diagonal endpoint, think of the two
triangles laid side by side across `e`. On the triangle the endpoint already
belongs to, the endpoint has a neighbour along the *perimeter* (the polygon
edge that is **not** the diagonal). On the opposite triangle there is exactly
one corner not on the diagonal at all — its **far corner**. After the merge,
the endpoint's two incident edges in the combined polygon run to (a) that same
perimeter neighbour and (b) the opposite triangle's far corner. Those are the
two directions that define the merged corner there; the diagonal itself
disappears.

So for each diagonal endpoint the operator reconstructs the merged corner from
three vertices it can name geometrically — the endpoint, its **perimeter
neighbour** on the endpoint's own triangle, and the **far corner of the
opposite triangle** — and runs exactly the same signed convexity test as §3.1
against the **captured face normal** (taken before triangulation, so it is the
single stable reference for every corner the pass examines):

```rust
fn join_keeps_convex(mesh: &Mesh, e: EdgeRef, face_normal: Vec3) -> bool {
    // The two diagonal endpoints, each paired with the triangle it sits on.
    for endpoint in e.diagonal_endpoints() {
        let endpoint_pos       = endpoint.position();
        let perimeter_neighbour = endpoint.perimeter_neighbour_pos();   // along the polygon edge
        let opposite_far        = endpoint.opposite_triangle_far_pos(); // the far corner across `e`

        // Merged-corner directions leaving the endpoint, then the signed
        // convexity test from §3.1 against the captured face normal.
        let to_far       = opposite_far - endpoint_pos;
        let to_neighbour = perimeter_neighbour - endpoint_pos;
        let corner_normal = cross(to_far, to_neighbour);

        if dot(corner_normal, face_normal) <= EPS {
            return false; // the merge would leave (or create) a reflex corner here
        }
    }
    true
}
```

The cross-product factors are ordered to match the §3.1 convention (a convex
merged corner yields a positive dot against the face normal); the same ordering
must be used in both places so "convex" means the same sign throughout.

If **both** new corners pass (`dot > EPS`), the join is performed:

```rust
let (face_a, face_b) = e.adjacent_faces();
let f_new = faces_join(mesh, &[face_a, face_b])?; // §9 "Face join", deleting
flag_into_faces_out(mesh, f_new);
```

The composed face join ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9)
builds one new face over the two pieces and deletes the diagonal `e` with them. That face is
flagged into `faces.out`. The diagonal `e` is now gone from the live mesh, so —
whether or not its flag bit was set as the sweep reached it (§4.1) — it is not a
*surviving* divider and does not appear among the slot's live members.

If **either** new corner fails the test, the diagonal is **kept** — no join is
performed, `e` remains as a surviving interior divider, and it stays a live
member of `edges.out`.

The `EPS` is a small positive epsilon (the convex test uses a strict
"comfortably greater than zero" threshold rather than exact zero, so a corner
that the merge would leave *exactly* straight — collinear, 180° — is treated as
not-safe-to-merge and the diagonal is kept; this avoids producing degenerate
straight corners).

The merge-back never re-runs the whole pass; it is a **single greedy sweep**
through the sorted diagonals. A diagonal that was kept is never reconsidered, and
a join is never undone.

### 4.4 Deferred doubled-face cleanup

After the merge-back sweep finishes, any doubled faces the triangulator deferred
(§4.1) are killed. As with connect-verts ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)
§6.3), killing them mid-sweep would invalidate the loop/face handles the
merge-back is walking, so the kills are batched to the end. On the common path
(no edge-reuse during triangulation) there are no doubled faces and this is a
no-op.

---

## 5. Worked examples

### 5.1 Concave quad → one diagonal

The smallest non-trivial case. A quad with one reflex corner (the "shark-fin"
shape, [`bmesh-compat-tests` `concave_quad`](../../bmesh-compat-tests/src/fixtures.rs)).
The fixture winds `0 → 1 → 2 → 3` with `v0 = (0, 0)`, `v2 = (2, 0)` on the
baseline and **both** `v1 = (1, 0.5)` and `v3 = (1, 1)` lifted *above* that
`v0`-`v2` line — `v3` the outer spike, `v1` denting inward just below it. Because
both interior corners sit on the same side, the `0-2` diagonal runs *outside* the
polygon (it would pass below the dented `v1`), so the only legal triangulation
uses the `1-3` diagonal:

```
   before: concave quad, reflex corner at 1 (R)         after: two triangles

            3  (1, 1)   outer spike                          3
           /|\                                              /|\
          / | \                                            / | \
         /  1R \   <- v1=(1,0.5) dents inward,            /  1R \
        /  ' '. \     making corner 1 reflex             /  '|'. \
       / .'    '.\    (both 1 and 3 above the 0-2 line;  / .' | '.\
      0----------2    so the 0-2 chord exits the poly)  0-----+----2
   (0,0)       (2,0)                                       1-3 diagonal
```

- `n = 4`, so triangulation adds `n − 3 = 1` diagonal (the `1-3` edge) → 2
  triangles.
- The single diagonal is the only one in the merge-back order. Joining across it
  would re-create the original concave quad — the test at the reflex corner 1
  fails (`dot <= EPS`) — so the diagonal is **kept**.
- **Result:** 4 V, 4 → 5 E, 1 → 2 F. The concave quad becomes two convex
  triangles. This is identical to triangulating the quad with the 1-3 diagonal —
  exactly the render-time concave-quad rotation of
  [`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §5.1.

### 5.2 Convex quad → no-op

A plain convex quad ([`bmesh-compat-tests` `quad`](../../bmesh-compat-tests/src/fixtures.rs))
has all four corners convex, so the concavity test (§3.1) returns false and the
face is never triangulated.

- **Result:** 4 V, 4 E, 1 F — unchanged. The contrast pin for §5.1: the same
  arity, the only difference being concavity.

### 5.3 Concave pentagon → the necessary cut survives

A concave pentagon with one reflex corner
([`bmesh-compat-tests` `concave_pentagon`](../../bmesh-compat-tests/src/fixtures.rs),
reflex at index 2). The fixture winds `0 → 1 → 2 → 3 → 4` with `v0 = (0, 0)`,
`v1 = (2, 0)`, `v2 = (1, 1)`, `v3 = (2, 2)`, `v4 = (0, 2)`. The notch is the
central vertex `v2`, pulled *inward* from the right-hand edge so it sits between
`v1` (bottom-right) and `v3` (top-right): a Pac-Man mouth that opens toward the
**right** side of the polygon, not the top:

```
   before: concave pentagon, reflex corner at 2 (R)

        4 ___________ 3   (2, 2)
        |             '.
        |               '.
        |          2R ___,'  <- v2=(1,1) bites in from the right,
        |          ,--''        making corner 2 reflex; the notch
        |       ,-'             opens toward the v1-v3 (right) edge
        0 ____,'
     (0,0)         1  (2, 0)
```

- `n = 5`, so triangulation adds `n − 3 = 2` diagonals → 3 triangles.
- Some of the resulting diagonals can be merged away (where the two triangles
  form a convex quad), but at least the cut(s) isolating the reflex corner 2
  survive the convexity test. The final decomposition is a set of convex pieces.
- **Result:** 5 V, edges and faces increase by the number of surviving cuts.
  Because the operator decides the exact cut set automatically, the A/B test
  pins the result against BMesh's output rather than asserting fixed counts (the
  count depends on the triangulation + merge order, which the test reproduces by
  running the same oracle on both sides — §6, §7).

---

## 6. Equivalence and testing

Two connect-verts-concave implementations are compatible if, for every input
face set and input mesh, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **`edges.out` / `faces.out` enumeration order** — both are sets; the canonical
  comparison ignores them and compares the resulting mesh topology.

- **The exact cut set.** Because the operator *chooses* its diagonals, two
  implementations only agree if they reproduce the same three decisions: the
  **triangulation** (which diagonals the beautify triangulator emits —
  [`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §7, §8),
  the **diagonal order** (§4.2 reflex-class-then-longest), and the
  **merge-back convexity decisions** (§4.3). All three are deterministic
  functions of the geometry, so a faithful implementation lands the same convex
  decomposition. This is the operator's central parity surface, and it is
  inherited from the triangulator: getting connect-verts-concave to match BMesh
  reduces almost entirely to getting the **beautify triangulation** to match
  (the parity work the `triangulate` row already covers).

- **Sub-face customdata identity.** Each triangulation triangle and each
  merge-back join inherits per-face / per-loop customdata from the source face,
  following the triangulation and face-join customdata conventions
  ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md),
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9). Pinning
  this requires per-face / per-loop customdata on the source faces and matching
  the triangulation + merge order between implementations.

Because the surviving cut count is geometry-dependent, the A/B harness runs the
BMesh operator as the oracle on both sides rather than asserting hand-computed
deltas for the multi-cut cases; the simple single-diagonal cases (§5.1, §5.2)
*do* admit fixed-count assertions and use them as a sanity backstop.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Concave quad → one diagonal cut.** `concave_quad`: the §5.1 case. The single
  necessary diagonal survives; the quad becomes two triangles. Pins the
  concave-face-triggers-decomposition path and the minimal cut.

- **Convex quad → no-op.** `quad`: the §5.2 contrast. All corners convex, no
  triangulation, unchanged. The contrast pin that makes the concave-quad row
  meaningful (a regression that triangulates *every* face would still pass the
  concave row but fail this one).

- **Convex n-gon → no-op.** `pentagon` / `hexagon`: a larger convex face is also
  untouched. Confirms the concavity gate scales past the quad.

- **Triangle → no-op.** `tri`: the `face_len <= 3` gate skips it outright.

- **Concave pentagon → multi-cut decomposition.** `concave_pentagon`: the §5.3
  case. The reflex corner forces at least one surviving cut; the result is a set
  of convex pieces compared against the BMesh oracle.

- **Concave n-gon with two reflex corners** (a new fixture, §7) → exercises the
  §4.2 reflex-vs-reflex "sort reflex pairs last" ordering, which a single-reflex
  fixture cannot.

- **Mixed input set** (`pentagon_and_triangle` or a concave-plus-convex pair) →
  confirms each face is gated independently: the concave one is decomposed, the
  convex/triangle one is left alone, in a single operator call.

---

## 7. Test fixtures

The single-reflex cases reuse existing fixtures (`concave_quad`,
`concave_pentagon`, `quad`, `pentagon`, `hexagon`, `tri`). One new fixture is
needed to exercise the §4.2 reflex-pair ordering:

- **`concave_hexagon_two_reflex`** — a hexagon in the XY plane (CCW) with **two**
  non-adjacent reflex corners, so the triangulation produces a diagonal whose
  *both* endpoints are reflex-tagged (§3.1) and the §4.2 "reflex pairs last"
  sort key is actually exercised. A single-reflex polygon can never produce a
  both-endpoints-reflex diagonal, so this fixture is required to distinguish the
  ordering rule from a plain longest-first sort.

The two-reflex hexagon is the canonical shape for the reflex-vs-reflex ordering
the way the contiguous-run fixture is canonical for connect-verts' anchor filter.

---

## 8. Relationship to neighbouring operators

- **`connect_verts`** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)) is the
  *selection-driven* member of the family: the caller names corner pairs and the
  operator chords exactly those, using **face-split (SFME)**. Connect-verts-concave
  is the *automatic* member: the caller names faces and the operator chooses the
  cuts, using **triangulate-then-merge-back (composed face join)**. They share the family name
  and the goal (add interior edges to a face) but **not** the primitive — SFME
  for connect-verts, triangulation and the composed face join for connect-verts-concave. The
  "connect-verts diagonals" framing is conceptual; the implementations are
  distinct.

- **`triangulate`** ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md))
  is the *first half* of connect-verts-concave — the over-cut. Connect-verts-concave
  triangulates exactly as triangulate does (the beautify n-gon path), then adds
  the merge-back pass on top. A faithful triangulate is therefore a prerequisite
  for a faithful connect-verts-concave, and the bulk of the parity surface (§6)
  is the triangulation's.

- **The dissolve family** ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md),
  [`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md)) is the source of the *merge-back*
  primitive: removing an interior diagonal by joining its two faces is the
  composed face join, the merge that dissolve performs
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9). The
  difference is the *condition*: dissolve merges across every selected (or
  limit-passing) edge unconditionally, whereas connect-verts-concave merges
  across a triangulation diagonal **only if** the result stays convex. In effect
  connect-verts-concave is "triangulate, then dissolve back every diagonal that
  isn't needed for convexity."

- **`connect_verts_nonplanar`** ([`CONNECT_VERTS_NONPLANAR.md`](CONNECT_VERTS_NONPLANAR.md))
  is the sibling automatic operator: it decomposes *non-planar* faces (faces
  whose corners don't lie in one plane beyond an `angle_limit`). It follows the
  same automatic, face-set-driven family pattern (decide an interior cut set from
  geometry rather than from a caller-named corner selection), with a
  **planarity-based** criterion in place of the convexity criterion this operator
  uses — but it reaches its decomposition by a *different* mechanism: rather than
  over-cutting and merging back, it picks the single diagonal whose two halves are
  each flattest (an O(n²) Newell-normal + planar-error search), cuts it with
  **face-split (SFME)** only if the fold exceeds the tolerance, and **recurses**
  on the two halves. So the two automatic siblings share the family name and the
  face-set input but differ on both criterion (convexity vs planarity) and
  primitive (triangulate and face join vs recursive SFME).
