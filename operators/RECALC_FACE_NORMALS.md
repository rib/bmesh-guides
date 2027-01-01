# Recalculate Face Normals

This document describes the **recalculate-face-normals** operation: BMesh's
"recalculate normals outside" tool (the editor's *Recalculate Outside* /
*Recalculate Inside* command). Given a set of input faces, it re-winds them so
that within each connected piece of the surface every face agrees with its
neighbours and the piece points **outward**.

For each piece, a geometric **outward test** picks a seed face and says whether to
flip it (§5). A **flood** from the seed marks every face that has to be flipped to
agree with it (§4). The marked input faces are then flipped.

The operator does not recompute any normal before it decides. The outward test
reads the stored face normals as the caller left them, so a stale one can turn a
whole piece inward (§3).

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
| `faces` | a face element buffer | (required) | The faces to recalculate. The operator restricts its flipping to faces in this set, but it walks connectivity across *all* faces of the mesh to build components and seed the outward test (§4.2). Typically the whole mesh, or a whole connected component. A face listed twice counts once here, but not in the `inside` variant (§5.5). |

The operator emits **no output slot**: the named faces are re-wound in place and
there is no new geometry to report.

The operator carries the same two framework type-flags as reverse-faces
([`REVERSE_FACES.md`](REVERSE_FACES.md) §1):

- **Normal recomputation.** When the operator returns, every face normal in the
  mesh and then every vertex normal is recomputed, for named and unnamed elements
  alike ([`BMESH.md`](../BMESH.md) §11.2). Nothing is recomputed on entry. §3 says
  what happens when another operator runs this one.
- **Multires consistency.** The tag itself changes nothing. Each flip remaps the
  multires (`CD_MDISPS`) grids of the face's loops (§3.1). A consumer with no
  multires model can ignore both.

### 1.1 The `inside` variant

The BMOP itself computes only the **outside** orientation. The user-facing
*Recalculate Inside* command is a thin composition, not a separate operator and
not a slot on this one:

```
recalc_inside(faces) = recalc_outside(faces); reverse_faces(faces, flip_multires = true)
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

The operator touches two things:

- The **stored face normal**, a derived `Vec3`. The outward test reads it (§3), and
  the refresh on return replaces it.
- The **winding**, the cyclic order in which a face's corners are traversed
  (its loop cycle). The operator reverses the winding of the faces it finds
  oriented the wrong way, and negates their stored normals with it.

A face that already agrees with its component keeps its winding. The operator's
topological effect is exactly the set of faces it flips. §7.1 says how a test
sees that set.

---

## 3. The stored normals

The outward test (§5.1) reads the stored normal of the face that owns the corner it
looks at. It uses the normal for one thing: if the corner's own normal and the
stored face normal have a negative dot product, the corner's normal is negated.
Only the sign of that dot product counts.

The normals are read as they are on entry, and no step brings them up to date first:

- **Stale.** If the stored normal at the deciding corner points the other way from
  the face's current corners, the answer is reversed and the whole component ends
  up inward. Take a cube wound outward whose deciding face stores the negated
  normal: all six faces are flipped. The same stale normal on a face whose corners
  do not decide changes nothing.
- **Zero or `NaN`.** The dot product is not negative, so the corner's normal is
  never negated. This matters where the corner turns against its face, as the far
  corners of a self-crossing quad can: with the quad's current normal the corner's
  normal is negated, and with a zero one it is not.
- **Faces outside the input.** Their stored normals are read in the same way,
  because the test looks at the whole component (§5.3).

A caller that has moved vertices must refresh the face normals before the call to
get an outward result.

On return every face and vertex normal in the mesh is recomputed
([`BMESH.md`](../BMESH.md) §11.2), which also covers components with no input face.
That refresh belongs to the outermost operator. When another operator runs this
one, nothing is refreshed until the outer one returns, and until then a flipped
face stores its old normal negated (§3.1). The two operators that do so,
[holes-fill](HOLES_FILL.md) (§6.3 there) and [edge-net fill](EDGENET_FILL.md)
(§6.2 there), compute the normals of the caps they pass to it just before they
run it.

### 3.1 Flipping a face

A face that has to be turned is flipped with the same per-face winding reversal
that reverse-faces performs ([`REVERSE_FACES.md`](REVERSE_FACES.md) §3.1): reverse
the loop cycle (swap
`next`/`prev`, reassign each loop's edge to its predecessor's, relink the radial
cycles of the affected edges) and negate the stored normal. No element is created
or killed, and per-loop customdata stays attached to its loop (§3.1 there). Multires
grids, where the mesh has them, are remapped as with `flip_multires` set (§3.3
there).

---

## 4. The consistency flood, component by component

The faces are partitioned into **connected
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
  to propagate to.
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

Testing whether a face's normal points away from the centroid fails on shapes with
sharp spikes, where a face on a thin protrusion can point back toward the centroid
although the surface is wound outward. BMesh tests the corner farthest from the
centroid. Every step below is in `f32` and follows the conditions of
[`BMESH.md`](../BMESH.md) §11.1: no fused multiply-add, `dot` summed in the order
`x`, `y`, `z`, and `cross` as written there. The two edge directions and the corner
normal are normalised by §11.1.4 there, and the length tested against `ε` is the one
that routine returns. `u` is the offset from the centroid multiplied by
`1 / sqrt(d)`.

1. **Component centroid.** For each face take its edge-length-weighted centre
   ([`BMESH_API.md`](../BMESH_API.md) `BM_face_calc_center_median_weighted`) and its
   area. With `n` faces in the component:

   ```
   centroid = sum(area_i * centre_i) / (n * sum(area_i))
   ```

   The rounding of this sum can decide a tie below, so the arithmetic is part of
   the result:

   - **Face centre.** From the first loop, add `position * weight`, where `weight`
     is the length of the edge that leaves the corner plus the length of the one
     that enters it. Multiply the sum by the reciprocal of the total weight. A
     total of zero is not divided by.
   - **Area.** `area_i` is the sum of [`BMESH.md`](../BMESH.md) §11.1.3 that takes
     the closing pair last.
   - **Centroid.** Compute `1/n` once. Each face adds `centre_i * ((1/n) * area_i)`,
     in the order step 2 visits the faces. Multiply the finished sum by the
     reciprocal `1 / sum(area_i)`. The areas add up in the same order.

   The extra factor `1/n` is part of BMesh's result. For a one-face component it
   vanishes. For larger components it pulls the point toward the origin, so the
   "centroid" is not translation-invariant and can sit well outside the
   component. A 2×2 grid of unit quads spanning `(0,0)`–`(2,2)` gets
   `(0.25, 0.25, 0)`, not `(1, 1, 0)`. If the total area is zero the centroid is the
   origin.

2. **Find the outermost loop.** Visit the component's faces in the order the
   partition collected them: start at the lowest-index face not yet grouped,
   then pop faces from a stack. When a face is popped it joins the component, and its
   manifold neighbours (§4.2) not yet marked are marked and pushed as its loops are
   walked from its first loop. The start face is marked when it is pushed. The last
   face pushed comes next. Within each face, visit its loops from its first loop.

   Loops are ranked by distance, then by edge score, then by corner score. The
   limit `ε` is `2^-23`, about `1.1920929e-7`, in all three places. For each loop
   with vertex `v`:

   - **Distance.** `d` is the squared distance from the centroid to `v`. Skip the
     loop unless `d` is at least the best so far. The best starts at `ε`, and a loop
     with `d` exactly `ε` is still considered.
   - **Edges.** `u` is the unit direction from the centroid to `v`. Take the unit
     directions from `v` to the next and to the previous loop's vertex. Skip the
     loop unless both edges are longer than `ε`. An edge of exactly `ε` is too short.
   - **Edge score.** The larger of `u · next_dir` and `u · prev_dir`, signed.
     Continue only if `d` is greater than the best, or the edge score is at least
     the best edge score.
   - **Corner normal.** Take the cross product `next_dir × prev_dir` of the two unit
     directions. Its length is the sine of the corner's angle. Skip the loop unless
     that length is greater than `ε`, which leaves out a spike whose two edges fold
     back onto each other, and a straight corner. Normalise it, and negate it if its
     dot product with the stored face normal is negative (§3).
   - **Corner score.** `|u · corner_normal|`.
   - The loop becomes the best if `d` is greater, or its edge score is greater, or
     its corner score is greater than the best's. A loop that equals the best at all
     three stages does not replace it, so the first one visited wins. Two equal
     loops can look in opposite directions, and then the storage order of the faces
     or the first loop of a face decides how the component ends up.

   A skipped loop leaves the best unchanged, its distance included. The next
   nearer corner then decides.

   **No loop qualifies.** The component's first face in the partition order is the
   seed and is not flipped. This happens to:

   - **A very small component.** No corner counts within `sqrt(ε)`, about `3.45e-4`,
     of the centroid. A cube around the origin with sides of `3.98e-4` keeps an
     inward winding, and one with sides of `4e-4` is turned outward. The distance is
     from the centroid of step 1, which the factor `1/n` pulls toward the origin.
     The smaller cube is therefore turned outward when it is moved to `(1, 0.5, 0.25)`.
   - **A component whose corners are all degenerate**, such as a lone triangle with
     its corners on a coordinate axis.
   - **A component whose centroid is `NaN`.** No distance compares as greater or
     equal. A `NaN` or infinite coordinate makes the centroid `NaN`. So does a face
     whose area overflows, which happens once twice the area passes about `1.84e19`,
     and a face with an edge longer than that. An inward cube around the origin with
     sides of `3.0e9` is turned outward, and one with sides of `3.1e9` is not.

   Larger finite coordinates on faces of small area can leave the centroid finite or
   infinite and make `d` infinite. The scores are then zero if the centroid is
   finite and `NaN` if it is infinite. The first loop visited that has an infinite
   `d` and passes the two length tests wins, and its face is the seed, unflipped.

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
     whatever winding the seed started with, if a loop qualifies and the seed's
     stored normal is current. A 2×2 grid of quads in the plane `z = 1` ends facing
     `+z`; the same grid in `z = −1` ends facing `−z`.
   - **Plane through the origin (`d = 0`).** The dot product is zero, the seed is
     not flipped, and the component takes the seed face's current winding. The
     zero is exact when every out-of-plane coordinate is exactly zero, such as a
     grid in `z = 0`.
   - **One face with an area.** The `d · (n − 1) / n` offset vanishes, so the dot
     product is zero up to rounding. The face keeps its winding when the zero is
     exact (plane through the origin, out-of-plane coordinates exactly zero).
   - **No area.** The centroid is the origin, and the offset is `d` however many
     faces there are. The self-crossing quad `(0,0)`, `(1,1)`, `(1,0)`, `(0,1)` alone
     is flipped in `z = 1` and kept in `z = −1`. Its stored normal is zero, so
     nothing negates its corner normals.

   Where the dot product is zero but for rounding, its sign comes from the order of
   the arithmetic in steps 1 and 2.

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
input `faces` set. The order of the flips does not show in the result. Faces
outside the input set are used for connectivity and seeding but never re-wound —
so naming a sub-region recalculates that region's orientation using the
surrounding geometry as context without disturbing faces you did not name.

When the input set is the whole mesh (the common case), this restriction is
vacuous: every flip the flood decided on is applied.

### 5.4 The `inside` post-pass

For `recalc_inside` (§1.1), after the outside pass has made the component
consistent and outward, a [`reverse_faces`](REVERSE_FACES.md) sweep over the same
input set flips every named face once more. If each face is listed once, the
component stays consistent (flipping all of it preserves relative orientation, §4
there) and now points inward. The outside pass is unchanged, and reads the stored normals as §3 says.

*Recalculate Inside* runs this sweep with `flip_multires` **set**, not at its default
of `false`. The flips of the outside pass remap multires grids too (§3.1), so a face
that both passes flip has its grids remapped twice.

### 5.5 A face listed more than once

The two passes treat a repeat differently:

- **The outside pass ignores it.** The pass only asks whether a face is in the input (§5.3), so
  a marked face is flipped once however often it is listed.
- **The `inside` sweep flips the face once for each copy**
  ([`REVERSE_FACES.md`](REVERSE_FACES.md) §5.1). A face listed twice is left as the outside pass
  wound it, and points outward among neighbours that point inward. A face listed three times
  ends up inward like the rest.

Take an outward cube with every face listed and one of them twice. `inside` turns the other five
inward and leaves that one. If that face starts inward instead, the outside pass turns it
outward, the sweep flips it twice, and it again ends up outward. The place of the copies in the
list does not matter.

The refresh on return computes normals from the final windings. At the corners of the cube's odd
face, the vertex normals average two inward faces and an outward one.

**Who can pass one.** Not the editor's tool, which fills the slot from selection flags, nor a
script that passes a list. A script that passes an element sequence can, and so can a direct caller
([`REVERSE_FACES.md`](REVERSE_FACES.md) §5.1).
A script composes `inside` from the two operators itself. Only the repeats in the list it gives to
`reverse_faces` have an effect.

---

## 6. Algorithm, end to end

```rust
fn recalc_face_normals(mesh: &mut Mesh, faces: &[Face], inside: bool) {
    // No normal is refreshed here: §5.1 reads them as they are stored (§3).

    // Partition ALL faces into components connected by manifold edges (§4.2).
    let components = mesh.face_components_via_manifold_edges();

    for component in components {
        // Skip components that contain no input face — nothing to flip there.
        if !component.iter().any(|f| faces.contains(f)) {
            continue;
        }

        // §5.1: outermost-vertex outward test -> (seed_face, seed_is_flipped).
        // With no qualifying loop the first face is the seed, unflipped.
        let (seed, seed_flip) = outward_seed(mesh, &component)
            .unwrap_or((component[0], false));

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

    // §5.4: the `inside` variant is recalc-outside then reverse-all, once for each
    // entry of `faces`, repeats included (§5.5).
    if inside {
        reverse_faces(mesh, faces, /*flip_multires=*/ true);
    }

    // The outermost operator refreshes every face and vertex normal (§3).
    mesh.normals_update_if_outermost();
}
```

The operator introduces **no Euler operator of its own**: every flip is the loop
reverse of [`REVERSE_FACES.md`](REVERSE_FACES.md) §3.1. Its substance is the
component partition, the §5.1 seed test, and the §4.1 flood.

### 6.1 Determinism and order

- **Component order** does not affect the result — components are independent.
- **Flood order on a two-sided component** does not affect which faces are flipped.
  Every path from the seed to a face crosses the same parity of inconsistent edges,
  so the face gets the same flip state whichever path reaches it first.
- **Flood order on a one-sided component**, such as a strip with half a twist,
  decides the result. Two paths to a face can disagree, and the face keeps the state
  of the one that reaches it first. No winding agrees across every edge, and the
  flood's order says where the disagreement is left. The order is that of §6: a
  stack, each face's loops from its first loop, and a face marked when it is pushed.
  Moving the first loop of the faces can therefore change which ones are flipped.
- **The seed** depends on the stored normals (§3) and, between equal loops, on the
  order of the faces and of their loops (§5.1). Implementations that follow the
  arithmetic of §5.1 select the same seed.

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
  for `inside = true`, consistently inward if each face is listed once (§5.5). This is the headline property.
- **Customdata** — unchanged in value; per-loop layers stay attached to their
  loops through any flip (§3.1).

### 7.1 What the comparison sees

Recalculate-face-normals only reverses windings (§2), so a comparison has to keep
the direction of each face's loop cycle. The default one does. Every constructor of
`CanonicalMesh` from a live mesh uses `WindingMode::Sensitive`, which reduces a face
up to rotation and never up to reflection. The `from_*_with_normals` constructors
also capture the face normals and compare them signed.

- **One isolated face** is enough to see a flip. The triangle `0 → 1 → 2` and its
  reverse `0 → 2 → 1` are different cycles, and with normals captured their normals
  are opposite.
- **On a closed surface** the comparison tells outward from inward, and not only
  whether the faces agree with each other.

The normals add little here. They are derived from the winding and the
positions, and a harness that refreshes them on both sides before it compares them
cannot see whether the operator did.

`WindingMode::UpToReflection` is the explicit other mode, which a mesh reaches through
`up_to_reflection()`. It reduces each cycle up to rotation and reflection, and each
normal up to sign. A flipped face then equals the original, and an implementation
that flips nothing passes.

Neither mode sees which loop is a face's first, or the order in which faces are
stored. Both are inputs of §5.1 and §6.1, so a test of equal corners or of a one-sided
surface compares the two meshes slot by slot.

### 7.2 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`:

- **Closed surface with one inverted face (headline).** A cube with exactly one
  face wound inward (`cube_one_face_inverted`). Recalc-outside must flip that one
  face back so the whole cube is outward.
- **Open inconsistent pair.** Two quads sharing an edge, the second wound the
  wrong way (`two_quads_shared_edge_noncontiguous`). Recalc makes them agree
  across the shared edge.
- **Already-consistent no-op (contrast).** A consistently-wound cube (`cube`) or
  consistent quad pair (`two_quads_shared_edge`): recalc-outside changes nothing
  observable (the winding is already correct and outward). This contrast confirms
  the headline signal comes from the *correction*, not from any unconditional
  re-winding.
- **`inside` variant.** Run recalc with `inside = true` on a closed surface: every
  face ends up pointing inward. On an outward cube the result equals reverse-faces
  over all its faces.
- **Non-manifold edge blocks propagation.** A mesh with a radial-3 edge: the
  flood does not cross the non-manifold edge (§4.2), so faces on the far side of
  it are not re-oriented relative to the near side. Pins that recalc leaves
  non-manifold joins alone rather than forcing an (impossible) consistent winding
  across them.
- **Stale normals.** Negate the stored normal of each face of a cube in turn, and
  name all faces. One of the six turns the whole cube inward.
- **Limits.** Two flat faces folded over each other, where the farthest corner is on
  one and the next on the other. The result changes when the side at the farthest
  corner goes from `ε` to the next `f32` above it.

---

## 8. Edge cases

- **Already-consistent, already-outward mesh.** No face is flipped if the stored
  normals are current. A stale normal at the outermost corner turns the whole
  component inward (§3).
- **Stale normals outside the input.** They are refreshed on return like all others
  (§3).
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
- **Isolated single face.** Forms a one-face component. If the face has an area, its
  centroid is the face's weighted centre, and for a planar face the outward test is
  zero up to rounding. Without an area the centroid is the origin. §5.1 step 3 says
  when each keeps its winding. A face within about `3.45e-4` of its centroid always
  keeps it.
- **Zero-area face.** It adds nothing to either sum of §5.1 step 1, but it counts in
  `n`, so it still moves the centroid toward the origin. Its stored normal is the
  all-zero fallback ([`BMESH.md`](../BMESH.md) §11.1.4) once refreshed, and flipping
  it leaves that at zero. With its corners on a line, its loops are skipped unless
  rounding opens a corner by more than `ε`. A quad that crosses itself can have zero
  area and ordinary corners. They take part in the ranking, can win it, and are not
  negated if the stored normal is zero (§3). Where every face has zero area, the
  centroid is the origin.
- **Very small component, degenerate corners, non-finite coordinates.** §5.1 step 2
  says which loops still count, and what happens when none does.
- **One-sided surface.** The flood's order decides (§6.1).
- **Empty input.** No face is flipped. The refresh on return still runs (§3).
- **`inside` on a mesh whose outside is ambiguous.** The `inside` pass is just
  reverse-all of the outside result (§5.4); whatever orientation outside picks,
  inside is its exact opposite if each face is listed once.
- **A face listed more than once.** No effect on the outside pass. With `inside`, an even
  number of copies leaves the face outward (§5.5).

---

## 9. Relationship to neighbouring operators

- **reverse-faces** ([`REVERSE_FACES.md`](REVERSE_FACES.md)) is the unconditional
  sibling: it flips exactly the faces you name. Recalculate-face-normals *uses*
  reverse-faces' per-face winding flip (§3.1) as its surgery primitive, but
  drives it from a global consistency walk (§4) plus an outward seed test (§5)
  rather than an explicit input set. The `inside` variant (§1.1, §5.4) is
  literally recalc-outside composed with a reverse-faces sweep.

- **face-normal computation** ([`BMESH.md`](../BMESH.md) §11.1) is what the caller
  has to have run on moved faces before this operator, and what the refresh on return
  uses (§3).

- **The connected-component flood** is the same manifold-edge component walk that
  several tools reuse to partition a mesh into orientable patches; here it carries
  a one-bit flip-parity payload (§4.1) rather than just a component label.
