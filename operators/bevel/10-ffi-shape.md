# 10. The FFI shape a future scaffold needs

A self-test scaffold for the foundational case would drive the bevel BMOP
through its full slot list (§1). The BMOP has no convenience C wrapper in the
vendored cut, so the shim would build the operator from its slot form: an
element buffer for `geom`, the float / int / bool scalar slots for every
parameter, and the three output element buffers. The conceptual signature a
future binding would expose (parameter set drawn from §1.2, defaults chosen so
the foundational case is reachable by passing only `geom`, `offset`, and
`affect = VERTICES`, `segments = 1`, `offset_type = OFFSET`):

```text
bms_bevel(
    bm,
    geom_elems, geom_len,   // the verts/edges to bevel (%eb-style buffer)
    offset,                 // float
    offset_type,            // int enum (0 = OFFSET for the foundational case)
    segments,               // int (1 = foundational)
    profile,                // float
    profile_type,           // int enum
    affect,                 // int enum (0 = VERTICES for the foundational case)
    clamp_overlap,          // bool
    material,               // int (-1 = inherit)
    loop_slide,             // bool
    mark_seam, mark_sharp,  // bool
    harden_normals,         // bool
    face_strength_mode,     // int enum
    miter_outer, miter_inner, // int enum
    spread,                 // float
    vmesh_method            // int enum
)
```

with the new geometry harvested from the operator's `verts.out` / `edges.out` /
`faces.out` slots (or, equivalently, by the tag the operator leaves on new
elements). Until that binding lands, the foundational row stays 📝.

**Material read-back for the `material` scaffold (§6.6 / §9).** The `material`
slot is already part of the `bms_bevel` signature (it is the int slot between
`clamp_overlap` and `loop_slide` in the §1 survey), so *driving* an explicit or
`-1`-inherit material bevel needs no new binding. But *verifying* it does: the
material-index-aware canonical compare needs to read each face's material back,
and on the BMesh side the material is the **`mat_nr` face-header field**, not a
customdata layer — so the layer-keyed canonical read-back (which looks layers up
by name) cannot see it. A material scaffold therefore needs a bulk per-face
`mat_nr` read-back that returns one slot per face in the same enumeration order
the topology snapshot uses, so the canonical form can fold it in as a face
`material_index` layer and line the two sides up. **That gap is now closed:** the
bulk per-face read-back exists alongside the single-face getter, the canonical
form folds `mat_nr` in as a `material_index` face layer, and the `material` row is
**pinned by real cross-backend A/B tests** (both the explicit-stamp and the
`-1`-inherit arm), not by a stub. What §9 identifies as the *next* strengthening is
orthogonal to this read-back: arm (1) there — the stage-1 `material`-independence
contrast — additionally needs a **non-material per-face layer** in the canonical
form, since the slot alone cannot express the whole-block inherit.

**Seam / sharp read-back for the `mark_seam` / `mark_sharp` scaffold (§6.7 /
§6.7.5 / §9).** Both flags are already part of the `bms_bevel` signature (the two
bool slots between `loop_slide` and `harden_normals`), so *driving* a seam / sharp
bevel needs no new binding. *Verifying* it once needed one: the seam/sharp-aware
canonical compare must read each edge's seam (`BM_ELEM_SEAM`) and sharp (cleared
`BM_ELEM_SMOOTH`) header bits back, and on the BMesh side these live in the
per-edge **`hflag` header field**, not a customdata layer. That gap is now
**closed**: a bulk per-edge `hflag` read-back returns one `hflag` value per edge
in the same `BM_ITER_MESH(BM_EDGES_OF_MESH)` order the topology snapshot uses (the
analogue of the bulk per-face `mat_nr` read-back), and the canonical form folds
the seam / smooth bits in as per-edge boolean layers keyed `seam` / `sharp` so the
two sides line up. On the strength of that read-back the seam / sharp scaffolds are
live: the single-segment junction bridging pin (§6.7.4), the vertex-bevel
inertness pin (§6.7.2), and now the **multi-segment junction-run bridging** pin
(§6.7.5) — a `segments = 2` 3-edge cube-corner junction with two seamed edges
flanking an unseamed gap edge, whose seam bridges across the gap as a *two-edge*
outermost-ring profile-chain run, contrasted ON-vs-OFF for non-vacuity. The
multi-segment scaffold is a self-test today (both sides run `bms_bevel`) pending
the loopmesh `segments ≥ 2` + `mark_seam` path.

**Weight-honouring invocation for the per-element bevel weights scaffold (§8.7 /
§9).** Unlike `material` and `mark_seam` (where *driving* the bevel needs no new
binding and only the *read-back* is missing), the per-element bevel weights need a
new **driving** path. The reason is the §8.7.6 gate: the operator slot form
forwards every parameter slot but **hard-wires the weight gate (`use_weights`)
off**, so even a mesh carrying the `bevel_weight_vert` / `bevel_weight_edge` layers
is beveled as if unweighted. An empirical check confirms this — a slot-form bevel
of a weighted fixture and of the same fixture without the layer produce
**identical** canonical meshes. So the existing operator binding cannot serve as
the weight oracle. What is needed is one of:

- a **direct mesh-bevel binding** that exposes the gate-on entry (the modifier-side
  bevel call) with the weight gate forced true and the two named weight layers read
  from the mesh; or
- an **extended slot-form binding** carrying an explicit `use_weights` flag (and,
  to *write* the weights for the test fixture, the existing per-element float CD
  setter already suffices — the layers are ordinary `float` customdata named
  `bevel_weight_vert` / `bevel_weight_edge`, written via the standard
  `with_vert_cd` / `with_edge_cd` decoration).

Either binding lets the oracle honour the weight layers; the *verification* side
needs **no** new read-back, because [W] is a pure **position** axis (it scales the
offset, moving ring verts / strip verts) that the existing topology+position
canonical form already captures — distinct weights produce a non-uniform geometry
the position buckets distinguish (§9). Until a weight-honouring driving binding
lands, the **Per-element bevel weights** row stays 📝 (guide complete in §8.7,
scaffold blocked on the driving FFI — *not* on any read-back, and *not* on the
multi-segment vmesh machine, since [W] is realised at `segments = 1`, §8.7.5).

**`loop_slide` needs no new binding (§8.8 / §9).** Unlike the per-element weights,
`loop_slide` is a **real bevel BMOP slot** — the bool slot already present in the
`bms_bevel` signature above — so the slot-form operator binding **drives it
through** to the operator (no hard-wired gate, unlike `use_weights`). An empirical
check confirms the slot is honoured: a slot-form bevel of an **irregular** junction
(§8.8.5) with `loop_slide = true` and the same junction with `loop_slide = false`
produce **different** canonical meshes (one boundvert moved), so the oracle
distinguishes the two settings. And the *verification* side needs **no** read-back,
because `loop_slide` is a pure **position** axis (it slides a boundvert) that the
existing topology+position canonical form already captures (§9). So the
`loop_slide` row is **scaffoldable today** on the existing binding: the only
requirement is the **irregular-junction fixture** (one silhouette leg in the
beveled sector, unequal flanking angles) that makes the slide observable rather
than a no-op. With that fixture in hand the row lands at 🔬 (runnable self-test
scaffold), not blocked on any FFI or the vmesh machine.
