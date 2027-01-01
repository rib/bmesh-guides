# Reverse Faces

This document describes the **reverse-faces** operation: BMesh's "flip the
winding of a set of faces" tool. For each input face, reverse-faces walks the
face's loop cycle and turns it around so the face is traversed in the opposite
direction, which flips the face's implied normal. It is the smallest
orientation-only operator: it changes **no** vertex positions, creates and kills
**no** elements, and (apart from the optional multi-resolution flip, §3.3)
copies and interpolates **no** customdata. The only thing that changes is the
*direction* each affected face is wound, and the cached face normal that follows
from it.

Reverse-faces is a **thin wrapper** over the [`loop reverse`
Euler operator](../RADIAL_EDGE_STRUCTURE.md#86-loop-reverse) (§8.6 there):
the operator's entire contribution is to iterate the input face set and run the
loop reverse on each face, plus a per-face normal flip and the customdata
bookkeeping the framework demands when a face's winding is reversed. There is no
cross-face coordination — each face is reversed independently of the others, so
reversing a *set* of faces is exactly reversing each face one at a time, in any
order (§5).

It is the orientation building block that several higher-level operators lean
on. [`SYMMETRIZE.md`](SYMMETRIZE.md) §4 calls it to re-reverse the cloned half
after the reflection's geometric flip, so the symmetric result is uniformly
wound; and it is the user-facing "flip normals" / "recalculate inside" command.
This document formalises the `reverse_faces(&faces)` helper those chapters
reference.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | a face element buffer | (required) | The faces whose winding to reverse. Any faces: a single face, a connected region, a disjoint scatter, faces sharing edges, or the whole mesh. Each is reversed independently (§5), once for each time it is listed (§5.1). |
| `flip_multires` | bool | `false` | Whether the per-loop **multi-resolution** displacement grids (the `CD_MDISPS` loop layer) are flipped *and re-oriented* to follow the reversed winding (§3.3). When the mesh carries no multires layer this flag has **no observable effect** — there is nothing to flip. It never affects topology, ordinary customdata, or the winding itself; it only governs how the multires grid is remapped on each reversed loop. |

The operator emits **no output slot**: the input faces are reversed in place and
there is no new geometry to report. (Contrast the operators that surface a
`geom.out` / `faces.out` buffer — reverse-faces produces nothing new.)

The operator carries two framework type-flags worth noting because they shape
the observable result:

- **Normal recomputation.** The operator is tagged so the framework recomputes
  affected normals after it runs. In practice each reversed face also has its
  cached normal negated inline as it is reversed (§3.2), so the face normal is
  correct the moment the operator finishes; the recompute tag guarantees vertex
  normals (which average incident face normals) are brought back into agreement
  too.
- **Multires consistency.** The operator is tagged as one that disturbs multires
  data, so the framework's multires-consistency machinery runs around it. This
  is the framework-level partner to the per-loop `flip_multires` handling (§3.3);
  a consumer with no multires model can ignore both.

---

## 2. What "reverse" means — winding and normal

A face's **winding** is the direction its loop cycle is traversed —
the cyclic order in which its corner vertices appear as you follow the
loop-cycle `next` pointers (see
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §2 for the loop
cycle). A face wound counter-clockwise about its geometric normal becomes wound
clockwise once reversed — the same set of corner vertices, visited in the
opposite cyclic order. The face's **implied normal** (the right-hand-rule normal
of its winding) therefore points the other way after a reversal.

[![The quad winds counterclockwise before reversal and clockwise afterward. The first arrow from a changes from right to up.](../assets/illustrations/reverse-faces-winding-light.webp)](../assets/illustrations/reverse-faces-winding-light.webp)

*Each inset dot marks the start of a loop. Before reversal,
a → b → c → d → a gives a normal out of the page (+Z).
Afterward, a → d → c → b → a gives a normal into the page (−Z).*

<details markdown>
<summary>Text diagram</summary>

```
   before (wound CCW, normal out of the page +Z):

        d <------- c
        |          ^          loop cycle: a -> b -> c -> d -> a
        v          |          implied normal: +Z
        a -------> b

   after reverse (wound CW, normal into the page -Z):

        d -------> c
        ^          |          loop cycle: a -> d -> c -> b -> a
        |          v          implied normal: -Z
        a <------- b
```

</details>

The set of corner vertices is unchanged (`{a, b, c, d}`), so a comparison that
only looks at which vertices a face *contains* — a topology-only canonical form
that compares face vertex rings up to rotation **and reflection** — cannot tell
a reversed face from its original. The reversal is observable only through an
**orientation-bearing** signal: the face normal, or a per-loop attribute whose
meaning depends on traversal direction. See §6 for the testing consequence.

---

## 3. Per-face surgery

For each input face, reverse-faces does three things: reverse the loop cycle
(§3.1), flip the cached normal (§3.2), and remap the multires grid when asked
(§3.3). The first is pure topology; the other two are the customdata / cached-data
consequences.

### 3.1 Reverse the loop cycle

This is exactly the [`loop reverse` Euler operator](../RADIAL_EDGE_STRUCTURE.md#86-loop-reverse)
(§8.6). The essential invariant to carry across is that **a loop's vertex stays
fixed while its edge is reassigned**:

- Each loop keeps its `vert` — the corner it sits at does not move.
- Each loop's `next` / `prev` are swapped, so the cycle is traversed the other
  way.
- Each loop's `edge` is reassigned to the edge that, in the original winding,
  belonged to the loop *before* it. This is what keeps the core "a loop's edge
  connects the loop's vertex to the next loop's vertex" invariant true under the
  reversed cycle: when the cycle direction flips, the edge a loop should point at
  shifts by one position.
- On each edge, the arriving loop takes the radial slot of the face's departing
  loop, and the entry too if the departing loop held it. Every face keeps its
  place in every radial cycle, and every edge's entry stays on the same face
  ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.6).

```
   loop / edge association before and after (face a-b-c-d):

   before:  loop@a.edge = (a,b)   loop@b.edge = (b,c)   ...
   after:   loop@a.edge = (d,a)   loop@b.edge = (a,b)   ...
            (each loop's edge becomes the predecessor loop's edge)
```

Element counts are unchanged: no vertex, edge, loop, or face is created or
killed. Per-loop customdata that is *not* orientation-dependent (UVs, vertex
colours, ordinary float/int layers) **stays attached to its loop and is neither
copied nor interpolated** — the loop carries its own data through the reversal
unchanged. The only thing that moves is which edge each loop references and the
cycle direction.

> **Subtle point — per-loop UVs do not "flip".** Because each loop keeps its own
> UV value and its own vertex, the *set* of (corner, UV) pairs on the face is
> identical before and after; only the cyclic order in which you encounter them
> reverses. A reversed quad's UVs are not mirrored or recomputed — they are the
> same four corner values, now traversed the other way. A layer-aware canonical
> form that compares per-loop values in canonical face-cycle order (which
> normalises rotation *and* reflection) therefore sees reverse-faces as a no-op
> on UVs, which is correct.

### 3.2 Flip the cached face normal

Reversing the winding inverts the face's implied normal, so the cached face
normal is **negated** in place as part of reversing each face. After the
operator finishes, every reversed face's stored normal already points the new
way; the normal-recomputation tag (§1) then refreshes the derived vertex normals
so the whole affected neighbourhood is self-consistent.

A degenerate (zero-area) face has the all-zero normal fallback
([`BMESH.md`](../BMESH.md) §11.1.4); negating the zero vector is still the zero
vector, so reverse-faces leaves a degenerate face's normal at `(0, 0, 0)` — it
neither acquires a spurious direction nor becomes `NaN`.

### 3.3 Remap the multires grid (`flip_multires`)

If the mesh carries a per-loop multi-resolution displacement layer (`CD_MDISPS` —
the subdivided detail grid each loop stores for sculpting), reversing the
winding would leave each loop's grid oriented the wrong way relative to its new
traversal direction. When `flip_multires` is set, each reversed loop's multires
grid is **flipped/transposed** to follow the reversed winding, so the sculpted
detail still lines up with the surface after the flip. When `flip_multires` is
clear, the grids are left as-is.

This is the **only** customdata that reverse-faces ever rewrites, and it only
applies to the multires layer. A loopmesh consumer without a multires model can
treat `flip_multires` as a no-op and the layer as absent: with no `CD_MDISPS`
layer present the flag has no observable effect on either setting (§7), and the
parameter's whole purpose is to keep that one specialised layer consistent.

---

## 4. Faces sharing edges

When two input faces share an edge and **both** are reversed, the shared edge's
radial cycle is relinked twice — once per face — and ends up consistent: the two
faces remain edge-adjacent, now both wound the other way, so their *relative*
orientation across the shared edge is preserved. A pair of faces that were
contiguously wound (the shared edge traversed in opposite directions by the two
faces, the manifold-consistent case) stay contiguously wound after both are
reversed.

When only **one** of two edge-adjacent faces is in the input set, that face is
reversed and its neighbour is not: the shared edge is now traversed the *same*
direction by both faces, so the two faces become **inconsistently** wound across
that edge (a normals discontinuity). This is not an error — reverse-faces makes
no attempt to keep a partial selection globally consistent; it reverses exactly
the faces named and nothing else. Operators that need a consistently-oriented
result (e.g. recalculate-normals) select a whole connected component to reverse,
or none of it.

The radial cycle is the structure that makes both cases work without special
handling: each face's reversal independently relinks only its own loops within
each shared edge's radial cycle (§3.1), so the cycle stays well-formed whether
one face or both are reversed.

---

## 5. Algorithm, end to end

```rust
fn reverse_faces(mesh: &mut Mesh, params: ReverseFacesParams) {
    let multires = mesh.loop_multires_layer(); // None if absent

    for face in params.faces {
        // 1. Reverse the loop cycle: swap next/prev, reassign each loop's
        //    edge to its predecessor's edge, relink radial cycles. The
        //    loop reverse Euler operator (RADIAL_EDGE_STRUCTURE.md §8.6).
        loop_reverse(mesh, face);

        // 2. The winding flip inverts the implied normal: negate the cache.
        negate_cached_normal(mesh, face);

        // 3. Multires only: re-orient each loop's grid to the new winding.
        if params.flip_multires {
            if let Some(layer) = multires {
                for l in face_loops(mesh, face) {
                    flip_multires_grid(mesh, l, layer);
                }
            }
        }
    }

    // Framework: recompute affected vertex normals so the averaged
    // vertex normals agree with the freshly-flipped face normals.
    recompute_affected_normals(mesh, &params.faces);
}
```

The operator introduces **no Euler operator of its own**. Its entire body is the
per-face loop reverse (§8.6), a cached-normal negate, and the optional
multires remap. Because each face is handled in isolation:

- **Order-independence.** Reversing a set of faces in any order yields the same
  result. There is no cross-face state (other than the shared-edge radial
  relinking, which is itself order-independent — each face only ever touches its
  own loops within a radial cycle, §4).
- **Idempotence under double application.** Reversing the same face set twice
  restores the original winding exactly — loop reverse is its own inverse
  (§8.6), and negating a normal twice is the identity. So reverse-faces is its
  own inverse (§7).

### 5.1 A face listed more than once

Nothing removes repeats from `faces`. A face is reversed once for each copy, so one listed twice
keeps its winding, and one listed three times ends up reversed. Its first corner and its place in
every radial cycle are the same as before in both cases (§3.1). It does not matter whether the
copies are next to each other.

Each copy also remaps the multires grids if `flip_multires` is set (§3.3).

**Who can pass one.** The editor's tools fill the slot from the selection flags, and a flag holds
a face once. The scripting layer refuses a list that holds a face twice: it raises an error
before the operator runs. An element sequence is copied without that check. The faces of a
vertex (`vert.link_faces`) come once for each corner at the vertex, so a face that visits it
twice is listed twice. The faces of an edge (`edge.link_faces`) come once for each corner on
the edge. A direct caller can pass any list.

---

## 6. Equivalence and testing

Two reverse-faces implementations are compatible if, for every input face set
and `flip_multires` value, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — with the same winding on
each reversed face. The observable contract:

- **Topology / counts** — unchanged. Same verts, edges, loops, faces; each face
  still contains exactly its original corner vertices. A topology-only canonical
  form sees reverse-faces as a **no-op**, because it normalises each face's
  vertex ring up to rotation *and reflection* (§2) — it cannot distinguish a
  reversed face from its original.
- **Winding / normals** — each reversed face is wound the opposite way and its
  normal is flipped; faces left out of the input keep their winding. This is the
  headline property and the **only** observable change for a mesh without
  multires. It is pinned **only if the canonical form captures normals** (§6.1).
- **Customdata** — every ordinary per-loop / per-face / per-vert / per-edge layer
  is unchanged in value; per-loop layers stay attached to their loops (§3.1).
  Only the multires grid changes, and only when `flip_multires` is set on a mesh
  that has the layer (§3.3).

### 6.1 Canonical-form coverage note — winding is the whole point

Because reverse-faces is a no-op under a topology-only canonical form, a scaffold
that compares only topology pins **nothing about the operator** — both an
implementation that correctly reverses and one that does nothing produce
topologically identical results. To pin reverse-faces meaningfully the canonical
form **must capture face normals**: use the normal-capturing snapshot
(`from_*_with_normals`) so the flipped normal is compared.

Even the normal-capturing form reduces each normal **up to sign** (a face's
canonical rotation/reflection may flip the recorded winding, so the normal is
stored as `min(quantize(n), quantize(-n))`, see
[`MESH_COMPARISON.md`](../MESH_COMPARISON.md)). On an **isolated** single face,
this up-to-sign reduction means even the normal-capturing form cannot see the
flip — `n` and `−n` reduce to the same value. The flip becomes observable only
when the reversed face's orientation is fixed **relative to** something the
canonical form holds steady — most directly, **a neighbouring face that is *not*
reversed**, so the two faces' relative orientation across their shared edge (one
flipped, one not) is what the normals capture distinguishes. This is exactly the
argument [`SYMMETRIZE.md`](SYMMETRIZE.md) §4.1 / §8.1 makes for its reflected
half. A reverse-faces scaffold that wants to pin the flip must therefore reverse
a **proper subset** of a multi-face, edge-connected mesh and compare normals — a
"reverse one of two adjacent faces" shape — not reverse an isolated face (which
canonicalises identically either way) and not reverse *all* faces of a symmetric
shape (where flipping every normal is again indistinguishable up to sign).

### 6.2 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`:

- **Reverse one of two adjacent faces (winding via normals).** Take an
  edge-adjacent face pair (`two_quads_shared_edge`), reverse exactly **one**
  face, and compare the **normal-capturing** canonical forms. The reversed
  face's normal now disagrees with its un-reversed neighbour across the shared
  edge; this relative disagreement is what the normals capture pins (§6.1). A
  regression that fails to reverse (or reverses the wrong face) lands a different
  relative orientation and diverges. This is the headline scaffold.

- **Reverse-all is a topology no-op (contrast).** Reverse **every** face of the
  same fixture and compare the topology-only canonical form against the
  un-reversed input: they are isomorphic (reverse-faces never changes
  incidence). This contrast pins that reverse-faces is genuinely orientation-only
  — it touches no topology — and that the headline scaffold's signal comes from
  the *partial* selection, not from any incidence change.

- **Single face — winding invisible under canonicalisation (documented).**
  Reversing an isolated face (`quad`) leaves both the topology-only and the
  up-to-sign normal-capturing canonical forms unchanged (§6.1). This is a true
  property, not a scaffold gap: it documents *why* the headline case needs an
  un-reversed neighbour to make the flip observable.

- **Double-reverse is identity (documented).** Reversing a face set twice
  restores the original winding (§5); a normal-capturing comparison against the
  un-touched mesh confirms it. Pins loop reverse's self-inverse property at the
  operator level.

- **`flip_multires` parameter axis (documented, deferred).** The flag's effect
  is observable only on a mesh carrying a multires (`CD_MDISPS`) loop layer, which
  the fixture API and the canonical form do not model today. With no multires
  layer present, `flip_multires = true` and `flip_multires = false` produce
  identical results (§3.3, §7), so no scaffold can yet contrast them. Listed for
  tracking; it becomes scaffoldable once a multires layer and a multires-aware
  canonical axis exist.

---

## 7. Edge cases

- **Single face.** Reversed in isolation; winding flips. Observable only with a
  neighbour to compare against (§6.1).
- **n-gon.** No arity special-casing — the loop reverse walks the cycle whatever
  its length (§3.1). A triangle, quad, or 20-gon all reverse the same way.
- **Already-consistent set / reverse-all.** Reversing every face of a closed,
  consistently-wound mesh flips every normal — the mesh is now consistently wound
  *the other way* (e.g. an outward-normal cube becomes inward-normal). Topology is
  unchanged; the result is consistent, just inverted. Reversing a set that is
  already a full connected component keeps it consistent.
- **Partial selection of an adjacent pair.** Reversing one of two edge-adjacent
  faces leaves them inconsistently wound across the shared edge (§4) — not an
  error, just a normals discontinuity the operator does not police.
- **Wire edge / loose vert in input.** The input slot is a **face** buffer, so
  wire edges and loose verts cannot be named — there is nothing to reverse on a
  non-face element. A mixed selection routed to reverse-faces simply ignores
  anything that is not a face.
- **Degenerate (zero-area) face.** Reversed like any other; its all-zero normal
  fallback ([`BMESH.md`](../BMESH.md) §11.1.4) negates to itself, so the normal
  stays `(0, 0, 0)` rather than becoming a fixed axis or `NaN` (§3.2).
- **Empty input.** No faces named — a no-op.
- **`flip_multires` with no multires layer.** No-op regardless of the flag's
  value: there is no `CD_MDISPS` grid to flip, so the two settings are
  indistinguishable (§3.3, §6.2).
- **Double application.** Reversing twice is the identity (§5).
- **A face listed twice.** It is reversed twice and keeps its winding (§5.1).

---

## 8. Relationship to neighbouring operators

- **loop reverse** ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
  §8.6) is the Euler operator reverse-faces wraps. Reverse-faces *is* "run loop
  reverse on each named face, flip its cached normal, optionally remap multires,
  and let the framework refresh vertex normals". All the topological surgery —
  the next/prev swap, the loop-edge reassignment, the radial relinking — lives in
  loop reverse; reverse-faces adds only the per-face iteration, the normal flip,
  and the multires/normals framework bookkeeping.

- **symmetrize** ([`SYMMETRIZE.md`](SYMMETRIZE.md) §4) is the chief consumer:
  after reflecting the cloned half (a determinant-−1 transform that flips winding
  once), symmetrize runs reverse-faces over the cloned faces to flip the winding
  a *second* time, so the clone ends up wound the same way as its source and the
  whole result is uniformly oriented. Symmetrize's "re-reverse the cloned faces"
  step is precisely a reverse-faces call.

- **mirror** ([`MIRROR.md`](MIRROR.md)) is the contrast: mirror lets the
  reflection's single winding flip *stand* and so does **not** call reverse-faces
  on its reflected half — which is exactly why mirror's reflected half is wound
  opposite to its source while symmetrize's is wound the same. The presence or
  absence of a reverse-faces pass is the structural difference between the two.

- **recalculate-face-normals** is the higher-level "make a whole component
  consistently oriented" tool; where it decides a face is wound the wrong way it
  reverses it — the same per-face flip reverse-faces performs, but driven by a
  global consistency walk rather than an explicit input set. Reverse-faces is the
  unconditional, you-name-the-faces version.
