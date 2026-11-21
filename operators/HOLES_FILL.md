# Holes Fill

This document describes the **holes-fill** operation: the "find every open hole
in this surface (up to a size limit) and cap it" tool. The input is a *set of
edges*; the operator treats them as a boundary edge net, discovers the minimal
closed cycles those edges bound, caps each with **one face**, optionally throws
away any cap with too many sides, and finally copies the surrounding surface's
material/UV/smooth attributes (and coherent winding) into the new faces.

It is the kernel behind the editor's "fill holes" command — the tool that
patches the open boundary loops of a mesh in bulk. Where
[edgeloop-fill](EDGELOOP_FILL.md) demands the input already be clean closed
loops (one n-gon per loop) and [triangle-fill](TRIANGLE_FILL.md) tiles arbitrary
regions with a sweep triangulation, holes-fill sits between them: it accepts an
arbitrary boundary-edge selection, *discovers* the holes by a minimal-cycle
search over those edges, and caps each discovered hole with a single n-gon — then
filters the result by perimeter size and inherits attributes from the
surrounding mesh.

```
   input: a surface with a triangular hole         after holes_fill (sides=0):
   (its three rim edges are selected)              the hole capped by one tri

        ___________                                 ___________
       |  \      / |                               |  \######/ |
       |   \    /  |                               |   \####/  |
       |    \  /   |              ===>             |    \##/   |
       |     \/    |                               |     \/    |   one new
       |  (hole)   |                               |  (capped) |   triangular
       |___________|                               |___________|   face
```

The single most important classification fact — the one that resolves a standing
open item in
[`../../bmesh-parity/FOLLOWUPS.md`](https://github.com/kurn-app/bmesh-parity/blob/main/FOLLOWUPS.md) under "Fill
family ↔ CDT" — is that **holes-fill is not a triangulation operator and does not
consume the
[Constrained Delaunay triangulation prerequisite](https://github.com/kurn-app/bmesh-parity/blob/main/prerequisites/constrained_delaunay.md).**
It caps each discovered hole with *one* face whose perimeter is the hole's own
boundary cycle; there is no interior diagonal, no sweep, and no circumcircle
test. Its fill engine is a **boundary-edge minimal-cycle search** — the shared
*edgenet fill* core — not a constrained-Delaunay solver. See §1.1.

---

## 1. Parameters

At the operator (BMOP) level holes-fill takes one element buffer and one knob:

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `edges` | edge set | (required) | The boundary edges to treat as the hole rims. The operator tags exactly these edges and runs the minimal-cycle fill over the tagged subset only (§3, §4). An edge participates in a cap only while it is *fillable* — wire (no face) or boundary (exactly one face); see §4.1. |
| `sides` | int | `0` | The **maximum** perimeter vertex count a cap may have to be kept. After every hole is filled, any new face with **more than** `sides` corners is deleted (§5). `0` is the sentinel for *no limit* — every cap is kept regardless of size. |

The operator emits one output buffer:

| Output | Type | Contents |
|---|---|---|
| `faces.out` | face set | Every **new** face the operator created and kept — one n-gon per filled hole that survived the `sides` filter (§5). A hole left unfilled (too many sides, or no closable cycle) contributes nothing. |

There is **no `normal` parameter** and no `mat_nr` / `use_smooth` knob: holes-fill
does not let the caller choose orientation or material. Instead it *inherits* both
from the surrounding surface — winding is made coherent with, and material / UV /
smooth attributes are copied from, an adjacent pre-existing face (§6). Only a hole
with no adjacent existing face (a free wire loop) has no surface to inherit from;
its winding falls back to a geometric normal recompute (§6.3).

The operator carries the `NORMALS_CALC` and `SELECT_FLUSH` type flags.

### 1.1 Holes-fill is not a triangulation — no CDT dependency

This is the load-bearing classification fact. Holes-fill produces, per discovered
hole, **one face with as many corners as the hole's boundary cycle has
vertices**. It introduces no interior edge and no interior vertex inside a hole,
so there is no triangulation to compute, no "any valid triangulation"
non-uniqueness (contrast [`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §1.1 / §9), and no
circumcircle or Delaunay question of any kind. The fill engine is a graph search
over the tagged boundary edges (§4), not a geometric triangulator.

**Consequence for the CDT prerequisite.** The
[FOLLOWUPS "Fill family ↔ CDT"](https://github.com/kurn-app/bmesh-parity/blob/main/FOLLOWUPS.md) breakdown listed
holes-fill among the "likely CDT consumers." That guess resolves to **no:
holes-fill does not consume the `CdtProvider`.** It belongs with
[`edgeloop_fill`](EDGELOOP_FILL.md) on the *non-triangulating* side of the fill
family: its output is a single n-gon per hole, not a triangle soup. A loopmesh
implementation needs the shared edgenet minimal-cycle search plus an n-gon face
builder; it must not reach for a triangulation library. (The CDT remains relevant
only to fill operators whose contract is genuinely "Delaunay triangulation of a
constrained region," which this is not.) Because each cap is a single n-gon — and
because the §6 winding-coherence pass makes the cap's orientation *determinate* —
the canonical hole-in-a-surface case is **directly isomorphism-comparable**
(winding-sensitively) against BMesh, with no need for the invariant/property
comparison layer triangle-fill's raw fill requires (§8).

### 1.2 Relationship to the edgenet fill

Holes-fill is, structurally, a thin convenience wrapper over a shared **edgenet
fill** core plus two post-passes:

1. tag the input edges as the boundary net (§3);
2. run the edgenet minimal-cycle fill over the tagged net (§4) — *this is the
   shared core*;
3. apply the `sides` perimeter cap by deleting oversized caps (§5);
4. inherit surrounding attributes and coherent winding into the caps (§6).

The minimal-cycle core in §4 is the same engine the `edgenet_fill` operator is
built on; this guide documents it to implementable depth here because holes-fill
is the first of that family to be distilled. A future `EDGENET_FILL.md` would
share §4 verbatim and differ only in its pre-processing and parameters. One
caveat worth stating up front: BMesh's holes-fill passes the *boundary-edge*
tagging into the core but does **not** thread `sides` into the search — the
search runs unconstrained and `sides` is enforced afterwards by deletion (§5).
That is a deliberate "workaround" shape in BMesh, not an incidental detail; §5
explains why it is observable.

---

## 2. The structural picture

The operator is **additive over a fixed vertex set**, then selectively
**subtractive** for the `sides` cap:

- **No vertex is created.** Every corner of every cap is an existing endpoint of
  an input (or net-reachable) edge.
- **No edge is created for a simple hole.** When a hole's rim is already a closed
  cycle of tagged edges, the cap's perimeter *is* that cycle and every side
  already exists. (The shared core can in principle close a cap across a chord
  that exists in the tagged net; it never invents a brand-new edge — every cap
  side is looked up among existing edges, §4.6.)
- **One face is created per discovered hole**, spanning that hole's minimal
  boundary cycle (§4), then — if `sides != 0` and the cap is too large — deleted
  again (§5).
- **Surviving caps inherit attributes and winding** from an adjacent existing
  face (§6).

The radial-cycle consequence mirrors the other fills: each rim edge that
previously bordered exactly one face (the rim of a hole in an existing surface)
gains its cap and becomes manifold; each rim edge that previously bordered no
face (a free wire loop) gains its first face. An edge that reaches two bordering
faces stops being *fillable*; for a hole in an existing surface that is what
keeps its rim from being capped twice. A free-wire rim edge, by contrast, still
borders only one face after its single cap and therefore stays fillable — so
what stops *it* being re-capped is not loss of fillability but the overlap
rejection (§4.4); see the termination argument in §4.5.

---

## 3. Phase 1 — tagging the boundary net

The operator first marks its working set. It clears the working tag on **all**
edges and faces of the mesh, then sets the tag on exactly the input `edges`.
Everything downstream — which edges the search may step along, which faces are
"new" — is keyed off this tag.

```rust
clear_tag(all_edges);
clear_tag(all_faces);
for e in input_edges {
    set_tag(e);
}
```

Because the tag is cleared mesh-wide first, only the caller's edges are ever
considered as hole rims; the surrounding surface's edges are untagged and act
purely as context (their faces are the "existing" faces §6 inherits from).

---

## 4. Phase 2 — the edgenet minimal-cycle fill (the core)

This is the heart of the operator. Over the tagged boundary net, it repeatedly
finds the **smallest closed cycle** that can become a face and creates that
face, until no fillable tagged edge remains. The search is a **two-front
breadth-first walk** that grows outward from a seed edge along tagged edges until
the two fronts meet, closing a cycle.

### 4.1 Which edges are fillable ("step-ok")

An edge may be stepped along only when it is **tagged and not yet manifold** —
concretely, it carries the working tag *and* borders **zero or one** face (it is
wire or boundary). An edge that already borders two faces is full: capping it
again would make it non-manifold, so the search skips it.

```rust
fn fillable(e: EdgeKey) -> bool {
    is_tagged(e) && face_count_around(e) <= 1   // wire or boundary
}
```

Fillability decides which edges a walk may *cross*. A second mechanism governs
which edges *remain in the net at all*, and it treats **failed** and
**successful** seeds asymmetrically:

- A seed that closes **no acceptable cycle** (every cycle it can reach is
  refused by §4.3 or §4.4, or it can close nothing) is **removed from the
  tagged net** — untagged outright. That edge can then no longer serve as a
  path edge *or* a connecting edge for any later seed.
- A **successful** seed is different: the edges of an accepted cap **stay
  tagged**. They may be re-queued and seeded again later, since capping them
  does not retire them.

So the net shrinks monotonically as failed seeds are pruned, while a cap's own
edges remain available. There is **no global "each edge may be seeded only
once" rule** — what stops a region being capped twice is the overlap rejection
(§4.4), not a per-edge one-shot guard.

This asymmetry carries the two properties the gate relies on. Failed-seed
*removal* is what makes a per-front refusal **final** (§4.3): the very edge a
refused cycle needed to close is gone from the net, so no later seed can
reconstruct it. And the same monotonic shrinking is what **terminates** the
search even for a free wire loop, where a freshly-capped rim edge still borders
only one face and so stays fillable (§4.5) — termination comes from the net
draining, not from any seed-once bookkeeping.

### 4.2 The two-front path search

Pick any fillable edge as the seed. Its two endpoints are planted as the roots of
**two opposing fronts**, which we will call the *near* front and the *far* front
(one grows from each endpoint). The search advances both fronts outward, one
breadth-first ring at a time, stepping only along fillable edges and only onto
vertices not already claimed by the *same* front. Each newly reached vertex
records a **predecessor link** — the edge it was reached through, and the
existing face (if any) that edge borders — so a finished half-path can be
retraced by following predecessor links back to its root.

A cycle closes when a step lands on a vertex the *opposite* front has already
claimed: the two fronts have touched across a connecting edge whose two ends
belong to different fronts. At that edge the half-paths join — retrace
predecessor links from each end back to its root, then splice the near-side
half-path onto the reversed far-side half-path. The result is a closed vertex
cycle: the boundary of the smallest hole reachable from the seed.

```
   seed edge (v0,v1). The near front grows from v0, the far
   front grows from v1. They touch at the connecting edge (x,y):

        v0 --near--> ... --near--> x
        |                          |   <- connecting edge x-y: x is on the near
        v1 --far--> ... --far----> y      front, y on the far front -> the two
                                          fronts touch and the cycle closes

   cycle = [v0 .. x] ++ reverse([v1 .. y])  ->  one closed boundary cycle
```

Because both fronts advance in lockstep (breadth-first), the *first* connecting
edge found closes a **minimal-length** cycle — the search cannot return a longer
cycle while a shorter one is still reachable. This is what makes holes-fill cap a
hole with its own tight boundary rather than some meandering longer loop through
the net.

### 4.3 The spans-distinct-faces gate — only close across a genuine boundary

Not every meeting of the two fronts is a real hole. If both fronts walked only
along edges that all border the *same* existing face, the cycle they trace lies
*inside* that one face, and capping it would duplicate that face. The search
guards against this with a per-front **spans-distinct-faces** flag. A front
raises this flag the moment its path stops being confined to a single existing
face — either because it has now touched edges belonging to two different
existing faces, or because it has stepped along a wire edge (which borders no
face at all). A connecting edge is accepted **only when at least one of the two
meeting fronts has the flag raised** — i.e. the cycle genuinely separates
distinct surrounding regions (or open space) rather than sitting wholly within
one face.

This is the rule that lets holes-fill run safely over a selection that happens to
include interior edges of an existing surface: a cycle that would merely re-cap
part of a single existing face is refused.

**The flag is per-front, seeded from the seed edge, and the connecting edge is
not consulted.** Three details make this gate implementable — and they are the
details that separate it from a tempting but *wrong* simplification:

1. **Seeded from the seed edge's face.** A front does not start "unconfined";
   it starts confined to whatever face the *seed* edge borders. If the seed edge
   is wire (borders no face), both fronts start with the flag already raised
   (the cycle touches open space from the outset). Otherwise both fronts start
   confined to the seed edge's single bordering face, and each subsequent step
   compares the stepped edge's bordering face against the face the front is
   currently confined to.
2. **Sticky.** Once a front's flag is raised it stays raised for the remainder of
   that front's growth — a front that has left the seed face never "re-confines."
3. **The connecting edge's own face is never folded in.** Acceptance consults
   only the two *meeting fronts'* accumulated flags, not the face (or wireness)
   of the connecting edge across which they touch. The connecting edge is the one
   edge of the cycle that neither front traversed as a path step, so its face
   plays no part in the decision.

Detail (3) is the load-bearing one. The gate is **not** equivalent to the
whole-cycle test "the cycle's edge set borders ≥ 2 distinct faces, or contains a
wire edge." Those two tests agree only when the distinguishing edge is one a
front actually *traversed*. They diverge precisely when the **only** edge that
escapes the seed face is the connecting edge itself: each front then stays
confined to the single seed face, so the per-front gate **refuses**, while a
whole-cycle test — seeing the connecting edge's wire-ness or third face — would
**accept** and stack a spurious cap.

This divergence is reachable with a stray interior-edge net inside one existing
face. Take an isolated quad `0-1-2-3` (the lone face) plus a wire diagonal
`(0,2)`, and select `{(0,1), (1,2), (0,2)}`. The minimal cycle is the triangle
`0-1-2`: two quad-perimeter edges (each bordering the one face) plus the wire
diagonal.

**Whether this triangle is refused is a property of the gate *and the seed
order*, not of the gate alone.** The seed fixes the two roots, and that in turn
fixes which edge ends up as the bare connecting edge — so the three seedings of
this fixture do not all agree:

- **Seed the perimeter edge `(0,1)` first** — which is what the fill does, since
  it draws seeds in mesh/insertion order and a perimeter edge precedes the wire
  diagonal. Roots are `0` (near) and `1` (far). The far front reaches the apex
  `2` along the *perimeter* edge `(1,2)`, still confined to the face; the near
  front sits at root `0`. The two fronts meet across the wire diagonal `(0,2)`,
  the bare connecting edge between the roots. Neither front traversed a wire or a
  second face, the connecting edge's wire-ness is not consulted, so both flags
  stay low and the gate **refuses**. This is the path the operator actually
  takes, and the cap is declined.
- **Seed `(1,2)` instead.** Roots are `1` (near) and `2` (far). The far front
  now *traverses* the wire diagonal `(0,2)` as a path step to reach `0`, which
  raises its flag (a wire step always raises the flag, detail 1). The fronts
  then meet across `(0,1)`, and because the far flag is up the gate would
  **accept** — here the wire is a traversed path edge, not the connecting edge.
- **Seed the wire diagonal `(0,2)` itself.** Both fronts start flag-raised
  (detail 1: a wire seed lifts both flags from the outset), so the gate would
  **accept**.

So this configuration is refused *because* the fill seeds a perimeter edge first
and the two fronts then bridge across the wire — **not** because the gate
refuses it under every seeding. (A whole-cycle gate, by contrast, sees the wire
diagonal in the edge set under *any* seeding and caps the interior triangle — a
spurious overlap regardless of seed order.)

**A refused seed is removed from the net, which is what makes the refusal
final.** The "seed `(1,2)` would accept" branch above never actually runs,
because of *how* a failed seed is retired (§4.1). When the first seed `(0,1)`
closes no acceptable cycle it is not merely barred from being seeded again — it
is **removed from the tagged net outright** (untagged), so it can serve as
neither a path edge nor a connecting edge for any later seed. With `(0,1)` gone,
a subsequent seed of `(1,2)` can no longer meet its opposing front across
`(0,1)` — the connecting edge it needed is simply not there — so it closes no
cycle either and is removed in turn, and likewise for `(0,2)`. The net drains to
empty and the interior triangle is never capped.

This finality therefore rests on **net-removal of failed seeds, not on a
"seed each edge only once" rule**. If a refused seed merely stopped being
*offered* as a seed but stayed in the net as a still-fillable edge, the `(1,2)`
seeding would later reconstruct the triangle (far front traverses the wire,
raises its flag, accepts across the still-present `(0,1)`). It is precisely
because the failed seed's edge is pruned from the net that no such
reconstruction is reachable.

A correct implementation therefore tracks the flag **per front**, seeds it from
the seed edge's bordering face, propagates it stickily as each front grows, and
at a meeting consults only the two fronts' flags — never the connecting edge's
own face. To match the oracle on this fixture it must additionally **seed in
BMesh's order** (a face-bordering edge before the wire diagonal, so the wire
lands as the bare connecting edge) and **remove a failed seed's edge from the
net** (so the refusal cannot be undone by a later seeding). Implementing the
gate as a property of the assembled whole-cycle edge set over-accepts on exactly
the interior-edge-net configuration above, regardless of seed order.

### 4.4 The overlap rejection

Even a cycle that passes the spans-distinct-faces gate must not duplicate
geometry. Before a connecting edge is accepted, the candidate cycle is checked
against the faces already present: if every vertex of some existing face also
appears among the candidate cycle's vertices — so the new cap would lie directly
over a region that face already covers — the candidate is refused and the search
keeps looking for another connecting edge. This stops holes-fill from stacking a
second face on top of a region that is already faced.

### 4.5 Minimality refinement and termination

A path found in the very first breadth-first ring is accepted as-is — it is
trivially the shortest possible. A path that took several rings to close is
**re-examined**: the search re-seeds from the edges of the candidate cycle to
confirm none of them can reach a *shorter* closable cycle. If a shorter one is
found, it replaces the candidate. This keeps the fill from committing to a long,
meandering cap when a tighter cycle is available, so the caps it builds stay
small and well-formed.

Once a cap is created (§4.6) the search moves on to the next seed drawn from the
tagged net, preferring edges around the cap just made — including its own rim
edges, which stay tagged and so may be seeded again — so a hole adjacent to the
one just filled is discovered next. The outer loop keeps pulling seeds from the
tagged net until the net yields none that produces a cap; failed seeds are pruned
from the net as they are tried (below), so the supply is strictly consumed even
though successful caps leave their edges in place.

Termination does **not** rest on every cap turning its rim manifold. That holds
for a hole in an existing surface (its rim edges go from one bordering face to
two, so they drop out of the fillable set, §4.1) but **not** for a free wire
loop: capping a wire loop takes each rim edge from zero bordering faces to one,
and a boundary edge with a single face is still fillable under §4.1. What
actually bounds the loop is twofold:

1. **Failed seeds are pruned from the net.** A seed that closes no acceptable
   cycle is removed from the tagged net (§4.1), so it is never available again —
   as a seed, a path edge, or a connecting edge. The net therefore shrinks
   monotonically with every fruitless seed. (Note this is *not* a "seed each
   edge at most once" rule: a successful cap's rim edges stay tagged and may be
   re-queued — see point 2 for what stops them re-capping.)
2. **The overlap rejection (§4.4) refuses the duplicate back-side cap.** A
   successful cap's rim edges stay tagged and fillable (a freshly-capped wire
   rim still borders only one face), so they *can* be re-queued as seeds. But a
   seed on the now-boundary rim that tries to close the *same* cycle from the
   other side produces a candidate covering a region the just-created cap already
   covers; §4.4 refuses it, and that now-failed seed is then pruned by point 1.
   No rim is capped twice even though its edges stay nominally fillable.

Together these guarantee the fill halts and no hole is double-capped, for both
the surface-hole and the free-wire-loop case: every seed attempt either creates
one of finitely many caps or is removed from the net, and the net never grows.
Because point 1 prunes rather than merely flagging, point 2 is doing real work —
without the overlap rejection a re-queued rim edge could re-cap the back side; a
one-shot-seed guard would mask that bug instead of exposing it.

### 4.6 Building the cap face

With a closed vertex cycle in hand, the cap is created as a **single n-gon** over
that cycle. Each side of the n-gon is looked up among existing edges (the cycle
walked along existing tagged edges, so every side already exists) — the operator
does **not** invent edges. The new face is tagged "new" so the later passes (§5,
§6) can find exactly the faces this operator created. At creation time the cap's
winding is whatever the cycle walk produced; it is *not* yet coherent with the
surroundings — that correction happens in §6.

---

## 5. Phase 3 — the `sides` perimeter cap (post-fill deletion)

The `sides` parameter is **not** a search-time constraint. The minimal-cycle fill
of §4 runs to completion first, capping *every* discoverable hole regardless of
size. Only afterwards, if `sides != 0`, does the operator walk the new faces and
**delete** any whose corner count exceeds `sides`:

```rust
if sides != 0 {
    for f in new_faces {
        if corner_count(f) > sides {
            kill_face(f);   // leaves the hole open again
        }
    }
}
```

A hole whose boundary has `sides` or fewer vertices is kept; one with more is
filled and then removed, leaving that hole open in the final mesh. `sides == 0`
skips the deletion entirely, so every cap survives.

This "fill-then-delete" shape (a deliberate workaround in BMesh, because the size
limit is not threaded into the search) has two parity-relevant consequences a
faithful implementation must reproduce:

- **The cap of an oversized hole is genuinely created and then killed.** A naive
  implementation that instead *declines to seed* oversized holes can diverge,
  because creating a cap turns its rim edges manifold (§4.1) and re-queues them —
  which can change whether and how an *adjacent* smaller hole is discovered
  before the oversized cap is deleted. The observable contract is: search as if
  unconstrained, then remove oversized caps.
- **The size test is on the cap, not the input.** `sides` bounds the number of
  corners of the *created face*, which equals the discovered minimal-cycle
  length — not the raw count of selected edges.

For the common case (one selected closed rim of `n` edges → one `n`-gon cap), the
cap's corner count is exactly `n`, so `sides = n` keeps it and `sides = n − 1`
removes it — the clean contrast that pins this parameter (§8).

---

## 6. Phase 4 — attribute inheritance and winding coherence

After the surviving caps are settled, holes-fill copies the *surrounding*
surface's attributes into them and makes their winding coherent. This is run as a
flood-fill over the new faces, pulling data across each shared edge from an
adjacent **existing** (untagged-as-new) face. Two independent things are
inherited, both enabled for holes-fill:

### 6.1 Custom-data inheritance (`use_data`)

For each new cap adjacent to an existing face, the cap inherits the existing
face's **face attributes** (material index, smooth flag, face-domain custom-data)
and its **loop attributes** (per-corner data such as UVs and vertex colours,
copied across the shared boundary). The flood propagates outward, so a cluster of
several caps filling one large multi-loop hole all end up carrying the
surrounding surface's attributes, inherited transitively from the first cap that
touched existing geometry.

This is why holes-fill needs no `mat_nr` / `use_smooth` knob: the patch is made
to *match its surroundings* rather than take caller-specified values.

### 6.2 Winding coherence (`use_normals`)

Two faces sharing a manifold edge have coherent normals exactly when they
traverse that shared edge in **opposite** directions (the same coherence rule as
[`TRIANGLE_FILL.md`](TRIANGLE_FILL.md) §4 and [`EDGELOOP_FILL.md`](EDGELOOP_FILL.md)
§5). For each cap adjacent to an existing face, the operator compares the
direction the cap traverses the shared edge against the direction the existing
face traverses it; if they agree (same direction → incoherent), the cap is
**flipped** so the patched surface comes out with consistent normals.

```
   existing surface traverses the shared edge  1 -> 0.

   cap traverses 0 -> 1 (opposite)  -> coherent  -> keep
   cap traverses 1 -> 0 (same)      -> incoherent -> flip the cap
```

Because winding is settled by this coherence pass — not by the arbitrary §4.6
walk order — the cap of a hole in an existing surface has a **determinate**
orientation, which is what makes the canonical case winding-sensitively
comparable (§8).

### 6.3 The isolated-cap fallback

A cap that the flood never reaches — a hole with **no adjacent existing face**,
i.e. a fully free wire loop — has no surface to inherit from. Its attributes stay
at their defaults and its winding cannot be coherence-corrected. For these
unreached caps the operator instead **recomputes a geometric face normal** from
the cap's own winding (a recalc-normals pass), so the face at least has a
well-defined normal vector. The resulting orientation is *not* geometrically
determined (it depends on the §4.6 walk order, exactly as a free loop's winding
is non-determinate in [`EDGELOOP_FILL.md`](EDGELOOP_FILL.md) §5), so an A/B test
of the free-wire case must be orientation-tolerant (§8).

---

## 7. Edge cases

- **Empty / under-edged input.** Fewer than three fillable edges can close no
  cycle; the search finds nothing and the operator creates nothing. `faces.out`
  is empty.
- **A simple hole in a surface (the canonical case).** One selected closed rim of
  `n` edges, each bordering one existing face, is capped by one `n`-gon, wound
  coherently with the surface (§6.2) and inheriting its attributes (§6.1). This
  is the directly-isomorphism-comparable case (§8).
- **A free wire loop (no surrounding surface).** Capped by one n-gon, but with no
  surface to inherit from: attributes stay default and winding goes through the
  §6.3 geometric-normal fallback (orientation non-determinate).
- **`sides` smaller than a hole's perimeter.** The hole is filled, then its cap
  is deleted (§5), leaving it open. With `sides = 0` the same hole stays filled.
  This is the parameter contrast pair (§8).
- **Multiple holes in one call.** Each discoverable hole is capped independently
  in the single invocation; the output is one cap per surviving hole. The fill
  loop (§4.5) re-queues rim edges so adjacent holes are found in turn.
- **A selection that is exactly an existing face's own boundary.** Selecting all
  edges of an existing face (each bordering that one face, none wire) is refused:
  the §4.3 gate keeps both fronts confined to that single face so neither flag
  rises, and the §4.4 overlap rejection independently sees that the candidate
  cycle's vertices are exactly the existing face's — both deciders agree, so no
  duplicate cap is made.
- **A selection that includes interior edges of an existing face.** The
  spans-distinct-faces gate (§4.3) refuses to close a cycle that lies within a
  single existing face, and the overlap rejection (§4.4) refuses a cap that would
  duplicate existing geometry — so stray interior selections do not produce
  spurious caps. For the per-front gate's harder case — a stray net whose *only*
  wire or distinct-face edge is the meeting edge, e.g. an isolated quad plus a
  wire diagonal selected as two perimeter edges and the diagonal — the refusal
  depends on **the gate together with BMesh's seed order and failed-seed
  net-removal**, not on the gate alone: seeding a perimeter edge first (as BMesh
  does) leaves the wire as the bare connecting edge, so both flags stay low and
  the gate refuses, and the failed seed is then pruned from the net so no later
  seeding can reconstruct the triangle across the now-removed connecting edge.
  (A whole-cycle reading of the gate would wrongly cap it under *any* seeding;
  see §4.3.)
- **A hole that cannot be closed (open chain in the net).** If no two fronts ever
  meet across the tagged edges (the selection has no closable cycle), no cap is
  created for that component; the operator fills what it can and leaves the rest.
- **Non-planar hole boundary.** Holes-fill has no projection plane and does not
  require planarity: it caps any closed boundary cycle with one n-gon regardless
  of how non-planar the rim is. `NORMALS_CALC` computes a representative normal.

---

## 8. Equivalence and testing

For the canonical **hole-in-a-surface** case, holes-fill is **directly
isomorphism-comparable** against BMesh: each hole yields exactly one n-gon over a
fixed vertex/edge set (no interior diagonals, §1.1), and the §6.2 coherence pass
makes the cap's winding determinate. The contract is captured by ordinary
canonical-form equivalence ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)),
**winding-sensitively** for the surface-hole case.

- The **vertex and edge sets are exactly comparable.** The operator creates
  neither for a simple hole, so the output verts/edges are precisely the input's.
- The **face set is exactly comparable** by incidence: one n-gon per surviving
  hole, its corners exactly the hole's boundary vertices.
- **Winding is comparable winding-sensitively for a surface hole** (the §6.2 vote
  makes it determinate), but only **orientation-tolerantly for a free wire loop**
  (the §6.3 fallback leaves it walk-order dependent).
- **Inherited attributes** (material, smooth, UVs) are comparable only by a
  canonical form that captures the relevant attribute kind — a topology-only
  canonical form is blind to them. Pin a material / smooth inheritance case by
  reading the cap's slot back explicitly, or by extending the canonical form to
  capture the attribute (see "Canonical-form coverage" in the harness notes).

Strong cases to cover (built on fixtures from
`bmesh-compat-tests/src/fixtures.rs`, adding new ones as needed):

- **Simple surface hole → single n-gon (winding-sensitive).** Cap the open rim of
  a surface (e.g. a face grid with one cell omitted) and assert one cap of the
  right arity, coherent winding, the verts/edges preserved. The strict canonical
  case.
- **`sides` contrast pair.** On a hole whose boundary has `n` vertices: with
  `sides = n` (or `0`) the cap survives; with `sides = n − 1` the cap is removed
  and the hole stays open. The contrast pin is what makes the `sides` row
  meaningful — without it a regression that ignores `sides` still passes the
  "fills" half.
- **Free wire loop → single n-gon (orientation-tolerant).** Cap a free convex
  ring; assert one n-gon, orientation-tolerant isomorphism (§6.3 fallback).
- **Attribute inheritance.** Cap a hole in a surface whose surrounding faces carry
  a non-default material / smooth flag / UV layer; assert the cap inherited it
  (§6.1) — read back the cap's slot explicitly if the canonical form is
  topology-only.
- **Multiple holes in one call.** A surface with two separate holes; assert two
  caps, one per hole, in a single invocation.
- **Under-edged / unclosable input (rejection).** A sub-3-edge set or an open
  chain; assert nothing is created.

### Self-test scaffold status

The `bms_holes_fill` FFI shim (and its capturing `bms_holes_fill_out` variant,
which surfaces `faces.out`) now exists in `bmesh-sys`, driving the `holes_fill`
BMOP via its slot-form (`holes_fill edges=%eb sides=%i`). A runnable A/B
self-test scaffold has landed against it (`tests/op_holes_fill.rs`), covering the
simple surface-hole winding-sensitive cap, the `sides` keep/delete contrast pair,
the free-wire-loop orientation-tolerant fallback (§6.3), and the `faces.out` slot
as a position-keyed face multiset. Each test runs the BMesh-side operator twice —
once as the oracle, once inside a marked stand-in block — and asserts the two
canonical forms match; the stand-in block is the future replacement target for
the loopmesh path. The attribute-inheritance (§6.1) row now has its own scaffold
too (`holes_fill_surface_hole_cap_inherits_material_smooth_uv`): a hole capped on
a surface whose ring faces uniformly carry a non-default material slot, the
smooth flag, and a constant per-corner UV, pinned both by an **explicit slot
read-back** (the cap must carry the inherited material, smooth flag, and corner
UVs) and by a **layer-aware canonical equality** that captures the material
(bridged via the `mat_nr` face-header field) and the loop UV layer. The bare
topology + position canonical form is blind to inherited material / UV / smooth,
and even the layer-aware form has no bridge for the per-face smooth bit — so
smooth inheritance is pinned only by the explicit read-back. The
**multiple-holes** case now has its own pair of runnable scaffolds
(`holes_fill_two_separate_holes_cap_each_independently` and
`holes_fill_faces_out_two_separate_holes_is_two_quads`): a single invocation over
two vertex-disjoint square holes (a 5x3 face grid with two non-adjacent centre
cells omitted) caps each independently, asserting two coherently-wound quad caps
(winding-sensitive) and a `faces.out` slot of exactly two faces. Because the two
rims share no vertex or edge, the fill treats them as wholly separate cycles —
no shared seed/connecting edge, so the §4.3 spans-distinct-faces gate is never
the deciding factor. The malformed-input rejection row now has its own
cross-backend A/B arms (`tests/op_holes_fill.rs`): a **sub-3-edge set**
(`holes_fill_sub_three_edge_set_creates_nothing`), an **open chain**
(`holes_fill_open_chain_creates_nothing`), and a **face's own boundary**
(`holes_fill_face_boundary_only_refused`, the clean §4.3-decider — both backends
refuse) all pass cross-backend. The fourth sub-case — a **stray interior-edge
net inside a face** (`holes_fill_interior_wire_net_in_face_refused`, on
`Fixture::quad_with_interior_wire_diagonal`) — is the §4.3 divergence the prose
above documents: the BMesh oracle refuses the interior triangle (per-front gate),
while `LoopMesh::holes_fill`'s whole-cycle gate over-accepts and caps it. That
arm is `#[ignore]`d pending the per-front meeting-point gate in the loopmesh
implementation (the gate is the deciding factor here, since the only wire edge is
the connecting edge).
</content>
</invoke>
