# 2. Preconditions and the structural picture

## 2.1 Preconditions

- **Manifold beveled edges — *in edge mode only*.** Every edge that will be
  beveled must be manifold — exactly two faces on its radial cycle (radial
  count == 2, the manifold classification in
  [`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §6.2). The BMOP
  filters its `geom` edges to the manifold ones before running; a non-manifold
  edge in the selection is simply dropped. **This precondition is vacuous in
  vertex mode**, where no edge is beveled: it says nothing whatever about the
  *corner*. A beveled vertex is **not** required to be locally manifold, and its
  spokes are not required to be manifold — a boundary corner (§6.2), a bow-tie
  corner whose disk holds two disjoint fans (§6.2, "Multiple gaps"), a corner
  carrying wire spokes (§7.2.1) and a corner with no faces at all (§6.2.1) are
  all eligible and are all beveled. Reading this bullet as a vertex-mode
  eligibility test is the single commonest way to re-implement the wrong
  operator.
- **`offset > 0`.** A non-positive offset is a no-op: the operator returns with
  the mesh unchanged and the output buffers empty.
- **Enough incidence.** A vertex bevel needs the vertex to have at least two
  incident edges — counting **wire** spokes, which are ordinary disk members in
  vertex mode (§7.2.1); an isolated or single-edge vertex has no corner to round
  and is skipped. Likewise, in edge mode a selected vertex with no beveled edge
  incident to it is skipped.
- **No face is required.** Two incident edges is the *whole* test in vertex mode.
  A vertex with **no incident faces at all** — a face-less wire star, the hub of
  two or more wires — is **eligible and is beveled**: it gets its full ring, its
  ring edges, and (from valence 3 up) its cap n-gon, all of it floating free of
  any surface. Declining such a corner as "nothing to round" is a real
  divergence, not a harmless conservatism. §6.2.1 works the case; the count rule
  of §2.3 covers it with no special case, and §6.3's `edges.out` rule already
  singles it out (a face-less corner's ring edges bound *nothing*, so they are
  reported where an ordinary chamfer edge would be withheld).
- **Wire spokes do not disqualify anything.** A **wire** (face-less, radial-0)
  edge hanging off a beveled vertex is neither a reason to skip that vertex nor a
  leg of its layout: in edge mode it is filtered out of the disk before any
  boundvert is placed, and re-attached to the finished ring afterwards. It is
  **inert** — the bevel is exactly the one the wire-free mesh would get. The disk
  filter is §7.2.1 (edge mode; vertex mode keeps the wire as a full ring member);
  the re-attachment (and its count consequences) is §8.3.0.4.
  A *selected* wire edge is also simply dropped from the bevel selection by the
  manifold filter above, since a wire edge has radial count 0, not 2.

> **Skipping is not passive — the operator must *untag* the vertex it rejects.**
> Selected vertices are marked with the **tag** header flag, and the operator's
> final act is a sweep that **kills every tagged vertex** (§5.2.1 fact (c) step
> 5, §6.3). A vertex that fails the incidence test above is never analysed, never
> beveled, and has no ring — but it is *still tagged*. If the eligibility test
> merely `continue`s, that vertex is destroyed by the terminal sweep even though
> the operator did nothing to it: an isolated vertex in the input set is silently
> **deleted**. The eligibility test therefore **clears the tag** on every vertex
> it rejects, at the point of rejection. Together with the tag-clear on every
> minted vertex (§5.2.1 step 1), this is what makes "tagged" mean exactly
> "actually beveled" by the time the sweep runs — the sweep's victims are, by
> construction, precisely the vertices that have a bevel record.

## 2.2 The two top-level algorithms

`affect` selects between two algorithms that share the same placement
machinery but differ in what they replace:

- **Vertex bevel** (`affect == VERTICES`) replaces each selected **vertex**
  with a ring of new verts — one per incident edge — and a cap that closes the
  ring. This is the foundational case this guide documents (§3–§6).
- **Edge bevel** (`affect == EDGES`) replaces each selected **edge** with a
  strip of faces running along it, and stitches the strips of edges that share a
  vertex together at that vertex with a junction patch. The **isolated
  single-edge** case (no two beveled edges share a vertex) is documented in §7;
  the multi-edge junction is a §8 stub.

Vertex bevel is the natural foundation because it isolates the "build a ring of
offset verts around one original vert and cap it" step without the
edge-to-edge strip stitching and the multi-edge junction patches that edge
bevel layers on top.

## 2.3 Count delta for the foundational case

For a single beveled vertex `v`, single segment, the count delta is a function of
**one** quantity: the valence `n` — the number of edges incident to `v`, **wire
spokes included** (§7.2.1's vertex-mode box). It does **not** depend on how many
of those spokes carry faces, and therefore not on whether the fan around `v` is
closed, open (a mesh boundary), or absent altogether (a face-less wire star).
That independence is the single most counter-intuitive fact about this operator
and it is the one implementations get wrong; §6.2 derives it.

Across every case the `n` original incident **edges survive** — each is
re-pointed so its `v` end now lands on that edge's ring vertex (§6) rather than
on `v` — and every original incident **face survives**, each re-stitched to gain
one chamfer edge **per faced step it spans** where its `v` corner was. A face
normally spans exactly one faced step and so gains exactly one chamfer edge; it
spans **two** when a wire's ring vert is slotted inside its sector, which happens
only on a *closed* fan carrying a wire (§7.2.1). Either way the face survives and
the chamfer edges it mints are ring edges, already counted below. So the only new
elements are the ring verts, the ring edges, and the cap face; the only removed
element is `v` itself.

**Valence `n ≥ 3`** — interior, boundary, or face-less, the same three numbers:

- **Verts: +(n−1).** `+n` new ring verts (one per incident edge), `−1` for the
  removed original `v`.
- **Edges: +n.** The ring is a **cycle** of `n` ring verts in disk order, so it
  has `n` ring edges — one between each consecutive pair `(r_i, r_(i+1))`,
  *including the pair that closes `r_(n−1)` back to `r_0`*. The `n` original
  incident edges are re-pointed, not added or removed.
- **Faces: +1.** The single cap n-gon (a triangle for `n = 3`, a quad for
  `n = 4`, …) spanning the whole ring. The original incident faces are
  re-stitched, not added or removed.

**Valence `n = 2`** — the one genuine special case:

- **Verts: +1.** `+2` ring verts, `−1` for `v`.
- **Edges: +1.** The "ring" of two verts is a single edge `(r_0, r_1)`. (A cycle
  through two verts would need two parallel edges between the same pair; the
  operator mints one.)
- **Faces: +0.** **No cap is minted at valence 2** — an n-gon over two corners is
  not a face. The corner is simply cut off by the one chamfer edge.

**Valence `n < 2`.** The vertex is ineligible and is skipped (§2.1) — no ring, no
cap, and, crucially, no kill.

Where the `n` ring edges *come from* is the part that decides whether an
implementation gets the counts right, and it depends on the faces, even though
the totals do not. Call a step of the disk cycle — a consecutive ring-vert pair
`(r_i, r_(i+1))` — a **faced step** if a face of `v` spans the sector between
those two spokes, and a **gap step** otherwise. Let `s` be the number of faced
steps, so `n − s` is the number of gap steps:

| Corner | faced steps `s` | gap steps `n − s` | ring edges minted by the re-stitch | ring edges minted by the cap |
|---|---|---|---|---|
| Interior (closed fan) | `n` | 0 | `n` | 0 |
| Boundary (open fan) | `n − 1` | 1 | `n − 1` | 1 |
| Multi-gap (several gaps: a wire in a gap of its own, or a bow-tie / non-manifold corner whose disk holds two or more disjoint fans — §6.2) | `s` | `n − s` | `s` | `n − s` |
| Face-less wire star | 0 | `n` | 0 | `n` |

Each **faced** step's chamfer edge is minted while the face spanning that sector
is re-stitched (§6.1) — that is what gives the face its new chamfer side. Each
**gap** step has no face to mint its edge, so the **cap** mints it (§6.2). The
cap adopts the edges that already exist and creates only the missing ones, which
is why the ring never ends up with a doubled edge (§5.1). The total is `n` ring
edges either way; only the *provenance* differs.

In every case the operation is purely **local** to each beveled vertex's
neighbourhood. When several beveled verts are **non-adjacent** (no two share an
incident edge, so their one-rings are disjoint), geometry outside each one-ring
is untouched and the deltas above simply **add**. When two beveled verts **do**
share an edge their one-rings overlap on that edge and the deltas no longer add
naively — the shared edge contributes a ring vert at *each* end and the face(s)
straddling it are re-stitched on *both* corners at once. That adjacent case is
fully specified in §6.4; the per-vertex placement and re-stitch rules of §4–§6
still apply unchanged to each corner, the only new requirement being that both
corners measure from the **original** shared edge rather than from each other's
already-built chamfer.
