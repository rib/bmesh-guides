# Mesh Comparison

This document explains how two radial-edge meshes are compared for
**equivalence**, and why that comparison must check *isomorphism* rather than
exact equality. It matters because it is the assumed basis for validating
operator implementations: when the operator references describe what an
operation produces, "produces the same result as BMesh" means **isomorphic to**
BMesh's result, not byte-for-byte identical. A compatible implementation is free
to differ in storage order, element indices, and (within a tolerance) exact float
values. An operator's guide can fix more than this comparison sees, such as storage
order, and that rule then holds: [`operators/INSET.md`](operators/INSET.md) §13 is an
example. An implementation is **not** free to differ in everything the comparison happens to be
blind to: five ordering facts — the three cycle entry pointers, the order of a
radial cycle, and each face's winding — are obliged to match even though a single
isomorphism check cannot see them. See *The carve-out: cycle entries, radial
order, and face winding are not free*, below, before reading "insignificant to the
comparison" as "free to the implementation".

It builds on [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) (the elements
and cycles) and follows the approach Blender uses for its own mesh unit tests
(see *References*).

## Why exact equality is the wrong test

A radial-edge mesh has **no canonical ordering** of its elements. Vertices,
edges, and faces live in pools/slabs and are referenced by handles or indices
that reflect *allocation history*, not geometry — the order in which an
algorithm happened to create or recycle elements. Two correct implementations
running the same sequence of operations will routinely produce the **same shape
with different indexing**: the same vertices in a different slab order, edges
discovered in a different sequence, a face whose boundary starts at a different
loop.

So a naive "compare element `i` of mesh A to element `i` of mesh B" fails on
meshes that are obviously the same. Consider one quadrilateral, built two ways:

```text
 mesh A                         mesh B  (same square, relabelled)

 0 ------ 1                      1 ------ 2
 |        |                      |        |
 3 ------ 2                      0 ------ 3
```

These are the same square. But by index, edge `(0,1)` exists in A and not in B,
vertex `0` sits at different corners, and so on — an index-wise comparison
reports them as different. The real question is not "are the arrays equal?" but:

> *Can the vertices, edges, and faces of mesh A be **re-indexed** so that it
> becomes identical to mesh B?*

Several things make answering that harder than it first looks:

- **No ordering to anchor on.** Unlike a sorted array, there is no
  implementation-independent "first vertex" to start a comparison from.
- **Coincident geometry.** Two distinct vertices can share the same position
  (a non-manifold pinch, a bow-tie, the residue of a collapse or dissolve).
  Position alone then can't tell them apart, so even sorting by position leaves
  ambiguity that only *topology* can resolve.
- **Float drift.** Two implementations doing the same arithmetic in a different
  order produce positions that are equal *to a tolerance*, not bit-identical.

## Isomorphism

Two meshes are **isomorphic** ("same shape") when there exist invertible maps

- `f_V : V₁ → V₂` on vertices,
- `f_E : E₁ → E₂` on edges,
- `f_F : F₁ → F₂` on faces,

that **preserve incidence**: if an edge `e = (v, v')` is in mesh 1 then
`f_E(e) = (f_V(v), f_V(v'))` is an edge in mesh 2, and if a face is bounded by
the loop `(e¹, e², …, eⁿ)` then its image is bounded by
`(f_E(e¹), f_E(e²), …, f_E(eⁿ))`. Equivalence of the *compared attributes*
(vertex positions, and any per-element data being checked) is required on top of
incidence.

Graph isomorphism is hard in general, but meshes carry **attributes** —
positions above all — and those attributes do most of the work of telling
elements apart, which makes the problem tractable in practice.

## The algorithm

Rather than search for the maps `M₁ → M₂` directly, the comparison sorts each
mesh into a **canonical ("sorted") form** independently and relies on
transitivity: if `M₁` and `M₂` both reduce to the same canonical mesh `M`, they
are isomorphic. The canonical mesh has the same elements, sorted by their
attributes.

The one complication is ties. When several elements compare equal on attributes
(e.g. two vertices at the same position), they cannot yet be distinguished, so
they are grouped into a **set**. Per domain, the comparison tracks the mapping
between original and sorted indices, plus each element's set membership and the
set sizes. The goal is to shrink every set to a single element; what remains in
a set after attributes are exhausted can only be separated by topology.

The procedure has three steps:

1. **Cheap rejects.** Confirm the two meshes have the same vertex, edge, and
   face counts and the same set of attributes (name, domain, type). A mismatch
   here means they are not isomorphic.

2. **Attribute sort.** Sort vertices by their attributes (position first),
   refining the sets as far as the attributes allow. Edges and faces are sorted
   *next*, but using the vertex **sets** rather than raw vertex indices: an edge
   is compared as the pair of vertex-set ids it connects, and a face by its
   sequence of vertex-set ids. (Sorting on sets, not raw indices, is what keeps
   the canonical form independent of the original numbering.)

3. **Topology tie-break.** For any set still larger than one element — i.e.
   genuinely coincident geometry that attributes could not separate — use
   incidence to finish the job: a vertex in one mesh can only correspond to a
   vertex in the *same set* of the other, and among those, the correct match is
   the one whose incident edges line up. Reducing every vertex set to size one
   forces the edge and face sets to single elements too, and the canonical forms
   can then be compared directly. If no consistent matching exists, the meshes
   are not isomorphic.

## What this means for implementations striving for compatibility with BMesh

The level of detail in the BMesh documentation here is meant to be sufficient for
a compatibility layer to reproduce BMesh's results up to isomorphism.

If you are implementing your own mesh library and do strive for isomorphic
results to BMesh then your implementation has explicit freedom and explicit
obligations:

**Free to differ in:**

- the *storage* order of vertices, edges, faces, and loops — the order the
  mesh-wide element lists enumerate them in — and any handle/index values;
- the direction the canonical comparison happens to pick when it walks a face —
  this is a statement about the *comparison*, not a licence for the mesh: a
  face's own winding is **obliged** to match, see the carve-out below;
- exact floating-point values, up to the comparison tolerance.

**Obliged to match:**

- the topology — the incidence between vertices, edges, and faces;
- vertex positions (within tolerance);
- any attributes the operation is specified to produce or interpolate (within
  tolerance), including how they are blended at element-creation sites (see
  [`BMESH.md`](BMESH.md) §10);
- **the three cycle entry pointers, the order of the radial cycle, and each
  face's winding** — see the carve-out immediately below.

So when an operator reference says an operation yields, for example, "a new
vertex at the midpoint and one new edge per incident face," conformance means
the result is *isomorphic* to that description — not that the new elements
occupy any particular indices.

### The carve-out: cycle entries, radial order, and face winding are *not* free

> This section is the one an implementer reads first for the equivalence
> contract, so the limit of that contract belongs here rather than only in the
> structure guide. **Isomorphism is what the comparison can *see*; it is not the
> whole contract.** Five ordering facts are read back by later operators, and
> what those operators compute from them lands in the mesh — as *topology*, which
> the comparison then does see. They are therefore obliged to match, even though
> a single canonical comparison taken in isolation cannot detect a divergence in
> them.
>
> - **A vertex's disk anchor** — the entry into its disk cycle. Seated on the
>   first edge attached to the vertex; re-seated *forward onto the successor* when
>   that edge departs ([`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md)
>   §6.5). The loops-of-vertex fan order is defined from it, so an operator that
>   resolves a choice by "the first face in the fan" produces a **different mesh**
>   if the anchor differs.
> - **An edge's radial entry** — the entry into its radial cycle. A new loop
>   splices in *after* the entry and the entry moves onto it; on removal the entry
>   re-seats *forward onto the successor* (§6.2, §6.5). It is the discriminator the
>   fan walk turns on.
> - **A face's loop head** — the corner a face traversal starts from
>   (§4.2). Fan triangulation cuts a quad on the diagonal the head selects, and
>   [`operators/FLIP_QUAD_TESSELLATION.md`](operators/FLIP_QUAD_TESSELLATION.md)
>   is an entire operator whose *only* effect is to advance it by one corner. An
>   implementation that seats the loop head freely cannot implement that operator
>   at all.
> - **The order of a radial cycle** — the *relative* sequence of loops around an
>   edge, not merely which loops are present. Operators consume it as a sequence:
>   the edge splice of §8.7 visits a source edge's loops in traversal order and
>   re-appends each, so a different visit order yields a different cyclic order on
>   the destination edge, which the next splice, split, or fan read resolves
>   differently.
> - **A face's winding** — the *direction* its loop cycle is walked, as opposed
>   to the set of corners it visits. A face and its reverse have identical
>   incidences and opposite normals, so the canonical comparison above cannot
>   separate them; but the winding is what the next operator reads when it needs
>   an orientation, and an operator that emits a face backwards produces a
>   different mesh. It is not a free choice merely because the comparison is
>   blind to it. Where an operator's output winding is *not* recoverable from a
>   neighbouring face across a shared edge, the operator guide must state the
>   winding as a rule and pin it against the reference directly — see
>   [`operators/BEVEL.md`](operators/BEVEL.md) §7.8.6, where a strip that shares
>   no edge with anything is fully determined all the same, and a reversal there
>   is a defect rather than a licensed artefact.
>
> The three cycle entries are seated and re-seated by the rules in
> [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) §4.2 and §6.5, and §8's
> carve-out states the same limit from the operator side. What *remains* free is
> everything in the list above: storage order, handles, indices, floats within
> tolerance. Where a new element lands *within* a cycle is likewise not something
> a caller may assume — reach it through the operator's return value — but that is
> a rule about callers, not a licence to seat the entries differently.

## Limits and caveats

- **Attribute-blind symmetry.** Pure graph isomorphism can be ambiguous on
  highly symmetric, attribute-free structures. In practice vertex positions
  break almost all symmetry, and the topology tie-break resolves the rest; the
  reference search additionally caps its work so a pathological case fails
  cleanly rather than hanging.
- **Tolerance is a grid, not a metric.** Quantising positions to a grid means
  two positions differing by less than the tolerance can still fall on opposite
  sides of a grid line and be treated as different. Operations whose outputs are
  sensitive to this should keep their A/B fixtures away from grid boundaries, or
  the comparison can be switched to a sort-then-threshold scheme.
- **Sort ties.** Where a guide gives an order for equal keys, an implementation has
  to reproduce it. A Blender build that uses its platform's own sort can order equal
  keys differently. For a custom bevel profile it can also rank unequal scores
  differently, because the comparison there is not an ordering
  ([Equal `turn`](operators/bevel/08-06-03-00-custom-profile.md#equal-turn-ranking)).

### The two comparison strengths, and their actual numbers

Operator guides regularly need to say "this divergence is *N* buckets wide, so
the comparison sees it", which is only checkable if the grid size is written
down somewhere. It is here.

The comparison comes in two strengths, and they answer different questions:

- **Exact.** Each coordinate is rounded to the nearest multiple of a **position
  quantum of `1e-5`** and the resulting integer triples are compared for exact
  equality. So the smallest divergence this path can be *guaranteed* to see is
  one quantum, and any divergence at all may be seen — a sub-quantum difference
  is caught whenever it happens to straddle a grid line, and missed otherwise.
  This is the strength almost every A/B pin uses, and it is the one an operator
  guide means when it counts "buckets" or "quanta".

  Two other quanta ride alongside it: per-element **customdata** float values use
  the same `1e-5`, and **normals** a looser `1e-3`, because area-weighted normal
  accumulation drifts further under float arithmetic than a position does.

- **Tolerant.** Used where two backends compute the same geometry through
  genuinely different arithmetic (one accumulating in `f32`, the other in `f64`
  and casting down), which disagree by an amount **proportional to coordinate
  magnitude** rather than by a fixed absolute amount. Two quantised positions
  match when they are within a **Chebyshev (per-axis) band of one quantum plus
  `1e-4 · |coordinate|`**, the magnitude taken as the larger of the two across
  all axes. In quanta, that is `1 + ceil(1e-4 · |coordinate| / 1e-5)`:

  ```text
     |coordinate|    band (quanta)   band (world units)
     0.1              2              2e-5
     0.3              4              4e-5
     0.35             5              5e-5
     1.0             11              1.1e-4
     2.0             21              2.1e-4
  ```

  The tolerant path relaxes **positions only** — the vertex bijection it finds is
  still required to carry every edge and face over exactly, so topology is never
  tolerated.

The practical consequence for an operator guide: a fixed absolute divergence of a
few quanta is reliably visible to the **exact** comparison and may be entirely
**invisible** to the tolerant one, because the tolerant band overtakes it as soon
as the coordinates are of order `0.1` and up. A guide pinning a fixed-size
geometric constant (an epsilon, a snap gap) should say which strength its claim
is about.

## References

- [Mesh Comparison — Blender Developer Documentation](https://developer.blender.org/docs/features/objects/mesh/mesh_comparison/)
- [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) — elements and cycles.
- [`BMESH.md`](BMESH.md) — attribute layers and interpolation (§9–10).
