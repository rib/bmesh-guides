# 8.5 [V-ADJ] Adjacency-grid vmesh fill (`vmesh_method == ADJ`) — the forced `segments = 2` 3-way case

`ADJ` is the **default** vmesh method: instead of slicing the corner off flat
(`CUTOFF`, §8.3), it **rounds** it with a subdivided **adjacency grid** — the
rounded fillet most users expect from a bevel. Over the *same* [P] boundvert ring
(§8.2.1) and the *same* [S] profile chains (§8.2.2 / §8.3.6) the cutoff consumes,
ADJ tiles the corner *interior* with a quad grid that blends the arriving profile
strips into a smooth dome.

**Precondition, shared with cutoff: the ring has three or more boundverts.** ADJ
fills a corner only when `n >= 3`. A **two-boundvert** ring — a valence-3 terminal
(§8.3.0.1) or a **two-beveled-edge junction under sharp miters** (§8.3.0.3; `s == 2`
is a *typical* cause of `n == 2`, never a synonym for it — a firing inner miter
raises such a junction's ring to `n = 3` or `4` and it *is* then filled, §8.3.0.3's
own exception and §8.9.3.2(f)) — gets **no
grid, no centre vert, and no fill face** at any `segments`; its two boundary arcs
are **welded** into one shared chain that both arriving strips terminate on, and
the corner closes with no interior. Declining to fill there is correct — but
declining *without welding* leaves a `2 × segments`-edge hole, which is not.
§8.3.0.3 is the spec for that case, and it is the same spec cutoff obeys: `n == 2`
is the one corner where `ADJ` and `CUTOFF` are **bit-for-bit identical**.

This subsection distils ADJ to implementable depth **only for the simplest forced
case**: the **default-profile, `segments = 2`, 3-way junction** (the cube corner,
edges {0,1},{0,3},{0,4} at vertex 0). There the grid is small and
combinatorially **forced** — there is no interior triangulation or relaxation
freedom — so it is strictly A/B-comparable (§8.5.4). The steps beyond it are
distilled in §8.5.5: **larger `segments` at the same symmetric cube corner** (the
cubic subdivision-then-snap, §8.5.5.1–§8.5.5.4) and then the **general
non-symmetric / general-valence corner** (the centre-fullness + subdivision
relaxation stencil, §8.5.5.5). Both have non-unique interiors ⇒ Tier-2 invariants
(§8.5.5.6 / §8.5.5.7). The profile-grid variants — curved exponent, square,
square-in and pipe — are §8.5.5.5(f), with a worked numeric oracle at §8.5.5.8.

**The `seg = 1` degenerate.** The single flat patch face of §7.6.3 is the
`segments = 1` collapse of this machine: at one segment the chains are just their
two ring endpoints, the grid has no interior, and the "fill" is one polygon
spanning the ring. Everything below reduces to that when `segments = 1`. That
polygon spans **whatever ring it is given**, miter-enlarged or not — a `segments
= 1` junction under a non-sharp miter is still closed by exactly one n-gon, just
with more corners (§8.9.3.2). Segment count picks this **fill** *before*
`vmesh_method` is consulted, so neither [V-ADJ] nor [V-CUTOFF] is reached here.

> **That last sentence is about the *fill*, and only the fill — `vmesh_method` is
> still read at `segments = 1`.** Do not promote it to "`vmesh_method` is
> irrelevant at one segment". `CUTOFF` normalises **both miter modes to `SHARP`
> up front**, keyed on the argument alone with no `segments` qualifier (§8.3.0.3),
> so at one segment `vmesh_method` still decides whether the polygon this
> paragraph describes spans a mitered ring or a sharp one — measured on the cube
> corner, `ADJ` → `16 / 24 / 10` and `CUTOFF` → `13 / 21 / 10`. The full
> two-halves breakdown is §8.9.5's
> [`ADJ`-restriction box](08-09-05-00-miter-profile.md#miters-need-adj); this is where implementors arrive
> looking for the one-segment degenerate, so the caveat is repeated here.

## 8.5.1 The tri-corner special case (what makes the cube corner forced)

A **3-boundvert** junction that clears the dihedral-band gate below — the
symmetric equal-offset cube corner is its *defining* shape, but not its *only*
one — is filled by a dedicated **tri-corner** construction rather than the general
relaxation. The trigger conditions, all of which the default-profile equal-offset
cube corner meets (and which an oblique, absorbed-leg, or reflex-sector corner can
also meet — see the note after this list), are:

- the junction has exactly **3 boundverts** (`count == 3`). This counts
  **boundverts, not beveled edges**. A junction with a fourth, *unbeveled* leg
  **absorbed** into one sector (§7.6.1) still has three boundverts and still
  qualifies — its `edgecount` is `4` while its boundvert count stays `3`. The
  test keys on the ring, not the disk.
- all **beveled** edges carry the **same offset**. Exactly: the reference
  `ref` is the **left** offset at `v` (§7.9.1: the side toward the spoke in the
  previous slot) of the spoke in **slot 0 of the spoke array of
  [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin) step 2** — whichever
  spoke occupies that slot, beveled or not. Each **beveled** spoke's own left
  offset `o` at `v` must then satisfy `|o − ref| ≤ 1e-6`: an **absolute**
  tolerance, **inclusive**, evaluated in single precision. Right offsets are
  never compared. The offsets are read when the fill is built, so they are the
  §7.6.4-reconciled values wherever a chain was reconciled, and otherwise the
  §7.9.1 values (`offset` itself under `OFFSET`). The comparison is not the
  symmetric one "same offset" suggests: an unbeveled spoke carries offset
  **zero**, so a junction whose slot 0 is unbeveled has `ref = 0` and fails as
  soon as any beveled spoke's left offset exceeds `1e-6`, which in practice is
  outright. Slot 0 is fully determined by §7.6.1.2, and so is the consequence: on a
  **closed** fan the seed is the first *beveled* spoke (no radial-1 spoke exists to
  outrank the beveled clause), so on a **closed, unreversed** junction slot 0 always
  holds a beveled spoke and the test does collapse to the symmetric reading — a
  partially beveled *closed* junction is **not** refused. The refusal bites on
  exactly two shapes: an **open fan** whose radial-1 seed is unbeveled, and a
  junction whose aggregate winding vote **reverses** the array (§7.6.1.2 step 2),
  which moves the seed to the last slot. §8.5.5.5(f.1)'s refusal list states it in
  the form to implement, and §8.5.5.5(f.5)'s
  [reachability box](08-05-05-05e-parity-and-profile-variants.md#even-n-weld-reachability) works a closed partially-beveled
  witness that clears it;
- the corner sits in an **admissible dihedral band**, measured **per edge over
  *all* the vertex's face-bearing edges** (beveled and unbeveled alike, so the
  absorbed leg's own fold is one of the measured edges). "Face-bearing" is the
  exact membership rule, and it is also what `edgecount` below counts: under an
  edge bevel, every edge at `v` carrying **at least one face** is scanned, while a
  **wire** edge (no faces at all) is dropped from the scan *and* from `edgecount`,
  so it can neither occupy a near-flat slot nor move the target:
    - classify each edge by the magnitude of its **signed face dihedral** — the
      deviation-from-flat angle between its two incident faces (`0` when the two
      faces are coplanar). An edge is *in-plane* when that magnitude is `≤ π/4`
      and *too-folded* when it is `≥ 3·π/4`;
    - an edge that has **no dihedral to measure** — a boundary edge with one
      face, or a non-manifold edge with three or more — is **not** an
      "unmeasurable" case that defers to some other test. It reads as a fold of
      **exactly `0`**: in-plane, contributing nothing to the sum. See the
      [no-dihedral box](#tri-corner-no-dihedral) below — this is the case §8.5.1
      previously left unstated;
    - **no** edge may be too-folded (`≥ 3·π/4`): one hard crease at the vertex
      disqualifies the whole corner;
    - **exactly `edgecount − 3`** edges may be in-plane (`≤ π/4`). For a bare
      3-edge corner that is zero; for a 3-beveled-plus-one-absorbed-leg corner it
      is exactly **one** near-flat edge;
    - the folds' **signed** sum `Σ` must satisfy `| |Σ| − 3·π/2 | ≤ tol` — the
      target is matched against the **magnitude of the signed sum**, *not* against
      a convex-positive signed sum, and *not* against a sum of magnitudes. `tol`
      is `π/4` at every exponent **except the outward square**, where it tightens
      to `π/16`; the *inward* square (`EXP_SQUARE_IN`) keeps `π/4`. Both halves of
      that clause are load-bearing and are unpacked in the boxes below
      ([total-angle convention](#tri-corner-total-angle),
      [tolerance clause](#tri-corner-tolerance)).
- `affect == EDGES` (the tri-corner snap is an edge-bevel construction) and the
  profile is the default superellipse family (not a custom curve).

When these hold, the fill is built in a **canonical unit frame** and mapped into
the actual corner, which is exactly why it is forced: the connectivity is fixed
by the construction, independent of the corner's precise geometry.

Four boxes follow, and together they are the normative reading of the band:
[total-angle convention](#tri-corner-total-angle) (why `|Σ|`, and why the sum
inside it is still signed), [mis-wound junction](#tri-corner-miswound) (how a
locally dissenting face can move the sum where a global inversion cannot, and
what that reading does and does not determine — with its
[walk-direction sub-box](#tri-corner-walk-direction) on the one datum the whole
mis-wound reading hangs off),
[no-dihedral](#tri-corner-no-dihedral) (what a boundary or non-manifold edge
contributes), and [tolerance clause](#tri-corner-tolerance) (which of the two
square exponents tightens the window). Nothing else stands between a 3-boundvert
junction and the tri-corner fill: there is **no** position-only geometry test that
could admit a corner the band's clauses decline, and none that supplements them
when a fold happens to be missing. Read that as a statement about **admission
paths**, not about the verdict's arity — the predicate these clauses feed is
*three-valued* (**fires** / **doesn't apply** / **refused**), the two negative
answers route differently, and a "doesn't apply" corner still reaches the
tri-corner family through §8.5.5.5(f.1) step 4's shortcut. Read
[(f.1)'s three-valued predicate](08-05-05-05e-parity-and-profile-variants.md#adj-dispatch) before collapsing any of this into
a boolean.

<a id="tri-corner-total-angle"></a>

**The total-angle convention: match `|Σ|`, not `Σ`.** The band accumulates a
**signed** fold per edge and then takes the **magnitude of the accumulated sum**
before comparing it with `3·π/2`. Two decisions are packed into that sentence, and
they do different jobs:

```text
    sigma    =  SUM over face-bearing edges of  signed_fold(e)   // SIGNED accumulation
    admitted <=>  abs( abs(sigma) - 3*pi/2 )  <=  tol
                       ^^^^^^^^^^
                       the magnitude, taken BEFORE the comparison

    the signed accumulation      : keeps each edge's sense RELATIVE to its neighbours
    the magnitude before compare : discards the shell's GLOBAL orientation
```

Drop the **magnitude** and you mis-refuse every inward-wound shell. Replace the
**signed accumulation** with a sum of magnitudes and you throw the test's entire
content away. Neither simplification is available. (The expression's outermost
`abs` is neither of the two: it is only the tolerance comparison written as a
two-sided bound, and every other window in this document is written the same way.)

*Why the magnitude — and why there is no inversion-invariant alternative.*
Each per-edge sign is a **convexity determination**, made from the two incident
faces' own winding-derived normals together with the direction one of those faces
walks the edge: positive when the pair creases convexly *with respect to that
winding*, negative when it creases concavely (§7.6.2 is where the walk-oriented
per-face sense is defined). That sign is therefore a property of the shell's
**orientation**, not of its shape. Reverse the winding of *every* face — turn a
solid inside out, or simply author the same surface with the opposite handedness —
and every term negates in lockstep, carrying `Σ = +3·π/2` to `Σ = −3·π/2`. The two
shells present **identical local data** at the corner, and want identical fills: a
solid's convex corner and that same corner seen from inside are the same
measurement. Taking the magnitude before the comparison is precisely what makes
the band blind to that global choice.

It is worth being blunt about the alternative a reimplementor will reach for.
There is **no** intrinsically inversion-invariant per-edge ordering in this
construction — no canonical "outward" side to re-base each fold against — that
would let an implementation carry a live convex-positive sign and skip the
magnitude. The per-edge sign genuinely flips under inversion, and the magnitude is
genuinely taken at the end. Correspondingly, the sum's **overall** sign is
unobservable: no downstream construction may branch on it.

*Why the accumulation is still signed.* What the magnitude discards is only that
overall sign. Each edge's sense **relative to its neighbours** survives untouched,
and that relative reading is the whole content of the clause:

- a **mixed** corner — one concave leg among convex ones, e.g. the inner corner of
  a square notch — sums to `±π/2`, so `|Σ| = π/2`: a full `π` off target and
  outside any window. It is **refused**, which is correct, because the cube-corner
  map has no meaning there. A sum of *magnitudes* would have read `3·π/2` and
  wrongly admitted it. (This is the case §8.5.1's earlier worked note gestured at,
  stated the right way round: the signed sum is needed to produce a correct
  **refusal**, not to avoid a spurious fail.);
- a **uniformly concave** trihedron — every leg creasing the same way, just the
  opposite way from a convex corner — sums to `∓3·π/2`, so `|Σ| = 3·π/2`, and is
  **admitted**. That is the inversion argument above read locally: such a corner
  *is* a convex corner viewed from the other side;
- the band's **hard** clauses police the rest — but *how much* they police
  depends on the edge count, and the difference is worth being exact about,
  because the obvious tidy claim is false past three edges.
    - **At a bare 3-edge corner (`edgecount == 3`) the sign structure is
      pinned — but the margin is exactly zero, so state the bound precisely.** A
      fold reaching `3·π/4` refuses the whole corner before the sum is ever
      formed (the clause is a refusal, not an exclusion from the accumulation),
      and **zero** edges may be near-flat, so all three folds have magnitude
      strictly inside the **open** interval `(π/4, 3·π/4)`. Now suppose the signs
      are mixed. Only one case needs bounding: `|Σ|` is invariant under negating
      *every* term, so the two-negative configuration is the exact mirror of the
      one-negative configuration and the two share a supremum. With one negative
      term, `|Σ| = |θ₁ + θ₂ − θ₃|`, whose supremum over the open box is
      `3·π/4 + 3·π/4 − π/4 = 5·π/4`.

      **That supremum *is* the floor — it does not sit below it.** The widest
      window's floor is `3·π/2 − π/4`, which is also `5·π/4`. The two numbers are
      equal, and the argument survives on **non-attainment alone**: both brackets
      are **open**, so no admissible fold reaches `3·π/4` and none drops to
      `π/4`, and every mixed-sign three-edge corner therefore lands *strictly*
      below `5·π/4`. Say this out loud rather than burying it, because it is what
      the claim rests on — **both bracket tests must be closed in the direction
      stated** (in-plane at `|fold| ≤ π/4`, too-folded at `|fold| ≥ 3·π/4`), at an
      exact float boundary. Spell either comparison strictly and the endpoint
      becomes admissible, the supremum is attained, and a mixed-sign three-edge
      corner sitting exactly on `5·π/4` is **admitted** — deviation exactly `π/4`,
      inside a `≤ π/4` window. The conclusion (at three edges `|Σ|` can only enter
      the window with all three folds creasing the same way, and the magnitude is
      doing nothing but discarding the shell's global orientation) is correct, and
      it is correct by a hair.
    - **With near-flat passengers (`edgecount ≥ 4`) it is not pinned.** Each
      passenger carries up to `±π/4` of its own, which is exactly enough slack to
      pay for a dissenting live fold. A four-edge corner with folds
      `+134°, +134°, −46°` and a near-flat `+45°` has exactly one in-plane edge
      (`= edgecount − 3` ✓), no fold at `135°` or beyond ✓, and `Σ = 267°`, so
      `| |Σ| − 270° | = 3° ≤ 45°`: the band **admits** it, with one live fold
      creasing against the other two. Nor is it a paper shape — the vertex's link
      is a spherical quadrilateral with interior angles `46/46/226/135` summing
      `453° > 360°`, so such a corner is realizable. Five edges give more room
      still (`+120, +120, −90, +45, +45 → 240°`).

  Two consequences for an implementor. **Do not** promote the three-edge argument
  into an "all live folds crease the same way" shortcut or debug assertion: it
  would refuse exactly the absorbed-leg corners this gate exists to admit. And do
  not look for a further clause that rules the mixed-sign four-edge corner out —
  there isn't one; the reference admits it, and the clauses above are the whole
  test. What justifies taking the magnitude is the **inversion argument** above,
  which is exact and independent of edge count. The hard clauses are a bound on
  each term, not a guarantee of sign agreement, and past three edges they
  demonstrably do not deliver one.

<a id="tri-corner-miswound"></a>

*The mis-wound junction — global inversion is always benign, local dissent need
not be.* If
**one** face at the junction is wound against its neighbours, its normal points
the opposite way from the one a consistently-wound shell would give it, so the
**two folds it flanks** are measured against a flipped normal. Two consequences,
and the second is where all the care is needed:

1. their **magnitudes** become the supplements `π − θ` of the true folds, not `θ`
   — and this half is **unconditional**, because the magnitude is symmetric in
   the two flanking planes;
2. their **signs** *may* read opposite to their contiguously-wound neighbours —
   *may*, not *do*. The sign is **not** symmetric in the two planes: it is fixed
   by a walk direction taken from exactly **one** of them, and *which* one is a
   datum the magnitude never consults. The
   [walk-direction box](#tri-corner-walk-direction) below is entirely about that
   datum, and it is the reason the mis-wound reading is weaker than it looks.

**Clause (1) fires no hard clause on any corner the band could otherwise admit
whose two flanked folds are both live** — automatic at `edgecount == 3`, and the
generic but not universal case beyond; where the dissenting face flanks a
near-flat passenger, clause (1) refuses on its own (see the second bullet of
*Summing the two flanked folds* below). On the flanked-live corners that, not the
right angle, is the general case. The two hard
brackets are **symmetric about `π/2`** (in-plane at `≤ π/4`, too-folded at
`≥ 3·π/4`), so supplementation maps the live middle bracket *onto itself*: if
`θ ∈ (π/4, 3·π/4)` then `π − θ ∈ (π/4, 3·π/4)` too. Every **live** fold a
band-passing corner carries keeps its bracket under mis-winding; the right angle
(`π − π/2 = π/2`) is not a special case, it is merely the fixed point of the
reflection. The absorbed-leg fixture of §7.6.6 shows it in numbers: its live folds
`83.8°/66.5°/68.6°` supplement to `96.2°/113.5°/111.4°`, and not one of them trips
a bracket. Supplementation can only trip a hard clause on a fold that was
*already* near-flat or *already* too-folded — that is, on a passenger, or on a
corner the band would refuse regardless.

So **(2) is the only *possible* discriminator** on any corner the band could
otherwise admit **whose two flanked folds are both live** — everything therefore
turns on how (2) is actually read.
"Possible" is doing work: there are mis-wound corners on which (2) fires on both
flanked folds and the two effects cancel, leaving the sum untouched. The two
subsections after the box next work out exactly when.

<a id="tri-corner-walk-direction"></a>

> **Which face supplies the walk direction — and why the answer is a
> construction-order artifact.** A fold's *magnitude* is the angle between the two
> flanking faces' winding-derived normals, which is symmetric: swap the two faces
> and nothing changes. Its **sign** is not symmetric. It is the sign of the
> **cross product of the two normals, taken in a fixed order, dotted against the
> direction one face walks the shared edge** (§7.6.2's walk-oriented per-face
> sense) — and both the cross-product order and the walk direction are taken from
> **one** of the two faces: the edge's **radial entry**, i.e. the face of the loop
> that edge's radial-**entry** pointer names — never its head, in the sense
> [`../RADIAL_EDGE_STRUCTURE.md`](../../RADIAL_EDGE_STRUCTURE.md) §6.5 reserves that
> word.
>
> That is a *storage* property, not a geometric one. On a pristine, append-only
> radial cycle the entry is the **last-attached** face (same §6.5), so on a
> mesh built face-by-face it is decided by build order, and on a mesh that has
> been through prior surgery it is decided by that surgery's append/re-seat
> history. Nothing about the corner's shape selects it.
>
> **The saving lemma: the choice is provably inert on a contiguously-wound
> edge.** Let the two flanking faces be `A` and `B`, with winding-derived unit
> normals `n_A`, `n_B`, and let `walk_A`, `walk_B` be the directions each walks
> the shared edge. Reading with `A` as entry gives `sign( dot(walk_A, n_A × n_B) )`;
> reading with `B` as entry gives `sign( dot(walk_B, n_B × n_A) )`, i.e.
> `sign( −dot(walk_B, n_A × n_B) )`. Contiguous winding is exactly the statement
> `walk_B = −walk_A`, and the two negations cancel: **the two readings agree.**
> Mis-winding is exactly `walk_B = +walk_A`, and then only the cross product
> negates: **the two readings disagree.** So
>
> ```text
>     entry choice matters  <=>  the edge is mis-wound
> ```
>
> and nothing weaker. On a consistently-wound mesh the band is **well-defined**:
> every edge reads the same sign whichever face happens to be its entry, the
> whole construction-order question never arises, and this box may be ignored. At
> a **mis-wound** edge the sign genuinely is order-dependent, and there is no
> further rule in the construction that pins it down.

**The per-fold arithmetic — a constant `π`, not `2·(π − θ)`.** Write the
contiguously-wound reading of a fold as `s·θ` (`s = ±1`, `θ = |fold|`). Mis-wind
one of its two faces and, by the box above, the fold reads

```text
    entry = the DISSENTING face   ->   s*(pi - theta)      shift  =  s*(pi - 2*theta)
    entry = the CLEAN face        ->  -s*(pi - theta)      shift  = -s*pi
```

Both share the supplemented magnitude of clause (1); they differ only in sign.
Two things to take from the right-hand column, and the second is the one the
obvious guess gets wrong:

- when the dissenting face **is** the entry the shift is `s·(π − 2·θ)`, which is
  **zero at `θ = π/2`** — on a right-angled corner mis-winding is then completely
  invisible to the sum;
- when the **clean** face is the entry the shift is `−s·π`: a **constant, one
  half-turn per flanked fold, independent of `θ`**. It is *not* `2·(π − θ)`. That
  expression measures from a baseline — "the supplemented magnitude, added
  positively" — that never occurs in either row, and it coincides with the truth
  only at `θ = π/2`, exactly the one figure the cube corner works. Use it at a
  non-right-angled corner and you get the wrong verdict: a four-edge corner with
  folds `+46/+46/+133/+45` (one in-plane ✓, none `≥ 135°` ✓, `Σ = 270°`, admitted
  clean) mis-wound on the face flanking the two `46°` folds reads `|Σ| = 90°` —
  **refused** — under the constant-`π` rule, but `|Σ| = 266°` — *admitted,
  deviation 4°* — under `2·(π − θ)`. (The refusal there really is the total-angle
  clause and not a bracket: the two flanked folds supplement to `∓134°`, still
  inside the live bracket, and the in-plane count is unchanged at `1`.)

**Summing the two flanked folds.** A dissenting face flanks exactly two edges at
the junction, so the shift in `Σ` is the sum of two of the rows above, and the
result depends on both entries *and* on the two clean folds' own signs:

- **both entries clean, both clean folds the same sign `s`** — the shifts add to
  a **full turn**: `Σ_miswound = Σ_clean − 2·s·π`. This case **refuses any corner
  the clean band would admit, at every edge count**. Admission means
  `|Σ_clean| ∈ [5·π/4, 7·π/4]`. If `s` opposes `Σ_clean`'s own sign the turn adds,
  giving `|Σ| ∈ [13·π/4, 15·π/4]` (deviation `≥ 7·π/4`); if it agrees, the turn
  subtracts, giving `|Σ| ∈ [π/4, 3·π/4]` (deviation `≥ 3·π/4`). Both are outside
  the widest window, so the branch does not need distinguishing in practice;
- **both entries clean, clean folds of opposite sign** — the two `π` shifts
  **cancel** and `Σ` is *unchanged*. Mis-winding is then invisible to the sum,
  and the corner is refused only if clause (1)'s supplementation happens to trip
  a hard bracket. It often does — a **near-flat passenger** flanked by the
  dissenting face supplements straight into the too-folded bracket and refuses
  the corner outright — but it need not. Take the
  [total-angle box](#tri-corner-total-angle)'s own mixed-sign four-edge corner,
  `+134/+134/−46/+45` with `Σ = 267°`, and mis-wind the face flanking the `+134`
  and the `−46`: those two become `−46` and `+134`, the other two are untouched,
  every bracket is still satisfied, the in-plane count is still `1`, `Σ` is still
  `267°`, and the corner is still **admitted**. Mis-winding left no trace;
- **either entry is the dissenting face** — that fold's shift becomes
  `s·(π − 2·θ)` instead, and at a right-angled fold it contributes nothing at all.

The upshot: **"a mis-wound junction is refused" is not a theorem.** It is the
first bullet's case, which is the case the fixture below happens to present. Say
that, and not more.

**What the pinned fixture measures.** On the mis-wound cube
(`Fixture::cube_one_face_inverted`, the four corners incident to the reversed
face) every fold is a right angle and every clean fold is `+π/2`. The reversed
face is the mesh's **first** face, so at each of its edges a later-attached
neighbour has displaced it from the radial entry: at all four straddling corners
both flanked edges have the **clean** face as entry. Both flanked folds therefore
take the constant `−π` shift, `Σ` moves by `−2·π` from the clean `3·π/2` to
`−π/2`, and `|Σ| = π/2` — a whole `π` off target, `3·π/4` outside even the widest
window. The corner is **refused**, and drops through to the general grid of
§8.5.5.5 by (f.1)'s refusal route. That refusal is genuinely the **band's** — the
in-plane count is `0 = edgecount − 3` and no fold reaches `3·π/4`, so the total-angle
clause is the only one that fires — and it is what
`bevel_edge_adj_square_in_weld_miswound_straddling_corners_decline_to_general_grid`
observes at every station on both backends.

**What that fixture does *not* establish.** It does not establish that a mis-wound
junction is refused *as such*. Re-attach the same reversed face **last** instead of
first and it becomes the radial entry at all four of its own edges; no fold flips
sign, `Σ` reads `3·π/2` again, and the band **admits** — at `EXP_SQUARE_IN` that is
the difference between the (f.4a) weld and the (f.4b) general grid, a whole-mesh
count difference, not a placement one. Nothing in this document pins that variant,
and an implementation should not be built to depend on either outcome.

**Two readings of signal (2), and how to tell them apart.** An implementation whose
per-face normal is canonicalised to the corner *ring's* wedge and left there —
every sector's plane turned to face the same way around the ring — discards signal
(2) altogether and **silently admits the mis-wound cube corner**, which is a
genuine bug and the trap this box exists to close. But a ring-relative reading that
canonicalises to the wedge and then **negates the plane of any sector whose own
loop cycle dissents from the ring's direction of travel** does *not* discard it:
that reading reproduces the "entry = the clean face" row above at **every**
mis-wound edge, deterministically and independently of attachment order — on
corners where the face's plane agrees with its wedge side; see §7.6.2's
non-planar-reflex note for the exception. It is one
determinate choice among the ones the reference's entry-dependent rule can land on
— the same choice on this fixture, on every consistently-wound mesh (where the
lemma makes all choices agree), and on any mis-wound edge whose entry is the clean
face. The experiment that would separate the two is exactly the re-attachment
variant of the previous paragraph; it is unpinned here.

> **Nothing downstream may depend on the sign.** Read it to reach the verdict and
> stop there. It is a property of the shell's inconsistency and of the mesh's
> attachment history rather than of its shape, and the band's own magnitude step
> has already declared the sum's overall sign unobservable
> ([total-angle box](#tri-corner-total-angle)). Never let a later construction
> branch on it, and never treat a mis-wound junction as a source of orientation.
>
> **Do not read this as §7.8.1(b).** That clause is a per-sector **loop-adjacency
> ballot over the stored spoke order**, used to decide which flank collapses; it
> is a different test on a different input, and the two agree only in keying off
> the same underlying fact (a face whose loop cycle dissents from its
> neighbours'). The half of the connection that does hold is **§7.6.2's
> walk-oriented per-face sense**, which is where this box's normals come from. The
> disclaimer is about the *reference's* rule only: a §7.8.1(b)-shaped **substitute**
> can nonetheless reproduce one branch of the entry rule — see the two-readings
> paragraph above.

<a id="tri-corner-no-dihedral"></a>

**A fold that does not exist reads as `0`, not as "unknown".** The band has **no**
"unmeasurable" verdict and **no** position-only geometry test to fall back on: the
band's clauses above are the whole of it, and nothing supplements them when a fold
happens to be missing. (Again this is about *admission*: what the clauses then
answer is (f.1)'s three-valued verdict, not a boolean.) Every face-bearing edge at `v` is
scanned, and an edge whose fold is undefined — a **boundary** edge (one face) or a
**non-manifold** edge (three or more) — contributes a fold of exactly `0`. Two
knock-on effects, both of which decide real corners:

- `0` is `≤ π/4`, so such an edge is counted **in-plane** and competes for the
  `edgecount − 3` near-flat slots. An open-fan junction that reaches the band with
  three face-bearing edges therefore carries **two** boundary edges against a
  required near-flat count of **zero**, and is **refused** — the general grid takes
  it;
- `0` is a **neutral** term: it pulls the sum neither way. The load-bearing half of
  that is "never *toward* `3·π/2`" — a corner carrying missing folds has to find
  the whole `3·π/2` in its remaining edges, with fewer of them to find it in.

Wire edges are the one exclusion, and they are excluded *completely* (see the
membership rule above): dropped from the scan and from `edgecount` together, so the
`edgecount − 3` target moves with them and the arithmetic stays consistent.

<a id="tri-corner-tolerance"></a>

**The tolerance clause keys on the *outward* square exponent only.** `tol` is
`π/4` by default and tightens to `π/16` **if and only if `r` is the outward-square
sentinel** (`EXP_SQUARE`, `r → ∞`, the value `profile ≥ 0.95` snaps to — §8.6.2).
The **inward**-square sentinel `EXP_SQUARE_IN` (`r = 0`, `profile = 0`) is **not**
"a square exponent" for this clause: it takes the ordinary `π/4` window, exactly
like every smooth exponent. Only one of the two square sentinels is named here.
That is the same distinction (f.1) draws for *dispatch*, but it must be re-checked
rather than inherited, because dispatch names **both** sentinels while the
tolerance names **one**.

The asymmetry is not an oversight. The tight window exists because the outward
square's fill is **three flat planes**, which visibly kink at a corner that is only
approximately orthonormal (§8.5.5.5(f.5)). The inward square's fill is the
degenerate **weld** of §8.5.5.5(f.4a) — it builds no interior surface at all, so
there is nothing to kink and no reason to be fussier than the smooth family.

The band is **one predicate with one tolerance rule**, so this reading is what
every site that asks it gets. There are exactly **two** such sites — (f.1) step 3
and step 4's shortcut — and three ways to arrive at one of them:

| where the band is asked | exponent it runs at | window it gets |
|---|---|---|
| §8.5.5.5(f.1) step 3 — the tri-corner gate | whichever exponent reached step 3 | `π/4`, or `π/16` at `EXP_SQUARE` |
| ↳ …that same evaluation read at square-in: §8.5.5.5(f.4a)'s edge-mode weld gate | `EXP_SQUARE_IN` | **`π/4`** |
| §8.5.5.5(f.1) step 4's shortcut back into the family | any exponent except `EXP_SQUARE_IN`, the shortcut's only exclusion — the outward square **is** admitted here | `π/4`, or `π/16` at `EXP_SQUARE` |

The middle row is indented because it is **not** a third evaluation: (f.1) step 3
*is* where the weld gate runs, the weld being what step 3's `EXP_SQUARE_IN` row
dispatches to once the band has fired.

So the (f.4a) weld gate runs on the **smooth** `π/4` window. Applying `π/16` there
— on the reading that `EXP_SQUARE_IN` is "a square exponent" — wrongly refuses
corners the reference welds.

**The "right-angled octant" is the *canonical* trigger, not the *only* one — a
reflex sector does not disqualify a corner.** The equal-offset convex cube corner
is the shape the construction was designed around and the easiest to picture, but
the gate above is strictly looser than "convex right-angled octant": it admits
**oblique** corners, corners with an **absorbed unbeveled leg**, and — the case
that most often trips an implementation — corners whose boundvert ring carries a
**reflex (`> 180°`) sector**. Nothing in the gate inspects ring convexity; the
fold that opens a reflex sector is just one more edge in the per-edge band, and as
long as that fold is neither too-folded (`≥ 3·π/4`) nor large enough to pull `|Σ|`
out of the `3·π/2 ± tol` window (`tol = π/4`, `π/16` only at the outward square —
[tolerance box](#tri-corner-tolerance)), the corner **is** tri-corner-eligible and
BMesh fills its cap with the cube-corner construction, **not** the general grid of
§8.5.5.5. Routing such a corner to the general grid instead — on the assumption
that "only the symmetric cube corner qualifies", or that "any reflex sector forces
the general fill" — is a **parity bug**: the two fills place the interior cap verts
at materially different positions (the topology is identical, so counts match and
the divergence is position-only), and BMesh takes the tri-corner one. §7.6.6 works
this exact case — a valence-4 junction whose wide reflex sector absorbs a folded
leg — against the oracle.

**Worked routing check (the valence-4 absorbed-folded-leg reflex junction, §7.6.6).**
Apex `v = (0, 0, 0.7)`, three beveled spokes toward azimuth `20°/90°/160°` on the
unit rim, and one **unbeveled** leg folded down to `z = −0.6` and absorbed into the
`> 180°` reflex sector between the `160°` and `20°` spokes (`offset = 0.2`,
`segments = 2`). Its four edges' dihedral **magnitudes** are `≈ 83.8°, 43.8°,
66.5°, 68.6°` — exactly one (`43.8°`) is `≤ 45°` (in-plane), matching
`edgecount − 3 = 1`; none reaches `135°`. The sum test the gate applies is over
the **signed** dihedrals, compared as `|Σ|` against the target (the
[total-angle box](#tri-corner-total-angle)) — and on this corner **both**
refinements are inert, for two separate reasons that are easy to conflate:

- the **signed accumulation** is inert because all four folds **crease the same
  way** (the absorbed folded leg included), so no term is negative and the signed
  sum coincides numerically with the sum of magnitudes;
- the **magnitude before the comparison** is inert because this shell is wound
  outward, so `Σ` is already positive and taking `|Σ|` changes nothing.

That sum, `≈ 262.7°`, sits `≈ 7.3°` off `270°`, inside the `±45°` window (this
corner runs the default circular profile, so `tol = π/4`).
Two checks an implementor should run on this same corner to confirm they have both
refinements, since the corner as given exercises neither:

- **re-run it on an inward-wound copy** (reverse every face). Every term negates,
  `Σ ≈ −262.7°`, and the corner must **still pass** — that is the magnitude
  step's job, and an implementation comparing a raw signed `Σ` against
  `+270°` reddens here;
- **flip any one of the three non-flat folds** so it creases the other way. The
  signed sum drops to `≈ 95°–130°` (depending which leg you flip: `262.7 − 2·θ`
  for `θ ∈ {83.8°, 66.5°, 68.6°}`), a **correct refusal** — while a sum of
  magnitudes is unmoved at `262.7°` and spuriously admits. That the flip refuses
  *here* is a fact about **these** fold magnitudes, not a general rule: a four-edge
  corner with harder live folds and a near-flat passenger paying for the dissent
  can carry a flipped sign and still be admitted, which is the point of the
  total-angle box's third bullet.

The gate **passes** on the corner as stated,
so despite the reflex sector this junction is capped by the cube corner of this
subsection — reproducing the oracle cap (both reflex-flank rim samples at
`(y, z) = (0.01791, 0.53448)`, differing only in world-`x`; centre at
`(−0.00863, 0.08679, 0.54741)`) exactly, whereas the general grid of §8.5.5.5
misses every interior cap vert by `0.015–0.056` world units.

**The unit frame.** Build the grid first for the **unit sphere octant** — the
corner with its three boundverts at the axis points `(1,0,0)`, `(0,1,0)`,
`(0,0,1)` and its profile arcs the quarter-circles on the three coordinate
planes. The unit octant's sphere is centred at the **unit origin**, so the origin
is the frame's *sphere centre*, not its corner: the corner of the unit frame — the
point the three axis points "round off" — is the unit body-corner `(1,1,1)`. The
map into the real corner must respect that. It sends the three axis points to the
three real boundverts `B_0, B_1, B_2`, the unit origin to the **corner sphere's
centre `c`** (§8.5.5.3), and hence the unit body-corner to the junction vertex `v`:

```text
   unit_to_corner : (1,0,0) -> B_0
                    (0,1,0) -> B_1
                    (0,0,1) -> B_2
                    (0,0,0) -> c        // the corner sphere's CENTRE, not v
                    (1,1,1) -> v        // implied by the three above
```

This is a single 3-D affine map (a "unit-cube map": the three axis directions map
to the three `c→B_k` directions, composed with the translation taking the unit
origin to `c`). The `(1,1,1) -> v` row is not an extra condition — it *follows*
from the other four for the equal-offset right-angled corner, because
`c = v + offset·(d_a + d_b + d_c)` and each `B_k − c` is `−offset` times one of the
inward edge directions, so the three axis images sum back to `v − c`. Keeping this
row in view is the cheapest way to catch the natural mis-statement
`(0,0,0) -> v`, which would put the unit sphere's centre *at the corner* and so
place every grid vert (the apex included) at twice its true distance from `v`.

**For an oblique / absorbed-leg / reflex corner, evaluate the map from its four
control points directly — do not first solve for `c`.** The map is the **fixed
unit-cube map determined by the four points `(B_0, B_1, B_2, v)`**: its three axis
columns are `½(B_i − B_j − B_k + v)` (each `i` with the other two `j, k`), and its
origin column — the `(0,0,0)` image — is `½(B_0 + B_1 + B_2 − v)`. On the symmetric
equal-offset right-angled corner that origin image *coincides* with the sphere
centre `c` above, which is why the `c`-centred description is exact there. On a
corner admitted only by the looser §8.5.1 gate (oblique, absorbed leg, or reflex
sector) the two need not coincide, but the construction still evaluates the **same
fixed formula** on `(B_0, B_1, B_2, v)` — so an implementor should build the map
from those four points and never route the general-fill centre solve into this
path. This four-point map, evaluated on the canonical unit-octant grid (§8.5.2) and
finished by the superellipsoid snap (§8.5.5.3), is exactly what reproduces the
§7.6.6 reflex-junction oracle.

Every grid vert is placed in the unit octant and then run through this one map.
Because the map is shared by all grid verts, the grid's *connectivity* never
depends on the corner's exact shape — only its *positions* do. And because the map
carries the unit sphere onto the corner sphere of §8.5.5.3, every unit-octant point
that lies on the unit sphere lands, exactly, on the surface §8.5.5.3 snaps to —
which is what makes §8.5.5.6's invariant (2) (superellipsoid membership) *true* of
this construction rather than merely asserted alongside it.

## 8.5.2 The unit-octant grid at `segments = 2`

The grid is indexed by a triple `(i, j, k)`:

- `i` — which sector / boundvert, `0 … s−1` (here `s = 3`);
- `j` — the **ring index**, `0 … floor(segments/2)`; for `segments = 2`,
  `j ∈ {0, 1}`;
- `k` — the **segment index along that sector's profile chain**, `0 … segments`;
  for `segments = 2`, `k ∈ {0, 1, 2}`.

Index `(i, 0, k)` is the boundary: `(i, 0, 0) = B_i` (a ring boundvert),
`(i, 0, segments) = B_(i+1)` (the next boundvert), and `(i, 0, 1)` is the lone
interior chain vert of sector `i` — the **[S] arc sample at the 45° point**
(§8.3.6), placed in the unit octant as the midpoint of the quarter-circle arc on
that sector's coordinate plane, i.e. the normalized `(axis_i + axis_(i+1))/√2`
direction snapped onto the unit sphere.

Index `(i, 1, 1)` is the **interior / apex** vert at the centre of the octant. In
the unit frame it starts at the symmetric body-diagonal point
`(1/√3, 1/√3, 1/√3)` and is then **snapped onto the superellipsoid** (the
unit-octant surface for the active profile `r`; for the default `profile = 0.5`,
`r = 2`, that surface is the unit sphere, and `(1/√3, 1/√3, 1/√3)` already has unit
norm, so the apex sits on the sphere along the body diagonal). At `segments = 2` no
Catmull-Clark subdivision is needed — the `segments = 2` control grid **is** the
final grid — so this apex placement is closed-form, not the output of a relaxation
loop.

*Cross-check against §8.5.1's map.* Running the unit body-diagonal point through
`unit_to_corner` (origin → `c`, body-corner `(1,1,1)` → `v`) puts the apex at
`c + (1/√3)·((B_0 − c) + (B_1 − c) + (B_2 − c))` = `c + R·normalize(v − c)`, which
is precisely §8.5.5.3's closed form for the apex — the two derivations agree
because the map carries the unit sphere onto the corner sphere. (Had the map sent
the origin to `v` instead of to `c`, this would land the apex at `2·offset` from
`v` along the diagonal instead of the correct `(√3 − 1)·offset ≈ 0.732·offset`;
see §8.5.1.)

**The forced equivalences.** The three sectors' grids **share** verts along their
seams, and this sharing is what makes the interior a single welded apex rather
than three separate centres. The equivalences for `segments = 2`, `s = 3` are:

- `(i, 0, 0)` of sector `i` **is** `B_i` — the ring boundvert, shared with the
  previous sector's `(i−1, 0, segments)` end (consecutive chains share their
  shared boundvert);
- the seam vert `(i, 1, 0)` of sector `i` **is** `(i−1, 0, 1)` — the previous
  sector's lone interior chain vert — so adjacent pinwheel quads share their seam
  edge rather than mint a duplicate;
- the three apex verts `(0, 1, 1)`, `(1, 1, 1)`, `(2, 1, 1)` are **one welded
  vertex** — the single central apex all three sectors' quads meet at.

So the distinct new verts the grid mints, beyond the [P]/[S] ring + chain verts,
are exactly **one**: the central apex.

<a id="index-canonical"></a>

**The general equivalence, and the index-canonical representative.** The three
bullets above are the `s = 3`, `segments = 2` instance of a rule that holds for every
valence and every segment count, and later sections ((f.6), and the relaxation
stencil of §8.5.5.5) need it in general. Write `h = ⌊segments/2⌋` and let the index
range be `i ∈ [0, s)`, `j ∈ [0, h]`, `k ∈ [0, segments]`. Then:

```text
   (i, j, k)  ==  (i+1, segments - k, j)          when  k > h        // seam forward
   (i, j, k)  ==  (i-1, k, segments - j)          when  j > h        // seam backward
   (i, h, k)  ==  (i-1, k, h)                     when  segments even, k < h
                                                                      // even mid row
   (i, h, h)  ==  (0, h, h)   for every i         when  segments even  // the apex
```

The first rule is the sector seam: past the halfway point of sector `i`'s chain, the
index is really a *ring* index of sector `i+1`. The second is that same seam crossed
in the other direction, and is the one a reader is most likely to be missing — it is
spelled out on its own below. The third is the second read at the one row (`j = h`) an
even segment count puts exactly on the seam. The fourth welds the apex.

**These four are a *precedence chain*, not an unordered set.** Their conditions
overlap on the triple that has left the domain on both axes at once, and which one
wins there is observable — see [the both-axes case](#both-axes-overrun) below for
the order and why it is the order it is.

<a id="seam-backward"></a>

**The backward seam, and why the list would be incomplete without it.** Rules 1 and 2
are exact mirrors: *exchange the two axis indices, then reflect the one that ends up
as the chain index*, stepping one sector forward when the **chain** index over-runs
and one sector **back** when the **ring** index does. Rule 1 is the one every
in-domain construction meets, because `k` is declared over `[0, segments]` and so
routinely exceeds `h`. Rule 2 looks unreachable by comparison, since `j` is declared
over `[0, h]` — but a construction does not have to *store* a triple to *query* one,
and two in this guide query past the far end of the ring axis:

- §8.5.5.5(d)'s `j`-axis read-back, whose stated form
  `(i, j, 0) == (i-1, 0, N_source - j)` is exactly rule 2 at `k = 0` and at the
  source resolution;
- the two-axis kernel of §8.5.5.5(d), which reads the **source** net at a ring
  position `pos_j = N − locate(q, g_prev)` (§8.5.5.5(d)'s
  [`locate`](08-05-05-05d-non-power-of-two.md#source-position-locate); the seam rules apply at the source
  resolution, so read `segments = N` and `h = N/2` throughout this section when
  chasing that reader). Writing the source position as `pos_j` rather than `j`
  matters here, because it is *not* the target ring index `j` — it is the
  reflected answer of a query put to the **previous** chain's tables. That
  position over-runs `h` exactly when `locate(q, g_prev) < N/2`, i.e. when the
  previous chain's source polyline has already accumulated more than the query
  fraction inside its own first half. Well-conditioned tables never do that for a
  reversed query, so this reader stays in range on ordinary geometry; a
  **saturating** source table ([§8.9.5.4(c)](08-09-05-03-outer-miter-cap.md#dyadic-is-not-sufficient)) makes it
  routine. Note which degeneracy does *not*: against the fully degenerate
  `[0, …, 0, 1]` fallback every reversed query lands within `1` of the ring
  origin, so that table over-runs nothing.

Three checks that the rule is the right one, all of which an implementor can run:

- **It subsumes rule 3.** Put `j = h` with `segments` even, so `segments - j = h`,
  and rule 2 reads `(i, h, k) == (i-1, k, h)` — rule 3 verbatim. Rule 3 is the
  boundary case of rule 2, not an independent fact.
- **It is silent at `j = h` when `segments` is odd, and must be.** The same
  substitution gives `(i-1, k, h+1)`, whose chain index exceeds `h`, so rule 1
  applies and carries it straight back to `(i, h, k)`. The composition is the
  identity — which is precisely why rule 3 is stated for even counts only.
- **One rewrite always suffices, but the image need not be *canonical*.** With
  `j > h` and `k ≤ h` the image `(i-1, k, segments - j)` has chain index
  `segments - j ≤ h`, so rule 1 cannot apply to it — but at an **even**
  `segments` its ring index `k` may be exactly `h`, and the canonical set excludes
  that (`j < h` is required at even counts). So the image can be a further alias.
  That is harmless, and the next paragraph is why.

<a id="read-domain"></a>

**The *stored* region, and why it — not the canonical set — is what a read may
target.** The canonical set is where values are **computed**. It is not the region
a lookup has to land in, and conflating the two produces a spurious guard. The
region that is *materialised* is wider:

```text
   stored:      0 ≤ j ≤ h ,   0 ≤ k ≤ segments        (the full chain axis)
   canonical:   the subset of it that no rewrite moves
```

After the grid is computed at canonical triples, a copy pass sweeps the **stored**
region and gives every non-canonical slot in it the value of its canonical
representative. So a read may land on any stored triple — canonical or not — and
get the right value; what it must never do is land outside the stored region,
where nothing was ever written. Two facts make that safe, and both are worth
checking against your own index code because they are exactly what a hand-written
guard tends to break:

- **Every rewrite lands in the stored region in one step.** Rule 1's image has
  ring index `segments − k < h + 1`; rule 2's has ring index `k ≤ h`. Neither can
  produce a ring index above `h`, which is the only way to leave storage.
- **The copy pass is order-independent.** From a *stored* non-canonical slot, one
  further rewrite always reaches a canonical one, so the pass never copies from a
  slot it has not yet filled. (Verified exhaustively over `s ∈ [3, 8]`,
  `segments ∈ [2, 12]`, every triple in `[0, segments]²`: no exceptions.)

<a id="both-axes-overrun"></a>

**The both-axes triple is reachable, and it is *defined* — the earlier "state the
guard and reject it" prescription is retired.** Rules 1 and 2 rewrite toward
storage from the two different directions an index can leave the domain, and a
triple can leave it on both at once: the ring index out of canonical range (`j > h`
at odd `segments`, `j ≥ h` at even) **and** `k > h`. Such a triple is not exotic:
the two-axis kernel reads the quad corner `(ring_hi, chain_hi)`, and in the
saturating-source regime of [§8.9.5.4](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) both components
routinely exceed `h`.

*A worked station.* Target `segments = 5` against a source net of `N = 8`, with
the previous chain's table saturating and this chain's own table slow across its
first half: the corner read is `(ring, chain) = (5, 5)`. **The kernel reads the
*source* net, so the seam rules are applied at the source resolution — substitute
`segments := N = 8` and `h := N/2 = 4` into every rule of this section while
chasing this station**, which is the frame [the backward seam](#seam-backward)
sets out and the reason `5` is an over-run at all. Against `h = 4` the corner
over-runs on both axes.

**The rewrite that applies is the *forward* rule alone, applied once, with no
re-canonicalisation** — which means the list's four rules are a *precedence
chain*, not an unordered set. The arms are named rather than numbered below, because the
precedence order is *not* the order the rules are listed in above, and a second
numbering for one rewrite is exactly the confusion this block exists to remove:

```text
   apex      segments even and j == h and k == h   →  (0, h, h)
   identity  already canonical                     →  unchanged
   backward  k ≤ h  (only the ring axis over-ran)  →  (i-1, k, segments − j)
   forward   otherwise — the chain axis over-ran,
             alone or together with the ring axis  →  (i+1, segments − k, j)
```

(`forward` and `backward` are rules 1 and 2 of the equivalence list above and
`apex` is rule 4; rule 3 is subsumed by `backward`, as [the backward
seam](#seam-backward) shows. `identity` is not a rule of that list but the
"nothing rewrites" arm. Keep the list's numbering for the rules themselves —
every other reference in this guide uses it — and use these names only for
precedence.)

The `forward` arm's image `(i+1, segments − k, j)` has ring index
`segments − k < h + 1`, so it is **stored**. Its chain index is the original
*ring* index `j`, which exceeds `h` whenever the ring axis over-ran strictly —
odd `segments`, or even `segments` with `j > h` — and there the image is **not
canonical**, which is fine by the paragraph above. In the one remaining
sub-case, even `segments` with `j = h`, the image's chain index is exactly `h`
and the image *is* canonical. And because every stored slot was itself filled
from its own canonical representative, the **value** read is

```text
   value at (i, j, k)  =  value at the equivalent triple  (i+2, segments − j, segments − k)
```

— the `forward` rule applied twice, two sectors forward with both indices
reflected. Say **equivalent**, not canonical: that triple is stored and carries
the right value always, but it is canonical only in the generic case. In the
even-`segments`, `j = h` sub-case its ring index is `segments − j = h`, which
even canonicality excludes outside the apex — and there it is the *single*
image, above, that is the canonical one. (Worked: `segments = 4`, `h = 2`,
`(i, 2, 3)`. Single image `(i+1, 1, 2)` — canonical. Composed triple
`(i+2, 2, 1)` — stored, equivalent, **not** canonical. Both carry the same
value, by rule 3.) So the mechanism is a *single* rewrite and the value is the
*doubly*-rewritten one; the two accounts describe the same read and neither
alone is the whole statement.
(Both the image and the composed value were measured exhaustively over
`s ∈ [3, 8]`, `segments ∈ [2, 12]`, every triple in `[0, segments]²`.)

An implementation may take either route — one rewrite into a stored alias, or
iterate to the canonical representative — and will read the same value, **provided
its copy pass covers the whole stored region and not merely the canonical set.**
If it covers only the canonical set, the single rewrite reads uninitialised
storage; that is the failure this paragraph exists to prevent. Rejecting the
triple is not an option: it is a live read on reachable geometry.

A triple that no rewrite arm above moves — i.e. one the `identity` arm catches —
is **index-canonical**, the
unique representative of its equivalence class:

```text
   segments odd:    j <= h  and  k <= h
   segments even:  (j <  h  and  k <= h)   or   (i == 0 and j == h and k == h)
```

Every construction in §8.5.5 computes positions **only at index-canonical triples**
and then copies each value out to the rest of its class **within the [stored
region](#read-domain)** — that second half is not optional, and it is what makes a
read of a non-canonical stored alias legal. A rule that writes a
non-canonical triple directly is a rule that will be overwritten, and a post-pass
that visits every triple rather than only the canonical ones applies itself twice to
some verts and once to others. Both are silent divergences, and both are easy to
write.

**Canonicality is the *whole* reconciliation mechanism — do not add a second one.**
Rules 3 and 4 make the coordinate `h` look, at an even segment count, like something
two neighbouring sub-patches must be *forced* to agree about. They are not: the
shared row `j = h` of sector `i` is sector `i−1`'s seam column `k = h` (rule 3, over
its guarded range `k < h`, with rule 4 taking the single remaining entry `k = h`),
it has one owner, and it is evaluated once. In particular, a construction that reads a
per-sector table indexed by the target sample number (the §8.5.5.5(d) read-back is
the one that does) must **not** override that table's `h` entry to keep the two sides
"consistent". §8.5.5.5(d)'s ["even-`segments` mid index"](08-05-05-05d-non-power-of-two.md#even-mid-index) blockquote
states the rule, names the `s · (h − 1)` cap vertices such an override displaces, and
gives the sawtooth-in-`segments` fingerprint it leaves.

(This sense of "canonical" is about the *index*, not about mesh isomorphism —
compare the "combinatorially canonical" of §8.3.5 / §8.5.4, and the canonical form of
§9, which are unrelated.)

## 8.5.3 The faces: one quad per sector, meeting at the apex

With `segments = 2` (`floor(segments/2) = 1`, even, no centre n-gon), each sector
contributes **one quad**, walking the unit cell `j ∈ [0, 0]`, `k ∈ [0, 0]`:

```text
   sector i's quad corners (segments = 2):

      (i, 0, 0) ---- (i, 0, 1)
          |             |              (i,0,0) = B_i  (ring boundvert)
          |    quad     |              (i,0,1) = sector i's interior chain vert
          |             |              (i,1,1) = central apex (shared by all 3)
      (i, 1, 0) ---- (i, 1, 1)         (i,1,0) = the SHARED seam vert with
                                                  sector (i−1): it equals
                                                  (i−1, 0, 1), that sector's
                                                  interior chain vert
```

Concretely each quad's four corners are: the boundvert `B_i`, sector `i`'s
interior chain vert, the central apex, and sector `i−1`'s interior chain vert
(the seam vert shared with the neighbour). Three sectors give **three quads**, all
sharing the one central apex, each sharing one edge (`B_i`→apex via the seam vert
chain) with each neighbour. This is a tidy three-quad "pinwheel" closing the
corner — the rounded analogue of the cutoff's three-cut-face apex (§8.3.4),
except the faces are the quad grid cells, not flat cut polygons, and the apex sits
*on the rounded surface* rather than pushed down into the solid.

The quads are wound so each shares its boundary chain edges with the arriving
multi-segment strips (§8.3.0) at radial count 2 (the manifold join of §5.1 /
§7.6.3), and adjacent quads share their seam edges — the same
share-don't-duplicate discipline as everywhere else (no edge minted twice).

**Count for the scaffolded case.** At the cube corner, `segments = 2`, three
beveled edges: the junction's ADJ fill adds the central apex vert and the three
pinwheel quads, on top of the boundvert ring, the per-edge multi-segment strips,
and the three through-strip terminals (§8.3.0.1 — the valence-3 terminals still
take **no** fill face, exactly as for cutoff). The whole operation grows the
cube's 8 V / 12 E / 6 F to **20 V / 33 E / 15 F** (these totals are the
`bms_bevel` oracle's, not hand-derived here; §8.5 does not break the V/E/F delta
down per structure — strip vs ring vs pinwheel contributions are not separately
reconstructable from this section — and the canonical A/B compares the full mesh,
so the totals serve only as a structural backstop).

## 8.5.4 When ADJ is combinatorially canonical (strict A/B) — the cube corner is

Unlike the general adjacency grid (whose interior the relaxation can place and
triangulate in more than one valid way, §8.5.5), the `segments = 2` tri-corner
fill is **fully forced**:

- the connectivity is the three-quad pinwheel of §8.5.3 — fixed by `s = 3` and
  `segments = 2`, with no interior triangulation or subdivision choice;
- the one new vert (the apex) is placed closed-form (the snapped body-diagonal
  point, §8.5.2), not by an iterative relaxation whose stopping point is an
  implementation detail;
- the boundary it spans is the [P] ring (§8.2.1) and the [S] arc chain (§8.3.6),
  both numerically determined.

So two correct ADJ fills of this case are **isomorphic**, not merely both-valid,
and the **full** canonical form (topology + position, §9) pins it strictly against
the oracle — no boundary-ring-only or invariant-only comparison is needed. This is
the same forced-interior regime the cutoff 3-way collapse enjoys (§8.3.5); the
position half of the comparison again requires [S]'s arc sample (a straight-chord
candidate matches the topology but lands the interior chain vert — and therefore
the apex that averages toward it — in the wrong position bucket).

This case is pinned by the A/B scaffold
`bevel_edge_multisegment_adj_three_edge_junction_cube_corner` (with its contrast
`bevel_edge_multisegment_adj_differs_from_cutoff_three_edge_junction_cube_corner`):
`s == 3`, `segments == 2`, default superellipse, sharp miter, so the interior is
forced and the full canonical form pins it against `bms_bevel`.
