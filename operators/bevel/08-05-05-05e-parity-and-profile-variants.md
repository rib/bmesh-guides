# 8.5.5.5(e)–(f.5) Centre parity and the profile-grid variants

**(e) Even/odd centre parity, generalised to valence `s`.** §8.5.5.4's cube-corner
parity generalises by the *same* mechanism across `s` sectors:

```text
   even segments (welded apex)          odd segments (central s-gon)

       one shared centre vertex             no centre vertex;
       — the extraordinary point,           the innermost ring is a cycle
       all s innermost sector rings         of s seam verts surrounding the
       meet it directly, no central         hole, closed by ONE central
       face.                                s-gon face (triangle s=3, quad
                                            s=4, pentagon s=5, …).
```

- **Even `segments`** → the `s` sectors' innermost samples coincide at the single
  welded centre vertex (the fullness-placed extraordinary point carried through
  subdivision); **no central face**, every grid face a quad.
- **Odd `segments`** → no sample lands on the centre; the innermost ring is `s`
  seam verts closed by **one central `s`-gon** (the centre face's verts are the
  per-sector innermost samples, and its position averages them). All other grid
  faces stay quads.

The boundvert ring stays `s` verts regardless of parity; only the interior centre
differs. Unlike the cube corner, the welded apex / central polygon position is
*not* a sphere point — it descends from the fullness centre and the subdivision
limit (and, on the even resample path, from the input grid's centre).

<a id="emitted-boundary"></a>

**The emitted boundary — resampled, and *not* snapped.** The general fill
runs the §8.2.2.1.1 chord-fraction boundary resample on **every** ring-edge chain,
exactly as the tri-corner fill does — the resample is a property of the [V-ADJ]
boundary emission, not of any one corner shape. What the general fill does **not**
have is the §8.5.5.3 superellipsoid snap: there is no closed-form sphere here (that
is the whole reason (b)'s fullness blend exists). So step 4 of §8.2.2.1.1 is
skipped and the emitted rim is the **bare chord point** — it lies on a chord of the
source polyline and therefore sits *strictly inside* the profile curve, at cell
radius `< 1`.

**Read "on a chord of the source polyline" as the `j*_rim = 0` case**, which is
every ring below and every well-conditioned ring generally. The rim is the `j = 0`
row of §8.5.5.5(d)'s [two-axis read](08-05-05-05d-non-power-of-two.md#two-axis-kernel), and that row coincides with
a chord of the source polyline exactly when the neighbouring sector's source table
does not saturate ([`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate)); when it does, the rim
lies on a chord of an *interior row* of the relaxed net instead — still inside the
curve, still emitted unsnapped, but no longer on the profile chain. Nothing else in
this part changes under that scope; the "resampled, and not snapped" claim, the
measurements, and the pin are all unaffected.

That inward offset is **not** a defect and **not** a Tier-2 free choice: it is the
oracle's own emission, and it is what makes the rim of the general cap coincide
with the arriving edge strips, which are resampled by the same rule. Concretely,
on the valence-4 `square_pyramid_tall` apex at `offset = 0.3` (a symmetric,
equal-offset, non-tri-corner ring — it fails §8.5.1 on **valence alone**):

```text
   segments = 3   emitted interior sample: cell radius 0.98299  (inside the curve)
                  distance to the raw even-angle sample ....... 4.877e-3
                  distance to the bare chord resample ......... 1.56e-7   <- the oracle
                  distance to resample-then-curve-snap ........ 4.878e-3
   segments = 5   emitted interior sample: cell radius 0.99537
                  distance to the bare chord resample ......... 2.2e-7    <- the oracle
   segments = 4   no resample runs at all (gate part (i)): emitted == raw
```

So an implementation that emits the **raw** even-angle chain on a general cap at
`segments = 3` is ≈490 position quanta off the oracle on every interior rim
sample — **≈61×** the ≤8-quantum Tier-2 interior band of
§8.5.5.7, and *invisible* to the invariants-only comparison that section licenses
(the raw sample and the resampled one are both plausible rim points; only their
arc position differs). Pinned by
`adj_cap_rim_general_ring_emits_the_bare_resample_unsnapped`.

The three-way summary an implementor should code the gate from. **The "emitted rim
lies…" column is stated at `j*_rim = 0`** — the ordinary case; where the
neighbouring sector's source table saturates, substitute "on a chord of the relaxed
net's row `j*_rim`" for "on a source chord" throughout, and the snap column is
unchanged ([`#rim-j-coordinate`](08-05-05-05d-non-power-of-two.md#rim-j-coordinate)):

| cap | resample (§8.2.2.1.1 steps 1–3) | snap (§8.5.5.3 / step 4) | emitted rim lies… |
|---|---|---|---|
| §8.5.1 closed-form tri-corner | yes | **yes** | on the superellipsoid, at a shifted arc angle |
| §8.5.5.5 general ring (incl. every outer-miter cap, §8.9.5.3) | yes | **no** | inside the profile curve, on a source chord |
| either, at `segments ∈ {4, 8, 16, …}` | identity (source == target): no chord resample runs | **tri-corner: identity on the rim.** The snap still *runs* (it is a grid-level step and still moves the interior); it merely leaves the rim where it is, because a raw power-of-two sample is already on the curve. Read "identity", **not** "skipped". **General: no snap exists** — there is nothing to run (no superellipsoid), so this is genuinely "skipped", not an identity | on the profile curve, at the raw even-angle sample |

**(f) The profile-grid variants — non-circular exponents, square / square-in, and
the pipe.** Everything above assumed the *smooth* cap: a subdivision grid whose rim
is a superellipse arc and whose interior relaxes. Three things that assumption
hides, and this part pins all three:

1. the exponent `r` is a **dispatch key**, not just a curve shape — four exponent
   values (`line`, `circle`, `square`, `square-in`) are *snapped to exactly* and
   then compared for **equality** downstream, so getting the snap wrong silently
   routes the whole junction to the wrong fill;
2. at a **cube corner**, the grid is not built in world space at all — every member
   of the tri-corner family (smooth, square, square-in alike) is built in the **unit
   octant** and mapped to the corner once, at the end. For the smooth member that
   means a coarse-centre pre-scale the circular case never reveals (its pre-scale is
   invisible to a radial projection) and a *superellipsoid* snap whose form depends on
   `r`; the two square members skip both and are closed-form;
3. `fullness` — the general ring's only free scalar — has a **piecewise law** with
   four branches and hard-coded regression coefficients (§8.5.5.5(b) states its
   *role*; this part states its *value*).

<a id="adj-dispatch"></a>

**(f.1) The [V-ADJ] fill dispatch — which grid runs.** Every variant shares the
`(i, j, k)` sector indexing of (a) and the boundvert ring of §8.2.1; they differ
only in how the interior is placed. Test **in this order** — the order is
load-bearing, because a junction can satisfy more than one predicate (a square
profile at a pipe corner satisfies both the square and pipe tests, and the square
grid wins):

```text
   1. r == EXP_SQUARE  and  beveled-edge count >= 3  and  segments EVEN
      and  not a custom profile
        -> the planar parallel-offset grid                     (f.5, general ring)

   2. the junction passes the PIPE test
        -> the grid step 4 would have built, post-snapped to the pipe profile  (f.6)

   3. valence 3  and  the tri-corner test FIRES (§8.5.1, EDGE bevel only)
        -> the tri-corner family, itself dispatched on the exponent:
               r == EXP_SQUARE     -> the closed-form three-square grid  (f.5)
               r == EXP_SQUARE_IN  -> the square-in chain layout, which the
                                      degenerate weld then consumes      (f.4a)
               otherwise           -> the smooth unit-octant grid        (f.2)
      (vertex bevel never reaches step 3 — the tri-corner test refuses it — so a
       vertex-mode square-in corner takes step 4's general grid instead: (f.4b))

   4. otherwise
        -> the general fullness grid of (a)-(e), seeded by fullness      (f.3)
           ...but this branch is NOT unconditionally the (a)-(e) grid: it re-tests
           the corner first, and
               valence 3  and  tri-corner test NOT REFUSED  and  r != EXP_SQUARE_IN
                 -> back into the tri-corner family above (same exponent dispatch,
                    minus the square-in case, which this shortcut excludes)
```

The **exponent is a dispatch key here, not just a curve shape** — step 3 is a
three-way branch on `r`, and steps 1 and 4 gate on it as well. All of these compare
`r` for **exact float equality** against the snapped values of §8.6.2, which is what
that snap exists for; see (f.1a).

**Steps 1 and 3 are edge-bevel only; the affect mode is part of the dispatch.**
The tri-corner test of §8.5.1 (step 3's gate, and step 4's re-test) **refuses a
vertex-mode bevel outright** — `affect == VERTICES` returns the same hard *refused*
verdict a custom profile does, before any geometry is examined (see (f.1)'s
three-valued predicate below). Step 1 likewise fires only for the square exponent
under edge bevel. So at a **vertex-mode** valence-3 corner *no* exponent takes the
tri-corner family: every profile — the smooth band, the two square sentinels, and
square-in among them — falls through to **step 4's general fullness grid**, because
step 4's internal shortcut back into the tri-corner family also honours the refusal.
This matters most for square-in, whose edge-mode closed form (the (f.4a) weld) is a
*different object* from what vertex mode builds; (f.4) now splits the two. Read step
3's `r == EXP_SQUARE_IN -> weld` row as **edge-mode only**, and never let a
vertex-mode square-in corner reach it.

Four subtleties, all easy to get backwards:

- **The tri-corner family is not one grid.** Reaching step 3 does *not* mean the
  smooth octant grid of (f.2) runs: at a square exponent the construction is (f.5)'s
  three closed-form flat unit squares (no subdivision, no snap), and at square-in it
  is (f.4a)'s chain layout. An implementation that codes step 3 as "build the octant
  grid" silently builds a *smooth* cap at `r = 1e4` — a different object from three
  flat squares, and one whose numerics are dubious besides (see (f.2)'s snap).
- **…but the flat chamfer is not one of the exceptions.** `r == 1.0` is *not* a
  closed-form arm of step 3: it falls through to `otherwise` and builds the smooth
  octant grid like any other curved exponent, merely with a degenerate target
  surface (the plane `u_x + u_y + u_z = 1`). Only the two *square* sentinels leave
  the grid. This is A/B-verified against BMesh at the cube corner — the
  `flat_chamfer` arms of §8.5.5.8 — so resist the symmetry argument that a flat
  profile "obviously" deserves a planar closed form here the way it does in the
  general ring's `fullness` law (F2, (f.3)).
- **Square-in's behaviour is *affect-mode split*, and only the edge-mode arm is the
  weld.** Under **edge** bevel a valence-3 square-in corner that passes the tri-corner
  gate routes *through* the tri-corner branch, and what it builds is the **weld**, not
  a discarded grid: the chain layout of (f.4a) is what step 3 constructs for it (in
  octant coordinates, then affinely mapped to the corner like any other tri-corner
  grid), and the weld then reads that layout and emits the corner's faces directly —
  nothing smooth is built and thrown away, and the corner has **no interior grid at
  all**. Under **vertex** bevel the tri-corner gate refuses the corner (see above), so
  square-in falls to step 4's **general fullness grid** and *does* get a full interior
  grid — the square-in profile only shapes its boundary ring and pushes its centre
  inward (a negative `fullness`); the topology is the ordinary general grid. That
  vertex-mode grid is (f.4b). So "route square-in to the general grid" is **wrong in
  edge mode** (it would invent an interior the weld deletes) and **exactly right in
  vertex mode**. The dispatch already encodes this: don't collapse the two arms.
- **The tri-corner predicate is three-valued** — *fires* / *doesn't apply* /
  *refused* — and the two negative answers are **not** interchangeable.
  *Refused* means any of: **the bevel is in vertex mode** (`affect == VERTICES`) or
  **the profile is custom** — both are unconditional refusals checked *first*, before
  any offset or dihedral is looked at, so a vertex-mode corner is refused no matter
  how perfectly orthonormal it is; **unequal offsets** — and read this one
  carefully, because it is not *unconditionally* the symmetric "all beveled offsets
  agree" test it looks like: every *beveled* spoke's **left** offset at `v` is
  compared against a **single reference value, the left offset of whichever spoke
  sits in slot 0 of [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin) step 2's
  spoke array**, beveled or not, and an unbeveled spoke carries offset **zero**.
  The test is `|left_offset(spoke) − left_offset(slot 0)| ≤ 1e-6` for each beveled
  spoke: absolute, inclusive, single precision (§8.5.1 states which offset values
  are read). Implement it as written, not as "all beveled offsets pairwise equal":

  ```rust
  let reference = left_offset_at(v, spokes[0]);      // 0.0 if spokes[0] is unbeveled
  let unequal = spokes.iter()
      .filter(|spoke| spoke.is_beveled())
      .any(|spoke| (left_offset_at(v, *spoke) - reference).abs() > 1e-6);
  if unequal { return TriCorner::Refused; }
  ```

  Slot 0 is fully determined, so this is predictable rather than arbitrary: on a
  **closed, unreversed** junction slot 0 always holds a beveled spoke (the seed is
  the first beveled spoke in the stored scan, with no radial-1 spoke to outrank it),
  the test *does* collapse to the symmetric reading, and a partially beveled closed
  junction passes. The refusal bites only when slot 0 holds an **unbeveled** spoke —
  i.e. at an **open fan** whose radial-1 seed is unbeveled, or when the aggregate
  winding vote **reverses** the array and moves the seed to the last slot. This is
  the gate (f.5)'s even-`n` weld reachability
  ([box](#even-n-weld-reachability)) has to clear, and that box works a closed
  partially-beveled junction that clears it; an edge whose
  signed face angle folds past roughly `3π/4` (**135°**, not a right angle — the
  corner is allowed to be a good deal sharper than orthonormal before the
  construction gives up); an **in-plane edge count mismatch** — counting an edge as
  in-plane when its signed face angle is within `π/4` of flat, the count must come to
  exactly `edge count − 3`, so a junction with four edges must have exactly one flat
  passenger, and a junction whose non-corner edges are *not* flat is refused (an edge
  with **no** dihedral to measure — boundary or non-manifold — reads as a fold of
  exactly `0` and so occupies one of these in-plane slots; see §8.5.1's
  [no-dihedral box](08-05-00-adj-fill.md#tri-corner-no-dihedral)); or a total-angle deficit — the signed
  dihedral angles' sum `Σ`, compared as `| |Σ| − 3·π/2 | ≤ tol` with `tol = π/4`,
  tightening to `π/16` **only at the outward-square exponent** (§8.5.1's
  [total-angle](08-05-00-adj-fill.md#tri-corner-total-angle) and [tolerance](08-05-00-adj-fill.md#tri-corner-tolerance)
  boxes: the target is matched against the *magnitude* of the signed sum, and
  `EXP_SQUARE_IN` is **not** "a square exponent" for the tolerance clause).
  A refusal sends the junction to the general grid —
  and, crucially, is the one answer step 4's internal shortcut also honours.
  *Doesn't apply* means the ring is a valid three-sector octant but the junction
  carries extra unbeveled in-plane edges, so the *edge* count exceeds three. That
  answer still lands on the **tri-corner** family, via step 4's shortcut: the
  construction only ever reads the three boundverts and `v`, and an in-plane
  passenger edge changes neither. Collapsing the two negatives into one boolean and
  sending "doesn't apply" to the general grid is a silent divergence on exactly the
  fixtures that carry an in-plane edge through the corner.
- **A custom profile never takes the tri-corner family at all.** The predicate
  refuses it outright (the superellipsoid snap has no meaning for a hand-drawn
  curve), and step 1 excludes it too — so a custom profile always lands on the
  general fullness grid, or on the pipe post-pass over it.

Also: the **outward**-square profile tightens the tri-corner test's own total-angle
tolerance — `|Σ|` must sit within `π/16` of the `3·π/2` an orthonormal corner
carries, versus `π/4` for every other exponent. An outward-square profile is far
less forgiving of a corner that is only *approximately* orthonormal, because its
grid is three flat planes that would visibly kink.

**Read "square exponent" narrowly here.** This tolerance clause names
`EXP_SQUARE` and **only** `EXP_SQUARE` — the *inward* square `EXP_SQUARE_IN`
(`r = 0`, `profile = 0`) keeps the ordinary `π/4` window. That is deliberately
*not* the same reading as the **dispatch** clauses above, which name both square
sentinels and route them to different fills; do not carry the dispatch's two-way
square distinction into the tolerance, and do not carry the tolerance's one-way
reading into the dispatch. The practical consequence is (f.4a)'s weld gate, which
runs at `EXP_SQUARE_IN` and therefore admits on the **smooth `π/4`** window —
§8.5.1's [tolerance box](08-05-00-adj-fill.md#tri-corner-tolerance) tabulates both evaluation sites
and all three routes into them.

<a id="exponent-dispatch-key"></a>

**(f.1a) Why the exponent snap has to be exact.** The snap itself — its four
distinguished exponents, its gates, and its tolerance windows — is stated once, in
§8.6.2 ("Discrete snapping near the special exponents"), and is not restated here.
What (f) adds is the **consequence**:

- the [V-ADJ] dispatch above compares `r` for **equality** at four gates spread over
  three of its steps (`== EXP_SQUARE` in steps 1 and 3, `== EXP_SQUARE_IN` in steps 3
  and 4);
- the `fullness` law of (f.3) keys two of its four branches on `r == 1.0` and
  `r == 2.0`, again by equality;
- the snap of (f.2) branches on `r == 2.0` versus the square exponents versus
  everything else.

So the snap is not a cosmetic tidy-up of a float — it is the **only** thing that
makes those equalities reachable, and an implementation that keeps `r` as the raw
logarithm silently routes every junction down the "genuinely curved" path, losing
the circular fast path, the flat-chamfer `fullness = 0`, and both square grids at
once. Snap once, at parameter-resolution time; compare with `==` thereafter.

Everything *between* the snapped values — `profile ∈ (0.25, 0.5)` and
`(0.5, 0.95)` — is a genuinely curved exponent, and is exactly the case (f.2)
covers. The worked driver of §8.5.5.8 sits at `profile = 0.7`, i.e.
`r = 3.886716…`.

<a id="octant-grid"></a>

**(f.2) The cube-corner grid at a general exponent — build in the unit octant.**
§8.5.5.3 gave the circular cube corner a world-space sphere to snap onto and a
closed-form apex. Neither survives a general `r`: there is no sphere, and fitting
one through the ring is meaningless. The construction the oracle actually runs
never needed the sphere — **it builds the entire grid in the unit octant**, in the
canonical frame where the three boundverts are the unit axis points, and maps the
finished grid to the corner **once**, at the end, by the affine `unit_to_corner`
map §8.5.2 already defines. Everything in between — profile chains, control net,
subdivision, resample, and the snap — happens in octant coordinates, where the
target surface is the *unit* superellipsoid `u_x^r + u_y^r + u_z^r = 1`.

That reframing is the whole trick, and it is worth stating as a rule: **the
circular sphere-fit is an optimisation of a special case, not the algorithm.** A
`loopmesh` implementation that fits a circumsphere through the ring + chain verts
and projects onto it reproduces the circular corner, but has no generalisation; the
octant construction below reproduces every *smooth* exponent, circular included.

**Scope.** This is the tri-corner family's *smooth* member — the `otherwise` arm of
(f.1) step 3, i.e. every `r` that is neither `EXP_SQUARE` nor `EXP_SQUARE_IN`
(circle and the genuinely curved band). The two square exponents take (f.5)'s and
(f.4a)'s closed forms from the same branch and never build this grid; don't read the
steps below as running at `r = 1e4`.

The map (from §8.5.2, restated in the form this part needs):

```text
   unit_to_corner : R³ -> R³        affine, sends
       (1,0,0) -> B_0        (0,1,0) -> B_1        (0,0,1) -> B_2
       (1,1,1) -> v                                            (the original corner)

   // its linear columns and translation, from the three boundverts and v:
   col_0 = ( B_0 - B_1 - B_2 + v) / 2
   col_1 = (-B_0 + B_1 - B_2 + v) / 2
   col_2 = (-B_0 - B_1 + B_2 + v) / 2
   t     = ( B_0 + B_1 + B_2 - v) / 2
```

For the orthonormal equal-offset cube corner this is a similarity — a permutation
of the world axes scaled by `offset`, with `t = c` (the §8.5.5.3 sphere centre). So
octant coordinates and "world coordinates measured from `c` in units of `offset`"
coincide up to an axis relabelling, which is why the worked oracle of §8.5.5.8 can
quote both.

The four construction steps, all in octant coordinates:

```text
   1. COARSE NET (segments = 2, three sectors)
        corners (i,0,0)  = e_0, e_1, e_2                 // the unit axis points
        mids    (i,0,1)  = the sector's seg-2 profile sample
        centre  (0,1,1)  = sqrt(1/3)·(1,1,1) · PRESCALE(r, segments)

   2. SUBDIVIDE   — the (c) stencil, doubling until segments >= target
   3. RESAMPLE    — the (d) kernel, if the doubled resolution overshoots
   4. SNAP        — EVERY grid vert (interior AND rim) onto the unit superellipsoid
```

**Step 1's sector mids.** Each sector is one quarter of the octant boundary — the
plane arc from `e_i` to `e_{i+1}` bulging toward the unit-square corner
`e_i + e_{i+1}` (that corner is the arc's `mid` control point, and it is the
image of `v` under the sector's own unit-square map). The mid is the **`segments = 2`
sample** of that quarter-superellipse. For the symmetric superellipse this has a
closed form and needs no sampler:

```text
   mid_i  =  m · (e_i + e_{i+1}),        m = 2^(-1/r)
```

— the point where the two in-plane coordinates are equal, which is the halfway
sample of an even-chord parametrisation by symmetry. (`r = 2` gives
`m = 1/√2 = 0.70711`, the 45° arc point §8.5.2 already names; `r = 3.886716` gives
`m = 0.83666`.) Note that this is the **raw coarse mid** of the "the centre stencil
consumes the *raw coarse* profile mids" paragraph above — it feeds the stencil, and
is not what the rim is emitted as.

<a id="prescale"></a>

**Step 1's PRESCALE — the coarse centre is not on the surface.** The coarse centre
starts at the octant body-diagonal unit vector `√⅓·(1,1,1) ≈ (0.57735, 0.57735,
0.57735)` and is then multiplied by a **scalar that depends on the exponent band**:

```text
   PRESCALE(r, segments):
       if segments <= 2:   return 1.0        // no subdivision runs; see below
       if r > 1.5:         return 1.4        // "bulging" band  (circle, curved-out, square)
       if r < 0.75:        return 0.6        // "hollow"  band  (curved-in, square-in)
       otherwise:          return 1.0        // the near-linear band, 0.75 <= r <= 1.5
```

Three things about this constant, each of which an implementation gets wrong by
default:

- **It is a *seed* scale, not a position.** The coarse centre is deliberately
  pushed *off* the superellipsoid — `1.4·√⅓ ≈ 0.808` per axis, well outside the
  unit surface for `r = 2`. Its job is to bias the **subdivision** (step 2), whose
  smoothing would otherwise pull the whole cap in too far; the final snap (step 4)
  puts the centre itself back on the surface regardless. So the pre-scale is
  *invisible in the apex* and *visible in the ring of interior verts around it*.
  That is exactly why it is easy to miss: a circular-corner implementation that
  omits it still lands the apex on the sphere and still passes an
  apex-and-membership check, while every interior vert one ring out is displaced.
- **Its effect on the apex is nil, by construction.** Step 4's snap is a *radial*
  projection (below), and radial projection is scale-invariant: `snap(1.4·u) =
  snap(u)`. So the welded apex has the closed form of (f.2's apex rule) whatever the
  pre-scale is. Do not "verify" the pre-scale by checking the apex.
- **The `segments ≤ 2` guard is not cosmetic.** At `segments = 2` the coarse net
  *is* the target grid — no subdivision round runs at all on this path (contrast the
  *general* ring, which always subdivides at least once, per the blockquote after
  (d)) — so the centre is snapped straight from its seed and the scale would be a
  pure no-op. The guard makes that explicit rather than accidental.

The band thresholds `1.5` and `0.75` are **not** `r = 2` and `r = 1`: the circular
exponent sits comfortably inside the "bulging" band, so **the circular cube corner
at `segments ≥ 3` pre-scales by `1.4` too**. A circular implementation that never
noticed the pre-scale has been silently absorbing its interior error into the
cube corner's Tier-2 band (§8.5.5.6 — the *general ring*'s band is §8.5.5.7); at a
curved exponent the same omission is larger and no longer free.

The whole rule — the two scales, the two thresholds, and the `segments ≤ 2` guard —
is **A/B-verified against BMesh at the cube corner**, by the strict cross-backend
arms listed at the end of §8.5.5.8 (the `profile = 0.7` family straddles the
bulging band, `profile = 0.3` and `profile = 0.25` the near-linear one, and each
family's `segments = 2` arm the guard). Code it as written; it is not a conjecture
about what the oracle does.

<a id="superellipsoid-snap"></a>

**Step 4's SNAP — a projection with three branches, not one formula.** Every grid
vert, interior and rim alike, is projected onto the target surface **along its own
ray from the octant origin**. It is tempting to write that as a single `r`-norm
normalisation and be done; **do not** — the rule genuinely branches on the exponent,
and the branches are not each other's special cases:

```text
   snap_to_profile_surface(u, r, land_on_corner):

     BRANCH C   r == EXP_CIRCLE (== 2.0 exactly)
                return u / ‖u‖₂                       // plain normalise. NO clamp.

     BRANCH S   r == EXP_SQUARE  or  r == EXP_SQUARE_IN        // 2-D only; u_z == 0
                a = (min(1, max(0, u_x)), min(1, max(0, u_y)))
                square:     push a onto the nearer of the walls x == 1, y == 1
                            (and onto BOTH — the square's corner — if `land_on_corner`)
                square-in:  push a onto the nearer of the walls x == 0, y == 0
                            (and onto BOTH if `land_on_corner`)
                return a

     BRANCH R   everything else (the genuinely curved band)
                a = (max(u_x, 0), max(u_y, 0), max(u_z, 0))    // clamp into the octant
                return a / ‖a‖_r ,   ‖a‖_r = (a_x^r + a_y^r + a_z^r)^(1/r)
```

Why each branch is load-bearing, in the order an implementation gets them wrong:

- **Branch C is *unclamped*, and that is observable.** Subdivision can push an
  interior vert slightly negative in one octant coordinate (the smoothing overshoots
  past a sector seam). Branch R must fold such a vert onto the seam plane — a
  negative number raised to a fractional power is `NaN`, so the clamp there is a
  *necessity of the general exponent*, not a shared step. Branch C has no such
  necessity: a plain normalise handles a small negative component fine, and it
  **keeps the sign**, leaving the vert a hair outside its sector rather than exactly
  on the seam. Unifying the two — clamping before the `r = 2` normalise — moves those
  verts, and the circular corner's positions are already A/B-pinned against BMesh.
  Branch C *is* §8.5.5.3's `c + R·normalize(p − c)` read in octant coordinates; branch
  R is *not* its generalisation at `r = 2` down to the last bit, only in the interior
  of the octant where the clamp is inert.
- **Branch S is not a limit of branch R.** At `EXP_SQUARE` the exponent is the
  sentinel `1e4`: `a_x^r` overflows or flushes to zero in `f32` for essentially every
  argument, so the closed form of branch R is numerically dead there — which is why
  the square case is an **axis snap**, expressed in the *clamped unit square*, not a
  norm at all. It is also strictly **2-D**: the only caller that reaches it is the
  pipe post-pass (f.6), which snaps in a plane, and (f.1) step 3 keeps a square
  exponent away from this 3-D path entirely by handing it to (f.5)/(f.4a).
- **`land_on_corner` only exists for branch S.** It is the "land on the corner of the
  square, not on the nearer wall" override that (f.6) needs; branches C and R ignore
  it. See (f.6) for exactly which verts set it.
- **A vert already on the surface is a fixed point** in every branch, so the snap is
  safe to apply to the boundverts and to any rim sample that happens to be exact. On
  this path it is applied to all of them unconditionally. *In exact arithmetic* — see
  the next bullet, which is the one exception and it is not a small one.
- **Branch R is ill-conditioned for `r < 1`, in a coordinate that is near zero.** The
  `r`-norm's `t ↦ t^r` is a violent expansion of small `t` when `r` is small:
  `(10⁻⁷)^{0.35} ≈ 3.5·10⁻³`. So a coordinate that *should* be zero but carries a
  rounding of relative size `ε` pulls the whole snapped point inward by
  `(1 + ε^r)^{1/r} − 1 ≈ ε^r / r` — percent-level at a deep-concave exponent, from a
  one-ulp input. On the 3-D grid paths every coordinate is either a genuine `O(1)` octant
  coordinate or a **literal** zero the construction wrote, and this never bites. It bites
  on the (f.6) pipe replant, whose third coordinate and whose corner-coincident in-plane
  coordinate are **mathematically zero but arrive as the residue of a solve** — the
  distinction that matters is not "is this coordinate zero?" but "was it *written* as
  zero or *computed* to be zero?", because only the second carries a rounding for `t ↦
  t^r` to amplify. The full account, with the magnitude table and the rule for
  budgeting it, is [(f.6.2)](08-05-05-05f6-pipe.md#pipe-replant-conditioning).

Branch R is still worth recognising for what it is — **the superellipsoid is the
unit ball of the `r`-norm**, and the snap is normalisation in that norm — as long as
the recognition doesn't tempt you into collapsing the three branches into one.
(Evaluating it as written also loses precision when one coordinate dominates;
dividing through by the leading coordinate before taking the powers, i.e. computing
`u_x' = (1 + (u_y/u_x)^r + (u_z/u_x)^r)^(-1/r)` and scaling the other two by
`u_x'/u_x`, keeps the intermediate magnitudes near `1`. The two agree in exact
arithmetic; only the second survives `f32` at large `r`.)

**The welded apex, in closed form for any `r`.** The apex sits on the body diagonal,
so `snap(√⅓·(1,1,1)·anything)` collapses to a single number:

```text
   apex_octant = 3^(-1/r) · (1, 1, 1)              // even `segments`, cube corner

     r = 1.000000  -> 0.333333 · (1,1,1)           // profile = 0.25, the flat chamfer plane
     r = 1.151433  -> 0.385147 · (1,1,1)           // profile = 0.3
     r = 2.000000  -> 0.577350 · (1,1,1)           // = 1/√3, the §8.5.5.3 sphere apex
     r = 3.886716  -> 0.753778 · (1,1,1)           // profile = 0.7
     r -> infinity -> 1.000000 · (1,1,1)           // the LIMIT: the apex tends to v
                                                   //   (a continuity check, not a path
                                                   //    -- see the note below)
```

The apex is a pure function of `r`, rising monotonically from `1/3` (the flat
chamfer's plane through the three boundverts) toward `1` — the original vertex `v`
itself — as `r` grows. This **generalises §8.5.5.3's apex rule**: that rule's
`c + R·normalize(v − c)` is `3^(-1/2)` in disguise.

> **The `r → ∞` row is a *limit*, not a path.** `3^(-1/r) → 1` says the smooth grid's
> apex tends to `v` as the profile squares off, and both square constructions do put
> a vert exactly at `v`: (f.5)'s three flat unit squares weld there on even `n`, and
> (f.5)'s parallel-offset ring grid's innermost vert on even `n` is `v` exactly. But
> the smooth grid **never actually runs at `EXP_SQUARE`** — (f.1) step 3 diverts it —
> so the limit is not a path *this* construction ever takes. Which of the two square
> constructions a given junction takes is (f.1)'s business: step 1 claims every
> square junction with **`s ≥ 3` beveled edges** and even `segments` for the
> parallel-offset grid, and the three-flat-squares weld is what is left — reachable,
> rarely, on an `n = 3` ring with `s ≠ 3` through step 4's shortcut, per (f.5)'s
> [reachability box](#even-n-weld-reachability). So read the last row as a continuity
> check on the family — the constructions agree in the limit — and **not** as "here
> is what the square cube corner does": the square cube corner has three beveled
> edges and takes step 1.

The **odd**-`segments` cube corner has no apex vertex — the innermost ring is three
seam verts closed by a central triangle (§8.5.5.4), and their positions come out of
the resample, not a closed form. §8.5.5.8 tabulates them for the worked driver.

<a id="fullness-law"></a>

**(f.3) The `fullness` law, in full.** §8.5.5.5(b) fixed what `fullness` *does*.
This is what it *is*. It is computed **once per bevel operation** (not per junction:
it depends only on the profile and the global segment count), and only when
`segments > 1`. Four branches, tested in this order:

```text
   fullness(profile_type, r, profile, n = segments):

     F1.  profile_type == CUSTOM:
              fullness = (1 / (2·n)) · SUM over i in 0 ..= n-1  of  (x_i + y_i)

     F2.  r == 1.0 (LINE):                fullness = 0.0                  // exact
          r == 2.0 (CIRCLE) and 1 <= n <= 11:
              fullness = CIRCLE_TABLE[n]

     F3.  otherwise:                      // curved r, square, square-in,
                                          // AND circle at n >= 12
              n even:  fullness = 2.4506 · profile - 0.0000030 · n - 0.6266
              n odd:   fullness = 2.3635 · profile + 0.000152  · n - 0.6060
```

with

```text
   CIRCLE_TABLE =  n:  1      2      3      4      5      6
                       0.0    0.559  0.642  0.551  0.646  0.624

                   n:  7      8      9      10     11
                       0.646  0.619  0.647  0.639  0.647
```

Each branch, and what it costs to get wrong:

- **F1 (custom).** `(x_i, y_i)` are the custom profile's 2-D samples at the target
  segment count `n` (§8.6.3, produced by the evaluation model of §8.6.3.1) — the
  same `n + 1` samples the chains are built from.
  The sum runs over `i = 0 ..= n-1`: it **includes** the `i = 0` endpoint and
  **excludes** the `i = n` endpoint, and the divisor is `2·n`, not
  `2·(n+1)`. (Those endpoints are the cell corners `(0, 1)` and `(1, 0)` whenever
  the chain runs corner-to-corner, which per §8.6.3.1(4) — its preamble, with the
  shared-boundary mechanism in (4).2 — is the `n ≥ E` case, where `E` is the
  custom curve's **control-segment count**; when `segments` is below `E` the
  sub-chain branch §8.6.3.1(4).3 fires and the chain's
  ends are **not guaranteed to be** those corners — they are wherever the
  surviving control segments happen to start and finish, which may or may not
  include a corner — and F1 reads whatever `i = 0` turns out to be.) Two further
  properties of a custom chain that F1's sum inherits, both absent from the
  analytic branches:
  - **A custom sample can lie outside the unit cell**, so `x_i + y_i` is not
    bounded by the cell diagonal and a custom `fullness` can exceed what any
    superellipse produces. The mechanism is the auto-handle reach across a
    zero-length control segment (§8.6.3.1(2)/(3)); it is reachable from a stock
    preset. Do not clamp the samples to "fix" it.
  - **A sample may be repeated**, when the curve's control-point path carries a
    duplicated point (§8.6.3.1(3), the supports preset), so the sum is over a
    multiset of positions, not a set of distinct ones.
  That asymmetric range is not a typo to be tidied up — it is the value
  the oracle computes, and "the average height of the profile's samples" is only a
  description of it, not a definition. A custom `fullness` is also consumed
  *differently* (doubled, and blended from the reflected point `2·centroid − v`) —
  see §8.5.5.5(b).
- **F2 (the two closed-form exponents).** `r == 1.0` is the straight chamfer: the
  cap is planar and the centre sits exactly on the boundvert centroid. `r == 2.0` is
  the circular default, tabulated for `1 ≤ n ≤ 11` **and no further**. Both tests are
  float **equality** against the snapped exponents of §8.6.2 — one of the equality
  gates (f.1a) is about.
- **F3 (everything else).** Two empirical linear-regression fits, one per parity,
  in the **raw `profile` scalar** — *not* in `r`. This is the single most
  commonly-mistaken part of the law: `profile` is the `0..1` UI parameter, and
  substituting the superellipse exponent for it produces garbage (at
  `profile = 0.7`, `r = 3.887`, and `2.4506·r` is an order of magnitude off).
  The `n` coefficients are almost nil (`−3.0·10⁻⁶` even, `+1.52·10⁻⁴` odd) — they
  matter only in the last couple of decimal places, but they are *there*, and the
  even one is **negative**.

Worked values of F3 an implementation can self-check against:

```text
   profile = 0.7,  n = 3 (odd)   ->  2.3635·0.7 + 0.000152·3  - 0.6060  = 1.048906
   profile = 0.7,  n = 4 (even)  ->  2.4506·0.7 - 0.0000030·4 - 0.6266  = 1.088808
   profile = 0.3,  n = 3 (odd)   ->  2.3635·0.3 + 0.000152·3  - 0.6060  = 0.103506
   profile = 0.5,  n = 13 (odd)  ->  2.3635·0.5 + 0.000152·13 - 0.6060  = 0.577726
   profile = 0.5,  n = 12 (even) ->  2.4506·0.5 - 0.0000030·12- 0.6266  = 0.598664
```

Two facts those numbers make unavoidable:

- **`fullness > 1` is normal.** At `profile = 0.7` the fit exceeds `1`, which by
  §8.5.5.5(b)'s blend places the coarse centre *past* the original corner `v`, on
  the far side. That is correct and intended — a bulging profile wants a cap that
  overshoots — and an implementation that clamps `fullness` to `[0, 1]` "for safety"
  silently flattens every bulging cap.
- **The last two rows are the discontinuity at the table's end.** `n = 11` (circle)
  is `0.647` from F2; `n = 13` (circle) is `0.5777` from F3. The law genuinely steps
  down. Do not smooth it.

**(f.4) `square-in` (`profile = 0`) — two different fills, split by the tri-corner
gate (whose affect check is the clause that makes the split *look* purely modal).**
At `r = 0` the profile is not a curve at all: the cross-section runs *in* along one
axis to the corner's interior and back *out* along the other, so the "arc" between
two boundverts is a pair of straight legs meeting at the sector's inner point. What
the *fill* does with that concave profile is **not** the same in the two affect
modes, and the original single-construction reading of this part was wrong for
vertex bevel:

- **Edge bevel** (`affect == EDGES`) at a valence-3 corner that passes the tri-corner
  gate builds the **degenerate weld** — no interior grid, welded legs, at most one
  central `s`-gon. This is (f.4a) below and is the closed form the (f.1) dispatch's
  step-3 `EXP_SQUARE_IN` row selects.
- **Vertex bevel** (`affect == VERTICES`) never reaches the weld: the tri-corner gate
  refuses vertex mode outright (§8.5.1, and (f.1)'s three-valued predicate), so the
  corner falls to the **general fullness grid** — a *full* interior grid, identical in
  topology to the ordinary round general grid, with the square-in profile only shaping
  the boundary ring and pushing the centre inward. This is (f.4b) below.

The dividing line is the **tri-corner gate**, and the affect check is the clause
that makes the split a *mode* split: vertex mode is refused unconditionally, so it
reaches (f.4b) every time. It is not, however, the only clause that can send a
corner there. The gate's other clauses bite in edge mode too — a valence-3
square-in corner whose §8.5.1 dihedral band is **refused** (a mis-wound junction
is the worked case) lands on (f.4b) exactly as vertex mode does, and step 4's
shortcut cannot bounce it back because that shortcut excludes `EXP_SQUARE_IN`.
(f.4a) states this in full. What is *not* the dividing line at all is the profile:
nothing about the `r = 0` shape itself forces the weld.
An implementation that welds in *both* modes
(or grids in both) diverges on precisely the fixtures that hold a valence-3 square-in
corner — the whole-mesh counts differ, not just positions.

**(f.4a) The edge-mode weld — no interior grid.** Under edge bevel the concave
profile's consequence at a tri-corner-eligible corner is that the fill has **no
interior grid whatsoever** — the sectors' chains meet each other and are welded, and
the only face the corner contributes (if any) is a single central `s`-gon on odd
`segments`.

**The gate is the §8.5.1 tri-corner predicate at its `π/4` window** — the *strict*
verdict (three boundverts **and** exactly three face-bearing edges **and** three
beveled edges), evaluated with `tol = π/4`. `EXP_SQUARE_IN` is **not** "a square
exponent" for §8.5.1's tolerance clause, so the weld does **not** inherit the
`π/16` tightening that the outward square imposes; see §8.5.1's
[tolerance box](08-05-00-adj-fill.md#tri-corner-tolerance) and (f.1)'s narrow-reading note. Everything
else about the predicate applies unchanged, `|Σ|` convention included
([total-angle box](08-05-00-adj-fill.md#tri-corner-total-angle)) — in particular, whenever the band
refuses a **mis-wound** junction it refuses it here on exactly the same terms as
on the smooth route, and the corner falls through to the general fullness grid
rather than welding. Note the conditional: mis-winding is **not** itself a
refusal. Whether the two folds the dissenting face flanks pull `Σ` off the target
depends on which face supplies each of their walk directions, and that is an
attachment-order property of the mesh, not a property of the corner — see the
[mis-wound box](08-05-00-adj-fill.md#tri-corner-miswound) and its
[walk-direction sub-box](08-05-00-adj-fill.md#tri-corner-walk-direction). What *is* normative for this
gate is only that (f.4a) asks the same band, with no extra winding clause of its
own: it welds what the band admits and grids what the band refuses, whatever the
band's reasons. The mis-wound cube fixture is a *measured* refusal at four
corners, not a general licence to refuse on detecting dissent. That fall-through
builds the *same*
construction (f.4b) describes — the ordinary general grid with a square-in ring and
a negative `fullness` — so (f.4b)'s "vertex bevel" framing names the mode that
reaches it **unconditionally**, not the only mode that can reach it: an edge bevel
whose corner the §8.5.1 gate **refuses** lands there too. Step 4's own shortcut back
into the tri-corner family excludes `EXP_SQUARE_IN`, so a square-in corner that has
been refused once cannot bounce back into the weld.

The chain, in octant coordinates (the tri-corner case; the general ring is the same
weld run over `s` sectors):

```text
   step b  =  2 / n                                  (n even)
           =  2 / (2·⌊n/2⌋ + √2)                     (n odd)

   sector i, first half   (0 <= k <= ⌊n/2⌋):   (i, 0, k)     = (1 - k·b) · e_i
   sector i, second half:                      (i, 0, n - k) = (1 - k·b) · e_{i+1}
```

so each sector's chain walks *down* its own axis toward the octant origin, turns,
and walks back *up* the next axis. The odd-`n` step `b` is smaller than the even one
(`√2 > 2·½`), which is what leaves room for the single corner-cutting chord across
the turn. `b` is not an independent rule: it is the closed-form solution of
§8.6.4 step 3's [closing term](08-06-04-spacing-and-parity.md#closing-chord-term) on two straight unit legs,
i.e. that section's convergence identity *odd straddling chord == leg chord*.
With `⌊n/2⌋` steps of size `b` walked down each leg, the innermost sample of
each half sits at `1 − ⌊n/2⌋·b`, so the chord straddling the turn is
`√2·(1 − ⌊n/2⌋·b)`; setting that equal to the leg step `b` gives the `b`
printed above. That closing-term formula is the one normative statement of the
odd-`n` `√2` bookkeeping — quote `b`; do not re-derive it from a prose
paraphrase of the weighting.

The two halves of sector `i`'s chain therefore lie on the **two axes bounding that
sector**, not on an arc between them. Taking `n = 4` (`⌊n/2⌋ = 2`, `b = 0.5`), so the
innermost sample of each half is the octant origin itself:

[![Sector 0 turns at the origin and climbs to B_1. Sector 1 descends the same two edges.](../../assets/illustrations/bevel-square-weld-light.webp)](../../assets/illustrations/bevel-square-weld-light.webp)

*Both views show the same three-edge corner. Before shows sector 0's
chain from `B_0` through the origin to `B_1`. After isolates the shared
leg. Read the last index `k` up the right column for sector 0 (2, 3, 4)
and down the left column from `B_1` for sector 1 (0, 1, 2).
Each row names one vertex.*

<details markdown>
<summary>Text diagram</summary>

```text
     e_1 axis                    sector i = 0, chain k = 0 … 4:
        ^
        |                          k=0  (1.0, 0,   0)  = e_0 = B_0   ]  first half:
   B_1  *   k = 4  (0, 1,   0)     k=1  (0.5, 0,   0)                ]  down the e_0 axis
        |                          k=2  (0,   0,   0)  = origin      ]
        *   k = 3  (0, 0.5, 0)     k=3  (0,   0.5, 0)                ]  second half:
        |                          k=4  (0,   1,   0)  = e_1 = B_1   ]  up the e_1 axis
        *---*---*----> e_0 axis
      k=2  k=1  k=0
   (0,0,0)     (1,0,0) = B_0     sector i = 1 spans e_1 -> e_2, and its FIRST half
                                 walks back down the e_1 axis — over exactly the
                                 points sector 0's second half already occupies:

                                     (1, 0, 0) == (0, 0, 4)   [both are e_1     ]
                                     (1, 0, 1) == (0, 0, 3)   [both are (0,.5,0)]
                                     (1, 0, 2) == (0, 0, 2)   [both are the origin]

                                 one vertex each, not two coincident ones.
```

</details>

The welding rule, which is the whole topological content:

```text
   (i, 0, k)   IS THE SAME VERTEX AS   (i-1, 0, n - k)        for k <= ⌊n/2⌋
```

(Read it in either direction: sector `i`'s *first* half, walking down the `e_i`
axis, is sector `i−1`'s *second* half, walking up that same axis. The example above
is this rule at `i = 1`.)

Consecutive sectors' chains are not merely coincident — they are **identified**.
So the corner emits **no ring quads at all**: the `s` chains collapse pairwise onto
`s` shared legs. On **even** `n` the innermost point of every leg is the octant
origin and the corner closes with nothing (the legs meet at a point and the fill is
complete). On **odd** `n` the innermost points are `s` distinct verts (one per
sector, since no sample lands on the origin) and exactly **one central `s`-gon**
closes the hole — a triangle at the cube corner. That single face is the *entire*
face output of a square-in corner.

<a id="square-in-vertex-grid"></a>

**(f.4b) The vertex-mode [V-ADJ] square-in grid — the general grid, square-in
shaped.** A **vertex** bevel of a valence-3 corner at `profile = 0` builds the
ordinary general adjacency grid of §8.5.5.5(a)–(e) — *not* the weld. There is no
special square-in path in vertex mode; the corner takes the same code every curved
and circular vertex-mode corner takes, and square-in enters only through two knobs:

1. **The boundary ring is the square-in profile.** Each of the corner's `s` profile
   arcs is sampled by the square-in *sampler* (§8.6.4): two straight legs meeting at
   the notch bottom (the profile "middle"), with the `√2` odd-`segments` correction.
   So the ring carries the same `s · segments` vertices any general grid ring does —
   `s` boundverts plus `segments − 1` samples per arc — none of them coincident. The
   concavity is a *position* of these ring verts, not a change to their count.
2. **The centre is seeded inward by a negative `fullness`.** The general grid's coarse
   centre is `boundvert_centroid + fullness · (v − boundvert_centroid)` (§8.5.5.5(b)).
   The square-in `fullness` comes from law **F3** of (f.3) at `profile = 0`, and is
   **negative**: `≈ −0.6266 − 3·10⁻⁶·n` (even `n`) and `≈ −0.6060 + 1.52·10⁻⁴·n`
   (odd `n`). A negative `fullness` places the coarse centre on the *far* side of the
   boundvert centroid from `v` — i.e. pushed **into** the corner — which is what gives
   the vertex-mode square-in cap its inward, notched shape. Do not clamp `fullness` to
   `[0, 1]`; the negative value is the whole point here.

Everything else is the general grid unchanged: build the coarse `segments = 2` control
net, seed that centre, subdivide (§8.5.5.1) up to the target segment count, resample to
a non-power-of-two count if needed (§8.5.5.2), and re-pin the boundary to the exact
profile samples afterward. **No superellipsoid or surface snap is applied** — the
general grid never snaps (§8.5.5.5 summary table; the snap is the tri-corner path's
alone), so the interior is a plain subdivision blend of the square-in ring and the
inward centre.

**The topology is the ordinary general grid, so the even/odd parity of §8.5.5.4
applies verbatim.** Even `segments`: the three sectors' innermost samples converge on
**one** shared centre vertex (the welded *apex* of §8.5.5.4 — a single interior vert,
**not** the (f.4a) leg-weld), and the innermost ring quads meet it directly, no central
face. Odd `segments`: the innermost ring is `s = 3` distinct verts closed by **one
central triangle**, every other cap face a quad. The full interior ring of quads is
present in *both* parities — that is exactly what the weld deletes and the grid keeps.

**Counts at the valence-3 cube corner** (the A/B fixture: bevel one corner vertex of a
cube, `offset = 0.25`, `vmesh_method = ADJ`, `profile = 0`). The cap contribution and
the whole-mesh totals (cube starts at 8 V / 12 E / 6 F; beveling vertex `v` removes `v`
and the mesh stays closed, so V − E + F = 2 holds throughout):

```text
   segments = 2  (even):
      cap ring         : s·segments = 3·2 = 6 boundary verts
      cap centre       : 1 welded apex vertex (single interior vert)
      cap verts total  : 7          cap faces: 3 quads      cap edges: 9
      whole mesh       : 14 V / 21 E / 9 F     (delta +6 V / +9 E / +3 F)

   segments = 3  (odd):
      cap ring         : s·segments = 3·3 = 9 boundary verts
      cap centre       : 3 verts forming the central triangle
      cap verts total  : 12         cap faces: 6 quads + 1 triangle = 7
      cap edges        : 18
      whole mesh       : 19 V / 30 E / 13 F    (delta +11 V / +18 E / +7 F)
```

Contrast with the **edge-mode weld** (f.4a) on the same corner, which the guide
previously mis-applied to vertex mode: the weld's cap is **1 triangle and 0 interior
verts** on odd `segments = 3` (welded legs, no ring quads) and **0 faces, a welded
apex** on even `segments = 2`. That produces the smaller totals (7 F / 13 V odd, 6 F /
11 V even) an implementation gets if it welds in vertex mode — the divergence this
part corrects. Both counts are worth keeping in view: the weld is right for edge mode,
the grid for vertex mode.

**(f.5) `square` (`profile ≥ 0.95`).** Two constructions, picked by (f.1).

*The tri-corner square grid* (valence 3) is three flat unit squares — literally the
three faces of the unit cube that meet at `(1,1,1)`, restricted to the sub-square
the segment count reaches. In octant coordinates it is closed-form, with **no
subdivision and no snap**:

```text
   (i, j, k)  =  the point with
                    coordinate  i          =  1
                    coordinate  (i+1) mod 3 =  2k / n
                    coordinate  (i+2) mod 3 =  2j / n
                                                   for  0 <= j, k <= ⌊n/2⌋
```

On **even** `n` the sub-square's far corner is `2·(n/2)/n = 1`, so the three squares
each reach `(1,1,1)` — the original corner `v` — and weld there into a single apex.
On **odd** `n` they stop at `(n−1)/n < 1`, leaving the familiar central-triangle
hole.

<a id="even-n-weld-reachability"></a>

> **The even-`n` weld is RARE but REACHABLE — through step 4's shortcut, not
> through step 3.** This box previously asserted the opposite. The retraction is
> kept in full because the *shape* of the mistake is the thing worth learning: the
> argument turned on a mis-statement of (f.1) step 1's gate, and (f.1)'s own
> listing had it right all along.
>
> **Three dispatch facts, each checked against the reference.**
>
> 1. **Step 1 gates on the beveled-edge count `s`, not on the ring size `n`.**
>    (f.1)'s listing — "square exponent **and beveled-edge count `≥ 3`** and even
>    `segments` and not custom" — is exact, and it was exact before this box was
>    ever written. A ring with `n = 3` and `s = 2` is **not** claimed by step 1.
> 2. **Step 3 fires only on the *strict* tri-corner verdict**, which wants **three
>    beveled edges *and* three edges in the disk** on top of the ring being three
>    boundverts. It declines an `s = 2` ring with a plain "doesn't apply", not a
>    refusal.
> 3. **Step 4's shortcut asks for the *weaker* verdict on the same ring size** —
>    `n == 3`, *not refused*, and the exponent not square-in — and routes such a
>    ring straight back into the tri-corner family, exponent dispatch and all.
>    Step 3 reads `n` as well: its "valence 3" gate is the **ring** valence, per
>    §8.5.1's "the test keys on the ring, not the disk". What separates the two is
>    not *which counter* they read but *which verdict* they accept — step 3 wants
>    the strict *fires*, step 4's shortcut settles for *not refused*, so a
>    "doesn't apply" ring passes there and only there.
>
> **Step 2 declines too**, for a reason of its own: the pipe predicate's first
> condition (§8.3.4.1) wants **3 or 4 beveled edges** alongside its 3-or-4-member
> ring, and its second wants three *consecutive* ring members each owning a beveled
> spoke — neither of which an `n = 3` / `s = 2` ring can supply.
>
> So the counter step 1 reads and the counter steps 3 and 4 read are genuinely
> distinct, and the gap between fact 1 and fact 3 is exactly one ring shape:
> **`n = 3` with `s ≠ 3`**.
>
> **That shape exists.** `n = s` holds only under sharp miters (§7.6.3's
> [ring-size box](07-06-03-patch-face-and-width.md#patch-face-ring-gate)). The **inner** miter has **no `s` gate**
> (§8.9.3.2(a)), so a two-beveled-edge junction with one reflex sector and one
> non-reflex, non-straight sector presents `n = 3` — precisely §8.9.3.2(f)'s
> `n' = 3` row. Such a ring is declined by step 1 (`s = 2`), declined by step 3
> (two beveled edges, not three), and lands on **step 4's shortcut**, which at a
> square exponent with **even** `segments` builds the three flat unit squares above
> and welds them at `v`.
>
> **Measured witness** (`vmesh_method = ADJ`, `offset = 0.25`, `spread = 0.3`,
> `miter_inner = ARC`, `affect = EDGES`). Take a cube and split its `y = −1` face
> along the diagonal `{0, 5}`, so the corner `v = (1, −1, −1)` carries **four**
> faced spokes of which exactly one — that diagonal — is in-plane, and whose signed
> dihedral **sum** still has the orthonormal magnitude `3·π/2`. Bevel the two spokes
> `{0, 4}` and `{0, 5}` (`s = 2`). Exactly **one** of that junction's two sectors
> classifies non-reflex and non-straight, so exactly one splits and the ring goes
> `n = 2 → 3` — read directly off the `segments = 1` patch face, which grows from
> the §7.6.3 two-boundvert degenerate (`12 V / 20 E / 10 F`) to a **triangular**
> patch (`13 V / 22 E / 11 F`), i.e. §8.9.3.2(f)'s `n' = 3` row and not its
> `n' = 4` one. Then:
>
> ```text
>    is there a vertex EXACTLY at v ?
>
>    segments           2       3       4       5
>    ------------------------------------------------------------------
>    profile 0.97   |  YES     no     YES     no     <- the SQUARE sentinel
>    profile 0.94   |   no     no      no     no     <- just below the snap window
>    profile 0.50   |   no     no      no     no     <- the circle
>    ------------------------------------------------------------------
>    total verts        19      26      35      45   <- identical for all three
>                                                       profiles at each segments
> ```
>
> and at `segments = 2` under the square sentinel that vertex has **degree 3** —
> the ring valence, i.e. the three flat squares meeting at the welded apex.
>
> **The verdict rests on the three dispatch facts, not on this measurement.**
> Facts 1–3 are each confirmed independently, and on their own they already settle
> the question: an `n = 3` / `s = 2` ring is declined by step 1 (which counts `s`),
> declined by step 2 (which wants 3–4 beveled edges), declined by step 3 (whose
> strict *fires* verdict wants three beveled edges and a three-edge disk), and
> **accepted by step 4's shortcut**, which asks only for `n == 3`, *not refused*,
> and a non-square-in exponent. That chain contains no measurement at all. The
> witness's job is to show the station is *inhabited* — that a real junction
> presents `n = 3` with `s = 2` — which its `segments = 1` patch face does
> directly.
>
> **What the footprint adds, and what it does not.** Of the measured facts, only
> one does independent work, and only *given* the dispatch facts:
>
> - **load-bearing: the ring is `n = 3` with `s = 2`**, measured at `segments = 1`
>   off the patch face's shape. This is what pins the *station*; step 1 (`s ≥ 3`)
>   cannot be what built the cap.
> - **corroborating only: a vertex exactly at `v`, of degree 3, at even `segments`
>   and only at the square exponent.** This is *consistent with* three flat unit
>   squares welding at `(1,1,1)`, and it is not producible by the general grid's
>   **documented** centre model (`centroid + fullness·(v − centroid)`, with (f.3)'s
>   law F3 giving `fullness ≈ 1.75` here, not `1`). But it does **not** exclude the
>   general grid, and the loose end below is the counterexample: an `n = 4` ring on
>   this same fixture, which the guide's own dispatch routes to the general grid,
>   still lands a vertex exactly on `v` at even `segments` under the square
>   sentinel. The coarse fullness-seeded centre is not the final apex — the
>   relaxation moves it — and at an exactly-square exponent it demonstrably lands
>   on `v`. Nor is the parity/exponent pattern discriminating on its own: the
>   plain `s = 3` cube corner, which the dispatch sends to **step 1's** general-ring
>   parallel-offset grid, shows the identical footprint (apex at `v`, degree 3,
>   three quads, present at `segments` 2 and 4, absent at 3 and 5) because that
>   grid's centrelines all terminate at `v` too (`CL_i[h] = v`).
>
> So read the footprint as corroboration, and read the general grid's documented
> centre model as *under-specified about exactness* — a filed residual
> (`bevel:square-weld-n4-unattributed` in `bmesh-parity/FOLLOWUPS.md`), not a
> licence to infer the construction from an apex position.
>
> The vertex totals are identical across all three profiles, so the topology never
> changed: what the square exponent swaps in is a *closed form*, exactly as (f.1)
> step 3's exponent dispatch says.
>
> **Why it is nonetheless rare.** The station is narrow because *both* sides of the
> `n = 3` / `s ≠ 3` gap have to be arranged at once. On the **same** fixture, the
> pairs `{0, 1} + {0, 5}` and `{0, 1} + {0, 3}` split **both** of their junction's
> sectors, so their rings are `n = 4` — measured the same way, their `segments = 1`
> patch faces are quadrilaterals — step 4's shortcut declines them on the ring
> size, and neither puts a vertex at `v` at any parity. So the reachable case needs
> a two-beveled-edge junction whose miter splits **one** sector and not the other,
> i.e. one reflex (or straight) sector and one non-reflex non-straight one.
>
> > **The counterexample that costs the apex-at-`v` footprint its evidential
> > weight.** The third `n = 4` pair on that fixture, `{0, 3} + {0, 5}`, *does* put
> > a vertex exactly at `v` at even `segments` under the square sentinel — and by
> > this guide's own dispatch it **must be on the general fullness grid**: step 1
> > declines it on `s = 2`, step 2's pipe branch declines it on the beveled-edge
> > count, step 3 declines it on the strict verdict, and step 4's shortcut declines
> > it on `n = 4`. F3 depends only on `profile` and `segments`, so its `fullness`
> > is the *same* `≈ 1.75` there as at the witness — and the apex still lands on
> > `v` exactly, at `segments` 2 and 4 and nowhere else. It is **not** the
> > three-flat-squares construction (its apex carries degree **4**, its own ring
> > valence, where the witness above carries degree 3), so it does not disturb the
> > verdict; what it disturbs is any attempt to *infer* the construction from an
> > apex sitting on `v`. The mechanism by which the general grid's relaxation
> > reaches `v` exactly is not modelled here and is filed as
> > `bevel:square-weld-n4-unattributed` in `bmesh-parity/FOLLOWUPS.md`. Both
> > readings are pinned by
> > `bevel_square_weld_reachable_on_miter_enlarged_ring_oracle`.
>
> **The one remaining gate is predictable too — it is slot 0 of §7.6.1.2's spoke
> array.** The tri-corner predicate's **equal-offset** refusal compares every
> *beveled* spoke's offset against a single reference read off **slot 0 of the
> spoke array built by [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin) step 2** — whichever spoke occupies
> that slot, beveled or not — and an unbeveled spoke carries offset **zero** (see
> (f.1)'s refusal list). A refusal is the one answer step 4's shortcut also
> honours, so this gate is on the reachability path. But slot 0 is **fully
> determined** by §7.6.1.2, so reachability *is* predictable:
>
> - on a **closed** fan there is no radial-1 spoke to outrank the beveled clause,
>   so the seed is the first *beveled* spoke in the stored scan; if the aggregate
>   winding vote leaves the array **unreversed**, the seed sits in slot 0 and the
>   test collapses to exactly the symmetric "all beveled offsets agree" reading. A
>   closed, unreversed, *partially* beveled junction therefore passes — which is
>   precisely what the witness above is, and why it is not refused;
> - the refusal is reachable by two routes only: an **open-fan** junction whose
>   radial-1 seed is *unbeveled* (that clause outranks the beveled one), or a
>   junction whose winding vote **reverses** the array, moving the seed to the last
>   slot and leaving slot 0 holding whatever spoke the walk placed there —
>   possibly an unbeveled one.
>
> The gate is thus a property of the stored disk order rather than of the geometry,
> but "stored-order-dependent" does not mean unknowable: an implementation that
> builds §7.6.1.2's array at all already knows slot 0 and can answer the refusal
> exactly. Do not code it as a coin flip, and do not use it as an excuse to skip
> the reachability case.
>
> **What to implement.** Code (f.1) exactly as its listing states — step 1 on `s`,
> step 3 on the strict verdict, step 4's shortcut on `n` plus *not refused* — and
> let this case fall out. Do **not** special-case it, and do **not** code the
> even-`n` weld as dead: a junction *will* reach it. The even-`n` apex-at-`v` also
> remains a genuine cross-check on (f.2)'s `3^(-1/r) → 1` limit — two independent
> constructions agree that the square profile's apex is `v` itself — but that is
> now a bonus, not the only reason to write it down.
>
> (Do *not* try to derive any of this from (f.1)'s in-plane count instead: that
> condition counts edges whose flanking faces are near-coplanar, which is a
> different set from the beveled edges — a beveled edge may be near-coplanar and an
> unbeveled one may not. The two coincide only by accident.)

*The general-ring square grid* (valence `s`, `≥ 3` beveled edges, **even**
`segments` only) is a genuinely different object: not a smooth cap but the
intersection pattern of **parallel offset lines**. Its shape:

```text
   h = ⌊n/2⌋                                          // steps in each direction

   for each sector i:
       C_i = the sector's CENTRELINE START            // the four seed cases below
       CL_i[t] = C_i + (t/h)·(v - C_i),  t = 0 .. h   // swept toward v in h steps,
                                                      //   so CL_i[h] = v for every i

   for each sector i:                                 // the patch's two straight sides
       (i, 0, k) = B_i + (k/h)·(C_i     - B_i)        k = 0 .. h
       (i, j, 0) = B_i + (j/h)·(C_{i-1} - B_i)        j = 0 .. h

   for each interior (i, j, k),  j, k >= 1:
       line_k = through (i, 0, k)  and  CL_{i-1}[k]   // the k-th offset line
       line_j = through (i, j, 0)  and  CL_i[j]       // the j-th offset line
       (i, j, k) = line_k  ∩  line_j
                     skew     -> midpoint of the two closest points
                     parallel -> interpolate (i,0,k) toward CL_{i-1}[k] by j/h
```

> **The `midpoint` above is deliberate, and is one of only two sites that use it.**
> The other skew meets in this document each designate one of the two lines and
> take the closest-approach point on it — at the terminal leg meet that is the
> **first** line, the disk predecessor (§7.5.1, "Skew resolution"). This lattice is
> a genuine exception, argued from the geometry rather than from any code path:
> the two swept offset lines are symmetric peers — neither is an edge the vert has
> to stay anchored to — so the midpoint is the final answer here, with no
> face-drop after it. The other exception is §7.6.2's junction meet when the
> face-drop step runs, and there the midpoint is only provisional. Do **not**
> generalise this site's rule back to the offset-line meets of §7.5.1 / §7.6.2.

<a id="square-lattice-parallel"></a>

**"Parallel" here means parallel-*but-distinct*, not coincident — and it is a real
case, not an input guard.** The lattice's `parallel` branch is reachable as a
sector opens toward flat: as the sector's dihedral widens, its two swept offset-line
families rotate toward a shared direction while their base points stay on two
*different* rim rows (`(i, 0, k)` on `B_i → C_i`, `(i, j, 0)` on `B_i → C_{i−1}`), so
the `k`-th and `j`-th lines become parallel yet never coincide. This is distinct from
two offset lines lying on the *same* line (equal direction **and** a shared point),
which does not arise on this lattice — the two families are cast from different rim
rows to different centrelines. The distinction is load-bearing for an implementor: a
line-intersection routine that reserves its "interpolate" outcome for *coincident*
lines only — recognising a shared direction **and** a shared base point — will miss
the parallel-but-distinct meet and fall through to whatever its skew / degenerate
branch returns, which is **not** the `(i, 0, k) → CL_{i−1}[k]` interpolation this
lattice wants. Route on the **directions alone**: aligned directions ⇒ interpolate,
whether or not the base points also coincide. This case surfaces only on
strongly-oblique / near-flat rings — a regular or mildly-asymmetric ring keeps the two
families crossing cleanly, so it is rare, but a sufficiently skewed junction reaches
it, and there the fall-through produces a visibly wrong interior cap.

So sector `i`'s patch is the **quad spanned by `B_i`, `C_i`, `v`, `C_{i−1}`**: two of
its sides are the straight rows above, the far two are the ends of the two
centrelines, and its interior is a lattice of line meets. Both centrelines terminate
at `v`, which is why on even `n` the innermost vert `(0, n/2, n/2)` **is `v`
exactly** — the original corner survives, un-rounded, at the centre of the cap. That
is the whole point of the square profile.

[![Four quads share X where the vertical k = 1 line meets the horizontal j = 1 line.](../../assets/illustrations/bevel-square-patch-light.webp)](../../assets/illustrations/bevel-square-patch-light.webp)

*With four segments, each side of the planar patch has two steps (`h = 2`).
Before shows the boundary alone. After shows all four quads. Follow
`k = 1` down to `CL_{i-1}[1]` and `j = 1` across to `CL_i[1]`.
Both lines pass through the same vertex `X`.*

<details markdown>
<summary>Text diagram</summary>

```text
   sector i's patch,  n = 4  =>  h = 2 steps each way

              k=0          k=1          k=2
     j=0      B_i ----------o----------- C_i  = CL_i[0]
               |            |             |
               |            |             |
     j=1       o - - - - - -X- - - - - - -o    = CL_i[1]
               |            |             |
               |            |             |
     j=2    C_{i-1} --------o------------ v    = CL_i[2] = CL_{i-1}[2]
          = CL_{i-1}[0]     |
                        CL_{i-1}[1]

     the k-row (j = 0):      B_i -> C_i,      straight
     the j-column (k = 0):   B_i -> C_{i-1},  straight
     o : lattice points        X : the one interior vert (i,1,1)
```

</details>

**The patch's two far sides *are* the two centrelines** — that is the content of the
labels above, and it is what makes the construction closed-form. The `k = h` column is
`CL_i` walked from `C_i` to `v`; the `j = h` row is `CL_{i−1}` walked from `C_{i−1}` to
`v`; they meet at `v`, which is the innermost vert. And by §8.5.2's index-canonical
rules, sector `i`'s `j = h` row *is* sector `i−1`'s `k = h` column — the same verts,
reached from either side — which is exactly why `CL_{i−1}` is shared between the two
sectors and why the seeding pass below is indexed by the spoke, not by the patch.

```text
   X is the meet of the two offset lines through it:
       line_1 (constant k = 1):  (i, 0, 1) --- CL_{i-1}[1]     [ down the figure ]
       line_1 (constant j = 1):  (i, 1, 0) --- CL_i[1]         [ across the figure ]

   Each family is a set of NESTED lines marching in toward v -- hence "parallel
   offsets". Nothing here is smoothed, subdivided, or snapped.
```

It is **not** reached on odd `segments` at all (the dispatch of (f.1) requires even
`n`), so the question "what does the centreline sweep do when `h` steps don't divide
the run to `v` evenly?" never arises on this path. The oracle does carry an odd-`n`
shortening rule for the last centreline step, but it is unreachable from the square
dispatch and is **not** part of the contract; it is named here only so that nobody
goes hunting for a rule that has no observable consequence.

<a id="centreline-seeds"></a>

**The centreline seeds — a pass over boundverts, not over sectors.** The centrelines
are indexed *per sector* (`CL_i` is the spoke shared by sector `i` and sector `i+1`,
per §8.5.2's index-canonical rules), but they are **seeded by a pass that iterates
boundverts**, and one boundvert can propose for **two** centrelines. Getting this
granularity backwards is the single easiest way to build a grid that is subtly wrong
everywhere, so start from the geometry.

First, the fact that makes the pass make sense — it is just **§7.6.1's boundvert
model** (each beveled edge `g_k` connects `B_{k−1}` to `B_k`, so `s` beveled edges
give `s` boundverts, one per disk sector) read from the boundvert's side rather than
the edge's. Read that count as the **un-mitered** one: a firing miter enlarges the
ring past `s` (§7.6.3's [ring-size box](07-06-03-patch-face-and-width.md#patch-face-ring-gate) — `+2` boundverts per
`PATCH`, `+1` per `ARC`), and everything below is indexed by the **enlarged**
boundvert count, never by `s`.

```text
   B_i sits at the offset-meet of TWO CONSECUTIVE EDGES at v.  Name them

        edge_in(i)    the edge B_i shares with B_{i-1}
        edge_out(i)   the edge B_i shares with B_{i+1}

   and consecutive boundverts share one:      edge_out(i) == edge_in(i+1)

   So sector i (the span B_i -> B_{i+1}) is the sector ACROSS that shared edge, and
   CL_i — the spoke from that sector in to v — rides that same edge.  That is why
   BOTH of the boundverts bounding sector i have something to say about CL_i:
   each of them touches the edge CL_i rides.
```

> **"Sector" here means the *grid* sector, not §7.6.1's *disk* sector.** §7.6.1's
> sector is the angular gap between two consecutive beveled edges in the disk, and it
> holds **one** boundvert. (f.5)'s sector `i` is the **grid patch** spanning
> `B_i → B_{i+1}`, so it is bounded by **two** boundverts and straddles the beveled
> edge between them. The two indexings are dual (grid sector `i` sits across the
> beveled edge shared by disk sectors `i` and `i+1`), and this section always means
> the grid one.

**Pass 1 — iterate boundverts, classify, propose.** For each boundvert `B_i`, take
the *first* case that applies. Two of the cases consume more than one boundvert, and
the pass then skips over the ones they consumed (so a boundvert swallowed by a patch
or an arc never gets a sharp evaluation):

1. **Patch start** (§8.9.2.1) — `B_i` opens a patch. Seeds **two** centrelines in one
   step, each the plain midpoint of its sector's two boundverts:
   `C_i = mid(B_i, B_{i+1})` and `C_{i+1} = mid(B_{i+1}, B_{i+2})`. It also **consumes**
   `B_{i+1}` and `B_{i+2}` (the two boundverts the patch swallowed), so they get no
   sharp evaluation, and the pass resumes at `B_{i+3}`. It does **not** reserve
   `C_{i+2}`, the sector *trailing* the patch: that centreline stays open to a pass-1
   proposal from the still-live `B_{i+3}` under the usual closer-to-`v` arbitration,
   and falls to pass 2 only if nothing proposes for it.
2. **Arc start** (§8.9.2) — `B_i` opens an outer-miter arc running to `B_{i+1}`. Seeds
   **one** centreline: `C_i = ` the arc's profile *middle* control point. It also
   **consumes** only `B_{i+1}` (the arc partner it swallowed), so that boundvert gets
   no sharp evaluation, and the pass resumes at `B_{i+2}`. It does **not** reserve
   `C_{i+1}`, the sector *trailing* the arc: that centreline stays open to a pass-1
   proposal from the still-live `B_{i+2}` under the usual closer-to-`v` arbitration,
   and falls to pass 2 only if nothing proposes for it.
3. **Sharp (non-reflex, non-straight) boundvert** — `B_i`'s own disk sector, the wedge
   at `v` between `edge_in(i)` and `edge_out(i)`, is classified **non-reflex *and* not
   straight** by §8.9.1's three-way signed test. **That classification is the case's
   entry condition, not a description of it** — a boundvert whose sector comes back
   *reflex* falls through to case 4 and proposes nothing (see case 4, which is where
   the reflex geometry is worked). This is the same predicate, evaluated the same way
   on the same two edges, that decides whether an inner miter fires at that corner
   (§8.9.3); reading it off a *different* frame here than §8.9.1 uses there is the
   defect this case is most often built with, and its signature is described under
   case 4.

   Two clarifications that the rest of this subsection leans on. First, **"the same
   predicate" means the classification and nothing more**: the miters wrap it in gates
   of their *own* (the `miter_inner` / `miter_outer` parameter, and §8.9.2's `s ≥ 3`
   beveled-edge count for the outer one), and this pass has none of them — it reads the
   three-way verdict directly. There is in particular **no "firing margin" test here**;
   see case 4. Second, the title says *non-reflex*, not *convex*, deliberately:
   §8.9.1's "the two notions of 'reflex' come apart" passage is emphatic that
   convex/reflex is the **swept-angle** notion while the gate here is the **signed 3-D
   test**, and that a strongly folded sub-`180°` sector is not excluded a priori from
   reading reflex. Wherever this subsection says "reflex" or "non-reflex" it means the
   verdict of that test, never the swept angle.

   A boundvert that passes proposes a candidate for **both** adjacent centrelines,
   one per bounding edge, and this is the case the name "parallel offset" is about:

   [![From B_i the horizontal parallel reaches the ring for CL_i on edge_out(i). The vertical parallel reaches the ring for CL_{i-1} on edge_in(i).](../../assets/illustrations/parallel-seeds-light.webp)](../../assets/illustrations/parallel-seeds-light.webp)

   *This plan view shows two edges at a sharp planar junction.
   From `v` at (0, 0), `edge_in(i)` runs to (2, 0) and `edge_out(i)`
   to (0, 2). The unit directions toward `v` are −X and −Y. Their
   cross product points along the reference face normal +Z, so
   the sector is non-reflex (§8.9.1). Follow the dashes from the
   cross at `B_i` (0.6, 0.6) left to (0, 0.6) for `CL_i` and down
   to (0.6, 0) for `CL_{i-1}`. Each ring marks a proposal on an
   intact edge. Arbitration follows later.*

   <details markdown>
   <summary>Text diagram</summary>

   ```text
      candidate for CL_i        (the sector AFTER B_i):
          line of edge_out(i)   ∩   line through B_i parallel to edge_in(i)

      candidate for CL_{i-1}    (the sector BEFORE B_i):
          line of edge_in(i)    ∩   line through B_i parallel to edge_out(i)
   ```

   </details>

   Each candidate is the point **on the bounding edge's own line**, computed as the
   foot of the closest approach between that edge's line and the companion parallel
   line — when the two are skew, keep the foot **on the edge line**, not the midpoint
   of the closest pair. Two details are load-bearing and are stated here without
   hedging, because getting either wrong slides the seed by a large fraction of a
   spoke length at an oblique junction:

   - **The edge's line is the full, original mesh edge** — the infinite line through
     the beveled edge's two mesh vertices (its far endpoint and the junction `v`) —
     *not* a line trimmed to the boundvert or re-anchored on it.
   - **The companion line passes through `B_i` in the direction of the *other*
     bounding edge**, and that direction is the **raw mesh-edge vector** of that other
     edge (endpoint to endpoint), *not* a boundvert-to-`v` direction and *not* an
     offset-line direction. Magnitude and sign are irrelevant — it defines an
     infinite line — but the *direction* is not.

   This is a **per-site** rule: this site names the bounding **edge**'s line
   directly, and it is *not* an instance of §7.5.1's first-line rule (§7.5.1 defines
   "first" by **disk order**, which this site has no notion of). The **foot
   construction, and the arbitration that resolves it against its sibling, are
   oracle-pinned at non-reflex corners including strongly near-flat ones**: measured at a
   strongly-oblique valence-4 junction, the foot this rule places — resolved against
   its sibling proposal by the closer-to-`v` tiebreak below — reproduces BMesh's
   placed centreline seed at *every* spoke, to the canonical position quantum. The
   backing measurement lives on the `oblique_valence4_flat_apex` fixture, exercised by
   the passing cross-backend A/B arms
   `bevel_edge_square_grid_near_flat_ring_seed_diverges_even_segments_2` and
   `bevel_edge_square_grid_near_flat_ring_parallel_offset_diverges_even_segments_4`
   (`op_bevel.rs`). **Read the scope of
   that citation precisely**: every sector of that fixture classifies **non-reflex**
   (they are convex by swept angle too) — it carries no reflex sector and fires no
   outer miter, as its own description records — so those two arms pin this case's
   *non-reflex* reach, one very-open near-flat sector included, and say nothing
   whatever about a reflex-classified corner. The reflex side is pinned **separately**,
   by the two running arms set out under case 4 — which hold *both* backends to pass 2's
   projection there and to the **absence** of the foot this case would have placed.
   (§8.2.2.1's arc `mid` likewise names `E`'s line,
   on its own authority, and has not been separately measured.) If a pair is parallel
   and does not meet at all, that candidate is simply not proposed (the other one
   still is).
4. **Reflex-classified, straight, or degenerate boundvert — proposes nothing.** Three
   distinct geometries land here, and they are suppressed for two *different* reasons.
   The affected centreline is left to pass 2 in all three. ("Reflex-classified", again,
   is the verdict of §8.9.1's signed test, not a statement about the swept angle; the
   `θ ∈ (180°, 360°)` readings below are the **planar** specialisation, where the two
   notions do coincide.)

   - **Straight** — the two bounding edges are **collinear** through `v` (§8.9.1's
     third classification: opposite rays, or doubled back).
   - **Degenerate** — the boundvert lacks a well-defined second bounding edge (a
     missing / zero-direction edge).
   - **Reflex-classified** — `B_i`'s own disk sector comes back **reflex** from
     §8.9.1's signed test. Such a boundvert only *reaches* this case when the outer
     miter did not tag it: cases 1 and 2 come first, so wherever the outer miter fires,
     the ring's one reflex boundvert is a patch or an arc start and is seeded there.
     What sends it here instead is one of the **outer miter's own** gates failing —
     `miter_outer = SHARP`, or §8.9.2's `s ≥ 3` beveled-edge count, which forces
     `SHARP` at a two-edge junction regardless of the parameter. Both are gates on the
     *miter*, not on this pass.

     **There is no "firing margin" clause here, and an earlier revision of this bullet
     that added one was wrong.** §8.9.1 states the margin is *a property of the signed
     test, not of the span*: it is the name for the gap between the swept-angle notion
     and the signed verdict, not a second test applied after the verdict. So a sector
     that "does not clear the margin" is exactly a sector whose signed test returns
     **non-reflex** — and its boundvert therefore lands in **case 3** and *proposes*,
     which is what case 3's "the same predicate, evaluated the same way on the same two
     edges" already asserts. The seed at a sub-margin junction is case 3's foot, not
     pass 2's projection. This pass evaluates the three-way verdict and nothing else:
     no margin test, no angular cutoff, no flat-span check anywhere on the path.

   In the **straight** and **degenerate** geometries, case 3's companion parallel line
   runs (anti)parallel to the bounding edge's own line, so their closest-approach foot
   is at infinity and there is nothing to propose. That is the "parallel pair, not
   proposed" fall-through already noted at the end of case 3, and it is suppression
   **by geometry**: the construction fails. The straight half of that sentence carries
   an oracle bracket of its own — where the band's edge sits, and why seeing the
   suppression at all needs a ring with *two* banded flanks — worked at the end of this
   case.

   Reflex is suppressed **by classification, not by geometry**, and that distinction is
   the whole content of this bullet. A reflex corner's two bounding edges meet at a
   well-defined, non-collinear angle, so case 3's foot-on-edge-line is perfectly well
   *defined* there — it is simply **not a proposal**, because case 3 never runs. An
   implementation that computes the foot whenever it exists, rather than gating on the
   classification first, will therefore produce a candidate the reference never
   produces, and — because that candidate is frequently the *nearest* one — will win
   the arbitration below with it.

   **Where that foot actually lands, and why it is not a near-`v` point.** Take a
   boundvert whose own **disk** sector — §7.6.1's wedge at `v` between `edge_in(i)` and
   `edge_out(i)`, the one the classification reads, *not* the grid sector this section
   otherwise means — is planar with swept angle `θ`, the boundvert itself being the meet
   of the two offset lines at distance `offset` from each bounding edge. Case 3's foot
   then sits at the same parameter on **both** bounding edges, measured from `v` toward
   the edge's far endpoint:

   ```text
      t  =  offset / sin θ            (identically on edge_in(i) and edge_out(i))
   ```

   Every "sector of swept angle `θ`" from here to the end of the arbitration blockquote
   below is that **disk** sector. Two consequences, both worth stating flatly because an
   earlier revision of this section got each of them backwards:

   - `|t| = offset / |sin θ|` **grows without bound as `θ` approaches `180°`** — from
     either side. A very-open sector's foot is the *far* one, not the near one. There
     is no sense in which an open sector "contributes the near-`v` foot".
   - `t` is **negative for every reflex sector of a planar junction** — `θ ∈ (180°,
     360°)` gives `sin θ < 0`, and on a planar junction that range is exactly what the
     signed test calls reflex (§8.9.1; off-plane the two notions come apart and this
     closed form no longer applies). The foot lands *behind* `v`, off the beveled-edge segment
     altogether — on the far side of the junction from the edge it is nominally a foot
     on. A seed there drags the centreline, and every rim row and interior sample the
     centreline feeds, out through the vertex.

   ```text
      non-reflex sector (θ < 180°)        reflex-classified sector (θ > 180°)

          foot at t = offset/sin θ > 0          foot at t = offset/sin θ < 0
                    |                                                   |
    far end --------+------- v            far end --------------- v ----+
                    |                                                   |
             on the beveled edge,                            behind the junction,
             in front of the junction                        off the segment
   ```

   **Which suppression the reference implements.** Two readings would both keep the
   behaviour above out of the seed set, and on any *planar* junction they are
   observationally identical — since `t = offset / sin θ` is negative exactly when `θ`
   is reflex, "skip reflex corners" and "reject a foot at negative parameter" select
   the same set. They are **not** the same rule off-plane, and the reference
   implements the **classification** one: the proposal is gated on §8.9.1's three-way
   verdict for the boundvert's own sector coming back non-reflex-and-not-straight,
   before any foot is computed. There is no parameter-sign test anywhere on this path,
   and no post-hoc rejection of a computed foot. Implement the gate, not the filter.

   **The trap this gate walks into, and how to avoid re-opening it.** Because the gate
   is the classification, a build whose classification is *wrong* now fails in a new
   place: a near-flat corner the reference reads **non-reflex**, misread here as
   reflex, loses its proposal, which
   strands its centreline on the far sibling or on pass 2 — the exact failure the
   `oblique_valence4_flat_apex` arms cited under case 3 catch. The remedy is **not** to
   drop the gate; it is to evaluate §8.9.1's test here on the same footing §8.9.3
   evaluates it for the inner miter: the two edge directions taken along the boundvert's
   own `edge_in`/`edge_out` (both toward `v`, or both away — the cross product's sign is
   invariant to negating both), and the reference normal taken from §8.9.1's fallback
   chain (forward incident face, then back incident face, then the junction vertex
   normal), never from a flattened working plane. Get that frame right and a near-flat
   corner classifies **non-reflex**, keeps its proposal, and the near-flat arms stay
   green.

   **Measured and pinned — and read which side does what.** The reflex geometry is
   **pinned on both backends**, by two running arms that assert their positions
   **absolutely on each backend** rather than merely comparing the two (a bare
   isomorphism check cannot tell two agreeing builds from two agreeing mistakes). What
   is measured, at `offset 0.2`, `segments 2`, inside §8.6.2's band, on the flat
   12-spoke fan:

   - **What is placed.** Neither side places a seed behind `v`. Both leave the reflex
     boundvert's two centrelines unseeded in pass 1 and fill them from **pass 2's
     clamped projection**, which lands each of them on the **projection of** the
     adjacent miter-split boundvert **onto the beveled edge's segment** — in front of
     `v`, on that segment (`(0.3, 0, 0)` and `(−0.38660, 0.22320, 0)` on the
     `0°/90°/150°` ring with its `210°` reflex sector at `spread 0.1`; `(0.2, 0, 0)`
     and `(−0.3, 0.17320, 0)` on the same ring at `spread 0`). Read "projection of"
     strictly rather than as loose phrasing for "at the boundvert": at `spread 0.1`
     the two adjacent miter-split boundverts themselves are at `(0.3, 0.2, 0)` and
     `(−0.28660, 0.39641, 0)`, a full `offset = 0.2` off their edges' lines, and the
     seeds above are their feet on those lines. Both readings sit in front of `v` on
     the beveled edge, so seeding the boundvert instead of its foot is a plausible
     mis-build that looks right and is wrong by exactly one `offset` in every
     reflex-adjacent sector.
   - **What is asserted absent.** The behind-`v` foot — case 3's closed form evaluated
     at the reflex sector, `t = offset / sin θ_reflex`, i.e. `0.2 / sin 210° = −0.4`
     along each of the reflex boundvert's two bounding spokes (`(−0.4, 0, 0)` and
     `(0.34641, −0.2, 0)` on that ring) — is asserted **absent on both backends**, at
     every station. That half is what makes the arms strong: they pin the corrected
     values *and* the absence of the ones a gate-less build produces, so neither can
     pass by both sides making the same mistake. The foot is `spread`-independent
     (case 3 never sees `spread`), which is why the same absence assertion runs at
     `spread 0.1` and at `spread 0` alike.

   Both arms carry `profile = 0.94` **absence controls at both spreads** — one station
   below §8.6.2's sentinel the general relaxed cap runs instead of (f.5), so every seed
   value above must vanish there — which is what keeps each presence assertion a
   statement about (f.5) having run rather than a coincidence of the ring. The two arms
   are
   `bevel_edge_inner_miter_square_band_reflex_ring_seeds_its_centrelines_in_front_of_the_junction_flat_fan`
   (an inner-mitered ring, where a reflex proposal would be *unconditionally* decisive:
   every other boundvert of the enlarged ring is an arc start or a boundvert an arc
   consumed, so neither proposes and the reflex foot would win the arbitration by
   default) and
   `bevel_edge_square_grid_reflex_boundvert_proposes_nothing_and_the_convex_neighbour_seeds_flat_fan`
   (the same rule with **no** miter running at all, where the gate is observable only
   through the arbitration: the arbitration compares *distance* to `v`, not signed
   parameter, so an ungated behind-`v` proposal survives exactly when the reflex sector
   is more open than the convex neighbour sharing that edge — which on
   `triangulated_fan(12)` decides both shared centrelines of a `270°` ring but only
   *one* of a `240°` ring's three, an asymmetry no other (f.5) defect would reproduce).
   Both are in `bevel_pipe_gate_reachability.rs` and both run un-`#[ignore]`d. The two
   arms cited under case 3 are the **non-reflex** ones and pin a different claim.

   **The straight class has an oracle bracket too, and the cut is at `2°`.** That class
   was stated here for a long time on the guide's own authority, with no measurement
   behind it; it now has one, taken from *both* sides of the cut and agreeing on both
   backends. `Fixture::triangulated_fan(n)` beveled at spokes `1`, `1 + n/2` and `n`
   leaves one sector of exactly `360°/n`, so sweeping `n` walks that sector across the
   band in steps of about `0.011°`:

   | fixture | sliver | the `0°` spoke's centreline seed, on **both** backends |
   |---|---|---|
   | `triangulated_fan(179)` | `2.0112°` — outside the band | `(5.69890, 0, 0)` = `offset / sin 2.0112°`, i.e. case 3's foot |
   | `triangulated_fan(181)` | `1.9890°` — inside the band | `(0.00174, 0, 0)`, pass 2's clamped projection; the foot at `5.76070` is **absent** |

   So the reference puts the straight / non-straight cut at `2°` as well, matching the
   `EPS_ANG = 2°` band §7.6.2's ladder uses (["Parallel and anti-parallel special
   cases"](07-06-02-offset-line-meet.md#collinear-ladder)) to within `±0.011°` — and that figure is the *sampling
   step*, not slack in the band.

   **Why seeing this suppression at all needs a ring with *two* banded flanks.** Inside
   the band the foot case 3 would have placed sits at `t = offset / |sin θ|`, hence at
   least `offset / sin 2° = 28.65 · offset` from `v` — farther than any proposal from a
   boundvert *outside* the band, which the closer-to-`v` arbitration therefore keeps
   regardless. A centreline with one banded flank and one unbanded one consequently
   looks identical gated and ungated. The suppression is observable only on a centreline
   **both** of whose flanking boundverts are banded, where pass 1 proposes nothing at
   all and pass 2 takes over. On a planar ring that forces a sliver somewhere (the
   sectors sum to `360°`), but it is perfectly reachable: on `triangulated_fan(720)`'s
   half-degree spokes, the ring beveled at `0°/179°/359°` has sectors `179°/180°/1°` —
   **all three** banded, so no boundvert on the ring proposes at all — and both backends
   place the `0°`-spoke centreline at pass 2's clamped projection `(0.00175, 0, 0)`,
   with the would-be feet at `offset / sin 1° = 11.45877` absent on both. Its contrast
   on the same fixture, `0°/178.5°/357°` (sectors `178.5°/178.5°/3°`, only the two flats
   banded), seeds instead from the *unbanded* sliver boundvert's own foot at
   `offset / sin 3° = 3.82146` while the banded flank's would-be `7.64040` stays absent
   — the gate firing on one flank and not the other within a single ring. All of this is
   held by the running arm
   `bevel_edge_square_grid_degenerate_band_boundvert_pair_seeds_from_pass_two_flat_fan`
   (`bevel_pipe_gate_reachability.rs`), with the whole seed set asserted absent at
   `profile 0.94`.

   **The band is on the *direction* angle, so it is symmetric.** Every reading above is
   a near-**pinched** sector (`θ_swept` near `0°`), whereas §8.9.1's straight panel is
   usually pictured as a near-**flat** one (`θ_swept` near `180°`). They are the same
   class: the test is on `θ_dir = 180° − θ_swept` (§7.5.1, "Three regimes") and the band
   is `2°` wide at **both** ends of `θ_dir`'s `[0°, 180°]` range, so
   `θ_swept ∈ (178°, 182°)` and `θ_swept` within `2°` of `0°` are suppressed alike. An
   implementation that bands only the flat end silently loses the pinched half of the
   class.

   **One honest caveat: `2.0000°` exactly is a boundary straddle, not a band
   mismatch.** On the constant itself the two sides fall opposite ways — `loopmesh`
   reads the sector as non-straight and carries case 3's foot
   `offset / sin 2° = 28.65 · offset` (`(5.73073, 0, 0)` at `offset 0.2`), the reference
   reads it as straight and does not. The gap is `473 132` canonical quanta and the
   element census is **identical** on both sides, so only the seed moves. A sweep of
   `n ∈ [168, 196]` — sliver `2.1429°` down to `1.8367°`, about `0.011°` per step —
   agrees at **every** sample except `n = 180`. That is the signature of a measure-zero
   input on which the two sides' strict-versus-non-strict comparison (or the last bit of
   each side's own angle evaluation) resolves oppositely, not of a band sitting at a
   different angle. It is pinned separately and `#[ignore]`d as
   `bevel_edge_square_grid_two_degree_sector_straddles_the_meet_band_edge_flat_fan`, and
   it is **not** a property of the double-banded configuration: the same divergence
   fires on `triangulated_fan(720)` at spokes `0°/90°/358°` (sectors `90°/268°/2°`),
   where no banded flat pair exists at all. Nor is it a property of slivers as such —
   `2.5°` and `3°` slivers agree on both backends.

**Pass 1, assembled.** The four cases and the arbitration below, as one loop — this is
the whole of pass 1, and nothing outside it writes a seed until pass 2 runs.
(`n_ring` below **is** [§7.6.3](07-06-03-patch-face-and-width.md#patch-face-ring-gate)'s ring size `n`, evaluated on
the enlarged ring — not a second quantity. The subscript is a local reminder that a
firing miter has already grown it past the beveled-edge count `s`; §7.6.3's warning
against phrasing any ring gate in terms of `s` applies here verbatim.)

```text
   n_ring := the ENLARGED ring's boundvert count    // s beveled edges PLUS the miters'
                                                    //   additions (+2 per PATCH, +1 per
                                                    //   ARC).  n_ring >= s, equal only
                                                    //   on an all-SHARP ring.  There
                                                    //   are n_ring grid sectors too —
                                                    //   one per B_i -> B_{i+1}.
   seed[0 .. n_ring)     := (undefined)             // one per grid sector
   seed_set[0 .. n_ring) := false                   // has this sector been seeded yet?

   i := 0                                           // ring position 0 is the ring's
   while i < n_ring:                                //   canonical first boundvert
       B_i := the boundvert at ring position i      //   (§7.6.1.2's origin)

       if B_i is a patch start:                     // CASE 1
           set seed[i]   <- mid(B_i,     B_{i+1})
           set seed[i+1] <- mid(B_{i+1}, B_{i+2})
           i := i + 3                               // STEPS OVER B_{i+1}, B_{i+2}
           continue
       if B_i is an arc start:                      // CASE 2
           set seed[i] <- B_i's arc profile MIDDLE control point
           i := i + 2                               // STEPS OVER B_{i+1}
           continue

       // CASES 3 / 4 — the gate, evaluated BEFORE any foot is computed.
       kind := classify(edge_in(i), edge_out(i), v)      // §8.9.1's three-way test
       if kind != NON_REFLEX:                       // CASE 4: reflex, straight,
           i := i + 1                               //   degenerate — no proposal,
           continue                                 //   pass 2 will fill

       // CASE 3 — two feet, one per bounding edge.
       if foot(line_of(edge_out(i)), through B_i parallel to edge_in(i))  exists:
           propose it for seed[i]
       if foot(line_of(edge_in(i)),  through B_i parallel to edge_out(i)) exists:
           propose it for seed[i-1]                 // i-1 wraps to n_ring-1 at i = 0
       i := i + 1

   // "set seed[k] <- x"       is:  seed[k] <- x;  seed_set[k] <- true
   // "propose x for seed[k]"  is the arbitration below:
   //     if not seed_set[k]:  seed[k] <- x;  seed_set[k] <- true
   //     else:                seed[k] <- whichever of {seed[k], x} is nearer v
```

**The lap is linear from a pinned origin, and the skip is positional — not a
"consumed" flag.** Three properties of the loop's shape decide seeds, and an earlier
revision of this block stated the third one in a way that disagreed with the prose
around it:

- **Where it starts is pinned.** Ring position `0` is the ring's canonical first
  boundvert — [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin)'s origin, the same index-0 every other ring
  walk in §8 uses. The pass is not rotation-invariant (see the last bullet), so an
  implementation that starts the lap anywhere else can produce different seeds on the
  same ring.
- **It is one lap, and the cursor and the index advance together.** A patch start
  advances both by three, an arc start by two, every other boundvert by one. So a
  boundvert a patch or an arc swallowed is **never visited *after* being
  swallowed**, rather than visited and then discounted: there is no flag consulted at
  a later iteration, and consequently no way for a skip to retract a proposal that
  has already been made. (`seed_set[]` above is *not* that flag — it records which
  **sectors** are already seeded, and it is what the arbitration reads.) The "after"
  is load-bearing at the ring's end, because boundvert references are cyclic: a
  start in one of the last two positions swallows `B_0` (a patch at `n_ring − 1`
  swallows `B_0` and `B_1`; a patch at `n_ring − 2` and an arc at `n_ring − 1` each
  swallow `B_0`), and the lap visited those boundverts at `i = 0` / `i = 1` long
  before it reached the start. Those visits happened, and any proposals they made
  **stand** — the swallow only prevents a *second* visit. The next bullet's
  resolution depends on exactly that.
- **Only a patch start in the *last* position runs off the end of the lap, and its
  trailing seed index is not wrapped.** Keep two kinds of indexing apart
  here. **Boundvert** references are cyclic — the ring is a cycle, so `B_{i+1}` and
  `B_{i+2}` are always well defined and the two midpoints are always computable.
  The index arithmetic on `seed[]` is **linear**: at `i = n_ring − 1` a patch's
  *second* write addresses one past the last sector, and the right action is to
  **drop that write**, not to wrap it back onto `seed[0]`. Sector `0`'s seed on such
  a ring is whatever the lap's earlier boundverts proposed for it (`B_0` and `B_1`
  *were* visited, at the top of the lap — see the previous bullet), or pass 2's fill;
  a wrapped write would overwrite that with a value the reference never produces.
  (Only case 3's `seed[i-1]` wraps, and only at `i = 0`, where the sector *before*
  the first boundvert genuinely is the last one.) The two neighbouring positions
  need no special handling at all: a patch at `n_ring − 2` writes `seed[n_ring − 2]`
  and `seed[n_ring − 1]`, both in range, and an arc start at `n_ring − 1` writes its
  one seed in range; in each case the step simply ends the lap. This is read off the
  reference's control flow rather than measured — no
  fixture places a miter start in the last two ring positions — so treat it as the
  guide's reading, but do not substitute the modular guess for it.

Note the two independent reasons a case-3 boundvert can still end up proposing
nothing: the **gate** (`kind != NON_REFLEX`, which never computes a foot) and the
**existence test** on each foot (a (anti)parallel pair, whose foot is at infinity).
The gate is per boundvert; the existence test is per candidate, so a boundvert can
propose for one of its two centrelines and not the other. Also note that `classify`
is called on the boundvert's **own** pair of bounding edges — `edge_in(i)` and
`edge_out(i)`, the same pair the two candidate constructions use — not on the sector
whose centreline is being seeded.

**Arbitration: closer to `v` wins.** `CL_i` can receive proposals from *both* of the
boundverts that bound sector `i` — from `B_i` via its `edge_out`, and from `B_{i+1}`
via its `edge_in` — and those are two points on **the same edge line**. It can also
have been seeded already by a patch or an arc. Whenever a proposal lands on a
centreline that is already set, the surviving seed is whichever of the two is
**closer to `v`**. This rule is uniform: it does not care whether the incumbent came
from a patch, an arc, or the other sharp neighbour.

That said, the patch / arc incumbent is a leg you will never reach, and it is worth
knowing so rather than re-deriving it: the only boundverts that ever propose for
`seed[k]` are `B_k` and `B_{k+1}`, and a patch or an arc that set `seed[k]` has
either *been* one of those two or **consumed** it (case 1 consumes `B_{i+1}` and
`B_{i+2}`, case 2 consumes `B_{i+1}`). So a patch- or arc-set seed is never contested
on a lap where the start precedes its own sectors — which is every lap except one
carrying a **miter start in the last two ring positions**. That is the whole
carve-out class, and it is wider than just the ring-end patch: `B_0`'s case-3
back-write proposes for `seed[n_ring − 1]` (the one wrapping write, at `i = 0`), and
a patch at `n_ring − 1`, a patch at `n_ring − 2`, and an arc at `n_ring − 1` each
later write that same sector. In all three the miter's write is an unconditional
`set` that overwrites the earlier proposal, not a proposal that arbitrates. State
the rule uniformly (the reference does); just do not go looking for a fixture that
exercises the arbitrating leg.

> **The tiebreak is gross, not fine, at an oblique junction — and both proposals
> must actually be generated.** Do not treat closer-to-`v` as a rounding-level
> nicety, and do not treat "propose for both adjacent centrelines" as optional. The
> reason is the closed form in case 4: on a planar **disk** sector of swept angle `θ`
> (the boundvert's own wedge at `v`, as in case 4 — not the grid sector), both of
> that boundvert's proposals sit at parameter `offset / sin θ` along their respective
> bounding edges. That parameter is smallest at `θ = 90°` and **diverges at both ends
> of the range** — a very tight disk sector and a very open (near-flat) one each throw
> their proposals far out toward the far base vertex. So on a centreline whose two
> bounding boundverts have a near-flat disk sector and a moderately-open one
> respectively, the two proposals it receives sit
> **far** apart along the shared edge: the near-flat boundvert contributes
> the **far** one, its neighbour the near one, and closer-to-`v` keeps the
> neighbour's. (An earlier revision of this blockquote had that backwards, asserting
> the open sector supplied the near foot. It does not — `|t| = offset / |sin θ|`
> grows without bound as `θ → 180°`.)
>
> What makes generating *both* proposals load-bearing is exactly this asymmetry. A
> build that emits only one proposal per centreline (e.g. only the
> `edge_out`/"after" one) leaves precisely the centrelines bounded by the near-flat
> boundvert holding that boundvert's far proposal, with the neighbour's near one
> never computed — misplacing the centreline, and every rim row and interior sample
> it seeds, by a whole fraction of the spoke. Breaking the tie the other way does the
> same thing on the same centrelines. Either defect agrees with BMesh on an ordinary
> convex ring, where every disk sector is comfortably open and the two proposals for
> each centreline nearly coincide, and diverges **only** at the near-flat one — exactly
> the signature to watch for, and exactly what the `oblique_valence4_flat_apex` arms
> cited under case 3 measure. Note also that a centreline receiving only **one**
> proposal takes it unconditionally, however far out it lands: the tiebreak arbitrates
> between candidates, it never rejects one.
>
> **Reflex boundverts are not participants.** Per case 4 they propose nothing, so they
> never enter this arbitration. That matters here rather than only there because a
> reflex proposal, if one were generated, sits at a *negative* parameter — behind `v`
> — and negative parameters are not excluded by "closer to `v`"; a point behind `v`
> can be nearer to `v` than any legitimate candidate and would win. The exclusion has
> to happen in the classification gate, upstream of this rule.

**Pass 2 — fill the centrelines still unseeded.** Every centreline `CL_i` that pass 1
left untouched — the sectors whose bounding boundverts *both* proposed nothing, which
means **reflex-classified, straight, or degenerate** (all three of case 4's classes,
not just the last two), plus the sectors that patch and arc starts skipped past — is
seeded here, from sector `i`'s shared edge `E = edge_out(i)`. There
is no arbitration in this pass — it only fires where nothing was set:

```text
   if sector i has no shared beveled edge E:
       C_i = mid(B_i, B_{i+1})                            // nothing to project onto

   else if B_{i-1} and B_{i+1} are BOTH arc starts:
       C_i = the point on E's LINE where it meets the LINE through B_i and B_{i+1}
             SKEW:     the closest-approach point ON E's LINE  (same site rule as
                       case 3 — keep the foot on the edge, never the midpoint of
                       the closest pair)
             PARALLEL: no such point exists, and only then
                       C_i = mid(B_i, B_{i+1})

   else if B_{i-1} alone is an arc start:
       C_i = the point of SEGMENT E closest to B_i        // the EARLIER boundvert

   else:                                                  // includes the whole no-arc case
       C_i = the point of SEGMENT E closest to B_{i+1}    // the LATER boundvert
```

The last branch is the one a first implementation lives in, and it is worth reading
twice: with no arcs anywhere on the ring, a straight or degenerate sector (one no
boundvert proposed for) seeds its centreline by projecting **the later of its two
boundverts** onto the **segment** of the edge between them — clamped to the segment,
not to the infinite line. (A centreline bounded on both sides by reflex, straight or
degenerate boundverts *does* reach here: none of them proposed in pass 1 — see case
4. The clamp to the segment is what keeps such a centreline on the beveled edge, in
front of `v`.)

> **Scope note — what is and is not pinned.** The **seeding machinery** above is
> pinned to the depth a build needs: the boundvert-granularity pass, the sharp
> boundvert's two candidates and which centreline each lands on, the closer-to-`v`
> arbitration, the skip-ahead, and the *firing conditions* of every branch of pass 2
> — each branch fires exactly where this subsection says it does. Two things inside
> that machinery are **not discriminated by measurement**, and are flagged where they
> live rather than only here: (i) pass 2's **two-arc branch's meet-versus-midpoint
> outcome** — every fixture reaching that branch is planar, and there the meet fires
> *and* coincides with the midpoint, so the arm reading the value cannot tell the two
> apart and the skew leg is untested (see the two-arc account below and §7.5.1's
> line-choice roster); and (ii) the **ring-end skip** arithmetic of the third bullet
> above, read off the reference's control flow because no fixture places a miter
> start in the last two ring positions. The input that cases 1 and 2 read —
> **what makes a boundvert a patch start or an arc start, and what an arc's profile
> *middle* control point is** — comes out of the outer-miter construction of §8.9.2 /
> §8.9.2.1 and is now pinned to implementable depth in the *arc/patch seed-input
> resolution* immediately below (see [that subsection](#arc-patch-seed-inputs)). So:
>
> - **A ring with no arc starts and no patch starts** — every boundvert sharp,
>   straight, or reflex — is buildable end-to-end from pass 1's case 3 and case 4,
>   pass 2's last branch, and the patch lattice above. That is the case a first
>   `loopmesh` implementation should target, and it is *not* a toy: straight and
>   reflex sectors occur routinely in such a ring and are fully covered — both
>   propose nothing in pass 1 and are picked up by pass 2's clamped projection.
> - **A ring carrying an arc or a patch** is **also** buildable now: the arc/patch
>   classification and the arc's middle control point are resolved below, so cases 1
>   and 2 and pass 2's reachable arc branch all have their inputs. Pass 2's two-arc
>   branch needs two arc starts flanking one sector, which the outer miter alone
>   cannot supply (§8.9.1) but two adjacent firing **inner** miters can — a narrow
>   trigger, not a dead path (see the classification below).
>
> (Note that "straight sector" is a specific angle classification — the sector whose
> two bounding edges are collinear through `v` — not a synonym for "unmitered".)

<a id="arc-patch-seed-inputs"></a>

**Resolving cases 1 and 2 — the arc-start / patch-start seed inputs.** The two
skip-ahead cases of the pass above each read one input the seeding machinery does
not itself compute: *which* boundvert is a patch start or an arc start, and — for
the arc — *what point* case 2 seeds its one centreline to. Both come straight out
of the outer miter (§8.9.1, §8.9.2), and are pinned here to the depth cases 1 and 2
need. This closes the last gap in the square parallel-offset grid: a ring carrying
an arc or a patch is now buildable, not only the arc-free / patch-free ring of the
scope note above.

**Classification — a boundvert is tagged exactly where a miter fires.** There are
**two** tagging paths, not one, and only the first is limited to a single boundvert
per ring. Both are already stated in §8.9; what is new here is that *either* of them
supplies cases 1 and 2 with their input.

**Path 1 — the outer miter (at most one per ring).** The reflex sector's leading
meet-point boundvert `B_1` (§8.9.2) is tagged when three conditions hold:

1. the junction has `s ≥ 3` beveled edges — fewer forces `SHARP` regardless of the
   parameter (§8.9.2);
2. the sector is *the* reflex sector by §8.9.1's **signed 3-D test**
   (`cross · n_ref < 0`, evaluated in the genuine vertex-normal frame, past the
   firing margin — the reported `216°` five-fan does not qualify, and §8.9.1 is
   where to read why that is not a statement about the span's size);
3. `miter_outer` is not `SHARP`.

When all three hold, that reflex sector's `B_1` is tagged:

- a **patch start** if `miter_outer = PATCH`. The miter has already inserted the two
  extra boundverts `B_2`, `B_3` (§8.9.2), so the ring reads `… B_1 B_2 B_3 …`
  across the sector, and `B_i = B_1`, `B_{i+1} = B_2`, `B_{i+2} = B_3` in case 1's
  indexing.
- an **arc start** if `miter_outer = ARC`. The miter has inserted the single partner
  `B_3`, so the ring reads `… B_1 B_3 …`, and `B_i = B_1`, `B_{i+1} = B_3` in case
  2's indexing.

Because a junction has **at most one reflex sector** (§8.9.1), path 1 tags **at most
one** boundvert per ring.

**Path 2 — the inner miter (any number per ring).** This is the path an earlier
revision of this subsection missed, and it is the reason the pass-2 two-arc branch is
not dead code. When `miter_inner ≠ SHARP`, the leading boundvert of **every
non-reflex ("inner") corner** of the ring — non-reflex, and not *straight*, in
§8.9.1's own three-way classification, since a straight sector fires no miter at all
— is tagged an **arc start**, and the miter inserts that corner's single partner
boundvert after it, exactly as the `ARC` case of path 1 does. Two differences from
path 1 matter here:

- **No `s ≥ 3` gate.** The `s ≥ 3` condition suppresses the *outer* miter only; an
  inner miter fires at a beveled-valence-2 junction as readily as at a wide one.
- **No uniqueness.** There is only ever one reflex sector, but a ring can have many
  non-reflex corners, and the inner miter fires at *each* of them independently.
  A ring carrying `m` firing inner miters carries `m` arc starts.

There is no inner *patch* form: `PATCH` and `ARC` coincide at an inner corner (see
the `miter_inner` row of §1.2's parameter table, and §8.9.3), so path 2 only ever
produces arc starts, never patch starts.

**The ring-level count, then.** A ring carries at most one **outer** arc-or-patch
start and any number of **inner** arc starts; every boundvert neither path tags falls
to case 3 (sharp) or case 4. So the input the seeding pass reads is still not a
per-boundvert angle computation — it is a per-corner *"did a miter fire here?"* test,
answered once per corner while the ring is built, and cases 1 and 2 simply read the
resulting tags. (§8.6.3.1(6) A.6 reads the *same* tags for a different purpose: a
tagged boundvert's custom profile bypasses the orientation walk and samples forward
from the miter spacing.)

**The arc's profile middle control point — case 2's `C_i`.** For `ARC`, the outer
miter stores the reflex sector's **original §7.6.2 meet-point** — the crossing of the
two flanking beveled edges' offset lines, *before* the end-reposition slides `B_1`
and `B_3` back — as the arc profile's **middle control point** (§8.9.2: the stored
arc midpoint, the circumscribing-square corner). That stored point is exactly what
case 2 seeds:

```text
   C_i  =  the reflex sector's stored §7.6.2 meet-point
        =  the arc-start B_1's profile MIDDLE control point
```

so the centreline of the arc sector (the span `B_1 → B_3`) starts at the
un-repositioned reflex crossing and then, like every other centreline, sweeps to `v`
in `h` steps. Two cautions carry over intact from §8.9.2:

- It is the **pre-reposition** crossing. The reposition step moves the arc *ends*
  `B_1` and `B_3`; it does **not** move this stored midpoint. So the seed reads the
  stored value directly — never `B_1`'s or `B_3`'s final (slid-back) position.
- The crossing must be built with §7.6.2 **case-1's edge-span cross-product** normal,
  not the reflex face's Newell normal. A reflex sector is a non-planar single-face
  sector, which is exactly where that choice bites: §8.9.2's worked failure mode
  starts the point `~0.3` unit off along the edge with the wrong normal, and that
  error then rides into every centreline vert the seed feeds. Fix it upstream in
  §7.6.2, not here.

> **In *this* branch `C_i` is also a chain vertex — do not carry the general
> "control point, not a point on the arc" reading in here.** That reading is the
> right one at a *round* profile and it was stated here without its scope, which
> made it false everywhere this subsection can be read. (f.5) is reached only
> through [(f.1) step 1](#adj-dispatch), which gates on the **square** exponent
> **and even `segments`** — and §8.9.5.1's
> [square-sentinel law](08-09-05-00-miter-profile.md#arc-square-sentinel) says that at the square exponent
> the chain runs *along the cell's two sides, through the corner*, and that at
> **even** `segments` the corner is one of the chain's own samples (the leg step
> `b` satisfies `n2·b = 1`, so index `n2` lands exactly on it). So under this
> branch's gate `C_i` is **both** the arc profile's middle control point **and**
> an emitted chain vertex — the seed point and a rim vertex are the same
> position, and an implementation that asserts they must differ will trip on
> every square-sentinel cap. The general statement lives in §8.9.5: whether the
> chain reaches the stored corner is a function of the exponent, reaching it
> exactly at the square sentinel and falling a fraction `2m − 1` short otherwise.

**The same seed, for an *inner* arc start.** Path 2's arc starts have a `C_i` of
exactly the same kind, and it is read the same way. §8.9.3 rebuilds each firing
non-reflex sector "exactly like an outer `ARC`": the sector's meet-point boundvert
`B_1` becomes the arc start with **its original position stored as the arc midpoint**,
and a partner `B_3` is added on the far flank. That stored value is the same object
as the outer miter's — the pre-reposition §7.6.2 meet-point of the corner's two
flanking beveled edges, carrying the same circumscribing-square-corner semantics
(§8.9.3: the corner the arc bulges *toward*, reaching it exactly at the square
sentinel — which, per the blockquote above, is the only exponent this subsection
runs at). So case 2 seeds
an inner arc start's centreline from that stored midpoint, and the first caution
above carries over verbatim: the inner reposition slides `B_1` and `B_3` out along
their beveled edges by `spread` and does **not** move the stored midpoint, so read
the stored value, never a final slid-back position.

The *second* caution does **not** transfer. It is specific to the reflex sector's
non-planar single-face geometry, which is what forces the edge-span cross product
over the face's Newell normal. An inner corner is not reflex and is an ordinary
sector, so its meet-point is built by §7.6.2's **ordinary case selection** — the
case chosen by its own in-between-edge counts, with case 1's shallow-direction-angle
exception applying as written. No override, and no reflex-specific normal choice, at
an inner arc start.

**Case 1's seeds read no new input beyond the classification.** For `PATCH`, case
1's two centreline seeds are the plain midpoints already stated — with the indexing
above they are `C_i = mid(B_1, B_2)` and `C_{i+1} = mid(B_2, B_3)`. `B_2` is the
retained meet-point promoted to a real ring vertex (§8.9.2.1); the two midpoints
straddle it. No arc control point is consulted — a patch's centreline seeds are
midpoints, full stop.

**Pass 2's arc-dependent branches — both reachable.** With the arc-start predicate
pinned, pass 2's first two branches resolve:

- **`B_{i-1}` alone is an arc start** — the sector *immediately after* the arc, whose
  predecessor boundvert is the arc start `B_1` (so its own earlier boundvert is the
  arc end `B_3`). This fires **only when that sector received no pass-1 proposal** —
  that is, when the sector's *later* boundvert fell to case 4 (reflex, straight or
  degenerate) and so proposed nothing. When that later boundvert **proposes** — which
  per case 3 means §8.9.1's test classified its disk sector **non-reflex** and not
  straight — pass 1 has already seeded the
  centreline from its parallel-offset proposal under the closer-to-`v` arbitration,
  and this pass-2 branch is skipped (pass 2 only ever fires where nothing was set). When
  it does fire, it seeds `C_i` from the *earlier* boundvert (the arc end), exactly as
  the branch is written. Note that the reflex route into this branch is a *live* one,
  not a curiosity: it is how a reflex-cornered ring gets its trailing-arc centreline
  placed on the beveled-edge **segment** instead of behind `v`.
- **`B_{i-1}` and `B_{i+1}` are BOTH arc starts** — a sector flanked by two arcs. This
  requires **two** arc starts on one ring, which the *outer* miter alone cannot supply
  (§8.9.1: one reflex sector per junction, hence one outer start). It is **reachable**
  via path 2 above: two *consecutive* non-reflex corners both firing inner miters put
  an arc start on each side of the sector between them (that sector runs from the first
  miter's inserted partner boundvert to the second miter's tagged corner boundvert).
  Trigger: `miter_inner = ARC` plus two adjacent inner corners.

  **On a planar mitered ring this branch's meet *fires*, and it coincides with the
  midpoint — which is exactly why the existing measurement cannot tell the two
  apart.** The geometry, first, because an earlier revision of this paragraph asserted
  the opposite and it does not survive: both boundverts bounding a two-arc sector are
  **miter-split** boundverts, and §8.9.3 (§8.9.2 for the outer form) places each of
  them by sliding `spread` along its own beveled edge **starting from the stored
  §7.6.2 meet point**. That meet point sits at perpendicular distance `offset` from
  *both* of its corner's flanking edge lines, and sliding along the shared edge's own
  direction does not change the distance to that edge's line. So each of the two
  boundverts sits `offset` **beside** `E`, never **on** it — the same fact §8.9.4.1
  leans on when it derives the apex closed form ("both endpoints stay `offset` off
  `E`'s line while sliding arbitrarily far along it"). The pair is therefore **not**
  collinear with `E`; and because the two boundverts come from the two corners
  flanking `E`, whose disk sectors lie on **opposite** sides of it, their two
  perpendicular offsets point to opposite sides and the line through them is **not
  (anti)parallel** to `E`'s line.

  That weaker claim — not "the pair line *crosses* `E`" — is the one that carries
  the argument, and the weakening is deliberate. In 3-D two non-parallel lines
  generically do **not** meet; they are **skew**, which is precisely the off-plane
  case set out below. Not-parallel is nonetheless enough, because it is exactly what
  makes the meet routine return a point: a true crossing when the junction is
  planar, and the closest-approach foot **on `E`** when it is skew. Do not read the
  condition as an exact-intersection test with "no crossing" as its refusal — that is
  the defect this paragraph exists to prevent, and it swallows the skew leg (see the
  single-refusal-test note that closes this branch).

  When the junction is **planar**, the two perpendicular offsets are exactly
  antiparallel and of equal length `offset`, so the crossing is reached at parameter
  `½` along the line through the pair: the meet **is** `mid(B_i, B_{i+1})`, exactly.
  That coincidence is an artefact of the **offset symmetry**, not of the slides — it
  survives unequal `spread` displacements along `E`, because it depends only on the
  two perpendicular components cancelling, not on where the feet sit.

[![Two 0.2 offsets on opposite sides of E put the planar crossing halfway between B_{i+1} and B_i.](../../assets/illustrations/planar-meet-light.webp)](../../assets/illustrations/planar-meet-light.webp)

*This view isolates the unit spoke `E` at 90° in the flat 12-fan.
Follow it up from the junction `v` at the origin to the upper dot.
The crosses mark `B_{i+1}` on the left and `B_i` on the right. The
heavy spans measure their perpendicular offsets from `E`. Each
offset is 0.2, so the line through the pair crosses `E` halfway
between them. The ring marks this crossing at (0, 0.3, 0) on the
intact spoke. For skew lines, use the point of closest approach
on the line of `E`.*

<details markdown>
<summary>Text diagram</summary>

```text
     flat 12-fan, spokes 0°/90°/180°, offset 0.2, spread 0.1.  E = the 90° spoke,
     the shared beveled edge;  B_i and B_{i+1} = the two miter-split boundverts.

                       E (the shared beveled edge, along the 90° spoke)
                       |
   B_{i+1}             |             B_i
 (-0.2, 0.3, 0)        |        (0.2, 0.3, 0)
        o------ 0.2 ---+--- 0.2 ------o  <-- meet = (0, 0.3, 0) = mid(B_i, B_{i+1})
                       |                     the line through the pair (y = 0.3)
                       |                     CROSSES E right THERE, at the '+', on
                       |                     this PLANAR station; the pair is neither
                       |                     collinear with E nor parallel to it
                       v   (the junction)

     Each boundvert is offset 0.2 from E's LINE (that perpendicular distance is what
     `offset` means for it, and the `spread` slide runs ALONG E, so it cannot change
     it).  Planar + equal offsets on opposite sides  =>  the crossing is at parameter
     1/2, i.e. the meet coincides with the midpoint.  Off-plane it does not.
```

</details>

  **What the measurement settles, and what it cannot.** The value on that station is
  read on both backends by
  `bevel_edge_inner_miter_square_band_seeds_the_arc_centreline_on_the_stored_meet_point_cube_corner_and_flat_fan`
  (`bevel_pipe_gate_reachability.rs`), which asserts the flank seed at `(0, 0.3, 0)` on
  the `0°/90°/180°` pipe ring and at `(0, 0.37321, 0)` on the `0°/90°/150°` reflex ring
  — the latter with the two boundverts `0.3` and `0.44641` out along `E`, so the value
  is a genuinely off-centre midpoint and not a symmetry fixed point — each with a
  `profile = 0.94` absence control. What that arm settles is the **seed value**. What
  it **cannot** settle is *which* of the branch's two outcomes produced it: on a planar
  ring the meet and the midpoint fallback are the same point, so the arm passes under
  either reading. Do not cite it as evidence that the meet is refused.

  **The genuinely unexercised leg is the *skew* one, and it does not fall to the
  midpoint.** Off-plane the two perpendicular offsets are no longer antiparallel, so
  the line through the pair and `E`'s line are generically **skew** — and a skew pair
  *does* have a designated point: the closest-approach point **on `E`'s line**. That is
  the same per-site convention case 3 states for its own feet ("when the two are skew,
  keep the foot on the edge line, not the midpoint of the closest pair"), the one
  §7.5.1's line-choice roster records for this family, and the branch's pseudocode
  above spells it out. Only a genuinely **(anti)parallel** pair has no such point, and
  that needs the two perpendicular offsets to be *equal* — i.e. both flanking faces
  folded to the same side of `E`, a degenerate fold rather than an ordinary mitered
  ring. **Only that case falls to `mid(B_i, B_{i+1})`.** Every fixture that reaches a
  two-arc sector today is planar, so the skew leg is untested; leave it untested rather
  than collapsing it into the fallback, because off-plane the midpoint is *not* the
  answer and the difference is a whole perpendicular offset wide.

  One consequence for the meet routine itself, and it lines up with the emphasis the
  patch-interior lattice makes about **coincident versus parallel-but-distinct** lines
  (see ["Parallel" here means parallel-*but-distinct*](#square-lattice-parallel) — the
  two are separate cases and a routine that recognises only the coincident one
  mis-routes): here the **coincident** case cannot arise at all. The pair line lying
  *on* `E` would need both boundverts on `E`'s line, and both sit `offset` off it. So
  this branch needs exactly one refusal test — **directions (anti)parallel** — and
  never a shared-point test; and a routine that reserves its refusal for coincident
  lines will refuse nothing here, which happens to be right, while a routine that
  refuses on any non-crossing pair will wrongly swallow the skew leg.

> **What is now buildable.** With the classification and the arc middle control point
> pinned, the (f.5) parallel-offset square grid is buildable end-to-end for a ring
> carrying an arc start (case 2, its trailing sector seeded by a pass-1 proposal
> or — when that sector's later boundvert falls to case 4, i.e. is reflex, straight or
> degenerate — the pass-2 arc branch) or a patch start (case 1), in addition to the arc-free / patch-free ring
> already covered by the scope note above. Counts are no longer a restriction: path 2
> admits **`m`** inner arc starts on one ring, and the same case-2 machinery simply
> applies **per start** — each tagged corner seeds its own centreline from its own
> stored middle control point (the inner form of `C_i`, pinned in *"The same seed, for
> an inner arc start"* above), and the starts do not interact except where two of them
> are adjacent. That adjacency is exactly the two-arc pass-2 branch, which needs the
> narrower `miter_inner = ARC` + adjacent-inner-corners trigger described above and
> is not exercised by the outer-miter fixtures.
