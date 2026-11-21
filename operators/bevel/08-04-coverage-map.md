# 8.4 The parameter-by-parameter coverage map (and the three residual stubs)

One bullet per remaining parameter or sub-feature. Nearly all of them now say
**"documented in §X"** and are a pointer, not a deferral; read the bullet for the
section that carries it. Three genuine residuals are left, and they are named
where they appear below so nothing hides in the prose:

- **`clamp_overlap`'s edge-bevel collision geometry** — the vertex-bevel regime is
  §4.4; the edge-bevel collision (a face-spanning collision, and the per-side
  offset split) is not distilled.
- **`offset_type`'s edge-bevel / multi-segment interaction** — the single-segment
  vertex-bevel re-measure is §4.3; how the re-measured slide feeds the per-side
  split and the profile spacing is not.
- **The per-side `offset_l` / `offset_r` offset split (§7.6.7)** — named at the
  junction and consumed by the two above; its own algorithm is outstanding.

The map itself follows.

- **Edge bevel — multi-edge junction (`affect == EDGES`, two or more beveled
  edges meeting at a vertex).** The **isolated single-edge** edge bevel (§7) and
  the **single-segment** multi-edge junction (§7.6) are now documented to
  implementable depth: boundvert interleaving in disk order (§7.6.1), the
  pairwise offset-line meet-point (§7.6.2), the single flat patch face and
  its count delta (§7.6.3), the width-reconciliation least-squares (§7.6.4), and
  the endpoint-valence interaction (§7.6.5), and the reflex-sector closure
  (§7.6.6). What remains deferred is the
  *general* **multi-segment** junction beyond the forced cube-corner fills now
  distilled (§8.3 cutoff, §8.5 ADJ): the higher-valence / larger-`segments`
  vertex-mesh patch, profile geometry, miters, and the per-side `offset_l` /
  `offset_r` offset split (§7.6.7) — the pieces that only appear once `segments ≥ 2` at an
  irregular junction or a non-sharp miter is requested.
- **Multiple segments (`segments ≥ 2`).** Replace the flat single chamfer with a
  rounded run of faces following the profile, including the even/odd central-cap
  parity (§4.2) and, for edge bevel at a junction, the vertex-mesh patch fill
  (`vmesh_method`). The forced `segments = 2` 3-way cube-corner case is distilled
  for both fills (§8.3 cutoff, §8.5 ADJ); the larger-`segments` cube corner and the
  general non-symmetric / general-valence ADJ grid are distilled in §8.5.5, and the
  curved / square / square-in / pipe profile-grid variants in §8.5.5.5(f).
- **Offset interpretation (`offset_type` ≠ `OFFSET`).** `WIDTH`, `DEPTH`,
  `PERCENT`, `ABSOLUTE` — each re-measures the slide distance per §4 from a
  different target quantity. **Documented for the single-segment vertex-bevel
  regime in §4.3**; the edge-bevel and multi-segment interactions (where the
  per-side `offset_l`/`offset_r` split and the profile spacing also consume the
  re-measured slide) remain part of the edge / multi-segment stubs above.
- **Profile (`profile`, `profile_type`, `custom_profile`).** The cross-section
  shape of a multi-segment bevel: the superellipse family controlled by
  `profile`, or a user-supplied `custom_profile` curve. The full [S]
  profile-sampling stage — the superellipse cross-section, the `profile → r`
  exponent mapping, the `profile_type` / `custom_profile` modes, and the
  even-chord spacing sampler (with the closed-form circular shortcut as the
  `profile = 0.5` special case) — is now **documented in §8.6**, reducing cleanly
  to the §8.3.6 circular default. The profile-consuming [V-ADJ] relaxation grid
  that turns the sampled chain into faces is now documented through the general
  non-symmetric corner (§8.5.5.5) and every profile-grid variant (§8.5.5.5(f) —
  the curved exponent, square, square-in and pipe). The **curved-exponent
  tri-corner cap** ((f.2), worked in §8.5.5.8) has since been implemented and is
  strictly A/B-pinned to BMesh; what remains is the loopmesh *implementation* of
  the other variants (the square grid's arc- and patch-sector centreline seeds now
  pinned in §8.5.5.5(f.5)'s [arc/patch seed-input resolution](08-05-05-05e-parity-and-profile-variants.md#arc-patch-seed-inputs)).
- **Miters (`miter_outer`, `miter_inner`, `spread`).** The corner treatment
  where beveled edges meet at reflex / non-reflex angles: `SHARP` / `PATCH` /
  `ARC`, spread by `spread`. **Now documented to implementable depth in §8.9**:
  the reflex/non-reflex sector classification (§8.9.1), the outer miter at a
  `s ≥ 3` reflex junction with its `PATCH`/`ARC` boundvert additions and
  neighbour-plane repositioning (§8.9.2), the inner miter at non-reflex sectors
  (where `PATCH` ≡ `ARC`, §8.9.3) and its `spread` placement (§8.9.4, with the
  degenerate boundary value `spread = 0` specified end to end in §8.9.5.4), the
  miter profile (at the run's own `profile` exponent) and how the [V-ADJ] grid
  spans it (§8.9.5), and the
  per-sector count deltas (§8.9.6). It rides the [V-ADJ] fill (the `CUTOFF` fill
  forces sharp miters); the general non-symmetric / general-valence grid it
  inherits is now distilled (§8.5.5.5), profile-grid variants included
  (§8.5.5.5(f), the square grid's arc- and patch-sector centreline seeds now
  pinned in §8.5.5.5(f.5)'s [arc/patch seed-input resolution](08-05-05-05e-parity-and-profile-variants.md#arc-patch-seed-inputs));
  what is outstanding is its loopmesh implementation.
- **`clamp_overlap`.** Reduce the effective offset so adjacent bevels (or the two
  ends of one bevel) never collide. **Documented for the single-segment
  vertex-bevel regime in §4.4** (the global collision-offset clamp and its
  relationship to §4.1's per-edge overshoot guard); the edge-bevel collision
  geometry (where the per-side `offset_l`/`offset_r` split and a face-spanning
  collision also enter) remains part of the edge-bevel stub above.
- **`loop_slide`.** Prefer sliding new verts along existing edge directions over
  enforcing even offsets at irregular junctions. **Documented to implementable
  depth in §8.8**: the silhouette-leg classification and single-leg firing
  condition (§8.8.2), the meet-on-the-leg-then-average placement (§8.8.3), the
  recorded flank-sine ratio feeding the width pass (§8.8.4), the irregular-junction
  observability regime (§8.8.5), and the [P]-only dependency (§8.8.6). It is
  realised at `segments = 1` on the landed §7.6.2 junction meet-point, **not**
  blocked on the multi-segment vmesh fill — the sibling of [W] (§8.7.5).
- **`material`.** *No longer an §8 stub at all — listed here only so a reader
  scanning this list does not go looking for one.* The per-face material rule is
  **documented in §6.6**, and it is **two independent stages**, not two regimes:
  *stage 1* copies the donor's **whole per-face block** onto the new face iff a
  donor face is supplied to the mint, whatever `material` is; *stage 2*
  independently overwrites **only** that block's material-slot field iff
  `material >= 0`. The sign of `material` decides nothing about whether the
  inherit happens. The **donor** question — the only genuinely per-fill part — is
  answered for every fill this guide distils: the positional rules and their one
  primitive (§6.6.1), the deterministic tie-break that displaces them at an
  interpolation seam (§6.6.1.4), the one fill that supplies **no** donor and so
  lands on the layer defaults (the §8.3 CUTOFF fill, both its cut faces *and* its
  bottom face — §6.6.1.3), and the full new-face-kind table including the
  multi-segment profile strip, the ADJ grid, the centre n-gon and both miter fills
  (§6.6.2). The value rule is segment-count-independent by construction, so there
  is no "multi-segment `material`" extension outstanding.
- **`mark_seam` / `mark_sharp`.** Propagate the seam / sharp edge flags across
  the new bevel geometry. The per-edge seam / sharp flow for the
  **single-segment** bevel is **documented in §6.7**: the flags ride the
  unconditional §6.5-style attribute copy onto the new edges (so the parameters
  are inert for vertex bevel and isolated single-edge bevel, §6.7.2 / §6.7.3),
  and `mark_seam` / `mark_sharp` add the contiguity-bridging of the flag across
  a multi-edge junction's bridging segments (§6.7.4). The **multi-segment**
  extension — each bridged span a run of `segments` outermost-ring profile-chain
  edges, with mechanism (1) still on the two outer longitudinal edges and, at a
  terminal, on the far-end cross-section chain, which is the absorbing face's corner
  run and is therefore flagged **iff both of the terminal's unbeveled legs are
  flagged** (inert in the usual, and in every pinned, configuration — §6.7.5.4's
  terminal bullet) — is now **documented in §6.7.5**, including the
  **miter-crossing** for both single-face (§6.7.5.4 cases (1)–(3)) and multi-face
  (case (4)) reflex miters. The rule there: a miter **splits** its sector's
  boundvert, so the sector's rebuilt face gains a **corner run** whose edges are
  the miter's fill chain, and that chain inherits the seam / sharp bit under
  mechanism (1)'s unconditional §6.7.1.1 AND — flagged when both of the face's
  beveled-vertex-incident original edges are flagged, **with the parameter off as
  well as on**. Single-face reflex ⇒ both flanks are the beveled edges, so two
  flagged flanks light the fill; multi-face reflex ⇒ the unflagged absorbed legs
  break the AND and the fill stays inert. Case (5) states the **criterion** under
  which a miter desynchronises mechanism (2)'s ring walk — a bridge span whose ring
  path enters a split sector — and pins it in **two** instantiations: a narrow span
  at an inner miter (case (6)) and a long span at an outer miter. This closes the
  last §6.7 miter-crossing gap.
- **`harden_normals` / `face_strength_mode`.** Shading-only: adjust split-normals
  and tag a per-face strength value for the weighted-normal modifier. **Now
  documented to implementable depth in §8.10**: the shared new-face-kind taxonomy
  the post-pass keys on, the `face_strength_mode` kind→strength map and the
  nested `NONE`/`NEW`/`AFFECTED`/`ALL` mode gate (§8.10.1), and the
  `harden_normals` loop-normal-space writeback — which loops are hardened and to
  what world normal, the long-edge distinction, and the custom-split-normal
  precondition (§8.10.2). No topology change; independent of the patch machine.
- **Per-element bevel weights.** The per-vertex (`bevel_weight_vert`) and per-edge
  (`bevel_weight_edge`) weight customdata layers that scale the effective `offset`
  locally per beveled element. **Documented to implementable depth in §8.7**: the
  two layers, the `use_weights` gate and its asymmetric present-vs-absent defaults
  (`1.0` when gating off, `0.0` when on but the layer is missing, §8.7.2), the
  `effective = resolved · weight` prescale at both `affect` sites (§8.7.3), the
  range / clamp conventions and `clamp_overlap` interaction (§8.7.4), and the
  **segment-count-independence** finding — [W] takes full effect at `segments = 1`
  on the landed §4 / §7.6.2 placement paths, with no dependence on the
  multi-segment vmesh fill (§8.7.5). What remains is **not** an algorithm gap but
  an invocation-path one: the operator slot form hard-wires the gate off, so the
  weight layers are unreachable through it (§8.7.6) — the A/B scaffold is blocked
  on a weight-honouring binding, not on the patch machine.
