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

## 5.1.1 Removing the original vertex — a loose-vertex free

Once every incident face has been re-stitched onto ring verts (§6.1) and the cap
(if any) is built, the original vertex `v` is **loose**: no loop references it and
no edge remains incident to it (each original incident edge was re-pointed to its
ring vert in §6). Removing it is therefore *not* an Euler join — it is neither
JEKV (which requires `v` to have degree exactly two) nor JVKE / edge collapse
(which removes a vertex *together with* one of its still-incident edges). What is
needed is a bare **free-of-loose-vertex** primitive: drop a vertex that already
has an empty disk cycle, with no edge or face surgery to perform.

The radial-edge guide's Euler-operator set
([`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §8) does **not**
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
