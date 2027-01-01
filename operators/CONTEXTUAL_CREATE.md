# Contextual Create

This document describes the **contextual-create** operation: the "look at
whatever the caller selected and make the single most-appropriate piece of
geometry from it" tool. It is the kernel behind the editor's *make edge/face*
command (the **F** key). Unlike every operator that has one job, contextual
create is a **dispatcher**: it counts how many verts, edges, and faces the
selection contains and routes to one of several sub-behaviours — make an edge,
fill a loop or net with faces, dissolve a face region, or build an n-gon over a
loose vert cloud. The routing rules, their priority order, and the fall-through
between them are the whole substance of this chapter.

```
   two verts selected            a closed edge loop            a loose vert cloud
   -> make one edge              -> fill with one n-gon        -> make one n-gon

      o        o                    o___o                         o    o
                                   /     \                       o      o
      o - - - -o                  o       o     ===>  o###o        (sorted +
                                   \     /                          capped)
                                    o___o                       o      o
                                                                  o    o
```

The operator itself invents almost no geometry directly. For all its
face-making it **delegates** to existing fill operators —
[edge-net prepare](EDGENET_PREPARE.md), [edge-net fill](EDGENET_FILL.md),
[edgeloop fill](EDGELOOP_FILL.md), and [dissolve faces](DISSOLVE_FACES.md) —
and only two of its branches (the two-vert edge and the last-resort vert cloud)
touch the mesh with its own hands. This chapter documents the **dispatch logic
and the branch preconditions**; where a branch runs another operator it
cross-references that operator's chapter rather than re-deriving its internals.

---

## 1. Parameters

Contextual create has one mixed input buffer, two knobs, and two output
buffers:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `geom` | mixed vert/edge/face set | (required) | The selection to build from. The operator tags every element with an internal `NEW` flag and counts the three kinds separately into `totv` / `tote` / `totf` (§3). All routing decisions key off those three counts. |
| `mat_nr` | int | `0` | Material index stamped on faces this call **creates directly** or via the edge-net fill (the vert-cloud n-gon §10 and the edge-net caps §6). Not applied on the dissolve (§7) or edgeloop-fill (§8) paths — those inherit or leave defaults. |
| `use_smooth` | bool | `false` | Smooth header bit stamped on the same directly-created / edge-net-filled faces as `mat_nr`. |

Outputs:

| Output | Type | Contents |
|---|---|---|
| `faces.out` | face set | The face(s) the dispatch created — one n-gon for a filled loop / cloud, the merged face(s) for a dissolve, or empty when the dispatch only made an edge or was a no-op. |
| `edges.out` | edge set | **Only** the stand-alone edge created by the two-vert branch (§4). Edges created *incidentally* as the sides of a new face are **not** reported here — they belong to the face, not to a bare-edge result. |

The operator carries the `NORMALS_CALC` and `SELECT_FLUSH` type flags (it can
make faces, which need a normal and a flushed selection), plus the multires and
select-validate housekeeping flags common to the editing operators.

### 1.1 Contextual create is a dispatcher, not an algorithm

The single most important thing to internalise is that this operator has **no
geometry algorithm of its own beyond the routing**. Its body is a cascade of
`if` guards on `(totv, tote, totf)`; each guard either handles the selection and
**returns**, or (in two cases) does a small preparatory edit and **falls
through** to the next guard. A faithful implementation reproduces the *cascade*
— the exact guard predicates and their order — and defers the actual surgery to
the same sub-operators. Get the order wrong and a selection that should make a
face instead makes an edge, or vice versa.

The cascade, top to bottom (each is a full section below):

1. **Two-vert edge** (§4) — exactly two verts, nothing else → one edge, return.
2. **Isolated-vert closure** (§5) — an open edge chain plus one free vert →
   add two edges to fold the free vert in, then **fall through** to §6.
3. **Edge-net fill** (§6) — any edges present → prepare + fill; return if it
   made a face.
4. **Dissolve face region** (§7) — any faces present → dissolve; return if it
   merged anything.
5. **Edgeloop fill** (§8) — more than two edges present → edgeloop fill; return
   if it made a face.
6. **Select-history line** (§9) — **disabled** in the current source; an
   editor-history feature, not part of the kernel dispatch.
7. **Vert-cloud n-gon** (§10) — more than two verts and nothing earlier fired →
   sort the verts into a plane and cap them with one n-gon.

---

## 2. Structural picture

The operator's footprint depends entirely on which branch fires:

- **Additive of one edge** (§4, §5): the two-vert and isolated-vert-closure
  branches add edges between existing verts. No vert, no face. Every added edge
  uses a **no-duplicate** guarantee — if the two endpoints already share an
  edge, the existing one is reused rather than a parallel edge minted (the same
  guarantee [`EDGENET_PREPARE.md`](EDGENET_PREPARE.md) §5.3 relies on).
- **Additive of faces over a fixed vert set** (§6, §8, §10): the fill branches
  add faces (and, for the vert cloud, the boundary edges those faces need). No
  vert is ever created — every corner is an existing selected vert.
- **Subtractive of edges** (§7): the dissolve branch *removes* the interior
  edges between merged faces, replacing a face region with one larger face (see
  [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §2).
- **No-op**: a selection that matches no branch's precondition — zero or one
  vert, or a single face that dissolves to nothing — leaves the mesh unchanged
  (§11).

At most one branch per call creates or merges faces. Edges that §5 or edge-net
prepare (§6) added on the way stay in the mesh, whichever branch finishes and
even if none makes a face.

---

## 3. Phase 0 — count and flag the selection

Before any routing, the operator walks `geom` once, tags each element with an
internal `NEW` flag, and tallies `totv`, `tote`, `totf` — the number of
selected verts, edges, and faces respectively. Every downstream guard is a
predicate over that triple.

```rust
let (mut totv, mut tote, mut totf) = (0, 0, 0);
for el in geom {
    match el.kind() {
        Vert => { el.set_flag(NEW); totv += 1; }
        Edge => { el.set_flag(NEW); tote += 1; }
        Face => { el.set_flag(NEW); totf += 1; }
    }
}
```

The counts are of the **selection only** — an edge that happens to be incident
to two selected verts is *not* counted unless it, too, is in `geom`. This
matters for the §5 predicate, which compares `totv` against `tote` directly.

`geom` must list each element at most once. The operator counts entries and does
not check for repeats, so a repeated one is outside its contract. Given one
vertex twice, for example, §4 would join a vertex with no edges to itself, and
for any other vertex would report an edge it already has.

**Sub-operator buffers.** Each sub-operator's buffer is gathered from the mesh
just before that sub-operator runs. It holds every edge flagged `NEW` (for §7,
every face flagged `NEW`) in storage order ([`BMESH.md`](../BMESH.md) §3), not in
the order `geom` lists them. Edges added by §5 and by edge-net prepare are
flagged `NEW` too, and each is listed at its place in storage. A new edge that
refills a freed slot can therefore come before the selected edges.

---

## 4. Branch 1 — two verts make an edge

**Precondition:** `totv == 2 && tote == 0 && totf == 0` — exactly two verts
selected and nothing else.

**Action:** create a single edge joining the two selected verts, with the
no-duplicate guarantee (§2). Report it in `edges.out`. **Return** — this branch
is terminal.

```
   before                after
     o v_a               v_a o
                              \
                               \      <- new edge (v_a, v_b)
     o v_b                       o v_b
```

This is the make-edge half of the F-key. Note the asymmetry with the output
slots (§1): the new edge goes to `edges.out`, and `faces.out` stays empty. If
the two verts already share an edge, the no-duplicate guarantee reuses it; the
reused edge is still flagged into `edges.out`, so the slot names it even though
the mesh gained nothing (the same slot-vs-mesh subtlety as
[`EDGENET_PREPARE.md`](EDGENET_PREPARE.md) §6.1).

---

## 5. Branch 2 — an isolated vert closes an open chain

**Precondition:** `totf == 0 && totv >= 4 && totv == tote + 2`. The
"`totv == tote + 2`" count is the signature of *an open edge chain plus one
free-standing vertex*: a simple open chain of `k` verts has `k − 1` edges
(`totv == tote + 1`), and adding one isolated, edge-less vert bumps `totv` by
one without touching `tote`, giving `totv == tote + 2`.

This branch exists because the general edge-net path (§6, which runs edge-net
prepare) can bridge open **chains** but cannot fold in a vertex that touches no
selected edge — [edge-net prepare](EDGENET_PREPARE.md) only ever traces and
bridges chains, and an isolated vert is part of no chain. So contextual create
handles that one shape itself, *before* the edge-net path, by wiring the free
vert to both ends of the chain.

**The consistency scan.** The branch validates the shape by classifying each
selected vert by how many **selected** (`NEW`-flagged) edges touch it:

| Selected-edge count at vert | Role | Limit |
|---|---|---|
| `0` | the free-standing vert | at most **one** such vert |
| `1` | an open chain endpoint | at most **two** such verts |
| `2` | a chain interior vert | any number |
| `3` or more | a branch — **cancel the branch** | — |

If the scan finds more than one free vert, more than two endpoints, or any vert
of selected-degree 3+, the branch **does nothing** (it does not return — it just
skips its edit and lets the cascade continue to §6). Only when it finds exactly
one free vert `v_free` and two endpoints `v_a`, `v_b` does it act. The scan walks
the selected verts in input order, so `v_a` is the first chain endpoint it meets
and `v_b` the second.

**Action:** create two edges, `v_free–v_a` then `v_free–v_b` (each no-duplicate),
raising `tote` by two. Each new edge has `v_free` as its first endpoint and the
chain end as its second; a reused edge keeps its own order. That order fixes the
winding of the cap §6 builds across these edges
([`HOLES_FILL.md`](HOLES_FILL.md) §4.6). This closes the open chain-plus-vert into a single closed
loop. The branch then **falls through** — it does *not* return — so the now-closed
net is picked up by the edge-net path (§6), which caps it with one face.

[![Above, v4 stands alone to the left of the open chain v0–v1–v2–v3. Below, v4 connects to both v0 and v3.](../assets/illustrations/contextual-create-chain-light.webp)](../assets/illustrations/contextual-create-chain-light.webp)

*The two heavy wires close the chain through `v4`. The edge-net fill in §6 then caps the pentagon with one face.*

<details markdown>
<summary>Text diagram</summary>

```
   open chain v0-v1-v2-v3 (3 edges,             after adding v4-v3 and v4-v0
   left side v3-v0 absent) + free vert v4       (a closed pentagon net)

     v3 --------- v2                             v3 --------- v2
                  |                                /          |
     v4 *         |            ===>          v4 *             |
                  |                                \          |     (the two new
     v0 --------- v1                             v0 --------- v1     edges close it)
```

</details>

The closure of a symmetric configuration is deterministic in *which* two edges
are added (always `v_free` to each of the two endpoints), so there is no
tie-breaking ambiguity here — contrast the two-chain pairing heuristic of
[`EDGENET_PREPARE.md`](EDGENET_PREPARE.md) §5.2, which this branch does not use.

---

## 6. Branch 3 — edge-net prepare then fill

**Precondition:** `tote != 0` — any selected edges present (including the two
edges §5 may have just added).

**Action, two delegated steps:**

1. Run [edge-net prepare](EDGENET_PREPARE.md) over the `NEW`-flagged edges.
   Their order (§3) picks prepare's chain seeds, and so which chain is chain one
   and, for a chain of two or more edges, where it starts and ends. That sets
   each bridge's direction. It can also change how two chains are paired,
   unless their four ends are the corners of a flat convex quad with each
   chain's two ends next to each other. With three or more open chains it
   picks which two are bridged (§4 and §5 there). Prepare bridges the free
   endpoints of one or two open chains with connecting edges, turning an
   almost-closed net into a closed one; a branched net is left unchanged (that
   operator's §3 rejection). Every edge prepare reports in its `edges.out` is
   folded back into the `NEW` set so the fill sees it. No edge leaves the set,
   so a net that prepare rejects still goes to the fill.
2. Run [edge-net fill](EDGENET_FILL.md) over the (now possibly larger) `NEW`
   edge set, passing the caller's `mat_nr` and `use_smooth` and an effectively
   unbounded `sides` limit (so the inert-`sides` behaviour of
   [`EDGENET_FILL.md`](EDGENET_FILL.md) §6.3 never trims anything). The fill
   discovers the minimal closed cycles the net bounds and caps each with one
   n-gon. It uses its buffer only as a set; its seeds follow the order of
   [`HOLES_FILL.md`](HOLES_FILL.md) §4.5.

If the fill produced **any** face, copy its `faces.out` to the operator's own
`faces.out` and **return**. If it produced none (the net closed no cycle), fall
through to §7.

This is the workhorse branch: a closed edge loop caps to one n-gon; a
multi-cell wire net caps each cell; a single open chain is first bridged by
prepare and then capped. Contextual create is thus a **superset** of bare
edge-net fill — it adds the prepare pre-pass (which bare edge-net fill does
*not* run, [`EDGENET_FILL.md`](EDGENET_FILL.md) §1.2), so an open chain that
edge-net fill alone would leave uncapped *does* get a face here.

The material / smooth knobs are observable on the caps exactly as
[`EDGENET_FILL.md`](EDGENET_FILL.md) §6.1 describes: a free-net cap keeps the
caller's `mat_nr` / `use_smooth`; a cap that reaches an existing surface has
them overwritten by the attribute flood.

---

## 7. Branch 4 — dissolve a face region

**Precondition:** `totf != 0` — any selected faces present. (Reached only if the
edge-net path §6 did not already return.)

**Action:** run [dissolve faces](DISSOLVE_FACES.md) over the `NEW`-flagged faces.
If dissolve reports a non-empty `region.out` (it merged at least one connected
region into a larger face), copy that to `faces.out` and **return**. Otherwise
fall through to §8.

The buffer order (§3) makes each region's earliest face in storage order the
first face of its merge. The merged face copies that face's material and other
per-face data. It takes its winding and loop head from the first boundary edge
of that face, or of the next face in the region's order that has one
([`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §4.1.2). If a face already has the
merged cycle, that face is kept instead, with its own data, winding and loop
head (§4.2 there).

The deliberate subtlety: dissolve is run **even on a single selected face**.
A single face has no edge-adjacent selected neighbour to merge with, so
dissolve produces nothing and this branch falls through — which is the intended
behaviour. Running dissolve unconditionally (rather than gating on `totf > 1`)
means a lone selected face is treated as "nothing to build here" and the
operator ends as a no-op on it, rather than, say, going on to make a spurious
face from the face's own verts. See §11.

---

## 8. Branch 5 — edgeloop fill

**Precondition:** `tote > 2` — more than two selected edges, counting the two
§5 adds but not prepare's bridges. (Reached only if neither §6 nor §7 returned.)
Two selected edges that prepare closed into a triangle are not capped here.

**Action:** run [edgeloop fill](EDGELOOP_FILL.md) over the `NEW`-flagged edges;
if it produced any face, copy `faces.out` and **return**; otherwise fall through
to §10. The buffer (§3) includes the edges §5 and prepare added, so a chain they
closed is capped as a loop. Its order picks where each loop's walk starts
([`EDGELOOP_FILL.md`](EDGELOOP_FILL.md) §5.1). That decides the winding of a free
loop or a tied vote, and can change the loop head of any cap.

This branch caps loops that edge-net fill (§6) refuses. Edge-net fill cannot cap
a loop when one of its edges already has two or more faces
([`HOLES_FILL.md`](HOLES_FILL.md) §4.1), when the loop fails the
spans-distinct-faces gate (§4.3 there), or when the overlap test refuses it (§4.4
there). When the test accepts a loop that contains a face, §6 caps it and this branch
does not run.
[Edgeloop fill](EDGELOOP_FILL.md) applies none of these tests. Once its buffer passes
the checks of §3 and §4 there, it skips a loop only when a face already has that
vertex cycle (§6 there). A loop of two parallel edges is the exception: where BMesh
would crash on it, a port refuses the whole buffer (§7 there), and the selection
goes on to §10.

**Material and smooth flag.** This branch does not pass `mat_nr` or `use_smooth` on.
Its caps have material `0` and are flat. Edgeloop fill runs no attribute flood, so
this holds even when the loop borders a face with another material.

When §7 merged no faces, a loop that §6 refuses is capped here only if two more
conditions hold:

- **§6 made no other face.** If it capped any other loop of the selection, the
  operator has already returned and the refused loop stays open.
- **Every vertex of the buffer's edges touches exactly two of them** (§4 there). One
  dangling selected edge stops the branch. The selection then goes on to §10, which
  caps the selected vertices if there are more than two, using `mat_nr` and
  `use_smooth`.

**Worked example.** Vertices 0 to 5 form a hexagon. The triangle `0, 2, 4` is
built first, then the wire edges `(0,1) (1,2) (2,3) (3,4) (4,5) (5,0)`, each
written with its first endpoint first. `geom` lists the six wire edges starting
from `(1,2)`, with `(0,1)` last. Edge-net fill refuses the hexagon: it contains all
three of the triangle's vertices, and the mesh has no other face to cancel the
refusal ([`HOLES_FILL.md`](HOLES_FILL.md) §4.4). No wire edge has a face, so the
loop is free. The buffer starts at `(0,1)`, so the walk starts at 0. It leaves by
`(0,1)`, which was built before `(5,0)`, giving `0, 1, 2, 3, 4, 5` and the cap
`5, 0, 1, 2, 3, 4`. A buffer in `geom`'s order would start at 1 and also leave by
`(0,1)`, built before `(1,2)`. That walk is `1, 0, 5, 4, 3, 2` and the cap is the
reverse, `2, 1, 0, 5, 4, 3`.

With `mat_nr = 7` and `use_smooth` set, the cap above still has material `0` and is
flat. Add the triangle `3, 6, 7` after the first one and the overlap test accepts the
hexagon ([`HOLES_FILL.md`](HOLES_FILL.md) §4.4). §6 then builds
`0, 5, 4, 3, 2, 1` with material `7`, smooth. Put the added triangle at `5, 6, 7`
instead and the hexagon is refused, so this branch caps it as before.

---

## 9. Branch 6 — the select-history line (disabled)

The current source carries, but **disables** (a compile-time `if (false)`
guard), a branch that would make a chain of edges connecting the selected verts
*in selection-history order* when five or more verts are selected. The idea:
rather than jump straight to making a face, connect the verts in the order the
user clicked them, leaving a face for a second F-key press.

This branch is **editor-specific and not part of the mesh-kernel dispatch**:

- It reads the mesh's **selection history** (the ordered record of which
  elements the user picked, and in what order) — a piece of *editor interaction
  state*, not mesh topology. The bare kernel dispatch is a pure function of the
  `geom` selection set; ordering by click history has no meaning outside an
  interactive session.
- It is **disabled** in the shipping source, so it never affects the operator's
  observable behaviour.

For parity purposes this branch is **triaged-excluded**: it is not part of the
kernel semantics loopmesh aims to match (per CLAUDE.md's carve-out for
"features that are genuinely Blender-editor-specific and not part of mesh kernel
semantics"), and it is invisible to any A/B gate because it never runs. A
loopmesh implementation should **omit it**; the cascade goes straight from §8 to
§10.

---

## 10. Branch 7 — the vert-cloud n-gon (last resort)

**Precondition:** `totv > 2` — more than two selected verts, with every earlier
branch having declined. In practice this is a **loose vert cloud**: three or
more verts with no (or too few) edges to fill and no faces to dissolve.

The branch works on the vertices of `geom` alone, in the order `geom` lists
them (the input order below). Selected edges and faces play no part.

**Action, three steps:**

1. **Sort the verts by angle.** Build a reference normal from the centroid and
   up to four extreme verts of the cloud (§10.1), then sort the verts by their
   angle about the centroid, measured clockwise around the reference normal
   from the vert farthest from the centroid (§10.2). There is no hull or
   triangulation step. A non-convex cloud gets whatever polygon the angular
   order traces, and that polygon can self-intersect.
2. **Build one n-gon** over the sorted ring, creating the boundary edges
   between consecutive verts (no-duplicate, so a pre-existing edge is reused).
   A vote over the ring edges that already carry a face picks the winding; a
   free cloud has no votes and keeps the sorted order (§10.3).
3. **Stamp and inherit.** Set the new face's `mat_nr` and `use_smooth` from the
   caller's knobs, then copy per-corner loop data (UVs, colours) from any
   existing faces sharing the new face's edges — the same shared-corner copy
   [`FACE_ATTRIBUTE_FILL.md`](FACE_ATTRIBUTE_FILL.md) performs. Report the face
   in `faces.out`.

[![The six loose vertices above form one filled hexagon below. From the rightmost corner the arrows run clockwise through the lower right, lower left, left, upper left and upper right and back to the right.](../assets/illustrations/contextual-create-cloud-light.webp)](../assets/illustrations/contextual-create-cloud-light.webp)

*Seen from the tip of the reference normal, the inset arrows follow the clockwise angular sort around the centroid. No ring edge carries an existing face, so no vote reverses that order.*

<details markdown>
<summary>Text diagram</summary>

```
   loose cloud (angular sort about centroid)     one n-gon over the sorted ring

       o   o                                          o___o
     o       o           ===>                        /#####\
       o   o                                        o#######o
                                                     \#####/
                                                      o___o
```

</details>

This is the last resort: it fires only when the selection is a bare vert cloud
that no fill or dissolve could consume. A cloud of exactly two verts is handled
far earlier by §4; a cloud of one or zero verts matches nothing and is a no-op
(§11).

### 10.1 The reference normal

The reference normal comes from the centroid and up to four extreme verts, all
computed in single precision:

- `c`, the centroid: the running sum of `position × (1/n)` over the verts in
  input order.
- `far_vert`, the vert with the largest squared distance from `c`.
  `far_direction = normalize(far_vert − c)`.
- `side_vert`, among the verts other than `far_vert`, the one whose offset from
  `c` has the longest component perpendicular to `far_direction`.
  `side_direction` is that perpendicular component, normalized.
- For four or more verts, two opposite picks. `far_opposite` is the vert other
  than `far_vert` with the smallest `position · far_direction`. `side_opposite`
  is the vert other than `side_vert` with the smallest
  `position · side_direction`. Both dot products use the raw position, not the
  offset from `c`. The picks may coincide with each other or with `far_vert` and
  `side_vert`.

Each pick replaces its running best only on a strictly better value, so a tie
goes to the earliest vert in input order. Normalizing a vector whose squared
length is at most `1e-35` gives the zero vector.

```rust
fn cloud_reference_normal(verts: &[VertKey]) -> (Vec3, Vec3, VertKey) {
    let weight = 1.0 / verts.len() as f32;
    let c = verts.iter().fold(Vec3::ZERO, |sum, &v| sum + pos(v) * weight);

    let far_vert = first_max_by(verts, |v| (pos(v) - c).length_squared());
    let far_direction = normalize_or_zero(pos(far_vert) - c);
    let perpendicular = |v| {
        let offset = pos(v) - c;
        offset - far_direction * offset.dot(far_direction)
    };
    let side_vert =
        first_max_by(verts.except(far_vert), |v| perpendicular(v).length_squared());

    let reference_normal = if verts.len() == 3 {
        normalize_or_zero((pos(far_vert) - c).cross(pos(side_vert) - c))
    } else {
        let side_direction = normalize_or_zero(perpendicular(side_vert));
        let far_opposite =
            first_min_by(verts.except(far_vert), |v| pos(v).dot(far_direction));
        let side_opposite =
            first_min_by(verts.except(side_vert), |v| pos(v).dot(side_direction));
        normalize_or_zero(
            (pos(far_vert) - pos(far_opposite)).cross(pos(side_vert) - pos(side_opposite)),
        )
    };
    (reference_normal, c, far_vert)
}
```

With three verts, the reference normal is the normal of the triangle
`(c, far_vert, side_vert)`, so it points along
`(far_vert − c) × (side_vert − c)` and the side of the line through `c` and
`far_vert` that `side_vert` falls on fixes its sign. With four or more, it is
the cross product of the two diagonals of the quad
`far_vert, side_vert, far_opposite, side_opposite`; on the worked example of
§10.3 it also points along `(far_vert − c) × (side_vert − c)`. For a collinear
cloud every perpendicular component is zero and so is the reference normal.

On a cloud that is mirror-symmetric about the line through `c` and `far_vert`,
each candidate for `side_vert` has a mirror image at the same perpendicular
distance. The two tie in exact arithmetic, and the last bits of the
single-precision values decide which becomes `side_vert`. That choice flips the
reference normal and so flips the face. Every three-vert cloud ties for
`side_vert`, symmetric or not: `c` lies on the median from `far_vert`, so the
other two verts' offsets sum to `−(far_vert − c)` and their perpendicular
components are equal and opposite. A free triangle's winding is therefore
decided by rounding. To reproduce it,
evaluate the picks in the order and precision given above.

### 10.2 The angular sort

Project `far_vert − c` onto the plane perpendicular to the reference normal to
get the start direction `u`. For each vert `v`, project `v − c` the same way to
get `w`, and give `v` the key:

- `θ`, the unsigned angle between `u` and `w`, in `[0, π]`;
- replaced by `2π − θ` when `w` lies counter-clockwise of `u` seen from the tip
  of the reference normal, that is when `(u × w) · reference_normal > 0`.

Sort the verts by ascending key. Equal keys keep input order.

Compute `θ` from the unit vectors `û`, `ŵ` with the half-chord arcsine form, a
standard technique that stays accurate near `0` and `π` where `acos` of the dot
product does not: `θ = 2·asin(|û − ŵ| / 2)` when `û · ŵ ≥ 0`, otherwise
`θ = π − 2·asin(|û + ŵ| / 2)`. With this form `far_vert`'s key is exactly `0`.

```rust
fn clockwise_key(u: Vec3, w: Vec3, reference_normal: Vec3) -> f32 {
    let (u_unit, w_unit) = (normalize_or_zero(u), normalize_or_zero(w));
    let theta = if u_unit.dot(w_unit) >= 0.0 {
        2.0 * ((u_unit - w_unit).length() / 2.0).min(1.0).asin()
    } else {
        PI - 2.0 * ((u_unit + w_unit).length() / 2.0).min(1.0).asin()
    };
    if u.cross(w).dot(reference_normal) > 0.0 { TAU - theta } else { theta }
}
```

- **Start.** `far_vert` has key exactly `0`. It sorts first unless a vert listed
  before it also has key `0`.
- **Direction.** Keys grow clockwise around the reference normal seen from its
  tip. A vert just clockwise of `far_vert` comes second; a vert just
  counter-clockwise of it has a key near `2π` and comes last. A vert exactly
  opposite `far_vert` keeps key `π`.
- **A vert on the centroid.** When `w` is zero (for example a polygon plus its
  centre vertex), `ŵ` normalizes to zero, the dot product is `0` so the first
  arm gives `2·asin(1/2)`, and the cross product is zero so the key stays
  `θ = π/3`.
- **Ties.** Use a stable sort. Verts on one ray from `c` after projection have the
  same key, unless rounding separates them. Equal keys are not ordered by distance
  from `c`, so the ring can run out and back along the ray. For example, suppose
  `geom` lists verts at distances 2, 4 and 1 along one ray, `far_vert` is the one at
  4, and all three keys are exactly `0`. The ring then starts with the verts at 2, 4
  and 1, in that order.

### 10.3 Building the face and its winding

Let `s[0..n]` be the sorted verts, indices taken modulo `n`. Ring edge `e_i`
joins `s[i−1]` to `s[i]`. The edges are made in order `e_0, e_1, …, e_{n−1}`, so
the closing edge `s[n−1]–s[0]` comes first. Each new edge has `s[i−1]` as its
first endpoint; where the pair already shares an edge, that edge is reused as
it is.

The winding comes from a vote over the ring edges that already carry a face:

1. For each ring edge with a face, take the loop at its radial entry
   ([`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2). If that
   loop's vertex is `s[i−1]`, the existing face runs the edge in sorted
   direction: one vote `with`. Otherwise one vote `against`.
2. Only the radial-entry loop votes. Other faces around a non-manifold edge are
   ignored. Wire edges and the edges this branch just created have no face and
   cast no vote. Existing edges between non-consecutive sorted verts are never
   looked at.
3. If `with > against`, the face runs against the sort:
   `s[0], s[n−1], s[n−2], …, s[1]`. Otherwise, ties included, it runs with the
   sort: `s[n−1], s[0], s[1], …, s[n−2]`, the sorted cycle with its first loop
   at `s[n−1]`.

Two consistently wound neighbours run their shared edge in opposite
directions, so a `with` vote marks an edge where sorted order would clash with
the face already there. The new face takes the direction that clashes with
fewer radial-entry faces, and sorted order on a tie.

The face is created no-duplicate. If some face already has exactly this vertex
cycle, in either direction, no face is made; that existing face is the result,
and step 3 stamps it.

**Free cloud.** With no face on any ring edge the vote is `0 > 0`, false, so the
face follows the sort: clockwise around the reference normal seen from its tip.
For a cloud whose sorted polygon is simple and contains `c`, the face normal
points opposite the reference normal.

**Worked example.** `Fixture::coplanar_vert_cloud(5, 1.0)` places five verts on
the unit circle in the XY plane at 0°, 72°, 144°, 216° and 288°, listed
counter-clockwise. Whichever vert is `far_vert`, `side_vert` is one of its two
neighbours, tied in exact arithmetic (§10.1). BMesh's run takes the
counter-clockwise neighbour, so the reference normal is `+Z`; either choice of
`far_opposite` gives the same sign. The sort then walks clockwise seen from
`+Z`, and the cap is the 5-gon 0° → 288° → 216° → 144° → 72°, face normal `−Z`.

---

## 11. Edge cases

- **Zero or one selected vert, nothing else.** No branch precondition matches
  (§4 needs two, §10 needs more than two, the edge/face branches need edges /
  faces). No-op — the mesh is unchanged.
- **Exactly two verts already joined by an edge.** §4 fires but the no-duplicate
  guarantee reuses the existing edge; the mesh gains nothing, though `edges.out`
  still names the reused edge (§4).
- **Three or more verts, no edges, no faces.** Falls through to the vert-cloud
  n-gon (§10) — the minimal cloud case makes a triangle.
- **A closed edge loop.** §6 caps it with one n-gon (edge-net fill).
- **A single open edge chain (no free vert).** §6's edge-net prepare bridges its
  two ends, then edge-net fill caps the closed result — contextual create fills
  it even though bare edge-net fill would not (§6).
- **An open chain plus one isolated vert (`totv == tote + 2`).** §5 folds the
  free vert in with two edges, then §6 caps the closed net (a pentagon in the
  §5 example; the branch minimum of a 3-vert chain plus the free vert closes
  into a quad).
- **A single selected face.** §7's dissolve finds nothing to merge and produces
  nothing; the cascade falls through and no later branch fires — a no-op (§7).
- **Several edge-adjacent selected faces.** §7's dissolve merges each connected
  region into one face (see [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md)).
- **An edge loop around existing geometry that edge-net fill cannot close.** §6
  produces no face and falls through to §8's edgeloop fill, which caps it with
  material `0` and flat shading (§8).
- **A branched edge selection (a vertex of selected-degree 3+).** §5's scan
  rejects the special-case closure; §6's edge-net prepare rejects the branch
  ([`EDGENET_PREPARE.md`](EDGENET_PREPARE.md) §3), so no bridging happens, and
  the fill acts only on whatever cycles already close.

---

## 12. Equivalence and testing

Contextual create is **isomorphism-comparable** against BMesh, but the axis that
matters is *which branch fired and what it produced* — the routing. Because each
branch delegates to an operator with its own equivalence story, the comparison
strictness is inherited per branch:

- **The two-vert edge (§4)** and the **isolated-vert closure (§5)** are
  gate-visible on the edge set: a whole-mesh topology canonical form
  ([`MESH_COMPARISON.md`](../MESH_COMPARISON.md)) sees the new edge(s) directly
  (edges are unordered, so no winding axis). The `edges.out` no-duplicate
  wrinkle needs the capturing slot, as in [`EDGENET_PREPARE.md`](EDGENET_PREPARE.md)
  §6.1.
- **The fill branches (§6, §8, §10)** produce faces; compare topology by
  incidence. A free-net cap from §6 is wound by the rule of
  [`EDGENET_FILL.md`](EDGENET_FILL.md) §6.2, fed by the closure-edge order of
  §5 and the bridge order of [`EDGENET_PREPARE.md`](EDGENET_PREPARE.md) §5, and
  can be compared winding-sensitively. The vert-cloud cap (§10) is wound by the
  vote of §10.3 over the sort of §10.2 and is compared winding-sensitively. A
  free edgeloop cap (§8, see [`EDGELOOP_FILL.md`](EDGELOOP_FILL.md) §5) is
  compared as that chapter describes.
- **The `mat_nr` / `use_smooth` knobs** are observable on the §6 free-net caps
  and the §10 vert-cloud n-gon; pin them by an explicit face read-back (the
  smooth bit has no canonical-form bridge — the same gap
  [`EDGENET_FILL.md`](EDGENET_FILL.md) §8 notes) and/or a material-layer-aware
  canonical form.
- **The dissolve branch (§7)** is compared as a face merge — see
  [`DISSOLVE_FACES.md`](DISSOLVE_FACES.md) §11 (equivalence and testing).
- **No-op cases (§11)** are comparable as "identical mesh."

The load-bearing thing an A/B suite must pin is the **dispatch decision** for
each representative selection shape — two verts → edge, closed loop → n-gon,
vert cloud → n-gon, single face → no-op, open-chain-plus-free-vert → closure
then fill. Getting any one branch's precondition or fall-through wrong reroutes
a selection to the wrong sub-operator, which a whole-mesh canonical comparison
of the post-op mesh detects directly (the wrong branch makes different
geometry).

Strong cases to cover (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed):

- **Two verts → one edge.** `Fixture::loose_verts(2)`, `geom` = both verts;
  assert exactly one edge added, no face. The §4 pin.
- **Closed edge loop → one n-gon.** `Fixture::convex_edge_loop(n, r)`,
  `geom` = the loop edges; assert one n-gon over the loop, no vert / edge
  created. The §6 pin.
- **Loose vert cloud → one n-gon.** `Fixture::coplanar_vert_cloud(n, r)`,
  `geom` = the verts; assert one n-gon and `n` boundary edges created,
  winding-sensitive (§10.3), `mat_nr` value-sensitive. The §10 pin, with a
  `mat_nr` / `use_smooth` stamp/zero contrast.
- **Isolated vert closes a chain → fill.** `Fixture::open_chain_with_free_vert`,
  `geom` = the 5 verts + 3 chain edges; assert the two closure edges are added
  and the closed pentagon caps to one face. The §5 → §6 pin.
- **Single face → no-op.** `Fixture::quad()`, `geom` = the one face; assert the
  mesh is unchanged (dissolve found nothing to merge). The §7 fall-through /
  §11 no-op pin.

### Self-test scaffold status

**Landed (self-testing against `bmesh-sys`).** The `bms_contextual_create` /
`bms_contextual_create_faces_out` bindings (over
`contextual_create geom=%eb mat_nr=%i use_smooth=%b`) are in place, and the
operator's A/B scaffolds run the BMesh-side dispatch on both the oracle and the
(stubbed) candidate side, asserting canonical equality. They pass today (both
sides run the same FFI) and become real `loopmesh`-vs-BMesh comparisons the
moment each `STUB` block is swapped for a `LoopMesh::contextual_create` call.
Coverage: the two-vert edge (§4), the closed-loop fill (§6), the vert-cloud
n-gon with a `mat_nr` / `use_smooth` stamp/zero contrast (§10), the
isolated-vert closure (§5 → §6), the single-face no-op (§7 / §11), and the §11
edge cases — an empty selection and a single vert (no branch matches → no-op),
an already-edged pair (§4's no-double reuses the edge, mesh unchanged), and a
branched edge selection (edge-net prepare's §3 branch guard blocks any bridge
and no cycle already closes → no fill).
