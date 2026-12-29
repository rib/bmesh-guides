# 8.2 [P] Multi-segment boundvert placement

The first thing to settle for `segments ≥ 2` is **where the boundverts sit** —
the ring of points that forms the *boundary* of the corner patch. The headline
result is that **the boundvert ring does not move when `segments` changes**: a
multi-segment junction places the **same** boundverts, by the **same** solve, as
the single-segment junction of §7.6. The segment count drives everything
*downstream* of the ring (the profile cross-section, the interior fill), never
the ring itself.

## 8.2.1 The ring is the §7.6 ring, unchanged

Recall the single-segment junction (§7.6.1): walking the disk of the junction
vertex `v` and visiting its `s` beveled edges in order, there is exactly one
**boundvert** `B_k` per angular *sector* between consecutive beveled edges
`g_k → g_(k+1)`, giving a cycle of `s` boundverts `B_0, …, B_(s-1)`. Each `B_k`
is placed at the **pairwise meet-point** of the two flanking strips' offset
lines — the 2-line intersection of §7.6.2 (a local solve over just that sector's
two beveled edges; skew lines resolve per §7.6.2 — to their closest-points midpoint
dropped onto an in-sector face *when* the face-drop step runs, otherwise to the
point on the first line — never a global fit over all incident faces).

For `segments ≥ 2`, **none of that changes**:

- **The boundvert *count* is still `s`** — one per sector, exactly as §7.6.1.
  Multiple segments subdivide the *strip cross-section between* boundverts; they
  do **not** add boundverts. A higher endpoint valence still only adds absorbed
  unbeveled legs inside a sector (§7.6.5), never new ring corners.
- **Each boundvert's *position* is still the §7.6.2 meet-point.** The boundvert
  is the pairwise offset-line meet of the same two flanking beveled edges,
  computed from the *original* incident-face geometry and the (reconciled, §7.6.4)
  per-edge offsets. The number of segments is not an input to the meet solve.
- **The ring *order* (the cyclic `B_0 … B_(s-1)`) is still disk order.** The
  patch boundary loop visits the boundverts in the same sector order.

So an implementor who has §7.6.2's `solve_meet_point` already has [P]: place the
ring exactly as for one segment, ignoring `segments` at this stage. The
multi-segment work is entirely the *fill* (§8.3 / the [V-ADJ] stub) that spans
this ring.

## 8.2.2 What `segments ≥ 2` *does* introduce: the per-boundvert profile chain

The one new structure attached to each boundvert at `segments ≥ 2` is its
**profile chain** — a sequence of `segments + 1` sampled points running along
the strip cross-section that arrives at that boundvert. The chain's two ends are
pinned to the ring: sample `0` is the boundvert `B_k` itself, and sample
`segments` is the next boundvert `B_(k+1)` (the chain spans the patch-boundary
edge between two consecutive boundverts). The `segments − 1` interior samples lie
*between* them on the profile curve (a straight chord at the degenerate
`segments = 1`, where the chain is just the two endpoints and the "fillet" is
flat).

[![One chord connects B_k to B_(k+1) above. Below, three edges connect the same endpoints through P1 and P2 on the circular profile.](../../assets/illustrations/bevel-profile-chain-light.webp)](../../assets/illustrations/bevel-profile-chain-light.webp)

*The default profile (`profile = 0.5`) in the unit cell before fill
resampling. Before shows one segment. After shows three, with `P1`
and `P2` above the original chord. Each endpoint is shared with a
neighboring chain. In the lower view, `B_k` is `P0` and `B_(k+1)` is `P3`.*

<details markdown>
<summary>Text diagram</summary>

```
   one sector's patch-boundary edge at segments = 3 (4 samples):

      B_k = P0 ---- P1 ---- P2 ---- P3 = B_(k+1)
            \________ profile chain of B_k ________/

      P0, P3 are ring boundverts (shared with neighbours);
      P1, P2 are new interior strip verts on the cross-section.
```

</details>

The *placement* of the interior samples `P1 … P(segments−1)` is the [S] profile
stage (the superellipse / custom-curve evaluation). For [P] the only commitments
are structural and segment-count-driven, not shape-driven:

- each sector owns a chain of `segments + 1` points indexed `0 … segments`;
- index `0` and index `segments` are the two ring boundverts (shared with the
  neighbouring sectors' chains at those indices);
- the chain endpoints are *exactly* the §7.6.2 ring positions, so the boundary
  the fill spans is fully determined by [P] alone, independent of how [S] later
  spaces the interior.

[P] fixes the chain's **endpoints and count**; [S] fixes the **interior spacing**.
The interior samples are **not** a free implementation choice and are **not** a
straight even-spaced subdivision of the chord for the cases the matrix tracks —
they lie on the **profile curve**:

- **For the default profile** (`profile = 0.5`, i.e. the circular-arc
  superellipse), the interior samples lie on a **circular arc** between the two
  boundverts, spaced by **equal arc-angle**. At `segments = 2` the single interior
  sample is the arc's **45° point**, not the straight midpoint of the chord: in
  the profile's unit cell it is `(sin 45°, cos 45°) ≈ (0.707, 0.707)`, whereas the
  straight midpoint would be `(0.5, 0.5)`. The two differ by ≈ `0.21` of the
  cell — far above any position-bucket tolerance — so an implementation that
  straight-subdivided the chord lands every interior chain vert (and therefore
  every cut-face boundary that adopts it, §8.3.2) in the wrong position bucket.
- **For a flat / line profile** (`profile = 0.25`, the straight-line profile,
  where the cross-section degenerates to a straight chord) the interior samples
  *are* an even-spaced straight subdivision — but that is the special-case
  collapse of the arc evaluation, not the default.

The consequence for the cutoff fill (§8.3): cutoff **adopts whatever chain it is
handed** and does not itself decide interior spacing — but the chain it is handed,
for the default profile, is **even-chord-sampled by [S]** (§8.6.4 — even chord,
which for the circle alone coincides with even angle and even arc). So the cutoff
fill at the default profile is **not** implementable from [P] alone; it consumes
[S]'s chord-spaced interior samples to place its cut-face boundaries. This corrects an
earlier framing that treated cutoff as straight-subdivided and therefore [P]-only:
the interior spacing the default cutoff inherits is the same even-chord
superellipse sampling the adjacency grid uses, so **[V-CUT] depends on [P] *and*
[S]** for the default profile, the regime the strict-position A/B scaffold
exercises. The only sub-case where cutoff *is* [P]-only is the flat straight-line
profile, whose straight-chord spacing [P] could fix without [S] — but that is not
the default and not the scaffolded case.
