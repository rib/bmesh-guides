# Symmetrize

This document describes the **symmetrize** operation: BMesh's "make the mesh
symmetric across a plane by keeping one half and reflecting it onto the other"
tool. Symmetrize takes the whole input geometry, **cuts** it along a coordinate
plane through the origin, **discards** the half on the chosen side, then
**reflects** the surviving half onto the discarded side and **welds** the
reflected copy to the survivor along the cut seam. The result is a mesh that is
exactly mirror-symmetric about the plane, built entirely from the half that was
kept.

Symmetrize is a near-twin of [`MIRROR.md`](MIRROR.md), and like mirror it is a
**thin composition** of operators that already have their own chapters. The two
differ in one structural step: mirror reflects the *whole* input selection and
welds the reflection back; symmetrize first **throws away one half**, so the
output is the kept half plus its reflection — never the original other half.
Where mirror is additive (every input element survives), symmetrize is
**destructive on the discarded side**.

End to end, symmetrize is:

1. **Bisect** the input along the symmetry plane ([`§3`](#3-the-bisect-step)),
   removing the geometry on the side the `direction` points to and snapping the
   verts that land *on* the plane exactly onto it. The bisect reports the
   surviving geometry and, separately, the **cut seam** — the verts and edges
   lying on the plane.
2. **Duplicate** the surviving half ([`DUPLICATE.md`](DUPLICATE.md)) — a
   disjoint, coincident clone, plus the source→clone `vert_map` the later weld
   needs.
3. **Reflect** the clone across the plane by negating the plane's axis
   coordinate ([`§4`](#4-reflect-and-rewind)). This is a determinant-−1
   transform, so it flips each clone face's winding once; symmetrize then
   **explicitly reverses** every cloned face, flipping the winding a second
   time. The net of the two flips returns each cloned face to the **same
   winding as its source**, so the reflected half is wound consistently with
   the kept half (this is the **opposite** of mirror, which lets the single
   reflection flip stand — §4).
4. **Weld** ([`WELD_VERTS.md`](WELD_VERTS.md)) each clone of a **seam vert** —
   a vert the bisect placed on the plane — back onto its original. Off-seam
   clones keep their reflected positions; seam clones collapse onto the
   survivors, stitching the two halves into one continuous surface across the
   plane.

Almost everything about the clone and the weld is **inherited** from those
chapters and not restated here: the closure walk and verbatim customdata copy
are duplicate's ([`DUPLICATE.md`](DUPLICATE.md) §3–§4); the
substitute-rewrite-reap surgery, the collapsed-edge / degenerate-face rules,
and the customdata-on-survivor contract are weld-verts'
([`WELD_VERTS.md`](WELD_VERTS.md) §3–§6). What *this* document adds is the
symmetrize-specific frame: the **direction** enum and which side it keeps vs
discards (§2), the bisect-and-clear step that produces the kept half and the
seam (§3), the reflect-and-rewind transform (§4), and the seam-weld map built
from the **bisect's reported seam verts** rather than from a distance test
against the originals (§5) — the sharpest divergence from mirror's seam rule.

In the operator taxonomy symmetrize is a **bisect-then-mirror** operator: it is
"cut one half away, then mirror the other" where mirror is "reflect the whole
selection and weld". The reflect + seam-weld core is shared with mirror; the
half-removal and the directional choice are symmetrize's own.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `input` | mixed element set (verts ∪ edges ∪ faces) | (required) | The geometry to symmetrize. In normal use this is the *whole* mesh, since the operator's contract is "make this geometry symmetric". The set is the bisect's `geom`, so each kind has to be named itself: naming a face does not name its edges and vertices ([`BISECT_PLANE.md`](BISECT_PLANE.md) §1). An edge that is not named is not cut, and a vertex that is not named is not discarded. |
| `direction` | enum (six ±axis directions, §2) | (required) | Which **half is kept** and, equivalently, which axis the reflection negates. One of `−X, −Y, −Z, X, Y, Z` (§2). The plane is always the coordinate plane through the **origin** perpendicular to the chosen axis; `direction` selects both the axis and which side of it is the source the result is built from (the named half is kept; the opposite half is discarded and overwritten by the reflection). |
| `dist` | float | (required) | The on-plane tolerance handed to the bisect (§3): a vert whose axis coordinate is within `dist` of zero is treated as lying **on** the plane — it is snapped exactly onto the plane and becomes a **seam vert** (welded, not duplicated-and-reflected). It plays the role mirror's `merge_dist` plays, but it is consumed by the **bisect's** on-plane test, not by a separate post-reflect distance test (§5). |
| `use_shapekey` | bool | `false` | Forwarded to the reflect (scale) step so shape-key positions are transformed alongside the base positions. A shape-key-model convenience with no effect on topology or on the base-mesh seam; a loopmesh consumer without a shape-key model can ignore it. |

The operator emits one output slot:

- `geom.out` — everything in the bisect's `geom.out`, and the clones that the seam weld
  (§5) left alone: every cloned vertex that was not welded, and every cloned edge and face
  with no welded vertex. The discarded half is gone. The list holds the vertices first, then
  the edges, then the faces, each kind in storage order after the weld
  ([`../BMESH.md`](../BMESH.md) §3).

The kept half and the clones are not two runs in that list. The clones take the slots that
the bisect freed, the most recently freed slot first
([`BISECT_PLANE.md`](BISECT_PLANE.md) §4.2), so they can come before, between or after the
kept elements. The order of `geom.out` therefore depends on the order in which the bisect
deletes the discarded half.

`geom.out` is not the whole mesh around a welded seam. A cloned face at the seam stays in the
mesh, but the weld rebuilds it, which takes it off the list
([`WELD_VERTS.md`](WELD_VERTS.md) §5.3.1). The same goes for the edges that replace clone
edges with one end on the seam. Their counterparts on the kept side are listed, because the
weld map has only clones as keys. To build the list, leave out each clone that is, or uses, a
key of the weld map, before the weld. Add the bisect's `geom.out`, and put each kind in
storage order. Checking afterwards which handles are still live keeps the rebuilt faces, which is
wrong.

There is no `matrix` parameter (unlike mirror): the symmetry plane is always a
coordinate plane through the origin, fixed by `direction`. There is no separate
`mirror_u` / `mirror_v` UV-flip: symmetrize copies the clone's loop customdata
verbatim (duplicate's contract) and does **not** offer a UV-mirror pass.

---

## 2. The direction enum — which half is kept

`direction` is a single enum with six values, naming a signed axis. **The
named half is the one that is kept and reflected**; the opposite half is
discarded:

| `direction` | value | axis | plane | half **kept & reflected** | half **discarded** |
|---|---|---|---|---|---|
| `−X` | 0 | X | `x = 0` | the `x < 0` (negative-X) side, reflected onto `x > 0` | the `x > 0` side |
| `−Y` | 1 | Y | `y = 0` | the `y < 0` side, reflected onto `y > 0` | the `y > 0` side |
| `−Z` | 2 | Z | `z = 0` | the `z < 0` side, reflected onto `z > 0` | the `z > 0` side |
| `X` | 3 | X | `x = 0` | the `x > 0` (positive-X) side, reflected onto `x < 0` | the `x < 0` side |
| `Y` | 4 | Y | `y = 0` | the `y > 0` side, reflected onto `y < 0` | the `y < 0` side |
| `Z` | 5 | Z | `z = 0` | the `z > 0` side, reflected onto `z < 0` | the `z < 0` side |

Two derived quantities drive the whole operator, both computable from
`direction` alone:

- **The axis** is `direction mod 3` (so `−X` and `X` share axis X, etc.).
- **The plane normal** points in the **positive** axis direction for the three
  *negative-named* directions (`−X, −Y, −Z`, values 0–2) and in the
  **negative** axis direction for the three *positive-named* directions
  (`X, Y, Z`, values 3–5). The bisect always clears the geometry on the
  **positive side of this normal** (§3). So for a *negative-named* direction
  the normal is `+axis` and the cleared (discarded) half is the **positive**
  side — leaving the **negative** half as the survivor; for a *positive-named*
  direction the normal is `−axis` and the cleared half is the **negative**
  side, leaving the **positive** half as the survivor.

The mnemonic that falls out of the table: **a positive-named direction (`X`,
`Y`, `Z`) keeps the positive half and reflects it into the negative half; a
negative-named direction (`−X`, `−Y`, `−Z`) keeps the negative half and
reflects it into the positive half.** In other words, `direction` names the
half that is *kept* — the source the symmetric result is built from — and the
reflection overwrites the opposite half with a mirror image of it.

The reflection itself always negates the **same axis** in world space: the
clone's axis coordinate is multiplied by `−1`. Combined with the kept side, this
lands the reflected copy exactly on the discarded side (a kept `+x` vert at
`x = a` reflects to `x = −a`).

---

## 3. The bisect step

Symmetrize begins by cutting the input along the symmetry plane and discarding
one half. This is BMesh's plane-bisect primitive
([`BMESH_API.md`](../BMESH_API.md) anchor: the `bisect_plane` operator), run
with the plane passing through the **origin**, the normal fixed by `direction`
(§2), the on-plane tolerance set to `dist`, and two behaviour flags asserted:

- **Clear the positive side.** Every element strictly on the positive side of
  the plane normal is removed. With the normal chosen as in §2 this removes
  exactly the half the `direction` names (§2 table). The negative side survives.
- **Snap on-plane verts to the centre.** A vert whose axis coordinate is within
  `dist` of zero is moved to sit **exactly** on the plane (its axis coordinate
  set to 0). This is what makes the later seam weld exact: every survivor that
  was near the plane is now precisely on it, so its reflected clone is exactly
  coincident with it.

The bisect splits any edge or face that **straddles** the plane, inserting new
verts where the surface crosses `axis = 0`. So a face half on each side is cut
into the surviving sub-face plus new on-plane verts along the cut; the discarded
sub-face is then cleared. The surface that survives is therefore a clean
half-mesh whose boundary along the plane is a chain of on-plane verts. The
exception is a face with more than two seam corners that the bisect leaves with a
piece across the plane ([`BISECT_PLANE.md`](BISECT_PLANE.md) §7). The clear
removes that piece whole, which leaves a gap in the kept half.

The bisect reports two things symmetrize consumes:

- **The surviving geometry** — the kept half-mesh (originals on the kept side,
  plus the new verts/edges produced by cutting straddling elements). This is
  what gets duplicated (§4) and is part of `geom.out`.
- **The cut seam** — the set of verts and edges that lie **on** the plane after
  the cut (both pre-existing on-plane verts snapped by `dist`, and the new verts
  created where straddling elements were sliced). The seam **verts** are the
  weld targets (§5).

```
   before (a strip straddling the x = 0 plane; direction = -X keeps x < 0):

         x=-2      x=-1      x=0       x=1       x=2
          |         |         |         |         |
          d ------- c ------- ? ------- b ------- a       the strip crosses the
          |         |         |         |         |       x = 0 plane; with
          e ------- f ------- ? ------- g ------- h       direction = -X the
                              ^                           x > 0 half {a,b,g,h}
                        plane x = 0                       is discarded.

   after bisect (x > 0 cleared, straddling faces cut, on-plane verts snapped):

         x=-2      x=-1      x=0
          |         |         |
          d ------- c ------- s0        s0, s1 are the cut seam verts,
          |         |         |         created (or snapped) exactly on
          e ------- f ------- s1        x = 0. The kept half is {d,c,s0 / e,f,s1}.
                              ^
                        seam {s0, s1}
```

The seam vert column `{s0, s1}` is the boundary the reflection will be welded
along. Note that `dist` governs the bisect's on-plane test only; it is not used
again after the cut.

---

## 4. Reflect and rewind

The surviving half (§3) is duplicated ([`DUPLICATE.md`](DUPLICATE.md)) into a
coincident, disjoint clone with a source→clone `vert_map`, exactly as mirror
does. The clone is then transformed by **negating the axis coordinate** in world
space:

```rust
// Conceptual. The reflection negates exactly one axis; the plane is the
// coordinate plane through the origin, so no matrix frame is involved.
fn reflect_clone(clone_verts: &[VertRef], axis: Axis) {
    let mut scale = Vec3::ONE;
    scale[axis] = -1.0; // the reflection: flip the chosen axis about the origin
    for v in clone_verts {
        let mut p = position_of(v);
        p[axis] *= -1.0;
        set_position(v, p);
    }
}
```

Two facts about this transform are load-bearing. The first is shared with
mirror's reflection ([`MIRROR.md`](MIRROR.md) §3); the second is where
symmetrize **diverges from mirror** and is the most error-prone part of the
operator:

- **It is a reflection (determinant −1), so it reverses face orientation.** A
  clone face wound counter-clockwise about its normal is, after the position
  reflection alone, wound clockwise *in world space* — its normal flips. This is
  exactly the winding flip mirror relies on and lets stand
  ([`MIRROR.md`](MIRROR.md) §3): mirror reflects positions and **stops there**,
  so mirror's reflected half ends up wound **opposite** to its source half.

- **Symmetrize then re-reverses the cloned faces, undoing that flip.** After the
  position reflection, symmetrize runs an explicit **face-reverse** pass over
  every cloned face, reversing each face's loop cycle. Reversing the loop cycle
  flips the winding a *second* time, so the net of the two flips — reflect
  positions (flip once) **and** reverse the loop cycle (flip again) — returns
  each cloned face to the **same winding as its source**. Symmetrize's reflected
  half is therefore wound the **same way** as the kept half it was copied from,
  and the whole symmetric result is **uniformly oriented** (every face wound the
  same way about a consistent normal direction).

  This is the opposite of mirror: mirror's reflected half is wound *opposite* to
  its source (one flip), symmetrize's is wound the *same* as its source (two
  flips, net zero). The reason for the extra reverse is that symmetrize's two
  halves are meant to form one **consistently-oriented** surface built entirely
  from the kept half's orientation, whereas mirror's reflection-only flip serves
  a different end (the reflected normals of a *closed* mirrored selection point
  outward by virtue of the single flip). A parity implementation **must** apply
  the explicit reverse; omitting it (leaving mirror's single flip) lands the
  reflected half wound backwards relative to the survivors across the seam, and
  applying it twice double-flips back to the wrong state. Higher-order per-loop
  data (e.g. multi-resolution layers) is deliberately **not** reversed by this
  pass — only the loop cycle — so that layered attributes are not corrupted.

A vert exactly on the plane (a seam vert, axis coordinate 0) reflects to itself
(`−0 = 0`): its clone is coincident with the original, which is what lets §5's
weld fuse them with no position change. Off-seam verts move to the opposite
side.

Normals are recomputed after the weld (the operator carries a normals-calc
flag), so a parity implementation recomputes face/vertex normals on the affected
geometry at the end; the *winding* set by the reflect-and-rewind pass is what
must stand into that recompute.

### 4.1 Why the winding is observable (and where it isn't)

Exactly as in mirror ([`MIRROR.md`](MIRROR.md) §3.1): the winding determines
each cloned face's loop-cycle direction, an *orientation* property a
topology-only canonical comparison cannot see (a face's vertex ring is compared
up to rotation and reflection). The winding is observable only through **face
normals** or an orientation-bearing attribute, and the normal axis is reduced
**up to sign** in the canonical form. So a scaffold that wants to pin the
winding must compare normals **on a welded, multi-face result** — where the
reflected half's orientation is fixed *relative to* the welded-in survivors —
not on an isolated reflected face (which canonicalises identically whether or
not it flipped). See §8.1.

> **Note — degenerate seam slivers carry a zero normal.** When the source has a
> column lying exactly on the cut plane, the weld can leave **zero-area sliver
> faces** at the seam (a quad whose corners collapse onto the plane). Such a
> face has no well-defined geometric normal: per
> [`BMESH.md`](../BMESH.md) §11.1.4 the normal-computation routine stores the
> **all-zero vector `(0, 0, 0)`** for any face whose unnormalised normal falls
> below the squared-length threshold `1.0e-35`. It does **not** assign a fixed
> axis. An implementation that instead normalises the zero vector directly
> yields `NaN` and diverges from BMesh on exactly these slivers, even though the
> topology matches. A normal-capturing winding scaffold over a plane-straddling
> strip therefore pins the zero-area fallback as well as the reflect-and-rewind
> orientation.

---

## 5. The seam-weld map — which clones weld

After the clone is reflected and rewound, symmetrize welds each clone of a
**seam vert** back onto its original. The crucial difference from mirror: the
seam verts are **the verts the bisect reported as lying on the plane** (§3) —
*not* the result of re-testing every original's distance to the plane.

```rust
// Conceptual. Iterate the SEAM VERTS the bisect reported (the verts on the
// cut plane), and weld each one's clone onto it. No distance test here — the
// bisect's `dist`-driven on-plane classification already decided membership.
fn build_seam_weld_map(seam_verts: &[VertRef],
                       vert_map: &Map<VertRef, VertRef>) -> WeldMap {
    let mut weld = WeldMap::new();
    for v in seam_verts {
        // The reflected copy of the seam vert.
        let Some(clone) = vert_map.get(v) else { continue }; // not duplicated
        weld.insert(clone, v);   // weld CLONE onto ORIGINAL (survivor)
    }
    weld
}
```

The rules baked into this test:

- **The seam set comes from the bisect, not from a post-reflect distance
  test.** This is the subtlest divergence from mirror. Mirror builds its weld
  map by measuring every named original's distance to the plane against
  `merge_dist` ([`MIRROR.md`](MIRROR.md) §4). Symmetrize never re-measures: the
  bisect already classified, snapped, and reported the on-plane verts using
  `dist` (§3), so the weld map is built by iterating *that reported seam set*.
  Equivalently, `dist` is consumed **once**, inside the bisect, not again at
  weld time. A parity implementation must capture the bisect's seam-vert output
  and weld over it, rather than re-deriving the seam from coordinates.

- **A seam vertex that was not duplicated has no clone and is skipped.** This happens
  when `input` does not name the vertex and no edge or face in the bisect's `geom.out`
  uses it, for example because its only named edge went with the clear
  ([`BISECT_PLANE.md`](BISECT_PLANE.md) §1).

- **The weld direction is clone → original.** The map's *key* is the cloned
  (reflected) seam vert; its *value* is the original survivor. So the
  **survivor side keeps its position and customdata** and the clone collapses
  onto it (weld-verts §3, §5.4) — the seam ends up at the survivors' positions,
  which after the bisect's snap are exactly on the plane.

- **Off-seam clones get no entry.** A clone of an interior (off-plane) survivor
  is absent from the map, so it keeps its reflected position and stays a
  distinct vert — the reflected half's free interior. Only the seam clones
  collapse.

The resulting map is handed to weld-verts unchanged. The seam-internal clone
edges (a clone edge both of whose endpoints are seam verts) collapse onto the
original seam edges via weld-verts' collapsed-edge path
([`WELD_VERTS.md`](WELD_VERTS.md) §5.1); any clone face all of whose corners are
seam verts coincides with an original face and is adopted as a duplicate
(§5.3 there). The map is naturally **flat** (every value is an original
survivor, never itself a key — survivors are never cloned-of-anything), so it
satisfies weld-verts' flat-map invariant for free.

Header flags come out as they do for mirror ([`MIRROR.md`](MIRROR.md) §4): the reflected
half has the kept half's flags except selection, and an original whose clone is welded onto
it keeps its own. An outermost run then does the selection flush
([`../BMESH.md`](../BMESH.md) §6).

### 5.1 `dist = 0` and a closed seam

With `dist = 0` the bisect treats only verts *exactly* on `axis = 0` as on the
plane. A straddling face is still cut at the plane (the bisect creates exact
on-plane verts where the surface crosses), so the seam is still well-formed and
the weld still fuses the halves — symmetrize does **not** degenerate to a
"disconnected reflected copy" the way mirror does at `merge_dist = 0`, because
the bisect *constructs* the seam rather than relying on pre-existing verts being
near the plane. A larger `dist` pulls verts that were merely *near* the plane
onto it (snapping them), changing which pre-existing verts become seam verts and
how much of the near-plane geometry is straightened onto the plane.

---

## 6. Algorithm, end to end

```rust
fn symmetrize(mesh: &mut Mesh, params: SymmetrizeParams) -> Vec<ElemRef> {
    // Derive axis and plane normal from the direction enum (§2).
    let axis = params.direction.axis();                  // direction mod 3
    let mut plane_no = Vec3::ZERO;
    plane_no[axis] = if params.direction.is_negative_named() { 1.0 } else { -1.0 };

    // 1. Bisect along the origin plane; clear the positive-normal side; snap
    //    on-plane verts (within `dist`) exactly onto the plane (§3). Reports
    //    the surviving half and the cut seam (on-plane verts/edges).
    let bisect = bisect_plane(mesh, BisectParams {
        geom: &params.input,
        plane_co: Vec3::ZERO,
        plane_no,
        dist: params.dist,
        clear_outer: true,        // remove the positive-normal side
        use_snap_center: true,    // snap near-plane verts exactly onto the plane
    });

    // 2. Duplicate the surviving half (DUPLICATE.md §3): a coincident clone +
    //    source→clone vert_map.
    let dup = duplicate(mesh, &bisect.geom_out);

    // 3. Reflect the clone (negate the axis coordinate), then re-reverse the
    //    cloned faces. The reflection flips winding once; the reverse flips it
    //    again, so the clone ends up wound the SAME way as its source — the
    //    whole result is uniformly oriented (§4), unlike mirror.
    reflect_clone(&dup.geom_out_verts, axis);
    reverse_faces(&dup.geom_out_faces);

    // 4. Build the seam weld map from the bisect's reported SEAM VERTS — weld
    //    each seam vert's clone onto the seam vert itself (§5). No distance
    //    re-test: `dist` was already consumed by the bisect.
    let weld_map = build_seam_weld_map(&bisect.seam_verts, &dup.vert_map);

    // 5. Weld the seam (WELD_VERTS.md §3–§6): seam clones collapse onto the
    //    survivors, seam-internal clone edges collapse, clone faces at
    //    the seam are rebuilt on the originals.
    //    geom.out is chosen first: the bisect's, and only the clones that
    //    the weld does not touch (§1).
    let clones_out = without_elements_on(&dup.geom_out, weld_map.keys());
    weld_verts(mesh, WeldVertsParams { targetmap: weld_map, use_centroid: false });

    // 6. Recompute normals on the affected geometry.
    recompute_normals(mesh, &affected);
    in_storage_order(bisect.geom_out + clones_out)
}
```

The Euler/primitive inventory is entirely borrowed:

- **Bisect-plane** — the half-cut + clear + on-plane snap + seam report (§3).
- **Duplicate** ([`DUPLICATE.md`](DUPLICATE.md)) — the clone + `vert_map`.
- **A per-vertex affine transform** — the reflection (no topology change).
- **A face-reverse pass** — the explicit winding rewind (no topology change,
  only loop-cycle direction).
- **Weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) — the seam merge.

Symmetrize introduces **no Euler operator of its own**. Its entire contribution
is the direction→axis/normal decoding, the bisect-and-clear that produces the
kept half and the seam, the reflect-and-rewind, and the seam-test predicate that
turns the bisect's reported seam verts into the weld map. A loopmesh
implementation reduces to composing the existing `bisect_plane`, `duplicate`,
a face-reverse, and `weld_verts`, plus the reflect pass.

---

## 7. Edge cases

- **Mesh entirely on the kept side, no vert on the plane.** With every vert
  strictly on the kept side and **none on the plane**, the bisect clears nothing
  and cuts nothing: no edge runs across the plane, so no edge straddles, and the
  bisect reports an **empty seam**. The clone reflects to the discarded side and,
  because the seam-weld map is built strictly from the bisect's reported seam set
  (§5), **welds nothing** — the result is the kept half plus a fully **disjoint**
  reflected shell. This is the one configuration where symmetrize *can* produce a
  disconnected copy, and it is the degenerate "nothing to weld" case (contrast
  §5.1, where a *straddling* mesh always gets a constructed, reported seam that
  welds).

  The **boundary-on-plane exception.** The "empty seam, welds nothing" story
  above holds only when *no* vert touches the plane. If a boundary vert lies
  **exactly on** `axis = 0` while the body sits on the kept side, the analysis
  changes — an edge *does* straddle and the bisect *does* cut. At `dist = 0` an
  exactly-on-plane vert classifies **Negative** for cut purposes (the asymmetric
  inclusive-negative band; [`BISECT_PLANE.md`](BISECT_PLANE.md) §3, Regime B),
  while the body verts (strictly positive) classify Positive. The body edges
  joining the on-plane column to the first interior column therefore run
  **Negative↔Positive — they straddle**, so the bisect *cuts* them. The crossing
  parameter is `t = 0` (the on-plane endpoint is already at the plane;
  [`BISECT_PLANE.md`](BISECT_PLANE.md) §4), so each cut vert is inserted
  **coincident** with its original on-plane vert: the bisect **duplicates** the
  on-plane column and reports those fresh coincident cut verts as a **non-empty**
  seam. The reflect-and-weld then welds the *clones of the reported cut verts*
  onto those cut verts — but the **original** on-plane column and its coincident
  cut copies remain **distinct** (the cut split the column in two), so the net
  result is **two coincident-but-distinct on-plane columns**: the on-plane column
  **duplicates** rather than welding to a single shared column. Symmetrize does
  not fall back to mirror's post-reflect distance re-test that would fuse the
  coincident columns (§5, §8). This boundary-on-plane case is the **exception**
  to the empty-seam story: the seam here is non-empty and the bisect did cut —
  the duplication comes from welding cut-copy clones, not from a missing seam.

- **Mesh entirely on the discarded side.** The bisect clears **everything**;
  there is no surviving half to duplicate; the result is an empty mesh. (Choosing
  the wrong `direction` for a one-sided mesh erases it.)

- **Face straddling the plane.** Cut by the bisect into a surviving sub-face
  (kept side) plus on-plane cut verts; the discarded sub-face is cleared. The
  cut verts become seam verts and weld their clones — so a straddling face
  becomes a symmetric pair of faces meeting cleanly along the plane. §3 gives the
  exception.

- **Vert exactly on the plane.** Classified on-plane by the bisect (axis
  coordinate 0 ≤ `dist`), snapped (already there), reported as a seam vert; its
  clone (also at 0) welds onto it. The two halves share that vert.

- **Edge lying in the plane.** Both endpoints are seam verts; the clone edge's
  endpoints both weld onto originals, so the clone edge collapses
  ([`WELD_VERTS.md`](WELD_VERTS.md) §5.1) and the halves share the original
  seam edge.

- **Face lying entirely in the plane.** All corners are seam verts; the clone
  face rebuilds onto the original corners and coincides with the original — a
  duplicate face, which weld-verts adopts ([`WELD_VERTS.md`](WELD_VERTS.md)
  §5.3). A flat patch in the plane symmetrizes to itself with no net change.

- **`dist` larger than the geometry's extent.** Every vert is within `dist` of
  the plane, so the bisect snaps the whole kept half onto the plane (flattening
  it onto `axis = 0`) and every vert is a seam vert. The reflection is then
  coincident with the (now-flat) survivor and welds entirely away — the result
  collapses to the flattened half-mesh. The upper-bound degenerate case.

- **Empty input.** Bisect does nothing, duplicate does nothing, the weld map is
  empty — a no-op overall.

- **Loose / wire / mixed input.** Routed through the bisect and duplicate's
  closure as any other geometry. A loose vert on the kept side reflects to a
  loose vert on the discarded side. A loose vert on the plane is not welded: the
  bisect does not classify it, so it is not in the seam
  ([`BISECT_PLANE.md`](BISECT_PLANE.md) §7). Its clone stays, at the same position.
  One that is near the plane, within `dist`, is not snapped either, and its clone
  lands at the mirrored position.

---

## 8. Equivalence and testing

Two symmetrize implementations are compatible if, for every `(input, direction,
dist)` and input mesh, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — the half on the discarded
side gone, the kept half retained, the reflected clone added at the mirrored
positions, the seam verts (the bisect's on-plane set) welded onto their
survivors — and `geom.out` lists the same elements in the same order (§1). The observable contract:

- **Topology** — the kept half (including any new verts/edges/faces from cutting
  straddling elements) intact; one surviving clone per kept-half vert *off* the
  seam, the seam clones welded away; clone edges intact except the seam-internal
  ones that collapsed; one clone face per kept face (modulo degenerate /
  duplicate drops on the seam).
- **Positions** — each surviving clone vert at the reflection of its source
  across the plane (axis coordinate negated); each welded seam vert at its
  survivor's position (exactly on `axis = 0` after the bisect's snap). Position
  equality is within the canonical quantisation epsilon.
- **Symmetry** — the whole result is mirror-symmetric about `axis = 0`: for
  every vert at `(…, a, …)` there is a vert at `(…, −a, …)` with matching
  incidence. This is the headline property.
- **Winding / normals** — the reflected half is wound the **same way** as the
  kept half it was copied from (the explicit face-reverse undoes the reflection
  flip, §4), so the whole result is **uniformly oriented** — the opposite of
  mirror, whose reflected half is wound oppositely. **Only pinned if the
  canonical form captures normals** on a welded, multi-face result; a
  topology-only comparison cannot see it (§4.1).

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Straddling strip, `direction = -X` (keep `x < 0`).** A strip of quads
  crossing the `x = 0` plane (so the bisect must cut straddling faces and
  construct a seam): with `direction = -X` the bisect clears the `x > 0` half,
  keeps the `x < 0` half (§2), reflects it onto `x > 0`, and welds at the
  constructed seam. Pins the bisect-cut + reflect + seam-weld composition and
  the symmetry property. The `straddling_strip_x` fixture (§ below) serves this.
  Scaffold: `symmetrize_direction_neg_x_keeps_negative_half`.

- **Direction contrast (`X` keeps `x > 0`).** The same straddling fixture run
  with `direction = X`, which keeps the **positive** half and reflects it onto
  `x < 0` (§2) — the mirror image (in source half) of the `direction = -X` run.
  Because `straddling_strip_x` is not itself symmetric, the two runs produce
  genuinely different results, so the pair pins that `direction` selects the
  **kept** side rather than being ignored. A regression that hard-codes one half
  passes one and fails the other. Scaffold:
  `symmetrize_direction_x_keeps_positive_half` (which also `assert_ne!`s the two
  runs to keep the contrast honest).

- **`dist` fires vs zero (contrast).** The `straddling_strip_x_near_plane`
  fixture puts a *kept-side* column just off the plane (`x = 0.08`) under
  `direction = X` (keep `x > 0`). With `dist = 0.2` the bisect snaps that column
  exactly onto the plane (it becomes a seam vert and its reflected clone welds
  away); with `dist = 0` it stays distinct (clone lands at `x = -0.08`). The
  element counts and seam membership differ — the contrast that makes `dist`
  observable (§5.1). Scaffolds: `symmetrize_dist_fires_snaps_near_plane_vert`
  (which `assert_ne!`s against the zero run) and
  `symmetrize_dist_zero_keeps_near_plane_vert_distinct`.

- **Winding via normals (welded multi-face result).** Symmetrize the multi-face
  `straddling_strip_x` fixture and compare the **normal-capturing** canonical
  forms. As in mirror (§4.1), the reflected half's orientation is pinned
  *relative to* the welded-in survivors — but note symmetrize's reflected half
  is wound the **same** way as the kept half (the explicit reverse undoes the
  reflection flip, §4), the **opposite** of mirror's reflected half. A
  regression that omitted the reverse (leaving mirror's single flip) lands the
  reflected half wound backwards relative to its seam neighbours and diverges.
  Pins §4's reflect-and-rewind. Scaffold:
  `symmetrize_winding_pinned_by_normals_on_welded_strip`.

- **Boundary-on-plane strip, body one-sided, `direction = X` (keep `x > 0`),
  `dist = 0` — the on-plane column duplicates into two distinct columns.** A
  strip whose left edge lies exactly on `x = 0` and whose body is entirely on
  `x > 0`, run with `direction = X` (keep `x > 0`, the side the body is on) and
  `dist = 0`. This is the §7 **boundary-on-plane exception** to the "mesh
  entirely on the kept side" path, and its behaviour is the **complement** of —
  not the same as — the straddle-driven snap-and-weld the core scaffold pins. Despite the body being
  entirely on `x > 0`, the on-plane left column does *not* stay unwelded for the
  reason "nothing crossed the plane." At `dist = 0` the on-plane left column
  classifies **Negative** for cut purposes (the asymmetric inclusive-negative
  band; [`BISECT_PLANE.md`](BISECT_PLANE.md) §3, Regime B) while the body
  columns classify Positive, so the body edges from the left column to the first
  interior column run **Negative↔Positive and straddle**. The bisect therefore
  **does cut** them — at crossing parameter `t = 0`
  ([`BISECT_PLANE.md`](BISECT_PLANE.md) §4), inserting cut verts **coincident**
  with the original on-plane verts, splitting the adjacent faces, and inscribing
  a degenerate zero-width seam between the two coincident columns. This is
  exactly `bisect_plane`'s own Regime B "pre-existing on-plane column
  **duplicates** at `dist = 0`" behaviour ([`BISECT_PLANE.md`](BISECT_PLANE.md)
  §2.1 / §3). The bisect's **reported seam is therefore NON-empty** — it holds
  the freshly created coincident cut verts.

  Symmetrize then reflects and welds over that reported seam (§5): the weld map
  keys the **clones of the reported cut verts** onto those cut verts. But the
  **original** on-plane column and its coincident **cut copies** remain
  **distinct** — the cut split the column into two coincident-but-separate
  columns — so welding the cut copies' clones nets back to **two
  coincident-but-distinct on-plane columns**, not a single shared one. The
  on-plane column **duplicates**. For the three-column fixture the **twelve**
  surviving verts are: the **two coincident-but-distinct on-plane (`x = 0`)
  columns** — 4 verts, the 2 originals plus the 2 coincident cut copies — and
  the **reflected body interior** — the surviving kept-half `x = 1` and
  `x = 2` columns (4 verts) together with their reflected clones at `x = -1`
  and `x = -2` (4 verts) — 8 verts. (The clones of the cut copies are welded
  away onto those cut copies and so contribute no surviving verts.) This nets
  out to two distinct on-plane columns plus the reflected body: 4 + 8 = 12.

  This case is the **sharpest symmetrize-vs-mirror divergence**, but the premise
  is *cut-and-duplicate*, not *no-cut*. Symmetrize welds only the **dupes of the
  bisect-reported cut verts** (clone → cut vert), which for a coincident-
  duplicated column nets back to two distinct columns (**12 V**). Mirror, by
  contrast, decides its seam by a **post-reflect distance re-test** against
  `merge_dist` ([`MIRROR.md`](MIRROR.md) §4): that re-test *would* measure the
  reflected column as zero distance from its original and **fuse the coincident
  columns into a single shared seam** (**10 V**). Symmetrize performs no such
  re-test — it keys the weld off the bisect's reported cut set and nothing else
  (§5), so the coincident columns stay distinct. A parity implementation that
  "helpfully" falls back to a distance test here (welding the coincident columns
  the way mirror does, 10 V) **diverges** from BMesh; the on-plane column must
  duplicate to 12 V. Contrast this with the core straddling scaffold
  `symmetrize_direction_neg_x_keeps_negative_half` (on `straddling_strip_x`,
  columns `[-2, -1, 0, 1, 2]`), where a *body* face straddles the plane on both
  sides: the bisect cuts it, reports the resulting on-plane verts as the seam,
  and the snap-and-weld fuses the halves — there the two halves *share* the seam.
  The boundary-on-plane case differs only in that the straddle is the degenerate
  `t = 0` one, which duplicates the column instead of fusing it.

  > **`dist > 0` is a different case and is not asserted here.** A `dist` large
  > enough to capture the left column changes the **bisect's** classification:
  > the column then falls inside the open on-plane band
  > ([`BISECT_PLANE.md`](BISECT_PLANE.md) §3), so it classifies **OnPlane**, the
  > spanning edges no longer straddle, and the bisect snaps the column onto the
  > plane and keeps it **single** (no `t = 0` duplicate) — its clones then weld
  > onto the snapped originals, fusing to a **single** shared column. That is the
  > proper contrast to the corrected `dist = 0` cut-and-duplicate result: same
  > fixture, but the open band swallows the column instead of the inclusive-
  > negative tie-break splitting it. The verified twelve-vert behaviour above is
  > the `dist = 0` result; the `dist > 0` single-column behaviour is governed by
  > §3/§5.1's snap rule and is left for a separate row rather than asserted from
  > this one.

### 8.1 Canonical-form coverage note

The topology and symmetry cases are pinned by the standard topology-only
canonical form. This includes the **boundary-on-plane, `dist = 0`**
case (§8): its divergence is a **vert-count / incidence** difference — the
on-plane column duplicates (via the degenerate `t = 0` cut) rather than welding
to a single shared column — which the topology-only form sees directly, so no
normal capture is needed to pin it. The **winding** axis
(via normals) needs
`CanonicalMesh::from_*_with_normals` **on a welded, multi-face result** — the
normal axis is reduced up to sign, so the flip is only distinguishable when the
reflected half is welded to retained, un-rewound survivors (exactly the §4.1
argument mirror makes). A pure-topology scaffold pins **incidence and symmetry
only** and must say so. Symmetrize has **no** UV-flip axis (unlike mirror), so
there is no UV-mirror coverage to add.

---

## 9. Relationship to neighbouring operators

- **mirror** ([`MIRROR.md`](MIRROR.md)) is symmetrize's near-twin and the
  simpler building block. Both share the reflect + seam-weld core. The
  differences: mirror reflects the *whole* selection and is purely additive
  (every input survives), while symmetrize **bisects away one half first** and
  is destructive on the discarded side; mirror's seam is decided by a
  post-reflect **distance test** against `merge_dist` (§4 there) while
  symmetrize's seam is the **bisect's reported on-plane set** decided by `dist`
  (§5 here); mirror takes a `matrix` for arbitrary planes while symmetrize is
  fixed to the origin coordinate planes; mirror offers a **UV-mirror** flip
  while symmetrize copies UVs verbatim. A subtle but important divergence is the
  **winding**: mirror lets the reflection's single determinant-−1 flip stand
  (reflected half wound *opposite* to its source), while symmetrize adds an
  explicit face-reverse that undoes the flip (reflected half wound the *same* as
  its source, §4) — so symmetrize's result is uniformly oriented and mirror's is
  not. Mirror should land first; symmetrize is mirror (minus the matrix/UV
  extras, plus the rewind) with a bisect-and-direction front-end.

- **bisect-plane** is symmetrize's cutting half: the half-clear, the on-plane
  snap, and the seam report (§3) are all the bisect's. Symmetrize differs from a
  bare bisect by what it does *after* the cut — duplicate, reflect, weld.

- **duplicate** ([`DUPLICATE.md`](DUPLICATE.md)) is symmetrize's clone half: the
  closure walk, the verbatim customdata copy, and the `vert_map` the seam weld
  consumes are all duplicate's.

- **weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) is symmetrize's merge half:
  the seam collapse, the collapsed-edge / duplicate-face rules, and the
  survivor-customdata contract are all weld-verts'. Symmetrize's contribution is
  only the *map* (the seam test, §5) it hands weld-verts.

- **spin** chains duplicate around an axis with a determinant-+1 rotation (no
  winding flip); symmetrize is the single-reflection sibling that additionally
  cuts one half away. Both lean on duplicate's clone + map.
