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
whose edges don't share faces, one for selections that do), and the
re-evaluation that happens when rotating one edge changes whether a
neighbour can rotate. The per-edge surgery is *exactly* the single-edge
edge-rotate of `RADIAL_EDGE_STRUCTURE.md` §9; this guide does not
re-derive it. Read that section first — everything below assumes the
single-edge `edge_rotate(e, ccw)` primitive and its direction/guard
contract.

The driving use is the editor's "Edge → Rotate Edge CW / CCW" tool: select
a strip or fan of edges and spin them all in one direction. Because the
operator rotates a *region* of edges that may share faces, the order in
which it spins them matters for the final topology — spinning edge A first
can change which diagonal edge B would land on, or even make B ineligible.
The operator's ordering rules (§4) are what make its result deterministic
and "even" rather than dependent on the arbitrary order the edges happen to
arrive in the input slot.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The input ("selected") edges. Each is a candidate to rotate; ineligible ones are skipped (§3). |
| `use_ccw` | bool | `false` | Direction, passed unchanged as the `ccw` flag of the single-edge primitive ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge rotate", *Direction*). It picks which of the edge's two faces is the join's first face, and that face decides the outputs' first loops, their per-face data and the stored normal they carry inside the body ([`../BMESH.md`](../BMESH.md) §11.3). On two triangles both values connect the same two apexes. On larger faces they connect different corner pairs. |

The operator emits one output buffer:

- `edges.out` — the set of edges that resulted from a **successful**
  rotation. Each successful rotation kills the input edge and creates a new
  edge across the other diagonal (the primitive "dissolves then re-creates"
  — [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9), so the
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

For a **set** of edges, the operator applies this surgery once per eligible
edge. The interesting structure is *between* the rotations:

- **Disjoint case** (no two input edges share a face). Every rotation is
  independent — rotating one edge cannot change the faces flanking another,
  so eligibility is fixed up front and the order is irrelevant to the
  result. The operator takes a single straight pass (§4.1).

- **Shared-face case** (two or more input edges flank the same face).
  Rotating one edge re-shapes a face that another input edge also borders,
  so a later edge's eligibility — and which diagonal it would rotate onto —
  depends on whether its neighbour rotated first. The operator orders the
  rotations to make the result deterministic and "even" (§4.2), and
  re-evaluates an edge that was previously ineligible after each of its
  neighbours rotates.

The element-count delta of a *single* successful rotation is **zero across
the board**: `0 V, 0 E, 0 F`. The edge is killed and one new edge is
created (net `0 E`); the two faces are re-split (net `0 F`); no vertex is
touched. So a rotate-edges call over `k` successfully-rotated edges leaves
`V`, `E`, `F` all unchanged — only *incidence* changes (which corners each
edge joins, which corners each face has). This is why the parity comparison
is purely a topological-isomorphism check
([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)): the meshes have the same
counts; what must match is *which diagonals* the edges ended up on.

---

## 3. Eligibility

Before (and during) the sweep, each candidate edge is tested for
**rotatability**. An edge is eligible iff all of:

1. **It is 2-manifold** — its radial cycle has exactly two faces. A
   boundary edge (radial 1), a wire edge (radial 0), or a non-manifold edge
   (radial ≥ 3) cannot be rotated: there is no well-defined "other
   diagonal" of a quad that doesn't exist. Ineligible edges of this kind
   are silently skipped.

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

The eligibility test is cheap and is run **repeatedly** in the shared-face
case: an edge that fails today (because a neighbouring face has not yet been
reshaped) may pass tomorrow (after the neighbour rotates), so the operator
re-tests it rather than discarding it permanently (§4.2).

### 3.1 What "ineligible" does — skip, never fail

An ineligible edge is **skipped**, not an error. The operator does not
abort, does not roll back, does not report the skip. It simply moves on to
the next candidate. A selection that is *entirely* ineligible (e.g. all
boundary edges) is a complete no-op: the mesh is unchanged and `edges.out`
is empty. This is the same "filter, don't fail" discipline the connect-verts
and dissolve families use ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §8,
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.3): the operator does the
eligible subset and leaves the rest alone.

### 3.2 The check-flag set is chosen by selection size

The operator picks the guard set (§3 conditions 2 and 3) based on whether
the selection is a single edge:

- **Single-edge selection** (`edges.len() == 1`). Guard set = `{exists}`.
  The degenerate guard is *off*. Rationale: the caller named exactly one
  edge; the operator honours it unless the rotation would literally
  duplicate an edge. A single rotation cannot interact with another input
  edge, so there is no "evenness" concern that the degenerate guard would
  protect.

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
guard (skip a rotation that worsens triangle quality) and the **splice**
guard (merge onto a coincident edge instead of declining) — are **never
enabled** by this operator, at either selection size. The guard set is
exactly `{exists}` or `{exists, degenerate}` and nothing else; beauty and
splice belong to other callers of the primitive (the triangulate beautify
pass uses the beauty heuristic — §11) and to the `use_merge` option this
operator does not expose (§1).

### 3.3 The degenerate predicate — the corner-orientation test

The "degenerate" guard of §3 condition 3 is a single geometric test applied
to the **candidate post-rotation edge** before it is committed. It answers
one question: *would re-chording the union quad onto the other diagonal turn
either re-split face inside-out (or paper-thin)?* If so, the rotation is
declined. The test is fully local — it reads only the four corners of the
union quad — and it is **3-D**, not a 2-D signed-area test, so it stays
correct on a folded (non-planar) quad where projecting to a plane would lose
the sign.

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
- `dir_new` = direction along the *new* diagonal, the candidate edge `{a, c}`.

Each arrival corner reads two leaving corners — and they are *different*
leaving corners for the old and new orientation. The two leaving corners are
just the two endpoints of the rotated edge `e`, namely `b` and `d`; what is
fixed per arrival corner is *which* of them each arm uses. For arrival
corner `a`:

> Let `b_a` be the leaving corner that sits in `a`'s **original** face beside
> the loop the primitive entered from (`a`'s "old" partner), and let `d_a` be
> the **other** endpoint of `e` (`a`'s "new" partner) — the corner the
> *post-rotation* face leaves at `a`.

For the two-triangle union `(a, b, c, d)` of §2 these are simply the two
`e`-endpoints `b` and `d`, with the §9 direction/ccw contract
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9) fixing which
endpoint plays `b_a` (old) and which plays `d_a` (new). That contract — not
the geometry — is what removes all ambiguity on a non-symmetric or
n-gon-flanked union: it pins, per arrival corner, the original face and the
loop traversal, hence which endpoint is the old partner and which is the new.
Write `step_a` for the **new** partner's direction *into* `a`, i.e. `d_a → a`
(the edge the post-rotation face brings to `a`). Define `b_c`, `d_c`, and
`step_c = d_c → c` symmetrically at the far arrival corner `c`.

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

- **(ii) Thinness (the collinear / grazing zero-area sliver check).**
  Independently of (i), reject if the new diagonal would lie almost *along*
  the post-rotation edge `step_a` (`step_c`) the new face brings to an arrival
  corner, so that corner collapses to a near-straight sliver of vanishing
  area. The sanctioned realization is the **two-sided** collinearity test:
  reject at an arrival corner when `|dir_new · step_a| ≥ 0.999` (and
  symmetrically `|dir_new · step_c| ≥ 0.999` at the far corner) — i.e. the new
  diagonal is nearly collinear with the post-rotation edge *in either
  direction*. A practical tolerance is a direction-cosine magnitude of about
  `0.999` (roughly 2.5° of separation either side of straight).

  Use the **absolute value**, not a one-sided `≈ +1` clause. A near-collinear
  sliver can present at *either* polarity, depending on which corner of the
  rotated edge is the grazing vertex: when the new diagonal points the *same*
  way as `step` the corner grazes at ~0° (`dir_new · step ≈ +1`), and when it
  points the *opposite* way it grazes at ~180° (`dir_new · step ≈ −1`). The
  ~180° case is real, not hypothetical — a zero-area re-split triangle whose
  collinear vertex is an *original* edge endpoint (rather than the new partner)
  presents precisely as a ~180° sliver. A literal one-sided `≈ +1` clause
  catches only the ~0° polarity and silently passes the ~180° one, leaving a
  genuine zero-area triangle un-rejected. Taking the magnitude subsumes both
  polarities in a single comparison and catches every collinear sliver.

  The exact tolerance — and the choice to fold both polarities into one
  absolute-value test — is **not parity-observable**. Only arm (i)'s
  corner-flip verdict is pinned against BMesh (§10); arm (ii) governs only the
  near-collinear sliver band, which sits below the canonical-form position
  quantum ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)) and so cannot
  distinguish the two forms. The two-sided form is therefore a sound
  *conservative* realization: it declines slightly *more* near-collinear
  slivers than a one-sided clause would, never *fewer*, and only ever on
  sub-2.5° slivers — so it stays inside BMesh's behaviour on every
  parity-observable case while rejecting the degenerate results the one-sided
  form misses. (Arm (ii)'s "zero-area sliver" nickname names only *this* arm —
  it is **not** a claim that the whole degenerate predicate reduces to a
  zero-area test; arm (i) does the orientation work and is what bites on the
  non-zero-area folds.) This is the arm that catches the *collinear / grazing*
  zero-area results, at either polarity.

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
- a **collinear / grazing zero-area** result, where the new diagonal grazes
  an edge — caught by (ii).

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

The scan only inspects manifold edges' face pairs; a non-manifold or
boundary input edge contributes no face claims (it cannot rotate anyway) and
does not by itself force the shared-face strategy.

### 4.1 The simple sweep (disjoint selection)

When no two input edges share a face, the rotations are mutually
independent, so the operator takes a single straight pass in input-slot
order:

```rust
fn rotate_edges_simple(mesh: &mut Mesh, edges: &[EdgeRef], use_ccw: bool, guards: GuardSet) {
    for &e in edges {
        // §3 condition 1 (manifold) folded into the eligibility check.
        if !is_rotatable(mesh, e, guards) {
            continue; // §3.1 — skip, never fail
        }
        if let Some(e_new) = edge_rotate(mesh, e, use_ccw, guards) {
            flag_into_edges_out(mesh, e_new); // §6
        }
    }
}
```

The order is irrelevant to the *result* here — because the rotations don't
interact, any permutation of the input yields the same final mesh. The
order only affects the (set-valued, order-insensitive) `edges.out`
enumeration, which is not observable for parity (§6).

Note the eligibility test runs **twice** per edge in the straightforward
implementation: once as the `is_rotatable` pre-check, once inside
`edge_rotate`'s own guard. This is a deliberate simplicity-over-speed
choice; an implementation may fuse them.

### 4.2 The heap sweep (shared-face selection)

When input edges share faces, order matters, and a naive input-order pass
would produce lopsided topology — rotations would start from wherever the
input happened to list first and "meet in the middle" with an uneven seam.
The operator instead uses a **priority-ordered sweep with re-evaluation**.

The sweep has these ingredients:

- **A per-edge index/validity tag.** Each input edge is tagged with its
  position in the input array if it is manifold, or with an "invalid"
  sentinel if not. The tag does double duty: it identifies the edge's slot
  in the heap bookkeeping, and (set to the sentinel) marks an edge as "done
  / freed / not a candidate". After an edge rotates, its tag is set to the
  sentinel so it is never revisited (the rotation freed the old edge; the
  new edge is a different element).

- **A cost function** that orders edges independently of input order.
  The cost is derived purely from geometry — the operator uses **negative
  squared edge length**, so that *longer* edges are processed first (the
  min-heap pops the most-negative cost). Any order-independent key would do;
  squared length is just cheap and stable. The point is that the sweep order
  is a function of the *mesh*, not of the arbitrary input ordering — that is
  what makes the result deterministic across callers that select the same
  edges in different orders.

- **A two-phase pass structure: boundaries first, then all.** The sweep
  runs in passes. The first pass considers only **region-boundary edges**
  (defined in §4.3); the second pass considers all remaining eligible edges.
  Each pass drains its own heap to empty before the next begins. The reason:
  starting the spin at the boundary of the selected region and working
  inward produces a clean, even result, whereas starting from an interior
  edge can produce a seam where two inward-spreading fronts collide. If a
  pass rotates nothing (everything in it was ineligible), the operator
  advances to the next pass; when both passes are exhausted, the sweep ends.

- **Re-evaluation on neighbour rotation.** This is the crux. When an edge
  `e` rotates successfully, the operator looks at every edge bordering the
  *new* edge's two faces (typically a handful). Any such neighbour that is
  an input edge, is not already in the heap, and has not already rotated
  (sentinel tag) is **re-tested**; if it now passes the eligibility check it
  is inserted into the heap. This re-admits two kinds of edge with one test:
  an edge that *failed* its earlier eligibility check (now enabled by the
  neighbour's rotation — its second chance), and an edge that was eligible
  but had been *drained from a previous pass's heap without rotating* (e.g.
  popped, re-checked, and skipped) and so is no longer tracked. An edge
  already in the heap, or already rotated, is left alone.

A sketch of the heap sweep:

```rust
fn rotate_edges_shared(mesh: &mut Mesh, edges: &[EdgeRef], use_ccw: bool, guards: GuardSet) {
    tag_manifold_edges_with_index_else_invalid(mesh, edges);

    let mut rotated_total = 0;
    let mut pass = Pass::Boundary;
    while pass != Pass::Done && rotated_total != edges.len() {
        let mut heap = MinHeap::new();

        // Seed the heap with the eligible candidates for this pass.
        for &e in edges {
            if is_freed(mesh, e) || in_heap(mesh, e) {
                continue;
            }
            let mut ok = is_manifold_tagged(mesh, e) && is_rotatable(mesh, e, guards);
            if ok && pass == Pass::Boundary {
                ok = is_region_boundary_edge(mesh, e, edges); // §4.3
            }
            if ok {
                let cost = rotate_cost(mesh, e); // boundary pass remaps cost — see below
                heap_insert(&mut heap, mesh, e, cost);
            }
        }

        if heap.is_empty() {
            pass = pass.next();
            continue;
        }

        let rotated_before = rotated_total;
        while let Some(e_best) = heap.pop_min() {
            clear_heap_slot(mesh, e_best);
            // Re-check at pop time — a previous rotation may have changed e_best.
            if !is_rotatable(mesh, e_best, guards) {
                continue;
            }
            if let Some(e_new) = edge_rotate(mesh, e_best, use_ccw, guards) {
                flag_into_edges_out(mesh, e_new);          // §6
                mark_freed(mesh, e_best);                  // never revisit
                rotated_total += 1;

                // Re-evaluate neighbours of the *new* edge's faces.
                for e_nb in edges_bordering_faces_of(mesh, e_new) {
                    if is_manifold_tagged(mesh, e_nb)
                        && !in_heap(mesh, e_nb)
                        && !is_freed(mesh, e_nb)
                        && is_rotatable(mesh, e_nb, guards)
                    {
                        heap_insert(&mut heap, mesh, e_nb, rotate_cost(mesh, e_nb));
                    }
                }
            }
        }

        if rotated_total == rotated_before {
            pass = pass.next(); // this pass did nothing — advance
        }
    }
}
```

**The boundary-pass cost remap, and the exact pop order it produces.**
The boundary pass must produce a *specific*, reproducible pop order, because
§5's claim — that the result is a function of the edge set, not of input
order — rests on it, and the shared-face A/B rows can only match BMesh if
both sides pop in the same sequence. The remap is the mechanism; the pop
order is the contract. State the contract directly, as two invariants a
parity implementation must satisfy:

1. **Boundary seeds pop longest-first.** Among the boundary-pass seeds
   (the region-boundary edges of §4.3), the seed with the greatest squared
   length pops first; ties break by any stable order-independent key (the
   raw cost already supplies one — squared length is the same on both
   sides). This anchors each run at the longest available boundary edge.

2. **A seeded run drains completely before the next seed pops.** Once a
   boundary seed pops and rotates, every edge admitted by the
   re-evaluation step (§4.2, "Re-evaluation on neighbour rotation") —
   i.e. every just-enabled edge bordering the new faces — must pop *ahead*
   of any still-unpopped boundary seed, and recursively so for the edges
   *those* rotations enable. The connected run reachable inward from the
   anchor is fully exhausted before a different boundary seed begins a new
   run.

The remap is simply the arithmetic that makes a single comparison key
enforce both invariants at once: boundary seeds are keyed so they sort
longest-first relative to each other, while every re-evaluation-inserted
interior edge is keyed (with the raw negative-squared-length cost) so it
sorts *ahead* of every not-yet-popped boundary seed. Concretely, it
suffices for the boundary seeds' keys to all sort *after* every possible
interior-edge key — any monotone remap of squared length into a band that
lies entirely on the far side of the raw-cost band achieves this; the
sign-flip-and-offset described in earlier drafts is one such band. The
choice of band does not change the pop order, so it is not
parity-observable; the two invariants above *are*, and a parity
implementation must reproduce them exactly.

Without invariant 2 the sweep could start several boundary runs at once and
produce the uneven "meet in the middle" seam the two-phase structure exists
to avoid; without invariant 1 the anchor edge would be nondeterministic and
the runs would not match BMesh's.

### 4.3 Region-boundary edges

The first pass restricts itself to **region-boundary** input edges. An input
edge is a region-boundary edge iff **at most one** of the edges flanking its
two faces is *also an input edge*. Equivalently: walk the loop cycles of the
edge's two faces; count how many of the *other* edges of those faces are in
the input set; the edge is a region boundary iff that count is `≤ 1`.

The intuition: an input edge surrounded on multiple sides by other input
edges is *interior* to the selected region; an input edge with at most one
selected neighbour is on the region's *edge*. Spinning from the boundary
inward is what gives the even result. The second pass picks up everything
the first pass didn't reach (true interior edges in a region with no
boundary, e.g. a closed loop of selected edges).

This region-boundary test counts **input-set membership among the
face-flanking edges**, exactly analogous to dissolve-faces' crossability
predicate counting input-set membership on the radial cycle
([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §3.3) — both operators define
"interior vs boundary of the selection" by counting selected neighbours, not
by absolute mesh topology.

---

## 5. The selection-sweep interaction, worked

The shared-face re-evaluation (§4.2) is subtle enough to deserve a concrete
walk-through. Consider two input edges that flank a common face. The shape
is the `tri_quads_shared_interior_edge` fixture: two unit quads side by
side, each split into two triangles, sharing the vertical edge `m = {1,4}`.

```
   Two triangulated quads. Selection is { m, r } where:
     m = {1,4}  -- the shared vertical edge (left diagonal of the right
                   quad's perimeter); borders triangle [0,1,4] on the
                   left and the right quad's face f_R = [1,5,4].
     r = {1,5}  -- the right quad's triangulation diagonal; borders
                   triangle [1,2,5] and f_R = [1,5,4].
   Both m and r border f_R = [1,5,4], so the selection is shared-face.

     3---------4---------5
     |       / |       / |
     |     /   |     /   |
     |   /     m   /  r  |       m = {1,4}   r = {1,5}
     | /       | /       |       both border f_R = [1,5,4]
     0---------1---------2

   Left quad diagonal {0,4}; right quad diagonal r = {1,5}.
```

Suppose, on this geometry, rotating `m` first would leave `r` ineligible
(the rotation reshapes `f_R` so that `r`'s would-be target diagonal now
coincides with an existing edge — the "exists" guard fires on `r`). And
rotating `r` first reshapes `f_R` such that `m` *becomes* eligible where it
was borderline before.

- **Naive input-order pass** (the wrong approach): if the input lists `m`
  before `r`, the pass rotates `m`, then finds `r` ineligible and skips it.
  Result: only `m` rotated. If the input lists `r` before `m`, it rotates
  `r`, then `m`. Result: both rotated. **The outcome depends on input
  order** — not acceptable.

- **The heap sweep** (§4.2): both `m` and `r` are scored by geometry-derived
  cost, independent of input order. The cost is the negative squared edge
  length, so the longer edge pops first; here `r = {1,5}` (length √2) is
  longer than `m = {1,4}` (length 1), so `r` pops first. The sweep rotates
  `r`, then re-evaluates the edges bordering `r`'s new faces — which includes
  `m`. `m`, previously borderline, now passes the eligibility re-test and is
  inserted into the heap. The sweep pops `m` and rotates it. **Result: both
  rotated, regardless of input order.**

The re-evaluation step is what recovers the edges that a single forward
pass would have permanently skipped. The cost ordering is what makes the
choice of *which* edge anchors the run deterministic. Together they give the
operator its defining property: **the result is a function of the selected
edge set and the direction flag, not of the order the edges were listed.**

A parity implementation that skips the re-evaluation will under-rotate
(leaving edges that should have spun); one that uses input order instead of
the geometry cost will produce input-order-dependent results that diverge
from BMesh on any selection where the rotations interact.

---

## 6. The `edges.out` buffer

The operator reports into `edges.out` exactly the **new edges produced by
successful rotations** — one entry per edge that actually spun. Skipped
(ineligible) edges contribute nothing. Because each rotation kills the input
edge and creates a fresh one
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "this works
by dissolving the edge then re-creating it"), the reported edges are never
the input edges — the input edge handles are dangling after their rotation.

For A/B comparison `edges.out` is a **set**, not an ordered list: two
implementations may flag the same edges in different orders (the simple
sweep flags in input order; the heap sweep flags in heap-pop order). The
canonical topology comparison ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md))
does not consult `edges.out` at all — it compares the resulting mesh — so the
buffer's ordering is not an observable difference for parity. The buffer
matters only to callers that consume the slot directly (e.g. the editor's
selection-flush, which re-selects the rotated edges).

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

- **Multiple disjoint eligible edges.** Each rotates independently (§4.1).
  Order-independent result; element counts unchanged; each edge on its other
  diagonal.

- **Multiple eligible edges sharing a face.** The heap sweep (§4.2) with
  re-evaluation. The result is order-independent (§5). This is the operator's
  defining case.

- **Mixed eligible / ineligible selection.** The eligible subset rotates;
  the ineligible edges are skipped (§3.1). `edges.out` carries only the
  edges that actually spun.

- **An edge that would rotate alone but is skipped in a region.** The
  degenerate guard switches on for multi-edge selections (§3.2). A
  single-edge call on the same edge rotates (degenerate guard off); the same
  edge inside a multi-edge selection on tight/folded geometry may be
  skipped. Pinning this requires running the *same edge* both ways and
  observing the divergence — it is the sharpest test of the §3.2 dispatch.

- **A closed loop of selected edges (no region boundary).** Every input edge
  is interior (§4.3 count > 1 for all), so the boundary pass seeds nothing
  and the all-edges pass does the work. The result is even because the cost
  ordering still anchors the run deterministically.

- **An entirely ineligible selection.** Complete no-op; `edges.out` empty.

- **Re-rotation interplay (an edge whose neighbour's rotation enables it).**
  The §5 worked case. The re-evaluation step inserts the newly-enabled edge
  into the heap; without it the edge stays skipped. This is the case that
  distinguishes a faithful heap-sweep implementation from a single-pass one.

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
- the §4.2 priority sweep with re-evaluation, and
- the §6 output slot.

The Euler-operator inventory is therefore exactly the single-edge
primitive's: the **composed face join**
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Face
join") then **SFME** (re-split),
invoked once per successfully-rotated edge. No vertex is created or killed;
no face count changes.

---

## 9. Complexity

For a selection of `k` input edges:

- **Disjoint case** (§4.1): O(`k`) rotations, each O(face size) for the
  join-and-split surgery and per-loop customdata transfer. Total O(`k · s`) for
  average face size `s`.

- **Shared-face case** (§4.2): the heap holds at most `k` entries; each
  rotation triggers a constant-bounded re-evaluation of the handful of edges
  bordering the two new faces. Heap operations are O(log `k`); the
  re-evaluation per rotation is O(local face degree). Across two passes the
  total is O(`k · (log k + s)`). The two-phase structure does not change the
  asymptotic class — each edge is rotated at most once and re-evaluated a
  bounded number of times.

The dominant constant factor, as with the other surgery operators, is the
per-loop customdata transfer the join-and-split pair performs on the two faces of
each rotation; the heap bookkeeping is dwarfed by it on faces carrying UVs /
colours.

---

## 10. Equivalence and testing

Two rotate-edges implementations are considered compatible if, for every
`(edges, use_ccw)` tuple and every input mesh, the post-operator meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **`edges.out` enumeration order.** Reported as a set (§6); the canonical
  comparison ignores the buffer and compares the resulting mesh topology, so
  its ordering is not observable for parity.

- **Per-face customdata identity after each rotation.** The join-and-split pair
  assigns per-face / per-loop customdata to the re-split faces from the
  joined face; two implementations must follow the same single-edge-rotate
  customdata convention (the same one
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9 pins for the
  primitive). Pinning this requires per-face / per-loop customdata on the
  source faces *and* matching the rotation order between implementations on
  the shared-face path.

- **Rotation order on the shared-face path.** The heap sweep's order (§4.2)
  is a function of geometry-derived cost, not input order, and it is pinned
  concretely: both implementations must reproduce the two boundary-pass
  invariants of §4.2 — **(1)** boundary seeds pop longest-first by squared
  length, and **(2)** a seeded run drains completely (all re-evaluation-
  enabled inward edges) before the next boundary seed pops. The cost key is
  negative squared length (an order-independent geometric key); the exact
  remap *band* the boundary pass uses to enforce invariant 2 is **not**
  parity-observable (any band on the far side of the raw-cost range yields
  the same pop order), but the two invariants themselves **are** — they
  determine which diagonals the interacting edges land on. The *resulting
  topology* is what the canonical comparison checks; reproducing the two
  invariants is the means to it.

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
  diagonals in a larger grid) rotated in one call; pins the §4.1 simple
  sweep — counts unchanged, each edge on its other diagonal,
  order-independent.

- **Multiple eligible edges sharing a face → heap sweep.** A grid where two
  selected edges flank a common face; pins the §4.2 sweep and the §5
  re-evaluation. The defining shared-face case — the result must be
  order-independent.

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
delegates to, and the priority-sweep-with-re-evaluation that is unique to the
operator level.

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
  don't fail" discipline (§3.1) and its "count selected neighbours to
  classify boundary vs interior" predicate (§4.3 / `DISSOLVE_FACES.md`
  §3.3). Rotate-edges differs in that it is **count-preserving** — it changes
  incidence, not element counts — whereas dissolve *removes* topology.

- **Triangulate's beautify pass**
  ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md))
  also rotates edges (each recorded beautify swap is a single-edge rotation),
  but it is driven by a *geometric* quality heuristic over a freshly
  triangulated face, not by a user selection. Triangulate replays its swaps
  via the single-edge primitive directly; it does not use the rotate-edges
  operator's set-handling layer. The two share the primitive, not the
  selection logic.
