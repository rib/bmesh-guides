# Edgeloop Fill

This document describes the **edgeloop-fill** operation: the "I have a closed
loop of edges and I want one face spanning it" tool. The input is a *set of
edges* that forms one (or several) **simple closed loop(s)**; the operator
orders each loop's vertices into a cycle and caps it with a **single n-gon
face**. It creates no vertices and no edges — every face it makes reuses the
loop's existing edges verbatim — and it performs no triangulation.

It is the kernel behind the editor's "make face/edge" command (the *F* key)
when the selection is already a closed ring of edges with no face inside. Where
[triangle-fill](TRIANGLE_FILL.md) takes an arbitrary edge *net*, discovers the
regions it bounds, and tiles each with a sweep **triangulation**, edgeloop-fill
is the strict special case: the input must already be clean closed loops, and
each loop becomes exactly **one** face. There is no fill engine, no projection
plane, no Delaunay question — just "order the cycle, build the n-gon."

```
   input: a closed loop of 6 edges            after edgeloop_fill:
   (no face inside)                           one hexagonal n-gon

        2 ___________ 3                        2 ___________ 3
        /             \                        /############# \
       /               \                      /###############\
      1                 4          ===>       1#################4
       \               /                      \###############/
        \             /                        \#############/
         0 _________ 5                          0 _________ 5

   six boundary edges, no interior            one face, six corners,
                                              the six edges reused as-is
```

The single most important fact about this operator — the one that resolves a
standing open question in
[`../../bmesh-parity/FOLLOWUPS.md`](https://github.com/kurn-app/bmesh-parity/blob/main/FOLLOWUPS.md) under
"Fill family ↔ CDT" — is that **edgeloop-fill is not a triangulation operator
and therefore does not consume the
[Constrained Delaunay triangulation prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/constrained_delaunay.md).**
A single n-gon over a closed loop needs no interior diagonals, no sweep, and no
circumcircle test; the operator just hands the ordered vertex cycle to the
n-gon face constructor. See §1.1.

The face-creation step builds a single n-gon over each loop's ordered vertex
cycle. It reuses the loop's existing edges verbatim — it never creates an edge,
which for this operator is guaranteed because every side of the n-gon is already
an input loop edge. The operator itself fixes the new face's winding, deriving it
by a majority vote over the loop's radial data and falling back to walk order for
a free loop (§5).

---

## 1. Parameters

At the operator (BMOP) level edgeloop-fill takes one element buffer and two
knobs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The loop edges to cap. Treated as an undirected set: the operator collects the loop's vertices from these edges and orders them by walking the cycle (§3, §5). To succeed, the set must form one or more *simple closed loops* — every vertex touched must carry **exactly two** of the input edges (§4). |
| `mat_nr` | int | `0` | The material index stamped onto every face the operator creates. |
| `use_smooth` | bool | `false` | When set, each created face is flagged smooth-shaded; otherwise it is flat. A per-face attribute only — it does not change topology. |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `faces.out` | face set | Every **new** face the operator created — one n-gon per closed loop. A loop whose face already existed (§6) contributes nothing to this slot. |

There is **no `normal` parameter** (unlike triangle-fill): edgeloop-fill has no
projection plane to choose, because it never triangulates. Winding is settled
from the loop's existing radial data — or, for a free loop with no radial data,
the walk order (see §5) — and the operator runs under the normals-recalc flag so
each new face's normal vector is brought up to date as part of its commit pass (§5).

The operator carries the `NORMALS_CALC` and `SELECT_FLUSH` type flags.

### 1.1 Edgeloop-fill is not a triangulation — no CDT dependency

This is the load-bearing classification fact. Edgeloop-fill produces, per closed
loop, **one face with as many corners as the loop has vertices**. It introduces
no interior edge and no interior vertex, so there is no triangulation to
compute, no "any valid triangulation" non-uniqueness (contrast
[`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §1.1 / §9), and no circumcircle or
Delaunay question of any kind.

**Consequence for the CDT prerequisite.** The
[FOLLOWUPS "Fill family ↔ CDT"](https://github.com/kurn-app/bmesh-parity/blob/main/FOLLOWUPS.md) breakdown listed
edgeloop-fill among the "likely CDT consumers." That guess resolves to **no:
edgeloop-fill does not consume the `CdtProvider`.** It is the *cheapest* member
of the fill family — strictly an ordering pass plus one n-gon construction. A
loopmesh implementation needs only a cycle walk and the n-gon face builder; it
must not reach for a triangulation library. (The CDT remains relevant only to
fill operators whose contract is genuinely "Delaunay triangulation of a
constrained region," which this is not.) Because the output is a single n-gon —
not a non-unique triangle soup — edgeloop-fill is also **directly
isomorphism-comparable** against BMesh, with no need for the invariant/property
comparison layer triangle-fill's raw fill requires (§8).

---

## 2. The structural picture

The operator is purely **additive over a fixed vertex and edge set**:

- **No vertex is created.** Every corner of every output face is an existing
  endpoint of an input edge.
- **No edge is created.** The n-gon reuses existing edges only: each side of the
  new face *must* already be a live edge (it is — it's an input loop edge). The
  operator never adds a diagonal, because there is no triangulation. (If a
  required edge were somehow absent the face construction would fail for that
  loop; for well-formed loop input this never happens.)
- **One face is created per closed loop**, spanning that loop's full vertex
  cycle, in a winding settled from the loop's radial data — or, for a free loop,
  the walk order (§5) — stamped with `mat_nr` and optionally the smooth flag.

The radial-cycle consequence: each loop edge gains exactly **one** face on its
radial cycle. An edge that previously bordered no face (a free wire loop) now
borders one — it becomes a boundary edge of the new face. An edge that
previously bordered exactly one face (the loop was the rim of a hole in an
existing surface) now borders two — it becomes manifold, stitching the new face
onto the surrounding surface.

---

## 3. Collecting the loop vertices and the count check

The operator first turns the undirected edge set into the vertex set it will
order. It marks every input edge, then walks the edges accumulating each
endpoint the first time it is seen, so each loop vertex is collected exactly
once.

A simple closed loop has **as many vertices as edges** (an `n`-edge cycle visits
`n` vertices). The operator leans on this directly: it sizes its vertex array to
the edge count and treats any departure from "`#vertices == #edges`" as a
rejection.

```rust
let edge_count = input_edges.len();
let mut verts: Vec<VertKey> = Vec::with_capacity(edge_count);
for e in input_edges {
    mark_edge(e);
    for v in [e.a, e.b] {
        if !is_marked(v) {
            if verts.len() == edge_count {
                return Fail; // more distinct verts than edges — not closed loops
            }
            mark_vert(v);
            verts.push(v);
        }
    }
}
if verts.len() != edge_count {
    return Fail;            // fewer verts than edges — degenerate / multi-edge
}
```

This count test alone rejects the most common malformed inputs:

- An **open chain** of `n` edges has `n + 1` vertices, so collecting the
  `(n+1)`-th vertex trips the "more verts than edges" guard → rejected.
- A set with a **repeated/parallel edge** between the same vertex pair, or other
  degeneracy that yields fewer distinct vertices than edges, trips the "fewer
  verts than edges" guard → rejected.

A clean union of several disjoint closed loops still satisfies
`#vertices == #edges` overall (each loop contributes equal counts), so multiple
loops pass this gate together (§5).

---

## 4. The valence check: every loop vertex has exactly two loop edges

The count check (§3) is necessary but not sufficient — a "figure-eight" or a
branched net can have `#vertices == #edges` yet not be a union of simple loops.
The operator therefore adds a per-vertex **valence test**: counting only the
*input* (marked) edges, **every collected vertex must touch exactly two of
them**.

```rust
for v in &verts {
    if marked_edge_count_around(v) != 2 {
        return Fail; // branch point, dangling end, or non-manifold junction
    }
}
```

A vertex with valence ≠ 2 in the marked set means the input is not a clean union
of simple closed loops:

- **Valence 1** — a dangling endpoint (an open chain that slipped past the count
  check via some other compensating defect).
- **Valence 3+** — a branch point or a non-manifold T-junction where three or
  more loop edges meet; the "which way does the cycle continue?" choice is
  ambiguous.

If any vertex fails, the operator fills **nothing** and produces an empty
`faces.out`. This all-or-nothing rejection is the key behavioural contrast with
triangle-fill, which *tolerates* messy input by discovering whatever regions it
can (TRIANGLE_FILL.md §1.2.2 leaf-trim). Edgeloop-fill does not clean up its
input; it demands clean closed loops and declines otherwise.

---

## 5. Ordering each loop into a vertex cycle and building the face

With the valence guarantee in hand (exactly two loop edges per vertex), ordering
a loop is an unambiguous walk: from any starting vertex, one of its two loop
edges is "where we came from" and the other is "where we go next." The operator
walks edge-to-edge, recording vertices in visitation order, until it returns to
the start. Because the input may contain several disjoint loops, the walk is
wrapped in an outer loop that restarts from any not-yet-consumed vertex until
every collected vertex has been placed.

```rust
let mut remaining = verts.clone();
while let Some(start) = remaining.pop_unconsumed() {
    let mut cycle: Vec<VertKey> = Vec::new();
    let mut v = start;
    let mut e_prev: Option<EdgeKey> = None;
    loop {
        // exactly two marked edges at v; take the one we didn't arrive on
        let e_next = marked_edges_around(v)
            .find(|&e| Some(e) != e_prev)
            .unwrap();
        cycle.push(v);
        mark_consumed(v);
        v = e_next.other_vert(v);
        e_prev = Some(e_next);
        if v == start { break; }   // closed the cycle
    }
    build_face_for_cycle(&cycle);
}
```

Once a loop's cycle is ordered, the operator builds its face as a single n-gon
over that vertex cycle, observing two disciplines:

1. **Reuse existing edges (never create one).** Each side of the n-gon is looked
   up among live edges rather than created. For loop input every side already
   exists as an input edge, so the lookup always succeeds and the new face's
   perimeter *is* the loop.
2. **Winding from radial data.** The operator tallies a winding vote across
   the loop's edges: for each edge that **already borders a face**, it reads the
   direction that existing face traverses the edge and votes for the *opposite*
   direction (two coherent faces sharing a manifold edge traverse it in opposite
   senses — see [`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §4 for the same coherence
   rule, there done as an explicit post-vote). The majority wins, so:
   - **Rim-of-a-hole loop** (some loop edge already borders a face): the new
     n-gon is wound to agree with the surrounding surface — the patch comes out
     with coherent normals automatically, as the face is built, with no
     separate normal parameter.
   - **Free wire loop** (no loop edge borders any face): every vote is a tie at
     zero, so the winding falls back to the **walk order** — i.e. the
     direction §5's traversal happened to take. The resulting winding is
     therefore *not geometrically determined* for a free loop; it depends on
     which loop edge the walk visited first. The `NORMALS_CALC` pass then
     computes the face's normal *vector* from whatever winding resulted.

The face is then stamped with `mat_nr`, flagged smooth if `use_smooth`, and
recorded in `faces.out`.

The free-loop winding non-determinism is the one fact that governs A/B testing
(§8): two faithful implementations may wind a free loop's n-gon oppositely and
both be correct, so the comparison must be **orientation-tolerant** for free
loops, while the rim-of-a-hole case has a determinate (coherent) winding that an
orientation-sensitive comparison can pin.

---

## 6. The `already-faced` skip

Before constructing a loop's face the operator checks whether a face spanning
*exactly* that vertex set already exists. If one does, the loop is left
untouched — no duplicate face is made, and nothing is added to `faces.out` for
it. This makes edgeloop-fill **idempotent**: running it twice on the same loop
caps it the first time and is a no-op the second.

This also means that, in a mixed selection where some loops are already capped
and others are not, the operator fills only the open ones and silently skips the
capped ones, in a single call.

---

## 7. Edge cases

- **Fewer than three edges.** A loop needs at least three edges (and three
  vertices) to bound a face. A single edge (two verts) trips the §3 count guard;
  a doubled edge between two verts trips it the other way. Nothing is created.
- **Open (non-closed) chain.** `n` edges, `n + 1` verts → the §3 count check
  rejects it. The operator fills nothing; it does **not** try to close the chain.
- **Branching / non-manifold input.** A vertex where three or more loop edges
  meet has valence ≠ 2 and trips the §4 valence check → nothing is created.
  Edgeloop-fill never resolves branches (that is `edgenet_prepare`/`edgenet_fill`
  territory).
- **Multiple disjoint closed loops.** Each loop is walked and capped
  independently in one call (§5); the output is one n-gon per loop. This is why
  the input is an edge *set*, not a single ordered loop.
- **Already-faced loop.** The §6 skip leaves it untouched — no duplicate face,
  empty `faces.out` contribution. The operator is idempotent.
- **Rim of an existing hole.** Some loop edge already borders a face, so the §5
  winding vote fires and the new n-gon is wound coherently with the surrounding
  surface, patching the hole with consistent normals.
- **Non-planar closed loop.** Edgeloop-fill has no projection plane and does not
  require planarity: it caps any closed cycle with one n-gon regardless of how
  non-planar the vertices are. The resulting face is non-planar in 3D but
  topologically valid; `NORMALS_CALC` computes a representative normal. (This is
  another contrast with triangle-fill, which *projects* onto a derived plane.)
- **Collinear closed loop.** A closed loop whose vertices are collinear is still
  capped with a single (zero-area, degenerate) n-gon — there is no triangulation
  to collapse and no normal to derive, so the operator does not treat
  collinearity specially; the lone n-gon is built from the cycle as usual.

---

## 8. Equivalence and testing

Unlike triangle-fill, edgeloop-fill is **directly isomorphism-comparable**: each
loop yields exactly one n-gon over a fixed vertex/edge set, so there is no
non-unique interior triangulation to defeat the comparison (§1.1). The contract
is fully captured by ordinary canonical-form equivalence
([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)), subject to the winding
caveat of §5.

- The **vertex and edge sets are exactly comparable.** The operator creates
  neither, so the output verts/edges are precisely the input loop's — no drift.
- The **face set is exactly comparable** by incidence: one n-gon per loop, its
  corners exactly the loop's vertices.
- **Winding is comparable only for rim-of-a-hole loops.** A free wire loop's
  n-gon winding is implementation-dependent (§5), so a free-loop A/B must use an
  **orientation-tolerant** canonical form (the default topological-equivalence
  gate, which treats a face and its reverse as equal). A rim-of-a-hole loop's
  winding *is* determinate (coherent with the bordering surface), so that case
  can — and should — be pinned **winding-sensitively** to confirm the coherence
  vote landed the same way as BMesh.

Strong cases to cover (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed):

- **Convex free loop → single n-gon** (the canonical strict case): cap a convex
  ring of `n` wire edges; assert one `n`-corner face, the `n` verts/edges
  preserved, orientation-tolerant isomorphism. Pin at several `n`
  (quad/pentagon/hexagon/…) to guard arity off-by-ones.
- **Concave free loop → single concave n-gon**: same as above on a reflex-corner
  ring; confirms there is no convexity assumption (the n-gon is built directly
  from the cycle, concavities and all).
- **Multiple disjoint loops in one call**: two separated rings; assert two
  n-gons, one per loop, in a single invocation (the edge-set, not single-loop,
  contract).
- **Rim-of-a-hole loop (winding-sensitive)**: cap the open rim of an existing
  surface and assert the new face's winding agrees with the bordering faces
  (§5) — the coherence vote, pinned orientation-sensitively.
- **`mat_nr` / `use_smooth`**: assert the created face carries the requested
  material index and smooth flag.
- **Already-faced loop (idempotence)**: cap a loop that already has its face and
  assert a no-op (`faces.out` empty, mesh unchanged) — §6.
- **Open / branched / under-edged input (rejection)**: an open chain, a
  branch-point net, or a sub-3-edge set; assert nothing is created (§3, §4).

### Self-test scaffold status

Runnable A/B self-test scaffolds live in
`bmesh-compat-tests/tests/op_edgeloop_fill.rs`. Each drives BMesh's `edgeloop_fill`
through the `bms_edgeloop_fill` FFI shim twice — once as the oracle, once as a
stand-in for the future `LoopMesh::edgeloop_fill` path inside a marked `STUB`
block — and asserts the two canonical forms match (orientation-tolerant, per the
free-loop winding caveat, **except** the rim-of-a-hole scaffold, which is
winding-sensitive). When the loopmesh side lands, only the stub block of each is
replaced. Scaffolds landed, covering:

- the convex free-loop case at several arities — `edgeloop_fill_convex_quad_caps_to_single_ngon`,
  `edgeloop_fill_convex_pentagon_caps_to_single_ngon`, and the canonical
  `edgeloop_fill_convex_hexagon_caps_to_single_ngon`;
- a concave free loop — `edgeloop_fill_concave_l_hexagon_caps_to_single_ngon`;
- two disjoint loops in one call — `edgeloop_fill_two_disjoint_loops_cap_to_two_ngons`;
- rejection of an open (non-closed) chain — `edgeloop_fill_open_chain_creates_nothing`;
- and the **rim-of-a-hole** loop — `edgeloop_fill_rim_of_hole_caps_with_coherent_winding`
  — which caps the open rim of an existing surface (a 3x3 face grid with the
  centre cell omitted) and compares **winding-sensitively** to pin the §5
  coherence vote, the one determinate-winding case.
