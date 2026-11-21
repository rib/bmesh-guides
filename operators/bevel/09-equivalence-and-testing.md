# 9. Equivalence and testing

Two bevel implementations are compatible for the foundational case if, for every
input mesh and `offset`, the post-operator meshes are **isomorphic per
[`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md)** modulo:

- **`verts.out` / `edges.out` / `faces.out` enumeration order** — sets; the
  canonical comparison ignores them and compares the resulting mesh.
- **New-vertex positions within tolerance.** The ring verts are placed by the
  §4 slide; two implementations agree if each ring vert lands in the same
  quantised position bucket ([`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md)),
  so a wrong slide distance or direction is observable as a position divergence.
  The **exact** comparison quantises to a `1e-5` grid; the **tolerant** one
  matches within `1 quantum + 1e-4·|coordinate|` per axis, which is already five
  quanta at coordinates of order `0.35`. The numbers, and which claims each
  strength can carry, are in
  [`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md#the-two-comparison-strengths-and-their-actual-numbers).
  This matters wherever the operator's own constants are of that size: §4.1's
  slide clamp lands a vertex exactly `5e-5` — five quanta — short of an endpoint,
  which the exact comparison distinguishes from the §7.5.2 span clamp's snap
  *onto* the endpoint, and the tolerant one does not.
- **Sub-element customdata identity.** Per-edge customdata on the new edges
  follows the §6.5 inheritance: surviving (re-pointed) edges keep their own
  layers, and each freshly-minted chamfer / fill edge inherits the per-edge
  customdata of **the winding-outgoing original edge at `v` of the rebuilt face
  that minted it** (§6.5.1) — the edge that face's corner at `v` *leaves* along,
  which is *not* in general the owner of the endpoint the face's boundary walk
  reaches first. The layer-capturing canonical form pins this per-edge axis (the
  customdata divergence below is observable only with it). **Per-vertex**
  customdata on the new geometry follows the §5.2.1 blend and is likewise
  pinnable with the layer-capturing form — with one carve-out: the
  patch-interior / apex verts of a multi-segment fill are **not**
  isomorphism-invariant (§5.2.4) and must not be hard-compared. Per-loop
  customdata rides the same blend (§5.2.5) but its donor is still stubbed at the
  §8 fills (cf. the canonical-form note in
  [`JOIN_TRIANGLES.md`](../JOIN_TRIANGLES.md) §8 and
  [`CREATE_VERT.md`](../CREATE_VERT.md) §5.1).
- **Which boundvert an *on-axis* wire spoke re-attaches to (§8.3.0.4).** The
  re-attachment is a Euclidean argmin over the ring's boundverts, and it is a
  genuine, assertable invariant **whenever it discriminates** — an off-axis wire
  tip has one strict nearest boundvert and a canonical comparison may pin it. But
  a far endpoint lying on the **axis** through the beveled vertex is exactly
  equidistant from every boundvert, so the winner is decided by float rounding
  across two different placement paths, and it changes with the offset and with the
  tip's distance along the axis. **Do not hard-compare a canonical form whose wire
  sits on the axis** — it can see which boundvert carries the wire and will fail on
  a rounding difference that means nothing. The counts, the face-size multiset, and
  the fact that the wire lands on a *boundvert* (rather than on the strictly nearer
  interior chain rung) are all tie-insensitive and *are* assertable. See the ⚠ box
  in §8.3.0.4 for the measured evidence.

  **The count-insensitivity above is a *single-end* claim.** When **both** wire
  endpoints are beveled, the choice is a closest-boundvert-*pair* argmin, the wire is
  visited once per endpoint, and an exact tie between two candidate pairs that differ
  in **both** elements makes the two visits mint **different** edges — so the wire
  survives **twice** and the edge count itself moves (`+1 E`). Measured: two 3×3 grids
  wired centre-to-centre with a pure-`x` shift, beveled *towards each other*, yields
  **two** face-less wire edges from the oracle (§8.3.0.4 point 3). A tied both-ends
  configuration is therefore unassertable on **counts as well as** on canonical
  topology — pick a shift with a `y` component, which makes the pair argmin strict.

Strong A/B cases for the foundational case (building on
`bmesh-compat-tests/src/fixtures.rs`):

- **Interior valence-3 vertex → triangular cap.** A vertex shared by three faces
  (e.g. a cube corner), beveled with a small offset: the corner is replaced by
  three ring verts, a triangular cap, and three re-stitched faces. The minimal
  meaningful interior pin.
- **Interior valence-4 vertex → quad cap.** The same with four incident faces
  (e.g. an interior vertex of a grid raised into a pyramid so the fan is not
  flat), checking the cap n-gon scales with valence.
- **Boundary vertex, valence 2 → open chamfer, no cap.** The *corner* of a flat
  grid, checking the valence-2 degenerate case of §2.3: two ring verts, one
  chamfer edge, one re-stitched face, **no** cap face. On its own this pin is a
  trap — it is the one boundary shape whose answer looks like "boundary corners
  are never capped", which is false. Never land it without the next one.
- **Boundary vertex, valence 3 → the ring closes across the gap and IS capped.**
  The *edge midpoint* of a flat grid's boundary (three spokes, two faces): the
  reference mints the gap edge along the boundary line and a **triangle cap**
  (§6.2). `+2 V / +3 E / +1 F` — three ring verts *minus* the consumed corner, so
  `+(n−1) = +2` V, not `+3` (§2.3). Measured on a 3×3 grid at its bottom-edge
  midpoint: 9 / 12 / 4 in, **11 / 15 / 5** out, face sizes `[3, 4, 4, 5, 5]`. This
  is the pin that discriminates the real rule from the valence-2 accident.
- **Non-manifold (bow-tie) corner, valence 4, two gaps → still one cap.** Two
  triangles meeting at a single vertex: 5 / 6 / 2 in, **8 / 10 / 3** out, sizes
  `[4, 4, 4]` — one quad cap over all four ring verts, both gap edges cap-minted
  (§6.2, "Multiple gaps"). The pin that stops "manifold corner" being read into the
  eligibility test (§2.1), and the only one that exercises `s = 2` with `n − s = 2`.
- **Face-less wire star → cap over the wires' ring verts.** A hub with three
  wire spokes and no faces at all (§6.2.1): the hub is consumed, each wire is
  re-pointed onto its own ring vert, and a **triangular cap** floats over the
  three of them. `4 V / 3 E / 0 F` in, `6 V / 6 E / 1 F` out. The two-wire hub is
  the companion pin: no cap, but the ring edge is still minted (`3/2/0` →
  `4/3/0`). Both fail loudly against any implementation that treats "has no
  incident face" as "nothing to bevel".
- **`offset` magnitude.** The same fixture beveled at two offsets, checking the
  ring verts slide proportionally (a position pin, not a topology pin — the
  topology is identical, the positions scale).
- **`offset_type` re-measurement (§4.3).** The same corner beveled at the same
  `offset` value under each of the five `offset_type` modes. The topology is
  identical across all five (same ring, same cap), so this is purely a
  **position** pin: each mode places the ring verts at a different slide distance
  per §4.3, and at a non-right-angled corner those distances genuinely differ
  (`WIDTH`/`DEPTH` scale by the corner half-angle `φ_i`, `PERCENT`/`ABSOLUTE` by
  edge length / unit slide), so a mode that silently fell back to `OFFSET` lands
  the ring verts in a different position bucket. The cube corner (a symmetric
  valence-3 fan) is a good driver: there each edge's axis-relative `φ_i` is
  `arccos(1/√3) ≈ 54.74°` — the angle between an edge and the 3-way corner axis
  `Σ uᵢ` of §4.3, **not** the `45°` half of the pairwise `90°` edge opening — so
  `WIDTH` slides by `offset / (2·sin φ_i) ≈ 0.612·offset` and `DEPTH` by
  `offset / cos φ_i ≈ 1.73·offset`, each a recognisable factor away from
  `OFFSET`'s `offset`. `PERCENT` differs by the percent-of-edge-length
  conversion (`d_i = |Aᵢ − v|·offset/100`): at the cube corner the
  edge length is `2.0` (§4.4.3), so the divergence from
  `OFFSET` is the edge length times the `/100` factor (`OFFSET` `d = 0.3` vs
  `PERCENT` `d = 2.0·0.3/100 = 0.006` for `offset = 0.3`). The four non-`OFFSET` modes thus each produce
  a distinct, checkable ring-vert position. (As §4.3 hedges, `φ_i` is only an
  approximation of the true edge half-opening, exact only on a symmetric planar
  2-edge corner, so these factors are illustrative; the harness pins the numeric
  divergence against the oracle, not against any hand-computed factor.)

- **`clamp_overlap` collision reduction (§4.4) on the adjacent-corner surgery
  (§6.4).** Bevel the two endpoints of a single shared edge in one call (e.g. cube
  verts `0` and `1` on edge `{0,1}`, edge length `2`) at an offset large enough to
  overlap unclamped (`offset = 1.5`). This is the **adjacent-corner** topology of
  §6.4: the shared edge yields two ring verts (`r_a`, `r_b`), each measured from
  the *original* edge (§6.4.1), and the face(s) straddling it are re-stitched on
  both corners with `{0,1}` surviving as the `r_a`–`r_b` inner segment (§6.4.3).
  With `clamp_overlap == true` the shared edge's collision offset
  `L / (k_a + k_b) = 1.0` caps the effective offset so the two ring verts meet at
  the midpoint — the §6.4.2 clamped-collapse, a *coincident pair* joined by a
  zero-length surviving segment, not a merged vertex; with `clamp_overlap ==
  false` they slide the full `1.5` and cross past each other. The two produce
  **different** canonical meshes (different ring-vert positions, and a
  self-overlapping inner segment when unclamped), so this is a contrast pin: a
  regression that ignored `clamp_overlap` and always took the raw offset would
  reproduce the unclamped geometry. (At a *single* beveled vertex the clamp
  reduces to the §4.1 edge-length guard, which on the vertex-mode ring only bites
  at `offset > L` — strictly greater — so the meaningful contrast needs the
  shared-edge pair, §4.4.3.)

- **Per-edge customdata inheritance on the new edges (§6.5).** Tag every cube
  edge with a distinct per-edge value (a Float3 `tint`, the shared edge `{0,1}`
  with a marker value) and bevel the two adjacent corners `0` and `1` in one
  call (the §6.4 adjacent surgery, `clamp_overlap = true`, modest `offset`).
  Compare the **layer-capturing** canonical form. The surviving shared edge `E`
  keeps `{0,1}`'s value (it is `{0,1}` re-pointed, §6.4.3); every re-pointed
  corner-adjacent edge keeps its own value (§6.5 item 1); and each freshly-minted
  corner-fill chamfer edge inherits from **the winding-outgoing original edge at
  that corner of the rebuilt face that minted it** (§6.5.1). So `{0,1}`'s marker
  value lands, at each of the two corners, on the chamfer minted by the face that
  **leaves** that corner along `{0,1}` — and because the two faces straddling
  `{0,1}` traverse it in opposite directions, that is a *different* one of the two
  at each corner (§6.4.3). Pin it that way round: an expectation phrased as "the
  chamfer next to where `{0,1}` *entered* the corner" is the inverted reading, and
  it names the chamfer minted by the face that arrives along `{0,1}`, which
  inherits from that face's *other* `v`-edge instead. Getting the endpoint the
  wrong way round rotates the corner's chamfer values by one around the cap — a
  permutation, so a topology-only or multiset-only check still passes. A
  default-fill implementation instead
  zeroes those chamfer edges, which the per-edge canonical axis flags at
  otherwise-identical topology and position (§6.5.2). This is the pin that
  catches an implementation that mints the chamfer edges fresh without inheriting
  their per-edge customdata. (Topology + position are identical between an
  inheriting and a non-inheriting implementation, so this pin **requires** the
  layer-capturing canonical form — a topology-only form passes both.)

- **Per-vertex customdata on the new verts (§5.2.1).** The failure modes this
  axis has to discriminate are three, and a careless fixture collapses them:
  a correct **blend**, a **default**-initialised block, and a plain **copy** of
  the beveled corner's block (which is the mint baseline, §5.2.1 step 1, and so
  the single most likely wrong answer). Two fixture requirements follow, and both
  are load-bearing:

  1. **The beveled corner must carry a non-default value.** On a fixture where
     `cd(v)` happens to *be* the layer default, "default" and "copy the corner"
     are the same answer and the arm cannot tell a defaulting implementation from
     a copying one — and at small `offset` the blend is *close* to both.
  2. **The far endpoints must carry values distinct from `v`'s and from each
     other.** With one shared far value the three ring verts get one shared
     blend, and a wrong donor *pairing* (say, blending against the wrong incident
     edge) is invisible. With `v`'s value repeated on a far endpoint, the
     corresponding `t_i` is unobservable.

  A distinct per-vertex value per cube vertex satisfies both. Then:

  - **The closed-form arm (§5.2.2).** Bevel a decorated cube corner at
    `offset_type = OFFSET`, and assert each ring vert reads
    `(1 − t)·cd(v) + t·cd(far)` with `t = offset / |far − v|`. This is the arm
    that fails on *both* the default and the copy implementations.
  - **The realised-fraction contrast — the arm that makes the closed form
    mean something.** The weight is read off the **final position** (§5.2.1
    property 1), not off the parameter, and only a *contrast* can see the
    difference. Bevel **two adjacent corners** of the same decorated cube at an
    `offset` large enough to collide (`1.5` on the unit-half cube), once with
    `clamp_overlap = false` and once with `true`, and assert the ring verts'
    blends come out at the **realised** `t` in each run (`0.75` clamped off,
    `0.5` clamped on) — hence that the two runs *disagree*. An implementation
    that plumbs the requested `offset / |far − v|` into the customdata path
    passes the closed-form arm and fails this one. The same shape re-run under
    `offset_type = PERCENT` catches the mirror-image bug (a customdata path that
    hard-codes the `OFFSET` measurement).
  - **The non-uniform-edge arm.** On a **cuboid** whose three edges at the
    beveled corner have *different* lengths, one `offset` yields three
    *different* `t_i`. An implementation that computes one slide fraction per
    corner rather than per edge lands all three ring verts at the same blend and
    fails here, while passing on a cube (where the three `t_i` coincide).
  - **The edge-bevel donor arm (§5.2.3).** Edge-bevel one cube edge and assert
    the strip verts blend along their **legs**. An implementation that blends
    along the *beveled* edge instead produces perfectly-shaped geometry with
    every value wrong — and, on a symmetric fixture, values that are still
    plausible. Pin the pairing explicitly.
  - **The whole-block arm.** Decorate the same fixture with a *second*
    per-vertex layer of a different type — an integer layer is the interesting
    one, since it blends and then **rounds** (§5.2.2). An implementation that
    special-cases the float layers, or that copies rather than blends the
    integer one, is caught only here.

  **Every arm above lives on a donor *boundary edge*, and so none of them
  discriminates the weight scheme.** This is the plan's most important caveat and
  the easiest thing to miss. All three single-segment classes of new vertex — ring
  verts, strip verts, clamped ring verts — land **on an original edge of their
  donor**, where §5.2.1 property (2) collapses the blend to two donors and the
  result is `(1 − t)·cd(v) + t·cd(far)`. Mean-value coordinates, triangle-fan
  barycentric coordinates and bilinear quad coordinates **all agree there**. A
  fan-barycentric implementation therefore passes the entire plan above. Two more
  arms are needed, and they are the ones that matter most:

  - **The interior-blend arm — the *only* one that pins the weight scheme
    (§5.2.4, [`../BMESH.md`](../../BMESH.md) §10.1.2).** Bevel a decorated cube
    corner at **`segments = 2`** and assert the three **profile verts**
    (`(i, 0, 1)`). Each is an *interior* point of a **quad** donor — the
    pre-bevel original face it lies in — and the three weight schemes give three
    different answers there. Compute the expectation with an independent
    implementation of §10.1: axis-dominant projection of the donor's normal
    (§10.1.1), mean-value weights over the donor's **pre-bevel** four corners
    (§10.1.2) — the beveled corner `v` among them, at `v`'s original position —
    evaluated at the profile vert's final position. Then assert two negatives, both
    of which a plausible-looking implementation hits:
    - the value is **not** `cd(v)` — the answer a rebuild-in-place donor produces
      (§5.2.1 fact (a)) and the answer a per-face-collapsed donor list produces
      (fact (b)). Both wrong paths converge on this one value, so a single
      inequality catches both.
    - the value is **not** the triangle-fan barycentric blend at the same point —
      the answer a "generalised barycentric, close enough" implementation produces.

    This arm is *cheap* (one extra bevel at `segments = 2`) and it is the arm that
    separates a correct implementation from three distinct plausible wrong ones. It
    is worth landing as a model-vs-oracle property pin **and** as a cross-backend
    A/B compare.

    > **The decorating values must be NON-AFFINE on the donor quad, or the arm is
    > vacuous — and the obvious fixture is not.** Mean-value and fan-barycentric
    > coordinates both have **linear precision**: they reproduce any affine function
    > of position *exactly*. So on a donor whose four corner values happen to be an
    > affine function of the corner *positions*, the two schemes agree to the last
    > bit, however far inside the sample point lies, and the "not fan-barycentric"
    > assertion cannot fire.
    >
    > **How to test for "affine" — and the shortcut that only works on
    > parallelograms.** The general criterion is the honest one: *fit* an affine
    > function `a·x + b·y + c·z + d` to any **three** of the donor's corner
    > positions/values (three non-collinear corners determine it uniquely on their
    > plane) and check whether it reproduces the **fourth** corner's value. If it
    > does, the decoration is affine on that donor and the arm is vacuous. The
    > familiar **alternating sum** `v0 − v1 + v2 − v3 = 0` (corners in cyclic order)
    > is the *same* criterion **only when the donor is a parallelogram** — a square,
    > a rectangle, an axis-aligned cube face — because there the fourth corner's
    > position is exactly `p0 − p1 + p2` and the affine fit's prediction reduces to
    > `v0 − v1 + v2`. Use the alternating sum on a cube; use the three-corner fit on
    > anything else (a cuboid face is still a rectangle, but a sheared or non-planar
    > donor is not, and the shortcut silently mis-classifies it). On a parallelogram
    > donor the bilinear residual is then the *only* thing the schemes disagree
    > about.
    >
    > This is not a hypothetical. The natural decoration — a value that increases
    > with the vertex index, `cd(v_i) = (i + 1)/100` — zeroes the alternating sum on
    > **two of the three** donor quads at a cube corner, by accident of the cube's
    > vertex numbering. Two-thirds of the arm silently says nothing. Choose the eight
    > values so that all three donors have a non-zero alternating sum (still all
    > distinct, and `cd(v)` still non-default, per the two requirements above), and
    > **assert the non-zero alternating sum in the test** so the guard cannot rot
    > back into a vacuous fixture.

  - **The idempotence arm (§5.2.1 property 3).** Assert that the beveled cube's
    **untouched** vertices keep their per-vertex blocks *exactly*. Every one of them
    is a corner of a rebuilt original face and is therefore **re-blended** — the
    only thing that keeps its value is the on-corner short-circuit of
    [`../BMESH.md`](../../BMESH.md) §10.1.3. An implementation that omits the
    short-circuit and lets the smooth mean-value formula run at a corner perturbs
    every untouched vertex by a small amount, and **nothing else in the suite
    notices**. Use a **float** layer for this: an integer layer rounds the drift
    away and the arm goes silent.

  - **What not to pin.** At `segments ≥ 2`, the patch-interior / apex verts are
    order-dependent (§5.2.4). Assert the boundverts and the profile verts; leave
    the apex to a hull / candidate-set check.

- **`material` index on the new bevel faces (§6.6).** The thing to pin is **the
  two stages**, not "the slot". A suite that only ever inspects the material slot
  is a suite a **slot-only implementation passes** — one that stamps `material`
  when `material >= 0`, inherits the slot when `material < 0`, and never copies
  the donor's *other* per-face layers. That implementation is wrong (§6.6), and
  catching it is the whole point of the suite. So:

  1. **The stage-1 arm: the `material`-independence contrast (§6.6.2 invariant
     #1).** Bevel the **same** input twice — once at `material = -1`, once at
     `material = k >= 0` — on a fixture whose original faces carry a **non-material
     per-face layer** (a per-face tint / id), and assert the new faces' per-face
     blocks agree on **every layer except the slot**. This is the arm that fires on
     a slot-only implementation: it produces the donor's tint under `-1` and a
     *default* tint under `k`, so the two runs' non-slot layers disagree and the
     assertion trips. Neither run alone can catch it; the contrast is load-bearing.
     (Also assert the obvious: the slot itself is the donor's under `-1`, and `k`
     under `k` — that is the stage-2 half, and it is the cheap half.)
  2. **The template-less arm (§6.6.1.3).** On a fixture where **no original face
     uses slot `0`**, run a §8.3 CUTOFF bevel and assert its **cut faces** (and its
     **bottom face**, when the 3-way collapse of §8.3.4 has not removed it) come out
     carrying a **default block** — default on every per-face layer, slot `0` — under
     `material < 0`, while every other new face carries a non-default one. Slot `0`
     is unreachable as an *inherit* on such a fixture, so a slot-`0` cut face is the
     unambiguous fingerprint of the template-less mint. This arm catches the
     opposite error to arm (1): an implementation that "helpfully" finds a plausible
     adjacent donor for the cut faces produces a non-default block and fails. Under
     `material >= 0` the same faces come out **default block, slot = `material`** —
     stage 2 reaches them even though stage 1 did not.
  3. **The survivor arm (§6.6.2 invariant #4).** At `material = k >= 0`, assert
     every **re-stitched original** face still carries its own original block,
     slot included. A caller who paints the bevel does not repaint the surface
     around it.

  Two donor caveats a test author must respect. First, the **ring-spanning fills**
  (cap, junction patch, endpoint fill, centre n-gon) have a donor that depends on
  the corner's fan anchor **at a seam-free interior corner**, and is therefore not
  isomorphism-reconstructable there (§6.6.1.2): on a *material-straddling* interior
  corner — e.g. any corner of the closed cube fixture — do **not** assert which
  specific incident face's slot the cap took; assert only that it is one of them.

  To pin a ring-spanning donor *exactly*, use a **corner that touches the mesh
  boundary** on a fixture with **no float2 loop layer**. **Choose that corner by affect mode
  and valence, or the fixture mints no ring-spanning fill at all and the pin is
  vacuous** (§6.6.1.4 — both of the obvious choices are dead arms):

  - **Vertex** mode: the cap exists from face-bearing valence **3** up, so an open
    plane / grid / strip *is* a sound fixture — but only at a boundary vertex of
    valence ≥ 3, e.g. either **endpoint of the shared edge** of a two-quad plane,
    or a grid's **boundary-edge midpoint**. A plane's or grid's boundary **corner**
    vertex is **valence 2** and takes **no cap** at all (§2.3; the trap flagged
    above in this section) — it pins nothing.
  - **Edge** mode: a distinct terminal fill appears only from face-bearing valence
    **4** up, so the corner must be an **open fan's apex of valence ≥ 4** with an
    **interior** spoke beveled (`Fixture::open_disk_fan`). A boundary endpoint with
    two faces is a valence-3 terminal that mints **no fill** (§8.3.0.2.2 — the
    strip's far rung closes it and becomes boundary), and beveling a boundary edge
    is a no-op (§2.1). So a plain plane / grid / strip pins **nothing** in edge
    mode, however it is decorated.

  With the corner chosen: a boundary leg is an interpolation seam by definition
  (§6.6.1.4), so the donor is taken by the tie-break rather than the anchor — and
  on an untextured, unselected fixture the tie-break collapses to **lowest material
  slot over the corner's incident faces**, *including* faces that do not flank the
  beveled spoke (§6.6.1.4's corollary). Sweep the decoration so the winning slot
  sits on a **different** incident face in each arm: a positional donor is a fixed
  face and cannot track a winner that moves while the topology stays put. With no
  float2 loop layer present
  the tie-break's only non-invariant key (the component id, §6.6.1.4.1) is never
  computed, so the pick reduces to *selection flag → material slot → bbox-centre
  z/x/y* and is a genuine isomorphism invariant. That is the sound hard-equality
  pin. **Do not** reach for the obvious-looking alternative — a UV layer whose
  islands break at the corner — as an *isomorphism-level* pin: it fires the same
  tie-break but activates the component key, whose numbering depends on the mesh's
  **face-enumeration order** (§6.6.1.4.1). That pin is only sound against a fixture
  both engines build in the same face order, and it is not what the canonical form
  models. (A single UV *island* is **not** by itself enough to keep the component
  key tied — once any float2 loop layer is present the partition is armed and its
  edges read the **full blendable set**, so a colour discontinuity splits
  components with every UV value agreeing. The sound condition is "all candidates
  in one **blendable** component": on a float2-bearing fixture that means the
  colour and original-space layers must be continuous or absent too. Simplest is
  to leave the fixture undecorated by any float2 layer at all.)

  Second, prefer a **uniformly-materialed** neighbourhood for arms (1)–(3): it makes
  every donor agree, so the pins above become anchor-*and*-tie-break-independent and
  the suite stays sound without any boundary or UV decoration.

  Because `material` is **purely a per-face value** with no topology or position
  effect, all of the above **requires** a canonical form that captures per-face
  attributes — a topology+position form is blind to it. In the BMesh data model the
  material is the dedicated face-header field `mat_nr`, *not* a customdata layer, so
  the material-index-aware canonical compare must read `mat_nr` back from the BMesh
  side (the loopmesh side stores it as the `material_index` per-face attribute); the
  layer-capturing canonical form folds the BMesh `mat_nr` field in as a face
  `material_index` layer for the two sides to line up (§10). Note that arm (1)
  additionally needs the canonical form to capture a **non-material per-face
  layer** — the slot alone cannot express it.

- **`mark_seam` / `mark_sharp` flag propagation on the new bevel edges (§6.7).**
  Bevel a corner / edge with a seam (resp. sharp) marked on a relevant incident
  edge and compare the **per-edge seam / sharp value on the new edges** across
  implementations. Because the parameters are **flag-only** — the same bevel run
  with `mark_seam` on vs off produces an *identical* topology and *identical*
  vertex positions, only the per-edge seam bit differs — this pin **requires a
  seam/sharp-aware canonical form**: a topology+position form (and even the
  layer-capturing CD form, which does not currently read the header seam/smooth
  bits) is blind to it. The natural contrast pair (cf. the contrast-pair rule):
  (a) a **vertex-bevel / isolated-edge-bevel arm** decorated with a seam on an
  incident edge, pinning §6.7.2 / §6.7.3 — the parameter is *inert* but the
  flag still rides the §6.5-style inheritance onto the chamfer / strip edges, so
  the result with the parameter on must equal the oracle's; and (b) a
  **multi-edge junction arm** with a seam on two of three beveled edges meeting at
  the junction and the third (between them in disk order) unseamed, pinning
  §6.7.4 — `mark_seam` bridges the seam across **exactly one** patch edge: the
  single direct boundvert-to-boundvert segment spanning the unseamed gap edge
  (the cube `v0` example, the one edge `(B_0, B_1)`), **not** the full boundvert
  ring. So the parameter-on result differs from the parameter-off result by that
  one edge (the contrast that catches an implementation that ignored the
  bridging), and an implementation that flags the whole ring over-bridges and
  disagrees with the oracle on the other two patch sides. In the BMesh data
  model seam is the
  `BM_ELEM_SEAM` header bit and sharp is the *cleared* `BM_ELEM_SMOOTH` header
  bit — **not** customdata layers — so the seam/sharp-aware canonical compare
  must read the per-edge header bits back from the BMesh side in snapshot
  edge order (the loopmesh side stores them as its per-edge seam / sharp
  attributes); the canonical form folds the BMesh header bits in as per-edge
  boolean layers for the two sides to line up (see §10's note on the read-back
  the scaffold needs).

- **Per-element bevel weights (§8.7) — non-uniform offset scaling.** Bevel
  **multiple** elements with **distinct** per-element weights in one call and pin
  that the result is **non-uniform** — some corners rounded more than others — in a
  way no single global `offset` reproduces. The natural driver is a single-segment
  multi-element bevel (e.g. two non-adjacent cube corners, or the three edges of a
  cube junction) with the weight layer (`bevel_weight_vert` for vertex bevel,
  `bevel_weight_edge` for edge bevel) carrying a *different* float per element —
  say `1.0` on one, `0.4` on another. Because the weight is a pure offset prescale
  (§8.7.3) applied before any placement, the topology is identical to an unweighted
  bevel of the same elements; the discriminating axis is the **ring-vert / strip
  positions** under the §9 position-bucket canonical form. The contrast (cf. the
  contrast-pair rule for parameter-axis rows): a **distinct-weights** arm against a
  **uniform / absent-weights** arm — the distinct-weights bevel must produce a mesh
  the uniform one does not, catching an implementation that ignored the layer (and
  the §8.7.2 gate asymmetry: a present layer scales by its float, an absent layer
  under enabled weighting zeroes the bevel). The single-element case is **vacuous**
  (§8.7.5): one weighted element with one weight is indistinguishable from a
  smaller global `offset`, so the pin *requires* multiple distinctly-weighted
  elements. **This scaffold cannot run against the operator slot form** — the
  slot-form front-end hard-wires the weight gate off (§8.7.6), so the oracle
  ignores the layers (an empirical slot-form check produces an *identical* mesh
  with and without the weight layer). The pin is therefore blocked on a
  weight-honouring invocation binding (§10's note), not on the algorithm, which is
  complete in §8.7.

- **`loop_slide` (§8.8) — boundvert sliding onto a silhouette edge.** Bevel the
  **two beveled edges flanking a single silhouette leg** at an **irregular**
  junction (one unbeveled edge across which the surface bends, with the two
  beveled edges arriving at unequal angles to it) and pin that `loop_slide` on
  versus off lands the sector's boundvert at **different positions** while leaving
  the topology identical. Like weights, the slide moves only positions (§8.8.1),
  so the discriminating axis is the **boundvert position** under the §9
  position-bucket canonical form; the V/E/F counts and all incidence are unchanged
  between the two flag settings (only one vertex moves, §8.8.5). The contrast
  (cf. the contrast-pair rule): a **`loop_slide = true`** arm against a
  **`loop_slide = false`** arm on the *same* irregular fixture — the slide arm must
  produce a mesh the non-slide arm does not, catching an implementation that
  ignored the flag, and the inequality also guards against a **vacuous** pin (a
  symmetric junction, or a sector with zero / multiple silhouette legs, leaves the
  flag a no-op so on ≡ off, §8.8.5). Unlike weights, **this scaffold *can* run
  against the operator slot form**: `loop_slide` is a genuine bevel BMOP slot (it
  is the bool slot in the §10 signature), so the existing operator binding drives
  it directly — no new binding is needed (§10's note). The fixture requirement is
  the load-bearing part: a *regular* corner makes the pin vacuous, so the fixture
  must present a genuinely irregular junction with exactly one silhouette leg in
  the beveled sector.

- **Foundational edge bevel: one isolated single-segment edge (§7).** Bevel a
  single manifold cube edge (`affect = EDGES`, `segments = 1`, `offset_type =
  OFFSET`, `offset` small) — e.g. `E = {0,1}`, incident to the front and bottom
  faces, both endpoints valence-3 terminal corners (§7.2). The crease is replaced
  by the four strip verts and the strip quad (§7.3); at each valence-3 endpoint
  the corner is absorbed into the surviving third face (quad → pentagon, §7.4 /
  §7.5), so the strip quad is the only new face. The discriminating axis is again
  **topology + position**: a wrong perpendicular-slide direction or distance lands
  the strip verts in the wrong position bucket, and a wrong endpoint close changes
  the face vertex-counts. The count delta (§7.4) — `+2 V / +3 E / +1 F` over the
  cube's `8 V / 12 E / 6 F` → `10 V / 15 E / 7 F` — is the structural backstop;
  the canonical-form equality against the `bms_bevel` oracle (run with `affect =
  EDGES`) is the real check. The driver fixture is the existing
  [cube](../../../bmesh-compat-tests/src/fixtures.rs); no new fixture is needed, and
  the only operator-parameter change versus the foundational vertex scaffold is
  `affect = EDGES` with the `geom` buffer carrying the **edge** `{0,1}` rather
  than a vertex. A second scaffold re-runs the same pin on a differently-oriented
  edge `{3,7}` to confirm the §7 placement is not specific to one edge's
  orientation or incident-face pair.

Because the new positions are geometry-dependent, the A/B harness runs the BMesh
bevel as the oracle and pins the resulting mesh, rather than asserting
hand-computed coordinates; the count deltas (§2.3 for vertex bevel, §7.4 for the
foundational edge bevel) serve as a sanity backstop.

> **Foundational A/B tests landed (✅), with one known open divergence.** The
> foundational single-segment vertex bevel (`offset_type == OFFSET`) is
> implemented in `LoopMesh::bevel` and A/B-pinned against `bms_bevel`: the
> interior closed-fan corner (§6.1, cube corner → triangular cap), the
> **valence-2** boundary corner (the flat grid's corner → open chamfer, no cap —
> the degenerate case of §2.3), and two non-adjacent interior corners in one call
> are real, un-stubbed A/B tests comparing canonical topology + position.
>
> **Open (⚠).** The **valence-≥3 boundary** corner (§6.2 — ring closed across the
> gap, capped) and the **face-less wire star** (§6.2.1) are A/B-pinned by
> `#[ignore]`d arms in `op_bevel.rs`: loopmesh follows the *old*, wrong reading of
> §2.3/§6.2 (no cap on an open fan) and declines a face-less corner outright. The
> arms are runnable and carry the measured oracle counts; they un-ignore when the
> loopmesh side implements this section. The **non-manifold (bow-tie) corner** of
> §6.2's "Multiple gaps" is pinned oracle-only for now, by
> `bevel_vertex_multi_gap_bowtie_corner_gets_one_quad_cap_oracle`: it states what
> the reference does with two faced steps and two gap steps (8 V / 10 E / 3 F,
> sizes `[4, 4, 4]`) so the rule is not merely asserted in prose, and it becomes a
> cross-backend arm once loopmesh caps open fans.
>
> **`offset_type` ≠ `OFFSET` self-test scaffolds landed (🔬).** The four
> non-`OFFSET` measurement modes of §4.3 have runnable self-test scaffolds that
> drive `bms_bevel` on both the oracle and the (stand-in) candidate side at the
> same cube corner, comparing canonical forms. Each mode's candidate side is
> marked with a `STUB` block to be swapped for a `LoopMesh::bevel` call carrying
> the chosen `offset_type` when the loopmesh side lands. A companion
> *contrast* assertion pins that `WIDTH`, `DEPTH`, and `PERCENT` produce a
> ring-vert geometry that genuinely **differs** from `OFFSET` at the same
> `offset` (so a future regression that ignores `offset_type` is caught), while
> `ABSOLUTE` is pinned to **coincide** with `OFFSET` at the foundational
> (no-weights) level per §4.3.
