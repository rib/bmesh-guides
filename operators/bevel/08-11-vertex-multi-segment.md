# 8.11 Vertex-mode multi-segment: ring, profile, and fill routing

Sections 3–6 built the **single-segment** vertex bevel (`affect == VERTICES`,
`segments == 1`): a flat chamfer whose boundary is the §4 slide ring and whose
cap is a single fan. The multi-segment machine of §8.1–§8.9 was then developed for
the **edge** bevel, where the boundary is the §7.6 pairwise-meet ring and each
profile runs *across a beveled edge*. A `segments ≥ 2` **vertex** bevel reuses most
of that machine — the [S] sampler (§8.6), the [V-ADJ] adjacency grid (§8.5), the
even/odd parity (§8.2.3) — but differs from the edge case in three specific places.
This subsection pins those three so a vertex corner with `segments ≥ 2` can be
built from the guide alone. Only fact **(b)** is load-bearing; **(a)** and **(c)**
are short routing pins.

Throughout, `v` is the original vertex being beveled and `s` is its **disk
valence** — the number of edges incident to `v`, all of which are "beveled" in the
sense that vertex bevel rounds *every* incident edge's arrival at `v`.

## 8.11.1 (a) The ring is the §4 slide ring, unchanged by `segments`

The boundvert ring of a multi-segment vertex bevel is the **same ring as the
single-segment case**: exactly one boundvert per incident edge, each placed by the
§4 slide — `offset` measured along that edge away from `v` (re-measured by
`offset_type` per §4.3). `segments` does **not** change the ring: it neither adds
nor moves boundverts, so the ring is `s` verts at any segment count, ordered by
disk order (§5.1).

This is the vertex-mode analogue of the edge-mode statement in §8.2.1 ("the ring is
the §7.6 ring, unchanged"), but the two rings are different objects and it is worth
keeping them apart:

- The **edge-mode** ring (§7.6.2, §8.2.1) is the **pairwise-meet** ring: each
  boundvert is where two neighbouring beveled edges' offset lines meet, an *in-face*
  point that is generally on no single edge. Its segment-independence is §8.2.1's
  claim.
- The **vertex-mode** ring (§4) is the **slide** ring: each boundvert sits *on* its
  own incident edge, at slide distance `offset`. Its segment-independence is this
  subsection's claim.

Both rings carry the central-vertex parity of §8.2.3 / §4.2 — even `segments` welds
a central cap vertex over `v`, odd `segments` straddles the corner without one — but
that is an interior-fill property; the ring itself stays `s` verts either way.

## 8.11.2 (b) The profile is unconditionally `mid = corner vertex`, `projection_dir = 0`

This is the one fact a vertex-mode implementation cannot infer from the edge-mode
§8.2 material, and getting it wrong yields the right topology at the wrong
positions — flat facets where BMesh emits a rounded profile.

**The edge-mode profile setup does not apply.** §8.2.2.1 builds each profile cell
from three control points `start`, `end`, `mid`, where `mid` is the *foot on the
beveled edge* `E` of the closest-approach between `E`'s line and the `start–end`
line, and the finished sample is *projected along the edge direction* (`projection_dir`
initialised to `edge_dir`) onto the mid-plane. In vertex mode **there is no beveled
edge running across the sector**: a sector spans the gap between two boundverts that
sit on two *different* incident edges of `v`, and nothing runs between them to be a
foot for `mid` or a direction for the projection. Both of the edge-mode inputs are
absent.

**The vertex-mode profile is the tier-1 degenerate-`mid` form, promoted to primary.**
For every sector of a vertex bevel, unconditionally:

```text
   mid            = v.position          (the original corner vertex itself)
   projection_dir = 0                    (no projection: sample = raw = cell_to_3d(u, v))
```

Each profile arc is therefore a superellipse (§8.6) that runs from `start = B_k` to
`end = B_(k+1)` and **bulges toward `v`** — `v = mid` is the cell's `(1, 1)`
bulge-**control** corner, so the arc curves toward it but never reaches it:

```text
   start = B_k   →   (interior samples bulge toward v)   →   end = B_(k+1)
```

with the cell frame built exactly as §8.2.2.1 states but with `mid = v`:

```text
   a_axis = v − start        b_axis = v − end        origin = start + end − v
   sample = cell_to_3d(u, w) = origin + u·a_axis + w·b_axis      (NO projection step)
```

This is precisely §8.2.2.1's **tier-1** rescue (`mid := v.position`) — but in vertex
mode it is not a *rescue* triggered by a near-collinear closest-approach `mid`; it is the
**primary and only** profile form. There is no tier-0 edge-foot `mid` to try first
(no edge), and — unlike the edge-mode tier-1 rescue, which switches
`projection_dir := mid_plane_normal` and drops samples orthogonally into the rescued
plane — vertex mode uses **`projection_dir = 0`**, i.e. *no projection at all*: the raw
`cell_to_3d(u, w)` point is the finished sample. The arc simply bulges toward `v` in
the plane the two incident edges span at that sector, which is the surface the cap
must blend into.

**Do not read `projection_dir = 0` as §8.2.2.1's tier-3 collapse.** This is the trap.
In §8.2.2.1 a **tier-3 collapsed** profile also zeroes the projection setup, but the
zeroing there is one facet of a *bundle*: a collapsed profile is additionally flagged
**linear**, its `mid` is set to the plain **midpoint** of `start–end`, and its
interior is the **even straight subdivision of the chord** — the cell map is *not
used at all* (§8.2.2.1, "Collapse (`Mid::Collapsed`) means a straight chord"). Vertex
mode deliberately breaks that biconditional. Here `projection_dir = 0` travels
**alone**:

- the profile is **NOT** flagged linear;
- `mid = v` is **off the chord** (the `(1, 1)` bulge-control corner of the cell), not
  the chord midpoint;
- the **cell map IS used** — samples are `cell_to_3d(u, w)` through the frame built
  above, so the interior bulge is genuinely non-linear;
- **only the projection *step* is skipped** — everything else the collapse would also
  strip out stays in force.

An implementer who reuses edge-mode's natural `projection_dir == 0 ⟹ treat as a
linear chord` short-circuit here would misclassify the vertex profile and emit
exactly the flat facets this subsection warns against. So the two `projection_dir =
0` states must be distinguished by *how they arose*, never by the zero alone.

The states are, as it happens, **numerically identical in sample position** — the raw
`cell_to_3d(u, w)` point already lies in the sector's mid-plane, so an orthogonal
projection into that plane would be a no-op, and skipping the projection changes
nothing about *where* the sample lands. The distinction is therefore **not** about the
sampled coordinates; it is purely about **gating**. In edge mode, `projection_dir = 0`
is the machine-checkable signature the two downstream overrides key on (the terminal
far-end snap and the weld override, §8.2.2.1 / §8.3.0.3): each returns immediately on a
zero `projection_dir`. (Edge mode has a *third* producer of that zero besides tier 3 —
the miter arc start of [§8.9.5.4(a)](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) — so the caution below is
not a vertex-mode peculiarity; §8.2.2.1's
[signature box](08-02-02-01-profile-cell.md#zero-projection-dir-signature) collects all three.) In vertex mode
those overrides never fire in the first place
(there is no terminal beveled edge to snap, no weld pair to reconcile), so the zero
`projection_dir` is inert as a gate too — but it is inert because the override *sites*
do not exist, not because the profile has collapsed. Treat the zero here as "no
projection to perform", never as "profile has degenerated to a chord".

```
   one vertex-mode sector's profile arc (segments = 3 → 4 samples P0..P3):

                          v = mid
                         /|\        cell (1,1) corner: the bulge CONTROL
                        / | \       point. The arc bulges TOWARD v but
                 P1 _.-*  |  *-._ P2   never reaches it.
                   /      |      \
      P0 = start  *       |       *  P3 = end
      = B_k        \      |      /   = B_(k+1)
                    \     |     /
                     \    |    /
                      \   |   /
                       \  |  /
                        \ | /
                         \|/
                          o  origin = start + end − v
                             (cell (0,0) corner, opposite v)

   Samples:  P0 = start = B_k        P3 = end = B_(k+1)
             P1, P2  interior, on the superellipse P0 → P1 → P2 → P3,
                     bulging TOWARD v — NOT the straight B_k—B_(k+1) chord.

   Cell corners:  (0,1) = start = B_k = P0     (1,1) = v = mid
                  (0,0) = origin = start+end−v  (1,0) = end = B_(k+1) = P3

   B_k lies on one incident edge of v, B_(k+1) on the next; the arc curves
   toward v in the plane those two edges span.
```

**The failure mode if this is missed.** An implementation that reaches for the
edge-mode §8.2 path in vertex mode finds no beveled edge, computes a `mid` on the
`start–end` line (or degenerate to the chord midpoint), gets a **collinear**
`start`–`mid`–`end` with **no bulge**, and falls straight to a **linear chord**
profile. The interior samples then land on the straight `B_k → B_(k+1)` segment
instead of bulging toward `v`. The resulting cap has the **correct connectivity**
— same vert/edge/face counts, same incidence — but **flat facets** where BMesh has a
rounded profile: a *position-only* divergence that a topology-only canonical form
would miss (see the canonical-form note in §9). The fix is exactly the pin above:
`mid = v`, `projection_dir = 0`, unconditionally.

## 8.11.3 (c) Vertex mode is always the [V-ADJ] adjacency grid

Two routing choices that the edge-mode machine makes are **inert** in vertex mode:

- **`vmesh_method` (ADJ vs CUTOFF) does not apply.** Cutoff (§8.3) is an
  edge-bevel fill — it flattens each beveled edge's strip into cut faces and a
  bottom ring/apex. A vertex bevel has no such strips, so **CUTOFF is never used**;
  the cap is **always** built by the [V-ADJ] adjacency grid (§8.5). An
  implementation may treat `vmesh_method` as ignored whenever `affect == VERTICES`.
- **The tri-corner special case never fires.** §8.5.1's cube-corner construction is
  gated on **`affect == EDGES`** (it is an edge-bevel construction that maps a
  canonical unit octant into the corner). Seen from the vertex side, that gate is
  always *false*: even a valence-3 vertex bevel of a cube corner — the very shape
  the tri-corner path was designed around — does **not** take the closed-form
  tri-corner snap. It routes to the **general fullness grid** of §8.5.5.5, like any
  other vertex-mode cap.

So the vertex-mode fill is uniform: **always the [V-ADJ] fill, always the §8.5.5.5
general grid**, regardless of valence, regardless of how cube-like the corner is.
There is no valence-3 fast path on the vertex side.

## 8.11.4 Stage [VV] — assembling a vertex-mode multi-segment cap

Putting (a)–(c) together, a `segments ≥ 2` vertex bevel cap is built in five stages.
The construction is uniform across valence (valence-3 and higher), the default
circular profile, and `segments ≥ 3`; the even/odd parity of §8.2.3 is the only
branch inside it.

1. **Ring.** Slide-place one boundvert per incident edge (§4 / §4.3), giving an
   `s`-vert ring in disk order (§5.1). This is stage (a): the ring is
   segment-independent.

2. **Profile chains.** For each consecutive boundvert pair `(B_k, B_(k+1))`, build
   the profile cell with `mid = v` and `projection_dir = 0` (stage (b)) and sample
   `segments + 1` points along the superellipse (§8.6 sampler for the active
   `profile` exponent), pinning sample `0` to `B_k` and sample `segments` to
   `B_(k+1)`. The `segments − 1` interior samples bulge toward `v`. These chains are
   the fixed **boundary** the interior fill must interpolate.

3. **Control net.** Assemble the general `s`-sided coarse control net of
   §8.5.5.5(a): an `s`-quad pinwheel with the boundverts as coarse corners
   `(i, 0, 0)`, each sector's `segments = 2` mid-chain sample as the coarse mid-edge
   `(i, 0, 1)`, and one shared central control vertex `(0, 1, 1)` over the corner.
   (No cube-corner octant net — stage (c).) For `profile_type = CUSTOM` that
   mid-chain sample is a profile read at resolution `m = 2` and takes
   §8.6.3.1(4).4's branch — `target[1]` at `segments == 2`, the strided
   `doubled[doubled_resolution / 2]` at every `segments ≥ 3` — not the two-segment
   chain unconditionally.

4. **Centre seed.** Place the central control vertex by the fullness blend of
   §8.5.5.5(b): `centre = centroid + fullness · (v − centroid)`, where `centroid` is
   the mean of the `s` boundverts and `fullness` is the tabulated fit constant for
   the active profile exponent and `segments` parity (§8.5.5.5(b); the fit itself
   is §8.5.5.5(f), law **F3**, which runs past `1` for `profile > 0.5`). The even/odd parity (§8.2.3, §8.5.5.5(e)) decides whether the
   cap closes on a **welded central apex** (even `segments`) or a **central polygon**
   (odd `segments`).

5. **Subdivide–relax–resample.** Refine the coarse net to the target resolution by
   the finite subdivision-relaxation stencil of §8.5.5.5(c)/(d), holding the stage-2
   profile chains fixed on the boundary and resampling the relaxed interior onto the
   profile surface. The output is the interior cap verts and the fill faces of the
   patch.

Stages 1–2 are vertex-mode-specific (the §4 ring and the `mid = v` / `projection_dir =
0` profile); stages 3–5 are the shared §8.5.5.5 general-grid machine, entered
unconditionally because of stage (c). An implementor who has the §8.5.5.5 grid and
the §8.6 sampler in hand needs only the stage-1 ring and the stage-2 profile pin to
complete the vertex-mode cap.

**Customdata on the cap.** Stages 1–5 place the cap's *positions*; the per-vertex and
per-loop customdata of the new cap verts follow §5.2. The boundverts and profile verts
take the §5.2.4 blends (isomorphism-invariant, hard-pinnable), and the **welded central
apex** of an even-`segments` cap takes the deterministic edge-linear snap named in
**§5.2.4.1** — snap to the last-visited sector's boundvert edge, blend along it — whose
`t` and candidate values that subsection works for the cube corner.
