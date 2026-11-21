# 7.6.3 The patch face and the count delta

<a id="patch-face-ring-gate"></a>

> **Read the whole subsection with `n`, the boundvert **ring size**, as the
> variable — never `s`, the beveled-edge count.** For the base sharp junction the
> two coincide (`n == s`), and this subsection's foundational case is exactly
> that case, so it is tempting to write the rules in terms of `s`. Do not: the
> identity `n == s` is **broken by any firing miter** (§8.9), which inserts extra
> boundverts into a sector's ring without touching the beveled-edge count. Every
> gate below — "is there a patch face?", "how many corners does it have?", "how
> many ring edges?" — keys on `n`. Phrasing any of them as `s ≥ 3` produces a
> junction that silently drops its patch face under `miter_inner`; the worked
> counts for that failure are in [§8.9.3.2](08-09-03-inner-miter.md#seg1-miter)(f).

With every boundvert placed, the junction is closed by **one flat n-gon** — the
**patch face** — whose boundary is the cycle of boundverts `B_0, B_1, …,
B_(n-1)` in ring (disk) order, one corner per boundvert. Where a sector held
unbeveled legs, the on-sector boundvert still appears exactly once; unbeveled
legs add no extra patch corner at single segment (and mint no ring boundvert of
their own, §7.6.1). For `n == 2` — a two-boundvert ring, which at the base sharp
junction means exactly two beveled edges meeting, a "through" junction with no
third beveled direction — *no* patch face is created: the two strips simply run
into each other and the junction degenerates to a shared seam. **The patch face
appears once `n ≥ 3`.**

At the base sharp junction that reads as "`s ≥ 3`", and the rest of §7.6
foundationally works that case. It is **only** an instance of the `n ≥ 3` rule,
not the rule.

This patch is wound exactly as the vertex-bevel cap is (§5.1): it walks the
boundverts **in the ring (disk) order** `B_0 → B_1 → … → B_(n−1)`, which is the *same*
statement as "opposite to the way the arriving strip faces traverse the
boundverts", and it is the sense that puts the patch's normal on the junction's
outward axis. Each boundvert-to-boundvert patch edge therefore ends with radial
count 2 (the patch on one side, the arriving strip face on the other) — the
manifold condition. The patch edges are the **same**
edges the arriving strips' near corners already created (each `B_(k-1)`–`B_k`
segment is a strip edge of `g_k`), so the patch *adopts* them rather than minting
duplicates, exactly the share-don't-duplicate discipline of §5.1.

**Count delta versus the isolated-edge case.** The isolated single edge (§7.4)
created *no* fill face at either valence-3 terminal endpoint — the corner was
absorbed by the surviving third face. A junction is the opposite: it **adds one
patch face** per junction vertex whose ring size is `n ≥ 3`, on top of the
per-edge strip quads. So beveling `s` edges that all meet at one interior
junction with sharp miters (and whose far endpoints are isolated valence-3
terminals) gives `s` strip quads (one per edge) plus `1` junction patch, against
the `s` separate strips' worth a naive "sum of isolated edges" count would
predict — the junction *replaces* the `s` would-be terminal closes at the shared
vertex with a single shared patch. The exact totals for any concrete fixture are
best taken from the `bms_bevel` oracle (§9); the structural rule is "`+1` patch
face per `n ≥ 3` junction ring, `0` per `n == 2` ring, and the per-edge strip
quads as in §7.1."

A two-**boundvert** junction (`n == 2`) deserves a special note: it adds no patch
face, but it is still a junction in the sense that its two boundverts are the
**shared meet** of two strips (placed by §7.6.2), not two independent terminal
closes. The two arriving strips meet flush along the boundvert pair, so the
result is a single chamfer that bends around the vertex — distinct from beveling
the two edges in isolation, which would close each end separately. This is the
smallest junction and the natural first scaffold (§9). With sharp miters it is
exactly the two-beveled-edge junction; **under a firing inner miter it is not
reachable from two beveled edges at all**, because both sectors split and `n`
jumps to `4`.

**Worked instance of the `n`-vs-`s` break.** A non-sharp `miter_inner` on a
two-beveled-edge junction splits *both* of its sectors (when both classify
non-reflex **and** non-straight — §8.9.1), lifting the ring from `2` to `4`, and
a patch face duly **appears** where the sharp junction had none. That is a `+1 F`
delta produced with no change to `s`, and it is exactly what an `s ≥ 3` gate
misses. The counts are in §8.9.3.2(f)/(g).

The "no patch face" rule for a two-boundvert ring is **not** a single-segment
convenience that
the multi-segment vmesh machine later overrides: it survives to every `segments`,
under **both** `vmesh_method`s. At `segments >= 2` the two boundverts are joined by
a **welded profile chain** — one chain of `segments + 1` verts, shared by both
arriving strips — and still no fill face. See **§8.3.0.3**, which is the full spec
(weld-plane override, merge rule, and the two ways to get it wrong).

## 7.6.4 Width reconciliation around the junction

Before the boundverts are placed, the per-edge offsets are **reconciled** so that
the two strips meeting at each boundvert agree on a width. Each beveled edge
carries a left and a right offset (one per adjacent face / per disk-side); at a
boundvert the right offset of one edge and the left offset of the next must be
compatible for the strips to meet cleanly. In the simple symmetric foundational
case (one global `offset`, planar junction) they already agree and this pass is a
no-op. In general — non-planar junctions, or chains/cycles of beveled edges where
adjusting one boundvert's offsets ripples to its neighbours — the offsets cannot
all simultaneously equal the user spec *and* meet cleanly, so they are solved by a
**linear least-squares reconciliation over the chain or cycle of beveled edges**.

This subsection pins the reconciliation at the depth needed to reproduce BMesh's
*absolute* offset magnitudes, not just their direction. Getting the magnitude
right hinges on three details the loose phrasing above hides: **what the unknowns
actually are**, **the exact relative weight of the two residual families**, and
**which placement pass consumes the reconciled offsets**. Each is load-bearing.

## 7.6.4.1 The unknowns are per *edge-end*, not per edge

The unknowns are **one offset per boundvert** — specifically the *right* offset of
each boundvert's first edge — with that boundvert's *left* offset slaved to it by
the boundvert's flank-sine ratio `s` (§8.8.4):

```text
   left_offset(boundvert) = s · right_offset(boundvert)
```

The decisive consequence: a single beveled edge has a boundvert at **each** of its
two ends, so it contributes **two independent unknowns** — one at the firing
junction end, one at the far end (a terminal close, §7.5, or another junction).
The far-end offset is **not** the near-end offset carried down the edge unchanged;
it is its own variable, pulled on by its own residuals. Treating a beveled edge as
carrying a single reconciled scalar from the junction out to its terminal — the
natural simplification — is exactly the error that leaves the terminal strip verts
overshooting by a fixed factor (§7.6.4.4). The variable count is the number of
boundverts in the chain/cycle, and a chain's two **endpoints** (the non-slid
boundverts that bracket a run of slid ones — typically two terminal closes) are
themselves variables.

A chain therefore looks like

```text
   variable:      x0        x1        x2
   boundvert:  [term A] -- [apex] -- [term B]
                       e_a        e_b
   (e_a is one beveled edge, term-A end and apex end; e_b the other.
    x0 = term-A right offset, x1 = apex right offset, x2 = term-B right offset.)
```

— three unknowns for a single firing junction flanked by two terminal closes,
even though only **one** boundvert (the apex) actually slid.

## 7.6.4.2 Two residual families, weighted 1.0 : 0.2

Two residual families are stacked into one least-squares system:

- **Width-match residuals, weight `1.0`.** One residual **per shared beveled edge**
  — i.e. per *adjacent boundvert pair* `(i, next)` along the chain or cycle, where
  `next` is the boundvert at the far end of the edge — driving

  ```text
     right_i  =  s · next.right
  ```

  so the two strips meeting across that shared edge have equal width once the
  flank-sine ratio is folded in. The factor `s` is the **successor** boundvert's
  flank-sine slaving ratio (`next`'s, *not* `i`'s): it is `next`'s §8.8.4 ratio at
  a firing apex and `1` at a non-slid boundvert. So across the canonical chain's
  apex-incident edge `e_a` the residual is `x0 = r · x1` (the apex `x1` is the
  successor, contributing `s = r`), and across `e_b` it is `x1 = x2` (the terminal
  `x2` is the successor, contributing `s = 1`). Count the residuals by **edges,
  not by interior boundverts**: a chain of `n` boundverts has `n − 1` shared edges
  and thus `n − 1` width residuals; a cycle has `n` (the last edge wraps `next`
  around the band back to boundvert `0`). The terminal-incident edges are **not**
  exempt — every shared edge, including the two that close onto the chain's
  terminal ends, contributes its width residual. (Generating only "one per interior
  boundvert" would emit a single residual for the canonical chain — pinning one
  terminal at spec and reproducing the very no-ripple bug §7.6.4.4 / §8.8.5 exist
  to avoid.)
- **Spec-match residuals, weight `0.2`.** A residual pulling an edge-end toward the
  **offset value it held entering the pass** — the user `offset` for a uniform
  bevel. The pairing rule gates on whether slaving is non-trivial:
  - **Slid boundvert (`s ≠ 1`).** The right offset *and* the slaved left offset
    are **distinct** edge-ends, so each gets its own spec-match residual:
    `right → O` and `s · right → O`. At the firing apex this is the pair
    `x1 → O` and `r · x1 → O`; the distinct slaved-left residual is what makes
    the apex weight cancel to the clean `O · (1 + r)/(1 + r²)` of §7.6.4.3.
  - **Non-slid boundvert (`s = 1`).** Left and right coincide, so there is a
    **single** spec-match residual, not two. Emitting the pair here would stack two
    identical `(right − O)` residuals, doubling the spec weight to `2w² = 0.08` and
    turning §7.6.4.3's terminal denominator from `1 + w² = 1.04` into
    `1 + 2w² = 1.08` — contradicting the verified closed form. So the canonical
    chain's two terminals each contribute exactly one spec residual.

The weight that closes the magnitude gap is the spec-match weight: it is **`0.2`**,
applied as the residual's coefficient (right-hand side `0.2 · spec`). Because the
normal equations square the residual coefficients, the spec family enters the
solve with effective weight `0.2² = 0.04` against the width family's `1.0` — i.e.
**width matching is weighted 25× more heavily than spec matching**. This is *not*
an "equal-weight" balance and *not* an infinitesimal "hard width / soft spec"
limit; it is a specific finite ratio, and the reconciled magnitudes depend on it.
Pin the constant: spec-match coefficient `w = 0.2`, effective spec weight
`w² = 0.04`.

The spec target is the offset value **at the moment the pass begins**, captured
before any reconciliation has run — for a uniform bevel that is the user `offset`
on every edge-end. (The provisional junction *positions* computed by §7.6.2 /
§8.8.3 in the first placement pass do **not** write back to the offsets, so the
spec target is still the clean user value.)

## 7.6.4.3 The single-junction closed form (the realizable `segments = 1` case)

For the three-unknown chain of §7.6.4.1 — one firing apex with flank-sine ratio
`r`, flanked by two terminal closes — the normal equations have a clean closed
form. Write `O` for the user offset and `w² = 0.04`.

**Apex offsets.** The two flanking offsets *at the apex* solve to

```text
   o1 = O · (1 + r) / (1 + r²)          (apex right offset, edge e_b)
   o2 = r · o1 = O · r·(1 + r) / (1 + r²)   (apex left offset, edge e_a)
```

Remarkably the apex offsets are **independent of `w`** — the weight cancels, and
this is exactly the equal-weight "hard width, balanced spec" answer. So an
implementation that models only the apex with a hard width constraint already
gets the apex offsets bit-exact. That is why the *slid apex boundverts* match the
oracle while the terminals do not.

**Terminal-end offsets — the damped ripple.** The far-end (terminal) offset of
each flanking edge is a *separate* variable, and it solves to a **damped blend**
between the apex offset it must width-match and its own spec target `O`:

```text
   terminal_offset = (apex_offset + w² · O) / (1 + w²)
```

Equivalently, the terminal's **displacement from spec** (its "ripple" away from
the un-reconciled value `O`) is the apex's displacement damped by `1/(1+w²)`:

```text
   terminal_offset − O = (apex_offset − O) / (1 + w²) = (apex_offset − O) / 1.04
```

So the terminal moves in the **same direction** as the apex offset deviates from
spec, but only `1/1.04 ≈ 0.9615` as far. The spec-match residual at the terminal's
*own* end is what pulls it back: with one end of the edge dragged to the reconciled
apex offset and the other end tugged toward `O`, the least-squares splits the
difference in the `1 : 0.04` ratio.

## 7.6.4.4 Why "carry the apex offset to the terminal" overshoots by exactly 1.04×

The tempting simplification — reconcile at the apex, then place the terminal strip
verts from that *same* reconciled apex offset — drops the terminal's own
spec-match residual. It therefore uses `apex_offset` where BMesh uses
`(apex_offset + w²·O)/(1+w²)`, so its terminal ripple is `(apex_offset − O)`
instead of `(apex_offset − O)/1.04`. The terminal strip verts overshoot the oracle
by the constant factor

```text
   1 + w² = 1.04   (a uniform +4.0% on every terminal driven off this junction)
```

independent of `r`, of which edge, and of the offset — a single common scale
factor with the direction exact. (Second-order coupling between the two apex
sectors and their chains spreads the observed factor across a narrow ~4.0–4.2%
band rather than a perfectly flat 4.0%, but the dominant term is exactly `1.04`.)
A uniform overshoot of `1 + (spec-weight)²` after a direction-exact, math-confirmed
spec-pull is the fingerprint of this dropped residual: the fix is to make the
terminal end its own reconciliation variable (or, equivalently for the single
junction, to damp its ripple by `1/1.04` via the closed form above).

## 7.6.4.5 The reconciliation feeds a *second* placement pass

The reconciled offsets do nothing until they are **re-consumed by a second
boundvert-placement pass**. The junction algorithm places every boundvert
**twice**:

1. **Construct pass.** Place all boundverts from the *spec* offsets (the §7.6.2
   meet / §8.8.3 slide with every edge at `O`). This is the placement §7.6.2 and
   §8.8.3 describe in isolation.
2. **Reconcile**, per §7.6.4.1–§7.6.4.3, mutating the per-edge-end offsets.
3. **Rebuild pass.** Re-run the *identical* placement recipe — §7.6.2 meet for
   non-slid sectors, §8.8.3 slide for slid ones — but now reading the
   **reconciled** offsets. Every boundvert position is recomputed and the existing
   boundvert moved to the new spot.

Both the terminal strip verts (§7.6.4.3–§7.6.4.4) and the slid apex boundverts
(§8.8.3.1) take their final positions from this rebuild pass, off the reconciled
offsets — they are *one* mechanism, not two. An implementation that reconciles
offsets but only re-places the terminals (leaving the apex at its construct-pass
position) will match the terminals and miss the apex by a small along-leg residual
(§8.8.3.1); one that re-places the apex but carries the apex offset unchanged to
the terminals will match the apex and overshoot the terminals by `1.04×`
(§7.6.4.4). Both ends must read the reconciled offsets in the rebuild.

## 7.6.4.6 Scope and the symmetric no-op

This is a normal-equations least-squares solve (a chain gives a banded system; a
cycle wraps the band into a cyclic one). It is the **only** least-squares solve in
the junction algorithm — it solves for the per-edge-end *offsets* (one scalar per
boundvert), a genuinely coupled chain/cycle problem, and is entirely separate from
the per-boundvert *position* placement of §7.6.2, which is a purely **local
pairwise 2-line meet** with no global system at all. On a fully symmetric
single-`offset` junction no boundvert slides (no flank-sine ratio differs from
`1`), so there is no chain to form: the width residuals are already zero and the
spec residuals already satisfied, and the rebuild pass reproduces the construct
pass exactly. That is why the foundational symmetric junction can skip the pass
entirely and still match the oracle. An implementor targeting only the symmetric
single-`offset` junction may omit this pass initially and add it when broadening to
per-side offsets, non-planar junctions, or `loop_slide` (§8.8); the §9 scaffold
drives the symmetric case where the pass is a no-op. The pass becomes observable
exactly when a boundvert slides — i.e. at a firing irregular `loop_slide` junction
(§8.8.5), where the chain threads the slid apex's flank-sine ratio out to the
terminal strip verts at the far ends of its two flanking edges.

## 7.6.5 Endpoint valence interaction

The junction at `v` differs from the §7.4 / §7.5 **terminal close** precisely in
how many beveled edges arrive. **This whole subsection is scoped to sharp miters**
(`miter_outer = miter_inner = SHARP`, the default). Under sharp miters **and
`s ≥ 2`** the ring size `n` equals the beveled-edge count `s`, and only in that
regime can the two be used interchangeably. Two separate ways out of it, and the
bullets below are where both bite:

- a firing miter breaks `n == s` at any `s` — see §7.6.3's
  [ring-size box](#patch-face-ring-gate) and §8.9.3.2(f) — so every rule below
  must be re-read with `n` in place of `s`;
- the **terminal** (`s == 1`, the first bullet) is outside the identity
  altogether, sharp miters or not: there each unbeveled *faced* leg carries a
  boundvert of its own and the ring is sized **one shorter than the disk's faced
  valence**, not from `s` at all (§7.6.1.2's
  [two-regime box](07-06-00-multi-edge-junction.md#ring-two-regimes), §8.3.0.2 — that box states the same count
  with `n` bound to the *faced valence*, so read the two glyphs apart: here `n`
  stays the ring size throughout). So `n ≠ s` at a terminal even with every miter
  off.

- **`s == 1` (terminal edge).** Exactly one beveled edge reaches `v`; the corner
  is closed by the terminal-edge rule (§7.5) — for an **interior** valence-3
  endpoint the surviving third face absorbs the two strip verts (no fill; a
  **boundary** valence-3 endpoint also gets no fill, but by the boundvert count,
  with the strip's far rung closing it — §7.5's carve-out), for valence ≥ 4 a
  fill spans the unbeveled legs. *No* patch face: there is no second strip to
  meet. But there **is** still a 2-line offset meet at each terminal strip vert —
  the beveled edge met against an adjacent unbeveled **leg** at offset 0 (§7.5.1).
  So the terminal is not solve-free; it is a "one beveled, one zero-offset" 2-line
  meet run once per flanking leg rather than between two beveled edges. It shares
  the *intersect-two-offset-lines* step with §7.6.2 but **not** §7.6.2's
  perpendicular recipe: the terminal builds its offset lines from an edge-cross
  local normal, not a sector-face normal (§7.5.1).
- **`s == 2` (through junction).** Two beveled edges reach `v`, and — under sharp
  miters — give a two-boundvert ring. Their two strips **meet** at the two shared
  boundverts (the §7.6.2 solve), but no patch face is created (§7.6.3, keyed on
  `n == 2`). This is the first case where the meet-point solve fires. At
  `segments >= 2` the two strips meet along a **welded chain** of `segments + 1`
  shared verts and *still* take no fill face, under either `vmesh_method` —
  **§8.3.0.3**. Switch `miter_inner` on and this row no longer applies: both
  sectors split, `n` becomes `4`, and the junction takes a patch face like any
  `n ≥ 3` ring (§8.9.3.2(f)).
- **`s ≥ 3` (true junction).** Three or more strips meet; the boundverts form a
  ring closed by the single patch face (§7.6.3). The cube corner with all three
  incident edges beveled is the canonical `s == 3` case. A miter here raises `n`
  above `s` but does not change the verdict — the patch face was already present
  and simply gains corners.

Independently of `s`, the **valence** of `v` (its total incident-edge count,
beveled or not) controls how many unbeveled legs fall *inside* the sectors. A
valence-3 vertex with `s == 2` beveled edges has exactly **one** unbeveled leg,
which sits in one of the two sectors and is absorbed into that sector's boundvert
(§7.6.1). A valence-3 vertex with `s == 3` has **no** unbeveled legs — every
sector is bounded by two beveled edges directly, the cleanest junction. At
**valence ≥ 4** a sector can contain *two or more* unbeveled legs; they are all
absorbed into the one boundvert of that sector at single segment (their faces
join the patch at that boundvert), so higher valence adds incident faces to
re-stitch but **not** extra boundverts or patch corners in the single-segment
regime. (At `segments ≥ 2` those extra legs drive the vertex-mesh patch
subdivisions — the deferred `vmesh_method` fill.)

So the single-segment junction's structure is governed by the **boundvert ring
size** `n` (patch face iff `n ≥ 3`, with `n` corners); the endpoint **valence**
only adds unbeveled legs that get absorbed, never new ring boundverts and never
new patch corners. **At a junction (`s ≥ 2`) under sharp miters, `n == s`** —
that is the reading the rest of §7 uses, and the scope box at the head of this
subsection is where its two escape hatches are listed. At a **junction**, the
**two** inputs that raise `n` above `s` are the miters of §8.9 — an inner miter at
each non-reflex, non-straight sector (`+1` each, no `s` gate) and an outer miter
at the junction's one reflex sector (`+1` `ARC` / `+2` `PATCH`, gated on `s ≥ 3`).
Nothing else raises it *at a junction*.

The **terminal** (`s == 1`) is the third input, and it is not a miter: it does not
"raise `n` above `s`" so much as leave the identity behind entirely, because there
the unbeveled faced legs *do* carry boundverts of their own and the ring is sized
from the disk's faced valence rather than from `s` (§7.6.1.2's
[two-regime box](07-06-00-multi-edge-junction.md#ring-two-regimes), §8.3.0.2). Read "`n == s`" as a
**junction-only** identity, never as a global one.

## 7.6.6 Reflex sectors — the base sharp junction still closes

A sector is **reflex** when the angular gap between its two flanking beveled
edges, measured *through the sector's own face(s)*, exceeds 180°. The minimal
example is a valence-3 apex with all three incident edges beveled, whose two
narrow triangles occupy convex (`< 180°`) sectors and whose single wide quad
sweeps the remaining `> 180°` gap: exactly **one** of the three sectors is
reflex, and it spans one face with no absorbed unbeveled legs.

The single most important fact is that **a reflex sector is filled by the same
machinery as a convex one, even in the base (sharp, no-miter) case.** It is
*not* skipped and the junction does *not* leave the reflex gap open. The classic
implementation mistake is to treat a `> 180°` sector as "un-cappable" — emitting
no boundvert there, or no cap contribution — which leaves the junction with an
unfilled hole. BMesh closes it, and the closure is verifiable by the **Euler
characteristic**: the sharp bevel of the reflex fixture is a closed manifold
(`V − E + F = 2`) at *every* segment count. A dropped reflex cap shows up
immediately as `χ = 1` (one boundary loop) rather than as a subtle positional
drift — the sharp reflex junction is a topology test, not a geometry test.

**Boundvert placement is not reflex-special.** The reflex sector still
contributes exactly **one** boundvert (§7.6.1), placed by the same §7.6.2
pairwise meet. Because the sector's shared face is the wide reflex face, both
offset lines are pushed *into that face's plane*, so their crossing lands on the
**reflex (far) side** of `v` — out along the reflex bisector, opposite the
near/convex bisector — with no branch, reflection, or sign flip: §7.6.2 case 1
produces the far-side point directly from the reflex face's normal. On the
minimal fixture (apex originally at `(0, 0, 1)`, offset `0.2`) the two flanking
edges both lean toward `+y`; their meet lands on the `−y` side, into the wide
quad, at the ordinary `|B − v| = t / sin(θ/2)` distance for the opening angle
`θ ≈ 70.5°` (i.e. `0.2 / sin 35.26° = 0.346`) but on the reflex-side direction.
Oracle-verified boundvert position: `(0, −0.245, 1.245)`.

**What the reflex-ness *does* change is which cap fill runs.** The boundvert
ring is now geometrically **oblique** — the reflex boundvert sits far out on the
opposite side from the two convex boundverts, so the ring is neither equilateral
nor right-angled. Two consequences, split by segment count:

- **`segments == 1`.** The junction is capped by the single flat n-gon patch of
  §7.6.3, unchanged. An oblique/reflex ring is still a valid polygon; the patch
  adopts it in disk order. Oracle: the reflex fixture's `segments = 1` sharp
  bevel is **10 V / 16 E / 8 F** (`χ = 2`), the `s = 3` ring closed by one
  **triangular** patch `[B₀, B₁, B₂]`. There is *no* reflex-specific work at one
  segment.

- **`segments ≥ 2`.** The cap is the [V-ADJ] vertex-mesh of §8.5 rather than a
  flat patch. Which **sub-path** fills that cap is decided by the **tri-corner
  gate of §8.5.1** — and that gate is **reflex-agnostic**. A reflex sector does
  **not** by itself force the general grid: what routes a 3-boundvert junction is
  the §8.5.1 dihedral band (no edge folded past `3·π/4`, exactly
  `(face-bearing edge count) − 3` edges near-flat, the signed dihedrals' sum `Σ`
  satisfying `| |Σ| − 3·π/2 | ≤ tol` — §8.5.1's
  [total-angle box](08-05-00-adj-fill.md#tri-corner-total-angle) — with `tol = π/4`, tightening to
  `π/16` only at the outward square, per §8.5.1's
  [tolerance box](08-05-00-adj-fill.md#tri-corner-tolerance); and equal
  offsets on the beveled edges), which never inspects ring convexity. Two
  outcomes, and getting the split wrong is a position-only parity bug (the cap
  **topology is identical either way** — three boundverts, three spoke rim
  samples, one centre, three quads — so counts match and only positions move):

    - **Reflex junction that *passes* the §8.5.1 gate → the cube-corner cap.**
      The valence-4 fixture below is exactly this: apex `v = (0, 0, 0.7)`, three
      beveled spokes at azimuth `20°/90°/160°` on the unit rim, and one
      **unbeveled** leg folded to `z = −0.6`, **absorbed** (§7.6.1) into the
      `> 180°` reflex sector between the `160°` and `20°` spokes. Its edge
      dihedrals (`≈ 83.8°, 43.8°, 66.5°, 68.6°`) clear the band, so BMesh caps it
      with the **tri-corner cube-corner construction** of §8.5.1 — every cap vert
      placed by the fixed unit-cube map on `(B_0, B_1, B_2, v)` and snapped to the
      corner superellipsoid, **not** by the per-sector profile cells of §8.2.2.1
      and **not** by the general grid. Oracle (`offset 0.2`, `segments = 2`):
      **18 V / 30 E / 13 F** — `χ = 1` here, and expectedly so: unlike the closed
      `χ = 2` minimal fixture above, this valence-4 fixture is an **open** test mesh
      (the dangling folded leg leaves one boundary loop), so `χ = 1` is the correct
      open-mesh characteristic, not a dropped reflex cap; the two reflex-flank rim
      samples land at
      `(−0.15165, 0.01791, 0.53448)` and `(0.11083, 0.01791, 0.53448)` — sharing
      `(y, z)` and differing only in world-`x`, which is the *signature of the
      cube-corner map* (they are the images of the unit arcs `‖(0,1,1)‖` and
      `‖(1,0,1)‖`), **not** the signature of a shared cross-section plane — and the
      centre at `(−0.00863, 0.08679, 0.54741)`. The general grid instead misses
      each of these by `0.015–0.056` world units.

    - **Reflex junction that *fails* the §8.5.1 gate → the general grid of
      §8.5.5.5.** A wider or harder-folded reflex — one whose fold reaches the
      `≥ 3·π/4` crease bailout, or whose signed dihedral sum has a **magnitude**
      outside the `3·π/2 ± tol` window
      ([total-angle box](08-05-00-adj-fill.md#tri-corner-total-angle)) — drops through to the
      fullness-seeded, subdivide-then-resample
      general cap (§8.5.5.5(a), the `s`-quad pinwheel; centre carried through the
      fill's `⌈log₂(max(4, segments)/2)⌉` doubling rounds of §8.5.5.5(c)/(d) to the
      welded Sabin centre of §8.5.5.7 — that is exactly **one** round only at
      `segments ∈ {2, 4}`, and two or more from `segments = 5` up, so do not read
      this as "one round, always"). Nothing about the reflex sector suppresses a
      spoke or a face on this path either.

The rule for an implementor: **do not** route a junction to the general cap fill
merely because its boundvert ring carries a reflex (`> 180°`) sector — run the
§8.5.1 tri-corner gate first, and honour its verdict. A 3-boundvert junction that
passes the gate (including one with an absorbed leg and a reflex sector) takes the
cube-corner cap; only one that *fails* the gate falls through to §8.5.5.5. The
reflex sector is a full participant in the ring and the cap under **both** paths;
what it is *not* is an automatic disqualifier for the closed-form cube-corner cap.
This is independent of the `miter_outer` parameter: `miter_outer = SHARP` (the
default) still closes the reflex junction as described here — the miter modes of
§8.9 *reshape* that closed cap, they do not *create* the closure.

## 7.6.7 Out-of-scope this subsection (deferred stubs)

The following remain deferred and are tracked as ⏸ / 📝 rows (§8); they are *not*
required to implement the single-segment junction above:

- **The vertex-mesh patch (`segments ≥ 2`).** For multiple segments the flat
  patch face becomes a subdivided vertex-mesh: an adjacency grid
  (`vmesh_method == ADJ`) or a flat cut (`CUTOFF`) blending the arriving rounded
  strips. The single-segment patch (§7.6.3) is the `seg == 1` degenerate of this.
- **Profile geometry (`segments ≥ 2`).** The superellipse / custom profile
  spacing of the strip cross-section; invisible at one segment (a single chamfer
  is straight regardless of profile).
- **Miters (`miter_outer` / `miter_inner` / `spread`).** Reshaping the junction
  where beveled edges meet at reflex / non-reflex angles (`SHARP` / `PATCH` /
  `ARC`). The foundational junction uses the default sharp join; the non-sharp
  modes are **distilled in §8.9**.
- **Per-side offsets / `loop_slide` at the junction.** Distinct `offset_l` /
  `offset_r` per beveled edge; the foundational junction uses one symmetric
  `offset` and the meet-point solve. (The `loop_slide` silhouette-edge slide is
  **no longer deferred** — it is distilled in §8.8 and realised at `segments = 1`
  on this same meet-point; only the per-side offset split remains an §8 concern.)

Until those land, edge bevel is pinned for the isolated single edge (§7.1–§7.5)
and the **single-segment** multi-edge junction (§7.6.1–§7.6.6); the general
multi-segment junction and profiles stay ⏸ (§8), while miters are documented in
§8.9 (riding the [V-ADJ] fill).
