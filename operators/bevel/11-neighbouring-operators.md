# 11. Relationship to neighbouring operators

- **`inset_region` / `inset_individual`**
  ([`INSET.md`](../INSET.md)) is the closest cousin: both cut a region's corner
  back and stitch a ribbon of new faces into the gap. Inset slides a face's
  boundary inward *in the face's own plane*; vertex bevel slides a corner back
  *along its incident edges* and caps it. Both are local one-ring rewrites that
  add a ring of verts and a strip/cap of faces.
- **`poke`** ([`POKE.md`](../POKE.md)) also adds a hub of new geometry at a face,
  but pokes a face's centre upward into a fan; bevel cuts a vertex's corner back
  into a cap. They are duals in a loose sense (face-centre fan vs. vertex-corner
  cap) but share no surgery.
- **The constructive primitives** ([`CREATE_VERT.md`](../CREATE_VERT.md),
  [`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §8) are what the
  foundational case stands on: bevel adds no new Euler operator, it places new
  verts and builds new faces with the same kernel primitives the constructive
  operators use, driven by the §4 placement.

**Inverse.** Bevel has **no exact topological inverse**. The operation discards
the original vertex `v` entirely — its position is not stored on any surviving
element — so there is no operation that, given only the beveled result, recovers
where `v` sat. Collapsing the cap and ring back to a single vertex (e.g. by
collapsing each ring edge) restores the *topology* of the corner but not its
geometry: the recovered vertex lands at some average of the ring, not at the
removed `v`. Bevel is in this sense a one-way, lossy operator, unlike the Euler
split/join pairs it is built from ([`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §8).
