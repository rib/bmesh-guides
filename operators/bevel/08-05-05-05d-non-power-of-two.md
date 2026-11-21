# 8.5.5.5(d) Non-power-of-two segment counts

**(d) Non-power-of-two segment counts.** Doubling reaches `segments ∈ {2, 4, 8, …}`
only. For any other target, subdivide to the smallest power of two `≥ target`, then
resample each sector's grid to exactly `target + 1` samples per parametric
direction — interpolating the dense grid (bilinearly within each source quad)
against **cumulative chord-length fractions of a polyline on both axes**.
**Both axes run the same construction** — an `f`-against-`g` pair per axis,
exactly the `f_k` and `g_m` of §8.2.2.1.1 steps 2–3. Per axis: the *query*
fractions are that axis's own profile-chain cumulative chord fractions at the
**target** resolution (the `f_k`), and the *scale they are read against* is
that axis's stored ring polyline's cumulative chord fractions at the **source**
(dense) resolution (the `g_m`). The axes differ only in *whose* chain each is:
the `k` axis is this sector's own chain, and the `j` axis is the
**neighbouring** sector's chain traversed in reverse —
`(i, j, 0) == (i−1, 0, N_source − j)`, the `k = 0` instance of §8.5.2's
[backward seam rule](08-05-00-adj-fill.md#seam-backward) — the same storage aliasing (c)'s
[half-chain mask](08-05-05-00-general-grid.md#half-chain-mask) turns on, written from the other side. Do
**not** read the axes as carrying two different *kinds* of
fraction (a "per-ring" kind on `j` against a "profile-chain" kind on `k`);
there is one kind, applied twice. **Both axes are chord, not arc**, and the
carve-out blockquote below (which fixes the rim by chord fraction) is
describing the *same* parametrisation on the `k` axis, not a different one.
The `j = 0` row is **not** exempt from the two-axis read: it carries a `j`
source coordinate like every other row, and it collapses to a pure `k`-axis
1-D read-back **only when that coordinate comes out zero** — the ordinary
case, but not a universal one. ["The rim's own `j`
coordinate"](#rim-j-coordinate) below states the rule that produces it, the
exact condition under which it collapses, and what the rim becomes when it
does not. The interpolation kernel is the **interior non-uniqueness**
(§8.5.5.2): this is why the general grid is Tier-2, not strictly isomorphic.

> **The `j` axis reading a *reversed* table is not cosmetic — it is what makes a
> zero-length chain break mirror symmetry.** Because sector `i`'s block consumes
> sector `i`'s table forward and sector `i − 1`'s table backward, any table that
> is not symmetric under reversal treats the two sides of a boundvert
> differently. On well-conditioned chains that asymmetry is small (the two
> readings are of the same monotone table). On a **degenerate** chain it is total:
> §8.2.2.1.1's [zero-length-chain fallback](08-02-02-01-profile-cell.md#degenerate-chord-table) is
> `[0, …, 0, 1]`, whose reversal is `[1, 0, …, 0]` — so a table on that branch
> weights the two sides of a boundvert completely differently, and mirror symmetry
> of the emitted cap (which needs `f_k = 1 − f_{n−k}`) fails at every interior
> index. Note what this is **not**: it is not a dependence on where the ring
> enumeration started. Block `i` depends only on sectors `i` and `i − 1`, so
> re-seeding the ring permutes the blocks and changes nothing about any of them.
>
> **The two axes do not consume the same table, and on the `spread = 0` inner
> miter they do not even land on the same branch of the guard.** The source table
> `g` is built at `N` (a power of two) and *usually* takes the fallback; the target
> table `f` is built at `segments` and, whenever a resample runs at all, does
> *not* — see [§8.9.5.4(c)](08-09-05-03-outer-miter-cap.md#degenerate-arc-target-table), which derives that from
> the interpolation's rounding and measures the resulting cap. **"Usually" is
> load-bearing:** a dyadic sample parameter makes the source chain bit-constant
> only if the meet point's mantissa also cooperates
> ([§8.9.5.4(c)](08-09-05-03-outer-miter-cap.md#dyadic-is-not-sufficient)), and when it does not, `g` is a
> **saturating** table instead — which is what moves the *next* chain's rim off
> the polyline via [`j*_rim`](#rim-j-coordinate). An earlier form of this
> blockquote asserted that the asymmetry "lives in the indexing" and that both
> blocks land on one stored column read from its two ends; that is retired. The
> two flanking blocks land on **different ring edges** of the junction, and the
> displacement is geometric, not merely an index relabelling.

<a id="source-position-locate"></a>

**The source position of a query fraction — `locate`, defined by what it has to
satisfy.** Both axes turn a query fraction into a **real-valued position on the
source axis**: `locate(q, g) ∈ [0, N]`, for a query `q ∈ [0, 1]` against a
source table `g` defined on indices `0 … N` with `g_0 = 0`, `g_N = 1`, and `g`
**non-decreasing** (it accumulates lengths, so it cannot fall — but it can stand
still, and every case that matters here is one where it does). Every rule in the
rest of this subsection, and the whole of [§8.9.5.4](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord), is
stated in terms of it, so define it once and precisely. "Find the span
containing `q`" is not a definition: on a table with ties it names several spans
and picks none.

Write `ĝ` for the piecewise-linear interpolant of `g` over the real interval
`[0, N]` — `ĝ(m) = g_m`, linear in between. Then

```text
   locate(q, g)  =  min { x ∈ [0, N] :  ĝ(x) ≥ q }
```

— **the least position at which the source's accumulated fraction reaches the
query.** `ĝ` is continuous and non-decreasing with `ĝ(0) = 0 ≤ q` and
`ĝ(N) = 1 ≥ q`, so the set is non-empty and closed, the minimum is attained, and
`ĝ(locate(q, g)) = q` exactly. The single word doing the work is **least**: it is
what disambiguates a plateau, and it is the thing a span search written any other
way gets wrong.

Four consequences, all load-bearing below and none of them implied by the
"find the span" phrasing. **All four are stated on the position's *value*** —
the real number `locate` denotes — and not on the `(span index, remainder)` pair
the function actually returns (below). The two are easy to conflate because the
index usually *is* the value's floor; but a query landing exactly on a source
sample returns the upper-endpoint spelling `(p − 1, 1)` for the value `p`, and at
the far end that is the **only** spelling available, because the index never
reaches `N` at all. So read `locate(1, g) = N` as a claim about the *value*, and
**never test the returned index against `N`**: that comparison is false on every
table, so it answers "this table saturates" for tables that do not — the
saturation predicate exactly backwards, and backwards on the common case. Test
the source table itself (`g_{N−1} < 1`, the fourth bullet's form) or the pair as
a whole (`index == N − 1 && remainder == 1`). The same reading applies wherever
this subsection and [§8.9.5.4](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) write `locate(1, g)` inside
an expression such as `j*_rim = N − locate(1, g)`: those are value-form
identities, and an implementation carrying the pair evaluates them from the
pair's value, not from its index.

- **A plateau resolves to its *lowest* index.** If `g_a = g_{a+1} = … = g_b` and
  the query equals that shared value, the position is `a` — the plateau's first
  index, not its last and not a point inside it.
- **`locate(0, g) = 0` on every table**, including one whose first span is
  collapsed (`g_1 = 0`). This is the case that punishes a division-first
  implementation: the naive "how far across the span is `q`" is `0/0` there. The
  definition never divides, so it never has to special-case it.
- **`locate(1, g) = min { m : g_m = 1 }`.** This is the query the rim is read at
  (["The rim's own `j` coordinate"](#rim-j-coordinate)), and it is a plateau
  query on every table whose tail is flat.
- **`locate(1, g) = N  ⟺  g_{N−1} < 1`** — the cheapest form to test. When it
  is `< N` the table reaches `1` early; call that a **saturating** table. The
  whole of [§8.9.5.4](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) turns on the distinction.

**Computing it.** The definition is directly executable: find the first index at
which the table has reached the query, then back up one and place the position
inside that span.

**It must return a `(span index, remainder)` pair, and the caller must keep it
as a pair.** The real-valued `locate(q, g)` above is the *value* the pair
denotes in exact arithmetic; it is not the representation to compute in.
**"Remainder" is this subsection's single name for the pair's second component**
— how far across its span the position sits, in units of one source span, so
always in `[0, 1]` — and it is used for that component in every rule, proof,
table and code block from here to the end of §8.5.5.5(d). The vocabulary is
worth being pedantic about precisely because the component's *survival as its
own value* is the thesis: a component that goes by four names in four adjacent
blocks is a component an implementation quietly folds away. The
[`1e-6` tolerance](#locate-epsilon-snap) below is measured **on the remainder**,
and a remainder is a full-precision `f32` in `[0, 1]` whatever span it came from
— whereas `index as f32 + remainder` quantises that remainder by half an ULP of
the *position*, which grows with the index. Collapsing the pair therefore buys an
index-dependent tolerance nobody specified; ["The tolerance's
*metric*"](#epsilon-metric) below tables exactly how much, and it is the single
most consequential representation choice in this subsection.

```rust
/// Least position at which `cumulative`'s piecewise-linear interpolant reaches
/// `query`, as a `(span index, remainder)` pair whose exact-arithmetic value is
/// `index + remainder`.  `cumulative` is non-decreasing, starts at 0.0 and ends
/// at 1.0; `query` lies in `[0.0, 1.0]`.  Writing `n = cumulative.len() - 1` for
/// the axis's last sample index, the returned index lies in `0 ..= n - 1` and the
/// remainder in `[0.0, 1.0]`, so the far end of the axis arrives as `(n - 1, 1.0)`
/// rather than `(n, 0.0)` — the two spellings are interchangeable downstream.
///
/// Do NOT return `index as f32 + remainder`.  See `#epsilon-metric`.
fn locate(query: f32, cumulative: &[f32]) -> (usize, f32) {
    let reached = cumulative.partition_point(|&fraction| fraction < query);
    // The preconditions make this unreachable: the table ends at 1.0 and the
    // query never exceeds it, so some entry is always >= query.  Assert it
    // rather than clamp — reaching it means a caller broke normalisation, and
    // a clamp would hide that behind a plausible-looking position.
    debug_assert!(reached < cumulative.len(), "cumulative table does not reach query");
    if reached == 0 {
        return (0, 0.0);                  // query == 0.0, however flat the head
    }
    let span_start = reached - 1;
    // By construction cumulative[span_start] < query <= cumulative[reached],
    // so this span has strictly positive width: the division is always safe
    // and needs no zero test.
    let remainder = (query - cumulative[span_start])
        / (cumulative[reached] - cumulative[span_start]);
    (span_start, remainder)
}
```

<a id="locate-representation"></a>

> **Representation remark — a position at an integer has two spellings, and the
> emitted point cannot tell them apart.** An implementation that carries the
> position as a `(span index, remainder)` pair has two ways to spell an integer
> position `p`: as `(p, 0)` and as `(p − 1, 1)`. The reference produces **both**,
> but not symmetrically — the `k` axis reaches integer positions in the second
> spelling and leaves them in it, whereas the `j` axis
> *consumes* the second and always *emits* the first. There is no rewrite on the
> `k` axis: every measured instance in [the station table](#epsilon-at-the-mid)
> records the index as `N/2 − 1`, and the far end of that axis likewise never
> arrives as `(N, 0)` (the doc comment above, and [the kernel's far-edge
> bullet](#two-axis-kernel)). The previous chain's
> `locate` hands `j` the pair `(p − 1, 1)` whenever the backward query lands
> exactly on a source sample (the [rim trace](#rim-j-coordinate) is that case);
> but after the reflection `j`'s remainder is `1 − remainder_prev` on the
> pass-through arm and `0` on both snapped arms, and `remainder_prev = 0` takes a
> snapped arm by definition — so a `j` position can never carry a remainder of `1`
> at all. None of that is observable **through the kernel**, which is a bilinear
> read at the *position* and whose value at an integer coordinate is the same
> whichever spelling is fed to it (the weights on the second lattice neighbour
> come out exactly zero either way). Nor is it observable through the snap: at an integer position `(p, 0)`
> and `(p − 1, 1)` are both fixed points of the [`1e-6` rule](#locate-epsilon-snap)
> on both axes, and the `j` axis's reflection maps both to `(N − p, 0)`. So:
>
> - **State the rule in positions**, as above, and no rewrite is needed at all.
> - If you are matching the reference **expression** for expression, keep its
>   rewrites; they cost nothing and change nothing.
> - Do **not** reach for a rewrite to explain a degenerate case. What separates a
>   fully degenerate table `[0, …, 0, 1]` (position `N`) from a partly degenerate
>   one (position `< N`) is **where the plateau sits** — the "least" in the
>   definition — and nothing else.
>
> **Scope this remark to the two *pair* spellings. It does not license collapsing
> the pair into a single position float.** "Interchangeable" here compares
> `(p, 0)` against `(p − 1, 1)`, both of which carry the remainder at full
> precision. It says nothing about `index as f32 + remainder`, which is a
> **different and lossy** representation: the sum rounds the remainder to a
> multiple of the position's ULP, and the [`1e-6` rule](#locate-epsilon-snap)
> tests the remainder. That is exactly where pair-vs-collapsed **is** observable,
> and ["The tolerance's *metric*"](#epsilon-metric) prices it.

**The two axes, and the reflection on `j`.** For target indices `j` and `k` of
sub-patch `i`, with `f^{(i)}` the target table of chain `i` and `g^{(i)}` its
source table, the two source positions are

```text
   k axis    pos_k  =            locate( f^{(i)}_k ,                g^{(i)}   )

   j axis    pos_j  =  N  −      locate( f^{(i−1)}_{segments − j} ,  g^{(i−1)} )
```

The `j` line is §8.5.2's [backward seam rule](08-05-00-adj-fill.md#seam-backward) in arithmetic
form: the query index counts **down** from `segments`, it is asked of the
**previous** chain's pair of tables, and the answer is **reflected** through
`x ↦ N − x`. Both axes therefore call the same `locate`; only the `j` axis
reflects, and the reflection is the entire difference between them.

<a id="locate-epsilon-snap"></a>

**The `1e-6` integer snap, pinned in one frame.** There is exactly **one** snap
rule, and it is applied **twice** on the `j` axis and **once** on the `k` axis.
(What `1e-6` is measured *in*, and why a fixed-ULP window is a different rule
rather than a spelling of this one, is ["The tolerance's
*metric*"](#epsilon-metric) below — read it before implementing, not after.)

**The rule tests the remainder, so state it on the pair
[`locate`](#source-position-locate) returns:**

```text
   snap(index, remainder):  if remainder < 1e-6  { (index, 0) }
                            else                 { (index, remainder) }
```

— a *downward* attraction only. Read as a statement about the position it
denotes, that is "if the position is less than `1e-6` of a span past its span's
lower index, move it back onto that index"; the position-level gloss
`if frac(pos) < 1e-6 { floor(pos) }` is faithful **in exact arithmetic** and is
a different rule once `pos` is an `f32` — see [Consequence
1(b)](#epsilon-pair-representation). One unit of remainder is one source span,
and the remainder is carried at full `f32` precision regardless of how large
`index` is; that is the whole content of "the tolerance does not depend on the
position".

The `j` axis's reflection is likewise a pair operation, and it needs no
subtraction of a position at all:

```text
   reflect(index, remainder)  =  if remainder == 0  { ( N − index    , 0             ) }
                                 else               { ( N − index − 1, 1 − remainder ) }
```

The two applications:

```text
   k axis  —  one snap, on chain i's own source axis:

       pos_k  =  snap( locate( f^{(i)}_k , g^{(i)} ) )

   j axis  —  two snaps, straddling the reflection.  Written in APPLICATION
              order, which is the reverse of the order they read in a nested
              one-line spelling:

       snap #1  (inner; BEFORE the reflection, on chain (i−1)'s own source axis)

           p  =  snap( locate( f^{(i−1)}_{segments − j} , g^{(i−1)} ) )

       snap #2  (outer; AFTER the reflection — the same collapse the kernel
                 performs on any zero remainder)

           pos_j  =  snap( reflect( p ) )
```

Name them in application order, as above, rather than annotating a nested
expression: in `snap( reflect( snap( … ) ) )` the **leftmost** `snap` is the
**last** one applied, and a bracket drawn under it reads backwards. Because the
reflection turns "just above an integer" into "just below" one, applying the same
one-sided rule on both sides of it makes the `j` axis **two-sided**:

- **`j` axis: two-sided.** A `j` position within `1e-6` **of a span** of an
  integer *on either side* is read as exactly that integer, so the row read is a
  pure copy of that source row.
- **`k` axis: one-sided, from above only.** A `k` position `p + δ` with
  `δ < 1e-6` of a span is read as exactly `p`; a `k` position `p − δ` is **not** —
  it stays a bilinear blend of columns `p − 1` and `p` weighted `δ : 1 − δ`,
  differing from column `p` by `δ` times the column spacing.

**Measure the tolerance in remainders; describe the *sidedness* in positions.**
The two frames answer different questions and mixing them is the classic error
here. The tolerance's unit is the remainder, one unit of which is one source
span — that is where the reference compares, and stating it any other way makes
it index-dependent (Consequence 1 below). The *sidedness*, though, is a claim about which end of the **position**
axis is attracted, and there the pre-reflection remainder frame lies: "a
remainder just above `0` is snapped and one just below `1` is not" is true of
the `j` axis's **inner** application taken alone and **false** of the `j`
position that pair denotes, because the reflection inverts the two ends — the
`j` position the inner snap attracts is the **upper** endpoint of its span, not
the lower one. Quoting the inner application's sidedness as the axis's is what
silently reverses the bias, and it is exactly what an earlier form of this
paragraph did. The composite `j` rule is two-sided, so on `j` the trap costs
nothing once both applications are in view; on `k`, where there is only one
application, the frames agree and the rule is one-sided in both.

<a id="epsilon-metric"></a>

> **The tolerance's *metric* and its *representation*, and why "within a few ULP of
> a whole source sample" is a different rule — not a spelling of this one.** This
> blockquote exists because the two are easy to confuse: they clean up the same
> residue, they sit at the same point in the pipeline, and on a fixture set of short
> chains and small counts they agree. They are still different rules, and [the
> `f32`-coincidence note](#f32-coincidence) below — which licenses a snap as a
> remedy — is *not* licensing a free choice of window here. The window is specified;
> only its *justification* is open.
>
> **If you read one thing here, read this.** The tolerance is on the
> **remainder**, so `locate` must hand its caller a `(span index, remainder)` pair and
> the caller must keep it as one, all the way through the snap and into [the
> kernel](#two-axis-kernel). An implementation that reduces the position to a single
> `f32` has not chosen a different *spelling* of the rule; it has silently acquired
> a **different rule**, with an index-dependent window that is up to `43%` too wide
> at index `8`, `5%` too narrow at `16`, and `281%` too wide at `64` — and that
> additionally snaps positions no epsilon test ever looked at. Consequence 1(b)
> below tables it. Everything else in this blockquote is downstream of that one
> choice.
>
> **`1e-6` is measured on the *remainder* — the second component of the pair
> [`locate`](#source-position-locate) returns.** One unit is one source span. The
> tolerance is *absolute* in that unit: it does not scale with the position's
> magnitude, with the span index, with `N`, with `segments`, with the profile
> exponent, or with the chain's length. It is not a world-space distance, it is not
> a relative tolerance, and — this is the part that is easy to lose — it is **not**
> a tolerance on a position value. The remainder is a full-precision `f32` in
> `[0, 1]` whichever span it came from, so its resolution near `0` and near `1` is
> the same at index `1` and at index `127`. **The reference's window therefore has
> no binade structure of its own: it is a full-resolution `1e-6`-of-a-span at every
> index, with no collapse and no crossover.**
>
> **Consequence 1(a) — a fixed-ULP-of-*position* window is a genuinely different
> rule, and the two cross over at source position `4`.** The competitor phrases its
> tolerance on the position value, which does have binade structure: a binary float
> in `[2^e, 2^{e+1})` has spacing `u = 2^{e−23}`, so a `w`-ULP window is `w · 2^{e−23}`
> **spans** wide and doubles at every binade boundary. Read across, the reference's
> row is flat and the competitor's is a staircase:
>
> ```text
>   source position  [0.25,0.5) [0.5,1)  [1,2)   [2,4)   [4,8)  [8,16) [16,32) [32,64)
>   one ULP, in spans   2.98e-8  5.96e-8 1.19e-7 2.38e-7 4.77e-7 9.54e-7 1.91e-6 3.81e-6
>
>   reference,  spans    1.0e-6   1.0e-6  1.0e-6  1.0e-6  1.0e-6  1.0e-6  1.0e-6  1.0e-6
>   reference,  ULP        33.6     16.8    8.39    4.19    2.10    1.05    0.524   0.262
>
>   4-ULP rule, ULP           4        4       4       4       4       4       4       4
>   4-ULP rule, spans   1.19e-7  2.38e-7 4.77e-7 9.54e-7 1.91e-6 3.81e-6 7.63e-6 1.53e-5
> ```
>
> Every row is a **window width**, and both rules are quoted in **both** units,
> because that is the only way the comparison reads honestly: the reference is
> constant in the *spans* rows, the competitor is constant in the *ULP* rows, and
> neither is constant in the other's. (There is no `0⁺` column, and there should not
> be: `[0.5, 1)` is where `locate` routinely lands on a near-collapsed leading span,
> and reading the competitor's `4` there against the reference's `16.8` is the whole
> of the "below `4`" bullet. A column labelled `0⁺` invites quoting one rule's width
> in spans against the other's in ULP.) The crossover is exact rather than
> approximate — the reference's ULP row steps `4.19 → 2.10` across the binade
> boundary at position `4`, crossing the competitor's flat `4` precisely there, so
> the two disagree in **opposite directions** on either side:
>
> - **Below `4`** the constant-ULP window is the *narrower* rule and declines snaps
>   the reference performs. The extreme is the neighbourhood of `0`: the reference
>   floors **every** position under `1e-6` of a span onto `0`, while a `w`-ULP
>   window, being *relative*, shrinks in step with the position it is measured at
>   and cannot reach any of them. At a position of `5·10⁻⁷` one ULP is about
>   `6·10⁻¹⁴` — an ordinary normal float, not a subnormal; the reason the
>   competitor cannot reach is that it scales, not that the arithmetic runs out.
>   (Only `ulp(0)` itself is subnormal, and that is a boundary case, not the
>   mechanism.) `locate(q, g)` lands just above `0` whenever the target's leading
>   chords are tiny against the source's, which is not exotic — it is the ordinary
>   shape of a near-collapsed target chain read against a well-conditioned source.
> - **Above `4`** the constant-ULP window is the *wider* rule and snaps positions
>   the reference leaves alone, by a factor that doubles at every binade: `1.9×` on
>   `[4, 8)`, `3.8×` on `[8, 16)`, `7.6×` on `[16, 32)`, `15×` on `[32, 64)`. On a
>   net at `N = 32` that is everything from source position `4` outward — seven
>   eighths of the axis — so the competitor is not a hardened version of this rule
>   on a large net, it is a progressively looser one. **What the reference does on
>   that stretch is exactly what it does everywhere: fire on a remainder under
>   `1e-6`.** There is no stretch of the axis on which it goes inert, and an
>   implementation whose window changes character at position `16` has acquired a
>   rule the reference does not have.
>
> <a id="epsilon-pair-representation"></a>
>
> **Consequence 1(b) — index-dependence enters *only* if the pair is collapsed into
> a single position float, and then it wobbles rather than decays. This is the
> representation claim to code from.** Suppose an implementation computes
> `pos = index as f32 + remainder` and tests `frac(pos) < 1e-6`. Two effects compose,
> and neither is in the specification:
>
> 1. The sum's rounding already quantises the remainder to multiples of `u`, the
>    position's ULP — a snap of its own, with half-width `u/2`, applied before the
>    tolerance is ever consulted.
> 2. The surviving values of `frac(pos)` are multiples of `u`, so the `1e-6` test
>    admits the multiples `0 … ⌊10⁻⁶ / u⌋` — `⌊10⁻⁶ / u⌋ + 1` values, counting zero — and no
>    others. Count the admitted *values*, not the largest admitted multiple: the
>    difference is the whole of the `[16, 32)` band, where `⌊10⁻⁶ / u⌋ = 0` and yet
>    zero itself is still admitted, which is why that band's effective threshold is
>    `u/2` rather than nothing at all.
>
> The effective threshold on the **true** remainder is therefore
>
> ```text
>    threshold(remainder)  =  ( ⌊ 10⁻⁶ / u ⌋ + ½ ) · u ,   u = 2^{e−23} on binade [2^e, 2^{e+1})
> ```
>
> which is `10⁻⁶` only by coincidence, and is off by:
>
> ```text
>   span index        0       1      2–3     4–7    8–15   16–31   32–63  64–127
>   u (spans)         —    1.19e-7 2.38e-7 4.77e-7 9.54e-7 1.91e-6 3.81e-6 7.63e-6
>   effective thr  1.00e-6 1.01e-6 1.07e-6 1.19e-6 1.43e-6 9.54e-7 1.91e-6 3.81e-6
>   vs the spec       ±0     +1%     +7%     +19%    +43%     −5%    +91%   +281%
> ```
>
> Three things to take from that row. It has **no fixed sign** — the collapsed
> spelling is too permissive on `[1, 16)`, too strict on `[16, 32)`, then
> increasingly too permissive without bound. It is **not** a decay to inertness:
> above index `32` the collapsed spelling snaps *more* than the reference, not less,
> because step 1's rounding has already absorbed remainders the reference leaves
> alone. And step 1 has a second consequence a window comparison misses entirely:
> the collapsed spelling **manufactures exact hits**. A remainder of `1.5·10⁻⁶` at
> index `32` rounds away in the sum, so the collapsed implementation reads an exact
> integer position and emits a pure copy, where the reference declines the snap and
> emits a bilinear blend with that weight on the next column. **The divergence is
> created by the sum, before either tolerance is consulted, and neither comparison
> changes anything**: the reference's declines (`1.5·10⁻⁶ ≮ 10⁻⁶`), and the
> collapsed one's is taken *vacuously* — the sum has already produced an exact
> integer, so its fraction is `0 < 10⁻⁶` and the branch fires, but snapping an
> integer to itself is the identity. Do not read this case as "neither epsilon test
> fired"; read it as "the epsilon tests were irrelevant to it".
>
> **This case has been caught in the act — it is reachable at an ordinary count on
> an ordinary cell, not only in principle.** At `segments = 40` the mid entry is the
> pair `(32, 1.62·10⁻⁶)` on a net at `N = 64`, where `u = ulp(32) = 3.81·10⁻⁶`. The
> residue is under `u/2`, so the sum rounds it away: the collapsed spelling reads
> the exact integer `32` and emits a pure copy, while the reference declines the
> snap (`1.62·10⁻⁶ ≮ 10⁻⁶`) and emits a blend carrying weight `1.62·10⁻⁶` on column
> `33`. [The station table](#epsilon-at-the-mid) below records the measurement; it
> is the only place in this subsection where a predicted collapsed-spelling artefact
> **in the emitted value** has been *observed* rather than derived. (The same sum also loses the **index**:
> `(m − 1, 1)` and `(m, 0)` collapse to one float, so a collapsed reading cannot
> recover which spelling `locate` returned. That is a second, independent way the
> collapse destroys the quantity under test, and it is what made four other stations
> in that table undecodable.)
>
> **The corrective is a representation, not a tolerance.** `locate` returns the
> pair; the snap tests the pair's remainder; [the kernel](#two-axis-kernel) consumes
> the pair. An implementation that does all three has no binade structure anywhere
> in this path and agrees with the reference at every index, on both axes, at every
> `N`. An implementation that collapses to one position float has bought an
> index-dependent window it never specified, and the error is largest exactly where
> the nets are densest — which is to say, exactly where this subsection's fixtures
> live.
>
> **Consequence 2 — the sidedness is part of the rule, and only the `j` axis may be
> made symmetric.** As executable requirements, stated on the remainder of the pair
> each axis's `locate` returns:
>
> ```text
>    j axis   snap when   min( remainder_prev , 1 − remainder_prev )  <  1e-6   (two-sided)
>    k axis   snap when        remainder_k                            <  1e-6   (from above only)
> ```
>
> — equivalently, in the position frame and in exact arithmetic,
> `|pos_prev − round(pos_prev)| < 1e-6` on `j` and `pos_k − ⌊pos_k⌋ < 1e-6` on `k`.
>
> The `j` line is a **derived** simplification, and under the pair representation it
> is not merely exact — it is literally the same pair of comparisons on the same two
> stored floats. Proof, on the previous chain's own pair `(a, remainder_prev)`:
>
> - The inner application fires when `remainder_prev < 1e-6`, setting the
>   remainder to `0`: the position drops to `a`, and the reflection carries it to
>   `N − a`.
> - When it does not fire, the reflection produces `(N − a − 1, 1 − remainder_prev)`,
>   and the outer application fires when that **reflected remainder**
>   `1 − remainder_prev` is under `1e-6`, setting it to `0`: the position becomes
>   `N − a − 1`, which is the reflection of `a + 1` — i.e. of `remainder_prev`
>   *raised* to the next integer.
>
> So the composite fires exactly when `min(remainder_prev, 1 − remainder_prev)`
> is under `1e-6`, and moves the pre-reflection position to the nearer integer.
> The reference's outer test is on the **reflected** remainder while the derived
> form tests the pre-reflection one; those are the same predicate because
> `1 − remainder_prev` is the quantity both name — which holds **under the
> remainder representation** and is where the equivalence gets its exactness.
> (`1 − remainder_prev` is computed without error on the arm that matters: that
> arm has `remainder_prev > 1 − 10⁻⁶ > ½`, so the subtraction is exact.)
>
> Two precisions worth keeping, both of which an earlier form of this paragraph got
> slightly wrong:
>
> - **The two windows meet at the integer; they are not disjoint.** `[m, m + 1e-6)`
>   and `(m − 1e-6, m]` share the point `m`. That is not a measure-zero curiosity to
>   be waved past: `pos_prev = N/2` is the reflection's own fixed point, it is
>   integral on **every** net (`N` is a power of two), and it is precisely the
>   configuration a mirror-symmetric cell reaches on every chain of the ring — the
>   [`f32`-coincidence](#f32-coincidence) case. At `m` the position is already
>   integral, so **both** applications are the identity there and the composite is
>   well-defined and equal to the symmetric test. Say "meet only at the integer,
>   where both are the identity", never "disjoint".
> - **The "`N − x` is exact" remark covers only the snapped arm.** Once the inner
>   application has produced an integral position, subtracting it from `N` is exact
>   — that much is true, and in the pair spelling the subtraction is on integers
>   anyway. On the *pass-through* arm nothing needs to be claimed, because both
>   spellings evaluate the identical expression on the identical inputs; the remark
>   buys nothing there and should not be quoted as though it did.
>
> **The same substitution on the `k` axis is a widening, not a simplification.** The
> `k` axis has no reflection, so it has no second application, so nothing supplies
> the from-below arm. A `k` position sitting a hair *below* an integer stays a
> bilinear blend of the two flanking source columns, and that blend is what the
> reference emits. Snapping it is a divergence — a quiet one, but a divergence — and
> it is the single most likely way to implement this subsection's `1e-6` rule wrong
> while believing you have implemented it.
>
> <a id="epsilon-at-the-mid"></a>
>
> **What all of this says at the dense mid `N/2` — the coordinate the
> [even-`segments` mid index](#even-mid-index) rule is about.** Two facts collide
> here and it is worth doing the arithmetic once rather than reasoning about it.
> First, `N = next power of two ≥ max(4, segments)`, so `N/2` is itself a power of
> two `≥ 2` and therefore **always a binade boundary**. That is invisible to the
> reference — its window is a flat `1e-6` of a span on both sides of every integer
> — but it means anything phrased in **ULP of the position** is discontinuous
> exactly there, and "a one-ULP miss at the mid" names *two different
> perturbations* depending on the side. Second, the `j` axis is two-sided and the
> `k` axis is not. Taking `N = 32` (mid `16`) as the worked case:
>
> ```text
>                                miss, in spans     under 1e-6?   snapped on k?  on j?
>    16 + one ULP (above, 2⁻¹⁹)      1.907e-6            no            no          no
>    16 − one ULP (below, 2⁻²⁰)      9.537e-7            yes           no*         YES
>
>       * the k axis has no from-below arm at all — see the paragraph above
> ```
>
> So, **still measuring the miss in ULP of the position** (the next paragraph
> replaces that unit; this one just gets it right): the mid is dead on `k` from
> `N ≥ 32` up, dead on `j`-from-above from `N ≥ 32` up, and dead on `j`-from-below
> only from `N ≥ 64` up. At `N = 16` **both** misses land inside the window (one
> ULP above is `9.54e-7`, one below `4.77e-7`) — but *inside the window* is not
> *acted on*, and `k` has no from-below arm to act with (the table's footnote,
> three lines up). So what is live at `N = 16` is `j` on both sides and `k` from
> above only: **three live quadrants of the four, never four.** There is no `N`
> at which the fourth — `k` from below — is live, because it does not exist.
> An earlier form of this paragraph said the reference "snaps a one-ULP miss at
> `N = 16` and does not at `N ≥ 32`"; that is **false on `j` at `N = 32`**, and
> the ingredient that
> falsifies it — `j`'s two-sidedness — is stated a few lines above it. A claim of
> the form "the rule turns over at `N = 32`, so an implementation whose window does
> not turn over there is diverging" is therefore not available, and was retired
> with it.
>
> **But "one ULP of the position" is the wrong unit for this perturbation, and
> using it is what made that error easy.** The miss does not originate in a
> position; it originates in the target fraction `f_h`, which a mirror-symmetric
> cell computes as `1/2` in real arithmetic and delivers a few ULP of `0.5` away
> from it. `locate` converts that into a remainder by dividing by the span width,
> which near the mid is `≈ 1/N`. So a miss of `m` ULP of `0.5` — `m · 2⁻²⁴` in
> fraction units — arrives as a remainder of about `m · N · 2⁻²⁴`, and the snap
> fires iff
>
> ```text
>    m · N  <  2²⁴ · 10⁻⁶  ≈  16.78
> ```
>
> — representation-independent, one inequality, no binades. It says: at `N = 8` a
> miss of up to **two** fraction-ULP snaps, at `N = 16` only a **one**-ULP miss,
> and at `N ≥ 32` **none**. (This is a statement about a miss of a given size, not
> a claim that any particular fixture produces one; [the station
> table](#epsilon-at-the-mid) below measures which counts actually carry a residue,
> and at four of eight the answer is none at all.) It also explains the asymmetry above without appeal to
> binades: a one-*position*-ULP miss from below at `N = 32` is `9.54e-7` of a span,
> i.e. `m = ½` — *half* the fraction-space perturbation of the from-above one. The
> two are not the same experiment, which is exactly why quoting "one ULP" without
> naming the unit produces contradictory answers.
>
> **What getting it wrong costs, and why a test suite will report nothing.** Both
> disagreements — the metric and the `k`-axis arm — move a **source-axis position**
> by at most the wider of the two windows, and the source-position-to-**emitted**-position
> map is piecewise linear with Lipschitz constant the source polyline's **largest**
> chord `s_max`. Writing `ρ = s_max·N/L ≥ 1` as in [the `f32`-coincidence
> note](#f32-coincidence), and writing `w` for the competitor's window width in ULP
> (that note spells the same width `k`; here `k` is already the chain axis, so the
> two blockquotes' letters differ deliberately), a `w`-ULP window at a source-axis
> position near `N/2` differs from the reference's **emitted** point by at most
>
> ```text
>    | Δ emitted position |  ≤  w · ulp(N/2) · s_max  =  w · ρ · L · 2⁻²⁴
> ```
>
> — the *same* bound that note prices, which is why the divergence is bounded rather
> than catastrophic and why it is worth stating as a divergence rather than a defect.
>
> **Turned around, the bound says what a witnessing fixture has to supply, and it is
> a demand on one chord.** Cancel the `ρ`/`L` bookkeeping and the requirement is
> bare: against a `10⁻⁵` **emitted**-position quantum at `w = 4` on a net at
> `N = 32`, a whole quantum needs
>
> ```text
>    s_max  ≳  10⁻⁵ / ( w · N · 2⁻²⁴ )  ≈  1.3
> ```
>
> — a **single source-polyline chord one and a third world units long**, next to an
> index that has landed inside the disputed window. Neither factor is cheap. On a
> well-conditioned chain `s_max ≈ L/N` with `ρ ∈ 1 … 1.35`, so this asks for a
> profile chain tens of units long, which the [`f32`-coincidence
> note](#f32-coincidence) already observes is noise-dominated: at that scale the
> emitted coordinates' own ULP spacing is itself near a quantum. Concentrating the
> length into one chord instead — driving `ρ` toward `N`, which is arithmetically the
> other way to satisfy the bound — is not obviously available either, because the
> chains that *do* concentrate their length are the collapsing ones of
> [§8.9.5.4](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord), whose arc length is small for the same reason:
> a chain does not get to be both nearly-collapsed and one and a third units long.
> **No chain family in this operator is known to supply both halves at once**, so
> treat the metric-and-sidedness difference as a specification divergence with **no
> known witness** — real, bounded, and not something a fixture search is likely to
> surface. That is a reason to implement the rule as specified rather than to
> negotiate with it from test results; it is not a reason to call the two rules the
> same.
>
> The corollary is a standing methodological caution, and it is the same *shape* of
> caution [§8.9.5.4](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) carries for the saturation predicate —
> though a different cause, so do not fold them together: there, a sweep was blind
> because it held the parameter that moves the mantissa fixed; here, a sweep is
> blind because the effect it is hunting is bounded below the comparison's
> resolution by the fixture's scale, whatever the mantissa does. **A sweep that varies `offset` over
> a fraction of a unit on well-conditioned chains cannot witness this difference, so
> its silence is not evidence of agreement**: at `ρ ≈ 1` and `L ≤ 1` the bound above
> is `≤ 4 · 2⁻²⁴ ≈ 2.4·10⁻⁷`, a factor of about `42` — one and a half orders — below
> the `10⁻⁵` quantum, **at every station, whatever the mantissa does**. (`42` is not
> a comfortable margin the way "two orders" sounds; it is the reason the tipping
> argument at the end of this blockquote is worth stating at all.) The parameter
> that has to move is not the one that moves the mantissa; it is `s_max`.
>
> **Where the disputed window *is* entered systematically — and why that still does
> not produce a witness.** A random target fraction lands within `~10⁻⁶` of a span
> of a whole source sample about once in a million, so a sweep will not find one by
> chance. But the [`f32`-coincidence](#f32-coincidence) case walks straight in: on a
> mirror-symmetric cell the mid entry is *mathematically* `N/2` and comes out a
> ULP or two beside it, which is inside a `4`-ULP window at every `N` and inside
> the reference's window only when [the mid arithmetic
> above](#epsilon-at-the-mid) says so — `m · N < 16.78` for a miss of `m` ULP of
> the fraction, i.e. **for `m ≥ 1`**, never at `N ≥ 32`.
>
> The `m ≥ 1` qualifier carries the whole fixture recipe, so do not drop it. A mid
> miss reached *from below* is `m = ½` (the derivation two paragraphs up), and at
> `N = 32` that is `16 < 16.78`: the reference **does** fire there — on `j`, which
> is the axis that has the from-below arm — and where it fires it *agrees* with a
> `4`-ULP window rather than disagreeing with it. Spelling out the three regimes:
>
> ```text
>    N = 16    m = 1 and m = ½ both fire -> the METRIC difference is inert:
>              AGREE on j (both signs) and on k from above
>    N = 32    m = 1 (from above)  -> reference declines: DISAGREE on j and on k
>              m = ½ (from below)  -> reference fires on j: AGREE on j;
>                                     k has no from-below arm, so DISAGREE on k
>    N ≥ 64    m·N ≥ 32 either way -> reference declines: DISAGREE on both axes,
>                                     both signs
>
>    at every N, the k axis's missing from-below arm is a SIDEDNESS difference
>    that the metric regimes above do not touch
> ```
>
> So the honest form of the recipe is: at `N = 32` — `segments` in `17 … 32` — a
> mirror-symmetric cell puts the mid index in the disputed band on `k` at either
> sign, and on `j` only for a from-above miss; from `N ≥ 64` — `segments ≥ 33` —
> it does so unconditionally, on both axes and on every chain of the ring. Below
> `N = 32`, `j` and `k` can still disagree with **each other**, because `j`
> carries the from-below arm and `k` does not. **`N ≥ 64` with a mirror-symmetric
> cell is the configuration to reach for**; `N = 32` will do if you also control
> the sign of the mid miss, which is the harder half of the setup.
>
> **One precondition that recipe assumes and does not get for free: that there is a
> miss at all.** Everything above prices a perturbation of `m` fraction-ULP; a
> mirror-symmetric cell does not guarantee `m > 0`. [The station
> table](#epsilon-at-the-mid) below measures four counts of eight — `6`, `10`, `16`,
> `24` — at which the mid entry lands bit-exactly on a source sample and carries no
> residue whatever, so there is nothing there to be inside or outside anybody's
> window, and both rules agree vacuously. That includes `24`, i.e. **one of the two
> measured counts at `N = 32`**, so "control the sign of the mid miss" at `N = 32`
> presupposes a miss that half the measured counts do not supply. The `N ≥ 64` arm
> is the sturdier one on the evidence — both measured counts there, `34` and `40`,
> do carry a residue — but the first step of the recipe at any `N` is to *read the
> remainder* and confirm it is non-zero, not to assume the cell's symmetry produced
> one.
>
> **What to measure, and in what unit.** The question worth settling first is not
> "which side is the miss on" but **"what is the remainder"** — the actual `f32`
> the reference compares against `1e-6`. Sidedness alone does not decide anything
> under the remainder model, because the `1e-6` window is symmetric in remainder
> units on `j` and the `k` axis's one-sidedness is a property of the rule rather
> than of the fixture. Read the remainder straight off the pair `locate` returns and
> compare it to `1e-6`; that is the whole measurement.
>
> **Configuration.** The mirror-symmetric `skewed_cap_ring(0.5, 0.7)` cell built in
> `loopmesh`'s own test module, all three chains of the ring, swept over
> `segments ∈ {6, 10, 12, 16, 20, 24, 34, 40}`, with the mid entry's pair read
> straight off [`locate`](#source-position-locate)'s second return value. The
> in-crate pins standing over this same cell are
> `adj_symmetric_mid_source_position_snaps_where_the_remainder_is_under_the_window`,
> `source_position_snap_window_does_not_depend_on_the_span_index` and
> `source_position_snap_is_one_sided_on_the_chain_axis_and_two_sided_on_the_ring_axis`
> — they assert the predicate and its unit, not the station figures below.
>
> **The stations, measured in the pair frame — and the three outcomes a position
> frame merges into two.** An earlier pass read the mid entry's miss as ULP of the
> *combined* position `index + remainder` over that same sweep and got
> `+0, +0, +1, +0, +1, +0, +1, +0`, from above at every count. Reading the pair
> itself instead — the measurement asked for above — says something the collapsed
> reading could not:
>
> ```text
>   segments            6        10        12        16        20        24        34        40
>   N                   8        16        16        16        32        32        64        64
>   index               3         7         8         7        16        15        32        32
>   remainder         1.0       1.0   8.15e-7       1.0   1.62e-6       1.0   4.85e-6   1.62e-6
>
>   k snap fires?      no        no       YES        no        no        no        no        no
>   outcome         exact     exact   SNAPPED     exact  declined     exact  declined  declined
>   collapsed          +0        +0        +1        +0        +1        +0        +1        +0
> ```
>
> The collapsed row is the earlier fingerprint, reproduced exactly, so this is the
> same configuration re-read in the right unit rather than a second experiment; all
> three chains of the ring agree at every count. Decoded:
>
> - **Snapped — `12` alone.** The entry is `(N/2, 8.15e-7)`: a genuine residue,
>   under `1e-6`, so the `k` snap fires and removes it. This is the station that
>   keeps [the cube-corner regression](#f32-coincidence) closed, and the only one of
>   the eight at which the tolerance is load-bearing.
> - **Declined — `20`, `34`, `40`.** The entry is `(N/2, r)` for `r` of `1.62e-6`,
>   `4.85e-6`, `1.62e-6`: a genuine residue, over `1e-6`, so the snap declines and
>   [the kernel](#two-axis-kernel) emits a bilinear blend carrying that weight on
>   column `N/2 + 1`.
> - **Integral with no residue — the epsilon is evaluated but inert — `6`, `10`,
>   `16`, `24`.**
>   The entry is *exactly* `N/2`, but spelled `(N/2 − 1, 1.0)`: the
>   **upper-endpoint spelling** of [`locate`](#locate-representation), reached
>   because the mid query lands bit-exactly on a source sample, so the division
>   comes out `1.0` and the span index stays one below. There is no residue for a
>   tolerance to remove. The `k` test is evaluated and declines (`1.0 ≮ 1e-6`), and
>   the decline costs nothing, because a remainder of exactly `1` already weights
>   the blend entirely onto column `hi = N/2` — the kernel emits the pure copy
>   without the epsilon's help. This is the same mechanism the [rim
>   trace](#rim-j-coordinate) works through at the query `1`, arriving at the same
>   pair for the same reason.
>
> **"Snapped" and "already exact, epsilon inert" are different states,
> and the position frame cannot tell them apart** — which is exactly how the earlier
> decoding went wrong. The collapse is not injective on pairs: `(m − 1, 1)` and
> `(m, 0)` are the same position float, so a reading of `+0` cannot say which
> spelling `locate` returned, and inferring "a small remainder at index `N/2`" from
> it silently assumes the lower-endpoint one. At four of the eight stations that
> assumption is false. The **emitted** value is the same either way — a snap at
> `(N/2, 0⁺)` and a pass-through at `(N/2 − 1, 1)` both emit a pure copy of column
> `N/2` — which is why the error was invisible in any output comparison, and why it
> is a claim about the rule rather than about any fixture's vertices.
>
> One of the four exact hits is explained: at `segments = 16` the source and target
> tables are the *same* table (`N = segments`, a power of two — the second bullet of
> ["the even-`segments` mid index"](#even-mid-index)), so every index reads exactly,
> `h` included. `6`, `10` and `24` are not explained by anything in this subsection
> and the guide claims no mechanism for them. Take only this: a mirror-symmetric
> cell delivers the exact hit at some counts and a sub-ULP residue at others, which
> of the two is a property of the chain's arithmetic rather than of `N`, and it must
> be **read**, not predicted.
>
> **These figures are a measurement, still recorded as a diagnostic rather than
> asserted** — the same status as the sweeps listed under ["what is pinned, and what
> is not"](#even-mid-index) below, and for the same reason: they are a fingerprint
> to recognise, not a specification to assert against. What the guide *does* assert
> is the predicate and its unit: **`remainder < 1e-6` on the `k`-axis pair and
> `min(remainder, 1 − remainder) < 1e-6` on the `j`-axis one**, read off
> [`locate`](#source-position-locate)'s second return value directly and never
> recovered from a position.
>
> **What the collapsed decoding predicted, and how it fared.** It called five of the
> eight decided by the reading alone — `6, 10, 16, 24` snapping and `34` declining —
> and three, `12`, `20`, `40`, genuinely undetermined. The undetermined three were
> called correctly, `34`'s decline was called correctly, and `40` was flagged as the
> case to watch. The five-decided half was **wrong, in one specific way**:
> `6, 10, 16, 24` do not snap, because they carry nothing to snap, and the argument
> that they did — "their remainder is bounded below `1e-6` by the reading itself" —
> assumed an index the reading never contained. What survives is everything phrased
> on the residue itself: where a residue exists its magnitude is `0.42 … 1.3` ULP of
> `0.5` in fraction units (`m · N` of `13.7`, `27.2`, `81.4`, `27.2` at
> `12, 20, 34, 40`), so "a ULP or two beside `N/2`" is right about the *size* of a
> miss wherever there is one, and `m · N < 16.78` separates `12` from the other
> three exactly as derived. What does not survive is any inference from a collapsed
> reading to a remainder — the whole class, not just the four instances of it.
>
> **And a settled remainder still does not give you a witness.** Even where the two
> rules provably disagree, the index moves by at most a ULP or two of `N/2`, so the
> emitted position moves by `≈ 1.9·10⁻⁶ · s_max`, and the `s_max ≳ 5` that a whole
> quantum would need is the same wall as before. A comparison that quantises by
> **rounding** is not strictly blind to a sub-quantum difference — a vertex sitting
> within `Δ` of a bucket edge tips, at a rate of about `Δ` per quantum — so a wide
> enough sweep of such cells is the *only* plausible way to see anything, and it
> would see a scattering of one-quantum vertices rather than a clean signal.
> Settling the rule by direct read-back of the remainder is cheaper than settling it by
> A/B, and it is the only route that answers the question rather than bounding it.

<a id="two-axis-kernel"></a>

**The kernel: a bilinear read of the source net at `(pos_j, pos_k)`.** Write
`S(i, j, k)` for the source net's sample at sector `i`, ring index `j`, chain
index `k`. **`S` is defined on the whole box `[0, N]²`, not on the canonical
subset**: its two indices are source positions, and either or both of them
over-run `h = N/2` routinely once a source table misbehaves. §8.5.2's [read
domain](08-05-00-adj-fill.md#read-domain) is where the meaning of an over-running index is fixed, and
its [both-axes case](08-05-00-adj-fill.md#both-axes-overrun) is the one this kernel makes reachable —
do not carry a guard here that rejects it. Split each position into its index and
remainder —
**which, if you carried the `(span index, remainder)` pair out of
[`locate`](#source-position-locate) as [the metric note](#epsilon-metric) requires,
is not a computation at all: the pair *is* the split, and the `_lo`/`_remainder`
names below are names for its two components** —
take the next lattice line only where the remainder is non-zero, and blend:

```text
   ring_lo   = ⌊pos_j⌋ ,   ring_remainder  = pos_j − ring_lo
   chain_lo  = ⌊pos_k⌋ ,   chain_remainder = pos_k − chain_lo

   ring_hi   = ring_lo  + (ring_remainder  > 0)      // 1 if non-zero, else 0
   chain_hi  = chain_lo + (chain_remainder > 0)

   emit =  (1 − chain_remainder)·(1 − ring_remainder) · S(i, ring_lo, chain_lo)
         +      chain_remainder ·(1 − ring_remainder) · S(i, ring_lo, chain_hi)
         +      chain_remainder ·     ring_remainder  · S(i, ring_hi, chain_hi)
         + (1 − chain_remainder)·     ring_remainder  · S(i, ring_hi, chain_lo)
```

Three properties of this form, each of which removes a special case an
implementation is otherwise tempted to write:

- **No far-edge clamp is needed** — under **either** spelling of a position at
  `N`, by two different mechanisms, so read both. On the `k` axis a position of
  exactly `N` never arrives as `(N, 0)` at all: [`locate`](#source-position-locate)
  spells it `(N − 1, 1)`, so `chain_lo = N − 1`, `chain_remainder = 1`,
  `chain_hi = N`, and the highest lattice line read is `N` — nothing steps past it
  because `chain_lo` is capped at `N − 1` by construction. On the `j` axis the
  `(N, 0)` spelling *is* reachable, via [`reflect`](#locate-epsilon-snap) applied
  to a zero-remainder pair at index `0`; there `ring_remainder = 0` gives
  `ring_hi = ring_lo = N` and the read again stops at the net's last line. Either
  way the far edge is protected by the arithmetic, not by a guard; a guard written
  for it can never fire, and its presence is a sign of a transcribed control flow
  rather than a derived rule.
- **No zero-remainder branch is needed — and no `remainder < 1` invariant is
  available either.** At `ring_remainder = 0` the two `ring_hi` terms
  carry the exact factor `0`, so the sum collapses — the two lattice
  neighbours coincide and the discarded products are exactly zero — to a 1-D
  blend along source row `ring_lo`. (*Bit-exactly for this formulation, and
  equal only up to ULPs against one that does not floor.* The collapse here is
  exact because [the `1e-6` snap](#locate-epsilon-snap) floors the **position**,
  so a sub-epsilon remainder never reaches the kernel. A formulation that keeps
  the fractional weight instead — and merely lets the two lattice neighbours
  coincide — evaluates a four-term sum with a tiny non-zero weight for
  `remainder ∈ (0, 1e-6)` where this one evaluates a two-term sum. Algebraically
  identical, not bit-identical; the discrepancy is bounded by `1e-6` times the
  row spacing and is below any measurable quantum, so it is not a divergence —
  but do not quote "bit-exact" at it, because §8.9.5.4(g).5 makes the
  *expression* part of the contract elsewhere.) At `chain_remainder = 0` it
  collapses to a 1-D blend down source column `chain_lo`, and when both vanish it
  is a verbatim copy of `S(i, ring_lo, chain_lo)`. **This 1-D collapse is the
  consequence used repeatedly below**: it is how the rim row becomes a pure
  `k`-axis read, and the condition for it is `ring_remainder = 0`, never anything
  about `j` being a boundary index.

  The mirror-image caution belongs here too, because it catches people the other
  way round: a remainder of **exactly `1` is routine, not exceptional**. Any query
  fraction landing exactly on a source sample makes [`locate`](#source-position-locate)'s
  division come out `1.0` — the [rim trace](#rim-j-coordinate) below does it
  deliberately, at the query `1` — so a `debug_assert!(remainder < 1.0)`, written
  in the belief that a "fraction across a span" is half-open, fires on this
  guide's own `locate`. The kernel needs no such invariant: at
  `chain_remainder = 1` the two `chain_lo` terms carry the exact factor `0` and
  the read is column `chain_hi`, the same value the `(chain_lo + 1, 0)` spelling
  would have produced. The remainder's range is `[0, 1]`, closed at both ends;
  only the `j` axis narrows it, and only by excluding `1`
  ([the representation remark](#locate-representation)).
- **It is a four-term sum in `f32`, and the accumulation order is the only part
  of it that is not fixed by the algebra.** Two of the four terms are exactly zero
  whenever a remainder vanishes (or equals `1`), so order cannot matter there; on
  a genuine interior read it can, at the last ULP. Treat the value as spec and the order as a
  tie-breaker to match only if you are chasing a bit-exact comparison
  (§8.9.5.4(g).5 is where that kind of obligation is stated and why it bites).

<a id="rim-j-coordinate"></a>

> **The rim's own `j` coordinate — `j*_rim = N − locate(1, g_{i−1})`, and it is
> zero only when the *previous* chain's source table does not saturate.** This
> is the rule the rest of this subsection's rim statements quietly assume, and
> the one [§8.9.5.4](08-09-05-03-outer-miter-cap.md#degenerate-arc-chord) is entirely about.
>
> The emitted rim sample `(i, 0, k)` is the `j = 0` row of the two-axis read
> above — not a separate 1-D rule. Substituting `j = 0` into the `j` line gives
> the query `f^{(i−1)}_{segments}`, which is `1` for **every** normalised target
> table, saturating or not. So the rim's source row is
>
> ```text
>    pos_j |_{j = 0}  =  j*_rim  =  N − locate( 1 , g^{(i−1)} )
>                                =  N − min { m : g^{(i−1)}_m == 1 }
> ```
>
> — a quantity of the **neighbouring** chain, with nothing of chain `i` in it.
> Note that it is an **integer** position, with `ring_remainder = 0` on the rim row
> identically, no epsilon involved and no dependence on the [`1e-6`
> snap](#locate-epsilon-snap). Worth tracing once in the [pair
> representation](#source-position-locate), because it is a clean demonstration
> that the two integer spellings really are interchangeable: at the query `1` the
> division comes out `1.0` exactly (numerator and denominator are the same
> number), so `locate` returns the pair `(p − 1, 1)` for `p = min { m : g_m = 1 }`
> — the *upper*-endpoint spelling, with a remainder of `1`, not `0`. The inner
> snap declines it (`1 ≮ 1e-6`), the reflection maps it to `(N − p, 0)`, and the
> outer snap is the identity on a zero remainder. The rim row's integrality comes
> out of the reflection's exact index arithmetic, not out of an epsilon.
>
> **The collapse condition.** `j*_rim = 0` exactly when `g^{(i−1)}_{N−1} < 1`,
> i.e. when chain `i−1`'s source polyline still has strictly positive length in
> its final span. That holds for every well-conditioned chain, which is why the
> rim normally *is* the pure `k`-axis 1-D read-back of §8.2.2.1.1 step 3 — with
> `j*_rim = 0` and `ring_remainder = 0` the kernel's [1-D collapse](#two-axis-kernel)
> leaves a blend along source row `0`, and source row `0` **is** the profile
> polyline `Q_m`. The collapse is a theorem about well-conditioned tables, not a
> rule of the fill.
>
> **When it fails, the rim leaves the profile polyline entirely.** If chain
> `i−1`'s source table saturates at `p < N`, then `j*_rim = N − p > 0` and chain
> `i`'s rim samples are lerped along **row `N − p` of the relaxed net** — an
> interior grid row, which lies inside the cap and is not on the profile curve,
> not on its chord polyline, and not reachable by any 1-D read of chain `i`'s own
> chain. The emitted rim is still a chain of `segments + 1` points between the
> two boundverts, still the right count, still stitched to the same interior —
> it is simply somewhere else. **Nothing in the census, the ring split, or the
> face count changes**, which is exactly what makes this failure mode quiet.
>
> **Only the first `⌊segments/2⌋` rim samples can move this way.** The block
> loop of the resample computes `(i, j, k)` for `j = 0 … ⌈segments/2⌉ − 1` and
> `k = 0 … ⌊segments/2⌋`, so chain `i`'s rim is produced in **two halves by two
> different sub-patches**:
>
> ```text
>    k = 1 … h            block i,   row j = 0,  source row  pos_j = j*_rim = N − p_{i−1}
>                                                source col  pos_k = locate(f_k^{(i)}, g^{(i)})
>
>    k = h+1 … segments−1 block i+1, column k = 0,  via (i, 0, k) ≡ (i+1, segments−k, 0)
>                                                source col  pos_k = 0
>                                                source row  from chain i's OWN table
>
>       h = ⌊segments/2⌋ ;  p_{i−1} = locate(1, g^{(i−1)})
> ```
>
> The second half is computed by the `j` axis of the *next* block, whose query
> is `f^{(i)}_{segments − j} = f^{(i)}_k` against `g^{(i)}` — chain `i`'s own
> pair of tables. With `pos_k = 0` the kernel's [1-D collapse](#two-axis-kernel)
> leaves a blend down the `k = 0` column of sub-patch `i+1`, and that column is,
> by the storage aliasing, chain `i`'s own profile polyline read from the far
> end. So **the second half reproduces the 1-D read-back algebraically, at every
> `segments`, whatever any table does**; only the first half carries a foreign
> ring position.
>
> **This is the mechanism behind "mirror-symmetric junction, mirror-asymmetric
> cap" ([§8.9.5.4(d)](08-09-05-03-outer-miter-cap.md#mirror-asymmetric-cap)).** One chain's two rim
> halves are computed by two different sub-patches, against two different `j`
> coordinates, from two different chains' tables. There is no arithmetic reason
> for them to be reflections of each other, and when `p_{i−1} < N` they are not
> — the first half is displaced into the interior and the second half is not.
> A junction can be invariant under a reflection that swaps its two chains and
> still emit a cap that is not, because the reflection does not swap "the block
> that owns my first rim half" with "the block that owns my second".
>
> <a id="rim-not-on-polyline-caution"></a>
>
> **Standing caution — the hypothesis that produced the bug.** Earlier forms of
> this subsection and of §8.2.2.1.1 step 3 licensed the reading *"the emitted rim
> is a 1-D chord-fraction read-back along the source polyline, so a fill may
> finalise each chain's emitted chain from the profile alone, before any cap net
> or index table exists."* That reading is **true whenever every chain's source
> table is non-saturating**, which is every fixture a well-conditioned suite is
> likely to contain — and it is **false exactly in the regime §8.9.5.4 is
> about**. An implementor who took it faithfully produced a divergence that is
> invisible on the census, invisible on the ring, invisible on the interior, and
> confined to `⌊segments/2⌋` rim vertices per chain.
>
> Two inferences to refuse, because both are locally sound and jointly wrong:
>
> - *"The rim is on the profile polyline, so it can be computed from the
>   profile."* The rim is on the profile polyline **as a consequence of**
>   `j*_rim = 0`, and `j*_rim` is a property of the **neighbouring** chain. A
>   chain's rim is therefore not a function of that chain.
> - *"A degenerate chain's own rim is the degenerate point either way, so a
>   collapsed chain cannot hurt the rim."* It does not hurt **its own** rim; it
>   hurts its **successor's**, through `g_{i−1}`. The chain that is displaced is
>   never the chain that is degenerate.
>
> The structural consequence for a fill: a chain's emitted rim vertices are
> **shared** with the beveled edge's cross-section, so they are the same
> vertices the edge strip consumes — but they cannot be minted until the cap's
> source net and **both** neighbours' index tables exist. The reference mints
> them from the down-resampled net, and every rim vertex except the two
> boundverts comes out of that net rather than out of the profile.

<a id="even-mid-index"></a>

> **At an even `segments` the mid index `h = segments/2` is read off the chord table
> like every other index. The ONLY quantity pinned to the dense mid is the welded
> centre.** This is the single rule of (d) an implementation is most likely to get
> wrong, because the wrong version is *derivable* from two true statements sitting a
> few paragraphs apart, and because it is the identity on every fixture a
> circular-profile symmetric-corner test suite is likely to carry.
>
> **The tempting wrong rule.** At an even count §8.5.2's rules 3 and 4 put a whole
> row and the centre on the coordinate `h`: `(i, h, k) ≡ (i−1, k, h)` for `k < h`,
> and `(i, h, h) ≡ (0, h, h)` for every `i`. (Rule 3's `k < h` guard is not
> decorative — the two rules partition the row, they do not overlap on it.) Read
> casually, that says two neighbouring
> sub-patches "both have to resolve `h`", which invites an implementation to force
> the mid entry of every chain's index table to the dense mid — on both axes —
> so the two blocks are guaranteed to land on the same dense column:
>
> ```rust
> // WRONG. Do not do this.
> let mut index = chord_fraction_indices(target_chain, source_chain);
> if segments % 2 == 0 {
>     index[segments / 2] = source_resolution as f32 / 2.0;   // "so the seam agrees"
> }
> ```
>
> **Why it is unnecessary.** Nothing needs reconciling, because index-canonicality
> already did it. Every triple has exactly one [index-canonical
> representative](08-05-00-adj-fill.md#index-canonical), and the whole grid is computed *only* at
> canonical triples. Sector `i` never computes its own `j = h` row: that row **is**
> sector `i−1`'s seam column `k = h`, evaluated once, with sector `i−1`'s own pair of
> tables. There is no second evaluation to disagree with, so there is nothing for a
> pin to protect. (This is the practical payoff of the canonical-representative
> discipline §8.5.2 insists on; an implementation that instead visits every triple
> and pins indices to keep the duplicates consistent has paid twice for a problem it
> created.)
>
> **Why it is wrong.** The `k` axis is parametrised against the chain's chord
> fractions precisely so that an interior column stands over the dense polyline where
> its **own rim sample** stands — the interior meets the rim it is stitched to. The
> rim vertex at the head of the seam column is chain `i`'s emitted sample `h`, which
> the two-axis read places at `k`-axis source position `locate(f_h, g)`, and `f_h` is
> **not** `1/2` on a skewed cell. Pinning the column to the dense mid stands it over a
> different point of the source polyline from the rim vertex it is stitched to — it
> breaks exactly the property (d)'s parametrisation exists to supply. (The rim
> vertex's *own* `k` position comes from the same table, so an override does not
> merely mis-stitch the column: it moves the rim sample at `k = h` as well. Both are
> divergences; the fingerprint below counts only the interior ones, for the reason
> given there.)
>
> **What *is* pinned.** The welded centre `(i, h, h)` is the dense net's own centre
> vertex — the **source**-grid sample `(N/2, N/2)`, named by its *source* index so
> that an implementation never has to re-derive it from the target index `h` or from
> either table — taken **verbatim** at every even target, and as its own rule rather
> than as a consequence of where the two tables happen to land. The observable
> consequence is that the even welded centre is a function of the **source**
> resolution `N` alone and is **independent of `segments`**; see the band table below.
> At an **odd** target the rule does nothing, because there is nothing for it to
> place: no sample lands on the sector centre, the interior closes with a central
> `s`-gon instead (§8.5.5.4, §8.5.5.5(e)), and every interior sample — the `s` that
> ring the hole included — is an ordinary chord-table read like any other. This is
> the general form of the `segments = 2` parenthetical in the ["always subdivides at least
> once"](#always-doubles-once) blockquote below and of §8.9.5's "keeps the subdivided
> centre verbatim". Neither of those is evidence for a mid-*index* pin: they are
> statements about **one vertex**, and generalising them to the coordinate `h`
> displaces `s · (h − 1)` others.
>
> **Why the wrong rule hides.** Pinning is the identity in five common situations,
> and a suite built only out of them cannot see the difference:
>
> - **A mirror-symmetric profile cell.** Then `f_h = 1/2` on the target polyline and
>   `g_{N/2} = 1/2` on the source one, so the table already reads `N/2`. Every
>   equal-sector ring is in this class — the cube corner, a regular `n`-fan with
>   evenly spaced beveled spokes, `barrel_tube(6)`'s v12 ring.
> - **`segments` a power of two — and *at least* `4`.** At `4, 8, 16, …` source and
>   target tables are the *same* table, so the read is exact at every index, `h`
>   included. Do **not** extend the bullet to `2`: the general fill's source
>   resolution carries a floor of `4` (§8.2.2.1.1's gate (i), and the ["always
>   subdivides at least once"](#always-doubles-once) blockquote below), so
>   `segments = 2` *does* resample (`4 → 2`) and its two tables genuinely differ.
>   It is quiet for an unrelated reason — `h = 1`, so the displaced set `s · (h − 1)`
>   is empty whatever the tables say.
> - **The polyline exponents.** On a straight chain (`r = 1`, the
>   [exponent-snap](08-06-00-profile-sampling.md#exponent-snap) line window) equal parameter steps are equal
>   chords in **any** affine image of the cell, so both tables are uniform and every
>   index reads exactly. `square` and `square-in` are quiet on this account only in
>   **edge** mode, where (f.4)/(f.5) route the corner away from this kernel
>   entirely; the **vertex**-mode square-in corner takes the ordinary (a)–(e) grid
>   ([(f.4b)](08-05-05-05e-parity-and-profile-variants.md#square-in-vertex-grid)), resamples to non-power-of-two counts like any
>   other, and is exempt only for the reason the vertex-mode bullet below gives.
> - **Odd `segments`.** There is no `h`-shared coordinate at all — the centre is an
>   `s`-gon, not a welded vertex — so the pin has nothing to bite on.
> - **Vertex mode, until the slide is clamped.** §8.11.2 puts every vertex-mode
>   cell's `mid` **control point** at the corner vertex itself, and §4's ring slides
>   *every* incident edge by the same `offset` — so both control-point legs
>   `|corner − start|` and `|corner − end|` are `offset` and the cell is
>   mirror-symmetric **by construction**, which is the first bullet reached
>   structurally rather than by luck of the fixture. What breaks it is anything that
>   makes the slide distances unequal: §4.1's edge-length clamp, [W] per-element
>   weights, and the non-`OFFSET` `offset_type`s.
>
>   Two quantities get called "the chord ratio" here and they are **not** the same
>   number off a symmetric cell, so keep them apart before reproducing anything: the
>   **control-leg** ratio `|corner − start| / (|corner − start| + |corner − end|)`,
>   which is what the "both legs are `offset`" argument is about, and the
>   **emitted-mid** ratio `|m − start| / (|m − start| + |m − end|)` taken at the
>   coarse `segments = 2` rim sample `m` — the latter being what this subsection's
>   tables report and what the rule keys on. Both are exactly `½` on a symmetric
>   cell (which is all the rule needs); off it they separate by the emitted mid's own
>   displacement from the legs' midpoint, and by how much depends on the exponent.
>
>   **Measured** on the tall hexagonal pyramid's base vertex `0` (two base edges of
>   length `1.5`, one apex spoke of length `3.354`), `segments = 2`:
>
>   ```text
>                                          the two skewed cells (the third reads ½)
>      offset profile  ring slides      control-leg        emitted-mid
>      0.5    0.9      0.5, 0.5, 0.5    ½        / ½       ½        / ½
>      0.5    0.0      0.5, 0.5, 0.5    ½        / ½       ½        / ½
>      1.6    0.9      1.49995 ×2, 1.6  0.483863 / 0.516137  0.483514 / 0.516486
>      1.6    0.0      1.49995 ×2, 1.6  0.483863 / 0.516137  0.483863 / 0.516137
>   ```
>
>   `1.49995` is §4.1's `SLIDE_CLAMP_GAP = 5·10⁻⁵` taken off the `1.5` base edge; the
>   apex spoke is long enough to slide the full `1.6`. The third cell — the one
>   spanning the two clamped base edges — stays at exactly `½`; the two straddling
>   the apex spoke are the skewed pair. Note that the control-leg ratio is exactly
>   `1.49995 / 3.09995 = 0.483863` and is **derivable**, while the emitted-mid ratio
>   is not: at the curved exponent it sits `3.5·10⁻⁴` off it, and at the square-in
>   exponent `profile = 0` it lands back on it exactly. A reader who derives one from
>   the other and finds a mismatch has found the exponent, not a stale figure.
>
>   So vertex mode is quiet because of the ring, not because of routing, and a
>   clamped vertex bevel is inside this rule's blast radius. Asserted — slides, both
>   ratio families, and the "unclamped is symmetric / clamped is not" non-vacuity
>   guard — by
>   `adj_cap_vertex_mode_cell_is_symmetric_by_ring_construction_until_the_slide_clamp`
>   in `bmesh-compat-tests/tests/bevel_adj_boundary_resample.rs`.
>
> <a id="f32-coincidence"></a>
>
> **Coinciding *mathematically* is not coinciding in `f32`, and the innermost seam
> entry is where that bites.** Every coincidence above is an identity in real
> arithmetic — on a mirror-symmetric cell the table's `h` entry *is* `N/2` — so
> dropping a mid-pin looks like a guaranteed no-op on the whole symmetric half of any
> fixture set. It is not. The entry is produced by accumulating chord lengths and
> dividing, which **may** land it within an ulp or two of `N/2` rather than on it, and a
> bilinear read at `N/2 ± ε` can round into the neighbouring `10⁻⁵` position bucket.
> ("May", not "does": at some counts the accumulation hits the source sample
> bit-exactly and the entry really is `N/2`, in the upper-endpoint spelling
> `(N/2 − 1, 1)`. [The station table](#epsilon-at-the-mid) measures four such counts
> of eight. That is a reason to read the remainder rather than assume either way —
> it is not a reason to reinstate the no-op reading, which fails at the other four.)
> The exposed vertices are the **innermost** seam entries `(i, h − 1, h)` — the `s`
> neighbours of the welded centre. That they are the exposed ones is an **observation**,
> not a derivation: this guide does not claim a mechanism for why the innermost row and
> not another, and in particular the naive "the samples crowd there" story is backwards
> (closer source samples map a given index perturbation to a *smaller* position error,
> not a larger one). **Observed:** on the mirror-symmetric cube corner at
> `segments = 12` with a custom profile, exactly those `s = 3` vertices land `1`
> quantum off the reference while every other cap vertex is exact.
>
> So treat "the symmetric case comes out bit-identical" as a constraint on *how* the
> index is computed — match the accumulation, or snap — and not as something the
> identity hands you.
>
> **Before choosing a window, read [the epsilon's metric](#epsilon-metric): the
> reference already snaps here, and the slot is not empty.** The rule stated at
> [`#locate-epsilon-snap`](#locate-epsilon-snap) occupies exactly this position in
> the pipeline — it is applied to these same index values — so a snap adopted from
> the bullets below is not a free addition sitting beside the reference's behaviour;
> it either *is* that behaviour or it *replaces* it. Two specifics the bullets do
> not carry and cannot be weakened by them: the reference's window is a constant
> fraction of a source **span** — measured on the span **remainder**, not on a
> position value — rather than a constant number of **ULP** (the two cross over
> exactly at source position `4` and disagree in opposite directions on either side
> of it, so a ULP window is *narrower* than the reference near `0` and *wider* from
> `4` up, by `7.6×` at the dense mid of a net with `N = 32` and `15×` at `N = 64`);
> and the window is **two-sided on the `j` axis only** — a `k`-axis position a hair
> *below* a whole source sample is not snapped by the reference at any position, and
> snapping it is a divergence rather than a hardening. The bullets below govern a
> snap's **key** and price its **width**; `#epsilon-metric` fixes its **unit**, its
> **representation**, and its **sidedness**.
>
> Two claims an earlier form of this paragraph carried are **retired**, because they
> were properties of a collapsed-float spelling rather than of the reference: that
> the reference's window is "sub-ULP and therefore inert" at the dense mid of a
> large net, and that a ULP window is therefore the *stricter* rule there. Neither
> holds. The reference fires on a remainder under `1e-6` at **every** index, with no
> inert stretch anywhere on the axis; what varies with the index is a collapsed
> `index as f32 + rest` spelling's *effective* window, and it varies by wobbling —
> `+43%` at index `8`, `−5%` at `16`, `+281%` at `64` — not by decaying. See
> [Consequence 1(b)](#epsilon-pair-representation), which is the reason the mid
> entry's `f32` behaviour is a **representation** question before it is a **window**
> question.
>
> **If you snap, carry the guard with the remedy**, because a
> loosely-specified snap *is* the wrong rule of this subsection wearing a different
> hat:
>
> - **ULP-scale only.** A window of a few ulps around a whole source sample. It will
>   capture *some* genuinely skewed reads at any width — see the bound below, which is
>   what makes that acceptable — but the cost it licenses grows linearly in the width,
>   so keep the width at the scale of the residual you are cleaning up and no larger.
> - **Applied uniformly to every emitted entry**, keyed only to that entry's own value.
> - **Never keyed to `h`, to `N/2`, or to `segments` parity.** A snap that fires only
>   at the mid index is the pin, restored.
>
> **What makes such a snap safe is a bound on its *consequence*, not a separation
> between the two populations of index.** The separation argument is the tempting one
> and it is **false**, so it is worth spelling out before giving the argument that
> holds.
>
> **The snap does move genuinely skewed indices — that is not a bug in the window, it
> is unavoidable at any width.** Swept over bulge × profile × `segments = 4 … 256` on
> a valence-3 cap ring, a 4-ulp window snaps a *nonzero real* mid-index skew onto the
> dense mid in **1797 configurations** (`3508` of `783 240` emitted indices moved, all
> by `≤ 4` ulp). The reason is that the margin *in ulps* is not a constant of the
> rule: the genuine deviation of the mid entry from `N/2` scales, in index units, as
> `C(skew) · N · (1/segments² − 1/N²)` (the same law this subsection's magnitude
> formula reports in position units), while one ulp of an index near `N/2` scales as
> `N · 2⁻²⁴`. The `N`s cancel and what is left is
>
> ```text
>    margin (ulps)  ~  C(skew) · 2²⁴ · ( 1/segments² − 1/N² )
> ```
>
> which **collapses both at large `segments` and at mild skew**. Measured on that
> ring, worst mid-entry deviation in ulps:
>
> ```text
>    bulge 0.9    segments   6 → 12972    30 → 120    62 → 15    126 → 6    254 → 3
>    bulge 0.6    segments   6 →  1604    30 →  18    62 →  1    126 → 2    200 → 5
>    bulge 0.52   segments   6 →   298    30 →   3    62 →  3    100 → 2    200 → 0
> ```
>
> A real skew is inside a 4-ulp window at `bulge 0.9 / segments 254` and again at
> `bulge ≈ 0.52 / segments ≈ 30`, both well inside the range `segments` accepts. A
> reading like "the window is hundreds of times narrower than the closest real skew"
> is what you get by sampling that surface only at `segments ≤ 20` and at strong skew;
> it is a statement about a fixture and a count range, not about the rule.
>
> **The bound that does hold is scale-free, and it is stated on the emitted position —
> which is what canonical comparison actually sees.** A `k`-ulp window moves an index
> near `N/2` by at most `k · ulp(N/2) = k · N · 2⁻²⁴`. The index-to-position map is
> piecewise linear on the source polyline, so its exact Lipschitz constant is that
> polyline's **largest** chord `s_max` — not its mean `L/N`, which is a lower bound on
> the derivative and would make the "bound" below an estimate rather than a bound.
> Writing `ρ = s_max · N / L ≥ 1` for the polyline's spacing non-uniformity, the two
> `N` factors cancel:
>
> ```text
>    | Δposition |  ≤  k · N · 2⁻²⁴ · s_max  =  k · ρ · L · 2⁻²⁴
>
>       L     = arc length of the source chain the index reads along
>       s_max = its largest chord;  ρ = s_max·N/L  ≥ 1  its non-uniformity
>       independent of N, of segments, and of the cell's skew
> ```
>
> So the *most* a snapped skewed index can cost is a fixed fraction `ρ · 2⁻²⁴ · k` of
> the chain it lives on, whatever the count and however mild the skew that got
> captured. `ρ` is the one empirical term, and it is small and settles with
> refinement: measured on the reference's own emitted polylines over
> `profile ∈ {0.25, 0.5, 0.7, 0.9}` × `N ∈ {8, 16, 32, 64}` on both a skewed and a
> mirror-symmetric ring it reads at worst `1.347` (exactly `1` at the straight-line
> exponent), and it does **not** drift upward with `N`. At the landed `k = 4` that
> makes the bound `≲ 1.35 · L · 2⁻²²` — at worst `0.143` of a `10⁻⁵` position quantum
> on every chain measured. Asserted, including the `N`-stability that carries the
> scale-freedom, by
> `adj_source_profile_polyline_chord_spacing_is_near_uniform_across_source_resolutions`
> in `bmesh-compat-tests/tests/bevel_adj_boundary_resample.rs`.
>
> **Measured end to end**, over bulge `∈ {0.5, 0.505, 0.52, 0.6, 0.9}` ×
> `segments ∈ {6, 10, 12, 20, 30, 62, 100, 126, 200}`, in `10⁻⁵` position quanta: the
> snap moves no emitted position by more than **`0.033` quanta**, against **`81.6`
> quanta** for the forbidden mid-pin on the same configurations. That is three and a
> half orders of magnitude, and — unlike the ulp figure — the ratio does **not** decay
> with `segments`. At `ρ · L · 2⁻²²` the snap first reaches a whole `10⁻⁵` quantum
> only for `L` of order a few tens; a chain that long carries coordinates whose own
> single-ulp spacing `|x| · 2⁻²³` is already within a small factor of a quantum, so
> the canonical comparison is noise-dominated before the snap becomes visible.
>
> **Justify a snap by bounding its positional consequence; never by quoting a ulp
> gap.** A ulp-gap margin is fixture-local — it holds at the counts and skews it was
> measured at and silently fails elsewhere — and its natural failure mode is exactly
> the one this subsection exists to prevent: a future reader, finding the "margin"
> comfortable on the fixture in front of them, widens the window until the snap is the
> mid-pin restored under another name. A bound of the form `k · ρ · L · 2⁻²⁴` is
> checkable at any `segments`, any `N`, and any fixture, and it prices the window
> honestly: it says what the snap may cost, not that it costs nothing.
>
> **The bound prices the window's *width*; the three bullets above police its *key*,
> and the bound does not substitute for them.** A rule keyed to `h`, to `N/2`, or to
> `segments` parity obeys the same arithmetic *while* its window stays a few ulps
> wide — but it has no reason to stop there, because the argument that motivates it
> ("the mid coordinate is shared, so make it agree") argues just as well for firing
> unconditionally. At that point the displacement is no longer ulp-scale: it is the
> thousands-of-ulps column of the table above, and its cost is this subsection's whole
> `s · (h − 1)` displaced set at tens of quanta a vertex. A snap keyed only to the
> entry's own value cannot grow that way — its sole free parameter is a width, and a
> width is something you can price.
>
> **The fingerprint, if you suspect it.** The defect is confined to the **seam
> columns**: the canonical triples `(i, j, h)` for `j = 1 … h−1`, i.e. exactly
> `s · (h − 1)` cap vertices, with the welded centre **excluded** and the rim row
> `j = 0` **excluded** too. (That last exclusion was measured against a backend
> that emits its rim from §8.2.2.1.1's 1-D read-back, where no interior index
> override can reach it. In the **reference**, the rim is the `j = 0` row of the
> same two-axis read (["The rim's own `j` coordinate"](#rim-j-coordinate)), so a
> mid-index override on the `k` table *would* move the rim sample at `k = h`.
> Read the exclusion as a fingerprint of that particular defect, not as a
> statement that the rim is unreachable from the tables.) Geometrically they are the `s` interior grid lines
> that run inward from each chain's mid rim sample — on a flat fan they are visibly
> the rays lying along the beveled spokes.
>
> ***Which* vertices move is the identifying half; the sawtooth is corroboration.**
> Do not reach for "this is the only rule keyed to both resolutions at once" —
> §8.2.2.1.1's emitted-rim read-back is keyed to both by construction (source table
> at `N`, target table at `segments`; [§8.9.5.4(c)](08-09-05-03-outer-miter-cap.md#degenerate-arc-target-table) is
> a whole subsection on that pairing), so a sawtooth in `segments` alone does not
> single this rule out. The displaced *set* does: centre clean, exactly the `s`
> interior seam columns moved, and the rim clean **on a backend whose rim comes from
> the 1-D read-back** (the caveat above). A backend that emits its rim from the net
> and then also pins the mid index shows `s` extra moved rim vertices; that is the
> same defect with one more symptom, not a different one.
>
> Its magnitude is the second-order discrepancy between a chord table taken at
> `segments` and one taken at `N`, so it scales as
>
> ```text
>    displacement  ~  offset · C(cell skew, exponent) · ( 1/segments² − 1/N² )
>
>       for EVEN segments >= 4,   N = next power of two >= max(4, segments)
> ```
>
> **The domain is exactly "even `segments ≥ 4`", and the law is asymptotic within
> it.** Five things to keep straight before quoting a number out of it:
>
> - At **`segments = 2`** the expression evaluates to `1/4 − 1/16` — a large
>   number — while the true answer is exactly `0`, because `h = 1` empties the
>   displaced set `s · (h − 1)`. The two tables *do* differ there (the `4 → 2`
>   resample runs); there is simply no seam column for them to displace.
> - At **odd `segments`** there is no shared coordinate and no welded centre, so the
>   quantity has no referent at all; feeding `3` in produces a number of nothing.
> - The **zero set** over the domain is therefore exactly the power-of-two counts
>   `segments ∈ {4, 8, 16, 32, …}` (source table = target table), plus *every* count
>   on a ring all of whose cells are mirror-symmetric and *every* count at the line
>   exponent (both are `C = 0`).
> - **Within** one `N` band the law's *ratios* are accurate — measured
>   `1 : 0.720 : 0.511 : 0.356` (from the **unrounded** readings; the rounded table
>   below gives `1 : 0.731 : 0.538 : 0.346`) against a predicted
>   `1 : 0.722 : 0.517 : 0.360` over `segments = 18 … 24` in measurement (1) below.
> - **Across** bands a single constant `C` is only a rough fit, and at `segments = 6`
>   it over-predicts on **both** rings measured below — **same sign, two very
>   different magnitudes**, not opposite senses. Any "misses by `k×`" figure is
>   normalisation-dependent, so name the normalisation with it. Normalising at the
>   `6 : 12` pair, where the law predicts a ratio of exactly `4.00`: measurement (2)'s
>   flat fan reads `114 : 31 = 3.68` (law high by `1.09×`) and the pyramid's `0.5805`
>   cell in measurement (1) reads `45 : 32 = 1.41` (law high by `2.8×`). Normalising
>   at `segments = 10`, at `18`, or anywhere in the tail puts both on the same side
>   again. What genuinely differs in *sense* between the two rings is how the next `N`
>   band opens: the pyramid ring **rises** `45 → 59` across the `8 → 16` boundary while
>   the fan **falls** `114 → 60`. So do not use the law to predict an absolute
>   magnitude, and in particular do not infer that a new `N` band must open *below*
>   the previous band's first entry — one of the two rings below measurably does the
>   opposite.
>
> What survives all of that, and is what a diagnosis should key on: the value is
> **exactly zero at every power-of-two `segments ≥ 4`**, non-zero at every other even
> count on a ring with a skewed cell, and **jumps back up** at each `N` boundary
> instead of falling monotonically.
>
> **Measured, two ways.** Measurement (1) reads the disputed quantity straight off
> the reference and needs no second backend; it is the one that *separates* the two
> readings. Measurement (2) is the divergence a wrong reading actually emits into the
> cap, and needs two backends to see. They agree, and (1) bounds (2) wherever both sit
> above the quantum floor.
>
> **(1) The mid coordinate itself, from the oracle's output alone.** This
> measurement reads the **rim** and needs the rim to be a faithful probe of the
> shared table. Two conditions make it one on these fixtures, and both must be
> stated because an earlier form of this justification asserted a third that is
> false ("no interior override touches the rim" — a mid-index override *does* move
> the rim sample at `k = h`, since the rim's own `k` position is read from the same
> table). What actually licenses the probe here is: (a) the fixtures are
> well-conditioned, so `j*_rim = 0` on every sector and the rim row **is** the pure
> `k`-axis read along the source polyline ([`#rim-j-coordinate`](#rim-j-coordinate));
> and (b) the quantity compared is the *reference's own* rim against the *reference's
> own* power-of-two rim, so no override is in play on either side. Given those, the
> rim is exactly a read-out of the shared table's `h` entry: the emitted rim sample
> `h` at an even `segments` sits, by construction, at
> chord fraction `f_h` of the source polyline, and the emitted rim sample `N/2` of the
> run at `segments = N` **is** the source polyline's vertex `N/2` (a power-of-two
> target resamples nothing). Their separation is therefore precisely the distance
> between where the chord table sends the mid coordinate and where a mid-pin would
> send it — **zero if and only if the table's `h` entry is `N/2`**. On the tall
> hexagonal pyramid's apex with spokes `0/1/3` beveled (spans `1/2/3` base faces),
> `offset = 1.2`, `profile = 0.9`, `miter_inner = miter_outer = SHARP`, whose three
> coarse cells have emitted-mid chord ratios
> `|m − start| / (|m − start| + |m − end|)` of `0.5000`, `0.5805` and `0.5968`
> (listed **ascending**, as the pin and the parity matrix list them):
>
> ```text
>    segments               6    10    12    14    16    18    20    22    24
>    N                      8    16    16    16    16    32    32    32    32
>    cell 0.5000 (symm.)    0     0     0     0     0     0     0     0     0
>    cell 0.5805           45    59    32    14     0    26    19    14     9
>    cell 0.5968           32    37    20     8     0    15    11     8     5
> ```
>
> (worst-axis separation, `10⁻⁵` position quanta.) **The rows are not transposed, and
> the displacement is not monotone in skew.** The *less* skewed of the two cells —
> `0.5805`, at `|ratio − ½| = 0.0805` — moves about `40 %` **more** than `0.5968` at
> `0.0968`, at every count. The `C` of the law is a function of the whole cell's shape,
> not of `|ratio − ½|` alone, so a reader checking "bigger skew ⇒ bigger number" will
> conclude the table is mislabelled when it is not. What the rows *do* share is the
> zero at `16` and the sawtooth.
>
> The **symmetric** sibling of the
> same apex — spokes `0/2/4`, spans `2/2/2`, all three cells at chord ratio exactly
> `0.5000` — reads `0` on every chain at every one of those counts, as does the flat
> fan's equal-sector `0°/120°/240°` ring. Note the `45 → 59` **rise** across the
> `N = 8 → 16` boundary: the asymptotic law would open the `N = 16` band *below* `45`,
> and on this ring it measurably does not. That is the law's neglected higher-order
> term at `segments = 6`, not a broken rule, and it is why the domain note above
> forbids using the law as an absolute predictor.
>
> **(2) The cap-vertex displacement, backend against backend.** On
> `triangulated_fan(12)`, `offset = 0.8`, `profile = 0.7`,
> `miter_inner = miter_outer = SHARP`, three-spoke `0°/90°/150°` ring (sector spans
> `90°/60°/210°`; coarse cell chord ratios `0.4079 / 0.5545 / 0.6179`, every one
> skewed), worst cap-vertex displacement in `10⁻⁵` position quanta between a
> table-reading fill and a mid-pinning one:
>
> ```text
>    segments      6    10    12    14    16    18    20    22    24    28    30
>    N             8    16    16    16    16    32    32    32    32    32    32
>    measured    114    60    31    12     1    22    16    12     8     4     2
>    law         114    57    28    11     0    20    14    10     7     3     1
>    (1) here    184    81    40    16     0    27    19    14    10     4     2
> ```
>
> The law row is the displacement formula normalised to the `segments = 6` entry. On
> **this** ring it tracks the measurement across two `N` bands including the jump at
> `segments = 18` — but read the agreement per entry, not as one headline percentage:
> `12` vs `10` is 20 %, `4` vs `3` is 33 %, `2` vs `1` is 100 %, and `1` vs `0` is
> unbounded. What the tail confirms is the law's *shape*, not its digits; and the
> pyramid ring above misses the same law in the **same** direction but by a much
> larger factor — normalised at the `6 : 12` pair the law is high by `1.09×` here and
> by `2.8×` there (see the domain note above, which names the normalisation).
> **`≤ 1` quantum is this measurement's floor, not a signal:** one quantum
> is one canonical position bucket (§9), i.e. the f32 tie granularity, so the `1` at
> `segments = 16` sits at a count whose exact answer is `0`.
>
> The third row is measurement (1) run on this same ring, and it is what ties the two
> together: it is `1.0×`–`1.6×` the cap-vertex row at every count **except**
> `segments = 16`, whose exact answer is `0` and where the cap row's `1` is the
> quantum floor rather than a reading. Entry for entry the ratio runs
> `1.61 / 1.35 / 1.29 / 1.33 / — / 1.23 / 1.19 / 1.17 / 1.25 / 1.00 / 1.00`,
> narrowing monotonically as `segments` grows within each band; the trailing `1.00`s
> at `28` and `30` are two small integers agreeing, so read them as consistent rather
> than as evidence of a ratio. The two rows share their zeros and their sawtooth.
> That ordering is the expected one — (1) is the
> discrepancy at the rim, and the seam column is its attenuated image running inward,
> pinned at both ends (the rim, which does not move, and the welded centre, which does
> not either).
>
> On the four-spoke `0°/60°/180°/240°` ring of the same fan the count of displaced
> vertices is `8, 16, 20, 24, 32, 36` at `segments = 6, 10, 12, 14, 18, 20` —
> `s · (h − 1)` exactly, six counts running, with the welded centre agreeing to `0`
> quanta at every one of them. Displacement is **linear in `offset`**
> (`4 / 7 / 14 / 28` quanta at `offset = 0.05 / 0.1 / 0.2 / 0.4`, `segments = 6`,
> `profile = 0.5`) and vanishes at the line exponent (`profile` sweep at
> `segments = 6`, `offset = 0.2`: `0` at `0.25`, `1` at `0.3`, then
> `12 / 14 / 18 / 29 / 17` at `0.4 / 0.5 / 0.6 / 0.7 / 0.9`).
>
> **Controls that read `≤ 1` quantum at *every* count**, and which a diagnosis must
> reproduce before blaming this rule: the equal-sector rings `0°/120°/240°` and
> `0°/90°/180°/270°` of the same fan; the cube corner; `barrel_tube(6)`'s v12 ring;
> and, in three dimensions, the tall hexagonal pyramid's apex with spokes `0/2/4`
> beveled (spans `2/2/2` faces). What every one of them has in common is a ring of
> **mirror-symmetric cells** — so check the cells, not the sector spans. Unequal
> sector spans are neither necessary nor sufficient, and the pyramid's `0/1/3` ring
> makes the point twice over: it is the *cells* at chord ratio `0.5968` and `0.5805`
> that carry the divergence, while its third cell sits at exactly `0.5000` despite
> flanking two grossly unequal sectors and reads `0` at every count alongside them.
> Since that ring is a genuine three-dimensional corner at a curved exponent, this is
> **not** a flat-fan artefact — but neither is it an "irregular-looking ring"
> artefact.
>
> The **welded centre** of that same skewed pyramid ring (the cap's unique valence-3
> vertex) is meanwhile constant across each source-resolution band, and steps between
> them:
>
> ```text
>    N =  8   (segments  6,  8)                       (0.18310, 0.19595, 2.08845)
>    N = 16   (segments 10, 12, 14, 16)               (0.18634, 0.19986, 2.06634)
>    N = 32   (segments 18, 20, 22, 24, 28, 30, 32)   (0.18680, 0.20041, 2.06322)
> ```
>
> — stepping `2211` and `312` quanta **between** bands, against a residual drift
> **within** a band of `≤ 2` quanta over `segments = 10 … 16` and `≤ 5` over
> `18 … 32`. That residual is not a skew effect and is not evidence against the rule:
> it is monotone in `segments`, confined here to the `z` component, and the
> **symmetric** `0/2/4` control drifts the same way (`≤ 4` over `18 … 32`, on a centre
> whose `x` and `y` are identically zero). Its cause is not established; carry `≤ 8`
> quanta as a pin's band-internal tolerance and read the two-orders-of-magnitude gap
> to the between-band step as the signal.
>
> **Read the band table for what it is — corroboration, not discrimination.** Both
> readings put the welded centre on the dense net's centre: under the wrong one it
> lands there because the pinned coordinate takes it there, under the right one
> because the rule says so. So *both* predict band-constancy, and the two agree to `0`
> quanta at the centre on every fixture tried. The band table confirms that the centre
> is a vertex of the dense net and that the fill's resolution schedule is
> `N = next power of two ≥ max(4, segments)`; the measurement that separates the two
> readings is (1) above, and the displaced-set count is what confirms the consequence.
>
> **What is pinned, and — just as important — what is not.** Exactly two of the
> numbers above are asserted by a test, on the fixtures and at the counts quoted:
>
> - **Measurement (1) on the pyramid ring**, by
>   `adj_cap_even_segments_mid_coordinate_is_read_off_the_chord_table_not_pinned_to_the_dense_mid`
>   — its `9 × 3` table entry for entry, *plus* the coarse chord ratios, so a fixture
>   drift that quietly symmetrises the ring fails loudly instead of silently zeroing
>   the measurement.
> - **The welded-centre band table**, by
>   `adj_cap_even_segments_welded_centre_is_keyed_to_the_source_resolution_not_to_segments`
>   — the three band values, the band-internal spread and the between-band step.
>
> Both live in `bmesh-compat-tests/tests/bevel_adj_boundary_resample.rs`, and two further
> tests in the same file pin the vertex-mode clamp figures earlier in this subsection and
> the `ρ` term of the `f32` note's snap bound
> (`adj_source_profile_polyline_chord_spacing_is_near_uniform_across_source_resolutions`).
> **Everything else here is a diagnostic run, recorded but not asserted:**
> measurement (2)'s `114 / 60 / …` and its `law` and `(1) here` rows, the four-spoke
> displaced-vertex counts, the offset-linearity sweep and the profile sweep, the
> `f32` note's two sweeps — the mid-entry ulp-deviation table over bulge × `segments`
> and the end-to-end `0.033` / `81.6` quanta figures — and [the metric note's
> mid-entry station table](#epsilon-at-the-mid), in both the collapsed fingerprint
> and the pair-frame re-measurement that corrected it. The one
> cross-backend arm that exists for measurement (2) —
> `bevel_edge_adj_fill_even_segments_shared_mid_agrees_on_skewed_and_symmetric_rings_flat_fan_and_hex_pyramid`
> in `bmesh-compat-tests/tests/bevel_pipe_gate_reachability.rs` — is **live and
> passing** (since 2026-08-17; for one cycle it was `#[ignore]`d under the earlier
> name `…_flat_fan_diverges_at_a_well_conditioned_spread`, pending the loopmesh fix
> that has since landed) **and** runs at `offset = 0.2` over
> `profile ∈ {0.25, 0.5, 0.7}`, so it will not reproduce `114 / 60 / …`; at
> `profile = 0.5` the same ring reads `14 / 8 / 4 / 2`
> (§8.5.5.7 works the factor between the two). Treat the diagnostic numbers as a
> fingerprint to recognise, not as a specification to assert against.

> **Carve-out: the `j = 0` boundary row carries no kernel *freedom*.** The
> Tier-2 licence to choose an interpolation kernel applies to the grid's
> **interior** rows (`j ≥ 1`) only. The `k` direction *is* the profile-chain
> boundary: the emitted rim is **deterministic**, with no snap on this fill
> ("The emitted boundary", below), and substituting a smoother or a higher-order
> kernel there — anything other than the exact read specified above — is a
> **hard A/B failure**, not Tier-2 noise (§8.5.5.7). The two things called "the
> resample" carry different licences; keep them apart.
>
> **What this carve-out does *not* say, and used to.** It is not a claim that
> the rim bypasses the two-axis read. Earlier it read "the emitted rim is fixed
> by the chord-fraction read-back of §8.2.2.1.1 (steps 1–3)" and called reading
> the rim off the dense net with the kernel above a hard failure. That is
> backwards: the rim **is** read off the dense net with that kernel, at `j = 0`,
> and it coincides with §8.2.2.1.1's 1-D read-back only when
> [`j*_rim`](#rim-j-coordinate) comes out zero. The licence statement survives;
> the mechanism statement is retired.

<a id="always-doubles-once"></a>

> **The general fill always subdivides at least once, even at `segments = 2`.** The
> round count of §8.5.5.1 (`target 2 → 0 rounds`) is the **closed-form tri-corner**
> count — the three-boundvert symmetric corner whose `segments = 2` grid is the
> direct snap of §8.5.2, with no subdivision. The *general* fill here is structured
> differently: it builds the coarse seg-2 control net (the fullness centre of (b)),
> then **doubles once before testing**, and resamples back to the target whenever the
> doubled resolution overshoots. So the general fill's `segments = 2` output is **not**
> the raw control net — it is the net subdivided once (to 4) by the round of (c) and
> resampled back to 2 by the kernel above. The extra round is what relaxes the
> fullness-seeded centre off its seed toward the subdivision-limit position; it is the
> mechanism behind the inner-miter apex pull-in worked in §8.9.5. (At the even base
> resolution the **centre rule** — not the resample — copies the subdivided centre
> vertex down verbatim, so the apex is
> exactly the once-subdivided centre. That is the `segments = 2` instance of the
> centre-verbatim rule, and it is a statement about **one vertex** — read
> ["the even-`segments` mid index"](#even-mid-index) above before generalising it to
> the coordinate `h`, which is a divergence worth `s · (⌊segments/2⌋ − 1)` displaced
> cap vertices. That count is `0` **here**, at `segments = 2`, which is precisely why
> the wrong generalisation is invisible at the count this blockquote is about; the
> first even count at which it bites is **`6`**, where it is `2·s`.)

> **Editor's note — do not re-letter this subsection.** The two bold-titled
> paragraphs that follow ("The centre stencil consumes the *raw coarse* profile
> mids…", immediately below, and "The emitted boundary — resampled, and *not*
> snapped", after (e)) sit **deliberately unlabelled** inside the `(a)`–`(f)`
> sequence, and are cited from §8.2.2.1.1, §8.5.5.3, §8.9.5.1 and §8.9.5.3 **by
> quoted title** (anchors `#raw-coarse-mids` and `#emitted-boundary` below).
> Promoting either to a letter would shift `(f)`, which the `profile` row of the
> parameter table (§4) and the [V-ADJ] rows of `bevel_vmesh.md` cite by letter.
> Cite them by title; leave the letters alone.

<a id="raw-coarse-mids"></a>

**The centre stencil consumes the *raw coarse* profile mids — never the emitted
boundary resample.** The mid-chain samples that feed the single subdivision round —
the `m_i` of the §8.9.5 worked apex, i.e. the coarse `(i, 0, 1)` control points of
(a) — are the **raw** profile points sampled at the coarse `segments = 2`
resolution: one per sector, the sector's single interior profile point (§8.6),
read straight off *that sector's own* profile curve. For a flank sector this is the
**default**-spacing profile point; for an outer-miter arc sector it is the
**miter**-spacing profile point (§8.9.5). Those raw mids are written into the coarse
net *before* any subdivision runs, and the extraordinary-centre stencil (c) sees
exactly them.

> **Custom profiles: "the coarse `segments = 2` sample" is a *branch*, and neither
> branch is unconditionally "the two-segment chain".** For the analytic superellipse
> there is nothing to decide — the coarse mid is the arc midpoint either way — so
> this paragraph reads correctly as written. For `profile_type = CUSTOM` the coarse
> net is a profile read at resolution `m = 2`, and §8.6.3.1(4).4's stride rule sends
> that read down one of two arms:
>
> - **`segments == 2`** → the `m == segments` arm → the mid is `target[1]`, the
>   two-segment custom chain's own interior sample;
> - **`segments ≥ 3`** → the stride arm → the mid is
>   `doubled[doubled_resolution / 2]`, the middle sample of the
>   `doubled_resolution`-resolution chain.
>
> The two expressions denote **different points** at `segments == 2` — on the split
> net of §8.6.3.1(4).4 they are `0.5` apart in widget `x` — so writing either one
> unconditionally is a divergence, not a simplification. §8.6.3.1(4).4 states the
> rule, works both arms numerically (`segments = 4` for the stride arm,
> `segments = 2` for the `target` arm, with the second worth ≈1753 position quanta
> of apex displacement if it is coded as the first) and cites the pins. Whichever
> arm applies, the difference lands entirely in the cap **interior**, because the
> emitted rim is re-pinned afterwards.

The §8.2.2.1.1 chord-fraction resample is a **strictly later, emitted-boundary-only**
step. It runs when the *final* boundary ring is written out — so the emitted rim
coincides with the arriving edge strips (at `segments = 2` this shows up only on
unequal-offset / skewed cells; at any non-power-of-two `segments` it moves *every*
chain, §8.2.2.1.1's two-part gate) — and that emission happens **after** the centre
has already been fixed by (c). The resampled
*emitted* mids therefore never re-enter the centre computation. Feeding them back in
is a **correctness bug, not a Tier-2 rounding**: on the multiface reflex
absorbed-leg driver it displaces the cap apex from the oracle
`(−0.03309, 0.12983, 0.73551)` to `(−0.03228, 0.12925, 0.73572)` — ≈102 quanta,
an order of magnitude past the ≤8-quantum **Tier-2 interior band** that §8.5.5.7
defines and licenses as free. The ordering is the load-bearing rule: **raw coarse mids fix the centre; the
boundary resample only reshapes the emitted rim, and only afterward.**

The converse mistake is just as real and *larger*, so keep the two directions apart:

| what is being written | which mid it takes |
|---|---|
| the cap **centre** (the (c) stencil) | the **raw** coarse `(i, 0, 1)` sample — every ring edge, arc included |
| the emitted **rim** vertex | the **§8.2.2.1.1-resampled** sample — every ring edge, arc included |

Swapping the first row's input for the second's moves the apex ≈102 quanta (above);
swapping the second row's for the first's — i.e. emitting a chain's raw sample
because it "isn't a strip cross-section" — moves the emitted reflex-arc bulge
**≈803 quanta** on the same driver (§8.9.5.1's absorbed-leg trace, and §8.9.5.2's
note). Both are input-selection bugs, not free interior choices. (See §8.9.5.3 for
the stencil expanded in its coarse inputs. Note which way that expansion cuts: the
coefficient on the *mean* of the ring chains' mids is exactly `0.5`, so **half** of
any mid-selection error survives into the apex — the stencil does not damp a wrong
input, it halves its mean. That is precisely how ≈803 quanta of error on one of the
valence-4 cap's four mids becomes the ≈102 quanta of apex error above.)
