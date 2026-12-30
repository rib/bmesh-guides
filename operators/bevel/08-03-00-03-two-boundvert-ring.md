# 8.3.0.3 The two-boundvert ring (`n == 2` — at a junction, typically but not synonymously `s == 2`) at `segments ≥ 2` — the welded chain, and **no fill under either method**

§8.3.0.1 established the rule for terminals: *what fill a corner gets is decided
by how many boundverts its ring ends up with*, and a two-boundvert ring gets
none. That rule is not a terminal special case — it is **the** rule, and it
applies verbatim to a **junction** whose ring has two boundverts. This subsection
pins that case, because it is the one corner in the whole multi-segment machine
where **both** `vmesh_method`s do the same thing: **nothing**.

**The dispatch, stated once and for all.** After [P] has placed the ring
(§7.6.1 / §7.6.2), the corner's fill kind is chosen by the ring's boundvert
count `n` — *not* by the number of beveled edges `s`, and *not* by
`vmesh_method`:

```text
   n == 2                     -> NO fill face. The two boundary arcs are WELDED
                                 into a single chain (this subsection). Applies to
                                 CUTOFF and ADJ alike, at every `segments`.
   n >= 3, segments == 1      -> the single flat patch n-gon (§7.6.3)
   n >= 3, segments >= 2      -> the vmesh fill: CUTOFF (§8.3.1–§8.3.4)
                                 or ADJ (§8.5), per `vmesh_method`
```

A **terminal** (`s == 1`) reaches `n == 2` when its disk is valence-3 (§8.3.0.1).
A **junction** reaches `n == 2` exactly when `s == 2` — two beveled edges arrive,
so disk-splitting yields two sectors, so [P] places two boundverts — *regardless
of the vertex's valence*: the unbeveled legs in each sector are absorbed into that
sector's single boundvert (§7.6.1 / §7.6.5) and never add a ring corner. A
valence-3 vertex with two beveled edges, a valence-4 vertex with two beveled
edges adjacent in the disk, and a valence-4 vertex with two beveled edges
*opposite* in the disk (the "cross", see the attribute note at the end) all give
`n == 2` and all take this path.

> **One thing in this subsection is *not* confined to `segments ≥ 2`.** The
> geometry below (the interior chain verts, the weld-plane override, the merge
> rule) is vacuous at `segments = 1`, where the "chain" is a single chamfer edge
> and there are no interior verts to place. The closing **attribute note**, on the
> other hand, governs the single-segment weld exactly as it governs the
> multi-segment one — see its own scope box.

> **Custom-profile orientation at a weld (`profile_type = CUSTOM`, asymmetric
> curve).** The weld does **not** introduce a handedness decision of its own. A
> `s == 2` weld *is* a valence-2 cross-vertex continuation of the consistent-
> orientation walk (§8.6.3.1(6) A.1), so its two welded arcs are in the **same**
> run and are consistently oriented by the walk's parity (A.3): the two halves of
> the welded chain present the *same* physical flank as their shape-start, with no
> mirror at the join. Each half's `reverse` bit is just its owner boundvert's, read
> straight from the walk; the weld concatenates the two arcs unchanged (A.5). A
> symmetric (superellipse) profile is mirror-invariant and needs none of this.

> **The single exception is a miter.** The dispatch keys on the *ring count*,
> and an **inner miter** (`miter_inner != SHARP`, §8.9) inserts extra boundverts
> into a sector's ring. A two-beveled-edge junction with a firing inner miter can
> therefore end up with `n == 3` or `n == 4` and *does* get a real vmesh fill. The
> outer miter cannot do this here: outer mitering is only considered when `s >= 3`
> (§8.9), so it never lifts a two-sector ring above `n == 2`. With the default
> sharp miters, `s == 2` always means `n == 2`. And the exception cannot arise at
> all under `CUTOFF`: that fill method **forces both miter modes to `SHARP`** up
> front (§8.9.5), so under `CUTOFF` the implication `s == 2 ⇒ n == 2 ⇒` this
> subsection is **exact, with no exception**. The inner-miter escape hatch exists
> only under `ADJ`.

**Why the two-boundvert ring is degenerate.** Each boundvert `B_k` owns the
profile chain of the beveled edge that *closes* its sector — the chain is that
edge's cross-section, and it runs from `B_k` to `B_(k+1)` (§8.2.2). At a general
junction the `s` chains form a closed necklace `B_0 → B_1 → … → B_(s-1) → B_0`
bounding a genuine `s`-sided region, and the fill spans that region. At `s == 2`
there are only two boundverts, so **both** chains span the *same* boundvert pair,
in opposite directions:

```
   s = 3 (a real ring — the fill spans the enclosed region)

                   B_0
                  /   \
        chain(E_2)     chain(E_0)      chain(E_k) runs B_k → B_(k+1)
                /       \              (the chain OWNED by B_k, §8.2.2)
             B_2 ------- B_1           <- region to fill (CUTOFF or ADJ)
                chain(E_1)


   s = 2 (no region — the two chains are the SAME curve, twice)

        chain(E_a):  B_0 → w_1 → … → w_(seg-1) → B_1
        chain(E_b):  B_1 → w'_(seg-1) → … → w'_1 → B_0

        B_0 =====================================> B_1
             (the two chains lie on top of one another)
```

There is no enclosed region: a "ring" of two arcs sharing both endpoints bounds a
2-gon of zero area. So there is nothing to fill, and BMesh fills nothing.

**The weld: one chain, not two.** The degenerate 2-gon is not left as a slit
either. The two chains are **identified vertex-for-vertex, in reverse**:

```text
   chain(E_b)[t]  IS  chain(E_a)[segments − t]        for t = 0 … segments
```

— endpoints included, which they already were (`B_1` and `B_0`). So the junction
mints exactly **`segments − 1` interior verts, not `2 · (segments − 1)`**, and the
single welded chain

```text
   C = [ B_0, w_1, w_2, …, w_(segments−1), B_1 ]
```

is the **shared terminal rung of both arriving strips**. `E_a`'s strip (§8.3.0)
walks `C` from `B_0` to `B_1`; `E_b`'s strip walks the same verts from `B_1` back
to `B_0`. Every chain edge `w_t–w_(t+1)` therefore ends up on exactly two faces —
one quad from each strip — which is the manifold condition (radial count 2, §5.1).
The corner is **closed**, with no fill face and no boundary.

```
   the welded junction, segments = 2 (chain drawn horizontally, both strips
   terminating on it from OPPOSITE sides, each spanning the WHOLE chain)

                       ↑ E_a's strip continues to E_a's far end ↑
                       |             |             |
             · · · · · a_0 · · · · · a_1 · · · · · a_2 · · · ·  E_a's other-end rung
                       |    Qa_1     |    Qa_2     |
  sector-0 originals   |             |             |   sector-1 originals
     (v corner) -------B_0 ========= w_1 ========= B_1------- (v corner)
                       |    Qb_2     |    Qb_1     |
             · · · · · b_2 · · · · · b_1 · · · · · b_0 · · · ·  E_b's other-end rung
                       |             |             |
                       ↓ E_b's strip continues to E_b's far end ↓

   ===== is the ONE welded chain C = [B_0, w_1, B_1], shared by both strips.
   E_a walks it B_0 → B_1 (quads Qa_1, Qa_2); E_b walks the same verts
   B_1 → B_0 (quads Qb_1, Qb_2) — so each strip terminates on BOTH chain
   edges, two quads each, and the two strips lie on opposite sides of C.
   The ------- stubs are the re-stitched original faces arriving from each
   sector; they meet the chain AT ITS ENDPOINTS B_0 / B_1 only (see below).
   The · · · rungs are each strip's OTHER-end chain: a strip has exactly two
   rungs, one per endpoint of its edge — nothing is subdivided along the edge.
   Columns are load-bearing: a_0 / B_0 / b_2 share a column (and likewise
   a_1 / w_1 / b_1, a_2 / B_1 / b_0), because the | bars are the longitudinal
   rung edges joining them.

   Counts to check an implementation against:
     - chain edge B_0–w_1 : faces {Qa_1, Qb_2}  -> radial 2  (one quad per strip)
     - chain edge w_1–B_1 : faces {Qa_2, Qb_1}  -> radial 2  (one quad per strip)
     - w_1: 4 faces (Qa_1, Qa_2, Qb_1, Qb_2); 4 edges — the two chain edges
       plus one longitudinal rung edge into each strip (w_1–a_1, w_1–b_1).
     - the re-stitched original faces touch the chain ONLY at its endpoints
       B_0 / B_1 — no original face gains an interior chain vert.
```

**Which faces adopt what.** Nothing else absorbs the welded chain at a junction.
Each sector's original faces re-stitch their `v` corner to that sector's **single
boundvert** (`B_0` or `B_1`) exactly as at single segment (§7.6.1) — a 1-for-1
corner substitution, no chain insertion. The interior chain verts `w_t` are
therefore incident **only** to strip faces. (This is the opposite of the
*terminal* two-boundvert case, §8.3.0.1, where the surviving unbeveled face
*does* absorb the whole through-chain along its boundary, because there is only
one strip to take it.)

**Placing the welded chain — the weld-plane override.** The two edges' chains
must be identified, so they must be *sampled to the same points*. They are not,
by default: `E_a`'s cross-section is sampled in `E_a`'s own mid-plane and
projected along `E_a`, while `E_b`'s is sampled in `E_b`'s mid-plane and projected
along `E_b` (§8.2.2.1) — two different planes, two different points. The weld
resolves this with a **profile-plane override**, the exact analogue of the
terminal-far-end snap (§8.2.2.1):

```text
   weld_plane_normal = normalize( (v − B_0) × (v − B_1) )
```

i.e. **the normal** of both profiles' planes is replaced by the normal of the
single plane through the original vertex `v` and the two boundverts.

**When it runs — derive → override → mark, at the weld site.** The override is not a
pre-pass followed by a derivation. At the point the weld pair is identified during the
vmesh build, the site **first derives both welded profiles' frames from scratch,
back-to-back** (§8.2.2.1, rescue included), *then* installs the weld normal, *then*
marks both profiles as carrying custom parameters. The later blanket profile recompute
(§8.2.2.1, "The recompute…") is the catch-all for everything **un**marked and skips
these two. Deriving first is not optional: every gate below reads a field that only
exists once the frame has been derived, so an implementation that overrides before
deriving finds `projection_dir_k` still zero, trips its own all-or-nothing gate, and
silently does nothing.

Write `k ∈ {0, 1}` for the two profiles and `projection_dir_k` for profile `k`'s
projection direction, in the tri-state the just-run derivation left it in (§8.2.2.1 —
its edge direction by default, the **rescued plane's normal** if the degenerate-`mid`
rescue fired for it, **zero** if it collapsed to a chord). That the rescue runs *here*,
at the weld site, is what makes the tri-state meaningful at the moment it is tested.
Then

```text
   n_k = normalize( (v − B_k) × projection_dir_k )      // profile k's existing projection plane
```

Four things about the override's scope are easy to get wrong, and each one moves
`w_t`:

- **Only the normal is replaced.** Each profile keeps its **own plane anchor** —
  its own chain `start` (`B_0` for one profile, `B_1` for the other) — and its
  **own `projection_dir_k`**. The override never touches the anchor or the projection
  direction.
- **"No projection direction" is an all-or-nothing gate on the whole weld, not a
  per-profile skip.** A profile that collapsed to a straight chord has no projection
  direction at all (§8.2.2.1's tier-3 collapse zeroes it). If **either** profile is
  in that state — `projection_dir_0 == 0` **or** `projection_dir_1 == 0` — the override is
  **abandoned entirely**: *neither* profile is re-planed, and the merge rule below
  then does real work. Re-planing only the surviving profile in this mixed case is a
  bug — it lands a different `w_t`.
- **Two further abandonment arms, and they are not symmetric.** The override is
  *also* abandoned outright when the **weld plane itself degenerates** (`v`, `B_0`,
  `B_1` collinear, so `(v − B_0) × (v − B_1)` vanishes and there is no
  `weld_plane_normal` to install), **and** when **both** `n_0` and `n_1` degenerate
  (each `(v − B_k) × projection_dir_k` vanishing — profile `k` projects straight along
  `v − B_k`). But with **exactly one** of `n_0`/`n_1` degenerate the override
  **proceeds**, and the profile with the degenerate `n_k` **is re-planed** — a zero
  `n_k` cannot be (anti)parallel to anything, so it fails the coplanarity skip below
  and takes the new normal. The gate is: `weld_plane_normal` well-formed **and**
  (`n_0` well-formed **or** `n_1` well-formed).

  What these two arms abandon is the **re-planing, not the mark**: both profiles are
  still marked as carrying **custom parameters** (only the zero-`projection_dir` arm
  above returns before
  marking). The frames they keep are therefore not stale leftovers — they are the
  frames the site *just* derived, one beat earlier, and the blanket recompute leaves
  them alone.
- **"Already coplanar" *is* a per-profile skip.** A profile whose existing
  projection plane already *is* the weld plane keeps its own normal; the other
  profile is still re-planed. Stated as a formula rather than as "plane vs normal":

  ```text
     skip profile k  iff  | dot( weld_plane_normal, n_k ) |  ≈  1
  ```

  (each side a unit normal, so this is the (anti)parallel test on the two **normals**
  — a plane is never "parallel to a normal".) One-re-planed/one-not is a legitimate
  outcome *of this test*, unlike the gates above.

The override is also **sticky**, on exactly the same terms as the terminal snap
(§8.2.2.1, precondition 3): **both** profiles are marked as carrying custom
parameters whenever the override is *attempted* — i.e. whenever it gets past the
zero-`projection_dir` gate — whether or not either normal actually changed, and including
a profile the coplanarity test just skipped. The blanket profile recompute
(§8.2.2.1, "The recompute, and why any override needs a mark") re-derives every
*unmarked* profile's frame from scratch, so without the mark it would overwrite the
weld plane and the two chains would stop coinciding — the weld would silently fall
back on the merge rule below to paper over the difference.

The payoff is that when the two profiles are *of the same kind* the two samples then
**coincide** — the override is what makes the weld well-defined rather than an
averaging fudge, and the cube-corner check below is that case. It is not the only
case: when the two profiles are of **different** kinds — one rescued curve, one
zero-axis chord, as in the asymmetric weld worked below — no re-planing can make them
agree, and the merge below is then doing real work rather than merely confirming an
agreement. ("Zero-axis chord", not "degenerate chord": the chord comes from a frame
the builder declined to build, not from a collapse, and the next blockquote turns on
that distinction.) Either way BMesh merges them:

> **The merge rule.** For each interior index `t = 1 … segments−1`, take `p_a` =
> `E_a`'s profile sample at index `t` and `p_b` = `E_b`'s profile sample at index
> `segments − t` (both post-override). Then **`w_t` is the midpoint of `p_a` and
> `p_b`** — *except* that when **neither** profile's `profile_type` is `CUSTOM` and
> **exactly one** of the two carries §8.2.2.1's **tier-3 linear flag**, `w_t` is the
> **unflagged** one's sample instead. A profile whose `profile_type` is `CUSTOM`
> (§8.6.3.1) always takes the midpoint, flagged or not.
>
> **`profile_type == CUSTOM` is the cross-section *kind*, not the stickiness mark.**
> Two different bits share the word "custom" in this subsection and confusing them
> inverts the rule. `profile_type` is a bevel **parameter** (§1.2) selecting the
> superellipse family or a user curve. The stickiness mark — "carries custom
> parameters" — is a per-boundvert bit the *overrides* set (§8.2.2.1, precondition 3),
> and **every** profile at a weld gets it, by construction, the moment the override is
> attempted. Read the exception's predicate as the stickiness mark and it can never
> fire at a weld at all, which is the opposite of what this subsection establishes.
>
> **The predicate is the flag, not the shape of the emitted points.** "Has
> degenerated to a straight chord" is a fair *description* of a tier-3 profile but
> is the wrong *test*, and the difference is observable. A profile can emit a
> perfectly straight chain without being flagged linear — one such case, and the one
> that arises here, is the zero-cell-axis case of [§8.2.2.1](08-02-02-01-profile-cell.md#zero-cell-axis), where
> the rescue never runs, the cross-section exponent is untouched, and the
> straightness comes from the frame builder declining rather than from a collapse.
> (It is not the only one: §8.3.4.1 documents a planar junction whose profile plane
> runs parallel to the pipe direction, so an uncollapsed curve *projects* to a line.
> The moral is the same either way.) Test the flag an actual tier-3 collapse sets;
> do not re-derive the condition from the samples.

**Where a zero-axis profile lands in all of this.** A weld whose chain crosses a
beveled edge that continues straight through `v` into an unbeveled leg puts one of
the two profiles into exactly that state ([§8.2.2.1](08-02-02-01-profile-cell.md#zero-cell-axis)). Both of this
subsection's tests take the **permissive** branch on it, and neither is a special
case — they simply read the fields the zero-axis profile actually carries:

- **The all-or-nothing `projection_dir` gate passes — on the zero-axis profile's own
  account.** A zero-axis profile keeps its `projection_dir` — the edge direction —
  because only tier 3 zeroes that field and tier 3 was never reached. So *this*
  profile never trips the gate: the override is attempted as far as it is concerned,
  both profiles are re-planed (subject only to the per-profile coplanarity skip) and
  both are marked as carrying custom parameters. **Scope that to the zero-axis profile
  itself.** The gate is all-or-nothing over the *pair*, so the partner still has a
  vote, and there is one pairing in which the partner casts it the other way — a
  collapsed partner has no projection direction and abandons the re-planing for both.
  That pairing is the merge exception's, and the closing paragraph of this subsection
  is where it is worked out; the claim here is only that nothing on the zero-axis
  side abandons anything.
- **The `n_0`/`n_1` gate is where this configuration bites, and it lands on the
  asymmetric arm.** The `n_k` above is `normalise((v − B_k) × projection_dir_k)`, and
  a zero-axis profile is the one setting in which that cross product can vanish
  *exactly* rather than by coincidence: the boundvert this configuration puts **on
  `E`'s line** — call it `B_on` — satisfies `v − B_on ∥ edge_dir`, and `edge_dir`
  is precisely what the zero-axis profile still carries as its `projection_dir`. So
  the profile *of that edge*, if it is the one anchored at `B_on`, has `n_k = 0`
  identically. (Whether it is depends on which end of the ring its chain starts at,
  §7.6.1's index origin; the choice is not observable here, because both candidate
  anchors lie in the *same* weld plane.) When it is, this is exactly the
  **exactly-one-degenerate** arm flagged above: the gate is
  `weld_plane_normal` well-formed **and** (`n_0` **or** `n_1` well-formed), the
  partner profile supplies the well-formed one, so the override **proceeds** — and
  the degenerate profile **is** re-planed, because a zero `n_k` cannot be
  (anti)parallel to anything and therefore fails the coplanarity skip. An
  implementation that abandons on *either* `n_k` degenerating gets a different `w_t`
  here, and this is the one configuration where that arm is reached by construction
  rather than by luck.
- **The merge takes the plain midpoint.** The zero-axis profile is unflagged — the
  rescue that sets the flag was never entered. The *other* profile's flag is a
  separate question with its own answer, worked out under "When the exception can
  actually fire" below; the short version is that it is unflagged whenever the ring's
  apex angle `B_0`–`v`–`B_1` is clear of the `2°` band, which is the ordinary case and
  the one the worked check below measures. Neither flagged means the exception's
  "exactly one" does not hold and the general rule applies: half the zero-axis
  profile's straight chord, half the other profile's curve. Reading the emitted points
  instead of the flag would wrongly fire the exception here and hand back the curved
  sample alone — which is *not* what the reference produces, by a wide margin (see the
  worked check below).

Note also that the override's re-planing is a **no-op on a rescued profile at a
weld**, always — but for a different reason than the one an implementor first
reaches for. A tier-1 rescue re-planes the profile onto the plane through `start`,
`v` and `end`, and at a two-boundvert ring `{start, end} = {B_0, B_1}`, so that plane
*is* the weld plane and the override installs a normal the profile **already
carries**. What does *not* happen is the coplanarity skip: on a rescued profile
`projection_dir_k` **is** that plane's normal (the rescue re-points it there), and
`v − B_k` lies *in* the plane, so `n_k = normalise((v − B_k) × projection_dir_k)` is
perpendicular to the plane's normal and `|dot(weld_plane_normal, n_k)|` is `0`, not
`≈ 1`. The skip does not fire, the profile *is* re-planed, and the re-planing changes
nothing. The conclusion survives; the mechanism is "same normal installed twice", not
"skipped". The override is load-bearing at a weld only for profiles that kept their
default `start–mid–end` mid-plane — which is the cube-corner case worked below.

**When the exception can actually fire — and why, at an `s == 2` weld, firing it
changes nothing.** It is
*not* true that `s == 2` is where profiles collapse to chords: the degenerate-`mid`
rescue is **not** gated on `s >= 3`. Re-reading §8.2.2.1: on **near**-collinear
`start`/`mid`/`end` — the `2°` band, not exact collinearity — the bulge point is
**first** re-derived from the **original vertex `v`** (tier 1, unconditional, every
beveled-edge sector at every `s` and every `segments`), and only the *second* tier —
the meet of the neighbouring beveled edges' offset lines — carries the `s >= 3` gate.
So what a two-sector junction loses is **the offset-line tier, not the rescue**: a
near-collinear profile here falls back to the vertex-derived `mid` and stays
**curved**. It collapses to a chord only when even *that* triangle is degenerate —
and under the `2°` rule that means **near** degenerate, not exactly degenerate: tier 3
fires whenever the apex angle `start–v–end` comes within `2°` of `0°` or of `180°`, so
`v` merely lying *close to* the `start–end` line is enough. Do not implement this
residual check as "`v` exactly on the line".

But now look at *which* points that residual test reads. Both welded profiles share
the same endpoint pair `{B_0, B_1}`, and tier 1 hands both of them the same bulge
point `v`, so tier 3's re-check — "are `B_0`, `v`, `B_1` near-collinear?" — is
**literally the same question for both**. That much is exact, and it is the whole of
the all-or-nothing claim. What it does *not* establish is that both profiles reach
the re-check, and the entry test is where they can part company:

- If `v` is near the `B_0`–`B_1` line, then every beveled edge at `v` passes near
  that line and so does every profile's closest-approach `mid`. **Being near the line
  is not the same as being near-collinear**, though — the entry test is angular, on
  `mid − start` against `mid − end`, and a `mid` that sits near the line but *at one
  of its endpoints* reads `60°`, not `0°` or `180°`
  ([§8.2.2.1](08-02-02-01-profile-cell.md#zero-cell-axis)). That is the way a profile declines the rescue while
  its partner takes it, and it is exactly the zero-cell-axis case — specifically its
  [rung 1](08-02-02-01-profile-cell.md#ulp-ladder), the *exact* coincidence, which is the only rung that
  normalises the short axis to zero and so reads `60°`. (Rung 2 declines the rescue
  too, but for a different reason: its short axis is a real unit vector along `E`, and
  what puts it outside the band is the **chord**'s angle to `E`. Rung 3 does not
  decline at all.)
- If `v` is clear of that line, tier 1 hands every profile that *did* enter the
  rescue a well-conditioned triangle and none of them collapses.

So the scoped statement is:

> **At an `s == 2` weld the tier-3 collapse is all-or-nothing *among the profiles that
> enter the rescue*: of those, either all are flagged linear or none is.** A zero-axis
> profile stands outside the ladder entirely — it never enters, so it is never flagged
> — and it is the only thing at an `s == 2` weld that can. The merge exception's
> "exactly one" precondition is therefore **reachable**, and only in that pairing: one
> zero-axis profile, one rescued-and-collapsed partner.
>
> **But where it is reachable it is a no-op**, and that is the fact to design around.
> The exception hands back the *unflagged* profile's sample instead of the midpoint,
> so it is observable only when the two samples differ. On the zero-axis case's
> [**rung 1**](08-02-02-01-profile-cell.md#ulp-ladder) they cannot differ: the flagged partner collapsed, so it emits
> the **even** subdivision of `B_0`–`B_1`; the unflagged one had its frame declined,
> so it emits the **even** subdivision of the same chord; and the merge reads the two
> chains from **opposite** ends (`t` against `segments − t`), under which an even
> subdivision is symmetric. Same point, at every `t`, at every `segments`. Whichever
> way the flags fall, `w_t` is the even subdivision of the chord.
>
> The one corner where the exception *would* be observable is the zero-axis case's
> **rung 2** — the unflagged profile subdividing the same chord at the cross-section's
> own spacing rather than evenly. **That pairing is structurally unreachable, and the
> argument is short enough to state as a theorem rather than an observation:**
>
> - Tier 3 fires only when the apex `B_0`–`v`–`B_1` is within `EPS_ANG` of straight.
>   Write `φ` for the apex's departure from straight, so tier 3 fires iff `φ < EPS_ANG`.
> - `B_on` — the boundvert this configuration puts on `E`'s line — and `v` are both on
>   `E`'s line, so "the apex is `φ` from straight" says exactly that the *other*
>   boundvert sits `φ` off `E`'s line **as seen from `v`**.
> - The two boundverts lie on **opposite** sides of `v` along that near-line. Put `v`
>   at the origin with `E` along `x̂`, `B_on = (b, 0, 0)` with `b > 0`, and the other
>   boundvert at `(−a cos φ, a sin φ, 0)` with `a > 0`. The chord between them makes an
>   angle `α` with `E` where `tan α = a sin φ / (b + a cos φ)`, and since `b > 0` the
>   denominator strictly exceeds `a cos φ`, so **`α < φ`, strictly**.
>
> So whenever tier 3 fires, the zero-axis profile's own chord is *strictly inside* the
> rescue-entry band — which puts that profile on [rung 1 or rung 3](08-02-02-01-profile-cell.md#ulp-ladder) and
> **never on rung 2**. On rung 1 it is unflagged and emits the even chord; on rung 3 it
> enters the rescue, hits the same tier-3 re-check its partner did, collapses, and is
> flagged — and emits the even chord. Either way the two halves agree and the exception
> is invisible. The no-op is a **consequence of the geometry**, not a fact about which
> rungs happened to be sampled. (The sliver family below confirms it directly: at every
> station where tier 3 fires the emitted chain is the even chord, and rung 2 first
> appears only once the chord clears `EPS_ANG`, well past the apex threshold.)
>
> So: keep the exception in the statement of the rule — it is what the reference tests
> — but do not use it to explain an observed placement, and do not treat "my profile
> emitted a chord" as evidence that it fired. An implementation that omits the
> exception entirely is, at an `s == 2` weld, indistinguishable from one that has it.
>
> (Oracle for the both-collapsed half: on a flat grid, bevel the two **opposite**
> spokes of an interior valence-4 vertex — the "cross" weld. `v` then lies exactly on
> the `B_0`–`B_1` chord, both profiles collapse, and the welded chain is the plain
> even subdivision of the straight chord: with `v = (1, 1, 0)`, `offset = 0.25`,
> `B_0 = (1, 1.25, 0)`, `B_1 = (1, 0.75, 0)`, the interiors are `(1, 1, 0)` at
> `segments = 2`; `(1, 1.08333, 0)` and `(1, 0.91667, 0)` at `3`; and
> `(1, 1.125, 0)`, `(1, 1, 0)`, `(1, 0.875, 0)` at `4` — **identical at
> `profile = 0.3`, `0.5` and `0.8`**, which is the signature of a collapsed profile:
> the cross-section exponent stops mattering. Contrast the zero-axis case at a clear
> apex, where only *one* half of the merge is exponent-independent.)

**Getting the pairing to arise at all is harder than it looks, and the obstruction is
structural.** Pairing a zero-axis profile with a collapsed one needs two things at
once, and they pull against each other. The zero-axis profile's own `mid` is where the
chord line meets `E`'s line, and the case exists because the on-line boundvert `B_on`
puts that meet *at* the chord's endpoint. Tier 3, meanwhile, fires only when `B_0`,
`v`, `B_1` are near-collinear — and **both** `v` and `B_on` are already on `E`'s line,
so that is the same as saying the *other* boundvert is near `E`'s line too. Drive the
junction toward tier 3 and you are driving the whole chord onto `E`'s line; the two
lines whose meet defines `mid` become near-parallel, and that meet — the very solve
whose exactness the zero-axis case depends on — is exactly where its conditioning goes.
That is the qualitative version; the `α < φ` inequality in the blockquote above is the
exact one, and it is what turns "harder than it looks" into "**cannot** produce an
observable exception". Driving the apex into the band drives the chord into
[§8.2.2.1's rescue-entry band](08-02-02-01-profile-cell.md#ulp-ladder) *first* and by a strictly larger margin, so
the only rungs still available to the zero-axis profile are the two that emit the even
chord.

*Worked check (the sliver weld — measured, and it settles the question).* Take the
asymmetric weld's folded tee and swing the beveled **branch** round onto the spoke's
own side, so the two beveled edges enclose a sliver of `δ` degrees instead of a right
angle; keep the collinear unbeveled leg, keep the fold.

[![The sliver at v and the inclination of the chord from B_1 to B_0. The chord crosses the branch above E.](../../assets/illustrations/sliver-angles-light.webp)](../../assets/illustrations/sliver-angles-light.webp)

*At offset 0.005, the rings mark `B_0`, `v` and `B_1` from left to right.
Each enlarged view starts at the matching ring. At `v`, measure from
`E` pointing left to the branch for delta (δ = 4°) and to the dashed
line toward `B_0` for phi (φ = δ/2 = 2°). The apex `B_0–v–B_1` is
178°. At `B_1`, measure from the dashed extension toward `v` to the
solid chord toward `B_0` for alpha (α ≈ 1.33°). The chord rises
the same distance over a longer horizontal run.*

<details markdown>
<summary>Text diagram</summary>

Then, exactly:

```text
   B_0  =  ( −offset · cot(δ/2),  offset, 0 )     the sliver sector's meet
   B_1  =  (  offset / sin δ,     0,      0 )     the leg-side meet — ON E's line
   apex angle  B_0–v–B_1  =  180° − δ/2
```

</details>

The apex is `δ/2` from straight, and **`offset` and both arm lengths cancel out of
it** — so `δ` alone decides which side of tier 3's `2°` band the ring sits on, with
the threshold at `δ = 4°`. Keep `δ` above `2°` so the pair stays clear of §7.6.2's
doubled-back ladder branch. Measured (EDGE + ADJ, `offset ∈ {0.0025, 0.005}`, branch
arm `1.5` to `7`, `segments` `2` to `5`, `profile ∈ {0.3, 0.5, 0.8}`):

| `δ` | apex | welded chain |
|---|---|---|
| `2.5°`, `3.0°`, `3.5°`, `3.9°` | `178.75°` … `178.05°` — **inside** the band | the **plain even subdivision** of `B_0`–`B_1`, at every `segments`, **identical across `profile`** |
| `4.0°`, `4.25°`, `6.0°`, `10.0°` | `178°` … `175°` — **outside** | never the even subdivision, and it **moves with `profile`** |

The threshold is sharp: at `δ = 3.999°` the chain is the even chord, at `δ = 4.000°`
it is not, at every `offset` and every arm length. That is a direct pin of tier 3's
band on the **apex** angle — `δ/2 < 2°`, strict — and it is worth having independently
of the exception, because it is the one place the residual re-check's tolerance is
visible on its own.

> **The second row of that table has structure inside it, and it is a *second*,
> independent `EPS_ANG` threshold.** "Not the even subdivision" is two different
> constructions either side of `δ ≈ 6.0°`, because the sliver family sweeps the
> **chord-vs-`E`** angle past `2°` at the same time as it sweeps the apex. Refining
> the same measurement (`offset ∈ {0.0025, 0.005}`, `segments ∈ {2, 3}`, `δ` stepped
> by `0.01°`):
>
> | `δ` | chord-vs-`E` | emitted welded chain |
> |---|---|---|
> | `4.00°` … `6.00°` | `1.33°` … `1.9992°` — **inside** | the **tier-1 arc about `v`** alone: both profiles enter the rescue (§8.2.2.1 rung 3), both carry the same curve, and the midpoint of two identical curves is that curve |
> | `6.01°` … `12.00°` | `2.0025°` … `3.99°` — **outside** | midpoint of the arc and the **`x_k` chord** (§8.2.2.1 rung 2's `mid = end` mirror) |
>
> The flip is at the last `0.01°` step before the closed form
> `atan(1 / (1/sin δ + cot(δ/2)))` reaches `2°` (that is `δ = 6.0024°`), identically
> at every `offset` and every `segments`. So the two thresholds this fixture family
> crosses are **different quantities against the same constant**: the apex at
> `δ = 4°` (tier 3's residual re-check) and the chord's angle to `E` at `δ ≈ 6°`
> (§8.2.2.1's rescue-entry test). Interleaved through both regimes are stations that
> land on rung 1 instead — `δ = 4.75°`, `5.25°`, `5.93°`, `5.95°`, `5.98°`, `6.05°`,
> `8.25°`, `8.50°`, `10.00°` — and *those* are the bit-level lottery. They never cross
> the `6.0°` line; they only substitute the even chord for whichever construction the
> chord angle had made available.
>
> The `4°` … `6°` window is the **only** place in this subsection where "one arc
> struck about `v`" is the reference's own answer. It is not licence for the reading
> anywhere else: see the asymmetric weld's discrimination table below, whose chord
> sits `26.57°` off `E` and for which no rung produces the arc.

For the exception itself the measurement gives the answer the paragraphs above predict
and, deliberately, no more: **inside the band the emitted chain is the even chord, and
that is what *both* readings produce** — "both profiles flagged, plain midpoint of two
identical even chords" and "exactly one flagged, exception fires, take the unflagged
zero-axis profile's even chord" are the same point. The reference does not distinguish
them and neither can any downstream consumer. (Which of the two the reference is
actually doing is decided by the ULP rung the spoke's near-parallel meet lands on —
rung 1 or rung 3, the `α < φ` inequality above forbidding rung 2 wherever tier 3
fires — and both of those emit the even chord. The emitted geometry is the same either
way, which is precisely the claim.)

Two things an implementor should take from this. First, **do not implement the merge
exception as "one of them emitted a chord"** — that is wrong for the reason the
blockquote above the merge rule gives, and the asymmetric weld at a *clear* apex
measures the error. Second, **do not implement tier 3's residual check as "`v` exactly
on the chord"**: the sliver weld's `δ = 3.9°` station has `v` a full `1.95°` off the
chord and the reference still collapses. The two errors are independent and the
fixtures that catch them are different ones.

Both halves of the sliver weld are pinned against the reference in
`bmesh-compat-tests/tests/op_bevel.rs`:
`bevel_edge_valence2_weld_sliver_tee_apex_inside_the_2deg_band_emits_the_even_chord`
(the even subdivision, and its exponent-independence) and
`bevel_edge_valence2_weld_sliver_tee_apex_outside_the_2deg_band_is_exponent_dependent`
(the contrast, from a tenth of a degree past the threshold — without it the first arm
would be satisfied by an implementation that emitted a chord at every sliver angle).

The exception's link to the gate above still holds as a statement about the machinery
— a chord-collapsed profile is exactly a profile with no projection direction, so the
situation the exception describes is the situation in which the override was abandoned.
At a weld with a zero-axis profile the two halves of that link come apart: the
collapsed partner has no projection direction, the zero-axis profile still has one, and
it is the *zero* one that decides the all-or-nothing gate. That is the arm the
`projection_dir` bullet above spells out.

*Worked check (cube of side 2, `offset = 0.25`, `segments = 2`, default profile).*
Bevel two edges meeting at the corner `v = (1, −1, −1)`: one running in `−x`, one
running in `+y`, leaving the `+z` edge as the sector's unbeveled leg. [P] places
`B_0 = (0.75, −0.75, −1)` (the in-face meet in the sector holding both beveled
edges) and `B_1 = (1, −1, −0.75)` (the meet in the sector holding the leg, which
lands on the leg). The weld plane through `v`, `B_0`, `B_1` is `x + y = 0`.
Sampling `E_a`'s cell at the arc's 45° point and projecting along `E_a` (the `x`
axis) gives `(0.9268, −0.9268, −0.9268)`; sampling `E_b`'s cell and projecting
along `E_b` (the `y` axis) gives **the same point**. (Without the override the two
land at `(0.875, −0.9268, −0.9268)` and `(0.9268, −0.875, −0.9268)` — and their
midpoint, `(0.9009, −0.9009, −0.9268)`, is *not* the oracle's answer. The override
is load-bearing; averaging un-overridden samples is wrong.) The single welded
interior vert is `w_1 = (0.9268, −0.9268, −0.9268)`.

**The oracle numbers for that fixture** (the whole cube, both endpoints of the two
beveled edges being valence-3 terminals):

| `segments` | V | E | F | face sizes | boundary edges |
|---|---|---|---|---|---|
| 1 | 11 | 17 | 8 | 6 quads + 2 pentagons | 0 |
| 2 | 14 | 22 | 10 | 8 quads + 2 hexagons | 0 |
| 3 | 17 | 27 | 12 | 10 quads + 2 heptagons | 0 |

and — the discriminating fact — **`CUTOFF` and `ADJ` produce identical meshes
here, vertex for vertex, at every `segments`**. That identity is the cheapest
possible test of this subsection, and it is exactly what a `s == 3` junction does
*not* do (there the two methods differ: §8.5's rounded apex at `(0.894, −0.894,
−0.894)` versus §8.3's flat cut corner at `(0.75, −0.75, −0.75)`). The two
`segments = 2` hexagons are *not* at the junction: they are the two surviving
unbeveled faces at the two **terminal** far ends absorbing their through-chains
(§8.3.0.1). The junction contributes no face at all — only its three chain verts,
`B_0`, `w_1`, `B_1`.

That cube-corner check is the **control** for everything above: nothing degenerates
there, the override is load-bearing, and the two samples are made to *coincide* so the
midpoint merge is trivially the same point either sample would have given. It cannot,
therefore, distinguish the merge rule from "take either sample". The check that can is
the **asymmetric weld**, where the two profiles are genuinely different curves.

*Worked check (the asymmetric weld — one rescued curve, one zero-axis chord).* Take a
junction `v = (0, 0, 0)` with a beveled spoke to `(−1, 0, 0)`, an **unbeveled**
collinear leg to `(1, 0, 0)`, a beveled branch to `(0, 1, 0)`, and the faces on the
`y ≤ 0` side folded out of the branch's plane. Ring `n == 2`, so this subsection
applies. At `offset = 0.25`, `profile = 0.5`, ADJ: `B_0 = (−0.25, 0.25, 0)` (the
in-face meet of the two beveled edges' offset lines) and `B_1 = (0.25, 0, 0)` (the
leg-side sector's meet, which the collinear flank/leg pair leaves un-offset, so it
lands on the *spoke's own line* — §7.6.2 case 3). The two profiles are then of
**different kinds**:

- the **branch**'s profile has its `mid` on the chord line strictly between the
  endpoints, so its two cell axes are exactly anti-parallel, the rescue fires, and
  tier 1 puts the bulge at `v` — a curve;
- the **spoke**'s profile has its `mid` *at* `B_1`, so one cell axis is zero, the
  rescue does **not** fire, the frame builder declines, and the chain is the even
  straight subdivision of `B_0`–`B_1` ([§8.2.2.1](08-02-02-01-profile-cell.md#zero-cell-axis)).

The oracle's welded interiors are `w_1 = (0, 0.09911, 0)` at `segments = 2`, and
`w_1 = (−0.08742, 0.14583, 0)`, `w_2 = (0.08742, 0.05841, 0)` at `segments = 3`. Each
is exactly the **midpoint** of that index's two samples — `½ · (0 + 0)`,
`½ · (0.07322 + 0.125)` for the first, and so on. Three readings that this fixture
kills, all of which reproduce nothing:

| reading | `w_1` at `segments = 2` | verdict |
|---|---|---|
| plain midpoint, zero-axis half = even subdivision (**the rule**) | `(0, 0.09911, 0)` | matches |
| merge exception fires, curved sample alone | `(0, 0.07322, 0)` | `2589` quanta out |
| one arc struck about `v` for the whole chain | `(0, 0.07322, 0)` | same point, same size of error |
| zero-axis half sampled *through* a near-degenerate cell | `(0.05178, 0.07322, 0)` | `5789` quanta out |

The second row is the one that matters for the merge rule's statement: it is what you
get by reading "has degenerated to a straight chord" off the emitted points instead of
off the tier-3 flag. The third row is the natural over-simplification — one symmetric
arc struck about the junction vertex — and it is indistinguishable from the rule on
any *symmetric* weld, which is why a collinear two-beveled-edge pair cannot expose it.

**Rows 2 and 3 are the same point by construction, at every `segments` — do not go
hunting for a fixture that separates them.** The curved half here *is* the tier-1 cell
struck about `v` with `B_0` and `B_1` as its two ring corners, so "the curved sample
alone" and "one arc about `v` for the whole chain" name the same construction. They are
listed as two rows because they are two *different mistakes* — one is a misread of the
merge predicate, the other a misread of the cell — that a reader will arrive at
independently and that a single fixture rules out together.

**At *this* fixture the one-arc reading is simply wrong, and there is no rung on which
it becomes right.** [§8.2.2.1's rung 3](08-02-02-01-profile-cell.md#ulp-ladder) — the spoke's meet missing the
boundvert far enough that the rescue fires, so both profiles genuinely carry the arc —
is a real behaviour of the reference, but it is **not** reachable here, and the
distinction is *not* the invisible one an implementor hopes for. Rung 3's entry
condition is that the **chord** `B_0`–`B_1` lie within `EPS_ANG = 2°` of `E`'s
direction. Here `B_0 = (−0.25, 0.25, 0)` and `B_1 = (0.25, 0, 0)`, so the chord sits
**`26.57°`** off `E` — clear of the band by `26.6°`. No float-scale miss moves that: the
short axis is either exactly zero, or along `E` (`26.57°` away from the chord), and the
entry angle is the chord's, which the miss does not touch. Bending the entry angle into
the band would need `mid` displaced by roughly **`6.7` world units**, about `27×` the
`offset`. So at a weld whose chord is clear of the `2°` band, "one arc about `v`" is
**never** the reference's answer, the emitted points **do** tell it apart, and an
implementation that produces it has a bug — not a rung.

Where rung 3 *is* reachable, it is invisible for a different reason: the sliver family
measured below is the only regime in this subsection where the chord comes inside the
band, and there tier 3 usually fires too and collapses **both** halves to the same even
chord. (The one window in which rung 3 is both reachable and visible — chord inside the
band, apex outside it — is measured in §8.2.2.1's ladder table: `4.00° ≤ δ ≤ 6.00°` on
the sliver family, where the emitted chain *is* the single arc. It is a sliver-only
window and has nothing to say about a right-angled weld.)

The fourth row is not a wrong rule at all: it is the reference's [**rung 2**](08-02-02-01-profile-cell.md#ulp-ladder)
([§8.2.2.1](08-02-02-01-profile-cell.md#zero-cell-axis)) in the `mid = end` mirror,
`B_0 + x_k · (B_1 − B_0)` merged with the curved half — and this fixture simply lands on
the exact-zero rung instead. (It is the mirror the ring order selects here; the other
mirror, `B_1 + y_k · (B_0 − B_1)`, would put row 4 on the *far* side of the chord at
`(−0.05178, 0.125, 0)`. §8.2.2.1's ladder states both and what chooses between them.)
§8.2.2.1's worked table carries the same check onto two further junctions whose
boundverts sit at unequal distances from `v`, and onto `segments = 3`, where the two
samples provably fit no single arc.

**The two ways to get this wrong.** Both are silent under a topology+position A/B
gate that only checks winding or signed volume, so they are worth naming:

1. **Building two chains and no fill.** If the junction mints a *separate*
   interior chain per beveled edge (the natural thing to do when the chain builder
   is driven by "one chain per consecutive boundvert pair" and `s == 2` yields two
   such pairs), the two strips terminate on **different** vertex chains and the
   corner is left with a `2 × segments`-edge **hole**. A hole disturbs neither
   winding consistency nor signed volume, so only an explicit closedness check
   (every edge on exactly two faces) catches it. **A hole is never correct.**
2. **Building a fill face anyway.** Filling the degenerate 2-gon — or, worse,
   resolving a per-sector fill by the *unordered boundvert pair* (which at `s == 2`
   maps both sectors onto the same chain, emitting one sector's fill twice, mirrored,
   and the other's not at all) — produces coincident/reflected faces and conflicting
   windings on the chain edges. **No fill face is ever correct at `n == 2`**, under
   either method.

The correct construction is exactly one chain of `segments + 1` verts, zero fill
faces, and both strips bound to it.

**Attribute note — the "cross" weld.** One sub-case carries an extra rule. When
the welded junction has **valence 4** and its two beveled edges are **opposite**
each other in the disk, the two unbeveled legs are also opposite: the beveled edges
run *through* the vertex and the legs cross them. The welded chain then reads as
the continuation of the two crossing legs, and BMesh gives its edges the crossing
legs' edge attributes rather than fresh ones.

> **Scope: this rule is *not* confined to the `segments ≥ 2` subject of this
> subsection — it governs the single-segment weld identically.** At
> `segments = 1` the welded chain degenerates to **one** edge — the single chamfer
> edge joining the junction's two boundverts `B_0` and `B_1` — and that edge takes
> the donation exactly as the `segments − 1`-interior chain does at higher segment
> counts. So the donated block lands on `segments` chain edges for every
> `segments ≥ 1`, with no special case at either end of the range. (Oracle: on a
> square pyramid whose apex spokes `{0,4}` and `{2,4}` are beveled and whose two
> crossing legs carry distinct per-edge values, the donor value appears on exactly
> `segments + 1` edges — the `segments` chain edges *plus* the re-pointed donor leg
> itself — at `segments = 1, 2, 3` alike, while the non-donor leg's value stays on
> its own re-pointed leg alone.) An implementation that wires the donation into its
> multi-segment welded-chain builder only will pass every `segments ≥ 2` test and
> silently drop it at `segments = 1`; the copy belongs to the *weld*, not to the
> chain builder.

The copy is *per beveled edge*: it runs **once as each of the two beveled edges'
strips is built**, and each run donates from **that edge's own disk-predecessor
leg** — the leg immediately before it in disk order, taken in the sense §7.6.2
fixes (each forward face entered through its winding-outgoing edge at `v`; get the
sense backwards and the two donors swap). So the two runs have
**different donors** (the two crossing legs, one each) and both write the **same**
welded chain edges. There is no unique donor, and the resolution is simply that
**the later run prevails**:

```text
   disk order at v:  L_0 , E_a , L_1 , E_b        (beveled E_a, E_b opposite;
                                                   legs L_0, L_1 opposite)

   strip build of E_a  ->  chain edges := copy of L_0 's attributes
   strip build of E_b  ->  chain edges := copy of L_1 's attributes   (overwrites)

   => whichever beveled edge's strip is built LAST supplies the surviving
      per-edge customdata (crease, bevel weight, custom edge layers).
```

**What fixes the build order.** "Last" here means last in the order the operator
walks its beveled edges — and that order is **the mesh's own edge order, not the
order the caller listed the edges in the input slot**. The oracle is direct about
it: hand the same two apex spokes to bevel in either input order and the surviving
donor does not move; rebuild the *same mesh with the same windings* so that the
other spoke is created first, and the surviving donor flips to the other leg. An
A/B test that pins a specific donor on a specific fixture is therefore pinning a
fact about that fixture's construction order too, and a backend whose internal edge
sequence differs from the oracle's will diverge here even with identical topology,
positions, and disk sense. (This is the one place in bevel where element *creation*
order is observable in the output.)

Each run then applies the **same two reconciliations**, computed from *both*
crossing legs and therefore **order-independent**: the SEAM flag is **cleared** if
the two legs disagree on it, and the SMOOTH flag is **set** if they disagree on it.
("Cross only if it crosses on both sides" for seams; "stay smooth unless both sides
are sharp" for shading.) That symmetry is why the ordering is invisible whenever the
two legs differ **only** in these flags — the reconciliation lands on the same
answer either way. It becomes visible the moment the legs differ in any *other*
per-edge attribute: then the chain edges carry the last-built edge's donor values.
Do not model this as "the" preceding leg — model it as two writes with a
last-writer-wins outcome and a symmetric flag fix-up.

This is a flag/customdata rule only — it changes no topology and no position — and
it fires *only* for the opposite-in-disk valence-4 weld, not for a valence-3 weld or
a valence-4 weld whose beveled edges are adjacent. Both negatives are oracle-pinned:
a **valence-3** `n == 2` weld (the two-beveled-edge cube corner) leaves its welded
chain at the **layer default**, inheriting neither its single leg's block nor either
beveled edge's, at `segments = 1` and above. That is consistent with the general
edge-bevel rule of §7.7.3 rather than an exception to it — at *any* weld the
re-stitched original faces meet the ring at a single boundvert each and so have no
corner run to feed the chain — which is precisely why the cross weld needs this
**extra**, weld-specific donation to exist at all. It is the weld's analogue of the
§6.5.1 chamfer-edge inheritance rule; §7.7 is the rest of edge bevel's per-edge
customdata story.
