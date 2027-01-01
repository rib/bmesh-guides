# 8.3.1 The two vertex families

Cutoff introduces exactly one new family of verts beyond the ring + profile
samples of [P] / [S]:

1. **Ring + profile-chain verts** (from [P] / [S]). The `s` boundverts and the
   `segments − 1` interior strip verts per sector — i.e. each sector's chain
   `P_0 … P_segments` (§8.2.2). These already exist before cutoff runs; cutoff
   consumes them as the *top* edge of its cut faces.
2. **Bottom corner verts** (new in cutoff). One **corner vert** `C_k` per
   boundvert `B_k`, placed *below* the ring. `C_k` sits at `B_k` pushed along a
   **down direction** by a height derived from the local profile (§8.3.3). These
   corner verts form the **bottom ring** the cut faces fold down to.

There is no graded interior grid: between the top profile chains and the bottom
ring there is nothing but the flat cut faces themselves.

## 8.3.2 The faces: one cut face per sector, plus one bottom face

**Precondition: the ring has three or more boundverts.** Everything in this
subsection presupposes `n >= 3`. A **two-boundvert** ring — a valence-3 terminal
(§8.3.0.1) or a two-beveled-edge junction (§8.3.0.3) — gets **no cut face and no
bottom face**, at any `segments`; its two boundary arcs are welded into one shared
chain instead. Cutoff never fires there, and neither does ADJ. Read §8.3.0.3
before implementing the loop below, because the loop's "one cut face per sector"
is precisely what must *not* run at `s == 2`.

Cutoff builds two kinds of face:

<ul markdown>
<li markdown="block">

**Cut face — one per sector (per boundvert `B_k`).** A flat polygon whose
  boundary is, in order: the **first corner vert** `C_k` (under `B_k`), then the
  whole profile chain of that sector `P_0, P_1, …, P_segments` (running from
  `B_k` across to `B_(k+1)`), then the **second corner vert** `C_(k+1)` (under
  `B_(k+1)`), closing back to `C_k`. So a cut face has `segments + 3` corners:
  the `segments + 1` chain points plus the two bottom corner verts. It is the
  flat "fold-down" face for that sector's strip.

  [![The cut face follows C_k → P0 → P1 → P2 → C_(k+1) → C_k. The two top edges meet at P1.](../../assets/illustrations/bevel-cut-face-light.webp)](../../assets/illustrations/bevel-cut-face-light.webp)

  *This schematic isolates one sector from outside, with `P0 = B_k`
  on the right and `P2 = B_(k+1)` on the left. Each inset dot starts
  an arrow along one side of the cut face. At `P1` the walk continues
  straight along the second top edge.*

  <details markdown>
  <summary>Text diagram</summary>

  ```
     one cut face, segments = 2 (chain P0,P1,P2 ; corners C_k, C_(k+1)):

        P0 ------ P1 ------ P2          (top: the sector's profile chain,
        |                    |           P0 = B_k, P2 = B_(k+1))
        |                    |
        C_k ---------------- C_(k+1)    (bottom: the two corner verts)

     boundary walk: C_k → P0 → P1 → P2 → C_(k+1) → back to C_k
     (segments + 3 = 5 corners)
  ```

  </details>

  Consecutive sectors **share** a corner vert: sector `k`'s second corner
  `C_(k+1)` is sector `k+1`'s first corner. So `s` cut faces use `s` corner verts
  in total, one per boundvert, arranged in a bottom ring matching the boundvert
  ring's order.

</li>
<li markdown="block">

**Bottom face — one, over the corner ring.** A single n-gon whose boundary is
  the cycle of all `s` corner verts `C_0, C_1, …, C_(s-1)` in ring order. This is
  the flat polygon "across the junction" that closes the cut from below — the cap
  of the chamfered-off corner.

</li>
</ul>

> **Customdata: both face kinds here are minted *template-less* (§6.6.1.3).**
> Unlike every other fill in this guide, cutoff hands the face-construction step
> **no representative original face**. So a cut face and the bottom face take the
> **layer defaults** on every per-face layer — material slot `0` included — and
> run **no** per-loop interpolation, even though the junction's original faces are
> sitting right there and the ADJ fill (§8.5) at the same junction does use them.
> An explicit `material >= 0` still stamps the slot on top (§6.6 stage 2); nothing
> else on the block is inherited. This is a genuine exception to §6.6.1's
> "every new face inherits its representative's whole block", it is observable
> (bevel a mesh whose faces all use non-zero slots and watch the cut faces come
> out at slot `0`), and reproducing it is required for parity.

The cut faces are wound so each shares its top chain edges with the arriving
strip faces (radial count 2, the manifold join of §5.1 / §7.6.3), and the bottom
face is wound opposite the cut faces along each shared corner-ring edge, exactly
the share-don't-duplicate discipline used for the single-segment patch (§7.6.3).
No edge is minted twice. The cut faces are built before the strips (§6.3.1) and create the
profile-chain edges, which the strips then use. The bottom face uses the corner-ring edges
built by the cut faces.

## 8.3.3 Placing the corner verts (the "down" push)

Each corner vert `C_k` is `B_k` moved along a **down direction** by a **height**.
There is exactly **one** push height, and it takes one of two values depending on
whether the sector's cross-section is the straight chord or a curved profile —
nothing in between. That single binary is also what decides the §8.3.4 collapse;
there is no separate continuous gating magnitude.

- **Down direction.** The two profile strips meeting at `B_k` (the sector before
  it and the sector after it) each have a **profile-plane normal** — and for the
  default circular-arc profile this is *not* the normal of the curved arc-strip
  surface (which is not planar), but the normal of the chain's **mid-plane**: the
  plane through that sector's three control points `start`, `mid`, `end`
  (§8.2.2.1). That mid-plane normal is exactly the one the chain frame already
  carries:

  ```text
     mid_plane_normal(sector) = normalize( normalize(mid − start) × normalize(mid − end) )
  ```

  The down direction is the **cross product of the two adjacent sectors'
  mid-plane normals** — the line along which both strips fold — sign-flipped if
  necessary so it points *into* the solid (its dot with the junction vertex's
  outward surface normal is negative), i.e. downward into the corner rather than
  out of it. That outward normal is the junction vertex's stored normal, not
  recomputed on entry ([`../../BMESH.md`](../../BMESH.md) §11.3).

  **This cross product is used *raw*, not re-normalised to unit length — and that
  is load-bearing, not an oversight.** Each mid-plane normal is already a unit
  vector, so the cross product of the two has magnitude `sin θ`, where `θ` is the
  dihedral angle between the two adjacent mid-planes (equivalently, the angle
  between their normals). That `sin θ` factor is *part of the push distance*: the
  height scalar computed below is multiplied by it. Re-normalising the down
  direction to unit length silently drops the `sin θ` and **over-pushes** every
  corner vert by a factor of `1 / sin θ` — the single most common way to get this
  placement wrong (see the worked valence-6 apex example at the end of this
  subsection, where `sin θ = 0.6614` and the erroneous unit-normalised push lands
  the whole interior ring `~1.51×` too far down and in). Keep the direction vector
  at its natural `sin θ` length; do **not** normalise it.

  The reason this works even though the arc strip is curved: each sector's chain
  was *projected onto its mid-plane* during sampling (§8.2.2.1), so every chain
  vert of that sector actually lies in that single plane — the strip is planar in
  the profile model, and its plane is the mid-plane. The two adjacent mid-planes
  intersect in a line; that line is the fold crease the corner vert slides down.
- **Height — the binary push: full cell diagonal, or zero.** The push distance has
  exactly two possible magnitudes, selected by the sector's profile shape:

  - **Curved profile** (`profile ≠ 0.25`, i.e. superellipse exponent `r ≠ 1`,
    §8.6.1 / §8.6.2). The cross-section is sampled through the unit-square *cell
    map* of §8.2.2.1, and the corner is pushed down by the **full cell diagonal
    depth** — the straight-line span between the cell's two opposite corners, the
    `(0,0)` corner (the arc center, `start + end − mid`) and the `(1,1)` corner
    (the bulge control point, `mid`):

    ```text
       cell_diag(sector) = | mid − (start + end − mid) |
                         = | 2·mid − start − end |
    ```

    where `mid` is the cell's `(1,1)` corner fixed in §8.2.2.1. This magnitude is
    a property of the cell frame alone — the two ring boundverts and the crossed
    beveled edge — and so is **the same for every curved profile**: the circular
    arc, the bulged superellipse, and the near-square corner all push the same
    full diagonal. (It does *not* vary continuously with `profile`; the only thing
    `profile` decides here is the chord-vs-curved branch, below.) The `1/√2` factor
    turns the corner-to-corner *diagonal* span into the perpendicular drop of a
    flat cut. For the default symmetric superellipse the two adjacent diagonals are
    equal, so the push is simply `cell_diag/√2`.

  - **Straight chord** (`profile = 0.25`, exponent `r = 1`, the straight chord
    of §8.6.1/§8.6.2). The cross-section is the plain `start–end` chord and is **not** placed
    through the cell map at all (§8.2.2.1's degenerate-chord branch / §8.6.1's
    `r = 1` chord). There is **no down push**: the push height is **zero**. The
    corner vert is therefore never displaced — it stays *coincident in position*
    with its boundvert `B_k`, at the undisplaced ring position, even though it
    remains a distinct vert.

  So the height is binary: full cell diagonal for any curved profile, exactly zero
  for the straight chord. This is the whole story — there is no profile-dependent
  intermediate height and no separate continuous "bulge" magnitude. (An earlier
  framing introduced a second, profile-dependent height read off the placed interior
  sample to gate the collapse; that is wrong and is dropped. The straight-chord
  versus curved branch *is* the gate, and it is the same branch that sets the push.)

```text
   C_k = B_k + down_dir_k · ((push_before/√2 + push_after/√2) / 2)

   down_dir_k = mid_plane_normal(sector_before)
                × mid_plane_normal(sector_after)
                // RAW cross product — do NOT normalise. Because both operands
                // are unit vectors, |down_dir_k| = sin θ (θ = angle between the
                // two adjacent mid-plane normals); that sin θ is the factor that
                // scales the push. Then flip its sign to point into the corner
                // (dot with v's outward surface normal < 0).

   mid_plane_normal(sector) = normalize( normalize(mid − start)
                                         × normalize(mid − end) )
                      // mid-plane normal of that sector's chain (§8.2.2.1) — this
                      // one IS unit-normalised; only down_dir_k is left raw

   // equivalent explicit form, separating direction from magnitude:
   //   n_dir  = normalize(down_dir_k)                    // unit fold-crease dir
   //   sin_θ  = |mid_plane_normal(before) × mid_plane_normal(after)|
   //   C_k    = B_k + n_dir · sin_θ · ((push_before/√2 + push_after/√2)/2)
   // so the true displacement DISTANCE is
   //   |C_k − B_k| = sin_θ · (push_before/√2 + push_after/√2)/2 ,
   // NOT (push_before/√2 + push_after/√2)/2 on its own.

   // the single binary push height:
   push(sector) = | 2·mid − start − end |   if curved   (profile ≠ 0.25, r ≠ 1)
                = 0                          if straight chord (profile = 0.25, r = 1)
                      // curved: full (0,0)-to-(1,1) cell-diagonal span;
                      //         same magnitude for every curved profile.
                      // chord:  cell map bypassed, no displacement.

   push_before = push(sector_before),  push_after = push(sector_after)
   sector_before = the sector ending at B_k (chain whose end is B_k)
   sector_after  = the sector starting at B_k (chain whose start is B_k)
```

Note `down_dir` and the height are both derived per **boundvert** from the *two*
sectors that meet at it; the resulting `C_k` is shared between the cut face of
`sector_after` (as its `C_k`) and the cut face of `sector_before` (as its
`C_(k+1)`), §8.3.2.

An implementor reads the curved-profile push directly off the cell corners
`(start + end − mid)` and `mid` as fixed in §8.2.2.1, scales it by the junction's
own `sin θ` fold factor (above), and uses zero for the straight chord. The `sin θ`
factor is a property of the junction's *geometry* (the dihedral between adjacent
mid-planes), **not** of the profile, so it is the same for every curved profile at
a given corner. Both the cell-diagonal magnitude and the `sin θ` factor are
therefore profile-independent: at a given corner every curved profile shares the
identical down-direction (the raw cross of the two mid-plane normals — pure
geometry, no profile term) *and* the identical push distance (`sin θ · cell_diag/√2`,
also pure geometry). The pushed corner `C_k` is thus the *same point* for every
curved profile, so the corners of a symmetric 3-way junction land on top of one
another (or fail to) identically across all curved profiles — exactly the
profile-independent coincidence the §8.3.4 collapse tests. That profile-independence
is the *only* invariance claimed here; it is **not** a claim that the push survives
normalising the direction. It does not: §8.3.3.1 shows that dropping the `sin θ`
magnitude (normalising `raw` to unit length) over-pushes by `1/sin θ`, which drives
the corners past the shared apex so the coincidence test fails — the collapse would
wrongly not fire. The over-push is on display at the valence-6 apex ring of
§8.3.3.1, where `sin θ = 0.6614` and normalising the down-direction genuinely
over-pushes by `1/sin θ ≈ 1.512×`, driving the whole corner ring past its shared
apex. The symmetric cube corner, by contrast, is the one place where normalising
happens to be harmless — and for a reason that does *not* generalise. Its three
sector mid-planes lie in the coordinate planes `x = −d`, `y = −d`, `z = −d` at a
uniform offset (§8.2.2.1), so the adjacent sector mid-plane normals are the
mutually-orthogonal edge-axis directions `(±1,0,0)`, `(0,±1,0)`, `(0,0,±1)`. Any
two of those are perpendicular: `cos θ = 0`, `sin θ = 1`, the `1/sin θ` factor is
exactly 1, and normalising the down-direction there *is* a no-op — which is exactly
why removing the normalisation shifts no cube-corner corner vert. (Do not conflate
these mid-plane normals with the boundvert *radial* directions `v→B₀` and `v→B₁`.
Those are the vectors like `(−1,−1,0)/√2` and `(0,−1,−1)/√2` that sit 60° apart
because the cube-corner ring is equilateral; they are *not* the vectors the cross
product folds across, and using them here is the mistake this parenthesis exists to
head off.) So normalising is neither universally harmless — it over-pushes by
`1/sin θ` wherever `sin θ ≠ 1`, as at the valence-6 ring — nor harmful at the cube
corner, where `sin θ = 1`. Keeping the direction un-normalised is load-bearing for
the collapse wherever `sin θ ≠ 1`; only the *profile choice* is never load-bearing.
For the straight chord the
corners are never moved off the ring, so they stay distinct and the collapse cannot
fire. That single chord-vs-curved branch is the only thing
that decides both *how far* a corner slides and *whether* the 3-way junction
collapses.

## 8.3.3.1 Worked example — the valence-6 closed-apex ring (the `1/sin θ` over-push trap)

This is the fixture that exposes the normalise-vs-raw error most cleanly: a
regular hexagonal bipyramid (apex at `(0, 0, 1)`; six rim verts at radius 1 in the
`z = 0` plane, at `0°, 60°, …, 300°`), all six apex spokes beveled at
`offset = 0.25`, `segments = 2`, default round profile (`profile = 0.5`), cutoff
fill. The apex junction is **valence 6**, so its cutoff patch has six sectors and
six corner verts `C_k` forming one interior ring — and that ring is the *only*
part of the whole beveled solid whose placement depends on this subsection (the
terminal fills of §8.3.0.2 — here, at valence-4 rim terminals, fans — are
method-independent and place identically under ADJ and cutoff). The corner ring sits at sector-bisector azimuths `±30°, ±90°, ±150°`.

Take the boundvert `B_k` at azimuth `+30°`. After [P]/[S] have run, its ring
position and the two flanking cell frames are (all oracle-confirmed to `f32`):

```text
   B_k   (+30° boundvert)         = (0.400892, 0.231455, 0.465478)   // r=0.462910, z=0.465478
   sector_after  spans B_k → (edge @ +60°) → B_(k+1) at +90°
   sector_before spans B_(k-1) at −30° → (edge @ 0°) → B_k
```

For `sector_after`, the cell corner `mid` (the foot on the `+60°` beveled edge of
its closest approach to the `start–end` line, §8.2.2.1) and the resulting
mid-plane normal and cell diagonal are:

```text
   mid_after                = (0.233853, 0.405046, 0.532293)
   mid_plane_normal(after)  = (0.353553, 0.612372, −0.707107)      // unit
   cell_diag(after)         = |2·mid − start − end| = 0.188982
   // by the fixture's 6-fold symmetry, sector_before has the same cell_diag
   mid_plane_normal(before) = (0.707107, 0.000000, −0.707107)      // unit
```

The height scalar (the madd coefficient) is the two-sector average:

```text
   length = (cell_diag(after)/√2 + cell_diag(before)/√2) / 2
          = 0.188982 / √2
          = 0.133630
```

Now the fork. The **raw** cross product of the two unit mid-plane normals is

```text
   raw = mid_plane_normal(before) × mid_plane_normal(after)
       = (0.433013, 0.250000, 0.433013)
   |raw| = sin θ = 0.661438
   // cos θ = mid_plane_normal(before) · mid_plane_normal(after) = 0.75
```

Flip it to point into the solid (dot with the apex's outward `+z`-ish normal < 0)
and apply it un-normalised:

```text
   C_k = B_k + raw_flipped · length
       = (0.400892, 0.231455, 0.465478)
         + (−0.433013, −0.250000, −0.433013) · 0.133630
       = (0.343028, 0.198047, 0.407614)          // r = 0.396095, z = 0.407614
```

which is the oracle ring position exactly. The **true push distance** is
`|C_k − B_k| = length · sin θ = 0.133630 · 0.661438 = 0.088388`.

The bug an implementation falls into is normalising `raw` to unit length first:

```text
   n_dir = normalize(raw) = (0.654654, 0.377964, 0.654654)
   C_k'  = B_k + n_dir_flipped · length
         = (0.313410, 0.180948, 0.377997)         // r = 0.361895, z = 0.377997
```

This pushes by the full `length = 0.133630` instead of `length · sin θ`, i.e.
`1/sin θ = 1.5118×` too far along the fold crease. Note the displacement error is
**isotropic** — every component of `C_k' − B_k` is `1/sin θ` times the correct
one, because both forms share the direction `n_dir`. What looks *anisotropic* is
only the ratio of the final *coordinates*, because `C_k = B_k + displacement` adds
the over-scaled displacement to a fixed `B_k` whose radius (0.4629) and height
(0.4655) differ:

```text
   r(C_k')/r(C_k) = 0.361895 / 0.396095 = 0.9137     // xy-radius under by ×0.9137
   z(C_k')/z(C_k) = 0.377997 / 0.407614 = 0.9273     // z-height  under by ×0.9273
```

So a report of "xy under by ×0.9137, z under by ×0.9273, identical across all six
ring verts" is the exact fingerprint of the un-normalised-vs-normalised down
direction — not a wrong reference plane and not a missing profile term. The
direction (`raw` / `n_dir`) is identical in both; only the `sin θ` magnitude factor
is dropped. The correction is a one-line change at the corner-vert placement: use
the raw cross product's own length, or equivalently multiply the height scalar by
`sin θ = |mid_plane_normal(before) × mid_plane_normal(after)|`, before the madd.

## 8.3.4 The 3-way collapse: when the bottom face vanishes — and when it must not

For a **3-way junction** (`s == 3`, the cube-corner case) the three corner verts
**can** land at the same point — the cut faces fold all the way down to a single
apex. When that happens cutoff **omits the bottom face** and welds the three
corner verts into one shared vert: all three cut faces then meet at that single
apex, producing a clean three-sided pyramidal cut with no degenerate zero-area
bottom triangle.

Whether it happens is decided by the **plain geometric coincidence** of the
pushed corner verts — no separate continuous threshold is involved. The collapse
fires exactly when the junction is 3-way and the three corner positions land on
top of one another:

```text
   collapse  ⇔  s == 3
                AND  the three corner positions coincide within ε
```

with `ε` a small length epsilon — the same coincident-vertex tolerance the fill
already uses to decide that two verts share a location (loopmesh uses `1e-4`).
That single coincidence test is sufficient because §8.3.3's push is **binary**:

- For **any curved profile** (`profile ≠ 0.25`, `r ≠ 1`) the corner is pushed by
  the **full cell diagonal**, a constant magnitude. At a symmetric cube corner the
  three pushed corners therefore land on the same point → the test passes → the
  junction collapses to the apex form.
- For the **straight chord** (`profile = 0.25`, `r = 1`) the corners are **never
  pushed** — they stay at their distinct, undisplaced boundvert-ring positions
  (§8.3.3). The three positions do not coincide → the test fails → the collapse is
  **suppressed** and the bottom triangle is built.

So the straight-chord-versus-curved branch of the push *is* the discriminator; the
coincidence test reads it off geometrically without ever computing a bulge
magnitude. There is no regime where a profile "bulges a little" and lands the
corners almost-but-not-quite together: curved profiles all push the same full
diagonal (coincide exactly), and the chord pushes zero (stays apart).

**The non-collapsed flat-chord construction.** When the collapse is suppressed —
either because the straight chord left the corners undisplaced at `s == 3`, or
because `s ≥ 4` where the corner verts generally do not coincide — cutoff builds
the full uncollapsed form of §8.3.2: one **distinct corner vert per boundvert**
plus the **bottom face** over the corner ring. At the straight chord the corner
verts are **never displaced** at all (the push is zero, §8.3.3) — each corner vert
sits *coincident in position* with its own boundvert `B_k`, at the undisplaced ring
position, yet remains a distinct vert. They are not pushed down and then rebuilt;
they are simply placed at the ring and left there. The `s` distinct corner verts
are then closed by the **bottom n-gon** (a **bottom triangle** at `s == 3`).
Relative to the collapsed single-apex form this adds two verts, three edges, and
one face:

```text
   collapsed apex (bulged / circular profile):  one apex vert, no bottom face
   non-collapsed flat chord (s == 3):           three corner verts + bottom triangle

   delta (non-collapsed − collapsed):           +2 V   +3 E   +1 F
```

For the `segments = 2` three-edge cube corner this is exactly the gap the
cross-backend A/B pins: a circular (`profile = 0.5`) or bulged (`profile = 0.7`)
profile collapses to the apex form, while the flat chord (`profile = 0.25`) keeps
three distinct corners plus the bottom triangle — the `+2 V / +3 E / +1 F`
difference between the two canonical results (the bulged form and the flat form
differ by precisely those counts).

This collapse is a **3-way-only** special case — with four or more sectors the
corner verts generally do *not* all coincide, so the bottom face is built
regardless of profile. The coincidence test is fully deterministic for a given fixture,
offset, and profile: it yields either the apex form (one apex, no bottom face) or
the uncollapsed form (`s` corner verts, one bottom n-gon). Those are the only two
outcomes of the *collapse test itself* — but note they are not the only two
outcomes of the cutoff *fill*: an anti-parallel opposite pair pre-empts the cut
faces entirely and re-tiles the corner as an all-quad grid (§8.3.4.1), a branch
that is decided before the collapse test is even reached. Within the ordinary
(non-pipe) fill this determinism is what makes the 3-way cutoff **combinatorially
forced** (§8.3.5).

The `s == 3` here is the **junction's beveled-edge count**, i.e. the number of
cut faces / corner verts at a multi-beveled-edge junction — **not** the disk
valence of a terminal. The collapse code runs only inside the cutoff fill, and the
cutoff fill runs only at a junction (two or more beveled edges meeting, §8.3.0.1).
A valence-3 *terminal* (one beveled edge) never builds cut faces or corner verts
at all, so this collapse test does not apply there: there is no terminal apex to
collapse. In the cube-corner scaffold the apex collapse is decided once, at `v0`,
and the three terminals are closed by the through-strip path with no corner verts
of their own.

## 8.3.4.1 The anti-parallel opposite-pair re-tile (the "pipe" override)

The 3-way collapse above is the *first* way a cutoff ring can stop producing the
ordinary uncollapsed fill of §8.3.2. There is a **second**, independent, and
easily-missed one: when the ring carries an **exactly anti-parallel opposite
pair** of beveled edges — two beveled spokes that are *collinear through* `v`,
their rays out of `v` pointing in exactly opposite directions — cutoff abandons
its per-sector n-gon fill entirely and re-tiles the whole corner as an **all-quad
adjacency grid**. This is not a variant of the cut faces; it is a wholesale
replacement of the fill, and it changes the connectivity at a **fixed** `s` and
`segments` (which is why §8.3.5 below has to be narrowed).

Call the two collinear spokes a **pipe**: viewed edge-on, the beveled edge enters
`v` from one side and leaves collinearly on the other, so the beveled region
sleeves a straight tube passing through `v`. The override fires only for the
compact, planar pipe configurations, under **all three** of the following
conditions:

1. **Ring count is 3 or 4.** The boundvert ring has exactly 3 or 4 members, and
   the junction has 3 or 4 beveled edges. (Larger junctions never take this path —
   at `s ≥ 5` the ordinary uncollapsed cut faces of §8.3.2 are still built, even
   if an anti-parallel pair is present.)
2. **A collinear opposite pair exists.** Among three *consecutive* ring members
   with beveled edges, the first and third have collinear edges — i.e. the
   direction *into* `v` along one equals the direction *out of* `v` along the
   other, to an angular tolerance. This is the anti-parallel pair. The test is
   therefore a ring-**distance-2** one, and it returns the **first** of the three
   consecutive boundverts — which makes the answer depend on where the ring
   starts. That origin is pinned in [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin); read it before
   implementing this condition, because a ring carrying *two* collinear pairs
   (the flat 4-way cross) has both of them exactly anti-parallel, so ring order
   is the entire arbitration and an origin off by one step returns the wrong
   axis. Combined with §7.6.1.2's fact that boundvert `B_k`'s own spoke is its
   sector's *closing* spoke, the test as an index formula is: find the smallest
   `k` such that **all three** of `B_k`, `B_(k+1)`, `B_(k+2)` own a beveled spoke
   *and* the outer two's spokes — `g_(k+1)` and `g_(k+3)` — are collinear; return
   `B_k`, whose axis is `g_(k+1)`.

   **The middle member is a real requirement, not bookkeeping.** `B_(k+1)` must
   own a beveled spoke of its own, even though that spoke's *direction* is never
   tested. A formula stated only as "smallest `k` with `g_(k+1)` and `g_(k+3)`
   collinear" silently drops it and accepts triples the reference declines.

   **And read those `g` subscripts with care: they presume ring index ≡ beveled
   index.** `g_(k+…)` here is shorthand for "the beveled spoke that `B_(k+…)`
   owns", and the two numberings coincide only when *every* ring member owns
   one — which condition 1 does not guarantee, because it bounds the ring count
   and the beveled-edge count **independently** and so admits a 4-member ring on
   a 3-beveled-edge junction (a miter-split ring, §8.9). Implement the search as
   a walk over **ring members**, reading each member's own beveled spoke and
   skipping any triple in which one of the three members has none; do not index a
   separate `g` array by `k`.

   **That admission is about the count only — it is not a route into the pipe
   branch.** Condition 1 lets a miter-split ring *reach* this condition, and the
   predicate's remaining conditions then turn it away every time — but it takes
   **conditions 2 and 3 together** to do so, and an earlier form of this paragraph
   credited the whole of it to condition 2. Condition 2 contributes the collinear
   pair, which cuts the disk walk into two sides. Condition 3 contributes the
   **planarity** that makes each side span *exactly* `180°`: a sector's swept
   angle is measured around the vertex (§8.9.1), and without condition 3 nothing
   holds a side's intervening spokes in the plane through the axis — on the unit
   sphere about `v` the two collinear spokes are **antipodal**, and a chain of
   arcs joining antipodes only satisfies `≥ 180°`, with equality exactly when the
   chain runs along one great circle (i.e. the spokes are coplanar with the axis).
   So a collinear pair at a folded
   or saddle junction would leave a `> 180°` sector perfectly possible. With both
   in force the disk has **no reflex sector** — so the outer miter cannot fire at
   all — and the inner miter has an **even** number of qualifying sectors, so any
   inner miter that *does* fire pushes the ring straight past condition 1's
   `{3, 4}` window (`3 → 5`; `4 → 6` or `4 → 8`) rather than into it. The
   conclusion is unaffected by the re-attribution, because the predicate is a
   **conjunction**: every junction that reaches this branch at all has satisfied
   condition 3 as well. §8.9.8's
   [why a mitered ring is never a pipe ring](08-09-06-counts-and-scope.md#miter-never-pipe) works that out,
   measures it, and records the residuals it leaves (both of them scope on
   condition 3's one-face-per-slot enumeration — a non-manifold spoke, and an open
   fan with a mid-side boundary gap).

   **What dropping the middle-member check costs is the *anchor*, not the
   verdict — and it is not a bogus angle reading either.** The search above is a
   cyclic sweep over candidate starts, so *both* formulas keep looking after a
   triple is declined. Label a 4-member ring `m0 … m3`, with the collinear pair
   owned by `m0` and `m2` and a **miter-minted arc start** (§8.9) — a ring member
   owning no beveled spoke — at `m1`. The naive formula halts at the first
   collinear-reading triple, `(m0, m1, m2)`, and returns `m0`. The reference
   declines that triple on its spokeless middle and sweeps on to `(m2, m3, m0)`,
   whose outer two are that **same** pair — on a 4-member ring `m0` and `m2` sit
   at ring distance 2 in *both* directions, and the collinearity test, orienting
   both directions *through* `v`, is symmetric in the two outer members — so the
   reference returns `m2`. Same pair, same pipe axis line, **different returned
   boundvert**: the naive formula hands the pipe post-pass an anchor two members
   away from the reference's. Whether that anchor difference is observable in the
   resulting fill is **not established here** — nothing in this guide pins how the
   returned boundvert seeds the pipe post-snap (§8.9.8's step 2) — so implement
   the member walk as written rather than reasoning from an assumption that a
   displaced anchor is harmless.

   **Read that as index hygiene inside condition 2, not as the thing that shuts
   the branch.** The shape just used is not offered as a junction the pipe branch
   reaches: by §8.9.8's
   [enumeration](08-09-06-counts-and-scope.md#miter-never-pipe), a mitered ring at a junction satisfying
   conditions 2 **and** 3 has 5, 6 or 8 members, so a 4-member mitered ring
   carrying a genuine collinear pair fails condition **3** — which the member walk
   and the array walk evaluate identically. What keeps a mitered ring out of the
   pipe branch is conditions 1 ∧ 2 ∧ 3, as above.

   **The tolerance is an angle, and it is `EPS_ANG = 2°`** — the same coarse
   angular threshold §7.6.6 and §8.2's meet classification use, not a tight one.
   Build both directions as **unit** vectors oriented *through* `v` — one pointing
   *into* `v` along the first spoke, the other pointing *out of* `v` along the
   third — and accept when the angle between them is below `EPS_ANG`:

   ```text
       dir_in  = normalize(position(v) − position(other_end(g_(k+1))))   // into v
       dir_out = normalize(position(other_end(g_(k+3))) − position(v))   // out of v
       collinear  ⇔  angle(dir_in, dir_out) < EPS_ANG          // EPS_ANG = 2°
   ```

   Note that orienting both directions *through* `v` turns "anti-parallel" into
   "**near-zero** angle", so there is a single near-zero arm and **no** second
   near-180° arm. Testing two *outward* spoke directions for "within `EPS_ANG` of
   180°" is the equivalent formulation; mixing the two conventions — comparing an
   inward direction against an outward one and then testing for 180° — accepts
   exactly the spoke pairs that should be rejected. The `2°` window is generous by
   design: it is the same tolerance that decides whether a meet is degenerate, and
   it lets a hand-modelled near-straight tube take the pipe path.
3. **The incident faces are parallel to the pipe axis.** Every face **at the
   junction** has its normal perpendicular to the common pipe direction — the pipe
   genuinely runs *straight through* a locally flat neighbourhood, rather than
   turning a corner. "At the junction" is the whole face fan of `v`, not just the
   faces flanking the two pipe spokes: a sheared fan whose flanking faces stay
   parallel to the axis while the rest tilt is **declined**, and that reading is
   measured, not inferred. Enumerate the fan by taking each spoke's **forward**
   face in disk order (§7.6.1; the forward face is defined at
   [§7.6.1.2](07-06-00-multi-edge-junction.md#forward-face)), skipping any slot that has none.

   **What that enumeration reaches is one face per spoke — which is the whole
   fan only when the fan is manifold.** On a manifold fan the two descriptions
   coincide exactly: a closed fan's `n` slots yield its `n` faces, once each; an
   open fan's `n` slots yield its `n − 1` faces, once each, the gap slot being
   the one with no forward face. At a **non-manifold** spoke — radial ≥ 3 — they
   part company: that spoke contributes only its *one* recorded forward face, and
   its remaining faces are never tested through it (they are tested only if some
   other spoke happens to record them). That is the reference's behaviour and the
   rule stands as written — but do not "repair" it into a full iteration over
   every face incident to `v`. A full iteration tests strictly more faces and so
   **declines configurations the reference accepts**; it is a divergence, not a
   fix.

   **This condition's tolerance is a different comparison form at a different
   scale, and assuming condition 2's covers it builds the wrong test.** It is not
   an angle: it is a **dot-product magnitude** between two unit vectors, tested
   against `1e-4` — the same tight dot-magnitude window §8.8.2's in-plane leg
   classification uses (and the same numeric scale as §8.3.0.2's
   `dist_to_plane² < 1e-4`):

   ```text
       axis = dir_in from condition 2      // already unit, already oriented
       for each face f in v's fan:
           if |dot(axis, unit_normal(f))| > 1e-4:  DECLINE
   ```

   `1e-4` on a cosine is a deviation from perpendicularity of about **0.0057°** —
   four orders of magnitude tighter than condition 2's `2°`. Two practical
   consequences: (a) a fan that is *visibly* flat but was built by accumulating
   floats will fail this and take the ordinary cutoff path, which is the intended
   conservatism — the pipe re-tile assumes a genuinely constant cross-section, and
   a fan that is only approximately prismatic does not have one; (b) reusing
   `EPS_ANG` here (a `2°` perpendicularity window, `|dot| ≤ 0.035`) accepts
   hundreds of times more configurations than the reference and will fire the pipe
   override on corners that merely turn gently. Use the axis direction condition 2
   already built, not a re-derived one, so the two conditions cannot disagree
   about which way the axis points.

When all three hold, the vertex mesh is built as if `vmesh_method == ADJ` had been
requested: the corner is filled with the rounded **adjacency quad grid** (§8.5),
snapped onto the pipe's profile, rather than sliced flat. The **cut faces and the
bottom face are never created.** The name "cutoff" is, for this one ring shape, a
misnomer — the user asked for cutoff and got the adjacency grid.

**What the re-tile looks like — and the one wrinkle that trips implementors.**
The ordinary cutoff fill for `s` sectors, `segments` segments is `s` cut n-gons
(each `segments + 3` corners when the bottom face is present) plus one bottom
n-gon, meeting at `s` distinct corner verts (§8.3.2). The pipe re-tile discards
all of that and lays a quad grid over the same boundvert ring, welding **new
shared interior "hub" verts** where the sectors meet. The grid has the standard
even/odd central-cap parity of the adjacency fill (§8.2.3, §8.5): an even
`segments` closes on a shared hub vertex, an odd `segments` on a small central
cap.

The connected fill the re-tile produces is **exactly the from-scratch adjacency
grid** for the same ring — same faces, same edges, same connected vertices, **and
the same vertex positions**. (The reason is that *both* routes finish the same way,
not that either of them does nothing. This junction satisfies the pipe conditions,
so a directly-requested `vmesh_method == ADJ` fill takes §8.5.5.5(f.1)'s pipe branch
too — same base grid, same cross-section replant onto the pipe profile — and the two
agree because they run the **same replant**, not because a flat neighbourhood makes
the replant inert. It does not: at a wholly planar junction the replant is a chord
clamp that moves real vertices, worked at [(f.6)'s planar
case](08-05-05-05f6-pipe.md#pipe-replant-planar), and "flat ⇒ the snap is a no-op" is precisely the
mis-inference that section exists to kill. The connected components are
byte-identical.) Were that the whole story, cutoff-on-a-pipe would
be indistinguishable from asking for ADJ directly.

It is *not* the whole story, and the difference is the wrinkle: **the re-tile also
leaves behind a fixed number of loose, wholly-disconnected leftover vertices.**
Because the fill was *requested* as cutoff, the machinery first laid down — per
beveled boundvert — the `segments − 1` interior points of that boundvert's profile
arc as real vertices, *before* the anti-parallel-pair test fired and redirected the
fill to the adjacency grid. The adjacency builder then minted its own fresh
boundary arc and never consumed those pre-placed points. They are not welded into
the grid and not deduplicated against it; they persist in the mesh as **valence-0
verts belonging to no edge and no face**. This is the concrete, count-bearing
rule:

```text
   V(pipe re-tile)  =  V(from-scratch ADJ)  +  (segments − 1) · s
   E(pipe re-tile)  =  E(from-scratch ADJ)                            (unchanged)
   F(pipe re-tile)  =  F(from-scratch ADJ)                            (unchanged)

   where  s = the beveled-edge count at the junction
              (the number of boundverts carrying a beveled edge; 3 or 4 here)
```

So the surplus over a from-scratch ADJ fill is **never** in the connected
structure — that matches ADJ exactly, topology and position. It is entirely the
`(segments − 1) · s` orphan verts. An implementation that builds the ADJ grid and
stops there reproduces `E` and `F` and every *connected* vertex, yet lands `s ·
(segments − 1)` vertices short of the canonical total; the fix is to additionally
mint that many loose verts, not to re-place any connected vertex.

**Where the loose verts sit (why `segments = 2` looks like a weld and `segments ≥
3` does not).** At `segments = 2` each beveled boundvert contributes exactly one
leftover — the single interior arc point, i.e. the profile *midpoint*. The
midpoint of a symmetric profile arc is profile-independent, so the cutoff-minted
midpoint lands *coincident* with the adjacency grid's own mid-edge ring node: the
`s` leftovers appear as `s` duplicate verts sitting exactly on top of `s` ring
nodes. At `segments ≥ 3` a boundvert contributes `segments − 1 ≥ 2` leftovers, and
the interior arc points the cutoff pass sampled differ from the adjacency grid's
own interior samples, so the leftovers sit at their **own distinct positions** and
coincide with nothing. In both regimes they remain loose; only their coincidence
with existing nodes changes, which is why a coincident-vertex scan sees the
`segments = 2` leftovers but not the `segments = 3` ones even though the count rule
`(segments − 1) · s` is identical.

Two ring shapes carry the witnesses:

- **4-way cross (`s == 4`, two perpendicular collinear pairs — a "plus").** The
  fill is a full `segments × segments` quad grid over the ring. At `segments = 2`
  that is a 2×2 block — **4 quads** meeting at **one** shared hub vert; at
  `segments = 3` it is a 3×3 block — **9 quads** over 4 interior hub verts.

  ```text
     ordinary cutoff (s = 4, seg = 2)        pipe re-tile (s = 4, seg = 2), top-down
     — 4 pentagons + 1 bottom quad —         — 4 quads around one hub, PLUS 4 loose —
     (projected side view: only the 2         (all 9 connected nodes lie in-plane;
      front pentagons face the viewer)         P⁺ = ring node with a coincident
                                               loose leftover vert folded onto it)

         P···P···P···P                            P·····P⁺·····P
         :  cut  :  cut :                         :  q  :  q  :
         P  pent P  pent P                        P⁺····H····P⁺   (H = shared hub)
         :   \   |   /   :          ⇒             :  q  :  q  :
         C----C--+--C----C                        P·····P⁺·····P
          bottom quad
     (4 distinct corner verts C, cut          connected fill: 4 corner P + 4 mid-edge
      faces are pentagons — the other          P⁺ + 1 hub H = 9 nodes, 12 edges,
      2 sit behind in this view)               4 quads — identical to a from-scratch
                                               ADJ grid (topology AND position).
                                               leftover: 4 loose verts (not drawn
                                               separately — coincident with P⁺), one
                                               sitting on each mid-edge node P⁺,
                                               wired to nothing.

                                               local node total: 9 connected + 4 loose
                                               = 13. whole mesh: 33 V = 29 (ADJ) + 4
                                               (loose); E = 52 and F = 24 unchanged
                                               from ADJ.
  ```

  At `seg = 3` the same picture gains a ring: the connected fill is the `3 × 3`
  ADJ block (16 connected nodes locally), and the leftover count doubles to
  `(3 − 1) · 4 = 8` loose verts — but now, per the note above, those 8 sit at
  their own distinct cutoff-profile positions rather than on top of the `P⁺`
  ring nodes. Whole mesh: `48 V = 40 (ADJ) + 8 (loose)`, with `E = 72` and
  `F = 33` unchanged from ADJ.

- **3-way pipe (`s == 3`, one collinear pair plus one transverse spoke).** The
  fill is an `s`-quad **wheel** around a shared hub. At `segments = 2` that is
  **3 quads** around one hub vert; at `segments = 3` the odd-parity central cap
  appears as **one central triangle** plus **6 quads**.

**The counts the rule reproduces.** Because the ordinary strip-and-ring geometry
outside the fill is identical either way, the whole-mesh count is the ordinary
outer geometry plus the pipe grid instead of the cutoff fill. The three columns
below are the ordinary (counterfactual) cutoff fill, the from-scratch ADJ fill,
and the pipe re-tile the oracle actually produces; the pipe column is the ADJ
column plus `(segments − 1) · s` loose leftover verts (the count rule above),
with `E` and `F` matching ADJ exactly. On a flat 12-spoke fan with the four spokes
`1/4/7/10` beveled (`offset = 0.2`, default profile — two perpendicular collinear
pairs, so `s == 4`):

| `segments` | ordinary cutoff (n-gon fill) | from-scratch ADJ | pipe re-tile (ADJ + loose) |
|---|---|---|---|
| 2 | 32 V / 56 E / 25 F — 12 tris, 9 quads, **4 pentagons** | 29 V / 52 E / 24 F | **33 V / 52 E / 24 F** = 29 + `1·4` loose |
| 3 | 40 V / 68 E / 29 F — 12 tris, 13 quads, **4 hexagons** | 40 V / 72 E / 33 F | **48 V / 72 E / 33 F** = 40 + `2·4` loose |

and on a 3×3 grid whose centre vertex has its three faced spokes beveled — the
left/right pair collinear through the centre, the third spoke transverse
(`offset = 0.25`, `s == 3`):

| `segments` | ordinary cutoff (n-gon fill) | from-scratch ADJ | pipe re-tile (ADJ + loose) |
|---|---|---|---|
| 2 | 23 V / 36 E / 14 F — pentagons + 1 terminal tri | 21 V / 33 E / 13 F | **24 V / 33 E / 13 F** = 21 + `1·3` loose |
| 3 | 29 V / 45 E / 17 F — hexagons + 1 terminal tri | 29 V / 48 E / 20 F | **35 V / 48 E / 20 F** = 29 + `2·3` loose |

The whole-mesh face makeup of the pipe column matches ADJ: `segments = 2` on the
grid is all quads (13 F), `segments = 3` is 1 tri + 19 quads (20 F — the tri is
the §8.5 odd-parity central cap), and the fan is `12 tris + 12 quads` /
`12 tris + 21 quads`. The only quantity that departs from ADJ is the vertex count,
and it departs by exactly the loose-leftover term:

```text
   pipe − ADJ  =  ( +(segments − 1)·s  V,  0 E,  0 F )
```

so `+4 V / 0 E / 0 F` (fan, `seg 2`), `+8 V / 0 E / 0 F` (fan, `seg 3`),
`+3 V / 0 E / 0 F` (grid, `seg 2`), `+6 V / 0 E / 0 F` (grid, `seg 3`). The `E`
and `F` deltas are **zero** against ADJ — an earlier framing of this override as
a `±E`/`±F` change was measuring against the *ordinary cutoff* baseline, which is
the wrong reference for an implementor whose fill path is ADJ. Measured against
the ADJ fill it actually builds, the override is a pure vertex-count addition.

**Don't confuse the pipe surplus with a wire-spoke surplus.** The grid figures
above are for the *bare* 3×3 grid, whose junction carries exactly its three faced
spokes. A witness that also hangs a **face-less wire spoke** off the same centre
vertex (a fourth, faceless edge — the shape §8.3.0.4 covers) adds that wire's own
**one vertex and one edge** *on top of* the pipe result, in **both** the ADJ and
the pipe columns, because the wire re-attachment is orthogonal to the fill choice.
So a wire-decorated `seg = 2` grid reads `22 V / 34 E / 13 F` from-scratch ADJ and
`25 V / 34 E / 13 F` pipe re-tile — the pipe surplus is still exactly the
`1 · 3 = 3` loose verts (`22 → 25`), and the extra `+1 V / +1 E` over the bare
grid is the wire, not the pipe. This decomposition matters because an
implementation that both (a) skips the `(segments − 1) · s` loose leftovers **and**
(b) drops the wire vertex will land `4` verts short of the wire-decorated oracle
(`21 → 25`) and read it as a single "+4" gap; it is really two independent gaps —
`3` from the pipe override (this section) and `1` from wire re-attachment
(§8.3.0.4) — and they are fixed in different places.

**A subtlety worth pinning: the connected fill is from-scratch ADJ; only the loose
leftovers are extra.** It is tempting to think the pipe re-tile must lay its grid
over the *cutoff*-configured profile (measured from the full profile-cell
diagonal, §8.3.3) and therefore land its connected verts at different positions
than a plain `vmesh_method == ADJ` fill would. On the flat pipe configurations
this override fires in, that is **not** what happens — but the reason is *not* that
flatness makes the snap inert. It is that **both routes take the pipe branch and run the
same replant**: a directly-requested ADJ fill on a ring that meets the pipe conditions
enters §8.5.5.5(f.1)'s pipe branch as well, so both fills lay the same base grid and
apply the same cross-section replant to it, and they agree because the *procedure* is
shared. At a wholly planar junction that replant is a chord clamp that moves real
vertices — worked at [(f.6)'s planar case](08-05-05-05f6-pipe.md#pipe-replant-planar) — so "flat ⇒ the
profile snap changes nothing" is a mis-inference that happens to reach the right
conclusion here for the wrong reason, and breaks the moment it is used to justify
skipping the replant. The connected
component of the pipe re-tile is **byte-identical to a from-scratch ADJ bevel** of
the same ring — same topology *and* same positions. The correct implementation is
therefore to **delegate the connected fill to the ordinary ADJ path** and then
additionally mint the `(segments − 1) · s` loose leftover verts (valence-0, in no
edge and no face) at the CUTOFF profile-arc interior sample points, per beveled
boundvert — see the "Where the loose verts sit" paragraph above; for `segments ≥
3` these do **not** coincide with the ADJ ring nodes — to match the canonical
vertex total. An implementation that
builds ADJ and stops matches `E`, `F`, and every connected vertex but lands
`(segments − 1) · s` verts short; one that instead tries to re-place connected
verts onto a distinct "cutoff profile" drifts positions off the oracle for no
gain. The surplus is orphan verts, not moved verts.

## 8.3.5 When cutoff is combinatorially canonical (strict A/B) — and when it isn't

The cutoff interior is far simpler than the adjacency grid, and in the common
cases it is **fully forced** — there is no implementation freedom in the
connectivity, so two correct cutoff fills are **isomorphic**, not merely
both-valid. This is the regime where strict full-canonical A/B holds (as opposed
to the invariant-only comparison the [V-ADJ] grid needs):

- **3-way junction, collapsed (one apex).** `s == 3` with the corner verts
  coinciding: three cut faces meeting at a single apex vert, no bottom face. The
  connectivity is completely determined — `s` cut faces of `segments + 2` corners
  each (the two distinct bottom corners `C_k ≠ C_(k+1)` of the uncollapsed case
  §8.3.2 degenerate to the one shared apex, so each face loop lists the apex
  exactly once: `apex → P_0 … P_segments → apex`), sharing one apex. Forced ⇒
  strict A/B.
- **`s`-way junction, uncollapsed (bottom face present) — *and no anti-parallel
  opposite pair*.** Each sector gets one cut face; the corner ring is closed by one
  bottom n-gon. The connectivity is then determined by `s` and `segments` (no
  interior triangulation choice — the cut faces and the single bottom face are
  n-gons, not triangulated grids). Forced ⇒ strict A/B, *provided* the comparison
  tolerates the n-gon bottom face as a single face rather than expecting a
  particular triangulation.

  **The carve-out — connectivity is *not* a function of `s` and `segments`
  alone.** The clause above holds only when the ring carries no exactly
  anti-parallel opposite pair. When it does (and `s ∈ {3, 4}` with the pipe
  conditions of §8.3.4.1 met), the same `s` and the same `segments` produce a
  *different* connectivity: the all-quad adjacency grid, not the n-gon cut faces.
  So two rings that agree on `s` and `segments` can differ in fill, and "forced by
  `s` and `segments`" is false in general. The fill is still forced — it is a
  deterministic function of the ring *geometry* (whether a collinear opposite pair
  is present, which the pipe test reads off) — just not of the `(s, segments)`
  pair. The strict A/B still holds for both branches — on the flat pipe the grid
  is **forced**: the locally flat neighbourhood (condition 3, §8.3.4.1) removes
  the cubic-subdivision position freedom that makes a *general* ADJ grid
  invariant-only, and the fill is a plain all-quad grid (with at most one
  determined central triangle at odd parity) that carries no triangulation choice,
  so strict full-canonical A/B applies to the pipe branch even where a general ADJ
  grid needs invariant-only. It is only the *predictor* "same counts ⇒ same fill"
  that fails. See §8.3.4.1 for the override and its
  reproduced counts.

Where cutoff is **not** strictly canonical:

- **Non-sharp miters combined with cutoff.** Cutoff is only well-defined with the
  default sharp outer miter; combining it with `PATCH` / `ARC` miters is not a
  supported combination (the down-direction derivation degenerates at miter
  profiles). A scaffold must keep `miter_outer == SHARP` (the default).
- **Custom profiles whose interior sampling is non-unique.** With a custom
  profile the interior strip-vert spacing is an [S] concern; cutoff inherits
  whatever chain [S] produced, so any [S] non-determinism propagates. The default
  superellipse profile samples deterministically (even-chord, which on the
  circular arc is even angle), so the default-profile cutoff is **combinatorially** forced — but note
  that "forced connectivity" does **not** mean "[P]-only positions": the default
  chain's interior *positions* are arc samples [S] produces (§8.3.6), so the
  *position* half of the strict A/B still requires [S]. Forced topology, [S]-fixed
  positions.

For the first cycle ([P] + [S] + [V-CUT]) the strict-A/B driver is the **3-way
cube corner at the default profile** — pinned by the A/B scaffold
`bevel_edge_multisegment_cutoff_three_edge_junction_cube_corner` (with its
contrast `bevel_edge_multisegment_cutoff_differs_from_adj_three_edge_junction_cube_corner`):
`s == 3`, default superellipse, sharp miter, so the interior is forced and the
*full* canonical form (topology + position) pins it against the `bms_bevel`
oracle — no boundary-ring-only or invariant-only comparison is needed at this
case. The position half of that strict comparison, however, can only pass once
[S]'s arc sampling places the interior chain vert; a straight-subdivided
candidate matches the *topology* but lands the chain vert in the wrong position
bucket and fails the equality (§8.3.6).

## 8.3.6 The [S] dependency the default-profile cutoff carries

This subsection records, in one place, the dependency the rest of §8.3 leans on:
**default-profile cutoff is not implementable from [P] alone — it consumes [S].**

The reasoning chain:

1. Cutoff's cut faces span each sector's profile chain `P_0 … P_segments`
   (§8.3.2), adopting the chain verts as their top edges. Cutoff places **none**
   of those chain verts itself.
2. The chain endpoints (`P_0`, `P_segments`) are ring boundverts — placed by [P]
   (§8.2.1). The chain *interior* (`P_1 … P_(segments−1)`) is placed by [S]
   (§8.2.2).
3. For the **default profile** (`profile = 0.5`, the circular-arc superellipse),
   the interior samples lie on a **circular arc**, spaced by equal arc-angle —
   **not** on a straight chord. (The spacing rule [S] actually applies is equal
   **chord**, §8.6.4; the circle is one of the four exponents at which equal
   chord, equal angle and equal arc coincide, which is the only reason "equal
   arc-angle" is a correct description here. Do **not** carry it to a
   non-default `profile` — see §8.6.4's even-chord blockquote.) At
   `segments = 2` the lone interior sample is the
   arc's 45° point (≈ `(0.707, 0.707)` in the profile cell), ≈ `0.21` of a cell
   away from the straight midpoint (§8.2.2). That gap is far above the
   position-bucket tolerance the canonical form uses, so the arc sample and the
   straight midpoint are *different* positions to the A/B comparison.
4. Therefore a candidate that straight-subdivided the chord would match the cutoff
   **topology** (the connectivity is [P]-driven and forced) but land every cut
   face's interior boundary in the wrong **position** bucket, failing the strict
   position A/B at `segments = 2`.

The only regime where cutoff genuinely *is* [P]-only is the **flat straight-line
profile** (`profile = 0.25`), whose cross-section degenerates to a straight chord
and whose interior spacing *is* an even straight subdivision [P] could compute
without [S]. That is a special case, not the default, and not the scaffolded
case. The scaffold
(`bevel_edge_multisegment_cutoff_three_edge_junction_cube_corner`) drives the
**default** superellipse, so its strict position A/B is only satisfiable with [S]
in hand.

**[S] for `segments = 2`, default profile, is small but real.** The full [S]
stage is the even-chord superellipse solver (an iterative chord-equalisation
for general `profile`); but for the **circular-arc default** there is a
closed-form shortcut — the samples are pure angle spacing, sample `k` at angle
`θ_k = k · (π/2) / segments` on the quarter arc, giving the **cell coordinate**

```text
   (u_k, v_k) = (sin θ_k, cos θ_k)
```

then mapped into 3-D through the now-fully-specified cell frame of §8.2.2.1 —
`cell_to_3d(u_k, v_k)` followed by the edge-direction projection onto the
mid-plane. So an implementer targeting only the default profile at `segments = 2`
needs just that one-line circular sample (`(sin θ, cos θ)` at `θ = π/4 ≈ (0.707,
0.707)`) fed through §8.2.2.1's `cell_to_3d` + projection — not the general
iterative solver, and not a [P] chord-midpoint. The general-`profile` even-chord
solve and the custom-curve sampling are the rest of the [S] stage, and they are
**documented in §8.6** — this subsection is the default-profile shortcut into
them, not a deferral of them.

**Consequence for the dependency DAG.** The prerequisite decomposition
(`bevel_vmesh.md`) previously listed [V-CUT] as depending on **[P] only**. That is
correct only for the degenerate flat profile. For the default profile — the
profile the matrix's strict-position A/B at `segments = 2` exercises — **[V-CUT]
depends on [P] *and* [S]**, where [S] is, at minimum, the circular-arc sample for
the default. The DAG annotation and the matrix rows are corrected accordingly.
