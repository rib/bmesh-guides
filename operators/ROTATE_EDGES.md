# Rotate Edges

This document describes the **rotate-edges** operator: the "spin each
selected edge to its other diagonal" tool. Where the single-edge
**edge-rotate** Euler-composed operation
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge
rotate") handles one manifold edge in isolation — join its two faces with
the composed face join, re-split along the other diagonal with SFME —
rotate-edges is the **operator-level layer on top**: it takes a *set* of edges plus a
direction flag, decides per edge whether the rotation is *eligible*,
sequences the eligible rotations in a careful order, skips the ineligible
ones silently, and reports the surviving rotated edges in an output slot.

The novelty of this operator is entirely in the **set handling**: the
eligibility predicate, the two iteration strategies (one for selections
whose edges don't share faces, one for selections that do), and the rules by
which an edge that was refused is tried again after a neighbour rotates. The per-edge surgery is *exactly* the single-edge
edge-rotate of `RADIAL_EDGE_STRUCTURE.md` §9; this guide does not
re-derive it. Read that section first — everything below assumes the
single-edge `edge_rotate(e, ccw)` primitive and its direction/guard
contract.

The driving use is the editor's "Edge → Rotate Edge CW / CCW" tool: select
a strip or fan of edges and spin them all in one direction. Because the
operator rotates a *region* of edges that may share faces, the order in
which it spins them matters for the final topology — spinning edge A first
can change which diagonal edge B would land on, or even make B ineligible.
The operator's ordering rules (§4) fix that order. They limit how far the result
depends on the order of the input slot (§4.1, §5).

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The input ("selected") edges. Each is a candidate to rotate; ineligible ones are skipped (§3). |
| `use_ccw` | bool | `false` | Direction, passed unchanged as the `ccw` flag of the single-edge primitive ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge rotate", *Direction*). It picks which of the edge's two faces is the join's first face, and that face decides the outputs' first loops, their per-face data and the stored normal they carry inside the body ([`../BMESH.md`](../BMESH.md) §11.3). On two triangles both values connect the same two apexes. On larger faces they connect different corner pairs. |

The operator emits one output buffer:

- `edges.out` — the edges that resulted from a **successful**
  rotation. Each successful rotation kills the input edge and creates a new
  edge across the other diagonal
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9), so the
  reported edge is the *new* edge, never the input edge. Edges that were
  skipped as ineligible (§3) contribute nothing to `edges.out`. See §6.

Note what is **not** a parameter, by contrast with the single-edge
primitive's full guard menu:

- No exposed *check flags*. The single-edge primitive accepts a check-flag
  bitmask (exists / splice / degenerate / beauty —
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9 names these
  as the guard set). The operator chooses the flag set itself, based on the
  selection size (§3.2): a single-edge selection uses only the
  "would-duplicate-an-existing-edge" guard; a multi-edge selection adds the
  "would-produce-a-degenerate-face" guard. The caller does not pick.
- No `use_merge` / splice option. The operator never merges the rotated
  edge onto a coincident existing one; it declines the rotation instead.

---

## 2. The structural picture

A single rotation is the §9 surgery: the edge `e` and its two adjacent
faces `f_a`, `f_b` are replaced by the two faces split along the *other*
diagonal of the union quad.

[![The horizontal diagonal e joins b and d. The new vertical diagonal joins a and c inside the same diamond.](../assets/illustrations/rotate-edges-diamond-light.webp)](../assets/illustrations/rotate-edges-diamond-light.webp)

*The heavy stroke marks the shared edge. The rotation removes
`e` (b–d) and creates a–c. The two new triangles lie to the left
and right of a–c.*

<details markdown>
<summary>Text diagram</summary>

```
   before: edge e = {b, d} shared        after: new edge {a, c} on the
   by two triangles                      other diagonal

         a                                     a
        / \                                   /|\
       /   \                                 / | \
      d-----b     rotate  ->                d  |  b
       \   /                                 \ | /
        \ /                                   \|/
         c                                     c

   The labelled edge in the "before" picture is the b--d diagonal (e);
   the labelled edge in the "after" picture is the a--c diagonal ({a, c}).

   e = {b, d} is killed; the new edge {a, c} is created across the other
   diagonal of the quad (a, b, c, d). The two triangles f_a = (a, b, d)
   and f_b = (b, c, d) become (a, b, c) and (a, c, d).
```

</details>

For a **set** of edges, the operator applies this surgery once per eligible
edge. The interesting structure is *between* the rotations:

- **Disjoint case** (no two input edges with two faces share one). Rotating one
  edge does not change the faces beside another that has two faces, so the
  diagonal each such edge would move to is fixed up front. Whether it may move
  there can still depend on which edges rotated before it. The operator takes a
  single straight pass in input order (§4.1, with the exception for an edge with
  four or more faces).

- **Shared-face case** (two or more input edges flank the same face).
  Rotating one edge re-shapes a face that another input edge also borders,
  so a later edge's eligibility — and which diagonal it would rotate onto —
  depends on whether its neighbour rotated first. The operator orders the
  rotations by length (§4.2), and lets an edge that was refused try again after
  one of its neighbours rotates.

What the new edge, the two faces and their corners inherit, and how a pair of
faces wound against each other is handled, is
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge rotate".

When the two faces meet only at the rotated edge and neither visits a vertex twice,
a rotation changes no element count. One edge is killed and one created, and the two
faces are replaced by two. The counts can change when the two faces also meet
elsewhere, when one of them visits a vertex twice, or when an earlier join of the run
failed
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Failed join*
and *Marks left by a join*):

| Case | Vertices | Edges | Faces |
|---|---|---|---|
| the join also deletes `n` edges and `m` vertices | `−m` | `−n` | 0 |
| the join fails and leaves its wire edge | 0 | +1 | 0 |
| the join deletes `n` other edges and `m` vertices, and its union lacks a corner that the rotation needs (§3.1) | `−m` | `−n` | −1 |
| the join succeeds on an edge that an earlier failed join marked, and kills nothing | 0 | +1 | +2 |

---

## 3. Eligibility

Before (and during) the sweep, each candidate edge is tested for
**rotatability**. An edge is eligible iff all of:

1. **It is 2-manifold** — its radial cycle has exactly two faces. A
   boundary edge (radial 1), a wire edge (radial 0), or a non-manifold edge
   (radial ≥ 3) cannot be rotated: there is no well-defined "other
   diagonal" of a quad that doesn't exist. Ineligible edges of this kind
   are silently skipped. The two faces must also continue to different corners
   at each endpoint of the edge, the shape test of
   [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9
   (*Refusals*). Their winding does not matter: two faces wound against each
   other are eligible.

2. **The target diagonal does not already exist** — the corner pair the
   rotation would connect (`(a, c)` in the §2 picture) must not *already* be
   joined by an edge. If it is, the rotation would produce a duplicate
   edge; the operator declines it (the "exists" guard). This is the guard
   that fires when the union quad already carries its other diagonal as a
   real edge — e.g. rotating an edge whose two opposite corners are also
   directly connected through a third face.

3. **(Multi-edge selections only) the result is not degenerate** — the two
   re-split faces must not fold the union quad inside-out. This is the
   "degenerate" guard, and it is applied *only* when the selection has more
   than one edge (§3.2). On a single-edge selection the degenerate guard is
   *off*, so a single edge rotates even into a degenerate result (the caller
   asked for exactly that edge; the operator obliges). The precise predicate
   the guard applies is the **corner-orientation test** of §3.3.

In the shared-face case an edge is tested more than once, because a neighbour's
rotation can change the verdict. Condition 1 decides whether the edge enters the
heap. Conditions 2 and 3 are tested when it leaves the heap, against the mesh of
that moment, and an edge they refuse can enter again after a neighbour rotates
(§4.2).

### 3.1 What "ineligible" does — skip, never fail

An ineligible edge is **skipped**, not an error. The operator does not
abort, does not roll back, does not report the skip. It simply moves on to
the next candidate. A selection that is *entirely* ineligible (e.g. all
boundary edges) is a complete no-op: the mesh is unchanged and `edges.out`
is empty. This is the same "filter, don't fail" discipline the connect-verts
and dissolve families use ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §8,
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.3): the operator does the
eligible subset and leaves the rest alone.

An eligible edge can still fail inside the primitive, when its two faces also
meet away from it. That leaves a wire edge behind
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Failed
join*). `edges.out` does not list that wire edge. In the heap sweep the edge
keeps its tag and can enter the heap again (§4.2), and a second attempt can
succeed.

The join can also succeed and leave a face without a corner that the new diagonal
needs, if one of the two faces visits a vertex twice
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Refused split*).
The selected edge and both faces are then gone. One merged face and a wire edge
stand in their place, and `edges.out` lists neither edge. The simple sweep goes on to
the next edge. Example: `[0, 1, 2, 3, 4]` and `[1, 0, 5, 3, 4, 0, 6]` with `{0, 1}`
selected and `use_ccw` false leave the face `[0, 5, 3, 2, 1, 6]` and the wire edge
`{6, 4}`, and `edges.out` is empty. The other refusal there, of corners that are
neighbours on the union, cannot arise here, because the exists guard refuses it.

A failed join of two faces wound against each other also leaves one of them
reversed. The target diagonal of an edge follows from the winding of the face on
its radial entry, so the reversal can change the target of the other selected
edges on that face. An edge that was refused can become eligible this way,
although nothing beside it has rotated.

### 3.2 The check-flag set is chosen by selection size

The operator picks the guard set (§3 conditions 2 and 3) based on whether
the selection is a single edge:

- **Single-edge selection** (`edges.len() == 1`). Guard set = `{exists}`.
  The degenerate guard is *off*. Rationale: the caller named exactly one
  edge; the operator honours it unless the rotation would literally
  duplicate an edge. No other input edge will rotate from the faces it leaves,
  so a folded result spreads no further.

- **Multi-edge selection** (`edges.len() > 1`). Guard set =
  `{exists, degenerate}`. The degenerate guard is *on*. Rationale: when
  spinning a region of edges, a rotation that produces a folded or
  zero-area face would cascade — a later edge bordering that face would
  then rotate from broken geometry. Rejecting degenerate results keeps the
  region's surgery well-formed. The cost is that some edges in a tight
  region are skipped that a lone-edge call would have rotated.

This selection-size dispatch is the single most surprising behaviour of the
operator: **the same edge can rotate when selected alone but be skipped when
selected as part of a region**, purely because the degenerate guard switches
on. A parity implementation must replicate the dispatch exactly, or the
multi-edge cases diverge on tight/folded geometry.

The remaining two guards the single-edge primitive offers — the **beauty**
guard (skip unless the edge is strictly longer than the new diagonal) and the
**splice** guard (reuse an edge that already joins the corners) — are
**never enabled** by this operator, at either selection size. The guard set is
exactly `{exists}` or `{exists, degenerate}` and nothing else. No operator in
these guides enables beauty or splice. Beautify-fill scores its candidates with
its own metric before it calls the primitive
([`BEAUTIFY_FILL.md`](BEAUTIFY_FILL.md) §4).

### 3.3 The degenerate predicate — the corner-orientation test

The "degenerate" guard of §3 condition 3 is a single geometric test applied
to the **candidate post-rotation edge** before it is committed. It answers
one question: *would re-chording the union quad onto the other diagonal turn
either re-split face inside-out (or paper-thin)?* If so, the rotation is
declined. The test is local. It reads the edge's two endpoints, the two arrival
corners and one further corner beside each. It works in 3-D, so it stays correct
on a folded quad where projecting to a plane would lose the sign.

Recall the §2 labelling: the current edge `e = {b, d}` is the diagonal
shared by faces `f_a` and `f_b`; the candidate rotation moves it to the other
diagonal `{a, c}`. So `b` and `d` are the corners the edge **leaves**, and
`a` and `c` are the corners it **arrives at** (the new diagonal's endpoints).
Each of `a` and `c` is a corner where one re-split face hinges.

The predicate is **per-arrival-corner**. It evaluates each arrival corner
*independently* — there is no step that compares the two re-split faces to
one another. Work in normalized direction vectors so the test is
scale-independent. Two vectors are shared by both arms, so name them once:

- `dir_old` = direction along the *old* diagonal, `b → d` (the edge `e`
  being rotated away).
- `dir_new` = direction along the *new* diagonal, `a → c`.

Each arrival corner reads its two neighbours in its **original** face. Take
`b` as `e`'s endpoint `entry_start` and `d` as `entry_end`
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9), so `a` is the
primitive's `a` and `c` is its `b`. For arrival corner `a`:

> `b_a`, the "old" partner, is `b`, the endpoint of `e` that `a` sits beside.
> `d_a`, the "new" partner, is `a`'s neighbour on the other side.

At `c` the old partner `b_c` is `d`, and `d_c` is `c`'s neighbour on the other
side from `d`. When both faces are triangles, `d_a = d` and `d_c = b`. On a
larger face the new partner is a corner that is not on `e` at all: rotating
`{1, 2}` between quads `[0, 1, 2, 3]` and `[1, 4, 5, 2]`, with `a = 5` beside
vertex 2, gives `b_a = 2` and `d_a = 4`.

On a face that visits an arrival corner twice, the **new** partner is read at the
face's first visit to it, which may not be the corner beside `e`. The old partner
is always the endpoint of `e`.
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9 (*The degenerate
check's corners*) gives the rule, examples where the choice decides the verdict,
and the inputs for which BMesh has no result. A selection of two or more edges can
reach both.

Write `step_a` for the **new** partner's direction *into* `a`, i.e. `d_a → a`
(the edge the post-rotation face brings to `a`). Define `step_c = d_c → c` the
same way at the far arrival corner `c`.

The guard runs **two checks at the arrival corners**, and rejects if *any* of
them trips:

- **(i) Per-corner orientation-preservation (the corner-flip test).**
  Evaluated **independently at each arrival corner**. At arrival corner `a`,
  form the corner's *old* orientation as the cross product
  `cross_old = dir_old × (a → b_a)` — the signed turn at `a` before the
  rotation, reading the old diagonal against the direction out of `a` toward
  its *old* partner `b_a` — and its *new* orientation as
  `cross_new = dir_new × step_a` — the signed turn at `a` after the rotation,
  reading the new diagonal against `step_a` (the post-rotation edge into `a`,
  `d_a → a`). If `cross_old · cross_new < 0` **at this corner**, that corner's
  turn **reversed sign** under the rotation: **reject.** Then repeat the
  *same* test at the far arrival corner `c` (using `dir_new`, `step_c`, and
  `c`'s old orientation `dir_old × (c → b_c)`), and reject if *it* reverses
  sign. The two corners are judged separately; a sign reversal at *either* one
  is sufficient to decline. (Note the deliberate asymmetry: the old term reads
  *out of* `a` toward the old partner, the new term reads *into* `a` from the
  new partner. This pairing is what makes the dot-product sign track the
  corner's turn reversal rather than a fixed handedness; an implementation
  must keep both conventions exactly as paired here, or the predicate
  inverts.) The danger to avoid is reading arm (i) as "compute the two
  re-split triangles' signed areas and compare them" — that is **not** the
  predicate, and it diverges from this per-corner test on exactly the
  folded-quad case (§10).

  *Informal intuition (not the rule the arm computes):* when a corner's turn
  reverses, the union has folded inside-out at that corner, so the re-split
  faces "look like" a bow-tie. But the per-corner sign test is strictly
  *finer* than any whole-face "do the two faces wind oppositely" check — see
  the bow-tie note below.

- **(ii) Thinness.** Independently of (i), reject if the angle between the new
  diagonal and the edge to the new partner is close to zero at an arrival
  corner: at `a`, the angle between `a → c` and `a → d_a`; at `c`, the angle
  between `c → a` and `c → d_c`. The threshold is a cosine above `0.999`, about
  2.56°. In the vectors above, reject if `dir_new · step_a < −0.999` or if
  `dir_new · step_c > 0.999`.

  The test is one-sided. An angle close to 180° at an arrival corner passes it,
  and so does a narrow angle at a corner the test does not read, such as the one
  at `a` between `a → c` and `a → b_a`. Example: the triangles `[b, c, d]` and
  `[a, b, d]`, the second holding the radial entry of `{b, d}`, at
  `a = (0, 0)`, `b = (0.8, −0.028)`, `c = (1, 0)`, `d = (−1, 0.04)` in one
  plane. With `use_ccw` false, the angle at `a` to `d` is 177.7°, the angle at
  `c` to `b` is 8.0°, and no turn reverses, so the edge rotates. Comparing
  `|dir_new · step_a|` with `0.999` instead would refuse it. With `use_ccw` true
  the arrival corners trade roles: the point `c` is now the corner beside
  `entry_start`. The test reads the angle at `c` to `d`, 1.1°, and at `a` to
  `b`, 2.0°. Either one refuses.

  Directions of zero length normalise to the zero vector here, so they trip
  neither arm.

Together the two arms are the **whole** of the degenerate predicate — there is
no separate "bow-tie" arm to bolt on. **Arm (i) subsumes the naive
opposite-winding / bow-tie intuition, and is strictly finer than it.** A
whole-face winding reversal (the two re-split faces winding oppositely) always
manifests as a per-corner sign flip at *some* arrival corner, so arm (i)
catches every bow-tie; but arm (i) *also* declines rotations where a single
arrival corner's turn reverses while the two faces still wind the *same* way —
cases a whole-face opposite-winding test would wrongly accept. Stating the
predicate as per-corner orientation-preservation + thinness, in 3-D direction
vectors, is what keeps it correct on the cases a planar winding test gets
wrong:

- a **concave (reflex-corner) quad**, where the rotated faces are non-zero and
  *do* wind oppositely — caught by (i), and *also* (incidentally) by a naive
  opposite-winding test;
- a **folded quad** (the two faces span a real dihedral), where one arrival
  corner's turn reverses but the two re-split faces still wind the *same* way
  — caught by (i), and **missed** by any opposite-winding / bow-tie test; this
  is the case that proves arm (i) is finer (§10); and
- a **sliver** at an arrival corner, where the new diagonal runs almost along
  the edge to that corner's new partner — caught by (ii).

The predicate is **orientation-only**; it does **not** consult triangle
quality, edge length, or the dihedral magnitude (those belong to the
*beauty* guard, §3.2, which this operator never enables). A rotation that
merely makes a face *thinner* or *more skewed* — but keeps every arrival
corner's orientation and stays clear of the thinness tolerance — is
**accepted**; the guard rejects only genuine inside-out / zero-area folds.

A parity implementation must reproduce both arms, *and* arm (i) in its true
per-corner form. Implementing only the thinness arm (ii) — the "zero-area"
shortcut — passes the convex and exactly-collinear fixtures but **diverges
from BMesh** on any quad whose rotated faces are non-zero-area yet have a
flipped arrival corner: BMesh declines such a rotation via arm (i); a
thinness-only guard wrongly commits it. Implementing arm (i) as a whole-face
*opposite-winding* test instead of the per-corner sign test passes the
*planar concave* fixture (whose faces happen to wind oppositely) but **still
diverges** on a *folded* quad whose corner flips while the faces wind the
same way. Both divergences are pinned in §10: the planar-concave case catches
the thinness-only shortcut, and the folded case catches the
opposite-winding shortcut.

---

## 4. The two sweep strategies

The operator chooses one of two iteration strategies up front, by a quick
scan of whether any two input edges flank a common face.

### 4.0 Choosing the strategy

Walk the input edges once. For each edge that is 2-manifold, look at its two
adjacent faces; mark each face as "claimed by an input edge". If a face is
ever claimed *twice* — i.e. two input edges share that face — the selection
is in the **shared-face** case and the operator uses the heap sweep (§4.2).
Otherwise (every input edge's two faces are claimed by at most that one
edge), the selection is **disjoint** and the operator uses the simple sweep
(§4.1). A single-edge selection is trivially disjoint.

The scan only inspects manifold edges' face pairs. A non-manifold or boundary
input edge contributes no face claims, and does not by itself force the
shared-face strategy. It cannot rotate as it is, but an edge with four or more
faces can come down to two during the run (§4.1).

### 4.1 The simple sweep (disjoint selection)

A rotation changes none of the faces beside another input edge that had two faces
at the scan. The operator takes a single straight pass in input-slot order:

```rust
fn rotate_edges_simple(mesh: &mut Mesh, edges: &[EdgeRef], use_ccw: bool, guards: GuardSet) {
    let mut waiting: VecDeque<EdgeRef> = edges.iter().copied().collect();
    while let Some(e) = waiting.pop_front() {
        // §3 condition 1 (manifold) folded into the eligibility check.
        if !is_rotatable(mesh, e, guards) {
            continue; // §3.1 — skip, never fail
        }
        let rotated = edge_rotate(mesh, e, use_ccw, guards);
        // Before another rotation can reuse a slot ("An input edge deleted" below).
        forget_deleted_edges(mesh, &mut waiting);
        if let Some(e_new) = rotated {
            flag_into_edges_out(mesh, e_new); // §6
        }
    }
}
```

The input order decides which storage slots the new edges and faces take, and
with them the order of `edges.out` (§6). It can also decide which edges rotate.
Each edge is tried once, against the edges present at that moment. An edge whose
target diagonal is another input edge rotates only if that edge has rotated
first, and of two edges with the same target diagonal at most one rotates.
Example: the faces `[0, 1, 2]`, `[1, 0, 3]`, `[2, 3, 4]`, `[3, 2, 5]` with
vertices 0 to 5 at `(−1, 0, 0)`, `(1, 0, 0)`, `(0, 1, 0)`, `(0, −1, 0)`,
`(0, 0, 1)`, `(0, 0, −1)`. Passed as `{0, 1}`, `{2, 3}`, only `{2, 3}` rotates.
Passed as `{2, 3}`, `{0, 1}`, both do.

**An input edge deleted before its turn.** An input edge with four or more faces
claims none in the scan, so the simple sweep can change its faces. A rotation
whose two faces both use it takes two of its faces away
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Failed join*).
With two left, the edge can rotate on its turn, or the next such rotation deletes
it. Example: faces `[0, 1, 2, 3]`, `[1, 0, 4, 6, 2, 3, 7, 5]`, `[8, 9, 2, 3]` and
`[9, 8, 10, 12, 2, 3, 13, 11]`. All four use `{2, 3}`. The first two share
`{0, 1}`, and the last two `{8, 9}`. On positions that pass the degenerate guard:

- Passed as `{2, 3}`, `{0, 1}`, `{8, 9}`, the first is skipped with its four
  faces. The other two rotate and delete it, and nothing looks at it again.
- Passed as `{0, 1}`, `{2, 3}`, `{8, 9}`, the second has two faces on its turn. If
  it rotates, it deletes `{8, 9}` before that edge's turn. If the degenerate guard
  refuses it, `{8, 9}` rotates and deletes it.
- Passed as `{0, 1}`, `{8, 9}`, `{2, 3}`, the first two delete `{2, 3}` before its
  turn.

An implementation must forget a deleted edge before its slot is reused, and go on
without it. BMesh keeps its reference and has no defined result when the edge's
turn comes. If the slot is free, it reads freed memory. In the last two orders
above it then left the mesh that skipping the edge gives. If a later rotation has
taken the slot, BMesh rotates that new edge. With the triangles `[14, 15, 16]` and
`[14, 16, 17]` and the order `{0, 1}`, `{8, 9}`, `{14, 16}`, `{2, 3}`, the third
rotation makes `{15, 17}` in the slot of `{2, 3}`, and the fourth turns it back to
`{14, 16}`.

Note the eligibility test runs **twice** per edge in the straightforward
implementation: once as the `is_rotatable` pre-check, once inside
`edge_rotate`'s own guard. This is a deliberate simplicity-over-speed
choice; an implementation may fuse them.

### 4.2 The heap sweep (shared-face selection)

When input edges share faces, the order of the rotations decides the result. The
operator takes the edges from a min-heap and lets the neighbours of each new edge
enter it again.

- **Tags.** When the sweep starts, each 2-manifold input edge is tagged with its
  position in the input. Other input edges get no tag, and the sweep then treats
  them like unselected edges. An edge loses its tag when it rotates or is deleted, and
  a new edge gets none. The exception is an edge that outlives its rotation because an
  earlier join of the run marked it
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Marks left by
  a join*). It is not tried again, but it still counts as tagged in the test of
  §4.3 until the sweep ends. The pseudocode below leaves this case out.

- **Entering the heap.** A tagged edge enters if it passes §3 condition 1. The
  exists and degenerate guards are not tested here. An edge they would refuse now
  still takes its place in the heap, and rotates from that place if an earlier
  rotation has made it eligible by the time it pops.

- **Popping.** Conditions 1 to 3 are tested when an edge pops. If one fails, the
  edge leaves the heap and keeps its tag.

- **After a rotation.** The tagged edges on the new edge's faces that are not in
  the heap enter it if they pass condition 1. These are edges that this pass did
  not seed, and edges that popped and were refused. An edge already in the heap
  keeps its key and its place. The order of entry is fixed: the new edge's faces in
  radial order from its entry, and in each face the edges of the loops after the
  one on the new edge, going forward.

- **Passes.** A pass seeds the heap in input order, then pops until it is empty.
  The *boundary* pass seeds only the region-boundary edges (§4.3). It is repeated,
  with new seeds, until a round rotates nothing. The *all-edges* pass then seeds
  every tagged edge that passes condition 1, region-boundary edges included, and is
  repeated in the same way. The sweep ends when a round of that pass rotates
  nothing, or as soon as no tagged edge is left.

```rust
fn rotate_edges_shared(mesh: &mut Mesh, edges: &[EdgeRef], use_ccw: bool, guards: GuardSet) {
    // By input position. Cleared when the edge rotates.
    let mut tagged: Vec<Option<EdgeRef>> =
        edges.iter().map(|&e| is_manifold(mesh, e).then_some(e)).collect();

    for pass in [Pass::Boundary, Pass::AllEdges] {
        loop {
            let mut heap = seed_heap(mesh, &tagged, pass);
            let rotated = drain_heap(mesh, &mut heap, &mut tagged, use_ccw, guards);
            if tagged.iter().all(Option::is_none) {
                return;
            }
            if rotated == 0 {
                break; // on to the next pass
            }
        }
    }
}

fn seed_heap(mesh: &Mesh, tagged: &[Option<EdgeRef>], pass: Pass) -> MinHeap {
    let mut heap = MinHeap::new();
    for (position, e) in tagged_edges(tagged) {
        let wanted = pass == Pass::AllEdges || is_region_boundary_edge(mesh, e, tagged); // §4.3
        if wanted && passes_shape_test(mesh, e) {
            heap.insert(seed_key(mesh, e, pass), position);
        }
    }
    heap
}

// Returns the number of rotations.
fn drain_heap(
    mesh: &mut Mesh,
    heap: &mut MinHeap,
    tagged: &mut [Option<EdgeRef>],
    use_ccw: bool,
    guards: GuardSet,
) -> usize {
    let mut rotated = 0;
    while let Some(position) = heap.pop_min() {
        // Deleted by another edge's join while it waited.
        let Some(e) = tagged[position] else { continue };
        // Tests all of §3. A refused edge stays tagged and out of the heap.
        if let Some(e_new) = edge_rotate(mesh, e, use_ccw, guards) {
            tagged[position] = None;
            clear_tags_of_deleted_edges(mesh, tagged);
            rotated += 1;
            flag_into_edges_out(mesh, e_new); // §6
            for (position, e) in tagged_edges_on_faces_of(mesh, e_new, tagged) {
                // In the order of entry given above.
                if !heap.contains(position) && passes_shape_test(mesh, e) {
                    heap.insert(-squared_length(mesh, e), position);
                }
            }
        } else {
            // A refused split deletes `e` and can delete others (§3.1).
            clear_tags_of_deleted_edges(mesh, tagged);
        }
    }
    rotated
}
```

**A tagged edge deleted by a join.** When two faces share two selected edges, the
rotation of one can delete the other
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, *Failed join*).
The selection is then in the shared-face case if the two faces are the only ones
on both edges. An edge with four or more faces can be deleted in either sweep:
§4.1 covers the simple one, and in the heap sweep such an edge has no tag and is
never tried. In both sweeps an implementation must forget a deleted edge before
its slot is reused.

- If the deleted edge has already popped and been refused, the sweep goes on
  without it. Clear its tag here too, so that the next round does not seed it.
  Example: `[3, 4, 5, 0, 1, 2]` and `[7, 0, 1, 6, 3, 2]` with `{0, 1}` and
  `{2, 3}` selected and `use_ccw` true. On the positions of the test
  `rotate_edges_selected_edge_deleted_by_another_rotation_is_dropped`, `{0, 1}`
  pops first and the degenerate guard refuses it. `{2, 3}` then rotates to
  `{4, 7}` and deletes `{0, 1}`. `edges.out` lists `{4, 7}` alone.
- If the edge is deleted by its own rotation, whose split was refused (§3.1),
  clear its tag too, and those of the tagged edges that its join deleted. BMesh
  keeps its reference to the edge and looks at it again when the next round seeds
  the heap. The slot is free then, or holds a later edge, so the result is not
  defined. Example: `[0, 1, 2, 3, 4]`, `[1, 0, 5, 3, 4, 0, 6]` and `[2, 1, 7]`,
  created in that order, with `{0, 1}` and `{1, 2}` selected and `use_ccw` false.
  On positions where `{0, 1}` passes the degenerate guard and `{1, 2}` does not
  rotate, BMesh left `[0, 5, 3, 2, 1, 6]`, `[2, 1, 7]` and the wire edge `{6, 4}`.
  Skipping the deleted edge gives the same mesh.
- If the deleted edge still waits in the heap, BMesh has no defined result. It
  keeps its reference to the deleted edge and reads freed memory when the edge
  pops, which crashes in practice. An implementation should clear the edge's tag
  and skip it when it pops. No comparison with BMesh can test that case.

**The keys.** All keys are single precision, and so is the squared length: the
three coordinate differences are squared and summed in the order x, y, z, with a
rounding after each step.

| Edge enters | Key |
|---|---|
| as a seed of the boundary pass | `1 / squared_length`, or the largest finite value if the squared length is zero |
| after a rotation, in either pass | `−squared_length` |
| as a seed of the all-edges pass | `−squared_length` |

The smallest key pops first, so in each group the longest edge does. Equal keys pop
in the order that the heap of [`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md) §5.5.3 gives
(§5). An edge that enters after a rotation has a key of zero or less, and a boundary
seed's key is positive. In the boundary pass, therefore, everything that a rotation
lets in pops before the next waiting seed. The edges reachable from the first seed
are used up before the second seed starts.

The division can make the keys of two seeds of different length equal. The shorter
seed never gets the smaller key, but on a tie the heap decides, and the shorter can
rotate first (§5). Keys tie only when the squared lengths are neighbouring
single-precision values between about 1.4143 and 2 times a power of two, and there
only for some pairs: about one pair in six over all lengths. Example: the squared
lengths `3.4999998` and `3.5` both have the key `0.2857143`. This holds for squared
lengths from 1e-37 to 8e37. In the all-edges pass, which does not divide, the longer
of two such edges pops first. Keep the reciprocal: another key that sorts the seeds
longest first gives a different result on a tie.

### 4.3 Region-boundary edges

The boundary pass seeds only **region-boundary** input edges. An input edge is a
region-boundary edge iff **at most one of its two faces** has another tagged edge
(§4.2) on it. How many that face has does not matter. Example: with all three edges
of a triangle selected and nothing else, each of the three is a region-boundary
edge, although each has two selected neighbours.

Edges that have rotated and input edges that are not 2-manifold have no tag and
do not count, except a rotated edge that is still in the mesh (§4.2, *Tags*).
The test is made again each time the boundary pass is repeated, so an interior
edge can become a region-boundary edge.

An edge with tagged neighbours on both faces is *interior* to the selection. It
enters the heap after a rotation beside it, or in the all-edges pass. A selection
can have interior edges only. Example: the rungs of a closed ring of quads, where
each rung lies between two quads of the ring and each of those quads holds another
rung.

Dissolve-faces draws the border of its selection in a similar way, by whether the
face across an edge is an input face ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §3.3).

---

## 5. The selection-sweep interaction, worked

Take the 2 by 2 grid of unit cells below, each cell split into two triangles. The
input is `{1,5}`, `{3,7}`, `{0,4}`, `{3,4}`, `{1,4}`, in that order. The result is the
same for both values of `use_ccw`.

[![Five selected edges on the grid include 3–4. Four new edges appear below, and 3–4 stays in place.](../assets/illustrations/rotate-edges-grid-light.webp)](../assets/illustrations/rotate-edges-grid-light.webp)

*Heavy strokes mark the five selected edges above and the four
new edges below. Edge 3–4 stays in place because its final
replacement, 2–6, would pass through vertex 4. The two heavy
segments 2–4 and 4–6 meet at that vertex.*

<details markdown>
<summary>Text diagram</summary>

```
     6-------7-------8
     |     / |     / |
     |   /   |   /   |       input: the diagonals {1,5}, {3,7}, {0,4}
     | /     | /     |              and the edges {3,4}, {1,4}
     3-------4-------5
     |     / |     / |
     |   /   |   /   |
     | /     | /     |
     0-------1-------2
```

</details>

| Round | Enter the heap | Pops, in order |
|---|---|---|
| boundary pass | seeds `{1,5}`, `{3,7}` | `{3,7}` rotates to `{4,6}` and lets `{3,4}` in; `{3,4}` is refused; `{1,5}` rotates to `{2,4}` and lets `{1,4}` in; `{1,4}` is refused |
| boundary pass again | seeds `{3,4}`, `{1,4}` | `{1,4}` and `{3,4}` are refused |
| all-edges pass | seeds `{0,4}`, `{3,4}`, `{1,4}` | `{0,4}` rotates to `{1,3}`; `{1,4}` rotates to `{2,3}`; `{3,4}` is refused |
| all-edges pass again | seeds `{3,4}` | `{3,4}` is refused |

- `{1,5}` and `{3,7}` have equal keys. The rule for two such seeds is below.
- `{3,4}` pops before the waiting seed `{1,5}`, though it is shorter, because it
  entered after a rotation.
- `{1,4}` is refused twice, because its target `{0,2}` runs through vertex 1. After
  `{0,4}` has rotated its target is `{2,3}`, and it rotates.
- `{1,4}` and `{3,4}` have equal keys in the all-edges pass. When `{0,4}` pops, the
  heap moves its last node, `{1,4}`, to the root, where it stays above its equal. So
  `{1,4}` rotates first. This tie decides the result: with `{3,4}` first, `{3,4}`
  would rotate to `{1,6}`.
- `{3,4}` is refused in the end because its target has become `{2,6}`, which runs
  through vertex 4.

When the input edges of a heap sweep all differ in length, by more than the rounding
of the keys (§4.2), the result depends on the selected edge set and the direction
flag, not on the order the edges were listed. Between edges with equal keys, the
order they enter the heap in decides which pops first
([`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md) §5.5.3). Seeds enter in input order, so
there the input order counts. Edges let in by a rotation enter in the order of the
walk in §4.2, whatever the input order.

Of two seeds with equal keys the one listed last pops first. Example: the triangles
`[0, 1, 2]`, `[0, 2, 3]`, `[0, 3, 4]` with vertices 0 to 4 at `(0, 0)`, `(2, 1)`,
`(1, 3)`, `(−1, 3)`, `(−2, 1)`. Passed as `{0,2}`, `{0,3}`, the new edges are `{2,4}`
and `{1,4}`. Passed as `{0,3}`, `{0,2}`, they are `{1,3}` and `{1,4}`. With three or
more, use the heap: the order is not simply the reverse of the input.

---

## 6. The `edges.out` buffer

The operator reports into `edges.out` exactly the **new edges produced by
successful rotations** — one entry per edge that actually spun. Skipped
(ineligible) edges contribute nothing. Each rotation creates a new edge and
deletes the input edge
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge
rotate"), so the reported edges are never the input edges.

The list is built when the sweep has ended, from the new edges still in the
mesh. A new edge that a later rotation of the same run deletes is not in it, and
an edge that has since taken its slot does not stand in for it. Example: faces
`[2, 3, 1, 0]`, `[2, 4, 5, 6, 3]` and `[4, 1, 0, 7, 5]` with `{0, 1}`, `{4, 5}`
and `{2, 3}` selected and `use_ccw` true. On the positions of the test
`rotate_edges_new_edge_deleted_by_later_rotation_is_not_reported`, `{0, 1}`
rotates to `{3, 7}` and `{2, 3}` to `{4, 7}`. The rotation of `{4, 5}` to
`{1, 6}` then deletes `{3, 7}`. Three edges rotated, and `edges.out` lists
`{1, 6}` and `{4, 7}`.

The edges are listed in storage order ([`../BMESH.md`](../BMESH.md) §3),
whichever sweep ran, not in the order they rotated. The slots they take are
given in [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge
rotate", *Storage slots*. Example: on a mesh with no free edge slot, the
disjoint edges `e0`, `e1`, `e2`, created and passed in that order, all rotate.
`edges.out` lists the new edge of `e1`, then that of `e2`, then that of `e0`.

---

## 7. Edge cases

- **Single eligible edge.** Reduces to one §9 single-edge rotation with the
  `{exists}` guard only (§3.2). The canonical case and the simplest A/B
  test: rotate the shared diagonal of two triangles and confirm it lands on
  the other diagonal.

- **Single boundary / wire edge.** Ineligible (§3 condition 1). No-op; the
  mesh is unchanged and `edges.out` is empty.

- **Single edge whose target diagonal already exists.** Ineligible by the
  "exists" guard (§3 condition 2). No-op.

- **`use_ccw = true` vs `false` on the same edge.** The flag picks which
  face is the join's first face (§1). On two triangles both values land the
  same diagonal, and the results differ in each output face's first loop, its
  per-face data and its stored normal inside the body
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge
  rotate", worked example). When the two faces have more than three sides, the
  values also land different diagonals.

- **Multiple disjoint eligible edges.** Each is tried once, in input order
  (§4.1). The order affects which of them rotate only when one's target diagonal
  is another input edge or two have the same target. Element counts change only in
  the cases of §2.

- **Multiple eligible edges sharing a face.** The heap sweep (§4.2). The input order matters only between edges with equal keys
  (§5). This is the operator's defining case.

- **Mixed eligible / ineligible selection.** The eligible subset rotates;
  the ineligible edges are skipped (§3.1). `edges.out` carries only the
  edges that actually spun.

- **An edge that would rotate alone but is skipped in a region.** The
  degenerate guard switches on for multi-edge selections (§3.2). A
  single-edge call on the same edge rotates (degenerate guard off); the same
  edge inside a multi-edge selection on tight/folded geometry may be
  skipped. Pinning this requires running the *same edge* both ways and
  observing the divergence — it is the sharpest test of the §3.2 dispatch.

- **A selection with no region-boundary edge**, such as the rungs of a closed ring
  of quads (§4.3). The boundary pass seeds nothing and the all-edges pass does the
  work, longest edge first.

- **An entirely ineligible selection.** Complete no-op; `edges.out` empty.

- **An edge that a neighbour's rotation makes eligible.** `{1,4}` in §5. It rotates
  from its place in the heap, or enters again if it has already popped.

---

## 8. Implementation pseudocode

The whole-of-operator outline ties §3, §4.0, §4.1, §4.2 together:

```rust
fn rotate_edges(mesh: &mut Mesh, params: RotateEdgesParams) {
    let edges: Vec<EdgeRef> = params.edges.iter().collect();
    let use_ccw = params.use_ccw;

    // §3.2 — guard set is chosen by selection size.
    let guards = if edges.len() == 1 {
        GuardSet::EXISTS
    } else {
        GuardSet::EXISTS | GuardSet::DEGENERATE
    };

    // §4.0 — pick the strategy by scanning for a shared face.
    let shared = (edges.len() > 1) && any_two_input_edges_share_a_face(mesh, &edges);

    if !shared {
        rotate_edges_simple(mesh, &edges, use_ccw, guards); // §4.1
    } else {
        rotate_edges_shared(mesh, &edges, use_ccw, guards); // §4.2
    }

    // §6 — edges.out was populated in-loop as each rotation succeeded.
}
```

The single primitive this operator stands on is the **single-edge
edge-rotate** of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9 — the
composed face join to join the two faces, SFME to re-split along the other
diagonal, with the
direction flag selecting the join's first face and the guards rejecting
exists/degenerate results. Rotate-edges adds **no new Euler operator**; its
entire contribution is:

- the §3.2 selection-size guard dispatch,
- the §4.0 disjoint-vs-shared strategy choice,
- the §4.2 heap sweep, and
- the §6 output slot.

The Euler-operator inventory is therefore exactly the single-edge
primitive's: the **composed face join**
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face
join") then **SFME** (re-split),
invoked once per successfully-rotated edge. §2 lists the cases where the element
counts change.

---

## 9. Complexity

For a selection of `k` input edges:

- **Disjoint case** (§4.1): O(`k`) rotations, each O(face size) for the
  join-and-split surgery and per-loop customdata transfer. Total O(`k · s`) for
  average face size `s`.

- **Shared-face case** (§4.2): the heap holds at most `k` entries. Each rotation
  walks the edges of the two new faces, and each heap operation is O(log `k`), so a
  round that makes `r` rotations costs O(`k · s + (k + r · s) · log k`). A pass is
  repeated while it rotates something. Few rounds are usual, but the only bound is
  the number of rotations.

The dominant constant factor, as with the other surgery operators, is the
per-loop customdata transfer the join-and-split pair performs on the two faces of
each rotation; the heap bookkeeping is dwarfed by it on faces carrying UVs /
colours.

---

## 10. Equivalence and testing

Two rotate-edges implementations are considered compatible if, for every
`(edges, use_ccw)` tuple and every input mesh, the post-operator meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Per-face customdata identity after each rotation.** The join-and-split pair
  assigns per-face / per-loop customdata to the re-split faces from the
  joined face; two implementations must follow the same single-edge-rotate
  customdata convention (the same one
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9 pins for the
  primitive). Pinning this requires per-face / per-loop customdata on the
  source faces *and* matching the rotation order between implementations on
  the shared-face path.

- **Rotation order on the shared-face path.** It follows from the keys, the heap
  and the order of entry in §4.2, which an implementation must reproduce. The
  order decides which diagonals the edges land on, and the storage slots of the
  new elements.

The canonical comparison does not read `edges.out`. Compare the buffer
separately, as an ordered list (§6).

Strong A/B cases to cover (building on
`bmesh-compat-tests/src/fixtures.rs`):

- **Single eligible edge → other diagonal.** `two_tris_shared_diagonal`,
  rotate the shared `{0,2}` diagonal; it must land on `{1,3}`. The simplest
  meaningful case; reduces to the single-edge primitive (§7). Pins the
  `{exists}`-only guard and the basic surgery.

- **`use_ccw = true` vs `false` contrast.** Two cases. On
  `two_tris_shared_diagonal` both directions land `{1,3}`; pin the
  difference in which face is the join's first face, read off each output
  face's first loop and per-face data (the worked table in
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge
  rotate"). On `two_quads_shared_edge`, rotating `{1,2}` with face 1 holding
  the edge's radial entry, `use_ccw = false` lands `{0,5}` and
  `use_ccw = true` lands `{3,4}`; pin the two different diagonals there.

- **Single ineligible edge → no-op.** A boundary edge of `quad` (radial 1)
  or a wire edge; the operator leaves the mesh unchanged and `edges.out`
  empty. Pins the §3.1 skip-don't-fail discipline.

- **Multiple disjoint eligible edges.** Two well-separated shared diagonals
  (e.g. two `two_tris_shared_diagonal` patches, or two non-adjacent
  diagonals in a larger grid) rotated in one call; pins the §4.1 simple sweep:
  counts unchanged, each edge on its other diagonal, the same topology in either
  input order. The example of §4.1 pins the opposite case, where the input order
  decides which edges rotate.

- **Multiple eligible edges sharing a face → heap sweep.** A grid where two
  selected edges flank a common face; pins the §4.2 sweep. The defining shared-face case. With edges of different lengths
  the result must not depend on the input order. Random selections on a regular
  grid, compared in storage order, test the order of equal keys, the walk, the
  region-boundary test, and that the exists and degenerate guards run when an edge
  pops.

- **Same edge eligible alone but skipped in a region.** Run the same edge as
  a single-edge selection (rotates) and as part of a multi-edge selection on
  geometry where the rotation is degenerate (skipped); pins the §3.2
  selection-size guard dispatch.

- **Concave quad → degenerate guard declines the rotation (§3.3 arm (i)).**
  A *planar* reflex-notch triangulated quad whose rotated diagonal would pass
  *outside* the polygon, flipping one re-split corner's orientation while both
  re-split faces stay non-zero-area. Selected alongside a disjoint convex quad
  (so the selection is multi-edge and the degenerate guard is *on*, §3.2), the
  concave diagonal is **skipped** and the convex diagonal rotates. This case
  distinguishes the corner-orientation predicate (§3.3) from a
  *thinness-/zero-area-only* shortcut: a zero-area-only guard would wrongly
  commit the concave rotation, because neither rotated face is degenerate by
  area. The fixture (`concave_tri_quad_with_convex_neighbour`) is engineered so
  the concave rotation is rejected by arm (i). **Note its limitation:** because
  this fixture is planar, its two re-split faces wind *oppositely*, so it does
  **not** separate arm (i) from a bow-tie / opposite-winding shortcut — a
  whole-face opposite-winding test reaches the same verdict here. The folded
  case below is what isolates that distinction.

- **Folded (non-planar) quad → arm (i) declines without a bow-tie (§3.3
  arm (i)).** The load-bearing case that pins arm (i)'s true *per-corner*
  form against a whole-face opposite-winding / bow-tie shortcut. A **folded**
  triangulated quad (its shared diagonal on a hinge, the free corner swung out
  of plane through a large dihedral) whose rotation reverses **one arrival
  corner's** old-vs-new turn — so arm (i) fires and BMesh declines — *yet whose
  two re-split faces wind the **same** way* (same-sign normals in 3-D and
  same-sign projected areas in 2-D), with all four involved faces non-zero
  area. A guard that rejected only opposite-winding / bow-tie results would
  **wrongly accept** this rotation (the faces wind the same way); a guard that
  rejected only zero-area results would **also** wrongly accept it (no face is
  degenerate by area). Only the full per-corner arm (i) declines it, as BMesh
  does. Selected alongside a disjoint convex quad to engage the multi-edge
  degenerate guard (§3.2). The fixture
  (`folded_tri_quad_with_convex_neighbour`) was tuned by sweeping the fold
  angle and checking the actual BMesh degenerate predicate numerically, landing
  deep inside the (declined ∧ same-winding) plateau so the oracle outcome is
  deterministic and stable under small perturbation. This is the case
  promised by §3.3 arm (i)'s "folded quad … missed by any opposite-winding /
  bow-tie test" bullet.

The single-eligible-edge case and the shared-face heap case together
exercise the two defining axes of rotate-edges: the single-edge primitive it
delegates to, and the heap sweep that is unique to the operator level.

---

## 11. Relationship to neighbouring operations

- **Single-edge edge-rotate**
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9) is the
  primitive rotate-edges stands on. The relationship is exactly
  operator-to-Euler-composition: rotate-edges is to single-edge-rotate what
  dissolve-faces is to the pairwise face-join — a set-driven, eligibility-
  filtered, order-managed layer over a single local primitive.

- **The dissolve family** ([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) and
  siblings) shares rotate-edges' "filter the input set, skip the ineligible,
  don't fail" discipline (§3.1). Both also tell the border of the selection from its
  interior by the faces on an edge. Rotate-edges asks how many of an edge's two faces
  hold another tagged edge (§4.3), and dissolve-faces whether both faces are input
  faces (`DISSOLVE_FACES.md` §3.3). Rotate-edges differs in that it replaces
  each edge it removes, and changes element counts only in the cases of §2.
  Dissolve removes topology.

- **Triangulate's beautify pass**
  ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md))
  improves diagonals too, but on triangle indices, before any triangle exists
  in the mesh. It never calls the single-edge primitive.
