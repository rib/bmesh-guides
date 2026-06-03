# Create Vert

This document describes the **create-vert** operation: BMesh's "insert a single
vertex at a given coordinate" tool (the editor's click-to-place-a-vertex
command). It is the smallest *constructive* operator in the catalogue — the
constructive counterpart of the do-nothing-to-topology orientation tools
([`REVERSE_FACES.md`](REVERSE_FACES.md)) and the simplest member of the
element-creation family. It takes a single coordinate `co`, makes **one** new
loose vertex there, and surfaces that vertex in an output slot. It creates no
edge, no face, and touches no existing element.

Create-vert is a **thin wrapper** over the vertex-create primitive of the
[radial-edge kernel](../RADIAL_EDGE_STRUCTURE.md): its entire body is "make a
vertex at `co`, mark it as freshly created, and report it". There is no walk, no
surgery, no interpolation, and no decision-making — the operator is interesting
mostly as the canonical example of *how a constructive BMOP wires a new element
into its output slot and selection*, and as the building block click-create and
several primitive constructors lean on.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `co` | a 3-component coordinate (`Vec3`) | `(0, 0, 0)` | The position of the new vertex in mesh space. The vertex is created at exactly this coordinate; nothing snaps, rounds, or de-duplicates it (§4). |

The operator emits exactly **one output slot**:

| Output slot | Type | Meaning |
|---|---|---|
| `vert.out` | a vertex element buffer | The single newly-created vertex. Always exactly one element on success (§3.2). |

There is no flag parameter, no example-vert input, no de-duplication toggle, and
no count — create-vert makes precisely one vertex per invocation. A caller that
wants *n* vertices invokes it *n* times (or, more usually, reaches for a
higher-level constructor that batches the creates).

> **No `co` is "special".** Two invocations with the same `co` produce **two
> distinct coincident vertices** — create-vert never consults existing geometry
> to merge or reuse (§4). This is the deliberate contrast with the
> de-duplicating element-create paths (an edge- or face-create with a
> "no-double" flag), which create-vert has no analogue of: a vertex has no
> endpoints to match against, so "is there already a vertex like this?" is not a
> question the operator asks.

---

## 2. The new vertex's state

A freshly-created vertex has a fully-defined initial state. Three things are
worth spelling out because they are the observable contract a compatible
implementation must reproduce:

### 2.1 Position

The vertex's coordinate is set to `co` verbatim. This is the one piece of
caller-supplied data and the only thing that distinguishes one create-vert call
from another.

### 2.2 Customdata — default-initialised, never copied

Because create-vert takes **no example vertex**, every per-vertex customdata
layer the mesh carries is initialised to that layer's **default value** on the
new vertex — the same zero/identity fill a layer reports for an element that has
never been written. Concretely:

- A float layer reads back `0.0`, an integer layer `0`, a vector layer the zero
  vector, a colour layer its layer-defined default — whatever the layer's
  "unset" value is.
- The cached vertex **normal** is initialised to the zero vector `(0, 0, 0)`.
  A loose vertex has no incident faces to average, so it has no meaningful
  geometric normal until it is wired into geometry; the zero vector is the
  same all-zero fallback a degenerate element carries
  ([`BMESH.md`](../BMESH.md) §11.1.4). This is *not* derived from `co`.

This is the sharp distinction from the **example-vertex** create primitive
([`BMESH_API.md`](../BMESH_API.md) §3), which copies customdata (and the cached
normal) verbatim from a supplied template vertex. The `create_vert` BMOP itself
deliberately uses the *no-example* form, so its new vertex always starts from
layer defaults. (An implementation that exposes an example-copying variant
should treat that as a *separate* entry point, not a parameter of this
operator — the BMOP surface has no `example` slot.)

### 2.3 Header flags — cleared, then marked

The new vertex's persistent header flags (select, hide, tag, …) all start
**cleared** — the element-create primitive zeroes the header flag word, so a
just-created vertex is unselected, unhidden, and untagged regardless of any
ambient selection state.

The operator then participates in the BMOP framework's **output-flag**
convention, which is the part worth understanding because it is shared by every
constructive operator:

- During execution the operator sets a transient *operator tool-flag* (a
  per-run scratch bit, distinct from the persistent header flags) on the vertex
  it just made, marking it as "new this run".
- At the end it harvests every element carrying that tool-flag into the
  `vert.out` slot. For create-vert this is exactly the one new vertex.

The persistent **select** bit is a separate matter. The bare BMOP does **not**
set the header select bit on the new vertex — the vertex it surfaces in
`vert.out` is unselected at the header level. Selection of operator output is a
*post-execution* concern: the editor-facing path that wraps the BMOP flushes the
`vert.out` slot into the mesh selection after the operator returns (the standard
"select the geometry this tool produced" convention shared across BMOPs). So the
observable rule is:

- **At the kernel/BMOP boundary** (what a parity oracle calling the bare
  primitive sees): the new vertex's header flags are all clear; it is reported
  in `vert.out` via the tool-flag, not via the select bit.
- **At the editor boundary** (what a user sees): the new vertex ends up
  selected, because the wrapper selects `vert.out`.

A loopmesh `create_vert` should make the new vertex with cleared header flags
and return it (the equivalent of `vert.out`); whether to *then* select it is the
caller's call, exactly as in BMesh.

---

## 3. Algorithm, end to end

```rust
fn create_vert(mesh: &mut Mesh, params: CreateVertParams) -> Vertex {
    // 1. Make one vertex at `co`. No example vert: customdata is
    //    default-initialised, the cached normal is zeroed, and the
    //    header flags start cleared (§2).
    let v = mesh.vertex_create(params.co, /*example=*/ None);

    // 2. Mark it with the run's "new element" operator tool-flag so the
    //    framework can harvest it into the output slot (§2.3).
    mesh.op_flag_enable(v, ELE_NEW);

    // 3. The framework gathers every ELE_NEW-flagged vert into `vert.out`.
    //    For create-vert that is exactly this one vertex.
    v // == the sole element of vert.out
}
```

### 3.1 No Euler operator

Create-vert introduces **no Euler operator**. Making a loose vertex does not
mutate any cycle — a vertex with no incident edge has an empty disk cycle, sits
in no radial cycle, and bounds no loop cycle (see
[`RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §4.2 for the three
cycles). The vertex-create primitive simply allocates a new element, fills in
its position / flags / customdata, and bumps the vertex count. Every cycle
invariant is trivially preserved because the new vertex participates in none of
them yet.

### 3.2 Element-count delta

Exactly one vertex is added; no edge, loop, or face is created or killed:

```
ΔV = +1   ΔE = 0   ΔLoop = 0   ΔF = 0
```

The operator never fails on valid input — there is no precondition a coordinate
can violate — so `vert.out` always carries exactly one element after a
successful call.

---

## 4. No de-duplication, no snapping

Create-vert is intentionally **literal**: it places a vertex at `co` and does
nothing else. In particular it does **not**:

- merge the new vertex with a coincident existing vertex (there is no "no-double"
  behaviour for vertices — contrast edge/face create, which can reuse an existing
  element);
- snap `co` to a grid, an existing vertex, or a plane;
- create any connecting edge to nearby geometry.

So invoking create-vert twice with identical `co` yields **two** vertices at the
same location, joined to nothing. If a caller wants merge-on-create semantics,
that is a *composition* — create-vert followed by a
[remove-doubles](REMOVE_DOUBLES.md) / [weld](WELD_VERTS.md) pass — not a feature
of this operator. Keeping create-vert literal is what lets the higher-level
constructors that batch many creates decide their own de-duplication policy
rather than inheriting one.

---

## 5. Equivalence and testing

Two create-vert implementations are compatible if, for every coordinate `co`,
the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — which, for this operator,
reduces to "both meshes gained exactly one loose vertex at the quantised
position `co`, and nothing else changed". The observable contract:

- **Topology / counts** — one new loose vertex; `ΔE = ΔF = 0` (§3.2). The new
  vertex sits in no edge and no face, so a topology-only canonical form sees it
  as an extra isolated vertex at `co` and nothing more.
- **Position** — the new vertex is at `co` (within the comparison's position
  quantisation).
- **Customdata** — every per-vertex layer on the new vertex reads its **default**
  value (§2.2); a parity check that captures a vertex CD layer must see the new
  vertex carry the layer default, not a copied or interpolated value.
- **Header flags / selection** — at the BMOP boundary the new vertex's header
  flags are clear (§2.3). A topology-only canonical form does not capture header
  flags, so this axis is pinned only by an explicit flag read-back, not by the
  isomorphism comparison.

### 5.1 Canonical-form coverage note — topology pins most of it

Unlike the winding-only operators ([`REVERSE_FACES.md`](REVERSE_FACES.md) §6.1),
create-vert's headline effect **is** visible to a topology-only canonical form:
adding an isolated vertex at `co` changes the vertex set, which the canonical
form captures directly (the new vertex is a new entry in the position-bucketed
vertex list, incident to no edge or face). So a plain topology comparison
already pins the core contract — "one new loose vertex at `co`, no other change".

Two axes are *not* covered by a topology-only form and need explicit handling if
a scaffold wants to pin them:

- **Customdata default-init (§2.2).** To pin that the new vertex carries layer
  *defaults* (rather than a stray copied value), the canonical form must capture
  the relevant per-vertex CD layer (`from_*_with_layers`), and the fixture must
  register that layer. The new vertex then appears in the captured layer with
  the default value on both sides.
- **Header-flag clear / select (§2.3).** The select bit is not part of the
  topology-only canonical form. Pinning "the new vertex is unselected at the
  BMOP boundary" requires an explicit per-element flag read-back, not the
  isomorphism comparison.

### 5.2 Strong A/B cases

Building on `bmesh-compat-tests/src/fixtures.rs`:

- **Add a vertex to an empty mesh (headline).** Start from an empty mesh, create
  one vertex at a non-origin `co`, and compare topology: both sides hold exactly
  one loose vertex at `co`. The minimal pin of "one vertex, right place,
  nothing else".
- **Add a vertex to a populated mesh.** Start from a fixture that already has
  geometry (a `quad`), create one loose vertex off to the side, and compare:
  both sides hold the original geometry **plus** one new isolated vertex at `co`,
  with the original topology untouched (`ΔE = ΔF = 0`). Pins that create-vert is
  purely additive and disturbs nothing existing.
- **Two creates at the same `co` make two vertices (no-double contrast).**
  Invoke create-vert twice with identical `co` and confirm both sides hold **two**
  coincident loose vertices, not one. Pins the §4 "no de-duplication" contract —
  a regression that merged coincident creates would land one vertex and diverge.
- **Customdata default on the new vertex (documented).** With a per-vertex CD
  layer registered on the fixture, the new vertex reads the layer default on
  both sides (§2.2). Pinned only when the canonical form captures the layer
  (§5.1); listed here as the natural CD-axis follow-up.

---

## 6. Edge cases

- **Empty mesh.** Create-vert on an empty mesh yields a one-vertex mesh — the
  common click-create-the-first-vertex case. No precondition to satisfy.
- **Coincident with an existing vertex.** `co` equal to an existing vertex's
  position produces a *second*, distinct vertex there; no merge (§4).
- **Repeated identical `co`.** Each call makes its own vertex; *n* calls at one
  coordinate make *n* coincident vertices.
- **Customdata layers present.** The new vertex carries each layer's default;
  nothing is copied from any existing vertex (§2.2).
- **Ambient selection.** Irrelevant to the new vertex's header state — it starts
  unselected regardless (§2.3); only the editor wrapper's post-pass selects it.
- **No failure mode.** Any finite coordinate is valid; the operator always
  succeeds with exactly one element in `vert.out` (§3.2).

---

## 7. Relationship to neighbouring operators

- **The vertex-create kernel primitive**
  ([`BMESH_API.md`](../BMESH_API.md) §3) is what create-vert wraps. Create-vert is
  precisely "call the no-example vertex create, mark the result with the run's
  new-element tool-flag, and report it in `vert.out`". The example-copying form
  of the primitive (which clones customdata from a template vertex) is a
  *different* entry point, not reachable through this BMOP (§2.2).

- **The primitive constructors** (the box / grid / circle / cone builders) are
  the chief internal consumers: each lays down its lattice of vertices with the
  same loose-vertex create, then wires edges and faces between them. Create-vert
  is the single-vertex, no-batching face of that shared "make a vertex" step.

- **per-vertex extrude** ([`EXTRUDE.md`](EXTRUDE.md)) is the contrast that
  *does* connect: where create-vert makes a loose vertex attached to nothing,
  per-vertex extrude duplicates an existing vertex **and** spawns a wire edge
  joining the original to its duplicate. Both add a vertex, but only extrude adds
  connectivity.

- **remove-doubles / weld** ([`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md),
  [`WELD_VERTS.md`](WELD_VERTS.md)) are the cleanup operators a caller composes
  *after* create-vert when merge-on-create is wanted (§4) — create-vert
  deliberately never merges, so the de-duplication policy stays with the caller.
