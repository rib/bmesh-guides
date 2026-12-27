# 5.2 Customdata on the new geometry

**Per-face** customdata is the one axis *not* covered here: it has its own
subsection, **§6.6**, because it is entangled with the `material` parameter. The
short version, since it is easy to miss from this section: every new bevel face
inherits an adjacent original face's **whole per-face block** — material slot
*and* every other per-face layer — and `material >= 0` overwrites only the slot
field of that block afterwards (§6.6). One fill — the §8.3 cutoff — is the
exception, and mints its faces with no donor at all (§6.6.1.3).

**Per-edge** customdata is likewise covered elsewhere: each surviving
(re-pointed) original edge keeps its own per-edge layers unchanged, and each
freshly-minted chamfer / fill edge **inherits** the per-edge customdata of an
original incident edge of `v` by the rule in **§6.5** (a chamfer edge minted in a
rebuilt face inherits from that face's **winding-outgoing** original edge at
`v`). Nothing per-edge is defaulted or blended — the per-edge axis is a *copy*
axis.

What this subsection specifies is the **per-vertex** axis: the customdata block
of every vertex the operator mints. It is **neither defaulted nor copied** — it
is *interpolated*, and the interpolation is the same machinery that carries the
per-loop layers across the chamfer.

> **Retraction.** Earlier revisions of this section stated that the new ring
> verts take **default-initialised** per-vertex customdata ("the placement is
> geometric only"). That is wrong, and an implementation written to it diverges
> from the operator on the very first fixture that decorates its verts. The rule
> is §5.2.1 below. The same retraction applies to the per-loop half: the loops
> of the new and rebuilt faces are not defaulted either, and they are blended
> with **the same weights** as the verts (§5.2.5).

## 5.2.1 The per-vertex rule: mint from the corner, then blend from a donor face

Every vertex the bevel mints — ring vert, profile vert, patch-interior vert,
apex — gets its per-vertex block in **two** steps.

**Step 1 — mint from the beveled corner, then clear the tag.** At creation, the
new vertex's whole per-vertex block is a **copy of the beveled vertex `v`'s
block**. Every per-vertex layer, verbatim. This is the *baseline*, and it is
**not** the layer defaults — which matters, because it is what survives wherever
step 2 does not run (§5.2.4).

**And the mint carries `v`'s header flags too — so the operator must immediately
clear the new vertex's tag.** The create-from-example facility copies *all* header
flags except the selection bit ([`../BMESH.md`](../../BMESH.md) §13), the tag bit
among them. The operator marks every vertex it is beveling with the **tag** and
ends its run by killing exactly the tagged vertices (fact (c) step 5 below) — so a
new vertex minted from `v` arrives **already tagged** and would be destroyed by
that sweep along with `v` itself. The operator therefore disables the tag on each
vertex it creates, at the point of creation. This is not hygiene; it is what makes
the deferred-kill schedule of fact (c) safe at all. An implementation whose
`Vertex` has no tag bit, or whose example-copy does not carry flags, has nothing to
do here — but must then be sure its own "which verts do I kill at the end" set is
built the same way.

> **This is an override of the lifecycle default, and the override is a kernel
> capability, not a bevel-local fixup.** [`../BMESH.md`](../../BMESH.md) §13 states
> as a lifecycle invariant that element creation *default-initialises* the
> attribute block (§9). That statement is the **no-example** case. The creation
> primitives also accept an optional **example element of the same domain**, and
> when one is supplied the new element's block is a **copy of the example's**
> instead of the defaults — the same "create from example" facility a
> face-construction primitive uses for its template face
> ([`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §10). Bevel does
> not mint-then-patch: it passes `v` as the example on **every** vertex it
> creates, so the copy *is* the initialisation. An implementation whose vertex
> constructor cannot take an example has to add that capability, not bolt a
> post-mint copy onto bevel. One layer is exempt from the example copy at the
> kernel level: the **shape-key origin-index** layer is reset to "no original"
> rather than copied ([`../BMESH.md`](../../BMESH.md) §10.3), because the new vertex
> has no counterpart in the base mesh. And the copy reaches **past** the attribute
> block: it also carries the example's **cached normal** and **all its header flags
> except the selection bit** — the new vertex comes out *unselected* but otherwise
> flagged exactly as `v` was, tag included. That is the whole reason for the
> tag-clear above, and it is the same carry §6.7.1 relies on when a new edge minted
> from an original inherits its seam and smooth bits.

**Step 2 — blend from a donor face, once per new-face corner.** Every face the
operator builds — *including the re-stitched originals*, §6.6 — runs, for each of
its corners, a **donor-face interpolation** that overwrites both the corner's
per-loop block and its **vertex's** per-vertex block.

Three facts frame that call, and each is an independent way to get it wrong. They
are stated here normatively, before the pseudocode, because the pseudocode is only
correct if all three hold.

**(a) The donor's geometry *and* attributes are the PRE-BEVEL polygon.** The
weights are taken over the donor face's corner *positions* and applied to the
donor face's per-corner *blocks* — and both must be read from the face **as it
stood before the bevel touched it**, including the beveled corner `v` itself, at
`v`'s original position, with `v`'s original block. This is a real constraint and
not a technicality, because §6.1's re-stitch replaces `v` by the ring-vert pair:
an implementation that rewrites a surviving face **in place** and *then* blends
its corners finds a donor polygon whose corners are the new verts themselves. The
sample point is then *at* a donor corner, the weight vector collapses to `1` there
([`../BMESH.md`](../../BMESH.md) §10.1.3's boundary short-circuits), and every new
vertex comes out holding **`cd(v)`'s values** — precisely the wrong answer §9's
fixture design exists to catch, arrived at through machinery that looks correct.

The operator avoids this by **construction, not by snapshotting**: it *builds a
new face* from the new corner list and leaves the original face alive as the
donor, killing the originals only after **every** new and rebuilt face has been
constructed (fact (c)). Either shape works — build-new-then-kill, or snapshot the
pre-bevel corner positions and blocks up front, as
[`INSET.md`](../INSET.md) §4.5 does — but a rebuild-in-place that blends against the
rebuilt face is wrong.

**(b) The donor is chosen PER CORNER, not per face.** The shared face-construction
step takes a **donor list**, one entry per corner of the face being built, plus an
optional **weight-snap edge** per corner. The *per-face* block copy of §6.6 stage 1 takes
a **single** face — the list's first entry, or the seam-branch override face — but
the per-corner blend of step 2 uses **that corner's own entry**. Collapsing the
list to its first entry (or to the §6.6.1 per-face representative) is the second
way to arrive at `cd(v)` for free: a cap corner whose sample point is *not* on the
face named by some *other* corner's donor projects, in that donor's plane,
essentially back onto `v`. §5.2.1.1 gives the lists.

**(c) Face-construction order is load-bearing, and the re-stitched originals are
built LAST.** Step 2 runs once per incident new-face corner and **the last write
wins** (below), so the order in which faces are constructed is part of the value
rule. The order is:

```
   0. analyse each TAGGED vertex; UNTAG the ones that fail the §2.1
      eligibility test (they are not beveled and must survive)
   1. the per-corner vmesh fills          (the cap at segments = 1; the §8 grids,
                                           cutoff and miter fills at segments ≥ 2)
   2. the edge-bevel strip / junction polygons     (affect = EDGES, §7)
   3. the re-stitched original faces               (§6) — LAST
   4. kill the original faces (the batch collected while rebuilding)
   5. kill every TAGGED vertex — v and its fellow beveled corners
```

Steps 4 and 5 are what make (a) work: every donor read in steps 1–3 sees pre-bevel
geometry. And step 3 being last is what makes §5.2.4's classification of the new
verts *by their last writer* well-defined: any new vertex that is a corner of a
re-stitched original takes **that** face's blend as its final value, whatever the
fills wrote earlier.

**Step 5 is a sweep over the *tagged* verts — so exactly two invariants make its
victim set correct**, and an implementation that has either one but not the other
loses geometry:

1. **Every minted vertex is untagged at creation** (step 1 above). Otherwise the
   ring verts — minted from the tagged `v` as their example, and therefore born
   tagged — are swept away with `v`.
2. **Every *rejected* vertex is untagged at step 0** (§2.1). Otherwise a selected
   vertex the operator declined to bevel — an isolated vert, a single-edge vert,
   a selected vert with no beveled edge — is swept away *even though nothing was
   done to it*.

With both in place, "tagged" at step 5 means precisely "was actually beveled, and
has a bevel record". That is a checkable assertion, and worth asserting: the
sweep can require a bevel record for every vertex it frees.

With those three settled, the call itself:

```rust
/// Runs once per corner of every face the bevel mints OR rebuilds, in the
/// construction order of fact (c). `donor` is that corner's entry in the
/// face's donor list (fact (b)); `donor` is read pre-bevel (fact (a)).
fn blend_corner_from_donor(corner: Loop, donor: Face, snap_to: Option<Edge>) {
    // The weights are read off the corner vertex's FINAL position — not off
    // any offset parameter. Optionally the position is first snapped onto a
    // named original edge, for the purpose of computing weights only: the
    // vertex's actual position is unchanged by this.
    let sample = match snap_to {
        Some(e) => closest_point_on_segment(corner.vert.position, e),
        None    => corner.vert.position,
    };

    // ONE weight vector, from the shared polygon-interior resample primitive
    // (BMESH.md §10.1): projection in the frame of the donor's stored normal (§10.1.1),
    // mean-value coordinates over the projected corners (§10.1.2), with the
    // on-edge / on-corner short-circuits (§10.1.3). Nothing bevel-specific.
    let w = resample_weights_in_face(donor, sample);          // BMESH.md §10.1

    corner.loop_block = blend(donor.corner_loop_blocks(), w); // the per-loop half
    corner.vert.block = blend(donor.corner_vert_blocks(), w); // the per-vertex half
}
```

**The weight primitive is not bevel's, and must not be re-derived here.**
`resample_weights_in_face` is the *pinned* shared routine of
[`../BMESH.md`](../../BMESH.md) §10.1 — the same one inset's `use_interpolate` rebake
and poke's centre vertex use. Three of its details decide the
values and are specified there, not here: the projection is along the
donor's **stored normal** or, where that is zero, along an axis built from a tangent
of the donor (§10.1.1); the weights are
**mean-value coordinates** (§10.1.2), which a triangle-fan barycentric or bilinear
scheme will not reproduce on any donor with more than three corners; and the
boundary cases are handled by explicit **short-circuits** (§10.1.3), which is what
makes properties (2) and (3) below *exact* rather than merely near-exact.

Both halves — per-loop and per-vertex — take the **same donor and the same weight
vector**; it is solved once per corner and reused ([`../BMESH.md`](../../BMESH.md)
§10.1.4).

Three properties do all the work:

1. **The weight is positional, not parametric.** It is derived from the vertex's
   **final** position, so it automatically tracks *everything* that moved that
   vertex: `offset_type` (§4.3), `clamp_overlap` (§4.4), the per-element bevel
   weights (§8.7), a non-uniform per-edge offset, `loop_slide` (§8.8), the
   width-reconciliation second pass (§7.6.4). There is **no separate slide
   fraction** to plumb into the customdata path — read the position back and
   solve for the weights.

2. **On a donor edge, the blend collapses to two donors.** Mean-value coordinates
   have *linear precision on the boundary*, and the shared routine makes that
   exact with an explicit on-edge short-circuit
   ([`../BMESH.md`](../../BMESH.md) §10.1.3): if the sample point lies on an edge
   `(a, b)` of the donor polygon, the weights are supported on `a` and `b` alone
   (every other corner gets weight `0`) and reduce to the linear parameter
   `t = |p − a| / |b − a|`. This is what makes the ring verts well-defined and
   donor-independent (§5.2.2).

3. **Idempotence on original corners.** On a donor whose outline does not touch
   itself, a corner sampled at its own position takes weight `1` from an exact
   short-circuit. A surviving original vertex re-blended from such a face takes
   nothing from the other corners. On any other donor, such as one with no area, an
   edge or corner tested earlier can decide instead, and the vertex can take other
   corners' values
   ([`../BMESH.md`](../../BMESH.md) §10.1.3). At weight 1 the float layers come back
   unchanged, although the rebuilt faces (§6) run the blend on **all** their corners.
   A 32-bit integer above `2^24` and a deform-weight row can still change, because a
   blend at weight 1 is not a copy ([`../BMESH.md`](../../BMESH.md) §10.1.4). An
   implementation that skips the short-circuit and lets the smooth formula run
   passes every ring-vert assertion and silently *drifts* every untouched vertex
   of every rebuilt face; §9 pins this separately for that reason.

**Step 2 runs once per incident new-face corner, and the last write wins.** A
vertex touched by `k` faces is written `k` times, in the order of fact (c). This is
benign for every vertex the foundational case produces (§5.2.2 shows all writers
agree), and is a genuine order-dependence for the patch-interior verts of the
multi-segment fills (§5.2.4).

### 5.2.1.1 The per-corner donor list

Fact (b) said the shared face-construction step takes a donor *list*. This
subsection says what is in it. The **per-face** block copy (§6.6 stage 1) and the
**per-corner** blend read the same data structure differently, and the difference
is exactly where an implementation slips back to `cd(v)`:

| | reads | at the cap |
|---|---|---|
| Per-face inherit (§6.6 stage 1) | one face | the **first** list entry, or the override face |
| Per-corner blend (§5.2.1 step 2) | one face **per corner** | **corner `i`'s own** list entry |

For each new-face kind:

- **The vertex cap (§5.1) and the odd-`segments` centre n-gon (§8.5).** These span
  the whole boundvert ring, and their donor list has **two branches**.

  **The branch is chosen once, for the whole fill, by a property of the BEVELED
  VERTEX — not corner by corner.** Say the beveled vertex `v` is *seam-carrying*
  when

  - **any** leg incident to `v` is an interpolation seam by the §6.6.1.4 predicate
    (a boundary / fan-break test and a loop-attribute-contiguity test — *not* the
    `mark_seam` flag); **or**
  - the fill is the odd-`segments` vertex-bevel case and the extra **vertex-level**
    contiguity check of §6.6.1.4 fires (the loops around `v` disagree on an
    **blendable** layer (§6.6.1.4.0(a)) even though no single leg does).

  This is a single boolean on `v`, computed before any face is built, and it is
  **all-or-nothing for the entire ring-spanning fill**: if `v` is seam-carrying,
  *every* corner of the cap takes the override face and the weight-snap treatment;
  if it is not, *every* corner takes the positional per-boundvert donor. There is
  no mixed list. This matters at exactly the fixtures the naive per-corner reading
  gets wrong — an interior corner of a **boundary grid**, say, where some legs are
  boundary legs (hence seams by condition (1)) and some are not: the whole fill
  goes down the override branch, not just the corners nearest the boundary.

  - **`v` not seam-carrying** — the list is **per-boundvert**: corner `i`'s donor is
    **boundvert `i`'s own representative face** (§6.6.1's
    `representative_face_of_boundvert`), and no weight-snap edge is supplied. The
    per-face inherit then takes the list's *first* entry, which is the
    ring-anchored donor §6.6.1.1 describes. **The two rules agree only at the
    first corner**, and §6.6.1.1's face is the wrong donor for every other corner.
    This is the premise §5.2.2's "every writer agrees" conclusion rests on: a ring
    vert `r_i` lies on original edge `e_i`, and boundvert `i`'s representative is a
    face *incident to `e_i`* — so the sample point is on that donor's boundary and
    property (2) fires. Give corner `i` some *other* boundvert's representative
    and the sample point is generally interior to it, and the collapse is lost.
  - **`v` seam-carrying** — the positional per-corner list is **replaced** by a
    single **override donor face**, used for *every* corner: the §6.6.1.4 tie-break
    winner. Alongside it each corner gets an optional **weight-snap edge**, and
    that part *is* per-corner. Its selection is spelled out in §5.2.1.1.1 below,
    because three details of it are load-bearing and none of them is guessable.
    The snap is *only* a weight device — it moves the sample point, never the
    vertex — and its effect is exactly property (2): it forces the corner onto one
    of the override face's two boundary edges at `v`, so its blend collapses to the
    edge-linear form on that edge. This is what keeps a seamed corner's values on
    the seam's own side of the discontinuity instead of averaging across it.

  So **`snap_to` is not a §8-fill-only device.** It is live in the foundational
  single-segment cap the moment `v` is seam-carrying — and by §6.6.1.4's condition
  (1) *every mesh-boundary corner is seam-carrying*, on any mesh, textured or not.
  §5.2.5 scopes out only the §8 *fills'* donor/snap selection, not this.

  ###### 5.2.1.1.1 Selecting the weight-snap edge on the override branch

  The override face — call it `F` — contains `v`, so exactly **two** of `F`'s edges
  are incident to `v`. Every corner of the ring-spanning fill either snaps to one of
  those two, or snaps to nothing.

  **(i) The two edges are ordered, and the order decides ties.** Walk `F`'s edges in
  its **loop (winding) order** and collect the two that touch `v`; call them `e₁`
  and `e₂` in that order of discovery. For a corner at position `p`, compare
  `dist²(p, e₁)` and `dist²(p, e₂)` — squared distance to the *segment*, not to the
  infinite line — and take `e₁` **only if it is strictly nearer**. Ties go to `e₂`.
  This is not a decorative detail: **the equidistant case is reachable on the
  plainest fixture there is.** At a cube corner, the boundvert on the leg
  perpendicular to `F` is equidistant from `e₁` and `e₂`, and an implementation
  that breaks the tie the other way (or that iterates `F`'s edges in some other
  order) picks the other edge and gets a different value. Fix the winding-order
  enumeration and fix "strictly nearer, else the second". The area test that filters
  candidates for `F` takes `e₁` on a tie instead
  ([`06-06-material.md`](06-06-material.md) §6.6.1.4).

  **(ii) "Projects inside `F`" is a crossing-parity test, and it is *not* a strict
  interior test.** Before the distance comparison, the fill first collects the
  boundverts whose position lies **inside `F`** and gives *those* no weight-snap edge at
  all. The membership test is the standard point-in-polygon **ray-crossing parity**
  test applied to `F` flattened in the frame of its stored normal
  ([`../BMESH.md`](../../BMESH.md) §10.1.1). The weight solve uses the same frame
  unless that normal is zero: this test then uses the zero-normal frame, and the
  weight solve the tangent frame. A point that projects exactly **onto** the
  projected polygon's boundary is therefore decided by the parity arithmetic, and can
  come out either way; the test is not "strictly interior" and it is not
  tolerance-guarded. This is reachable, not theoretical: a ring vert on one of `F`'s own two edges at `v` projects *onto* that
  edge, and a ring vert on a leg perpendicular to `F` projects onto `v` itself.
  Reproduce the parity test, do not substitute a "strictly inside with epsilon"
  predicate — they disagree on precisely the boundverts a cube corner produces.

  **(iii) The "at most three internal boundverts" is an ENUMERATION CAP, not a
  geometric fact.** The collection walks the ring in boundvert order and **stops
  after the third** internal boundvert it finds. A fourth internal boundvert — which
  a high-valence corner with miter splits can genuinely produce — is *not* recorded
  as internal, and therefore **is** given a weight-snap edge by (i). An implementation that
  collects *all* internal boundverts and skips snapping for each of them diverges on
  exactly those corners. The cap is three, in ring order, full stop.

  ```rust
  /// The donor list + weight-snap list for one ring-spanning fill at `v`.
  fn ring_fill_donors(v: Vertex, ring: &[BoundVert]) -> (Vec<Face>, Vec<Option<Edge>>) {
      if !is_seam_carrying(v) {                     // one boolean for the whole fill
          let donors = ring.iter().map(representative_face_of_boundvert).collect();
          return (donors, vec![None; ring.len()]);
      }

      let f = seam_tiebreak_override_face(v);       // §6.6.1.4
      let (e1, e2) = f.edges_in_winding_order()     // (i): order is the face's winding
                      .filter(|e| e.touches(v))
                      .take(2);

      // (ii) + (iii): parity test in the frame of the stored normal, first three only.
      let mut internal = Vec::new();
      for b in ring {
          if point_in_polygon_parity(f.projected_along_stored_normal(), b.position) {
              internal.push(b.id());
              if internal.len() == 3 { break; }     // hard cap, in ring order
          }
      }

      let snaps = ring.iter().map(|b| {
          if internal.contains(&b.id()) {
              None
          } else if dist_sq_to_segment(b.position, e1) < dist_sq_to_segment(b.position, e2) {
              Some(e1)                              // strictly nearer
          } else {
              Some(e2)                              // (i): ties go to the SECOND edge
          }
      }).collect();

      (vec![f; ring.len()], snaps)                  // one donor face, every corner
  }
  ```

  **Scope of the pseudocode.** At `segments = 1` the ring-spanning fill's corners
  *are* the boundverts, and the above is complete. At odd `segments ≥ 3` the
  vertex-bevel cap is a grid closed by a central `s`-gon (§8.5.5.4), and that
  central face reuses **this exact rule** — the branch choice, the override face,
  and the point-in-polygon / nearest-incident-edge snap — applied to the innermost
  grid verts `(i, h, h)` instead of the boundverts. It is *not* a distinct
  profile-run-index selection (an earlier reading supposed one; source verification
  refutes it). §5.2.4.3 distils that central-face case in full, including its
  invariance split; the branch choice, the override face, and the boundverts' own
  snap edges are exactly as specified here at every `segments`.

- **Re-stitched original faces (§6).** Every corner's donor is **the face itself,
  pre-bevel**; no weight-snap edges. See the §6.6 carve-out.

- **Edge-bevel strip quads, junction and terminal fills (§7), per-sector [V-ADJ]
  grid faces and the miter rings (§8).** The donor list follows the same per-face
  rules §6.6.1 / §6.6.2 give for the *per-face* representative of those faces,
  entry by entry; where §8 leaves a fill's donor stubbed, it is stubbed for this
  axis too (§5.2.5).

## 5.2.2 The closed form for a single-segment ring vert

Combine §5.2.1's properties (1) and (2) with the §4 placement. A ring vert `r_i`
of the single-segment vertex bevel lies **exactly on** the original edge
`e_i = (v, far_i)` — that is the whole content of §4's slide. Every face that
writes `r_i` writes it through a donor **incident to `e_i`**: a rebuilt original
face at that corner is incident to `e_i` by construction, and the cap's donor for
that corner is boundvert `i`'s own representative, which is one of `e_i`'s two
flanking faces (§5.2.1.1 — this is the premise, and it fails the moment the donor
list is collapsed to one face). So in **every** donor polygon that writes `r_i`,
the sample point lies on the donor's boundary edge `e_i`. Property (2) then
collapses the blend to that edge's two endpoints, giving a rule with no free
choices left:

```
    cd(r_i) = (1 − t_i) · cd(v)  +  t_i · cd(far_i)

    where  t_i = |r_i − v| / |far_i − v|        (the *realised* slide fraction,
                                                 read back from the position)
```

```
            far_i                        far_i
              o                            o
              |                            |
              |                            |
              |            bevel           |
              |            ────►           |
              |                            x  r_i   ──►  cd(r_i) = (1−t)·cd(v) + t·cd(far_i)
              |                            ┆             with t = |r_i − v| / |far_i − v|
              o v                          ┆ (v killed; the segment r_i…v is gone,
                                           ·  and so is every face corner at v)
```

(The `t` in the drawing is small — `r_i` sits near `v`, not near the middle — to
match the worked numbers below, where `t = 0.125`. The dotted stub below `r_i` is a
reminder that nothing survives between `r_i` and where `v` used to be: the original
edge `e_i` is *re-pointed* to `r_i`, and `v` itself is freed.)

Worked, on the standard cube (edge length `2`, corner `v` with far endpoints
`a`, `b`, `c`), at `offset = 0.25` under `offset_type = OFFSET` ⇒ `t = 0.125` on
each of the three edges:

```
    cd(r_a) = 0.875 · cd(v) + 0.125 · cd(a)
    cd(r_b) = 0.875 · cd(v) + 0.125 · cd(b)
    cd(r_c) = 0.875 · cd(v) + 0.125 · cd(c)
```

Note what `t_i` is **not**: it is not `offset` and it is not a single number
shared by the corner's three ring verts. It is per-edge, because it is
`|r_i − v| / |far_i − v|` — on a corner whose three incident edges have different
lengths, one `offset` produces three *different* `t_i`. And on a *clamped* bevel
(§4.4) `t_i` is the fraction the clamp actually realised, not the one the
parameter asked for: bevelling two adjacent corners of the cube at `offset = 1.5`
with `clamp_overlap` reduces the realised slide to `1.0`, and the ring verts'
blends come out at `t = 0.5`, not at `t = 0.75`. An implementation that carries
the *requested* offset into the customdata path is wrong in exactly the cases the
clamp exists for.

**All per-vertex layers, one block.** The blend is a whole-block operation, layer
by layer: every per-vertex layer whose type defines an interpolation is blended
with these weights, **each by its own type's policy** — and those policies are not
all "weighted sum". The taxonomy is the shared one of
[`../BMESH.md`](../../BMESH.md) §10.1.4, not a bevel-local rule; the three cases that
bite here, on the cube above:

- A **float** layer takes the weighted sum: `0.875 · v + 0.125 · far_a`.
- A **32-bit integer property** layer accumulates the same weighted sum in
  floating point and then **rounds half away from zero** (`0.5 → 1`, `−0.5 → −1`;
  *not* round-half-to-even, and *not* truncation) — so `v = 100`, `far_a = 104`
  gives `r_a = round(100.5) = 101`, while `far_b = 101` gives
  `r_b = round(100.125) = 100`. It is **not** a copy/nearest layer. (The narrower
  integer types — the 8-bit integer property layer, the integer 2-D vector types —
  define *no* interpolation and fall in the last case below.)
- A **boolean** layer is a **disjunction**, not a numeric blend: the result is
  `true` if *any* source corner with strictly positive weight is `true`. So `v =
  true`, `far_a = false` at weights `(0.875, 0.125)` gives `r_a = true` — and so
  does `v = false`, `far_a = true`, where a "blend then round" reading would
  give `round(0.125) = 0 → false`. Any donor corner that contributes at all
  contributes its `true`.

A layer whose type defines *no* interpolation is left **untouched** by the blend —
not copied from a "dominant" donor corner, not defaulted — which, because step 1
minted the vertex from `v`, means it keeps **`v`'s value**.

## 5.2.3 The edge-bevel case: the owning edge is the *leg*, not the beveled edge

For `affect = EDGES` (§7) the same rule applies unchanged, but "the owning edge"
must be read carefully. The strip verts at a beveled edge's endpoint `v` are slid
**off** the beveled edge `E`: each lies on one of `v`'s *other* incident edges —
the legs flanking `E` in each of `E`'s two adjacent faces (§7.3). So the donor
pair for a strip vert is `(v, far end of the leg it sits on)`; `E`'s own far
endpoint appears in **no** strip vert's blend at that end. Concretely, bevelling
one cube edge `E = (v, w)`: the two strip verts at `v` blend `cd(v)` with the far
ends of `v`'s two *non-`E`* edges, and the two at `w` blend `cd(w)` with the far
ends of `w`'s two non-`E` edges. Get this backwards and every value is wrong even
though the topology and positions are perfect.

Where a boundvert does **not** lie on any original edge — the junction meet-point
of §7.6.2, a `loop_slide` off-leg placement (§8.8.3), a miter split (§8.9) — no
two-donor collapse is available and the general §5.2.1 rule stands: the
mean-value blend over the donor face's corners at the projected position.

## 5.2.4 Multi-segment: profile verts, patch interior, and the template-less case

At `segments ≥ 2` (§8) the same two steps run over the whole vertex mesh, and the
verts split into three classes by *who writes them last*:

- **Boundverts** (`(i, 0, 0)` in §8.5's indexing) — the ring verts. Exactly
  §5.2.2: they are on an original edge, every writer agrees, the closed form
  holds at every `segments`.
- **Profile verts on the patch boundary** (`(i, 0, k)`, `0 < k < segments`) —
  these lie on the profile arc, *inside* an original face but not on any original
  edge. They are corners of the **rebuilt original faces** (§6 walks the whole
  corner run), and the rebuilt faces are built **last** (§5.2.1 fact (c)), with
  **that original face, pre-bevel, as the donor for every one of its corners**
  (§5.2.1.1). So their final value is the mean-value blend of that face's
  *pre-bevel* corner verts — the beveled corner `v` among them, at `v`'s original
  position — sampled at the profile vert's own position. This is the **general**
  rule with no collapse: an interior sample point in a **quad** donor, where
  mean-value, triangle-fan-barycentric and bilinear weights all disagree
  ([`../BMESH.md`](../../BMESH.md) §10.1.2). It is therefore the *only* class of new
  vertex whose value discriminates the weight **scheme**; every single-segment
  vertex lands on a donor boundary edge, where all three schemes agree. §9 makes
  this the load-bearing arm for that reason.

  (Worked: on the cube at `segments = 2`, `offset = 0.25`, the mid-profile vert
  of the `y = −1` face lands at `(0.9268, −1, −0.9268)` and takes that face's
  four-corner blend at exactly that point. Note the donor's corners are
  `{v, …}` at their *original* positions — including `v` at `(1, −1, −1)`, a
  vertex that no longer exists once the operator finishes.)
- **Patch-interior verts, including the apex** (`(i, j, k)` with `j > 0`) — these
  belong to **no** rebuilt original face, so their last writer is one of the
  patch's own fill faces. Those fills pass a **per-corner donor** *and*, for some
  corners, an **edge to snap to** (§5.2.1's `snap_to`): the corner's position is
  projected onto a named original edge before the weights are taken, which pulls
  the value back onto that edge's two-donor line even though the vertex is
  nowhere near it. The apex of a `segments = 2` cube-corner vertex bevel, for
  instance, comes out as the *edge-linear* blend `cd(v) + t·(cd(far) − cd(v))` on
  **one** of the corner's three edges, at the `t` given by the apex's projection
  onto it — not as any blend over a face.

  **This class is not isomorphism-invariant, and a test must not pin it
  hard** — but read that as the *conservative* statement for the whole class.
  §5.2.4.2 refines it for the vertex-mode ADJ fill at even `segments ≥ 4`, where the
  sector-*private* diagonal interior verts **are** isomorphism-invariant and
  hard-pinnable; only the welded apex and the even-`segments` seam verts stay
  order-dependent. Which of the sectors writes the shared apex last, and hence which edge
  it snapped to, depends on the ring's boundvert enumeration order — the same
  family of order-dependence §6.6.1.2 documents for the ring-spanning per-face
  donors. On a symmetric corner the three candidate answers are genuinely
  different values. Pin the boundverts and the profile verts; assert of the apex
  only that it lies in the convex hull of `{cd(v)} ∪ {cd(far_i)}`, or compare it
  under an explicit tolerance-and-candidates check. **The *shape* is stubbed only
  as to which candidate wins; the winner itself is a deterministic function of the
  ring traversal, and §5.2.4.1 names it for the one configuration where that
  determinism is most often mistaken for noise — the even-`segments` vertex-mode
  welded apex.**

- **The template-less fill (§6.6.1.3).** The §8.3 CUTOFF fill hands the shared
  face-construction step **no donor**, and the blend of §5.2.1 step 2 is skipped
  along with the per-face inherit. Its faces' corners therefore keep step 1's
  value: **a copy of the beveled corner `v`'s block** — *not* the layer defaults.
  This is the one place the per-face rule (defaults) and the per-vertex rule
  (the corner's block) genuinely disagree, and the reason is the same in both
  cases: with no donor there is nothing to interpolate *from*, so the mint's
  baseline stands, and the mint's baseline is `defaults` for a face and `v`'s
  block for a vertex. (Observable only at a vertex the cutoff fill *exclusively*
  writes; a vertex it shares with a donor-fed strip is overwritten by that
  strip.)

### 5.2.4.1 The reproducible selection for the even-`segments` vertex-mode welded apex

The paragraph above says the apex snap-edge choice is not isomorphism-invariant and
warns off a hard pin. That warning is about *portability across implementations*: two
correct bevels that happen to enumerate the ring from a different start, or in the
opposite direction, will snap the shared apex to different edges and so assign it
different customdata, all while producing isomorphic meshes. But for a **fixed**
implementation the choice is not noise — it is a deterministic function of the ring
traversal, and for the most common case that trips people up (the even-`segments`
**vertex** bevel of a low-valence corner, whose cap is the welded apex of §8.11.4 /
§8.5.5.4) the rule is simple enough to state in full. Naming it lets an implementation
that *reproduces the traversal* pin the apex hard, and lets a test author who is not
sure the traversals agree fall back to the candidate set knowing exactly what the
candidates are.

Recall the cap structure at even `segments` (§8.5.2, §8.11.4): each of the corner's
`s` sectors contributes one quad, and all `s` quads meet at a **single welded apex**
vertex — the shared `(i, ⌊segments/2⌋, ⌊segments/2⌋)` of every sector. The apex is
therefore a corner of `s` different fill quads, and the shared face-construction step
(§5.2.1 step 2) runs once per quad, **each writing the apex's per-vertex block**. Last
write wins, so the apex's final value is the one contributed by the **last sector the
ring traversal visits**.

Within one sector's quad, the apex corner is written with:

- **snap edge** = *that sector's own boundvert's incident edge* — the original edge
  the sector's ring vert `B_i` slid along (§4). The apex's position is first projected
  onto that edge segment (`closest-point`, clamped to the segment), and the weights are
  taken at the projected point;
- **donor face** — a per-face donor for the whole quad on the vertex-mode branch. Its
  identity is *immaterial to the apex value here*: the projected point lands on a
  boundary edge shared by whichever face is chosen, and (as shown next) §10.1.3's
  boundary short-circuit collapses the resample to an edge-linear blend of that edge's
  two endpoints regardless of which face donates the interior. The general-fill donor
  selection is scoped as a stub in §5.2.4 / §5.2.5 and does not need to be pinned down
  to determine this value.

Because the projected point lies **on a boundary edge of the donor face**, the
polygon resample degenerates to the boundary short-circuit of
[`../BMESH.md`](../../BMESH.md) §10.1.3: the interior weights vanish and the value is the
straight **edge-linear blend** of that edge's two endpoints. Writing `far` for the
edge's other end (the original vertex across the beveled edge from `v`) and `t` for the
projection parameter along `v → far`, the apex comes out as

```text
   cd(apex) = cd(v) + t · (cd(far) − cd(v))
```

exactly the §5.2.4 form, with the **snap edge = the last-visited sector's boundvert
edge** and **`far` = that edge's far endpoint**. The three sectors of a symmetric
corner project the apex to the *same* `t` (the apex sits on the corner's diagonal,
equidistant from all three edges), so the sectors differ only in `far`, and the winner
is fixed purely by *which boundvert is last in the traversal* — concretely, the
last-visited boundvert in the ring, i.e. the predecessor of the ring's start, since
the traversal runs from the start vertex forward and stops when it returns to it.

**Worked (the load-bearing cube-corner arm).** Bevel cube corner `v = (1, −1, −1)`
at `affect = Vertices`, `segments = 2`, `offset = 0.25`, per-vertex tint
`{0.11, 0.23, 0.37, 0.05, 0.19, 0.41, 0.29, 0.31}` on cube verts `0…7`. The valence-3
corner's three incident edges run to cube verts `1`, `3`, `4`. The welded apex lands on
the body diagonal at `(0.9579, −0.9579, −0.9579)`, which projects to `t ≈ 0.02104` on
**every** one of the three edges (the diagonal is symmetric). The three candidate
values are therefore

```text
   snap to edge {v,1}:  0.11 + 0.02104·(0.23 − 0.11) = 0.112525
   snap to edge {v,3}:  0.11 + 0.02104·(0.05 − 0.11) = 0.108738
   snap to edge {v,4}:  0.11 + 0.02104·(0.19 − 0.11) = 0.111683
```

and the oracle assigns **`0.108738`** — the edge-`{v,3}` blend. So for this fixture the
last-visited sector is the one whose boundvert slid along edge `{v,3}`. An
implementation that walks the ring from the same start in the same direction reproduces
that choice exactly; the value is not a tolerance band but a single determined number.

**The testing trap this resolves.** The apex's *position* is on the corner diagonal and
is invariant under the corner's rotational symmetry — it is byte-identical whichever
sector the traversal happens to visit last. So a **topology + position** isomorphism
pin (the kind that already pins the coarse-net vmesh) passes *regardless of ring order*
and therefore carries **no** evidence about which edge the apex would snap to. Only the
apex **customdata** distinguishes the traversals. Two consequences for a test author:

1. A hard whole-mesh customdata pin on the apex is sound **only** if the candidate
   implementation is known to reproduce BMesh's ring start and direction. The existing
   position pin does not establish that and cannot be leaned on for it.
2. The genuinely isomorphism-invariant, hard-pinnable discriminator of the weight
   *scheme* (mean-value vs triangle-fan barycentric) is **not** the apex at all — it is
   the profile-vert class `(i, 0, k)`, `0 < k < segments`, which are interior samples of
   a quad donor (first bullet of §5.2.4) and whose values are fixed by isomorphism. Pin
   those hard unconditionally; treat the apex as a separate, ring-order-conditioned pin.

### 5.2.4.2 The chain-interior verts of the [V-ADJ] vmesh fill (vertex mode, even `segments ≥ 4`)

§5.2.4.1 pinned the *one* interior vert a `segments = 2` vertex cap owns — the
welded apex. From `segments = 4` up, the [V-ADJ] fill (§8.5.5) of a vertex-mode
corner mints **more** interior verts than the apex, and §5.2.4's blanket
"patch-interior is not isomorphism-invariant" is too coarse for them: some are
hard-pinnable and some are not, and the split is decided by the *same* snap/donor
machinery §5.2.4.1 used for the apex — now applied per corner of each fill quad
rather than to a single welded vertex. This subsection states the per-vertex
customdata rule for those verts to implementable depth. It uses the §8.5 grid
index `(i, j, k)` — sector, ring, chain — and its seam equivalences (§8.5.2); write
`h = ⌊segments/2⌋`.

Two facts carry over from §5.2.1 unchanged. First, **every** interior grid vert of
the fill — not only the re-stitched `j = 0` boundary chain verts of §5.2.4's first
two bullets — is minted by §5.2.1 step 1 **from the beveled vertex `v`**. So a
`NoInterp` layer on any interior vert keeps `cd(v)` and never falls to a layer
default; the fill *does* supply a donor (unlike the template-less cutoff of §5.2.4),
but the mint baseline is still `v`, and a layer the blend cannot touch keeps that
baseline. Second, each interior vert's final value is the mean-value blend of
[`../BMESH.md`](../../BMESH.md) §10.1 written by its **last** writing quad corner —
"last write wins" (§5.2.1 fact (c)), now resolved per fill-quad corner in the
fill's fixed `(j, k)` emission order.

**The per-corner donor and snap.** A [V-ADJ] fill quad in sector `i` writes each of
its four corners by the per-vertex reading of §6.6.1's grid rule and the diagonal
qualification recorded there:

- **Off the sector diagonal (`j ≠ k`).** The corner blends from the **next
  boundvert's representative face `f2`** — `bnd.next`'s rep, not the sector's own —
  at the corner's own position, with **no snap**. This is the plain vertex-mode
  donor of §6.6.1's grid row.
- **On the sector diagonal (`j == k`), the sector edge not a seam.** The corner
  blends from the **sector's own representative face `f`** (`bnd`'s rep), and —
  load-bearing — its **position is first snapped onto the sector's own boundvert
  edge `e_i`** — that sector's own boundvert's incident edge, the original edge the
  ring vert `B_i` slid along (§4, exactly as named in §5.2.4.1) — before the
  §10.1 weights are taken. Exactly as in §5.2.4.1, snapping the sample onto `e_i`
  drops it onto a *donor boundary edge*, so §10.1's boundary short-circuit collapses
  the blend to the edge-linear `cd(v) + t·(cd(far) − cd(v))` of that one edge, with
  `far` its far endpoint and `t` the projection parameter. When the sector edge
  *is* an interpolation seam the diagonal corner falls back to the off-diagonal rule
  (donor `f2`, no snap); the §6.6.1.4 seam tie-break governs the donor there.

Because a given `(j, k)` vert is a corner of several quads — and, at the `j = h`
seam row and the apex, of quads in *different* sectors — the interior verts
partition by **who writes them last**, just as the apex did in §5.2.4.1.

**Invariance classification (extends §5.2.4.1's testing trap).** Take the smallest
case that exhibits the whole zoo: the valence-3 corner at `segments = 4`
(`s = 3`, `h = 2`). Its per-sector index-canonical interior block is:

```text
   sector i, index-canonical interior block (segments = 4, h = 2):

        k=0        k=1        k=2 (= h)
   j=0  B_i ------ c1 ------- c2            j=0 row: endpoint B_i is §5.2.2-class (on an
        |          |          |                      orig edge); c1, c2 are §5.2.4 profile
                                                     verts (in a face, not on any edge)
   j=1  n --------(1,1)------(1,2)          (1,0) = n is sector (i−1)'s chain vert
        |          |          |                     (== (i−1, 0, 3)), not interior
   j=2   ·         ·        [ apex ]        apex = (i,2,2), welded across all sectors

   sector diagonal  j == k :   B_i ,  (1,1) ,  apex
      (1,1)  snapped to e_i, donor f          — sector-private
      apex   snapped to *each* sector's e_i   — welded
   off-diagonal interior :  (1,2) == (i+1,2,1)  donor f2, no snap
```

The seven genuinely-interior verts (`j ≥ 1` and not a relabelled `j = 0` chain vert
of a neighbour) split three ways:

- **Sector-private interior verts** (`j, k` both `< h`, e.g. `(i, 1, 1)`).
  Written by sector `i`'s quads **only** — and *that* is what makes them invariant:
  a single writing sector has no disagreeing co-writer, so the value cannot depend on
  ring order. (Its diagonal-ness fixes only *what* value it takes, not *whether* the
  value is order-independent.) In this smallest case `(i, 1, 1)` happens to lie on the
  sector diagonal (`j == k`), so every quad touching it snaps it onto **the same** edge
  `e_i` and blends from **the same** rep `f`, giving the edge-linear blend on sector
  `i`'s own boundvert edge. These are **isomorphism-invariant and hard-pinnable** — a
  function of the sector alone, independent of ring-enumeration order. There are `s` of
  them, one per sector.
- **Even-`segments` seam verts** (the inner column/row shared between two adjacent
  sub-patches, e.g. `(i, 1, 2) ≡ (i+1, 2, 1)`). This single vertex is a corner of a
  quad in sector `i` — where it is `(i, 1, 2)`, *off*-diagonal — **and** of a quad
  in sector `i+1` — where it is `(i+1, 2, 1)`, also *off*-diagonal. Neither writer
  snaps, and the two use **different** `f2` (each sector's own next-boundvert rep),
  so the final value is **last-write-wins order-dependent** — the same
  non-invariance as the apex, now applying to `s` extra verts (one per adjacent-sector
  pair in the valence-`s` cycle).
- **The welded apex** (`(i, h, h)`, all `s` sectors' `(i, 2, 2)` welded to one
  vertex). On the diagonal in *every* sector, so every sector snaps it — but each to
  **its own** `e_i`, a *different* edge per sector — so the writes disagree and
  last-write-wins takes the last-visited sector's edge. This is §5.2.4.1 verbatim.
  There is one.

So a `segments = 4` valence-3 vertex cap has **seven** interior verts, of which
**three are hard-pinnable** (the private diagonal verts) and **four are
order-dependent** (three seam verts *plus* the apex) — not the single
order-dependent apex a reader of §5.2.4.1 alone would expect. A whole-mesh
customdata pin that hard-asserts all seven is unsound for the four. Pin the three
private verts unconditionally; treat the seam verts exactly as §5.2.4.1 treats the
apex (candidate-set, or a ring-order-conditioned pin known to reproduce BMesh's
traversal). The topology-plus-position isomorphism pin passes for all seven
regardless of ring order and so — again — carries **no** evidence about the four
order-dependent values.

The count generalises, and the discriminator that survives the generalisation is
**private vs shared**, *not* on- vs off-diagonal. A vert is isomorphism-invariant iff
it is **private** — written by a single sector's quads, which therefore have no
co-writer to disagree with — and order-dependent iff it is **shared** by several
sectors whose writes disagree on donor or snap edge. Diagonal-ness only fixes the
*value* a vert takes (whether it snaps to `e_i` with donor `f`, or blends from `f2`
unsnapped); it says nothing about invariance. The trap this closes: at `segments ≥ 6`
a fully-below-`h` *off*-diagonal **private** vert — e.g. `(i, 1, 2)` at `h = 3` — is
written only by sector `i` from the same `f2`, so it is every bit as
isomorphism-invariant as the on-diagonal private verts, even though it is off the
diagonal. An "on-diagonal ⇒ invariant" reading would wrongly leave it under-pinned. So
at larger even `segments` and higher valence the fully-below-`h` verts — on- and
off-diagonal alike — grow the **private** (invariant) set; the `j = h` seam rows,
shared between adjacent sectors, grow the **shared** (order-dependent) set; and the
single welded apex, shared by all `s` sectors, stays order-dependent. **Odd**
`segments` replaces the welded apex with a central n-gon (§8.5), whose corner
verts follow a *different* rule than either the private grid verts or the seam
verts above — that rule is §5.2.4.3.

### 5.2.4.3 The centre n-gon corner verts of the [V-ADJ] vmesh fill (vertex mode, odd `segments ≥ 3`)

At **odd** `segments` the welded apex of §5.2.4.2 does not exist: no interior
sample lands on the corner's centre. In its place the innermost ring closes with a
single **central `s`-gon** face (§8.5.5.4; generalised to valence `s` in
§8.5.5.5(e)) — a triangle at `s = 3`, a quad at `s = 4`, and so on. This
subsection states the per-vertex customdata rule for that face's **corner verts**
to implementable depth. It reuses §5.2.4.2's grid index `(i, j, k)` — sector, ring,
chain — and writes `h = ⌊segments/2⌋`.

**Which verts these are.** The central `s`-gon has exactly `s` corners: the
innermost grid vert `(i, h, h)` of each sector, one per sector, taken in ring
order. (For `segments = 3`, `h = 1`, so they are the `(i, 1, 1)` verts.) Each such
corner is a **seam vert shared between two adjacent sectors** — sector `i`'s
`(i, h, h)` is sector `i−1`'s `(i−1, h, h+1)` under the §8.5.2 seam equivalence —
*and* it is a corner of the central `s`-gon face itself. So each corner is written
by three faces: sector `i`'s innermost grid quad, sector `i−1`'s innermost grid
quad, and the central face. As in §5.2.4.2, all of them are minted from `v` by
§5.2.1 step 1, so a `NoInterp` layer keeps `cd(v)` and never falls to a layer
default; the rule below governs only the **interpolable** overwrite.

```text
   Innermost ring of a valence-3 corner at segments = 3  (s = 3, h = 1):
   the central s-gon (a triangle here) and its 3 corner verts, one per
   sector, taken in ring order. Each corner is BOTH a seam vert shared by
   two adjacent sectors (the §8.5.2 dual index) AND a corner of the central
   face:

                        C0 = (0,1,1) ≡ (2,1,2)
                               ●
                 sector 0     ╱ ╲     sector 2
                  grid  ───► ╱   ╲ ◄───  grid
                            ╱ cen. ╲
                           ╱ s-gon  ╲
                          ●─────────●
            C1 = (1,1,1)               C2 = (2,1,1)
               ≡ (0,1,2)                  ≡ (1,1,2)
            seam: sectors 0 & 1       seam: sectors 1 & 2
              (C0 seams sectors 2 & 0, at top)

   Three faces write each corner (i, h, h); the central s-gon is built LAST
   and therefore wins (§5.2.1 fact (c)):
       · sector i   innermost grid quad  — writes it as (i,   h, h)
       · sector i−1 innermost grid quad  — writes it as (i−1, h, h+1)  [seam dual]
       · the central s-gon               — deterministic last writer
```

**The one fact that settles everything: the central face is built last.** The fill
emits every grid quad of every sector first, and the central `s`-gon **after** all
of them. Per-vertex customdata is last-write-wins (§5.2.1 fact (c); the per-corner
blend writes the corner vertex's block, not only the loop's, [`../BMESH.md`](../../BMESH.md)
§10.1.4). Because the central face is the *deterministic* last writer of each
`(i, h, h)` — not a co-writer racing the grid quads — the earlier grid-quad writes
(§5.2.4.2's off-diagonal `f2`/no-snap and diagonal `f`/snap-to-`e_i` values) are
**overwritten and do not survive**. The final per-vertex value of a centre-n-gon
corner is therefore governed **solely by the central face's own per-corner donor
and snap**, and nothing in §5.2.4.2's grid rule reaches it.

**Source-verification: distinct fill, not a straddle of the grid rule.** The open
question §5.2.5 flagged — whether the odd centre falls out of the same grid-corner
rule plus a centre-quad *straddle* handling (mirroring the per-face strip-donor
straddle of §6.6.2) — resolves in the source **against** the straddle reading. The
vertex-mode odd centre is a **separate, dedicated fill** that builds one genuine
`s`-gon face by its own routine, run after the grid; there is *no* straddle quad in
the vertex-mode centre, and the §6.6.2 straddle treatment is a different axis (the
edge-bevel per-**face** block donor for profile-strip quads, not the per-vertex
blend on cap interior verts). Do not model the vertex-mode centre corner as "the
grid diagonal rule with a tie-break at `k == h`”: model it as the §5.2.1.1
ring-spanning cap rule reapplied at the innermost ring `(i, h, h)` — which sits
`h = ⌊segments/2⌋` rings inward (`h = 2` at `segments = 5`, and so on), not a
literal single ring in.

**The donor and snap rule — the §5.2.1.1 cap rule, reused on the innermost verts.**
The central face's corner list has the *same two branches* as the single-segment
vertex cap (§5.2.1.1), chosen once for the whole face by whether `v` is
**seam-carrying** (§5.2.1.1's boolean — including the odd-`segments` vertex-level
contiguity arm of §6.6.1.4):

- **`v` not seam-carrying.** Corner `i`'s donor is **boundvert `i`'s own
  representative face** `f` (§6.6.1's `representative_face_of_boundvert` — the
  *own*-sector rep, **not** the next-boundvert rep `f2` that §5.2.4.2's off-diagonal
  grid verts used), and **no weight-snap edge is supplied**. The value is the plain
  §10.1 mean-value blend of `f`'s pre-bevel corners sampled at `(i, h, h)`'s
  position — an *interior* blend (the innermost vert sits well inside `f`, so no
  §10.1.3 boundary short-circuit fires). This is a per-sector-private computation:
  corner `i` depends only on sector `i`'s rep and sector `i`'s own centre position.
  Because each corner reads its **own** boundvert's rep (`prev_face` of `e_i`), this
  per-vertex value is anchor-free by the very argument §5.2.2 makes for the
  single-segment ring verts — and the **(anchor)** mark the §6.6.2 summary table (via
  §6.6.1.2) attaches to *this same face* sits on a **different axis**: it constrains
  only the face's per-**face-block** inherit, taken off the ring's *first* boundvert,
  never the per-**vertex** corner value, taken off each corner's *own* boundvert. So
  the per-vertex value stays a hard invariant even where the face's block donor does
  not.
- **`v` seam-carrying.** The positional per-corner list is replaced by a **single
  override donor face** `F` — the §6.6.1.4 tie-break winner over the corner's
  candidate flank faces — used for **every** corner, exactly as at the cap. Each
  corner then takes the **§5.2.1.1.1 weight-snap rule verbatim**: `F` has two edges
  incident to `v`; snap the corner's position onto whichever of the two is nearer by
  **segment** distance (§5.2.1.1.1(i), strictly-nearer-else-second), **except** the
  (at most three, §5.2.1.1.1(iii)) corners whose innermost vert projects **inside**
  `F` by the ray-crossing parity test in the frame of `F`'s stored normal
  (§5.2.1.1.1(ii)) — those get **no snap**. A snapped corner drops onto one of `F`'s
  boundary edges at `v`, so §10.1.3's boundary short-circuit collapses its blend to
  the edge-linear `cd(v) + t·(cd(far) − cd(v))` on that edge; an unsnapped
  (projected-inside) corner takes the interior mean-value blend in `F`.

So the "one new selection key" §5.2.1.1's scope note *guessed* at — a profile-run
index — is **not** what the source does: the centre corners are not intermediate
profile corners threaded through a list, they are the innermost cap verts, and
their snap is the cap's own point-in-polygon / nearest-incident-edge rule, not a
1-D chain position. (Nor is it §5.2.4.2's `(j == k)` diagonal test.) The scope-note
hint is superseded by this subsection.

**Invariance classification (corrects the "apex race" expectation).** Because the
last writer is deterministic, the centre corners are **not** last-write-wins
order-dependent the way §5.2.4.2's seam verts and the even-`segments` apex are —
there is no co-writer to lose the race to. Invariance instead splits on the two
branches:

- **`v` not seam-carrying → isomorphism-invariant, hard-pinnable.** Every corner is
  a function of its own sector's rep and its own position; there is no cross-sector
  contention and no ring-order dependence. All `s` corners can be hard-asserted by
  an isomorphism (topology + position + per-vertex value) pin.
- **`v` seam-carrying → reproducible, but *not* strictly isomorphism-invariant**, in
  the **§6.6.1.4 sense** (not the apex-race sense). Two order dependencies enter, and
  both are the cap's own: the single override donor `F` is the §6.6.1.4 tie-break
  winner, which is an isomorphism invariant only when the candidate faces share an
  interpolation component and is otherwise reproducible only given the same
  face-enumeration order (§6.6.1.4.1); and the ≤3 internal-boundvert exemption walks
  the ring and **caps at three in ring order** (§5.2.1.1.1(iii)), so at a corner with
  more than three boundverts projecting inside `F` — reachable only with miter
  splits — *which* three are exempted is ring-order-dependent. An A/B pin on the
  seam branch must therefore use the same candidate-set / same-traversal-order
  comparison §5.2.4.2 prescribes for its shared verts, **not** hard equality — even
  though the underlying cause here is the tie-break/cap enumeration, not an
  inter-sector write race.

The upshot for an implementor: build the `s` grid sectors, then build the central
`s`-gon **last**; give its corner list the §5.2.1.1 cap donors and the §5.2.1.1.1
snap edges (own-rep/no-snap when `v` is seam-free, override-face/nearest-incident
otherwise); let the per-corner blend of §10.1.4 write the corner vertices' blocks;
and the earlier grid writes fall away by construction.

## 5.2.5 The per-loop half, and what remains scoped out

The per-loop blend is the *same call* as the per-vertex blend — same donor, same
weight-snap edge, same weight vector, one solve for both domains
([`../BMESH.md`](../../BMESH.md) §10.1.4). Stated plainly, so this section does not
have to be read twice:

- **The per-loop *value rule* is pinned exactly where the per-vertex one is** —
  everywhere the donor is named, which is the whole single-segment vertex bevel
  (§5.2.1.1, §5.2.2), the single-segment edge bevel (§5.2.3), and the re-stitched
  original faces at every `segments` (§6.6). At those sites an implementor can
  write the per-loop code from this section alone: same call, blending the donor's
  per-**corner** blocks instead of its per-**vertex** blocks.
- **It is open exactly where the per-vertex one is open**: at the §8 fills whose
  *donor* is still stubbed (§5.2.4's patch-interior class). One further concern is
  **per-loop-only**, with no per-vertex counterpart — the **UV-merge post-pass** of
  §5.2.6 — but its algorithm is now distilled there, so it is documented, not open.

The per-loop row is tracked separately in the parity matrix because of that
per-loop-only post-pass, not because the value rule is unstated.

**No longer scoped out — the UV-merge post-pass.** After all faces are built and
the beveled verts are freed, a final correction pass reconciles the per-loop
values of the new faces *around* each beveled corner, merging loops that the
per-face blends left disagreeing where the mesh treated the surrounding original
faces as one UV island. It runs after everything in §5–§8 and can only *change*
per-loop values, never per-vertex ones. This pass was previously scoped out here;
it is now distilled in §5.2.6 — see there for the bucket-then-average algorithm,
its pre-pass, and its two worked values.

Scoped out here, deliberately:

- **The patch-interior donor and snap-edge selection *beyond* the vertex-mode ADJ
  even-`segments` cap.** §5.2.4 states the *shape* (per-corner donor + optional
  weight-snap edge, last write wins) and its non-invariance for the whole
  patch-interior class. Two arms of it are now enumerated to implementable depth:
  the `segments = 2` welded apex in §5.2.4.1, the **vertex-mode [V-ADJ]
  chain-interior verts at even `segments ≥ 4`** in §5.2.4.2 (the per-corner
  `f2`/`f` donor, the diagonal snap onto `e_i`, and the private/seam/apex
  invariance split), and the **vertex-mode odd-`segments` centre n-gon corner
  verts** in §5.2.4.3 (the last-built central face's own cap-style donor/snap and
  its no-seam-invariant / seam-reproducible split). What remains stubbed is
  narrower still: the **edge-bevel** centre n-gon and grid per-corner selection
  beyond §6.6.1's own-vs-next rule, and the **miter fills** (the §8.9.3 inner-miter
  ring).
  Those enumerations belong with the fills themselves and are stubs there. **Note
  what is *not* scoped out here**: the weight-snap edge at the **cap** — including
  at `segments = 1` — *is* specified, in §5.2.1.1's seamed branch. `snap_to` is a
  foundational device, not a §8-fill device.
- **Vertex-group / shape-key layers.** Vertex groups go through the block blend
  like any other per-vertex layer, with no bevel-specific behaviour. The blend
  applies the deform-weight layer's own rule: union of the donors' groups,
  zero products skipped, sums clamped at 1, no normalisation
  ([`../BMESH.md`](../../BMESH.md) §10.4.3). Shape-key
  *coordinate* layers are out of scope for the topological kernel
  ([`../BMESH.md`](../../BMESH.md) §10.3), and the shape-key **origin-index** layer is
  the one layer the mint of §5.2.1 step 1 does *not* copy from `v` (it is reset to
  "no original").

## 5.2.6 The UV-merge post-pass — reconciling per-loop values around a beveled corner

The per-face blends of §5.2 write each new loop independently, from whatever donor
its face was given (§5.2.1.1) and whatever weight-snap edge that donor implied
(§5.2.1.1.1). Two loops that meet at the *same* new vertex — a cap loop and a
re-stitched-original loop, say — are therefore free to disagree, even when the
original faces around the beveled vertex formed a single continuous UV island. The
**UV-merge post-pass** is the deterministic correction that closes that gap: it
groups the new loops that *should* have agreed and overwrites each group with its
own mean.

It is a **bucket-then-average** pass, and it is the one part of the customdata
story that is a genuine *post*-pass. It runs **once, at the very end** — after
every face in §5–§8 has been built and after the beveled verts have been freed —
and it can only ever *change* per-loop values: never per-vertex values, never
topology.

**Scope — every 2-float loop layer, chosen by type alone.** The pass runs on
**every** loop layer of the 2-component-float type — the same type test §6.6.1.4.0(a)
calls the float2 gate, decided by the layer's *type*, not its name, role, or
run-time contents. A UV-role layer is subject to it; so is any *other* 2-float loop
layer that happens not to be a UV map. That generality is deliberate and lives
entirely in the type test — there is no UV-role predicate — which is why a non-UV
float2 layer sees exactly the same reconciliation. Colour layers, the
original-space auxiliary, scalar and 3-vector floats, and every integer / boolean
layer are untouched by this pass.

**The pre-pass: island buckets at each beveled vertex.** Before any new face is
built — at the same boundary-build time the ring is laid out — the operator
records, for each beveled original vertex `ov`, how the *original* faces around
`ov` grouped into UV islands. **This record is built once *per float2 layer*, from
that layer's own values** — there is one island partition per layer, not one
shared partition across all of them. So on a mesh with two float2 layers whose UVs
diverge at `ov`, the two layers get two independent partitions and are reconciled
separately; every step of this post-pass (pre-pass partition, incremental
bucketing, and the mean) is the identical computation repeated per layer, differing
only in which layer's values it reads. An implementor builds *N* partitions for *N*
float2 layers.

For a single layer, walk the original loops incident to `ov` and partition them
into **buckets** by coincidence of that layer's 2-float value: two loops share a
bucket when their values agree within a tolerance of **`1e-4`** on the summed
squared difference. This is a public engine constant governing UV connectivity;
note it is a *distinct, coarser* threshold from the `1e-5` of §6.6.1.4.0(b)'s seam
test — the post-pass has its own tolerance and does not reuse the seam one. This
partition is itself **greedy first-match, not transitive closure** (the same
discipline the incremental bucketing below uses): a loop joins the *first* existing
bucket that already holds some within-tolerance member — the tolerance is tested
against any member of the bucket, not a single representative — and buckets are
never merged afterwards. So under near-tolerance drift where `A ≈ B` and `B ≈ C`
but `A ≉ C`, whether `A` and `C` land together depends on the loop-walk order (they
do if `B` is bucketed before `C` and pulls `C` in; they do not if `C` is visited
before `B` opens `B`'s bucket), and that order-dependence must be reproduced rather
than resolved into a union-find. The result is a record, per layer per beveled
vertex, of which surrounding original faces were value-contiguous (one island, no
seam between them at `ov`) versus which sat on distinct islands.

**Each new face carries a representative donor face.** As faces are built, each new
face remembers a single **representative donor face** — its stage-1 representative
donor (§6.6.1): the *first* entry of the per-corner donor list when a per-corner
list was used (§5.2.1.1), or the single face-representative otherwise. This is a
quantity the blends already compute; the post-pass only reads it. For a re-stitched
original face the representative donor is the face itself (§6.6's carve-out), and
for a seam-carrying cap it is the single §6.6.1.4 override donor face that the
whole cap took (§5.2.1.1).

**Incremental bucketing at each new vertex.** The pass then walks the new loops
and, for each new loop `l` sitting at new vertex `nv` (a ring or cap vertex that
originated from beveled vertex `ov`), assigns `l` to a bucket held *at `nv`*:

- Scan the buckets already open at `nv`, in creation order. Join the **first**
  bucket that contains some neighbour loop `l2` whose face is *island-connected* to
  `l`'s face at `ov`. Two faces are island-connected at `ov` when either:
  - they have the **same representative donor face** (this branch is layer-
    independent — it compares face identities, not values); or
  - their two representative donor faces' **corners at `ov` fell in the same
    pre-pass bucket** — i.e. those donors were value-contiguous / seam-free at
    `ov`. Because the pre-pass partition is per layer, this branch is evaluated
    against *the current layer's* partition; the same donor pair can be connected
    for one float2 layer and disconnected for another.
- If no open bucket qualifies, start a new bucket at `nv` holding `l` alone.

This is **greedy first-match, not transitive closure**: `l` joins the first
island-connected bucket the walk finds and stops. If `l` is island-connected to
more than one already-open bucket, the walk order decides which one it lands in —
buckets are never retroactively merged. That order-dependence is intrinsic to the
rule and must be reproduced, not "fixed" into a union-find.

**The merge: mean per bucket.** Finally, for every bucket holding **two or more**
loops, compute the **arithmetic mean** of the bucket's loop values and write it
back to *every* loop in the bucket. Singleton buckets are left untouched. Each
float2 layer buckets and averages independently, on its own values.

```rust
/// One float2 loop layer; run once, after all faces exist and the beveled verts
/// have been freed. Repeat per float2 layer.
fn uv_merge_post_pass(layer: Float2Layer) {
    for nv in new_ring_and_cap_verts() {
        let ov = originating_beveled_vertex(nv);
        let mut buckets: Vec<Vec<Loop>> = Vec::new();       // held at nv, creation order
        for l in loops_at(nv) {
            let joined = buckets.iter_mut().find(|b| {
                b.iter().any(|l2| island_connected_at(layer, ov, l.face, l2.face))
            });
            match joined {
                Some(b) => b.push(l),                       // greedy first match
                None => buckets.push(vec![l]),              // start a new bucket
            }
        }
        for b in &buckets {
            if b.len() >= 2 {
                let mean = mean_of(b.iter().map(|l| layer.value(l)));
                for l in b { layer.set_value(l, mean); }    // overwrite every loop
            }
        }
    }
}

fn island_connected_at(layer: Float2Layer, ov: Vertex, fa: Face, fb: Face) -> bool {
    let (ra, rb) = (representative_donor(fa), representative_donor(fb));
    // `prepass_bucket(layer, ov, f)` looks up the island id recorded for face `f`'s
    // corner around `ov` at boundary-build time, in *this layer's* per-layer
    // partition (ov itself is freed by now). The `ra == rb` branch is layer-
    // independent; the pre-pass-bucket branch is keyed on `layer`, so the two
    // partitions of a two-UV-layer mesh can disagree here.
    ra == rb || prepass_bucket(layer, ov, ra) == prepass_bucket(layer, ov, rb)
}
```

**Non-invariance — two seams, and when they are benign.** Like the component-id key
of the §6.6.1.4 tie-break (§6.6.1.4.1), this pass is **not a pure isomorphism
invariant**. Two independent construction seams enter, and both must be reproduced
rather than smoothed away:

- **(a) the greedy first-match join order** — the loop-walk and bucket-creation
  order at `nv` decide the outcome whenever a loop is island-connected to more than
  one open bucket; and
- **(b) the `1e-4` tolerance** — an absolute, magnitude-independent threshold
  (§6.6.1.4.0(b) gives the shape of such tolerances), so a fixture engineered with
  sub-tolerance UV drift can bucket differently under a different build order or a
  different float path.

Both are benign on the fixtures that matter for A/B pinning. Whenever every relevant
ring vert has **exactly two** candidate loops — the common single-segment boundary
corner, one cap loop and one re-stitched-original loop — the bucketing is
unambiguous: the two loops either connect at `ov` or they do not, and the result is
reproducible on a fixture built by the same script on both sides. That is what
makes the worked values below A/B-pinnable. The general multi-loop case is only
*reproducible given the same build order*, not invariant, exactly as in §6.6.1.4.1.

**Worked values.** Both are single-segment vertex bevels at a boundary corner. The
corner is seam-carrying by §6.6.1.4 condition (1), so the whole cap takes the single
override donor face (§5.2.1.1's seamed branch) with the §5.2.1.1.1 weight-snap,
while the re-stitched original blends affinely on its own edge (§6.6). At each ring
vert the cap loop and the re-stitched loop are the *only* two candidates; both
originate from the same `ov`, and their donors sit on one island — so they land in a
single bucket and the pass writes their mean:

- **Two-quad plane**, ring vert at world `(1.2, 0)`: the cap corner's pre-merge UV
  is `[0.5, 0]` (override donor = the left quad, the corner weight-snapped onto that
  quad's incident edge at the vertex per §5.2.1.1.1); the re-stitched
  right-pentagon corner's pre-merge UV is `[0.6, 0]` (affine on its own edge). Same
  `ov`, single island ⇒ one bucket ⇒ mean **`[0.55, 0]`**.
- **Grid**, boundary vert: the cap's pre-merge UV is `[1.5, 2.125]`; the re-stitched
  pentagon's pre-merge UV is `[1.625, 2.15625]`. Same `ov`, single island ⇒ one
  bucket ⇒ mean **`[1.5625, 2.140625]`**.

**The gap-leg corner is *not* a special case.** A mesh-boundary or gap leg is a
§6.6.1.4 condition-(1) interpolation seam *unconditionally*, so the whole cap —
including the corner adjacent to the gap leg — takes the single override donor and
the §5.2.1.1.1 snap, and *then* runs through this post-pass alongside every other
cap corner. There is no separate "gap-leg value source" to look for: the
seam-carrying branch (§5.2.1.1) plus this pass fully determine the gap-leg corner's
final per-loop value.
