# Inset

This document describes the **inset** operation in detail: the high-level
"shrink a face region inward and stitch a wall around it" tool that is, with
extrude and bevel, one of the three load-bearing modifier-stack operators.

Inset comes in two flavours that share an interpolation core but use very
different topology surgery:

- **Region inset** (the main subject of this chapter) operates on a *connected
  set* of selected faces, treating their *outer* boundary as the inset's seam.
  The selected region is shrunk inward toward its interior and a ribbon of new
  "wall" quads is stitched into the gap. Interior edges of the selection
  remain interior; only the boundary moves.
- **Individual inset** operates on each selected face independently — the
  selected face is replaced by a smaller copy of itself in its own plane,
  surrounded by a ring of wall quads, with no awareness of neighbouring
  selected faces.

The two share the per-face customdata-snapshot machinery (§7) and the
per-vertex offset solver's math kernels (§5), but their topology surgery is
otherwise disjoint. Region inset is described first and in full; individual
inset is described as a simplification in §10.

For the topologically-similar extrude family — same "selection detached
inside a ribbon of walls" output, reached by duplication rather than
in-plane offset — see [`EXTRUDE.md`](EXTRUDE.md).

---

## 1. Parameters

The operator is configured through a small bag of floats and booleans. They
fall into three groups: *what to do*, *how to size the offset*, and *how to
treat boundaries*.

| Parameter | Type | Group | Meaning |
|---|---|---|---|
| `faces` | face set | input | The selected region. Faces are *tagged* internally; topology surgery happens at the boundary between tagged and untagged faces. |
| `faces_exclude` | face set | input | (Outset only.) Faces to *additionally* mark as untagged when the input set is being inverted. |
| `thickness` | float | offset | Distance the boundary moves inward (in the surface plane). Zero means no shrink. |
| `depth` | float | offset | Distance the moved boundary additionally lifts along the face normal. Zero means the inset stays coplanar with its source faces. |
| `use_even_offset` | bool | offset | Scale the offset by `1/cos(half-angle)` at each corner so the inset stays at uniform perpendicular distance from the original boundary regardless of corner sharpness. See §5.2. |
| `use_relative_offset` | bool | offset | Scale the offset by local edge lengths so denser regions get proportionally smaller insets. See §5.3. |
| `use_boundary` | bool | boundary | Treat the *mesh* boundary (edges with only one face, where that face is tagged) as part of the inset seam, not just the *region* boundary. Ignored if `use_outset` is set. |
| `use_edge_rail` | bool | boundary | At corner vertices, prefer to slide the new vertex along an *existing* edge rather than along the bisector of the two new face tangents. Useful where the region's selection corner is also a sharp mesh corner. See §5.5. |
| `use_outset` | bool | mode | Invert: instead of inset-ing the selected region inward, treat the selected region as the *outside* and inset the *unselected* faces around it. Implemented by inverting the tag and forcing `use_boundary = false`. |
| `use_interpolate` | bool | attributes | Sample face-corner customdata (UVs, vertex colours, ...) from the *original* faces and rebake it on the rebuilt faces so attributes flow smoothly across the seam. See §7. |

The output is the same shape as for any region-shaped operator: an element
buffer of the *newly-created* wall faces (the ribbon between the original
boundary and the inset boundary). The buffer lists the walls in storage order.
Interior moved verts and edges of the shrunken region are not enumerated in the
output, but they remain in place with the same identities as before the inset.

---

## 2. The structural picture

The whole operation is most easily understood by classifying input elements
by their role and then applying surgery class by class. A region inset
distinguishes:

- **Tagged faces** — the selected region. The selection set, conceptually
  marked with a tag bit on each face.
- **Boundary edges** — edges with mixed-tag radial. Specifically:
  - **interior region boundary** — radial 2 (or more), where *exactly one*
    radial face is tagged. This is the seam every region inset must split.
  - **mesh-boundary region boundary** — radial 1, where that one face is
    tagged. Treated as part of the seam if and only if `use_boundary` is set.
  Edges where *all* radial faces are tagged, and edges where *no* radial face
  is tagged, are not boundary edges and are left alone.
- **Boundary vertices** — vertices incident to one or more boundary edges.
  These are the ones that have to be split and moved.
- **Interior vertices** — vertices of the tagged region all of whose
  incident edges are tagged-only (no mixed radial). These do not move during
  the in-plane (`thickness`) step; they only move if `depth` is non-zero, in
  which case they lift along the vertex normal they came in with (§8).

A picture of a simple case — a 3×3 quad grid with the centre face tagged —
clarifies the roles before we discuss the algorithm:

```
            before                              after

 ○───────○───────○───────○         ○───────○───────○───────○
 │       │       │       │         │       │       │       │
 ○───────A───────B───────○         ○───────A───────B───────○
 │       │       │       │         │       │ ╲   ╱ │       │
 │       │       │       │         │       │  a─b  │       │
 │       │  TT   │       │         │       │  │t│  │       │
 │       │       │       │         │       │  d─c  │       │
 │       │       │       │         │       │ ╱   ╲ │       │
 ○───────D───────C───────○         ○───────D───────C───────○
 │       │       │       │         │       │       │       │
 ○───────○───────○───────○         ○───────○───────○───────○
```

The smaller face `a b c d` is the original centre face, moved in its plane. The
sloping edges `A–a`, `B–b`, `C–c` and `D–d` join each old corner to its moved copy
and bound the four wall quads. The eight neighbours keep `A` to `D` and do not move.

The four edges of the centre face are all mixed-radial: their tagged side is
the centre face, their untagged side is one of the four neighbours. Each of
those four edges is split into two coincident edges (a "duplicate" edge) by
edge-separate; the four shared vertices are each split into one corner per
incident region; the original centre face is left to ride on the new copy of
its boundary, which is then translated inward; finally a quad is built across
each gap.

The rest of this document expands every step of that procedure to handle
non-square corners, non-manifold radials, multi-face regions, isolated faces,
non-zero `depth`, and customdata interpolation.

---

## 3. The five phases

Inset is built in five passes. The order matters because later passes assume
the bookkeeping of earlier ones.

1. **Classify** (§4). Walk every edge of the mesh, decide if it is a boundary
   edge, and if so tag it and both its endpoints with a transient tag bit.
   Compact a `SplitEdge` info record for each boundary edge into a flat array
   so later passes can index it by edge.
2. **Separate the seam** (§4.4). For every boundary edge, run an edge-separate
   so the tagged-side loops and the untagged-side loops live on *distinct*
   copies of that edge. For mesh-boundary edges (only when `use_boundary` is
   set) there is no untagged side to separate; instead a parallel copy of the
   edge is fabricated with element creation. After this pass, the tagged
   region is topologically detached from the untagged surround.
3. **Solve and move the boundary verts** (§5). For each boundary vertex, run
   vertex-separate so it splits into one copy per "fan" of attached faces.
   For each new copy that lies on the *tagged* side, compute a direction and
   distance for it to move inward and apply that displacement.
4. **(Optional) re-interpolate face attributes** (§7). If `use_interpolate` is
   on, the customdata of every face at a seam end, tagged or not, is rebaked
   from the snapshot taken in §4.5, using the new corner positions in that
   face's plane.
5. **Build walls** (§6). For each boundary edge's `SplitEdge` record, build a
   face spanning the original (untagged-side) edge and its new (tagged-side)
   copy. It has four vertices, or three if only one end of the seam split. If
   neither end split there is no wall. Copy or merge loop customdata across
   the seam.

If `depth` is non-zero, a sixth pass (§8) lifts every vertex of the input faces,
seam ends and interior vertices alike. An end of a seam's `e_new` lifts along a
normal rebuilt from the tagged faces at its seams. Every other vertex lifts along
the normal it came in with. The pass runs after phase five, so the walls count in
the shell factor (§8.2), each with the normal of the tagged face it was built from
(§8.2.1.1).

In a region without a seam, phases one to five change nothing and the operator returns
no face. The sixth pass still runs (§8). Three such regions, the last two with
`use_boundary` off:

- every face of a closed shell;
- one face that shares no edge with another;
- two faces that share one edge with a third, unselected face (§4.1), and no other edge
  with any face.

The rest of this document walks each phase in turn.

---

## 4. Phase one — classification and seam separation

### 4.1 The "mixed-radial" predicate

The phase-one core is one predicate, applied to every edge: *is the radial
cycle of this edge mixed-tag?* By "mixed-tag" we mean: among the loops in
this edge's radial cycle, at least one belongs to a tagged face and at least
one belongs to an untagged face. The predicate has three answers that matter:

- **Mixed, with exactly one tagged radial loop** — this is the *clean* case
  the algorithm is designed for, including non-manifold edges where the
  tagged region touches the unselected mesh at a single face. The single
  tagged loop is the *seam loop* and the algorithm will keep working with it.
- **Mixed, with two or more tagged radial loops** — two parts of the selected
  region meet at one non-manifold edge with at least one unselected face also
  joining. The operator declines this case (returns null seam-loop) and the
  edge is *not* separated; treating it would require deciding which tagged
  side gets the inset, which is ambiguous.
- **Uniform** — all radial loops are tagged or all are untagged. Not a seam.

```rust
fn seam_loop_for(edge: EdgeRef, tag: impl Fn(FaceRef) -> bool) -> Option<LoopRef> {
    let mut tagged_count = 0;
    let mut untagged_count = 0;
    let mut seam_loop = None;
    for l in radial_cycle(edge) {
        if tag(l.face) {
            if tagged_count == 1 { return None; }  // ambiguous
            seam_loop = Some(l);
            tagged_count += 1;
        } else {
            untagged_count += 1;
        }
    }
    if tagged_count == 1 && untagged_count >= 1 { seam_loop } else { None }
}
```

The same predicate is used a second time after seam separation (§4.4) when
the algorithm needs to pick the seam loop on a newly-separated edge: the
edge's old radial may have collapsed to one loop on each side, but the
predicate still returns the tagged loop on the right side, and that is what
later phases iterate over.

The mesh-boundary case (radial 1, tagged side) is treated as a degenerate
"mixed" — the test `use_boundary && is_boundary(edge) && tag(face_of_only_loop(edge))`
adds those edges to the seam set on top of the mixed-radial ones.

### 4.2 The boundary-edge sweep

Phase one is one mesh-wide iteration over edges. For each edge, the
predicate decides if the edge is a seam edge; if so, it:

- enables the tag bit on the edge,
- enables the tag bit on both endpoints,
- assigns a fresh **boundary-edge index** to the edge (a small integer that
  later phases will use to address it),
- records a `SplitEdge` struct holding the edge's pre-inset length, the old
  edge handle, and the seam loop.

Otherwise it disables the tag bit on the edge and both endpoints and assigns
the special index `-1` (meaning "not a seam edge"). A plain edge visited after a
seam can clear the tag of an end they share. Phase two therefore tags both ends of
every seam edge again, once it has separated the edge (§4.4).

The sweep visits the edges in storage order ([`../BMESH.md`](../BMESH.md) §3). The
result is a `SplitEdge` array with one row per seam edge, in that order, and an index
on each edge that gives its row. Seams are separated and walls are built in the order
of the rows.

### 4.3 Edge tangent: the inward direction at a seam edge

For each seam edge the algorithm also computes a unit vector in the source
face's plane, perpendicular to the edge, pointing *into* the tagged face.
This vector — the **edge tangent**, also known as the inward normal of the
edge in its face — is the direction the edge will translate during the
offset solve.

It is computed as `tangent = normalize(face_normal × edge_dir)`, with
`edge_dir` oriented in the same direction as the seam loop's traversal (the
*ordered* endpoints of the edge as seen from the loop). The cross-product
sign is what guarantees the result points inward into the seam loop's face,
not outward.

`edge_dir` is the difference of the two endpoints, not a unit vector. The
`normalize` is `normalize_or_zero` of [`../BMESH.md`](../BMESH.md) §11.1.4, applied
once, to the product. On a face with a unit normal, an edge no longer than about
`3.2e-18` (squared length at most `1e-35`) therefore has a zero tangent. In the
§5.2 bisector, each of its corners then moves along the tangent of its other
edge. Normalising `edge_dir` first would give such an edge an ordinary tangent.

`face_normal` is the face's stored normal. Inset does not recompute it
([`../BMESH.md`](../BMESH.md) §11.3), here or in the §8 depth pass. A zero
stored normal gives a zero tangent. The §5.2 bisector and the §5.6
direction with `use_even_offset` off are built from tangents, so they are zero
and those corners stay put. The §5.5 rail slide and the §5.6 slide with
`use_even_offset` on take their direction from vertex positions and keep it. The
even factor of the §5.6 slide is measured against the zero tangent and falls back
to `1`. That of the rail slide does so only if the zero tangent is the one picked
of the two (§5.5).

### 4.4 Seam separation

For each seam edge, the algorithm now runs edge-separate (§8.7 of the radial
edge structure doc) to peel the seam loop off into its own copy of the edge.
After the call:

- the *new* edge (`e_new`) is what the seam loop now sits on; it has
  exactly one face on it (the tagged face) and no untagged side;
- the *old* edge (`e_old`) is what the untagged loops still sit on; it has
  the original untagged side(s) and no tagged side.

The two edges share their endpoints — vertex separation happens in phase
three, not here.

There are two degenerate cases that the seam separation handles specially:

- *Mesh-boundary seam.* The original edge is radial-1 already (only the
  tagged face touches it). There is no untagged side to peel off. Edge
  separate is a no-op (`e_new == e_old`). The algorithm fabricates a fresh
  parallel edge between the same two endpoints — a *double edge*, in the
  language of [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3 —
  and stores it as `e_old`. The fabricated edge keeps the original's stored
  ends even if the seam loop runs from the second to the first. The loop can run that
  way if, for example, another face made the edge and has since been deleted. The wall
  face built in phase five will use the fabricated parallel edge as one side and the
  original as the other; the shared-endpoint configuration is fixed up in phase three
  when the verts are split.
- *Non-manifold seam with multiple untagged radials.* The edge had radial
  three or more, one tagged, the rest untagged. Edge separate peels the
  tagged loop into `e_new`; `e_old` keeps the remaining untagged radial of
  size ≥ 2. The wall built in phase five spans `e_new` on the tagged side
  and `e_old` on the (still non-manifold) untagged side; the new wall face's
  edge on the untagged side increases that edge's radial count by one. This
  is the unique correct outcome — the operator does not try to flatten the
  non-manifold radial.

Once the seam separation is finished, *every seam edge has been turned into
a pair* `(e_new, e_old)` of edges between the same endpoints, with all
tagged-face loops on `e_new` and all untagged-face loops on `e_old`.

On a shared seam `e_new` is the copy. On a mesh-boundary seam `e_old` is. Each seam makes
one copy, and the copies are made in `SplitEdge` order (§4.2), both kinds in one pass. All
of them are made before any side edge of a wall (§6.1). Either kind has the original's
stored ends, first and second. §6.4 gives the flags of each.

### 4.5 (Optional) customdata snapshot

If `use_interpolate` is enabled, the algorithm at this point also takes a
snapshot of every face that has a corner at either end of a seam edge. The face's
tag is not tested, so unselected faces are captured too, and one that meets the
region only at a seam end counts. A tagged face with no corner at a seam end is not
captured. Each face is captured once, and the order of capture does not show in the
result: the snapshots are read back in the order given in §7. The snapshot
records, per face:

- the source face handle,
- a deep copy of each loop's customdata block,
- a deep copy of each vertex's customdata block,
- the frame of [`../BMESH.md`](../BMESH.md) §10.1.1 for the face's stored normal,
- the 2D coordinates of each corner in that frame.

The stored normal is read here and not recomputed. If it is zero, the frame is the
zero-normal frame, which keeps `x` and `y`. A face at right angles to the `xy` plane is
then flattened to a segment, and even a corner that does not move can take other
corners' values in phase four ([`../BMESH.md`](../BMESH.md) §10.1.3).

Phase four writes the layers of one face after another, and neighbouring faces
share vertices. The deep copies let each face blend the values from before the
inset, not those a neighbour has just written. They also serve within one face,
whose corners are written one at a time while the later ones still need the original
values. In phase five the far loops of the walls copy the corner blocks from before
the offset (§6.2).

The snapshot is allocated from a memory arena that the operator owns for the
duration of the run and frees on exit.

---

## 5. Phase three — the per-vertex offset solver

After phase two has separated every seam edge but left the endpoints shared,
every boundary vertex is touched by some mix of:

- **tagged edges** — its new copy on the tagged side, freshly created by
  edge-separate;
- **untagged edges** — its old copy on the untagged side, original;
- possibly **interior tagged edges** that are not seams (their radial is
  fully tagged) but were tagged for offset purposes;
- possibly **wire or unrelated edges** that just happen to touch this vertex.

Phase three first splits each boundary vertex into one *fan-instance* per
distinct face-fan touching it (vertex-separate, §8.7 of
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)), then for each
fan-instance that lies on the *tagged* side, computes a direction and a
distance for it to move inward, and applies the displacement.

A seam endpoint that vertex-separate returns as a single fan gets no in-plane
offset, however many tagged-side seam edges it has and whatever the switches say. It
keeps its position exactly. This happens where a declined edge (§4.1) keeps the faces
on both sides of the seam in one fan. With `use_boundary` off, take faces `[0,1,2]` and
`[0,1,3]` selected, and `[1,0,4]` and `[0,2,4]` not:

```
 at vertex 0, going round:

   e_new{0,2} ─ [0,1,2] ─ {0,1} ─ [1,0,4] ─ {0,4} ─ [0,2,4] ─ e_old{0,2}
                            │
                          [0,1,3] ─ {0,3}
```

The one seam is `{0,2}`. The declined edge `{0,1}` joins both halves into one fan, so
vertex 0 stays put, while vertex 2 splits and its region copy moves. The wall is a
triangle (§6.1). With `use_boundary` on, `{0,3}` would be a seam too, and its fabricated
wire would split vertex 0.

Two seams can end at such a vertex. Select `[0,1,2]` and `[0,1,3]` and leave `[0,1,4]`,
`[0,2,4]` and `[0,3,4]`. Both `{0,2}` and `{0,3}` are seams and vertex 0 has one fan. It
stays put with `use_edge_rail` on or off, and with `use_boundary` on or off.

Both ends of a seam can be like this. Select `[0,1,2]`, `[0,1,3]` and `[1,2,3]` and leave
`[0,1,4]`, `[1,2,4]` and `[0,2,4]`, with `use_boundary` off. The one seam is `{0,2}`, and
neither end splits. No vertex moves in the plane and no wall is built (§6.1).

The test is the number of fans at the vertex. If a third, unconnected fan also touches it,
the vertex splits, and the fan that holds both halves of the seam is offset like any other
with a tagged-side seam edge. The outside faces in that fan move with it. Its wall is still
a triangle, because the halves still share that end.

The depth pass treats the unsplit vertex as any other end of an `e_new`: it rebuilds
the normal and lifts the vertex (§8). The outside faces on that vertex rise with it.

### 5.1 Per-vertex fan classification

After vertex-separate, a **seam count** selects the offset rule for each fan.

It is **how many of this fan-instance's incident edges
are both (a) a separated tagged-side seam edge (the `e_new` copies created
in §4.4, which carry the transient tag bit) and (b) have their seam loop on
a tagged face.** Equivalently: how many seam edges bound *this fan* on its
*tagged* side. Untagged-side copies (`e_old`), region-interior all-tagged
edges (which are not seams and never get the tag bit), and non-promoted
mesh-boundary edges all count as **zero**. Three cases drive the offset:

- **Two seam edges** — the common interior-of-region case. The fan-instance
  sits at the corner of the region between two seam edges; its move
  direction is the **bisector** of those two edges' inward tangents (§4.3).
  This is the dominant case in any region inset, and it is the case at
  *every* boundary vertex of a tagged region whose boundary is a closed
  loop: the boundary enters the vertex on one seam edge and leaves on
  another.
- **One seam edge** — one seam bounds the fan on its tagged side. The fan can
  have one tagged face or many, and faces outside the region too. With
  `use_even_offset` off, the corner moves along the seam's inward tangent. With it
  on, the corner slides along one of the fan's other edges, which §5.6 picks. That
  edge can be interior or on the mesh boundary.
- **Zero seam edges** — the fan-instance was tagged because its source
  vertex was an endpoint of some other seam edge, but after vertex-separate
  this particular fan has no tagged-side seam edge. This happens for
  fan-instances on the untagged side, for a selected face that touches the
  rest of the region only at this vertex, and for a mixed fan with no
  tagged-side seam edge (§5.4). They are left in place; no offset is applied.

> **With `use_boundary` on, a count of one needs a non-manifold edge.** With
> `use_boundary` on, every mesh-boundary edge of a tagged face is promoted to
> a seam (§4.1). Where no edge at the vertex has more than two faces, a tagged
> fan is a contiguous arc of tagged faces, and each of its two ends is a seam:
> an interior tagged/untagged edge or a promoted mesh-boundary edge. The count
> is then two, or zero for a closed ring of tagged faces.
>
> An edge at the vertex with three or more faces can leave one seam:
>
> - The tagged faces can end at a declined edge (§4.1), which is not a seam.
> - An uncut edge with three tagged faces can join another tagged face to the
>   fan. A closed ring of selected faces round the vertex has no seam there. Add
>   one more selected face standing on a spoke, and its other edge at the vertex
>   is the only seam. §5.6 works this case through.

The number of seam edges may also be three or more — non-manifold corners
where the region has three or more seams meeting at one vertex. The
algorithm treats these the same way as the two-seam case but only looks at
the first two seams it encounters (a *first-two-wins* fallback); this is a
deliberate simplification and an implementation may choose to flag such
configurations rather than silently truncating.

### 5.2 Direction — the bisector, and `use_even_offset`

In the two-seam case, the raw move direction is

```
tvec = normalize(tangent_a + tangent_b)
```

This bisects the angle between the two inward tangents. Moving a corner by
`thickness` along it moves the boundary inward by only `thickness · cos(θ/2)`,
measured perpendicular to the original edge, where `θ` is the angle between the
tangents. The two distances agree at a straight corner. The sharper the corner,
the narrower the inset.

When `use_even_offset` is on, the bisector is multiplied by `1/cos(θ/2)`, which
puts the inset boundary at a perpendicular distance of exactly `thickness`.

```rust
fn even_factor(tangent_a: Vec3, tangent_b: Vec3) -> f32 {
    let mid = (tangent_a + tangent_b).normalize_or_zero();
    let cos_half = tangent_a.dot(mid).abs();
    if cos_half < 1.0e-8 { 1.0 } else { 1.0 / cos_half }
}
```

The guard tests the cosine. It applies at a **spike**, a corner that folds back
on itself, where the two tangents nearly cancel and `cos_half` is about half the
corner's angle in radians. Below `1e-8` the factor is `1`, and the corner moves
by the plain `thickness` along the bisector. From `1e-8` up nothing limits the
factor: at a cosine of `2^-22` (about `2.4e-7`) and a `thickness` of `2^-10`,
the corner moves 4096 units.

`normalize_or_zero` is the routine of [`../BMESH.md`](../BMESH.md) §11.1.4. If the
squared length of `tangent_a + tangent_b` is at most `1e-35`, `mid` is zero and
the corner has no in-plane move. `depth` still applies.

Individual inset (§10) applies the same rule at every corner of the face.
`tangent_a` is there the tangent of the edge arriving at the corner in the
face's cycle, and `tangent_b` that of the edge leaving it. Which one is dotted
with `mid` matters at a spike in single precision. Take a face with normal `+z`,
a corner at the origin, and neighbours at `(1, 0, 0)` and `(1, h, 0)` with
`h = 2^-12`. The rounded tangents are `(0, 1, 0)` and `(h, −1, 0)`, and `mid` is
`(1, 0, 0)`. If the edge from `(1, h, 0)` arrives, `cos_half` is `h` and the
factor is 4096. Mirror the face so that the edge on the axis arrives, and
`cos_half` is `0` and the factor `1`.

With `use_even_offset`, a corner with one seam (§5.6) has the multiplier
`1/|tangent · slide|`, with the same `1e-8` guard. The slide's projection onto the
seam's tangent then has length `thickness`, on either side of the seam (§5.6).
With `use_even_offset` off, that corner moves along the tangent itself.

### 5.3 Distance — `thickness` and `use_relative_offset`

The displacement applied to the fan-instance is `tvec * thickness * relative`
where `relative` is:

- `1.0` if `use_relative_offset` is off;
- the **arithmetic mean** of the two seam edges' pre-inset lengths if
  `use_relative_offset` is on (or the single edge's length in the one-seam
  case).

The pre-inset lengths come from the `SplitEdge` records taken in phase one,
not from the current edge state — by the time phase three runs the verts
may have moved, so post-state lengths are not reliable.

Why pre-inset lengths? The intuition is "an edge gives proportional
authority over its endpoint's inset", so a long edge produces a wide
inset and a short edge produces a narrow one. This makes the inset on
sub-regions of varying mesh density look uniform in *parametric* width
rather than in absolute distance.

### 5.4 Vertex-glue (3+ fan-instances)

Vertex-separate gives every fan its own vertex, including fans that lie wholly
outside the region. When it returns three or more fan-instances, the ones with no
incident tagged face are spliced back into one vertex. With one or two there is
never a second one to merge, so the check is skipped.

Three or more fans arise wherever the faces and wires outside the tagged fan are
not themselves one fan:

- two unselected faces on either side of a selected one, at a vertex on the mesh
  boundary;
- an unselected face that touches the region only at the vertex;
- a corner between two promoted mesh-boundary edges. Each fabricated `e_old`
  (§4.4) is a wire, and a wire is a fan by itself.

**The test.** A fan-instance is a glue candidate if none of the faces around its
vertex is tagged. Read the face tag itself. It was set from the input before phase
one, inverted under `use_outset` (§9), and nothing has changed it: separating edges
and vertices creates no face, and the walls come later (§6). A fan with no faces
is a candidate.

Two kinds of fan have a tagged face but no tagged-side seam edge, and neither is
glued:

- A selected face that meets the rest of the region only at this vertex and has no
  seam edge here. With `use_boundary` off its edges at the vertex can be plain
  mesh-boundary edges.
- A mixed fan, where an edge with two tagged faces was declined (§4.1) and still
  joins them to an untagged face. The only seam half in the fan can be an `e_old`.

Gluing either would weld a region corner to the faces outside, and the depth pass
(§8) would lift both.

Two candidates can hold corners of one face, if that face visits the vertex twice. They
are glued like any others, and the face then visits the survivor twice. No edge joins
the two, because both were the same vertex and no edge joins a vertex to itself. For
example, take the faces `[0, 1, 2, 0, 3, 4]` and `[0, 2, 3]`, with the second one the
input and `use_boundary` off. Three fans part at vertex 0, two of them the first face's
corners, and those two become one vertex again.

**The visiting order.** Go through the seams in `SplitEdge` order (§4.2), and for
each take `e_new`'s first endpoint, then its second. Skip a vertex already handled
and any copy a separation made. Separate, offset and glue one endpoint before
separating the next. The glue frees a storage slot that the next separation can
reuse, so separating every endpoint first would change the vertices' storage order.

**The walk.** At one endpoint, take the fan-instances in the order vertex-separate
returns them:
the original vertex first, then the new vertices from the last one created to the
first ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7). For each,
apply its offset and then test it.

**The survivor.** The first candidate in that walk survives. Each later candidate
is spliced into it as it is reached: its edges are appended to the survivor's disk
in their own disk order, and its vertex is deleted. The original vertex therefore
survives if its fan is a candidate, and otherwise the candidate created last does.
The survivor keeps its own attributes, stored normal and flags. Every instance was
copied from the same vertex and a candidate is never offset, so only three things
depend on which one survives: the storage slot, the disk order and the selection
flag. The separation here does not copy selection to the vertices it makes, so the
glued vertex keeps the original's selection if the original survives and is
unselected otherwise.

```rust
fn offset_and_glue_fans(
    mesh: &mut Mesh,
    seam_end: VertRef,
    split_edges: &[SplitEdge],
    original_coords: &mut HashMap<VertRef, Vec3>,
    params: &InsetRegionParams,
) {
    let fans = vertex_separate(mesh, seam_end);
    if fans.len() == 1 {
        original_coords.insert(fans[0], mesh.position(fans[0])); // §5.5
        return; // one fan: no in-plane offset (§5)
    }
    let check_glue = fans.len() > 2;
    let mut survivor: Option<VertRef> = None;
    for fan in fans {
        original_coords.insert(fan, mesh.position(fan));
        // §5.1 to §5.3, §5.5 and §5.6; nothing if no tagged-side seam edge.
        offset_fan(mesh, fan, split_edges, original_coords, params);
        if !check_glue || mesh.faces_of_vert(fan).any(|face| face.is_tagged()) {
            continue;
        }
        match survivor {
            None => survivor = Some(fan),
            Some(kept) => {
                vertex_splice(mesh, kept, fan);
                original_coords.remove(&fan);
            }
        }
    }
}
```

Example: `open_disk_fan(3)`, three triangles round hub 0 with rim verts 1 to 4, and
the middle face `[0, 2, 3]` selected. Its two seam copies are last in the hub's
disk, so vertex-separate peels face `[0, 1, 2]`, then face `[0, 3, 4]`, and leaves
the selected face on the hub. The walk is hub, `[0, 3, 4]`, `[0, 1, 2]`. The vertex
of `[0, 3, 4]` survives, and its disk holds that face's two edges and then the
other's. The result has eight vertices, two of them at the hub's old position until
the offset and depth move the region's.

### 5.5 `use_edge_rail`

`use_edge_rail` changes the *direction* of the offset at corners between
two faces of the tagged region that share *a common non-seam edge* leading
out of the corner — i.e. where the region's selection itself has a kink
that follows an existing mesh edge.

The geometric question: if the user has selected a region whose corner is
on top of an existing edge, should the inset corner slide

- along the bisector of the two new face tangents (default), or
- along the existing mesh edge itself (`use_edge_rail` on)?

The default gives a "round" corner that ignores existing geometry; the rail
mode gives a corner that follows the existing mesh, which is usually what's
wanted when the selection corner is an explicit feature edge. The rule:

- Take the fan-instance's two seam edges (the first two, if it has more, §5.1).
  Each has one tagged face, and that face has one other edge at the corner. If the
  two faces are different and their other edges lead to the *same* far vertex,
  that edge is the rail.
- In that case, take the vector from the corner, which has not moved yet, to the
  place the far vertex had before the inset, and set `tvec` to its
  `normalize_or_zero` ([`../BMESH.md`](../BMESH.md) §11.1.4). The far vertex can be a
  copy that has already been separated and moved, off the rail or past the corner,
  and its new place would give another direction.

  Record the position of each fan-instance just before its own offset step, whether
  or not it then moves, and that of a vertex left as a single fan too. Key the
  record by the copy, not by the vertex it was separated from. A far vertex with no
  record has not moved, so its current position serves.

  When the glue (§5.4) merges a fan-instance away, drop its record. The far end of a
  rail is never merged itself, since its fan holds the rail's two faces. But a copy
  made at a later seam end can take the storage slot that the glue freed. If the record
  is keyed by slot and was kept, a rail to the new copy points at the earlier seam end.
- If the far vertex was at the corner's own position, or so near that the squared
  length is at most `1e-35`, `tvec` is zero and the corner stays in place. It does
  not fall back to the bisector.
- With `use_even_offset`, pick one of the two tangents: `tangent_a` if
  `|tvec − tangent_a|²` is greater than `|tvec − tangent_b|²`, and `tangent_b`
  otherwise, so also on a tie. With `c` the picked tangent's `tangent · tvec`,
  multiply `tvec` by `1/|c|`, or by 1 if `|c|` is under `1e-8`, as in §5.2.

For a unit tangent the squared distance is `2 − 2c`, so of two unit tangents the one with
the smaller cosine is picked, signs included. The sign is dropped only for the factor. A zero
tangent (§4.3) is at squared distance 1. It is picked if the other's cosine is over 0.5, and
the factor is then 1. If the other's cosine is under 0.5, the other is picked, although the
zero tangent's own cosine of 0 can be the smaller one.

A cosine is negative where the seam's face has a reflex corner. If the face is flat and
its angle between the seam edge and the rail is `φ`, the cosine is `sin φ`. Both are
negative only if both faces are reflex there. The two angles then add up to more than
360°, so the faces overlap or lie in different planes.

```
        rail along +x, thickness 0.3, seams given by their vectors from the corner

   seams along         cosines          c       slide
   (0,−2),  (1,−2)    −1.00,  0.89    −1.00     0.300    (first face reflex)
   (1,2),   (1.5,−1)   0.89,  0.55     0.55     0.541
   (0,−2),  (−1,1)    −1.00, −0.71    −1.00     0.300    (both faces reflex)
```

When `use_edge_rail` is on but the two seam edges *don't* share a common
far vertex (their corner is a "free" corner in the selection), the rule
falls back to the bisector formula.

### 5.6 Corners with one seam edge

This section covers a fan-instance with exactly one tagged-side seam edge
(§5.1). `use_even_offset` selects the direction:

- **Off.** The corner moves along the seam's inward tangent (§4.3) by `thickness`.
  A zero tangent leaves it in place.
- **On.** The corner slides along one of the fan's other edges, toward its far end if
  `thickness` is positive. The slide is scaled so that its projection onto the tangent
  has length `thickness`. If the edge points away from the tangent, the corner moves to
  the other side of the seam. If the edge lies in the plane of the seam's face, the
  corner ends at distance `thickness` from the seam's line. Below the `1e-8` guard
  (§5.2), the slide itself has length `thickness`.

`use_relative_offset` multiplies either move by the length of the one seam edge.
`use_edge_rail` has no effect here.

#### Which edge the corner slides along

The edge is read from the vertex's cycles. In a fan of several faces it can be an
interior edge, even if the fan also has an edge on the mesh boundary.

An edge is **marked** if it is either half of any seam. Phase one tags the edge
(§4.2), and separating it copies the tag, so `e_old` and `e_new` both stay
marked. No other edge is marked. Call the fan-instance's vertex `v`.

1. Take `v`'s disk anchor, and the loop `entry` at that edge's radial entry
   ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5).
2. Take a corner of `entry`'s face that is at `v`: `entry` itself if it is at `v`, else
   the one before it in the face's cycle, else the one after it. The one before is at
   `v` only if the face runs out along an edge and straight back.
3. The corner's outgoing edge leads to the next corner of the face. If it is not
   marked, slide along it.
4. Otherwise take the incoming edge, from the corner before. If it is not marked,
   slide along it.
5. If both are marked there is no edge. See below.

The search does not go on to another corner, and does not prefer an edge on the
mesh boundary.

The cycles are read when the walk of §5.4 reaches this fan-instance:

- Every seam has been separated (§4.4). Each `e_new` with an untagged side was
  attached to its two ends after all the input's edges, in `SplitEdge` order. Its
  radial entry is the seam loop. `e_old`'s entry has moved to the seam loop's radial
  successor if the seam loop was the entry.
- `v` has been separated. On a new vertex, the anchor is the last edge that the
  fan's collection walk recorded. On the original vertex, it is the first-attached
  edge of those that are left
  ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7).
- The glue does not change the pick, whether it runs before or after, because a fan with a
  tagged face is never glued. The separation of another seam end changes neither
  `v`'s disk nor the radial cycles.
- No wall exists yet.

```rust
/// The far end of the edge that `v` slides along. `is_marked` is true for both halves
/// of every seam.
fn slide_target(
    mesh: &Mesh,
    v: VertRef,
    is_marked: impl Fn(EdgeRef) -> bool,
) -> Option<VertRef> {
    let entry = mesh.radial_entry(mesh.disk_anchor(v));
    let corner = [entry, mesh.prev(entry), mesh.next(entry)]
        .into_iter()
        .find(|&corner| mesh.vert(corner) == v)?;
    let before = mesh.prev(corner);
    if !is_marked(mesh.edge(corner)) {
        Some(mesh.vert(mesh.next(corner)))
    } else if !is_marked(mesh.edge(before)) {
        Some(mesh.vert(before))
    } else {
        None
    }
}

/// The direction times the even factor. §5.3's scaling by `thickness`, and by the seam's
/// length with `use_relative_offset`, follows.
fn one_seam_push(v: Vec3, target: Vec3, tangent: Vec3) -> Vec3 {
    let slide = (target - v).normalize_or_zero(); // zero up to a squared length of 1e-35
    let cosine = tangent.dot(slide).abs();
    slide * if cosine < 1.0e-8 { 1.0 } else { 1.0 / cosine }
}
```

**Where the neighbour is.** `target` is the position the far end has at that moment.
If the far end is a seam end that the visiting order (§5.4) reached first, that is
its new place, on the copy that this fan's edge now ends at. If it comes later, or is
not a seam end, it is still at its old place. Section 5.5 differs: an edge rail aims
at the place before the inset.

**An edge of no length.** `normalize_or_zero` is the routine of
[`../BMESH.md`](../BMESH.md) §11.1.4. If the squared distance to the far end is at
most `1e-35`, the slide is zero and the corner has no in-plane move. It falls back
neither to another edge nor to the tangent. `depth` still applies.

#### When there is no edge

Step 5 is reached only from a corner of a face outside the region whose two edges at
`v` are both outside halves of seams, `e_old`. A tagged face has no loop on an
`e_old`, so a tagged corner between two marked edges would give the fan two tagged-side
seam edges.

BMesh has no answer there: it reads a null pointer. An implementation has to choose.
Moving the corner along the seam's tangent, as with `use_even_offset` off, is defined
and needs no other edge.

This happens only if the anchor leads to that face's corner. The examples from here to
the end of §5.6 have `use_even_offset` on, unless they say otherwise, and
`use_relative_offset` off. Take these five faces round vertex 0, created in this order,
with `use_boundary` off:

| Face | Selected |
|---|---|
| `[0, 1, 2]` | yes |
| `[0, 3, 1]` | no |
| `[0, 4, 3]` | yes |
| `[0, 4, 5, 3]` | no |
| `[0, 4, 6]` | yes |

`{0,1}` and `{0,3}` are seams. `{0,4}` has two tagged faces and is declined, so it
joins the last three faces, and `[0, 3, 1]` through the outside half of `{0,3}`, into
one fan. The fan's one tagged-side seam edge is the `e_new` of `{0,3}`. Face
`[0, 1, 2]` is a fan of its own and moves to a new vertex. The other fan stays on 0,
whose anchor is now the `e_old` of `{0,1}`. Its only loop is on `[0, 3, 1]`, and that
corner's other edge is the `e_old` of `{0,3}`, so there is no edge. In 60 of the 120
orders in which the five faces can be created, the anchor leads there. In the other
60 it leads to another corner, and the vertex slides.

#### Worked example: a fan of two faces

`open_disk_fan(3)` has the triangles `[0, 1, 2]`, `[0, 2, 3]` and `[0, 3, 4]` round
hub 0, created in that order, with the rim on a half circle of radius 1. Vertex 1 is
at `(1, 0, 0)` and vertex 2 at 60° from it. Select the first two, with `use_boundary`
off. The hub's one seam is `{0,3}`.

```
        3 ─────── 2          {0,3}  the seam
       / \       / \         {0,2}  interior to the region
      /   \  B  /   \        {0,1}  on the mesh boundary
     /     \   /  A  \
    4 ────── 0 ─────── 1      A = [0,1,2], B = [0,2,3]
```

1. The hub's disk is `{0,2}`, `{0,1}`, the `e_old` of `{0,3}`, `{0,4}`, and the
   `e_new` of `{0,3}`.
2. The separation starts at `{0,2}`. Its walk records `{0,2}`, `{0,1}`, `e_new`,
   and moves them to a new vertex, whose anchor is `e_new`.
3. The loop on `e_new` runs from 3 to 0, so the corner at the hub is the one after it.
   That corner's outgoing edge is `{0,2}`, which is not marked.

The copy slides along `{0,2}`, away from the mesh boundary. At a `thickness` of 0.25
it goes to `(0.144, 0.25, 0)`. Along `{0,1}` it would go to `(0.289, 0, 0)`.

The order of the faces, and the corner that each list starts from, decide the pick:

| Faces in the order created | Anchor | Corner | Slides along |
|---|---|---|---|
| `[0,1,2]`, `[0,2,3]`, `[0,3,4]` | `e_new` | on B, between `{0,2}` and `e_new` | `{0,2}`, outgoing |
| `[2,1,0]`, `[3,2,0]`, `[4,3,0]` | `e_new` | on B, between `e_new` and `{0,2}` | `{0,2}`, incoming, since `e_new` is outgoing |
| `[0,2,3]`, `[0,1,2]`, `[0,3,4]` | `{0,2}` | on A, whose loop is the entry | `{0,1}`, outgoing |

#### Worked example: a closed ring with a face on a spoke

With `use_boundary` on, select the four faces of `disk_fan(4)`, `[0, 1, 2]`,
`[0, 2, 3]`, `[0, 3, 4]` and `[0, 4, 1]`, and a fifth, `[0, 1, 5]`. The spoke `{0,1}`
has three tagged faces and is not a seam. `{0,5}` is the hub's only seam. Its
fabricated `e_old` is a wire, a fan by itself, so the hub splits. The new vertex's
anchor is `{0,3}`, whose entry is on `[0, 3, 4]`. The corner's outgoing edge is
`{0,3}`, and the hub slides along it. Vertex 3 is opposite 1, so the cosine is negative,
and the hub moves away from face `[0, 1, 5]`.

Wind every face the other way, and the pick depends on the corner that each list starts
from:

| Faces in the order created | Anchor | Slides along |
|---|---|---|
| `[2,1,0]`, `[3,2,0]`, `[4,3,0]`, `[1,4,0]`, `[5,1,0]` | `{0,3}` | `{0,4}`, outgoing |
| `[0,2,1]`, `[0,3,2]`, `[0,4,3]`, `[0,1,4]`, `[0,5,1]` | the `e_new` of `{0,5}` | `{0,1}`, incoming, since `e_new` is outgoing |

#### Worked example: one face

Take two quads sharing a single interior edge, and tag only one of them,
with `use_boundary` off:

[![The copy of v1 slides up and left toward v0. The copy of v2 slides down and left toward v3. One wall joins the displaced edge to the original seam.](../assets/illustrations/inset-one-seam-light.webp)](../assets/illustrations/inset-one-seam-light.webp)

*In this skewed example only f0 is tagged. Set thickness to 1.5
and depth to 0. Turn on `use_even_offset` and leave `use_boundary`,
`use_relative_offset`, `use_edge_rail` and `use_outset` off.
Each copy slides halfway along its heavy rail. From v1, `v1'`
moves up and left toward v0. From v2, `v2'` moves down and left
toward v3. All six original vertices stay fixed. One wall runs
`v2'` → `v1'` → v1 → v2 → `v2'`, sharing the displaced edge
with f0 and the original seam with unchanged f1.*

<details markdown>
<summary>Text diagram</summary>

```
        v3 ───────────── v2 ───────────── v5
        │                │ s                │
        │   TAGGED (f0)  │ e  (untagged f1) │
        │                │ a                │
        │                │ m                │
        v0 ───────────── v1 ───────────── v4
        └──── rail ──────┘
```

</details>

The shared edge `v1–v2` has one tagged face, f0, and one untagged face, f1, so it is
the seam. The other three edges of f0 are on the mesh boundary, and with
`use_boundary` off none of them is a seam. At `v1` the tagged fan is f0 alone. It has
the seam on one side and `v0–v1` on the other. At `v2` it has the seam and `v2–v3`.
A fan of one face that visits the vertex once has only one edge that is not marked, so
the order of the cycles does not matter.

With `use_even_offset` off, `v1` and `v2` move by the same vector, the seam's tangent
times `thickness`. With it on, each slides along its own boundary edge, by its own
factor. With `use_boundary` on, the boundary edges are seams too, and both corners
take the two-seam rule of §5.2.

### 5.7 Interior verts (depth-only motion)

Interior region vertices — vertices of tagged faces all of whose incident
edges are tagged with no mixed radial — are *not* moved during the
in-plane (`thickness`) phase. They stay at their original positions.

They are, however, moved during the depth pass if `depth` is non-zero
(§8). Their direction is the vertex's own normal `v.no` as it stands at
depth-pass time. It is important to be precise here, because the depth
pass treats interior verts differently from boundary (seam-edge) verts:
the pass recomputes a fresh per-vertex shell normal **only for the
endpoints of each `e_new`** (§8 steps 1–3), summing the incident tagged seam
loops' face normals into each endpoint and normalising. An *interior*
tagged vert has no incident seam edge, so it is never visited by that
recompute — it is lifted along whatever `v.no` it carried into the depth
pass, **un-recomputed**. So the natural reading "the interior vert lifts
along the normalised sum of its incident tagged-face normals" describes
the *intent* of the shell-normal direction, but it is **not** what the
surgery does for an interior vert; the literal direction is the incoming
`v.no`. See the step-5 note in §8 and §8.1.1 for why this matters in
practice (an interior vert can come out of the depth pass barely moved,
because its incoming normal may be stale or degenerate).

---

## 6. Phase five — building the wall quads

Once all boundary vertices have been split and displaced, every seam edge
has the configuration:

```
                v1_new ──── e_new ──── v2_new        (tagged side, displaced)
                  │                       │
                  │                       │
                v1_old ──── e_old ──── v2_old        (untagged side, original)
```

At each end the new and old vertices are the same one when both halves of the
seam end in the same fan (§5), and distinct otherwise. Phase five builds a face spanning this rectangle.

### 6.1 Vert ordering

Let the seam loop run from `P` to `Q` along the inset face. The wall's cycle starts on
`e_new`, against the seam loop, and comes back along `e_old`:

```
quad       Q_new  P_new  P_old  Q_old
P splits   Q      P_new  P_old
Q splits   Q_new  P      Q_old
```

An end whose halves share a vertex contributes it once, so the wall is a triangle if one
end is like that. If both are, only two vertices are left and no wall is built. `faces.out`
has nothing for that seam, and its `e_new` and `e_old` stay as two parallel edges between
the same vertices, the inset face on one and the outside faces on the other. §5 gives a
mesh for each case.

The edges of a wall other than `e_new` and `e_old` are its *side edges*. Each joins the two
copies of one end of the seam. They are the only edges a wall creates. Go round the wall's
cycle, starting with the edge from the last vertex to the first, and create each missing
side edge as you reach it. Its stored ends, the first and second endpoint that the edge
keeps, follow the direction of the cycle:

| Wall | Side edges, in the order created | Stored ends, first and second |
|---|---|---|
| quad | at `Q`, then at `P` | `Q_old`, `Q_new`, then `P_new`, `P_old` |
| `P` splits | at `P` | `P_new`, `P_old` |
| `Q` splits | at `Q` | `Q_old`, `Q_new` |

Build the walls one at a time in `SplitEdge` order (§4.2). A new side edge takes the next
slot by the rule in [`../BMESH.md`](../BMESH.md) §3. One that an earlier wall made keeps its
slot and its stored ends, even if this wall runs along it the other way.

A wall takes an existing edge between two of its vertices if there is one and creates it
otherwise. Look the edge up by its two vertices as an unordered pair: which one is the
moved copy for this wall, and which way the wall runs along the edge, do not count.

Two walls therefore share a side edge if they end at the same two copies of a vertex.
There are two ways to do so:

- *In a row.* Both seams have their tagged side in one fan and their untagged side in the
  other, as round the outside of a region. The moved copy is the same one for both walls.
- *Crossed.* The first seam's tagged side is in the fan of the second's untagged side, and
  the reverse. Each copy is the moved one for one wall and the original for the other.

Example of a crossing: the faces are `[0,1,3]`, `[0,3,5]`, `[0,2,3]`, `[0,2,4]`, `[0,4,6]` and
`[0,1,4]`, the first, second, fourth and fifth are selected, and `use_boundary` is off. The
seams are `{0,1}` and `{0,2}`. The edges `{0,3}` and `{0,4}` have two selected faces each, so
they are declined and hold the fans together:

```
   fan X at 0:  [0,1,3] [0,3,5] [0,2,3]     inside {0,1}, outside {0,2}
   fan Y at 0:  [0,2,4] [0,4,6] [0,1,4]     inside {0,2}, outside {0,1}

   wall on {0,1}:  near corner on X, far corner on Y  ┐
                                                      ├─ one side edge X–Y
   wall on {0,2}:  near corner on Y, far corner on X  ┘
```

The result has 10 vertices, 17 edges and 8 faces. A second edge X–Y would make 18 edges and
leave each wall alone on its own, so the §6.3 merge between the two would not run.

Both seams start at vertex 0. If `{0,1}` is stored first, its wall creates the side edge at 1
and then X–Y, with X as the first stored end. The wall on `{0,2}` runs from Y to X. It
creates only the side edge at 2.

More than two walls can stand on one side edge. With an unselected face `[0,4,5]` added,
`{0,5}` is a seam too, in a row with `{0,1}`. All three walls stand on X–Y, and the result
has 11 vertices, 20 edges and 10 faces.

The wall face is created **using the tagged inset face as its attribute
template** — it inherits the inset face's customdata, material, and *face
normal*. The inherited face normal (a verbatim copy of the inset face's
`f.no`, **not** a normal recomputed from the wall's own geometry) is
load-bearing for the depth pass: if `depth != 0`, `shell_factor_at` (§8.2)
later reads the wall's `f.no` while measuring the shell factor at the
seam-corner verts the wall touches. See §8.2.1.1 for why this inherited
normal — rather than a geometric wall normal — is the value that keeps the
depth lift in parity.

### 6.2 Loop customdata on the wall

The wall face has four loops (or three in the triangle case). It is helpful
to name them by which seam edge they sit on:

- the two **near loops** sit on the *new (tagged) edge* `e_new` — the side
  the inset face rides on after the offset;
- the two **far loops** sit on the *old (untagged) edge* `e_old` — the side
  that stayed put (or, for a mesh-boundary seam, the fabricated parallel
  edge).

All of the wall's loops take their customdata from the **tagged inset face**. The
untagged neighbour never contributes. Each loop of a wall quad copies the
inset-face corner at its own end of the seam edge (§6.2.1). A triangular wall differs
(§6.2.2). The two sides differ in when they read it:

- **Near loops** copy the inset face's loops in their *current* state, after the
  phase-four re-interpolation (§7) has rebaked them at the moved positions. The
  current state includes what the merges of earlier walls wrote (§6.3), since each
  wall is filled and merged before the next one is built.
- **Far loops** copy the inset face's loops as they were *before* the offset. With
  `use_interpolate` on, that is the corner's block in the §4.5 snapshot. With it
  off there is no snapshot and no rebake, so the live loop still holds the same
  block and the far loop copies it from there.

**The far fill copies the whole corner.** It is not a blend at weight 1, and the
difference shows most plainly in two kinds of layer
([`../BMESH.md`](../BMESH.md) §10.1.4):

- A 32-bit integer layer holds the source corner's pre-offset value as stored:
  `16777217` stays `16777217`, where a blend at weight 1 gives `16777216`.
- A layer whose type does not interpolate, such as a string or an 8-bit integer,
  holds the source corner's value and not the type's default. §7 never writes such
  a layer, so the near loops hold that same value.

Both points hold with `use_interpolate` on and off, and no other parameter changes
the fill. On a quad wall, the §6.3 merge reads the far loops in its gate and writes
only loops at the corner `v`, which is the moved copy for the wall that makes the run.
Where two seams cross, that is the original copy for the other wall, whose far loop the
merge then writes.

The near fill is a copy too, but of a loop that §7 has already blended. With
`use_interpolate` on, a near loop therefore holds any rounding that blend made.

#### 6.2.1 The source corner of each loop

Let the seam loop run from `P` to `Q` along the inset face. After separation each
split end has a moved copy, on `e_new`, and an original copy, on `e_old`.

`e_new` borders the wall and the inset face and no other face. From a near loop,
step across `e_new` to the inset face and take its loop at the same vertex (the
"[other loop](../BMESH_API.md)" of the near loop on that edge). This gives the two
sources, `src@P` and `src@Q`:

```
                         e_new  (inset side, after offset)
            near@P ●─────────────────────────────● near@Q
                   │                              │
                   │   wall quad (one seam edge)  │
                   │                              │
            far@P  ●─────────────────────────────● far@Q
                         e_old  (rim side, original / fabricated)

       near@P ← src@P, after the rebake      near@Q ← src@Q, after the rebake
       far@P  ← src@P, before the offset     far@Q  ← src@Q, before the offset
```

The two loops at one end share a source. They are the two ends of one side edge
of the wall, so pair them by that edge and not by their place in the wall's cycle:
the cycle runs `near@Q, near@P, far@P, far@Q` (§6.1), and matching the first near
loop with the first far loop swaps the ends.

Find the sources through the radial cycle and not by position. Two inset-face
corners can coincide in space, as at a fan hub. The rule is the same on a grid,
around the inside of an L and on a fan.

#### 6.2.2 A triangular wall

A wall is a triangle when one end of its seam has both halves on one vertex (§6.1).
Below, "`P` splits" means that only the halves at `P`, where the seam loop starts, are on
different vertices, and "`Q` splits" the same for its end. The shared vertex usually stays
in place, but with a third fan it moves (§5).

```
       P splits                          Q splits

        near@P ●                                  ● near@Q
              ╱│                                  │╲
      e_new  ╱ │ side edge             side edge  │ ╲  e_new
            ╱  │                                  │  ╲
    near@Q ●───● far@P                      far@Q ●───● near@P
           e_old                                 e_old

  cycle: near@Q, near@P, far@P         cycle: near@Q, near@P, far@Q
```

**The fill.** `src@P` and `src@Q` are the inset-face corners of §6.2.1. Do these copies in
order:

| Loop | Copies | Value read |
|---|---|---|
| `near@Q` | `src@Q` | current |
| `near@P` | `src@P` | current |
| `near@Q` again | `src@Q` | before the offset |
| the far loop | `src@P` | before the offset |

The far loop copies `src@P` whichever end splits. If `Q` splits, it sits at `Q`'s original
vertex and holds `P`'s value, in every layer. `near@Q` ends with the value from before the
offset. With `use_interpolate` off the two reads of `src@Q` are the same. With it on they
differ where `Q` moved, and where the rebake rounded a value: if the corner at an unmoved
`Q` holds the integer `16777217`, the rebake leaves `16777216` on `src@Q` and `near@Q`
holds `16777217`.

**The merge.** With `use_interpolate` on and a blendable layer present, the wall makes two
runs of the §6.3 merge, as a quad does. Both are at the corner pair's vertex `v = P` (its
moved copy, if `P` splits). For "side edge" in §6.3 read the run's connecting edge, and for
"rim vertex" the end of that edge other than `v`. In the second run that end is `Q`, on the
inset side:

| Run | Connecting edge | Face B | Rim pair (the gate) | Corner pair |
|---|---|---|---|---|
| first, `P` splits | the side edge | the other wall on it | far loop, B's loop at `P`'s original vertex | `near@P`, B's loop at `v` |
| first, `Q` splits | `e_old` | the untagged neighbour | far loop, the neighbour's corner at `Q`'s original vertex | `near@P`, the neighbour's corner at `P` |
| second, either | `e_new` | the inset face | `near@Q`, `src@Q` | `near@P`, `src@P` |

Each run needs its connecting edge to have exactly two faces at that moment, this wall
included. The first run with `P` split is therefore skipped until a second wall stands on
the side edge, and the first run with `Q` split is skipped if the seam had two or more
untagged faces. `e_new` always has two.

Each run is the whole of §6.3 steps 4 to 8, with the early-out and the step-7 walk. The
writes named below are those of steps 6 and 8. The walk can add others.

*First run, `P` splits.* This is the ordinary run of a quad wall at `P`.

*First run, `Q` splits.* The gate compares values from the two ends of the seam: the inset
face's at `P`, from before the offset, and the neighbour's current value at `Q`, which the
merge of an earlier wall may have written. A UV that is continuous
and not constant along the seam keeps it shut. If it passes, `behind_wall` is `src@P`, across
`e_new`, and `behind_B` is reached across the neighbour's other edge at `P`. The
neighbour's corner at `P` and `behind_B` both take `src@P`'s value, although both can be
outside the region. Until then they hold their rebaked values, since §7 runs before any wall
is built, or what the merge of an earlier wall wrote there.

*Second run.* The gate compares `src@Q` before and after the offset and any earlier
merges. It passes where `Q` did not move, and fails as a rule where it did, unless the inset
face's UV hardly changes between the two places. The loops behind are:

- `behind_wall` is across the wall's other edge at `P`. If `P` splits, that is the side
  edge. It leads to the wall already standing there, or, if there is none, back to `near@P`
  itself. If `Q` splits, it is `e_old`, which leads to the neighbour's corner at `P`.
- `behind_B` is across the inset face's edge arriving at `P`.

`behind_wall`'s value goes to `behind_B`, `near@P` and `src@P`. With `P` split and no
other wall there, that writes the inset face's own value onto the next face's corner. With
`Q` split, it writes the untagged neighbour's value onto the inset face, unless the first
run has already given the neighbour the inset face's value. The order of the two runs shows
in that case.

Example, on the first mesh of §5 with its faces stored in the order given there and every
face reversed, so that `P` is 0 and `Q` is 2. Three faces meet on `{0,1}`. The one after the
inset face in the radial cycle is `[3,1,0]`, so `behind_B` of the second run is there.
The inset face `[2,1,0]` has UV `a` at all its corners. Its untagged neighbour `[4,2,0]`
has UV `d` at 0.

- The neighbour has `a` at 2. The first run passes and writes `a` to the corners at 0 of
  `[4,2,0]` and `[4,0,1]`. The second run then copies `a` from the neighbour. The
  inset face keeps `a`, and the corner of `[3,1,0]` at 0 gets it too.
- The neighbour has another value at 2. The first run fails. The second passes and writes
  `d` to `near@P` and to the corners at 0 of the inset face and of `[3,1,0]`.

#### Why "all from the tagged face" still reads as transparent for math layers

The gradient an implementor *sees* on a UV-style layer is real, but it is a
gradient between the inset face's *moved* corner value (near) and its
*original* corner value (far) — not between the tagged and untagged faces.
It happens to coincide with what a tagged↔untagged transparency would
produce **only because** a continuous UV is identical on both sides of the
seam to begin with: the untagged neighbour's seam-corner value equals the
tagged face's *original* seam-corner value, which is exactly what the
snapshot holds. So for a continuous math layer the two framings give the
same numbers, and the existing `inset_interpolate_face_uv_*` cases pass
under either description. The "all from the tagged face, near=moved /
far=original" framing is the one that stays correct when the layer is *not*
a fractional blend.

#### The gradient-vs-uniform branch

The "near = moved, far = original" split only produces *distinct* near and
far values when the §7 rebake actually **moves the value**. For the
continuous float family (UV, color, generic floats; see
[`../BMESH.md`](../BMESH.md) §10.1.4 for the per-layer policy taxonomy) it
generally does: the near corner's weighted sum over the pre-inset polygon's
corners lands strictly between the source values, so near ≠ far and the wall
carries a genuine gradient.

> **Retraction — and the conclusion survives the corrected reason.** An
> earlier revision of this section derived the uniform result below from
> "the integer family, blended by a *nearest / winner-take-one* policy …
> a nearest policy cannot produce an intermediate." That reason is **false**:
> there is no nearest policy in BMesh. The 32-bit integer property layer
> *does* blend — a float-accumulated weighted sum, rounded half away from
> zero (`../BMESH.md` §10.1.4) — and it *can* produce an intermediate value
> when its sources disagree. The result below is unchanged, but it rests on
> a different and narrower fact: **agreement of the sources**, not the
> policy.

The uniform wall follows from an **identity**, and identities hold for the
blending layer types too. When every corner of the donor polygon carries the
**same** value `V` — which is exactly the case for a *per-face-uniform*
layer, whatever its type — the blend is forced to reproduce `V` up to rounding,
because the weights sum to one. (A face with no area is the exception,
[`../BMESH.md`](../BMESH.md) §10.1.2.)

- a float layer: `Σ wᵢ · V = V · Σ wᵢ = V`, to within single-precision rounding;
- a 32-bit integer layer: the same sum, rounded to an integer. That gives `V` for
  small values, but from about two million up, or somewhat lower on a face with
  many corners, the result can be off by one
  ([`../BMESH.md`](../BMESH.md) §10.1.4);
- a boolean layer: `V` is either `false` at every source (so the disjunction
  is `false`) or `true` at every source (so any positive weight makes it
  `true`) — `V` again.

So on a per-face-uniform layer the §7 rebake is a **no-op** up to that rounding:
the moved (live) corner value equals the original (snapshot) corner value. Near
and far then read the **same** value, and the wall comes out **uniform with the
tagged face's value**. A large integer that the rebake moved by one is the
exception: its near loops hold the rounded value and its far loops the original.
What kills the gradient is that there is nothing to interpolate *between*, not
that some policy declines to interpolate. Note the
corollary an implementor should not miss: a 32-bit integer layer that is
*not* per-face-uniform — different values at different corners of the tagged
face — **will** produce a gradient wall, with intermediate rounded values,
exactly as a UV does. The uniformity is a property of the fixture, not of the
type.

Stated as a single rule that predicts both: *every wall loop takes its
inset-face source loop — the one at its own end of the seam edge, located by
the §6.2.1 radial hop — at the relevant snapshot in time: near loops the
post-move (rebaked) value, far loops the pre-move (snapshot) value. When the
layer's values vary across the donor's corners the two snapshots differ and the
wall is a near→far gradient; when they agree (the per-face-uniform case) the two
snapshots are identical up to that rounding and the wall is uniform with the
tagged value.*

#### Worked example — a per-face-uniform integer layer

Take a single `Int32` loop layer — interpolable (it blends and rounds,
[`../BMESH.md`](../BMESH.md) §10.1.4) but not a *math* layer in §6.3's sense —
where the tagged face's four loops all hold `10` and the untagged neighbour
holds `0`. Tracing one wall:

Using the §6 wall-corner names (`v1_new`/`v2_new` on the tagged edge,
`v1_old`/`v2_old` on the old edge), with `A` the tagged face's corner at the `v1`
end and `B` its corner at the `v2` end. `e_new` is on the *bottom* row here,
opposite to its place in §6.2.1's diagram:

```
   wall corner                                                wall corner
   v1_old ●──────────────────── e_old ────────────────────────● v2_old
          │  far = 10    ◄── far loops: snapshot ──► far = 10 │
          │  (snapshot of A)                  (snapshot of B) │
          │                                                   │
          │                    wall quad                      │
          │                                                   │
          │  (rebaked A)                          (rebaked B) │
          │  near = 10   ◄── near loops: live ─────► near = 10│
   v1_new ●──────────────────── e_new ────────────────────────● v2_new
```

At each end the near and far loops read the same corner, the near loop after the
rebake and the far loop before the offset. Every corner of the tagged face holds
`10`, so every wall loop does too. The untagged `0` never reaches the wall.

A transparency rule that copied the far loops from the *untagged* face
would instead give `[0, 0, 10, 10]` — a gradient that is **wrong** here, and
notice *why* it is wrong: not because integers "cannot hold an intermediate"
(a 32-bit integer layer blends and rounds like any other, and would happily
produce a `5`), but because the untagged neighbour's `0` is **not a source of
this wall at all**. The wall reads only the tagged face's corners, and those
all hold `10`. This is the divergence the gradient-vs-uniform branch exists to
prevent, and it would be equally wrong on a UV layer that happened to be
discontinuous across the seam.

### 6.3 Loop customdata merge at corners (`use_interpolate`)

A subtle case arises when two wall faces meet at a shared corner and the
faces on either side of the seam carry per-corner attributes with their own
math (UVs are the canonical example). The two wall faces, each having taken
its near-loop value from its own re-interpolated inset-face corner (§6.2),
may produce *diverged* values at the shared corner — the two inset faces
rebaked that shared corner independently in §7, so two slightly different
UV coordinates can land at what used to be one vertex.

The merge is gated on the mesh having a **math layer** — and "math layer" here
is a *different* predicate from "layer whose type defines an interpolation"
([`../BMESH.md`](../BMESH.md) §10.1.4). A math layer is one whose type supports
the *arithmetic* the merge itself needs — pairwise add and scalar multiply, so
two corner values can be averaged. UVs and colours qualify;
the integer and boolean layers do **not**, even though they *are* interpolable
by the resample of §7. So the merge simply never runs on them.

**This is the same predicate [`BEVEL.md`](BEVEL.md) §6.6.1.4.0(a) calls
*blendable*, and it is normatively specified there** — as a closed list of four
layer *types*, decided by type alone and not by the layer's name, role, or
contents. Read that list rather than the two-operation phrasing above, which is a
loose gloss: taken literally it would admit a scalar float or 3-component float
vector loop layer, and neither gate does. Do not build two predicates; there is
one class, named twice.

That gate is well matched to the need. The divergence the merge repairs arises
between two *fractionally rebaked* values, and on a per-face-uniform layer of
any type there is nothing to diverge: both inset faces rebake the shared corner
to the same value (§6.2's identity argument). Running an averaging merge on such
a layer would at best be a no-op and at worst *force* one corner's value onto
the other and clobber it.

The merge step (only run if `use_interpolate` and any loop layer is marked
as having math) addresses this. Each wall makes two runs of it, right after its own
loops are filled and before the next wall is built. Walls are built in `SplitEdge` order
(§4.2). In the wall's cycle (§6.1) the first run is on the edge from `near@P` to the loop
after it, and the second on the edge from the cycle's fourth loop to its first. On a quad
these are the two side edges, at `P` and then at `Q`. §6.2.2 gives the triangle.

This guide labels a quad's edge `side_edge`. It runs from a **rim (outer) vertex** down to
a **moved inset boundary corner** `v`, and is neither the inset-side edge `e_new` nor the
rim-side edge `e_old`. (§6.3.1.1 uses the same label when it resolves *which* side edge
keys the hub run.) A run fires only if its edge has exactly two faces at that moment.
Of two walls that share a side edge, the one built first finds one face there and does
nothing, and the one built second makes the run. A third wall on the same edge finds three
faces and does nothing, but the second wall's run has already been made. A pass over the
finished walls gives other results: it finds three faces on such an edge and skips it, and it
sees values that later walls would have written.

Call the wall that makes the run **wall A** and the **face across the side
edge** (the side edge's radial-other face) **face B**. Three facts about face B:

- Wall A and face B share the side edge and therefore both its endpoints, the rim
  vertex and the corner `v`. Each run operates at `v`.
- Only walls stand on a side edge, so face B of a run on a side edge is another wall. A
  triangular wall also runs on `e_new`, where face B is the inset face, and on `e_old`,
  where it is the untagged neighbour (§6.2.2).
- At a moved fan hub between two quad walls, the run is on the side edge to the original
  (un-inset) centre. Face B is the other arc-end wall, and the behind pair is on the two
  arc-end inset faces. §6.3.1.1 derives this. An implementation that runs on `e_new` there
  computes the wrong behind pair.

The run uses three loop pairs, six loops, at two different vertices. The gate's
pair is at the rim, not at `v`:

```
                             rim vertex
                                 ●
                        rim_wall │ rim_B
                                 │
               wall A            │ side edge          face B
                                 │
                     corner_wall │ corner_B
       ──────────────────────────●──────────────────────────
         A's other edge at v     v     B's other edge at v
                     behind_wall   behind_B
                          (inset faces)
```

A loop's place in a pair says which face and which vertex it is at, not which way the
face runs along the side edge. In a consistently wound pair only one of the two faces has a
loop at `v` that starts the side edge. The other runs down it from the rim, so its loop
on the side edge is its rim loop, and its corner at `v` is the next one. §6.3.1.1 has
an example with two walls.

The three loop pairs, by anchor and host face:

1. **Rim pair (the gate loops) — at the RIM vertex.** `rim_wall` is wall
   A's loop anchored at the rim (outer/untagged) vertex; `rim_B` is face
   B's loop at the *same* rim vertex. **They are not at `v`** — they are at
   the opposite end of the side edge. `rim_wall` carries the snapshot UV the
   wall inherited from its inset face's original corner (§6.2). This is the
   most common place an implementation goes wrong: resolving the gate loops
   to the moved corner `v` (or to the wall↔inset loops at `v`) instead of to
   the rim vertex makes the gate compare the wrong values, and it then reads
   as permanently unequal (or permanently equal) on every fixture, so the
   merge silently never fires (or always fires). The defining relation is
   that `rim_wall` and `rim_B` are both anchored at the rim vertex, with
   `rim_wall` on the same face as `corner_wall` (wall A) and `rim_B` on the
   same face as `corner_B` (face B).

2. **Corner pair — at the moved corner `v`.** `corner_wall` is wall A's corner
   at `v`, and `corner_B` is face B's corner at `v`. In a consistently wound
   pair only one of them starts the side edge. The other face reaches `v` at
   the end of the side edge, so its corner there starts its other edge at `v`.
   Find each by its face and vertex, not by asking for the face's loop on the
   side edge. Each corner loop is on the same face as its rim partner
   (`corner_wall`/`rim_wall` on wall A, `corner_B`/`rim_B` on face B).

3. **Behind pair — at the moved corner `v`, one face further in.** From each
   corner loop, cross that loop's face's **other** edge at `v` — the edge at
   `v` that is *not* the side edge (wall A's other edge at `v` for the wall
   side, face B's other edge at `v` for the B side) — to the loop on the
   face across it, anchored at the same `v`. Call these `behind_wall` and
   `behind_B`. They share the corner `v` by construction.

   The step starts on the corner loop and not on a loop of an inset face. For a
   quad wall A it crosses `e_new` and lands on the inset face. These rules
   settle the other cases:

   - **Which edge.** If wall A runs from `v` to the rim, as in its first run, A's other
     edge is the one arriving at `corner_wall` and B's is the one leaving `corner_B`. If A
     runs from the rim to `v`, as in its second run, A's is the one leaving and B's the one
     arriving. For B this supposes that it runs along the side edge the opposite way.
     If B is wound the same way as A, the edge picked for B is the side edge itself, and
     crossing it gives `behind_B = corner_wall`. Do not correct this: B's true other
     edge gives a different result.
   - **Crossing.** Take the face's own loop on that edge, step to the next loop in the
     radial cycle, and take that face's loop at `v`. With three or more faces on the edge
     this is the next one in radial order. A wall's loop joins the cycle last
     ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)), and walls not built yet are not in it. With
     one face, the step returns to the loop it started from, which is then the
     behind loop. The run goes on.

**Where the walls' seams cross** (§6.1), the same rules pick other loops than on two walls in
a row. The corner `v` is the moved copy for wall A but the original one for wall B, and at the
rim it is the other way round. The table is for walls that run along the side edge in opposite
directions:

| Loop | On two walls in a row | Where the seams cross |
|---|---|---|
| `rim_wall` | A's far corner | A's far corner |
| `rim_B` | B's far corner | B's near corner |
| `corner_wall` | A's near corner | A's near corner |
| `corner_B` | B's near corner | B's far corner |
| `behind_wall` | A's inset face, across A's `e_new` | the same |
| `behind_B` | B's inset face, across B's `e_new` | the untagged face behind B, across B's `e_old`: the next in radial order after B's own loop |

The gate reads B's near corner as it stands: it has the resampled value of B's inset face,
unless an earlier merge has changed it. So the gate compares a value from before the resample,
that of A's inset face, with one from after it. If it passes, `corner_B` and the untagged
face's corner at `v` take the value that A's inset face has now. Steps 4 to 8 below apply as
usual.

In the example of §6.1, the wall on `{0,1}` is built first, so wall A is the one on `{0,2}` and
`v` is copy Y. The run writes the value of `[0,2,4]` at 0 to the corner of `[0,1,4]` there. The
two faces do not pass the step 7 adjacency test, so the walk runs too. It writes the same value
to the corner of `[0,4,6]` if that matches a comparison value. Two
variants write nothing to `[0,1,4]`:

- With `[0,4,5]` added at the end, the wall on `{0,5}` is built second and makes the run with
  the wall on `{0,1}`, as two walls in a row. The wall on `{0,2}` then finds three faces on the
  edge and does nothing.
- With `[0,2,4]` wound the other way, the two walls run along the side edge in the same
  direction. By the rule above `behind_B` is `corner_wall`. The run still writes to
  `corner_B`, the far corner of the wall on `{0,1}`.

Then the algorithm, in execution order:

4. **Same-behind-face early-out.** Before doing anything else, test whether
   `behind_wall` and `behind_B` lie on the **same face**. If they do, the
   corner has no further divergence to reconcile and the whole run
   **returns immediately, before touching anything** (this is the common
   low-valence corner — a single inset face fills the wedge between the two
   walls). This test is the **very first thing the merge does**: it
   short-circuits the gate, the step-6 collapse, and the propagation walk all at
   once. Only runs whose behind pair lands on two distinct
   faces proceed to step 5.
5. **Gate.** Checks that the **rim pair had equal values** — i.e. that
   wall A's and face B's *rim-vertex* loops agree. Because the wall's rim
   loop carries the snapshot of its inset face's original seam-corner value,
   the two agree when the original mesh carried a **continuous** UV
   across that rim corner, and differ when the user had placed a deliberate
   UV seam there. If they differ, the merge is **skipped entirely for that
   layer** (the gate is evaluated per blendable layer against that layer's own
   rim pair — see §6.3.0(c)), preserving the user's seam. (This is why a
   fixture with a *continuous* UV
   exercises the merge-fires path and a fixture with a per-face-constant or
   island-boundary UV at the rim exercises the merge-skips path — see
   §6.3.2.) Where the seams cross, `rim_B` holds a resampled value, so a
   continuous UV passes only if the resample left that value within the
   tolerance. The gate is reached only after the step-4 early-out has let the
   run through.

   > **The equality test is fuzzy, not bit-exact — and this is load-bearing.**
   > Every value comparison the merge performs — the gate here, *and* the
   > value-match in the step-7 propagation walk — uses the layer's own
   > equality predicate, which for a float-vector layer (UV is the canonical
   > case) is a **squared-distance-within-tolerance** test, not a bitwise
   > compare. For a two-component float layer the tolerance is a squared
   > distance below `1e-5` (so two UVs within roughly `3.2e-3` units of each
   > other count as equal). An implementation that compares the raw bytes of
   > the customdata block (a byte-for-byte "fingerprint") instead of this
   > tolerant predicate will get the gate and the propagation guard *subtly*
   > wrong: float resamples that the operator treats as "the same value"
   > differ in their low bits, so a byte-compare gate flips to "skip" (or the
   > propagation guard fails to match) on corners that should reconcile. Use
   > the per-layer tolerant equality for **all** of the merge's comparisons.
6. **Collapse the behind pair to `behind_wall`'s value.** This step is where
   an earlier draft of this guide was wrong, and the correction is
   load-bearing — see the resolved note in §6.3.1.1. The merge *looks* like
   it midpoints the behind pair, but the two writes it actually performs
   leave no midpoint behind:

   1. a tolerant **mix** that blends `behind_B`'s value toward
      `behind_wall`'s by half, writing the midpoint **into `behind_B`**
      (`behind_wall` is the *source* of the mix and is left untouched);
      then
   2. a plain **copy** of `behind_wall` **onto `behind_B`**, which
      immediately **overwrites the midpoint just written in (1)**.

   Both writes are **per blendable layer**, not whole-customdata-block
   operations: read "copy" here as "copy this layer's value", and read the
   whole of steps 6–8 as the body of a loop over the blendable layers. A
   literal block copy of `behind_wall` onto `behind_B` would drag the
   non-blendable layers along with it and diverge — §6.3.0(a) states the
   write scope normatively.

   The net effect is that **the midpoint is dead — computed, then clobbered
   the very next line.** After step 6 both behind loops carry, **in each
   blendable layer**, **`behind_wall`'s original §7 value** for that layer — a
   *single* behind-face value, not an average of the two. Non-blendable layers
   at `behind_B` are untouched and keep their own §7 values.
   `behind_wall` here is the loop reached across
   wall A's other edge at `v` (step 3), i.e. the **A-side** behind loop of *this*
   run.
   The reconciled value the run then propagates (`data_src`) is this
   single `behind_wall` value. Then it copies that value onto the corner pair
   `corner_wall` and `corner_B` (step 8) so the corner loops at `v` agree
   with the now-equal behind corners.

   An implementation that literally averages the two behind values diverges:
   on a UV where the two arc-end behind loops carry *unequal* values (the A/B
   fixture's antisymmetric `[x·y + x, …]` UV is exactly this), the true
   surviving value is one arc end's value (`±0.14142` on the 4-of-8 fixture),
   while a midpoint collapses to their average (`0`) — a value BMesh never
   writes. Collapse to `behind_wall`'s value; do **not** midpoint.
7. **Propagates around the corner (the further-loops step).** Whether
   propagation runs is decided by a single topological test on the two
   behind-loops (the *behind* pair, the inset-face loops at `v` located in
   step 3 — not the corner/wall pair). The two behind loops are already known
   to be on **distinct** faces (else step 4 would have returned), so
   the remaining choice is:

   - If the two behind (inset) faces are **edge-adjacent at `v`** (they
     share an inset-face edge through `v`), the value written in step 6
     already covers every loop at the corner — the **simple case**, no
     propagation needed. The test is on one edge each: with wall A running from
     `v` to the rim, the edge leaving `behind_B` is the edge arriving at
     `behind_wall`; otherwise the edge leaving `behind_wall` is the one arriving at
     `behind_B`.
   - Else — the two behind (inset) faces are **distinct and not
     edge-adjacent**, meaning **at least one further tagged face sits
     between them** in the fan of faces around `v` — the algorithm walks
     **every loop incident to `v`** and, for each loop that (a) belongs to a
     **tagged-region** face or a wall already built, whichever seam that wall
     stands on, and (b) is **not** one of the four
     already-handled loops (`corner_wall`, `corner_B`, `behind_wall`,
     `behind_B`), overwrites its value with the reconciled value
     (`behind_wall`'s value from step 6, *not* a midpoint) **only if**
     its current value is **tolerant-equal** (the fuzzy predicate of the
     step-5 note, *not* a byte-compare) to one of the **two comparison
     values** carried by this run — `corner_wall`'s or `corner_B`'s
     value as they stand at the moment the walk begins (the reconciled value
     copied onto matching loops is `behind_wall`'s value from step 6). These
     two comparison values are the **corner-pair** values at `v`, read while
     they still hold the value they carried *into* this run: the merge
     writes the
     reconciled value onto the corner pair only *after* this walk completes
     (step 8 below), so reading the corner-pair values during the walk
     naturally sees their incoming values. An implementation that re-orders
     the writes — copying the reconciled value onto `corner_wall`/`corner_B`
     *before* the walk — must instead cache the two comparison values up
     front, or it will compare against the reconciled value and poison the
     value-match so it either matches nothing or matches everything. The value-match guard
     is what stops the propagation from clobbering an unrelated UV island
     that happens to share the corner vertex — but it is a *tolerant* guard:
     a loop within the layer's epsilon of a comparison value is collapsed, a
     loop further away is left at its rebaked value.

8. **Seed the corner pair.** As its final act the run copies the
   reconciled value of step 6 (`behind_wall`'s value — *not* a midpoint) onto
   **both** corner loops `corner_wall` and `corner_B`. This keeps the two
   corner loops at `v` agreeing with the reconciled behind corners. It is a
   *local* write to the two corner-pair loops of **this** run — it does
   **not** ripple out to collapse the whole hub fan (see the empirical note
   below).

#### 6.3.0 The scope of the merge's writes — per layer, blendable set only

Steps 5–8 above are written in the singular ("its value", "the reconciled
value") as if a loop carried one value. It does not: a loop carries one value
*per loop layer*, and the merge's scope over those layers is the part an
implementation most easily gets wrong, because getting the **reads** right
(§6.6.1.4.0(a)'s blendable set) does not by itself get the **writes** right.
The rule, stated normatively:

**(a) Every write is confined to the blendable set.** Each of the merge's
writes — the step-6 mix, the step-6 copy that clobbers it, the step-7
propagation copy, and both step-8 corner-pair copies — touches **only** the
storage of a blendable layer ([`BEVEL.md`](BEVEL.md) §6.6.1.4.0(a)'s closed
four-type list). Every non-blendable loop layer is left **exactly** at the
value it carried **into** the merge, at every loop the merge touches —
including the two corner loops, the two behind loops, and every loop the
step-7 walk visits. For an inset-face loop that incoming value is what phase
four (§7) rebaked into it; for a **wall**-side loop (`corner_wall`, and
`corner_B` when B is a wall) §7 never wrote there at all — the value is the
one §6.2 copied in, for a near loop from the inset face's post-§7 loop. A `corner_B` where
seams cross is a far loop, and holds the pre-offset value. Either way the merge
leaves it untouched. So a merged corner is a *mixture*: its UV (or colour)
carries the reconciled value, while its scalar-float, 3-vector, integer and
boolean layers still carry whatever the independent per-face resample of §7
produced (or, on a wall loop, whatever §6.2 copied in) — including the
tiny inter-face disagreements that resample leaves in them. The merge does not repair those and must not overwrite them.

> **This is the trap.** §6.6.1.4.0(a) is phrased in [`BEVEL.md`](BEVEL.md) as a
> *read* scope, because in bevel's condition (2) reading is all that happens.
> Here the same set bounds the writes as well. An implementation that respects
> the set when deciding *whether* to merge but then performs the merge with a
> whole-customdata-block copy (copying every layer's bytes from source loop to
> destination loop in one call) satisfies the read rule and still diverges: it
> silently propagates the source loop's non-blendable values across the corner,
> clobbering values the gate had just correctly refused to even look at. Write
> **layer by layer**, over the blendable layers only; do not reach for a
> block-copy primitive anywhere in steps 6, 7 or 8.

**(b) There are no per-step differences.** Steps 6, 7 and 8 all obey (a)
identically. There is no step that is broader than the others, and in
particular the step-8 corner seeding is not a whole-block copy even though it
is described as "copies the reconciled value onto both corner loops".

**(c) The whole merge is per-layer, and layers are independent.** Read steps
5–8 as the *body of a loop over the blendable loop layers*, not as one pass
that decides once and then writes many layers. Each blendable layer runs its
own step-5 gate against **its own** rim-pair values, and merges (or is skipped)
on that verdict alone. Consequences worth stating explicitly:

- With two blendable layers present, a rim-pair disagreement in the *first*
  does **not** veto the merge of the *second*. The step-5 gate is **not** a
  conjunction across layers. An implementation whose gate is "all blendable
  layers agree" is wrong in the direction of under-merging; one whose gate is
  "any blendable layer agrees" is wrong in the direction of over-merging.
- The step-7 propagation walk's value-match guard is likewise per-layer
  *(inferred from the same loop structure, not measured — see **Confidence**
  below)*: a loop may match the comparison values in the UV layer (and so be
  overwritten there) while failing to match in a colour layer (and so keep its rebaked
  colour). The walk is not a per-loop all-or-nothing decision.
- The *topology* the merge computes, by contrast, is layer-independent and
  computed once: the three loop pairs (§6.3's steps 1–3), the step-4
  same-behind-face early-out, and step 7's edge-adjacency test are all pure
  topology and are shared by every layer's pass. Only the gate, the
  comparisons, and the writes are per-layer.

**(d) The operator-level precondition is a disjunction, not a conjunction.**
Whether the merge runs *at all* for a given inset is decided once, before any
of this: it runs if `use_interpolate` is set **and at least one** loop layer is
blendable. That coarse test only avoids paying for a merge that could not
possibly write anything; it does not license writing to any layer that (a)
excludes.

**(e) Byte-width colour is a full member of the set, and its storage width is
not a licence to treat it differently.** The blendable list of
[`BEVEL.md`](BEVEL.md) §6.6.1.4.0(a) admits colour twice: once at four-float
precision and once at four-**byte** precision (a single four-byte slot, one
unsigned lane per channel, not four floats). Both are read by the step-5 gate,
both are written by steps 6–8, and neither is privileged over the other. Two
consequences an implementation has to get right:

- **Membership is keyed on the layer type, exactly as for every other row.**
  [`BEVEL.md`](BEVEL.md) §6.6.1.4.0(a) is normative and admits no exception
  here: membership is a property of the *type*, never of the layer's name,
  role, or run-time contents. Byte RGBA is **one closed-list type row**, and a
  role annotation on such a layer neither adds nor removes membership — a bare
  byte-RGBA layer and a colour-roled one are the same row and both merge. The
  contrast worth drawing is therefore against a *different byte-carrying type*,
  not against a role: the 8-bit integer layer of that table's non-blendable
  half is off the list because it is a **different type**, in the same way the
  original-space 2-float auxiliary is a different type from the UV 2-float
  layer despite the identical storage shape (§6.6.1.4.0(a), the float2-gate
  disambiguation). Do not compute membership from the crate's own interpolation
  policy. A port whose byte-vector type defaults to "do not interpolate" must
  *not* conclude that such a layer is off the merge list; that default is a
  fact about the port's blending machinery, whereas byte colour's membership is
  settled by its being a row of the closed list. (One may add that the
  reference's byte-colour type carries a full arithmetic vocabulary — equality,
  accumulate, scale, min/max seed and extend — at the type level, but
  [`BEVEL.md`](BEVEL.md) §6.6.1.4.0(a) is explicit that this vocabulary story is
  "an explanatory aside, not the rule", and warns to "implement the list, not
  the story". The operative authority for byte colour's membership is the
  closed list itself; the vocabulary is a mnemonic for why the list has the
  boundary it has, and a port whose types supply a different vocabulary will
  derive the wrong set from it.) See the note on rebake-versus-gate below for
  where a port's interpolation policy legitimately *does* bite.
- **Its step-5 threshold is the colour threshold, applied on the raw lane
  scale**, and on that scale it is vacuous. This is stated normatively, with
  the worked comparison, in [`BEVEL.md`](BEVEL.md) §6.6.1.4.0(b), which is the
  primary statement; read it there. The one inset-specific consequence: because
  the threshold cannot admit any band, byte colour merges at step 5 exactly
  when its rim pair is bit-identical and declines otherwise — so byte colour
  can never produce the *partial* merge that float colour's real tolerance band
  produces, and a fixture in the shape of the float-RGBA band arms has no byte
  analogue. An implementation that normalises byte lanes to `0..=1` before
  comparing would silently acquire a **wide** tolerance the reference does not
  have: the same `1e-3` constant then admits roughly **8 lane steps** of
  disagreement in a single component, or about 4 in each of the four at once
  (the test being whole-vector) — see [`BEVEL.md`](BEVEL.md) §6.6.1.4.0(b),
  which works the arithmetic. That band is multi-unit and therefore perfectly
  byte-expressible, which is what makes the divergence *measurable*; see the
  Confidence note below.

> **Membership gate versus re-bake: two mechanisms, do not conflate.** §6.3.0's
> blendable gate decides *which layers the merge may read and write*, and is
> type-keyed as above. Phase four's per-face re-bake (§7) is a different
> mechanism: it *interpolates* values, and so depends on the layer type having
> an interpolation rule at all. In the reference both come off the same type
> descriptor, so the distinction is invisible. In a port whose value types are
> more generic than the reference's layer types — where a four-byte vector is a
> storage shape that colour is only one use of — they come apart: the port's
> generic four-byte vector may carry no interpolation policy of its own ("leave
> untouched") even though the reference layer type it stands for, byte RGBA, is
> a blendable row. There the port needs some per-layer marker (a colour role,
> say) to recover the reference's type-level interpolation, and that marker
> belongs to the §7 re-bake path **only**.
>
> **The distinction that makes this consistent with the type-keyed rule.** A
> per-layer marker used to *recover which reference layer type a port layer
> stands for* is not role-dependent membership; it is type identification by
> another name, and it is unavoidable in any port whose storage types are
> coarser than the reference's layer types. Role-dependent membership is the
> different thing §6.6.1.4.0(a) forbids: letting the role change the answer
> **once the type is fixed**, so that two layers of the same reference type
> land on opposite sides of the gate. Identify the type by whatever means the
> port has; then consult only the type.
>
> **And a port-level choice, labelled as such.** Once a port has fixed how its
> generic four-byte vector maps onto reference layer types, membership follows.
> loopmesh makes that mapping total — *every* `Vec4U8` loop layer stands for
> byte RGBA and is therefore blendable, roled or not. That is a defensible
> choice (byte RGBA is the reference's only four-`u8`-lane loop layer type, so
> nothing else competes for the shape), but it is a **choice about the port's
> type mapping**, not something the reference dictates; a port that later grew
> a second four-byte-vector meaning would have to revisit it. What the
> reference *does* dictate is the part after the mapping: consulting the colour
> role in the §6.3.0 gate — to make a roled byte layer merge and a bare one not
> — reintroduces exactly the role-dependent membership §6.6.1.4.0(a) forbids.

**Confidence.** (a), (b) and (d) are pinned by **running cross-backend
assertions**, on three topologies. Two A/B arms decorate the L-shape merge
fixture with a second, **non**-blendable loop layer — one scalar float, one
`i32` — alongside the blendable 2-float layer that drives the merge
(`inset_interpolate_corner_merge_scalar_float_layer_does_not_veto_l_shape` and
`..._int32_layer_does_not_veto_l_shape`), and both backends agree in leaving
the non-blendable layer at its §7 value at the merged corner while writing the
blendable one. Both arms once surfaced the loopmesh write-scope divergence that
(a) describes and were `#[ignore]`d for it; that fix has landed and both arms
now run un-ignored and pass. They cover the concave corner of the L-shape
selection — steps 6 and 8 — and are joined by three `disk_fan(8)` arms that
reach corners of higher valence and, for the first time, the **step-7
propagation** write:
`inset_interpolate_corner_merge_step7_write_scope_disk_fan_5_of_8`,
`..._6_of_8`, and
`inset_interpolate_corner_merge_step8_write_scope_disk_fan_4_of_8`.
(c)'s first bullet — the non-conjunctive gate — is likewise a cross-backend
arm, `inset_interpolate_corner_merge_gate_is_per_layer_not_conjunctive_l_shape`:
two blendable 2-float layers on one mesh, one gate pair agreeing within
threshold and one disagreeing grossly, and both backends merge the first while
declining the second in the same operator call.

(e) is measured only in part, and the two halves need separating carefully.
What **is** pinned cross-backend is byte colour's *survival and round-trip*:
`inset_interpolate_byte_rgba_loop_layer_round_trips_l_shape` decorates the same
L-shape merge fixture with a byte-colour loop layer and requires both backends
to produce identical lanes at every surviving corner after a `use_interpolate`
inset, compared exactly on the raw `0..=255` scale so a one-unit rounding
disagreement fails it, with non-vacuity guards against the layer being absent
or flattened on either side. That establishes byte colour is carried through
§7's re-bake and §6.3.0's per-layer merge at all — the prior question.

What that arm does **not** measure is (e)'s **membership** claim. It seeds a
single colour-roled byte layer and never contrasts it against a bare byte-RGBA
layer, so it is equally consistent with the type-keyed rule and with a
role-dependent one; it discriminates the membership claim in neither direction.
The membership contrast is pinned **in-crate only**, by loopmesh's
`merge_gate_byte_rgba_membership_is_role_independent`, which asserts a bare and
a colour-roled byte-RGBA layer open the gate alike while their interpolation
policies differ. A cross-backend arm for it would need a backend pair that can
express a *non-colour* byte-carrying layer type on both sides; that is the
natural follow-up.

(e)'s **threshold** claim — that the comparison happens on the raw `0..=255`
lane scale, which makes `1e-3` vacuous there — **is** measured cross-backend,
and it is worth being precise about what can and cannot be pinned, because an
earlier version of this section over-claimed the impossibility.

What cannot be built is a fixture *of the float-RGBA band arms' shape*: those
straddle a tolerance band from below and above, and a byte layer cannot express
the sub-unit disagreement the lower side would need. That is a genuine
inexpressibility, but it is narrow — and it is **not** the claim under test.
The claim is about the *scale*, and the two candidate readings disagree over a
wide, multi-unit, perfectly byte-expressible band: had the lanes been
normalised to `0..=1` first, the same `1e-3` would admit ≈8 steps in one
component. So any disagreement of 1–8 lane steps **merges under the wrong
reading and declines under the reference's**, and that is directly fixturable.

Two arms pin the **declining** side of it, both on the same L-shape merge
fixture with the carrier field mapped onto the byte lane scale:
`inset_interpolate_corner_merge_byte_rgba_three_lane_steps_decline_l_shape`
(three steps: `9.0` raw, versus `1.38e-4` normalised) and
`..._byte_rgba_one_lane_step_declines_l_shape` (one step: `1.0` raw, versus
`1.5e-5` normalised — the sharpest form, since it shows the tolerance is not
merely narrow but vacuous). Both backends decline in both arms, and the
verdict is asserted on each backend independently.

Reading the verdict needed a different probe from the float arms. Those key on
the §7-rebaked value `0.551` surviving at the concave corner, which byte
quantisation makes unreliable — distinct corners collide onto one lane value.
The byte arms instead read the merge **structurally, at the loops the merge
actually writes**: the two **moved inset corners** flanking the concave corner —
the `v` of §6.3, canonical `(0.15, 1.0)` and `(0.85, 0.85)`, off-grid by
construction since the fixture's original vertices sit at integer coordinates.
The probe counts the distinct carrier values across *every* loop incident to
each of those corners: one when the merge's writes (steps 6–8) drive them
together, more than one when it declines. Note the anchoring carefully — the
step-5 **gate** loops are the rim pair at the far, untagged rim vertex, and the
merge never writes them (§6.3, the layout block); the probe deliberately reads
the other end of the side edge. That read is layer-kind agnostic, which is what
lets two float-RGBA control arms —
`..._concave_corner_read_reports_a_fired_merge_l_shape` and
`..._reports_a_declined_merge_l_shape` — establish that it reports *both*
verdicts on this fixture family. Without them, "byte colour declines" would be
consistent with a probe that never reports a merge at all.

One caveat on the probe, worth recording because it bounds what a "declined"
reading proves: the decline branch also reports "declined" if any *unrelated*
loop at those corners happens to keep a distinct value, so it is not by itself
evidence that the gate closed. Its non-vacuity rests on the float "fired"
control sharing the same carrier field and the same fixture, which establishes
that a single-value outcome is reachable at those corners at all.

**Only the declining direction is measured for byte colour.** That is the
direction where the two readings of the scale differ, and the one- and
three-lane-step arms pin it. Byte colour's **firing** direction — that a
bit-identical rim pair actually opens the gate *and* that steps 6–8's writes at
`v` are then observable — is **unmeasured with the present carrier**, and no arm
in the suite asserts it.

The reason is a property of the carrier field, not of the claim. Every merge-gate
fixture carries the same scalar field `s = 0.5 + 0.02x + 0.04y` plus a
per-face `offset` applied to one tagged face, mapped onto the byte lane scale as
`20 + 20x + 40y (+ offset)`. The `offset` is the *only* discontinuity in the
field, and it is simultaneously (i) the disagreement the step-5 gate reads at the
rim pair and (ii) the only thing that could make the loops at `v` differ from
each other. Zeroing it to obtain a bit-identical gate pair therefore also makes
the field **globally affine with no discontinuity anywhere** — and §7's per-face
re-bake reproduces an affine field exactly on both backends, at both probed
corners onto exact integer lanes (`63` and `71`), so quantisation cannot split
them either. Every loop at those corners already carries one value *before*
steps 6–8 write anything, and the moved-corner probe reports "fired"
unconditionally: it would report the same had the merge declined, or had the
merge been deleted from the implementation outright. An arm built that way
asserts nothing.

Note that this is a limitation of *this fixture family*, not an
inexpressibility: the argument that the firing direction cannot be fixtured at
all was made in an earlier version of this section and was wrong, for the reason
given above — the gate loops and the written loops are different loops, so a
bit-identical rim pair does not by itself force the written loops to agree. A
real firing arm needs a carrier whose discontinuity sits **where the merge
writes** (`behind_B`, the step-7 walk targets at `v`, `corner_wall`/`corner_B`)
while the step-5 rim pair remains bit-identical at the far untagged rim vertex
the gate reads. The present affine carrier collapses those two conditions into
one; separating them requires a carrier that is not a function of position
alone. That fixture is the natural follow-up (tracked in
`bmesh-parity/FOLLOWUPS.md`); until it lands, treat byte colour's firing
direction as normative-only, inherited from
[`BEVEL.md`](BEVEL.md) §6.6.1.4.0(b)'s statement of the predicate rather than
established by measurement.

> **A seeding trap for anyone adding arms here.** Seed a non-blendable
> scalar-float layer at *small, exactly-representable* magnitudes —
> `0.125·k` — not at magnitude ~100. §7's independent per-face resample
> leaves inter-face disagreements of order 1e-5 absolute in these layers
> (anticipated by (a) above); at a large seed magnitude that noise straddles
> the canonical form's quantisation step and the two backends land on
> different quantised buckets, producing a spurious one-unit difference that
> looks like a write-scope bug and is not.



The one part of (c) **not** measured is its second bullet — the step-7
propagation walk's value-match being per-layer as well. That follows from the
same per-layer loop structure and is stated normatively here, but no fixture
yet drives one loop to match a comparison value in one blendable layer and miss
in another. Noted rather than guessed.

> **What the merge actually does at a fan hub — and what it does *not*.**
> An earlier version of this section claimed the per-run merge
> compounds across runs into a "cascade" that forces **every** tagged
> loop at a moved hub to one merged value. **That claim is false**, verified
> against BMesh on the `disk_fan(8)` family (4-, 5-, and 6-of-8 tagged
> arcs). What BMesh actually produces at a moved hub ringed by a tagged
> triangle fan:
>
> - The two **arc-end** inset faces' hub loops are the *behind pair* of the
>   hub run. They are **not** midpointed: as step 6 (corrected)
>   spells out, the per-run merge collapses the behind pair to a
>   **single** behind loop's value (`behind_wall`), not
>   their average. On the A/B fixture's antisymmetric `[x·y + x, …]` UV the
>   two arc ends rebake to mirror-image, *unequal* values (`±0.14142` in u on
>   the 4-of-8 fixture); BMesh leaves the arc-end hub loops at the **single**
>   nonzero value `(−0.14142, −0.2)`, never the average `(0, −0.2)`. **Which**
>   of the two arc-end values survives is decided by the order in which the
>   walls are built (§6.3.1.1).
> - The **interior** inset faces' hub loops are reconciled only insofar as
>   the step-7 propagation walk's *tolerant* value-match reaches them; loops
>   whose rebaked value lands outside the epsilon of either comparison value
>   are **left at their own §7 value**.
> - On a fan large enough that several distinct rebaked values survive, the
>   hub therefore ends up carrying **several different UV values**, not one.
>   For the 5-of-8 arc, BMesh leaves **three distinct** hub-corner UVs
>   (arc-ends + walls at one; the two mirror-symmetric inner faces at a
>   second; the lone centre face at a third); for the 6-of-8 arc it leaves
>   three distinct as well (arc-ends + walls at one, plus the four interior
>   faces splitting into two symmetric pairs). There is no single "merged
>   hub value."
>
> So the correct mental model is the **literal per-run algorithm**
> (steps 1–8), applied as each wall is built, on each of the two edges it runs on that has
> exactly two faces then, with the *tolerant* comparison of the step-5 note.
> It is **not** "all hub loops collapse to one value," and it is **not** a cascade across runs. An implementation
> that faithfully reproduces steps 1–8 with the tolerant comparator matches
> BMesh's interior-hub loops exactly; an implementation that adds an
> all-hub-collapse pass on top of steps 1–8 *over-*reconciles and diverges.

#### A note on locating the loop pairs (the recurring parity hazard)

The merge is the same literal eight-step algorithm everywhere; the only
thing that makes a fan hub "special" is that it presents the algorithm with
several inset faces meeting at one moved corner. There is **no** extra
fan-specific collapse pass and **no** cascade across runs. The two
things an implementer must get right are (1) the *tolerant* comparator
(step-5 note) and (2) the precise navigation that locates the three loop
pairs (`rim_wall`/`rim_B`, `corner_wall`/`corner_B` and
`behind_wall`/`behind_B`). Mis-locating any of those pairs is the single recurring cause of fan
parity failures — the symptom is always that a subset of the hub loops end
up at a *different* value than BMesh while topology and every other loop
match.

Each wall makes its two runs as it is built. At a moved hub ringed by a tagged
arc, the two arc-end walls share one side edge, and the one built second makes the
run there. The behind step crosses each
wall's wall↔inset boundary edge into the fan; the gate, the step-6 collapse,
and the tolerant propagation walk then do exactly what steps 4–8 say — no more.

**Phase order.** The merge runs *after* §7. The face re-interpolation of §7
completes for every snapshotted inset face before the first wall is built;
the merge fires only while walls are built. So at merge time the inset-face
hub loops genuinely carry their independently-rebaked values, and the merge
reconciles only those it tolerantly matches — it does not retroactively
flatten the whole fan.

> **Verified against BMesh on the `disk_fan(8)` family.** Running BMesh's
> own inset on the 4-, 5-, and 6-of-8 tagged arcs (continuous non-affine UV,
> `use_interpolate` on) and reading the resulting hub-corner UVs shows the
> hub does **not** collapse to one value. The arc-end inset faces' hub loops
> are the *behind pair* of the hub run; the interior inset faces'
> hub loops are reconciled only where the tolerant step-7 walk reaches them.
> The net result is several distinct surviving hub UVs on the larger fans, not
> one. (What value the *arc-end* behind pair ends at is now **resolved** in
> §6.3.1.1: the merge collapses each run's behind pair to a *single*
> behind loop's §7 value — `behind_wall`'s — not their midpoint; the
> "equal values → midpoint unchanged" shortcut earlier asserted here is false
> on the antisymmetric A/B fixture and has been removed.) This directly
> contradicts the
> "all-hub-collapse / cascade" model that earlier drafts of this section and
> the companion A/B test comments asserted; that model is removed here.
> Implementations should reproduce steps 1–8 with the tolerant comparator
> and **nothing else** at the hub.

This is the corner-merge step. Skipping it produces visible UV breaks at
every inset corner; skipping **step 7** in particular produces breaks at
moved corners ringed by a tagged fan large enough to trip propagation (see
§6.3.1 — a contiguous arc of three or more triangles). The merge reconciles
the loops steps 6–7 reach with the *tolerant* comparator and leaves the rest
at their §7 values; getting parity here is a matter of reproducing steps 1–8
faithfully (loop-pair location + tolerant comparator), not of adding any
hub-wide collapse on top.

> **Step-numbering note (for older cross-references).** Earlier drafts of
> this section, and some A/B test comments that cite it, used a five-item
> list in which "step 3" was the **behind-pair reconciliation** and "step
> 4" was the **propagation walk**. Those map to **step 6** (behind-pair
> collapse — see its correction: a single behind value, not a midpoint) and
> **step 7** (propagation) in the list above; steps 1–3 here split out the
> loop-pair *location* that the older list folded into its step 1, and the
> same-behind-face early-out — which the older list buried inside its
> propagation step — is now broken out as its own **step 4** so that the
> printed order matches runtime order. A reference to "§6.3 step 3 —
> reconcile the behind loops" means step 6 here; "§6.3 step 4 — propagation"
> means step 7 here. The substance (early-out, then gate, then reconcile the
> *behind* pair to a single behind value, then propagate, then seed the corner
> pair) is unchanged; only
> the location model in steps 1–3 was corrected (the corner pair is on the
> wall/face-B faces, the behind pair is one face further in, and the gate's
> rim pair is at the rim vertex — see the diagram above), and the
> corner-pair seeding the older list folded into the tail of its propagation
> step is now broken out as its own **step 8**. (The earlier framing of step
> 8 as the engine of a "corner-wide collapse cascade" was wrong and has been
> removed — see the verified note under step 8.)

#### 6.3.1 When step 7 actually changes anything — the topological trigger

Step 7's propagation branch (the second bullet above) does **not** key on
any face count. It rests entirely on the two topological tests the merge
performs on the two one-deeper inset-behind loops `behind_wall` and
`behind_B`:

- **(a)** Do `behind_wall` and `behind_B` lie on the same face? If so
  the run early-returns (step 4) — there is nothing further to
  reconcile. (This same-face test is the very first thing the merge
  does, *before* the gate and the step-6 collapse: it short-circuits the
  whole run.)
- **(b)** If they are on distinct faces, does the one-edge test of step 7
  hold? It compares one edge of each face at `v`, chosen by the direction in
  which wall A runs along the side edge. If they are the same edge, the step-6
  collapse already covers the whole corner (step 7's first bullet, the simple
  case). The test does not look for a shared edge on the other side.

Propagation fires **exactly when** the two behind (inset) faces — the inset
faces reached by crossing each wall's wall↔inset edge at `v` — are
**distinct and non-edge-adjacent around `v`** — i.e. when both tests fail.
That is the only condition that matters; an implementer should code to this
adjacency test and not to a valence number. Coding to a count instead is the
hazard this section exists to warn against, because the count-to-branch
mapping does not behave the way a naive back-derivation suggests at the low
end (see the corollary below for why).

**Illustrative corollary (triangle fans).** A useful mental model — *not*
the defining rule — is the smallest fan that can satisfy the propagation
condition. Take a moved boundary corner `v` that is the hub of a tagged
triangle fan **bounded by two seam edges**, so that `v` is a moved two-seam
corner (§5.1) that the offset solver actually displaces and phase five rings
with walls; without those two bounding seam edges `v` is not a moved
boundary corner and the merge never runs there at all (§5.7). The two walls
sit at the two ends of the tagged arc and share the side edge from the moved hub to
the original centre, so face B is the other wall (§6.3.1.1). The
behind step crosses each wall's own `e_new` into the fan and lands on the
**arc-end inset triangle** there. So the two behind faces of the hub
run are the *first* and *last* inset triangle of the arc, and the
adjacency tests (a)/(b) reduce to how far apart those two arc-end inset
triangles sit around the hub:

- **Arc of one** tagged triangle: both behind steps reach the same inset
  face → they **coincide**, early-out (step 4); no propagation.
- **Arc of two**: the two arc-end inset triangles are the only two, and they
  **share the middle spoke** at the hub → **edge-adjacent**, simple case
  (step 6's collapse suffices); no propagation.
- **Arc of three or more**: at least one further inset triangle sits
  *between* the two arc-end inset triangles around the hub, so they are
  **distinct and non-edge-adjacent** → propagation **fires**.

The earlier "five or more consecutive triangles" reading of this threshold
was **wrong**: a contiguous arc of **three or more** tagged triangles
already separates the two arc-end inset triangles, so propagation fires
there. Four is the smallest fan the A/B suite pins; the geometric floor is
three. Whatever the exact floor, it is **not** five, and step 7 changes the
result well below that. What step 7 *does* once it fires is the **tolerant
value-match** walk of the list above — it does **not** collapse the whole
hub to one value (see §6.3's verified note under step 8).

Note what the corollary does *not* license: a clean early-out ladder keyed on
the triangle count. The early-out and simple-case branches are reached or not
according to the actual same-inset-face and shared-hub-edge tests above,
evaluated on whatever fan the mesh presents; the triangle-count story is only
an aid for picturing the *smallest fixture that trips propagation*, not a
substitute for the tests. Code the adjacency tests on the behind (inset)
faces, not a valence number.

The trap this creates for testing: a discontinuity placed at an *interior*
region vertex (one that does not move during the in-plane offset, §5.7) is
**never** reconciled by this merge at all — the merge only ever runs at
**moved boundary corners** that walls are built against. A 2×2 grid block,
or any region whose high-valence vertex is interior, therefore cannot
exhibit the step-7 divergence no matter how discontinuous its attributes
are. To exercise step 7 the high-valence vertex must itself be the **moved
boundary corner**: a tagged fan of four or more faces sharing one boundary
vertex, with the fan bounded by two seam edges so the shared vertex is a
two-seam corner (§5.1) that the offset solver moves and phase five rings
with walls. A disk fan of eight triangles with **four** consecutive ones
tagged is the smallest fixture the A/B suite pins (`disk_fan(8)` 4-of-8): its
hub is the moved corner and propagation fires there.

**What BMesh actually leaves at the hub (verified).** Reading BMesh's own
output on `disk_fan(8)` with continuous non-affine UV and `use_interpolate`:
the hub does **not** end up at one merged value. On the 4-of-8 arc the hub
carries **two** distinct values: the two arc-end inset faces' hub loops sit
at one value (which the *walls'* hub loops also carry), and the two interior
inset faces' hub loops sit at a second value. (The interior pair coincides
because the fan is symmetric — both interior faces rebake the shared corner
to the same value — not because the merge averaged them; the merge's
propagation leaves them untouched, see below.) On the 5-of-8 arc the hub
carries **three** distinct values (arc-ends + walls at one; the two
mirror-symmetric inner faces at a second; the lone centre face at a third);
on the 6-of-8 arc the two arc-ends + walls share one value and the four
interior faces split into two symmetric pairs. So the
statement "BMesh forces all of the hub's tagged loops to one merged value"
is **false** and has been removed throughout this section. The correct
behaviour is the literal steps 1–8 with the tolerant comparator, run as each
wall is built, on each of its two edges that has exactly two faces then. That
reproduces BMesh's interior-hub loops exactly.
The arc-end inset-face hub loops are the behind pair of the hub run
and are collapsed to a *single* behind loop's value (step 6, corrected — not
midpointed); **§6.3.1.1 pins down exactly which two inset-face loops form that
behind pair at a fan hub, and which of the two the merge keeps**, because
getting either wrong is the one remaining way a backend diverges from BMesh on
these fans.

##### 6.3.1.1 The behind pair at a fan hub: which two inset faces

The general loop-pair location (§6.3 steps 1–3) is correct everywhere, but
it leaves one thing implicit that is **decisive** at a fan hub: *which* face
is "face B," and therefore which two inset faces the behind pair lands on.
Resolving that wrong is the single remaining divergence this section guards
against, so it is worth deriving the answer for the fan hub explicitly.

**The wall's two side edges are not interchangeable, and only one of them
keys a hub run.** Recall a wall is a quad spanning four edges
(§6.1): the inset edge `e_new` (between the two *inset* corners), the rim
edge `e_old` (between the two *original* corners), and the two **side
edges**, each running from an original corner to the matching inset corner.
At a moved fan hub the wall's two corners-at-the-hub are the **moved inset
hub** (the displaced fan centre) and the **original (un-inset) centre**
(the fan centre vertex as it survives on the *untagged* side of the fan).
So the wall has, incident to the moved hub:

- its inset edge `e_new`, which runs from the moved hub to the wall's
  *rim* inset corner and separates the wall from **its own arc-end inset
  face**; and
- one side edge, which runs from the moved hub to the **original centre**
  and is shared with the **neighbouring wall** (the wall at the *other* end
  of the tagged arc — the two arc-end walls abut along this single edge to
  the original centre).

At a hub between two quad walls, the hub run is on the side edge to the original
centre and never on `e_new`. Face B is therefore the other arc-end wall. An
implementation that runs on `e_new` there, with the adjacent inset face as face B,
computes the wrong behind pair. A triangular wall is different: its second run is on
`e_new`, with the inset face as face B (§6.2.2).

**The arc-end wall built second makes the hub run.** The two arc-end walls share
exactly one edge at the hub, the edge to the original centre. When the first of them is
built, that edge has one face and the run on it is skipped. When the second is built it has
two. The second wall is wall A and the first is face B.

**The behind pair is the two arc-end inset faces.** Starting from each
wall's corner loop at the hub, the behind step crosses that wall's *other*
edge at the hub — which for a wall is its inset edge `e_new` — landing one
face inward on that wall's **arc-end inset face**. Doing this for wall A and
for face B (the neighbouring wall) reaches the **first** and the **last**
inset face of the tagged arc. So:

[![Four inset triangles meet at the moved hub H above the original centre C. Two walls add a side at each outer end and share H–C. From wall A, cross H–C to wall B. Each heavy edge leads to an end triangle.](../assets/illustrations/inset-hub-light.webp)](../assets/illustrations/inset-hub-light.webp)

*This schematic omits the four untagged triangles. Before wall construction,
four inset triangles meet at H. The two original seam edges meet at C below.
Afterward, the sloping sides close the outer ends of the walls. Cross the
shared side H–C from wall A to wall B. All six faces have a corner at H.
Cross A’s heavy `e_new` to find `behind_wall` at H on the leftmost triangle
and B’s to find `behind_B` on the rightmost. Two triangles separate them
along the arc. The end triangles share only H.*

<details markdown>
<summary>Text diagram</summary>

```
        first arc-end          last arc-end
        inset face                inset face
            \                        /
   e_new(A)  \   wall A   wall B   /  e_new(B)
              \    \       /      /
               \    \     /      /
   behind_wall  ●----●---●----●  behind_B      ● = the four hub loops
                      \  |  /                    drawn here (behind_wall,
                       \ | /                     wall A, wall B, behind_B)
                  side edge to ORIGINAL centre
                  (shared by wall A and wall B;
                   this is side_edge — face B = wall B)

   Note: the four ● are spread out for legibility only — they are the
   *same* one moved hub vertex, so every one of these loops sits on it.
   The ---- connectors are not edges; they just trace which face each
   loop belongs to. (The full 4-of-8 hub carries six loops: these two
   arc-end inset-face loops + the two wall loops shown, plus the two
   interior inset faces' hub loops, omitted here.)
```

</details>

The topological navigation above — key the run on the inter-wall side
edge `side_edge` to the original centre, then cross each arc-end wall's inset
edge `e_new` — is the sound, source-faithful part of this subsection. Locate
the behind pair this way:

1. Find the hub's **side edge to the original centre** — the edge incident to
   the moved hub whose other endpoint is the un-inset fan centre, shared by
   the two arc-end walls. This is `side_edge`; face B is the wall across it.
2. From wall A's corner loop at the hub, cross wall A's **inset edge** (its
   edge at the hub that is *not* `side_edge`) → `behind_wall`, on the
   first arc-end inset face.
3. From face B's corner loop at the hub, cross face B's **inset edge** (its
   edge at the hub that is *not* `side_edge`) → `behind_B`, on the last
   arc-end inset face.

> **Resolved: the behind pair collapses to a single behind loop's value, not
> a midpoint.** An earlier draft asserted a *value-corollary*: that on a
> symmetric fan the first and last arc-end inset faces rebake the shared hub
> corner to the **same** value, so a step-6 midpoint of the `{first, last}`
> behind pair would leave the arc-end loops unchanged. That corollary was
> **refuted** by the A/B fixture's antisymmetric UV and is gone. The actual
> rule — confirmed by reading the operator's merge body directly *and* by a
> runtime trace of its pre/post loop values — is the corrected **step 6**:
> the merge does **not** average the behind pair. It writes a midpoint into
> one behind loop and then overwrites that midpoint with the *other* behind
> loop's original value on the very next line, so the surviving value is a
> **single** behind loop's §7 value — specifically `behind_wall`'s (the
> A-side behind loop reached by crossing wall A's inset edge). That single
> value is then stamped onto `behind_B`, the corner
> pair, and (in the propagation branch) every tolerant-matching deeper loop.
>
> The numbers, on the `disk_fan(8)` fixture seeding `[u, v] = [x·y + x,
> x² − y²]` (op_inset_region_axes.rs; `x·y + x` is **odd in x** so the two
> mirror-image arc ends carry *unequal* values):
>
> - **4-of-8.** The two arc-end inset faces rebake the hub corner to
>   `(+0.14142, −0.2)` and `(−0.14142, −0.2)`; the two interiors to
>   `(0, −0.2)`. BMesh leaves the arc-end hub loops (and the walls) at the
>   **single** value `(−0.14142, −0.2)` — *one* arc end's value, never the
>   midpoint `(0, −0.2)`. A backend that averages lands `(0, −0.2)` and
>   diverges on exactly those loops while every other loop matches.
> - **5-of-8.** The behind pair carries `(+0.05858, −0.28284)` and
>   `(−0.22426, +0.28284)`. BMesh's surviving hub value is the single
>   `(−0.22426, +0.28284)` — again one behind loop's value, not the midpoint
>   `(−0.08284, 0)`. The hub ends with **three** distinct values overall
>   (this arc-end value; the symmetric inner pair; the lone centre face).
> - **6-of-8.** Same shape: the arc-ends + walls settle at one behind loop's
>   value and the four interiors split into two symmetric pairs — three
>   distinct hub values, none of them a cross-arc average.
>
> **Which behind loop survives.** `behind_wall` is on the inset face of wall A, the
> arc-end wall that is built second, so the hub keeps that face's value. Walls are
> built in `SplitEdge` order, which is the storage order of the seams' original edges
> (§4.2). Run the merge as each wall is built, not over the finished walls: the diagnostic
> hook `bms_inset_region_merge_trace` walks the finished faces and can report the other
> arc end's value.

**The parity trap, stated as a rule.** Mis-locating the behind pair is a real
divergence source: at a hub between two quad walls, keying the hub run on
`e_new` instead of `side_edge`
(so face B comes out as an *adjacent inset face*) lands the behind pair on the
wrong loops entirely. Getting the *topology* of the pair right (steps 1–3) and
**collapsing to `behind_wall`'s single value rather than the midpoint** (step
6) are both necessary. A backend that midpoints two *unequal*
arc-end §7 values to `(0, −0.2)` diverges from BMesh's `(−0.14142, −0.2)`
exactly on the arc-end hub loops while every interior and non-hub loop matches
— and that is the signature seen against the current A/B fixture. The last
detail — which behind loop survives, hence the value's sign — follows from the
order in which the walls are built.

#### 6.3.2 What UV pattern makes the merge testable

The merge is **invisible to a topology-only comparison** — it only ever
rewrites loop customdata values, never connectivity. A scaffold that
canonicalises topology alone passes whether or not the merge fired. To pin
the merge an A/B test must compare the **loop UV layer** (the `with_layers`
canonical form), and it must seed a UV that makes the merge's effect
observable. Two seeding regimes matter, and they exercise *opposite* sides
of the step-5 gate:

- **Continuous UV → gate passes, merge fires.** Seed every face from one
  continuous function of position (a single `uv(x, y)`). At each rim vertex
  the two walls then carry equal rim-pair values, so the gate (step 5)
  passes and the merge proceeds: it collapses the behind pair to a single
  behind loop's value (step 6, corrected — not a midpoint) and (on a fan of
  three or more tagged triangles) propagates. The merge's effect is
  visible because each tagged face's §7 rebake of the moved hub lands a
  *distinct* per-corner value when the UV is **non-affine** — so a single
  continuous-but-curved UV (e.g. `u = x·y + x`, `v = x² − y²`) both passes
  the gate and produces hub-corner values that the merge then *partially*
  reconciles (it equalises the loops it tolerantly matches and the behind
  pair, leaving the rest at their rebaked values — see §6.3.1's verified
  note; the hub is **not** reduced to a single value). This is the regime
  the `disk_fan(8)` fan cases use.

- **Seam-discontinuous UV at the rim → gate fails, merge skips.** Seed the
  faces so that at the shared rim vertex the two walls' rim-pair values
  *differ* — e.g. a per-face-constant UV, or a UV whose island boundary runs
  through the rim corner. The gate then fails and the merge is skipped,
  preserving the user's seam: BMesh leaves the hub-corner loops at their
  independently-rebaked values. The *contrast* this provides is what gives
  the gate teeth — without it, a regression that drops the gate entirely
  (always merging) is indistinguishable from a correct implementation on the
  continuous fixture alone, because both reconcile the corner. A fixture that
  seeds a deliberate UV seam at the moved hub and asserts BMesh does **not**
  collapse the hub loops to one value is the natural contrast pin for the
  gate; it is the open follow-up for the fan A/B family (the existing fan
  cases all use a continuous UV and so only pin the *fires* side).

### 6.4 Header flags

An inset face here is one of the faces that move: the input faces, or with `use_outset`
the faces around them (§9). The inner edge of a seam is `e_new`, which the inset face is
on, and the outer edge is `e_old` (§4.4). With `use_outset` the inner edge is therefore the
one on the side of the surrounding faces, away from the input faces. It has no mesh-boundary
seams.

The table gives the flags before the operator returns. An outermost run then does the
selection flush ([`../BMESH.md`](../BMESH.md) §6), which can select or deselect any edge or
face in vertex mode, and any face in edge mode.

| Element | Which it is | Flags |
|---|---|---|
| inset face, and any other face that was there | the original | all kept |
| wall | new, with the inset face on its seam as example | that face's smooth and hidden; never selected |
| shared seam, outer edge | the original | all kept |
| shared seam, inner edge | a copy of the outer one | its seam, sharp and hidden; never selected |
| mesh-boundary seam, inner edge | the original, moved inward | all kept, selection included |
| mesh-boundary seam, outer edge | a copy of the inner one | its seam, sharp and hidden; never selected |
| side edge of a wall, from an outer vertex to its inner one | new, with no example | not a seam, not sharp, not hidden, not selected |
| any other edge | the original | all kept |
| vertex that separation makes | a copy | hidden if the original is; never selected |
| vertex that separation leaves in place | the original | all kept |

At a vertex that splits, the last fan found keeps the original
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7). That can be the inner
fan or an outer one, so a selected corner can stay selected on either side of the wall.

Where §5.4 glues outer fans back into one vertex, the survivor keeps its own flags and takes
none from the vertices spliced into it. They all came from one vertex, so only the selection
can differ. The original always survives if it is one of those glued. So the glued vertex is
selected only if it is the original and was selected. If the inset face kept the original, the
glued vertex is a copy and is not selected.

Example: inset a selected region whose outline is partly on the mesh boundary, with every
edge selected. Along the mesh boundary the inner edges are selected and the outer ones are
not. Along the rest of the outline it is the other way round.

Individual inset follows the same rules for edges and walls, but its inner vertices are
always the copies, and it does no selection flush (§10.3).

---

## 7. Phase four — face re-interpolation

If `use_interpolate` is enabled, phase four resamples the layers of every face
captured in §4.5 at the face's present corners, once every vertex has been split
and moved and before any wall is built. The faces are taken in storage order
([`../BMESH.md`](../BMESH.md) §3), whatever their tags, their order in the input
or the order they were captured in.

For each captured face:

1. Project the current (post-displacement) corner positions into the
   face-local 2D plane using the frame stored in the snapshot (§4.5), so the new
   corners and the recorded corners share one frame.
2. For each current corner, treat its projected position as a query point and
   resample per-corner attributes from the snapshot's recorded corners. The
   resample is the **polygon-interior customdata resample** specified in
   [`../BMESH.md`](../BMESH.md) §10.1: compute one **mean value coordinate**
   weight vector over the snapshot's recorded corners at the query point
   (§10.1.2), handle the on-corner / on-edge boundary cases exactly (§10.1.3),
   and blend every per-loop and per-vertex layer by that single weight vector
   under its per-layer policy (§10.1.4). Per-vertex attributes use the same
   weight vector as the per-loop attributes for that corner.
3. Write the resampled values to the corner's loop, and to the vertex that loop
   holds now. If §5 split the vertex, that is the copy in the face's own fan.

A vertex is written once by each captured face that has a corner at it, and each
write replaces the last. It keeps the values of the face stored last among them.
Nothing later in the operator writes vertex layers. A loop belongs to one face, so
the order does not affect loop layers here.

```text
faces in storage order   A        B        C
vertex v is in           A                 C
v's layers               from A   from A   from C   <- kept
```

The face stored last can be one outside the region. Cutting the seams usually puts
the faces outside in fans of their own, on vertices that do not move. A declined
edge (§4.1) is not cut and keeps region faces and an outside face in one fan. If
that fan is offset (§5), the outside face's corner moves with it, and the vertex
keeps the outside face's result when that face is stored last.

BMesh keys this order on the face index. Every operator run numbers the faces
`0..n` in storage order before the operator's body starts, and inset adds and
removes no face before phase four. An index left stale by an earlier edit is
overwritten and cannot show in the result. An implementation without face indices
can sort the captured faces by storage position, or walk the faces in storage order
and skip those without a snapshot.

The faces round a moved vertex usually disagree, because each blends its own
corners at the new position. On a flat region with an inward offset, the vertex
usually ends up inside one face and outside the others. Take region triangles
`[0,1,2]` and `[0,2,3]` with corners `0 = (0,0)`, `1 = (2,0)`, `2 = (2,2)` and
`3 = (0,2)`, and a vertex layer that is 8 at vertex 2 and 0 elsewhere. If vertex 0 moves to `(0.5, 0.25)`, `[0,1,2]` gives it
`0.125 · 8 = 1` and `[0,2,3]` gives it `0.25 · 8 = 2`. It keeps the 2 if `[0,2,3]`
is stored after `[0,1,2]`, and the 1 if before.

A layer that is affine in position gives the same value from every face, up to
rounding, when the captured faces at the vertex and its new position are all in one
plane and none of those faces has zero area or an outline that touches itself.
On a fold the last writer shows even in an affine layer. Take a layer equal to `z`,
one face in `z = 0` and one in `x = 0`, and a shared vertex moved to
`(0.2, 0.2, 0.2)`. The first face gives it 0 and the second 0.2.

The resample treats each face as a 2D polygon with attributes sampled at its *original*
(snapshot) corners and resampled at its new corners. The weight algorithm is
load-bearing for lane-for-lane UV parity: it is mean value coordinates, **not**
a triangle-fan barycentric or a bilinear quad blend — for any tagged face with
four or more corners those schemes give different non-uniform weights and would
mismatch BMesh. See [`../BMESH.md`](../BMESH.md) §10.1.2 for why the choice
matters and §10.1.1 for the frame.

Three consequences of the boundary behaviour (§10.1.3) shape what an implementor
should expect:

- **Unmoved corners normally rebake from themselves alone.** A corner the offset
  solver did not move still projects onto its own recorded corner, so that corner
  gets weight 1 and the others 0. A face whose outline touches itself, as every face
  with no area does, can break this, because an edge or corner tested earlier may
  lie there too ([`../BMESH.md`](../BMESH.md) §10.1.3). The blend still runs, and it
  can change a 32-bit integer above `2^24` or a deform-weight row
  ([`../BMESH.md`](../BMESH.md) §10.1.4).
- **Faces outside the region are rebaked too.** Step 3 writes the result back to
  their loops and verts. A corner that has not moved gets the result above,
  exceptions included: `16777217` on such a face normally becomes `16777216`
  although the inset did not move the face.
- **Corners that land on a polygon edge blend linearly along that edge.** A
  moved corner that happens to slide onto the segment between two recorded
  corners resamples as the linear blend of just those two — the
  smooth-interior weights are bypassed for that query point.

---

## 8. The depth pass

Run iff `depth != 0.0`, after phase five, whether or not the region has a seam. The
pass:

1. Clears the normal on both endpoints of every seam's `e_new`.
2. Walks the seam edges again and accumulates each seam loop's face normal
   into the normals of `e_new`'s two endpoints (this is essentially a per-vertex
   *area-less* normal averaging restricted to tagged faces). An end that did
   not split (§5) is included, and gets the normals of its seam loops' faces only.
3. Normalises each endpoint's normal in place with the `normalize_or_zero` of
   [`../BMESH.md`](../BMESH.md) §11.1.4. A sum whose squared length is at most
   `1e-35` gives a zero normal, and step 5 leaves that vertex where it is. The two
   normals of a region folded flat onto itself cancel like this at the fold's ends.
4. Clears the tag bit on every vertex of the mesh, then sets it on every
   vertex and every edge of every input face, boundary and interior alike.
   Edge tags are not cleared first, so an edge keeps any tag an earlier phase
   gave it (§4.2 tags every seam edge). The tagged vertices form the
   **region** that step 5 lifts and §8.1 relaxes over.
5. For each tagged vertex, computes the depth offset:

   ```
   offset = depth
          * (use_relative_offset ? length_scale_at(v) : 1.0)
          * (use_even_offset     ? shell_factor_at(v) : 1.0)
   ```

   and writes `v.position + offset * v.normal` into a scratch buffer.
   `length_scale_at(v)` is the vertex's seam-length average, or the relaxed
   length for an interior vert (§8.1).
6. After the whole pass has run, copies the scratch positions back to the
   verts. The two-pass shape exists because step 5's `shell_factor_at(v)`
   walks the verts' incident face *angles*, and updating positions in step
   5 would feed back into later steps' angle measurements.

Without a seam, no corner is resampled, whatever `use_interpolate` says, and steps 1–3
have no `e_new` to visit. Steps 4–6 run as written, so every vertex of the input faces
lifts along the vertex normal it came in with:

| Switch | Factor in a region without a seam |
|---|---|
| `use_relative_offset` | `0` at every vertex, so nothing moves (§8.1 step 4) |
| `use_even_offset` | the shell factor over every corner at the vertex, of input faces or not (§8.2) |

A face outside the input keeps its own vertices where they are, but the corners it
shares with an input face rise with them. For example, take three faces on one edge,
two of them the input, with `use_boundary` and `use_relative_offset` off. The edge is
not a seam (§4.1), and the third face rises at both ends of that edge.

> **Which `v.normal` step 5 reads — and the interior-vert subtlety.** Steps
> 1–3 only touch the **endpoints of each `e_new`**: they are the only verts whose
> normal is cleared and re-accumulated from the tagged seam loops. A mixed fan
> (§5.4) whose only seam edge is an `e_old` keeps its incoming normal. The tag
> *set* in step 4, by contrast, covers boundary **and** interior verts, so
> step 5 lifts both. But step 5 reads `v.normal` as it stands at depth-pass
> time, and for an **interior tagged vert** (no seam edge) that normal was
> **never recomputed by steps 1–3** — it is whatever the vertex normal held
> coming into the depth pass. The operator does not run a normal recompute
> for interior verts. The practical consequence is in §8.1.1: an interior
> vert can come out of the depth pass barely moved, even though it is tagged
> and step 5 "lifts" it, because the vector it is lifted along is a stale (or
> degenerate) normal rather than a freshly-averaged shell normal. This is the
> one place where §5.7's "lift along the per-vertex shell normal" is an
> idealisation rather than a literal description of the surgery.

### 8.1 Average seam length, with topological fallback

`length_scale_at(v)` has two cases. For a vertex touched by at least one seam
edge it is `avg_seam_edge_length_at(v)`, and nothing below changes it. That is the
mean pre-inset length (§4.2) over the edges in `v`'s disk that carry a seam index.
Both halves of a mixed seam carry it and either one counts, whichever side of the
seam it is on; a fabricated `e_old` carries none. A region vertex can be on an
`e_old` without `use_outset` when its fan is a mixed one (§5.4). For example, a
mixed fan on the `e_old` of a seam 3 long and the `e_new` of a seam 5 long has
length scale 4.

Every other region vertex has no seam edge in its disk. Most are interior verts.
The corner of a selected face that touches the region's other faces only at a
split vertex is another: once separated, its own fan may have no seam edge. This
section calls them all interior. The length scale of such a vertex is
`relaxed_length(v)`, read from a relaxation over the whole tagged region that
starts at the seam verts and spreads inward along region edges. The
relaxation is built once, for the first interior vert that asks for it, and
reused for the rest. It runs only when all three hold: `depth != 0`,
`use_relative_offset` is on, and the region has an interior tagged vert.
Without `use_relative_offset` an interior vert takes scale `1.0`.

The relaxation finalises one vertex at a time. A finalised vertex adds its
value into every region neighbour that is not yet final, and that includes
neighbours waiting in the same wave. So the seam verts finish the relaxation
with values mixed from their seam neighbours, not their own
`avg_seam_edge_length_at`, and the mixed values are what reach the interior.
The result depends on the order in which vertices join and leave the work
list, so that order is part of the rule.

Each region vertex carries a running `sum`, a `count`, and a state: unseen,
pending or final. All start unseen.

1. **Seed.** Walk the mesh's edges in storage order
   ([`../BMESH.md`](../BMESH.md) §3) and keep those that still carry a seam
   index (§4.2). Both halves of a mixed seam carry it: `e_old` is the
   original edge, and `e_new` was given the same index when the separation
   created it (§4.4). A mesh-boundary seam carries it on the original edge
   only, which is its `e_new`; the fabricated parallel `e_old` has none. For
   each kept edge take its first endpoint, then its second. An endpoint that
   is in the region (§8 step 4) and still unseen becomes pending with
   `sum = avg_seam_edge_length_at(v)` and `count = 1`, and is appended to the
   work list.

   Which half seeds depends on the side of the seam the input faces are on.
   Without `use_outset` they are on the tagged side, so once the seam's vertices
   are separated the `e_new` edges seed. An `e_old` has an end in the region only at
   a mixed fan (§5.4), split off or not, and it seeds that end.
   Under `use_outset` they are on the untagged side (§9), so the `e_old` edges
   seed and the `e_new` edges do not.

   An `e_new` has the same first and second endpoint as the original seam
   edge. Edge separate creates it with the original's endpoint order, and
   vertex separation replaces an endpoint in the slot it held
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7).
2. **Wave.** Visit the entries that are in the list when the wave starts,
   from the last one to the first. For each entry `v`:
   - remove `v` from the list by moving the list's current last entry into
     its slot;
   - set `value = sum / count` and mark `v` final;
   - walk `v`'s disk cycle from its anchor edge
     ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.1). For each
     edge with its tag bit set whose other end `w` is in the region and not
     final, add `value` to `w`'s `sum` and 1 to its `count`. If `w` was
     unseen it becomes pending and is appended to the list.

   Edge tags come from §8 step 4. Both halves of a seam also keep the tag
   from §4.2. That adds no path between separated vertices, since a half
   whose ends are outside the region is never followed. Entries appended during
   a wave are not visited in it. Every slot below the current position still holds an entry of the current wave,
   so the visit order within a wave is the exact reverse of the order the
   entries were appended. The slot moves only reorder the next wave.
3. **Repeat** waves until the list is empty.
4. **Read.** `relaxed_length(v)` is `v`'s final value. A region vertex the
   walk never reaches keeps `sum = 0` and reads `0`, so with
   `use_relative_offset` on it does not move in the depth pass. That happens to a
   connected part of the region with no seam edge, such as a closed shell whose
   faces are all in the input, or a selected face that was joined to the rest of the
   region only at a vertex that has split, and has no seam of its own. Each part is
   separate: a closed shell stays in place while another island with seams lifts.

The edge storage order matters through step 1. An `e_old` keeps the original
edge's slot. A mixed seam's `e_new` is a new edge, so it takes a slot by the pool's allocation rule
([`../BMESH.md`](../BMESH.md) §3): after every edge the mesh already had, in
the order the seams were separated, unless earlier deletions left free slots.
A mesh-boundary seam's `e_new` keeps the original edge's slot. The disk walk
order in step 2 decides only the order in which a wave appends new entries.

```rust
#[derive(Clone, Copy)]
enum Relax {
    Unseen,
    Pending { sum: f32, count: u32 },
    Final(f32),
}

fn relaxed_lengths(mesh: &Mesh, region: &Region) -> HashMap<VertRef, f32> {
    // Only region verts have an entry, so a missing entry means "outside".
    let mut state: HashMap<VertRef, Relax> =
        region.verts().map(|v| (v, Relax::Unseen)).collect();
    let mut work: Vec<VertRef> = Vec::new();

    for edge in mesh.edges_in_storage_order() {
        if edge.seam_index().is_none() {
            continue;
        }
        for v in [edge.first_vert(), edge.second_vert()] {
            if matches!(state.get(&v), Some(Relax::Unseen)) {
                let seed = Relax::Pending { sum: avg_seam_edge_length_at(v), count: 1 };
                state.insert(v, seed);
                work.push(v);
            }
        }
    }

    while !work.is_empty() {
        let mut position = work.len();
        while position > 0 {
            position -= 1;
            let v = work.swap_remove(position);
            let Relax::Pending { sum, count } = state[&v] else { unreachable!() };
            let value = sum / count as f32;
            state.insert(v, Relax::Final(value));

            for edge in mesh.disk_edges(v) {
                if !edge.tag() {
                    continue;
                }
                let w = edge.other_vert(v);
                let updated = match state.get(&w) {
                    None | Some(Relax::Final(_)) => continue,
                    Some(Relax::Unseen) => {
                        work.push(w);
                        Relax::Pending { sum: value, count: 1 }
                    }
                    Some(&Relax::Pending { sum, count }) => {
                        Relax::Pending { sum: sum + value, count: count + 1 }
                    }
                };
                state.insert(w, updated);
            }
        }
    }

    state
        .into_iter()
        .map(|(v, s)| (v, if let Relax::Final(value) = s { value } else { 0.0 }))
        .collect()
}
```

### 8.1.1 What the relaxed length multiplies

The relaxed length changes an interior vert's position only when the vert's
incoming normal is non-zero, and it can be told apart from other ways of
averaging only when the seam lengths vary.

The relaxed length is the length factor in step 5's `offset`. The other
factors are `depth`, the optional `shell_factor_at(v)`, and the interior
vert's `v.no`. The depth pass does not recompute an interior vert's normal
(the step-5 note above), so the interior vert moves to

```
v.position + offset * v.no
  where offset = depth
               * (use_relative_offset ? length_scale_at(v) : 1.0)
               * (use_even_offset     ? shell_factor_at(v) : 1.0)
```

with `v.no` the normal the vertex carried into the operator (§8.2.1).

If `v.no` is the zero vector, for example on a mesh whose stored normals were
never computed, the product is zero whatever the relaxed length is, and the
interior vert stays put. An A/B comparison then matches for any length rule.

On a region whose seam edges all have one length `L`, every vertex relaxes
to `L`. Any averaging rule gives the same result there, so such a region
tests only that the scale is `L` rather than `1.0`, and only when `L ≠ 1`.
Testing the relaxation itself needs seam edges of different lengths and a
non-zero incoming normal at the interior vert, as in §8.1.2.

### 8.1.2 Worked example — the graded dome

Fixture `domed_graded_grid_5x5`: a 5×5 vertex grid, vertex index
`row * 5 + col`, with column and row coordinates `x, y ∈ {0, 1, 3, 6, 10}`
and height `z = 2 − (x/5 − 1)² − (y/5 − 1)²`. Stored normals are current on
entry. The input is the inner 2×2 block, faces 5, 6, 9 and 10, with
`use_boundary`, `use_even_offset` and `use_relative_offset` on,
`thickness = 0.12` and `depth = 0.25`.

```
 16 ─── 17 ─── 18      y = 6
  │      │      │
 11 ─── 12 ─── 13      y = 3
  │      │      │
  6 ───  7 ───  8      y = 1
x = 1  x = 3  x = 6
```

Vertex 12 is the only interior vert. The eight ring edges are the seams. A
ring edge spanning 1→3 in plan changes 0.48 in height and has length
`a = √4.2304 ≈ 2.0567936`; one spanning 3→6 changes 0.12 in height and has
length `b = √9.0144 ≈ 3.0023990`. With `m = (a + b)/2 ≈ 2.5295963`, the seam
averages are `a` at vertex 6, `b` at vertex 18, and `m` at the other six.

The fixture builds faces row by row and each face mints its closing edge
first ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5), so the
ring edges sit in storage as 7–6, 8–7, 6–11, 8–13, 11–16, 17–16, 13–18,
18–17, first endpoint first. Every ring seam is mixed, so the `e_new` copies
are appended in that order with the same endpoint order. Step 1 seeds
7, 6, 8, 11, 13, 16, 17, 18, and the first wave visits them in reverse. In
the table, `vN` is the final value of vertex `N`, meaning its region-side
copy after vertex separation:

| Visit | Vertex | `sum / count` | Value | Adds into |
|---|---|---|---|---|
| 1 | 18 | `b / 1` | 3.0023990 | 13, 17 |
| 2 | 17 | `(m + v18) / 2` | 2.7659977 | 16, 12 (appended) |
| 3 | 16 | `(m + v17) / 2` | 2.6477970 | 11 |
| 4 | 13 | `(m + v18) / 2` | 2.7659977 | 8, 12 |
| 5 | 11 | `(m + v16) / 2` | 2.5886967 | 6, 12 |
| 6 | 8 | `(m + v13) / 2` | 2.6477970 | 7 |
| 7 | 6 | `(a + v11) / 2` | 2.3227451 | 7 |
| 8 | 7 | `(m + v8 + v6) / 3` | 2.5000461 | 12 |

The second wave finalises vertex 12 at
`(v17 + v13 + v11 + v7) / 4 ≈ 2.6551845`.

The rest of the offset: vertex 12's incoming normal is
`(−0.1352993, −0.1352993, 0.9815235)`, and its shell factor (§8.2) over the
four inset faces is `≈ 1.0094093`. Vertex 12 therefore moves by
`0.25 × 2.6551845 × 1.0094093 ≈ 0.670042` along its normal, from
`(3, 3, 1.68)` to `≈ (2.909344, 2.909344, 2.337662)`.

### 8.1.3 Worked example — a corner cut off from its seam

Fixture `quad_pinched_to_a_triangle_pair`: faces 0 `[0, 1, 2]` and 1 `[1, 0, 3]`
share edge `{0, 1}`, 3 long, and face 2 `[0, 4, 5, 6]` touches them at vertex 0
only. Faces 0 and 2 are the input, with `use_boundary` and `use_even_offset` off,
`use_relative_offset` on and `depth = 0.5`. Vertex 0 parts into three fans, one per
face. Only face 1's has no tagged face, so nothing is glued.

As it stands, face 2 has no seam edge. The relaxation never reaches it, its length
scale is `0`, and it stays in the plane while face 0 rises by `0.5 × 3 = 1.5`. With
`use_relative_offset` off, face 2 rises by `0.5`.

The fixture's second form puts unselected faces on `{4, 5}`, `a = √10` long, and
`{5, 6}`, `b = √5` long. The seam averages are then `a` at vertex 4,
`m = (a + b)/2` at 5 and `b` at 6. They are seeded in the order 4, 5, 6 and visited
in reverse, where `vN` is the final value of vertex `N`:

| Visit | Vertex | `sum / count` | Value | Adds into |
|---|---|---|---|---|
| 1 | 6 | `b / 1` | 2.236068 | 5, face 2's corner 0 (appended) |
| 2 | 5 | `(m + v6) / 2` | 2.467620 | 4 |
| 3 | 4 | `(a + v5) / 2` | 2.814949 | face 2's corner 0 |

The second wave finalises face 2's corner at vertex 0 at
`(v6 + v4) / 2 ≈ 2.525508`, and it rises by `1.262754`.

### 8.2 `shell_factor_at(v)` — the depth analogue of `use_even_offset`

`shell_factor_at(v)` is, conceptually, the same `1/cos(half-angle)` scale
factor as in §5.2 but generalised to a multi-edge corner: it is the factor
by which the displacement along the *vertex normal* must be scaled so that
the displaced vertex stays at a uniform *perpendicular* distance from the
plane each incident tagged face was in before. In practice this is what
keeps a depth-extruded inset boundary parallel to the original boundary
across surfaces of varying curvature.

The rest of this section gives the closed form. The single-edge intuition
(§5.2) is the right starting point: there, a displacement along the corner
bisector is divided by `cos(half-angle)` so that its *perpendicular* drop
onto the original boundary edge equals `thickness`. The depth pass faces
the same geometry but with the roles of "offset direction" and "reference
plane" swapped to 3D: the offset direction is now the **vertex normal**
`v.no` (computed in §8 steps 1–3), and there is no single reference plane —
there are *several*, one per tagged face incident to `v`. The shell factor
reconciles them into one scalar.

#### 8.2.1 Inputs

The computation reads only quantities already established before step 5:

- **`v.no`** — the unit vector the vertex will move along. For a
  **endpoint of an `e_new`**, this is the per-vertex shell normal the depth
  pass built in §8 steps 1–3 by summing each incident tagged seam loop's
  face normal into the endpoint and normalising. The recompute never visits
  any other region vertex, whether an interior vert or a mixed fan (§5.4)
  whose only seam edge is an `e_old`, so `v.no` is the **incoming, un-recomputed** vertex normal it carried
  into the depth pass — *not* a fresh average over its incident tagged
  faces (§5.7, and the step-5 note in §8). It is treated as a unit vector
  either way.
- For each corner at `v`, that is each loop `l` of `v`, with `f` the loop's face: the unit
  **face normal** `f.no`, and the **corner angle** `corner_angle(l)` of the loop
  `l`. With `p` and `n` the vertices of the previous and next corners of `f`, it is
  the angle `∠(p, v, n)` at `v`'s current position, a plain unsigned angle in
  `[0, π]`. §8.2.3 gives its value when `p` or `n` is at
  `v`'s position.

  A face counts once for each of its corners at `v`, each with its own angle. The
  face `[v, a, b, v, c, d]` visits `v` twice. It adds `∠(d, v, a)` and `∠(b, v, c)`,
  both with the same `f.no`.

  The iteration is over the corners of all faces incident to `v`, not only the
  tagged ones. At most seam corners the untagged surround is already detached
  from `v` after the seam separation of §4.4 and the vertex separations of
  §5, so the faces that remain incident to `v` are the tagged region faces
  **and the walls built in phase five** (§6). At a mixed fan (§5.4), split or
  not (§5), untagged faces are still on `v` and count like the rest. The depth
  pass runs *after* the walls exist (§3), so the walls are part of `v`'s
  face set and are not special-cased out — but the normal each wall
  contributes is *not* the geometric wall-plane normal an implementer would
  naively compute. This matters, and §8.2.1.1 spells it out.

#### 8.2.1.1 Wall-face normals are inherited from the inset face

This is the subtle face-set rule that an implementer must get right, and it
is *not* implied by "iterate all incident faces." When phase five builds a
wall quad (§6), the new wall face is created **using the tagged inset face
as its attribute template**: the wall inherits the inset face's customdata,
its material, *and its face normal `f.no`* — the inset face's normal is
**copied verbatim** onto the wall face. The wall's `f.no` is therefore
**not** recomputed from the wall quad's own geometry; it is a copy of the
adjacent tagged inset face's normal, pointing the same way the inset face
points, *not* perpendicular to the wall plane.

The depth pass never recomputes face normals before reading them in
`shell_factor_at`. So when the shell factor iterates a seam-corner
vertex's incident faces, each wall face contributes
`per_face_shell(v.no, wall.no) = per_face_shell(v.no, inset_face.no)` — the
**same per-face term the adjacent tagged inset face already contributes**,
not a near-tangent term. Because `v.no` at a seam corner is the
seam-averaged shell normal (§8 steps 1–3), which is close to the inset
face's own normal, this term is near `1` on a flat region and grows with
curvature exactly as the inset face's own term does.

The consequence — and the parity trap — is in what *not* to do. An
implementation that gives each wall quad a **geometric** normal (the true
unit normal of the wall's own plane, which is roughly *perpendicular* to
the inset face and hence roughly perpendicular to `v.no`) computes
`|dot(v.no, wall.no)| ≈ 0` for every wall and clamps each wall's
`per_face_shell` to `1` under the §8.2.3 near-tangent guard. A
clamped-to-1 wall term is *smaller* than the inset-face term it should have
mirrored, so the angle-weighted average comes out **too small**, the depth
lift comes out **too short**, and the seam-corner verts settle below where
the correct rule places them. The error is small but real (sub-thousandth
on a gently curved region) and grows with curvature. The fix is to make the
wall face carry a copy of its source inset face's normal — the same value
the wall inherits along with the inset face's other attributes when it is
created — rather than a freshly-computed geometric wall normal, so that the
wall's per-face shell term equals the inset face's and the two reinforce
instead of one being clamped away.

A compact way to state the whole rule: *in the shell-factor face set, a
wall quad stands in for the inset face it was spun from — it carries that
face's normal and therefore that face's per-face shell term, so it neither
dilutes nor sharpens the average.* The angle weighting (§8.2.2) still
applies, so a wall contributes only in proportion to the corner angle it
subtends at `v`.

#### 8.2.2 The per-face factor and the angle-weighted average

For a *single* face `f`, the perpendicular-preserving scale is the direct
3D analogue of §5.2's `1/cos`:

```
per_face_shell(v, f) = 1 / |dot(v.no, f.no)|
```

`dot(v.no, f.no)` is the cosine of the angle between the move direction and
that face's normal. Moving `v` a distance `d` along `v.no` lifts it
`d · |dot(v.no, f.no)|` perpendicular to `f`'s plane; dividing by that
cosine makes the *perpendicular* lift equal `d` regardless of how oblique
`v.no` is to `f`. When `v.no` is parallel to `f.no` (a flat corner where
the vertex normal already points straight out of the face) the factor is
`1`; as the move direction tilts away from the face normal the factor grows
without bound.

A corner generally touches several faces with several different normals, so
there is no single `1/cos` that satisfies all of them at once. The shell
factor is their angle-weighted average, summed over the loops `l` at `v`:

```
              Σ_l  per_face_shell(v, l.face) · corner_angle(l)
shell(v)  =  ─────────────────────────────────────────────────
                          Σ_l  corner_angle(l)
```

The corner-angle weighting is what makes the result orientation-independent
and mesh-density-independent: a face that wraps a wide angle around `v`
(e.g. one big quad) has proportionally more say in the factor than a face
that touches `v` at a thin sliver, and subdividing a face into two halves
(splitting its corner angle in two without changing its plane) leaves the
weighted average unchanged. The denominator is the total angle swept by all
incident faces around `v` (for a manifold interior vertex this is near
`2π`; for a boundary vertex it is less).

This reduces to §5.2 in the single-edge / two-face case in the expected
way. Consider a vertex shared by exactly two tagged faces meeting along one
seam: `v.no` is the normalised sum of the two face normals, i.e. it bisects
them, so the angle between `v.no` and each face normal is half the dihedral
angle between the faces. Each face's `per_face_shell` is then
`1/cos(half-dihedral)` — exactly the §5.2 `1/cos(half-angle)` form, now
measured between face *normals* rather than in-plane *tangents* — and the
angle-weighted average of two equal values is that same value. The
multi-face formula is the natural generalisation that keeps working when a
corner has three, four, or more incident faces with no common bisecting
plane.

#### 8.2.3 Degenerate and clamping cases

A corner whose side has no length still has a fixed weight, and two guards
cover the divisions:

- **A side with no length (per corner).** Each side vector, `p − v` and
  `n − v`, is normalised first, and one whose squared length is at most
  `1e-35` (a length of about `3.16e-18`) becomes the zero vector
  ([`../BMESH.md`](../BMESH.md) §11.1.4). The angle is then read from the
  chord between the two results `a` and `b`: `2 · asin(|a − b| / 2)` when
  `dot(a, b) ≥ 0`, and `π − 2 · asin(|a + b| / 2)` otherwise. `asin` is the math
  library's single-precision arcsine, with its operand clamped to `[-1, 1]`. For
  two unit vectors that is the ordinary angle. A zero vector makes the dot product
  zero, which takes the first form:

  | Sides with no length | Chord `\|a − b\|` | Corner weighs |
  |---|---|---|
  | one | `1` | `π/3` (60°), whatever the other side's direction |
  | both | `0` | `0` |

  The weight jumps at the limit: just above it, the corner weighs its measured
  angle. `acos(dot(a, b))` gives `π/2` for both rows, so it cannot replace the
  chord form. The vertex-normal pass does use an arccos and weighs such a corner
  `π/2` ([`../BMESH.md`](../BMESH.md) §11.2.1), so the two passes cannot share
  an angle helper.

  With `thickness == 0` every wall has such a corner at each lifted vertex,
  because the wall's side edge joins two vertices at one position. If the seam
  edge has no length either, the wall's corner has two such sides.

  Example: `Fixture::folded_fan_6` with faces 0, 1 and 2 as the input,
  `thickness = 0`, `depth = 1` and `use_even_offset` on. At the hub, faces 0
  and 2 subtend 28.56° each with a per-face factor of 1.09545, and face 1
  subtends 126.87° with 2.23607. The two walls carry the normals of faces 0 and
  2 and weigh 60° each, so the hub is lifted by
  `(1.09545 · (2 · 28.56 + 2 · 60) + 2.23607 · 126.87) / (2 · 28.56 + 2 · 60 + 126.87) ≈ 1.57148`.
- **Near-perpendicular move direction (per face).** When `|dot(v.no, f.no)|`
  falls below `1e-8` — the move direction lies (nearly) *in* that
  face's plane, so an infinitesimal lift produces essentially no
  perpendicular displacement and the raw `1/cos` would blow up — that
  face's `per_face_shell` is clamped to `1` rather than diverging. This is
  the same guard, at the same `1e-8`, that `even_factor` uses in §5.2; it
  bounds the contribution of any one near-tangent face.
- **Zero total angle.** If every corner at `v` weighs zero, or `v` has no
  incident face, the denominator is zero and the weighted average is
  undefined. A corner weighs zero when both its sides have no length or both
  point the same way. In that case `shell(v)` is defined to be `1`
  (the identity scale: depth is applied along `v.no` with no even-offset
  correction).

Note the asymmetry: the per-face guard clamps to `1` when the *normals* are
near-perpendicular (the geometric blow-up), while the global guard returns
`1` when the *corner angles* sum to zero (no weight to average). They guard
different denominators and both resolve to the identity factor.

#### 8.2.4 Pseudocode

```rust
fn shell_factor_at(v: VertRef) -> f32 {
    let mut accum_shell = 0.0;
    let mut accum_angle = 0.0;
    for l in loops_of_vert(v) {              // a face that visits v twice has two
        let face_angle = corner_angle(l);    // angle ∠(prev, v, next) in l.face
        accum_shell += per_face_shell(v.no, l.face.no) * face_angle;
        accum_angle += face_angle;
    }
    if accum_angle != 0.0 {
        accum_shell / accum_angle
    } else {
        1.0
    }
}

fn per_face_shell(vert_normal: Vec3, face_normal: Vec3) -> f32 {
    let cos = vert_normal.dot(face_normal).abs();
    if cos < 1.0e-8 { 1.0 } else { 1.0 / cos }
}

// Unsigned interior angle of l.face at l.v, in [0, PI]. PI / 3 when one side
// has no length, 0 when both have none (§8.2.3).
fn corner_angle(l: LoopRef) -> f32 {
    // BMESH.md §11.1.4: zero when the squared length is at most 1e-35.
    let to_prev = normalize_or_zero(l.prev.v.pos - l.v.pos);
    let to_next = normalize_or_zero(l.next.v.pos - l.v.pos);
    let from_chord = |chord: Vec3| 2.0 * (chord.length() / 2.0).min(1.0).asin();
    if to_prev.dot(to_next) >= 0.0 {
        from_chord(to_prev - to_next)
    } else {
        PI - from_chord(to_prev + to_next)
    }
}
```

Both `v.no` and each `face.no` are assumed already unit-length, so the
per-face cosine is just their dot product; if an implementation does not
maintain unit face normals it must normalise before the dot.

#### 8.2.5 Tie-back to §8 step 5

`shell_factor_at(v)` is exactly the `use_even_offset` multiplier in §8
step 5's depth offset:

```
offset = depth
       * (use_relative_offset ? length_scale_at(v) : 1.0)
       * (use_even_offset     ? shell_factor_at(v) : 1.0)
```

and the vertex is moved to `v.position + offset * v.no`. Because the factor
is `≥ 1` (each clamped per-face term is `≥ 1`, and an average of values
`≥ 1` is `≥ 1`), turning `use_even_offset` on can only *lengthen* the depth
displacement relative to the bare `depth · (relative?)` value — never
shorten it — which matches the in-plane behaviour in §5.2 where the even
factor `1/cos(half-angle)` is likewise `≥ 1`. The two-pass structure of §8
(step 5 writes to a scratch buffer, step 6 copies back) exists precisely
because `corner_angle(l)` reads the verts' *current* positions; moving a
vertex in step 5 would perturb the corner angles its neighbours see, so all
factors must be measured against the pre-depth geometry.

---

## 9. Outset — running inset backward

`use_outset` runs the same operator with one change: the tag is
**inverted**. Where inset tags the input `faces` set and treats their
boundary, outset tags every face *except* `faces` (and also except
`faces_exclude`). The boundary detection, seam separation, vertex offset,
and wall construction phases then run unmodified.

`use_boundary` is forced off when `use_outset` is on. The reason: if the
input was the user's selected region, outset's "every other face" is most
naturally read as "every face that the user *didn't* explicitly select,
including faces on the mesh boundary". Including the mesh boundary as a
seam would build walls *into* the mesh boundary, which is geometrically
meaningless.

In practice, outset is therefore a useful tool for *padding* a selection:
the selected region stays put, and a ribbon of walls is inserted around it
in the unselected surround.

The depth pass still lifts the vertices of the input `faces` (§8 step 4), which
under outset are on the untagged side of the seam. The seam endpoints whose
normals §8 steps 1–3 rebuild belong to the tagged surround, so a lifted vertex
that was separated from it moves along the normal it came in with. Its shell
factor averages over the input faces and the walls at that vertex, and each wall
carries the normal of the surrounding face it was built from (§8.2.1.1). A seam end
that did not split is on both sides. It is an end of an `e_new`, so it moves along the
normals of the surrounding faces. With
`use_relative_offset` the length scale of a separated input vertex is the mean over
the seam edges on its own side, the `e_old` halves, which carry the same pre-inset lengths (§8.1).

Without a seam, the depth pass lifts the input faces as §8 says. For example, if the
input is every face of one connected component and `use_relative_offset` is off, the
input component lifts. The faces of the other components are tagged and stay where they
are.

Under outset, an empty input can still build walls. The faces of `faces_exclude` are
untagged too, so an edge between one of them and exactly one other face that is not
excluded is a seam (§4.1). The depth pass has no input face and lifts nothing. For example,
excluding the centre face of `grid_3x3_faces` with no input face builds four walls round
it. If `faces_exclude` is empty as well, every face is tagged, there is no seam, and the
mesh is unchanged. The same goes for an empty input without `use_outset`, where
`faces_exclude` is not read and no face is tagged.

---

## 10. Individual inset

The individual variant operates on each selected face independently. There
is no notion of "boundary between selected and unselected" — every selected
face is treated as its own one-face region. The phases collapse to:

1. **Detach all loops** of the face. Walk the face's loop cycle from its
   first loop and unglue each corner in turn
   ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7). The
   original vertex always stays outside and the face's corner moves to a new
   one, so the face shares no vertices with its neighbours, only positions.
2. **Recompute corner positions.** Each new corner is the original vertex
   plus a bisector-tangent inset, using the same `use_even_offset` and
   `use_relative_offset` math as region inset (§5.2, §5.3). The bisector
   inputs are the inward tangents of the two incident edges *of the source
   face* at this corner. Apply `depth` along the face's stored normal at the
   same time (no shell-factor or topological-fallback math — individual inset
   is strictly per-face). The tangents and the depth direction both read the
   stored normal, as in §4.3; nothing recomputes it first.
3. **Build wall quads.** For each edge of the source face, build a quad
   spanning the outer edge, between the two original vertices, and the ring
   edge, on the inset face. Which of the two is the original edge depends on
   whether it was shared (§10.3). Loop customdata
   on each wall is copied from the **source (inset) face's own loops** at
   the two corners of that edge — never from any neighbour across the
   outer edge. This is the same "from the inset face only" rule region
   inset uses (§6.2); individual inset's walls simply read the one face
   being inset rather than a snapshot of several tagged faces. The exact
   wall-corner→source-loop correspondence is in §10.1.
4. **(Optional) re-interpolate** the source face's customdata, mirroring
   §7 — but on a single face, where region inset captures every face
   with a corner at a seam end (§4.5). See §10.2.

The customdata-merge step (§6.3) is not needed for individual inset because
adjacent wall faces meet at corners on the *outside* of the face (between
the source face and its untouched neighbour), and the source face's own
corners are no longer shared with anything — there is no seam at which
divergence could arise.

The same face-customdata snapshot/restore machinery (the §4.5 snapshot and
its teardown) and the same per-corner offset math are shared between the two
operators; the
fundamental difference is that *individual inset's "boundary" is every edge
of the face*, whereas *region inset's "boundary" is only the edges where
the tag changes*.

### 10.1 Wall loop customdata — sourced from the inset face

Like region inset (§6.2), individual inset draws **every** wall loop's
customdata from the **source (inset) face itself**. The neighbouring face
across the outer edge never contributes. This matters for parity even on
an *isolated* face that has no neighbour across any edge: the walls are
still filled, because their values come from the face being inset, not from
anything outside it. (A "copy from the neighbour" rule would leave the walls
of an isolated face empty, which is wrong — BMesh fills them.)

Fix one edge of the source face and name its two corners by the order the
source face's loop cycle visits them: the **start corner** (the loop's own
vertex) and the **end corner** (the next loop's vertex). The wall quad built
across this edge has four corners: two on the ring edge, between the new
copies of the two corner verts, and two on the outer edge, between the original
verts, which stay put:

```
        ring edge (new vertices)
   near_start ●───────────────────────────● near_end
              │                            │
              │           wall             │
              │                            │
    far_start ●───────────────────────────● far_end
        outer edge (original vertices)
```

The correspondence each wall corner copies from is **direct, not swapped** —
each wall corner reads the source-face loop at the original corner directly
above or below it:

| Wall corner | Edge it sits on | Source-face loop it copies from |
|---|---|---|
| `near_start` | ring edge | source loop at the **start** corner |
| `near_end`   | ring edge | source loop at the **end** corner |
| `far_start`  | outer edge | source loop at the **start** corner |
| `far_end`    | outer edge | source loop at the **end** corner |

So the two corners that share an original vertex (`near_start`/`far_start`,
and `near_end`/`far_end`) read the *same* source loop, as in region inset's
quad walls (§6.2.1). The fill is a copy of the whole corner here too (§6.2).

What differs by flag is *which snapshot in time* of the source-face loop the
two sides read — the same near/far split as §6.2:

- With `use_interpolate` **off**, the source-face loops are never rebaked, so
  both the ring-edge and outer-edge wall corners copy the source face's
  pre-offset (verbatim) corner value. The wall is uniform per corner, sourced
  from the inset face.
- With `use_interpolate` **on**, the outer-edge (stayed-put) wall corners
  are filled from the source-face loops *before* the §7 rebake (their
  pre-offset values) and the ring-edge (moved) wall corners are filled
  *after* the rebake (their moved, re-interpolated values). This is the same
  moved→post-rebake / stayed-put→pre-offset split as §6.2: the inset face's
  corners are the ones that slide inward, so it is the ring-edge wall loops
  that ride on the rebaked values, while the outer-edge wall loops keep the
  pre-offset snapshot. When the layer's values *vary* across the source face's
  corners this produces a genuine gradient across the wall — between the inset
  face's moved corner value and its original corner value — never involving the
  neighbour. When they are **per-face uniform** the rebake is a no-op up to
  rounding (§6.2's identity argument), so both sides read the same value and the
  wall is uniform.

An implementer reworking the wall copy can do it deterministically from the
table above: for each source-face edge, copy the start-corner source loop
into both the `near_start` and `far_start` wall loops and the end-corner
source loop into both the `near_end` and `far_end` wall loops, taking the
outer-edge (`far_*`) values from the pre-offset source loops and the
ring-edge (`near_*`) values from the post-rebake source loops (when
`use_interpolate` is on; from the pre-offset values for both sides when it is
off). The timing falls out naturally if the `far_*` loops are filled *before*
the rebake (while the source loops still hold their pre-offset blocks) and the
`near_*` loops *after* it (once the rebake has overwritten the source loops at
the moved corner positions) — the moved side reads the rebaked value, the
stayed-put side reads the pre-offset value, exactly mirroring §6.2.

### 10.2 `use_interpolate` — the per-face rebake

When `use_interpolate` is off, individual inset takes the cheap path: the
shrunken inset face keeps the source face's loop (and per-vertex-corner)
customdata **verbatim** — each surviving corner carries forward the exact
customdata block it had before the offset moved it. This is correct only in
the sense that the *values* are unchanged; geometrically the corner has moved
inward, so a continuous attribute (a UV, a colour) no longer lines up with the
new corner positions. The wall loops are then filled from this same inset
face's loops per §10.1, with the (un-rebaked) source loops standing in for
both wall sides, so each wall is uniform per corner.

When `use_interpolate` is on, the inset face's loop and per-vertex customdata
are **rebaked** at the moved corner positions instead of copied verbatim. The
rebake is *exactly* the §7 face re-interpolation, applied to the single inset
face — there is no behavioural difference in the resample itself, only in the
surrounding bookkeeping:

- **Snapshot scope is one face, not a neighbourhood.** Region inset
  captures every face with a corner at a seam end (§4.5), because
  its seam touches several faces. Individual inset's "region" is the one
  face, and its walls draw their loop customdata from that one inset face's
  own loops (§10.1) — never from a neighbour. So the only snapshot needed is
  of the one inset face: a deep copy of each of its loops' and corner verts'
  customdata blocks, the frame of its stored normal, and the per-corner 2D
  coordinates in that frame. This is the record §4.5 describes, sized to one face.

- **The resample is identical to §7.** For each *current* corner of the inset
  face, after both the `thickness` and the `depth` offset, project its position
  into the same face-local 2D frame the snapshot recorded, treat that projected
  point as a query point, and resample every per-loop and per-vertex layer from
  the snapshot's recorded corners. The weight vector is one **mean value
  coordinate** weight over the snapshot's corners at the query point — *not* a
  triangle-fan barycentric or a bilinear quad blend — handling the on-corner
  and on-edge boundary cases exactly as [`../BMESH.md`](../BMESH.md) §10.1.3
  specifies, and blending each layer under its per-layer policy (§10.1.4).
  Per-vertex attributes reuse the same weight vector as the per-loop attributes
  at that corner. This is the load-bearing parity statement: an individual
  inset with a non-affine layer (e.g. a UV whose value is a non-linear function
  of position, like `u = x·y`, `v = x²`) resamples to *different* values under
  mean-value coordinates than under any other weight scheme, so a verbatim copy
  or a wrong weight scheme diverges from BMesh at the moved corners. An affine
  layer would be reproduced identically by either path and so cannot
  distinguish them.

- **No corner merge.** The §6.3 corner-merge step that region inset runs to
  reconcile two adjacent walls' independently-rebaked shared corner does *not*
  apply here, for the reason given just above: individual inset's source-face
  corners are no longer shared with anything after step 1, so two rebakes can
  never disagree at a shared corner. There is nothing to merge.

- **The flag changes the inset face, not where the walls source from.** The
  walls of individual inset always copy from the **source (inset) face's own
  loops** (§10.1), never from any neighbour. `use_interpolate` changes only
  *which* source-face values reach the ring-edge vs. outer-edge wall
  corners: with the flag on, the ring-edge (moved) wall corners take the
  source-face loops' post-rebake values and the outer-edge (stayed-put)
  wall corners take their pre-rebake snapshot values (a near→far gradient on a
  math layer, per §10.1, with the moved side carrying the rebaked value just
  as in §6.2); with the flag off, the source-face loops are never rebaked, so
  both wall sides read the verbatim source value and the wall is uniform.
  Either way the source is the inset face itself — the flag does not route
  the walls to a different element.

The net contract for an implementor: with `use_interpolate` off, the inset
face's corner customdata equals the source face's corner customdata
value-for-value; with it on, each inset-face corner's customdata is the
mean-value resample (§7 / [`../BMESH.md`](../BMESH.md) §10.1) of the source
face's pre-offset corner customdata evaluated at the moved corner's projected
position. On a face whose outline does not touch itself, the two paths agree
for corners that did not move, within the limits of a blend at weight 1
([`../BMESH.md`](../BMESH.md) §10.1.4), and up to rounding for affine layers. They
differ for moved corners on a non-affine layer. On other faces they can differ even
at a corner that did not move ([`../BMESH.md`](../BMESH.md) §10.1.3).

### 10.3 Header flags

The inset face is the original face, so it keeps every flag, selection included. The
other flags depend on which element is the original and which is its copy. Read
whether an edge is shared at the moment its face is inset. The walls of a face inset
earlier count as faces on it.

| Element | Which it is | Flags |
|---|---|---|
| inset face | the original | all kept |
| wall quad | new, with the inset face as example | the inset face's smooth and hidden; never selected |
| outer vertex | the original | all kept |
| inner vertex | a copy of the outer one | its hidden; never selected |
| outer edge, if another face is on it | the original | all kept |
| ring edge inside it | a copy of the outer one | its seam, sharp and hidden; never selected |
| ring edge, if the inset face was the edge's only face | the original, moved inward | all kept, selection included |
| outer edge outside it | a copy of the ring edge | its seam, sharp and hidden; never selected |
| side edge, from an outer vertex to its inner one | new, with no example | not a seam, not sharp, not hidden, not selected |

The copies come from the two steps that make them. Ungluing a corner always makes a
new vertex and leaves the original behind
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7), even at a corner
no other face uses. An edge is separated only if it is shared. An unshared edge goes
in with the face, and the wall then needs a new edge between the two outer vertices.
If a coincident edge already joins them, the wall uses that one and makes no copy. It
keeps all its flags. On a shared edge with a coincident twin, the wall takes the one
that the lookup in §10.4 meets first.

Example: inset a lone quad whose edges and vertices are all selected. The four ring
edges are selected and their inner vertices are not. The four outer vertices are
selected and the outer edges are not.

The operator does not carry the selection flush ([`../BMESH.md`](../BMESH.md) §6), so
the flags stay as the table gives them in every select mode. `use_interpolate` changes no flag.

The output buffer `faces.out` holds every wall quad, hidden ones included, in storage
order. It never holds the inset faces.

### 10.4 Creation order

Creation order decides where new elements are stored, and the order in which edges
join a vertex decides its first edge. Finish each face, walls included, before
starting the next. Take the faces in the order the caller gives them, which need not
be storage order.

For a face with `n` corners, number them from its first loop. Side `i` runs from
corner `i`, its start, to corner `i + 1`, its end. After corner `n − 1` comes corner 0.

1. **Corners.** Unglue corners `0` to `n − 1` in turn. At corner `i`:
   1. If side `i`'s edge is shared, separate it: the face takes a copy.
   2. If side `i − 1`'s edge is still shared, separate it too. This finds one only at
      corner 0, where it is side `n − 1`.
   3. Create the inner vertex.
2. **Walls.** Take sides `0` to `n − 1` in turn. At side `i`:
   1. Look for an edge between the two outer vertices with
      `BM_edge_exists(outer start, outer end)` ([`../BMESH_API.md`](../BMESH_API.md)
      §6). If there is none, create the outer edge.
   2. Create the side edges that do not exist yet: at side 0 the one at corner 0 and
      then the one at corner 1, and at each later side the one at its end. The last
      side needs none.
   3. Create the wall quad. Its first corner is the outer start vertex, then come the
      outer end, the inner end and the inner start.

When every side is shared, the new edges are therefore the ring copies of sides
`0, n − 1, 1, 2, …, n − 2`, then the side edges of corners `0` to `n − 1`. On a lone
quad, with outer vertices `o0` to `o3` and inner vertices `i0` to `i3`, they are:

```
o0→o1   i0→o0   o1→i1   o1→o2   o2→i2   o2→o3   o3→i3   o3→o0
```

The arrows give the stored endpoint order, first to second:

- An outer edge runs from the start of its side to the end.
- A side edge runs from the outer vertex to the inner one, except at corner 0, where
  it runs from inner to outer. There it is the closing edge of the first wall, and
  closing edges are stored in ring direction ([`../BMESH_API.md`](../BMESH_API.md) §3).
- A ring copy has the inner vertices in the order its original has the outer ones.

When several edges join the outer vertices, the lookup steps through both vertices'
disks together and returns the first of them that either vertex reaches. The argument
order matters only if the two vertices reach different ones at the same step. The
start vertex's edge then gets the wall.

A face can use one edge twice, on two of its sides. What each side takes depends on
whether another face is on the edge too:

- **No other face.** The first use to be reached takes a copy, which leaves the other
  alone on the original, and the original goes in. In a face `[a, b, c, a, tip]`,
  sides 3 and 4 both use the edge between `a` and `tip`. Corner 0 separates side 4,
  so side 4 takes the copy. Both walls then stand on one outer edge, made at side 3.
- **Another face.** The edge is still shared when the second use is reached, so both
  uses take copies. The original stays outside, and both walls stand on it unless the
  lookup meets a coincident edge first.

An inner vertex's first edge is the ring edge that leaves it, followed by the ring
edge that enters it and the side edge. An outer vertex starts at the edge the unglue
leaves it ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.7). If it
leaves none, the first edge is the first one the walls add, which is outer edge 0 for
corner 0 and outer edge `i − 1` for every other corner `i`. For a vertex at several
corners of the face, `i` is the lowest of them.

---

## 11. Edge cases and ambiguity flags

The following cases have well-defined behaviour but are worth calling out
because they're easy to get wrong:

- **Isolated selected face (no selected neighbours).** Every edge of the
  face is a seam (mixed-radial against the unselected surround). The
  operator builds wall quads on every edge, producing a result
  topologically equivalent to extrude-then-shrink: the original face is
  detached from the surround and a ring of walls is inserted. If the face
  also touches the mesh boundary, `use_boundary` controls whether the
  boundary side gets walls too.
- **A region without a seam.** Phases one to five do nothing and no face is
  returned, but the depth pass still runs on the input faces (§8).
- **No input face.** With `use_outset`, the faces of `faces_exclude` can still have
  seams round them (§9). Without a seam nothing changes.
- **Wire edges touching a selected face.** Wire edges (radial 0) are not
  considered seams — they don't appear in any radial cycle, so the
  mixed-tag predicate never sees them. They remain attached to the same
  endpoint vertices, which may or may not be split by vertex-separate
  depending on which fan they belong to.
- **Holes in the selected region.** A selected region can be non-simply
  connected: e.g. a tagged annulus with a hole in the middle. The inner
  boundary is just another mixed-radial seam and is handled identically to
  the outer boundary. The annulus shrinks inward from both sides — the
  outer seam moves in, the inner seam moves out.
- **`thickness == 0`, `depth != 0`.** No in-plane motion; the depth pass
  still runs and lifts the whole tagged region (boundary verts included)
  along its shell normal. The seam separation in phases one and two still
  runs because the algorithm doesn't special-case `thickness == 0`; the
  result is *the selected region detached from its surround and lifted by
  depth*, with degenerate-area wall quads sitting in the plane of the
  surround. With `use_even_offset` on, each wall's corner at a lifted vertex
  weighs 60° in the shell factor, or nothing if its seam edge has no length
  either (§8.2.3). This is rarely what a user wants but is the well-defined
  consequence of the operator's structure.
- **`thickness == 0` and `depth == 0`.** A no-op in terms of positions, but
  the seam is still topologically separated and walls (degenerate
  zero-area) are built. The original boundary edges become double edges.
  Most callers special-case this away before invoking the operator.
- **Non-manifold seam with ≥2 tagged radial loops.** The mixed-radial
  predicate returns null (§4.1), the edge is not added to the seam set,
  and the operator silently leaves it un-inset. From the user's
  perspective, those edges just don't take part in the inset. An A/B test
  should pin this no-inset outcome.
- **A tagged-region vertex with 3+ seam edges.** The offset solver takes
  the first two seam edges it encounters (§5.1). Different traversal
  orders can therefore produce different `tvec`s. The radial-edge-mesh
  guides treat this as ambiguous — an implementation should match BMesh's
  iteration order to pass A/B (the order is the disk-cycle order at the
  vertex), or document the deviation and accept the A/B mismatch.
- **A one-seam corner with no edge to slide along.** See "When there is no edge" in
  [§5.6](#56-corners-with-one-seam-edge).
- **A seam end that does not split.** A declined edge at the vertex can keep the
  faces on both sides of the seam in one fan. The vertex then gets no in-plane
  offset (§5), but the depth pass lifts it (§8). The wall is a triangle, or missing
  if the other end does not split either (§6.1), and a triangle has its own
  corner copies and merge runs (§6.2.2).

---

## 12. Implementation pseudocode

A whole-of-operator outline in pseudocode, glossing only over the
sub-routines above:

```rust
fn inset_region(mesh: &mut Mesh, params: InsetRegionParams) -> Vec<FaceRef> {
    // Phase 0: tag input.
    let tag_face: Box<dyn Fn(FaceRef) -> bool> = if params.use_outset {
        clear_face_tag(mesh);
        for f in mesh.faces_iter() { if !params.faces.contains(&f) && !params.faces_exclude.contains(&f) { tag(mesh, f); } }
        Box::new(|f| face_is_tagged(mesh, f))
    } else {
        clear_face_tag(mesh);
        for &f in &params.faces { tag(mesh, f); }
        Box::new(|f| face_is_tagged(mesh, f))
    };

    // Phase 1: classify edges, build SplitEdge[].
    let mut split_edges = Vec::new();
    for e in mesh.edges_iter() {
        let seam = if params.use_boundary && !params.use_outset && is_mesh_boundary(mesh, e) && tag_face(only_face(e)) {
            Some(only_loop(e))
        } else {
            seam_loop_for(e, &tag_face)
        };
        if let Some(l) = seam {
            tag_vert(mesh, e.v1); tag_vert(mesh, e.v2); tag_edge(mesh, e);
            split_edges.push(SplitEdge {
                e_old: e,
                length: edge_length(mesh, e),
                seam_loop: l,
                // e_new + edge tangent filled in next pass
            });
        }
    }

    // Phase 2: snapshot customdata, separate seams.
    let snapshots = if params.use_interpolate { capture_faces_at_seam_ends(mesh, &split_edges) } else { Default::default() };

    for s in &mut split_edges {
        if !is_mesh_boundary(mesh, s.e_old) {
            bmesh_kernel_edge_separate(mesh, s.e_old, s.seam_loop);
        }
        s.e_new = s.seam_loop.edge;
        s.tangent = edge_inward_tangent_in_face(mesh, s.e_new, s.seam_loop);
        if s.e_new == s.e_old {
            // mesh-boundary seam: fabricate a parallel edge as the "old" side.
            s.e_old = create_parallel_edge(mesh, s.e_old);
        }
    }

    // Phase 3: vertex-separate + offset.
    // Filled as the walk goes: each fan's position just before its offset, and that of a
    // vertex left as a single fan. Read only with `use_edge_rail` (§5.5).
    let mut original_coords = HashMap::new();
    for s in &split_edges {
        for v in [s.e_new.v1, s.e_new.v2] {
            if vert_is_tagged(mesh, v) {
                untag_vert(mesh, v);
                // Separate, offset each tagged fan, glue the untagged ones (§5.4).
                offset_and_glue_fans(mesh, v, &split_edges, &mut original_coords, &params);
            }
        }
    }

    // Phase 4: re-interpolate.
    if params.use_interpolate {
        // In face storage order: the last face written decides a shared vertex (§7).
        for snap in snapshots.in_face_storage_order(mesh) { rebake_face_attributes(mesh, snap); }
    }

    // Phase 5: build walls.
    let mut new_faces = Vec::new();
    for s in &split_edges {
        if let Some(f) = build_wall_face(mesh, s) {
            copy_or_merge_wall_loop_data(mesh, s, f, &snapshots, params.use_interpolate, has_loop_math(mesh));
            new_faces.push(f);
        }
    }

    // Phase 6: depth.
    if params.depth != 0.0 {
        apply_depth(mesh, &split_edges, &params);
    }

    in_storage_order(mesh, new_faces) // the order of faces.out (§1)
}
```

`offset_and_glue_fans` is the per-vertex solver from §5, laid out in §5.4. For a fan with one
seam edge and `use_even_offset`, it takes `one_seam_push` toward `slide_target`, both in §5.6,
and scales that by §5.3 to get the move. If `slide_target` gives `None`, see "When there is no
edge" in §5.6. `apply_depth` is the two-pass depth solver from §8. `build_wall_face` is the
construction from §6, which returns a quad, a triangle, or nothing where neither end split.

The Euler-operator inventory the algorithm uses, in
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8 terminology:

- `bmesh_kernel_edge_separate` (§8.7) — phase two.
- `bmesh_kernel_vert_separate` (§8.7) — phase three.
- `bmesh_kernel_vert_splice` (§8.7) — phase three, glue step.
- element creation (`BM_vert_create`, `BM_edge_create`, `BM_face_create_verts`)
  — phase two (mesh-boundary fabricated edge) and phase five (wall faces).

No SEMV, SFME, JEKV, JVKE, JFKE, or loop-reverse calls are needed. The
operator is built almost entirely out of the *non-manifold disentangling
primitives* (§8.7 of the radial-edge structure doc) plus element creation.

---

## 13. Equivalence and testing

Two inset implementations are compatible if, for every input mesh and every set of
parameters, their results are isomorphic per
[`MESH_COMPARISON.md`](../MESH_COMPARISON.md), with vertex positions equal to within a
small tolerance.

Inset also fixes four things that the isomorphism test does not see:

- the storage order of the vertices, edges and faces;
- the two stored ends of each edge, first and second;
- the first corner of each wall and the way round it runs;
- the order of `faces.out`, which is the storage order of the walls.

For a region inset the rules are in §1, §4.2, §4.4, §5.4 and §6.1. For an individual inset they
are in §10.4. Compare the two meshes slot by slot to test them, once on a mesh with freed
slots.

Strong A/B cases to cover:

- Single quad face selected in a 3×3 grid (the canonical centre-inset case).
- Selected region with one face touching the mesh boundary, with and
  without `use_boundary`.
- Triangle strip with the middle triangle selected (sharp corner test).
- Selected ring around a hole (multi-component boundary test).
- Two non-adjacent selected faces (multi-region test).
- One face of a non-manifold T-junction selected (mixed-radial with one
  tagged side, multi untagged).
- Two adjacent faces of a non-manifold T-junction selected at the same
  T-edge (mixed-radial with two tagged sides — the operator-declines case).
- All seven of the offset-parameter axis flips (`thickness`, `depth`,
  `use_even_offset`, `use_relative_offset`, `use_edge_rail`,
  `use_interpolate`, `use_boundary`, `use_outset`) on a representative
  cube/grid fixture.
- A face with a UV layer and `use_interpolate` on, to exercise the loop
  customdata merge step.
- `thickness == 0` and `thickness == 0 && depth != 0` degenerate paths.
