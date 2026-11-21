# 3. The foundational case: single-segment vertex bevel

The rest of this guide documents `affect == VERTICES`, `segments == 1`,
`offset_type == OFFSET`, `profile_type == SUPERELLIPSE` with the default
profile, no miters, no clamp, no flag propagation — i.e. the bare "chamfer this
corner with one flat cap" behaviour. Everything else is §7.

## 3.1 What the operation produces

Beveling a vertex `v` of valence `n` removes `v` and replaces it with:

1. **A ring of `n` new verts**, one per edge incident to `v`. The ring vertex
   `r_i` for incident edge `e_i` sits on `e_i`, slid back from `v` toward the
   far endpoint by the offset distance (§4).
2. **Ring edges** connecting consecutive ring verts in the cyclic order the
   incident edges have around `v` (the disk order — the disk cycle defined in
   [`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §4.2 and traversed
   in §6.1).
3. **A cap face** whose boundary is the ring, closing off the corner where `v`
   used to be: a single n-gon (triangle for n = 3, quad for n = 4, …). The cap is
   minted for **every** corner of valence ≥ 3 — interior, boundary, or face-less
   alike — because the ring is always a *cycle* through all `n` ring verts, never
   an open chain (§6.2). The sole exception is valence 2, where a two-corner
   "n-gon" is not a face and only the single chamfer edge is minted (§2.3).
4. **Re-stitched incident faces.** Each face that had `v` as a corner now has
   that corner **replaced by the ring verts of the disk steps it spans** — in the
   ordinary case exactly two, the ring verts of the two edges of that face that
   met at `v` — so the corner is "cut off" by the chamfer. The face then gains one
   edge (the chamfer edge between those two ring verts) where it used to have the
   single point `v`. A face spans **more** than one step, and so gains more than
   one chamfer edge, exactly when a wire's ring vert is slotted inside its sector
   — the closed-fan wire host of §7.2.1, which picks up three ring verts and two
   chamfer edges. Nothing else in §3–§6 changes in that case, and the count rule
   of §2.3 already covers it.

## 3.2 The local frame: edges, faces, and their interleaving

Around an interior vertex `v` of valence `n`, the incident edges and faces
alternate in disk order:

```
   e0  f0  e1  f1  e2  f2  ...  e(n-1)  f(n-1)  back to e0

   edge e_i is flanked by face f_(i-1) and face f_i
   face f_i is flanked by edge e_i and edge e_(i+1)
```

**Where this ordering comes from — read this before indexing anything by it.**
"Disk order" in this document is *not* the order in which
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §4.2's stored disk
cycle happens to chain `v`'s edges. That cycle is an insertion-ordered
convenience list with **no** winding orientation and no guarantee that
consecutive entries even share a face — it tells you *which* edges meet at `v`,
not how they interleave with the faces. The interleaved sequence above is
**constructed**, by the winding walk defined in §7.6.2 (*"The sense of the disk
walk"*): from an edge `e_i`, step to the face whose corner at `v` *leaves* along
`e_i` (that face is `f_i`, and `e_i` is its **winding-outgoing** edge at `v`),
then to that face's other `v`-edge (`e_(i+1)`, the one its corner arrives along),
and repeat until the fan closes. Every index in this document — the ring verts
`r_i` of §5.1, the corner-segment donors of §6.5.1, the boundverts of §7.6.1, the
disk-predecessor donor of §8.3.0.3 — is stated against *that* walk. Build the
order with the walk; do not read it off the stored cycle.

Each **edge** `e_i` gets exactly one ring vertex `r_i` (§4). Each **face** `f_i`
is bounded by two consecutive edges `e_i` and `e_(i+1)`, so its corner at `v`
gets cut off by the chamfer edge `(r_i, r_(i+1))`. The **cap** face is bounded
by all `n` ring verts in order.

This interleaving is the whole skeleton of the foundational case: place one ring
vert per edge (§4), then walk the disk once to (a) build the ring edges and cap
(§5) and (b) re-stitch each incident face (§6).
