# Bevel

This document describes the **bevel** operation: the "round off this edge or
this corner into a smooth, multi-faceted transition" tool. Where a sharp edge
or a pointed vertex meets the rest of the surface at an abrupt crease, bevel
replaces the crease with a strip (for an edge) or a cap (for a vertex) of new
geometry that bridges the two — at its simplest a single new chamfer, at its
richest a many-segment fillet following a custom profile curve.

Bevel is the largest and most geometry-heavy operator in the kernel. The
topological surgery (which verts, edges, and faces appear and how they are
stitched) is only half of it; the other half is a numeric **placement** problem
— solving for where each new vertex sits so that adjacent bevels meet cleanly,
profiles are evenly spaced, offsets are measured consistently, and the result
does not self-overlap. Blender solves the placement half with a dedicated
geometry solver (including a linear-algebra step for the multi-segment
intersection patches). This guide deliberately **does not** attempt to
distil that full solver. It pins down:

- the operator's purpose and its **complete parameter / slot surface** (§1), so
  the parity matrix records the full gap; and
- the **foundational single-segment vertex bevel** in enough algorithmic
  detail to implement it from this guide alone (§3–§6).

It also lifts that foundation to the **single isolated edge** under
`affect == EDGES` (§7), so the simplest edge bevel — one manifold edge, one
segment — is implementable from this guide too.

Everything beyond those two foundations — multi-edge junctions, multiple
segments, the profile curve, miters, overlap clamping, normal/seam/material
propagation — is described here only as a **forward stub** (§8): a sentence per
parameter naming what it does and where its algorithm will eventually be
documented, so an implementor knows the shape of the remaining work without
mistaking a stub for a spec.

The single primitive at the bottom of the simplest case is ordinary
face-construction plus vertex-creation, the same kernel primitives the
constructive operators stand on
([`CREATE_VERT.md`](CREATE_VERT.md), [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8);
bevel adds no new Euler operator, it composes existing ones with a heavy
placement computation.

```
   a single beveled vertex of valence 3 (three incident edges), one segment

        before                              after

            * v                              A
           /|\                               |
          / | \                          e0  |          (r_0, r_1, r_2 = the new
         /  |  \                              r_0           ring verts, one per
        /   |   \                            /  \           incident edge, offset
       e0  e1   e2          -->             /    \          from v along that
      /     |     \              (r_2,r_0) / cap  \ (r_0,r_1)   edge)
     A      B      C                      /  face  \
     (the three neighbours)              r_2 ------ r_1   the three ring/chamfer
                                          |  (r_2,r_1) |    edges (r_0,r_1),
                                      e2  |            | e1  (r_1,r_2), (r_2,r_0)
                                          |            |     are the triangular
                                          C            B     cap's three sides;
                                                            each original edge
                                                            e_i now terminates
                                                            at its ring vert r_i
```

---

## 1. Purpose, slots, and parameters

Bevel takes a set of selected **edges** (edge bevel) or selected **vertices**
(vertex bevel) and replaces each selected element with new geometry: an edge
becomes a strip of one or more faces running along it; a vertex becomes a cap of
new faces closing off the corner. The amount of material the bevel consumes is
set by `offset` (interpreted per `offset_type`); the cross-sectional shape of
the transition is set by `segments` and the profile (`profile` /
`profile_type` / `custom_profile`).

### 1.1 Input / output slots

| Slot | Direction | Kind | Meaning |
|---|---|---|---|
| `geom` | in | element buffer (verts, edges, faces) | The selection to bevel. In **edge** mode the beveled elements are the manifold edges in this buffer; in **vertex** mode they are the verts. A face in the buffer contributes its boundary. **Every beveled edge must be manifold** (exactly two incident faces) — a hard precondition (§2). |
| `faces.out` | out | element buffer (faces) | The new faces the bevel created (the strip / cap faces and any fill). A set; the canonical comparison ignores enumeration order (§9). |
| `edges.out` | out | element buffer (edges) | The new edges the bevel created. |
| `verts.out` | out | element buffer (verts) | The new verts the bevel created. |

The three output buffers exist so the editor wrapper can flush the new geometry
into the selection. They carry no information not recoverable from the resulting
mesh, and the parity comparison ignores them (§9).

### 1.2 Parameters

| Parameter | Type | Meaning | Status |
|---|---|---|---|
| `offset` | float | How much material the bevel consumes, measured per `offset_type`. The operator is a no-op when `offset <= 0`. | foundational (§4) |
| `offset_type` | enum | How `offset` is interpreted: `OFFSET` (distance slid back along each adjacent edge), `WIDTH` (the straight-line width of the chamfer face), `DEPTH` (perpendicular distance from the original crease to the new surface), `PERCENT` (a fraction of each adjacent edge's length), `ABSOLUTE` (a fixed distance along the adjacent edge regardless of angle). `OFFSET` is the foundational slide (§4); all five — including how each non-`OFFSET` mode re-measures that slide for single-segment vertex bevel — are documented in §4.3. | foundational (§4 / §4.3) |
| `segments` | int | Number of faces across the bevel's cross-section. `1` is the foundational single-chamfer case (§3–§6). `≥ 2` produces a rounded multi-face fillet and pulls in the profile-spacing and intersection-patch solver (§8). | `segments == 1` foundational; `≥ 2` ⏸ |
| `profile` | float | Cross-section shape for `SUPERELLIPSE` profiles, `0..1`: `0.5` is a circular arc, `< 0.5` flattens toward a chamfer, `> 0.5` bulges. Only observable when `segments ≥ 2` (a single segment is a straight chamfer regardless of `profile`). | sampler documented (§8.6); consuming ADJ fill documented for **every** exponent — the general corner (§8.5.5.5) plus the curved / square / square-in / pipe profile grids and the full `fullness` law (§8.5.5.5(f), worked oracle §8.5.5.8) |
| `profile_type` | enum | `SUPERELLIPSE` (the analytic family controlled by `profile`) or `CUSTOM` (a user-supplied curve in `custom_profile`). | documented (§8.6.3) |
| `custom_profile` | pointer | The user-defined profile curve, consulted when `profile_type == CUSTOM`. | documented (§8.6.3) |
| `affect` | enum | `VERTICES` bevels the selected verts; `EDGES` bevels the selected edges. Selects which of the two top-level algorithms runs. | `VERTICES` foundational (§3–§6); `EDGES` isolated single edge foundational (§7) and **single-segment multi-edge junction documented** (§7.6); multi-segment junction ⏸ (§8); miters documented (§8.9) |
| `clamp_overlap` | bool | When set, the effective offset is reduced wherever a larger offset would make two bevels (or the two ends of one bevel) collide, so the result never self-overlaps. | single-segment vertex bevel documented (§4.4); edge bevel ⏸ (§8) |
| `material` | int | Material index for the new bevel faces. **Not a two-regime switch — two independent stages:** *stage 1*, a newly-minted face inherits an adjacent original face's whole per-face block (material slot included) **iff a donor face is supplied to it**; *stage 2*, `material >= 0` then overwrites **only the slot field** of that block, `-1` leaves it alone. The two exceptions: the §8.3 CUTOFF fill's faces are minted with **no donor**, so they skip stage 1 and land on the layer defaults (§6.6.1.3); a re-stitched original is *also* a newly-built face (§6.3), but it is templated on **itself** — so stage 1 copies its own block back (a no-op) and stage 2 is suppressed for it, and it comes out carrying its own material whatever `material` says. "Survivor" means "keeps its own attributes", **not** "keeps its identity". See §6.6 — the "stamp *instead of* inherit" reading is the classic mis-implementation. | documented (§6.6; donor per fill in §6.6.1 / §6.6.1.3, tie-break override §6.6.1.4) |
| `loop_slide` | bool | When set, the bevel prefers to slide new verts **along existing edges** rather than enforcing strictly even offsets, which keeps the bevel attached to the original edge directions at irregular junctions. | documented (§8.8); realised at `segments = 1` on the landed junction meet-point |
| `mark_seam` | bool | Propagate the **seam** edge flag across the new bevel geometry so a seam that ran into the beveled edge continues across the bevel. | single-segment documented (§6.7); multi-segment junction-run documented (§6.7.5); reflex miter-crossing documented (§6.7.5.4): the miter's **fill chain is a corner run**, so it inherits the flag under the *unconditional* §6.7.1.1 AND (both of the reflex face's beveled-vertex-incident edges flagged), **not** under this parameter — it fires with the parameter off. Single-face reflex: fill flagged when both flanks are (case (3)). Multi-face reflex: **unflagged** absorbed legs partition the corner run and break the AND, fill inert (case (4)); **flagged** legs are first-class disk edges in both mechanisms and light the fill in patches (case (4b)). The AND keys on the **per-rebuilt-face corner run** — which a boundvert split is merely a *reason* for being non-empty — not on the miter kind: the **inner** miter behaves identically (case (6)). What this parameter *does* gate is the gap-bridging walk, which counts in beveled edges but steps in ring boundverts and so **can** desync at a split sector (case (5)) — and which **records nothing** for a junction with only one flagged edge (the termination clause, case (5)). |
| `mark_sharp` | bool | The same propagation for the **sharp** (not-smooth) edge flag. | single-segment documented (§6.7); multi-segment junction-run documented (§6.7.5); reflex miter-crossing documented (§6.7.5.4): the miter's **fill chain is a corner run**, so it inherits the flag under the *unconditional* §6.7.1.1 AND (both of the reflex face's beveled-vertex-incident edges flagged), **not** under this parameter — it fires with the parameter off. Single-face reflex: fill flagged when both flanks are (case (3)). Multi-face reflex: **unflagged** absorbed legs partition the corner run and break the AND, fill inert (case (4)); **flagged** legs are first-class disk edges in both mechanisms and light the fill in patches (case (4b)). The AND keys on the **per-rebuilt-face corner run** — which a boundvert split is merely a *reason* for being non-empty — not on the miter kind: the **inner** miter behaves identically (case (6)). What this parameter *does* gate is the gap-bridging walk, which counts in beveled edges but steps in ring boundverts and so **can** desync at a split sector (case (5)) — and which **records nothing** for a junction with only one flagged edge (the termination clause, case (5)). |
| `harden_normals` | bool | Adjust the custom split-normals of the loops around the bevel so the flat bevel faces read as a hard transition while the adjacent original faces keep their shading. A shading-only effect (no topology change). | ⏸ (§8) |
| `face_strength_mode` | enum | Tag the new / affected / all faces with a "face strength" customdata value (`NONE` / `NEW` / `AFFECTED` / `ALL`), used downstream by the weighted-normal modifier. | ⏸ (§8) |
| `miter_outer` | enum | At a junction where beveled edges meet at a **reflex** (convex outer) angle, how to shape the corner: `SHARP` (the default V-join), `PATCH` (a small flat fill), or `ARC` (a rounded fill). Only engages at a junction with `s ≥ 3` beveled edges and a reflex sector. | 🔬 (§8.9.2) |
| `miter_inner` | enum | The same choice at a **non-reflex** (inner) corner; here `PATCH` and `ARC` coincide (inner is always an arc start). | 🔬 (§8.9.3) |
| `spread` | float | How far an inner `ARC` miter is spread away from the junction (outer miter ignores it). | 🔬 (§8.9.4) |
| `vmesh_method` | enum | How the **vertex-mesh patch** at a multi-edge junction is filled when `segments ≥ 2`: `ADJ` (the adjacency-grid fill, the default) or `CUTOFF` (a flat cut across the junction). Only relevant for multi-segment edge bevel. | ⏸ (§8) |

The two per-element customdata weight layers (`bevel_weight_vert` per-vertex and
`bevel_weight_edge` per-edge) scale the effective `offset` locally per element when
present and weight-reading is enabled; they are an input the operator reads from
the mesh rather than a slot. **Documented in §8.7** (the layers, the gate, the
prescale, and the segment-count-independence finding — [W] is realised at
`segments = 1`, not blocked on the multi-segment fill).

---

## 2. Preconditions and the structural picture

### 2.1 Preconditions

- **Manifold beveled edges — *in edge mode only*.** Every edge that will be
  beveled must be manifold — exactly two faces on its radial cycle (radial
  count == 2, the manifold classification in
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2). The BMOP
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

### 2.2 The two top-level algorithms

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

### 2.3 Count delta for the foundational case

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

---

## 3. The foundational case: single-segment vertex bevel

The rest of this guide documents `affect == VERTICES`, `segments == 1`,
`offset_type == OFFSET`, `profile_type == SUPERELLIPSE` with the default
profile, no miters, no clamp, no flag propagation — i.e. the bare "chamfer this
corner with one flat cap" behaviour. Everything else is §7.

### 3.1 What the operation produces

Beveling a vertex `v` of valence `n` removes `v` and replaces it with:

1. **A ring of `n` new verts**, one per edge incident to `v`. The ring vertex
   `r_i` for incident edge `e_i` sits on `e_i`, slid back from `v` toward the
   far endpoint by the offset distance (§4).
2. **Ring edges** connecting consecutive ring verts in the cyclic order the
   incident edges have around `v` (the disk order — the disk cycle defined in
   [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2 and traversed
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

### 3.2 The local frame: edges, faces, and their interleaving

Around an interior vertex `v` of valence `n`, the incident edges and faces
alternate in disk order:

```
   e0  f0  e1  f1  e2  f2  ...  e(n-1)  f(n-1)  back to e0

   edge e_i is flanked by face f_(i-1) and face f_i
   face f_i is flanked by edge e_i and edge e_(i+1)
```

**Where this ordering comes from — read this before indexing anything by it.**
"Disk order" in this document is *not* the order in which
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2's stored disk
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

---

## 4. Placing the ring verts (single segment, `OFFSET`)

For `offset_type == OFFSET` and a single segment, each ring vertex `r_i` is
placed on its edge `e_i`, slid back from the beveled vertex `v` toward `e_i`'s
**far** endpoint `A_i` by the offset distance:

```rust
// For each edge e_i incident to v, with far endpoint A_i:
//   direction from v toward the neighbour, unit length
//   ring vert sits `offset` along that direction from v.
fn ring_vert_position(v: Vec3, far: Vec3, offset: f32) -> Vec3 {
    let dir = (far - v).normalize();
    v + dir * offset
}
```

So `OFFSET` measures the offset as a **distance slid along each adjacent edge**.
Two adjacent edges that meet at `v` at a wide angle therefore produce a wide
chamfer face; two that meet at a narrow angle produce a narrow one. This is
exactly the dimension the other `offset_type` modes re-measure: `WIDTH` solves
for the slide distance that makes the **chamfer width** equal `offset`, `DEPTH`
the one that makes the perpendicular depth equal `offset`, `PERCENT` makes the
slide a fraction of `|A_i − v|`, and `ABSOLUTE` makes it a fixed slide
independent of angle. All four are derived from this same §4 slide in §4.3; the
plain slide above is the `OFFSET` case.

### 4.1 The offset must be clamped to the edge length

A ring vertex slid `offset` along `e_i` must not overshoot the far endpoint
`A_i`; if `offset >= |A_i − v|` the ring vertex would land beyond the neighbour,
inverting the edge. The foundational case assumes `offset` is small enough to
fit on every incident edge (the caller's responsibility, or the job of the
`clamp_overlap` parameter, §4.4). An implementation should still guard against
the degenerate overshoot, but the placement contract above is the spec when the
offset fits. The relationship between this per-edge guard and `clamp_overlap`'s
global collision clamp is pinned down in §4.4.1: this guard is the single-ended,
per-edge *subset* of what `clamp_overlap` guarantees.

### 4.2 The cap-vertex (segment count and parity)

With `segments == 1` the ring verts **are** the entire new vertex set for the
corner: the chamfer is flat and there is no interior cap vertex. (When
`segments` is even, multi-segment vertex bevel introduces a central cap vertex
at the corner; when odd, the central segment straddles the corner without one.
That parity handling is part of the multi-segment §8 stub and does not arise at
`segments == 1`.)

### 4.3 Measuring the slide from a non-`OFFSET` target (`offset_type`)

§4 places each ring vertex by sliding **a distance `d_i`** along its edge `e_i`
toward the far endpoint. For `offset_type == OFFSET` that distance is just the
raw `offset` (`d_i = offset`). The other four `offset_type` modes change
**nothing** about the surgery — same ring, same cap, same re-stitch — they only
change *how `d_i` is computed* from the `offset` value and the local corner
geometry. Each mode interprets `offset` as a different physical quantity and
solves for the slide distance that realises it. This subsection gives the exact
per-edge slide for each mode, for the single-segment vertex-bevel regime
(`affect == VERTICES`, `segments == 1`).

Two quantities of the local corner geometry are needed. For a beveled vertex
`v` with incident edges `e_0 … e_(n-1)` and far endpoints `A_0 … A_(n-1)`:

- **The inward edge directions** `u_i = normalize(v − A_i)` — each a unit vector
  pointing from the neighbour back toward `v` along its edge.
- **The corner axis** `axis = Σ_i u_i` — the (un-normalised) sum of all the
  inward edge directions. It points roughly "out of the corner" along the
  average of the incident edges, and it is the reference direction the angle of
  each edge is measured against. (Its magnitude is irrelevant; only its
  direction is used, via an angle.) This is deliberately **not** the vertex
  normal — for a vertex bevel the averaged-edge axis is the geometrically
  meaningful corner direction, and a stored vertex normal can point somewhere
  the edges do not.

Let `φ_i` be the angle between the corner axis and edge `e_i`'s inward
direction:

```rust
// per incident edge e_i of the beveled vertex v
let u_i   = (v - far_i).normalize();        // inward along the edge
let axis  = incident_edges.map(|e| (v - far(e)).normalize()).sum(); // corner axis
let phi_i = angle_between(axis, u_i);        // 0..π, the edge's half-corner angle
```

`φ_i` is the per-edge analogue of the corner's *half-angle*, but only loosely:
it is the angle each edge makes with the **averaged-edge axis**, not with any
single neighbouring edge. On a *planar* symmetric corner — a 2-edge corner, or
a corner whose edges are all coplanar — every `φ_i` is equal and is exactly half
the pairwise opening angle between two adjacent edges, because the axis lies in
that plane and bisects the opening. That identity does **not** survive going to
3D. On a non-planar symmetric corner the axis-relative `φ_i` is genuinely
**larger** than half the pairwise opening, because the axis tilts out of every
edge pair's plane. The canonical case is the cube corner: all three edges make
`arccos(1/√3) ≈ 54.74°` with the axis `Σ uᵢ`, yet each pairwise edge opening is
`90°`, whose half is `45° ≠ 54.74°` (see §9's `offset_type` re-measurement pin,
which exploits exactly this discrepancy). So treat `φ_i` as the axis-relative
edge angle the slide formulas below are actually built on — exact as a true
half-opening only on the planar symmetric case, and merely a well-behaved
approximation of it otherwise. The two angle-based modes (`WIDTH`, `DEPTH`) use
`φ_i`; the two length-based modes (`PERCENT`, `ABSOLUTE`) do not.

**`WIDTH` — chamfer-width target.** `offset` is the straight-line **width** of
the chamfer measured across the corner. The chord between two ring verts that
each sit a distance `d` from `v` subtends `2·d·sin(half-angle)`, so to make that
chord equal `offset` the slide must be

```text
d_i = offset / |2 · sin(φ_i)|
```

A wide-open corner (`φ_i → π/2`, edges nearly straight through `v`) needs only
`d_i ≈ offset/2`; a sharp corner (`φ_i → 0`) needs a large slide to span the
same width, so `d_i` grows without bound as the corner closes. When the
denominator underflows (a degenerate near-straight or near-zero corner) the
slide is undefined; clamp to a tiny fraction of `offset` (a hundredth is the
established fallback) rather than dividing by ~0.

**`DEPTH` — perpendicular-depth target.** `offset` is the perpendicular distance
from the original corner `v` to the flat chamfer surface. The foot of the
perpendicular from `v` to the chord lies a distance `d·cos(half-angle)` away, so
to make that depth equal `offset`,

```text
d_i = offset / |cos(φ_i)|
```

Here it is the *near-straight* corner (`φ_i → π/2`) that blows up — sliding back
along an almost-straight edge barely changes the perpendicular depth — while a
sharp corner needs only `d_i ≈ offset`. The same near-zero-denominator clamp
applies.

**`PERCENT` — fraction of incident edge length.** `offset` is a percentage and
the slide is that fraction of **each incident edge's own length**, measured
per-edge:

```text
d_i = |A_i − v| · offset / 100
```

There is no angle term: a `25`-percent `PERCENT` bevel slides every ring vert a
quarter of the way along its edge regardless of corner shape, so unequal-length
incident edges get unequal slides. This is the one mode whose slide is naturally
**per-edge-length** rather than derived from a single corner target.

**`ABSOLUTE` — fixed slide distance.** `offset` is taken directly as the slide
distance along each incident edge, independent of both corner angle and edge
length:

```text
d_i = offset
```

For the bare foundational corner this is numerically identical to `OFFSET`
(`d_i = offset` either way). Per-element **bevel-weight** scaling (the
per-vertex/per-edge weight layers, an §8 stub) does *not* distinguish the
modes: as §8.7.3 establishes, the slide is linear in `offset` in every mode, so
prescaling the target and scaling the resolved slide are interchangeable —
whether you fold the weight in before or after solving makes no numerical
difference. The only genuine mode-dependence is the `offset_type`
re-measurement factor itself, not the order in which the weight is applied. At
the foundational level (no weights) treat `ABSOLUTE` as "slide exactly
`offset`, ignoring angle"; it is the mode that guarantees a uniform slide
distance on every edge even at an irregular junction.

**Per-edge vs per-corner.** `WIDTH` and `DEPTH` derive a per-**edge** slide
`d_i` from a per-edge angle `φ_i`, but all those angles share the single corner
axis, so on a symmetric corner they collapse to one common slide. `PERCENT` is
intrinsically per-edge (it reads each edge's length). `ABSOLUTE` and `OFFSET`
are the same on every edge by construction. In every mode the result is still
"one slide distance per incident edge fed into §4", so the ring/cap/re-stitch
surgery downstream is mode-agnostic.

**Clamping interaction (§4.1).** Whatever `d_i` a mode produces is still subject
to the §4.1 edge-length guard: a ring vert must not overshoot its far endpoint
(`d_i < |A_i − v|`). The angle modes make overshoot *easier* to hit — a sharp
corner under `WIDTH`, or a near-straight corner under `DEPTH`, can demand a
`d_i` far larger than the edge it rides on — so the foundational contract is the
same as for `OFFSET`: the placement above is the spec when `d_i` fits, and an
implementation should guard the degenerate overshoot (the job `clamp_overlap`
generalises, §4.4). `PERCENT` with `offset ≤ 100` can never overshoot by
construction; `PERCENT` with `offset > 100` and any `ABSOLUTE`/angle slide can,
and is clamped like `OFFSET`.

### 4.4 `clamp_overlap` — limiting the offset so bevels never collide

`clamp_overlap` is a **global pre-pass on the slide distances**, run once before
any surgery, that reduces the *effective* offset just far enough that no ring
vert ever slides past a collision point on its edge. It changes nothing about
the ring/cap/re-stitch topology (§5–§6) and nothing about how each mode
*measures* its slide (§4.3) — it only scales the resolved offset down. When
`clamp_overlap == false` the offset is taken at face value and a too-large offset
is left to the per-edge degeneracy guard (§4.1) to keep from inverting an edge;
when `clamp_overlap == true` the offset is first reduced so that even the
degenerate case never arises, the whole bevel shrinking uniformly to fit.

#### 4.4.1 Relationship to the §4.1 overshoot guard

§4.1 and `clamp_overlap` address overlapping failure modes but are **not** the
same mechanism:

- **§4.1 is a per-edge, single-ended floor on degeneracy.** It is the local
  guard that keeps *one* ring vert from sliding past *its own* edge's far
  endpoint (`d_i < |A_i − v|`). It fires per edge, clamps only that edge's slide,
  and exists even when `clamp_overlap == false` — it is the minimum any
  implementation must do to avoid producing an inverted edge. It says nothing
  about a *second* bevel approaching from the far end of the same edge, nor about
  two ring verts of the same face crossing each other.
- **`clamp_overlap` is a global, two-ended, collision-aware reduction.** It
  computes, for every beveled edge, the offset value at which a collision would
  *first* occur — accounting for a second beveled vertex sliding in from the
  **other** end of that edge — takes the **minimum across all beveled verts and
  edges**, and if that minimum is smaller than the requested offset, scales
  **every** beveled vertex's slide down by the same factor. The result is one
  uniformly-smaller bevel, not a patchwork of per-edge clamps.

So §4.1's guard is a **subset** of what `clamp_overlap` guarantees on a single
isolated vertex (both prevent that vertex's own ring vert from overshooting its
edge), but `clamp_overlap` is strictly stronger in two ways the §4.1 guard does
not cover: it is **two-ended** (a bevel at the far endpoint of the edge eats into
the same edge length, halving the room each end gets), and it is **global and
uniform** (one shared reduction factor, so the whole beveled region stays
proportional rather than each corner clamping independently and warping the
shape). With `clamp_overlap == false`, §4.1 still runs as the last-resort
degeneracy floor; with `clamp_overlap == true`, the offset has already been
reduced enough that §4.1 typically has nothing left to clamp.

#### 4.4.2 The vertex-bevel collision offset

For single-segment vertex bevel the only collision that can occur is on a
**beveled edge** — an edge incident to a beveled vertex — where a ring vert
slides inward from each beveled endpoint. (Adjacent ring verts of the same
incident face cannot cross independently of this: in the single-segment vertex
case they ride two *different* edges of the corner, and each is bounded by its
own edge's collision offset, so pinning the per-edge collision is sufficient.)

Consider a beveled edge `A` between endpoints `a` and `b` of length
`L = |b − a|`. As the requested offset `t` grows from 0, the ring vert that edge
`A` contributes at the `a` end slides inward at a per-offset **rate** `k_a` — the
slide distance per unit offset, which is exactly the `offset_type` factor of
§4.3 (`k_a = 1` for `OFFSET`/`ABSOLUTE`; `k_a = 1/|2·sin φ|` for `WIDTH`;
`k_a = 1/|cos φ|` for `DEPTH`; `k_a = L/100` for `PERCENT`). If `b` is **also** a
beveled vertex, its ring vert on `A` slides inward from the `b` end at rate
`k_b`; if `b` is not beveled, `k_b = 0`. The two ring verts collide when the sum
of their slides equals the edge length:

```rust
// per beveled edge A = (a, b), length L:
//   k_a = the offset_type slide rate at the a end (§4.3)
//   k_b = the slide rate at the b end if b is beveled, else 0
// the two ring verts have slid k_a*t and k_b*t toward each other;
// they meet when k_a*t + k_b*t == L.
fn edge_collision_offset(length: f32, k_a: f32, k_b: f32) -> f32 {
    let k_sum = k_a + k_b;
    if k_sum <= 0.0 {
        f32::INFINITY // no slide on this edge -> no collision, never limits
    } else {
        length / k_sum
    }
}
```

`edge_collision_offset` is the largest offset this single edge can tolerate. The
global clamp is then:

```rust
// gather the collision offset of every beveled edge of every beveled vertex,
// take the smallest, and only reduce if it is below the requested offset.
fn clamp_factor(requested_offset: f32, edges: &[(f32, f32, f32)]) -> f32 {
    let min_collision = edges
        .iter()
        .map(|&(length, k_a, k_b)| edge_collision_offset(length, k_a, k_b))
        .fold(f32::INFINITY, f32::min);
    if min_collision < requested_offset {
        min_collision / requested_offset // < 1: shrink everything by this
    } else {
        1.0 // requested offset already fits everywhere
    }
}
```

When `clamp_factor < 1`, **every** beveled vertex's resolved slide `d_i` is
multiplied by it (a single uniform scale), and the effective offset becomes
`requested_offset · clamp_factor = min_collision`. Because every `d_i` is itself
`k_i · requested_offset`, scaling all of them by `min_collision /
requested_offset` is identical to recomputing the whole bevel at the smaller
offset `min_collision` — which is why the clamp can be applied as a flat
post-multiply on the already-resolved slides rather than re-running §4.3.

The decisive contrast with `clamp_overlap == false`: with the flag off, the slide
on edge `A` is `k_a · requested_offset` regardless of what happens at the far
end, so two bevels sliding in from both ends of a short shared edge **cross past
each other** (each individually still satisfies §4.1's single-ended floor as long
as it doesn't pass its *own* far endpoint, which it need not, since the far
endpoint is being consumed by the other bevel). With the flag on, the shared
edge's `edge_collision_offset = L / (k_a + k_b)` caps the offset so the two ring
verts meet exactly, never overlapping.

#### 4.4.3 Worked example: two adjacent cube corners on a shared edge

Take the unit-ish cube fixture (each vertex at `±1`, so every edge has length
`L = 2`) and bevel the **two endpoints of one edge** — say verts `0` and `1`,
which share edge `{0,1}` — in a single call, `offset_type == OFFSET` (so every
slide rate `k = 1`), `offset = 1.5`.

- **The shared edge `{0,1}`** has both endpoints beveled, so `k_a = k_b = 1` and
  `edge_collision_offset = L / (k_a + k_b) = 2 / 2 = 1.0`.
- **Every other incident edge** of verts `0` and `1` (e.g. `{0,3}`, `{0,4}`,
  `{1,2}`, `{1,5}`) has only its near endpoint beveled, so `k_b = 0` and
  `edge_collision_offset = L / 1 = 2.0`.
- The global minimum is `min(1.0, 2.0, …) = 1.0`.

With `offset = 1.5 > 1.0`, the clamp engages: `clamp_factor = 1.0 / 1.5 ≈
0.667`, so the **effective** offset is `1.5 · 0.667 = 1.0` on *every* beveled
edge — not just the shared one. The two ring verts on edge `{0,1}` therefore each
slide exactly `1.0` from their respective ends and meet precisely at the edge's
midpoint `(0, −1, −1)`; the ring verts on the unshared edges also slide `1.0`
(down from the `1.5` they would have taken unclamped), keeping the whole
two-corner bevel proportional.

With `clamp_overlap == false` and the same `offset = 1.5`, each ring vert on
`{0,1}` slides `1.5` from its end. From `a = (1,−1,−1)` toward `b = (−1,−1,−1)`
that lands the `a`-side ring vert at `(1 − 1.5, −1, −1) = (−0.5, −1, −1)`; the
`b`-side ring vert lands at `(−1 + 1.5, −1, −1) = (0.5, −1, −1)`. The two have
**crossed past each other** (the `a`-side vert is now *beyond* the midpoint on
`b`'s side and vice-versa), producing a self-overlapping, inverted cap region on
that edge. Neither vert has passed its *own* far endpoint, so §4.1's single-ended
guard does not catch this — it is exactly the two-ended collision `clamp_overlap`
exists to prevent.

So at `offset = 1.5` on the shared-edge pair, `clamp_overlap == true` and
`clamp_overlap == false` produce **observably different** geometry: a clean
meet-at-the-midpoint bevel versus a crossed-over self-overlap. That difference is
the contrast pinned by the A/B scaffold (§9). Note that at a *single* beveled
vertex the same machinery reduces to "don't overshoot your own edge": with only
one end beveled, `k_b = 0` and `edge_collision_offset = L`, so `clamp_overlap`
only changes the result once `offset ≥ L`, exactly where §4.1's guard would have
fired anyway — which is why the meaningful clamp contrast needs *two* bevels
sharing an edge.

---

## 5. Building the ring and the cap

Walk the incident edges of `v` once in disk order, placing each ring vert
(§4), then connect consecutive ring verts and close the ring with a cap face.

```rust
fn bevel_vertex_one_segment(mesh: &mut Mesh, v: VertRef, offset: f32) {
    // 1. Disk-ordered incident edges and the faces between them.
    //
    //    VERTEX MODE TAKES THE FULL INCIDENT-EDGE SET — WIRE SPOKES INCLUDED.
    //    This is NOT §7.2.1's `bevel_disk`, which filters face-less spokes out;
    //    that filter is the EDGE-mode disk. Reusing it here would return n = 0 on
    //    a face-less wire star (§6.2.1) and would drop a wire's ring vert on any
    //    other corner. The order is the winding walk of §3.2 / §7.6.2 over the
    //    faced spokes, with each wire appended where the face chain runs out
    //    (§7.2.1's vertex-mode box: inside a faced sector on a closed fan, in the
    //    gap on an open one).
    let edges = vertex_mode_disk_in_order(mesh, v);    // e_0 .. e_(n-1), wires included
    let n = edges.len();

    // 2. One ring vert per edge, slid `offset` toward the far endpoint (§4).
    let mut ring = Vec::with_capacity(n);
    for &e in &edges {
        let far = other_endpoint(mesh, e, v);
        let pos = ring_vert_position(pos_of(mesh, v), pos_of(mesh, far), offset);
        ring.push(new_vertex(mesh, pos)); // CREATE_VERT.md §3 — no example copy
    }

    // 3. Re-stitch every incident face: replace its `v` corner with the two
    //    ring verts of that face's two bounding edges. This *creates* each
    //    chamfer edge (r_i, r_(i+1)) as it cuts the corner (§6.1). Only the
    //    FACED steps of the disk get an edge here; the gap steps of an open
    //    fan (and every step of a face-less wire star) get none.
    for f_i in incident_faces_in_order(mesh, v) {
        restitch_face_corner(mesh, f_i, v, &edges, &ring); // §6.1
    }

    // 4. Close the corner with a cap face over the WHOLE ring. This is NOT
    //    gated on the fan being closed: a boundary corner and even a face-less
    //    wire star are capped just the same (§6.2). The only gate is n >= 3 —
    //    an n-gon over two corners is not a face (§2.3).
    //
    //    The cap REUSES the chamfer edges built in step 3 — it does not mint
    //    fresh ones. For each consecutive ring pair, adopt the existing edge if
    //    present, else create it; the ones it has to create are exactly the
    //    gap steps (§2.3's table).
    if n >= 3 {
        let mut cap_edges = Vec::with_capacity(ring.len());
        for i in 0..ring.len() {
            let a = ring[i];
            let b = ring[(i + 1) % ring.len()];
            // edge_exists -> the chamfer edge step 3 already built; otherwise
            // mint it. Never allocate a second edge between a and b (§6.1).
            let e = edge_exists(mesh, a, b).unwrap_or_else(|| edge_create(mesh, a, b));
            cap_edges.push(e);
        }
        // The ring's own order IS the cap's loop order: the cap walks
        // r_0 -> r_1 -> ... -> r_(n-1), WITH the disk order (§5.1). Do not
        // reverse it "to face the other way" — that is the inward-cap bug.
        make_cap_face_over_edges(mesh, &ring, &cap_edges);
    } else {
        // n == 2: no cap, but the single ring edge is still minted — and note it
        // is minted HERE, by the operator itself, not only as a by-product of a
        // re-stitch. A face-less two-wire corner has no face to build it and
        // still ends up with it (§6.2.1).
        edge_exists(mesh, ring[0], ring[1])
            .unwrap_or_else(|| edge_create(mesh, ring[0], ring[1]));
    }

    // 4b. PHASE D — re-point every spoke the re-stitch did not re-point.
    //
    //    A faced spoke is re-pointed onto its ring vert as a side effect of
    //    rebuilding the face(s) that use it (step 3). A WIRE spoke has no face,
    //    so nothing above has touched it: it is still incident to `v`. Re-point it
    //    here, onto its own ring vert (§8.3.0.4; in vertex mode the answer is
    //    trivial — a wire's own ring vert lies on the wire).
    //
    //    THIS MUST RUN BEFORE STEP 5. Skip it and step 5's free destroys every
    //    wire hanging off the corner, along with its far tip (§5.1.1's box). In
    //    the real operator phase D is GLOBAL — run once, after every beveled
    //    corner has its ring, because a wire may need a ring at BOTH ends — so a
    //    faithful implementation hoists steps 4b and 5 out of this per-vertex
    //    routine and runs them as two passes over all beveled verts.
    for &e in &edges {
        if is_wire(mesh, e) {
            repoint_endpoint(mesh, e, /* from */ v, /* to */ ring_vert_of(&edges, &ring, e));
        }
    }

    // 5. Remove the now-orphaned original vertex. After the re-stitch and phase D,
    //    v has no incident loops and no incident edges, so this is the
    //    free-of-loose-vertex primitive (see below), NOT JEKV/JVKE. Assert the
    //    disk is empty first: an empty disk reached by DROPPING a spoke is a bug,
    //    not a success (§5.1.1).
    debug_assert!(disk_is_empty(mesh, v));
    free_loose_vertex(mesh, v);
}
```

### 5.1 Ring order and cap winding

The ring verts are emitted in the **disk order** of the incident edges around
`v` — the interleaved edge/face fan of §3.2, *constructed* by the winding walk of
§7.6.2 rather than read off the stored disk cycle of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2 (which supplies
the incident-edge *set*, not an orientation). The cap face's boundary loop is that same ring, wound so the cap's
geometric normal agrees with the original corner's outward direction — i.e. the
cap faces the way the removed vertex's surrounding faces faced. Concretely, the
cap is wound the **opposite** way the incident faces traverse the ring verts, so
that the cap and the incident faces share each ring edge with consistent
(opposite-direction) loop traversal — the manifold condition that each shared
ring edge ends with a radial count of exactly 2
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2). Getting this
winding wrong flips the cap normal and breaks the manifold; it is the single
most error-prone step of the foundational case.

**The two halves of that rule are the same rule — say them together or you will
invert one.** The cap traverses the ring **in the disk order**, `r_0 → r_1 → …
→ r_(n−1) → r_0`, *and* it therefore runs **opposite to every rebuilt face** on
the chamfer edge they share. Both sentences are true at once, and the second
follows from the first: §3.2 defines `f_i` as the face whose corner at `v`
**leaves** along `e_i` and arrives along `e_(i+1)`, so `f_i`'s rebuilt corner run
is `…, r_(i+1), r_i, …` — *descending* (§6.1) — and a cap running *ascending*
crosses their shared chamfer edge `(r_i, r_(i+1))` the other way. Phrase the rule
as "the cap is wound **against** the disk order" and you have said the opposite of
both: that mints the inward-facing cap.

Measured, not derived: on the cube corner the reference builds each rebuilt face's
corner run as `n_(i+1), r_(i+1), r_i, n_i` (writing `n_j` for the far vertex of
spoke `e_j`), walks the cap `r_0 → r_1 → r_2`, and the cap's
Newell normal points out of the cube. Pinned by
`bevel_vertex_cap_walk_runs_with_the_disk_order_cube_corner_oracle`, which
reconstructs the §3.2 walk on the pre-bevel mesh so the index `i` means exactly
what it means here, and then reads all three facts out of the result's loop
cycles. No count, face-size or canonical-topology assertion can see this: an
inward cap has the same incidences as an outward one.

The winding rule survives the boundary and face-less corners unchanged, because
it is stated against the **disk order**, not against the fan: the cap traverses
the ring in the disk order, which for an open fan runs "…, last faced spoke,
*across the gap*, first faced spoke, …" and for a face-less star has no faces to
interleave with at all. The *orientation* of that traversal is fixed by the sign
convention on the disk order — the order is built to run counter-clockwise about
the corner's outward axis (§7.6.2's winding walk), and the cap runs **with** it,
which is what puts the cap's normal on that same outward axis. What that pins
observably, on any corner with at least one face, is the same manifold condition
as before: every ring edge shared between the cap and a re-stitched face must be
walked in opposite directions by the two. On a **face-less** star (§6.2.1) no such
shared edge exists, so the cap's orientation is pinned only by the disk-order
convention, and it is not an A/B-observable claim — the lone cap face is the same
face either way, up to winding.

The other way to break the manifold here is to **mint the ring edges twice**.
Each chamfer edge `(r_i, r_(i+1))` is created once — during the re-stitch of the
incident face `f_i` (§6.1), which is what gives `f_i` its new chamfer side — and
the cap then **shares** that very edge rather than building its own. A literal
"construct the cap from a fresh ring of edges" step would allocate a second,
coincident edge between each consecutive ring-vert pair, splitting what should be
one radial cycle of length 2 (face `f_i` plus cap) into two boundary edges of
radial count 1 each — a non-manifold seam exactly where §6.1 promised a manifold
join. The surgery therefore builds the cap over the **existing** chamfer edges:
for each consecutive ring pair, look the edge up (`edge_exists`) and adopt it,
falling back to creating one only when it is genuinely absent. Because the
re-stitch in step 3 builds a chamfer edge for every **faced** step of the disk
before the cap is closed, the lookup succeeds for every faced step — on a closed
fan, that is all of them — and the create-fallback fires exactly on the **gap**
steps (§2.3's table): one gap edge for a simple open fan (§6.2), one per gap for
a multi-gap corner, and all `n` of them for a face-less wire star (§6.2.1). The
adopt-or-create shape is therefore not an "interior fast path with a boundary
patch-up": it is the whole rule, and writing it that way is what makes the three
corner classes collapse into one code path.

### 5.1.1 Removing the original vertex — a loose-vertex free

Once every incident face has been re-stitched onto ring verts (§6.1) and the cap
(if any) is built, the original vertex `v` is **loose**: no loop references it and
no edge remains incident to it (each original incident edge was re-pointed to its
ring vert in §6). Removing it is therefore *not* an Euler join — it is neither
JEKV (which requires `v` to have degree exactly two) nor JVKE / edge collapse
(which removes a vertex *together with* one of its still-incident edges). What is
needed is a bare **free-of-loose-vertex** primitive: drop a vertex that already
has an empty disk cycle, with no edge or face surgery to perform.

The radial-edge guide's Euler-operator set
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8) does **not**
currently document such a primitive explicitly — its operators all either require
incident structure (JEKV, JVKE) or create it (SEMV, SFME). The "Dissolve a
vertex" composition there (§9) does assume an isolated vertex can simply be
deleted ("*Isolated / wire-only — delete the vertex*"), and the validation
section (§11) treats whether loose verts are permitted as an explicit degeneracy
policy, so the *capability* is implied; but the standalone free-of-loose-vertex
kernel call is an undocumented primitive that bevel (and vertex dissolve) both
rely on. An implementor should treat "free a vertex whose disk is empty" as the
primitive invoked at this step.

> **The disk must actually be empty first.** The step above is a *free*, not a
> dissolve: it presumes every incident edge has already been re-pointed away from
> `v`. In edge mode, the one spoke class the re-stitch of §6 never re-points — because
> it has no face to re-stitch through — is a **wire** spoke (§7.2.1). If nothing
> else re-points it, this free destroys the wire edge and its far tip along with `v`.
> That is why the wire post-pass (**phase D** — step 4b of the §5 pseudocode, pinned in
> full at §8.3.0.4) runs **before** this free — and, being a *global* phase (it may need
> a ring at the wire's **far** end too), before the free of **any** beveled vertex, not
> merely this one. The invariant to assert here is the strong one: `v`'s disk is empty
> *and* nothing incident to it was dropped on the floor to make it so.
>
> **In vertex mode you need none of §8.3.0.4's machinery to do this.** That section's
> nearest-boundvert argmin exists because an *edge* bevel gives a wire no ring vert of
> its own to land on. In vertex mode the wire **is** a ring member (§7.2.1's box), so it
> has one, and it lies on the wire itself — the re-point is unconditional and local, as
> step 4b writes it. §3–§6 therefore remain implementable on their own, exactly as the
> introduction promises; read §8.3.0.4 only when you get to edge mode.

### 5.2 Customdata on the new geometry

**Per-face** customdata is the one axis *not* covered here: it has its own
subsection, **§6.6**, because it is entangled with the `material` parameter. The
short version, since it is easy to miss from this section: every new bevel face
inherits an adjacent original face's **whole per-face block** — material slot
*and* every other per-face layer — and `material >= 0` overwrites only the slot
field of that block afterwards (§6.6). One fill — the §8.3 cutoff — is the
exception, and mints its faces with no donor at all (§6.6.1.3).

**Per-edge** customdata is likewise covered elsewhere: each surviving
(re-pointed) original edge keeps its own per-edge layers unchanged, and each
freshly-minted chamfer / fill edge **inherits** the per-edge customdata of an
original incident edge of `v` by the rule in **§6.5** (a chamfer edge minted in a
rebuilt face inherits from that face's **winding-outgoing** original edge at
`v`). Nothing per-edge is defaulted or blended — the per-edge axis is a *copy*
axis.

What this subsection specifies is the **per-vertex** axis: the customdata block
of every vertex the operator mints. It is **neither defaulted nor copied** — it
is *interpolated*, and the interpolation is the same machinery that carries the
per-loop layers across the chamfer.

> **Retraction.** Earlier revisions of this section stated that the new ring
> verts take **default-initialised** per-vertex customdata ("the placement is
> geometric only"). That is wrong, and an implementation written to it diverges
> from the operator on the very first fixture that decorates its verts. The rule
> is §5.2.1 below. The same retraction applies to the per-loop half: the loops
> of the new and rebuilt faces are not defaulted either, and they are blended
> with **the same weights** as the verts (§5.2.5).

#### 5.2.1 The per-vertex rule: mint from the corner, then blend from a donor face

Every vertex the bevel mints — ring vert, profile vert, patch-interior vert,
apex — gets its per-vertex block in **two** steps.

**Step 1 — mint from the beveled corner, then clear the tag.** At creation, the
new vertex's whole per-vertex block is a **copy of the beveled vertex `v`'s
block**. Every per-vertex layer, verbatim. This is the *baseline*, and it is
**not** the layer defaults — which matters, because it is what survives wherever
step 2 does not run (§5.2.4).

**And the mint carries `v`'s header flags too — so the operator must immediately
clear the new vertex's tag.** The create-from-example facility copies *all* header
flags except the selection bit ([`../BMESH.md`](../BMESH.md) §13), the tag bit
among them. The operator marks every vertex it is beveling with the **tag** and
ends its run by killing exactly the tagged vertices (fact (c) step 5 below) — so a
new vertex minted from `v` arrives **already tagged** and would be destroyed by
that sweep along with `v` itself. The operator therefore disables the tag on each
vertex it creates, at the point of creation. This is not hygiene; it is what makes
the deferred-kill schedule of fact (c) safe at all. An implementation whose
`Vertex` has no tag bit, or whose example-copy does not carry flags, has nothing to
do here — but must then be sure its own "which verts do I kill at the end" set is
built the same way.

> **This is an override of the lifecycle default, and the override is a kernel
> capability, not a bevel-local fixup.** [`../BMESH.md`](../BMESH.md) §13 states
> as a lifecycle invariant that element creation *default-initialises* the
> attribute block (§9). That statement is the **no-example** case. The creation
> primitives also accept an optional **example element of the same domain**, and
> when one is supplied the new element's block is a **copy of the example's**
> instead of the defaults — the same "create from example" facility a
> face-construction primitive uses for its template face
> ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10). Bevel does
> not mint-then-patch: it passes `v` as the example on **every** vertex it
> creates, so the copy *is* the initialisation. An implementation whose vertex
> constructor cannot take an example has to add that capability, not bolt a
> post-mint copy onto bevel. One layer is exempt from the example copy at the
> kernel level: the **shape-key origin-index** layer is reset to "no original"
> rather than copied ([`../BMESH.md`](../BMESH.md) §10.3), because the new vertex
> has no counterpart in the base mesh. And the copy reaches **past** the attribute
> block: it also carries the example's **cached normal** and **all its header flags
> except the selection bit** — the new vertex comes out *unselected* but otherwise
> flagged exactly as `v` was, tag included. That is the whole reason for the
> tag-clear above, and it is the same carry §6.7.1 relies on when a new edge minted
> from an original inherits its seam and smooth bits.

**Step 2 — blend from a donor face, once per new-face corner.** Every face the
operator builds — *including the re-stitched originals*, §6.6 — runs, for each of
its corners, a **donor-face interpolation** that overwrites both the corner's
per-loop block and its **vertex's** per-vertex block.

Three facts frame that call, and each is an independent way to get it wrong. They
are stated here normatively, before the pseudocode, because the pseudocode is only
correct if all three hold.

**(a) The donor's geometry *and* attributes are the PRE-BEVEL polygon.** The
weights are taken over the donor face's corner *positions* and applied to the
donor face's per-corner *blocks* — and both must be read from the face **as it
stood before the bevel touched it**, including the beveled corner `v` itself, at
`v`'s original position, with `v`'s original block. This is a real constraint and
not a technicality, because §6.1's re-stitch replaces `v` by the ring-vert pair:
an implementation that rewrites a surviving face **in place** and *then* blends
its corners finds a donor polygon whose corners are the new verts themselves. The
sample point is then *at* a donor corner, the weight vector collapses to `1` there
([`../BMESH.md`](../BMESH.md) §10.1.3's on-corner short-circuit), and every new
vertex comes out as an exact **copy of `cd(v)`** — precisely the wrong answer §9's
fixture design exists to catch, arrived at through machinery that looks correct.

The operator avoids this by **construction, not by snapshotting**: it *builds a
new face* from the new corner list and leaves the original face alive as the
donor, killing the originals only after **every** new and rebuilt face has been
constructed (fact (c)). Either shape works — build-new-then-kill, or snapshot the
pre-bevel corner positions and blocks up front, as
[`INSET.md`](INSET.md) §4.5 does — but a rebuild-in-place that blends against the
rebuilt face is wrong.

**(b) The donor is chosen PER CORNER, not per face.** The shared face-construction
step takes a **donor list**, one entry per corner of the face being built, plus an
optional **weight-snap edge** per corner. The *per-face* block copy of §6.6 stage 1 takes
a **single** face — the list's first entry, or the seam-branch override face — but
the per-corner blend of step 2 uses **that corner's own entry**. Collapsing the
list to its first entry (or to the §6.6.1 per-face representative) is the second
way to arrive at `cd(v)` for free: a cap corner whose sample point is *not* on the
face named by some *other* corner's donor projects, in that donor's plane,
essentially back onto `v`. §5.2.1.1 gives the lists.

**(c) Face-construction order is load-bearing, and the re-stitched originals are
built LAST.** Step 2 runs once per incident new-face corner and **the last write
wins** (below), so the order in which faces are constructed is part of the value
rule. The order is:

```
   0. analyse each TAGGED vertex; UNTAG the ones that fail the §2.1
      eligibility test (they are not beveled and must survive)
   1. the per-corner vmesh fills          (the cap at segments = 1; the §8 grids,
                                           cutoff and miter fills at segments ≥ 2)
   2. the edge-bevel strip / junction polygons     (affect = EDGES, §7)
   3. the re-stitched original faces               (§6) — LAST
   4. kill the original faces (the batch collected while rebuilding)
   5. kill every TAGGED vertex — v and its fellow beveled corners
```

Steps 4 and 5 are what make (a) work: every donor read in steps 1–3 sees pre-bevel
geometry. And step 3 being last is what makes §5.2.4's classification of the new
verts *by their last writer* well-defined: any new vertex that is a corner of a
re-stitched original takes **that** face's blend as its final value, whatever the
fills wrote earlier.

**Step 5 is a sweep over the *tagged* verts — so exactly two invariants make its
victim set correct**, and an implementation that has either one but not the other
loses geometry:

1. **Every minted vertex is untagged at creation** (step 1 above). Otherwise the
   ring verts — minted from the tagged `v` as their example, and therefore born
   tagged — are swept away with `v`.
2. **Every *rejected* vertex is untagged at step 0** (§2.1). Otherwise a selected
   vertex the operator declined to bevel — an isolated vert, a single-edge vert,
   a selected vert with no beveled edge — is swept away *even though nothing was
   done to it*.

With both in place, "tagged" at step 5 means precisely "was actually beveled, and
has a bevel record". That is a checkable assertion, and worth asserting: the
sweep can require a bevel record for every vertex it frees.

With those three settled, the call itself:

```rust
/// Runs once per corner of every face the bevel mints OR rebuilds, in the
/// construction order of fact (c). `donor` is that corner's entry in the
/// face's donor list (fact (b)); `donor` is read pre-bevel (fact (a)).
fn blend_corner_from_donor(corner: Loop, donor: Face, snap_to: Option<Edge>) {
    // The weights are read off the corner vertex's FINAL position — not off
    // any offset parameter. Optionally the position is first snapped onto a
    // named original edge, for the purpose of computing weights only: the
    // vertex's actual position is unchanged by this.
    let sample = match snap_to {
        Some(e) => closest_point_on_segment(corner.vert.position, e),
        None    => corner.vert.position,
    };

    // ONE weight vector, from the shared polygon-interior resample primitive
    // (BMESH.md §10.1): axis-dominant projection of the donor's normal (§10.1.1),
    // mean-value coordinates over the projected corners (§10.1.2), with the
    // on-edge / on-corner short-circuits (§10.1.3). Nothing bevel-specific.
    let w = resample_weights_in_face(donor, sample);          // BMESH.md §10.1

    corner.loop_block = blend(donor.corner_loop_blocks(), w); // the per-loop half
    corner.vert.block = blend(donor.corner_vert_blocks(), w); // the per-vertex half
}
```

**The weight primitive is not bevel's, and must not be re-derived here.**
`resample_weights_in_face` is the *pinned* shared routine of
[`../BMESH.md`](../BMESH.md) §10.1 — the same one inset's `use_interpolate` rebake
and poke's centre vertex use. Three of its details are load-bearing for
lane-for-lane parity and are specified there, not here: the projection is the
**axis-dominant** one (drop the axis of the donor normal's largest component,
§10.1.1) — *not* an orthographic projection along the normal, which is a different
flattening and gives different weights on a non-axis-aligned face; the weights are
**mean-value coordinates** (§10.1.2), which a triangle-fan barycentric or bilinear
scheme will not reproduce on any donor with more than three corners; and the
boundary cases are handled by explicit **short-circuits** (§10.1.3), which is what
makes properties (2) and (3) below *exact* rather than merely near-exact.

Both halves — per-loop and per-vertex — take the **same donor and the same weight
vector**; it is solved once per corner and reused ([`../BMESH.md`](../BMESH.md)
§10.1.4).

Three properties do all the work:

1. **The weight is positional, not parametric.** It is derived from the vertex's
   **final** position, so it automatically tracks *everything* that moved that
   vertex: `offset_type` (§4.3), `clamp_overlap` (§4.4), the per-element bevel
   weights (§8.7), a non-uniform per-edge offset, `loop_slide` (§8.8), the
   width-reconciliation second pass (§7.6.4). There is **no separate slide
   fraction** to plumb into the customdata path — read the position back and
   solve for the weights.

2. **On a donor edge, the blend collapses to two donors.** Mean-value coordinates
   have *linear precision on the boundary*, and the shared routine makes that
   exact with an explicit on-edge short-circuit
   ([`../BMESH.md`](../BMESH.md) §10.1.3): if the sample point lies on an edge
   `(a, b)` of the donor polygon, the weights are supported on `a` and `b` alone
   (every other corner gets weight `0`) and reduce to the linear parameter
   `t = |p − a| / |b − a|`. This is what makes the ring verts well-defined and
   donor-independent (§5.2.2).

3. **Idempotence on original corners.** A donor corner sampled *at its own*
   position takes weight `1` — again by an exact short-circuit, not by luck of the
   arithmetic ([`../BMESH.md`](../BMESH.md) §10.1.3) — so a surviving original
   vertex re-blended from a face it belongs to keeps its block **bit-for-bit**.
   The rebuilt faces (§6) therefore do not perturb the mesh's untouched vertex
   data, even though they run the blend on **all** their corners. An
   implementation that skips the short-circuit and lets the smooth formula run
   passes every ring-vert assertion and silently *drifts* every untouched vertex
   of every rebuilt face; §9 pins this separately for that reason.

**Step 2 runs once per incident new-face corner, and the last write wins.** A
vertex touched by `k` faces is written `k` times, in the order of fact (c). This is
benign for every vertex the foundational case produces (§5.2.2 shows all writers
agree), and is a genuine order-dependence for the patch-interior verts of the
multi-segment fills (§5.2.4).

##### 5.2.1.1 The per-corner donor list

Fact (b) said the shared face-construction step takes a donor *list*. This
subsection says what is in it. The **per-face** block copy (§6.6 stage 1) and the
**per-corner** blend read the same data structure differently, and the difference
is exactly where an implementation slips back to `cd(v)`:

| | reads | at the cap |
|---|---|---|
| Per-face inherit (§6.6 stage 1) | one face | the **first** list entry, or the override face |
| Per-corner blend (§5.2.1 step 2) | one face **per corner** | **corner `i`'s own** list entry |

For each new-face kind:

- **The vertex cap (§5.1) and the odd-`segments` centre n-gon (§8.5).** These span
  the whole boundvert ring, and their donor list has **two branches**.

  **The branch is chosen once, for the whole fill, by a property of the BEVELED
  VERTEX — not corner by corner.** Say the beveled vertex `v` is *seam-carrying*
  when

  - **any** leg incident to `v` is an interpolation seam by the §6.6.1.4 predicate
    (a boundary / fan-break test and a loop-attribute-contiguity test — *not* the
    `mark_seam` flag); **or**
  - the fill is the odd-`segments` vertex-bevel case and the extra **vertex-level**
    contiguity check of §6.6.1.4 fires (the loops around `v` disagree on an
    interpolable layer even though no single leg does).

  This is a single boolean on `v`, computed before any face is built, and it is
  **all-or-nothing for the entire ring-spanning fill**: if `v` is seam-carrying,
  *every* corner of the cap takes the override face and the weight-snap treatment;
  if it is not, *every* corner takes the positional per-boundvert donor. There is
  no mixed list. This matters at exactly the fixtures the naive per-corner reading
  gets wrong — an interior corner of a **boundary grid**, say, where some legs are
  boundary legs (hence seams by condition (1)) and some are not: the whole fill
  goes down the override branch, not just the corners nearest the boundary.

  - **`v` not seam-carrying** — the list is **per-boundvert**: corner `i`'s donor is
    **boundvert `i`'s own representative face** (§6.6.1's
    `representative_face_of_boundvert`), and no weight-snap edge is supplied. The
    per-face inherit then takes the list's *first* entry, which is the
    ring-anchored donor §6.6.1.1 describes. **The two rules agree only at the
    first corner**, and §6.6.1.1's face is the wrong donor for every other corner.
    This is the premise §5.2.2's "every writer agrees" conclusion rests on: a ring
    vert `r_i` lies on original edge `e_i`, and boundvert `i`'s representative is a
    face *incident to `e_i`* — so the sample point is on that donor's boundary and
    property (2) fires. Give corner `i` some *other* boundvert's representative
    and the sample point is generally interior to it, and the collapse is lost.
  - **`v` seam-carrying** — the positional per-corner list is **replaced** by a
    single **override donor face**, used for *every* corner: the §6.6.1.4 tie-break
    winner. Alongside it each corner gets an optional **weight-snap edge**, and
    that part *is* per-corner. Its selection is spelled out in §5.2.1.1.1 below,
    because three details of it are load-bearing and none of them is guessable.
    The snap is *only* a weight device — it moves the sample point, never the
    vertex — and its effect is exactly property (2): it forces the corner onto one
    of the override face's two boundary edges at `v`, so its blend collapses to the
    edge-linear form on that edge. This is what keeps a seamed corner's values on
    the seam's own side of the discontinuity instead of averaging across it.

  So **`snap_to` is not a §8-fill-only device.** It is live in the foundational
  single-segment cap the moment `v` is seam-carrying — and by §6.6.1.4's condition
  (1) *every mesh-boundary corner is seam-carrying*, on any mesh, textured or not.
  §5.2.5 scopes out only the §8 *fills'* donor/snap selection, not this.

  ###### 5.2.1.1.1 Selecting the weight-snap edge on the override branch

  The override face — call it `F` — contains `v`, so exactly **two** of `F`'s edges
  are incident to `v`. Every corner of the ring-spanning fill either snaps to one of
  those two, or snaps to nothing.

  **(i) The two edges are ordered, and the order decides ties.** Walk `F`'s edges in
  its **loop (winding) order** and collect the two that touch `v`; call them `e₁`
  and `e₂` in that order of discovery. For a corner at position `p`, compare
  `dist²(p, e₁)` and `dist²(p, e₂)` — squared distance to the *segment*, not to the
  infinite line — and take `e₁` **only if it is strictly nearer**. Ties go to `e₂`.
  This is not a decorative detail: **the equidistant case is reachable on the
  plainest fixture there is.** At a cube corner, the boundvert on the leg
  perpendicular to `F` is equidistant from `e₁` and `e₂`, and an implementation
  that breaks the tie the other way (or that iterates `F`'s edges in some other
  order) picks the other edge and gets a different value. Fix the winding-order
  enumeration and fix "strictly nearer, else the second".

  **(ii) "Projects inside `F`" is a crossing-parity test, and it is *not* a strict
  interior test.** Before the distance comparison, the fill first collects the
  boundverts whose position lies **inside `F`** and gives *those* no weight-snap edge at
  all. The membership test is the standard point-in-polygon **ray-crossing parity**
  test applied to `F`'s **axis-dominant projection**
  ([`../BMESH.md`](../BMESH.md) §10.1.1) — the same flattening the weight solve
  uses. A point that projects exactly **onto** the projected polygon's boundary is
  therefore decided by the parity arithmetic, and can come out either way; the test
  is not "strictly interior" and it is not tolerance-guarded. This is reachable, not
  theoretical: a ring vert on one of `F`'s own two edges at `v` projects *onto* that
  edge, and a ring vert on a leg perpendicular to `F` projects onto `v` itself.
  Reproduce the parity test, do not substitute a "strictly inside with epsilon"
  predicate — they disagree on precisely the boundverts a cube corner produces.

  **(iii) The "at most three internal boundverts" is an ENUMERATION CAP, not a
  geometric fact.** The collection walks the ring in boundvert order and **stops
  after the third** internal boundvert it finds. A fourth internal boundvert — which
  a high-valence corner with miter splits can genuinely produce — is *not* recorded
  as internal, and therefore **is** given a weight-snap edge by (i). An implementation that
  collects *all* internal boundverts and skips snapping for each of them diverges on
  exactly those corners. The cap is three, in ring order, full stop.

  ```rust
  /// The donor list + weight-snap list for one ring-spanning fill at `v`.
  fn ring_fill_donors(v: Vertex, ring: &[BoundVert]) -> (Vec<Face>, Vec<Option<Edge>>) {
      if !is_seam_carrying(v) {                     // one boolean for the whole fill
          let donors = ring.iter().map(representative_face_of_boundvert).collect();
          return (donors, vec![None; ring.len()]);
      }

      let f = seam_tiebreak_override_face(v);       // §6.6.1.4
      let (e1, e2) = f.edges_in_winding_order()     // (i): order is the face's winding
                      .filter(|e| e.touches(v))
                      .take(2);

      // (ii) + (iii): parity test on the axis-dominant projection, first three only.
      let mut internal = Vec::new();
      for b in ring {
          if point_in_polygon_parity(f.projected_axis_dominant(), b.position) {
              internal.push(b.id());
              if internal.len() == 3 { break; }     // hard cap, in ring order
          }
      }

      let snaps = ring.iter().map(|b| {
          if internal.contains(&b.id()) {
              None
          } else if dist_sq_to_segment(b.position, e1) < dist_sq_to_segment(b.position, e2) {
              Some(e1)                              // strictly nearer
          } else {
              Some(e2)                              // (i): ties go to the SECOND edge
          }
      }).collect();

      (vec![f; ring.len()], snaps)                  // one donor face, every corner
  }
  ```

  **Scope of the pseudocode.** At `segments = 1` the ring-spanning fill's corners
  *are* the boundverts, and the above is complete. At `segments ≥ 3` the odd-parity
  centre n-gon (§8.5) additionally threads the intermediate **profile** corners of
  each beveled leg through the same list, and *their* weight-snap rule is not the
  internal-boundvert rule above — it keys on the corner's index along the profile
  run, not on a point-in-polygon test. That selection is part of the §8 fill stub
  (§5.2.5); the branch choice, the override face, and the boundverts' own snap
  edges are exactly as specified here at every `segments`.

- **Re-stitched original faces (§6).** Every corner's donor is **the face itself,
  pre-bevel**; no weight-snap edges. See the §6.6 carve-out.

- **Edge-bevel strip quads, junction and terminal fills (§7), per-sector [V-ADJ]
  grid faces and the miter rings (§8).** The donor list follows the same per-face
  rules §6.6.1 / §6.6.2 give for the *per-face* representative of those faces,
  entry by entry; where §8 leaves a fill's donor stubbed, it is stubbed for this
  axis too (§5.2.5).

#### 5.2.2 The closed form for a single-segment ring vert

Combine §5.2.1's properties (1) and (2) with the §4 placement. A ring vert `r_i`
of the single-segment vertex bevel lies **exactly on** the original edge
`e_i = (v, far_i)` — that is the whole content of §4's slide. Every face that
writes `r_i` writes it through a donor **incident to `e_i`**: a rebuilt original
face at that corner is incident to `e_i` by construction, and the cap's donor for
that corner is boundvert `i`'s own representative, which is one of `e_i`'s two
flanking faces (§5.2.1.1 — this is the premise, and it fails the moment the donor
list is collapsed to one face). So in **every** donor polygon that writes `r_i`,
the sample point lies on the donor's boundary edge `e_i`. Property (2) then
collapses the blend to that edge's two endpoints, giving a rule with no free
choices left:

```
    cd(r_i) = (1 − t_i) · cd(v)  +  t_i · cd(far_i)

    where  t_i = |r_i − v| / |far_i − v|        (the *realised* slide fraction,
                                                 read back from the position)
```

```
            far_i                        far_i
              o                            o
              |                            |
              |                            |
              |            bevel           |
              |            ────►           |
              |                            x  r_i   ──►  cd(r_i) = (1−t)·cd(v) + t·cd(far_i)
              |                            ┆             with t = |r_i − v| / |far_i − v|
              o v                          ┆ (v killed; the segment r_i…v is gone,
                                           ·  and so is every face corner at v)
```

(The `t` in the drawing is small — `r_i` sits near `v`, not near the middle — to
match the worked numbers below, where `t = 0.125`. The dotted stub below `r_i` is a
reminder that nothing survives between `r_i` and where `v` used to be: the original
edge `e_i` is *re-pointed* to `r_i`, and `v` itself is freed.)

Worked, on the standard cube (edge length `2`, corner `v` with far endpoints
`a`, `b`, `c`), at `offset = 0.25` under `offset_type = OFFSET` ⇒ `t = 0.125` on
each of the three edges:

```
    cd(r_a) = 0.875 · cd(v) + 0.125 · cd(a)
    cd(r_b) = 0.875 · cd(v) + 0.125 · cd(b)
    cd(r_c) = 0.875 · cd(v) + 0.125 · cd(c)
```

Note what `t_i` is **not**: it is not `offset` and it is not a single number
shared by the corner's three ring verts. It is per-edge, because it is
`|r_i − v| / |far_i − v|` — on a corner whose three incident edges have different
lengths, one `offset` produces three *different* `t_i`. And on a *clamped* bevel
(§4.4) `t_i` is the fraction the clamp actually realised, not the one the
parameter asked for: bevelling two adjacent corners of the cube at `offset = 1.5`
with `clamp_overlap` reduces the realised slide to `1.0`, and the ring verts'
blends come out at `t = 0.5`, not at `t = 0.75`. An implementation that carries
the *requested* offset into the customdata path is wrong in exactly the cases the
clamp exists for.

**All per-vertex layers, one block.** The blend is a whole-block operation, layer
by layer: every per-vertex layer whose type defines an interpolation is blended
with these weights, **each by its own type's policy** — and those policies are not
all "weighted sum". The taxonomy is the shared one of
[`../BMESH.md`](../BMESH.md) §10.1.4, not a bevel-local rule; the three cases that
bite here, on the cube above:

- A **float** layer takes the weighted sum: `0.875 · v + 0.125 · far_a`.
- A **32-bit integer property** layer accumulates the same weighted sum in
  floating point and then **rounds half away from zero** (`0.5 → 1`, `−0.5 → −1`;
  *not* round-half-to-even, and *not* truncation) — so `v = 100`, `far_a = 104`
  gives `r_a = round(100.5) = 101`, while `far_b = 101` gives
  `r_b = round(100.125) = 100`. It is **not** a copy/nearest layer. (The narrower
  integer types — the 8-bit integer property layer, the integer 2-D vector types —
  define *no* interpolation and fall in the last case below.)
- A **boolean** layer is a **disjunction**, not a numeric blend: the result is
  `true` if *any* source corner with strictly positive weight is `true`. So `v =
  true`, `far_a = false` at weights `(0.875, 0.125)` gives `r_a = true` — and so
  does `v = false`, `far_a = true`, where a "blend then round" reading would
  give `round(0.125) = 0 → false`. Any donor corner that contributes at all
  contributes its `true`.

A layer whose type defines *no* interpolation is left **untouched** by the blend —
not copied from a "dominant" donor corner, not defaulted — which, because step 1
minted the vertex from `v`, means it keeps **`v`'s value**.

#### 5.2.3 The edge-bevel case: the owning edge is the *leg*, not the beveled edge

For `affect = EDGES` (§7) the same rule applies unchanged, but "the owning edge"
must be read carefully. The strip verts at a beveled edge's endpoint `v` are slid
**off** the beveled edge `E`: each lies on one of `v`'s *other* incident edges —
the legs flanking `E` in each of `E`'s two adjacent faces (§7.3). So the donor
pair for a strip vert is `(v, far end of the leg it sits on)`; `E`'s own far
endpoint appears in **no** strip vert's blend at that end. Concretely, bevelling
one cube edge `E = (v, w)`: the two strip verts at `v` blend `cd(v)` with the far
ends of `v`'s two *non-`E`* edges, and the two at `w` blend `cd(w)` with the far
ends of `w`'s two non-`E` edges. Get this backwards and every value is wrong even
though the topology and positions are perfect.

Where a boundvert does **not** lie on any original edge — the junction meet-point
of §7.6.2, a `loop_slide` off-leg placement (§8.8.3), a miter split (§8.9) — no
two-donor collapse is available and the general §5.2.1 rule stands: the
mean-value blend over the donor face's corners at the projected position.

#### 5.2.4 Multi-segment: profile verts, patch interior, and the template-less case

At `segments ≥ 2` (§8) the same two steps run over the whole vertex mesh, and the
verts split into three classes by *who writes them last*:

- **Boundverts** (`(i, 0, 0)` in §8.5's indexing) — the ring verts. Exactly
  §5.2.2: they are on an original edge, every writer agrees, the closed form
  holds at every `segments`.
- **Profile verts on the patch boundary** (`(i, 0, k)`, `0 < k < segments`) —
  these lie on the profile arc, *inside* an original face but not on any original
  edge. They are corners of the **rebuilt original faces** (§6 walks the whole
  corner run), and the rebuilt faces are built **last** (§5.2.1 fact (c)), with
  **that original face, pre-bevel, as the donor for every one of its corners**
  (§5.2.1.1). So their final value is the mean-value blend of that face's
  *pre-bevel* corner verts — the beveled corner `v` among them, at `v`'s original
  position — sampled at the profile vert's own position. This is the **general**
  rule with no collapse: an interior sample point in a **quad** donor, where
  mean-value, triangle-fan-barycentric and bilinear weights all disagree
  ([`../BMESH.md`](../BMESH.md) §10.1.2). It is therefore the *only* class of new
  vertex whose value discriminates the weight **scheme**; every single-segment
  vertex lands on a donor boundary edge, where all three schemes agree. §9 makes
  this the load-bearing arm for that reason.

  (Worked: on the cube at `segments = 2`, `offset = 0.25`, the mid-profile vert
  of the `y = −1` face lands at `(0.9268, −1, −0.9268)` and takes that face's
  four-corner blend at exactly that point. Note the donor's corners are
  `{v, …}` at their *original* positions — including `v` at `(1, −1, −1)`, a
  vertex that no longer exists once the operator finishes.)
- **Patch-interior verts, including the apex** (`(i, j, k)` with `j > 0`) — these
  belong to **no** rebuilt original face, so their last writer is one of the
  patch's own fill faces. Those fills pass a **per-corner donor** *and*, for some
  corners, an **edge to snap to** (§5.2.1's `snap_to`): the corner's position is
  projected onto a named original edge before the weights are taken, which pulls
  the value back onto that edge's two-donor line even though the vertex is
  nowhere near it. The apex of a `segments = 2` cube-corner vertex bevel, for
  instance, comes out as the *edge-linear* blend `cd(v) + t·(cd(far) − cd(v))` on
  **one** of the corner's three edges, at the `t` given by the apex's projection
  onto it — not as any blend over a face.

  **This class is not isomorphism-invariant, and a test must not pin it
  hard.** Which of the sectors writes the shared apex last, and hence which edge
  it snapped to, depends on the ring's boundvert enumeration order — the same
  family of order-dependence §6.6.1.2 documents for the ring-spanning per-face
  donors. On a symmetric corner the three candidate answers are genuinely
  different values. Pin the boundverts and the profile verts; assert of the apex
  only that it lies in the convex hull of `{cd(v)} ∪ {cd(far_i)}`, or compare it
  under an explicit tolerance-and-candidates check.

- **The template-less fill (§6.6.1.3).** The §8.3 CUTOFF fill hands the shared
  face-construction step **no donor**, and the blend of §5.2.1 step 2 is skipped
  along with the per-face inherit. Its faces' corners therefore keep step 1's
  value: **a copy of the beveled corner `v`'s block** — *not* the layer defaults.
  This is the one place the per-face rule (defaults) and the per-vertex rule
  (the corner's block) genuinely disagree, and the reason is the same in both
  cases: with no donor there is nothing to interpolate *from*, so the mint's
  baseline stands, and the mint's baseline is `defaults` for a face and `v`'s
  block for a vertex. (Observable only at a vertex the cutoff fill *exclusively*
  writes; a vertex it shares with a donor-fed strip is overwritten by that
  strip.)

#### 5.2.5 The per-loop half, and what remains scoped out

The per-loop blend is the *same call* as the per-vertex blend — same donor, same
weight-snap edge, same weight vector, one solve for both domains
([`../BMESH.md`](../BMESH.md) §10.1.4). Stated plainly, so this section does not
have to be read twice:

- **The per-loop *value rule* is pinned exactly where the per-vertex one is** —
  everywhere the donor is named, which is the whole single-segment vertex bevel
  (§5.2.1.1, §5.2.2), the single-segment edge bevel (§5.2.3), and the re-stitched
  original faces at every `segments` (§6.6). At those sites an implementor can
  write the per-loop code from this section alone: same call, blending the donor's
  per-**corner** blocks instead of its per-**vertex** blocks.
- **It is open exactly where the per-vertex one is open**: at the §8 fills whose
  *donor* is still stubbed (§5.2.4's patch-interior class), and — additionally,
  and only for per-loop — at the **UV-merge post-pass** below, which has no
  per-vertex counterpart.

The per-loop row is tracked separately in the parity matrix because of that second
bullet, not because the value rule is unstated.

Scoped out here, deliberately:

- **The UV-merge post-pass.** After all faces are built, a final pass reconciles
  the per-loop values of the new faces *around* each beveled corner, merging loops
  that the per-face blends left disagreeing across an edge the mesh does not
  consider a seam. It runs after everything in §5–§8 and can only *change* per-loop
  values, never per-vertex ones. Not distilled here.
- **The apex / patch-interior donor and snap-edge selection at general
  `segments`, valence, and miter mode.** §5.2.4 states the *shape* (per-corner
  donor + optional weight-snap edge, last write wins) and its non-invariance; it does
  not enumerate the selection per fill. That enumeration belongs with the fills
  themselves (§8.5, §8.9) and is a stub there. **Note what is *not* scoped out
  here**: the weight-snap edge at the **cap** — including at `segments = 1` — *is*
  specified, in §5.2.1.1's seamed branch. `snap_to` is a foundational device, not
  a §8-fill device.
- **Vertex-group / shape-key layers.** Vertex groups are treated as ordinary
  per-vertex layers by the block blend; no bevel-specific behaviour. Shape-key
  *coordinate* layers are out of scope for the topological kernel
  ([`../BMESH.md`](../BMESH.md) §10.3), and the shape-key **origin-index** layer is
  the one layer the mint of §5.2.1 step 1 does *not* copy from `v` (it is reset to
  "no original").

---

## 6. Re-stitching the incident faces

This is where the corner is actually cut off. Each face `f` that had `v` as a
corner is rewritten so that the single corner vertex `v` is replaced by the
**two ring verts** of `f`'s two edges that met at `v`.

> **"Rewritten" is a statement about the *result*, not the mechanism.** The
> operator does not mutate `f`'s loop cycle in place. It **constructs a new face**
> from the new corner list — through the *same* shared face-construction step every
> minted bevel face goes through, with `f` itself as the template — and `f` stays
> alive until every new and rebuilt face in the whole operation has been built,
> after which the originals are killed as a batch and then the beveled verts are
> freed (§5.2.1 fact (c), §6.3). This matters for two reasons and is easy to lose:
> the attribute blends of §5.2 read `f` **pre-bevel** as their donor (§5.2.1 fact
> (a)), and a face touching *two* beveled corners is rebuilt exactly **once**, with
> both corners already expanded. An in-place rewrite gets the topology right and
> the customdata systematically wrong.

### 6.1 The interior (closed-fan) case

For an interior vertex, every incident face `f_i` is bounded by two consecutive
incident edges `e_i` and `e_(i+1)` (§3.2). In `f_i`'s boundary loop the corner
sequence `… , prev, v, next, …` runs through `v` between the two neighbours on
those two edges — and **which neighbour is which is fixed by §3.2, not free**:
`f_i` is by definition the face that *leaves* `v` along `e_i`, so in `f_i`'s own
winding `next` lies on `e_i` and `prev` lies on `e_(i+1)`. The re-stitch replaces
the single `v` with the pair `r_(i+1), r_i` — in **that** order, which is the one
that keeps `f_i`'s winding, because each original edge survives with its `v`-end
re-pointed onto its own ring vert (§6.2's picture), so the ring vert adjacent to
`next` must be `next`'s own edge's ring vert, `r_i`:

```
   face f_i before:   ... prev --- v --- next ...
                                  /   \
                       (on e_(i+1))   (on e_i)      <- f_i LEAVES v along e_i

   face f_i after:    ... prev --- r_(i+1) --- r_i --- next ...
                                      \______________/
                                       the chamfer edge (r_i, r_(i+1)),
                                       shared with the cap face — and traversed
                                       here in DESCENDING ring order, which is
                                       why the cap, running ASCENDING (§5.1),
                                       crosses it the opposite way
```

So each interior incident face gains **one corner per disk step it spans** (one
extra vertex in its boundary) and one chamfer edge per step, and those chamfer
edges are the edges it shares with the cap face. In the ordinary case a face spans
exactly one step and so gains exactly one corner and one edge, `(r_i, r_(i+1))`.
The **one** exception in the whole of §3–§6 is the closed-fan wire host of §7.2.1:
a wire's ring vert is slotted between two spokes that *do* share a face, so that
face spans two steps — it picks up **three** ring verts and mints **two** chamfer
edges (traversed, in the host face's winding, `r_(i+1) → r_wire → r_i`, the same
descending sense as the ordinary one-step case). Everything else here is unchanged, including the
manifold conclusion: after the walk, every chamfer edge is on exactly two faces —
its incident face and the cap — so the result is manifold (§5.1).

### 6.2 The boundary (open-fan) case — the ring still closes, and it is still capped

When `v` lies on a mesh boundary, its incident edges form an **open** fan: two of
its spokes are boundary edges and the sector between them carries no face. The
tempting conclusion — "so the ring is an open chain and there is nothing to cap"
— is **wrong from valence 3 up**, and it is the single most expensive mistake an
implementor of this operator can make. It happens to be true at valence 2, which
is why it survives casual testing (a grid *corner* is valence 2; a grid *edge
midpoint* is valence 3).

**The rule.** The ring is the **disk cycle** of `v`, and a cycle has no ends. The
open fan does not open the ring — it merely means that one step of the ring, the
one that crosses the faceless **gap**, has no incident face to have built its
edge during the re-stitch. So:

- Every incident face is re-stitched exactly as in §6.1, each minting the chamfer
  edge of its own sector.
- The ring is then **closed** across the gap by one further edge,
  `(r_(n−1), r_0)`, which nothing has built yet.
- The whole ring — all `n` ring verts, the `n − 1` chamfer edges and the one gap
  edge — is **capped by an n-gon**, exactly as for an interior corner (§6.1).

Counts, therefore, are the interior counts: `+(n−1)` V, `+n` E, `+1` F (§2.3). At
valence 2 the "cap" would be a two-corner polygon and is not minted, the ring is
the single chamfer edge, and the deltas collapse to `+1 / +1 / +0` — the
degenerate case the old, wrong rule was accidentally right about.

**What the cap spans.** The cap is exactly the region the re-stitch cut away:
the union of the `n − 1` corner wedges (each rebuilt face's triangle
`r_i, v, r_(i+1)`), closed off across the gap by the straight chord
`r_(n−1) — r_0`. Traversed as a polygon, its boundary is "chamfer, chamfer, …,
chamfer, chord". Because the chord replaces the two-segment path
`r_(n−1) → v → r_0` along the boundary, the boundary of the mesh is itself
chamfered at `v`: it leaves the old boundary line and cuts the corner. When the
two boundary spokes are collinear (the common case: a vertex in the middle of a
straight boundary run) the chord lies *on* the old boundary line and the cap is
degenerate-free and flush; when they meet at an angle, the chord cuts across the
boundary corner and the mesh's outline changes there — that is intended.

```
   BOUNDARY VERTEX v, valence 3. Spokes e_0, e_1, e_2 in disk order; faces
   f_0 (spanning e_0..e_1) and f_1 (spanning e_1..e_2). The sector from e_2
   back round to e_0 carries no face — that is the GAP.
   Drawn as seen from OUTSIDE the surface, so the disk order e_0 → e_1 → e_2
   runs CCW on the page: right, then up, then left.

   before:                        after:

           e_1                                  e_1   <- e_1 SURVIVES, its
            |                                    |    v-end re-pointed
            |                                    |    onto r_1
      f_1   |   f_0                             r_1
            |                         f_1'     /   \     f_0'
            |                                /  cap  \
   ---------v---------              ----- r_2 --->--- r_0 -----
   e_2             e_0                    e_2         e_0
                                     (e_0 and e_2 survive too, re-pointed
        (gap below)                   onto r_0 and r_2)

   3 ring verts, 3 ring edges: the chamfers r_0—r_1 (minted by f_0's re-stitch)
   and r_1—r_2 (minted by f_1's), plus the chord r_2—r_0 across the GAP, which
   no face built and the CAP therefore mints. One triangular cap over all three.
   The cap is exactly the union of the two wedges (r_0,v,r_1) and (r_1,v,r_2).
   Delta: +2 V (3 ring verts − v), +3 E, +1 F.

   The arrow on the chord shows the cap's boundary walk, and it points the way
   the two rules of §5.1 — which are one rule — force it: the cap runs WITH the
   disk order, r_0 → r_1 → r_2 → r_0 (CCW on the page, so its normal comes out
   of the page, towards the viewer, i.e. OUTWARD), and therefore crosses every
   chamfer edge OPPOSITE to the face that shares it — f_0' walks r_1 → r_0 and
   f_1' walks r_2 → r_1, each descending, per §6.1. The chord r_2 → r_0 is the
   one leg the cap walks alone.
```

**Winding.** Unchanged from §5.1: the cap runs the ring in the disk order, wound
against the direction each re-stitched face traverses the chamfer edge it shares
with the cap. The gap edge is the one ring edge the cap does *not* share with a
face, so it ends up with a radial count of **1** — it is a new **boundary** edge
of the mesh, which is exactly right: a boundary corner must stay on the boundary.
Every chamfer edge still ends with radial count 2 (its face plus the cap), so the
surface is closed where it was closed and open where it was open.

**Multiple gaps — including the non-manifold corner, and this is measured.**
Nothing above depends on there being only one gap. A corner whose disk has several
faceless sectors closes **each** gap step with its own cap-minted edge and still
gets exactly **one** cap n-gon over the whole ring. Two shapes reach this:

- A **wire spoke sitting in a gap of its own** (§7.2.1's vertex-mode box).
- A **non-manifold corner whose disk holds two or more disjoint fans** — the
  bow-tie: two triangles meeting at a single shared vertex and sharing no edge.
  The corner is eligible (§2.1: manifoldness is an *edge*-mode precondition), and
  its disk order is a single ring even though its faces are not: the winding walk
  of §3.2 traverses a maximal chain of face-sharing spokes, stops when the chain
  runs out, **restarts** on the next unvisited spoke (§6.6.1), and the chains are
  concatenated into one cyclic order. Each chain's internal order is pinned by
  face-sharing; the **steps between chain ends are the gaps**.

  Asked directly, the reference agrees. Bow-tie corner, valence `n = 4`, two
  fans of two spokes each, so `s = 2` faced steps and `2` gap steps; offset 0.25.
  In: 5 V / 6 E / 2 F. Out: **8 V / 10 E / 3 F**, face sizes `[4, 4, 4]` — the
  two triangles each rebuilt one side larger (two quads), and **one quad cap** over
  all four ring verts, closing both gaps. That is §2.3's multi-gap row exactly:
  `+(n−1) = +3` V, `+n = +4` E (two chamfers minted by the re-stitch, two gap edges
  minted by the cap), `+1` F. Pinned by
  `bevel_vertex_multi_gap_bowtie_corner_gets_one_quad_cap_oracle`.

  > **One caveat, at three or more chains.** With exactly two chains the cyclic
  > order is fully determined: whichever chain the walk starts on, the ring is the
  > same cycle up to rotation, so the gap edges and the cap are invariant and a
  > whole-canonical A/B compare is sound. From **three** chains up, *which* chain
  > follows which is an artefact of the walk's start and of visit order — the same
  > freedom §7.2.1 documents for a wire's slot on a closed fan — so different chain
  > orders mint different gap edges. Counts and the cap's size are still invariant
  > (`n` ring edges, one `n`-gon cap); the *identity* of the gap edges is not, and
  > should not be hard-compared without matching the disk order exactly.

#### 6.2.1 The extreme case: a corner with no faces at all (the wire star)

Take the previous paragraph to its limit: a vertex whose spokes are **all** wires,
so that *every* step of its disk is a gap. Nothing about vertex bevel requires a
face (§2.1), and the reference does not decline such a corner — it bevels it, and
the general rule produces the answer with no special case:

- Each wire gets its own ring vert, slid along itself by the offset (§4), and the
  wire is re-pointed onto it (§8.3.0.4 — trivially, since a wire's own ring vert
  lies on it).
- No face is re-stitched, so **no** ring edge is minted by a re-stitch.
- For `n ≥ 3` the cap mints **all `n`** ring edges and closes the ring with an
  n-gon. The result is a free-floating polygon whose corners are the beveled ends
  of the wires — a triangle for a 3-wire hub, a quad for a 4-wire hub.
- For `n = 2` there is no cap, but the single ring edge `(r_0, r_1)` is **still
  minted** — and here it cannot come from a re-stitch, because there is no face.
  It is minted directly by the operator (the §5 pseudocode's `n == 2` branch).
  The two wires end up joined by a new wire edge; the hub is gone.
- The original hub vertex is freed like any other beveled corner (§5.1.1).

Count-wise this is just §2.3 with `s = 0`. Worked, at `offset = 0.25`, on a hub
at the origin with three wires to `(±1, 0, 0)` and `(0, 1, 0)` — 4 V / 3 E / 0 F
in, **6 V / 6 E / 1 F** out: three ring verts at `(±0.25, 0, 0)` and
`(0, 0.25, 0)`, the three wire stubs re-pointed onto them, three ring edges, and
one triangular cap. With only two wires (hub plus `(1,0,0)` and `(0,1,0)`, 3 V /
2 E / 0 F) the result is **4 V / 3 E / 0 F**: two ring verts, two re-pointed
wires, one new ring edge joining them, no face.

Every ring edge of a face-less star has radial count 1 (`n ≥ 3`, the cap on one
side and nothing on the other) or 0 (`n = 2`, the lone ring edge, which is a
**wire**). The `n = 2` case is the one §6.3's `edges.out` rule has to carve out:
that ring edge bounds *nothing* — no minted face, no rebuilt one — and is
nevertheless reported, where an ordinary chamfer edge that merely fails to touch
a minted face is withheld. (At `n ≥ 3` no carve-out is needed: the ring edges
touch the minted cap and are reported by the ordinary rule.) And because there is
no face to share an edge with, the cap's winding is unobservable here (§5.1).

### 6.3 Identity: the killed faces and the killed vertex

**The incident faces do not survive.** §6's blockquote said the re-stitch is a
*build-new*, not a mutate-in-place, and identity is where that stops being a
mechanism detail. Each incident original face `f` is **killed** — once every new
and rebuilt face in the whole operation has been constructed — and the polygon
standing in its place is a **new face with new identity**, built from `f`'s
expanded corner list with `f` itself (pre-bevel) as its template. The teardown, in
order (§5.2.1 fact (c)):

```
   0. analyse the TAGGED verts; UNTAG each one that fails the §2.1 eligibility
      test — it is not beveled, and must not be swept in step 5
   ... all new + rebuilt faces constructed ...
   4. kill the original incident faces (the batch collected while rebuilding)
   5. kill every TAGGED vertex — v and its fellow beveled corners
```

**Step 5 is a sweep over the *tagged* vertices, not a targeted free of `v` alone**
— so the tag state of *every* vertex in the mesh is part of this operator's
contract, and two clears keep the victim set honest:

- every vertex **minted** from `v` has its tag cleared at creation (§5.2.1 step 1),
  because the create-from-example mint copies `v`'s tag along with its block; and
- every **selected-but-ineligible** vertex has its tag cleared at step 0 (§2.1),
  because it will still be sitting in the mesh, tagged and un-beveled, when the
  sweep runs.

Drop the second clear and the operator **deletes** an isolated or single-edge
vertex that happened to be in the input set — geometry BMesh leaves untouched. With
both in place, the sweep's victims are exactly the vertices that have a bevel
record, and an implementation may assert that.

Structurally, `v` is loose by then — no loop references it and no edge remains
incident to it — so the free itself is the bare **free-of-loose-vertex** primitive
of §5.1.1, not an Euler join (the radial-edge guide does not yet document that
primitive explicitly).

**What "rebuilt" costs the rebuilt face.** Being minted from a template (§6.6
stage 1 — the create-from-example facility of [`../BMESH.md`](../BMESH.md) §13), a
rebuilt original comes out carrying the original's whole per-face attribute block,
its material slot, its cached normal, and **all its header flags except the
selection bit**. So a *selected* original face is rebuilt as an **unselected**
face, while its seam / smooth / hidden bits carry across. Selection is the only
per-face axis the rebuild loses; on every other axis a rebuilt original is
observationally its predecessor — same layers, same slot (§6.6 exempts survivors
from the `material` stamp, and stage 1's copy is a no-op for them since the
template *is* the face itself), same corners apart from `v` expanded into its
ring-vert pair. What it is **not** is the same element: "survivor" in §6.6's sense
means "keeps its own attributes", not "keeps its identity".

**What is surfaced as output — and the rebuilt faces are deliberately NOT.** The
output rule is *not* "everything I created". Per domain:

- **`verts.out`** — every **minted** vertex (ring, profile, patch-interior, apex).
  Simple: the operator flags each one at creation.
- **`faces.out`** — every **minted** bevel face (cap, strip, fills, patch) and
  **nothing else**. The **rebuilt** originals are *withheld*: although they are new
  faces by identity, the operator explicitly excludes them, so a caller that
  selects `faces.out` gets the bevel surface and not the re-stitched surround. This
  is a deliberate asymmetry between *identity* ("a new face") and *reporting* ("not
  one of the operator's results"), and an implementation that surfaces its rebuilds
  hands the caller a visibly larger selection than the operator does.
- **`edges.out`** — **an edge is reported iff it is incident to at least one minted
  bevel face.** Not "every edge I created": the withholding of the rebuilt faces is
  paired with a withholding on edges, in the same step. When the operator rebuilds
  an original face it walks that face's edges and *drops* from the edge output every
  one that touches no minted face. The withholding is therefore driven **entirely by
  the rebuilt faces**: an edge can only be dropped if some rebuilt face walks it. (The
  lone exception is the ring of a **face-less beveled vertex** — a wire star, §6.2.1 —
  at valence 2, where there is no cap *and* no rebuilt face, so the ring edge bounds
  nothing whatsoever and no rebuild walk ever gets the chance to withhold it. It *is*
  reported. Read the exception narrowly: the discriminating property is the **vertex**
  being face-less, not the ring edge merely failing to touch a *minted* face — the
  valence-2 §6.2 boundary corner below is precisely a case where the chamfer edge
  touches no minted face and is nonetheless **withheld**, because it does bound the
  rebuilt original. In particular a **wire spoke** re-attached by §8.3.0.4 is **not**
  reported either — it is incident to no minted face, and it is not even a new edge,
  merely a re-pointed one.)

**That edge rule has a visible consequence on the *valence-2* boundary case (§6.2),
and it is easy to mistake for a bug.** Bevel one **corner** vertex of an open grid at
`segments = 1`: the corner has two incident edges, so its ring has two boundverts —
below the minimum for a cap — and **no cap face is minted** (this is the valence-2
degenerate case of §2.3, *not* a general property of boundary corners: the valence-3
boundary vertex next door along the same edge **is** capped). The single chamfer
edge spanning the two ring verts is therefore created only as a side-effect of
rebuilding the one incident original face, and it touches **no minted face**. So it
is withheld — and *this* is why the exception above is scoped to a face-less **vertex**
and not to a face-less edge: the corner here does have incident faces, its chamfer edge
does bound the rebuilt original, and the exception must not fire for it. The operator
returns:

```
   verts.out : the 2 ring verts
   edges.out : EMPTY          (the chamfer edge touches no minted face)
   faces.out : EMPTY          (no cap was minted; the rebuilt original is withheld)
```

An implementation that reports "the edges I created" hands back one edge here where
BMesh hands back none.

> **Track "is an output" on a different marker from the kill-sweep tag.** Read
> literally, "the ring verts are surfaced in `verts.out`" and "clear the tag on
> every minted vert" (§5.2.1 step 1) look like a contradiction. They are not: BMesh
> accumulates the output sets on a *separate* per-element marker (an operator-local
> flag, distinct from the tag header flag) and only *at the very end*, after the
> kill sweep has already run, re-projects that marker onto the tag so the BMOP's
> output slots can be harvested from it. In other words the tag means "kill me"
> during the run and "I am an output" after it. A loopmesh implementation is under
> no obligation to reuse one bit for two jobs and should not: keep an explicit
> output set (or a second flag) for the reporting, and reserve the kill-sweep tag
> for the verts to be freed. If you *do* fuse them, the ordering is not negotiable —
> the output marks may only be written into the tag after step 5.

None of the original geometry outside `v`'s one-ring is touched, so the operation
is local and composes by simple addition when several **non-adjacent** verts are
beveled in one call. When two beveled verts share an edge their one-rings overlap
on that edge; the surgery for that case is §6.4 (and the offset-reduction that
keeps the two rings from colliding when the offset is large is `clamp_overlap`,
§4.4). A face touching *two* beveled corners is killed once and rebuilt **once**,
with both corners already expanded — a consequence of the deferred-kill schedule,
and one an incremental in-place rewrite gets wrong.

### 6.4 Adjacent corners: two beveled verts sharing an edge

§3–§6.3 specify the surgery for **one** beveled vertex in isolation, where every
incident edge has exactly one beveled endpoint. This subsection lifts that to the
case where **two** beveled verts `a` and `b` share an original edge
`E = {a, b}`, so `E` has *both* endpoints beveled. This is the topology the
`clamp_overlap` contrast pins (§4.4.3, cube verts `0`/`1` on edge `{0,1}`), and
it is the first place the "purely local, deltas just add" framing of §2.3 breaks
down — the two corners' one-rings overlap on `E`, and the face(s) straddling `E`
belong to *both* corners at once.

The governing principle is a **separation of placement from surgery, against the
original mesh**. Both corners' ring verts are placed first, each read off the
*original* edge geometry; only then is any face cut. This is what keeps the two
corners independent despite sharing `E`: neither corner's surgery is allowed to
run before the other corner has captured the geometric basis (the original
direction and length of `E`) that its own placement depends on.

#### 6.4.1 The shared edge yields two ring verts on the original edge

Edge `E = {a, b}` is, from `a`'s point of view, just one of `a`'s incident edges
— it gets a ring vert `r_a` slid back from `a` toward `b` by `a`'s slide distance
`d_a` (§4). From `b`'s point of view `E` is likewise one of `b`'s incident edges,
giving a ring vert `r_b` slid back from `b` toward `a` by `d_b`. So the single
shared edge produces **two** ring verts, one owned by each corner:

```
   original edge E:        a *======================* b
                             |<--- d_a -->|    |<-- d_b -->|
   ring verts placed:       a *----------r_a    r_b-------* b
                                         \________/
                                       the surviving inner segment of E
```

The non-negotiable requirement: **both `r_a` and `r_b` are measured from the
original edge `E`** — its original endpoints `a`, `b` and original direction
`normalize(b − a)`. `r_a = a + normalize(b − a)·d_a` and
`r_b = b + normalize(a − b)·d_b = b − normalize(b − a)·d_b`. An implementation
that beveled `a` to completion *first* — cutting `a`'s corner, re-pointing `E`'s
`a`-end onto `r_a`, and thereby replacing the edge `{a, b}` with a shorter edge
`{r_a, b}` — would then place `r_b` by sliding along that *recreated, shortened*
chamfer edge, measuring `d_b` from `r_a` instead of from the original `a`. That
yields the wrong position for `r_b` (and a wrong inner-segment length). The fix
is structural, not numeric: **place every ring vert of every beveled corner
before performing any corner's face surgery.** Concretely, gather each beveled
vertex's local frame (its disk-ordered incident edges, their far endpoints, and
the resulting slide distances) up front while the mesh is still pristine, place
all ring verts, and only then walk the faces (§6.1) and build the caps (§5). With
that ordering, `E`'s original `a`→`b` direction and length `L = |b − a|` are
still readable when `r_b` is placed, because nothing has yet re-pointed `E`.

When `clamp_overlap` is off and `d_a + d_b > L`, the two ring verts **cross past
each other** along `E` (`r_a` lands beyond `r_b`), producing a self-overlapping
inner segment — the §4.4.3 unclamped case; at `offset = 1.5` on the cube this is
`r_a = (−0.5, −1, −1)` past `r_b = (0.5, −1, −1)`. With `clamp_overlap` on, the
effective offset is reduced so `d_a + d_b ≤ L` and the two verts never cross
(§4.4.2).

#### 6.4.2 The clamped degenerate: collapse to a coincident pair, not a merge

The boundary case is `d_a + d_b == L` exactly — the offset clamped right to the
collision point (§4.4.2's `edge_collision_offset`). Then `r_a` and `r_b` land at
the **same point** on `E`. On the §4.4.3 cube example with the clamp engaged
(`offset = 1.5`, effective offset `1.0`, `L = 2`, `d_a = d_b = 1.0`) both verts
land at the shared-edge midpoint `(0, −1, −1)`.

This is a *coincident pair of two distinct ring verts*, **not** a single merged
vertex. The clamp reduces the slide distances so the two rings just touch; it
does **not** add a topological merge step that would weld `r_a` and `r_b` into
one. Each corner still owns its own ring vert at that point:

- `r_a` remains a vertex of `a`'s ring and `a`'s cap;
- `r_b` remains a vertex of `b`'s ring and `b`'s cap;
- the surviving inner segment of `E` between them has length **zero** — a
  degenerate (zero-length) edge connecting two coincident verts.

So the clamped-collapse result has two coincident verts joined by a zero-length
inner-segment edge, each participating in its own corner's surgery exactly as in
the non-collapsed case. (BMesh's later mesh-cleanup passes may weld coincident
verts, but that welding is *not* part of the bevel surgery itself and is outside
the kernel-operator contract this guide pins — the operator's own output is the
coincident pair.) Pinning whether the two are one shared vertex or two coincident
verts is exactly the question the §4.4 A/B scaffold's canonical comparison
answers against the oracle; the surgery rule is "two coincident verts, zero-length
inner segment."

#### 6.4.3 Re-stitching a face with two adjacent beveled corners

A face `f` that has `E = {a, b}` on its boundary has **both** of `f`'s corners at
`a` and `b` beveled. The §6.1 re-stitch rule still applies, *per corner,
independently*: it is applied once at `a`'s corner and once at `b`'s corner,
walking `f`'s boundary loop a single time and swapping each beveled corner vertex
for the appropriate pair of that corner's ring verts.

The subtlety is what happens to the loop edge `E` that sits **between** the two
beveled corners. At `a`'s corner, the two incident edges of `f` are `E` and `f`'s
*other* `a`-edge; `a`'s corner is replaced by `r_a` (the ring vert of `E`) and
the ring vert of that other edge, with a new chamfer edge between them (§6.1). At
`b`'s corner, symmetrically, `b` is replaced by `r_b` (the ring vert of `E` from
`b`'s side) and the ring vert of `f`'s other `b`-edge, with `b`'s chamfer edge
between *those*. The boundary edge `E` itself, which connected `a` to `b`, now
connects **`r_a` to `r_b`** — it is the **surviving inner segment**. So `f`'s
boundary, around the `E` side, goes:

```
   f before, around the E side:

       ... prevA --- a ======= b --- nextB ...
                     |    E    |
                  (a's other  (b's other
                   f-edge)     f-edge)

   f after re-stitch (both corners cut):

       ... prevA --- r_a' --- r_a ----- r_b --- r_b' --- nextB ...
                       \_______/   \_____/   \_______/
                     a's chamfer   surviving   b's chamfer
                        edge       segment of    edge
                                    E (r_a–r_b)

   where r_a' = ring vert of a's other f-edge,
         r_b' = ring vert of b's other f-edge.
```

So **`E` survives** as the segment `r_a`–`r_b`. It is *not* destroyed and rebuilt;
it keeps the original edge's identity (and any per-edge attributes), simply
re-pointed at both ends from `{a, b}` to `{r_a, r_b}`. Each corner's chamfer edge
(`r_a'`–`r_a` and `r_b'`–`r_b`) is a fresh edge minted by that corner's §6.1
re-stitch, exactly as in the isolated case; the surviving segment sits *between*
the two chamfer edges and is the one piece of `f`'s `E`-side boundary that is
shared geometry rather than newly minted. The surviving segment keeps `E`'s
per-edge customdata because it *is* `E` re-pointed; each fresh chamfer edge takes
its per-edge customdata by inheritance from an original incident edge, per §6.5:
**the donor is that rebuilt face's winding-outgoing original edge at the corner
in question** (§6.5.1) — *not* the owner of whichever endpoint the boundary walk
reaches first.

Read it straight off the diagram above, and note that the two corners of the
*same* face answer differently:

- At **`a`**, `f` arrives along `a`'s other `f`-edge (from `prevA`) and *leaves*
  along `E`. So `f`'s winding-outgoing edge at `a` is **`E`**, and `a`'s chamfer
  edge `r_a'`–`r_a` inherits **`E`'s** per-edge block.
- At **`b`**, `f` arrives along `E` and *leaves* along `b`'s other `f`-edge. So
  `f`'s winding-outgoing edge at `b` is **that other edge**, and `b`'s chamfer
  edge `r_b`–`r_b'` inherits **its** block — not `E`'s.

The asymmetry is not a special case for shared edges; it is the winding-outgoing
rule applied twice in one face. `E` donates at whichever endpoint `f` *leaves*
along `E`, and at the other endpoint `f` merely arrives along it. When `E` is
manifold, the **other** face straddling it traverses `E` in the **opposite**
direction — that is just the consistent-winding condition that gives the surviving
segment its radial count of 2 — so *that* face's chamfer picks up `E`'s block at
the *other* endpoint. `E`'s block therefore does reach one chamfer at each of `a`
and `b`, but in a **different face** at each.
This is the same endpoint flip that §7.7.3 regime 1 turns into a rule for edge
bevel.

When `f` is the *only* face straddling `E` from the relevant side, this is the
whole story. When `E` is an interior (manifold) edge with two incident faces,
**both** incident faces are re-stitched this way; each keeps `E` (as `r_a`–`r_b`)
on its boundary, so the surviving segment ends with radial count 2 — the two
re-stitched faces — exactly the manifold condition (§5.1). In the clamped-collapse
degenerate (§6.4.2) the surviving segment has zero length, but it is still a real
edge on both faces' boundaries; the topology is unchanged, only the geometry
degenerates.

#### 6.4.4 Cap interaction across the shared edge

§5.1 builds each corner's cap over that corner's ring, sharing each chamfer edge
between the cap and the one incident face that re-stitch §6.1 cut. With two
adjacent beveled corners the question is whether the two **caps** interact across
`E` — and the answer is **no, the caps are independent**.

`r_a` belongs to `a`'s ring and `r_b` to `b`'s ring; they are *different* ring
verts on *different* caps. The surviving inner segment `r_a`–`r_b` is **not** a
chamfer edge of either cap — it is the re-pointed original edge `E` (§6.4.3),
which lives on the re-stitched **faces** that straddled `E`, not on either cap.
Each cap's boundary is built only from *its own* corner's ring verts:

- `a`'s cap is bounded by `a`'s ring verts, including `r_a` but **not** `r_b`;
- `b`'s cap is bounded by `b`'s ring verts, including `r_b` but **not** `r_a`.

Concretely, walking `a`'s cap around to `r_a`, the cap edge leaving `r_a` is one
of `a`'s *own* chamfer edges (`r_a` to the next vert in `a`'s ring), shared with
one of `a`'s re-stitched incident faces — never the `r_a`–`r_b` segment. So the
two caps **do not share an edge** and there is **no connecting fill face** between
them: they are two separate cap polygons that happen to have their nearest verts
(`r_a` and `r_b`) joined by the surviving segment of `E`, which belongs to the
re-stitched original faces. The chamfer-endpoint that §5.1 assumed "lies on
exactly the incident face + the cap" still does — for each cap's *own* chamfer
edges. The `r_a`–`r_b` segment is simply a different kind of edge (a re-pointed
original edge on two original-face remnants), not a chamfer edge, so §5.1's
two-faces-per-chamfer-edge invariant is untouched.

Putting §6.4.1–§6.4.4 together, the adjacent-corner surgery is: **place both
rings from the original mesh first (§6.4.1); re-stitch each straddling face on
both corners, keeping `E` as the surviving `r_a`–`r_b` segment (§6.4.3); build
each corner's cap over its own ring only (§6.4.4); and, if the offset clamped to
the collision point, accept `r_a` and `r_b` as a coincident pair joined by a
zero-length `E` (§6.4.2)** — no merge, no connecting face, no recomputation of
either corner from the other's chamfer.

### 6.5 Per-edge customdata on the new edges (single-segment vertex bevel)

§6.1–§6.4 specify *which* new edges appear and how they re-link. This subsection
specifies **what per-edge customdata each freshly-minted edge carries**, for the
single-segment vertex bevel. It is the rule that distinguishes "the chamfer edge
exists" from "the chamfer edge holds the right per-edge attributes" — the second
half of the parity contract once the canonical comparison captures per-edge
layers ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md), and §9's customdata
axis).

Two kinds of edge come out of a vertex bevel, and they get their per-edge
customdata two different ways:

1. **Surviving (re-pointed) original edges.** Each original incident edge `e_i`
   of `v` is **not** destroyed — it is re-pointed at its `v` end onto its ring
   vert `r_i` (§6.3; for a shared edge, re-pointed at *both* ends onto `r_a` and
   `r_b`, §6.4.3). A re-pointed edge keeps its identity, so it keeps its per-edge
   customdata **unchanged** — there is nothing to copy, the same edge record
   carries the same layer values from before the bevel to after. This is the
   §6.4.3 surviving-segment rule generalised to *every* incident edge: the
   shared edge `E` keeps its CD because it is the same edge re-pointed, and so
   does every single-beveled-endpoint incident edge.

2. **Freshly-minted chamfer / fill edges.** The new edges are the ring/chamfer
   edges `(r_i, r_(i+1))` that close each cut corner (§6.1) and bound the cap
   (§5.1). These edges did not exist before the bevel, so they have no prior
   value to keep — their per-edge customdata is **inherited from an original
   incident edge of `v`** by the rule below. Defaulting them to zero (rather
   than inheriting) is exactly the divergence the canonical CD comparison
   catches.

#### 6.5.1 The inheritance rule for chamfer / fill edges

Each chamfer edge is created while a re-stitched incident face is rebuilt
(§6.1): cutting face `f_i`'s `v` corner into the pair of ring verts `r_(i+1)`,
`r_i` (in that order — §6.1's descending corner run) mints the
edge `(r_i, r_(i+1))` between them, and the cap then adopts that same edge
(§5.1, share-don't-duplicate). The inheritance rule is stated against that
rebuild, because the rebuild is where the new edge first appears and where its
source is unambiguous.

Each ring vert has an unambiguous **owning edge**: the original incident edge of
`v` that it was slid along (§4). A face `f` incident to `v` has exactly *two* of
`v`'s edges on its boundary, so its rebuilt corner contributes exactly two ring
verts, owned by those two edges. The rule picks one of the two:

> **A freshly-minted edge in a rebuilt face's corner inherits the per-edge
> customdata of that face's _winding-outgoing_ original edge at `v`** — the edge
> along which `f`'s corner at `v` *leaves*, i.e. the one `f`'s loop at `v` points
> towards. (The other of the two, the edge the corner *arrives* along, is the
> winding-incoming one and is **not** the donor.)

"Winding-outgoing at `v`" is the same relation the disk walk is oriented by
(§7.6.2, *"The sense of the disk walk"*), so with the disk indexed in that sense —
`e_i → f_i → e_(i+1)`, which makes `e_i` the winding-outgoing edge of `f_i` at
`v` — the rule reads:

> **The chamfer edge minted in face `f_i`, running between the ring verts
> `r_i` and `r_(i+1)`, inherits the per-edge customdata of `e_i`.**

**Do not restate this as "the first endpoint of the new edge in the face's
boundary walk", and prefer not to say "leading" / "trailing" at all here.** The
two words are the trap: they name one position in the *disk fan* order and the
*opposite* position in the *rebuilt face's boundary walk*, so any sentence built
on them is ambiguous and half the time inverted. Walking `f_i`'s rebuilt boundary
in the face's own winding order visits the **winding-incoming** side's ring vert
`r_(i+1)` **first** and the **winding-outgoing** side's `r_i` **second** — so the
donor is the owner of the ring vert the boundary walk reaches *second*. Say
"winding-outgoing" and "winding-incoming"; they mean the same thing at every
site in this document, whichever order you happen to be enumerating in. The oracle is unambiguous here (a cube corner with a distinct value on each
of the three incident edges gives each of the three rebuilt faces its own outgoing
edge's value), and getting the endpoint the wrong way round rotates the three
chamfer values by one around the cap — a permutation, so counts and topology are
untouched and only a value-comparing canonical form catches it.

Implemented as a re-stitch that records, per rebuilt face, its winding-outgoing
`v`-edge and copies that edge's per-edge layers onto the new corner edge, this is
a single pass with no geometry of its own.

The same rule covers the **cap** edges without a separate step, because the cap
*adopts* the chamfer edges the re-stitch already built (§5.1): the cap mints no
new ring edge of its own on an interior fan, so every cap edge already carries
the CD the re-stitch assigned it. The edges a cap mints itself are exactly the
**gap-step** edges (§2.3's table) — the closing edge of an open fan (§6.2), one
per gap on a multi-gap corner, and all `n` of them on a face-less wire star
(§6.2.1). A gap edge has no incident original face to inherit from, so it takes
a default per-edge block.

#### 6.5.2 Why the rule reproduces the A/B observation

The discriminating A/B case (§9's customdata axis) bevels the two adjacent cube
corners `0` and `1`, having tagged each cube edge with a distinct per-edge value
and the shared edge `{0,1}` with a marker value. After the bevel, each of the
three chamfer edges around a corner's cap carries the value of the rebuilt face it
was minted in — that face's winding-outgoing edge at the corner. The shared edge
`{0,1}` is the winding-outgoing edge at corner `0` of exactly one of corner `0`'s
three faces, and at corner `1` of exactly one of corner `1`'s, so `{0,1}`'s marker
value appears on exactly **one chamfer edge per corner fill** (plus, of course, on
the surviving re-pointed segment of `{0,1}` itself, §6.4.3). A default-fill
implementation instead leaves every chamfer edge at zero, which the
layer-capturing canonical comparison flags as a per-edge divergence at
otherwise-identical topology and position; an implementation that reads the
*incoming* edge instead of the outgoing one leaves the values **rotated by one**
around the cap, which the same comparison flags just as loudly. Copying each
rebuilt face's winding-outgoing `v`-edge's block onto the chamfer edge that face
mints is exactly what closes both gaps.

#### 6.5.3 Scope

This rule is the per-edge customdata story for the **single-segment** vertex
bevel only. It does **not** cover: per-loop / per-face customdata interpolation
across the chamfer (the loop-data interpolation hooks of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10, still part of
the §8 surface); the multi-segment vmesh edges (where one chamfer edge becomes a
run of profile edges and the owning-edge association is per-segment, §8); the
**edge**-bevel edges — the strip's longitudinal edges, the endpoint chains, and
the junction fill — which have their own donors and are specified in **§7.7**
(with the cross weld's extra donation in §8.3.0.3); or the seam / sharp **flag**
propagation (`mark_seam` /
`mark_sharp`, §6.7), which is a *contiguity-aware* variant of this copy — the same
owning-edge source, but with the flag suppressed where it would not be
continuous around the rebuilt face. The bare per-edge-CD copy here is the
foundational case those build on.

### 6.6 The `material` parameter — material index on the new bevel faces

§5–§6.5 specify *which* new faces a bevel produces (the cap, the edge-strip, the
junction patch) and how their per-edge customdata is set. This subsection
specifies the **material index** (the per-face material-slot number — BMesh's
`mat_nr`, the `material_index` per-face attribute in the loopmesh data model)
that each freshly-created bevel face carries. It is a leaf parameter on the
already-distilled single-segment surgery: it changes **no topology and no
placement**, only the material-slot value stamped on each new face. The rule
below governs every **newly-minted** bevel face — the vertex-bevel cap (§5), the
edge-bevel strip and endpoint fill (§7), the single-segment junction patch
(§7.6), and every §8 fill face — because material assignment is per-face and is
settled the moment each new face is constructed. **Re-stitched original faces are
exempt** from the parameter entirely. Read that exemption precisely, because §6.3
sharpened it: a re-stitched original *is* a newly-constructed face (the original is
killed and a new face is built from its expanded corner list), but it is
constructed with **itself, pre-bevel, as its template**, and stage 2 is
**suppressed** for it. So stage 1 copies its own block straight back — a no-op —
and no stamp follows. The result is a face carrying its own per-face block and its
own material slot, whatever `material` was (see the "two things stage 2 does not
reach" bullet at the end of this subsection, and §6.6.2's last row). "Survivor" in
this subsection therefore means **"keeps its own attributes"**, not "keeps its
identity" — and, per §6.3, it does not keep its selection bit either.

**`material` is not a two-regime switch. It is a single-field override applied
*after* an inherit that always happens.** This is the most important sentence in
the subsection, and the one an implementor is most likely to get wrong, because
the parameter's *name* and its `-1` sentinel both suggest an either/or. They are
not an either/or. Every new bevel face is minted through **one shared
face-construction step** (§6.6.1), and that step runs in two stages, in this
order:

1. **Stage 1 — inherit the whole per-face block from the representative.**
   Unconditionally, *whatever `material` is*. Each new face names a
   **representative adjacent original face** — one of the original faces the new
   face is built *next to*, chosen **per new face** from the originals local to
   the corner / edge / boundvert that face spans (§6.6.1) — and copies that
   face's **entire per-face attribute block**: every per-face customdata layer,
   **plus** the material-slot field, which is just one field of that block. There
   is no global inheritance source and no global default. The one exception is a
   face minted with **no representative at all**, which lands on the layer
   defaults (§6.6.1.3) — that is the *absence* of a donor, not a different
   regime of `material`.

2. **Stage 2 — stamp the material-slot field, if and only if `material >= 0`.**
   The single field `mat_nr` on the just-inherited block is overwritten with
   `material`. Nothing else on the block is touched: every other per-face layer
   still carries whatever stage 1 copied in. When `material < 0` (canonically
   `-1`) stage 2 does not run at all and the inherited slot survives.

So the sign of `material` decides exactly one thing: **whether the inherited
material slot survives stage 1 or is overwritten in stage 2.** It does *not*
decide whether an inherit happens.

The observable consequence, and the trap: with `material = 3`, a new cap face
adjacent to an original face carrying (slot `1`, some per-face tint `T`) comes
out as **(slot `3`, tint `T`)** — the explicit slot *and* the representative's
tint. The "stamp instead of inherit" reading — which would give (slot `3`,
*default* tint) — is wrong, and is only unobservable on a mesh that carries no
per-face customdata beyond the material slot. Do not use `material >= 0` as a
licence to skip the representative lookup.

Two things stage 2 does **not** reach:

- **Surviving (re-stitched, re-pointed) original faces are never
  re-materialised, under either sign.** They keep their own material and their
  own whole per-face block throughout, just as a re-pointed edge keeps its own
  per-edge customdata (§6.5 item 1). This holds even at `material >= 0`: the
  re-stitch's rebuilt face is exempt from stage 2 by construction (it is rebuilt
  *as if* `material` were `-1`, no matter what the caller passed), so a caller
  who paints the bevel with slot `3` does not repaint the surfaces around it.
  §6.6.2 records this as its own row.

  > **Carve-out — "exempt" is about the *per-face* stages only.** A re-stitched
  > original goes through the **same shared face-construction step** as every new
  > face: it is *built as a new face* from its new corner list, with **itself,
  > pre-bevel, as its template** (which is why stage 1 is a no-op for it — it
  > copies its own block back), and with stage 2 suppressed. But the step's
  > **per-corner per-vertex / per-loop blend** (§5.2.1 step 2) runs on it in full,
  > on **every** corner, with itself (pre-bevel) as the donor for every corner
  > (§5.2.1.1). Far from taking "neither stage" on that axis, the rebuilt faces are
  > the **last** writers of the ring verts and the **only** writers of the profile
  > verts (§5.2.1 fact (c), §5.2.4). Their idempotence on the *untouched* corners
  > is what makes them look inert (§5.2.1 property 3) — it is a property of the
  > blend, not an exemption from it. An implementation that skips the blend on
  > survivors gets the profile verts wrong at every `segments ≥ 2`.
- **Faces minted with no representative** skip stage 1 (they have nothing to
  copy from) but **still take stage 2**: default block, and slot = `material` if
  `material >= 0`, else the layer-default slot `0`. See §6.6.1.3.

#### 6.6.1 Choosing the representative adjacent face (the stage-1 donor)

Every new face inherits not just the material slot but the **whole face-attribute
block** of its representative original face (its per-face customdata, of which
`mat_nr` is one field — the same `BM_elem_attrs_copy` convention a
face-construction primitive uses when given a template face,
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10). **This
subsection is not scoped to `material < 0`.** It is stage 1 of §6.6, and stage 1
runs at every value of `material`; the sign of `material` only decides whether
the copied block's `mat_nr` field is subsequently overwritten (stage 2). Read
every "inherits" below as unconditional, and every reference to the resulting
*slot* as "unless `material >= 0` overwrote it".

Implementation consequence worth stating outright: **the representative lookup
cannot be gated on `material < 0`.** An implementation that skips the donor query
when an explicit slot was given will produce the right slot and the wrong
everything-else, and will only be caught by a fixture that carries a non-material
per-face layer.

**The one primitive every donor rule is expressed in: a boundvert's own
representative face.** Order the corner's incident edges into its **CCW edge
fan** — the cyclic sequence in which consecutive edges bound a common original
face, oriented counter-clockwise as seen from the corner's outward side (the same
walk that orders the ring-verts, §4 / §5.1; its *direction* is fixed by the
outward normal, so it is not a bookkeeping artifact — only its *starting edge*
is, §6.6.1.2). Two faces flank each fan edge `e`: the one **CCW-before** `e` (the
wedge between `e`'s predecessor and `e`) and the one **CCW-after** it. Call them
`prev_face(e)` and `next_face(e)`. Both have an equivalent winding-based
characterisation that is often easier to evaluate, and which ties this rule to
the one §6.5.1 already uses for edges:

> `next_face(e)` is the incident face whose **winding leaves `v` along `e`** (`e`
> is that face's winding-*outgoing* edge at the corner); `prev_face(e)` is the
> incident face whose **winding arrives at `v` along `e`** (`e` is its
> winding-*incoming* edge at the corner).

**A boundvert's representative face is `prev_face` of the boundvert's own edge.**
"Its own edge" is the **beveled** edge it sits on when it has one, and otherwise
the **unbeveled** edge that produced it. Both cases occur in **both affect
modes** — an unbeveled-leg boundvert is *not* a vertex-bevel-only phenomenon:

- **Vertex bevel** (`affect == VERTICES`): no edge is beveled, so *every*
  boundvert is an unbeveled-leg boundvert, one per incident edge.
- **Edge bevel** (`affect == EDGES`): a boundvert that starts a beveled leg takes
  that leg's edge. But a junction where only *some* legs are beveled also mints
  boundverts on the **unbeveled** legs — the terminal-endpoint fan of §7.5 gives
  each unbeveled leg its own boundvert, and this is exactly the §6.7.4
  configuration (two of three cube edges beveled). A miter split (§8.9) likewise
  leaves its first boundvert without a beveled edge of its own. For all of these
  the rule is the same: `prev_face` of the boundvert's (unbeveled) edge.

**The open-fan fallback.** `prev_face(e)` is the face whose winding *arrives* at
the corner along `e`. On the **first leg of an open fan** (§6.2) — i.e. at a
corner on the mesh boundary — no face arrives along that leg, so the primitive
degrades in a fixed order. The degradation exists **only in the unbeveled
clause**, and it can, because of a hard invariant of this operator:

> **A beveled leg always has both of its flanking faces.** The operator bevels
> only **manifold** edges (§1.2's slot table, §2.1), so a beveled leg carries
> exactly two incident faces; and at any corner whose face fan walks as a
> **single chain** — which includes *every* boundary corner, where the walk simply
> starts at one of the two faceless legs and runs through to the other — the walk
> resolves both flanking faces of every leg that is not itself a fan end. A
> beveled leg is never a fan end (a fan end has fewer than two faces). So on a
> fan-walkable input the beveled clause's *missing* fallback is **never
> exercised**, and in particular **a mesh-boundary corner does not exercise it**.

The one input that *can* defeat that invariant is a corner whose fan **cannot** be
walked as a single chain: a **non-manifold vertex**, where two or more face fans
meet at one point with more than one faceless gap between them. There the fan walk
**restarts**, and a beveled edge that heads a restarted run has no fan-predecessor
to share a face with — so its arriving face is unresolved and its boundvert yields
*no* representative. That, and not the mesh boundary, is the degenerate route into
the template-less mint of §6.6.1.3. (In **vertex** bevel a corner with faceless —
**wire** — legs is the same degeneracy, and can starve the unbeveled clause too:
vertex mode keeps wire spokes in the disk and gives each one its own ring vert
(§7.2.1), so a wire's ring vert is a boundvert with no flanking face to donate from.
This is vertex mode only — in **edge** mode a wire is not in the disk at all and
never mints a boundvert, so it cannot starve anything; its whole story is §8.3.0.4.)

```rust
fn representative_face_of_boundvert(bnd: BoundVert) -> Option<Face> {
    if let Some(beveled) = bnd.own_beveled_edge {
        // No fallback here — and none is needed: on any fan-walkable input a
        // beveled leg's arriving face always exists (invariant above). It is
        // `None` only at a fan-broken non-manifold corner, and the faces fed
        // from such a boundvert are minted template-less (§6.6.1.3).
        return prev_face(beveled);
    }
    if let Some(first) = bnd.first_edge {
        return prev_face(first)                        // the arriving face, if any
            .or_else(|| next_face(first))              // else the *departing* face
            .or_else(|| prev_face(bnd.last_edge));     // else the far end of the run
    }
    // A boundvert owning no edge at all (a miter split can produce one):
    // borrow from the neighbours — but only through the *previous* boundvert's
    // last edge. If that boundvert owns no last edge, the primitive gives up;
    // it does not fall through to the next boundvert on its own.
    let prev_last = bnd.prev.last_edge?;
    next_face(prev_last)
        .or_else(|| prev_face(bnd.next.first_edge?))
}
```

The fallback is what keeps an **open fan** (§6.2) donor-fed: at a corner on the
mesh boundary the first leg of the fan has no arriving face, and its boundvert's
representative is the face that *departs* along it instead. §6.6.1.1's closed-fan
walk-through says "the previous face always exists, so it always wins" — that is
a statement about the *closed* fan only; the chain above is the open-fan answer.

This single definition is what every donor rule below reduces to.

With that, the donor of each new-face kind:

- **Vertex-bevel cap (§5), junction patch (§7.6.3), endpoint / terminal fill
  (§7.5), and the odd-`segments` centre n-gon (§8.5).** These are the
  **ring-spanning** fills: one face whose corners are the whole boundvert ring.
  Their donor is the representative face of the **ring's first boundvert** — the
  boundvert the ring enumeration is anchored at. So the donor *is* pinned by a
  rule (`prev_face` of that boundvert's edge), but *which* boundvert is first is
  the fan's starting-edge choice, and that is the one genuinely
  non-reconstructable input: **§6.6.1.1** works the rule through for the cap and
  **§6.6.1.2** records the non-invariance, which applies to *all* the
  ring-spanning fills, not just the cap.

- **Edge-bevel strip quad (§7.1), and the profile-strip run that generalises it
  at `segments ≥ 2` (§8.2.2).** The strip runs along the beveled edge `E` between
  its two flanking original faces. Its donor is **`prev_face(E)` evaluated at the
  endpoint the strip is anchored on** — equivalently, and this is the useful
  form: **the flanking face whose winding traverses `E` *into* that endpoint**.
  The two flanking faces of a manifold edge traverse it in opposite directions,
  so this names exactly one of them. Unlike the ring-spanning fills, **no fan
  anchor enters** — `prev_face(E)` is fixed by the fan's *direction*, which the
  outward normal determines. The only bookkeeping input is *which endpoint of `E`
  the strip is anchored on*; the operator uses the edge's **stored first
  endpoint** (an edge is an ordered pair internally, even though its topology is
  a set). Two engines that create edge `{a, b}` in the same vertex order — which
  a fixture built the same way on both sides does — agree on that endpoint and
  therefore on the donor. This is a materially weaker dependence than the fan
  anchor of §6.6.1.2, and it is why the strip donor is stated here as a rule
  rather than parked as unassertable; §6.6.1.2 spells out the difference. At a
  multi-segment strip the *same* flanking face donates to every quad strictly on
  its side of the centre line, with the far-side face donating to the quads
  strictly on the other side (§8.2.2). At **odd** `segments` one quad *straddles*
  the centre line and belongs to neither half; seam-free, its donor is the **near**
  flanking face — the same `prev_face(E)` the `segments = 1` quad takes, not the
  far face its past-the-midpoint position suggests. §6.6.2 states this explicitly,
  because it is the one donor that cannot be read off the near/far split.

- **Per-sector [V-ADJ] grid faces (§8.5) and the inner-miter ring (§8.9.3).**
  Each grid face lies in one boundvert's sector. **No anchor enters** — sector `i`
  is donated to from the neighbourhood of boundvert `i` whatever the ring
  enumeration started from — but *which* boundvert's rep it takes is
  **affect-mode-specific**, and there is one exception inside the sector:

  - **Edge bevel** (`affect == EDGES`): the sector's faces take **that sector's
    own** boundvert's rep. **Exception — the centre column at odd `segments`.**
    The column of grid faces that meets the centre n-gon (`k == segments/2`,
    §8.5) does *not* automatically take the sector's own rep. It takes it only
    when the sector's boundvert **has a beveled edge of its own** *and* that edge
    is **not an interpolation seam**. Otherwise — the boundvert has no beveled
    edge (an unbeveled leg, §6.7.4 / §7.5, or a miter-split boundvert, §8.9), or
    its edge *is* an interpolation seam — the whole centre column's donor is the
    **§6.6.1.4 tie-break winner between this boundvert's rep and the *next*
    boundvert's rep**. This is still anchor-free (the two candidates are named
    positionally); it is the *pick between them* that goes through the tie-break.
    The rest of the sector's grid is unaffected.
  - **Vertex bevel** (`affect == VERTICES`): the sector's faces take the
    **next** boundvert's rep — `bnd.next`'s, not `bnd`'s. Reading the edge-bevel
    rule here is an off-by-one that lands the wrong donor on any
    material-straddling corner. (The lone qualification is the sector's
    diagonal band, where a corner of the quad interpolates from *this*
    boundvert's rep when its edge is not a seam; that affects per-loop
    interpolation, not the face's inherited block, whose donor stays the next
    boundvert's rep.)

- **Re-stitched original faces (§6.1 / §7.1).** For the *per-face* block: not
  donors' business — they keep their own whole block (§6.6, "two things stage 2
  does not reach"). For the **per-corner** blend of §5.2.1 they emphatically *are*
  donor-fed: their donor is **themselves, pre-bevel**, on every corner. See §6.6's
  carve-out.

- **The §8.3 CUTOFF fill.** No donor at all — see §6.6.1.3.

**One override sits on top of all of the above.** When the corner (or, for the
strip and the centre column, the beveled edge itself) carries an **interpolation
seam**, the positional donor is displaced by a **deterministic tie-break** among a
positionally-named candidate set. That override is §6.6.1.4. Two things about it
that an implementor working from this subsection must not get wrong:

- An **interpolation seam is not only a UV discontinuity.** An incident leg for
  which **the corner's fan walk yields no arriving face or no departing face**
  counts as an interpolation seam **unconditionally**, on any mesh, textured or
  not, with no reference to any customdata layer (§6.6.1.4). A **mesh-boundary
  leg** always satisfies that. So **every corner that touches the mesh boundary
  routes its ring-spanning fill through the tie-break**, even on a plain
  untextured cube-like fixture. An implementation that applies §6.6.1's positional
  ring-spanning rule at such a corner takes the **wrong** donor whenever the
  candidates differ. (A *non-manifold* leg is **not** covered by this clause
  unless the fan walk actually failed on it — see §6.6.1.4.)
- The override is **scoped per new-face kind**, not applied wholesale: it reaches
  the ring-spanning fills (corner-level test), the **centre quad** of an
  odd-`segments` strip and the single strip quad at `segments = 1` (edge-level
  test), and the **centre column** of an odd-`segments` [V-ADJ] sector. It reaches
  **no** strip face at even `segments` and no non-centre grid face at all. §6.6.2
  scopes it row by row.

For parity the load-bearing facts are: (a) the source is an **adjacent original
face**, never a global default and never material slot 0 unless an adjacent face
actually uses slot 0 — *except* at the fills of §6.6.1.3, which are minted with
no donor at all and therefore *do* read the layer defaults; and (b) the choice is
**stable per new face**, so a
uniformly-materialed input yields a uniformly-materialed result and a material
boundary running into the beveled region is reflected in which new faces pick up
which slot. On a mesh whose relevant original faces all share one material — the
common case — every representative carries that one material, so every new face
inherits it and the per-face tie-break is unobservable. The tie-break only
becomes observable when the beveled region straddles a material boundary, i.e.
when the corner's incident faces carry *different* slots.

##### 6.6.1.1 The representative face for the single-segment vertex cap

This is the ring-spanning rule of §6.6.1 worked through on its simplest instance;
what it establishes about the fan anchor carries verbatim to the junction patch,
the endpoint fill, and the odd-`segments` centre n-gon.

The vertex cap (§5.1) is the single n-gon that closes the ring of new ring-verts
after a corner `v` is sliced off. This subsection derives its donor on the
**closed** fan, which is the case with the most structure to exploit; §6.6.1.1's
open-fan fallback extends it to a **boundary** corner, which — from valence 3 up —
also has a cap (§6.2). A **face-less** corner (§6.2.1) has no incident original
face at all and therefore no donor: its cap is minted **template-less**, with a
default per-face block (the regime of §6.6.1.3), and an explicit `material >= 0`
still stamps the slot afterwards. It inherits the
**whole face-attribute block** of one specific incident original face of `v`
(stage 1 of §6.6 — at *every* value of `material`; if `material >= 0` the slot
field of that block is then overwritten, and the rest of it is not), selected as
follows. The selection is expressed entirely in terms of the operator's own
per-corner frame:

1. **Order `v`'s incident edges into the corner's CCW edge fan.** Take the
   surface edges meeting at `v` (the cube corner has three) and arrange them into
   a single cyclic sequence `e[0], e[1], …, e[k-1]` in which *consecutive* edges
   bound a common original face — the same disk/fan walk that orders the ring-verts
   and the cap's corners (§4, §5.1). The walk is oriented **counter-clockwise as
   seen from the corner's outward side** (the side the averaged incident-face
   normals point toward); if the face-sharing chain comes out clockwise, reverse
   it. After this step, the face lying *between* `e[i]` and `e[i+1]` in the fan is
   well-defined for every adjacent pair, and the fan closes up (the face between
   `e[k-1]` and `e[0]` exists too, because the corner is fully interior).

2. **Anchor the fan at its head edge `e[0]`.** The fan is a cycle, so it has no
   intrinsic "first" element from geometry alone; the operator picks a head edge
   `e[0]` to start the walk from (see §6.6.1.2 for what determines it). Every
   boundvert/ring-vert of the cap is then enumerated in fan order starting from
   the boundvert that `e[0]` produces.

3. **The cap inherits the face that sits CCW-*before* the head edge.** The cap's
   representative is the **"previous" original face of the head edge** — the face
   that lies between the *last* edge of the fan and the head edge, i.e. the face
   on the trailing (clockwise) side of `e[0]`. Equivalently: of the corner's `k`
   incident faces, the winner is the one bounded by the `(e[k-1], e[0])` pair, not
   the one bounded by `(e[0], e[1])`.

```
   (viewed from outside the corner; ⊙ = outward normal, out of page)

       e[0]                       e[k-1]
          \                       /
           \      f_prev         /        f_prev (WINNER) = original face
            \   (top wedge)     /                            between e[k-1] and e[0]
             \                 /
              \               /
                  (v) ⊙
                   |
          f_next   |   f_third            f_next  = face between e[0] and e[1]
        (left      |      (right          f_third = face between e[1] and e[k-1]
         wedge)    |       wedge)
                   |
                 e[1]

   Three edge spokes only (k=3): e[0] upper-left, e[k-1] upper-right,
   e[1] straight down. The labeled walk e[0] -> e[1] -> e[k-1]
   sweeps counter-clockwise on the page (consistent with ⊙ out of page).
   The WINNER f_prev is the face on the "previous" (trailing) side of the
   head edge e[0] -- the wedge bounded by (e[k-1], e[0]).
```

The reason the cap takes the *previous* face rather than the *next* one is purely
the face-construction convention: when the cap n-gon is built from its corner
list, the example/template face it copies its whole attribute block from is the
representative of the **first** boundvert in that list, and that first boundvert's
representative — for a corner where no edge is itself beveled — is the previous
face of its own arriving edge. In the **closed** fan the previous face always
exists, so it always wins and the fallback chain of §6.6.1 never engages. The
**open** fan is a different story on two counts: the first leg of the fan has no
arriving face (so the fallback *does* engage — see §6.6.1's `representative_face_of_boundvert`),
**and** a boundary leg is an interpolation seam by definition, which routes the
cap's donor through §6.6.1.4's tie-break rather than through this positional rule
at all. Everything below in this subsection is therefore about the interior,
seam-free corner.

**Worked example — the decorated cube corner.** Bevel vertex `v0` of the cube
fixture (corner at `[1,-1,-1]`), whose three surface edges are `e01` (to
`[-1,-1,-1]`), `e03` (to `[1,1,-1]`), `e04` (to `[1,-1,1]`), with incident faces
front = between `e01` and `e03`, left = between `e03` and `e04`, bottom = between
`e04` and `e01`. Decorate front/left/bottom with three *distinct* material slots.
With the CCW fan anchored so the head edge is `e03`, the previous face of `e03`
(the face on its trailing side, between `e01` and `e03`) is **front** — so the cap
inherits front's slot, not left's and not bottom's. Anchoring at `e01` instead
would make the cap inherit bottom; anchoring at `e04` would make it inherit left.
That last sentence is the whole subtlety, and §6.6.1.2 is about it.

##### 6.6.1.2 What the ring-spanning donors are *not* invariant to — known divergence

**Scope: every ring-spanning fill.** This subsection is *not* about the cap
alone. It applies to each new-face kind whose donor is the representative face of
the ring's **first** boundvert — the vertex cap (§5), the single-segment junction
patch (§7.6.3), the endpoint / terminal fill (§7.5, and the poly fills of
§8.3.0.1 / §8.3.0.2 built from it), and the odd-`segments` centre n-gon (§8.5).
It does **not** apply to the strip quad (§7.1 / §8.2.2) or to the per-sector
[V-ADJ] grid faces (§8.5) and inner-miter ring (§8.9.3): those name a boundvert
or an edge *directly*, so no ring anchor enters and their donors are pinned
outright by §6.6.1's rule.

The rule in §6.6.1 / §6.6.1.1 is fully determined *except for the choice of head
edge `e[0]`* (§6.6.1.1 step 2), which is what fixes the ring's first boundvert.
The head edge is whatever edge the operator happens to visit
first when it gathers `v`'s incident edges — the head of the vertex's disk cycle.
That ordering is an **internal bookkeeping artifact of how the mesh was
constructed** (the sequence in which edges were inserted into `v`'s disk), not a
property of the corner's geometry or topology. Note what is *not* in question: the
fan's **direction** is pinned by the corner's outward normal (§6.6.1.1 step 1), so
`prev_face` / `next_face` are themselves well-defined; only the fan's *starting
point* floats. Two meshes that are identical up to
[mesh isomorphism](../MESH_COMPARISON.md) — same positions, same incidence, same
winding, same per-face materials — can disagree on which edge heads `v`'s disk,
and therefore disagree on which of the equally-adjacent faces a ring-spanning fill
inherits. All the candidate winners are genuine incident faces of `v`; they
differ only by a cyclic rotation of the fan anchor.

**Scope this pessimism carefully — it only bites at a seam-free corner.** The
anchor is read *only* when the corner has **no interpolation seam** at all; the
moment any incident edge is a seam the donor is taken by §6.6.1.4's tie-break
instead, and the anchor drops out of the picture. Since a **mesh-boundary leg
counts as a seam unconditionally** — the fan walk resolves no face on one of its
sides, and that alone is a seam, with no layer consulted (§6.6.1.4) — the
non-reconstructable regime is exactly: *a fully interior corner, all of whose
incident edges are loop-layer-contiguous.* A corner on the open edge of a plane or
grid is **not** in it — its donor is deterministic and hard-assertable. Everything
in the rest of this subsection is conditioned on the seam-free interior corner.

This makes the seam-free interior ring-spanning donor a **legitimately
non-reconstructable choice for an isomorphism-based parity check.** A consumer
that builds its own corner fan
will pick *some* incident face's slot — correct per the contract in §6.6 (an
adjacent original face, never a global default, never slot 0 unless adjacent) —
but it will only match a different engine's exact pick if it *also* reproduces
that engine's disk-head convention for the corner. The canonical form
([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)) deliberately does **not**
constrain element ordering, so it neither requires nor rewards reproducing the
disk head; the two engines can agree on every observable invariant and still stamp
different (but equally valid) slots on the cap or patch.

**Contrast with the strip quad's endpoint dependence.** The strip donor (§6.6.1)
keys on the beveled edge's *stored endpoint order* — also an internal artifact,
but a far tamer one. An edge's endpoint order is fixed once, at edge creation,
from the vertex order it was created with; it is not perturbed by subsequent
insertions the way a disk-cycle head is, and two engines fed the same fixture
build script create the same edge with the same endpoint order. So the strip
donor is stated as a **rule to reproduce**, while the ring-spanning donor is
stated as a **divergence to tolerate**. If a future canonical form ever grows an
edge-orientation axis, the strip rule becomes assertable outright; the
ring-spanning one would still not be.

Recommendation for parity tracking: treat the *specific donor* of a ring-spanning
fill under a material-straddling corner as a **documented known divergence**, not a
hard equality. What a parity check *can* soundly assert in this case is the
contract of §6.6 — the fill's slot is drawn from the multiset of `v`'s incident
faces' slots, and is never a default/zero unless an incident face uses it — rather
than which specific member of that multiset wins. An exact-match assertion is only
achievable if both engines are first made to agree on the corner's disk-head edge,
which is outside what the canonical form models and is not required for feature or
performance parity — **or** if the corner carries an interpolation seam, which
routes the donor through the tie-break of §6.6.1.4 and removes the *anchor* from
the picture.

Read that last escape hatch with §6.6.1.4's own caveat, though: the tie-break
removes the fan anchor, but it is **not** unconditionally isomorphism-invariant
either. Its leading key (the interpolation-layer component id) is itself
**face-enumeration-order dependent** whenever the candidate faces fall in
*different* interpolation components. The regime in which the tie-break is a
genuine isomorphism invariant — and the ring-spanning donor therefore hard-A/B
assertable — is the one where **every candidate face lies in the same
interpolation component**, so the leading key ties and the pick falls to the
remaining keys (selection flag, material slot, bounding-box centre), all of which
are invariants. That regime includes, importantly, **any mesh with no UV-class
loop layer at all** — where the component key is not even computed — which is
exactly where a **boundary-leg-seamed** corner lives. So the sharpest
hard-assertable pin available today is a **boundary-touching corner on an
untextured fixture**, not a UV-island corner.

##### 6.6.1.3 Template-less mints — the fills that pass no donor at all

§6.6.1 says every new face names a representative. **One class of fill does
not**, and the resulting faces land on the layer defaults. This is a real,
observable exception to the inherit rule, not a rounding error, and an
implementor who applies §6.6.1 uniformly will diverge from the operator.

**The general rule.** The stage-1 inherit is conditioned on a donor being
*supplied to the face-construction step*, not on a donor being *available in the
neighbourhood*. Every fill routine that mints faces hands the shared
face-construction step either a representative face, or a per-corner list of
donor faces (used for the per-loop interpolation of §5.2, whose first entry
doubles as the block donor), or **nothing**. When it hands nothing, no block is
copied and no per-loop interpolation runs: the face is minted **template-less**
and reads the **layer defaults** for every per-face layer, material slot `0`
included. Stage 2 still applies on top (§6.6), so:

```
    donor supplied?         material < 0                  material >= 0
    ---------------------   ---------------------------   ---------------------------
    yes (stage 1 runs)      donor's whole block           donor's whole block,
                            (slot = donor's slot)         slot overwritten = material
    no  (stage 1 skipped)   layer defaults                layer defaults,
                            (slot = 0)                    slot overwritten = material
```

Note the bottom-left cell: **slot `0` is reachable as a *default*, not as an
inherit.** On a mesh where no original face uses slot `0`, a slot-`0` output face
is the unambiguous fingerprint of a template-less mint — and is exactly what a
parity check should look for, because a "helpful" implementation that finds a
plausible adjacent donor anyway will produce a *non*-default block here and fail.

**Where it fires — and the strengthening worth stating loudly.** On **any input
whose beveled corners have walkable face fans** — which is every manifold input,
**boundary corners included** — the **[V-CUT] cutoff vmesh fill of §8.3** is the
**only** template-less site in the whole operator. Every other new-face site
resolves a representative: the beveled clause of §6.6.1's primitive is guaranteed
its arriving face by the manifold-beveled-edge invariant stated there, and the
unbeveled clause has its fallback chain. So "template-less" and "CUTOFF" are
interchangeable on well-formed input, and an implementation may treat a missing
donor anywhere else as a bug in its own fan walk.

The single residual route into a template-less mint elsewhere is the **fan-broken
non-manifold corner** of §6.6.1: where the corner's fan cannot be walked as one
chain, a beveled edge heading a restarted run has no arriving face, its boundvert
yields no representative, and a fill fed from it is minted template-less by the
same mechanism. That is a degenerate-input corner, not a fill kind — and note that
it is **not** the mesh boundary, which resolves normally.

Both of the cutoff fill's face kinds (§8.3.2) are affected:

- every **cut face** — the flat fold-down polygon of each sector, one per
  boundvert; and
- the **bottom face** over the corner ring, when the 3-way collapse (§8.3.4)
  does not remove it.

Both are minted with no donor: default per-face block, slot `0` unless
`material >= 0` stamps it. This is *not* because no adjacent original face
exists — the junction's originals are right there, and the ADJ fill (§8.5) at the
very same junction, at both parities of `segments`, finds and uses them
correctly. It is because the cutoff fill simply does not pass one. Read it as a
**quirk of the reference operator that parity requires you to reproduce**, not as
a principled statement that a cut face has no natural material; if a future
Blender version starts supplying a donor there, this exception disappears and
§6.6.1 becomes uniform again.

Every other new-face site named in this guide *does* supply a donor and *is*
covered by §6.6.1: the vertex cap (§5), the edge strip (§7.1) and its
multi-segment profile-strip generalisation (§8.2.2 / §8.3.0), the terminal fills —
fanned or whole (§7.5 / §8.3.0.1 / §8.3.0.2) — the single-segment junction patch
(§7.6.3), the multi-segment ADJ vmesh fill (§8.5) at even and odd `segments`
alike, the odd-`segments` centre n-gon (§8.5), and both miter fills — the
inner-miter ring (§8.9.3) and the outer-miter `PATCH` / `ARC` closures (§8.9.2 /
§8.9.5.3). The fan triangles a poly fill is split
into inherit through the split (the parent poly's block propagates to both
children, [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8), so
they need no donor of their own.

##### 6.6.1.4 The interpolation-seam override — when the donor is chosen by tie-break

§6.6.1 selects donors positionally (`prev_face` of an edge or of a boundvert).
There is **one situation where the operator abandons the positional rule** and
picks the donor by an explicit, fully deterministic **tie-break** among the
candidate faces instead: when the geometry it is filling straddles an
**interpolation seam**.

**What an interpolation seam is — and what it is not.** It is *not* the seam
*flag* of §6.7 (`mark_seam`'s bit). An **incident edge** of the corner is an
interpolation seam when either of two independent conditions holds:

1. **The corner's fan walk resolved no arriving face, or no departing face, for
   it.** This is the precise condition, and it is worth stating in exactly those
   terms rather than as "has fewer than two faces": the test reads the *fan's* two
   flanking-face slots for the leg (§6.6.1's `prev_face` / `next_face`), and fires
   when either is empty. It is a seam **unconditionally** then — purely
   topological, with no reference to any customdata layer whatsoever, firing on the
   plainest untextured mesh. Which legs satisfy it:
   - **Every mesh-boundary leg.** Always. The open fan's two end legs each have one
     empty side. This is the clause the untextured boundary pins rest on (§6.6.1.2,
     §6.6.2, §9).
   - **Legs at a fan-broken corner** — a non-manifold vertex whose fan walk restarts
     (§6.6.1). The leg heading a restarted run has no fan-predecessor, so its
     arriving side is empty.
   - **Not** a merely non-manifold *edge*. An edge with three or more faces does
     not "miss" a face; if the fan walk assigned it both an arriving and a departing
     face, this clause does **not** fire and the test falls through to condition (2).
2. **Its two flanking faces disagree on an interpolable loop layer.** This test
   short-circuits to "contiguous" — *not a seam* — the moment the mesh has **zero
   loop layers**, before any topology is examined. That short-circuit is why
   condition (1) is the only one that can fire on an untextured mesh. When at least
   one loop layer exists, the edge must first present **exactly two loops in
   consistent winding** (one per flanking face, running in opposite directions
   along the edge); an edge that fails that pairing — a **fan-resolved non-manifold
   edge** with three or more loops, or a pair of flanking faces wound
   inconsistently — is a **seam** on that ground alone, whatever its layer values.
   Otherwise, compare at *both* endpoints of the edge the two faces' loop values on
   every per-loop layer that carries *interpolable* (math-valued) data — UVs above
   all, but vertex colours and any other float-valued loop layer count too. Any
   disagreement makes the edge a seam. The archetype is an edge on a **UV-island
   boundary**.

   The corollary an implementor must not miss: **a fan-resolved non-manifold edge
   is a seam iff the mesh has at least one loop layer.** On a zero-loop-layer mesh
   it is *not* a seam — condition (2) never looks at it, and condition (1) does not
   fire on it.

Consequences worth internalising, because two of them invert the naive reading:

- **"No UVs ⇒ no seams" is false.** Condition (1) means **every corner that
  touches the mesh boundary is seamed** on *any* mesh. The terminal fill of an
  edge bevel on an open two-quad plane or a grid — one of the most ordinary
  fixtures there is — is a ring-spanning fill at a seamed corner, and takes the
  tie-break, not the positional donor. It is only the **fully interior,
  loop-contiguous** corner that stays positional.
- **A corner is seamed if *any* of its incident edges is** — beveled or not. A
  single seamed leg at a junction routes **all** of that corner's ring-spanning
  fills through the tie-break.
- **A vertex-level check exists too, but only for odd-`segments` vertex bevel.**
  There the corner is *additionally* declared seamed when the loops around the
  vertex disagree on an interpolable layer even though no single edge does (a
  discontinuity that only shows up as a fan-wide inconsistency). Edge bevel does
  not run this check.
- The **edge-level** form of the test — is *this* beveled edge a seam — is what the
  strip's centre quad (§8.2.2) and the [V-ADJ] centre column (§8.5) key on, as
  opposed to the corner-level "any incident edge" form used by the ring-spanning
  fills.

**The candidate set.** The tie-break does not range over "the corner's incident
faces" directly. For a **ring-spanning** fill at corner `v` it is built like this,
and the construction is part of the rule:

```rust
// Which legs contribute a candidate:
//   - edge bevel with >1 beveled leg at this corner: only the beveled legs
//   - edge bevel with exactly one beveled leg, or vertex bevel at odd
//     `segments`: every incident leg
let legs = if beveled_leg_count(v) == 1 || (affect == VERTICES && segments.is_odd()) {
    all_legs(v)
} else {
    beveled_legs(v)
};

let mut candidates = Vec::new();
for leg in legs {
    // Each leg first reduces its own two flanking faces to one, by the very
    // same tie-break: this is where `prev_face` stops being privileged.
    if let Some(winner) = tie_break(&[prev_face(leg), next_face(leg)]) {
        if !candidates.contains(&winner) && !degenerate_uv_image(v, winner) {
            candidates.push(winner);
        }
    }
}
tie_break(&candidates)          // second application: the donor
```

Two details in there matter. `degenerate_uv_image` drops a candidate whose UV
image of the corner's boundary collapses to (near-)zero area — it is applied
**only when a UV-class layer is present**, and if it eliminates *every* candidate
the first per-leg winner is used regardless. And `tie_break` is applied **twice**:
once per leg to pick between its two flanking faces, once over the survivors.

For the **strip's centre quad** and the **[V-ADJ] centre column** the candidate set
is just the two faces the fill sits between — the beveled edge's two flanking
faces, and the sector's own and next boundvert's reps, respectively — and
`tie_break` is applied once.

**The tie-break itself.** Compare candidates on the following keys, in order, and
keep the smallest; the first key that separates them wins. Nulls are not
candidates.

1. **Lowest interpolation-layer component id** (§6.6.1.4.1). **This key exists
   only when a UV-class (float2) loop layer is present *and* `segments` is odd.**
   In every other configuration — no UV layer, or an even segment count — it is a
   constant and **ties for every candidate**. Note the corollary: a *colour-only*
   discontinuity still marks the edge a seam (so the override fires) but leaves
   this key tied, because the component partition is computed from UV-class layers
   alone.
2. **Selected beats unselected.** This reads the candidate face's **own selection
   header flag** — the bit a fixture sets with `with_face_select` — not
   membership in the operator's input geometry. On an unselected-everything
   fixture it ties.
3. **Lowest material slot.** Note the direction: at a material-straddling seam the
   *smaller* slot number donates.
4. **Lowest bounding-box-centre z**, then **lowest x**, then **lowest y** — the
   geometric last resort. (Bounding-box centre = the midpoint of the face's
   axis-aligned extent, not the area centroid.)

If every key ties, the **first candidate in the order the set was built** wins;
that order is the corner's leg order, so a total tie re-introduces the fan anchor.
Faces with coincident bounding-box centres are the only way to reach it, so in
practice the tie-break is total.

###### 6.6.1.4.1 The component id — how the faces are numbered

Key 1 is the only key that is not a local property of the candidate face, and it
is the only one that is **not an isomorphism invariant**. It must be spelled out,
because "the components are numbered" is not implementable.

The partition itself is the obvious one: two faces are in the same component when
they are joined by a chain of edges across each of which the interpolable loop
layers agree (condition 2 of the seam test above, read as its negation). It is
computed once, for the **whole mesh**, before any bevel surgery — and **only when
a UV-class layer exists and `segments` is odd**; otherwise no partition is built
at all and key 1 is inert.

The **numbering** is where the construction order leaks in:

```rust
// Faces are visited in the mesh's face-enumeration order.
let mut component = vec![None; mesh.face_count()];
let mut next_id = 0;
for f in mesh.faces_in_enumeration_order() {
    if component[f].is_some() { continue; }
    flood_fill(f, next_id, &mut component);   // across contiguous edges only
    next_id += 1;
}
```

So **a component's id is determined by the lowest face index it contains**:
components are numbered in increasing order of their first-encountered face. Then,
if there is **more than one** component, a *partial* canonicalisation runs, whose
only purpose is to nudge the visually-topmost and -bottommost components onto the
low ids. It does not fully achieve that, and reproducing it exactly is the point,
so read these steps literally and do **not** "fix" them into the canonicalisation
they look like they were reaching for:

1. Find the mesh's **topmost** face — the face with the greatest bounding-box-centre
   z — and the **bottommost** face, by least bounding-box-centre z. Ties are broken
   by taking the first such face in enumeration order. Call their component ids
   `top` and `bot`.
2. **Swap the id of the component containing face index 0** with `top`. That is a
   swap between two component *labels*: every face labelled with face 0's component
   id takes `top`'s id and vice versa. (Face index 0 is always in component `0`,
   since the flood fill visits it first — so this step exchanges labels `0` and
   `top`.)
3. If `bot` and `top` were **not the same component**, do a second swap. First
   re-read `bot` through the first swap: if `bot` was the id `0`, the component it
   named now wears `top`'s old id, so use `top` in its place. Then **swap the id of
   the component containing face index 1** with that (possibly re-read) `bot`.

Two things to note. The swaps are keyed on the components of **face index 0** and
**face index 1** — the first two faces in enumeration order — **not** on the literal
ids `0` and `1`; step 3 in particular swaps against whatever component face index 1
happens to fall in, which need not be component `1`. And consequently the procedure
*does not* reliably end with "top = 0, bottom = 1". It is a construction-order
artefact to reproduce, not a canonical form to rely on.

**What this means for parity.** The numbering is a **construction-order
dependence of the same family as the strip's stored-endpoint order** (§6.6.1.2):
it is **reproducible by an engine that enumerates faces in the same order**, which
a fixture built by the same script on both sides does — but it is **not** an
isomorphism invariant, and two isomorphic meshes built face-by-face in different
orders can label the same partition differently and hence pick different donors.

**Why this matters for parity — the corrected picture.** Keys 2, 3 and 4 are
isomorphism invariants (a header flag, a slot number, a bounding box). Key 1 is
not. Therefore:

- **When all candidates lie in the same interpolation component, the donor is a
  genuine isomorphism invariant** and is **hard A/B assertable**. Key 1 ties, and
  keys 2–4 decide. This covers *every* mesh with **no UV-class layer** (key 1 is
  never even computed), *every* even-`segments` bevel, and any single-UV-island
  fixture.
- **When the candidates straddle two interpolation components** — which is exactly
  the UV-island-boundary fixture that a naive reading of this subsection would
  reach for to "pin the cap exactly" — the pick is only **reproducible given the
  same face-enumeration order**, not invariant. It is assertable against a
  same-order fixture and is *not* a sound isomorphism-level equality.

So §6.6.1.2's known divergence does **not** simply evaporate at a seam. What
actually happens is that the seam swaps a *fan-anchor* dependence for either **no
dependence at all** (the common case: one component among the candidates) or a
*face-enumeration-order* dependence (multi-component). The A/B-assertable pin to
reach for is therefore the **boundary-touching corner on an untextured fixture** —
seamed by condition (1), key 1 inert, donor fully invariant — and **not** a
UV-island corner.

#### 6.6.2 Which faces are affected — summary

Read the two right-hand columns together: **for every donor-fed row** they are the
*same* stage-1 inherit and differ only in whether stage 2 overwrites the slot field
(§6.6). "Whole block" means every per-face layer, material slot included. **Two rows
are exactly where that framing breaks, and they are the rows to read first:**

- the **§8.3 CUTOFF** row, where **stage 1 does not run** (no donor is supplied, so
  the block is the layer defaults — §6.6.1.3); and
- the **re-stitched original** row, where **stage 2 does not run** (a survivor is
  never re-materialised, at any value of `material` — §6.6).

The donor column names the stage-1 donor where there is one; "none" means the row is
template-less. Rows marked **(anchor)** carry §6.6.1.2's known divergence: the donor
is pinned by a rule but the rule reads the corner's fan anchor, which is not an
isomorphism invariant. The **(anchor)** mark applies **only at a seam-free interior
corner** — a corner with an interpolation seam (which includes *any* corner touching
the mesh boundary, whose boundary legs are seams unconditionally, §6.6.1.4) routes
the donor through the tie-break instead, and that
pick is anchor-free: an isomorphism invariant when the candidates share an
interpolation component, and otherwise reproducible given the same face-enumeration
order (§6.6.1.4.1).

| New face kind | Stage-1 donor (none ⇒ template-less, §6.6.1.3) | Resulting block at `material < 0` | Resulting block at `material >= 0` |
|---|---|---|---|
| Vertex-bevel cap (§5) | rep face of the ring's first boundvert = `prev_face` of the fan's head edge (§6.6.1.1) — **(anchor)** | donor's whole block | donor's whole block, **slot only** overwritten to `material` |
| Endpoint fill / junction patch / terminal fill, fanned or whole (§7.5 / §7.6.3 / §8.3.0.1 / §8.3.0.2) | rep face of the ring's first boundvert (§6.6.1) — **(anchor)** | donor's whole block | donor's whole block, **slot only** overwritten |
| Odd-`segments` centre n-gon (§8.5) | rep face of the ring's first boundvert (§6.6.1) — **(anchor)** | donor's whole block | donor's whole block, **slot only** overwritten |
| Edge-strip quad (§7.1) | the flanking face whose winding traverses the beveled edge *into* its stored first endpoint = `prev_face(E)` there (§6.6.1) | donor's whole block | donor's whole block, **slot only** overwritten |
| Multi-segment profile-strip faces (§8.2.2 / §8.3.0) — the `segments ≥ 2` run that generalises the strip quad | **near** flanking face (= the strip quad's donor, `prev_face(E)` at the stored first endpoint) for the quads strictly on its side of the centre line; the **far** flanking face for the quads strictly on the other side. **At odd `segments` one quad straddles the centre line** and belongs to neither half: seam-free, its donor is the **near** flanking face — the same one the `segments = 1` quad takes, *not* the far one its position past the midpoint suggests (§8.2.2, and the note under this table). At a seam it is the §6.6.1.4 tie-break winner. | donor's whole block | donor's whole block, **slot only** overwritten |
| Per-sector [V-ADJ] grid faces (§8.5), inner-miter ring (§8.9.3) | **affect-mode-specific, no anchor enters:** under **edge bevel**, that sector's *own* boundvert's rep face; under **vertex bevel**, the **next** boundvert's rep face (§6.6.1) | donor's whole block | donor's whole block, **slot only** overwritten |
| [V-ADJ] **centre column** of a sector at **odd `segments`** (`k == segments/2`, §8.5) — edge bevel only | the sector's own boundvert's rep **iff** that boundvert has a beveled edge that is *not* an interpolation seam; **otherwise** the §6.6.1.4 tie-break winner between **this** and the **next** boundvert's reps — no anchor enters either way | donor's whole block | donor's whole block, **slot only** overwritten |
| Outer-miter fill faces (§8.9.2 `PATCH` / `ARC` closures, §8.9.5.3's outer-miter cap) | the rep face of the boundvert the miter split **produced** — i.e. of the sector the fill closes (§6.6.1) — no anchor enters | donor's whole block | donor's whole block, **slot only** overwritten |
| **§8.3 CUTOFF cut face and bottom face (§8.3.2)** | **none — template-less (§6.6.1.3); stage 1 does *not* run** | **layer defaults; slot = `0`** | **layer defaults; slot = `material`** |
| Re-stitched / re-pointed original face (§6.1/§7.1) | n/a — not newly minted; keeps its own block | **unchanged** | **unchanged** — stage 2 does **not** reach it (§6.6) |

**The interpolation-seam override, scoped per row.** §6.6.1.4's tie-break displaces
the positional donor — it never changes the stage-1/stage-2 structure, only *which*
face donates — but it does **not** apply uniformly across the rows above. Exactly:

- **Ring-spanning rows** (cap, endpoint fill / junction patch / terminal fill, fanned
  or whole, odd-`segments` centre n-gon): a seam on **any** incident edge of the corner
  re-routes the donor. This is the row family where the override is the *norm*, not
  the exception, because a boundary-touching corner is always seamed (§6.6.1.4).
- **The odd-`segments` centre quad's *seam-free* donor — the one entry above you
  cannot read off the table's halves.** At odd `segments` the quad at the centre
  line straddles it, so "its side of the centre line" names nothing. Seam-free, the
  operator hands that quad a **per-corner** interpolation list ordered
  near/near/far/far, and a face's inherited block is taken from the **first** entry
  of that list — so the block donor is the **near** flanking face, `prev_face(E)` at
  the beveled edge's stored first endpoint: exactly the `segments = 1` strip quad's
  donor. The plausible-looking alternative (it sits past the midpoint, so it takes
  the far face) is **wrong**. The near/far split in that list *is* honoured, but only
  for the quad's per-loop interpolation — not for its face block.
- **Strip rows** (§7.1 / §8.2.2), keyed on a seam on **the beveled edge itself**:
  - `segments = 1`: the single strip quad's donor is re-routed. (This is the
    odd-`segments` centre-quad rule at `mid = 0`.)
  - **even `segments`**: **no** strip face's donor changes. Each half keeps its own
    flanking face — the seam is irrelevant to the block donor on this row.
  - **odd `segments >= 3`**: only the **centre** quad's donor is re-routed. The rest
    of the run keeps its positional donor, *including* the two quads flanking the
    centre — those are re-routed for per-loop *interpolation snapping* only, which
    does not touch the face's inherited block.
- **[V-ADJ] grid rows** (including the inner-miter ring, which is the grid of a
  miter-split boundvert's sector): only the **centre column** at odd `segments`, and
  only under edge bevel (its own row above). Every other grid face keeps its
  positional donor. Note that a **miter-split boundvert has no beveled edge of its
  own**, so its centre column takes the tie-break *unconditionally* at odd
  `segments` — no seam required.
- **Outer-miter, CUTOFF, survivor rows**: unaffected.

An implementation that applies the tie-break to a whole multi-segment strip, or to a
whole sector's grid, diverges.

The invariants a parity check can pin:

1. **The non-slot per-face layers of a new face are `material`-independent.**
   Beveling the same input twice, once at `material = -1` and once at
   `material = k >= 0`, must yield new faces whose per-face blocks agree on every
   layer *except* the material slot. This is the single sharpest test of the
   two-stage rule; a "stamp instead of inherit" implementation fails it
   immediately. It holds for the template-less faces too — their non-slot layers
   are the *defaults* under both signs, which is still agreement on every non-slot
   layer.
2. **Every *donor-fed* new face's block is *whole* — it names exactly one original
   face.** Decorate each original face so that two independent per-face layers
   encode the same donor identity; every donor-fed new face must then agree with
   itself about which original it came from. A slot-only inherit desyncs the pair.
   **Scope this one deliberately:** the §8.3 CUTOFF cut faces and bottom face are
   *excluded*, because they name **no** original face (invariant #3, §6.6.1.3) —
   they carry the default value on both decoy layers, which is self-consistent but
   is not "exactly one original". A parity check that applies #2 universally fails
   on precisely the fixture §6.6.1.3 blesses.
3. **The template-less fills read the defaults** (§6.6.1.3). On an input where no
   original face uses slot `0`, exactly the §8.3 cut faces (and the bottom face,
   if built) come out at slot `0` with a default block under `material < 0`; every
   other new face carries a non-default one.
4. **Surviving faces are untouched at every value of `material`.**

#### 6.6.3 Scope

The **two-stage value rule** of §6.6 — inherit the representative's whole block,
then overwrite the slot field iff `material >= 0` — is **universal**: it holds at
every segment count, every `vmesh_method`, every miter mode, and for every face
the bevel mints. It is not a single-segment rule and it does not need restating
per fill.

What *is* per-fill is the **donor question**: which original face (if any) each new
face names as its representative. §6.6.1 answers it from a single primitive (a
boundvert's representative face) for every new-face kind this guide mints —
single-segment and multi-segment alike; §6.6.1.3 answers it for the one fill that
names none; and §6.6.1.4 gives the one override that displaces the positional
answer. §6.6.2's table collects every answer, and is meant to be exhaustive over
the new-face kinds §5–§8 produce: if a §8 fill mints a face kind that is not a row
there, that is a gap in the table, not a licence to guess. Where a §8 fill is still
a stub, it is its *donor* that is unspecified, never the value rule.

Per-loop / per-vertex customdata interpolation across the chamfer (UVs,
vertex colours) is a separate axis (**§5.2** / §6.5.3) and is **not** the
`material` parameter — `material` is exclusively the per-face material-slot
field. The two axes share the same **donor machinery**, but they read it at
different granularity, and conflating them is a live bug:

- The shared face-construction step is handed a **donor list** — one entry per
  corner of the face being built — plus, per corner, an optional weight-snap edge
  (§5.2.1.1).
- **Per-face** (this subsection) reads **one** face out of that list: its **first**
  entry, or the §6.6.1.4 override face when one is in force. That single face is
  what §6.6.1 names, and everything in §6.6.1 / §6.6.2 is about *it*.
- **Per-vertex / per-loop** (§5.2.1) reads **corner `i`'s own entry**. At the
  ring-spanning fills the list is genuinely per-boundvert, so §6.6.1's single face
  is the right donor **only for the first corner** and the wrong one for every
  other. Reusing it for all of them collapses each corner's blend back onto the
  beveled vertex (§5.2.1 fact (b)).

The value rules differ too (per-face *copies* the donor's block; per-vertex /
per-loop *interpolate* it over the donor's corners), and the granularity differs
as above — but the *absence* of a donor is shared: at the one fill that supplies
none (§6.6.1.3) the per-face block falls back to the layer defaults while the
per-vertex block falls back to the **beveled corner's** block (§5.2.4).

### 6.7 The `mark_seam` / `mark_sharp` parameters — propagating the seam / sharp edge flags

§6.5 specifies how *per-edge customdata* flows onto the new edges; this
subsection specifies how the two **per-edge boolean flags** — the **seam** flag
(the UV-seam marker) and the **sharp** flag (the not-smooth / hard-crease
marker) — flow onto the new bevel edges for the single-segment bevel, and what
the `mark_seam` / `mark_sharp` parameters actually control. Like `material`
(§6.6) these are leaf parameters: they change **no topology and no placement**
(an A/B comparison of the same bevel run with the flag on vs off produces
*identical* meshes up to the per-edge flag values — the topology and every
vertex position match exactly). They only decide which of the new edges end up
carrying the seam / sharp bit.

The seam and sharp flags behave **identically** under this rule, on two
different bits: seam is the `BM_ELEM_SEAM` header bit; "sharp" is the *cleared*
state of the `BM_ELEM_SMOOTH` header bit (an edge is sharp precisely when it is
**not** smooth, so "mark sharp on edge `e`" means "clear `e`'s smooth bit").
Everywhere below, read "set the flag" as "set seam" for `mark_seam` and "clear
smooth" for `mark_sharp`; the propagation logic is the same shape for both.

#### 6.7.1 Two independent mechanisms, only one of which the parameter gates

There are **two** distinct ways a new bevel edge can acquire the seam / sharp
flag, and it is essential to keep them apart because the parameter only governs
the second:

1. **Unconditional inheritance via the per-edge attribute copy (always on).**
   When an incident face is re-stitched (§6.1) — its `v` corner cut into the
   chamfer pair — the rebuild copies each rebuilt boundary edge's *whole
   per-edge attribute block* from the original edge it descends from (§6.5's
   `BM_elem_attrs_copy`-style copy). That copy **includes the seam and smooth
   header bits** — the create-from-example / attribute-copy facility carries **all**
   header flags except the selection bit ([`../BMESH.md`](../BMESH.md) §13), which
   is the same carry §5.2.1 step 1 has to defend against on the *vertex* domain
   (there the tag rides along and must be cleared). So a surviving (re-pointed)
   original incident edge
   keeps its own seam / sharp exactly as it keeps its per-edge customdata
   (§6.5 item 1), and each freshly-minted chamfer / fill edge inherits the seam
   / sharp of the **rebuilt face's winding-outgoing original edge at `v`** — the
   *same* owning-edge rule as §6.5.1, because it is literally the same copy.
   This inheritance happens **regardless of the `mark_seam` / `mark_sharp`
   parameters**: it is a property of the re-stitch's attribute copy, not of the
   flag-propagation feature.

   > **The copy is of the *whole block*, and the seam / smooth bits are just two
   > of its passengers.** Everything this section says about "the flag" is a
   > statement about *one bit of* an attribute copy that also carries crease,
   > bevel weight, and every custom edge layer. An implementation that reads
   > §6.7 as a specification of seam / sharp propagation and implements *only*
   > the two booleans passes every flag test and silently drops every real
   > per-edge layer the mesh carries. For **vertex** bevel the underlying block
   > copy is §6.5; for **edge** bevel it is **§7.7** (which names the donor for
   > each class of new edge), plus the cross weld's own donation in §8.3.0.3.

   This mechanism carries a **corner-segment contiguity** correction, made
   precise in §6.7.1.1: a freshly-minted corner segment carries the inherited
   flag only when *both* of the original edges flanking it are flagged, so the
   seam never leaves a one-segment spur or gap around a re-stitched corner. The
   sharp bit follows the identical rule on its own bit. §6.7.1.1 defines exactly
   which segment "the corner segment" is, what "predecessor" means in the
   §6.5.1 walk order, and that the suppression is evaluated **after** the
   §6.5.1 owning-edge assignment.

2. **Parameter-gated contiguity bridging across beveled-edge strips
   (`mark_seam` / `mark_sharp`).** This is the *only* effect the two parameters
   switch on. It exists to keep a seam (or sharp) **continuous along a chain of
   beveled edges** when some of those edges carry the flag and some do not. It
   operates **only on the strips of beveled edges** — edges actually selected
   for an `affect == EDGES` bevel — and so it does nothing in the vertex-bevel
   regime (§6.7.2) and nothing for a single isolated beveled edge (§6.7.3); it
   activates only at a **multi-edge junction**, where two or more beveled edges
   meet at a shared vertex (§6.7.4).

The practical upshot: turning `mark_seam` on does **not** make a vertex bevel's
cap edges seamed, and does **not** add seam to an isolated edge bevel's strip.
What it does is fill in the *gaps* between seamed beveled edges around a
junction so the seam runs through the junction's bridging geometry instead of
stopping at each beveled edge's boundvert. Mechanism (1) is the reason a seam on
a surviving / re-stitched edge survives a bevel at all; mechanism (2) is the
reason a seam *spanning several beveled edges* stays connected across the
junction between them.

**"Independent" means independently *triggered*, not order-free.** The two
mechanisms write the same bits, and where their edge sets overlap the **order
decides the outcome**: mechanism (2)'s junction walk runs **first**, and
mechanism (1)'s per-rebuilt-face copy runs **after** it, **assigning** (not
OR-ing into) the flag on every boundary edge of each rebuilt original face —
each such boundary edge taking the flag of that rebuilt face's **winding-outgoing**
original edge at `v` (§6.5.1), *except* the face's **corner run**, which takes the
§6.7.1.1(a′) contiguity AND of the face's two beveled-vertex-incident originals.
Both are assignments, so both can clear as well as set. So on
any edge both can touch, **mechanism (1) has the last word** — a rebuilt face
whose contiguity AND (§6.7.1.1) is FALSE *clears* its entire corner run, wiping
any mark mechanism (2) left there. At a miter-free junction the two edge sets are
disjoint and the ordering is invisible; it becomes load-bearing exactly when
mechanism (2)'s ring walk desynchronises onto a **miter fill chain**, which *is* a
corner run — see §6.7.5.4 case (5). Implement them in this order, and make
mechanism (1) assign rather than accumulate.

##### 6.7.1.1 The corner-segment contiguity rule, made precise

The §6.5.1 inheritance copy alone — "each freshly-minted corner edge takes the flag
of its rebuilt face's *winding-outgoing* original edge at `v`" — would stamp a
flagged-on-one-side corner with a one-segment spur of seam (or sharp) that dead-
ends mid-corner. The contiguity correction removes that spur. It is mechanism
(1)'s only departure from the plain §6.5.1 copy, and it is **unconditional** —
not gated by `mark_seam` / `mark_sharp`.

Three things make the rule concrete.

**(a) Which segment is "the corner segment".** A *corner segment* is a
freshly-minted edge that satisfies **both** of these:

- it is an edge **of a rebuilt original face** — one of the boundary edges the
  re-stitch (§6.1) lays down while replacing a surviving face's corner at the
  beveled vertex; **and**
- its **two** endpoints are each ring verts owned by **two different** original
  incident edges of the beveled corner.

The first clause is not a technicality and is the easiest thing to lose. Mechanism
(1) *is* the face-rebuild's attribute copy, so it only ever runs while a face that
existed before the bevel is being re-laid. **Every edge whose two faces are *both*
new is not a corner segment** however its endpoints happen to trace back: it is
never touched by the AND of (b) and is governed by mechanism (2) alone. That
face-provenance test is the whole criterion — the examples below are only there to
show it biting, and none of them may be promoted to a rule of its own:

- a **junction patch side** (§6.7.4) lies between the patch fill and a strip, both
  new ⇒ not a corner segment;
- a **cross-section chain at a junction end** (§6.7.5.1) lies between the strip's
  end quads and the junction fill, both new ⇒ not a corner segment;
- an **interior vmesh ring edge** (§8.5) lies between two fill faces ⇒ not a corner
  segment;
- a **cap's own closing edge** (§6.2) likewise.

The **terminal far end is the instructive counter-example**, and shows why the
test must be run on faces and not on edge *class*. A beveled edge's cross-section
chain at a *terminal* endpoint is the same structural class of edge — a run of
outermost-ring cross-section edges — yet at a valence-3 terminal there is no
junction fill at all: on one side of the chain lies the strip's end (new), on the
**other** lies the original face that absorbs the terminal (§6.7.5.4). That face
is *rebuilt*, not new, so the far-end chain **is** its corner run and **is**
subject to the AND. Same edge class, opposite answer, decided entirely by
"is one of my two faces a rebuilt original?".

Without the face-provenance clause the literal endpoint test would sweep in a
junction's patch sides `(B_(k−1), B_k)` (whose two boundverts *do* sit in two
different sectors) and would flag every patch side of an all-flagged junction —
contradicting §6.7.4, which says such a junction flags **no** patch edge at all.

In the single-segment vertex cap the corner segments are exactly the chamfer edges
`(r_i, r_(i+1))` (§6.1): each is a boundary edge of a rebuilt incident face, and
each runs between the ring vert of incident edge `e_i` and the ring vert of the
*next* incident edge `e_(i+1)` in the disk fan, so its two endpoints have two
distinct owning edges (§6.5.1). A *non*-corner segment of a rebuilt face is one
whose two endpoints trace back to the **same** original edge (a surviving
re-pointed edge `e_i`, or — in edge bevel — the two strip edges that descend from
a single beveled edge's two re-stitched faces); those are not subject to the
correction and keep whatever §6.5.1 / §6.5 item 1 assigned them.

**(a′) The corner is a *run* of segments, not always a single segment.** State
(a) in its general form, because the single-chamfer picture is only the vertex-
bevel special case. Re-stitching a face `f` that touched the beveled vertex `v`
replaces `v`'s corner in `f` by the **run of outermost-ring verts of `v`'s
boundary that lie inside `f`** — the ring verts spanning from `f`'s incoming
`v`-incident original edge round to `f`'s outgoing one, in `f`'s winding order.
Every new edge joining two **consecutive verts of that run** is a corner segment,
and the AND of (b) applies to all of them alike, with the "two flanking owners"
being **`f`'s two original edges incident to `v`** (its incoming and outgoing
ones). The run's *terminal* edges — from the run's first / last ring vert out to
`f`'s neighbouring original vertices — are **not** corner segments: each descends
from a single original edge (they are the re-pointed / longitudinal edges of
mechanism (1)) and inherits **unconditionally**.

**This is the universal gate — run it, and nothing else.** For **every** face that
existed before the bevel and is being rebuilt, take its corner run at `v`, of
whatever length, and flag every edge of it iff **both** of that face's two
`v`-incident original edges are flagged. A run of length `0` (no edges — the face's
corner collapsed to a single ring vert) simply has nothing to flag; the gate still
"runs", it just does no work. Do **not** gate the pass on anything narrower —
not on `mark_seam` / `mark_sharp` (mechanism (1) ignores them), not on the miter
kind, and **not** on "did this sector's boundvert get split". A boundvert split is
the usual *reason* a junction sector's run is non-empty (§6.7.5.4), but it is not
the gate: a **terminal**'s absorbing face has a non-empty corner run — the far-end
cross-section chain — with no miter and no split anywhere in sight (§6.7.5.4,
terminal bullet). An implementation that keys the pass on "split" silently drops
the terminal.

The "edge of a rebuilt original face" clause of (a) carries over unchanged and is
what keeps the run bounded: the corner run is a run of edges **inside `f`'s new
boundary**, so an edge whose two faces are *both* new is outside every corner run
by construction. Concretely, a miter's fill chain *is* a corner run (it is a reflex
face's rebuilt boundary across the split sector, §6.7.5.4) while a junction patch
side *is not* (it belongs to the fill and the strip, both new).
An implementation that tests only the endpoint-ownership half of (a) will over-flag
every patch side of an all-flagged junction; test the face-provenance half first.

How long the run is depends entirely on how many ring verts of `v`'s boundary fall
inside `f`, and that differs by regime:

- **Vertex bevel.** Each incident edge contributes its own ring vert, so `f`'s run
  is exactly the two ring verts of `f`'s two `v`-incident edges — **one** corner
  segment, the chamfer edge of §6.1. That is the case (b) and the worked example
  below describe.
- **Edge bevel at a fully-beveled junction, no miter.** A sector's boundvert is the
  *meet point of the two flanking beveled edges inside the shared face* (§7.6.1):
  **one** boundvert per sector, lying inside that sector's face. So `f`'s run is a
  **single** ring vert and contributes **zero** corner segments — there is nothing
  for the AND to bite on. That is exactly why mechanism (1) at a miter-free junction
  reduces to "the two outer longitudinal edges and nothing else" (§6.7.5.2).
  Unbeveled legs absorbed into a sector change nothing: they are re-pointed onto the
  sector's *same* boundvert (§7.6.1) and add no ring vert of their own — so they
  split the sector into several rebuilt faces, each of which still has a run of a
  single ring vert and so still contributes zero corner segments.
- **Edge bevel with a miter.** A miter **splits** a sector's single boundvert into
  two (`ARC`) or three (`PATCH`), and the outermost ring runs a profile chain of
  `segments` edges between each consecutive pair (§8.9.2 / §8.9.6). Now the sector's
  ring carries a genuine chain of ring verts and **every edge of the miter fill
  chain is a corner segment** of whichever rebuilt face owns it — so it inherits the
  seam / sharp bit under exactly the AND of (b), unconditionally, with no reference
  to `mark_seam` / `mark_sharp`. This is the rule §6.7.5.4 case (3) turns on. It is
  easy to miss precisely because at a miter-free junction the corner-segment class is
  *empty*. **Which** rebuilt face owns which part of the chain is decided by the
  miter mode's own face partition (§8.9.2.1 for `PATCH`, §8.9.2.2 / §8.9.2.3 for
  `ARC`) — absorbed legs still add no ring vert, but they *do* determine where the
  face boundaries fall along the chain, which is what makes §6.7.5.4 case (4) come
  out the opposite way from case (3).
- **Terminal.** The absorbing face's corner run is the beveled edge's **far-end
  cross-section chain** — `segments` edges — and its two `v`-incident originals are
  the terminal's two unbeveled legs (§6.7.5.4). No miter, no split, a non-empty run:
  the case that makes "split" the wrong gate.

  **This is a property of the boundvert split, not of *which* miter did the
  splitting.** A non-sharp **inner** miter splits its (non-reflex) sector's
  boundvert too — an arc start plus a far-flank partner, §8.9.3 — so an inner-mitered
  sector's face acquires a corner run on exactly the same footing as an outer-mitered
  one, and its fill chain is subject to the same AND. §6.7.5.4 stages cases (2)–(5)
  on the **outer** miter because that is where its worked configurations sit, but the
  outer-ness is **incidental**, not load-bearing: case (6) reads the same AND back
  off the oracle at an **inner**-mitered sector directly — its fill chain is flagged
  with the parameter *off*, on exactly the both-flanks-flagged condition — so the rule
  must be written against the split, never against the miter kind (§6.7.5.4 case (6)).

**(b) What "predecessor" means.** Index the ring in the disk fan order
`r_0, r_1, …, r_(n-1)` that §3.2 / §5.1 / §6.5.1 already use — the disk walk's own
sense (§7.6.2), in which the face `f_i` between `e_i` and `e_(i+1)` has `e_i` as its
**winding-outgoing** edge at `v` and `e_(i+1)` as its **winding-incoming** one. The
corner segment `(r_i, r_(i+1))` therefore has two flanking owners: its
**outgoing owner** `e_i` (the donor — §6.5.1's copy stamps the segment with `e_i`'s
flag) and its **incoming owner** `e_(i+1)`. (These names are read off the *face's
winding*, so they are stable no matter which order you enumerate the ring in; the
old "leading / trailing" phrasing is deliberately retired, because it named the
opposite positions in the disk fan order and in the rebuilt face's boundary walk —
see §6.5.1's warning. For the contiguity rule the distinction is moot anyway, since
the net assignment is symmetric in the two owners.)
The **predecessor** of the segment, for the contiguity test, is the segment
sharing the segment's ring vert `r_(i+1)` on the incoming side — i.e. the
inheritance the *next* incident edge `e_(i+1)` would carry. The contiguity rule keeps the
inherited flag only when that predecessor agrees, which reduces to the
operational test: *is the corner segment's incoming owner `e_(i+1)` flagged?* So a
corner segment carries the flag **iff both flanking
owning edges — the outgoing owner `e_i` and the incoming owner `e_(i+1)` —
carry it.** A single seamed incident edge therefore flags **no** chamfer edge
(every chamfer has exactly one seamed owner); two seamed incident edges flag the
**one** chamfer that runs directly between their two ring verts; all incident
edges seamed flags every chamfer.

In the general (a′) form the same test reads: **every edge of a rebuilt face `f`'s
corner run carries the flag iff `f`'s two `v`-incident original edges *both* carry
it** — the run is stamped from one of them and then suppressed unless the other
agrees. A run of length `> 1` (a miter fill chain) is therefore flagged **all or
nothing**: the AND is evaluated once per face, not once per segment.

**(c) Before or after the §6.5.1 owning-edge assignment.** The suppression is
evaluated **after** §6.5.1 has assigned each corner segment its outgoing-owner
flag. The order is: first §6.5.1 stamps the corner segment with `e_i`'s flag
(the winding-outgoing copy); then the contiguity pass clears that flag unless the
incoming owner `e_(i+1)` also carries it. Equivalently the net assignment is the
*logical AND* of the two flanking owners' flags — but the two-pass framing (copy
then suppress) is the one the §6.5.1 walk already supports, since it only needs
to additionally read the incoming owner it has already
recorded.

**Worked example — the decorated cube corner.** Bevel vertex `v0` of the cube
(corner at `[1,-1,-1]`), single segment, `offset = 0.25`. Its three incident
edges are `e01` (toward `[-1,-1,-1]`), `e03` (toward `[1,1,-1]`), `e04` (toward
`[1,-1,1]`), with ring verts `r01 = [0.75,-1,-1]`, `r03 = [1,-0.75,-1]`,
`r04 = [1,-1,-0.75]`, and three chamfer edges `(r01,r03)`, `(r03,r04)`,
`(r04,r01)`.

- **Seam `e01` only.** Every chamfer has exactly one seamed owner (`e01` is the
  owner of `r01`, but each chamfer's *other* owner is unseamed), so **no chamfer
  edge is seamed**. Only the surviving re-pointed `e01` (`r01 → [-1,-1,-1]`)
  keeps the seam. (The plain §6.5.1 copy *would* have spurred a seam onto the two
  chamfers touching `r01`; the contiguity pass suppresses both.)
- **Seam `e01` and `e03`.** The chamfer `(r01,r03)` runs between the two ring
  verts whose owning edges are both seamed, so **it alone** is seamed; the other
  two chamfers (`(r03,r04)`, `(r04,r01)`) each have one unseamed owner and stay
  unseamed. Plus the two surviving edges (re-pointed `e01`, `e03`).
- **All three seamed.** Every chamfer's two owners are seamed, so **all three
  chamfer edges** are seamed (plus all three surviving edges) — the cap's ring is
  a continuous seam loop.

The sharp bit runs the identical AND of the two flanking owners' sharp states on
its own bit (an edge is sharp when *not* smooth, §6.7); seam `e01`+`e03` makes
`(r01,r03)` sharp under `mark_sharp`-irrelevant mechanism (1) exactly as it makes
it seamed. This rule is what makes the §6.7.2 vertex-bevel and §6.7.3 isolated-
edge inheritance fully determined: the inert-parameter result is *not* the raw
§6.5.1 copy, it is the §6.5.1 copy with this corner-segment AND applied.

#### 6.7.2 Vertex bevel (`affect == VERTICES`): the parameter is inert

A vertex bevel selects no *edges* for beveling — its beveled element is the
vertex, and none of the vertex's incident edges are "beveled edges" in the sense
mechanism (2) needs. The junction-bridging count (the number of selected/beveled
edges meeting at the corner) is therefore zero, and mechanism (2)'s precondition
("two or more beveled edges meet here") is never met. So for a single-segment
**vertex** bevel, `mark_seam` / `mark_sharp` have **no observable effect**: the
result is bit-for-bit the same whether they are on or off.

The seam / sharp flags still *appear* on the result — but entirely through
mechanism (1). Concretely, for a beveled corner `v`:

- Every **surviving re-pointed** incident edge of `v` keeps its own seam /
  sharp (it is the same edge re-pointed, §6.5 item 1).
- Every freshly-minted **chamfer edge** `(r_i, r_(i+1))` inherits the seam /
  sharp of the original incident edge `e_i` that is the **winding-outgoing** edge
  at `v` of the rebuilt face that minted it
  (§6.5.1 / §6.7.1 item 1), subject to the corner-segment contiguity
  suppression of §6.7.1.1 (a chamfer edge carries the flag only when *both* of
  its flanking owning edges carry it).
- The **cap** edges are the chamfer edges (the cap adopts them, §5.1), so they
  carry whatever the chamfer-edge inheritance assigned; the cap mints no new
  flagged edge of its own (the only edge a cap could mint is the open-fan
  closing edge, §6.2, which inherits nothing and stays unflagged).

So a **single** seam running into a beveled corner stays on its surviving
re-pointed edge and reaches **no** chamfer edge — the §6.7.1.1 contiguity AND
suppresses the chamfer spur it would otherwise leave (a chamfer needs *both* its
flanking incident edges seamed). It is only when **two adjacent incident edges**
are both seamed that the single chamfer edge running directly between their two
ring verts picks up the seam (mechanism (1) via §6.7.1.1), so a seam can cross
the cap from one incident edge to the next **only** where two incident edges are
already seamed — and this is *not* the parameter-gated bridging of mechanism (2),
which is inert for vertex bevel; it is the unconditional contiguity copy.

#### 6.7.3 Isolated single-edge edge bevel: the parameter is inert too

For one **isolated** beveled edge (§7 — neither endpoint shared with a second
beveled edge), each endpoint has exactly **one** beveled edge meeting it. The
junction-bridging count at each endpoint is one, which still fails mechanism
(2)'s "two or more" precondition. So `mark_seam` / `mark_sharp` are again inert
for the isolated single edge.

As in §6.7.2, the seam / sharp flags that *do* appear come from mechanism (1):
the strip's two long edges and the endpoint-absorbed segments inherit the seam /
sharp of the original edges they descend from via the §6.5-style attribute copy
and its corner-segment contiguity correction, with the surviving non-`E` faces'
own edges keeping their own flags. A seam on the beveled edge `E` itself
therefore re-appears on the strip edges that descend from `E`'s re-stitched
faces, but no flag is *bridged* anywhere new — there is no second beveled edge
to bridge to.

#### 6.7.4 Multi-edge junction edge bevel: where `mark_seam` / `mark_sharp` fire

The single-segment regime in which the parameters do something is the **edge
bevel at a multi-edge junction** (§7.6): a vertex `v` where **two or more**
beveled edges meet. The bevel replaces the corner with a **ring of boundverts**
closed by the junction patch (§7.6.1 / §7.6.3). The exact geometry the bridging
rule rides on must be stated precisely, because the rule routes flags along
*specific* patch edges and getting the route wrong over-flags the whole ring.

**The boundvert ring and its two edge classes.** A junction of `s` beveled edges
in disk order `g_0, g_1, …, g_(s-1)` produces a cyclic ring of boundverts. There
is **one boundvert `B_k` per angular sector** — the sector lying *between* two
consecutive beveled edges `g_k` and `g_(k+1)` (§7.6.1). So each beveled edge
`g_k` has a boundvert on **each** of its two disk-sides: `B_(k-1)` on the side it
shares with `g_(k-1)`, and `B_k` on the side it shares with `g_(k+1)`. The
patch's boundary edges then split into two kinds:

- **Strip-arrival edges** (the *long* edges). Each beveled edge `g_k` arrives at
  `v` as a strip whose two long edges descend from `g_k`'s two re-stitched faces
  and terminate at `g_k`'s two flanking boundverts `B_(k-1)` and `B_k`. These are
  the surviving / re-pointed edges of mechanism (1) (§6.7.1), and they inherit
  `g_k`'s own seam / sharp **unconditionally** — they carry `g_k`'s flag whenever
  `g_k` is flagged, with or without `mark_seam`.
- **Inter-boundvert patch edges** (the *short* corner edges). The patch face is
  the n-gon `B_0, B_1, …, B_(s-1)`; its sides are the **direct** boundvert-to-
  boundvert edges `(B_(k-1), B_k)`. The side `(B_(k-1), B_k)` is the one that
  *spans across beveled edge `g_k`* — it joins `g_k`'s two flanking boundverts
  directly. These are the edges `mark_seam` / `mark_sharp` decide.

`mark_seam` (resp. `mark_sharp`) flags the **single direct patch edge spanning a
beveled edge** precisely when that beveled edge sits in a *gap* between two seamed
beveled edges. It does **not** route the seam the long way around the ring, and
it does **not** flag the patch edges spanning the seamed edges' *own* sides (those
sides are where two seamed strips already meet, so the seam is continuous through
the shared boundvert with no extra patch edge needed). The precise rule:

1. **Walk the beveled edges in disk order** `g_0, g_1, …, g_(s-1)` around `v`
   (the same sector order that produced the boundverts, §7.6.1).
2. **Identify the gaps.** A *gap* is a maximal run of consecutive **unseamed**
   beveled edges `g_i, g_(i+1), …, g_j` that is **flanked on both sides by a
   seamed disk edge** — i.e. the walk leaves the run and immediately meets a seamed
   edge at each end. (A run of unseamed edges that is *not* closed off by a seamed
   edge on both sides — for instance every edge unseamed, or a junction with only
   one seamed edge — is not a gap and bridges nothing.)

   **The delimiter is any seamed disk edge; the *count* is over beveled edges
   only.** Stated in full generality, because a junction may carry **unbeveled
   legs** (§7.6.1) as well as beveled edges and the two tests treat them
   differently:

   - **Delimiting.** *Every* edge of `v`'s disk is asked "are you seamed?". A
     seamed edge ends the run it reaches and anchors the next span — **whether or
     not it is beveled**. A seamed unbeveled leg is therefore a genuine delimiter.
   - **Counting.** Only **beveled** edges add to the gap's length `m`. An
     **unseamed** unbeveled leg is simply skipped: it neither ends the run nor
     lengthens it.

   Every fixture this guide pins leaves the legs unseamed, so on those the two
   tests coincide with the naive reading ("a gap is flanked by seamed *beveled*
   edges") and legs are invisible. They are invisible only while unseamed —
   flagging a leg restructures the junction's gaps. The general form above is
   restated, and its consequences worked out, in §6.7.5.3 step 1.
3. **Bridge each gap by its direct patch edges.** For a gap `g_i … g_j`, set the
   flag on the patch edge spanning **each** beveled edge in the gap: the edges
   `(B_(i-1), B_i)`, `(B_i, B_(i+1))`, …, `(B_(j-1), B_j)` — that is, the
   contiguous chain of `j − i + 1` direct patch sides running from `g_(i-1)`'s
   **forward-side** boundvert `B_(i-1)` to `g_(j+1)`'s **backward-side** boundvert
   `B_j` (forward / backward in the §7.6.1 disk-walk sense). This is
   the **short arc** of the ring directly across the gap, *not* a traversal of
   the whole ring. (For a multi-segment bevel each such patch side is a run of
   profile segments and the flag rides the whole run — out of scope here, §8.)

The effect: if seamed beveled edges `A` and `C` flank a single unseamed beveled
edge `B` in disk order, the **one** patch edge spanning `B` — the direct edge
between `A`'s near boundvert and `C`'s near boundvert (the two boundverts that
flank `B`) — becomes seamed, so the seam runs `A`'s strip → (that single bridge)
→ `C`'s strip unbroken. The two *other* patch edges of a 3-edge junction (the
sides spanning `A` and `C` themselves, where their seamed strips already meet at a
shared boundvert) stay **unflagged**. Routing the seam the long way around — over
`A`'s and `C`'s own patch sides as well — would flag the *entire* boundvert ring
and is wrong: BMesh flags only the single direct gap-spanning segment.

A junction where **all** beveled edges are seamed has no gap (every run of
unseamed edges is empty) so `mark_seam` flags **no** patch edge — the seam is
already carried around the ring by the strip-arrival edges of mechanism (1), each
seamed edge's two long edges, with no patch edge involved. A junction with
**no** seamed beveled edges likewise has nothing to bridge. The parameter only
flags patch edges when seamed and unseamed beveled edges are **interleaved**, and
even then only the patch edges spanning the *unseamed* gap edges.

**Worked example — the decorated cube corner (3-edge junction).** Bevel the three
edges of cube vertex `v0` (`[1,-1,-1]`): `g_0 = e04` (toward `[1,-1,1]`),
`g_1 = e03` (toward `[1,1,-1]`), `g_2 = e01` (toward `[-1,-1,-1]`) in disk order,
`offset = 0.25`, `affect = EDGES`. The junction's patch is the triangle of three
boundverts (`s = 3`, §7.6.3), one per sector:

```
   boundvert ring (the patch triangle), one B per sector:

        B_2 ────────── B_0        sectors (B_k between g_k and g_(k+1)):
          \           /             B_0 in g_0|g_1 sector  = [1, -0.75, -0.75]
           \         /              B_1 in g_1|g_2 sector  = [0.75, -0.75, -1]
            \       /               B_2 in g_2|g_0 sector  = [0.75, -1, -0.75]
             \     /
              B_1               patch sides (each spans the beveled edge between
                               its two boundverts' sectors):
                                 (B_0, B_1) spans g_1 = e03   <- the gap edge
                                 (B_1, B_2) spans g_2 = e01
                                 (B_2, B_0) spans g_0 = e04
```

Seam `e01` and `e04`, with `e03` the unseamed beveled edge between them.

- **`mark_seam` ON.** `e03 = g_1` is the single unseamed beveled edge, flanked by
  the seamed `g_0 = e04` and `g_2 = e01` — a length-1 gap. The bridging rule flags
  the **one** patch edge spanning `g_1`: the direct edge between `g_1`'s two
  flanking boundverts `B_0` (`[1,-0.75,-0.75]`) and `B_1` (`[0.75,-0.75,-1]`).
  *Only that single patch edge `(B_0, B_1)` is flagged.* The other two patch sides
  — `(B_1, B_2)` spanning `e01` and `(B_2, B_0)` spanning `e04` — stay
  **unflagged** (those are the seamed edges' own sides, where their strips already
  meet). Plus mechanism (1) flags the four long strip-arrival edges descending
  from the seamed `e01` and `e04`. Total seamed: the four long edges **+ the one
  direct bridge** `(B_0, B_1)`.
- **`mark_seam` OFF.** No patch edge is flagged. The four long strip-arrival edges
  of `e01` and `e04` still carry the seam (mechanism (1) is unconditional), but the
  seam visibly **stops** at the boundverts `B_0` and `B_1` — there is no patch edge
  joining them, so the seam does not cross the `e03` gap.

So `mark_seam` ON vs OFF differs by **exactly one edge** — the single direct
patch segment `(B_0, B_1)` across the `e03` gap. This is the contrast the §9 A/B
pin captures, and it is emphatically **not** the full boundvert ring: an
implementation that flags all three patch sides (the whole ring `(B_0,B_1)`,
`(B_1,B_2)`, `(B_2,B_0)`) over-bridges and disagrees with BMesh on two edges.

**Generalisation — the ≥ 4-edge junction.** At a junction of four beveled edges
the same rule pins both the "consecutive" and "shortest arc" subtleties. The
bullets below are the representative 4-edge instances of the general invariant
stated in the closing paragraph:

- **Two opposite seamed edges** (e.g. a grid-interior vertex whose four beveled
  edges run in two opposite pairs, with the two seamed edges opposite each other in
  disk order). Opposite seamed edges split the ring into **two**
  separate length-1 gaps (one on each side), and **both** gaps are bridged — each
  by the single direct patch edge spanning its gap edge. The seam becomes a closed
  loop around the ring: seamed-edge → bridge → seamed-edge → bridge → back. So
  "opposite seamed edges bridge *both* arcs," not one and not neither.
- **Two adjacent seamed edges** (the two seamed edges consecutive in disk order)
  meet directly at the boundvert in the sector *between* them — that sector's
  boundvert is the shared meet point, so the gap on that short side is **length
  zero** and bridges nothing. The *other* side (the long arc through the two
  unseamed edges) is a length-2 gap flanked by the two seamed edges, and is
  bridged by its **two** consecutive direct patch sides. So the seam runs the long
  way *only because the short way has no gap to bridge* — the rule still bridges
  the unique gap, the gap just happens to be the longer arc here.
- **Three seamed edges** (one unseamed) is a single length-1 gap flanked by two of
  the three seamed edges; its single spanning patch edge is bridged, the other
  patch sides stay unflagged.

In every case the invariant is the same: **bridge the direct patch edge spanning
each beveled edge that lies in a gap (a maximal unseamed run flanked by seamed
edges on both sides); bridge nothing else.** "Shortest arc" and "consecutive" are
both consequences of this single criterion — a gap is by construction the run of
*unseamed* edges between two seamed ones, and its spanning patch edges are the
direct ring sides across exactly those unseamed edges.

`mark_sharp` runs the identical rule on the smooth bit (bridging the sharp across
gaps of non-sharp beveled edges). The two are independent: a junction can bridge a
seam without bridging a sharp and vice-versa.

This single-segment junction bridging is the base case. The **multi-segment
extension** — where each bridged span is a *run* of profile segments rather than
one flat segment — is distilled in §6.7.5; the **terminal** crossing case is
distilled there too (§6.7.5.4), and the **miter** crossing cases are distilled
to implementable depth for both the single-face reflex miter (§6.7.5.4 cases
(1)–(3)) and the multi-face reflex miter (case (4)), with the mechanism-(2) ring
walk's exact form (and its termination clause) in case (5) and the inner miter in
case (6). The load-bearing result there:
a miter's **fill chain is a corner run**, so it inherits the flag under mechanism
(1)'s unconditional §6.7.1.1 AND rather than under `mark_seam` / `mark_sharp`.

#### 6.7.5 The multi-segment extension: bridging as a run of profile segments

At `segments ≥ 2` a beveled edge is no longer replaced by a single flat chamfer
strip; it sheds a **multi-segment strip** (§8.3.0) whose cross-section is the
`segments`-long profile chain (§8.2.2). The seam / sharp propagation carries over
from the single-segment rule of §6.7.1–§6.7.4 with exactly **one** structural
change — a bridged span, which at `segments = 1` was a *single* patch edge, is now
a **run of `segments` profile-segment edges** — plus one scope restriction:
the parameter-gated bridging fires **only at a genuine multi-edge junction**,
never at a terminal (§6.7.5.4). At a miter junction the bridging still fires for a
gap on the bunch side, regardless of whether the reflex sector is one wide face
(§6.7.5.4 case (3)) or a multi-face fan of absorbed legs (case (4)); what the miter
*does* change is mechanism (1), because splitting a sector's boundvert gives that
sector's **rebuilt faces** a **corner run** whose edges — the miter's fill chain —
inherit the flag under the unconditional §6.7.1.1 AND (§6.7.5.4 cases (2)–(4)).
*Which* of those faces owns which fill edges is decided by the miter mode's own face
partition, and that is what makes case (4) come out the other way from case (3).
The miter *can*
also perturb mechanism (2), but only when a bridge span's ring path actually enters
the split sector. That configuration is **reachable and pinned on both kinds of
miter** (§6.7.5.4 case (5)): at an **inner** miter the split sector sits on the bunch
side, right where the spans run, so case (6)'s arms drive it head-on with a *narrow*
(single-step) span; at an **outer** miter it is reached by a *long* (`m = 2`) span
whose anchor never touches the split sector, which case (5)'s long-span arm pair
drives on case (4)'s own octagonal driver. The outer-miter arms that predate that
pair dodge the configuration — by where they place the flags, not by any limit of the
fixtures, and for two different reasons (§6.7.5.4 case (5)).
Everything else (which mechanism, the gap criterion,
the "bridge nothing but the gap" invariant) is unchanged. This subsection makes
the "run of segments" precise by first naming the edge classes a multi-segment
strip / junction fill introduces, then re-stating each mechanism over them.

##### 6.7.5.1 The two edge classes a multi-segment strip introduces

A beveled edge `E`'s multi-segment strip (§8.3.0) and the junction fills at its
two ends contribute new edges of two structurally distinct classes, and the flag
rules treat them differently:

- **Longitudinal (strip-length) edges.** The strip is `segments` quads sharing
  their long edges, so it has `segments + 1` longitudinal edge-lines running the
  length of `E` from one endpoint's cross-section to the other's — one per profile
  index `0 … segments` (§8.3.0). The two **outer** ones (index `0` and index
  `segments`) lie on the boundary between the strip and each of `E`'s two original
  adjacent faces; the `segments − 1` **interior** ones (index `1 … segments−1`) run
  along the interior of the fillet between two new strip faces. A fillet is a
  *ruled* sweep of the profile along the edge, so each longitudinal edge-line is a
  **single** edge spanning the whole length — the strip is subdivided only *across*
  the cross-section, never *along* the length (there are no intermediate rungs
  between the two endpoints).
- **Cross-section (ring) edges.** At each endpoint, `E`'s profile chain — the
  `segments + 1` samples `P_0 … P_segments` on that endpoint's ring, spanning the
  patch-boundary edge on `E`'s side (§8.2.2) — is a run of **`segments`** short
  edges `(P_0,P_1), (P_1,P_2), …, (P_(segments−1),P_segments)`. These are the
  multi-segment generalisation of the single-segment junction's direct patch edge
  `(B_(k−1), B_k)` (§6.7.4): at `segments = 1` the chain collapses to that one
  edge. At a **junction** end the chains lie on the **outermost ring** of the
  junction's vertex-mesh fill (the patch boundary), with a *new* fill face on their
  inner side; at a **valence-3 terminal** end (§8.3.0.1) there is no fill at all and
  the chain's inner side is the **rebuilt original face that absorbs the terminal** —
  which is why the same edge class is inert under mechanism (1)'s AND at a junction and
  *subject* to it at a valence-3 terminal (§6.7.1.1(a), §6.7.5.4). (At a terminal of
  valence `≥ 4` a fan / poly fill face *does* appear (§8.3.0.1 / §8.3.0.2) and the
  chain's inner side is that **new** face, not a rebuilt original — so the AND has no
  rebuilt face to run on; that case is stated-but-unpinned, §6.7.5.5.) The fill's *interior* rings
  that close the corner (§8.5) are a third class that **never** receives a seam /
  sharp flag under any mechanism.

##### 6.7.5.2 Mechanism (1) at `segments ≥ 2`: the two outer longitudinal edges, plus any corner run

Mechanism (1) has two halves at `segments ≥ 2`, and they are worth naming
separately because the first is unconditional-per-edge and the second is the
per-face AND of §6.7.1.1. The **longitudinal** half is the subject of most of this
subsection. The **corner-run** half runs over **every rebuilt original face's corner
run, whatever its length** (§6.7.1.1(a′)) — that is the universal gate, and it is
the only one. What varies by regime is merely *how long* the runs are: at a
miter-free junction they are single ring verts (zero edges, so the gate does no
work), at a **mitered** sector they are the miter's fill chain, and at a
**valence-3 terminal** they are the beveled edge's far-end cross-section chain
(only at valence 3 — at a terminal of valence ≥ 4 the chain is absorbed by no
original face and so is no face's corner run; the runs there are the fill's
leg-side edges, §7.7.3 regime 2). The last of those has no
miter and no boundvert split in it, which is why "did this sector's boundvert get
split" is a **reason** and not a gate — see the closing paragraph and §6.7.5.4.

Mechanism (1)'s longitudinal half — the unconditional §6.5-style per-edge attribute
copy (§6.7.1 item 1) — flags, for a seamed / sharp beveled edge `E`, **exactly the
two outer longitudinal edges** of `E`'s strip (index `0` and index `segments`),
because those
are the edges the re-stitched adjacent faces rebuild along `E`'s two original
boundaries and thus the ones that inherit `E`'s per-edge attribute block. This is
the direct generalisation of the single-segment "two long strip-arrival edges
inherit `E`'s flag unconditionally" (§6.7.4): the count is still **two**, one per
adjacent face side, independent of `segments`. It holds at a junction end, at a
terminal end, and everywhere in between — it is a property of the attribute copy,
not of the junction fill.

> **What is being copied is the whole per-edge block, not the flag.** The
> statement above is the seam / sharp *projection* of §7.7.2, which specifies the
> same copy for every per-edge layer: the two outer longitudinal edges take `E`'s
> crease, bevel weight, and custom edge layers along with its seam and smooth
> bits, and the interior longitudinal edges take the layer default. Likewise the
> corner-run half below is the seam / sharp projection of §7.7.3 — with the one
> difference that the flags carry the §6.7.1.1 contiguity **AND** on top of the
> copy, which the underlying block copy does not have. Implement §7.7 first and
> this subsection becomes a refinement of it rather than a separate feature.

The **interior** longitudinal edges (index `1 … segments−1`) and every interior
vmesh-ring edge are **never** flagged by mechanism (1): they descend from no
original flagged edge (they are freshly minted on the fillet interior), so the
attribute copy hands them nothing to inherit. The corner-segment contiguity
correction of §6.7.1.1 still governs every edge of a rebuilt face's **corner run**
(§6.7.1.1(a′)), exactly as at `segments = 1`; it does not touch the longitudinal
class (whose two endpoints trace to the *same* edge `E`, §6.7.1.1(a)).

At a **miter-free** junction the corner run inside each rebuilt face is a *single*
boundvert, so the corner-segment class is empty and mechanism (1) really does stop
at the two outer longitudinal edges. A **miter** splits a sector's boundvert and
gives the rebuilt faces of that sector a corner run with real edges in it — the
miter's fill chain (§6.7.5.4 cases (3)–(4)). At a **terminal** the absorbing face's
corner run is the far-end cross-section chain (§6.7.5.4, terminal bullet). Those are
the only two places a non-empty corner run arises at `segments ≥ 2`, but the pass an
implementor writes should not know that: it should walk every rebuilt face, take its
corner run, and AND its two `v`-incident originals.

##### 6.7.5.3 Mechanism (2) at `segments ≥ 2`: bridge a gap as a profile-segment run

The parameter-gated junction bridging of §6.7.4 carries over with the gap
criterion unchanged (in the **general** form §6.7.4 step 2 states it: delimit on any
flagged disk edge, count only beveled ones) and only the bridged geometry
generalised:

1. **The gap criterion is unchanged — but only against §6.7.4 step 2's general
   form.** Walk `v`'s disk; a *gap* is a maximal run of consecutive **unseamed**
   beveled edges flanked on both sides by a seamed **disk** edge. Its length `m` is
   counted in **beveled edges** only. A junction with all beveled edges seamed, none
   seamed, or only one seamed has no gap and bridges nothing — identical to
   `segments = 1`.

   **Counting and delimiting are two different tests, and unbeveled legs are only
   exempt from the first.** The walk visits **every** edge around `v`'s disk, beveled
   or not, and asks two separate questions of each:

   - *Is it flagged?* — the **delimiter** test. It applies to **every** disk edge.
     A flagged edge **ends** the current run and **starts** a span of its own,
     whether or not it is beveled. So a seamed **unbeveled leg** is a genuine
     delimiter: it terminates the gap that reaches it and becomes the anchor of the
     next span, exactly as a seamed beveled edge would.
   - *Is it beveled?* — the **counting** test. Only beveled edges increment the run
     length `m`. An **unflagged** unbeveled leg is therefore simply *skipped*: it
     neither ends the run nor lengthens it.

   **Beware the shorthand.** It is tempting — and this guide's own §6.7.4 worked
   examples invite it, because every fixture there leaves the legs unseamed — to
   read the criterion as "a gap is flanked by seamed **beveled** edges". On a
   junction with legs that reading is *wrong*, and the two readings disagree
   precisely at a **flagged leg**: the narrow reading walks straight past it (it is
   not beveled, so it neither delimits nor counts), merging two gaps that the
   general rule keeps separate. The general form above is the one to implement; the
   narrow one is only its restriction to leg-free junctions.

   The common misreading, then, is that legs are invisible to mechanism (2)
   altogether. They are invisible only while **unflagged**. Flagging a leg
   restructures the junction's gaps — it can split one gap into two, or shorten one
   — quite apart from whatever it does to mechanism (1)'s per-face AND.

   **A flagged leg is a full participant in the walk, and the oracle now says so.**
   Earlier drafts of this section left the flagged-leg branch un-certified: the two
   separate tests gave a *well-defined* answer, but no fixture pinned it. It is
   pinned now (§6.7.5.4 case (4b)), and the answer is the one the two tests predict,
   with **no** extra clause:

   - the leg **delimits** — it ends the run that reaches it, exactly as a flagged
     beveled edge would;
   - the leg **anchors** a span of its own, recorded at its **ring vertex** (defined
     once in §6.7.5.4 case (4b): the outermost-ring vertex the leg re-points onto). The span
     is then laid down from that vertex like any other, and it desynchronises under
     case (5)'s criterion like any other.

   The consequence worth internalising: at a junction whose *beveled* edges carry
   only **one** flag, the walk's termination clause would normally abort and bridge
   nothing (case (2)). Flag a **leg** as well and it no longer aborts — the leg is
   the second flagged disk edge, and a bridge appears where the leg-blind reading
   predicts none. That is the sharpest observable difference between the two
   readings, and it is what §6.7.5.4 case (4b)'s arms pin.
2. **Each bridged span is now the outermost-ring profile chain, all `segments`
   edges.** Where §6.7.4 flagged the *single* direct patch edge spanning each gap
   beveled edge, the multi-segment rule flags **every one of the `segments`
   cross-section edges** of that beveled edge's outermost-ring profile chain
   (§6.7.5.1) — the whole run `(P_0,P_1) … (P_(segments−1),P_segments)` rides the
   flag together, not just one edge of it. The bridge for a length-`m` gap is then
   the contiguous chain of `m · segments` outermost-ring edges running across the
   `m` gap beveled edges, the short arc directly across the gap (never the long way
   round the ring, §6.7.4).
3. **Only the outermost ring is touched.** The bridging walks the patch boundary
   (ring index `0`) and no deeper; the interior vmesh rings that fill the corner
   (§8.5) are never flagged. So even a large-`segments` junction fill with many
   interior edges receives the seam only along its boundary profile chains.

A seamed beveled edge's **own** cross-section chain is *not* flagged by mechanism
(2) (only *gap* — i.e. unseamed — beveled edges' chains are), exactly as at
`segments = 1` the seamed edges' own patch sides stayed unflagged (§6.7.4). The
seam stays continuous around the ring because each seamed edge's two outer
longitudinal edges (mechanism (1), §6.7.5.2) meet the neighbouring bridged chains
at the shared boundverts.

**Worked shape — the decorated cube corner at `segments = 2`.** Bevel the three
edges of cube vertex `v0` (`g_0 = e04`, `g_1 = e03`, `g_2 = e01` in disk order),
`segments = 2`, `vmesh_method = ADJ`, `offset = 0.25`, with `e01` and `e04` seamed
and `e03` the unseamed gap edge between them. Under `mark_seam`:

- Mechanism (1) flags the two outer longitudinal edges of each seamed strip
  (`e01` and `e04`) — four longitudinal edges total, unconditional.
- Mechanism (2) bridges the length-1 `e03` gap: the outermost-ring profile chain
  spanning `e03` is a run of **two** cross-section edges (`segments = 2`), and
  **both** are seamed — a two-edge bridge, versus the single-edge bridge of
  §6.7.4's `segments = 1` worked example.
- No interior fillet edge (longitudinal interior or interior vmesh ring) is
  seamed. `mark_seam` OFF flags neither the two-edge bridge nor anything else, so
  ON differs from OFF by exactly the two-edge gap chain — the non-vacuity contrast
  the §9 / §6.7.5 A/B scaffold pins.

`mark_sharp` runs the identical rule on the smooth bit.

##### 6.7.5.4 The terminal far end and miter crossings

Two multi-segment sub-cases sit at the boundary of the mechanism (2) extension.
The **terminal far end** is fully distilled (below) and *is* implementable; the
**miter crossing** is distilled to implementable depth for the single-face reflex
**outer** miter (cases (1)–(3)), the **multi-face** reflex outer miter (case (4)) —
the case where the reflex sector absorbs several unbeveled legs and the outer miter
splits the sector's boundvert across the wide arc — the **flagged absorbed leg**
(case (4b), which lifts case (4) off its "legs are unflagged" assumption) — and the
**inner** miter (case (6)). The headline result, and the one an implementor most often gets wrong: **a
miter's fill chain is a corner run, so it inherits the seam / sharp bit under the
unconditional §6.7.1.1 AND — not under `mark_seam` / `mark_sharp`.** At a
single-face reflex sector that AND passes whenever both flanking beveled edges are
flagged (case (3)); at a multi-face one the (unflagged) absorbed legs break it
(case (4)). Case (5) states separately what the miter does to mechanism (2)'s ring
walk — and gives that walk's **termination clause**, without which a junction with
a single flagged edge over-flags its whole ring.

**Case (6) is not a footnote to the outer cases.** It states that none of the rule
depends on the miter being the *outer* one — but it is also the section's **only
oracle-pinned inner-miter treatment**, and the junction it works reaches the
desynchronised ring walk of case (5) *for free*: its split sectors sit on the bunch
side, exactly where the bridge spans run, so no special flag placement is needed to
drive the desync there.

Case (5)'s criterion is pinned by **two** contrast pairs, one per miter kind, and it
takes both to show that the criterion is the **span's ring path** and not the miter's
kind or presence:

- the **narrow** pair, on case (6)'s **inner**-miter junction: a single-step span
  whose anchor sits right beside the split sector (parameter wholly inert) against
  one whose anchor is followed by the *unsplit* sector (parameter bridges normally);
- the **long-span** pair, on case (4)'s **outer**-miter octagonal driver: an `m = 2`
  span that crosses a split sector its anchor never touches (`ARC`, half the bridge
  erased) against the same input with the sector unsplit (`SHARP`, full bridge).

Read (5) and (6) together.

- **Terminal far ends.** At a terminal — an endpoint where only **one** beveled
  edge arrives (§8.3.0.1) — mechanism (2) is inert, exactly as for the isolated
  single edge at `segments = 1` (§6.7.3): its "two or more beveled edges meet"
  precondition fails. At a valence-3 terminal there is no junction fill face at
  all — the terminal resolves to exactly two boundverts and the through-strip is
  simply capped by its own profile chain (the single fan/poly fill face appears
  only at valence ≥ 4, §8.3.0.1) — so there is no patch for the extension to walk.
  So at a valence-3 terminal only **mechanism (1)** applies — the
  through-strip's two outer longitudinal edges (§6.7.5.2) carry `E`'s flag, and
  the mirrored far-end cross-section chain (§8.3.0.1) is **not** bridged by
  mechanism (2), which never runs here.

  Mechanism (1)'s *corner-run* half, however, is **not** vacuous at a terminal, and
  the earlier flat claim that "no far-end cross-section edge is ever added to the
  seam" over-stated it. The far-end chain is the rebuilt boundary of the face that
  **absorbs** the terminal — the surviving face lying between the terminal's two
  unbeveled legs — so by §6.7.1.1(a′) it **is** that face's corner run, and it
  carries the flag exactly when **both** of that face's `v`-incident original edges
  carry it. At a valence-3 terminal those two edges are the terminal's **two
  unbeveled legs** (the beveled edge `E` is not incident to the absorbing face at
  all), so the correct statement is conditional:

  > **At a valence-3 terminal, the far-end cross-section chain is flagged iff both of
  > that terminal's two unbeveled legs are flagged** — and when it is, **all `segments`
  > edges of it** are, not just one. It stays clean in the fixtures whose legs are
  > unflagged — which is the *usual* case (a seam typically arrives along the beveled
  > edge, not along the legs), but not a rule. `E`'s own flag can never reach the
  > far-end chain, because `E` is not one of the absorbing face's two `v`-incident
  > edges: the AND it is not part of cannot pass on its account.

  **The valence-3 qualifier is load-bearing, not decorative.** The rule above is a
  *derived* statement of §6.7.1.1(a′), and the derivation uses valence 3 twice: it is
  what makes the far-end chain the corner run **of a rebuilt original face** (the
  single absorbing face), and it is what makes "the terminal's unbeveled legs" a
  **pair**, so that "both" names a two-input AND. At a terminal of valence `≥ 4`
  neither step survives: there are `≥ 3` unbeveled legs, so "both legs" is undefined,
  and per §8.3.0.2 the far-end chain bounds the **new fan / poly fill face** rather
  than a rebuilt original — the corner-run AND has no rebuilt face to run on there.
  The `≥ 4` case is therefore **stated but not pinned**; see the list at the end of
  §6.7.5.5. Do not lift the "both legs" phrasing out of its valence-3 context.

  This is the faithful multi-segment lift of §6.7.3 and *is* implementable; what is
  **not** distilled is any hypothetical *bridging* that would carry a seam *across* a
  terminal from one side of the disk to another — that would be mechanism (2), and
  mechanism (2) does not fire at a terminal.

  **The flagged-leg branch is oracle-established at valence 3** (it was un-pinned in
  earlier drafts). Bevel one edge of a cube, whose both endpoints are valence-3
  terminals, and read the flag count back off the result — the whole rule is visible in
  three rows, and it is **unconditional**: identical with `mark_seam` / `mark_sharp` on
  and off, as mechanism (1) must be.

  | terminal's legs flagged | flagged edges attributable to that terminal |
  |---|---|
  | neither | 0 |
  | one | 1 — the surviving leg only; the far-end chain stays **clean** |
  | both | `2 + segments` — the two surviving legs **plus every edge of the far-end chain** |

  The jump from one leg to two is **non-linear** (`1 + 1 = 2 + segments`, not `2`),
  which is the signature of an AND rather than an OR, and it is what the contrast arm
  exists to pin: an implementation that flagged the chain whenever *any* incident
  original was flagged, and one that never flagged it at all, each satisfy one row and
  fail the other. At `segments = 1` the "chain" is the single cross edge joining the
  strip's two terminal boundverts (`2 + 1 = 3` — the reduced instance already pinned
  cross-backend); at `segments ≥ 2` it is the full `segments`-edge profile chain, and
  **every** edge of it rides the flag together, exactly as a corner run does anywhere
  else (§6.7.1.1(a′)). Each terminal is judged independently: flag both legs at *both*
  ends of the beveled edge and the counts simply add.

  **Oracle-pinned** by
  `bevel_edge_mark_seam_terminal_far_end_chain_flagged_when_both_legs_seamed_multisegment_cube`
  (`segments = 2` and `3`, with the on/off unconditionality read-back), its
  `mark_sharp` companion
  `bevel_edge_mark_sharp_terminal_far_end_chain_flagged_when_both_legs_sharp_multisegment_cube`,
  and the mandatory contrast
  `bevel_edge_mark_seam_terminal_far_end_chain_clean_when_one_leg_seamed_multisegment_cube`.
  These three are **runnable self-test scaffolds** (both sides run the BMesh FFI inside
  a `STUB` block), so they pin the **oracle**; the `segments = 1` reduced instance is a
  real cross-backend arm and passes un-ignored
  (`bevel_edge_terminal_absorbed_corner_flags_cross_edge_when_both_legs_seamed_cube`).
- **Miter crossings.** How the seam / sharp flags behave when a beveled run meets
  a **reshaped miter corner** (the `SHARP` / `PATCH` / `ARC` outer/inner miters of
  §8.9) is the subtlest case, and it splits into **two independent questions**,
  which earlier drafts of this section conflated. Keep them apart:

  - **(i) Does the miter's own fill chain inherit the flag?** This is a
    **mechanism (1)** question, and the answer is **yes, under the §6.7.1.1(a′)
    corner-run AND** — the miter splits a sector's boundvert, so that sector's
    rebuilt face acquires a corner *run* whose edges are the fill chain, and a
    corner run is flagged exactly when both of the face's `v`-incident original
    edges are flagged. Being mechanism (1), it fires **whether `mark_seam` /
    `mark_sharp` are on or off**. This is the point the guide previously got
    wrong (it claimed the fill "descends from no flagged edge" and stays inert);
    the fill chain descends from the reflex face's own `v`-incident original
    edges, which at a *single-face* reflex sector are precisely the two flanking
    **beveled** edges.
  - **(ii) Does the miter desynchronise mechanism (2)'s ring walk?** This is a
    **mechanism (2)** question and is entirely separate. The bridging (§6.7.5.3)
    walks the junction's **outermost boundvert ring**, and for each flagged edge
    steps forward a number of ring boundverts equal to the following gap's length
    *counted in beveled edges*. That is a beveled-edge count applied as a
    boundvert count; the two agree only while the ring carries **exactly one
    boundvert per sector**. Absorbed unbeveled legs preserve that identity: they
    add **no ring vertex of their own** — at a miter-free sector they re-point onto
    that sector's single existing boundvert (§7.6.1); at a *mitered* sector they
    re-point onto whichever ring vertex the miter mode assigns them (the hub `B_2`
    under `PATCH`, an arc sample under `ARC` — §8.9.2), which the miter had already
    created. Either way the leg contributes nothing to the ring's vertex count. A
    **miter breaks the identity**: it inserts one extra boundvert (`ARC`) or two
    (`PATCH`) into its sector (§8.9.2 / §8.9.6). Whether that desynchronises a given
    bridge depends on **whether the split sector's boundverts fall inside the
    boundvert span that bridge steps across** — see case (5).

  Cases (1)–(4) below work question (i) out; case (5) states the answer to (ii);
  case (6) says which of the two miters (outer / inner) any of it depends on
  (answer: neither — it depends only on the boundvert **split**).

  1. **Mechanism (1)'s *longitudinal* half is never affected by any miter.** The
     unconditional per-edge attribute copy onto each seamed / sharp strip's **two
     outer longitudinal edges** (§6.7.5.2) is a property of the rebuilt adjacent
     faces, not of the junction ring, so it fires identically with or without a
     miter. A seam therefore always runs up each flanking seamed strip's two outer
     longitudinal edges and arrives at the junction's boundverts, miter or no miter.
     (Mechanism (1)'s *corner-run* half — §6.7.1.1(a′) — **is** affected: a miter
     is precisely what gives a sector's face a non-empty corner run. That is cases
     (2)–(4).)

  2. **A single seamed edge into a miter junction leaves the *parameter* inert —
     and the fill inert too, but for the corner-run reason.** With only one seamed
     beveled edge there is no gap (no unseamed beveled edge flanked on both sides
     by seamed ones), so mechanism (2) never runs — exactly as for the isolated
     single edge (§6.7.3). The flag appears solely through mechanism (1). The
     miter's fill chain **is** a corner run (§6.7.1.1(a′)) and so *is* a candidate
     for inheritance — but the reflex face's two `v`-incident original edges are
     the two flanking beveled edges, and only **one** of them is seamed, so the
     corner-run AND fails and the fill chain stays **unflagged**. The seam runs up
     the seamed strip's two outer longitudinal edges to the miter boundvert and
     stops there. This holds for every `miter_outer` / `miter_inner` setting — with
     one flagged flank there is nothing for the AND to pass. Pinned by
     `bevel_edge_mark_seam_single_edge_into_reflex_miter_is_inert_single_face_junction`.

  **The picture cases (3) and (4) turn on.** The whole difference between them is
  *how the reflex sector's rebuilt faces divide up the ring*, because the corner-run
  AND is evaluated **once per rebuilt face**. Both pictures below are the **same
  producible configuration** — `miter_outer = ARC`, `segments = 2`, which is the
  smallest setting the outer miter fires at (it only engages at `segments ≥ 2`,
  §8.9.2) — drawn with the mitered sector's outermost ring flattened out, from the
  reflex sector's leading beveled flank `g_L` round to its trailing flank `g_R`.
  Under `ARC` the sector's ring is the arc's three samples `s_0 = B_1`, `s_1`,
  `s_2 = B_3` (§8.9.2.2's names), so the **fill chain is the two edges**
  `(B_1, s_1)` and `(s_1, B_3)` — the `ARC` row of case (3)'s table below. `✔` marks
  a flagged original edge, `✘` an unflagged one; `═` a flagged new edge, `─` an
  unflagged one, and each `║` **column** stands for a flanking strip's **two** flagged
  outer longitudinal edges (one per side of the strip, §6.7.5.2 — drawn as a single
  visual line, hence the `║×2` annotation), which mechanism (1)'s longitudinal half
  flags unconditionally in *both* pictures.

```
  (3) SINGLE-FACE reflex sector — no absorbed legs; ONE rebuilt face f
      spans the whole arc.   [miter_outer = ARC, segments = 2]

        g_L(✔) ║×2               ║×2 g_R(✔)
               ║                   ║
              B_1 ═════ s_1 ═════ B_3
               └──────── f ────────┘

      f's two v-incident originals = { g_L , g_R }   → AND(✔,✔) = TRUE
      f's corner run = (B_1,s_1), (s_1,B_3)          → BOTH flagged (═)

  (4) MULTI-FACE reflex sector — MINIMAL SCHEMATIC of the same partition:
      the SAME arc, but the sector absorbs two unbeveled legs L_1, L_2.
      (The oracle-pinned octagonal driver absorbs FOUR legs and rebuilds the
      sector as FIVE faces, §8.9.2.2; the extra faces are further pinched
      flank/leg triangles with EMPTY corner runs, so the conclusion below is
      unchanged — two legs is simply the smallest partition that shows it.)
      Under ARC the two outermost legs take profile-sample indices 0 and
      `segments` (§8.9.2), i.e. they re-point onto the arc's ENDS B_1 and
      B_3.  They insert no ring vertex and subdivide no chain.

        g_L(✔) ║×2               ║×2 g_R(✔)
               ║                   ║
              B_1 ───── s_1 ───── B_3
              ╱                     ╲
        L_1(✘)         f_mid         L_2(✘)
        (f_lead is pinched to B_1; f_trail is pinched to B_3)

      f_lead   originals = { g_L , L_1 } → AND(✔,✘) = FALSE
               corner run = { B_1 } alone — ZERO edges: nothing to flag
      f_mid    originals = { L_1 , L_2 } → AND(✘,✘) = FALSE
               corner run = (B_1,s_1), (s_1,B_3) — the WHOLE fill chain
      f_trail  originals = { L_2 , g_R } → AND(✘,✔) = FALSE
               corner run = { B_3 } alone — ZERO edges: nothing to flag

      ⇒ the one face that OWNS the fill chain is flanked by two unflagged
        legs; the two faces that touch a flagged beveled edge own NO fill
        edge at all.  The whole fill stays unflagged (all ─).
```

  The arc, its three ring verts, its two fill edges and the two flagged flanks are
  *identical* in both pictures — and so are the four `║` longitudinal edges. The
  **only** thing that changed is the **face partition** of the reflex sector: where
  (3) has one face owning the whole run, (4) has three in the schematic (five on the
  four-legged octagonal driver the arms actually run, §8.9.2.2 — the surplus faces are
  empty-corner-run triangles, so the accounting below is the same), and the absorbed
  legs decide which of them owns what. Read off the real `ARC` rebuild (§8.9.2.2): a face's
  boundary threads the inclusive run of arc samples between its two bounding legs'
  assigned indices. With two legs the assignment is `L_1 → 0`, `L_2 → segments`, so
  `f_mid` (bounded by `L_1` and `L_2`) threads the **whole** run `s_0 … s_2` while
  each flank face (bounded by a beveled flank and one leg, whose indices coincide at
  a single end sample) threads a **single** sample and therefore has an **empty**
  corner run. The legs do **not** cut the chain into sub-chains — they cut the
  *sector* into faces, and the chain lands, entire, in the one face whose two
  originals are both unflagged.

  **The conclusion is mode-independent — check it against the other constructions.**

  - **`ARC`, odd leg count.** The single middle leg takes the bulge index
    `segments / 2` (§8.9.2), so it *does* fall on an interior sample and the run
    *is* cut in two — e.g. at `segments = 2` the two straddling faces own
    `(B_1, s_1)` and `(s_1, B_3)` respectively. But each straddling face still has an
    **unflagged leg on at least one side**: `L_mid` bounds both of them, and their
    other bounding original is either a further leg (three or more legs:
    `{L_k, L_mid}` / `{L_mid, L_(k+1)}`) or a flagged beveled flank (exactly one leg,
    which is also odd: `{g_L, L_mid}` / `{L_mid, g_R}`). Either way `L_mid` is
    unflagged, so both ANDs are still FALSE. Fill inert.
  - **`PATCH`.** There is no run to tile at all: every absorbed leg attaches to the
    single hub `B_2` and each interior reflex face is the bare triangle
    `[B_2, R_k, R_(k+1)]` (§8.9.2.1) — a corner run of **one vertex, zero edges**.
    The only non-empty corner runs in the sector are the two flank faces' **patch
    legs** (`B_1 → SH_lead → B_2` and `B_3 → SH_trail → B_2`), and their bounding
    originals are `{g_L, L_first}` and `{L_last, g_R}` — one flagged, one not. Both
    ANDs FALSE. Fill inert.
  - **`SHARP`.** No split, no fill chain, nothing to flag either way.

  In all three the reason is the same and it is *not* "the fill descends from
  nothing": it is that the multi-face partition puts an **unflagged leg on at least
  one side of every face that owns a fill edge**, while every face flanked by a
  flagged beveled edge owns no fill edge. That is the whole of case (4).

  3. **Two seamed flanks at a single-face reflex miter: the fill chain *is*
     flagged.** For a **single-face reflex outer miter** — a reflex sector that is
     one wide face with no absorbed unbeveled legs (§8.9.2) — that one wide face's
     two `v`-incident original edges *are* the two beveled edges flanking the reflex
     sector. When **both** of them are flagged, the corner-run AND of §6.7.1.1(b)
     passes and **every edge of the miter fill chain is flagged**. Concretely, for
     a sector split into `p` miter boundverts (`p = 2` for `ARC`, `p = 3` for
     `PATCH`, `p = 1` for `SHARP`), the chain has `(p − 1) · segments` edges and
     **all** of them carry the flag:

     | `miter_outer` | boundverts in the reflex sector | fill-chain edges at `segments = 2` | flagged when both flanks flagged |
     |---|---|---|---|
     | `SHARP` | 1 (no split) | 0 — there *is* no fill chain | — (nothing to flag) |
     | `ARC`   | 2            | 2                                  | both |
     | `PATCH` | 3            | 4                                  | all four |

     Because this is mechanism (1), it fires **with `mark_seam` / `mark_sharp` off
     as well as on** — the parameter does not gate it. So a seam runs up one
     flanking strip's longitudinal edges, **continues across the arc / patch fill**,
     and runs back down the other flanking strip: the seam *does* cross the reflex
     miter corner. This is orthogonal to whatever mechanism (2) is doing on the
     narrow (bunch) side of the ring: a gap there is bridged by its own
     `segments`-run exactly as at a miter-free junction (§6.7.5.3) — but *only*
     because in this configuration the split sector's boundverts happen to lie
     outside every bridge's span. That is a property of the configuration, not a
     theorem; case (5) says when it fails.

     **Worked shape.** Apex `v0` of a solid whose disk at `v0` is two narrow
     triangles plus one wide quad; bevel all three apex edges, `segments = 2`,
     `miter_outer = ARC`, with the two edges flanking the wide quad seamed and the
     middle (narrow-side) edge unseamed. The result carries **8** seam edges:
     `2 × 2 = 4` outer longitudinal edges (mechanism (1), §6.7.5.2), `1 × segments
     = 2` gap-bridge edges across the unseamed middle edge (mechanism (2),
     §6.7.5.3), and `(2 − 1) × segments = 2` arc-fill edges across the reflex sector
     (mechanism (1) via the corner-run AND). Turning `mark_seam` **off** removes only
     the 2 gap-bridge edges — the 4 longitudinal and the 2 arc-fill edges remain,
     which is the sharpest available demonstration that the fill chain is *not*
     parameter-gated.

     **Pin status.** The A/B arm for this case,
     `bevel_edge_mark_seam_gap_bridge_with_reflex_miter_single_face_junction`, is a
     **real cross-backend test that passes un-ignored**. It was held `#[ignore]`d for
     one cycle while the implementation lacked the per-rebuilt-face corner-run AND
     (and so left the fill chain clean, at 6 seam edges instead of 8); both the guide
     gap and the implementation gap are now closed, and the arm runs as a routine
     parity pin. This case is therefore the **strongest** pin in §6.7.5.4: both
     backends are held to the rule, not just the oracle. The inner-miter arms of case
     (6) are weaker — they are self-test scaffolds, oracle-only (see case (5)'s "Read
     the pin honestly").

  4. **The multi-face reflex miter: the fill chain stays inert — because the
     absorbed legs break the AND, not because the fill "descends from nothing".**
     A **multi-face reflex miter** is the richer reflex configuration where the
     `> 180°` sector is not one wide face but a **fan of faces separated by absorbed
     unbeveled legs**; the outer miter reshapes that wide arc and splits the sector's
     boundvert exactly as in case (3) (§8.9.2 / §8.9.6). The observed outcome — **no
     fill edge is ever flagged, even with both flanking beveled edges flagged** —
     looks like the opposite of case (3), and the reason is the **face split**, not
     the miter:

     - The corner-run AND of §6.7.1.1(b) is evaluated **once per rebuilt face**, over
       *that face's* two `v`-incident original edges. In the single-face reflex
       sector there is one face and its two `v`-incident edges are the two flanking
       **beveled** edges — flag both and the AND passes (case (3)).
     - In the multi-face reflex sector the sector is rebuilt as **several** faces —
       two **flank** faces (each bounded by one beveled flank and the nearest absorbed
       leg) and one or more **interior** faces (bounded by two absorbed legs). The
       fill chain does not vanish; it is **distributed over those faces** by the miter
       mode's own face-boundary rule (§8.9.2.1 for `PATCH`, §8.9.2.2 / §8.9.2.3 for
       `ARC`), and every rebuilt face's corner run is whatever part of the ring it
       owns — **possibly none**. That last possibility is the crux, and it is why the
       "each fan face gets a sub-chain" picture is wrong: under `PATCH` every interior
       face is the bare triangle `[B_2, R_k, R_(k+1)]` fanning to the hub and so has a
       corner run of **one vertex, zero edges**; under `ARC` the faces tile *runs* of
       arc samples whose lengths follow the leg-index assignment, and most runs are a
       **single** sample (again zero edges).
     - Wherever a fill edge *does* land, the face that owns it is flanked by an
       absorbed **unbeveled leg** on at least one side — an interior face by legs on
       both sides, a flank face by its beveled flank on one side and a leg on the
       other. Unbeveled legs are, in every fixture pinned here, **unflagged**, so
       every such AND fails. And the faces that *do* touch a flagged beveled edge —
       the two flank faces — own either an empty corner run (`ARC`, where the flank
       face's run collapses to the single end sample `B_1` / `B_3`) or a patch leg
       whose *other* bounding original is an unflagged leg (`PATCH`). Either way:
       **no flagged fill edge anywhere.**
     - So case (4) is not a different rule; it is the **same** rule (the corner-run
       AND) evaluated on the sector's **real face partition**, which happens to put an
       unflagged leg on at least one side of every face that owns a fill edge. See the
       flattened-arc figure above and the mode-by-mode check that follows it.

     **Scope: this case assumes the absorbed legs are unflagged.** Every fixture
     pinned *in this case* leaves them so, and the result above ("the whole fill stays
     inert") is stated **for that configuration**. A *flagged* absorbed leg changes
     **both** mechanisms at once — it feeds mechanism (1)'s AND *and* it delimits and
     anchors in mechanism (2)'s walk. Earlier drafts declined to predict the combined
     outcome. **They no longer need to: it is worked out and oracle-established in
     case (4b) below, and it required no new rule — only the two existing rules,
     applied to legs as first-class disk edges.**

     **What the legs do *not* do to mechanism (2).** An absorbed leg — flagged or not
     — **inserts no ring vertex**: it re-points onto a ring vertex the sector already
     has (its single boundvert at a miter-free sector, §7.6.1; the hub `B_2` or an arc
     sample at a mitered one, §8.9.2). So the legs are *not* what puts mechanism (2)'s
     ring walk out of registration — **the miter's boundvert split is**, and it does so
     at a mitered sector whether or not any leg was absorbed. Case (5)'s criterion
     therefore applies to case (4)'s junction exactly as it applies to case (3)'s, and
     must be evaluated there too; do **not** read this paragraph as licence to skip it.
     What is true is the narrower statement: an *unflagged* absorbed leg is skipped by
     the gap count (§6.7.5.3 step 1) and adds no step to any span, so a gap whose span
     steps over one bridges its own `segments`-run and nothing more. An implementor who
     has cases (1)–(3) needs to add nothing for case (4) beyond keeping the gap count
     indexed on **beveled edges** and evaluating the corner-run AND **per rebuilt
     face**, over the miter mode's real face partition.

     **Oracle-pinned.** Verified by reading the seam / sharp flag state back off the
     result edges (the read-back path is §9's)
     after beveling bunched apex edges of a valence-8 reflex junction (the
     octagonal-bipyramid multi-face reflex driver, §8.9.2) with `miter_outer` set
     to each of `SHARP` (no boundvert split), `ARC` (one extra boundvert), and
     `PATCH` (two): mechanism (1) flags exactly the two outer longitudinal edges of
     every flanking flagged strip; each interior gap of length `m` (beveled edges)
     adds exactly `m · segments` outermost-ring seam / sharp edges when the parameter
     is on (and zero when off); **no arc / patch fill edge is flagged** (the fan's
     unflagged absorbed legs break every corner-run AND); and a gap whose span steps
     over an absorbed unbeveled leg bridges its own `segments`-run and nothing more.
     The `PATCH` and `SHARP` arms additionally read the seam-edge count back directly
     and assert the on−off delta is exactly `m · segments` (`= 4` for the contiguous
     length-2 gap at `segments = 2`). The scaffolds
     `bevel_edge_mark_seam_multi_face_reflex_miter_gap_bridge_octagonal` (`ARC`,
     contiguous length-2 gap),
     `bevel_edge_mark_sharp_multi_face_reflex_miter_gap_bridge_octagonal` (`ARC`,
     its sharp companion),
     `bevel_edge_mark_seam_multi_face_reflex_miter_absorbed_leg_gap_octagonal`
     (`ARC`, absorbed-leg-in-gap length-1 case),
     `bevel_edge_mark_seam_multi_face_reflex_miter_gap_bridge_octagonal_patch`
     (`PATCH`, the maximal-boundvert case, with the `= 4` seam-delta read-back), and
     `bevel_edge_mark_seam_multi_face_reflex_miter_gap_bridge_octagonal_sharp`
     (`SHARP`, the zero-boundvert baseline, with the same read-back) pin this.

     ---

     **Case (4b) — a *flagged* absorbed leg. The established rule.** This is the
     configuration case (4) used to decline to predict. It is now driven against the
     oracle on case (4)'s own octagonal apex, and the outcome is **exactly** what the
     two mechanisms give when a leg is treated as a **first-class disk edge**. No new
     clause is needed; what *is* needed is one definition, which both mechanisms then
     share:

     > **A leg's ring vertex — the canonical definition.** An unbeveled leg has no
     > boundvert of its own. It **re-points** onto exactly one vertex of the outermost
     > ring — its sector's single boundvert at a miter-free sector (§7.6.1), the hub
     > `B_2` under `PATCH`, its assigned arc sample under `ARC` (§8.9.2). Call that its
     > **ring vertex**. It is the leg's stand-in in **both** mechanisms: it terminates
     > the leg's side of a rebuilt face's **corner run** (mechanism (1),
     > §6.7.1.1(a′)), and it is the leg's **span-start** (mechanism (2), case (5)'s
     > walk, which cites this definition rather than restating it). One definition, two
     > uses — and the oracle honours both.

     Everything below is read off the octagonal multi-face reflex apex: four adjacent
     beveled edges `g_1 … g_4` in disk order, the `> 180°` reflex sector between `g_4`
     and `g_1` absorbing four unbeveled legs `L_5 … L_8` (in disk order after `g_4`),
     `segments = 2`. **Boundvert naming follows §8.9.2.1 / §8.9.2.2 throughout**: the
     sector's two flanking boundverts are `B_1` (on the leading flank `g_4`) and `B_3`
     (on the trailing flank `g_1`); `B_2` exists **only** under `PATCH`, where it is the
     promoted **hub** — under `ARC` there is no `B_2`, the arc simply runs from `B_1` to
     `B_3` through its interior samples. The sector's ring, per outer-miter mode, and
     where the legs land (`·` marks an interior fill sample):

     ```
     SHARP   g_4 ── B ── g_1
             fill chain: none (no split; B_1, B_2, B_3 all collapse to B)
             legs: L_5, L_6, L_7, L_8  → B

     ARC     g_4 ── B_1 ──·── B_3 ── g_1
             fill chain: B_1 ──·── B_3      (segments = 2 edges, 1 interior sample)
             legs: L_5, L_6 → B_1           L_7, L_8 → B_3

     PATCH   g_4 ── B_1 ──·── B_2 ──·── B_3 ── g_1
             patch leg A: B_1 ──·── B_2     (segments edges)
             patch leg B: B_2 ──·── B_3     (segments edges)
             legs: L_5, L_6, L_7, L_8  → B_2  (the hub)
     ```

     **(1) Mechanism (1): the fill lights up in *patches*, and the patch is a face's
     corner run.** The AND is unchanged — for every rebuilt face, AND its two
     `v`-incident originals over the ring run between their **ring vertices** — but a
     flagged leg can now make it pass. Which fill edges that reaches is decided
     entirely by the miter mode's face partition, i.e. by *which face owns which run*:

     | mode | face | its two originals | its corner run | flagging both ⇒ |
     |---|---|---|---|---|
     | `ARC` | the fan face between `L_6` and `L_7` | two legs | `B_1 → B_3` — the **whole** fill chain | the entire fill chain, `segments` edges |
     | `ARC` | fan faces `(L_5,L_6)`, `(L_7,L_8)` | two legs | **empty** (both legs share a ring vertex) | nothing |
     | `ARC` | the two flank faces `(g_4,L_5)`, `(L_8,g_1)` | one beveled, one leg | **empty** (flank and leg share `B_1` / `B_3` respectively) | nothing |
     | `PATCH` | every interior fan face | two legs | **empty** (all legs share the hub `B_2`) | nothing |
     | `PATCH` | leading flank face `(g_4,L_5)` | one beveled, one leg | patch leg A, `B_1 → B_2` | that patch leg, `segments` edges |
     | `PATCH` | trailing flank face `(L_8,g_1)` | one leg, one beveled | patch leg B, `B_2 → B_3` | that patch leg, `segments` edges |
     | `SHARP` | any | — | **empty** (no split, no fill) | nothing |

     So the two modes light up under **opposite** flag patterns, which is the cleanest
     possible statement that the rule is the partition and not the fill: under `ARC` it
     takes the **two legs that bound the fill run** (`L_6` and `L_7` — the pair whose
     ring vertices are the sector's two boundverts) and the flanks are irrelevant;
     under `PATCH` it takes a **beveled flank plus its nearest leg** and the interior
     legs are irrelevant. A non-adjacent leg pair (`L_5`, `L_7`) flags nothing under
     either — no single face is bounded by both. Read against case (4): the fill was
     inert there not because the fill is unflaggable but because *every* face owning a
     fill edge had an unflagged leg on one side. Flag the right legs and the same AND
     fires. As always this is mechanism (1), so it fires with `mark_seam` /
     `mark_sharp` **off** as well as on.

     **(2) Mechanism (2): a flagged leg delimits *and* anchors.** Both halves of case
     (5)'s walk apply to it verbatim. The delimiting half is observable in its purest
     form at a junction with only **one** flagged beveled edge — where the leg-blind
     reading predicts the walk **aborts** (case (2)'s termination clause) and bridges
     nothing:

     - flag `g_1` and the leg `L_6`. The run from `g_1` counts `g_2, g_3, g_4`
       (`m = 3`) and is terminated by `L_6`; the bridge lays `m · segments = 6`
       outermost-ring edges across those three chains. `L_6`'s own span then counts
       `m = 0` (the next flagged edge is the anchor `g_1`) and records nothing. With
       `L_6` **unflagged**, the identical input bridges **nothing at all** — one
       flagged beveled edge, walk aborts. `6` versus `0`: the leg is doing all the
       work, and the leg-blind reading cannot produce it. All three outer-miter modes
       agree here (the span runs entirely on the *bunch* side and never enters the
       sector).

     The anchoring half needs the flags placed so that the **leg** is the only edge
     with a non-empty run after it, and it brings case (5)'s desync with it:

     - flag `g_4` and the leg `L_6`. The run from `g_4` hits `L_6` at once
       (`m = 0`, nothing recorded); the **leg** anchors the junction's only span,
       `m = 3` (`g_1, g_2, g_3`), laid from `L_6`'s ring vertex.
       - `SHARP` — `L_6`'s ring vertex is the sector's single boundvert `B`, the ring
         is in registration, and all three chains are flagged: `+6`.
       - `ARC` — `L_6`'s ring vertex is `B_1`, the boundvert on the sector's **leading**
         side, so the span's **first** step is spent crossing the fill chain
         `B_1 → B_3`. That chain is the fan face `(L_6,L_7)`'s corner run, and *that*
         face's AND is FALSE here (`L_7` is unflagged), so mechanism (1)'s later assign
         **clears** it. Two chains survive, `g_3`'s is never reached: `+4`, not `+6`.
       - `PATCH` — same shape: `L_6`'s ring vertex is the hub `B_2`, so the first step is
         burnt on **patch leg B**, `B_2 → B_3` — the corner run of the *trailing* flank
         face `(L_8, g_1)`, whose AND is FALSE (`L_8` is unflagged), so it too is cleared:
         `+4`.

       The desync criterion of case (5) is therefore **agnostic to what anchored the
       span**. A leg-anchored span crossing a split sector comes up short exactly as a
       beveled-anchored one does, and the shortfall is again an *absence*, never a
       misplaced flag.

     Summary of the read-backs (seam-edge counts on the whole result mesh; `OFF` is
     mechanism (1) alone, and every leg that survives keeps its own flag, so it
     contributes 1 each). **Every row here is *asserted* by an arm** — a count read back
     off the oracle inside the scaffold named in the last column, not a number this
     guide derived and left unchecked:

     | flags | `miter_outer` | OFF | ON | ON − OFF | asserted by |
     |---|---|---|---|---|---|
     | `g_1` only (leg-unflagged contrast) | any | 2 | 2 | 0 — walk aborts | `…unflagged_absorbed_leg_leaves_lone_flagged_edge_inert…` |
     | `g_1`, `L_6` | `SHARP` / `ARC` / `PATCH` | 3 | 9 | **6** = `m · segments`, `m = 3` | `…flagged_absorbed_leg_anchors_bridge_span…` |
     | `g_4` only (leg-unflagged contrast) | any | 2 | 2 | 0 — walk aborts | `…unflagged_absorbed_leg_leaves_lone_flagged_edge_inert…` |
     | `g_4`, `L_6` | `SHARP` | 3 | 9 | **6** — leg-anchored, in registration | `…flagged_leg_anchored_span_desyncs_at_split_sector…` |
     | `g_4`, `L_6` | `ARC` / `PATCH` | 3 | 7 | **4** — leg-anchored, **desynced** | `…flagged_leg_anchored_span_desyncs_at_split_sector…` |
     | `g_1`, `g_4`, `L_6`, `L_7` | `ARC` | 8 | 12 | 4 — and the OFF baseline of 8 *contains the 2 fill-chain edges* (mechanism (1)) | `…flagged_leg_pair_flags_arc_fill_run…` |
     | `g_1`, `g_4`, `L_6`, `L_7` | `PATCH` | 6 | 10 | 4 — no fill edge: both legs share the hub `B_2`, so their fan face's run is empty | `…flagged_leg_pair_flags_arc_fill_run…` (the `PATCH` mirror-negative) |
     | `g_1`, `g_4`, `L_5` | `PATCH` | 7 | 11 | 4 — the OFF baseline of 7 *contains the 2 patch-leg edges* | `…flagged_leg_and_flank_flags_patch_leg…` |
     | `g_1`, `g_4`, `L_5` | `ARC` | 5 | 9 | 4 — no fill edge: the flank face's run is empty (flank and leg share `B_1`) | `…flagged_leg_and_flank_flags_patch_leg…` (the `ARC` negative) |

     **Implementor consequence — and it is a small one.** Do **not** special-case
     flagged legs. Give every leg its ring vertex, feed legs to the corner-run AND like
     any other `v`-incident original, and let the gap walk delimit on **every** flagged
     disk edge while counting only beveled ones. Both mechanisms then produce the
     oracle's answer with no branch on "is this edge beveled". The failure modes to
     watch for are the two readings this case forecloses: a walk that skips unbeveled
     edges entirely (it will bridge nothing in the `g_1 + L_6` row, where the oracle
     bridges six edges), and an AND that keys on boundverts rather than **ring
     vertices** (it will find no run to flag for a face bounded by two legs, and miss
     the entire `ARC` fill chain in the `L_6, L_7` row).

     **Oracle-pinned** by `bevel_edge_mark_seam_flagged_absorbed_leg_anchors_bridge_span_octagonal`
     (the `g_1 + L_6` delimit/bridge row, all three miter modes), its `mark_sharp`
     companion `bevel_edge_mark_sharp_flagged_absorbed_leg_anchors_bridge_span_octagonal`,
     `bevel_edge_mark_seam_unflagged_absorbed_leg_leaves_lone_flagged_edge_inert_octagonal`
     (the shared leg-unflagged contrast for both `g_1`-only and `g_4`-only — without it
     the bridge rows above are attributable to the fixture rather than to the leg),
     `bevel_edge_mark_seam_flagged_leg_anchored_span_desyncs_at_split_sector_octagonal`
     (the `g_4 + L_6` leg-anchored span, `SHARP` `+6` against `ARC` / `PATCH` `+4`),
     `bevel_edge_mark_seam_flagged_leg_pair_flags_arc_fill_run_octagonal` (mechanism
     (1) under `ARC`: the `L_6, L_7` fan face's run, with the single-leg and
     non-adjacent-pair negatives), and
     `bevel_edge_mark_seam_flagged_leg_and_flank_flags_patch_leg_octagonal` (mechanism
     (1) under `PATCH`: the flank face's patch leg, with the `ARC` negative on the same
     input). All six are **runnable self-test scaffolds** — both sides run the BMesh
     FFI inside a `STUB` block — so they pin the **oracle**, not cross-backend
     agreement; the oracle-side read-backs inside them are real pins today and survive
     the stub swap unchanged.

  5. **Does the miter desynchronise mechanism (2)? Sometimes — and the criterion is
     the *span's ring path*, not the miter's presence.** The criterion is pinned in
     **two** instantiations, one on each kind of miter: a **narrow** (single-step)
     span at an **inner** miter (case (6)'s arms), and a **long** (`m = 2`) span at
     an **outer** miter (the long-span pair at the end of this case, which drives the
     desync on case (4)'s own octagonal driver simply by moving the flags to the
     interior pair). The outer-miter arms that **predate** that pair — case (3)'s and
     case (4)'s two-flagged-flank arms, case (2)'s single-flagged-edge arm — all
     *dodge* the configuration, for two different reasons, and the bullets below say
     which reason saves which. Mechanism (2)'s walk (§6.7.5.3) is, faithfully
     stated, *count in beveled edges, step in boundverts*. The full walk, with the
     termination condition that the "idealised" reading of §6.7.5.3 leaves implicit:

     > **The operational walk.** Find any flagged edge around `v`'s disk; call it the
     > **start anchor** `a` and begin there. From the current flagged edge `e`, scan
     > forward in disk order, counting `m` = the number of **beveled** edges among the
     > unflagged edges you pass, and stop as soon as you reach a **flagged** edge `e'`
     > — *any* flagged edge, beveled or not (§6.7.5.3 step 1's delimiter test). Two
     > outcomes:
     >
     > - **You reached a flagged edge `e' ≠ e`.** Record `m` against `e`'s **span-start
     >   ring vertex** (defined below), then set `e := e'` and repeat — **stopping when
     >   `e'` is the start anchor `a`**, at which point every span has been recorded
     >   exactly once and the walk is complete. (Without that outer-loop stop the walk
     >   circles the disk forever: the disk is a *cycle*.)
     > - **You came all the way back round to `e` itself without meeting a different
     >   flagged edge.** Record **nothing** and stop. `e` is the disk's *only* flagged
     >   edge; there is nothing to bridge.
     >
     > **A flagged edge's span-start ring vertex.** For a flagged **beveled** edge this
     > is its **forward-side** boundvert — the boundvert in the sector the walk is about
     > to enter (§7.6.1: `g_k`'s forward-side boundvert is `B_k`). A flagged **unbeveled
     > leg** has no boundvert of its own, so "forward-side boundvert" is undefined for it; use
     > instead its **ring vertex** — case (4b)'s canonical definition, not restated
     > here. That vertex is on the outermost ring and is where the leg's span begins.
     > The walk is thereby total — every flagged disk edge has a span-start — and a
     > flagged leg's span is laid down like any other, from that vertex, at the `m` it
     > recorded. **Oracle-established** (case (4b)); it is no longer a convention this
     > guide adopts for want of a pin.
     >
     > Then, separately, for each span-start ring vertex carrying a recorded `m > 0`:
     > starting at that vertex, flag the next `m` **outermost-ring chains** in ring
     > order.

     **The termination clause is load-bearing.** Without it, a junction with exactly
     **one** flagged beveled edge and `s` beveled edges in total would record
     `m = s − 1` (every other beveled edge is unflagged) and flag nearly the whole
     ring. That is exactly case (2), and §6.7.4 already says it: *"a junction with
     only one seamed edge … is not a gap and bridges nothing."* The walk aborts
     without recording, and case (2)'s inertness — pinned, cross-backend, by
     `bevel_edge_mark_seam_single_edge_into_reflex_miter_is_inert_single_face_junction`
     — is exactly that abort. An implementation that omits the clause over-flags
     catastrophically on the single-flagged-edge junction.

     Given the walk, the desynchronisation question is: *does the recorded `m` (a
     count of **beveled edges**) equal the number of ring chains the span **should**
     cover?* The two agree exactly while the ring carries **one boundvert per
     sector**. A miter's split sector carries two (`ARC`) or three (`PATCH`), so:

     - **Any bridge span whose ring path enters a split sector desynchronises.** The
       span starts at its anchor's forward-side boundvert (§7.6.1) and steps `m` chains forward; if
       the split sector's extra boundverts fall anywhere inside those `m` chains, the
       span burns steps on the **miter fill chain** and comes up short at the far end,
       leaving the last gap edge's own chain unflagged. Operationally, that happens
       whenever the beveled edge immediately **preceding** the split sector in disk
       order (the sector's **leading flank**) is either the span's anchor *or* one of
       the gap's unflagged beveled edges.

     - **The write order settles what a desync actually *looks like*: missing bridge
       edges, never misplaced ones.** The two mechanisms do not run concurrently, and
       the order matters. **Mechanism (2)'s ring walk runs first**; **mechanism (1)'s
       per-rebuilt-face attribute copy runs after it**, and that copy **assigns** — it
       never ORs into whatever is already there. Per §6.7.1 / §6.7.1.1(a′) the pass
       makes two different assignments on a rebuilt original face `f`, and keeping them
       apart is the whole point:

       - every rebuilt **boundary** edge of `f` that descends from an original edge
         (the untouched far-side originals, and each beveled edge's **outer
         longitudinal** edge, which is `f`'s new boundary against that edge's strip)
         takes that original's own flag through the plain §6.5.1 per-edge copy;
       - `f`'s **corner run** — the ring edges lying between the ring verts of `f`'s two
         `v`-incident originals — takes the §6.7.1.1(a′) **AND** of those two originals.

       Only the corner run is the AND's business. So a rebuilt face whose AND is
       **FALSE clears** the flag across its corner run — and *only* there; its
       longitudinal boundary edges keep the flag their originals gave them, which is
       exactly why mechanism (1)'s longitudinal count survives a FALSE AND untouched —
       erasing anything the earlier ring walk had written onto that run.

       The steps a desynced span burns are, by construction, spent on the **miter fill
       chain** — and the fill chain *is* the split sector's rebuilt face's corner run
       (cases (2)–(4), (6)). So those steps are written and then immediately unwritten,
       unless the AND independently passes on that face — in which case the fill chain
       would have been flagged anyway, by mechanism (1), with the parameter off.
       Either way, **mechanism (2) never leaves a mark on a miter fill chain**. The
       span's short far end, by contrast, is a genuine absence: the gap edge's own
       outermost-ring chain is a **junction-patch** edge, owned by the fill patch and
       not by any rebuilt original face, so nothing runs later to write it. Net
       observable effect of a desync, therefore:

       > A desynchronised span shows up as **fewer** flagged edges than the idealised
       > "flag each gap edge's own chain" reading predicts — never as flagged edges in
       > the *wrong* place. Turning the parameter on can, in the fully-desynchronised
       > case, change **nothing at all**: the walk's marks land entirely on corner runs
       > that the subsequent per-face pass clears.

       That last sentence is directly observable. Take the inner-miter junction of
       case (6): an apex whose disk has **three** beveled edges bounding three sectors —
       two narrow (non-reflex) ones and one reflex — with `segments = 2`,
       `miter_inner = ARC`, and **`miter_outer = SHARP`**. The outer setting is
       load-bearing: it leaves the *reflex* sector **unsplit**, so the only split
       sectors in the mesh are the two narrow ones, and every count below is read
       against that. Flag the two beveled edges flanking **one** narrow sector. The
       third beveled edge is the only unflagged one, so there is a **single gap of
       length `m = 1`**, and the span's anchor is the flagged edge whose *following*
       sector is the **split narrow one**. The span's one step therefore lands on that
       sector's 2-edge arc fill chain instead of on the gap edge's own chain. That
       sector's rebuilt face has one flagged and one unflagged `v`-incident original —
       AND **FALSE** — so the per-face pass then clears both of those fill edges again.
       The result carries **6** flagged edges with the parameter **on**: the 4 outer
       longitudinal edges (mechanism (1), §6.7.5.2, `2` per flagged strip) plus the 2
       fill edges of the *other* narrow sector, whose two flanks are both flagged and
       whose AND therefore passes (mechanism (1)'s corner-run AND). Not 8 — the 2 the
       desynced span touched are gone. And **6 with the parameter off as well**: the two
       results are canonically identical, which is the sharpest possible statement that
       the desynced span contributed nothing. (Flip `miter_inner` to `SHARP` on the same
       input — no split, no fill chain — and the same span bridges normally: `4 → 6`, an
       on−off delta of `m · segments = 1 · 2`.)

       **The oracle arms.** This desync is pinned by
       `bevel_edge_mark_seam_inner_miter_arc_flags_fill_chain_single_face_sector` and
       its `mark_sharp` companion
       `bevel_edge_mark_sharp_inner_miter_arc_flags_fill_chain_single_face_sector`,
       which assert exactly the reading above: `ARC` / parameter-off and `ARC` /
       parameter-**on** are **canonically identical** at 6 flagged edges, while `SHARP`
       on the same flagged input goes `4 → 6` when the parameter is turned on.

       **And the contrast arm is what forces that reading.** On its own, "parameter ON
       ≡ OFF" admits a lazier explanation — *the inner miter simply makes `mark_seam` /
       `mark_sharp` inert at this junction*. It does not. Move the two flags one edge
       round the disk, onto the flanks of the **other** narrow sector, and everything
       else stays fixed: same fixture, same `miter_inner = ARC`, same two split narrow
       sectors, same two flagged edges, same single gap of length `m = 1`. The only
       thing that changes is *which* sector follows the span's anchor — and it is now
       the **reflex** one, left unsplit by `miter_outer = SHARP`. The span's one ring
       step lands squarely on the gap edge's own strip chain, exactly as at a
       miter-free junction, and the parameter bridges normally: `6 → 8`, an on−off
       delta of `m · segments = 1 · 2`, with ON canonically **differing** from OFF.
       That is `bevel_edge_mark_seam_inner_miter_arc_bridges_gap_anchored_outside_split_sector`.

       Read as a pair, the two arms say what no single arm can: the desync is **not** a
       property of the miter's existence but of **where the anchor sits** — a span
       desynchronises **iff its ring path enters a split sector**. An implementation
       that "handles miters" by suppressing bridging whenever a miter is present passes
       the first arm and fails the second.

       **Implementor consequence.** Do not try to "fix up" a desync by suppressing the
       ring walk's steps over a split sector, and do not OR mechanism (2)'s marks into
       the final flag state. Run the two mechanisms **in this order**, with mechanism
       (1) **assigning** (not accumulating) each rebuilt face's corner-run flag, and
       the erasure falls out for free. An implementation that runs mechanism (1) first,
       or that ORs, will leave stray flags on miter fill chains that the oracle clears —
       a divergence that only appears in the desynchronised configuration and is
       therefore easy to ship unnoticed.

     - **The earlier "only the immediately-preceding anchor can do it" claim was too
       narrow.** Counter-configuration inside this guide's own model: four beveled
       edges `g_1 … g_4` in disk order, the reflex sector between `g_4` and `g_1`, and
       the two **interior** edges `g_2`, `g_3` flagged. Then `{g_4, g_1}` is a
       legitimate length-2 gap; the span's anchor is `g_3` — **not** the sector's
       leading flank `g_4` — and its two-chain ring path runs `g_4`'s chain, then the
       miter fill chain, missing `g_1`'s chain entirely. The anchor need not touch the
       split sector; only the **span** need cross it.

       **This four-edge counter-configuration is now pinned by its own arms**
       (landed 2026-07-11 — see the three arms named at the end of this case). It is
       deliberately kept distinct from the worked example above: the arms of case (6)
       drive the desync on a **three**-beveled-edge apex, where the split sector
       *immediately follows the anchor* and the span is a single step — the narrow
       form. They confirm the **criterion** ("does the span's ring path enter a split
       sector?") but not the *general* form of it, in which a **longer** span crosses
       a split sector the anchor never touches. That general form is what the arms
       below add.

       **The general form is reachable on a driver this guide already uses**, and the
       oracle behaves exactly as the model above predicts. The recipe (executed
       verbatim by the arms; every number below reproduced first run):

       > Take case (4)'s multi-face reflex apex — the octagonal-bipyramid apex its own
       > arms already drive — with the **four adjacent** apex edges `g_1 … g_4`
       > beveled, `segments = 2`, leaving the `> 180°`
       > reflex sector between `g_4` and `g_1` (the sector that absorbs the four
       > unbeveled legs). Case (4)'s arms flag the two **outer** flanks `g_1`, `g_4`;
       > flag the two **interior** edges `g_2`, `g_3` instead and nothing else changes.
       > Now the gap is `{g_4, g_1}` — length `m = 2`, straddling the reflex sector —
       > and the span's anchor is `g_3`, *not* the sector's leading flank. Run it twice:
       > once with `miter_outer = ARC` (sector split) and once with `miter_outer =
       > SHARP` (sector unsplit). That is the contrast pair.

       Against the oracle, with `mark_seam` off both settings give **4** seam edges (the
       two flagged strips' `2 × segments` outer longitudinals, mechanism (1), §6.7.5.2).
       Turning `mark_seam` **on**:

       | `miter_outer` | reflex sector | seam edges ON | ON − OFF | idealised `m · segments` |
       |---|---|---|---|---|
       | `SHARP` | unsplit — no fill chain | 8 | **4** | 4 — full bridge, walk in registration |
       | `ARC`   | split — 2-edge fill chain | 6 | **2** | 4 — **half the bridge is missing** |

       The `ARC` row is the long-span desync, in the exact shape derived above: of the
       span's two chain-steps, one lands on the gap's own strip chain and the other is
       burned on the reflex sector's **fill chain**, which is that sector's rebuilt
       face's corner run — and whose per-face AND is **FALSE** here (the flanks `g_1`,
       `g_4` are unflagged, and the sector is multi-face besides, case (4)), so
       mechanism (1)'s later assign **clears** those two edges again. Net: `8 − 2 = 6`.
       Fewer flagged edges than the idealised reading predicts, never flagged edges in
       the wrong place — the observable stated in the block quote above, now with a
       **long** span and an anchor that never touches the split sector.

       **The multi-face-ness of the sector does not defeat this** — it is what
       *guarantees* the erasure branch. Case (4)'s point stands unchanged: an unflagged
       absorbed leg re-points onto its sector's existing boundvert and inserts **no**
       ring vertex, so the legs themselves keep the walk in registration; the one thing
       that knocks it out of registration is the **outer miter's boundvert split**,
       which `ARC` performs and `SHARP` does not. The two rows above differ in nothing
       else. And the same absorbed legs force the fill chain's AND to FALSE, so the
       desynced marks are certain to be cleared rather than coincidentally re-flagged.

       So: implement the walk **operationally** — count in beveled edges, step in ring
       boundverts — so both the narrow and the general form fall out together. An
       implementation that flags "one chain per gap edge" reproduces the `SHARP` row
       and misses the `ARC` row by two edges.

       **The long-span arms (landed 2026-07-11).** The pair above is pinned by
       `bevel_edge_mark_seam_multi_face_reflex_miter_arc_desyncs_long_span_octagonal`
       (asserts the OFF baseline of 4 and the desynced `4 → 6`, i.e. ON − OFF = 2
       against the idealised `m · segments = 4`) and its contrast
       `bevel_edge_mark_seam_multi_face_reflex_miter_sharp_bridges_long_span_octagonal`
       (same input, sector unsplit, the full `4 → 8`; it also asserts the two runs'
       OFF baselines *agree*, so the ON delta is attributable to the boundvert split
       and to nothing else). `bevel_edge_mark_sharp_multi_face_reflex_miter_arc_desyncs_long_span_octagonal`
       is the `mark_sharp` companion and reads back the same counts on the sharp bit —
       the desync is a property of the ring walk, not of the flag it carries. With
       these, §6.7.5.4's criterion is pinned in **both** its forms: the narrow one
       (case (6)'s arms, anchor adjacent to the split sector, single-step span) and
       the general one (here, `m = 2` span crossing a split sector the anchor never
       touches).
     - **Every outer-miter arm *predating the long-span pair* dodges the configuration
       — by where it puts the flags, not by what the fixture can express.** (The
       long-span arms just named are the proof of the second half: the same case-(4)
       driver reaches the desync the moment the flags move to the interior pair, with no
       change to the fixture at all.) The dodges are not all the same clause, and it is
       worth being precise about which one saves which:

       - The **two-flagged-flank** fixtures (case (3) and case (4)'s octagonal arms)
         dodge it *structurally*: the reflex sector's two flanking beveled edges are
         **both** flagged, so the gap following the leading flank has length `0`
         (`m = 0`, no run to step) and no span's ring path ever enters the split
         sector. That is why the fill chain's flagged state in case (3) is *entirely*
         a mechanism (1) effect, and why turning `mark_seam` off leaves it flagged.
       - The **single-flagged-edge** fixture (case (2)) has only **one** flagged flank
         and so does *not* dodge it structurally — it dodges it because the walk's
         **termination clause** fires first: the lone flagged edge finds no second
         flagged edge, records nothing, and no span is ever laid down to cross
         anything. Different clause, same outcome.

       The **inner**-miter junction of case (6) dodges nothing: its split sectors sit on
       the bunch side, right where the spans run, which is exactly why it is the driver
       that reaches the desync. Whether a given *configuration* of it desynchronises then
       turns on the anchor — which is what the arm pair above isolates.
     - **The desynchronised configuration is reachable — and its criterion is now
       oracle-pinned**, on the inner miter (case (6)), by the arm pair named above:
       `bevel_edge_mark_seam_inner_miter_arc_flags_fill_chain_single_face_sector` (+ its
       `mark_sharp` companion) for the desynced side, and
       `bevel_edge_mark_seam_inner_miter_arc_bridges_gap_anchored_outside_split_sector`
       for the un-desynced contrast.

       *Read the pin honestly:* all three arms are **runnable self-test scaffolds** —
       both sides run the BMesh FFI, inside a `STUB` block — so what they pin is the
       **oracle's** behaviour, not cross-backend agreement. `loopmesh` does not yet build
       this inner miter at all; when it does, the stub blocks are swapped and these
       become real A/B arms with no other change. This is a **weaker** standing than case
       (3)'s arm, which is a real cross-backend A/B test and passes un-ignored: there,
       both backends are held to the rule; here, only the oracle is.

       An implementor who reproduces the walk **operationally** (delimit on every
       flagged disk edge, terminate on return to the anchor, count in beveled edges,
       step in ring boundverts) and then runs mechanism (1)'s per-face assign **after**
       it gets the configuration right for free; one who reproduces the *idealised*
       "flag each gap edge's own chain" reading will diverge there. **Implement the
       operational form** — with the termination clause, and in the §6.7.1 order.

  6. **The inner miter follows the same rule; only the fixtures are outer.** Cases
     (2)–(5) are *worked* on the **outer** (reflex-sector) miter because that is where
     most of the pinned fixtures sit. The outer-ness is **incidental**. A non-sharp **inner**
     miter splits its non-reflex sector's boundvert too (an arc start plus a far-flank
     partner, §8.9.3), so by §6.7.1.1(a′):

     - that sector's rebuilt face acquires a **corner run** — the inner miter's own
       fill chain — and that chain carries the flag **iff both of the face's
       `v`-incident original edges carry it**, unconditionally, exactly as in case
       (3) / case (4). If the inner-mitered sector is one face flanked by two beveled
       edges, "both flanks flagged" passes the AND; if absorbed legs partition it,
       the same partition argument as case (4) applies;
     - and the inner miter's extra boundvert **desynchronises mechanism (2)'s ring
       walk** under exactly the criterion of case (5) — a split sector is a split
       sector, and the walk cannot tell which miter split it. An inner-mitered sector
       is *non*-reflex, so it sits on the same side of the disk as the bunch and a
       bridge span is rather **more** likely to cross it than to cross the reflex one.

     Both statements follow from the mechanisms, and **both are now oracle-pinned on
     the inner miter directly**. The driver is a **three-beveled-edge apex** — a disk of
     three sectors, two narrow (non-reflex) and one reflex, all three apex edges beveled
     — run with `miter_inner = ARC`, **`miter_outer = SHARP`**, `segments = 2`. The outer
     setting is load-bearing rather than incidental: it holds the reflex sector
     **unsplit**, so the only boundvert splits anywhere in the mesh are the *inner*
     miter's, on the two narrow sectors. Every count below is read against that, and two
     of the three beveled edges are flagged — the two flanks of **one** narrow sector —
     leaving exactly one unflagged beveled edge, i.e. a single gap of length `m = 1`.

     - the **fill-chain** statement by
       `bevel_edge_mark_seam_inner_miter_arc_flags_fill_chain_single_face_sector` and
       its sharp companion
       `bevel_edge_mark_sharp_inner_miter_arc_flags_fill_chain_single_face_sector`.
       **With the parameter off in both runs**, `miter_inner = SHARP` carries **4**
       flagged edges (mechanism (1)'s longitudinals only — 2 per flagged strip) against
       `ARC`'s **6**; the extra 2 are the flagged narrow sector's `(p − 1) · segments`
       fill chain. The parameter is off, so it cannot be what put them there. Note that
       the *other* narrow sector's fill chain, split by the very same miter but flanked
       by one flagged and one unflagged edge, stays **clean in the same mesh** — the AND
       biting twice, with opposite answers, on two sectors the same miter split. The
       `mark_seam` arm additionally reads back that flagging only **one** flank drops the
       count to **2**, the AND having failed on every rebuilt face;
     - the **desynchronisation** statement by the *same* two arms — which is the worked
       example of case (5): the span, anchored at the flagged edge whose **following**
       sector is a split narrow one, is spent on that sector's fill chain, so the result
       is canonically **identical** with the parameter on and off (6 either way), while
       the same span on the same input bridges normally (`4 → 6`) once `miter_inner` is
       `SHARP`. Its **contrast** — the arm that rules out the lazier "the inner miter
       just makes the parameter inert" reading — is
       `bevel_edge_mark_seam_inner_miter_arc_bridges_gap_anchored_outside_split_sector`,
       which moves the two flags onto the *other* narrow sector's flanks so that the
       anchor's following sector is the **unsplit** reflex one. Nothing else changes, and
       the bridge fires: `6 → 8` (`= m · segments = 1 · 2`), ON canonically differing
       from OFF. The criterion is therefore about the **anchor's following sector**, not
       about the miter's existence (§6.7.5.4 case (5)).

     *Pin status.* All three arms are **runnable self-test scaffolds** — both sides run
     the BMesh FFI inside a `STUB` block — so they pin the **oracle**, not cross-backend
     agreement. `loopmesh` does not build this inner miter yet; when it does, swapping
     the stub blocks turns them into real A/B arms with no other change.

     The inner miter's behaviour is stated in full here so an implementor does not read
     cases (2)–(5) as an outer-only special rule and gate the corner-run AND on
     `miter_outer`.

     **Do not gate the corner-run AND on the miter kind — and do not gate it on the
     boundvert split either.** The split is what *makes a junction sector's corner run
     non-empty*; it is a **reason**, not a gate. The gate is §6.7.1.1(a′)'s and it is
     unconditional: **for every rebuilt original face, AND its two `v`-incident
     originals over its corner run, whatever that run's length** (length `0` ⇒ nothing
     to do). Gating on "was this sector's boundvert split" gets cases (2)–(6) right by
     luck and then silently drops the **terminal**, whose absorbing face has a
     perfectly ordinary non-empty corner run — the far-end cross-section chain — with
     no miter and no split anywhere near it (§6.7.5.4, terminal bullet). A single
     unconditional per-face pass covers the terminal, both miters, the fan, and the
     miter-free junction (where it does no work) with no case analysis at all.

##### 6.7.5.5 Scope

Combining §6.7.1–§6.7.5, the seam / sharp propagation this guide pins is:

- **Vertex bevel** and **isolated single-edge / terminal bevel** — the parameters
  are inert (§6.7.2 / §6.7.3 / §6.7.5.4); the flags appear only through the
  unconditional §6.5-style attribute inheritance (§6.7.1 item 1 / §6.7.5.2),
  including the corner-run AND, which at a **valence-3** terminal makes the far-end
  cross-section chain flagged **iff both of that terminal's two unbeveled legs are
  flagged** — oracle-established at every `segments`, and when it fires **all
  `segments` edges** of the chain carry the flag (§6.7.5.4, terminal bullet). Most
  fixtures leave the legs unflagged, which is why the chain is usually clean; that is a
  property of the input, not of the operator. **The `iff` is scoped to valence 3**: at
  a terminal of valence `≥ 4` there are `≥ 3` legs (so "both" names nothing) and the
  far-end chain bounds the *new* fan / poly fill face rather than a rebuilt original
  (§8.3.0.2), so the AND has no rebuilt face to run on — that case is on the
  stated-but-unpinned list below.
- **Multi-edge junction, single segment** — the parameters bridge the flag across
  each unseamed-gap beveled edge's single direct patch edge (§6.7.4).
- **Multi-edge junction, `segments ≥ 2`** — the same bridging, with each bridged
  span the outermost-ring profile chain of `segments` edges and only the outermost
  ring touched (§6.7.5.3).
- **Miter junction (single-face reflex miter)** — the miter splits the reflex
  sector's boundvert, so the reflex face acquires a **corner run** and the miter's
  fill chain is subject to the §6.7.1.1 AND. With **one** flanking beveled edge
  flagged the AND fails and the fill stays inert (case (2)); with **both** flagged
  it passes and **every** fill-chain edge is flagged — `0` edges for `SHARP`,
  `segments` for `ARC`, `2 · segments` for `PATCH` — **independently of `mark_seam`
  / `mark_sharp`** (case (3)). Mechanism (2) meanwhile bridges the narrow-side gaps
  exactly as at a miter-free junction — **in this flag placement**; that is a property
  of the configuration (the split sector's boundverts fall outside every bridge's span),
  not a theorem, and case (5)'s criterion applies here too.
- **Miter junction (multi-face reflex miter)** — the *same* corner-run AND, evaluated
  per rebuilt face over the **miter mode's real face partition** (§8.9.2.1 `PATCH`
  hub-fan, §8.9.2.2 / §8.9.2.3 `ARC` run-tiling). With the absorbed legs **unflagged**
  (the pinned configuration) every face that owns a fill edge has an unflagged leg on
  at least one side, and every face that touches a flagged beveled flank owns either
  no fill edge (`ARC`) or a patch leg whose other original is a leg (`PATCH`) — so the
  AND fails everywhere and the fill stays inert (§6.7.5.4 case (4)). Absorbed legs
  insert **no ring vertex**, so they add nothing to mechanism (2)'s ring walk — but
  the sector is still *mitered*, so case (5)'s desynchronisation criterion applies
  here exactly as at a single-face miter.
- **Flagged unbeveled legs** (§6.7.5.4 case (4b), oracle-established) — a leg is a
  **first-class disk edge** in both mechanisms, standing in via its **ring vertex**
  (the outermost-ring vertex it re-points onto). Mechanism (1): a rebuilt face bounded
  by two flagged originals — legs included — has its corner run flagged, so the miter
  fill lights up **in patches** decided by the mode's face partition (under `ARC`, the
  two legs bounding the fill run; under `PATCH`, a beveled flank plus its nearest leg,
  whose run is that flank face's patch leg; under `SHARP`, never). Mechanism (2): a
  flagged leg **delimits** a gap *and* **anchors** a span from its ring vertex — so a
  junction with a single flagged *beveled* edge, which would otherwise abort on the
  termination clause, bridges after all; and a leg-anchored span desynchronises across
  a split sector under case (5)'s criterion exactly as a beveled-anchored one does.
- **Miter ring-walk desynchronisation** — mechanism (2) counts in beveled edges and
  steps in ring boundverts; a split (mitered) sector **inside a bridge's span**
  shifts the run. Not reached by the outer-miter arms *predating the long-span pair*,
  *as they flag their fixtures* (either both reflex flanks are flagged ⇒ the gap after
  the leading flank is empty, or only one disk edge is flagged ⇒ the walk's termination
  clause aborts before laying any span) — a property of the flag placement, not of the
  fixtures, which *can* express it (case (5)'s recipe). The criterion is pinned as
  **two contrast pairs**, one per miter kind. **Narrow form**, at an **inner** miter
  (§6.7.5.4 case (5) / case (6)): one arm whose span's anchor is followed by a *split*
  sector, where the parameter is fully inert (ON ≡ OFF), against one whose anchor is
  followed by the *unsplit* reflex sector, where it bridges normally (`6 → 8`).
  **General form**, at an **outer** miter — a **longer** (`m = 2`) span crossing a
  split sector its anchor never touches, on case (4)'s own octagonal driver with the
  flags moved to the interior pair — pinned as of 2026-07-11 by its own `ARC` /
  `SHARP` arm pair (`4 → 6` against `4 → 8`; see the end of case (5)). Together the
  two pairs establish that the criterion is the **span's ring path**, not the miter's
  kind or presence. Implement the walk
  **operationally**, including its
  **termination clause** (a lone flagged edge records nothing and bridges nothing) and
  its **outer-loop stop** (halt on returning to the start anchor) — and run the two
  mechanisms in the order §6.7.1 gives, mechanism (2) **first** and mechanism (1)
  **assigning** each rebuilt face's corner run afterwards. That ordering is what makes
  a desync observable as **missing** bridge edges rather than misplaced ones: the
  desynced span's marks land on a miter fill chain, which is a corner run, and the
  later per-face pass clears it whenever its AND is FALSE (§6.7.5.4 case (5)).

**Stated but not pinned.** One configuration in this section is asserted by the text
above without an arm behind it, and it is named here so no reader mistakes it for a
measured rule:

- **A flagged unbeveled leg at a terminal of valence `≥ 4`.** The terminal rule
  (§6.7.5.4, terminal bullet) is pinned only at **valence 3**, where the far-end
  cross-section chain is the corner run of the single **rebuilt original** face that
  absorbs the terminal, and where the terminal has exactly **two** unbeveled legs so
  that "flagged iff *both* legs are" names a two-input AND. Neither premise holds at
  valence `≥ 4`: there are `≥ 3` legs, and per §8.3.0.2 the far-end chain bounds the
  **new fan / poly fill face**, not a rebuilt original — so §6.7.1.1(a′)'s per-rebuilt-
  face AND has nothing to run on there, and the guide does **not** predict which (if
  any) far-end edges a flagged leg reaches. All three landed terminal arms run on the
  cube's valence-3 terminal. Pinning this needs one arm on a high-valence terminal
  (bevel a *single* edge at the octagonal bipyramid's valence-8 apex and flag legs
  around it) plus whatever rule the read-back reveals; it is the natural next
  flagged-leg cycle.

The **two** entries this list previously carried — both turning on a flagged unbeveled
leg, an input class no arm on this operator then exercised — were put to the oracle on
2026-07-11 and are now armed (§6.7.5.4 **case (4b)** for the junction, the **terminal
bullet** for the valence-3 terminal; nine runnable self-test scaffolds between them),
and the rules they state are the *measured* ones, not the guide's extrapolation. What
they said, and what became of them, is worth keeping in view:

- a **flagged unbeveled leg at a junction** — the guide once declined to predict this,
  because the leg perturbs **both** mechanisms at once. The measured rule needed no new
  clause, only the **ring vertex** definition that lets a leg act as a first-class disk
  edge in each (case (4b));
- the **flagged-leg branch of the terminal's far-end rule** — predicted flatly (an
  **iff**), but only ever exercised on its FALSE branch. Its TRUE branch is now read
  back at every `segments`, **at valence 3**, and the multi-segment lift is exact: the
  *whole* `segments`-edge chain rides the flag (terminal bullet). What that cycle did
  *not* settle is the high-valence terminal, which is why the list above is not empty.

Note what did **not** belong on that list, and still does not: an outcome the guide
**derives** from sub-rules that *are* pinned, on an input class the arms *do* exercise,
is not "unpinned" merely because no single arm runs that exact configuration. Case (4)'s
**odd**-legged `ARC` reflex sector is the example to keep in mind — its legs are
unflagged like every other pinned fixture's, its geometry is oracle-pinned (§8.9.2.2's
five-leg trace), and its seam outcome (every face owning a fill edge has an unflagged
leg on at least one side ⇒ every AND FALSE ⇒ fill inert) follows from the same per-face
corner-run AND that case (4)'s even-legged arms pin. It is therefore *derived*, not
un-armed in this list's sense — even though every landed seam arm leaves the reflex
sector absorbing an even number of legs. (The long-span desync, which this list once
carried as an entry, was pinned on 2026-07-11 — see the end of case (5).)

A note on what "pinned" means for the configurations this section once listed as
un-pinned — the **inner** miter's fill chain, the **desynchronised** bridge span (in
both its narrow and its long-span form), and now the **flagged leg** (junction and
terminal). All are settled, by the three inner-miter arms of §6.7.5.4 case (6), the
three long-span arms of case (5), and the nine flagged-leg arms of case (4b) / the
terminal bullet — but the inner-miter and flagged-leg arms are **runnable self-test
scaffolds** (both sides run the BMesh FFI, inside a `STUB` block), so they pin the
**oracle's** behaviour, not cross-backend agreement. That is *weaker* standing than case (3)'s rule, whose arm is a real
cross-backend A/B test and passes **un-ignored** — there, both backends are held to
the rule; in the scaffolded arms, only the oracle is. The scaffolded families are
blocked differently, and the difference matters: the **inner**-miter arms are blocked
on missing loopmesh capability (`loopmesh` declines the inner miter at any junction
carrying a reflex sector), whereas the **flagged-leg** arms are blocked on a *rule*
loopmesh has not implemented rather than a construct it cannot build — its gap walk is
leg-blind and its corner-run AND keys on boundverts rather than on **ring vertices**
(case (4b)), so un-stubbing them is a question of extending two rules, on drivers it
already runs cross-backend. (The **long-span** arms of case (5) were un-stubbed and are
real cross-backend tests now.)

It does **not** cover the `harden_normals` shading-only normal adjustment, which
is a separate per-loop normal effect (§8.10), not an edge-flag propagation. The
bare per-edge-CD copy of §6.5 is the foundation all of this builds on — seam /
sharp ride that same copy, with the parameter adding only the junction-bridging
layer (single- or multi-segment) on top.

---

## 7. The foundational edge bevel: one isolated single-segment edge

This section lifts the foundational treatment from the **vertex** algorithm
(§3–§6) to the **edge** algorithm — `affect == EDGES` — under the same narrow
regime: `segments == 1`, `offset_type == OFFSET`, default profile, no miters, no
flag propagation. It documents one shape only: a **single isolated manifold
edge** beveled on its own, where neither endpoint is itself shared with a
*second* beveled edge. That restriction is the exact analogue of the
single-isolated-vertex scope of §3: it isolates "build a strip of new faces
along one edge and close off each of its two ends" without the **multi-edge
junction solver** that fires when two or more beveled edges meet at one vertex.
That junction solver — the place the heavy geometry solver lives — is documented
only at the level of a named forward stub (§7.6); it is the single largest
remaining piece of bevel.

Edge bevel adds no new Euler operator over vertex bevel. It is again
vertex-creation plus face-construction
([`CREATE_VERT.md`](CREATE_VERT.md),
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8), driven by a
placement computation; the new ingredient versus §3–§6 is that an *edge* sheds a
**two-sided** strip (one new vert on each adjacent face's side at each endpoint),
where a vertex shed a one-per-edge ring.

### 7.1 What the operation produces

Beveling a single manifold edge `E = {a, b}` — incident to exactly two faces, a
"left" face `fL` and a "right" face `fR` (the two members of `E`'s radial cycle,
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2) — replaces the
sharp crease along `E` with:

1. **Four new "strip" verts** — *two per endpoint*. At endpoint `a`, one vert
   `aL` slid off `a` into `fL`'s side and one vert `aR` slid into `fR`'s side;
   symmetrically `bL` and `bR` at endpoint `b`. Each is placed a perpendicular
   offset distance away from the original edge line, inside the plane of its
   face (§7.3). These are the corners of the new chamfer face.
2. **A strip face** — a single quad `aL — bL — bR — aR` running the length of
   `E`, the flat chamfer that replaces the crease. (For `segments ≥ 2` this one
   quad becomes a run of `segments` quads across the profile; the §7.6 stub.)
3. **The endpoint corners absorbed by the surviving face.** Because each endpoint
   also carries *other, unbeveled* edges, the corner where `E` met them is cut
   back. For the foundational **valence-3** endpoint (the cube-edge case, §7.4)
   no *new* fill face is created at the corner: the one face at the endpoint that
   is **not** `fL` or `fR` — the face spanning the two unbeveled edges — simply
   **gains a corner**, its single endpoint vertex replaced by the endpoint's two
   strip verts, turning that face from an `m`-gon into an `(m+1)`-gon. (On the
   cube this is a quad → pentagon.) The general higher-valence endpoint close is
   §7.5; only at valence ≥ 4 does a distinct endpoint fill face appear.
4. **Re-stitched incident faces.** `fL` and `fR` each lose their `E` side and
   gain the strip's near long edge instead (`aL–bL` for `fL`, `aR–bR` for `fR`),
   so a quad stays a quad. The endpoints' *third* faces absorb the corner as in
   item 3. After re-stitching, every original face survives.
5. **The two original endpoints `a` and `b` are removed**, exactly as the
   beveled vertex was in §6.3 — after re-stitching, neither has any incident loop
   and both are freed by the loose-vertex primitive (§5.1.1).

The defining contrast with vertex bevel (§3.1): a vertex shed **one** ring vert
per incident edge and (interior) **one** cap face; an edge sheds **two** strip
verts per endpoint and **one** strip face running between the endpoints. At a
valence-3 endpoint the corner closes for free — absorbed into the surviving third
face as an extra corner — so the *only* new face for a single isolated valence-3
edge is the strip quad itself.

### 7.2 Why "isolated" is the foundational restriction

The single-edge scope requires that **each endpoint of `E` is the endpoint of no
other beveled edge**. When that holds, each endpoint sees exactly one beveled
edge (`E`) surrounded by unbeveled edges, and the corner there closes locally —
for valence-3 simply by the surviving third face absorbing the two strip verts
(§7.1 item 3), for higher valence by a small fill spanning the unbeveled-edge
on-edge verts (§7.5). This is the "terminal edge" situation: `E` terminates at a
vertex without continuing into another bevel.

The moment a **second** beveled edge shares an endpoint with `E`, that endpoint
becomes a **junction**: two strips arrive at it and must be stitched together
around the vertex, their boundverts interleaved with any unbeveled edges, and —
for `segments ≥ 2` — filled with a vertex-mesh patch. The placement at a junction
is no longer "slide perpendicular in one face's plane"; it is a constrained
meet-point problem across several incident faces, which is where the
linear-algebra solver enters. That entire regime is deferred (§7.6). The
foundational row pins only the terminal-edge endpoints.

#### 7.2.1 Which spokes count — the *face-bearing* disk valence

**Read this before §7.3, §7.5 or §7.6.** Every rule in §7 and §8 that says
**valence `n`** — the two flanking spokes of a terminal (§7.5), the leg count
`n − 3` (§8.3.0.2), the boundvert count `n − 1`, the sector count, the ring size —
reads `n` off "the disk of the beveled vertex". That phrase has to be pinned
*once*, up front, because it is **not** "the incident edges of `v`". In **edge
mode** the disk bevel uses is:

```rust
// The spoke set the whole edge-bevel layout is built on. This is the ONLY
// definition of "the disk" in §7 and §8; §7.5 and §7.6 both read `n` off it.
fn bevel_disk(v: VertexKey) -> Vec<EdgeKey> {
    incident_edges(v)                        // the stored disk cycle
        .filter(|e| radial_count(*e) >= 1)   // ... minus every face-less spoke
        .collect()
}
// n = bevel_disk(v).len()
```

A spoke qualifies iff it carries **at least one face**. The stored disk cycle of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2 supplies the
*cyclic order* of the survivors; it does not supply the *membership*. Two
consequences, and they pull in opposite directions:

- **A radial-1 spoke (a mesh-boundary edge) is a full leg.** It has a face, so it
  is in the disk, it takes its place in the disk order, it is walked, and — if it
  is not one of the two flanking the beveled edge — it receives its own boundvert
  exactly like an interior leg. Nothing about the boundary weakens it. (What the
  boundary *does* change is that the disk order is an **open fan**: the cyclic
  order still closes up, but one step of the cycle crosses the fan's faceless
  **gap** rather than a face. §8.3.0.2.2 states what that means for the fill.)
- **A radial-0 spoke (a wire edge) is not in the disk at all.** It has no face,
  so it is filtered out *before* the disk order is built. It is **not** a leg: it
  gets no boundvert, it is not one of the sector-bounding spokes, it is not
  absorbed into a sector, it is never offset, it never constrains a meet-point,
  and it does not appear in the ring in any form. It does not raise `n`. As far as
  the layout is concerned, the wire is not there.

The wire exclusion is easy to get wrong in *either* direction, and both errors are
observable:

- **Counting the wire as a leg** inflates `n` by one and therefore inflates the
  boundvert count by one — which, at exactly the valence where the fill's shape
  turns over (§8.3.0.2's 2 / 3 / ≥4 discriminant), changes a no-fill into a fan or
  a fan into a whole n-gon. Wrong face count, wrong face sizes.
- **Refusing to bevel a vertex whose disk carries a wire** is equally wrong: the
  bevel proceeds normally, and produces *exactly* the answer the same mesh without
  the wire would produce. The wire is **inert**, not disqualifying.

What happens to the wire *afterwards* is a separate, purely local phase, run once
every ring exists — see **§8.3.0.4**, which pins the re-attachment rule, its
count consequences, and its worked oracle. Read that section before implementing
any of this: the wire is inert during layout but it is **not** untouched, because
the original vertex it hangs off is consumed.

> **Vertex mode is the exception, and it is pinned.** Under `affect == VERTICES`
> (§3–§6) the disk is the **full** incident-edge set — wire spokes included — and
> a wire is an ordinary ring member: it gets its **own** ring vert, slid along
> itself by the offset (the §4 slide, with the wire as the slide edge), that ring
> vert is a corner of the cap n-gon like any other, and the wire edge is
> re-attached to it by the same §8.3.0.4 post-pass (trivially, since its own ring
> vert lies *on* the segment from the vertex to the far tip and so is the nearest
> candidate by construction). A wire also counts toward the "at least two incident
> edges" eligibility test of §2.1, so a vertex with one face-spoke and one wire is
> eligible in vertex mode — as is a corner with **nothing but** wires (§6.2.1).
>
> **Where the wire's ring vert lands in the disk order — and hence which face, if
> any, adopts it — depends on whether the fan is closed or open.** The rule the
> reference follows is one rule, but it has two visibly different outcomes, and
> conflating them is the standing trap here. The disk order is built by walking
> maximal chains of *face-sharing* spokes; a wire shares a face with nobody, so it
> can never be inside a chain. It is appended **where the chain runs out**:
>
> - **Closed fan → the wire lands inside a faced sector, and exactly one rebuilt
>   face grows by an extra corner.** The face chain wraps all the way round, so
>   "where it runs out" is the seam where the walk closed — and the two spokes on
>   either side of that seam *do* share a face. The wire's ring vert is dropped
>   between them, and that face picks it up as an extra corner on top of the two
>   ring verts it already gains: it grows by **two** sides, while every other
>   rebuilt face grows by one (§6.1). Worked: vertex-beveling the centre of the
>   3×3 grid-with-wire (10 V / 13 E / 4 F, wire tip above the centre) gives
>   **14 V / 18 E / 5 F** with face sizes `[5, 5, 5, 6]` + the pentagonal cap —
>   five ring verts (four legs + the wire), three quads → pentagons, and the one
>   quad whose sector holds the wire → a hexagon.
>   - **Which** face that is, is **not geometrically determined.** Nothing pins a
>     wire's slot in the disk order the way face-sharing pins a faced spoke's; the
>     seam the reference's chain walk closes on is an artefact of where the walk
>     started. Two implementations with different disk-anchor conventions can
>     legitimately hand the extra corner to *different* faces from the same input —
>     a genuine order-of-construction artefact, not an invariant. An A/B comparison
>     of a **closed-fan** vertex-mode wire fixture is therefore only safely asserted
>     up to that choice unless the disk order is matched exactly. (Contrast §6.6.1,
>     where a wire leg is a *degeneracy* that can starve the unbeveled-donor clause:
>     same spoke, different failure surface.)
> - **Open fan → the wire lands in the GAP, and NO rebuilt face adopts it.** Here
>   the chain runs from one boundary spoke to the other and stops, so "where it runs
>   out" is the faceless gap — and the wire is appended there, *regardless of where
>   the wire points geometrically*. A wire whose direction projects squarely into
>   the middle of a faced sector is **still** slotted into the gap. Consequences,
>   all of them observable:
>   - **Every rebuilt face grows by exactly one** (§6.1). Nothing grows by two.
>   - The wire's ring vert is a corner of the **cap** only — which exists, because
>     an open fan of valence ≥ 3 is capped like any other (§6.2). This is the reason
>     the open-fan wire case is *not* merely the closed-fan host-choice artefact
>     wearing a different hat: it changes the face-size **multiset**, not just which
>     face is which. An implementation that hands the wire's ring vert to a
>     chain-end face (the *closed*-fan answer) diverges in counts, not in a tie.
>   - **The host choice is not free here.** Unlike the closed fan, there is nothing
>     to choose: the gap slot is forced, so a whole-canonical-form A/B compare on an
>     open-fan wire fixture is sound.
>   - Worked (the forced case): a single quad, wire hanging off corner `1` into the
>     void — valence 3, one incident face. Beveling that corner gives
>     **7 V / 8 E / 2 F**, sizes `[3, 5]`: the quad grown by one to a pentagon, and
>     a **triangle cap** over the three ring verts (two faced spokes + the wire).
>   - Several wires on one open fan all queue up in the same gap; the cap absorbs
>     them all, and its size grows accordingly.
>
> The two modes agree on radial-1 spokes, which count in both.

### 7.3 Placing the four strip verts (single segment, `OFFSET`)

The two strip verts at an endpoint are placed by sliding **perpendicular to the
beveled edge**, in the plane of each adjacent face, by the offset distance. For
endpoint `a` with the edge direction `dir = normalize(b − a)`:

```rust
// One strip vert per (endpoint, adjacent-face-side).
// `face_no` is the unit normal of the face on that side (fL or fR).
// The slide direction is perpendicular to BOTH the edge and the face normal,
// i.e. it lies in the face's plane and runs square to the edge, pointing INTO
// the face. The sign (which way along that perpendicular) is chosen so the vert
// moves into the face interior, away from the crease.
fn strip_vert_position(endpoint: Vec3, dir: Vec3, face_no: Vec3, offset: f32) -> Vec3 {
    let into_face = cross(dir, face_no).normalize(); // in-plane, square to edge
    endpoint + into_face * offset
}
```

So `aL = strip_vert(a, dir, fL_normal, offset)`, `aR` uses `fR`'s normal (and the
opposite-sign perpendicular, since `fL` and `fR` lie on opposite sides of `E`),
and `bL`, `bR` are the same at endpoint `b`. The four verts form a quad straddling
`E`: `aL`/`bL` ride along `fL`'s side, `aR`/`bR` along `fR`'s side, each offset
the same perpendicular distance from the original edge line.

This is the edge-bevel analogue of §4's slide. Where vertex bevel slid **along**
each incident edge (the chord direction), edge bevel slides **across** the
beveled edge, in each adjacent face's plane. The `offset_type` re-measurement of
§4.3 carries over in spirit — `WIDTH`/`DEPTH`/`PERCENT`/`ABSOLUTE` each rescale
this perpendicular slide — but the edge-bevel `offset_l` / `offset_r`
per-side split (an edge may carry a different offset on each face) is part of the
§7.6 stub; the foundational case uses one symmetric `offset` on both sides.

> **`strip_vert_position` is an approximation that only holds at a *flat,
> square* terminal.** The "slide perpendicular in the adjacent face's plane"
> form above is the placement you get when the terminal corner is planar and the
> unbeveled leg leaves the endpoint at a right angle to the beveled edge —
> exactly the symmetric cube-edge terminal of §7.4. It is **not** the rule BMesh
> uses in general. At an **irregular, non-planar** terminal (the unbeveled legs
> leave at oblique angles and the two adjacent faces are not coplanar with the
> strip), this perpendicular-in-face slide lands the strip vert in the wrong
> place — by an error of order the offset itself (it reaches ~0.1 mesh unit at
> `offset ≈ 0.3` on a valence-3 non-planar corner). The placement BMesh actually
> uses is the **pairwise offset-line meet of the beveled edge against the
> adjacent unbeveled leg**, with the leg carrying offset 0. Like the junction
> meet-point of §7.6.2 it reduces to **intersecting two offset lines in 3-D** —
> but it builds those lines from a **different perpendicular recipe** than any
> §7.6.2 case (an edge-cross local normal, not a shared-face normal; §7.5.1
> states the recipe in full and stands on its own). §7.5 below states that rule;
> treat the `strip_vert_position` form here as the **planar special case** of it,
> useful for building intuition (and for the symmetric cube terminal of §7.4) but
> never as the implementation. Where the two disagree, §7.5's meet rule wins.

#### 7.3.1 The §4.1 / §4.4 guards still apply, per side

A strip vert must not be slid so far that it overshoots the far side of its face
or crosses the strip vert coming the other way; the per-side overshoot guard is
the edge analogue of §4.1, and the two-ended collision clamp `clamp_overlap` is
the edge analogue of §4.4 (here the collision is between the two strip verts of
the *same* face converging from opposite endpoints of a short edge, plus — once
junctions are in scope — between strips of adjacent beveled edges). The
foundational isolated-edge case assumes `offset` is small enough that the strip
fits within both incident faces; the full edge-bevel collision geometry is §7.6.

### 7.4 Worked count delta: one cube edge

Take the [cube fixture](../../bmesh-compat-tests/src/fixtures.rs) (8 V / 12 E /
6 F) and bevel a single edge, say `E = {0, 1}` — incident to the front face
`[0,1,2,3]` (`fL`) and the bottom face `[0,4,5,1]` (`fR`). Both endpoints are
valence-3 (`a = 0` carries `{0,1}`, `{0,3}`, `{0,4}`; `b = 1` carries `{0,1}`,
`{1,2}`, `{1,5}`), and no other edge is beveled, so each endpoint is a terminal
valence-3 corner (§7.5).

Looking straight onto the beveled edge (so `fL` is "above" and `fR` is "below"
the crease line), the crease line `a═══b` is replaced by the strip quad, and the
two original endpoints are each pulled apart into a left+right strip vert:

```
   before: the crease along E = {a,b}        after: the chamfer strip quad

         fL  (above the crease)                    fL  (re-stitched, still 4-gon;
   ......................                          .....................  E side
   :                    :                          aL ---------------- bL   now
   :          E         :                          |   strip quad      |   the
   a ==================== b          -->           |  (aL,bL,bR,aR)     |   long
   :                    :                          aR ---------------- bR   edge
   :....................:                          .....................  aL-bL
         fR  (below the crease)                    fR  (re-stitched, 4-gon; E side
                                                       now the long edge aR-bR)

   a,b removed; aL,aR,bL,bR new; the four-sided strip quad is the ONLY new face.
```

At a **valence-3** endpoint the corner closes for free: the one face at the
endpoint that is neither `fL` nor `fR` — call it the *third* face — had the
endpoint as a single corner, and now that corner is replaced by the endpoint's
two strip verts, so the third face simply grows by one side (quad → pentagon). No
separate triangle is minted:

```
   endpoint a, the third face (between the two unbeveled edges), before -> after

      ...--- a ---...               ...--- aL                       (the corner
             |             -->            /   \                      vertex a is
       (a was one corner               aL     aR  ...--- aR          replaced by
        of the third face)             the third face now runs       BOTH strip
                                       ... aL aR ... — one more       verts; +1
                                       corner than before            side)
```

**Count delta for this cube edge** (single isolated edge, both endpoints
valence-3 terminal):

- **Verts: +2.** `+4` strip verts (`aL`, `aR`, `bL`, `bR`), `−2` for the removed
  endpoints `a`, `b`. Net `+2` → **10 V**.
- **Faces: +1.** Only the strip quad is new. The two `E`-adjacent faces (`fL`,
  `fR`) stay 4-gons (each swaps its `E` side for the strip's long edge); the two
  *third* faces (one per endpoint) each gain a corner (quad → pentagon) but are
  not new; the remaining faces are untouched. Net `+1` → **7 F**.
- **Edges: +3.** Follows from the closed-surface Euler relation `V − E + F = 2`
  on the genus-0 cube: `10 − E + 7 = 2 ⇒ E = 15`, i.e. `+3` → **15 E**. (The new
  edges are the strip's two end edges `aL–aR`, `bL–bR` and the two long sides
  `aL–bL` / `aR–bR`, net of the one removed original edge `E`; the Euler relation is the
  reliable backstop and the scaffold (§9) asserts the exact totals against the
  BMesh oracle.)

Note this is the **same** `+2 V / +3 E / +1 F` delta as a single interior
valence-3 *vertex* bevel (§2.3) — unsurprising, since both replace a valence-3
corner with one new quad/triangle face and a handful of new verts. The shapes
differ (a strip straddling an edge vs. a cap over a vertex), which the
position-bucket canonical form (§9) distinguishes even though the counts match.
These exact totals are the structural sanity backstop the §9 scaffold asserts
against the oracle; the canonical-form equality is the real parity check.

### 7.5 Closing a terminal endpoint (general valence)

At a terminal endpoint of valence `n` (one beveled edge `E`, `n−1` unbeveled
edges), the corner closes by walking the **face-bearing disk** around the endpoint
— the incident spokes with radial count ≥ 1, in stored-disk-cycle order (§7.2.1;
the cycle itself is [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§4.2). `n` below is that filtered count, **not** the raw incident-edge count: a
**wire** spoke on this endpoint's disk is not a leg, does not raise `n`, and takes
no on-edge vert (§7.2.1) — it is dealt with separately, after the close, by the
post-pass of §8.3.0.4, which is what keeps the endpoint's consumption from
destroying it. A radial-1 **boundary** spoke, by contrast, is a full leg here and
counts. The two strip verts of `E` are the two ends of the chamfer at this corner.
The **topology** of the close depends only on valence:

- For `n = 3` (the cube case) the single non-`E` face between the two unbeveled
  edges **absorbs** the corner: its endpoint vertex is replaced by the endpoint's
  two strip verts directly, growing it by one side (§7.4). No new face, no on-edge
  vert.
- For `n ≥ 4` there are two or more non-`E` faces and unbeveled legs between the
  strip sides. Each **unbeveled** incident edge then receives an **on-edge** vert,
  slid the offset distance along that edge away from the endpoint (the §4 slide,
  reused), and a small fill face whose boundary runs `(strip vert) → (the on-edge
  verts in disk order) → (strip vert)` closes the gap across the surviving
  unbeveled edges. This is the case where a *distinct* endpoint fill face first
  appears.

#### 7.5.1 Where the two terminal strip verts actually go — the leg meet

The **positions** of the two terminal strip verts are the part §7.3's
`strip_vert_position` gets wrong at an irregular terminal. The correct placement
is **not** "slide perpendicular into each adjacent face's plane." It is the
**pairwise offset-line meet of the beveled edge `E` against the adjacent unbeveled
leg**, with the **leg carrying offset 0**. Like a junction boundvert (§7.6.2) the
terminal meet reduces to intersecting two offset lines in 3-D — but its
perpendicular recipe is its own (stated in full below) and is **not** any of the
§7.6.2 cases: those build their offset lines from a *face* normal (case 1/2: the
shared sector face; case 3: a per-corner face-oriented normal), whereas the
terminal meet builds both offset lines from a **local edge-cross normal** — the
cross product of the leg direction with `E`'s direction. The face normal is the
very quantity §7.3 used and got wrong at a non-planar terminal, so the terminal
meet deliberately does not use it. Do not read §7.6.2's case selection back into
the terminal; the terminal has zero in-between edges (it would be §7.6.2 *case 1*
by edge count), but it does **not** inherit case 1's shared-face-normal recipe.

Walk the disk so the beveled edge `E` sits between its two flanking unbeveled legs
`p` (the leg *before* `E` in disk order) and `q` (the leg *after* it). The corner
contributes **two** strip verts, and each is a leg-vs-`E` meet:

- **Strip vert on the `p` side** = meet of leg `p` (offset 0) against `E`
  (offset `t`), with `p` taken first in disk order. The strip vert lands where
  `E`'s offset line crosses `p`'s own line through the endpoint.
- **Strip vert on the `q` side** = meet of `E` (offset `t`) against leg `q`
  (offset 0), with `E` taken first in disk order.

Both meets use one self-contained construction, evaluated for **one beveled and
one zero-offset edge**:

```rust
// Place one terminal strip vert as the meet of edge `first` against edge
// `second`, taken in disk order (`first` precedes `second` around the endpoint).
// Exactly one of the two carries the bevel offset; the unbeveled leg carries 0.
//
// Build an offset line for each edge and intersect them. Because one offset is 0,
// that edge's offset line passes through the endpoint itself — it IS the leg's own
// line — so the meet is where the beveled edge's offset line crosses the leg.
fn terminal_strip_vert(endpoint: Vec3,
                       first: Edge,  first_off: f32,
                       second: Edge, second_off: f32) -> Vec3 {
    // `first_dir` points INTO the endpoint along `first`;
    // `second_dir` points OUT of it along `second`.
    let first_dir  = endpoint - first.other_end();
    let second_dir = second.other_end() - endpoint;

    // The perpendicular ("sideways") direction is built from a LOCAL normal — the
    // cross product of the two edge directions — oriented to the surface's outward
    // side, NOT from either adjacent face's own plane normal. At a non-planar
    // terminal these differ, and that difference is the whole bug §7.3 hit. The
    // outward orientation reference, `surface_normal_at(endpoint)`, is pinned in
    // §7.5.1's "surface normal at the terminal" paragraph below.
    let mut local_normal = cross(second_dir, first_dir).normalize();
    if dot(local_normal, surface_normal_at(endpoint)) < 0.0 {
        local_normal = -local_normal;          // face the outward side
    }

    let first_perp  = cross(first_dir,  local_normal).normalize(); // square to `first`
    let second_perp = cross(second_dir, local_normal).normalize(); // square to `second`

    // Offset line 1: base at endpoint pushed sideways by `first_off`, along `first`.
    // Offset line 2: base at endpoint pushed sideways by `second_off`, along `second`.
    let first_base  = endpoint + first_perp  * first_off;  // 0 for an unbeveled leg
    let second_base = endpoint + second_perp * second_off; // ⇒ base sits on endpoint
    let meet = meet_two_lines(first_base,  first_base  + first_dir,
                              second_base, second_base + second_dir);

    // Clamp: when an offset is 0, do not let the meet slide off that edge's own
    // span (§7.5.2). The zero-offset leg's line is the leg itself; an out-of-span
    // meet snaps back to the nearer endpoint of that leg.
    clamp_zero_offset_meet(meet, first, first_off, second, second_off)
}
```

**Skew resolution.** At the non-planar terminal this section targets, the leg's
line and `E`'s offset line are built in two *different* planes (the leg lies in
the surface; `E`'s offset line is pushed off the edge-cross perpendicular), so in
general they are **skew** — they do not cross. `meet_two_lines` therefore returns
not a crossing but the two **closest-approach points**, one on each line; the meet
is their **midpoint** (the same closest-points-midpoint resolution §7.6.2 uses for
its skew sectors). Unlike the junction, the terminal does *not* then run a
face-drop: one of the two lines is a **real unbeveled edge** (the leg), so the
terminal anchors the meet to that edge directly via the §7.5.2 span clamp instead
of projecting onto a sector face. The clamp is the terminal's on-surface anchor —
it keeps the midpoint pinned to the leg it is meeting, which is what produces the
oracle target (e.g. the `≈ (-2.07, …)` strip vert on the valence-3 irregular
corner of [`Fixture::irregular_apex_junction`](../../bmesh-compat-tests/src/fixtures.rs)
at `offset ≈ 0.3`). When the two lines happen to be coplanar and *do* cross
(a planar terminal), the closest-approach points coincide and their midpoint is
exactly the crossing, so this resolution degrades gracefully to the planar case.

**Surface normal at the terminal.** `surface_normal_at(endpoint)` is the outward
reference used only to fix the *sign* of `local_normal` (the edge-cross product is
sign-ambiguous; the surface normal picks the outward branch). Compute it the same
way §7.6.2's parallel case does: **average the unit normals of the faces incident
to the endpoint** (here, all faces around the disk), and **fall back to the vertex
normal** if that average is degenerate (near-zero length). Because it only sets a
sign, any reference within the outward hemisphere gives the same result; pinning
it to the incident-face-normal average (vertex-normal fallback) makes the flip
reproducible across implementations.

The decisive difference from §7.3 is the **normal used to build the
perpendicular**. §7.3 used *each adjacent face's own plane normal*, so the slide
stayed in that face's plane. The leg meet uses the **cross product of the two
edge directions** (`leg × E`), oriented to the surface side. On a planar, square
terminal — the symmetric cube edge of §7.4 — that local normal *coincides* with
the adjacent face normal and the leg leaves at a right angle, so the meet and the
§7.3 slide land on the same point: that is why §7.3 was never caught by the cube
A/B. On a **non-planar** terminal the local edge-cross normal tilts away from the
face plane and the legs arrive obliquely, so the meet sits where the beveled
strip actually has to land to stay flush with the leg — measurably off the §7.3
slide point (~0.1 mesh unit at `offset ≈ 0.3` on the valence-3 irregular corner
of [`Fixture::irregular_apex_junction`](../../bmesh-compat-tests/src/fixtures.rs)).

#### 7.5.2 The zero-offset span clamp

Because the leg carries offset 0, its offset line *is* the leg's own line. The
two-line intersection can therefore land **past the leg's far endpoint** — e.g.
when the beveled edge's offset line is nearly parallel to the leg, or when the
offset is large relative to the leg length, or when the angle between `E` and the
leg exceeds 180° (a reflex corner). That is geometrically wrong: a terminal strip
vert must not be flung beyond the unbeveled edge it is meeting. After the
intersection, **for whichever input carries offset 0**, test whether the meet lies
outside that edge's span (the segment from the endpoint to the leg's other end);
if it does, snap the meet to the **nearer endpoint of that leg**. (When both
inputs carry nonzero offset this clamp is inert — but at a terminal exactly one
input, the leg, is always zero-offset, so the clamp is always armed on the leg
side.) This is the terminal analogue of the §7.6.2 **zero-offset overshoot
guard** and is what keeps an oblique or short-leg terminal from blowing up.

#### 7.5.3 `loop_slide`, `PERCENT`, and `ABSOLUTE` at a terminal

The terminal leg meet is an **offset-line meet**, so the per-mode behaviours track
§7.6.2 / §8.8 rather than §7.3's "rescale the perpendicular slide":

- **`loop_slide`** does **not** change the terminal strip verts' *placement recipe*
  — the §7.5.1 leg meet anchors them to the legs (on the leg line at a planar
  terminal, on the §7.5.1 skew-midpoint at a non-planar one) in **both** flag
  states. This is the unconditional **case B** of the firing condition (§8.8.2.2):
  a terminal has only one beveled edge, so there is no two-strip meet-point for the
  flag to toggle between. The *recipe* is flag-independent — but the *position* it
  produces is **not** unconditionally identical on vs off. The leg meet consumes the
  beveled edge's **reconciled offset** (§7.6.4), and when the slide fires at an
  **irregular** junction at that edge's *other* end, the flank-sine ratio ≠ 1
  redistributes the offset (§8.8.4) and the change ripples down the edge to the
  terminal strip verts here, shifting them by a small amount (see §8.8.5 for the
  full account, including the ~3.5e-3 oracle ripple on the irregular-apex fixture).
  Only when the firing junction is **symmetric** (ratio `1`, width pass a no-op), or
  the beveled edge runs to no firing junction at all, do the terminal strip verts
  stay genuinely identical between on and off. **Caution for a unified
  implementation:** do **not** decide a terminal strip vert's on-leg landing by
  asking the case-(A) junction question ("`loop_slide` on *and* flanked by two
  beveled edges *and* exactly one silhouette leg?"). That question answers *no* at a
  terminal (one beveled edge, not two) and would drop the strip vert back onto the
  §7.3 perpendicular slide §7.5.1 replaced (a terminal has no §7.6.2 two-beveled
  meet-point to fall to). Terminal strip verts always take the §7.5.1 leg meet,
  regardless of the flag — but always from the **reconciled** offset, so the
  width-pass ripple still reaches them — see §8.8.2.2 and §8.8.5.
- **`PERCENT` / `ABSOLUTE`** drop the angle solve entirely at the terminal: the
  strip vert is placed by sliding a fixed distance **along the leg** (a fraction of
  the leg's length for `PERCENT`, the raw offset for `ABSOLUTE`), because those
  modes already define the offset as a length along an edge and there is no
  well-defined perpendicular to measure. This mirrors the §8.8.3 `PERCENT` /
  `ABSOLUTE` simplification at a junction.

So the **valence-3** terminal close (the foundational pin) creates **no** new
face and **no** on-edge vert — the corner is absorbed by the surviving third face
growing one side (§7.4) — but its two strip verts are placed by the §7.5.1 leg
meet, **not** the §7.3 perpendicular slide. A *distinct* endpoint fill face, with
its on-edge verts, first appears only at valence ≥ 4; for `segments ≥ 2` that fill
becomes the vertex-mesh patch. The general multi-leg (`n ≥ 4`) and multi-segment
endpoint fills are part of the §7.6 stub; the foundational row pins the valence-3
absorbed-corner terminal close — with the corrected §7.5.1 placement.

The placement-before-surgery discipline of §6.4.1 applies here too: gather every
beveled edge's strip-vert frame from the **pristine** mesh, place all strip and
on-edge verts, and only then cut faces. With a single isolated edge there is no
adjacent-bevel interaction to protect against, but the discipline is what lets
the foundational code extend cleanly to junctions later.

### 7.6 The single-segment multi-edge junction

A **junction** is a vertex `v` where **two or more beveled edges meet**. Each
arriving beveled edge sheds a strip (§7.1), and at `v` those strips must be
stitched into one coherent patch instead of each closing off independently as a
terminal corner (§7.5). This subsection documents the junction for the
**single-segment** regime only: `segments == 1`, `offset_type == OFFSET`,
default profile, no miters. That regime keeps the junction patch a **single flat
n-gon** and is fully implementable from this section. The pieces that only
appear once `segments ≥ 2` — the vertex-mesh patch fill (`vmesh_method`), the
profile geometry — and the miter reshaping (`miter_outer` / `miter_inner` /
`spread`) are still deferred; they are listed as explicit out-of-scope stubs at
the end of this subsection and remain §8 rows.

The junction is the analogue, for *edges*, of the vertex-bevel cap (§5): just as
a beveled vertex grows a ring of boundary verts capped by one face, a junction
grows a ring of **boundverts** capped by one patch face. The differences are
that the boundverts come in pairs contributed by the arriving strips (not one per
edge), and that each boundvert's position is the *meet* of the offset lines of its
**two flanking beveled edges** — a local pairwise 2-line solve (§7.6.2), not a
fit over all the incident faces — rather than a plain slide.

#### 7.6.1 Boundverts and their interleaving in disk order

Walk the disk of `v`. The walk alternates incident edges and the faces between
them; classify each incident edge as **beveled** (in the bevel selection,
manifold, §2.1) or **unbeveled**.

"Walk the disk" here means the **winding walk of §3.2 / §7.6.2**, not a traversal
of the stored disk cycle of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2. That cycle is
insertion-ordered and carries no orientation; it gives you the incident-edge
**set**. The *order* below is **constructed** by stepping edge → face-that-leaves-
along-it → that face's other `v`-edge. The walk's direction is load-bearing —
§7.6.2's signed quantities and §8.3.0.3's donor rule are both stated in it — so
read the *"sense of the disk walk"* note at the head of §7.6.2 before relying on
any ordering below.

The junction produces one **boundvert** per *gap between consecutive beveled
edges in disk order* — i.e. one boundvert sits in each angular sector bounded on
one side by a beveled edge and on the other by the next beveled edge going around
the disk. Concretely, walking the disk and visiting the beveled edges in order
`g_0, g_1, …, g_(s-1)` (where `s` is the number of beveled edges meeting at
`v`), there is exactly one boundvert `B_k` in the sector that runs from `g_k`
forward (in disk order) to `g_(k+1)` (indices mod `s`). So a junction of `s`
beveled edges has **`s` boundverts**, arranged in a cycle `B_0, B_1, …,
B_(s-1)` matching the cyclic order of the sectors around the disk.

```
   disk around v, s = 3 beveled edges (g0, g1, g2),
   one unbeveled edge u between g1 and g2.
   Viewed from OUTSIDE the surface; (⊙) = walk-oriented normal, out of page,
   so the walk g0 -> g1 -> g2 runs COUNTER-CLOCKWISE on the page
   (same viewpoint and same sense as §6.6.1.1's fan diagram).

             g1
               \          . B0      B0 sits in sector (g0 -> g1)
                \       /           B1 sits in sector (g1 -> g2), CONTAINS u
                 \    /             B2 sits in sector (g2 -> g0)
   u -------------*-------------- g0
        . B1     /  (⊙)  \          each gi has a boundvert on EACH of its
                /          . B2     two disk-sides: on its FORWARD side (the
              g2                    sector the walk enters next) sits B(i);
                                    on its BACKWARD side sits B(i-1). So gi
                                    connects B(i-1) to B(i).
```

Each beveled edge `g_k` therefore has a boundvert on each of its two disk-sides:
on its **forward** side — the sector the walk enters *after* `g_k` — sits `B_k`;
on its **backward** side sits `B_(k-1)`.

> **A note on "right" and "left".** This document (§7.6.2's meet-point, §7.6.4's
> per-edge-end offsets, §8.9's miter reposition) calls the forward side of `g_k`
> its **right** side and the backward side its **left**. Read those two words as
> **pure synonyms for forward / backward in the disk-walk sense** — they are
> walk-relative labels, and nothing in this document depends on their handedness.
> They are *not* a claim about which hand the sector falls on under any particular
> viewpoint: under the viewpoint the diagrams use (observer outside the surface,
> walk-oriented normal out of the page, walk running counter-clockwise), the
> forward sector of `g_k` is in fact on your anatomical **left** as you stand at
> `v` and face outward along `g_k`. The labels survive that mismatch because every
> rule stated with them — "`g_k`'s right offset meets `g_(k+1)`'s left offset" —
> is really the statement "the two flanking edges' offset lines are each pushed
> **into the sector between them**", which is handedness-free. Section §7.6.2's
> *"sense of the disk walk"* note gives the one construction that actually does
> depend on getting this right, and states it in forward/backward terms.

These two boundverts are exactly the **two strip verts** the edge
`g_k` sheds *at this endpoint* (§7.1 item 1) — the strip vert into the face on
`g_k`'s forward side is `B_k`, the one into the face on its backward side is
`B_(k-1)`. So
"the strip of `g_k` arrives at `v`" and "boundverts `B_(k-1)` and `B_k` are the
near corners of that strip" are the same statement. Where a single isolated edge
closed both its endpoint strip verts into a terminal fill (§7.5), at a junction
each strip vert is *shared* with the neighbouring strip's near corner through the
boundvert it lands on.

**Unbeveled edges in a sector** do not get their own boundvert. They sit
*inside* one sector (between two consecutive beveled edges) and are absorbed:
the single boundvert of that sector is the meet point that the unbeveled edge(s)
slide toward, and the unbeveled edge's face(s) join the patch at that boundvert.
(This is the disk-order "join to the appropriate juncture point" rule: an
unbeveled leg contributes no new ring vert, only a face that terminates on the
sector's boundvert.) If `loop_slide` is set and a sector contains exactly one
"silhouette" unbeveled edge, the boundvert is instead slid *onto* that edge —
that placement variant is **distilled in §8.8** (the firing condition, the
meet-on-the-leg placement, and the irregular-junction regime where it differs
from the §7.6.2 meet); the foundational junction (`loop_slide` off) places every
boundvert by the meet solve of §7.6.2.

#### 7.6.1.1 Which spokes count at a junction — the face-bearing disk, applied

The `n` of §7.6.1 (and of §8.3.0.2's boundvert count `n − 1`, sector count and
ring size) is the **face-bearing disk valence of §7.2.1** — the number of incident
spokes with radial count ≥ 1 — and nothing else. §7.2.1 is the definition; this
subsection is only its junction-shaped reading, so that a reader who arrived at
§7.6 does not have to reconstruct it:

- Every **beveled** spoke bounds two sectors and contributes two boundverts' worth
  of constraint (§7.6.2); every **unbeveled but faced** spoke is either a
  sector-bounding leg with its own boundvert (a leg of §8.3.0.2) or is absorbed
  inside a sector (§7.6.1) — but either way it is *in* the disk and *in* the
  cyclic order.
- A **radial-1 boundary** spoke is a faced spoke and behaves exactly as above; what
  its presence changes is that the disk order becomes an **open fan** with one
  faceless **gap** step, which is a fill question, not a membership question
  (§8.3.0.2.2).
- A **radial-0 wire** spoke is *absent* from the junction's disk. It bounds no
  sector, is absorbed into none, takes no boundvert, and does not raise `n`. There
  is no such thing as "a leg the fill does not span": no boundvert, no leg. Its
  entire interaction with the bevel is the post-pass of **§8.3.0.4**, which runs
  after every ring is final and re-attaches it — do not skip that section, because
  the junction vertex it hangs off is consumed and an edge cannot outlive an
  endpoint.

#### 7.6.2 The pairwise offset-line meet-point

Each boundvert `B_k` sits in the sector between beveled edges `g_k` and
`g_(k+1)`. Its position is fixed by **just those two edges** — it is where the
**offset line of `g_k`'s right side** meets the **offset line of `g_(k+1)`'s
left side**, computed as the 3-D intersection of two lines. It is *not* a
fit over every face incident to `v`. Only the two flanking beveled edges (and,
for the drop step below, the one or two faces that actually lie *inside* this
one sector) enter the placement of `B_k`; the rest of the junction's faces are
irrelevant to this boundvert. This locality is the whole point of the
construction: each boundvert is placed by a small, well-conditioned 2-line
solve, so an irregular non-planar junction stays bounded — there is no global
system whose conditioning could blow up.

An *offset line* is the line that runs parallel to its edge at the perpendicular
`offset` distance, lying in the plane that hosts that side of the edge's strip.
It is the locus of all points at that perpendicular offset, of which the
isolated-edge case (§7.3) picks the single point where its strip vert slides.
The boundvert is where the two adjacent strips' inner lines cross, so the two
strips meet flush there instead of each ending in its own corner.

##### The sense of the disk walk — fix it before reading any sign below

Everything below is stated **relative to a direction of travel around `v`'s
disk**, and two of its quantities are *signed*: the case-1 / case-2 sign-fix on
the edge-span cross product, and the face-drop's in-wedge sweeps. So the walk's
sense has to be pinned before either can be read, and it is this:

> **The disk walk is taken in the sense in which each forward face is entered
> through its winding-outgoing edge at `v`.** That is: standing on incident edge
> `e` at `v`, the next face in the walk is the one whose corner at `v` *leaves*
> along `e` (the loop at `v` in that face points from `v` towards `e`'s other
> vertex); the next incident edge is that same face's *other* edge at `v` — the
> one its corner arrives along.

This is a property of the faces' winding, not of anything the mesh happens to
store: on a consistently-wound surface each face is entered exactly once and the
walk closes, so "forward" is well-defined for the whole disk. It also makes the
sector normal's sign meaningful — a face's interior at `v` sweeps *positively*
about the walk-oriented normal, from the corner's outgoing edge round to its
incoming one — and that in turn is what fixes the sign of both perpendiculars and
the orientation of every in-wedge test.

The trap this closes is the one an implementation falls into when the disk /
corner ring it builds is chained in whatever direction the mesh's build order
produced. Half the time that ring runs *against* the winding — and the quantity
that then goes wrong is worth naming precisely, because it is **not** the sector
normal.

- **The sector normal is *invariant* under walk reversal, and that is the
  problem.** In case 1 the normal is the cross product of the two flanking edges'
  directions, sign-fixed against the shared face's normal. Reversing the walk
  swaps the order of the pair, which negates the cross product — and the sign-fix
  then negates it straight back. So a reversed ring produces the *same* sector
  normal, and **no normal-facing check anywhere will catch it**. (Cases 2 and 3
  source the normal from faces, which are likewise indifferent to the walk's
  direction.) An implementation that "validates" its ring by confirming the sector
  normals point outward has validated nothing.
- **What actually depends on the walk is the two flanking edges' *roles* — which
  of the pair is the sector's forward flank and which its backward flank — and
  hence which lateral direction counts as "into the sector".** The perpendicular
  that offsets each line is built as a cross product of the (invariant) sector
  normal with the edge direction, and its *sign* is chosen by the edge's role: the
  backward flank is pushed one way, the forward flank the other. Swap the roles
  (which is exactly what a reversed ring does — it enumerates the same angular
  sectors, but with each sector's two flanks exchanged) and **both** perpendiculars
  negate. Both offset lines are then reflected through `v`, and the meet comes out
  at the exact **point reflection through `v`** of the right answer: an offset that
  leans *out* of the sector instead of into it, at full magnitude, so the error is
  `2 × offset`-scale and geometrically plausible-looking rather than obviously
  degenerate.
- **The in-wedge sweeps invert too**, for the same reason: a sweep measured in the
  reversed sense reads as its **reflex complement** (`360° − θ`), so the walk's
  *first* candidate face always tests in-wedge and the face-drop silently
  degenerates into a no-op.

Neither symptom shows on a *planar* sector — there the two flanking edges lie in
the face and both perpendicular conventions coincide up to the sign the sector's
own geometry fixes, and a planar sector never runs the drop — so a suite of planar
and convex fixtures will pass while the rule is inverted. If a ring's direction is
not canonicalised at construction, **re-derive the two flanks' forward/backward
roles from the walk sense above** before building either perpendicular; do not
trust a sign check on the normal to tell you.

The same sense is what "disk order" means everywhere else in this document —
including the boundvert indexing of §7.6.1 (`g_0, g_1, …` are visited in this
sense, so `B_k` sits on `g_k`'s **forward** side — the side §7.6.1's note licenses
this document to call `g_k`'s "right") and the disk-predecessor donor of the
cross weld (§8.3.0.3).

##### Building the two offset lines

For each of the two flanking edges, build an offset line as a point-plus-direction:

- The **direction** is the edge's own direction at `v` (the strip runs parallel
  to the edge).
- The **base point** is `v` pushed sideways by the relevant offset, perpendicular
  to the edge and **into the sector's face**. The sideways direction is the
  cross product of the edge direction with a *sector normal* (so it lies in the
  face plane and is perpendicular to the edge); the offset distance is `g_k`'s
  right offset for the first line and `g_(k+1)`'s left offset for the second.

The **sector normal** used to build each perpendicular depends on how the two
beveled edges are separated. Classify each in-between unbeveled edge first: it is
**in-plane** when the faces flanking it are coplanar (their normals parallel or
anti-parallel within tolerance), and **out-of-plane** when they are not (an
out-of-plane edge is a *silhouette* edge — it bends the surface, §8.8.1). Count
the in-between edges of each kind; the counts split the sector into **three
cases**:

1. **No edges between (`g_k` and `g_(k+1)` share one face).** Both counts are
   zero. This is the common junction sector. The sector normal is the **cross
   product of the two flanking beveled-edge directions at `v`** — the normal of
   the plane those two edges span — **not** the shared face's own supporting-plane
   normal. The shared face enters only to **fix the sign**: flip the edge-span
   cross product if it points against the face's normal (fall back to the junction
   vertex normal `n_v` when there is no incident face). Build both perpendiculars
   from that edge-span normal, offset both lines, and intersect them.

   The distinction is invisible for a **planar** sector — there the two flanking
   edges lie in the face, so their cross product *is* the face normal (up to
   sign), and the two rules coincide. It becomes load-bearing for a **non-planar**
   single-face sector, where the shared face's own normal (its Newell / area
   normal, which is pulled around by vertices the two flanking edges do not touch)
   tilts away from the edge-span plane. The reflex apex of §8.9.1 is exactly this
   case: the wide reflex face wraps a far vertex that drags its Newell normal off
   the plane the two apex edges span, so using the face normal here **collapses
   the meet-point toward the face's rim** instead of leaving it at the true
   two-line crossing. Concretely, at the single-face reflex junction of §8.9.2
   (apex `(0,0,1)`, flanking apex edges toward `(1,1,0)` and `(-1,1,0)`, the wide
   reflex face also touching `(0,-1.5,0)`, `offset = 0.2`), the correct edge-span
   normal places the reflex meet-point at `(0, -0.24495, 1.24495)`, whereas
   substituting the reflex face's Newell normal drops it to `(0, -0.21381,
   0.94655)` — a `~0.3`-unit error along the edge that then propagates through the
   §8.9.2 arc-end reposition into every downstream miter vertex. Use the edge-span
   cross product.

2. **In-between edges, but all of them in-plane (the out-of-plane count is
   zero).** Because every in-between face is coplanar with its neighbours, the
   whole sector still lies in one plane, so it is handled **exactly like case 1**:
   the single sector normal is again the **edge-span cross product** of the two
   flanking beveled edges, sign-fixed by the first flanking face's normal (not the
   face normal used directly). Build both offset lines from it and intersect them.
   The only difference from case 1 is that this sector *does* contain unbeveled
   legs (they are absorbed onto the sector's boundvert per §7.6.1); the placement
   math is identical.

3. **At least one out-of-plane edge between (a non-planar sector).** The two
   flanking faces are not coplanar, so there is no single sector plane. Each
   offset line gets its **own** local normal, taken from the corner at *its* end
   of the sector: the first line's normal is the cross product of `g_k`'s
   direction with the next in-between edge's direction (oriented by the face just
   past `g_k`); the second line's normal is the cross product of `g_(k+1)`'s
   direction with the previous in-between edge's direction (oriented by the face
   just before `g_(k+1)`). The two offset lines are now built in two *different*
   planes, so in general they are **skew** — they need not cross. The skew case is
   resolved by the fallback ladder below.

In all three cases the placement reduces to **intersecting two lines in 3-D**.

##### Intersecting the two offset lines

Compute the closest-approach of the two offset lines. There are three outcomes,
each with a defined result:

- **Crossing (the lines meet).** The intersection point is the meet point. With
  equal offset `t` on both sides and opening angle `θ` between the edges, this is
  the classic corner-offset identity: the meet lies along the angle bisector at

  ```text
     |B_k − v| = t / sin(θ/2)
  ```

  out from `v`. When the two offsets differ — which they can, because the
  width-reconciliation pass of §7.6.4 may pull the two sides to different
  offsets — the meet is still the unique crossing of the two lines, just no
  longer on the bisector.

- **Collinear (the lines coincide).** The two offset lines lie on top of each
  other (e.g. the two edges are nearly parallel and offset onto the same line).
  There is no isolated crossing; pick a defined point on the line — the base
  point of the first offset line — as the result. (This is a rare degenerate
  recovery, not the normal path; the parallel/anti-parallel special cases below
  usually catch this geometry first.)

- **Skew (the lines do not meet, only come closest).** This is the normal
  outcome of the non-planar sector above: the two offset lines live in two
  non-coplanar sector corners and pass each other without crossing. The line-line
  routine returns the **two closest points**, one on each line. Take their
  **midpoint** as the provisional meet, then run the **face-drop** step below.

##### The face-drop step (non-planar sectors only)

A provisional midpoint between two skew offset lines floats in space, not on the
surface. When the sector has out-of-plane in-between edges and both flanking
offsets are positive, the meet is **dropped onto a face that actually lies inside
the sector**:

- Walk the sector's edges **in disk order starting from the first flanking
  beveled edge `g_k` itself** and advancing edge by edge up to (but not
  including) the second flanking edge `g_(k+1)`. For each edge in that walk take
  the **face just forward of it in the disk** — the face on the side toward the
  next edge — and project the provisional meet onto **a plane through the junction
  vertex `v` whose normal is that face's normal**. The drop point is the closest
  point on *that* plane to the meet (subtract from the meet its signed distance to
  the plane, along the face normal).

  The plane is anchored at **`v`, not at the face itself.** Use the junction
  vertex as the plane's base point and the face's normal as the plane's normal —
  do **not** use the face's own supporting plane (the plane through the face's
  vertices / centroid). For a *non-planar* sector face the two differ: the face's
  true plane need not pass through `v`, and dropping onto it instead of onto the
  `v`-anchored plane displaces the boundvert by the gap between the two planes —
  on an irregular junction that is an error of order the offset itself (it can
  reach ~0.1 mesh unit at `offset ≈ 0.3`), out of all proportion to the small
  in-plane correction the drop is meant to apply. The `v`-anchored plane shares
  the face's *orientation* but is pinned to the corner the bevel is being built
  around, which is what keeps the drop a small on-surface nudge rather than a
  translation onto a distant parallel plane.

- Accept the **first** projection (in that disk-order walk) that lands **between
  the two edges bounding that face** at `v` — i.e. inside the angular wedge that
  face occupies at the junction. It is **first-in-walk, not nearest**: the walk
  order is the tie-breaker, so as soon as one face's drop is in-wedge it wins and
  the remaining faces are not even tested; there is no "pick the closest of all
  in-wedge faces" step. The **in-wedge test** is an angular-bounds comparison
  oriented by the face normal: the two bounding edges are **the walk edge
  currently being tested and the next edge after it in disk order** (the two edges
  that share that forward face at `v`) — not two arbitrary edges of the face. Let
  `d1` and `d2` be their directions (from `v`), and `dp` the direction from `v` to
  the projected point. Measure
  the swept angle from `d1` to `d2` and the swept angle from `d1` to `dp`, both as
  *signed* sweeps in the face's winding sense — take each unsigned angle in
  `[0, π]` and replace it by `2π −` that angle when the cross product of its two
  directions points *against* the face normal (`cross(d1, d2)·n < 0`, and likewise
  for `cross(d1, dp)·n`), so reflex wedges are measured correctly. The point is
  in-wedge when the `d1→dp` sweep overshoots the `d1→d2` sweep **by strictly less
  than the angular tolerance `EPS_ANG = 2°` (≈ 0.0349 rad)** — i.e. accept when

  ```text
     wedge_sweep(d1→d2) − drop_sweep(d1→dp) > −EPS_ANG      // EPS_ANG = 2°
  ```

  That `2°` is **not** a numerical round-off guard; it is a genuine geometric
  slack, and its exact magnitude is load-bearing. At `2°` it is wide enough to
  **admit a first face whose drop overshoots its own wedge by a degree or so**,
  which is precisely what a *marginal* case-3 sector produces: when the two
  flanking offset lines both hug the sector's lone in-between silhouette edge, the
  provisional midpoint sits right on the shared wedge boundary, and the first
  face's drop sweeps only ~1–1.5° past its wedge (see the two-petal worked example
  below, where `F1` overshoots `≈ 1.3°` and BMesh **accepts** it). Implementing
  this test with a *tight* epsilon (e.g. `1e-4 rad`) is a real parity bug: it
  wrongly **rejects** that marginally-overshooting first face and advances the
  walk to the next forward face, landing the boundvert on the wrong drop. The same
  `2°` must simultaneously **reject** an *egregiously* out-of-wedge first face
  (the three-petal example below, where `F1` overshoots `≈ 47°`). One tolerance
  covers both petal counts — do not special-case by petal count. That projected
  point becomes `B_k`.
- When an in-between edge has been flagged as the **in-plane reference** for a
  `loop_slide` placement (§8.8), skip any candidate face that is **coplanar with
  that reference edge's forward face** — i.e. whose normal is parallel or
  anti-parallel to the in-plane reference's forward-face normal (their angle near
  `0` or near `π`, within the same small angular tolerance used elsewhere). This
  is a coplanarity test on the *normals*, not an edge-identity test: it drops any
  face lying in the slide's plane, so the meet is not dropped onto the very plane
  the slide is sliding along.

If no face projection lands in-wedge, the provisional midpoint stands. This drop
keeps the patch on the existing surface instead of floating off it, and it is the
junction analogue of the §4.1 / §7.3.1 overshoot guard — but note it operates on
the **two-line midpoint**, never on a global least-squares solution.

##### Worked example: the 2° tolerance decides *both* a two-petal and a three-petal sector

The `2°` in-wedge tolerance is what lets a **single** acceptance rule reproduce
BMesh across petal counts. The number of candidate faces the walk can test is
exactly `1 + (#in-between edges)`: the walk starts at `g_k`'s own forward face and
adds one face per in-between edge. So a **two-petal** case-3 sector (one
out-of-plane in-between edge) offers **two** candidate faces, and a **three-petal**
sector (two out-of-plane in-between edges) offers **three**. The two petal counts
put the *first* face's drop at opposite ends of the overshoot scale, and the same
`2°` slack must get both right:

- In a **two-petal** sector both flanking offset lines hug the sector's lone
  in-between silhouette edge, so the provisional midpoint sits right on the
  *shared boundary* between the first two candidate wedges. The first face's drop
  therefore sweeps only **a degree or so past** its own wedge — a marginal
  overshoot the `2°` slack **absorbs**, so `F1` is **accepted**. This is the case
  a too-tight epsilon breaks: with a `1e-4 rad` threshold the ~1.3° overshoot
  reads as out-of-wedge, `F1` is wrongly rejected, and the walk lands the
  boundvert on `F2`'s drop instead.

- In a **three-petal** sector the two in-between edges push the midpoint deep into
  the sector interior (near the middle petal), so the first face's drop sweeps
  **tens of degrees past** its wedge — an egregious overshoot the `2°` slack
  cannot absorb, so `F1` is **rejected** and the walk advances to `F2`. Here the
  accept-first-without-testing error grows to roughly the offset itself: getting
  the rejection wrong shifts the boundvert by ~the offset along the surface
  normal, and — because the wrong and right drops land near the same in-plane
  `(x, y)` — the error shows up almost entirely as a spurious lift in the
  out-of-plane coordinate.

Both examples below run on the same fixture: an irregular four-spoke apex fan at
the origin `v`, its four spokes running to `(2, 0, 0.5)`, `(0.5, 2, 0)`,
`(-2, 0.3, 0.6)`, `(-0.5, -2, 0)` (two of them lifted, so every petal is
non-planar and every spoke is a silhouette edge), closed by four quad petals at
`offset = 0.3`, `segments = 1`. Label the four forward petal faces `A`, `B`, `C`,
`D` (the face just CCW-forward of spokes 1, 2, 3, 4 respectively); their
`v`-anchored plane normals are

```text
   A ≈ (-0.140, +0.140, 0.980)     C ≈ (+0.154, -0.154, 0.976)
   B ≈ (+0.140, +0.140, 0.980)     D ≈ (-0.110, -0.110, 0.988)
```

###### Two-petal: the marginal accept the `2°` slack must let through

Bevel two **opposite** spokes, `{0,1}` and `{0,3}`. The sector running from spoke
3 to spoke 1 (CCW) wraps the single un-beveled silhouette spoke 4 — a two-petal
case-3 sector with candidate faces `C` (spoke 3's forward face) then `D` (spoke
4's forward face). Its two case-3 offset lines come out skew; their
closest-points midpoint is

```text
   P_mid ≈ (-0.0706, -0.2961, +0.0001)
```

The face-drop walk tests `C` first:

| Face | dropped point | `d1→d2` wedge | `d1→dp` sweep | overshoot | verdict |
|---|---|---|---|---|---|
| `C` | `(-0.07593, -0.29070, -0.03391)` | 84.7° | 86.0° | **+1.30°** | **accepted** — overshoot ≤ 2° slack |
| `D` | `(-0.06613, -0.29164, -0.03975)` | 103.6° | 7.7° | −95.9° | (not reached) |

`C`'s drop `(-0.07593, -0.29070, -0.03391)` is the boundvert `B_k`. Note that `C`
does **not** land strictly inside its wedge — its drop sweeps `86.0°`, `1.30°`
past the `84.7°` wedge — yet BMesh accepts it because the overshoot is within the
`2°` tolerance. An implementation with a tight epsilon rejects `C`, advances to
`D`, and lands the boundvert at `D`'s drop `(-0.06613, -0.29164, -0.03975)`
instead — a small `≈ 0.011`-unit error that is **in-plane-dominated**: the
displacement `C − D ≈ (−0.0098, +0.0009, +0.0058)` moves ≈ 0.0098 within the
`(x, y)` plane against only ≈ 0.0058 in `z`, and decomposed along the forward
face normal `C ≈ (0.154, −0.154, 0.976)` it is ≈ 0.0107 in-plane versus only
≈ 0.004 out-of-plane. This marginal accept is invisible on a
planar sector and only appears once the sector is non-planar, which is why it went
unnoticed until an irregular junction exercised it. The complementary sector
(spoke 1 → spoke 3, wrapping spoke 2) is the mirror of this one: its `F1` overshoots
`≈ 1.17°` and is likewise accepted, landing `(0.07496, 0.29166, -0.03096)`.

###### Three-petal: the egregious reject the same `2°` slack must still make

Now bevel two **adjacent** spokes, `{0,1}` and `{0,2}` — the pair flanking the
first petal (face `A`). That pair's own petal is a single-face case-1 sector; the
**complementary** sector runs from spoke 2 to spoke 1 (CCW) and wraps the other
three petals, with **two** out-of-plane in-between edges (the un-beveled
silhouette spokes 3 and 4), so it is a three-petal case-3 sector. Build its two
offset lines by the case-3 rule (each line's normal is the cross of its flanking
beveled edge with the adjacent in-between edge, sign-fixed by the petal between
them). They come out skew; their closest-points midpoint is

```text
   P_mid ≈ (-0.3501, -0.2948, +0.0108)
```

The face-drop walk visits `B` (spoke 2's forward face), then `C` (spoke 3's),
then `D` (spoke 4's). Only the first two are reached before an acceptance:

| Face | dropped point | `d1→d2` wedge | `d1→dp` sweep | overshoot | verdict |
|---|---|---|---|---|---|
| `B` | `(-0.3390, -0.2836, +0.0889)` | 95.3° | 142.5° | **+47.2°** | **rejected** — overshoot ≫ 2° slack |
| `C` | `(-0.3504, -0.2945, +0.0088)` | 84.7° | 50.2° | −34.5° | **accepted** — in-wedge |

The accepted drop `(-0.3504, -0.2945, +0.0088)` is the boundvert `B_k`. `B`'s drop
is a perfectly good *projection* — it sits on `B`'s `v`-anchored plane — but its
direction from `v` sweeps `142.5°`, `47.2°` past the `95.3°` wedge `B` occupies,
far beyond the `2°` slack, so it lies on the far side of the fan and is discarded.
The correct boundvert lifts only `+0.0088` off the base plane; taking `B`'s
projection instead would lift it `+0.0889` — an error of `≈ 0.08` in the
out-of-plane coordinate at `offset = 0.3`, with the in-plane `(x, y)` barely moved
(`B` and `C`'s drops agree there to `~0.01`).

Reading the two tables together fixes the tolerance. The two-petal `F1`
(`+1.30°` over) and the three-petal `F1` (`+47.2°` over) sit on opposite sides of
the `2°` threshold, so **any** tolerance in the open interval `(1.30°, 47.2°)`
reproduces BMesh on this fixture; BMesh's actual value is `2°`. A threshold at or
below `~1.3°` (such as `1e-4 rad`) wrongly rejects the two-petal marginal accept
and regresses it; a threshold above `~47°` would wrongly accept the three-petal
egregious overshoot. The in-wedge test is therefore neither a strict
inside/outside test nor a free-floating "nearest face" pick — it is a
**bounded-overshoot** first-in-walk accept with a fixed `2°` angular budget.

An implementation that accepts the first face's projection **without** the
in-wedge test — or that computes the wedge bounds from the wrong pair of edges, or
that uses too tight a tolerance — lands the boundvert on the wrong drop. The
in-wedge test is therefore not a corner-case guard: on the three-petal sector it
must *reject* a boundvert whose correct forward face is not the first in the walk
(a `≈ 0.08` error if it fires wrong), and on the two-petal sector it must *not*
reject a first face that only marginally overshoots (a `≈ 0.011` error if it fires
wrong). The `2°` budget is exactly what threads both.

##### Parallel and anti-parallel special cases

Before the line-line solve, two near-degenerate edge angles are handled directly,
because two parallel edges give offset lines that never cross:

- **Edges nearly parallel (angle ≈ 0 between the two edge directions).** Here the
  two flanking edges point almost the *same* way out of `v` (note this is the
  angle between the edge **directions**, distinct from the opening angle of the
  crossing case). The two offset lines are then almost parallel and have no
  well-defined crossing, so the meet is placed straight out from `v`,
  perpendicular to both edges. Sum the two edge directions to get the common
  direction, cross that with a sector normal to get the perpendicular, and push
  out along it by

  ```text
     d = offset / cos(θ/2)
  ```

  where `θ` is the (small) angle between the two edge directions. As `θ → 0`,
  `cos(θ/2) → 1`, so `d → offset`: a straight perpendicular push of one `offset`
  out from `v`. This is a **finite** placement — it does *not* reduce to the
  crossing case's `t / sin(θ/2)` bisector identity, which instead diverges as the
  edges become parallel; the two formulas describe different geometries (a
  perpendicular push here versus a bisector crossing there) and are not limits of
  each other. The `offset` used is the **larger** of the two sides' offsets, so
  symmetric situations elsewhere on the mesh resolve consistently regardless of
  which edge played which role. When no single sector face is available, average
  the normals of the sector's in-between faces (or fall back to the vertex normal)
  to get the plane to build the perpendicular in.

- **Edges nearly anti-parallel (opening angle ≈ 180°).** The two edges are nearly
  a straight line, so the chamfer runs into a near-zero-area sliver. Place the
  meet **on the common edge line**, slid out from `v` by the larger of the two
  offsets (the §7.3 slide). There is no perpendicular offset to take — the meet
  just sits along the line.

##### The zero-offset overshoot guard

When one of the two sides carries a **zero offset** (a degenerate or
weight-zeroed side, §8.7), the offset line for that side passes through `v`
itself, and the crossing with the other line can land *off the end* of the
zero-offset edge — past one of its endpoints. Guard this: if a zero-offset
side's edge does not actually contain the computed meet (the meet projects
beyond an endpoint), **snap the meet to the nearer endpoint** of that edge.
This keeps a zero-width side anchored to its own edge rather than shooting out
along an extension of it.

##### Why this is bounded where a global fit is not

Every boundvert here comes from a **2-line solve over its own two flanking
edges** plus, at most, a projection onto one in-sector face. Adding more
incident faces to the junction does not add rows to any system — it only adds
*more sectors*, each solved independently by the same small local computation. A
naive alternative that placed each boundvert by least-squares against *every*
offset-plane constraint incident to `v` would be over-constrained at an
irregular non-planar junction (more than three non-coplanar constraints for a
3-D point) and **ill-conditioned**: at a sufficiently irregular junction such a
global fit can drive a boundvert far out of position (a large spurious
out-of-plane excursion), whereas the pairwise meet keeps every boundvert near
the surface. This blow-up is the conceptual motivation for the local
construction, not an observed result of any §9 fixture — the global-fit
formulation was never adopted, so there is nothing to measure it against; the
argument stands on the constraint-counting alone. The placement is local *by
construction*, and that locality is what makes irregular junctions behave.

#### 7.6.3 The patch face and the count delta

With every boundvert placed, the junction is closed by **one flat n-gon** — the
**patch face** — whose boundary is the cycle of boundverts `B_0, B_1, …,
B_(s-1)` in disk order (plus, where a sector held unbeveled legs, the on-sector
boundvert still appears exactly once; unbeveled legs add no extra patch corner at
single segment). For `s == 2` (exactly two beveled edges meeting, a "through"
junction with no third beveled direction) there are only two boundverts and *no*
patch face is created — the two strips simply run into each other and the
junction degenerates to a shared seam, the two-boundvert (`s = 2`) degenerate
that produces no patch. The patch face appears once `s ≥ 3`.

This patch is wound exactly as the vertex-bevel cap is (§5.1): it walks the
boundverts **in the disk order** `B_0 → B_1 → … → B_(s−1)`, which is the *same*
statement as "opposite to the way the arriving strip faces traverse the
boundverts", and it is the sense that puts the patch's normal on the junction's
outward axis. Each boundvert-to-boundvert patch edge therefore ends with radial
count 2 (the patch on one side, the arriving strip face on the other) — the
manifold condition. The patch edges are the **same**
edges the arriving strips' near corners already created (each `B_(k-1)`–`B_k`
segment is a strip edge of `g_k`), so the patch *adopts* them rather than minting
duplicates, exactly the share-don't-duplicate discipline of §5.1.

**Count delta versus the isolated-edge case.** The isolated single edge (§7.4)
created *no* fill face at either valence-3 terminal endpoint — the corner was
absorbed by the surviving third face. A junction is the opposite: it **adds one
patch face** per junction vertex with `s ≥ 3` beveled edges, on top of the
per-edge strip quads. So beveling `s` edges that all meet at one interior
junction (and whose far endpoints are isolated valence-3 terminals) gives `s`
strip quads (one per edge) plus `1` junction patch, against the `s` separate
strips' worth a naive "sum of isolated edges" count would predict — the junction
*replaces* the `s` would-be terminal closes at the shared vertex with a single
shared patch. The exact totals for any concrete fixture are best taken from the
`bms_bevel` oracle (§9); the structural rule is "`+1` patch face per `s ≥ 3`
junction, `0` per `s == 2` junction, and the per-edge strip quads as in §7.1."

A two-edge junction (`s == 2`) deserves a special note: it adds no patch face,
but it is still a junction in the sense that its two boundverts are the **shared
meet** of two strips (placed by §7.6.2), not two independent terminal closes. The
two arriving strips meet flush along the boundvert pair, so the result is a
single chamfer that bends around the vertex — distinct from beveling the two
edges in isolation, which would close each end separately. This is the smallest
junction and the natural first scaffold (§9).

The "no patch face" rule for `s == 2` is **not** a single-segment convenience that
the multi-segment vmesh machine later overrides: it survives to every `segments`,
under **both** `vmesh_method`s. At `segments >= 2` the two boundverts are joined by
a **welded profile chain** — one chain of `segments + 1` verts, shared by both
arriving strips — and still no fill face. See **§8.3.0.3**, which is the full spec
(weld-plane override, merge rule, and the two ways to get it wrong).

#### 7.6.4 Width reconciliation around the junction

Before the boundverts are placed, the per-edge offsets are **reconciled** so that
the two strips meeting at each boundvert agree on a width. Each beveled edge
carries a left and a right offset (one per adjacent face / per disk-side); at a
boundvert the right offset of one edge and the left offset of the next must be
compatible for the strips to meet cleanly. In the simple symmetric foundational
case (one global `offset`, planar junction) they already agree and this pass is a
no-op. In general — non-planar junctions, or chains/cycles of beveled edges where
adjusting one boundvert's offsets ripples to its neighbours — the offsets cannot
all simultaneously equal the user spec *and* meet cleanly, so they are solved by a
**linear least-squares reconciliation over the chain or cycle of beveled edges**.

This subsection pins the reconciliation at the depth needed to reproduce BMesh's
*absolute* offset magnitudes, not just their direction. Getting the magnitude
right hinges on three details the loose phrasing above hides: **what the unknowns
actually are**, **the exact relative weight of the two residual families**, and
**which placement pass consumes the reconciled offsets**. Each is load-bearing.

##### 7.6.4.1 The unknowns are per *edge-end*, not per edge

The unknowns are **one offset per boundvert** — specifically the *right* offset of
each boundvert's first edge — with that boundvert's *left* offset slaved to it by
the boundvert's flank-sine ratio `s` (§8.8.4):

```text
   left_offset(boundvert) = s · right_offset(boundvert)
```

The decisive consequence: a single beveled edge has a boundvert at **each** of its
two ends, so it contributes **two independent unknowns** — one at the firing
junction end, one at the far end (a terminal close, §7.5, or another junction).
The far-end offset is **not** the near-end offset carried down the edge unchanged;
it is its own variable, pulled on by its own residuals. Treating a beveled edge as
carrying a single reconciled scalar from the junction out to its terminal — the
natural simplification — is exactly the error that leaves the terminal strip verts
overshooting by a fixed factor (§7.6.4.4). The variable count is the number of
boundverts in the chain/cycle, and a chain's two **endpoints** (the non-slid
boundverts that bracket a run of slid ones — typically two terminal closes) are
themselves variables.

A chain therefore looks like

```text
   variable:      x0        x1        x2
   boundvert:  [term A] -- [apex] -- [term B]
                       e_a        e_b
   (e_a is one beveled edge, term-A end and apex end; e_b the other.
    x0 = term-A right offset, x1 = apex right offset, x2 = term-B right offset.)
```

— three unknowns for a single firing junction flanked by two terminal closes,
even though only **one** boundvert (the apex) actually slid.

##### 7.6.4.2 Two residual families, weighted 1.0 : 0.2

Two residual families are stacked into one least-squares system:

- **Width-match residuals, weight `1.0`.** One residual **per shared beveled edge**
  — i.e. per *adjacent boundvert pair* `(i, next)` along the chain or cycle, where
  `next` is the boundvert at the far end of the edge — driving

  ```text
     right_i  =  s · next.right
  ```

  so the two strips meeting across that shared edge have equal width once the
  flank-sine ratio is folded in. The factor `s` is the **successor** boundvert's
  flank-sine slaving ratio (`next`'s, *not* `i`'s): it is `next`'s §8.8.4 ratio at
  a firing apex and `1` at a non-slid boundvert. So across the canonical chain's
  apex-incident edge `e_a` the residual is `x0 = r · x1` (the apex `x1` is the
  successor, contributing `s = r`), and across `e_b` it is `x1 = x2` (the terminal
  `x2` is the successor, contributing `s = 1`). Count the residuals by **edges,
  not by interior boundverts**: a chain of `n` boundverts has `n − 1` shared edges
  and thus `n − 1` width residuals; a cycle has `n` (the last edge wraps `next`
  around the band back to boundvert `0`). The terminal-incident edges are **not**
  exempt — every shared edge, including the two that close onto the chain's
  terminal ends, contributes its width residual. (Generating only "one per interior
  boundvert" would emit a single residual for the canonical chain — pinning one
  terminal at spec and reproducing the very no-ripple bug §7.6.4.4 / §8.8.5 exist
  to avoid.)
- **Spec-match residuals, weight `0.2`.** A residual pulling an edge-end toward the
  **offset value it held entering the pass** — the user `offset` for a uniform
  bevel. The pairing rule gates on whether slaving is non-trivial:
  - **Slid boundvert (`s ≠ 1`).** The right offset *and* the slaved left offset
    are **distinct** edge-ends, so each gets its own spec-match residual:
    `right → O` and `s · right → O`. At the firing apex this is the pair
    `x1 → O` and `r · x1 → O`; the distinct slaved-left residual is what makes
    the apex weight cancel to the clean `O · (1 + r)/(1 + r²)` of §7.6.4.3.
  - **Non-slid boundvert (`s = 1`).** Left and right coincide, so there is a
    **single** spec-match residual, not two. Emitting the pair here would stack two
    identical `(right − O)` residuals, doubling the spec weight to `2w² = 0.08` and
    turning §7.6.4.3's terminal denominator from `1 + w² = 1.04` into
    `1 + 2w² = 1.08` — contradicting the verified closed form. So the canonical
    chain's two terminals each contribute exactly one spec residual.

The weight that closes the magnitude gap is the spec-match weight: it is **`0.2`**,
applied as the residual's coefficient (right-hand side `0.2 · spec`). Because the
normal equations square the residual coefficients, the spec family enters the
solve with effective weight `0.2² = 0.04` against the width family's `1.0` — i.e.
**width matching is weighted 25× more heavily than spec matching**. This is *not*
an "equal-weight" balance and *not* an infinitesimal "hard width / soft spec"
limit; it is a specific finite ratio, and the reconciled magnitudes depend on it.
Pin the constant: spec-match coefficient `w = 0.2`, effective spec weight
`w² = 0.04`.

The spec target is the offset value **at the moment the pass begins**, captured
before any reconciliation has run — for a uniform bevel that is the user `offset`
on every edge-end. (The provisional junction *positions* computed by §7.6.2 /
§8.8.3 in the first placement pass do **not** write back to the offsets, so the
spec target is still the clean user value.)

##### 7.6.4.3 The single-junction closed form (the realizable `segments = 1` case)

For the three-unknown chain of §7.6.4.1 — one firing apex with flank-sine ratio
`r`, flanked by two terminal closes — the normal equations have a clean closed
form. Write `O` for the user offset and `w² = 0.04`.

**Apex offsets.** The two flanking offsets *at the apex* solve to

```text
   o1 = O · (1 + r) / (1 + r²)          (apex right offset, edge e_b)
   o2 = r · o1 = O · r·(1 + r) / (1 + r²)   (apex left offset, edge e_a)
```

Remarkably the apex offsets are **independent of `w`** — the weight cancels, and
this is exactly the equal-weight "hard width, balanced spec" answer. So an
implementation that models only the apex with a hard width constraint already
gets the apex offsets bit-exact. That is why the *slid apex boundverts* match the
oracle while the terminals do not.

**Terminal-end offsets — the damped ripple.** The far-end (terminal) offset of
each flanking edge is a *separate* variable, and it solves to a **damped blend**
between the apex offset it must width-match and its own spec target `O`:

```text
   terminal_offset = (apex_offset + w² · O) / (1 + w²)
```

Equivalently, the terminal's **displacement from spec** (its "ripple" away from
the un-reconciled value `O`) is the apex's displacement damped by `1/(1+w²)`:

```text
   terminal_offset − O = (apex_offset − O) / (1 + w²) = (apex_offset − O) / 1.04
```

So the terminal moves in the **same direction** as the apex offset deviates from
spec, but only `1/1.04 ≈ 0.9615` as far. The spec-match residual at the terminal's
*own* end is what pulls it back: with one end of the edge dragged to the reconciled
apex offset and the other end tugged toward `O`, the least-squares splits the
difference in the `1 : 0.04` ratio.

##### 7.6.4.4 Why "carry the apex offset to the terminal" overshoots by exactly 1.04×

The tempting simplification — reconcile at the apex, then place the terminal strip
verts from that *same* reconciled apex offset — drops the terminal's own
spec-match residual. It therefore uses `apex_offset` where BMesh uses
`(apex_offset + w²·O)/(1+w²)`, so its terminal ripple is `(apex_offset − O)`
instead of `(apex_offset − O)/1.04`. The terminal strip verts overshoot the oracle
by the constant factor

```text
   1 + w² = 1.04   (a uniform +4.0% on every terminal driven off this junction)
```

independent of `r`, of which edge, and of the offset — a single common scale
factor with the direction exact. (Second-order coupling between the two apex
sectors and their chains spreads the observed factor across a narrow ~4.0–4.2%
band rather than a perfectly flat 4.0%, but the dominant term is exactly `1.04`.)
A uniform overshoot of `1 + (spec-weight)²` after a direction-exact, math-confirmed
spec-pull is the fingerprint of this dropped residual: the fix is to make the
terminal end its own reconciliation variable (or, equivalently for the single
junction, to damp its ripple by `1/1.04` via the closed form above).

##### 7.6.4.5 The reconciliation feeds a *second* placement pass

The reconciled offsets do nothing until they are **re-consumed by a second
boundvert-placement pass**. The junction algorithm places every boundvert
**twice**:

1. **Construct pass.** Place all boundverts from the *spec* offsets (the §7.6.2
   meet / §8.8.3 slide with every edge at `O`). This is the placement §7.6.2 and
   §8.8.3 describe in isolation.
2. **Reconcile**, per §7.6.4.1–§7.6.4.3, mutating the per-edge-end offsets.
3. **Rebuild pass.** Re-run the *identical* placement recipe — §7.6.2 meet for
   non-slid sectors, §8.8.3 slide for slid ones — but now reading the
   **reconciled** offsets. Every boundvert position is recomputed and the existing
   boundvert moved to the new spot.

Both the terminal strip verts (§7.6.4.3–§7.6.4.4) and the slid apex boundverts
(§8.8.3.1) take their final positions from this rebuild pass, off the reconciled
offsets — they are *one* mechanism, not two. An implementation that reconciles
offsets but only re-places the terminals (leaving the apex at its construct-pass
position) will match the terminals and miss the apex by a small along-leg residual
(§8.8.3.1); one that re-places the apex but carries the apex offset unchanged to
the terminals will match the apex and overshoot the terminals by `1.04×`
(§7.6.4.4). Both ends must read the reconciled offsets in the rebuild.

##### 7.6.4.6 Scope and the symmetric no-op

This is a normal-equations least-squares solve (a chain gives a banded system; a
cycle wraps the band into a cyclic one). It is the **only** least-squares solve in
the junction algorithm — it solves for the per-edge-end *offsets* (one scalar per
boundvert), a genuinely coupled chain/cycle problem, and is entirely separate from
the per-boundvert *position* placement of §7.6.2, which is a purely **local
pairwise 2-line meet** with no global system at all. On a fully symmetric
single-`offset` junction no boundvert slides (no flank-sine ratio differs from
`1`), so there is no chain to form: the width residuals are already zero and the
spec residuals already satisfied, and the rebuild pass reproduces the construct
pass exactly. That is why the foundational symmetric junction can skip the pass
entirely and still match the oracle. An implementor targeting only the symmetric
single-`offset` junction may omit this pass initially and add it when broadening to
per-side offsets, non-planar junctions, or `loop_slide` (§8.8); the §9 scaffold
drives the symmetric case where the pass is a no-op. The pass becomes observable
exactly when a boundvert slides — i.e. at a firing irregular `loop_slide` junction
(§8.8.5), where the chain threads the slid apex's flank-sine ratio out to the
terminal strip verts at the far ends of its two flanking edges.

#### 7.6.5 Endpoint valence interaction

The junction at `v` differs from the §7.4 / §7.5 **terminal close** precisely in
how many beveled edges arrive:

- **`s == 1` (terminal edge).** Exactly one beveled edge reaches `v`; the corner
  is closed by the terminal-edge rule (§7.5) — for a valence-3 endpoint the
  surviving third face absorbs the two strip verts (no fill), for valence ≥ 4 a
  fill spans the unbeveled legs. *No* patch face: there is no second strip to
  meet. But there **is** still a 2-line offset meet at each terminal strip vert —
  the beveled edge met against an adjacent unbeveled **leg** at offset 0 (§7.5.1).
  So the terminal is not solve-free; it is a "one beveled, one zero-offset" 2-line
  meet run once per flanking leg rather than between two beveled edges. It shares
  the *intersect-two-offset-lines* step with §7.6.2 but **not** §7.6.2's
  perpendicular recipe: the terminal builds its offset lines from an edge-cross
  local normal, not a sector-face normal (§7.5.1).
- **`s == 2` (through junction).** Two beveled edges reach `v`. Their two strips
  **meet** at the two shared boundverts (the §7.6.2 solve), but no patch face is
  created (§7.6.3). This is the first case where the meet-point solve fires. At
  `segments >= 2` the two strips meet along a **welded chain** of `segments + 1`
  shared verts and *still* take no fill face, under either `vmesh_method` —
  **§8.3.0.3**.
- **`s ≥ 3` (true junction).** Three or more strips meet; the boundverts form a
  ring closed by the single patch face (§7.6.3). The cube corner with all three
  incident edges beveled is the canonical `s == 3` case.

Independently of `s`, the **valence** of `v` (its total incident-edge count,
beveled or not) controls how many unbeveled legs fall *inside* the sectors. A
valence-3 vertex with `s == 2` beveled edges has exactly **one** unbeveled leg,
which sits in one of the two sectors and is absorbed into that sector's boundvert
(§7.6.1). A valence-3 vertex with `s == 3` has **no** unbeveled legs — every
sector is bounded by two beveled edges directly, the cleanest junction. At
**valence ≥ 4** a sector can contain *two or more* unbeveled legs; they are all
absorbed into the one boundvert of that sector at single segment (their faces
join the patch at that boundvert), so higher valence adds incident faces to
re-stitch but **not** extra boundverts or patch corners in the single-segment
regime. (At `segments ≥ 2` those extra legs drive the vertex-mesh patch
subdivisions — the deferred `vmesh_method` fill.)

So the single-segment junction's structure is governed by `s` (boundvert count =
`s`, patch face iff `s ≥ 3`); the endpoint **valence** only adds unbeveled legs
that get absorbed, never new patch corners.

#### 7.6.6 Reflex sectors — the base sharp junction still closes

A sector is **reflex** when the angular gap between its two flanking beveled
edges, measured *through the sector's own face(s)*, exceeds 180°. The minimal
example is a valence-3 apex with all three incident edges beveled, whose two
narrow triangles occupy convex (`< 180°`) sectors and whose single wide quad
sweeps the remaining `> 180°` gap: exactly **one** of the three sectors is
reflex, and it spans one face with no absorbed unbeveled legs.

The single most important fact is that **a reflex sector is filled by the same
machinery as a convex one, even in the base (sharp, no-miter) case.** It is
*not* skipped and the junction does *not* leave the reflex gap open. The classic
implementation mistake is to treat a `> 180°` sector as "un-cappable" — emitting
no boundvert there, or no cap contribution — which leaves the junction with an
unfilled hole. BMesh closes it, and the closure is verifiable by the **Euler
characteristic**: the sharp bevel of the reflex fixture is a closed manifold
(`V − E + F = 2`) at *every* segment count. A dropped reflex cap shows up
immediately as `χ = 1` (one boundary loop) rather than as a subtle positional
drift — the sharp reflex junction is a topology test, not a geometry test.

**Boundvert placement is not reflex-special.** The reflex sector still
contributes exactly **one** boundvert (§7.6.1), placed by the same §7.6.2
pairwise meet. Because the sector's shared face is the wide reflex face, both
offset lines are pushed *into that face's plane*, so their crossing lands on the
**reflex (far) side** of `v` — out along the reflex bisector, opposite the
near/convex bisector — with no branch, reflection, or sign flip: §7.6.2 case 1
produces the far-side point directly from the reflex face's normal. On the
minimal fixture (apex originally at `(0, 0, 1)`, offset `0.2`) the two flanking
edges both lean toward `+y`; their meet lands on the `−y` side, into the wide
quad, at the ordinary `|B − v| = t / sin(θ/2)` distance for the opening angle
`θ ≈ 70.5°` (i.e. `0.2 / sin 35.26° = 0.346`) but on the reflex-side direction.
Oracle-verified boundvert position: `(0, −0.245, 1.245)`.

**What the reflex-ness *does* change is which cap fill runs.** The boundvert
ring is now geometrically **oblique** — the reflex boundvert sits far out on the
opposite side from the two convex boundverts, so the ring is neither equilateral
nor right-angled. Two consequences, split by segment count:

- **`segments == 1`.** The junction is capped by the single flat n-gon patch of
  §7.6.3, unchanged. An oblique/reflex ring is still a valid polygon; the patch
  adopts it in disk order. Oracle: the reflex fixture's `segments = 1` sharp
  bevel is **10 V / 16 E / 8 F** (`χ = 2`), the `s = 3` ring closed by one
  **triangular** patch `[B₀, B₁, B₂]`. There is *no* reflex-specific work at one
  segment.

- **`segments ≥ 2`.** The cap is the [V-ADJ] vertex-mesh of §8.5 rather than a
  flat patch, and here the reflex-ness is *decisive for which sub-path fills the
  cap*. The closed-form **tri-corner** snap (§8.5.1–§8.5.4) qualifies only for a
  right-angle, equal-offset, near-planar 3-corner; a reflex sector's dihedral
  fold always fails §8.5.1's non-degeneracy clause (the corner is neither the
  convex right-angled octant nor the near-planar 3-corner that clause requires).
  An oblique/reflex ring therefore **falls through to the general
  adjacency grid of §8.5.5.5** — the fullness-seeded, subdivide-once-then-
  resample cap that assumes no symmetry. That path fills the junction with a
  **centre vertex plus one quad per sector** (the `s`-quad pinwheel of
  §8.5.5.5(a)); nothing about the reflex sector suppresses a spoke or a face.
  Oracle (offset `0.2`, `segments = 2`): the reflex fixture's sharp bevel is
  **17 V / 28 E / 13 F** (`χ = 2`), the apex cap being three boundverts + three
  mid-chain (spoke) samples + one centre vertex, closed by three quads meeting
  at the centre. The centre is the §8.5.5.5(b) fullness-seeded point carried
  through the **mandatory single subdivision round** (§8.5.5.5(c)/(d), the
  "always subdivide once, even at `segments = 2`" rule) — oracle centre
  `(0, 0.176, 0.863)`, distinct from the raw fullness seed `≈ (0, 0.102, 0.921)`
  precisely *because* that one relaxation round moved it. Its exact position is
  the deterministic once-subdivided Sabin centre of §8.5.5.7; the load-bearing invariant remains the **topology** —
  centre vertex present, three cap quads, junction closed.

The rule for an implementor: route any junction whose boundvert ring carries a
reflex (`> 180°`) sector through the **general** cap fill (§7.6.3 patch at one
segment, §8.5.5.5 general grid at two or more), never through a convex-only fast
path that assumes every sector caps on the near side of `v` or that the ring is
the symmetric cube corner. The reflex sector is a full participant in the ring
and the cap; only the closed-form symmetric snap is unavailable to it. This is
independent of the `miter_outer` parameter: `miter_outer = SHARP` (the default)
still closes the reflex junction as described here — the miter modes of §8.9
*reshape* that closed cap, they do not *create* the closure.

#### 7.6.7 Out-of-scope this subsection (deferred stubs)

The following remain deferred and are tracked as ⏸ / 📝 rows (§8); they are *not*
required to implement the single-segment junction above:

- **The vertex-mesh patch (`segments ≥ 2`).** For multiple segments the flat
  patch face becomes a subdivided vertex-mesh: an adjacency grid
  (`vmesh_method == ADJ`) or a flat cut (`CUTOFF`) blending the arriving rounded
  strips. The single-segment patch (§7.6.3) is the `seg == 1` degenerate of this.
- **Profile geometry (`segments ≥ 2`).** The superellipse / custom profile
  spacing of the strip cross-section; invisible at one segment (a single chamfer
  is straight regardless of profile).
- **Miters (`miter_outer` / `miter_inner` / `spread`).** Reshaping the junction
  where beveled edges meet at reflex / non-reflex angles (`SHARP` / `PATCH` /
  `ARC`). The foundational junction uses the default sharp join; the non-sharp
  modes are **distilled in §8.9**.
- **Per-side offsets / `loop_slide` at the junction.** Distinct `offset_l` /
  `offset_r` per beveled edge; the foundational junction uses one symmetric
  `offset` and the meet-point solve. (The `loop_slide` silhouette-edge slide is
  **no longer deferred** — it is distilled in §8.8 and realised at `segments = 1`
  on this same meet-point; only the per-side offset split remains an §8 concern.)

Until those land, edge bevel is pinned for the isolated single edge (§7.1–§7.5)
and the **single-segment** multi-edge junction (§7.6.1–§7.6.6); the general
multi-segment junction and profiles stay ⏸ (§8), while miters are documented in
§8.9 (riding the [V-ADJ] fill).

### 7.7 Per-edge customdata on an edge bevel

§6.5 gave the per-edge customdata story for **vertex** bevel. This subsection
gives it for **edge** bevel, and it is a separate story because an edge bevel
mints a different set of edges (a strip, a cross-section chain per endpoint, a
junction fill) and sources them from different donors.

The point to take away first, because it is the one an implementor reading §6.7
alone will miss: **this is a copy of the whole per-edge attribute block — crease,
bevel weight, and every custom edge layer — not of the seam / sharp bits.** The
`mark_seam` / `mark_sharp` machinery of §6.7 is a *contiguity-gated variant* of
this copy that runs **on top of** it (§6.7.1 item 1 calls the copy out explicitly),
so an implementation that propagates only the seam / sharp booleans along these
edges will pass every flag test in existence and still silently drop every real
per-edge layer the mesh carries. Land the block copy first; the flag rules refine
it.

Nothing in this subsection is gated on `segments`, on `vmesh_method`, or on the
junction/terminal distinction: it is a property of the attribute copy, not of the
fill.

#### 7.7.1 Surviving originals keep their block

Every original edge that is *re-pointed* rather than destroyed — each unbeveled
leg, whose `v` end moves onto the boundvert / strip vert that absorbed it (§7.6.1,
§7.5) — keeps its identity and therefore its per-edge customdata **unchanged**.
This is §6.5 item 1 verbatim. The beveled edge `E` itself is the one original that
does *not* survive: it is consumed by its strip, and its block lives on only
through the copies below.

#### 7.7.2 The beveled edge's own block: the two outer longitudinal edges

A beveled edge `E`'s strip has `segments + 1` longitudinal edge-lines running the
length of `E` (§6.7.5.1). Exactly **two** of them inherit `E`'s per-edge block:

> **The two *outer* longitudinal edges of `E`'s strip — profile index `0` and
> profile index `segments` — take `E`'s whole per-edge attribute block.** These are
> the edges along which `E`'s two original adjacent faces `fL` and `fR` are
> re-stitched: each face loses its `E` side and gains the strip's near long edge in
> its place (§7.1 item 4), and the edge that *replaces* `E` on a rebuilt face's
> boundary inherits what `E` carried.

The count is **two, always** — one per adjacent face side, independent of
`segments`, and the same whether the strip's ends are terminals or junctions. The
`segments − 1` **interior** longitudinal edges inherit **nothing** (they are minted
on the fillet interior; no original edge lies along them, so there is nothing to
copy) and take the layer default.

```
   E's strip, segments = 3, seen from above (E ran left-to-right).
   segments + 1 = 4 longitudinal lines, drawn below. The two OUTER ones
   (index 0 and index 3) ARE the rebuilt faces' new boundaries -- they are
   lines of the strip, not extra lines outboard of it.

   ......... rebuilt fL's interior .........

       ══════════════════════════════════════  index 0  = rebuilt fL's new
                                                          boundary  <- E's block
       ──────────────────────────────────────  index 1  (strip interior) <- default
       ──────────────────────────────────────  index 2  (strip interior) <- default
       ══════════════════════════════════════  index 3  = rebuilt fR's new
                                                          boundary  <- E's block

   ......... rebuilt fR's interior .........

   Four lines total, not six. ══ carries E's per-edge block; ── takes the
   layer default. The segments - 1 = 2 interior lines are the only ones that
   default; at segments = 1 there are two lines, both outer, both inheriting.
```

#### 7.7.3 A rebuilt face's corner run: the winding-outgoing original

The other half of the copy is the one that fills a *corner*, and it is the exact
rule §6.5.1 states for the vertex-bevel chamfer, generalised to a run:

> **Every edge of a rebuilt original face's corner run inherits the per-edge block
> of that face's _winding-outgoing_ original edge at the beveled vertex** — the
> edge along which the face's corner at `v` *leaves* (the same "winding-outgoing"
> relation the disk walk of §7.6.2 is defined by).

Read "corner run" as in §6.7.1.1(a′): when a face is re-stitched, its single corner
vertex `v` is replaced by a *run* of one or more new boundary vertices; the run's
**edges** are the ones this rule feeds. Every edge of the run takes the **same**
donor — the run's interior vertices own no original edge of their own, so there is
nothing per-edge to vary. Where the run is empty (a face whose `v` corner is
replaced by a single boundvert — the ordinary miter-free junction sector, §7.6.1),
the rule mints nothing and does nothing.

Three regimes produce a non-empty corner run on an edge bevel, and this one rule
covers all three:

1. **A valence-3 terminal (§7.1 item 3 / §8.3.0.1).** The one face at the endpoint
   that is neither `fL` nor `fR` — the face spanning the two unbeveled legs —
   absorbs `E`'s **whole far-end cross-section chain** as its corner run. So all
   `segments` chain edges take that face's winding-outgoing leg's block. *Which* of
   the two legs that is, is decided by the absorbing face's winding, and it **flips
   between the two endpoints of `E`** — so it is not "the leg on `fL`'s side" or any
   such fixed choice. Read it off the absorbing face.

   **Why it flips** (the reason matters, because a plausible-sounding wrong one
   invites a wrong fix). It is **not** that the disk walk runs oppositely at the two
   ends: on a consistently-wound surface the disk walks at both endpoints are
   oriented the same way (each is the §7.6.2 winding walk about that vertex's own
   outward normal). The flip comes from **`E` itself**: `fL` and `fR` traverse `E`
   in **opposite directions**, so the face that *leaves* a given endpoint along `E`
   — the face for which `E` is winding-outgoing there — is `fL` at one endpoint and
   `fR` at the other. Now run the §3.2 fan at endpoint `v`: with the disk in walk
   order `E, L1, L2` (`L1`, `L2` the two legs), the face between `E` and `L1` is the
   one whose corner leaves along `E`, and the absorbing face is the *next* one, the
   one between `L1` and `L2` — whose winding-outgoing leg is therefore `L1`, the leg
   it shares with that `E`-leaving face. Since the `E`-leaving face is `fL` at one
   end and `fR` at the other, the donated leg is the one adjacent to `fL` at one end
   and the one adjacent to `fR` at the other. An implementation must **not** encode
   this as "reverse the disk sense at the far endpoint" — the sense is the same at
   both; only `E`'s two side-faces swap which of them is the outgoing one.
2. **A terminal of valence ≥ 4 (§8.3.0.2).** Here `E`'s far-end chain is **not**
   absorbed by any original face — a *new* fan / poly fill face appears on its inner
   side — so the chain edges inherit **nothing** and take the layer default. What
   *does* inherit is the fill's other boundary edges: each rebuilt original face
   between two legs still has a corner run (its `v` corner is replaced by the pair of
   on-edge verts of its two legs), and that run's edge takes that face's
   winding-outgoing leg's block, exactly as in (1). This is the case a rule stated as
   *"the absorbed leg's block lands on the terminal's far-end chain"* gets wrong: at
   valence 3 the far-end chain **is** the corner run; at valence ≥ 4 it is not, and
   the copy lands on the fill's leg-side edges instead.
3. **A mitered sector (§8.9 / §6.7.5.4).** A miter splits a sector's boundvert, so
   that sector's rebuilt faces get a corner run with real edges in it — the miter's
   fill chain — and the same rule applies to them.

Two consequences worth naming, because both are silent under a topology-only gate:

- **A boundary terminal inherits nothing — when the gap falls between `E`'s two
  flanking legs.** The general rule is the one already stated: a rebuilt face's corner
  run takes that face's winding-outgoing leg, so **the terminal inherits iff some
  rebuilt face has a non-empty corner run at all**. A boundary terminal whose faceless
  **gap** sits directly "behind" `E` — i.e. `E`'s two disk-neighbours *are* the two
  boundary legs, which forces valence **3** — has no third face to absorb anything: no
  rebuilt face, no corner run, and the far-end chain takes the layer default. (An open
  cone's rim vertex is the standard example.) This does **not** generalise to every
  boundary terminal. A boundary terminal of valence ≥ 4 keeps genuine interior faces —
  §8.3.0.2.2's worked valence-4 open-fan terminal has `E` flanked by a radial-1 leg on
  one side and a radial-**2** leg on the other, with a third face that *is* rebuilt and
  *does* carry a corner run — and that face donates exactly as in regime (2) above.
  Read "boundary" strictly as radial-1 here: a radial-0 **wire** spoke is a different
  animal entirely — it is not a leg, it is not in the disk, and it neither donates nor
  receives anything (§7.2.1, §8.3.0.4 point 5). The two are routinely conflated and
  must not be.
- **A plain junction's chain inherits nothing.** At a multi-edge junction the
  re-stitched original faces meet the ring **at a single boundvert each** (§7.6.1) —
  they do not absorb the chain — so the cross-section chains and the whole
  vertex-mesh fill interior take the layer default. The **one** exception is the
  valence-4 "cross" weld, whose extra donation rule is §8.3.0.3's closing note; the
  ordinary `n == 2` weld (a valence-3 corner, two beveled edges) inherits nothing,
  and neither do the patch / fill edges of an `s ≥ 3` junction.

#### 7.7.4 Worked oracle — the cube

Tag every cube edge with a distinct per-edge value and bevel **one** edge,
`E = {0,1}` (both endpoints valence-3 terminals; `v0`'s legs are `{0,3}` and
`{0,4}`, `v1`'s are `{1,2}` and `{1,5}`). At every `segments ∈ {1, 2, 3}`:

| New edge | Block it carries |
|---|---|
| The two outer longitudinal edges of `E`'s strip | `E`'s (`{0,1}`) |
| The `segments − 1` interior longitudinal edges | default |
| The `segments` far-end chain edges at `v0` | `{0,3}`'s — the winding-outgoing leg of the face absorbing `v0` |
| The `segments` far-end chain edges at `v1` | `{1,5}`'s — likewise at `v1` |
| Every re-pointed leg | its own, unchanged |

**Derive the two donor legs, don't take them on trust.** The cube corner `v0` is
already decorated in §6.6.1.1: its three surface edges are `{0,1}` (here `E`),
`{0,3}` and `{0,4}`, and its three incident faces are *front* (between `{0,1}` and
`{0,3}`), *left* (between `{0,3}` and `{0,4}`) and *bottom* (between `{0,4}` and
`{0,1}`) — with the fan `{0,1} → {0,3} → {0,4}` running in the §7.6.2 walk sense
(counter-clockwise about the corner's outward normal, §6.6.1.1 step 1). Read the
donor straight off that fan with §3.2's rule (the face between `e_i` and `e_(i+1)`
has `e_i` as its winding-outgoing edge):

- At `v0` the **absorbing** face — the one that is neither `fL` nor `fR`, i.e. the
  one spanning the two legs `{0,3}` and `{0,4}` — is **left**. It sits between
  `{0,3}` and `{0,4}` in the fan, so its winding-outgoing edge at `v0` is
  **`{0,3}`**. That is the donor, exactly as the table says. (And the `E`-leaving
  face at `v0` is *front*, the face between `{0,1}` and `{0,3}` — which is why the
  donated leg is the one *front* shares, per §7.7.3 regime 1's "why it flips".)
- At `v1` the same fan construction about `v1`'s own outward normal picks out
  `{1,5}` — the leg shared with whichever of `E`'s two side-faces leaves `v1` along
  `E`, and that is the *other* one of the pair.

The two terminals donating from *opposite* sides (`{0,3}` lies in `E`'s `fL`;
`{1,5}` lies in `fR`) is the discriminating observation: it rules out every
"whichever leg is on the left/right of `E`" reading and leaves only the
winding-outgoing rule of §7.7.3. It is *also* the observation that rules out the
wrong explanation §7.7.3 regime 1 warns about — the fan at `v1` is **not** reversed
relative to `v0`'s; only `E`'s outgoing side-face differs. Bevel a **second** edge at `v0` (say `{0,3}`) and
`v0` becomes an `s == 2` weld: its chain edges then carry **nothing** (no rebuilt
face absorbs them), while `{0,3}`'s own strip picks up its two outer longitudinal
edges and its far end at `v3` takes `{2,3}`'s block by the same rule.

#### 7.7.5 Scope

This is the per-**edge** customdata story. It does not cover per-loop
interpolation across the strip (the loop-data hooks of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10; the value rule
is §5.2.5, the donor is the §8 stub), the **per-vertex** blend on the strip verts
(**§5.2.3** — the donor pair is the vertex and the far end of the *leg* the strip
vert sits on, never the beveled edge's far end), the `material`
index on the new faces (§6.6), or the seam / sharp **flags**, which take this copy
as their base and then gate it (§6.7 for the single-segment rules, §6.7.5.2 for the
`segments ≥ 2` restatement). The one edge-bevel per-edge copy *not* in this
subsection is the cross weld's, §8.3.0.3.

---

## 8. Documented-as-future (stubs)

The following are real parts of bevel **not** specified by this guide. Each is a
matrix row at ⏸ until its algorithm is documented. They are listed here so an
implementor reading the foundational case knows the boundary of what is pinned.

### 8.1 The multi-segment vmesh-patch machine — sub-stage map

Most of the remaining stubs (multi-segment, `vmesh_method`, profile, miters,
`loop_slide`, multi-segment flag propagation, bevel weights) are **not
independent features** — they are facets of one construction: the
**vertex-mesh patch** that fills a beveled corner when `segments ≥ 2`. At one
segment that corner is a single flat patch face (§5 for vertex bevel, §7.6.3 for
the edge-bevel junction); at `segments ≥ 2` it becomes a subdivided grid of new
verts and faces blending the rounded profile strips arriving along each beveled
edge. The single-segment patch is the `seg == 1` degenerate of this machine.

That machine, its distill-vs-crate decisions, and the order its sub-stages must
be implemented in are **decomposed** in the parity dashboard's prerequisite file
(the dependency DAG and per-stage testing-tier analysis live there, since they
are tracking concerns rather than algorithm prose). The first cycle of that DAG —
**[P]** placement and the **[V-CUT]** cutoff fill — is now distilled to
implementable depth in §8.2 / §8.3 below; the rest stay forward stubs. The
sub-stages, in dependency order, are:

- **[P] Multi-segment boundvert placement** — an *extension* of the landed
  single-segment meet-point (§7.6.2): the same per-sector pairwise offset-line
  meet, now placing the `segments ≥ 2` boundvert ring. **Not** a new solver. The
  ring is the patch boundary everything else stands on. **Distilled in §8.2.**
- **[S] Profile sampling** — the `profile` / `profile_type` cross-section: a
  superellipse (or custom curve) sampled at `seg + 1` even-arc-length parameters
  along each strip. Invisible at one segment. **Distilled in §8.6** (the
  superellipse family, the `profile → r` exponent map, `custom_profile`, and the
  even-chord sampler, reducing to the §8.3.6 circular default).
- **[V-ADJ] / [V-CUT] vmesh fill (`vmesh_method`)** — tile the patch interior:
  `ADJ` is the default subdivided adjacency grid; `CUTOFF` is a flat cut across
  the junction. Both build on [P]; **both also consume [S]** for the default
  profile (cutoff adopts the same arc-sampled profile chain the grid does, §8.2.2
  / §8.3) — [V-CUT] is *not* [P]-only except at the degenerate flat (straight-chord)
  profile. **[V-CUT] distilled in §8.3; [V-ADJ] distilled for the forced
  `segments = 2` 3-way (cube-corner) case in §8.5, the larger-`segments` cube
  corner in §8.5.5.1–§8.5.5.4, and the general non-symmetric / general-valence
  relaxation grid in §8.5.5.5, and the curved / square / square-in / pipe profile
  grid variants in §8.5.5.5(f)** — the [V-ADJ] fill is distilled bar **one** named
  facet: the square (parallel-offset) grid's arc- and patch-sector centreline seeds,
  i.e. its interaction with the outer miter (the scope note in §8.5.5.5(f.5)).
- **[M] Miters (`miter_outer` / `miter_inner` / `spread`)** — reshape the
  boundverts and patch at reflex / non-reflex junctions (`SHARP` / `PATCH` /
  `ARC`). Reuses the [P] meet-point; reshapes the [V-\*] fill. **Distilled in
  §8.9** (the reflex/non-reflex classification, the outer-miter boundvert
  additions + neighbour-plane repositioning, the inner-miter arc start + `spread`,
  the circular miter profile, and the per-sector count deltas).
- **[L] `loop_slide`** — a placement preference on [P]: bias the boundvert
  toward sliding along existing edge directions rather than enforcing strictly
  even offsets at the junction. (Distinct from the per-side `offset_l` /
  `offset_r` offset split, which is its own §8 concern.) **Distilled in §8.8**
  (the silhouette-leg firing condition, the meet-on-the-leg placement, and the
  segment-count-independence finding — [L] takes full effect at `segments = 1`
  on the landed §7.6.2 junction meet-point, no vmesh fill required).
- **[W] Per-element bevel weights** — per-vert / per-edge weight layers scaling
  the effective `offset` that feeds [P]; orthogonal to the fill, and (per §8.7.5)
  fully realised at `segments = 1` on the landed placement paths. **Distilled in
  §8.7.**
- **[F] Multi-segment `mark_seam` / `mark_sharp`** — the §6.7 flag propagation
  extended so each bridged span becomes a *run* of profile-segment edges across
  the [V-\*] fill. **Distilled in §6.7.5** (the two strip edge classes, mechanism
  (1) on the two outer longitudinal edges, and mechanism (2)'s outermost-ring gap
  bridging over the profile chain); the **[M] miter-crossing** case is distilled
  to implementable depth for the single-face reflex miter (§6.7.5.4 cases (1)–(3))
  and the multi-face reflex miter (§6.7.5.4 case (4)) — the key result being that a
  miter's fill chain is a **corner run** and inherits the flag under the
  unconditional §6.7.1.1 AND, not under `mark_seam` / `mark_sharp`.

These seven named sub-stages ([P], [S], [V-ADJ]/[V-CUT], [M], [L], [W], [F])
are exactly the facets of the patch machine. The §8 stub list below is a
*superset*: it also carries bullets that are **independent of the patch machine**
— `offset_type` ≠ `OFFSET` (a per-edge slide-distance re-measure, §4.3),
`clamp_overlap` (a global offset-shrink guard), and `harden_normals` /
`face_strength_mode` (purely shading, computed after the topology is fixed — the
post-pass distilled in §8.10). Those three close on their own and are not blocked
on the patch machine. (`material` used to sit in this list as a fourth; it no
longer does. §6.6's two-stage value rule is segment-count-independent by
construction, and §6.6.1 / §6.6.1.3 / §6.6.2 now answer the *donor* question for
every §8 fill this guide distils — the multi-segment profile strip, the ADJ grid,
the CUTOFF fill, the centre n-gon, and both miter fills. Nothing about `material`
is blocked on the patch machine or on anything else.) A pragmatic first cycle is
**[P] + [S] + [V-CUT]** (placement, profile arc-sampling, plus the simpler
cutoff fill, canonical → strict A/B at the default profile) before the harder
adjacency-grid relaxation [V-ADJ]. Note this is **[P] + [S] + [V-CUT]**, not
[P] + [V-CUT] alone: §8.2.2 establishes that the default-profile cutoff consumes
[S]'s arc-spaced interior samples, so [S] is a genuine dependency of the cutoff
fill at the default profile, not only of the adjacency grid.

The next subsections distil **[P] multi-segment boundvert placement** (§8.2),
the **[V-CUT] cutoff fill** (§8.3, with the **[S] dependency** it carries in
§8.3.6), the **[V-ADJ] adjacency-grid fill** for the forced `segments = 2`
3-way (cube-corner) case (§8.5), and the **full [S] profile sampler** — the
general superellipse cross-section, the `profile → r` exponent map,
`custom_profile`, and the even-arc-length spacing (§8.6), **[W] per-element
bevel weights** (§8.7, the offset prescale that is realised at `segments = 1`
independent of the fill), and **[L] `loop_slide`** (§8.8, the silhouette-leg
boundvert slide that is likewise realised at `segments = 1` on the landed
junction meet-point). The larger-`segments` cube corner and the **general
non-symmetric / general-valence [V-ADJ] relaxation grid** are now distilled too
(§8.5.5.1–§8.5.5.5, profile-grid variants included, §8.5.5.5(f)). The remaining
patch-machine sub-stage [M] stays a forward stub in the bullet list (§8.4); [F]
multi-segment flag propagation is now distilled in §6.7.5, including both the
single-face reflex miter-crossing (§6.7.5.4 cases (1)–(3)) and the multi-face
reflex miter-crossing (§6.7.5.4 case (4)) — with the miter fill chain's
corner-run inheritance (§6.7.1.1(a′)) as the load-bearing rule.

### 8.2 [P] Multi-segment boundvert placement

The first thing to settle for `segments ≥ 2` is **where the boundverts sit** —
the ring of points that forms the *boundary* of the corner patch. The headline
result is that **the boundvert ring does not move when `segments` changes**: a
multi-segment junction places the **same** boundverts, by the **same** solve, as
the single-segment junction of §7.6. The segment count drives everything
*downstream* of the ring (the profile cross-section, the interior fill), never
the ring itself.

#### 8.2.1 The ring is the §7.6 ring, unchanged

Recall the single-segment junction (§7.6.1): walking the disk of the junction
vertex `v` and visiting its `s` beveled edges in order, there is exactly one
**boundvert** `B_k` per angular *sector* between consecutive beveled edges
`g_k → g_(k+1)`, giving a cycle of `s` boundverts `B_0, …, B_(s-1)`. Each `B_k`
is placed at the **pairwise meet-point** of the two flanking strips' offset
lines — the 2-line intersection of §7.6.2 (a local solve over just that sector's
two beveled edges; skew lines resolve to their closest-points midpoint dropped
onto an in-sector face, never a global fit over all incident faces).

For `segments ≥ 2`, **none of that changes**:

- **The boundvert *count* is still `s`** — one per sector, exactly as §7.6.1.
  Multiple segments subdivide the *strip cross-section between* boundverts; they
  do **not** add boundverts. A higher endpoint valence still only adds absorbed
  unbeveled legs inside a sector (§7.6.5), never new ring corners.
- **Each boundvert's *position* is still the §7.6.2 meet-point.** The boundvert
  is the pairwise offset-line meet of the same two flanking beveled edges,
  computed from the *original* incident-face geometry and the (reconciled, §7.6.4)
  per-edge offsets. The number of segments is not an input to the meet solve.
- **The ring *order* (the cyclic `B_0 … B_(s-1)`) is still disk order.** The
  patch boundary loop visits the boundverts in the same sector order.

So an implementor who has §7.6.2's `solve_meet_point` already has [P]: place the
ring exactly as for one segment, ignoring `segments` at this stage. The
multi-segment work is entirely the *fill* (§8.3 / the [V-ADJ] stub) that spans
this ring.

#### 8.2.2 What `segments ≥ 2` *does* introduce: the per-boundvert profile chain

The one new structure attached to each boundvert at `segments ≥ 2` is its
**profile chain** — a sequence of `segments + 1` sampled points running along
the strip cross-section that arrives at that boundvert. The chain's two ends are
pinned to the ring: sample `0` is the boundvert `B_k` itself, and sample
`segments` is the next boundvert `B_(k+1)` (the chain spans the patch-boundary
edge between two consecutive boundverts). The `segments − 1` interior samples lie
*between* them on the profile curve (a straight chord at the degenerate
`segments = 1`, where the chain is just the two endpoints and the "fillet" is
flat).

```
   one sector's patch-boundary edge at segments = 3 (4 samples):

      B_k = P0 ---- P1 ---- P2 ---- P3 = B_(k+1)
            \________ profile chain of B_k ________/

      P0, P3 are ring boundverts (shared with neighbours);
      P1, P2 are new interior strip verts on the cross-section.
```

The *placement* of the interior samples `P1 … P(segments−1)` is the [S] profile
stage (the superellipse / custom-curve evaluation). For [P] the only commitments
are structural and segment-count-driven, not shape-driven:

- each sector owns a chain of `segments + 1` points indexed `0 … segments`;
- index `0` and index `segments` are the two ring boundverts (shared with the
  neighbouring sectors' chains at those indices);
- the chain endpoints are *exactly* the §7.6.2 ring positions, so the boundary
  the fill spans is fully determined by [P] alone, independent of how [S] later
  spaces the interior.

[P] fixes the chain's **endpoints and count**; [S] fixes the **interior spacing**.
The interior samples are **not** a free implementation choice and are **not** a
straight even-spaced subdivision of the chord for the cases the matrix tracks —
they lie on the **profile curve**:

- **For the default profile** (`profile = 0.5`, i.e. the circular-arc
  superellipse), the interior samples lie on a **circular arc** between the two
  boundverts, spaced by **equal arc-angle**. At `segments = 2` the single interior
  sample is the arc's **45° point**, not the straight midpoint of the chord: in
  the profile's unit cell it is `(sin 45°, cos 45°) ≈ (0.707, 0.707)`, whereas the
  straight midpoint would be `(0.5, 0.5)`. The two differ by ≈ `0.21` of the
  cell — far above any position-bucket tolerance — so an implementation that
  straight-subdivided the chord lands every interior chain vert (and therefore
  every cut-face boundary that adopts it, §8.3.2) in the wrong position bucket.
- **For a flat / line profile** (`profile = 0.25`, the straight-line profile,
  where the cross-section degenerates to a straight chord) the interior samples
  *are* an even-spaced straight subdivision — but that is the special-case
  collapse of the arc evaluation, not the default.

The consequence for the cutoff fill (§8.3): cutoff **adopts whatever chain it is
handed** and does not itself decide interior spacing — but the chain it is handed,
for the default profile, is **arc-sampled by [S]**. So the cutoff fill at the
default profile is **not** implementable from [P] alone; it consumes [S]'s
arc-spaced interior samples to place its cut-face boundaries. This corrects an
earlier framing that treated cutoff as straight-subdivided and therefore [P]-only:
the interior spacing the default cutoff inherits is the same even-arc-length
superellipse sampling the adjacency grid uses, so **[V-CUT] depends on [P] *and*
[S]** for the default profile, the regime the strict-position A/B scaffold
exercises. The only sub-case where cutoff *is* [P]-only is the flat straight-line
profile, whose straight-chord spacing [P] could fix without [S] — but that is not
the default and not the scaffolded case.

##### 8.2.2.1 The profile cell and its 3-D frame

The "unit cell" the arc sample lives in is a unit square in `(u, v)` coordinates,
and the chain's 3-D placement is a single affine map of that square into space.
This subsection pins that map to implementable depth: its three control points,
its four corners, the two in-plane axes, and the projection that flattens it onto
the profile plane. Everything the interior-sample placement and the cutoff height
(§8.3.3) need is fixed here.

**The three control points.** A sector's profile chain is governed by three 3-D
points — two of them already placed by [P], one derived:

- **`start`** — the chain's `0`-end ring boundvert `P_0 = B_k` (§7.6.2). Fixes
  cell corner `(0, 1)`.
- **`end`** — the chain's `segments`-end ring boundvert `P_segments = B_(k+1)`.
  Fixes cell corner `(1, 0)`.
- **`mid`** (the *bulge control point*) — the cell's `(1, 1)` corner, the point
  the arc bulges out toward. This is the missing piece: two ring endpoints alone
  do **not** fix a quarter-circle center, and `mid` is what supplies the third
  constraint. It is computed, not free:
  - **For a beveled-edge sector** (the cutoff case — the chain runs across a
    beveled edge `E`): `mid` is **the point on `E`'s line closest to the
    `start–end` line** — the foot, on `E`, of the mutual-nearest-point
    (closest-approach) pair between `E`'s infinite line and the infinite line
    through `start` and `end`. Geometrically this is where the two strips' inner
    offset lines would meet if extended, lifted onto the edge; it is the apex of
    the `start–mid–end` triangle whose two legs the arc rounds. (Computed as the
    `E`-side result of a line/line nearest-point solve, not a midpoint
    projection — the two are equal only when `start–end` is perpendicular to `E`.)
  - **Degenerate `mid` — the two-tier rescue.** When `start`, `mid`, `end` come
    out collinear (the triangle has no area, e.g. `start–end` already lies along
    `E`), the closest-approach `mid` supplies no bulge. This does **not** mean
    the chain collapses: collapse is the *last* resort, and two rescues are
    tried first. See **"The degenerate-`mid` rescue"** below in this same
    subsection — get this wrong and a whole class of sectors (every planar
    corner, i.e. every zero-area `start`–`mid`–`end` triangle, which is the
    common case and not an exotic one) emits straight chords where BMesh emits
    a curved profile.

**The cell's origin and axes.** With the three control points in hand, build the
in-plane frame directly from them. Let

```text
   a_axis = mid − start        (in-plane axis 1, from the (0,1) corner toward (1,1))
   b_axis = mid − end          (in-plane axis 2, from the (1,0) corner toward (1,1))
   origin = start + end − mid   (the (0,0) corner: the bulge reflected through the
                                 start–end midpoint)
```

The four corners of the cell are then exactly:

```text
   (0,0) -> origin = start + end − mid     (corner opposite the bulge)
   (1,0) -> end     = P_segments           (a ring boundvert)
   (0,1) -> start   = P_0                   (a ring boundvert)
   (1,1) -> mid                            (the bulge control point)
```

so the quarter-arc's **center** — the corner the arc curves around — is the
`(0, 0)` origin `start + end − mid`, and the arc's two ends `(0,1)`/`(1,0)` are
the two ring boundverts, exactly as the chain requires.

**The cell → 3-D map.** A cell point `(u, v)` maps to 3-D by

```text
   cell_to_3d(u, v) = origin + u · a_axis + v · b_axis
                    = (start + end − mid) + u · (mid − start) + v · (mid − end)
```

Check the corners: `(0,0)→origin`, `(1,0)→end`, `(0,1)→start`, `(1,1)→mid`. The
two axes are **not** assumed orthogonal or equal-length — they are literally the
two triangle legs `mid−start` and `mid−end`, so a non-isosceles or non-right
corner maps to a correspondingly skewed cell. That skew is intended: it is what
lets the same unit-square arc sampling serve corners of arbitrary opening angle.

**The mid-plane and the final projection.** The cell as mapped above is planar —
it lies in the plane spanned by `a_axis` and `b_axis`, i.e. the plane through the
three control points, whose normal is

```text
   mid_plane_normal = normalize( normalize(mid − start) × normalize(mid − end) )
```

This is "the chain's mid-plane": the plane containing `start`, `mid`, `end`. For
the in-plane (planar-corner) case this is already the final position. When the
sampled chain should additionally be **projected along the beveled edge's
direction onto a fixed profile plane** — so that all of `E`'s cross-sections line
up cleanly along the edge — the sample is finished by casting a ray from
`cell_to_3d(u, v)` along the profile's **projection direction** until it meets the
profile plane (the `mid_plane_normal` through a chosen plane point, typically
`start`). Concretely:

```text
   raw       = cell_to_3d(u, v)
   sample_3d = intersect_line_plane(raw, raw + projection_dir, plane_point, mid_plane_normal)
```

Name that casting direction `projection_dir`, the profile's **projection direction**. It
is a quantity of the profile in its own right, *initialised* to `edge_dir` (the unit
direction of `E`) but **not synonymous with it** — the degenerate-`mid` rescue below
re-points it, and downstream tests that mean "the direction we project along" must
read `projection_dir`, not `edge_dir`. Together with `plane_point`/`mid_plane_normal` it is
the whole of the profile's projection setup. When `projection_dir` is **zero** the profile
is not projected at all and the sample is just `raw`. For the default-profile cube-corner
junction the projection is along the edge and the plane is the start-anchored
mid-plane; the net effect is that the single `segments = 2` interior sample lands
at the arc's 45° point in the cell — `(u, v) = (sin 45°, cos 45°) ≈ (0.707,
0.707)` — mapped through `cell_to_3d` and projected, **not** at the straight
chord midpoint.

**The degenerate-`mid` rescue — two tiers, then collapse.** Everything above rests
on the `start`–`mid`–`end` triangle having **area**. The cell's two axes are that
triangle's legs (`a_axis = mid − start`, `b_axis = mid − end`) and its normal is
their cross product. So if `mid` lands *on* the line through `start` and `end`, the
two axes are parallel: the cell has no basis, `mid_plane_normal` is the zero vector,
and there is nothing to sample a bulge in. That is the **collinear** case, and the
closest-approach `mid` of §8.2.2 produces it routinely — it is a planar corner's
normal state, not a pathology.

Recovering a frame therefore means one thing: find a **replacement bulge point off
the `start`–`end` line**. Which point is not arbitrary. The cross-section is the
blend the strip has to land in, so it has to stay in the plane the corner's own
un-beveled **legs** (§7.6.1) already define — that is where the surface on either
side of the bevel lives, and a bulge out of it would lift the strip off the model.
Now note where the boundverts sit in exactly this configuration: a boundvert
against an unbeveled leg is a **zero-offset** meet, so it lands *on* that leg
(§7.5.1). `start` and `end` are therefore points on the two legs, both legs run out
of `v`, and so the plane through `start`, `v`, `end` **is** the plane the legs span.
And `v` is off the `start`–`end` chord not because the boundverts "moved away from
it" — sliding puts them *on* the legs — but because **the two legs are not
collinear**: `start` and `end` sit on two distinct rays out of `v`, so `v` is the
apex of a genuine triangle over the chord. (Collinear legs are exactly the condition
under which even this rescue degenerates — the tier-3 collapse below.) `v` is
therefore the point the frame is missing: in the plane the cross-section must lie in,
and off the chord. That is tier 1, and it is why a planar corner still bevels as a
*curve* rather than a facet.

**The derivation's precondition, and what happens outside it.** The argument above
reads `start` and `end` as **leg points**, which is exact only when **both** edges
flanking `E` in `v`'s disk are **unbeveled**. Three cases, and the spec is
unconditional even where the derivation is not:

- **Both flanking edges unbeveled.** The argument holds exactly: `v` is the leg-plane
  apex, tier 1 is the right bulge point, and tier 2's gate (below) does not fire.
- **Exactly one flanking edge beveled** (the *mixed* sector — and note this is the
  common case, e.g. the `s == 2` cube junction of §8.3.0.3, where `B_0` is the in-face
  meet of the two beveled edges' offset lines and lies on *no* leg). Tier 2's gate
  needs **both** flanking edges beveled, so it does not fire either — **tier 1 still
  applies, unconditionally**, and `v` is used as the bulge point anyway. The
  leg-plane derivation does not justify it here (one endpoint is an offset-line meet,
  not a leg point), but it remains a well-defined off-chord point in the corner's own
  frame, and at a weld it is moot: the weld-plane override re-planes the profile onto
  plane(`v`, `B_0`, `B_1`) regardless (§8.3.0.3).
- **Both flanking edges beveled** (and `s ≥ 3`). Now *neither* endpoint is a leg
  point, no leg plane is in play at all, and `v` has no claim to being the bulge
  point. This is tier 2's scope: the bulge follows the two neighbours' own offset
  lines instead, to wherever those two would meet.

A straight chord is the *last* resort, reached only when a rescue is attempted and
itself comes out degenerate. The order matters, and each tier has a different scope:

```rust
// Reached only when start, mid, end are collinear. `E` is the beveled edge the
// chain runs across; `v` is the original vertex. `prev_edge_in_disk` and
// `next_edge_in_disk` are E's disk-PREDECESSOR and disk-SUCCESSOR edge-halves at
// `v` — they belong to E, not to the sector, and they are NOT "legs": a leg is by
// definition unbeveled (§7.6.1), and tier 2 fires only when these two ARE beveled.
fn rescue_degenerate_mid(E, v, start, end) -> Mid {
    // Tier 1 — UNCONDITIONAL. Any beveled-edge sector, any number of beveled
    // edges `s` at the vertex, any `segments`. The bulge control point is taken
    // from the ORIGINAL VERTEX itself.
    let mut mid = v.position;

    // Tier 2 — only when BOTH disk-neighbour edge-halves of `E` are themselves
    // beveled AND the vertex has `s >= 3` beveled edges. Then the bulge is
    // instead the meet of the two neighbours' offset lines: the line from
    // `start` along the disk-predecessor's direction, and the line from `end`
    // along the disk-successor's direction.
    if E.prev_edge_in_disk.is_beveled
        && E.next_edge_in_disk.is_beveled
        && v.beveled_edge_count >= 3
    {
        let d_prev = direction_of(E.prev_edge_in_disk);
        let d_next = direction_of(E.next_edge_in_disk);
        if parallel(d_prev, d_next) {
            return Mid::Collapsed;              // tier 3
        }
        match nearest_meet(line(start, d_prev), line(end, d_next)) {
            Some(meet) => mid = meet,
            None       => return Mid::Collapsed, // tier 3
        }
    }

    // Tier 3 — LAST RESORT. Even the re-derived triangle can be degenerate
    // (`start`, `mid`, `end` still collinear, e.g. `v` itself lies on the
    // start–end line). Only then does the profile become a straight chord.
    if collinear(start, mid, end) { return Mid::Collapsed; }

    Mid::At(mid)
}
```

Three consequences an implementor must carry:

- **Tier 1 is the general case, not an `s == 2` special case.** Every collinear
  beveled-edge sector gets a vertex-derived `mid` first, whatever `s` is. The
  cross-section it produces bulges through the original vertex and stays in the
  leg plane — a curve, in the plane the strip has to blend into, rather than a
  flat chord cutting the corner off.
- **Tier 2 is the narrow one.** It needs *both* disk-neighbour edge-halves of `E`
  beveled **and** `s >= 3`. It is the case the tier-1 argument does not cover: with
  both neighbours beveled there is no leg plane to stay in, so the bulge tracks the
  neighbours' offset lines rather than the raw vertex.
- **Collapse (`Mid::Collapsed`) means a straight chord**: `mid` becomes the plain
  midpoint of `start–end`, the profile is flagged **linear**, the interior is the
  even straight subdivision of `start–end`, and the cell map above is not used.
  It is reached only from a *failed* tier-2 meet (parallel or non-intersecting
  offset lines) or from a re-derived triangle that is *still* collinear — never
  directly from the initial collinearity.

When a rescue *succeeds*, the frame is rebuilt from the new `mid` — `a_axis`,
`b_axis`, `origin` and `mid_plane_normal` all recomputed by the formulas above —
and one more thing changes: the **projection direction is switched from the edge
direction to the plane normal itself** (`projection_dir := mid_plane_normal`), so the
samples drop orthogonally into the rescued plane instead of being cast along `E`.
The plane's **anchor stays `start`**. (The tempting alternative — anchoring the
rescued plane at `v` — is *not* what happens; only the normal and the projection
direction change.) This is the split that makes `projection_dir` worth naming separately:
after a rescue `projection_dir ≠ edge_dir`, and every later test phrased against "the
projection direction" — the terminal snap below, the weld override's gate
(§8.3.0.3) — means `projection_dir`.

A **collapse** (tier 3) goes further: the chord profile has *no* projection setup at
all. `plane_point`, `mid_plane_normal` and `projection_dir` are all **zeroed**. "`projection_dir`
is zero" is thus the machine-checkable signature of a collapsed profile, and both
downstream overrides key on it.

**The terminal-far-end plane override (`mid_plane_normal` snap).** The default
`mid_plane_normal` above — the normal of the `start–mid–end` triangle — is the
right plane at a *junction* beveled edge, but it is **wrong at a terminal far
end** (the un-beveled endpoint of an edge whose other end is the junction, §7.5 /
§8.3.0.1). There the beveled edge `E` tilts up out of the terminal vertex's rim,
so its `mid` (the on-edge foot, which sits partway up `E`) lifts the `start–mid–
end` plane out of the rim — and the projected samples float off the surface with
it. A terminal whose disk has **three or more edges** (one beveled edge plus two
or more legs) therefore **replaces** `mid_plane_normal` with the normal of the
triangle formed by the **terminal vertex `v_term` itself and the two chain
endpoints**:

```text
   mid_plane_normal := normalize( normalize(v_term − start) × normalize(v_term − end) )
```

(anchored, as before, at `plane_point = start`). Because `v_term` and both chain
endpoints lie in — or very near — the plane of the terminal's un-beveled legs, this
snaps the whole far-end cross-section flat into that rim plane, which is the surface
the strip has to blend into; the default mid-plane instead floats it off. This is the
terminal analogue of the junction's edge-span sector normal (§7.6.2 case 1): both
replace a face-derived plane that a non-planar corner tilts with a plane pinned to
the corner's own frame.

**The snap's three preconditions** — and note that *none* of them is "is the normal
parallel to `edge_dir`":

1. **A collapsed profile is skipped outright.** If the profile's `projection_dir` is zero
   (the tier-3 chord above), the snap **returns immediately, changing nothing** —
   not even the stickiness mark of (3). There is no projection to re-plane. This is
   the same precondition the weld override's all-or-nothing gate rests on (§8.3.0.3),
   and for the same reason.
2. **The candidate plane must be well-formed *and must not contain the profile's
   own projection direction*.** The second half is the part that is easy to state
   wrongly. The referent is **`projection_dir`, not `edge_dir`** — for a *rescued* profile
   those differ (`projection_dir` is then the rescued plane's normal), and it is `projection_dir`
   the samples are cast along. The reason the test exists is geometric: if `projection_dir`
   lay *in* the candidate plane, the projection rays would run parallel to the very
   plane they are supposed to meet, and the projection would be ill-defined. It is
   checked against **both** triangle legs independently:

   ```text
      d_s     = normalize(v_term − start)          d_e  = normalize(v_term − end)
      n_cand  = normalize(d_s × d_e)               // the candidate plane's normal
      n_s     = normalize(d_s × projection_dir)
      n_e     = normalize(d_e × projection_dir)

      apply the snap  iff  n_cand, n_s and n_e are all non-degenerate  (each cross
                           product has length > ε before normalising — this is what
                           rules out collinear v_term/start/end)
                      and  |dot(n_cand, n_s)| < 1 − ε
                      and  |dot(n_cand, n_e)| < 1 − ε
   ```

   `|dot(n_cand, n_s)| ≈ 1` says the candidate plane and the plane spanned by
   `(d_s, projection_dir)` coincide — i.e. `projection_dir` lies in the candidate plane. Either
   test failing keeps the default mid-plane.
3. **The snap is sticky, and stickiness is *not* conditional on (2) passing.**
   Any profile the snap was *attempted* on — i.e. any profile that got past (1) —
   is marked as carrying **custom parameters**, whether or not its normal was
   actually replaced. That mark is what makes the snap survive the recompute
   described next; an implementation that snaps the plane but omits the mark will
   see the recompute silently restore the default mid-plane and undo the snap — the
   samples float back off the rim, with nothing in the topology to show for it.

**The recompute, and why any override needs a mark — derive → override → mark, per
site.** Frame derivation (`start`/`end`/`mid` + rescue, the cell axes, `plane_point`,
`mid_plane_normal`, `projection_dir`) is a **pure function of the boundvert** and can
be run at any time, as often as you like. That is what makes the following three-beat
discipline work, and getting the beats in the wrong order is a silent-misplacement
bug:

1. **Derive, at the override site.** An override *reads* frame fields — the terminal
   snap reads `projection_dir` and both chain endpoints; the weld override (§8.3.0.3)
   reads both profiles' `projection_dir_k` for its all-or-nothing gate, plus both
   anchors. So the site must **derive the affected profile's frame from scratch first,
   right there**, immediately before overriding. The terminal snap derives the
   terminal's single beveled boundvert's frame (it fires only at disk valence ≥ 3);
   the weld override derives **both** welded profiles' frames back-to-back, at the
   moment the weld pair is identified during the vmesh build.
2. **Override.** Replace the normal (only the normal — §8.3.0.3), having just
   computed the frame the gates are tested against.
3. **Mark.** Set the boundvert's **custom-parameters** flag, unconditionally, once
   past the site's zero-`projection_dir` guard.

Then, after *all* boundary building is finished, a **single blanket pass over every
boundvert of the vertex** finalises the profiles. The pass is a catch-all: for each
boundvert it derives the frame from scratch **unless the boundvert is marked**, then
samples the chain through whatever frame is now in place.

```rust
for boundvert in vertex.boundverts_in_ring_order() {
    if !boundvert.profile.has_custom_params {
        derive_profile_frame(&mut boundvert.profile);   // §8.2.2.1, rescue included
    }
    sample_profile_chain(&mut boundvert.profile);       // §8.3.6 spacing
}
```

Two consequences an implementor must carry:

- **An override that skips beat 1 does nothing at all.** With no frame derived yet,
  `projection_dir` is still zero, the zero-`projection_dir` guard fires, and both
  overrides return immediately — the terminal snap changing nothing, the weld
  override not even setting its mark. The blanket pass then derives the *default*
  frame and the samples land in the wrong plane, with nothing in the topology to show
  for it.
- **An override that skips beat 3 is a no-op with extra steps.** The mark is the only
  thing standing between an override and its own erasure by the blanket pass; the
  symptom is, again, purely positional.

A corollary worth naming, because it is what makes §8.3.0.3's gate well-posed: the
**degenerate-`mid` rescue runs for the two welded profiles at the weld site**, as part
of beat 1. So by the time the weld override tests `projection_dir_k`, that field is
already in its final tri-state — the edge direction (no rescue), the rescued plane's
normal (rescue succeeded), or **zero** (tier-3 collapse) — which is exactly the
distinction the weld's all-or-nothing gate keys on.

*Worked check (the single-face reflex fixture's terminal far ends, `offset = 0.2`,
`segments = 2`).* At the un-beveled end `v_term = (1, 1, 0)` of a beveled apex edge,
the two chain endpoints (`start`, `end`) slide onto the terminal's two rim legs and
land at `(0.88761, 0.71902, 0)` and `(0.80388, 1.07845, 0)` — both at `z = 0`. The
on-edge `mid` sits up the tilted edge at `(0.91483, 0.91483, 0.08517)`, so the
**default** `start–mid–end` mid-plane projects the single interior sample to
`(0.87436, 0.90540, 0.03528)` — lifted `~0.035` off the rim. Snapping
`mid_plane_normal` to the `v_term–start–end` triangle (here `(0, 0, ±1)`, the rim
plane) instead lands that sample flat at `(0.90964, 0.94068, 0)`, and the
symmetric far end over the apex's third edge lands at `(0, 1.35435, 0)` — matching
the oracle's flat-on-rim placement exactly.

With this frame the whole chain is placeable: endpoints from [P], each interior
sample `k` from its cell coordinate `(u_k, v_k)` (the [S] arc spacing, §8.3.6)
run through `cell_to_3d` and the projection. The cutoff fill (§8.3) consumes the
resulting 3-D chain verts directly, and the cutoff height (§8.3.3) is read off
the same cell corners.

###### 8.2.2.1.1 The [V-ADJ] boundary resample — the emitted chain is not the raw profile

The placement above — interior sample `k` at the cell coordinate `(u_k, v_k)`
mapped through `cell_to_3d` — is the **raw** profile chain. It is the position the
**[V-ADJ] adjacency fill** (§8.5.5) wants at its *coarse* control resolution, and
it is **not**, in general, the position the fill **emits**. For the round-over
vmesh the boundary is not frozen at the raw samples of the target resolution: the
adjacency fill reaches its final `segments` by starting from a 2-segment control
cage, **doubling** it one cubic-subdivision step at a time until it is at least
`segments` wide, and, if that overshoots, **resampling back down** to `segments`.
Each subdivision step re-pins the boundary ring to the *exact* profile samples at
the finer (doubled) resolution; the down-resample then reads each target sample
back off that finer polyline **by chord fraction**, not by cell angle.

**The gate is two-part.** Both parts must hold for an emitted sample to differ
from its raw value, and the *first* part is about `segments` alone — cell geometry
has nothing to say about it:

- **(i) Does a down-resample run at all?** The part **both** fills share is the
  *ceiling*:
  ```text
  N = next power of two ≥ segments          // both fills
  ```
  The fills differ in one place only — whether there is additionally a **floor** of
  `4` — and the difference bites at exactly one segment count:
  - **General cap:** its coarse net is always `segments = 2` and it **always doubles
    at least once** before testing (§8.5.5.5(d)'s blockquote — which scopes itself
    to the general fill and to nothing else). So the general fill, and *only* the
    general fill, carries the floor: `N = next pow2 ≥ max(4, segments)`, i.e.
    `N = 4` even when `segments = 2`, and the seg-2 general cap therefore *does*
    resample (4 → 2). The floor is a **general-fill fact**, not a shared one.
  - **Tri-corner cap:** it does **not** inherit that "always doubles once" rule; it
    reaches its target by **§8.5.5.1 / §8.5.5.2** — `r = ⌈log₂(target / 2)⌉`
    doubling rounds, i.e. "refine to the nearest power of two **at or above** the
    target, then resample down". That is the bare ceiling with **no** floor. At
    `segments = 2` it rounds to `r = 0`: the seg-2 control grid **is** the final
    grid (§8.5.2, §8.5.5.5(d)'s blockquote), so **neither the doubling nor the
    down-resample stage runs at all** — only step 4's snap, which runs
    unconditionally. For every `segments ≥ 3` the ceiling already delivers `N ≥ 4`
    unaided, so the floor would be inert there anyway: at `segments = 3` the
    tri-corner cap does materialise `N = 4` and does resample, and the oracle
    resamples the cube corner at `segments = 3` from exactly that `N = 4` polyline.

  **Why writing `max(4, ·)` on both fills is nevertheless harmless — and why you
  must not "unify" the two by deleting the general fill's forced first doubling.**
  The `4` floor is only ever load-bearing at `segments = 2`, and at `segments = 2`
  the tri-corner cap is *unobservably* indifferent to it: the §8.5.1 trigger
  (three boundverts, equal offsets, right-angled octant) **forces a symmetric
  cell**, and gate part (ii)'s `segments = 2` corollary says a symmetric cell's
  single interior sample has chord fraction `0.5` on both polylines — so the
  4 → 2 resample the floor would invent is the **identity**, and the snap that
  follows lands on the same curve point either way. Both readings emit the same
  vertex. The *converse* edit is a real bug: an implementor who instead deletes
  the general fill's "always doubles once" rule so that one formula (`N = next
  pow2 ≥ segments`, no floor) fits both fills will **break the general fill's
  `segments = 2` apex** — that forced round is precisely what relaxes the
  fullness-seeded centre off its seed (§8.5.5.5(d), the inner-miter apex of
  §8.9.5). Keep the two round-count rules distinct; only their *emitted rim*
  coincides.

  With that settled, a down-resample runs exactly when `N ≠ segments` — i.e. when
  `segments` is **not a power of two** (`3, 5, 6, 7, 9, …`), and, **on the general
  fill only**, when `segments == 2` (source `4`; the tri-corner cap at
  `segments = 2` resamples nothing, to the same effect). It does **not** run for
  `segments ∈ {4, 8, 16, …}` on either fill: there the doubling lands on the target
  exactly and the emitted chain **is** the raw chain. (Step 4's grid-level snap
  still *runs* on the tri-corner cap there — it is merely the identity on the rim,
  because a raw power-of-two sample is already on the curve. It is not skipped; see
  step 1.)
- **(ii) Given it runs, does it move anything?** The resample is the identity at a
  target index `k` only when the raw sample `T_k` both *lies on the source
  polyline* and *carries the same chord fraction* on the source polyline as it does
  on the target polyline. Because `N` is a power of two, a non-power-of-two
  `segments` never divides `N`, so at `segments = 3, 5, 6, 7, …` the raw interior
  samples are generically **not even vertices of the source polyline** — they sit
  on the profile curve *between* source vertices, off its chords. **Those chains
  move regardless of cell symmetry.** The only structural exemption is a
  mirror-symmetric cell's on-bisector central sample at **even** `segments` (chord
  fraction `0.5` on both polylines, and a source vertex whenever `segments | N`),
  which is pinned by symmetry alone.

Two corollaries an implementor must not get backwards:

- **At `segments == 2`, and only there, cell symmetry alone decides.** The target
  polyline is `[start, S(45°), end]`, whose single interior sample **is** the
  source vertex `Q_2`, so the resample is the identity iff the naive sample's chord
  fraction is `0.5` — iff the cell's two legs `|mid − start|` and `|mid − end|` are
  equal (a **symmetric** cell). A **skewed** cell (unequal legs) is displaced.
- **At non-power-of-two `segments` the resample moves the interior samples of
  *every* chain — symmetric cells included.** "Symmetric ⇒ exact" is a
  `segments = 2` fact, not a general one. The `segments = 3` congruent
  three-edge fan of §8.9.5.1 has a perfectly **symmetric** arc cell
  (`|mid − B_1| = |mid − B_3| = 0.92676`) and its emitted interior samples still
  land ≈1900 quanta off the raw ones.

The historically load-bearing **skewed**-cell case is the **outer-miter
arc-flanking cross-section** (§8.9.2 / §8.9.2.2): the cross-section of a reflex
sector's flanking beveled edge runs from a plain shoulder meet (`start`) to the
sector's **inward-repositioned arc-start boundvert** `B_1` (`end`). The reposition
(§8.9.2) slides `B_1` along the beveled edge *toward* the junction, so the
`end`-side leg `|mid − end|` is shorter than the offset-length `start`-side leg
`|mid − start|`. That inequality is what makes the chord fraction of the 45°
sample differ from `0.5`, so even at `segments = 2` the resample shifts the sample
off the naive 45° point — by a fraction of a degree of arc, but well past the
isomorphism quantum (§8.5.5.7). Placing the sample at the raw 45° cell point
(correct for a *symmetric* strip at `segments = 2`, and **only** there) is the
mistake this subsection corrects.

**The rule (general `segments`).** Given the cell of §8.2.2.1 — `start`, `end`,
the on-edge `mid` (the closest-approach foot on `E` of §8.2.2.1), the
`mid_plane_normal`, and the projection direction `projection_dir` (§8.2.2.1 — `edge_dir`
by default, but *not* after a degenerate-`mid` rescue) — let `cell(u, v)` denote the
fully-projected 3-D cell map (`cell_to_3d` followed by the `projection_dir` projection
onto the mid-plane). Write

```text
S(θ) = cell(sin θ, cos θ)          S(0°) = start ,  S(90°) = end
```

for the projected point at cross-section arc angle `θ`, measured **from the
`start` end** (the circular default's even-arc-length parametrisation, §8.6.4; a
non-circular profile substitutes its own even-chord parametrisation and everything
below is unchanged). Then:

1. **Materialise the profile at the source resolution `N`.** With
   `N = next power of two ≥ max(4, segments)`, build the `N + 1` projected
   polyline points
   ```text
   Q_m = S( 90°·m / N )      m = 0 … N       (Q_0 = start ,  Q_N = end)
   ```
   These are the exact even-arc-length samples of the *`N`-segment* profile, each
   mapped and projected through the same cell. If `N == segments`, **skip to step
   4** — no chord resample runs (part (i) of the gate), and the chain entering
   step 4 is this raw chain. (**Do not return here.** Step 4 is a *grid-level*
   step that this rule merely invokes, not a fourth step of the chord resample: on
   the tri-corner cap it snaps the **whole grid**, interior and apex included, and
   the interior/apex snap is what §8.5.5.6 invariants (2) and (4) rest on. At
   `segments ∈ {4, 8, 16, …}` the snap happens to be the **identity on the rim** —
   an even-angle sample of the raw power-of-two polyline is already on the curve —
   which is what the §8.5.5.5 summary table's third row means by "snap: identity".
   It means *identity*, not *skipped*.)
2. **Build the raw target chain and take its chord fractions.** The raw samples are
   ```text
   T_k = S( 90°·k / segments )      k = 0 … segments
   ```
   and their normalised chord fractions along their **own** polyline are
   ```text
   f_0 = 0 ,  f_k = f_{k-1} + |T_k − T_{k-1}| ,   then divide all f by f_segments .
   ```
   (At `segments = 2` this is the single number
   `f_1 = |T_1 − start| / (|T_1 − start| + |end − T_1|)`, which is `0.5` for a
   symmetric cell and pushed toward the shorter leg by skew.)
3. **Read each target sample back off the source polyline at its chord fraction.**
   Accumulate the source polyline's own normalised chord lengths
   ```text
   g_0 = 0 ,  g_m = g_{m-1} + |Q_m − Q_{m-1}| ,   then divide all g by g_N ,
   ```
   and for each `k`, find the span `[Q_j, Q_{j+1}]` with `g_j ≤ f_k ≤ g_{j+1}` and
   linearly interpolate:
   ```text
   emitted_k = Q_j + ( (f_k − g_j) / (g_{j+1} − g_j) ) · (Q_{j+1} − Q_j) .
   ```
   The two ends are fixed (`f_0 = 0`, `f_segments = 1`), so only the
   `segments − 1` interior samples can move.
4. **Snap back onto the profile curve — but only on the closed-form tri-corner
   cap.** This step is **not a fourth step of the chord resample**: it is the
   fill's own *grid-level* snap (§8.5.5.3), which the boundary rule merely
   **invokes** on the rim it just emitted. The same snap independently covers the
   grid **interior and apex** — that is what §8.5.5.6 invariants (2) and (4) rest
   on — so it must be hooked at the grid, and it runs whether or not a chord
   resample ran. Step 3's output lies on a *chord* of the source polyline, hence
   strictly **inside** the profile curve; whether it stays there depends on which
   [V-ADJ] fill owns the cap:
   - **Tri-corner closed-form cap** (the §8.5.1 trigger: `s = 3`, equal offsets,
     right-angled corner, `affect == EDGES`, default superellipse). The fill
     finishes with the **superellipsoid snap** of §8.5.5.3, and that snap covers
     the *emitted boundary chain* as well as the interior. So the chord point is
     projected radially back out onto the corner superellipsoid:
     ```text
     emitted_k := snap( emitted_k )        // §8.5.5.3, c and R of the corner frame
     ```
     Equivalently, in the cell frame of step 1: renormalise the sample's cell
     coordinates onto the profile curve, `(u, v) := (u, v) / (u² + v²)^(1/2)` for
     the circular default. The net effect is that the emitted sample stays on the
     profile curve but at a **shifted arc angle** — the chord-fraction
     reparametrisation is *angular*, not radial.
   - **General cap** (§8.5.5.5 — any other valence, oblique frame, unequal
     offsets, reflex ring, and every outer-miter cap). There is **no**
     superellipsoid, hence **no snap**: the emitted sample is step 3's chord point
     verbatim, sitting inside the profile curve.

   This is the *only* place the two fills differ on the boundary. Both resample;
   only the tri-corner one re-projects.

Every quantity here is already in hand at re-stitch time; the rule adds only the
extra cell evaluations at the source resolution, a one-dimensional chord
resample, and (on the tri-corner path) a radial projection. Steps 1–3 are **safe
to run unconditionally** — where the gate above says they should not move a
sample, the arithmetic returns that sample unchanged — so an implementation
should always run them and never predicate them on chain *kind*, nor on cell skew
alone. Step 4 is the one genuinely conditional part, and its condition is exactly
the §8.5.1 tri-corner trigger — **not** "is this an outer-miter cap", and **not**
"is this chain an arc".

**Oracle read-out (2026-07-11) — the three candidate rules, discriminated.** Both
halves of the scoping rule are pinned against `bms_bevel` by
`bevel_adj_boundary_resample.rs`
(`adj_cap_rim_tri_corner_resamples_then_snaps_onto_superellipsoid`,
`adj_cap_rim_general_ring_emits_the_bare_resample_unsnapped`, and the
power-of-two contrast `adj_cap_rim_power_of_two_segments_emits_the_raw_profile_chain`).
The numbers, so no later cycle re-derives them.

**Read the table with three definitions in hand.**

- **Every figure below is the *first* interior sample, `k = 1`** — the sample one
  step in from `start`. The other interior samples of the same chain sit on
  *different spans* of the `N`-point source polyline and carry **different**
  residuals, so do not calibrate a regression check against these numbers at any
  other `k`. Two concrete counter-examples: at `segments = 5` the cube corner's
  `k = 2` sample is ≈`3.08e-5` from its raw even-angle point — **twice** the
  `1.52e-5` in the `k = 1` row; and the pyramid apex's `k = 2` cell radius is
  ≈`0.99692`, not the `0.99537` quoted for `k = 1`. (The scaffolds themselves
  assert over **all** interior samples; only this table is indexed.)
- **"Cell radius"** means the radius `√(u² + v²)` of the sample's coordinates in
  the §8.2.2.1 cross-section cell — the cell whose origin is the on-edge `mid` and
  whose axes run to `start` and `end`. For the circular default the profile curve
  is the **unit** superellipse of §8.6 in exactly that frame, so *cell radius `= 1`
  ⟺ on the profile curve*, and cell radius `< 1` ⟺ strictly inside it.
- **"resample+snap" in the last column is a *rival rule*, evaluated even where the
  oracle does not take it.** On the tri-corner rows the snap surface is the real
  §8.5.5.3 corner sphere. On the **general** rows there *is* no superellipsoid
  (§8.5.5.3) — so the column is scored by the only closed form available there, the
  cell-frame renormalisation of step 4 (`(u, v) := (u, v)/√(u² + v²)`, i.e. push the
  chord point back out to cell radius `1`). It is scored purely to show the oracle
  does **not** do it.

| cap | `segments` | emitted interior sample (`k = 1`) is… | `d` to raw even-angle | `d` to bare resample | `d` to resample+snap |
|---|---|---|---|---|---|
| cube corner (tri-corner, `offset = 0.25`) | 3 | **resample + snap**, at arc angle `29.95660°` (not `30°`), on the sphere to `1.5e-8` | `1.894e-4` (≈19 quanta) | `4.265e-3` | **`2.18e-8`** |
| cube corner | 5 | same | `1.52e-5` | `1.156e-3` | **`4.3e-8`** |
| cube corner | 6 | same (the on-bisector `45°` sample is the symmetry-exempt fixed point) | `2.34e-5` | `1.070e-3` | **`2.0e-8`** |
| valence-4 pyramid apex (general, `offset = 0.3`) | 3 | **bare resample**, at cell radius `0.98299` — *inside* the profile curve | `4.877e-3` | **`1.56e-7`** | `4.878e-3` |
| valence-4 pyramid apex | 5 | same, cell radius `0.99537` | `1.343e-3` | **`2.2e-7`** | `1.348e-3` |
| either cap | 4 | **raw** (source `N = 4 = segments`; no chord resample runs, gate part (i); step 4's snap runs but is the identity on the rim) | `≈0` | `≈0` | `≈0` |

(The pyramid row's `4.878e-3 > 4.877e-3` is **not** a transcription slip: the
cell-frame renormalisation is radial in the *cell*'s frame, whose axes at that apex
are **non-orthogonal**, so cell-radial motion is not world-radial motion and the
snap can push the sample marginally *further* from the raw even-angle point than the
bare chord point already was.)

The tri-corner rows are what reconcile this subsection with §8.5.5.6 invariant (2):
the resample *does* fire on the cube corner, and the sample still lands on the
superellipsoid, because step 4 puts it back. The general rows are what tell an
implementor that a raw rim there is not a Tier-2 rounding but a ≈490-quantum
error.

**Worked trace — `octagonal_bipyramid`, outer `ARC`, four beveled edges
`A–R1 … A–R4`, `offset = 0.2`, `segments = 2` (oracle-verified to f32
precision; displayed coordinates are truncated toward zero at five decimals,
not rounded).** The reflex sector's leading flanking beveled edge is `A–R4` (apex
`A = (0, 0, 1)`, rim `R4 = (−0.70711, 0.70711, 0)`). Its cross-section runs from
the shoulder meet of `A–R3`/`A–R4`,
```text
start = (-0.19194,  0.46338,  0.45712)
```
to the inward-repositioned arc start
```text
end = B_1 = (-0.36871,  0.24371,  0.42679) .
```
The on-edge foot is `mid = (-0.35577, 0.35577, 0.49687)`, giving legs
`|mid − start| = 0.200` (the offset) and `|mid − end| = 0.133` — a genuinely
**unequal-offset** cell. The naive 45° sample is
```text
P_1 = S(45°) = (-0.31157,  0.35446,  0.46470)     (the wrong, symmetric-cell value)
```
Its chord fraction along `[start, P_1, end]` is `f = 0.5542` (not `0.5` — the
skew). The 4-segment polyline is
```text
Q_0 = (-0.19194,  0.46338,  0.45712) = start
Q_1 = S(22.5°)
Q_2 = S(45°)  = P_1
Q_3 = S(67.5°)
Q_4 = (-0.36871,  0.24371,  0.42679) = end
```
whose normalised chord fractions are `g = (0, 0.276, 0.552, 0.800, 1)`. Since
`f = 0.5542` falls just past `g_2 = 0.552`, it lands in the span `[Q_2, Q_3]` at
sub-fraction `0.0079`, and the resample yields
```text
sample = (-0.31188,  0.35399,  0.46459)
```
which matches BMesh's flanking cross-section vertex to f32 precision (the naive
`P_1` misses it by ~0.0005 world-units, ~50 quanta — the exact residual that had
held row **B2** below parity). The **mirror-image** trailing flank (`A–R1`,
`end = B_3` — an equally skewed cell, the reflection of this one) resolves by the
identical rule to `(0.47085, 0.02978, 0.46459)`.

> **Scope.** This resample is a property of the [V-ADJ] round-over fill's
> **boundary emission** — it applies to the ring-edge chains **of a cap**, and to
> nothing else. Three chain kinds are therefore **out of scope** and emit their raw
> §8.2.2.1 samples verbatim:
>
> - the **cutoff** fill (§8.3), which consumes the coarse chain verts directly;
> - the **single-segment** strip (§7.6), which has no interior sample to move;
> - the **terminal far-end cross-section chain** (§8.2.2.1's `mid_plane_normal`
>   snap) — the cross-section at the *un-beveled* end of a beveled edge. It belongs
>   to no cap and has no boundvert ring, so there is no [V-ADJ] fill to own its
>   emission and no source grid to resample it against. (Honest state: **not
>   oracle-discriminated by any current fixture** — the worked terminal trace is
>   `segments = 2` on a *symmetric* cell, where the gate's `segments = 2` corollary
>   makes resample and raw agree anyway. Emitting it raw is what the "cap-owned
>   chains only" scoping implies and what the fixtures are consistent with; a
>   skewed-cell terminal at `segments = 2`, or any terminal at `segments = 3`, would
>   discriminate it and is the natural follow-up.)
>
> Its `segments` dependence is entirely part (i) of the gate above: at
> `segments ∈ {4, 8, 16, …}` no down-resample runs at all and the boundary is the
> exact raw profile chain; at `segments = 2` and at every non-power-of-two count the
> profile is materialised at the next power of two `≥ max(4, segments)` and read back
> by chord fraction. The `segments = 2` and `segments = 3` cases are both
> oracle-pinned (here and in §8.9.5.1).
>
> **The snap (step 4) is gated on the *fill*, never on the chain.** The one
> conditional in the whole rule is "does this cap take the §8.5.1 closed-form
> tri-corner path?". If yes, the emitted rim is snapped back onto the corner
> superellipsoid and every rim vert satisfies §8.5.5.6 invariant (2). If no —
> valence `≠ 3`, unequal offsets, oblique corner, reflex ring, or *any*
> outer-miter cap (§8.9.5.3 builds those as general valence-`(s+1)` grids) — the
> rim is emitted as the bare chord point and sits inside the profile curve. A gate
> keyed on "is this an outer-miter cap" instead is **over-broad in one direction
> and under-broad in the other**: it skips the resample on the tri-corner cap
> (≈19 quanta of rim error at `segments = 3`, invisible to the §8.5.5.6
> invariants-only comparison) *and* on the general cap (≈490 quanta, likewise
> invisible to §8.5.5.7's).
>
> **It is never gated on chain *kind* — and *skew* alone is the gate only at
> `segments = 2`.** The rule above is written around a strip cross-section cell
> because that is where it was first observed, but the fill applies it to **every
> ring-edge chain of the cap**, including the reflex outer-miter **arc** chain
> (§8.9.5.1) and a patch chord. At `segments = 2` a skewed cell is displaced and a
> symmetric one is untouched; at `3, 5, 6, 7, …` **every** interior sample of
> **every** chain is displaced, symmetric cells included (§8.9.5.1's `segments = 3`
> congruent-fan trace is exactly that). An implementation that special-cases
> "internal / non-strip chains are emitted raw" will reproduce every symmetric
> `segments = 2` driver and then miss the asymmetric-reflex-fan arc bulge by
> ~803 quanta (§8.9.5.1's absorbed-leg trace); one that gates on skew alone will
> additionally miss every non-power-of-two chain.
>
> **The resample governs the *emitted* rim only.** The coarse `(i, 0, 1)` control
> point that the adjacency fill's extraordinary-centre stencil consumes is the
> **raw** (un-resampled) sample — see §8.5.5.5(a), the "the centre stencil consumes
> the raw coarse profile mids" paragraph of §8.5.5.5, and §8.9.5.3. Both roles read
> the same cell; they must not be collapsed into one value in either direction.

#### 8.2.3 The even/odd central-vertex parity (a [P]-adjacent note)

§4.2 flagged that multi-segment **vertex** bevel introduces a central cap vertex
at the corner when `segments` is even, and straddles the corner without one when
odd. The same parity governs the junction patch's *interior* (it controls
whether the adjacency grid has a centre vertex), but it is an interior-fill
concern, not a ring concern: the **boundvert ring is parity-independent**, always
`s` verts. Cutoff (§8.3) sidesteps the parity question entirely by replacing the
graded interior with flat cut faces and a bottom ring or, when it collapses, a
single apex (§8.3.2 / §8.3.4), so [P] + [V-CUT] never needs the central-vertex
parity logic; it surfaces only with the [V-ADJ] adjacency grid.

### 8.3 [V-CUT] Cutoff vmesh fill (`vmesh_method == CUTOFF`)

`vmesh_method` chooses how the multi-segment corner patch is *filled* once [P]
has placed the boundvert ring (§8.2). The default `ADJ` tiles the corner with a
rounded subdivided grid blending the arriving profile strips (the [V-ADJ] stub).
`CUTOFF` is the alternative: instead of rounding the corner, it **slices it off
with a flat cut**, producing a small set of flat polygons whose interior is
combinatorially simple — and, in the common 3-way case, *forced*, which is what
makes it strictly A/B-comparable.

The mental model: imagine the rounded `ADJ` corner as a dome over the ring; the
cutoff replaces the dome with a set of flat faces that fold down from the ring to
a lower **bottom ring** of corner verts, like chamfering the dome flat. Each
sector contributes one flat "cut" face spanning its profile chain; the bottom
ring of corner verts is closed off by one bottom face.

**A note on what cutoff presupposes.** Everything below — the cut faces, the
bottom face, the down-push — runs *after* the per-boundvert profile chains
(§8.2.2) and the per-edge **multi-segment strips** (§8.3.0) already exist. The
cutoff fill mints no chain vert and no strip face of its own; it consumes the
profile-chain verts as its cut faces' top edges and adopts the chain edges the
strips already built. So the strip construction (§8.3.0) is a prerequisite of
cutoff, not a part of it — and, crucially, it is the same strip-and-vmesh
machinery the adjacency grid uses, which is why the default-profile cutoff is
**not** a self-contained [P]-only fill (§8.3.6).

#### 8.3.0 The multi-segment strip along each beveled edge

Before any corner can be filled, each beveled edge must shed its **multi-segment
strip** — the `segments`-wide ribbon of faces running the length of the edge,
the multi-segment generalisation of the single-segment strip quad (§7.1 item 2 /
§7.6). This is the structure §8.3.2's cut faces adopt their top edges from, and
§7.6 only ever built the `segments = 1` case (a single quad); the multi-segment
strip is distilled here.

**The two endpoints each contribute a profile chain.** A beveled edge `E` runs
between two endpoints, `p` and `q`. *Each* endpoint is a junction-or-terminal
corner with its own boundvert ring (§7.6.1 / §8.2.1) and its own profile chains
(§8.2.2). The strip of `E` spans the **rung-to-rung** correspondence between
`E`'s profile chain at `p` and `E`'s profile chain at `q`:

- At endpoint `p`, edge `E` owns a chain `P_0^p, P_1^p, …, P_segments^p` running
  across the patch-boundary edge on `E`'s side of `p`'s ring. `P_0^p` and
  `P_segments^p` are two of `p`'s boundverts (the two flanking `E`, §7.6.1); the
  interior `P_1^p … P_(segments−1)^p` are the [S] arc samples (§8.2.2).
- At endpoint `q`, symmetrically, `E` owns a chain `P_0^q, …, P_segments^q`.

**The strip is `segments` quads stacked along the edge.** Number the rungs so
that rung `k` of the strip joins `p`'s chain sample `k` to `q`'s chain sample
`segments − k` (the two chains run *toward* each other, so `p`'s sample `0` pairs
with `q`'s sample `segments`, and vice-versa). The strip is then the `segments`
quads, one per `k` from `1` to `segments`:

```
   strip of E at segments = 3 (4 rungs at each endpoint):

      p's chain:   P0^p --- P1^p --- P2^p --- P3^p     (across p's ring on E's side)
                    |        |        |        |
      strip quads:  | quad1  | quad2  | quad3  |        (segments = 3 quads)
                    |        |        |        |
      q's chain:   P3^q --- P2^q --- P1^q --- P0^q     (q's chain, reversed)

   quad k (k = 1..segments) has corners:
       P_(k-1)^p , P_k^p                  (p-side rung k-1 and k)
   i.e.  P_(k-1)^p — P_k^p — P_(segments-k)^q — P_(segments-k+1)^q
```

Concretely each quad `k` has the four corners — `p`-side sample `k−1`, `p`-side
sample `k`, `q`-side sample `segments−k`, `q`-side sample `segments−k+1` — wound
so the quad's two long edges run along the strip (one on each adjacent original
face's side) and its two short edges are the rungs. At `segments = 1` this
collapses to the single quad `P_0^p — P_1^p — P_0^q — P_1^q` of §7.1, recovering
the foundational strip.

**Both ends carry interior chain verts.** The load-bearing point for cutoff is
that the strip carries the profile chain at **both** its ends — at the junction
end *and* at the terminal far end. There is no asymmetry where one end is a full
`segments + 1` chain and the other a single point: every endpoint of every
beveled edge owns a conceptual corner record — the same per-beveled-vertex
junction structure on both ends — carrying a profile chain on `E`'s boundvert
pair, so both ends of the strip have `segments + 1` rungs. The terminal far end
therefore is **not** a single absorbed vertex the way the single-segment close
treated it (§7.4): at `segments ≥ 2` the strip arrives at the terminal a full
`segments + 1` rungs wide, and the terminal's two flanking boundverts plus the
mirrored interior chain verts are what receive it. What the terminal does **not**
get — and this corrects an earlier framing — is a *fill face*: as §8.3.0.1 shows,
a valence-3 terminal still closes with **no** corner polygon even at `segments ≥
2`. The full chain is present; the fill is absent. (Where the terminal *would*
add a fill face is a higher-valence terminal — §8.3.0.1.)

##### 8.3.0.1 The valence-3 terminal far end at `segments ≥ 2`

A terminal endpoint is one where exactly **one** beveled edge `E` arrives, with
the rest of the disk made of unbeveled legs. Its corner is built by the
**single-beveled-edge boundary builder** — a distinct code path from the
multi-beveled-edge junction builder of §7.6, and the source of the most important
correction in this subsection: **what fill (if any) a terminal gets is decided by
how many boundverts the ring ends up with, and a valence-3 terminal ends up with
exactly two — so it gets no fill face at all, even at `segments ≥ 2`.**

This must be stated carefully because the earlier framing of this subsection was
wrong. It claimed every multi-segment terminal builds a full cutoff fill. It does
not. The accurate rule has three cases, keyed on the terminal's disk valence.

(The **junction** with a two-boundvert ring — a vertex where exactly *two* beveled
edges arrive — obeys the same "two boundverts ⇒ no fill" rule, but resolves its
two boundary arcs by a **weld** rather than by the mirror-copy this subsection
describes, because it has two profiles to reconcile instead of one. That case is
§8.3.0.3.)

**The boundvert ring at a terminal (the single-beveled-edge builder).** Number
the disk so `E` is the beveled edge and walk the disk from `E`:

- **First boundvert** — the meet of `E`'s preceding leg and `E` (the §7.6.2 solve
  against the face between them, which for a single arriving edge degenerates to a
  planar offset-in-plane, §7.5). This boundvert **owns `E`'s profile chain**
  (it is the chain's `start`).
- **Second boundvert** — the meet of `E` and `E`'s following leg. This is the
  chain's `end`.
- **One on-edge vert per *additional* leg** — for each unbeveled leg that is **not
  adjacent to `E`** (i.e. legs strictly between the two `E`-flanking legs in disk
  order), one vert slid along that leg from the terminal vertex (§7.5). This is an
  **unbeveled-leg boundvert** in §6.6.1's exact sense — a boundvert like any other,
  just one placed by a plain slide rather than by a leg-meet solve, and §6.6.1's
  donor rule (`prev_face` of its unbeveled edge) applies to it unchanged. Where this
  subsection needs to *name* it, it calls it a **leg vert**; that is a nickname for
  the fill's fan pivot, not a new element class. Its slide distance is the beveled
  edge's spec offset, **lengthened by `√2` in two cases and only those two**:

  ```text
     leg_slide_distance = offset_spec(E) · (√2  if profile_type == CUSTOM
                                                or (profile_type == SUPERELLIPSE
                                                    and profile < 0.25)
                                            else 1)
  ```

  **`offset_spec(E)` is the offset *specified* for `E`** — the per-edge width the
  caller asked for (the operator's `offset`, as modulated by any per-edge weight or
  `offset_type` conversion, §7.2). It is deliberately **not** the *reconciled* offset
  that §7.6.4's width-reconciliation pass may have settled on for `E` at a **junction**
  elsewhere along it: reconciliation can pull `E`'s offsets away from spec at one end
  and, per §7.6.4.4, that adjustment ripples as far as this terminal — but the leg
  slide still reads the **unreconciled specified** value. An implementer arriving here
  straight from §7.6.4 will instinctively reach for the reconciled number; that
  diverges. Read spec.

  **Why `√2`, geometrically.** Think of the terminal's cross-section in the profile
  plane as living inside a box: the two `E`-flanking boundverts sit one `offset` out
  along their respective rim directions, which meet at a right angle in that plane, so
  every point a profile can sweep lies inside a square of side `offset` anchored at the
  terminal vertex. The **round and flat** superellipse cross-sections (`profile ≥ 0.25`)
  bow *towards* the terminal vertex — they stay well inside that square, hugging the
  chord, so a fill pivot placed a plain `offset` out along the leg already sits outside
  everything they sweep. The **concave-notch** half of the family (`profile < 0.25`) and
  an **arbitrary custom** profile do the opposite: they can push out towards the square's
  far **corner**, and the corner is `offset·√2` from the terminal vertex, not `offset`.
  A fill pivot left at the plain `offset` would then lie *inside* the swept
  cross-section, and the fill faces hinged on it would cut through the profile surface.
  Sliding the pivot to the worst-case corner distance — `offset·√2` — puts it at or
  beyond anything those profiles can reach, so the fill can never slice into the sweep.
  The factor is a bound, not a fit: it is the box diagonal, and it is applied to the
  whole of both families rather than solved per profile.

  Read the gate exactly as written: the test on `profile` is **strict**, so the
  straight-chord value `profile = 0.25` itself (§8.6.2) does **not** trip it — the
  whole `profile ≥ 0.25` half of the superellipse family (flat chord, round arc,
  square) slides the **plain** offset, and only the concave-notch half *below*
  `0.25`, plus every **custom** profile regardless of its shape, slides `offset·√2`.
  Do not confuse this with the **offset-meet** factor `1/sin(θ/2)` that places the
  two `E`-flanking boundverts (§7.5.1) — that one is keyed on the **dihedral
  angle** (and also yields `offset·√2` at a right dihedral), never on the profile.
  Two distinct `√2`s, two distinct causes. (§8.3.0.2.1 measures the plain-offset
  arm at `profile = 0.25` against `profile = 0.5` and finds the leg vert
  byte-identical, which is what the strict `<` predicts.)

The count of boundverts is therefore `2 + (number of legs not adjacent to E)`, and
**the boundvert count is the fill's discriminant**: two ⇒ no fill, three ⇒ fan,
four or more ⇒ one whole n-gon. Since the ring always carries the two `E`-flanking
boundverts, that count is equivalently "two plus the leg verts", and it is a
function of the terminal's disk valence alone. Keep it in view; §8.3.0.2 turns it
into the fill's one discriminant (with a single profile-**type**-keyed exception at
the three-boundvert case):

| terminal valence (disk edges) | legs not adjacent to `E` (= **leg verts**) | boundverts | fill |
|---|---|---|---|
| **3** (1 beveled + 2 legs) | **0** | **2** | **none** |
| **4** (1 beveled + 3 legs) | **1** | **3** | one fill face, **fanned** from the single leg vert — *unless* a **custom** profile puts that leg vert in the profile plane, which emits it whole (§8.3.0.2) |
| **5** (1 beveled + 4 legs) | **2** | **4** | one fill face, emitted **whole** — no diagonals |
| `n ≥ 5` (1 beveled + `n−1` legs) | `n−3` | `n−1` | one fill face, emitted **whole**; never fanned |

**The valence-3 case (the cube terminal) — no fill face.** With exactly two legs,
neither is "between" the two `E`-flanking legs, so **no on-edge vert is added**;
the ring has just the **two** `E`-flanking boundverts. A two-boundvert terminal
ring is the *through-strip* / weld degenerate: there is no corner polygon to fill,
so the fill kind is **none**. Instead:

- the second (non-chain-owning) boundvert receives the beveled edge's interior
  chain verts **mirrored across in reverse** — interior sample `k` of the
  chain-owning boundvert becomes interior sample `segments − k` of the other — so
  the strip's far rung is the full `segments + 1`-wide chain, and the strip simply
  **runs through** the terminal;
- the original corner vertex is consumed and the surviving unbeveled faces absorb
  the through-strip's boundverts and chain verts along their boundary, exactly the
  single-segment "third face grows" close (§7.4) generalised to a `segments + 1`-
  wide run. No new cut face, no bottom face, no apex.

So the §7.4 "absorbed corner, grows one side" picture **does** carry into the
multi-segment cube terminal — but generalised: instead of absorbing 2 strip verts,
the surviving faces absorb the full `segments + 1` through-chain. The terminal
adds chain verts but **zero fill faces**.

**The through-chain's profile plane is snapped flat to the terminal's rim
(§8.2.2.1).** The chain verts a valence-3 (or higher) terminal contributes are
sampled with the **terminal-far-end plane override**: the profile plane is the
triangle through the terminal vertex and the chain's two endpoints, not the
default `start–mid–end` mid-plane. Because the terminal endpoints and vertex sit
in the plane of the un-beveled legs, this keeps the whole far-end cross-section
flat in that rim plane instead of bulging off along the tilted beveled edge. This
override fires for **every** terminal whose disk has three or more edges, and it
is a frequent silent divergence: skipping it leaves the far-end interior samples
lifted a fraction of `offset` off the rim (see the §8.2.2.1 worked reflex-fixture
numbers). It is independent of what fill (if any) the terminal gets — the
valence-3 through-strip and the valence-≥4 fill-face terminal both snap.

**The higher-valence terminal (valence ≥ 4) — one fill face, *not* a cutoff.**
When a third boundvert appears (an on-edge vert on a non-adjacent leg), the ring
has three or more verts and the terminal *is* given a fill — the ring walk
(chain-owning boundvert, chain interior verts, the chain's `end` boundvert, then
the on-edge leg vert(s)) closed into a polygon, regardless of `vmesh_method`. The
terminal builder does **not** route through the cutoff (or adjacency) machinery;
`CUTOFF` and `ADJ` only ever apply at a **multi-beveled-edge junction** (two or
more beveled edges meeting at the vertex, §7.6 / §8.3).

Whether that closed ring is then **cut into a fan of triangles** or **emitted
whole as a single n-gon** is decided by the **boundvert count** in the table
above:

- **three boundverts (valence 4 — exactly one leg vert)** — the ring is fanned
  from that leg vert. *Exception:* under the **custom** profile type, if the leg
  vert happens to lie in the profile plane, the ring is emitted whole instead
  (§8.3.0.2).
- **four or more boundverts (valence ≥ 5 — two or more leg verts)** — the ring is
  emitted **whole**, with **no** interior diagonals at all, at every profile type.

The ring's **size** is *not* the discriminant, and the profile **value** is not
either; the only profile-keyed influence is the profile-**type** exception above.
Both have been mis-stated here before. **§8.3.0.2 pins the rule, and the fill, to
implementable depth** — the exact vertex set and count, the boundvert-count rule
with its counterexample and its custom-profile exception, each vert's placement
recipe, the winding, and the surrounding re-stitch — with worked oracle numbers;
the paragraph here is only the shape.

**Consequence for the cube-corner CUTOFF scaffold.** Only the junction vertex
`v0` (three beveled edges meeting) is a cutoff fill: it alone builds the
§8.3.2 cut faces + bottom face/apex. Each of the three terminal far ends `v1`,
`v3`, `v4` is a **valence-3 terminal with one beveled edge** — boundvert count 2,
fill **none**: their beveled edges' strips run through with the chain mirrored,
the surviving cube faces absorbing the run. So the scaffold's geometry is **one**
cutoff corner plus **three** through-strip terminals, *not* four cutoff corners.
An implementation that tries to build a cutoff (or any) fill at the terminals will
over-produce faces and fail the strict A/B; the terminals must be closed by the
through-strip / absorb path. This is the single most consequential correction to
the prior framing of this subsection.

##### 8.3.0.2 The valence-≥4 terminal fill, pinned (the poly-fill builder: when to fan, when not to)

§8.3.0.1 established *that* a valence-≥4 terminal gets one fill face and not a
cutoff. This subsection pins the fill to the depth an implementer needs, because
there are **three** traps, and they are independent:

1. **The vertex-count trap.** The "one fill face" framing invites building a
   **single triangle** (three verts) when the real ring carries the beveled edge's
   whole `segments + 1`-wide through-chain plus the leg vert(s). Minting too few
   verts here is exactly the failure a stubbed terminal close produces — the ring
   is under-built and the strict A/B diverges by the missing chain samples.
2. **The fan trap.** Having built the right ring, it is tempting to *always* fan
   it into triangles. BMesh does not. **It fans the ring only when the ring has
   exactly three boundverts** (i.e. exactly one leg vert) — and, under the
   **custom** profile type, not even always then. With four or more boundverts it
   emits the ring **whole** — a single n-gon, no diagonals. An implementation that
   fans unconditionally produces the right verts at the right positions and still
   fails the A/B, purely on face count and face size. This is a real, measured
   divergence, and it is what the "The fill's interior edges" rule below exists to
   prevent.
3. **The ring-order trap.** The ring listing is the emitted face's loop order, so
   the *direction* the legs are enumerated in decides whether the face is a simple
   polygon or a **bow-tie**, and the *sense* of the walk decides whether its normal
   points out of the solid or into it. Both are free parameters until pinned, and
   nothing about "one fill face" pins them. "The leg-numbering convention" and "The
   winding" below do.

**What the terminal builder emits (the vertex set).** At a terminal of disk
valence `n` (one beveled edge `E`, `n − 1` un-beveled legs), the fill **ring** is
walked as (this is the ring whether or not it is later fanned — see the
boundvert-count rule below):

```text
   [ chain rung 0, chain rung 1, …, chain rung segments,   // the E through-chain
     leg vert for non-adjacent leg 1, …, leg vert for non-adjacent leg (n−3) ]
```

- **The `segments + 1` through-chain rungs.** These are the *far ends* of `E`'s
  longitudinal profile chains — the same chain [P]/[S] place along `E`, sampled at
  the terminal end. Rung `0` is the chain-owning boundvert (`start`), rung
  `segments` is the other flanking boundvert (`end`), and rungs `1 … segments − 1`
  are the interior profile samples. Their placement is **not** new machinery:
  - `start` and `end` are the two `E`-flanking boundverts, placed by the terminal
    leg-meet (§7.5.1) against `E`'s two disk-adjacent legs. At a **planar**
    terminal they land exactly on those two legs' lines.
  - each interior rung is the profile-cell sample of §8.2.2.1, taken **in the
    terminal-far-end profile plane** (the §8.2.2.1 `v_term`-anchored plane snap,
    which fires for every terminal whose disk has ≥ 3 edges). It is the "peak"
    that bulges outward from the `start–end` chord, flat in the rim plane.
- **One leg vert per non-adjacent leg.** For each un-beveled leg **not** adjacent
  to `E` in disk order (there are `n − 3` of them), one boundvert slid along that
  leg from the terminal vertex (§7.5), numbered per the convention below. The slide
  distance is the beveled edge's spec offset — **plain** for the superellipse family
  at `profile ≥ 0.25`, and `offset·√2` for the **custom** profile type or for
  superellipse `profile < 0.25` (strictly below), per §8.3.0.1's `leg_slide_distance`
  rule. So it is constant across the whole `profile ≥ 0.25` band — the flat straight
  chord (`0.25`) and the round arc (`0.5`) put the leg vert at the *identical* point,
  which is what the flat-profile oracle below measures.

So the fill ring has `(segments + 1) + (n − 3)` boundary verts. The original
terminal vertex is **consumed** (removed): the leg verts sit on the legs where it
used to be, and the surrounding faces re-stitch onto the ring. The **net** vertex
delta a valence-`n` terminal contributes is therefore
`(segments + 1) + (n − 3) − 1` — for the workhorse **valence-4, `segments = 2`**
case that is `3 + 1 − 1 = 3` new verts (two flanking + one interior + one leg,
minus the one consumed terminal vertex): the "+3 per terminal" budget.

<a id="terminal-leg-numbering"></a>

**The leg-numbering convention (pin this before drawing anything).** The legs are
numbered **in ring order**, which is the disk order continuing *past* `E`, and the
enumeration direction is not free — get it backwards and the emitted face
self-intersects. Concretely, walking the disk away from `E` in the ring's traversal
sense:

```text
   disk order:  … , leg_(n−3) , [E's preceding leg] , E , [E's following leg] , leg_1 , leg_2 , …

   ring order:  start (= meet of preceding leg and E)
                chain interiors 1 … segments−1
                end   (= meet of E and following leg)
                leg_1 , leg_2 , … , leg_(n−3)
                → back to start
```

So **`leg_1` is the vert on the non-adjacent leg nearest `end`** (the first leg met
after `E`'s following leg) and **`leg_(n−3)` is the one nearest `start`** (the last
leg before `E`'s preceding leg). `leg_1` is a ring-neighbour of `end`; `leg_(n−3)` is
a ring-neighbour of `start`. The two `E`-flanking legs never receive a leg vert —
their contribution is `start` and `end` themselves. Number them the other way round
while emitting the face in the listed order and the result is a **self-intersecting
bow-tie n-gon**: right verts, right face count, silently wrong face.

<a id="terminal-fill-winding"></a>

**The winding.** The ring listing above **is** the emitted face's loop order — the
fill face is created from that vertex sequence directly, with no reversal and no
normal recalculation — so the ring's traversal sense *is* the fill's orientation, and
it must be right. The traversal sense is the disk walk that runs
**counter-clockwise around the terminal vertex as seen from outside the solid** (i.e.
from the side the surrounding faces' normals point). Equivalently, and this is the
checkable form: **the fill is wound so its normal points outward, agreeing with the
faces it replaces** — every edge the fill shares with an arriving strip face, or with
a surviving face that absorbed a leg vert, is traversed by the two in *opposite*
directions, the ordinary manifold-consistent winding. An implementation that walks the
disk the other way emits an inward-facing fill: same verts, same face count, inverted
normal. The fan triangles, when the ring is fanned, **inherit** this orientation: the
fill is built as one polygon *first* and only then cut by face splits, and a face
split hands both halves the parent's traversal direction (the diagonal is walked one
way in one half and the other way in the other; see `BM_face_split` in
[BMESH_API.md](../BMESH_API.md)) — so no separate rule is needed for them.

**The fill's interior edges — the boundvert-count rule.** The ring above is closed
and filled. Whether it is **fanned into triangles** or **emitted whole as one
n-gon** is decided by a single integer, and this is the rule to get right:

> **Count the ring's boundverts** — *not* its verts. The ring's boundverts are the
> two `E`-flanking ones (`start`, `end`) plus one per non-adjacent leg (the **leg
> verts**); the through-chain's interior rungs are *not* boundverts and never count.
>
> - **Two ⇒ no fill at all** — the valence-3 through-strip of §8.3.0.1.
> - **Three ⇒ fan the ring** from its one leg vert. **Exception (custom profile
>   only):** under `profile_type = CUSTOM` (§8.6.3), if that leg vert lies — within
>   tolerance — **in the beveled edge's profile plane**, the ring is emitted **whole**
>   instead. See "the custom-profile un-fan" below.
> - **Four or more ⇒ emit the ring whole** as a single n-gon, with no interior
>   diagonals whatsoever, under **every** profile type.

**Boundvert, not a new element class.** "Leg vert" is just this guide's name for the
**fan pivot** — the boundvert that a non-adjacent leg contributes. It is a boundvert
in the settled sense of §6.6.1 (and the donor / material rules of §6.6.1 apply to it
unchanged); it is *not* a separate element class, and it is *not* a through-chain
rung. The two `E`-flanking boundverts (`start`, `end`) are boundverts too, born of the
§7.5.1 leg-meet — they simply are not *leg* verts. The interior chain rungs (the
peaks) are neither.

**How you count.** The boundvert count is a function of the terminal's **disk valence
alone**, and is *independent of `segments`*:

```text
    boundverts(n) = n − 1         # n = disk valence of the terminal vertex
    leg_verts(n)  = n − 3         # = boundverts(n) − 2, the two E-flanking ones
```

so valence 3 → 2 boundverts (0 leg verts), valence 4 → 3 (1), valence 5 → 4 (2),
valence 6 → 5 (3). Whereas the ring's **size** — its vertex count — mixes in
`segments`:

```text
    ring_size(n, segments) = (segments + 1) + (n − 3)
```

The two quantities are different functions, and only the first one drives the fill.

**What `n` counts (and what it does not).** `n` is the **face-bearing** disk valence
of §7.2.1 — the number of incident edges carrying **at least one face**. A
mesh-**boundary** (radial-1) leg counts, exactly like an interior one. A **wire**
(radial-0) spoke does **not** count: it is not in the disk, it is not a leg, and it
contributes **nothing** to `boundverts(n)`, `leg_verts(n)`, or `ring_size` (§8.3.0.4).
A terminal whose disk carries three faced legs and one wire is a **valence-4**
terminal for every formula in this subsection — three boundverts, one leg vert, a
fanned fill — not a valence-5 one.

**Boundary terminals use these same formulas.** Nothing above assumes the terminal's
fan is closed. A terminal on the mesh boundary — an **open fan**, whose disk order
closes up across one faceless gap — takes `boundverts(n) = n − 1` and the same
2 / 3 / ≥4 fill discriminant, with no special case anywhere. §8.3.0.2.2 states this
explicitly and says what the gap does to the fill's boundary.

**The fan case — three boundverts (valence 4, one leg vert, any `segments`).** The
ring is `[start, interior_1, …, interior_(segments−1), end, leg]` and it is
triangulated as a fan **from the leg vert** — never from a chain rung. The triangles
are the run
`(leg, start, interior_1), (leg, interior_1, interior_2), …, (leg, interior_(segments−1), end)`
— that is `ring_size − 2 = segments` triangles, and every diagonal emanates from
`leg`. (The pivot is the ring's **last** vert, which by the numbering convention
above is `leg_(n−3)` — here the only leg vert, the one ring-adjacent to `start`. That
is why the run starts at the triangle `(leg, start, interior_1)`.) At `segments = 1`
the run **degenerates**: the ring is already the triangle `[start, end, leg]`, there
are no interior rungs to name, no diagonal is drawn, and the fill is that single
triangle — consistent with `fill_faces(4, 1) = 1` below. At `segments = 2` the ring
is the 4-gon `[start, peak, end, leg]`, split by the single diagonal `leg–peak` into
exactly **two** triangles `(start, peak, leg)` and `(peak, end, leg)`:

```text
   valence 4, segments = 2 — ONE leg vert ⇒ FAN from it

            peak                          peak
           /    \                        /  |  \
      start      end     ==>        start   |   end
           \    /                        \  |  /
            leg                            leg
                                    diagonals: leg–peak
                                    faces: 2 triangles

   ring: start → peak → end → leg → (back to start);  fan pivot = leg (the
   ring's last vert), so the diagonals run leg–peak.
```

**The whole-n-gon case — four or more boundverts (valence ≥ 5, two or more leg
verts, any `segments`).** The ring is `[start, interior_1, …, end, leg_1, …,
leg_(n−3)]` and it is emitted **as one face**. No centre is chosen, no diagonal is
drawn, no triangle is produced. A valence-5 terminal at `segments = 1` has the 4-vert
ring `[start, end, leg_1, leg_2]` and yields **one quad**; a valence-6 terminal at
`segments = 1` has the 5-vert ring `[start, end, leg_1, leg_2, leg_3]` and yields
**one pentagon**. Both diagrams below are drawn **in ring order** — so, per the
numbering convention, `leg_1` sits next to **`end`** and the last leg vert
(`leg_2` / `leg_3`) sits next to **`start`**. The diagrams fix *adjacency*, not the
viewing side; for the face's orientation see "The winding" above:

```text
   valence 5, segments = 1 — FOUR boundverts (2 leg verts) ⇒ NO FAN, emit whole

      start ────────── end               start ────────── end
        │                │                 │                │
        │                │      ==>        │   one quad     │
        │                │                 │  (no diagonal) │
      leg_2 ────────── leg_1             leg_2 ────────── leg_1

   ring: start → end → leg_1 → leg_2 → (back to start)

   (An erroneous fan would pivot on the ring's last vert — leg_2, the one next to
    start — and add the diagonal leg_2–end, splitting this into two triangles.
    BMesh does NOT do that at four boundverts. The face stays a quad.)


   valence 6, segments = 1 — FIVE boundverts (3 leg verts) ⇒ NO FAN, emit whole

              start ─── end                     start ─── end
             /             \                   /             \
         leg_3              leg_1    ==>   leg_3  pentagon   leg_1
             \             /                   \             /
              \─ leg_2 ──/                      \─ leg_2 ──/

   ring: start → end → leg_1 → leg_2 → leg_3 → (back to start)
                                            faces: 1 (no diagonals)
```

Emitting the face in the *listed* order while numbering the legs the other way round
(putting `leg_1` next to `start`) produces a **self-intersecting, bow-tie n-gon** —
the same verts, the same face count, and a silently wrong face. Pin the numbering
convention above before you emit.

**Ring SIZE is not the discriminant — the counterexample that settles it.** It is
tempting to reach for "small rings get fanned, big ones don't", or for a rule keyed
on the ring's vertex count. Both are wrong, and one fixture refutes them outright:

| terminal | `segments` | boundverts | leg verts | ring | ring size | BMesh emits |
|---|---|---|---|---|---|---|
| **valence 4** | **2** | **3** | **1** | `[start, peak, end, leg]` | **4** | **2 triangles** (fanned from `leg`) |
| **valence 5** | **1** | **4** | **2** | `[start, end, leg_1, leg_2]` | **4** | **1 quad** (whole, no diagonal) |

Both rings are **4-gons**. The oracle fans the first and does not fan the second.
No rule keyed on ring size — nor on face count, nor on `segments` — can separate
those two lines. The **boundvert count** does: three in the first row (one leg
vert), four in the second (two). (Both rows are **superellipse**-profile rows. The
first row is the one the profile *type* can flip — under a custom profile it may
un-fan, per the exception below; the second cannot, because ≥ 4 boundverts are
emitted whole under every profile type.)

<a id="custom-profile-unfan"></a>

**The one profile-keyed exception — the custom-profile un-fan.** The profile *value*
is not a discriminant: within a fixed valence and `segments`, sweeping `profile`
across the superellipse family (§8.6.2) never changes the fill's face structure —
the flat straight chord and the round arc produce the identical face set and only
vertex *positions* differ (§8.3.0.2.1 measures this). The profile **type** (§8.6.3),
however, *is* a discriminant, at exactly one point:

> At the **three-boundvert** case (valence 4, one leg vert) **and only there**, when
> `profile_type = CUSTOM`, the builder tests whether the leg vert lies in the
> **profile plane** of `E`'s chain-owning boundvert — the plane
> (`plane_point`, `mid_plane_normal`) of §8.2.2.1, which at a terminal has already
> been re-anchored by the terminal-far-end plane snap, so it is the rim plane through
> the terminal vertex, `start` and `end`. If the leg vert lies **within tolerance** of
> that plane, the ring is emitted **whole** instead of fanned.
>
> **The tolerance is coarse, and its magnitude matters** — this predicate decides
> `segments` triangles versus a single n-gon, so guessing it wrong is a face-count
> divergence, not a rounding difference. The test compares the leg vert's **squared**
> distance to the plane against the **un-squared** coarse geometric epsilon
> `1e-4` — i.e. `dist_to_plane² < 1e-4`. Note the mismatch and **keep it**: because the
> left side is squared and the right side is not, the effective *linear* tolerance is
> the epsilon's square root, a very loose **`1e-2`** in model units. That is the
> behaviour to reproduce. Do **not** "fix" it into a squared-vs-squared comparison, and
> do **not** substitute the fine epsilon (`1e-6`) used elsewhere for exactness checks:
> either change tightens the predicate by orders of magnitude and un-fans rings the
> oracle fans (or fans rings it emits whole).

The reason is geometric, not bookkeeping: a custom profile can dip inside the
straight chord, and a fan diagonal drawn from a leg vert that already lies *in* the
profile plane would then **overhang** the cross-section — a visible spike. Emitting
the ring whole avoids the overhang. Note what the test is *not*: it is not keyed on
the profile being flat, and it never fires for the superellipse family however flat
the `profile` value makes the cross-section. Four-or-more-boundvert rings are emitted
whole anyway, so the exception has nothing to do there; the two-boundvert case has no
fill.

(An earlier revision of this subsection claimed *no* profile-keyed un-fan existed at
all, on the strength of an oracle run at superellipse `profile = 0.25` — which cannot
reach this branch, since it is keyed on the profile **type**. That retraction was
itself wrong and is withdrawn: the un-fan is real, it is the clause above, and
§8.3.0.2.1's flat-profile oracle simply does not exercise it.)

**Face count, in one line.**

```text
    fill_faces(n, segments) = 0                 if n == 3          # no fill (2 boundverts)
                            = segments          if n == 4          # fan: ring_size − 2
                                                                   #   (= 1 at segments == 1)
                            = 1                 if n >= 5          # whole n-gon

    # exception: at n == 4 with profile_type == CUSTOM and the leg vert in the
    # profile plane, the fill is 1 whole n-gon, not `segments` triangles.
```

A terminal-close implementation whose face count disagrees with that table places
every vertex correctly and still fails the strict A/B, on face count and face size
alone.

**Vmesh-independence — pinned by oracle (the terminal peak does *not* depend on
`vmesh_method`).** The terminal builder never routes through the cutoff (§8.3) or
adjacency-grid (§8.5) machinery; those apply **only** at a multi-beveled-edge
junction. This is directly observable on the hexagonal-bipyramid apex (see below):
beveling all six top-apex spokes at `offset = 0.25`, `segments = 2`, the six rim
**terminal fills come out vert-for-vert identical under `CUTOFF` and `ADJ`** (they
are valence-4 terminals, so here the fill *is* a fan) — every
flank, peak, and leg vert around each rim vertex lands at the same position on both
paths. (The apex **junction** fill, by contrast, genuinely differs between the two
methods: `CUTOFF` mints an extra ring of apex-region interior verts that `ADJ` never
builds, so the *whole-mesh* counts diverge — `ADJ` yields `38 V / 78 E / 42 F`,
`CUTOFF` yields `43 V / 84 E / 43 F`. The two methods coincide on the terminals, not
on the junction — see the diagnostic below.) In particular **the interior peak of
each terminal fill is at one single position regardless of `vmesh_method`**: for
`P = (1, 0, 0)` that position is `(0.921721, 0, 0)`, flat in the rim plane
(`z = 0`), under both `CUTOFF` and `ADJ`.

A note on scope: the two methods coincide **only on the terminal fills**, not on the
apex junction. Even at this fully-surrounded valence-6 apex the cutoff fill builds a
different interior than the adjacency grid (the extra apex-region ring counted
above), exactly as it does at the open cube corner of §8.3.5 — do **not** expect
`CUTOFF` and `ADJ` to agree on a *junction* fill. What is universal, and what this
subsection pins, is narrower: **the terminal fill is method-independent** — both its
face structure (which is decided by the boundvert count and the profile *type*, never
by `vmesh_method`) and its vert placements. An implementation must gate the terminal
**fill builder** on "terminal (one beveled edge)", never on `vmesh_method`, must
decide fan-vs-whole by the boundvert-count rule alone, and must place the terminal
peak identically on both paths.

**Terminal peak vs. CUTOFF junction ring (a diagnostic for implementers).** Because
the terminal peak is method-independent, there is exactly one correct terminal peak
— `(0.921721, 0, 0)`, in the rim plane — and a `CUTOFF` code path that computes a
*different* terminal peak than its `ADJ` path is buggy. Keep that peak distinct from
the `CUTOFF` **junction** interior verts, which legitimately differ from `ADJ`: on
this apex the cutoff fill mints an apex-region ring at `r ≈ 0.39609`, `z ≈ 0.40761`
(six verts, one per sector) that the adjacency grid never builds. Those are
junction-fill verts lifted toward the apex; their non-zero `z` is expected and is
*not* a terminal peak. A prior un-ignore attempt of the `CUTOFF` arm diverged from
the oracle precisely in that cutoff junction ring (an under-placed `xy`-radius and
`z` height on those apex-region verts), **not** in the terminal peak — so do not
mistake a junction-fill divergence for a terminal-peak bug, and vice versa. The two
loci must not be conflated: the terminal peak is a through-chain profile sample
(§8.2.2.1) placed in the rim plane (`z = 0`), owning no cutoff height, cutoff scale
factor, or down-direction; the apex-region ring is the ordinary cutoff-interior fill
(§8.3.3), which is defined *only* for the junction. The exact placement of that
`r ≈ 0.39609`, `z ≈ 0.40761` ring — and the specific `1/sin θ` over-push that a
normalise-the-down-direction implementation produces (yielding the `xy ×0.9137`,
`z ×0.9273` under-placement seen in the diverging arm) — is derived vert-by-vert in
§8.3.3.1. An implementation must place the
terminal peak identically on both `CUTOFF` and `ADJ` (as the oracle does — the fan
builder never routes a terminal through the cutoff-interior slide), and build the
cutoff junction ring only for the junction, never for a terminal fill vert.

**Worked oracle (hexagonal bipyramid, all six top-apex spokes, `offset = 0.25`,
`segments = 2`).** Each rim vertex is a valence-4 terminal: its beveled edge `E` is
the spoke to the top apex `(0, 0, 1)`; its two `E`-adjacent legs are the two rim
edges; its one non-adjacent leg is the spoke to the *bottom* apex `(0, 0, −1)`.
Take the rim vertex `P = (1, 0, 0)` (its two rim neighbours are
`(0.5, ±0.866, 0)`). BMesh mints these four verts and deletes `P`. The positions
below are **oracle-measured** (BMesh oracle) and identical under `CUTOFF` and `ADJ`;
they are the values a loopmesh terminal close is A/B-pinned against on *both* vmesh
paths. They are given as the oracle emits them (`f32`). All four are **hand-derivable
from this section's own recipes** — including the peak, which is the §8.2.2.1 45°
cell sample of the *leg-meet* flanks projected through the `v_term`-snapped plane
(it reproduces `0.921721` to full `f32`; see the peak row). This is precisely the
terminal-fan sample the method-independent `ADJ` path already computes, so an
implementer derives it the same way the `ADJ` path does — **not** by hardcoding an
oracle constant, which would not generalise to other fixtures or offsets:

| fan vert | position | recipe |
|---|---|---|
| `start` (rim-neighbour-`+` flank) | `(0.866369, +0.231455, 0)` | §7.5.1 leg-meet **meet-point** slide of `≈0.2673` from `P` along the `+` rim leg — the §7.5.1 line–line offset meet (the unbeveled `+` rim leg at offset 0 against `E`'s offset line, resolved as the closest-approach midpoint), **not** a plane–plane intersection; *longer* than the plain `0.25` offset because `E` climbs out of the rim plane at the terminal. Lands on the rim-leg line at `z = 0` |
| `peak` (interior rung 1) | `(0.921721, 0, 0)` | the §8.2.2.1 45° cell sample of the **leg-meet** flanks (via the `+z` `v_term`-snapped plane, `mid = (0.933184, 0, 0.066816)`), projected to `z = 0` — reproduces `0.92172077` to full `f32`, identical to the terminal-fan sample the `ADJ` path computes; **derive it, do not hardcode**. Bulges `+x` past the flank chord (`x = 0.866369`) by `0.055352`, flat at `z = 0`; sits `0.078279` in from `P`. **Not** a fresh oracle constant: the earlier `≈0.9268` figure is the *same* §8.2.2.1 45° cell sample taken on the retracted plain-`0.25` flanks `(0.875, ±0.216506)` — it evaluates to `0.9267767`, off by `≈5.1e-3`; it is a fossil of the retracted flank error, not a property of any simplified recipe |
| `end` (rim-neighbour-`−` flank) | `(0.866369, −0.231455, 0)` | mirror of `start` on the `−` rim leg |
| `leg` (non-adjacent leg vert) | `(0.823223, 0, −0.176777)` | `P + 0.25 ·` unit(bottom-apex spoke); exact plain-offset slide, `z < 0` |

(A note on the table's history, because these numbers have flip-flopped: an
intermediate revision "corrected" the flanks to `(0.875, ±0.216506, 0)` (a plain
`0.25` offset slide) and the peak to `(0.927807, 0, 0)`. That "correction" was
itself **wrong** — neither figure is what the oracle emits. The oracle uses the
longer §7.5.1 leg-meet slide (`≈0.2673`) for the flanks and places the peak at
`x = 0.921721`, exactly as an earlier revision had (`(0.8664, ±0.2315, 0)` /
`(0.9217, 0, 0)`) and as the oracle dump above confirms. The `leg` vert has been
correct throughout. These numbers — reproduced by this section's own §7.5.1
line–line leg-meet and §8.2.2.1 cell-sample recipes, and oracle-confirmed — are
what a loopmesh terminal close is A/B-pinned against.)

The fill is the two triangles `(start, peak, leg)` and `(peak, end, leg)` — i.e.
fanned from `leg`, diagonal `leg–peak`. It is fanned **because this terminal is
valence 4 and so has exactly three boundverts** (one of them the leg vert), per the
boundvert-count rule above, **and because the profile type is the superellipse** —
*not* because terminals are fanned in general, and *not* because the ring happens to
be a 4-gon. The same 4-gon ring arising at a valence-5 / `segments = 1` terminal is
emitted whole; and the same valence-4 ring under a *custom* profile whose leg vert
lands in the profile plane is also emitted whole (the un-fan exception above). Six rim terminals × (+3 net verts) is the
`+18`-vert budget the whole-solid bevel adds beyond the apex junction; a terminal
close that mints nothing (or only the single flank triangle) is short by exactly
this much.

**The surrounding re-stitch.** Three families of faces reconnect onto the fill's
ring verts, none of them new to this section — they are the ordinary strip/absorb
stitches of §7.4 / §8.3.0.1 applied at the fill's boundary (the ring is the same
whether or not it is fanned, so this re-stitch is common to both cases):

- **Up the beveled-edge strip.** The three through-chain rungs (`start`, `peak`,
  `end`) are the terminal ends of `E`'s three longitudinal profile chains, so the
  beveled-edge strip's far rung closes onto them, bridging to the apex-junction
  boundverts at `E`'s other end. (In the worked mesh, the two outer strip quads at
  `P`'s edge are `[apex-bv_a, end, peak, apex-bv_b]` and `[apex-bv_b, peak, start,
  apex-bv_c]`, where `apex-bv_a`, `apex-bv_b`, `apex-bv_c` are three **distinct**
  boundverts at `E`'s apex-junction end — the two quads share the middle boundvert
  `apex-bv_b` and the `peak` rung, so neither quad is degenerate.)
- **Across the non-adjacent leg.** The two faces that shared the consumed
  terminal vertex along the non-adjacent leg re-stitch onto the `leg` vert — the
  §7.4 "surviving faces absorb" close, here re-routing the two bottom-cone faces
  onto `leg` instead of the deleted rim vertex.
- **Along the two `E`-adjacent legs.** The faces flanking the two rim legs absorb
  the two flank verts (`start`, `end`) at their corner, exactly as the
  single-segment terminal grows one side (§7.4), widened here to the fill boundary.

**Generalisation.** Three axes generalise the worked case, and they do **not**
generalise the same way:

- **More `segments`, same valence 4.** The through-chain contributes `segments − 1`
  interior peaks between `start` and `end`, so the ring grows to
  `(segments + 1) + (n − 3)` verts. The **boundvert** count is still **3** (the ring's
  *size* grew, its boundvert count did not), so the ring is still **fanned from that
  leg vert**, now into `ring_size − 2 = segments` triangles (2 for the `segments = 2`
  case worked above; 1 — the bare triangle — at `segments = 1`).
- **Higher valence `n > 4`, any `segments`.** The ring gains `n − 3` leg verts (one
  per non-adjacent leg) and becomes `[start, interior…, end, leg_1, …, leg_(n−3)]`,
  with `leg_1` next to `end` and `leg_(n−3)` next to `start` (the numbering convention
  above). The boundvert count is now **≥ 4**, so the fan **switches off entirely**:
  the ring is emitted **whole**, as **one** `((segments + 1) + (n − 3))`-gon, with no
  diagonals. Do not carry the valence-4 fan across this boundary — extending
  "fanned from a leg vert" to `n > 4` is precisely the measured divergence this
  subsection exists to prevent: at valence 5 it turns the oracle's single quad into
  two triangles, and at valence 6 its single pentagon into three.
- **Custom profile, same valence 4.** The one axis on which the *face structure*
  moves with the profile: under `profile_type = CUSTOM`, a leg vert that lands in the
  profile plane un-fans the ring into a single n-gon (the exception above). The
  superellipse family never does this at any `profile` value; and the leg vert itself
  also slides `offset·√2` rather than the plain offset under a custom profile
  (§8.3.0.1), so both its *position* and the fill's *face structure* differ from the
  worked case.

The `+3`-net-per-terminal vertex figure is unaffected by any of this (it is a
*vertex* budget, and the fill's diagonals mint no verts): it remains the valence-4 /
`segments = 2` instance of `(segments + 1) + (n − 3) − 1`.

##### 8.3.0.2.1 The flat/straight profile terminal — pinned by oracle

The default round profile (`profile = 0.5`) is the workhorse pinned above; the
flat straight-chord profile (`profile = 0.25`, the straight-chord / flat-chamfer
profile with exponent `r = 1` described in §8.6.2) drives the *same* terminal fan.
This subsection pins the flat terminal to oracle depth.

> **Read this subsection at its exact scope, which is narrow.** Every number below
> comes from **one** arm: superellipse profile type, `profile = 0.25`, valence-4
> terminals. That arm sits **exactly on the boundary** of the two profile-keyed
> branches this operator has, and falls on the *plain* side of both:
>
> - the leg-vert `√2` slide fires at superellipse `profile` **strictly below**
>   `0.25` (or for any custom profile) — so at `0.25` it does **not** fire, and the
>   leg vert here is the plain-offset one (§8.3.0.1);
> - the un-fan fires only for the **custom** profile type — so no superellipse run,
>   at any `profile` value, can reach it (§8.3.0.2).
>
> This arm therefore *measures* both plain behaviours correctly and **generalises to
> neither branch**. An earlier revision read these same numbers as proof that no `√2`
> leg slide and no profile-keyed un-fan exist anywhere in bevel; both of those
> retractions were wrong and are themselves withdrawn — see the two "what this does
> **not** show" notes below. What the arm genuinely establishes is that the profile
> **value**, swept within the `profile ≥ 0.25` superellipse band, moves vertex
> *positions* only and never the fill's face structure.

**Setup.** All numbers below are dumped from `bms_bevel` on
`Fixture::hexagonal_bipyramid` (top apex at `(0, 0, 1)`, rim vertex `P = (1, 0, 0)`
with rim neighbours `(0.5, ±0.866, 0)`, bottom apex at `(0, 0, −1)`), beveling all
six top-apex spokes at `offset = 0.25`, `segments = 2`, `vmesh_method = ADJ`, and
`profile = 0.25`. Each rim vertex is a **valence-4 terminal** exactly as in the
round worked example: beveled edge `E` is the top-apex spoke, its two `E`-adjacent
legs are the rim edges, and its one non-adjacent leg is the bottom-apex spoke.

**The flat terminal fan (`P = (1, 0, 0)`), oracle-measured.** The `f32` positions
BMesh emits, compared side-by-side with the round profile from the table above:

| fan vert | round (`0.5`) | flat (`0.25`) | how the flat value is derived |
|---|---|---|---|
| `start` (rim-`+` flank) | `(0.866369, +0.231455, 0)` | `(0.866369, +0.231455, 0)` | **identical** — the §7.5.1 leg-meet slide is a boundvert-geometry solve against the two arriving edges; it owns no profile term |
| `end` (rim-`−` flank) | `(0.866369, −0.231455, 0)` | `(0.866369, −0.231455, 0)` | **identical** — mirror of `start` |
| `leg` (non-adjacent leg vert) | `(0.823223, 0, −0.176777)` | `(0.823223, 0, −0.176777)` | **identical** — `P + 0.25 · unit(bottom-apex spoke)`; the **plain** offset, because `profile = 0.25` is *not* strictly below `0.25` and the type is superellipse — both `√2` gates (§8.3.0.1) miss by a hair |
| `peak` (interior rung 1) | `(0.921721, 0, 0)` | `(0.866369, 0, 0)` | the §8.6.2 straight-chord profile's interior sample at profile-param `1/2` is the **exact midpoint of the chord** `start–end`; `(½)(0.866369 + 0.866369, 0.231455 − 0.231455, 0) = (0.866369, 0, 0)` |

Read the table's own derivations:

- **The leg vert does not move between `profile = 0.25` and `profile = 0.5`.** It is
  byte-identical between round and flat (`(0.823223, 0, −0.176777)` on both). `P +
  0.25 · unit((0, 0, −1) − (1, 0, 0))`: `unit((0,0,−1) − (1,0,0)) = unit(−1, 0, −1) =
  (−0.707107, 0, −0.707107)`; `P + 0.25·(−0.707107, 0, −0.707107) = (0.823223, 0,
  −0.176777)`. That is the **plain `0.25` slide**, exactly as §8.3.0.1's
  `leg_slide_distance` predicts for the superellipse family at `profile ≥ 0.25`.

  **What this does *not* show — the `√2` slide is real.** It is *not* evidence that
  no profile-keyed leg slide exists. The gate is `profile < 0.25` **strictly**, and
  this arm sits precisely *on* `0.25`; run the same fixture at `profile = 0.2`, or at
  `profile_type = CUSTOM`, and the leg vert slides `offset·√2 ≈ 0.353553` instead.
  (Applying §8.3.0.1's rule to this fixture — a derivation from the rule, not an
  oracle dump — that puts the leg vert at
  `P + 0.353553 · (−0.707107, 0, −0.707107) = (0.75, 0, −0.25)`. Mind which number you
  pin: the displacement **along the leg** is the difference of the two slide distances,
  `offset·(√2 − 1) = 0.25 · 0.414214 = 0.103553` ≈ **`0.1036`** further along the spoke
  than the `profile ≥ 0.25` position above; that resolves to **`0.0732`** in *each* of
  `x` and `z` separately, since the spoke direction is `(−0.707107, 0, −0.707107)`
  — `0.823223 → 0.75` and `−0.176777 → −0.25`. The per-axis `0.0732` is not the
  along-leg distance.) The
  earlier "no such profile-keyed leg slide exists — category error" retraction was
  itself the error, and is withdrawn. Note that the terminal now hosts **two**
  distinct `√2`s and they must not be conflated: this profile-keyed **leg** slide
  (keyed on profile type / `profile < 0.25`), and the §7.5.1 offset-meet factor
  `offset/sin(θ/2)` that places the two `E`-flanking **boundverts** (keyed on the
  **dihedral angle**, `offset·√2` at a right dihedral, never on the profile). The
  straight-chord *spacing* the flat profile uses is a third thing again, and is
  **linear**: interior sample `k` of a `segments`-chain sits at param `k/segments`,
  the plain chord subdivision.
- **The flat profile still fans into two triangles.** The oracle emits the same two
  terminal faces as the round profile — `(start, peak, leg)` and `(peak, end, leg)`,
  fanned from `leg` on the diagonal `leg–peak` — and keeps `peak` as a **distinct
  vertex**. This holds *even though* the flat `peak = (0.866369, 0, 0)` is
  **collinear with** `start` and `end` (all three share `x = 0.866369`, `z = 0`,
  differing only in `y`): the flat peak sits exactly on the segment `start–end`.
  Geometrically the 4-gon `[start, peak, end, leg]` is a triangle `[start, end, leg]`
  with `peak` subdividing the `start–end` edge — but BMesh does **not** collapse it.
  `peak` is a **through-chain rung**: it is the far end of `E`'s middle longitudinal
  profile chain, and the two beveled-edge strip quads at `P` (`[apex-bv, start,
  peak]`/`[apex-bv, peak, end]`-family, §8.3.0.2 re-stitch) bind to it. Dropping
  `peak` would orphan those strip faces. So **the profile *value* is structurally
  inert**: within the superellipse family only the `peak`'s *position* moves (bulged
  out to `x = 0.921721` for the arc, retracted to the chord midpoint `x = 0.866369`
  for the flat chord), and the face set is untouched.

  **What this does *not* show — the profile-keyed un-fan is real.** It is *not*
  evidence that the fill's face structure is profile-invariant in general. The un-fan
  is keyed on the profile **type**, not its value: it fires only under
  `profile_type = CUSTOM`, which this superellipse arm cannot reach at *any* `profile`
  value. Run the same valence-4 terminal with a custom profile whose leg vert lands in
  the profile plane and BMesh emits the ring **whole** — one 4-gon, no `leg–peak`
  diagonal (§8.3.0.2, "the custom-profile un-fan"). The earlier blanket "the un-fan
  claim is refuted" retraction is withdrawn: what this arm refutes is only the
  *value*-keyed version of the claim.

  **Read the fan result at its true scope.** It also does **not** say terminals are
  always fanned. This fixture's terminals are **valence 4** — three boundverts, one
  leg vert — so they fall in the fan case of §8.3.0.2's boundvert-count rule under
  both profiles. Change the valence and the fill un-fans regardless of profile: a
  valence-≥5 terminal has ≥ 4 boundverts and its ring is emitted whole, at every
  profile type, every profile value and every `segments`. So there are **two** genuine
  un-fan routes in this operator — the boundvert count (≥ 4 boundverts), and the
  custom-profile coplanarity exception at exactly 3 boundverts — and neither is keyed
  on the profile *value*.

**Method-independence carries to the flat terminal (item 4).** Just as for the
round profile, the flat terminal fan is **identical under `CUTOFF` and `ADJ`** —
`start`, `end`, `leg`, and `peak` land at the same four positions on both paths
(oracle-confirmed: the `FLAT-CUTOFF` dump reproduces `(0.866369, ±0.231455, 0)`,
`(0.823223, 0, −0.176777)`, `(0.866369, 0, 0)` for the `+x` terminal). The
terminal builder gates on "one beveled edge arrives", never on `vmesh_method`, for
every profile. What `CUTOFF` vs `ADJ` *do* change at the flat profile is the
**apex junction** fill (the next paragraph), exactly as they do at the round
profile — the junction, never the terminal.

**Where the flat-profile whole-solid A/B actually diverges — the ADJ junction
centre, NOT the terminal.** This is the load-bearing correction for anyone trying
to un-ignore the flat-profile apex test. Running the whole-solid flat bevel, the
oracle emits **38 V / 42 F** and a stubbed loopmesh emits **37 V / 36 F** — one
fewer vert and **six** fewer faces. Diffing the two canonical vertex sets, the
single genuinely-missing vertex is **`(0, 0, 0.465478)`** — the **valence-6 apex
junction's ADJ vertex-mesh centre vert**, together with the six vmesh quads that
fan around it. It is **not** a terminal-fan vert: every terminal `start`/`peak`/
`end`/`leg` matches between the two backends (the terminal is already correct). The
divergence is entirely in the §8.5 adjacency-grid fill of the fully-surrounded
apex, under the flat profile:

- **Round apex centre** (passes today): `(0, 0, 0.703618)` (post-relaxation
  fullness bulge, see §8.5.5.5) — bulged *up* off the boundvert ring plane
  (`z = 0.465478`) by `0.238140`.
- **Flat apex centre** (the gap): `(0, 0, 0.465478)` — the round centre with the
  bulge removed, pinned flat **in the boundvert ring plane** (same `z` as the six
  apex boundverts `(0, ±0.462910, 0.465478)` etc.). By the apex's 6-fold symmetry
  its `xy` is the ring centroid `(0, 0)`.

The full flat apex cap is a planar hexagonal ADJ grid at `z = 0.465478`:

- 6 **outer boundverts** (the [P] ring), radius `0.462910`, already placed by the
  edge strips;
- 6 **sector-midpoint verts** (the [S] interior samples), each the **flat
  chord-midpoint of an adjacent boundvert pair** — e.g. midpoint of `(0, 0.462910,
  0.465478)` and `(−0.400892, 0.231455, 0.465478)` is `(−0.200446, 0.347183,
  0.465478)`, matching the oracle rung; radius `0.400892`;
- 1 **centre vert** `(0, 0, 0.465478)`;
- 6 **vmesh quads**, one per outer boundvert `B`: `[B, midpoint_(left of B),
  centre, midpoint_(right of B)]`, wound so each shares its rung edges with the
  neighbouring quad and the arriving strips.

A stub that skips this centre (treating the flat cap as "already planar, no
interior needed") leaves an **open hexagonal hole** bounded by the six
sector-midpoints — the `−1 V / −6 F` deficit above. **This is a §8.5 adjacency-grid
concern** (the flat-profile handling of the fullness-seeded centre point of
§8.5.5.5(b) — the centre is retained and pinned to the ring plane, not suppressed),
**not** a terminal-fan concern. An implementer un-ignoring the flat-profile apex
test must build the flat ADJ centre + cap; the terminal fan needs no change beyond
what the round profile already exercises. See §8.5.5.5 for the adjacency-grid
centre placement this flat case specialises.

##### 8.3.0.2.2 The boundary (open-fan) terminal — same ring, same fill, no special case

§8.3.0.2 pinned the terminal fill on a terminal whose fan is **closed** (the vertex
is surrounded by faces). This subsection states the **boundary** terminal — a
terminal vertex sitting on the mesh boundary, so that its disk is an **open fan**
(§6.2): the faces around it form one chain, and going the whole way round the disk
order takes exactly one step across a **gap** with no face in it.

The rule is a non-event, and that is the point — it is stated here because it was
previously only *inferable*, and an inference the reader could plausibly have made
the other way:

> **The boundary terminal is built by the very same terminal builder, with the very
> same numbers.** Its boundvert count is `n − 1` for the same face-bearing valence
> `n` of §7.2.1; its ring is `[start, interior_1 … interior_(segments−1), end,
> leg_1 … leg_(n−3)]` in the same order; and its fill is chosen by the same
> discriminant — **2 boundverts ⇒ no fill, 3 ⇒ fan from the leg vert, ≥ 4 ⇒ emit the
> ring whole**, with the same custom-profile un-fan exception at 3. There is **no**
> "don't fill an open fan" clause, no reduced ring, and no reduced boundvert count.

Three things follow, all of which an implementation must get right and none of which
are new machinery:

1. **The gap contributes no boundvert.** A boundvert is minted per *spoke* (or per
   *sector*, at a junction) — never per gap. The open fan's gap is the absence of a
   face between the fan's two end legs; both of those end legs are ordinary faced
   legs and are counted in `n` as usual. So a valence-4 boundary terminal has
   **three** boundverts and is **fanned into `segments` triangles**, exactly as an
   interior valence-4 terminal is; a valence-3 boundary terminal has **two** and gets
   **no fill**.
2. **The beveled edge `E` is never gap-adjacent.** `E` is manifold (§2.1) — two
   faces — so it has a face on *both* of its disk sides, and therefore cannot be an
   end of the face chain. The gap always falls strictly between two **legs**. At
   valence 3 those two legs are `E`'s own two flanking legs (the gap sits "behind"
   `E`); at higher valence it can fall anywhere among the legs. Either way `start`
   and `end` are placed by the ordinary §7.5.1 leg-meet against faced legs.
3. **One ring edge spans the gap, and it lands radial-1.** Whichever consecutive
   pair of ring boundverts straddles the gap, the ring edge joining them has the
   fill face on one side and *nothing* on the other — it becomes a new **mesh
   boundary edge** of the result. That is correct and expected: the fill is closing
   a corner that was itself on the boundary, so the boundary has to continue through
   it. (It is a useful post-condition to assert in-crate: at a boundary terminal with
   a fill, exactly one ring edge of the fill is radial-1.) At a valence-3
   boundary terminal there is no fill, and the sole ring edge `start–end` — the
   beveled strip's far rung — is the radial-1 one instead, carried by the strip.

```text
   BOUNDARY TERMINAL, valence 4 (open fan: three faces, one gap), segments = 1.
   Plan view, looking down on the surface at the terminal vertex `v`.
   ───────────────────────────────────────────────────────────────────────────

                        leg_a
                          |
            ( G A P )     |        f1
                          |
             leg_c -------v==================  E   (beveled, manifold)
                          |
              f3          |        f2
                          |
                        leg_b

   disk order (cyclic):   leg_a → E → leg_b → leg_c → (back to leg_a)
   faces:                 f1 = (leg_a, E)   f2 = (E, leg_b)   f3 = (leg_b, leg_c)
   the GAP is the single step  leg_c → leg_a.  Those two legs are disk-CONSECUTIVE
   — that is what a gap IS: a step of the disk cycle with no face across it. `E`
   is NOT gap-adjacent: being manifold, it has f1 on one side and f2 on the other.

   Face-bearing valence n = 4 (E + three legs; §7.2.1) ⇒ boundverts n − 1 = 3 and
   leg verts n − 3 = 1. `start` and `end` are E's two flanking strip verts, landing
   on legs `leg_a` and `leg_b` respectively (§7.5.1's leg meet); the single leg vert
   lands on `leg_c`, the only non-flanking leg. Three boundverts ⇒ FAN ⇒ exactly one
   triangle at segments = 1 — the same discriminant as a closed valence-4 terminal.

   AFTER: the ring, and what each of its three edges crosses
   ────────────────────────────────────────────────────────────────────────────
     ring cycle:   start ──▶ end ──▶ leg ──▶ (back to start)

       ring edge        crosses            on its two sides         radial
       ───────────      ────────────────   ──────────────────────   ──────
       start – end      E's two sectors    fill | E's strip quad      2
                        (the strip's far
                        rung, past E)
       end   – leg      f3                 fill | rebuilt f3          2
       leg   – start    the GAP            fill | *nothing*           1   ◀── the
                                                                          new mesh
                                                                          boundary
   Exactly one ring edge is radial-1, and it is the one spanning the gap — because
   the gap is one step of the disk cycle, and one step of the cycle is straddled by
   exactly one consecutive pair of boundverts.
```

**Why an implementation is tempted to get this wrong.** An admission gate phrased as
"the corner walk must close" (a walk that returns to its starting face) *fails* on an
open fan, and the easy remedy — decline the corner — is not what the reference does.
The corner walk is the right tool for recovering the *rotational* disk order, and on
an open fan it simply runs from one end of the face chain to the other; the disk order
is that arc, with the cyclic `next` of the last leg being the first. Build the ring
from the arc, fill by the boundvert count, and let the gap-spanning ring edge be
radial-1.

##### 8.3.0.3 The two-sector junction (`s == 2`) at `segments ≥ 2` — the welded chain, and **no fill under either method**

§8.3.0.1 established the rule for terminals: *what fill a corner gets is decided
by how many boundverts its ring ends up with*, and a two-boundvert ring gets
none. That rule is not a terminal special case — it is **the** rule, and it
applies verbatim to a **junction** whose ring has two boundverts. This subsection
pins that case, because it is the one corner in the whole multi-segment machine
where **both** `vmesh_method`s do the same thing: **nothing**.

**The dispatch, stated once and for all.** After [P] has placed the ring
(§7.6.1 / §7.6.2), the corner's fill kind is chosen by the ring's boundvert
count `n` — *not* by the number of beveled edges `s`, and *not* by
`vmesh_method`:

```text
   n == 2                     -> NO fill face. The two boundary arcs are WELDED
                                 into a single chain (this subsection). Applies to
                                 CUTOFF and ADJ alike, at every `segments`.
   n >= 3, segments == 1      -> the single flat patch n-gon (§7.6.3)
   n >= 3, segments >= 2      -> the vmesh fill: CUTOFF (§8.3.1–§8.3.4)
                                 or ADJ (§8.5), per `vmesh_method`
```

A **terminal** (`s == 1`) reaches `n == 2` when its disk is valence-3 (§8.3.0.1).
A **junction** reaches `n == 2` exactly when `s == 2` — two beveled edges arrive,
so disk-splitting yields two sectors, so [P] places two boundverts — *regardless
of the vertex's valence*: the unbeveled legs in each sector are absorbed into that
sector's single boundvert (§7.6.1 / §7.6.5) and never add a ring corner. A
valence-3 vertex with two beveled edges, a valence-4 vertex with two beveled
edges adjacent in the disk, and a valence-4 vertex with two beveled edges
*opposite* in the disk (the "cross", see the attribute note at the end) all give
`n == 2` and all take this path.

> **One thing in this subsection is *not* confined to `segments ≥ 2`.** The
> geometry below (the interior chain verts, the weld-plane override, the merge
> rule) is vacuous at `segments = 1`, where the "chain" is a single chamfer edge
> and there are no interior verts to place. The closing **attribute note**, on the
> other hand, governs the single-segment weld exactly as it governs the
> multi-segment one — see its own scope box.

> **The single exception is a miter.** The dispatch keys on the *ring count*,
> and an **inner miter** (`miter_inner != SHARP`, §8.9) inserts extra boundverts
> into a sector's ring. A two-beveled-edge junction with a firing inner miter can
> therefore end up with `n == 3` or `n == 4` and *does* get a real vmesh fill. The
> outer miter cannot do this here: outer mitering is only considered when `s >= 3`
> (§8.9), so it never lifts a two-sector ring above `n == 2`. With the default
> sharp miters, `s == 2` always means `n == 2`. And the exception cannot arise at
> all under `CUTOFF`: that fill method **forces both miter modes to `SHARP`** up
> front (§8.9.5), so under `CUTOFF` the implication `s == 2 ⇒ n == 2 ⇒` this
> subsection is **exact, with no exception**. The inner-miter escape hatch exists
> only under `ADJ`.

**Why the two-boundvert ring is degenerate.** Each boundvert `B_k` owns the
profile chain of the beveled edge that *closes* its sector — the chain is that
edge's cross-section, and it runs from `B_k` to `B_(k+1)` (§8.2.2). At a general
junction the `s` chains form a closed necklace `B_0 → B_1 → … → B_(s-1) → B_0`
bounding a genuine `s`-sided region, and the fill spans that region. At `s == 2`
there are only two boundverts, so **both** chains span the *same* boundvert pair,
in opposite directions:

```
   s = 3 (a real ring — the fill spans the enclosed region)

                   B_0
                  /   \
        chain(E_2)     chain(E_0)      chain(E_k) runs B_k → B_(k+1)
                /       \              (the chain OWNED by B_k, §8.2.2)
             B_2 ------- B_1           <- region to fill (CUTOFF or ADJ)
                chain(E_1)


   s = 2 (no region — the two chains are the SAME curve, twice)

        chain(E_a):  B_0 → w_1 → … → w_(seg-1) → B_1
        chain(E_b):  B_1 → w'_(seg-1) → … → w'_1 → B_0

        B_0 =====================================> B_1
             (the two chains lie on top of one another)
```

There is no enclosed region: a "ring" of two arcs sharing both endpoints bounds a
2-gon of zero area. So there is nothing to fill, and BMesh fills nothing.

**The weld: one chain, not two.** The degenerate 2-gon is not left as a slit
either. The two chains are **identified vertex-for-vertex, in reverse**:

```text
   chain(E_b)[t]  IS  chain(E_a)[segments − t]        for t = 0 … segments
```

— endpoints included, which they already were (`B_1` and `B_0`). So the junction
mints exactly **`segments − 1` interior verts, not `2 · (segments − 1)`**, and the
single welded chain

```text
   C = [ B_0, w_1, w_2, …, w_(segments−1), B_1 ]
```

is the **shared terminal rung of both arriving strips**. `E_a`'s strip (§8.3.0)
walks `C` from `B_0` to `B_1`; `E_b`'s strip walks the same verts from `B_1` back
to `B_0`. Every chain edge `w_t–w_(t+1)` therefore ends up on exactly two faces —
one quad from each strip — which is the manifold condition (radial count 2, §5.1).
The corner is **closed**, with no fill face and no boundary.

```
   the welded junction, segments = 2 (chain drawn horizontally, both strips
   terminating on it from OPPOSITE sides, each spanning the WHOLE chain)

                       ↑ E_a's strip continues to E_a's far end ↑
                       |             |             |
             · · · · · a_0 · · · · · a_1 · · · · · a_2 · · · ·  E_a's other-end rung
                       |    Qa_1     |    Qa_2     |
  sector-0 originals   |             |             |   sector-1 originals
     (v corner) -------B_0 ========= w_1 ========= B_1------- (v corner)
                       |    Qb_2     |    Qb_1     |
             · · · · · b_2 · · · · · b_1 · · · · · b_0 · · · ·  E_b's other-end rung
                       |             |             |
                       ↓ E_b's strip continues to E_b's far end ↓

   ===== is the ONE welded chain C = [B_0, w_1, B_1], shared by both strips.
   E_a walks it B_0 → B_1 (quads Qa_1, Qa_2); E_b walks the same verts
   B_1 → B_0 (quads Qb_1, Qb_2) — so each strip terminates on BOTH chain
   edges, two quads each, and the two strips lie on opposite sides of C.
   The ------- stubs are the re-stitched original faces arriving from each
   sector; they meet the chain AT ITS ENDPOINTS B_0 / B_1 only (see below).
   The · · · rungs are each strip's OTHER-end chain: a strip has exactly two
   rungs, one per endpoint of its edge — nothing is subdivided along the edge.
   Columns are load-bearing: a_0 / B_0 / b_2 share a column (and likewise
   a_1 / w_1 / b_1, a_2 / B_1 / b_0), because the | bars are the longitudinal
   rung edges joining them.

   Counts to check an implementation against:
     - chain edge B_0–w_1 : faces {Qa_1, Qb_2}  -> radial 2  (one quad per strip)
     - chain edge w_1–B_1 : faces {Qa_2, Qb_1}  -> radial 2  (one quad per strip)
     - w_1: 4 faces (Qa_1, Qa_2, Qb_1, Qb_2); 4 edges — the two chain edges
       plus one longitudinal rung edge into each strip (w_1–a_1, w_1–b_1).
     - the re-stitched original faces touch the chain ONLY at its endpoints
       B_0 / B_1 — no original face gains an interior chain vert.
```

**Which faces adopt what.** Nothing else absorbs the welded chain at a junction.
Each sector's original faces re-stitch their `v` corner to that sector's **single
boundvert** (`B_0` or `B_1`) exactly as at single segment (§7.6.1) — a 1-for-1
corner substitution, no chain insertion. The interior chain verts `w_t` are
therefore incident **only** to strip faces. (This is the opposite of the
*terminal* two-boundvert case, §8.3.0.1, where the surviving unbeveled face
*does* absorb the whole through-chain along its boundary, because there is only
one strip to take it.)

**Placing the welded chain — the weld-plane override.** The two edges' chains
must be identified, so they must be *sampled to the same points*. They are not,
by default: `E_a`'s cross-section is sampled in `E_a`'s own mid-plane and
projected along `E_a`, while `E_b`'s is sampled in `E_b`'s mid-plane and projected
along `E_b` (§8.2.2.1) — two different planes, two different points. The weld
resolves this with a **profile-plane override**, the exact analogue of the
terminal-far-end snap (§8.2.2.1):

```text
   weld_plane_normal = normalize( (v − B_0) × (v − B_1) )
```

i.e. **the normal** of both profiles' planes is replaced by the normal of the
single plane through the original vertex `v` and the two boundverts.

**When it runs — derive → override → mark, at the weld site.** The override is not a
pre-pass followed by a derivation. At the point the weld pair is identified during the
vmesh build, the site **first derives both welded profiles' frames from scratch,
back-to-back** (§8.2.2.1, rescue included), *then* installs the weld normal, *then*
marks both profiles as carrying custom parameters. The later blanket profile recompute
(§8.2.2.1, "The recompute…") is the catch-all for everything **un**marked and skips
these two. Deriving first is not optional: every gate below reads a field that only
exists once the frame has been derived, so an implementation that overrides before
deriving finds `projection_dir_k` still zero, trips its own all-or-nothing gate, and
silently does nothing.

Write `k ∈ {0, 1}` for the two profiles and `projection_dir_k` for profile `k`'s
projection direction, in the tri-state the just-run derivation left it in (§8.2.2.1 —
its edge direction by default, the **rescued plane's normal** if the degenerate-`mid`
rescue fired for it, **zero** if it collapsed to a chord). That the rescue runs *here*,
at the weld site, is what makes the tri-state meaningful at the moment it is tested.
Then

```text
   n_k = normalize( (v − B_k) × projection_dir_k )      // profile k's existing projection plane
```

Four things about the override's scope are easy to get wrong, and each one moves
`w_t`:

- **Only the normal is replaced.** Each profile keeps its **own plane anchor** —
  its own chain `start` (`B_0` for one profile, `B_1` for the other) — and its
  **own `projection_dir_k`**. The override never touches the anchor or the projection
  direction.
- **"No projection direction" is an all-or-nothing gate on the whole weld, not a
  per-profile skip.** A profile that collapsed to a straight chord has no projection
  direction at all (§8.2.2.1's tier-3 collapse zeroes it). If **either** profile is
  in that state — `projection_dir_0 == 0` **or** `projection_dir_1 == 0` — the override is
  **abandoned entirely**: *neither* profile is re-planed, and the merge rule below
  then does real work. Re-planing only the surviving profile in this mixed case is a
  bug — it lands a different `w_t`.
- **Two further abandonment arms, and they are not symmetric.** The override is
  *also* abandoned outright when the **weld plane itself degenerates** (`v`, `B_0`,
  `B_1` collinear, so `(v − B_0) × (v − B_1)` vanishes and there is no
  `weld_plane_normal` to install), **and** when **both** `n_0` and `n_1` degenerate
  (each `(v − B_k) × projection_dir_k` vanishing — profile `k` projects straight along
  `v − B_k`). But with **exactly one** of `n_0`/`n_1` degenerate the override
  **proceeds**, and the profile with the degenerate `n_k` **is re-planed** — a zero
  `n_k` cannot be (anti)parallel to anything, so it fails the coplanarity skip below
  and takes the new normal. The gate is: `weld_plane_normal` well-formed **and**
  (`n_0` well-formed **or** `n_1` well-formed).

  What these two arms abandon is the **re-planing, not the mark**: both profiles are
  still marked custom (only the zero-`projection_dir` arm above returns before
  marking). The frames they keep are therefore not stale leftovers — they are the
  frames the site *just* derived, one beat earlier, and the blanket recompute leaves
  them alone.
- **"Already coplanar" *is* a per-profile skip.** A profile whose existing
  projection plane already *is* the weld plane keeps its own normal; the other
  profile is still re-planed. Stated as a formula rather than as "plane vs normal":

  ```text
     skip profile k  iff  | dot( weld_plane_normal, n_k ) |  ≈  1
  ```

  (each side a unit normal, so this is the (anti)parallel test on the two **normals**
  — a plane is never "parallel to a normal".) One-re-planed/one-not is a legitimate
  outcome *of this test*, unlike the gates above.

The override is also **sticky**, on exactly the same terms as the terminal snap
(§8.2.2.1, precondition 3): **both** profiles are marked as carrying custom
parameters whenever the override is *attempted* — i.e. whenever it gets past the
zero-`projection_dir` gate — whether or not either normal actually changed, and including
a profile the coplanarity test just skipped. The blanket profile recompute
(§8.2.2.1, "The recompute, and why any override needs a mark") re-derives every
*unmarked* profile's frame from scratch, so without the mark it would overwrite the
weld plane and the two chains would stop coinciding — the weld would silently fall
back on the merge rule below to paper over the difference.

The payoff is that the two samples then **coincide** — the override is what makes
the weld well-defined rather than an averaging fudge. BMesh still merges them,
defensively:

> **The merge rule.** For each interior index `t = 1 … segments−1`, take `p_a` =
> `E_a`'s profile sample at index `t` and `p_b` = `E_b`'s profile sample at index
> `segments − t` (both post-override). Then **`w_t` is the midpoint of `p_a` and
> `p_b`** — *except* that for a **non-custom** profile in which **exactly one** of
> the two has degenerated to a straight chord (§8.2.2.1's tier-3 collapse), `w_t`
> is the **curved** one's sample instead. A custom profile always takes the
> midpoint, chord or not.

**When the exception can actually fire.** It is *not* true that `s == 2` is where
profiles collapse to chords — the degenerate-`mid` rescue is **not** gated on
`s >= 3`. Re-reading §8.2.2.1: on collinear `start`/`mid`/`end` the bulge point is
**first** re-derived from the **original vertex `v`** (tier 1, unconditional, every
beveled-edge sector at every `s` and every `segments`), and only the *second* tier
— the meet of the neighbouring beveled edges' offset lines — carries the
`s >= 3` gate. So what a two-sector junction loses is **the offset-line tier, not
the rescue**: a collinear profile here falls back to the vertex-derived `mid` and
stays **curved**. It collapses to a chord only when even *that* triangle is
degenerate (`v` itself on the `start–end` line).

The exception is therefore a genuine defensive case rather than the common path —
and note it is *linked to the gate above*: a chord-collapsed profile is exactly a
profile with no projection direction, so the very situation in which the merge
rule has to choose the curved sample is the situation in which the weld-plane
override was abandoned and the two samples were never made to coincide. The two
rules are two halves of the same fallback.

*Worked check (cube of side 2, `offset = 0.25`, `segments = 2`, default profile).*
Bevel two edges meeting at the corner `v = (1, −1, −1)`: one running in `−x`, one
running in `+y`, leaving the `+z` edge as the sector's unbeveled leg. [P] places
`B_0 = (0.75, −0.75, −1)` (the in-face meet in the sector holding both beveled
edges) and `B_1 = (1, −1, −0.75)` (the meet in the sector holding the leg, which
lands on the leg). The weld plane through `v`, `B_0`, `B_1` is `x + y = 0`.
Sampling `E_a`'s cell at the arc's 45° point and projecting along `E_a` (the `x`
axis) gives `(0.9268, −0.9268, −0.9268)`; sampling `E_b`'s cell and projecting
along `E_b` (the `y` axis) gives **the same point**. (Without the override the two
land at `(0.875, −0.9268, −0.9268)` and `(0.9268, −0.875, −0.9268)` — and their
midpoint, `(0.9009, −0.9009, −0.9268)`, is *not* the oracle's answer. The override
is load-bearing; averaging un-overridden samples is wrong.) The single welded
interior vert is `w_1 = (0.9268, −0.9268, −0.9268)`.

**The oracle numbers for that fixture** (the whole cube, both endpoints of the two
beveled edges being valence-3 terminals):

| `segments` | V | E | F | face sizes | boundary edges |
|---|---|---|---|---|---|
| 1 | 11 | 17 | 8 | 6 quads + 2 pentagons | 0 |
| 2 | 14 | 22 | 10 | 8 quads + 2 hexagons | 0 |
| 3 | 17 | 27 | 12 | 10 quads + 2 heptagons | 0 |

and — the discriminating fact — **`CUTOFF` and `ADJ` produce identical meshes
here, vertex for vertex, at every `segments`**. That identity is the cheapest
possible test of this subsection, and it is exactly what a `s == 3` junction does
*not* do (there the two methods differ: §8.5's rounded apex at `(0.894, −0.894,
−0.894)` versus §8.3's flat cut corner at `(0.75, −0.75, −0.75)`). The two
`segments = 2` hexagons are *not* at the junction: they are the two surviving
unbeveled faces at the two **terminal** far ends absorbing their through-chains
(§8.3.0.1). The junction contributes no face at all — only its three chain verts,
`B_0`, `w_1`, `B_1`.

**The two ways to get this wrong.** Both are silent under a topology+position A/B
gate that only checks winding or signed volume, so they are worth naming:

1. **Building two chains and no fill.** If the junction mints a *separate*
   interior chain per beveled edge (the natural thing to do when the chain builder
   is driven by "one chain per consecutive boundvert pair" and `s == 2` yields two
   such pairs), the two strips terminate on **different** vertex chains and the
   corner is left with a `2 × segments`-edge **hole**. A hole disturbs neither
   winding consistency nor signed volume, so only an explicit closedness check
   (every edge on exactly two faces) catches it. **A hole is never correct.**
2. **Building a fill face anyway.** Filling the degenerate 2-gon — or, worse,
   resolving a per-sector fill by the *unordered boundvert pair* (which at `s == 2`
   maps both sectors onto the same chain, emitting one sector's fill twice, mirrored,
   and the other's not at all) — produces coincident/reflected faces and conflicting
   windings on the chain edges. **No fill face is ever correct at `n == 2`**, under
   either method.

The correct construction is exactly one chain of `segments + 1` verts, zero fill
faces, and both strips bound to it.

**Attribute note — the "cross" weld.** One sub-case carries an extra rule. When
the welded junction has **valence 4** and its two beveled edges are **opposite**
each other in the disk, the two unbeveled legs are also opposite: the beveled edges
run *through* the vertex and the legs cross them. The welded chain then reads as
the continuation of the two crossing legs, and BMesh gives its edges the crossing
legs' edge attributes rather than fresh ones.

> **Scope: this rule is *not* confined to the `segments ≥ 2` subject of this
> subsection — it governs the single-segment weld identically.** At
> `segments = 1` the welded chain degenerates to **one** edge — the single chamfer
> edge joining the junction's two boundverts `B_0` and `B_1` — and that edge takes
> the donation exactly as the `segments − 1`-interior chain does at higher segment
> counts. So the donated block lands on `segments` chain edges for every
> `segments ≥ 1`, with no special case at either end of the range. (Oracle: on a
> square pyramid whose apex spokes `{0,4}` and `{2,4}` are beveled and whose two
> crossing legs carry distinct per-edge values, the donor value appears on exactly
> `segments + 1` edges — the `segments` chain edges *plus* the re-pointed donor leg
> itself — at `segments = 1, 2, 3` alike, while the non-donor leg's value stays on
> its own re-pointed leg alone.) An implementation that wires the donation into its
> multi-segment welded-chain builder only will pass every `segments ≥ 2` test and
> silently drop it at `segments = 1`; the copy belongs to the *weld*, not to the
> chain builder.

The copy is *per beveled edge*: it runs **once as each of the two beveled edges'
strips is built**, and each run donates from **that edge's own disk-predecessor
leg** — the leg immediately before it in disk order, taken in the sense §7.6.2
fixes (each forward face entered through its winding-outgoing edge at `v`; get the
sense backwards and the two donors swap). So the two runs have
**different donors** (the two crossing legs, one each) and both write the **same**
welded chain edges. There is no unique donor, and the resolution is simply that
**the later run prevails**:

```text
   disk order at v:  L_0 , E_a , L_1 , E_b        (beveled E_a, E_b opposite;
                                                   legs L_0, L_1 opposite)

   strip build of E_a  ->  chain edges := copy of L_0 's attributes
   strip build of E_b  ->  chain edges := copy of L_1 's attributes   (overwrites)

   => whichever beveled edge's strip is built LAST supplies the surviving
      per-edge customdata (crease, bevel weight, custom edge layers).
```

**What fixes the build order.** "Last" here means last in the order the operator
walks its beveled edges — and that order is **the mesh's own edge order, not the
order the caller listed the edges in the input slot**. The oracle is direct about
it: hand the same two apex spokes to bevel in either input order and the surviving
donor does not move; rebuild the *same mesh with the same windings* so that the
other spoke is created first, and the surviving donor flips to the other leg. An
A/B test that pins a specific donor on a specific fixture is therefore pinning a
fact about that fixture's construction order too, and a backend whose internal edge
sequence differs from the oracle's will diverge here even with identical topology,
positions, and disk sense. (This is the one place in bevel where element *creation*
order is observable in the output.)

Each run then applies the **same two reconciliations**, computed from *both*
crossing legs and therefore **order-independent**: the SEAM flag is **cleared** if
the two legs disagree on it, and the SMOOTH flag is **set** if they disagree on it.
("Cross only if it crosses on both sides" for seams; "stay smooth unless both sides
are sharp" for shading.) That symmetry is why the ordering is invisible whenever the
two legs differ **only** in these flags — the reconciliation lands on the same
answer either way. It becomes visible the moment the legs differ in any *other*
per-edge attribute: then the chain edges carry the last-built edge's donor values.
Do not model this as "the" preceding leg — model it as two writes with a
last-writer-wins outcome and a symmetric flag fix-up.

This is a flag/customdata rule only — it changes no topology and no position — and
it fires *only* for the opposite-in-disk valence-4 weld, not for a valence-3 weld or
a valence-4 weld whose beveled edges are adjacent. Both negatives are oracle-pinned:
a **valence-3** `n == 2` weld (the two-beveled-edge cube corner) leaves its welded
chain at the **layer default**, inheriting neither its single leg's block nor either
beveled edge's, at `segments = 1` and above. That is consistent with the general
edge-bevel rule of §7.7.3 rather than an exception to it — at *any* weld the
re-stitched original faces meet the ring at a single boundvert each and so have no
corner run to feed the chain — which is precisely why the cross weld needs this
**extra**, weld-specific donation to exist at all. It is the weld's analogue of the
§6.5.1 chamfer-edge inheritance rule; §7.7 is the rest of edge bevel's per-edge
customdata story.

##### 8.3.0.4 Wire spokes on a beveled vertex's disk — inert during layout, re-attached to the nearest boundvert

A **wire** spoke is an incident edge of the beveled vertex with **no faces at all**
(radial count 0 —
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2). §7.2.1 already
said what it does *not* do in edge mode: it is not in the disk, not a leg, not a
sector bound, not absorbed, never offset, and it does not raise the valence `n` that
every count in §8.3.0.2 is keyed on. This subsection says what *does* happen to it,
because "inert" does not mean "untouched" — the vertex the wire hangs off is
**consumed** by the bevel (§6.3), and an edge cannot outlive an endpoint.

**The rule, in one sentence.** After **every** beveled vertex's ring is final and
before **any** beveled vertex is freed, a global post-pass re-attaches each wire
spoke to the boundvert — of the ring of the beveled vertex it hung off — that lies
**closest to the wire's far endpoint**, keeping the wire's far endpoint, its
identity, and its attributes.

**It is a global phase, not a per-vertex one.** This is the ordering an implementor
gets wrong first. The post-pass may have to consult the ring at the wire's **far**
end (both ends of a wire can be beveled), so it cannot be interleaved into a
"build ring, then post-pass, then next vertex" loop: the first of the two vertices
would see no ring at the far end, conclude the far end survives, and attach the wire
to a vertex that is about to be consumed — **silently destroying the wire**, which is
precisely the failure this section exists to prevent. The phase order is (lettered, to
keep it distinct from §6.3's numbered *teardown* schedule, which phase E is a part of):

```text
    A.  lay out every beveled vertex's ring          (§7.5 / §7.6 / §8.3.0.2)
    B.  build the EDGE-mode strips and fills         (§7.1 / §8.3.0.2)
    C.  re-stitch the original faces                 (§6.1 / §6.2)
    C'. mint the VERTEX-mode cap                     (§5 step 4 / §5.1) — AFTER C,
                                                     because it ADOPTS the chamfer
                                                     edges C minted and only CREATES
                                                     the gap ones (§2.3's provenance)
    D.  ---- WIRE POST-PASS: this section ----       every beveled vertex, all rings final
    E.  free the consumed vertices                   (§5.1.1's loose-vertex free,
                                                      = §6.3's teardown step 5)
```

Phase B is the *edge*-mode fill machinery only. The vertex-mode **cap** is not a
phase-B fill: it runs at C′, after the re-stitch, precisely because its
adopt-or-create step depends on which chamfer edges C has already built (§5.1). Read
"cap = fill = phase B" and you invert §2.3's mint/adopt provenance — the cap would
mint every ring edge and the re-stitch would find them already there.

Phases C/C′ and D may be interleaved per vertex (neither reads the other's output);
phase E must not begin until phase D has ended for *all* of them.

```rust
// The wire post-pass. Runs over every beveled vertex, AFTER every beveled vertex's
// ring is final and its ring verts are minted, and BEFORE any of them is freed.
fn reattach_wire_spokes(mesh: &mut Mesh, beveled: &[VertexKey]) {
    for &v in beveled {
        let Some(ring) = ring_of(v) else { continue };   // no ring ⇒ nothing to attach to
        for wire in wire_spokes_of(v) {                  // radial_count(wire) == 0
            let far = other_vertex(wire, v);

            // Where does the far end live now? If it was beveled too, it is also
            // about to be consumed, and the wire must land on ITS ring.
            let (near_vert, far_vert): (VertexKey, VertexKey) = match ring_of(far) {
                Some(far_ring) => {
                    // Both ends beveled: pick the closest boundvert PAIR, minimising
                    // over the full |boundverts| x |far boundverts| product. Note the
                    // OUTER loop is this vertex's own ring (point 3): the far end runs
                    // its own visit later, with ITS ring outermost.
                    let (near_bv, far_bv) = argmin_pair(
                        ring.boundverts(), far_ring.boundverts(),
                        |a, b| distance_sq(a.co, b.co));
                    (near_bv.vert, far_bv.vert)
                }
                None => {
                    // Far end survives untouched: pick the boundvert closest to it.
                    let near_bv = argmin(
                        ring.boundverts(),
                        |b| distance_sq(b.co, position(far)));
                    (near_bv.vert, far)
                }
            };

            // Re-create the wire between the chosen endpoints, carrying the original
            // edge's attribute block. If that edge already exists (the far end's own
            // turn in this same pass got there first, and picked the same pair),
            // reuse it, do not double it. This collapses the two visits into one edge
            // whenever the pair argmin is STRICT — and, when it is not, deliberately
            // does not: see point 3.
            create_edge_if_absent(mesh, near_vert, far_vert, /* attrs from */ wire);
        }
    }
    // The original wire edges die with their vertices in the ordinary sweep (phase E).
}
```

Note what both arms scan and what they return. The candidate set is spelled out in the
code — `ring.boundverts()`, never `ring` — because that *is* the rule (point 1), not a
convention of these helpers: a scan over the ring's vertices would sweep in the profile
chain's interior rungs and is the mistake point 1 exists to kill. Both arms bind the
result at the **same** type — two vertex keys, one from the near ring and one either
from the far ring or the far end itself — with the boundvert → minted-ring-vertex
projection (`.vert`) happening in both arms, not one.

Equivalently, and this is the framing to implement if your kernel can do it: the wire
edge is **re-pointed** — its `v`-side endpoint is swapped from `v` to the chosen ring
vertex, and everything else about it (identity, flags, crease, bevel weight, every
per-edge customdata layer) stays put. The delete-and-recreate spelling above and the
re-point spelling are observationally the same, *provided* the recreated edge carries
the original's attribute block; a recreate that mints a default-valued edge is a
per-edge-customdata divergence (§7.7), not a topology one, so it will pass a
topology-only comparison and fail an attribute-aware one.

**The five things the rule pins.**

1. **Which elements are candidate attachment points: boundverts, and only
   boundverts.** The attachment set is the ring's **boundverts** — `n − 1` of them at
   a terminal (§8.3.0.2's count) and `s` of them, one per sector, at a junction
   (§7.6.1). It is **not** the ring's *vertex* set: the ring also carries the
   beveled edge's profile-chain **interior rungs** (§8.3.0.2's "peaks"), and those
   are *not* boundverts (§8.3.0.2, "Boundvert, not a new element class"). Nor is a
   vmesh-interior or patch vert a candidate. This is what makes the rule
   `segments`-independent (point 4), and it is **not** merely a simplification: the
   oracle keeps it even when a **non-boundvert ring vertex** is *strictly nearer* the
   tip.

   The counterexample is worth stating precisely, because it kills the simplification
   an implementor actually reaches for — *"argmin over the ring's verts"* — and not a
   strawman. Bevel the centre-edge of the 3×3 grid-with-wire at `segments = 2` with
   the tip one unit directly above the centre. The ring is
   `[start, interior_1, end, leg]`; on this flat grid `interior_1` (the peak) lands on
   the **midpoint of the `start`–`end` chord**, which is exactly where the consumed
   centre vertex used to be — distance² **1.0** from the tip, while every one of the
   three boundverts is at distance² **1.0625**. The strictly nearer vertex is *on the
   ring*, and the wire still goes to a boundvert. **The argmin is over the ring's
   boundverts, not over the ring.**

   > **There is no "fill centre" to be tempted by, either.** The terminal fill mints
   > **no centre vertex at any `segments`**: at three boundverts the ring is fanned
   > *from the leg vert*, and at four or more it is emitted whole with no diagonals
   > and no interior at all (§8.3.0.2). If your builder produced a vertex at the
   > consumed terminal's old position and called it a fan centre, it is over-built —
   > that position belongs to `interior_1`, and minting a pivot there is the "fan
   > trap" §8.3.0.2 exists to prevent.
2. **Which boundvert: the geometrically nearest one to the wire's far end.** The
   metric is plain Euclidean distance between the boundvert's *final* position (after
   the width-reconciliation pass of §7.6.4 — the ring is finished before the post-pass
   runs) and the far endpoint's position. Squared distance gives the same argmin; use
   it. The scan runs the ring's boundverts in cyclic order, keeping a *strictly*
   smaller distance — so an exact tie goes to the **earlier** boundvert in that order.
   The origin of the scan is the ring's head: **`start`** at a terminal (§8.3.0.2's
   ring order), and at a junction — where there is no `start` — the boundvert of the
   **first sector the disk walk enters**, `B_0` in §7.6.1's numbering. **Implement the
   head-anchored strict-`<` scan; do not *assert* its outcome.** The distinction
   matters: the scan is what the reference does and it makes your own output
   deterministic, so write it — but neither the tie-break nor the junction's scan origin
   is an observable you may pin cross-backend, because `B_0` is fixed by where the disk
   walk was anchored, which is an order-of-construction artefact of exactly the kind the
   warning below is about. Skipping the scan (leaving junction ties arbitrary) is *not*
   what this licenses.
3. **The far end is untouched — unless it is itself beveled.** In the ordinary case
   the far endpoint is some other vertex of the mesh that the bevel never looks at
   (typically a valence-1 tip): it is **not** moved, not split, not consumed. If the
   far end *is* also a beveled vertex, then it too is being consumed, and the wire has
   to land on a boundvert at *both* ends: the pair chosen is the one minimising the
   distance **between** the two rings' boundverts (a full `|ring_v| × |ring_far|`
   argmin — both rings are tiny, so the quadratic scan is free).

   **The wire is visited once per beveled endpoint, and each visit scans the product
   with its *own* ring as the outer loop.** That is the shape of the rule, and it is
   load-bearing, so do not "optimise" the double visit into a single dedup'd pass per
   wire: the two are *not* equivalent. When the pair argmin has a **strict** minimum,
   the criterion is symmetric, both visits select the same pair, and the
   `create_edge_if_absent` of the sketch above collapses them into one edge — that is
   the whole of the ordinary case. When it does **not** — when two distinct candidate
   pairs are *exactly* equidistant — each visit takes the first minimum **in its own
   ring's order** under the strict-`<` rule of point 2, the two visits can therefore
   land on **different** pairs, the dedup has nothing to collapse, and the wire is
   re-created **twice**: two face-less edges where the untied case has one, i.e.
   **`+1 E`**.

   **This is measured, not feared.** Take the two-grid wire fixture with a **pure-`x`**
   shift, so the two centres are `(1, 1, 0)` and `(4, 1, 0)`, and bevel them
   **towards each other** — grid A's centre along `+x`, grid B's centre along `−x` — so
   the rings are mirror images across the wire's midpoint (`offset = 0.25`,
   `segments = 1`):

   ```text
       ring A (centre (1,1,0), beveled +x)   ring B (centre (4,1,0), beveled −x)
         −y flank  (1.00, 0.75, 0)             −y flank  (4.00, 0.75, 0)
         +y flank  (1.00, 1.25, 0)             +y flank  (4.00, 1.25, 0)
         leg vert  (0.75, 1.00, 0)             leg vert  (4.25, 1.00, 0)

       the product's minimum is d² = 9.0 EXACTLY, and TWO pairs attain it:
           (A −y flank ↔ B −y flank)      and      (A +y flank ↔ B +y flank)
       — a tie between pairs that differ in BOTH elements.
   ```

   The oracle emits **two** wire edges here: `(1, 0.75, 0)–(4, 0.75, 0)` **and**
   `(4, 1.25, 0)–(1, 1.25, 0)`. A's visit, scanning its own ring outermost, takes the
   first of the two tied pairs; B's visit, scanning *its* ring outermost, takes the
   other; neither sees the other's edge as its own. Contrast the *translate*-symmetric
   arrangement (bevel **both** centres along `+x`): the minimum is again tied, but the
   two tied pairs **share** their far element (B's leg vert), so both visits break the
   tie toward the same near boundvert, and the oracle emits **one** wire. The doubling
   is specific to a tie between pairs that differ in both elements — but it is real, and
   an implementation that dedups per wire instead of per visit will not reproduce it.

   **This is a closest-*pair* argmin, and that is oracle-probed, not inferred.** The
   cheaper reading — *each end independently picks the boundvert nearest the far
   endpoint's **old** position* — agrees with it on every ordinary fixture, because
   when both rings are small compared with the wire the minimisation separates and the
   two rules coincide. They part company only when a ring's radius is comparable to
   the wire's length, and there the oracle takes the closest pair. Worked: two 3×3
   grids whose centres are `(1, 1, 0)` and `(1.5, 1.6, 0)`, wire between them,
   `offset = 0.4`, the first grid's centre beveled along `+x` and the second's along
   `+y` (so the two rings are *not* translates of one another and nothing ties):

   ```text
       ring A                          ring B
         −y flank  (1.0, 0.6, 0)         −x flank  (1.1, 1.6, 0)   ◀── the oracle's far end
         +y flank  (1.0, 1.4, 0)  ◀──    +x flank  (1.9, 1.6, 0)
         leg vert  (0.6, 1.0, 0)         leg vert  (1.5, 1.2, 0)   ◀── per-end rule's far end

       closest pair over the 3 × 3 product:   (1.0,1.4) ↔ (1.1,1.6)   d² = 0.05
       per-end argmin to the far old centre:  (1.0,1.4) ↔ (1.5,1.2)   d² = 0.29
   ```

   The oracle re-points the wire onto `(1.1, 1.6, 0)`. Scan the product.
4. **`segments ≥ 2` changes nothing.** The boundvert count is a function of the disk
   alone — `n − 1` at a terminal (§8.3.0.2, "How you count"), `s` at a junction
   (§7.6.1) — and is independent of `segments`; the attachment set is that boundvert
   set; and the post-pass is the same. A larger `segments` moves the boundverts (they
   are the same two flanking verts plus the same leg verts, just with more profile
   rungs *between* them) and adds interior verts to the fill, but never adds an
   attachment candidate. In particular the wire never attaches to a profile-chain
   rung, however much closer to it one might happen to lie (point 1).
5. **Wire spokes carry nothing across the bevel.** They have no faces, hence no corner
   run, hence no role in the seam / sharp propagation of §6.7.1.1 (which is an AND over
   a rebuilt face's corner run) and no role in the customdata donor rules of §6.6.1
   (which are keyed on faces). A wire spoke is not a donor for anything. What it does
   keep is its *own* edge attributes, per the re-point framing above.

**Is the re-pointed wire in `edges.out`?** **No.** §6.3's output rule reports a new
edge iff it is incident to at least one **minted bevel face**, and the re-attached
wire — still face-less by construction — touches none. It is not "new" in the sense
the output slots mean, either: it is the *same* edge, re-pointed. §6.3's exception is
narrower than it may look: it fires for the ring chain of a beveled vertex that has **no
incident faces at all**, so that its chain bounds nothing whatsoever — not for every
face-less edge the operator touches. A wire spoke re-attached here hangs off a vertex
that *did* have faces (that is what gave it a ring to land on), so the exception does
not reach it. (If you carry §6.3's exception in a form that says "wire edges of the
bevel are reported", or in a form keyed on the *edge* being face-less rather than the
*vertex*, tighten it — the §6.2 boundary corner is a face-less-edge case that is
nonetheless **withheld**.)

---

> ### ⚠ The "nearest boundvert" rule is only well-posed when the argmin **discriminates**
>
> The rule is a genuine Euclidean argmin, and on a tip that leans toward one
> boundvert it is unambiguous and reproducible. But the argmin is over a *ring*, and a
> ring is (near enough) a circle: a far endpoint lying on the **axis through the
> beveled vertex** is equidistant from every boundvert, so the argmin is an exact
> `n − 1`-way tie in exact arithmetic — and in floating point the winner is then
> decided by rounding noise in coordinates that were produced by **different placement
> paths** (a flanking strip vert comes from an offset-line meet, §7.5.1; a leg vert
> comes from a slide along its leg, §4). Two boundverts that are mathematically the
> same distance away can land ULPs apart.
>
> This is **not** a hypothetical. Beveling the centre edge of the 3×3 grid whose
> centre carries a wire straight up the axis, the three boundverts all sit at
> distance² `offset² + 1` from the tip — and the oracle's answer *changes with the
> offset*:
>
> ```text
>   offset   boundvert the wire lands on          why
>   ──────   ─────────────────────────────────    ────────────────────────────────
>   0.25     the flanking strip vert at −y        all three distance² EXACTLY equal
>            (first in ring order)                (0.0625 + 1, exactly representable)
>                                                 ⇒ the strict-< scan keeps the first
>   0.30     the flanking strip vert at +y        the three distance² differ by ULPs;
>            (NOT first in ring order)            +y happens to round a hair smaller
>   0.30,    the flanking strip vert at −y        same ring, same rule — only the tip
>   tip 50×  (first in ring order)                moved along the axis; now the +2500
>   further                                       term rounds the ULP gap away again
> ```
>
> So: **the tie-break in point 2 is real (it is what the reference's strict-`<` scan
> from the ring's head — `start` here — does), but on an exact tie you are not
> observing the tie-break — you
> are observing which of three "equal" numbers happened to round smallest.** It is
> stable for a given mesh, offset and build, and it is *not* stable across any of
> them.
>
> **Consequences you must act on.**
>
> - **Never use an on-axis wire tip as the worked example for the rule, and never
>   assert *which* boundvert wins for one in an A/B test.** The counts (13/18/6 and
>   friends, below) are insensitive to the choice, so a count assertion is safe; a
>   canonical-topology assertion is **not** — it can see which boundvert carries the
>   wire, and it will fail on a rounding difference that means nothing.
>
>   **That count-safety is a statement about the *single-end* tie only.** It holds
>   because *which* boundvert of one ring receives the wire cannot change how many
>   elements exist. A **both-ends pair tie** is a different animal and is **not**
>   count-safe: the two ends' visits can select different tied pairs, the wire is minted
>   **twice**, and the edge count moves by **`+1 E`** (point 3, with the measured
>   two-grid case). Do not A/B a tied both-ends configuration on counts either — it is
>   unassertable on *every* axis, not merely on canonical topology.
> - **Do test the rule on an off-axis tip**, where one boundvert is the strict nearest
>   by a wide margin. That is the fixture that actually discriminates, and it is the
>   one the worked example below leads with.
> - **Do assert the tie-insensitive parts even on-axis**: the counts, and — the sharp
>   one — that the wire lands on a *boundvert* at all rather than on the strictly
>   nearer **interior chain rung** `interior_1`, which is a ring vertex but not a
>   boundvert (point 1).
> - Implement the strict-`<` scan from the ring's head anyway. It costs nothing, it is
>   what the reference does, and it makes your own behaviour deterministic even where
>   the *comparison* to another implementation cannot be.

---

**Worked oracle — a 3×3 grid with a wire spoke at its centre.** Take the 3×3 vertex
grid (9 verts, 12 edges, 4 quads; centre vertex `c = (1,1,0)`), add a wire vertex
`tip` and a wire edge `c–tip`: **10 V / 13 E / 4 F**. Bevel the single edge
`E = c–b` at `offset = 0.25`, where `b = (2,1,0)` is the mid-right **boundary**
vertex. Both endpoints of `E` are terminals:

- **At `c`:** the disk has **four** faced spokes (`E` plus three grid legs: `−y`,
  `−x`, `+y`) and one wire — face-bearing valence `n = 4`, the wire excluded (§7.2.1).
  So: **3 boundverts** — `start` and `end` flanking `E` (landing on the `−y` and `+y`
  legs at `(1, 0.75, 0)` and `(1, 1.25, 0)`), plus **1 leg vert** (`n − 3 = 1`) on the
  one non-flanking leg, the `−x` one, at `(0.75, 1, 0)`. Three boundverts ⇒ a
  **fanned** fill (§8.3.0.2).
- **At `b`:** a **boundary** terminal (§8.3.0.2.2) of face-bearing valence `n = 3` —
  **2 boundverts**, **no fill**.

**Put the tip off-axis, at `(0.4, 1, 1)`** — leaning out over the `−x` leg. Then the
argmin is decisive, and there is nothing to argue about:

```text
    distance² from tip (0.4, 1, 1) to each of c's three boundverts
    ──────────────────────────────────────────────────────────────
      leg vert   (0.75, 1.00, 0)   0.35² + 0²    + 1  =  1.1225   ◀── strict minimum
      start      (1.00, 0.75, 0)   0.60² + 0.25² + 1  =  1.4225
      end        (1.00, 1.25, 0)   0.60² + 0.25² + 1  =  1.4225
```

and the oracle re-points the wire onto the **leg vert at `(0.75, 1, 0)`** — at
`segments = 1`, `2` and `3` alike (point 4). Lean the tip the other way, to
`(1, 1.6, 1)`, and the same mesh hands the wire to the **`+y` flanking strip vert at
`(1, 1.25, 0)`** instead. Same ring, same rule, different winner, no rounding involved:
that is what a discriminating fixture buys you.

**The counts, derived.** At `segments = 1`:

```text
    verts  9 − 1 (c consumed) − 1 (b consumed) + 3 (c's ring) + 2 (b's ring)  = 12
           + 1 (the wire tip, untouched)                                      = 13

    edges  12 original grid edges
           − 1  E itself, consumed                               ⇒ 11 survive
             ·  c's three legs   — RE-POINTED onto ring verts, not new: no delta
             ·  b's two legs     — likewise: no delta
           + 3  ring edges at c  (start–end, end–leg, leg–start)
           + 1  ring edge at b   (its two boundverts joined: start–end)
           + 2  strip rails      (start_c–start_b, end_c–end_b: the chamfer's sides)
                                                                 ⇒ 11 + 6 = 17
           + 1  the wire — re-pointed, so neither created nor destroyed     = 18

    faces  4 rebuilt originals + 1 strip quad + 1 fan triangle                  = 6
```

**13 V / 18 E / 6 F** — which is exactly what the oracle emits. Note how the edge
column works: a *leg* is re-pointed (survives, no delta), the beveled edge `E` is
consumed, and the **new** edges are exactly the ring edges plus the strip rails. That
is the column implementations most often get wrong, because it is tempting to count
the legs as new.

The face-size multiset is the sharper check, and it comes out too: `[3, 4, 4, 4, 5, 5]`
— the fan **triangle**; the strip **quad**; the two faces radial to `E`, which each
replace one corner at `c` and one at `b` with a single boundvert and so stay **quads**;
and the two faces *away* from `E`, whose corner at `c` is bounded by two legs that land
on **different** boundverts (a flank and the leg vert) and so each gain a vertex,
becoming **pentagons**.

Raising `segments` moves only the strip and the fan — the boundvert count, and hence
the wire's attachment set, is untouched (point 4). At `segments = s` each terminal's
ring gains `s − 1` interior verts on the arc from `start` to `end` (§8.3.0.2's
`interior_1 … interior_(s−1)`):

```text
    segments = 1:  13 V / 18 E /  6 F     (1 strip quad, 1 fan triangle)
    segments = 2:  15 V / 22 E /  8 F     (2 strip quads, 2 fan triangles)
    segments = 3:  17 V / 26 E / 10 F     (3 strip quads, 3 fan triangles)
```

Each step adds `+2 V / +4 E / +2 F`, and every one of those is placeable:

```text
    +2 V   one ring-arc interior vert at c, one at b
    +4 E   +1 ring-arc edge at c   (the start→end arc gains a sub-edge)
           +1 ring-arc edge at b   (likewise)
           +1 strip rail           (rails run c-side vert → b-side vert, one per
                                    profile rung: s + 1 of them, so +1 per step)
           +1 fan spoke at c       (the fan radiates from the leg vert to every
                                    ring-arc vert: s + 1 of them, so +1 per step)
    +2 F   +1 strip quad, +1 fan triangle
```

In every case: **the wire-free grid's own answer for `E`, plus one vertex and one
edge.**

**The `+1 V / +1 E` identity, scoped.** Let `M∖w` be the mesh with the wire spoke `w`
deleted **and its far tip deleted too** — which is only a well-formed comparison when
that tip is **loose after `w` goes**, i.e. the tip has valence 1. In that case, for
any bevel selection not containing `w`:

```text
    bevel(M)  ==  bevel(M∖w)  +  the tip vertex  +  the one wire edge
                  \__________/
                   isomorphic, element for element, face size for face size
```

— i.e. **+1 V / +1 E / +0 F**. If the far tip is *not* loose (the wire is a chord
between two vertices that are otherwise connected), then `M∖w` is `M` minus the wire
edge only, and the identity reads **+0 V / +1 E / +0 F**. Either way the wire
contributes **no face and no ring vert**; only its own two elements, or its one.

The **+0 V / +1 E / +0 F** reading is the one the both-ends case lands in, and it is
the cleanest statement of what the post-pass has to preserve. Two disjoint 3×3 grids
joined only by a wire between their centres (18 V / 25 E / 8 F), with one edge beveled
at each centre so that *both* wire endpoints are consumed, comes out at
**24 V / 35 E / 12 F** at `segments = 1` — which is exactly twice the wire-free
single-grid answer (12 V / 17 E / 6 F each) **plus the one wire edge**. The wire's
elements are conserved, not recreated: get the phase order wrong and the count drops
to 34 E with the wire silently gone.

Had the wire been counted as a leg, `c` would have read as valence 5 → **4** boundverts
→ the fill switches from a fan to a **whole n-gon** and the ring gains a vert: `14 V` at
`segments = 1`, not 13, with a quad where the oracle has a triangle. The identity above
is therefore not just a count coincidence — it is the observable signature of the wire
having stayed out of the layout.

**Three ways to get this wrong.**

- **Declining the bevel.** A guard that refuses to build a corner whose disk carries a
  face-less spoke (typically because the corner-ring walk, being a walk over face
  corners, cannot *reach* a wire and so fails a "did I cover the whole disk?" check)
  declines a bevel the reference performs. The guard is asking the right question of the
  wrong set: the walk must cover every **faced** spoke, and the wire is legitimately not
  among them. Fix the *denominator* (`n` = face-bearing valence, §7.2.1), do not widen
  the walk.
- **Carrying the wire as a "leg the fill does not span".** Tempting, and wrong: it
  smuggles the wire back into the boundvert count and flips the fill's shape at exactly
  the valences that matter. There is no such thing as a leg without a boundvert. The wire
  is not in the layout at all — its entire interaction with the bevel is the post-pass
  above.
- **Silently destroying the wire.** The complement of the previous error, and the worst
  of the three: if the corner walk simply ignores the wire and the original vertex is
  then freed as "loose", the wire edge and its tip go with it. The post-pass is what
  stops that; it must run for **every** beveled vertex, not only the ones that got a
  fill — and, per the phase order above, it must run for every beveled vertex *before*
  any of them is freed, or a both-ends-beveled wire is destroyed by exactly this route.

#### 8.3.1 The two vertex families

Cutoff introduces exactly one new family of verts beyond the ring + profile
samples of [P] / [S]:

1. **Ring + profile-chain verts** (from [P] / [S]). The `s` boundverts and the
   `segments − 1` interior strip verts per sector — i.e. each sector's chain
   `P_0 … P_segments` (§8.2.2). These already exist before cutoff runs; cutoff
   consumes them as the *top* edge of its cut faces.
2. **Bottom corner verts** (new in cutoff). One **corner vert** `C_k` per
   boundvert `B_k`, placed *below* the ring. `C_k` sits at `B_k` pushed along a
   **down direction** by a height derived from the local profile (§8.3.3). These
   corner verts form the **bottom ring** the cut faces fold down to.

There is no graded interior grid: between the top profile chains and the bottom
ring there is nothing but the flat cut faces themselves.

#### 8.3.2 The faces: one cut face per sector, plus one bottom face

**Precondition: the ring has three or more boundverts.** Everything in this
subsection presupposes `n >= 3`. A **two-boundvert** ring — a valence-3 terminal
(§8.3.0.1) or a two-beveled-edge junction (§8.3.0.3) — gets **no cut face and no
bottom face**, at any `segments`; its two boundary arcs are welded into one shared
chain instead. Cutoff never fires there, and neither does ADJ. Read §8.3.0.3
before implementing the loop below, because the loop's "one cut face per sector"
is precisely what must *not* run at `s == 2`.

Cutoff builds two kinds of face:

- **Cut face — one per sector (per boundvert `B_k`).** A flat polygon whose
  boundary is, in order: the **first corner vert** `C_k` (under `B_k`), then the
  whole profile chain of that sector `P_0, P_1, …, P_segments` (running from
  `B_k` across to `B_(k+1)`), then the **second corner vert** `C_(k+1)` (under
  `B_(k+1)`), closing back to `C_k`. So a cut face has `segments + 3` corners:
  the `segments + 1` chain points plus the two bottom corner verts. It is the
  flat "fold-down" face for that sector's strip.

  ```
     one cut face, segments = 2 (chain P0,P1,P2 ; corners C_k, C_(k+1)):

        P0 ------ P1 ------ P2          (top: the sector's profile chain,
        |                    |           P0 = B_k, P2 = B_(k+1))
        |                    |
        C_k ---------------- C_(k+1)    (bottom: the two corner verts)

     boundary walk: C_k → P0 → P1 → P2 → C_(k+1) → back to C_k
     (segments + 3 = 5 corners)
  ```

  Consecutive sectors **share** a corner vert: sector `k`'s second corner
  `C_(k+1)` is sector `k+1`'s first corner. So `s` cut faces use `s` corner verts
  in total, one per boundvert, arranged in a bottom ring matching the boundvert
  ring's order.

- **Bottom face — one, over the corner ring.** A single n-gon whose boundary is
  the cycle of all `s` corner verts `C_0, C_1, …, C_(s-1)` in ring order. This is
  the flat polygon "across the junction" that closes the cut from below — the cap
  of the chamfered-off corner.

> **Customdata: both face kinds here are minted *template-less* (§6.6.1.3).**
> Unlike every other fill in this guide, cutoff hands the face-construction step
> **no representative original face**. So a cut face and the bottom face take the
> **layer defaults** on every per-face layer — material slot `0` included — and
> run **no** per-loop interpolation, even though the junction's original faces are
> sitting right there and the ADJ fill (§8.5) at the same junction does use them.
> An explicit `material >= 0` still stamps the slot on top (§6.6 stage 2); nothing
> else on the block is inherited. This is a genuine exception to §6.6.1's
> "every new face inherits its representative's whole block", it is observable
> (bevel a mesh whose faces all use non-zero slots and watch the cut faces come
> out at slot `0`), and reproducing it is required for parity.

The cut faces are wound so each shares its top chain edges with the arriving
strip faces (radial count 2, the manifold join of §5.1 / §7.6.3), and the bottom
face is wound opposite the cut faces along each shared corner-ring edge, exactly
the share-don't-duplicate discipline used for the single-segment patch (§7.6.3).
No edge is minted twice; the cut faces adopt the profile-chain edges already
built by the strips, and the bottom face adopts the corner-ring edges built by
the cut faces.

#### 8.3.3 Placing the corner verts (the "down" push)

Each corner vert `C_k` is `B_k` moved along a **down direction** by a **height**.
There is exactly **one** push height, and it takes one of two values depending on
whether the sector's cross-section is the straight chord or a curved profile —
nothing in between. That single binary is also what decides the §8.3.4 collapse;
there is no separate continuous gating magnitude.

- **Down direction.** The two profile strips meeting at `B_k` (the sector before
  it and the sector after it) each have a **profile-plane normal** — and for the
  default circular-arc profile this is *not* the normal of the curved arc-strip
  surface (which is not planar), but the normal of the chain's **mid-plane**: the
  plane through that sector's three control points `start`, `mid`, `end`
  (§8.2.2.1). That mid-plane normal is exactly the one the chain frame already
  carries:

  ```text
     mid_plane_normal(sector) = normalize( normalize(mid − start) × normalize(mid − end) )
  ```

  The down direction is the **cross product of the two adjacent sectors'
  mid-plane normals** — the line along which both strips fold — sign-flipped if
  necessary so it points *into* the solid (its dot with the junction vertex's
  outward surface normal is negative), i.e. downward into the corner rather than
  out of it.

  **This cross product is used *raw*, not re-normalised to unit length — and that
  is load-bearing, not an oversight.** Each mid-plane normal is already a unit
  vector, so the cross product of the two has magnitude `sin θ`, where `θ` is the
  dihedral angle between the two adjacent mid-planes (equivalently, the angle
  between their normals). That `sin θ` factor is *part of the push distance*: the
  height scalar computed below is multiplied by it. Re-normalising the down
  direction to unit length silently drops the `sin θ` and **over-pushes** every
  corner vert by a factor of `1 / sin θ` — the single most common way to get this
  placement wrong (see the worked valence-6 apex example at the end of this
  subsection, where `sin θ = 0.6614` and the erroneous unit-normalised push lands
  the whole interior ring `~1.51×` too far down and in). Keep the direction vector
  at its natural `sin θ` length; do **not** normalise it.

  The reason this works even though the arc strip is curved: each sector's chain
  was *projected onto its mid-plane* during sampling (§8.2.2.1), so every chain
  vert of that sector actually lies in that single plane — the strip is planar in
  the profile model, and its plane is the mid-plane. The two adjacent mid-planes
  intersect in a line; that line is the fold crease the corner vert slides down.
- **Height — the binary push: full cell diagonal, or zero.** The push distance has
  exactly two possible magnitudes, selected by the sector's profile shape:

  - **Curved profile** (`profile ≠ 0.25`, i.e. superellipse exponent `r ≠ 1`,
    §8.6.1 / §8.6.2). The cross-section is sampled through the unit-square *cell
    map* of §8.2.2.1, and the corner is pushed down by the **full cell diagonal
    depth** — the straight-line span between the cell's two opposite corners, the
    `(0,0)` corner (the arc center, `start + end − mid`) and the `(1,1)` corner
    (the bulge control point, `mid`):

    ```text
       cell_diag(sector) = | mid − (start + end − mid) |
                         = | 2·mid − start − end |
    ```

    where `mid` is the cell's `(1,1)` corner fixed in §8.2.2.1. This magnitude is
    a property of the cell frame alone — the two ring boundverts and the crossed
    beveled edge — and so is **the same for every curved profile**: the circular
    arc, the bulged superellipse, and the near-square corner all push the same
    full diagonal. (It does *not* vary continuously with `profile`; the only thing
    `profile` decides here is the chord-vs-curved branch, below.) The `1/√2` factor
    turns the corner-to-corner *diagonal* span into the perpendicular drop of a
    flat cut. For the default symmetric superellipse the two adjacent diagonals are
    equal, so the push is simply `cell_diag/√2`.

  - **Straight chord** (`profile = 0.25`, exponent `r = 1`, the straight chord
    of §8.6.1/§8.6.2). The cross-section is the plain `start–end` chord and is **not** placed
    through the cell map at all (§8.2.2.1's degenerate-chord branch / §8.6.1's
    `r = 1` chord). There is **no down push**: the push height is **zero**. The
    corner vert is therefore never displaced — it stays *coincident in position*
    with its boundvert `B_k`, at the undisplaced ring position, even though it
    remains a distinct vert.

  So the height is binary: full cell diagonal for any curved profile, exactly zero
  for the straight chord. This is the whole story — there is no profile-dependent
  intermediate height and no separate continuous "bulge" magnitude. (An earlier
  framing introduced a second, profile-dependent height read off the placed interior
  sample to gate the collapse; that is wrong and is dropped. The straight-chord
  versus curved branch *is* the gate, and it is the same branch that sets the push.)

```text
   C_k = B_k + down_dir_k · ((push_before/√2 + push_after/√2) / 2)

   down_dir_k = mid_plane_normal(sector_before)
                × mid_plane_normal(sector_after)
                // RAW cross product — do NOT normalise. Because both operands
                // are unit vectors, |down_dir_k| = sin θ (θ = angle between the
                // two adjacent mid-plane normals); that sin θ is the factor that
                // scales the push. Then flip its sign to point into the corner
                // (dot with v's outward surface normal < 0).

   mid_plane_normal(sector) = normalize( normalize(mid − start)
                                         × normalize(mid − end) )
                      // mid-plane normal of that sector's chain (§8.2.2.1) — this
                      // one IS unit-normalised; only down_dir_k is left raw

   // equivalent explicit form, separating direction from magnitude:
   //   n_dir  = normalize(down_dir_k)                    // unit fold-crease dir
   //   sin_θ  = |mid_plane_normal(before) × mid_plane_normal(after)|
   //   C_k    = B_k + n_dir · sin_θ · ((push_before/√2 + push_after/√2)/2)
   // so the true displacement DISTANCE is
   //   |C_k − B_k| = sin_θ · (push_before/√2 + push_after/√2)/2 ,
   // NOT (push_before/√2 + push_after/√2)/2 on its own.

   // the single binary push height:
   push(sector) = | 2·mid − start − end |   if curved   (profile ≠ 0.25, r ≠ 1)
                = 0                          if straight chord (profile = 0.25, r = 1)
                      // curved: full (0,0)-to-(1,1) cell-diagonal span;
                      //         same magnitude for every curved profile.
                      // chord:  cell map bypassed, no displacement.

   push_before = push(sector_before),  push_after = push(sector_after)
   sector_before = the sector ending at B_k (chain whose end is B_k)
   sector_after  = the sector starting at B_k (chain whose start is B_k)
```

Note `down_dir` and the height are both derived per **boundvert** from the *two*
sectors that meet at it; the resulting `C_k` is shared between the cut face of
`sector_after` (as its `C_k`) and the cut face of `sector_before` (as its
`C_(k+1)`), §8.3.2.

An implementor reads the curved-profile push directly off the cell corners
`(start + end − mid)` and `mid` as fixed in §8.2.2.1, scales it by the junction's
own `sin θ` fold factor (above), and uses zero for the straight chord. The `sin θ`
factor is a property of the junction's *geometry* (the dihedral between adjacent
mid-planes), **not** of the profile, so it is the same for every curved profile at
a given corner. Both the cell-diagonal magnitude and the `sin θ` factor are
therefore profile-independent: at a given corner every curved profile shares the
identical down-direction (the raw cross of the two mid-plane normals — pure
geometry, no profile term) *and* the identical push distance (`sin θ · cell_diag/√2`,
also pure geometry). The pushed corner `C_k` is thus the *same point* for every
curved profile, so the corners of a symmetric 3-way junction land on top of one
another (or fail to) identically across all curved profiles — exactly the
profile-independent coincidence the §8.3.4 collapse tests. That profile-independence
is the *only* invariance claimed here; it is **not** a claim that the push survives
normalising the direction. It does not: §8.3.3.1 shows that dropping the `sin θ`
magnitude (normalising `raw` to unit length) over-pushes by `1/sin θ`, which drives
the corners past the shared apex so the coincidence test fails — the collapse would
wrongly not fire. The over-push is on display at the valence-6 apex ring of
§8.3.3.1, where `sin θ = 0.6614` and normalising the down-direction genuinely
over-pushes by `1/sin θ ≈ 1.512×`, driving the whole corner ring past its shared
apex. The symmetric cube corner, by contrast, is the one place where normalising
happens to be harmless — and for a reason that does *not* generalise. Its three
sector mid-planes lie in the coordinate planes `x = −d`, `y = −d`, `z = −d` at a
uniform offset (§8.2.2.1), so the adjacent sector mid-plane normals are the
mutually-orthogonal edge-axis directions `(±1,0,0)`, `(0,±1,0)`, `(0,0,±1)`. Any
two of those are perpendicular: `cos θ = 0`, `sin θ = 1`, the `1/sin θ` factor is
exactly 1, and normalising the down-direction there *is* a no-op — which is exactly
why removing the normalisation shifts no cube-corner corner vert. (Do not conflate
these mid-plane normals with the boundvert *radial* directions `v→B₀` and `v→B₁`.
Those are the vectors like `(−1,−1,0)/√2` and `(0,−1,−1)/√2` that sit 60° apart
because the cube-corner ring is equilateral; they are *not* the vectors the cross
product folds across, and using them here is the mistake this parenthesis exists to
head off.) So normalising is neither universally harmless — it over-pushes by
`1/sin θ` wherever `sin θ ≠ 1`, as at the valence-6 ring — nor harmful at the cube
corner, where `sin θ = 1`. Keeping the direction un-normalised is load-bearing for
the collapse wherever `sin θ ≠ 1`; only the *profile choice* is never load-bearing.
For the straight chord the
corners are never moved off the ring, so they stay distinct and the collapse cannot
fire. That single chord-vs-curved branch is the only thing
that decides both *how far* a corner slides and *whether* the 3-way junction
collapses.

##### 8.3.3.1 Worked example — the valence-6 closed-apex ring (the `1/sin θ` over-push trap)

This is the fixture that exposes the normalise-vs-raw error most cleanly: a
regular hexagonal bipyramid (apex at `(0, 0, 1)`; six rim verts at radius 1 in the
`z = 0` plane, at `0°, 60°, …, 300°`), all six apex spokes beveled at
`offset = 0.25`, `segments = 2`, default round profile (`profile = 0.5`), cutoff
fill. The apex junction is **valence 6**, so its cutoff patch has six sectors and
six corner verts `C_k` forming one interior ring — and that ring is the *only*
part of the whole beveled solid whose placement depends on this subsection (the
terminal fills of §8.3.0.2 — here, at valence-4 rim terminals, fans — are
method-independent and place identically under ADJ and cutoff). The corner ring sits at sector-bisector azimuths `±30°, ±90°, ±150°`.

Take the boundvert `B_k` at azimuth `+30°`. After [P]/[S] have run, its ring
position and the two flanking cell frames are (all oracle-confirmed to `f32`):

```text
   B_k   (+30° boundvert)         = (0.400892, 0.231455, 0.465478)   // r=0.462910, z=0.465478
   sector_after  spans B_k → (edge @ +60°) → B_(k+1) at +90°
   sector_before spans B_(k-1) at −30° → (edge @ 0°) → B_k
```

For `sector_after`, the cell corner `mid` (the foot on the `+60°` beveled edge of
its closest approach to the `start–end` line, §8.2.2.1) and the resulting
mid-plane normal and cell diagonal are:

```text
   mid_after                = (0.233853, 0.405046, 0.532293)
   mid_plane_normal(after)  = (0.353553, 0.612372, −0.707107)      // unit
   cell_diag(after)         = |2·mid − start − end| = 0.188982
   // by the fixture's 6-fold symmetry, sector_before has the same cell_diag
   mid_plane_normal(before) = (0.707107, 0.000000, −0.707107)      // unit
```

The height scalar (the madd coefficient) is the two-sector average:

```text
   length = (cell_diag(after)/√2 + cell_diag(before)/√2) / 2
          = 0.188982 / √2
          = 0.133630
```

Now the fork. The **raw** cross product of the two unit mid-plane normals is

```text
   raw = mid_plane_normal(before) × mid_plane_normal(after)
       = (0.433013, 0.250000, 0.433013)
   |raw| = sin θ = 0.661438
   // cos θ = mid_plane_normal(before) · mid_plane_normal(after) = 0.75
```

Flip it to point into the solid (dot with the apex's outward `+z`-ish normal < 0)
and apply it un-normalised:

```text
   C_k = B_k + raw_flipped · length
       = (0.400892, 0.231455, 0.465478)
         + (−0.433013, −0.250000, −0.433013) · 0.133630
       = (0.343028, 0.198047, 0.407614)          // r = 0.396095, z = 0.407614
```

which is the oracle ring position exactly. The **true push distance** is
`|C_k − B_k| = length · sin θ = 0.133630 · 0.661438 = 0.088388`.

The bug an implementation falls into is normalising `raw` to unit length first:

```text
   n_dir = normalize(raw) = (0.654654, 0.377964, 0.654654)
   C_k'  = B_k + n_dir_flipped · length
         = (0.313410, 0.180948, 0.377997)         // r = 0.361895, z = 0.377997
```

This pushes by the full `length = 0.133630` instead of `length · sin θ`, i.e.
`1/sin θ = 1.5118×` too far along the fold crease. Note the displacement error is
**isotropic** — every component of `C_k' − B_k` is `1/sin θ` times the correct
one, because both forms share the direction `n_dir`. What looks *anisotropic* is
only the ratio of the final *coordinates*, because `C_k = B_k + displacement` adds
the over-scaled displacement to a fixed `B_k` whose radius (0.4629) and height
(0.4655) differ:

```text
   r(C_k')/r(C_k) = 0.361895 / 0.396095 = 0.9137     // xy-radius under by ×0.9137
   z(C_k')/z(C_k) = 0.377997 / 0.407614 = 0.9273     // z-height  under by ×0.9273
```

So a report of "xy under by ×0.9137, z under by ×0.9273, identical across all six
ring verts" is the exact fingerprint of the un-normalised-vs-normalised down
direction — not a wrong reference plane and not a missing profile term. The
direction (`raw` / `n_dir`) is identical in both; only the `sin θ` magnitude factor
is dropped. The correction is a one-line change at the corner-vert placement: use
the raw cross product's own length, or equivalently multiply the height scalar by
`sin θ = |mid_plane_normal(before) × mid_plane_normal(after)|`, before the madd.

#### 8.3.4 The 3-way collapse: when the bottom face vanishes — and when it must not

For a **3-way junction** (`s == 3`, the cube-corner case) the three corner verts
**can** land at the same point — the cut faces fold all the way down to a single
apex. When that happens cutoff **omits the bottom face** and welds the three
corner verts into one shared vert: all three cut faces then meet at that single
apex, producing a clean three-sided pyramidal cut with no degenerate zero-area
bottom triangle.

Whether it happens is decided by the **plain geometric coincidence** of the
pushed corner verts — no separate continuous threshold is involved. The collapse
fires exactly when the junction is 3-way and the three corner positions land on
top of one another:

```text
   collapse  ⇔  s == 3
                AND  the three corner positions coincide within ε
```

with `ε` a small length epsilon — the same coincident-vertex tolerance the fill
already uses to decide that two verts share a location (loopmesh uses `1e-4`).
That single coincidence test is sufficient because §8.3.3's push is **binary**:

- For **any curved profile** (`profile ≠ 0.25`, `r ≠ 1`) the corner is pushed by
  the **full cell diagonal**, a constant magnitude. At a symmetric cube corner the
  three pushed corners therefore land on the same point → the test passes → the
  junction collapses to the apex form.
- For the **straight chord** (`profile = 0.25`, `r = 1`) the corners are **never
  pushed** — they stay at their distinct, undisplaced boundvert-ring positions
  (§8.3.3). The three positions do not coincide → the test fails → the collapse is
  **suppressed** and the bottom triangle is built.

So the straight-chord-versus-curved branch of the push *is* the discriminator; the
coincidence test reads it off geometrically without ever computing a bulge
magnitude. There is no regime where a profile "bulges a little" and lands the
corners almost-but-not-quite together: curved profiles all push the same full
diagonal (coincide exactly), and the chord pushes zero (stays apart).

**The non-collapsed flat-chord construction.** When the collapse is suppressed —
either because the straight chord left the corners undisplaced at `s == 3`, or
because `s ≥ 4` where the corner verts generally do not coincide — cutoff builds
the full uncollapsed form of §8.3.2: one **distinct corner vert per boundvert**
plus the **bottom face** over the corner ring. At the straight chord the corner
verts are **never displaced** at all (the push is zero, §8.3.3) — each corner vert
sits *coincident in position* with its own boundvert `B_k`, at the undisplaced ring
position, yet remains a distinct vert. They are not pushed down and then rebuilt;
they are simply placed at the ring and left there. The `s` distinct corner verts
are then closed by the **bottom n-gon** (a **bottom triangle** at `s == 3`).
Relative to the collapsed single-apex form this adds two verts, three edges, and
one face:

```text
   collapsed apex (bulged / circular profile):  one apex vert, no bottom face
   non-collapsed flat chord (s == 3):           three corner verts + bottom triangle

   delta (non-collapsed − collapsed):           +2 V   +3 E   +1 F
```

For the `segments = 2` three-edge cube corner this is exactly the gap the
cross-backend A/B pins: a circular (`profile = 0.5`) or bulged (`profile = 0.7`)
profile collapses to the apex form, while the flat chord (`profile = 0.25`) keeps
three distinct corners plus the bottom triangle — the `+2 V / +3 E / +1 F`
difference between the two canonical results (the bulged form and the flat form
differ by precisely those counts).

This collapse is a **3-way-only** special case — with four or more sectors the
corner verts generally do *not* all coincide, so the bottom face is built
regardless of profile. The coincidence test is fully deterministic for a given fixture,
offset, and profile: it yields either the apex form (one apex, no bottom face) or
the uncollapsed form (`s` corner verts, one bottom n-gon), with no third outcome.
This determinism is exactly what makes the 3-way cutoff **combinatorially forced**
(§8.3.5).

The `s == 3` here is the **junction's beveled-edge count**, i.e. the number of
cut faces / corner verts at a multi-beveled-edge junction — **not** the disk
valence of a terminal. The collapse code runs only inside the cutoff fill, and the
cutoff fill runs only at a junction (two or more beveled edges meeting, §8.3.0.1).
A valence-3 *terminal* (one beveled edge) never builds cut faces or corner verts
at all, so this collapse test does not apply there: there is no terminal apex to
collapse. In the cube-corner scaffold the apex collapse is decided once, at `v0`,
and the three terminals are closed by the through-strip path with no corner verts
of their own.

#### 8.3.5 When cutoff is combinatorially canonical (strict A/B) — and when it isn't

The cutoff interior is far simpler than the adjacency grid, and in the common
cases it is **fully forced** — there is no implementation freedom in the
connectivity, so two correct cutoff fills are **isomorphic**, not merely
both-valid. This is the regime where strict full-canonical A/B holds (as opposed
to the invariant-only comparison the [V-ADJ] grid needs):

- **3-way junction, collapsed (one apex).** `s == 3` with the corner verts
  coinciding: three cut faces meeting at a single apex vert, no bottom face. The
  connectivity is completely determined — `s` cut faces of `segments + 2` corners
  each (the two distinct bottom corners `C_k ≠ C_(k+1)` of the uncollapsed case
  §8.3.2 degenerate to the one shared apex, so each face loop lists the apex
  exactly once: `apex → P_0 … P_segments → apex`), sharing one apex. Forced ⇒
  strict A/B.
- **`s`-way junction, uncollapsed (bottom face present).** Each sector gets one
  cut face; the corner ring is closed by one bottom n-gon. The connectivity is
  again fully determined by `s` and `segments` (no interior triangulation
  choice — the cut faces and the single bottom face are n-gons, not triangulated
  grids). Forced ⇒ strict A/B, *provided* the comparison tolerates the n-gon
  bottom face as a single face rather than expecting a particular triangulation.

Where cutoff is **not** strictly canonical:

- **Non-sharp miters combined with cutoff.** Cutoff is only well-defined with the
  default sharp outer miter; combining it with `PATCH` / `ARC` miters is not a
  supported combination (the down-direction derivation degenerates at miter
  profiles). A scaffold must keep `miter_outer == SHARP` (the default).
- **Custom profiles whose interior sampling is non-unique.** With a custom
  profile the interior strip-vert spacing is an [S] concern; cutoff inherits
  whatever chain [S] produced, so any [S] non-determinism propagates. The default
  superellipse profile samples deterministically (even-arc-length on the circular
  arc), so the default-profile cutoff is **combinatorially** forced — but note
  that "forced connectivity" does **not** mean "[P]-only positions": the default
  chain's interior *positions* are arc samples [S] produces (§8.3.6), so the
  *position* half of the strict A/B still requires [S]. Forced topology, [S]-fixed
  positions.

For the first cycle ([P] + [S] + [V-CUT]) the strict-A/B driver is the **3-way
cube corner at the default profile** — pinned by the A/B scaffold
`bevel_edge_multisegment_cutoff_three_edge_junction_cube_corner` (with its
contrast `bevel_edge_multisegment_cutoff_differs_from_adj_three_edge_junction_cube_corner`):
`s == 3`, default superellipse, sharp miter, so the interior is forced and the
*full* canonical form (topology + position) pins it against the `bms_bevel`
oracle — no boundary-ring-only or invariant-only comparison is needed at this
case. The position half of that strict comparison, however, can only pass once
[S]'s arc sampling places the interior chain vert; a straight-subdivided
candidate matches the *topology* but lands the chain vert in the wrong position
bucket and fails the equality (§8.3.6).

#### 8.3.6 The [S] dependency the default-profile cutoff carries

This subsection records, in one place, the dependency the rest of §8.3 leans on:
**default-profile cutoff is not implementable from [P] alone — it consumes [S].**

The reasoning chain:

1. Cutoff's cut faces span each sector's profile chain `P_0 … P_segments`
   (§8.3.2), adopting the chain verts as their top edges. Cutoff places **none**
   of those chain verts itself.
2. The chain endpoints (`P_0`, `P_segments`) are ring boundverts — placed by [P]
   (§8.2.1). The chain *interior* (`P_1 … P_(segments−1)`) is placed by [S]
   (§8.2.2).
3. For the **default profile** (`profile = 0.5`, the circular-arc superellipse),
   the interior samples lie on a **circular arc**, spaced by equal arc-angle —
   **not** on a straight chord. At `segments = 2` the lone interior sample is the
   arc's 45° point (≈ `(0.707, 0.707)` in the profile cell), ≈ `0.21` of a cell
   away from the straight midpoint (§8.2.2). That gap is far above the
   position-bucket tolerance the canonical form uses, so the arc sample and the
   straight midpoint are *different* positions to the A/B comparison.
4. Therefore a candidate that straight-subdivided the chord would match the cutoff
   **topology** (the connectivity is [P]-driven and forced) but land every cut
   face's interior boundary in the wrong **position** bucket, failing the strict
   position A/B at `segments = 2`.

The only regime where cutoff genuinely *is* [P]-only is the **flat straight-line
profile** (`profile = 0.25`), whose cross-section degenerates to a straight chord
and whose interior spacing *is* an even straight subdivision [P] could compute
without [S]. That is a special case, not the default, and not the scaffolded
case. The scaffold
(`bevel_edge_multisegment_cutoff_three_edge_junction_cube_corner`) drives the
**default** superellipse, so its strict position A/B is only satisfiable with [S]
in hand.

**[S] for `segments = 2`, default profile, is small but real.** The full [S]
stage is the even-arc-length superellipse solver (an iterative chord-equalisation
for general `profile`); but for the **circular-arc default** there is a
closed-form shortcut — the samples are pure angle spacing, sample `k` at angle
`θ_k = k · (π/2) / segments` on the quarter arc, giving the **cell coordinate**

```text
   (u_k, v_k) = (sin θ_k, cos θ_k)
```

then mapped into 3-D through the now-fully-specified cell frame of §8.2.2.1 —
`cell_to_3d(u_k, v_k)` followed by the edge-direction projection onto the
mid-plane. So an implementer targeting only the default profile at `segments = 2`
needs just that one-line circular sample (`(sin θ, cos θ)` at `θ = π/4 ≈ (0.707,
0.707)`) fed through §8.2.2.1's `cell_to_3d` + projection — not the general
iterative solver, and not a [P] chord-midpoint. The general-`profile`
even-arc-length solve, and the custom-curve sampling, remain the full [S] stub
(§8.4).

**Consequence for the dependency DAG.** The prerequisite decomposition
(`bevel_vmesh.md`) previously listed [V-CUT] as depending on **[P] only**. That is
correct only for the degenerate flat profile. For the default profile — the
profile the matrix's strict-position A/B at `segments = 2` exercises — **[V-CUT]
depends on [P] *and* [S]**, where [S] is, at minimum, the circular-arc sample for
the default. The DAG annotation and the matrix rows are corrected accordingly.

### 8.4 Remaining forward stubs

- **Edge bevel — multi-edge junction (`affect == EDGES`, two or more beveled
  edges meeting at a vertex).** The **isolated single-edge** edge bevel (§7) and
  the **single-segment** multi-edge junction (§7.6) are now documented to
  implementable depth: boundvert interleaving in disk order (§7.6.1), the
  pairwise offset-line meet-point (§7.6.2), the single flat patch face and
  its count delta (§7.6.3), the width-reconciliation least-squares (§7.6.4), and
  the endpoint-valence interaction (§7.6.5), and the reflex-sector closure
  (§7.6.6). What remains deferred is the
  *general* **multi-segment** junction beyond the forced cube-corner fills now
  distilled (§8.3 cutoff, §8.5 ADJ): the higher-valence / larger-`segments`
  vertex-mesh patch, profile geometry, miters, and the per-side `offset_l` /
  `offset_r` offset split (§7.6.7) — the pieces that only appear once `segments ≥ 2` at an
  irregular junction or a non-sharp miter is requested.
- **Multiple segments (`segments ≥ 2`).** Replace the flat single chamfer with a
  rounded run of faces following the profile, including the even/odd central-cap
  parity (§4.2) and, for edge bevel at a junction, the vertex-mesh patch fill
  (`vmesh_method`). The forced `segments = 2` 3-way cube-corner case is distilled
  for both fills (§8.3 cutoff, §8.5 ADJ); the larger-`segments` cube corner and the
  general non-symmetric / general-valence ADJ grid are distilled in §8.5.5, and the
  curved / square / square-in / pipe profile-grid variants in §8.5.5.5(f).
- **Offset interpretation (`offset_type` ≠ `OFFSET`).** `WIDTH`, `DEPTH`,
  `PERCENT`, `ABSOLUTE` — each re-measures the slide distance per §4 from a
  different target quantity. **Documented for the single-segment vertex-bevel
  regime in §4.3**; the edge-bevel and multi-segment interactions (where the
  per-side `offset_l`/`offset_r` split and the profile spacing also consume the
  re-measured slide) remain part of the edge / multi-segment stubs above.
- **Profile (`profile`, `profile_type`, `custom_profile`).** The cross-section
  shape of a multi-segment bevel: the superellipse family controlled by
  `profile`, or a user-supplied `custom_profile` curve. The full [S]
  profile-sampling stage — the superellipse cross-section, the `profile → r`
  exponent mapping, the `profile_type` / `custom_profile` modes, and the
  even-arc-length spacing sampler (with the closed-form circular shortcut as the
  `profile = 0.5` special case) — is now **documented in §8.6**, reducing cleanly
  to the §8.3.6 circular default. The profile-consuming [V-ADJ] relaxation grid
  that turns the sampled chain into faces is now documented through the general
  non-symmetric corner (§8.5.5.5) and every profile-grid variant (§8.5.5.5(f) —
  the curved exponent, square, square-in and pipe). The **curved-exponent
  tri-corner cap** ((f.2), worked in §8.5.5.8) has since been implemented and is
  strictly A/B-pinned to BMesh; what remains is the loopmesh *implementation* of
  the other variants, plus one documented facet of the square grid (its arc- and
  patch-sector centreline seeds, (f.5)).
- **Miters (`miter_outer`, `miter_inner`, `spread`).** The corner treatment
  where beveled edges meet at reflex / non-reflex angles: `SHARP` / `PATCH` /
  `ARC`, spread by `spread`. **Now documented to implementable depth in §8.9**:
  the reflex/non-reflex sector classification (§8.9.1), the outer miter at a
  `s ≥ 3` reflex junction with its `PATCH`/`ARC` boundvert additions and
  neighbour-plane repositioning (§8.9.2), the inner miter at non-reflex sectors
  (where `PATCH` ≡ `ARC`, §8.9.3) and its `spread` placement (§8.9.4), the
  circular miter profile and how the [V-ADJ] grid spans it (§8.9.5), and the
  per-sector count deltas (§8.9.6). It rides the [V-ADJ] fill (the `CUTOFF` fill
  forces sharp miters); the general non-symmetric / general-valence grid it
  inherits is now distilled (§8.5.5.5), profile-grid variants included
  (§8.5.5.5(f)); what is outstanding is its loopmesh implementation, and — the one
  place [M] and the profile grids genuinely still meet — the square grid's arc- and
  patch-sector centreline seeds ((f.5)'s scope note).
- **`clamp_overlap`.** Reduce the effective offset so adjacent bevels (or the two
  ends of one bevel) never collide. **Documented for the single-segment
  vertex-bevel regime in §4.4** (the global collision-offset clamp and its
  relationship to §4.1's per-edge overshoot guard); the edge-bevel collision
  geometry (where the per-side `offset_l`/`offset_r` split and a face-spanning
  collision also enter) remains part of the edge-bevel stub above.
- **`loop_slide`.** Prefer sliding new verts along existing edge directions over
  enforcing even offsets at irregular junctions. **Documented to implementable
  depth in §8.8**: the silhouette-leg classification and single-leg firing
  condition (§8.8.2), the meet-on-the-leg-then-average placement (§8.8.3), the
  recorded flank-sine ratio feeding the width pass (§8.8.4), the irregular-junction
  observability regime (§8.8.5), and the [P]-only dependency (§8.8.6). It is
  realised at `segments = 1` on the landed §7.6.2 junction meet-point, **not**
  blocked on the multi-segment vmesh fill — the sibling of [W] (§8.7.5).
- **`material`.** *No longer an §8 stub at all — listed here only so a reader
  scanning this list does not go looking for one.* The per-face material rule is
  **documented in §6.6**, and it is **two independent stages**, not two regimes:
  *stage 1* copies the donor's **whole per-face block** onto the new face iff a
  donor face is supplied to the mint, whatever `material` is; *stage 2*
  independently overwrites **only** that block's material-slot field iff
  `material >= 0`. The sign of `material` decides nothing about whether the
  inherit happens. The **donor** question — the only genuinely per-fill part — is
  answered for every fill this guide distils: the positional rules and their one
  primitive (§6.6.1), the deterministic tie-break that displaces them at an
  interpolation seam (§6.6.1.4), the one fill that supplies **no** donor and so
  lands on the layer defaults (the §8.3 CUTOFF fill, both its cut faces *and* its
  bottom face — §6.6.1.3), and the full new-face-kind table including the
  multi-segment profile strip, the ADJ grid, the centre n-gon and both miter fills
  (§6.6.2). The value rule is segment-count-independent by construction, so there
  is no "multi-segment `material`" extension outstanding.
- **`mark_seam` / `mark_sharp`.** Propagate the seam / sharp edge flags across
  the new bevel geometry. The per-edge seam / sharp flow for the
  **single-segment** bevel is **documented in §6.7**: the flags ride the
  unconditional §6.5-style attribute copy onto the new edges (so the parameters
  are inert for vertex bevel and isolated single-edge bevel, §6.7.2 / §6.7.3),
  and `mark_seam` / `mark_sharp` add the contiguity-bridging of the flag across
  a multi-edge junction's bridging segments (§6.7.4). The **multi-segment**
  extension — each bridged span a run of `segments` outermost-ring profile-chain
  edges, with mechanism (1) still on the two outer longitudinal edges and, at a
  terminal, on the far-end cross-section chain, which is the absorbing face's corner
  run and is therefore flagged **iff both of the terminal's unbeveled legs are
  flagged** (inert in the usual, and in every pinned, configuration — §6.7.5.4's
  terminal bullet) — is now **documented in §6.7.5**, including the
  **miter-crossing** for both single-face (§6.7.5.4 cases (1)–(3)) and multi-face
  (case (4)) reflex miters. The rule there: a miter **splits** its sector's
  boundvert, so the sector's rebuilt face gains a **corner run** whose edges are
  the miter's fill chain, and that chain inherits the seam / sharp bit under
  mechanism (1)'s unconditional §6.7.1.1 AND — flagged when both of the face's
  beveled-vertex-incident original edges are flagged, **with the parameter off as
  well as on**. Single-face reflex ⇒ both flanks are the beveled edges, so two
  flagged flanks light the fill; multi-face reflex ⇒ the unflagged absorbed legs
  break the AND and the fill stays inert. Case (5) states the **criterion** under
  which a miter desynchronises mechanism (2)'s ring walk — a bridge span whose ring
  path enters a split sector — and pins it in **two** instantiations: a narrow span
  at an inner miter (case (6)) and a long span at an outer miter. This closes the
  last §6.7 miter-crossing gap.
- **`harden_normals` / `face_strength_mode`.** Shading-only: adjust split-normals
  and tag a per-face strength value for the weighted-normal modifier. **Now
  documented to implementable depth in §8.10**: the shared new-face-kind taxonomy
  the post-pass keys on, the `face_strength_mode` kind→strength map and the
  nested `NONE`/`NEW`/`AFFECTED`/`ALL` mode gate (§8.10.1), and the
  `harden_normals` loop-normal-space writeback — which loops are hardened and to
  what world normal, the long-edge distinction, and the custom-split-normal
  precondition (§8.10.2). No topology change; independent of the patch machine.
- **Per-element bevel weights.** The per-vertex (`bevel_weight_vert`) and per-edge
  (`bevel_weight_edge`) weight customdata layers that scale the effective `offset`
  locally per beveled element. **Documented to implementable depth in §8.7**: the
  two layers, the `use_weights` gate and its asymmetric present-vs-absent defaults
  (`1.0` when gating off, `0.0` when on but the layer is missing, §8.7.2), the
  `effective = resolved · weight` prescale at both `affect` sites (§8.7.3), the
  range / clamp conventions and `clamp_overlap` interaction (§8.7.4), and the
  **segment-count-independence** finding — [W] takes full effect at `segments = 1`
  on the landed §4 / §7.6.2 placement paths, with no dependence on the
  multi-segment vmesh fill (§8.7.5). What remains is **not** an algorithm gap but
  an invocation-path one: the operator slot form hard-wires the gate off, so the
  weight layers are unreachable through it (§8.7.6) — the A/B scaffold is blocked
  on a weight-honouring binding, not on the patch machine.

### 8.5 [V-ADJ] Adjacency-grid vmesh fill (`vmesh_method == ADJ`) — the forced `segments = 2` 3-way case

`ADJ` is the **default** vmesh method: instead of slicing the corner off flat
(`CUTOFF`, §8.3), it **rounds** it with a subdivided **adjacency grid** — the
rounded fillet most users expect from a bevel. Over the *same* [P] boundvert ring
(§8.2.1) and the *same* [S] profile chains (§8.2.2 / §8.3.6) the cutoff consumes,
ADJ tiles the corner *interior* with a quad grid that blends the arriving profile
strips into a smooth dome.

**Precondition, shared with cutoff: the ring has three or more boundverts.** ADJ
fills a corner only when `n >= 3`. A **two-boundvert** ring — a valence-3 terminal
(§8.3.0.1) or a **two-beveled-edge junction** (`s == 2`, §8.3.0.3) — gets **no
grid, no centre vert, and no fill face** at any `segments`; its two boundary arcs
are **welded** into one shared chain that both arriving strips terminate on, and
the corner closes with no interior. Declining to fill there is correct — but
declining *without welding* leaves a `2 × segments`-edge hole, which is not.
§8.3.0.3 is the spec for that case, and it is the same spec cutoff obeys: `n == 2`
is the one corner where `ADJ` and `CUTOFF` are **bit-for-bit identical**.

This subsection distils ADJ to implementable depth **only for the simplest forced
case**: the **default-profile, `segments = 2`, 3-way junction** (the cube corner,
edges {0,1},{0,3},{0,4} at vertex 0). There the grid is small and
combinatorially **forced** — there is no interior triangulation or relaxation
freedom — so it is strictly A/B-comparable (§8.5.4). The steps beyond it are
distilled in §8.5.5: **larger `segments` at the same symmetric cube corner** (the
cubic subdivision-then-snap, §8.5.5.1–§8.5.5.4) and then the **general
non-symmetric / general-valence corner** (the centre-fullness + subdivision
relaxation stencil, §8.5.5.5). Both have non-unique interiors ⇒ Tier-2 invariants
(§8.5.5.6 / §8.5.5.7). The profile-grid variants — curved exponent, square,
square-in and pipe — are §8.5.5.5(f), with a worked numeric oracle at §8.5.5.8.

**The `seg = 1` degenerate.** The single flat patch face of §7.6.3 is the
`segments = 1` collapse of this machine: at one segment the chains are just their
two ring endpoints, the grid has no interior, and the "fill" is one polygon
spanning the ring. Everything below reduces to that when `segments = 1`.

#### 8.5.1 The tri-corner special case (what makes the cube corner forced)

A 3-way junction whose three sectors are **symmetric and equal-offset** — the
defining shape of the cube corner — is filled by a dedicated **tri-corner**
construction rather than the general relaxation. The trigger conditions, all of
which the default-profile equal-offset cube corner meets, are:

- the junction has exactly **3 boundverts** (`s == 3`);
- all three beveled edges carry the **same offset** (within tolerance);
- the corner is a genuine convex octant — the three beveled edges' dihedral
  angles sum to roughly `3·(π/2)` (a right-angled corner), and none is so flat or
  so folded that the corner degenerates;
- `affect == EDGES` (the tri-corner snap is an edge-bevel construction) and the
  profile is the default superellipse family (not a custom curve).

When these hold, the fill is built in a **canonical unit frame** and mapped into
the actual corner, which is exactly why it is forced: the connectivity is fixed
by the construction, independent of the corner's precise geometry.

**The unit frame.** Build the grid first for the **unit sphere octant** — the
corner with its three boundverts at the axis points `(1,0,0)`, `(0,1,0)`,
`(0,0,1)` and its profile arcs the quarter-circles on the three coordinate
planes. The unit octant's sphere is centred at the **unit origin**, so the origin
is the frame's *sphere centre*, not its corner: the corner of the unit frame — the
point the three axis points "round off" — is the unit body-corner `(1,1,1)`. The
map into the real corner must respect that. It sends the three axis points to the
three real boundverts `B_0, B_1, B_2`, the unit origin to the **corner sphere's
centre `c`** (§8.5.5.3), and hence the unit body-corner to the junction vertex `v`:

```text
   unit_to_corner : (1,0,0) -> B_0
                    (0,1,0) -> B_1
                    (0,0,1) -> B_2
                    (0,0,0) -> c        // the corner sphere's CENTRE, not v
                    (1,1,1) -> v        // implied by the three above
```

This is a single 3-D affine map (a "unit-cube map": the three axis directions map
to the three `c→B_k` directions, composed with the translation taking the unit
origin to `c`). The `(1,1,1) -> v` row is not an extra condition — it *follows*
from the other four for the equal-offset right-angled corner, because
`c = v + offset·(d_a + d_b + d_c)` and each `B_k − c` is `−offset` times one of the
inward edge directions, so the three axis images sum back to `v − c`. Keeping this
row in view is the cheapest way to catch the natural mis-statement
`(0,0,0) -> v`, which would put the unit sphere's centre *at the corner* and so
place every grid vert (the apex included) at twice its true distance from `v`.

Every grid vert is placed in the unit octant and then run through this one map.
Because the map is shared by all grid verts, the grid's *connectivity* never
depends on the corner's exact shape — only its *positions* do. And because the map
carries the unit sphere onto the corner sphere of §8.5.5.3, every unit-octant point
that lies on the unit sphere lands, exactly, on the surface §8.5.5.3 snaps to —
which is what makes §8.5.5.6's invariant (2) (superellipsoid membership) *true* of
this construction rather than merely asserted alongside it.

#### 8.5.2 The unit-octant grid at `segments = 2`

The grid is indexed by a triple `(i, j, k)`:

- `i` — which sector / boundvert, `0 … s−1` (here `s = 3`);
- `j` — the **ring index**, `0 … floor(segments/2)`; for `segments = 2`,
  `j ∈ {0, 1}`;
- `k` — the **segment index along that sector's profile chain**, `0 … segments`;
  for `segments = 2`, `k ∈ {0, 1, 2}`.

Index `(i, 0, k)` is the boundary: `(i, 0, 0) = B_i` (a ring boundvert),
`(i, 0, segments) = B_(i+1)` (the next boundvert), and `(i, 0, 1)` is the lone
interior chain vert of sector `i` — the **[S] arc sample at the 45° point**
(§8.3.6), placed in the unit octant as the midpoint of the quarter-circle arc on
that sector's coordinate plane, i.e. the normalized `(axis_i + axis_(i+1))/√2`
direction snapped onto the unit sphere.

Index `(i, 1, 1)` is the **interior / apex** vert at the centre of the octant. In
the unit frame it starts at the symmetric body-diagonal point
`(1/√3, 1/√3, 1/√3)` and is then **snapped onto the superellipsoid** (the
unit-octant surface for the active profile `r`; for the default `profile = 0.5`,
`r = 2`, that surface is the unit sphere, and `(1/√3, 1/√3, 1/√3)` already has unit
norm, so the apex sits on the sphere along the body diagonal). At `segments = 2` no
Catmull-Clark subdivision is needed — the `segments = 2` control grid **is** the
final grid — so this apex placement is closed-form, not the output of a relaxation
loop.

*Cross-check against §8.5.1's map.* Running the unit body-diagonal point through
`unit_to_corner` (origin → `c`, body-corner `(1,1,1)` → `v`) puts the apex at
`c + (1/√3)·((B_0 − c) + (B_1 − c) + (B_2 − c))` = `c + R·normalize(v − c)`, which
is precisely §8.5.5.3's closed form for the apex — the two derivations agree
because the map carries the unit sphere onto the corner sphere. (Had the map sent
the origin to `v` instead of to `c`, this would land the apex at `2·offset` from
`v` along the diagonal instead of the correct `(√3 − 1)·offset ≈ 0.732·offset`;
see §8.5.1.)

**The forced equivalences.** The three sectors' grids **share** verts along their
seams, and this sharing is what makes the interior a single welded apex rather
than three separate centres. The equivalences for `segments = 2`, `s = 3` are:

- `(i, 0, 0)` of sector `i` **is** `B_i` — the ring boundvert, shared with the
  previous sector's `(i−1, 0, segments)` end (consecutive chains share their
  shared boundvert);
- the seam vert `(i, 1, 0)` of sector `i` **is** `(i−1, 0, 1)` — the previous
  sector's lone interior chain vert — so adjacent pinwheel quads share their seam
  edge rather than mint a duplicate;
- the three apex verts `(0, 1, 1)`, `(1, 1, 1)`, `(2, 1, 1)` are **one welded
  vertex** — the single central apex all three sectors' quads meet at.

So the distinct new verts the grid mints, beyond the [P]/[S] ring + chain verts,
are exactly **one**: the central apex.

<a id="index-canonical"></a>

**The general equivalence, and the index-canonical representative.** The three
bullets above are the `s = 3`, `segments = 2` instance of a rule that holds for every
valence and every segment count, and later sections ((f.6), and the relaxation
stencil of §8.5.5.5) need it in general. Write `h = ⌊segments/2⌋` and let the index
range be `i ∈ [0, s)`, `j ∈ [0, h]`, `k ∈ [0, segments]`. Then:

```text
   (i, j, k)  ==  (i+1, segments - k, j)          when  k > h        // seam forward
   (i, h, k)  ==  (i-1, k, h)                     when  segments even, k < h
   (i, h, h)  ==  (0, h, h)   for every i         when  segments even  // the apex
```

The first rule is the sector seam: past the halfway point of sector `i`'s chain, the
index is really a *ring* index of sector `i+1`. The second is the same seam read from
the other side, at the one row (`j = h`) an even segment count puts exactly on it.
The third welds the apex.

A triple that is not rewritten by any of these is **index-canonical** — the unique
representative of its equivalence class:

```text
   segments odd:    j <= h  and  k <= h
   segments even:  (j <  h  and  k <= h)   or   (i == 0 and j == h and k == h)
```

Every construction in §8.5.5 computes positions **only at index-canonical triples**
and then copies each value out to the rest of its class; a rule that writes a
non-canonical triple directly is a rule that will be overwritten, and a post-pass
that visits every triple rather than only the canonical ones applies itself twice to
some verts and once to others. Both are silent divergences, and both are easy to
write. (This sense of "canonical" is about the *index*, not about mesh isomorphism —
compare the "combinatorially canonical" of §8.3.5 / §8.5.4, and the canonical form of
§9, which are unrelated.)

#### 8.5.3 The faces: one quad per sector, meeting at the apex

With `segments = 2` (`floor(segments/2) = 1`, even, no centre n-gon), each sector
contributes **one quad**, walking the unit cell `j ∈ [0, 0]`, `k ∈ [0, 0]`:

```text
   sector i's quad corners (segments = 2):

      (i, 0, 0) ---- (i, 0, 1)
          |             |              (i,0,0) = B_i  (ring boundvert)
          |    quad     |              (i,0,1) = sector i's interior chain vert
          |             |              (i,1,1) = central apex (shared by all 3)
      (i, 1, 0) ---- (i, 1, 1)         (i,1,0) = the SHARED seam vert with
                                                  sector (i−1): it equals
                                                  (i−1, 0, 1), that sector's
                                                  interior chain vert
```

Concretely each quad's four corners are: the boundvert `B_i`, sector `i`'s
interior chain vert, the central apex, and sector `i−1`'s interior chain vert
(the seam vert shared with the neighbour). Three sectors give **three quads**, all
sharing the one central apex, each sharing one edge (`B_i`→apex via the seam vert
chain) with each neighbour. This is a tidy three-quad "pinwheel" closing the
corner — the rounded analogue of the cutoff's three-cut-face apex (§8.3.4),
except the faces are the quad grid cells, not flat cut polygons, and the apex sits
*on the rounded surface* rather than pushed down into the solid.

The quads are wound so each shares its boundary chain edges with the arriving
multi-segment strips (§8.3.0) at radial count 2 (the manifold join of §5.1 /
§7.6.3), and adjacent quads share their seam edges — the same
share-don't-duplicate discipline as everywhere else (no edge minted twice).

**Count for the scaffolded case.** At the cube corner, `segments = 2`, three
beveled edges: the junction's ADJ fill adds the central apex vert and the three
pinwheel quads, on top of the boundvert ring, the per-edge multi-segment strips,
and the three through-strip terminals (§8.3.0.1 — the valence-3 terminals still
take **no** fill face, exactly as for cutoff). The whole operation grows the
cube's 8 V / 12 E / 6 F to **20 V / 33 E / 15 F** (these totals are the
`bms_bevel` oracle's, not hand-derived here; §8.5 does not break the V/E/F delta
down per structure — strip vs ring vs pinwheel contributions are not separately
reconstructable from this section — and the canonical A/B compares the full mesh,
so the totals serve only as a structural backstop).

#### 8.5.4 When ADJ is combinatorially canonical (strict A/B) — the cube corner is

Unlike the general adjacency grid (whose interior the relaxation can place and
triangulate in more than one valid way, §8.5.5), the `segments = 2` tri-corner
fill is **fully forced**:

- the connectivity is the three-quad pinwheel of §8.5.3 — fixed by `s = 3` and
  `segments = 2`, with no interior triangulation or subdivision choice;
- the one new vert (the apex) is placed closed-form (the snapped body-diagonal
  point, §8.5.2), not by an iterative relaxation whose stopping point is an
  implementation detail;
- the boundary it spans is the [P] ring (§8.2.1) and the [S] arc chain (§8.3.6),
  both numerically determined.

So two correct ADJ fills of this case are **isomorphic**, not merely both-valid,
and the **full** canonical form (topology + position, §9) pins it strictly against
the oracle — no boundary-ring-only or invariant-only comparison is needed. This is
the same forced-interior regime the cutoff 3-way collapse enjoys (§8.3.5); the
position half of the comparison again requires [S]'s arc sample (a straight-chord
candidate matches the topology but lands the interior chain vert — and therefore
the apex that averages toward it — in the wrong position bucket).

This case is pinned by the A/B scaffold
`bevel_edge_multisegment_adj_three_edge_junction_cube_corner` (with its contrast
`bevel_edge_multisegment_adj_differs_from_cutoff_three_edge_junction_cube_corner`):
`s == 3`, `segments == 2`, default superellipse, sharp miter, so the interior is
forced and the full canonical form pins it against `bms_bevel`.

#### 8.5.5 The general adjacency grid — larger `segments` and non-symmetric corners

§8.5.1–§8.5.4 pinned the **forced** `segments = 2` tri-corner: one closed-form
apex, three pinwheel quads, no interior freedom. This subsection lifts that to
**larger `segments` at the same symmetric 3-way cube corner** (valence 3, equal
offsets, default circular profile): the rounded octant becomes a *subdivided*
grid, built by **cubic (Catmull-Clark-style) subdivision of the `segments = 2`
control net followed by a snap onto the superellipsoid**, with the even/odd
centre parity of §8.2.3 deciding whether the grid closes on a welded apex vertex
or a central n-gon.

Unlike the `segments = 2` case, the interior here is **not** combinatorially
forced: the subdivided / resampled interior positions, and (for non-power-of-two
targets) the interpolation kernel, are a legitimate implementation choice, so two
correct fills can be non-isomorphic. This case therefore reaches parity on
**Tier-2 invariants** (`bevel_vmesh.md`), not strict isomorphism — see §8.5.5.6.

**Scope.** §8.5.5.1–§8.5.5.4 distil the **symmetric equal-offset 3-way cube
corner** at larger `segments`, default circular profile (`profile = 0.5`, the §8.6
sphere), where the corner admits the closed-form sphere snap (§8.5.5.3). §8.5.5.5
then lifts the same machine to the **general non-symmetric / general-valence
corner** — irregular boundvert rings, valence `s` other than 3, and corners with
no orthonormal frame — by replacing the closed-form sphere with a *centre-fullness
blend* and a *finite subdivision-relaxation stencil*. §8.5.5.5(f) then covers the
**profile-grid variants** that a non-circular exponent selects: the general-`r`
**unit-octant** cube-corner grid (which is what a *curved* `profile` actually
runs — the circular sphere-snap is a special case of it, not the other way round),
the **square** and **square-in** grids, the **pipe**, and the full `fullness` law
with its coefficients. §8.5.5.8 works the curved cube corner numerically end to
end. One named facet of the [V-ADJ] fill is still open — the square grid's arc- and
patch-sector centreline seeds (§8.5.5.5(f.5)'s scope note) — and nothing else.

##### 8.5.5.1 The control net and refinement by subdivision

The starting point is the `segments = 2` tri-corner grid of §8.5.2 / §8.5.3,
treated as a coarse **control net**: a small quad mesh of the three boundverts
(the axis points of the unit octant, §8.5.1), the three 45° arc samples (one
interior chain vert per sector), and the single body-diagonal apex — three quads
meeting at a valence-3 centre (the §8.5.3 pinwheel).

The control net already *is* a `segments = 2` grid, and each subdivision round
doubles the segment count (`2 → 4 → 8 → …`). So to reach a target
`segments = 2^m` requires `m − 1` rounds — in general `⌈log₂(target / 2)⌉` rounds
(target `2 → 0` rounds, `4 → 1`, `8 → 2`), matching §8.5.5.5(c). Each round
refines the quad mesh by the standard Catmull-Clark stencil:

- **Face point.** For each quad, a new point at the average of its four corners.
- **Edge point (interior).** For each interior edge, the average of its two
  endpoints and the two adjacent face points — `(a + b + f_left + f_right) / 4`.
- **Vertex update (interior).** Each existing interior vertex of valence `n` moves
  to `(f_avg + 2·e_avg + (n−3)·v) / n`, where `f_avg` is the mean of the adjacent
  face points and `e_avg` the mean of the adjacent edge midpoints. (The valence-3
  centre uses `n = 3`, where the `(n−3)·v` term vanishes: `centre' =
  (f_avg + 2·e_avg) / 3`.)

Two boundaries are treated specially, because the patch boundary is shared with
structure outside the corner grid and must not be smoothed away from it:

- **The three profile-chain arcs** (the `(i, 0, k)` boundary, §8.5.2) are *not*
  refined by the generic boundary stencil. Instead, **after each doubling round**
  the boundary of the refined grid is **re-set directly from the [S] profile
  sampler** (§8.6) at the round's own *doubled* resolution `N = 2^(r+1)`:
  `N + 1` even-arc-length samples along each sector's cross-section. So the
  boundary the grid *carries while it is being subdivided* is exactly on the
  profile arc, at the resolution `N` of the round that just ran.

  **This is a statement about the grid's working resolution `N`, not about the
  chain the fill finally emits.** When `N` overshoots the target `segments`, the
  emitted rim is read back off this `N`-resolution polyline **by chord fraction**
  (§8.2.2.1.1 step 3), which lands it on a *chord* — strictly inside the curve —
  and only the closed-form tri-corner cap projects it back out (§8.2.2.1.1
  step 4). See §8.2.2.1.1 for what the emitted rim actually is; the pinning
  described here is what supplies that rule's *source* polyline `Q_m`.
- **The three boundverts** (the ring corners) are fixed points: the §7.6.2
  meet-points, segment-count-independent (§8.2.1). Subdivision never moves them.

The interior face / edge / vertex rules smooth the inside of the octant; the
boundary re-sampling pins its rim. After `r` rounds the grid has `2 · 2^r =
2^(r+1)` segments per chain — so `r = ⌈log₂(target / 2)⌉` rounds reach
`segments = target` for any power-of-two target.

##### 8.5.5.2 Reaching a non-power-of-two segment count

Pure doubling only reaches `segments ∈ {2, 4, 8, …}`. For any other target (e.g.
`segments = 3`), refine to the nearest power-of-two resolution **at or above** the
target — call it `N` — then **resample** the dense grid to exactly `segments + 1`
samples along each of the grid's two parametric directions. The resample reads the
fine grid at fractional `(j, k)` grid coordinates and interpolates — linearly or
cubically (Catmull-Rom) along each direction.

The interpolation kernel is the **implementation freedom** that makes the interior
non-unique: linear and cubic resampling place the interior grid verts at slightly
different points, both valid roundings of the same corner. This is precisely why
the larger-`segments` interior is Tier-2 (§8.5.5.6) rather than strictly
isomorphic.

> **Carve-out: the `j = 0` boundary row is *not* part of this free resample.** The
> paragraph above is about the grid's **interior**. The `k` parametric direction *is*
> the profile-chain boundary chain, and the boundary row of the grid is emitted by the
> **deterministic** chord-fraction read-back of §8.2.2.1.1 (steps 1–3, off the same
> `N`-resolution source polyline), followed on this tri-corner path by the §8.5.5.3
> snap (step 4). There is **no kernel freedom on the rim**: a bilinear / Catmull-Rom
> free-choice read-back of the `j = 0` row is a **hard A/B failure**, not Tier-2 noise
> (§8.5.5.7's "two different things are called 'the resample'"). Apply the free kernel
> to `j ≥ 1` only.

##### 8.5.5.3 The superellipsoid snap

Subdivision and resampling both *shrink* the surface inward (a smoothing pass
pulls verts toward the centroid; a chord-fraction read-back lands on a chord, not
on the curve), so the rounded shape is restored by a final **snap**: every grid
vert — **interior *and* emitted boundary** — is projected back onto the corner's
superellipsoid.

Two scope facts about this step, both load-bearing and both oracle-pinned
(§8.2.2.1.1's read-out table):

- **It runs last.** The snap is applied *after* the boundary down-resample of
  §8.2.2.1.1 step 3, and it is what step 4 of that rule invokes. Order matters:
  resample-then-snap and snap-then-resample give different rim positions, and the
  oracle emits the former.
- **It exists only on this path.** The closed-form centre `c` and radius `R`
  below are available only to the §8.5.1 **tri-corner** corner (three mutually
  perpendicular equal-offset edges). The general fill (§8.5.5.5) has no such
  surface and performs **no** snap at all — see §8.5.5.5 ("The emitted boundary"). So "is there a
  superellipsoid to snap onto?" and "did we take the tri-corner path?" are the
  same question, and that question is the gate.

For the default circular profile (`r = 2`, §8.6.2) the superellipsoid is the
**sphere** of the §8.5.2 corner frame — centre `c` and radius `R`. For the
symmetric equal-offset cube corner these are closed-form:

```text
   c = v + offset · (d_a + d_b + d_c)      // d_* = unit inward edge directions
   R = offset
```

For the orthonormal cube corner the three `d_*` are mutually perpendicular, so `c`
is the corner vertex pushed in by `offset` along each axis and `R` is exactly
`offset` — every boundvert, chain sample, and interior grid vert sits at distance
`offset` from `c`. The snap is the radial projection

```text
   snap(p) = c + R · normalize(p − c)
```

For a general profile exponent `r` the same step projects onto the superellipsoid
`|x|^r + |y|^r + |z|^r = R^r` in the corner frame (the radial projection in the
superellipsoid metric) — but the projection **branches on `r`**, and the branches are
not each other's special cases: the circular one above is an *unclamped* normalise,
the general one clamps first, and the square exponents don't use a norm at all. The
full rule, and the unit-octant construction it belongs to, is §8.5.5.5(f.2); this
section stays with the circular case, which is what the rest of §8.5 builds on.

The apex of §8.5.2 is this snap applied to the body-diagonal point:
`apex = c + R · normalize(v − c)` (the §8.5.2 formula), which bulges outward
toward the original corner vertex `v`.

##### 8.5.5.4 The even/odd centre parity at the cube corner

§8.2.3 fixed that the corner *interior* carries a central cap vertex when
`segments` is even and straddles the corner with a central n-gon when odd. At the
3-way cube corner this resolves to:

- **Even `segments` (e.g. 2, 4) — welded apex.** The three sectors' innermost
  samples converge to **one shared vertex**, the snapped body-diagonal apex
  `c + R·normalize(v − c)`. No central face: the innermost quad of each sector
  meets the apex directly, exactly as the `segments = 2` pinwheel did (§8.5.3),
  just one ring further in.
- **Odd `segments` (e.g. 3) — central n-gon.** No vertex lands on the body
  diagonal. Instead the innermost ring is a cycle of `s = 3` verts (one per sector
  seam, surrounding the centre), closed by **one central triangle** (the `s`-gon
  for `s = 3`). All other corner-grid faces remain quads.

Mechanically this is the §8.5.5.2 resampling consequence: an even target keeps a
sample exactly on the centre (the doubling path preserves the valence-3
control-net centre, which snaps to the apex); an odd target's resample lands its
innermost samples *around* the centre, leaving the central `s`-gon hole that one
face closes. The boundvert ring stays `s = 3` verts regardless of parity (§8.2.3)
— only the interior centre differs.

```text
   even segments (welded apex)        odd segments (central n-gon)

        B_0 ___ ___ B_1                    B_0 ___ ___ B_1
          \  |   |  /                        \  |   |  /
           \ |   | /                          \ | _ | /          the central
            \|   |/                            \|/ \|/           triangle (s = 3)
             apex   <- one vertex          ngon  ‾‾‾   <- one face, no vertex
            /|   |\                            /|\ /|\           on the diagonal
           / |   | \                          / | ‾ | \
          /  |   |  \                        /  |   |  \
        B_2 ‾‾‾ ‾‾‾ ...                     B_2 ‾‾‾ ‾‾‾ ...
```

##### 8.5.5.5 The general grid — non-symmetric and general-valence corners

The cube-corner path of §8.5.5.1–§8.5.5.4 leaned on two pieces of symmetry that no
longer hold at a general junction: the **unit-octant control net** (§8.5.1, only a
right-angle equal-offset 3-way corner maps onto it) and the **closed-form sphere
snap** (§8.5.5.3, only an orthonormal corner has a sphere of radius `offset` to
snap onto). A general corner — valence `s ≠ 3`, unequal boundvert spacing, oblique
(non-right-angle) edge frame, or a **reflex** ring whose one sector sweeps
`> 180°` (§7.6.6; its dihedral fold always fails the §8.5.1 tri-corner test, so a
reflex valence-3 ring routes here, not to the closed-form snap) — has neither.
This subsection distils the fill that
covers all of them: a **finite subdivision-relaxation stencil** seeded by a
**centre-fullness blend**, with the profile-chain boundary pinned exactly as
before. It is the *same* coarse-net → subdivide → resample skeleton as
§8.5.5.1/§8.5.5.2, with the closed-form apex/sphere of §8.5.5.3 replaced by the two
general mechanisms below. Like the larger-`segments` cube corner, its interior is
**non-unique ⇒ Tier-2** (§8.5.5.7).

**(a) The general `s`-sided control net.** Build the coarse net at the same
`segments = 2` resolution, but with `s` sectors instead of three. The `s`
boundverts (the §7.6.2 meet-points, §8.2.1) are the coarse-grid corners
`(i, 0, 0)`; each sector's single mid-chain sample (the `segments = 2` interior
profile point, §8.6) is the coarse mid-edge `(i, 0, 1)`; and one shared central
control vertex `(0, 1, 1)` sits over the corner. This is the §8.5.2 layout
generalised from three sectors to `s`: an `s`-quad pinwheel meeting at the centre,
and the `(i, j, k)` sector indexing (with the seam equivalences between
consecutive sectors) carries over unchanged. Nothing here assumes symmetry — the
ring may be irregular and the quads non-congruent.

**(b) The centre-fullness blend (replacing the sphere snap).** With no sphere to
snap onto, the central control vertex is placed by blending between the
**centroid of the `s` boundverts** and the **original corner vertex `v`**:

```text
   centroid = (1/s) · Σ_i boundvert_i
   centre   = centroid + fullness · (v − centroid)
```

`fullness` is a single scalar that controls how far the cap bulges out toward the
original corner: `fullness → 1` reaches `v` (a full, sharp cap), `fullness → 0`
flattens the cap across the boundvert centroid (the limit a flat chamfer /
straight-line profile takes, `fullness = 0`). It is **not** solved per-vertex — it
is a *fit constant* depending only on the profile exponent `r` (§8.6.2), the raw
`profile` scalar, and the segment count (separately for even and odd `segments`),
chosen offline so the resulting cap best approximates the ideal rounded surface.
It is **not** confined to `[0, 1]`: on a bulging profile (`profile > 0.5`) the fit
runs past `1`, seeding the centre *beyond* `v` (§8.5.5.5(f), law **F3**).

For the **circular default** the values are tabulated, and the table does **not**
rise monotonically — it *oscillates* with `segments` parity, even counts sitting
lower than the odd counts that bracket them: `segments = 2 → 0.559`, `3 → 0.642`,
`4 → 0.551`, `5 → 0.646`, `6 → 0.624`. The even/odd split is intrinsic (even and
odd caps close on a welded apex vs a central polygon, §8.5.5.5(e), so their
best-fit fullness differs), which is why a single monotone curve does not fit. The
`segments = 2` entry `0.559` is the one the inner-miter apex of §8.9.5 consumes,
and it is an **exact tabulated constant**, not an interpolated or per-corner
value — every `segments = 2` circular ADJ cap (cube corner or general ring) seeds
its centre with `fullness = 0.559`.

> **The circular table is finite, and it does *not* asymptote.** It runs to
> `segments = 11` and stops (the full eleven entries are in §8.5.5.5(f), law
> **F2**). At `segments ≥ 12` **even the circular profile** falls through to the
> general linear-regression law **F3** — which lands near `0.5987` (even) /
> `0.5777` (odd), *below* every table entry from `segments = 5` up. An
> implementation that extrapolates the table's trend past its end (e.g. "large odd
> counts settle toward ≈`0.647`") diverges from the oracle at `segments ≥ 12` by
> ≈`0.07` of fullness — a real cap-position error, not Tier-2 noise. Evaluate
> **F2** on `1..=11` and **F3** everywhere else; do not interpolate, do not
> extrapolate.

For **every other exponent** — including a curved `r ∉ {1, 2}`, the square and
square-in exponents, and the circular exponent past `segments = 11` — `fullness`
is a linear function of the raw `profile` scalar with a small segment-count term
and a separate even/odd fit. The exact coefficients are §8.5.5.5(f), law **F3**;
they are not reproduced here so there is one place to correct them.

A **custom profile** instead measures the average sampled profile height and seeds
the centre from `v` reflected through the centroid, then moves it back toward `v`:
`centre = (2·centroid − v) + 2·fullness·(v − centroid)`, because a tabulated curve
has no analytic sphere to fit (law **F1**). The fullness centre is the *only* extra
degree of freedom the general fill introduces over the cube corner; everything else
is the boundary plus the stencil.

**(c) The subdivision-relaxation stencil.** From the coarse net, reach the target
by repeated **cubic (Catmull–Clark-style, Sabin-modified) subdivision**, doubling
`segments` each round until `segments ≥ target`; a non-power-of-two target is
finished by one resample pass (d). Each round is a single local averaging pass —
this is a *finite, deterministic* relaxation, not an iterate-to-tolerance smooth:

- **Boundary (the profile chains): pinned *at the round's own resolution*.** After
  each round the chain boundary `(i, 0, k)` is re-set directly from the [S] profile
  sampler (§8.6) at that round's **doubled** resolution `N` — so the boundary the
  grid carries *while subdividing* is exactly on the profile curve at resolution
  `N`, the fixed (Dirichlet) condition the interior relaxes against.

  **This pins the grid's working rim at `N`; it does not describe the chain the
  fill emits.** When `N` overshoots the target `segments` (i.e. always, except at
  `segments ∈ {4, 8, 16, …}`), the *emitted* rim is read back off this
  `N`-resolution polyline **by chord fraction** — landing on a chord, strictly
  inside the curve — and on *this* (general) fill nothing projects it back out.
  The emission rule is §8.2.2.1.1 (step 4 and "The emitted boundary" below); what
  the pinning here supplies is that rule's **source polyline** `Q_m`. Do not read
  this bullet as "the emitted rim is the raw profile sample at `segments`".

  (For the *input* to the interior stencil the chain
  copy is passed through the three-tap mask
  `cur += −(1/6)·(prev − 2·cur + next)`. Expanded, the three weights are
  `(−1/6, +4/3, −1/6)` — the discrete Laplacian **subtracted** (coefficient
  `−1/6`), a mild curvature *sharpening*, **not** the `(1/6, 2/3, 1/6)` B-spline
  smoothing average. The weights sum to `1`, but the centre coefficient is
  `4/3 > 1` with **negative** neighbour weights, so the tap pulls the sample a
  sixth of the way *away* from the mean of its two chain neighbours (accentuating
  the chain's curvature rather than flattening it). The sign is load-bearing: the
  `+(1/6)` smoothing variant shifts the worked inner-miter apex of §8.9.5 off the
  oracle (it lands `0.85378` instead of `0.85982`). The mask changes only the
  **stencil input** — the boundary row the interior relaxes against — and never
  the boundary row the grid stores; it therefore has no bearing on what the rim is
  emitted as. A custom profile is not masked at all.) The
  boundverts `(i, 0, 0)` never move — they are the
  segment-count-independent §7.6.2 meet-points.
- **Interior face point:** the centroid of a coarse quad's four corners.
- **Interior edge point:** the average of the edge's two endpoints and its two
  adjacent new face points.
- **Ordinary interior vertex (valence 4):** `new = E − γ·F + γ·v_old`, where `E`
  is the mean of the four surrounding new edge points, `F` the mean of the four
  surrounding new face points, and `γ = 1/4`. (This is an algebraically equivalent
  restatement of the standard Catmull–Clark vertex point for valence 4 — it equals
  the textbook `(F + 2R + v) / 4`, just written via edge *points* rather than edge
  *midpoints* `R`.)
- **The extraordinary centre (valence `s`):** the central vertex is the lone
  non-valence-4 interior point, and it is the generalisation that lets *any*
  valence close smoothly. Its update uses a valence-dependent weight
  `γ_s` — the **Sabin smoothing weight** for valence `s` (with `β = −γ_s`):

  ```text
   centre' = mean_i(innermost_edge_point_i)
             + (β / (2s)) · Σ_i (the two face points flanking edge_i)
             + γ_s · centre_old
  ```

  Read the index `i` carefully: it ranges over the **`s` edges incident to the
  centre** (a valence-`s` vertex borders exactly `s` edges and exactly `s`
  faces — not `2s`). For each incident edge the sum adds the **two face points of
  the faces flanking that edge**. Because every incident face flanks two of the
  centre's edges, each of the `s` distinct face points is counted **twice** by the
  `Σ_i`; that double-count is deliberate, and the `2s` in the denominator is
  exactly what cancels it — `(β / (2s)) · Σ_i = β · F_centre`, where `F_centre` is
  the *mean* of the `s` surrounding face points. So the term is just the valence-
  generalised face-point average `β·F_centre`, written in a per-edge form.

  With `β = −γ_s`, the update is therefore `centre' = E_centre − γ_s·F_centre +
  γ_s·centre_old`, where `E_centre` is the mean of the `s` innermost edge points.
  At `s = 4` this is exactly the ordinary valence-4 mask above (`E − γ·F + γ·v`
  with `γ = γ_4 = 1/4`), i.e. the standard valence-4 Catmull–Clark vertex update;
  the stencil only departs from it for `s ≠ 4`.

  `γ_s` is chosen so the subdivision *limit* surface is tangent-plane
  continuous at the `s`-valent point — the Sabin / Levin coefficient for filling an
  `s`-sided hole. It is the real root `x` of `x³ + (4k² − 3)·x − 2k = 0` with
  `k = cos(π/s)`, from which `γ_s = (k·x + 2k² − 1) / (x²·(k·x + 1))`. Evaluated
  to the precision an implementation needs (these are the constants the fill
  actually uses, not rounded placeholders):

  ```text
   s = 3 → γ_3 = 0.065247584
   s = 4 → γ_4 = 0.25          (exact)
   s = 5 → γ_5 = 0.401983447
   s = 6 → γ_6 = 0.523423277
  ```

  The `s = 6` value is load-bearing for the inner-miter apex of §8.9.5; using the
  rounded `0.523` instead of `0.523423277` moves that apex by ≈`4·10⁻⁵`
  (`0.85978` vs `0.85982`), above the `10⁻⁵` position-bucket granularity and so
  enough to break the A/B comparison. Where the cube corner used a closed-form
  apex, the general centre uses this stencil.

  **Convergence.** The process is bounded: `⌈log₂(target / 2)⌉` doubling rounds
  (plus at most one resample), each a single linear pass — there is no fixed-point
  iteration and no tolerance. "Convergence" is to the subdivision limit surface as
  rounds → ∞, but the fill stops the moment it reaches the target resolution. The
  pinned boundary makes each round well-posed (the interior is the once-relaxed
  image of a fixed rim plus a fixed centre fullness).

**(d) Non-power-of-two segment counts.** Doubling reaches `segments ∈ {2, 4, 8, …}`
only. For any other target, subdivide to the smallest power of two `≥ target`, then
resample each sector's grid to exactly `target + 1` samples per parametric
direction — interpolating the dense grid (bilinearly within each source quad)
against per-ring arc-length fractions on one axis and profile-arc fractions on the
other. The interpolation kernel is the **interior non-uniqueness** (§8.5.5.2): this
is why the general grid is Tier-2, not strictly isomorphic.

> **Carve-out: the `j = 0` boundary row is *not* part of this free resample.** The
> free kernel applies to the grid's **interior** rows (`j ≥ 1`) only. The `k`
> direction *is* the profile-chain boundary, and the emitted rim is fixed by the
> **deterministic** chord-fraction read-back of §8.2.2.1.1 (steps 1–3), with **no**
> snap on this fill ("The emitted boundary", below). Reading the rim back off the
> dense grid with the bilinear kernel above is a **hard A/B failure**, not Tier-2
> noise (§8.5.5.7). The two things called "the resample" are different rules with
> different licences; keep them apart.

> **The general fill always subdivides at least once, even at `segments = 2`.** The
> round count of §8.5.5.1 (`target 2 → 0 rounds`) is the **closed-form tri-corner**
> count — the three-boundvert symmetric corner whose `segments = 2` grid is the
> direct snap of §8.5.2, with no subdivision. The *general* fill here is structured
> differently: it builds the coarse seg-2 control net (the fullness centre of (b)),
> then **doubles once before testing**, and resamples back to the target whenever the
> doubled resolution overshoots. So the general fill's `segments = 2` output is **not**
> the raw control net — it is the net subdivided once (to 4) by the round of (c) and
> resampled back to 2 by the kernel above. The extra round is what relaxes the
> fullness-seeded centre off its seed toward the subdivision-limit position; it is the
> mechanism behind the inner-miter apex pull-in worked in §8.9.5. (At the even base
> resolution the resample keeps the subdivided centre vertex verbatim, so the apex is
> exactly the once-subdivided centre.)

> **Editor's note — do not re-letter this subsection.** The two bold-titled
> paragraphs that follow ("The centre stencil consumes the *raw coarse* profile
> mids…", immediately below, and "The emitted boundary — resampled, and *not*
> snapped", after (e)) sit **deliberately unlabelled** inside the `(a)`–`(f)`
> sequence, and are cited from §8.2.2.1.1, §8.5.5.3, §8.9.5.1 and §8.9.5.3 **by
> quoted title** (anchors `#raw-coarse-mids` and `#emitted-boundary` below).
> Promoting either to a letter would shift `(f)`, which the `profile` row of the
> parameter table (§4) and the [V-ADJ] rows of `bevel_vmesh.md` cite by letter.
> Cite them by title; leave the letters alone.

<a id="raw-coarse-mids"></a>

**The centre stencil consumes the *raw coarse* profile mids — never the emitted
boundary resample.** The mid-chain samples that feed the single subdivision round —
the `m_i` of the §8.9.5 worked apex, i.e. the coarse `(i, 0, 1)` control points of
(a) — are the **raw** profile points sampled at the coarse `segments = 2`
resolution: one per sector, the sector's single interior profile point (§8.6),
read straight off *that sector's own* profile curve. For a flank sector this is the
**default**-spacing profile point; for an outer-miter arc sector it is the
**miter**-spacing profile point (§8.9.5). Those raw mids are written into the coarse
net *before* any subdivision runs, and the extraordinary-centre stencil (c) sees
exactly them.

The §8.2.2.1.1 chord-fraction resample is a **strictly later, emitted-boundary-only**
step. It runs when the *final* boundary ring is written out — so the emitted rim
coincides with the arriving edge strips (at `segments = 2` this shows up only on
unequal-offset / skewed cells; at any non-power-of-two `segments` it moves *every*
chain, §8.2.2.1.1's two-part gate) — and that emission happens **after** the centre
has already been fixed by (c). The resampled
*emitted* mids therefore never re-enter the centre computation. Feeding them back in
is a **correctness bug, not a Tier-2 rounding**: on the multiface reflex
absorbed-leg driver it displaces the cap apex from the oracle
`(−0.03309, 0.12983, 0.73551)` to `(−0.03228, 0.12925, 0.73572)` — ≈102 quanta,
an order of magnitude past the ≤8-quantum **Tier-2 interior band** that §8.5.5.7
defines and licenses as free. The ordering is the load-bearing rule: **raw coarse mids fix the centre; the
boundary resample only reshapes the emitted rim, and only afterward.**

The converse mistake is just as real and *larger*, so keep the two directions apart:

| what is being written | which mid it takes |
|---|---|
| the cap **centre** (the (c) stencil) | the **raw** coarse `(i, 0, 1)` sample — every ring edge, arc included |
| the emitted **rim** vertex | the **§8.2.2.1.1-resampled** sample — every ring edge, arc included |

Swapping the first row's input for the second's moves the apex ≈102 quanta (above);
swapping the second row's for the first's — i.e. emitting a chain's raw sample
because it "isn't a strip cross-section" — moves the emitted reflex-arc bulge
**≈803 quanta** on the same driver (§8.9.5.1's absorbed-leg trace, and §8.9.5.2's
note). Both are input-selection bugs, not free interior choices. (See §8.9.5.3 for
the stencil expanded in its coarse inputs. Note which way that expansion cuts: the
coefficient on the *mean* of the ring chains' mids is exactly `0.5`, so **half** of
any mid-selection error survives into the apex — the stencil does not damp a wrong
input, it halves its mean. That is precisely how ≈803 quanta of error on one of the
valence-4 cap's four mids becomes the ≈102 quanta of apex error above.)

**(e) Even/odd centre parity, generalised to valence `s`.** §8.5.5.4's cube-corner
parity generalises by the *same* mechanism across `s` sectors:

```text
   even segments (welded apex)          odd segments (central s-gon)

       one shared centre vertex             no centre vertex;
       — the extraordinary point,           the innermost ring is a cycle
       all s innermost sector rings         of s seam verts surrounding the
       meet it directly, no central         hole, closed by ONE central
       face.                                s-gon face (triangle s=3, quad
                                            s=4, pentagon s=5, …).
```

- **Even `segments`** → the `s` sectors' innermost samples coincide at the single
  welded centre vertex (the fullness-placed extraordinary point carried through
  subdivision); **no central face**, every grid face a quad.
- **Odd `segments`** → no sample lands on the centre; the innermost ring is `s`
  seam verts closed by **one central `s`-gon** (the centre face's verts are the
  per-sector innermost samples, and its position averages them). All other grid
  faces stay quads.

The boundvert ring stays `s` verts regardless of parity; only the interior centre
differs. Unlike the cube corner, the welded apex / central polygon position is
*not* a sphere point — it descends from the fullness centre and the subdivision
limit (and, on the even resample path, from the input grid's centre).

<a id="emitted-boundary"></a>

**The emitted boundary — resampled, and *not* snapped.** The general fill
runs the §8.2.2.1.1 chord-fraction boundary resample on **every** ring-edge chain,
exactly as the tri-corner fill does — the resample is a property of the [V-ADJ]
boundary emission, not of any one corner shape. What the general fill does **not**
have is the §8.5.5.3 superellipsoid snap: there is no closed-form sphere here (that
is the whole reason (b)'s fullness blend exists). So step 4 of §8.2.2.1.1 is
skipped and the emitted rim is the **bare chord point** — it lies on a chord of the
source polyline and therefore sits *strictly inside* the profile curve, at cell
radius `< 1`.

That inward offset is **not** a defect and **not** a Tier-2 free choice: it is the
oracle's own emission, and it is what makes the rim of the general cap coincide
with the arriving edge strips, which are resampled by the same rule. Concretely,
on the valence-4 `square_pyramid_tall` apex at `offset = 0.3` (a symmetric,
equal-offset, non-tri-corner ring — it fails §8.5.1 on **valence alone**):

```text
   segments = 3   emitted interior sample: cell radius 0.98299  (inside the curve)
                  distance to the raw even-angle sample ....... 4.877e-3
                  distance to the bare chord resample ......... 1.56e-7   <- the oracle
                  distance to resample-then-curve-snap ........ 4.878e-3
   segments = 5   emitted interior sample: cell radius 0.99537
                  distance to the bare chord resample ......... 2.2e-7    <- the oracle
   segments = 4   no resample runs at all (gate part (i)): emitted == raw
```

So an implementation that emits the **raw** even-angle chain on a general cap at
`segments = 3` is ≈490 position quanta off the oracle on every interior rim
sample — **≈61×** the ≤8-quantum Tier-2 interior band of
§8.5.5.7, and *invisible* to the invariants-only comparison that section licenses
(the raw sample and the resampled one are both plausible rim points; only their
arc position differs). Pinned by
`adj_cap_rim_general_ring_emits_the_bare_resample_unsnapped`.

The three-way summary an implementor should code the gate from:

| cap | resample (§8.2.2.1.1 steps 1–3) | snap (§8.5.5.3 / step 4) | emitted rim lies… |
|---|---|---|---|
| §8.5.1 closed-form tri-corner | yes | **yes** | on the superellipsoid, at a shifted arc angle |
| §8.5.5.5 general ring (incl. every outer-miter cap, §8.9.5.3) | yes | **no** | inside the profile curve, on a source chord |
| either, at `segments ∈ {4, 8, 16, …}` | identity (source == target): no chord resample runs | **tri-corner: identity on the rim.** The snap still *runs* (it is a grid-level step and still moves the interior); it merely leaves the rim where it is, because a raw power-of-two sample is already on the curve. Read "identity", **not** "skipped". **General: no snap exists** — there is nothing to run (no superellipsoid), so this is genuinely "skipped", not an identity | on the profile curve, at the raw even-angle sample |

**(f) The profile-grid variants — non-circular exponents, square / square-in, and
the pipe.** Everything above assumed the *smooth* cap: a subdivision grid whose rim
is a superellipse arc and whose interior relaxes. Three things that assumption
hides, and this part pins all three:

1. the exponent `r` is a **dispatch key**, not just a curve shape — four exponent
   values (`line`, `circle`, `square`, `square-in`) are *snapped to exactly* and
   then compared for **equality** downstream, so getting the snap wrong silently
   routes the whole junction to the wrong fill;
2. at a **cube corner**, the grid is not built in world space at all — every member
   of the tri-corner family (smooth, square, square-in alike) is built in the **unit
   octant** and mapped to the corner once, at the end. For the smooth member that
   means a coarse-centre pre-scale the circular case never reveals (its pre-scale is
   invisible to a radial projection) and a *superellipsoid* snap whose form depends on
   `r`; the two square members skip both and are closed-form;
3. `fullness` — the general ring's only free scalar — has a **piecewise law** with
   four branches and hard-coded regression coefficients (§8.5.5.5(b) states its
   *role*; this part states its *value*).

<a id="adj-dispatch"></a>

**(f.1) The [V-ADJ] fill dispatch — which grid runs.** Every variant shares the
`(i, j, k)` sector indexing of (a) and the boundvert ring of §8.2.1; they differ
only in how the interior is placed. Test **in this order** — the order is
load-bearing, because a junction can satisfy more than one predicate (a square
profile at a pipe corner satisfies both the square and pipe tests, and the square
grid wins):

```text
   1. r == EXP_SQUARE  and  beveled-edge count >= 3  and  segments EVEN
      and  not a custom profile
        -> the planar parallel-offset grid                     (f.5, general ring)

   2. the junction passes the PIPE test
        -> the grid step 4 would have built, post-snapped to the pipe profile  (f.6)

   3. valence 3  and  the tri-corner test FIRES (§8.5.1)
        -> the tri-corner family, itself dispatched on the exponent:
               r == EXP_SQUARE     -> the closed-form three-square grid  (f.5)
               r == EXP_SQUARE_IN  -> the square-in chain layout, which the
                                      degenerate weld then consumes      (f.4)
               otherwise           -> the smooth unit-octant grid        (f.2)

   4. otherwise
        -> the general fullness grid of (a)-(e), seeded by fullness      (f.3)
           ...but this branch is NOT unconditionally the (a)-(e) grid: it re-tests
           the corner first, and
               valence 3  and  tri-corner test NOT REFUSED  and  r != EXP_SQUARE_IN
                 -> back into the tri-corner family above (same exponent dispatch,
                    minus the square-in case, which this shortcut excludes)
```

The **exponent is a dispatch key here, not just a curve shape** — step 3 is a
three-way branch on `r`, and steps 1 and 4 gate on it as well. All of these compare
`r` for **exact float equality** against the snapped values of §8.6.2, which is what
that snap exists for; see (f.1a).

Four subtleties, all easy to get backwards:

- **The tri-corner family is not one grid.** Reaching step 3 does *not* mean the
  smooth octant grid of (f.2) runs: at a square exponent the construction is (f.5)'s
  three closed-form flat unit squares (no subdivision, no snap), and at square-in it
  is (f.4)'s chain layout. An implementation that codes step 3 as "build the octant
  grid" silently builds a *smooth* cap at `r = 1e4` — a different object from three
  flat squares, and one whose numerics are dubious besides (see (f.2)'s snap).
- **…but the flat chamfer is not one of the exceptions.** `r == 1.0` is *not* a
  closed-form arm of step 3: it falls through to `otherwise` and builds the smooth
  octant grid like any other curved exponent, merely with a degenerate target
  surface (the plane `u_x + u_y + u_z = 1`). Only the two *square* sentinels leave
  the grid. This is A/B-verified against BMesh at the cube corner — the
  `flat_chamfer` arms of §8.5.5.8 — so resist the symmetry argument that a flat
  profile "obviously" deserves a planar closed form here the way it does in the
  general ring's `fullness` law (F2, (f.3)).
- **Square-in routes *through* the tri-corner branch, and what it builds is the
  weld, not a discarded grid.** The chain layout of (f.4) is what step 3 constructs
  for it (in octant coordinates, then affinely mapped to the corner like any other
  tri-corner grid); the weld then reads that layout and emits the corner's faces
  directly. Nothing smooth is built and thrown away. Do not "fix" this by routing
  square-in to the general fullness grid: a square-in corner has **no interior grid
  at all**, and the general grid would invent one.
- **The tri-corner predicate is three-valued** — *fires* / *doesn't apply* /
  *refused* — and the two negative answers are **not** interchangeable.
  *Refused* means any of: unequal offsets among the beveled edges; an edge whose
  signed face angle folds past roughly `3π/4` (**135°**, not a right angle — the
  corner is allowed to be a good deal sharper than orthonormal before the
  construction gives up); an **in-plane edge count mismatch** — counting an edge as
  in-plane when its signed face angle is within `π/4` of flat, the count must come to
  exactly `edge count − 3`, so a junction with four edges must have exactly one flat
  passenger, and a junction whose non-corner edges are *not* flat is refused; or a
  total-angle deficit (the signed dihedral angles must sum to within `π/4` of `3π/2`
  — `π/16` at a square exponent). A refusal sends the junction to the general grid —
  and, crucially, is the one answer step 4's internal shortcut also honours.
  *Doesn't apply* means the ring is a valid three-sector octant but the junction
  carries extra unbeveled in-plane edges, so the *edge* count exceeds three. That
  answer still lands on the **tri-corner** family, via step 4's shortcut: the
  construction only ever reads the three boundverts and `v`, and an in-plane
  passenger edge changes neither. Collapsing the two negatives into one boolean and
  sending "doesn't apply" to the general grid is a silent divergence on exactly the
  fixtures that carry an in-plane edge through the corner.
- **A custom profile never takes the tri-corner family at all.** The predicate
  refuses it outright (the superellipsoid snap has no meaning for a hand-drawn
  curve), and step 1 excludes it too — so a custom profile always lands on the
  general fullness grid, or on the pipe post-pass over it.

Also: the square-profile tri-corner test tightens its own total-angle tolerance (the
sum of the junction's signed dihedral angles must sit within `π/16` of the `3·π/2`
an orthonormal corner carries, versus `π/4` for every other exponent). A square
profile is far less forgiving of a corner that is only *approximately* orthonormal,
because its grid is three flat planes that would visibly kink.

<a id="exponent-dispatch-key"></a>

**(f.1a) Why the exponent snap has to be exact.** The snap itself — its four
distinguished exponents, its gates, and its tolerance windows — is stated once, in
§8.6.2 ("Discrete snapping near the special exponents"), and is not restated here.
What (f) adds is the **consequence**:

- the [V-ADJ] dispatch above compares `r` for **equality** at four gates spread over
  three of its steps (`== EXP_SQUARE` in steps 1 and 3, `== EXP_SQUARE_IN` in steps 3
  and 4);
- the `fullness` law of (f.3) keys two of its four branches on `r == 1.0` and
  `r == 2.0`, again by equality;
- the snap of (f.2) branches on `r == 2.0` versus the square exponents versus
  everything else.

So the snap is not a cosmetic tidy-up of a float — it is the **only** thing that
makes those equalities reachable, and an implementation that keeps `r` as the raw
logarithm silently routes every junction down the "genuinely curved" path, losing
the circular fast path, the flat-chamfer `fullness = 0`, and both square grids at
once. Snap once, at parameter-resolution time; compare with `==` thereafter.

Everything *between* the snapped values — `profile ∈ (0.25, 0.5)` and
`(0.5, 0.95)` — is a genuinely curved exponent, and is exactly the case (f.2)
covers. The worked driver of §8.5.5.8 sits at `profile = 0.7`, i.e.
`r = 3.886716…`.

<a id="octant-grid"></a>

**(f.2) The cube-corner grid at a general exponent — build in the unit octant.**
§8.5.5.3 gave the circular cube corner a world-space sphere to snap onto and a
closed-form apex. Neither survives a general `r`: there is no sphere, and fitting
one through the ring is meaningless. The construction the oracle actually runs
never needed the sphere — **it builds the entire grid in the unit octant**, in the
canonical frame where the three boundverts are the unit axis points, and maps the
finished grid to the corner **once**, at the end, by the affine `unit_to_corner`
map §8.5.2 already defines. Everything in between — profile chains, control net,
subdivision, resample, and the snap — happens in octant coordinates, where the
target surface is the *unit* superellipsoid `u_x^r + u_y^r + u_z^r = 1`.

That reframing is the whole trick, and it is worth stating as a rule: **the
circular sphere-fit is an optimisation of a special case, not the algorithm.** A
`loopmesh` implementation that fits a circumsphere through the ring + chain verts
and projects onto it reproduces the circular corner, but has no generalisation; the
octant construction below reproduces every *smooth* exponent, circular included.

**Scope.** This is the tri-corner family's *smooth* member — the `otherwise` arm of
(f.1) step 3, i.e. every `r` that is neither `EXP_SQUARE` nor `EXP_SQUARE_IN`
(circle and the genuinely curved band). The two square exponents take (f.5)'s and
(f.4)'s closed forms from the same branch and never build this grid; don't read the
steps below as running at `r = 1e4`.

The map (from §8.5.2, restated in the form this part needs):

```text
   unit_to_corner : R³ -> R³        affine, sends
       (1,0,0) -> B_0        (0,1,0) -> B_1        (0,0,1) -> B_2
       (1,1,1) -> v                                            (the original corner)

   // its linear columns and translation, from the three boundverts and v:
   col_0 = ( B_0 - B_1 - B_2 + v) / 2
   col_1 = (-B_0 + B_1 - B_2 + v) / 2
   col_2 = (-B_0 - B_1 + B_2 + v) / 2
   t     = ( B_0 + B_1 + B_2 - v) / 2
```

For the orthonormal equal-offset cube corner this is a similarity — a permutation
of the world axes scaled by `offset`, with `t = c` (the §8.5.5.3 sphere centre). So
octant coordinates and "world coordinates measured from `c` in units of `offset`"
coincide up to an axis relabelling, which is why the worked oracle of §8.5.5.8 can
quote both.

The four construction steps, all in octant coordinates:

```text
   1. COARSE NET (segments = 2, three sectors)
        corners (i,0,0)  = e_0, e_1, e_2                 // the unit axis points
        mids    (i,0,1)  = the sector's seg-2 profile sample
        centre  (0,1,1)  = sqrt(1/3)·(1,1,1) · PRESCALE(r, segments)

   2. SUBDIVIDE   — the (c) stencil, doubling until segments >= target
   3. RESAMPLE    — the (d) kernel, if the doubled resolution overshoots
   4. SNAP        — EVERY grid vert (interior AND rim) onto the unit superellipsoid
```

**Step 1's sector mids.** Each sector is one quarter of the octant boundary — the
plane arc from `e_i` to `e_{i+1}` bulging toward the unit-square corner
`e_i + e_{i+1}` (that corner is the arc's `middle` control point, and it is the
image of `v` under the sector's own unit-square map). The mid is the **`segments = 2`
sample** of that quarter-superellipse. For the symmetric superellipse this has a
closed form and needs no sampler:

```text
   mid_i  =  m · (e_i + e_{i+1}),        m = 2^(-1/r)
```

— the point where the two in-plane coordinates are equal, which is the halfway
sample of an even-chord parametrisation by symmetry. (`r = 2` gives
`m = 1/√2 = 0.70711`, the 45° arc point §8.5.2 already names; `r = 3.886716` gives
`m = 0.83666`.) Note that this is the **raw coarse mid** of the "the centre stencil
consumes the *raw coarse* profile mids" paragraph above — it feeds the stencil, and
is not what the rim is emitted as.

<a id="prescale"></a>

**Step 1's PRESCALE — the coarse centre is not on the surface.** The coarse centre
starts at the octant body-diagonal unit vector `√⅓·(1,1,1) ≈ (0.57735, 0.57735,
0.57735)` and is then multiplied by a **scalar that depends on the exponent band**:

```text
   PRESCALE(r, segments):
       if segments <= 2:   return 1.0        // no subdivision runs; see below
       if r > 1.5:         return 1.4        // "bulging" band  (circle, curved-out, square)
       if r < 0.75:        return 0.6        // "hollow"  band  (curved-in, square-in)
       otherwise:          return 1.0        // the near-linear band, 0.75 <= r <= 1.5
```

Three things about this constant, each of which an implementation gets wrong by
default:

- **It is a *seed* scale, not a position.** The coarse centre is deliberately
  pushed *off* the superellipsoid — `1.4·√⅓ ≈ 0.808` per axis, well outside the
  unit surface for `r = 2`. Its job is to bias the **subdivision** (step 2), whose
  smoothing would otherwise pull the whole cap in too far; the final snap (step 4)
  puts the centre itself back on the surface regardless. So the pre-scale is
  *invisible in the apex* and *visible in the ring of interior verts around it*.
  That is exactly why it is easy to miss: a circular-corner implementation that
  omits it still lands the apex on the sphere and still passes an
  apex-and-membership check, while every interior vert one ring out is displaced.
- **Its effect on the apex is nil, by construction.** Step 4's snap is a *radial*
  projection (below), and radial projection is scale-invariant: `snap(1.4·u) =
  snap(u)`. So the welded apex has the closed form of (f.2's apex rule) whatever the
  pre-scale is. Do not "verify" the pre-scale by checking the apex.
- **The `segments ≤ 2` guard is not cosmetic.** At `segments = 2` the coarse net
  *is* the target grid — no subdivision round runs at all on this path (contrast the
  *general* ring, which always subdivides at least once, per the blockquote after
  (d)) — so the centre is snapped straight from its seed and the scale would be a
  pure no-op. The guard makes that explicit rather than accidental.

The band thresholds `1.5` and `0.75` are **not** `r = 2` and `r = 1`: the circular
exponent sits comfortably inside the "bulging" band, so **the circular cube corner
at `segments ≥ 3` pre-scales by `1.4` too**. A circular implementation that never
noticed the pre-scale has been silently absorbing its interior error into the
cube corner's Tier-2 band (§8.5.5.6 — the *general ring*'s band is §8.5.5.7); at a
curved exponent the same omission is larger and no longer free.

The whole rule — the two scales, the two thresholds, and the `segments ≤ 2` guard —
is **A/B-verified against BMesh at the cube corner**, by the strict cross-backend
arms listed at the end of §8.5.5.8 (the `profile = 0.7` family straddles the
bulging band, `profile = 0.3` and `profile = 0.25` the near-linear one, and each
family's `segments = 2` arm the guard). Code it as written; it is not a conjecture
about what the oracle does.

<a id="superellipsoid-snap"></a>

**Step 4's SNAP — a projection with three branches, not one formula.** Every grid
vert, interior and rim alike, is projected onto the target surface **along its own
ray from the octant origin**. It is tempting to write that as a single `r`-norm
normalisation and be done; **do not** — the rule genuinely branches on the exponent,
and the branches are not each other's special cases:

```text
   snap_to_profile_surface(u, r, land_on_corner):

     BRANCH C   r == EXP_CIRCLE (== 2.0 exactly)
                return u / ‖u‖₂                       // plain normalise. NO clamp.

     BRANCH S   r == EXP_SQUARE  or  r == EXP_SQUARE_IN        // 2-D only; u_z == 0
                a = (min(1, max(0, u_x)), min(1, max(0, u_y)))
                square:     push a onto the nearer of the walls x == 1, y == 1
                            (and onto BOTH — the square's corner — if `land_on_corner`)
                square-in:  push a onto the nearer of the walls x == 0, y == 0
                            (and onto BOTH if `land_on_corner`)
                return a

     BRANCH R   everything else (the genuinely curved band)
                a = (max(u_x, 0), max(u_y, 0), max(u_z, 0))    // clamp into the octant
                return a / ‖a‖_r ,   ‖a‖_r = (a_x^r + a_y^r + a_z^r)^(1/r)
```

Why each branch is load-bearing, in the order an implementation gets them wrong:

- **Branch C is *unclamped*, and that is observable.** Subdivision can push an
  interior vert slightly negative in one octant coordinate (the smoothing overshoots
  past a sector seam). Branch R must fold such a vert onto the seam plane — a
  negative number raised to a fractional power is `NaN`, so the clamp there is a
  *necessity of the general exponent*, not a shared step. Branch C has no such
  necessity: a plain normalise handles a small negative component fine, and it
  **keeps the sign**, leaving the vert a hair outside its sector rather than exactly
  on the seam. Unifying the two — clamping before the `r = 2` normalise — moves those
  verts, and the circular corner's positions are already A/B-pinned against BMesh.
  Branch C *is* §8.5.5.3's `c + R·normalize(p − c)` read in octant coordinates; branch
  R is *not* its generalisation at `r = 2` down to the last bit, only in the interior
  of the octant where the clamp is inert.
- **Branch S is not a limit of branch R.** At `EXP_SQUARE` the exponent is the
  sentinel `1e4`: `a_x^r` overflows or flushes to zero in `f32` for essentially every
  argument, so the closed form of branch R is numerically dead there — which is why
  the square case is an **axis snap**, expressed in the *clamped unit square*, not a
  norm at all. It is also strictly **2-D**: the only caller that reaches it is the
  pipe post-pass (f.6), which snaps in a plane, and (f.1) step 3 keeps a square
  exponent away from this 3-D path entirely by handing it to (f.5)/(f.4).
- **`land_on_corner` only exists for branch S.** It is the "land on the corner of the
  square, not on the nearer wall" override that (f.6) needs; branches C and R ignore
  it. See (f.6) for exactly which verts set it.
- **A vert already on the surface is a fixed point** in every branch, so the snap is
  safe to apply to the boundverts and to any rim sample that happens to be exact. On
  this path it is applied to all of them unconditionally.

Branch R is still worth recognising for what it is — **the superellipsoid is the
unit ball of the `r`-norm**, and the snap is normalisation in that norm — as long as
the recognition doesn't tempt you into collapsing the three branches into one.
(Evaluating it as written also loses precision when one coordinate dominates;
dividing through by the leading coordinate before taking the powers, i.e. computing
`u_x' = (1 + (u_y/u_x)^r + (u_z/u_x)^r)^(-1/r)` and scaling the other two by
`u_x'/u_x`, keeps the intermediate magnitudes near `1`. The two agree in exact
arithmetic; only the second survives `f32` at large `r`.)

**The welded apex, in closed form for any `r`.** The apex sits on the body diagonal,
so `snap(√⅓·(1,1,1)·anything)` collapses to a single number:

```text
   apex_octant = 3^(-1/r) · (1, 1, 1)              // even `segments`, cube corner

     r = 1.000000  -> 0.333333 · (1,1,1)           // profile = 0.25, the flat chamfer plane
     r = 1.151433  -> 0.385147 · (1,1,1)           // profile = 0.3
     r = 2.000000  -> 0.577350 · (1,1,1)           // = 1/√3, the §8.5.5.3 sphere apex
     r = 3.886716  -> 0.753778 · (1,1,1)           // profile = 0.7
     r -> infinity -> 1.000000 · (1,1,1)           // the LIMIT: the apex tends to v
                                                   //   (a continuity check, not a path
                                                   //    -- see the note below)
```

The apex is a pure function of `r`, rising monotonically from `1/3` (the flat
chamfer's plane through the three boundverts) toward `1` — the original vertex `v`
itself — as `r` grows. This **generalises §8.5.5.3's apex rule**: that rule's
`c + R·normalize(v − c)` is `3^(-1/2)` in disguise.

> **The `r → ∞` row is a *limit*, not a path.** `3^(-1/r) → 1` says the smooth grid's
> apex tends to `v` as the profile squares off, and both square constructions do put
> a vert exactly at `v`: (f.5)'s three flat unit squares weld there on even `n`, and
> (f.5)'s parallel-offset ring grid's innermost vert on even `n` is `v` exactly. But
> the smooth grid **never actually runs at `EXP_SQUARE`** ((f.1) step 3 diverts it),
> and the three-flat-squares weld is itself *unreachable* on even `n` — (f.1) step 1
> claims every square junction with `≥ 3` beveled edges and even `segments` for the
> parallel-offset grid, and every tri-corner ring has exactly three beveled edges (see
> the blockquote in (f.5)). So read the last row as a continuity check on the family —
> the constructions agree in the limit — and **not** as "here is what the square cube
> corner does": the square cube corner takes step 1.

The **odd**-`segments` cube corner has no apex vertex — the innermost ring is three
seam verts closed by a central triangle (§8.5.5.4), and their positions come out of
the resample, not a closed form. §8.5.5.8 tabulates them for the worked driver.

<a id="fullness-law"></a>

**(f.3) The `fullness` law, in full.** §8.5.5.5(b) fixed what `fullness` *does*.
This is what it *is*. It is computed **once per bevel operation** (not per junction:
it depends only on the profile and the global segment count), and only when
`segments > 1`. Four branches, tested in this order:

```text
   fullness(profile_type, r, profile, n = segments):

     F1.  profile_type == CUSTOM:
              fullness = (1 / (2·n)) · SUM over i in 0 ..= n-1  of  (x_i + y_i)

     F2.  r == 1.0 (LINE):                fullness = 0.0                  // exact
          r == 2.0 (CIRCLE) and 1 <= n <= 11:
              fullness = CIRCLE_TABLE[n]

     F3.  otherwise:                      // curved r, square, square-in,
                                          // AND circle at n >= 12
              n even:  fullness = 2.4506 · profile - 0.0000030 · n - 0.6266
              n odd:   fullness = 2.3635 · profile + 0.000152  · n - 0.6060
```

with

```text
   CIRCLE_TABLE =  n:  1      2      3      4      5      6
                       0.0    0.559  0.642  0.551  0.646  0.624

                   n:  7      8      9      10     11
                       0.646  0.619  0.647  0.639  0.647
```

Each branch, and what it costs to get wrong:

- **F1 (custom).** `(x_i, y_i)` are the custom profile's 2-D samples at the target
  segment count `n` (§8.6.3) — the same `n + 1` samples the chains are built from.
  The sum runs over `i = 0 ..= n-1`: it **includes** the `i = 0` endpoint `(0, 1)`
  and **excludes** the `i = n` endpoint `(1, 0)`, and the divisor is `2·n`, not
  `2·(n+1)`. That asymmetric range is not a typo to be tidied up — it is the value
  the oracle computes, and "the average height of the profile's samples" is only a
  description of it, not a definition. A custom `fullness` is also consumed
  *differently* (doubled, and blended from the reflected point `2·centroid − v`) —
  see §8.5.5.5(b).
- **F2 (the two closed-form exponents).** `r == 1.0` is the straight chamfer: the
  cap is planar and the centre sits exactly on the boundvert centroid. `r == 2.0` is
  the circular default, tabulated for `1 ≤ n ≤ 11` **and no further**. Both tests are
  float **equality** against the snapped exponents of §8.6.2 — one of the equality
  gates (f.1a) is about.
- **F3 (everything else).** Two empirical linear-regression fits, one per parity,
  in the **raw `profile` scalar** — *not* in `r`. This is the single most
  commonly-mistaken part of the law: `profile` is the `0..1` UI parameter, and
  substituting the superellipse exponent for it produces garbage (at
  `profile = 0.7`, `r = 3.887`, and `2.4506·r` is an order of magnitude off).
  The `n` coefficients are almost nil (`−3.0·10⁻⁶` even, `+1.52·10⁻⁴` odd) — they
  matter only in the last couple of decimal places, but they are *there*, and the
  even one is **negative**.

Worked values of F3 an implementation can self-check against:

```text
   profile = 0.7,  n = 3 (odd)   ->  2.3635·0.7 + 0.000152·3  - 0.6060  = 1.048906
   profile = 0.7,  n = 4 (even)  ->  2.4506·0.7 - 0.0000030·4 - 0.6266  = 1.088808
   profile = 0.3,  n = 3 (odd)   ->  2.3635·0.3 + 0.000152·3  - 0.6060  = 0.103506
   profile = 0.5,  n = 13 (odd)  ->  2.3635·0.5 + 0.000152·13 - 0.6060  = 0.577726
   profile = 0.5,  n = 12 (even) ->  2.4506·0.5 - 0.0000030·12- 0.6266  = 0.598664
```

Two facts those numbers make unavoidable:

- **`fullness > 1` is normal.** At `profile = 0.7` the fit exceeds `1`, which by
  §8.5.5.5(b)'s blend places the coarse centre *past* the original corner `v`, on
  the far side. That is correct and intended — a bulging profile wants a cap that
  overshoots — and an implementation that clamps `fullness` to `[0, 1]` "for safety"
  silently flattens every bulging cap.
- **The last two rows are the discontinuity at the table's end.** `n = 11` (circle)
  is `0.647` from F2; `n = 13` (circle) is `0.5777` from F3. The law genuinely steps
  down. Do not smooth it.

**(f.4) `square-in` (`profile = 0`) — the degenerate weld, not a grid.** At
`r = 0` the profile is not a curve at all: the cross-section runs *in* along one
axis to the corner's interior and back *out* along the other, so the "arc" between
two boundverts is a pair of straight legs meeting at the sector's inner point. The
consequence at a corner is that the fill has **no interior grid whatsoever** — the
sectors' chains meet each other and are welded, and the only face the corner
contributes (if any) is a single central `s`-gon on odd `segments`.

The chain, in octant coordinates (the tri-corner case; the general ring is the same
weld run over `s` sectors):

```text
   step b  =  2 / n                                  (n even)
           =  2 / (2·⌊n/2⌋ + √2)                     (n odd)

   sector i, first half   (0 <= k <= ⌊n/2⌋):   (i, 0, k)     = (1 - k·b) · e_i
   sector i, second half:                      (i, 0, n - k) = (1 - k·b) · e_{i+1}
```

so each sector's chain walks *down* its own axis toward the octant origin, turns,
and walks back *up* the next axis. The odd-`n` step `b` is smaller than the even one
(`√2 > 2·½`), which is what leaves room for the single corner-cutting chord across
the turn — the same `√2` correction the square-in *sampler* applies (§8.6.4).

The two halves of sector `i`'s chain therefore lie on the **two axes bounding that
sector**, not on an arc between them. Taking `n = 4` (`⌊n/2⌋ = 2`, `b = 0.5`), so the
innermost sample of each half is the octant origin itself:

```text
     e_1 axis                    sector i = 0, chain k = 0 … 4:
        ^
        |                          k=0  (1.0, 0,   0)  = e_0 = B_0   ]  first half:
   B_1  *   k = 4  (0, 1,   0)     k=1  (0.5, 0,   0)                ]  down the e_0 axis
        |                          k=2  (0,   0,   0)  = origin      ]
        *   k = 3  (0, 0.5, 0)     k=3  (0,   0.5, 0)                ]  second half:
        |                          k=4  (0,   1,   0)  = e_1 = B_1   ]  up the e_1 axis
        *---*---*----> e_0 axis
      k=2  k=1  k=0
   (0,0,0)     (1,0,0) = B_0     sector i = 1 spans e_1 -> e_2, and its FIRST half
                                 walks back down the e_1 axis — over exactly the
                                 points sector 0's second half already occupies:

                                     (1, 0, 0) == (0, 0, 4)   [both are e_1     ]
                                     (1, 0, 1) == (0, 0, 3)   [both are (0,.5,0)]
                                     (1, 0, 2) == (0, 0, 2)   [both are the origin]

                                 one vertex each, not two coincident ones.
```

The welding rule, which is the whole topological content:

```text
   (i, 0, k)   IS THE SAME VERTEX AS   (i-1, 0, n - k)        for k <= ⌊n/2⌋
```

(Read it in either direction: sector `i`'s *first* half, walking down the `e_i`
axis, is sector `i−1`'s *second* half, walking up that same axis. The example above
is this rule at `i = 1`.)

Consecutive sectors' chains are not merely coincident — they are **identified**.
So the corner emits **no ring quads at all**: the `s` chains collapse pairwise onto
`s` shared legs. On **even** `n` the innermost point of every leg is the octant
origin and the corner closes with nothing (the legs meet at a point and the fill is
complete). On **odd** `n` the innermost points are `s` distinct verts (one per
sector, since no sample lands on the origin) and exactly **one central `s`-gon**
closes the hole — a triangle at the cube corner. That single face is the *entire*
face output of a square-in corner.

**(f.5) `square` (`profile ≥ 0.95`).** Two constructions, picked by (f.1).

*The tri-corner square grid* (valence 3) is three flat unit squares — literally the
three faces of the unit cube that meet at `(1,1,1)`, restricted to the sub-square
the segment count reaches. In octant coordinates it is closed-form, with **no
subdivision and no snap**:

```text
   (i, j, k)  =  the point with
                    coordinate  i          =  1
                    coordinate  (i+1) mod 3 =  2k / n
                    coordinate  (i+2) mod 3 =  2j / n
                                                   for  0 <= j, k <= ⌊n/2⌋
```

On **even** `n` the sub-square's far corner is `2·(n/2)/n = 1`, so the three squares
each reach `(1,1,1)` — the original corner `v` — and weld there into a single apex.
On **odd** `n` they stop at `(n−1)/n < 1`, leaving the familiar central-triangle
hole.

> **The even-`n` weld is UNREACHABLE. It is a limit cross-check, not a path.** Follow
> the dispatch. The tri-corner family is entered on a **three-boundvert ring**, and
> **§7.6.1's ring-size identity** turns that into a statement about *beveled edges*: a
> junction of `s` beveled edges produces exactly `s` boundverts, one per disk sector,
> and outer miters (§8.9.2) only ever *add* boundverts to that base — and are
> themselves gated on `s ≥ 3`. So a ring of size three can only have come from
> `s = 3` with no miter insertion: **a three-boundvert ring has exactly three beveled
> edges, full stop.** (Do *not* try to derive this from (f.1)'s in-plane count
> instead: that condition counts edges whose flanking faces are near-coplanar, which
> is a different set from the beveled edges — a beveled edge may be near-coplanar and
> an unbeveled one may not. The two coincide only by accident.)
>
> Three is `≥ 3`. So at a square exponent with **even** `segments`, (f.1) step 1
> claims *every* such ring for the parallel-offset grid below — including via step 4's
> shortcut, which cannot smuggle a ring past step 1 because step 1 is tested first.
> **No ring survives to build three flat unit squares on even `n`.** The construction
> is therefore reached only on **odd** `n`, where it stops at `(n−1)/n < 1` and leaves
> the central-triangle hole.
>
> The even-`n` apex-at-`v` is still worth writing down, because it is a genuine
> cross-check on (f.2)'s `3^(-1/r) → 1` limit: two independent constructions agree
> that the square profile's apex is `v` itself. But it is a statement about the
> *family*, not about any junction the oracle will ever hand you — do not implement it
> as a case, and do not expect a fixture to reach it.

*The general-ring square grid* (valence `s`, `≥ 3` beveled edges, **even**
`segments` only) is a genuinely different object: not a smooth cap but the
intersection pattern of **parallel offset lines**. Its shape:

```text
   h = ⌊n/2⌋                                          // steps in each direction

   for each sector i:
       C_i = the sector's CENTRELINE START            // the four seed cases below
       CL_i[t] = C_i + (t/h)·(v - C_i),  t = 0 .. h   // swept toward v in h steps,
                                                      //   so CL_i[h] = v for every i

   for each sector i:                                 // the patch's two straight sides
       (i, 0, k) = B_i + (k/h)·(C_i     - B_i)        k = 0 .. h
       (i, j, 0) = B_i + (j/h)·(C_{i-1} - B_i)        j = 0 .. h

   for each interior (i, j, k),  j, k >= 1:
       line_k = through (i, 0, k)  and  CL_{i-1}[k]   // the k-th offset line
       line_j = through (i, j, 0)  and  CL_i[j]       // the j-th offset line
       (i, j, k) = line_k  ∩  line_j
                     skew     -> midpoint of the two closest points
                     parallel -> interpolate (i,0,k) toward CL_{i-1}[k] by j/h
```

So sector `i`'s patch is the **quad spanned by `B_i`, `C_i`, `v`, `C_{i−1}`**: two of
its sides are the straight rows above, the far two are the ends of the two
centrelines, and its interior is a lattice of line meets. Both centrelines terminate
at `v`, which is why on even `n` the innermost vert `(0, n/2, n/2)` **is `v`
exactly** — the original corner survives, un-rounded, at the centre of the cap. That
is the whole point of the square profile.

```text
   sector i's patch,  n = 4  =>  h = 2 steps each way

              k=0          k=1          k=2
     j=0      B_i ----------o----------- C_i  = CL_i[0]
               |            |             |
               |            |             |
     j=1       o - - - - - -X- - - - - - -o    = CL_i[1]
               |            |             |
               |            |             |
     j=2    C_{i-1} --------o------------ v    = CL_i[2] = CL_{i-1}[2]
          = CL_{i-1}[0]     |
                        CL_{i-1}[1]

     the k-row (j = 0):      B_i -> C_i,      straight
     the j-column (k = 0):   B_i -> C_{i-1},  straight
     o : lattice points        X : the one interior vert (i,1,1)
```

**The patch's two far sides *are* the two centrelines** — that is the content of the
labels above, and it is what makes the construction closed-form. The `k = h` column is
`CL_i` walked from `C_i` to `v`; the `j = h` row is `CL_{i−1}` walked from `C_{i−1}` to
`v`; they meet at `v`, which is the innermost vert. And by §8.5.2's index-canonical
rules, sector `i`'s `j = h` row *is* sector `i−1`'s `k = h` column — the same verts,
reached from either side — which is exactly why `CL_{i−1}` is shared between the two
sectors and why the seeding pass below is indexed by the spoke, not by the patch.

```text
   X is the meet of the two offset lines through it:
       line_1 (constant k = 1):  (i, 0, 1) --- CL_{i-1}[1]     [ down the figure ]
       line_1 (constant j = 1):  (i, 1, 0) --- CL_i[1]         [ across the figure ]

   Each family is a set of NESTED lines marching in toward v -- hence "parallel
   offsets". Nothing here is smoothed, subdivided, or snapped.
```

It is **not** reached on odd `segments` at all (the dispatch of (f.1) requires even
`n`), so the question "what does the centreline sweep do when `h` steps don't divide
the run to `v` evenly?" never arises on this path. The oracle does carry an odd-`n`
shortening rule for the last centreline step, but it is unreachable from the square
dispatch and is **not** part of the contract; it is named here only so that nobody
goes hunting for a rule that has no observable consequence.

<a id="centreline-seeds"></a>

**The centreline seeds — a pass over boundverts, not over sectors.** The centrelines
are indexed *per sector* (`CL_i` is the spoke shared by sector `i` and sector `i+1`,
per §8.5.2's index-canonical rules), but they are **seeded by a pass that iterates
boundverts**, and one boundvert can propose for **two** centrelines. Getting this
granularity backwards is the single easiest way to build a grid that is subtly wrong
everywhere, so start from the geometry.

First, the fact that makes the pass make sense — it is just **§7.6.1's boundvert
model** (each beveled edge `g_k` connects `B_{k−1}` to `B_k`, so `s` beveled edges
give `s` boundverts, one per disk sector) read from the boundvert's side rather than
the edge's:

```text
   B_i sits at the offset-meet of TWO CONSECUTIVE EDGES at v.  Name them

        edge_in(i)    the edge B_i shares with B_{i-1}
        edge_out(i)   the edge B_i shares with B_{i+1}

   and consecutive boundverts share one:      edge_out(i) == edge_in(i+1)

   So sector i (the span B_i -> B_{i+1}) is the sector ACROSS that shared edge, and
   CL_i — the spoke from that sector in to v — rides that same edge.  That is why
   BOTH of the boundverts bounding sector i have something to say about CL_i:
   each of them touches the edge CL_i rides.
```

> **"Sector" here means the *grid* sector, not §7.6.1's *disk* sector.** §7.6.1's
> sector is the angular gap between two consecutive beveled edges in the disk, and it
> holds **one** boundvert. (f.5)'s sector `i` is the **grid patch** spanning
> `B_i → B_{i+1}`, so it is bounded by **two** boundverts and straddles the beveled
> edge between them. The two indexings are dual (grid sector `i` sits across the
> beveled edge shared by disk sectors `i` and `i+1`), and this section always means
> the grid one.

**Pass 1 — iterate boundverts, classify, propose.** For each boundvert `B_i`, take
the *first* case that applies. Two of the cases consume more than one boundvert, and
the pass then skips over the ones they consumed (so a boundvert swallowed by a patch
or an arc never gets a sharp evaluation):

1. **Patch start** (§8.9.2.1) — `B_i` opens a patch. Seeds **two** centrelines in one
   step, each the plain midpoint of its sector's two boundverts:
   `C_i = mid(B_i, B_{i+1})` and `C_{i+1} = mid(B_{i+1}, B_{i+2})`. The pass then
   resumes at `B_{i+3}`; `C_{i+2}` is left unseeded for pass 2.
2. **Arc start** (§8.9.2) — `B_i` opens an outer-miter arc running to `B_{i+1}`. Seeds
   **one** centreline: `C_i = ` the arc's profile *middle* control point. The pass
   resumes at `B_{i+2}`; `C_{i+1}` is left unseeded for pass 2.
3. **Sharp boundvert** — the angle at `v` between `edge_in(i)` and `edge_out(i)` is
   convex. Proposes a candidate for **both** adjacent centrelines, one per bounding
   edge, and this is the case the name "parallel offset" is about:

   ```text
      candidate for CL_i        (the sector AFTER B_i):
          line of edge_out(i)   ∩   line through B_i parallel to edge_in(i)

      candidate for CL_{i-1}    (the sector BEFORE B_i):
          line of edge_in(i)    ∩   line through B_i parallel to edge_out(i)
   ```

   Each candidate is the point **on the bounding edge's own line** — when the two
   lines are skew, take the foot on the edge line, not the midpoint of the closest
   pair. If a pair is parallel and does not meet at all, that candidate is simply not
   proposed (the other one still is).
4. **Anything else** — a straight or reflex boundvert, or one that does not have two
   bounding edges. It proposes nothing; its centrelines are left to pass 2.

**Arbitration: closer to `v` wins.** `CL_i` can receive proposals from *both* of the
boundverts that bound sector `i` — from `B_i` via its `edge_out`, and from `B_{i+1}`
via its `edge_in` — and those are two points on **the same edge line**. It can also
have been seeded already by a patch or an arc. Whenever a proposal lands on a
centreline that is already set, the surviving seed is whichever of the two is
**closer to `v`**. This rule is uniform: it does not care whether the incumbent came
from a patch, an arc, or the other sharp neighbour.

**Pass 2 — fill the centrelines still unseeded.** Every centreline `CL_i` that pass 1
left untouched (straight/reflex sectors, and the sectors that patch and arc starts
skipped past) is seeded here, from sector `i`'s shared edge `E = edge_out(i)`. There
is no arbitration in this pass — it only fires where nothing was set:

```text
   if sector i has no shared beveled edge E:
       C_i = mid(B_i, B_{i+1})                            // nothing to project onto

   else if B_{i-1} and B_{i+1} are BOTH arc starts:
       C_i = the point on E's LINE where it meets the LINE through B_i and B_{i+1}
             (if those lines do not meet: C_i = mid(B_i, B_{i+1}))

   else if B_{i-1} alone is an arc start:
       C_i = the point of SEGMENT E closest to B_i        // the EARLIER boundvert

   else:                                                  // includes the whole no-arc case
       C_i = the point of SEGMENT E closest to B_{i+1}    // the LATER boundvert
```

The last branch is the one a first implementation lives in, and it is worth reading
twice: with no arcs anywhere on the ring, a straight or reflex sector seeds its
centreline by projecting **the later of its two boundverts** onto the **segment** of
the edge between them — clamped to the segment, not to the infinite line.

> **Scope note — what is and is not pinned.** The **seeding machinery** above is
> pinned in full: the boundvert-granularity pass, the sharp boundvert's two
> candidates and which centreline each lands on, the closer-to-`v` arbitration, the
> skip-ahead, and every branch of pass 2. What is **not** pinned here is the input
> that cases 1 and 2 read: **what makes a boundvert a patch start or an arc start, and
> what an arc's profile *middle* control point is.** Both come out of the outer-miter
> construction of §8.9.2 / §8.9.2.1, which this section does not distil. So:
>
> - **A ring with no arc starts and no patch starts** — every boundvert sharp,
>   straight, or reflex — is buildable end-to-end from this section alone: pass 1's
>   case 3 and case 4, pass 2's last branch, and the patch lattice above. That is the
>   case a first `loopmesh` implementation should target, and it is *not* a
>   toy: straight and reflex sectors occur routinely in such a ring and are fully
>   covered.
> - **A ring carrying an arc or a patch** is **not** buildable from this section: the
>   two seed formulas are stated, but their inputs (the classification, and the miter
>   profile's middle point) are the §8.9.2 gap. Pass 2's first two branches are
>   likewise unreachable without that classification. This is tracked as its own row
>   in `bevel_vmesh.md`.
>
> (Note that "straight sector" is a specific angle classification — the sector whose
> two bounding edges are collinear through `v` — not a synonym for "unmitered".)

**(f.6) The pipe.** A *pipe* junction is one where the bevel runs **straight
through** the vertex: two of the beveled edges are collinear (they continue each
other), so the corner is not a corner at all but a section of tube with one or two
branches hanging off it. The predicate:

```text
   PIPE TEST at junction v:
       boundvert count in {3, 4}   and   beveled-edge count in {3, 4}
       and  there exist three consecutive boundverts whose edges are all beveled,
            with the FIRST and THIRD edges COLLINEAR through v
       and  every face at the junction has its normal PERPENDICULAR to that
            collinear (pipe) direction
   returns the first of those three boundverts (the "pipe boundvert"); else: no pipe
```

The face-normal condition is what makes the pipe well-posed: the whole junction lies
in a prism along the pipe axis, so the bevel's cross-section is *constant* along the
pipe, and the corner fill's job is to reproduce that constant cross-section rather
than to round anything.

The construction is a **post-pass on the base grid**:

```text
   1. build the base grid for this junction, exactly as the dispatch would have
      built it had the pipe test not fired;
   2. for every INTERIOR vert (j >= 1, k <= ⌊n/2⌋, and only at INDEX-CANONICAL
      triples — §8.5.2):
        snap it onto the pipe's profile, in the plane through that vert whose
        normal is the pipe direction.
```

Step 1 is where a plausible-sounding shortcut goes wrong. It is tempting to read it
as "the (a)–(e) fullness grid" — but the base grid is built by the *same* fallback
branch as (f.1) step 4, **including that branch's internal tri-corner shortcut**. So
at a valence-3 pipe junction whose tri-corner test is not *refused*, the base grid is
the octant grid of (f.2) (or (f.5)'s three squares at a square exponent), not the
fullness grid at all — and the post-pass then runs over *that*. Hard-coding "build
the fullness grid, then snap" diverges on exactly the valence-3 pipes.

Step 2's per-vert placement — call it the **cross-section replant** — re-uses the
profile machinery the chains already have, lifted into a plane that **moves with the
vert**. That is the whole content of "the cross-section is constant along the pipe":
every interior vert is placed on *the same* profile curve, merely re-planted at its
own station along the tube.

The replant of an interior vert `p`, as a sequence of conditions on the result rather
than a control-flow recipe:

1. **The shape being replanted** is the pipe boundvert's own profile — its three
   control points `start`, `middle`, `end` (§8.2.2.1). Every interior vert of the
   junction reads the *same* three points; nothing about `p` selects a different
   profile.
2. **The station** is the plane through `p` whose normal is the pipe direction. The
   three control points are carried into that plane by orthogonal projection along
   the pipe axis, giving a planar copy of the cross-section positioned at `p`'s
   station. (This is where "constant along the pipe" becomes a computation: a
   projection along the axis is exactly the operation that forgets which station you
   are at.)
3. **The placement** is `p`'s image under the profile curve determined by that planar
   copy: build §8.2.2.1's unit-square cell map from the three projected control
   points, carry `p` into cell coordinates, apply the three-branch surface snap of
   (f.2) there (the cell is planar, so the third octant coordinate is zero and only
   branches C, S, R's 2-D behaviour is exercised), and carry the result back out of
   the cell. The post-condition is the useful statement: **the replanted vert lies on
   the profile curve of `p`'s station**, and its position within that curve is the one
   the cell map assigns to `p`.
4. **Two shapes admit no curve, and both collapse to a nearest-point rule.** If the
   profile's `start` and `end` coincide the cross-section is a single point and every
   vert replants onto it. If the projected control points are collinear (or otherwise
   fail to span a cell), the cross-section has degenerated to the straight chord
   `start'–end'` and the vert replants onto the point of that *segment* nearest it.
   These are not error paths — a pipe through a flat-chamfer profile takes the second
   one routinely — so an implementation must produce the same fallbacks, not assert.

Two details that are not optional:

- **The square-profile corner rule.** (f.2)'s `land_on_corner` flag is set — for
  **even** `segments` — on the verts with `k = ⌊n/2⌋` that either sit in one of the
  two pipe boundverts' sectors, or sit at `(i = 0, j = ⌊n/2⌋)`. It is computed for
  every exponent but **consumed only by BRANCH S**: at a square exponent those verts
  must land on the square's *corner* (both walls), not on the nearer wall, or the
  pipe's square cross-section collapses into a wedge. At a circle or curved exponent
  the flag is inert, so an implementation may compute it unconditionally, as the
  oracle does, or only under BRANCH S — the results agree.
- **A custom profile does not snap at all.** Instead each interior vert is placed by
  **interpolating between the two ring-profile points that correspond to it**, with
  the fraction depending on where the vert sits:
  - a vert in one of the **two pipe sectors** of a 4-boundvert junction interpolates
    between `(i, 0, k)` and the *opposite* pipe sector's `(·, 0, n − k)`, at fraction
    `j / n` (the ring index walks across the tube);
  - a vert in the **triangular corner between the two pipe profiles** (the
    3-boundvert junction's pipe sector) interpolates between `(i, ring, 0)` and
    `(i, 0, ring)` where `ring = max(j, k)`, at fraction
    `(k < j ? min(j,k) : 2·ring − j) / (2·ring)` — first-named endpoint is the
    `fraction = 0` end, as in the sibling bullets, and the boundary check confirms
    it: at `k = 0, j = ring` the fraction is `0` and the vert must stay put on
    `(i, ring, 0)`, which is itself;
  - every **other** sector interpolates along its ring, between `(i, j, 0)` and
    `(i, j, n)`, at fraction `k / n`.

**Still deferred after this part.** Exactly one facet:

- **The parallel-offset square grid's arc-start and patch-start centreline seeds** —
  cases 1 and 2 of (f.5)'s seeding pass, and pass 2's two arc-dependent branches. The
  *seeding machinery* is pinned in full (boundvert-granularity pass, both sharp
  candidates and their centreline indices, the closer-to-`v` arbitration, the
  skip-ahead, and pass 2's no-arc branch); what is missing is the **input** those two
  cases read — the arc/patch classification and the miter profile's middle control
  point, both of which belong to the outer miter of §8.9.2 / §8.9.2.1. Consequence, in
  plain terms: **a ring with no arcs and no patches is buildable from (f.5) alone; a
  ring carrying either is not.**

A second facet that *looks* like a deferral is not one, and is recorded here so it
isn't re-opened. **Unequal offsets need no `fullness` re-fit.** The control-net
topology, the stencil, and the full `fullness` law all cover unequal offsets and
oblique frames already (they never assumed a sphere), and the constants of (f.3) —
fitted offline against the **equal-offset** cube corner — are simply *not* re-fitted
by the oracle away from that regime: F1–F3 read only `profile_type`, `r`, `profile`
and `segments`, and know nothing about the junction's offsets, so an unequal-offset
ring is seeded with the *same* `fullness` an equal-offset one gets. There is nothing
to implement — only a caveat to record: the seed is a best-fit-for-the-symmetric-case
on a ring that is not symmetric, and the cap it produces is correspondingly
approximate **in the oracle too**. Match the oracle; do not "improve" it. (Driving
genuinely per-edge unequal offsets into BMesh at all also needs the per-element
weight path — an orthogonal FFI matter, §8.7.)

With (f) in place, the forced `segments = 2` cube corner (§8.5.4), the
larger-`segments` cube corner (§8.5.5.1–§8.5.5.4), the general stencil
(§8.5.5.5(a)–(e)), and the profile variants here cover the whole [V-ADJ] fill for
every exponent, with the one narrow follow-on above.

##### 8.5.5.6 Tier-2 invariants and the A/B comparison (cube corner)

Because the interior is non-unique (§8.5.5.2), the larger-`segments` cube corner
is pinned by **invariants**, not strict isomorphism (the mode-2 split of
`bevel_vmesh.md`). The properties a correct fill must satisfy, all
implementation-independent:

1. **Boundvert ring (strict, [P]).** The three ring corners are the §7.6.2
   meet-points `v + offset·(d_a + d_b)` over the three edge-direction pairs —
   present exactly, segment-count-independent.
2. **Superellipsoid membership.** Every corner-grid vert (boundverts, chain
   samples, interior) lies on the corner superellipsoid — distance `R` from `c`
   for the default sphere, within tolerance. A misplaced grid vert is caught here.
   The corner-grid verts separate cleanly from the per-edge strip verts: the grid
   verts all sit at `R = offset` from `c`, while the nearest strip cross-section is
   several `offset` away, so a simple "within a few `offset` of `c`" test isolates
   the patch unambiguously.

   **This invariant does *not* mean the rim carries the raw even-angle samples.**
   It is easy to read "every chain sample is on the sphere" as "the resample of
   §8.2.2.1.1 must not run on the cube corner" — that inference is **wrong**, and
   it was a live contradiction in this guide until the oracle settled it. The
   resample *does* run here; it lands the sample on a chord, *inside* the sphere;
   and §8.5.5.3's snap — which covers the emitted boundary, not just the interior
   — projects it radially back **out** onto the sphere. What survives the round
   trip is a sample that satisfies this invariant while sitting at a **shifted arc
   angle**: at `segments = 3`, `29.95660°` rather than `30°`, some `1.894e-4`
   world-units (≈19 quanta) from the raw sample. This invariant is blind to that
   shift by construction — both points are at radius `R` — which is precisely why
   §8.2.2.1.1's read-out table and the oracle-side pin
   `adj_cap_rim_tri_corner_resamples_then_snaps_onto_superellipsoid` exist. Do not
   treat "my rim is on the sphere" as evidence the rim is right.
3. **Grid vert / face counts.** The corner-grid vert count, face count, and
   per-face corner-count histogram follow the `segments` / valence construction
   (and agree across backends for the deterministic doubling path; the resampling
   path keeps the counts even where it perturbs interior positions).
4. **Centre parity (§8.5.5.4).** Even `segments` → a welded apex vertex at
   `c + R·normalize(v − c)` and no central face; odd `segments` → no apex vertex
   and exactly one central `s`-gon face. This is the load-bearing odd/even
   contrast.

These are scaffolded by
`bevel_edge_multisegment_adj_cube_corner_segments_3_central_ngon` (odd) and
`bevel_edge_multisegment_adj_cube_corner_segments_4_welded_apex` (even), with the
parity contrast
`bevel_edge_multisegment_adj_cube_corner_odd_even_central_parity_differs`. The
strict-isomorphism `segments = 2` pin (§8.5.4) stays the forced base case below
them.

##### 8.5.5.7 Tier-2 invariants for the general ring

The general non-symmetric / general-valence fill (§8.5.5.5) is **even more**
non-unique than the cube corner: the fullness centre is a fit constant, the
subdivision interior is a smoothing, and the **interior grid resample kernel**
(§8.5.5.5(d) — the bilinear read-back of the *dense interior grid* at a
non-power-of-two target) is a free choice. So it too is pinned by **invariants, not
isomorphism** — but the cube-corner property list of §8.5.5.6 must be relaxed where
it assumed symmetry.

> **Two different things are called "the resample" — keep them apart.** The
> §8.5.5.5(d) **interior grid** resample (dense grid → target grid, bilinear within
> each source quad) is a genuine **free choice**: a different interpolation kernel
> moves interior samples inside the Tier-2 band defined below, and that is what makes
> this subsection's invariants-not-isomorphism framing necessary. The §8.2.2.1.1
> **boundary** resample (each ring-edge chain's profile → its emitted rim samples, by
> chord fraction off the source polyline) is the opposite: it is **deterministic and
> strictly pinnable**, a fixed chord-length reparametrisation of a fixed polyline with
> no free choice in it, and a wrong boundary is a **hard A/B failure**, not Tier-2
> noise. Nothing in this subsection licenses deviation on the emitted boundary. On
> *this* fill it is also the **last** word on the rim: there is no superellipsoid,
> so §8.2.2.1.1 step 4's snap does not run and the emitted rim is the bare chord
> point (§8.5.5.5, "The emitted boundary"). Emitting the raw even-angle chain here
> instead is ≈490 quanta off at `segments = 3` — **≈61×** the Tier-2 band below,
> and invisible to every invariant in this subsection.
>
> **The Tier-2 band, defined once.** The canonical form buckets positions at `10⁻⁵`
> world-units (§9, [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)); one such bucket
> is a **quantum**. The **Tier-2 interior band** is `≤ 8` quanta (`≈ 8·10⁻⁵` world
> units): the observed spread between admissible interior kernels on a symmetric /
> near-congruent ring at the offsets these fixtures use. An interior vertex within
> that band of the oracle is accepted (`assert_approx_isomorphic`); anything beyond it
> is a real divergence to be diagnosed, not tolerated. This is the band §8.5.5.5(d)
> and §8.9.5.1 cite; it applies to the **interior** only, and only to a symmetric /
> near-congruent ring (see below).

**The centre apex is *not* a free choice — it is a deterministic once-subdivided
Sabin extraordinary centre.** The free-kernel framing above applies to the
*emitted interior triangulation's* fine sample positions (the Tier-2 band just
defined), **not** to the welded centre apex — and **not** to the emitted boundary
chains (§8.2.2.1.1), which are pinned exactly. The apex is fully
determined and strictly pinnable: seed the coarse (`segments = 2`) centre by the
fullness blend (§8.5.5.5(b)), run **one** cubic-subdivision round (§8.5.5.5(c)/(d))
over the coarse control net, and — for an even target — copy that once-subdivided
extraordinary centre down verbatim. Every input to that round is nameable and
reproducible: the raw coarse profile mids (§8.5.5.5(a), and the "the centre stencil
consumes the raw coarse profile mids" paragraph that follows (d) — *not* the emitted
resample),
the tabulated fullness constant, the Sabin weight `γ_s`, and the true coarse-net
ring adjacency. There is no offline fit and no tolerance in the centre — it is the
Sabin extraordinary-point rule evaluated exactly once, so it matches the oracle apex
to the position-bucket granularity (the §8.9.5 valence-6 inner-miter apex is
reproduced to six digits this way; §8.9.5.3 expands the same rule into an affine
blend of the raw coarse inputs for the valence-4 outer-miter cap).

**On an *asymmetric* ring the centre residual is *not* Tier-2 interior noise.** The
≤8-quantum "free interior" licence is real, but it is a statement about a
**symmetric / near-congruent** ring — one whose sectors are congruent enough that
each shared radial spoke of the coarse net may be modelled as the previous sector's
*sharpened boundary mid* (an identity that holds only *between congruent sectors*).
A closed form built on that symmetry short-cut mis-reconstructs the coarse net the
moment the ring stops being congruent — e.g. the multiface reflex driver's mix of
**non-contiguous** beveled edges, a convex-side **absorbed leg**, and a wide reflex
arc. There the symmetry-only apex diverges by ≈690 buckets on the dominant axis, ≈**86×** the
≤8-quantum Tier-2 interior band — proof that the miss is a *coarse-net reconstruction*
error, not free interior noise. **Exact parity on an asymmetric ring requires
faithfully reproducing the coarse-net cubic subdivision's spoke / edge / face
reconstruction over the true (non-congruent) ring adjacency** — the per-sector face
points, innermost edge points, and extraordinary-centre stencil of §8.5.5.5(c), each
built from the *actual* neighbouring sectors — not a symmetry-only closed form. The
Tier-2 licence stays intact for the symmetric / near-congruent case where ≤8-quantum
interior noise really is free; it simply does **not** extend to the centre of an
asymmetric ring — and it never extended to the emitted **boundary** at all
(§8.2.2.1.1).

Beyond the centre, the two properties that *do* generalise verbatim, and are the
load-bearing topology pins:

1. **Grid vert / face counts and histogram.** The corner-grid vert count, face
   count, and per-face corner-count histogram follow the `segments` / valence-`s`
   construction. The interior triangulation is non-unique, but the *counts* are not
   (they are determined by the subdivision/resample resolution and `s`), so they
   agree across backends even where interior positions differ.
2. **Even/odd centre parity (§8.5.5.5(e)).** Even `segments` → one welded centre
   vertex shared by all `s` sectors and **no** central face; odd `segments` → no
   welded centre vertex and exactly **one** central `s`-gon face. This is the
   parity contrast, and it is observable for any `s` whose central `s`-gon is *not*
   a quad — i.e. `s = 3` (central triangle) or `s ≥ 5` (pentagon and up). At
   `s = 4` the central `s`-gon is itself a quad, so the parity is **not** visible in
   the face-side histogram; pin valence-4 parity by the centre-vertex count instead
   (one shared centre vertex for even, an `s`-cycle of distinct centre verts for
   odd).

The properties of §8.5.5.6 that **do not** carry over, because they were
cube-corner-specific:

- **Superellipsoid membership is dropped.** There is no single sphere/ellipsoid of
  radius `offset`; the general cap descends from the fullness centre and the
  subdivision limit, so a "distance `R` from `c`" test is meaningless. (A correct
  general fill *will not* lie on the cube-corner sphere — this is in fact a positive
  signal that the general fullness path, not the §8.5.1 closed-form snap, produced
  the cap.)
- **The strict closed-form boundvert ring is the [P] meet-point ring** (§7.6.2),
  still exact and segment-count-independent, but for an irregular ring it must be
  built from the per-sector offset-line intersections rather than the symmetric
  `v + offset·(d_a + d_b)` shortcut the cube corner uses. Pinning it strictly is the
  natural follow-up; the counts-and-parity pins above already catch a fill that
  misplaces the interior or mishandles parity.

The corner-grid is isolated from the per-edge strips the same way as §8.5.5.6 — by
distance from an interior anchor near the corner (the strips run ~`edge-length`
along each beveled edge, while the whole cap sits within a few `offset` of the
corner), so the count/parity capture needs no sphere.

These are scaffolded by
`bevel_edge_multisegment_adj_nonsymmetric_corner_segments_3_central_ngon` (odd,
`s = 3` → central triangle) and
`bevel_edge_multisegment_adj_nonsymmetric_corner_segments_4_welded_apex` (even,
`s = 3` → welded centre vertex), with the parity contrast
`bevel_edge_multisegment_adj_nonsymmetric_corner_odd_even_central_parity_differs`,
all over an oblique non-orthonormal 3-way junction that takes the general
fullness-relaxation path rather than the §8.5.1 cube-corner snap.

##### 8.5.5.8 Worked oracle — the curved-profile cube corner

A fully-worked numeric driver for §8.5.5.5(f.2), of the same kind as the
inner-miter apex of §8.9.5: every number below is the oracle's own output, so an
implementation can check itself stage by stage without an A/B run.

**The driver.** The unit cube's `+x −y −z` corner, its three incident edges beveled:

```text
   v          = ( 1, -1, -1)                       the junction vertex
   neighbours = (-1, -1, -1), ( 1,  1, -1), ( 1, -1,  1)
   d_a, d_b, d_c = (-1, 0, 0), (0, 1, 0), (0, 0, 1)      unit inward edge directions

   offset   = 0.25          segments = 3          profile = 0.7
   affect   = EDGES         vmesh    = ADJ        miters = SHARP
```

`profile = 0.7` sits strictly between the circle and square gates of the exponent
snap (§8.6.2; why the gates are exact equalities is (f.1a)), so the exponent is
genuinely curved and no closed form applies:

```text
   r = -2·ln(2) / ln(0.7) = 3.886716…
```

**The frame.** The corner is orthonormal and equal-offset, so the tri-corner test
fires and the octant grid of (f.2) runs. Its corner frame:

```text
   c = v + offset·(d_a + d_b + d_c) = (0.75, -0.75, -0.75)          (the §8.5.5.3 centre)

   octant coordinates of a world point p, for THIS driver:
       u_x = (c_z - p_z) / offset
       u_y = (p_x - c_x) / offset
       u_z = (c_y - p_y) / offset
```

(the axis relabelling is just which boundvert the ring happens to start at; any
relabelling that sends the three boundverts to `e_0, e_1, e_2` and `v` to `(1,1,1)`
gives the same grid up to a permutation).

**Stage 1 — the coarse net (octant).** By (f.2):

```text
   corners (i,0,0):   (1,0,0)   (0,1,0)   (0,0,1)
   mids    (i,0,1):   m·(e_i + e_{i+1}),   m = 2^(-1/r) = 2^(-0.257287…) = 0.836660
                      -> (0.836660, 0.836660, 0), and its two cyclic images
   centre  (0,1,1):   √⅓·(1,1,1) · PRESCALE
                      PRESCALE = 1.4   (segments = 3 > 2, and r = 3.8867 > 1.5)
                      -> (0.808290, 0.808290, 0.808290)
```

**Stage 2/3 — one doubling round to `segments = 4`, then the (d) resample back to
`3`.** Both run in octant coordinates; neither has a closed form worth quoting.

**Stage 4 — the surface snap.** This driver sits at `r = 3.886716`, a genuinely
curved exponent, so the snap of (f.2) takes **BRANCH R** — *clamp each octant
coordinate to be non-negative, then normalise in the `r`-norm*:

```text
   a = (max(u_x, 0), max(u_y, 0), max(u_z, 0))
   snapped = a / ‖a‖_r ,      ‖a‖_r = (a_x^r + a_y^r + a_z^r)^(1/r)
```

Do **not** simplify this to a bare `u / ‖u‖_r`. The clamp is a *necessity* of the
general exponent, not a tidy-up: subdivision can push an interior vert a hair negative
across a sector seam, and a negative base raised to a fractional power is `NaN`. It
happens to be inert for *this* driver's twelve verts — every one of them lands in the
open octant — which is exactly why a `loopmesh` implementation that codes Stage 4 from
this worked example alone will reproduce the table below and still blow up on the first
fixture whose smoothing overshoots. The three-branch rule (C / S / R, and the reasons
none of them is a special case of another) is [(f.2)'s snap](#superellipsoid-snap);
code from there, and use this stage as the numeric check on Branch R.

The snap's signature is checkable on *every* emitted vert without reproducing stages
2–3: **all twelve corner-grid verts satisfy `u_x^r + u_y^r + u_z^r = 1` to float
precision.** That is the single strongest self-check available on this path — a grid
that skips or mis-orders the snap fails it on the interior verts even when its rim
looks right.

**The oracle output.** Twelve corner-grid verts, seven faces (one central triangle
+ six quads — the odd-`segments` parity of §8.5.5.4):

```text
   BOUNDVERTS (3)              octant                       world
     B_0                (1.000000, 0.000000, 0.000000)   (0.750000, -0.750000, -1.000000)
     B_1                (0.000000, 1.000000, 0.000000)   (1.000000, -0.750000, -0.750000)
     B_2                (0.000000, 0.000000, 1.000000)   (0.750000, -1.000000, -0.750000)

   CHAIN INTERIORS (6)  — the six permutations of (0, 0.583876, 0.966646)
                        (0.583876, 0.966646, 0.000000)   (0.991662, -0.750000, -0.895969)
                        (0.966646, 0.583876, 0.000000)   (0.895969, -0.750000, -0.991662)
                        (0.000000, 0.966646, 0.583876)   (0.991662, -0.895969, -0.750000)
                        (0.000000, 0.583876, 0.966646)   (0.895969, -0.991662, -0.750000)
                        (0.583876, 0.000000, 0.966646)   (0.750000, -0.991662, -0.895969)
                        (0.966646, 0.000000, 0.583876)   (0.750000, -0.895969, -0.991662)

   CENTRAL TRIANGLE (3) — the three cyclic images of (0.923438, 0.595228, 0.595228)
                        (0.923438, 0.595228, 0.595228)   (0.898807, -0.898807, -0.980859)
                        (0.595228, 0.923438, 0.595228)   (0.980859, -0.898807, -0.898807)
                        (0.595228, 0.595228, 0.923438)   (0.898807, -0.980859, -0.898807)

   FACES: 1 triangle (the three central verts) + 6 quads
```

Three readings of that table an implementor should take:

- **The rim is *not* the raw even-chord sample.** The chain interiors sit at
  `(0.583876, 0.966646)` in their sector plane. The *raw* `segments = 3` even-chord
  superellipse samples for `r = 3.886716` are **not** these — the emitted rim is the
  chord-fraction read-back off the `segments = 4` polyline (§8.2.2.1.1 steps 1–3),
  *then* pushed back out by the snap (step 4). The check that it lands on the curve
  (`0.583876^r + 0.966646^r = 1`) is satisfied by both candidates and therefore
  proves nothing (§8.5.5.6, invariant 2's warning); the *arc position* is what
  differs, and it is what this table pins.
- **The `1.4` pre-scale is invisible here and visible one ring in.** The central
  triangle's verts are the only place stages 1–3 are observable at all: the
  boundverts are seed-independent and the chain is boundary-pinned. Reproduce the
  triangle and the pre-scale is right; get `(0.9234…, 0.5952…, 0.5952…)` wrong and
  the pre-scale (or the Sabin weight `γ_3 = 0.065247584`, §8.5.5.5(c)) is the first
  suspect.
- **Parity.** `segments = 3` is odd, so there is **no** apex vertex. The even
  contrast is `segments = 4`, whose welded apex is the closed form of (f.2):
  `3^(-1/r)·(1,1,1) = (0.753778, 0.753778, 0.753778)` in octant coordinates —
  world `(0.938444, -0.938444, -0.938444)`. Both are the oracle's output.

**Two companion drivers**, same fixture and offset, for bracketing the exponent
bands of the `PRESCALE` rule:

```text
   profile = 0.7, segments = 2   (r = 3.886716, PRESCALE = 1.0 — the `segments <= 2` guard)
       apex (octant) = 3^(-1/r)·(1,1,1) = (0.753778, 0.753778, 0.753778)
       chain mid     = (0.836660, 0.836660, 0) and cyclic images   [snap is the identity here]
       7 verts, 3 quads

   profile = 0.3, segments = 3   (r = 1.151433 — the middle band, PRESCALE = 1.0)
       boundverts        = e_0, e_1, e_2
       chain interiors   = the six permutations of (0, 0.375476, 0.711987)
       central triangle  = the cyclic images of (0.517127, 0.316617, 0.316617)
       12 verts, 1 triangle + 6 quads
```

The `profile = 0.7, segments = 2` driver is the one to build **first**: no
subdivision round runs on the cube-corner path at `segments = 2`, so the coarse net
of stage 1 *is* the output, and the whole grid is the snap of three unit axis
points, three closed-form mids, and one body-diagonal centre — hand-checkable end
to end. Only once that reproduces should the `segments = 3` driver's stages 2–3 be
attempted.

**Pinned, strictly and cross-backend.** This oracle is no longer a
documentation-only prediction: the whole curved-exponent cube-corner cap is held
to BMesh element-for-element by twelve passing arms in
`bmesh-compat-tests/tests/op_bevel.rs`, three exponent bands × three segment
counts plus the two even/odd contrasts —

```text
   bevel_edge_multisegment_adj_cube_corner_curved_profile_segments_{2,3,4}
       profile = 0.7   (r = 3.886716 — the bulging band; the driver worked above)
   bevel_edge_multisegment_adj_cube_corner_flattened_profile_segments_{2,3,4}
       profile = 0.3   (r = 1.151433 — the near-linear band, PRESCALE = 1.0)
   bevel_edge_multisegment_adj_cube_corner_flat_chamfer_profile_segments_{2,3,4}
       profile = 0.25  (r = 1 exactly — the flat chamfer, still routed through the
                        octant grid by (f.1) step 3's `otherwise` arm)
```

— plus the two oracle-side property pins in
`bmesh-compat-tests/tests/bevel_adj_boundary_resample.rs`
(`adj_cap_curved_profile_cube_corner_lies_on_superellipsoid`, the
`u_x^r + u_y^r + u_z^r = 1` membership self-check named above, and
`adj_cap_curved_profile_cube_corner_worked_oracle_segments_3`, which pins the
`segments = 3` coordinate table itself).

Two claims this suite **promotes from distilled-but-unverified to A/B-verified
against BMesh at the cube corner**, and which an implementor may therefore now
take as fact rather than as this guide's reading of the construction:

- **The `PRESCALE` of (f.2) step 1 is real and its bands are right.** `1.4` above
  `r = 1.5`, `0.6` below `r = 0.75`, `1.0` in between, and `1.0` unconditionally at
  `segments ≤ 2`. The `profile = 0.7` arms exercise the bulging band, the
  `profile = 0.3` and `profile = 0.25` arms the near-linear band, and each family's
  `segments = 2` arm the guard; the interior ring of the `segments = 3` and
  `segments = 4` arms is where a wrong scale shows up (it never shows up in the
  apex — see [(f.2)'s pre-scale](#prescale)).
- **The flat chamfer (`r == 1`) tri-corner is *not* a special-cased plane.** It
  routes through the same unit-octant grid as any other smooth exponent, snapping
  onto the degenerate "superellipsoid" `u_x + u_y + u_z = 1` — which is the plane
  through the three boundverts, arrived at by the general construction rather than
  by a closed form. (Contrast the general *ring*'s `fullness` law, whose F2 branch
  does special-case `r == 1`; the tri-corner path never consults it — (f.3).) The
  `flat_chamfer` arms are what fix this: an implementation that shortcuts `r == 1`
  at a tri-corner to a closed-form planar fill lands the apex on the boundvert
  centroid and is still free to place the *interior* verts wrong, because the
  octant path places them by running the same subdivide-and-resample rounds every
  smooth exponent runs and only then projecting radially onto the plane.

### 8.6 [S] Profile sampling — the general cross-section and sampler

This section distils the full **[S] profile-sampling stage**: the cross-section
*shape* a multi-segment bevel rounds toward, and the rule that places the
`segments + 1` chain points along it. §8.3.6 already pinned the **circular
default** (`profile = 0.5`) as a one-line closed form; this section is the
general case that reduces to that default exactly. Everything here produces, for
each sample index `k`, a **cell coordinate** `(u_k, v_k)` in the unit `(u, v)`
profile cell of §8.2.2.1 — it never places 3-D points directly. The cell-to-3-D
map, the mid-plane, and the edge-direction projection of §8.2.2.1 consume those
`(u_k, v_k)` pairs unchanged, so this stage is purely the *2-D cross-section* and
its *parameter spacing*.

The output contract is exactly that of §8.2.2.1's chain: a list
`(u_0, v_0) … (u_segments, v_segments)` with the two ends pinned to the cell's
ring corners,

```text
   (u_0, v_0)        = (0, 1)        // the start ring boundvert, cell corner (0,1)
   (u_segments, v_segments) = (1, 0) // the end ring boundvert, cell corner (1,0)
```

and the `segments − 1` interior samples spread along the cross-section curve in
between. The whole of [S] is "fill in those interior `(u_k, v_k)`".

#### 8.6.1 The cross-section curve: the superellipse family

For the analytic profile type (`profile_type == SUPERELLIPSE`), the cross-section
is one quadrant of a **superellipse** in the cell's `(u, v)` coordinates:

```text
   u^r + v^r = 1,        u, v ∈ [0, 1]
```

with a single shape exponent `r > 0`. The curve runs from `(0, 1)` (the start
corner) to `(1, 0)` (the end corner), bulging toward the `(1, 1)` corner — the
`mid` bulge control point of §8.2.2.1 — by an amount the exponent sets:

- `r = 2` — a quarter **circle**. The familiar rounded fillet; the §8.3.6
  default.
- `r = 1` — the straight **chord** `u + v = 1` from `(0,1)` to `(1,0)`. A flat
  chamfer: no bulge at all.
- `r → ∞` — pushes the curve out to the **square** corner: it hugs the two cell
  edges and turns sharply at `(1, 1)`. A near-square (hard) profile.
- `r → 0` — pulls the curve in to the opposite **square-in** corner: it collapses
  toward the `(0, 0)` origin, a concave inward notch.
- intermediate `r` between `1` and `2` (resp. `2` and large) gives the smooth
  interpolation between flat and round (resp. round and square).

The point on the quadrant at a given `u` is obtained by solving the constraint
for `v`:

```text
   superellipse_v(u, r) = (1 − u^r)^(1/r)
```

A numerical caution that matters for an implementation: evaluating
`(1 − u^r)^(1/r)` directly is unstable for `r < 1` (the inner power and the outer
root both crowd near the endpoints). Exploit the curve's symmetry about the
`u = v` diagonal instead — for `r < 1`, evaluate the *mirror* form and reflect
the result back across `u = v`:

```text
   superellipse_v(u, r) =
       (1 − u^r)^(1/r)                         if r ≥ 1
       1 − (1 − (1 − u)^r)^(1/r)               if r < 1   // mirror across u = v
```

Both branches describe the same algebraic curve; the second is just the
numerically well-behaved way to sample its `r < 1` (concave) half.

#### 8.6.2 Mapping the `profile` scalar to the exponent `r`

The user-facing `profile` parameter is a scalar in `0..1`, not the raw exponent.
The mapping is logarithmic, chosen so that the perceptually useful shapes land at
round fractions:

```text
   r(profile) = −log(2) / log( sqrt(profile) )
              = 2 · log(2) / log( 1 / profile )
```

Reading off the anchors (the second form makes them obvious):

| `profile` | `r` | shape |
|---|---|---|
| `0.25` | `1` | straight chord (flat chamfer) |
| `0.5` | `2` | quarter circle (the §8.3.6 default) |
| `→ 1` | `→ ∞` | square / sharp |
| `→ 0` | `→ 0` | square-in / concave notch |

The function is monotonic in `profile` across `(0, 1)`, so the slider sweeps
flat → round → square as `profile` rises from `0.25` through `0.5` toward `1`,
and into the concave notch below `0.25`.

<a id="exponent-snap"></a>

**Discrete snapping near the special exponents.** Because the closed-form spacing
shortcuts (§8.6.4) only apply at the *exact* special exponents, the computed `r`
is snapped to the nearest special value when it lands within a small tolerance,
and clamped to a finite "square" sentinel at the top so the family stays
bounded. This subsection is the **only** home of the snap rule; everything
downstream (the [V-ADJ] dispatch of §8.5.5.5(f.1), the `fullness` law of (f.3),
the samplers here) reads its output.

```text
   r_raw = 2·ln(2) / ln(1 / profile)              // the map above

   profile >= 0.95        ->  r := EXP_SQUARE       (a large finite sentinel, 1e4)
   |r_raw - 2| < 1e-4     ->  r := 2.0              (EXP_CIRCLE, exact)
   |r_raw - 1| < 1e-4     ->  r := 1.0              (EXP_LINE,   exact)
   r_raw    < 1e-4        ->  r := 0.0              (EXP_SQUARE_IN)
   otherwise              ->  r := r_raw            (a genuinely curved exponent)
```

(`EXP_*` are this guide's names for the four distinguished exponents; the
sentinel `1e4` stands in for a true `∞`, which is impractical.)

The four cases in words, and why their tolerances are *not* symmetric:

- **`profile ≥ 0.95` is a wide gate**, and it is tested on `profile`, not on `r`:
  `profile = 0.95` is already `r_raw ≈ 27` under the map above, square enough at
  sampling resolution, and everything above it is flattened onto the same
  sentinel. So `profile = 0.96`, `0.99` and `1.0` are **the same corner**. An
  implementation that gates on `profile == 1.0` misses most of the band.
- **`r_raw < 1e-4` is a razor**, not a band: `r_raw` approaches zero only as
  `profile → 0`, and it decays far too slowly for any representable positive
  `profile` to trip the test. Square-in is in practice reached at `profile = 0`
  **exactly**.
- The **circle** and **line** gates are `1e-4` windows *on `r`*, which pull back
  to windows on `profile` of a few parts in `10⁵` around `0.5` and `0.25`. Their
  purpose is to make `r == 2.0` and `r == 1.0` reachable as **exact float
  equalities** despite the logarithm, so the closed-form samplers and the
  branches keyed on them can compare with `==`.

Outside those tolerance bands the general even-arc-length solver (§8.6.4) runs on
the exact `r`.

#### 8.6.3 `profile_type` and `custom_profile`

`profile_type` selects between the analytic family above and a user-supplied
curve:

- **`SUPERELLIPSE`** — the analytic case. The cross-section is the `u^r + v^r = 1`
  quadrant; the sampler (§8.6.4) places `segments + 1` even-arc-length points on
  it. This is the case the `profile` scalar and §8.6.2 govern.
- **`CUSTOM`** — the cross-section is a **user-authored curve in profile space**,
  carried by `custom_profile`. Conceptually the custom profile is a 1-D curve in
  the same `(u, v)` cell, presented to the sampler as an already-tabulated chain
  of `segments + 1` sample points `(x_i, y_i)` running corner-to-corner. The
  curve widget owns its own internal spacing (the user shapes it directly), so
  [S] does **not** run the even-arc-length solve for a custom profile — it
  **reads the curve's tabulated samples** at the requested resolution and uses
  them as the `(u_k, v_k)` chain.

  **`profile_type` is not purely a sampling choice — it has two further effects,
  one on *positions* and one on *topology*.** Both live at the terminal fill
  (§8.3.0.1 / §8.3.0.2), and both are keyed on the **type**, never on the `profile`
  value:
  - **positional:** a non-adjacent leg vert slides `offset·√2` rather than the plain
    offset (the same lengthening superellipse `profile < 0.25` gets) — the pivot is
    pushed out to the profile box's far corner, because a custom curve, like a concave
    notch, can reach that corner and a pivot left at the plain offset would sit inside
    the swept cross-section (§8.3.0.1 derives the bound);
  - **topological:** at a three-boundvert terminal, a leg vert lying in the profile
    plane makes the fill emit its ring **whole** instead of fanning it, so the fill's
    *face count* depends on `profile_type`. This is the only place in the operator
    where it does.

  Two further details an implementer must respect:
  - **Resolution request.** The custom curve is asked to produce a sample table
    of exactly the size the consumer needs — `segments + 1` for the final chain,
    and separately a power-of-two-resolution table when the adjacency-grid fill
    needs a denser subsample (the `seg_2` resolution of §8.2.2 / the larger grid).
    The curve resamples itself to each requested count; [S] just copies the
    resulting points.
  - **Axis convention.** The curve widget stores its samples in its own
    `(x, y)`; mapping into the cell's `(u, v)` is a fixed coordinate swap (the
    widget's `y` becomes the cell `u`, its `x` becomes the cell `v`), so that the
    curve's start/end land on the cell's `(0,1)`/`(1,0)` ring corners the same
    way the analytic quadrant does. Pin the swap once and the rest of the
    pipeline (§8.2.2.1's `cell_to_3d`, the projection) is identical to the
    analytic path.

  A custom profile has **no closed-form spacing shortcut and no superellipse
  exponent**; it bypasses §8.6.2 and §8.6.4 entirely and supplies its chain
  directly.

#### 8.6.4 The spacing rule: even arc-length along the cross-section

Given the cross-section curve and a segment count, [S] must place `segments + 1`
points on it. The placement rule is **even chord spacing**: the `segments`
straight chords joining consecutive samples are made equal length, so the chain
divides the curve into equal-arc-length (to the chord approximation) pieces. This
is what makes the rounded fillet look uniform; naively spacing by `u` would crowd
samples where the curve runs steep.

**The closed-form shortcuts (no iteration needed).** For the special exponents,
even-chord spacing has a known closed form and the iteration below is skipped:

- **Circle (`r = 2`).** Equal arc-length is equal *angle*. Sample `k` at
  `θ_k = k · (π/2) / segments` gives `(u_k, v_k) = (sin θ_k, cos θ_k)`. This is
  exactly the §8.3.6 default; the general sampler must reduce to it at
  `profile = 0.5`.
- **Line (`r = 1`).** The chord *is* the curve, so even spacing is even linear
  interpolation: `(u_k, v_k) = (k/segments, 1 − k/segments)`.
- **Square (`r = ∞` sentinel) and square-in (`r = 0` sentinel).** The curve is
  two straight legs meeting at a corner; even spacing distributes points linearly
  along each leg, splitting the budget at the diagonal. (At odd `segments` one
  chord straddles the corner; it is given a `√2/2`-weighted share so the diagonal
  crossing chord matches the leg chords in length.)

**The general iterative solver.** For any other `r`, there is no closed form for
equal-arc-length parametrisation, so the samples are placed by iteration. The
shape is a fixed-point chord-equalisation, exploiting the curve's symmetry about
`u = v` so only **half** the chain is solved and the rest mirrored:

1. **Reduce by symmetry.** The quadrant is symmetric across `u = v`. Let `m` be
   the point where the curve crosses that diagonal (`u = v = m`, with
   `m = (1/2)^(1/r)` for `r ≥ 1`, and its mirror for `r < 1`). Solve only the
   half from the start corner to the diagonal — indices `0 … imax`, where
   `imax = ⌈(segments+1)/2⌉ − 1` — then reflect to fill the second half:
   `(u_{segments−i}, v_{segments−i}) = (v_i, u_i)`. For even `segments` the
   diagonal point `(m, m)` is itself the central sample; for odd `segments` the
   central *chord* straddles the diagonal and no sample sits exactly on it.

2. **Initial guess.** Seed the half-chain with **linear spacing in `u`** over
   `[0, m]`: `u_i = i · (2m / segments)` for `i = 0 … imax`, and
   `v_i = superellipse_v(u_i, r)`. This is a deliberately cheap start; the
   iteration corrects the crowding.

3. **Equalisation step.** Repeat until converged:
   - Measure the chord lengths `d_i = ‖(u_{i+1}, v_{i+1}) − (u_i, v_i)‖` for the
     half-chain, plus the closing chord to the diagonal (full chord to `(m, m)`
     for even `segments`; a `√2/2`-weighted half-chord for odd `segments`, since
     the odd central chord is shared across the diagonal).
   - Form the **target chord length** `d_avg` = (sum of those chords) / (number
     of chords on the half, counting the odd centre chord as a half).
   - **Re-walk the curve** from the start corner, placing each next sample at the
     point exactly `d_avg` of chord-distance from the previous one along the
     curve. Each such "advance by a fixed chord from a known point" is itself a
     small 1-D root-find: find `u_{i+1} > u_i` with
     `‖(u_{i+1}, superellipse_v(u_{i+1}, r)) − (u_i, v_i)‖ = d_avg`. Because the
     curve's gradient stays between `−1` and `1` on the solved half, `u_{i+1}`
     lies in a tight bracket `[u_i + (√2/2)·d_avg, u_i + d_avg]`, and a
     **bracketed false-position (regula-falsi / Illinois) search** converges in a
     handful of steps to a tight tolerance.

4. **Convergence criterion.** Track the minimum and maximum chord length each
   sweep. Stop when both stay within a small tolerance of `d_avg` (i.e. the
   spread `max − d_avg` and `d_avg − min` are both below `~1e-7`), or after a
   small iteration cap (the curve is well-behaved enough that a single-digit
   number of sweeps suffices in practice).

5. **Mirror and (for `r < 1`) un-mirror.** Fill the second half by the
   `u = v` reflection of step 1. If the solve ran on the mirrored (`r < 1`) form
   of the curve, map every sample back across `u = v` to express it on the
   original concave curve.

The output is the full `(u_0, v_0) … (u_segments, v_segments)` chain, ends pinned
to the ring corners, interior evenly chord-spaced. It feeds §8.2.2.1's
`cell_to_3d` + projection with no further work.

**[S] produces the *raw* chain — it is not always the emitted one.** This sampler
is the profile's ground truth, and the **cutoff** fill (§8.3) and the
single-segment strip (§7.6) consume its output verbatim. The **[V-ADJ] round-over
fill does not**: it re-reads each ring-edge chain's samples off the *same* profile
materialised at a finer (power-of-two) resolution, by chord fraction — the boundary
resample of **§8.2.2.1.1**. So an implementor working from §8.6 alone will place
the strip cross-sections correctly and still emit the [V-ADJ] cap's rim in the
wrong bucket at `segments = 2` (skewed cells) and at every non-power-of-two
`segments` (all cells). Read §8.2.2.1.1 before emitting a [V-ADJ] boundary vertex;
the raw chain here is what feeds the fill's *coarse control net*, not what it
writes out.

**Reduction to the §8.3.6 default.** At `profile = 0.5` the exponent snaps to
`r = 2`, the circle shortcut fires, and the chain is `(sin θ_k, cos θ_k)` at
`θ_k = k·(π/2)/segments` — *exactly* §8.3.6. So the general sampler is a strict
superset: the circular default is one branch of the shortcut table, and the
iterative solver never runs for it.

#### 8.6.5 Even/odd `segments` interaction

The chord-equalisation above already absorbs the even/odd `segments` split *for
the chain itself* — even `segments` puts a sample exactly on the `u = v` diagonal
(`(m, m)`), odd `segments` straddles it with a `√2/2`-weighted central chord and
no diagonal sample. That parity is local to the cross-section spacing and is
fully handled in §8.6.4.

The *separate* even/odd question — whether the corner **patch interior** carries
a central cap vertex (even) or a central n-gon / straddle (odd) — is **not** a
profile-sampling concern. It is the ring/cap parity already covered in §8.2.3 and
the [V-ADJ] centre rules (§8.5.5.4 / §8.5.5.5(e)); the profile chain is parity-independent in
*count* (always `segments + 1` points per sector) regardless of how the interior
fill resolves its centre. Do not re-derive that here — §8.2.3 owns it. The only
parity [S] itself sees is the diagonal-sample split of §8.6.4, which is a
spacing detail, not a topology one.

### 8.7 [W] Per-element bevel weights — scaling the offset locally

So far every beveled element has shared the **one** global `offset` value. The
**per-element bevel weight** stage lets each beveled vertex or edge scale that
offset down by its own stored weight, so a single bevel call can round some
corners fully, others partially, and others not at all. Mechanically it is the
simplest of the [W]/[M]/[L]/[F] perturbation stages: it touches **no topology and
no surgery** at all — it only multiplies the *effective offset* each element
contributes, *before* any of the placement / meet-point / fill machinery runs.
Everything downstream (§4 ring placement, §7.6.2 meet-point, §8.2 boundvert ring,
§8.3/§8.5 fill) is fed the already-scaled offset and is otherwise unchanged.

This section pins the weight layers, their value range and defaults, exactly how a
weight maps to an element's effective offset, the boundary/clamp conventions, and
the **segment-count-independence** finding that decides where [W] can land.

#### 8.7.1 The two weight layers

Bevel reads **two named per-element float customdata layers** from the mesh — they
are *not* operator parameters / slots, but inputs the operator discovers on the
mesh itself:

| Layer | Domain | Read when | Meaning |
|---|---|---|---|
| `bevel_weight_vert` | per **vertex** | `affect == VERTICES` | scales the offset of the corner beveled at that vertex |
| `bevel_weight_edge` | per **edge** | `affect == EDGES` | scales the offset of the strip beveled along that edge |

Each layer holds **one `float` per element**. The two are independent: vertex
bevel reads only the vertex layer, edge bevel reads only the edge layer (the
relevant layer is the one matching the `affect` mode; the other is inert in that
mode). A mesh may carry neither, one, or both layers; whether a layer is *present*
is a property of the mesh, distinct from whether weight-reading is *enabled* (the
gate below).

#### 8.7.2 The `use_weights` gate, and the present-vs-absent split

Weight reading is gated by a single boolean the caller supplies, call it
**`use_weights`**. It is independent of the `affect` mode and of whether the
layers exist. The gate produces a three-way behaviour, and the **default differs
sharply between the two off-states** — this is the single most error-prone part of
[W]:

1. **`use_weights == false`** — weights are **ignored entirely**. Every element's
   weight is treated as **`1.0`** (full offset). This is the plain behaviour of
   every earlier section: `offset` applies uniformly. The weight layers, even if
   present on the mesh, are not consulted.

2. **`use_weights == true`, layer present** — each element's weight is the
   **stored float** read from the layer at that element. The effective offset is
   scaled by it (§8.7.3).

3. **`use_weights == true`, layer absent** — the weight defaults to **`0.0`**, not
   `1.0`. A missing layer under enabled weighting means *every* beveled element
   gets a **zero** effective offset, i.e. the bevel does nothing. (This is the
   degenerate "weighting on but nothing to read" case; it is rarely hit in
   practice because a caller that enables weighting has created the layer, but the
   default must be pinned because it is the opposite of the `use_weights == false`
   default.)

The asymmetry is deliberate: with weighting *off*, the absence of a per-element
override means "use the full offset" (weight `1.0`); with weighting *on*, the
absence of a per-element value means "this element has no weight, so no bevel"
(weight `0.0`). An implementor must not collapse these to a single "missing →
default" rule.

#### 8.7.3 How a weight maps to the effective offset

The weight is a **per-element prescale on the offset**:

```
effective_offset = resolved_offset · weight
```

where `resolved_offset` is whatever distance the §4.3 `offset_type` rule produced
from the raw `offset` and the local corner geometry, and `weight` is the §8.7.2
gated scalar for that element. The prescale composes with the §4.3 re-measurement
**multiplicatively**, and — this is the load-bearing point — **its position in the
pipeline does not matter numerically**. The slide is *linear in the offset*: the
§4 ring-vert distance is `d = offset / (2 sin φ)` (and every §4.3 mode is likewise
a fixed geometric factor times `offset`), so

```
d(weight · resolved_offset) = weight · d(resolved_offset).
```

Multiplying the offset by `weight` before the slide solve and multiplying the
solved slide by `weight` after it give the **identical** result. We therefore
state the composition **one** way — as a prescale on the offset that feeds the §4
/ §4.3 solve unchanged — with the understanding that "scale the offset, then
solve" and "solve, then scale the slide" are interchangeable framings of the same
linear scaling. The weight is **never an input to the angle solve itself** (the
`φ` it divides by is fixed by the corner's geometry, not by the weight); it only
rescales the magnitude the solve is fed.

This single rule has two application **sites**, mirroring the two `affect` modes —
the only difference is *which* quantity carries the prescale and *which* layer
supplies the scalar:

**Vertex bevel — prescale the corner's offset.** For `affect == VERTICES`, each
beveled vertex `v` has a single per-corner offset (the value §4 slides each ring
vert by). The vertex weight prescales it:

```rust
// per beveled vertex v, affect == VERTICES
let w_v = vertex_weight(v);                  // §8.7.2: stored float, or 1.0 / 0.0 by gate
let effective_offset = resolved_offset * w_v; // resolved_offset = the §4 / §4.3 corner offset
```

Every ring vert of that corner is then placed by the §4 slide (or the §4.3
re-measured slide for `offset_type != OFFSET`) using `effective_offset` in place
of `resolved_offset`. Because the prescale rides the *corner* offset, it
multiplies **uniformly across all of that corner's incident edges** — a weighted
corner shrinks proportionally, keeping its shape, just smaller.

**Edge bevel — prescale each beveled edge's offset.** For `affect == EDGES`, each
beveled edge `E` carries its own per-side offsets `offset_l` / `offset_r` (the §7
strip-placement and §7.6.2 meet-point inputs; these are the §7 `offset_l` /
`offset_r` taken **pre-resolution**, i.e. before the §4.3 `offset_type` factor is
folded in). The edge weight prescales **both sides**:

```rust
// per beveled edge E, affect == EDGES
let w_e = edge_weight(E);   // §8.7.2: stored float, or 1.0 / 0.0 by gate
edge.offset_l *= w_e;
edge.offset_r *= w_e;
```

By the linearity above, prescaling `offset_l` / `offset_r` here is numerically
identical to resolving each side through the §4.3 `offset_type` rule first and
then scaling the resolved per-side slide by `w_e`. Either way the weight is a
plain scalar on the per-edge distance, composing multiplicatively with the
`offset_type` factor and leaving the angle solve untouched.

In **both** modes the rule is the same shape — `effective = resolved · weight` —
linear, order-independent, and applied uniformly at the one site each mode
resolves its offset.

#### 8.7.4 Value range, defaults, and clamp conventions

- **Range.** The stored weight is a plain `float`. The meaningful range is
  `[0, 1]` — `1.0` = full offset, `0.0` = no bevel at that element, fractional
  values in between scaling proportionally. The operator does **not** itself clamp
  the stored value into `[0, 1]`; it multiplies whatever the layer holds. A value
  outside `[0, 1]` simply over- or under-scales (a weight of `2.0` doubles that
  element's offset), subject to the same §4.1 / §4.4 overshoot and collision
  guards a large raw offset would hit. Callers that want a normalised weight clamp
  it on the way *into* the layer, not in the operator.
- **Default when reading (`use_weights == true`).** A present layer's stored value
  is used as-is; an **absent** layer defaults the weight to **`0.0`** (§8.7.2).
- **Default when not reading (`use_weights == false`).** Weight is **`1.0`**
  uniformly (§8.7.2) — the plain unweighted behaviour.
- **Zero weight is a clean no-op, not a degeneracy.** An element whose effective
  offset is `0` contributes no slide: its ring vert stays at the original vertex,
  its strip has zero width. This is well-defined (it is the `offset → 0` limit of
  §4 / §7.3), not an error, and needs no special guard — it falls out of the
  `effective = resolved · 0 = 0` multiply. The §4.1 overshoot guard and §4.4
  collision clamp still apply to the *scaled* offset, so a weighted-down element
  can never overshoot something an unweighted one would have.
- **Interaction with `clamp_overlap` (§4.4).** The weight scales the per-element
  offset *before* the §4.4 collision clamp computes its reduction factor. So
  `clamp_overlap`'s `edge_collision_offset` (§4.4.2) sees the *weighted* slide
  rates — a corner weighted down to half offset collides later (or not at all),
  and the global clamp factor is computed against the weighted slides. The weight
  is the inner scale, the clamp the outer; both are pre-surgery offset
  adjustments and compose by ordinary multiplication.

#### 8.7.5 Segment-count independence — [W] does not need the vmesh machine

The weight scaling above is applied **entirely before** any segment-dependent
work: the per-corner offset (vertex) or per-edge spec (edge) is multiplied by the
weight at the moment it is first resolved, and *then* handed to the placement /
fill stages. The segment count is not an input to that multiply, and the multiply
does not read any boundvert ring, profile chain, or fill grid. Concretely:

- For **vertex bevel** the weighted `corner_offset` feeds the §4 ring-vert slide,
  which is the `segments = 1` foundation (already ✅) — and at `segments ≥ 2` the
  *same* weighted offset feeds the boundvert ring (§8.2), which §8.2.1 establishes
  is **segment-count-independent**. The weight changes the ring's size identically
  at one segment or many.
- For **edge bevel** the weighted `offset_l` / `offset_r` feeds the
  §7.6.2 meet-point — the **single-segment multi-edge junction** placement that is
  already ✅ — and, at `segments ≥ 2`, the identical meet-point that §8.2.1 reuses
  unchanged. The profile sampling (§8.6) and fill (§8.3 / §8.5) consume the ring
  the weighted meet-point produced; they never see the weight directly.

So **[W] takes full effect at `segments = 1`**, on the placement paths already
landed (the §4 ring slide and the §7.6.2 junction meet-point), **with no
dependence on the unfinished multi-segment fill stages** ([V-ADJ], [M], [L]). The
weight is a pure offset prescale; everything it touches at `segments = 1` is the
same machinery `segments ≥ 2` reuses. This means the [W] row's dependency is
**only** on the landed [P] / single-segment offset path, *not* on the whole
vmesh-patch prerequisite: an implementation can read the weight layers and apply
the prescale the moment the single-segment offset is resolved, and a multi-element
weighted bevel at `segments = 1` is fully observable (it produces a non-uniform
result — some corners larger than others — that the §9 position-sensitive
canonical form distinguishes from a uniform-offset bevel).

The observability caveat: a **single** weighted element with one weight just
scales its one offset, which is indistinguishable from passing a smaller global
`offset` — the weight is vacuous in isolation. To observe weight scaling as
*weight* rather than as a global offset change, weight **multiple** elements with
**distinct** weights in one call (a single-segment multi-edge junction, or several
beveled verts), so the result is **non-uniform** — corner `A` rounded more than
corner `B` — in a way no single global offset could reproduce. Concretely: with a
global `offset`, beveling corner `A` at weight `1.0` slides its ring verts by the
full `offset`, while corner `B` at weight `0.4` slides its ring verts by only
`0.4·offset` — the two corners end up at different ring radii in the **same** call,
a non-uniform ring no single global offset reproduces. That non-uniformity is what
a position-sensitive A/B pins, and it is the contrast (distinct weights vs.
all-equal weights) the §9 weight scaffold exercises.

#### 8.7.6 The driving-path requirement (and the "set every element" caveat)

There is one wrinkle that lives at the *operator-invocation* boundary, not in the
algorithm: whether weight reading is reachable through a given invocation path
depends on how the `use_weights` gate (§8.7.2) is wired into that front-end. The
bevel **BMOP** slot-driven front-end **hard-wires `use_weights` to `false`** — it
forwards every other slot but passes the gate off, so the weight layers are never
consulted even when present on the mesh. Weight reading is reachable only through a
**weight-honouring** invocation path: the direct mesh-bevel entry (the modifier
path) reads the gate, and a parity harness needs a binding that **forces the gate
on** to observe weight scaling on the oracle side at all. This is a property of the
front-end wiring, not of the weight algorithm above, which is complete and
segment-count-independent regardless of how it is invoked.

When the gate is **on**, the §8.7.2 three-way rule has a sharp practical
consequence the invocation path makes load-bearing: a **missing** weight layer, or
a beveled element left **unset** (so its stored value defaults to `0.0`), resolves
to a **zero weight → zero effective offset → no bevel for that element**. The
"absent ⇒ `0.0`" default of §8.7.2 case 3 is therefore not just the all-layers-
absent degeneracy; it applies **per element** within a present layer. Any element
in the `geom` set whose weight is not explicitly written gets no offset. So a
caller driving the weight-honouring path must set a weight on **every** element it
bevels — *including* the full-offset elements, which must be written explicitly as
`1.0` rather than left to default. (Under the gate-off path of §8.7.2 case 1 the
same elements would default to `1.0`; the defaults are opposite, and the gate-on
path is the one that demands the explicit write.)

With a weight-honouring binding in hand, [W] is A/B-pinnable: the oracle bevels a
multi-element set through the gate-on path, each element carrying an explicit
weight (distinct weights on at least two elements so the result is the non-uniform
ring of §8.7.5), and the position-sensitive §9 canonical form distinguishes it
from a uniform (all-`1.0`) bevel.

#### 8.8 [L] `loop_slide` — sliding a boundvert onto a silhouette edge

`loop_slide` is a boolean that changes **where one boundvert lands** at certain
junctions. Like [W] (§8.7) it touches **no topology and no surgery**: the
boundvert count, the patch face, the strip quads, and the re-stitch are all
identical with `loop_slide` on or off. Its **direct** effect is to **move a boundvert's position**,
in a specific, narrow situation; at an *irregular* firing junction it also has an
**indirect** reach, because the per-boundvert ratio it records (§8.8.4) feeds the
§7.6.4 width pass and ripples reconciled offsets out to the far ends of the
flanking edges — terminal strip verts where those edges close (§8.8.5). It is therefore — like [W] — a
pure **placement perturbation that takes full effect at `segments = 1`**, on the
already-landed §7.6.2 junction meet-point; it does **not** depend on the
multi-segment vmesh fill ([V-ADJ] / [M]). This section pins exactly which sector
it fires in, what the alternative placement is, and the regime where it is
observable.

It is **distinct** from the per-side `offset_l` / `offset_r` offset split (which
is its own §8 concern, the width-reconciliation of §7.6.4). `loop_slide` does not
change a beveled edge's offsets; it changes a *boundvert's* meet-point rule. The
two can interact (the slide records a per-boundvert ratio that the width pass
reads, §8.8.4) but they are separate switches.

##### 8.8.1 The setup — what a junction sector looks like

Recall §7.6.1: at a junction vertex `v` with `s ≥ 2` beveled edges, walking the
disk gives one **sector** between each consecutive pair of beveled edges `g_k`
and `g_(k+1)`, and one boundvert `B_k` per sector. A sector may contain
**unbeveled edges** of `v` sitting between its two bounding beveled edges; those
unbeveled legs get no boundvert of their own (§7.6.1) — the sector's single
boundvert is where they all terminate.

The default placement of `B_k` (§7.6.2) is the **meet-point** of `g_k`'s and
`g_(k+1)`'s offset lines: the two flanking strips bent flush around the corner.
The unbeveled legs in the sector are absorbed but do **not** influence where
`B_k` sits — they slide *to* the meet-point, wherever the two beveled offset
lines decide it should be.

`loop_slide` changes this for one kind of sector: it makes the boundvert prefer
to land **on an unbeveled leg's line** rather than at the two-strip meet-point,
so the bevel stays attached to that existing edge's direction.

##### 8.8.2 The firing condition — which boundverts land on a leg

This is the section to widen if a `loop_slide` implementation **under-fires** —
i.e. it slides fewer boundverts than BMesh and leaves the rest at the §7.6.2
meet-point. There are **two** distinct situations in which a boundvert lands *on*
an adjacent unbeveled leg, and a correct implementation must fire **both**:

- **(A) Junction sectors** — a sector flanked by **two** beveled edges, with a
  qualifying unbeveled leg between them. This is the `loop_slide`-**gated** case
  and the one §8.8.1 set up. It fires **once per qualifying sector**, so a
  junction with several qualifying sectors slides **several** boundverts, not one
  (§8.8.2.1).
- **(B) Terminal-edge strip verts** — a vertex where only **one** beveled edge
  arrives (valence ≥ 3). Each of the two strip verts flanking that beveled edge
  lands on its single immediately-adjacent leg **unconditionally** — independent of
  the `loop_slide` flag (§8.8.2.2).

The under-fire bug has two failure modes that map onto these two cases: rejecting a
qualifying *junction* sector that should slide (A), and never sliding the
*terminal* strip verts at all because they are routed through the case-(A) gate and
fall through to the meet-point (B). Both are addressed below.

**Leg classification (used by case A).** Classify each unbeveled leg in a sector as
**in-plane** or **silhouette**:

- **In-plane.** The leg has **both** flanking faces and they are (near-)coplanar —
  the surface does **not** bend across the leg. Numerically: the dot of the two
  face normals is within a **tight** tolerance of `+1` or `−1` (essentially exact
  coplanarity — on the order of `1e-4` on the dot, *not* a loose
  several-degree band; a leg whose faces visibly bend is silhouette, not
  in-plane). An in-plane leg is geometrically inert; the surface runs flat through
  it.
- **Silhouette (not-in-plane).** The leg's two flanking faces are **not** coplanar
  (the surface bends across the leg), **or** the leg is missing a flanking face —
  i.e. it is a **radial-1 boundary** leg. Either way it is part of the model's
  silhouette — the kind of edge `loop_slide` wants to follow. Note the boundary-leg
  case: an unbeveled leg with exactly **one** incident face counts as silhouette, not
  in-plane.

  A **wire** (radial-0) spoke is **not** a leg at all in edge mode and therefore is
  not a silhouette candidate — it never reaches this classification, because §7.2.1
  filtered it out of the disk before any leg was named. `loop_slide` must never slide
  a boundvert onto a wire: the sliding is defined by the leg's faces, and a wire has
  none. Read "missing a flanking face" here as **exactly one** face, never zero.

###### 8.8.2.1 Case A — junction-sector firing (`loop_slide`-gated)

For a sector `k` flanked by beveled edges `g_k` and `g_(k+1)`, `loop_slide` fires
**only when both** of these hold:

1. **Exactly one** leg of the relevant kind sits in the sector. Specifically: if
   the sector has **any** silhouette legs, there must be **exactly one** silhouette
   leg (and the slide follows it, ignoring any in-plane legs alongside it); if the
   sector has **no** silhouette legs at all but some in-plane legs, there must be
   **exactly one** in-plane leg (and the slide follows it). A sector with two or
   more silhouette legs, or with zero silhouette and two-or-more in-plane legs,
   does **not** slide — there is no single edge to attach to, so it falls back to
   the §7.6.2 meet-point. (A sector with no unbeveled legs at all is the clean
   two-beveled-edges case of §7.6.2 and never slides.)
2. **The slide "looks good"** — placing the boundvert on the chosen leg must not
   produce a reflex (folded-back) corner on *either* flanking side. Formally, the
   slide is accepted only if **both** sub-meets succeed: the meet of `g_k` against
   the leg, *and* the meet of the leg against `g_(k+1)`. Each sub-meet measures the
   opening angle between the two **un-projected unit edge directions from `v`** (in
   `[0, π]`) and rejects it when it is **degenerate at *either* end** — within a
   small band (~`0.1` rad) of `0` *or* of `π` — or **reflex**. If either side
   fails, the slide is rejected and the sector keeps the §7.6.2 meet-point.

   **The forward/reflex test is taken in the genuine junction *vertex-normal*
   frame, never a face-plane frame.** Reflex means the swept angle from the first
   edge to the second, viewed from the **junction vertex normal** (the average of
   the faces incident to `v`, vertex-normal fallback if degenerate — the same
   normal §8.8.3/§7.5.1 use), exceeds `π`: i.e. `cross(dir_first, dir_second) · n_v
   < 0`. **Do not** substitute a single sector face's plane normal (or a normal
   obtained by first flattening the two edges into a working plane) for `n_v`. On
   an *irregular, non-planar* junction a sector's flanking faces tilt away from the
   true corner normal, so a face-plane reflex test flips sign on exactly the
   off-plane sectors and **wrongly rejects** them — this is the textbook
   "rejects-too-much" under-fire: a junction with two qualifying single-silhouette
   sectors slides only the one whose face happens to align with the frame, leaving
   the other at the meet-point. Both sectors must slide. Use `n_v`, the genuine 3D
   vertex normal, for the sign; use it for the sign **only** (the placement
   distance is the un-projected `offset / sin α` of §8.8.3, not anything read off a
   tilted frame).

If both conditions hold, the chosen unbeveled leg — call it `e_mid` — becomes the
**slide target** and `B_k` is placed by the rule of §8.8.3 below. Otherwise `B_k`
is placed exactly as §7.6.2 specifies.

###### 8.8.2.2 Case B — terminal-edge strip verts (unconditional, *not* `loop_slide`-gated)

At a **terminal** vertex — exactly **one** beveled edge `E` arrives, valence
`n ≥ 3` — there is no second beveled edge and therefore **no two-strip meet-point**
for `loop_slide` to toggle away from. The two strip verts flanking `E` are anchored
to the two legs immediately adjacent to `E` (the leg before `E` and the leg after
`E` in disk order) by the §7.5.1 leg meet, and that **placement recipe is identical
whether `loop_slide` is on or off** — the same §7.5.1 construction runs in both
states (the resulting *position* may still shift indirectly; see the caveat below).
Each strip vert is the offset-line meet
of `E` (carrying the bevel offset) against its adjacent leg taken at **offset 0**.
Because the leg has zero offset its offset line passes through `v` and *is* the
leg's own line, so the leg-relative landing depends on whether the terminal is
planar:

- **Planar terminal** — leg line and `E`'s offset line are coplanar and cross, so
  the meet lands **exactly on the leg's line** (the symmetric cube terminal of §7.4).
- **Non-planar terminal** — the two lines are **skew** (§7.5.1), so the meet is the
  **midpoint of their two closest-approach points**: anchored to the leg by the
  along-leg span clamp (§7.5.2) but sitting **off the leg line by half the
  closest-approach gap** (no perpendicular projection is applied).

The load-bearing property is **not** an "always on the leg line" guarantee — a
correct non-planar terminal is itself off the leg line — but that the placement
*recipe* is `loop_slide`-**independent**: the same §7.5.1 construction runs with the
flag on or off, with no silhouette/in-plane selection and no "exactly one leg"
count. Each strip vert pairs with its **single immediately-adjacent** leg,
irrespective of how many other legs the terminal has or whether those legs bend the
surface.

Throughout this subsection, "`loop_slide`-independent" names the **recipe**, not
necessarily the resulting *position*. The §7.5.1 leg meet consumes the beveled
edge's **reconciled offset** (§7.6.4), so there is exactly **one** indirect channel
by which `loop_slide` can still move a terminal strip vert: when the slide fires at
an **irregular** junction at `E`'s *other* end, the flank-sine ratio ≠ 1 perturbs
`E`'s reconciled offset (§8.8.4) and the change ripples down `E` to the terminal,
shifting the strip vert by a small amount. The *recipe* never changes with the
flag; the *offset it is fed* can. At a symmetric firing junction (ratio `1`, width
pass a no-op) even that channel is silent and the positions are genuinely identical
on vs off (§8.8.5).

This is the load-bearing distinction for fixing an under-fire:

- **Case A is optional and gated** (`loop_slide` on, single qualifying leg, good
  guard) because there *is* an alternative placement — the §7.6.2 two-beveled-edge
  meet-point — that `loop_slide` chooses between.
- **Case B is unconditional** because at a single-beveled-edge terminal the §7.5.1
  leg meet is the *only* sensible placement; there is no two-beveled meet to choose
  it against. An implementation that routes terminal strip verts through the
  case-(A) gate — "is `loop_slide` on **and** is this sector flanked by two beveled
  edges **and** does it hold exactly one silhouette leg?" — answers *no* (a
  terminal has one beveled edge, not two) and wrongly drops the strip verts back
  onto the §7.3 perpendicular-in-face slide that §7.5.1 replaced. (A one-beveled-edge
  terminal has no §7.6.2 two-beveled meet-point to fall to, so the wrong fallback is
  not a junction meet-point but the §7.3 default the leg meet was introduced to
  correct.) The terminal strip verts must instead **always** be placed by the
  §7.5.1 leg meet, in both `loop_slide` states.

So the firing predicate an implementation needs is the **union**: fire case A on
every qualifying junction sector (per §8.8.2.1, in the vertex-normal frame), and
fire case B on every valence-≥3 terminal's two beveled-edge-flanking strip verts
(per §7.5.1), unconditionally. The valence-2 terminal is the lone exception that
does *not* meet a leg — it uses the §7.3 perpendicular-in-face placement (one
adjacent face, no second leg to meet; the valence-2 terminal is otherwise
undocumented) — and is likewise `loop_slide`-independent.

The far legs of a valence-≥4 terminal (legs **not** immediately adjacent to `E`)
also land on their own legs, by a fixed slide of the bevel amount along each (the
§7.5 "on-edge vert" slide); they too are `loop_slide`-independent. Only the apex of
a true multi-beveled-edge junction (case A) is ever toggled by the flag.

##### 8.8.3 The slide placement — meet on the leg's line, then average

When `loop_slide` fires for sector `k` with slide leg `e_mid` between beveled
edges `g_k` and `g_(k+1)`, the boundvert is placed **on the line of `e_mid`**
(the line through `v` along `e_mid`'s direction) instead of at the two-strip
meet-point. The construction treats `e_mid` as a **zero-offset beveled edge** and
solves two ordinary corner meets against it:

1. **Meet `g_k` against `e_mid`.** Take the offset of `g_k`'s side (the
   perpendicular `offset` of the `g_k` strip) and `e_mid` at zero offset, meeting
   at `v`. With the opening angle `α₁` between `g_k` and `e_mid` (measured from the
   normal side), the meet sits a distance `offset / sin(α₁)` **along `e_mid`'s
   direction** from `v`. Call this point `m₁` — it lies on `e_mid`'s line.
2. **Meet `e_mid` against `g_(k+1)`.** Symmetrically, with opening angle `α₂`
   between `e_mid` and `g_(k+1)`, the meet sits `offset / sin(α₂)` along `e_mid`'s
   direction from `v`. Call it `m₂` — also on `e_mid`'s line.
3. **Average.** The boundvert is the **midpoint** of `m₁` and `m₂`:

```text
   B_k = (m₁ + m₂) / 2
```

Both `m₁` and `m₂` lie on `e_mid`'s line, so their midpoint does too — `B_k` ends
up **on the silhouette edge's direction**, which is the whole point: the new vert
slides along the existing edge rather than floating off it at the symmetric meet.
The two sub-meets differ only because the two flanking beveled edges may make
different angles with `e_mid` (an **irregular** junction); their average is the
single compromise point on the leg.

**The on-the-line property is by construction, not by luck — build each sub-meet
as a point parametrised along the leg, never as a 3D line intersection.** This is
the load-bearing detail of the whole slide, and the one most easily lost. Each
sub-meet is

```text
   m₁ = v + (offset / sin α₁) · d_leg
   m₂ = v + (offset / sin α₂) · d_leg
```

where `d_leg` is the **un-projected unit direction of `e_mid` from `v`** —
literally `normalize(P(far_endpoint_of_e_mid) − P(v))`, the leg's own 3D
direction, with **no projection into any face plane or junction-normal plane
anywhere in the formula**. Because both `m₁` and `m₂` are `v` plus a scalar times
*this same un-projected `d_leg`*, they lie on `e_mid`'s 3D line **exactly**, to
floating-point round-off — and so does their midpoint `B_k`. There is no separate
"project the result back onto the leg" step because there is nothing to project:
the point is generated on the line in the first place.

Two ways an implementation drifts the slid boundvert **off** the leg's line (the
divergence to guard against — any non-zero perpendicular distance from `e_mid`'s
line is a bug, not a tolerance artefact):

- **Computing the sub-meet as a 3D line–line intersection** (intersect `g_k`'s
  perpendicular offset line with `e_mid`'s line, take the crossing point). In 3D
  those two lines are generally **skew** at an irregular junction, so there is no
  true crossing; a "nearest point between the lines" or a planar-intersection
  fallback then lands `m₁` slightly *off* `e_mid`. Use the parametric `v + t·d_leg`
  form above instead — it cannot leave the line.
- **Reading `sin α` or `d_leg` off a tilted working frame.** The angle `α₁`/`α₂`
  is the genuine 3D angle between the two **un-projected** incident-edge unit
  directions (`d_leg` and the beveled edge's own direction from `v`), and `d_leg`
  in the slide formula must be that same un-projected vector. If the construction
  first flattens both edges into the junction's average-normal plane (a habit
  carried over from the perpendicular-in-face slide of §7.3 / §7.5.1) and then
  slides along the **projected** leg direction, the result is offset out of
  `e_mid`'s plane by the tilt between the leg and that working plane — a small but
  real off-line displacement that grows with how non-planar the junction is. The
  leg slide shares **none** of §7.3's face-plane machinery: §7.3 deliberately
  slides *within* a face plane, whereas the leg slide deliberately slides *along
  the edge itself*, so a projection that is correct for §7.3 is exactly the wrong
  move here. The normal side is consulted **only** to classify the angle as
  forward vs. reflex in the §8.8.2 "good" guard; it never enters the position of
  `m₁`, `m₂`, or `B_k`.

Irregular junction: `g_k` makes a *shallow* angle `α₁` above `e_mid` while
`g_(k+1)` makes a *steep* angle `α₂` below it (`α₁ ≠ α₂`). The two legs are
visibly unequal — `g_k` lies nearly flat against `e_mid`, `g_(k+1)` drops away
steeply — so the bisector of the sector tilts *downward* off `e_mid`. That tilt
pushes the §7.6.2 meet `M` off the leg, while the slid `B_k` stays on it:

```
   sector between g_k and g_(k+1), silhouette leg e_mid between them.
   g_k is shallow (small α₁, nearly flat); g_(k+1) is steep (large α₂):

         g_k  (shallow, small α₁)
           \___                         loop_slide ON: B_k slides onto e_mid:
   v *--------\------·-------- e_mid       m₁ = offset/sin(α₁) along e_mid
        \             B_k(slid), on e_mid m₂ = offset/sin(α₂) along e_mid
         \                                B_k = (m₁+m₂)/2, ON the e_mid line
          \   · M  ← §7.6.2 meet,
           \         off e_mid's line   loop_slide OFF: B_k at the two-strip
            \                            meet-point M, which the unequal legs
             \  g_(k+1) (steep, α₂)      tilt below e_mid (off its line)

   (the bisector tilts down because α₁ ≠ α₂, so M floats off e_mid while B_k
    stays on it — M ≠ B_k exactly when the junction is irregular)
```

Two edge cases of the construction:

- **One sub-meet fails the angle test** (one side reflex/degenerate but the slide
  was still accepted because the *other* side and the §8.8.2 "good" check
  passed): use the surviving sub-meet's point directly as `B_k` rather than
  averaging a missing one.
- **Both sub-meets degenerate** (all three lines collinear): fall back to a plain
  fixed slide along `e_mid` by `g_k`'s offset. (This is a rare safety net; the
  §8.8.2 "good" guard normally rejects the slide before this is reached.)

For the **`PERCENT`** and **`ABSOLUTE`** `offset_type` modes (§4.3) the slide
along `e_mid` is even simpler — it ignores the angle solve entirely and slides a
fixed distance along `e_mid` (a fraction of `e_mid`'s length for `PERCENT`, the
raw `offset` for `ABSOLUTE`), since those modes already define the slide as a
length along an edge.

###### 8.8.3.1 The slide runs *twice*, and the final apex sits on the reconciled offset

The `offset` in the `m₁`/`m₂` formulas above is **not** the user offset on the
final apex — it is whatever offset each flanking edge carries **at the moment the
slide is evaluated**, and the slide is evaluated in **both** placement passes of
§7.6.4.5:

- **Construct pass.** Each flanking edge carries the *spec* offset `O`, so
  `m₁ = v + (O / sin α₁) · d_leg` and `m₂ = v + (O / sin α₂) · d_leg`. Because the
  junction is irregular, `α₁ ≠ α₂`, so the two sub-meets sit at **different
  distances** along the leg and the apex lands at their average,
  `(O/sin α₁ + O/sin α₂)/2`.
- **Rebuild pass.** The flanking edges now carry their **reconciled** offsets
  (§7.6.4.3): the `g_k` side carries `o₁` and the `g_(k+1)` side carries
  `o₂ = r · o₁`, where `r = sin α₂ / sin α₁` is the very flank-sine ratio this
  slide recorded (§8.8.4). Substitute:

  ```text
     m₁ = v + (o₁ / sin α₁) · d_leg
     m₂ = v + (o₂ / sin α₂) · d_leg = v + (r·o₁ / sin α₂) · d_leg
        = v + (o₁ / sin α₁) · d_leg          (since r = sin α₂ / sin α₁)
  ```

  The reconciliation makes the two sub-meets **coincide**: `m₁ = m₂`, so the
  average is exact and the apex lands at

  ```text
     B_k = v + (o₁ / sin α₁) · d_leg
  ```

This is the load-bearing point for matching the oracle's apex: the slid apex must
be **re-placed in the rebuild pass off the reconciled offset `o₁`**, not left at
its construct-pass average `(O/sin α₁ + O/sin α₂)/2`. The two differ because the
construct pass averages two *unequal* spec sub-meets, while the rebuild pass
evaluates a single *reconciled* point. For a typical irregular junction the gap is
a few parts in ten thousand of the slide distance — small, but well above an
isomorphism comparison's position bucket, so it shows up as a persistent residual
if the apex is placed only once.

It is **entirely an along-leg (slide-distance) difference, not a lateral one.**
Both the construct-pass average and the rebuild-pass reconciled point are built as
`v + scalar · d_leg` (§8.8.3's on-the-line construction holds in *both* passes), so
both lie on `e_mid`'s line; the only thing that changes between them is the scalar
distance along the leg. There is **no lateral degree of freedom** at an irregular
junction — the guide's on-the-line placement (`B_k = (m₁+m₂)/2`, both terms along
`d_leg`) is correct, and an apparent off-leg drift of order `1e-4` is *not* a
missing lateral rule. Concretely, decomposing such a residual against `e_mid`'s
line splits it into:

- an **along-leg** component (the dominant part) — the construct-vs-rebuild
  distance gap above, which closes once the apex is re-placed off the reconciled
  offset; and
- a **perpendicular** component of order `1e-5` (a few position buckets) — pure
  single-precision round-off of an answer that is exactly on the line, the same
  numerical artefact class as the asymmetric-fan f32 case in
  [`SOLIDIFY.md`](SOLIDIFY.md) §7.4. This component has no geometric meaning and
  no rule to reproduce; it is round-off, not placement.

So the apex residual **co-resolves with §7.6.4**: pin the reconciled offset
(§7.6.4.2's `0.2` weight, §7.6.4.3's closed form) *and* re-place the apex from it
in the rebuild pass (§7.6.4.5), and the along-leg gap collapses to the `1e-5`
round-off floor. No separate lateral construction is needed or correct.

##### 8.8.4 The recorded flank-sine ratio (interaction with the width pass)

The slide also records a scalar on the boundvert, the **flank-sine ratio** — the
ratio between the two distances the two flanking meets travelled along `e_mid`.
Because each flanking meet sits `offset / sin(α)` along `e_mid` (§8.8.3), and the
shared `offset` cancels, that ratio is

```text
   flank_sine_ratio = sin(α₂) / sin(α₁)
```

a pure measure of how lopsided the two flanking angles are. The `α₁` and `α₂`
here are the **same un-projected 3D angles** that place `m₁` and `m₂` in §8.8.3 —
the genuine angles between each beveled edge's own direction from `v` and the
leg's un-projected direction `d_leg`. So a slide that mis-reads those angles off a
tilted working frame corrupts **both** the slid boundvert's position (§8.8.3) and
this ratio, and the corrupted ratio then perturbs the adjacent boundverts when the
§7.6.4 width pass redistributes the flanking offsets: the off-leg slide point and
the small drift of its neighbours are **one** root cause, not two, and fixing the
§8.8.3 construction fixes both.

There is one boundary that needs an **explicit guard**. The formula
`sin(α₂) / sin(α₁)` is only well-behaved while both flanking angles stay away from
zero. If the `g_k` flanking edge becomes **collinear with `e_mid`** (its opening
angle `α₁` collapses to zero), then `sin(α₁) → 0` and the ratio **diverges** —
the expression as written blows up toward `+∞` (and to NaN at exactly zero),
not toward any finite value. So this is *not* a natural limit of the formula;
left unguarded it produces a blow-up and a wildly mis-placed boundvert.

The implementation must therefore **test the denominator (and numerator)
explicitly**: when `sin(α₁)` or `sin(α₂)` falls below a small tolerance, do **not**
evaluate the ratio — **set `flank_sine_ratio = 1` directly** as a deliberate
override of the divergent expression. The design reason this override is the
right value (rather than, say, a clamp to some large finite number) is that a
flanking edge collinear with `e_mid` imposes **no finite travel constraint** on
that side: with one side unconstrained there is nothing to be lopsided *against*,
so treating the two sides as making **equal demands** on the leg is the sensible
behaviour, and a balanced ratio of `1` introduces no bias. But it is an explicit
guard against a divergent denominator, not a value the formula would yield on its
own. Concretely: compute `sin(α₂) / sin(α₁)` only in the regular regime where both
sines exceed the tolerance, and short-circuit the near-zero cases to `1`.

The flank-sine ratio is consumed by the **width-reconciliation least-squares** of
§7.6.4: a slid boundvert constrains its two flanking edges' offsets to be in this
ratio rather than equal, so the width pass keeps the strips consistent with the
boundvert actually sitting on `e_mid`. At a *symmetric* junction `α₁ = α₂` so the
ratio is `1` and the constraint reduces to "equal offsets" — the same thing the
non-slid junction would have used. The ratio only bites at an irregular junction,
which is exactly the regime where the slide itself bites (§8.8.5). An implementor
landing `loop_slide` at `segments = 1` must thread the flank-sine ratio into the
width pass; otherwise the two flanking strips will not meet the slid boundvert
flush.

Crucially, this redistribution is **not local to the apex boundvert**. Because the
width pass solves the per-edge offsets over the whole chain/cycle of beveled edges
(§7.6.4), the offsets it shifts in the flank-sine ratio propagate **along each
flanking edge to that edge's far end**. When a flanking edge's far end is a
terminal close (§7.5.1), the terminal strip verts there are placed from the *same*
reconciled offset, so they **move too** — by the ripple the redistribution carries,
not by any change to their placement recipe. At a firing irregular junction the
slide's footprint therefore reaches past the apex sector to the terminal strip
verts at the far ends of its two flanking edges (this is the basis for §8.8.5's
treatment of termini). At a symmetric junction the ratio is `1`, the pass is a
genuine no-op, and nothing ripples — the far ends keep their spec-offset placement.

##### 8.8.5 The observability regime — irregular junctions only

`loop_slide` is **invisible** at a symmetric junction and only changes the result
at an **irregular** one. This follows directly from §8.8.3: the slide point is the
average of `offset/sin(α₁)` and `offset/sin(α₂)` along `e_mid`, while the default
meet (§7.6.2) sits on the angle bisector of `g_k` and `g_(k+1)`.

- **Symmetric junction** — the two flanking beveled edges make **equal** angles
  with the silhouette leg (`α₁ = α₂`), and the leg lies on the bisector. Then the
  slid point and the bisector meet-point **coincide** (both land on `e_mid`, at
  the same distance), so `loop_slide` on and off produce the identical mesh. A
  regular fan, an axis-aligned cube corner with equal offsets, or any junction
  whose silhouette leg already bisects its two beveled neighbours shows **no**
  difference.
- **Irregular junction** — the two flanking beveled edges make **unequal** angles
  with the leg (`α₁ ≠ α₂`), so the silhouette leg is **off** the bisector. Now the
  bisector meet-point floats off `e_mid`'s line, while the slid point stays on it:
  the two placements **differ**, and `loop_slide` visibly pulls the boundvert back
  onto the existing edge. The asymmetry can come from unequal incident-face angles,
  an off-centre silhouette leg, or a non-symmetric valence-≥3 corner.

So to **observe** `loop_slide` as a behaviour (not a no-op) the test fixture must
present an **irregular junction with a single silhouette leg in one sector** — a
corner where one unbeveled edge bends the surface and the two beveled edges
flanking that sector arrive at unequal angles. Beveling those two flanking edges
(leaving the silhouette leg unbeveled between them) then lands one boundvert at
two different positions depending on the flag, which the §9 position-sensitive
canonical form distinguishes while the topology stays identical (same V/E/F, same
incidence — only one vertex moves). A symmetric corner, or a sector with zero or
multiple silhouette legs, would leave `loop_slide` a no-op and make the pin
vacuous; the contrast assertion (`loop_slide` on ≠ off on the irregular fixture)
guards against that vacuity.

The **terminal** strip verts (case B, §8.8.2.2) take the same §7.5.1 leg-meet
*placement recipe* in *both* `loop_slide` states — that recipe is flag-independent,
exactly as §8.8.2.2 says. But their resulting *positions* are **not**
unconditionally identical on vs off. The leg meet consumes the beveled edge's
**reconciled offset** (§7.6.4), and at a firing **irregular** junction the
flank-sine ratio ≠ 1 redistributes that offset (§8.8.4). The redistribution
ripples along the beveled edge to its **far end** — the terminal strip vert — which
therefore shifts between `loop_slide` on and off, by a small ripple rather than a
recipe change. So the cases split:

- At a **symmetric / regular** firing junction the flank-sine ratio is `1`, the
  §7.6.4 width pass is a genuine no-op, the beveled edges keep their spec offsets,
  and the terminal strip verts **are** position-identical on vs off. (This is the
  only case an earlier "termini are static" reading covered; it remains correct,
  but it is the special case, not the general rule.)
- At an **irregular** firing junction the ratio ≠ 1 pulls the two flanking edges'
  offsets apart, and the terminal strip verts at those edges' far ends **move**
  between on and off. On `Fixture::irregular_apex_junction` the oracle shifts all
  four terminal strip verts (the two strips at each of the two terminal endpoints)
  by ~3.5e-3; they are emphatically **not** static. A candidate that leaves them
  put has *missed the ripple*, not preserved a correct invariant.

The observable on ≠ off difference therefore has **two** contributions, both
flowing from the slide: the **direct** placement change at the apex boundverts
(case A, §8.8.3) and the **indirect** offset-ripple at the terminal strip verts
(case-B recipe, §7.6.4 offsets driven by the §8.8.4 ratio). When reading a
cross-backend dump, the failure modes have **distinct** signatures:

- **Case-A under-fire (§8.8.2.1)** shows up at a **junction apex sector**: its
  boundvert position **differs from BMesh's on-state** because the candidate left it
  at the §7.6.2 meet-point — i.e. matching the off-state — on a sector that should
  have slid. With `loop_slide` on BMesh slides *every* qualifying junction sector,
  so a candidate that slides only one of two qualifying single-silhouette sectors,
  leaving the other at the meet-point, is the textbook under-fire.
- **Case-B missing-ripple (§8.8.2.2 / §7.6.4)** shows up at a **terminal strip
  vert**: the candidate keeps it **position-identical on vs off** at an irregular
  firing junction where the oracle moves it by the ~3.5e-3 width-pass ripple. The
  signature is on **==** off at a terminal where BMesh shows on ≠ off — the
  candidate placed the terminal from the **spec** offset instead of the
  flank-sine-reconciled offset (§8.8.4), i.e. it never threaded the ratio into the
  §7.6.4 pass. The cure is the width-pass ripple, not a per-flag terminal recipe.
- **Case-B routing bug (§8.8.2.2)** is the *opposite* mistake: the candidate makes
  the terminal *placement recipe* depend on the flag — e.g. by routing the vert
  through the case-A gate, which reverts it to the §7.3 perpendicular slide in the
  off-state. This produces a **gross** on ≠ off displacement (a swapped
  construction), not the few-thousandths offset-ripple. Distinguish the two case-B
  modes by **magnitude and recipe**: a small on ≠ off shift that tracks the
  reconciled offset, same §7.5.1 recipe both sides, is *correct*; on == off where
  the oracle ripples is the missing-ripple bug; a gross relocation that swaps the
  construction is the routing bug. Leg-relative position is uninformative for any of
  them — a non-planar terminal is off the leg line in both states regardless.

##### 8.8.6 Dependency summary

`loop_slide` depends **only** on the landed [P] / single-segment junction
meet-point (§7.6.2) plus the width pass (§7.6.4) it feeds the flank-sine ratio
into. It does **not** depend on the multi-segment vmesh fill ([V-ADJ], §8.5.5),
nor on profile sampling ([S], §8.6): the slide moves a *boundvert* (a
patch-boundary point), and the boundvert ring is §8.2.1-established to be
segment-count-independent. The interaction with **miters** ([M], the DAG entry in
§8.1; stub in §8.4) is real but layered: a
miter reshapes specific boundverts *after* placement, so where both apply the
slide runs first and the miter adjusts its output — but neither requires the
other to land, and `loop_slide` is fully realisable at `segments = 1` with no
miters. This makes [L] a sibling of [W] (§8.7.5): an offset/placement perturbation
that the earlier blanket "blocked on the vmesh machine" annotation **over-scoped**.
The only genuine prerequisite is the junction meet-point that is already landed.

#### 8.9 [M] Miters — reshaping the corner at reflex / non-reflex junctions

A **miter** changes how a junction's corner is closed when the two beveled
edges flanking a sector meet at an extreme angle. By default the bevel makes a
**sharp** corner: the two flanking strips bend flush around the §7.6.2
meet-point and come to a single point — the V-join the foundational junction
already builds. The `miter_outer` and `miter_inner` parameters replace that
single point at the **reflex** (outer) and **non-reflex** (inner) corners with a
small **fill** — either a flat strip (`PATCH`) or a rounded arc (`ARC`) — pushed
out from the junction. `spread` controls how far the inner fill is pushed.

Miters are a **boundvert-ring perturbation plus a small extra fill**, layered on
top of an existing patch fill: like [L] (§8.8) and [W] (§8.7) they reuse the
landed [P] meet-point (§7.6.2) and add **no new placement solver**. What they do
add is one or two **extra boundverts** in the affected sector, a **repositioning
rule** for the sector's boundverts, and a dedicated **miter profile** (a
circular arc) that the [V-*] fill (§8.5 / §8.3) spans. This section pins which
sector each miter fires in, how many boundverts it adds, where they go, and what
shape the fill takes.

**Postcondition / invariant.** After the [M] stage each affected sector's corner
is closed by the chosen miter fill rather than a single V-join: the junction's
boundvert ring has gained the extra arc-start / patch-start boundverts, each such
start carries a circular miter profile, and both the §7.6.2 meet-point solve and
the unaffected sectors of the patch are left untouched. A junction has at most
one reflex sector, so it gains **at most one** outer miter and **any number** of
inner miters.

##### 8.9.1 The reflex / non-reflex sector classification

The miter that applies to a sector is selected by the **swept angle of the
sector itself** — the angular span, measured around the junction vertex on the
surface side, between the two consecutive *beveled* edges that flank it. Recall
(§7.6.1) that sector `k` lies between consecutive beveled edges `g_k` and
`g_(k+1)`, and may contain absorbed unbeveled legs. The question is whether that
span is **less than 180°** (a **non-reflex** sector) or **more than 180°** (a
**reflex** sector):

```text
  non-reflex sector            reflex sector                  straight
  (narrow swept angle)         (wide swept angle)             (swept ≈ 180°)

   g_k        g_(k+1)             g_k g_(k+1)              g_k          g_(k+1)
      \      /                      \ /                      \            |
       \    /                        v                        ─────────────
        \  /                ________/ \________                     v
         v                 /                   \
   sector = the wedge     |   sector = the WIDE  |          edges nearly
   BETWEEN the two         \  > 180° span that   /          (anti-)parallel;
   edges (< 180°)           \ WRAPS the far side/           the wedge spans
                             ‾\‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾/‾             ≈ 180°, so no
                               ‾‾‾‾‾‾‾‾‾‾‾‾‾‾                miter fires
      miter_inner applies      miter_outer applies        neither applies
```

The contrast the middle panel must convey: in the non-reflex panel the two
beveled edges spread apart and the sector is the small wedge *between* them; in
the reflex panel the two beveled edges are **bunched close together** (a narrow
gap on the bevel-strip side) so the sector is the **large region that wraps
around the far side** — the arc swept below the bunched edges is the `> 180°`
span the outer miter fills, *not* the narrow gap between the edges themselves.

A reflex sector is **not** a "concave corner of the surface" — it is a sector
whose two flanking beveled edges leave a **wide (`> 180°`) gap** between them
with no beveled edge crossing it. This happens at the **outer** side where the
run of beveled edges turns a corner, or when several beveled edges are *bunched*
within a narrow arc of a higher-valence junction so the rest of the disk is one
wide unbeveled sector. A plain convex solid corner (a cube corner, a closed fan)
has every sector spanning `< 180°` and therefore only ever drives the **inner**
miter — `miter_outer` is invisible there. To exercise the outer miter you need a
junction whose beveled edges genuinely leave a `> 180°` sector (e.g. beveling
three of the six fan edges at a vertex, so the three span `120°` and the gap
spans `240°`).

- **Straight.** The two edge directions are nearly (anti-)parallel. No miter
  fires; the sector keeps its single §7.6.2 meet-point. (A nearly-parallel
  sector is the §7.6.2 collinear/anti-parallel special case.)
- **Non-reflex (the narrow-swept-angle case).** The sector spans less than 180° —
  the common case (every cube-corner / closed-fan sector is non-reflex).
  `miter_inner` governs it.
- **Reflex (the wide-swept-angle case).** The sector spans more than 180°.
  `miter_outer` governs it.

The decision is a **signed** test, not the raw `[0, π]` angle between the two
edge directions: take the two unit edge directions toward `v` (i.e. `v − other`)
along `g_k` and `g_(k+1)`, compute their cross product, and compare it against a
**reference normal** — the reference *forward* incident face just past `g_k` in
the disk, falling back to the reference *back* incident face just before
`g_(k+1)`, and finally to the junction vertex normal `n_v` if neither exists.
When `cross · n_ref < 0` the sector is reflex (the wide swept angle); otherwise
it is non-reflex (the narrow swept angle).
The sign is **winding-invariant** (reversing the surface orientation flips both
the disk-walk direction *and* the reference normal, leaving the product
unchanged), so it is an intrinsic property of the *beveled-edge layout*, not of
the mesh winding. The same caveat as §8.8.2.1's `loop_slide` test applies: the
reference must be a genuine incident-face (or vertex) normal, never a flattened
working-plane normal, or off-plane sectors at an irregular junction flip sign.

A junction can have **at most one reflex sector** (the beveled edges can leave
only one `> 180°` gap as the disk is walked), so there is **at most one outer
miter per beveled vertex**. There can be several non-reflex sectors, so a
junction may carry **several inner miters** at once.

**A firing margin sits just past 180°.** Two distinct notions of "reflex" are in
play here and must be kept apart. One is the *swept-angle* measure of the
preceding panels: a sector whose flat angular span exceeds 180° is reflex **by
definition**. The other is what actually *fires* the outer miter: the sector
**passes the signed 3-D test** of the paragraph above (`cross · n_ref < 0` in the
genuine vertex-normal frame). These two are not the same predicate, and the gap
between them is observable. Beveling three adjacent of a five-edge fan (gap
`= 360° − 2·72° = 216°`) is plainly reflex by the swept-angle measure, yet the
outer miter is observably **inert** there — `SHARP`, `PATCH`, and `ARC` all
produce the identical mesh — whereas the three-of-six fan (gap `240°`) and
three-of-eight fan (gap `270°`) both engage. So the swept gap that *fires* the
outer miter, across the fixtures we have measured, sits somewhere between `216°`
and `240°`, not at `180°`.

The honest framing is that this margin is **empirically bounded** (`216°`–`240°`
on the fans above) with an **unproven mechanism**. The hypothesis — consistent
with the data but not derived from first principles here — is that the margin is
not a separate rule at all but a *consequence* of evaluating the signed test
faithfully in the true vertex-normal frame against an incident-face reference: a
sector that is only modestly past 180° by its flat swept angle can still sit on
the non-reflex side of the genuine 3-D sign boundary, because the fan's
out-of-plane fold and the choice of reference normal — not the flat span — decide
`cross · n_ref`'s sign. (For a perfectly planar fan a 216° gap is *not* near the
flat sign boundary; the margin only makes sense once the junction's real 3-D fold
is taken into account, which is exactly why a flattened-plane test mis-predicts
it.) Two practical consequences:

1. **Implement the signed 3-D test faithfully; do not approximate it.** Evaluate
   `cross · n_ref` in the genuine vertex-normal frame against an incident-face
   reference exactly as §8.9.1 above describes, and let the firing behaviour
   *emerge* from it. Do **not** substitute a naive flat swept-angle `> 180°`
   check (it over-classifies — it would fire the inert `216°` case), and do
   **not** hard-code an angular cutoff interpolated from the `216°`/`240°` data
   points (it would be wrong for junctions whose 3-D fold differs from these
   fans). The margin is a property of the signed test, not a constant to encode.
2. **A test that means to *exercise* the outer miter must use a comfortably wide
   gap** — the worked `240°` three-of-six fan, or wider — rather than a gap
   sitting just over `180°`, or the "miter fires" assertion has nothing to bite
   on.

##### 8.9.2 The outer miter (reflex sector)

The outer miter only engages when **both** hold: the junction has `s ≥ 3`
beveled edges, and it has a reflex sector **past the §8.9.1 firing margin** (a
modestly-reflex `216°` gap will not fire it — see §8.9.1). With fewer than three
beveled edges `miter_outer` is forced to `SHARP` regardless of the parameter —
a two-edge junction's single sector is treated as a plain meet. The reflex
sector's **leading beveled edge** — the `g_k` of the meet pair below — anchors the
repositioning below.

Let `B_1` be the sector's existing meet-point boundvert (§7.6.2), placed where
`g_k` and `g_(k+1)` cross. The two non-sharp modes rebuild the sector differently:

- **`PATCH` (a flat fill).** Add **two** new boundverts, giving the sector the
  triple `B_1 → B_2 → B_3`. `B_1` is tagged a **patch start**. `B_2` is the
  *middle* of the patch; any unbeveled legs the sector absorbed (§7.6.1) attach
  to `B_2` rather than to `B_1`. The patch is a short **flat quad strip** laid
  across the corner where the sharp V-join would have come to a point.
  `B_2` is **not** repositioned: it stays at the stored §7.6.2 meet-point while
  the reposition (below) slides only the two *ends* `B_1` and `B_3` back along
  their beveled edges. So the flat strip is a shallow **tent** — its two ends
  pulled back level with the neighbouring boundverts, its apex `B_2` still at the
  original reflex corner — rather than a chord flush between the two repositioned
  ends. This is the sole placement difference from `ARC`, which retains the
  meet-point only as its profile's *control* corner (§8.9.5) and adds no ring
  vertex there.
- **`ARC` (a rounded fill).** Add **one** new boundvert, giving the pair
  `B_1 → B_3`. `B_1` is tagged an **arc start**, and the *original* meet-point
  position is stored as the arc's **midpoint** — the stored arc midpoint of the
  boundvert's profile. That stored value is the circumscribing-square corner (a
  control point, not a point on the arc); the fill is a circular arc inscribed in
  that square, bulging out *toward* it (§8.9.5).

In both modes the new last boundvert `B_3` takes over `g_(k+1)`'s left side
(`g_(k+1)` now meets `B_3` instead of `B_1`), and `B_1` keeps `g_k`'s right
side. The added boundverts are first created **coincident** with `B_1` at the
meet-point and then moved by the repositioning rule.

**Repositioning (the outer-miter reposition step).** The two end boundverts `B_1`
and `B_3` are slid **back along their own beveled edges** until each lands in the
plane its neighbouring boundvert occupies, so the miter fill meets the adjacent
strips flush:

- `B_1` moves to the intersection of *(the line through the stored midpoint
  along `g_k`'s direction)* with *(the plane through the boundvert that
  precedes `B_1` in the ring, whose normal is `g_k`'s direction)*. In words:
  slide `B_1` along the reflex edge until it is level (perpendicular-to-the-edge)
  with the boundvert before the miter.
- `B_3` moves the same way using the **other** flanking beveled edge of the
  reflex sector (the edge that now meets `B_3`) and the plane through the
  boundvert that follows `B_3` in the ring.

If a line/plane intersection degenerates (parallel), fall back to a fixed slide
of `offset / (segments / 2)` along the edge — the outer miter only fires when
`segments ≥ 2` (it rides the [V-ADJ] grid, §8.9.5), so the divisor is `≥ 1` and
this fallback never divides by zero. **`spread` is not used by the outer
miter** — its placement is fully determined by the two neighbour planes.

**The reposition inherits the §7.6.2 meet-point — get that meet-point right
first.** The reposition above is a *relative* move: it slides `B_1`/`B_3` along
their edges starting from the stored meet-point `B_1`'s original §7.6.2
position (the reflex sector's boundvert). So the final arc-end positions are only
as correct as that inherited meet-point. This is the subtle failure mode worth
calling out explicitly, because a reflex sector is a **non-planar single-face
sector** and so is exactly where the §7.6.2 case-1 sector-normal choice bites: if
the meet-point was built with the reflex *face's* Newell normal instead of the
**edge-span cross product** (§7.6.2 case 1), it starts `~0.3` unit off along the
edge, and the reposition — though itself exact — faithfully carries that error
into `B_1`, `B_3`, the arc bulge, and every fill vertex the arc feeds. On the
single-face reflex fixture the correct chain is: §7.6.2 (edge-span normal) places
the reflex meet-point at `(0, -0.24495, 1.24495)`; the reposition then slides the
`ARC` arc-start back along its apex edge until level with the preceding
narrow-sector boundvert `(0.19480, 0.46937, 0.60908)`, landing the arc end at
`(0.51500, 0.27005, 0.72995)` — the live oracle value. Building the meet-point
with the face normal instead starts it at `(0, -0.21381, 0.94655)` and the same
reposition lands the arc end short. The reposition formula in this subsection is
**not** the thing to change to fix that divergence — the fix is upstream in §7.6.2.
(The flat-on-rim `z = 0` boundverts a reader may notice near the *un-beveled ends*
of the apex edges — e.g. `(0.90964, 0.94068, 0)` and `(0, 1.35435, 0)` — are a
*separate* mechanism again: they are **terminal far-end** cross-section samples,
flattened by the §8.2.2.1 terminal plane override, not outputs of this reflex
reposition at all.)

**Worked single-face `PATCH` on the same fixture.** `PATCH` reuses the *identical*
end reposition — its `B_1` and `B_3` land at the same `(∓0.51500, 0.27005,
0.72995)` the `ARC` arc-ends do, because the reposition slides the two flanking
edges' ends the same way regardless of miter mode. What differs is the middle:
`B_2` is left at the retained meet-point `(0, -0.24495, 1.24495)` (the §7.6.2
reflex crossing, unmoved), so the ring gains a third boundvert there. The two
flat chord profiles are then sampled at their straight segment-midpoints
`½(B_1 + B_2) = (∓0.25750, 0.01255, 0.98745)` — no bulge. The contrast to `ARC`
is exact and local: `ARC` keeps `(0, -0.24495, 1.24495)` only as its profile's
*control* corner and emits a single **pulled-in** bulge sample at `(0, 0.05673,
0.94327)` (a fraction `√2 − 1` off the chord toward that corner, §8.9.5), adding
no ring vertex at the corner; `PATCH` promotes the corner itself to the ring
boundvert `B_2` and emits two **un-pulled** flat samples flanking it.
*(Both quoted sample values are exact **as emitted** here only because this
fixture's chains are `segments = 2` **symmetric** cells — the arc's legs
`|midpoint − B_1| = |midpoint − B_3| = 0.892` — so the §8.2.2.1.1 boundary resample
is the identity on them. In general the raw profile point is the fill's **coarse
control point** and the emitted rim vertex is its §8.2.2.1.1 chord-fraction
resample; on a skewed cell, or at any non-power-of-two `segments`, the two differ.
See §8.9.5.1.)* Feeding
either enlarged ring through the §8.5.5.5 general grid (§8.9.5) yields the `+1`
(ARC) / `+2` (PATCH) boundvert deltas of §8.9.6 and the distinct `V/E/F` totals
the §9 A/B compare reads from the oracle.

**Single-face vs multi-face reflex sectors.** The `B_1 → B_3` construction above
is complete for a **single-face** reflex sector: one whose `> 180°` gap wraps a
*single* incident face with **no** absorbed unbeveled legs (§7.6.1) between its
two flanking beveled edges. That is the case where the reflex sector's two
flanks are consecutive beveled edges in the disk (nothing between them), so the
arc's two ends `B_1` and `B_3` are the *only* new boundverts the reflex face
needs, and the reflex face's boundary re-stitches to that pair exactly like a
non-miter junction sector (§7.6.3). A closed solid whose reflex apex has *exactly*
`s` beveled edges and no others (so the wide gap is one face) is single-face; this
is the minimal outer-miter shape.

A **multi-face** reflex sector is one whose `> 180°` gap **absorbs one or more
unbeveled legs** (§7.6.1) — the flanking beveled edges are *not* disk-adjacent,
and the run of unbeveled legs between them belongs to two or more faces that the
sector wraps. The `PATCH` bullet above already routes those absorbed legs to its
middle boundvert `B_2`. The `ARC` mode has no `B_2`, so the absorbed legs cannot
all attach to one point; instead they are **distributed along the arc's
profile samples**. Because the outer miter always rides `segments ≥ 2`
(§8.9.5), the arc between `B_1` and `B_3` is realised as a chain of `segments + 1`
profile-sample vertices indexed `0 … segments`: index `0` sits at the `B_1` end,
index `segments` at the `B_3` end, and index `segments / 2` is the arc's bulge
midpoint (§8.9.5) — for **odd** `segments` the two central interior samples are
equidistant from the bulge, and the floor index `segments / 2` selects the
**leading** of the two (biased toward the `B_1` end), not the exact 45° bulge
sample (which falls between them). Walk the absorbed legs in disk order across the reflex gap and
assign each a **profile-sample index**:

- the **first half** of the legs (the ones nearer the `B_1` flank) attach at
  sample index `0`;
- the **second half** (nearer the `B_3` flank) attach at sample index
  `segments`;
- if the leg count is **odd**, the single middle leg attaches at the bulge
  sample index `segments / 2`.

Each absorbed leg's far endpoint then re-stitches to the arc profile-sample
vertex at its assigned index rather than to a boundvert. This is the
**corner-opening** the reflex face needs: the multi-face reflex face that used to
close at the single meet-point now closes along a *run* of the arc's sample
vertices (from one leg's assigned sample, through the intervening samples,
to the next), so its rebuilt boundary threads through the arc instead of pinching
to a point. Note the two arc-end anchors — index `0` and index `segments` — are
**not** interior samples: they coincide with the `B_1` / `B_3` ends of the arc.
The interior samples (`0 < index < segments`) are **always** materialised as part
of the arc profile (§8.9.5) — they exist whether or not a leg is assigned to one.
What a leg *landing* on an interior sample changes is only where a face boundary
falls: a leg pinned to `s_i` splits the run there (two faces each stop at `s_i`),
whereas an interior sample no leg lands on is *threaded* by the single face that
straddles it. The precise per-face boundary sequence this produces is pinned for
`ARC` in §8.9.2.2 (even `segments`) and §8.9.2.3 (odd `segments`).

###### 8.9.2.1 Multi-face reflex PATCH closure

The multi-face paragraph above fixes *where* each absorbed leg lands: for `PATCH`,
**every** absorbed leg attaches to the single middle boundvert `B_2` (§8.9.2). The
remaining piece is the **face-boundary rebuild** it implies — what vertex sequence
bounds each reflex face once its shared apex corner is opened. For `PATCH` this is
a bounded rule, pinned here to implementable depth. (For `ARC` — which tiles a
sampled run instead of fanning to a hub — the analogous rule is pinned in §8.9.2.2
for even `segments` and §8.9.2.3 for odd `segments`.)

**`PATCH` closes the reflex hole by a fan to a single hub — it does *not* tile a
run.** This is the load-bearing correction: an earlier reading of this section had
the reflex faces distributed across the `B_1 → B_2 → B_3` ring run by a monotonic
per-leg index assignment, with two faces growing to quads at the index steps. A
fresh oracle read-back (face→vertex incidence, not just positions) **refutes**
that. What BMesh actually does:

- `B_2` — the retained meet-point promoted to a real ring vertex (§8.9.2) — is the
  reflex sector's **SHARP V-join crossing** (§7.6.2), lifted to where the two
  flanking beveled edges' offset planes meet, a point that sits *above* the
  vanished apex. `B_2` becomes a **fan hub**.
- **Every** reflex face that used to close at the apex now closes at `B_2`: its
  apex corner is simply **relabeled to `B_2`**. The absorbed rim vertices between
  the two flanks are unbeveled and untouched, so each interior reflex face keeps
  its two rim vertices and gains `B_2` as its third corner — it stays a
  **triangle** `[B_2, R_k, R_{k+1}]`. The interior faces do **not** grow to quads,
  and they do **not** attach to `B_1` / `B_3`.

This interior fan is **identical to what the default `SHARP` outer join does at the
same junction**: `SHARP` relabels the apex to the very same lifted crossing and
fans the whole reflex rim to it. `PATCH` reuses that mechanism wholesale; its only
departure from `SHARP` is at the two flank faces, below. (Distributing the rim
faces across a *sampled* run is the **`ARC`** behavior — `ARC`'s middle sample is
an interior arc vertex, not a ring hub — which is exactly why `ARC` is still open
and `PATCH` is not.)

**The two flank faces open into pentagons.** `PATCH`'s sole departure from `SHARP`
is at the reflex sector's two flanking faces — the faces bounded by a flanking
*beveled* edge (`A–R_lead`, `A–R_trail`). Where `SHARP` leaves these as triangles
fanning to `B_2`, `PATCH` opens the sharp corner into the small flat patch. Each
flanking beveled edge already carries a **reflex-side boundvert** at the boundvert
plane — `B_1` for the leading edge, `B_3` for the trailing. The patch leg from that
boundvert up to the hub `B_2` is subdivided by the general grid (§8.9.5): at
`segments = 2` it gains one interior **shoulder** sample at the leg's midpoint. The
flank face's apex corner is replaced by the *whole* patch leg — hub, shoulder(s),
flank reflex boundvert — and its beveled rim vertex is replaced by that edge's
reflex-side **terminal boundvert** (ordinary beveled-edge termination, §8.3.0.2,
not a miter-specific step).

**Face rebuild summary.** For a reflex sector whose flanks are the beveled edges
`A–R_lead … A–R_trail`, wrapping absorbed rim vertices `R_a … R_b`:

- **interior faces** (both bounding legs unbeveled): each `[apex, R_k, R_{k+1}]` →
  triangle `[B_2, R_k, R_{k+1}]`.
- **the two flank faces** (one bounding leg the flanking beveled edge): →
  a face threading `B_2 → shoulder(s) → B_flank → T_flank → R_rim`. At
  `segments = s` the leg carries `s − 1` shoulder samples, so the flank face has
  `s + 3` vertices — a **pentagon** at `s = 2`.

The rim side of the interior faces is never subdivided (both rim vertices are kept
unbeveled and joined by a single unbeveled edge), so the interior faces stay
triangles at every `segments`; only the flank legs subdivide. There is **no**
per-leg index assignment and **no** quad-growth: the hub `B_2` absorbs the whole
interior fan.

**Worked trace — `octagonal_bipyramid`, `segments = 2`, `offset = 0.2`
(oracle-verified, fresh `bms_bevel` face→vertex read-back).** Bevel the three apex
legs `A–R1`, `A–R2`, `A–R3` of the eight-fan apex `A`. The rim octagon `R1 … R8`
sits at radius 1 in `z = 0` (`R_k` at `45·(k−1)°`); the beveled legs span
`R1 (0°) … R3 (90°)`, leaving the `270°` reflex gap `R3 → R4 → … → R8 → R1`. Five
absorbed legs `A–R4 … A–R8` and **six** reflex faces `[A,R3,R4]`, `[A,R4,R5]`,
`[A,R5,R6]`, `[A,R6,R7]`, `[A,R7,R8]`, `[A,R8,R1]` wrap the gap. `PATCH` builds:

```
B_1      = (-0.19194,  0.46338, 0.45712)   reflex boundvert of leading edge A–R3
B_2      = (-0.19194, -0.19194, 1.11243)   retained lifted meet-point — the fan hub
B_3      = ( 0.46338, -0.19194, 0.45712)   reflex boundvert of trailing edge A–R1
SH_lead  = (-0.19194,  0.13572, 0.78478)   grid midpoint of leg B_1 → B_2
SH_trail = ( 0.13572, -0.19194, 0.78478)   grid midpoint of leg B_3 → B_2
```

`B_2` sits on the reflex-side bisector column `x = y = −0.19194` (offset *into* the
reflex sector, away from the `+x,+y` bevel span) and is lifted to `z = 1.11243`,
**above** the apex `A = (0,0,1)` — not at `(0, 0, 0.72856)`, which is the pulled-in
`ARC` arc-mid sample, a different mechanism (§8.9.5). `B_1`, `SH_lead`, `B_2` are
evenly spaced along the leading edge's reflex offset line (`z`: `0.457 → 0.785 →
1.112`, equal `0.328` steps — the `segments = 2` subdivision of the patch leg);
`B_3`, `SH_trail`, `B_2` likewise along the trailing. The six reflex faces rebuild
as (`T3`, `T1` the reflex-side terminal boundverts of `A–R3`, `A–R1`):

```
old face      bounding legs              rebuilt boundary                    shape
[A,R3,R4]   flank A–R3, absorbed A–R4  → [B_2, SH_lead, B_1, T3, R4]       pentagon
[A,R4,R5]   absorbed A–R4, A–R5        → [B_2, R4, R5]                     triangle
[A,R5,R6]   absorbed A–R5, A–R6        → [B_2, R5, R6]                     triangle
[A,R6,R7]   absorbed A–R6, A–R7        → [B_2, R6, R7]                     triangle
[A,R7,R8]   absorbed A–R7, A–R8        → [B_2, R7, R8]                     triangle
[A,R8,R1]   absorbed A–R8, flank A–R1  → [B_3, SH_trail, B_2, R8, T1]     pentagon
```

with `R4 = (-0.70711, 0.70711, 0)`, `R5 = (-1, 0, 0)`, `R6 = (-0.70711, -0.70711,
0)`, `R7 = (0, -1, 0)`, `R8 = (0.70711, -0.70711, 0)`, `T3 = (-0.19194, 0.92050,
0)`, `T1 = (0.92050, -0.19194, 0)`. **All six faces carry the hub `B_2`.** The four
interior faces are bare triangles fanning to `B_2`; the two flank faces are
pentagons that thread the subdivided patch leg. `B_2` is therefore a **degree-7
hub**: it joins the five rim vertices `R4 … R8` plus the two shoulder samples
`SH_lead`, `SH_trail`. No interior face is a quad, and no rim face attaches to
`B_1` or `B_3`.

*(Contrast with the falsified rule this section replaces: it rebuilt `[A,R4,R5]`
as `[B_1, R4, R5]` and grew `[A,R5,R6]` / `[A,R6,R7]` to quads across a
`B_1 → B_2 → B_3` index step. The oracle does neither — `[A,R4,R5]` closes at the
hub as `[B_2, R4, R5]`, and every interior face is a triangle. The face-size
histogram still matches — `16` tri / `13` quad / `4` pent — because the four
interior triangles and the two flank pentagons balance against the cap-side quads;
the divergence the falsified rule produced was purely in the reflex-hole closure
*topology* (the hub's degree), not the counts.)*

**Implementability.** The multi-face `PATCH` closure needs **no new fill
mechanism**: the interior rim fan *is* the `SHARP` reflex fan (relabel the apex to
the retained lifted meet-point and fan the rim to it), and the two flank pentagons
are that same fan with the sharp corner opened by the already-materialised patch
leg (`B_flank`, its grid shoulder samples, `B_2`) plus ordinary beveled-edge
terminal boundverts (§8.3.0.2). An implementer builds this by: (1) reusing the
`SHARP` reflex-hole closure to fan every reflex face to `B_2`; then (2) at the two
flank faces only, splicing the leading/trailing patch leg between `B_2` and the
flank rim, growing those two triangles to `(s + 3)`-gons. If the `SHARP` multi-face
reflex fan is not yet correct on the loopmesh side, that fan is the prerequisite to
fix first — `PATCH` is a thin delta on top of it, not an independent construction.

###### 8.9.2.2 Multi-face reflex ARC closure (even `segments`)

The multi-face paragraph of §8.9.2 fixes *where* each absorbed leg lands (its
profile-sample index); §8.9.2.1 pinned the `PATCH` face-boundary rebuild that
those indices imply. This subsection pins the `ARC` face-boundary rebuild — what
vertex sequence bounds each reflex face once its shared apex corner is opened
along the arc — to implementable depth for **even `segments`** (worked at
`segments = 2` and cross-checked at `segments = 4`). It is the `ARC` analogue of
§8.9.2.1, and it differs from `PATCH` in one structural way: `ARC` has **no** `B_2`
ring hub, so the reflex faces are **not** fanned to a single point — they **tile a
run of the arc's sample vertices**.

**Load-bearing correction: the interior arc sample is *always* materialised — even
when no leg lands on it.** An earlier reading of §8.9.2 inferred that for an
**even** number of absorbed legs the closure is "arc-end-only" — every leg maps to
index `0` or index `segments`, so *no interior arc vertex is added*. A fresh oracle
read-back (face→vertex incidence, not positions) **refutes** that, in the same way
§8.9.2.1's read-back refuted the run-tiling reading of `PATCH`. What BMesh actually
does: the arc between `B_1` and `B_3` is realised as its full profile — a chain of
`segments + 1` sample vertices `s_0 … s_segments`, **all** materialised as part of
the miter's [V-ADJ] grid (§8.9.5), *independent of how many legs the sector
absorbed*. The two ends coincide with the repositioned boundverts, `s_0 = B_1` and
`s_segments = B_3`; every interior `s_i` (`0 < i < segments`) is a real arc-profile
vertex whether or not any leg is assigned to it. The reflex faces then close along
**contiguous runs** of this sample chain — and a face whose two bounding legs
straddle an interior sample **threads through it** rather than skipping it. So the
even-leg case is *not* arc-end-only: it simply has one wide face that walks the
whole `s_0 → … → s_segments` run instead of two faces that each stop at the
interior sample.

**The rebuild rule.** Label the arc samples `s_0 … s_segments` with `s_0 = B_1`
(arc start on the leading beveled edge `A–R_lead`) and `s_segments = B_3` (arc end
on the trailing beveled edge `A–R_trail`). Give every absorbed leg its
profile-sample index by the §8.9.2 assignment (first half of the legs → `0`, second
half → `segments`, and — for an **odd** leg count — the single middle leg →
`segments / 2`). Then each reflex face `[apex, R_k, R_{k+1}]`, bounded by the two
legs `A–R_k` and `A–R_{k+1}` with assigned indices `i ≤ j`, rebuilds as the polygon
that keeps its two rim vertices and threads the **whole inclusive sample run**
`s_i, s_{i+1}, …, s_j` between them. The per-leg indices are non-decreasing in disk
order, so within a face `R_k` (the earlier leg in disk order) carries the lower
index `i` and `R_{k+1}` (the later leg) carries the higher index `j` — that pairing
is what fixes the winding below:

```text
[apex, R_k, R_{k+1}]  →  [ s_j, s_{j-1}, …, s_i, R_k, R_{k+1} ]
```

with face size `(j − i + 1) + 2 = (j − i + 3)`-gon. When both bounding legs share
one index (`i = j`) the run is the single sample `s_i` and the face is a triangle
`[s_i, R_k, R_{k+1}]`; when the indices differ the face grows by one vertex per
interior sample crossed. The rim edge `R_k–R_{k+1}` is never subdivided (both rim
verts are unbeveled and joined by one unbeveled edge), exactly as for `PATCH`.

**The two flank faces** — bounded by a flanking *beveled* edge rather than an
absorbed leg — substitute that edge's reflex-side **terminal boundvert** (`T_lead`
/ `T_trail`, the ordinary beveled-edge termination of §8.3.0.2, not a miter-specific
vertex) for the rim vertex on the beveled side, and use the edge's own arc end
(`s_0 = B_1` for the leading flank, `s_segments = B_3` for the trailing flank) as
its single sample. Because the first absorbed leg is assigned index `0` and the last
index `segments`, each flank face shares its sample with the adjacent interior face
and stays a triangle: `[B_1, T_lead, R_first]` and `[B_3, R_last, T_trail]`.

**Face rebuild summary** (reflex sector flanked by beveled edges `A–R_lead …
A–R_trail`, wrapping absorbed rim verts `R_a … R_b`):

- **leading flank** `[apex, R_lead, R_a]` → triangle `[B_1, T_lead, R_a]`.
- **interior faces** `[apex, R_k, R_{k+1}]` → `(j − i + 3)`-gon threading the
  sample run `s_i … s_j` given the two legs' indices `i, j`.
- **trailing flank** `[apex, R_b, R_trail]` → triangle `[B_3, R_b, T_trail]`.

Unlike `PATCH`, the interior faces do **not** all collapse to a hub triangle: the
sector's total interior-face vertex budget grows with `segments` because the wide
straddle face threads every interior sample. There is **no** `B_2` and **no** fan.

**Worked trace — `octagonal_bipyramid`, `segments = 2`, `offset = 0.2`
(oracle-verified, fresh `bms_bevel` face→vertex read-back).** Bevel the three apex
legs `A–R1`, `A–R2`, `A–R3` of the eight-fan apex. The rim octagon `R1 … R8` sits at
radius 1 in `z = 0` (`R_k` at `45·(k−1)°`); the beveled legs span `R1 (0°) …
R3 (90°)`, leaving the `270°` reflex gap `R3 → R4 → … → R8 → R1`. Five absorbed
legs `A–R4 … A–R8` (an **odd** count) and six reflex faces `[A,R3,R4] … [A,R8,R1]`
wrap the gap. Result **V/E/F = 27 / 57 / 32**, face histogram **16 tri / 14 quad /
2 pent** (Euler `27 − 57 + 32 = 2`; the SHARP baseline on the same input is
`25 / 54 / 31`, `18 tri / 11 quad / 2 pent`). `ARC` builds the three arc samples

```
s_0 = B_1  = (-0.19194,  0.46338, 0.45712)   arc start, leading edge A–R3
s_1 = mid  = ( 0.00000,  0.00000, 0.72856)   interior bulge sample (pulled in, §8.9.5)
s_2 = B_3  = ( 0.46338, -0.19194, 0.45712)   arc end, trailing edge A–R1
```

with `s_1` the single interior sample. (`s_1` is quoted as *emitted* — this
three-edge fan's arc cell is **symmetric** (`|midpoint − B_1| = |midpoint − B_3| =
0.92676`), so at `segments = 2` the §8.2.2.1.1 boundary resample is the identity and
the emitted bulge coincides with the raw 45° arc point. Skew that cell — or move off
`segments ∈ {2, 4, 8, …}` — and they part company; see §8.9.5.1.) Five legs, odd, so the middle leg `A–R6`
pins `s_1`; the assignment is `A–R4→0, A–R5→0, A–R6→1, A–R7→2, A–R8→2`. The six
reflex faces rebuild as (`T3`, `T1` the reflex-side terminal boundverts of `A–R3`,
`A–R1`):

```
old face      legs → indices          rebuilt boundary               shape
[A,R3,R4]   flank / A–R4→0          → [B_1, T3, R4]                 triangle
[A,R4,R5]   A–R4→0,  A–R5→0         → [B_1, R4, R5]                 triangle
[A,R5,R6]   A–R5→0,  A–R6→1         → [s_1, B_1, R5, R6]            quad  (run 0→1)
[A,R6,R7]   A–R6→1,  A–R7→2         → [B_3, s_1, R6, R7]            quad  (run 1→2)
[A,R7,R8]   A–R7→2,  A–R8→2         → [B_3, R7, R8]                 triangle
[A,R8,R1]   A–R8→2 / flank          → [B_3, R8, T1]                 triangle
```

with `R4 = (-0.70711, 0.70711, 0)`, `R5 = (-1, 0, 0)`, `R6 = (-0.70711, -0.70711,
0)`, `R7 = (0, -1, 0)`, `R8 = (0.70711, -0.70711, 0)`, `T3 = (-0.19194, 0.92050,
0)`, `T1 = (0.92050, -0.19194, 0)`. The two quads straddle the interior sample
`s_1` — one on each side of the odd middle leg — so on the reflex-hole side `s_1`
is a **degree-3** interior arc vertex (it joins `B_1`, `B_3`, `R6`): walking
`[s_1, B_1, R5, R6]` puts `s_1` between `B_1` and `R6` — *not* `R5`, which sits
between `B_1` and `R6` — and walking `[B_3, s_1, R6, R7]` puts it between `B_3` and
`R6`, so the shared middle-leg rim vertex `R6` (rim of the odd middle leg `A–R6`
that pins `s_1`) is the third neighbour. No reflex face is a pentagon here;
the two pentagons in the histogram are cap-side faces of the beveled edges, not
reflex-hole faces.

*(Contrast with `PATCH` on the identical input, §8.9.2.1: `PATCH` promotes the
retained lifted meet-point to a ring **hub** `B_2` and fans all six reflex faces to
it — four bare triangles `[B_2, R_k, R_{k+1}]` and two flank pentagons — giving a
degree-7 hub. `ARC` has no such hub: its middle sample `s_1` is an *interior arc
vertex* the two step-faces thread, and every interior face is a triangle or a quad,
never fanned to one point. This is the exact behavioural split §8.9.2.1 flagged —
"distributing the rim faces across a sampled run is the `ARC` behavior".)*

**Cross-check — even leg count (`octagonal_bipyramid`, four beveled edges,
`segments = 2`).** Beveling `A–R1 … A–R4` (spanning `135°`) leaves the `225°`
reflex gap with **four** absorbed legs `A–R5 … A–R8` (an **even** count) and five
reflex faces. This is the case the falsified "arc-end-only" reading claimed adds no
interior vertex. The oracle (V/E/F `32 / 67 / 37`, `18 tri / 15 quad / 4 pent`)
**does** materialise the interior sample `s_1` and threads one face through it:
with the even assignment `A–R5→0, A–R6→0, A–R7→2, A–R8→2` (no leg on `s_1`), the
face `[A,R6,R7]` straddles the full `0→2` run and rebuilds as the **pentagon**
`[B_3, s_1, B_1, R6, R7]`, while `[A,R5,R6]` and `[A,R7,R8]` stay triangles at the
two ends. So the even-leg case is one pentagon plus four triangles — *not*
arc-end-only, and `s_1` is real.

**Cross-check — even `segments` beyond 2 (`octagonal_bipyramid`, three beveled
edges, `segments = 4`).** The arc now carries five samples `s_0 … s_4`; the odd
five-leg assignment is `A–R4→0, A–R5→0, A–R6→2, A–R7→4, A–R8→4`. The two step-faces
each thread the two-index run through their **un-pinned** intermediate samples and
become **pentagons**: `[A,R5,R6]` rebuilds as `[s_2, s_1, B_1, R5, R6]` (run `0→2`,
threading `s_1`) and `[A,R6,R7]` as `[B_3, s_3, s_2, R6, R7]` (run `2→4`, threading
`s_3`). The flank and both-ends faces stay triangles. This confirms the run-tiling
rule generalises across even `segments`: a face spanning an index run of length
`d = j − i` grows to a `(d + 3)`-gon, threading every interior sample the run
crosses.

**Implementability.** The even-`segments` multi-face `ARC` closure needs no new
fill primitive beyond the arc profile the single-face `ARC` path already builds
(§8.9.5): (1) build the arc's `segments + 1` sample vertices `s_0 … s_segments`
with `s_0 = B_1`, `s_segments = B_3` (§8.9.2 reposition, §8.9.5 bulge sampling —
and note that the *emitted* interior samples are the §8.2.2.1.1 chord-fraction
resample of those raw arc points, §8.9.5.1, which is the identity here only because
this driver's arc cell is symmetric and `segments` is 2 or a power of two);
(2) assign each absorbed leg its index by the §8.9.2 first-half / middle / second-
half rule; then (3) walk the reflex faces in disk order and rebuild each
`[apex, R_k, R_{k+1}]` as `[s_j … s_i, R_k, R_{k+1}]` over the inclusive sample run
between the two legs' indices, substituting the terminal boundvert on a flank face's
beveled side. The interior samples are always emitted; a face that crosses them
threads them. This is the run-walk over the general multi-segment adjacency-grid
boundary (§8.5.5) applied to the miter arc — the mechanism §8.9.2.1 correctly noted
`PATCH` does *not* use.

**Positioning the flanking beveled edges' cross-section interior samples
(`segments = 2`).** The two flanking beveled edges (`A–R_lead`, `A–R_trail`) each
carry an ordinary cross-section profile chain (§8.2.2.1) running from a plain
shoulder meet to the repositioned arc-start boundvert (`B_1` on the leading side,
`B_3` on the trailing). Because the reposition slides `B_1`/`B_3` inward along the
beveled edge, that cross-section cell is **skewed** — its two legs have unequal
length — and at `segments = 2` its single interior sample is **not** the naive 45°
cell point. It is the [V-ADJ] boundary resample of **§8.2.2.1.1**: build the
cross-section at the doubled (4-segment) resolution and read the sample back off
that finer polyline at the 2-segment *chord* fraction of the 45° point. **At
`segments = 2`** the naive 45° placement is exact for every *symmetric*
(equal-offset) cross-section — the interior sector edges `A–R2 …`, and every
non-miter strip — but off by ~0.0005 world-units (≈50 quanta) on the skewed
arc-flanking pair, which is precisely the residual that had held row **B2** below
full parity. Apply §8.2.2.1.1's resample unconditionally; at `segments = 2` it is
the identity on the symmetric cells. (That "symmetric ⇒ exact" exemption is a
`segments = 2` fact only — at non-power-of-two `segments` the symmetric chains move
too, §8.9.5.2. Running the resample unconditionally is correct at every count; a
skew *test* is not.)

> **Odd `segments`.** The rule above is pinned and oracle-verified for **even**
> `segments` (2 and 4). Odd `segments` (`3, 5, …`) is the same run-tiling rebuild
> with **one** structural difference — the odd-middle-leg index `segments / 2` is
> an integer **floor**, so for odd `segments` it lands one sample *toward the
> leading end* of the geometric centre and splits the arc run **asymmetrically**.
> That case is now pinned, oracle-verified, in §8.9.2.3 below.

###### 8.9.2.3 Multi-face reflex ARC closure (odd `segments`)

This subsection pins the `ARC` face-boundary rebuild for **odd** `segments`
(`3, 5, …`), the analogue of §8.9.2.2. The whole run-tiling machinery of §8.9.2.2
carries over **unchanged**: build the arc's `segments + 1` samples `s_0 … s_segments`
(all interior samples always materialised, §8.9.5), assign each absorbed leg its
profile-sample index, then rebuild each reflex face `[apex, R_k, R_{k+1}]` as the
polygon that keeps its two rim vertices and threads the **inclusive** sample run
`s_i … s_j` between its two legs' indices `i ≤ j`. Only **one** thing is genuinely
new, and it is combinatorial, not geometric.

**What changes at odd `segments`: the arc has an *even* sample count and no
exact-midpoint sample.** At even `segments` the arc's `segments + 1` samples are
odd in number and the bulge sits *on* the middle sample `s_{segments/2}` (`s_1` at
`segments = 2`). At odd `segments` the arc has an **even** number of samples
`segments + 1`, so there is **no** sample at the 45° bulge — the bulge falls
*between* the two central samples `s_{(segments-1)/2}` and `s_{(segments+1)/2}`,
which sit symmetrically on either side of it. This does **not** change the fill:
the samples are still evenly spaced along the arc by §8.9.5, and the two central
samples are mirror images of each other across the reflex sector's bisector. It
only means the odd-middle *leg* cannot land on a bulge sample, because there
isn't one.

**The load-bearing convention: the odd-middle leg attaches at the integer floor
index `segments / 2`.** For an **odd absorbed-leg count**, the single middle leg
is assigned sample index `segments / 2` computed as **integer floor division**
(the §8.9.2 assignment, read literally). At even `segments` this is the exact
middle (`2 / 2 = 1`, `4 / 2 = 2`). At **odd** `segments` the floor lands **one
sample short of the geometric centre, toward the `B_1` (leading) end**:
`3 / 2 = 1` (not the geometric centre `1.5`), `5 / 2 = 2` (not `2.5`). So the
middle leg pins a sample biased toward the leading flank. This is a *convention*
that read-back pins — it is **observed** that BMesh floors rather than rounds, and
the bias is toward the leading (`s_0 = B_1`) end, not the trailing end. The
consequence is an **asymmetric run split**: the two faces flanking the middle leg
get runs of unequal length even though the arc geometry is symmetric. The face on
the leading side of the middle leg spans the **shorter** run `[0 → segments/2]`
(length `segments/2`); the face on the trailing side spans the **longer** run
`[segments/2 → segments]` (length `⌈segments/2⌉`).

**Which run each adjacent face owns vs shares.** The middle-leg sample
`s_{segments/2}` is the **shared** endpoint of those two runs — it is the last
sample of the leading-side face's run and the first sample of the trailing-side
face's run, so both flanking faces include it, joined at the middle leg's rim
vertex `R_mid`. Every *other* interior sample the two runs cross is threaded by
exactly **one** face (the one whose run crosses it) and is not shared. So the
odd-middle leg's insertion splits the arc run into two spans that **share only the
one sample they meet at**; all remaining interior samples belong to whichever
span brackets them.

**Face rebuild summary** (reflex sector flanked by beveled edges `A–R_lead …
A–R_trail`, wrapping absorbed rim verts `R_a … R_b`; identical in form to §8.9.2.2,
only the middle index differs):

- **leading flank** `[apex, R_lead, R_a]` → triangle `[B_1, T_lead, R_a]`.
- **interior faces** `[apex, R_k, R_{k+1}]` → `(j − i + 3)`-gon threading the
  sample run `s_i … s_j` given the two legs' indices `i, j`, with the odd-middle
  leg's index taken as the floor `segments / 2`.
- **trailing flank** `[apex, R_b, R_trail]` → triangle `[B_3, R_b, T_trail]`.

**Worked trace — `octagonal_bipyramid`, `segments = 3`, `offset = 0.2`
(oracle-verified, fresh `bms_bevel` face→vertex read-back).** Bevel the three apex
legs `A–R1`, `A–R2`, `A–R3`. The rim octagon `R1 … R8` sits at radius 1 in `z = 0`;
the beveled legs span `R1 (0°) … R3 (90°)`, leaving the `270°` reflex gap
`R3 → R4 → … → R8 → R1` with five absorbed legs `A–R4 … A–R8` (**odd** count) and
six reflex faces. Result **V/E/F = 37 / 78 / 43**. The arc carries **four** samples

```
s_0 = B_1 = (-0.19194,  0.46338, 0.45712)   arc start, leading edge A–R3
s_1       = (-0.09167,  0.13719, 0.68304)   interior sample (leading of centre)
s_2       = ( 0.13719, -0.09167, 0.68304)   interior sample (trailing of centre)
s_3 = B_3 = ( 0.46338, -0.19194, 0.45712)   arc end, trailing edge A–R1
```

with `B_1` and `B_3` **identical to the `segments = 2` values** (the outer-miter
end reposition is segments-independent), and `s_1`, `s_2` mirror images across the
sector bisector (the `x ↔ y` swap that exchanges the two flanking edges). The 45°
bulge falls **between** `s_1` and `s_2`; no sample sits on it. Five legs, odd, so
the middle leg `A–R6` pins `s_{3/2} = s_1` (floor, **not** `s_2`); the assignment
is `A–R4→0, A–R5→0, A–R6→1, A–R7→3, A–R8→3`. The six reflex faces rebuild as
(`T3`, `T1` the reflex-side terminal boundverts of `A–R3`, `A–R1`, at
`(-0.19194, 0.92050, 0)` / `(0.92050, -0.19194, 0)`):

```
old face      legs → indices          rebuilt boundary               shape
[A,R3,R4]   flank / A–R4→0          → [B_1, T3, R4]                 triangle
[A,R4,R5]   A–R4→0,  A–R5→0         → [B_1, R4, R5]                 triangle    (run 0→0)
[A,R5,R6]   A–R5→0,  A–R6→1         → [s_1, B_1, R5, R6]            quad        (run 0→1)
[A,R6,R7]   A–R6→1,  A–R7→3         → [B_3, s_2, s_1, R6, R7]       pentagon    (run 1→3)
[A,R7,R8]   A–R7→3,  A–R8→3         → [B_3, R7, R8]                 triangle    (run 3→3)
[A,R8,R1]   A–R8→3 / flank          → [B_3, R8, T1]                 triangle
```

with `R4 = (-0.70711, 0.70711, 0)`, `R5 = (-1, 0, 0)`, `R6 = (-0.70711, -0.70711,
0)`, `R7 = (0, -1, 0)`, `R8 = (0.70711, -0.70711, 0)`. The **asymmetry is the whole
point**: the leading-side step face `[A,R5,R6]` is a **quad** (run `0→1`, length 1)
and the trailing-side step face `[A,R6,R7]` is a **pentagon** (run `1→3`, length 2),
even though the arc `s_0 … s_3` is geometrically symmetric — because the floor
index `segments/2 = 1` pins the middle leg one sample toward `B_1`. The shared
sample is `s_1`: it is the last sample of the quad's run and the first of the
pentagon's run, and the two step faces meet at it and at the middle leg's rim
vertex `R6`. The un-pinned interior sample `s_2` is threaded by the pentagon
alone. On the reflex-hole side `s_1` is therefore a **degree-3** interior arc
vertex (joining `B_1` via the leading quad, and `s_2` and `R6` via the trailing
pentagon), while `s_2` is **degree-2** on the hole side (threaded by the single
pentagon, joining `B_3` and `s_1`).

**Cross-check — `octagonal_bipyramid`, `segments = 5`, three beveled edges
(oracle-verified).** The arc now carries **six** samples `s_0 … s_5`; the odd
five-leg middle index is `segments/2 = 2` (floor of `2.5`), so `A–R6→2` and the
assignment is `A–R4→0, A–R5→0, A–R6→2, A–R7→5, A–R8→5`. The two step faces span
the two unequal runs and grow accordingly: `[A,R5,R6]` rebuilds as
`[s_2, s_1, B_1, R5, R6]` (run `0→2`, a **pentagon**, threading `s_1`) and
`[A,R6,R7]` as `[B_3, s_4, s_3, s_2, R6, R7]` (run `2→5`, a **hexagon**, threading
`s_3`, `s_4`). Again the shared sample is the middle-leg sample `s_2`, the
leading-side face is shorter (run length 2) and the trailing-side face longer (run
length 3) — the same floor bias, generalised. This confirms the odd-`segments`
rule is the even-`segments` rule of §8.9.2.2 with the middle index read as an
integer floor: a face spanning an index run of length `d = j − i` grows to a
`(d + 3)`-gon threading every interior sample the run crosses.

**Cross-check — odd `segments` with an *even* leg count (`octagonal_bipyramid`,
four beveled edges, `segments = 3`).** Beveling `A–R1 … A–R4` leaves the `225°`
reflex gap with **four** absorbed legs `A–R5 … A–R8` (an even count, no middle
leg). The assignment is `A–R5→0, A–R6→0, A–R7→3, A–R8→3`, and the single wide face
`[A,R6,R7]` straddles the **full** `0 → 3` run, threading **both** interior
samples `s_1, s_2` and rebuilding as a **hexagon** `[B_3, s_2, s_1, B_1, R6, R7]`
(the `segments = 3` widening of the `segments = 2` pentagon `[B_3, s_1, B_1, R6,
R7]` of §8.9.2.2), the two end faces staying triangles. So the even-leg case at
odd `segments` needs no middle-index convention at all — it is the §8.9.2.2 even-leg
rule with the extra interior sample threaded.

**Implementability.** The odd-`segments` closure reuses the even-`segments`
procedure of §8.9.2.2 verbatim, with a **single** change: when the absorbed-leg
count is odd, the middle leg's sample index is `segments / 2` under integer floor
division (so it is one sample short of the arc's geometric centre, toward `B_1`).
Everything else — the arc build, the first-half/second-half assignment, the
inclusive-run face walk, the flank-face terminal-boundvert substitution — is
identical. No new fill primitive, no exact-midpoint sample, and no per-side
special case beyond the floor.

This subsection pins the reflex-hole **face-boundary combinatorics** (which face
threads which arc-sample run). The **positional / fill substrate** those samples
live in — how the `segments + 1` arc samples `s_0 … s_segments` are *placed*
(§8.9.5.1), how the two flanking beveled edges' skewed cross-sections supply their
`segments − 1` interior samples (§8.9.5.2), and how the enlarged `(s + 1)`-boundvert
ring is capped by the general valence-`(s + 1)` grid whose **odd** parity closes on
a central `(s + 1)`-gon (§8.9.5.3) — is pinned separately in §8.9.5. Together those
give the odd-`segments` outer miter to implementable depth: the reflex-hole tiling
here plus the arc-build and odd-parity cap fill there.

##### 8.9.3 The inner miter (non-reflex sector)

The inner miter engages on every **non-reflex** sector when `miter_inner` is not
`SHARP`. It has **no beveled-edge-count floor** (unlike the outer miter) and
there may be several per junction. One simplification is worth pinning up front:

> **`miter_inner` distinguishes only `SHARP` from non-`SHARP`.** The inner miter
> always builds an **arc start** (one extra boundvert, the `ARC` shape); the
> `PATCH` value produces the *same* arc-start construction as `ARC`. So
> `miter_inner = PATCH` and `miter_inner = ARC` yield identical geometry — the
> patch (two-boundvert flat) fill is an **outer-only** feature. An implementor
> should treat `miter_inner ∈ {PATCH, ARC}` as a single "non-sharp inner" mode.

So each non-reflex sector with a non-sharp inner miter is rebuilt exactly like an
outer `ARC`: the meet-point boundvert `B_1` becomes an arc start with its
original position stored as the arc midpoint, and one new boundvert `B_3` is
added on the far flank.

**Repositioning (the inner-miter reposition step).** After all sectors are built,
each inner arc-start `B_1` (excepting the one belonging to the outer miter's
leading beveled edge, if any) and its partner `B_3` are pushed **away from the junction along their
respective beveled edges** by `spread`:

- `B_1` moves `spread` along the direction of its first beveled edge (from `v`
  toward the edge's far vertex), starting from the stored arc midpoint.
- `B_3` moves `spread` along the direction of its last beveled edge, from the
  same stored midpoint.

The **stored** arc midpoint stays at the meet-point — but that stored value is a
*control point*, **not** a point on the arc. It is the **outer corner of the
square that circumscribes the circular arc**: the point where the two flanking
beveled edges' offset lines cross (exactly the §7.6.2 meet-point). The arc itself
is the quarter-circle **inscribed** in that square — it passes through the two
spread arc ends `B_1` and `B_3` and bulges *toward* the stored corner without ever
reaching it. So a positive `spread` opens the two arc ends out into a rounded
notch, and the visible bulge sits **deeper** (nearer the junction) than the stored
corner. The exact interior-vertex placement is the unit-square sampling of §8.9.5;
its worked cube-corner numbers show the single `segments = 2` bulge vertex landing
at `(0.66213, −1, −0.66213)`, pulled in along the corner diagonal from the stored
corner `(0.75, −1, −0.75)`. Placing the bulge *at* the stored corner is the
common implementation mistake — the arc midpoint is not the meet-point.

##### 8.9.4 `spread`

`spread` is a single distance that applies **only to inner miters** (§8.9.3). It
is the amount each inner arc end is pushed out from the junction along its
beveled edge. At `spread = 0` the two arc ends stay coincident with the
meet-point and the arc collapses to a near-degenerate sliver, so a meaningful
inner miter wants `spread > 0`. The outer miter ignores `spread` entirely; its
spread is implied by the neighbour-plane repositioning of §8.9.2.

##### 8.9.5 The miter profile and how the fill spans it

Every arc-start and patch-start boundvert carries a dedicated **miter profile**
distinct from the per-edge cross-section profile of [S] (§8.6):

- An **arc start** is always a **circular** profile (the superellipse exponent
  is forced to the circle value, independent of the user `profile` scalar). It is
  anchored by three points — its two ends `B_1` and `B_3` and the **stored
  midpoint** — but the stored midpoint is the *outer corner of the circumscribing
  square*, **not** a point on the arc (§8.9.3). The circular arc is inscribed in
  that square: it runs from `B_1` to `B_3`, tangent to the two square sides at its
  ends, bulging toward (but never reaching) the stored corner. Its intermediate
  vertices are spaced evenly along the arc by a separate spacing table built only
  when a non-sharp miter is in play.
- A **patch start** spans `B_1 → B_2 → B_3` as a flat two-segment chord. All
  three are ordinary **ring boundverts** — `(i, 0, 0)` slots of §8.5.2 — so the
  patch adds one *more* ring slot than the arc (which contributes only its two
  ends). The two chord segments `B_1 → B_2` and `B_2 → B_3` carry **straight**
  profiles: unlike the arc, the profile exponent is not forced to a circle and no
  bulge is applied, so each segment's interior samples are evenly spaced along the
  straight line between its two endpoints. At `segments = 2` that is the single
  segment-midpoint of each chord — `½(B_1 + B_2)` and `½(B_2 + B_3)` — with **no**
  pull toward the retained corner. Contrast the arc, whose one interior sample is
  pulled a fraction `√2 − 1` off the chord toward the stored corner (below).

**Sampling the arc (the unit-square map).** The interior arc vertices are placed
by mapping the unit circle's quarter-arc onto the `(B_1, midpoint, B_3)` frame.
Treat the profile as living in a unit square whose corner `(1,1)` is the stored
midpoint, whose adjacent corners `(1,0)` and `(0,1)` are the two ends `B_3` and
`B_1`, and whose opposite corner `(0,0)` is the *inner* corner `B_1 + B_3 −
midpoint`. A sample at unit coordinates `(u, v)` lands at

```text
P(u, v) = (midpoint − B_1)·u + (midpoint − B_3)·v + (B_1 + B_3 − midpoint)
```

so `(1,1)` recovers the stored midpoint and `(0,0)` the inner corner. The circular
profile places the sample *halfway around the arc* at the 45° circle point
`(u, v) = (1/√2, 1/√2)`. At `segments = 2` that single interior sample is the
chain's lone **raw** profile point — the coarse `(i, 0, 1)` control point the fill
consumes — and `P(1/√2, 1/√2)` reduces to

```text
bulge_mid = (2 − √2)·½(B_1 + B_3) + (√2 − 1)·midpoint
```

— a point a fraction `√2 − 1 ≈ 0.4142` of the way from the chord midpoint
`½(B_1 + B_3)` toward the stored corner. It is therefore **pulled in** from the
stored corner, not coincident with it. (Geometrically, the corner sits a full
radius·√2 out along the bisector while the inscribed arc only reaches one radius;
the `√2 − 1` factor is that sagitta deficit.)

> **Raw ≠ emitted.** `bulge_mid` is the **raw** control point, *not* automatically
> the rim vertex the fill writes out. The [V-ADJ] fill emits every ring-edge chain —
> the arc included — through the §8.2.2.1.1 chord-fraction boundary resample. That
> resample is the identity on the arc *only* when the arc cell is symmetric
> (`|midpoint − B_1| = |midpoint − B_3|`) **and** `segments = 2` (or a power of two
> `≥ 4`, where no resample runs at all). Every worked value in this subsection is on
> a symmetric arc cell at `segments = 2`, so raw and emitted coincide and the
> distinction is invisible here — it is *not* invisible on an asymmetric
> (absorbed-leg) reflex fan, where they differ by ≈803 quanta (§8.9.5.1), nor at odd
> `segments` (§8.9.5.1's `segments = 3` trace). Feed the centre raw; emit the rim
> resampled (§8.9.5.3).

*Worked check (the non-reflex cube corner).* Bevel the three edges at a cube corner
(`offset = 0.25`, `segments = 2`, `miter_inner = ARC`, `spread = 0.3`). Take the
sector on the `y = −1` face flanked by the `−X` and `+Z` edges. Its §7.6.2
meet-point — the stored corner — is `(0.75, −1, −0.75)`. After `spread = 0.3` the
arc ends are `B_1 = (0.45, −1, −0.75)` and `B_3 = (0.75, −1, −0.45)`, so the chord
midpoint is `(0.60, −1, −0.60)`. The bulge vertex is then

```text
bulge_mid = (2 − √2)·(0.60, −1, −0.60) + (√2 − 1)·(0.75, −1, −0.75)
          = (0.66213, −1, −0.66213)
```

i.e. the arc midpoint sits at `(0.66213, −1, −0.66213)`, deeper toward the junction
than the stored corner `(0.75, −1, −0.75)`. These corrected bulge vertices then feed
the fill — but as profile-chain samples, not as a centre anchor; the worked apex
below derives the resulting central vertex.

**How the fill consumes the miter ring — and what positions the apex.** The arc
start does **not** hand its stored corner to the fill as a "centre-line anchor"; the
stored corner is only the arc profile's middle control point (§8.2.2.1), the value
that fixes where the bulge sample lands. What the fill actually receives is an
ordinary boundvert ring: each arc start and its spread partner are **two ring
boundverts** (the `(i, 0, 0)` slots of §8.5.2), and the arc's samples — the bulge
vertex among them — are that slot's **profile-chain boundary samples** `(i, 0, k)`,
exactly as any edge cross-section supplies its own chain. A patch start likewise
contributes its two flat chord *segments* (three ring slots `B_1`/`B_2`/`B_3`). So the miter introduces no second fill
algorithm: it only enlarges the boundvert ring the §8.5 fill already tiles.

This settles, unambiguously, **which points position the welded central apex** — the
two roles that the earlier text conflated are distinct:

- **The spread arc-end boundverts seed the apex.** The §8.5.5.5(b) centre-fullness
  blend averages the ring boundverts `(i, 0, 0)` — i.e. the spread arc ends
  `B_1`/`B_3` — into the centroid, then blends toward the original corner `v`. It is
  fed the **arc ends**, *not* the bulge midpoints and *not* the stored corners.
- **The bulge midpoints only refine the apex.** They enter solely as the
  profile-chain samples that the §8.5.5.5(c) subdivision round smooths and averages
  through the extraordinary-centre stencil. They never seed the centroid.
- **The stored corner feeds neither.** It is consumed entirely by the arc profile
  (it sets the bulge); it is never itself a fill input.

*Worked apex — the single self-consistent recipe (same cube corner).* The inner
miter turns the three sharp meet-points into **six** boundverts (two per non-reflex
sector), so the junction presents a six-boundvert ring and the fill runs the
§8.5.5.5 general grid at valence `s = 6` — **not** the three-boundvert tri-corner
snap (§8.5.2). Everything below uses exactly the constants pinned in §8.5.5.5, and
the whole apex is reproduced to six digits from them; there is no separate
inner-miter fit.

The six spread arc ends (the ring boundverts, in ring order) are

```text
   B_0 = (0.45, −1, −0.75)     B_3 = (1, −0.45, −0.75)
   B_1 = (0.75, −1, −0.45)     B_4 = (0.75, −0.45, −1)
   B_2 = (1, −0.75, −0.45)     B_5 = (0.45, −0.75, −1)
```

Consecutive boundverts are joined by a `segments = 2` profile whose single interior
sample `m_i` is the coarse-net mid-chain point `(i, 0, 1)` (§8.5.5.5(a)). Three of
those profiles are the inner-miter **arcs** (bulge midpoint by §8.9.3's
`(2−√2)·chord_mid + (√2−1)·corner`), three are ordinary beveled-edge **circular
cross-sections**:

```text
   m_0 = (0.66213, −1, −0.66213)        (arc,  y-face)
   m_1 = (0.92678, −0.92678, −0.45)     (edge, +z cross-section)
   m_2 = (1, −0.66213, −0.66213)        (arc,  x-face)
   m_3 = (0.92678, −0.45, −0.92678)     (edge, +y cross-section)
   m_4 = (0.66213, −0.66213, −1)        (arc,  z-face)
   m_5 = (0.45, −0.92678, −0.92678)     (edge, −x cross-section)
```

**Step 1 — seed the centre (fullness).** The boundvert centroid is
`(0.73333, −0.73333, −0.73333)`. With the `segments = 2` circular fullness
`0.559` (the exact tabulated constant of §8.5.5.5(b), **not** a range value and
**not** a per-corner solve) and the corner `v = (1, −1, −1)`:

```text
centre_0 = centroid + 0.559 · (v − centroid) = (0.88240, −0.88240, −0.88240)
```

**Step 2 — one even-`segments = 2` subdivision round (§8.5.5.5(c)–(d)).** The
general fill always doubles at least once: it subdivides the coarse `segments = 2`
control net to `4`, then resamples back to `2`. For an *even* target the resample
keeps the subdivided centre **verbatim** (§8.5.5.5(d)), so the apex is exactly the
once-subdivided extraordinary centre — no further averaging. That single round is
the whole apex computation, and it reduces to four small averages plus the
extraordinary-centre stencil:

- **Boundary sharpening.** Each mid-chain sample is passed through the
  `(−1/6, +4/3, −1/6)` three-tap of §8.5.5.5(c) (the curvature-*sharpening* mask —
  note the **negative** neighbour weight; this sign is load-bearing, see below):

  ```text
  m'_i = m_i − (1/6)·(B_i + B_{i+1} − 2·m_i)
  ```

- **New face point per sector** (the coarse quad's four corners average; the two
  seam corners are the neighbouring sharpened mid-chain samples, and the fourth is
  the seed centre):

  ```text
  face_i = ¼·(B_i + m'_i + m'_{i−1} + centre_0)
  ```

- **New innermost edge point per sector:**

  ```text
  edge_i = ¼·(m'_i + centre_0 + face_i + face_{i+1})
  ```

- **Extraordinary-centre stencil** (§8.5.5.5(c), valence `s = 6`), with
  `E = mean_i edge_i`, `F = mean_i face_i`, and the exact Sabin weight
  `γ_6 = 0.523423277`:

  ```text
  apex = E − γ_6·F + γ_6·centre_0
  ```

Carrying the arithmetic through gives

```text
apex = (0.85982, −0.85982, −0.85982)
```

matching the live oracle vertex `(0.859816, −0.859816, −0.859816)` to six digits.
The seed `centre_0` magnitude `0.88240` is pulled *in* to `0.85982` entirely by
this stencil — no sphere fit is involved.

**Why this is now one recipe and not three loose knobs.** The same arithmetic,
with only the arc bulges swapped, reproduces the guide's *second* calibration
point too: pin the three arc mids at their stored corners `(0.75, −1, −0.75)` etc.
instead of the §8.9.3 bulges, leave everything else identical, and the apex lands
at `0.86912` — the wrong-bulge figure. So the corrected §8.9.3 bulge placement is
exactly what turns `0.86912` into `0.85982`, and **both** calibration points fall
out of the *single* constant set `(fullness = 0.559, γ_6 = 0.523423277,
mask = (−1/6, +4/3, −1/6), one even-2 round)`. Two sign / rounding traps make this
fragile — each was verified against the oracle:

- **The boundary mask sign.** Using the `(1/6, 2/3, 1/6)` *smoothing* mask instead
  of the `(−1/6, +4/3, −1/6)` *sharpening* mask lands the apex at `0.85378`.
- **The Sabin weight precision.** Using rounded `γ_6 = 0.523` lands it at
  `0.85978`, already outside the `10⁻⁵` position bucket.

(An earlier cycle quoted `0.85482` here from a circumsphere fit this corner never
performs. The inner-miter apex is the fullness-seeded, once-subdivided centre of
the six-boundvert ring — never a circumsphere or body-diagonal sphere point.)

**Which §8.5 case each miter rides.** The decisive fact is that **either miter
raises the boundvert count**, and the §8.5 dispatch routes purely by that count. The
closed-form tri-corner snap (§8.5.2 / §8.5.5.1–§8.5.5.4) fires only for a junction
that presents **exactly three** boundverts; any miter that adds a boundvert pushes
the junction off that path and onto the **general grid of §8.5.5.5** (the
centre-fullness seed + subdivision-relaxation stencil). So even at a three-edge cube
corner:

- the **inner** miter makes each of the three non-reflex sectors a two-boundvert
  arc, presenting a **six-boundvert** ring → the §8.5.5.5 general grid at valence
  `s = 6` (the path worked above). It does **not** ride the forced tri-corner snap,
  precisely because the ring is no longer three boundverts. This corrects an earlier
  claim that the inner miter "feeds the forced tri-corner fill of §8.5.5.1–§8.5.5.4":
  it does not — the closed-form sphere snap is a three-boundvert-only path, and the
  inner miter always leaves more than three.
- the **outer** miter decorates the one **reflex** sector of an `s ≥ 3` junction
  with `+1` (ARC) or `+2` (PATCH) boundverts, likewise landing on the §8.5.5.5
  general grid.

Both miters are therefore implementable against the §8.5.5.5 general grid; the only
remaining gap is that grid's loopmesh implementation, not a missing algorithm.

**Miters require the `ADJ` fill.** The `CUTOFF` fill (§8.3) is only defined for
the sharp outer miter; when `vmesh_method = CUTOFF` the operator forces both
`miter_outer` and `miter_inner` to `SHARP`. So an implementation pins miters
against `vmesh_method = ADJ` (the default) only.

###### 8.9.5.1 Segments-general outer-miter arc sampling

The seg = 2 form above builds a **single** interior bulge sample at the 45° circle
point (its *raw* value — see the raw-vs-emitted split at the end of this
subsection). At larger `segments` the outer `ARC` miter's reflex sector is a chain
of `segments + 1` samples `s_0 … s_segments` along the *same* inscribed circular
profile, and this is the direct generalisation of the one-bulge case — no new
profile, only more samples on it. The sampling is fully determined by the §8.9.5
unit-square map:

- **Frame.** The arc lives in the (generally **non-orthonormal**) frame of the
  §8.9.5 map: `s_0 = B_1` at unit coords `(u, v) = (0, 1)`, `s_segments = B_3` at
  `(1, 0)`, the stored midpoint at `(1, 1)`, and the inner corner
  `B_1 + B_3 − midpoint` at `(0, 0)`. The profile is the quarter circle **centred
  at the inner corner `(0, 0)`, radius 1**, running from `(0, 1)` to `(1, 0)` — the
  same circle whose 45° point is the seg = 2 bulge. (The two frame vectors
  `midpoint − B_1` and `midpoint − B_3` are equal-length but *not* perpendicular —
  at a symmetric reflex fan they meet at 60° — so `P` maps that circle to an
  **ellipse** in world space. That is intended; the samples are `P` of the circle
  points, not of a world-space circle.)
- **Even-arc-length spacing.** Because the profile is circular, even arc length is
  even *angle*. Sample `k` sits at `θ_k = 90°·(1 − k / segments)` measured from the
  `u`-axis, i.e. `(u_k, v_k) = (cos θ_k, sin θ_k)`, and its world position is the
  §8.9.5 map applied to that point:

  ```text
  s_k = P(cos θ_k, sin θ_k)
      = (midpoint − B_1)·cos θ_k + (midpoint − B_3)·sin θ_k + (B_1 + B_3 − midpoint)
  ```

  `k = 0` (θ = 90°) recovers `B_1`; `k = segments` (θ = 0°) recovers `B_3`; and the
  seg = 2 interior sample (`k = 1`, θ = 45°) reduces to the §8.9.5 bulge
  `(2 − √2)·½(B_1 + B_3) + (√2 − 1)·midpoint`. So this rule *is* §8.9.5's bulge,
  generalised.

  > **Angle-convention warning — `P(θ)` here runs *opposite* to `S(θ)` in
  > §8.2.2.1.1.** This subsection's shorthand `P(θ)` means `P(cos θ, sin θ)`, with
  > `θ` measured from the `u`-axis, so it **decreases** from `90°` at the chain's
  > start `s_0 = B_1` to `0°` at its end `s_segments = B_3`. §8.2.2.1.1's `S(θ)`
  > means `cell(sin θ, cos θ)`, which **increases** from `0°` at that chain's `start`
  > to `90°` at its `end`. The two are related by `P(θ) = S(90° − θ)`. Walking the
  > arc polyline from `B_1` therefore visits **descending** angles —
  > `[B_1, P(67.5°), P(45°), P(22.5°), B_3]` at four segments, **not** ascending.
  > Building the polyline in ascending order produces a zig-zag whose chord
  > fractions are meaningless; every chord number below is computed in the
  > descending (from-`B_1`) order.
- **Mirror symmetry.** Samples come in mirror pairs `s_k`, `s_{segments − k}`
  reflected across the reflex sector's bisector (the `u ↔ v` swap that exchanges the
  two flanking edges). For **even** `segments` the central sample
  `s_{segments/2}` sits *on* the bisector at the 45° bulge; for **odd** `segments`
  the two central samples straddle it and **no** sample lands on the bulge — the
  parity §8.9.2.3 leans on.
- **The emitted samples are the chord-fraction resample, not the raw arc points —
  and this bites at `segments = 2` too.** The arc chain is a ring-edge chain of
  the [V-ADJ] cap like any other, so it goes through the §8.2.2.1.1 boundary
  resample **unconditionally**: the fill materialises the profile at
  `N = next power of two ≥ max(4, segments)` and reads each target sample back off
  *that* polyline **by chord fraction**. §8.2.2.1.1's two-part gate then decides
  what actually moves, and it splits the arc into three regimes — only the **first**
  of which emits raw samples:

  - `segments ∈ {4, 8, 16, …}` — `N = segments`, **no down-resample runs at all**,
    and the emitted samples **are** the raw `P(cos θ_k, sin θ_k)`. (This is the only
    unconditionally-raw regime, and it is why the `segments = 4` worked values below
    match the raw formula exactly.)
  - `segments = 2` — the general fill *always* doubles `2 → 4` and resamples back
    (§8.5.5.5(d)), so the bulge is emitted at the chord fraction. Here — and **only**
    here — **cell symmetry** is the whole of gate part (ii): the emitted bulge
    coincides with the raw 45° point **iff** `|midpoint − B_1| = |midpoint − B_3|`,
    which is exactly what a *congruent* reflex fan gives — hence every symmetric-fan
    worked value (§8.9.5, §8.9.2.2) showing no displacement. On an **asymmetric**
    reflex fan (an absorbed-leg fan, whose two arc ends sit at wildly different
    distances from the stored midpoint) the displacement is large: see the worked
    absorbed-leg trace below.
  - **non-power-of-two (`3, 5, 6, 7, …`) — the samples move *whatever* the cell
    looks like.** `segments` never divides a power of two here, so the raw interior
    samples are not even vertices of the `N`-segment source polyline; the resample
    displaces them on a **symmetric** cell just as surely as on a skewed one. The
    `segments = 3` congruent three-edge fan below is exactly that case — a symmetric
    arc cell (`|midpoint − B_1| = |midpoint − B_3| = 0.92676`) whose emitted samples
    still sit ≈1900 quanta off the raw ones. **Do not gate this regime on skew.**
    (The one sample symmetry does pin is the *on-bisector central* one at even
    `segments` with `segments | N` — e.g. `k = 3` of `segments = 6` — which is fixed
    by mirror symmetry; every off-centre sample still moves.)

  The resample is **deterministic and strictly pinnable** in all three regimes —
  it is a fixed chord-length reparametrisation of a fixed polyline, with no free
  choice in it. (This is *not* the fill's **interior**-grid resample, which
  genuinely is Tier-2 — §8.5.5.7 separates the two. The earlier framing of the
  odd-`segments` arc samples as a "Tier-2 rounding a correct fill may do
  differently" was too weak: the boundary is pinned, and the seg = 3 samples below
  are reproduced exactly by the §8.2.2.1.1 rule.)

  Crucially, the resample governs only what is **emitted**. The coarse
  `(i, 0, 1)` control point the extraordinary-centre stencil consumes stays the
  **raw** 45° arc sample (§8.5.5.5(a), and the "the centre stencil consumes the
  *raw coarse* profile mids" paragraph of §8.5.5.5 — *not* (d), which is the
  interior-grid resample; and §8.9.5.3) — the arc chain feeds the centre raw and
  the rim resampled, exactly like the flank chains.

**Oracle-verified worked values** (`octagonal_bipyramid`, three beveled apex edges,
`offset = 0.2`, `midpoint = (−0.19194, −0.19194, 1.11243)`, `B_1 = (−0.19194,
0.46338, 0.45712)`, `B_3 = (0.46338, −0.19194, 0.45712)`), by fresh `bms_bevel`
vertex read-back:

- **`segments = 4`** (power of two — exact): `s_1 = P(cos 67.5°, sin 67.5°) =
  (−0.14205, 0.21260, 0.65802)`, `s_2 = P(cos 45°, sin 45°) = (0, 0, 0.72856)`
  (the on-bisector bulge — **identical** to the seg = 2 bulge, confirming the 45°
  sample is segment-count-independent), `s_3 = (0.21260, −0.14205, 0.65802)` (the
  mirror of `s_1`). All three match the oracle to five digits.
- **`segments = 3`** (non-power-of-two — **the symmetric-cell counter-example**):
  this fan's arc cell is **symmetric** (`|midpoint − B_1| = |midpoint − B_3| =
  0.92676`), and the samples move anyway. The *raw* arc would place
  `s_1 = P(cos 60°, sin 60°) = (−0.10415, 0.13572, 0.69698)`; the resampled oracle
  lands `s_1 = (−0.09167, 0.13719, 0.68304)` (`s_2` its mirror `(0.13719, −0.09167,
  0.68304)`), a displacement of ≈ 0.019 world-units — **≈1900 quanta**, ~240× the
  §8.5.5.7 Tier-2 band. That displacement is the §8.2.2.1.1 chord-fraction resample
  read off the **4**-segment polyline (`N = next pow2 ≥ max(4, 3) = 4`, *not* six),
  it is **reproducible exactly** — not a free rounding — and it is the standing
  refutation of any "symmetric cells are exact" or "skew gates the resample" rule at
  non-power-of-two `segments`.

**Oracle-verified worked trace — the *asymmetric* (absorbed-leg) reflex fan at
`segments = 2`, where the arc resample is load-bearing.** Same fixture, but the
three beveled apex edges are `{0,1}`, `{0,3}`, `{0,4}` (leg `{0,2}` unbeveled and
absorbed into the convex sector; the 225° reflex sector absorbs legs 5–8), so the
arc's two ends sit at very different distances from the stored midpoint:

```text
B_1      = (-0.36871,  0.24371,  0.42679)      (arc end on the {0,4} flank)
B_3      = ( 0.16161, -0.08839,  0.69823)      (arc end on the {0,1} flank)
midpoint = (-0.03661, -0.08839,  0.89645)      (the sector's un-mitered meet-point)

cell legs:  |midpoint − B_1| = 0.664     |midpoint − B_3| = 0.280     (grossly skewed)
```

The raw 45° bulge — the value a "the arc is never resampled" reading emits — is

```text
   P(45°) = (-0.07582,  0.00888,  0.70083)          ← WRONG as an emitted vertex
```

Its chord fraction along `[B_1, P(45°), B_3]` is `f = 0.6443` (not `0.5` — the
skew). The 4-segment arc polyline, walked **from `B_1` in descending angle** (the
convention warning above — `P(90°) = B_1`, `P(0°) = B_3`), is

```text
   Q_0 = B_1        Q_1 = P(67.5°)    Q_2 = P(45°)    Q_3 = P(22.5°)    Q_4 = B_3
```

with normalised chord fractions `g = (0, 0.3416, 0.6334, 0.8485, 1)` — decreasing
chord lengths, as they must be when walking from the long-leg (`B_1`) end toward the
short-leg (`B_3`) one. `f = 0.6443` falls in the span `[Q_2, Q_3] = [P(45°),
P(22.5°)]` at sub-fraction `0.0506`, and the resample yields

```text
   s_1 = (-0.06892,  0.00524,  0.70273)             ← the oracle's emitted vertex
```

The raw bulge misses it by `0.00803` world-units — **≈ 803 position quanta**, ≈100×
the ≤8-quantum §8.5.5.7 Tier-2 band, so it is a hard A/B failure, not a rounding. The same
driver's `segments = 3` arc samples fall out of the identical rule
(`s_1 = (−0.17137, 0.07719, 0.63148)`, `s_2 = (0.02278, −0.04320, 0.72796)`,
against raw values `(−0.17610, 0.07766, 0.63506)` / `(0.01801, −0.04390, 0.73442)`).
Meanwhile the **raw** bulge `P(45°)` is still exactly what the cap centre consumes
as its coarse `(i, 0, 1)` control point (§8.9.5.3) — the two roles must not be
conflated. Both facts are pinned oracle-side by
`adj_cap_rim_mids_are_chord_fraction_resamples_including_the_arc_chain` and
`adj_cap_apex_is_the_extraordinary_centre_of_the_raw_coarse_mids`
(`bevel_adj_boundary_resample.rs`).

The two ends `B_1`, `B_3` are the seg-independent reposition values,
identical across `segments` (§8.9.2.3).

###### 8.9.5.2 Flanking cross-section chains at general `segments`

Every *non-reflex* ring edge of the outer-miter cap crosses a **beveled** edge and
carries that edge's ordinary cross-section chain (§8.2.2.1): `segments + 1` samples,
its two ends the ring boundverts. §8.9.2.2 pinned the single interior sample of the
reflex sector's two **flanking** beveled edges at `segments = 2`: because the
arc-end reposition (§8.9.2) slides `B_1` / `B_3` inward, the flanking cross-section
cell is **skewed** (its two legs have unequal length), so its interior sample is the
§8.2.2.1.1 chord-fraction resample of the doubled profile, *not* the naive 45° cell
point (the ~50-quanta B2 residual).

This generalises with no new mechanism: at general `segments` each flanking
cross-section carries `segments − 1` interior samples, and **each** is read off the
source polyline — the profile materialised at `N = next power of two ≥
max(4, segments)`, **not** at `2·segments` — at that sample's chord fraction of the
even-arc-length parametrisation. It is the §8.2.2.1.1 resample applied once per
interior index rather than once total. (At `segments = 3` the source is the
**4**-segment profile, not a 6-segment one; at `segments = 5, 6, 7` it is the
8-segment profile; at `segments ∈ {4, 8, …}` there is no source-vs-target gap and no
resample at all.)

The non-flanking (interior-sector) beveled edges — e.g. the middle `A–R2` of a
three-edge fan — are **symmetric** equal-offset cells. That buys them exactness
**only where symmetry is the gate**: at `segments = 2` (and, vacuously, at the
power-of-two counts where nothing resamples). At `segments = 3, 5, 6, 7, …` their
interior samples are resampled and displaced just like everyone else's — symmetry
does not exempt a chain from part (i) of the gate (§8.2.2.1.1).

> **Apply the resample to *every* ring-edge chain of the cap — including the reflex
> `ARC` chain — and never gate it on chain *kind* or on skew alone.** The fill does
> not know or care what kind of chain a ring edge carries: it materialises each
> chain's own profile at the source resolution `N` and reads the target samples back
> by chord fraction (§8.2.2.1.1). Two failure modes, both real:
>
> - **Gating on chain kind.** Treating the arc (or a patch chord) as "internal,
>   therefore never resampled" is a bug: the arc cell of an **asymmetric**
>   (absorbed-leg) reflex fan is the most skewed cell in the whole cap (legs `0.664`
>   vs `0.280` on the §8.9.5.1 worked driver), and skipping its resample misplaces the
>   emitted bulge by ≈803 position quanta — far more than the ≈50-quanta flanking
>   cross-section residual this subsection was originally written about. It is
>   invisible on a *congruent* seg-2 reflex fan, whose arc cell is symmetric and
>   therefore resamples to the identity — which is exactly why the symmetric worked
>   examples never caught it.
> - **Gating on skew.** Skipping the resample for symmetric cells is correct **only
>   at `segments = 2`**. At any non-power-of-two `segments` a symmetric cell's interior
>   samples move too — §8.9.5.1's `segments = 3` congruent-fan arc (symmetric legs,
>   ≈1900 quanta of displacement) is the counter-example. A skew-gated implementation
>   reproduces every seg-2 driver and then fails the entire odd-`segments` family.

Applied unconditionally — at every `segments`, on every ring chain — the resample
returns each sample unchanged wherever the two-part gate says it should, and moves it
wherever the gate says it must. So it is always safe to run, and it needs neither a
chain-kind test nor a skew test: **just always run it.**

###### 8.9.5.3 The outer-miter cap as the general valence-`(s+1)` grid

> **Notation — `s` means two different things in this guide; here it is the *sector*
> count.** In this subsection `s` is the number of **sectors** of the *un-mitered*
> junction (= its beveled-edge count), and the outer-`ARC` cap's **ring valence** is
> `s + 1`. §8.5.5.5(e) uses `s` for the **ring valence itself**. So "the valence-`s`
> grid of §8.5.5.5" is instantiated here at valence `s + 1`, and every degree /
> face-count statement below is in terms of the **ring valence `s + 1`**, never `s`.
> The three-beveled-edge driver worked at the end has `s = 3` sectors and a
> **valence-4** ring.

The pieces combine into one fill, not a family of special cases. The outer `ARC`
miter presents the junction with an **`(s + 1)`-boundvert ring**: the `s − 1`
unmitred sharp meet-points of the non-reflex sectors, plus the reflex sector's two
repositioned arc ends `B_1`, `B_3`. Around that ring **exactly one** ring edge
(`B_1 → B_3`) is the reflex **arc**, and its chain is the §8.9.5.1 arc samples;
every other ring edge crosses a beveled edge and its chain is that edge's
cross-section (§8.9.5.2). The two chain kinds are **interchangeable** `chain_of`
inputs — each is `segments + 1` samples whose ends are the two ring boundverts — so
this heterogeneous ring feeds the **general valence-`(s + 1)` adjacency grid of
§8.5.5.5 with no miter-specific step**: the centre-fullness seed (§8.5.5.5(b)) and
the subdivision-relaxation interior (§8.5.5.5(c)) run over the `(s + 1)`-gon ring
exactly as for any general junction, and the parity of `segments` decides the centre
by **§8.5.5.5(e)**, not by any outer-miter rule:

- **Even `segments`** → the `s + 1` sub-patches weld at one shared
  extraordinary-centre apex (the §8.9.5 worked pull-in), **no central face**.
- **Odd `segments`** → no sample lands on the centre; the innermost ring is `s + 1`
  seam verts closed by **one central `(s + 1)`-gon** (a triangle for a valence-3
  ring, a **quad** for valence-4, a pentagon for valence-5, …), each seam vert
  bilinearly blended from its sub-patch's boundvert, the two flanking chains' inner
  ends, and a fullness-tilted central control vert `G_i` (§8.5.5.5(e); the tilt
  magnitude is a Tier-2 free choice).

**The cap centre is fed each ring chain's *raw coarse control-net mid*, not the
emitted resampled chain samples.** When the even-`segments` weld computes its shared
apex (§8.5.5.5(b)/(c)), the mid-chain samples it consumes are the coarse `(i, 0, 1)`
control points of each ring edge — the sector's single **raw** profile point at the
coarse `segments = 2` resolution (§8.5.5.5(a), and the "the centre stencil consumes
the *raw coarse* profile mids" paragraph of §8.5.5.5). Each ring edge supplies its *own*
profile's raw mid: the reflex **arc** ring edge (`B_1 → B_3`) contributes the raw
45° arc profile point (§8.9.5.1 at its coarse `k = 1`), and each **flank** ring edge
contributes the cross-section profile point (§8.9.5.2 / §8.6 at coarse `k = 1`).
These are the *pre-resample* mids. The §8.2.2.1.1 chord-fraction resample touches
only the **emitted** boundary chains and runs strictly *after* the centre is fixed
(the "the centre stencil consumes the *raw coarse* profile mids" paragraph of
§8.5.5.5); its resampled mids must **never** feed the centre stencil.
Substituting the emitted resampled mids for the raw coarse mids displaces the apex
(≈102 quanta on the absorbed-leg driver) — a coarse-net input error, not a Tier-2
free choice (§8.5.5.7).

> **The mirror-image error is the one that bites hardest here.** The resample is
> emitted-boundary-only, but it is emitted-boundary-**universal**: it applies to the
> reflex arc chain exactly as it does to the flank cross-sections (§8.9.5.2). So the
> arc's raw 45° bulge is *both* the coarse `(i, 0, 1)` control point that feeds this
> centre stencil *and* the value that must **not** be emitted as the rim vertex —
> the emitted bulge is its chord-fraction resample. On an absorbed-leg (asymmetric)
> fan the two differ by ≈803 quanta (§8.9.5.1), so an implementation that reuses the
> emitted arc sample as the coarse mid, *or* emits the coarse mid as the rim vertex,
> fails — in opposite places. Feed the centre raw; emit the rim resampled; do both
> for every ring chain.

*Worked centre stencil — the input, not a free kernel, sets the apex.* For the
valence-4 outer-miter cap (`s = 3` sectors + one reflex arc split →
`(s + 1) = 4` boundverts, Sabin weight `γ_4 = 0.25`, fullness `0.559`), expanding
the once-subdivided extraordinary-centre stencil of §8.5.5.5(c) into its coarse
inputs collapses to a fixed affine blend (the sharpening mask's boundvert terms and
the fullness seed fold into the `mean_b` and `v` coefficients):

```text
   apex = 0.5·mean_mid + 0.186·mean_b + 0.314·v
```

where `mean_mid` is the mean of the four ring chains' **raw coarse mids**, `mean_b`
the mean of the four boundverts, and `v` the original corner (the three coefficients
sum to 1). The `mean_mid` coefficient is exactly `0.5`, so half of any mid-selection
error passes straight to the apex. On the multiface-reflex **absorbed-leg** driver
(apex edges `{0,1}`, `{0,3}`, `{0,4}`; ring `s + 1 = 4`) the full stencil, fed the
four raw coarse mids, reproduces the oracle apex

```text
   apex = (-0.03309,  0.12983,  0.73551)
```

to f32 precision — so this apex is **strictly pinnable**, not a Tier-2 free centre.
Feeding it the §8.2.2.1.1-resampled *emitted* mids instead lands
`(−0.03228, 0.12925, 0.73572)`, ≈102 quanta out: small, but an order of magnitude
past the ≤8-quantum §8.5.5.7 Tier-2 interior band, and pure input-selection
infidelity. The fix is
**input selection** — supply the raw coarse control-net mids — not a different
interior kernel. (Pinned by
`adj_cap_apex_is_the_extraordinary_centre_of_the_raw_coarse_mids` in
`bevel_adj_boundary_resample.rs`, which also asserts the emitted-mid variant misses,
so the distinction stays falsifiable.)

**The cap, drawn.** At `segments = 2` (even) the valence-4 outer-`ARC` cap of the
three-beveled-edge driver is exactly nine vertices and four quads — and the whole of
this cycle's confusion is one vertex away from another in it:

```text
  outer-miter cap: s = 3 sectors  →  ring valence s + 1 = 4      (segments = 2, even)

        B_1 ○──────────● m_arc ──────────○ B_3    ring edge  B_1→B_3 : the reflex ARC chain
            │          ·                 │        (m_arc EMITTED = §8.2.2.1.1
            │   quad   ·      quad       │         resample of the RAW 45° bulge;
            │          ·                 │         the RAW bulge is what the centre
   m_A3     ●· · · · · ◆ · · · · · · · · ●   m_A1  stencil eats — never the emitted one)
            │        APEX                │
            │   quad   ·      quad       │         ○  boundvert  (4: B_1, B_3, M_12, M_23)
            │          ·                 │         ●  rim mid    (4: DEGREE 3 — boundary)
       M_23 ○──────────● m_A2 ───────────○ M_12    ◆  APEX       (1: DEGREE 4 = s + 1 — interior)

   ring edges:  B_1→B_3  reflex ARC        (mid m_arc)
                B_3→M_12  A–R1 cross-section (mid m_A1)     ── the three flank chains,
                M_12→M_23 A–R2 cross-section (mid m_A2)        each an ordinary §8.2.2.1
                M_23→B_1  A–R3 cross-section (mid m_A3)        strip profile

   4 quads, each  [boundvert, mid, APEX, mid] — they fan to the APEX, so
   deg(APEX) = 4 = the ring valence (s + 1);  deg(each rim mid) = 3.
```

At odd `segments` the `◆` is replaced by the central `(s + 1)`-gon of §8.5.5.5(e)
(a **quad** at this valence), and each ring edge carries `segments − 1` rim mids
instead of one — but the raw/emitted split and the degrees are unchanged.

> **Do not confuse the apex with the arc rim vertex.** The topology above is shared by
> every valence-4 outer-miter cap, so read the note against the **absorbed-leg** driver
> of §8.9.5.1 (same ring valence, same nine-vertex cap, only the ring's flank chains are
> `A–R1`, `A–R3`, `A–R4` there instead of `A–R1`, `A–R2`, `A–R3`). On *that* driver the
> cap's four ring-edge rim mids and its single apex all sit within a tenth of a unit of
> one another, and the *rim* vertex on the reflex arc — oracle `(−0.06892, 0.00524,
> 0.70273)`, raw-arc value `(−0.07582, 0.00888, 0.70083)` — is a **degree-3 boundary**
> vertex, while the apex `(−0.03309, 0.12983, 0.73551)` is the **degree-4 interior**
> one (four cap quads fan to it). The ≈803-quantum residual that the absorbed-leg driver
> is notorious for lives on the *rim* vertex (the missing arc resample, §8.9.5.1), not on
> the apex. (The three-beveled-edge driver drawn above has a **symmetric** arc cell, so
> at `segments = 2` its `m_arc` is emitted raw and carries no residual at all — its apex
> is the `(0.14539, 0.14539, 0.66793)` of the worked cap below. The two drivers' numbers
> are not interchangeable; only their topology is.) **Identify the apex by its degree,
> which is the ring valence `s + 1` (= 4 here), *not* `s`** — the sector count `s` (= 3)
> is the degree of a *rim mid*, so "degree `s`" points at exactly the vertex this note
> exists to distinguish the apex from. Never identify it by proximity.

**Oracle-verified worked cap** (`octagonal_bipyramid`, three beveled apex edges,
`offset = 0.2`, `miter_outer = ARC`, fresh `bms_bevel` face→vertex read-back). The
three-edge fan gives `s = 3` sectors, so the outer-`ARC` ring is **4 boundverts** —
`[B_3, meet(R1,R2), meet(R2,R3), B_1]`, valence 4 — and the four ring-edge chains are
the reflex arc `B_1 → B_3` plus the three strip cross-sections across `A–R1`,
`A–R2`, `A–R3`:

- At **`segments = 2`** (even) the cap welds a **single apex** `(0.14539, 0.14539,
  0.66793)` with **4 quads** fanning to it — the plain even valence-4 weld (the
  case an implementation may already special-case).
- At **`segments = 3`** (odd) the cap closes with **one central quad**
  `G_0 … G_3 = (0.14623, 0.28517, 0.59351)`, `(0.02381, 0.19835, 0.66273)`,
  `(0.19835, 0.02381, 0.66273)`, `(0.28517, 0.14623, 0.59351)`, and **9 cap faces**
  total: 4 sub-patch quads + 4 seam-bridge quads + the 1 central quad — exactly the
  §8.5.5.5(e) odd-parity grid at valence 4. The reflex ring edge's interior arc
  samples `s_1 = (−0.09167, 0.13719, 0.68304)`, `s_2 = (0.13719, −0.09167,
  0.68304)` (§8.9.5.1) feed two of the four sub-patches; the flanking strip chains
  (§8.9.5.2) feed the rest.

So the seg = 2 outer-miter cap is **not** a distinct algorithm from the seg = 3
one: both are the §8.5.5.5 general grid over the `(s + 1)`-boundvert ring, and the
only things that change with `segments` are (i) the arc chain length (§8.9.5.1),
(ii) the flanking cross-section chain length (§8.9.5.2), and (iii) the even/odd
centre parity (§8.5.5.5(e)) the grid **already** dispatches on. An implementation
that hardcodes the reflex cap to even / `segments = 2` (welded apex only) closes the
odd-`segments` gap by lifting exactly those three to the general forms above — the
odd cap routes through the *same* grid emitter as the even one, with the parity flag
flipped and the central `(s + 1)`-gon closed; no new fill primitive is introduced.

##### 8.9.6 Element-count deltas

Miters change counts purely through the **extra boundverts** they add to the
ring; the fill then tiles the enlarged ring by the same §8.5 rules. Per affected
sector, relative to the sharp `s`-boundvert ring:

| Miter on the sector | Extra boundverts | Ring effect |
|---|---|---|
| Sharp (`SHARP`) | `+0` | one meet-point boundvert (the §7.6.2 baseline) |
| Outer `ARC` (reflex) | `+1` | `B_1 → B_3`, arc fill between them |
| Outer `PATCH` (reflex) | `+2` | `B_1 → B_2 → B_3`, flat patch strip |
| Inner non-sharp (non-reflex) | `+1` per non-reflex sector | `B_1 → B_3`, spread arc fill |

Because at most one sector is reflex, the outer miter contributes at most `+1`
(ARC) or `+2` (PATCH) boundverts to the whole junction, while the inner miter can
contribute `+1` for each of the several non-reflex sectors. The resulting
vertex / edge / face totals follow from feeding the enlarged ring through the
chosen fill at the chosen `segments`, exactly as the no-miter case does — so the
counts are not a fixed closed form here; the A/B canonical compare (§9) reads
them from the oracle.

##### 8.9.7 Interaction with [P], [V-*], [L], and [W]

- **[P] placement (§8.2).** The miter never changes the **meet-point solve**;
  it adds boundverts *at* the meet-point and then slides the end ones (outer:
  neighbour planes; inner: `spread`). The base meet-point is still the §7.6.2
  pairwise offset-line crossing.
- **[V-*] fill (§8.5 / §8.3).** The miter reshapes the fill **only at the
  affected sector**, by handing the grid extra ring entries and a circular miter
  profile (§8.9.5). The rest of the patch is untouched.
- **[L] `loop_slide` (§8.8).** A slide moves a *boundvert* during placement; a
  miter reshapes boundverts *after* placement. Where both apply to the same
  sector, the slide runs first and the miter adjusts its output — but neither
  requires the other (§8.8.6).
- **[W] weights (§8.7).** Orthogonal: weights prescale the offset that feeds the
  meet-point; the miter acts on the resulting boundverts.

##### 8.9.8 Dependency and scope

[M] depends on **[P]** (the boundvert ring) and on a **fill** existing to span
the enlarged ring — [V-ADJ] (§8.5) for the rounded grid; `CUTOFF` is excluded
(§8.9.5). It is the DAG stage after the fills in
[`../../bmesh-parity/prerequisites/bevel_vmesh.md`](../../bmesh-parity/prerequisites/bevel_vmesh.md).
What this section pins to implementable depth: the reflex/non-reflex
classification (§8.9.1), the outer miter boundvert additions and neighbour-plane
repositioning (§8.9.2), the inner miter arc-start construction and `spread`
placement (§8.9.3 / §8.9.4), the circular miter profile and its consumption by
the adjacency grid (§8.9.5), and the per-sector count deltas (§8.9.6). Both miters
route to the **same** fill, because either one raises the boundvert count above
three and so falls off the closed-form tri-corner snap (§8.5.2): the **inner** miter
turns each non-reflex sector into a two-boundvert arc (a three-edge cube corner
becomes a six-boundvert ring), and the **outer** miter adds `+1`/`+2` boundverts at
the reflex sector — in both cases the junction is filled by the **general
non-symmetric / general-valence adjacency grid of §8.5.5.5** (centre-fullness seed +
subdivision-relaxation stencil), *not* the forced tri-corner fill (§8.9.5 works the
inner-miter apex through it). So both miters are implementable against documented
fills; the remaining gap is the loopmesh implementation of that general grid and of
the profile-grid variants (§8.5.5.5(f) — distilled bar the square grid's arc- and
patch-sector centreline seeds, (f.5)), not a missing algorithm.

---

### 8.10 The shading post-pass: `harden_normals` and `face_strength_mode`

Two of the §8 parameters do not touch geometry at all. After the whole bevel has
been built and positioned — all ring verts placed, all chamfer strips and corner
caps stitched, all fills filled — a final **shading post-pass** runs that writes
only *attributes*. It creates no vertex, edge, or face and moves nothing. It is
the last of the §8.1 "independent of the patch machine" facets: it consumes the
finished mesh, whatever segment count produced it, and stamps per-face and
per-loop customdata. `harden_normals` and `face_strength_mode` are independent of
each other (either, both, or neither may run) and independent of the fill.

Both effects classify every face by its **bevel provenance** — the same
face-provenance distinction §6.6.1 draws when deciding which face inherits which
material, re-grouped into the four kinds the post-pass keys on. (§6.6.1 classifies
only the new and re-stitched faces; here we fold junction-patch corners into
corner-cap and profile strips into chamfer-strip, and add an explicit
untouched-original category §6.6.1 has no need to name. It is a compatible
re-grouping of the same underlying provenance, not a verbatim reuse of §6.6.1's
list.) The four kinds:

- **untouched original** — a face no part of the bevel touched; its boundary and
  attributes are exactly as they were on input.
- **reconstructed original** — an original face that *survived* but had one or
  more of its corners re-stitched off the removed vertex/edge onto ring verts
  (§6.1). It keeps its face identity and its per-face attributes; only its
  boundary loop changed.
- **corner-cap face** — a face newly created to close off a beveled *vertex*
  (the vertex-bevel cap of §5, or a corner fill of §6.1 / the vmesh corner of
  §8).
- **chamfer-strip face** — a face newly created *along* a beveled *edge* (the
  edge-bevel strip of §7, or a profile strip face at multi-segment, §8.2).

An implementation needs a way to recover this kind for any face after the build —
a small per-face tag recorded at creation time, carrying the same face-provenance
information §6.6.1's material inheritance keys on (§6.6.1 resolves provenance at
face-creation time rather than positing a persistent stored tag, but the same
distinction is what a post-pass tag records), defaulting to "untouched original"
for any face the bevel never recorded.

Neither effect is gated on `segments`: at one segment the caps and strips are the
§6.1 / §7 faces; at `segments ≥ 2` they are additionally the profile-fill faces,
but every fill face still classifies as corner-cap or chamfer-strip, so the same
rules apply with no new algorithm — only more faces to visit.

#### 8.10.1 `face_strength_mode` — the per-face weighted-normal strength tag

`face_strength_mode` stamps a single integer onto each face into a dedicated
**face-domain 32-bit-integer customdata layer**. Downstream, a weighted-normal
pass reads that integer to decide which faces *dominate* a shared vertex's
normal: a face with a higher strength wins the vertex normal over a lower-strength
neighbour. The bevel's job is only to *write* the strengths; nothing in bevel
consumes them.

**The three strength levels**, mapped from face kind. The exact sentinel values
are part of the observable layer (a compatible implementation must write the same
integers, not merely the same ordering):

- **weak** = `-16384`
- **medium** = `0`
- **strong** = `+16384`

**The kind → strength map:**

| Face kind | Strength written |
|---|---|
| corner-cap | weak (`-16384`) |
| chamfer-strip | medium (`0`) |
| reconstructed original | strong (`+16384`) |
| untouched original | strong (`+16384`) |

So the new bevel surface is made *weaker* than the surrounding solid: caps
weakest, chamfer strips next, and the untouched/reconstructed body strongest —
which makes the body's normals dominate the shading at the seams where they meet
the bevel.

**The layer.** The values live in a named face customdata layer under a **fixed
conventional name** shared with the weighted-normal consumer
(`"__mod_weightednormals_faceweight"`); an implementation must use that same name
so the producer and consumer agree. If the layer is not already present on the
mesh it is added first, initialised to `0` (the medium sentinel) on every face,
and then the stamped faces are overwritten.

**The `mode` gate** decides *which* face kinds actually get stamped. The four
modes form a nested inclusion — each stamps a superset of the previous — running
from "stamp nothing" to "stamp every face". Treating the modes as an ordered
scale `NONE (0) < NEW (1) < AFFECTED (2) < ALL (3)`:

| Face kind | Strength | Stamped when `mode` is at least |
|---|---|---|
| corner-cap | weak | `NEW` |
| chamfer-strip | medium | `NEW` |
| reconstructed original | strong | `AFFECTED` |
| untouched original | strong | `ALL` |

- **`NONE`** — the pass does not run; no layer is created and no face is stamped.
- **`NEW`** — stamp only the *newly-created* bevel faces (corner-cap → weak,
  chamfer-strip → medium). Reconstructed and untouched originals are left at the
  layer default.
- **`AFFECTED`** — additionally stamp the reconstructed originals (strong): the
  faces the bevel *altered* but did not create. Untouched originals stay at
  default.
- **`ALL`** — additionally stamp the untouched originals (strong) too, so every
  face in the mesh carries an explicit strength.

A face whose kind is below the mode's threshold is **not written** — it keeps the
layer's default (`0`), which is *not* the same as being explicitly stamped medium
unless it is a chamfer strip. Under `NEW`, for instance, a reconstructed original
reads `0` because it was skipped, while a chamfer strip reads `0` because it was
stamped medium; the two are indistinguishable in the final layer, which is the
intended behaviour (the consumer only needs the relative levels the mode chose to
express).

Unlike `harden_normals` (below), this pass has **no offset gate** of its own: it
runs whenever `mode ≠ NONE`. (A zero-offset bevel builds no new faces, so only
reconstructed/untouched originals would exist to stamp, but the pass still runs.)

**Equivalence.** Two implementations agree on this axis iff, for every face
matched by the mesh isomorphism ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)),
the face-strength layer carries the same integer — including faces left at the
default `0`. This is a **face-domain integer customdata** comparison, so a
canonical form that captures only topology cannot see it: pinning this axis
requires reading the named strength layer per face.

#### 8.10.2 `harden_normals` — hardening the loop split-normals across the bevel

`harden_normals` writes **per-loop custom split normals** so the flat new bevel
faces read as a crisp, hard-shaded transition while the surrounding original
surface keeps its smooth shading. Like §8.10.1 it changes only attributes — the
per-loop custom-normal layer — never topology or positions.

**Preconditions / gate.** Two conditions must hold for the writeback to take
effect:

1. **Nonzero offset.** A zero-offset bevel built no new geometry, so the pass
   bails immediately.
2. **Custom split normals in use (the gate).** The *effect* only manifests when
   the mesh is in the custom-split-normal / auto-smooth regime — i.e. the mesh is
   configured to store per-loop custom normals at all. If it is not, hardening has
   nowhere meaningful to write and the pass produces no visible change; this is the
   single condition that decides whether harden applies. Do not conflate this gate
   with the construction step below: the *presence or absence of already-populated
   custom-normal data* does not abort the pass, and the pass does not itself create
   the persistent custom-normal layer as a way of "turning on" the regime — it is
   the mesh's smooth-normal configuration that gates.

   Given the gate passes, there is a **construction step** that runs regardless of
   whether custom-normal data existed beforehand. The pass works against a runtime
   loop-normal-*space* frame array (the per-loop reference frames described below),
   and that frame array is always (re)built freshly for this pass from the current
   face/vertex normals — it is transient working state, not the stored layer.
   Building those frames naively would smooth the loop-normal spaces *across* the
   new bevel boundaries and lose the intended hardness, so **before** the frame
   array is built the boundary edges between a *smooth reconstructed original face*
   and an *adjacent new bevel face* are marked **sharp** (the same seam edges §6.7
   reasons about). With those edges sharp, the frame construction treats them as
   splits and keeps each side's loop-normal space independent, which is what lets
   the subsequent writeback record a crisp transition rather than a blended one.

**The loop-normal-space / smooth-fan machinery an implementor must model.** Each
face corner (loop) carries a normal. Around a vertex, a maximal run of
smooth-shaded faces uninterrupted by a sharp edge (or by the auto-smooth angle
threshold) forms a **smooth fan**: all loops in that fan share one blended normal
at the vertex, while a sharp edge *splits* the fan so each side gets its own
normal. Each loop has a **normal space** — a small per-loop reference frame that
encodes how a custom normal is stored *relative to* the fan's default normal,
rather than as a raw world vector. Writing a hardened custom normal is therefore
two steps: (1) decide the desired **world-space** normal for the loop, then
(2) encode that world vector into the loop's normal space and store the encoded
value in the per-loop custom-normal layer at that loop's index. Before any of
this the pass refreshes the face and vertex normals so that each face's flat
normal and each vertex's smoothed normal are current.

**Which loops are hardened, and to what.** Only loops belonging to the *new*
bevel faces (corner-cap and chamfer-strip kinds) are written; loops of
reconstructed and untouched originals are left untouched. For a hardened loop the
target world normal is chosen to make the new face read flat **and** to match the
neighbouring original surface exactly where they meet. The choice keys on the two
faces adjacent to the loop *around its own vertex* — walk one step clockwise and
one step counter-clockwise through the loop's vertex fan to reach the previous
and next fan faces, and classify each by kind:

- **Chamfer-strip loop.**
  - If the fan neighbour on the relevant side is another **chamfer-strip** across
    a **length-running strip edge** (see "long edges" below), assign the
    **normalized average of the two strips' flat face normals**. This blends
    adjacent chamfer strips smoothly *along* the bevel's length while keeping each
    cross-section flat.
  - If the fan neighbour across a length-running edge is a **reconstructed
    original**, assign **that reconstructed face's flat normal**, so the chamfer's
    edge matches the original surface precisely at the seam.
- **Corner-cap loop.**
  - If **both** fan neighbours are also corner-cap faces, assign the **vertex's
    own smoothed normal** — the corner reads as a smooth rounded point among the
    cap faces.
  - If a fan neighbour is a **reconstructed original**, assign **that face's flat
    normal**, matching the original surface at the corner seam.
  - Otherwise (a mixed cap/strip neighbourhood) look one fan-step *further* out
    and apply the same principle one ring outward: if the further face is a
    reconstructed original reached across chamfer strips, take that reconstructed
    face's flat normal; if the loop sits between two chamfer strips, take the
    normalized average of those two strips' flat normals. The governing principle
    throughout is identical: **match the adjacent original surface where one exists;
    where none does, blend the two chamfer strips that flank the loop, and where
    the corner is enclosed entirely by cap faces, use the vertex's own smoothed
    normal so it reads as a rounded point.**

**Long edges.** Along a chamfer strip, distinguish the two edges that run *along*
the bevel (connecting successive cross-sections, i.e. the strip's lengthwise
boundaries) from the two that run *across* it (the cross-section chords). Only the
lengthwise ("long") edges gate the average-vs-copy choice above, because they are
the edges separating a chamfer face from its lengthwise fan neighbour; the
cross-section edges separate it from the *next segment* of the same strip, which
is not a shading boundary. An implementation tags the long edges at strip-build
time (they emanate from the strip's two bevel-corner verts) so the post-pass can
recover which fan step is the one that matters.

**Equivalence.** Two implementations agree on this axis iff, for every loop of a
matched new bevel face, the stored custom normal *decodes* to the same world
normal within tolerance. Because the value lives in the per-loop custom-normal
layer and is stored relative to a per-loop frame, the comparison must read that
layer (and know each loop's normal space) — a topology-only canonical form is
blind to it, exactly as in §8.10.1.

**Scope.** This is a leaf pass with no dependency on the vmesh patch machine
(§8.1): it visits whatever new faces exist. At one segment those are the §6.1 cap
and §7 strip faces; at `segments ≥ 2` the profile-fill faces join them but
classify as corner-cap or chamfer-strip, so the rules above extend unchanged. It
is independent of `face_strength_mode` (§8.10.1) — the two post-passes touch
disjoint customdata (per-loop normals vs a per-face integer) and may run in either
order.

---

## 9. Equivalence and testing

Two bevel implementations are compatible for the foundational case if, for every
input mesh and `offset`, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **`verts.out` / `edges.out` / `faces.out` enumeration order** — sets; the
  canonical comparison ignores them and compares the resulting mesh.
- **New-vertex positions within tolerance.** The ring verts are placed by the
  §4 slide; two implementations agree if each ring vert lands in the same
  quantised position bucket ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)),
  so a wrong slide distance or direction is observable as a position divergence.
- **Sub-element customdata identity.** Per-edge customdata on the new edges
  follows the §6.5 inheritance: surviving (re-pointed) edges keep their own
  layers, and each freshly-minted chamfer / fill edge inherits the per-edge
  customdata of **the winding-outgoing original edge at `v` of the rebuilt face
  that minted it** (§6.5.1) — the edge that face's corner at `v` *leaves* along,
  which is *not* in general the owner of the endpoint the face's boundary walk
  reaches first. The layer-capturing canonical form pins this per-edge axis (the
  customdata divergence below is observable only with it). **Per-vertex**
  customdata on the new geometry follows the §5.2.1 blend and is likewise
  pinnable with the layer-capturing form — with one carve-out: the
  patch-interior / apex verts of a multi-segment fill are **not**
  isomorphism-invariant (§5.2.4) and must not be hard-compared. Per-loop
  customdata rides the same blend (§5.2.5) but its donor is still stubbed at the
  §8 fills (cf. the canonical-form note in
  [`JOIN_TRIANGLES.md`](JOIN_TRIANGLES.md) §8 and
  [`CREATE_VERT.md`](CREATE_VERT.md) §5.1).
- **Which boundvert an *on-axis* wire spoke re-attaches to (§8.3.0.4).** The
  re-attachment is a Euclidean argmin over the ring's boundverts, and it is a
  genuine, assertable invariant **whenever it discriminates** — an off-axis wire
  tip has one strict nearest boundvert and a canonical comparison may pin it. But
  a far endpoint lying on the **axis** through the beveled vertex is exactly
  equidistant from every boundvert, so the winner is decided by float rounding
  across two different placement paths, and it changes with the offset and with the
  tip's distance along the axis. **Do not hard-compare a canonical form whose wire
  sits on the axis** — it can see which boundvert carries the wire and will fail on
  a rounding difference that means nothing. The counts, the face-size multiset, and
  the fact that the wire lands on a *boundvert* (rather than on the strictly nearer
  interior chain rung) are all tie-insensitive and *are* assertable. See the ⚠ box
  in §8.3.0.4 for the measured evidence.

  **The count-insensitivity above is a *single-end* claim.** When **both** wire
  endpoints are beveled, the choice is a closest-boundvert-*pair* argmin, the wire is
  visited once per endpoint, and an exact tie between two candidate pairs that differ
  in **both** elements makes the two visits mint **different** edges — so the wire
  survives **twice** and the edge count itself moves (`+1 E`). Measured: two 3×3 grids
  wired centre-to-centre with a pure-`x` shift, beveled *towards each other*, yields
  **two** face-less wire edges from the oracle (§8.3.0.4 point 3). A tied both-ends
  configuration is therefore unassertable on **counts as well as** on canonical
  topology — pick a shift with a `y` component, which makes the pair argmin strict.

Strong A/B cases for the foundational case (building on
`bmesh-compat-tests/src/fixtures.rs`):

- **Interior valence-3 vertex → triangular cap.** A vertex shared by three faces
  (e.g. a cube corner), beveled with a small offset: the corner is replaced by
  three ring verts, a triangular cap, and three re-stitched faces. The minimal
  meaningful interior pin.
- **Interior valence-4 vertex → quad cap.** The same with four incident faces
  (e.g. an interior vertex of a grid raised into a pyramid so the fan is not
  flat), checking the cap n-gon scales with valence.
- **Boundary vertex, valence 2 → open chamfer, no cap.** The *corner* of a flat
  grid, checking the valence-2 degenerate case of §2.3: two ring verts, one
  chamfer edge, one re-stitched face, **no** cap face. On its own this pin is a
  trap — it is the one boundary shape whose answer looks like "boundary corners
  are never capped", which is false. Never land it without the next one.
- **Boundary vertex, valence 3 → the ring closes across the gap and IS capped.**
  The *edge midpoint* of a flat grid's boundary (three spokes, two faces): the
  reference mints the gap edge along the boundary line and a **triangle cap**
  (§6.2). `+2 V / +3 E / +1 F` — three ring verts *minus* the consumed corner, so
  `+(n−1) = +2` V, not `+3` (§2.3). Measured on a 3×3 grid at its bottom-edge
  midpoint: 9 / 12 / 4 in, **11 / 15 / 5** out, face sizes `[3, 4, 4, 5, 5]`. This
  is the pin that discriminates the real rule from the valence-2 accident.
- **Non-manifold (bow-tie) corner, valence 4, two gaps → still one cap.** Two
  triangles meeting at a single vertex: 5 / 6 / 2 in, **8 / 10 / 3** out, sizes
  `[4, 4, 4]` — one quad cap over all four ring verts, both gap edges cap-minted
  (§6.2, "Multiple gaps"). The pin that stops "manifold corner" being read into the
  eligibility test (§2.1), and the only one that exercises `s = 2` with `n − s = 2`.
- **Face-less wire star → cap over the wires' ring verts.** A hub with three
  wire spokes and no faces at all (§6.2.1): the hub is consumed, each wire is
  re-pointed onto its own ring vert, and a **triangular cap** floats over the
  three of them. `4 V / 3 E / 0 F` in, `6 V / 6 E / 1 F` out. The two-wire hub is
  the companion pin: no cap, but the ring edge is still minted (`3/2/0` →
  `4/3/0`). Both fail loudly against any implementation that treats "has no
  incident face" as "nothing to bevel".
- **`offset` magnitude.** The same fixture beveled at two offsets, checking the
  ring verts slide proportionally (a position pin, not a topology pin — the
  topology is identical, the positions scale).
- **`offset_type` re-measurement (§4.3).** The same corner beveled at the same
  `offset` value under each of the five `offset_type` modes. The topology is
  identical across all five (same ring, same cap), so this is purely a
  **position** pin: each mode places the ring verts at a different slide distance
  per §4.3, and at a non-right-angled corner those distances genuinely differ
  (`WIDTH`/`DEPTH` scale by the corner half-angle `φ_i`, `PERCENT`/`ABSOLUTE` by
  edge length / unit slide), so a mode that silently fell back to `OFFSET` lands
  the ring verts in a different position bucket. The cube corner (a symmetric
  valence-3 fan) is a good driver: there each edge's axis-relative `φ_i` is
  `arccos(1/√3) ≈ 54.74°` — the angle between an edge and the 3-way corner axis
  `Σ uᵢ` of §4.3, **not** the `45°` half of the pairwise `90°` edge opening — so
  `WIDTH` slides by `offset / (2·sin φ_i) ≈ 0.612·offset` and `DEPTH` by
  `offset / cos φ_i ≈ 1.73·offset`, each a recognisable factor away from
  `OFFSET`'s `offset`. `PERCENT` differs by the percent-of-edge-length
  conversion (`d_i = |Aᵢ − v|·offset/100`): at the cube corner the
  edge length is `2.0` (§4.4.3), so the divergence from
  `OFFSET` is the edge length times the `/100` factor (`OFFSET` `d = 0.3` vs
  `PERCENT` `d = 2.0·0.3/100 = 0.006` for `offset = 0.3`). The four non-`OFFSET` modes thus each produce
  a distinct, checkable ring-vert position. (As §4.3 hedges, `φ_i` is only an
  approximation of the true edge half-opening, exact only on a symmetric planar
  2-edge corner, so these factors are illustrative; the harness pins the numeric
  divergence against the oracle, not against any hand-computed factor.)

- **`clamp_overlap` collision reduction (§4.4) on the adjacent-corner surgery
  (§6.4).** Bevel the two endpoints of a single shared edge in one call (e.g. cube
  verts `0` and `1` on edge `{0,1}`, edge length `2`) at an offset large enough to
  overlap unclamped (`offset = 1.5`). This is the **adjacent-corner** topology of
  §6.4: the shared edge yields two ring verts (`r_a`, `r_b`), each measured from
  the *original* edge (§6.4.1), and the face(s) straddling it are re-stitched on
  both corners with `{0,1}` surviving as the `r_a`–`r_b` inner segment (§6.4.3).
  With `clamp_overlap == true` the shared edge's collision offset
  `L / (k_a + k_b) = 1.0` caps the effective offset so the two ring verts meet at
  the midpoint — the §6.4.2 clamped-collapse, a *coincident pair* joined by a
  zero-length surviving segment, not a merged vertex; with `clamp_overlap ==
  false` they slide the full `1.5` and cross past each other. The two produce
  **different** canonical meshes (different ring-vert positions, and a
  self-overlapping inner segment when unclamped), so this is a contrast pin: a
  regression that ignored `clamp_overlap` and always took the raw offset would
  reproduce the unclamped geometry. (At a *single* beveled vertex the clamp
  reduces to the §4.1 edge-length guard and only bites at `offset ≥ L`, so the
  meaningful contrast needs the shared-edge pair, §4.4.3.)

- **Per-edge customdata inheritance on the new edges (§6.5).** Tag every cube
  edge with a distinct per-edge value (a Float3 `tint`, the shared edge `{0,1}`
  with a marker value) and bevel the two adjacent corners `0` and `1` in one
  call (the §6.4 adjacent surgery, `clamp_overlap = true`, modest `offset`).
  Compare the **layer-capturing** canonical form. The surviving shared edge `E`
  keeps `{0,1}`'s value (it is `{0,1}` re-pointed, §6.4.3); every re-pointed
  corner-adjacent edge keeps its own value (§6.5 item 1); and each freshly-minted
  corner-fill chamfer edge inherits from **the winding-outgoing original edge at
  that corner of the rebuilt face that minted it** (§6.5.1). So `{0,1}`'s marker
  value lands, at each of the two corners, on the chamfer minted by the face that
  **leaves** that corner along `{0,1}` — and because the two faces straddling
  `{0,1}` traverse it in opposite directions, that is a *different* one of the two
  at each corner (§6.4.3). Pin it that way round: an expectation phrased as "the
  chamfer next to where `{0,1}` *entered* the corner" is the inverted reading, and
  it names the chamfer minted by the face that arrives along `{0,1}`, which
  inherits from that face's *other* `v`-edge instead. Getting the endpoint the
  wrong way round rotates the corner's chamfer values by one around the cap — a
  permutation, so a topology-only or multiset-only check still passes. A
  default-fill implementation instead
  zeroes those chamfer edges, which the per-edge canonical axis flags at
  otherwise-identical topology and position (§6.5.2). This is the pin that
  catches an implementation that mints the chamfer edges fresh without inheriting
  their per-edge customdata. (Topology + position are identical between an
  inheriting and a non-inheriting implementation, so this pin **requires** the
  layer-capturing canonical form — a topology-only form passes both.)

- **Per-vertex customdata on the new verts (§5.2.1).** The failure modes this
  axis has to discriminate are three, and a careless fixture collapses them:
  a correct **blend**, a **default**-initialised block, and a plain **copy** of
  the beveled corner's block (which is the mint baseline, §5.2.1 step 1, and so
  the single most likely wrong answer). Two fixture requirements follow, and both
  are load-bearing:

  1. **The beveled corner must carry a non-default value.** On a fixture where
     `cd(v)` happens to *be* the layer default, "default" and "copy the corner"
     are the same answer and the arm cannot tell a defaulting implementation from
     a copying one — and at small `offset` the blend is *close* to both.
  2. **The far endpoints must carry values distinct from `v`'s and from each
     other.** With one shared far value the three ring verts get one shared
     blend, and a wrong donor *pairing* (say, blending against the wrong incident
     edge) is invisible. With `v`'s value repeated on a far endpoint, the
     corresponding `t_i` is unobservable.

  A distinct per-vertex value per cube vertex satisfies both. Then:

  - **The closed-form arm (§5.2.2).** Bevel a decorated cube corner at
    `offset_type = OFFSET`, and assert each ring vert reads
    `(1 − t)·cd(v) + t·cd(far)` with `t = offset / |far − v|`. This is the arm
    that fails on *both* the default and the copy implementations.
  - **The realised-fraction contrast — the arm that makes the closed form
    mean something.** The weight is read off the **final position** (§5.2.1
    property 1), not off the parameter, and only a *contrast* can see the
    difference. Bevel **two adjacent corners** of the same decorated cube at an
    `offset` large enough to collide (`1.5` on the unit-half cube), once with
    `clamp_overlap = false` and once with `true`, and assert the ring verts'
    blends come out at the **realised** `t` in each run (`0.75` clamped off,
    `0.5` clamped on) — hence that the two runs *disagree*. An implementation
    that plumbs the requested `offset / |far − v|` into the customdata path
    passes the closed-form arm and fails this one. The same shape re-run under
    `offset_type = PERCENT` catches the mirror-image bug (a customdata path that
    hard-codes the `OFFSET` measurement).
  - **The non-uniform-edge arm.** On a **cuboid** whose three edges at the
    beveled corner have *different* lengths, one `offset` yields three
    *different* `t_i`. An implementation that computes one slide fraction per
    corner rather than per edge lands all three ring verts at the same blend and
    fails here, while passing on a cube (where the three `t_i` coincide).
  - **The edge-bevel donor arm (§5.2.3).** Edge-bevel one cube edge and assert
    the strip verts blend along their **legs**. An implementation that blends
    along the *beveled* edge instead produces perfectly-shaped geometry with
    every value wrong — and, on a symmetric fixture, values that are still
    plausible. Pin the pairing explicitly.
  - **The whole-block arm.** Decorate the same fixture with a *second*
    per-vertex layer of a different type — an integer layer is the interesting
    one, since it blends and then **rounds** (§5.2.2). An implementation that
    special-cases the float layers, or that copies rather than blends the
    integer one, is caught only here.

  **Every arm above lives on a donor *boundary edge*, and so none of them
  discriminates the weight scheme.** This is the plan's most important caveat and
  the easiest thing to miss. All three single-segment classes of new vertex — ring
  verts, strip verts, clamped ring verts — land **on an original edge of their
  donor**, where §5.2.1 property (2) collapses the blend to two donors and the
  result is `(1 − t)·cd(v) + t·cd(far)`. Mean-value coordinates, triangle-fan
  barycentric coordinates and bilinear quad coordinates **all agree there**. A
  fan-barycentric implementation therefore passes the entire plan above. Two more
  arms are needed, and they are the ones that matter most:

  - **The interior-blend arm — the *only* one that pins the weight scheme
    (§5.2.4, [`../BMESH.md`](../BMESH.md) §10.1.2).** Bevel a decorated cube
    corner at **`segments = 2`** and assert the three **profile verts**
    (`(i, 0, 1)`). Each is an *interior* point of a **quad** donor — the
    pre-bevel original face it lies in — and the three weight schemes give three
    different answers there. Compute the expectation with an independent
    implementation of §10.1: axis-dominant projection of the donor's normal
    (§10.1.1), mean-value weights over the donor's **pre-bevel** four corners
    (§10.1.2) — the beveled corner `v` among them, at `v`'s original position —
    evaluated at the profile vert's final position. Then assert two negatives, both
    of which a plausible-looking implementation hits:
    - the value is **not** `cd(v)` — the answer a rebuild-in-place donor produces
      (§5.2.1 fact (a)) and the answer a per-face-collapsed donor list produces
      (fact (b)). Both wrong paths converge on this one value, so a single
      inequality catches both.
    - the value is **not** the triangle-fan barycentric blend at the same point —
      the answer a "generalised barycentric, close enough" implementation produces.

    This arm is *cheap* (one extra bevel at `segments = 2`) and it is the arm that
    separates a correct implementation from three distinct plausible wrong ones. It
    is worth landing as a model-vs-oracle property pin **and** as a cross-backend
    A/B compare.

    > **The decorating values must be NON-AFFINE on the donor quad, or the arm is
    > vacuous — and the obvious fixture is not.** Mean-value and fan-barycentric
    > coordinates both have **linear precision**: they reproduce any affine function
    > of position *exactly*. So on a donor whose four corner values happen to be an
    > affine function of the corner *positions*, the two schemes agree to the last
    > bit, however far inside the sample point lies, and the "not fan-barycentric"
    > assertion cannot fire.
    >
    > **How to test for "affine" — and the shortcut that only works on
    > parallelograms.** The general criterion is the honest one: *fit* an affine
    > function `a·x + b·y + c·z + d` to any **three** of the donor's corner
    > positions/values (three non-collinear corners determine it uniquely on their
    > plane) and check whether it reproduces the **fourth** corner's value. If it
    > does, the decoration is affine on that donor and the arm is vacuous. The
    > familiar **alternating sum** `v0 − v1 + v2 − v3 = 0` (corners in cyclic order)
    > is the *same* criterion **only when the donor is a parallelogram** — a square,
    > a rectangle, an axis-aligned cube face — because there the fourth corner's
    > position is exactly `p0 − p1 + p2` and the affine fit's prediction reduces to
    > `v0 − v1 + v2`. Use the alternating sum on a cube; use the three-corner fit on
    > anything else (a cuboid face is still a rectangle, but a sheared or non-planar
    > donor is not, and the shortcut silently mis-classifies it). On a parallelogram
    > donor the bilinear residual is then the *only* thing the schemes disagree
    > about.
    >
    > This is not a hypothetical. The natural decoration — a value that increases
    > with the vertex index, `cd(v_i) = (i + 1)/100` — zeroes the alternating sum on
    > **two of the three** donor quads at a cube corner, by accident of the cube's
    > vertex numbering. Two-thirds of the arm silently says nothing. Choose the eight
    > values so that all three donors have a non-zero alternating sum (still all
    > distinct, and `cd(v)` still non-default, per the two requirements above), and
    > **assert the non-zero alternating sum in the test** so the guard cannot rot
    > back into a vacuous fixture.
  - **The idempotence arm (§5.2.1 property 3).** Assert that the beveled cube's
    **untouched** vertices keep their per-vertex blocks *exactly*. Every one of them
    is a corner of a rebuilt original face and is therefore **re-blended** — the
    only thing that keeps its value is the on-corner short-circuit of
    [`../BMESH.md`](../BMESH.md) §10.1.3. An implementation that omits the
    short-circuit and lets the smooth mean-value formula run at a corner perturbs
    every untouched vertex by a small amount, and **nothing else in the suite
    notices**. Use a **float** layer for this: an integer layer rounds the drift
    away and the arm goes silent.

  - **What not to pin.** At `segments ≥ 2`, the patch-interior / apex verts are
    order-dependent (§5.2.4). Assert the boundverts and the profile verts; leave
    the apex to a hull / candidate-set check.

- **`material` index on the new bevel faces (§6.6).** The thing to pin is **the
  two stages**, not "the slot". A suite that only ever inspects the material slot
  is a suite a **slot-only implementation passes** — one that stamps `material`
  when `material >= 0`, inherits the slot when `material < 0`, and never copies
  the donor's *other* per-face layers. That implementation is wrong (§6.6), and
  catching it is the whole point of the suite. So:

  1. **The stage-1 arm: the `material`-independence contrast (§6.6.2 invariant
     #1).** Bevel the **same** input twice — once at `material = -1`, once at
     `material = k >= 0` — on a fixture whose original faces carry a **non-material
     per-face layer** (a per-face tint / id), and assert the new faces' per-face
     blocks agree on **every layer except the slot**. This is the arm that fires on
     a slot-only implementation: it produces the donor's tint under `-1` and a
     *default* tint under `k`, so the two runs' non-slot layers disagree and the
     assertion trips. Neither run alone can catch it; the contrast is load-bearing.
     (Also assert the obvious: the slot itself is the donor's under `-1`, and `k`
     under `k` — that is the stage-2 half, and it is the cheap half.)
  2. **The template-less arm (§6.6.1.3).** On a fixture where **no original face
     uses slot `0`**, run a §8.3 CUTOFF bevel and assert its **cut faces** (and its
     **bottom face**, when the 3-way collapse of §8.3.4 has not removed it) come out
     carrying a **default block** — default on every per-face layer, slot `0` — under
     `material < 0`, while every other new face carries a non-default one. Slot `0`
     is unreachable as an *inherit* on such a fixture, so a slot-`0` cut face is the
     unambiguous fingerprint of the template-less mint. This arm catches the
     opposite error to arm (1): an implementation that "helpfully" finds a plausible
     adjacent donor for the cut faces produces a non-default block and fails. Under
     `material >= 0` the same faces come out **default block, slot = `material`** —
     stage 2 reaches them even though stage 1 did not.
  3. **The survivor arm (§6.6.2 invariant #4).** At `material = k >= 0`, assert
     every **re-stitched original** face still carries its own original block,
     slot included. A caller who paints the bevel does not repaint the surface
     around it.

  Two donor caveats a test author must respect. First, the **ring-spanning fills**
  (cap, junction patch, endpoint fill, centre n-gon) have a donor that depends on
  the corner's fan anchor **at a seam-free interior corner**, and is therefore not
  isomorphism-reconstructable there (§6.6.1.2): on a *material-straddling* interior
  corner — e.g. any corner of the closed cube fixture — do **not** assert which
  specific incident face's slot the cap took; assert only that it is one of them.

  To pin a ring-spanning donor *exactly*, use a **corner that touches the mesh
  boundary** on a fixture with **no UV layer** — an open plane, a grid, a strip. A
  boundary leg is an interpolation seam by definition (§6.6.1.4), so the donor is
  taken by the tie-break rather than the anchor; and with no UV-class layer present
  the tie-break's only non-invariant key (the component id, §6.6.1.4.1) is never
  computed, so the pick reduces to *selection flag → material slot → bbox-centre
  z/x/y* and is a genuine isomorphism invariant. That is the sound hard-equality
  pin. **Do not** reach for the obvious-looking alternative — a UV layer whose
  islands break at the corner — as an *isomorphism-level* pin: it fires the same
  tie-break but activates the component key, whose numbering depends on the mesh's
  **face-enumeration order** (§6.6.1.4.1). That pin is only sound against a fixture
  both engines build in the same face order, and it is not what the canonical form
  models. (A single-island UV decoration is fine — it leaves the component key
  tied.)

  Second, prefer a **uniformly-materialed** neighbourhood for arms (1)–(3): it makes
  every donor agree, so the pins above become anchor-*and*-tie-break-independent and
  the suite stays sound without any boundary or UV decoration.

  Because `material` is **purely a per-face value** with no topology or position
  effect, all of the above **requires** a canonical form that captures per-face
  attributes — a topology+position form is blind to it. In the BMesh data model the
  material is the dedicated face-header field `mat_nr`, *not* a customdata layer, so
  the material-index-aware canonical compare must read `mat_nr` back from the BMesh
  side (the loopmesh side stores it as the `material_index` per-face attribute); the
  layer-capturing canonical form folds the BMesh `mat_nr` field in as a face
  `material_index` layer for the two sides to line up (§10). Note that arm (1)
  additionally needs the canonical form to capture a **non-material per-face
  layer** — the slot alone cannot express it.

- **`mark_seam` / `mark_sharp` flag propagation on the new bevel edges (§6.7).**
  Bevel a corner / edge with a seam (resp. sharp) marked on a relevant incident
  edge and compare the **per-edge seam / sharp value on the new edges** across
  implementations. Because the parameters are **flag-only** — the same bevel run
  with `mark_seam` on vs off produces an *identical* topology and *identical*
  vertex positions, only the per-edge seam bit differs — this pin **requires a
  seam/sharp-aware canonical form**: a topology+position form (and even the
  layer-capturing CD form, which does not currently read the header seam/smooth
  bits) is blind to it. The natural contrast pair (cf. the contrast-pair rule):
  (a) a **vertex-bevel / isolated-edge-bevel arm** decorated with a seam on an
  incident edge, pinning §6.7.2 / §6.7.3 — the parameter is *inert* but the
  flag still rides the §6.5-style inheritance onto the chamfer / strip edges, so
  the result with the parameter on must equal the oracle's; and (b) a
  **multi-edge junction arm** with a seam on two of three beveled edges meeting at
  the junction and the third (between them in disk order) unseamed, pinning
  §6.7.4 — `mark_seam` bridges the seam across **exactly one** patch edge: the
  single direct boundvert-to-boundvert segment spanning the unseamed gap edge
  (the cube `v0` example, the one edge `(B_0, B_1)`), **not** the full boundvert
  ring. So the parameter-on result differs from the parameter-off result by that
  one edge (the contrast that catches an implementation that ignored the
  bridging), and an implementation that flags the whole ring over-bridges and
  disagrees with the oracle on the other two patch sides. In the BMesh data
  model seam is the
  `BM_ELEM_SEAM` header bit and sharp is the *cleared* `BM_ELEM_SMOOTH` header
  bit — **not** customdata layers — so the seam/sharp-aware canonical compare
  must read the per-edge header bits back from the BMesh side in snapshot
  edge order (the loopmesh side stores them as its per-edge seam / sharp
  attributes); the canonical form folds the BMesh header bits in as per-edge
  boolean layers for the two sides to line up (see §10's note on the read-back
  the scaffold needs).

- **Per-element bevel weights (§8.7) — non-uniform offset scaling.** Bevel
  **multiple** elements with **distinct** per-element weights in one call and pin
  that the result is **non-uniform** — some corners rounded more than others — in a
  way no single global `offset` reproduces. The natural driver is a single-segment
  multi-element bevel (e.g. two non-adjacent cube corners, or the three edges of a
  cube junction) with the weight layer (`bevel_weight_vert` for vertex bevel,
  `bevel_weight_edge` for edge bevel) carrying a *different* float per element —
  say `1.0` on one, `0.4` on another. Because the weight is a pure offset prescale
  (§8.7.3) applied before any placement, the topology is identical to an unweighted
  bevel of the same elements; the discriminating axis is the **ring-vert / strip
  positions** under the §9 position-bucket canonical form. The contrast (cf. the
  contrast-pair rule for parameter-axis rows): a **distinct-weights** arm against a
  **uniform / absent-weights** arm — the distinct-weights bevel must produce a mesh
  the uniform one does not, catching an implementation that ignored the layer (and
  the §8.7.2 gate asymmetry: a present layer scales by its float, an absent layer
  under enabled weighting zeroes the bevel). The single-element case is **vacuous**
  (§8.7.5): one weighted element with one weight is indistinguishable from a
  smaller global `offset`, so the pin *requires* multiple distinctly-weighted
  elements. **This scaffold cannot run against the operator slot form** — the
  slot-form front-end hard-wires the weight gate off (§8.7.6), so the oracle
  ignores the layers (an empirical slot-form check produces an *identical* mesh
  with and without the weight layer). The pin is therefore blocked on a
  weight-honouring invocation binding (§10's note), not on the algorithm, which is
  complete in §8.7.

- **`loop_slide` (§8.8) — boundvert sliding onto a silhouette edge.** Bevel the
  **two beveled edges flanking a single silhouette leg** at an **irregular**
  junction (one unbeveled edge across which the surface bends, with the two
  beveled edges arriving at unequal angles to it) and pin that `loop_slide` on
  versus off lands the sector's boundvert at **different positions** while leaving
  the topology identical. Like weights, the slide moves only positions (§8.8.1),
  so the discriminating axis is the **boundvert position** under the §9
  position-bucket canonical form; the V/E/F counts and all incidence are unchanged
  between the two flag settings (only one vertex moves, §8.8.5). The contrast
  (cf. the contrast-pair rule): a **`loop_slide = true`** arm against a
  **`loop_slide = false`** arm on the *same* irregular fixture — the slide arm must
  produce a mesh the non-slide arm does not, catching an implementation that
  ignored the flag, and the inequality also guards against a **vacuous** pin (a
  symmetric junction, or a sector with zero / multiple silhouette legs, leaves the
  flag a no-op so on ≡ off, §8.8.5). Unlike weights, **this scaffold *can* run
  against the operator slot form**: `loop_slide` is a genuine bevel BMOP slot (it
  is the bool slot in the §10 signature), so the existing operator binding drives
  it directly — no new binding is needed (§10's note). The fixture requirement is
  the load-bearing part: a *regular* corner makes the pin vacuous, so the fixture
  must present a genuinely irregular junction with exactly one silhouette leg in
  the beveled sector.

- **Foundational edge bevel: one isolated single-segment edge (§7).** Bevel a
  single manifold cube edge (`affect = EDGES`, `segments = 1`, `offset_type =
  OFFSET`, `offset` small) — e.g. `E = {0,1}`, incident to the front and bottom
  faces, both endpoints valence-3 terminal corners (§7.2). The crease is replaced
  by the four strip verts and the strip quad (§7.3); at each valence-3 endpoint
  the corner is absorbed into the surviving third face (quad → pentagon, §7.4 /
  §7.5), so the strip quad is the only new face. The discriminating axis is again
  **topology + position**: a wrong perpendicular-slide direction or distance lands
  the strip verts in the wrong position bucket, and a wrong endpoint close changes
  the face vertex-counts. The count delta (§7.4) — `+2 V / +3 E / +1 F` over the
  cube's `8 V / 12 E / 6 F` → `10 V / 15 E / 7 F` — is the structural backstop;
  the canonical-form equality against the `bms_bevel` oracle (run with `affect =
  EDGES`) is the real check. The driver fixture is the existing
  [cube](../../bmesh-compat-tests/src/fixtures.rs); no new fixture is needed, and
  the only operator-parameter change versus the foundational vertex scaffold is
  `affect = EDGES` with the `geom` buffer carrying the **edge** `{0,1}` rather
  than a vertex. A second scaffold re-runs the same pin on a differently-oriented
  edge `{3,7}` to confirm the §7 placement is not specific to one edge's
  orientation or incident-face pair.

Because the new positions are geometry-dependent, the A/B harness runs the BMesh
bevel as the oracle and pins the resulting mesh, rather than asserting
hand-computed coordinates; the count deltas (§2.3 for vertex bevel, §7.4 for the
foundational edge bevel) serve as a sanity backstop.

> **Foundational A/B tests landed (✅), with one known open divergence.** The
> foundational single-segment vertex bevel (`offset_type == OFFSET`) is
> implemented in `LoopMesh::bevel` and A/B-pinned against `bms_bevel`: the
> interior closed-fan corner (§6.1, cube corner → triangular cap), the
> **valence-2** boundary corner (the flat grid's corner → open chamfer, no cap —
> the degenerate case of §2.3), and two non-adjacent interior corners in one call
> are real, un-stubbed A/B tests comparing canonical topology + position.
>
> **Open (⚠).** The **valence-≥3 boundary** corner (§6.2 — ring closed across the
> gap, capped) and the **face-less wire star** (§6.2.1) are A/B-pinned by
> `#[ignore]`d arms in `op_bevel.rs`: loopmesh follows the *old*, wrong reading of
> §2.3/§6.2 (no cap on an open fan) and declines a face-less corner outright. The
> arms are runnable and carry the measured oracle counts; they un-ignore when the
> loopmesh side implements this section. The **non-manifold (bow-tie) corner** of
> §6.2's "Multiple gaps" is pinned oracle-only for now, by
> `bevel_vertex_multi_gap_bowtie_corner_gets_one_quad_cap_oracle`: it states what
> the reference does with two faced steps and two gap steps (8 V / 10 E / 3 F,
> sizes `[4, 4, 4]`) so the rule is not merely asserted in prose, and it becomes a
> cross-backend arm once loopmesh caps open fans.
>
> **`offset_type` ≠ `OFFSET` self-test scaffolds landed (🔬).** The four
> non-`OFFSET` measurement modes of §4.3 have runnable self-test scaffolds that
> drive `bms_bevel` on both the oracle and the (stand-in) candidate side at the
> same cube corner, comparing canonical forms. Each mode's candidate side is
> marked with a `STUB` block to be swapped for a `LoopMesh::bevel` call carrying
> the chosen `offset_type` when the loopmesh side lands. A companion
> *contrast* assertion pins that `WIDTH`, `DEPTH`, and `PERCENT` produce a
> ring-vert geometry that genuinely **differs** from `OFFSET` at the same
> `offset` (so a future regression that ignores `offset_type` is caught), while
> `ABSOLUTE` is pinned to **coincide** with `OFFSET` at the foundational
> (no-weights) level per §4.3.

---

## 10. The FFI shape a future scaffold needs

A self-test scaffold for the foundational case would drive the bevel BMOP
through its full slot list (§1). The BMOP has no convenience C wrapper in the
vendored cut, so the shim would build the operator from its slot form: an
element buffer for `geom`, the float / int / bool scalar slots for every
parameter, and the three output element buffers. The conceptual signature a
future binding would expose (parameter set drawn from §1.2, defaults chosen so
the foundational case is reachable by passing only `geom`, `offset`, and
`affect = VERTICES`, `segments = 1`, `offset_type = OFFSET`):

```text
bms_bevel(
    bm,
    geom_elems, geom_len,   // the verts/edges to bevel (%eb-style buffer)
    offset,                 // float
    offset_type,            // int enum (0 = OFFSET for the foundational case)
    segments,               // int (1 = foundational)
    profile,                // float
    profile_type,           // int enum
    affect,                 // int enum (0 = VERTICES for the foundational case)
    clamp_overlap,          // bool
    material,               // int (-1 = inherit)
    loop_slide,             // bool
    mark_seam, mark_sharp,  // bool
    harden_normals,         // bool
    face_strength_mode,     // int enum
    miter_outer, miter_inner, // int enum
    spread,                 // float
    vmesh_method            // int enum
)
```

with the new geometry harvested from the operator's `verts.out` / `edges.out` /
`faces.out` slots (or, equivalently, by the tag the operator leaves on new
elements). Until that binding lands, the foundational row stays 📝.

**Material read-back for the `material` scaffold (§6.6 / §9).** The `material`
slot is already part of the `bms_bevel` signature (it is the int slot between
`clamp_overlap` and `loop_slide` in the §1 survey), so *driving* an explicit or
`-1`-inherit material bevel needs no new binding. But *verifying* it does: the
material-index-aware canonical compare needs to read each face's material back,
and on the BMesh side the material is the **`mat_nr` face-header field**, not a
customdata layer — so the layer-keyed canonical read-back (which looks layers up
by name) cannot see it. A material scaffold therefore needs a bulk per-face
`mat_nr` read-back that returns one slot per face in the same enumeration order
the topology snapshot uses, so the canonical form can fold it in as a face
`material_index` layer and line the two sides up. **That gap is now closed:** the
bulk per-face read-back exists alongside the single-face getter, the canonical
form folds `mat_nr` in as a `material_index` face layer, and the `material` row is
**pinned by real cross-backend A/B tests** (both the explicit-stamp and the
`-1`-inherit arm), not by a stub. What §9 identifies as the *next* strengthening is
orthogonal to this read-back: arm (1) there — the stage-1 `material`-independence
contrast — additionally needs a **non-material per-face layer** in the canonical
form, since the slot alone cannot express the whole-block inherit.

**Seam / sharp read-back for the `mark_seam` / `mark_sharp` scaffold (§6.7 /
§6.7.5 / §9).** Both flags are already part of the `bms_bevel` signature (the two
bool slots between `loop_slide` and `harden_normals`), so *driving* a seam / sharp
bevel needs no new binding. *Verifying* it once needed one: the seam/sharp-aware
canonical compare must read each edge's seam (`BM_ELEM_SEAM`) and sharp (cleared
`BM_ELEM_SMOOTH`) header bits back, and on the BMesh side these live in the
per-edge **`hflag` header field**, not a customdata layer. That gap is now
**closed**: a bulk per-edge `hflag` read-back returns one `hflag` value per edge
in the same `BM_ITER_MESH(BM_EDGES_OF_MESH)` order the topology snapshot uses (the
analogue of the bulk per-face `mat_nr` read-back), and the canonical form folds
the seam / smooth bits in as per-edge boolean layers keyed `seam` / `sharp` so the
two sides line up. On the strength of that read-back the seam / sharp scaffolds are
live: the single-segment junction bridging pin (§6.7.4), the vertex-bevel
inertness pin (§6.7.2), and now the **multi-segment junction-run bridging** pin
(§6.7.5) — a `segments = 2` 3-edge cube-corner junction with two seamed edges
flanking an unseamed gap edge, whose seam bridges across the gap as a *two-edge*
outermost-ring profile-chain run, contrasted ON-vs-OFF for non-vacuity. The
multi-segment scaffold is a self-test today (both sides run `bms_bevel`) pending
the loopmesh `segments ≥ 2` + `mark_seam` path.

**Weight-honouring invocation for the per-element bevel weights scaffold (§8.7 /
§9).** Unlike `material` and `mark_seam` (where *driving* the bevel needs no new
binding and only the *read-back* is missing), the per-element bevel weights need a
new **driving** path. The reason is the §8.7.6 gate: the operator slot form
forwards every parameter slot but **hard-wires the weight gate (`use_weights`)
off**, so even a mesh carrying the `bevel_weight_vert` / `bevel_weight_edge` layers
is beveled as if unweighted. An empirical check confirms this — a slot-form bevel
of a weighted fixture and of the same fixture without the layer produce
**identical** canonical meshes. So the existing operator binding cannot serve as
the weight oracle. What is needed is one of:

- a **direct mesh-bevel binding** that exposes the gate-on entry (the modifier-side
  bevel call) with the weight gate forced true and the two named weight layers read
  from the mesh; or
- an **extended slot-form binding** carrying an explicit `use_weights` flag (and,
  to *write* the weights for the test fixture, the existing per-element float CD
  setter already suffices — the layers are ordinary `float` customdata named
  `bevel_weight_vert` / `bevel_weight_edge`, written via the standard
  `with_vert_cd` / `with_edge_cd` decoration).

Either binding lets the oracle honour the weight layers; the *verification* side
needs **no** new read-back, because [W] is a pure **position** axis (it scales the
offset, moving ring verts / strip verts) that the existing topology+position
canonical form already captures — distinct weights produce a non-uniform geometry
the position buckets distinguish (§9). Until a weight-honouring driving binding
lands, the **Per-element bevel weights** row stays 📝 (guide complete in §8.7,
scaffold blocked on the driving FFI — *not* on any read-back, and *not* on the
multi-segment vmesh machine, since [W] is realised at `segments = 1`, §8.7.5).

**`loop_slide` needs no new binding (§8.8 / §9).** Unlike the per-element weights,
`loop_slide` is a **real bevel BMOP slot** — the bool slot already present in the
`bms_bevel` signature above — so the slot-form operator binding **drives it
through** to the operator (no hard-wired gate, unlike `use_weights`). An empirical
check confirms the slot is honoured: a slot-form bevel of an **irregular** junction
(§8.8.5) with `loop_slide = true` and the same junction with `loop_slide = false`
produce **different** canonical meshes (one boundvert moved), so the oracle
distinguishes the two settings. And the *verification* side needs **no** read-back,
because `loop_slide` is a pure **position** axis (it slides a boundvert) that the
existing topology+position canonical form already captures (§9). So the
`loop_slide` row is **scaffoldable today** on the existing binding: the only
requirement is the **irregular-junction fixture** (one silhouette leg in the
beveled sector, unequal flanking angles) that makes the slide observable rather
than a no-op. With that fixture in hand the row lands at 🔬 (runnable self-test
scaffold), not blocked on any FFI or the vmesh machine.

---

## 11. Relationship to neighbouring operators

- **`inset_region` / `inset_individual`**
  ([`INSET.md`](INSET.md)) is the closest cousin: both cut a region's corner
  back and stitch a ribbon of new faces into the gap. Inset slides a face's
  boundary inward *in the face's own plane*; vertex bevel slides a corner back
  *along its incident edges* and caps it. Both are local one-ring rewrites that
  add a ring of verts and a strip/cap of faces.
- **`poke`** ([`POKE.md`](POKE.md)) also adds a hub of new geometry at a face,
  but pokes a face's centre upward into a fan; bevel cuts a vertex's corner back
  into a cap. They are duals in a loose sense (face-centre fan vs. vertex-corner
  cap) but share no surgery.
- **The constructive primitives** ([`CREATE_VERT.md`](CREATE_VERT.md),
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8) are what the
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
split/join pairs it is built from ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8).
