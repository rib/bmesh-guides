# Mesh Comparison

This document explains how two radial-edge meshes are compared for
**equivalence**, and why that comparison must check *isomorphism* rather than
exact equality. It matters because it is the assumed basis for validating
operator implementations: when the operator references describe what an
operation produces, "produces the same result as BMesh" means **isomorphic to**
BMesh's result, not byte-for-byte identical. A compatible implementation is free
to differ in everything the comparison treats as insignificant — internal
ordering, element indices, and (within a tolerance) exact float values.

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

- the internal order of vertices, edges, faces, and loops, and any handle/index
  values;
- which loop a face's boundary "starts" at, and the direction the canonical
  comparison happens to pick;
- exact floating-point values, up to the comparison tolerance.

**Obliged to match:**

- the topology — the incidence between vertices, edges, and faces;
- vertex positions (within tolerance);
- any attributes the operation is specified to produce or interpolate (within
  tolerance), including how they are blended at element-creation sites (see
  [`BMESH.md`](BMESH.md) §10).

So when an operator reference says an operation yields, for example, "a new
vertex at the midpoint and one new edge per incident face," conformance means
the result is *isomorphic* to that description — not that the new elements
occupy any particular indices.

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

## References

- [Mesh Comparison — Blender Developer Documentation](https://developer.blender.org/docs/features/objects/mesh/mesh_comparison/)
- [`RADIAL_EDGE_STRUCTURE.md`](RADIAL_EDGE_STRUCTURE.md) — elements and cycles.
- [`BMESH.md`](BMESH.md) — attribute layers and interpolation (§9–10).
