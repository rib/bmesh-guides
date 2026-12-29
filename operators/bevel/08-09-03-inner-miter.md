# 8.9.3 The inner miter (non-reflex sector)

The inner miter engages on every **non-reflex *and not straight*** sector when
`miter_inner` is not `SHARP`. Both halves of that predicate are load-bearing:
§8.9.1's classification is three-way (reflex / straight / non-reflex) and a
straight sector fires **no** miter at all, so a branch written as "every
non-reflex sector" over-splits every straight sector in the mesh. §8.9.3.2(a)
states the same conjunction where an implementor meets it in the one-segment
construction; this opening sentence used to give only the non-reflex half, which
is what that subsection was left defending against. The inner miter has **no
beveled-edge-count floor** (unlike the outer miter), **no
`segments` floor** (see §8.9.3.2 — the construction is identical at
`segments = 1`, only the fill that spans it degenerates), and there may be
several per junction. One simplification is worth pinning up front:

> **`miter_inner` distinguishes only `SHARP` from non-`SHARP`.** The inner miter
> always builds an **arc start** (one extra boundvert, the `ARC` shape); the
> `PATCH` value produces the *same* arc-start construction as `ARC`. So
> `miter_inner = PATCH` and `miter_inner = ARC` yield identical geometry — the
> patch (two-boundvert flat) fill is an **outer-only** feature. An implementor
> should treat `miter_inner ∈ {PATCH, ARC}` as a single "non-sharp inner" mode.

So each non-reflex, non-straight sector with a non-sharp inner miter is rebuilt exactly like an
outer `ARC`: the meet-point boundvert `B_1` becomes an arc start with its
original position stored as the arc midpoint, and one new boundvert `B_3` is
added on the far flank.

**Repositioning (the inner-miter reposition step).** After all sectors are built,
each inner arc-start `B_1` (excepting the one belonging to the outer miter's
leading beveled edge, if any) and its partner `B_3` are pushed **away from the junction along their
respective beveled edges** by `spread`:

- `B_1` moves `spread` along the direction of its first beveled edge (from `v`
  toward the edge's far vertex), starting from the stored arc midpoint.
- `B_3` moves `spread` along the direction of its last beveled edge, from the
  same stored midpoint.

Neither slide is clamped or re-projected, at any `spread` (§8.9.4). What a large
`spread`-to-`offset` **ratio** *does* change is which construction the
**neighbouring** [S] cross-sections take: a sector left un-mitered keeps its boundvert
at the junction meet point while these two move far out, and the chords spanning it
can then fall inside §8.2.2.1's `2°` degenerate-`mid` band. §8.9.4.1 works that regime
through — including why the trigger is the ratio and not `offset` — and it is the one
place where a miter parameter changes **which construction** a *non*-mitered sector's
profile takes. (A miter parameter moves neighbouring sectors' boundverts, and hence
their profile frames, all over the junction; that is ordinary and not what this is
about. What is confined to this one place is a miter parameter flipping a neighbour
from the primary on-edge `mid` onto the rescue ladder.)

The **stored** arc midpoint stays at the meet-point — but that stored value is a
*control point*, and at the default `profile = 0.5` it is **not** a point on the
arc. It is the **outer corner of the square that circumscribes the profile**: the
point where the two flanking beveled edges' offset lines cross (exactly the §7.6.2
meet-point). At the round profile the fill is the quarter-circle **inscribed** in
that square — it passes through the two
spread arc ends `B_1` and `B_3` and bulges *toward* the stored corner without ever
reaching it. So a positive `spread` opens the two arc ends out into a rounded
notch, and the visible bulge sits **deeper** (nearer the junction) than the stored
corner. The exact interior-vertex placement is the unit-square sampling of §8.9.5;
its worked cube-corner numbers (round profile) show the single `segments = 2`
bulge vertex landing
at `(0.66213, −1, −0.66213)`, pulled in along the corner diagonal from the stored
corner `(0.75, −1, −0.75)`. Placing the bulge *at* the stored corner is the
common implementation mistake at the round profile — there, the arc midpoint is
not the meet-point.

> **…but the pull is `2·√profile − 1`, not a constant, and it reaches `1`.** The
> "never reaches the corner" reading is round-profile-specific. §8.9.5's
> [general-exponent reduction](08-09-05-00-miter-profile.md#arc-exponent-scope) gives the `segments = 2` sample
> as `(2 − 2m)·½(B_1 + B_3) + (2m − 1)·midpoint` with `m` the profile's diagonal
> crossing, so at the **square sentinel** (`profile ≥ 0.95`) the sample *is* the
> stored corner, and at `profile = 0.25` it is the plain chord midpoint. Both the
> statement above and its mirror-image mistake ("the bulge is always the corner")
> are exponent-scoped; implement the formula, not either slogan.

## 8.9.3.1 Per-face donors at the inner miter — edge ownership, centre columns, and the centre polygon

§8.9.3 so far only *places* the inner arc; this subsection settles the per-face
donor (§6.6) for every new face an inner-miter sector spawns — the working the
§6.6.2 `[V-ADJ]` row and the §6.6.1 miter-split bullet cite §8.9.3 for. Resolve
one tempting-but-wrong symmetry read before anything else.

**The inner arc-end `B_3` is *not* edge-less: it owns its trailing beveled edge,
exactly as the outer arc-end does.** The inner miter builds its arc by the *same*
two-boundvert split the outer miter uses (§8.9.2): the meet-point boundvert
becomes the **arc start `B_1`** with its own beveled edge **cleared**, keeping
only the sector's **leading** flank edge as a plain (unbeveled-style) leg; and a
**new** boundvert, the **arc end `B_3`**, is minted on the **trailing** flank and
is handed that trailing beveled edge *as its own*. So of the two it is `B_1` — the
arc *start* — that is edge-less, and `B_3` — the arc *end* — that owns an edge.
Reusing the "same primitive" does **not** flip which end owns the edge: the inner
and outer arcs are identical here (§8.9.5.3). An implementation that treats the
inner `B_3` as the edge-less one, and routes it through the §6.6.1.4 tie-break,
**inverts the rule** and mis-donates the sector.

Why the inversion is tempting: both flanks of the inner arc are *shared* with a
neighbour. The trailing beveled edge that `B_3` owns is *also* the **leading**
flank of the **next** sector — and whatever sits on the opposite side of that
same edge keeps it as a plain leading leg. What sits opposite depends on the
neighbour: the next sector's arc start when that sector is itself inner-mitered,
otherwise its sharp meet-point or the reflex sector. So the one edge carries
**two** boundverts, one on each side: `B_3` (this sector, owns it as a beveled
edge) and the opposite boundvert (next sector, keeps it as a plain leg, and —
when it is itself an arc start — *is* the edge-less one). Reading "the trailing
edge is claimed as a leading leg by the neighbour" as "so `B_3` has no edge" is
the inversion above — whatever sits opposite — a next arc start, a sharp
meet-point, or the reflex sector — does not strip `B_3`'s ownership; the two
coexist on opposite sides of the edge. This is the same open-fan sharing that
§6.6.1's `representative_face_of_boundvert` already resolves: `B_3` takes the
own-beveled-edge arm (`prev_face` of the trailing edge), the opposite boundvert
takes the `first_edge` arm (`prev_face` of that same edge read as its leading
leg) — two different arms, generally two different faces.

With ownership fixed, the inner miter's two donor questions resolve by rules
already stated for the outer miter and the ordinary grid:

- **Per-sector centre columns split exactly as the outer miter's (§8.9.5.3).**
  The arc-*start* `B_1`, being edge-less, routes the centre column of **its**
  sector (the arc itself) through the §6.6.1.4 tie-break **unconditionally** at
  odd `segments` — no seam required — because the centre-column rule (§6.6.2's
  `[V-ADJ]` row / §6.6.1) sends any boundvert with no own beveled edge to the
  tie-break between its own and the next boundvert's rep. The arc-*end* `B_3`,
  owning a **non-seam** beveled edge, takes **its own** rep directly at the centre
  column of **its** sector (the trailing edge's cross-section strip), exactly like
  a clean-junction meet-point. **Do not send `B_3` through the tie-break.**

- **The split-sector flank quads are ordinary per-sector own-rep faces; mirror
  sectors carrying different materials therefore donate different slots.** Every
  non-centre grid face in a sector takes that sector's own boundvert rep (§6.6.1,
  edge bevel) — no anchor, no tie-break. When two inner-miter sectors are mirror
  images but were painted from originals with **different** material slots, their
  flank quads inherit those different slots: the pair is **asymmetric**, the same
  way the outer miter's two arc ends resolve to different faces (§8.9.5.3). This
  is not a special miter rule — it is the plain per-sector rule applied to two
  sectors that happen to differ. An implementation that forces the two mirror
  flanks onto one shared donor (e.g. by routing both split partners through a
  uniform tie-break) collapses the asymmetry and mis-donates one of the pair.

- **The odd-`segments` centre n-gon has its *own* donor — *not* the per-sector
  centre-column rule.** The single innermost polygon closing the whole mitered
  junction — **one face, `n` sides for an `n`-boundvert ring**, where `n` is the
  ring size *after* the miter split, **not** the beveled-edge count `s` (§7.6.3's
  [ring-size box](07-06-03-patch-face-and-width.md#patch-face-ring-gate); the worked example just below has
  `s = 3` and a **pentagonal** centre because its two split sectors take the ring
  to `n = 5`) — inherits from the
  **ring's first boundvert's** representative when the junction carries **no**
  interpolation seam, and from a junction-wide deterministic pick (over the
  beveled edges' reps) only when it **does** (§6.6.2's centre-n-gon row). The
  first-boundvert branch is the **fan-anchor** donor of §6.6.1.2: it depends on
  which boundvert the ring enumeration started from, so on a seam-free junction
  whose incident originals carry different materials it is **not** an isomorphism
  invariant — two backends that seed the ring at different boundverts can
  legitimately stamp the centre polygon with different slots. Treat a
  **material-only** inner-miter junction's centre polygon as the known
  **(anchor)** divergence, *not* as a §6.6.1.4 tie-break: the tie-break enters
  this polygon only through a genuine interpolation seam (a UV/colour
  discontinuity, or a fan-walk gap — §6.6.1.4), which a pure material boundary is
  not.

*Worked donors — the two-material single-face reflex junction (edge bevel,
`miter_inner = ARC`, `spread = 0.3`, `segments = 3`).* Bevel the three apex edges
of a junction with two narrow non-reflex sectors — one painted from a slot-1
original, its mirror from a slot-2 original — and one wide reflex sector left
sharp (`miter_outer = SHARP`). Each narrow sector splits (arc start + arc end),
giving a **five**-boundvert ring and a **pentagonal** centre polygon. Then:

- Each split sector's flank quad takes its **own** sector's rep, so the slot-1
  sector's flank quad donates slot 1 and its slot-2 mirror donates slot 2 — the
  two mirror flanks are **asymmetric**. Routing both through one donor (making
  them both slot 1, say) is the classic mis-fix.
- The pentagonal centre polygon takes the **ring's first boundvert's** rep — the
  junction raises no interpolation seam (material alone raises none), so this is
  the **(anchor)** branch. Its slot is whichever the enumeration-seeded first
  boundvert resolves to, and it is *not* invariant under a re-seeded ring; it is
  the §6.6.1.2 anchor divergence, not a tie-break outcome. An implementor chasing
  parity on this one face should recognise it as the anchor case rather than
  installing a fresh tie-break path for it.

<a name="seg1-miter"></a>

## 8.9.3.2 The `segments = 1` miter — the patch-face cap

Everything §8.9.5 works through — the arc's cross-section curve (the run's own
`profile` exponent, the inscribed quarter-circle only at the default
`profile = 0.5`; §8.9.5's [exponent-scope blockquote](08-09-05-00-miter-profile.md#arc-exponent-scope)), the
bulge sample, the fullness-seeded apex — lives at `segments ≥ 2`. This subsection pins the
**one-segment** case end to end, because it is a *different fill* rather than a
smaller one, and because the natural implementation slip here (an early-out that
skips the miter at one segment) is invisible in a face count. It covers both
miters; the inner one is stated first because it is the one with no
beveled-edge-count gate to hide behind.

Throughout, `n` is the junction's **boundvert ring size** and `s` its
**beveled-edge count**; §7.6.3's [ring-size box](07-06-03-patch-face-and-width.md#patch-face-ring-gate) is the
statement that these are the same number only under sharp miters, and this
subsection is where they come apart.

**(a) There is no `segments` floor on the construction.** At `segments = 1` the
miter is built *exactly* as §8.9.3 (inner) and §8.9.2 (outer) describe, with no
extra test anywhere:

- every sector that §8.9.1 classifies as **non-reflex *and* not straight**, at a
  junction whose `miter_inner` is non-`SHARP`, still has its meet-point boundvert
  promoted to an **arc start `B_1`** (own beveled edge cleared, leading flank
  retained as a plain leg), and a **new arc-end boundvert `B_3`** is still minted
  on the trailing flank and handed that flank's beveled edge (§8.9.3.1). **The
  "not straight" half is load-bearing** — §8.9.1's classification is three-way
  (reflex / straight / non-reflex), a straight sector fires no miter at all, and
  this is the sentence an implementor lifts into a branch condition. Writing the
  predicate as "every non-reflex sector" over-splits every straight sector in the
  mesh;
- `B_1` and `B_3` are still pushed apart by the §8.9.3 reposition — `spread`
  along each one's own flanking beveled edge, measured from the stored meet
  point. That slide is **`segments`-independent**: the one-segment ring positions
  are numerically the same as the `segments = 2` ones;
- `miter_inner = PATCH` and `miter_inner = ARC` are still indistinguishable (the
  §8.9.3 opening note holds unchanged at one segment — the two produce
  byte-identical meshes);
- the outer miter still fires on a reflex sector of an `s ≥ 3` junction past the
  §8.9.1 margin, still adds `+1` (`ARC`) / `+2` (`PATCH`) boundverts, and its
  neighbour-plane reposition still lands the same arc ends as at `segments = 2`.

**(b) What changes is the fill: the junction is closed by the patch face.** At
`segments = 1` the junction cap is the **single flat n-gon of §7.6.3** — the
**patch face**, the `seg = 1` degenerate of the vmesh machine (§8.5's opening) —
whose corners are exactly the boundvert ring **in ring order**, one corner per
boundvert and nothing else. Neither [V-ADJ] (§8.5) nor [V-CUTOFF] (§8.3) is
reached. The miter's only effect on the fill is that the polygon it closes has
more corners.

> **Naming.** §7.6.3 owns the name **patch face** for this n-gon, and that is the
> name used throughout this subsection. Elsewhere in §8 the same object is
> occasionally called the "ring polygon", the "cap", or the "single flat n-gon";
> all four name the one face, and none of them names a [V-ADJ] grid face.

**This does *not* make §8.9.5's `ADJ` restriction vacuous.** The tempting
inference — "no grid runs at one segment, so the `vmesh_method` restriction has
nothing to bite on" — is wrong, and it is wrong in the direction that loses a
whole behaviour. §8.9.5's restriction has **two halves**
([its own breakdown](08-09-05-00-miter-profile.md#miters-need-adj)):

- the *fill-existence* half — "the enlarged ring needs a fill to span it" — which
  does relax here, because the §7.6.3 patch face is that fill;
- the *parameter* half — `vmesh_method = CUTOFF` **forces both miter modes to
  `SHARP` up front** (§8.3.0.3) — which does **not** relax, because it is keyed
  on the `vmesh_method` argument alone with no `segments` qualifier anywhere in
  it.

So a `segments = 1` miter implementation must still test
`vmesh_method == ADJ` before building anything in this subsection. Measured on
the cube corner (`offset = 0.25`, `spread = 0.3`, inner `ARC`, `segments = 1`):
`ADJ` gives the mitered `16 / 24 / 10` of (g), `CUTOFF` gives `13 / 21 / 10` —
the `SHARP` output. The reflex fixture shows the same for the outer miter
(`ARC`: `ADJ` `11 / 17 / 8` vs `CUTOFF` `10 / 16 / 8`). Everything below assumes
`vmesh_method = ADJ`.

**(c) The one-segment miter profile is a straight chord with no interior
vertex.** A profile chain at `segments = 1` has samples only at its two
endpoints, so the miter arc between `B_1` and `B_3` materialises as **one plain
ring edge** — the straight segment between the two spread positions — and
contributes **no interior vertex**. The arc's stored corner (the §8.9.3 control
point) is still recorded but is **never sampled**, so at `segments = 1` it has no
observable effect whatsoever; the §8.9.5 bulge sample first
becomes visible at `segments = 2`. Two mistakes to avoid, both of which produce a
vertex that BMesh does not have: placing a bulge vertex *at* the stored corner,
and placing one at the chord midpoint. There is no vertex between `B_1` and
`B_3`.

> **The one-segment miter is also the one place a `spread = 0` inner miter is
> completely safe.** At `spread = 0` the split's two ends coincide exactly
> (§8.9.4), so the chord above has **length exactly zero** — and at `segments = 1`
> nothing reads it at all, neither as a direction nor as a cell axis. It is one
> ring edge between two coincident boundverts, carrying no interior sample, so
> there is no consumer for a degeneracy to reach. The ring, the patch face and
> **every count in (d)–(g)** are unaffected — a zero-`spread` `segments = 1` miter
> is still a genuine split and still distinguishable from `SHARP` by (h)'s test.
> (Read those counts off (d)–(g) as they stand, **including (f)'s
> `n = 2 → n' ≥ 3` carve-out**; do not re-derive them from the per-sector delta,
> which (f) is precisely about the counts that delta gets wrong.) From
> `segments ≥ 2` the degenerate chord stops being free, because the [V-ADJ] fill's
> chord-fraction resample then has a zero-length chain to parameterise;
> [§8.9.5.4](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) is where that is specified, scoped and
> measured, and it is the subsection to read before implementing `spread = 0` at
> any multi-segment count.

Unrolling the ring makes the whole one-segment change legible:

```text
  the ring, unrolled  (`══` a ring edge of a beveled edge's chamfer strip,
                       LABELLED by the beveled edge it crosses — `══ g_k ══`
                       is the ring edge the strip of `g_k` contributes;
                       `──` the new miter chord; `●` a ring boundvert)

  SHARP     …══ g_k ══●══ g_(k+1) ══…
                      B_k          one ring corner per sector

  mitered   …══ g_k ══●─── chord ───●══ g_(k+1) ══…
                      B_1           B_3
                      └─no interior─┘
                      slid `spread` slid `spread`
                      along g_k     along g_(k+1)
```

**(d) Per split sector the miter is exactly a vertex split — `+1 V`, `+1 E`,
`+0 F`.** Take the simplest sector — one incident original face, no absorbed
legs. Its sharp meet-point boundvert is then incident to four faces: the two
flanking chamfer strips, the sector's own original face, and the junction cap.
Splitting it hands one chamfer strip to `B_1` and the other to `B_3`, leaves
*both* new boundverts on the sector's own face and on the cap, and the new chord
is precisely the edge that separates those two. That is the textbook vertex
split — one vertex, one edge, **no face**. The cap and the sector's own original
face each simply gain a corner. This is why a mitered `segments = 1` junction has
the **same face count** as its sharp counterpart, and it is the reading that makes
the count observable at all: a face-count check alone cannot see the inner miter
at one segment.

A sector that absorbed unbeveled legs (§7.6.1) fans several original faces to the
one boundvert instead of one, so the "four faces" bookkeeping above changes — but
the split still costs `+1 V / +1 E / +0 F`, because **each** absorbed leg
re-attaches to one *or* the other of the two new ends and none of them lands
anywhere else. There is no interior sample for the §8.9.2 index rule to spread
them over at one segment, so every leg's profile-sample index resolves to `0`
(the `B_1` end) or `segments = 1` (the `B_3` end) — which end a given leg takes
follows §8.9.2's index assignment, and for an **odd** leg count the middle leg's
`segments / 2` index floors to `0`, i.e. the `B_1` end. ("Each lands on one of
the two ends" is *not* "they all land on the same end": at an even leg count they
divide between the two.) Rather than re-derive the fan bookkeeping per shape,
read the delta off the ring directly — that is what (e) is for.

**(e) The closed form.** At `segments = 1` a beveled junction of ring size `n`
contributes exactly

```text
   vertices     n
   ring edges   n        when n ≥ 3
                1        when n = 2   (the §7.6.3 two-boundvert degenerate:
                                       the two chamfer strips share one seam edge)
   cap faces    1        when n ≥ 3
                0        when n = 2
```

and each miter only raises `n`: `+1` per **non-reflex, non-straight** sector when
`miter_inner` is non-`SHARP`, `+1` for an outer `ARC`, `+2` for an outer `PATCH`
(§8.9.6). Nothing else in the mesh changes count — the chamfer strips, the
terminal closes and the incident original faces keep their face counts; the
incident faces merely gain corners. So for a junction already at `n ≥ 3`, turning
a miter on costs `(+Δn V, +Δn E, +0 F)`.

**(f) The `n = 2` exception — a miter can *create* a patch face.** The "no patch
face" rule of §7.6.3 is keyed on the **boundvert ring size** `n`, not on the
beveled-edge count `s` (§7.6.3's [ring-size box](07-06-03-patch-face-and-width.md#patch-face-ring-gate)). A
two-beveled-edge junction has a two-boundvert ring under `SHARP` and therefore no
patch face; switch `miter_inner` to non-`SHARP` and **each of its sectors that
classifies non-reflex and non-straight** splits, so `n` rises and a patch face
**appears** as soon as `n ≥ 3`.

**The split count is a per-sector question, so `n'` is not always `4`.** A
two-beveled-edge junction has two sectors, and each splits independently:

```text
   both sectors non-reflex & non-straight   →  n' = 4,  quad patch face
   exactly one of them qualifies            →  n' = 3,  triangular patch face
   neither qualifies (both straight, say)   →  n' = 2,  no patch face at all
```

§8.3.0.3 states the same thing from the fill side ("`n == 3` **or** `n == 4`").
Writing this as "both sectors split, the ring becomes four" is the over-general
form; it is right for the worked shape in (g) and wrong in general.

**All three rows are measured, and the `n' = 3` row has a named witness.** Take a
cube whose `y = −1` face is split along the diagonal `{0, 5}` (so corner
`(1, −1, −1)` carries four faced spokes, one of them in-plane), `offset = 0.25`,
`spread = 0.3`, `miter_inner = ARC`:

| beveled pair | `SHARP` (`n = 2`) | `ARC` | `n'` | patch face |
|---|---|---|---|---|
| `{0,4}` + `{0,5}` | 12 / 20 / 10 | 13 / 22 / 11 | **3** | triangle |
| `{0,3}` + `{0,5}` | 12 / 20 / 10 | 14 / 23 / 11 | **4** | quad |
| `{0,1}` + `{0,5}` | 12 / 20 / 10 | 14 / 23 / 11 | **4** | quad |

Same fixture, same corner, same disk valence, same in-plane count — and the ring
still comes out `3` for one pair and `4` for the other two, because the two
sectors of each pair classify differently. That is the whole content of the table
above, and it is why "both sectors split" cannot be assumed. The `n' = 3` row is
also the ring §8.5.5.5(f.5)'s
[reachability box](08-05-05-05e-parity-and-profile-variants.md#even-n-weld-reachability) turns on; both are pinned by
`bevel_square_weld_reachable_on_miter_enlarged_ring_oracle`.

On the `n = 2 → n' ≥ 3` shapes the inner miter's face delta is `+1`, and its edge
delta is `n' − 1` (the single shared seam edge is replaced by the `n'` ring
edges), not `Δn`. This is the one place where reading the delta as "per-sector
`+1 V / +1 E / +0 F`" gives the wrong answer; read it from the closed form in (e)
instead.

**(g) Worked counts.**

*Cube corner* (`Fixture::cube`, the three edges at the corner `(1, −1, −1)`,
`offset = 0.25`, `spread = 0.3`, `miter_outer = SHARP` — a plain convex corner has
no reflex sector, §8.9.1). Three non-reflex sectors, all split:

| `miter_inner` | ring `n` | V | E | F | cap |
|---|---|---|---|---|---|
| `SHARP` | 3 | 13 | 21 | 10 | triangle |
| `ARC` (= `PATCH`) | 6 | 16 | 24 | 10 | hexagon |

[![The SHARP triangle sits above the ARC hexagon. Arrows run counterclockwise from corner 1 on the right through 2, 3, 4, 5 and 6 and back to 1.](../../assets/illustrations/bevel-cube-hexagon-light.webp)](../../assets/illustrations/bevel-cube-hexagon-light.webp)

*Both views show the one-segment patch from outside the cube at the same scale.
Before uses `miter_inner = SHARP` and After uses `ARC`. The outward normal
`(1, −1, −1)` points toward you. Each inset dot starts an arrow along
one side of the hexagon. Follow the arrows counterclockwise from 1
and back to 1. Numbers 1–6 mark the six corners in the order of the
coordinates in the text diagram.*

<details markdown>
<summary>Text diagram</summary>

The patch face is the hexagon through the six ring corners. **As emitted** — i.e.
in the face's own loop order, which is the winding the operator writes — that
cycle is

```text
   (1,    −0.45, −0.75)  →  (1,    −0.75, −0.45)  →  (0.75, −1,    −0.45)
   (0.45, −1,    −0.75)  →  (0.45, −0.75, −1)     →  (0.75, −0.45, −1)     → (back to the first)
```

whose normal points along `(1, −1, −1)`, i.e. **outward** from the corner — the
sense §7.6.3 requires of every patch face. Reversing this listing gives the same
*undirected* ring (the same six corners with the same adjacency) but the
**inward** normal `(−1, 1, 1)`, so the order above is not decorative: it is the
winding. A canonical form that is reflection-tolerant will not catch a reversal,
which is precisely why it is pinned here in prose.

</details>

These are the *same* six points §8.9.5 lists as `B_0 … B_5` for the
`segments = 2` ring (as an unordered set — §8.9.5's listing is not claimed to be
in emitted loop order), confirming (a)'s `segments`-independence of the spread
slide. Note what is **absent** relative to
`segments = 2`: all six mid-chain samples `m_0 … m_5` (the three arc bulges and
the three edge cross-sections) and the welded apex `(0.85982, −0.85982,
−0.85982)`. The sharp baseline's three ring corners were `(0.75, −1, −0.75)`,
`(1, −0.75, −0.75)`, `(0.75, −0.75, −1)`, each of which the miter replaced by a
`spread`-separated pair.

*Single-face reflex junction* (`offset = 0.2`, `spread = 0.3`,
`miter_outer = SHARP`, three beveled apex edges — two non-reflex sectors and one
reflex sector left sharp):

| `miter_inner` | ring `n` | V | E | F |
|---|---|---|---|---|
| `SHARP` | 3 | 10 | 16 | 8 |
| `ARC` | 5 | 12 | 18 | 8 |

The mitered patch face is the pentagon whose **emitted** loop order is

```text
   (−0.36801, 0.64257,  0.43587)   (−0.19480, 0.71349, 0.43471)
   ( 0.19480, 0.71349,  0.43471)   ( 0.36801, 0.64257, 0.43587)
   ( 0,      −0.24495,  1.24495)                      ← the reflex meet-point,
                                                        untouched (outer SHARP)
```

— read as a cycle, in that direction. Like the cube listing above (which was
corrected in the same pass and is now labelled "As emitted"), this is the
operator's own loop order: **both** worked patch faces in this subsection are
stated in the sense the operator writes, and neither is a merely-undirected ring.

Each narrow sector's sharp meet-point `(∓0.19480, 0.46937, 0.60908)` split into
the two ends above, each exactly `0.3` from it along its own flanking edge.

*Two-beveled-edge junction* — the (f) exception, on the same cube corner with
only **two** of the three edges beveled (`Fixture::cube` edges `{0,1}` and
`{0,3}`, leaving `{0,4}` unbeveled and absorbed; `offset = 0.25`,
`spread = 0.3`). Both of this shape's two sectors classify non-reflex and
non-straight, so both split — this is the `n' = 4` row of (f)'s table, not the
general case:

| `miter_inner` | ring `n` | V | E | F | patch face |
|---|---|---|---|---|---|
| `SHARP` | 2 | 11 | 17 | 8 | none (§7.6.3) |
| `ARC` | 4 | 13 | 20 | 9 | quad |

`+2 V`, `+3 E`, `+1 F` — matching (e)'s closed form (`Δn = 2`, edges `1 → 4`,
patch `0 → 1`), and *not* the `+2 V / +2 E / +0 F` a naive per-sector reading
predicts.

**(h) The implementation slip this subsection exists to prevent.** The tempting
short-cut is a `segments == 1` early-out that skips the arc-start split — the
reasoning being "there is no arc to sample at one segment, so there is nothing to
build". That is wrong: the split is topological and happens *before* any
sampling. Its symptom is that the non-sharp inner output becomes **identical to
the `SHARP` output** — one vertex and one edge short per split sector, with
the face count *coincidentally correct* by (d), so any check that only compares
face counts (or that only exercises `segments ≥ 2`, where the grid fill makes the
divergence loud) will pass.

The A/B arm that holds this open is
`bevel_edge_inner_miter_arc_single_segment_arc_start_cube_corner` in
`bmesh-compat-tests/tests/op_bevel.rs`. It is **currently `#[ignore]`d** pending
the loopmesh side: it is a real cross-backend A/B test for a *diagnosed* gap, not
a self-test scaffold, and it fails today. Its oracle side asserts the cube-corner
`16 V / 24 E / 10 F` tabulated above; the `13 V / 10 F` quoted in its ignore
reason is the **recorded loopmesh output** at the time of diagnosis — a
measurement of the divergence, not a claim about BMesh. (BMesh's own `SHARP`
output on that fixture happens to carry the same `13 V / 10 F`, which is exactly
what makes the divergence hard to see.) When the loopmesh side lands, the arm is
un-ignored and the row promotes.

**(i) Attribute donors at the one-segment miter.** The miter changes *which* face
donates to the enlarged patch face, and changes nothing about the strips. Taking
the three face kinds a split sector touches, in the order an implementor meets
them:

- **The enlarged patch face.** It is still a **ring-spanning fill** in §6.6.1's
  taxonomy — the junction patch of §7.6.3 with more corners — so **the donor rule
  is unchanged**: the whole face inherits the per-face block of the
  **representative face of the ring's *first* boundvert**, resolved by §6.6.1's
  `representative_face_of_boundvert` primitive **through whichever arm that
  boundvert's edge state selects** — which is *not* always the own-beveled-edge
  arm, and the next bullet is the case where it is not. §6.6.1.4's
  interpolation-seam tie-break displaces the result when the corner carries a
  seam. Being ring-spanning, it is the **(anchor)** branch, so *which* boundvert
  is first is the fan's starting-edge choice and carries §6.6.1.2's documented
  non-invariance.
- **But the donated *value* is not preserved across `miter_inner` — and the
  reason is *not* that the ring's first slot changes hands.** The rule being
  unchanged does not make the outcome unchanged, and the mechanism is the trap.
  Walk it in the order §7.6.1.2 and §8.9.3.1 fix it:

  - §7.6.1.2 step 3 makes `B_0` **the boundvert of the sector that opens at
    `g_0`**, and its fact 3 makes that boundvert's *own* spoke the sector's
    **trailing** edge `g_1`. So under `SHARP` the ring's first slot resolves
    through §6.6.1's **own-beveled-edge arm**, donating `prev_face(g_1)`.
  - §8.9.3.1's split **retains** the meet-point boundvert as the arc start — its
    own beveled edge is *cleared*, its leading flank `g_0` is kept as a plain leg
    — and **mints** the arc end `B_3` on the trailing flank, handing `B_3` the
    beveled edge `g_1` the meet point used to own.
  - Therefore the ring's first slot holds the **same object** it held under
    `SHARP`. What changed is which arm that object resolves through: with no own
    beveled edge left it falls to the **`first_edge` arm**, donating
    `prev_face(g_0)` — the neighbour across its *leading* flank. Meanwhile the
    newly inserted `B_3` carries the **unchanged** sharp rep `prev_face(g_1)`,
    one slot further along the ring.

  So the donor moves because the **first boundvert was demoted from one arm of
  the primitive to the other**, not because a different boundvert became first.
  Measured on the cube corner (`offset = 0.25`, `spread = 0.3`, `segments = 1`)
  with the three faces incident to the beveled corner carrying distinct material
  slots — `z = −1` → slot 1, `x = 1` → slot 2, `y = −1` → slot 3:

  | `miter_inner` | patch face | donated slot | which arm |
  |---|---|---|---|
  | `SHARP` | triangle | **2** (the `x = 1` face) | own-beveled-edge, `prev_face(g_1)` |
  | `ARC` | hexagon | **1** (the `z = −1` face) | `first_edge`, `prev_face(g_0)` |

  Same rule, same first boundvert, different arm, different answer. The
  **two-material** single-face reflex junction — the variant whose flanking faces
  carry distinct slots, so the shift is observable at all — shows the same move
  (`SHARP` triangle → slot 2, `ARC` pentagon → slot 1); on the undecorated
  single-material variant every donor reads the same slot and the shift is
  invisible. Two mis-optimisations this bullet exists to prevent,
  and the second is the subtle one:

  1. carrying the sharp cap's donor straight over to the mitered cap — wrong
     whenever the junction straddles a material boundary;
  2. concluding that because the ring enumeration still starts at the *same
     boundvert object*, the donor must be unchanged. It is exactly the same
     object; what moved is the arm. An implementation that caches the rep on the
     boundvert at ring-construction time, before the split clears its own edge,
     reproduces `SHARP`'s answer under `ARC` and passes every topology-only
     check.
- **The split sector's own original face.** A **re-stitched original** (§6.1 /
  §7.1): it keeps its own whole per-face block, donor-free, and stage 2 is
  suppressed for it (§6.6). The split only gives it one more corner — measured,
  each of the cube corner's three incident originals goes from a quad to a
  pentagon and keeps its slot (1, 2, 3 respectively) across `SHARP` → `ARC`. Its
  per-corner blend is templated on **itself, pre-bevel**, on every corner
  including the new pair (§6.6's re-stitch carve-out, §5.2.1).
- **The two flanking chamfer strips.** At `segments = 1` each is the single strip
  quad of §7.1, whose donor is `prev_face(E)` at the beveled edge's anchored
  endpoint (§6.6.1's strip bullet) — a rule keyed on the **edge**, with no ring
  or boundvert input at all. The miter therefore cannot move it, and does not:
  measured, all three cube-corner strips donate the same slot under `SHARP` and
  under `ARC` (2, 3 and 3). The §6.6.1.4 edge-level seam tie-break still reaches
  the `segments = 1` strip quad exactly as it does without a miter.

> **What this does *not* pin: per-*loop* interpolated values at the new corners.**
> The measurements above are per-**face** blocks (material slot), which is what
> the layer-aware canonical form reads on this axis. The value a blendable
> per-loop layer (UV, colour) receives at the two *newly created* corners — the
> `B_1` / `B_3` pair on the split sector's own face and on the patch face — is
> **not** measured here and **not** pinned by any A/B arm. It is filed as a named
> residual, `bevel:seg1-miter-loop-interp`, in
> [`../../bmesh-parity/FOLLOWUPS.md`](https://github.com/kurn-app/bmesh-parity/blob/main/FOLLOWUPS.md) with the
> reproducer parameters. Treat the donor rules above as complete for the per-face
> block and silent on the per-loop blend.
