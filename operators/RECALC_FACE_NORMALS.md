# Recalculate Face Normals

This document describes the **recalculate-face-normals** operation: BMesh's
"recalculate normals outside" tool (the editor's *Recalculate Outside* /
*Recalculate Inside* command). Given a set of input faces, it does two things:

1. **Recompute** every input face's cached normal from its current corner
   positions, so the stored normal agrees with the geometry (§3).
2. **Re-wind** faces so that, within each connected piece of the surface, every
   face is wound *consistently* with its neighbours, and the whole piece points
   **outward** — the "outside" convention (§4, §5).

The first phase is a pure derived-data refresh — exactly the per-face normal
computation of [`BMESH.md`](../BMESH.md) §11.1, applied to each named face. The
second phase is the operator's substance: a per-connected-component
**flood-fill** that decides, face by face, whether a face must be flipped to
match its neighbours, seeded by a geometric **outward test** that fixes the
orientation of the whole component (§5).

Recalculate-face-normals is the global-consistency counterpart to
[`REVERSE_FACES.md`](REVERSE_FACES.md). Reverse-faces flips exactly the faces you
name, unconditionally; recalculate-face-normals decides *which* faces to flip by
walking the surface and comparing each face to its neighbours, then performs the
flips with the same per-face winding reversal reverse-faces uses (§3.1 there).
Where reverse-faces is "flip these faces", recalc-normals is "make these faces
agree, pointing out".

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | a face element buffer | (required) | The faces to recalculate. The operator restricts its flipping to faces in this set, but it walks connectivity across *all* faces of the mesh to build components and seed the outward test (§4.2). Typically the whole mesh, or a whole connected component. |

The operator emits **no output slot**: the named faces are re-wound in place and
their cached normals refreshed; there is no new geometry to report.

The operator carries the same two framework type-flags as reverse-faces
([`REVERSE_FACES.md`](REVERSE_FACES.md) §1):

- **Normal recomputation.** The operator is tagged so the framework brings
  derived normals (notably averaged vertex normals) back into agreement after it
  runs. Within the operator each face whose winding is flipped also has its
  cached normal refreshed inline (§3.1).
- **Multires consistency.** The operator disturbs multires (`CD_MDISPS`) loop
  data when it flips a face, so the framework's multires-consistency machinery
  runs around it — the same partner handling reverse-faces has. A consumer with
  no multires model can ignore it.

### 1.1 The `inside` variant

The BMOP itself computes only the **outside** orientation. The user-facing
*Recalculate Inside* command is a thin composition, not a separate operator and
not a slot on this one:

```
recalc_inside(faces) = recalc_outside(faces); reverse_faces(faces)
```

That is: run recalculate-face-normals to make the component consistent and
outward, then run [`reverse_faces`](REVERSE_FACES.md) over the same faces to flip
the whole component to point inward. Because the result of the outside pass is
already globally consistent, flipping every face once more keeps it consistent —
just inverted. A loopmesh `recalc_face_normals(faces, inside: bool)` therefore
runs the outside algorithm of §5 and, when `inside` is set, follows it with a
reverse-faces sweep of the same set (§5.4).

---

## 2. Two surfaces of "normal"

It is worth separating two things the operator touches, because only one of them
is observable in a topology-only comparison:

- The **cached face normal** (`f->no`) — a derived `Vec3` recomputed from corner
  positions. Phase A (§3) refreshes it for every input face. This is *derived*
  data; on its own it does not change which vertices a face contains.
- The **winding** — the cyclic order in which a face's corners are traversed
  (its loop cycle). Phase B (§4) reverses the winding of the faces it decides are
  oriented the wrong way. Reversing a winding inverts the implied normal too, so
  after a flip the cached normal and the winding agree.

A face that is already wound consistently with its component is **not flipped** —
its winding is untouched and only its cached normal is refreshed (which, for an
already-correct face, leaves the normal at the value the recompute produces). So
the operator's *topological* effect is exactly the set of winding reversals it
decides on; everything else is derived-data refresh. See §7 for why this makes
the canonical-form coverage choice load-bearing.

---

## 3. Phase A — recompute each face's normal

Before any consistency decision can be made, every face needs a *valid* cached
normal, because the outward seed test (§5.1) reads `f->no`. Phase A computes each
input face's normal from its corner positions by the recipe of
[`BMESH.md`](../BMESH.md) §11.1 for its number of corners (a cross product for a
triangle or a quad, Newell's method above that), including the all-zero fallback
(§11.1.4 there) for degenerate faces. The face area that weighs the centroid of
§5.1 is another sum, given in §11.1.3 there.

This phase is independent of winding decisions: it gives each face *a* normal
consistent with its *current* winding. Whether that winding is the one the
operator will keep is decided in Phase B. A face the operator later flips (§4.1)
has its normal inverted again at that point, so the final cached normal always
agrees with the final winding.

### 3.1 Flipping a face

When Phase B decides a face is wound the wrong way, it flips it with the same
per-face winding reversal reverse-faces performs
([`REVERSE_FACES.md`](REVERSE_FACES.md) §3.1): reverse the loop cycle (swap
`next`/`prev`, reassign each loop's edge to its predecessor's, relink the radial
cycles of the affected edges) and negate the cached normal. No element is created
or killed; per-loop customdata stays attached to its loop (§3.1 there). The only
change is the winding of the flipped faces and the normals that follow.

---

## 4. Phase B — consistency flood-fill, component by component

The heart of the operator. The faces are partitioned into **connected
components**, each component is given a reference orientation that points its
outermost face outward, and that orientation is propagated across the component
so every face agrees with its neighbours.

### 4.1 The propagation rule across a shared edge

Two faces that share an edge are wound **consistently** (manifold-consistent)
when they traverse that shared edge in **opposite** directions — the
half-edge/radial-cycle notion of "same side out". Concretely, walk face *A*'s
loop cycle to the loop `l` sitting on the shared edge; its radial neighbour
`l_other` (the other face *B*'s loop on the same edge) is the consistent case
when `l` and `l_other` start at **different** vertices, i.e. the edge is
traversed head-to-tail one way by *A* and the other way by *B*.

The flood carries a boolean **flip state** per face — "does this face need to be
reversed relative to the component's reference?". Crossing a manifold edge from a
face with flip state `s` to an unvisited neighbour:

```
neighbour_flip = s  XOR  (l.vert == l_other.vert)
```

- If the two loops start at **different** verts (`l.vert != l_other.vert`) the
  faces are already consistently wound across the edge, so the neighbour inherits
  the *same* flip state `s`.
- If they start at the **same** vert (`l.vert == l_other.vert`) the two faces
  are wound *inconsistently* across the edge (both traverse it the same way), so
  the neighbour must be flipped relative to the parent — its flip state is the
  negation of `s`.

This is the only topological rule in the flood. It needs nothing but the radial
cycle: the shared edge's two loops, and which vertex each starts at.

### 4.2 What counts as "connected" — manifold edges only

The flood propagates **only across manifold edges** — edges with exactly two
incident faces (radial count 2). Three classes of edge stop it:

- **Boundary edges** (radial count 1): one incident face. There is no neighbour
  to propagate to. A face reachable only across boundary edges is its own island
  within the component as far as orientation propagation is concerned (but the
  component still groups it, see below).
- **Non-manifold edges** (radial count ≥ 3): three or more incident faces. There
  is no unambiguous "the other face" to flip relative to — the radial cycle has
  more than two loops — so the flood does **not** cross such an edge. The faces
  meeting at a non-manifold edge are left in whatever relative orientation they
  had; the operator makes no attempt to choose a consistent winding across a
  non-manifold join (it cannot, in general).
- **Wire edges** (radial count 0): no incident face at all; irrelevant to a
  face-orientation flood.

Component grouping itself is by manifold-edge adjacency: two faces are in the
same component when a path of manifold edges links them. (A face joined to the
rest only by non-manifold or boundary edges forms its own singleton component.)
Each component is processed independently: it gets its own outward seed (§5.1)
and its own flood. The input `faces` set restricts *which* faces are eligible to
be flipped, but the connectivity and seed computation consider the faces present
in each component (§5.3).

### 4.3 Worked propagation

Two quads sharing edge `{1, 2}`, the second wound the wrong way:

[![Both quads use the shared edge from 1 to 2. After the flip, A still runs from 1 to 2 and B runs from 2 to 1.](../assets/illustrations/recalc-shared-edge-light.webp)](../assets/illustrations/recalc-shared-edge-light.webp)

*Each inset dot starts a face’s use of edge 1–2. Follow the solid arrow
from the dot and the faint arrows around the rest of that face.
Both uses start at 1. The flood keeps the seed face A unchanged and
reverses B. A still goes from 1 to 2 while B now goes from 2 to 1.*

<details markdown>
<summary>Text diagram</summary>

```
   face A: 0 -> 1 -> 2 -> 3      (shared edge 1->2 ... A traverses 1 then 2)
   face B: 1 -> 2 -> 5 -> 4      (shared edge 1->2 ... B traverses 1 then 2)

   On edge {1,2}: A's loop starts at vert 1 going to 2;
                  B's loop also starts at vert 1 going to 2.
                  -> l.vert == l_other.vert  (both start at 1)
                  -> B is INCONSISTENT with A; flip B.

   After the flood flips B to (1 -> 4 -> 5 -> 2):
   face A: 0 -> 1 -> 2 -> 3      A traverses 1->2
   face B: 1 -> 4 -> 5 -> 2      B traverses 2->1  (opposite direction)
                  -> now consistent; both normals point the same way.
```

</details>

A consistently-wound pair (B already `1 -> 4 -> 5 -> 2`) hits the
`l.vert != l_other.vert` branch, inherits A's flip state unchanged, and is left
alone.

---

## 5. The outward seed — choosing the reference orientation

The flood (§4.1) only makes a component *internally consistent*; it does not, by
itself, decide whether the consistent orientation points **out** or **in**. That
choice is made once per component by an explicit geometric test that flips the
whole component if its seed face points the wrong way.

### 5.1 The extreme-vertex test

A naive test — "does the seed face's normal point away from the component
centroid?" — fails on shapes with sharp spikes, where a face on a thin
protrusion can point back toward the centroid even though the surface is wound
outward. BMesh uses a more robust **outermost-vertex** test:

1. **Component centroid.** For each face take its edge-length-weighted centre
   (each corner weighted by the summed length of its two incident edges, see
   [`BMESH_API.md`](../BMESH_API.md) `BM_face_calc_center_median_weighted`) and
   its area. With `n` faces in the component:

   ```
   centroid = sum(area_i * centre_i) / (n * sum(area_i))
   ```

   In `f32`, `1/n` is computed once. Each face adds `centre_i * ((1/n) * area_i)`,
   in the order step 2 visits the faces, and the finished sum is multiplied by the
   reciprocal `1 / sum(area_i)`. The areas add up in the same order. `area_i` is the
   sum of [`BMESH.md`](../BMESH.md) §11.1.3 that takes the closing pair last. The
   test below reads the centroid, so its rounding can decide a tie.

   The extra factor `1/n` is part of BMesh's result. For a one-face component it
   vanishes. For larger components it pulls the point toward the origin, so the
   "centroid" is not translation-invariant and can sit well outside the
   component. A 2×2 grid of unit quads spanning `(0,0)`–`(2,2)` gets
   `(0.25, 0.25, 0)`, not `(1, 1, 0)`. If the total area is zero the centroid is the
   origin.

2. **Find the outermost loop.** Visit the component's faces in the order the
   partition collected them (start at the lowest-index face not yet grouped,
   then pop faces from a depth-first stack; when a face is popped, its unseen
   manifold neighbours are pushed as its loops are walked from its first loop,
   §4.2). Within each face, visit its loops from its first loop. For each loop with vertex `v`:
   - `d` = squared distance from the centroid to `v`. Consider the loop only if
     `d` is at least the best distance so far. The best distance starts at the
     float epsilon, so a vertex at the centroid never wins.
   - `u` = unit direction from the centroid to `v`. Take the unit edge directions
     from `v` to the next and to the previous loop's vertex; skip the loop if
     either edge is degenerate.
   - **Edge score** = the larger of `u · next_dir` and `u · prev_dir`, signed.
     Continue only if `d` is strictly greater than the best, or the edge score is
     at least the best edge score.
   - **Corner normal** = the unit cross product `next_dir × prev_dir`, negated if
     it disagrees with the face normal; skip the loop if it is degenerate.
     **Corner score** = `|u · corner_normal|`.
   - The loop becomes the best if `d` is strictly greater, or its edge score is
     strictly greater, or its corner score is strictly greater than the best's.
     Equal scores keep the earlier loop.

3. **Decide the flip.** At the winning loop, compute `u · corner_normal` (signed).
   If it is **strictly negative**, the outermost corner points toward the
   centroid, so the seed face is oriented inward and is marked to flip. Zero or
   positive leaves the seed as it is.

   **Planar components.** Let every corner lie in the plane `n̂ · x = d` and let
   the component have `n` faces. Every face centre lies in the plane, so the
   step-1 centroid sits at `n̂ · c = d / n`, and the outermost corner lies
   `d · (n − 1) / n` from it along `n̂`. The corner normal is `±n̂`. So:

   - **More than one face, plane not through the origin (`d ≠ 0`).** The test is
     decided by the side of the origin the plane lies on. The component ends
     with its normals pointing **away from the origin side of its plane**,
     whatever winding the seed started with. A 2×2 grid of quads in the plane
     `z = 1` ends facing `+z`; the same grid in `z = −1` ends facing `−z`.
   - **Plane through the origin (`d = 0`).** The dot product is zero, the seed is
     not flipped, and the component takes the seed face's current winding. The
     zero is exact when every out-of-plane coordinate is exactly zero, such as a
     grid in `z = 0`.
   - **One face.** The `d · (n − 1) / n` offset vanishes, so the dot product is
     zero up to rounding. The face keeps its winding when the zero is exact
     (plane through the origin, out-of-plane coordinates exactly zero).

   Wherever the dot product lands within rounding of zero without being exactly
   zero, its sign comes from arithmetic order and is not a rule.

The outermost vertex is, by construction, on the convex-hull-ish silhouette of
the component, so the ray from the centroid through it leaves the surface there —
which makes "does the corner face away from the centroid?" a reliable proxy for
"does the surface point outward?", even across spikes (the spike's own faces are
never the furthest from the centroid in the relevant direction).

### 5.2 Seeding the flood from the winning face

The face owning the winning loop becomes the component's **seed**. Its flip state
is initialised from the §5.1 decision: `true` (flip) if the outermost corner
pointed inward, `false` otherwise. The flood (§4.1) then spreads that flip state
across the component, so every face's flip state is determined relative to the
seed — and because the seed's flip state already encodes "make the surface point
out", the whole consistent component ends up outward.

### 5.3 Applying the flips, restricted to the input set

After the flood assigns a flip state to every face in the component, the operator
flips (§3.1) exactly the faces that are **both** marked-to-flip **and** in the
input `faces` set. Faces outside the input set are used for connectivity and
seeding but never re-wound — so naming a sub-region recalculates that region's
orientation using the surrounding geometry as context without disturbing
faces you did not name.

When the input set is the whole mesh (the common case), this restriction is
vacuous: every flip the flood decided on is applied.

### 5.4 The `inside` post-pass

For `recalc_inside` (§1.1), after the outside pass has made the component
consistent and outward, a [`reverse_faces`](REVERSE_FACES.md) sweep over the same
input set flips every named face once more. The component stays consistent
(flipping all of it preserves relative orientation, §4 there) and now points
inward. This is a strict post-composition; the outside algorithm itself is
unchanged. This reverse-faces sweep runs with `flip_multires` left at its default
(recalculate-face-normals surfaces no multires control of its own), so the
multires (`CD_MDISPS`) reversal the flag would request is not applied here.

---

## 6. Algorithm, end to end

```rust
fn recalc_face_normals(mesh: &mut Mesh, faces: &FaceSet, inside: bool) {
    // Phase A: refresh every input face's cached normal from corner positions
    // (BMESH.md §11.1). Needed so the §5.1 seed test reads valid normals.
    for f in faces {
        mesh.face_normal_update(f);
    }

    // Partition ALL faces into components connected by manifold edges (§4.2).
    let components = mesh.face_components_via_manifold_edges();

    for component in components {
        // Skip components that contain no input face — nothing to flip there.
        if !component.iter().any(|f| faces.contains(f)) {
            continue;
        }

        // §5.1: outermost-vertex outward test -> (seed_face, seed_is_flipped).
        let (seed, seed_flip) = outward_seed(mesh, &component);

        // §4.1: flood the flip state across manifold edges from the seed.
        let mut flip_state: Map<Face, bool> = Map::new();
        let mut stack = vec![seed];
        flip_state.insert(seed, seed_flip);
        while let Some(f) = stack.pop() {
            let s = flip_state[&f];
            for l in mesh.face_loops(f) {
                let l_other = mesh.radial_next(l);
                if l_other != l && mesh.edge_is_manifold(l.edge) {
                    let other = l_other.face;
                    if !flip_state.contains_key(&other) {
                        let inconsistent = l.vert == l_other.vert;
                        flip_state.insert(other, s ^ inconsistent);
                        stack.push(other);
                    }
                }
            }
        }

        // §5.3: flip faces that are both marked AND in the input set.
        for (f, do_flip) in flip_state {
            if do_flip && faces.contains(&f) {
                flip_face(mesh, f); // REVERSE_FACES.md §3.1 + normal negate
            }
        }
    }

    // §5.4: the `inside` variant is recalc-outside then reverse-all.
    if inside {
        reverse_faces(mesh, faces, /*flip_multires=*/ false);
    }

    recompute_affected_normals(mesh, faces); // framework: refresh vertex normals
}
```

The operator introduces **no Euler operator of its own**: every flip is the loop
reverse of [`REVERSE_FACES.md`](REVERSE_FACES.md) §3.1. Its substance is the
component partition, the §5.1 seed test, and the §4.1 flood.

### 6.1 Determinism and order

- **Component order** does not affect the result — components are independent.
- **Flood order within a component** does not affect *which* faces end up
  flipped: the flip state of a face is a pure function of the parity of
  inconsistent-edge crossings on the path from the seed, and in a manifold patch
  every path between two faces crosses the same parity of inconsistent edges, so
  the assigned flip state is path-independent. (This is why the flood is correct
  as a simple BFS/DFS with no conflict resolution: a well-formed manifold patch
  has a consistent global orientation, so the flood can never reach a face by two
  paths that disagree.)
- The **seed choice** is geometric (§5.1) and deterministic up to exact ties; ties
  are broken by the §5.1 secondary keys. Two implementations that compute the
  same centroid and the same per-loop dot products select the same seed and flip
  the same faces.

---

## 7. Equivalence and testing

Two recalculate-face-normals implementations are compatible if, for every input
face set and `inside` value, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** with the **same winding** on
every face. The observable contract:

- **Topology / counts** — unchanged. Same verts, edges, loops, faces; each face
  still contains exactly its original corner vertices. The operator's whole
  topological effect is the set of winding reversals it decides on.
- **Winding / normals** — every face in a recalculated component ends up wound
  consistently with its neighbours and (for `inside = false`) pointing outward;
  for `inside = true`, consistently inward. This is the headline property.
- **Customdata** — unchanged in value; per-loop layers stay attached to their
  loops through any flip (§3.1).

### 7.1 Canonical-form coverage note — normals are the whole point

Recalculate-face-normals only ever **reverses windings** (§2). As with
[`REVERSE_FACES.md`](REVERSE_FACES.md) §6.1, a winding reversal is **invisible to
a topology-only canonical form**, which normalises each face's vertex ring up to
rotation *and reflection*. A scaffold that compares only topology pins **nothing**
about the operator — an implementation that re-winds correctly and one that does
nothing produce topologically identical results.

To pin the operator meaningfully the canonical form **must capture face normals**
(use the `from_*_with_normals` snapshot). And, exactly as in reverse-faces §6.1,
the normal capture reduces each normal **up to sign**, so the flip is observable
only **relative to** something the canonical form holds steady:

- On a **closed, orientable surface** (e.g. a cube), recalc-outside makes *all*
  faces point outward. Comparing a mesh that started with **one inverted face**
  against the same all-outward reference works because the *relative* orientation
  between the formerly-inverted face and its (un-inverted) neighbours is what the
  normals capture pins — after recalc they agree; before, they disagreed. The
  signal is the disagreement-becomes-agreement across shared edges, not any
  single face's absolute normal.
- On an **open** patch (two quads, one wound the wrong way), recalc makes the two
  faces agree across the shared edge. The normal capture sees the two faces go
  from disagreeing to agreeing.

Because both axes are relative, a scaffold should compare the **whole**
recalculated mesh's normal-capturing canonical form, where the mix of flipped and
un-flipped faces makes the relative orientation observable — not a single
isolated face (whose absolute normal is invisible up to sign).

### 7.2 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`:

- **Closed surface with one inverted face (headline).** A cube with exactly one
  face wound inward (`cube_one_face_inverted`). Recalc-outside must flip that one
  face back so the whole cube is outward; the normal-capturing canonical form
  pins the corrected relative orientation against the five already-correct faces.
- **Open inconsistent pair.** Two quads sharing an edge, the second wound the
  wrong way (`two_quads_shared_edge_noncontiguous`). Recalc makes them agree
  across the shared edge; pinned with normals.
- **Already-consistent no-op (contrast).** A consistently-wound cube (`cube`) or
  consistent quad pair (`two_quads_shared_edge`): recalc-outside changes nothing
  observable (the winding is already correct and outward). This contrast confirms
  the headline signal comes from the *correction*, not from any unconditional
  re-winding.
- **`inside` variant.** Run recalc with `inside = true` on a consistent closed
  surface: every face flips to point inward, staying consistent. Compared with
  normals against the outside result, the whole-surface flip is observable
  relative to a fixed reference only by also recalculating an outside copy and
  confirming the two are uniformly opposite — or, more directly, by pinning that
  `inside` of an already-outward cube equals reverse-faces-all of that cube.
- **Non-manifold edge blocks propagation.** A mesh with a radial-3 edge: the
  flood does not cross the non-manifold edge (§4.2), so faces on the far side of
  it are not re-oriented relative to the near side. Pins that recalc leaves
  non-manifold joins alone rather than forcing an (impossible) consistent winding
  across them.

---

## 8. Edge cases

- **Already-consistent, already-outward mesh.** No face is flipped — a
  topological no-op. Cached normals are refreshed to the same values. The
  operator is idempotent on such a mesh.
- **Closed vs open surface.** The algorithm is identical; the only difference is
  which edges are manifold. A closed orientable surface has every edge manifold,
  so the flood reaches every face from one seed. An open patch has boundary edges
  that simply don't propagate (there is no neighbour) — the flood still covers the
  patch via its interior manifold edges.
- **Multiple connected components.** Each is seeded and flooded independently
  (§4.2); a scene of several disjoint closed shells each gets its own outward
  orientation.
- **Non-manifold edge.** The flood stops at it (§4.2). The faces on either side
  are oriented within their own manifold patch but not forced to agree across the
  non-manifold join — there is no consistent winding to choose across ≥ 3 faces.
- **Boundary / wire edges.** Boundary edges don't propagate (one face); wire edges
  carry no face. Neither participates in the flood. A face attached to the rest
  only by boundary edges is its own component and is seeded on its own.
- **Isolated single face.** Forms a one-face component whose centroid is the
  face's weighted centre. For a planar face the outward test is zero up to
  rounding; §5.1 step 3 says when it keeps its winding.
- **Degenerate (zero-area) face.** Its normal is the all-zero fallback
  ([`BMESH.md`](../BMESH.md) §11.1.4); it contributes zero area to the centroid
  and a zero corner normal to the seed test, so it neither drags the centroid nor
  wins the outermost-loop comparison (whose distances must exceed an epsilon).
  Flipping it (if the flood marks it) leaves its normal at zero.
- **Empty input.** No faces named — a no-op.
- **`inside` on a mesh whose outside is ambiguous.** The `inside` pass is just
  reverse-all of the outside result (§5.4); whatever orientation outside picks,
  inside is its exact opposite.

---

## 9. Relationship to neighbouring operators

- **reverse-faces** ([`REVERSE_FACES.md`](REVERSE_FACES.md)) is the unconditional
  sibling: it flips exactly the faces you name. Recalculate-face-normals *uses*
  reverse-faces' per-face winding flip (§3.1) as its surgery primitive, but
  drives it from a global consistency walk (§4) plus an outward seed test (§5)
  rather than an explicit input set. The `inside` variant (§1.1, §5.4) is
  literally recalc-outside composed with a reverse-faces sweep.

- **face-normal computation** ([`BMESH.md`](../BMESH.md) §11.1) is Phase A:
  recalc-normals refreshes each face's cached normal with exactly that
  computation before deciding any flips, and again (via the inline negate) on each
  face it flips.

- **The connected-component flood** is the same manifold-edge component walk that
  several tools reuse to partition a mesh into orientable patches; here it carries
  a one-bit flip-parity payload (§4.1) rather than just a component label.
