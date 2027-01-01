# 5. Building the ring and the cap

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
        ring.push(new_vertex_from(mesh, pos, v)); // copies v's attributes (§5.2.1 step 1)
    }

    // 3. Close the corner with a cap face over the WHOLE ring. This is NOT
    //    gated on the fan being closed: a boundary corner and even a face-less
    //    wire star are capped just the same (§6.2). The only gate is n >= 3 —
    //    an n-gon over two corners is not a face (§2.3).
    //
    //    The cap creates every ring edge, (r_(n-1), r_0) first. The faces
    //    re-stitched in step 4 use these edges and create no second one.
    if n >= 3 {
        let mut cap_edges = Vec::with_capacity(n);
        cap_edges.push(edge_create(mesh, ring[n - 1], ring[0]));
        for i in 0..n - 1 {
            cap_edges.push(edge_create(mesh, ring[i], ring[i + 1]));
        }
        cap_edges.rotate_left(1); // cap_edges[i] is (r_i, r_(i+1))
        // The ring's own order IS the cap's loop order: the cap walks
        // r_0 -> r_1 -> ... -> r_(n-1), WITH the disk order (§5.1). Do not
        // reverse it "to face the other way" — that is the inward-cap bug.
        make_cap_face_over_edges(mesh, &ring, &cap_edges);
    } else if incident_faces_in_order(mesh, v).is_empty() {
        // n == 2 and no face: no cap, and no re-stitch that would create the
        // ring edge, so it is created here (§6.2.1).
        edge_create(mesh, ring[0], ring[1]);
    }

    // 4. Re-stitch every incident face: replace its `v` corner with the two
    //    ring verts of that face's two bounding edges (§6.1). Its side
    //    (r_i, r_(i+1)) is a ring edge the cap has already created. With n == 2
    //    there is no cap, and the face creates it.
    //
    //    With several beveled vertices, every cap in the mesh is built before
    //    the first face is re-stitched, and the original faces are all killed
    //    after the last one (§6.3.1).
    for f_i in incident_faces_in_order(mesh, v) {
        restitch_face_corner(mesh, f_i, v, &edges, &ring); // §6.1
    }

    // 4b. PHASE D — re-attach the wires.
    //
    //    Rebuilding a face creates the edges that replace its original ones
    //    (step 4). A WIRE spoke has no face, so nothing has replaced it yet.
    //    Create an edge from its own ring vert to its far end that copies the
    //    attributes of the wire (§8.3.0.4; in vertex mode the ring vert is the
    //    one that lies on the wire).
    //
    //    THIS MUST RUN BEFORE STEP 5, which kills every edge still on `v`,
    //    the original wires among them. A wire may need a ring at BOTH ends,
    //    so with several beveled vertices steps 4b and 5 are passes over all
    //    of them (§6.3.1).
    for &e in &edges {
        if is_wire(mesh, e) {
            let far = other_endpoint(mesh, e, v);
            edge_create_from(mesh, ring_vert_of(&edges, &ring, e), far, /* attrs */ e);
        }
    }

    // 5. Kill the edges still on `v`, then `v` (§5.1.1). They are its original
    //    edges. The original faces are gone by now (§6.3.1), so none has a face.
    for e in disk_edges_from_anchor(mesh, v) {
        edge_kill(mesh, e);
    }
    vertex_free(mesh, v);
}
```

## 5.1 Ring order and cap winding

The ring verts are emitted in the **disk order** of the incident edges around
`v` — the interleaved edge/face fan of §3.2, *constructed* by the winding walk of
§7.6.2 rather than read off the stored disk cycle of
[`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §4.2 (which supplies
the incident-edge *set*, not an orientation). The cap face's boundary loop is that same ring, wound so the cap's
geometric normal agrees with the original corner's outward direction — i.e. the
cap faces the way the removed vertex's surrounding faces faced. Concretely, the
cap is wound the **opposite** way the incident faces traverse the ring verts, so
that the cap and the incident faces share each ring edge with consistent
(opposite-direction) loop traversal — the manifold condition that each shared
ring edge ends with a radial count of exactly 2
([`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §6.2). Getting this
winding wrong flips the cap normal and breaks the manifold; it is the single
most error-prone step of the foundational case.

> **"Wind it against the rebuilt face across the edge they share" is a
> *consequence* here, not the definition — and it has a blind spot.** It settles
> the cap because the cap does share a chamfer edge with each rebuilt face. A new
> face that shares **no** edge with any rebuilt original has no such handle, and
> the operator does emit one: the edge strip over an inconsistently-wound flank
> pair **whose two endpoints collapse *opposite* flanks** — the tied-vote twist
> — whose two rails then belong to neither rebuilt flank (§7.8.3's crack). Note
> the qualifier: inconsistent winding *alone* does not remove the anchor. In the
> decisive-vote regime, and in the tied-vote case where both ends happen to
> collapse the *same* flank, each rebuilt flank's strip-side pair still **is**
> one of the strip's rails — the strip and the untouched flank share one edge
> element, and the derivation has its input as usual (§7.8.3). The **twisted**
> strip's winding is fixed instead by a neighbour-free combinatorial rule over the
> endpoints' side labels — §7.8.3, "The strip's absolute winding". Any
> implementation whose face orientations are *derived* from an adjacent face
> rather than emitted from a stated cycle should check that subsection before
> assuming the derivation always has an input.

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
Each ring edge `(r_i, r_(i+1))` is created once, and the cap and the re-stitched face `f_i`
(§6.1) **share** it. The cap is built first, so it creates all `n` ring edges, the closing
edge `(r_(n-1), r_0)` before the others. Every face re-stitched later looks its edges up by
their two vertices and finds the ring edge there. Creating a second edge between the same two
vertices would leave two boundary edges where one edge with two faces belongs.

This is the same for every corner with a cap. What differs is only which ring edges get a
second face: every one on a closed fan, all but the gap steps on an open one (§6.2), and none on
a face-less wire star (§6.2.1). At valence 2 there is no cap, and the re-stitched face creates
the one ring edge.

## 5.1.1 Removing the original vertex

When `v` is removed, no loop uses it. Its original edges are still on it, without faces, and are
killed first (§6.3.1). No Euler join (JEKV, JVKE) is involved, and no edge or face of the result
changes.

Every edge that must outlast the bevel needs its replacement before this step. The re-stitch (§6)
creates the replacement of an edge with a face. It never sees a **wire** spoke (§7.2.1), so the
wires have a pass of their own (**phase D**, step 4b of the §5 pseudocode). Without it, this step
deletes the wire and leaves its far vertex loose. The pass may need a ring at the wire's **far**
end too, so it runs before **any** beveled vertex is removed.

In vertex mode the pass is simple: the wire **is** a ring member (§7.2.1's box), so it has a ring
vert of its own, which lies on the wire. Only an edge bevel needs the nearest-boundvert search of
§8.3.0.4, because it gives a wire no ring vert.
