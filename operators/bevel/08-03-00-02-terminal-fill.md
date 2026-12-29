# 8.3.0.2 The valence-≥4 terminal fill, pinned (the poly-fill builder: when to fan, when not to)

§8.3.0.1 established *that* a valence-≥4 terminal gets one fill face and not a
cutoff. This subsection pins the fill to the depth an implementer needs, because
there are **three** traps, and they are independent:

1. **The vertex-count trap.** The "one fill face" framing invites building a
   **single triangle** (three verts) when the real ring carries the beveled edge's
   whole `segments + 1`-wide through-chain plus the leg vert(s). Minting too few
   verts here is exactly the failure a stubbed terminal close produces — the ring
   is under-built and the strict A/B diverges by the missing chain samples.
2. **The fan trap.** Having built the right ring, it is tempting to *always* fan
   it into triangles. BMesh does not. **It fans the ring only when the ring has
   exactly three boundverts** (i.e. exactly one leg vert) — and, under the
   **custom** profile type, not even always then. With four or more boundverts it
   emits the ring **whole** — a single n-gon, no diagonals. An implementation that
   fans unconditionally produces the right verts at the right positions and still
   fails the A/B, purely on face count and face size. This is a real, measured
   divergence, and it is what the "The fill's interior edges" rule below exists to
   prevent.
3. **The ring-order trap.** The ring listing is the emitted face's loop order, so
   the *direction* the legs are enumerated in decides whether the face is a simple
   polygon or a **bow-tie**, and the *sense* of the walk decides whether its normal
   points out of the solid or into it. Both are free parameters until pinned, and
   nothing about "one fill face" pins them. "The leg-numbering convention" and "The
   winding" below do.

**What the terminal builder emits (the vertex set).** At a terminal of disk
valence `n` (one beveled edge `E`, `n − 1` un-beveled legs), the fill **ring** is
walked as (this is the ring whether or not it is later fanned — see the
boundvert-count rule below):

```text
   [ chain rung 0, chain rung 1, …, chain rung segments,   // the E through-chain
     leg vert for non-adjacent leg 1, …, leg vert for non-adjacent leg (n−3) ]
```

- **The `segments + 1` through-chain rungs.** These are the *far ends* of `E`'s
  longitudinal profile chains — the same chain [P]/[S] place along `E`, sampled at
  the terminal end. Rung `0` is the chain-owning boundvert (`start`), rung
  `segments` is the other flanking boundvert (`end`), and rungs `1 … segments − 1`
  are the interior profile samples. Their placement is **not** new machinery:
  - `start` and `end` are the two `E`-flanking boundverts, placed by the terminal
    leg-meet (§7.5.1) against `E`'s two disk-adjacent legs. At a **planar**
    terminal they land exactly on those two legs' lines.
  - each interior rung is the profile-cell sample of §8.2.2.1, taken **in the
    terminal-far-end profile plane** (the §8.2.2.1 `v_term`-anchored plane snap,
    which fires for every terminal whose disk has ≥ 3 edges). It is the "peak"
    that bulges outward from the `start–end` chord, flat in the rim plane.
- **One leg vert per non-adjacent leg.** For each un-beveled leg **not** adjacent
  to `E` in disk order (there are `n − 3` of them), one boundvert slid along that
  leg from the terminal vertex (§7.5), numbered per the convention below. The slide
  distance is the beveled edge's spec offset — **plain** for the superellipse family
  at `profile ≥ 0.25`, and `offset·√2` for the **custom** profile type or for
  superellipse `profile < 0.25` (strictly below), per §8.3.0.1's `leg_slide_distance`
  rule. So it is constant across the whole `profile ≥ 0.25` band — the flat straight
  chord (`0.25`) and the round arc (`0.5`) put the leg vert at the *identical* point,
  which is what the flat-profile oracle below measures. On the lengthened branches
  the resulting distance is subject to §4.1's slide clamp, whose knee sits at only
  `|leg| / √2` — see §8.3.0.1's ["Interaction with §4.1's slide clamp"](08-03-00-00-cutoff-and-strips.md#leg-slide-clamp-knee).

So the fill ring has `(segments + 1) + (n − 3)` boundary verts. The original
terminal vertex is **consumed** (removed): the leg verts sit on the legs where it
used to be, and the surrounding faces re-stitch onto the ring. The **net** vertex
delta a valence-`n` terminal contributes is therefore
`(segments + 1) + (n − 3) − 1` — for the workhorse **valence-4, `segments = 2`**
case that is `3 + 1 − 1 = 3` new verts (two flanking + one interior + one leg,
minus the one consumed terminal vertex): the "+3 per terminal" budget.

<a id="terminal-leg-numbering"></a>

**The leg-numbering convention (pin this before drawing anything).** The legs are
numbered **in ring order**, which is the disk order continuing *past* `E`, and the
enumeration direction is not free — get it backwards and the emitted face
self-intersects. Concretely, walking the disk away from `E` in the ring's traversal
sense:

```text
   disk order:  … , leg_(n−3) , [E's preceding leg] , E , [E's following leg] , leg_1 , leg_2 , …

   ring order:  start (= meet of preceding leg and E)
                chain interiors 1 … segments−1
                end   (= meet of E and following leg)
                leg_1 , leg_2 , … , leg_(n−3)
                → back to start
```

So **`leg_1` is the vert on the non-adjacent leg nearest `end`** (the first leg met
after `E`'s following leg) and **`leg_(n−3)` is the one nearest `start`** (the last
leg before `E`'s preceding leg). `leg_1` is a ring-neighbour of `end`; `leg_(n−3)` is
a ring-neighbour of `start`. The two `E`-flanking legs never receive a leg vert —
their contribution is `start` and `end` themselves. Number them the other way round
while emitting the face in the listed order and the result is a **self-intersecting
bow-tie n-gon**: right verts, right face count, silently wrong face.

<a id="terminal-fill-winding"></a>

**The winding.** The ring listing above **is** the emitted face's loop order — the
fill face is created from that vertex sequence directly, with no reversal and no
normal recalculation — so the ring's traversal sense *is* the fill's orientation, and
it must be right. The traversal sense is the disk walk that runs
**counter-clockwise around the terminal vertex as seen from outside the solid** (i.e.
from the side the surrounding faces' normals point). Equivalently, and this is the
checkable form: **the fill is wound so its normal points outward, agreeing with the
faces it replaces** — every edge the fill shares with an arriving strip face, or with
a surviving face that absorbed a leg vert, is traversed by the two in *opposite*
directions, the ordinary manifold-consistent winding. An implementation that walks the
disk the other way emits an inward-facing fill: same verts, same face count, inverted
normal. The fan triangles, when the ring is fanned, **inherit** this orientation: the
fill is built as one polygon *first* and only then cut by face splits, and a face
split hands both halves the parent's traversal direction (the diagonal is walked one
way in one half and the other way in the other; see `BM_face_split` in
[BMESH_API.md](../../BMESH_API.md)) — so no separate rule is needed for them.

**The fill's interior edges — the boundvert-count rule.** The ring above is closed
and filled. Whether it is **fanned into triangles** or **emitted whole as one
n-gon** is decided by a single integer, and this is the rule to get right:

> **Count the ring's boundverts** — *not* its verts. The ring's boundverts are the
> two `E`-flanking ones (`start`, `end`) plus one per non-adjacent leg (the **leg
> verts**); the through-chain's interior rungs are *not* boundverts and never count.
>
> - **Two ⇒ no fill at all** — the valence-3 through-strip of §8.3.0.1.
> - **Three ⇒ fan the ring** from its one leg vert. **Exception (custom profile
>   only):** under `profile_type = CUSTOM` (§8.6.3), if that leg vert lies — within
>   tolerance — **in the beveled edge's profile plane**, the ring is emitted **whole**
>   instead. See "the custom-profile un-fan" below.
> - **Four or more ⇒ emit the ring whole** as a single n-gon, with no interior
>   diagonals whatsoever, under **every** profile type.

**Boundvert, not a new element class.** "Leg vert" is just this guide's name for the
**fan pivot** — the boundvert that a non-adjacent leg contributes. It is a boundvert
in the settled sense of §6.6.1 (and the donor / material rules of §6.6.1 apply to it
unchanged); it is *not* a separate element class, and it is *not* a through-chain
rung. The two `E`-flanking boundverts (`start`, `end`) are boundverts too, born of the
§7.5.1 leg-meet — they simply are not *leg* verts. The interior chain rungs (the
peaks) are neither.

**How you count.** The boundvert count is a function of the terminal's **disk valence
alone**, and is *independent of `segments`*:

```text
    boundverts(n) = n − 1         # n = disk valence of the terminal vertex
    leg_verts(n)  = n − 3         # = boundverts(n) − 2, the two E-flanking ones
```

so valence 3 → 2 boundverts (0 leg verts), valence 4 → 3 (1), valence 5 → 4 (2),
valence 6 → 5 (3). Whereas the ring's **size** — its vertex count — mixes in
`segments`:

```text
    ring_size(n, segments) = (segments + 1) + (n − 3)
```

The two quantities are different functions, and only the first one drives the fill.

**What `n` counts (and what it does not).** `n` is the **face-bearing** disk valence
of §7.2.1 — the number of incident edges carrying **at least one face**. A
mesh-**boundary** (radial-1) leg counts, exactly like an interior one. A **wire**
(radial-0) spoke does **not** count: it is not in the disk, it is not a leg, and it
contributes **nothing** to `boundverts(n)`, `leg_verts(n)`, or `ring_size` (§8.3.0.4).
A terminal whose disk carries three faced legs and one wire is a **valence-4**
terminal for every formula in this subsection — three boundverts, one leg vert, a
fanned fill — not a valence-5 one.

**Boundary terminals use these same formulas.** Nothing above assumes the terminal's
fan is closed. A terminal on the mesh boundary — an **open fan**, whose disk order
closes up across one faceless gap — takes `boundverts(n) = n − 1` and the same
2 / 3 / ≥4 fill discriminant, with no special case anywhere. §8.3.0.2.2 states this
explicitly and says what the gap does to the fill's boundary.

**The fan case — three boundverts (valence 4, one leg vert, any `segments`).** The
ring is `[start, interior_1, …, interior_(segments−1), end, leg]` and it is
triangulated as a fan **from the leg vert** — never from a chain rung. The triangles
are the run
`(leg, start, interior_1), (leg, interior_1, interior_2), …, (leg, interior_(segments−1), end)`
— that is `ring_size − 2 = segments` triangles, and every diagonal emanates from
`leg`. (The pivot is the ring's **last** vert, which by the numbering convention
above is `leg_(n−3)` — here the only leg vert, the one ring-adjacent to `start`. That
is why the run starts at the triangle `(leg, start, interior_1)`.) At `segments = 1`
the run **degenerates**: the ring is already the triangle `[start, end, leg]`, there
are no interior rungs to name, no diagonal is drawn, and the fill is that single
triangle — consistent with `fill_faces(4, 1) = 1` below. At `segments = 2` the ring
is the 4-gon `[start, peak, end, leg]`, split by the single diagonal `leg–peak` into
exactly **two** triangles `(start, peak, leg)` and `(peak, end, leg)`:

[![The ring runs from start through peak, end and leg back to start. The split adds a single diagonal between leg and peak.](../../assets/illustrations/bevel-terminal-fan-light.webp)](../../assets/illustrations/bevel-terminal-fan-light.webp)

*This schematic shows the two-segment superellipse fan from outside,
with `start` on the right. The three boundverts are `start`, `end` and
`leg`. The interior chain sample is `peak`. Each inset dot starts one
directed edge use. Along the diagonal the left arrow runs from `leg`
to `peak` and the right arrow from `peak` to `leg`.*

<details markdown>
<summary>Text diagram</summary>

```text
   valence 4, segments = 2 — ONE leg vert ⇒ FAN from it

            peak                          peak
           /    \                        /  |  \
      start      end     ==>        start   |   end
           \    /                        \  |  /
            leg                            leg
                                    diagonals: leg–peak
                                    faces: 2 triangles

   ring: start → peak → end → leg → (back to start);  fan pivot = leg (the
   ring's last vert), so the diagonals run leg–peak.
```

</details>

**The whole-n-gon case — four or more boundverts (valence ≥ 5, two or more leg
verts, any `segments`).** The ring is `[start, interior_1, …, end, leg_1, …,
leg_(n−3)]` and it is emitted **as one face**. No centre is chosen, no diagonal is
drawn, no triangle is produced. A valence-5 terminal at `segments = 1` has the 4-vert
ring `[start, end, leg_1, leg_2]` and yields **one quad**; a valence-6 terminal at
`segments = 1` has the 5-vert ring `[start, end, leg_1, leg_2, leg_3]` and yields
**one pentagon**. Both diagrams below are drawn **in ring order** — so, per the
numbering convention, `leg_1` sits next to **`end`** and the last leg vert
(`leg_2` / `leg_3`) sits next to **`start`**. The diagrams fix *adjacency*, not the
viewing side; for the face's orientation see "The winding" above:

[![One quad follows start → end → leg_1 → leg_2 → start with no diagonal.](../../assets/illustrations/bevel-terminal-quad-light.webp)](../../assets/illustrations/bevel-terminal-quad-light.webp)

*At valence 5 with one segment, the fill is one quad. This outside
view isolates the ring above. Below, each inset dot starts an arrow
along one side of the face. Follow `leg_2` back to `start`.*

<details markdown>
<summary>Text diagram</summary>

```text
   valence 5, segments = 1 — FOUR boundverts (2 leg verts) ⇒ NO FAN, emit whole

      start ────────── end               start ────────── end
        │                │                 │                │
        │                │      ==>        │   one quad     │
        │                │                 │  (no diagonal) │
      leg_2 ────────── leg_1             leg_2 ────────── leg_1

   ring: start → end → leg_1 → leg_2 → (back to start)

   (An erroneous fan would pivot on the ring's last vert — leg_2, the one next to
    start — and add the diagonal leg_2–end, splitting this into two triangles.
    BMesh does NOT do that at four boundverts. The face stays a quad.)

```

</details>

[![One pentagon follows start → end → leg_1 → leg_2 → leg_3 → start with no diagonal.](../../assets/illustrations/bevel-terminal-pentagon-light.webp)](../../assets/illustrations/bevel-terminal-pentagon-light.webp)

*At valence 6 with one segment, the fill is one pentagon. The upper
view shows the isolated ring from outside. Each inset dot below starts
an arrow along one side of the face. From `leg_2`, pass through
`leg_3` to return to `start`.*

<details markdown>
<summary>Text diagram</summary>

```text

   valence 6, segments = 1 — FIVE boundverts (3 leg verts) ⇒ NO FAN, emit whole

              start ─── end                     start ─── end
             /             \                   /             \
         leg_3              leg_1    ==>   leg_3  pentagon   leg_1
             \             /                   \             /
              \─ leg_2 ──/                      \─ leg_2 ──/

   ring: start → end → leg_1 → leg_2 → leg_3 → (back to start)
                                            faces: 1 (no diagonals)
```

</details>

Emitting the face in the *listed* order while numbering the legs the other way round
(putting `leg_1` next to `start`) produces a **self-intersecting, bow-tie n-gon** —
the same verts, the same face count, and a silently wrong face. Pin the numbering
convention above before you emit.

**Ring SIZE is not the discriminant — the counterexample that settles it.** It is
tempting to reach for "small rings get fanned, big ones don't", or for a rule keyed
on the ring's vertex count. Both are wrong, and one fixture refutes them outright:

| terminal | `segments` | boundverts | leg verts | ring | ring size | BMesh emits |
|---|---|---|---|---|---|---|
| **valence 4** | **2** | **3** | **1** | `[start, peak, end, leg]` | **4** | **2 triangles** (fanned from `leg`) |
| **valence 5** | **1** | **4** | **2** | `[start, end, leg_1, leg_2]` | **4** | **1 quad** (whole, no diagonal) |

Both rings are **4-gons**. The oracle fans the first and does not fan the second.
No rule keyed on ring size — nor on face count, nor on `segments` — can separate
those two lines. The **boundvert count** does: three in the first row (one leg
vert), four in the second (two). (Both rows are **superellipse**-profile rows. The
first row is the one the profile *type* can flip — under a custom profile it may
un-fan, per the exception below; the second cannot, because ≥ 4 boundverts are
emitted whole under every profile type.)

<a id="custom-profile-unfan"></a>

**The one profile-keyed exception — the custom-profile un-fan.** The profile *value*
is not a discriminant: within a fixed valence and `segments`, sweeping `profile`
across the superellipse family (§8.6.2) never changes the fill's face structure —
the flat straight chord and the round arc produce the identical face set and only
vertex *positions* differ (§8.3.0.2.1 measures this). The profile **type** (§8.6.3),
however, *is* a discriminant, at exactly one point:

> At the **three-boundvert** case (valence 4, one leg vert) **and only there**, when
> `profile_type = CUSTOM`, the builder tests whether the leg vert lies in the
> **profile plane** of `E`'s chain-owning boundvert — the plane
> (`plane_point`, `mid_plane_normal`) of §8.2.2.1, which at a terminal has already
> been re-anchored by the terminal-far-end plane snap, so it is the rim plane through
> the terminal vertex, `start` and `end`. If the leg vert lies **within tolerance** of
> that plane, the ring is emitted **whole** instead of fanned.
>
> **The tolerance is coarse, and its magnitude matters** — this predicate decides
> `segments` triangles versus a single n-gon, so guessing it wrong is a face-count
> divergence, not a rounding difference. The test compares the leg vert's **squared**
> distance to the plane against the **un-squared** coarse geometric epsilon
> `1e-4` — i.e. `dist_to_plane² < 1e-4`. Note the mismatch and **keep it**: because the
> left side is squared and the right side is not, the effective *linear* tolerance is
> the epsilon's square root, a very loose **`1e-2`** in model units. That is the
> behaviour to reproduce. Do **not** "fix" it into a squared-vs-squared comparison, and
> do **not** substitute the fine epsilon (`1e-6`) used elsewhere for exactness checks:
> either change tightens the predicate by orders of magnitude and un-fans rings the
> oracle fans (or fans rings it emits whole).

The reason is geometric, not bookkeeping: a custom profile can dip inside the
straight chord, and a fan diagonal drawn from a leg vert that already lies *in* the
profile plane would then **overhang** the cross-section — a visible spike. Emitting
the ring whole avoids the overhang. Note what the test is *not*: it is not keyed on
the profile being flat, and it never fires for the superellipse family however flat
the `profile` value makes the cross-section. Four-or-more-boundvert rings are emitted
whole anyway, so the exception has nothing to do there; the two-boundvert case has no
fill.

(An earlier revision of this subsection claimed *no* profile-keyed un-fan existed at
all, on the strength of an oracle run at superellipse `profile = 0.25` — which cannot
reach this branch, since it is keyed on the profile **type**. That retraction was
itself wrong and is withdrawn: the un-fan is real, it is the clause above, and
§8.3.0.2.1's flat-profile oracle simply does not exercise it.)

**Face count, in one line.**

```text
    fill_faces(n, segments) = 0                 if n == 3          # no fill (2 boundverts)
                            = segments          if n == 4          # fan: ring_size − 2
                                                                   #   (= 1 at segments == 1)
                            = 1                 if n >= 5          # whole n-gon

    # exception: at n == 4 with profile_type == CUSTOM and the leg vert in the
    # profile plane, the fill is 1 whole n-gon, not `segments` triangles.
```

A terminal-close implementation whose face count disagrees with that table places
every vertex correctly and still fails the strict A/B, on face count and face size
alone.

**Vmesh-independence — pinned by oracle (the terminal peak does *not* depend on
`vmesh_method`).** The terminal builder never routes through the cutoff (§8.3) or
adjacency-grid (§8.5) machinery; those apply **only** at a multi-beveled-edge
junction. This is directly observable on the hexagonal-bipyramid apex (see below):
beveling all six top-apex spokes at `offset = 0.25`, `segments = 2`, the six rim
**terminal fills come out vert-for-vert identical under `CUTOFF` and `ADJ`** (they
are valence-4 terminals, so here the fill *is* a fan) — every
flank, peak, and leg vert around each rim vertex lands at the same position on both
paths. (The apex **junction** fill, by contrast, genuinely differs between the two
methods: `CUTOFF` mints an extra ring of apex-region interior verts that `ADJ` never
builds, so the *whole-mesh* counts diverge — `ADJ` yields `38 V / 78 E / 42 F`,
`CUTOFF` yields `43 V / 84 E / 43 F`. The two methods coincide on the terminals, not
on the junction — see the diagnostic below.) In particular **the interior peak of
each terminal fill is at one single position regardless of `vmesh_method`**: for
`P = (1, 0, 0)` that position is `(0.921721, 0, 0)`, flat in the rim plane
(`z = 0`), under both `CUTOFF` and `ADJ`.

A note on scope: the two methods coincide **only on the terminal fills**, not on the
apex junction. Even at this fully-surrounded valence-6 apex the cutoff fill builds a
different interior than the adjacency grid (the extra apex-region ring counted
above), exactly as it does at the open cube corner of §8.3.5 — do **not** expect
`CUTOFF` and `ADJ` to agree on a *junction* fill. What is universal, and what this
subsection pins, is narrower: **the terminal fill is method-independent** — both its
face structure (which is decided by the boundvert count and the profile *type*, never
by `vmesh_method`) and its vert placements. An implementation must gate the terminal
**fill builder** on "terminal (one beveled edge)", never on `vmesh_method`, must
decide fan-vs-whole by the boundvert-count rule alone, and must place the terminal
peak identically on both paths.

**Terminal peak vs. CUTOFF junction ring (a diagnostic for implementers).** Because
the terminal peak is method-independent, there is exactly one correct terminal peak
— `(0.921721, 0, 0)`, in the rim plane — and a `CUTOFF` code path that computes a
*different* terminal peak than its `ADJ` path is buggy. Keep that peak distinct from
the `CUTOFF` **junction** interior verts, which legitimately differ from `ADJ`: on
this apex the cutoff fill mints an apex-region ring at `r ≈ 0.39609`, `z ≈ 0.40761`
(six verts, one per sector) that the adjacency grid never builds. Those are
junction-fill verts lifted toward the apex; their non-zero `z` is expected and is
*not* a terminal peak. A prior un-ignore attempt of the `CUTOFF` arm diverged from
the oracle precisely in that cutoff junction ring (an under-placed `xy`-radius and
`z` height on those apex-region verts), **not** in the terminal peak — so do not
mistake a junction-fill divergence for a terminal-peak bug, and vice versa. The two
loci must not be conflated: the terminal peak is a through-chain profile sample
(§8.2.2.1) placed in the rim plane (`z = 0`), owning no cutoff height, cutoff scale
factor, or down-direction; the apex-region ring is the ordinary cutoff-interior fill
(§8.3.3), which is defined *only* for the junction. The exact placement of that
`r ≈ 0.39609`, `z ≈ 0.40761` ring — and the specific `1/sin θ` over-push that a
normalise-the-down-direction implementation produces (yielding the `xy ×0.9137`,
`z ×0.9273` under-placement seen in the diverging arm) — is derived vert-by-vert in
§8.3.3.1. An implementation must place the
terminal peak identically on both `CUTOFF` and `ADJ` (as the oracle does — the fan
builder never routes a terminal through the cutoff-interior slide), and build the
cutoff junction ring only for the junction, never for a terminal fill vert.

**Worked oracle (hexagonal bipyramid, all six top-apex spokes, `offset = 0.25`,
`segments = 2`).** Each rim vertex is a valence-4 terminal: its beveled edge `E` is
the spoke to the top apex `(0, 0, 1)`; its two `E`-adjacent legs are the two rim
edges; its one non-adjacent leg is the spoke to the *bottom* apex `(0, 0, −1)`.
Take the rim vertex `P = (1, 0, 0)` (its two rim neighbours are
`(0.5, ±0.866, 0)`). BMesh mints these four verts and deletes `P`. The positions
below are **oracle-measured** (BMesh oracle) and identical under `CUTOFF` and `ADJ`;
they are the values a loopmesh terminal close is A/B-pinned against on *both* vmesh
paths. They are given as the oracle emits them (`f32`). All four are **hand-derivable
from this section's own recipes** — including the peak, which is the §8.2.2.1 45°
cell sample of the *leg-meet* flanks projected through the `v_term`-snapped plane
(it reproduces `0.921721` to full `f32`; see the peak row). This is precisely the
terminal-fan sample the method-independent `ADJ` path already computes, so an
implementer derives it the same way the `ADJ` path does — **not** by hardcoding an
oracle constant, which would not generalise to other fixtures or offsets:

| fan vert | position | recipe |
|---|---|---|
| `start` (rim-neighbour-`+` flank) | `(0.866369, +0.231455, 0)` | §7.5.1 leg-meet **meet-point** slide of `≈0.2673` from `P` along the `+` rim leg — the §7.5.1 line–line offset meet of the unbeveled `+` rim leg at offset 0 against `E`'s offset line — which here is a genuine **crossing**, not a skew pair, so it is *not* the midpoint of any closest pair and the §7.5.1 first/second designation is moot (see the regime-3 note below and §7.5.1 "Skew resolution") — **not** a plane–plane intersection; *longer* than the plain `0.25` offset because `E` climbs out of the rim plane at the terminal. Lands on the rim-leg line at `z = 0` |
| `peak` (interior rung 1) | `(0.921721, 0, 0)` | the §8.2.2.1 45° cell sample of the **leg-meet** flanks (via the `+z` `v_term`-snapped plane, `mid = (0.933184, 0, 0.066816)`), projected to `z = 0` — reproduces `0.92172077` to full `f32`, identical to the terminal-fan sample the `ADJ` path computes; **derive it, do not hardcode**. Bulges `+x` past the flank chord (`x = 0.866369`) by `0.055352`, flat at `z = 0`; sits `0.078279` in from `P`. **Not** a fresh oracle constant: the earlier `≈0.9268` figure is the *same* §8.2.2.1 45° cell sample taken on the retracted plain-`0.25` flanks `(0.875, ±0.216506)` — it evaluates to `0.9267767`, off by `≈5.1e-3`; it is a fossil of the retracted flank error, not a property of any simplified recipe |
| `end` (rim-neighbour-`−` flank) | `(0.866369, −0.231455, 0)` | mirror of `start` on the `−` rim leg — **and the mirror is legitimate here only because this terminal is regime 3**; see the note below |
| `leg` (non-adjacent leg vert) | `(0.823223, 0, −0.176777)` | `P + 0.25 ·` unit(bottom-apex spoke); exact plain-offset slide, `z < 0` |

**Why `end` may be stated as a mirror of `start`, when §7.5.1's rule is
asymmetric.** §7.5.1's first-line rule makes a terminal's two strip verts land on
*different* lines in general — one on its leg, one on `E`'s offset line — and only
one of the two rim legs here can be `E`'s disk predecessor, so a blanket "mirror"
would be wrong at a regime-2 terminal. It is right at *this* terminal because this
terminal is **regime 3**: `E` (the spoke to the top apex, taken into `P`) and each
rim leg (taken out of `P`) enclose a direction angle of about `110.7°`, far past
`SMALL_ANG = 10°`, so the local normal is the sign-fixed edge-cross product, both
offset lines stay **coplanar**, and the pair genuinely *crosses*. When the lines
cross, the two closest-approach points coincide and the first/second designation is
invisible — which is exactly why both flanks land on their own rim legs at `z = 0`,
and why the mirror holds. Do not carry the mirror over to a shallow terminal.

(A note on the table's history, because these numbers have flip-flopped: an
intermediate revision "corrected" the flanks to `(0.875, ±0.216506, 0)` (a plain
`0.25` offset slide) and the peak to `(0.927807, 0, 0)`. That "correction" was
itself **wrong** — neither figure is what the oracle emits. The oracle uses the
longer §7.5.1 leg-meet slide (`≈0.2673`) for the flanks and places the peak at
`x = 0.921721`, exactly as an earlier revision had (`(0.8664, ±0.2315, 0)` /
`(0.9217, 0, 0)`) and as the oracle dump above confirms. The `leg` vert has been
correct throughout. These numbers — reproduced by this section's own §7.5.1
line–line leg-meet and §8.2.2.1 cell-sample recipes, and oracle-confirmed — are
what a loopmesh terminal close is A/B-pinned against.)

The fill is the two triangles `(start, peak, leg)` and `(peak, end, leg)` — i.e.
fanned from `leg`, diagonal `leg–peak`. It is fanned **because this terminal is
valence 4 and so has exactly three boundverts** (one of them the leg vert), per the
boundvert-count rule above, **and because the profile type is the superellipse** —
*not* because terminals are fanned in general, and *not* because the ring happens to
be a 4-gon. The same 4-gon ring arising at a valence-5 / `segments = 1` terminal is
emitted whole; and the same valence-4 ring under a *custom* profile whose leg vert
lands in the profile plane is also emitted whole (the un-fan exception above). Six rim terminals × (+3 net verts) is the
`+18`-vert budget the whole-solid bevel adds beyond the apex junction; a terminal
close that mints nothing (or only the single flank triangle) is short by exactly
this much.

**The surrounding re-stitch.** Three families of faces reconnect onto the fill's
ring verts, none of them new to this section — they are the ordinary strip/absorb
stitches of §7.4 / §8.3.0.1 applied at the fill's boundary (the ring is the same
whether or not it is fanned, so this re-stitch is common to both cases):

- **Up the beveled-edge strip.** The three through-chain rungs (`start`, `peak`,
  `end`) are the terminal ends of `E`'s three longitudinal profile chains, so the
  beveled-edge strip's far rung closes onto them, bridging to the apex-junction
  boundverts at `E`'s other end. (In the worked mesh, the two outer strip quads at
  `P`'s edge are `[apex-bv_a, end, peak, apex-bv_b]` and `[apex-bv_b, peak, start,
  apex-bv_c]`, where `apex-bv_a`, `apex-bv_b`, `apex-bv_c` are three **distinct**
  boundverts at `E`'s apex-junction end — the two quads share the middle boundvert
  `apex-bv_b` and the `peak` rung, so neither quad is degenerate.)
- **Across the non-adjacent leg.** The two faces that shared the consumed
  terminal vertex along the non-adjacent leg re-stitch onto the `leg` vert — the
  §7.4 "surviving faces absorb" close, here re-routing the two bottom-cone faces
  onto `leg` instead of the deleted rim vertex.
- **Along the two `E`-adjacent legs.** The faces flanking the two rim legs absorb
  the two flank verts (`start`, `end`) at their corner, exactly as the
  single-segment terminal grows one side (§7.4), widened here to the fill boundary.

**Generalisation.** Three axes generalise the worked case, and they do **not**
generalise the same way:

- **More `segments`, same valence 4.** The through-chain contributes `segments − 1`
  interior peaks between `start` and `end`, so the ring grows to
  `(segments + 1) + (n − 3)` verts. The **boundvert** count is still **3** (the ring's
  *size* grew, its boundvert count did not), so the ring is still **fanned from that
  leg vert**, now into `ring_size − 2 = segments` triangles (2 for the `segments = 2`
  case worked above; 1 — the bare triangle — at `segments = 1`).
- **Higher valence `n > 4`, any `segments`.** The ring gains `n − 3` leg verts (one
  per non-adjacent leg) and becomes `[start, interior…, end, leg_1, …, leg_(n−3)]`,
  with `leg_1` next to `end` and `leg_(n−3)` next to `start` (the numbering convention
  above). The boundvert count is now **≥ 4**, so the fan **switches off entirely**:
  the ring is emitted **whole**, as **one** `((segments + 1) + (n − 3))`-gon, with no
  diagonals. Do not carry the valence-4 fan across this boundary — extending
  "fanned from a leg vert" to `n > 4` is precisely the measured divergence this
  subsection exists to prevent: at valence 5 it turns the oracle's single quad into
  two triangles, and at valence 6 its single pentagon into three.
- **Custom profile, same valence 4.** The one axis on which the *face structure*
  moves with the profile: under `profile_type = CUSTOM`, a leg vert that lands in the
  profile plane un-fans the ring into a single n-gon (the exception above). The
  superellipse family never does this at any `profile` value; and the leg vert itself
  also slides `offset·√2` rather than the plain offset under a custom profile
  (§8.3.0.1), so both its *position* and the fill's *face structure* differ from the
  worked case.

The `+3`-net-per-terminal vertex figure is unaffected by any of this (it is a
*vertex* budget, and the fill's diagonals mint no verts): it remains the valence-4 /
`segments = 2` instance of `(segments + 1) + (n − 3) − 1`.

## 8.3.0.2.1 The flat/straight profile terminal — pinned by oracle

The default round profile (`profile = 0.5`) is the workhorse pinned above; the
flat straight-chord profile (`profile = 0.25`, the straight-chord / flat-chamfer
profile with exponent `r = 1` described in §8.6.2) drives the *same* terminal fan.
This subsection pins the flat terminal to oracle depth.

> **Read this subsection at its exact scope, which is narrow.** Every number below
> comes from **one** arm: superellipse profile type, `profile = 0.25`, valence-4
> terminals. That arm sits **exactly on the boundary** of the two profile-keyed
> branches this operator has, and falls on the *plain* side of both:
>
> - the leg-vert `√2` slide fires at superellipse `profile` **strictly below**
>   `0.25` (or for any custom profile) — so at `0.25` it does **not** fire, and the
>   leg vert here is the plain-offset one (§8.3.0.1);
> - the un-fan fires only for the **custom** profile type — so no superellipse run,
>   at any `profile` value, can reach it (§8.3.0.2).
>
> This arm therefore *measures* both plain behaviours correctly and **generalises to
> neither branch**. An earlier revision read these same numbers as proof that no `√2`
> leg slide and no profile-keyed un-fan exist anywhere in bevel; both of those
> retractions were wrong and are themselves withdrawn — see the two "what this does
> **not** show" notes below. What the arm genuinely establishes is that the profile
> **value**, swept within the `profile ≥ 0.25` superellipse band, moves vertex
> *positions* only and never the fill's face structure.

**Setup.** All numbers below are dumped from `bms_bevel` on
`Fixture::hexagonal_bipyramid` (top apex at `(0, 0, 1)`, rim vertex `P = (1, 0, 0)`
with rim neighbours `(0.5, ±0.866, 0)`, bottom apex at `(0, 0, −1)`), beveling all
six top-apex spokes at `offset = 0.25`, `segments = 2`, `vmesh_method = ADJ`, and
`profile = 0.25`. Each rim vertex is a **valence-4 terminal** exactly as in the
round worked example: beveled edge `E` is the top-apex spoke, its two `E`-adjacent
legs are the rim edges, and its one non-adjacent leg is the bottom-apex spoke.

**The flat terminal fan (`P = (1, 0, 0)`), oracle-measured.** The `f32` positions
BMesh emits, compared side-by-side with the round profile from the table above:

| fan vert | round (`0.5`) | flat (`0.25`) | how the flat value is derived |
|---|---|---|---|
| `start` (rim-`+` flank) | `(0.866369, +0.231455, 0)` | `(0.866369, +0.231455, 0)` | **identical** — the §7.5.1 leg-meet slide is a boundvert-geometry solve against the two arriving edges; it owns no profile term |
| `end` (rim-`−` flank) | `(0.866369, −0.231455, 0)` | `(0.866369, −0.231455, 0)` | **identical** — mirror of `start` |
| `leg` (non-adjacent leg vert) | `(0.823223, 0, −0.176777)` | `(0.823223, 0, −0.176777)` | **identical** — `P + 0.25 · unit(bottom-apex spoke)`; the **plain** offset, because `profile = 0.25` is *not* strictly below `0.25` and the type is superellipse — both `√2` gates (§8.3.0.1) miss by a hair |
| `peak` (interior rung 1) | `(0.921721, 0, 0)` | `(0.866369, 0, 0)` | the §8.6.2 straight-chord profile's interior sample at profile-param `1/2` is the **exact midpoint of the chord** `start–end`; `(½)(0.866369 + 0.866369, 0.231455 − 0.231455, 0) = (0.866369, 0, 0)` |

Read the table's own derivations:

- **The leg vert does not move between `profile = 0.25` and `profile = 0.5`.** It is
  byte-identical between round and flat (`(0.823223, 0, −0.176777)` on both). `P +
  0.25 · unit((0, 0, −1) − (1, 0, 0))`: `unit((0,0,−1) − (1,0,0)) = unit(−1, 0, −1) =
  (−0.707107, 0, −0.707107)`; `P + 0.25·(−0.707107, 0, −0.707107) = (0.823223, 0,
  −0.176777)`. That is the **plain `0.25` slide**, exactly as §8.3.0.1's
  `leg_slide_distance` predicts for the superellipse family at `profile ≥ 0.25`.

  **What this does *not* show — the `√2` slide is real.** It is *not* evidence that
  no profile-keyed leg slide exists. The gate is `profile < 0.25` **strictly**, and
  this arm sits precisely *on* `0.25`; run the same fixture at `profile = 0.2`, or at
  `profile_type = CUSTOM`, and the leg vert slides `offset·√2 ≈ 0.353553` instead.
  (Applying §8.3.0.1's rule to this fixture — a derivation from the rule, not an
  oracle dump — that puts the leg vert at
  `P + 0.353553 · (−0.707107, 0, −0.707107) = (0.75, 0, −0.25)`. Mind which number you
  pin: the displacement **along the leg** is the difference of the two slide distances,
  `offset·(√2 − 1) = 0.25 · 0.414214 = 0.103553` ≈ **`0.1036`** further along the spoke
  than the `profile ≥ 0.25` position above; that resolves to **`0.0732`** in *each* of
  `x` and `z` separately, since the spoke direction is `(−0.707107, 0, −0.707107)`
  — `0.823223 → 0.75` and `−0.176777 → −0.25`. The per-axis `0.0732` is not the
  along-leg distance.) The
  earlier "no such profile-keyed leg slide exists — category error" retraction was
  itself the error, and is withdrawn. Note that the terminal now hosts **two**
  distinct `√2`s and they must not be conflated: this profile-keyed **leg** slide
  (keyed on profile type / `profile < 0.25`), and the §7.5.1 offset-meet factor
  `offset/sin(θ/2)` that places the two `E`-flanking **boundverts** (keyed on the
  **dihedral angle**, `offset·√2` at a right dihedral, never on the profile). The
  straight-chord *spacing* the flat profile uses is a third thing again, and is
  **linear**: interior sample `k` of a `segments`-chain sits at param `k/segments`,
  the plain chord subdivision.
- **The flat profile still fans into two triangles.** The oracle emits the same two
  terminal faces as the round profile — `(start, peak, leg)` and `(peak, end, leg)`,
  fanned from `leg` on the diagonal `leg–peak` — and keeps `peak` as a **distinct
  vertex**. This holds *even though* the flat `peak = (0.866369, 0, 0)` is
  **collinear with** `start` and `end` (all three share `x = 0.866369`, `z = 0`,
  differing only in `y`): the flat peak sits exactly on the segment `start–end`.
  Geometrically the 4-gon `[start, peak, end, leg]` is a triangle `[start, end, leg]`
  with `peak` subdividing the `start–end` edge — but BMesh does **not** collapse it.
  `peak` is a **through-chain rung**: it is the far end of `E`'s middle longitudinal
  profile chain, and the two beveled-edge strip quads at `P` (`[apex-bv, start,
  peak]`/`[apex-bv, peak, end]`-family, §8.3.0.2 re-stitch) bind to it. Dropping
  `peak` would orphan those strip faces. So **the profile *value* is structurally
  inert**: within the superellipse family only the `peak`'s *position* moves (bulged
  out to `x = 0.921721` for the arc, retracted to the chord midpoint `x = 0.866369`
  for the flat chord), and the face set is untouched.

  **What this does *not* show — the profile-keyed un-fan is real.** It is *not*
  evidence that the fill's face structure is profile-invariant in general. The un-fan
  is keyed on the profile **type**, not its value: it fires only under
  `profile_type = CUSTOM`, which this superellipse arm cannot reach at *any* `profile`
  value. Run the same valence-4 terminal with a custom profile whose leg vert lands in
  the profile plane and BMesh emits the ring **whole** — one 4-gon, no `leg–peak`
  diagonal (§8.3.0.2, "the custom-profile un-fan"). The earlier blanket "the un-fan
  claim is refuted" retraction is withdrawn: what this arm refutes is only the
  *value*-keyed version of the claim.

  **Read the fan result at its true scope.** It also does **not** say terminals are
  always fanned. This fixture's terminals are **valence 4** — three boundverts, one
  leg vert — so they fall in the fan case of §8.3.0.2's boundvert-count rule under
  both profiles. Change the valence and the fill un-fans regardless of profile: a
  valence-≥5 terminal has ≥ 4 boundverts and its ring is emitted whole, at every
  profile type, every profile value and every `segments`. So there are **two** genuine
  un-fan routes in this operator — the boundvert count (≥ 4 boundverts), and the
  custom-profile coplanarity exception at exactly 3 boundverts — and neither is keyed
  on the profile *value*.

**Method-independence carries to the flat terminal (item 4).** Just as for the
round profile, the flat terminal fan is **identical under `CUTOFF` and `ADJ`** —
`start`, `end`, `leg`, and `peak` land at the same four positions on both paths
(oracle-confirmed: the `FLAT-CUTOFF` dump reproduces `(0.866369, ±0.231455, 0)`,
`(0.823223, 0, −0.176777)`, `(0.866369, 0, 0)` for the `+x` terminal). The
terminal builder gates on "one beveled edge arrives", never on `vmesh_method`, for
every profile. What `CUTOFF` vs `ADJ` *do* change at the flat profile is the
**apex junction** fill (the next paragraph), exactly as they do at the round
profile — the junction, never the terminal.

**Where the flat-profile whole-solid A/B actually diverges — the ADJ junction
centre, NOT the terminal.** This is the load-bearing correction for anyone trying
to un-ignore the flat-profile apex test. Running the whole-solid flat bevel, the
oracle emits **38 V / 42 F** and a stubbed loopmesh emits **37 V / 36 F** — one
fewer vert and **six** fewer faces. Diffing the two canonical vertex sets, the
single genuinely-missing vertex is **`(0, 0, 0.465478)`** — the **valence-6 apex
junction's ADJ vertex-mesh centre vert**, together with the six vmesh quads that
fan around it. It is **not** a terminal-fan vert: every terminal `start`/`peak`/
`end`/`leg` matches between the two backends (the terminal is already correct). The
divergence is entirely in the §8.5 adjacency-grid fill of the fully-surrounded
apex, under the flat profile:

- **Round apex centre** (passes today): `(0, 0, 0.703618)` (post-relaxation
  fullness bulge, see §8.5.5.5) — bulged *up* off the boundvert ring plane
  (`z = 0.465478`) by `0.238140`.
- **Flat apex centre** (the gap): `(0, 0, 0.465478)` — the round centre with the
  bulge removed, pinned flat **in the boundvert ring plane** (same `z` as the six
  apex boundverts `(0, ±0.462910, 0.465478)` etc.). By the apex's 6-fold symmetry
  its `xy` is the ring centroid `(0, 0)`.

The full flat apex cap is a planar hexagonal ADJ grid at `z = 0.465478`:

- 6 **outer boundverts** (the [P] ring), radius `0.462910`, already placed by the
  edge strips;
- 6 **sector-midpoint verts** (the [S] interior samples), each the **flat
  chord-midpoint of an adjacent boundvert pair** — e.g. midpoint of `(0, 0.462910,
  0.465478)` and `(−0.400892, 0.231455, 0.465478)` is `(−0.200446, 0.347183,
  0.465478)`, matching the oracle rung; radius `0.400892`;
- 1 **centre vert** `(0, 0, 0.465478)`;
- 6 **vmesh quads**, one per outer boundvert `B`: `[B, midpoint_(left of B),
  centre, midpoint_(right of B)]`, wound so each shares its rung edges with the
  neighbouring quad and the arriving strips.

A stub that skips this centre (treating the flat cap as "already planar, no
interior needed") leaves an **open hexagonal hole** bounded by the six
sector-midpoints — the `−1 V / −6 F` deficit above. **This is a §8.5 adjacency-grid
concern** (the flat-profile handling of the fullness-seeded centre point of
§8.5.5.5(b) — the centre is retained and pinned to the ring plane, not suppressed),
**not** a terminal-fan concern. An implementer un-ignoring the flat-profile apex
test must build the flat ADJ centre + cap; the terminal fan needs no change beyond
what the round profile already exercises. See §8.5.5.5 for the adjacency-grid
centre placement this flat case specialises.

## 8.3.0.2.2 The boundary (open-fan) terminal — same ring, same fill, no special case

§8.3.0.2 pinned the terminal fill on a terminal whose fan is **closed** (the vertex
is surrounded by faces). This subsection states the **boundary** terminal — a
terminal vertex sitting on the mesh boundary, so that its disk is an **open fan**
(§6.2): the faces around it form one chain, and going the whole way round the disk
order takes exactly one step across a **gap** with no face in it.

The rule is a non-event, and that is the point — it is stated here because it was
previously only *inferable*, and an inference the reader could plausibly have made
the other way:

> **The boundary terminal is built by the very same terminal builder, with the very
> same numbers.** Its boundvert count is `n − 1` for the same face-bearing valence
> `n` of §7.2.1; its ring is `[start, interior_1 … interior_(segments−1), end,
> leg_1 … leg_(n−3)]` in the same order; and its fill is chosen by the same
> discriminant — **2 boundverts ⇒ no fill, 3 ⇒ fan from the leg vert, ≥ 4 ⇒ emit the
> ring whole**, with the same custom-profile un-fan exception at 3. There is **no**
> "don't fill an open fan" clause, no reduced ring, and no reduced boundvert count.

Three things follow, all of which an implementation must get right and none of which
are new machinery:

1. **The gap contributes no boundvert.** A boundvert is minted per *spoke* (or per
   *sector*, at a junction) — never per gap. The open fan's gap is the absence of a
   face between the fan's two end legs; both of those end legs are ordinary faced
   legs and are counted in `n` as usual. So a valence-4 boundary terminal has
   **three** boundverts and is **fanned into `segments` triangles**, exactly as an
   interior valence-4 terminal is; a valence-3 boundary terminal has **two** and gets
   **no fill**.
2. **The beveled edge `E` is never gap-adjacent.** `E` is manifold (§2.1) — two
   faces — so it has a face on *both* of its disk sides, and therefore cannot be an
   end of the face chain. The gap always falls strictly between two **legs**. At
   valence 3 those two legs are `E`'s own two flanking legs (the gap sits "behind"
   `E`); at higher valence it can fall anywhere among the legs. Either way `start`
   and `end` are placed by the ordinary §7.5.1 leg-meet against faced legs.
3. **One ring edge spans the gap, and it lands radial-1.** Whichever consecutive
   pair of ring boundverts straddles the gap, the ring edge joining them has the
   fill face on one side and *nothing* on the other — it becomes a new **mesh
   boundary edge** of the result. That is correct and expected: the fill is closing
   a corner that was itself on the boundary, so the boundary has to continue through
   it. (It is a useful post-condition to assert in-crate: at a boundary terminal with
   a fill, exactly one ring edge of the fill is radial-1.) At a valence-3
   boundary terminal there is no fill, and the sole ring edge `start–end` — the
   beveled strip's far rung — is the radial-1 one instead, carried by the strip.

[![The gap between leg_c and leg_a leaves the leg–start edge of the fill triangle exposed. The strip shares start–end and rebuilt f3 shares end–leg.](../../assets/illustrations/bevel-terminal-gap-light.webp)](../../assets/illustrations/bevel-terminal-gap-light.webp)

*This local schematic mirrors the text diagram to show the outside
view. The heavy line marks `E` before the cut and `leg–start` afterward,
the only boundary edge of the fill. Each inset dot starts an arrow
along one side of the triangle. Follow the fill from `start` to `end`
to `leg` and back to `start`. The strip and `f3` run the other way
along their shared sides with the fill.*

<details markdown>
<summary>Text diagram</summary>

```text
   BOUNDARY TERMINAL, valence 4 (open fan: three faces, one gap), segments = 1.
   Plan view, looking down on the surface at the terminal vertex `v`.
   ───────────────────────────────────────────────────────────────────────────

                        leg_a
                          |
            ( G A P )     |        f1
                          |
             leg_c -------v==================  E   (beveled, manifold)
                          |
              f3          |        f2
                          |
                        leg_b

   disk order (cyclic):   leg_a → E → leg_b → leg_c → (back to leg_a)
   faces:                 f1 = (leg_a, E)   f2 = (E, leg_b)   f3 = (leg_b, leg_c)
   the GAP is the single step  leg_c → leg_a.  Those two legs are disk-CONSECUTIVE
   — that is what a gap IS: a step of the disk cycle with no face across it. `E`
   is NOT gap-adjacent: being manifold, it has f1 on one side and f2 on the other.

   Face-bearing valence n = 4 (E + three legs; §7.2.1) ⇒ boundverts n − 1 = 3 and
   leg verts n − 3 = 1. `start` and `end` are E's two flanking strip verts, landing
   on legs `leg_a` and `leg_b` respectively (§7.5.1's leg meet); the single leg vert
   lands on `leg_c`, the only non-flanking leg. Three boundverts ⇒ FAN ⇒ exactly one
   triangle at segments = 1 — the same discriminant as a closed valence-4 terminal.

   AFTER: the ring, and what each of its three edges crosses
   ────────────────────────────────────────────────────────────────────────────
     ring cycle:   start ──▶ end ──▶ leg ──▶ (back to start)

       ring edge        crosses            on its two sides         radial
       ───────────      ────────────────   ──────────────────────   ──────
       start – end      E's two sectors    fill | E's strip quad      2
                        (the strip's far
                        rung, past E)
       end   – leg      f3                 fill | rebuilt f3          2
       leg   – start    the GAP            fill | *nothing*           1   ◀── the
                                                                          new mesh
                                                                          boundary
   Exactly one ring edge is radial-1, and it is the one spanning the gap — because
   the gap is one step of the disk cycle, and one step of the cycle is straddled by
   exactly one consecutive pair of boundverts.
```

</details>

**Why an implementation is tempted to get this wrong.** An admission gate phrased as
"the corner walk must close" (a walk that returns to its starting face) *fails* on an
open fan, and the easy remedy — decline the corner — is not what the reference does.
The corner walk is the right tool for recovering the *rotational* disk order, and on
an open fan it simply runs from one end of the face chain to the other; the disk order
is that arc, with the cyclic `next` of the last leg being the first. Build the ring
from the arc, fill by the boundvert count, and let the gap-spanning ring edge be
radial-1.
