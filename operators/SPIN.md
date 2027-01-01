# Spin

This document describes the **spin** operation in detail: BMesh's
rotate-extrude (lathe / screw) tool. Spin takes a selection of geometry and
sweeps it around an axis, emitting a band of new geometry at each angular
step, so that the swept selection traces out a surface of revolution. A
profile edge spun a full turn becomes a tube; a profile spun a quarter turn
becomes a quarter-pipe; a face spun with a per-step axial translation becomes
a helical ramp.

Spin is a **composite** operator: it owns no Euler-operator surgery of its
own. Every step is built entirely out of operators documented elsewhere —
[`EXTRUDE.md`](EXTRUDE.md) (region extrude), [`DUPLICATE.md`](DUPLICATE.md),
[`ROTATE.md`](ROTATE.md) (the affine-rotation transform), and
[`TRANSLATE.md`](TRANSLATE.md). Spin's contribution is the *loop*: it chains
those primitives `steps` times, threading each step's output into the next
step's input, and (optionally) welds the final ring back onto the first when
the sweep closes a full revolution. The guide below therefore spends most of
its length on the step loop, the seam between steps, the 360°-merge, and the
winding/element-count bookkeeping — and defers the per-step surgery itself to
the cross-referenced chapters.

Spin sits in the same composite family as
[`MIRROR.md`](MIRROR.md) and [`SYMMETRIZE.md`](SYMMETRIZE.md) — operators that
orchestrate duplicate / transform / weld rather than performing kernel
surgery. The distinguishing feature of spin is that the orchestration is
*iterated*: where mirror clones once and reflects once, spin clones-or-extrudes
`steps` times, each clone rotated a little further around the axis than the
last.

---

## 1. Parameters and output slots

Spin takes one mixed-geometry selection (the profile to sweep) and a bag of
sweep parameters:

| Parameter | Type | Meaning |
|---|---|---|
| `geom` | mixed element set | The profile: verts, edges, and/or faces to sweep around the axis. This is the input handed to the per-step extrude (or duplicate). A face profile sweeps into a solid band of quads; an edge profile sweeps into a one-quad-wide ribbon; a vert profile sweeps into a polyline of wire edges. |
| `cent` | vec3 | The rotation centre — a point on the axis. Every step's rotation is about the line through `cent` along `axis`. |
| `axis` | vec3 | The rotation axis direction. Normalised internally, so its magnitude is irrelevant; only its direction matters. |
| `angle` | float (radians) | The **total** sweep angle, distributed evenly across the `steps`. `2π` is a full revolution; `π` a half; negative angles sweep the other way. |
| `steps` | int | The number of angular steps. Each step advances the sweep by `angle / steps` radians and emits one band of new geometry. `steps` rings of geometry are produced for an extrude sweep (see §6). |
| `dvec` | vec3 | A per-step **screw translation**: after each step's rotation, the newly-emitted geometry is additionally translated by a running vector that starts as `dvec` and is rotated cumulatively by each step's total-angle matrix (see §4.3). Zero `dvec` gives a flat lathe; non-zero gives a helix / screw. |
| `space` | mat4 | A coordinate frame (typically an object matrix) in which `cent`, `axis`, the rotation, and the translation are all expressed. Passed straight through to the per-step `rotate` / `translate` sub-operators. A null / identity `space` means "world space". Its inverse follows [`TRANSFORM.md`](TRANSFORM.md) §4.1, with no tolerance: a non-zero `space` whose determinant is exactly 0, such as `diag(1, 1, 0)`, sends every new vertex to the origin, and a tiny scale is inverted like any other frame. |
| `use_duplicate` | bool | Choose the per-step primitive: **clear** (the default) extrudes the running ring (so consecutive rings are stitched by side walls into a continuous surface); **set** duplicates the *original* profile afresh each step (so the steps are disconnected copies, fanned around the axis with no walls between them). See §3. |
| `use_merge` | bool | When the sweep is a full revolution, weld the last ring back onto the first so the surface closes seamlessly instead of leaving a doubled seam. Only meaningful for `use_duplicate = false` and `steps ≥ 3` (see §5). |
| `use_normal_flip` | bool | Reverse the winding of the swept band's walls, flipping the surface of revolution inside-out. Threaded into the first step's extrude as its `use_normal_flip` (see §4.2). |

The operator emits a single output slot:

| Output | Type | Contents |
|---|---|---|
| `geom_last.out` | mixed element set | The geometry produced by (or surviving from) the **final** step — the "leading edge" of the sweep. For an extrude sweep this is the last extruded ring (the rim a caller would select to continue sweeping or to cap). For a duplicate sweep it is the last duplicated copy. The slot is **seeded with a copy of the input `geom`** before the loop and overwritten by each ordinary step, so its post-return contents depend on whether — and how — the loop ran. **Exception — the full-revolution merge:** when `use_merge` welds the closing ring back onto the seam, the slot is *not* re-written by the merge step and is left holding the **penultimate** extruded ring (one ring-worth of geometry, intact), not the welded seam and not an empty set (§5.5). **Exception — `steps = 0` / empty `geom`:** when the loop never overwrites the seed (zero steps, or an empty selection with nothing to emit), the slot is left holding the **seeded copy of the input `geom`** — the input set passed straight back, which is empty for an empty selection and the input profile itself for `steps = 0` (§7). |

Note what is *not* in the output: spin does not return the whole swept
surface, only its leading edge. A caller wanting every emitted element must
collect them itself (e.g. by flagging before/after, or by walking out from the
profile). This mirrors the "last result" semantics of the underlying chained
extrudes.

---

## 2. The structural picture

Spin sweeps a profile around an axis. Take the simplest non-trivial profile —
a single straight edge `a–b` lying in a plane that contains the axis — and
spin it `steps = 4` times through `angle = 2π` (a full revolution) with
`use_duplicate = false`, `use_merge = false`:

```
    axis (vertical)
      │
      │   a0          a1
      │   ●───────────●          step 1: extrude a0–b0 to a1–b1,
      │   │  wall 0   │                  rotate a1–b1 by 90°
      │   ●───────────●
      │   b0          b1
      │
   top view (looking down the axis), all four steps:

                    a1
                    ╎
              ┌─────╎─────┐    each ● is a copy of profile vert a at a
              │     ╎     │    successive 90° rotation. The dashed spokes
        a2 ●╌╌┼╌╌╌╌╌●╌╌╌╌╌┼╌╌● a0,a4   ╎/╌ are the original profile edge
              │   (axis)  │    (spoke a0) and its three rotated copies
              └─────╎─────┘    (a1, a2, a3); the boxed regions ┌─┐ between
                    ╎          consecutive spokes are the four wall quads.
                    a3         After the full revolution a4 lands exactly on
                               a0, so a0 and a4 are drawn coincident.
```

The profile edge `a–b` becomes a "spoke" of the wheel. Each step extrudes the
current leading spoke into a new spoke 90° further round, leaving a wall quad
bridging the two. After four steps the leading spoke has come back to the
profile's original angular position. If `use_merge` is set the leading spoke
is welded onto the original profile spoke and the wheel closes into a clean
four-quad tube; if not, the leading spoke sits at the same position as the
original but is a *distinct* set of verts/edges, leaving a doubled seam (two
coincident spokes, a duplicated wall — see §5.1).

The same picture generalises:

- **Profile = face.** Each step extrudes the running face-ring; the band
  between consecutive rings is a closed loop of wall quads. Without
  `use_merge`, every step after the first deletes the previous leading
  ring's faces, so the tube of quad bands ends in the original profile
  (when step 1 keeps it, §6.1) at one end and the final cap at the other.
  With `use_merge` nothing is deleted: the original and the `steps − 1`
  intermediate caps stay inside the closed tube, and the weld removes the
  final cap, which duplicates the original (§6.2).
- **Profile = vert.** Each step extrudes the running vert (the isolated-vert
  wire of region extrude, [`EXTRUDE.md`](EXTRUDE.md) §3.5) into a new vert one
  step round, joined by a wire edge — the sweep traces a polyline approximating the
  circle.
- **`use_duplicate = true`.** No walls. Each step *duplicates the original
  profile* and rotates the copy to that step's angle. The output is a fan of
  `steps` disconnected copies of the profile, like the spokes of a wheel with
  no rim. Used for radial arrays (e.g. duplicating a bolt around a flange).

The rest of this chapter walks the step loop (§3–§4), the 360°-merge (§5),
the element-count deltas (§6), and the edge-case / A/B taxonomy (§7).

---

## 3. The two sweep modes

The single most consequential parameter is `use_duplicate`, because it
chooses the per-step primitive and thereby whether the sweep is a *connected
surface* or a *disconnected array*.

### 3.1 Extrude mode (`use_duplicate = false`, the default)

Each step **extrudes the running leading ring**. The running ring starts as
the original `geom` profile; after step `k` it is the `k`-th extruded ring.
The per-step procedure is:

1. Region-extrude the current leading ring
   ([`EXTRUDE.md`](EXTRUDE.md) §2–§8), producing a duplicate leading ring
   joined to the previous one by a band of side walls.
2. Rotate the just-extruded ring about the axis by the step's *delta* angle
   (the angle from the previous step's position to this step's position),
   carrying it to its new angular position (§4.1).
3. Apply the screw translation `dvec`, if non-zero (§4.3).
4. Make the just-extruded-and-rotated ring the new leading ring for the next
   step.

The extrude is run with carefully chosen flags so the chain stays
self-consistent (§4.2). The originals are kept at every step only when
merging (`use_keep_orig` is tied to `use_merge`). Without merging, each step
after the first deletes the previous leading ring's faces, and step 1 keeps
the original profile only when it has no surround or `geom` is faces-only
([`EXTRUDE.md`](EXTRUDE.md) §3.1, §3.2.1). The input flip is *skipped*, and
after the first step the winding cue is taken from each original edge's
radial entry, which is the previous step's wall, rather than from the
freshly-duplicated ring. Those flag choices are what let the wall bands wind
consistently all the way around a multi-step sweep — without them the second
step's walls would wind off the just-created duplicate, whose orientation is
not yet anchored to anything (see [`EXTRUDE.md`](EXTRUDE.md) §4.2 / §5).

The result of an extrude sweep is one continuous surface: the original
profile, `steps` walls-bands, and the final leading ring, all stitched
together.

### 3.2 Duplicate mode (`use_duplicate = true`)

Each step **duplicates the original profile** (not the running ring) and
rotates the fresh copy to that step's *total* angle. The per-step procedure
is:

1. Duplicate the original `geom` profile ([`DUPLICATE.md`](DUPLICATE.md)),
   producing an independent clone.
2. Rotate the clone about the axis by the step's **total** angle — the full
   accumulated angle from the profile's starting position, not a per-step
   delta (§4.1). Each clone is rotated from the original, so there is no
   step-to-step error accumulation in the angle, and no wall stitching.
3. Apply the screw translation `dvec`, if non-zero.

Because every clone is made from the same original and there are no walls, the
output is `steps` disconnected copies fanned around the axis. `use_merge`,
`use_normal_flip`, and the extrude-specific flags are all irrelevant in this
mode — there is nothing to weld and no wall winding to flip.

Every copy has the profile's header flags except selection
([`DUPLICATE.md`](DUPLICATE.md) §4.1). The profile keeps all of its own. An outermost run
then does the selection flush ([`../BMESH.md`](../BMESH.md) §6).

This mode is the "radial array" tool: it produces the same topology as calling
[`DUPLICATE.md`](DUPLICATE.md) `steps` times and rotating each copy, with the
convenience of the single operator and the shared sweep parameters.

### 3.3 Why the running ring vs. the original matters

The distinction between "extrude the *running* ring" and "duplicate the
*original*" is the crux of the two modes:

- Extrude mode threads each step's output into the next step's input, so the
  geometry grows incrementally and each new ring is physically attached
  (by walls) to the previous one. The per-step rotation is therefore a *delta*
  (carry the new ring from where it was born — at the previous step's angle —
  to this step's angle).
- Duplicate mode always starts from the pristine original, so each clone is
  rotated by its *total* angle from the origin. There is no attachment and no
  incremental growth.

The angle bookkeeping (delta vs. total) is the direct consequence of this and
is detailed in §4.1.

---

## 4. The step loop

This section pins the per-step arithmetic and flag-threading that an
implementer must reproduce exactly for parity.

### 4.1 Per-step rotation angle

The total sweep `angle` is divided evenly across `steps`. Define the
*cumulative* angle reached after `k` complete steps as:

```
cumulative(k) = angle * k / steps        for k in 0..=steps
```

so `cumulative(0) == 0` (the profile's start) and `cumulative(steps) == angle`
(the full sweep). Computing each step's matrix from `cumulative(k)` directly
— rather than by repeatedly composing a single per-step rotation — avoids
floating-point drift accumulating around the sweep. This is the parity-critical
arithmetic choice: an implementation that instead multiplies a fixed per-step
matrix `steps` times will drift and fail a tight-tolerance A/B comparison on
the later rings.

The angle a given step *applies to its geometry* depends on the mode:

- **Duplicate mode:** the clone is rotated by the **total** cumulative angle
  `cumulative(k)` for step `k` (k = 1..=steps), because it is freshly cloned
  from the un-rotated original.
- **Extrude mode:** the new ring is rotated by the **delta**
  `cumulative(k) - cumulative(k-1)`, because it was born (by the extrude
  duplicating the previous leading ring) already sitting at the previous
  step's angle `cumulative(k-1)`, and must be carried forward to
  `cumulative(k)`.

Both rotations are about the line through `cent` along the normalised `axis`,
expressed in `space`, and delegate to the [`ROTATE.md`](ROTATE.md)
affine-rotation transform on exactly the step's new geometry (the duplicate's
`geom.out`, or the extrude's `geom.out`).

### 4.2 Extrude flag threading

In extrude mode each step's region-extrude is invoked with a specific flag
set, and the values depend on the step index `k` (1-based) and the operator's
own parameters:

| Extrude flag | Value at step `k` | Why |
|---|---|---|
| `use_keep_orig` | `use_merge` | When merging a full revolution, the originals must be kept so the final-vs-first weld has both copies to fuse. When not merging, extrude's own delete rule applies ([`EXTRUDE.md`](EXTRUDE.md) §3.2.1). From step 2 on, `geom` is the previous step's whole `geom.out`, so its edges are named and each carries the previous step's wall, a face outside the input. The delete pass therefore runs and kills the previous leading ring's faces, and their edges become the bottoms of the new walls. At step 1 the user's `geom` decides; an isolated face profile has no surround and is kept. |
| `use_normal_flip` | `use_normal_flip && (k == 1)` | The user's flip is applied **only at the first step**. After that, each step's winding is inferred from the previous step's walls (next row), so re-flipping per step would un-flip on alternate steps. |
| `use_normal_from_adjacent` | `k != 1` | The **first** step winds its walls off the freshly-duplicated ring (there is no prior surround yet); **every subsequent** step takes its winding cue from each original edge's radial entry, which is the previous step's wall, keeping the whole sweep's walls consistently oriented. See [`EXTRUDE.md`](EXTRUDE.md) §4.2 (option 3) / §5.1. |
| `skip_input_flip` | `true` (always) | Spin manages orientation across the chain itself and does not want extrude flipping the kept originals between steps (which would alternate the surface's facing). See [`EXTRUDE.md`](EXTRUDE.md) §6.1. |

The first-step-only `use_normal_flip` and the after-first `use_normal_from_adjacent`
together are the mechanism that makes a multi-step sweep wind consistently —
the first step sets the orientation, and every later step inherits it from its
neighbour rather than re-deriving it. An A/B test must pin a `steps ≥ 2` sweep
to catch a winding regression that only shows up from the second step onward.

### 4.3 The screw translation `dvec`

When `dvec` is non-zero, after each step's rotation the step's new geometry is
additionally translated. The translation vector is **not** a fixed world
vector, and — crucially — it is **not** recomputed from scratch each step. It
is a single running vector, seeded with the input `dvec`, that is **rotated in
place** by the step's **total-angle** matrix at every step, accumulating the
rotations of all prior steps.

The matrix that advances `dvec` is the **total-angle** matrix for the step —
the rotation by the *cumulative* angle `cumulative(k)` reached after `k` steps
(§4.1), **not** the per-step delta matrix that extrude mode applies to the
geometry. In duplicate mode this happens to be the same matrix the geometry is
rotated by (duplicate mode rotates the clone by the total angle too); in
extrude mode it is a *different* matrix from the delta that carries the
extruded ring forward. Either way, the `dvec` advance is driven by the
total-angle matrices, and it is **cumulative**: each step left-multiplies the
*already-advanced* `dvec`, not the original.

Maintain a running vector `d` (mutable, persisting across the loop), initialised
to the input `dvec`. At step `k` (1-based), with `R_total(k)` the total-angle
matrix for that step:

```
d  <-  R_total(k) * d          // mutate the running vector in place
translate(this_step_new_geom, d, space)
```

The translate target `this_step_new_geom` must be the step's **actual new ring
elements** — the same mesh vertices that get threaded forward as the next step's
extrude input — and *not* a fresh duplicate buffer holding a private copy of
those vertices. In the §4.4 loop this is why the translate runs on `geom_last`:
on a non-merge step `geom_last` is a reference vector *aliasing* exactly those
new ring vertices (the slot copy at line 400 clones the reference vector, not
the geometry it names), so translating `geom_last` moves the very ring that
becomes the next extrude's base. That reference-aliasing is what makes the
through-chain accumulation hold: each step's translation lands on the ring fed
into the next step, so the running sum below builds up across steps. Translate a
detached duplicate instead and the accumulation argument collapses — the next
step would extrude from an un-translated ring and step `k`'s `dvec` advance
would be lost. (The merge step is the deliberate exception: there the slot copy
is skipped, so `geom_last` lags one ring behind and the translation lands on the
penultimate ring, §5.5.)

Unrolling the recurrence, the translation actually applied at step `k` is the
**cumulative product of all the total-angle matrices up to and including step
`k`**, applied to the original `dvec`:

```
applied_k = ( R_total(k) * R_total(k-1) * ... * R_total(1) ) * dvec
```

This is the load-bearing detail, and it is *not* the same as either of the two
tempting shortcuts:

- It is **not** `R_total(k) * dvec` (the total matrix on a *fresh* `dvec`) —
  that drops the accumulation from the earlier steps.
- It is **not** `R_delta(k) * dvec` (the per-step *delta* matrix on a fresh
  `dvec`) — that uses the wrong matrix *and* drops the accumulation.

**Why the two shortcuts nonetheless pass an axial pin.** If `dvec` is parallel
to the axis, every total-angle matrix fixes it (rotating an axial vector about
the axis is the identity on that vector), so the running `d` never changes and
every step translates by the constant axial `dvec`. In that case all three
formulas — the true cumulative product, `R_total(k) * dvec`, and
`R_delta(k) * dvec` — collapse to the same constant axial vector. A clean
uniform helix has an axial `dvec`, so every axial screw pin passes regardless
of which formula a port uses. The formulas only diverge for a **non-axial**
`dvec` (one with an in-plane component, e.g. `[0.3, 0, 0.5]` about `+z`): there
the running vector genuinely rotates, the cumulative product is a sequence of
distinct in-plane directions, and a port using either shortcut traces a
different curve. A non-axial `dvec` pin is therefore the only A/B case that
distinguishes the true advance from the shortcuts.

Geometrically the leading ring also accumulates the translations through the
extrude chain: extrude mode threads each step's translated ring into the next
step's extrude input, so after step `k` the leading ring sits at the running
*sum* `applied_1 + applied_2 + ... + applied_k` above its pure-rotation
position. For an axial `dvec` that sum is `k * dvec`, the clean per-step rise
of a uniform screw; for a non-axial `dvec` it is a spiral whose offset turns
with the sweep. The translate delegates to [`TRANSLATE.md`](TRANSLATE.md) on the
step's new geometry.

### 4.4 The loop, in pseudocode

```rust
fn spin(mesh: &mut Mesh, p: SpinParams) -> Vec<ElemRef> {
    let axis = normalize(p.axis);
    let use_dvec = p.dvec != Vec3::ZERO;
    // The full-revolution merge is only attempted when asked AND the ring
    // is fat enough to close cleanly (§5.2).
    let do_merge = p.use_merge && p.steps >= 3;

    // The running "leading ring" — starts as the profile, advances each step.
    let mut leading: Vec<ElemRef> = p.geom.clone();
    // The running screw-translation vector — seeded with the input dvec and
    // rotated IN PLACE by each step's total-angle matrix (§4.3). It is NOT
    // recomputed from p.dvec each step.
    let mut dvec_running: Vec3 = p.dvec;
    // The *returned* slot — seeded with the profile, then re-written by each
    // NON-merge step only. The merge step deliberately leaves it untouched, so
    // after a full-revolution merge it stays at the penultimate ring (§5.5).
    let mut geom_last: Vec<ElemRef> = p.geom.clone();

    if do_merge {
        record_original_vert_identities(mesh);   // §5.3
    }

    for k in 1..=p.steps {
        // Cumulative angle bookkeeping (§4.1).
        let total_k = p.angle * (k as f32) / (p.steps as f32);
        // The TOTAL-angle matrix for this step. Drives both the duplicate-mode
        // geometry rotation AND the dvec advance (§4.3) — note the latter holds
        // even in extrude mode, where the GEOMETRY is instead carried by the
        // delta matrix below.
        let total_matrix: Mat3 = axis_angle_to_mat3(axis, total_k);

        let new_geom: Vec<ElemRef>;

        // Whether this step re-writes the returned slot. Every step does,
        // EXCEPT the final merge step, which welds its ring away and leaves
        // geom_last frozen at the prior (penultimate) ring (§5.5).
        let mut writes_geom_last = true;

        if p.use_duplicate {
            // §3.2 — clone the *original* profile, rotate by the TOTAL angle.
            new_geom = duplicate(mesh, &p.geom);
            rotate(mesh, &new_geom, p.cent, total_matrix, p.space);
        } else {
            // §3.1 — extrude the *running* ring with the §4.2 flag threading.
            let extruded = extrude_region(mesh, &leading, ExtrudeFlags {
                use_keep_orig:            do_merge,
                use_normal_flip:          p.use_normal_flip && (k == 1),
                use_normal_from_adjacent: k != 1,
                skip_input_flip:          true,
                ..Default::default()
            });
            new_geom = extruded.geom_out;

            let is_last_merge_step = do_merge && (k == p.steps);
            if !is_last_merge_step {
                // Rotate the extruded ring by the DELTA angle (§4.1) — note
                // this is the delta matrix, NOT the total_matrix used for dvec.
                let total_prev = p.angle * ((k - 1) as f32) / (p.steps as f32);
                let delta = total_k - total_prev;
                let delta_matrix = axis_angle_to_mat3(axis, delta);
                rotate(mesh, &new_geom, p.cent, delta_matrix, p.space);
            } else {
                // §5 — the final ring is *not* rotated into the seam; it is
                // welded back onto the originals instead. The weld runs on the
                // extrude's OWN output list (a scratch set), and the slot spin
                // returns is deliberately not re-written here (§5.4, §5.5).
                weld_final_ring_onto_originals(mesh, &mut new_geom);  // §5.3-§5.4
                writes_geom_last = false;
            }
        }

        if writes_geom_last {
            geom_last = new_geom.clone();  // re-write the returned slot (non-merge only)
        }

        if use_dvec {
            // §4.3 — advance the RUNNING dvec in place by this step's
            // TOTAL-angle matrix (cumulative across steps), then translate
            // geom_last. The slot copy above already ran, so on a non-merge
            // step geom_last names this step's new ring; on the merge step it
            // names the penultimate ring (the copy was skipped, §5.5), which is
            // why the merge step's dvec lands on the prior ring.
            // Note: the matrix is total_matrix even in extrude mode, and the
            // mutation persists into the next iteration — it is NOT R * p.dvec.
            dvec_running = total_matrix * dvec_running;
            translate(mesh, &geom_last, dvec_running, p.space);
        }

        leading = new_geom;                // thread output into next step's input
    }

    geom_last   // == geom_last.out (§1, §5.5)
}
```

The two branches (`use_duplicate`) share the angle bookkeeping and the `dvec`
post-step but otherwise touch disjoint primitives — duplicate+rotate vs.
extrude+rotate+(optional weld). The loop's invariant is that, on entry to step
`k`, `leading` names the geometry sitting at `cumulative(k-1)`. Note the two
buffers `leading` and `geom_last`: `leading` always advances to the just-built
ring (it feeds the next extrude), whereas `geom_last` — the returned slot — is
skipped on the merge step so it lags one ring behind. They coincide on every
step except the final merging one, which is the whole subtlety of §5.5.

---

## 5. The 360° merge (`use_merge`)

A full-revolution extrude sweep, if left alone, brings the final leading ring
back to the *same position* as the original profile but as a distinct,
doubled set of geometry. `use_merge` fuses that final ring back onto the
original so the surface closes seamlessly. This is the most intricate part of
the operator and the part most worth A/B-pinning.

### 5.1 What "doubled seam" means

After `steps` extrude steps through a full `2π`, the leading ring's verts sit
exactly on top of the original profile's verts (modulo float error), and its
edges on top of the original edges. Without a merge:

- each original profile vert has a coincident final-ring vert (two verts at
  one point);
- each original profile edge has a coincident final-ring edge;
- the last wall band joins ring `steps − 1` to the final ring and has full
  width. No band joins the final ring to the originals, so the surface stays
  open along the seam.

With a merge, the final extrude is not rotated (§4.4). Its band has zero
width until the vert splice (§5.4) moves the band's far side onto the
originals.

The merge removes that redundancy by welding the final ring's verts onto the
originals, splicing the coincident edges, and culling the now-duplicate faces.

### 5.2 The `steps >= 3` gate

`use_merge` is honoured **only when `steps >= 3`**. With one or two steps a
full-revolution sweep cannot form a closed ring of distinct walls worth
merging (a 2-step `2π` sweep folds the profile back on itself through a
half-turn each step — there is no clean ring to close), so the merge is
suppressed and the sweep behaves as if `use_merge` were clear. An implementer
must reproduce this gate: `use_merge` is effectively `use_merge && steps >= 3`
everywhere it is consulted (including the `use_keep_orig` threading in §4.2).

### 5.3 Identifying which final vert maps to which original

The merge needs, for each final-ring vert, the original profile vert it should
fuse onto. The correspondence is established **before** the loop runs, by
recording each original vert's identity, and then recovered **after** the
final step by reading that identity off the final-ring vert. The mechanism:

- Before stepping, snapshot a stable identity (e.g. an index) for every
  original vert and stash it somewhere that the duplicate/extrude chain
  *carries forward* into the copies. BMesh stashes the index in the vert's
  normal field (which is recomputed afterward anyway, since spin is flagged
  to recalc normals), so each extruded copy inherits its source vert's
  stashed index. Any carry-forward channel that survives the duplicate works;
  the requirement is that the final-ring vert can name its originating
  profile vert.
- After the final step, walk the final ring's `geom.out`. For each final
  vert, read the stashed identity to find the original profile vert it came
  from, and weld the final vert *onto* that original (the original survives).

The identity-carry is the load-bearing detail: a naive proximity merge
(weld-by-position) would also work geometrically for a clean sweep but would
mis-pair under a `dvec` screw (where the final ring is *not* coincident with
the original) and is therefore not how the operator establishes the
correspondence. Parity requires the identity-based pairing, not a positional
one.

### 5.4 The three-stage weld

The final stage processes the final ring's geometry in three passes, by
element kind, to fuse it onto the originals without leaving orphans or
duplicate faces. The passes work on a **local working set** — the final
extrude step's own output list — not on the slot spin will ultimately
return; that distinction is the crux of the leading-edge contract below
and in §5.5.

1. **Verts.** For each final-ring vert, splice it onto its identified original
   vert (vert-splice via `BM_vert_splice`: move every use of the final vert
   onto the original, then kill the final vert). After this pass the final
   ring shares the originals' verts. Remove the spliced verts from the working
   set.
2. **Edges.** For each remaining final-ring edge, find a coincident original
   edge (an edge between the same two — now-shared — endpoints). If one exists,
   splice the final edge onto it (edge-splice via `BM_edge_splice`: merge
   radial cycles, kill the duplicate edge) and drop it from the working set.
   Edges with no coincident partner stay.
3. **Faces.** For each remaining final-ring face, check whether an identical
   face (same corner ring) already exists; if so, kill the final face and drop
   it from the working set. The working set holds no wall faces
   ([`EXTRUDE.md`](EXTRUDE.md) §12). For a face profile this pass removes the
   final cap, which duplicates the original faces once the vert and edge
   splices land. Edge and vert profiles put no faces in the working set, so
   the pass does nothing for them.

After these three passes the doubled seam is gone: the final ring's verts and
edges have been fused onto the originals and, for a face profile, the final
cap removed, so the local working set has shrunk to (in the clean case) the empty
"nothing left to fuse" remainder. **That emptied working set is *not* what spin
returns.** It is a scratch list belonging to the final extrude sub-operator,
which the merge step mutates in place and then discards when that sub-operator
is torn down. The leading edge spin actually returns is determined separately —
see §5.5.

This three-stage weld is structurally the same merge engine
[`WELD_VERTS.md`](WELD_VERTS.md) and [`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md)
describe (vert-splice, then duplicate-edge/face culling) — spin differs only
in that it pairs by carried identity (§5.3) rather than by proximity.

### 5.5 What `geom_last.out` holds after a full-revolution merge

The returned leading-edge slot (§1) and the merge step's local working set
(§5.4) are two different lists, and conflating them is the easy mistake. Tracing
the slot bookkeeping makes the contract concrete.

Spin maintains its returned `geom_last.out` slot by **overwriting it at the end
of every *non-merge* step** with that step's freshly emitted ring (the loop in
§4.4 copies the extrude's output into `geom_last.out` after each ordinary step).
The final, merging step takes the *other* branch: it runs the weld on the
extrude's local output list and never copies anything back into `geom_last.out`.
So the returned slot is frozen at whatever the **previous** step wrote — the ring
emitted at step `steps − 1`, the **penultimate** extruded ring.

Concretely, for the headline edge profile (`V = 2`, `E = 1`) spun a full
revolution with `steps ≥ 3` and `use_merge = true`:

```
   geom_last.out after the operator returns
   ───────────────────────────────────────
   the penultimate ring (the ring emitted at step steps-1):
       2 verts  +  1 edge   =  3 elements
```

These three elements are genuine survivors: the weld at the last step only
touches the *last* ring (splicing it onto the originals) and the original seam
geometry — it never disturbs the penultimate ring, which remains a normal
interior ring of the now-closed tube. So `geom_last.out` names a real, intact
ring one step back from the seam, **not** the empty post-fuse remainder and
**not** (despite the matching count) the merged-onto seam originals.

The element *count* is the tell that distinguishes a faithful port from one that
returns the emptied working set: a merged headline sweep must report **3**
leading-edge elements (the penultimate ring's `V + E`), not `0`. More generally
the returned count after a full-revolution merge is one penultimate ring's
worth — `V` verts plus `E` edges plus `F` faces of the profile — exactly the
ring-sized output any ordinary (non-final) step would have produced, because
that is literally the list left in the slot from the step before the merge. The
surviving set is therefore profile-shaped and predictable, and is the thing an
A/B test compares (§6.2, §6.4).

The duplicate-mode and partial-sweep (no-merge) paths do not hit this branch:
their `geom_last.out` is overwritten on every step including the last (§4.4), so
it holds the genuine final ring/copy as §1 describes. Only the full-revolution
extrude-merge path leaves the slot pointing one ring back.

---

## 6. Element-count deltas

For a clean sweep (no merge, no `dvec` coincidences), the element counts
follow directly from the per-step primitive.

Let the profile have `V` verts, `E` edges, `F` faces, with `B` of the edges on
the profile's *open boundary* (the edges that get walls under extrude — for a
single face profile `B = F`'s perimeter; for an edge profile `B = E`; for a
vert profile `B = 0` and the isolated-vert wire path applies). Let `Bv`
be the number of *distinct verts* on that boundary. Each extrude step adds one
vertical edge per boundary *vert*, not per boundary edge
([`EXTRUDE.md`](EXTRUDE.md) §4.5), so the two counts differ when the boundary
is open: for an open chain of `B` boundary edges `Bv = B + 1`, while for a
closed boundary loop `Bv = B`.

### 6.1 Extrude mode, no merge

Each step duplicates the profile (adding `V`, `E`, `F` of new ring geometry)
and builds a wall band on the boundary (adding the vertical edges and wall
faces of [`EXTRUDE.md`](EXTRUDE.md) §4). For a face profile, every step after
the first also deletes the previous leading ring's faces, with that ring's
interior edges and verts (§4.2, the `use_keep_orig` row). Let `V_int` and
`E_int` be the profile's interior verts and edges (zero for a single face,
and for edge and vert profiles). Across `steps` steps:

- **+`steps · V − (steps − 1) · V_int`** verts (one new ring per step, less
  the interiors of the deleted rings),
- **+`steps · (E + Bv) − (steps − 1) · E_int`** edges (each step's
  duplicated edges plus the `Bv` per-boundary-vert vertical edges of the
  wall band, less the deleted interiors),
- **+`F + steps · B`** faces (the `B` wall quads of each band, plus the one
  ring of duplicated faces that survives: the final cap).

For edge and vert profiles `F`, `V_int` and `E_int` are zero and nothing is
deleted. For the headline single-edge quarter-pipe the boundary is the open
chain `a–b`, so `B = 1` but `Bv = 2`: each step adds two vertical edges (one
at `a`, one at `b`), and the `E + Bv` term reads `1 + 2 = 3`. For a closed
face-ring profile `Bv = B` and the vertical-edge term collapses back to
`E + B`.

These counts assume step 1 keeps the original profile. It does when the
profile has no surround face, or when `geom` names only the profile's faces
([`EXTRUDE.md`](EXTRUDE.md) §3.1). If step 1 deletes the original instead,
faces grow by `steps · B`, and the interior terms count `steps` deleted rings
rather than `steps − 1`. The final leading ring is the `steps`-th duplicate.

### 6.2 Extrude mode, 360° merge

With `use_merge`, `use_keep_orig` is set at every step, so nothing is
deleted, and with `skip_input_flip` nothing is flipped. For a face profile
the original faces and the `steps − 1` intermediate caps all stay, inside
the closed tube. The weld (§5.4) fuses the final ring's verts and edges onto
the original's, and its face pass removes the final cap, which then
duplicates the original faces. Relative to the §6.1 count (step 1 keeping the
original), a face profile therefore ends with about `(steps − 2) · F` more
faces: the `steps − 1` intermediate caps are kept, and the final cap is
removed. Its verts and edges differ the same way: the weld removes one ring,
and the kept intermediate rings keep their interiors. For edge and vert
profiles the merge removes one ring of verts and edges, closing the `steps`
bands into a seamless cycle with no doubled seam. The exact whole-mesh
counts are what §5.4's three passes produce and are the A/B comparison
target; no arm pins them for a face profile yet
(`parity#spin-face-profile-flags`). (The separately-returned `geom_last.out`
slot is *not* the weld remainder; after a full-revolution merge it holds the
penultimate ring — §5.5, §6.4.)

### 6.3 Duplicate mode

No walls, no merge. Each step clones the whole profile:

- **+`steps · V`** verts, **+`steps · E`** edges, **+`steps · F`** faces.

The output is `steps` disjoint copies plus the untouched original — `steps + 1`
angular positions of the profile in total.

### 6.4 The `geom_last.out` contract is the leading edge only

In all modes the returned slot is one ring's worth of geometry (§1), *not* the
whole swept surface. For a duplicate sweep, a partial sweep, and a no-merge full
sweep it is the **last** ring/copy emitted. For a full-revolution merge it is
the **penultimate** ring — the merge step welds the last ring away and never
re-writes the slot, so it stays at the ring the prior step left there (§5.5).
Either way the count is one profile-shaped ring (`V` verts + `E` edges + `F`
faces of the profile); it is never the empty post-fuse remainder. A test that
wants to compare the *whole* result compares the full canonical mesh, not the
returned slot — but the returned *count* still pins this leading-edge contract
and must read one ring's worth, not zero, after a merge.

### 6.5 Storage order of a vert profile

In extrude mode, a profile of verts alone follows the rules for isolated verts in a region
extrude ([`EXTRUDE.md`](EXTRUDE.md) §3.4, §3.5) at every step:

- The step copies the verts of the running ring in storage order, before it makes any wire.
  At step 1 the order in which the caller named them has no effect, and a vert named twice
  is copied once.
- Each copy, and then each wire, takes the newest-freed slot of its kind, and a new one when
  none is left. The order of the wires within one step is not fixed.
- A wire stores the vert of the running ring first and its copy second. It stores them the
  other way round if the running vert is the first end of its only edge and that edge has no
  face. The copy is then the first end of its own only edge, so the wires of all later steps
  are turned too.

If at least one step runs and there is no merge, `geom_last.out` lists the last ring in
storage order. For example, name the isolated verts `2, 0, 1` in a mesh with no free slots.
Each step stores the copies of `0`, `1` and `2` in that order, and the output is the last
three.

With a merge (§5.2), the output is the penultimate ring (§5.5), also in storage order. The
weld then replaces each copy of the final step by its original vert, in the wires too. With
`steps = 0` the output is `geom` as the caller gave it, repeats included.

---

## 7. Edge cases and A/B taxonomy

The following cases have well-defined behaviour and are the ones worth pinning
against BMesh. Equivalence is by isomorphism per
[`MESH_COMPARISON.md`](../MESH_COMPARISON.md), with vertex positions compared
to a small float tolerance (the per-step rotation matrices and the `dvec`
screw introduce trig that differs in arithmetic order across implementations)
and winding/incidence compared exactly.

- **Edge profile, partial sweep, no merge (`steps = 4`, `angle = π/2`,
  `use_duplicate = false`, `use_merge = false`).** The headline lathe: a
  straight edge in an axis-containing plane sweeps a quarter-pipe of four wall
  quads. Pins the extrude step loop, the per-step delta rotation (§4.1), and
  the after-first `use_normal_from_adjacent` winding (§4.2). The minimal sweep
  that exercises multi-step winding inheritance.

- **Edge profile, full revolution, merge on (`steps = 8`, `angle = 2π`,
  `use_merge = true`).** The closed tube. Pins the §5 merge: the final ring
  must fuse onto the original, the doubled seam must vanish, and the result is
  a clean eight-quad ring with no coincident verts/edges/faces. The
  load-bearing merge test. Also pins the §5.5 leading-edge contract: the
  returned `geom_last.out` must hold the **penultimate** ring (here `2` verts
  + `1` edge = `3` elements), not the empty post-fuse remainder — a port that
  returns the emptied weld working set reports `0` and fails this count.

- **Edge profile, full revolution, merge off.** The doubled-seam contrast
  (§5.1): same input as above but `use_merge = false`, so the final ring is a
  *distinct* coincident copy and no band joins it to the originals.
  Pins that the merge actually changed the topology — without this contrast a
  regression that silently dropped the merge would pass the merge-on test by
  producing the merged topology anyway only if the operator happened to dedupe.
  Land this paired with the merge-on test.

- **`steps = 2`, full revolution, merge requested.** The §5.2 gate contrast:
  `use_merge = true` but `steps = 2`, so the merge is *suppressed* and the
  sweep behaves as if merge were off. Pins the `steps >= 3` gate against a
  regression that merges regardless of step count.

- **Face profile, partial sweep, extrude mode.** A single quad swept a
  quarter turn into a solid band of quad rings with face caps at each end.
  Pins the face-region extrude path (walls all around the face perimeter) under
  the sweep, vs. the edge profile's single-ribbon path.

- **`use_normal_flip` on a multi-step sweep.** Same quarter-pipe as the
  headline but with `use_normal_flip = true`. Pins the §4.2 first-step-only
  flip: every wall's winding must be the consistent *reverse* of the un-flipped
  sweep — not an alternating flip (which a per-step re-application of the flag
  would produce). Pair with the `use_normal_flip = false` headline as the
  contrast.

- **Duplicate mode (`use_duplicate = true`).** A profile spun into `steps`
  disconnected rotated copies, no walls. Pins the §3.2 duplicate path and the
  *total*-angle (not delta) per-step rotation (§4.1). Contrast with the
  extrude-mode headline on the same profile to pin that the two modes produce
  different topology (connected band vs. disjoint fan).

- **Screw translation (`dvec != 0`).** An edge profile swept a full or partial
  turn with a `dvec`, tracing a helix / thread. Pins the §4.3 cumulative
  total-angle `dvec` advance — the running translation vector is rotated in
  place by each step's *total*-angle matrix and accumulates across steps. Two
  sub-cases are needed:
  - **Axial `dvec`** (parallel to the axis, e.g. `[0, 0, h]` about `+z`): the
    clean uniform helix. Necessary but *not sufficient* — an axial `dvec` is
    fixed by every rotation, so the cumulative advance, the non-cumulative
    `R_total * dvec`, and even the wrong `R_delta * dvec` shortcut all collapse
    to the same constant rise (§4.3). An axial pin therefore passes a port that
    implements *any* of those formulas and cannot distinguish them.
  - **Non-axial `dvec`** (an in-plane component, e.g. `[0.3, 0, 0.5]` about
    `+z`): the *distinguishing* pin. Here the running vector genuinely rotates,
    so the cumulative total-angle product traces a different curve from either
    shortcut. This is the case that catches a port using the delta matrix, a
    fresh (non-accumulated) `dvec`, or an un-rotated `dvec` — all of which agree
    with the oracle on the axial case but diverge here. Land this paired with
    the axial pin.

  The screw case also disables the position-based merge shortcut (§5.3): the
  final ring is *not* coincident with the original, so a positional weld would
  mis-pair; pinning a `dvec + use_merge` full revolution catches an
  identity-vs-position merge bug.

- **`steps = 0`.** Degenerate sweep with no steps. The per-step loop never
  runs, so the mesh is left **exactly untouched** — no new geometry, the
  profile unchanged. The returned `geom_last.out` is *not* empty, however: the
  slot is seeded with a verbatim copy of the input `geom` **before** the loop
  (§4.4 seeds `geom_last` with `p.geom.clone()`), and with zero steps nothing
  ever overwrites that seed. So `geom_last.out` passes the **input profile
  set straight back** — for a single-edge profile handed in as one `geom`
  element the returned count is `1` (that input edge); for a face profile it
  is the input face; and so on. The count is therefore the size of the input
  `geom` *buffer as supplied*, not a swept ring and not zero. Worth a small
  pin so the zero-step short-circuit returns the seeded pass-through rather
  than clearing or re-deriving the slot.

- **`angle = 0`, `steps > 0`.** Degenerate-angle sweep. Every step's rotation
  is by `angle / steps = 0` — a well-defined identity rotation, so the
  arithmetic must not trip on a divide-by-`steps` (guarded because
  `steps > 0`) or a normalise-zero. An extrude sweep still runs the full
  loop: it emits `steps` rings, but each is rotated by the zero delta and so
  lands **coincident** with the profile and with every other ring. The result
  is a connected extrude band folded flat onto the profile — `steps`
  position-coincident rings joined by zero-length wall edges and zero-area
  wall quads. A duplicate sweep likewise makes `steps` coincident copies of
  the profile. Because the rings *are* still genuine rings, `geom_last.out`
  holds the last (coincident) ring and its count is one profile-shaped ring's
  `V + E + F` — for the headline edge profile that is `2 + 1 + 0 = 3`, the
  same leading-edge count any ordinary step would report (the rings being
  coincident does not shrink the slot). Pin the coincident-vert topology via
  a canonical form that disambiguates stacked same-position verts by
  incidence (the connectivity-colour tie-break of
  [`MESH_COMPARISON.md`](../MESH_COMPARISON.md)), since position alone cannot
  separate the stacked rings.

- **Negative `angle`.** Sweeps the other way around the axis. Pins that the
  winding stays consistent (the surface is the mirror sweep, not an
  inside-out one) — the sign flows through the per-step matrices (§4.1),
  **not** through the winding flags. A `-θ` sweep is the `+θ` sweep reflected
  across the axis: same element counts, same one-ring `geom_last.out`, the
  band traced on the opposite side with the *same* consistent facing. An A/B
  pin should capture per-face normals (the normals-aware canonical form) so
  the "consistent, not inside-out" half of the contract is observable, not
  just the topology.

- **Axis not through the profile's plane / oblique axis.** The profile need
  not lie in a plane containing the axis; an oblique sweep traces a more
  complex surface of revolution (e.g. a cone frustum band when the profile
  edge is parallel-offset from the axis). Pins that `cent`/`axis` are honoured
  as a general line, not assumed to lie in the profile.

- **Empty `geom`.** No profile to sweep. The operator does nothing: the mesh
  is left intact and `geom_last.out` is empty (count `0`). This falls out of
  the same seed-then-pass-through path as `steps = 0` — the slot is seeded
  with a copy of the (empty) input `geom`, and whether or not the loop runs,
  there is no profile geometry to extrude or duplicate, so nothing is emitted
  and the seeded-empty slot is returned unchanged. Pin that an empty selection
  short-circuits cleanly (no spurious geometry, no panic on an empty step
  loop) on a *non-empty* mesh, so the no-op leaving the rest of the mesh
  untouched is also observable.

---

## 8. Equivalence and testing

Two spin implementations are compatible if, for every parameter tuple and
profile, the post-spin meshes are **isomorphic per
[`MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- vertex positions to within a small float tolerance (the per-step rotation
  trig and the `dvec` screw differ in arithmetic order across implementations;
  the §4.1 cumulative-angle choice keeps this within tolerance, but exact
  bit-equality is not part of the contract);
- the internal ordering of the swept rings and bands (incidence and winding
  are observable; the order in which the operator created the elements is not
  part of this comparison — canonicalise per [`MESH_COMPARISON.md`](../MESH_COMPARISON.md));
- the exact contents of `geom_last.out`'s *ordering* (the set of surviving
  leading-edge elements is part of the contract — and after a full-revolution
  merge that set is the penultimate ring, §5.5, not the weld remainder).

A comparison of the meshes as stored can also check what §6.5 gives for a vert profile: the
slots of the copies, the stored ends of the wires and the order of `geom_last.out`.

What *is* part of the contract and must match exactly: the topology (incidence)
of the whole swept surface, the consistent winding across all bands (§4.2),
whether the 360° seam was merged or doubled (§5), and the `steps >= 3` merge
gate (§5.2). Because spin owns no surgery of its own, a faithful A/B oracle is
BMesh's `spin` BMOP run end-to-end — the composite behaviour (the exact flag
threading of §4.2, the identity-based merge of §5.3) is what must be
reproduced, and reproducing it by re-composing extrude/rotate on the test side
risks diverging from BMesh's precise composition. Pin against the whole-operator
oracle.

Strong A/B cases mirror the §7 taxonomy: the partial-sweep quarter-pipe (extrude
step loop + winding inheritance), the full-revolution merge (and its merge-off
and `steps = 2`-gate contrasts), the face-profile band, the `use_normal_flip`
multi-step pin (with its un-flipped contrast), the duplicate-mode fan (with the
extrude-mode contrast), and the `dvec` screw (with its identity-merge pin).

---

## 9. Complexity

Spin is linear in `steps` times the per-step primitive cost:

- Each extrude step is O(profile size + boundary size) — the region-extrude
  cost of [`EXTRUDE.md`](EXTRUDE.md) §13 — plus an O(ring size) rotate and an
  optional O(ring size) translate.
- Each duplicate step is O(profile size) — the duplicate cost of
  [`DUPLICATE.md`](DUPLICATE.md) — plus an O(profile size) rotate.
- The 360° merge is O(final ring size) for the vert splices plus, for the
  edge/face dedupe passes, the cost of the coincidence searches (a per-edge
  and per-face coincident-partner search, each a small disk-cycle walk — see
  [`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md) for the same primitives).

Total: O(steps · (profile + boundary)) for the sweep, plus the merge. The
operator allocates one running ring buffer (reused per step) and, for the
merge, the original-vert identity table (§5.3).

---

## 10. Inverse

Spin has no single-operator inverse. A clean full-revolution merged sweep can
be approximately undone by selecting the swept band and dissolving it back to
the profile ([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md) /
[`DISSOLVE_FACES.md`](DISSOLVE_FACES.md)), but the operator records no inverse
map and the merge (§5) is not losslessly reversible (the doubled seam it
removed cannot be reconstructed). Spin is a constructive operator in the
[`EXTRUDE.md`](EXTRUDE.md) / [`DUPLICATE.md`](DUPLICATE.md) family, not a
reversible Euler-operator composition.
