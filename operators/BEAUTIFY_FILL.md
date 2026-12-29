# Beautify Fill

This document describes the **beautify-fill** operation: given an existing
patch of triangles, **rotate its interior diagonals** to a better-shaped (more
Delaunay-like) triangulation, and keep rotating until no rotation improves the
patch any further. The vertices, the patch boundary, and the number of edges and
triangles stay the same. Each rotation replaces one interior edge and the two
triangles on it.

It works on any triangle set the caller names in the live mesh, and rotates only
the edges the caller lists. Two operators run it on faces they have just built:
triangle-fill under `use_beauty` ([`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §6) and
bridge-loops between loops of unequal length
([`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §7). The BEAUTY method that triangulate has
for n-gons is another pass, which works on triangle indices in 2D (§1.1).

[![The same tall diamond split vertically along b–d before rotation and horizontally along a–c after rotation.](../assets/illustrations/beautify-area-light.webp)](../assets/illustrations/beautify-area-light.webp)

*In this diamond, replacing b–d with a–c gives each new triangle the same
area and a shorter perimeter. The area-to-perimeter ratio rises, so AREA
prefers a–c. The tints distinguish the two triangles in each view.*

<details markdown>
<summary>Text diagram</summary>

```
   input: a strip of two triangles with a "wrong" diagonal
                                       after beautify (diagonal rotated):

        b                                      b
       /|\                                    / \
      / | \                                  /   \
     /  |  \                                /     \
    a   |   c          ===>               a ------- c
     \  |  /                                \     /
      \ | /                                  \   /
       \|/                                    \ /
        d                                      d

   shared edge b-d gives long, thin triangles            shared edge a-c gives
   (a,b,d) and (b,c,d); the AREA metric                   fatter, better-shaped
   prefers the other diagonal                             triangles (a,b,c)(a,c,d)
```

</details>

(When the radial entry of `b-d` is in `(a,b,d)` and that face winds `a → b → d`, the
corners `a, b, c, d` in this figure correspond to `v1, v2, v3, v4` in §2's vertex
naming — `a↔v1`, `b↔v2`, `c↔v3`, `d↔v4` — so the "wrong" shared edge `b-d` here is
the current diagonal `v2-v4` there.)

The single most important fact about this operator, and the one a faithful
port must reproduce exactly, is in **§4**: the rotation is a *greedy local
hill-climb under a specific beauty cost metric*, driven by a **min-cost
worklist** with a **per-edge visited-state guard** that prevents the rotations
from cycling forever. The output is therefore *deterministic for a given input
and metric*, but it is **not** guaranteed to be the global Delaunay optimum
(§8): it is a local minimum the greedy descent settles into.

The rotation surgery itself — the Euler-operator-level relinking that removes a
shared diagonal and re-creates the opposite one — is **not** redescribed here;
it is the edge-rotate primitive documented in [`ROTATE_EDGES.md`](ROTATE_EDGES.md)
§2 (`BM_edge_rotate`, [`../BMESH_API.md`](../BMESH_API.md) §5). This document
covers only what beautify-fill adds *on top of* that primitive: which edges are
eligible (§3), the beauty cost metric that decides whether to rotate (§4), and
the convergence loop that orders and terminates the rotations (§5).

The rotation's join cannot fail here, because every pair it rotates is two
triangles with four different corners. No run leaves a wire edge or changes the
element counts ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9,
*Failed join*).

---

## 1. Parameters

At the operator (BMOP) level beautify-fill takes two element buffers and two
knobs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `faces` | face set | (required) | The triangle patch to beautify. Only faces that are triangles participate; any non-triangle in the set is **ignored** (it is silently dropped from consideration — §3). A face being in this set is what makes its shared edges *eligible* to rotate. |
| `edges` | edge set | (required) | The edges that are **allowed** to rotate. An edge rotates only if it is in this set *and* passes the §3 eligibility gates. Any edge **omitted** from this set is a **constraint edge** — it is never rotated, regardless of how beneficial a rotation would be. This is the operator's protection mechanism (§6). |
| `use_restrict_tag` | bool | `false` | When set, an edge rotates only when its two **opposite corner vertices** (the apexes of the two flanking triangles, §2) differ in their tag state — one tagged, one not. Every rotation then creates an edge from a tagged vertex to an untagged one (§6.2). |
| `method` | int enum | `AREA` (0) | Which beauty metric decides a rotation: `AREA` (0) — an area-over-perimeter ratio test on the projected quad (§4.2); `ANGLE` (1) — a dihedral-angle test between the two triangles' normals (§4.1). The slot has **no initialiser**, so an unset `method` zero-inits to `AREA` (0); `ANGLE` is the explicit opt-in. (Triangle-fill leaves `method` unset, so its `use_beauty` pass runs AREA. Bridge-loops passes `ANGLE` for its unequal-length bands, [`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §7.) The two can pick different diagonals (§4.1). |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `geom.out` | mixed element set (edges ∪ faces) | Every edge that was **actually rotated**, plus the two faces flanking each such edge (the faces whose corner-set changed). An edge that was eligible but never beneficial to rotate is **not** reported; a patch that was already optimal yields an **empty** `geom.out` (§8). §7 gives the order. |

There is no vertex slot, because no vertex is created or removed.

### 1.1 Relationship to the per-polygon beauty pass

BMesh has two beauty passes. This operator rotates edges of the mesh. The
per-polygon pass
([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §8)
improves the triangulation of a single face while it is still a list of corner
indices in 2D.

| Caller | Pass |
|---|---|
| `triangle_fill` with `use_beauty` ([`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §6) | `beautify_fill`, AREA, no tag restriction |
| `bridge_loops` on loops of unequal length ([`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §7) | `beautify_fill`, ANGLE, with the tag restriction |
| `triangulate` with `ngon_method` BEAUTY, the default | per-polygon |
| `connect_verts_concave` on each concave face ([`CONNECT_VERTS_CONCAVE.md`](CONNECT_VERTS_CONCAVE.md) §4.1) | per-polygon |
| the `_beauty` tessellation entry point, which creates no faces | per-polygon |

No other BMesh operator runs either pass. The per-polygon callers use theirs on
faces of five or more corners. For a face of four they choose between its two
diagonals once, with no descent.

Both passes rotate the cheapest edge first, and AREA scores the same way in both
(§4.2). They differ in the rest:

| | Per-polygon pass | `beautify_fill` |
|---|---|---|
| Input | the 2D corners of one polygon without holes, and its triangles as index triples | sets of faces and edges in the mesh |
| Rotation | rewrites the triples; `triangulate` and `connect_verts_concave` build faces from the final ones | an edge rotate per step, which replaces the edge and both faces (§2) |
| What may rotate | every interior diagonal | listed edges that pass §3 |
| Metric | AREA | AREA or ANGLE (§4) |
| 2D frame | one for the polygon, from the face's stored normal | a new one each time a quad is scored with AREA (§4.2) |
| Both apexes on the same side of the current diagonal in 2D | always rotates, if the candidate is valid | never rotates under AREA (§4.2) |
| Candidate diagonal already an edge of the mesh | not checked | refused (§3 gate 4) |
| Cost that puts an edge in the worklist | any negative cost at the first scoring; after that, below `-1e-6 * max(A, 1)` | any negative cost |
| Guard against cycles | the threshold in the row above | the visited states of §5.2 |
| Re-scored edge still in the worklist | removed if its new cost misses the threshold; otherwise keeps its node, which moves only if the cost changed | always removed, then inserted as a new node if §5.2 allows it and its new cost is negative (§5.3) |

`A` is the mean area of four triangles: the quad's two current ones and its two
candidates. The threshold stops two nearly equal diagonals from replacing each
other forever through rounding.

Neither metric compares how the two faces wind in the mesh. Two triangles wound
against each other are scored like any other pair, and can rotate (§2).

One pass cannot stand in for the other. Where both choose the same diagonals, the
edges and faces can still end in different storage slots, and a dissolve that follows
can then leave other n-gons ([`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §7).

---

## 2. The structural picture

Beautify-fill operates on **manifold interior edges** of the patch. The unit it
reasons about is a **diagonal-of-a-quad**: a shared edge `e` whose two flanking
triangles together form a quadrilateral, with `e` as one of the quad's two
diagonals.

Name the quad's four corners so the geometry is unambiguous in the rest of this
document:

[![The entry face winds v2→v4→v1→v2 above e. The lower face winds v4→v2→v3→v4. The candidate diagonal joins the top apex v1 to the bottom apex v3.](../assets/illustrations/beautify-entry-light.webp)](../assets/illustrations/beautify-entry-light.webp)

*In Before, the open pointer marks the radial entry of `e` (v2–v4).
The filled arrows start at the inset dots and show how each face uses
`e`, from v2 to v4 above and from v4 to v2 below. After shows the split
along v1–v3 if `e` rotates. The tints distinguish the two faces in each view.*

<details markdown>
<summary>Text diagram</summary>

```
   The flanking quad of a rotatable edge e (its current diagonal is v2-v4):

              v1                       v1, v3 : the two "opposite corner"
             /  \                               (apex) vertices — one per
            /    \                               flanking triangle, neither on e
          v2------v4    <- e          v2, v4 : the two endpoints of e itself
            \    /
             \  /                     current triangles : (v1,v2,v4) and (v2,v3,v4)
              v3                       candidate diagonal: v1-v3
                                       candidate triangles: (v1,v2,v3) and (v1,v3,v4)
```

</details>

The radial entry of `e` ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§6.2) decides which corner gets which name. The entry loop runs from `v2` to `v4`,
and `v1` is the apex of its face. `v3` is the apex of the other face. Both metrics
use these names, read from the radial entry as it stands each time the edge is
scored. When the two triangles wind consistently, starting from the other loop would
swap `v1` with `v3` and `v2` with `v4`. In exact arithmetic the cost stays the same,
but it can round differently and settle a tie the other way.

Rotating `e` replaces the diagonal `v2-v4` with `v1-v3`: the two triangles
`(v1,v2,v4)` and `(v2,v3,v4)` become `(v1,v2,v3)` and `(v1,v3,v4)`. The four
boundary edges of the quad (`v1-v2`, `v2-v3`, `v3-v4`, `v4-v1`) are untouched;
only the interior diagonal moves. No vertex is created or destroyed; the quad's
outline is invariant.

The radial-cycle consequence (relinking) is exactly the edge-rotate primitive's
([`ROTATE_EDGES.md`](ROTATE_EDGES.md) §2): the rotated edge ends up between the
two *re-cornered* triangles, the four boundary edges each swap one of their two
radial faces for the rotated counterpart, and the two opposite-corner vertices
gain the new diagonal in their disk cycles. Beautify-fill never invents this
surgery — it only *decides* which eligible edges to put through it, and in what
order.

Beautify-fill always rotates with `ccw` false and the exists check alone. The
face on the rotated edge's radial-entry loop is therefore the join's first face
`J`. What the new edge, the two triangles and their corners take from the old
ones, and how two triangles wound against each other rotate, is
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge rotate".

The operator carries the framework's normals-refresh flag
([`../BMESH.md`](../BMESH.md) §11.3). Run as the outermost operator, it returns
with every stored normal in the mesh recomputed. Run nested, as inside
triangle-fill's `use_beauty` pass, it gets no refresh, and the rotated
triangles keep the stored normals §9 gives them until an outer operator
carrying the flag returns.

At the start of every call, even one that rotates nothing, the operator clears one
of the two general-purpose tags ([`../BMESH.md`](../BMESH.md) §6) on every edge of
the mesh, listed or not. It is the tag `use_restrict_tag` reads on vertices (§6.2).
The operator does not restore the edge tags, and it does not clear the tags of
vertices or faces.

---

## 3. Edge eligibility

An edge rotates only if **all** of the following hold. They are not all checked
at the same time:

- Gates 1–3 are checked once, before the first rotation, along with one
  shape test: the edge's two apexes must be different vertices
  (`BM_edge_rotate_check`, [`../BMESH_API.md`](../BMESH_API.md) §5;
  [`ROTATE_EDGES.md`](ROTATE_EDGES.md) §3). The edges that pass form the
  **candidate list**, in the order of the `edges` slot. The list is fixed from
  then on. A rotated edge's replacement takes over its place.
- Gates 5 and 6 are part of the cost (§4). They are evaluated when the worklist
  is seeded and again at every re-score (§5.3), against the current apexes.
- Gate 4 is checked only when an edge is popped from the worklist.

1. **In the `edges` input set.** Constraint edges (everything not in `edges`)
   are excluded outright (§6).
2. **Manifold.** The edge has exactly two faces on its radial cycle
   (`BM_edge_is_manifold`, [`../BMESH_API.md`](../BMESH_API.md) §6). A boundary
   edge (one face) or a non-manifold edge (three-plus faces) has no well-defined
   flanking quad and is skipped.
3. **Both flanking faces are input triangles.** Each of the two faces on the
   radial cycle must be (a) a triangle and (b) a member of the `faces` input
   set. An edge between a patch triangle and an outside face — or between a
   patch triangle and a patch *quad* — is not rotated. This is what keeps
   beautify-fill confined to the triangle patch the caller named.
4. **The candidate diagonal does not exist yet.** If an edge `v1-v3` is already
   in the mesh, the rotate primitive refuses (it is invoked with its
   "check-exists" flag). The existing edge does not keep the candidate out of the
   worklist. If a rotation elsewhere removes that edge before the candidate is
   popped, the candidate rotates. A refused edge leaves the worklist and returns
   only if a neighbour's rotation re-scores it (§5.3).
5. **Not degenerate-flipping** — beautify-fill always sets a **degenerate-lock**
   flag, but it is the **cost metric** (§4), not the rotate primitive, that
   consumes it. A rotation that would flip a face's orientation (turn the quad
   inside-out) or collapse it to a sliver is kept *out of the worklist* because
   the metric returns its "never rotate" sentinel for that candidate — the flip
   is never enqueued, so the rotate primitive is never asked to perform it. The
   predicate is therefore **not** the 3D per-corner orientation test of
   [`ROTATE_EDGES.md`](ROTATE_EDGES.md) §3.3; it is the metric's own degeneracy
   test — the AREA kernel's 2D signed-area winding-flip / tiny-area check (§4.2),
   and the ANGLE metric's candidate zero-normal check (§4.1). This is what stops
   the iterative descent from rotating through a sliver into a folded state.
6. **(Under `use_restrict_tag` only) the two opposite corners differ in tag.**
   See §6.2.

A face that fails (3) because it is **not a triangle** is simply never marked,
so none of its edges become candidates; beautify-fill does not error on a mixed
patch, it just beautifies the triangle-only sub-patch (§8).

---

## 4. The beauty cost metric

For an eligible edge, the metric answers one question: *does rotating to the
other diagonal make the local pair of triangles better-shaped?* It returns a
**cost** — a signed number that is **negative when the rotation is an
improvement** and non-negative (or a large sentinel) when it is not. The
descent (§5) only ever rotates edges whose cost is negative, most-negative
first.

Both metrics take the quad's four corners in the §2 layout — `v1, v2, v3, v4`,
with the current diagonal `v2-v4` and the candidate diagonal `v1-v3`. The two
metrics do **not** share a single arithmetic ordering. The contract they share
is only the *sign convention*: **a negative cost means the rotation improves the
patch** (and the descent of §5 only ever rotates negative-cost edges). They
reach that sign from opposite orderings, because they optimise opposite
quantities — the ANGLE metric *minimises* a dihedral angle, so its cost is
`angle_after − angle_before` (§4.1), while the AREA metric *maximises* an
area-over-perimeter ratio, so its cost is `fac_before − fac_after` (§4.2). Do
not assume a unified "after − before" formula — that ordering is correct only
for ANGLE; the per-metric ordering is given in §4.1 and §4.2.

### 4.1 The ANGLE metric (opt-in)

The ANGLE metric measures the **dihedral angle** between the two flanking
triangles — the angle between their face normals — and prefers the diagonal
that makes the pair *flatter* (smaller dihedral angle). It does not look at
triangle shape. On a planar patch with no folded and no zero-area triangles both
angles are zero, so no edge rotates.

```
   cost_angle(v1, v2, v3, v4):
       # current state: diagonal v2-v4, triangles (v2,v3,v4) and (v2,v4,v1)
       n_a := unit_normal(v2, v3, v4)
       n_b := unit_normal(v2, v4, v1)
       angle_before := angle_between(n_a, n_b)      # dihedral across v2-v4

       # candidate state: diagonal v1-v3, triangles (v1,v2,v3) and (v1,v3,v4)
       n_c := normal(v1, v2, v3)
       n_d := normal(v1, v3, v4)
       if n_c is zero-length or n_d is zero-length:
           return SENTINEL_NEVER     # candidate is degenerate, never rotate
       angle_after := angle_between(unit(n_c), unit(n_d))   # dihedral across v1-v3

       return angle_after − angle_before
```

A negative return means the candidate diagonal gives a *smaller* dihedral angle
— an improvement — so the descent will consider rotating. If either candidate
triangle is degenerate (zero-area, hence a zero-length normal), the metric
returns the "never rotate" sentinel so the descent leaves the edge alone. The
test reads the length that normalizing returns. A triangle whose normal
overflowed (§11.1.4 of [`../BMESH.md`](../BMESH.md)) returns infinity and is not
rejected, though its normal is `(0, 0, 0)`.

If a raw normal has an infinite component and no NaN, normalizing returns
infinity and gives NaN in that component. The clamp below leaves a NaN as it is,
so the cost is NaN. A NaN is not below zero, so the edge does not enter the
worklist (§5.1, §5.3). This needs sides of roughly `1e19` or more.

Normals are normalised as in [`../BMESH.md`](../BMESH.md) §11.1.4, so a
zero-area triangle gives the zero vector. The angle is measured from the chord
between the two unit normals, not from the arccosine of their dot product:

```rust
fn angle_between(a: Vec3, b: Vec3) -> f32 {
    // asin's argument is clamped to [-1, 1]; a NaN stays NaN
    if a.dot(b) >= 0.0 {
        2.0 * ((a - b).length() / 2.0).asin()
    } else {
        PI - 2.0 * ((a + b).length() / 2.0).asin()
    }
}
```

Two cases depend on this form:

- **Flat or nearly flat pairs.** Two identical normals give exactly zero, even
  when rounding left them slightly off unit length. An arccosine gives about
  `5e-4` for such a pair and rounds away folds smaller than about `3e-4` radians.
  Either error can change the sign of a cost near zero.
- **A zero-area current triangle.** The metric does not reject it, and no gate
  in §3 does either. Its zero normal against a unit normal has a chord of length
  1, which reads as 60° (`π/3`). Two zero normals read as 0. The edge rotates
  when the candidate fold is smaller than that reading.

### 4.2 The AREA metric (default)

The AREA metric works in 2D. It first **projects** the quad onto a plane, then
scores each diagonal by an **area-over-perimeter ratio** summed across that
diagonal's two corner triangles. The per-polygon pass scores the same way, in the
polygon's one 2D frame, without the sign check below or the degenerate lock (§1.1).

**Projection.** Derive a plane normal from the two *current-diagonal* corner
triangles' cross products (their unnormalised sum), and project all four corners
onto that plane. Deriving the normal from the current triangles (rather than a
cached face normal) makes the score independent of normal-cache state, and the
sum's length doubles as a scale factor for the degeneracy tolerance. If that sum
is zero-length (the quad is fully degenerate), bail with the "never rotate"
sentinel.

**Scoring.** For each diagonal, take its two corner triangles' doubled signed
areas and their perimeters, and form, per triangle, `|area| / perimeter`; sum
the two. Call the current-diagonal sum `fac_before` and the candidate-diagonal
sum `fac_after`. The cost is `fac_before − fac_after` — negative when the
candidate's triangles have the better area-to-perimeter shape (fatter, more
equilateral).

**Arithmetic.** All of it is single precision, without fused multiply-add.

- The cross product of a 3D triangle `(a, b, c)` is `(a - b) × (b - c)`. The normal
  sum `n` adds that of `(v2, v3, v4)` and that of `(v2, v4, v1)`. It counts as
  zero-length when its squared length is `1e-35` or less.
- The frame is that of [`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §3.4 for the
  sum, normalised as there, with `m = n` instead of `m = -n`.
- The doubled area of a 2D triangle is
  `(a.x - b.x) * (b.y - c.y) + (a.y - b.y) * (c.x - b.x)`. An area of exactly 0 has
  positive winding. An area is tiny when its magnitude is `1e-12` or less.
- A perimeter adds the two quad sides first, in the order `v1 → v2 → v3 → v4 → v1`
  passes them, and the diagonal last.

**Sign check.** Before the guards below, divide the doubled areas of the two current
triangles by `|n|` and take the sign of each, with values from `-1e-5` to `1e-5`
counting as 0. If the two signs add to zero, because they are opposite or both 0,
return the "never rotate" sentinel.

**Degeneracy guards** (applied in the 2D frame, in this order):
- If the **candidate** diagonal's two corner triangles disagree on signed
  winding (the quad is non-convex along `v1-v3`), or either is below a tiny
  zero-area epsilon, return the "never rotate" sentinel — the candidate is
  invalid.
- If the **current** diagonal's two corner triangles disagree on signed winding
  (the quad is *already* non-convex along `v2-v4`): under the degenerate-lock
  that beautify-fill always sets (§3 gate 5), return the "never rotate"
  sentinel; otherwise this would return the "always rotate" sentinel
  (`−∞`-style) to escape the bad state. Because beautify-fill locks
  degenerates, it takes the bail branch.
- If the current triangles are valid-winding but below the zero-area epsilon,
  return "always rotate" — a sliver is worth escaping even under the lock,
  since its area is genuinely (near) zero rather than flipped.

```
   cost_area(v1, v2, v3, v4):
       n := project_normal_from_current(v2, v3, v4, v1)   # unnormalised sum
       if |n| == 0: return SENTINEL_NEVER
       (p1, p2, p3, p4) := project_onto_plane(normalise(n), v1, v2, v3, v4)

       # 0. The current triangles must not face opposite ways or both be flat.
       if sign(area(p2,p3,p4) / |n|) + sign(area(p2,p4,p1) / |n|) == 0:
           return SENTINEL_NEVER

       # 1. CANDIDATE diagonal p1-p3 must be a valid convex split — checked
       #    FIRST, so a degenerate / flipped candidate vetoes with NEVER before
       #    any current-state "always rotate" branch can fire.
       if winding(p1,p2,p3) and winding(p1,p3,p4) disagree, or either tiny:
           return SENTINEL_NEVER

       # 2. CURRENT diagonal p2-p4. A flipped (disagreeing-winding) current
       #    state is locked to NEVER (beautify-fill always locks degenerates,
       #    §3 gate 5); a valid-winding-but-tiny current sliver is worth
       #    escaping, so it returns ALWAYS.
       if winding(p2,p3,p4) and winding(p2,p4,p1) disagree:   # current flipped
           return SENTINEL_NEVER                               # (locked)
       if winding(p2,p3,p4) or winding(p2,p4,p1) tiny:         # current sliver
           return SENTINEL_ALWAYS

       fac_before := area_over_perimeter(p2,p3,p4) + area_over_perimeter(p2,p4,p1)
       fac_after  := area_over_perimeter(p1,p2,p3) + area_over_perimeter(p1,p3,p4)
       return fac_before − fac_after
```

The two metrics measure different things, fold and shape, so the choice of
`method` can flip which diagonal wins. A port must honour the `method` parameter
rather than picking one metric. The areas in the AREA metric are doubled signed
areas throughout — since only *ratios* are compared, the factor of two is
harmless and the kernel never bothers halving.

---

## 5. The convergence loop

The descent is a **greedy, min-cost-first worklist** with **per-edge
cycle-prevention**: a min-heap of edges keyed by the cost of §4, with the
visited-state guard of §5.2. Rotate-edges uses the same heap
([`ROTATE_EDGES.md`](ROTATE_EDGES.md) §4.2), but treats the edges around a rotation
differently (§5.3).

### 5.1 The worklist

```
   beautify_fill(patch_faces, rotatable_edges, method, restrict_tag):
       mark every triangle in patch_faces                       # §3 gate 3

       worklist := empty min-heap keyed by cost                 # most-negative first
       state[e] := empty set, for each eligible edge e          # §5.2 visited states

       # seed, in the order of the candidate list
       for e in rotatable_edges that pass §3 gates 1-3:
           c := cost(e, method, restrict_tag)                   # §4, gates 5-6
           if c < 0:                                            # only improvements
               worklist.insert(e, c)

       # descend
       while worklist not empty:
           e := worklist.pop_min()                              # greediest improvement
           e' := rotate(e)                                      # §2 surgery; may be refused
           if e' is None:                                       # guard refused (§3 gate 4)
               continue
           state[e'] := state[e] + current_state(e')            # record the state entered (§5.2)
           mark e' and its two faces as output (geom.out)       # §1
           for n in the four boundary edges of e''s flanking quad:
               rescore(n)                                       # §5.3
```

The heap is keyed so the **most beneficial** (most-negative-cost) rotation
fires first; this is the greedy choice that makes the result deterministic for a
given input + metric. Regular shapes give many equal costs, and their order is
that of the heap in [`DISSOLVE_LIMIT.md`](DISSOLVE_LIMIT.md) §5.5.3: an insert
climbs past equal costs, and a pop moves the last node to the root, where it stays
above equal children. When both children are cheaper than the node, it swaps with
the cheaper one, or with the left one if they are equal.

Only edges with a *negative* cost are ever in the heap, so
the loop terminates the moment no rotation improves anything (the "already
optimal" fast exit — an already-optimal patch never enters the loop body at
all, and `geom.out` comes back empty).

### 5.2 Cycle prevention — the visited-state set

A diagonal can be rotated, then a neighbouring rotation can change the local
geometry so the *original* diagonal again looks beneficial, and the descent
could ping-pong between the two states forever. A cost threshold like the
per-polygon pass's (§1.1) would not rule that out here. AREA scores each quad in
its own plane. ANGLE scores the fold across one edge, while the rotation also
changes the folds across the quad's four sides. Neither gives a total over the
patch that falls with every rotation.

The guard is a **per-edge set of states the edge has rotated into**. A state is
the edge's *combinatorial signature*: the unordered pair of its two endpoint
vertices together with the unordered pair of its two opposite-corner (apex)
vertices — `({v2,v4}, {v1,v3})` in the §2 layout. After a successful rotation,
the new edge's signature is added to the set, and the set carries over from the
old edge to the new one. Before re-admitting an edge to the worklist (§5.3), the
descent computes what the edge's signature would become if rotated (the same two
pairs with their roles swapped). If the set already holds that signature, the
edge is not enqueued.

```rust
// signature of edge e in its CURRENT state
struct EdgeState { endpoints: SortedPair, apexes: SortedPair }

fn current_state(e) -> EdgeState {
    EdgeState { endpoints: sorted(v2, v4), apexes: sorted(v1, v3) }
}
// the state e would land in IF rotated: endpoints and apexes trade roles
fn rotated_state(e) -> EdgeState {
    EdgeState { endpoints: sorted(v1, v3), apexes: sorted(v2, v4) }
}

// record step, after a successful rotation (§5.1)
let new_edge = rotate(e);
state[new_edge] = take(state[e]);
state[new_edge].insert(current_state(new_edge));

// re-admission guard (used in the re-score, §5.3)
if state[e].contains(rotated_state(e)) {
    skip;
}
```

The state an edge starts in is never recorded, because no rotation led to it.
An edge can therefore rotate back into its starting state once, if its
neighbours' rotations bring back the same four corners and the cost is negative. The
state it leaves is not recorded at that point either; it is already in the set
if a rotation led to it.

An edge enters each state at most once and there are finitely many states, so
the descent terminates. The vertex identities in the signature are the
elements' indices, so a port needs an up-to-date index over the patch's vertices
before the descent (the [`../BMESH.md`](../BMESH.md) index/dirty-bit model), or
any other stable vertex identity.

### 5.3 Local re-scoring after a rotation

A rotation changes the shapes of the two flanking triangles, which changes the
beauty cost of their *other four edges* — the four boundary edges of the
flanking quad (`v1-v2`, `v2-v3`, `v3-v4`, `v4-v1` in §2). After each successful
rotation, the descent **re-scores exactly those four edges** (no others can have
changed) and updates their heap entries. The order matters when costs tie. Start
from the new diagonal's radial-entry loop and take the next edge of its triangle,
then the previous one; then do the same from the diagonal's other loop. For each:

- If a re-scored edge is not in the candidate list (§3), skip it.
- If rotating it would re-enter a visited state (§5.2), remove it from the heap
  and do not re-add it.
- Otherwise remove it from the heap and recompute its cost. If the cost is
  negative, insert it again as a new node, even when the cost has not changed.

This bounded re-score (four edges per rotation) is what keeps the descent cheap
— it never rescans the whole patch. Rotate-edges differs here: an edge that is
already in its heap keeps its key and its place, and only edges outside the heap
enter it ([`ROTATE_EDGES.md`](ROTATE_EDGES.md) §4.2). The rotated edge is not re-scored by
its own rotation. It returns to the worklist only when a later rotation changes
one of its two triangles, and then only if §5.2 allows it and its new cost is
negative.

---

## 6. Constraint edges — protecting edges from rotation

Beautify-fill never consults a separate "locked" flag. Protection is purely by
**membership**: an edge is rotatable iff it is in the `edges` input set *and*
passes §3. There are three protection mechanisms, in decreasing order of how a
caller typically uses them.

### 6.1 Omission from the `edges` set (the primary mechanism)

The caller decides exactly which edges may rotate by what it puts in the `edges`
buffer. Any edge left out is a **constraint edge** and is never touched. This is
how triangle-fill protects its input edges ([`TRIANGLE_FILL.md`](TRIANGLE_FILL.md)
§6). It passes the fill faces in `faces` and every edge of the mesh except the
input edges in `edges`. An input edge between two fill triangles therefore stays.

### 6.2 The `use_restrict_tag` restriction

When `use_restrict_tag` is set, an otherwise-eligible edge rotates only if its
two **opposite corner** vertices (`v1` and `v3`, the apexes) differ in their tag
state — exactly one of them tagged. The new edge joins the two apexes, so every
rotation produces an edge from a tagged vertex to an untagged one. An edge
between two tagged or two untagged vertices is never created. The tags of the
rotated edge's own endpoints are not tested. The check is part of the metric's
front-gate: when both apexes share a tag state, the metric returns the "never
rotate" sentinel so the edge never enters the worklist.

Bridge-loops uses this on a band between two loops, with one loop's vertices
tagged. Rotated edges keep spanning the band and, when the loops share no
vertex, never join two vertices of the same loop.
[`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §7.1 and §7.5 work through the cases.

### 6.3 The structural gates as implicit constraints

Even for an edge in the `edges` set, the §3 gates 2–5 act as constraints: a
non-manifold edge, an edge bordering a non-triangle or non-patch face, an edge
whose rotation would duplicate an existing edge, and an edge whose rotation
would flip a face are all left in place.

---

## 7. The structural picture of the output

Because beautify-fill is a pure re-triangulation:

- **The vertex set is invariant** — no vertex is created, moved, or deleted.
- **The patch boundary is invariant** — boundary edges (and any constraint
  edge) are never rotated, so the outline of the patch is unchanged.
- **The triangle count is invariant** — every rotation turns two triangles into
  two triangles. The number of faces in the patch never changes.
- **Only interior diagonals move** — the set of *which* shared edges exist
  changes; the count of interior edges is unchanged (each rotation removes one
  diagonal and adds one).

`geom.out` lists the rotated edges first, then the faces on them, each kind in
storage order ([`../BMESH.md`](../BMESH.md) §3), not in the order of the `edges`
input or of the rotations. It holds what is in the mesh when the descent ends:

- **Edges.** For each input edge that rotated at least once, the diagonal its last
  rotation created. An edge that rotated twice appears once.
- **Faces.** The two triangles on each of those diagonals. A triangle between two
  of them appears once.

The slots the new diagonals and the faces take are given in
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §9, "Edge rotate",
*Storage slots*.

---

## 8. Edge cases

- **Already-optimal patch.** If no eligible edge has a negative cost, the
  worklist is empty from the start, no rotation fires, and `geom.out` is empty.
  This is the common case for a patch that arrived already Delaunay-like.
- **Empty / single-triangle input.** A patch with no manifold interior edge
  (a lone triangle, or disjoint triangles sharing no edge) has no candidate
  edges; the operator does nothing.
- **Non-triangle faces in `faces`.** A quad or n-gon in the input is ignored
  (§3 gate 3). Its edges never become candidates, and an interior edge between a
  triangle and a non-triangle is not rotated. Beautify-fill does **not**
  triangulate the n-gon first; it only beautifies the already-triangular part.
- **Constraint / locked edges.** An edge omitted from `edges` (or, under
  `use_restrict_tag`, one whose apexes share a tag) is never rotated even when a
  rotation would strictly improve the patch (§6). The descent simply leaves it
  out of the worklist.
- **Degenerate triangles.** A zero-area (sliver) current triangle is escaped
  when possible (the AREA metric's "always rotate" sliver branch, §4.2), but a
  rotation that would *produce* a degenerate or orientation-flipped face is kept
  out of the worklist: under the always-on degenerate lock (§3 gate 5) the cost
  metric returns its "never rotate" sentinel for a degenerate candidate (§4.1 /
  §4.2), so beautify-fill never enqueues — and so never performs — a rotation
  *into* a fold.
- **Would-create-a-double-edge.** If the candidate diagonal already exists in
  the mesh, the rotate primitive's no-double guard refuses the rotation (§3 gate
  4); the edge is silently left as-is. This can happen when the two opposite
  corners are already joined by an unrelated edge.
- **`method` disagreement.** AREA scores triangle shape and ANGLE scores the
  fold (§4.1), so they can pick opposite diagonals and the output depends on
  `method`.
- **Greedy, not global.** The descent is a hill-climb: it reaches *a* local
  minimum of the chosen metric, not necessarily the global Delaunay optimum. On
  configurations with several competing rotations the *order* in which the heap
  drains (most-negative first, with the visited-state guard) determines which
  local optimum is reached — so the result is deterministic for a fixed input +
  metric, but a from-scratch constrained-Delaunay solver can legitimately land
  on a different triangulation (this is the same caveat
  [`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §1.1 / §6 records for the
  `use_beauty` post-pass).

---

## 9. Equivalence and testing

Compare whole meshes. The rules of §4 and §5, equal costs included, decide which
diagonals result, so the output should be isomorphic to BMesh's on regular patches
as well as irregular ones. Only rounding in the costs can separate two correct
implementations. These parts also compare on their own:

- **The vertex set.** No vertex is created or moved.
- **The patch boundary.** Boundary and constraint edges survive as they were.
- **The triangle count and face-corner histogram.** Every rotation keeps the count.

This drives the test strategy, cleanest first:

1. **Already-optimal patch — empty `geom.out` (the cleanest strict A/B).**
   Hand beautify-fill a patch that is already Delaunay-like (e.g. two
   near-equilateral triangles sharing their *short* diagonal). No rotation
   fires; both sides return the input unchanged and an empty touched-set. This
   is strict, needs no special comparison infrastructure, and pins the
   convergence loop's "no beneficial rotation ⇒ no-op" termination.

2. **Sub-optimal irregular patch — isomorphism after one rotation.** A
   two-triangle strip whose shared diagonal is the *wrong* (long, thin) one on
   an irregular quad where the better diagonal is unambiguous (§4): one rotation
   flips it, and both sides reach the same triangulation. This is the discriminating non-vacuity
   pin — a regression that *fails* to rotate would leave the long diagonal and
   diverge.

3. **Larger irregular fan / strip — isomorphism at convergence.** A patch of
   several triangles with an unambiguous Delaunay optimum (an irregular convex
   ring fan-triangulated from one corner, so several interior diagonals are
   sub-optimal): both sides reach the same triangulation. Pins the worklist ordering and local re-scoring.

4. **Constraint-edge protection — contrast pair.** The same sub-optimal patch
   run twice: once with the beneficial edge **in** `edges` (it rotates) and once
   with it **omitted** (it is a constraint edge and must *not* rotate, even
   though the rotation would improve the patch). The two outputs must differ;
   the protected run must equal the input. This pins §6.1.

5. **`method` axis.** A flat patch with a long shared diagonal: AREA rotates it,
   ANGLE does not (§4.1).

6. **Regular patch, whole mesh.** A regular ring of eight or more vertices,
   triangulated from one corner. Some costs are equal, so this tests the heap's
   order and the re-scoring order of §5.3. A small ring often hides a mistake in
   either, so use several sizes and starting corners. The 24 integer points on
   `x² + y² = 325` give exact ties.

`bms_beautify_fill` runs BMesh's operator, and `bms_beautify_fill_out` also returns
`geom.out`.
