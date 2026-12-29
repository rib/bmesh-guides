# 8.6.3.1(6) The custom-profile handedness rule

**(6) The handedness rule — which physical boundvert each chain end ties to
(asymmetric profiles only).** Step (5)'s swap fixes the chain's two *endpoints*
to the two ring corners — the chain's **first sample** (index `0`) to cell
`(0, 1) = start = B_k`, its **last sample** (index `n`) to cell
`(1, 0) = end = B_(k+1)`, exactly the corners §8.2.2.1 pins. (On the `n ≥ E`
branch those two samples *are* the widget corners `(1, 0)` and `(0, 1)`, i.e. the
curve's first and last control points. On the `n < E` sub-chain of item (4).3
they are **not guaranteed to be** those corners — they are wherever the surviving
control segments start and finish, which may or may not include a corner; per
(4).3, `chain[0]` *is* the first control point exactly when segment `0` was
selected, and `chain[n]` the last exactly when segment `E−1` was — and, when they
are not, the ring corners are still hit only because the `k = 0` / `k = n` special
cases below overwrite them outright. Everything in this step is about the chain's
*first and last sample*, never about which control point that sample happens to
be.) That is the *whole*
story for an analytic superellipse, because the superellipse quadrant is
**symmetric across the cell diagonal `u = v`**: feeding its chain forward or
feeding it reflected-and-reversed lands the *same* set of 3-D samples, so the
analytic path never has to decide *which* physical corner an asymmetric bulge
leans toward. A custom curve — e.g. the control net `(1, 0) → (0.5, 0.25) →
(0, 1)` — is **not** diagonal-symmetric, so that decision becomes observable and
must match, or the whole interior mirrors: every rim mid-vert lands at chord
fraction `f` along `B_k → B_(k+1)` where the correct answer is `1 − f` (the
classic symptom is `0.375` vs `0.625`, with the welded apex shifting in step).

The decision is a single bit, `reverse`, taken once per sector — per
profile-owning boundvert `B_k` (so a profile can never flip against itself
mid-chain):

- **`reverse = false` (forward).** Chain sample `k` feeds cell coordinates
  `(u_k, v_k) = (y_k, x_k)` — the step-(5) swap exactly as written. The profile's
  own **shape-start** — meaning chain index `0`, which is the curve's first
  control point on the `n ≥ E` branch and the first *surviving* segment's start
  point on the `n < E` branch — ties to `B_k`.
- **`reverse = true` (mirrored).** Chain sample `k` feeds
  `(u_k, v_k) = (x_(n−k), y_(n−k))` — the *same* chain read from the far end with
  the axis swap **dropped**. This reflects every interior sample across the cell
  diagonal `u = v` and reverses the index order, so the profile's shape-start now
  ties to `B_(k+1)` instead. The two endpoints are unaffected (they are pinned to
  `start` / `end` directly by the `k = 0` / `k = n` special cases).

**How `reverse` is fixed — and why it splits on *what is being beveled*.**
`reverse` is `!is_start_side(B_k)`, where `is_start_side` is a mark carried by
the profile-**owning** boundvert `B_k` (the sector's ring `start` corner,
§8.2.2.1). How that mark is settled depends on whether a beveled **edge** carries
the profile between two junctions, or the profile is a cap sector of a **vertex**
bevel. These are two genuinely different regimes, and conflating them is the
error every prior revision of this section made. The whole pass runs **only** for
`profile_type = CUSTOM`; the analytic path skips it entirely.

> **The load-bearing split.** A profile carried across a beveled **edge** gets its
> handedness from a *network-wide* consistent-orientation walk (one seed bit per
> run of beveled edges, then a sense-flip per step). A profile that is a
> **vertex-bevel** cap sector gets **one uniform handedness shared by the whole
> cap** — there is no beveled edge to walk, so there is no walk, no seed, and no
> per-sector geometry. Both regimes reduce to a *single* `is_start_side` per
> sector; they differ only in how that bit is produced.

**Regime A — edge bevels: the consistent-orientation walk.** When a beveled edge
carries the profile (an *edge* bevel: `affect = Edges`), the mark is laid down by
a single pass whose whole job is to give every profile in one *run of beveled edges*
(A.1's operational run, not a graph component) one **consistent physical
handedness**, so that two cross-sections
meeting along a shared edge present the *same* physical flank as their `start`
rather than mirroring. A sector's handedness is then a property of the
beveled-edge **network**, not of that sector's own two flanking corners: it is
fixed by *where the sector sits in the walk*.

The rest of this Regime-A block is written to be **reproducible per sector**, and —
unlike Regime B — it is reproducible all the way down: given this document's ring
conventions (§8.2.2.1), every sector's bit is **derived**, from boundvert positions
and edge/ring adjacency alone. It has no free constant, and — again unlike Regime B —
**almost no residual dependence on which rotational sense an implementation's ring
runs in**: A.0 shows that mirroring the ring flips every sector's bit and that
sector's `start`/`end` labelling *together*, so the physical outcome is unchanged
either way. **The exception is a run whose seed compare comes out an exact tie**:
there the bit does *not* flip with the labelling, the cancellation fails, and that
run's whole physical handedness turns over with the ring sense. Ties are routine on
axis-aligned fixtures rather than exotic, so build the ring in §7.6.2's canonical
sense; the [ring-sense exception box](#regime-a-ring-sense-exception) states the
carve-out exactly and A.2.1(v) characterises when it fires. What matters most is the
**relative** structure, because getting that wrong mirrors one flank of a junction
against another — a visible kink, not a subtle offset.

**A.0 — the profile owner, the edge-end vocabulary, and the physical invariant.**
A beveled edge carries **two** cross-section arcs, not one: each of its two end
junctions builds its own sector across the edge, and each of those two arcs is owned
by *that end's* ring `start` corner `B_k` (§8.2.2.1), whose `end` is the immediate
ring successor `B_(k+1)`. So the unit the orientation pass works in is not a whole
edge but an **edge-end** — the pair (beveled edge, which of its two ends), equally
readable as "one half of a beveled edge". Every beveled edge contributes exactly two
edge-ends, and the pass writes the `is_start_side` bit onto each edge-end's owner
boundvert and nowhere else.

Boundverts that own no beveled-edge arc are never written by the pass and keep its
default, `is_start_side = false`. **That default is a Regime-A statement only, and
it is about the pass's own mark, not about how an implementation should feed its
cells.** The pass does not run at all for a vertex bevel — it is gated on the edge
branch, and a cap has no beveled edge to walk — so a cap boundvert's handedness is
not something this default *decides*; it is Regime B's single uniform bit, whose
*value* this document deliberately neither asserts nor denies (see "Which uniform
value" below, and the open question recorded in `bmesh-parity/FOLLOWUPS.md` under
the `bevel:custom_profile` runway). Miter-tagged owners are a further exception even
inside Regime A — they are overridden outright and never read the pass's mark at all
(A.6).

> **The physical invariant.** Orient each run of beveled edges (pick any travel
> direction). Then **every** beveled edge in the run ties its profile shape-start to
> the *same physical flank* of the running cross-section (e.g. the "left-of-travel"
> side for all of them). Which of the two physical flanks that is — the run's
> absolute handedness — is one determination per run, settled by the deterministic
> tie-break of A.2. Its *consistency across the whole run* is the normative part.

**Feed order — what `reverse` measures locally, and why the bit alternates.** The
pass realises the invariant above as `is_start_side = seed_bit XOR walk_parity`
(A.2, A.3). The `XOR walk_parity` is **not** a physical alternation. It compensates
for a geometric fact about the `start`/`end` labelling itself: *both* kinds of walk
step swap which physical flank the ring calls `start`.

- Across a **same-edge hop**, the two ends' boundvert rings wind oppositely as seen
  along the edge, so the sector at one end has its `start` on the flank that is the
  *other* end's `end`.
- Across a **cross-vertex step**, the two sectors that meet at the junction lie on
  opposite sides of the ring's turn, so again the leading corner of one sits on the
  physical flank opposite the leading corner of the other.

<a id="same-edge-swap-at-terminals"></a>

> **The same-edge swap holds at a *terminal* end too, and what pins it there is a
> different rule.** The first bullet above is easiest to read at two junctions, but A.2.1(vi)
> applies it at ends of **beveled valence 1**, so it has to be stated for those as
> well. At a junction the ring's rotational sense *is* §7.6.2's disk walk, and the
> disks of an edge's two endpoints, each walked in that sense, run in opposite
> rotational senses as seen along the edge — that is the whole content of the bullet.
> A terminal ring's origin and association are pinned separately, by
> [§7.6.1.2](07-06-00-multi-edge-junction.md#ring-origin)'s **`s == 1`** bullet: `start` is the boundvert whose sector
> *closes* at the beveled edge, i.e. the meet of that edge's **preceding** leg with it.
> "Preceding" there is taken in the *same* disk-walk sense, so a terminal's `start`
> sits on exactly the physical flank a junction ring's `start` would sit on, and the
> swap carries across a same-edge hop with a terminal at one or both ends without a
> second rule.
>
> **The reconciliation an implementation may owe.** That equality is only free if the
> terminal's ring labels are read in disk order. An implementation that labels its
> terminal corners by **radial** order instead — a perfectly reasonable choice, since a
> terminal's two corners are the two radial faces of the beveled edge — does not
> inherit the swap and must not blind-flip across the hop. The reconciliation is to
> carry the flank by the **face the corner actually lies in** and re-derive `start` at
> the far end from that, rather than from a parity count. §7.5.1's two terminal meets
> are additionally *not* mirror images of each other — only the disk-order-first leg's
> strip vert is guaranteed to land on its own leg — so "the two corners are
> interchangeable up to a flip" is not available as a shortcut either.

A flipping bit is therefore what holds the *physical* flank constant. This also
fixes what `reverse` measures locally: it says whether an implementation feeds a
sector's `start`/`end` pair into the cell in this document's canonical rotational
order (step (5)'s forward swap, `reverse = false` ⇒ shape-start on `B_k`) or in the
index-reversed mirror of it. An implementation whose per-sector feed does **not**
alternate step-to-step realises the same physical invariant with a `reverse`
sequence that need not alternate. **What you reproduce is the physical flank, not a
particular bit sequence.**

**Regime A is ring-sense-independent — the mirror cancels, structurally (with one
exception, below).** The "or its mirror" alternative in the previous paragraph looks
like a free choice that Regime A would have to nail down. It is not one, and the
reason is worth stating up front because it is what makes Regime A *derivable* where
Regime B is not:

- **A.2's seed bit is read over the ring *pair*, not over one labelled corner.** It
  compares the seed sector's `start` against its `end`. Mirror the ring and the two
  physical corners exchange those two labels, so the compare's answer flips — but the
  labelling it is read against flipped with it. The physical corner the shape-start
  ties to is the same corner either way.
- **A.3's parity is a step count**, taken along the edge-end walk of A.1, which is
  built from beveled-edge adjacency and edge directions alone. Nothing in it looks at
  a ring's rotational sense, so it is unchanged.

Every sector's bit therefore flips exactly in step with its own `start`/`end`
labelling, and the two cancel: the physical flank that carries the shape-start —
which is the entire observable — is identical under either ring sense.

<a id="regime-a-ring-sense-exception"></a>

> **The one exception, and it is the same exception A.2.1 is about.** The first
> bullet's "the compare's answer flips" holds only when the compare is **strict**.
> On an exact `z` tie the compare answers `false` under *both* labellings while the
> labelling itself still flips, so the cancellation fails and the run's whole
> physical handedness turns over with the ring sense. Mirroring every ring in the
> mesh therefore leaves the output unchanged **except** in those runs whose seed
> compare ties, where it mirrors the entire run. Reproduce §7.6.2's canonical sense
> whenever a seed sector can tie; see A.2.1.

The cancellation (outside that exception) is also the cleanest account of *why*
Regime A validated against the reference while Regime B's uniform bit did not:
Regime B's single constant is not read from a `start`/`end` compare, so it has no
such self-cancelling structure — mirror that ring and the labelling flips while the
constant does not, which is exactly the complementary-constant discrepancy recorded
below.

> **Supporting note — what the canonical sense is, and when it is load-bearing.**
> This document does define its rotational order: **§7.6.2**, *"The sense of the disk
> walk — fix it before reading any sign below"*, walks the disk in the sense in which
> each forward face is entered through its winding-outgoing edge at `v`, and states
> explicitly that this is what "disk order" means everywhere else in this document,
> **including the boundvert indexing of §7.6.1** that `B_k` / `B_(k+1)` refer to. So
> a ring built per §7.6.2 *is* the canonical order and `reverse = false` means
> shape-start on `B_k` literally.
>
> How much that convention carries depends on the run:
>
> - **Where no seed sector can tie**, it is a *convenience* for reading the bits
>   below — the cancellation above already covers a ring chained in whatever
>   direction the mesh's build order produced, so a mirrored ring still lands the
>   same physical flank.
> - **Where a seed sector can tie** — routinely, on any axis-aligned fixture; see
>   A.2.1(v) — the cancellation fails and the canonical sense becomes a genuine
>   **premise**: the tied run's absolute handedness is read straight off the ring's
>   rotational sense, and a mirrored ring mirrors that whole run's output.
>
> Independently of both, you should canonicalise for §7.6.2's *own* reasons: the
> meet-point placement genuinely does depend on the sense, and §7.6.2 explains why a
> normal-facing check will not detect the error.

**A.1 — the continuation relation and the walk (fully derivable from geometry).**
The pass moves between beveled **edge-ends** by two kinds of step:

- **same-edge hop** — from one edge-end of a beveled edge to the *other* end of the
  same edge. Always available, and symmetric.
- **cross-vertex step** — from a beveled edge-end at junction vertex `V` to another
  beveled edge-end at `V`, namely the one whose edge line is the nearest straight
  continuation of the incoming edge through `V`. This step is **directed**, and it
  is where all the geometry lives.

Two short-circuits precede the cross-vertex contest, both keyed on `V`'s
**beveled valence** — the number of *beveled* edges incident to `V`; its unbeveled
edges never take part:

- **beveled-valence 1** (`V` is a terminal end of the run): no continuation.
- **beveled-valence 2**: the unique other beveled edge is taken **unconditionally** —
  no dot product, no margin test, however sharply it folds back. (This is the
  §8.3.0.3 weld case; see A.5.)

At beveled valence `≥ 3` the contest runs:

```rust
// `V` is the junction vertex and `E` the beveled edge we arrived along; the
// contestants are the *other* beveled edges at `V`. All directions are unit.
let dir_in = unit(V.pos - E.far_end_from(V).pos);            // points INTO V

let mut ranked: Vec<Contestant> = other_beveled_edges_at(V)
    .map(|edge| {
        let dir_out = unit(edge.far_end_from(V).pos - V.pos); // points OUT OF V
        Contestant { edge, dot: dot(dir_out, dir_in) }
    })
    // A fold-back is not a contestant at all, however open the field is.
    .filter(|c| c.dot > 0.0)
    .collect();
ranked.sort_by(|a, b| b.dot.total_cmp(&a.dot));               // descending

const SMALL_ANG_DOT: f32 = 1.0 - cos(10_deg);                 // ≈ 0.0152

match ranked.as_slice() {
    // Nothing turns forward through `V`: the run stops here.
    [] => NoContinuation,
    [winner, rest @ ..] => {
        // The runner-up is FLOORED AT ZERO, so even a lone contestant is contested.
        let second = rest.first().map_or(0.0, |c| c.dot).max(0.0);
        if (winner.dot - second).abs() <= SMALL_ANG_DOT {
            NoContinuation                                    // too close to call
        } else {
            Continue(winner.edge.end_at(V))
        }
    }
}
```

Three properties of that contest change the decomposition and are each easy to miss:

1. **Only strictly positive dots are candidates.** A beveled edge that folds back
   past a right angle (`dot ≤ 0`) is not eligible at all. If *every* other beveled
   edge at `V` folds back, there is **no continuation**, even at beveled valence 5.
   The least-bad fold-back does not win by default.
2. **The runner-up is floored at zero.** A *unique* positive candidate therefore
   still faces the margin test against `0`, so it is accepted only if its own dot
   exceeds `1 − cos 10° ≈ 0.0152` — i.e. a lone continuation that turns by more than
   about `89.13°` is **rejected**. A lone candidate does not automatically win.
3. **The margin is a closeness test on the dot values, not on an angle.** Use the
   cosine-difference form `|best − second| ≤ 1 − cos 10°`; comparing the two
   candidates' *angles* to a `10°` gap is a different predicate and disagrees with
   this one near the boundary, which is exactly where it matters.

**The relation is directed, and that is a reproduction hazard.** It is tempting to
read the above as building an undirected graph and then taking connected components.
It is not: `X` continuing to `Y` does **not** imply `Y` continues to `X`. A minimal
counter-example, entirely within the rules above. At junction `O` take incoming `E1`
with `dir_in = +x`, and two candidates: `E2` leaving `O` along `+x` (dot `1.0`) and
`E3` leaving `O` at `5°` from `+x` (dot `0.99619`).

- **From `E1`:** both candidates are positive, `best = 1.0`, `second = 0.99619`, and
  `|1.0 − 0.99619| = 0.0038 ≤ 0.0152` → **rejected**. `E1` has no continuation.
- **From `E2`** (`dir_in = −x`): `E1` leaves `O` along `−x`, dot `1.0`; `E3` leaves at
  `5°` from `+x`, dot `−0.99619` — negative, so not a candidate at all. Hence
  `second = 0`, `|1.0 − 0| = 1.0 > 0.0152` → **accepted**, `E2 → E1`.

So the link exists one way and not the other.

**The walk, and what a "run" is.** Because the relation is asymmetric, runs are
defined *operationally*, by a walk with visited marks and a seed sweep — not by graph
components:

```rust
for edge in mesh_order(beveled_edges) {
    let seed = edge.end_at_stored_first_vertex(); // A.2.1 fixes which end this is
    if seed.visited { continue; }
    seed.owner.is_start_side = seed_bit(seed); // A.2
    seed.visited = true;
    // Two arms: one leaves the seed by a cross-vertex step, the other by the
    // same-edge hop. Each then alternates step kinds until it runs out.
    for first_step in [CrossVertex, SameEdge] {
        let mut node = step(seed, first_step);
        let mut kind = first_step;
        while let Some(n) = node.filter(|n| !n.visited) {
            n.owner.is_start_side = ...;       // A.3's parity
            n.visited = true;
            kind = kind.other();
            node = step(n, kind);
        }
    }
}
```

A **run** is the set of edge-ends one seeding visits. A run is a chain (its arms
stop at beveled-valence-1 terminals, or wherever the contest declined) or a cycle
(the second arm walks back into the visited seed).

**Order-dependence — state it plainly.** Wherever the continuation relation is
*mutual*, the run decomposition is independent of the seed sweep, and an
implementation may seed anywhere. Wherever it is **not** mutual — the counter-example
above — run membership depends on which edge-end the sweep reached first, and so
therefore does every mark inside those runs. Reach `O` along `E1` first and the arm
stops dead there, leaving `E2` unvisited to seed a run of its own with its own A.2
bit; reach `O` along `E2` first and the arm takes `E2 → E1`, putting both edges in
one run with `E1`'s bit derived from `E2`'s seed. An implementation that
wants mark-for-mark agreement with the reference in this regime must reproduce the
sweep order and the visited-marking, not just the geometry. (The *physical invariant*
of A.0 survives either way — every run is still internally consistent — but which
sectors are in which run does not.)

**Cycles are always even, so the parity is always consistent.** If a run closes into
a loop of `N` beveled edges, it contains `2N` edge-ends and the walk returns to the
seed after `2N` steps — an even count — so A.3's parity assignment closes on itself
without contradiction. There is no odd-cycle frustration to resolve.

**A.2 — the seed bit (one determination per run, and it is derivable).** Each run's
marks are anchored by a single decision taken at its seed edge-end: which physical
flank is the shape-start side. The rule is a world-axis tie-break, and it is
expressible with **no** implementation dependence at all, because §8.2.2.1 already
fixes the two corners it reads — the seed sector's `start = B_k` (the owner) and
`end = B_(k+1)` (the immediate ring successor):

```
is_start_side(start)  =  (start.z  <  end.z)
```

That is: of the seed sector's two ring corners, the one **lower in world `z`** is
the start side. An exact `z` tie yields `false` — a tie is *not* the start side — so
a fixture lying flat in `z` (every boundvert at one height) makes every seed bit
`false`, deterministically rather than arbitrarily. **The tie is not a curiosity: it
is the one place where *which end of the edge seeds* becomes physically observable,
and A.2.1 states both the end convention and the full tie ladder.** Three notes:

- **The axis is arbitrary and consulted exactly once per run.** It carries no
  geometric meaning; its only job is to make the run's absolute handedness
  deterministic. Nothing else in the pass reads `z`, and in particular no *other*
  sector's `z` is ever compared (see the retracted rule at the end of this section).
- **`end` is the ring successor even at a mitered corner.** A firing miter inserts
  its extra boundverts immediately *after* the corner boundvert it tags, so it never
  lands one between an owner and that owner's successor; and a tagged owner is
  overridden by A.6 regardless. The other half of the argument, which is what makes
  the seed rule *safe* rather than merely harmless: the tagged corner has its own
  beveled edge **cleared** by the miter split (§8.9.2, §8.9.3.1 — it keeps only the
  sector's leading flank edge, as a plain leg), so it owns no beveled-edge arc, is
  therefore never an edge-end owner, and can therefore never be a **seed**. A seed
  sector's two corners are always ordinary ring corners. There is no special case to
  write here.
- **Which edge-end seeds.** The sweep walks the mesh's beveled edges in mesh order
  and seeds each at **the end sitting at that edge's stored first endpoint**, skipping
  any already visited. Two separate things depend on that choice, and only one of them
  is the familiar order-dependence: (i) **run membership**, where the continuation
  relation is not mutual (A.1's counter-example) — there the sweep must be reproduced;
  and (ii) **the run's absolute handedness**, which is *usually* independent of the
  seed end and becomes dependent on it when the run twists in `z`, or when the compare
  above ties — a tie at *both* ends of an edge always makes the seed end decisive,
  while a tie at exactly one end does so only in one of its two sub-cases (A.2.1(iv)
  splits them). **A.2.1 is the full statement of (ii)**, and it is mandatory reading
  on runs of *every* length. Length does not dilute the choice: wherever A.2.1(iv)'s
  agreement criterion fails, flipping the seed end flips the **entire** run's physical
  handedness, however many edges the run holds — the effect is all-or-nothing, never
  proportional to length. What length changes is only *which* edge the mesh-order
  sweep seeds from, and hence which sector's compare gets consulted.

So Regime A, unlike Regime B, keeps **no** A/B-pinned constant of its own: the bit is
computed. The one dependence that remains is the ring-feed sense of A.0's *Feed
order* paragraph, which is shared with Regime B. On a run whose seed compare comes out
**strict** it is a property of the implementation's ring construction rather than an
extra degree of freedom per run — A.0's cancellation makes the physical answer the
same under either sense. On a run whose seed compare **ties** that carve-out does not
apply: the cancellation fails, and the ring's rotational sense *is* a per-run degree of
freedom that turns the whole run's handedness over. See the
[ring-sense exception box](#regime-a-ring-sense-exception), and A.2.1(v) for when ties
actually fire.

**A.2.1 — the seed *end*, the compare's exact semantics, and the tie ladder.** A.2
says *what* is compared. This sub-clause says *where* the compare is taken and what
happens when it comes out even — the two details that decide a run's **absolute**
handedness, and that A.2 alone leaves open. They are inert on a run through generic
geometry and decisive at an axis-aligned junction, which is precisely the case a cube
corner presents.

> **The composite rule, in one line.** *A run's seed is the **stored-first end of the
> mesh-order-first beveled edge whose stored-first end is not yet visited**.* The
> qualifier is on the *end*, not the edge: A.1's sweep skips on `seed.visited`, so an
> edge whose stored-first end has been visited is skipped even if its *other* end has
> not — that other end is reached, if at all, only by another run's walk. Mesh order
> picks the edge; the stored first endpoint picks which of that edge's two
> ends (see (i)); the compare of (ii)/(iii) is then evaluated at *that* end's sector;
> and A.3's parity carries the result to every other edge-end of the run. Everything
> else in this sub-clause is the justification for that rule and a catalogue of the
> configurations in which getting it wrong is observable.

**(i) The seed end is structural, not geometric.** Of a beveled edge's two ends, the
one that seeds is the end sitting at the edge's **stored first endpoint** — the
vertex the edge records first of its two, i.e. the vertex the edge was *created
from*. Nothing about it is geometric: it is not the lower-`z` end, not the
lexicographically smaller vertex, not the end with more beveled neighbours. An
implementation that stores its edges' endpoints as an ordered pair already has this
datum; one that normalises the pair (sorting by index, say) has **destroyed** it and
cannot reproduce the reference on the cases below.

> **What that implies for a mesh built face-by-face.** When a face is created and
> mints its perimeter edges on demand, the edge's stored first endpoint is the `from`
> vertex of the consecutive loop pair that first minted it. So it depends on exactly
> two things: the **face order** (which face reaches a given edge first) and the
> **vertex order within that face** (which direction that face traverses the edge).
>
> It does **not** depend on the order in which a face mints its perimeter edges —
> closing spoke before or after the leading edges, or any interleaving. Within one
> face every not-yet-existing perimeter edge is minted from its *own* consecutive
> loop pair, so whatever sequence the face works in, each edge records that same
> pair's direction. (Mint order *is* load-bearing, but for **disk anchoring** — see
> [RADIAL_EDGE_STRUCTURE.md](../../RADIAL_EDGE_STRUCTURE.md) §6.5 — not for the stored
> first endpoint.)
>
> What *does* need stating, because it is a convention rather than a consequence, is
> the **direction the closing pair is recorded in**. For a face listed
> `(v₀, v₁, …, v_{n−1})`, the leading edges are minted `v₀ → v₁`, `v₁ → v₂`, … and
> the **closing spoke is minted `v_{n−1} → v₀`** — last-to-first, not first-to-last.
> A builder that recorded it `v₀ → v_{n−1}` would seed every closing spoke at the
> opposite end. (vi)'s worked example relies on this convention for `e_y`, which is a
> closing spoke.
>
> Agreement on disk anchoring is therefore **not sufficient** for agreement here — and
> it is not necessary either. The two are independent data. This note's **second**
> paragraph is the one direction: within-face mint order moves the **disk anchor**
> while leaving the stored first endpoint alone, so two builders can disagree on
> anchoring and still agree here. The sentence that follows is the other. Only the
> "not sufficient" half carries the point being made:
> a builder that normalises each edge's endpoint pair — sorting by
> vertex index, say — can still anchor its disks exactly as the reference does while
> having **destroyed** the datum this sub-clause reads. Two builders agree here only
> if they agree on face order, on per-face vertex order, on the closing-spoke
> direction above, *and* retain the minting direction as an ordered pair.

**(ii) The compare is exact, on raw coordinates, with no tolerance.** At the seed
end, take the seed sector's owner `B_k` (the ring `start`, §8.2.2.1) and its
immediate ring successor `B_(k+1)` (the ring `end`), and evaluate `B_k.z < B_(k+1).z`
on the boundvert positions **as placed** — which is one of two placement routes
depending on where the seed end sits: at a **run terminal** (beveled valence 1) the
corners are §7.5/§7.5.1's terminal leg meets, and at a **junction** they are
§7.6.2's pairwise offset-line meets, the same placement §8.2.2.1 cites for `B_k`.
Either way the compare is read **after** §7.6.4's offset-evening pass and **before**
any vmesh construction. Single-precision, strict `<`, **no epsilon**. There is no
secondary axis, no fallback to `y` or `x`, no index tie-break, and no appeal to the
edge direction.

**(iii) The tie ladder has exactly one rung.**

```
seed_bit(seed_sector) =
    if   start.z <  end.z   { true  }   // strictly lower start wins
    else                    { false }   // strictly higher start, AND exact equality
```

Equality is folded into the `false` arm and nothing further is consulted. Write it
as the single strict `<` and the ladder is automatic; write it as `start.z <= end.z`,
or as "`start` wins unless it is strictly higher", and every tied seed comes out
complemented.

**(iv) When (i) becomes observable — the cancellation, and the two ways it fails.**
The seed end of (i) is invisible on generic geometry because of a cancellation; it
becomes observable when that cancellation fails, which happens by a **tie** (iii) or
by a **`z`-twist** along the run. The twist mode has nothing to do with (iii) — it is
purely geometric — so both are stated below.

For an edge with ends `X` and `Y`, let `s_X` be the compare taken at
`X` and `s_Y` the compare taken at `Y`. Seeding at `X` gives `X`'s owner the bit
`s_X` and — one same-edge hop, one parity flip (A.3) — gives `Y`'s owner `¬s_X`.
Seeding at `Y` gives `Y`'s owner `s_Y` and `X`'s owner `¬s_Y`. **The two seedings
agree exactly when `s_X = ¬s_Y`.**

Generically they do, and A.0's *Feed order* paragraph is why: the two ends' rings
wind oppositely as seen along the edge, so `X`'s owner and `Y`'s **successor** sit on
the *same* physical flank, and `Y`'s compare reads the same physical pair of flanks
with the two roles exchanged. Name the flanks `P` and `Q`; then

```
s_X = (z of P at X)  <  (z of Q at X)      "P is the low flank at X"
s_Y = (z of Q at Y)  <  (z of P at Y)      "Q is the low flank at Y"
```

Substituting, `s_X = ¬s_Y` holds **exactly** when

```
(z of P at X)  <  (z of Q at X)      ==      (z of P at Y)  ≤  (z of Q at Y)
```

— note the asymmetry: **strict** `<` on the left, **non-strict** `≤` on the right.
That is (iii)'s folding of equality into the `false` arm showing through, and it is
the entire reason a tie behaves differently depending on *which* end carries it.

A convenient **sufficient** condition — the one to carry as the mental picture — is
that each end has a **strict** low flank *and* it is the **same physical flank** at
both ends. It is emphatically **not** necessary: the `≤` arm makes a tie at `Y`
harmless whenever `P` is strictly the low flank at `X`. The sufficient condition can
fail in two ways, and only the first of them always breaks agreement:

- **A `z`-twist along the edge** — flank `P` lower at `X` but flank `Q` lower at `Y`.
  Then `s_X = s_Y` and the two seedings give the run *opposite* absolute handedness.
  Nothing forbids such an edge; it just needs the run to roll about its own axis
  relative to world `z`.
- **A tie** — at a tied end the compare returns `false` by (iii) rather than "the
  opposite of the other end". This is the case that bites at axis-aligned corners,
  and it splits by *how many* ends tie:
  - **Tied at both ends.** `s_X = s_Y = false`, so `s_X ≠ ¬s_Y` unconditionally:
    complementarity **always** breaks and the seed end is fully decisive, with no
    geometric cue available to recover it. This is `e_z` in (vi).
  - **Tied at exactly one end** — say at `Y`, so `s_Y = false` and agreement now
    demands `s_X = true`, i.e. that the strict low flank at `X` is `X`'s **own
    owner** flank `P`. Two sub-cases, and only one of them breaks:
    - low flank at `X` is `Q` — the **tied end's owner** flank. Then `s_X = false`,
      complementarity breaks, and the seed end is decisive.
    - low flank at `X` is `P` — `X`'s own owner flank. Then `s_X = true = ¬s_Y` and
      the two seedings **still agree**, tie notwithstanding. A single tied end is
      not on its own enough to make the seed end observable.

Where the exact `<`/`≤` condition above holds — which includes the non-breaking half
of the single-tie case — an implementation may take the compare at whichever end it
likes (remembering the parity flip) and land the reference's answer. Where it does not
hold — the `z`-twist, the both-ends tie, and the breaking half of the single tie — it
must take the compare at the stored-first-endpoint end.

**The same argument on a run of several edges.** The two-end statement above is the
`distance = 1` case; a run of `n` edge-ends generalises it directly, and the bridging
step is A.0's *Feed order* paragraph **in both of its bullets**. The same-edge hop
swaps which physical flank the ring calls `start`; so does the cross-vertex step. So
carry a flank label `P`/`Q` along the run through *both* step kinds, and at every
edge-end the ring's `start` sits on `P` when the walk distance from the reference
node is even and on `Q` when it is odd — exactly the alternation A.3's parity
compensates for. Seeding at node `m` instead of node `n` therefore agrees everywhere
**iff** `s_m XOR s_n` equals the parity of the walk distance between them. Quantifying
that over all pairs collapses to a single per-run criterion:

> **The criterion.** Fix any one edge-end of the run as the parity reference and give
> every edge-end the bit
>
> ```
> c(edge-end)  =  s(edge-end)  XOR  (walk distance from the reference, mod 2)
> ```
>
> The run's absolute handedness is independent of the seed end **iff all the `c`
> agree**. (The choice of reference complements every `c` at once, so "all agree" is
> reference-free.)

The two ingredients read geometrically, and the asymmetry between them is (iii) again:

- a **strict** edge-end contributes `c = 1` when the carried flank `P` is its low
  flank and `c = 0` when `Q` is — **independent of its parity**. Parity swaps which
  flank the ring calls `start`, and the compare's answer swaps with it, so the two
  cancel. This is A.0's cancellation, restated per edge-end.
- a **tied** edge-end contributes `c = ` **its own walk parity**. Equality folds to
  `false` under (iii) whichever flank is called `start`, so nothing geometric survives
  to cancel the parity, and the parity comes through raw.

So the failure and success modes are:

- Every end strict with the **same carried flank** low throughout ⇒ all `c` equal ⇒
  independent. This is the generic case, and it is *sufficient, not necessary*.
- A low-flank **crossover** between two strict ends puts a `1` beside a `0` and
  **always** breaks independence.
- A **tie** breaks it only when its parity disagrees with the `c` the rest of the run
  already carries (the strict ends' common value, where the run has strict ends). A
  lone tie is therefore *compatible* with independence — which is exactly the
  `distance = 1` "tied at exactly one end, low flank at `X` is `P`" sub-case above.
- Two tied ends an **odd** walk distance apart can never agree: their `c`s are their
  parities, which differ by construction. A beveled edge tied at *both* its ends is
  the `distance = 1` instance of this, which is why that sub-case breaks
  unconditionally.

Note this is a criterion on *every* edge-end, not just the ones a particular seeding
happens to consult; and note that it does not weaken with run length — see A.2's
"Which edge-end seeds" bullet.

**(v) When ties actually fire — the condition, stated at boundvert level.** The tie
is **not** a property of the edge's direction. It is a property of two placed
boundverts, and the exact condition is:

```
tie at this end   ⟺   B_k.z == B_(k+1).z
```

— the seed sector's owner and its immediate ring successor, **as placed** by (ii)'s
two routes (§7.5/§7.5.1 at a terminal, §7.6.2 at a junction, after §7.6.4). Nothing
else enters it. Read the condition at that level and both directions of the
"`z`-parallel edge" shorthand come out right; read the shorthand as the rule and both
directions fail.

The **canonical instance** — worth keeping as the mental picture, and the one (vi)
exercises — is a **`z`-parallel beveled edge at uniform offset on an axis-aligned
box**. There the sector's two corners really do land in a constant-`z` slice, so the
compare ties at **both** ends, both return `false`, and by (iv)'s both-ends sub-case
the two ends' owners are forced to carry *opposite* bits: the seed end is fully
decisive, with no geometric cue available to recover it.

But that instance is neither necessary nor sufficient:

- **Not necessary — ties fire without any `z`-parallel edge.** A **ridge** edge whose
  two flanking faces are mirror images of each other about the vertical puts its two
  meets at equal height regardless of which way the ridge runs; and a mesh lying
  **flat in `z`** (every boundvert at one height) ties at *every* sector of *every*
  edge, again with no edge parallel to `z`. A reader who checks only "does this mesh
  have a `z`-parallel edge?" and concludes it is safe will be wrong on both.
- **Not sufficient — a `z`-parallel edge can fail to tie.** The two flanking meets
  are only guaranteed to share a height when the junction is regular enough for the
  offset-line construction to place them symmetrically about the edge. At an
  **irregular junction** — unequal face angles, differing per-edge offsets, a partial
  bevel — §7.6.2's pairwise meets can land at different `z` on the two flanks of a
  perfectly `z`-parallel edge, and the compare comes out **strict**. Per-element
  weights do the same thing on purpose: [W] (§8.7) scales the offset per edge/vertex,
  so two flanks of one `z`-parallel edge can be pushed to different heights.

Axis-aligned test meshes hit the canonical instance constantly, which is why the rule
looks like a formality on organic geometry and is load-bearing on a cube. But the
predicate to reason with — and the one to assert on in a test — is the
boundvert-level equality above, not the edge direction.

**(vi) Worked example — the mutually-orthogonal cube corner, all three sectors.**
This is the fixture the rule has to reproduce, worked end to end.

*Input.* The unit-half-extent axis-aligned box with corner `V = (1, −1, −1)`; all
three edges at `V` beveled, `offset = 0.25`, `affect = Edges`, an asymmetric custom
profile. Name the three spokes by the axis each runs along, out of `V`:

```
  e_x : V → (−1, −1, −1)      runs along −x
  e_y : V → ( 1,  1, −1)      runs along +y
  e_z : V → ( 1, −1,  1)      runs along +z
```

*Ring at `V`.* Three boundverts, one per face at the corner, each the meet of the two
beveled offsets in that face:

[![At the cube corner V, B₀ and B₂ sit at equal height on either side of e_z. B₁ lies between e_x and e_y.](../../assets/illustrations/bevel-cube-ring-light.webp)](../../assets/illustrations/bevel-cube-ring-light.webp)

*Before shows the first 0.5 units of each spoke from V. The three
unlabelled end dots mark the crop. After keeps those reference
marks and adds the three boundverts at offset 0.25, before the cap
is built. B₀ and B₂ share `z = −0.75` across `e_z`. B₁ has `z = −1`.*

<details markdown>
<summary>Text diagram</summary>

```
  B₀ = (0.75, −1,    −0.75)   in the  y = −1  face   (between e_x and e_z)
  B₁ = (0.75, −0.75, −1   )   in the  z = −1  face   (between e_x and e_y)
  B₂ = (1,    −0.75, −0.75)   in the  x = 1   face   (between e_y and e_z)
```

</details>

In §7.6.2's canonical sense the ring runs `B₀ → B₁ → B₂ → B₀`, so by §8.2.2.1 the
three sectors and their owners are

| Sector (`start → end`) | Crosses | Owner `B_k` |
|---|---|---|
| `B₀ → B₁` | `e_x` | `B₀` |
| `B₁ → B₂` | `e_y` | `B₁` |
| `B₂ → B₀` | `e_z` | `B₂` |

*Run decomposition (A.1, A.4).* At `V` the three spokes are mutually orthogonal, so
arriving along any one of them both other spokes give `dot = 0` — not strictly
positive, hence **not candidates at all** (A.1's property 1). No continuation. At the
far end of each spoke the beveled valence is `1`, so no continuation there either.
The result is **three separate runs**, one per edge, each of exactly two edge-ends,
each with its **own** A.2 seed determination (A.4). No parity relates any two of
them; only (i)–(iii) fix their three absolute bits.

*Seed ends (i).* For the box assembled face-by-face in the order
`z = −1`, `x = −1`, `z = +1`, `x = +1`, `y = +1`, `y = −1`, with the `z = −1` face
listed from `V` as its `v₀`, the `x = 1` face listed from `(1, −1, 1)` as its `v₀`
(both needed — the first fixes `e_x` and `e_y`, the second fixes `e_z`), and each face
recording its closing spoke in (i)'s direction `v_last → v_first`, the three spokes
are first minted as:

```
  e_y : the CLOSING spoke of the z = −1 face,  minted (1,1,−1) → V
                                              →  first endpoint = (1, 1, −1)   (the FAR end)
  e_x : that face's first LEADING edge,        minted V → (−1,−1,−1)
                                              →  first endpoint = V
  e_z : the x = 1 face's first leading edge,   minted (1,−1,1) → V
                                              →  first endpoint = (1, −1, 1)   (the FAR end)
```

So only `e_x` seeds at `V`. That is the whole subtlety of this fixture. (Later faces
find all three edges already minted and leave their stored endpoints alone.)

*The three determinations.* For `e_y` and `e_z` the seed sector sits at the far end,
whose owner is on the flank **opposite** the one `V`'s owner sits on — the flank swap
of A.0's *Feed order* first bullet, read through (iv). Note that **both** far ends here
are of beveled valence 1, so it is the *terminal* form of that swap being used; see
[the terminal carve-out](#same-edge-swap-at-terminals), and in particular its second
paragraph if your terminal ring labels come from radial rather than disk order. With
that, no second ring has to be re-derived:

- `e_y`'s owner at `V` is `B₁`, in the `z = −1` face ⇒ at the far end `(1, 1, −1)`
  the owner is the `x = 1` corner `(1, 1, −0.75)` and its successor the `z = −1`
  corner `(0.75, 1, −1)`.
- `e_z`'s owner at `V` is `B₂`, in the `x = 1` face ⇒ at the far end `(1, −1, 1)` the
  owner is the `y = −1` corner `(0.75, −1, 1)` and its successor the `x = 1` corner
  `(1, −0.75, 1)`.

| Run | Seed end | Seed sector `start → end` | `start.z` vs `end.z` | seed bit | Hops back to `V` | `is_start_side` at `V` | `reverse` at `V` |
|---|---|---|---|---|---|---|---|
| `e_x` | `V` | `B₀ → B₁` | `−0.75 < −1` → **no** | `false` | 0 | `B₀ = false` | `B₀ = true` |
| `e_y` | `(1, 1, −1)` | `(1, 1, −0.75) → (0.75, 1, −1)` | `−0.75 < −1` → **no** | `false` | 1 | `B₁ = true` | `B₁ = false` |
| `e_z` | `(1, −1, 1)` | `(0.75, −1, 1) → (1, −0.75, 1)` | `1 < 1` → **no (exact tie)** | `false` | 1 | `B₂ = true` | `B₂ = false` |

**Predicted answer: `is_start_side` = `false / true / true` over `B₀ / B₁ / B₂`,
i.e. `reverse` = `true / false / false`.** That is what the reference produces, and
it is what makes the reference's corner cap **not** three-fold symmetric about the
corner diagonal: one sector's shape-start leans one way and the other two lean the
other.

An implementation that hands the whole corner a single **uniform** bit therefore
cannot land all three, but *which* ones it lands depends on the constant it picked,
and the two choices are not symmetric — the reference vector is `2:1`, not `3:0`:

- uniform `reverse = true` matches `B₀` only, so it lands **`e_x`** and mirrors
  `e_y` and `e_z`. (This is the measured case.)
- uniform `reverse = false` matches `B₁` and `B₂`, so it lands **`e_y` and `e_z`**
  and mirrors `e_x` alone.

Either way at least one sector comes out mirrored — the classic `0.375` vs `0.625`
chord-fraction swap, showing up at the cap seed as a displacement of order `10⁻²`.
Do **not** carry away "the uniform rule gets `e_x` right and the other two wrong":
that describes one of the two constants. What generalises is only that a uniform bit
cannot reproduce a non-uniform vector, so it mirrors whichever sectors disagree with
whatever constant it chose.

*Why the naive reading fails, precisely.* Take all three compares at `V` instead —
the tempting shortcut, since all three sectors are right there:

| Sector | compare at `V` | seed bit | `reverse` | vs reference |
|---|---|---|---|---|
| `B₀ → B₁` (`e_x`) | `−0.75 < −1` → no | `false` | `true` | ✓ |
| `B₁ → B₂` (`e_y`) | `−1 < −0.75` → yes | `true` | `false` | ✓ |
| `B₂ → B₀` (`e_z`) | `−0.75 < −0.75` → **tie, no** | `false` | `true` | ✗ **mirrored** |

Two of three land, and the one that misses is `e_z` — the spoke running **parallel to
world `z`**, whose sector at `V` is the constant-`z` slice of (v). Its far-end sector
is a constant-`z` slice too (`z = 1` at both corners), so the compare ties *there* as
well; both ties answer `false`, the same-edge parity flips one of them, and the two
ends' owners end up with opposite bits. The reference seeds `e_z` at its far end, so
`V`'s owner `B₂` takes the flipped value `true`. Reading at `V` takes the unflipped
`false`, and mirrors that sector. There is no way to patch this from `V`-local
geometry — at `V` the compare has genuinely no information — which is why (i) has to
be stated as a structural convention rather than derived.

*What a reproduction needs, in order.* Ring per §7.6.2 — on this fixture the tie
makes the rotational sense genuinely observable, per the
[ring-sense exception box](#regime-a-ring-sense-exception); owner and successor per
§8.2.2.1; run decomposition per A.1/A.4; seed end per (i); compare per (ii)/(iii);
propagate per A.3. Skip (i) and this fixture reports two thirds of its sectors
correct, which is worse than reporting none — it looks like a rounding problem.

**A.3 — propagation is a parity (fully derivable).** Given the seed bit, every
other sector in the run is determined: it presents the **same physical flank**.
Under this document's `start`/`end` labelling that reads

```
is_start_side(node) = seed_bit  XOR  (number of walk steps from seed to node, mod 2)
```

The parity flips on **both** step kinds — per A.0's *Feed order* paragraph, a
same-edge hop and a cross-vertex step each swap which physical flank the ring calls
`start`, so each contributes one flip. For an implementation whose feed does not
alternate, the operative rule is simpler: **assign the same physical flank to every
edge in the run**, then read off each sector's own `reverse` from *its* local feed
order (A.0, *Feed order*). Either way the *relative* orientation of any two sectors
in one run is the parity of the walk distance between them, and depends on nothing
outside this document.

**A.4 — across a divergent junction, branches are *separate* runs.** This is the
point most easily got wrong. At a genuine multi-edge junction the walk continues
**only** into the near-collinear branch that wins the A.1 contest; every *other*
beveled edge at that vertex is left unvisited and is later **seeded as its own fresh
run**, with its **own** A.2 determination. Therefore:

- Two beveled edges that continue through a junction near-straight (or meet at a
  beveled-valence-2 weld, A.5) are in the **same** run ⇒ their relative orientation
  is **derivable** (parity), and an asymmetric bulge leans the *same* physical way
  on both.
- Two beveled edges that branch apart at a junction (non-collinear, folded back past
  a right angle, or a near-tie the margin test rejects) are in **different** runs ⇒
  their relative orientation is set by **two independent** A.2 determinations, read
  off two different seed sectors' `z` compares, and is **not** parity-derivable from
  one another.

So the parity argument holds **within** a run; **between** runs meeting at a junction
the two anchors are independent. An implementation reproduces the reference by (i)
reproducing the directed walk, its visited-marking and its seed sweep exactly as A.1
prescribes — which is what fixes run membership, including in the asymmetric case —
and (ii) taking each run's seed bit from A.2.

**A.5 — the weld is not special.** A "weld" (§8.3.0.3) at a beveled-valence-2
junction vertex is precisely the A.1 beveled-valence-2 cross-vertex step (taken
unconditionally): the two beveled edges it joins are in the *same* run, and their two
profiles are consistently oriented by the A.3 parity with **no** weld-specific
reversal. The welded chain concatenates the two owners' arcs; each arc carries its
own owner's `reverse`. There is no separate handedness decision at the weld.

**A.6 — the site-specific twist is the miter override, and it is the only one.**
Junction-sector and weld chain builders consume `reverse` exactly as A.3 assigns
it. **Miters are the one exception:** an *active* miter boundvert bypasses the
orientation decision entirely. Concretely, when the profile is custom, a boundvert
that is a miter **arc start** or **patch start** always samples **forward**
(`reverse = false`) from the *miter* profile spacing, and the walk's mark on it is
ignored. Which corners those are:

- **Outer miter** (`miter_outer = ARC` or `PATCH`, at a reflex `s ≥ 3` sector **that
  is past §8.9.1's firing margin** — the reported `216°` five-fan is inert, so no
  tag and no override; and per §8.9.1 that is not a threshold on the
  span, since a `210°` fan *does* fire): its lead boundvert is an arc/patch start ⇒ overridden,
  `reverse = false`, miter spacing.
- **Inner miter** when `miter_inner ≠ SHARP` (i.e. `ARC`): its boundvert is an arc
  start ⇒ overridden, `reverse = false`, miter spacing.
- **Sharp inner corner** (`miter_inner = SHARP`, the default) is **not** a miter
  start — it is an ordinary **non-reflex** sector and takes the normal A.3 `reverse`.

So the **inner**-miter and **outer**-miter fill chains do not participate in the
parity walk's *output*; they always feed forward from their own (miter) spacing. Only
ordinary junction sectors, sharp inner corners, and welds read `reverse` from the
walk. Note the asymmetry in how many of each a ring can carry: at most one outer
miter, but **any number** of inner miters (§8.9.3's classification, §8.9's
postcondition) — so a single ring can have several overridden owners. (See §8.9 for
the miter constructions themselves.)

**A.7 — worked example: a `T`-junction that mixes both cases.**

*The fixture, in full.* Eight vertices, three faces, beveled at `offset = 0.25`,
`segments = 2`, `vmesh_method = ADJ` (nothing in the arithmetic below depends on
the vmesh method, but the measured numbers were taken with it). In plan (looking
down `−z`):

[![On the folded tee, E_L and E_R form one run through A, O and B. E_T from O to C forms the other.](../../assets/illustrations/bevel-tee-runs-light.webp)](../../assets/illustrations/bevel-tee-runs-light.webp)

*Both oblique views show the same input mesh. The pentagon `F_low`
rises 45° from A–O–B to R and S. Before marks all three selected
edges with heavy strokes. After the continuation test, the heavy
strokes trace one run along `E_L` and `E_R`. The lighter branch
`E_T` between the flat quads still receives a bevel as a separate
run. Expand Text diagram for the plan.*

<details markdown>
<summary>Text diagram</summary>

```
        P(−1,1,0)      C(0,1,0)       Q(1,1,0)
           +--------------+--------------+
           |              |              |
           |    F_ul      |E_T   F_ur    |     F_ul, F_ur lie in z = 0
           |              |              |
  A(−1,0,0)+----E_L-------+O(0,0,0)-E_R--+B(1,0,0)   <- the fold line
           |                             |
           |            F_low            |     F_low lies in z = −y,
           |                             |     tilted 45° upward
           +-----------------------------+
       R(−1,−1,1)                     S(1,−1,1)
```

</details>

The four outer corners are lettered `P`, `Q`, `R`, `S` so that no vertex letter
collides with an edge name (`E_L`, `E_R`, `E_T`) or a face name (`F_low`,
`F_ul`, `F_ur`). Against the `folded_tee_junction` fixture's own `0..7` indexing
the letters map `A = 0`, `O = 1`, `B = 2`, `C = 3`, `P = 4`, `Q = 5`, `R = 6`,
`S = 7`.

Three faces, wound CCW as drawn: `F_low = (R, S, B, O, A)`, the pentagon over
`y ≤ 0`, planar in the tilted plane `z = −y`; `F_ul = (A, O, C, P)` and
`F_ur = (O, B, Q, C)`, both flat in `z = 0`. The three beveled edges are the
interior ones — `E_L = A–O`, `E_R = O–B`, `E_T = O–C` — each shared by exactly two
of those faces. `O` has beveled valence `3`; `A`, `B` and `C` each have beveled
valence `1` (their other two edges are unbeveled boundary edges), so they are the
run terminals. "Flank" is concrete here: the two flanks of the `±x` run are the
`−y` side (into `F_low`) and the `+y` side (into the upper faces).

> **Why the lower region is folded — do not build this fixture flat.** `E_L` and
> `E_R` are `135°` creases between the tilted `F_low` and the flat upper faces, and
> that fold is load-bearing. Lay all three faces in one plane and every beveled edge
> becomes a `180°` seam, which costs the fixture its observable — but **not** by the
> shortcut "a `180°` seam gives a straight chord". §8.2.2.1 is explicit that initial
> collinearity of `start`, `mid`, `end` triggers **tier 1** unconditionally and never
> collapse directly; reading it the other way makes every planar corner emit straight
> chords where a curved profile is required. Route the argument through the tiers
> instead, and note that the flat variant fails them *twice over*:
>
> - **At a terminal whose two legs are collinear** — which is what flattening makes of
>   `A` and `B`, and is already true of `C`. The cross-section starts collinear, so
>   tier 1 fires and puts `mid` at the terminal vertex itself. Tier 2's gate does not
>   open (a terminal's two flanking edges are unbeveled legs), so the re-derived
>   triangle is tested as-is — and with collinear legs the terminal vertex lies **on**
>   the chord (at flattened `A` the legs are the `+y` and `−y` rays; §8.2.2.1 names
>   collinear legs as exactly the condition that defeats the
>   tier-1 rescue). So tier 3 is reached, the profile is flagged linear, and the
>   interior sample is the even straight subdivision: measured on the flat variant,
>   `A`'s cross-section comes out `(−1,−0.25,0)`, `(−1,0,0)`, `(−1,0.25,0)` — the
>   sample exactly at the chord **midpoint**, identical under either feed order.
> - **At the junction cross-section of a seam whose two disk neighbours are beveled**
>   (`E_T` at `O`). Here tier 2's gate *does* open — both disk-neighbour edge-halves of
>   `E_T` at `O` are beveled and `s = 3` — but the two neighbour directions are `−x`
>   and `+x`, i.e. **anti-parallel**, so the meet fails and *that* failure is what
>   yields tier 3. Same collapse, different route.
>
> With every cross-section collapsed to a straight chord the handedness has no
> observable at all, and a flat fixture "passes" any orientation rule whatsoever.
> `E_T` in *this* fixture is still such a flat seam — both upper faces lie in `z = 0`,
> so it collapses at `O` by the second bullet and at `C` by the first.
>
> **That collapse is load-bearing for the whole-mesh mirror assertion, not just a
> convenience.** The branch lies *in* the mirror plane, so `E_T`'s sector at `O` runs
> between `(−0.25, 0.25, 0)` and `(+0.25, 0.25, 0)` — a **self-mirrored** sector whose
> own two corners exchange under the reflection. A *curved* asymmetric profile on such
> a sector would put its interior sample at fraction `0.375` from one corner and
> `0.625` from the other, i.e. **off** the mirror plane, and an assertion applied to
> *every* output vertex would fail for reasons that have nothing to do with the `±x`
> walk. What prevents that today is exactly the second bullet's tier-3 collapse: the
> branch's sample lands at the chord midpoint, which is on the plane. So a test may
> assert mirror symmetry over the whole vertex set — branch included — **only while
> `E_T` stays flat**.
>
> Leaving it flat is a deliberate design choice, not a forced one, but the alternative
> costs more than it first appears. Lifting `C` to `z = h` would tilt `F_ul` and
> `F_ur` into mirror-image normals and make `E_T` a genuine ridge crease; the *input*
> mesh would remain `x`-mirror-symmetric, but the beveled **output** would not — the
> branch's now-curved self-mirrored cross-section breaks the global assertion by the
> paragraph above — and it would additionally change the faces flanking `E_L` and
> `E_R`, perturbing the very `±x` cross-sections the measurement reads. `E_T` is left
> flat so the run being measured stays a clean `135°` fold and the branch contributes
> no asymmetry of its own; it still contests at `O` and still gets beveled, it simply
> carries no observable of its own. Measure on the `±x` run.

Profile: the asymmetric control net `(1, 0) → (0.5, 0.25) → (0, 1)` at
`segments = 2`, so each sector has exactly **one** interior rim sample. Its cell
coordinate is `(u, v) = (0.25, 0.5)` fed forward and the diagonal reflection
`(0.5, 0.25)` fed mirrored — two distinctly different 3-D points (on the flat-chord
reading of §8.6.3.1(6)'s opening, chord fractions `0.375` and `0.625`). That single
displacement is the whole observable.

*Run decomposition (A.1).* At `O` three beveled edges meet, so the contest runs.
Arriving along `E_L` (direction into `O` is `+x`), the candidates are `E_R` (out of
`O` is `+x`, dot `= 1`) and `E_T` (out of `O` is `+y`, dot `= 0` — not strictly
positive, so **not a candidate**). Hence `winner = 1`, `second = 0`, and
`|1 − 0| = 1 > 1 − cos 10°`: the contest **accepts** and the walk continues
`E_L → E_R`. The relation is *mutual* here — arriving along `E_R` (direction into
`O` is `−x`), `E_L` gives dot `1` and `E_T` gives `0`, same result — so A.1's
order-dependence hazard does not bite on this fixture and the decomposition is
independent of the sweep order. Arriving along `E_T` (direction into `O` is `−y`),
**both** `E_L` and `E_R` give dot `0`: no positive candidate at all, so there is no
continuation, and the branch never links to the run. Two runs result:

| Run | Seed | Edge-ends, in walk order | Steps from seed | `is_start_side` |
|---|---|---|---|---|
| 1 (the `±x` run) | `E_L@A` | `E_L@A`, `E_L@O`, `E_R@O`, `E_R@B` | `0, 1, 2, 3` → parity `0, 1, 0, 1` | `s₁, ¬s₁, s₁, ¬s₁` |
| 2 (the branch) | `E_T@O` | `E_T@O`, `E_T@C` | `0, 1` → parity `0, 1` | `s₂, ¬s₂` |

`s₁` and `s₂` are the two runs' seed bits, each computed by A.2's `z` compare at its
*own* seed sector; nothing in the *relative* argument below depends on their values.
(The seed *edge-end* shown in each row is the one a mesh-order sweep happens to reach
first; run *membership* is insensitive to that here because the relation is mutual.
The run's *absolute* bit is insensitive to it too on this fixture — but for the
A.2.1(iv) reason, not automatically. Run 1 has **four** edge-ends, not two, so the
applicable form is A.2.1(iv)'s multi-edge paragraph rather than its two-end opening:
the flank label is carried across the cross-vertex step at `O` exactly as it is
across a same-edge hop (A.0's *Feed order*, **both** bullets), so "the same physical
flank at both ends of an edge" generalises to "the same carried flank at all four
edge-ends of the run". It holds here: every edge-end of the `±x` run has its
`F_low`-flank corner at `z ≈ +0.176777` and its upper-flank corner at `z = 0`, so
each has a **strict** low flank and it is the **same** carried flank throughout —
every `c` equals the same value, and by A.2.1(iv)'s criterion any seed end gives the
same physical answer. No tie, no `z`-twist.)

*What it would take to make the seed end decisive here.* Perturbing the fold so that
edge-ends come out **tied** — their two flanking corners at equal height, the
boundvert-level condition of A.2.1(v), of which "align an edge with `z`" is only the
canonical instance — can cost the run that independence, but it does **not** follow
from *one* tie. By A.2.1(iv)'s `c = s XOR parity` criterion a lone tie is harmless
whenever its parity happens to match the `c` the strict ends already carry. What makes
it decisive is the *shape* of the perturbation: make the fold a **symmetric ridge** —
both flanking faces sloping away at equal angle, mirror images about the vertical plane
through the run, the same shape A.2.1(v) cites as the "ties with no `z`-parallel edge"
case — and §7.6.2's meets land at equal height at **every** edge-end of the run at
once. Four tied ends contribute `c = ` their own parities, `0, 1, 0, 1`, which cannot
all agree; the criterion fails, and A.2.1(i)'s seed end becomes decisive for the whole
run.

*The seed bit `s₁`, worked numerically — a self-check on A.2's inequality.* The
relative argument does not need `s₁`, but an implementer does need to know which way
A.2's `<` points, and this fixture settles it in two lines. Run 1's seed sector is
`E_L@A`, whose ring at the terminal has exactly two corners, one on each unbeveled
leg of `A`. (§7.5.1's two terminal meets are deliberately **not** mirror images:
only the disk-order-*first* leg's strip vert is guaranteed to land on its own leg;
the other lands on `E`'s offset line and, at a non-planar terminal, *off* its leg.
At *this* terminal the exception does not bite — each leg is coplanar with `E_L`
inside its own face, so the two constructions coincide and both corners do land on
their legs.)

```text
  on the +y leg  A→P  (in z = 0):        (−1,  0.25,      0      )   z = 0
  on the fold leg A→R (in z = −y):       (−1, −0.176777,  0.176777)   z = 0.25/√2
```

A.2 reads `is_start_side(start) = (start.z < end.z)` over exactly this pair, so —
whichever of the two the ring happens to call `start` — the bit resolves to "**the
lower-`z` corner is the shape-start side**": if `start` is the `z = 0` corner then
`0 < 0.176777` is true, `s₁ = true`, `reverse = false`, and the shape-start ties to
`start`; if `start` is the fold-leg corner then `0.176777 < 0` is false, `s₁ = false`,
`reverse = true`, and the shape-start ties to `end` — the `z = 0` corner again. The
inequality's *direction* is therefore checkable against a measurement, and it checks
out: BMesh puts `A`'s single interior rim sample at `(−1, 0.099112, 0.088388)`, whose
**foot on the chord** — its perpendicular projection, which is what "chord fraction"
means throughout this subsection — is at fraction `0.375` from the `z = 0` corner and
`0.625` from the fold-leg corner. (The sample itself is not *on* the chord: it stands
`0.0239` off it, which is the profile's bulge. Evaluating `start + 0.375·(end − start)`
gives the foot `(−1, 0.089959, 0.066291)`, not the sample.) So the shape-start does tie
to the lower-`z` corner. Reverse the inequality and every rim sample in the run swaps
to the complementary fraction.

*What is derivable.* Within run 1 the two junction sectors that actually meet at `O`
are `E_L@O` (parity 1) and `E_R@O` (parity 0) — **opposite** parities, i.e. opposite
`is_start_side` bits. That opposite-bit pair is exactly what keeps the *same physical
flank* as the shape-start across the crossing: per A.0's *Feed order* paragraph, the
ring's leading corner for `E_L`'s sector at `O` and the ring's leading corner for
`E_R`'s sector at `O` sit on **opposite** flanks of the `±x` strip, so the bit has to
flip to compensate. Concretely: whichever way run 1's seed bit falls, if `E_L@O`'s
interior sample leans toward the `+y` flank then `E_R@O`'s leans toward `+y` too.
The two cross-sections meeting at `O` present **matching** flanks — one physical
orientation for the whole run — and their rim samples land at corresponding positions,
not mirrored ones. An implementation that mis-parities the walk — most plainly, one
that hands the whole run a single uniform bit — feeds `E_R@O` the diagonal-reflected
cell coordinate `(0.5, 0.25)` where the reference feeds `(0.25, 0.5)` (measured from
the same physical corner) and the junction visibly kinks.

*The same statement, as something a test can measure.* This fixture is
**mirror-symmetric in `x`**: the reflection swaps `E_L` with `E_R`, swaps terminals
`A` and `B`, swaps `F_ul` with `F_ur` and the two folded-up corners `R` and `S`, and
fixes `O`, `C` and the branch. A reflection is orientation-reversing, so it carries a
sector's ring `start` corner onto its image sector's **`end`** — which means the
beveled result comes out `x`-mirror-symmetric **exactly when** the paired sectors
carry *opposite* bits. Run 1's pairs do (`E_L@A` ↔ `E_R@B`: steps 0 and 3, hence
parities 0 and 1; `E_L@O` ↔ `E_R@O`: steps 1 and 2, hence parities 1 and 0), so the
`±x` half of the output *is* mirror-symmetric — and a build that gave the whole run
one uniform bit would break that symmetry by the full mirror displacement of the rim
sample. That is the load-bearing assertion, and it needs no way to read a bit back
out.

*What that assertion discriminates — and what it is structurally blind to.* Be
precise about its reach, because a mirror-symmetric fixture is a weaker discriminator
than it first looks:

- **It catches** any orientation rule that is **not mirror-covariant** — above all the
  uniform-per-run bit (one bit for the whole run, no parity flip), which mirrors one
  arm against the other and displaces a terminal rim sample by the full chord-fraction
  swap; and equally any parity slip that leaves the two mirror-paired edge-ends
  carrying the *same* bit.
- **It is blind to** any per-sector rule that is *itself* mirror-covariant, because
  the reflection then transforms the rule's output exactly as it transforms the walk's.
  The retracted per-sector `z` compare is the concrete case: `z` is mirror-invariant
  while the reflection swaps `start` and `end`, so on this fixture — where every
  edge-end of the `±x` run has its `F_low`-flank corner at `z ≈ +0.176777` and its
  upper-flank corner at `z = 0` — the local compare flips exactly when the ring's
  `start` swaps flanks, i.e. it agrees with the walk at **every** edge-end of run 1.
  The **symmetry assertion** cannot separate the two on *any* `x`-mirror-symmetric
  fixture, however the run is shaped.

Read that last claim narrowly: it is about the *assertion*, not about the class of
fixtures. A mirror-symmetric fixture can still expose a mirror-covariant per-sector
rule through a **different** observable. Take an `x`-symmetric fixture whose run
**twists in `z`** — the lower-`z` flank changing sides part-way along the run, which
nothing about mirror symmetry forbids. There the per-sector rule and the walk
genuinely disagree at some edge-ends, so a plain full-mesh canonical comparison
against the reference separates them, even though *both* outputs remain
mirror-symmetric and the symmetry assertion stays silent on both. Separating them
**by that assertion** is what needs a **non**-mirror-symmetric fixture plus
**absolute** position pins (a named rim-sample coordinate at a named terminal). The
symmetry assertion remains the right *first* pin — it is the one that catches the
failure that matters — but it should not be advertised as ruling out local rules in
general.

*What is **not** derivable from run 1.* The branch's orientation. `s₂` is settled by
a `z` compare at `E_T`'s own seed sector and has no relation to `s₁`; the through-run
`±x` orientation does **not** constrain `E_T`, because the walk never linked them.
This is the concrete proof that Regime A does **not** reduce to a single uniform
constant the way Regime B does: the two junction sectors `E_L@O` and `E_R@O` carry
*opposite* bits (so the junction is not uniform), yet their relative orientation is
fixed (so it is derivable) — while the branch that shares the very same junction
vertex sits on a *second, independent* determination.

*Non-uniformity, stated plainly.* If the whole junction took one uniform bit (the
Regime-B rule), `E_L@O` and `E_R@O` would share it and — since their leading corners
are on opposite flanks — one of the two would come out mirrored, kinking the run. The
parity XOR is precisely what a multi-edge run needs and a single-cap vertex bevel does
not. Regime B is uniform because a vertex-bevel cap has *no beveled edge to walk*;
Regime A alternates because it walks.

> **What an A/B test can and cannot see here.** A sector's resolved orientation is
> not directly observable — it shows up only in *where the rim samples land*. The
> derivable half of this section is therefore the part a test can state sharply: two
> same-run sectors must present **matching, not mirrored**, flanks, which on a
> mirror-symmetric fixture reduces to a single symmetry assertion on the output
> positions (above). The absolute per-run bit shows up only as which of the two
> mirror images the whole run settles into, and a test that fixes it is pinning a
> position, not a bit. Write the relative-flank assertion first; it is the one that
> catches the failure that matters (one flank of a junction mirrored against the
> other). Pair it with a **non-vacuity** check that the asymmetric control net
> actually displaces a rim sample off its chord midpoint — otherwise a flattened
> cross-section (see the fold caution above) satisfies the symmetry trivially.
>
> Then note what the symmetry assertion leaves **unpinned**: flipping the *whole*
> run's bit maps the output to itself, so A.2's absolute sense — the direction of its
> `<` — survives the assertion untouched, as does any mirror-covariant per-sector rule
> (previous paragraph). The only thing that pins the absolute bit is an **absolute
> rim-position assertion at one terminal**: fix the terminal's rim sample to a named
> chord fraction measured from a named flank (here, `0.375` from the `z = 0` corner at
> `A` — the numeric self-check above). That costs one extra assertion, is worth taking,
> and is what the paired scaffold adds alongside the symmetry pin.

**Regime B — vertex bevels: one uniform handedness, no walk.** When the beveled
element is a *vertex* (`affect = Vertices`), **no beveled edge carries any profile
at all.** Each boundvert is an offset point sitting *on* one of the vertex's
original edges, and each cap sector's profile rounds the **face-corner** between
two consecutive offset points — its cell's bulge `mid` comes from §8.2.2.1's
tier-1 / tier-2 rescue (the original vertex, or the meet of the two flanking
offset lines), *never* from a beveled edge's own line. There is therefore nothing
for the Regime-A walk to hop along or step across: it never runs, and every
profile keeps its **default** orientation.

That default is **one constant handedness shared by every sector of the cap**:

> **Vertex-bevel rule.** Every cap sector of a vertex bevel shares **one uniform
> handedness** — a single `is_start_side` bit applied identically to every sector,
> so a cap can never flip against itself sector-to-sector. There is **no** world
> `z`, **no** seed, and **no** per-sector decision of any kind. What is normative
> here is only that the bit is **uniform across the cap**. The *value* of that
> uniform bit is **not** universal: it is fixed by the rotational sense in which
> the implementation actually feeds each sector's `start`/`end` pair into the cell
> (see "Which uniform value" below), and only that implementation's A/B test can
> pin the concrete value.

The per-sector differences you *see* in a vertex-bevel cap's output come entirely
from each sector's own **cell frame** — which physical corners are its `start` /
`end` and where its bulge `mid` sits — not from any per-sector orientation bit.
Feeding the *same* uniform bit through three differently-oriented cells already
produces three different rim positions; re-deciding `reverse` per sector on top of
that is double-counting, and it is what corrupts the cap.

> **Which uniform value — and why it is not universal.** The uniform bit resolves
> to one of the two `reverse` values by the same rule that governs every cell in
> this document: `reverse` measures whether the implementation feeds a sector's
> `start`/`end` pair into the cell in the **same** rotational order this document's
> canonical convention assumes (step (5)'s forward swap, `reverse = false` ⇒
> shape-start on `B_k`) or in the **index-reversed mirror** of it. That canonical
> convention is **§7.6.2**'s disk-walk sense — derived from face winding, and the
> same sense §7.6.1's boundvert indexing uses — so an implementation that builds its
> cap ring per §7.6.2 is by construction on the canonical side; the mirror
> alternative is the §7.6.2 hazard (a ring chained in mesh-build order), not a second
> legal convention. (There is an open question here, recorded rather than resolved:
> the worked table below is computed under the canonical winding, yet the reference
> it was validated against carries the *complementary* cap bit — see
> `bmesh-parity/FOLLOWUPS.md` under the `bevel:custom_profile` runway.) An
> implementation whose per-sector feed matches the canonical order reproduces the
> worked table below directly with the canonical value; an implementation whose
> feed is the mirror of the canonical order requires the **complementary** value to
> land the *same* rim positions. Neither value is "the" vertex-bevel constant — the
> correct one is a property of the implementation's own ring construction, not of
> this document, and only its A/B test can pin it. The two are genuinely
> complementary: choosing the wrong one lands every cap sector on the mirrored
> chord fraction (`0.625` instead of `0.375`), the classic mirror symptom. This
> guide therefore fixes the *shape* of the rule (uniform bit, mirror-complementary
> pair) and computes the worked table under one stated winding; it deliberately
> does **not** assert which of the two values any particular implementation needs.

**The retracted rules, and the worked cap.** Two earlier characterisations are
**retracted**:

- The **world-`z` per-sector compare** (`reverse = (B_k.z ≥ B_(k+1).z)`), read off
  a sector's own two flanking boundverts. Wrong: a sector's own `z` carries no
  information about its handedness.
- The claim that the **Regime-A walk "lands all three cap sectors"** of a
  valence-3 vertex-bevel cap. Also wrong: that cap runs **no** walk (Regime B). It
  is not "an isolated beveled edge", nor three beveled edges reached at different
  step-counts — it has **no beveled edges** at all. The walk's machinery simply
  does not apply to it.

The worked example is a **vertex** bevel: corner `(1,-1,-1)`, `offset = 0.25`,
`segments = 2`, boundverts `4 (0.75,-1,-1)` (on the `−x` edge), `8 (1,-1,-0.75)`
(`+z` edge), `11 (1,-0.75,-1)` (`+y` edge), ring order `4 → 8 → 11`, three cap
sectors `(4,8)` across the `y = −1` face, `(8,11)` across `x = 1`, `(11,4)` across
`z = −1`. The table below is computed **under this document's canonical winding**:
each sector's `start`/`end` pair is fed **forward**, in the ring order shown,
exactly as step (5)'s swap writes it — which in this document's cell convention is
the `reverse = false` reading. (An implementation whose actual per-sector feed is
the index-reversed mirror of this order reproduces the *same* rim positions with
the complementary bit; see "Which uniform value" above. Which of the two a given
implementation needs is settled by its own ring construction and pinned by its A/B
test, not by this fixture.) Applying the uniform vertex-bevel rule to **all three**
sectors, each sector's single interior sample takes cell coordinate
`(u, v) = (0.25, 0.5)` (the profile control point `(0.5, 0.25)` under the plain
`(u, v) = (y, x)` swap), which through each sector's own cell map gives:

| Sector | Face | `start → end` | Rim mid (canonical winding) |
|---|---|---|---|
| `(4,8)`  | `y = −1` | `4 → 8`  | `(0.8125, −1, −0.875)` |
| `(8,11)` | `x = 1`  | `8 → 11` | `(1, −0.875, −0.8125)` |
| `(11,4)` | `z = −1` | `11 → 4` | `(0.875, −0.8125, −1)` |

These three positions are a **single orbit of the corner's three-fold rotational
symmetry** — the rotation that cycles the three edges `−x → +y → +z` and maps the
corner to itself. It sends `(0.8125, −1, −0.875) → (0.875, −0.8125, −1) →
(1, −0.875, −0.8125)` and back. A vertex bevel of this corner genuinely *is*
three-fold symmetric (nothing in the construction breaks it — the default
handedness is identical for every sector), so the three rim mids **must** form
this orbit. Any rule that assigns *different* `reverse` bits to different sectors
necessarily breaks the symmetry and lands at least one sector on the *mirrored*
chord fraction (`0.625` from `start` instead of `0.375`).

That is exactly how the retracted world-`z` compare fails. It reads `false` on
`(4,8)` (`−1 ≥ −0.75` is false — correct by luck), but `true` on `(8,11)`
(`−0.75 ≥ −1`) and `true` on `(11,4)` (`−1 ≥ −1`, the flat tie) — mirroring
**two** of the three sectors: `(8,11)`'s rim mid becomes the flipped
`(1, −0.8125, −0.875)` (the divergence from BMesh's `(1, −0.875, −0.8125)` that
first exposed the bug) and `(11,4)`'s becomes `(0.8125, −0.875, −1)`. Only `(4,8)`
survives. Earlier writeups caught only the `(8,11)` divergence because that sector
had a concrete reference value; the `(11,4)` mirror hides behind an **isoceles**
cell (its two legs `C→4` and `C→11` are both length `0.25`) and a **flat `z`
tie**, so it looks "resolved correctly" while being just as mirrored. The lesson
— and the reason two prior attempts failed here — is that a rule read off one
sector of a symmetric cap **over-generalises**: the cap is one symmetric object
and must be oriented uniformly, not sector-by-sector.

**Validated vs. extrapolated.** The **uniform-handedness** vertex-bevel rule — one
bit shared by the whole cap, no walk, no per-sector decision — is *validated*
directly against BMesh on the orthogonal valence-3 cube corner above (all three rim
positions, tabulated under the canonical winding). It *extrapolates* to
vertex-bevel caps of other valences and edge geometries on the single ground that
holds independently of this fixture: the uniform handedness is applied identically
to every sector — there is no per-boundvert quantity that could make it vary, so
whatever value an implementation's ring feed fixes for one sector is the value for
all of them. What does **not** extrapolate — and must not be asserted as fact — is
the concrete *value* of that bit for any particular implementation: it depends on
that implementation's own ring-feed order (whether it matches the canonical winding
or mirrors it) and is pinned by its A/B test, not by this fixture. The rule is
**not** extrapolated to any *edge*-bevel cap: an edge bevel of three edges meeting
at a vertex is Regime A (the walk runs, and its seed-plus-parity output is genuinely
non-uniform), a different construction that this section's Regime-A branch covers
and that the worked vertex-bevel cap must not be read as an instance of.

**Read `reverse` as an input to step (5), not a post-hoc fix.** Decide the regime
first (is a beveled *edge* carrying this profile?). In Regime A, walk the beveled
edge-ends into consistent-orientation runs (A.1), take **one** seed bit per run from
the seed sector's `z` compare (A.2) — at the end A.2.1(i) names, with A.2.1(ii)'s
exact strict `<` and A.2.1(iii)'s single-rung tie ladder — and settle every other
owner boundvert's `is_start_side` from that bit plus the parity of its walk-distance
(A.3) — equivalently, assign the same physical flank to every edge of the run and
read each sector's `reverse` from its own feed order (A.0, *Feed order*). Remember
that branches diverging at a junction are **separate runs** with **independent**
seed bits (A.4), that where the continuation relation is asymmetric the run membership
itself depends on the seed sweep (A.1), and that active miters bypass the walk and
always feed forward from the miter spacing (A.6). In Regime B, apply the **one
uniform bit** to every sector outright — the *same* value for all of them, fixed by
the implementation's ring-feed order per "Which uniform value" above and pinned by
its A/B test, never re-decided per sector. Then feed each chain into its cell forward
or mirrored per the two `reverse` bullets above. **Stop comparing a sector's own
flanking boundverts' `z` — that is the retracted rule, and it is wrong in *both*
regimes.** (The `z` axis survives only as Regime A's per-*run* seed tie-break,
A.2 — one sector per run, never per sector.)
