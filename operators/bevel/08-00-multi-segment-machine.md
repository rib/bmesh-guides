# 8. The multi-segment machine (and the remaining forward stubs)

This chapter began as a bare list of parts this guide did **not** specify, and
carried a heading that said so. Nearly all of that list is now distilled here to
implementable depth, and each bullet in §8.4 says which section does it. **Three**
residuals still say "forward stub" instead — `clamp_overlap`'s edge-bevel
collision geometry, `offset_type`'s edge-bevel / multi-segment interaction, and
the per-side `offset_l` / `offset_r` split (§7.6.7) — and §8.4 names all three up
front so they are not left to be discovered bullet by bullet. (On the parity side
they show as the deliberate *scoping* of the `clamp_overlap` and `offset_type`
rows to the single-segment vertex-bevel regime — the latter's note naming the
`offset_l` / `offset_r` split among what it defers — rather than as rows of their
own.) The list is kept in its original shape so an implementor reading the
foundational case can still see the boundary of what is pinned — it is now a map,
not a backlog.

## 8.1 The multi-segment vmesh-patch machine — sub-stage map

Most of the remaining stubs (multi-segment, `vmesh_method`, profile, miters,
`loop_slide`, multi-segment flag propagation, bevel weights) are **not
independent features** — they are facets of one construction: the
**vertex-mesh patch** that fills a beveled corner when `segments ≥ 2`. At one
segment that corner is a single flat patch face (§5 for vertex bevel, §7.6.3 for
the edge-bevel junction); at `segments ≥ 2` it becomes a subdivided grid of new
verts and faces blending the rounded profile strips arriving along each beveled
edge. The single-segment patch is the `seg == 1` degenerate of this machine.

That machine, its distill-vs-crate decisions, and the order its sub-stages must
be implemented in are **decomposed** in the parity dashboard's prerequisite file
(the dependency DAG and per-stage testing-tier analysis live there, since they
are tracking concerns rather than algorithm prose). The first cycle of that DAG —
**[P]** placement and the **[V-CUT]** cutoff fill — is distilled to implementable
depth in §8.2 / §8.3 below, and every later sub-stage has since followed it; each
bullet names the section that carries it. The sub-stages, in dependency order,
are:

- **[P] Multi-segment boundvert placement** — an *extension* of the landed
  single-segment meet-point (§7.6.2): the same per-sector pairwise offset-line
  meet, now placing the `segments ≥ 2` boundvert ring. **Not** a new solver. The
  ring is the patch boundary everything else stands on. **Distilled in §8.2.**
- **[S] Profile sampling** — the `profile` / `profile_type` cross-section: a
  superellipse sampled at `seg + 1` even-**chord** parameters along each strip,
  or a custom curve sampled by a different rule (even in Bézier *parameter*, not
  by chord equalisation at all — see §8.6.3.1). Invisible at one segment. **Distilled in §8.6** (the
  superellipse family, the `profile → r` exponent map, `custom_profile`, and the
  even-chord sampler, reducing to the §8.3.6 circular default).
- **[V-ADJ] / [V-CUT] vmesh fill (`vmesh_method`)** — tile the patch interior:
  `ADJ` is the default subdivided adjacency grid; `CUTOFF` is a flat cut across
  the junction. Both build on [P]; **both also consume [S]** for the default
  profile (cutoff adopts the same arc-sampled profile chain the grid does, §8.2.2
  / §8.3) — [V-CUT] is *not* [P]-only except at the degenerate flat (straight-chord)
  profile. **[V-CUT] distilled in §8.3; [V-ADJ] distilled for the forced
  `segments = 2` 3-way (cube-corner) case in §8.5, the larger-`segments` cube
  corner in §8.5.5.1–§8.5.5.4, and the general non-symmetric / general-valence
  relaxation grid in §8.5.5.5, and the curved / square / square-in / pipe profile
  grid variants in §8.5.5.5(f)** — the [V-ADJ] fill is distilled in full, including
  the square (parallel-offset) grid's arc- and patch-sector centreline seeds, i.e.
  its interaction with the outer miter (§8.5.5.5(f.5)'s arc/patch seed-input
  resolution).
- **[M] Miters (`miter_outer` / `miter_inner` / `spread`)** — reshape the
  boundverts and patch at reflex / non-reflex junctions (`SHARP` / `PATCH` /
  `ARC`). Reuses the [P] meet-point; reshapes the [V-\*] fill. **Distilled in
  §8.9** (the reflex/non-reflex classification, the outer-miter boundvert
  additions + neighbour-plane repositioning, the inner-miter arc start + `spread`,
  the miter profile at the run's own `profile` exponent, and the per-sector count
  deltas).
- **[L] `loop_slide`** — a placement preference on [P]: bias the boundvert
  toward sliding along existing edge directions rather than enforcing strictly
  even offsets at the junction. (Distinct from the per-side `offset_l` /
  `offset_r` offset split, which is its own §8 concern.) **Distilled in §8.8**
  (the silhouette-leg firing condition, the meet-on-the-leg placement, and the
  segment-count-independence finding — [L] takes full effect at `segments = 1`
  on the landed §7.6.2 junction meet-point, no vmesh fill required).
- **[W] Per-element bevel weights** — per-vert / per-edge weight layers scaling
  the effective `offset` that feeds [P]; orthogonal to the fill, and (per §8.7.5)
  fully realised at `segments = 1` on the landed placement paths. **Distilled in
  §8.7.**
- **[F] Multi-segment `mark_seam` / `mark_sharp`** — the §6.7 flag propagation
  extended so each bridged span becomes a *run* of profile-segment edges across
  the [V-\*] fill. **Distilled in §6.7.5** (the two strip edge classes, mechanism
  (1) on the two outer longitudinal edges, and mechanism (2)'s outermost-ring gap
  bridging over the profile chain); the **[M] miter-crossing** case is distilled
  to implementable depth for the single-face reflex miter (§6.7.5.4 cases (1)–(3))
  and the multi-face reflex miter (§6.7.5.4 case (4)) — the key result being that a
  miter's fill chain is a **corner run** and inherits the flag under the
  unconditional §6.7.1.1 AND, not under `mark_seam` / `mark_sharp`.

These seven named sub-stages ([P], [S], [V-ADJ]/[V-CUT], [M], [L], [W], [F])
are exactly the facets of the patch machine. The §8 coverage list below is a
*superset*: it also carries bullets that are **independent of the patch machine**
— `offset_type` ≠ `OFFSET` (a per-edge slide-distance re-measure, §4.3),
`clamp_overlap` (a global offset-shrink guard), and `harden_normals` /
`face_strength_mode` (purely shading, computed after the topology is fixed — the
post-pass distilled in §8.10). Those three close on their own and are not blocked
on the patch machine. (`material` used to sit in this list as a fourth; it no
longer does. §6.6's two-stage value rule is segment-count-independent by
construction, and §6.6.1 / §6.6.1.3 / §6.6.2 now answer the *donor* question for
every §8 fill this guide distils — the multi-segment profile strip, the ADJ grid,
the CUTOFF fill, the centre n-gon, and both miter fills. Nothing about `material`
is blocked on the patch machine or on anything else.) A pragmatic first cycle is
**[P] + [S] + [V-CUT]** (placement, profile chord-sampling, plus the simpler
cutoff fill, canonical → strict A/B at the default profile) before the harder
adjacency-grid relaxation [V-ADJ]. Note this is **[P] + [S] + [V-CUT]**, not
[P] + [V-CUT] alone: §8.2.2 establishes that the default-profile cutoff consumes
[S]'s chord-spaced interior samples, so [S] is a genuine dependency of the cutoff
fill at the default profile, not only of the adjacency grid.

The next subsections distil **[P] multi-segment boundvert placement** (§8.2),
the **[V-CUT] cutoff fill** (§8.3, with the **[S] dependency** it carries in
§8.3.6), the **[V-ADJ] adjacency-grid fill** for the forced `segments = 2`
3-way (cube-corner) case (§8.5), and the **full [S] profile sampler** — the
general superellipse cross-section, the `profile → r` exponent map,
`custom_profile`, and the even-chord spacing (§8.6), **[W] per-element
bevel weights** (§8.7, the offset prescale that is realised at `segments = 1`
independent of the fill), and **[L] `loop_slide`** (§8.8, the silhouette-leg
boundvert slide that is likewise realised at `segments = 1` on the landed
junction meet-point). The larger-`segments` cube corner and the **general
non-symmetric / general-valence [V-ADJ] relaxation grid** are now distilled too
(§8.5.5.1–§8.5.5.5, profile-grid variants included, §8.5.5.5(f)). [M] miters,
the last patch-machine sub-stage to be a forward stub in the bullet list, is
distilled in §8.9, and §8.4's miter bullet now says so rather than deferring; [F]
multi-segment flag propagation is now distilled in §6.7.5, including both the
single-face reflex miter-crossing (§6.7.5.4 cases (1)–(3)) and the multi-face
reflex miter-crossing (§6.7.5.4 case (4)) — with the miter fill chain's
corner-run inheritance (§6.7.1.1(a′)) as the load-bearing rule.
