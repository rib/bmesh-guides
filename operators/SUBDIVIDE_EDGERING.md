# Subdivide Edge-Ring

This document describes the **subdivide-edge-ring** operator: BMesh's
loop-cut-style refinement that takes one or more selected **edge rings**,
inserts `cuts` new parallel rings between them, and stitches the new rings
across the quad strip they cross. It is the operator behind the editor's
*Edge → Subdivide Edge-Ring* and the multi-cut variant of the interactive
*Loop Cut and Slide* tool.

It is closely related to two operators already documented:

- **`subdivide_edges`** ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md))
  also inserts `cuts` midpoints per edge. The difference is *scope and
  fill*: `subdivide_edges` cuts an arbitrary edge **set** and re-splits
  each touched face by a pattern keyed on how many of its edges were cut,
  whereas `subdivide_edge_ring` cuts only the parallel edges of an **edge
  ring**, and fills the quad strip those edges cross with a regular grid of
  new rings rather than per-face corner patterns. The two operators share
  the same per-edge split primitive (the split-edge-make-vert Euler
  operator) but differ entirely in the fill.
- **`bridge_loops`** ([`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md)) stitches a
  band of faces between two **boundary** loops. Subdivide-edge-ring's fill
  is the same idea applied *inside* an existing quad strip: it lays a band
  of faces between two interior cut rings, walking the two rings in
  lockstep and emitting one face per step. The alignment work bridge-loops
  does (direction reconciliation, length matching, winding) is mostly
  unnecessary here because both rings are born from the *same* strip of
  quads and so are already aligned vertex-for-vertex.

This guide develops the **foundational core**: `cuts = 1`, no smoothing
(`smooth = 0`), no profile shape, default (`LINEAR`) interpolation. The
smoothing / profile / interpolation parameters and `cuts ≥ 2` are surveyed
in §6 for completeness and tracked as separate parity rows, but the core
algorithm they modify is the skeleton documented here.

For the per-edge cut this operator leans on, see
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8 (the
split-edge-make-vert Euler operator, `bmesh_kernel_split_edge_make_vert`,
exposed for refinement as `BM_edge_split` / `BM_edge_split_n`). For the
disk/radial walk that traces a ring across a quad strip, see the radial
*cycle traversal* of [`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md)
§6.2 (and the disk traversal §6.1) — the iteration routines, not just the
§4 / §4.2 cycle definitions they walk. For the band-fill machinery, see
[`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §6.

---

## 1. Parameters and output slots

The operator's BMOP parameter surface:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | One or more **ring edges**. Each selected edge seeds a ring; the ring is traced from it across the quad strip (§3). |
| `cuts` | int | `1` | Number of new parallel rings to insert between the strip's two rim rings. `cuts = 1` (the core) inserts a single midpoint ring; `cuts = N` inserts `N` evenly-spaced rings (§6.1). |
| `interp_mode` | enum | `LINEAR` | How the new ring verts are positioned across the strip: `LINEAR` (straight chord), `PATH` (follow the strip's edge path), `SURFACE` (a smoothed surface estimate). The core uses `LINEAR`. Separate parity row (§6.2). |
| `smooth` | float | `0.0` | Bulge factor applied to the inserted rings — pushes the new rings off the flat chord toward a rounded profile. At `0.0` (the core) the rings stay on the straight chord. Separate parity row (§6.3). |
| `profile_shape` | enum | `SMOOTH` | The falloff curve shaping the `smooth` bulge across the cut span (§6.3). No effect when `smooth = 0`. |
| `profile_shape_factor` | float | `0.0` | How much the intermediate new edges are shrunk or expanded (the profile's amplitude). No effect at `0.0`. Separate parity row (§6.3). |

The operator emits one output buffer:

- `faces.out` — the new faces created to fill the subdivided strip. As
  with the other operators' output buffers, downstream consumers may treat
  this as a set, not an ordered list (per
  [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)).

For the **core** this guide develops, the relevant parameters are `edges`
and `cuts` (held at `1`), with `interp_mode = LINEAR`, `smooth = 0`, and
the profile parameters at their no-op defaults.

**BMOP input — the `edges` slot is the resolved rung set, not a seed.**
At the operator (BMOP) level the `edges` slot must already contain the
**full set of rung edges** that make up the ring(s) to cut. The operator
does *not* auto-trace a ring outward from a single seed edge: handing it one
interior rung leaves the mesh untouched, because the fill in §4 only fires on
the strip quads that lie *between two named rungs*. The ring **trace** of
§2.1 — growing the rung set from a seed by the radial-walk-across-quads — is
the job of the *interactive* tool (BMesh's ring-mode loop walker) that
*populates* the slot before invoking the BMOP; it is not part of the BMOP
itself. So a parity implementation of the BMOP takes the resolved rung set as
its input. (A higher-level "subdivide the ring through this one edge" entry
point would compose the §2.1 walk in front of this operator.) The §2.1
trace is documented here both because the walker is the same one
[`bridge_loops`](BRIDGE_LOOPS.md) leans on and because an implementation that
*also* wants the one-seed convenience entry point needs it.

---

## 2. What an edge ring is

An **edge ring** is a sequence of edges that are mutually **parallel
across a strip of quads**. Picture a strip of quads laid end to end like a
ladder: the "rungs" of the ladder are one edge ring, and the two "rails"
running along the sides are the strip's two boundary edge *loops*. A
single ring edge, together with the quads it borders, determines the whole
ring — you trace it by hopping from one rung to the next across each quad.

```
   one quad strip, all four ring edges (rungs) marked ║;
   the two end rungs are tagged (end) to flag them as the strip's ends:

   a0 ─── a1 ─── a2 ─── a3        (rail / loop A)
   ║      ║      ║      ║
   ║ Q0   ║ Q1   ║ Q2   ║         Q0,Q1,Q2 are the strip quads
   ║      ║      ║      ║
   b0 ─── b1 ─── b2 ─── b3        (rail / loop B)
  (end)               (end)

   the edge ring is { a0-b0, a1-b1, a2-b2, a3-b3 }  ← the four rungs
   (the two end rungs a0-b0 and a3-b3 are the strip's ends)
```

Every rung is drawn `║` so the glyph count matches the four-rung list; the
`(end)` tags mark the two boundary rungs without demoting them to a
different glyph.

Contrast an **edge loop**, which runs *along* the strip (the two rails
`a0–a1–a2–a3` and `b0–b1–b2–b3`). An edge ring is the *perpendicular*
family: the rungs that the strip's quads are stacked between. Cutting an
edge ring is what inserts a new loop running *along* the strip — the
classic "loop cut".

The ring is the natural unit for this operator because every rung crosses
the strip at the same place, so a midpoint inserted on each rung lines up
into a clean new ring running parallel to the two rails.

### 2.1 How the ring is traced

From one seed ring edge `e`, the operator walks the ring by alternating
two hops, both expressible in the radial-edge cycle *traversals* of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2 (radial
cycle traversal) and §6.1 (disk traversal) — the iteration routines over
the cycles defined in §4 / §4.2:

1. **Radial hop — into the next quad.** From the current rung `e`, step
   into a quad face `Q` incident to `e` (via `e`'s radial cycle traversal,
   §6.2; the cycle itself is defined in §4.2).
   For the ring to continue, `Q` must be a **quad** (4-gon).
2. **Across hop — to the opposite rung.** Within the quad `Q`, the rung
   *opposite* `e` is the next ring edge `e'` — the edge two corners along
   the quad's loop cycle from `e`. (In a quad, each edge has exactly one
   opposite edge.)

Repeat: from `e'` take the radial hop into the *other* quad on `e'` (not
`Q`), then the across hop to its opposite rung, and so on. The walk
proceeds in both directions from the seed until it **terminates**:

- **Boundary termination.** The radial hop has no next quad — the current
  rung is on the mesh boundary (radial cycle of length one, traversed per
  §6.2 over the cycle of §4.2), so the strip ends there. This is the
  open-strip case: the ring is a finite
  chain of rungs.
- **Non-quad termination.** The radial hop lands on a face that is *not* a
  quad (a triangle, an n-gon, or a non-manifold radial fan). The "opposite
  edge" is only well-defined in a quad, so the ring stops at that face's
  rung. A pole (a vertex where the quad strip fans out) shows up here as a
  non-quad neighbour and ends the ring.
- **Cycle closure.** The walk returns to the seed rung — the strip closes
  on itself into a loop of quads (e.g. the band around a cylinder). The
  ring is then a closed cycle of rungs with no ends.

The trace yields, per ring, an ordered list of **rungs** (the parallel
edges) and, implicitly, the **two rails** (the boundary loops on either
side of the strip) and the **strip quads** between consecutive rungs.

This radial-walk-across-quads is exactly the "edge ring" traversal that
BMesh's ring-mode loop walker performs; it is the ring analogue of the
loop walker bridge-loops uses to flood edge *loops*
([`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §3).

### 2.2 Multiple seed edges and ring grouping

When several edges are selected, each seeds a ring, but two seeds on the
same strip trace the **same** ring and must not double-cut it. The
operator de-duplicates: it groups the rung lists so each distinct ring is
processed once, regardless of how many of its rungs were selected. Two
seeds that trace *different* strips produce two independent rings, each
subdivided on its own. (Resolving the order in which two overlapping or
adjacent rings are cut is left undefined by BMesh when more than one ring
is processed; the core single-ring case this guide develops has no such
ambiguity.)

---

## 3. Phase one — cut every rung

With the ring's rungs in hand, phase one splits **each rung** into
`cuts + 1` equal segments, exactly as `subdivide_edges` does
([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3). For the core (`cuts = 1`)
each rung `e = {a, b}` is split once at its midpoint:

```
   before:   a ───────────── b          (rung e)

   after:    a ───── m ───── b          (rung halves; midpoint m)
```

A new vert `m` is inserted at `0.5·(a.co + b.co)` (the chord midpoint —
`smooth` and the profile parameters displace it off the chord per §6.3,
but at their defaults it stays on the straight segment). The
split-edge-make-vert Euler operator preserves every radial cycle, so both
quads bordering the rung gain `m` as a flat (180°) rim corner.

Crucially, the midpoints across the whole ring **line up**: rung `e_i`'s
midpoint `m_i` sits at the same fractional position across the strip as
`e_{i+1}`'s midpoint `m_{i+1}`. The sequence `m_0, m_1, m_2, …` is the new
**cut ring** — the loop running *along* the strip that the operator is
about to stitch into existence.

```
   after cutting all four rungs of the strip from §2:

   a0 ─── a1 ─── a2 ─── a3
   │      │      │      │
   m0 ─── m1 ─── m2 ─── m3        ← the new cut ring (verts only so far;
   │      │      │      │            the connecting edges come in phase two)
   b0 ─── b1 ─── b2 ─── b3
```

Because the midpoint insertion is per-edge and shared (a rung interior to
the strip is one edge, seen by both its quads), the cut ring is born
crack-free for the same reason `subdivide_edges` is
([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §2): each `m_i` is a single
shared vert, not duplicated per quad.

The midpoint's attributes (per-vert customdata, and the per-loop
customdata of every loop that gains it as a corner) are the linear blend
of the rung's two endpoints at `t = 0.5`, the same two-source-linear rule
`subdivide_edges` uses ([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §7.2).

---

## 4. Phase two — fill the strip with the new ring

Phase one left each strip quad with two flat midpoints on its rim — one on
each of its two rungs. Phase two connects those midpoints into the new
ring and re-splits each strip quad into two.

Consider one strip quad `Q` between consecutive rungs `e_i = {a_i, b_i}`
and `e_{i+1} = {a_{i+1}, b_{i+1}}`, now carrying midpoints `m_i` and
`m_{i+1}`. After phase one its loop cycle reads (hexagon):

```
   a_i ── a_{i+1}
   │         │
   m_i ····· m_{i+1}      ← connect these two with one face-split
   │         │
   b_i ── b_{i+1}
```

The fill is a **single face-split** (split-face-make-edge, see
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8): connect
`m_i → m_{i+1}` straight across the quad. This is the same straight cut the
opposite-edge case of `subdivide_edges` makes
([`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §5.2 *opposite*), and it splits
`Q` into two quads:

- the "A-side" quad `{a_i, a_{i+1}, m_{i+1}, m_i}`, and
- the "B-side" quad `{m_i, m_{i+1}, b_{i+1}, b_i}`.

Applying this to every strip quad in ring order stitches the midpoints
`m_0, m_1, m_2, …` into a continuous new ring (the connecting edges
`m_i–m_{i+1}` are the new ring's edges), splitting each strip quad into an
A-side and a B-side quad. The strip of `k` quads becomes a strip of `2k`
quads, with the new ring running down the middle:

```
   after fill (the §2 three-quad strip, cuts = 1):

   a0 ─── a1 ─── a2 ─── a3
   │      │      │      │         ← A-side quads
   m0 ─── m1 ─── m2 ─── m3        ← the new ring, now with edges
   │      │      │      │         ← B-side quads
   b0 ─── b1 ─── b2 ─── b3
```

The new faces (A-side and B-side quads) are what the operator returns in
`faces.out`. Each fill quad inherits its source strip quad's per-face
customdata verbatim (the one-source-per-fragment copy, like
[`DUPLICATE.md`](DUPLICATE.md) §4 and
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §7.2); the new connecting edge
`m_i–m_{i+1}` and its loops take copied/default attributes the way any
face-split's new edge does.

### 4.1 Element-count deltas (core, `cuts = 1`)

For an **open** strip of `k` quads (so `k + 1` rungs, `2(k + 1)` rail
verts), cutting the ring once:

- **Verts:** `+(k + 1)` — one midpoint per rung.
- **Edges:** `+(k + 1)` rung halves `+ k` connecting cuts `= +(2k + 1)`.
- **Faces:** `+k` — each strip quad becomes two.

So a 1×3 strip (`k = 3`: 8 V / 10 E / 3 F) becomes 12 V / 17 E / 6 F.

For a **closed** strip of `k` quads (a band of `k` quads closing on
itself, `k` rungs, `2k` rail verts), the ring is a closed cycle:

- **Verts:** `+k` — one midpoint per rung.
- **Edges:** `+k` rung halves `+ k` connecting cuts `= +2k`.
- **Faces:** `+k`.

The difference from the open case is the wrap-around connecting edge that
closes the new ring, and that the closed strip has one fewer rung than an
open strip of the same quad count.

---

## 5. The new ring's geometry (interp_mode = LINEAR)

For the core, each cut vert `m_i` lands at the **chord midpoint** of its
rung `e_i` — the straight `0.5·(a_i.co + b_i.co)`. So the new ring is the
locus of rung midpoints, a polyline (or closed loop) sitting exactly
halfway across the strip. This is the `interp_mode = LINEAR` placement;
`PATH` and `SURFACE` (§6.2) instead route the ring along the strip's edge
path or a smoothed surface estimate, and `smooth` / the profile parameters
(§6.3) bulge it off the chord. All of those reduce to the chord midpoint
when their controlling parameter is at its no-op default, so the core's
LINEAR placement is the common baseline.

Because the placement is a single lerp at `t = 0.5`, the core result is
bit-stable up to the canonical position quantum (per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)); the smoothing /
profile / non-linear interpolation modes introduce the displacement that
needs tolerances.

---

## 6. Deferred parameters (survey)

The parameters below are surveyed for completeness and tracked as separate
parity rows. The core algorithm (§2–§5) is the skeleton they modify; none
is distilled to implementable depth here.

### 6.1 `cuts ≥ 2` — multiple inserted rings

`cuts = N` generalises the core in one axis only: instead of a single
midpoint ring running down the middle of the strip, the operator inserts
**`N` parallel cut rings** evenly spaced across the strip, splitting the
band into `N + 1` rows of quads. The §2 ring trace is unchanged (the
rung set is the same); §3's per-rung split becomes the multi-cut split;
and §4's single straight-cross fill becomes an `N`-fold ladder of
straight crosses. The topology is fully determined by `N` and the rung
set — nothing about `cuts ≥ 2` touches the placement-tolerant machinery
of §6.2 / §6.3.

#### 6.1.1 Phase one — multi-cut each rung

Each rung `e_i = {a_i, b_i}` is split into `N + 1` equal segments by
inserting `N` evenly-spaced verts, exactly the directional multi-cut
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3.3 documents. The cut at
index `j` (`j = 1 .. N`) lands at parameter `t_j = j / (N + 1)` measured
from the rung's first endpoint:

```
   rung e_i, N = 2:   a_i ---- m_i^1 ---- m_i^2 ---- b_i    (3 segments)
                            t=1/3       t=2/3

   rung e_i, N = 3:   a_i --- m_i^1 - m_i^2 - m_i^3 --- b_i (4 segments)
                           t=1/4   t=2/4  t=3/4
```

This reuses the split-edge-make-vert Euler operator `N` times per rung
(or the multi-vert form in one call), and like §3 every radial cycle is
preserved: both quads bordering an interior rung gain the same `N`
midpoints as flat (180°) rim corners, so the band stays crack-free
(each `m_i^j` is one shared vert, not duplicated per quad — the §2 / §3
shared-midpoint argument applies unchanged).

**The directional parameter is the load-bearing detail.** The `N`
midpoints on rung `e_i` are produced *in order* along the rung, indexed
`j = 1 .. N` from endpoint `a_i` toward `b_i`. The fill in §6.1.2
connects each rung's `j`-th midpoint to the *next* rung's `j`-th
midpoint, so the `j` index must line up across adjacent rungs. This is
the same per-edge segment-order bookkeeping
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §3.3 calls out: record (or
recover by sorting on `t_j`) each rung's midpoint run in `a_i → b_i`
order. Provided every rung is read from its A-rail endpoint toward its
B-rail endpoint, the index `j` is a consistent "fractional position
across the strip", and `m_i^j` for fixed `j` is the `i`-th vertex of the
`j`-th cut ring.

The result of phase one is `N` aligned families of cut verts:

```
   after multi-cutting all rungs of the §2 strip, N = 2:

   a0 ──── a1 ──── a2 ──── a3       (rail A)
   │       │       │       │
   m0^1 ·· m1^1 ·· m2^1 ·· m3^1     ← cut ring 1  (t = 1/3 along each rung)
   │       │       │       │
   m0^2 ·· m1^2 ·· m2^2 ·· m3^2     ← cut ring 2  (t = 2/3 along each rung)
   │       │       │       │
   b0 ──── b1 ──── b2 ──── b3       (rail B)
```

The dotted horizontals are not yet edges — phase two stitches them in.

#### 6.1.2 Phase two — fill the band with `N` parallel rings

Phase two processes each strip quad `Q` between consecutive rungs
`e_i` and `e_{i+1}`. After the multi-cut, `Q` is a `(2N + 2)`-gon: it
keeps its 4 original corners and picks up `N` midpoints on *each* of its
two bounding rungs — both `e_i` and `e_{i+1}` are multi-cut, so the gon
order tracks both rungs' cuts: `4 + 2N` corners. Its loop cycle reads
down one rung (its `N` midpoints), across the far rail edge, back up the
other rung (its `N` midpoints), and across the near rail edge —

```
   a_i ──────── a_{i+1}
   │               │
   m_i^1 ······· m_{i+1}^1     ← cross-cut at level 1
   │               │
   m_i^2 ······· m_{i+1}^2     ← cross-cut at level 2
   │               │
   b_i ──────── b_{i+1}
```

The fill is `N` straight cross-cuts, one per level, each connecting
`m_i^j → m_{i+1}^j` — the **same** straight cut §4 makes for `cuts = 1`,
composed `N` times. Because the two rungs of `Q` carry the same number
of midpoints in the same order, level `j` on the left rung pairs
one-for-one with level `j` on the right rung; the cut at level `j` is
the split-face-make-edge Euler operator
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8)
applied to the two corners `m_i^j` and `m_{i+1}^j`.

Each cut peels one quad row off `Q`. Carving them in order from the
A-rail toward the B-rail turns the `(2N + 2)`-gon into `N + 1` quads
stacked across the strip:

```
   after the N = 2 fill of one strip quad:

   a_i ──── a_{i+1}      ┐
   │          │         │  row 0  (A-side quad)
   m_i^1 ── m_{i+1}^1    ┘
   │          │         ┐
   │          │         │  row 1  (middle quad)
   m_i^2 ── m_{i+1}^2    ┘
   │          │         ┐
   b_i ──── b_{i+1}      │  row N  (B-side quad)
                        ┘
```

Applying this to every strip quad in ring order stitches the `N`
midpoint families into `N` continuous cut rings (the connecting edges
`m_i^j–m_{i+1}^j` are the `j`-th ring's edges) and splits each strip
quad into `N + 1` quads. A strip of `k` quads becomes a band of
`(N + 1)·k` quads — `N + 1` quad rows running along the strip,
separated by the `N` new rings. (At `N = 1` this collapses to the §4
single-cut fill: one ring, `2k` quads.) Each fill quad inherits its
source strip quad's per-face customdata verbatim — the same
one-source-per-fragment copy §4 uses — and each new connecting edge and
its loops take copied/default attributes the way any split-face-make-edge
new edge does.

The order in which the `N` cross-cuts are carved within a quad, and
which fill quad keeps the source quad's face identity, are construction
artefacts the canonical comparison tolerates (§7); what is pinned is the
*set* of `(N + 1)·k` fill quads and the `N` aligned cut rings.

#### 6.1.3 Element-count deltas (`cuts = N`)

Generalising §4.1. For an **open** strip of `k` quads (`k + 1` rungs):

- **Verts:** `+N·(k + 1)` — `N` midpoints per rung.
- **Edges:** `+N·(k + 1)` rung sub-edges *added* (each rung becomes
  `N + 1` segments, i.e. `+N` edges) `+ N·k` connecting cuts (one per
  level per strip quad) `= +N·(2k + 1)`.
- **Faces:** `+N·k` — each strip quad becomes `N + 1` quads.

So an open `1 × k` strip's `cuts = N` deltas are exactly `N` times the
`cuts = 1` deltas of §4.1. For the §2 1×3 strip (`k = 3`: 8 V / 10 E /
3 F): `N = 2` gives `+8 V / +14 E / +6 F` → 16 V / 24 E / 9 F; `N = 3`
gives `+12 V / +21 E / +9 F` → 20 V / 31 E / 12 F.

For a **closed** strip of `k` quads (`k` rungs, the ring a closed
cycle):

- **Verts:** `+N·k`.
- **Edges:** `+N·k` rung sub-edges `+ N·k` connecting cuts `= +2N·k`
  (the wrap-around connecting cut closes each of the `N` rings, exactly
  as the single wrap closes the one ring in §4.1).
- **Faces:** `+N·k`.

Again `N` times the §4.1 closed deltas. For a closed `k = 4` band
(8 V / 12 E / 4 F): `N = 2` gives `+8 V / +16 E / +8 F` →
16 V / 28 E / 12 F; `N = 3` gives `+12 V / +24 E / +12 F` →
20 V / 36 E / 16 F.

#### 6.1.4 Placement (`interp_mode = LINEAR`)

Generalising §5. For LINEAR placement each cut vert `m_i^j` lands at the
straight chord point `(1 - t_j)·a_i.co + t_j·b_i.co` with
`t_j = j / (N + 1)` — the `N` evenly-spaced interior points of rung
`e_i`'s chord. So the `j`-th cut ring is the locus of the `t_j`-points
across all rungs: a polyline (or closed loop) sitting `t_j` of the way
across the strip, parallel to the two rails. The midpoint attributes
(per-vert customdata and the per-loop customdata of every loop that
gains `m_i^j` as a corner) are the two-source-linear blend of the rung's
endpoints at `t_j`, the same rule §3 / §5 use at `t = 0.5`. Because each
position is a single lerp at a rational `t_j`, the LINEAR `cuts = N`
result is bit-stable up to the canonical position quantum, exactly as
the core (§5) is; the `smooth` / profile bulge (§6.3) and the non-linear
interp modes (§6.2) are what introduce the displacement that needs
tolerances — and the `N`-row band is where that bulge does its most
visible work, bowing the intermediate rings outward into a rounded
cross-section.

### 6.2 `interp_mode` — LINEAR vs PATH vs SURFACE

`LINEAR` (the core) places each cut vert on the straight chord of its
rung. `PATH` instead routes the new ring along the strip's **edge path** —
following the polyline of the rails so the cut rings hug a bent strip
rather than chording across it. `SURFACE` estimates a smooth surface
through the strip and places the cut rings on it (a tangent/Bezier
interpolation), giving a rounded result even at `smooth = 0`. Both
non-linear modes change only the *positions* of the inserted verts, never
the topology of §3–§4. Deferred row; the placement math is not distilled.

### 6.3 `smooth` / `profile_shape` / `profile_shape_factor` — the bulge

`smooth` pushes the inserted rings off the flat chord toward a rounded
cross-section (analogous to the off-chord offset of
[`SUBDIVIDE_EDGES.md`](SUBDIVIDE_EDGES.md) §9.1, but applied across the
strip rather than along a single edge). `profile_shape` selects the
falloff curve of that bulge (the same falloff-curve family as the smooth
falloff in `subdivide_edges`), and `profile_shape_factor` scales how much
the intermediate rings are shrunk or expanded — the profile's amplitude.
All three are no-ops at their defaults (`smooth = 0`,
`profile_shape_factor = 0`), so the core stays on the chord. Deferred row;
the profile math (which leans on per-vertex normals / tangents, like the
`subdivide_edges` §9.1 arc) is not distilled.

### 6.4 `faces.out` output slot

The new fill faces are emitted in the `faces.out` buffer for selection
flush. It is BMOP-framework plumbing, not part of the algorithm proper,
and depends on a capturing FFI variant. Deferred row.

---

## 7. Equivalence and testing

Two subdivide-edge-ring implementations are compatible if, for every
`(edges, cuts)` tuple and every input mesh, the post-subdivide meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Fill-face identity reshuffling.** Which fill quad keeps the original
  strip quad's identity, and the order of the `faces.out` buffer, depend
  on the ring-walk start rung and split order. The canonical comparison is
  tolerant of face/edge identity reshuffling; what is pinned is the *set*
  of fill quads (their corner rings) and the cut-ring vert positions.

- **Ring-walk start and direction.** The seed rung and the direction the
  ring walk proceeds are construction artefacts. Because the fill is the
  same straight cross-cut on every strip quad regardless of which rung
  seeded the walk, both backends produce the same cut ring; the canonical
  form is tolerant of the residual ordering differences.

- **Floating-point determinism on cut positions.** Core cut verts are a
  single lerp at `t = 0.5`; for `interp_mode = LINEAR`, `smooth = 0` the
  result is bit-stable up to the canonical position quantum. The
  non-linear interp modes and the `smooth` profile introduce
  trig/tangent math and need tolerances.

Strong A/B cases to cover (building on the fixtures in
`bmesh-compat-tests/src/fixtures.rs`):

- **Open quad strip, single ring, `cuts = 1`.** A `1 × k` strip of quads,
  one rung selected. Pins the §2 ring trace (boundary termination at both
  ends), §3 per-rung midpoint, and §4 straight-cross fill: `k` strip quads
  → `2k` quads, the new ring running down the middle. This is the
  foundational scaffold.

- **Closed quad band, single ring.** A band of quads closing on itself,
  one rung selected. Pins the §2.1 cycle-closure termination and the
  wrap-around connecting edge of §4.1.

- **Strip ending at a non-quad.** A quad strip capped by a triangle or
  n-gon. Pins the §2.1 non-quad termination (the ring stops at the
  non-quad's rung).

- **`cuts ≥ 2` open strip and closed band.** The §6.1 multi-ring band:
  `cuts = N` inserts `N` parallel rings, splitting the strip into `N + 1`
  quad rows (`(N + 1)·k` quads). Pins the §6.1.1 multi-cut of each rung
  into `N + 1` segments, the §6.1.2 level-aligned ladder fill (level `j`
  on one rung pairs with level `j` on the next), and the §6.1.3
  element-count deltas (open: `N` times the §4.1 open deltas; closed: `N`
  times the §4.1 closed deltas, with the wrap-around cut closing each of
  the `N` rings). An open `1 × 3` strip at `N = 2` lands 16 V / 24 E /
  9 F; a closed `k = 4` band at `N = 3` lands 20 V / 36 E / 16 F.
