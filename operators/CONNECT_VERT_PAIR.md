# Connect Vert Pair

This document describes the **connect-vert-pair** operation: the "join two
specific vertices with a cut that crosses whatever faces lie between them"
tool. It is the operator behind the editor's "Vertex → Connect Vertex Path"
when *exactly two* verts are selected and they do **not** already share a
single face — the case where a straight chord between them would have to cross
one or more intervening faces (and split each one) to reach its target.

It is a close cousin of, and ultimately *delegates to*,
[`CONNECT_VERTS.md`](CONNECT_VERTS.md). Where connect-verts is purely **local
to each face** — it only ever draws a chord between two corners of *one shared
face* — connect-vert-pair is a **path-finding** operator. It first discovers a
route from one input vert to the other that threads across a strip of adjacent
faces, *inserts a vertex everywhere that route crosses an edge*, and only then
hands the whole set of route verts to connect-verts to do the actual cutting.
The novelty of this operator is entirely in the **route search and the
edge-splitting that prepares the cut**; the cut itself is connect-verts'
machinery, unchanged.

```
   connect-verts:                  connect-vert-pair:

   a* ___________ b*               a* ___________________
     |          /|                   |     |     |       |   the route crosses
     |  one    / |                   |     |     |       |   two shared edges;
     |  face  /  |                   |     m1    m2      |   a vert (m1, m2) is
     |   ↓   /   |                 a*•~~~~~•~~~~~•~~~~~~~•b* inserted on each,
     |      /    |                   |     |     |       |   then the per-face
     |     /     |                   |     ↓     ↓       |   chords are drawn
     |    /______|                   |_____|_____|_______|   by connect-verts
     |  c        d
   a chord {a,b} inside        a path a* → m1 → m2 → b* across
   the one shared face          three faces, splitting two edges
```

The driving distinction from connect-verts: the two input verts need **not**
share a face. They may be separated by an arbitrary strip of faces, and the
operator finds the shortest run of cuts that joins them. When the two verts
*do* already share a face, the route the search finds is the trivial one (the
two verts, no intervening edge), and the operator degenerates to exactly the
single connect-verts chord between them (§7).

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `verts` | vert set | (required) | The two endpoint verts to connect. The slot **must contain exactly two** verts (§3.1); any other count is a no-op failure. |
| `verts_exclude` | vert set | empty | Verts the route may not pass *through*. A path is forbidden from stepping onto an excluded vert; it routes around them. The editor uses this to keep the cut off pinned/hidden verts. |
| `faces_exclude` | face set | empty | Faces the route may not cross, and that the subsequent connect-verts pass must never split. Tagged faces are invisible to both the search (§4) and the cut (§6). |

The operator emits one output buffer:

- `edges.out` — the edges that connect the two verts. This is **forwarded
  verbatim** from the connect-verts sub-pass (§6): it is connect-verts'
  `edges.out` slot ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §7), copied out of
  the sub-operator. It therefore carries both the newly-cut chord edges and
  any pre-existing edges already joining two route verts.

Note what is **not** a parameter, by contrast with connect-verts:

- No `check_degenerate` flag. Connect-vert-pair *always* asks its
  connect-verts sub-pass to run with `check_degenerate = true` (§6) — the
  route may be geometrically delicate, so the legality gate is always on.
- No selection of more than two verts. The multi-vert, per-face, "draw all
  the chords between my selected corners" job is connect-verts' (this operator
  is strictly the two-endpoint path form).

---

## 2. The two phases

The operator runs in two clearly separated phases:

1. **Route phase (§3–§5).** Find a shortest path from input vert *A* to input
   vert *B* through the mesh, where the path is constrained to follow a single
   *cutting plane* fitted to the two verts. The path is a sequence of mesh
   elements — existing verts it lands on, and edges it crosses. Wherever the
   path crosses an edge, the operator **splits that edge** to introduce a new
   vertex at the crossing point. Every vertex the path touches (the two
   endpoints, the verts it landed on, and the freshly-split crossing verts) is
   tagged into a "route vert" set.

2. **Cut phase (§6).** Hand the route-vert set to the connect-verts operator
   ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)) with `check_degenerate = true` and
   the same `faces_exclude`. Connect-verts does the rest: for each face the
   route crosses, the two route verts on that face's boundary are now corners
   of it (because the crossings were split into verts), and connect-verts draws
   the chord between them, splitting the face. The route's straight run across
   a strip of faces thus becomes a run of per-face chords.

The split between the phases is the key to the design: connect-vert-pair never
implements face-cutting itself. It only ever *creates the verts that make the
cut a connect-verts problem*, then delegates. All the subtle per-face anchor
pairing, the optimal/legal filters, the edge-reuse and duplicate-face handling
([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §4–§6) are inherited wholesale.

The net topology delta:

- **+k verts**, one per edge the route crosses (each crossing is an edge
  split — [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1,
  split-edge-make-vert). A route segment that runs vert-to-vert across a face
  (landing on existing corners) adds no vert for that segment.
- **+m faces and +m edges**, where `m` is the number of faces connect-verts
  ends up chording (one chord per crossed face — §6).
- The two input verts are never moved or deleted; the route-crossing verts are
  brand new.

---

## 3. Setup and the failure gate

### 3.1 Exactly-two-verts gate

The operator first checks the `verts` slot length. If it is **not exactly 2**,
the operator is a no-op failure: it produces no cut and an empty `edges.out`.
Likewise if either of the two named verts is null. There is no "connect three
verts in a path" mode here — that is the multi-vert connect-verts operator's
job. Let *A* and *B* denote the two input verts (in slot order; *A* is the
search source, *B* the target).

### 3.2 Exclusion tagging

Before the search, the operator tags:

- every `faces_exclude` face with a FACE_EXCLUDE mark (the search refuses to
  cross such faces, and they are forwarded to connect-verts' own
  `faces_exclude`);
- every `verts_exclude` vert with a VERT_EXCLUDE mark (the search refuses to
  step onto such verts).

These marks live on the operator's transient flag layer
([`../BMESH.md`](../BMESH.md) §3) and are cleared when the operator finishes.

### 3.3 The cutting plane

The route is not free to wander the mesh arbitrarily — it is confined to a
**cutting plane** fitted to *A*, *B*, and the local surface orientation. The
plane is built so that:

- it **contains the line** through *A* and *B* (so both endpoints lie exactly
  on it), and
- its in-surface direction is chosen from the two verts' normals, so the plane
  tends to lie *along the surface* between them rather than slicing steeply
  through it.

Concretely, an orthonormal basis is constructed with:

- one axis along the **A→B direction** (the segment direction, normalised);
- a second axis built from the **stored vertex normals** of *A* and *B*. Remove
  from each normal its component along the segment and keep the remainders at
  their reduced lengths. If the two remainders have a negative dot product,
  negate *B*'s. Add them and normalise. Because the remainders are summed
  before normalising, a normal lying close to the segment leaves a short
  remainder and carries little weight, and the sign check keeps normals from
  faces wound in opposite directions from cancelling;
- the third axis as the cross product of the first two.

The vertex normals are the stored `v.no` values as the caller left them, and the
fallback below reads the incident faces' stored normals. The operator recomputes
neither ([`../BMESH.md`](../BMESH.md) §11.3). The axis uses the angle-weighted
vertex normal of [`../BMESH.md`](../BMESH.md) §11.2.1, not an unweighted sum of
the incident face normals. With every stored normal zero, the first fallback
below finds no usable face direction and the plane comes from the last
resort.

This basis defines a plane whose normal is the **third (cross-product) axis**;
the segment A→B lies in the plane. The plane's signed offset (`axis_sep`) is
the projection of *A*'s position onto that normal — and because *B* lies on the
same plane, the projection of *B* gives the same offset to within tolerance.

Two degenerate cases need a fallback:

- **Normals directly opposite (or zero).** When the projected normals cancel,
  the cross product collapses. The operator then picks, for each of *A* and
  *B*, the *incident face whose plane is most nearly aligned with the A→B
  direction* (the loop whose face normal, with the segment direction projected
  into the face plane, gives the highest alignment), and uses the better of the
  two as the in-surface direction.
- **Still degenerate (e.g. an isolated edge with no faces).** As a last
  resort, let `d` be the unit segment direction. The second axis becomes
  `normalize(ortho(d))`, with `ortho` the closed-form orthogonal pick of
  [`../BMESH.md`](../BMESH.md) §10.1.1, and the third axis is the normalised
  cross product of `d` with it. The route then runs in that plane; on a flat
  strip this is harmless because every candidate crossing lies on the segment
  anyway.

The plane matters because it makes the search **deterministic and
geometric**: at each step the operator only considers stepping onto elements
that the plane *intersects*, and it measures path length by true 3D distance
along the plane. Two candidate routes of the same hop-count are distinguished
by their geometric length, so the search returns the *shortest* route, not just
*a* route.

A signed side-test against the plane classifies a point as on the negative
side, on the plane (within `CONNECT_EPS` tolerance), or on the positive side.
An **edge crosses the plane** iff its two endpoints sit on strictly opposite
sides; a **vert lies on the plane** iff its side-test is within tolerance. The
crossing point on a crossing edge is the linear interpolation between the
endpoints by the ratio of their absolute plane distances (§5.3).

---

## 4. The route search

The route is found by a **shortest-path search** over partial paths, ordered by
accumulated 3D length — a Dijkstra/A\*-flavoured frontier expansion with a
priority queue (a min-heap) keyed on path length. Each heap entry is a *partial
path state*: a chain of the elements walked so far (verts landed on and edges
crossed), plus the running length and the last point reached.

### 4.1 States and the touched-once rule

A path state is a linked chain of **links**, each recording one mesh element
(an edge crossed or a vert landed on) and the element it was reached *from* (the
edge or face it came through). The search starts with a single state holding
just *A*.

The single most important invariant is **touch each element at most once**:
whenever a state extends onto an element, that element is marked TOUCHED, and no
state — present or future — may step onto a TOUCHED element again. Without this
rule a face with a vert that lies on the plane more than once (a self-touching
boundary) would let the search loop forever. With it, the search is finite: it
can visit each edge and vert at most once across all states.

(The touched-once rule is shared across *all* live states, not per-state. This
is a deliberate simplification: it can in principle prune a route that a
per-state rule would have found, but in exchange the search always terminates,
and the pruned cases are pathological self-touching configurations the tool is
not expected to handle.)

### 4.2 Stepping a state

Popping the shortest state from the heap, the operator expands it from its last
element:

- **If the last element is a vert `v`:** the operator looks at every face
  incident to `v` (skipping FACE_EXCLUDE faces and the face it arrived
  through) and, on each, finds the plane crossings on that face's *other*
  edges and the plane-coincident *other* verts (§4.3). It also walks `v`'s
  incident **edges** directly: if an edge's far endpoint is itself on the plane
  (and not excluded, not touched), that far vert is a candidate step — this is
  how the route walks *along* an on-plane edge from one corner to the next
  without needing to cross a face interior.

- **If the last element is an edge `e`** (the route is mid-crossing): the
  operator looks at both faces of `e` (skipping the one it arrived through and
  any FACE_EXCLUDE face) and, on each, finds the plane crossings on the face's
  *remaining* edges and the plane-coincident remaining verts (§4.3). This is
  how the route continues across the next face after cutting through `e`.

Each candidate step that survives the filters spawns a *new* state (a copy of
the current one extended by the new link), inserted into the heap keyed on its
updated length. The original state may itself be extended in place by its first
surviving candidate, so that branching costs one fresh state per *additional*
candidate.

### 4.3 The closest-in-both-directions rule

When the search looks at a face it is crossing, several of that face's edges
and verts may lie on the plane. Naively taking the single *closest* crossing is
wrong: the closest one might be a dead-end (a spur off the true route), and
committing to it would strand the search. The fix is to keep, per face, the
**closest crossing in each of the two directions** along the plane:

- The first crossing found on the face establishes a reference direction.
- A later crossing aligned with that direction updates the "forward" best (if
  closer); a crossing opposed to it updates the "backward" best.
- Both bests (forward and backward) are then taken as candidate steps.

This guarantees the search can always continue *through* a face rather than
doubling back into a pocket, by keeping the option that heads onward as well as
the one that heads back. It is what lets the route traverse a non-convex face
correctly — the straight-line-closest crossing on a concave face can be on the
wrong side of a notch.

### 4.4 Termination

The search runs until either:

- **The target *B* is popped from the heap as a state's last element** — the
  shortest route is found. Because the heap is ordered by length and *B* was
  reached by the just-popped (shortest) state, no other live state can yield a
  shorter route to *B*, so the search stops immediately and that state is the
  winner. (The pop is checked *before* the state is expanded: reaching *B* ends
  the search.)
- **The heap empties without ever popping *B*** — no route exists within the
  cutting plane (the verts are in disconnected components, or every route is
  blocked by exclusions). The operator then makes **no cut at all** (§7).

---

## 5. Realising the route as verts

Once the winning state is in hand, its link chain is walked from *B* back to
*A*. Each link is one of:

### 5.1 A vert the route landed on

The route passed exactly through an existing vert (a face corner that lay on
the plane, or *A* / *B* themselves). Nothing is created; the vert is simply
tagged into the **route-vert set** (the VERT_OUT mark that connect-verts will
later consume — §6).

### 5.2 An edge the route crossed

The route crossed the interior of an edge `e`. The operator **splits `e` at the
crossing point** with the split-edge-make-vert Euler operator
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1): the edge is
divided into two, and a brand-new vertex is inserted at the crossing. That new
vertex is tagged into the route-vert set. The split is the *only* topology
connect-vert-pair creates directly; everything else is delegated.

The walk runs from *B* to *A*, so the crossing nearest *B* is split first and its
vertex and edge are stored first.

### 5.3 The crossing point

For a crossed edge with endpoints `p` and `q`, the crossing point is the linear
interpolation `lerp(p, q, t)` where `t = |dist(p)| / (|dist(p)| + |dist(q)|)`
and `dist(·)` is the signed plane distance (§3.3). When both distances are
within tolerance of zero (a degenerate near-on-plane edge) the midpoint
(`t = 0.5`) is used. The split places the new vert exactly at this point so
that the subsequent connect-verts chord runs straight along the route.

`p` is the edge's first stored endpoint, whichever way the route runs, and the
split is measured from it. In a layer whose type does not interpolate the new vert
therefore copies `p`, unless `t` is 1 or rounds to 1, where it copies `q`
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1).

After this walk, the two input verts *A* and *B* are explicitly added to the
route-vert set as well (they are always endpoints of the cut, whether or not
the chain recorded them as interior links).

---

## 6. The cut: delegating to connect-verts

With the route realised as a set of route verts — *A*, *B*, every existing vert
the route landed on, and every freshly-split crossing vert — the operator
hands that set to **connect-verts**
([`CONNECT_VERTS.md`](CONNECT_VERTS.md)) with:

- `verts` = the route-vert set, in the order the mesh stores its vertices and not in
  route order,
- `faces_exclude` = the same faces the caller excluded (forwarded so
  connect-verts will not split a protected face either),
- `check_degenerate = true` (always — the route geometry may be delicate, so
  the legality gate is always on, §1).

The order of `verts` shows in the result. It is the order in which connect-verts
collects faces, and it cuts the face collected last first
([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §3.1). That decides which chords and new faces
are stored first. Take a row of three quads `F0`, `F1`, `F2`, and a route from vertex 0
on `F0` to vertex 7 on `F2` that crosses both shared edges. The crossing nearest vertex
7 becomes vertex 8 and the other one vertex 9. The order is 0, 7, 8, 9, which collects
`F0`, `F2`, `F1`. The chords are made as `8`–`9`, `7`–`8`, `0`–`9`.

Why does this Just Work? Because the route was constructed so that **each face
the route crosses now has exactly two route verts on its boundary**: the two
points where the route entered and left that face. The entry/exit points were
either existing corners (tagged in §5.1) or freshly split crossing verts (§5.2)
— in both cases they are now *corners of the face*. Connect-verts, scanning
each candidate face, finds those two tagged corners as a non-adjacent anchor
pair and draws the single chord between them
([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §4.2), splitting the face. Run across
the whole strip, this turns the route into a clean run of per-face chords —
the cut.

Everything connect-verts handles, connect-vert-pair therefore inherits for
free:

- **The single face-split (SFME) primitive** per chorded face
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3) — the same
  primitive connect-verts and dissolve's `use_face_split` pre-pass stand on.
- **The legality filter** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §5.2), because
  `check_degenerate` is on: a route segment whose chord fails it is dropped, as most
  chords that leave a concave face do.
- **Edge-reuse and deferred duplicate-face cleanup**
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.2/§6.3): if a route's two corners
  on a face were already joined by an interior edge, connect-verts reuses it.
- **The `edges.out` set semantics** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)
  §7): connect-vert-pair copies the sub-operator's `edges.out` to its own
  output slot, unchanged.
- **A chord that cannot be cut** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.4).
  Connect-vert-pair does not check the sub-operator for an error. It copies
  `edges.out` and ends normally. The edges the route split stay split, the error stays
  raised, and connect-vert-pair adds none of its own.

  A call can reach this. The face `(d, t, p, d, q, s)` has `s`, `d` and `t` in line.
  The route from `s` to `t` runs along the sides `s`–`d` and `d`–`t`, so all three are
  given to connect-verts. The chord from `t` to the second `d` is looked up at the
  first, next to `t`, and refused. Only the two sides are reported.

The crossing-vert *positions* are connect-vert-pair's contribution (they lie on
the cutting plane along the A→B run); the cutting itself is connect-verts'.

---

## 7. Edge cases

- **The two verts already share a face.** The search's shortest route is the
  trivial one — *A* and *B* with no edge crossed between them (they are both
  corners of one face, both on the plane through them). No edge is split; the
  route-vert set is just `{A, B}`, and connect-verts draws the single chord
  between them, splitting the one shared face. Connect-vert-pair reduces
  *exactly* to one connect-verts chord — identical to selecting *A* and *B* and
  running connect-verts directly.

- **The two verts are already adjacent (share an edge).** The route is the two
  verts joined by their existing edge; no face is crossed. On a shared face that
  visits each of the two once and has that edge on its boundary, connect-verts finds the
  pair adjacent and draws **no** chord
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §4.2 adjacency suppression); the
  existing edge is reported in `edges.out`. If every shared face is like that, the
  topology does not change. On a face that visits one of them twice, connect-verts also
  pairs the other with the visit it is not next to, and the two visits with each other.
  The second pair has no defined result if it is reached
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.4).

- **The same vert twice.** If both slot entries are the same vert, the source
  equals the target; the search finds it immediately, the route-vert set is a
  single vert, and connect-verts has no pair to chord. No-op.

- **No route exists.** The two verts are in disconnected components, or every
  in-plane route is blocked by `faces_exclude` / `verts_exclude`. The search
  empties its heap without reaching *B*, the operator makes **no cut**, and
  `edges.out` is empty. The mesh is unchanged.

- **Route across a strip of quads.** The canonical multi-face case: a grid
  where *A* and *B* are on opposite sides of a run of faces. The route crosses
  the shared edges between them, splits each into a midpoint vert, and
  connect-verts chords each face — producing a continuous straight cut across
  the strip (the worked example of §2).

- **Route through an existing interior vert.** When a route vert the search
  lands on is an existing corner of two consecutive faces, no split occurs
  there (§5.1); connect-verts simply uses that corner as the shared anchor for
  both faces' chords.

- **Excluded face on the only route.** If the lone route between *A* and *B*
  must cross a FACE_EXCLUDE face, the search refuses that step and (finding no
  alternative) empties the heap → no cut. The exclusion is honoured even at the
  cost of producing nothing.

- **Excluded vert on the route.** A VERT_EXCLUDE vert is never stepped onto; the
  search routes around it if it can, or fails if it cannot.

- **Concave intervening face.** The `closest-in-both-directions` rule (§4.3)
  lets the route traverse a concave face without doubling into a notch, and the
  always-on `check_degenerate` (§6) makes connect-verts drop any resulting
  chord that fails the legality rule of [`CONNECT_VERTS.md`](CONNECT_VERTS.md)
  §5.2. The route is then not cut on that face.

- **Non-planar strip.** The cutting plane (§3.3) is fitted once to the two
  endpoints and their normals; on a strongly curved strip the plane may not
  pass cleanly through every intervening face. The search still finds a route
  while the faces' edges keep crossing the plane; where curvature carries a
  face entirely off the plane the route cannot continue and the search fails.
  This is the geometric limit of the single-plane model — the tool is built for
  routes that stay reasonably near one plane.

- **Wire / isolated input.** A wire edge whose far endpoint is *B* and lies on
  the plane is walked directly (§4.2, the vert-edge step) — the route can run
  along wire. An isolated input vert with no incident faces or edges yields an
  immediately-empty frontier → no route → no cut.

---

## 8. Implementation pseudocode

```rust
fn connect_vert_pair(mesh: &mut Mesh, params: ConnectVertPairParams) -> EdgesOut {
    // §3.1 — exactly-two gate.
    if params.verts.len() != 2 {
        return EdgesOut::empty();
    }
    let (a, b) = (params.verts[0], params.verts[1]);
    if a.is_null() || b.is_null() {
        return EdgesOut::empty();
    }

    // §3.2 — exclusion tags.
    for &f in &params.faces_exclude { mark_face_exclude(mesh, f); }
    for &v in &params.verts_exclude { mark_vert_exclude(mesh, v); }

    // §3.3 — fit the cutting plane to A, B and their normals.
    let plane = fit_cutting_plane(mesh, a, b);

    // §4 — shortest-path search over partial routes, keyed on 3D length.
    let mut heap = MinHeap::new();
    heap.push(PathState::start(a, plane.dist_of(mesh, a)));
    let mut best: Option<PathState> = None;
    while let Some(state) = heap.pop_shortest() {
        if state.last_element() == Element::Vert(b) {
            best = Some(state); // §4.4 — target reached, shortest wins
            break;
        }
        step_state(mesh, &plane, &mut heap, state); // §4.2 / §4.3
    }

    // §4.4 — no route: no cut.
    let Some(route) = best else {
        clear_marks(mesh);
        return EdgesOut::empty();
    };

    // §5 — realise the route as verts (split crossed edges).
    let mut route_verts: VertSet = VertSet::new();
    for link in route.links_from_b_to_a() {
        match link.element {
            Element::Vert(v) => mark_route_vert(mesh, v, &mut route_verts), // §5.1
            Element::Edge(e) => {
                let t = plane.crossing_fraction(mesh, e);                   // §5.3
                let v_new = split_edge_make_vert(mesh, e, t);               // §5.2
                mark_route_vert(mesh, v_new, &mut route_verts);
            }
        }
    }
    mark_route_vert(mesh, a, &mut route_verts);
    mark_route_vert(mesh, b, &mut route_verts);

    // §6 — delegate the cut to connect-verts.
    let edges_out = connect_verts(mesh, ConnectVertsParams {
        verts: route_verts.in_storage_order(mesh), // not route order (§6)
        faces_exclude: params.faces_exclude.clone(),
        check_degenerate: true, // always on for the pair form
    });

    clear_marks(mesh);
    edges_out // §1 / §6 — forwarded verbatim
}
```

The Euler-operator inventory:

- **SEMV** (`bmesh_kernel_split_edge_make_vert`, via `BM_edge_split`) — one
  call per edge the route crosses (§5.2). The *only* topology
  connect-vert-pair creates on its own.
- Everything else — the face splits, the edge-reuse, the deferred
  duplicate-face cleanup — is the connect-verts sub-pass (§6) and is documented
  in [`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6/§9.

No vertex merge, no dissolve, no face kill outside connect-verts' own §6.3
cleanup: connect-vert-pair is strictly additive (verts at crossings, then
chords).

---

## 9. Complexity

Let the route touch `R` faces and cross `C` edges (so `C ≤ R`), and let the
strip the search explores have `E` edges and `V` verts within the cutting
plane's reach.

- **Route search (§4):** the touched-once rule (§4.1) bounds the total work at
  O(`E + V`) element visits; the heap operations add a log factor, giving
  O((`E + V`) log(`E + V`)) worst case. In practice the frontier stays small —
  the plane restriction prunes most of the mesh — so it behaves like a thin
  corridor walk.
- **Route realisation (§5):** O(`C`) edge splits, each O(1) plus the per-loop
  customdata transfer the split performs.
- **Cut (§6):** the connect-verts sub-pass over `R` candidate faces with two
  anchors each — O(`R`) face-splits plus connect-verts' per-face pairing /
  legality cost ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §10).

Total: dominated by the route search on a large mesh (the corridor walk) and by
the per-loop customdata transfer of the `C` splits + `R` chords on a face
carrying UVs / colours.

---

## 10. Equivalence and testing

Two connect-vert-pair implementations are compatible if, for every input mesh
and vert pair, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **`edges.out` enumeration order** — a set, forwarded from connect-verts (§6,
  [`CONNECT_VERTS.md`](CONNECT_VERTS.md) §7); the canonical comparison ignores
  it and compares the resulting mesh.

- **Crossing-vert positions** — the new verts lie on the cutting plane at the
  computed crossing fractions (§5.3); two implementations must compute the same
  plane (§3.3) and the same crossing fractions to land coincident verts (within
  the comparison's float tolerance).

- **Sub-face customdata identity** — inherited from connect-verts' SFME
  customdata convention ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §11); pinning it
  requires per-face / per-loop customdata on the source faces and matching the
  route order between implementations.

There is one subtlety unique to this operator: **the route the search returns
must match** for the meshes to coincide. The route is determined by the cutting
plane (§3.3), the closest-in-both-directions tie-handling (§4.3), and the
shortest-length termination (§4.4). On a symmetric strip several equal-length
routes may exist; an implementation must reproduce the same tie-break (the
direction-bucketing of §4.3 and the heap's pop order) to land the *same* route,
or the two meshes will differ in *which* faces were chorded even though both are
valid cuts. Tests should therefore prefer **geometrically asymmetric** strips
where the shortest route is unique, so the route is not a tie and the canonical
comparison is unambiguous.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Two verts sharing one face → degenerates to a single chord.** A `quad`
  with verts 0 and 2 (the diagonal). The route is trivial; the result is one
  face-split along the 0-2 diagonal — identical to connect-verts on the same
  pair, and to one `face_split`. Pins the §7 share-a-face degeneracy.

- **Two verts across a strip of faces → multi-face cut.** A `grid_3x3_faces`
  (or a `two_quads_shared_edge`) with the two endpoint verts on opposite ends
  of a run of faces. The route crosses the shared edge(s), splits each, and
  connect-verts chords each face — a straight cut across the strip. Pins the
  §2 / §5 / §6 multi-face path.

- **Two adjacent verts → no cut.** Endpoints joined by an existing edge; the
  route crosses no face and connect-verts' adjacency suppression draws no chord
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §4.2). Pins the §7 already-adjacent
  no-op.

- **No route (disconnected) → no cut.** Two verts in separate components (e.g.
  two disjoint quads): the search fails and the mesh is unchanged. Pins §4.4 /
  §7 failure.

- **`faces_exclude` blocks the route.** A strip whose only route crosses an
  excluded face → no cut; contrast with the same strip and an empty
  `faces_exclude` → the cut fires. The blocks/contrast pair pins the §3.2 /
  §4.2 exclusion routing.

The shared-face-degeneracy case and the strip case together exercise the two
defining axes of connect-vert-pair: the single-chord delegation it shares with
connect-verts, and the multi-face route search + edge-splitting that is unique
to this operator.

---

## 11. Relationship to neighbouring operators

- **`connect_verts`** ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)) is the operator
  connect-vert-pair *delegates the actual cut to* (§6). Connect-verts is the
  per-face, multi-vert, "draw chords between selected corners of one shared
  face" form; connect-vert-pair is the two-endpoint, path-finding form that
  *creates the verts* making the route a connect-verts problem and then calls
  it. When the two input verts already share a face, connect-vert-pair reduces
  to exactly one connect-verts chord (§7). The two share the **face-split
  (SFME)** primitive and connect-verts'
  ([`CONNECT_VERTS.md`](CONNECT_VERTS.md)) entire §4–§6 cutting machinery.

- **`bisect_plane`** ([`BISECT_PLANE.md`](BISECT_PLANE.md)) is the other
  plane-driven cutter: it slices the *whole mesh* by an explicit caller-given
  plane, cutting every straddling edge and splitting every straddling face.
  Connect-vert-pair is the *targeted* counterpart — the plane is *fitted* to
  two chosen endpoints (§3.3) and only the shortest in-plane *route* between
  them is cut, not the whole intersection. Both split straddling edges at the
  plane-crossing point and both split the faces along the seam; bisect-plane
  does it globally and unconditionally, connect-vert-pair does it along a single
  searched corridor. They share the edge-split-at-crossing primitive
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.1) and the
  signed-plane side test.

- **`connect_verts_concave` / `connect_verts_nonplanar`** are the sibling
  *face-set-driven* forms (split concave / non-planar faces along an
  automatically chosen diagonal). They share the connect-verts family name and
  the goal of adding interior face edges, but — unlike connect-vert-pair — they
  do **not** drive connect-verts' cutting machinery. `connect_verts_concave`
  ([`CONNECT_VERTS_CONCAVE.md`](CONNECT_VERTS_CONCAVE.md)) instead **fully
  triangulates** each concave face and then **merges the surplus triangles back**
  with the Join-Face-Kill-Edge Euler operator wherever convexity is preserved
  (triangulate + JFKE). `connect_verts_nonplanar` is the non-planar counterpart
  and is not yet documented.
