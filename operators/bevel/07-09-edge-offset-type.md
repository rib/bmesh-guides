# 7.9 `offset_type` in edge mode

Under `affect == EDGES`, `offset_type` sets the offsets each beveled edge carries
at each of its two endpoints: a **left** offset on the side of the spoke before
the edge in that endpoint's disk, and a **right** offset on the side of the spoke
after it (§7.9.1). `WIDTH` and `DEPTH` change only those numbers. Every
placement rule of §7.3–§7.6 and §8 then runs as it does under `OFFSET`, with the
edge's own offset in place of `offset` (§7.9.2). `PERCENT` and `ABSOLUTE` also
change the placement: at terminals with three or more face-bearing spokes the
strip verts are slid along the legs, junction boundverts are placed on chords
built by sliding along the sector's face edges, and the width reconciliation of
§7.6.4 does not run (§7.9.3). No mode changes the topology at `segments = 1`. At
`segments ≥ 2` the boundverts, leg verts included, are measured the same way, and
beyond the boundverts the mode reaches only the tri-corner admission (§7.9.4).

This is a different measurement from vertex mode. §4.3 derives each slide from
the angle between an edge and the corner axis; edge mode reads the dihedral
angle of the beveled edge itself and the lengths of the spokes beside it.

"Before" and "after" are the senses of the disk walk fixed in
[§7.6.2](07-06-02-offset-line-meet.md#disk-walk-sense). At a terminal they are
§7.5.1's `p` and `q`: the strip vert on the `p` side is placed from the edge's
left offset, the one on the `q` side from its right offset. At a junction,
boundvert `B_k` reads `g_k`'s right offset and `g_(k+1)`'s left offset (§7.6.2).

## 7.9.1 The per-side offsets

Take a beveled edge `E` at endpoint `v`. Let `p` and `q` be the spokes just
before and just after `E` in `v`'s face-bearing disk (§7.2.1). At a terminal
they are the two unbeveled legs flanking `E`; at a junction either may be
another beveled edge. Let `θ_E` be the dihedral angle of `E`, computed from the
stored normals of its two faces:

```rust
// Interior angle between E's two faces, from their unit normals.
// 180° for a flat edge, 90° for a cube edge, 0° when the normals are
// antiparallel (a fully folded edge, or two coplanar faces wound against
// each other, §7.8).
fn edge_dihedral(edge: Edge) -> f32 {
    let [face_a, face_b] = edge.radial_faces(); // E is manifold (§2.1)
    PI - angle_between(face_a.normal(), face_b.normal())
}

// The pair of offsets E carries at endpoint v.
fn edge_end_offsets(edge: Edge, v: Vertex, offset_type: OffsetType, offset: f32)
    -> (f32 /* left, toward p */, f32 /* right, toward q */)
{
    const NEAR_ZERO: f32 = 1e-6;
    let theta = edge_dihedral(edge);
    let divide = |factor: f32| {
        let factor = factor.abs();
        if factor < NEAR_ZERO { 0.01 * offset } else { offset / factor }
    };
    match offset_type {
        OffsetType::Offset   => (offset, offset),
        OffsetType::Width    => { let t = divide(2.0 * (theta / 2.0).sin()); (t, t) }
        OffsetType::Depth    => { let t = divide((theta / 2.0).cos());       (t, t) }
        OffsetType::Percent  => {
            let (p, q) = disk_neighbours(v, edge);
            (p.length() * offset / 100.0, q.length() * offset / 100.0)
        }
        OffsetType::Absolute => (offset, offset),
    }
}
```

In table form:

| `offset_type` | left at `v` | right at `v` | varies along `E`? |
|---|---|---|---|
| `OFFSET` | `offset` | `offset` | no |
| `WIDTH` | `offset / (2·sin(θ_E/2))` | same as left | no |
| `DEPTH` | `offset / cos(θ_E/2)` | same as left | no |
| `PERCENT` | `len(p) · offset / 100` | `len(q) · offset / 100` | yes, `p` and `q` differ per end |
| `ABSOLUTE` | `offset` | `offset` | no |

- **Only `PERCENT` splits the sides.** It gives four numbers per beveled edge,
  one per side per end, and each is a fraction of the spoke beside it on that
  side, not of `E`. Every other mode gives one number for the whole edge, because
  `θ_E` reads the same two faces from either end.
- **The dihedral is unsigned.** A convex and a concave edge whose face normals
  meet at the same angle get the same offset.
- **The fallback.** When the divisor is under `1e-6` the edge takes
  `0.01 · offset`, the same constant as vertex mode (§4.3). `WIDTH` reaches it
  when the face normals are antiparallel. `DEPTH` reaches it on a flat edge:
  with two coplanar, consistently wound faces the angle between the normals is
  `0`, `θ_E` evaluates to single-precision `π`, and `cos(θ_E/2)` comes out near
  `−4e-8`. The absolute value is under the threshold, so the fallback fires; an
  implementation computing in higher precision must still take the fallback
  there.
- **The spec values.** These are the offsets the edge holds before any
  reconciliation: the spec targets of §7.6.4.2 and the `offset_spec(E)` that
  §8.3.0.1's leg verts read. Bevel weights multiply both sides of `E` by the
  edge's weight (§8.7.3); this guide does not cover that interaction further.

**What `WIDTH` and `DEPTH` measure.** At a planar terminal whose legs leave
square to `E`, each strip vert sits `t` from `E`'s line inside its face. The
chamfer chord across the strip is then `2·t·sin(θ_E/2)` long, and its distance
from `E`'s line is `t·cos(θ_E/2)`. `WIDTH` makes the chamfer face `offset` wide;
`DEPTH` makes the cut `offset` deep.

| `θ_E` | `WIDTH` offset | `DEPTH` offset | example |
|---|---|---|---|
| `180°` | `offset / 2` | `0.01 · offset` (fallback) | interior edge of a flat grid |
| `90°` | `offset / √2` | `offset · √2` | cube edge |
| `60°` | `offset` (same as `OFFSET`) | `2·offset / √3` | two quads folded to 60° |
| `0°` | `0.01 · offset` (fallback) | `offset` (same as `OFFSET`) | antiparallel normals |

On the cube's edge `{0, 1}` at `offset = 0.5`, `WIDTH` puts the strip verts
`0.35355` from the edge and `DEPTH` puts them `0.70711` from it, against `0.5`
for `OFFSET`.

**When a mode coincides with `OFFSET`.** In these regimes a mode produces the
same mesh as `OFFSET`:

- `WIDTH` at `θ_E = 60°`, at the same `offset`. `Fixture::folded_two_quads(2π/3)` matches
  `OFFSET` bit for bit.
- `DEPTH` at `θ_E = 0°` (antiparallel normals), at the same `offset`. On two coplanar quads wound
  against each other (`Fixture::two_quads_shared_edge_noncontiguous`, the §7.8
  one-sided strip) `DEPTH` and `OFFSET` agree, and `WIDTH` falls back.
- `ABSOLUTE`, at the same `offset`, wherever every edge it slides along
  (§7.9.3) leaves square to the edge whose offset line it builds, in a planar
  face. Every edge of a cube
  qualifies, so `ABSOLUTE` and `OFFSET` give the same cube-edge and cube-corner
  bevels.
- `PERCENT` at `offset = 100 · o / L`, where `ABSOLUTE` would match (every edge
  it slides along square to the edge whose offset line it builds, in a planar
  face) and every leg it measures also has the same length `L`: it then matches
  `OFFSET` at `o`. On the cube
  (`L = 2`), `PERCENT` at `25` matches `OFFSET` at `0.5`.

Outside these regimes each mode differs from `OFFSET`. The A/B arms in §7.9.5
pin each mode on a fixture where it differs, and pin each coincidence beside
it.

## 7.9.2 `WIDTH` and `DEPTH`: the `OFFSET` placement at a per-edge offset

Under `WIDTH` and `DEPTH`, read the edge's §7.9.1 offset `t_E` wherever the
`OFFSET` rules read `offset`. Nothing else changes:

- **Terminal, three or more face-bearing spokes.** The two strip verts are
  §7.5.1 leg meets with `E` at `t_E`, and §7.5.2's span clamp is armed on them.
  The leg verts of a terminal with four or more spokes slide `t_E` along their
  legs (`t_E · √2` under §8.3.0.1's profile rule) through §4.1's slide
  primitive.
- **Terminal, two face-bearing spokes.** Both strip verts are pushed `t_E` into
  their faces, square to `E`, and the third boundvert slides `t_E` along the
  other spoke (§7.5.5).
- **Junction.** `B_k` is §7.6.2's meet of `g_k`'s offset line at `t_(g_k)` and
  `g_(k+1)`'s at `t_(g_(k+1))`. Two beveled edges with different dihedrals carry
  different offsets, and the meet is the crossing of two unequal offset lines.
  The near-collinear and doubled-back branches of
  [§7.6.2](07-06-02-offset-line-meet.md#collinear-ladder) take the larger of the
  two.
- **Width reconciliation.** §7.6.4 runs where `loop_slide` slid a boundvert
  (§8.8), with each edge-end's spec target set to its `t_E`. Where no boundvert
  slid there is no chain to reconcile, whatever the offsets are.

An isolated beveled edge under `WIDTH` or `DEPTH` is therefore the `OFFSET`
bevel of that edge at offset `t_E`, at any `segments`. On
`Fixture::sheared_cuboid([1.0, 0.75, 0.5], [0.3, 0.2])`, edge `{6, 7}` has
`θ_E = 78.690°`. At `offset = 0.2` that gives `t_E = 0.157731` under `WIDTH` and
`0.258618` under `DEPTH`, and each bevel equals the `OFFSET` bevel at that
`t_E`, at `segments = 1` and `2`.

A large `t_E` reaches the guards by the usual routes: a meet that runs off its
leg is caught by the span clamp (§7.5.2) and a slide by §4.1's slide clamp.
§4.4.1's [three-guard table](04-ring-vert-placement.md#three-overshoot-guards)
routes each placement.

## 7.9.3 `PERCENT` and `ABSOLUTE`: slides along existing edges

These two modes define the offset as a distance along an edge, so they replace
the meets that need a perpendicular. Three things change.

**1. No width reconciliation.** §7.6.4 does not run under these modes, even
where `loop_slide` slid a boundvert, so there is no rebuild pass (§7.6.4.5).
Every boundvert keeps its first placement. The flank-sine ratio of §8.8.4 is
still recorded but nothing reads it.

**2. Terminals.**

- **Three or more face-bearing spokes.** The strip vert on the `p` side slides
  from `v` along `p` by the left offset, and the one on the `q` side slides
  along `q` by the right offset (§7.5.3). Both go through
  [§4.1's slide primitive](04-ring-vert-placement.md#slide-clamp): an overshoot
  lands `5e-5` short of the leg's far end, and §7.5.2's span clamp is not armed.
  Under `PERCENT` each flank vert therefore sits the same fraction of the way
  along its own leg.
- **Leg verts** (four or more spokes) slide along their legs by `E`'s **left**
  offset at `v`, times `√2` under §8.3.0.1's profile rule. Under `PERCENT` that
  is a fraction of `p`'s length, not of the leg's own length. On
  `Fixture::grid_3x3_graded_faces()` with edge `{5, 6}` beveled at `PERCENT`
  `20`, vertex `5 = (1, 1.5)` has `p = {5, 1}` (length `1.5`) and leg
  `{5, 4}` (length `1`): the leg vert lands at `(0.7, 1.5)`, `0.3` along the
  leg, not `0.2`.
- **Two face-bearing spokes.** §7.5.5's two pushes and one slide, at the left
  and right offsets. Under `PERCENT` both sides measure the one other spoke,
  since it is both `p` and `q`.

**3. Junction sectors.** Take the sector between `g = g_k` and `h = g_(k+1)`.
The near-collinear and doubled-back branches of
[§7.6.2](07-06-02-offset-line-meet.md#collinear-ladder) run first and unchanged,
taking the larger of `g`'s right offset and `h`'s left offset from §7.9.1. In
the general branch the two lines are not offset lines. Each is a chord across
one face of the sector, joining two points slid along that face's edges. Let
`f_g` be the sector's first face (the face whose corner at `v` leaves along `g`)
and `f_h` its last (the face whose corner at `v` arrives along `h`). They are
the same face when no spoke lies between `g` and `h`.

```rust
// The two lines whose meet is B_k under PERCENT / ABSOLUTE.
// Returns None when the construction gives up; B_k is then v itself.
fn sliding_sector_lines(v: Vertex, g: Edge, h: Edge,
                        f_g: Option<Face>, f_h: Option<Face>,
                        offset_type: OffsetType, offset: f32)
    -> Option<((Vec3, Vec3), (Vec3, Vec3))>
{
    let (f_g, f_h) = (f_g?, f_h?);
    let (g_far, h_far) = (g.other_vert(v), h.other_vert(v));

    // The other edge of each face at each end of its beveled edge.
    let a_g = f_g.other_edge_at(v, g);
    let b_g = f_g.other_edge_at(g_far, g);
    let a_h = f_h.other_edge_at(v, h);
    let b_h = f_h.other_edge_at(h_far, h);

    // Each face corner a chord starts from must be strictly convex: the turn
    // from the first edge to the second, both read as directions out of their
    // shared vertex, must be positive about the given normal. f_h's corner at v
    // is tested against f_g's normal; the two agree when the sector is one face.
    let convex = |from: Edge, to: Edge, normal: Vec3| -> bool {
        let corner = shared_vertex(from, to);
        let turn = cross(from.other_vert(corner).position() - corner.position(),
                         to.other_vert(corner).position() - corner.position());
        dot(turn, normal) > 0.0
    };
    let corners_convex = convex(g, a_g, f_g.normal())
        && convex(a_h, h, f_g.normal())
        && convex(b_g, g, f_g.normal())
        && convex(h, b_h, f_h.normal());
    if !corners_convex {
        return None;
    }

    // How far to slide along one edge: each edge's OWN length under PERCENT.
    let reach = |edge: Edge| match offset_type {
        OffsetType::Absolute => offset,
        OffsetType::Percent  => edge.length() * offset / 100.0,
    };
    // slide_along: §4.1's primitive, from a vertex along an edge, clamped.
    let line_g = (slide_along(v, a_g, reach(a_g)), slide_along(g_far, b_g, reach(b_g)));
    let line_h = (slide_along(v, a_h, reach(a_h)), slide_along(h_far, b_h, reach(b_h)));
    Some((line_g, line_h))
}
```

When it returns `None` (a missing face, or a reflex or straight corner), both
lines are the beveled edges themselves and `B_k` lands on `v`. Otherwise the two
lines go through §7.6.2's
[intersection step](07-06-02-offset-line-meet.md#intersecting-the-two-offset-lines)
unchanged: the point on `line_g` closest to `line_h`; the first point of
`line_g` if the lines are exactly parallel; and, when out-of-plane spokes lie
between `g` and `h`, the midpoint of the closest pair followed by the face drop.
§7.6.2's choice of plane normal (cases 1–3) plays no part, because no
perpendicular is built. Under `loop_slide`, a sector that fires slides along its
in-between edge instead (§8.8.3).

The leg lengths read here are each edge's own. The per-side offsets of §7.9.1
enter a junction only through the near-collinear and doubled-back branches.

```text
   one sector face f_g = f_h under PERCENT, k = offset / 100

              k·|b_h| along b_h, from h_far
        h_far +-------+------------+
              |       :            |
              |       :            |
   k·|h|  ->  +.......B_k..........+  <-  k·|b_g| along b_g,
   along h    |       :            |      from g_far
            h |       :            | b_g
              |       :            |
            v +-------+------------+ g_far
                      ^ k·|g| along g

   line_g (....) joins the point on h to the point on b_g.
   line_h (::::) joins the point on g to the point on b_h.
   B_k is where they cross.
```

**Worked: a parallelogram face.** If the sector is one parallelogram, `b_g` is
parallel to `h` with the same length, and `b_h` to `g`. The chords are then
parallel to `g` and `h`, and the meet has a closed form:

```text
   PERCENT:   B_k = v + (offset / 100) · (vec(g) + vec(h))
   ABSOLUTE:  B_k = v + offset · (unit(g) + unit(h))
```

where `vec(g)` runs from `v` to `g`'s far end. On
`Fixture::sheared_cuboid([1.0, 0.75, 0.5], [0.3, 0.2])` with the three edges at
corner `0 = (1, −0.75, −0.5)` beveled, `PERCENT` `20` puts the boundvert in the
rectangular face between `{0, 1}` and `{0, 3}` at `(0.6, −0.45, −0.5)`, and
`ABSOLUTE` `0.2` puts it at `(0.8, −0.55, −0.5)`. The other two faces at corner
`0` are sheared parallelograms; there the same closed form gives
`(1.06, −0.41, −0.3)` and `(0.66, −0.71, −0.3)` under `PERCENT` `20`. `OFFSET`
`0.2` lands elsewhere in both sheared faces, because their corners are not right
angles.

## 7.9.4 `segments ≥ 2`

The boundverts are measured by §7.9.2 and §7.9.3 whatever `segments` is: §8.2.1
reuses the single-segment ring. Past the ring:

- **Leg verts** are boundverts too (§8.3.0.1). Their slide reads `E`'s left
  offset at any segment count, so the `PERCENT` reading of §7.9.3 holds there.
- **Tri-corner admission.** §8.5.1's equal-offset clause requires every beveled
  spoke's left offset at the corner to be within `1e-6` (absolute, inclusive) of
  the left offset of the spoke in slot 0 of §7.6.1.2's array. Those are the
  §7.9.1 values, or under `WIDTH` and `DEPTH` the §7.6.4 values where a chain was
  reconciled.
  A three-edge corner whose beveled edges have different dihedrals (`WIDTH`,
  `DEPTH`) or predecessor spokes of different lengths (`PERCENT`) fails the
  clause and gets the general grid of §8.5.5.5, where `OFFSET` on the same
  corner may take the tri-corner fill.
- **Miters.** The outer miter's fallback step and the inner miter's `spread`
  (§8.9) read the raw `offset` and `spread`, not the mode's offsets. The
  boundverts they start from are the mode's.

The profile (§8.6) and the fills (§8.3, §8.5) read only the boundverts.

## 7.9.5 Scope and A/B pins

Two parameters meet this measurement; their edge-mode treatment is outside this
section:

- **Bevel weights in edge mode** scale both sides of each beveled edge (§8.7).
  Under `PERCENT` and `ABSOLUTE` they also scale the junction's chord slides,
  each chord by the weight of the beveled edge it belongs to. The `loop_slide`
  slide along an in-between edge (§8.8.3) is unweighted under `ABSOLUTE` and
  scaled by the mean of the two flanking beveled edges' weights under
  `PERCENT`.
- **`clamp_overlap` in edge mode** scales every offset by one factor after its
  own collision test, which treats `PERCENT` and `ABSOLUTE` separately. Its
  edge-mode collision geometry is not distilled; §4.4 covers vertex mode.

The A/B arms named `bevel_edge_offset_type_*` in `op_bevel.rs` pin this
section. Each mode runs at `segments = 1` and `2` on
`Fixture::sheared_cuboid([1.0, 0.75, 0.5], [0.3, 0.2])` with corner `0`'s three
edges and the isolated edge `{6, 7}` beveled: a three-edge junction whose far
ends are terminals, and an isolated edge with a terminal at each end. Its legs
are oblique and of unequal length, and no beveled edge has a `60°` dihedral.
Each mode also runs on the open cup `Fixture::sheared_cuboid_cup` (edge
`{1, 5}`, a boundary terminal at `5`). The `WIDTH` fallback runs on the
inconsistently wound coplanar pair, and the `DEPTH` fallback on the flat graded
grid, and the `PERCENT` leg-vert reading of §7.9.3 on the same grid. Each arm
asserts on the BMesh side that it differs from `OFFSET` at the same `offset`.
Three further arms pin the coincidences of §7.9.1: `WIDTH` at `60°`, `DEPTH` on
antiparallel normals, and `ABSOLUTE` on the cube's corner junction.
