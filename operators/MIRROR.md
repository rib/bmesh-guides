# Mirror

This document describes the **mirror** operation: BMesh's "reflect a selection
across a plane and weld it back at the seam" tool. Mirror takes a selection,
makes a reflected copy of it, and fuses the copy's seam verts onto their
originals so the result is one continuous mesh symmetric about the mirror plane.

Mirror is a **thin composition** of operators that already have their own
chapters. It is, end to end:

1. **Duplicate** the input selection ([`DUPLICATE.md`](DUPLICATE.md)) — a
   disjoint, coincident clone, plus the source→clone `vert_map` that the later
   weld needs.
2. **Reflect** the clone's vertex positions across the mirror plane (negate one
   coordinate axis in the mirror-space frame). The reflection has negative
   determinant, so it also **flips the winding** of every cloned face — which is
   exactly what keeps the reflected normals pointing "outward" instead of
   inverting.
3. **Mirror the UVs** of the cloned face loops, if requested (`mirror_u` /
   `mirror_v` / `mirror_udim`) — the one attribute axis mirror flips rather than
   copies verbatim.
4. **Weld** ([`WELD_VERTS.md`](WELD_VERTS.md)) each cloned **seam** vert onto its
   original. A clone is a seam vert when its *original* sits within `merge_dist`
   of the mirror plane. Verts off the plane keep their reflected copy; verts on
   the plane collapse the copy back onto the original, stitching the two halves
   into one surface.

Because mirror delegates the heavy lifting, **almost everything about the clone
and the weld is inherited** from those two documents and is not restated here:
the closure walk and verbatim customdata copy are duplicate's
([`DUPLICATE.md`](DUPLICATE.md) §3–§4); the substitute-rewrite-reap surgery, the
collapsed-edge / degenerate-face rules, and the customdata-on-survivor contract
are weld-verts' ([`WELD_VERTS.md`](WELD_VERTS.md) §3–§6). What *this* document
adds is the mirror-specific middle: the reflection transform and the winding
flip it induces, the **seam test** that decides which cloned verts weld (and
which stay separate), the UV-mirror flags, and the element/attribute bookkeeping
that makes the whole composition land an isomorphic symmetric mesh.

In the operator taxonomy mirror is a **constructive, additive-then-merge**
operator: like `symmetrize` (its near-twin, [`§9`](#9-relationship-to-neighbouring-operators))
it builds new geometry and then welds, but unlike a dissolve or a delete it
removes nothing from the original selection — every original vert, edge, and
face survives; the only removals are the seam-cloned verts that weld back onto
their originals, and whatever edges/faces collapse as a consequence of that weld.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `geom` | mixed element set (verts ∪ edges ∪ faces) | (required) | The selection to mirror. Routed and closure-walked exactly as duplicate's `geom` ([`DUPLICATE.md`](DUPLICATE.md) §1, §3): a face implies its edges and verts, an edge implies its endpoints. The clone is built over this closure. |
| `matrix` | 4×4 transform | identity | The frame the **reflection** happens in (§3 only). The clone's positions are mapped into this frame, the chosen `axis` coordinate is negated, and the result is mapped back. With the identity matrix the mirror plane is the coordinate plane through the origin perpendicular to `axis` (e.g. `axis = X` ⇒ the `x = 0` plane). A non-identity matrix lets the caller reflect about an arbitrary plane (a shifted / rotated mirror) without moving the mesh first. **Important:** `matrix` affects *only* the reflection — the **seam test (§4) ignores it** and reads each original vert's raw *world* `axis` coordinate. So a shifted/rotated `matrix` reflects across the shifted plane but still welds only verts on the world `axis = 0` plane, generally producing a disconnected reflected copy. See §3 and §4. |
| `merge_dist` | float | (required) | The seam-weld tolerance. A cloned vert welds onto its original **iff the original's raw *world* `axis` coordinate is within `merge_dist` of zero** (i.e. the original lies on, or within tolerance of, the world `axis = 0` coordinate plane — **not** the `matrix`-shifted reflection plane). `merge_dist = 0` welds only verts *exactly* on that world plane; a larger value pulls near-plane verts into the seam too. See §4. |
| `axis` | enum {X, Y, Z} | X | Which coordinate the reflection negates — equivalently, which plane (perpendicular to that axis) the geometry reflects across. The seam test (§4) reads the *same* axis coordinate, but in **world** space rather than the reflection's mirror-space frame. |
| `mirror_u` | bool | `false` | When set, the cloned face loops' UV `u` coordinate is mirrored (§5). Off ⇒ UVs are copied verbatim onto the clone like any other loop customdata. |
| `mirror_v` | bool | `false` | Same as `mirror_u` for the UV `v` coordinate. |
| `mirror_udim` | bool | `false` | Modifies how `mirror_u` / `mirror_v` reflect: when set, the UV is reflected **within its UDIM tile** (mirror about the tile's local centre) rather than about `0.5` of the unit square. Only meaningful when `mirror_u` or `mirror_v` is also set (§5). |
| `use_shapekey` | bool | `false` | Forwarded to the reflect step so shape-key positions are transformed alongside the base positions. A shape-key-model convenience with no effect on topology or on the base-mesh seam; a loopmesh consumer without a shape-key model can ignore it. |

The operator emits one output slot:

- `geom.out` — the clones that the seam weld (§4) left alone: every cloned vertex that
  was not welded, and every cloned edge and face with no welded vertex. The originals are
  not in it. The list holds the vertices first, then the edges, then the faces, each kind in
  storage order after the weld ([`../BMESH.md`](../BMESH.md) §3).

`geom.out` is therefore not the whole reflected half when a seam welds. A cloned face at the
seam stays in the mesh on the original seam vertices, but the weld rebuilds it, which takes
it off the list ([`WELD_VERTS.md`](WELD_VERTS.md) §5.3.1). The edge that replaces a clone
edge with one end on the seam is not listed either. When nothing welds, `geom.out` holds
every clone. To build the list, take the clones before the weld and leave out each one that
is, or uses, a key of the weld map. Then put each kind in storage order: clones that take
freed slots are not stored in the order they were made. Checking afterwards which handles
are still live keeps the rebuilt faces, which is wrong.

For example, mirror a strip of two quads whose first edge lies on the plane, with a
`merge_dist` that catches it. Of the two cloned quads only the outer one is in `geom.out`,
with its four edges and four vertices. The quad at the seam and its two edges across to the
seam are in the mesh and not in the list.

There is no separate "reflected map" output — the source→clone correspondence
lives inside the duplicate sub-step and is consumed by the weld; only
`geom.out` is returned.

---

## 2. The structural picture

Take a strip of two quads lying to one side of the `x = 0` plane, with its left
edge **on** the plane, mirrored across `axis = X` with `merge_dist` large enough
to catch the on-plane verts. The `geom` input slot **names the strip's verts**,
not just the two faces — at minimum the seam verts `0` and `3`, so the seam test
(§4) has on-plane verts to weld; in practice you name every vert in `geom` (§8):

```
   before (geom: the two quads plus their verts 0–5, left edge on x=0):

        x=0
         |
         3 ------- 2 ------- 5         the left edge {0,3} lies ON the
         |         |         |         mirror plane (x = 0); verts 1,2,4,5
         0 ------- 1 ------- 4         lie to the +x side.
         |
      mirror plane

   after mirror (reflected copy welded at the seam edge {0,3}):

        x=-2      x=-1      x=0       x=1       x=2
         |         |         |         |         |
         5'------- 2'------- 3 ------- 2 ------- 5    the reflected copy
         |         |         |         |         |    (primed) lands on the
         4'------- 1'------- 0 ------- 1 ------- 4    −x side; its seam clones
                             ^                        0',3' welded back onto
                       shared seam column            originals 0,3, so the two
                       (3 over 0 at x=0)             halves share edge {0,3}.
```

Every surviving original keeps its before-diagram position (`3` over `0` at
x=0, `2` over `1` at x=1, `5` over `4` at x=2); the reflected clones `2'/1'`
and `5'/4'` land at x=−1 and x=−2. The seam clones `0'` and `3'` do **not**
appear as separate verts — they welded onto `0` and `3`, so the column at x=0
is shared by both halves. Counting the picture: 10 verts (6 originals + 4
surviving clones `1',2',4',5'`), 13 edges, 4 faces — matching the +4V/+6E/+2F
deltas below.

Counting, for this selection (6 V, 7 E, 2 F, with 2 verts — `0` and `3` — on the
plane):

- **Duplicate** adds a full coincident clone: **+6 V, +7 E, +2 F**.
- **Reflect** moves the clone's 6 verts to the `−x` side (the 2 on-plane clones
  stay at `x = 0`, since negating `0` is `0`); winding of the 2 clone faces
  flips.
- **Weld** fuses the 2 on-plane clone verts (`0'`, `3'`) back onto their
  originals (`0`, `3`): **−2 V**, and the clone's seam edge `{0', 3'}` — whose
  endpoints both land on originals — **collapses and is removed: −1 E**.

Net delta: **+4 V, +6 E, +2 F**, i.e. 10 V, 13 E, 4 F — a symmetric four-quad
strip (the original two quads, the reflected two quads, sharing the seam edge).
The general formula is:

- **+(closure verts − seam verts) V** — every cloned vert survives except the
  seam clones that weld away.
- **+(closure edges − seam-internal edges) E** — every cloned edge survives
  except those whose *both* endpoints welded (the edges lying *within* the seam),
  which collapse.
- **+(selected faces) F** — every cloned face survives; a face welds away only in
  the degenerate case that enough of its corners collapse to drop it below three
  distinct corners (weld-verts §5.2), which mirror's geometry does not normally
  produce because a face straddling the plane keeps its off-plane corners.

The originals are untouched throughout — mirror is additive on the original
selection and only *the clone* loses its seam verts to the weld.

### 2.1 What the seam test buys

The merge at the seam is the whole point. Without it (`merge_dist = 0` and no
vert exactly on the plane, or a degenerate "weld nothing" run) mirror produces a
**disconnected** reflected copy — geometrically a mirror image, but a separate
shell with its own seam edge running alongside the original's. The seam weld is
what fuses the two shells into a single continuous manifold across the plane. So
`merge_dist` is not a cleanup nicety; it is the operator's connective tissue, and
its contrast (weld vs no-weld) is the load-bearing behavioural axis (§7).

---

## 3. The reflection transform and the winding flip

The clone is reflected by negating **one coordinate axis in the mirror-space
frame**:

```rust
// Conceptual. `matrix` maps world space into the mirror frame; the
// reflection negates `axis` there; the inverse maps back. With the
// identity matrix this reduces to "negate the world `axis` coordinate".
fn reflect_clone_positions(clone_verts: &[VertRef], matrix: Mat4, axis: Axis) {
    // All zeros mean "no frame": reflect in world space (§3.2).
    let to_mirror = if matrix.is_zero() { Mat4::IDENTITY } else { matrix };
    let from_mirror = invert_or_zero(to_mirror); // TRANSFORM.md §4.1
    let mut scale = Vec3::ONE;
    scale[axis] = -1.0; // the reflection: flip exactly one axis
    for v in clone_verts {
        let p = to_mirror.transform_point(position_of(v));
        let p = p * scale;                 // negate the chosen axis
        set_position(v, from_mirror.transform_point(p));
    }
}
```

Two facts about this transform are load-bearing:

- **It is a reflection, not a rotation.** Negating exactly one axis has
  **determinant −1**. A negative-determinant transform reverses orientation:
  every cloned face that was wound counter-clockwise (as seen from its normal
  side) is now wound clockwise *in world space*. This is the **winding flip**,
  and it is automatic — mirror does not separately re-order any loop cycle; the
  geometry reflection does it. The result is that the reflected half's faces have
  their normals pointing **outward** (consistently with the original half) rather
  than into the surface. If mirror reflected positions but did *not* let the
  winding flip propagate (e.g. by negating two axes, a determinant +1 rotation,
  or by re-reversing the loop order to "fix" it), the reflected normals would
  invert and the two halves would shade as if the copy were inside-out.

- **A vert on the mirror-space plane clones onto itself — but that is *not* the
  weld test.** A vert whose mirror-space `axis` coordinate is `0` (exactly on the
  reflection plane the frame `matrix` defines) maps to `−0 = 0`: its clone lands at
  the *same* mirror-space position, coincident with the original. That coincidence
  produces a zero-distance pair, but whether it *welds* is decided by §4's
  **world** `axis = 0` seam test, which does not consult `matrix` — so the
  "on-plane clone ⇒ welds" reasoning holds only when the two frames coincide
  (identity `matrix`, or any transform leaving the world `axis = 0` plane fixed).
  Concretely, when the two frames diverge (an off-origin mirror), §3 reflects
  across the shifted plane but §4 still welds only verts on the world `axis = 0`
  plane; see §4's "`matrix` does NOT participate" bullet for the
  disconnected-result consequence. The frame split is intentional: **§3 owns
  the `matrix` frame; §4 does not.**

Each clone keeps the stored normal duplicate copied from its original until
an outermost run's return refreshes every normal
([`../BMESH.md`](../BMESH.md) §11.3), so the output normals follow the
reflected winding. The winding itself is fixed by the reflection and must be
allowed to stand.

### 3.1 Why the winding flip is observable (and where it isn't)

The winding flip changes each cloned face's **loop-cycle direction**, which is
an *orientation* property, not an *incidence* property. A topology-only canonical
comparison ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)) that treats a face
as an unordered/rotation-and-reflection-invariant vertex ring **cannot see** the
flip — `[0,1,2,3]` and `[0,3,2,1]` canonicalise identically. The flip *is*
observable through **face normals** (the reflected half's normals point the
opposite way from a non-flipped copy) and through any **orientation-sensitive
attribute** (a loop's "next" direction, tangent-space UVs). So a scaffold that
wants to pin the winding flip must compare **normals** (or an orientation-bearing
attribute), not bare topology — see §8.

### 3.2 A `matrix` without an inverse

The reflection is a transform whose `space` is `matrix`, so the two tests of
[`TRANSFORM.md`](TRANSFORM.md) §4.1 apply:

- **All zeros** mean that there is no frame. The clones are reflected in world space,
  as with the identity.
- **Any other matrix with a determinant of exactly 0**, such as `diag(1, 1, 0)`, has
  the all-zeros matrix as its inverse. Every clone goes to `(0, 0, 0)`, and those
  on the seam then weld onto their originals (§4). The originals do not move.
- **A tiny matrix** is inverted like any other. A uniform scale of `1e-4` reflects the
  clones as the identity does.

The seam test reads the originals' world positions (§4), so none of this changes which
clones weld.

---

## 4. The seam test — which clones weld

After the clone is reflected, mirror decides, **per original selected vert**,
whether that vert's clone should weld back onto it:

```rust
// Conceptual. Iterate the verts NAMED IN THE `geom` INPUT (not the
// duplicate's closure verts); weld the clone of any such vert whose original
// lies within merge_dist of the WORLD `axis = 0` coordinate plane.
//
// NOTE: `matrix` is deliberately NOT used here. The seam test reads the
// vert's RAW WORLD `axis` coordinate, not its mirror-space coordinate. The
// `matrix` participates only in the §3 reflection, never in this predicate.
fn build_seam_weld_map(geom_input_verts: &[VertRef], vert_map: &Map<VertRef, VertRef>,
                       axis: Axis, merge_dist: f32) -> WeldMap {
    let mut weld = WeldMap::new();
    for v in geom_input_verts {
        // Raw world coordinate — no matrix transform applied.
        if position_of(v)[axis].abs() <= merge_dist {
            let clone = vert_map[v];          // the reflected copy of v
            weld.insert(clone, v);            // weld CLONE onto ORIGINAL
        }
    }
    weld
}
```

The rules baked into this test, each easy to get wrong:

- **The seam test ranges over the verts *named in the `geom` input slot* — not
  the closure verts the clone was built over.** This is the subtlest rule and
  the easiest to get wrong. The duplicate sub-step (§6 step 1) closure-walks the
  selection, so naming a single face clones all its corner verts; but the seam
  test iterates only the verts the caller put in `geom` directly. A selection of
  **faces alone welds nothing** — the corner verts are cloned but never examined
  by the seam test, so even a face whose edge lies exactly on the plane comes
  back as a disconnected reflected copy. To weld the seam the caller must name
  the seam verts (in practice, the verts on or near the plane, or simply *all*
  the selection's verts) in `geom` **alongside** the faces. A parity
  implementation must mirror this: the weld map is built from the input vert set,
  not the duplicate's closure-vert set. (This is why every A/B scaffold for the
  welded cases names every vert of the fixture in `geom`, not just the faces.)

- **The test reads the *original's* axis coordinate, not the clone's.** Because
  the clone is the reflection, the original at world `+ε` has its clone at `−ε`;
  both are within `merge_dist` of the plane exactly when `|ε| ≤ merge_dist`, so
  testing the original is equivalent and is what the operator does. The clone's
  own coordinate is never measured.

- **The `matrix` does NOT participate in the seam test.** This is the rule most
  easily confused with §3. The seam test reads the original vert's **raw world**
  `axis` coordinate — `position_of(v)[axis]` — with **no** transform applied. The
  weld band is therefore pinned to the **world coordinate plane** `axis = 0`,
  regardless of any shift or rotation carried in `matrix`. The `matrix` frame is
  owned entirely by §3's reflection and is invisible here. The consequence is
  sharp and easy to get wrong: an **off-origin** (shifted or rotated) mirror plane
  reflects the clone across that *shifted/rotated* plane (§3) but only **welds
  verts that already sit on the world `axis = 0` coordinate plane** (within
  `merge_dist`). So a selection that lies on a shifted mirror plane — but not on
  the world `axis = 0` plane — reflects correctly yet **welds nothing**, producing
  a **disconnected** reflected copy. Put plainly: an off-origin mirror plane
  generally yields a disjoint reflected shell, because the reflection frame and
  the seam-test frame are different frames. A parity implementation must build the
  weld map from raw world coordinates and must not pass `matrix` into this
  predicate. (See §3, which owns the `matrix` frame; this section does not.)

- **The weld direction is clone → original.** The map's *key* is the cloned
  (reflected) vert; its *value* is the original. So the **original survives** and
  the clone is the one removed — the seam ends up sitting at the originals'
  positions, and the reflected half is stitched onto the originals rather than the
  other way round. This matters for survivor position and survivor customdata
  (weld-verts §3, §5.4): the original's per-vert attributes are what remain at the
  seam.

- **It is non-strict (`≤`).** A vert at *exactly* `merge_dist` welds. (This mirrors
  the spatial-merge boundary convention rather than the connected one; see
  [`FIND_DOUBLES.md`](FIND_DOUBLES.md) §3.1 for the analogous `≤` vs `<`
  distinction in a sibling operator.)

- **Off-plane verts are simply absent from the map.** A clone whose original is
  farther than `merge_dist` from the plane gets *no* weld entry, so it keeps its
  reflected position and stays a distinct vert — the reflected half's "free"
  interior. Only the seam verts collapse.

The resulting map is handed to weld-verts unchanged. Everything downstream — the
collapsed seam edges, any face that would degenerate, the customdata kept on the
surviving original — is weld-verts' contract ([`WELD_VERTS.md`](WELD_VERTS.md)
§5), not mirror's. Note the map mirror builds is naturally **flat** (every value
is an original, never itself a key — originals are never cloned-of-anything), so
it satisfies the flat-map invariant weld-verts requires
([`WELD_VERTS.md`](WELD_VERTS.md) §1.1) for free.

The reflected half has the header flags of its source except selection
([`DUPLICATE.md`](DUPLICATE.md) §4.1). That includes the faces and edges the weld rebuilds
at the seam. An original whose clone is welded onto it keeps its own flags, because the
clone has the same ones and is not selected ([`WELD_VERTS.md`](WELD_VERTS.md) §3.2). An
outermost run then does the selection flush ([`../BMESH.md`](../BMESH.md) §6).

### 4.1 `merge_dist = 0` and the disconnected result

With `merge_dist = 0`, only clones whose original is *exactly* on the plane weld.
A selection with **no** vert exactly on the plane therefore welds **nothing**: the
reflected copy is a fully disconnected mirror-image shell, sharing not even a seam
edge with the original. This is the lower-bound contrast that makes `merge_dist`
observable (§7) — and it is the same "empty weld map ⇒ no-op weld" path
weld-verts and remove-doubles already document
([`WELD_VERTS.md`](WELD_VERTS.md) §7).

---

## 5. UV mirroring (`mirror_u` / `mirror_v` / `mirror_udim`)

Every cloned loop copies its source loop's customdata verbatim as part of the
duplicate step ([`DUPLICATE.md`](DUPLICATE.md) §4) — **including** UVs. The UV-
mirror flags are an *additional* pass, applied to the cloned face loops **after**
the verbatim copy and **before** the weld, that **flips** the UV coordinate so the
reflected half's texture reads as a mirror image rather than a duplicate:

```rust
// Conceptual, over every loop of every cloned face, for each UV layer.
fn mirror_clone_uvs(clone_faces: &[FaceRef], mirror_u: bool, mirror_v: bool,
                    mirror_udim: bool) {
    for f in clone_faces {
        for l in loops_of(f) {
            for uv_layer in uv_layers() {
                let uv = get_uv(l, uv_layer);
                if mirror_u { uv[0] = mirror_coord(uv[0], mirror_udim); }
                if mirror_v { uv[1] = mirror_coord(uv[1], mirror_udim); }
                set_uv(l, uv_layer, uv);
            }
        }
    }
}

fn mirror_coord(c: f32, udim: bool) -> f32 {
    if udim {
        // Reflect within the integer tile the coordinate sits in: keep the
        // tile index (the floor), flip the in-tile fraction about the tile
        // centre. With `floor_part = c.floor()` and the in-tile position
        // `frac = c - floor_part` (the non-negative fractional part, in
        // [0, 1)), the reflected coordinate is `floor_part + (1.0 - frac)`,
        // which simplifies to `c.floor() + 1.0 - (c - c.floor())`.
        //
        // `floor_to_fraction` below names the `c - c.floor()` step
        // conceptually; an implementor uses whatever real method computes the
        // non-negative fractional part (e.g. `c - c.floor()` directly, NOT a
        // `fract` that can return a negative value for negative `c`).
        let floor_part = c.floor();
        let frac = floor_to_fraction(c); // = c - c.floor(), in [0, 1)
        floor_part + (1.0 - frac)
    } else {
        // Reflect about 0.5 of the unit square.
        1.0 - c
    }
}
```

The contract:

- **The flip is on the clone only.** Original loops keep their UVs untouched; only
  the reflected copy's UVs are mirrored, so the seam's two sides read as a
  reflection across the texture as well as across space.
- **`mirror_udim` changes the reflection centre, not whether it happens.** Without
  it, each axis reflects about the midpoint of the unit `[0, 1]` square
  (`u ↦ 1 − u`). With it, the reflection happens **within the UDIM tile** the
  coordinate lives in: the tile index (integer part) is kept and only the
  in-tile fraction flips. A UV at `2.3` mirrors to `2.7` under `mirror_udim`
  (stays in tile 2) but to `−1.3` without it (`1 − 2.3`), which would jump tiles.
  At a **tile boundary** (`c` exactly integer, `frac = 0`) the in-tile reflection
  maps `c ↦ c + 1` — the coordinate moves to the opposite edge of the same tile,
  which is the consistent limit of the formula and matches the non-UDIM
  `1 − c` only by coincidence at `c = 0`. An implementor should not special-case
  integers; the `floor_part + (1 − frac)` form handles them directly.
- **It only touches `CD_PROP_FLOAT2` (UV-shaped) loop layers.** Other loop
  customdata (colours, scalar fields) is copied verbatim by the duplicate step
  and is **not** flipped by these flags — UVs are the only attribute mirror
  treats as orientation-bearing.

UVs are therefore the one attribute axis where mirror **diverges from verbatim
copy**. Pinning this in a scaffold requires the canonical form to actually
capture loop-UV values (it does — `bmesh-compat-tests/src/canonical.rs` captures
`Float2` loop layers, see §8), and a contrast run with the flags **off** (UVs
copied straight) so the flip is distinguishable from a no-op.

---

## 6. Algorithm, end to end

```rust
fn mirror(mesh: &mut Mesh, params: MirrorParams) -> Vec<ElemRef> {
    // 1. Duplicate the selection's closure (DUPLICATE.md §3). The clone is
    //    coincident with the source; vert_map relates each source vert to
    //    its clone.
    let dup = duplicate(mesh, &params.geom);

    // 2. Reflect the clone's positions across the mirror plane (§3). This
    //    flips the winding of every clone face (determinant −1).
    reflect_clone_positions(&dup.geom_out_verts, params.matrix, params.axis);

    // 3. Build the seam weld map: weld each clone whose ORIGINAL lies within
    //    merge_dist of the WORLD `axis = 0` plane, onto that original (§4).
    //    Note this ranges over the verts NAMED IN `params.geom` directly — NOT
    //    the closure verts the duplicate pulled in (a face-only selection welds
    //    nothing) — and reads the RAW WORLD coordinate: `params.matrix` is NOT
    //    passed in (§4). The matrix reflects (step 2); it does not gate the weld.
    let weld_map = build_seam_weld_map(
        &input_verts_of(&params.geom), &dup.vert_map,
        params.axis, params.merge_dist,
    );

    // 4. Mirror the clone faces' UVs if requested (§5), after the verbatim
    //    CD copy (done in step 1) and before the weld.
    if params.mirror_u || params.mirror_v {
        mirror_clone_uvs(&dup.geom_out_faces,
                         params.mirror_u, params.mirror_v, params.mirror_udim);
    }

    // 5. Weld the seam (WELD_VERTS.md §3–§6): seam clones collapse onto their
    //    originals, seam-internal clone edges collapse, customdata of the
    //    surviving original is kept.
    //    geom.out is chosen first: only clones that the weld does not touch (§1).
    let geom_out = in_storage_order(without_elements_on(&dup.geom_out, weld_map.keys()));
    weld_verts(mesh, WeldVertsParams { targetmap: weld_map, use_centroid: false });

    // 6. The body computes no normal; an outermost run's return refreshes
    //    them all (§3).
    geom_out
}
```

The Euler/primitive inventory is entirely borrowed:

- **Duplicate** ([`DUPLICATE.md`](DUPLICATE.md)) — the clone + `vert_map`.
- **A per-vertex affine transform** — the reflection (no topology change).
- **A per-loop UV edit** — the optional mirror (no topology change).
- **Weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) — the seam merge.

Mirror introduces **no Euler operator of its own**. Its entire contribution is
the reflection transform (with its winding flip), the seam-test predicate that
builds the weld map, and the UV-mirror pass. A loopmesh implementation reduces to
composing the existing `duplicate` and `weld_verts`, plus the two
position/attribute passes between them.

---

## 7. Edge cases

- **No vert on or near the plane (`merge_dist` too small).** The weld map is
  empty; the weld is a no-op; the result is a **disconnected** reflected copy.
  This is the legitimate "mirror without welding" outcome (§4.1) and the
  lower-bound contrast for the `merge_dist` row.

- **The whole seam edge on the plane.** Both endpoints of a clone edge weld onto
  their originals, so the clone edge collapses (its endpoints become the same two
  originals) — handled by weld-verts' collapsed-edge path
  ([`WELD_VERTS.md`](WELD_VERTS.md) §5.1). The two halves end up sharing the
  original seam edge.

- **A face entirely on the plane.** All its corners weld; the clone face
  rebuilds onto the original corners and coincides with the original face — a
  duplicate face, which weld-verts adopts (keeps the pre-existing original,
  drops the rebuilt clone, [`WELD_VERTS.md`](WELD_VERTS.md) §5.3). A flat patch
  lying *in* the mirror plane therefore mirrors to itself with no net change.

- **A vert exactly at `merge_dist`.** Welds (the `≤` boundary, §4).

- **`merge_dist` larger than the geometry's extent.** Every original is within
  `merge_dist` of the plane, so **every** clone welds back — the reflected copy
  collapses entirely onto the original and the net result is the original mesh
  unchanged (every clone vert/edge/face either welds away or degenerates). This
  is the upper-bound degenerate case: too large a `merge_dist` erases the mirror.

- **Selection straddling the plane.** The verts on the `+` side and the verts on
  the `−` side both clone and reflect; their clones land on the opposite side.
  Only the verts *within `merge_dist` of the plane itself* weld. The result is a
  doubled, overlapping mesh — mirror is intended for one-sided selections, and
  straddling input produces self-overlapping geometry (not a guarded error, just
  rarely what a caller wants).

- **Loose / wire / mixed selection.** Routed through duplicate's closure exactly
  as any other selection ([`DUPLICATE.md`](DUPLICATE.md) §3, §8); a loose vert on
  the plane welds its clone away, a loose vert off the plane keeps a reflected
  copy. No special handling beyond what duplicate + weld already give.

- **Empty selection.** Duplicate does nothing, the weld map is empty, the weld is
  a no-op. A no-op overall.

- **Non-identity `matrix`.** The **reflection** plane is wherever the matrix
  places it (§3), but the **seam test does not follow it** — the seam test always
  reads the raw *world* `axis` coordinate and welds only verts on the world
  `axis = 0` plane (§4). So an off-origin (shifted or rotated) `matrix` reflects
  the clone across the shifted/rotated plane yet welds only verts that already lie
  on world `axis = 0`. The common case — a selection on the shifted plane but
  *not* on world `axis = 0` — therefore reflects correctly but welds **nothing**,
  yielding a **disconnected** reflected copy (the same no-weld outcome as §4.1,
  reached for a different reason). The two frames coincide only when `matrix`
  leaves the `axis = 0` plane fixed (the identity being the obvious case), and a
  loopmesh consumer that only ever mirrors about a coordinate plane can treat
  `matrix` as the identity and the seam test as "world `axis` coordinate within
  `merge_dist` of 0" — but must **not** generalise that to "mirror-space coordinate
  within `merge_dist` of 0" for shifted planes.

---

## 8. Equivalence and testing

Two mirror implementations are compatible if, for every `(geom, matrix,
merge_dist, axis, mirror_*)` and input mesh, the post-operator meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** — the
originals unchanged, the reflected half added at the mirrored positions, the seam
verts within `merge_dist` of the **world `axis = 0` plane** (§4) welded onto their
originals — and `geom.out` lists the same elements in the same order (§1). The observable contract:

- **Topology** — original selection intact; one surviving clone per closure vert
  *off* the seam, the seam clones welded away; clone edges intact except the
  seam-internal ones that collapsed; one clone face per selected face (modulo
  degenerate drops).
- **Positions** — each surviving clone vert at the reflection of its source's
  position across the `matrix`-defined mirror plane (§3); each welded seam vert
  (a vert within `merge_dist` of the **world `axis = 0` plane**, §4) at its
  original's position (the original survives, §4). Position equality is within the canonical
  quantisation epsilon (the reflection performs arithmetic; the seam coincidence
  is exact).
- **Winding / normals** — the reflected half's face normals point **opposite** to
  a non-reflected copy's (§3.1). **This axis is only pinned if the canonical form
  captures normals** — a topology-only comparison cannot see the flip. Use the
  normal-capturing canonical form (`from_*_with_normals`) to pin it.
- **UVs** — with `mirror_u` / `mirror_v` set, the cloned loops' UVs are flipped
  (§5); with them clear, the UVs are copied verbatim. **Only pinned if the
  canonical form captures the `Float2` loop layer** (it does) and the
  contrast run (flags off) is included.

Strong A/B cases to cover (building on `bmesh-compat-tests/src/fixtures.rs`):

- **Strip with one edge on the plane, welded.** The headline case (§2): a quad or
  small grid positioned so one edge lies on the `axis = 0` plane, `merge_dist`
  large enough to catch the on-plane verts. Pins the duplicate + reflect + seam
  weld composition and the element-count deltas (seam verts welded, seam edge
  collapsed). The `seam_strip` fixture (§ below) serves this. **Name the seam
  verts in `geom`** (in practice, every vert): the seam test ranges over the
  input vert set, not the duplicate's closure (§4), so a face-only `geom` welds
  nothing and the pin is meaningless.

- **`merge_dist` fires vs blocks (contrast).** The same fixture run with a
  `merge_dist` that catches the seam (verts weld, two halves share the seam edge)
  and with `merge_dist = 0` on a fixture with **no** vert exactly on the world
  `axis = 0` plane (§4) (nothing welds; the reflected copy is a disconnected
  shell). The contrast that
  makes `merge_dist` observable — a regression ignoring it fails one side.

- **Winding flip via normals (welded multi-face fixture).** Mirror a **welded
  multi-face** selection (e.g. the `seam_strip`) and compare the
  **normal-capturing** canonical forms. The fixture must weld so the reflected
  half's orientation is *fixed relative to the retained originals* — that is what
  makes the flip observable, because `canonical.rs` reduces each face normal
  **up to sign** (§8.1). A single mirrored face in isolation canonicalises
  identically whether or not it flipped (both `+n` and `−n` reduce to the same
  up-to-sign normal), so a single-face fixture pins **incidence only** and
  cannot pin the flip — do not scaffold the winding row on an isolated face.
  With the originals welded in, the reflected half's normals are pinned relative
  to the un-flipped originals' normals, so a regression that fails to flip the
  winding lands a face whose normal is wrong *relative to its welded neighbours*
  and diverges. Pins §3's determinant-−1 winding flip, which a topology-only
  comparison would miss.

- **UV mirror fires vs verbatim (contrast).** A fixture decorated with a per-loop
  UV layer, mirrored with `mirror_u = true` (UVs flipped on the clone) and again
  with `mirror_u = false` (UVs copied verbatim). Captured via the `Float2` loop
  layer the canonical form compares (§5). The contrast distinguishes the flip
  from the verbatim copy.

- **`mirror_udim` reflection centre.** A fixture whose UVs sit outside the unit
  square (e.g. in tile 2): `mirror_udim = true` keeps the tile (reflects within
  it) while `mirror_udim = false` reflects about `0.5` and jumps tiles. Pins the
  §5 in-tile-vs-unit-square distinction.

- **Disconnected mirror (`merge_dist = 0`, nothing on world `axis = 0` plane).** The reflected
  copy is a full disjoint shell — pins the §4.1 no-weld path and the doubled
  element counts.

The headline welded-strip case plus the `merge_dist` fires/blocks contrast
exercise the two structural axes unique to mirror: the seam weld and its
tolerance. The normals case and the UV case pin the two attribute axes mirror
flips rather than copies.

### 8.1 Canonical-form coverage note

The headline topology cases are pinned by the standard topology-only canonical
form. The two *attribute* axes mirror is special about — winding (via normals)
and UVs — each need the canonical form to capture them:

- **Winding** needs `CanonicalMesh::from_*_with_normals` **on a welded,
  multi-face fixture**. The normal axis is reduced **up to sign** in the
  canonical form, so an *isolated* mirrored face canonicalises identically
  whether or not it flipped — `+n` and `−n` collapse to the same value, and the
  single-face "compare normals" pin asserts nothing about the flip. The up-to-
  sign reduction only distinguishes the flip when the reflected half is **welded
  to retained, un-flipped originals**: then the reflected faces' orientations
  are fixed *relative to* the originals they share the seam with, and the whole
  reflected half flipping consistently against those fixed originals is what the
  canonical comparison detects. A regression that skips the flip lands reflected
  faces wound the same way as the originals across the seam, which the welded
  canonical form catches. A pure-topology scaffold — or a single-face
  normal-capturing scaffold — pins **incidence only** and must say so.
- **UVs** need the `Float2` loop-layer capture (`from_*_with_layers`), which the
  canonical form already supports (`canonical.rs`). The fixture must decorate the
  source with the UV layer and the scaffold must pass the layer spec to both
  sides' canonical builders.

A scaffold that decorates a fixture for one of these axes but compares only bare
topology pins nothing about that axis — confirm the capture before relying on it
(the project's canonical-coverage rule).

---

## 9. Relationship to neighbouring operators

- **duplicate** ([`DUPLICATE.md`](DUPLICATE.md)) is mirror's clone half: the
  closure walk, the verbatim customdata copy, and the `vert_map` the seam weld
  consumes are all duplicate's. Mirror differs from a bare duplicate only by
  reflecting the clone and welding its seam.

- **weld-verts** ([`WELD_VERTS.md`](WELD_VERTS.md)) is mirror's merge half:
  the seam collapse, the collapsed-edge / degenerate-face rules, and the
  survivor-customdata contract are all weld-verts'. Mirror's contribution is only
  the *map* (the seam test, §4) it hands weld-verts.

- **find-doubles / remove-doubles**
  ([`FIND_DOUBLES.md`](FIND_DOUBLES.md), [`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md))
  build their weld map by **proximity clustering**; mirror builds its weld map by
  the **seam test** instead (an analytic plane-distance predicate, not a spatial
  search). Both feed weld-verts the same flat-map shape. Mirror's seam test is the
  reflection-specific analogue of find-doubles' clustering.

- **symmetrize** is mirror's near-twin: rather than reflecting an arbitrary
  selection, symmetrize takes the *whole* mesh, **deletes** the geometry on one
  side of the plane, and mirrors the surviving side onto the deleted side — so it
  is "delete one half, then mirror the other" where mirror is "reflect the
  selection and weld". The reflect + seam-weld core is shared; symmetrize adds the
  half-deletion and a directional ("which side is the source") choice that mirror
  does not have. Mirror is the simpler building block and should land first.

- **spin** chains duplicate (or extrude) around an axis. Like mirror it leans on
  duplicate's clone + map, but it *rotates* each copy (a determinant-+1 transform,
  no winding flip) rather than reflecting, and it can weld the loop closed rather
  than at a plane. Mirror is the single-reflection special case of the same
  "clone, transform, optionally weld" family.
