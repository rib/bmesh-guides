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

- `edges.out` — the new diagonals (§4.1) that the merge-back keeps. Each new
  diagonal is flagged when the merge sweep visits it (§4.3), and one that is merged
  across is deleted, so it is not in the slot. An edge that already had a face can
  also divide two pieces. It is not a new diagonal, so it is not flagged.
- `faces.out` — the triangles of each cut face and the pieces merged from them, as
  far as they are still in the mesh at the end. These are not in the slot:
  - an input face that was not cut;
  - a triangle or a piece that a merge joined into a larger piece;
  - a triangle deleted as a double (§4.4), and the older face it doubled;
  - an older face that doubles a merged piece (§4.3).

  An older face is in the slot only if an earlier cut of the same call made it.

If no input face is cut, both slots are empty.

The input face itself often does not survive. The triangulation keeps it as one of the
triangles (§4.1). A merge deletes both faces it joins and builds a new one, so the
input face goes if its triangle is merged. It also goes if its triangle is a double
(§4.4).

The flags last for the whole call, over all input faces. An element that an earlier face
flagged stays in the slot if a later face of the call uses it again (§4.3 has an
example).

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

The net delta for one concave `n`-gon that ends up as `c` convex pieces, if no edge
was on a diagonal before and so no triangle is a double:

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

Where the triangulation reuses an edge (§4.1), the deltas change:

- A reused edge that stays as a divider adds no edge.
- A reused edge without a face that is merged across is deleted, so the mesh loses it.
- A triangle that is a double is killed (§4.4), so the mesh gains one face fewer.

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
normal:

1. Read the face's **stored normal** once, before triangulating, and use that
   copy for the whole pass: here, and in the merge test (§4.3). For five or more
   corners the triangulation of §4.1 projects along the same stored normal
   ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
   §3.1). Nothing recomputes or normalises it on the way. The framework
   refreshes normals only when the operator returns
   ([`../BMESH.md`](../BMESH.md) §11.3), so the value is whatever the caller
   left. The end of this section shows what a zero or an old normal does.
2. At each corner, take the two perimeter edges meeting there as **direction
   vectors pointing away from the corner vertex** — one toward the previous
   vertex along the cycle, one toward the next.
3. Form the corner's own **signed normal** as the cross product of those two
   incident directions. Its magnitude is the corner's turn; its *sign* (which
   way it points along the face-normal axis) encodes whether the corner turns
   the same way the face winds or the opposite way.
4. Take the dot product of the corner normal and the stored normal:
   - above zero: the corner turns with the winding and is **convex**;
   - zero or below, or NaN: the corner is **reflex** (concave). A straight corner is
     therefore reflex.

In `f32`, with `here` the corner's vertex and `prev` and `next` its neighbours in
the cycle:

```rust
fn corner_is_convex(prev: Vec3, here: Vec3, next: Vec3, stored_normal: Vec3) -> bool {
    cross(next - here, prev - here).dot(stored_normal) > 0.0
}
```

The comparison has no tolerance. The product shrinks with the square of the edge
length, but its sign does not depend on the size, so a small convex face is left
alone: a square with sides of 0.0003 has products of about 9e-8 and is not cut. The
merge test does have a tolerance (§4.3).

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

**A stored normal that does not fit the face.** A new face has a zero normal until
something computes it, and a face keeps its old normal when its vertices move. The
rules above then give:

| Stored normal | Result |
|---|---|
| zero | While the cross products are finite, every product is zero, so every corner is reflex and no merge passes. Every input face with four or more corners is left as triangles, convex or not. An overflow gives NaN (§4.3). |
| opposite to the face's winding | A convex face has only reflex corners. It is cut and never merged. |
| at a right angle to the face | As for zero, up to rounding. |
| any other | The products decide. A folded quad that is concave about its own normal can be convex about the old one, and is then left whole. |

For example, the quad `(0, 0, 0)`, `(1, 0.5, 0)`, `(2, 0, 0)`, `(1, 0.4, 1)` has a
normal along `(0, -10, -1)`. If its last vertex moves to `(1, 1, 1)` and the normal
is not updated, all four corners are convex about the stored normal, and the quad
is not cut. After an update, corner 1 is reflex and the quad is cut along `{1, 3}`.

With such a normal the diagonals of a face with five or more corners also differ,
because the projection does
([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §7.5). A
quad's diagonal does not depend on the normal. BMesh asserts that the normal fits when it
triangulates such a face, and a debug build with Blender's default options aborts there.
A release build does not check, and gives the result described here.

### 3.2 Triangles and convex faces are skipped

A triangle has no diagonals, so it is excluded before the concavity test (the
`face_len <= 3` gate), whatever its stored normal. A convex `n`-gon passes the length gate but fails the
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
- puts an edge on each of the `n − 3` interior diagonals (the triangulation's chords).
  If an edge already joins the two corners, it uses that one, and otherwise it creates
  one;
- copies the source face's per-face and per-loop customdata onto every output
  triangle, following the triangulation customdata convention.

The choice of triangulation matters for *which* diagonals appear, and the
beautify pass ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md)
§8) is used specifically so the diagonals tend to connect nearby corners — that
makes the subsequent merge-back produce well-shaped convex pieces rather than
slivers. The beautify policy is the same one the n-gon triangulate path uses by
default; connect-verts-concave does not introduce a new triangulation mode.

The steps below work on the **new diagonals**. These are the interior diagonals whose
edge had no face when the first triangle on it was built:

- An edge that the triangulation created is a new diagonal.
- So is an existing wire edge (an edge without a face). It is sorted, flagged and merged
  across like the others, and a merge deletes it.
- An existing edge with a face is not. It is never merged across, and this face's cut
  does not flag it.

Example: the pentagon `[0, 1, 2, 3, 4]` with its vertices at (0, 0), (4, 0), (4, 3),
(0, 3) and (−4, 5) is concave at 3. It is triangulated along `{0, 3}` and `{1, 3}`.

| Before the call | Left of the pentagon | `edges.out` |
|---|---|---|
| neither edge | `[0, 1, 2, 3]` and `[0, 3, 4]` | `{0, 3}` |
| a wire edge on `{1, 3}` | the same two; the wire edge is deleted | `{0, 3}` |
| a wire edge on `{0, 3}` | the same two | `{0, 3}` |
| another face on `{1, 3}` | `[0, 1, 3, 4]` and `[1, 2, 3]` | empty |

In the last row `{1, 3}` is passed over. The merge across `{0, 3}` then joins two
triangles, and their union is convex at 0 and 3.

The triangulator may report a **doubled face** — a new triangle whose corner ring
coincides with a pre-existing face (the edge-reuse outcome documented in
[`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §9.4).
These are collected and **deferred**, killed only after the whole face's
merge-back pass completes (§4.4) — the same deferral discipline connect-verts
uses for its duplicate sub-faces ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.3).

The input face and every new triangle are flagged into `faces.out`. The new
diagonals are flagged into `edges.out` as the merge sweep visits each one (§4.3).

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

**Equal diagonals.** Two diagonals are equal if they are in the same reflex class
and their squared lengths are the same `f32`. They stay in the order in which the
triangulation reaches them:

- Take the triangles in the order they are made. For five or more corners this is
  the order of the final triple list, after beautify
  ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §8.4).
  The triangle that takes over the input face's handle comes last.
- In each triangle, take the sides from its first corner, in cycle order: first to
  second, second to third, third to first.
- A new diagonal (§4.1) counts at the first triangle that has it as a side. Its
  second triangle does not add it again.

A quad has one diagonal, so it has no ties.

The order decides the result. Take the pentagon `[0, 1, 2, 3, 4]` with its vertices
at (0, 0), (2, 0), (1.5, 1), (2, 2) and (0, 2). It is concave at 2, and `{0, 2}` and
`{2, 4}` have the same length. A merge across either one is allowed, and the other is
then refused. The face's first corner decides which comes first:

| First corner | Triangles in order | First diagonal | Pieces |
|---|---|---|---|
| 0 | `4 0 2`, `0 1 2`, `2 3 4` | `{0, 2}` | `[0, 1, 2, 4]`, `[2, 3, 4]` |
| 1 | `0 1 2`, `2 3 4`, `2 4 0` | `{0, 2}` | `[0, 1, 2, 4]`, `[2, 3, 4]` |
| 2 or 3 | `2 3 4`, `4 0 2`, `0 1 2` | `{2, 4}` | `[0, 1, 2]`, `[0, 2, 3, 4]` |
| 4 | `3 4 2`, `4 0 2`, `0 1 2` | `{2, 4}` | `[0, 1, 2]`, `[0, 2, 3, 4]` |

BMesh sorts with the C++ standard library's sort, which does not promise to keep
equal elements in order. The GNU library keeps them for up to 16 diagonals, which is
a face of up to 19 corners. For more, the order of equal diagonals belongs to the
library, and an implementation need not match it. A stable sort gives BMesh's order
up to that size.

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

The diagonal `e` is the shared edge of two pieces. A piece is one of the
triangles, or a larger face that an earlier merge of this pass built; the number
of corners is not tested. For example, `[0, 1, 2, 5, 3, 4]` with a convex pentagon
`0 1 2 5 3` and a triangle on `{0, 3}` ends as those two faces, after two merges.

The two endpoints of `e`, call them the **diagonal endpoints**, are the only
corners whose shape changes when the pieces merge. The test asks whether the
merged polygon would be convex at each of them, and the pieces are merged only
when the answer is yes at **both**.

At a diagonal endpoint each piece has one other edge besides `e`. After the
merge, the endpoint's two edges run to its **perimeter neighbour** on its own
piece and to its **neighbour across `e`** on the opposite piece. On an opposite
triangle that is the one corner not on `e`.

So for each diagonal endpoint the operator takes the endpoint and those two
neighbours and tests the corner against the stored normal captured in §3.1. The
test differs from §3.1 in two ways: it has a tolerance, and it takes the cross
product of other differences. The exact value is the same, but the `f32` rounding
is not.

```rust
fn join_keeps_convex(mesh: &Mesh, e: EdgeRef, stored_normal: Vec3) -> bool {
    // The two diagonal endpoints, each paired with the piece whose loop on `e` starts there.
    for endpoint in e.diagonal_endpoints() {
        let endpoint_pos       = endpoint.position();
        let perimeter_neighbour = endpoint.perimeter_neighbour_pos();   // along the polygon edge
        let across              = endpoint.neighbour_across_pos();      // on the opposite piece

        let corner_normal = cross(endpoint_pos - across, across - perimeter_neighbour);

        if dot(corner_normal, stored_normal) <= f32::EPSILON {
            return false; // the merge would leave (or create) a reflex corner here
        }
    }
    true
}
```

A corner passes only if its product is above the single-precision machine epsilon,
`2^-23` or about 1.19e-7. A product equal to it fails. A convex merged corner gives a
positive product, as in §3.1.

The exception is a product that is NaN, which passes, because the comparison above only
refuses values at or below the epsilon. The pieces are merged when each of the two products
is NaN or above the epsilon. In §3.1 a corner with a NaN product counts as reflex. So a
concave face can be cut and merged back whole. A product is NaN when:

- the normal or a position holds a NaN;
- both halves of a component of the cross product overflow with the same sign, which leaves
  infinity minus infinity;
- one half overflows and the stored normal is 0 on that axis, which leaves infinity times 0
  in the dot product.

Example: the quad `(0, 0)`,
`(5, 2)`, `(2.4, 2.2)`, `(2, 5)` with normal `(0, 0, 1)` is concave at corner 2 and is cut
along `{0, 2}`. With its coordinates multiplied by 1e25, the merge test gives positive
infinity at corner 0 and NaN at corner 2. The face ends as one quad, which is in
`faces.out`, and `edges.out` is empty.

If both corners pass, the join is performed:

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

**A merged piece over an existing face.** If a face already has the merged piece's
edges, it is the piece's double ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.2). The
operator has it reported and does nothing with it, so both faces stay. The merged piece
is flagged into `faces.out` and the double is not. A piece always has a diagonal on its
outline, so its double can exist only if the edge there already had a face (§4.1).
Example: the pentagon of §4.1 is cut into the rectangle `[0, 1, 2, 3]` and the triangle
`[0, 3, 4]`. If a quad `[0, 1, 2, 3]` is already in the mesh, the cut leaves that quad,
the merged rectangle and the triangle. `{0, 3}` had a face, so `edges.out` is empty.

The same happens when one call cuts two equal concave faces. With that pentagon twice
in `faces`, the second one's rectangle has the first one's as its double and both stay.
Its triangle on `{0, 3}` duplicates the first one's and is killed (§4.4). The result is
two rectangles and one triangle. The slots have what either face flagged:

- `edges.out` is `{0, 3}`. The first face flagged it. For the second face it is a reused
  edge, and the flag stays.
- `faces.out` is both rectangles and the triangle, which the first face flagged.

If **either** new corner fails the test, the diagonal is **kept** — no join is
performed, `e` remains as a surviving interior divider, and it stays a live
member of `edges.out`.

The tolerance is absolute, and the product shrinks with the square of the edge
length. With a unit normal this means:

- A corner that the merge would leave straight, or nearly so, is refused. On a face
  with edges of about 1, a corner whose product is 1.5e-7 is merged and one whose
  product is 1e-7 is not.
- A concave face whose corners all lie within about 0.0003 of each other is cut into
  triangles and nothing is merged back. The pentagon of §4.1 scaled by 0.0002 ends as its
  rectangle and triangle, and scaled by 0.00005 as three triangles.

The merge-back never re-runs the whole pass; it is a **single greedy sweep**
through the sorted diagonals. A diagonal that was kept is never reconsidered, and
a join is never undone.

### 4.4 Deferred doubled-face cleanup

After the merge-back sweep finishes, any doubled faces the triangulator deferred
(§4.1) are killed, and the faces they duplicate stay. Only triangles from the
over-cut are deferred this way, never a merged piece (§4.3). The killed triangle can be
the input face itself. Example: a face `[1, 2, 3]` beside the pentagon of §4.1, which is
itself turned into the triangle `[1, 2, 3]`. The input face is killed and the older
triangle stays. As with connect-verts ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)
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
  fails (`dot <= f32::EPSILON`) — so the diagonal is **kept**.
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
  the **diagonal order** (§4.2 reflex class, then longest, then the order of the
  triangles), and the
  **merge-back convexity decisions** (§4.3). All three are deterministic
  functions of the geometry, so a faithful implementation lands the same convex
  decomposition. The geometry includes the stored normal (§3.1). This is the operator's central parity surface, and it is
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
