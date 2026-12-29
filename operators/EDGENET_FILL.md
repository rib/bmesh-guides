# Edge-Net Fill

This document describes the **edge-net fill** operation: the "take an arbitrary
selection of edges, find every closed region those edges enclose, and turn each
enclosed region into a face" tool. The input is a *set of edges* — not assumed to
be a clean hole rim, not assumed to be a single closed loop — and the operator
discovers the minimal closed cycles those edges bound and caps each with **one
face**.

It is the generalisation of [holes-fill](HOLES_FILL.md). Both operators are built
on the **same** shared minimal-cycle fill engine, documented to implementable
depth in [`HOLES_FILL.md`](HOLES_FILL.md) §4; this chapter does **not** restate
that engine. What edge-net fill adds on top of the shared core is a different
*parameter surface* (a caller-chosen material and smooth state for the new
faces, §5) and a different *intent* (an arbitrary edge net, possibly enclosing
several cells, rather than the boundary of a hole in an existing surface). The
two operators' executions are otherwise near-identical, and the differences are
small enough to enumerate exactly.

[![A 2×2 wire grid above and four undivided quads on the same grid below.](../assets/illustrations/edgenet-fill-grid-light.webp)](../assets/illustrations/edgenet-fill-grid-light.webp)

*Edge-net fill adds one quad per cell and reuses all nine vertices and
twelve edges. Each of the four edges meeting at the centre now separates
two quads.*

<details markdown>
<summary>Text diagram</summary>

```
   input: a free 2x2 lattice of wire edges      after edgenet_fill:
   (no faces yet — 9 verts, 12 wire edges)      each enclosed cell becomes a face

      o---o---o                                 o---o---o
      |   |   |                                 |###|###|
      o---o---o               ===>              o---o---o     four new quad
      |   |   |                                 |###|###|     faces, one per
      o---o---o                                 o---o---o     enclosed cell
```

</details>

Like holes-fill, this is **not** a triangulation: each enclosed region becomes a
single n-gon over the region's own boundary cycle, with no interior diagonal and
no new interior vertex. See §1.1.

---

## 1. Parameters

At the operator (BMOP) level edge-net fill takes one element buffer and three
knobs:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The edge net to fill. The operator tags exactly these edges and runs the minimal-cycle fill ([`HOLES_FILL.md`](HOLES_FILL.md) §3, §4) over the tagged subset only. As with holes-fill, an edge participates in a cap only while it is *fillable* — wire (no face) or boundary (one face); see [`HOLES_FILL.md`](HOLES_FILL.md) §4.1. |
| `mat_nr` | int | `0` | The material index **stamped** onto every new face the fill creates (§5). Unlike holes-fill (which has no such knob and only ever *inherits*), edge-net fill lets the caller pick the new faces' material outright. |
| `use_smooth` | bool | `false` | When set, every new face is flagged **smooth** (§5); when clear, new faces are left flat (sharp). The caller-chosen counterpart to `mat_nr` for the per-face smooth header bit. |
| `sides` | int | `0` | **Declared but inert.** The slot exists for a *maximum cap perimeter* (the same meaning it carries in holes-fill, [`HOLES_FILL.md`](HOLES_FILL.md) §5), but the operator does **not** read or act on it — there is no post-fill size-deletion pass. Every discoverable cap is kept regardless of `sides`. See §6.3. |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `faces.out` | face set | Every **new** face the operator created — one n-gon per enclosed minimal cycle the fill found. An edge net component with no closable cycle (an open chain) contributes nothing. |

The operator carries the `NORMALS_CALC` and `SELECT_FLUSH` type flags, exactly as
holes-fill does.

**Contrast with holes-fill's parameter surface.** Holes-fill exposes `edges` and
`sides` only, and *no* material/smooth knob — it always makes its caps match the
surrounding surface ([`HOLES_FILL.md`](HOLES_FILL.md) §1, §6). Edge-net fill
inverts two of those choices: it **adds** `mat_nr` / `use_smooth` (a caller
choice of material and smooth state), and it **drops** the active `sides` filter
(the slot is present for signature compatibility but does nothing). The two
operators share the `edges` input and the `faces.out` output verbatim, and share
the entire fill core.

### 1.1 Edge-net fill is not a triangulation — no CDT dependency

This is the same load-bearing classification fact as
[`HOLES_FILL.md`](HOLES_FILL.md) §1.1, and it resolves identically. Edge-net fill
produces, per enclosed region, **one face with as many corners as that region's
boundary cycle has vertices**. It introduces no interior edge and no interior
vertex inside a cell, so there is no triangulation to compute, no "any valid
triangulation" non-uniqueness, and no circumcircle / Delaunay question of any
kind. The fill engine is a graph search over the tagged edges
([`HOLES_FILL.md`](HOLES_FILL.md) §4), not a geometric triangulator.

**Consequence for the CDT prerequisite.** The
[FOLLOWUPS "Fill family ↔ CDT"](https://github.com/kurn-app/bmesh-parity/blob/main/FOLLOWUPS.md) breakdown's
"likely CDT consumers" guess resolves to **no** for edge-net fill for the same
reason it resolved to no for holes-fill: edge-net fill caps each minimal cycle
with a single n-gon, not a triangle soup, so it does **not** consume the
[constrained-Delaunay prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/constrained_delaunay.md).
It belongs with [`holes_fill`](HOLES_FILL.md) and
[`edgeloop_fill`](EDGELOOP_FILL.md) on the *non-triangulating* side of the fill
family. A loopmesh implementation needs the shared edgenet minimal-cycle search
plus an n-gon face builder; it must not reach for a triangulation library. The
**caps an arbitrary cell with one n-gon over the cell's own cycle** property is
exactly the holes-fill property, so the same reasoning carries over with no new
geometry question introduced by the more general input.

### 1.2 Relationship to the shared edgenet core

Edge-net fill is, structurally, a thin wrapper over the shared **edgenet
minimal-cycle fill** core plus one pre-pass and one post-pass:

1. tag the input edges as the working net (§3 — identical to
   [`HOLES_FILL.md`](HOLES_FILL.md) §3);
2. run the edgenet minimal-cycle fill over the tagged net
   ([`HOLES_FILL.md`](HOLES_FILL.md) §4) — *this is the shared core, reused
   verbatim*;
3. **stamp** the caller's `mat_nr` and `use_smooth` onto every new face (§5);
4. inherit surrounding attributes and coherent winding into the caps via the
   attribute flood (§6) — which *overrides* the §5 stamp for any cap that reaches
   an existing surface.

Holes-fill's wrapper is the same skeleton with steps (3)/(4) replaced by its
`sides` deletion and its inherit-only attribute pass. The minimal-cycle core in
[`HOLES_FILL.md`](HOLES_FILL.md) §4 (§4.1 fillable edges, §4.2 the two-front
breadth-first walk, §4.3 the spans-distinct-faces gate, §4.4 the overlap test,
§4.5 minimality refinement + termination, §4.6 cap build) is **identical** for
edge-net fill and is not repeated here — read it there. Everything below
documents only what edge-net fill adds or changes around that core.

A note on a *separate* operator that is easy to conflate: BMesh also has an
**edge-net prepare** step that bridges the open endpoints of one or two open edge
chains with brand-new connecting edges so that an otherwise-unclosable net
becomes closeable. That is a **distinct operator** with its own slots; edge-net
fill does **not** invoke it. Edge-net fill never invents a connecting edge of its
own — it caps only the cycles already closable within the tagged net (§2).
Endpoint bridging, if wanted, is the caller's responsibility (run edge-net
prepare first). This chapter does not cover edge-net prepare.

---

## 2. The structural picture

The operator is **purely additive over a fixed vertex set** — and, unlike
holes-fill, never subtractive (there is no `sides` deletion, §6.3):

- **No vertex is created.** Every corner of every cap is an existing endpoint of
  an input (or net-reachable) edge.
- **No edge is created.** Every cap side is looked up among the existing tagged
  edges; the operator never invents an edge (it does not bridge endpoints — that
  is the separate prepare step, §1.2). A cell whose boundary is already a closed
  cycle of tagged edges is capped over those exact edges.
- **One face is created per enclosed minimal cycle.** An arbitrary net that
  encloses several cells yields **several** caps in the single invocation — one
  per cell (this is the natural multi-face generalisation of holes-fill's
  multiple-holes case, [`HOLES_FILL.md`](HOLES_FILL.md) §7).
- **Every cap is kept.** With `sides` inert, no cap is ever deleted; the fill is
  monotonically additive.

The radial-cycle consequence mirrors holes-fill exactly
([`HOLES_FILL.md`](HOLES_FILL.md) §2): a wire edge shared between two adjacent
enclosed cells goes from bordering zero faces to bordering two — it becomes a
fully manifold interior edge of the filled region. A wire edge on the outer
perimeter of the net gains its single cap and becomes a boundary edge. The same
fillability and overlap-test bookkeeping that terminates holes-fill
([`HOLES_FILL.md`](HOLES_FILL.md) §4.5) terminates edge-net fill, since the core
is identical.

---

## 3. Phase 1 — tagging the working net

Identical to [`HOLES_FILL.md`](HOLES_FILL.md) §3. The operator clears the working
tag on **all** edges and faces of the mesh, then sets the tag on exactly the
input `edges`. Everything downstream — which edges the search may step along,
which faces count as "new" — is keyed off this tag. Only the caller's edges are
ever considered as cap boundaries; the surrounding surface's edges are untagged
and act purely as context (their faces are the "existing" faces §6 inherits
from).

---

## 4. Phase 2 — the edgenet minimal-cycle fill (the shared core)

**Reused verbatim from [`HOLES_FILL.md`](HOLES_FILL.md) §4.** Over the tagged net,
the operator repeatedly takes the first cycle the
[`HOLES_FILL.md`](HOLES_FILL.md) §4.2 search accepts, refines it (§4.5 there)
and creates a face over it, until no fillable tagged edge remains. The search is the
two-front breadth-first walk of [`HOLES_FILL.md`](HOLES_FILL.md) §4.2; which edges
are fillable is [`HOLES_FILL.md`](HOLES_FILL.md) §4.1; the spans-distinct-faces
gate that refuses a cycle lying wholly inside one existing face is
[`HOLES_FILL.md`](HOLES_FILL.md) §4.3; the overlap test, which can refuse a loop
that contains every vertex of a face, is [`HOLES_FILL.md`](HOLES_FILL.md) §4.4;
minimality refinement and termination are [`HOLES_FILL.md`](HOLES_FILL.md) §4.5; and the cap
is built as a single n-gon over the discovered cycle by
[`HOLES_FILL.md`](HOLES_FILL.md) §4.6.

Nothing in the core distinguishes "a hole's boundary edges" from "an arbitrary
edge net" — the core only sees the tagged edges and the existing faces around
them. The only edge-net-specific observation worth stating is a consequence of
that generality, not a change to the core:

> **A general net commonly encloses more than one cell, so the core's outer loop
> (the re-seeding of [`HOLES_FILL.md`](HOLES_FILL.md) §4.5) discovers and caps each
> cell in turn.** A 2×2 wire lattice yields four quad caps; a wire grid of `n×m`
> cells yields `n·m` caps; an L-shaped net of three cells yields three. Each cap
> is the *minimal* cycle around one cell, so a freshly-capped interior wire edge
> (now bordering one cell's cap) stays fillable until the adjacent cell is capped
> too — at which point that shared edge becomes manifold and drops out of the
> fillable set ([`HOLES_FILL.md`](HOLES_FILL.md) §4.1). This is the same
> mechanism as holes-fill's multiple-holes case, just driven by an interior wire
> net rather than several separated hole rims.

The spans-distinct-faces gate ([`HOLES_FILL.md`](HOLES_FILL.md) §4.3) and the
overlap test ([`HOLES_FILL.md`](HOLES_FILL.md) §4.4) apply unchanged. A refused
loop gets no face. A capped loop gets the §5 stamp and takes part in the §6 flood like
any other cap.

---

## 5. Phase 3 — the material / smooth stamp

This is the first thing edge-net fill does that holes-fill does not. Immediately
after the core fill, the operator walks the set of new faces and, on each:

- sets its **material index** to the caller's `mat_nr`;
- if `use_smooth` is set, raises its **smooth** header bit (otherwise leaves it
  flat);
- recomputes a representative **face normal** from the cap's winding. A cap that
  the §4.6 cap build has just assembled does not yet carry a usable normal vector
  (the build settles the corner cycle, not the face's normal), so this pass is
  where each new face first acquires one.

```rust
for cap_face in newly_created_caps {
    assign_material(cap_face, mat_nr);
    if use_smooth {
        mark_smooth(cap_face);
    }
    refresh_normal_from_winding(cap_face);   // the just-built cap has no normal yet
}
```

At this point every new face carries the caller's chosen material and smooth
state. **This is not the final word**, however: the attribute flood in §6 runs
*after* this stamp and **overwrites** the material / smooth (and loop data, and
winding) of any cap that reaches an existing surface. So the §5 stamp is the
*default* the caller picks, and it survives only on caps the §6 flood never
reaches — see §6.1. This ordering (stamp first, flood second, flood wins where it
reaches) is the precise, observable contract.

---

## 6. Phase 4 — attribute inheritance and winding coherence

After the stamp, edge-net fill runs the **same** attribute flood holes-fill runs
([`HOLES_FILL.md`](HOLES_FILL.md) §6, and the standalone
[`FACE_ATTRIBUTE_FILL.md`](FACE_ATTRIBUTE_FILL.md) chapter): a breadth-first
flood over the new faces that, for each new face adjacent to an existing
(untagged) face, copies that face's attributes and makes the winding coherent.
Both the custom-data copy (`use_data`) and the winding coherence (`use_normals`)
are enabled, exactly as in holes-fill.

### 6.1 What the flood copies, and how it interacts with the §5 stamp

For each new cap that touches an existing face — directly, or transitively
through other new caps — the flood copies the existing face's **material index,
smooth bit, and face-domain custom-data**, and flips the cap if needed for
coherent winding ([`HOLES_FILL.md`](HOLES_FILL.md) §6.2). The cap's **per-corner loop
data** (UVs, colours) is filled corner by corner from the faces across its sides
([`FACE_ATTRIBUTE_FILL.md`](FACE_ATTRIBUTE_FILL.md) §4.5); a corner no donor reaches
stays at default.

The key interaction to internalise: the face-attribute copy carries the
**material index and the smooth bit** as well as custom-data. So for a cap the
flood reaches, the surrounding surface's material and smooth state **overwrite**
the `mat_nr` / `use_smooth` values the §5 stamp just wrote. The observable rule:

- **A cap that reaches an existing surface inherits the surface's material, smooth
  flag and coherent winding**, and its corners are filled as described above. The
  caller's `mat_nr` / `use_smooth` are *not* observable on it (they were stamped,
  then overwritten).
  This is exactly holes-fill's behaviour ([`HOLES_FILL.md`](HOLES_FILL.md) §6.1).
- **A cap in a fully free / isolated net** (no existing face anywhere the flood
  can reach from it) is **never visited by the flood**, so it keeps the §5 stamp:
  the caller's `mat_nr` and `use_smooth` *are* observable on it, and its winding
  is set by recalculate-face-normals (§6.2). This is where edge-net fill
  genuinely differs from holes-fill — holes-fill leaves such a cap at defaults
  (material `0`, flat), whereas edge-net fill leaves it at the caller's chosen
  material / smooth.

So the `mat_nr` / `use_smooth` knobs are observable **only on caps in free
components of the net**. This is the single most important behavioural subtlety
of the operator and the thing an A/B test must pin (§8).

### 6.2 Winding of caps the flood never reaches

A cap the flood never reaches, such as every cap of a free net, is oriented
exactly as in holes-fill: a recalculate-face-normals pass over the unreached
caps, whose outcome for flat nets [`HOLES_FILL.md`](HOLES_FILL.md) §6.3 spells
out. The material and smooth state on these caps are the caller's §5 stamp
(§6.1).

**Worked example: the free 2×2 wire grid.** Nine vertices in the `z = 0` plane:

[![Recalculating normals reverses the upper left quad, Cap 2. The other three caps keep their counter-clockwise winding.](../assets/illustrations/edgenet-fill-winding-light.webp)](../assets/illustrations/edgenet-fill-winding-light.webp)

*View from `+z`. Before shows the caps as built. The table lists their corners.
Each inset dot starts an arrow along the outgoing edge. The four dots
around vertex 4 mark one corner of each cap. After recalculating normals,
only Cap 2 reverses, following 7 → 6 → 3 → 4 → 7. It now runs 4 → 7
opposite the seed face, Cap 3, which keeps 7 → 4.*

<details markdown>
<summary>Text diagram</summary>

```
   6 --- 7 --- 8      y = 2
   |     |     |
   3 --- 4 --- 5      y = 1
   |     |     |
   0 --- 1 --- 2      y = 0
```

</details>

The twelve wire edges are created rows first, then columns: `(0,1) (1,2) (3,4)
(4,5) (6,7) (7,8) (0,3) (3,6) (1,4) (4,7) (2,5) (5,8)`, each with the lower
index as its first endpoint. Each vertex's disk order is therefore its edges in this order. The fill
builds four caps:

| Cap | Seed of the main search | Cycle used | Connecting edge | Corners | Built winding, seen from `+z` |
|---|---|---|---|---|---|
| 1 | `(0,1)`, first fillable edge in mesh order | main search, ring 0 | `(3,4)` | 1, 4, 3, 0 | counter-clockwise |
| 2 | `(3,4)` | refinement seeded on `(6,7)`, ring 0 | `(3,4)` | 7, 4, 3, 6 | clockwise |
| 3 | `(4,7)` | refinement seeded on `(7,8)`, ring 0 | `(4,7)` | 7, 4, 5, 8 | counter-clockwise |
| 4 | `(4,5)` | refinement seeded on `(2,5)`, ring 0 | `(1,4)` | 5, 4, 1, 2 | counter-clockwise |

Cap 1: the far root `1` has two onward edges and stops. The near root `0` has one,
so the chain continuation (§4.2 there) carries it to `3`, where `(3,4)` reaches
`4` on the far front. Caps 2 to 4 each come from a main search that closed at
cost 1 and was replaced by a ring-0 cycle in the §4.5 refinement. Between caps,
the seeds popped from the §4.5 stack fail and are untagged: `(0,1)` and `(0,3)`
after cap 1, `(6,7)` and `(3,6)` after cap 2, `(7,8)` and `(5,8)` after cap 3,
then `(2,5)` and `(1,2)` after cap 4, which leaves no fillable tagged edge.

The four caps form one component joined by the manifold edges `(3,4)`, `(4,7)`,
`(4,5)` and `(1,4)`. Its centroid by
[`RECALC_FACE_NORMALS.md`](RECALC_FACE_NORMALS.md) §5.1 is `(0.25, 0.25, 0)`,
so the outermost corner is vertex `8`, which only cap 3 uses. The grid lies in
`z = 0`, a plane through the origin, so cap 3 keeps its built winding
([`HOLES_FILL.md`](HOLES_FILL.md) §6.3). Cap 2 is wound against cap 3 across
`(4,7)` and is flipped. All four caps end counter-clockwise, normal `+z`.

### 6.3 The inert `sides` slot

Edge-net fill declares a `sides` slot (§1) but **does not act on it**. There is no
post-fill deletion pass: every discoverable cap is kept regardless of how many
corners it has. This differs from holes-fill, where `sides` drives a real
post-fill deletion of oversized caps ([`HOLES_FILL.md`](HOLES_FILL.md) §5).

The observable consequence: passing a small `sides` to edge-net fill changes
nothing — a net enclosing a large cell is still capped with the large n-gon and
the cap is **kept**. A faithful implementation must reproduce this *non*-effect:
it must **not** thread `sides` into the search and must **not** delete oversized
caps. (If a future BMesh revision wires `sides` up, this section is the place that
changes; today the slot is inert and the parity contract is "ignore `sides`".)
This makes the `sides` row a deliberate *no-op contrast*: a cap that holes-fill
would delete at `sides = n − 1`, edge-net fill keeps.

---

## 7. Edge cases

- **A free single-cell net (one closed wire loop).** Capped by one n-gon over the
  loop's existing edges, carrying the caller's `mat_nr` / `use_smooth` (§6.1).
  Its winding follows §6.2. The minimal
  edge-net-specific case that exercises the `mat_nr` / `use_smooth` knobs.
- **A free multi-cell net (a wire lattice).** Each enclosed cell is capped
  independently in the single invocation (§4); every cap carries the caller's
  material / smooth (none reach an existing surface). Shared interior wire edges
  become manifold; perimeter wire edges become boundary edges. The caps may be
  built with mixed windings; §6.2 makes each component consistent with its seed
  cap.
- **A net that closes against an existing surface.** Where a cap touches an
  existing face, it **inherits** that surface's material / smooth / loop-data and
  coherent winding (§6.1) — the caller's `mat_nr` / `use_smooth` are overwritten
  there. A test that wants to observe the knobs must keep the relevant cap in a
  free component.
- **`sides` smaller than a cap's perimeter.** No effect — the cap is still created
  and **kept** (§6.3). The no-op contrast with holes-fill, where the same `sides`
  would delete the cap.
- **An open chain (no closable cycle).** No two fronts ever meet across the tagged
  edges, so no cap is created for that component (§4 /
  [`HOLES_FILL.md`](HOLES_FILL.md) §7). Edge-net fill does **not** bridge the open
  ends — that is the separate prepare operator (§1.2). `faces.out` carries nothing
  for an all-open input.
- **Under-edged input (fewer than three fillable edges).** Can close no cycle; the
  operator creates nothing.
- **A selection straying into an existing face's interior.** The
  spans-distinct-faces gate ([`HOLES_FILL.md`](HOLES_FILL.md) §4.3) and the overlap
  test ([`HOLES_FILL.md`](HOLES_FILL.md) §4.4) decide exactly as in holes-fill.
- **A loop that contains a smaller face.** Capped or refused by the scan of
  [`HOLES_FILL.md`](HOLES_FILL.md) §4.4. In the worked example there, the free
  hexagon cap of the first mesh carries the caller's `mat_nr` and `use_smooth`.
- **Non-planar net.** Edge-net fill has no projection plane and does not require
  planarity: it caps any closed boundary cycle with one n-gon regardless of how
  non-planar the cell is. `NORMALS_CALC` computes a representative normal.

---

## 8. Equivalence and testing

Edge-net fill is **isomorphism-comparable** against BMesh on the same terms as
holes-fill ([`HOLES_FILL.md`](HOLES_FILL.md) §8), with two added axes for the
caller-chosen material / smooth:

- The **vertex and edge sets are exactly comparable** — the operator creates
  neither (§2), so the output verts/edges are precisely the input's.
- The **face set is exactly comparable** by incidence: one n-gon per enclosed
  cell, its corners exactly the cell's boundary vertices.
- **Winding** is comparable winding-sensitively. Caps that reach an existing
  surface take the surface's winding (§6.1). Caps in a free net are oriented by
  §6.2, except where the outward test lands within rounding of zero
  ([`HOLES_FILL.md`](HOLES_FILL.md) §6.3).
- **Caller material / smooth** (`mat_nr` / `use_smooth`) is observable **only on
  free-net caps** (§6.1). Pin it there by reading the cap's material slot and
  smooth bit back explicitly, or via a canonical form that captures the material
  layer. Note the per-face **smooth** bit has no canonical-form bridge in the
  harness (the same gap [`HOLES_FILL.md`](HOLES_FILL.md) §8 and
  [`FACE_ATTRIBUTE_FILL.md`](FACE_ATTRIBUTE_FILL.md) note), so smooth must be
  pinned by explicit read-back.
- **Inherited attributes** on caps touching an existing surface are comparable
  only by a canonical form that captures the relevant attribute kind, exactly as
  for holes-fill.

Strong cases to cover (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed):

- **Free single-cell net → one n-gon carrying the caller's material / smooth.**
  Cap a free convex wire loop in a plane through the origin with `mat_nr = M`,
  `use_smooth = true`; assert one n-gon, the cap's material is `M` and it is
  smooth, winding-sensitive isomorphism. The minimal case that pins the
  `mat_nr` / `use_smooth` knobs (§6.1).
- **`mat_nr` / `use_smooth` contrast.** Same free loop, once with `mat_nr = M,
  use_smooth = true` and once with `mat_nr = 0, use_smooth = false`; assert the
  cap's material / smooth differ accordingly. The contrast that makes the knob
  pins meaningful — without it, a regression ignoring the knobs still passes the
  "fills" half.
- **Free multi-cell net → several n-gons.** A wire lattice enclosing `k` cells;
  assert `k` caps in one invocation, each carrying the caller's material / smooth,
  the interior wire edges now manifold, every cap wound as §6.2 predicts. The
  2×2 grid of §6.2 builds one cap clockwise, so it also pins the
  recalculate-face-normals pass.
- **`sides` no-op contrast.** A free cell with an `n`-vertex boundary, filled once
  with `sides = 0` and once with `sides = n − 1`; assert **both** keep the cap
  (§6.3) — the contrast that pins edge-net fill's inert-`sides` behaviour against
  holes-fill's deleting one.
- **Cap closing against an existing surface → inherits, knobs overridden.** A net
  whose cap touches an existing face decorated with a distinct material; assert the
  cap inherits the *surface's* material (not the caller's `mat_nr`) — the §6.1
  override.
- **Open chain / under-edged input (rejection).** Assert nothing is created.

### Self-test scaffold status

**Landed (self-testing against `bmesh-sys`).** The `bms_edgenet_fill` /
`bms_edgenet_fill_out` slot-form bindings (over
`edgenet_fill edges=%eb mat_nr=%i use_smooth=%b sides=%i`, mirroring the
`bms_holes_fill` / `bms_holes_fill_out` pair) are in place, and the operator's
A/B scaffolds run the BMesh-side fill on both the oracle and the (stubbed)
candidate side, asserting canonical equality. They pass today (both sides run the
same FFI) and become real `loopmesh`-vs-BMesh comparisons the moment each `STUB`
block is swapped for a `LoopMesh::edgenet_fill` call. Coverage:

- **Free single-cell net, caller stamp + zero contrast** — a free convex
  pentagon wire loop filled once with `mat_nr` / `use_smooth` set and once
  zeroed, pinning the §5/§6.1 stamp value-sensitively (material via the
  `material_index` canonical layer + explicit read-back; smooth by explicit
  read-back, no canonical bridge) and winding-sensitively on topology (§6.2).
- **Free multi-cell net** — a free `2×2` wire lattice capped into four quads in
  one call, each carrying the caller's material (§4 note / §7).
- **Inert `sides` no-op contrast** — the same free loop filled with an unbounded
  `sides` and with `sides` below the cap perimeter; **both keep** the cap (§6.3),
  the divergence from holes-fill.
- **Surface-touching override** — capping a decorated surface hole with a
  *distinct* caller `mat_nr`; the cap inherits the surface's material instead
  (§6.1 override).
- **`faces.out` capture + open-chain rejection** — the capturing variant surfaces
  one n-gon per cell, and an open chain creates nothing (§1, §7).
